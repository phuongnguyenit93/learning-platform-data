# ConcurrentHashMap làm cấu trúc lưu trữ mặc định

Trong module **SPRING_DATA_KEY_VALUE**, Spring Data KeyValue cung cấp mô hình truy cập dữ liệu thông qua entity, keyspace, `KeyValueTemplate` và repository. Khi sử dụng Map-backed adapter, dữ liệu được giữ trong bộ nhớ của tiến trình Java. `ConcurrentHashMap` là cấu trúc Map đồng thời được dùng làm lựa chọn mặc định cho lưu trữ Map, giúp nhiều thread có thể truy cập và cập nhật các ánh xạ mà không phải khóa toàn bộ Map cho mỗi thao tác.

Điểm quan trọng là `ConcurrentHashMap` cung cấp an toàn đồng thời cho các thao tác trên cấu trúc ánh xạ. Điều đó không tự làm cho toàn bộ quy trình nghiệp vụ, entity mutable, nhiều bản ghi hoặc vòng đời dữ liệu trở nên an toàn và bền vững. Khi dùng Map adapter, cần hiểu rõ phạm vi bảo đảm của cấu trúc Map và những gì ứng dụng vẫn phải tự quản lý.

## 1. Vì sao cần cấu trúc Map an toàn đồng thời?

`HashMap` là cấu trúc Map thông thường và không được thiết kế để nhiều thread cùng sửa đổi mà không có đồng bộ. Trong ứng dụng Spring, nhiều request có thể được xử lý đồng thời trên các thread khác nhau. Nếu nhiều thread cùng đọc và ghi một Map dùng chung, việc truy cập không đồng bộ có thể dẫn đến race condition và trạng thái không nhất quán.

`ConcurrentHashMap` được thiết kế cho truy cập đồng thời. Nó cho phép nhiều thread thực hiện thao tác đọc và cập nhật trên cùng một cấu trúc dữ liệu với cơ chế đồng bộ nội bộ, giảm nhu cầu khóa toàn bộ Map cho mỗi thao tác.

Ví dụ, hai request có thể đồng thời lưu hai khách hàng với ID khác nhau:

```java
customerRepository.save(new Customer("cus-1001", "Lan"));
customerRepository.save(new Customer("cus-1002", "Minh"));
```

Nếu hai thao tác ghi vào hai khóa riêng biệt, cấu trúc Map đồng thời cho phép xử lý song song theo thiết kế của nó. Ứng dụng không cần tự đặt một `synchronized` bao quanh toàn bộ Map chỉ để bảo vệ những thao tác Map cơ bản.

## 2. ConcurrentHashMap trong Map-backed adapter

Trong Spring Data Map, `MapKeyValueAdapter` cung cấp adapter lưu dữ liệu bằng Map. Khi tạo adapter với cấu hình mặc định, cấu trúc đồng thời dựa trên `ConcurrentHashMap` được sử dụng để giữ các ánh xạ keyspace và dữ liệu. Có thể hình dung cách tổ chức logic như sau:

```text
MapKeyValueAdapter
└── ConcurrentHashMap
    ├── keyspace "customers"
    │   └── ConcurrentHashMap
    │       ├── "cus-1001" -> Customer
    │       └── "cus-1002" -> Customer
    └── keyspace "products"
        └── ConcurrentHashMap
            ├── "prd-001" -> Product
            └── "prd-002" -> Product
```

Đây là cách minh họa quan hệ giữa keyspace và các cặp ID–entity. Chi tiết cấu trúc nội bộ có thể thay đổi theo phiên bản Spring Data Map; khi cần dựa vào một chi tiết triển khai cụ thể, hãy đối chiếu source/API của phiên bản đang dùng.

Khởi tạo adapter và template có thể được thực hiện như sau:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Repository có thể được đăng ký để sử dụng template này:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class MapRepositoryConfiguration {
}
```

Trong ứng dụng Spring Boot, các cấu hình trên cần được đặt trong vùng package được component scan hoặc được import rõ ràng. Cấu hình repository và API cụ thể cần khớp với phiên bản Spring Data Map đang sử dụng.

## 3. Quan hệ giữa Keyspace, ID và ConcurrentHashMap

Keyspace chia dữ liệu thành các nhóm logic. ID là khóa để định vị một entity trong nhóm đó. Khi adapter dùng Map, cặp keyspace và ID xác định vị trí logic của giá trị:

```text
Keyspace: customers
  ID: cus-1001 -> Customer("cus-1001", "Lan")

Keyspace: products
  ID: cus-1001 -> Product("cus-1001", "Keyboard")
```

Hai keyspace có thể chứa cùng chuỗi ID vì chúng là hai nhóm riêng. Trong cùng một keyspace, một ID phải xác định một bản ghi. Nếu lưu giá trị khác với cùng keyspace và ID, thao tác ghi có thể thay thế giá trị đang có theo ngữ nghĩa của adapter.

Ví dụ entity và repository:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Repository thao tác thông qua Spring Data; adapter chịu trách nhiệm thực hiện thao tác trên Map. Việc dùng `ConcurrentHashMap` ở tầng lưu trữ không thay đổi quy tắc chọn ID hay ý nghĩa của keyspace.

## 4. Những bảo đảm đồng thời của ConcurrentHashMap

`ConcurrentHashMap` hỗ trợ nhiều thread cùng thao tác trên một Map. Các thao tác đọc và cập nhật đơn lẻ được thiết kế để an toàn khi thực hiện đồng thời. Một số đặc điểm đáng chú ý:

- Nhiều thread có thể đọc cùng lúc mà không cần khóa toàn bộ Map.
- Các thao tác cập nhật trên một khóa được phối hợp để tránh làm hỏng cấu trúc ánh xạ.
- Các thao tác như `putIfAbsent`, `replace`, `remove(key, value)` và `compute` cung cấp ngữ nghĩa nguyên tử ở phạm vi ánh xạ tương ứng.
- Kết quả đọc có bảo đảm hiển thị bộ nhớ phù hợp với cập nhật đã hoàn tất theo hợp đồng của `ConcurrentHashMap`.
- Iterator và view như `keySet()` hoặc `values()` là weakly consistent: chúng có thể quan sát một phần thay đổi xảy ra đồng thời và không phải snapshot bất biến của toàn bộ Map.

Ví dụ với Map Java thuần:

```java
Map<String, Integer> counters = new ConcurrentHashMap<>();

counters.putIfAbsent("processed", 0);
counters.compute("processed", (key, current) -> current + 1);
```

`compute` thực hiện phép cập nhật giá trị cho một khóa theo thao tác nguyên tử của Map. Tuy nhiên, điều này không có nghĩa repository Spring Data KeyValue tự cung cấp mọi thao tác `compute` hoặc mọi quy trình nghiệp vụ đều được thực hiện nguyên tử. Chỉ dựa vào các API mà adapter/template thực sự công bố.

## 5. An toàn của Map không đồng nghĩa an toàn của Entity

`ConcurrentHashMap` bảo vệ cấu trúc ánh xạ, nhưng không tự làm cho object được lưu bên trong trở thành thread-safe. Nếu Map lưu tham chiếu đến một entity mutable, nhiều thread có thể cùng nhận hoặc sửa chính object đó.

Ví dụ:

```java
Customer customer = customerRepository.findById("cus-1001")
        .orElseThrow();

// Một thread khác có thể cũng đang đọc hoặc cập nhật đối tượng này.
customer.setName("Tên mới");
```

Việc thay đổi field của `customer` không phải là thao tác cập nhật Map. Nó cũng không được bảo vệ tự động bởi cơ chế đồng thời của Map. Nếu nhiều thread sửa cùng một object, có thể xuất hiện cập nhật bị ghi đè hoặc trạng thái đọc dở dang.

Các cách giảm rủi ro:

1. Ưu tiên entity bất biến hoặc hạn chế sửa trực tiếp object sau khi đọc.
2. Tạo bản sao/đối tượng mới khi cập nhật và lưu lại qua repository theo quy tắc rõ ràng.
3. Nếu có nhiều thao tác cùng sửa một entity, dùng cơ chế đồng bộ hoặc điều phối ở tầng nghiệp vụ.
4. Không chia sẻ một object mutable cho nhiều thread nếu chưa có chiến lược bảo vệ trạng thái của nó.

Việc lưu lại entity sau khi cập nhật giúp adapter nhận thao tác ghi mới, nhưng vẫn cần cơ chế kiểm soát nếu có nhiều writer cùng cập nhật một ID. Không nên giả định lần ghi cuối luôn là kết quả nghiệp vụ đúng.

## 6. ConcurrentHashMap không cung cấp giao dịch nhiều khóa

Một thao tác nguyên tử trên một khóa không tạo thành giao dịch cho nhiều khóa hoặc nhiều keyspace. Xét nghiệp vụ chuyển một sản phẩm từ kho A sang kho B:

1. Đọc số lượng tại kho A.
2. Kiểm tra số lượng còn đủ.
3. Giảm số lượng tại kho A.
4. Tăng số lượng tại kho B.

Nếu hai request chạy đồng thời, mỗi thao tác Map riêng lẻ có thể an toàn nhưng toàn bộ chuỗi vẫn có thể xảy ra race condition. Hai request có thể cùng đọc một số lượng cũ rồi cùng quyết định xuất hàng.

Tương tự, `@Transactional` không tự biến mọi thao tác trên Map adapter thành transaction có rollback và isolation như một hệ quản trị cơ sở dữ liệu. Bảo đảm transaction phụ thuộc vào backend và transaction manager được cấu hình. Với Map adapter, hãy tự thiết kế đồng bộ ở phạm vi nghiệp vụ hoặc dùng backend có hỗ trợ giao dịch phù hợp khi cần tính nhất quán nhiều bản ghi.

Không dùng `ConcurrentHashMap` như một thay thế cho cơ chế khóa phân tán, optimistic locking hoặc transaction coordinator. Nó chỉ đồng bộ trong phạm vi cấu trúc Map đang nằm trong một tiến trình.

## 7. Những giới hạn của ConcurrentHashMap

### Không chấp nhận null

`ConcurrentHashMap` không cho phép khóa `null` hoặc giá trị `null`. Do đó, ứng dụng cần bảo đảm ID và entity được lưu có giá trị hợp lệ. Với Spring Data, hãy xác thực ID trước khi gọi thao tác lưu, tìm hoặc xóa; đừng dùng `null` để biểu thị một entry vắng mặt trong Map.

### Không bảo đảm thứ tự phần tử

Không dựa vào thứ tự lặp qua `keySet`, `values` hoặc `entrySet` để thể hiện thứ tự nghiệp vụ. Nếu cần sắp xếp, hãy dùng truy vấn hoặc sắp xếp ở tầng phù hợp sau khi lấy dữ liệu, đồng thời đánh giá chi phí.

### Snapshot không nhất quán khi có cập nhật đồng thời

Iterator của `ConcurrentHashMap` là weakly consistent. Khi một thread duyệt Map trong lúc thread khác thêm hoặc xóa phần tử, kết quả duyệt không phải snapshot nguyên tử tại một thời điểm duy nhất. Các phép đếm, tổng hợp hoặc xuất toàn bộ dữ liệu cần có chiến lược nhất quán riêng nếu yêu cầu kết quả chính xác tuyệt đối.

### Không thay thế chỉ mục truy vấn

`ConcurrentHashMap` tối ưu cho thao tác theo khóa. Nó không tự tạo chỉ mục phụ cho mọi thuộc tính entity. Tìm theo thuộc tính, lọc nhiều điều kiện, phân trang hoặc sắp xếp có thể cần duyệt dữ liệu và phụ thuộc vào khả năng query của adapter.

### Giới hạn bởi heap và vòng đời tiến trình

Các entry và object được lưu chiếm bộ nhớ heap. Khi số lượng bản ghi hoặc kích thước object tăng, bộ nhớ tiêu thụ tăng theo và có thể gây áp lực garbage collection hoặc `OutOfMemoryError`. Dữ liệu cũng mất khi tiến trình kết thúc nếu không có cơ chế persistence riêng.

## 8. So sánh với các lựa chọn Map khác

| Cấu trúc | Đặc điểm | Khi cân nhắc |
|---|---|---|
| `HashMap` | Nhanh và đơn giản trong truy cập đơn luồng; không an toàn cho nhiều thread sửa đổi đồng thời | Dữ liệu chỉ dùng cục bộ, không chia sẻ hoặc đã có đồng bộ bên ngoài |
| `Collections.synchronizedMap(...)` | Bọc Map bằng đồng bộ hóa; các thao tác được tuần tự hóa theo khóa của wrapper | Cần Map đơn giản với mô hình đồng bộ thô hơn |
| `ConcurrentHashMap` | Hỗ trợ truy cập đồng thời với cơ chế phối hợp nội bộ, phù hợp nhiều thread | Lưu trữ Map dùng chung trong một tiến trình |
| Backend ngoài tiến trình | Có thể hỗ trợ chia sẻ giữa instance, persistence, giao dịch hoặc truy vấn tùy sản phẩm | Dữ liệu quan trọng, cần mở rộng nhiều instance hoặc cần độ bền |

Không có cấu trúc nào phù hợp cho mọi tình huống. Lựa chọn phải dựa trên mức độ đồng thời, kiểu truy vấn, dung lượng, độ bền và phạm vi chia sẻ dữ liệu.

## 9. Ví dụ kiểm thử truy cập đồng thời

Với Map Java thuần, có thể kiểm tra rằng nhiều thread cập nhật cùng một bộ đếm bằng thao tác nguyên tử:

```java
Map<String, Long> counts = new ConcurrentHashMap<>();
counts.put("requests", 0L);

Runnable increment = () ->
        counts.compute("requests", (key, current) -> current + 1L);

// Chạy increment từ nhiều thread trong test.
// Sau khi tất cả thread hoàn tất, đối chiếu tổng số lần cập nhật.
```

Đối với repository, kiểm thử nên tập trung vào các hành vi thực tế của adapter:

1. Nhiều thread lưu các entity có ID khác nhau trong cùng keyspace.
2. Nhiều thread cùng cập nhật một ID và xác định quy tắc kết quả mong đợi.
3. Đọc dữ liệu trong khi có ghi và xóa đồng thời.
4. Xác minh không có ID `null` hoặc entity `null` được đưa vào Map.
5. Kiểm tra riêng các nghiệp vụ nhiều bước cần đồng bộ hoặc transaction.

Ví dụ lưu nhiều entity với ID khác nhau:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    List<CompletableFuture<Void>> tasks = IntStream.range(0, 100)
            .mapToObj(index -> CompletableFuture.runAsync(() ->
                    customerRepository.save(
                            new Customer("cus-" + index, "Customer " + index)
                    ), executor))
            .toList();

    CompletableFuture.allOf(tasks.toArray(CompletableFuture[]::new)).join();
} finally {
    executor.shutdown();
}
```

Đây là ví dụ minh họa cách tạo tải ghi đồng thời. Trong test thực tế, cần chờ executor kết thúc, kiểm tra số lượng và đọc lại từng ID; đồng thời cấu hình repository test dùng một adapter được cô lập cho test đó.

## 10. Khi nào nên dùng Map adapter mặc định?

Map adapter với `ConcurrentHashMap` phù hợp khi:

- Học và minh họa API Spring Data KeyValue mà không cần cài một server lưu trữ riêng.
- Kiểm thử repository hoặc luồng nghiệp vụ nhỏ trong một tiến trình.
- Lưu dữ liệu tạm có thể tạo lại sau khi ứng dụng khởi động.
- Có nhiều thread truy cập Map trong cùng tiến trình và cần thao tác Map cơ bản an toàn đồng thời.

Không nên chọn Map adapter làm nguồn dữ liệu chuẩn khi:

- Dữ liệu phải tồn tại qua restart hoặc sự cố tiến trình.
- Nhiều instance cần đọc và ghi cùng một trạng thái.
- Nghiệp vụ cần transaction nhiều bản ghi hoặc kiểm soát cạnh tranh chặt chẽ.
- Dữ liệu lớn, cần giới hạn dung lượng, TTL, eviction hoặc chỉ mục truy vấn phong phú.
- Cần backup, restore, audit và cơ chế vận hành của một kho dữ liệu độc lập.

## 11. Checklist khi sử dụng ConcurrentHashMap

| Câu hỏi | Điều cần xác định |
|---|---|
| Có nhiều thread dùng chung adapter không? | Nếu có, giữ cấu trúc đồng thời mặc định hoặc chọn adapter có bảo đảm tương đương |
| ID và giá trị có null không? | Xác thực trước khi thao tác vì ConcurrentHashMap không nhận null |
| Nhiều thread có sửa cùng một entity không? | Xác định cơ chế bảo vệ object mutable và quy tắc cập nhật |
| Nghiệp vụ cập nhật nhiều key không? | Thiết kế đồng bộ/transaction phù hợp; không dựa vào tính nguyên tử của một entry |
| Có cần snapshot hoặc thứ tự ổn định không? | Dùng cơ chế chụp dữ liệu và sắp xếp phù hợp |
| Dữ liệu có cần dùng chung nhiều instance không? | Chọn backend ngoài tiến trình |
| Dữ liệu có cần tồn tại sau restart không? | Chọn backend có persistence và backup phù hợp |
| Dung lượng có thể tăng đến đâu? | Ước lượng heap và đặt giới hạn vận hành |

`ConcurrentHashMap` là nền tảng phù hợp cho lưu trữ Map mặc định khi nhiều thread cùng truy cập trong một tiến trình. Nó giúp bảo vệ cấu trúc ánh xạ và các thao tác theo khóa, trong khi ứng dụng vẫn phải quản lý tính nhất quán của entity, quy trình nghiệp vụ nhiều bước, giới hạn bộ nhớ và độ bền dữ liệu. Hãy chọn Map adapter cho dữ liệu tạm hoặc môi trường cần sự đơn giản; khi yêu cầu vượt khỏi phạm vi một tiến trình, hãy chuyển sang backend đáp ứng các bảo đảm lưu trữ cần thiết.
