# Kết nối KeyValueTemplate với MapKeyValueAdapter

Spring Data KeyValue tách cách ứng dụng thao tác với dữ liệu khỏi cách dữ liệu được lưu. **KeyValueTemplate** cung cấp API làm việc với entity, còn **MapKeyValueAdapter** thực hiện các thao tác trên một cấu trúc Map trong bộ nhớ. Kết nối hai thành phần bằng Spring bean giúp service dùng chung một kho dữ liệu trong suốt vòng đời của application context.

Cấu hình này thích hợp để học API KeyValue, viết thử nghiệm hoặc lưu dữ liệu tạm trong một tiến trình. Map adapter không ghi dữ liệu xuống đĩa, vì vậy nội dung trong Map không tự tồn tại sau khi ứng dụng dừng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của KeyValueAdapter, MapKeyValueAdapter và KeyValueTemplate.
- Khai báo adapter và template thành Spring bean.
- Tiêm KeyValueOperations vào service để lưu và đọc entity.
- Hiểu cách metadata của entity xác định keyspace và key khi template gọi adapter.
- Mô tả vòng đời của Map adapter và các giới hạn khi dùng dữ liệu trong bộ nhớ.

## 1. Vai trò của từng thành phần

Spring Data KeyValue tổ chức truy cập dữ liệu qua một lớp abstraction và một adapter cụ thể.

| Thành phần | Vai trò |
|---|---|
| **KeyValueAdapter** | Hợp đồng thao tác lưu trữ mà template sử dụng. |
| **MapKeyValueAdapter** | Cài đặt KeyValueAdapter bằng cấu trúc Map trong bộ nhớ. |
| **KeyValueOperations** | Hợp đồng API cấp cao cho các thao tác với entity. |
| **KeyValueTemplate** | Cài đặt KeyValueOperations, đọc metadata entity và chuyển thao tác tới adapter. |
| **Entity metadata** | Cung cấp keyspace và thuộc tính định danh để xác định vị trí logic của entity. |

Ứng dụng nên phụ thuộc vào API của template hoặc interface KeyValueOperations. Adapter là chi tiết cấu hình của kho lưu trữ. Khi đổi sang một adapter khác, service có thể tiếp tục sử dụng các thao tác KeyValue nếu adapter mới hỗ trợ cùng abstraction.

### Luồng xử lý

Khi service gọi template để lưu hoặc tìm một entity, luồng cơ bản như sau:

~~~mermaid
flowchart TD
    A["Spring application context"] --> B["MapKeyValueAdapter bean"]
    B --> C["KeyValueTemplate bean"]
    C --> D["Service nhận KeyValueOperations"]
    D --> E["insert / findById"]
    E --> F["Template đọc metadata entity"]
    F --> G["Xác định keyspace và key"]
    G --> H["MapKeyValueAdapter thao tác với Map"]
    H --> I["Kết quả trả về service"]
~~~

Template không cần biết adapter lưu dữ liệu bằng Map, cơ sở dữ liệu hay một hệ thống khác. Nó làm việc thông qua hợp đồng adapter.

## 2. Khai báo cấu hình Spring

Để Spring quản lý vòng đời và chia sẻ adapter, khai báo adapter thành bean rồi tạo template từ chính bean đó.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueStorageConfiguration {

    @Bean
    public KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    public KeyValueOperations keyValueOperations(
            KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
~~~

Có hai bean trong cấu hình:

1. **keyValueAdapter:** tạo một MapKeyValueAdapter và công bố nó qua interface KeyValueAdapter.
2. **keyValueOperations:** nhận adapter do Spring inject rồi tạo KeyValueTemplate. Bean được công bố qua interface KeyValueOperations để service chỉ phụ thuộc vào hợp đồng thao tác.

Theo mặc định, Spring bean có scope singleton trong một application context. Vì vậy các service inject cùng bean KeyValueOperations sẽ dùng cùng KeyValueTemplate và cùng MapKeyValueAdapter. Đây là điều quan trọng: nếu mỗi service tự gọi new MapKeyValueAdapter(), mỗi instance sẽ có vùng Map riêng và dữ liệu ghi ở instance này không xuất hiện ở instance kia.

### Vì sao inject adapter vào template?

Đoạn cấu hình:

~~~java
return new KeyValueTemplate(keyValueAdapter);
~~~

thể hiện rõ quan hệ phụ thuộc. Template nhận adapter qua constructor, vì vậy mọi thao tác của template được chuyển tới adapter đã cấu hình. Spring chịu trách nhiệm tạo bean và giải quyết dependency.

Có thể khai báo kiểu trả về bean là KeyValueTemplate nếu ứng dụng cần truy cập trực tiếp các API riêng của lớp đó. Với service nghiệp vụ, KeyValueOperations thường là kiểu phụ thuộc phù hợp vì nó thể hiện đúng các thao tác mà service cần.

## 3. Entity cần metadata keyspace và định danh

Adapter cần một địa chỉ để lưu và tìm entity. Spring Data KeyValue sử dụng metadata của entity để xác định keyspace và ID. Ví dụ:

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

Với entity trên:

- **@KeySpace("products")** chỉ định keyspace của Product.
- **@Id** đánh dấu thuộc tính id dùng làm key.
- **name** là dữ liệu nằm trong value; nó không trở thành key chỉ vì được khai báo trên entity.

Ví dụ một đối tượng có ID là **SKU-RED-01** được định vị theo cặp logic **(products, SKU-RED-01)**. Adapter quyết định cách biểu diễn cặp này trong cấu trúc Map của nó.

## 4. Sử dụng KeyValueOperations trong service

Sau khi cấu hình bean, service có thể nhận KeyValueOperations bằng constructor injection. Service không cần tự tạo template hoặc adapter.

~~~java
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations keyValues;

    public ProductCatalog(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public void save(Product product) {
        keyValues.insert(product);
    }

    public Optional<Product> findById(String id) {
        return Optional.ofNullable(
            keyValues.findById(id, Product.class)
        );
    }
}
~~~

Khi gọi:

~~~java
productCatalog.save(
    new Product("SKU-RED-01", "Bàn phím cơ")
);

Optional<Product> product =
    productCatalog.findById("SKU-RED-01");
~~~

template sử dụng metadata của Product để xác định keyspace **products**, lấy ID **SKU-RED-01** làm key rồi giao thao tác cho MapKeyValueAdapter. Khi đọc, template yêu cầu adapter tìm value tương ứng và ánh xạ kết quả thành Product.

Ở ví dụ này, kết quả của KeyValueOperations.findById được bọc bằng Optional để service cung cấp API rõ ràng cho phần còn lại của ứng dụng. Nếu không tìm thấy entity, Optional sẽ rỗng.

### Kiểm tra dữ liệu trong cùng application context

Một kiểm tra đơn giản có thể thực hiện ngay trong Spring Boot test hoặc khi chạy ứng dụng:

~~~java
Product product = new Product("SKU-RED-01", "Bàn phím cơ");

keyValues.insert(product);

Product loaded =
    keyValues.findById("SKU-RED-01", Product.class);

if (loaded == null) {
    throw new IllegalStateException("Không tìm thấy Product");
}

System.out.println(loaded.getName());
~~~

Điểm cần quan sát là thao tác ghi và đọc dùng cùng một bean KeyValueOperations. Nếu test hoặc service tạo hai adapter độc lập, hai vùng Map sẽ không chia sẻ dữ liệu.

## 5. Vòng đời của MapKeyValueAdapter

MapKeyValueAdapter lưu dữ liệu trong bộ nhớ của tiến trình. Khi Spring khởi tạo application context, bean adapter được tạo và template nhận tham chiếu tới bean đó. Các thao tác ghi tiếp theo cập nhật vùng dữ liệu do adapter quản lý.

| Thời điểm | Điều xảy ra với dữ liệu |
|---|---|
| Ứng dụng khởi động | Spring tạo adapter và vùng Map mới. |
| Service ghi entity | Template chuyển thao tác tới adapter; dữ liệu được lưu trong Map. |
| Service đọc entity | Template yêu cầu adapter tra cứu theo keyspace và key. |
| Application context bị đóng | Bean adapter hết vòng đời cùng context. |
| Tiến trình kết thúc | Dữ liệu trong bộ nhớ không còn được giữ lại. |
| Ứng dụng khởi động lại | Một adapter mới được tạo; Map bắt đầu với trạng thái mới. |

Đặc điểm này tạo ra một số hệ quả:

- **Không có độ bền qua lần khởi động:** Map adapter không tự ghi dữ liệu xuống file hoặc database.
- **Không tự chia sẻ giữa các tiến trình:** hai instance ứng dụng có hai vùng nhớ riêng, trừ khi có cơ chế chia sẻ khác được bổ sung.
- **Dữ liệu phụ thuộc application context:** nếu context được tạo lại, adapter mới có vùng Map mới.
- **Phù hợp với dữ liệu tạm:** đây là lựa chọn thuận tiện cho demo, học API, kiểm thử hoặc dữ liệu có thể tái tạo.

Đừng xem Map adapter như một cơ sở dữ liệu bền vững. Nếu dữ liệu cần tồn tại sau khi restart, cần chọn một adapter kết nối tới kho lưu trữ có độ bền phù hợp.

## 6. Những lỗi cấu hình thường gặp

### Tạo adapter mới ở nhiều nơi

Ví dụ dưới đây tạo một adapter mới mỗi khi phương thức được gọi:

~~~java
public KeyValueOperations createOperations() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
~~~

Nếu service gọi phương thức này nhiều lần, mỗi template có thể làm việc với một vùng Map khác nhau. Dữ liệu đã ghi qua template trước không nhất thiết xuất hiện khi đọc bằng template sau.

Hãy để Spring quản lý adapter và template dưới dạng bean dùng chung trong application context.

### Khai báo template nhưng không inject adapter đúng bean

Nếu ứng dụng có nhiều bean KeyValueAdapter, Spring có thể không xác định được bean cần inject. Khi đó cần đặt tên bean rõ ràng hoặc dùng qualifier để chỉ định đúng adapter. Với cấu hình chỉ có một adapter như ví dụ, Spring có thể inject theo kiểu.

### Thiếu metadata định danh

Entity cần có thuộc tính ID được nhận diện để template xác định key. Nếu ID rỗng hoặc metadata không khớp với thiết kế entity, thao tác lưu và tra cứu sẽ không định vị được bản ghi như mong đợi. Hãy kiểm tra annotation **@Id**, kiểu dữ liệu ID và keyspace của entity.

### Nhầm truy vấn theo key với truy vấn theo thuộc tính

**findById("SKU-RED-01", Product.class)** tra cứu theo ID. Nó không tìm sản phẩm có tên bằng chuỗi **SKU-RED-01**. Muốn tìm theo tên, cần dùng cơ chế truy vấn thuộc tính mà adapter hỗ trợ hoặc thiết kế khóa/chỉ mục phù hợp.

### Mong dữ liệu tồn tại sau khi restart

Nếu một ứng dụng demo chạy đúng nhưng dữ liệu biến mất sau khi khởi động lại, đó là hành vi phù hợp với Map adapter trong bộ nhớ. Hãy xác định yêu cầu độ bền trước khi chọn adapter cho ứng dụng thực tế.

## 7. Khi nào nên dùng MapKeyValueAdapter?

MapKeyValueAdapter phù hợp khi mục tiêu là thử nghiệm abstraction KeyValue hoặc cần một kho đơn giản trong cùng tiến trình. Ví dụ:

- Học cách KeyValueTemplate chuyển thao tác xuống adapter.
- Viết ví dụ minh họa keyspace, key và value.
- Kiểm thử service mà không cần khởi chạy một hệ thống lưu trữ ngoài.
- Lưu dữ liệu tạm có thể tạo lại.

Cần chọn adapter khác khi ứng dụng yêu cầu lưu dữ liệu qua lần restart, chia sẻ dữ liệu giữa nhiều instance, sao lưu, phục hồi hoặc các đặc tính vận hành của một kho lưu trữ chuyên dụng.

Việc thay adapter nên được xem là thay đổi cấu hình lưu trữ có chủ đích. Cần kiểm tra adapter mới hỗ trợ các thao tác mà ứng dụng đang sử dụng, cách nó ánh xạ keyspace và ID, cũng như các đặc tính về độ bền và truy vấn.

## 8. Tự kiểm tra

1. KeyValueTemplate và MapKeyValueAdapter đảm nhiệm hai vai trò khác nhau nào?
2. Vì sao cấu hình adapter và template thành Spring bean giúp các service nhìn thấy cùng dữ liệu?
3. Với Product có **@KeySpace("products")** và ID **SKU-RED-01**, địa chỉ logic của entity là gì?
4. Điều gì xảy ra nếu mỗi service tự tạo một MapKeyValueAdapter mới?
5. Vì sao Map adapter không phù hợp nếu dữ liệu phải tồn tại sau khi ứng dụng restart?

**Gợi ý trả lời:** template cung cấp API và điều phối thao tác, adapter thực thi lưu trữ; singleton bean được chia sẻ trong cùng context; địa chỉ là cặp keyspace và ID; mỗi adapter có vùng Map riêng; dữ liệu trong bộ nhớ tiến trình không tự được ghi bền vững.

## Kết luận

Để kết nối Spring Data KeyValue với Map, khai báo một MapKeyValueAdapter bean rồi tạo KeyValueTemplate từ adapter đó. Công bố template qua KeyValueOperations để service nhận bằng dependency injection. Entity cung cấp keyspace và ID qua metadata; template dùng thông tin này để ủy quyền thao tác tới adapter. Cấu hình Spring bean giúp các thành phần trong cùng application context dùng chung vùng Map, còn vòng đời trong bộ nhớ quyết định dữ liệu chỉ tồn tại trong tiến trình hiện tại.

