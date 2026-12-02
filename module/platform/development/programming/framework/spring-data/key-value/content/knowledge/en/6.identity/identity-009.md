# Giữ ID ổn định và xử lý yêu cầu thay đổi khóa

Trong Spring Data KeyValue, ID là một phần của địa chỉ dùng để tìm bản ghi. Khi một đối tượng đã được lưu, thay đổi ID có thể làm ứng dụng nhìn thấy dữ liệu ở một vị trí khác và để lại bản ghi tại vị trí cũ. Vì vậy, ID nên được xem là định danh ổn định trong suốt vòng đời của đối tượng. Nếu nghiệp vụ bắt buộc đổi khóa, hãy xử lý đó như một thao tác di chuyển dữ liệu có kiểm soát.

Địa chỉ logic của một đối tượng gồm hai thành phần:

```text
(keyspace, id)

Ví dụ:
(products, P-100) -> Product
(customers, C-100) -> Customer
```

Keyspace xác định nhóm dữ liệu, còn ID xác định bản ghi trong nhóm. Một giá trị ID có thể xuất hiện ở keyspace khác nhau. Nhưng trong cùng một keyspace, ID phải xác định đúng một vị trí lưu trữ theo quy tắc của ứng dụng và adapter.

## 1. ID là định danh, không phải thuộc tính mô tả

Một đối tượng thường có nhiều giá trị có thể thay đổi: tên, giá, trạng thái, địa chỉ, mã hiển thị hoặc thông tin phân loại. ID có vai trò khác. Nó giúp ứng dụng nhận diện cùng một đối tượng qua nhiều lần đọc và cập nhật.

Ví dụ, sản phẩm có thể đổi tên hoặc giá nhưng vẫn là sản phẩm `P-100`:

| Thời điểm | ID | Tên | Giá |
|---|---|---|---:|
| Ban đầu | `P-100` | Bàn phím cơ | 1.290.000 |
| Sau cập nhật | `P-100` | Bàn phím cơ không dây | 1.590.000 |

ID không đổi vì đối tượng nghiệp vụ vẫn là cùng một sản phẩm. Nếu dùng tên sản phẩm làm ID, đổi tên sẽ đồng thời thay đổi địa chỉ lưu trữ và làm các tham chiếu tới tên cũ mất hiệu lực.

Trong Spring Data KeyValue, `@Id` đánh dấu thuộc tính định danh. `@KeySpace` xác định keyspace của kiểu miền:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String sku;
    private String name;
    private String status;

    protected Product() {
    }

    public Product(String id, String sku, String name, String status) {
        this.id = id;
        this.sku = sku;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}
```

Trong ví dụ này, `id` là định danh lưu trữ; `sku` là mã sản phẩm có thể được nghiệp vụ cho phép thay đổi. Khi SKU thay đổi, ứng dụng cập nhật thuộc tính `sku` nhưng vẫn giữ nguyên `id`.

## 2. Chọn loại định danh phù hợp

Có hai lựa chọn thường gặp khi thiết kế ID: dùng một định danh kỹ thuật ổn định, hoặc dùng một mã nghiệp vụ vốn đã có quy tắc duy nhất. Mỗi lựa chọn có chi phí khác nhau.

| Chiến lược | Ví dụ | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| UUID | `7d9a...` | Cần tạo ID ở nhiều tiến trình hoặc nhiều dịch vụ | Khó đọc bằng mắt; cần thống nhất cách biểu diễn |
| Mã do ứng dụng cấp | `P-10025` | Ứng dụng có cơ chế cấp mã tập trung | Cần xử lý cấp số đồng thời và tránh trùng |
| ID từ hệ thống nguồn | `ERP-58291` | Bản ghi đồng bộ từ hệ thống khác | Cần thêm namespace nếu nhiều nguồn có thể trùng mã |
| Khóa nghiệp vụ tự nhiên | Mã ISBN, mã quốc gia | Giá trị có tính ổn định và quy tắc duy nhất rõ | Có thể thay đổi theo chính sách hoặc quy định bên ngoài |
| Khóa ghép | `tenant + localId` | ID chỉ duy nhất trong phạm vi một tenant hoặc nguồn | Cần quy tắc mã hóa không nhập nhằng |

Với ứng dụng phân tán, UUID thường thuận tiện vì mỗi thành phần có thể tạo ID mà không cần hỏi một bộ đếm trung tâm. Với mã tăng dần, cần một cơ chế cấp số an toàn khi có nhiều request hoặc nhiều instance. Không nên tạo ID bằng `list.size() + 1`, `count() + 1` hoặc `hashCode()`: các cách này không bảo đảm duy nhất khi có xóa dữ liệu, ghi đồng thời, khởi động lại hoặc va chạm hash.

Nếu ID đến từ nhiều hệ thống, hãy đưa nguồn vào phạm vi định danh hoặc tạo một ID nội bộ riêng. Chẳng hạn, `ERP:58291` và `CRM:58291` có thể là hai mã nguồn khác nhau. Khi ghép thành chuỗi, cần quy định cách escape dấu phân cách hoặc dùng một định dạng mã hóa có cấu trúc để tránh hai tổ hợp khác nhau tạo cùng chuỗi.

## 3. Giữ ID ổn định trong mô hình đối tượng

Một cách giảm rủi ro là không cung cấp setter công khai cho ID. Các thuộc tính mô tả vẫn có thể thay đổi qua phương thức nghiệp vụ, nhưng định danh được gán khi tạo đối tượng.

Ví dụ dùng record để thể hiện ID bất biến:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public record Product(
        @Id String id,
        String sku,
        String name,
        String status
) {
    public Product withName(String newName) {
        return new Product(id, sku, newName, status);
    }

    public Product withSku(String newSku) {
        return new Product(id, newSku, name, status);
    }
}
```

Record yêu cầu phiên bản Java hỗ trợ record và phiên bản Spring Data tương thích với record mapping. Nếu dùng JavaBean, có thể giữ field `id` private và không cung cấp setter; hãy xác minh constructor mapping hoặc field access phù hợp với cấu hình Spring Data đang dùng.

Không phải mọi thuộc tính đều phải bất biến. Mục tiêu ở đây là giữ ổn định giá trị định danh. Việc đổi tên, giá hoặc trạng thái không nên vô tình làm thay đổi ID.

## 4. Điều gì xảy ra khi thay ID sau khi lưu?

Giả sử ứng dụng đã lưu sản phẩm dưới địa chỉ `(products, P-100)`. Sau đó, mã chạy thay ID thành `P-900` và gọi `save`:

```text
Trước khi thay đổi:
products
└── P-100 -> Product(id=P-100)

Đối tượng trong bộ nhớ được đổi ID:
Product(id=P-900)

Sau khi ghi theo ID mới:
products
├── P-100 -> Product(id=P-100)  (bản ghi cũ có thể vẫn còn)
└── P-900 -> Product(id=P-900)  (vị trí mới)
```

Repository nhận đối tượng cùng ID hiện tại. Nó không tự biết ID cũ của đối tượng trước khi thay đổi, nên không thể suy ra rằng cần di chuyển hoặc xóa vị trí cũ. Với adapter dạng Map, thao tác ghi thường đặt giá trị tại keyspace và ID hiện tại; bản ghi cũ có thể vẫn tồn tại cho tới khi được xóa rõ ràng.

Vì vậy, không nên coi việc đổi field ID rồi gọi `save` là một thao tác rename. Hành vi chi tiết còn phụ thuộc implementation và adapter, nhưng ứng dụng phải chủ động quản lý địa chỉ cũ, địa chỉ mới và các tham chiếu liên quan.

## 5. Phân biệt đổi thuộc tính nghiệp vụ và đổi định danh

Trước khi thực hiện yêu cầu “đổi mã”, cần xác định người dùng muốn đổi giá trị nào:

| Yêu cầu | Thuộc tính nên thay đổi | ID có đổi không? |
|---|---|---|
| Đổi tên sản phẩm | `name` | Không |
| Đổi SKU theo chính sách mới | `sku` | Không, nếu ID kỹ thuật đã tách riêng |
| Đổi trạng thái sản phẩm | `status` | Không |
| Chuyển sản phẩm sang nhóm hiển thị khác | Thuộc tính phân loại | Thường không |
| Thay mã định danh được các hệ thống khác sử dụng | `id` hoặc ánh xạ ID | Có thể, cần migration |
| Chuyển kiểu miền sang keyspace khác | Keyspace trong mapping | Là thay đổi địa chỉ, cần migration |

Một mô hình tốt thường tách ID kỹ thuật khỏi mã nghiệp vụ có thể thay đổi. Ví dụ, sản phẩm có ID `7d9a...` và SKU `KB-100`. Nếu bộ phận kinh doanh đổi SKU thành `KB-200`, các liên kết kỹ thuật vẫn trỏ tới cùng sản phẩm.

Nếu nghiệp vụ yêu cầu ID chính là mã có thể thay đổi, hãy thừa nhận đây là một thay đổi định danh và thiết kế quy trình chuyển đổi ngay từ đầu. Không nên che giấu việc thay đổi đó bên trong setter thông thường.

## 6. Quy trình thay đổi ID có kiểm soát

Khi thực sự cần thay ID, hãy xử lý theo quy trình migration. Một trình tự cơ bản gồm:

1. Xác định keyspace, ID cũ và ID mới.
2. Đọc bản ghi cũ và kiểm tra nó còn tồn tại.
3. Kiểm tra ID mới chưa thuộc về một bản ghi khác.
4. Tạo bản ghi mới với ID mới và cùng dữ liệu nghiệp vụ cần giữ.
5. Ghi bản ghi mới, sau đó đọc lại để xác minh.
6. Cập nhật các tham chiếu, cache, URL hoặc thông điệp tích hợp có lưu ID cũ.
7. Xóa bản ghi cũ khi đã xác nhận việc chuyển đổi thành công và không còn bên sử dụng phụ thuộc vào ID cũ.

Ví dụ service minh họa với `Product` dạng record:

```java
import org.springframework.stereotype.Service;

@Service
public class ProductIdentityService {

    private final ProductRepository products;

    public ProductIdentityService(ProductRepository products) {
        this.products = products;
    }

    public Product changeId(String oldId, String newId) {
        if (oldId == null || oldId.isBlank()
                || newId == null || newId.isBlank()) {
            throw new IllegalArgumentException("IDs must not be blank");
        }

        if (oldId.equals(newId)) {
            return products.findById(oldId).orElseThrow();
        }

        Product current = products.findById(oldId).orElseThrow();

        if (products.existsById(newId)) {
            throw new IllegalStateException("The new ID is already in use");
        }

        Product replacement = new Product(
                newId,
                current.sku(),
                current.name(),
                current.status()
        );

        products.save(replacement);

        Product verified = products.findById(newId).orElseThrow();
        if (!verified.equals(replacement)) {
            throw new IllegalStateException("The new record could not be verified");
        }

        products.deleteById(oldId);
        return verified;
    }
}
```

`ProductRepository` trong ví dụ kế thừa `KeyValueRepository<Product, String>`. Đoạn code minh họa trình tự đọc, kiểm tra, ghi, xác minh và xóa; nó giả định không có luồng ghi cạnh tranh trong lúc di chuyển và adapter cung cấp hành vi đọc lại phù hợp. Kiểm tra `existsById` rồi `save` không phải thao tác nguyên tử: hai request đồng thời có thể cùng thấy ID mới chưa tồn tại. Với hệ thống có ghi đồng thời, cần khóa theo định danh, thao tác insert có điều kiện hoặc ràng buộc duy nhất do kho dữ liệu cung cấp.

Annotation `@Transactional` chỉ có ý nghĩa khi transaction manager và adapter đang dùng thực sự hỗ trợ transaction cho các thao tác đó. Không thêm annotation rồi mặc định rằng việc ghi bản ghi mới và xóa bản ghi cũ luôn nguyên tử. Map adapter trong bộ nhớ không tự cung cấp bảo đảm transaction bền vững.

Nếu ứng dụng không thể thực hiện toàn bộ thay đổi trong một transaction, thứ tự ghi mới rồi xác minh rồi mới xóa cũ giúp giảm nguy cơ mất dữ liệu. Tuy nhiên, tiến trình có thể dừng giữa các bước và để lại hai bản ghi. Quy trình vận hành cần có thể phát hiện, tiếp tục hoặc hoàn tác trạng thái trung gian này.

## 7. Xử lý ID mới đã tồn tại

Không được ghi đè một bản ghi khác chỉ vì người dùng yêu cầu đổi ID. Trước khi di chuyển, cần xác định ý nghĩa của bản ghi đang sở hữu ID mới.

| Tình huống | Cách xử lý |
|---|---|
| ID mới chưa tồn tại | Có thể tiếp tục migration sau khi xác minh bản ghi cũ |
| ID mới thuộc một đối tượng khác | Từ chối thay đổi hoặc yêu cầu quy trình hợp nhất dữ liệu riêng |
| ID mới đã thuộc cùng đối tượng do lần chạy trước | Xác minh dữ liệu và tiếp tục migration theo cách idempotent |
| Không tìm thấy ID cũ | Báo không tìm thấy hoặc kiểm tra trạng thái migration trước đó |
| Có hai request đổi sang cùng ID mới | Dùng cơ chế đồng bộ hoặc ghi có điều kiện để chỉ một request thành công |

Không nên giải quyết xung đột bằng cách tự động ghi đè bản ghi hiện có. Nếu hai bản ghi thực sự cần hợp nhất, đó là một nghiệp vụ riêng: phải xác định dữ liệu nào được giữ, cách kết hợp lịch sử và cách chuyển mọi tham chiếu.

## 8. Cập nhật tham chiếu tới ID cũ

Đổi ID có thể ảnh hưởng tới nhiều thành phần ngoài repository:

- Đối tượng khác lưu ID của bản ghi này như một tham chiếu.
- Cache dùng ID làm cache key.
- URL công khai hoặc bookmark chứa ID.
- Message queue, event log hoặc dữ liệu đồng bộ đã phát ID cũ.
- Báo cáo, file xuất hoặc hệ thống tích hợp lưu ID cũ.

Trước khi xóa địa chỉ cũ, hãy xác định tất cả nơi lưu hoặc phát ID. Nếu không thể cập nhật ngay tất cả consumer, có thể duy trì bảng alias hoặc redirect từ ID cũ sang ID mới trong một giai đoạn chuyển tiếp.

Ví dụ cấu trúc alias:

```text
product-id-aliases
└── P-100 -> P-900

products
└── P-900 -> Product(id=P-900)
```

Alias cần có thời hạn, quy tắc truy vấn và kế hoạch xóa rõ ràng. Tránh tạo chuỗi alias dài như `P-100 -> P-900 -> P-950`; sau mỗi lần đổi, nên chuẩn hóa alias về ID đích cuối cùng. Alias cũng phải được kiểm soát quyền truy cập giống dữ liệu chính.

Nếu ID xuất hiện trong event đã phát, không thể sửa lại lịch sử message một cách tùy tiện. Consumer cần biết quy tắc ánh xạ ID cũ hoặc nhận một event định danh mới có quan hệ rõ ràng với bản ghi trước đó.

## 9. Thay đổi keyspace cũng là thay đổi địa chỉ

Keyspace là thành phần đầu tiên trong cặp địa chỉ `(keyspace, id)`. Nếu đổi `products` thành `catalog-products`, cùng ID `P-100` sẽ được tra cứu trong một vùng logic khác.

```text
Trước:
(products, P-100) -> Product

Sau khi đổi mapping:
(catalog-products, P-100) -> vị trí mới
```

Đổi annotation `@KeySpace` không tự chuyển các bản ghi đã được ghi trong keyspace cũ. Cần thực hiện migration tương tự thay ID: đọc vùng cũ, ghi vùng mới, xác minh, chuyển consumer và chỉ dọn vùng cũ khi đã an toàn. Nếu đổi cả keyspace lẫn ID, phải ghi nhận đầy đủ địa chỉ nguồn và địa chỉ đích.

## 10. Thiết kế migration có thể chạy lại

Migration dữ liệu có thể bị gián đoạn bởi lỗi mạng, tiến trình dừng hoặc timeout. Một quy trình tốt cần xác định được nó đã hoàn thành tới bước nào và có thể chạy lại mà không tạo thêm bản ghi sai.

Các nguyên tắc hữu ích:

- **Idempotent:** chạy lại cùng một yêu cầu không làm nhân đôi dữ liệu hoặc ghi đè một đối tượng không liên quan.
- **Có dấu vết:** lưu ID cũ, ID mới, thời điểm, trạng thái và kết quả xác minh của từng lần di chuyển.
- **Có thể tiếp tục:** nếu bản ghi mới đã được ghi nhưng bản ghi cũ chưa xóa, lần chạy sau nhận diện và hoàn tất bước còn lại.
- **Có thể đối soát:** so sánh nội dung quan trọng và số lượng bản ghi trước khi xóa nguồn.
- **Có kế hoạch khôi phục:** biết cách quay lại hoặc giữ alias nếu consumer chưa chuyển xong.
- **Có kiểm soát ghi đồng thời:** ngăn cập nhật mới làm bản sao đích trở nên lỗi thời trong khi migration đang chạy.

Một bản ghi theo dõi có thể chứa các trường như sau:

| Trường | Ý nghĩa |
|---|---|
| `migrationId` | Định danh duy nhất của yêu cầu di chuyển |
| `keyspace` | Vùng dữ liệu đang di chuyển |
| `oldId` | Địa chỉ nguồn |
| `newId` | Địa chỉ đích |
| `status` | `STARTED`, `COPIED`, `VERIFIED`, `COMPLETED` hoặc `FAILED` |
| `updatedAt` | Thời điểm cập nhật trạng thái |
| `error` | Thông tin lỗi cần xử lý nếu thất bại |

Các trạng thái chỉ là một mô hình gợi ý. Ứng dụng cần định nghĩa chuyển trạng thái hợp lệ, cách xử lý retry và cách tránh hai worker xử lý cùng một migration đồng thời.

## 11. Giới hạn của Map adapter khi đổi ID

Map adapter hữu ích để học cách repository định vị đối tượng bằng keyspace và ID. Tuy nhiên, dữ liệu của Map adapter thường chỉ tồn tại trong bộ nhớ của tiến trình. Vì vậy:

- Dữ liệu có thể mất khi ứng dụng dừng hoặc khởi động lại.
- Không có sẵn bản sao dự phòng để khôi phục một migration bị lỗi sau khi tiến trình kết thúc.
- Nhiều instance có vùng nhớ riêng nếu không được cấu hình dùng chung một cấu trúc lưu trữ.
- Không nên suy ra rằng kiểm tra ID rồi ghi mới là thao tác nguyên tử khi có nhiều luồng.
- Transaction, khóa phân tán và tính bền vững phải được đánh giá theo adapter hoặc hệ thống lưu trữ thực tế.

Trong bài thực hành với Map, có thể mô phỏng quy trình đổi ID để hiểu các bước và kiểm tra logic. Với dữ liệu quan trọng, hãy thực hiện migration trên adapter có độ bền, cơ chế sao lưu, đồng bộ và khả năng kiểm soát ghi phù hợp.

## 12. Kiểm thử tính ổn định và quy trình đổi ID

Kiểm thử nên chứng minh ID ổn định khi thuộc tính nghiệp vụ thay đổi và migration xử lý đúng các tình huống biên.

Ví dụ kiểm thử cập nhật tên nhưng giữ nguyên ID:

```java
@Test
void changingProductNameDoesNotChangeItsIdentity() {
    Product original = new Product("P-100", "KB-100", "Ban phim", "ACTIVE");
    products.save(original);

    Product renamed = new Product(
            original.id(),
            original.sku(),
            "Ban phim co khong day",
            original.status()
    );
    products.save(renamed);

    assertThat(products.findById("P-100"))
            .get()
            .extracting(Product::name)
            .isEqualTo("Ban phim co khong day");
    assertThat(products.existsById("P-100")).isTrue();
}
```

Với quy trình đổi ID, cần kiểm tra ít nhất các trường hợp sau:

| Tình huống | Kết quả mong đợi |
|---|---|
| ID cũ tồn tại, ID mới chưa tồn tại | Bản ghi mới được ghi và xác minh; bản ghi cũ được dọn theo chính sách |
| ID mới đã thuộc đối tượng khác | Migration bị từ chối, dữ liệu hiện tại không bị ghi đè |
| ID cũ không tồn tại | Trả lỗi rõ ràng hoặc nhận diện migration đã hoàn tất |
| ID cũ bằng ID mới | Không tạo thêm bản ghi hoặc xóa nhầm dữ liệu |
| Lỗi sau khi ghi bản mới | Lần chạy lại có thể xác minh và tiếp tục an toàn |
| Xóa bản cũ thất bại | Hai địa chỉ được ghi nhận để đối soát; không báo hoàn tất |
| Có tham chiếu tới ID cũ | Tham chiếu được cập nhật hoặc alias vẫn hoạt động theo kế hoạch |
| Hai request dùng cùng ID mới | Chỉ một request được phép hoàn tất theo cơ chế đồng bộ |

Không chỉ kiểm tra `findById(newId)` trả về dữ liệu. Cần xác minh nội dung bản ghi, trạng thái bản ghi cũ, tham chiếu liên quan và kết quả khi chạy lại migration.

## 13. Các lỗi thường gặp

### Dùng thuộc tính có thể đổi làm ID

Khi tên, email, SKU hoặc mã hiển thị thay đổi, địa chỉ bản ghi cũng thay đổi theo. Hãy tách định danh kỹ thuật ổn định khỏi thuộc tính nghiệp vụ có thể chỉnh sửa, nếu miền nghiệp vụ cho phép.

### Đổi ID rồi chỉ gọi `save`

Repository không có thông tin ID cũ khi nhận đối tượng đã mang ID mới. Bản ghi cũ có thể còn tồn tại. Hãy lưu lại ID cũ và thực hiện migration tường minh.

### Ghi đè ID mới đang được sử dụng

Kiểm tra xung đột trước khi di chuyển và dùng cơ chế ghi có điều kiện khi có truy cập đồng thời. Không tự động ghi đè một bản ghi khác.

### Xóa bản ghi cũ trước khi xác minh bản mới

Nếu ghi mới thất bại, dữ liệu có thể bị mất. Với quy trình không có transaction, hãy ghi và xác minh bản mới trước, sau đó mới xóa nguồn; đồng thời chuẩn bị cách xử lý trạng thái dở dang.

### Quên tham chiếu và cache

Di chuyển bản ghi trong repository chưa đủ nếu các hệ thống khác vẫn dùng ID cũ. Lập danh sách consumer và xác định cách cập nhật hoặc duy trì alias.

### Cho rằng `@Transactional` bảo đảm mọi adapter

Transaction chỉ có hiệu lực khi transaction manager và adapter hỗ trợ các thao tác tương ứng. Kiểm tra đặc tính của adapter trước khi dựa vào transaction để bảo vệ migration.

## 14. Checklist khi thiết kế ID

- [ ] ID đại diện cho danh tính ổn định của đối tượng.
- [ ] ID được đánh dấu bằng `@Id` và có kiểu khớp với repository.
- [ ] Keyspace được xác định rõ cho kiểu miền.
- [ ] Quy tắc tạo ID tránh trùng khi chạy đồng thời và qua nhiều instance.
- [ ] Mã nghiệp vụ có thể thay đổi được tách khỏi ID nếu phù hợp.
- [ ] Không cho phép thay ID tùy tiện qua setter hoặc API cập nhật thông thường.
- [ ] Nếu cần đổi ID, có quy trình migration, kiểm tra xung đột và xác minh.
- [ ] Các tham chiếu, cache, URL và consumer được đưa vào kế hoạch chuyển đổi.
- [ ] Có cách tiếp tục hoặc khôi phục khi migration dừng giữa chừng.
- [ ] Transaction, độ bền và đồng bộ được xác nhận theo adapter thực tế.

## 15. Bài tập tự kiểm tra

1. Vì sao tên sản phẩm hoặc SKU thường không phải lựa chọn tốt cho ID ổn định?
2. Hai bản ghi ở hai keyspace khác nhau có thể dùng cùng ID không? Giải thích bằng địa chỉ `(keyspace, id)`.
3. Điều gì có thể xảy ra nếu thay ID trong object rồi gọi `save` mà không xóa hoặc di chuyển bản ghi cũ?
4. Vì sao `existsById(newId)` rồi `save` chưa đủ an toàn khi có nhiều request đồng thời?
5. Tại sao cần cập nhật tham chiếu và cache khi thay ID?
6. Vì sao đổi keyspace cũng cần được xem là một migration?
7. Một migration idempotent cần xử lý thế nào nếu lần chạy trước đã ghi bản mới nhưng chưa xóa bản cũ?

**Gợi ý:** Hãy viết địa chỉ nguồn và đích cho từng tình huống, xác định các thành phần còn tham chiếu tới địa chỉ nguồn, rồi mô tả cách hệ thống phục hồi nếu tiến trình dừng sau mỗi bước.
