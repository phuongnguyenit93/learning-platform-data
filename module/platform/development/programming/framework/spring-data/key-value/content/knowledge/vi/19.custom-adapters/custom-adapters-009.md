# Chuyển đổi ngoại lệ, giải phóng tài nguyên và công bố giới hạn đồng thời

## Bối cảnh

Một custom adapter của Spring Data KeyValue là lớp nối giữa `KeyValueTemplate` và kho key–value cụ thể. Adapter có thể gọi một client từ xa, dùng connection pool, mở cursor hoặc thao tác trên một cấu trúc Map. Vì vậy, ngoài việc triển khai các thao tác đọc/ghi, adapter còn phải xác định cách biểu diễn lỗi, cách giải phóng tài nguyên và những bảo đảm truy cập đồng thời mà nó thực sự cung cấp.

`KeyValueAdapter` định nghĩa một abstraction chung, nhưng không tự áp đặt transaction, locking hay một consistency model giống nhau cho mọi backend. `AbstractKeyValueAdapter` hỗ trợ thực thi truy vấn và đếm thông qua `QueryEngine`; phần lưu trữ, quản lý client và concurrency vẫn thuộc trách nhiệm của adapter cụ thể.

Module `SPRING_DATA_KEY_VALUE` giúp thực hành entity, keyspace, `KeyValueTemplate`, repository và mở rộng adapter. Bài này trình bày cách chuyển ngoại lệ của backend sang hệ thống exception của Spring, đóng cursor và tài nguyên khi ứng dụng dừng, cũng như công bố chính xác giới hạn đồng thời để service sử dụng adapter an toàn.

## 1. Ranh giới trách nhiệm của custom adapter

`KeyValueAdapter` thống nhất các thao tác cơ bản như `put`, `get`, `delete`, `contains`, `count`, `entries`, `getAllOf`, `deleteAllOf` và `clear`. `KeyValueTemplate` dùng adapter để thực hiện các thao tác của `KeyValueOperations`.

Một custom adapter thường phải giải quyết bốn nhóm trách nhiệm:

| Trách nhiệm | Việc adapter cần làm |
| --- | --- |
| Truy cập store | Ánh xạ ID và keyspace sang API native của backend |
| Chuyển đổi lỗi | Nhận diện lỗi backend, giữ nguyên nguyên nhân và chuyển thành exception phù hợp |
| Vòng đời tài nguyên | Đóng client/cursor/pool mà adapter sở hữu khi không còn sử dụng |
| Truy cập đồng thời | Xác định thao tác nào an toàn giữa nhiều thread, key hoặc instance |

Không nên giả định các trách nhiệm này được giải quyết tự động chỉ vì adapter triển khai `KeyValueAdapter`. Interface chủ yếu mô tả các thao tác dữ liệu; concurrency và resource ownership phụ thuộc implementation.

## 2. Phân biệt exception của backend và exception của Spring

Client của backend có thể ném exception riêng, ví dụ:

- Lỗi trùng key.
- Timeout khi gửi lệnh hoặc chờ phản hồi.
- Không thể kết nối tới server.
- Lỗi xác thực hoặc quyền truy cập.
- Lỗi dữ liệu hoặc serialization.
- Xung đột version khi cập nhật có điều kiện.

Nếu để mọi exception native lan ra tầng service, mã nghiệp vụ phải phụ thuộc vào thư viện của backend. Spring cung cấp hệ thống `org.springframework.dao.DataAccessException` để chuẩn hóa lỗi truy cập dữ liệu.

Một số loại exception thường phù hợp:

| Tình huống backend | Exception Spring có thể dùng | Ý nghĩa |
| --- | --- | --- |
| Key đã tồn tại khi insert-only | `DuplicateKeyException` | Không thể tạo bản ghi vì key bị trùng |
| Timeout khi truy vấn | `QueryTimeoutException` | Thao tác vượt thời gian cho phép |
| Store hoặc kết nối không khả dụng | `DataAccessResourceFailureException` | Không thể truy cập tài nguyên dữ liệu |
| Vi phạm ràng buộc dữ liệu | `DataIntegrityViolationException` | Dữ liệu không thỏa ràng buộc của store |
| Optimistic locking/version conflict | `OptimisticLockingFailureException` | Bản ghi đã thay đổi kể từ lúc đọc |

Chỉ ánh xạ sang loại exception thể hiện đúng nguyên nhân. Không chuyển mọi lỗi thành `DuplicateKeyException` hoặc `DataAccessResourceFailureException` chỉ để có một kiểu exception thống nhất.

## 3. PersistenceExceptionTranslator và KeyValueTemplate

`KeyValueTemplate` cung cấp `setExceptionTranslator(PersistenceExceptionTranslator)` để cấu hình translator dùng chuyển đổi `RuntimeException`. Spring Data KeyValue cũng có `KeyValuePersistenceExceptionTranslator`, một triển khai cơ bản chuyển runtime exception sang exception thuộc hệ `org.springframework.dao`.

`PersistenceExceptionTranslator.translateExceptionIfPossible(...)` nhận runtime exception và trả về `DataAccessException` nếu nhận diện được. Nếu translator không xử lý loại exception đó, nó có thể trả về `null` để cho biết không thể chuyển đổi.

Ví dụ cấu hình translator riêng cho client của một kho từ xa:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public final class RemoteStoreExceptionTranslator
        implements PersistenceExceptionTranslator {

    @Override
    public DataAccessException translateExceptionIfPossible(RuntimeException ex) {
        if (ex instanceof RemoteDuplicateKeyException) {
            return new DuplicateKeyException("Key already exists", ex);
        }

        if (ex instanceof RemoteQueryTimeoutException) {
            return new QueryTimeoutException("Key-value operation timed out", ex);
        }

        if (ex instanceof RemoteUnavailableException) {
            return new DataAccessResourceFailureException(
                    "Key-value store is unavailable", ex);
        }

        return null;
    }
}
```

`RemoteDuplicateKeyException`, `RemoteQueryTimeoutException` và `RemoteUnavailableException` là các exception giả định do adapter/client định nghĩa. Trong project thực tế, thay chúng bằng kiểu exception của thư viện backend.

Đăng ký translator với template:

```java
KeyValueTemplate template = new KeyValueTemplate(adapter);
template.setExceptionTranslator(new RemoteStoreExceptionTranslator());
```

Nếu dùng Spring bean configuration, hãy cấu hình translator trong nơi tạo template để mọi service dùng cùng chính sách chuyển đổi lỗi.

## 4. Chuyển đổi lỗi tại ranh giới adapter

Adapter nên nhận diện exception native ngay tại nơi gọi client. Ví dụ:

```java
public Object put(Object id, Object value, String keyspace) {
    try {
        return client.put(keyspace, id, value);
    } catch (RemoteDuplicateKeyException
            | RemoteQueryTimeoutException
            | RemoteUnavailableException ex) {
        throw ex;
    } catch (RemoteClientException ex) {
        throw new RemoteStoreOperationException(
                "Could not write key-value entry", ex);
    }
}
```

Đoạn mã trên giữ riêng lỗi duplicate để translator ánh xạ chính xác, đồng thời bọc lỗi client tổng quát trong exception của adapter và giữ cause gốc. `RemoteStoreOperationException` là kiểu runtime exception do adapter định nghĩa.

Một số nguyên tắc khi chuyển lỗi:

1. **Giữ cause:** luôn truyền exception gốc vào constructor của exception mới để log và chẩn đoán còn đầy đủ stack trace.
2. **Giữ ngữ nghĩa:** phân biệt lỗi trùng key, timeout, unavailable, conflict và dữ liệu không hợp lệ.
3. **Không che lỗi lập trình:** `NullPointerException`, lỗi cast hoặc vi phạm invariant trong code adapter không nên bị biến thành lỗi mạng một cách máy móc.
4. **Không làm lộ bí mật:** tránh đưa password, token, payload nhạy cảm hoặc toàn bộ value vào message của exception.
5. **Không nuốt lỗi:** không catch rồi chỉ log và trả `null` nếu hợp đồng thao tác yêu cầu báo thất bại.

Nếu translator trả `null`, hãy để exception gốc tiếp tục được xử lý theo cơ chế của `KeyValueTemplate`. Chỉ cài translator khi adapter có quy tắc chuyển đổi cụ thể; không cần tạo một lớp translator chỉ để đổi tên mọi exception.

## 5. Retry phải dựa trên loại lỗi và tính idempotent

Không phải mọi lỗi truy cập dữ liệu đều có thể retry an toàn. Một timeout có thể xảy ra sau khi server đã ghi dữ liệu nhưng trước khi client nhận được phản hồi. Nếu gửi lại lệnh, thao tác có thể được thực hiện lần thứ hai.

| Thao tác | Rủi ro khi retry mù |
| --- | --- |
| `get` | Thường an toàn để thử lại, nhưng dữ liệu có thể thay đổi giữa hai lần đọc |
| `put` ghi đè cùng value tại cùng key | Có thể idempotent nếu payload và semantics backend không đổi |
| `insert` tạo key mới | Retry có thể gặp duplicate nếu lần đầu đã thành công |
| Tăng counter hoặc cộng dồn | Có thể áp dụng hai lần và làm sai kết quả |
| `delete` cùng key | Thường idempotent về trạng thái cuối, nhưng kết quả trả về có thể khác giữa các lần |
| Batch nhiều key | Có thể một phần đã thành công trước khi timeout |

Chỉ retry lỗi được phân loại là tạm thời và thao tác có semantics retry rõ ràng. Với lệnh ghi không idempotent, cân nhắc idempotency key, compare-and-set, operation ID hoặc cơ chế deduplication do backend hỗ trợ.

## 6. Phân biệt clear, deleteAllOf và destroy

Vòng đời adapter cần phân biệt xóa dữ liệu với giải phóng tài nguyên:

| Phương thức | Hợp đồng | Mục đích |
| --- | --- | --- |
| `delete(id, keyspace)` | Xóa một entry và trả value đã xóa nếu có | Xóa một key |
| `deleteAllOf(keyspace)` | Xóa các object thuộc keyspace | Dọn dữ liệu của một loại entity/namespace |
| `clear()` | Xóa toàn bộ object trong adapter | Xóa toàn bộ store |
| `destroy()` | Callback vòng đời từ `DisposableBean` | Giải phóng tài nguyên do adapter sở hữu |

`clear()` là thao tác dữ liệu có tác động rộng; không dùng nó thay cho `destroy()` khi mục tiêu chỉ là đóng client hoặc connection pool. Ngược lại, `destroy()` không nên âm thầm xóa dữ liệu bền vững nếu hợp đồng adapter chỉ yêu cầu giải phóng kết nối.

`KeyValueAdapter` kế thừa `DisposableBean`, vì vậy custom adapter có thể triển khai `destroy()` để đóng tài nguyên. `AbstractKeyValueAdapter` cũng nằm trong nhánh kế thừa của abstraction này. `KeyValueTemplate` đồng thời triển khai `DisposableBean`; khi tích hợp adapter riêng, hãy kiểm tra lifecycle implementation của đúng phiên bản Spring Data KeyValue và xác định rõ component nào sở hữu thao tác cleanup. Đặc biệt, xác minh rằng đóng application context không vô tình gọi thao tác xóa toàn bộ dữ liệu trên backend bền vững.

## 7. Quản lý resource ownership

Adapter có thể sử dụng một trong các mô hình sau:

- **Adapter tự tạo client:** adapter sở hữu client và phải đóng client trong `destroy()`.
- **Client được inject từ bean khác:** bean cung cấp client chịu trách nhiệm đóng; adapter không tự đóng tài nguyên dùng chung.
- **Connection pool được inject:** pool owner quản lý vòng đời pool; adapter chỉ mượn connection theo từng thao tác và trả connection về pool.
- **Cursor/iterator theo truy vấn:** nơi mở cursor phải đóng nó sau khi duyệt, kể cả khi vòng lặp gặp exception.

Ví dụ adapter sở hữu một client `AutoCloseable`:

```java
import java.util.concurrent.atomic.AtomicBoolean;

private final RemoteClient client;
private final AtomicBoolean closed = new AtomicBoolean();

@Override
public void destroy() throws Exception {
    if (closed.compareAndSet(false, true)) {
        client.close();
    }
}
```

Đây là phần field và method đặt bên trong class adapter, không phải implementation đầy đủ của `KeyValueAdapter`. Dùng `AtomicBoolean` để việc đóng lặp lại không gọi `close()` nhiều lần. Nếu `RemoteClient` được chia sẻ và do Spring quản lý ở bean khác, bỏ thao tác đóng client khỏi adapter và để bean sở hữu client thực hiện cleanup.

Không giữ connection mượn từ pool trong field của singleton adapter. Mỗi thao tác nên lấy connection, sử dụng và trả về pool bằng `try/finally` hoặc API quản lý tài nguyên của client.

## 8. Đóng CloseableIterator đúng cách

`KeyValueAdapter.entries(keyspace)` trả về `CloseableIterator<Map.Entry<Object, Object>>`. Với backend dùng cursor hoặc server-side iterator, iterator có thể giữ connection hay snapshot tài nguyên cho tới khi được đóng.

Hãy sử dụng try-with-resources:

```java
import java.util.Map;
import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("customers")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();
        process(entry.getKey(), entry.getValue());
    }
}
```

Khi `process(...)` ném exception, khối try-with-resources vẫn đóng iterator. Tránh lấy iterator rồi chỉ đóng khi vòng lặp kết thúc bình thường; đường lỗi hoặc `break` có thể làm rò rỉ cursor.

Nếu custom adapter tạo iterator từ một cursor native, wrapper `CloseableIterator` phải chuyển lời gọi `close()` tới cursor đúng một lần. Cần xác định iterator còn dùng được sau khi adapter bắt đầu shutdown hay không và từ chối thao tác mới sau khi adapter đóng.

## 9. Đăng ký adapter trong Spring

Khi adapter là bean Spring, container quản lý vòng đời bean và gọi callback hủy tương ứng với các bean triển khai `DisposableBean`.

Ví dụ khi adapter sở hữu client riêng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;

@Configuration
class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        RemoteClient client = RemoteClient.connect();
        return new RemoteKeyValueAdapter(client);
    }
}
```

Spring nhận diện `KeyValueAdapter` là `DisposableBean` và gọi `destroy()` khi bean factory đóng. Nếu khai báo thêm `KeyValueTemplate` hoặc `KeyValueOperations` bean, hãy kiểm tra toàn bộ graph lifecycle để tránh đóng cùng một client nhiều lần hoặc xóa dữ liệu ngoài ý muốn.

Không gọi `adapter.destroy()` thủ công trong service khi adapter là singleton do Spring quản lý. Service chỉ sử dụng `KeyValueOperations`; lifecycle owner chịu trách nhiệm cleanup.

## 10. Công bố giới hạn đồng thời của adapter

`KeyValueAdapter` không định nghĩa một concurrency guarantee chung cho mọi implementation. Custom adapter cần công bố các bảo đảm mà backend/client thực tế cung cấp.

Tối thiểu, tài liệu adapter nên trả lời:

| Khía cạnh | Câu hỏi cần công bố |
| --- | --- |
| Thread safety | Một instance adapter có thể được nhiều thread gọi đồng thời không? |
| Atomicity theo key | `put`, `delete` hoặc compare-and-set có nguyên tử trên cùng một key không? |
| Nhiều key | Một thao tác trên nhiều key có được thực hiện như một transaction không? |
| Read-after-write | Thread/client khác có nhìn thấy ngay dữ liệu vừa ghi không? |
| Isolation | Đọc đồng thời với ghi có thể thấy snapshot, dữ liệu cũ hay trạng thái trung gian? |
| Bulk operation | Batch có all-or-nothing hay có thể thành công một phần? |
| Iterator | `entries` là snapshot hay cursor live; khi có ghi/xóa đồng thời thì hành vi ra sao? |
| Nhiều instance | Bảo đảm có hiệu lực giữa các thread trong một JVM hay cả nhiều process/replica? |
| Ordering | Có bảo đảm thứ tự xử lý hoặc thứ tự duyệt không? |

Không nên dùng từ “thread-safe” mà không mô tả phạm vi. Một adapter có thể an toàn khi nhiều thread gọi các thao tác đơn lẻ, nhưng không bảo đảm một chuỗi `get` rồi `put` là nguyên tử.

## 11. Thread safety của client không đồng nghĩa transaction

Nếu backend client hỗ trợ nhiều thread, adapter có thể cho phép các lời gọi đồng thời. Tuy nhiên, điều đó không tự bảo đảm:

- Hai lệnh trên hai key được commit cùng nhau.
- Chuỗi đọc, kiểm tra điều kiện rồi ghi không bị thread khác chen vào.
- Batch không có trạng thái một phần khi một lệnh giữa batch thất bại.
- Các lần đọc từ nhiều replica luôn trả cùng một giá trị mới nhất.
- Iterator đang duyệt không bị ảnh hưởng khi dữ liệu bị thay đổi.

Ví dụ một service thực hiện read-modify-write:

```java
Counter counter = operations.findById("orders", Counter.class)
        .orElseThrow();

counter.setValue(counter.getValue() + 1);
operations.update(counter);
```

Hai thread có thể cùng đọc giá trị 10, cùng tính 11 rồi cùng ghi 11. Kết quả cuối là 11 thay vì 12. Mỗi lệnh adapter riêng lẻ có thể thread-safe nhưng quy trình vẫn mất cập nhật.

Nếu cần tăng counter nguyên tử, hãy dùng lệnh native như `INCR`, compare-and-set, atomic update hoặc transaction mà backend hỗ trợ. Nếu adapter không có primitive đó, phải công bố giới hạn và xử lý đồng bộ ở tầng có phạm vi phù hợp.

## 12. Phạm vi của khóa và đồng bộ hóa

Khóa `synchronized` hoặc `ReentrantLock` bên trong adapter chỉ phối hợp các thread dùng chung cùng instance/lock trong một JVM. Nó không khóa được:

- Một instance adapter khác trong cùng process nếu dùng lock khác.
- Một process khác trên máy khác.
- Một replica khác của ứng dụng.
- Một client ghi trực tiếp vào backend ngoài Spring.

Nếu backend được dùng bởi nhiều instance, cần cơ chế atomic, transaction, optimistic locking hoặc distributed lock do backend hỗ trợ. Không công bố một `synchronized` cục bộ như bảo đảm đồng bộ phân tán.

Với pool connection, không dùng chung một connection không thread-safe cho mọi request. Lấy connection theo thao tác từ pool hoặc tuân thủ mô hình chia sẻ được tài liệu client quy định. Nếu client có trạng thái mutable theo request, tạo context riêng cho từng thao tác.

## 13. Mẫu công bố concurrency contract

Có thể đặt mô tả trực tiếp trên class adapter hoặc trong tài liệu module:

```java
/**
 * Concurrency contract:
 * - The adapter instance accepts concurrent calls from multiple threads.
 * - Single-key put/get/delete follow the atomicity guarantees of RemoteClient.
 * - Read-modify-write sequences are not atomic.
 * - No transaction spans multiple keys.
 * - Entries iteration is weakly consistent while writes are in progress.
 * - Guarantees apply to one backend cluster, not to local JVM locks.
 */
public final class RemoteKeyValueAdapter extends AbstractKeyValueAdapter {
    // Adapter implementation.
}
```

Các câu trong ví dụ là mẫu để điền theo backend thật, không phải bảo đảm mặc định của Spring Data KeyValue. Nếu backend không cung cấp atomic put hoặc weakly consistent iterator, phải sửa nội dung cho đúng.

## 14. Kiểm thử exception translation và cleanup

Test cho exception translator nên xác nhận:

- Lỗi duplicate được chuyển thành `DuplicateKeyException`.
- Timeout được chuyển thành loại timeout phù hợp.
- Lỗi kết nối được chuyển thành lỗi resource.
- Cause gốc được giữ lại.
- Exception không được nhận diện trả về `null` để giữ nguyên đường xử lý gốc.
- Lỗi validation hoặc lỗi lập trình không bị phân loại sai thành lỗi backend.

Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class RemoteStoreExceptionTranslatorTest {

    private final RemoteStoreExceptionTranslator translator =
            new RemoteStoreExceptionTranslator();

    @Test
    void translatesDuplicateKeyAndPreservesCause() {
        RemoteDuplicateKeyException cause =
                new RemoteDuplicateKeyException("duplicate");

        RuntimeException translated =
                translator.translateExceptionIfPossible(cause);

        assertThat(translated).isInstanceOf(DuplicateKeyException.class);
        assertThat(translated).hasCause(cause);
    }
}
```

Test cleanup cần xác nhận `destroy()` đóng client do adapter sở hữu đúng một lần, không đóng client được chia sẻ và không gọi `clear()` ngoài chính sách dữ liệu. Test iterator nên xác nhận cursor được đóng cả khi duyệt hết, `break` hoặc có exception.

## 15. Kiểm thử concurrency theo contract đã công bố

Không có một test concurrency duy nhất chứng minh adapter an toàn trong mọi trường hợp. Hãy tạo test cho từng bảo đảm:

1. Nhiều thread ghi các key khác nhau.
2. Nhiều thread ghi cùng một key.
3. Hai thread cùng thực hiện read-modify-write.
4. Đọc trong lúc một thread xóa key.
5. Duyệt `entries` trong lúc có cập nhật.
6. Gọi thao tác sau khi adapter đã đóng.
7. Nhiều instance adapter kết nối cùng backend.
8. Timeout xảy ra sau khi backend có thể đã hoàn tất lệnh ghi.

Dùng latch/barrier để kiểm soát điểm bắt đầu đồng thời và kiểm tra invariant cuối cùng. Nếu contract nói một thao tác atomic, test cần xác nhận không mất cập nhật. Nếu contract không hứa atomicity, test nên ghi nhận giới hạn và bảo đảm ứng dụng không dựa vào kết quả mạnh hơn.

## 16. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Service phụ thuộc exception native | Adapter để lỗi client lan thẳng lên tầng nghiệp vụ | Dùng `PersistenceExceptionTranslator` và exception Spring phù hợp |
| Mọi lỗi đều thành lỗi kết nối | Translator ánh xạ quá rộng | Phân loại duplicate, timeout, unavailable, conflict và validation riêng |
| Retry tạo bản ghi hoặc cộng counter hai lần | Timeout không cho biết lệnh trước đã hoàn tất hay chưa | Dùng idempotency key hoặc atomic operation và retry có chọn lọc |
| Cursor/connection tăng dần | Không đóng `CloseableIterator` hoặc connection mượn từ pool | Dùng try-with-resources và finally |
| Client không đóng khi context dừng | Adapter không triển khai cleanup hoặc không được Spring quản lý | Triển khai `destroy()` và đăng ký adapter như bean |
| Đóng ứng dụng làm mất dữ liệu | Cleanup bị nhầm với `clear()` hoặc template lifecycle có tác động xóa | Kiểm tra `destroy()` của đúng phiên bản và test context shutdown |
| Đóng client dùng chung quá sớm | Adapter đóng resource không thuộc quyền sở hữu của nó | Xác định một lifecycle owner duy nhất |
| Mất cập nhật khi nhiều request ghi cùng key | Read-modify-write không nguyên tử | Dùng atomic primitive, version/transaction hoặc lock đúng phạm vi |
| Chỉ an toàn một JVM nhưng lỗi khi chạy nhiều replica | Dựa vào `synchronized` cục bộ | Dùng cơ chế phối hợp từ backend |
| Iterator trả kết quả bất thường khi có ghi đồng thời | Chưa công bố snapshot/live/weakly consistent semantics | Định nghĩa và kiểm thử hành vi iterator |

## 17. Checklist trước khi đưa custom adapter vào sử dụng

- [ ] Các thao tác `KeyValueAdapter` được ánh xạ đúng với semantics backend.
- [ ] Exception native được giữ cause và chuyển đổi đúng loại.
- [ ] Translator không biến lỗi lập trình thành lỗi truy cập dữ liệu.
- [ ] Retry chỉ áp dụng cho lỗi phù hợp và thao tác có semantics rõ ràng.
- [ ] `entries()` trả `CloseableIterator` và caller có thể đóng đúng cách.
- [ ] `destroy()` giải phóng đúng tài nguyên adapter sở hữu.
- [ ] `clear()`, `deleteAllOf()` và `destroy()` có mục đích tách biệt.
- [ ] Lifecycle của `KeyValueTemplate` và adapter đã được kiểm tra theo phiên bản.
- [ ] Client/pool dùng chung có một lifecycle owner.
- [ ] Thread safety, atomicity, consistency, iterator và multi-instance scope được công bố.
- [ ] Có test exception translation, cleanup, concurrency và shutdown.

## Kết luận

Custom adapter cần xử lý lỗi, tài nguyên và truy cập đồng thời như một phần của hợp đồng tích hợp. `KeyValueTemplate.setExceptionTranslator(...)` cho phép chuyển runtime exception qua `PersistenceExceptionTranslator`; `KeyValuePersistenceExceptionTranslator` là triển khai cơ bản của Spring Data KeyValue. Adapter nên giữ cause, phân loại lỗi chính xác và không retry mù các thao tác có thể đã hoàn tất.

`KeyValueAdapter` kế thừa `DisposableBean` và cung cấp `CloseableIterator` cho thao tác duyệt entry. Hãy đóng cursor, giải phóng đúng tài nguyên thuộc quyền sở hữu và phân biệt `destroy()` với các lệnh xóa dữ liệu như `clear()` hoặc `deleteAllOf()`. Cuối cùng, công bố rõ thread safety, atomicity, consistency, bulk semantics và phạm vi phối hợp nhiều instance. Spring Data KeyValue cung cấp abstraction truy cập; concurrency contract vẫn phải đến từ adapter và backend cụ thể.

## Tài liệu tham khảo

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValuePersistenceExceptionTranslator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [Spring Framework — Bean Lifecycle and Destruction Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
