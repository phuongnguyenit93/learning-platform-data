# Xác minh mất cache không phá bất biến nghiệp vụ

Cache thường được dùng để giảm latency, giảm số lần truy cập database và hấp thụ tải đọc. Tuy nhiên, cache có thể mất dữ liệu khi node restart, key bị eviction, TTL hết hạn, cluster failover, thao tác flush hoặc network partition. Nếu hệ thống dựa vào cache để giữ trạng thái nghiệp vụ mà không có nguồn bền vững hoặc giao thức khôi phục phù hợp, một sự cố tưởng như chỉ làm giảm hiệu năng có thể gây mất đơn hàng, bán vượt tồn kho, tạo giao dịch trùng hoặc làm sai trạng thái xử lý.

Kiểm thử độ tin cậy cần chứng minh rằng mất cache không phá các bất biến nghiệp vụ. Một bất biến là điều kiện phải luôn đúng dù request thành công, thất bại, retry, chạy đồng thời hoặc hệ thống khởi động lại. Ví dụ: một mã giao dịch chỉ được ghi nhận một lần; số lượng đã giữ không vượt số lượng có thể bán; tổng tiền của giao dịch không thay đổi khi retry; một workflow không được chuyển từ trạng thái đã hoàn tất về trạng thái cũ.

Điều quan trọng là xác định cache đang giữ loại dữ liệu nào và vai trò của nó trong đường ghi. Nếu cache chỉ chứa bản sao có thể tái tạo, mất cache chủ yếu ảnh hưởng latency và tải nguồn. Nếu cache chứa trạng thái tạm, reservation, deduplication key hoặc write-behind buffer, việc mất cache có thể ảnh hưởng trực tiếp đến tính đúng. Bài học này hướng dẫn phân loại dữ liệu, thiết kế kịch bản mất cache, kiểm tra concurrency và phục hồi, đồng thời thu thập bằng chứng rằng nghiệp vụ vẫn đúng sau sự cố.

## 1. Bất biến nghiệp vụ là gì?

Bất biến nghiệp vụ là một điều kiện phải được giữ đúng ở mọi trạng thái hợp lệ của hệ thống. Bất biến cần được diễn đạt sao cho có thể kiểm tra bằng dữ liệu hoặc hành vi quan sát được, thay vì chỉ là nhận xét chung như “đơn hàng phải chính xác”.

Ví dụ:

| Miền nghiệp vụ | Bất biến có thể kiểm tra |
|---|---|
| Đơn hàng | Một order ID chỉ có một kết quả tạo đơn hợp lệ |
| Thanh toán | Một payment operation không bị thu tiền hai lần |
| Tồn kho | Số lượng đã reserve không vượt số lượng khả dụng |
| Chuyển tiền | Tổng debit và credit của một giao dịch cân bằng |
| Đăng ký | Một người dùng không chiếm hai chỗ cho cùng một suất nếu quy tắc chỉ cho phép một |
| Workflow | Trạng thái không lùi từ completed về pending do cache cũ |
| Quyền truy cập | Quyền đã bị thu hồi không được cấp lại bởi bản sao cache lỗi thời |
| Message processing | Một event logic không tạo side effect lặp ngoài hợp đồng |

Một bất biến nên có bốn phần:

1. **Đối tượng:** dữ liệu hoặc thao tác nào chịu ràng buộc.
2. **Điều kiện:** biểu thức hoặc quy tắc phải đúng.
3. **Phạm vi:** một request, một giao dịch, một tenant hay toàn hệ thống.
4. **Thời điểm kiểm tra:** sau commit, sau retry, sau recovery hay trong toàn bộ quá trình.

Ví dụ với tồn kho:

\[
\text{available} = \text{onHand} - \text{reserved}
\]

và:

\[
0 \leq \text{reserved} \leq \text{onHand}
\]

Kiểm thử phải kiểm tra bất biến sau khi cache bị xóa, sau khi nhiều request cùng reserve và sau khi service khởi động lại. Chỉ kiểm tra response HTTP thành công không đủ để chứng minh dữ liệu nghiệp vụ vẫn đúng.

## 2. Phân biệt dữ liệu cache với nguồn sự thật

Trước khi tạo fault, lập danh sách dữ liệu mà cache đang giữ và xác định nguồn nào có thẩm quyền cuối cùng.

### 2.1. Cache bản sao có thể tái tạo

Ví dụ: trang chi tiết sản phẩm, danh mục, kết quả truy vấn, cấu hình hiển thị hoặc dữ liệu tổng hợp. Khi mất cache, hệ thống có thể đọc lại nguồn và dựng lại entry. Rủi ro chính là tải tăng, latency cao, dữ liệu stale hoặc nguồn bị quá tải trong lúc rebuild.

### 2.2. Cache giữ trạng thái điều khiển tạm

Ví dụ: lock ngắn hạn, rate-limit counter, session, deduplication record, token bucket hoặc trạng thái đang xử lý. Mất dữ liệu có thể làm một thao tác được thực hiện lại, caller mất phiên hoặc giới hạn bị đặt lại. Cần xác định state này có thể tái tạo không và việc mất state có thể gây side effect gì.

### 2.3. Cache là buffer của thao tác ghi

Một số kiến trúc dùng write-behind hoặc hàng đợi trong memory/cache để trì hoãn ghi xuống nguồn bền vững. Khi đó cache không còn chỉ là bản sao hiệu năng. Nếu dữ liệu chưa được commit hoặc chưa được ghi vào log bền vững, mất cache có thể làm mất nghiệp vụ. Thiết kế cần xác nhận durable acknowledgement, replication, journal hoặc outbox trước khi báo caller rằng thao tác đã được chấp nhận.

### 2.4. Ghi rõ chủ sở hữu dữ liệu

Với mỗi loại state, ghi:

- Hệ thống nào là source of truth.
- Cache lưu bản sao hay giữ state duy nhất.
- Dữ liệu được tạo, cập nhật và invalidated ở đâu.
- Có thể dựng lại bằng cách nào.
- Mất dữ liệu cache gây tác động nào.
- Ai chịu trách nhiệm reconciliation sau recovery.

Nếu không xác định được source of truth, chưa thể đặt tiêu chí đạt cho bài test mất cache.

## 3. Các dạng mất cache cần kiểm thử

Mất cache không chỉ là xóa toàn bộ key. Các tình huống khác nhau có thể tạo ra kết quả khác nhau:

| Tình huống | Mô tả | Rủi ro cần kiểm tra |
|---|---|---|
| Eviction | Một số key bị loại do memory pressure | Miss tăng, state tạm mất |
| TTL expiration | Key hết hạn theo thời gian | Refresh đồng thời, dữ liệu mới/chậm |
| Process restart | Cache node hoặc ứng dụng restart | Mất memory state, warm-up |
| Full flush | Xóa toàn bộ namespace hoặc database cache | Cache stampede, nguồn quá tải |
| Node failure | Một node trong cluster mất | Key phân bố trên node lỗi, failover |
| Cluster failover | Chuyển primary/replica | Replication lag, write chưa đồng bộ |
| Network partition | Ứng dụng không truy cập được cache | Fallback, split-brain, lỗi ghi |
| Partial corruption | Một phần entry sai schema hoặc value | Đọc dữ liệu không hợp lệ |
| Namespace/key migration | Thay đổi prefix hoặc version key | Miss hàng loạt, đọc nhầm version |
| Cache capacity exhaustion | Không ghi được entry mới | Bypass cache, write path lỗi |

Kịch bản nên tách mất toàn bộ cache khỏi mất một nhóm key. Full flush kiểm tra khả năng chịu cold cache; eviction chọn lọc kiểm tra hệ thống có phụ thuộc vào key cụ thể; network partition kiểm tra cách service xử lý khi cache không truy cập được nhưng nguồn dữ liệu vẫn hoạt động.

## 4. Vì sao mất cache có thể phá bất biến?

Một cache miss tự nó không nên làm thay đổi dữ liệu nghiệp vụ. Rủi ro xuất hiện khi logic phụ thuộc vào cache để quyết định có được thực hiện thao tác hay không, hoặc khi fallback/retry không giữ cùng semantics với đường bình thường.

Các lỗi thường gặp:

- Hai request cùng thấy cache miss rồi cùng tạo một bản ghi.
- Cache chứa số lượng tồn kho, bị xóa rồi nạp lại từ replica chưa đồng bộ.
- Idempotency key chỉ lưu trong cache, mất cache khiến retry tạo thanh toán mới.
- Lock trong cache biến mất, hai worker cùng xử lý một job.
- Cache invalidation bị mất, giá trị cũ được ghi lại sau khi nguồn đã commit.
- Write-behind buffer bị mất trước khi dữ liệu xuống storage bền vững.
- Cache failover chuyển sang replica chưa nhận write mới nhất.
- Service fallback về giá trị mặc định và vô tình cho phép thao tác không hợp lệ.

Vì vậy, cần kiểm tra cả dữ liệu cuối cùng lẫn các quyết định đã được đưa ra trong lúc cache không sẵn sàng.

## 5. Cache-aside và đường đọc sau khi mất cache

Với cache-aside, ứng dụng đọc cache trước; nếu miss thì đọc nguồn, sau đó ghi kết quả vào cache. Khi cache mất, request đầu tiên đi xuống nguồn.

Luồng đọc khái niệm:

~~~text
value = cache.get(key)
if value exists and is valid:
    return value

value = source.read(key)
cache.put(key, value)
return value
~~~

Đường fallback cần giữ nguyên quy tắc nghiệp vụ:

- Nếu source không truy cập được, không tự tạo giá trị mặc định có vẻ hợp lệ.
- Nếu source là replica, kiểm tra version hoặc consistency requirement.
- Nếu nhiều request cùng miss, tránh tạo tải đồng thời không giới hạn.
- Nếu dữ liệu không tồn tại, negative cache phải có TTL và invalidation riêng.
- Nếu cache put thất bại sau khi source read thành công, response vẫn phải phản ánh kết quả nguồn đúng theo hợp đồng.

Cache có thể không ghi được nhưng source vẫn đọc được. Trong trường hợp đó, ứng dụng có thể trả kết quả trực tiếp và ghi metric cache write failure; không được biến lỗi tối ưu hóa thành lỗi nghiệp vụ nếu hợp đồng cho phép bypass.

## 6. Đường ghi và bảo vệ tính đúng dữ liệu

Một mẫu cache-aside phổ biến là ghi nguồn trước rồi invalidate cache:

1. Commit thay đổi vào source of truth.
2. Invalidate cache key liên quan.
3. Request tiếp theo đọc dữ liệu mới từ nguồn và nạp lại cache.

Thứ tự này giảm nguy cơ cache chứa giá trị chưa commit, nhưng vẫn có race condition nếu invalidation bị mất hoặc một request đọc cũ đang chạy và ghi lại cache sau khi commit.

### 6.1. Invalidation race

Ví dụ:

1. Reader A đọc version 10 từ database.
2. Writer B commit version 11.
3. Writer B xóa cache key.
4. Reader A hoàn tất muộn và ghi version 10 vào cache.
5. Request tiếp theo nhận version 10 dù nguồn đã là version 11.

Giải pháp có thể gồm versioned key, compare-and-set theo version, fencing token hoặc ghi cache kèm source version để từ chối version cũ. Kiểm thử cần tạo được thứ tự race này bằng barrier thay vì dựa vào sleep.

### 6.2. Transaction và outbox

Nếu thay đổi nguồn và phát invalidation event cần được phối hợp, transactional outbox có thể lưu event cùng transaction nghiệp vụ. Một dispatcher phát event sau commit; consumer xử lý idempotent. Nếu process dừng sau commit nhưng trước publish, event vẫn còn trong outbox để phát lại.

Outbox không tự bảo đảm cache luôn mới tức thời. Nó cung cấp đường phát event bền vững để cache hội tụ; freshness window và hành vi khi event chậm vẫn phải được định nghĩa.

## 7. Bất biến không nên chỉ dựa vào cache

Các điều kiện có hậu quả nghiệp vụ cần được bảo vệ ở nguồn có tính nhất quán phù hợp:

- Unique constraint hoặc idempotency record bền vững để chống tạo trùng.
- Transaction hoặc atomic conditional update để bảo vệ số dư và tồn kho.
- Version check để ngăn ghi đè trạng thái mới bằng bản cũ.
- Durable queue/outbox để không mất event đã được chấp nhận.
- Workflow state machine để từ chối chuyển trạng thái không hợp lệ.
- Authorization check theo nguồn có freshness phù hợp, không chỉ cache tùy ý.

Cache có thể tăng tốc việc đọc trạng thái hoặc cung cấp gợi ý admission, nhưng không nên là lớp bảo vệ duy nhất cho invariant quan trọng nếu mất cache có thể làm điều kiện đó biến mất.

### 7.1. Atomic reservation

Với tồn kho, thay vì đọc số lượng từ cache rồi giảm trong ứng dụng, dùng transaction hoặc conditional update ở nguồn:

~~~sql
UPDATE inventory
SET reserved = reserved + 1
WHERE sku = :sku
  AND reserved + 1 <= on_hand;
~~~

Sau đó kiểm tra số dòng được cập nhật. Nếu không có dòng nào, reservation không được chấp nhận. Cache có thể phục vụ số liệu hiển thị, nhưng quyết định reserve phải dựa trên thao tác nguyên tử tại nguồn có thẩm quyền.

### 7.2. Idempotency bền vững

Với thao tác tạo đơn hoặc thanh toán, idempotency key cần được lưu cùng kết quả hoặc trạng thái operation ở nơi không mất khi cache flush. Retry cùng key phải trả lại kết quả đã có hoặc trạng thái đang xử lý; không tạo side effect mới.

## 8. Cache mất dữ liệu khi có request đồng thời

Sau full flush hoặc node restart, nhiều request có thể cùng đọc một key. Nếu tất cả cùng gọi source, nguồn có thể bị quá tải. Nếu tất cả cùng tính toán và ghi lại state, có thể xuất hiện duplicate hoặc lost update.

Các biện pháp cần đánh giá:

- Single-flight/request coalescing để một request nạp key, request khác chờ hoặc dùng stale theo policy.
- Bounded concurrency cho cache rebuild.
- TTL jitter để tránh nhiều key hết hạn cùng lúc.
- Rate limit riêng cho nguồn trong giai đoạn cold cache.
- Atomic write hoặc compare-and-set theo version.
- Admission control khi source đạt ngưỡng.

Single-flight chỉ giảm duplicate work trong phạm vi nó điều phối. Nếu nhiều process có lock cục bộ riêng, mỗi process vẫn có thể gọi source một lần. Cần xác định phạm vi coalescing: thread, process, node hay cluster.

## 9. Lock, lease và fencing khi cache bị mất

Một số hệ thống dùng distributed lock trong cache để bảo đảm chỉ một worker thực hiện một tác vụ. Nếu lock key bị eviction hoặc mất khi failover, worker thứ hai có thể nghĩ rằng lock đã được giải phóng.

Lock trong cache cần được xem là cơ chế phối hợp có giới hạn, không phải bằng chứng duy nhất rằng một side effect chỉ xảy ra một lần.

### 9.1. Lease có thời hạn

Lease giới hạn thời gian một worker được quyền thực hiện. Worker phải gia hạn lease khi còn làm việc; nếu lease hết, worker khác có thể nhận quyền. Cần xử lý trường hợp worker cũ vẫn chạy sau khi lease hết.

### 9.2. Fencing token

Fencing token là số thứ tự tăng đơn điệu gắn với mỗi lần cấp quyền. Nguồn dữ liệu từ chối thao tác từ worker có token cũ hơn token mới nhất đã chấp nhận. Điều này giúp ngăn worker cũ ghi sau khi quyền của nó đã hết.

### 9.3. Kiểm thử mất lock

Tạo hai worker cùng tranh một job. Cho worker A lấy lock, sau đó xóa cache hoặc làm cache partition trước khi A hoàn tất. Cho worker B lấy lease mới và xử lý. Xác minh nguồn nghiệp vụ chỉ chấp nhận thao tác hợp lệ theo fencing/idempotency và kết quả cuối không bị worker A ghi đè.

## 10. Mất cache và idempotency

Nếu idempotency record chỉ nằm trong cache, cache flush có thể làm hệ thống quên một operation đã hoàn tất. Caller retry cùng request sẽ tạo side effect lần nữa.

Kiểm thử cần:

1. Gửi operation với idempotency key K.
2. Xác nhận side effect đã commit và kết quả được lưu.
3. Xóa cache chứa idempotency record.
4. Retry cùng key K.
5. Xác minh nguồn bền vững hoặc operation store trả kết quả cũ.
6. Đối soát số side effect thực tế.

Nếu kiến trúc cố ý dùng cache cho deduplication, cần chứng minh dữ liệu dedup được tái tạo từ durable log hoặc retention đủ dài và có xử lý failover. TTL của idempotency record phải lớn hơn cửa sổ retry/replay mà nghiệp vụ cam kết.

## 11. Session và trạng thái tạm

Mất cache có thể làm session biến mất. Cần phân biệt:

- Session chỉ chứa trạng thái giao diện có thể tái tạo.
- Session chứa giỏ hàng hoặc tiến trình chưa commit.
- Session chứa dữ liệu xác thực hoặc quyền.
- Session chứa workflow state đã được xác nhận với người dùng.

Nếu session mất, hệ thống có thể yêu cầu đăng nhập lại hoặc khôi phục từ nguồn bền vững. Nhưng không được tự suy ra rằng người dùng đã hoàn tất hoặc chưa hoàn tất một giao dịch chỉ dựa trên session cache.

Với trạng thái tạm quan trọng, cần lưu checkpoint hoặc durable operation ID. Caller có thể tiếp tục bằng cách truy vấn trạng thái operation thay vì phụ thuộc vào memory session.

## 12. Cache failover và replication lag

Cache cluster có thể có primary/replica hoặc cơ chế phân mảnh. Khi chuyển primary, replica có thể chưa nhận write cuối cùng. Một cache key đã được cập nhật ở primary nhưng chưa replicate có thể biến mất sau failover.

Cần kiểm tra:

- Write acknowledgement có nghĩa là local memory hay đã replicate?
- Replica lag được đo và giới hạn thế nào?
- Khi failover, client có thể đọc version cũ hơn không?
- Cache client có retry write vào node mới không?
- Có split-brain hoặc hai primary cùng nhận write không?
- Key expiry và eviction có nhất quán giữa node không?

Không giả định mọi cache product có cùng durability semantics. Ghi rõ chế độ persistence, replication và failover thực tế của nền tảng đang dùng; test phải dựa trên cấu hình triển khai.

## 13. Warm-up và tái tạo cache an toàn

Sau khi mất cache, rebuild có thể làm nguồn chịu tải lớn. Warm-up cần có giới hạn:

- Nạp theo nhóm key ưu tiên thay vì quét toàn bộ dữ liệu.
- Giới hạn QPS và concurrency tới source.
- Dùng batch size có kiểm soát.
- Không nạp dữ liệu từ replica vượt freshness/consistency budget.
- Ghi nhận version và timestamp của entry mới.
- Dừng hoặc giảm warm-up nếu source latency hoặc error rate vượt gate.

Cache warm-up nên là công việc có thể tiếp tục hoặc chạy lại. Nếu warm-up thất bại giữa chừng, lần chạy sau không được tạo dữ liệu nghiệp vụ trùng hoặc làm lùi version.

### 13.1. Ưu tiên key theo tác động

Có thể nạp trước key được truy cập thường xuyên hoặc thuộc luồng critical. Nhưng dữ liệu ưu tiên phải được xác định từ telemetry và nghiệp vụ, không mặc định rằng mọi key cũ đều cần nạp ngay.

### 13.2. Không biến warm-up thành một nguồn overload

Warm-up có thể tranh connection và I/O với request trực tiếp. Dùng quota riêng, rate limit và backpressure. Chỉ tăng tốc khi source còn headroom và SLI của traffic thật ổn định.

## 14. Xác minh bất biến sau khi mất cache

Không chỉ kiểm tra cache đã được nạp lại. Kiểm tra trạng thái nghiệp vụ độc lập với cache:

- Đọc trực tiếp từ source of truth hoặc query đối soát đáng tin cậy.
- Kiểm tra unique key và số side effect.
- Tính lại tổng số dư, tồn kho hoặc trạng thái workflow.
- Đối chiếu outbox, broker offset và event ID.
- Kiểm tra version không lùi.
- Tìm operation pending/unknown cần reconciliation.
- Xác minh không có worker cũ tiếp tục ghi sau failover.

Đối với dữ liệu lớn, có thể dùng invariant query, checksum, aggregate count hoặc sample có chủ đích. Ghi rõ phạm vi kiểm tra và giới hạn; không tuyên bố toàn bộ dữ liệu đúng nếu chỉ kiểm tra một mẫu nhỏ.

## 15. Thiết kế ma trận kiểm thử mất cache

| Kịch bản | Tác động | Bất biến cần xác minh |
|---|---|---|
| Flush toàn bộ cache | Cold cache và source QPS tăng | Không duplicate/lost write; source vẫn bảo vệ invariant |
| Evict key tồn kho | Đọc lại số lượng từ source | Không reserve vượt on-hand |
| Mất idempotency cache | Caller retry operation đã commit | Chỉ một side effect cho cùng key |
| Mất distributed lock | Hai worker có thể cùng chạy | Fencing hoặc idempotency ngăn ghi sai |
| Cache partition | App không đọc/ghi được cache | Fallback không thay đổi semantics nghiệp vụ |
| Cache failover với replica lag | Key mới nhất có thể mất | Version không lùi quá policy; nguồn vẫn đúng |
| Invalidation event bị mất | Cache giữ bản cũ | Freshness limit và version check bảo vệ quyết định |
| Concurrent cache miss | Nhiều request cùng nạp key | Không tạo duplicate operation hoặc quá tải source |
| Warm-up bị dừng giữa chừng | Cache chỉ nạp một phần | Có thể chạy lại an toàn, không mất dữ liệu nguồn |
| Partial corruption | Entry sai schema/value | Invalid entry bị loại, không dùng cho quyết định |
| Restart trong write-behind | Buffer chưa flush | Không mất thao tác đã được xác nhận |
| Session cache loss | Session state biến mất | Operation đã commit vẫn truy vấn được và không lặp |

## 16. Tạo fault có thể tái lập

Để kiểm tra race condition, cần đặt fault tại một điểm xác định:

1. Tạo dữ liệu và ghi lại version ban đầu.
2. Đặt barrier sau khi request đọc cache miss nhưng trước khi đọc source hoặc ghi cache.
3. Cho writer commit version mới và phát invalidation.
4. Giải phóng reader để hoàn tất.
5. Kiểm tra cache không bị ghi lùi về version cũ.

Với lock:

1. Worker A lấy lease và nhận fencing token.
2. Làm mất cache hoặc hết lease khi A đang xử lý.
3. Worker B lấy token mới và thực hiện thao tác.
4. Cho A tiếp tục ghi.
5. Xác minh source từ chối thao tác mang token cũ.

Dùng latch, barrier hoặc test hook để đồng bộ điểm thực thi. Sleep ngẫu nhiên có thể giúp tìm race trong stress test nhưng không đủ làm phương pháp duy nhất để chứng minh một thứ tự cụ thể.

## 17. Ví dụ hoàn chỉnh: mất cache trong luồng đặt hàng

Giả sử trang sản phẩm đọc tồn kho từ cache, còn API đặt hàng tạo reservation trong database. Cache lưu số lượng hiển thị và một số key hỗ trợ giảm tải.

### 17.1. Baseline

- Source of truth là bảng inventory và reservation.
- Cache giữ bản sao tồn kho kèm version.
- API ghi dùng transaction hoặc conditional update.
- Mỗi request đặt hàng có idempotency key.
- Reservation có ID và trạng thái bền vững.

### 17.2. Tạo sự cố

1. Nạp inventory version 80 vào cache.
2. Gửi một request đặt hàng và xác nhận reservation đã commit.
3. Flush cache hoặc làm cache node mất kết nối.
4. Gửi đồng thời nhiều request đặt hàng cùng SKU.
5. Retry một request đã commit bằng cùng idempotency key.
6. Cho cache rebuild từ nguồn trong lúc vẫn có traffic.

### 17.3. Đối soát

- Tổng reservation không vượt on-hand.
- Mỗi idempotency key có một kết quả nghiệp vụ.
- Không có reservation trùng do cache miss.
- Cache sau rebuild không chứa version thấp hơn version nguồn đã commit.
- Request bị từ chối có mã lỗi phù hợp; không ghi reservation một phần.
- Queue, retry và database pool trở lại vùng ổn định.

### 17.4. Tiêu chí đạt

Cache loss có thể làm response chậm hoặc cache hit ratio giảm, nhưng các invariant của inventory, order và payment vẫn đúng. Sau warm-up, cache hội tụ về version nguồn và không tạo burst làm dependency quá tải.

## 18. Ví dụ: mất cache khi payment operation đã commit

Một payment request dùng idempotency key K. Provider đã xác nhận giao dịch và service đã lưu kết quả bền vững, nhưng bản cache tra cứu K bị flush trước khi caller nhận response. Caller timeout rồi retry K.

Kịch bản cần chứng minh:

- Operation store hoặc database vẫn giữ kết quả đã commit.
- Retry K trả lại kết quả hoặc trạng thái của operation cũ.
- Không gửi một payment command mới đến provider.
- Nếu provider chưa có kết quả xác định, service giữ trạng thái pending/unknown và reconciliation tiếp tục.
- Log liên kết được request attempt, operation ID, provider transaction ID và cache event.

Nếu hệ thống chỉ lưu key K trong cache và không có durable record, đây là rủi ro thiết kế cần được phát hiện; không được xem cache miss như bằng chứng operation chưa xảy ra.

## 19. Quan sát và bằng chứng

Để đánh giá mất cache có ảnh hưởng đến nghiệp vụ hay không, cần thu thập cả chỉ số cache, source và business outcome.

### 19.1. Cache và rebuild

- Hit, miss, eviction, expiration và write failure.
- Số key mất hoặc invalid.
- Cache node restart/failover và replication lag.
- Rebuild QPS, concurrency, duration và failure.
- Warm-up progress và số key được nạp.
- Cache version/epoch và source version.

### 19.2. Nguồn dữ liệu và invariant

- Commit/rollback count.
- Unique constraint conflict.
- Reservation, payment, order hoặc operation count.
- Duplicate event và idempotency hit.
- Version regression và stale read.
- Pending/unknown transaction.
- Invariant query hoặc checksum result.

### 19.3. Tải và SLI

- Source QPS và connection pool wait.
- p50/p95/p99 latency.
- Error/timeout rate.
- Queue depth và oldest age.
- Retry attempt trên mỗi operation logic.
- CPU, memory, disk và I/O.
- Error budget burn và thời gian phục hồi.

Gắn experiment ID, request ID, operation ID, cache key đã được bảo vệ phù hợp và source version vào bằng chứng. Không ghi secret hoặc payload nhạy cảm chỉ để theo dõi cache.

## 20. Tiêu chí đạt

Một bài test mất cache có thể đặt tiêu chí:

- Source of truth được xác định cho mọi state có tác động nghiệp vụ.
- Cache miss/flush không bỏ qua transaction hoặc constraint bảo vệ invariant.
- Retry cùng operation ID/idempotency key không tạo side effect trùng.
- Mất lock hoặc lease không cho worker cũ ghi đè worker mới.
- Dữ liệu cache rebuild không lùi version ngoài consistency policy.
- Invalidation race không làm bản cũ sống lại ngoài freshness budget.
- Cache stampede được giới hạn để source vẫn phục vụ luồng critical.
- Write-behind chỉ xác nhận accepted sau durable acknowledgement theo hợp đồng.
- Warm-up có thể chạy lại và không làm thay đổi dữ liệu nghiệp vụ.
- Các invariant được kiểm tra độc lập với cache sau fault và recovery.
- SLI, backlog và tài nguyên trở lại mục tiêu trong thời hạn đã định.
- Evidence đủ nối fault, request, commit, cache state và kết quả cuối.

Không yêu cầu cache hit ratio lập tức trở lại baseline nếu hệ thống đang rebuild có kiểm soát. Mục tiêu chính là tính đúng nghiệp vụ và khả năng phục vụ trong giới hạn đã cam kết; cache performance được đánh giá riêng.

## 21. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi cache là source of truth dù có thể flush | Mất state nghiệp vụ khi cache mất | Xác định durable source hoặc cơ chế journal |
| Dùng cache để chống duplicate duy nhất | Retry sau flush tạo side effect trùng | Lưu idempotency bền vững |
| Đọc tồn kho từ cache rồi ghi giảm không nguyên tử | Bán vượt số lượng | Conditional update/transaction tại nguồn |
| Invalidate nhưng không xử lý reader cũ | Version cũ được ghi lại | Versioned key, CAS hoặc fencing |
| Mất distributed lock được xem là lock release an toàn | Hai worker cùng xử lý | Lease, fencing token và idempotency |
| Rebuild tất cả key đồng thời | Cache stampede và source overload | Bounded warm-up, coalescing và quota |
| Fallback về giá trị mặc định | Cho phép quyết định sai | Trả unavailable hoặc degraded state rõ |
| Chỉ kiểm tra cache sau khi flush | Bỏ sót invariant nghiệp vụ | Đối soát source và side effect |
| Bỏ qua write-behind buffer | Mất write đã được xác nhận | Durable log và acknowledgement rõ |
| Không thử replica lag | Cache nạp lại version cũ | Version check và consistency gate |

## 22. Checklist trước khi kết luận

- [ ] Đã xác định bất biến nghiệp vụ và cách kiểm tra độc lập với cache.
- [ ] Đã phân loại cache là bản sao, state tạm hay write buffer.
- [ ] Source of truth và durable acknowledgement được xác định.
- [ ] Đã thử eviction, TTL, restart, flush, node failure và network partition phù hợp.
- [ ] Đường đọc fallback không tạo giá trị mặc định sai hoặc đọc replica vượt policy.
- [ ] Đường ghi giữ transaction, unique constraint và idempotency.
- [ ] Invalidation race và version regression đã được kiểm thử.
- [ ] Concurrent miss và cache stampede có giới hạn.
- [ ] Lock/lease có fencing hoặc cơ chế bảo vệ side effect tương đương.
- [ ] Session và operation đã commit có thể truy vấn sau cache loss.
- [ ] Warm-up có quota, readiness và khả năng chạy lại.
- [ ] Write-behind có durable persistence trước khi xác nhận.
- [ ] Đã đối soát dữ liệu nguồn, side effect và workflow sau fault.
- [ ] SLI, retry, queue và dependency phục hồi trong giới hạn.
- [ ] Evidence có experiment ID, version, timestamp và operation ID.

Mất cache không nên làm thay đổi sự thật nghiệp vụ. Muốn chứng minh điều đó, cần xác định source of truth, bảo vệ invariant ở nơi có tính nhất quán phù hợp và kiểm thử các đường fallback, retry, concurrency, lock và rebuild. Cache có thể mất hit ratio hoặc cần thời gian warm-up, nhưng thao tác đã được xác nhận phải còn truy vấn được, retry không được tạo side effect trùng và dữ liệu tái tạo không được lùi version. Đối soát độc lập sau fault là bằng chứng quan trọng nhất cho thấy cache vẫn chỉ đóng vai trò hỗ trợ trong giới hạn thiết kế.
