# Tái hiện mất cập nhật và điều kiện tranh chấp bằng nhiều luồng

Map adapter của Spring Data KeyValue có thể dùng ConcurrentHashMap để bảo vệ các thao tác Map riêng lẻ trước truy cập đồng thời. Điều đó không làm cho một chuỗi nghiệp vụ gồm đọc, tính toán rồi ghi trở thành nguyên tử. Hai luồng vẫn có thể đọc cùng một giá trị cũ, cùng tính ra kết quả mới và lần lượt ghi đè lên nhau. Đây là tình huống mất cập nhật (lost update).

Một dạng tranh chấp khác xuất hiện khi ứng dụng kiểm tra ID chưa tồn tại rồi mới insert. Nếu hai luồng cùng kiểm tra trước khi một luồng ghi, cả hai có thể cùng thấy ID đang trống. Đây là lỗi check-then-act, còn gọi là time-of-check to time-of-use (TOCTOU).

Có thể tái hiện hai tình huống bằng nhiều luồng và công cụ đồng bộ của Java như CountDownLatch hoặc CyclicBarrier. Các test nên điều khiển thứ tự interleaving một cách tường minh thay vì dựa vào Thread.sleep(), vì sleep chỉ làm thay đổi xác suất xảy ra race và khiến test thiếu ổn định.

## 1. Phân biệt thread-safe với atomic nghiệp vụ

MapKeyValueAdapter với cấu hình mặc định sử dụng ConcurrentHashMap làm Map nền. Điều này giúp các thao tác như get, put, remove hoặc containsKey hoạt động an toàn theo hợp đồng của Map đồng thời. Nếu ứng dụng truyền một Map tùy chỉnh không hỗ trợ truy cập đồng thời, không thể mặc định có cùng bảo đảm này.

Nhưng một nghiệp vụ thường gồm nhiều thao tác:

~~~text
Đọc giá trị hiện tại
       |
       v
Tính giá trị mới
       |
       v
Ghi giá trị mới
~~~

Nếu hai luồng chạy xen kẽ, cả hai có thể đọc cùng một giá trị trước khi một trong hai ghi. Mỗi thao tác Map riêng lẻ vẫn thread-safe, nhưng toàn bộ chuỗi không nguyên tử.

Ví dụ bộ đếm ban đầu bằng 0:

~~~text
Thread A đọc 0             Thread B đọc 0
      |                          |
      v                          v
Tính 0 + 1 = 1             Tính 0 + 1 = 1
      |                          |
      v                          v
Ghi 1                      Ghi 1
      \                          /
       \                        /
        v                      v
             Giá trị cuối = 1
~~~

Hai lần tăng đã được yêu cầu nhưng giá trị chỉ tăng một đơn vị. Một cập nhật đã bị mất.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Thread-safe operation | Một thao tác đơn lẻ có thể được gọi đồng thời mà không phá vỡ cấu trúc nội bộ |
| Atomic operation | Thao tác được quan sát như một bước không thể bị xen vào giữa |
| Atomic read-modify-write | Đọc, tính toán và ghi được thực hiện như một đơn vị nguyên tử |
| Isolation | Một thao tác hoặc test không bị trạng thái đồng thời khác làm sai kết quả quan sát |
| Lost update | Một lần ghi dựa trên dữ liệu cũ ghi đè kết quả của lần cập nhật khác |
| TOCTOU | Điều kiện được kiểm tra và hành động dựa trên điều kiện đó bị tách rời, tạo cửa sổ cho luồng khác xen vào |

## 2. Vì sao ConcurrentHashMap không tự ngăn lost update?

Giả sử store đang giữ:

~~~java
Map<String, Counter> counters = new ConcurrentHashMap<>();
~~~

Đoạn code sau có thể mất cập nhật:

~~~java
Counter current = counters.get("C-1");
int nextValue = current.getValue() + 1;
counters.put("C-1", new Counter("C-1", nextValue));
~~~

ConcurrentHashMap bảo vệ lời gọi get và put riêng lẻ. Hai lời gọi không được gộp thành một transaction. Luồng khác có thể chạy sau get nhưng trước put.

Trong Spring Data KeyValue, cùng vấn đề có thể xuất hiện ở luồng:

1. Gọi KeyValueOperations.findById để đọc entity.
2. Tính trạng thái mới trong service.
3. Gọi KeyValueOperations.update để ghi entity.

Repository hoặc template giúp chuẩn hóa API truy cập dữ liệu; chúng không mặc định biến một chuỗi read-modify-write thành thao tác nguyên tử trên Map adapter.

Một điểm riêng của Map adapter là nó thường giữ object reference trực tiếp. Hai lần đọc cùng một ID có thể trả về cùng instance đang được Map giữ. Nếu hai luồng sửa trực tiếp field trên cùng object, chương trình còn có thêm data race trên chính object đó. Test lost update nên chủ động chụp giá trị scalar trước khi đồng bộ và tạo object mới để ghi, qua đó làm rõ tình huống read-modify-write bị mất cập nhật.

## 3. Chuẩn bị entity Counter

Entity sau lưu một giá trị đếm theo ID:

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("counters")
public class Counter {

    @Id
    private String id;

    private int value;

    protected Counter() {
    }

    public Counter(String id, int value) {
        this.id = id;
        this.value = value;
    }

    public String getId() {
        return id;
    }

    public int getValue() {
        return value;
    }

    public void setValue(int value) {
        this.value = value;
    }
}
~~~

Repository:

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CounterRepository
        extends KeyValueRepository<Counter, String> {
}
~~~

Trong các ví dụ tiếp theo, có thể dùng CounterRepository hoặc KeyValueOperations. Để làm rõ hành vi của template, ví dụ integration test sử dụng KeyValueOperations trực tiếp.

## 4. Tái hiện lost update theo cách xác định

Một test concurrency tốt cần ép hai luồng đọc xong giá trị cũ trước khi cho phép bất kỳ luồng nào ghi. CountDownLatch phù hợp với việc này:

- `bothRead` đếm số luồng đã đọc snapshot.
- `allowWrites` giữ các luồng lại sau khi đọc.
- Test chính chờ cả hai luồng đến điểm đồng bộ, sau đó mới mở cổng ghi.

Nhờ vậy, test không phụ thuộc vào tốc độ máy hoặc Thread.sleep().

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import com.example.keyvalue.counter.Counter;

@SpringBootTest
class LostUpdateIntegrationTest {

    @Autowired
    private KeyValueOperations operations;

    @BeforeEach
    void setUp() {
        operations.delete(Counter.class);
        operations.insert(new Counter("C-1", 0));
    }

    @AfterEach
    void cleanUp() {
        operations.delete(Counter.class);
    }

    @Test
    void twoReadModifyWriteOperationsCanLoseOneIncrement()
            throws Exception {

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<Void> increment = () -> {
                Counter snapshot = operations.findById(
                        "C-1", Counter.class).orElseThrow();

                int observedValue = snapshot.getValue();
                bothRead.countDown();

                if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out waiting to write");
                }

                Counter replacement =
                        new Counter("C-1", observedValue + 1);
                operations.update("C-1", replacement);
                return null;
            };

            Future<Void> first = pool.submit(increment);
            Future<Void> second = pool.submit(increment);

            assertThat(bothRead.await(5, TimeUnit.SECONDS)).isTrue();
            allowWrites.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            Counter result = operations.findById(
                    "C-1", Counter.class).orElseThrow();

            assertThat(result.getValue()).isEqualTo(1);
        } finally {
            allowWrites.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Test này cố ý xác nhận kết quả sai của thao tác read-modify-write không được bảo vệ. Hai luồng cùng đọc giá trị 0, mỗi luồng tạo replacement có giá trị 1, rồi ghi. Kết quả cuối là 1 thay vì 2.

Test chỉ có ý nghĩa khi cả hai luồng dùng cùng một KeyValueOperations và cùng adapter/store. Nếu mỗi luồng nhận một application context hoặc store riêng, chúng không tranh chấp cùng dữ liệu.
Ví dụ giả định test context đã cấu hình KeyValueOperations với Map adapter và chỉ dùng một store chung cho hai task.

### Vì sao tạo replacement object mới?

Map adapter có thể trả về cùng object reference khi đọc. Nếu test chỉ gọi snapshot.setValue(snapshot.getValue() + 1) trên cùng instance, hai luồng có thể đua nhau đọc và ghi field của cùng object. Kết quả khi đó phụ thuộc thêm vào data race trên field.

Trong test trên, mỗi luồng đọc một giá trị int vào biến cục bộ trước khi chờ. Sau khi được mở cổng, mỗi luồng tạo một Counter mới và ghi lại cùng ID. Điều này cô lập đúng cửa sổ lost update ở mức read-modify-write.

### Không dùng sleep để ép race

Đoạn sau không bảo đảm hai luồng cùng đọc giá trị cũ:

~~~java
Thread.sleep(100);
~~~

Một máy nhanh hoặc chậm, tải hệ thống khác nhau hay lịch chạy thread khác nhau có thể làm test lúc PASS lúc FAIL. CountDownLatch và CyclicBarrier biểu diễn trực tiếp điều kiện đồng bộ mà test cần.

## 5. Tái hiện race condition kiểu check-then-put

Một thao tác tạo mới thường có ý định:

~~~text
Nếu ID chưa tồn tại:
    ghi entity
Ngược lại:
    báo duplicate
~~~

Nếu bước kiểm tra và bước ghi là hai thao tác độc lập, hai luồng có thể cùng nhìn thấy ID chưa tồn tại:

~~~text
Thread A: contains(id) -> false
Thread B: contains(id) -> false
Thread A: put(id, A)
Thread B: put(id, B)
~~~

Map cuối cùng chỉ có một entry tại ID đó, nhưng cả hai luồng đều có thể đã quyết định rằng ID còn trống. Giá trị ghi sau có thể thay thế giá trị ghi trước.

Test dưới đây tạo một cửa đồng bộ ngay sau bước kiểm tra. Nó mô phỏng chính xác cửa sổ TOCTOU của chuỗi contains rồi put:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import com.example.keyvalue.counter.Counter;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

class CheckThenPutRaceTest {

    @Test
    void twoWritersCanBothObserveAnUnusedId() throws Exception {
        MapKeyValueAdapter adapter =
                new MapKeyValueAdapter(KeySpaceStore.create());

        CountDownLatch bothChecked = new CountDownLatch(2);
        CountDownLatch allowPut = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<Boolean> attempt =
                    () -> {
                        boolean absent =
                                !adapter.contains("C-1", "counters");

                        bothChecked.countDown();
                        if (!allowPut.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Timed out waiting to put");
                        }

                        if (absent) {
                            adapter.put(
                                    "C-1",
                                    new Counter("C-1", 1),
                                    "counters");
                        }
                        return absent;
                    };

            Future<Boolean> first = pool.submit(attempt);
            Future<Boolean> second = pool.submit(attempt);

            assertThat(bothChecked.await(5, TimeUnit.SECONDS)).isTrue();
            allowPut.countDown();

            assertThat(first.get(5, TimeUnit.SECONDS)).isTrue();
            assertThat(second.get(5, TimeUnit.SECONDS)).isTrue();
            assertThat(adapter.get("C-1", "counters")).isNotNull();
            assertThat(adapter.count("counters")).isEqualTo(1);
        } finally {
            allowPut.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Hai future đều trả về true vì cả hai luồng đã kiểm tra trước khi bất kỳ luồng nào ghi. Sau đó hai lần put cùng khóa được thực hiện; Map chỉ giữ một entry và giá trị cuối phụ thuộc thứ tự ghi.

Test này cố ý mô phỏng phần primitive contains/put để điều khiển interleaving. Nó chứng minh rằng hai thao tác riêng lẻ không tạo thành một thao tác insert-if-absent nguyên tử. Khi cần kiểm tra trực tiếp đường đi qua KeyValueTemplate.insert, có thể dùng adapter test double chặn sau contains, hoặc viết test integration cạnh tranh nhiều lần và xác minh hợp đồng của adapter. Không nên kết luận một test stress không tái hiện được race đồng nghĩa chuỗi thao tác đã nguyên tử.

## 6. Vì sao unique ID không giải quyết mọi race?

Tạo ID ngẫu nhiên hoặc UUID giảm nguy cơ hai request hợp lệ chọn cùng một khóa. Tuy nhiên, nếu nghiệp vụ yêu cầu một mã do người dùng chọn phải duy nhất, ID ngẫu nhiên không thay thế kiểm tra uniqueness.

Ví dụ:

- Hai request cùng tạo mã sản phẩm SKU-100.
- Cả hai kiểm tra keyspace chưa có SKU-100.
- Cả hai cùng ghi.

Nếu backend chỉ cung cấp check rồi put, cả hai có thể cùng nghĩ mình tạo thành công. Dùng khóa duy nhất chỉ giải quyết va chạm do ID được sinh độc lập; nó không giải quyết tranh chấp trên cùng một ID nghiệp vụ.

Đối với query, unique ID cũng không cô lập các test hoặc request khỏi dữ liệu khác trong cùng keyspace. Một query findAll vẫn có thể nhìn thấy mọi entry.

## 7. Race condition khi sửa trực tiếp object reference

MapKeyValueAdapter thường lưu object reference. Nếu hai luồng đọc cùng một Counter và sửa trực tiếp:

~~~java
Counter counter = operations.findById("C-1", Counter.class)
        .orElseThrow();

counter.setValue(counter.getValue() + 1);
operations.update("C-1", counter);
~~~

Hai luồng có thể cùng truy cập field value trên cùng instance. Trường value kiểu int không phải volatile và phép cộng không phải atomic. Việc Map bên ngoài là ConcurrentHashMap không làm các field trong Counter trở thành thread-safe.

Các cách giảm rủi ro:

- Dùng immutable entity hoặc tạo replacement object thay vì mutate object đang được chia sẻ.
- Không giữ entity mutable trong nhiều thread nếu không có quy tắc đồng bộ.
- Đóng gói read-modify-write trong một primitive atomic của store.
- Dùng version check hoặc compare-and-set nếu adapter hỗ trợ.

Tạo replacement object giúp tránh data race trên object cũ, nhưng tự nó không ngăn lost update. Nếu hai thread cùng đọc snapshot 0 rồi cùng ghi replacement 1, vẫn mất một cập nhật.

## 8. Giải pháp trong một JVM: khóa toàn bộ read-modify-write

Nếu ứng dụng chỉ chạy một instance và tất cả luồng cập nhật đều đi qua cùng service instance, có thể dùng synchronized hoặc Lock để bảo vệ toàn bộ chuỗi đọc, tính toán và ghi.

~~~java
package com.example.keyvalue.counter;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CounterService {

    private final KeyValueOperations operations;
    private final Object counterLock = new Object();

    public CounterService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public int increment(String id) {
        synchronized (counterLock) {
            Counter current = operations.findById(
                    id, Counter.class).orElseThrow();

            Counter updated =
                    new Counter(id, current.getValue() + 1);

            operations.update(id, updated);
            return updated.getValue();
        }
    }
}
~~~

Khóa phải bao trùm cả thao tác đọc và ghi. Nếu chỉ khóa lời gọi update, hai luồng vẫn có thể cùng đọc giá trị cũ trước khi lấy khóa.

Ví dụ trên dùng một lock chung cho mọi counter. Nếu có nhiều ID độc lập và tải cao, có thể cần chiến lược khóa theo ID; khi đó phải quản lý vòng đời lock để không tạo một Map lock tăng vô hạn.

Giới hạn của synchronized:

- Chỉ đồng bộ các luồng dùng cùng monitor trong cùng JVM.
- Không bảo vệ trước một service instance khác hoặc một tiến trình khác.
- Không bảo vệ nếu có code khác ghi trực tiếp qua KeyValueOperations mà bỏ qua CounterService.
- Không cung cấp transaction bền vững hoặc rollback.

Vì vậy, đây là biện pháp phù hợp cho một ứng dụng đơn tiến trình với một đường ghi được kiểm soát, không phải cơ chế khóa phân tán.

## 9. Dùng primitive atomic của backend

Nếu backend có thao tác atomic như increment, compare-and-set hoặc put-if-absent, nên đóng gói thao tác đó ở adapter hoặc một port hạ tầng chuyên biệt.

Ví dụ contract theo khả năng:

~~~java
public interface AtomicCounterStore {

    int increment(String keyspace, String id);

    boolean insertIfAbsent(
            String keyspace,
            String id,
            Counter initialValue
    );
}
~~~

Service chỉ yêu cầu một thao tác nghiệp vụ atomic:

~~~java
public int increment(String id) {
    return atomicCounterStore.increment("counters", id);
}
~~~

Implementation phải dùng primitive mà backend thật sự bảo đảm nguyên tử. Ví dụ với một ConcurrentMap chuyên dụng:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

private final ConcurrentMap<String, AtomicInteger>
        counters = new ConcurrentHashMap<>();

public int increment(String id) {
    return counters
            .computeIfAbsent(
                    id,
                    ignored -> new AtomicInteger())
            .incrementAndGet();
}
~~~

Đây là ví dụ cho một store chuyên dụng, không phải API mà KeyValueOperations hoặc MapKeyValueAdapter tự cung cấp. Nếu dùng Redis, database hoặc backend khác, implementation cần gọi lệnh atomic/transaction phù hợp của hệ thống đó.

Đừng giả định có thể lấy Map nội bộ của MapKeyValueAdapter rồi gọi compute trên mọi keyspace. Hợp đồng KeyValueAdapter không cung cấp một phương thức atomic read-modify-write tổng quát.

## 10. Optimistic locking và version

Một chiến lược khác là optimistic locking: mỗi entity mang version; cập nhật chỉ thành công nếu version hiện tại ở store vẫn bằng version mà caller đã đọc.

Luồng mong muốn:

~~~text
Đọc entity có version 5
        |
        v
Tính giá trị mới, version dự kiến 5
        |
        v
UPDATE nếu version vẫn là 5
        |
    +---+---+
    |       |
    v       v
  Thành   Conflict:
  công    đã có luồng ghi trước
~~~

Để bảo vệ lost update, kiểm tra version và ghi giá trị mới phải là một thao tác có điều kiện nguyên tử ở backend. Chỉ thêm field @Version vào entity không tự đảm bảo adapter thực hiện compare-and-set.

Trước khi dựa vào optimistic locking, xác minh:

- Adapter có hỗ trợ versioning hay không.
- Version được khởi tạo và tăng ở thời điểm nào.
- Backend có thể kiểm tra version cũ và ghi version mới nguyên tử không.
- Xung đột được chuyển thành exception nào.
- Service có retry hay trả lỗi conflict cho caller.

Map adapter mặc định không nên được xem là một hệ thống optimistic locking chỉ vì entity có @Version. Cần có implementation hoặc cơ chế bổ sung thực sự bảo vệ thao tác cập nhật có điều kiện.

## 11. Không nhầm repository save với atomic update

Repository save chọn insert hoặc update dựa trên trạng thái mới của entity theo EntityInformation. Quyết định này giải quyết semantics persistence cơ bản, không giải quyết tranh chấp giữa nhiều thread.

Ví dụ hai luồng cùng đọc Product, thay đổi hai field khác nhau rồi gọi save. Nếu mỗi luồng ghi một snapshot toàn entity, lần ghi sau có thể ghi đè field mà luồng trước vừa cập nhật. Đây cũng là lost update, dù ID không đổi và cả hai lần save đều thành công.

Nếu ứng dụng chỉ cần thay đổi một field, cân nhắc một thao tác cập nhật field atomic ở backend thay vì đọc toàn entity rồi ghi lại toàn bộ snapshot. Nếu backend không hỗ trợ, dùng lock hoặc cơ chế version có điều kiện.

## 12. Kiểm thử giải pháp đồng bộ

Sau khi thêm cơ chế bảo vệ, cần có test chứng minh kết quả cuối cùng bằng tổng số thao tác đã hoàn thành.

Ví dụ với service synchronized, chạy hai luồng tăng cùng counter:

~~~java
@Autowired
private KeyValueOperations operations;

@Autowired
private CounterService counterService;

@Test
void synchronizedServiceKeepsBothIncrements() throws Exception {
    operations.delete(Counter.class);
    operations.insert(new Counter("C-1", 0));

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> first = pool.submit(
                () -> counterService.increment("C-1"));
        Future<Integer> second = pool.submit(
                () -> counterService.increment("C-1"));

        first.get(5, TimeUnit.SECONDS);
        second.get(5, TimeUnit.SECONDS);

        Counter result = operations.findById(
                "C-1", Counter.class).orElseThrow();

        assertThat(result.getValue()).isEqualTo(2);
    } finally {
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        operations.delete(Counter.class);
    }
}
~~~

Test này giả định cả hai task gọi cùng một instance CounterService. Nếu test tạo hai service instance riêng, mỗi instance có monitor khác nhau và synchronized không bảo vệ chúng khỏi nhau.

Với atomic backend primitive, test tương tự nên gọi nhiều increment đồng thời và xác nhận giá trị cuối bằng tổng số lần gọi thành công. Ngoài giá trị cuối, cần kiểm tra số thao tác thất bại, retry và exception conflict nếu API có các trạng thái đó.

## 13. Kiểm thử tranh chấp với nhiều luồng ổn định

Một test concurrency có thể thất bại do timeout hoặc deadlock nếu không quản lý executor và latch cẩn thận. Áp dụng các nguyên tắc:

1. Dùng CountDownLatch hoặc CyclicBarrier để điều khiển điểm đồng bộ.
2. Đặt timeout cho await và Future.get để test không treo vô hạn.
3. Mở latch trong finally để giải phóng thread kể cả khi assertion thất bại.
4. Gọi shutdownNow và chờ executor kết thúc.
5. Lấy kết quả Future để exception trong worker thread được ném lại test thread.
6. Dọn keyspace trước và sau test.
7. Không chạy song song nhiều test dùng chung keyspace nếu chúng không có isolation.

Nếu muốn kiểm tra nhiều thread hơn, tăng số worker và số vòng lặp, nhưng giữ nguyên cách đồng bộ rõ ràng. Test stress bổ sung bằng chứng về khả năng chịu tải; test có barrier vẫn hữu ích để tái hiện chính xác interleaving đã biết.

## 14. Các tình huống tranh chấp khác cần nhận diện

| Tình huống | Cửa sổ tranh chấp | Hệ quả có thể xảy ra |
|---|---|---|
| Check-then-put | Giữa contains và put | Hai caller cùng nghĩ ID chưa tồn tại |
| Read-modify-write | Giữa read và update | Mất cập nhật |
| Delete-then-insert | Giữa delete và insert | Luồng khác đọc trạng thái tạm thời hoặc chiếm ID |
| Read-then-delete | Giữa read và delete | Xóa object đã được cập nhật bởi luồng khác |
| Query-then-act | Giữa query điều kiện và hành động | Dữ liệu thay đổi sau khi kiểm tra điều kiện |
| Shared mutable entity | Trong lúc nhiều thread sửa cùng object | Data race và trạng thái không nhất quán |

Với mỗi luồng nghiệp vụ, hãy xác định invariant cần giữ và điểm nào phải được thực hiện nguyên tử. Không phải mọi thao tác đều cần lock; chỉ bảo vệ những chuỗi thao tác mà tính đúng đắn phụ thuộc vào việc không có cập nhật xen giữa.

## 15. Phạm vi bảo đảm theo loại adapter

| Cơ chế | Nhiều thread trong một JVM | Nhiều instance/JVM | Ghi chú |
|---|---|---|---|
| ConcurrentHashMap | Thao tác Map riêng lẻ an toàn luồng | Không chia sẻ store | Không tự atomic hóa read-modify-write |
| synchronized trong service | Có, nếu cùng instance/monitor | Không | Mọi đường ghi phải dùng cùng lock |
| AtomicInteger/ConcurrentMap primitive | Có, trong store đó | Không nếu store không chia sẻ | Atomic theo phạm vi primitive và khóa tương ứng |
| Distributed lock | Có thể | Có thể | Cần lease, timeout, fencing và xử lý lỗi đúng |
| Backend transaction/CAS | Theo bảo đảm backend | Theo bảo đảm backend | Phù hợp khi cần cập nhật có điều kiện giữa nhiều instance |

Map adapter là store trong bộ nhớ của một tiến trình. Nếu ứng dụng chạy nhiều replica, mỗi replica thường có Map riêng. Một lock Java trên replica A không ngăn replica B cập nhật dữ liệu của nó; thậm chí hai replica có thể không chia sẻ cùng dataset.

Khi cần trạng thái chung giữa nhiều instance, dùng backend chia sẻ có semantics atomic phù hợp. Không cố mở rộng synchronized hoặc static lock thành một cơ chế phân tán.

## 16. Các lỗi thường gặp khi viết concurrency test

### Dùng Thread.sleep để mong race xuất hiện

Sleep không bảo đảm interleaving. Dùng barrier hoặc latch để ép hai luồng tới cùng điểm.

### Chỉ assert rằng không có exception

Hai lần ghi có thể đều thành công nhưng kết quả vẫn mất cập nhật. Hãy assert giá trị cuối và số thao tác đã hoàn thành.

### Dùng hai adapter khác nhau trong test lost update

Hai adapter có store riêng không tranh chấp cùng dữ liệu. Đảm bảo mọi thread dùng chung adapter/store.

### Sửa trực tiếp cùng object reference

Map adapter có thể trả cùng instance cho nhiều caller. Nếu muốn kiểm tra lost update ở mức read-modify-write, chụp giá trị trước khi đồng bộ và ghi replacement object.

### Quên lấy kết quả Future

Exception trong worker thread có thể không được quan sát nếu test không gọi get hoặc join. Luôn thu kết quả và để lỗi được truyền về test thread.

### Không giải phóng latch khi test lỗi

Một worker có thể bị chờ vô hạn. Đặt timeout và mở latch trong finally.

### Nghĩ ConcurrentHashMap bảo đảm insert duy nhất qua contains rồi put

Hai thao tác riêng không nguyên tử. Cần putIfAbsent, compute hoặc primitive tương đương, hoặc một cơ chế đồng bộ bao trùm cả chuỗi.

### Cho rằng @Version tự giải quyết race

Version chỉ bảo vệ nếu adapter thực thi kiểm tra và cập nhật có điều kiện nguyên tử. Xác minh implementation trước khi dựa vào nó.

## 17. Checklist tái hiện và xử lý race condition

- [ ] Đã xác định invariant nghiệp vụ cần bảo vệ.
- [ ] Đã xác định chuỗi thao tác nào phải atomic.
- [ ] Test dùng chung một adapter/store khi tái hiện tranh chấp.
- [ ] Test điều khiển interleaving bằng latch hoặc barrier.
- [ ] Test không dùng sleep làm cơ chế đồng bộ.
- [ ] Test có timeout cho latch và Future.
- [ ] Executor được shutdown trong finally.
- [ ] Exception từ worker thread được truyền về test thread.
- [ ] Lost update test chụp snapshot trước khi mở cổng ghi.
- [ ] Check-then-put test xác nhận cả hai luồng cùng thấy ID chưa tồn tại.
- [ ] Đã phân biệt Map operation thread-safe với atomic nghiệp vụ.
- [ ] Cơ chế synchronized chỉ được dùng trong phạm vi một JVM và một lock chung.
- [ ] Adapter được xác minh có hỗ trợ CAS, version hoặc primitive atomic trước khi dựa vào chúng.
- [ ] Đã đánh giá trường hợp nhiều instance cùng truy cập backend.

## 18. Bài tập tự kiểm tra

1. Vì sao ConcurrentHashMap không ngăn được lost update khi code thực hiện get, tính toán rồi put?
2. Điều gì xảy ra nếu hai thread cùng đọc Counter có value bằng 0 rồi ghi replacement value bằng 1?
3. CountDownLatch giúp tái hiện lost update một cách xác định như thế nào?
4. Vì sao Thread.sleep không phải công cụ đồng bộ phù hợp trong concurrency test?
5. Check-then-put có thể tạo race condition ra sao khi hai request dùng cùng ID?
6. Vì sao ID duy nhất không thay thế atomic insert-if-absent?
7. Synchronized trong một service instance bảo vệ được những luồng nào và không bảo vệ được những luồng nào?
8. Khi nào cần primitive atomic của backend hoặc compare-and-set?
9. Vì sao chỉ thêm @Version chưa đủ để khẳng định Map adapter ngăn được lost update?
10. Vì sao một lock trong JVM không bảo vệ dữ liệu dùng chung giữa nhiều replica?

**Gợi ý:** Chạy test lost update với hai worker, sau đó sửa service để khóa toàn bộ read-modify-write và chạy lại. So sánh giá trị cuối. Tiếp tục thay lock bằng một primitive atomic của store để thấy khác biệt về phạm vi bảo đảm.

## Tài liệu tham khảo

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Java ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java CountDownLatch API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java Concurrency Utilities](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html)
