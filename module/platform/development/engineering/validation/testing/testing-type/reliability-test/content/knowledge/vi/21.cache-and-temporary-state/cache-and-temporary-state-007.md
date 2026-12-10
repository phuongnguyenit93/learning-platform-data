# Thứ tự cập nhật cache và database khi có sự cố

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao thứ tự ghi database, cập nhật cache và invalidation quyết định tính nhất quán khi có lỗi giữa chừng.
- Phân biệt cache-aside, write-through và write-behind cùng các rủi ro khi một bước thành công còn bước khác thất bại.
- Chọn thứ tự ghi phù hợp với nguồn dữ liệu có thẩm quyền và freshness requirement.
- Xử lý race condition khiến dữ liệu cũ được nạp lại vào cache sau khi database đã cập nhật.
- Thiết kế transactional outbox, retry idempotent, version check và reconciliation để sửa trạng thái lệch.
- Kiểm thử các điểm lỗi trước/sau commit, trong lúc invalidation, khi retry và khi cache phục hồi.
- Xác minh bất biến dữ liệu, SLI/SLO và bằng chứng phục hồi sau sự cố.

## 1. Vì sao thứ tự cập nhật quan trọng

Nhiều hệ thống dùng database làm nguồn dữ liệu có thẩm quyền và cache làm bản sao giúp đọc nhanh. Khi một thao tác ghi xảy ra, ứng dụng thường phải thay đổi database và đồng thời cập nhật hoặc vô hiệu hóa cache. Hai thao tác này thường không nằm trong cùng một transaction nguyên tử. Một bước có thể thành công trong khi bước còn lại timeout, mất kết nối hoặc bị process dừng.

Ví dụ, ứng dụng cập nhật giá sản phẩm từ 100.000 lên 120.000 đồng. Database commit giá mới thành công, nhưng lệnh xóa cache timeout. Nếu cache tiếp tục trả giá cũ, người dùng có thể thấy dữ liệu lỗi thời. Trường hợp ngược lại, ứng dụng cập nhật cache trước rồi database rollback; cache lại hiển thị giá mới dù nguồn chính vẫn lưu giá cũ.

Vì vậy, câu hỏi không chỉ là “ghi cache trước hay database trước?”. Cần xác định:

1. Nguồn nào là nguồn có thẩm quyền cho dữ liệu?
2. Hệ thống chấp nhận mức stale data nào và trong bao lâu?
3. Khi một bước thất bại, trạng thái nào có thể quan sát được?
4. Làm sao phát hiện và sửa trạng thái lệch sau khi request kết thúc?
5. Retry có an toàn không, và làm sao tránh ghi đè dữ liệu mới bằng dữ liệu cũ?

Với phần lớn mô hình cache-aside, database là nguồn có thẩm quyền. Một quy tắc thường dùng là commit database trước, sau đó invalidate cache. Nhưng thứ tự này vẫn có race condition và cửa sổ stale; cần kết hợp versioning, outbox, retry và kiểm thử.

## 2. Phân biệt các mô hình ghi

### 2.1 Cache-aside

Ứng dụng tự đọc và ghi cache. Khi đọc, ứng dụng kiểm tra cache; nếu miss thì đọc database rồi nạp cache. Khi ghi, ứng dụng thường cập nhật database trước rồi invalidate cache để lần đọc sau lấy dữ liệu mới.

Ưu điểm:

- Database vẫn là nguồn dữ liệu có thẩm quyền.
- Cache có thể được tái tạo từ database.
- Ứng dụng kiểm soát rõ key, TTL và invalidation.

Rủi ro:

- Database commit thành công nhưng invalidation thất bại làm cache stale.
- Invalidation thành công nhưng database rollback có thể làm cache bị xóa không cần thiết; điều này thường an toàn về tính đúng nhưng tăng tải đọc.
- Request đọc đồng thời có thể nạp dữ liệu cũ vào cache sau khi một request khác đã cập nhật database.

### 2.2 Write-through

Ứng dụng ghi qua một lớp cache hoặc data access layer có trách nhiệm cập nhật cả cache và database. Tùy triển khai, thao tác có thể cập nhật database trước rồi cache, hoặc cache layer phối hợp thứ tự.

Write-through có thể làm cache được cập nhật ngay sau ghi, nhưng không tự động tạo transaction nguyên tử giữa hai hệ thống. Nếu cache ghi thành công và database thất bại, hoặc ngược lại, vẫn cần quy tắc rollback/repair. Chỉ gọi là atomic khi kiến trúc thực sự có cơ chế đảm bảo atomicity và có thể chứng minh điều đó.

### 2.3 Write-behind / write-back

Ứng dụng ghi vào cache trước, sau đó một worker hoặc queue ghi xuống database bất đồng bộ. Mô hình này giảm độ trễ ghi và gom nhiều cập nhật, nhưng cache hoặc journal có thể chứa dữ liệu chưa được persist vào nguồn chính.

Rủi ro chính:

- Cache mất dữ liệu trước khi worker ghi xuống database.
- Queue ghi bị backlog, retry hoặc dead-letter.
- Cập nhật bị ghi sai thứ tự hoặc lặp nhiều lần.
- Hệ thống trả thành công cho người dùng trước khi dữ liệu đạt durability đã cam kết.

Write-behind chỉ phù hợp khi tổ chức chấp nhận semantics đó và có journal bền vững, replay, idempotency, theo dõi backlog và quy trình phục hồi. Không thể áp dụng quy tắc “database luôn ghi trước cache” cho mô hình này mà không xét lại kiến trúc.

### 2.4 So sánh nhanh

| Mô hình | Nguồn có thẩm quyền thường gặp | Thứ tự thường thấy | Rủi ro khi lỗi giữa chừng |
| --- | --- | --- | --- |
| Cache-aside | Database | Commit DB → invalidate cache | Cache stale nếu invalidation thất bại; race khi đọc nạp lại giá trị cũ. |
| Write-through | Thường là database, tùy hợp đồng | Ghi DB và cập nhật cache theo cơ chế của lớp trung gian | Dual-write không nguyên tử; một phía thành công, phía kia thất bại. |
| Write-behind | Journal/cache có durability theo thiết kế, sau đó DB | Ghi journal/cache → worker persist DB | Mất hoặc trễ dữ liệu nếu journal/queue không bền vững hoặc replay sai. |

Trước khi thiết kế thứ tự cập nhật, phải ghi rõ mô hình đang dùng. Một hệ thống có thể dùng cache-aside cho catalog nhưng write-behind cho counter hoặc analytics; không áp dụng cùng một chính sách cho mọi key.

## 3. Thứ tự database trước, cache sau trong cache-aside

### 3.1 Quy trình cơ bản

Với database là nguồn có thẩm quyền, một luồng ghi thường gồm:

1. Xác thực request, quyền và dữ liệu đầu vào.
2. Ghi dữ liệu vào database trong transaction.
3. Commit transaction thành công.
4. Invalidate cache key hoặc cập nhật cache theo version mới.
5. Trả kết quả theo hợp đồng API và chính sách xử lý lỗi cache.

Sơ đồ:

```text
Request cập nhật dữ liệu
          |
          v
  Validate / authorize
          |
          v
   BEGIN DB TRANSACTION
          |
          v
      UPDATE DB
          |
          v
       COMMIT
          |
          v
  Invalidate/update cache
          |
          v
  Trả kết quả theo policy
```

Nếu database commit thất bại, không được cập nhật cache như thể dữ liệu mới đã được chấp nhận. Nếu database commit thành công nhưng cache invalidation thất bại, database vẫn là trạng thái có thẩm quyền; cần ghi nhận việc invalidation chưa hoàn tất và có cơ chế repair.

### 3.2 Vì sao không nên invalidate trước khi commit

Giả sử ứng dụng xóa cache trước, sau đó transaction database thất bại. Request đọc tiếp theo sẽ miss cache và đọc lại giá trị cũ từ database. Về tính đúng, cache có thể được nạp lại giá trị cũ hợp lệ, nhưng thao tác invalidation đã gây thêm tải và có thể làm mất lợi ích cache.

Rủi ro lớn hơn xuất hiện nếu luồng ghi cache trước với giá trị mới rồi database rollback. Khi đó cache hiển thị giá trị chưa được commit. Một request khác có thể dùng giá trị này để ra quyết định nghiệp vụ sai.

Do đó, với cache-aside thông thường, hãy commit nguồn chính trước rồi mới invalidate hoặc cập nhật cache. Nếu cần cập nhật cache trước để đạt độ trễ thấp, phải có cơ chế nhất quán rõ ràng và xử lý được rollback.

### 3.3 Invalidation thường an toàn hơn ghi trực tiếp giá trị mới

Sau khi database commit, ứng dụng có thể:

- Xóa cache key để request tiếp theo đọc lại từ database.
- Cập nhật cache bằng giá trị mới đã commit.
- Ghi version/generation mới để các entry cũ không còn hợp lệ.

Invalidation thường đơn giản hơn khi dữ liệu có nhiều quan hệ hoặc cần tính toán lại. Tuy nhiên, xóa cache không bảo đảm không có request khác đang đọc dữ liệu cũ và nạp lại sau đó. Cần xử lý race condition bằng version, fencing/generation hoặc cơ chế đồng bộ phù hợp.

## 4. Các cửa sổ lỗi khi ghi database và cache

Hãy phân tích từng điểm có thể dừng process hoặc mất kết nối:

| Điểm xảy ra lỗi | Trạng thái database | Trạng thái cache | Hành vi cần có |
| --- | --- | --- | --- |
| Trước khi bắt đầu DB transaction | Chưa đổi | Chưa đổi | Trả lỗi; không thực hiện cache write. |
| Trong transaction trước commit | Có thể rollback | Chưa đổi | Rollback/đóng transaction; không phát invalidation như commit thành công. |
| Commit DB thất bại | Không được xác nhận thành công | Chưa đổi | Trả lỗi hoặc trạng thái chưa rõ theo driver; không giả định đã ghi. |
| Sau commit, trước invalidation | Dữ liệu mới đã bền vững | Entry cũ còn tồn tại | Ghi outbox hoặc repair task để invalidation được thực hiện lại. |
| Invalidation timeout nhưng server có thể đã xử lý | DB mới | Cache chưa rõ trạng thái | Retry idempotent hoặc kiểm tra generation; không giả định timeout nghĩa là chưa xóa. |
| Invalidation thành công, response bị mất | DB mới | Cache đã xóa | Retry xóa an toàn; lần đọc tiếp theo nạp dữ liệu từ DB. |
| Cache update thành công nhưng DB commit chưa xảy ra | DB cũ hoặc rollback | Cache mới | Tránh thứ tự này nếu DB là nguồn có thẩm quyền; nếu xảy ra cần invalidate/repair ngay. |
| Process chết sau commit | DB mới | Cache có thể cũ | Cần outbox/reconciliation độc lập với process đã chết. |
| Cache restart sau invalidation | DB mới | Cache rỗng hoặc warm lại | Nạp cache có giới hạn, không tạo stampede. |

Một timeout ở phía client không chứng minh thao tác phía server chưa xảy ra. Ví dụ, lệnh `DEL` đã tới cache và được xử lý, nhưng response bị mất. Invalidation có tính idempotent thường có thể retry, nhưng cần bảo đảm retry không gây tác dụng phụ ngoài ý muốn.

## 5. Race condition: đọc cũ rồi ghi lại cache sau cập nhật

Chỉ ghi database trước rồi xóa cache vẫn chưa giải quyết mọi tình huống. Xét trình tự:

1. Request A đọc cache và nhận miss.
2. Request A đọc database, lấy giá trị phiên bản 10.
3. Request B cập nhật database thành phiên bản 11 và commit.
4. Request B xóa cache key thành công.
5. Request A hoàn tất chậm và ghi phiên bản 10 vào cache.
6. Request C đọc cache và nhận dữ liệu phiên bản 10 dù database đã là phiên bản 11.

Đây là stale repopulation race. Cache đã bị invalidated đúng lúc, nhưng một reader cũ ghi lại dữ liệu stale sau invalidation.

### 5.1 Version hoặc generation check

Gắn version tăng đơn điệu vào bản ghi và cache entry. Khi ghi cache, chỉ chấp nhận giá trị có version không thấp hơn version hiện tại hoặc generation đã công bố. Request A với version 10 không được ghi đè version 11.

Ví dụ entry:

```json
{
  "productId": "P-1042",
  "version": 11,
  "price": 120000,
  "updatedAt": "2026-12-10T03:15:00Z"
}
```

Version nên được tạo từ nguồn có thẩm quyền, chẳng hạn database row version, sequence hoặc generation. Không dùng timestamp từ client làm version nếu đồng hồ client không đáng tin.

### 5.2 Conditional write / compare-and-set

Cache layer có thể chỉ ghi entry nếu generation hiện tại vẫn khớp generation mà reader đã quan sát. Nếu generation đã thay đổi, reader phải bỏ kết quả cũ và đọc lại hoặc không ghi cache.

Đây là thao tác cần được thực hiện nguyên tử ở cache nếu muốn bảo đảm compare-and-set. Một chuỗi `GET` rồi `SET` riêng rẽ vẫn có race giữa hai lệnh.

### 5.3 TTL là lớp bảo vệ phụ

TTL giới hạn thời gian một entry có thể tồn tại, nhưng không ngăn dữ liệu cũ xuất hiện trong khoảng TTL. TTL ngắn giúp giảm thời gian ảnh hưởng; nó không thay thế version check, invalidation bền vững hoặc reconciliation.

## 6. Transactional outbox để không mất invalidation

### 6.1 Vấn đề dual-write

Nếu ứng dụng commit database rồi gọi cache trực tiếp, có một cửa sổ giữa hai bước. Process có thể chết sau commit nhưng trước invalidation. Retry trong cùng request không giúp nếu process đã dừng và không có ai biết cache key cần xóa.

Transactional outbox giải quyết vấn đề ghi kép bằng cách lưu thay đổi nghiệp vụ và một event yêu cầu invalidation trong cùng database transaction:

1. Cập nhật bản ghi nghiệp vụ.
2. Thêm outbox event chứa entity ID, version và loại invalidation.
3. Commit cả hai trong cùng transaction.
4. Worker đọc outbox và gửi invalidation tới cache.
5. Worker đánh dấu event đã xử lý sau khi nhận xác nhận phù hợp.

Sơ đồ:

```text
             DB transaction
          +-------------------+
          | UPDATE product    |
          | INSERT outbox     |
          +-------------------+
                    |
                  COMMIT
                    |
                    v
              Outbox worker
                    |
                    v
             Invalidate cache
                    |
                    v
          Mark event processed
```

Nếu process dừng sau commit, outbox event vẫn còn trong database và worker khác có thể xử lý sau. Nếu cache timeout, worker retry theo chính sách. Đây là bảo đảm eventual delivery dựa trên việc outbox được lưu bền vững và worker tiếp tục chạy; không phải giao dịch nguyên tử giữa database và cache.

### 6.2 Event phải idempotent

Outbox worker có thể gửi cùng một event nhiều lần nếu cache đã xử lý nhưng worker chưa kịp đánh dấu complete. Vì vậy, consumer cần xử lý lặp an toàn.

Các thao tác thường phù hợp với idempotency:

- Xóa một key cache nhiều lần.
- Đặt generation bằng một version cụ thể nếu thao tác không làm giảm version.
- Cập nhật entry khi version mới hơn version hiện tại.

Tránh event dạng “giảm counter đi một” nếu không có event ID hoặc deduplication; retry có thể làm giảm nhiều lần.

### 6.3 Ordering và event cũ

Nếu hai cập nhật cùng entity tạo version 11 và 12, event version 12 có thể đến cache trước version 11. Sau đó event cũ version 11 không được làm cache lùi lại. Consumer nên so sánh version/generation và bỏ qua event cũ.

Với invalidation đơn giản, xóa key theo entity thường idempotent, nhưng event cũ đến sau có thể xóa entry mới vừa được nạp. Điều này thường không làm sai dữ liệu nếu lần đọc sau lấy DB, nhưng có thể gây cache churn và tăng tải. Có thể dùng generation hoặc versioned key để tránh xóa/ghi không cần thiết.

## 7. Xử lý kết quả không rõ và retry

### 7.1 DB commit có kết quả chưa xác định

Nếu kết nối bị ngắt trong lúc commit, ứng dụng có thể không biết database đã commit hay chưa. Không được tự động ghi cache theo giả định thành công hoặc thất bại.

Quy trình an toàn:

1. Tra transaction ID/idempotency key hoặc business key trong nguồn chính.
2. Kiểm tra trạng thái commit hoặc audit/transaction log nếu có.
3. Nếu commit thành công, tiếp tục invalidation/update cache theo version đã lưu.
4. Nếu chắc chắn rollback, không cập nhật cache; cho phép retry theo hợp đồng.
5. Nếu chưa rõ, giữ trạng thái pending/unknown và reconciliation trước khi lặp thao tác có tác dụng phụ.

### 7.2 Cache invalidation timeout

Timeout có thể xảy ra trước khi lệnh tới cache hoặc sau khi cache đã xử lý nhưng response bị mất. Với thao tác xóa key, retry thường an toàn vì xóa một key đã không tồn tại vẫn giữ trạng thái không tồn tại. Tuy nhiên, nếu thao tác là cập nhật giá trị hoặc tăng version, cần bảo đảm semantics idempotent.

Nên ghi metric riêng cho invalidation attempted, succeeded, failed, retried và age của outbox event chưa xử lý. Nếu cache lỗi kéo dài, có thể mở circuit breaker cho cache nhưng vẫn phải giữ backlog invalidation bền vững.

### 7.3 Retry có backoff và giới hạn

Retry liên tục có thể làm cache hoặc database chịu thêm tải khi đang phục hồi. Dùng exponential backoff, jitter, số lần retry hoặc thời gian retry tối đa. Với outbox, có thể giữ event pending để worker thử lại sau thay vì chặn request người dùng vô hạn.

Khi retry hết hạn, đưa event vào trạng thái cần cảnh báo/điều tra; không âm thầm xóa. Một cơ chế dead-letter hoặc poison-event handling cần giữ payload tối thiểu, event ID và nguyên nhân để có thể replay có kiểm soát.

## 8. Phân biệt hành vi khi cache và database gặp lỗi

| Tình huống | Database | Cache | Hành vi mong đợi |
| --- | --- | --- | --- |
| DB update thất bại trước commit | Không đổi | Không đổi | Trả lỗi; không công bố version mới hoặc cập nhật cache. |
| DB commit thành công, cache down | Mới | Có thể stale | Ghi outbox; phục vụ theo freshness policy; retry invalidation. |
| DB down, cache khỏe | Không thể xác nhận ghi mới | Có dữ liệu cũ | Không giả vờ ghi thành công; read-only/stale chỉ khi nghiệp vụ cho phép. |
| Cache write thất bại sau DB commit | Mới | Miss hoặc stale | DB vẫn là nguồn đúng; ghi repair event và không báo giao dịch DB thất bại nếu hợp đồng đã commit. |
| Cache update thành công, DB rollback | Cũ | Có thể mới | Tránh thứ tự này; nếu xảy ra phải invalidate hoặc khôi phục entry theo DB. |
| DB failover trong lúc ghi | Chưa rõ hoặc mới | Có thể chưa đổi | Xác minh commit bằng idempotency/transaction ID trước khi retry và cập nhật cache. |
| Outbox worker dừng | Mới | Có thể stale | Event vẫn pending; cảnh báo theo tuổi backlog và tiếp tục sau khi worker phục hồi. |
| Cache restart sau khi đã invalidate | Mới | Rỗng | Warm-up có giới hạn; không nạp đồng loạt toàn bộ dữ liệu. |

Khi database unavailable, cache có thể tiếp tục phục vụ read nếu chính sách cho phép, nhưng phải thể hiện freshness và không dùng dữ liệu cũ cho thao tác đòi hỏi trạng thái hiện tại. Đối với write, nếu không thể xác nhận nguồn có thẩm quyền đã commit, không trả thành công giả.

## 9. Thiết kế kiểm thử thứ tự cập nhật

### 9.1 Xác định bất biến trước khi tiêm lỗi

Ví dụ với sản phẩm:

- Database là nguồn có thẩm quyền.
- Cache entry phải có version bằng hoặc gần nhất với version đã commit theo consistency contract.
- Không được trả giá trị cache có version thấp hơn minimum version mà request đã yêu cầu.
- Mỗi update có transaction ID/idempotency key duy nhất.
- Invalidation event phải được xử lý cuối cùng hoặc có cảnh báo rõ khi pending quá lâu.

Với dữ liệu tài chính, quyền truy cập hoặc tồn kho, bất biến cần chặt hơn; có thể không cho phép stale read trong một số luồng.

### 9.2 Các điểm fault cần kiểm tra

| Kịch bản | Điểm tiêm lỗi | Kết quả cần xác minh |
| --- | --- | --- |
| DB rollback | Lỗi trong transaction trước commit | Cache không chứa giá trị chưa commit. |
| Process crash sau commit | Dừng process trước lệnh invalidation | Outbox event vẫn tồn tại và worker khác xử lý được. |
| Cache timeout | Cache không phản hồi trong lúc invalidation | DB commit không bị hiểu nhầm là thất bại; invalidation được retry. |
| Response bị mất | Cache xử lý DEL nhưng client timeout | Retry không gây sai trạng thái; metric phản ánh kết quả không chắc chắn. |
| Stale reader race | Reader lấy dữ liệu cũ trước update, ghi cache sau update | Version/generation ngăn dữ liệu cũ ghi đè. |
| Outbox duplicate | Worker gửi event nhiều lần | Consumer idempotent; không làm giảm version hoặc gây side effect lặp. |
| Event out of order | Event version mới đến trước event cũ | Cache không lùi version; event cũ được bỏ qua hoặc xử lý an toàn. |
| DB failover | Connection mất trong lúc commit | Transaction được xác minh trước retry; không tạo duplicate. |
| Cache restart | Cache mất toàn bộ entry | Repopulation có giới hạn, không gây stampede. |
| DB unavailable | Không thể ghi nguồn chính | Không cập nhật cache như thể write thành công; read fallback theo policy. |

### 9.3 Quy trình thử nghiệm

1. Ghi baseline: DB version, cache version, hit ratio, invalidation lag, outbox backlog và latency.
2. Tạo dữ liệu có transaction ID và version rõ ràng.
3. Thực hiện update bình thường, xác nhận DB commit và cache invalidation.
4. Lặp lại với fault injection tại từng cửa sổ đã chọn.
5. Đọc dữ liệu đồng thời từ nhiều client để tìm stale read và race condition.
6. Dừng/restart worker hoặc cache theo kịch bản; xác minh event vẫn được lưu bền vững.
7. Cho retry/replay chạy; xác nhận idempotency và ordering.
8. Chạy reconciliation so sánh DB version với cache version hoặc generation.
9. Gỡ fault và quan sát invalidation lag, outbox age, cache hit và source load trở về ổn định.
10. Đối chiếu SLI/SLO và bất biến nghiệp vụ trước khi kết luận.

Chỉ thực hiện fault injection trong môi trường và phạm vi đã được cho phép. Giới hạn thời lượng, cường độ, số mục tiêu và điều kiện dừng; không làm mất dữ liệu production để thử một giả thuyết về thứ tự ghi.

## 10. Ví dụ triển khai database commit kèm outbox

Ví dụ Java/Spring minh họa việc cập nhật bản ghi và thêm invalidation event trong cùng transaction:

```java
@Transactional
public Product updatePrice(String productId, BigDecimal newPrice) {
    Product product = productRepository.findByIdForUpdate(productId)
        .orElseThrow(ProductNotFoundException::new);

    product.setPrice(newPrice);
    product.setVersion(product.getVersion() + 1);
    productRepository.save(product);

    outboxRepository.save(new CacheInvalidationEvent(
        UUID.randomUUID(),
        "PRODUCT",
        productId,
        product.getVersion()
    ));

    return product;
}
```

Transaction chỉ commit khi cả cập nhật product và outbox event thành công. Worker đọc event đã commit rồi invalidate cache:

```java
public void handle(CacheInvalidationEvent event) {
    cacheClient.invalidateProduct(event.productId());
    outboxRepository.markProcessed(event.eventId());
}
```

Đoạn mã rút gọn chưa thể hiện đầy đủ claim/lease event, retry, backoff, transaction boundary khi đánh dấu processed và xử lý duplicate. Trong triển khai thực tế:

- Worker phải claim event theo cách an toàn khi có nhiều worker.
- Nếu cache invalidate thành công nhưng mark processed thất bại, event sẽ được gửi lại; thao tác phải idempotent.
- Nếu cache invalidate thất bại, event giữ trạng thái pending và retry theo policy.
- Event cần version để tránh event cũ làm cache lùi trạng thái.
- Cần giới hạn số event xử lý đồng thời để tránh tạo tải đột biến lên cache.
- Cần metric và cảnh báo cho outbox backlog, oldest event age và số lần retry.

## 11. Reconciliation và repair sau sự cố

Ngay cả khi có outbox, hệ thống vẫn cần khả năng phát hiện cache lệch. Một worker reconciliation có thể lấy danh sách entity đã thay đổi gần đây và so sánh generation/version giữa database và cache. Không nhất thiết quét toàn bộ dữ liệu thường xuyên; có thể dùng outbox, change log hoặc partition để giới hạn phạm vi.

Một quy trình repair:

1. Lấy entity ID và version có thẩm quyền từ database.
2. Đọc version/generation trong cache nếu entry tồn tại.
3. Nếu cache version thấp hơn hoặc không xác định, invalidate hoặc cập nhật có điều kiện.
4. Nếu cache version cao hơn database, điều tra vì có thể cache đã nhận dữ liệu chưa commit hoặc nguồn DB đang đọc replica stale.
5. Ghi repair result và giữ audit trail.
6. Đo thời gian từ DB commit đến cache convergence.

Không tự động ghi đè cache chỉ dựa trên timestamp. Dùng version hoặc commit sequence có semantics rõ. Nếu database đọc từ replica bất đồng bộ, reconciliation phải biết replica lag để không đưa version cũ trở lại cache.

## 12. Metric và bằng chứng cần theo dõi

| Nhóm | Metric/bằng chứng | Ý nghĩa |
| --- | --- | --- |
| Database write | Commit success/failure, transaction latency, rollback, unknown outcome | Xác định nguồn có thẩm quyền đã nhận thay đổi chưa. |
| Cache write/invalidation | Attempt, success, failure, timeout, retry, eviction | Đo kết quả cập nhật cache. |
| Version consistency | DB version, cache version, stale read count, generation mismatch | Phát hiện dữ liệu cũ hoặc cache lùi version. |
| Outbox | Pending count, oldest event age, processing rate, retry/DLQ | Đo độ trễ hội tụ và khả năng worker theo kịp. |
| Read path | Hit/miss, stale hit, source fallback, read latency | Đánh giá tác động tới người dùng và nguồn chính. |
| Source protection | DB QPS, CPU, connection pool wait, query latency | Phát hiện invalidation failure hoặc cache outage làm DB quá tải. |
| Correctness | Missing/duplicate transaction, business invariant, reconciliation result | Xác nhận dữ liệu không sai dù một bước thất bại. |
| Recovery | Time to cache convergence, queue drain, SLI recovery | Đo thời gian trở lại trạng thái ổn định. |

Nên theo dõi theo entity class hoặc operation type khi hữu ích, nhưng tránh dùng raw key hoặc ID có cardinality cao làm label metric. Dùng log/trace có correlation ID để điều tra từng giao dịch cụ thể.

## 13. Ví dụ: cập nhật trạng thái đơn hàng khi cache timeout

Giả sử database lưu trạng thái đơn hàng và cache phục vụ API đọc. Một thao tác chuyển đơn từ `PENDING` sang `CONFIRMED` diễn ra như sau:

1. Database cập nhật trạng thái và tăng version từ 7 lên 8.
2. Cùng transaction, ứng dụng thêm outbox event `OrderChanged(orderId, version=8)`.
3. Transaction commit thành công.
4. Cache đang timeout nên worker chưa invalidate được entry version 7.
5. API đọc có thể thấy cache version 7 trong một khoảng ngắn.
6. Outbox worker retry; khi cache hoạt động, nó invalidate key hoặc cập nhật generation lên 8.
7. Request đọc sau đó nạp version 8 từ database.

Trong thời gian từ bước 4 đến bước 6, hệ thống cần áp dụng freshness policy. Với trang theo dõi đơn hàng, có thể chấp nhận stale trong một khoảng ngắn nếu UI thể hiện trạng thái cập nhật trễ. Với bước xác nhận giao hàng hoặc thanh toán, phải đọc nguồn có thẩm quyền hoặc yêu cầu minimum version 8.

Kiểm thử cần chứng minh:

- Database và outbox commit cùng nhau.
- Cache timeout không làm transaction database bị báo thất bại giả.
- Outbox event không bị mất khi process dừng.
- Retry không tạo event hoặc side effect trùng.
- Cache không lùi về version 7 sau khi đã nhận version 8.
- Request quan trọng không dùng stale state để thực hiện hành động không thể đảo ngược.
- Outbox backlog và stale read trở về ngưỡng sau khi cache phục hồi.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Ghi cache trước khi DB commit | Cache có thể công bố dữ liệu chưa được commit. | Với cache-aside, commit DB trước rồi invalidate/update cache. |
| Commit DB rồi gọi cache nhưng không có repair | Process chết giữa hai bước làm cache stale vô thời hạn. | Dùng transactional outbox hoặc cơ chế invalidation bền vững tương đương. |
| Cho rằng hai write là atomic | Một phía có thể thành công, phía kia thất bại. | Mô tả rõ transaction boundary và xử lý partial failure. |
| Retry không có idempotency | Event hoặc tác dụng phụ bị thực hiện nhiều lần. | Event ID, idempotent handler và deduplication. |
| Chỉ dùng TTL để giải quyết stale | Dữ liệu sai vẫn có thể được trả trong toàn bộ TTL. | Version/generation, invalidation và reconciliation. |
| Reader cũ ghi lại cache sau invalidation | Cache quay về dữ liệu cũ. | Conditional write, version check hoặc generation key. |
| Outbox worker đánh dấu processed trước khi invalidation | Event mất nếu process dừng giữa hai bước. | Chỉ đánh dấu sau khi xử lý; chấp nhận duplicate và làm handler idempotent. |
| Không giám sát outbox age | Invalidation chậm kéo dài mà không được phát hiện. | Cảnh báo theo oldest event age và convergence SLO. |
| Cache restart gây warm-up đồng loạt | Database bị stampede. | Giới hạn concurrency, single-flight và warm-up theo nấc. |

## 15. Checklist trước khi chấp nhận kết quả

- [ ] Đã xác định cache-aside, write-through hay write-behind và nguồn dữ liệu có thẩm quyền.
- [ ] Thứ tự DB commit và cache update/invalidation được mô tả rõ.
- [ ] Partial failure sau mỗi bước có hành vi và recovery path cụ thể.
- [ ] Kết quả commit không rõ được đối soát bằng transaction ID/idempotency key.
- [ ] Invalidation có retry hữu hạn, backoff và semantics idempotent.
- [ ] Có outbox hoặc cơ chế bền vững để không mất invalidation sau process crash.
- [ ] Event có version/generation và xử lý được duplicate hoặc out-of-order.
- [ ] Stale reader race được kiểm tra và có biện pháp ngăn cache lùi version.
- [ ] TTL được xem là lớp bảo vệ phụ, không thay thế consistency mechanism.
- [ ] Có reconciliation để phát hiện và sửa cache lệch database.
- [ ] Đã tiêm lỗi trước/sau commit, trong invalidation, khi retry và khi cache phục hồi.
- [ ] Metric bao gồm commit, invalidation, outbox lag, stale read, source load và convergence time.
- [ ] Bất biến nghiệp vụ và SLI/SLO được xác minh sau khi hệ thống hội tụ.

## Kết luận

Thứ tự cập nhật cache và database phải xuất phát từ nguồn dữ liệu có thẩm quyền và mức nhất quán mà nghiệp vụ yêu cầu. Với cache-aside, thường commit database trước rồi invalidate cache; transactional outbox giúp không mất yêu cầu invalidation khi process dừng, còn version/generation và conditional write ngăn reader cũ ghi lại dữ liệu stale. Retry phải idempotent, trạng thái chưa rõ phải được đối soát và reconciliation cần đo thời gian cache hội tụ. Kiểm thử reliability phải bao phủ từng cửa sổ lỗi giữa các bước, xác minh dữ liệu cuối cùng và chứng minh hệ thống phục hồi trong giới hạn đã cam kết.
