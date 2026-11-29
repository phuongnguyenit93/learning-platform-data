# Ảnh hưởng số lượng entity, keyspace và kích thước đối tượng

Với Spring Data KeyValue dùng Map adapter, dữ liệu được giữ trong heap của JVM. Mức tiêu thụ bộ nhớ không chỉ phụ thuộc số entity mà còn phụ thuộc số keyspace, kiểu ID, cấu trúc Map, kích thước object graph mà mỗi entity tham chiếu tới và các cấu trúc tạm thời phát sinh khi truy vấn. Một keyspace có nhiều entity nhỏ có đặc tính bộ nhớ khác với nhiều keyspace chỉ chứa vài entity, và cả hai khác với một số ít entity nhưng mỗi entity giữ một collection hoặc mảng dữ liệu rất lớn.

Để dự đoán và kiểm soát bộ nhớ, cần nhìn vào toàn bộ dữ liệu được giữ lại từ store, thay vì chỉ đếm số bản ghi. Bài học này tập trung vào Map-backed storage của Spring Data KeyValue, đồng thời chỉ ra những điểm cần đo lại khi đổi sang adapter khác.

## 1. Mô hình bộ nhớ của Map adapter

MapKeyValueAdapter tổ chức dữ liệu theo keyspace. Có thể hình dung store ở dạng:

~~~text
Map<String, Map<Object, Object>>
    |
    +-- "products"  -> Map<ID, Product>
    |                    +-- "P-100" -> Product object
    |                    +-- "P-200" -> Product object
    |
    +-- "customers" -> Map<ID, Customer>
                         +-- "C-100" -> Customer object
                         +-- "C-200" -> Customer object
~~~

Map ngoài ánh xạ tên keyspace tới Map bên trong. Map bên trong ánh xạ ID tới object. Vì vậy, mỗi bản ghi được định vị bằng cặp (keyspace, id).

Với Map adapter, giá trị thường được giữ dưới dạng object reference trong bộ nhớ của tiến trình. Adapter không mặc định tuần tự hóa entity thành bytes rồi ghi ra đĩa. Khi Map giữ tham chiếu tới Product, JVM cũng phải giữ các object mà Product còn tham chiếu và vẫn có thể truy cập được từ root đó.

Có thể mô hình hóa tổng bộ nhớ được giữ lại như sau:

~~~text
Heap được giữ bởi Map store
  = cấu trúc adapter và store
  + cấu trúc Map cho từng keyspace
  + chi phí entry và khóa ID
  + object gốc của mỗi entity
  + object graph mà entity tham chiếu
  + các cấu trúc phụ trợ còn được giữ tham chiếu
~~~

Đây là mô hình tư duy, không phải công thức byte chính xác. Kích thước thật phụ thuộc JVM, phiên bản, cấu hình object layout, loại Map, kiểu ID và cấu trúc object graph.

## 2. Số lượng entity ảnh hưởng đến bộ nhớ như thế nào?

Mỗi entity được lưu tạo thêm ít nhất một entry trong Map của keyspace. Entry cần giữ khóa ID, tham chiếu tới giá trị và thông tin quản lý nội bộ của Map. Bản thân entity cùng object graph của nó cũng chiếm heap.

Khi số entity tăng:

- Số entry trong Map tăng.
- Số khóa ID và object entity được giữ lại tăng.
- Các Map có thể phải tăng dung lượng bảng nội bộ khi vượt ngưỡng tải.
- Garbage Collector phải theo dõi và quét một tập object lớn hơn.
- Các thao tác duyệt, lọc và sắp xếp thường phải xử lý nhiều phần tử hơn.

Ví dụ, 10.000 sản phẩm có cấu trúc đơn giản có thể dùng ít bộ nhớ hơn 1.000 sản phẩm nếu mỗi sản phẩm chứa hàng nghìn ảnh dưới dạng byte[]. Số entity chỉ là một phần của bài toán.

### Ví dụ entity gọn

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private String imageUrl;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price, String imageUrl) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.imageUrl = imageUrl;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getImageUrl() {
        return imageUrl;
    }
}
~~~

Entity trên giữ thông tin mô tả và một URL ảnh. Nếu ứng dụng lưu dữ liệu ảnh nhị phân lớn trực tiếp vào từng Product, bộ nhớ tăng theo kích thước của các mảng byte được giữ lại, không chỉ theo số lượng sản phẩm.

### Cùng số entity nhưng dung lượng khác nhau

| Tập dữ liệu | Số entity | Nội dung mỗi entity | Hệ quả |
|---|---:|---|---|
| A | 10.000 | ID, tên, giá, URL | Object graph tương đối nhỏ |
| B | 10.000 | Thêm mô tả dài và nhiều tag | Mỗi entity giữ thêm String và collection |
| C | 10.000 | Mỗi entity giữ ảnh nhị phân 500 KB | Mảng byte làm dung lượng tăng rất mạnh |
| D | 1.000 | Mỗi entity giữ lịch sử gồm hàng nghìn object | Ít root entity nhưng object graph lớn |

Không thể kết luận tập nào dùng bao nhiêu MB chỉ từ bảng này. Cần đo trên đúng JDK, cấu hình JVM và dữ liệu đại diện.

## 3. Chi phí của keyspace

Keyspace là một nhóm dữ liệu logic. Trong Map adapter, mỗi keyspace có Map riêng để chứa các entry của nhóm đó. Vì vậy, ngoài chi phí entity, mỗi keyspace còn có chi phí cho:

- Tên keyspace và object String đại diện tên đó.
- Entry của Map ngoài.
- Map bên trong và cấu trúc bảng của nó.
- Metadata hoặc wrapper do implementation store sử dụng.

Một keyspace có rất ít entity vẫn có chi phí cố định cho Map và entry tương ứng. Khi tạo ra rất nhiều keyspace nhỏ, phần overhead cấu trúc có thể trở nên đáng kể so với dữ liệu thực tế.

Ví dụ:

~~~text
Thiết kế A: một keyspace cho một tập dữ liệu
products -> Map có 100.000 entity

Thiết kế B: một keyspace cho từng nhóm nhỏ
products-0001 -> Map có 10 entity
products-0002 -> Map có 10 entity
...
products-10000 -> Map có 10 entity
~~~

Hai thiết kế có cùng tổng số entity, nhưng thiết kế B tạo thêm nhiều Map và entry ở cấp keyspace. Không nên tạo keyspace theo từng entity hoặc từng request nếu không có lý do phân vùng rõ ràng.

Keyspace cũng không tự tạo ra một vùng heap độc lập. Tất cả Map và object vẫn thuộc heap của JVM. Chia dữ liệu thành nhiều keyspace giúp phân nhóm và định vị logic; nó không thay thế giới hạn bộ nhớ, cô lập tiến trình hay cơ chế quota.

### Số lượng keyspace và số lượng entity là hai biến khác nhau

| Mô hình | Số keyspace | Tổng entity | Đặc điểm |
|---|---:|---:|---|
| Một vùng lớn | 1 | 50.000 | Ít Map bên trong, nhiều entry trong một Map |
| Một vài nhóm | 10 | 50.000 | Có thêm overhead Map nhưng dễ chia nhóm logic |
| Rất nhiều nhóm nhỏ | 5.000 | 50.000 | Nhiều Map nhỏ và nhiều entry ở Map ngoài |
| Nhiều vùng rỗng | 5.000 | 0 | Có thể vẫn giữ overhead nếu các keyspace đã được tạo và lưu lại |

Map adapter hoặc KeySpaceStore cụ thể có thể tạo Map theo cách lazy, tức chỉ tạo khi keyspace được truy cập lần đầu. Vì vậy, số keyspace đã khai báo trong code không nhất thiết bằng số Map đang tồn tại. Hãy phân biệt keyspace được định nghĩa, keyspace đã được truy cập và keyspace đang có dữ liệu.

## 4. Kích thước entity và object graph

Khi đánh giá kích thước entity, không chỉ nhìn vào các field khai báo trực tiếp. Một entity có thể tham chiếu tới object khác, collection, array hoặc một đồ thị object nhiều cấp.

~~~text
Product
├── id: String
├── name: String
├── price: BigDecimal
├── tags: List<String>
│   ├── String
│   ├── String
│   └── ...
└── details: ProductDetails
    ├── description: String
    ├── specifications: Map<String, String>
    └── history: List<PriceChange>
        ├── PriceChange
        ├── PriceChange
        └── ...
~~~

Khi Map giữ Product, object graph có thể bao gồm:

- Object Product.
- Các object String được tham chiếu.
- Object BigDecimal và các thành phần số của nó.
- Object collection cùng backing array hoặc node nội bộ.
- Từng phần tử trong collection.
- Các object lồng nhau và các object mà chúng tiếp tục tham chiếu.

Vì vậy, field kiểu List<PriceChange> có thể chiếm nhiều bộ nhớ hơn nhiều field scalar cộng lại. Một collection lớn cũng làm tăng chi phí duyệt và xử lý, ngoài dung lượng lưu giữ.

### Mảng và payload lớn

Không nên giữ payload lớn như ảnh, video, file PDF hoặc nội dung nhị phân trong mỗi entity Map nếu ứng dụng chỉ cần tra cứu metadata. Có thể lưu payload ở object storage hoặc một hệ thống lưu trữ phù hợp, rồi giữ định danh hoặc URI trong entity:

~~~java
public class Product {

    @Id
    private String id;

    private String name;
    private String imageObjectKey;
}
~~~

Entity chỉ giữ imageObjectKey; service dùng một thành phần lưu trữ riêng để tải nội dung khi thật sự cần. Cách này giúp Map store giữ dữ liệu mô tả nhỏ hơn và tránh giữ các mảng byte lớn trong heap.

## 5. Object reference và dữ liệu dùng chung

Map adapter giữ object reference, nên không thể cộng kích thước object graph của từng entity một cách máy móc nếu nhiều entity cùng tham chiếu một object.

Ví dụ hai sản phẩm có thể cùng tham chiếu một object Category:

~~~text
Map products
├── P-100 -> Product ──┐
└── P-200 -> Product ──┤
                      v
                  Category
                  "Accessories"
~~~

Trong heap, Category chỉ là một object nếu cả hai field cùng trỏ tới đúng instance đó. Nếu mỗi sản phẩm tạo một bản sao Category riêng, bộ nhớ tăng theo số bản sao.

Ngược lại, một object dùng chung có thể giữ lại nhiều dữ liệu ngoài dự kiến. Nếu Product tham chiếu tới một ApplicationContext, cache lớn hoặc một service object, cả đồ thị mà object đó giữ có thể tiếp tục sống. Tránh đưa các thành phần hạ tầng hoặc object graph lớn không cần thiết vào entity.

### Thay đổi object sau khi lưu

Với Map adapter, nếu Map giữ cùng tham chiếu tới entity, thay đổi field trên instance đó có thể được nhìn thấy khi đọc lại mà không có lời gọi save mới:

~~~java
Product product = new Product(
        "P-100",
        "Keyboard",
        new BigDecimal("1200000"),
        "https://cdn.example.com/p-100.png"
);

operations.insert(product);

// Nếu adapter giữ cùng object reference, giá trị mới có thể
// được quan sát qua lần đọc tiếp theo.
product.setName("Mechanical Keyboard");
~~~

Đây là hành vi gắn với Map-backed object reference, không phải cam kết chung của mọi adapter KeyValue. Adapter có serialization hoặc copy object có thể có semantics khác.

## 6. Chi phí của khóa ID và cấu trúc Map

ID cũng chiếm bộ nhớ. Một ID kiểu String cần object String và phần dữ liệu ký tự/byte tương ứng; một ID kiểu UUID hoặc số có object layout khác. Ngoài ID, Map cần giữ entry và tham chiếu tới giá trị.

Với Map dựa trên hash, dung lượng bảng nội bộ thường tăng theo số entry và ngưỡng tải. Khi Map mở rộng, nó có thể cấp phát bảng mới và phân bố lại entry. Trong quá trình resize, có thể tồn tại các cấp phát tạm thời làm heap sử dụng tăng trước khi GC thu hồi cấu trúc cũ.

Các điểm cần nhớ:

- ID ngắn không loại bỏ chi phí object và entry.
- Nhiều ID dài tạo thêm bộ nhớ cho các object khóa.
- Object ID tùy chỉnh cần equals và hashCode ổn định.
- Hash collision có thể ảnh hưởng hiệu năng truy cập.
- Xóa entry không nhất thiết làm bảng Map co lại ngay.
- Chi tiết dung lượng bảng phụ thuộc implementation Map và JDK.

Không nên giả định mọi adapter đều dùng cùng một kiểu Map. MapKeyValueAdapter có thể nhận Map hoặc KeySpaceStore tùy chỉnh; do đó, số byte overhead và đặc tính resize cần được đo trên cấu hình thực tế.

## 7. Cách xóa dữ liệu ảnh hưởng tới heap

Khi xóa một entry khỏi Map, adapter bỏ tham chiếu từ store tới object đó. Object và object graph của nó chỉ đủ điều kiện để Garbage Collector thu hồi nếu không còn tham chiếu nào khác từ root đang sống.

Ví dụ, xóa khỏi repository nhưng vẫn giữ object trong một cache hoặc collection static thì dữ liệu vẫn còn trong heap:

~~~java
Product product = products.findById("P-100").orElseThrow();

products.deleteById("P-100");

// Biến product vẫn tham chiếu tới object.
// Object chưa thể được thu hồi cho tới khi tham chiếu này không còn sống.
~~~

Ngoài ra, một Map có thể giữ lại bảng nội bộ đã mở rộng ngay cả khi nhiều entry bị xóa. Vì thế, số entity hiện tại giảm không có nghĩa heap đã lập tức giảm tương ứng. JVM cũng có thể giữ heap đã cấp phát để tái sử dụng thay vì trả ngay bộ nhớ cho hệ điều hành.

Khi dọn dữ liệu:

1. Xác định đúng keyspace và phạm vi cần xóa.
2. Xóa entry qua repository/template hoặc API quản trị đã thiết kế.
3. Giải phóng các collection, cache hoặc tham chiếu ứng dụng không còn cần thiết.
4. Theo dõi heap sau khi GC có cơ hội chạy.
5. Kiểm tra Map/store có giữ cấu trúc lớn hoặc keyspace rỗng lâu dài hay không.

Không dùng System.gc() như một cách bảo đảm giải phóng bộ nhớ. Đây chỉ là gợi ý cho JVM và không chứng minh object đã được thu hồi.

## 8. Số lượng keyspace ảnh hưởng tới vận hành ra sao?

Keyspace không chỉ tạo overhead bộ nhớ. Nó còn ảnh hưởng tới cách ứng dụng quản lý dữ liệu:

- Nhiều keyspace cần nhiều Map và metadata hơn.
- Một thao tác findAll hoặc count thường làm việc trong keyspace của entity tương ứng.
- Một keyspace quá lớn làm tăng lượng dữ liệu cần duyệt khi query theo thuộc tính.
- Việc xóa toàn bộ một keyspace có thể giải phóng nhiều object graph nếu không còn tham chiếu khác.
- Tạo keyspace động liên tục có thể làm store giữ lại nhiều Map nhỏ nếu không có chính sách dọn.

Không nên tạo keyspace cho từng user, session hoặc request một cách tùy tiện. Nếu cần phân vùng dữ liệu, hãy so sánh chi phí Map bổ sung với lợi ích quản lý và phạm vi truy cập. Với dữ liệu có vòng đời ngắn, cần có chính sách hết hạn và xóa keyspace rõ ràng; Map adapter cơ bản không nên được mặc định là tự có TTL.

## 9. Tác động tới truy vấn, sorting và phân trang

Tra cứu trực tiếp bằng ID thường có thể dùng khóa Map và có thời gian truy cập trung bình gần hằng số với hash map phù hợp. Truy vấn theo thuộc tính như name, status hoặc nested property thường phải đánh giá nhiều entity trong keyspace nếu không có index riêng.

Khi số entity trong keyspace tăng:

- find(query, keyspace) có thể phải duyệt nhiều object hơn.
- count(query, keyspace) có thể phải đánh giá điều kiện trên nhiều object.
- exists(query, keyspace) có thể dừng khi tìm được kết quả đầu tiên, nhưng trường hợp không có kết quả có thể phải xét toàn bộ tập.
- Sorting có thể cần xử lý toàn bộ tập kết quả và thường có chi phí cỡ O(n log n) phép so sánh.
- Paging không đảm bảo chỉ đọc hoặc sắp xếp đúng số phần tử của một trang; adapter có thể phải xử lý tập lớn trước khi cắt trang.

Một entity lớn làm tăng chi phí giữ dữ liệu và có thể làm property access, so sánh hoặc copy kết quả đắt hơn. Một keyspace có nhiều entity nhỏ có thể nhẹ hơn về object graph nhưng vẫn tốn CPU khi query quét toàn bộ.

Nếu ứng dụng cần truy vấn thường xuyên trên hàng trăm nghìn hoặc hàng triệu bản ghi, cần đánh giá adapter có index hoặc khả năng lọc/sort ở backend thay vì giả định Map adapter sẽ đáp ứng tốt.

## 10. Ước lượng bộ nhớ trước khi triển khai

Không có một con số byte cố định cho một entity Java. Kích thước phụ thuộc vào:

- JDK và object layout (compressed oops, alignment, header).
- Kiểu field: primitive, wrapper, String, array hay collection.
- Kích thước và số lượng phần tử trong collection.
- Độ sâu object graph và object được chia sẻ.
- Kiểu Map, số entry và dung lượng bảng.
- Số lượng keyspace và tên keyspace.
- Các tham chiếu phụ do ứng dụng giữ ngoài Map adapter.

Có thể dùng mô hình gần đúng để lập kế hoạch:

~~~text
Tổng heap tăng thêm
  ≈ số keyspace × overhead mỗi keyspace
  + số entity × overhead entry/ID/entity
  + tổng kích thước object graph còn được giữ
  + bộ nhớ tạm cho query, sort và resize
~~~

Mô hình này hữu ích để xác định biến nào cần đo, nhưng không dùng để tính capacity cuối cùng bằng cách lấy một kích thước object nhân với số lượng entity. Cần đo trên dữ liệu có phân bố kích thước tương tự môi trường thực.

### So sánh hai chiến lược mô hình

| Chiến lược | Nội dung trong Map entity | Ưu điểm | Chi phí cần theo dõi |
|---|---|---|---|
| Entity đầy đủ | Metadata, mô tả dài, tags, lịch sử, payload | Đọc một lần có nhiều dữ liệu | Object graph lớn, GC và query nặng |
| Entity gọn | ID, trạng thái, metadata chính, reference tới payload | Heap nhỏ hơn, query nhẹ hơn | Có thể cần đọc thêm từ store khác |

Không phải lúc nào cũng nên tách mọi field thành một kho riêng. Hãy cân bằng giữa bộ nhớ, số lần truy cập, tính nhất quán và độ phức tạp vận hành.

## 11. Đo heap trong ứng dụng

Một phép đo đơn giản có thể đọc heap đã dùng trước và sau khi nạp dữ liệu:

~~~java
public final class HeapUsage {

    private HeapUsage() {
    }

    public static long usedHeapBytes() {
        Runtime runtime = Runtime.getRuntime();
        return runtime.totalMemory() - runtime.freeMemory();
    }
}
~~~

Ví dụ đo trong một bài thử:

~~~java
long before = HeapUsage.usedHeapBytes();

for (int i = 0; i < 10_000; i++) {
    String id = "P-" + i;
    products.save(new Product(
            id,
            "Product " + i,
            new BigDecimal("125000"),
            "https://cdn.example.com/" + id + ".png"
    ));
}

long after = HeapUsage.usedHeapBytes();
long delta = after - before;

System.out.printf("Heap delta: %,d bytes%n", delta);
~~~

Đây chỉ là phép đo thô. Heap có thể thay đổi vì JIT, class loading, log buffer, cache, GC và những object khác trong ứng dụng. Để phép đo có ý nghĩa hơn:

1. Chạy cùng một phiên bản JDK và cùng cấu hình JVM.
2. Khởi động ứng dụng và làm nóng code trước khi đo.
3. Dùng dữ liệu có phân bố kích thước đại diện.
4. Đo nhiều lần và so sánh xu hướng thay vì dựa vào một lần chạy.
5. Chạy thử riêng cho các kích thước dataset khác nhau.
6. Ghi lại số entity, số keyspace, tổng kích thước payload và heap delta.

Không lấy heap delta của một lần chạy chia cho số entity rồi coi đó là kích thước chính xác của một entity. Đây chỉ là trung bình gần đúng trong đúng điều kiện đo.

## 12. Dùng JFR, heap dump và JOL để điều tra

Khi cần tìm nguyên nhân heap tăng, các công cụ của JVM cung cấp góc nhìn sâu hơn.

### Java Flight Recorder (JFR)

JFR ghi nhận sự kiện cấp phát object, hoạt động GC, thread và nhiều thông tin runtime. Dùng JFR trong một lượt tải đại diện để xác định loại object nào được cấp phát nhiều và thời điểm heap tăng.

JFR hữu ích khi cần trả lời:

- Object nào được tạo nhiều nhất?
- Phần nào tạo allocation rate cao?
- GC chạy thường xuyên ở thời điểm nào?
- Tải truy vấn hoặc ghi dữ liệu có làm heap dao động mạnh không?

### Heap dump

Heap dump cho phép xem object nào đang được giữ lại, đường tham chiếu nào dẫn tới chúng và đâu là dominator giữ phần lớn heap. Có thể dùng công cụ như Eclipse MAT hoặc VisualVM để phân tích.

Ví dụ, nếu xóa entity nhưng heap vẫn cao, kiểm tra:

- Collection static hoặc cache còn giữ entity.
- Listener, callback hoặc thread local giữ object.
- Iterator hoặc kết quả query còn được giữ.
- Một object gốc tham chiếu tới cả graph lớn.
- Store còn giữ keyspace hoặc entry chưa được xóa.

### Java Object Layout (JOL)

JOL có thể giúp quan sát layout và kích thước object graph trong một JVM cụ thể:

~~~java
import org.openjdk.jol.info.GraphLayout;

Product product = products.findById("P-100").orElseThrow();

System.out.println(GraphLayout.parseInstance(product).toFootprint());
System.out.println(GraphLayout.parseInstance(product).totalSize());
~~~

Kết quả của JOL phụ thuộc JVM đang chạy và graph được truyền vào. Nó giúp hiểu kích thước object graph của một entity, nhưng không tự tính chính xác phần overhead Map entry, toàn bộ store, các object dùng chung hoặc phần heap khác của ứng dụng. Muốn đo tổng retained heap, hãy dùng heap dump và công cụ phân tích dominator/retained size.

## 13. Thiết kế entity để kiểm soát bộ nhớ

Một số lựa chọn thiết kế giúp tránh giữ dữ liệu lớn không cần thiết:

### Chỉ giữ dữ liệu cần cho use case

Không nạp toàn bộ lịch sử hoặc nội dung file vào entity nếu màn hình danh sách chỉ cần ID, tên và trạng thái. Có thể đọc chi tiết khi người dùng mở trang chi tiết.

### Tách payload lớn khỏi entity

Giữ object key, URI hoặc ID của payload trong entity. Lưu binary ở object storage hoặc hệ thống phù hợp với dữ liệu lớn.

### Giới hạn collection không tăng vô hạn

Các danh sách audit, event hoặc price history có thể tăng liên tục. Xác định retention, giới hạn số phần tử hoặc chuyển lịch sử sang kho riêng.

### Tránh nhân bản object dùng chung

Nếu nhiều entity dùng cùng metadata bất biến, cân nhắc một object dùng chung hoặc mã tham chiếu. Tuy nhiên, không dùng chia sẻ object để che giấu vòng đời hoặc tạo mutation khó kiểm soát.

### Tránh giữ reference tới tầng hạ tầng

Entity không nên chứa service, repository, application context, client kết nối hoặc cache toàn cục. Những reference này có thể giữ cả một đồ thị object lớn và làm sai ranh giới miền.

### Dùng kiểu dữ liệu phù hợp

Primitive có thể tránh wrapper object trong một số field số/boolean. Nhưng không thay kiểu dữ liệu chỉ để tiết kiệm vài byte nếu điều đó làm sai semantics hoặc giảm an toàn kiểu. Hãy tối ưu sau khi đo.

## 14. Thiết kế keyspace để cân bằng bộ nhớ và quản lý

Keyspace nên đại diện cho một nhóm dữ liệu có vòng đời hoặc semantics truy cập rõ ràng:

| Cách phân chia | Khi phù hợp | Điều cần cân nhắc |
|---|---|---|
| Theo loại entity | Product, Customer, Session | Đơn giản, dễ hiểu |
| Theo nhóm dữ liệu có vòng đời khác nhau | Active records và temporary records | Cần quy tắc chuyển hoặc dọn rõ ràng |
| Theo tenant | Khi cần phạm vi logic riêng cho tenant | Nhiều tenant có thể tạo nhiều Map; keyspace không phải cơ chế bảo mật |
| Theo từng entity | Hiếm khi phù hợp | Overhead Map lớn và khó quản lý |
| Theo request | Không nên dùng làm mặc định | Keyspace tăng không giới hạn và khó dọn |

Nếu cần cô lập tenant, phải xác thực tenant ở tầng ứng dụng và bảo đảm caller chỉ truy cập keyspace được phép. Việc tạo Map riêng không tự cung cấp authorization.

Khi keyspace có vòng đời ngắn, thiết kế thao tác xóa rõ ràng. Đừng để keyspace động tồn tại mãi chỉ vì không có nơi nào gọi dọn dữ liệu.

## 15. Kịch bản thực hành: so sánh số entity và kích thước entity

Có thể tạo ba tập dữ liệu để quan sát xu hướng:

1. **Small:** 10.000 entity chỉ có ID, tên và trạng thái.
2. **Medium:** 10.000 entity có thêm 20 tag và mô tả dài.
3. **Large:** 10.000 entity có thêm lịch sử thay đổi với hàng trăm phần tử mỗi entity.

Giữ cùng số keyspace và cùng số entity giữa các lần chạy. Sau đó tạo một lượt thử khác với số keyspace tăng nhưng tổng entity giữ nguyên. Như vậy có thể quan sát riêng ảnh hưởng của object graph và overhead keyspace.

Ghi lại kết quả:

| Lần thử | Keyspace | Entity | Kích thước dữ liệu | Heap sau warm-up | GC / nhận xét |
|---|---:|---:|---|---:|---|
| Small | 1 | 10.000 | Nhỏ | Đo thực tế | Ghi nhận |
| Medium | 1 | 10.000 | Vừa | Đo thực tế | Ghi nhận |
| Large | 1 | 10.000 | Lớn | Đo thực tế | Ghi nhận |
| Many keyspaces | 1.000 | 10.000 | Nhỏ | Đo thực tế | Ghi nhận |

Không so sánh các lần chạy nếu JDK, heap size, dữ liệu hoặc trạng thái warm-up khác nhau. Có thể chạy mỗi kịch bản trong một tiến trình riêng để giảm ảnh hưởng từ dữ liệu của lần thử trước.

## 16. Các lỗi thường gặp

### Chỉ theo dõi số lượng entity

Hai tập có cùng số entity có thể có retained heap rất khác nhau. Đo object graph và payload, không chỉ đếm bản ghi.

### Tạo quá nhiều keyspace nhỏ

Mỗi keyspace có overhead cấu trúc. Chọn keyspace theo nhóm dữ liệu và vòng đời thực tế, không tạo một Map cho mỗi request hoặc mỗi entity.

### Lưu payload nhị phân trực tiếp trong entity

Các mảng byte lớn được giữ trong heap cùng object graph. Lưu payload ở hệ thống phù hợp và chỉ giữ reference trong entity nếu use case cho phép.

### Nghĩ xóa entry sẽ làm heap giảm ngay

Object chỉ được thu hồi khi không còn reference và GC đã xử lý. Map cũng có thể giữ lại capacity đã cấp phát.

### Giữ entity trong cache hoặc collection phụ

Xóa khỏi repository không giải phóng object nếu cache, static field, listener hoặc thread local vẫn tham chiếu tới nó.

### Dùng heap delta đơn lẻ làm capacity chính xác

Runtime heap measurement bị ảnh hưởng bởi GC, JIT và cấp phát khác. Dùng nhiều lần đo, JFR và heap dump để xác nhận.

### Giả định mọi adapter có cùng chi phí bộ nhớ

Map adapter giữ object graph trong heap; adapter serialize hoặc lưu từ xa có mô hình bộ nhớ khác. Đo lại khi thay adapter.

## 17. Checklist kiểm soát bộ nhớ

- [ ] Đã biết số entity tối đa dự kiến trong mỗi keyspace.
- [ ] Đã biết số keyspace thực tế được tạo trong vòng đời ứng dụng.
- [ ] Đã ước lượng kích thước object graph, không chỉ field trực tiếp.
- [ ] Đã kiểm tra collection và mảng có thể tăng không giới hạn.
- [ ] Payload lớn được lưu ở nơi phù hợp thay vì giữ trực tiếp trong entity.
- [ ] Entity không giữ reference không cần thiết tới service, cache hoặc application context.
- [ ] Đã xác định chính sách xóa entity và dọn keyspace.
- [ ] Đã kiểm tra reference còn giữ object sau khi xóa khỏi Map.
- [ ] Đã đo heap với dữ liệu và số lượng gần môi trường thật.
- [ ] Đã dùng JFR hoặc heap dump khi cần tìm retained object.
- [ ] Đã đánh giá chi phí query, sort và paging trên keyspace lớn.
- [ ] Đã kiểm tra lại bộ nhớ sau khi đổi Map implementation hoặc adapter.

## 18. Bài tập tự kiểm tra

1. Vì sao số lượng entity không đủ để dự đoán heap của Map adapter?
2. Vì sao hàng nghìn keyspace nhỏ có thể tốn thêm bộ nhớ so với một số ít keyspace lớn?
3. Khi Map giữ một entity, object graph nào có thể tiếp tục được giữ trong heap?
4. Nếu hai entity tham chiếu cùng một object bất biến, có nên cộng kích thước object đó hai lần khi ước lượng không?
5. Vì sao xóa entry khỏi Map không bảo đảm heap giảm ngay?
6. findById và query theo thuộc tính có đặc tính chi phí khác nhau như thế nào khi số entity tăng?
7. Vì sao phân trang không đồng nghĩa adapter chỉ cần xử lý số phần tử của một trang?
8. JOL giúp quan sát điều gì và vì sao nó không thay thế heap dump để tính retained heap của toàn store?
9. Khi nào nên tách payload lớn khỏi entity và chỉ giữ URI hoặc object key?

**Gợi ý:** Hãy so sánh hai dataset có cùng số entity nhưng object graph khác nhau, sau đó giữ nguyên object graph và tăng số keyspace. Ghi lại heap, số lần GC và thời gian truy vấn để xác định yếu tố nào tạo khác biệt lớn nhất.

## Tài liệu tham khảo

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [JDK Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/)
- [Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/)
