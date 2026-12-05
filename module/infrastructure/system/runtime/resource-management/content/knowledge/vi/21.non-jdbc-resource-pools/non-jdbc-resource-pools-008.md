# Reset trạng thái trước khi chuyển tài nguyên cho người mượn khác

## Vì sao resource pool phải reset trước khi cho mượn lại?

Resource pool giữ và tái sử dụng object hoặc handle đắt để tạo mới, chẳng hạn buffer, parser, compressor, native context, client session hoặc resource I/O. Khi borrower trả resource, object vẫn có thể chứa dữ liệu, cấu hình và trạng thái từ lần sử dụng trước.

Nếu pool đưa resource đó cho borrower tiếp theo mà không reset, trạng thái cũ có thể ảnh hưởng request mới:

- Buffer còn `position`, `limit` hoặc byte payload cũ.
- Parser còn token, namespace, error flag hoặc reference từ document trước.
- Compressor/decompressor còn dictionary hoặc trạng thái stream cũ.
- Object mutable còn collection, callback, tenant ID hoặc credential của borrower trước.
- File tạm còn nội dung cũ ở cuối file hoặc file pointer chưa về vị trí đầu.
- Protocol session còn unread response, transaction hoặc authentication context chưa kết thúc.

Đây không chỉ là lỗi logic. Nếu dữ liệu cũ chứa thông tin nhạy cảm, borrower mới có thể đọc được dữ liệu của borrower trước. Nếu resource còn trạng thái lỗi, thao tác tiếp theo có thể hỏng theo cách khó tái hiện. Vì vậy, pool cần một hợp đồng rõ: **borrower hoàn tất và nhả quyền sử dụng; pool reset/passivate; pool xác minh invariant; chỉ sau đó resource mới trở lại trạng thái idle để cấp cho borrower khác**.

## 1. Lifecycle của một resource được pool quản lý

Một lifecycle điển hình gồm:

1. **Create**: tạo resource và khởi tạo cấu hình nền.
2. **Borrow**: pool cấp resource cho đúng một borrower; borrower có quyền sử dụng độc quyền trong lease.
3. **Activate**: chuẩn bị resource cho lần sử dụng mới, nếu loại resource cần bước này.
4. **Use**: borrower thực hiện công việc trong phạm vi lease.
5. **Return**: borrower ngừng mọi thao tác đồng bộ và bất đồng bộ trên resource, rồi trả lease.
6. **Passivate/reset**: pool xóa state theo hợp đồng, đưa resource về baseline.
7. **Validate**: kiểm tra resource vẫn an toàn để tái sử dụng.
8. **Idle**: resource được đưa vào pool chờ borrower tiếp theo.
9. **Destroy**: nếu resource hỏng, reset lỗi hoặc hết tuổi, pool đóng/giải phóng resource thay vì tái sử dụng.

```mermaid
flowchart TD
    A[Create resource] --> B[Borrow exclusive lease]
    B --> C[Activate]
    C --> D[Borrower sử dụng]
    D --> E[Borrower dừng mọi thao tác]
    E --> F[Return resource]
    F --> G[Passivate / reset state]
    G --> H{Reset và validation đạt?}
    H -->|Có| I[Idle pool]
    I --> B
    H -->|Không| J[Destroy resource]
    J --> K[Create replacement khi cần]
```

`Activate` và `passivate` là tên thường thấy trong các thư viện object pool. Không phải resource nào cũng cần cả hai. Điều quan trọng là pool phải xác định rõ trạng thái trước khi borrower nhận và sau khi borrower trả.

## 2. Phân biệt reset, cleanup, validation và destroy

Các bước này có mục đích khác nhau:

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| Reset/passivate | Xóa state riêng của borrower trước và đưa object về baseline | Clear buffer, xóa collection, reset parser |
| Cleanup | Kết thúc tài nguyên phụ được tạo trong lease | Đóng stream, xóa temp file, unregister listener |
| Validation | Kiểm tra resource còn hợp lệ và đáp ứng invariant tái sử dụng | Buffer còn writable, native handle chưa đóng |
| Activate | Chuẩn bị baseline cho borrower mới | Đặt mode mặc định, gắn context mới |
| Destroy/invalidate | Loại resource không thể reset hoặc không còn an toàn | Đóng channel, giải phóng native memory |

Reset không thể thay thế cleanup. Ví dụ, reset một parser không tự đóng file stream mà borrower đã mở. Cleanup cũng không nhất thiết xóa state trong object: đóng một temporary stream không tự xóa dữ liệu trong buffer được giữ lại.

Validation không có nghĩa là thử mọi thao tác nghiệp vụ. Nó kiểm tra những invariant đủ để quyết định resource có thể được cấp lại. Một resource có thể pass validation ở thời điểm kiểm tra rồi hỏng ngay sau đó; borrower vẫn phải xử lý lỗi runtime.

## 3. Định nghĩa baseline và reset contract

Trước khi đưa một loại resource vào pool, hãy mô tả trạng thái sạch mà borrower mới được phép nhìn thấy. Contract nên trả lời:

1. Trường nào phải trở về giá trị mặc định?
2. Dữ liệu cũ nào phải xóa khỏi heap/off-heap hoặc storage?
3. Resource phụ nào phải đóng hoặc unregister?
4. Những trạng thái nào không thể reset và buộc phải destroy?
5. Reset có thể ném lỗi hoặc timeout không?
6. Reset có idempotent không, tức gọi lặp có còn an toàn không?
7. Resource có thể được reset khi đang có I/O hoặc callback chạy không?
8. Validation cần kiểm tra những invariant nào sau reset?

Ví dụ baseline cho một buffer pool:

| Thuộc tính | Baseline trước khi cho mượn |
|---|---|
| `position` | `0` |
| `limit` | `capacity` |
| `mark` | Không tồn tại |
| Nội dung byte | Zero nếu buffer từng chứa dữ liệu nhạy cảm |
| Ownership | Không có borrower cũ hoặc I/O đang truy cập |
| Trạng thái | Writable, chưa đóng, capacity đúng loại |
| Metadata | Không còn request ID, tenant ID hoặc callback cũ |

Không phải mọi resource cần xóa toàn bộ nội dung. Reset chỉ `position/limit` có thể đủ cho buffer chứa dữ liệu không nhạy cảm nếu code luôn ghi đè trước khi đọc. Nhưng nếu buffer chứa token, PII, secret hoặc payload tenant, cần xóa byte cũ trước khi chuyển sang borrower khác.

## 4. Reset ByteBuffer đúng cách

`ByteBuffer.clear()` không xóa dữ liệu. Nó chỉ đặt `position = 0`, `limit = capacity` và bỏ mark. Các byte từ lần sử dụng trước vẫn còn nguyên trong vùng nhớ.

Ví dụ reset buffer dùng lại:

```java
import java.nio.ByteBuffer;

static void resetForNextBorrower(ByteBuffer buffer, boolean containsSensitiveData) {
    if (buffer.isReadOnly()) {
        throw new IllegalStateException("Pooled buffer must be writable");
    }

    buffer.clear();
    if (containsSensitiveData) {
        while (buffer.hasRemaining()) {
            buffer.put((byte) 0);
        }
    }
    buffer.clear();
}
```

Sau khi ghi zero, gọi `clear()` lần nữa để borrower mới nhìn thấy vùng có thể ghi từ đầu. Cách này hoạt động với buffer writable trên heap hoặc direct. Không thể zero buffer read-only.

### 4.1. Khi nào cần zero hóa?

Zero hóa có chi phí CPU tỷ lệ với capacity. Chỉ bật cho loại buffer có thể chứa dữ liệu nhạy cảm hoặc khi contract yêu cầu không để lộ dữ liệu cũ. Nếu dữ liệu không nhạy cảm, reset position/limit và bảo đảm ghi đè trước khi đọc có thể phù hợp hơn.

Không dựa vào `ByteBuffer.clear()` để xóa secret. Cũng không trả buffer về pool khi asynchronous I/O hoặc native operation còn có thể đọc/ghi vùng nhớ đó; reset sớm có thể làm hỏng dữ liệu đang truyền và lộ dữ liệu sang consumer khác.

### 4.2. Heap và direct buffer

Với heap buffer, dữ liệu nằm trong backing array có thể được chia sẻ qua `array()` nếu buffer cho phép. Với direct buffer, dữ liệu ở ngoài heap; việc zero hóa vẫn có thể thực hiện bằng các thao tác `put()` khi buffer writable, nhưng cần tính CPU cost và quản lý vòng đời native memory.

Nếu pool dùng buffer slice/duplicate, cần hiểu các view có thể chia sẻ cùng vùng nhớ. Reset một view không tách vùng nhớ khỏi view khác; không được giữ alias cũ sau khi lease trả về pool.

## 5. Reset object mutable và parser

Object mutable có thể giữ state ngoài dữ liệu chính:

- Collection/list/map chứa item từ borrower trước.
- Error flag hoặc exception cũ.
- Locale, timezone, tenant, authorization context.
- Callback, listener, reference tới request/response.
- Counter, offset, sequence number hoặc parser state.
- Thread-local hoặc context gắn với execution.

Reset nên xóa cả dữ liệu lẫn reference để GC có thể thu hồi object không còn dùng. Đặc biệt, không giữ reference tới request lớn trong một object pool lâu dài; một field cũ có thể khiến toàn bộ object graph không được thu hồi.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

final class ReusableParser {
    private final StringBuilder text = new StringBuilder();
    private final List<String> tokens = new ArrayList<>();
    private String tenantId;
    private RuntimeException previousFailure;
    private boolean failed;

    void begin(String tenant) {
        if (failed) {
            throw new IllegalStateException("Parser must be reset before reuse");
        }
        tenantId = tenant;
    }

    void reset() {
        text.setLength(0);
        tokens.clear();
        tenantId = null;
        previousFailure = null;
        failed = false;
    }

    void markFailed(RuntimeException failure) {
        previousFailure = failure;
        failed = true;
    }
}
```

Ví dụ chỉ minh họa state đơn giản. Nếu parser bên dưới là thư viện có `reset()` riêng, hãy gọi API đó theo contract. Nếu parser lỗi ở trạng thái không thể phục hồi hoặc giữ native state không xác định, destroy parser và tạo instance mới an toàn hơn.

### 5.1. Reset CharsetDecoder và codec

Decoder/encoder có thể giữ trạng thái giữa các lần gọi, đặc biệt khi một ký tự hoặc frame bị chia qua nhiều chunk. Khi tái sử dụng, gọi `reset()` theo API sau khi operation trước đã kết thúc và flush/finalize theo đúng protocol của codec.

Không reset decoder khi còn byte đầu vào hoặc output của operation trước chưa được xử lý. Không dùng chung một decoder đồng thời cho nhiều borrower.

## 6. Reset compressor, inflater và native context

Các resource có native state thường có API reset và API destroy khác nhau.

Ví dụ Java `Deflater`:

```java
import java.util.zip.Deflater;

Deflater deflater = new Deflater();
deflater.setInput(inputBytes);
deflater.finish();
while (!deflater.finished()) {
    int count = deflater.deflate(outputBuffer);
    consume(outputBuffer, count);
}

// Passivation khi tái sử dụng: chỉ reset sau khi output đã được tiêu thụ.
deflater.reset();
// Destroy khi loại khỏi pool: gọi deflater.end() đúng một lần.
```

`Deflater.reset()` đưa compressor về trạng thái ban đầu để dùng lại; `Deflater.end()` giải phóng native state và không được gọi nếu định tiếp tục tái sử dụng instance. `Inflater` có semantics tương tự với `reset()` và `end()`.

Với native context khác, đọc rõ API nào reset state và API nào free handle. Nếu reset thất bại hoặc native handle có thể đã hỏng, không đưa object trở lại pool. Gọi destroy đúng một lần theo ownership.

## 7. Resource có file, socket hoặc protocol state

Không phải mọi resource đều an toàn để tái sử dụng chỉ bằng cách đặt lại vài field.

### 7.1. File và file handle

Nếu pool tái sử dụng một file handle, cần xác định:

- File pointer/position có được đặt về vị trí mong muốn không?
- File có được truncate hoặc xóa dữ liệu cũ không?
- Output buffer có được flush và đóng không?
- Lock/file mapping cũ đã được release chưa?
- Tên file có được gắn với borrower mới và không trùng tenant khác không?

Nếu file chứa dữ liệu của borrower trước, chỉ seek về offset 0 không đủ. Cần truncate/overwrite an toàn hoặc dùng file mới. Với file tạm, thường an toàn hơn khi tạo tên file mới theo lease và xóa file sau khi hoàn tất thay vì cố tái sử dụng file có state phức tạp.

### 7.2. Socket và protocol connection

Một TCP socket đang mở có state protocol và peer state. Để tái sử dụng connection, cần bảo đảm request trước đã đọc hết response, không còn frame dư, không còn transaction/session context cũ và protocol cho phép reuse. Với HTTP, connection pool/client quản lý framing và reuse; không tự lấy raw socket rồi chỉ clear buffer.

Nếu không thể chứng minh stream đã về ranh giới message hợp lệ, hãy đóng connection. Một response byte còn sót có thể bị hiểu nhầm là response của request tiếp theo.

### 7.3. Authentication và tenant context

Không để credential, tenant ID, authorization header, trace context hoặc session variable của borrower trước tồn tại trong resource cấp lại. Nếu resource đại diện một authenticated session không thể reset identity an toàn, pool phải phân vùng theo identity hoặc destroy session khi trả về.

Không dùng pool chung để tái sử dụng một session đã xác thực cho tenant khác trừ khi giao thức có API logout/reset rõ ràng và pool xác minh được trạng thái sau reset.

## 8. Return contract: borrower phải dừng trước khi reset

Pool chỉ có thể reset an toàn khi borrower đã ngừng truy cập resource. Một lỗi phổ biến là trả buffer/resource về pool ngay sau khi gửi task bất đồng bộ:

```java
PooledBuffer buffer = pool.borrowObject();
executor.submit(() -> writeToNetwork(buffer));
pool.returnObject(buffer); // Sai: task có thể vẫn đang sử dụng buffer.
```

Task network vẫn có thể đọc buffer sau khi pool đã cấp nó cho borrower khác. Kết quả là data race, dữ liệu bị ghi đè hoặc lộ nội dung giữa request.

Phải đợi completion/cancellation thực sự kết thúc trước khi trả lease:

```java
PooledBuffer buffer = pool.borrowObject();
boolean reusable = false;
try {
    CompletionStage<Void> write = writeToNetworkAsync(buffer);
    write.toCompletableFuture().join();
    reusable = true;
} finally {
    if (reusable) {
        pool.returnObject(buffer);
    } else {
        pool.invalidateObject(buffer);
    }
}
```

Ví dụ giả định `writeToNetworkAsync` chỉ hoàn tất khi không còn truy cập buffer. Nếu API chỉ báo caller đã hủy nhưng native I/O vẫn đang sử dụng vùng nhớ, chưa được trả buffer; cần đợi callback/contract xác nhận operation đã kết thúc.

## 9. Reset thất bại: invalidate và destroy

Reset có thể thất bại vì stream không đóng được, native handle lỗi, parser ở state không phục hồi hoặc validation phát hiện invariant sai. Không được bắt exception rồi vẫn đưa resource về idle.

Quy trình an toàn:

1. Đánh dấu resource không còn eligible để reuse.
2. Ngăn borrower mới nhận resource.
3. Thử cleanup những resource phụ còn có thể đóng an toàn.
4. Gọi destroy/free/close theo đúng ownership.
5. Ghi metric/log nguyên nhân và resource type.
6. Pool tạo replacement khi cần và còn capacity.

Nếu destroy cũng thất bại, ghi nhận lỗi cleanup và theo dõi resource bị rò rỉ. Không âm thầm coi nó đã được giải phóng.

### 9.1. Reset nên idempotent

Nếu có thể, thiết kế reset để gọi nhiều lần vẫn đưa resource về cùng baseline. Điều này hữu ích khi cleanup được gọi từ nhiều nhánh lỗi hoặc retry. Tuy nhiên, idempotent reset không cho phép nhiều borrower cùng gọi reset đồng thời; lease vẫn phải độc quyền.

### 9.2. Phân biệt lỗi của borrower và lỗi của resource

Borrower có thể ném exception nhưng resource vẫn reset được. Ngược lại, borrower có thể kết thúc bình thường nhưng để resource ở trạng thái không an toàn. Không quyết định reuse chỉ dựa trên việc operation thành công/thất bại; phải kiểm tra reset/validation contract.

## 10. Ví dụ với Apache Commons Pool

Apache Commons Pool cung cấp lifecycle hooks cho object pool. `PooledObjectFactory`/`BasePooledObjectFactory` cho phép định nghĩa create, activate, passivate, validate và destroy.

Ví dụ một pool buffer:

```java
import java.nio.ByteBuffer;
import org.apache.commons.pool2.BasePooledObjectFactory;
import org.apache.commons.pool2.PooledObject;
import org.apache.commons.pool2.impl.DefaultPooledObject;

final class PooledBuffer implements AutoCloseable {
    private final ByteBuffer buffer;
    private boolean closed;

    PooledBuffer(int capacity) {
        this.buffer = ByteBuffer.allocateDirect(capacity);
    }

    ByteBuffer buffer() {
        if (closed) {
            throw new IllegalStateException("Buffer resource is closed");
        }
        return buffer;
    }

    void resetForNextBorrower() {
        if (closed || buffer.isReadOnly()) {
            throw new IllegalStateException("Buffer cannot be reused");
        }
        buffer.clear();
        while (buffer.hasRemaining()) {
            buffer.put((byte) 0);
        }
        buffer.clear();
    }

    boolean isUsable() {
        return !closed && !buffer.isReadOnly() && buffer.capacity() > 0;
    }

    boolean isAtBaseline() {
        return isUsable()
                && buffer.position() == 0
                && buffer.limit() == buffer.capacity();
    }

    @Override
    public void close() {
        closed = true;
        // Direct buffer native memory được JVM quản lý và thu hồi sau đó;
        // không dùng API nội bộ để ép unmap/free.
    }
}

final class BufferFactory extends BasePooledObjectFactory<PooledBuffer> {
    private final int capacity;

    BufferFactory(int capacity) {
        this.capacity = capacity;
    }

    @Override
    public PooledBuffer create() {
        return new PooledBuffer(capacity);
    }

    @Override
    public PooledObject<PooledBuffer> wrap(PooledBuffer buffer) {
        return new DefaultPooledObject<>(buffer);
    }

    @Override
    public void activateObject(PooledObject<PooledBuffer> pooled) {
        if (!pooled.getObject().isAtBaseline()) {
            throw new IllegalStateException("Invalid pooled buffer");
        }
    }

    @Override
    public void passivateObject(PooledObject<PooledBuffer> pooled) {
        pooled.getObject().resetForNextBorrower();
    }

    @Override
    public boolean validateObject(PooledObject<PooledBuffer> pooled) {
        return pooled.getObject().isUsable();
    }

    @Override
    public void destroyObject(PooledObject<PooledBuffer> pooled) {
        pooled.getObject().close();
    }
}
```

`passivateObject()` là nơi reset trước khi object trở lại trạng thái idle; `activateObject()` kiểm tra/chuẩn bị trước khi borrower nhận; `validateObject()` xác minh invariant; `destroyObject()` giải phóng object khi pool loại bỏ. Pool configuration quyết định khi nào chạy validation khi borrow/return; hãy kiểm tra đúng version Commons Pool đang dùng và không giả định thứ tự callback nếu chưa xác minh.

Trong ví dụ, `validateObject()` chỉ kiểm tra resource còn dùng được, không yêu cầu buffer đã ở baseline vì một số pool có thể validate-on-return trước khi gọi passivation. `activateObject()` kiểm tra baseline sau khi resource đã qua passivation. Hãy xác nhận callback order theo version và cấu hình pool cụ thể.

Trong ví dụ, `close()` đánh dấu wrapper không còn sử dụng được; vùng nhớ direct được JVM thu hồi theo lifecycle của direct buffer, không nhất thiết ngay tại thời điểm `destroyObject()` chạy. Nếu ứng dụng cần giải phóng off-heap xác định theo scope, chọn abstraction có API close/scope được hỗ trợ chính thức thay vì gọi cleaner nội bộ.

Ví dụ sử dụng cần luôn trả hoặc invalidate object:

```java
PooledBuffer buffer = pool.borrowObject();
boolean invalidate = false;
try {
    fillAndProcess(buffer.buffer());
} catch (Exception failure) {
    invalidate = true;
    throw failure;
} finally {
    if (invalidate) {
        pool.invalidateObject(buffer);
    } else {
        pool.returnObject(buffer);
    }
}
```

Trong ứng dụng thực tế, borrower có thể ném exception nhưng resource vẫn sạch sau reset; quyết định invalidate có thể dựa trên loại lỗi và trạng thái resource. Pool sẽ gọi passivation/validation theo cấu hình. Nếu passivation ném lỗi, resource không được coi là reusable; kiểm tra contract của pool version để xác nhận cách destroy/replacement được xử lý.

### 10.1. Đóng pool theo application lifecycle

Pool là resource dài hạn và cần owner shutdown rõ ràng:

```java
GenericObjectPool<PooledBuffer> pool =
        new GenericObjectPool<>(new BufferFactory(64 * 1024), config);

try {
    runService(pool);
} finally {
    pool.close();
}
```

Không đóng pool từ request handler. Khi shutdown, ngừng nhận borrow mới, drain/cancel borrower theo chính sách rồi đóng pool. Các lease đang hoạt động cần được xử lý theo contract của thư viện.

## 11. Reset state không được làm mất an toàn dữ liệu

Reset thường xóa dữ liệu cũ, nhưng phải làm đúng thời điểm và đúng vùng nhớ.

- Không zero buffer khi consumer async còn đang đọc.
- Không reset parser khi callback cũ còn có thể ghi state.
- Không trả object chứa credential/tenant context trước khi xóa hoặc phân vùng identity.
- Không chỉ clear collection nếu phần tử vẫn được giữ bởi field/callback khác.
- Không ghi log payload nhạy cảm trong quá trình debug reset.
- Không dùng `ByteBuffer.clear()` như bằng chứng nội dung đã bị xóa.

Với secret, việc zero hóa trong Java không phải bảo đảm tuyệt đối rằng mọi bản sao đã biến mất: dữ liệu có thể từng được copy sang String bất biến, heap snapshot, log hoặc buffer khác. Thiết kế nên giảm số bản sao, giữ secret trong vùng mutable có lifecycle ngắn và tránh chuyển secret sang object pool dùng chung nếu không cần.

## 12. Reset và thread safety

Object pool thường đảm bảo một object chỉ được borrow bởi một borrower tại một thời điểm nếu dùng đúng API. Nhưng sau khi borrower return, nếu vẫn giữ reference thì có thể tiếp tục truy cập object đã thuộc về pool hoặc borrower mới.

Các quy tắc:

1. Không giữ alias sau khi trả resource.
2. Không truyền resource sang thread khác nếu lease không chuyển ownership rõ ràng.
3. Nếu dùng async operation, lease kéo dài tới completion/cancel confirmation.
4. Reset chỉ chạy khi borrower cũ đã dừng mọi truy cập.
5. Không reset đồng thời với validation/activation hoặc borrower mới.
6. Nếu không thể chứng minh quiescence, destroy resource thay vì tái sử dụng.

### 12.1. Double return và stale borrower

Trả cùng một object hai lần có thể khiến pool tạo hai lease logic cùng trỏ tới một object hoặc báo lỗi theo implementation. Dùng lease wrapper/ownership token có trạng thái `OPEN`, `RETURNING`, `RETURNED`, `INVALIDATED`; thao tác return chỉ thành công một lần.

Nếu hệ thống có task bất đồng bộ và resource ID có thể được tái sử dụng, gắn generation/version vào lease. Callback cũ phải xác minh generation trước khi thay đổi state hoặc trả resource, tránh stale callback tác động lên borrower mới.

## 13. Metrics và chẩn đoán reset

Theo dõi riêng pool và loại resource:

| Metric | Mục đích |
|---|---|
| Active/borrowed | Số resource đang được borrower giữ |
| Idle/available | Số resource đã reset và sẵn sàng |
| Pending borrow | Số borrower đang chờ pool |
| Borrow duration | Phát hiện lease giữ quá lâu |
| Reset/passivation duration | Đo chi phí đưa resource về baseline |
| Reset failure | Số resource không reset được |
| Validation failure | Số resource không đạt invariant |
| Destroy count/reason | Resource bị loại do lỗi, tuổi hoặc shutdown |
| Recreate rate | Tỷ lệ tạo mới do reset/validation thất bại |
| Resource bytes/capacity | Tổng heap/off-heap đang được pool giữ |
| Sensitive wipe bytes/time | Chi phí zero hóa dữ liệu nhạy cảm |

Các dấu hiệu cần chú ý:

- Reset duration tăng: reset đang làm I/O hoặc xóa vùng nhớ quá lớn.
- Validation failure tăng sau idle: resource bị hạ tầng đóng hoặc state không được reset.
- Active tăng nhưng idle thấp: borrower giữ lâu, leak hoặc concurrency cao.
- Destroy/recreate tăng: reset contract quá nghiêm hoặc resource bị lỗi thường xuyên.
- Pool idle lớn nhưng memory cao: pool giữ quá nhiều resource rảnh hoặc capacity mỗi object quá lớn.
- Dữ liệu cũ xuất hiện ở borrower mới: reset thiếu field/region hoặc resource được return trước khi operation kết thúc.

Không log toàn bộ nội dung resource để tìm lỗi dữ liệu cũ. Dùng resource ID, generation, owner ID, state transition và checksum/marker an toàn.

## 14. Kiểm thử reset contract

Mỗi loại pooled resource cần test baseline và các đường lỗi:

1. Borrower A ghi dữ liệu, return; borrower B nhận resource và không thấy state của A.
2. Buffer có position/limit/mark khác mặc định trước khi return.
3. Buffer chứa secret phải được zero trước khi borrower khác nhận.
4. Parser lỗi giữa chừng rồi được return; state lỗi không rò sang lần borrow sau.
5. Compressor/decoder được reset sau khi operation hoàn tất và tái sử dụng nhiều lần.
6. Cleanup resource phụ ném exception; pool phải invalidate/destroy.
7. Validation thất bại; resource không được cấp lại.
8. Borrower return trong khi async I/O vẫn chạy; test phải phát hiện và ngăn reuse sớm.
9. Double return hoặc stale callback; chỉ một lease được release.
10. Reset bị gọi lặp; không làm hỏng resource nếu contract tuyên bố idempotent.
11. Pool shutdown khi có active lease; không giải phóng vùng nhớ đang được dùng.
12. Load test để đo reset latency, recreate rate, pool wait và memory footprint.

Một test hữu ích là viết dữ liệu marker riêng của borrower A vào mọi field/buffer, trả resource, rồi borrow cho B và xác minh baseline. Kiểm tra cả reference/object graph và nội dung byte, không chỉ một vài field hiển thị.

## 15. Những lỗi reset thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi `ByteBuffer.clear()` | Byte cũ vẫn còn trong vùng nhớ | Zero hóa khi dữ liệu nhạy cảm; reset position/limit |
| Quên clear collection/reference | Giữ object graph lớn hoặc dữ liệu borrower trước | Xóa collection và field tham chiếu |
| Reset khi async I/O chưa kết thúc | Data race và dữ liệu bị ghi đè | Giữ lease tới completion thực tế |
| Reset lỗi nhưng vẫn return | Borrower sau nhận resource hỏng | Invalidate/destroy |
| Dùng validation thay reset | Resource vẫn valid nhưng mang state cũ | Reset contract riêng và validation sau đó |
| Dùng cleanup thay reset | Stream đã đóng nhưng buffer/metadata còn cũ | Xử lý cả resource phụ lẫn state nội bộ |
| Reuse socket chưa đọc hết response | Byte cũ bị hiểu thành message mới | Drain đúng framing hoặc đóng connection |
| Giữ tenant/credential context | Rò dữ liệu giữa tenant | Clear identity hoặc phân vùng pool |
| Gọi `Deflater.end()` khi return | Native state đã giải phóng, không thể reuse | `reset()` khi reuse; `end()` khi destroy |
| Trả resource hai lần | Pool có thể cấp cùng object cho nhiều borrower | Lease token và return-once guard |
| Pool không giới hạn idle objects | Giữ heap/off-heap không cần thiết | Max idle, eviction và memory budget |

## 16. Checklist review trước khi cho resource trở lại pool

1. Borrower cũ đã dừng mọi truy cập đồng bộ và bất đồng bộ chưa?
2. Ownership lease đã được chuyển trả đúng một lần chưa?
3. Resource phụ như stream, listener, timer, callback và temp file đã cleanup chưa?
4. Buffer position/limit/mark đã về baseline chưa?
5. Dữ liệu nhạy cảm có cần zero hóa không?
6. Collection, reference, tenant ID, credential và error state đã xóa chưa?
7. Parser/codec/native context đã reset theo API chính thức chưa?
8. Socket/protocol stream có đang ở ranh giới message hợp lệ không?
9. Reset có hoàn tất trong deadline và không block pool worker quá lâu không?
10. Validation có xác minh resource còn healthy và đúng loại không?
11. Nếu reset/validation thất bại, resource có bị invalidate/destroy không?
12. Có metric reset duration/failure, validation failure và recreate rate không?
13. Đã test borrower A/B, cancellation, double return, stale callback và shutdown chưa?
14. Pool có giới hạn max idle, total capacity và memory footprint không?

## Kết luận

Resource được tái sử dụng phải trở về baseline trước khi borrower tiếp theo nhận nó. Pool cần tách rõ cleanup resource phụ, reset/passivation state, validation invariant và destroy khi không thể phục hồi. `ByteBuffer.clear()` chỉ reset position/limit, không xóa byte; parser, codec, object mutable, file và protocol session đều có state riêng cần xử lý theo contract của chúng.

Borrower phải dừng mọi thao tác trước khi return; đặc biệt với async I/O, lease chỉ kết thúc khi operation thực sự không còn truy cập resource. Nếu reset hoặc validation thất bại, invalidate/destroy thay vì đưa resource hỏng trở lại pool. Kết hợp ownership độc quyền, reset có kiểm thử, metric passivation và giới hạn pool để tránh state leakage, data race và rò rỉ tài nguyên giữa các borrower.
