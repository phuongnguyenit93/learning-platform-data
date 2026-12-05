# Kiểm tra tài nguyên khi tạo mới, mượn và trả theo nhu cầu

## 1. Vì sao pool phải kiểm tra ở nhiều thời điểm?

Pool tài nguyên ngoài JDBC giữ lại những đối tượng hoặc tài nguyên đắt để tạo, nhằm tái sử dụng giữa nhiều tác vụ. Ví dụ gồm socket/TCP connection, buffer trực tiếp, parser hoặc codec có state, compressor, session tới dịch vụ bên ngoài và một số handle hệ điều hành được quản lý chặt.

Tái sử dụng giúp giảm chi phí tạo mới, handshake, cấp phát native memory và áp lực lên dependency. Nhưng pool cũng kéo dài vòng đời của tài nguyên qua nhiều request. Một resource đã hợp lệ lúc tạo có thể hỏng khi idle; một resource còn sống khi được mượn có thể bị trả về trong trạng thái bẩn; một resource đã reset vẫn có thể không còn đáp ứng cấu hình hoặc dependency ban đầu.

Vì vậy, cần kiểm tra theo ba thời điểm:

- **Khi tạo mới:** xác minh tài nguyên vừa được cấp phát đã ở trạng thái có thể sử dụng và đúng cấu hình.
- **Khi mượn:** xác minh tài nguyên idle vẫn hợp lệ, kích hoạt nó cho lượt dùng mới và không giao resource stale cho caller.
- **Khi trả:** xác minh caller trả đúng lease, reset trạng thái và chỉ đưa tài nguyên trở lại idle nếu các hậu điều kiện đạt.

Ba điểm kiểm tra bảo vệ ba nhóm bất biến khác nhau. Kiểm tra lúc tạo không thay thế kiểm tra lúc mượn; kiểm tra lúc trả không thay thế cleanup; và một health check thành công không bảo đảm resource sẽ còn khỏe trong lần sử dụng tiếp theo.

## 2. Pool resource khác với cache object

Cache giữ dữ liệu để đọc lại. Pool giữ resource có lifecycle và quyền sử dụng độc quyền hoặc có giới hạn. Một resource trong pool thường đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Validating: create thành công
    Creating --> Destroyed: create lỗi
    Validating --> Idle: validation đạt
    Validating --> Destroyed: validation lỗi
    Idle --> Activating: borrow
    Activating --> Leased: activate và validate đạt
    Activating --> Destroyed: lỗi hoặc stale
    Leased --> Returning: caller trả lease
    Returning --> Idle: reset/passivate đạt
    Returning --> Destroyed: reset/validation lỗi
    Idle --> Destroyed: eviction hoặc shutdown
    Leased --> Destroyed: invalidate hoặc shutdown policy
    Destroyed --> [*]
~~~

Các trạng thái có ý nghĩa:

| Trạng thái | Ý nghĩa | Quyền sử dụng |
|---|---|---|
| Creating | Đang cấp phát resource | Factory |
| Validating | Đang kiểm tra cấu hình và trạng thái ban đầu | Factory/pool |
| Idle | Resource hợp lệ, đang chờ mượn | Pool |
| Activating | Đang chuẩn bị cho lease mới | Pool |
| Leased | Đã giao cho caller | Caller sở hữu lease |
| Returning | Đang reset và kiểm tra hậu điều kiện | Pool |
| Destroyed | Đã đóng/giải phóng hoặc loại bỏ | Không ai được dùng |

Một pool đúng cần ngăn việc cùng một resource bị giao cho hai caller đồng thời, trả một lease hai lần, hoặc tái sử dụng resource đã bị invalidate. Với resource có thể chia sẻ an toàn, chẳng hạn immutable configuration hoặc thread-safe client, có thể dùng shared singleton thay vì pool độc quyền.

Không nên pool mọi object. Object Java rẻ và stateless thường nên tạo mới. Thread cũng không nên được lấy ra khỏi pool để caller tự điều khiển; hãy dùng ExecutorService hoặc scheduler có lifecycle và giới hạn tải. Một HTTP client thường là service-level shared resource, còn connection pool nội bộ của client quản lý socket vật lý.

## 3. Phân biệt create, activate, validate, passivate và destroy

Một lifecycle tốt tách các hook:

- **create:** cấp phát resource và thiết lập cấu hình nền.
- **validate on create:** xác nhận resource mới tạo có thể dùng.
- **activate:** chuẩn bị resource idle cho caller, ví dụ mở transaction scope riêng hoặc đặt timeout của lease.
- **validate on borrow:** kiểm tra resource trước khi giao cho caller.
- **passivate/reset:** dọn state phát sinh trong lượt dùng và chuẩn bị cho lần tái sử dụng.
- **validate on return:** kiểm tra hậu điều kiện sau reset, phát hiện resource bị hỏng hoặc còn state không an toàn.
- **destroy:** đóng connection, release native buffer, đóng handle hoặc trả tài nguyên về hệ điều hành.

Một số thư viện gộp activation và validation hoặc thực hiện theo thứ tự hook riêng. Cần đọc contract của pool implementation đang dùng. Dù API gộp thế nào, ứng dụng vẫn phải xác định rõ điều kiện trước khi resource vào Idle và trước khi resource được giao ra ngoài.

## 4. Kiểm tra khi tạo mới

Resource mới tạo cần đạt các điều kiện tối thiểu trước khi được đưa vào pool. Kiểm tra không chỉ là đối tượng khác null.

Tùy loại resource, kiểm tra có thể gồm:

- Cấu hình đúng endpoint, protocol, TLS, codec, buffer size hoặc tenant scope.
- Native allocation thành công và capacity đúng.
- Connection đã hoàn tất handshake hoặc protocol initialization.
- File handle mở đúng file, đúng mode và quyền cần thiết.
- Parser/codec có cấu hình charset, dictionary hoặc compression level đúng.
- Không có operation, callback hoặc buffer còn được tham chiếu từ lần dùng trước.
- Resource chưa bị đóng và có thể thực hiện một thao tác nhẹ chứng minh khả năng dùng.

Ví dụ với một client connection, bước tạo có thể gồm DNS/connect/TLS handshake. Có thể cần một protocol handshake hoặc ping nhẹ trước khi coi resource sẵn sàng. Tuy nhiên, health probe phải có timeout và không được tiêu tốn quá nhiều request tới dependency.

### 4.1. Không tạo resource rồi mới phát hiện thiếu cấu hình

Các lỗi cấu hình nên được phát hiện trước khi tạo pool: endpoint rỗng, credential thiếu, buffer size ngoài giới hạn hoặc timeout không hợp lệ. Điều này tránh tạo hàng loạt resource thất bại cùng một kiểu.

Tách validation cấu hình khỏi validation runtime:

| Loại kiểm tra | Ví dụ | Thời điểm |
|---|---|---|
| Configuration validation | Endpoint, TLS mode, capacity, timeout | Khi khởi tạo component |
| Allocation validation | Native memory cấp phát thành công, file mở được | Khi create |
| Operational validation | Handshake, ping hoặc trạng thái channel | Sau create hoặc khi borrow |
| State validation | Resource ở trạng thái sạch và đúng owner | Trước khi vào Idle hoặc giao lease |

Không gọi health check mạng tới mọi resource chỉ để xác minh cấu hình tĩnh. Cấu hình có thể kiểm tra một lần; trạng thái mạng cần kiểm tra theo lifecycle và policy.

### 4.2. Xử lý create thất bại

Nếu create hoặc validation thất bại:

1. Không publish resource vào pool.
2. Nếu allocation đã tạo một phần tài nguyên, cleanup phần đó.
3. Ghi nhận nguyên nhân và loại resource.
4. Áp dụng retry/backoff có giới hạn nếu lỗi có thể phục hồi.
5. Không lặp tạo vô hạn khi dependency hoặc filesystem đang lỗi.
6. Trả lỗi rõ ràng cho caller nếu không thể đáp ứng borrow.

Factory phải đảm bảo exception giữa chừng không làm thất thoát socket, file descriptor hoặc native allocation. Nếu resource được tạo thành nhiều bước, cleanup theo thứ tự ngược lại với cấp phát.

## 5. Kiểm tra khi mượn resource

Một resource Idle có thể đã stale vì peer đóng socket, server restart, credential hết hạn, file bị thay thế, native handle bị invalidate hoặc một idle eviction policy đã hết hạn.

Khi borrow, pool thường thực hiện:

1. Lấy một resource Idle hoặc tạo mới nếu policy cho phép.
2. Đánh dấu resource đang được cấp cho một lease duy nhất.
3. Activate resource cho lượt dùng mới.
4. Validate trạng thái cần thiết trước khi trả cho caller.
5. Nếu không hợp lệ, destroy resource và thử resource khác hoặc tạo mới theo retry budget.
6. Chỉ trả lease sau khi các bước cần thiết hoàn tất.

Thứ tự activation và validation phụ thuộc thư viện. Điều quan trọng là validation phải kiểm tra trạng thái ở đúng thời điểm: nếu activate làm thay đổi trạng thái cần kiểm tra, hãy validate sau activation; nếu activation chỉ được phép thực hiện trên resource đã biết là hợp lệ, có thể cần kiểm tra trước.

### 5.1. Kiểm tra local và remote

Validation có thể ở nhiều mức:

- **Local state:** object chưa close, channel open, buffer capacity đúng, file descriptor hợp lệ theo API.
- **Protocol state:** channel active, handshake hoàn tất, session chưa expired.
- **Remote liveness:** ping hoặc query nhỏ tới peer.
- **Business readiness:** resource còn đủ quyền hoặc quota để phục vụ loại request cụ thể.

Không phải borrow nào cũng cần remote probe. Probe tới dependency có thể tạo thêm tải, tăng latency và làm pool biến thành nguồn traffic kiểm tra. Chọn mức kiểm tra theo idle duration, loại resource, chi phí tạo mới và hậu quả khi giao resource stale.

### 5.2. Validation phải có timeout

Không để validation block vô hạn. Một borrow có thể chờ pool, rồi tiếp tục chờ ping; tổng thời gian sẽ vượt request deadline nếu mỗi bước tự dùng timeout đầy đủ.

Dùng deadline tổng hoặc ngân sách thời gian còn lại cho:

- Chờ resource từ pool.
- Activation.
- Health check.
- Retry khi resource stale.
- Tạo resource thay thế.

Nếu validation timeout, coi resource là không thể giao trong lượt đó, cleanup theo policy và trả lỗi có thể quan sát.

### 5.3. Health check không loại bỏ race condition

Một socket ping thành công ngay trước khi trả lease vẫn có thể bị peer đóng ngay sau đó. Đây là race giữa kiểm tra và sử dụng. Caller vẫn phải xử lý IOException, timeout hoặc connection reset trong lúc thao tác.

Validation giảm khả năng giao resource stale; nó không thay thế error handling tại điểm sử dụng. Không retry một thao tác non-idempotent chỉ vì socket bị reset nếu chưa biết server đã xử lý request hay chưa.

## 6. Kiểm tra khi trả resource

Return là thời điểm quan trọng để ngăn state của caller trước rò sang caller sau. Pool không nên chỉ đưa resource vào Idle ngay khi nhận lệnh return.

Quy trình return điển hình:

1. Xác nhận lease thuộc pool và đang ở trạng thái Leased.
2. Chuyển lease sang Returning để ngăn sử dụng tiếp.
3. Caller phải dừng operation, callback và async task còn sử dụng resource.
4. Reset state theo loại resource.
5. Passivate resource.
6. Validate hậu điều kiện nếu policy yêu cầu.
7. Nếu mọi bước đạt và pool còn capacity, đưa về Idle.
8. Nếu reset/validation thất bại hoặc pool đã đóng, destroy resource.
9. Hoàn tất lease đúng một lần và cập nhật metric.

### 6.1. Kiểm tra ownership trước khi reset

Một return không hợp lệ có thể xảy ra khi:

- Caller trả resource cho nhầm pool.
- Lease đã được return trước đó.
- Resource đã bị invalidate hoặc destroy.
- Hai thread cùng gọi close trên lease.
- Caller vẫn giữ reference và tiếp tục sử dụng sau return.
- Async callback còn đang đọc/ghi resource.

Pool nên trả về một lease handle thay vì cho caller cầm trực tiếp quyền quản lý pool. Lease handle có thể có trạng thái atomic để chỉ cho phép close/return một lần. Double return cần được phát hiện; không đưa cùng resource vào idle queue hai lần.

### 6.2. Reset state theo resource

Reset không giống nhau cho mọi resource. Ví dụ:

| Resource | Việc cần làm khi return |
|---|---|
| Network connection | Kết thúc request/stream, xử lý protocol state, clear pending operation và xác minh channel reusable |
| Direct ByteBuffer | Kiểm tra không còn consumer, reset position/limit/mark; xóa dữ liệu nhạy cảm nếu policy yêu cầu |
| Parser/codec | Xóa parser state, input/output buffer, error state và request-specific context |
| Compressor/decompressor | Kết thúc frame, reset dictionary/context và release temporary native buffers |
| File handle | Flush nếu contract yêu cầu, đóng/rewind hoặc xác minh offset/mode trước khi reuse |
| Crypto/session object | Xóa key/context tạm, principal hoặc credential theo scope; không reuse nếu không reset an toàn |
| External SDK session | Kết thúc transaction/session và xóa tenant/request context trước khi trả |

Không reset buffer khi một async operation vẫn đang dùng nó. Với direct buffer, cần đảm bảo không còn native I/O hoặc component nào giữ reference tới vùng nhớ trước khi tái sử dụng.

### 6.3. Return validation là hậu kiểm, không phải health check cho lần sau

Validation khi return thường nên kiểm tra:

- Không còn operation đang chạy.
- Không còn lease phụ hoặc callback đang giữ resource.
- Resource không bị caller đóng hoặc invalidate.
- Protocol/session đã về trạng thái tái sử dụng.
- Buffer, parser hoặc context đã được reset.
- Không còn dữ liệu/credential thuộc request trước.
- Resource chưa quá tuổi hoặc quá giới hạn sử dụng.

Một remote ping lúc return thường không đủ để chứng minh state đã sạch. Thứ cần chứng minh là resource có thể được pool giữ lại an toàn và không mang state của caller cũ. Nếu muốn kiểm tra remote liveness, có thể để idle validation hoặc borrow validation đảm nhiệm theo policy.

## 7. Ví dụ Java: factory quản lý lifecycle của codec

Ví dụ dưới đây dùng Apache Commons Pool 2 để minh họa các hook create, activate, validate, passivate và destroy. Giả sử Codec là một wrapper có state mutable; các method reset/close đại diện cho API của thư viện codec cụ thể.

~~~java
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;
import org.apache.commons.pool2.impl.GenericObjectPool;
import org.apache.commons.pool2.impl.GenericObjectPoolConfig;

final class CodecFactory extends BasePooledObjectFactory<Codec> {
    @Override
    public Codec create() throws Exception {
        Codec codec = Codec.openConfigured();
        try {
            codec.initialize();
            return codec;
        } catch (Exception failure) {
            try {
                codec.close();
            } catch (Exception closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public PooledObject<Codec> wrap(Codec codec) {
        return new DefaultPooledObject<>(codec);
    }

    @Override
    public boolean validateObject(PooledObject<Codec> pooled) {
        Codec codec = pooled.getObject();
        return codec != null && codec.isOpen() && codec.hasExpectedConfiguration();
    }

    @Override
    public void activateObject(PooledObject<Codec> pooled) throws Exception {
        pooled.getObject().beginUse();
    }

    @Override
    public void passivateObject(PooledObject<Codec> pooled) throws Exception {
        Codec codec = pooled.getObject();
        codec.reset();
        codec.clearRequestContext();
    }

    @Override
    public void destroyObject(PooledObject<Codec> pooled) throws Exception {
        pooled.getObject().close();
    }
}

GenericObjectPoolConfig<Codec> config = new GenericObjectPoolConfig<>();
config.setMaxTotal(32);
config.setMaxIdle(16);
config.setMinIdle(2);
config.setTestOnCreate(true);
config.setTestOnBorrow(true);
config.setTestOnReturn(true);
config.setTestWhileIdle(true);

GenericObjectPool<Codec> pool =
    new GenericObjectPool<>(new CodecFactory(), config);
~~~

Các method Codec trong ví dụ là API minh họa, không phải class có sẵn trong JDK. Các cờ test của Commons Pool kích hoạt hook validation ở các lifecycle point tương ứng; kiểm tra thứ tự cụ thể theo phiên bản thư viện đang dùng. Idle validation cần cấu hình eviction/test schedule nếu muốn nó chạy định kỳ.

Mượn và trả:

~~~java
Codec codec = pool.borrowObject();
boolean invalidated = false;

try {
    return codec.encode(input);
} catch (Exception failure) {
    invalidated = true;
    pool.invalidateObject(codec);
    throw failure;
} finally {
    if (!invalidated) {
        pool.returnObject(codec);
    }
}
~~~

Đoạn trên minh họa đường return và invalidate tách biệt: khi encode lỗi, resource bị invalidate và không được return lần nữa. Trong code production, bọc thao tác trong lease handle để bảo đảm close/return/invalidate chỉ xảy ra một lần.

## 8. Lease handle giúp bảo vệ quyền sở hữu

Một wrapper có thể giữ pool, resource và trạng thái lease. Ý tưởng tối thiểu:

~~~java
final class ResourceLease<T> implements AutoCloseable {
    private final T resource;
    private final java.util.function.Consumer<T> returnAction;
    private final java.util.concurrent.atomic.AtomicBoolean closed =
        new java.util.concurrent.atomic.AtomicBoolean();
    ResourceLease(
            T resource,
            java.util.function.Consumer<T> returnAction) {
        this.resource = resource;
        this.returnAction = returnAction;
    }

    T resource() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return resource;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            returnAction.accept(resource);
        }
    }
}
~~~

Đây là khung đơn giản để minh họa idempotent close. Production lease cần thêm đường invalidate khi resource hỏng, xử lý exception trong returnAction, theo dõi pool identity và có thể ngăn resource được truy cập sau khi close. Consumer cũng phải bảo đảm không có thread khác tiếp tục dùng resource sau khi lease đã đóng.

Không chia sẻ cùng một lease giữa nhiều thread trừ khi API xác định rõ thread safety. Nếu nhiều task cần dùng resource, owner phải đợi tất cả task hoàn tất rồi mới return.

## 9. Validation theo loại non-JDBC resource

### 9.1. Network connection hoặc channel

Khi create:

- Connect đúng endpoint và protocol.
- Hoàn tất TLS/protocol handshake.
- Thiết lập timeout, keepalive và authentication scope.
- Kiểm tra channel ở trạng thái usable.

Khi borrow:

- Kiểm tra channel chưa đóng.
- Nếu idle lâu hoặc dependency có idle timeout, thực hiện probe nhẹ có deadline.
- Đảm bảo không có request/stream cũ đang chạy.
- Gắn lease/request context mới.

Khi return:

- Đảm bảo response đã consume/close.
- Không còn stream hoặc operation đang pending.
- Xác minh protocol cho phép reuse.
- Nếu connection bị reset, timeout hoặc lỗi framing, invalidate thay vì đưa lại pool.

Không dùng một ping tùy ý nếu protocol yêu cầu framing hoặc state machine riêng. Probe sai có thể làm hỏng connection hoặc bị peer coi là request không hợp lệ.

### 9.2. Direct ByteBuffer và memory segment

Khi create, kiểm tra capacity, direct/heap mode và giới hạn native memory. Khi borrow, bảo đảm buffer không còn owner cũ và đặt position/limit phù hợp. Khi return, bảo đảm không còn I/O operation đang sử dụng vùng nhớ; reset state và xóa dữ liệu nhạy cảm theo policy.

Với DirectByteBuffer truyền thống, giải phóng native memory không có API portable tường minh tương đương close của file. Pool buffer cần có giới hạn byte tổng, eviction và tránh giữ buffer idle vô thời hạn. Với MemorySegment/Arena trên JDK hiện đại, lifecycle scope rõ hơn; không đóng Arena khi segment còn được dùng.

### 9.3. Parser, serializer và codec

Một parser/codec có thể giữ buffer, dictionary, error state, schema cache hoặc request context. Khi return, reset toàn bộ state có thể ảnh hưởng lần dùng sau. Nếu thư viện không cung cấp reset đầy đủ hoặc không bảo đảm thread safety, tạo instance mới thường an toàn hơn.

Validation lúc create xác minh schema/configuration. Validation lúc borrow kiểm tra instance còn open và không bị lỗi. Validation lúc return tập trung vào việc state đã được reset, không còn input/output buffer đang hoạt động.

### 9.4. File handle và temporary resource

File handle có thể trở nên stale nếu file bị thay thế, unmount, permission đổi hoặc underlying storage gặp lỗi. Pool file handle chỉ hợp lý khi có use case đo được và policy rõ. File handle thường gắn với path, identity, offset và mode; không thể trả một handle tùy ý cho caller khác.

Khi return, cần xác định offset, flush policy, lock, mapping và pending I/O. Nếu một handle giữ lock hoặc file descriptor có thể ảnh hưởng caller khác, destroy/reopen có thể an toàn hơn reuse.

### 9.5. External SDK session và object có credential

Session hoặc client wrapper có thể giữ tenant, principal, token, locale hoặc request metadata. Khi return, phải xóa context nhạy cảm và bảo đảm không có credential của caller trước rò sang caller tiếp theo.

Nếu không thể chứng minh việc reset hoàn chỉnh, không pool session theo caller. Dùng client immutable/shared ở scope phù hợp và truyền identity theo request thay vì mutate global state.

## 10. Lazy creation, warm pool và tạo theo nhu cầu

Pool có thể tạo resource theo nhiều chiến lược:

- **Lazy creation:** chỉ tạo khi có borrow. Tiết kiệm resource lúc idle nhưng request đầu có thể chịu chi phí create.
- **Prewarming:** tạo sẵn một số resource trước khi nhận traffic. Giảm latency ban đầu nhưng tiêu thụ capacity ngay.
- **Minimum idle:** duy trì số resource idle tối thiểu để xử lý burst.
- **On-demand expansion:** tăng pool khi có demand, tới max capacity.
- **Eviction:** đóng resource idle quá lâu hoặc vượt max idle.

Chọn chiến lược theo chi phí create, latency mục tiêu, capacity của dependency và tài nguyên local. Không đặt minIdle bằng maxTotal nếu không cần giữ toàn bộ resource thường trực.

### 10.1. Pool không phải lý do để tạo vô hạn

Nếu borrow đồng thời vượt maxTotal, pool phải chặn, timeout hoặc từ chối theo policy. Không mở resource ngoài pool limit để đáp ứng mọi request; điều đó biến pool thành cơ chế không giới hạn và có thể làm cạn dependency.

### 10.2. Tính kích thước pool

Một điểm bắt đầu cho network connection pool là giới hạn đồng thời mà dependency cho phép, cộng với throughput/latency mục tiêu. Với workload ổn định, định luật Little có thể giúp ước lượng số operation in-flight: L = throughput x latency.

Đây là ước lượng workload, không phải lý do để vượt capacity của server. Đối với buffer pool, tính theo tổng byte thay vì chỉ số object. 100 buffer 16 MiB chiếm 1.6 GiB native memory nếu đều là direct buffer. Đối với parser/codec pool, số instance nên theo concurrency và cost reset.

## 11. Borrow timeout, backpressure và fairness

Pool cần định nghĩa hành vi khi không còn resource:

- Chờ tới khi có resource.
- Chờ tối đa một borrow timeout.
- Từ chối ngay nếu workload vượt capacity.
- Dùng queue có giới hạn và fairness policy.

Một request không nên chờ pool vô hạn. Borrow timeout phải nằm trong request deadline còn lại. Nếu request deadline chỉ còn 100 ms, không nên đợi pool 5 giây.

Backpressure nên được áp dụng trước khi tạo quá nhiều waiter. Mỗi waiter giữ request context, stack, Future và có thể cả buffer; queue chờ vô hạn cũng tiêu thụ heap và làm tăng latency.

Fairness có thể giúp tránh caller chờ quá lâu nhưng đôi khi giảm throughput. Chọn theo workload và đo borrow wait p95/p99, queue depth và timeout rate.

## 12. Khi nào nên validate on create, borrow, return hoặc idle?

Không bật tất cả validation một cách máy móc. Mỗi hook có cost và mục đích riêng:

| Hook | Phát hiện tốt | Chi phí/rủi ro |
|---|---|---|
| On create | Sai cấu hình, allocation lỗi, handshake thất bại | Làm tăng latency khởi tạo |
| On borrow | Resource stale khi idle, peer đã đóng | Tăng borrow latency, tạo probe traffic |
| On return | State bẩn, lease chưa kết thúc, reset thất bại | Kéo dài thời gian return |
| While idle | Resource chết trong thời gian chờ, idle age quá lớn | Background I/O và tranh chấp với borrow |
| Before destroy | Cleanup cần thiết, ghi nhận nguyên nhân | Destroy chậm; không được giữ resource mãi |

Policy gợi ý:

- Resource mới tạo: luôn kiểm tra cấu hình và allocation; remote probe tùy loại.
- Resource network idle lâu: validate khi borrow hoặc periodic idle validation.
- Resource mutable: luôn reset/passivate trước khi return.
- Resource có state nhạy cảm: validate postcondition sau reset hoặc destroy nếu không chứng minh được reset.
- Resource đơn giản, stateless: có thể không cần pool hoặc validation phức tạp.

## 13. Validation phải cân đối với chi phí

Nếu mỗi borrow đều gọi remote ping, pool có thể tạo một lượng request health check tương đương traffic thật. Khi dependency chậm, các probe còn làm tăng tải và kéo dài borrow.

Một số cách giảm chi phí:

- Validate local state thường xuyên, remote probe khi idle vượt ngưỡng.
- Dùng probe rẻ, có timeout và rate limit.
- Chọn xác suất/sample nếu policy cho phép.
- Dùng idle validation theo batch thay vì quét mọi resource cùng lúc.
- Tránh đồng bộ hóa toàn pool khi một probe chậm.
- Đưa resource lỗi vào destroy path nhanh và có giới hạn retry.
- Đo thời gian validation riêng với borrow wait.

Đừng cache kết quả health check quá lâu. Một resource vừa khỏe có thể hỏng ngay sau probe; kiểm tra chỉ là bằng chứng tại một thời điểm.

## 14. Lỗi reset hoặc validation khi return

Nếu reset thất bại, resource không được quay lại Idle. Một số lỗi thường gặp:

- Protocol state không thể phục hồi.
- Buffer vẫn còn operation đang chạy.
- File handle không flush được theo policy.
- Parser không reset được internal state.
- Credential/context không thể xóa sạch.
- Caller đóng resource trước khi return.
- Resource đã vượt maximum lifetime hoặc bị peer đánh dấu unusable.

Hành vi an toàn:

1. Đánh dấu resource invalid.
2. Không giao resource cho caller khác.
3. Thử cleanup/destroy theo contract.
4. Ghi nhận return failure và nguyên nhân.
5. Giải phóng slot pool sau khi destroy hoàn tất hoặc theo cơ chế cleanup có kiểm soát.
6. Không retry reset vô hạn.

Nếu destroy cũng thất bại, ghi nhận resource leak nghi ngờ và cảnh báo. Không giả định việc bỏ reference trong Java sẽ giải phóng ngay native handle hoặc socket.

## 15. Pool shutdown và resource đang được mượn

Khi pool đóng:

- Ngừng nhận borrow mới.
- Đánh dấu pool closing.
- Đóng resource Idle.
- Chờ lease đang active trong grace period nếu contract hỗ trợ.
- Sau deadline, yêu cầu caller hủy operation hoặc invalidate resource.
- Đóng resource còn lại theo policy.
- Không để lease trả về sau khi pool đã đóng được thêm lại vào idle queue.

Pool close không nhất thiết có quyền dừng operation của caller. Caller phải hợp tác với cancellation. Nếu resource là socket, đóng socket có thể làm operation đang dùng nó thất bại; nếu resource là direct buffer, không được release vùng nhớ khi native I/O còn tham chiếu.

## 16. Quan sát pool lifecycle

Metric nên phản ánh từng bước:

| Metric | Ý nghĩa |
|---|---|
| pool_created_total | Tổng resource được tạo |
| pool_destroyed_total | Tổng resource bị hủy |
| pool_create_failures_total | Lỗi cấp phát |
| pool_validation_failures_total | Validation thất bại theo hook |
| pool_active | Resource đang được lease |
| pool_idle | Resource đang chờ |
| pool_waiters | Caller đang chờ borrow |
| pool_borrow_wait_duration | Thời gian chờ lấy resource |
| pool_lease_duration | Thời gian caller giữ resource |
| pool_activation_duration | Thời gian activate |
| pool_passivation_duration | Thời gian reset/passivate |
| pool_return_failures_total | Return/reset thất bại |
| pool_invalidated_total | Resource bị loại do hỏng |
| pool_idle_age | Tuổi resource khi idle |
| pool_resource_age | Tuổi từ lúc create |
| pool_destroy_duration | Thời gian cleanup/destroy |

Tách validation failure theo hook: create, borrow, return, idle. Một tỷ lệ borrow validation fail cao có thể cho thấy idle timeout không khớp với peer; return validation fail cao có thể chỉ ra caller để lại state bẩn hoặc resource bị hỏng trong lúc dùng.

Dùng label bounded như pool name, resource type và dependency. Không gắn resource ID, socket ID, tenant ID hoặc request ID vào metric label nếu cardinality không được kiểm soát.

### 16.1. Cảnh báo và ngưỡng

Một số tín hiệu:

- Active gần max trong thời gian dài và waiters tăng.
- Borrow wait p95/p99 vượt budget.
- Validation failure tăng đột ngột.
- Return/reset duration tăng.
- Create/destroy rate dao động mạnh.
- Idle count bằng 0 liên tục.
- Resource age vượt max lifetime.
- Pool active không giảm sau khi traffic giảm.

Một pool đầy không luôn là leak; có thể workload thực sự tăng. Cần đối chiếu lease duration, in-flight work và dependency latency. Nếu active tăng còn request in-flight không tăng, hãy tìm lease không được trả.

## 17. Ví dụ: buffer pool theo byte budget

Với direct buffer, giới hạn số object chưa đủ. Buffer có thể có kích thước khác nhau nên pool cần theo dõi tổng byte.

Một policy minh họa:

~~~java
final class BufferPolicy {
    private final long maxPooledBytes;
    private long pooledBytes;

    BufferPolicy(long maxPooledBytes) {
        if (maxPooledBytes <= 0) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.maxPooledBytes = maxPooledBytes;
    }

    synchronized boolean canRetain(int capacity) {
        return capacity > 0
            && pooledBytes + capacity <= maxPooledBytes;
    }

    synchronized void retained(int capacity) {
        if (!canRetain(capacity)) {
            throw new IllegalStateException("Pool byte budget exceeded");
        }
        pooledBytes += capacity;
    }

    synchronized void released(int capacity) {
        pooledBytes -= capacity;
        if (pooledBytes < 0) {
            throw new IllegalStateException("Accounting underflow");
        }
    }
}
~~~

Đây là minh họa accounting đơn giản; production cần đồng bộ hóa reservation và release trong cùng critical section, xử lý overflow, duplicate release và concurrent allocation. Không dùng một phép check rồi tăng counter ở hai thời điểm tách rời vì nhiều thread có thể cùng vượt budget.

Khi return buffer:

1. Xác nhận lease đã đóng và không còn I/O đang dùng buffer.
2. Reset position/limit.
3. Xóa nội dung nhạy cảm nếu policy yêu cầu.
4. Kiểm tra capacity và tổng byte pool còn ngân sách.
5. Giữ lại nếu đạt; nếu không, loại khỏi pool theo cơ chế release phù hợp.

## 18. Ví dụ: validation theo idle age

Không nhất thiết ping mọi socket mỗi lần borrow. Có thể dùng idle age để quyết định khi nào cần remote validation:

~~~java
boolean shouldProbe(
        long nowNanos,
        long lastUsedNanos,
        long probeAfterNanos) {

    long idleNanos = nowNanos - lastUsedNanos;
    return idleNanos >= probeAfterNanos;
}
~~~

Dùng monotonic time để đo duration. Không dùng wall-clock timestamp vì đồng hồ hệ thống có thể nhảy. Giá trị probeAfter cần thấp hơn idle timeout của peer nếu muốn phát hiện stale connection trước khi giao cho caller.

Nếu probe timeout, invalidate connection. Nếu probe thành công, caller vẫn phải xử lý connection reset trong lúc dùng. Idle-age policy là cách giảm số probe, không phải bảo đảm socket sống.

## 19. Những lỗi thường gặp

- **Chỉ validate khi create:** resource có thể stale trong thời gian idle.
- **Chỉ validate khi borrow:** không phát hiện state bẩn do caller trước để lại nếu không reset khi return.
- **Chỉ validate khi return:** caller kế tiếp vẫn có thể nhận resource đã hỏng trong idle.
- **Coi ping thành công là bảo đảm:** peer có thể đóng ngay sau health check.
- **Bỏ qua reset/passivation:** request context, buffer hoặc credential có thể rò sang caller sau.
- **Return resource trước khi async operation kết thúc:** hai caller có thể dùng cùng resource đồng thời.
- **Double return:** cùng resource xuất hiện hai lần trong idle queue.
- **Không invalidate sau lỗi protocol:** resource hỏng tiếp tục được giao.
- **Validation không có timeout:** borrow hoặc return có thể block vô hạn.
- **Probe mọi resource quá thường xuyên:** tạo thêm tải lên dependency.
- **Pool không có max capacity:** có thể làm cạn socket, native memory hoặc remote quota.
- **Wait queue không giới hạn:** giữ nhiều request context và làm tăng heap.
- **Pool object rẻ:** thêm lock, lifecycle và validation không cần thiết.
- **Dùng pool thay cho ExecutorService:** trộn lifecycle thread với lifecycle task.
- **Giữ direct buffer idle vô hạn:** native memory không nằm trong heap budget.
- **Không đo destroy failure:** resource native/OS có thể bị leak âm thầm.

## 20. Checklist kiểm tra create, borrow và return

- [ ] Kiểm tra cấu hình pool trước khi tạo resource.
- [ ] Create chỉ publish resource sau khi allocation và validation đạt.
- [ ] Nếu create thất bại giữa chừng, cleanup mọi phần đã cấp phát.
- [ ] Đặt maxTotal/maxIdle/minIdle và byte budget phù hợp.
- [ ] Borrow có timeout và admission/backpressure.
- [ ] Activate resource trước khi giao lease theo contract của pool.
- [ ] Validate stale resource theo local/protocol/remote policy.
- [ ] Mọi validation có timeout và retry budget.
- [ ] Mỗi resource chỉ có một lease độc quyền nếu API không thread-safe.
- [ ] Caller dừng mọi operation/async task trước khi return.
- [ ] Return xác minh đúng pool, đúng lease và chống double return.
- [ ] Reset/passivate toàn bộ state request-specific.
- [ ] Xóa credential hoặc dữ liệu nhạy cảm theo policy.
- [ ] Validate hậu điều kiện; reset fail thì invalidate/destroy.
- [ ] Resource quá tuổi hoặc pool đã đóng không được quay lại Idle.
- [ ] Theo dõi create/validate/borrow/return/destroy metrics.
- [ ] Kiểm thử stale resource, reset failure, double return và concurrent borrow.
- [ ] Soak test xác minh active/idle và native/FD usage trở về baseline.

## 21. Nguyên tắc áp dụng

- Pool giữ resource có lifecycle; caller mượn một lease trong thời gian giới hạn.
- Create validation kiểm tra allocation, cấu hình và trạng thái ban đầu.
- Borrow validation phát hiện resource stale sau thời gian idle và trước khi giao cho caller.
- Return phải xác minh ownership, kết thúc operation, reset/passivate và kiểm tra hậu điều kiện.
- Validation, activation và passivation có thể được sắp thứ tự khác nhau tùy thư viện; phải theo contract của implementation.
- Health check giảm rủi ro nhưng không loại bỏ race condition; caller vẫn xử lý lỗi lúc sử dụng.
- Resource không reset an toàn thì nên destroy thay vì reuse.
- Pool cần giới hạn capacity, borrow wait, idle retention và retry.
- Direct buffer cần budget theo byte; thread/executor thường cần lifecycle service-level thay vì pool object tùy tiện.
- Theo dõi riêng create, borrow, return, validation và destroy để tìm đúng điểm gây leak hoặc nghẽn.
- Chỉ đưa resource trở lại Idle sau khi toàn bộ operation và state của lease trước đã kết thúc.

Kiểm tra tài nguyên ở create, borrow và return tạo thành ba lớp bảo vệ liên tiếp. Khi pool có lifecycle state rõ, lease ownership đơn nhất, validation có timeout và reset đầy đủ, ứng dụng có thể tái sử dụng socket, buffer hoặc codec theo nhu cầu mà không chuyển lỗi hay state của lượt dùng trước sang caller tiếp theo.
