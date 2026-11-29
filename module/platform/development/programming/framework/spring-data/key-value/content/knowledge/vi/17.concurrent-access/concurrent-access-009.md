# Phạm vi bảo đảm trong một JVM và giới hạn khi chạy nhiều tiến trình

Spring Data KeyValue có thể được nhiều thread sử dụng trong cùng một ứng dụng, nhưng mức an toàn đồng thời phụ thuộc vào cấu trúc dữ liệu mà `KeyValueAdapter` sử dụng. `MapKeyValueAdapter()` mặc định dùng `ConcurrentHashMap`; vì vậy các thao tác Map cơ bản được thiết kế để nhiều thread truy cập đồng thời trong cùng JVM. Bảo đảm này không biến một chuỗi thao tác nghiệp vụ thành transaction và không chia sẻ dữ liệu giữa nhiều tiến trình.

Khi ứng dụng chạy nhiều instance, mỗi JVM có heap và Map store riêng. Instance A ghi một entity vào Map của nó thì instance B không tự nhìn thấy entity đó. Muốn nhiều tiến trình cùng làm việc trên một tập dữ liệu, cần một backend dùng chung như Redis hoặc database khác, rồi dựa vào semantics đồng thời mà backend đó thực sự cung cấp.

## 1. Ba phạm vi cần phân biệt

Khi đánh giá concurrency cho Spring Data KeyValue, hãy tách ba câu hỏi:

| Phạm vi | Ví dụ | Bảo đảm cần xem xét |
| --- | --- | --- |
| Nhiều thread trong một JVM | Hai request cùng gọi repository trong một instance Spring Boot | Map/store có thread-safe không; thao tác đơn lẻ có atomic không; chuỗi thao tác có thể bị xen kẽ không? |
| Nhiều adapter dùng chung một store trong một JVM | Hai `MapKeyValueAdapter` cùng nhận một `KeySpaceStore` object | Store và từng Map theo keyspace có an toàn khi cùng được truy cập không? |
| Nhiều tiến trình/JVM | Hai hoặc nhiều container/replica chạy cùng ứng dụng | Dữ liệu có nằm trong backend dùng chung không; backend hỗ trợ atomic operation, transaction, lock và consistency nào? |

Không nên suy luận từ việc một collection thread-safe rằng toàn bộ repository, query hoặc quy trình nghiệp vụ cũng thread-safe theo cùng nghĩa. Cần xác định chính xác thao tác nào được bảo vệ và phạm vi của nó.

## 2. Map adapter mặc định dùng `ConcurrentHashMap`

`MapKeyValueAdapter` là implementation của `KeyValueAdapter` dựa trên Map. Constructor mặc định tạo adapter dùng `ConcurrentHashMap` làm kiểu Map lưu trữ. Tài liệu Spring Data KeyValue cũng lưu ý cấu trúc dữ liệu do adapter sử dụng ảnh hưởng trực tiếp tới hiệu năng và hành vi đa luồng.

Ví dụ cấu hình Map repositories với kiểu Map mặc định:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(mapType = ConcurrentHashMap.class)
public class MapRepositoryConfiguration {
}
```

`ConcurrentHashMap` cũng là giá trị mặc định của thuộc tính `mapType` trong cấu hình Map repositories. Có thể ghi tường minh như trên để thể hiện rằng ứng dụng cần Map hỗ trợ truy cập đồng thời.

Với Spring Data KeyValue 4.x, `KeySpaceStore` là abstraction quản lý Map theo từng keyspace. Factory `KeySpaceStore.create()` tạo store mới và dùng `ConcurrentHashMap` cho Map của từng keyspace:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;

@Configuration
public class KeySpaceStoreConfiguration {

    @Bean
    KeySpaceStore keySpaceStore() {
        return KeySpaceStore.create();
    }
}
```

Khi tự cung cấp `KeySpaceStore`, có thể truyền nó vào `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class MapAdapterConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter(KeySpaceStore keySpaceStore) {
        return new MapKeyValueAdapter(keySpaceStore);
    }
}
```

Khi tự cấu hình adapter và template cho repository, hãy trỏ `@EnableMapRepositories` tới bean `KeyValueOperations` tương ứng bằng `keyValueTemplateRef`. Không tạo một store khác cho repository nếu mục tiêu là để các thao tác cùng sử dụng một vùng dữ liệu.

## 3. `KeySpaceStore` cũng phải thread-safe

`KeySpaceStore` là strategy để lấy Map tương ứng với một keyspace. Nó đại diện cho cấu trúc Map của các Map: một vùng tên trỏ tới một Map chứa key và value của vùng đó.

Javadoc của `KeySpaceStore` nêu rõ: implementation cần thread-safe khi được sử dụng bởi nhiều thread; yêu cầu này áp dụng cho cả store và các Map được dùng làm keyspace. Vì thế, chỉ bảo đảm Map bên trong an toàn là chưa đủ nếu cấu trúc bên ngoài dùng để quản lý keyspace không an toàn.

Khi tự tạo store, hãy kiểm tra cả hai lớp:

- **Store quản lý keyspace:** thao tác lấy/tạo Map cho một keyspace phải an toàn khi nhiều thread gọi đồng thời.
- **Map của từng keyspace:** các thao tác đọc, ghi, xóa và duyệt entry phải phù hợp với mức truy cập đồng thời của ứng dụng.

Nếu dùng `KeySpaceStore.create()`, các Map keyspace mặc định dùng `ConcurrentHashMap`. Nếu dùng factory `KeySpaceStore.of(mapType)` hoặc truyền Map có sẵn vào `KeySpaceStore.of(store)`, chính ứng dụng phải hiểu và chịu trách nhiệm về đặc tính thread-safety của cấu trúc được truyền vào.

Hai `MapKeyValueAdapter` trong cùng JVM có thể cùng nhìn thấy dữ liệu nếu chúng được khởi tạo bằng chính cùng một object `KeySpaceStore`. Đây là chia sẻ một object store trong bộ nhớ của tiến trình; tạo hai `KeySpaceStore` riêng sẽ tạo hai vùng dữ liệu riêng. Cần quản lý lifecycle của store dùng chung như một tài nguyên có một chủ sở hữu rõ ràng.

## 4. Những thao tác đơn lẻ được `ConcurrentHashMap` hỗ trợ

`ConcurrentHashMap` cho phép nhiều thread thực hiện thao tác trên cùng Map mà không cần khóa toàn bộ Map cho mỗi lần truy cập. Những thao tác như `get`, `put`, `remove` và các thao tác cập nhật theo key có semantics đồng thời được tài liệu Java quy định.

Ví dụ:

```java
Map<String, Customer> customers = new ConcurrentHashMap<>();

customers.put("customer-101", customer);
Customer current = customers.get("customer-101");
customers.remove("customer-101");
```

Một cập nhật đã hoàn tất cho một key có quan hệ *happens-before* với lần đọc sau đó trả về giá trị được cập nhật của key đó. Điều này hỗ trợ visibility giữa các thread trong cùng JVM.

Trong Map adapter, `put(id, entity, keyspace)` cuối cùng cập nhật Map của keyspace. Khi Map là `ConcurrentHashMap`, thao tác cập nhật key được thực hiện trên collection có hỗ trợ concurrency. Nếu hai thread ghi cùng một key, thao tác ghi sau có thể thay giá trị trước theo thứ tự thực tế được thực thi. Map không tự phát hiện đó là xung đột nghiệp vụ cần báo lỗi.

## 5. Atomic theo key không đồng nghĩa atomic theo nghiệp vụ

Một thao tác Map đơn lẻ có thể atomic, nhưng một chuỗi gồm đọc, tính toán và ghi lại có thể bị thread khác xen vào.

Ví dụ bộ đếm lưu trong Map:

```java
Map<String, Long> counters = new ConcurrentHashMap<>();

Long current = (Long) counters.get("requests");
long next = (current == null ? 0L : current) + 1;
counters.put("requests", next);
```

Nếu hai thread cùng chạy đoạn mã này khi giá trị hiện tại là `10`, cả hai có thể đọc `10`, cùng tính `11` rồi cùng ghi `11`. Kết quả cuối là `11` thay vì `12`. Mỗi lần `get()` và `put()` đều an toàn ở cấp Map, nhưng toàn bộ chuỗi `get -> increment -> put` không atomic.

Nếu Map thực tế là `ConcurrentHashMap`, có thể dùng thao tác atomic theo key như `compute`:

```java
counters.compute("requests", (key, value) ->
        value == null ? 1L : ((Long) value) + 1L);
```

Mapping function của `compute` được thực thi nguyên tử đối với key đó theo hợp đồng `ConcurrentHashMap`. Hãy giữ function ngắn và tránh gọi lại các thao tác sửa cùng Map từ bên trong function.

Ví dụ này thao tác trực tiếp trên Map. `KeyValueTemplate` và `CrudRepository` không tự cung cấp một API `compute` tổng quát chỉ vì adapter bên dưới dùng `ConcurrentHashMap`. Nếu nghiệp vụ cần read-modify-write atomic, phải dùng API atomic mà adapter/backend cung cấp, viết adapter mở rộng hoặc điều phối thao tác bằng cơ chế đồng bộ có phạm vi phù hợp.

## 6. Cập nhật cùng ID và chính sách last-writer-wins

Giả sử hai request cùng đọc một entity có ID `customer-101`. Request A đổi `status` thành `ACTIVE`, request B đổi `displayName`. Nếu cả hai lưu các object được tạo từ cùng trạng thái cũ, thao tác ghi sau có thể thay thế toàn bộ value trước đó. Thay đổi của request ghi trước có thể bị mất nếu object ghi sau chưa chứa thay đổi đó.

```text
Giá trị ban đầu: { status: PENDING, displayName: An }

Request A đọc bản cũ ─────── cập nhật status=ACTIVE ── save A
Request B đọc bản cũ ─────── cập nhật displayName=An N. ─ save B

Kết quả có thể là:
{ status: PENDING, displayName: An N. }
```

Đây là lost update. `ConcurrentHashMap.put()` vẫn thực hiện cập nhật key an toàn, nhưng không biết request B dựa trên phiên bản cũ. Spring Data Commons có thể dùng property `@Version` trong chiến lược nhận diện entity mới; việc đó khác với kiểm tra version nguyên tử khi cập nhật. Không suy ra optimistic locking/CAS chỉ từ việc entity có `@Version` hoặc Map là concurrent. Hãy kiểm tra `KeyValueTemplate` và adapter cụ thể có so sánh expected version một cách nguyên tử trước khi ghi hay không.

Nếu cần phát hiện lost update, backend phải cung cấp version/CAS hoặc một cơ chế lock phù hợp. Với Map adapter, có thể dùng khóa ứng dụng theo ID trong phạm vi một JVM nếu mọi đường ghi đều tuân thủ cùng cơ chế; điều này không bảo vệ được nhiều instance. Một phương án khác là thiết kế thao tác cập nhật nguyên tử tại adapter thay vì đọc entity rồi ghi lại toàn bộ object.

## 7. Duyệt Map và truy vấn không phải snapshot

Iterator của `ConcurrentHashMap` có tính *weakly consistent*. Nó không ném `ConcurrentModificationException` chỉ vì Map bị cập nhật đồng thời, nhưng kết quả duyệt có thể phản ánh một số thay đổi xảy ra trong lúc iterator hoạt động. Iterator không đại diện cho snapshot bất biến của toàn bộ Map tại một thời điểm duy nhất.

Điều này ảnh hưởng tới các thao tác cần xem nhiều entry:

- Query engine lọc các entity trong lúc thread khác thêm hoặc xóa entry có thể quan sát một trạng thái thay đổi trong quá trình duyệt.
- `count()` hoặc `size()` khi có cập nhật đồng thời có thể phản ánh trạng thái tạm thời, không nên dùng làm bằng chứng của một tổng số chính xác tại mốc nghiệp vụ.
- `clear()` và thao tác aggregate không nhất thiết làm mọi reader đồng thời quan sát một trạng thái all-or-nothing.
- Sorting trên tập kết quả không biến việc thu thập dữ liệu thành snapshot transaction.

Vì vậy, một lần gọi `find(query, type)` không tự động có nghĩa là toàn bộ entity được đánh giá trên snapshot nhất quán nếu adapter/query engine không cam kết điều đó. Muốn một báo cáo hoặc phân trang phản ánh cùng một trạng thái, cần cơ chế snapshot/transaction hoặc materialize dữ liệu phù hợp.

## 8. Không nhầm thread-safety với transaction

Thread-safety của collection trả lời câu hỏi nhiều thread có thể gọi các thao tác collection an toàn hay không. Transaction trả lời câu hỏi một nhóm thao tác có được thực hiện như một đơn vị với các bảo đảm commit/rollback/isolation hay không.

| Khả năng | Map adapter mặc định |
| --- | --- |
| Nhiều thread đọc/ghi Map | Có hỗ trợ ở cấp `ConcurrentHashMap` cho các thao tác được tài liệu Java quy định. |
| Atomic cập nhật một key bằng `compute` trực tiếp trên Map | Có, khi Map thực tế là `ConcurrentHashMap`. |
| Atomic nhiều key hoặc nhiều keyspace như một đơn vị | Không được bảo đảm bởi `ConcurrentHashMap`. |
| Rollback một chuỗi repository/template operation | Không tự có chỉ vì dùng Map adapter. |
| Snapshot isolation cho nhiều query | Không được bảo đảm bởi Map adapter mặc định. |
| Distributed lock giữa nhiều JVM | Không. |
| Persistence sau khi tiến trình dừng | Không. |

Annotation `@Transactional` cũng không tự biến Map store thành transaction-aware resource. Chỉ khi có transaction manager và adapter/backend tham gia transaction theo một contract cụ thể thì mới có thể dựa vào transaction semantics đó. Không suy ra rollback hoặc isolation từ việc service có annotation.

## 9. Khi chạy nhiều tiến trình, mỗi Map là một bản riêng

Một ứng dụng có hai instance thường có hai JVM riêng:

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> A[Instance A / JVM A]
    LB --> B[Instance B / JVM B]
    A --> MA[MapKeyValueAdapter A]
    B --> MB[MapKeyValueAdapter B]
    MA --> SA[Map store A]
    MB --> SB[Map store B]
    SA -. Không chia sẻ heap .- SB
```

Nếu request đầu tiên được gửi tới A và lưu `session-42`, request tiếp theo được gửi tới B sẽ không tìm thấy entity đó trong Map của B. Sticky session có thể khiến một client thường xuyên quay lại A, nhưng không tạo bản sao dữ liệu ở B và không bảo vệ dữ liệu khi A bị restart hoặc thay thế.

Các hệ quả thực tế:

- Mỗi instance có thể trả về count khác nhau.
- Cùng một ID có thể trỏ tới hai value khác nhau trên hai instance.
- Cập nhật trên A không tự xuất hiện trên B.
- Scale out có thể làm dữ liệu tạm phân tán theo instance xử lý request.
- Restart hoặc reschedule một instance làm mất Map store của instance đó.

Do đó, Map adapter phù hợp cho dữ liệu tạm gắn với một tiến trình, demo hoặc kiểm thử. Nó không phải backend dùng chung cho một cụm ứng dụng.

## 10. Dùng backend dùng chung cho nhiều instance

Nếu nhiều tiến trình phải đọc và ghi cùng một tập dữ liệu, chuyển sang backend được chia sẻ qua mạng. Ví dụ, Spring Data Redis cung cấp adapter/repository tích hợp với Redis; các instance kết nối tới cùng Redis deployment theo cấu hình.

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> A[Instance A]
    LB --> B[Instance B]
    A --> RA[Redis adapter]
    B --> RB[Redis adapter]
    RA --> REDIS[(Redis dùng chung)]
    RB --> REDIS
```

Backend dùng chung giải quyết vấn đề mỗi JVM có một Map riêng, nhưng không có nghĩa mọi race condition tự biến mất. Cần chọn đúng primitive của backend:

- Dùng lệnh atomic cho thao tác tăng/giảm hoặc cập nhật theo key nếu backend hỗ trợ.
- Dùng transaction/script/CAS khi cần nhiều bước hoặc nhiều key có quan hệ.
- Dùng distributed lock chỉ khi cần và hiểu lease, timeout, fencing token cùng failure mode.
- Cấu hình persistence, replication và backup theo yêu cầu độ bền.
- Kiểm tra consistency semantics và khả năng failover của deployment.

Một adapter chỉ là lớp nối API KeyValue với backend. Khả năng atomic, transaction, lock và consistency phải được cung cấp bởi adapter/backend cụ thể; abstraction `KeyValueTemplate` không tự thêm các bảo đảm mà kho lưu trữ không có.

## 11. Tự cung cấp Map type hoặc store tùy chỉnh

`MapKeyValueAdapter` cho phép chọn kiểu Map khác thông qua constructor. `KeySpaceStore` cũng cho phép tạo store bằng Map type hoặc truyền một store có sẵn. Cấu hình này hữu ích khi muốn kiểm soát thứ tự, hiệu năng hoặc tích hợp cấu trúc Map khác, nhưng phải cân nhắc concurrency.

Ví dụ tạo store với `LinkedHashMap`:

```java
import java.util.LinkedHashMap;

KeySpaceStore store = KeySpaceStore.of(LinkedHashMap.class);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

`LinkedHashMap` giữ thứ tự duyệt nhưng không thread-safe. Nếu nhiều thread truy cập store đồng thời, không dùng cấu hình này nếu chưa có cơ chế đồng bộ phù hợp. Việc thay `ConcurrentHashMap` bằng một Map có thứ tự không tự động giữ nguyên bảo đảm đa luồng.

Nếu truyền store được tạo từ Map có sẵn:

```java
Map<String, Map<Object, Object>> backingStore =
        new ConcurrentHashMap<>();
backingStore.put("customers", new ConcurrentHashMap<>());

KeySpaceStore store = KeySpaceStore.of(backingStore);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

Hãy bảo đảm cả Map ngoài và Map được đặt trong từng keyspace đều phù hợp với concurrency. Nếu các Map con được tạo bằng `HashMap`, việc dùng `ConcurrentHashMap` cho Map ngoài không làm các Map con trở nên thread-safe.

## 12. Đồng bộ trong một JVM có giới hạn gì?

Có thể dùng `synchronized`, `ReentrantLock` hoặc một lock registry theo ID để điều phối thao tác trong một tiến trình. Ví dụ:

```java
private final ReentrantLock lock = new ReentrantLock();

public Customer updateCustomer(Customer customer) {
    lock.lock();
    try {
        return customerRepository.save(customer);
    } finally {
        lock.unlock();
    }
}
```

Ví dụ này chỉ tuần tự hóa các lời gọi đi qua cùng instance service và cùng lock object. Nếu một service khác ghi trực tiếp repository, hoặc instance B có lock riêng, thao tác đó không bị khóa bởi instance A.

Đối với lock theo key, cần quản lý vòng đời lock registry để tránh giữ vô hạn các ID đã không còn được dùng. Cũng cần tránh deadlock nếu một nghiệp vụ khóa nhiều ID; thống nhất thứ tự lấy lock và luôn nhả lock trong `finally`.

Trong hệ thống nhiều JVM, lock cục bộ không phải distributed lock. Muốn phối hợp giữa instance, cần primitive đồng bộ ở backend dùng chung hoặc một dịch vụ lock được thiết kế cho môi trường phân tán.

## 13. Kiểm thử concurrency trong một JVM

Test concurrency nên dùng nhiều thread thật và đồng bộ điểm bắt đầu để tăng khả năng tái hiện race. Ví dụ dưới đây kiểm tra thao tác `compute` trên `ConcurrentHashMap`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ConcurrentMapTest {

    @Test
    void atomicComputeDoesNotLoseIncrements() throws Exception {
        Map<String, Long> counters = new ConcurrentHashMap<>();
        int workers = 8;
        int incrementsPerWorker = 1_000;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(workers);

        try {
            for (int worker = 0; worker < workers; worker++) {
                executor.submit(() -> {
                    ready.countDown();
                    start.await();

                    for (int i = 0; i < incrementsPerWorker; i++) {
                        counters.compute("requests", (key, value) ->
                                value == null ? 1L : value + 1L);
                    }
                    return null;
                });
            }

            assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
            start.countDown();
            executor.shutdown();
            assertThat(executor.awaitTermination(10, TimeUnit.SECONDS)).isTrue();
        } finally {
            executor.shutdownNow();
        }

        assertThat(counters.get("requests"))
                .isEqualTo((long) workers * incrementsPerWorker);
    }
}
```

Test này kiểm tra semantics `ConcurrentHashMap.compute` trực tiếp. Nó không chứng minh `KeyValueTemplate` hay một adapter tùy chỉnh có thao tác read-modify-write atomic. Với repository, cần viết test theo đúng API adapter thực sự cung cấp và kiểm tra các trường hợp hai thread ghi cùng ID, ghi các ID khác nhau, hoặc cùng sửa một thuộc tính nghiệp vụ.

## 14. Kiểm thử giới hạn nhiều tiến trình

Một integration test chạy trong một JVM không thể chứng minh Map store được chia sẻ giữa nhiều JVM. Để xác nhận kiến trúc triển khai:

1. Khởi chạy hai process/instance ứng dụng độc lập với Map adapter mặc định.
2. Gửi request ghi một entity tới instance A.
3. Gửi request đọc cùng ID tới instance B.
4. Xác nhận B không tự nhìn thấy entry trong Map của A.
5. Chuyển cả hai instance sang backend dùng chung.
6. Lặp lại bài test và xác nhận cả hai cùng truy cập dữ liệu theo semantics backend.

Đối với backend dùng chung, bổ sung test nhiều writer cập nhật cùng key, nhiều writer tạo ID khác nhau, failover hoặc mất kết nối, và thao tác retry sau timeout. Test cần xác nhận contract atomic/transaction thực tế của backend, không chỉ xác nhận hai process kết nối được tới cùng endpoint.

## 15. Chọn cấu trúc theo yêu cầu triển khai

| Yêu cầu | Lựa chọn phù hợp |
| --- | --- |
| Một tiến trình, dữ liệu tạm, nhiều thread | Map adapter mặc định với `ConcurrentHashMap`. |
| Một JVM, cần thao tác atomic theo key | Dùng Map operation atomic nếu truy cập được và phù hợp; nếu qua repository/template, mở rộng adapter/API khi cần. |
| Nhiều thread cùng cập nhật entity phức tạp | Dùng version/CAS/lock trong phạm vi được hỗ trợ; tránh read-modify-write không bảo vệ. |
| Nhiều JVM cần cùng dữ liệu | Backend dùng chung như Redis hoặc database phù hợp. |
| Cần transaction nhiều key hoặc rollback | Chọn backend và adapter có transaction semantics đáp ứng yêu cầu. |
| Cần dữ liệu tồn tại qua restart | Backend có persistence và quy trình backup/restore. |
| Cần thứ tự duyệt cụ thể | Chọn Map/query engine có sort phù hợp, đồng thời đánh giá thread-safety của Map type. |

## 16. Checklist đánh giá concurrency

- Xác định ứng dụng chạy một JVM hay nhiều instance.
- Kiểm tra `MapKeyValueAdapter` đang dùng `ConcurrentHashMap` hay Map type tùy chỉnh.
- Nếu dùng `KeySpaceStore`, bảo đảm store và Map của từng keyspace đều thread-safe.
- Phân biệt atomic thao tác một key với atomic chuỗi đọc-sửa-ghi.
- Xác định chính sách khi nhiều thread ghi cùng ID: last-writer-wins, reject, version check hay merge.
- Không coi iterator, query hoặc count đồng thời là snapshot chính xác.
- Không suy ra transaction/rollback từ `ConcurrentHashMap` hoặc `@Transactional` đơn thuần.
- Không dùng lock cục bộ để bảo vệ dữ liệu giữa nhiều JVM.
- Chọn backend dùng chung khi nhiều instance cần nhìn cùng dữ liệu.
- Kiểm tra atomic operation, transaction, persistence và consistency theo contract của backend.
- Viết test đồng thời trong JVM và test riêng cho nhiều process khi triển khai phân tán.

`ConcurrentHashMap` giúp Map adapter phục vụ nhiều thread trong cùng JVM ở mức collection và thao tác theo key. Ứng dụng vẫn phải thiết kế riêng cho các chuỗi thao tác nghiệp vụ, cập nhật đồng thời và truy vấn trên dữ liệu đang thay đổi. Khi chạy nhiều tiến trình, Map trong bộ nhớ không tạo ra dữ liệu dùng chung; cần chuyển sang backend chia sẻ và dựa trên các bảo đảm concurrency thực tế của backend đó.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API và ảnh hưởng của cấu trúc adapter tới multi-threading](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — `KeySpaceStore` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/KeySpaceStore.html)
- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — `@Version` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/annotation/Version.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` implementation](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
- [Java API — `ConcurrentHashMap` concurrency and memory consistency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
