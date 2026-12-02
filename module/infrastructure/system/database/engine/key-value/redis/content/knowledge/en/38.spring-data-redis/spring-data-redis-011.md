# Redis Repository, chỉ mục và các giới hạn cần kiểm tra

Spring Data Redis Repository cho phép khai báo các phương thức như `save`, `findById` hoặc `findByCategory` trên một kiểu Java. Framework ánh xạ entity vào Redis và duy trì những dữ liệu phụ trợ cần thiết cho truy vấn. Cách dùng này thuận tiện khi mô hình truy cập là CRUD theo ID cùng một số điều kiện bằng nhau đã được lập chỉ mục.

Repository không biến Redis thành cơ sở dữ liệu quan hệ hoặc một hệ tìm kiếm tổng quát. Phải hiểu các khóa được tạo, chi phí của chỉ mục, vòng đời TTL và giới hạn khi nhiều thao tác cần nhất quán. Bài học sử dụng một bản ghi sản phẩm tạm thời để giải thích những điểm cần kiểm tra trước khi chọn abstraction này.

Các ví dụ lấy Spring Data Redis 3.2 làm mốc API. Khi dùng dòng thư viện khác, cần đối chiếu khả năng query derivation, mapping và xử lý sự kiện hết hạn của dòng đó.

## 1. Khi nào Repository phù hợp?

Một trường hợp phù hợp là ứng dụng cần lưu bản ghi theo ID và tìm chúng theo một số thuộc tính có điều kiện bằng nhau, ví dụ category và availability. Dữ liệu có thể được tạo lại từ một nguồn sự thật khác, còn TTL giúp loại bản ghi đã cũ.

Một trường hợp khác là dữ liệu thuộc Redis và có vòng đời rõ ràng, nhưng ứng dụng đã chấp nhận mô hình nhất quán và khả năng phục hồi tương ứng. Việc dùng Repository không tự nâng mức lưu bền hoặc tạo một transaction bao trùm mọi khóa phụ trợ.

| Nhu cầu | Mức phù hợp ban đầu |
|---|---|
| Đọc, ghi, xóa theo ID | Phù hợp để cân nhắc Repository |
| Tìm theo giá trị bằng nhau của vài field đã lập chỉ mục | Có thể phù hợp, cần tính kích thước tập kết quả |
| Tăng một bộ đếm nguyên tử | Template hoặc một lệnh Redis chuyên biệt thường trực tiếp hơn |
| Lấy top-N theo điểm | Sorted Set thường biểu diễn đúng nhu cầu hơn |
| Tìm từ khóa, substring, nhiều bộ lọc động | Không phải khả năng tự có của Redis Repository |
| Join và constraint xuyên nhiều entity | Cần một thiết kế khác hoặc kiểm soát bổ sung |
| Đọc–kiểm tra–ghi nguyên tử theo nhiều điều kiện | Cần lệnh phù hợp, Lua hoặc một workflow được thiết kế riêng |

Không chọn Repository chỉ vì tên interface giống Spring Data JPA. Hai module có thể cùng dùng `CrudRepository` nhưng có cơ chế lưu, truy vấn và transaction khác nhau.

## 2. Entity được lưu ở đâu?

Giả sử entity được đánh dấu:

```java
@RedisHash("catalog:product")
class ProductRecord {
    @Id
    private String id;
}
```

Một ID `815` thường dẫn tới khóa chính dạng:

```text
catalog:product:815
```

Dữ liệu entity được mapping thành Redis Hash. Framework còn có thể tạo dữ liệu cho keyspace, các chỉ mục phụ và metadata phục vụ cập nhật hoặc hết hạn. Một lần `save` không nhất thiết tương đương đúng một lệnh `HSET` và một entity không nhất thiết chỉ tiêu thụ một khóa vật lý.

Mô hình khái niệm:

```mermaid
flowchart LR
    R[ProductRecordRepository] --> M[Mapping và adapter]
    M --> H[Hash của từng sản phẩm]
    M --> K[Tập ID trong keyspace]
    M --> I[Các Set chỉ mục phụ]
    M --> E[Thông tin hỗ trợ cập nhật và hết hạn khi cần]
```

Tên chi tiết của những khóa nội bộ phụ thuộc mapping và implementation. Chúng hữu ích khi chẩn đoán, nhưng không nên trở thành API để một ứng dụng khác tự ghi mà bỏ qua Repository.

## 3. Khai báo entity và Repository tối thiểu

Ví dụ entity dưới đây có TTL tĩnh mười phút và hai chỉ mục:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;
import org.springframework.data.redis.core.index.Indexed;

@RedisHash(value = "catalog:product", timeToLive = 600)
public class ProductRecord {
    @Id
    private String id;

    @Indexed
    private String category;

    @Indexed
    private String availability;

    private String displayName;
    private long priceMinor;

    public ProductRecord() {
    }

    public ProductRecord(String id, String category, String availability,
                         String displayName, long priceMinor) {
        this.id = id;
        this.category = category;
        this.availability = availability;
        this.displayName = displayName;
        this.priceMinor = priceMinor;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }
    public String getAvailability() { return availability; }
    public void setAvailability(String availability) {
        this.availability = availability;
    }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
    public long getPriceMinor() { return priceMinor; }
    public void setPriceMinor(long priceMinor) { this.priceMinor = priceMinor; }
}
```

TTL trong `@RedisHash` tính bằng giây. Thời hạn 600 giây chỉ minh họa dữ liệu tạm thời; không áp dụng vào dữ liệu cần giữ lâu dài mà chưa có chính sách phục hồi.

Repository:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRecordRepository
        extends CrudRepository<ProductRecord, String> {

    List<ProductRecord> findByCategory(String category);

    List<ProductRecord> findByCategoryAndAvailability(
            String category, String availability);
}
```

Cách sử dụng:

```java
ProductRecord saved = repository.save(new ProductRecord(
        "815", "keyboard", "IN_STOCK", "Compact keyboard", 850000));

Optional<ProductRecord> byId = repository.findById(saved.getId());
List<ProductRecord> available = repository
        .findByCategoryAndAvailability("keyboard", "IN_STOCK");
```

Caller phải xử lý `Optional.empty()` và không giả định bản ghi sẽ còn tồn tại sau khi vừa truy vấn. TTL hoặc một writer khác có thể xóa nó trước thao tác kế tiếp.

Trong một ứng dụng Boot có các điều kiện phù hợp, repository có thể được auto-configuration phát hiện. Nếu cần cấu hình phạm vi rõ ràng bằng `@EnableRedisRepositories`, hãy cấu hình tập trung và tránh hai cấu hình quét trùng cùng repository.

```java
@Configuration(proxyBeanMethods = false)
@EnableRedisRepositories(basePackageClasses = ProductRecordRepository.class)
public class ProductRepositoryConfiguration {
}
```

Các annotation cấu hình cần import từ Spring tương ứng. Nếu có nhiều module repository hoặc nhiều connection factory, phải làm rõ package, store và template/factory được sử dụng; không dựa vào việc interface cùng tên CRUD để framework tự đoán đúng mọi trường hợp.

## 4. Mapping entity khác serializer của RedisTemplate

Redis Repository dùng cơ chế mapping object sang Hash, thường qua `MappingRedisConverter`. Nó không chỉ lấy cả entity rồi chuyển qua value serializer của một `RedisTemplate` tùy ý.

Vì vậy:

- Đổi value serializer của template sang JSON không tự làm entity Repository trở thành một JSON document trong Redis String.
- `@Indexed` được mapping và adapter dùng để duy trì dữ liệu truy vấn; một `SET` JSON từ service khác không tạo chỉ mục tương đương.
- Metadata kiểu có thể được ghi để hỗ trợ đọc entity. Thay tên class, package hoặc cách biểu diễn kiểu có thể ảnh hưởng dữ liệu đang tồn tại.
- Field lồng nhau, collection, map và converter tùy chỉnh cần được kiểm tra trên byte và field Hash thực tế.

`@TypeAlias` có thể giúp tránh phụ thuộc trực tiếp vào tên class đầy đủ trong metadata theo cấu hình mapping, nhưng không thay thế schema versioning. Field đổi nghĩa hoặc đổi kiểu vẫn cần kế hoạch chuyển dữ liệu.

Một lần save thường ghi lại biểu diễn mapped của entity. Không coi nó là một partial patch chỉ vì chỉ sửa một field trong object Java. Các field Hash do writer ngoài thêm nhưng không thuộc mapping có thể không được giữ qua lần lưu lại. Nếu cần cập nhật một phần, dùng cơ chế partial update được framework hỗ trợ và kiểm tra cách nó cập nhật chỉ mục, TTL và field bị xóa.

## 5. Chỉ mục phụ giải quyết truy vấn bằng nhau

Với `@Indexed category`, framework giữ liên hệ giữa một giá trị category và các ID tương ứng. Mô hình khái niệm:

```text
category = keyboard -> {815, 816, 902}
category = monitor  -> {701, 702}
availability = IN_STOCK -> {815, 902, 701}
```

Tìm `category = keyboard AND availability = IN_STOCK` có thể được giải quyết bằng các phép tập hợp trên chỉ mục, rồi tải Hash của các ID phù hợp.

Đó là lý do field cần chỉ mục theo mô hình query được hỗ trợ. Derived query không tự quét toàn bộ entity để giả lập một truy vấn SQL thiếu index. Truy vấn theo field chưa được lập chỉ mục không phải một fallback full scan đáng tin cậy và có thể không trả kết quả mong muốn.

`AND` và `OR` theo điều kiện bằng nhau là những dạng nên kiểm tra trước. Những tên phương thức như sau không tự được hỗ trợ chỉ vì một module Spring Data khác hiểu chúng:

```text
findByPriceMinorGreaterThan(...)
findByDisplayNameContaining(...)
findByDisplayNameLike(...)
```

Nếu cần khoảng giá, có thể thiết kế Sorted Set hoặc một hệ chỉ mục phù hợp. Nếu cần tìm kiếm văn bản và bộ lọc phức tạp, cần đánh giá một tính năng search hoặc công nghệ truy vấn riêng; Redis Repository không tự bật khả năng đó.

Các keyword, kiểu trả về và toán tử được hỗ trợ là hợp đồng của module và phiên bản. Đừng đợi tới lưu lượng sản xuất mới phát hiện tên phương thức có hình dạng quen thuộc nhưng không được Redis Repository hiện thực theo ý định.

## 6. Chi phí chỉ mục không nằm ở annotation

Một field thêm `@Indexed` làm tăng cả dung lượng lẫn số thao tác ghi. Khi giá trị thay đổi, adapter phải điều chỉnh liên hệ với chỉ mục cũ và chỉ mục mới.

Các yếu tố cần tính:

| Yếu tố | Hệ quả |
|---|---|
| Số entity | Tổng member ID trong các chỉ mục và tập keyspace |
| Số field được index | Thêm membership và metadata cần duy trì |
| Số giá trị khác nhau | Có thể tạo nhiều Set nhỏ và nhiều khóa |
| Một giá trị quá phổ biến | Tập kết quả và giao/hiệp tập hợp lớn |
| Field thay đổi thường xuyên | Tăng chi phí xóa/thêm membership |
| Kích thước ID | Lặp lại trong nhiều cấu trúc phụ trợ |
| TTL và tốc độ hết hạn | Tải sự kiện và công việc cleanup |

Index boolean hoặc trạng thái có vài giá trị có thể tạo tập rất lớn. Truy vấn một trạng thái được phần lớn entity chia sẻ có thể gần với tải toàn bộ dữ liệu, dù trên danh nghĩa đã có index.

Ngược lại, index một giá trị gần như duy nhất trên mỗi entity tạo nhiều khóa nhỏ. Cần so sánh lợi ích truy vấn với overhead, không index mọi field theo thói quen.

Việc thêm `@Indexed` vào mã không tự bảo đảm toàn bộ dữ liệu cũ đã có membership. Các bản ghi chưa được xử lý lại qua cơ chế ghi hoặc reindex phù hợp có thể thiếu trong kết quả. Triển khai index mới cần kế hoạch dựng lại và kiểm tra đầy đủ.

## 7. Truy vấn trả ít dữ liệu chưa chắc xử lý ít dữ liệu

Một phương thức trả `Page`, `Slice`, danh sách giới hạn hoặc có `Sort` không tự tạo một execution plan giống cơ sở dữ liệu quan hệ. Redis Repository có thể phải tập hợp ID phù hợp, tải dữ liệu rồi thực hiện một phần phân trang hoặc sắp xếp ở phía ứng dụng theo khả năng của implementation.

Vì thế cần kiểm tra:

- Có bao nhiêu ID được đọc từ chỉ mục trước khi trả một trang?
- Có bao nhiêu Hash được tải?
- Sắp xếp theo field nào, thực hiện ở đâu và giữ bao nhiêu object trong bộ nhớ?
- Lấy trang xa có làm chi phí tăng theo toàn bộ tập phù hợp không?
- Count hoặc total trong Page có tạo thêm thao tác không?

Nếu yêu cầu là lấy 20 sản phẩm theo điểm xếp hạng trong hàng triệu sản phẩm, Sorted Set có thể diễn đạt đúng đường truy cập hơn một derived query rồi sort kết quả.

`findAll()` cũng không nên được coi là thao tác nhẹ cho đường request chỉ vì framework che phần đọc phía dưới. Cần giới hạn phạm vi và dùng công cụ vận hành thích hợp khi kiểm kê dữ liệu lớn.

## 8. Save, chỉ mục và tính nguyên tử

Lưu entity có thể cần cập nhật Hash, tập keyspace, chỉ mục cũ, chỉ mục mới và dữ liệu phụ trợ. Không suy luận rằng cả quá trình là một thao tác nguyên tử xuyên mọi khóa.

Một reader hoặc một lỗi ở giữa có thể quan sát trạng thái chuyển tiếp: index đã có ID nhưng Hash chưa đọc được, Hash đã đổi nhưng một membership chưa kịp cập nhật, hoặc client không biết lần save đã hoàn tất tới đâu.

Spring Data Redis Repository ở mốc nêu trên không hỗ trợ transaction theo cách có thể bật một annotation để bao toàn bộ repository operation thành transaction Redis được hỗ trợ. Tài liệu và cấu hình repository yêu cầu tránh dùng RedisTemplate transaction-enabled cho đường này.

`@Transactional` với transaction manager của cơ sở dữ liệu quan hệ không làm Redis Repository tham gia cùng commit. Nếu transaction database rollback sau một repository save, thay đổi Redis không tự quay lại trạng thái cũ.

Khi cần một bất biến chặt, chẳng hạn số tồn kho không được âm, không nên thực hiện bằng `findById`, sửa field rồi `save` và coi đó là đủ. Dùng lệnh nguyên tử, script có kiểm tra hoặc nguồn dữ liệu có transaction phù hợp cho bất biến đó. Nếu đi ngoài Repository để thay đổi Hash, phải đồng thời giải quyết các chỉ mục phụ và không làm chúng lệch khỏi dữ liệu.

## 9. Hai writer có thể ghi đè nhau

Ví dụ:

```text
A đọc Product 815: name = N1, category = C1
B đọc Product 815: name = N1, category = C1
A đổi name thành N2, save
B đổi category thành C2, save bản object cũ
```

Tùy biểu diễn và cách save, lần ghi của B có thể đưa name về N1. Thread safety của repository proxy không giải quyết lost update trên object đã đọc trước đó.

Không giả định annotation versioning hoặc optimistic locking của JPA tự có cùng hiệu lực trên Redis Repository. Nếu cần kiểm tra phiên bản, phải chọn một cơ chế được implementation thật sự hỗ trợ hoặc tự thiết kế compare-and-set với dữ liệu và chỉ mục liên quan.

Một partial update có thể giảm ghi đè field không liên quan nhưng không tự giải quyết mọi điều kiện nghiệp vụ. Cần kiểm tra cả cạnh tranh trên cùng field, tính nhất quán index và khả năng nhận lại thao tác sau timeout.

## 10. TTL của entity và TTL của chỉ mục là hai việc

`@RedisHash(timeToLive = 600)` đặt thời hạn theo entity. Nếu cần thời hạn động, có thể dùng một property:

```java
@TimeToLive
private Long ttlSeconds;
```

Ví dụ này dùng số giây và cần import `org.springframework.data.redis.core.TimeToLive`. Giá trị từ property được cấu hình có thể thay thế thời hạn tĩnh theo hợp đồng framework. Không đặt đồng thời annotation trên nhiều vị trí rồi dựa vào một ưu tiên không được định nghĩa.

Khi đọc lại, giá trị TTL có thể phản ánh thời gian còn lại theo cơ chế mapping, không nhất thiết bằng thời hạn ban đầu. Giá trị không có thời hạn phải được xử lý theo ý nghĩa riêng; không chuyển mọi số âm thành một Duration hết hạn.

Một lần save hoặc partial update có thể đặt lại thời hạn tùy đường thao tác và cấu hình. Nếu ứng dụng muốn thời hạn cố định từ lúc tạo, phải kiểm chứng việc save không vô tình biến nó thành “mười phút kể từ lần ghi gần nhất”.

Quan trọng hơn, Redis tự hết hạn khóa Hash không tự hiểu tất cả Set chỉ mục đang chứa ID của Hash đó. Cleanup dữ liệu phụ trợ cần cơ chế Repository tương ứng, thường liên quan tới sự kiện keyspace.

## 11. Keyspace notification và cleanup sau hết hạn

Redis có thể phát thông báo khi khóa hết hạn. Spring Data Redis có cơ chế lắng nghe để phát sự kiện ứng dụng và dọn các liên hệ chỉ mục liên quan.

Những điều cần kiểm tra:

1. Listener của repository đã được bật vào thời điểm nào?
2. Redis có cấu hình thông báo hết hạn phù hợp không?
3. Ứng dụng có quyền hoặc có được phép thay cấu hình server không?
4. Nếu listener chưa chạy hoặc mất kết nối, điều gì xảy ra với index?
5. Trong Cluster, ứng dụng có nhận được sự kiện từ mọi node cần thiết không?

Một cấu hình explicit có thể bật listener lúc startup:

```java
@EnableRedisRepositories(
        basePackageClasses = ProductRecordRepository.class,
        enableKeyspaceEvents = RedisKeyValueAdapter.EnableKeyspaceEvents.ON_STARTUP,
        keyspaceNotificationsConfigParameter = "")
```

Đây là phần tùy chọn của cấu hình repository đã có, không phải yêu cầu thêm một cấu hình quét trùng. `RedisKeyValueAdapter` thuộc package core của Spring Data Redis.

Trong ví dụ, giá trị rỗng cho `keyspaceNotificationsConfigParameter` nhằm không để adapter tự thay cấu hình notification của server. Điều này chỉ phù hợp khi phía vận hành đã cấu hình notification cần thiết; chuỗi rỗng không tự bật sự kiện hết hạn.

Một số dịch vụ Redis được quản lý hạn chế lệnh cấu hình. Khi đó cần cấu hình tại nơi dịch vụ cho phép, thay vì cấp quyền rộng hoặc bỏ qua lỗi startup mà không xác minh listener còn nhận được sự kiện.

### 11.1. Sự kiện hết hạn không phải nhật ký bền vững

Keyspace notification dựa trên cơ chế thông báo, không phải một log có offset để listener đọc lại mọi sự kiện đã bỏ lỡ. Nếu ứng dụng ngừng hoạt động lúc nhiều khóa hết hạn, nó có thể không nhận được sự kiện cần cho cleanup.

Sau đó, chỉ mục có thể còn ID trỏ tới Hash không tồn tại. Cần hiểu cách implementation xử lý kết quả thiếu, kiểm tra dữ liệu phụ trợ và có chính sách đối soát hoặc dựng lại index theo nhu cầu.

Không dùng thời điểm nhận sự kiện hết hạn như một timer chính xác tuyệt đối cho nghiệp vụ. Thời điểm Redis phát hiện hết hạn và thời điểm ứng dụng nhận thông báo có thể khác mốc TTL lý thuyết.

### 11.2. Shadow copy làm tăng dung lượng

Với cơ chế shadow/phantom copy được bật, Spring Data Redis có thể giữ thêm một bản sao tồn tại lâu hơn entity gốc để cung cấp nội dung cho sự kiện hết hạn. Ở mốc thư viện nêu trên, bản sao này có thời hạn muộn hơn bản gốc khoảng năm phút.

Cần tính overhead đó khi entity lớn hoặc tốc độ hết hạn cao. Tắt shadow copy thay đổi dữ liệu có sẵn trong sự kiện và không biến notification thành bền vững. Cần kiểm tra handler sự kiện có còn đủ thông tin khi chỉ có key hoặc ID.

## 12. Xóa qua Repository khác với xóa Hash trực tiếp

`repository.deleteById(id)` cho adapter cơ hội cập nhật dữ liệu phụ trợ theo mapping. Một `DEL` trực tiếp trên Hash không mặc nhiên dọn hết membership trong các Set chỉ mục hoặc keyspace.

Tương tự:

```text
HSET catalog:product:815 category monitor
```

có thể đổi field trong Hash nhưng không cập nhật index từ `keyboard` sang `monitor`. Kết quả truy vấn lúc này có thể không khớp dữ liệu được đọc theo ID.

Không trộn nhiều writer vào cùng keyspace nếu chúng không cùng tôn trọng một hợp đồng mapping và chỉ mục. Nếu muốn quản lý Hash trực tiếp bằng template, cân nhắc sở hữu luôn mô hình chỉ mục thay vì giữ nửa Repository, nửa lệnh thủ công.

Công cụ xóa cache theo pattern cũng cần hiểu phạm vi. Xóa một nhóm key chính nhưng để lại index có thể gây dữ liệu phụ trợ mồ côi; xóa mọi key nội bộ mà reader vẫn hoạt động có thể tạo một giai đoạn truy vấn không đầy đủ.

## 13. Reference không tạo join và cascade

`@Reference` cho phép biểu diễn liên hệ tới entity Redis khác theo mapping được hỗ trợ. Nó không có nghĩa Spring tự lưu cả đồ thị object hoặc cung cấp cascade như một cấu hình quan hệ đã được kiểm soát.

Các giới hạn cần xét:

- Entity được tham chiếu cần được quản lý và lưu theo vòng đời riêng.
- Đọc nhiều bản ghi có reference có thể tạo nhiều lượt lấy dữ liệu bổ sung.
- Entity đích có thể hết hạn hoặc bị xóa trong khi entity nguồn vẫn còn.
- Không có foreign key ở Redis tự ngăn liên kết bị gãy.
- Truy vấn theo field sâu bên trong một reference không tự trở thành một join có chỉ mục.

Nếu chỉ cần ID của liên kết để xử lý sau, lưu ID rõ ràng có thể giúp kiểm soát tải và hành vi khi dữ liệu đích vắng mặt. Nếu cần snapshot tại một thời điểm, nhúng snapshot có thể phù hợp hơn reference, đổi lại phải chấp nhận dữ liệu trùng và kế hoạch cập nhật.

## 14. Kiểm tra riêng khi chạy Redis Cluster

Các key của entity và chỉ mục có thể nằm ở những hash slot khác nhau. Những phép tập hợp hoặc thao tác nhiều khóa có thể gặp giới hạn cùng slot. Không suy luận rằng kết nối bằng client Cluster là đủ để mọi derived query và mọi cập nhật index chạy như trên standalone.

Hash tag là một lựa chọn để giữ keyspace và dữ liệu liên quan cùng slot, ví dụ một thiết kế dùng tag cố định cho một phạm vi dữ liệu. Tuy nhiên, đưa toàn bộ entity của một keyspace về cùng tag cũng gom chúng vào một slot, giới hạn khả năng phân tán của phạm vi đó.

Nếu chọn tag theo từng ID, mỗi entity có thể phân tán tốt hơn nhưng truy vấn qua nhiều entity và các chỉ mục chung lại không tự cùng slot. Đây là đánh đổi của mô hình dữ liệu, không phải một thuộc tính cấu hình có thể bật để giải quyết cả hai mục tiêu cùng lúc.

Cần kiểm chứng trên topology thực:

- Các khóa chính, index, tập keyspace và dữ liệu phụ trợ được đặt ở slot nào?
- Query nhiều điều kiện dùng những lệnh nhiều khóa nào?
- Driver xử lý redirect và topology refresh ra sao?
- Notification hết hạn từ các node có tới được listener cần thiết không?
- Khi failover hoặc chuyển slot giữa một lần save, trạng thái dữ liệu được đối soát thế nào?

Không hứa khả năng scale tuyến tính cho Repository chỉ vì Redis phía dưới có nhiều shard. Một keyspace bị gom vào một slot hoặc một chỉ mục quá nóng vẫn có thể là nút thắt.

## 15. Triển khai index hoặc schema mới

Thêm `@Indexed`, đổi keyspace, đổi tên field hoặc converter là thay đổi hợp đồng dữ liệu.

Một quy trình có thể là:

1. Định nghĩa schema và tập query cần phục vụ ở phiên bản mới.
2. Xác định dữ liệu cũ còn tồn tại bao lâu và nguồn có thể dựng lại.
3. Chọn migration tại chỗ hoặc keyspace mới; đánh giá giai đoạn writer cũ/mới cùng chạy.
4. Dựng dữ liệu và index tương ứng theo đường được kiểm soát.
5. Đối soát một tập ID và kết quả query so với nguồn sự thật.
6. Theo dõi khóa mồ côi, kết quả thiếu, lỗi mapping và TTL.
7. Chỉ thu hồi keyspace cũ sau cửa sổ chuyển tiếp và phục hồi đã định.

Nếu dữ liệu chỉ là cache, keyspace mới và nạp lại từ nguồn thường đơn giản hơn cố sửa mọi byte tại chỗ. Nhưng việc nạp lại hàng loạt có thể gây tải, nên vẫn cần tốc độ giới hạn.

Nếu Redis đang giữ dữ liệu quan trọng không có bản sao khác, migration cần kế hoạch khôi phục và đối soát đầy đủ. Một annotation mới trong source không phải kế hoạch chuyển đổi dữ liệu đã lưu.

## 16. Quan sát chi phí của abstraction

Các metric nên bao gồm độ trễ repository method, số lệnh Redis thực tế, số key phụ trợ, dung lượng index, kích thước tập phù hợp và số entity thật sự tải được.

Những dấu hiệu đáng điều tra:

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Query trả thiếu sau khi thêm Indexed | Dữ liệu cũ chưa được dựng lại index |
| Query có ID nhưng thiếu entity | Hết hạn, xóa ngoài Repository hoặc lỗi giữa thao tác |
| Save chậm dù Hash nhỏ | Chi phí index, cleanup và nhiều lượt trao đổi |
| Bộ nhớ không giảm tương ứng entity hết hạn | Index mồ côi, shadow copy hoặc metadata còn giữ |
| Một trạng thái query rất chậm | Tập chỉ mục quá lớn và kết quả tải quá nhiều |
| Chỉ lỗi khi lên Cluster | Slot, topology hoặc notification theo node |
| Mất field do writer ngoài thêm | Save lại biểu diễn mapped của entity |
| Bản ghi bị ghi đè khi nhiều writer | Read–modify–save không có kiểm tra cạnh tranh |

Khi chẩn đoán, dùng truy vấn có giới hạn trong keyspace được phép. Không quét toàn Redis thường xuyên chỉ để đếm index trên dashboard và không log toàn payload nhạy cảm.

## 17. Các tình huống cần kiểm chứng trước khi chọn Repository

Một bộ kiểm chứng có ý nghĩa nên bao gồm:

1. Save rồi findById khôi phục đủ các field và metadata cần thiết.
2. Query bằng nhau theo field đã index cho kết quả đúng.
3. Đổi category loại ID khỏi index cũ và thêm vào index mới theo hành vi mong muốn.
4. Xóa bằng Repository không để query tiếp tục trả dữ liệu không hợp lệ.
5. Dữ liệu cũ được backfill khi index mới được triển khai.
6. Kết quả lớn, phân trang và sort có chi phí nằm trong giới hạn bộ nhớ và độ trễ.
7. Entity hết hạn trong lúc listener hoạt động và trong lúc listener dừng có hành vi đã được hiểu.
8. Shadow copy và TTL được tính vào dung lượng thực tế.
9. Hai writer đồng thời không phá bất biến nghiệp vụ đã cam kết.
10. Lỗi kết nối giữa save không bị giả định là rollback toàn bộ.
11. Reference trỏ tới entity đã xóa hoặc hết hạn được xử lý theo hợp đồng.
12. Cluster thực tế hỗ trợ các query, slot và đường notification mà thiết kế dựa vào.

Redis Repository giúp giảm mã mapping và CRUD khi đường truy cập phù hợp. Để dùng nó đúng, cần xem cả Hash chính, chỉ mục Set, metadata, TTL và các thao tác phụ trợ như một mô hình dữ liệu hoàn chỉnh. Khi giới hạn truy vấn và nhất quán vượt mô hình đó, lựa chọn template, cấu trúc Redis chuyên biệt hoặc một nguồn truy vấn khác thường giúp nêu rõ trách nhiệm và chi phí hơn.