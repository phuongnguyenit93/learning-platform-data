# Lựa chọn Map khác và yêu cầu khởi tạo của adapter

## Bối cảnh

Spring Data KeyValue cung cấp `MapKeyValueAdapter` để lưu entity vào các cấu trúc `Map` trong bộ nhớ. Adapter này là lựa chọn thuận tiện khi học mô hình key–value, thử nghiệm repository hoặc xây dựng một vùng dữ liệu tạm trong một tiến trình. Cấu trúc Map có thể được thay đổi để đáp ứng yêu cầu về thứ tự, khả năng truy cập đồng thời hoặc đặc điểm của key.

Module `SPRING_DATA_KEY_VALUE` tập trung vào entity, keyspace, `KeyValueTemplate`, repository, truy vấn, mở rộng adapter và vòng đời dữ liệu. Bài này giải thích cách chọn một kiểu Map phù hợp và những điều kiện cần bảo đảm khi khởi tạo `MapKeyValueAdapter` với store tùy chỉnh.

Điểm quan trọng là Map chỉ quyết định cách dữ liệu được giữ trong bộ nhớ. Chọn một Map có khả năng truy cập đồng thời hoặc có thứ tự không tự biến adapter thành cơ sở dữ liệu bền vững, cũng không tạo ra giao dịch nhiều thao tác hay chỉ mục truy vấn.

## 1. Cấu trúc dữ liệu mà Map adapter quản lý

Về mặt khái niệm, adapter cần tổ chức các value theo keyspace, sau đó định vị từng value bằng key:

```text
Store
└── Keyspace -> Map<Key, Value>
    ├── customers
    │   ├── customer-42 -> Customer(...)
    │   └── customer-43 -> Customer(...)
    └── orders
        └── order-9001 -> PurchaseOrder(...)
```

Một cấu trúc store tổng quát có thể biểu diễn bằng kiểu Java:

```java
Map<String, Map<Object, Object>> store;
```

Map bên ngoài liên kết tên keyspace với Map của key/value bên trong. Map bên trong chứa ID và đối tượng được lưu. Kiểu cụ thể được chọn cho từng Map ảnh hưởng đến cách tra cứu, thứ tự duyệt và khả năng truy cập đồng thời.

Trong cấu hình mặc định, `MapKeyValueAdapter` sử dụng cấu trúc Map đồng thời (`ConcurrentHashMap`) làm backing store. Khi cần cấu trúc khác, có thể truyền store phù hợp vào constructor của adapter. Chữ ký constructor và chi tiết tạo Map con cần được đối chiếu với phiên bản Spring Data KeyValue mà project đang dùng.

## 2. Các tiêu chí chọn Map

Không có một implementation `Map` tối ưu cho mọi trường hợp. Hãy bắt đầu từ yêu cầu của ứng dụng:

- Có nhiều thread cùng đọc và ghi hay chỉ có một luồng thao tác?
- Có cần giữ thứ tự chèn hoặc sắp xếp key khi duyệt không?
- Key có khả năng so sánh tự nhiên hay cần một `Comparator`?
- Có cần hỗ trợ `null` không, và `null` có thực sự hợp lệ với ID/value không?
- Store được dùng trong test, demo hay trong một tiến trình phục vụ request đồng thời?
- Có cần hành vi đặc biệt như so sánh key theo identity hay tự loại bỏ key khi không còn tham chiếu không?

Bảng dưới đây tóm tắt một số implementation thường gặp của Java:

| Map implementation | Đặc điểm | Khi cân nhắc | Giới hạn chính |
| --- | --- | --- | --- |
| `ConcurrentHashMap` | Hỗ trợ truy cập đồng thời; không cho phép key/value `null` | Lựa chọn mặc định hợp lý cho nhiều luồng đọc/ghi | Không bảo đảm nguyên tử cho một quy trình gồm nhiều thao tác riêng; không duy trì thứ tự duyệt |
| `HashMap` | Tra cứu theo hash; không bảo đảm thứ tự; cho phép một key `null` và nhiều value `null` | Demo hoặc xử lý đơn luồng có kiểm soát | Không an toàn khi nhiều thread cùng sửa mà không đồng bộ |
| `LinkedHashMap` | Duy trì thứ tự duyệt theo thứ tự chèn hoặc thứ tự truy cập tùy constructor | Khi cần thứ tự duyệt ổn định cho một Map cụ thể | Không an toàn cho truy cập đồng thời nếu không có đồng bộ |
| `TreeMap` | Duy trì key theo thứ tự sắp xếp tự nhiên hoặc `Comparator` | Khi cần duyệt key theo thứ tự | Key phải so sánh được; thao tác thường có chi phí (O(\log n)\) |
| `ConcurrentSkipListMap` | Map có thứ tự và hỗ trợ truy cập đồng thời | Khi vừa cần thứ tự key vừa có nhiều thread | Chi phí và bộ nhớ thường cao hơn Map hash; key cần so sánh được |
| `IdentityHashMap` | So sánh key bằng `==` thay vì `equals()` | Trường hợp đặc biệt cần identity semantics | Không phù hợp với ID thông thường như `String`, vì hai object String cùng nội dung có thể là hai key khác nhau |
| `WeakHashMap` | Key được giữ bằng weak reference và có thể bị loại bỏ sau garbage collection | Cache đặc biệt có vòng đời phụ thuộc tham chiếu | Dữ liệu có thể biến mất khi GC; không phù hợp làm store dữ liệu nghiệp vụ |

Với ID entity, hành vi thông thường cần dựa trên `equals()` và `hashCode()`. Vì vậy, `HashMap` hoặc `ConcurrentHashMap` thường phù hợp hơn `IdentityHashMap`. `WeakHashMap` cũng không thích hợp khi ứng dụng cần bảo đảm bản ghi còn tồn tại cho tới lúc chủ động xóa.

## 3. Dùng cấu hình mặc định

Nếu không có yêu cầu đặc biệt, có thể dùng constructor mặc định của `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Ở đây, adapter tạo và quản lý backing store mặc định. `KeyValueTemplate` cung cấp API thao tác dữ liệu thông qua `KeyValueOperations`. Service có thể inject `KeyValueOperations` để gọi `insert`, `findById`, `find`, `update` hoặc `delete` theo nhu cầu.

Cấu hình mặc định phù hợp để bắt đầu vì không cần tự quản lý cấu trúc Map. Hãy dùng cách này nếu không có lý do cụ thể để thay đổi implementation.

## 4. Truyền store Map tùy chỉnh

Khi cần chọn Map bên ngoài quản lý các keyspace, có thể tạo store theo kiểu mà constructor của `MapKeyValueAdapter` chấp nhận rồi truyền vào adapter.

Ví dụ dùng `HashMap` làm store:

```java
import java.util.HashMap;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        Map<String, Map<Object, Object>> store = new HashMap<>();
        MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
        return new KeyValueTemplate(adapter);
    }
}
```

Store phải có thể thay đổi vì adapter cần thêm Map cho keyspace và thêm/xóa value. Không truyền một Map bất biến như `Map.of(...)` hoặc `Collections.emptyMap()` làm backing store có thể ghi. Những cấu trúc bất biến chỉ phù hợp làm dữ liệu đầu vào cho thao tác đọc riêng, không phù hợp với store mà adapter phải cập nhật.

`HashMap` không hỗ trợ nhiều thread cùng sửa an toàn. Chỉ chọn nó khi ứng dụng kiểm soát được việc truy cập đơn luồng hoặc đã có cơ chế đồng bộ bao quanh toàn bộ thao tác phù hợp. Trong ứng dụng web, nhiều request có thể được xử lý đồng thời, vì vậy không nên thay `ConcurrentHashMap` bằng `HashMap` chỉ vì muốn cấu hình ngắn hơn.

## 5. Chọn LinkedHashMap hoặc TreeMap

Nếu cần thứ tự duyệt, có thể cân nhắc `LinkedHashMap` hoặc `TreeMap`. Ví dụ tạo store ngoài bằng `LinkedHashMap`:

```java
Map<String, Map<Object, Object>> store = new LinkedHashMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueOperations operations = new KeyValueTemplate(adapter);
```

Lưu ý: store ngoài ở đây quản lý thứ tự keyspace. Thứ tự của các bản ghi trong từng keyspace phụ thuộc vào Map bên trong mà adapter tạo hoặc nhận. Vì vậy, dùng `LinkedHashMap` cho store ngoài không tự bảo đảm `findAll()` trả các entity theo thứ tự chèn. Nếu cần thứ tự bản ghi, phải xác minh cách adapter tạo Map con và dùng cơ chế sắp xếp được API hỗ trợ.

Với `TreeMap`, key được sắp xếp theo thứ tự tự nhiên hoặc `Comparator`:

```java
Map<String, Map<Object, Object>> store = new TreeMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

Ví dụ này sắp xếp tên keyspace ở Map ngoài. Nếu muốn sắp xếp ID trong từng keyspace, cần kiểm soát Map con tương ứng và bảo đảm kiểu ID có thể so sánh được. Một `TreeMap` dùng natural ordering sẽ không thể xử lý key không triển khai `Comparable`; nếu dùng `Comparator`, comparator phải nhất quán với cách định danh và so sánh key của ứng dụng.

Không nên dựa vào thứ tự nội bộ của Map để thay thế `Sort` trong truy vấn. Khi API truy vấn có hỗ trợ sắp xếp, hãy truyền yêu cầu sắp xếp rõ ràng và kiểm tra hành vi của adapter.

## 6. Khởi tạo store có dữ liệu ban đầu

Một số ứng dụng demo hoặc test cần nạp dữ liệu ban đầu. Có thể tạo Map con cho keyspace rồi đặt vào store trước khi tạo adapter:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        Map<Object, Object> customers = new ConcurrentHashMap<>();
        customers.put("customer-42",
                new Customer("customer-42", "An Nguyen", "an@example.com"));

        Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
        store.put("customers", customers);

        return new KeyValueTemplate(new MapKeyValueAdapter(store));
    }
}
```

Ví dụ giả định entity `Customer` khai báo `@KeySpace("customers")` và có constructor tương ứng. Keyspace trong Map phải khớp với tên mà mapping metadata phân giải. Nếu entity không khai báo `@KeySpace`, hãy dùng keyspace mặc định tương ứng với resolver, thay vì tự đoán tên từ package.

Việc nạp dữ liệu ban đầu nên có tính lặp an toàn. Nếu mỗi lần khởi tạo đều ghi đè các bản ghi hiện có, ứng dụng có thể mất trạng thái đã được thay đổi trong lúc chạy. Với store trong bộ nhớ, mỗi lần tạo application context có thể tạo một vùng dữ liệu mới; hãy quyết định rõ dữ liệu mẫu có được nạp lại ở mỗi lần khởi động hay chỉ trong profile/test cụ thể.

## 7. Yêu cầu của Map truyền vào adapter

Khi truyền store tùy chỉnh, cần bảo đảm các điều kiện sau:

1. **Đúng kiểu cấu trúc:** store phải tương thích với kiểu Map mà constructor của adapter yêu cầu, thường là Map keyspace tới Map key/value.
2. **Có thể ghi:** adapter cần thêm keyspace, thêm value, cập nhật và xóa; Map bất biến sẽ gây lỗi khi ghi.
3. **Keyspace khớp metadata:** tên keyspace trong store phải giống kết quả resolver hoặc giá trị `@KeySpace`.
4. **Key hợp lệ:** key phải có kiểu và giá trị phù hợp với ID của entity. Tránh `null` vì nhiều Map đồng thời không chấp nhận key null và ID null không phù hợp với định danh entity.
5. **Giá trị đúng kiểu:** value trong từng keyspace phải là entity tương ứng, tránh trộn nhiều kiểu đối tượng không tương thích trong cùng namespace.
6. **Đồng bộ phù hợp:** chọn Map dựa trên số luồng truy cập và bảo vệ các quy trình nhiều bước khi cần.
7. **Vòng đời rõ ràng:** store phải được tạo trước khi template/repository sử dụng và được chia sẻ đúng cách giữa các bean cần cùng dữ liệu.

Không nên thay backing store sau khi adapter đã hoạt động mà không có kế hoạch chuyển dữ liệu và đồng bộ. Nếu một bean giữ tham chiếu tới store cũ trong khi bean khác sử dụng store mới, ứng dụng có thể xuất hiện hai vùng dữ liệu độc lập.

## 8. Chia sẻ cùng một store giữa các thành phần

Nếu service dùng `KeyValueTemplate` và một thành phần khác dùng adapter riêng, hai thành phần chỉ nhìn thấy cùng dữ liệu khi chúng thực sự chia sẻ cùng store và cùng quy tắc keyspace. Tạo hai lần `new MapKeyValueAdapter()` thường tạo hai adapter với hai vùng dữ liệu riêng.

Có thể đăng ký adapter và template thành các bean riêng để làm rõ vòng đời:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueOperations(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Trong ví dụ, template nhận đúng bean adapter đã đăng ký. Nếu cần tích hợp Map repositories, hãy kiểm tra cách `@EnableMapRepositories` tạo và nhận adapter ở phiên bản đang dùng. Không nên giả định chỉ cần khai báo thêm bean `MapKeyValueAdapter` là repository tự động dùng cùng bean đó. Cần cấu hình hạ tầng repository theo cơ chế được phiên bản Spring Data hỗ trợ hoặc chọn một phong cách truy cập thống nhất.

## 9. Đồng thời không đồng nghĩa với giao dịch

`ConcurrentHashMap` cho phép nhiều thread thực hiện các thao tác riêng lẻ một cách an toàn theo hợp đồng của nó. Điều đó không làm cho một chuỗi thao tác nhiều bước trở thành giao dịch nguyên tử.

Ví dụ, quy trình kiểm tra key chưa tồn tại rồi mới thêm value có thể bị hai thread thực hiện đồng thời:

```java
if (!operations.contains("customer-42", Customer.class)) {
    operations.insert("customer-42", customer);
}
```

Giữa bước kiểm tra và bước chèn, thread khác có thể thay đổi cùng key. Đây là tình huống race condition. Nếu cần bảo đảm duy nhất hoặc cập nhật có điều kiện, hãy sử dụng thao tác nguyên tử mà adapter hỗ trợ hoặc đồng bộ hóa quy trình ở tầng ứng dụng. Đừng coi hai lời gọi API riêng biệt là một transaction.

Ngoài ra, Map adapter giữ dữ liệu trong bộ nhớ của tiến trình. Nếu value là một đối tượng mutable, nhiều đoạn mã có thể cùng giữ tham chiếu tới đối tượng đó. `ConcurrentHashMap` bảo vệ cấu trúc Map, không tự bảo vệ các field bên trong entity khỏi việc nhiều thread sửa đồng thời. Hãy áp dụng quy tắc ownership, immutable value hoặc đồng bộ hóa phù hợp cho đối tượng được lưu.

## 10. Những giới hạn không được giải quyết bằng cách đổi Map

Đổi từ `HashMap` sang `ConcurrentHashMap`, `TreeMap` hay `LinkedHashMap` không bổ sung các đặc tính sau:

- **Độ bền dữ liệu:** dữ liệu vẫn mất khi tiến trình dừng nếu không có cơ chế lưu ngoài.
- **Chia sẻ nhiều instance:** mỗi tiến trình có Map riêng, trừ khi store được chia sẻ qua một cơ chế khác.
- **Giao dịch nhiều entity:** Map không tự cung cấp rollback hoặc transaction manager cho nhiều thao tác.
- **Chỉ mục truy vấn:** tìm theo property có thể cần duyệt value; Map key chỉ hỗ trợ truy cập trực tiếp theo key.
- **Sao lưu và phục hồi:** backing Map trong heap không tự tạo snapshot bền vững.
- **Giới hạn dung lượng và TTL:** cần tự quản lý dung lượng, thời hạn sống và dọn dữ liệu nếu nghiệp vụ yêu cầu.

Khi các yêu cầu này trở thành bắt buộc, cần chọn backend có tính năng tương ứng hoặc xây dựng adapter riêng. Thay kiểu Map chỉ thay đổi hành vi của cấu trúc dữ liệu cục bộ.

## 11. Hướng dẫn chọn nhanh

| Tình huống | Lựa chọn gợi ý | Lý do |
| --- | --- | --- |
| Ứng dụng demo hoặc service xử lý nhiều request | `ConcurrentHashMap` mặc định | Có hỗ trợ thao tác đồng thời và không cần tự quản lý store. |
| Test đơn luồng muốn cấu trúc đơn giản | `HashMap` tùy chỉnh | Dễ tạo và quan sát; cần cô lập test và không truy cập đồng thời. |
| Cần thứ tự chèn của một Map cụ thể | `LinkedHashMap` | Duy trì thứ tự duyệt theo chính sách của Map đó; phải xác định Map ngoài hay Map từng keyspace. |
| Cần sắp xếp key tự nhiên | `TreeMap` | Duy trì thứ tự key; key phải so sánh được. |
| Cần sắp xếp và truy cập đồng thời | `ConcurrentSkipListMap` | Kết hợp thứ tự và hỗ trợ concurrent; cân nhắc chi phí. |
| Muốn key biến mất theo garbage collection | Không dùng làm kho nghiệp vụ | `WeakHashMap` có thể tự loại bỏ entry. |

Nếu không có yêu cầu cụ thể, hãy giữ cấu hình mặc định. Chỉ thay Map sau khi xác định rõ hành vi cần có và phạm vi mà adapter cho phép tùy chỉnh.

## 12. Checklist trước khi khởi tạo adapter

- [ ] Đã xác định yêu cầu đồng thời, thứ tự và cách so sánh key.
- [ ] Map được truyền vào có đúng generic type mà constructor yêu cầu.
- [ ] Store và các Map con cần thiết có thể thay đổi.
- [ ] Keyspace khớp `@KeySpace` hoặc resolver mặc định.
- [ ] ID không null và có kiểu nhất quán.
- [ ] Dữ liệu seed có tính lặp an toàn và chỉ chạy ở môi trường phù hợp.
- [ ] Các bean cần dùng chung dữ liệu nhận cùng adapter/store.
- [ ] Đã hiểu giới hạn về persistence, transaction, indexing và nhiều instance.

## Kết luận

`MapKeyValueAdapter` cho phép dùng cấu trúc Map làm backing store cho Spring Data KeyValue. Cấu hình mặc định dựa trên `ConcurrentHashMap` phù hợp với nhiều tình huống học tập và ứng dụng trong một tiến trình. Khi cần Map khác, hãy chọn theo đặc tính thực tế: `HashMap` cho trường hợp đơn luồng có kiểm soát, `LinkedHashMap` cho thứ tự duyệt, `TreeMap` cho key có thứ tự và các Map concurrent khi có truy cập đồng thời.

Store tùy chỉnh phải đúng kiểu mà adapter yêu cầu, có thể ghi, dùng keyspace khớp metadata và được khởi tạo trước khi các thao tác dữ liệu bắt đầu. Nếu nhiều bean cần nhìn thấy cùng dữ liệu, chúng phải chia sẻ cùng adapter/store. Khả năng đồng thời của Map không tạo ra giao dịch, độ bền hay chỉ mục; các yêu cầu đó cần được giải quyết ở tầng backend và kiến trúc ứng dụng.
