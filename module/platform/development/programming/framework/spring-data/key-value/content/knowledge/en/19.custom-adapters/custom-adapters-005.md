# Duyệt entries bằng `CloseableIterator` và đóng tài nguyên

Một custom KeyValue adapter có thể đọc dữ liệu từ Map trong bộ nhớ, database cursor, remote key-value server hoặc một nguồn lưu trữ khác. Khi cần duyệt tuần tự các cặp khóa–giá trị, hợp đồng `KeyValueAdapter.entries(String keyspace)` trả về `CloseableIterator<Map.Entry<Object, Object>>`. Iterator này vừa cung cấp các thao tác `hasNext()` và `next()`, vừa có `close()` để giải phóng tài nguyên mà backend giữ trong lúc duyệt.

Điểm quan trọng là vòng đời của iterator khác vòng đời của adapter. Một lần duyệt có thể mở cursor, result set hoặc connection riêng; caller phải đóng iterator ngay cả khi chỉ đọc một phần hoặc gặp exception. `try-with-resources` là cách rõ ràng nhất để bảo đảm điều đó.

## 1. Vì sao cần `CloseableIterator`?

`Iterator<T>` thông thường chỉ mô tả cách đi qua một chuỗi phần tử. Nó không có hợp đồng đóng tài nguyên. Điều này đủ cho collection đã có sẵn trong bộ nhớ, nhưng chưa đủ cho kết quả được lấy dần từ một nguồn có tài nguyên đi kèm.

Ví dụ, một adapter kết nối tới backend có thể thực hiện:

1. Mở cursor hoặc result set cho keyspace.
2. Đọc từng entry theo nhu cầu của caller.
3. Giữ socket, cursor, session hoặc buffer trong suốt quá trình duyệt.
4. Giải phóng các tài nguyên đó khi caller kết thúc.

`CloseableIterator<T>` trong `org.springframework.data.util` mở rộng `Iterator<T>` và `Closeable`, vì vậy nó cung cấp cả khả năng duyệt lẫn phương thức `close()`.

| Kiểu | Khả năng | Trách nhiệm vòng đời |
|---|---|---|
| `Iterator<T>` | Duyệt phần tử bằng `hasNext()` và `next()` | Không có API đóng tài nguyên |
| `CloseableIterator<T>` | Duyệt phần tử và gọi `close()` | Caller đóng khi kết thúc sử dụng |
| `Stream<T>` tạo từ `CloseableIterator` | Xử lý tuần tự bằng Stream API | Đóng Stream để chuyển tiếp lệnh đóng tới iterator |

## 2. `KeyValueAdapter.entries(keyspace)` trả về gì?

`KeyValueAdapter` là abstraction che giấu cách truy cập backend key-value. Phương thức `entries` cho phép lấy cả key và value của từng entry trong một keyspace:

```java
CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace);
```

Mỗi phần tử có:

- `Map.Entry.getKey()`: ID/key của entity trong keyspace.
- `Map.Entry.getValue()`: value được lưu tại ID đó.

Ví dụ về dữ liệu:

```text
keyspace: people

"p-101" -> Person(id="p-101", name="An")
"p-102" -> Person(id="p-102", name="Binh")
```

Iterator trả lần lượt các entry tương ứng. Việc duyệt `entries` hữu ích khi adapter cần cung cấp cả ID lẫn value, ví dụ export dữ liệu, đồng bộ sang hệ thống khác hoặc xử lý theo lô.

Từ Spring Data KeyValue 2.5, `KeyValueAdapter` còn có overload mặc định `entries(String keyspace, Class<T> type)` để nhận iterator có value được định kiểu:

```java
CloseableIterator<Map.Entry<Object, Person>> entries =
    adapter.entries("people", Person.class);
```

Nếu dự án dùng phiên bản cũ hơn, dùng overload `entries(keyspace)` và chuyển đổi value theo cách phù hợp với adapter. Luôn đối chiếu API với phiên bản Spring Data đang được quản lý trong dự án.

Entity được dùng trong các ví dụ:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;
    private String name;
    private boolean active;

    protected Person() {
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public boolean isActive() { return active; }
}
```

## 3. Duyệt iterator bằng `try-with-resources`

Khi đã có `CloseableIterator`, hãy khai báo nó như một resource:

```java
import java.util.Map;

import org.springframework.data.util.CloseableIterator;

try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("people")) {

    while (entries.hasNext()) {
        Map.Entry<Object, Object> entry = entries.next();

        Object id = entry.getKey();
        Object value = entry.getValue();

        process(id, value);
    }
}
```

Khi rời khỏi khối `try`, Java tự gọi `entries.close()`. Điều này xảy ra trong cả ba tình huống:

- Vòng lặp đọc hết dữ liệu.
- Caller dừng sớm bằng `break` hoặc `return`.
- `process(...)`, `hasNext()` hoặc `next()` ném exception.

Không cần chờ iterator đọc hết mới đóng. Nếu chỉ cần đọc entry đầu tiên, vẫn phải đóng iterator:

```java
try (CloseableIterator<Map.Entry<Object, Object>> entries =
        adapter.entries("people")) {

    if (entries.hasNext()) {
        Map.Entry<Object, Object> first = entries.next();
        process(first.getKey(), first.getValue());
    }
}
```

Không nên viết vòng lặp rồi bỏ qua `close()`. Việc iterator đã hết phần tử không tự thay thế trách nhiệm đóng tài nguyên của caller.

## 4. Truy cập adapter qua `KeyValueTemplate.execute`

Trong ứng dụng Spring Data KeyValue, thông thường service làm việc với `KeyValueTemplate` hoặc `KeyValueOperations`. Khi cần thao tác mức thấp với SPI của adapter, `KeyValueTemplate.execute(KeyValueCallback<T>)` cung cấp adapter bên trong callback.

Ví dụ dùng overload có kiểu entity:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.util.CloseableIterator;
import org.springframework.stereotype.Service;

public record PersonEntry(Object id, Person person) {
}

@Service
public class PersonExportService {

    private final KeyValueTemplate template;

    public PersonExportService(KeyValueTemplate template) {
        this.template = template;
    }

    public List<PersonEntry> loadEntries() {
        return template.execute(adapter -> {
            List<PersonEntry> result = new ArrayList<>();

            try (CloseableIterator<Map.Entry<Object, Person>> entries =
                    adapter.entries("people", Person.class)) {

                while (entries.hasNext()) {
                    Map.Entry<Object, Person> entry = entries.next();
                    result.add(new PersonEntry(entry.getKey(), entry.getValue()));
                }
            }

            return result;
        });
    }
}
```

Callback nhận `KeyValueAdapter`, vì vậy có thể gọi `entries` mà không cần tự tạo một adapter khác. Iterator được đóng ngay bên trong callback trước khi callback trả về. Ví dụ materialize kết quả thành `List`; nếu keyspace lớn, cân nhắc xử lý từng entry và ghi ra đích theo lô để tránh giữ toàn bộ dữ liệu trong heap.

`execute` phù hợp cho thao tác đặc thù cần làm việc gần với adapter. Với CRUD thông thường, tiếp tục dùng các API cấp cao như `findById`, `insert`, `update`, `delete` hoặc repository.

## 5. Dùng Stream từ `CloseableIterator`

`CloseableIterator` có phương thức `stream()` tạo một Stream tuần tự. Khi Stream được đóng, nó chuyển tiếp lệnh đóng tới iterator:

```java
import java.util.Map;
import java.util.stream.Stream;

try (Stream<Map.Entry<Object, Person>> stream =
        adapter.entries("people", Person.class).stream()) {

    stream.filter(entry -> entry.getValue().isActive())
        .forEach(entry -> process(entry.getKey(), entry.getValue()));
}
```

Stream được khai báo là resource duy nhất vì `CloseableIterator.stream()` đã đăng ký chuyển tiếp `Stream.close()` tới iterator. Khi khối `try` kết thúc, Stream đóng iterator bên dưới. Không cần khai báo đồng thời cả hai resource trong cùng khối, tránh gọi `close()` hai lần trên cùng cursor. Nếu use case cần thao tác trực tiếp với iterator, dùng ví dụ `try-with-resources` ở phần trước.

Có thể dùng trực tiếp Stream trong callback:

```java
template.execute(adapter -> {
    try (Stream<Map.Entry<Object, Person>> stream =
            adapter.entries("people", Person.class).stream()) {

        stream.filter(entry -> entry.getValue().isActive())
            .forEach(entry -> process(entry.getKey(), entry.getValue()));
    }

    return null;
});
```

Không nên gọi `stream().forEach(...)` rồi bỏ quên `close()`. Một terminal operation như `forEach`, `count`, `findFirst` hoặc `collect` không tự đóng Stream. Với Stream có tài nguyên, đóng Stream là một phần bắt buộc của vòng đời sử dụng.

## 6. Triển khai `entries` trong custom adapter

Một custom adapter phải trả về `CloseableIterator` theo hợp đồng của `KeyValueAdapter`. Nếu backend có cursor riêng, adapter cần nối vòng đời cursor với `close()` của iterator.

Ví dụ giả định client trả về một cursor có thể duyệt và đóng:

```java
import java.util.Iterator;
import java.util.Map;

interface RemoteCursor<T> extends Iterator<T> {
    void close();
}
```

Phần triển khai `entries` có thể dùng `ForwardingCloseableIterator`:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.data.keyvalue.core.ForwardingCloseableIterator;
import org.springframework.data.util.CloseableIterator;

@Override
public CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace) {
    RemoteCursor<Map.Entry<Object, Object>> cursor = client.scanEntries(keyspace);
    AtomicBoolean closed = new AtomicBoolean();

    return new ForwardingCloseableIterator<>(cursor, () -> {
        if (closed.compareAndSet(false, true)) {
            cursor.close();
        }
    });
}
```

`ForwardingCloseableIterator` chuyển tiếp `hasNext()` và `next()` tới iterator delegate, đồng thời chạy `closeHandler` khi caller gọi `close()`. `AtomicBoolean` giúp handler chỉ đóng cursor một lần nếu nhiều đường code cùng yêu cầu đóng.

Đoạn code minh họa phần cài đặt `entries`; custom adapter hoàn chỉnh còn phải triển khai các thao tác SPI khác như `put`, `get`, `contains`, `delete`, `getAllOf`, `count`, `clear` và các phương thức cần thiết theo phiên bản API. `client.scanEntries(...)` là API giả định của backend, không phải method của Spring Data.

Nếu cursor có `close()` ném checked exception, cần chuyển đổi lỗi đó theo hợp đồng của adapter, thường thành exception runtime phù hợp. Không được nuốt lỗi đóng một cách im lặng nếu việc giải phóng tài nguyên thất bại có ý nghĩa vận hành.

## 7. Trách nhiệm của custom adapter khi trả iterator

Một implementation `entries(keyspace)` nên xác định rõ các hành vi sau:

| Tình huống | Hành vi cần có |
|---|---|
| Keyspace hợp lệ và có dữ liệu | Trả iterator duyệt các entry trong keyspace |
| Keyspace rỗng hoặc không tồn tại | Trả iterator rỗng có thể đóng an toàn |
| Caller đọc hết | Caller có thể gọi `close()` để giải phóng tài nguyên |
| Caller dừng giữa chừng | `close()` giải phóng cursor/connection ngay |
| `hasNext()` hoặc `next()` lỗi | Caller vẫn có thể đóng iterator; tài nguyên được giải phóng |
| Gọi `close()` lặp lại | Nên xử lý an toàn, tránh đóng backend resource nhiều lần |
| Nhiều iterator cùng keyspace | Mỗi iterator quản lý đúng tài nguyên riêng của nó |

Adapter không nên giữ một cursor dùng chung cho mọi caller. Mỗi lần gọi `entries` thường cần một iteration context riêng, bởi nhiều request có thể duyệt cùng keyspace đồng thời.

Iterator cũng cần xác định cách xử lý khi backend hết hạn cursor, mất kết nối hoặc dữ liệu thay đổi trong lúc duyệt. Hợp đồng `CloseableIterator` chỉ cung cấp cơ chế duyệt và đóng; nó không tự quy định snapshot isolation, thứ tự ổn định hoặc tính nhất quán của backend.

## 8. Phân biệt đóng iterator và hủy adapter

`KeyValueAdapter` mở rộng `DisposableBean`, do đó adapter có vòng đời bean riêng và có thể được Spring gọi `destroy()` khi context đóng. Đây là trách nhiệm cấp adapter, khác với `CloseableIterator.close()` ở cấp một lần duyệt.

| Vòng đời | Đối tượng | Mục tiêu |
|---|---|---|
| Một lần duyệt | `CloseableIterator.close()` | Đóng cursor/result set/stream của lần duyệt đó |
| Adapter bean | `KeyValueAdapter.destroy()` | Giải phóng tài nguyên dùng chung thuộc adapter/client |
| Application context | Spring container shutdown | Hủy các bean theo vòng đời container |

Không dùng `adapter.destroy()` để thay thế việc đóng iterator sau mỗi lần duyệt. Ngược lại, đóng iterator không có nghĩa adapter hoặc client dùng chung đã bị hủy.

Nếu adapter sở hữu một client dùng chung và nhiều iterator mở cursor từ client đó, `destroy()` cần xử lý việc ngừng nhận công việc mới và đóng client theo chính sách vòng đời. Các cursor đang mở cũng cần được đóng hoặc chờ hoàn tất theo hợp đồng của backend.

## 9. Lỗi thường gặp khi duyệt entries

**Dùng `Iterator` thay cho `CloseableIterator`.** Kiểu thường không thể biểu diễn việc đóng cursor. Hãy giữ đúng kiểu closeable mà adapter trả về.

**Chỉ đóng khi đọc hết.** Caller có thể dừng sớm hoặc gặp lỗi. Dùng `try-with-resources` để đóng trong mọi đường thoát.

**Dùng Stream nhưng không đóng.** Terminal operation không tự đóng Stream. Khai báo Stream trong `try-with-resources`.

**Giả định `hasNext()` trả false sẽ tự giải phóng tài nguyên.** Hợp đồng caller vẫn phải gọi `close()`; đừng dựa vào hành vi tự đóng nếu implementation không cam kết.

**Đóng adapter sau mỗi lần duyệt.** `destroy()` thuộc vòng đời adapter bean, không phải vòng đời từng cursor.

**Trả iterator bọc quanh cursor nhưng không chuyển tiếp close.** Custom adapter cần nối `close()` tới tài nguyên backend thực sự.

**Chia sẻ một cursor giữa nhiều caller.** Mỗi lần duyệt cần trạng thái iterator và vòng đời resource độc lập.

**Materialize mọi entry vào List.** Việc này có thể tiêu thụ nhiều heap và làm mất lợi ích đọc tuần tự. Chỉ thu thập vào collection khi kích thước dữ liệu phù hợp.

## 10. Kiểm thử việc đóng tài nguyên

Không chỉ kiểm tra các entry được đọc đúng; cần xác minh close handler được gọi khi kết thúc bình thường, dừng sớm và lỗi.

Ví dụ kiểm thử wrapper:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.ForwardingCloseableIterator;
import org.springframework.data.util.CloseableIterator;

class CloseableIteratorTest {

    @Test
    void closesDelegateAfterEarlyExit() {
        AtomicBoolean closed = new AtomicBoolean();

        CloseableIterator<Integer> iterator =
            new ForwardingCloseableIterator<>(
                List.of(1, 2, 3).iterator(),
                () -> closed.set(true)
            );

        try (CloseableIterator<Integer> entries = iterator) {
            assertThat(entries.next()).isEqualTo(1);
            // Caller dừng trước khi đọc hết.
        }

        assertThat(closed).isTrue();
    }
}
```

Với custom adapter thực tế, bổ sung integration test dùng cursor giả hoặc backend test để xác nhận:

1. `entries(keyspace)` trả đúng key và value.
2. Iterator rỗng vẫn đóng an toàn.
3. Đọc hết rồi đóng giải phóng cursor.
4. Dừng sớm rồi đóng giải phóng cursor.
5. Exception trong lúc xử lý entry vẫn đóng cursor.
6. Hai iterator đồng thời không đóng nhầm tài nguyên của nhau.
7. Đóng iterator không gọi `destroy()` trên adapter hoặc client dùng chung.
8. `destroy()` của adapter giải phóng tài nguyên dùng chung đúng một lần theo vòng đời bean.

## 11. Checklist trước khi phát hành custom adapter

- `entries(String keyspace)` trả `CloseableIterator<Map.Entry<Object, Object>>` đúng hợp đồng.
- Keyspace được kiểm tra và ánh xạ tới đúng vùng dữ liệu.
- Iterator quản lý resource riêng cho mỗi lần duyệt.
- `close()` chuyển tiếp tới cursor/connection thật của backend.
- Đóng nhiều lần không gây lỗi hoặc đóng tài nguyên dùng chung ngoài ý muốn.
- Caller dùng `try-with-resources` hoặc đóng Stream rõ ràng.
- Dừng sớm và exception vẫn giải phóng resource.
- Không nhầm `CloseableIterator.close()` với `KeyValueAdapter.destroy()`.
- Đã kiểm thử kết quả, thứ tự và tính nhất quán theo hợp đồng backend.
- Không materialize toàn bộ dữ liệu nếu use case cần duyệt tập lớn theo luồng.

`CloseableIterator` là cầu nối giữa API duyệt dữ liệu của Java và vòng đời tài nguyên của backend. Custom adapter cần trả iterator có khả năng đóng đúng resource, còn caller phải đóng iterator hoặc Stream sau khi dùng. Khi hai phía thực hiện đúng trách nhiệm, việc duyệt entries có thể dừng sớm, xử lý lỗi an toàn và không để cursor hoặc connection bị rò rỉ.

## Tài liệu tham khảo

- [KeyValueAdapter API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [KeyValueTemplate API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueCallback API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueCallback.html)
- [CloseableIterator API — Spring Data Commons](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/CloseableIterator.html)
- [ForwardingCloseableIterator API — Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/ForwardingCloseableIterator.html)
