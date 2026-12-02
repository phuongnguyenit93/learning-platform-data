# Lựa chọn mapType và quan hệ với adapter được cấu hình tường minh

Spring Data KeyValue có thể dùng một `Map` làm kho lưu trữ cho repository. Khi bật Map repositories bằng annotation, thuộc tính `mapType` cho phép chọn lớp triển khai `Map` mà hạ tầng repository sử dụng. Trong khi đó, nếu ứng dụng tự tạo `MapKeyValueAdapter` và `KeyValueTemplate`, chính adapter được khởi tạo sẽ quyết định cấu trúc Map bên dưới.

Hiểu rõ hai cách cấu hình này giúp tránh một nhầm lẫn phổ biến: thay đổi `mapType` không biến một Map trong bộ nhớ thành Redis hay một kho dữ liệu bền vững, và thuộc tính đó không tự ghi đè một adapter mà ứng dụng đã cấu hình tường minh.

## 1. mapType điều khiển điều gì?

Map repository tổ chức dữ liệu theo keyspace và ID. Keyspace phân nhóm đối tượng, còn ID xác định một đối tượng trong nhóm. Adapter chuyển các thao tác của Spring Data KeyValue thành thao tác trên cấu trúc Map.

Với cấu hình Map repositories, `mapType` chọn loại Map được dùng làm backing store. Ví dụ:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(mapType = ConcurrentHashMap.class)
class MapRepositoryConfiguration {
}
~~~

Cấu hình này bật Map repositories và chỉ rõ dùng `ConcurrentHashMap` làm kiểu Map. Nếu không chỉ định, hạ tầng Map repositories sử dụng kiểu mặc định do phiên bản Spring Data Map cung cấp; trong các cấu hình thông dụng, đó là `ConcurrentHashMap`.

`mapType` là lựa chọn về cấu trúc lưu trữ trong bộ nhớ. Nó không thay đổi:

- Kiểu entity, thuộc tính `@Id` hoặc tên keyspace.
- Cách repository xác định một bản ghi theo ID.
- Nơi dữ liệu được lưu sau khi tiến trình ứng dụng kết thúc.
- Khả năng chia sẻ dữ liệu giữa nhiều instance của ứng dụng.
- Những tính năng giao dịch hoặc truy vấn mà adapter không hỗ trợ.

Ví dụ, đổi từ `ConcurrentHashMap.class` sang `HashMap.class` chỉ thay đổi cấu trúc Map được dùng trong tiến trình. Dữ liệu vẫn nằm trong bộ nhớ của ứng dụng.

## 2. Chọn kiểu Map theo cách truy cập

Một số lựa chọn thường gặp:

| Kiểu Map | Đặc điểm | Khi cân nhắc |
|---|---|---|
| `ConcurrentHashMap` | Hỗ trợ truy cập đồng thời ở mức các thao tác Map | Lựa chọn phù hợp cho kho trong bộ nhớ có nhiều luồng truy cập |
| `HashMap` | Map thông thường, không tự đồng bộ khi có nhiều luồng ghi/đọc đồng thời | Ví dụ đơn giản hoặc môi trường được kiểm soát truy cập đồng thời |
| `LinkedHashMap` | Duy trì thứ tự duyệt theo thứ tự chèn (hoặc chế độ truy cập nếu cấu hình phù hợp) | Khi thứ tự duyệt có ích cho mục đích cục bộ, không phải như một cam kết truy vấn của repository |
| `TreeMap` | Duy trì thứ tự khóa theo comparator | Khi cần cấu trúc Map có thứ tự khóa và khóa đáp ứng yêu cầu so sánh |

Với ứng dụng có nhiều request hoặc nhiều luồng, `ConcurrentHashMap` thường là điểm bắt đầu hợp lý hơn `HashMap`. Tuy nhiên, thread-safe ở cấp Map không đồng nghĩa toàn bộ nghiệp vụ đã an toàn khi chạy đồng thời. Một chuỗi thao tác đọc, kiểm tra rồi cập nhật nhiều bản ghi vẫn có thể cần đồng bộ hoặc cơ chế điều phối riêng.

Không chọn `HashMap` chỉ vì nó đơn giản nếu repository được dùng đồng thời từ nhiều luồng. Ngược lại, không chọn `TreeMap` chỉ để mong repository tự hỗ trợ truy vấn theo khoảng hoặc sắp xếp theo mọi thuộc tính entity; thứ tự của Map áp dụng cho khóa của cấu trúc lưu trữ, không tự tạo ra chỉ mục truy vấn miền.

## 3. Cấu hình tự động bằng @EnableMapRepositories

Khi dùng `@EnableMapRepositories`, Spring Data thiết lập hạ tầng Map repository dựa trên cấu hình annotation. Đây là cách ngắn gọn khi ứng dụng muốn dùng Map adapter được cung cấp sẵn và chỉ cần lựa chọn loại Map.

Ví dụ entity và repository:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Khi cấu hình Map repositories được bật và repository nằm trong phạm vi quét, Spring tạo hạ tầng cần thiết để repository làm việc với Map adapter. Ứng dụng có thể dùng repository như các API Spring Data quen thuộc:

~~~java
Product product = new Product("p-200", "Chuột không dây");

productRepository.save(product);

Product loaded = productRepository.findById("p-200")
    .orElseThrow();

productRepository.deleteById("p-200");
~~~

Trong cách này, `mapType` thuộc về cấu hình tạo Map repository. Hãy dùng nó khi muốn hạ tầng được bật bởi annotation lựa chọn kiểu Map cho backing store.

## 4. Cấu hình adapter tường minh

Một số ứng dụng cần tự kiểm soát việc tạo adapter, chia sẻ một instance store hoặc ghép hạ tầng theo cách riêng. Khi đó, ứng dụng có thể khai báo `MapKeyValueAdapter` và `KeyValueTemplate` thành bean:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class ExplicitKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(new ConcurrentHashMap<>());
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
~~~

Ở đây, ứng dụng trực tiếp khởi tạo `MapKeyValueAdapter` với một Map cụ thể. Cấu trúc được truyền vào adapter quyết định backing store. Nếu đổi sang một Map khác, thay đổi đó được thực hiện tại chỗ khởi tạo adapter.

Khi đã dùng adapter hoặc template được cấu hình tường minh, đừng kỳ vọng `mapType` trong một cấu hình Map repositories khác tự thay thế Map bên trong adapter. `mapType` phục vụ đường cấu hình Map repository tự động; adapter được tạo bằng mã ứng dụng có cấu hình riêng và là nơi cần kiểm tra khi muốn đổi backing Map.

Nếu bật repository dựa trên một `KeyValueTemplate` đã tạo sẵn, cần bảo đảm repository được nối với đúng `KeyValueOperations`/template đó theo thuộc tính tham chiếu mà cấu hình repository của phiên bản đang dùng cung cấp. Không tạo đồng thời nhiều cấu hình repository cùng quét một interface mà không xác định rõ template và adapter tương ứng.

## 5. So sánh hai cách cấu hình

| Khía cạnh | Dùng mapType trong @EnableMapRepositories | Tự cấu hình adapter |
|---|---|---|
| Ai tạo adapter? | Hạ tầng Map repositories của Spring Data | Ứng dụng khai báo bean |
| Chọn loại Map ở đâu? | Thuộc tính `mapType` | Đối số Map truyền vào `MapKeyValueAdapter` |
| Mức kiểm soát | Gọn, theo các tùy chọn hạ tầng cung cấp | Chủ động tạo và chia sẻ adapter/store |
| Thay đổi backing Map | Thay cấu hình `mapType` | Thay Map khi khởi tạo adapter |
| Template | Hạ tầng repository tạo và sử dụng theo cấu hình | Ứng dụng có thể khai báo `KeyValueTemplate` |
| Phù hợp khi | Dùng Map repositories theo cấu hình tiêu chuẩn | Cần wiring riêng hoặc cần kiểm soát vòng đời bean/store |

Hai cách đều có thể dẫn đến một Map-backed KeyValue store. Điểm khác nhau nằm ở nơi tạo adapter và nơi lựa chọn Map. Hãy chọn một đường cấu hình rõ ràng cho từng nhóm repository để tránh cấu hình chồng lấn hoặc không biết repository đang sử dụng adapter nào.

## 6. mapType không thay thế adapter

Có thể hình dung luồng thao tác như sau:

~~~mermaid
flowchart TD
    A[Ứng dụng gọi ProductRepository] --> B[KeyValueTemplate / KeyValueOperations]
    B --> C[KeyValueAdapter]
    C --> D[Map backing store]
    D --> E[Đối tượng được lưu theo keyspace và ID]

    F["@EnableMapRepositories(mapType=...)"] --> G[Hạ tầng tạo Map adapter]
    G --> C

    H[Ứng dụng tự cấu hình MapKeyValueAdapter] --> C
~~~

Repository và template làm việc qua abstraction KeyValue. Adapter thực hiện thao tác với kho cụ thể. Với Map adapter, kho là một Map trong bộ nhớ. `mapType` tham gia vào bước tạo Map trong đường cấu hình tự động; nó không phải một adapter khác và cũng không phải tên gọi khác của kho lưu trữ.

Nếu ứng dụng muốn chuyển từ Map sang một kho bên ngoài, cần chọn adapter tích hợp với kho đó, thêm module phụ thuộc cần thiết và cấu hình kết nối. Chỉ thay `mapType` sẽ không thực hiện được chuyển đổi này.

## 7. Lưu ý về đồng thời, vòng đời và độ bền

Lựa chọn Map ảnh hưởng đến cách các luồng truy cập cấu trúc dữ liệu trong cùng tiến trình, nhưng không thay đổi bản chất lưu trữ trong bộ nhớ:

- **Đồng thời:** `ConcurrentHashMap` hỗ trợ các thao tác Map đồng thời tốt hơn `HashMap`, nhưng không cung cấp transaction cho một chuỗi nghiệp vụ gồm nhiều thao tác.
- **Phạm vi:** Map nằm trong bộ nhớ của một tiến trình. Hai instance ứng dụng có hai store riêng nếu không dùng một kho chia sẻ bên ngoài.
- **Khởi động lại:** Dữ liệu trong Map mất khi tiến trình dừng hoặc store được tạo lại, trừ khi ứng dụng có cơ chế lưu/khôi phục riêng.
- **Dung lượng:** Dữ liệu chiếm heap của JVM. Tăng số bản ghi làm tăng áp lực bộ nhớ và có thể ảnh hưởng thời gian garbage collection.
- **Truy vấn:** Map adapter không tự tạo hệ thống chỉ mục hoặc ngôn ngữ truy vấn như một cơ sở dữ liệu chuyên dụng.
- **Độ bền:** Kiểu Map, kể cả `ConcurrentHashMap`, không cung cấp lưu trữ bền vững qua lần khởi động lại.

Vì vậy, Map-backed repository phù hợp với ví dụ, thử nghiệm, dữ liệu tạm hoặc trạng thái cục bộ có thể tái tạo. Nếu dữ liệu là trạng thái nghiệp vụ cần được bảo toàn, cần đánh giá một adapter kết nối kho lưu trữ bền vững.

## 8. Checklist lựa chọn cấu hình

- [ ] Xác định đang dùng Map repositories tự động hay tự khai báo adapter.
- [ ] Nếu dùng `@EnableMapRepositories`, chọn `mapType` phù hợp với cách truy cập.
- [ ] Nếu tự cấu hình, kiểm tra Map được truyền vào `MapKeyValueAdapter`.
- [ ] Bảo đảm repository dùng đúng template/operations và adapter dự kiến.
- [ ] Đánh giá truy cập đồng thời, đặc biệt khi cân nhắc `HashMap`.
- [ ] Xác định dữ liệu có thể mất khi restart và khi chạy nhiều instance hay không.
- [ ] Chuyển sang adapter/kho lưu trữ khác nếu cần độ bền hoặc chia sẻ dữ liệu.

Khi hiểu quan hệ này, bạn có thể đọc cấu hình Map repository và xác định đúng nơi cần thay đổi: `mapType` cho hạ tầng được cấu hình tự động, hoặc bean adapter và backing Map khi ứng dụng tự wiring. Đây là cơ sở để kiểm soát hành vi lưu trữ của Spring Data KeyValue trong các môi trường phát triển và kiểm thử.

