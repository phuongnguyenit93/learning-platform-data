# Vòng đời eviction listener và xử lý cleanup bất đồng bộ

Cache thường giữ dữ liệu lâu hơn một lần gọi để giảm latency và tránh tính toán hoặc tải lại. Khi cache loại bỏ một entry, ứng dụng có thể cần cleanup tài nguyên gắn với value như file tạm, native context, buffer, subscription hoặc handle. Eviction listener là điểm nhận thông báo removal, nhưng callback không tự động giải quyết ownership, thời điểm đóng resource hay retry khi cleanup thất bại.

Cần phân biệt removal với eviction, hiểu nguyên nhân entry bị loại, và xác định ai sở hữu value sau khi entry rời cache. Với dữ liệu bất biến, removal thường chỉ cần bỏ tham chiếu hoặc cập nhật metric. Với resource có close/release, phải bảo đảm không đóng khi reader khác còn sử dụng. Nếu cleanup tốn thời gian, nên chuyển nó sang worker bất đồng bộ có giới hạn, có xử lý queue đầy, lỗi, retry và shutdown.

## 1. Removal và eviction không hoàn toàn giống nhau

Removal là việc một entry rời khỏi cache vì bất kỳ nguyên nhân nào. Eviction thường chỉ việc cache tự loại entry để tuân thủ policy như maximum size, maximum weight hoặc expiration.

Các nguyên nhân removal thường gặp:

| Nguyên nhân | Tình huống | Ý nghĩa với cleanup |
| --- | --- | --- |
| Explicit invalidation | Ứng dụng gọi invalidate/remove/clear | Entry bị xóa theo yêu cầu |
| Replacement | Cùng key được ghi value mới | Value cũ rời cache; value mới có thể dùng chung resource |
| Size/weight eviction | Cache vượt capacity | Cache tự loại entry theo policy |
| Expiration | Entry hết TTL hoặc idle duration | Entry không còn được xem là hợp lệ |
| Collection | Weak key/value bị GC thu gom | Có thể không còn tham chiếu đến value để cleanup |
| Refresh/reload | Value mới thay thế value cũ | Cần phân biệt phiên bản và reader đang dùng value cũ |

Tên cause và semantics cụ thể phụ thuộc thư viện. Caffeine có RemovalCause như EXPLICIT, REPLACED, COLLECTED, EXPIRED và SIZE. Các cache khác có thể dùng tên hoặc thời điểm thông báo khác.

Trong Caffeine, RemovalCause.wasEvicted() phân biệt removal do policy eviction với explicit removal hoặc replacement. Có thể dùng nó cho metric eviction, nhưng vẫn giữ cause chi tiết để biết entry bị loại vì size, expiration hay collection.

### 1.1. Removal listener rộng hơn eviction listener

Một removal listener thường được gọi cho nhiều loại removal, bao gồm explicit invalidation và replacement. Eviction listener, nếu thư viện cung cấp, có thể chỉ thông báo các entry bị loại bởi policy eviction.

Nếu mục tiêu là cleanup mọi value rời cache, chỉ nghe eviction event có thể bỏ sót replacement hoặc explicit removal. Nếu mục tiêu là đo eviction do capacity/expiration, cần lọc cause phù hợp.

### 1.2. Cause là lý do entry rời cache, không phải lệnh đóng resource

Một entry bị loại do EXPLICIT không có nghĩa resource chắc chắn không còn được component khác sử dụng. Một entry bị REPLACED cũng không có nghĩa value cũ và value mới sở hữu hai resource khác nhau.

Listener chỉ cung cấp thông tin về sự kiện cache. Quyết định close, release hoặc retire phải dựa trên ownership contract của ứng dụng.

## 2. Vòng đời một entry và cleanup

Một vòng đời điển hình:

~~~text
Create/load value
      |
      v
Put into cache
      |
      v
Entry resident and available to readers
      |
      +---- read / borrow / lease
      |
      v
Removal event
      |
      v
Listener receives key, old value, cause
      |
      v
Transfer cleanup ownership
      |
      v
Bounded cleanup queue
      |
      v
Worker closes/releases resource
      |
      +---- success ----> record completion
      |
      +---- transient failure ---> retry with backoff
      |
      +---- permanent failure ---> dead-letter / alert
~~~

Các bước có thể diễn ra trên nhiều thread và không nhất thiết hoàn tất cùng lúc. Entry có thể đã rời cache trong khi reader đang giữ reference đến value. Listener có thể được gọi đồng bộ hoặc bất đồng bộ tùy thư viện. Cleanup worker có thể chạy sau khi một value mới đã được put vào cùng key.

Vì vậy cần tách ba thời điểm:
- Entry không còn được cache tra cứu.
- Các borrower hiện tại không còn sử dụng value.
- Resource vật lý đã được close/release thành công.

Chỉ thời điểm cuối mới cho phép xác nhận cleanup hoàn tất.

## 3. Xác định cache có thực sự sở hữu value hay không

Trước khi cleanup value khi removal, phải xác định quyền sở hữu.

### 3.1. Cache chỉ lưu dữ liệu thông thường

Nếu value là DTO bất biến, metadata, kết quả tính toán hoặc bản sao dữ liệu, removal thường không cần gọi close. GC sẽ thu gom object khi không còn reference khác.

Ví dụ:
- Cache user profile bất biến.
- Cache kết quả parse.
- Cache configuration snapshot.
- Cache response metadata.
- Cache computed value.

Với các value này, listener có thể cập nhật metric, audit hoặc invalidation downstream. Không tạo cleanup worker chỉ để gọi GC thay ứng dụng.

### 3.2. Cache giữ resource có lifecycle riêng

Nếu value giữ tài nguyên ngoài heap hoặc có close/release rõ ràng, cleanup có thể cần thiết:
- File handle hoặc temporary file.
- Native library context.
- Direct buffer có ownership riêng.
- Subscription hoặc listener đăng ký ở hệ thống khác.
- Client/session có tài nguyên nền.
- Resource được cấp phát từ pool khác.
- GPU/device handle.

Khi put value vào cache, ownership cần được chuyển cho cache hoặc một registry quản lý vòng đời. Khi removal xảy ra, ownership chuyển sang cleanup subsystem.

### 3.3. Không đóng resource nếu caller vẫn giữ reference sử dụng

Cache removal chỉ bỏ entry khỏi map; nó không tự biết caller nào đã lấy value trước đó. Nếu reader đang dùng resource, listener gọi close ngay có thể làm reader lỗi.

Có ba hướng thiết kế:
1. Cache chỉ lưu immutable data, không lưu resource có close.
2. Reader lấy một lease/reference-counted handle; eviction đánh dấu resource retired và chỉ close khi lease cuối cùng được release.
3. Resource được quản lý bởi owner độc lập; cache chỉ lưu ID hoặc handle không sở hữu lifecycle.

Hướng thứ nhất đơn giản nhất nếu phù hợp nghiệp vụ.

## 4. Lease và retirement cho resource có borrower

Nếu cache giữ resource có thể được dùng đồng thời, cần tách eviction khỏi destruction. Khi entry bị loại, resource ngừng nhận borrower mới nhưng borrower hiện tại được phép hoàn tất.

Mô hình:

~~~text
ACTIVE
  | acquire lease
  v
ACTIVE + borrower count
  |
  | eviction / invalidate
  v
RETIRED (no new lease)
  |
  | last borrower releases
  v
CLOSE RESOURCE
~~~

Một wrapper có thể theo dõi:
- Trạng thái retired.
- Số lease đang hoạt động.
- Việc close đã bắt đầu hay chưa.
- Resource đã close thành công hay chưa.

Khi eviction xảy ra, gọi retire. Khi borrower release lease, giảm active count. Nếu resource đã retired và count về 0, chuyển ownership sang cleanup worker để close.

### 4.1. Không dùng Java reference count thay cho lease

Việc một object còn reachable không cho biết caller còn sử dụng nó hay không. GC reachability và logical borrower count là hai khái niệm khác nhau.

Dùng lease rõ ràng thay vì suy đoán qua số biến hoặc WeakReference. Mỗi lease phải có một điểm release và nên đóng idempotent để tránh decrement hai lần.

### 4.2. Close ngoài lock

Không thực hiện I/O hoặc close chậm trong synchronized block đang quản lý lease count. Dưới lock chỉ cập nhật trạng thái và quyết định có cần schedule cleanup hay không; thực hiện close sau khi nhả lock.

Nếu close chạy trong lock, một resource chậm có thể chặn acquire/release khác và biến cleanup thành contention toàn cache.

### 4.3. Replacement cùng object identity

Một tình huống nguy hiểm là put cùng một resource object vào cùng key lần nữa. Listener có thể nhận thông báo REPLACED cho value cũ, nhưng value mới vẫn trỏ đến cùng object. Nếu listener close old value ngay, entry mới cũng bị hỏng.

Các lựa chọn:
- Không cho cache thay thế entry bằng cùng resource identity.
- So sánh generation/version và chỉ close khi ownership thực sự chuyển.
- Dùng wrapper entry riêng cho từng ownership generation.
- Dùng reference-counted resource registry quản lý nhiều cache key/owner.

Không chỉ kiểm tra key; cần biết resource instance và owner generation nào đang bị retire.

## 5. Event payload và ý nghĩa value có thể null

Removal listener thường nhận key, old value và cause. Với cache hỗ trợ weak keys/weak values, garbage collector có thể thu gom key hoặc value trước khi listener được xử lý. Một số thư viện vì thế có thể gửi null cho phần đã bị collected.

Nếu resource cần close deterministic, không dùng weak value làm cơ chế lifecycle chính. Khi value đã bị GC, listener không còn object để gọi close. Weak reference phù hợp cho cache dữ liệu có thể tái tạo, không phù hợp cho resource native/file cần cleanup bắt buộc.

Luôn kiểm tra null theo contract của thư viện và không giả định listener luôn nhận đủ key/value.

## 6. Thời điểm listener được gọi phụ thuộc thư viện

Không có một quy tắc chung cho mọi cache library.

### 6.1. Caffeine

Caffeine cung cấp RemovalListener để nhận thông báo khi entry bị remove. RemovalCause giúp phân biệt explicit, replacement, collected, expired và size eviction. Caffeine hỗ trợ cấu hình executor cho các thao tác bất đồng bộ và removal notifications; default executor và chi tiết thực thi cần kiểm tra theo phiên bản đang dùng.

Caffeine cũng có API eviction listener cho trường hợp quan tâm riêng đến eviction. Cần đọc contract của đúng phiên bản để biết callback nào đồng bộ, callback nào bất đồng bộ và thread nào có thể gọi listener.

Ví dụ cấu hình removal listener:

~~~java
Cache<String, CachedResource> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .executor(notificationExecutor)
        .removalListener((String key,
                          CachedResource value,
                          RemovalCause cause) -> {
            if (value == null) {
                recordCollectedRemoval(key, cause);
                return;
            }
            cleanupDispatcher.enqueue(key, value, cause);
        })
        .build();
~~~

Ví dụ minh họa việc chuyển sự kiện đến cleanup dispatcher. notificationExecutor phải có lifecycle rõ ràng và không được shutdown khi cache còn có thể phát notification. cleanupDispatcher phải có policy khi queue đầy; không được âm thầm bỏ task.

### 6.2. Guava Cache

Guava cung cấp RemovalListener và RemovalNotification. Notifications có thể được xử lý trong maintenance path của cache, nên listener nặng có thể làm chậm thao tác cache đang kích hoạt maintenance.

Guava có tiện ích RemovalListeners.asynchronous(listener, executor) để chuyển callback sang executor. Executor và queue vẫn cần capacity, rejection policy và shutdown lifecycle phù hợp.

Ví dụ:

~~~java
RemovalListener<String, CachedValue> listener = notification ->
        cleanupDispatcher.enqueue(
                notification.getKey(),
                notification.getValue(),
                notification.getCause());

RemovalListener<String, CachedValue> asynchronous =
        RemovalListeners.asynchronous(listener, notificationExecutor);
~~~

Đây là wrapper để thực thi callback trên executor; nó không tự cung cấp durable delivery, retry hoặc ownership lease cho resource.

Không giả định listener của Guava có timing giống Caffeine. Kiểm tra đúng version và test callback trong workload thực tế.

### 6.3. Custom cache hoặc framework wrapper

Một wrapper có thể:
- Gọi listener ngay trên thread put/remove.
- Gom notification rồi phát khi maintenance.
- Gửi event qua executor.
- Gửi event theo batch.
- Chỉ phát eviction cause, không phát explicit removal.
- Không bảo đảm thứ tự callback.

Viết adapter nhỏ quanh API để chuẩn hóa semantics nội bộ, nhưng giữ lại cause và event ID/version để debug. Không giấu đi sự khác biệt quan trọng giữa synchronous và asynchronous notification.

## 7. Listener phải ngắn và an toàn khi chạy đồng thời

Listener có thể chạy trên thread thực hiện cache operation, thread maintenance hoặc executor do thư viện quản lý. Nếu callback thực hiện close socket, delete file, gọi remote API hoặc chờ Future, nó có thể giữ thread quan trọng.

Listener nên:
1. Kiểm tra event và ownership.
2. Tạo cleanup task nhỏ.
3. Chuyển task sang dispatcher/queue.
4. Ghi metric tối thiểu.
5. Trả về nhanh.

Listener cần thread-safe nếu thư viện có thể gọi đồng thời. Không giữ mutable map/list không đồng bộ trong callback. Không giả định event đến đúng thứ tự theo key khi callback bất đồng bộ.

Notification không phải transaction bền vững cùng thao tác put/remove. Nếu process dừng trước khi callback hoàn tất, listener in-memory không bảo đảm cleanup external sẽ được chạy. Listener exception cũng không rollback entry đã remove; cách library xử lý exception phụ thuộc implementation.

Nếu cleanup là nghĩa vụ không được mất, cần ghi cleanup intent bền vững hoặc có reconciliation độc lập.

### 7.1. Không gọi lại cache theo cách gây recursion

Listener gọi cache.invalidate hoặc put lại cùng key có thể tạo chuỗi removal event lồng nhau hoặc recursion khó kiểm soát. Tránh cập nhật cùng cache từ listener trừ khi API và semantics đã được thiết kế rõ.

Nếu cần cập nhật metadata, dùng registry hoặc event processor riêng, có idempotency và không làm thay đổi cache trong callback.

### 7.2. Không chặn event loop

Nếu cache được truy cập từ Netty event loop hoặc thread xử lý request, listener đồng bộ mà gọi resource.close có thể block event loop. Một close có thể chờ network, file system hoặc native call.

Chuyển cleanup sang worker riêng và giới hạn queue. Không dùng CallerRunsPolicy một cách vô điều kiện vì khi worker pool đầy, cleanup có thể chạy ngay trên thread cache/event loop.

## 8. Thiết kế cleanup dispatcher bất đồng bộ

Một cleanup dispatcher có thể gồm:
- Notification executor của cache library.
- Bounded queue chứa CleanupTask.
- Worker pool chuyên cleanup.
- Retry scheduler.
- Durable pending store hoặc dead-letter store.
- Metrics và alert.

~~~text
Cache removal
     |
     v
Removal listener
     |
     v
CleanupTask (resource ID, key, cause, generation)
     |
     v
Bounded queue
     |
     +---- accepted ----> cleanup worker
     |
     +---- full/rejected ---> durable pending / overflow path
                                   |
                                   v
                             retry worker
~~~

Task nên chứa đủ thông tin để cleanup độc lập, nhưng tránh capture cả object graph lớn không cần thiết. Nếu cần resource object để close, giữ reference có chủ đích và tính nó vào pending memory budget.

### 8.1. Bounded queue

Queue không giới hạn chỉ chuyển leak từ cache sang cleanup subsystem. Nếu eviction rate lớn hơn cleanup rate, task và resource cũ sẽ tích tụ.

Giới hạn:
- Số cleanup task pending.
- Tổng byte hoặc ước lượng footprint của resource pending.
- Số worker đồng thời.
- Thời gian tối đa một cleanup operation.
- Số retry và thời gian giữ task.

Nếu queue gần đầy, cần giảm admission/tạo resource, tăng cleanup capacity trong giới hạn dependency hoặc ghi task vào durable store.

### 8.2. Xử lý queue đầy và executor rejection

Không dùng DiscardPolicy hoặc DiscardOldestPolicy cho cleanup task vì có thể làm mất trách nhiệm release resource.

Các lựa chọn:
- Ghi cleanup intent vào durable outbox/journal.
- Đưa vào overflow queue có giới hạn và cảnh báo.
- Retry enqueue qua scheduler có giới hạn.
- Thực hiện cleanup đồng bộ chỉ khi operation đã được chứng minh nhanh, an toàn và không chạy trên event loop/lock quan trọng.
- Từ chối tạo resource mới khi cleanup backlog vượt ngưỡng.

CallerRunsPolicy có thể khiến listener chạy cleanup trên thread cache operation; chỉ dùng khi đã chấp nhận rõ latency và thread context đó.

### 8.3. Durable cleanup record

Nếu resource tồn tại ngoài process hoặc cleanup là nghĩa vụ không được mất khi restart, queue in-memory chưa đủ. Lưu cleanup intent với:
- Resource ID ổn định.
- Resource generation/version.
- Loại resource và endpoint/namespace.
- Removal cause.
- Timestamp và attempt count.
- Trạng thái pending/running/completed/dead-letter.

Worker đọc record, thực hiện cleanup idempotent rồi đánh dấu completed. Không lưu secret hoặc credential thô trong record; dùng reference đến secret manager.

Record bền vững không thể giữ một Java object hoặc native pointer qua process restart. Nó chỉ phục hồi được cleanup khi chứa locator/generation đủ để worker tìm lại resource ở hệ thống đích hoặc mở lại handle. Với resource local chỉ tồn tại trong address space, durable record không thể gọi close trên object đã mất; process exit thường thu hồi memory ở mức OS, còn cleanup external cần locator và protocol riêng.

### 8.4. Backpressure khi cleanup chậm

Theo dõi removal rate và cleanup completion rate. Nếu pending tăng kéo dài:
- Giảm tốc độ tạo resource/cache admission.
- Hạ giới hạn concurrency của producer.
- Tăng worker chỉ khi downstream chịu được.
- Chuyển cleanup sang batch API nếu hỗ trợ.
- Cảnh báo khi resource giữ quá lâu.
- Áp dụng hard limit cho số resource mới.

Không tăng worker vô hạn: cleanup có thể làm quá tải filesystem, database, remote service hoặc native runtime.

## 9. Cleanup phải idempotent

Cleanup có thể được retry sau timeout hoặc process restart. Một lệnh close/delete có thể thành công ở hệ thống đích nhưng acknowledgement bị mất. Retry khi đó có thể thấy resource đã biến mất.

Thiết kế cleanup idempotent:
- Xóa file bằng delete-if-exists nếu semantics phù hợp.
- Close handle nhiều lần chỉ khi API cho phép hoặc wrapper bảo vệ.
- Dùng resource ID + generation để tránh đóng resource mới cùng tên.
- Ghi trạng thái completed theo idempotency key.
- Phân biệt already-closed với lỗi thật.
- Không retry lỗi permanent vô hạn.

Một AtomicBoolean trong process chỉ chống double cleanup trong cùng wrapper; nó không thay thế idempotency khi task được ghi bền vững rồi chạy lại sau restart.

### 9.1. Resource name có thể được tái sử dụng

Giả sử cache key A từng trỏ tới file path /tmp/A, rồi file mới được tạo lại cùng path. Cleanup task cũ chạy trễ có thể xóa nhầm file mới.

Dùng unique resource ID hoặc generation token, không chỉ dựa trên key/path có thể tái sử dụng. Khi cleanup, xác minh generation trước khi xóa.

### 9.2. Cleanup theo thứ tự phụ thuộc

Một resource có thể phụ thuộc resource khác:
- Subscription cần cancel trước khi connection đóng.
- Buffer phải không còn được I/O sử dụng trước khi recycle.
- Temp file chỉ xóa sau khi channel đóng.
- Child native object phải close trước parent context.

Cleanup task phải tuân theo dependency order. Nếu nhiều task cleanup cùng một graph, dùng owner aggregate hoặc coordinator để tránh đóng parent quá sớm.

## 10. Xử lý exception và retry

Cleanup exception không nên làm mất lỗi nghiệp vụ ban đầu hoặc làm listener chết mà không có quan sát.

Phân loại:
- Transient: timeout tạm thời, remote unavailable, file busy có thể retry.
- Already completed: resource đã đóng/xóa, coi là thành công nếu contract cho phép.
- Permanent: invalid resource ID, permission denied không thể tự hồi phục, incompatible state.
- Unknown: cần giữ task và cảnh báo thay vì bỏ.

Retry có backoff và jitter, giới hạn attempt, tổng thời gian và queue size. Khi hết retry:
- Chuyển dead-letter.
- Ghi resource ID và cause.
- Alert owner.
- Giữ trạng thái để operator xử lý.
- Không đánh dấu completed giả.

### 10.1. Không retry close trên mọi exception một cách mù quáng

Một API close có thể không idempotent; gọi lần hai có thể ném exception hoặc gây side effect khác. Wrapper cleanup cần biết trạng thái resource và loại exception. Đối với resource local, có thể mark close-started và chỉ một worker thực hiện; đối với resource remote, cần idempotency token.

### 10.2. Timeout cho cleanup

Cleanup worker cũng cần timeout. Một native close hoặc remote delete có thể block vô hạn và chiếm worker. Đặt deadline cho từng operation và tổng retry. Nếu API không hỗ trợ cancellation thật sự, cô lập operation trong executor có giới hạn và đánh dấu trạng thái stuck; không giả định interrupt luôn dừng native call.

## 11. Replacement, refresh và versioning

Cache thường thay value cùng key:
- Config reload.
- Refresh sau TTL.
- Recompute khi source thay đổi.
- Put mới ghi đè value cũ.

Listener của value cũ có thể chạy sau khi value mới đã được dùng. Nếu cleanup chỉ dựa vào key, nó có thể xóa hoặc đóng nhầm resource mới.

Mỗi entry/resource nên có generation:
~~~text
key = customer:42
generation = 17 -> old resource
generation = 18 -> new resource
~~~

Cleanup task generation 17 chỉ được phép đóng resource generation 17. Không dùng key đơn độc để tìm resource hiện tại rồi close.

### 11.1. Refresh không phải eviction ngay lập tức

Một số cache hỗ trợ refresh bất đồng bộ và có thể tiếp tục trả value cũ trong lúc load value mới. Khi refresh hoàn tất, value cũ mới bị replace. Cleanup listener phải chờ đúng removal event và tôn trọng reader lease của value cũ.

Không đóng value cũ ngay khi bắt đầu refresh nếu caller vẫn có thể nhận nó.

### 11.2. TTL không đảm bảo callback đúng thời điểm tuyệt đối

Nhiều cache thực hiện expiration bằng maintenance khi có thao tác hoặc scheduler. Entry quá TTL có thể chưa được physically removed ngay lập tức. Nếu resource cần cleanup đúng deadline, không dựa riêng vào lazy expiration; dùng scheduler hoặc lifecycle registry riêng và vẫn có idempotency.

## 12. Weak/soft references và cleanup resource

Weak/soft values hữu ích khi cache chỉ là tối ưu hóa và value có thể được tái tạo. Nhưng nếu value cần close, release hoặc xóa external resource, weak/soft reference có thể làm mất đối tượng trước khi listener có thể gọi cleanup.

Với resource có native handle, file, subscription hoặc remote allocation:
- Dùng strong reference cho đến khi cleanup được schedule.
- Dùng explicit invalidation/expiration và ownership registry.
- Không dùng GC làm trigger duy nhất cho close.
- Nếu bắt buộc có Cleaner/PhantomReference, xem đó là safety net, không phải lifecycle chính.

GC không đảm bảo thời điểm chạy; process có thể dừng trước khi cleanup hook chạy. Tài nguyên quan trọng cần cleanup deterministic và durable recovery.

## 13. Cache value dùng chung ở nhiều key

Cùng một object có thể được lưu dưới nhiều key hoặc được nhiều cache tham chiếu. Nếu mỗi removal listener đều close value, lần removal đầu có thể phá hỏng entry còn lại.

Các hướng:
- Không lưu cùng closeable object ở nhiều entry.
- Dùng resource registry với reference count/owner token.
- Cache ID, mỗi ID trỏ tới resource do registry sở hữu.
- Dùng immutable shared data không cần close.
- Tách ownership khỏi cache entry.

Khi dùng registry, mỗi entry acquire một owner token và removal release token. Resource chỉ close khi registry không còn owner nào và không còn active lease.

## 14. Ví dụ Caffeine: chuyển notification sang cleanup dispatcher

Ví dụ sau minh họa listener ngắn, kiểm tra null và chuyển task sang dispatcher:

~~~java
Cache<String, ManagedResource> cache = Caffeine.newBuilder()
        .maximumSize(5_000)
        .executor(notificationExecutor)
        .removalListener((String key,
                          ManagedResource value,
                          RemovalCause cause) -> {
            if (value == null) {
                metrics.recordCollectedRemoval(cause);
                return;
            }

            CleanupTask task = new CleanupTask(
                    value.resourceId(),
                    value.generation(),
                    key,
                    cause);

            cleanupDispatcher.enqueue(task, value);
        })
        .build();
~~~

Ví dụ giả định:
- notificationExecutor được cấu hình và giữ sống trong thời gian cache hoạt động.
- cleanupDispatcher có bounded queue, overflow policy và worker lifecycle riêng.
- ManagedResource được cache sở hữu hoặc có registry xác định owner.
- CleanupTask mang generation để tránh xóa nhầm resource mới.
- Listener không gọi close trực tiếp.

Trong một số API/version, callback có thể nhận key hoặc value null khi weak reference được collected. Nếu resource bắt buộc cleanup, không cấu hình weak values cho loại entry đó.

### 14.1. Listener không nên nuốt lỗi enqueue

enqueue cần trả kết quả hoặc ném exception rõ. Nếu queue đầy, dispatcher phải ghi durable pending hoặc chuyển sang overflow path đã thiết kế. Không catch rồi bỏ qua RejectedExecutionException.

Ví dụ policy ở mức khái niệm:

~~~java
void enqueue(CleanupTask task, ManagedResource resource) {
    if (queue.offer(new PendingCleanup(task, resource))) {
        metrics.queued();
        return;
    }

    durableCleanupStore.append(task);
    metrics.overflowed();
}
~~~

durableCleanupStore.append phải có semantics bền vững và lỗi của nó phải được quan sát. Nếu cả queue lẫn durable store đều thất bại, hệ thống phải báo lỗi vận hành nghiêm trọng; không thể tuyên bố cleanup đã được đảm bảo.

## 15. Shutdown cache và cleanup worker

Shutdown cần drain theo thứ tự để không mất removal notifications hoặc cleanup tasks.

Một trình tự tổng quát:
1. Ngừng nhận request mới và ngừng put/update cache.
2. Dừng producer tạo resource mới.
3. Invalidate entries cần cleanup theo policy.
4. Gọi maintenance/cleanUp nếu thư viện yêu cầu để xử lý expiration/removal pending.
5. Chờ notification executor xử lý hết callbacks đã submit.
6. Chờ cleanup queue drain trong deadline.
7. Shutdown cleanup workers sau khi notification source đã dừng.
8. Persist task còn pending vào durable store.
9. Đóng resource registry và các dependency theo thứ tự.
10. Ghi metric và log cleanup failure còn tồn tại.

Không shutdown notification executor trước khi cache phát xong callback. Nếu cleanup worker dừng trước notification executor, callback đến muộn có thể enqueue vào worker đã đóng.

### 15.1. Cache invalidateAll không đồng nghĩa cleanup đã xong

invalidateAll loại entry khỏi cache theo API, nhưng notification có thể được xử lý đồng bộ, deferred hoặc bất đồng bộ tùy thư viện. cleanUp có thể chạy maintenance nhưng không nhất thiết đợi mọi task cleanup do listener dispatch hoàn tất.

Cần quản lý executor và pending task count riêng. Chỉ báo shutdown hoàn tất khi:
- Cache không còn entry cần xử lý.
- Notification callbacks đã kết thúc.
- Cleanup queue đã drain hoặc task còn lại được persist.
- Resource owner đã đóng đúng contract.

### 15.2. Deadline shutdown

Không chờ cleanup vô hạn. Đặt tổng deadline:
- Chờ graceful drain trong một khoảng.
- Hết hạn thì persist task còn pending.
- Không xóa durable record chưa hoàn tất.
- Để janitor/worker khởi động lần sau tiếp tục.
- Alert nếu có resource local không thể tồn tại qua process exit.

Đối với resource local như direct buffer hoặc native handle, process exit sẽ thu hồi address space ở mức OS, nhưng external resource như subscription, remote lease hoặc temporary file có thể tồn tại sau process. Cần recovery strategy riêng cho từng loại.

## 16. Metrics và cảnh báo

| Metric | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| cache_removal_total{cause} | Số removal theo cause | Thay đổi đột biến |
| cache_eviction_total | Số eviction do policy | Capacity/TTL pressure tăng |
| cleanup_enqueued_total | Task cleanup đã enqueue | So với completion rate |
| cleanup_pending | Số task đang chờ | Tăng kéo dài |
| cleanup_pending_bytes | Footprint ước lượng của resource chờ | Vượt memory budget |
| cleanup_duration | Thời gian cleanup | p95/p99 tăng |
| cleanup_failure_total | Cleanup thất bại | Tăng hoặc có permanent failure |
| cleanup_retry_total | Số lần retry | Retry storm |
| cleanup_dead_letter | Task không thể tự phục hồi | Bất kỳ task critical nào |
| cleanup_queue_rejected | Queue đầy/rejection | Khác 0 kéo dài |
| retired_resource_count | Resource chờ borrower kết thúc | Không giảm |
| active_lease_count | Borrower đang sử dụng resource | Lease quá lâu |
| oldest_pending_cleanup_age | Tuổi task cũ nhất | Vượt SLA |
| resource_close_duration | Thời gian close thực tế | Stuck close |
| cache_entry_weight | Tổng weight trong cache | Gần maximum weight |

Gắn removal cause, cache name, resource type và generation vào metric/log. Tránh dùng key có cardinality cao hoặc chứa dữ liệu nhạy cảm làm metric label; đưa chi tiết vào structured log có kiểm soát.

### 16.1. So sánh removal rate và cleanup rate

Nếu removal rate lớn hơn cleanup completion rate trong thời gian dài, pending backlog tăng. Có thể ước lượng:

~~~text
backlog_growth = removal_rate - cleanup_completion_rate
~~~

Nếu backlog tăng, xem queue depth, worker saturation, cleanup duration và dependency latency. Tăng worker chỉ khi resource đích chịu được thêm concurrency.

### 16.2. Theo dõi resource còn sống sau eviction

Một entry có thể đã bị evict nhưng resource vẫn tồn tại vì:
- Reader lease chưa release.
- Cleanup task đang pending.
- Cleanup retry.
- Listener notification bị trì hoãn.
- Durable record đang chờ janitor.

Theo dõi tuổi từ removal đến cleanup completion để biết resource retention thực tế.

## 17. Kiểm thử eviction listener và cleanup

Test cần bao phủ nhiều nguyên nhân và race:

| Test case | Điều cần xác nhận |
| --- | --- |
| Explicit invalidate | Listener nhận đúng cause và cleanup được schedule |
| Replacement | Value cũ cleanup, value mới vẫn dùng được |
| Size/weight eviction | Cleanup không block cache operation |
| Expiration | Entry hết hạn được xử lý theo maintenance semantics |
| Weak value collected | Null handling đúng; không trông chờ close resource đã mất |
| Listener concurrent | Dispatcher và metrics thread-safe |
| Cleanup exception | Retry hoặc dead-letter đúng policy |
| Queue full | Task không bị drop |
| Same resource identity | Không close resource vẫn được entry mới dùng |
| Active borrower | Eviction retire; close sau lease cuối |
| Shutdown | Notification và cleanup queue drain/persist |
| Duplicate task | Idempotency ngăn close/delete sai |
| Resource generation reuse | Cleanup cũ không đụng resource mới |

Với Caffeine hoặc Guava, dùng test executor controllable để xác minh callback timing mà không phụ thuộc sleep dài. Chạy maintenance/cleanUp theo API và chờ executor/task completion bằng latch hoặc future có timeout.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nhầm removal với eviction | Bỏ sót replacement/explicit removal | Chọn listener và lọc cause đúng |
| Close resource ngay trong listener | Chặn cache thread hoặc event loop | Dispatch cleanup bất đồng bộ |
| Cho rằng entry rời cache thì không còn reader | Use-after-close | Lease/retirement hoặc cache immutable data |
| Bỏ qua REPLACED cùng object identity | Đóng resource mới vẫn đang dùng | Generation/registry ownership |
| Dùng weak value cho native resource | Listener không còn value để close | Strong ownership và explicit lifecycle |
| Cleanup queue không giới hạn | Backlog giữ resource và memory | Bounded queue và byte budget |
| Dùng DiscardPolicy | Mất cleanup task | Durable overflow/retry |
| CallerRuns không kiểm soát | Cleanup chạy trên cache/event loop thread | Dedicated worker và overflow path |
| Listener không thread-safe | Race trong registry/counter | Đồng bộ hoặc state machine an toàn |
| Retry close vô hạn | Retry storm và backlog | Backoff, attempt limit, dead-letter |
| Shutdown worker quá sớm | Callback đến muộn bị mất | Drain notification trước cleanup worker |
| Tin invalidateAll nghĩa cleanup hoàn tất | Resource còn pending | Track callback và task riêng |
| Dùng key để xóa resource có thể tái sử dụng | Cleanup cũ xóa resource mới | Resource ID + generation |
| Dựa vào GC để đóng resource | Cleanup không xác định thời điểm | Explicit ownership và durable cleanup |

## 19. Checklist triển khai

- [ ] Xác định listener cần removal hay chỉ eviction.
- [ ] Phân loại removal cause: explicit, replaced, size, expired, collected.
- [ ] Xác định cache có sở hữu resource hay chỉ lưu reference.
- [ ] Không gọi close nếu borrower còn lease.
- [ ] Dùng retirement/reference count cho resource có nhiều borrower.
- [ ] Không lưu cùng closeable resource ở nhiều entry nếu không có registry.
- [ ] Không dùng weak/soft value cho resource cần deterministic cleanup.
- [ ] Listener thread-safe, ngắn và không block event loop/cache maintenance.
- [ ] Bounded queue giới hạn task và pending bytes.
- [ ] Queue full/rejection có durable overflow hoặc policy không mất task.
- [ ] Cleanup idempotent theo resource ID/generation.
- [ ] Retry có backoff, deadline và dead-letter.
- [ ] Close ngoài lock và chỉ sau khi borrower cuối hoàn tất.
- [ ] Theo dõi removal rate, cleanup rate, queue age và close duration.
- [ ] Shutdown theo thứ tự cache notification -> cleanup worker -> dependency.
- [ ] Persist task còn pending trước khi process exit.
- [ ] Test replacement, expiration, queue full, concurrent reader và shutdown.

Eviction listener là tín hiệu rằng cache entry đã rời khỏi cache; nó không tự chứng minh resource đã hết người dùng hoặc đã được giải phóng. Một thiết kế an toàn xác định ownership khi put, phân loại removal cause, retire resource khi có borrower, chuyển cleanup sang worker có giới hạn và bảo đảm task không bị mất khi queue đầy hoặc process shutdown. Khi cleanup idempotent, có retry/dead-letter và metrics theo dõi từ removal đến completion, cache có thể giữ dữ liệu lâu dài mà không biến eviction thành nguồn leak, use-after-close hoặc backlog bất tận.
