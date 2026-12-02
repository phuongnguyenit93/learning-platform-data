# Phân biệt khóa nghiệp vụ và khóa kỹ thuật

Khi thiết kế entity cho Spring Data KeyValue, cần phân biệt **khóa nghiệp vụ** với **khóa kỹ thuật**. Khóa nghiệp vụ mô tả cách tổ chức hoặc nhận diện một đối tượng theo quy tắc của miền ứng dụng, chẳng hạn mã SKU của sản phẩm hay mã đơn hàng. Khóa kỹ thuật được tạo ra chủ yếu để hệ thống định danh và tham chiếu bản ghi ổn định, chẳng hạn UUID hoặc một số tăng dần.

Hai loại khóa có thể trùng nhau trong một số mô hình, nhưng chúng giải quyết hai mục tiêu khác nhau. Spring Data KeyValue cần một thuộc tính định danh được ánh xạ thành ID của entry; thuộc tính đó có thể là khóa kỹ thuật hoặc khóa nghiệp vụ nếu khóa nghiệp vụ đáp ứng các điều kiện cần thiết. Việc chọn đúng ngay từ đầu giúp dữ liệu dễ cập nhật, tránh ghi đè nhầm entry và giữ cho quy tắc nghiệp vụ không bị phụ thuộc quá chặt vào cách lưu trữ.

## 1. Khóa nghiệp vụ là gì?

Khóa nghiệp vụ (business key, natural key hoặc domain key trong một số ngữ cảnh) là giá trị có ý nghĩa trong miền nghiệp vụ và được dùng để nhận diện một đối tượng theo quy tắc của tổ chức.

Ví dụ:

- Mã SKU nhận diện một loại sản phẩm trong danh mục hàng hóa.
- Mã đơn hàng nhận diện một đơn hàng trong hệ thống bán hàng.
- Mã hợp đồng nhận diện một hợp đồng theo quy trình nghiệp vụ.
- Mã nhân viên nhận diện một nhân viên theo quy tắc quản trị nhân sự.
- Mã ISBN nhận diện một ấn bản sách.

Một khóa nghiệp vụ tốt thường có các đặc tính:

- Có ý nghĩa với người dùng hoặc quy trình nghiệp vụ.
- Có quy tắc tạo lập và chuẩn hóa rõ ràng.
- Có phạm vi duy nhất được xác định, ví dụ duy nhất toàn hệ thống hay chỉ duy nhất trong một cửa hàng.
- Có vòng đời và quy tắc thay đổi được hiểu rõ.
- Không phụ thuộc vào vị trí vật lý hoặc chi tiết triển khai của backend.

Tuy nhiên, không phải mọi thuộc tính trông có vẻ duy nhất đều là khóa nghiệp vụ phù hợp. Email có thể thay đổi; số điện thoại có thể được cấp lại; tên người dùng có thể được đổi; mã SKU có thể được tái sử dụng theo chính sách danh mục. Trước khi dùng một thuộc tính làm định danh, cần xác nhận quy tắc nghiệp vụ bảo đảm nó ổn định trong suốt thời gian bản ghi cần được tham chiếu.

## 2. Khóa kỹ thuật là gì?

Khóa kỹ thuật (technical key hoặc surrogate key) là giá trị được tạo ra để hệ thống nhận diện bản ghi. Nó thường không mang ý nghĩa nghiệp vụ và không nên bị thay đổi chỉ vì một thuộc tính nghiệp vụ thay đổi.

Các dạng thường gặp:

- UUID hoặc một định danh ngẫu nhiên đủ lớn.
- Số nguyên tăng dần do ứng dụng hoặc backend cấp.
- Một định danh duy nhất được sinh theo thuật toán riêng của hệ thống.

Ví dụ, một sản phẩm có thể có ID `8c9f...` để hệ thống tham chiếu, trong khi SKU `COFFEE-250` được dùng trong catalog, hóa đơn hoặc trao đổi với đối tác. Nếu SKU thay đổi theo quy tắc kinh doanh, ID kỹ thuật vẫn có thể giữ nguyên.

Khóa kỹ thuật giúp tách vòng đời định danh hệ thống khỏi vòng đời thuộc tính nghiệp vụ. Nó thường thuận tiện khi dữ liệu được đồng bộ từ nhiều nguồn, khi khóa nghiệp vụ có thể đổi hoặc khi cần hỗ trợ nhiều mã nghiệp vụ cho cùng một đối tượng.

## 3. So sánh hai loại khóa

| Tiêu chí | Khóa nghiệp vụ | Khóa kỹ thuật |
|---|---|---|
| Mục đích | Nhận diện theo quy tắc miền nghiệp vụ | Nhận diện ổn định cho hệ thống lưu trữ và tham chiếu |
| Ý nghĩa | Có ý nghĩa với người dùng hoặc quy trình | Thường không có ý nghĩa nghiệp vụ |
| Cách tạo | Theo quy tắc nghiệp vụ, có thể do người dùng hoặc hệ thống cấp | Thường do ứng dụng hoặc backend sinh |
| Tính ổn định | Có thể thay đổi khi chính sách nghiệp vụ thay đổi | Nên giữ nguyên trong vòng đời bản ghi |
| Phạm vi duy nhất | Do miền nghiệp vụ xác định, có thể theo tenant hoặc nhóm | Thường duy nhất trong phạm vi cần định danh của hệ thống |
| Dùng làm ID lưu trữ | Có thể, nếu duy nhất, ổn định và được chuẩn hóa | Thường phù hợp để làm ID |
| Ví dụ | SKU, mã đơn hàng, mã hợp đồng | UUID, sequence ID |

Không có quy tắc tuyệt đối rằng mọi hệ thống phải dùng hai giá trị khác nhau. Quyết định phụ thuộc vào tính ổn định, phạm vi duy nhất, khả năng thay đổi và yêu cầu tích hợp của miền dữ liệu.

## 4. ID trong Spring Data KeyValue

Spring Data KeyValue cần xác định thuộc tính định danh của entity để adapter có thể lưu và tìm entry. Annotation `@Id` của Spring Data đánh dấu thuộc tính đó. `@KeySpace` có thể được dùng để chỉ định keyspace chứa các đối tượng thuộc cùng loại.

Ví dụ:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private UUID id;

    private String sku;
    private String name;
    private int quantity;

    // Constructor, getter và setter được lược bỏ.
}
```

Trong ví dụ này:

- `products` là keyspace của các đối tượng `Product`.
- `id` là định danh mà Spring Data dùng làm ID của entry.
- `sku` là khóa nghiệp vụ của sản phẩm.
- `name` và `quantity` là dữ liệu mô tả sản phẩm.

Keyspace và ID có vai trò khác nhau. Keyspace phân nhóm entry; ID định danh một entry trong cách tổ chức của store. Khóa nghiệp vụ là một phần của mô hình miền và có thể được dùng để tìm kiếm, nhưng không tự động trở thành ID chỉ vì giá trị của nó có vẻ duy nhất. Muốn dùng SKU làm ID, bạn phải đánh dấu thuộc tính đó bằng `@Id` và bảo đảm quy tắc duy nhất phù hợp.

## 5. Chiến lược 1: Dùng khóa kỹ thuật làm ID, giữ khóa nghiệp vụ thành thuộc tính riêng

Đây là lựa chọn linh hoạt khi khóa nghiệp vụ có khả năng thay đổi, được cấp lại hoặc có quy tắc duy nhất phức tạp.

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private UUID id;

    private String sku;
    private String name;

    public Product(String sku, String name) {
        this.id = UUID.randomUUID();
        this.sku = sku;
        this.name = name;
    }

    // Getter và setter được lược bỏ.
}
```

Repository khai báo kiểu ID trùng với kiểu thuộc tính `@Id`:

```java
import java.util.List;
import java.util.UUID;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, UUID> {

    List<Product> findBySku(String sku);
}
```

Khi ứng dụng tạo sản phẩm mới, UUID được sinh một lần và giữ nguyên khi cập nhật. SKU có thể được dùng trong nghiệp vụ và truy vấn. Ví dụ, nếu SKU đổi từ `COFFEE-250` sang `COFFEE-250G`, ứng dụng có thể cập nhật thuộc tính `sku` mà vẫn tham chiếu cùng một sản phẩm bằng UUID.

Phương thức `findBySku` minh họa ý định truy vấn theo thuộc tính nghiệp vụ. Khả năng thực thi query method và các điều kiện truy vấn được hỗ trợ phụ thuộc query engine và adapter đang dùng; hãy xác minh với backend thực tế. Không nên mặc định mọi adapter có cùng khả năng truy vấn hoặc cùng hiệu năng.

Ưu điểm của chiến lược này:

- Thay đổi SKU không làm thay đổi ID của entry.
- Có thể lưu lịch sử mã nghiệp vụ hoặc ánh xạ nhiều mã ngoài về cùng một đối tượng.
- ID nội bộ không tiết lộ trực tiếp thông tin nghiệp vụ.
- Dễ xử lý khi dữ liệu đến từ nhiều hệ thống có quy tắc mã khác nhau.

Đổi lại, nếu cần tra cứu bằng SKU, ứng dụng phải có đường truy vấn hoặc cơ chế ánh xạ SKU sang ID phù hợp. Với adapter Map đơn giản, việc tìm theo thuộc tính có thể cần duyệt dữ liệu; chi phí và bảo đảm duy nhất phải được đánh giá riêng.

## 6. Chiến lược 2: Dùng khóa nghiệp vụ làm ID

Nếu khóa nghiệp vụ ổn định, duy nhất trong phạm vi keyspace và không thay đổi trong suốt vòng đời bản ghi, bạn có thể dùng chính nó làm ID.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String sku;

    private String name;
    private int quantity;

    // Constructor, getter và setter được lược bỏ.
}
```

Repository tương ứng:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Trong thiết kế này, SKU vừa là mã nghiệp vụ vừa là ID entry. Lưu một đối tượng với cùng SKU sẽ nhắm tới cùng định danh theo mô hình KeyValue của adapter. Cần hiểu rõ thao tác lưu cụ thể và hành vi khi ID đã tồn tại để tránh vô tình thay thế dữ liệu.

Chỉ nên chọn cách này khi có thể trả lời chắc chắn các câu hỏi:

1. SKU có duy nhất trong keyspace `products` không?
2. Quy tắc nghiệp vụ có cho phép SKU thay đổi không?
3. SKU có thể được tái sử dụng sau khi sản phẩm ngừng kinh doanh không?
4. SKU có chứa dữ liệu nhạy cảm hoặc thông tin không nên xuất hiện trong log, URL hay key của backend không?
5. Nếu nhập dữ liệu từ nhiều nguồn, có nguy cơ hai nguồn cấp cùng một SKU không?

Nếu SKU có thể thay đổi hoặc tái sử dụng, dùng nó làm ID có thể làm hỏng tham chiếu hoặc khiến một entry cũ bị hiểu nhầm là đối tượng mới. Khi đó, ID kỹ thuật thường an toàn hơn.

## 7. Tính duy nhất và phạm vi của khóa

Tính duy nhất luôn cần gắn với một phạm vi cụ thể. Một mã có thể duy nhất trong từng cửa hàng nhưng trùng giữa các cửa hàng. Một username có thể duy nhất trong từng tenant nhưng không duy nhất toàn hệ thống.

Ví dụ, nếu SKU chỉ duy nhất trong từng tenant, có thể xem khóa nghiệp vụ đầy đủ là cặp `(tenantId, sku)`. Khi đó, cần thiết kế cách biểu diễn cặp này thành một ID ổn định hoặc giữ một ID kỹ thuật riêng.

Không nên ghép chuỗi tùy tiện mà không có quy tắc phân tách và escape rõ ràng:

```java
String businessKey = tenantId + ":" + sku;
```

Đoạn trên chỉ an toàn nếu ký tự phân tách không gây nhập nhằng hoặc từng thành phần được encode theo một quy tắc thống nhất. Nếu thành phần có thể chứa dấu `:`, hai cặp giá trị khác nhau có thể tạo cùng một chuỗi. Có thể dùng một kiểu value object có biểu diễn chuẩn, encoding có độ dài, hoặc ID kỹ thuật để tránh nhập nhằng.

Ngoài ra, `@Id` chỉ đánh dấu thuộc tính định danh cho Spring Data. Nó không tự tạo ra mọi ràng buộc duy nhất của miền nghiệp vụ trên các thuộc tính khác. Nếu `sku` không phải `@Id`, không thể kết luận chỉ từ việc khai báo entity rằng adapter sẽ ngăn hai sản phẩm có cùng SKU.

Để bảo vệ tính duy nhất của khóa nghiệp vụ, cần xác định cơ chế phù hợp với backend:

- Backend có unique index hoặc constraint: khai báo và kiểm thử constraint đó.
- Backend không có constraint tương ứng: cần cơ chế kiểm tra và xử lý xung đột phù hợp, đồng thời đánh giá race condition khi nhiều request cùng tạo một mã.
- Dùng Map trong bộ nhớ để học: viết test kiểm tra trùng mã, nhưng không nhầm test ứng dụng với một bảo đảm nguyên tử của backend production.

## 8. Chuẩn hóa khóa nghiệp vụ

Hai chuỗi có thể trông giống nhau với người dùng nhưng khác nhau ở dạng byte hoặc quy tắc so sánh. Trước khi dùng business key để tra cứu hoặc kiểm tra trùng lặp, hãy quy định cách chuẩn hóa:

- Có phân biệt chữ hoa và chữ thường không?
- Có loại bỏ khoảng trắng đầu/cuối không?
- Có chuẩn hóa Unicode không?
- Có cho phép dấu gạch, dấu chấm hoặc ký tự đặc biệt không?
- Có quy tắc locale hay định dạng vùng miền không?
- Khi thay đổi quy tắc chuẩn hóa, dữ liệu cũ sẽ được chuyển đổi như thế nào?

Ví dụ một hàm chuẩn hóa đơn giản cho SKU có thể là:

```java
String normalizeSku(String rawSku) {
    if (rawSku == null || rawSku.isBlank()) {
        throw new IllegalArgumentException("SKU is required");
    }
    return rawSku.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Đây chỉ là ví dụ khi miền nghiệp vụ quy định SKU không phân biệt chữ hoa/thường. Không áp dụng quy tắc này cho mọi loại mã: một số mã có phân biệt hoa thường hoặc có quy tắc chuẩn hóa riêng. Chuẩn hóa cần nằm ở một ranh giới rõ ràng của ứng dụng để mọi luồng tạo, cập nhật và tìm kiếm sử dụng cùng một quy tắc.

## 9. Hệ quả khi khóa nghiệp vụ thay đổi

Hãy xét sản phẩm có UUID `P-1` và SKU `COFFEE-250`. Sau khi bộ phận danh mục đổi SKU thành `COFFEE-250G`, có hai tình huống:

**Nếu UUID là ID:** cập nhật thuộc tính SKU trên cùng entity. Các tham chiếu kỹ thuật tới UUID vẫn trỏ tới cùng sản phẩm. Ứng dụng có thể giữ lịch sử SKU cũ nếu nghiệp vụ yêu cầu.

**Nếu SKU là ID:** việc đổi SKU thực chất là đổi định danh entry. Ứng dụng cần tạo entry dưới ID mới, chuyển hoặc cập nhật các tham chiếu liên quan, xử lý khả năng trùng ID mới và xóa entry cũ đúng thời điểm. Nếu bỏ qua các bước này, dữ liệu có thể bị mồ côi hoặc người dùng vẫn đọc được bản ghi cũ.

Vì vậy, trước khi dùng business key làm `@Id`, hãy đánh giá khả năng thay đổi của nó trong toàn bộ vòng đời dữ liệu, không chỉ tại thời điểm tạo bản ghi.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng email làm ID dù email có thể đổi | Thay email trở thành thay định danh; tham chiếu cũ dễ bị hỏng | Dùng ID kỹ thuật và giữ email là thuộc tính nghiệp vụ có quy tắc duy nhất riêng. |
| Dùng SKU làm ID nhưng SKU có thể tái sử dụng | Entry của sản phẩm mới có thể xung đột với định danh của sản phẩm cũ | Dùng ID kỹ thuật hoặc bổ sung quy tắc vòng đời rõ ràng. |
| Repository khai báo sai kiểu ID | Kiểu generic không khớp với thuộc tính `@Id`, gây lỗi hoặc hành vi không mong đợi | Đảm bảo `CrudRepository<Entity, ID>` dùng đúng kiểu của `@Id`. |
| Cho rằng thuộc tính business key tự động unique | Có thể tạo nhiều entity có cùng mã nghiệp vụ | Dùng constraint hoặc cơ chế bảo vệ duy nhất phù hợp backend. |
| Dùng key ghép chuỗi thiếu quy tắc encoding | Có thể xảy ra va chạm biểu diễn | Chuẩn hóa và encode từng thành phần theo một quy tắc rõ ràng. |
| Đổi ID mà không di chuyển tham chiếu | Liên kết tới entry cũ bị mất hoặc trỏ sai | Thiết kế quy trình migration và cập nhật tham chiếu. |
| Đưa thông tin nhạy cảm vào ID hiển thị công khai | Log, URL hoặc key backend có thể làm lộ thông tin | Dùng ID kỹ thuật không mang ý nghĩa nhạy cảm. |

## 11. Bài tập thực hành

**Bài 1 — Phân loại khóa:** thiết kế entity `Product` có `id`, `sku`, `name`. Xác định thuộc tính nào là khóa kỹ thuật, thuộc tính nào là khóa nghiệp vụ và nêu phạm vi duy nhất của SKU.

**Bài 2 — Hai cách ánh xạ:** tạo hai phiên bản entity: một phiên bản dùng UUID làm `@Id`, một phiên bản dùng SKU làm `@Id`. Khai báo repository với đúng kiểu ID cho từng phiên bản và thử lưu, tìm, cập nhật, xóa.

**Bài 3 — Thay đổi khóa nghiệp vụ:** lưu sản phẩm với UUID cố định, thay SKU rồi đọc lại bằng UUID. Sau đó lặp lại với SKU làm ID và ghi nhận các bước cần thực hiện để đổi định danh an toàn.

**Bài 4 — Trùng khóa nghiệp vụ:** thử tạo hai sản phẩm có cùng SKU nhưng UUID khác nhau. Quan sát adapter có chặn trường hợp này không. Thiết kế kiểm tra hoặc constraint phù hợp với backend mà ứng dụng sẽ dùng.

**Bài 5 — Khóa theo tenant:** mô hình hóa SKU chỉ duy nhất trong từng tenant. Đề xuất ID kỹ thuật hoặc cách mã hóa cặp `(tenantId, sku)` và kiểm thử các trường hợp có ký tự phân tách trong từng thành phần.

## 12. Checklist tự đánh giá

- [ ] Tôi giải thích được sự khác nhau giữa khóa nghiệp vụ và khóa kỹ thuật.
- [ ] Tôi xác định được thuộc tính `@Id` và kiểu ID tương ứng trong repository.
- [ ] Tôi phân biệt được keyspace với ID và business key.
- [ ] Tôi biết khi nào có thể dùng khóa nghiệp vụ làm ID.
- [ ] Tôi xác định được phạm vi duy nhất của business key.
- [ ] Tôi hiểu `@Id` không tự áp đặt unique constraint lên các thuộc tính khác.
- [ ] Tôi có quy tắc chuẩn hóa nhất quán cho khóa nghiệp vụ.
- [ ] Tôi biết hệ quả khi một business key được dùng làm ID rồi thay đổi.
- [ ] Tôi đã kiểm thử trường hợp trùng khóa và cập nhật định danh với adapter thực tế.

Khi thiết kế identity cho Spring Data KeyValue, hãy bắt đầu từ quy tắc của miền nghiệp vụ rồi mới quyết định thuộc tính nào được đánh dấu `@Id`. Một ID kỹ thuật ổn định thường tạo ra ranh giới rõ ràng giữa định danh lưu trữ và dữ liệu nghiệp vụ; khóa nghiệp vụ vẫn giữ vai trò quan trọng trong tìm kiếm và kiểm tra quy tắc miền. Nếu chọn business key làm ID, cần bảo đảm tính duy nhất, chuẩn hóa và ổn định của nó trong suốt vòng đời bản ghi.
