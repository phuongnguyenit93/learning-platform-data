# Lưu tham chiếu đối tượng và hệ quả khi thay đổi đối tượng đã đọc

Khi sử dụng adapter Map của Spring Data KeyValue, cần hiểu rằng dữ liệu trong Map có thể được giữ dưới dạng **tham chiếu tới đối tượng Java**. Nếu ứng dụng đọc một đối tượng rồi thay đổi trực tiếp các thuộc tính của chính đối tượng đó, thay đổi có thể được nhìn thấy ở lần đọc tiếp theo ngay cả khi chưa gọi lại `update` hoặc `save`. Nguyên nhân là biến nhận kết quả đọc có thể đang trỏ tới cùng một object mà Map đang giữ.

Hành vi này khác với cách nhiều người hình dung về một thao tác đọc từ database: đọc ra một bản sao độc lập, sửa bản sao rồi phải gửi lệnh cập nhật để ghi thay đổi trở lại. Với Map adapter, không nên mặc định mỗi lần đọc tạo ra một snapshot mới. Bài này giải thích tham chiếu, aliasing, hệ quả khi sửa object đã đọc và cách viết mã an toàn hơn khi chuyển sang backend có cơ chế copy hoặc serialization.

## 1. Object và reference trong Java

Trong Java, biến kiểu tham chiếu không chứa toàn bộ object; nó giữ một tham chiếu tới object được cấp phát trong bộ nhớ. Khi gán một biến tham chiếu cho biến khác, thông thường Java sao chép giá trị tham chiếu, không tự nhân bản object.

Ví dụ:

```java
Product first = new Product("p-42", "Coffee", 5);
Product second = first;

second.setQuantity(8);

System.out.println(first.getQuantity()); // 8
System.out.println(first == second);     // true
```

`first` và `second` cùng tham chiếu một object. Sửa object thông qua `second` cũng làm giá trị quan sát được qua `first` thay đổi. Đây là nền tảng để hiểu cách Map lưu object reference.

Một `Map<K, V>` lưu key và value. Với value là object Java, Map có thể giữ tham chiếu tới object đó. Việc gọi `put(key, object)` không tự động tạo một bản sao sâu của object. Nếu sau đó một biến khác vẫn tham chiếu tới object ấy, cả hai phía cùng quan sát trạng thái hiện tại của object.

## 2. Map adapter và aliasing

Với `MapKeyValueAdapter`, có thể hình dung thao tác lưu một entity theo mô hình sau:

```text
Product object P
       ^
       |
       +-------------------- biến product trong ứng dụng
       |
       +-------------------- value tại (products, p-42) trong Map
```

Nếu adapter giữ trực tiếp object reference, hai đường tham chiếu cùng dẫn tới object P. Khi ứng dụng sửa P, Map vẫn đang trỏ tới P nên lần đọc sau có thể thấy trạng thái mới.

Điều này được gọi là *aliasing*: nhiều biến hoặc thành phần cùng tham chiếu một object có thể thay đổi. Aliasing không phải lỗi của Java hay của Map; đó là hệ quả tự nhiên của mô hình tham chiếu. Vấn đề xuất hiện khi lập trình viên giả định mỗi lần đọc là một bản sao độc lập.

## 3. Ví dụ entity và repository

Xét entity `Product` được ánh xạ vào keyspace `products`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;

    public Product(String id, String name, int quantity) {
        this.id = id;
        this.name = name;
        this.quantity = quantity;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public int getQuantity() { return quantity; }
    public void setName(String name) { this.name = name; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
}
```

Repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Giả sử repository đang dùng hạ tầng Map adapter. Ứng dụng lưu sản phẩm rồi đọc lại:

```java
Product created = new Product("p-42", "Coffee", 5);
repository.save(created);

Product loaded = repository.findById("p-42").orElseThrow();
```

Ở bước này, `created` và `loaded` có thể cùng trỏ tới object được Map giữ. Với đường truy cập trực tiếp của Map adapter, không có thao tác serialize rồi deserialize để tạo một object độc lập cho mỗi lần đọc.

## 4. Thay đổi đối tượng đã đọc mà chưa gọi update

Xét đoạn mã:

```java
Product loaded = repository.findById("p-42").orElseThrow();

loaded.setQuantity(8);

Product loadedAgain = repository.findById("p-42").orElseThrow();
System.out.println(loadedAgain.getQuantity());
```

Với Map adapter giữ cùng object reference, kết quả đọc lại có thể là `8` dù đoạn mã không gọi `repository.save(loaded)` sau khi sửa. Lý do là `loaded` đang tham chiếu tới chính object mà Map đang giữ; lệnh setter thay đổi object tại chỗ.

Điều cần phân biệt:

- **Thay đổi object:** setter sửa trạng thái của object đang tồn tại trong bộ nhớ.
- **Ghi lại qua repository/template:** ứng dụng gọi API lưu trữ để adapter thực hiện thao tác ghi theo hợp đồng của nó.
- **Ghi bền vững:** dữ liệu được backend lưu qua ranh giới tiến trình hoặc xuống hệ thống lưu trữ bền vững.

Ba việc này không đồng nghĩa. Với Map adapter, thay đổi object có thể làm giá trị đọc được thay đổi ngay trong bộ nhớ; điều đó không chứng minh một lệnh cập nhật đã được gửi, cũng không có nghĩa dữ liệu đã được ghi bền vững.

### 4.1. Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Repo as Repository
    participant Map as Map adapter
    App->>Repo: save(product)
    Repo->>Map: put(keyspace, id, object)
    Map-->>Repo: hoàn tất lưu trong bộ nhớ
    App->>Repo: findById(id)
    Repo->>Map: get(keyspace, id)
    Map-->>Repo: object reference
    Repo-->>App: loaded
    App->>App: loaded.setQuantity(8)
    Note over App,Map: Object được tham chiếu chung đã thay đổi
    App->>Repo: findById(id) lần nữa
    Repo->>Map: get(keyspace, id)
    Map-->>Repo: cùng object đã được sửa
    Repo-->>App: quantity = 8
```

Sơ đồ mô tả hành vi tham chiếu của Map adapter. Khi dùng backend khác, adapter có thể chuyển đổi hoặc sao chép dữ liệu nên kết quả quan sát được có thể khác.

## 5. Tham chiếu lồng nhau cũng có thể bị chia sẻ

Aliasing không chỉ xảy ra ở object gốc. Nếu entity chứa một collection hoặc object mutable khác, tham chiếu tới cấu trúc con cũng có thể được chia sẻ.

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private java.util.List<String> tags;

    // Constructor, getter và setter được lược bỏ.
}
```

Giả sử `loaded.getTags()` trả về chính list đang nằm trong object được Map giữ:

```java
Product loaded = repository.findById("p-42").orElseThrow();
loaded.getTags().add("featured");
```

Việc thêm tag làm thay đổi list tại chỗ. Nếu list đó vẫn là object con mà entity đang tham chiếu và Map đang giữ entity đó, lần đọc tiếp theo có thể thấy tag mới.

Điều này cũng có nghĩa một phép *shallow copy* chưa chắc đã cô lập được dữ liệu. Tạo object Product mới nhưng dùng lại cùng list `tags` vẫn khiến hai Product chia sẻ list. Muốn tạo snapshot độc lập, phải sao chép các thành phần mutable cần cô lập, không chỉ sao chép tham chiếu ở lớp ngoài.

## 6. Vì sao không nên dựa vào hành vi này trong logic nghiệp vụ?

Việc sửa object đã đọc và thấy dữ liệu thay đổi ngay có thể tiện trong một ví dụ nhỏ, nhưng tạo ra nhiều rủi ro khi ứng dụng phát triển:

- **Thay đổi ngoài ý muốn:** một service sửa object và service khác đọc thấy thay đổi dù không có lệnh lưu rõ ràng.
- **Khó rollback:** nếu thao tác nghiệp vụ thất bại sau khi sửa object, Map có thể đã phản ánh trạng thái mới; chỉ bỏ biến local không khôi phục trạng thái cũ.
- **Khó kiểm soát ranh giới ghi:** người đọc mã không biết điểm nào thực sự thay đổi dữ liệu được chia sẻ.
- **Test phụ thuộc thứ tự:** một test thay đổi object có thể làm test khác quan sát trạng thái đã bị biến đổi nếu cùng store được tái sử dụng.
- **Khác biệt giữa adapter:** backend khác có thể trả về bản sao hoặc object được deserialize mới, khiến mã dựa trên aliasing không còn hoạt động như trước.
- **Đồng thời:** nhiều luồng có thể cùng sửa một object mà không có quy tắc đồng bộ hoặc kiểm soát xung đột.

Vì vậy, hãy xem việc Map giữ object reference là đặc tính cần hiểu để dự đoán hành vi, không phải cơ chế cập nhật ngầm mà logic nghiệp vụ nên phụ thuộc.

## 7. Gọi save/update tường minh

Trong mã ứng dụng, nên biểu đạt rõ ý định lưu thay đổi bằng repository hoặc template:

```java
Product product = repository.findById("p-42").orElseThrow();
product.setQuantity(8);

repository.save(product);
```

Với `KeyValueOperations`, có thể sử dụng thao tác cập nhật phù hợp khi entry đã tồn tại:

```java
Product product = operations.findById("p-42", Product.class);
product.setQuantity(8);

operations.update(product);
```

Lệnh ghi tường minh giúp mã dễ đọc và dễ chuyển sang adapter khác. Nó tạo ra một điểm rõ ràng trong luồng nghiệp vụ nơi ứng dụng yêu cầu persistence layer thực hiện thao tác ghi.

Tuy nhiên, với Map adapter đang giữ cùng reference, việc gọi `save` hoặc `update` sau khi setter đã chạy có thể chỉ ghi lại object đã được Map nhìn thấy trước đó. Lệnh này không tự tạo ra transaction, snapshot hay bảo đảm lưu bền vững. Giá trị của nó nằm ở việc giữ đúng hợp đồng truy cập dữ liệu và giúp mã không phụ thuộc vào chi tiết aliasing của Map.

## 8. Cách tạo snapshot hoặc bản sao độc lập

Nếu cần thay đổi dữ liệu mà không làm thay đổi object đang được Map giữ, hãy tạo một bản sao độc lập trước khi sửa. Ví dụ:

```java
Product current = repository.findById("p-42").orElseThrow();

Product candidate = new Product(
        current.getId(),
        current.getName(),
        current.getQuantity()
);

candidate.setQuantity(8);

// Chỉ yêu cầu lưu candidate sau khi đã kiểm tra nghiệp vụ.
repository.save(candidate);
```

Ví dụ trên tạo một Product mới với các trường đơn giản. Với entity phức tạp, hãy sao chép cả những object mutable lồng nhau cần cô lập. Có thể dùng constructor sao chép, factory method hoặc mapper được kiểm soát; tránh dùng serialization tổng quát chỉ để tạo bản sao nếu không cần thiết.

Một hướng khác là dùng object bất biến (immutable): thay vì sửa trường trên object hiện tại, tạo instance mới đại diện cho trạng thái mới. Object bất biến giảm nguy cơ aliasing làm thay đổi trạng thái từ nhiều nơi, dù vẫn cần quy trình ghi rõ ràng và backend phù hợp.

## 9. So sánh Map adapter với backend có copy hoặc serialization

Các backend không nhất thiết có cùng semantics về object identity:

| Đặc điểm | Map adapter giữ object reference | Backend chuyển đổi/serialize dữ liệu |
|---|---|---|
| Giá trị được lưu | Có thể là tham chiếu tới object Java | Thường là dạng dữ liệu đã chuyển đổi hoặc serialized |
| Đọc lại | Có thể trả về cùng object reference | Thường tạo object mới từ dữ liệu lưu trữ |
| Sửa object đã đọc | Có thể làm trạng thái trong Map thay đổi ngay | Thường chỉ sửa bản object trong ứng dụng cho tới khi ghi lại |
| Cô lập thay đổi | Cần tự tạo bản sao nếu muốn snapshot | Có thể được backend/adapter cung cấp qua conversion, nhưng cần xác minh |
| Độ bền | Dữ liệu trong bộ nhớ tiến trình | Tùy backend và cấu hình persistence |

Không nên suy luận rằng mọi backend từ xa đều luôn trả về bản sao sâu hoặc mọi Map adapter đều có hành vi giống hệt nhau ở mọi phiên bản. Hãy kiểm tra adapter cụ thể, converter và đường đi dữ liệu thực tế. Bảng này mô tả hai kiểu semantics phổ biến để bạn biết cần xác minh điều gì.

## 10. Tham chiếu đối tượng và đồng thời

Giả sử hai request cùng đọc sản phẩm `p-42`. Nếu cả hai nhận cùng object reference, request A tăng `quantity`, còn request B đồng thời đặt `quantity` về một giá trị khác. Kết quả cuối phụ thuộc thứ tự thao tác và cách các trường được cập nhật.

Ngay cả khi cấu trúc Map bảo vệ các thao tác truy cập key/value, điều đó không tự làm cho object value trở nên thread-safe. Map có thể bảo vệ thao tác `get` hoặc `put`, nhưng setter trên object và thay đổi collection bên trong là các thao tác riêng.

Để giảm rủi ro:

- Hạn chế chia sẻ object mutable giữa nhiều luồng.
- Ưu tiên object bất biến hoặc tạo bản sao khi đọc nếu cần cô lập.
- Dùng cơ chế đồng bộ hoặc khóa theo ID khi có cập nhật đồng thời, nếu phù hợp với kiến trúc.
- Thiết kế thao tác cập nhật có kiểm tra phiên bản hoặc optimistic locking nếu backend hỗ trợ.
- Không xem Map adapter là bằng chứng rằng một quy trình read-modify-write an toàn nguyên tử.

Với nhiều instance ứng dụng, mỗi instance còn có thể có Map riêng trong bộ nhớ; khi đó không có một trạng thái chung được đồng bộ giữa các tiến trình.

## 11. Kiểm thử hành vi tham chiếu

Một test nhỏ giúp quan sát sự khác nhau giữa cùng reference và bản sao:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;

class ProductReferenceTest {

    @Test
    void mutationOfLoadedObjectIsVisibleThroughMapAdapter() {
        Product created = new Product("p-42", "Coffee", 5);
        repository.save(created);

        Product loaded = repository.findById("p-42").orElseThrow();
        loaded.setQuantity(8);

        Product reread = repository.findById("p-42").orElseThrow();

        assertSame(loaded, reread);
        assertEquals(8, reread.getQuantity());
    }
}
```

Đây là test minh họa cho cấu hình Map adapter lưu trực tiếp object reference. `repository` cần được inject hoặc khởi tạo trong test với cùng context và cùng adapter; không tạo một adapter mới giữa lần lưu và lần đọc. Nếu test với backend khác, không nên giữ `assertSame` làm kỳ vọng chung; thay vào đó kiểm tra semantics được backend cam kết.

Hãy bổ sung các trường hợp:

1. Sửa object sau khi đọc nhưng không gọi `save`, rồi đọc lại.
2. Tạo một bản sao mới, sửa bản sao nhưng chưa ghi, rồi kiểm tra object đang lưu có bị ảnh hưởng không.
3. Sao chép entity nhưng cố ý chia sẻ một list mutable, rồi sửa list để quan sát aliasing lồng nhau.
4. Gọi `save` sau khi sửa và xác nhận mã thể hiện rõ điểm ghi.
5. Chạy test độc lập với context mới để tránh trạng thái từ test trước ảnh hưởng kết quả.

## 12. Những nhầm lẫn thường gặp

**Cho rằng `findById` luôn trả về bản sao.** Với Map adapter giữ object reference, kết quả đọc có thể là chính object đã lưu. Không được mặc định có snapshot độc lập.

**Cho rằng thay đổi chỉ có hiệu lực sau `save`.** Nếu object được chia sẻ tham chiếu, setter có thể thay đổi trạng thái mà lần đọc sau quan sát được trước khi gọi `save`.

**Cho rằng gọi `update` đồng nghĩa đã ghi bền vững.** `update` là thao tác của abstraction. Với Map adapter, dữ liệu vẫn nằm trong bộ nhớ và có thể mất khi tiến trình kết thúc.

**Cho rằng shallow copy đủ để cô lập mọi thay đổi.** Collection và object mutable lồng nhau có thể vẫn được chia sẻ giữa bản gốc và bản sao.

**Cho rằng Map thread-safe đồng nghĩa value thread-safe.** An toàn của cấu trúc Map không tự bảo vệ các trường và object con bên trong value.

**Cho rằng backend nào cũng có cùng object identity.** Adapter có thể chuyển đổi hoặc serialize dữ liệu; cần kiểm tra semantics thực tế trước khi dựa vào reference equality.

## 13. Bài tập thực hành và checklist

**Bài 1 — Quan sát aliasing:** lưu một `Product`, đọc lại, thay đổi `quantity` rồi đọc lần nữa mà không gọi `save`. Ghi lại kết quả và giải thích bằng sơ đồ tham chiếu.

**Bài 2 — So sánh bản sao:** tạo một Product mới từ dữ liệu của object đã đọc. Thay đổi bản sao và xác định object trong Map có bị ảnh hưởng hay không.

**Bài 3 — Tham chiếu lồng nhau:** thêm `List<String> tags` vào Product. So sánh shallow copy và deep copy bằng cách thay đổi phần tử trong list.

**Bài 4 — Ranh giới ghi:** viết service đọc Product, tạo trạng thái candidate, kiểm tra điều kiện nghiệp vụ rồi gọi `save`. Đảm bảo không làm thay đổi object đang lưu trước khi điều kiện được chấp nhận.

**Bài 5 — Adapter khác:** chạy cùng bài kiểm thử trên một backend có conversion hoặc serialization. So sánh object identity, thay đổi chưa ghi và hành vi đọc lại.

- [ ] Tôi giải thích được object reference và aliasing trong Java.
- [ ] Tôi hiểu Map adapter có thể giữ trực tiếp tham chiếu tới object đã lưu.
- [ ] Tôi dự đoán được hệ quả khi sửa object vừa đọc mà chưa gọi `update`.
- [ ] Tôi phân biệt thay đổi object, thao tác ghi và độ bền dữ liệu.
- [ ] Tôi biết tham chiếu mutable lồng nhau cũng có thể bị chia sẻ.
- [ ] Tôi tạo được snapshot độc lập hoặc dùng object bất biến khi cần.
- [ ] Tôi không suy luận thread safety của value từ thread safety của Map.
- [ ] Tôi kiểm tra lại semantics khi chuyển sang adapter/backend khác.

Khi làm việc với Map storage, hãy luôn tự hỏi biến đang cầm là một snapshot hay là tham chiếu tới object đang được lưu. Với Map adapter giữ object reference, sửa object đã đọc có thể làm thay đổi trạng thái mà lần đọc tiếp theo nhìn thấy ngay trong bộ nhớ. Việc tạo bản sao, dùng object bất biến và gọi thao tác ghi tường minh giúp ranh giới thay đổi rõ ràng hơn, đồng thời làm ứng dụng ít phụ thuộc vào chi tiết triển khai của adapter.
