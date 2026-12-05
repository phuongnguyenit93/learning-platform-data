# Ownership và cleanup của giá trị cache chứa tài nguyên đóng được

Cache thường được dùng để giữ lại dữ liệu hoặc object có chi phí tạo cao. Nhưng một cache có thể lưu cả giá trị sở hữu tài nguyên hệ điều hành hoặc native resource như FileChannel, client SDK, HTTP client, session protocol, memory segment hoặc một wrapper có phương thức close(). Khi một entry bị thay thế, hết hạn, invalidate hoặc cache shutdown, giá trị đó cần được cleanup đúng cách.

Khó khăn xuất hiện khi cache đang giữ một resource nhưng caller cũng đang sử dụng nó. Nếu eviction gọi close() ngay, caller có thể gặp lỗi giữa thao tác. Nếu không close khi entry bị loại bỏ, socket, file descriptor, thread, direct memory hoặc session có thể bị giữ vô thời hạn. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cache chứa resource đóng được phải có ownership contract, cơ chế lease cho borrower và quy trình retire/close rõ ràng.

## 1. Cache dữ liệu và cache resource có lifecycle khác nhau

Cache dữ liệu thông thường thường lưu object immutable hoặc value có thể bỏ đi mà không cần cleanup đặc biệt. Khi entry bị evict, GC sẽ thu hồi object nếu không còn reference.

Cache resource có thêm nghĩa vụ:

- FileChannel giữ file descriptor và native state.
- HTTP client hoặc SDK client có thể giữ connection pool, thread, TLS session và socket.
- Session protocol có thể giữ socket, authentication state và server-side session.
- MemorySegment hoặc wrapper native có thể giữ vùng nhớ cần đóng.
- Resource wrapper có thể sở hữu nhiều tài nguyên con và phải đóng theo thứ tự.

Vì vậy, eviction của resource cache không chỉ là xóa key khỏi map. Nó là chuyển resource từ trạng thái có thể được mượn sang trạng thái retired, sau đó close khi không còn borrower.

## 2. Xác định cache có thực sự sở hữu value hay không

Trước khi thiết kế cleanup, phải xác định quyền sở hữu:

| Trường hợp | Cache có ownership? | Khi evict |
|---|---|---|
| Cache tự tạo FileChannel và giữ để tái sử dụng | Có | Retire và close channel |
| Cache nhận resource từ factory rồi quản lý toàn bộ lifecycle | Có | Retire và close theo contract |
| Cache chỉ lưu reference tới singleton do application container sở hữu | Không | Chỉ xóa entry; container đóng resource |
| Cache lưu một pooled Connection đang được borrower mượn từ JDBC pool | Thông thường không | Trả lease về pool qua close theo JDBC contract; không đóng pool |
| Cache lưu InputStream của một request | Thường là thiết kế sai | Không kéo dài stream theo cache lifetime |

Một object có phương thức close() không tự động có nghĩa cache được phép gọi close(). Chỉ owner mới có quyền kết thúc lifecycle. Ghi rõ cache sở hữu resource, chỉ mượn resource, hay chỉ giữ một reference không sở hữu.

## 3. Chọn đúng loại giá trị để cache

Một số resource phù hợp để giữ lâu:

- HTTP client thread-safe có connection pool nội bộ.
- SDK client dùng chung theo cấu hình hoặc endpoint.
- FileChannel dùng cho một file được chia sẻ theo contract thread-safety.
- Connection factory, DataSource hoặc client channel quản lý connection riêng.
- Parser, compiled schema hoặc object có native resource và lifecycle được thiết kế để chia sẻ.

Một số resource thường không nên cache trực tiếp:

- InputStream hoặc response body gắn với một request cụ thể.
- JDBC Connection đang mượn từ pool.
- Statement, ResultSet hoặc transaction đang mở.
- Socket/Channel gắn với một phiên giao tiếp ngắn hạn mà nhiều caller không thể chia sẻ.
- Buffer hoặc lease đã được trả về pool.

Với những trường hợp ngắn hạn, cache factory/client hoặc dữ liệu đã đọc thay vì cache resource đang giữ trạng thái của một operation.

## 4. Cache không làm value trở thành thread-safe

Concurrent cache bảo vệ cấu trúc map và các thao tác cập nhật entry theo contract của nó. Nó không tự làm resource value an toàn khi nhiều thread cùng gọi.

Ví dụ, một FileChannel có thể hỗ trợ một số thao tác đồng thời nhưng position của channel dùng chung có thể gây tranh chấp nếu nhiều caller thay đổi vị trí. Một HTTP client có thể thread-safe trong khi một request builder hoặc mutable session bên trong không thread-safe.

Cần kiểm tra contract của resource:

- Có được chia sẻ đồng thời không?
- Có cần một borrower độc quyền không?
- Có state mutable theo request không?
- Có thể reset trước khi tái sử dụng không?
- Close có ảnh hưởng đến mọi caller đang sử dụng không?

Nếu value không thread-safe, cache có thể giữ factory hoặc pool của resource thay vì chia sẻ cùng một instance.

## 5. Ba vòng đời cần phân biệt

Một resource cache có ít nhất ba vòng đời:

1. **Cache entry lifetime:** từ khi publish vào cache đến khi bị replace, invalidate, expire hoặc evict.
2. **Resource lifetime:** từ khi resource được tạo đến khi close hoàn tất.
3. **Borrower lifetime:** từ khi caller nhận quyền sử dụng đến khi trả lease.

Ba vòng đời này không nhất thiết kết thúc cùng lúc. Entry có thể đã bị remove khỏi cache nhưng resource còn sống vì borrower đang sử dụng. Resource chỉ được close khi cache đã retire nó và số borrower đang hoạt động về 0.

Đây là lý do cần tách thao tác remove khỏi thao tác close.

## 6. State model cho một cache-owned resource

Một state model đơn giản:

| Trạng thái | Ý nghĩa | Có thể acquire mới? |
|---|---|---|
| CREATED | Resource vừa được tạo, chưa publish | Chỉ owner tạo |
| ACTIVE | Entry đang được cache giữ | Có |
| RETIRED | Đã bị remove/replace/expire, đang chờ borrower kết thúc | Không |
| CLOSING | Close đã được bắt đầu | Không |
| CLOSED | Cleanup đã hoàn tất hoặc đã kết thúc theo policy | Không |

Chuyển trạng thái chính:

~~~text
CREATED -> ACTIVE -> RETIRED -> CLOSING -> CLOSED
                    ^
                    |
          invalidate / replace / expire
~~~

Nếu entry đang có borrower, RETIRED sẽ chờ borrower cuối cùng release lease rồi mới chuyển sang CLOSING. Không đưa entry RETIRED trở lại cache.

## 7. Vì sao eviction không nên close ngay?

Giả sử request A lấy một HTTP client hoặc FileChannel từ cache. Trong lúc A đang dùng, cache expire entry và gọi close() ngay. Request A có thể gặp:

- IOException khi đang đọc/ghi.
- Connection reset hoặc request thất bại.
- IllegalStateException do client đã shutdown.
- Native memory hoặc channel state bị giải phóng trong lúc đang truy cập.

Eviction chỉ cho biết cache không muốn cấp resource đó cho borrower mới. Nó không chứng minh borrower cũ đã kết thúc.

Giải pháp là retire resource để chặn acquire mới, nhưng trì hoãn close đến khi mọi lease đang tồn tại được trả.

## 8. Lease là hợp đồng sử dụng resource

Thay vì trả raw resource cho caller, cache có thể trả một lease AutoCloseable:

~~~java
try (ResourceLease<FileChannel> lease = cache.acquire(key)) {
    FileChannel channel = lease.value();
    readFrom(channel);
}
~~~

Lease đại diện cho một quyền sử dụng tạm thời. Khi caller đóng lease, borrower count giảm. Nếu entry đã retired và đây là borrower cuối cùng, resource được close.

Hợp đồng cần quy định:

- Caller phải đóng lease trong mọi đường thành công/lỗi.
- Caller không được dùng resource sau khi lease đóng.
- Caller không tự close resource nếu cache là owner.
- Nếu cần dùng resource trong task bất đồng bộ, lease phải sống đến khi task kết thúc.
- Không lưu raw resource ra ngoài lease lifetime.

## 9. Ví dụ ResourceEntry trì hoãn close đến borrower cuối

Đoạn code sau minh họa một entry sở hữu resource AutoCloseable. Các phương thức đồng bộ hóa state transition; thao tác close được thực hiện ngoài synchronized block để tránh giữ monitor trong lúc close có thể block.

~~~java
final class ResourceEntry<T extends AutoCloseable> {
    private final T resource;
    private int borrowers;
    private boolean retired;
    private boolean closeStarted;

    ResourceEntry(T resource) {
        this.resource = Objects.requireNonNull(resource);
    }

    synchronized ResourceLease<T> acquire() {
        if (retired || closeStarted) {
            throw new IllegalStateException("Resource is retired");
        }
        borrowers++;
        return new ResourceLease<>(this, resource);
    }

    void releaseBorrower() throws Exception {
        T closeTarget = null;

        synchronized (this) {
            if (borrowers <= 0) {
                throw new IllegalStateException("Unbalanced lease release");
            }

            borrowers--;
            if (retired && borrowers == 0 && !closeStarted) {
                closeStarted = true;
                closeTarget = resource;
            }
        }

        if (closeTarget != null) {
            closeTarget.close();
        }
    }

    void retire() throws Exception {
        T closeTarget = null;

        synchronized (this) {
            retired = true;
            if (borrowers == 0 && !closeStarted) {
                closeStarted = true;
                closeTarget = resource;
            }
        }

        if (closeTarget != null) {
            closeTarget.close();
        }
    }
}
~~~

Lease bảo vệ mỗi lần acquire khỏi bị release lặp:

~~~java
final class ResourceLease<T extends AutoCloseable>
        implements AutoCloseable {

    private final ResourceEntry<T> entry;
    private final T value;
    private final AtomicBoolean closed = new AtomicBoolean();

    ResourceLease(ResourceEntry<T> entry, T value) {
        this.entry = entry;
        this.value = value;
    }

    T value() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            entry.releaseBorrower();
        }
    }
}
~~~

Đây là mẫu minh họa ownership, cần bổ sung logging/metrics và policy close failure cho production. Caller không được gọi close() trực tiếp trên value; chỉ đóng lease. Không gọi lease.close() đồng thời với thao tác đang dùng value. Cache phải gọi retire() đúng một lần khi entry bị loại bỏ; phương thức đã idempotent về mặt state nhưng không thay thế quản lý lỗi cleanup.

## 10. Race giữa acquire và eviction

Một race thường gặp:

1. Thread A tìm thấy entry ACTIVE.
2. Thread B evict entry và retire resource.
3. Thread A tăng borrower count sau khi resource đã retired.
4. Thread A nhận resource đã đóng hoặc sắp đóng.

Phải đồng bộ kiểm tra trạng thái và tăng borrower count như một thao tác nguyên tử. Trong ví dụ ResourceEntry, cả kiểm tra retired và borrowers++ diễn ra trong cùng synchronized block.

Không làm theo cách đọc cờ active rồi tăng counter ở hai thao tác riêng biệt. Việc đó tạo cửa sổ race giữa kiểm tra và retire.

Nếu cache API trả raw value trước khi gọi acquire(), lease protocol đã quá muộn. Cần tích hợp acquire với bước lấy entry để reference được giữ trước khi entry có thể bị retire.

## 11. Eviction, expiration và invalidation phải đi qua cùng cleanup path

Một cache có thể loại entry vì:

- TTL hết hạn.
- Idle time vượt ngưỡng.
- Maximum size/weight đạt giới hạn.
- Explicit invalidate(key).
- Clear toàn cache.
- Refresh thay thế value cũ.
- Resource bị đánh dấu unhealthy.
- Application shutdown.

Tất cả đường loại bỏ cần gọi cùng một hàm retire. Tránh chỉ cleanup trong invalidate() nhưng quên cleanup trong eviction listener hoặc refresh path.

TTL và expire-after-access chỉ quyết định khi nào entry đủ điều kiện bị loại. Chúng không tự đóng resource nếu cache implementation không có removal callback hoặc cleanup integration phù hợp.

## 12. Replace và refresh: resource cũ phải được retire

Khi cập nhật một key với resource mới:

1. Tạo resource mới.
2. Xác minh resource mới sẵn sàng.
3. Publish entry mới một cách atomic.
4. Retire entry cũ.
5. Close resource cũ khi borrower cuối trả lease.

Không retire resource cũ trước khi resource mới sẵn sàng nếu hệ thống cần luôn có một entry hoạt động. Ngược lại, không bỏ reference tới resource cũ mà không gọi retire; cache không còn giữ entry nhưng native resource vẫn có thể sống.

Nếu refresh thất bại, giữ resource cũ theo policy nếu nó vẫn healthy; không đóng value cũ chỉ vì lần tạo mới thất bại.

## 13. Resource tạo ra nhưng không được publish cũng phải close

Cache loader có thể tạo resource trong khi một thread khác đã thắng cuộc đua publish cùng key. Resource candidate thua cuộc không được đưa vào cache nhưng vẫn đã mở socket/file hoặc cấp phát native memory.

Ví dụ:

~~~java
ResourceEntry<Client> candidate =
        new ResourceEntry<>(clientFactory.create(key));

ResourceEntry<Client> existing =
        entries.putIfAbsent(key, candidate);

if (existing != null) {
    candidate.retire();
    return existing.acquire();
}

return candidate.acquire();
~~~

Ví dụ lược bỏ xử lý exception và synchronization của cache. Nếu putIfAbsent không publish candidate, creator vẫn sở hữu candidate và phải retire/close nó. Không chỉ bỏ reference rồi trông chờ GC khi resource có close() xác định.

Với cache loader có cơ chế atomic load, hãy đọc contract xem loader có thể chạy nhiều lần hay không và ai chịu trách nhiệm đóng kết quả thua cuộc.

## 14. Close failure cần được quan sát

close() có thể ném IOException hoặc exception khác. Nếu eviction callback không thể ném exception ra caller, lỗi cleanup cần được ghi nhận.

Một policy rõ ràng nên:

- Đánh dấu resource đã chuyển sang CLOSING/CLOSED theo state model.
- Thực hiện close đúng một lần.
- Log resource key/type và nguyên nhân eviction, tránh ghi secret.
- Tăng cleanup failure counter.
- Ghi nhận thời gian close và exception.
- Có policy retry riêng nếu resource contract cho phép retry close.

Không tự động đưa resource đã close thất bại trở lại ACTIVE. Nó có thể ở trạng thái không xác định. Retry close chỉ nên làm khi API resource nói rõ thao tác có thể retry an toàn.

## 15. Cleanup đồng bộ hay bất đồng bộ?

Close resource có thể block: đóng socket, flush file, dừng event loop hoặc chờ worker. Nếu eviction listener chạy trên thread xử lý request hoặc cache maintenance thread, close đồng bộ có thể làm tăng latency hoặc trì hoãn cleanup entry khác.

Có hai lựa chọn:

- **Synchronous close:** đơn giản, dễ bảo đảm hoàn tất trước khi callback return, nhưng callback có thể bị block.
- **Asynchronous close:** chuyển cleanup sang executor, giảm blocking tại eviction path nhưng phải quản lý queue, rejection, shutdown và observability.

Nếu cleanup bất đồng bộ, executor phải có queue bounded. Khi executor reject, không được bỏ mất cleanup task. Có thể close inline như fallback hoặc ghi nhận vào một cleanup coordinator có giới hạn và retry policy rõ ràng.

Không dùng một queue unbounded để chứa hàng nghìn resource đang chờ close; chính hàng đợi cleanup có thể trở thành resource leak.

## 16. Shutdown của cache phải retire tất cả entry

Khi application shutdown:

1. Ngừng nhận acquire mới.
2. Đánh dấu cache đang closing.
3. Remove/retire tất cả entry.
4. Chờ borrower đang hoạt động trong grace period nếu contract cho phép.
5. Close resource không còn borrower.
6. Xử lý borrower vượt grace period theo policy.
7. Shutdown cleanup executor sau khi các cleanup task đã hoàn tất hoặc được ghi nhận.

Không chỉ gọi map.clear() rồi coi resource đã được đóng. Clear map chỉ bỏ mapping; resource có thể vẫn giữ socket, file descriptor, thread và native memory.

Nếu cache có shared resource do container sở hữu, cache shutdown chỉ bỏ reference; container lifecycle chịu trách nhiệm close resource đó. Tránh hai owner cùng close một instance.

## 17. Không đóng resource đang được borrower sử dụng khi shutdown timeout

Graceful shutdown có giới hạn thời gian. Nếu borrower vẫn đang chạy sau grace period, có một số policy:

- Chờ lâu hơn nếu resource operation phải kết thúc an toàn.
- Cancel borrower và chờ xác nhận task dừng truy cập.
- Đóng cưỡng bức nếu resource contract hỗ trợ và chấp nhận operation thất bại.
- Ghi nhận borrower bị treo và để process termination xử lý ở cấp orchestration.

Không release/close resource dưới chân borrower rồi giả định mọi task đã dừng. Với native memory hoặc ByteBuf, việc close/free trong khi thread khác đang truy cập có thể gây crash hoặc corruption.

## 18. Cache resource không phải connection pool

Connection pool và resource cache có mục tiêu khác nhau:

| Đặc điểm | Resource cache | Connection pool |
|---|---|---|
| Value | Resource/object theo key | Connection vật lý hoặc lease |
| Mục tiêu | Tái sử dụng resource theo key/configuration | Giới hạn và tái sử dụng connection |
| Borrowing | Có thể cần lease do cache tự định nghĩa | Borrow/release là chức năng cốt lõi |
| Eviction | Retire value và close khi an toàn | Loại connection idle/stale theo pool policy |
| Capacity | Entry count/weight và native resource budget | Maximum connection và waiter budget |
| Ví dụ | HTTP client theo endpoint, FileChannel theo file | JDBC, HTTP/1.1 connection pool |

Một cache có thể lưu DataSource hoặc HTTP client chứa pool bên trong. Không cache từng JDBC Connection đã mượn từ DataSource; hãy cache DataSource/pool và để pool quản lý connection lease.

## 19. Không cache stream và response body theo kiểu value dùng lâu dài

InputStream, Reader, HTTP response body và ResultSet thường đại diện cho một lần tiêu thụ dữ liệu. Chúng có position, trạng thái EOF, timeout và ownership riêng.

Cache những object này có thể dẫn tới:

- Caller đầu tiên tiêu thụ body khiến caller sau nhận stream rỗng.
- Một caller close stream làm caller khác thất bại.
- Stream giữ socket/connection lâu hơn request.
- Entry hết hạn nhưng stream vẫn bị giữ.
- Retry dùng lại một stream đã tiêu thụ một phần.

Nếu cần cache response, thường cache dữ liệu đã đọc/parse thành immutable value hoặc file artifact có lifecycle quản lý riêng, không cache stream đang mở.

## 20. Cache key phải phản ánh cấu hình resource

Resource cache thường được key theo endpoint, tenant, credential identity, TLS configuration hoặc file path. Nếu key không phân biệt các cấu hình ảnh hưởng đến resource, caller có thể nhận nhầm resource với security/configuration khác.

Cần xem xét:

- Endpoint/region/protocol.
- TLS trust/key configuration version.
- Identity/tenant và phạm vi credential.
- Proxy/network configuration.
- Resource mode hoặc feature flags.
- Version/schema cần tương thích.

Không đưa secret thô vào key hoặc log. Dùng stable non-secret identity/version. Khi credential hoặc TLS config rotate, publish resource mới và retire resource cũ theo lease lifecycle.

## 21. Cache weight phải tính tài nguyên ngoài heap

Maximum entry count không phản ánh chi phí thật. Một entry có thể chỉ chiếm vài KB heap nhưng giữ hàng chục socket, thread, native buffers hoặc file descriptors.

Có thể tính weight theo:

- Số connection mà client/pool có thể mở.
- Native memory capacity.
- Số thread/event loop.
- File descriptor/handle count.
- Chi phí server-side session.
- Thời gian và chi phí close.

Đặt maximum size/weight theo tổng budget process/container và dependency. Cache 100 client object có thể tạo ra hàng nghìn connection nếu mỗi client có pool riêng.

## 22. TTL không thay thế cleanup policy

TTL quyết định thời gian entry đủ điều kiện hết hạn, nhưng có thể không đóng resource ngay tại đúng thời điểm đồng hồ chạm TTL. Nhiều cache thực hiện expiration khi có truy cập hoặc maintenance pass.

Cần phân biệt:

- **Expire time:** thời điểm entry không còn được coi là hợp lệ.
- **Removal notification:** khi cache thực sự loại entry và báo callback.
- **Retire time:** lúc ngăn borrower mới.
- **Close time:** lúc resource.close() thực sự chạy.
- **Close completion:** lúc cleanup hoàn tất.

Nếu cần đóng trước một deadline, không dựa duy nhất vào lazy expiration. Dùng scheduled lifecycle hoặc cache API có maintenance guarantee phù hợp và quan sát độ trễ từ expire đến close.

## 23. Resource health và eviction

Một resource có thể vẫn nằm trong cache nhưng đã hỏng: socket client không kết nối được, channel đã shutdown, file bị thay thế hoặc session hết hạn.

Health check không nên tạo tải quá mức. Có thể:

- Kiểm tra nhẹ khi acquire nếu contract hỗ trợ.
- Evict resource khi nhận lỗi fatal.
- Dùng circuit breaker để tránh liên tục kiểm tra dependency đang lỗi.
- Refresh resource mới ở background.
- Giữ resource cũ đến khi borrower cuối kết thúc.

Không đóng resource chỉ vì một request gặp lỗi có thể retry được. Phân biệt lỗi request, lỗi tạm thời của dependency và resource state không còn dùng được.

## 24. Cache loader và refresh không được làm lộ resource nửa khởi tạo

Một resource cần setup nhiều bước: mở socket, TLS handshake, authenticate, load metadata và warm-up. Không publish object trước khi nó sẵn sàng theo contract.

Nếu cache trả resource khi initialization chưa hoàn tất, borrower có thể dùng resource ở trạng thái nửa khởi tạo. Dùng loader future/atomic initialization để chỉ publish sau khi setup thành công.

Nếu initialization thất bại giữa chừng, factory phải cleanup mọi tài nguyên con đã mở trước khi ném lỗi. Cleanup cần bao phủ cả partial construction, không chỉ resource đã được đưa vào cache.

## 25. Ví dụ cache entry theo key với retire cũ

Một cache quản lý resource nên tập trung việc publish và retire trong một abstraction:

~~~java
final class ResourceRegistry<K, T extends AutoCloseable> {
    private final ConcurrentMap<K, ResourceEntry<T>> entries =
            new ConcurrentHashMap<>();

    ResourceLease<T> acquire(K key) throws Exception {
        ResourceEntry<T> entry = entries.get(key);
        if (entry == null) {
            entry = loadAndPublish(key);
        }

        try {
            return entry.acquire();
        } catch (IllegalStateException retired) {
            // Entry đã bị retire giữa get() và acquire(); thử lấy entry mới.
            ResourceEntry<T> current = entries.get(key);
            if (current == null || current == entry) {
                throw retired;
            }
            return current.acquire();
        }
    }

    void invalidate(K key) throws Exception {
        ResourceEntry<T> removed = entries.remove(key);
        if (removed != null) {
            removed.retire();
        }
    }

    private ResourceEntry<T> loadAndPublish(K key) throws Exception {
        T created = createResource(key);
        ResourceEntry<T> candidate = new ResourceEntry<>(created);
        ResourceEntry<T> existing = entries.putIfAbsent(key, candidate);

        if (existing != null) {
            candidate.retire();
            return existing;
        }
        return candidate;
    }

    private T createResource(K key) throws Exception {
        throw new UnsupportedOperationException("Implement factory");
    }
}
~~~

Đây là skeleton minh họa, chưa phải implementation production hoàn chỉnh. Một implementation thực tế cần xử lý race giữa load, invalidate và replace bằng per-key synchronization hoặc atomic compute protocol; cần retry acquire nếu entry bị retire trong race; và cần quản lý exception khi close candidate thua cuộc. Không dùng đoạn code này như một cache library hoàn chỉnh.

## 26. Tránh double close khi nhiều đường eviction cùng chạy

Một entry có thể bị invalidate, expire và shutdown gần như cùng lúc. Nhiều callback có thể cùng cố retire một resource.

State transition phải bảo đảm close chỉ bắt đầu một lần. Cờ closeStarted hoặc atomic state giúp một callback thắng quyền close; callback khác quan sát resource đã retired/closing và không gọi close lần nữa.

Idempotent retire không có nghĩa close implementation luôn idempotent. Một số resource close nhiều lần an toàn, một số không. Hãy thiết kế wrapper để bảo đảm đúng một lần gọi close ở cấp ownership.

## 27. Xử lý borrower giữ lease quá lâu

Borrower quên close lease sẽ giữ resource sống dù entry đã retired. Điều này có thể làm socket/file descriptor/native memory không giảm sau eviction.

Nên theo dõi:

- Active lease count.
- Lease age hoặc hold duration.
- Borrower owner/service operation.
- Retired entries còn borrower.
- Thời gian từ retire đến close completion.

Có thể log stack trace tại acquire trong chế độ debug hoặc dùng lease timeout để phát hiện. Tuy nhiên, tự động close resource chỉ vì lease quá hạn có thể phá thao tác đang chạy. Lease timeout nên phát hiện/cảnh báo hoặc yêu cầu cancellation có phối hợp.

## 28. Cleanup callback cần tránh giữ cache lock

Không gọi resource.close() trong khi giữ global cache lock. close có thể block hoặc gọi callback ngược vào cache, dẫn đến contention hoặc deadlock.

Mô hình tốt hơn:

1. Dưới lock, remove entry và đánh dấu retired.
2. Thoát khỏi lock.
3. Khi borrower cuối trả lease, chuyển quyền close đúng một lần.
4. Thực hiện close ngoài lock hoặc chuyển sang cleanup executor có giới hạn.
5. Ghi nhận completion/failure.

Lock chỉ bảo vệ state transition ngắn. I/O hoặc shutdown event loop cần chạy ngoài critical section.

## 29. Metrics và cảnh báo cho resource cache

Một dashboard hữu ích có thể theo dõi:

| Metric | Ý nghĩa |
|---|---|
| resource_cache_entries | Số entry đang active |
| resource_cache_evictions_total | Tổng entry bị evict |
| resource_cache_retired | Entry đã retire |
| resource_cache_active_leases | Số borrower đang giữ lease |
| resource_cache_oldest_lease_seconds | Tuổi lease lâu nhất |
| resource_cache_close_started_total | Số lần bắt đầu close |
| resource_cache_close_completed_total | Số lần close hoàn tất |
| resource_cache_close_failures_total | Lỗi cleanup |
| resource_cache_retire_to_close_seconds | Độ trễ cleanup sau retire |
| resource_cache_load_failures_total | Lỗi tạo resource |
| resource_cache_discarded_candidates_total | Resource tạo ra nhưng thua publish |
| resource_cache_native_bytes | Ước lượng native memory do cache giữ |

Metric cụ thể tùy cache và resource. Dùng label cardinality thấp như cache name, resource type và eviction cause; không dùng key chứa tenant/user hoặc secret làm label.

Cảnh báo khi retired entry tồn tại lâu, lease age vượt ngưỡng, close failure tăng, resource count không giảm sau shutdown hoặc native memory tiếp tục tăng sau eviction.

## 30. Kiểm thử lifecycle cache

Kiểm thử cần bao gồm:

1. Acquire entry ACTIVE và release lease: resource vẫn active trong cache.
2. Evict khi không có borrower: close bắt đầu đúng một lần.
3. Evict khi đang có borrower: close trì hoãn đến lease cuối.
4. Acquire race với retire: caller hoặc lấy lease hợp lệ trước retire, hoặc bị từ chối và retry.
5. Replace: value mới được publish, value cũ retire.
6. Loader race: candidate không được publish phải close.
7. Factory lỗi giữa initialization: tài nguyên con được cleanup.
8. Close ném exception: failure được ghi nhận, không gọi close vô hạn.
9. Nhiều eviction callback: không double close.
10. Shutdown: không nhận acquire mới và mọi entry được retire.
11. Cleanup executor reject: cleanup không bị mất.
12. Borrower quên close: metrics/diagnostics phát hiện lease còn tồn tại.

Dùng latch/barrier để kiểm soát race. Tránh dùng sleep làm bằng chứng rằng close đã xảy ra hoặc borrower đã kết thúc.

## 31. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cache eviction chỉ remove key | File/socket/native resource vẫn mở | Removal path gọi retire |
| Close ngay khi evict | Phá borrower đang sử dụng | Lease và deferred close |
| Cache không sở hữu nhưng vẫn close value | Đóng resource của application container | Xác định owner trước |
| Trả raw resource cho caller | Không biết lúc nào caller dùng xong | Trả lease có AutoCloseable |
| Không close candidate thua publish race | Resource tạo ra bị leak | Retire candidate không được publish |
| Replace bỏ qua value cũ | Resource cũ sống ngoài cache | Retire old entry |
| Dùng TTL làm cleanup guarantee | Close có thể trễ hoặc không chạy đúng lúc | Removal callback và lifecycle scheduler |
| Cache stream/ResultSet/borrowed Connection | Dùng sai lifetime hoặc state đã tiêu thụ | Cache client/factory hoặc immutable data |
| Dùng weak/soft reference để cleanup | GC timing không xác định | Explicit removal/retire/close |
| Close dưới global lock | Deadlock và cache contention | State transition dưới lock, close ngoài lock |
| Cleanup queue unbounded | Native resources chờ close tích tụ | Bounded executor và rejection policy |
| Nhiều callback cùng close | Double close và lỗi state | Atomic/synchronized close-once |

## 32. Quy trình thiết kế cache cho closeable resource

1. **Xác định resource:** object nào giữ socket, file descriptor, thread, native memory hoặc session?
2. **Xác định owner:** cache có quyền tạo và close resource hay chỉ giữ reference?
3. **Kiểm tra shareability:** resource có thread-safe và dùng đồng thời được không?
4. **Chọn value:** cache resource lâu dài, factory/client hay dữ liệu immutable?
5. **Định nghĩa lease:** borrower acquire, sử dụng và release như thế nào?
6. **Định nghĩa retire path:** eviction, expire, invalidate, replace, refresh và shutdown.
7. **Đồng bộ race:** acquire/retire, publish/replace và close-once.
8. **Định nghĩa cleanup policy:** synchronous/asynchronous, retry và close failure.
9. **Tính budget:** entry count, connection, thread, native bytes và replica count.
10. **Instrument và test:** lease age, retire-to-close, cleanup failure và mọi race.

## 33. Checklist review

- [ ] Đã xác định cache có sở hữu resource hay chỉ giữ reference không sở hữu.
- [ ] Value được chọn phù hợp để chia sẻ và giữ lâu.
- [ ] Không cache stream, ResultSet hoặc connection lease theo request.
- [ ] Resource thread-safe hoặc có cơ chế borrower độc quyền phù hợp.
- [ ] Caller mượn resource qua lease và đóng lease trong mọi đường.
- [ ] Eviction/expire/invalidate/replace/refresh đều gọi retire.
- [ ] Resource chỉ close sau khi borrower cuối kết thúc.
- [ ] Acquire và retire được đồng bộ để tránh race.
- [ ] Resource candidate không publish được vẫn được cleanup.
- [ ] Close được gọi đúng một lần và lỗi cleanup được quan sát.
- [ ] Close không chạy dưới global cache lock.
- [ ] Cleanup executor có bounded queue và rejection policy.
- [ ] Shutdown ngừng acquire mới, retire entries và chờ theo grace period.
- [ ] Cache weight tính socket, thread, FD và native memory, không chỉ heap.
- [ ] Có metrics lease age, retired entries, close failures và cleanup latency.

Cache chứa tài nguyên đóng được phải quản lý cả entry lẫn borrower. Eviction chỉ retire value và ngăn acquire mới; close thực sự diễn ra sau khi mọi lease đang hoạt động được trả. Hãy xác định rõ cache có ownership hay không, dùng lease thay cho raw reference, gom mọi đường eviction vào cùng cleanup path và quan sát độ trễ retire-to-close. Cách này giúp cache không giữ resource vô hạn và cũng không đóng socket, channel hoặc native memory khi caller vẫn đang sử dụng.

