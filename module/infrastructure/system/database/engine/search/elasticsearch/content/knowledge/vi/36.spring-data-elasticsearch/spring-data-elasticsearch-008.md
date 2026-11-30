# Tích hợp optimistic locking và xử lý xung đột cập nhật

Trong ứng dụng có nhiều người dùng hoặc nhiều service cùng sửa một document, hai request có thể đọc cùng một trạng thái rồi lần lượt ghi lại dữ liệu. Nếu lần ghi sau dùng bản dữ liệu cũ, thay đổi vừa được lưu bởi request trước có thể bị ghi đè. Đây là lỗi lost update.

Spring Data Elasticsearch hỗ trợ optimistic locking để phát hiện tình huống này. Ứng dụng đọc document cùng metadata phiên bản, thực hiện thay đổi rồi gửi lại điều kiện phiên bản khi ghi. Elasticsearch chỉ chấp nhận cập nhật nếu document vẫn ở đúng trạng thái mà ứng dụng đã đọc. Nếu một request khác đã thay đổi document, thao tác bị từ chối và Spring Data có thể báo OptimisticLockingFailureException.

Bài học này trình bày hai loại metadata thường gặp trong Spring Data Elasticsearch: thuộc tính **@Version** ánh xạ Elasticsearch internal version và **SeqNoPrimaryTerm** mang cặp **_seq_no**/**_primary_term** dùng cho optimistic concurrency control của Elasticsearch. Hai loại metadata có ý nghĩa khác nhau; cần chọn cách phù hợp với luồng ghi và giữ nguyên token từ lúc đọc đến lúc lưu.

## 1. Lost update xảy ra như thế nào?

Giả sử document sản phẩm có số lượng tồn kho là 10. Hai nhân viên cùng mở màn hình chỉnh sửa:

1. Nhân viên A đọc số lượng 10.
2. Nhân viên B cũng đọc số lượng 10.
3. A bán 2 sản phẩm và ghi số lượng 8.
4. B bán 3 sản phẩm và ghi số lượng 7 dựa trên bản đọc cũ.

Kết quả cuối cùng là 7. Hệ thống đã mất thao tác giảm 2 sản phẩm của A; giá trị đúng theo hai giao dịch phải là 5.

Nếu ứng dụng chỉ gọi save() với document đầy đủ mà không gửi điều kiện phiên bản, Elasticsearch không thể biết rằng B đang ghi từ một bản đọc cũ. Optimistic locking bổ sung điều kiện để thao tác của B bị từ chối sau khi A đã cập nhật.

## 2. Optimistic locking khác pessimistic locking

Optimistic locking giả định xung đột không xảy ra thường xuyên. Nhiều request có thể đọc cùng document mà không cần khóa trước. Khi ghi, mỗi request kiểm tra xem document có còn ở phiên bản đã đọc hay không.

Pessimistic locking giữ khóa trước khi đọc hoặc sửa để ngăn request khác đồng thời thay đổi dữ liệu. Elasticsearch không cung cấp transaction lock kiểu cơ sở dữ liệu quan hệ cho một luồng đọc-sửa-ghi tùy ý. Với document Elasticsearch, optimistic concurrency control thường là cách phù hợp hơn.

| Tiêu chí | Optimistic locking | Pessimistic locking |
|---|---|---|
| Thời điểm kiểm tra | Khi ghi | Trước hoặc trong lúc sửa |
| Khóa tài nguyên | Không giữ khóa ứng dụng trong thời gian đọc-sửa | Cần cơ chế khóa hoặc điều phối riêng |
| Khi có xung đột | Một thao tác bị từ chối; ứng dụng xử lý lại | Request khác phải chờ hoặc không lấy được khóa |
| Phù hợp | Đọc nhiều, ghi ít, thời gian xử lý ngắn | Tranh chấp cao và có hệ thống khóa phù hợp |
| Hạn chế | Cần xử lý conflict ở ứng dụng | Tăng điều phối, nguy cơ nghẽn hoặc deadlock ở tầng khóa |

Optimistic locking chỉ bảo vệ một document trong một thao tác có điều kiện. Nó không tạo transaction nhiều document và không bảo đảm các cập nhật trên nhiều index cùng thành công hoặc cùng rollback.

## 3. Metadata phiên bản của Elasticsearch

Elasticsearch trả về một số metadata sau khi đọc hoặc ghi document:

| Metadata | Ý nghĩa |
|---|---|
| **_version** | Bộ đếm version nội bộ của document |
| **_seq_no** | Sequence number của thao tác gần nhất trên document |
| **_primary_term** | Primary term của shard primary thực hiện thao tác |

_version và cặp _seq_no/_primary_term không phải cùng một giá trị và không thể thay thế cho nhau.

Elasticsearch gán sequence number cho mỗi thao tác trên primary shard. Sequence number tăng theo thứ tự thao tác; primary term phân biệt các thế hệ primary shard. Cặp sequence number và primary term xác định chính xác lần thay đổi mà ứng dụng đã đọc.

Để chỉ cập nhật khi document chưa bị thay đổi kể từ lúc đọc, request gửi **if_seq_no** và **if_primary_term**. Nếu một trong hai giá trị không khớp, Elasticsearch trả HTTP 409 với lỗi version conflict.

Optimistic concurrency control yêu cầu index còn duy trì sequence number. Nếu index được tạo với cấu hình tắt sequence number, Elasticsearch không thể áp dụng điều kiện if_seq_no/if_primary_term cho index đó. Đây không phải cấu hình mặc định; hãy kiểm tra index settings trước khi thiết kế luồng ghi có điều kiện.

Ví dụ response khi đọc document:

~~~http
GET products/_doc/P-100
~~~

~~~json
{
  "_index": "products",
  "_id": "P-100",
  "_version": 4,
  "_seq_no": 27,
  "_primary_term": 3,
  "found": true,
  "_source": {
    "name": "Mechanical Keyboard",
    "stock": 10
  }
}
~~~

Trong ví dụ, ứng dụng cần giữ cặp 27 và 3 nếu muốn cập nhật theo đúng trạng thái vừa đọc. Không lấy _version bằng 4 rồi truyền nhầm vào if_seq_no.

## 4. Cách 1: dùng thuộc tính @Version

Spring Data Elasticsearch nhận diện thuộc tính được đánh dấu bằng **org.springframework.data.annotation.Version**. Thuộc tính này ánh xạ metadata **_version** của Elasticsearch; nó không phải một field nghiệp vụ thông thường trong _source.

Với Spring Data Elasticsearch hiện hành, dùng kiểu **Long** cho thuộc tính version. Mapping converter xử lý metadata version của Elasticsearch dưới dạng long. Không tự tăng giá trị version trước khi gọi save() và không để người dùng sửa thuộc tính này như một trường nghiệp vụ.

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.elasticsearch.annotations.Document;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private int stock;

    @Version
    private Long version;

    public Product() {
    }

    public Product(String id, String name, int stock) {
        this.id = id;
        this.name = name;
        this.stock = stock;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getStock() {
        return stock;
    }

    public void setStock(int stock) {
        this.stock = stock;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

Spring Data đọc metadata version từ Elasticsearch và điền vào thuộc tính entity. Khi lưu một entity đã có version, Spring Data gửi điều kiện version phù hợp. Elasticsearch chỉ chấp nhận thao tác nếu version vẫn khớp; nếu document đã được cập nhật ở nơi khác, thao tác sẽ thất bại.

@Version còn tham gia vào cơ chế xác định entity mới. Một version property chưa được khởi tạo có thể được dùng để nhận diện entity mới thay vì chỉ dựa vào ID. Vì vậy, nên để Spring Data quản lý thuộc tính này và kiểm tra trạng thái sau khi insert/save.

## 5. Minh họa xung đột với @Version

Giả sử hai luồng cùng đọc một sản phẩm:

~~~java
Product firstRead = repository.findById("P-100").orElseThrow();
Product secondRead = repository.findById("P-100").orElseThrow();

firstRead.setStock(8);
Product saved = repository.save(firstRead);

secondRead.setStock(7);
repository.save(secondRead); // OptimisticLockingFailureException
~~~

Luồng đầu tiên lưu thành công và Elasticsearch tăng metadata version. Luồng thứ hai vẫn giữ version cũ, vì vậy thao tác ghi bị từ chối. Spring Data chuyển lỗi xung đột thành OptimisticLockingFailureException.

Điểm quan trọng là hai bản entity được đọc ở hai thời điểm khác nhau nhưng có cùng version ban đầu. Nếu lần ghi đầu đã thay đổi document, bản entity thứ hai trở thành stale. Spring Data không tự hợp nhất hai thay đổi nghiệp vụ.

## 6. Cách 2: dùng SeqNoPrimaryTerm

Elasticsearch cung cấp optimistic concurrency control dựa trên **_seq_no** và **_primary_term**. Spring Data Elasticsearch biểu diễn cặp này bằng kiểu:

**org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm**

Khi entity có thuộc tính kiểu SeqNoPrimaryTerm, Spring Data tự điền giá trị này khi đọc document bằng các thao tác như get hoặc search. Khi thuộc tính có giá trị hợp lệ và entity được index lại, cặp metadata sẽ được gửi đến Elasticsearch làm điều kiện ghi.

Thuộc tính này được Spring Data xem như transient một cách ngầm định; nó không được ghi vào mapping hoặc _source. Không cần thêm @Field để tạo field trong index.

Ví dụ:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private int stock;

    private SeqNoPrimaryTerm seqNoPrimaryTerm;

    public Product() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getStock() {
        return stock;
    }

    public void setStock(int stock) {
        this.stock = stock;
    }

    public SeqNoPrimaryTerm getSeqNoPrimaryTerm() {
        return seqNoPrimaryTerm;
    }
}
~~~

Đọc, sửa và lưu bằng ElasticsearchOperations:

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ElasticsearchOperations operations;

    public ProductService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public Product rename(String id, String newName) {
        Product product = operations.get(id, Product.class);
        if (product == null) {
            throw new IllegalArgumentException("Product not found: " + id);
        }

        product.setName(newName);

        return operations.save(product);
    }
}
~~~

Khi operations.get() đọc document, Spring Data điền SeqNoPrimaryTerm vào entity. operations.save() sử dụng token đó cho thao tác index. Nếu document đã thay đổi kể từ lúc đọc, thao tác sẽ thất bại với OptimisticLockingFailureException.

Không tạo một entity mới chỉ từ ID và các field nghiệp vụ rồi mong Spring Data tự biết token của bản document cũ. Entity mới như vậy không mang cặp sequence number/primary term. Hãy giữ entity được đọc từ Elasticsearch hoặc chuyển token cùng entity qua toàn bộ luồng xử lý.

## 7. So sánh @Version và SeqNoPrimaryTerm

| Tiêu chí | @Version | SeqNoPrimaryTerm |
|---|---|---|
| Metadata Elasticsearch | _version | _seq_no và _primary_term |
| Kiểu thuộc tính | Long | SeqNoPrimaryTerm |
| Vai trò | Version nội bộ của document | Token xác định lần thay đổi gần nhất |
| Cách Spring Data đọc | Từ metadata version trong response | Từ sequence number và primary term trong response |
| Ghi có điều kiện | Theo version property | Theo cặp sequence number/primary term |
| Dữ liệu trong _source | Không phải field nghiệp vụ trong source | Không; thuộc tính được xem là transient |
| Lỗi xung đột | OptimisticLockingFailureException | OptimisticLockingFailureException |

Nếu mục tiêu là áp dụng trực tiếp optimistic concurrency control theo cơ chế hiện hành của Elasticsearch, SeqNoPrimaryTerm là cách biểu diễn rõ ràng cặp token mà Elasticsearch yêu cầu. @Version vẫn hữu ích khi ứng dụng và mô hình Spring Data đang dùng version metadata nội bộ.

Chọn một token làm cơ chế kiểm soát chính cho một luồng ghi. Không tự gán, tăng hoặc đồng bộ thủ công hai loại token. Nếu hệ thống có nhiều ứng dụng cùng ghi một index, cần thống nhất cơ chế giữa tất cả writer; một writer bỏ qua điều kiện phiên bản vẫn có thể ghi đè dữ liệu.

## 8. Dùng Repository và ElasticsearchOperations

Spring Data Elasticsearch cung cấp hai cách thao tác phổ biến:

- Repository phù hợp với CRUD và truy vấn theo domain abstraction.
- ElasticsearchOperations phù hợp khi cần kiểm soát rõ index, query, metadata hoặc API nâng cao.

Repository:

~~~java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

Service dùng repository:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product changeStock(String id, int newStock) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        product.setStock(newStock);
        return repository.save(product);
    }
}
~~~

Nếu entity có thuộc tính version/token được Spring Data hỗ trợ và entity được đọc đầy đủ từ Elasticsearch, thao tác save có thể mang điều kiện optimistic locking. Tránh chuyển entity thành DTO rồi tạo lại entity mà quên token.

Với repository tùy biến, hãy kiểm tra implementation của phương thức cập nhật. Một method dùng custom query, bulk update hoặc update-by-query không tự động có cùng semantics với việc đọc entity rồi gọi save().

## 9. Xung đột được phát hiện ở thời điểm ghi

Giả sử document được đọc với:

- _seq_no = 27
- _primary_term = 3

Hai service A và B cùng đọc cặp token này. A lưu thành công; document chuyển sang sequence number 28. Khi B gửi token 27/3, Elasticsearch từ chối vì trạng thái hiện tại không còn khớp.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant ES as Elasticsearch
    participant B as Service B
    A->>ES: GET document (seq=27, term=3)
    B->>ES: GET document (seq=27, term=3)
    A->>ES: PUT if_seq_no=27, if_primary_term=3
    ES-->>A: 200 OK, seq_no=28
    B->>ES: PUT if_seq_no=27, if_primary_term=3
    ES-->>B: 409 Version conflict
    B->>ES: GET document mới nhất
    ES-->>B: Dữ liệu và token mới
    B->>B: Áp dụng lại ý định nghiệp vụ
    B->>ES: PUT với token mới
    ES-->>B: 200 OK nếu không có xung đột mới
~~~

Xung đột không có nghĩa Elasticsearch bị lỗi hoặc mất kết nối. Đây là kết quả bảo vệ dữ liệu có chủ đích: hệ thống ngăn bản ghi dựa trên trạng thái cũ ghi đè trạng thái mới.

## 10. Bắt và xử lý OptimisticLockingFailureException

Spring Data sử dụng exception thuộc Spring DAO abstraction:

**org.springframework.dao.OptimisticLockingFailureException**

Service có thể bắt lỗi này để chuyển thành kết quả phù hợp với nghiệp vụ:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public Product updateName(String id, String name) {
    Product product = repository.findById(id)
        .orElseThrow(() -> new IllegalArgumentException("Product not found"));

    product.setName(name);

    try {
        return repository.save(product);
    } catch (OptimisticLockingFailureException ex) {
        throw new ResponseStatusException(
            HttpStatus.CONFLICT,
            "Product was changed by another request. Reload and try again.",
            ex
        );
    }
}
~~~

Với HTTP API, status 409 Conflict thường phù hợp để báo client rằng dữ liệu đã thay đổi. Response có thể yêu cầu client tải lại bản mới và xác nhận lại thao tác.

Không chuyển mọi exception thành 409. Chỉ ánh xạ lỗi optimistic locking; lỗi mapping, authorization, timeout, unavailable cluster và lỗi validation cần được xử lý theo nguyên nhân riêng.

## 11. Retry đúng cách: đọc lại rồi áp dụng lại ý định

Retry an toàn phải thực hiện lại toàn bộ chu trình:

1. Đọc document mới nhất.
2. Kiểm tra điều kiện nghiệp vụ trên trạng thái mới.
3. Áp dụng lại ý định của người dùng hoặc event.
4. Lưu bằng token mới.
5. Nếu tiếp tục xung đột, dừng sau số lần thử giới hạn.

Ví dụ, người dùng yêu cầu tăng số lượng tồn kho thêm 3. Sau conflict, ứng dụng phải đọc stock mới rồi cộng thêm 3. Không được giữ giá trị stock cũ đã tính từ lần đọc đầu.

~~~java
public Product increaseStock(String id, int delta) {
    int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Product current = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        int nextStock = current.getStock() + delta;
        if (nextStock < 0) {
            throw new IllegalStateException("Stock cannot be negative");
        }

        current.setStock(nextStock);

        try {
            return repository.save(current);
        } catch (OptimisticLockingFailureException ex) {
            if (attempt == maxAttempts) {
                throw ex;
            }
        }
    }

    throw new IllegalStateException("Unreachable retry state");
}
~~~

Đây là ví dụ minh họa retry đồng bộ đơn giản. Trong production, cân nhắc thêm backoff có jitter, timeout tổng, metrics và giới hạn retry theo loại command. Không retry vô hạn khi một document đang có tranh chấp cao.

## 12. Khi nào không được retry tự động?

Không phải mọi conflict đều có thể tự động hợp nhất.

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Tăng/giảm counter theo delta | Có thể đọc lại và áp dụng delta nếu nghiệp vụ cho phép |
| Thay đổi một field độc lập | Có thể merge field nếu không vi phạm invariant |
| Hai người sửa cùng tên hoặc địa chỉ | Báo conflict để người dùng chọn dữ liệu |
| Đặt hàng làm thay đổi tồn kho và trạng thái thanh toán | Kiểm tra lại toàn bộ invariant trước khi retry |
| Ghi đè toàn bộ document từ form cũ | Không retry nguyên document; cần tải bản mới và merge |
| Event đến sai thứ tự | Kiểm tra event sequence/version và từ chối event cũ |

Ví dụ: nếu một request đổi trạng thái đơn hàng từ PENDING sang CANCELLED, trong khi request khác đã đổi thành PAID, không nên tự động đọc trạng thái mới rồi vẫn áp dụng CANCELLED. Phải chạy lại quy tắc chuyển trạng thái để xác định thao tác có còn hợp lệ hay không.

## 13. Dùng REST API với if_seq_no và if_primary_term

Elasticsearch Index API nhận hai tham số để ghi có điều kiện:

~~~http
PUT products/_doc/P-100?if_seq_no=27&if_primary_term=3
Content-Type: application/json

{
  "name": "Mechanical Keyboard",
  "stock": 8
}
~~~

Nếu document vẫn ở đúng cặp 27/3, thao tác thành công và response trả token mới. Nếu document đã thay đổi, Elasticsearch trả lỗi 409.

Response thành công có dạng:

~~~json
{
  "_index": "products",
  "_id": "P-100",
  "_version": 5,
  "_seq_no": 28,
  "_primary_term": 3,
  "result": "updated"
}
~~~

Nếu dùng Search API để đọc nhiều document và cần token cho từng hit, đặt **seq_no_primary_term=true** trong search request. Với Spring Data entity có thuộc tính SeqNoPrimaryTerm, framework hỗ trợ đọc metadata này và điền vào entity.

~~~http
POST products/_search
Content-Type: application/json

{
  "seq_no_primary_term": true,
  "query": {
    "ids": {
      "values": ["P-100"]
    }
  }
}
~~~

## 14. Tích hợp token tường minh với IndexQuery

Trong một số luồng xử lý, ứng dụng đã có object và token tách biệt. Spring Data Elasticsearch cung cấp **IndexQueryBuilder.withSeqNoPrimaryTerm(...)** để gắn cặp metadata vào thao tác index.

~~~java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.IndexQuery;
import org.springframework.data.elasticsearch.core.query.IndexQueryBuilder;
import org.springframework.data.elasticsearch.core.query.SeqNoPrimaryTerm;

public void saveWithToken(
        ElasticsearchOperations operations,
        Product updatedProduct,
        SeqNoPrimaryTerm token) {

    IndexQuery indexQuery = new IndexQueryBuilder()
        .withId(updatedProduct.getId())
        .withObject(updatedProduct)
        .withSeqNoPrimaryTerm(token)
        .build();

    operations.index(
        indexQuery,
        IndexCoordinates.of("products")
    );
}
~~~

Token phải là cặp lấy từ chính document và chính lần đọc mà dữ liệu cập nhật dựa vào. Không tự tạo SeqNoPrimaryTerm từ giá trị đoán, từ _version, hoặc từ một document khác.

IndexQueryBuilder cũng có withVersion(Long) cho metadata version. Dùng đúng API tương ứng với cơ chế đã chọn; không truyền _version vào withSeqNoPrimaryTerm.

## 15. Conditional update và script update

Index toàn bộ document phù hợp khi ứng dụng đã đọc entity, thay đổi nhiều field và lưu lại. Nếu chỉ cần một phép biến đổi nguyên tử trên document, Elasticsearch Update API có thể giảm vòng đọc-ghi từ client.

Ví dụ tăng counter bằng script:

~~~http
POST products/_update/P-100
Content-Type: application/json

{
  "script": {
    "source": "ctx._source.stock += params.delta",
    "params": {
      "delta": 3
    }
  }
}
~~~

Script chạy trên document hiện tại ở Elasticsearch, vì vậy tránh được việc client đọc stock cũ rồi gửi lại toàn bộ document. Tuy nhiên, thao tác này không tự làm cho mọi business rule trở nên đúng. Cần kiểm tra điều kiện trước khi cập nhật:

~~~http
POST products/_update/P-100
Content-Type: application/json

{
  "script": {
    "source": "if (ctx._source.stock + params.delta < 0) { throw new IllegalArgumentException('stock cannot be negative'); } ctx._source.stock += params.delta",
    "params": {
      "delta": -2
    }
  }
}
~~~

Nếu cần bảo vệ thao tác dựa trên snapshot mà client đã đọc, gửi thêm if_seq_no và if_primary_term trong Update API. Nếu không cần so khớp snapshot mà chỉ cần một phép biến đổi nguyên tử trên trạng thái hiện tại, script có thể phù hợp hơn.

## 16. retry_on_conflict khác optimistic locking bằng token

Update API hỗ trợ tham số **retry_on_conflict** cho một số tình huống xung đột khi Elasticsearch thực hiện update. Khi có conflict nội bộ, Elasticsearch có thể đọc lại document và chạy lại update script theo số lần cấu hình.

Điều này khác với việc gửi một document đầy đủ dựa trên snapshot cũ:

| Cơ chế | Điều kiện |
|---|---|
| if_seq_no + if_primary_term | Chỉ cập nhật nếu document chưa thay đổi kể từ token đã đọc |
| retry_on_conflict | Elasticsearch thử lại thao tác update khi có version conflict trong quá trình xử lý |
| Retry ở ứng dụng | Ứng dụng đọc lại trạng thái mới, đánh giá lại nghiệp vụ rồi gửi thao tác mới |

Không dùng retry_on_conflict để thay thế kiểm tra nghiệp vụ. Nếu script không an toàn khi chạy lại hoặc kết quả phụ thuộc dữ liệu bên ngoài, retry tự động có thể tạo kết quả không mong muốn.

## 17. Xóa document có điều kiện

Optimistic concurrency control cũng áp dụng cho thao tác delete. Nếu người dùng mở một bản ghi cũ rồi yêu cầu xóa, ứng dụng có thể chỉ xóa khi document vẫn chưa bị thay đổi:

~~~http
DELETE products/_doc/P-100?if_seq_no=27&if_primary_term=3
~~~

Nếu document đã được cập nhật sau lần đọc, Elasticsearch trả 409. Ứng dụng có thể tải lại dữ liệu và yêu cầu xác nhận xóa lần nữa.

Nếu gọi delete theo ID mà không gửi token, thao tác không kiểm tra snapshot mà người dùng đã xem. Hãy phân biệt rõ xóa vô điều kiện theo ID và xóa có điều kiện theo phiên bản.

## 18. Bulk update và các thao tác theo query

Bulk API xử lý nhiều item trong một request, nhưng bulk request không phải transaction. Một item có thể thành công trong khi item khác trả version conflict.

Spring Data Elasticsearch cung cấp IndexQuery và bulkIndex để xây dựng nhiều thao tác index. Nếu từng item cần optimistic locking, hãy gắn token tương ứng vào từng IndexQuery bằng withSeqNoPrimaryTerm.

~~~java
List<IndexQuery> queries = updates.stream()
    .map(update -> new IndexQueryBuilder()
        .withId(update.product().getId())
        .withObject(update.product())
        .withSeqNoPrimaryTerm(update.token())
        .build())
    .toList();

operations.bulkIndex(
    queries,
    IndexCoordinates.of("products")
);
~~~

Khi xử lý bulk result, kiểm tra lỗi theo từng item và lưu lại ID/token của item thất bại. Không retry toàn bộ danh sách nếu chỉ một số item bị conflict.

Với update-by-query hoặc delete-by-query, Elasticsearch có cơ chế version conflict riêng và có thể trả danh sách conflict trong response. Những thao tác này không tương đương với việc một entity Spring Data được đọc, sửa và save bằng token của entity. Nếu nghiệp vụ yêu cầu không ghi đè thay đổi đồng thời, hãy cấu hình xử lý conflict phù hợp và kiểm tra response thay vì giả định optimistic locking tự được áp dụng.

## 19. Reactive Repository và xử lý lỗi bất đồng bộ

Với reactive repository, lỗi optimistic locking được phát ra trong reactive pipeline. Không bắt lỗi như một exception đồng bộ bên ngoài lời gọi repository.

~~~java
public Mono<Product> updateName(String id, String name) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Product not found")
        ))
        .flatMap(product -> {
            product.setName(name);
            return repository.save(product);
        })
        .onErrorMap(
            OptimisticLockingFailureException.class,
            ex -> new ProductConflictException(id, ex)
        );
}
~~~

Nếu muốn retry trong reactive flow, chỉ retry bằng cách thực hiện lại toàn bộ chu trình đọc, kiểm tra và cập nhật. Không dùng toán tử retry đơn giản để subscribe lại cùng một request save với entity/token cũ.

Ví dụ, dùng retryWhen quanh toàn bộ hàm command có logic đọc lại và áp dụng lại delta; đặt số lần retry, backoff và bộ lọc exception rõ ràng. Không retry lỗi validation, authorization hoặc mapping.

## 20. Đưa concurrency token qua HTTP API

Một ứng dụng web thường đọc document ở một request rồi gửi cập nhật ở request khác. Nếu token chỉ nằm trong object server-side, token có thể bị mất khi chuyển qua DTO hoặc session.

Có thể đưa token ra HTTP layer dưới dạng ETag:

~~~http
HTTP/1.1 200 OK
ETag: "27-3"
Content-Type: application/json

{
  "id": "P-100",
  "name": "Mechanical Keyboard",
  "stock": 10
}
~~~

Client gửi lại token khi cập nhật:

~~~http
PUT /api/products/P-100
If-Match: "27-3"
Content-Type: application/json

{
  "name": "Mechanical Keyboard",
  "stock": 8
}
~~~

Server đọc và xác thực ETag, sau đó chuyển thành cặp sequence number/primary term cho thao tác Elasticsearch. Nếu token không còn khớp, trả 409 Conflict hoặc 412 Precondition Failed theo hợp đồng HTTP API đã chọn.

Không để client gửi một giá trị version tùy ý trong JSON body rồi coi đó là bằng chứng quyền truy cập. Token chỉ là điều kiện đồng thời; server vẫn phải kiểm tra authentication, authorization, tenant scope và quyền sửa document.

## 21. Những nguyên nhân thường làm mất optimistic locking

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Entity save không báo conflict | Entity được tạo lại và không có token cũ | Giữ SeqNoPrimaryTerm hoặc version metadata từ lần đọc |
| Token bị null | Projection/DTO không giữ metadata hoặc dữ liệu không đọc từ Elasticsearch | Đọc lại entity đầy đủ hoặc truyền token riêng |
| Search result không có metadata | Query/projection không lấy sequence number và primary term | Kiểm tra seq_no_primary_term và cấu hình mapping/query |
| Ghi thành công nhưng mất thay đổi | Writer khác bỏ qua điều kiện phiên bản | Thống nhất cơ chế OCC cho mọi writer |
| Retry liên tục vẫn conflict | Retry cùng entity cũ hoặc nhiều writer đang tranh chấp cao | Đọc lại, áp dụng lại command, giới hạn retry |
| Dùng sai token | Truyền _version vào nơi cần _seq_no | Phân biệt metadata và kiểu API |
| Bulk chỉ báo lỗi tổng quát | Không kiểm tra từng item | Đọc chi tiết bulk failure theo document ID |
| Update-by-query ghi đè dữ liệu | Kỳ vọng cơ chế entity save tự áp dụng cho query update | Xử lý version conflict theo API update-by-query |
| Xóa được bản ghi đã thay đổi | Delete theo ID không có token | Dùng conditional delete |
| Version property không được cập nhật | Kiểu thuộc tính không tương thích | Với @Version, dùng Long |

## 22. Kiểm thử optimistic locking

Kiểm thử quan trọng nhất là chứng minh hai bản đọc cùng một trạng thái không thể cùng ghi thành công.

Một bài kiểm thử tích hợp:

1. Tạo document với ID cố định.
2. Đọc document hai lần thành hai object độc lập.
3. Thay đổi object A và save thành công.
4. Thay đổi object B dựa trên trạng thái cũ.
5. Xác nhận save B phát sinh OptimisticLockingFailureException.
6. Đọc lại document và xác nhận dữ liệu của A vẫn được giữ.

Ví dụ kiểm thử với JUnit:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void staleEntityCannotOverwriteNewerVersion() {
    Product initial = new Product();
    initial.setId("P-100");
    initial.setName("Keyboard");
    initial.setStock(10);
    repository.save(initial);

    Product first = repository.findById("P-100").orElseThrow();
    Product stale = repository.findById("P-100").orElseThrow();

    first.setStock(8);
    repository.save(first);

    stale.setStock(7);

    assertThatThrownBy(() -> repository.save(stale))
        .isInstanceOf(OptimisticLockingFailureException.class);

    Product persisted = repository.findById("P-100").orElseThrow();
    assertThat(persisted.getStock()).isEqualTo(8);
}
~~~

Chạy test trên Elasticsearch thật hoặc Testcontainers với phiên bản phù hợp. Mock repository không chứng minh được server thực sự gửi và kiểm tra version/sequence token.

## 23. Ma trận tương thích phiên bản

Spring Data Elasticsearch phụ thuộc vào phiên bản Spring Data release train và phiên bản Elasticsearch mà release train đó được xây dựng, kiểm thử.

| Spring Data release train | Spring Data Elasticsearch | Elasticsearch tham chiếu |
|---|---|---|
| 2026.1 | 6.2.x | 9.5.6 |
| 2026.0 | 6.1.x | 9.4.2 |
| 2025.1 | 6.0.x | 9.2.2 |
| 2025.0 | 5.5.x | 8.18.1 |
| 2024.1 | 5.4.x | 8.15.5 |

Các con số trên là phiên bản tham chiếu trong bảng tương thích Spring Data tại thời điểm biên soạn. Khi chọn dependency, dùng Spring Data BOM hoặc dependency management của Spring Boot để giữ các module đồng bộ. Kiểm tra release train hiện hành trước khi nâng cấp.

SeqNoPrimaryTerm đã có từ Spring Data Elasticsearch 4.0. IndexQueryBuilder.withSeqNoPrimaryTerm(...) có từ 4.2. Nếu ứng dụng dùng phiên bản cũ hơn hoặc client/API tùy biến, kiểm tra Javadoc đúng dependency đang chạy thay vì sao chép trực tiếp ví dụ từ bản mới.

## 24. Anti-patterns cần tránh

- Tự tăng thuộc tính @Version bằng code nghiệp vụ.
- Đặt @Version trên kiểu không được Spring Data Elasticsearch hỗ trợ.
- Dùng _version như một alias cho _seq_no.
- Tạo entity mới từ DTO nhưng bỏ mất SeqNoPrimaryTerm.
- Gửi lại nguyên document cũ sau khi nhận conflict.
- Retry vô hạn khi document có tranh chấp cao.
- Bỏ qua lỗi conflict vì cho rằng request đã được xác thực.
- Cho phép một writer cập nhật document mà không có concurrency policy.
- Giả định bulk request là transaction.
- Giả định update-by-query tự sử dụng token của entity.
- Dùng deleteById khi nghiệp vụ yêu cầu xóa có điều kiện theo trạng thái đã đọc.
- Dùng optimistic locking để bảo vệ invariant trải trên nhiều document mà không có cơ chế phối hợp.
- Expose token ra client nhưng không kiểm tra authorization hoặc tenant ownership.

## 25. Quy trình xử lý conflict trong production

Khi một service nhận OptimisticLockingFailureException:

1. Ghi log document ID, index, operation type và correlation ID.
2. Không ghi toàn bộ payload nhạy cảm vào log.
3. Phân loại command có thể merge hay cần người dùng xác nhận.
4. Nếu merge được, đọc lại trạng thái mới nhất.
5. Kiểm tra lại business invariant và quyền sửa.
6. Áp dụng lại delta/command trên trạng thái mới.
7. Gửi thao tác bằng token mới.
8. Giới hạn số lần retry và ghi nhận retry exhaustion.
9. Nếu không thể merge, trả conflict cho client để tải lại và xác nhận.
10. Theo dõi conflict rate theo index, endpoint, service và document type.

Tỷ lệ conflict tăng có thể cho thấy document đang được nhiều luồng ghi đồng thời, API giữ entity quá lâu trước khi save, hoặc mô hình dữ liệu gom quá nhiều field thay đổi độc lập vào một document. Có thể giảm thời gian đọc-sửa-ghi, tách dữ liệu theo aggregate phù hợp hoặc chuyển phép cập nhật đơn giản sang atomic script.

## 26. Checklist triển khai

- [ ] Đã xác định writer nào có thể cập nhật cùng document.
- [ ] Đã chọn rõ @Version hoặc SeqNoPrimaryTerm cho luồng ghi.
- [ ] Nếu dùng @Version, thuộc tính có kiểu Long.
- [ ] Nếu dùng SeqNoPrimaryTerm, entity giữ nguyên token từ lần đọc.
- [ ] Token không bị mất khi chuyển entity qua DTO/service boundary.
- [ ] Mọi writer quan trọng đều tuân thủ concurrency policy.
- [ ] Conflict được ánh xạ thành lỗi nghiệp vụ phù hợp.
- [ ] Retry thực hiện lại toàn bộ chu trình đọc và kiểm tra.
- [ ] Retry có giới hạn, backoff và metrics.
- [ ] Bulk result được kiểm tra theo từng item.
- [ ] Query update/delete có chiến lược conflict riêng.
- [ ] API HTTP hỗ trợ ETag/If-Match nếu client sửa dữ liệu dựa trên bản đọc trước.
- [ ] Có integration test cho hai bản đọc đồng thời.
- [ ] Có dashboard theo dõi conflict rate và retry exhaustion.

## 27. Bài tập thực hành

**Bài 1 — Mô phỏng lost update**

Tạo entity Product có ID, name và stock. Đọc cùng document hai lần, cập nhật từ hai object và quan sát kết quả khi không dùng token so với khi dùng @Version.

**Bài 2 — Dùng SeqNoPrimaryTerm**

Thêm thuộc tính SeqNoPrimaryTerm vào entity. Đọc bằng ElasticsearchOperations.get(), thay đổi một field rồi save. Xác nhận metadata token được tự động điền và không xuất hiện trong _source.

**Bài 3 — Kiểm thử stale token**

Đọc hai bản entity, save bản thứ nhất rồi save bản thứ hai. Xác nhận bản thứ hai nhận OptimisticLockingFailureException.

**Bài 4 — Retry theo delta**

Viết method tăng stock theo delta. Khi conflict, đọc lại document, áp dụng delta và giới hạn tối đa ba lần retry.

**Bài 5 — Conditional delete**

Đọc document kèm _seq_no và _primary_term, cập nhật document ở một luồng khác rồi thử delete bằng token cũ. Xác nhận Elasticsearch trả 409.

**Bài 6 — Kiểm tra bulk**

Tạo nhiều IndexQuery, trong đó một số item có token cũ. Đọc chi tiết kết quả bulk và chỉ xử lý lại item bị conflict.

**Bài 7 — ETag trong REST API**

Trả ETag từ cặp sequence number/primary term. Yêu cầu client gửi If-Match khi cập nhật và trả 409 hoặc 412 khi token cũ.

## 28. Kết luận

Optimistic locking ngăn một request ghi đè document dựa trên trạng thái đã lỗi thời. Spring Data Elasticsearch hỗ trợ thuộc tính @Version cho metadata version nội bộ và SeqNoPrimaryTerm cho cặp _seq_no/_primary_term của Elasticsearch.

Khi có conflict, hệ thống đang bảo vệ dữ liệu. Ứng dụng phải quyết định có thể merge ý định cập nhật hay cần yêu cầu người dùng xác nhận. Retry đúng cách luôn bắt đầu bằng việc đọc trạng thái mới nhất, kiểm tra lại business rule rồi mới gửi thao tác với token mới.

## Tài liệu tham khảo chính thức

- [Spring Data Elasticsearch — Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch — SeqNoPrimaryTerm API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/SeqNoPrimaryTerm.html)
- [Spring Data Elasticsearch — IndexQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/query/IndexQueryBuilder.html)
- [Spring Data Elasticsearch — EntityOperations.AdaptableEntity API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/EntityOperations.AdaptableEntity.html)
- [Spring Data Elasticsearch — Version compatibility](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/versions.html)
- [Spring Data Elasticsearch — Dependencies](https://docs.spring.io/spring-data/elasticsearch/reference/data-commons/dependencies.html)
- [Spring Framework — OptimisticLockingFailureException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)
- [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elasticsearch — Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elasticsearch — Update API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-update)
- [Elasticsearch — Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
