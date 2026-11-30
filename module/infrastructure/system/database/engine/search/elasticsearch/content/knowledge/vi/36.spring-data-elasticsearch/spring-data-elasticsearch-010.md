# Kiểm thử tích hợp Spring với Elasticsearch qua Testcontainers

Spring Data Elasticsearch cung cấp repository, mapping và API thao tác với Elasticsearch cho ứng dụng Spring. Để kiểm tra các thành phần này hoạt động đúng khi kết nối với một cụm Elasticsearch thực, ta có thể khởi chạy Elasticsearch trong Docker bằng Testcontainers rồi chạy kiểm thử trên chính container đó.

Bài học này thuộc chương **Spring Data Elasticsearch** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phạm vi thực hành tập trung vào việc kiểm tra tích hợp giữa Spring Boot, Spring Data Elasticsearch và Elasticsearch: cấu hình kết nối, tạo index theo mapping, lưu và truy vấn document, cô lập dữ liệu giữa các test và xử lý những lỗi thường gặp.

## 1. Vì sao cần kiểm thử tích hợp với Elasticsearch?

Unit test phù hợp để kiểm tra logic thuần của một service. Khi mock `ElasticsearchRepository` hoặc `ElasticsearchOperations`, test có thể xác nhận service gọi đúng phương thức, nhưng không kiểm tra được việc Spring Data chuyển object thành document, gửi truy vấn đến Elasticsearch hay diễn giải kết quả trả về.

Một kiểm thử tích hợp với Testcontainers chạy Elasticsearch thật trong container. Nhờ vậy, test có thể phát hiện các lỗi mà mock thường bỏ qua:

- Mapping giữa class Java và document Elasticsearch không đúng.
- Tên field, kiểu dữ liệu hoặc analyzer không khớp với truy vấn.
- Derived query của repository tạo truy vấn không như mong đợi.
- Cấu hình URI, xác thực hoặc phiên bản client không tương thích với server.
- Test tìm kiếm ngay sau khi ghi nhưng chưa refresh index.
- Index không được tạo hoặc mapping không được áp dụng như dự kiến.

Testcontainers giúp mỗi lần chạy test có một môi trường Elasticsearch có thể tạo và hủy tự động. Máy chạy test cần Docker hoặc một Docker-compatible runtime; ứng dụng không cần cài Elasticsearch cố định trên máy.

Nên phân biệt ba lớp kiểm thử:

| Loại kiểm thử | Thành phần cần kiểm tra | Môi trường phù hợp |
|---|---|---|
| Unit test | Quy tắc nghiệp vụ và xử lý dữ liệu của service | Mock dependency |
| Test lát cắt (slice test) | Repository, mapping và cấu hình Spring Data Elasticsearch | `@DataElasticsearchTest` cùng container |
| Integration test | Luồng từ Spring context hoặc service đến Elasticsearch | `@SpringBootTest` cùng container |

Không cần đưa mọi trường hợp nghiệp vụ vào integration test. Hãy giữ phần lớn logic thuần ở unit test và dành integration test cho các điểm phụ thuộc vào hành vi thực tế của Elasticsearch.

## 2. Luồng hoạt động của Testcontainers

Một test điển hình có trình tự sau:

1. JUnit khởi chạy Elasticsearch container.
2. Testcontainers chờ Elasticsearch sẵn sàng nhận kết nối.
3. `@DynamicPropertySource` đăng ký địa chỉ HTTP mà container đã được ánh xạ ra máy host.
4. Spring Boot khởi tạo context và cấu hình Spring Data Elasticsearch bằng địa chỉ đó.
5. Test tạo index, lưu document, refresh index và thực hiện truy vấn.
6. Sau khi test kết thúc, Testcontainers dừng và loại bỏ container.

Có thể hình dung luồng này như sau:

```mermaid
flowchart TD
    A["JUnit test"] --> B["Testcontainers khởi chạy Elasticsearch"]
    B --> C["Container sẵn sàng"]
    C --> D["@DynamicPropertySource đăng ký URI"]
    D --> E["Spring Boot tạo ApplicationContext"]
    E --> F["Repository / ElasticsearchOperations"]
    F --> G["Tạo index, ghi và truy vấn document"]
    G --> H["Assertion"]
    H --> I["Dừng container và dọn dữ liệu"]
```

Địa chỉ và cổng của container thường được ánh xạ động. Vì vậy, không nên ghi cứng `localhost:9200` trong test. Hãy lấy địa chỉ từ `ElasticsearchContainer` rồi đưa vào cấu hình Spring.

## 3. Khai báo dependency

Ví dụ dưới đây dùng Maven với Spring Boot và JUnit Jupiter. Dependency chính của Spring Data Elasticsearch thường đã có trong ứng dụng; hai dependency Testcontainers chỉ cần ở phạm vi test.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-elasticsearch</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>elasticsearch</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Nếu dự án dùng Spring Boot parent hoặc BOM có quản lý phiên bản Testcontainers, có thể bỏ version ở các dependency trên. Nếu dự án không quản lý các phiên bản này, hãy import `org.testcontainers:testcontainers-bom` và chọn một phiên bản Testcontainers tương thích với JUnit và Java của dự án.

Cần giữ tương thích giữa phiên bản Elasticsearch server trong image và phiên bản Elasticsearch Java client do Spring Boot/Spring Data quản lý. Hãy chọn một phiên bản server nằm trong dải được phiên bản Spring Data Elasticsearch của dự án hỗ trợ. Không dùng tag `latest`, vì image có thể thay đổi mà không có thay đổi tương ứng trong mã test.

## 4. Chuẩn bị document và repository

Giả sử ứng dụng quản lý sản phẩm. Ta cần kiểm tra khả năng lưu một sản phẩm, đọc theo ID và tìm sản phẩm theo danh mục.

Khai báo document:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "products-it", createIndex = false)
public class ProductDocument {

    @Id
    private String id;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Double)
    private double price;

    public ProductDocument() {
    }

    public ProductDocument(String id, String name, String category, double price) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public double getPrice() {
        return price;
    }
}
```

Ở ví dụ này:

- `@Document` liên kết class với index `products-it`.
- `@Id` ánh xạ thuộc tính `id` thành document ID.
- `name` là trường `text`, phù hợp cho tìm kiếm toàn văn.
- `category` là trường `keyword`, phù hợp cho lọc và so khớp chính xác.
- `createIndex = false` cho phép test chủ động tạo index và mapping trong từng lần chạy.

Trong ứng dụng thực tế, có thể bật cơ chế tạo index tự động nếu đó là lựa chọn của dự án. Trong test, chủ động tạo index giúp kiểm soát rõ thời điểm và cấu trúc dữ liệu được chuẩn bị.

Repository:

```java
import java.util.List;
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;

public interface ProductRepository
        extends ElasticsearchRepository<ProductDocument, String> {

    List<ProductDocument> findByCategory(String category);
}
```

`findByCategory` là derived query. Spring Data Elasticsearch phân tích tên phương thức để tạo truy vấn dựa trên thuộc tính `category`. Integration test bên dưới sẽ xác nhận phương thức này hoạt động với server thật.

## 5. Viết integration test

Ví dụ sử dụng `@SpringBootTest` để nạp Spring context của ứng dụng và `@Testcontainers` để quản lý vòng đời container.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ProductRepositoryIntegrationTest {

    private static final DockerImageName ELASTICSEARCH_IMAGE =
            DockerImageName.parse(
                    "docker.elastic.co/elasticsearch/elasticsearch:8.12.2");

    @Container
    static final ElasticsearchContainer elasticsearch =
            new ElasticsearchContainer(ELASTICSEARCH_IMAGE)
                    .withEnv("xpack.security.enabled", "false");

    @DynamicPropertySource
    static void registerElasticsearchProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.elasticsearch.uris",
                elasticsearch::getHttpHostAddress);
    }

    @Autowired
    private ProductRepository productRepository;

    @Autowired
    private ElasticsearchOperations operations;

    @BeforeEach
    void recreateIndex() {
        IndexOperations index =
                operations.indexOps(ProductDocument.class);

        if (index.exists()) {
            index.delete();
        }

        index.createWithMapping();
    }

    @Test
    void savesAndFindsProduct() {
        ProductDocument product = new ProductDocument(
                "product-101",
                "Mechanical Keyboard",
                "keyboard",
                89.90);

        productRepository.save(product);

        // Search cần thấy dữ liệu vừa ghi, vì vậy refresh index trước truy vấn.
        operations.indexOps(ProductDocument.class).refresh();

        ProductDocument loaded = productRepository.findById("product-101")
                .orElseThrow();

        assertThat(loaded.getName()).isEqualTo("Mechanical Keyboard");
        assertThat(loaded.getCategory()).isEqualTo("keyboard");

        assertThat(productRepository.findByCategory("keyboard"))
                .extracting(ProductDocument::getId)
                .containsExactly("product-101");
    }
}
```

Một số điểm cần chú ý trong test:

**Container được khai báo static.** Testcontainers khởi chạy một container cho class test và dừng nó sau khi class hoàn tất. Việc này tránh khởi chạy một Elasticsearch mới cho từng phương thức test.

**URI được đăng ký động.** `getHttpHostAddress()` trả về địa chỉ HTTP có cổng được ánh xạ của container. Thuộc tính `spring.elasticsearch.uris` được Spring Boot dùng để cấu hình kết nối. Tên thuộc tính này áp dụng cho cấu hình Spring Boot 3.x; dự án dùng dòng Boot cũ cần đối chiếu tên thuộc tính theo phiên bản đang sử dụng.

**Index được tạo trước mỗi test.** Test xóa index cũ nếu tồn tại rồi tạo lại index cùng mapping từ `ProductDocument`. Mỗi test vì vậy bắt đầu với trạng thái dữ liệu xác định. Nếu chạy test song song hoặc nhiều tiến trình cùng dùng một Elasticsearch, nên tạo tên index riêng cho từng test run để tránh tranh chấp.

**Có lệnh refresh sau khi ghi.** Elasticsearch là hệ thống tìm kiếm near-real-time. Một thao tác ghi thành công không có nghĩa document lập tức xuất hiện trong kết quả tìm kiếm. `findById` dùng thao tác đọc theo ID, trong khi `findByCategory` là truy vấn tìm kiếm. Refresh index trước truy vấn giúp kết quả ổn định và tránh phải chờ refresh interval tự động.

Ví dụ trên cố ý tắt security trong container kiểm thử để tập trung vào mapping và repository. Nếu cần kiểm tra xác thực, hãy cấu hình container với thông tin đăng nhập kiểm thử và đăng ký cả username/password tương ứng trong `DynamicPropertyRegistry`. Không đưa thông tin xác thực của môi trường thật vào test.

## 6. Chọn @DataElasticsearchTest hay @SpringBootTest

Hai annotation phục vụ hai phạm vi khác nhau.

`@DataElasticsearchTest` phù hợp khi chỉ cần kiểm tra lớp truy cập dữ liệu: repository, mapping và các thao tác Elasticsearch được Spring Boot tự cấu hình. Slice test khởi tạo ít bean hơn, thường chạy nhanh và giúp lỗi tập trung vào tầng dữ liệu.

`@SpringBootTest` phù hợp khi muốn kiểm tra một luồng xuyên suốt qua service hoặc các bean cấu hình của ứng dụng. Ví dụ, một service gọi repository, kết hợp dữ liệu trả về rồi xây dựng kết quả nghiệp vụ. Phạm vi context rộng hơn nên thời gian khởi tạo thường lâu hơn.

Cả hai cách đều có thể dùng `@Testcontainers` và `@DynamicPropertySource` để trỏ Spring tới container. Hãy chọn phạm vi nhỏ nhất có thể chứng minh hành vi đang cần kiểm tra.

Một lưu ý về vòng đời: JUnit extension dừng static container sau class test, trong khi Spring TestContext có thể cache `ApplicationContext` để dùng lại giữa các class. Nếu nhiều class dùng chung context nhưng container của class đầu đã dừng, class tiếp theo có thể giữ cấu hình trỏ tới container cũ. Với bộ test lớn, nên quản lý container singleton ở một lớp nền dùng chung trong suốt test suite, hoặc thiết kế vòng đời context/container nhất quán. Không nên xử lý vấn đề này bằng cách thêm `Thread.sleep` hay khởi chạy container tùy tiện trong từng test method.

## 7. Mở rộng phạm vi kiểm thử

Sau khi test CRUD và derived query hoạt động, có thể bổ sung các trường hợp phản ánh đúng cách ứng dụng sử dụng Elasticsearch.

| Nội dung | Điều cần xác nhận |
|---|---|
| Mapping | Kiểu `text`, `keyword`, số, ngày tháng và cấu trúc object được tạo đúng |
| Derived query | Phương thức repository lọc, sắp xếp và phân trang trả về kết quả đúng |
| Custom query | Query JSON hoặc query builder tạo kết quả đúng trên server |
| Analyzer | Văn bản được phân tích theo analyzer đã khai báo |
| Sorting và pagination | Thứ tự và giới hạn kết quả ổn định |
| Serialization | Kiểu dữ liệu Java được ghi và đọc lại đúng |
| Index lifecycle | Index, alias hoặc mapping được tạo và xóa đúng theo quy trình của ứng dụng |
| Lỗi kết nối | Ứng dụng xử lý được tình huống Elasticsearch không sẵn sàng hoặc trả lỗi |

Ví dụ, nếu ứng dụng dùng `@Query` để tìm theo nhiều điều kiện, hãy kiểm tra ít nhất một trường hợp khớp và một trường hợp không khớp. Với truy vấn toàn văn, dữ liệu test cần có những từ khóa đủ phân biệt để assertion phản ánh đúng analyzer và cách truy vấn.

Đối với sorting, nên tạo nhiều document có giá trị sắp xếp khác nhau rồi xác nhận thứ tự ID. Đối với pagination, kiểm tra cả nội dung trang và tổng số phần tử nếu API của ứng dụng cần thông tin đó. Những assertion này giúp phát hiện lỗi mapping hoặc truy vấn mà test chỉ kiểm tra `isNotEmpty()` có thể bỏ sót.

## 8. Cô lập dữ liệu và giữ test ổn định

Elasticsearch không cung cấp cơ chế rollback transaction giống cơ sở dữ liệu quan hệ. Vì vậy, không nên kỳ vọng `@Transactional` sẽ tự hoàn tác document được ghi trong một integration test.

Một số nguyên tắc giúp test có kết quả lặp lại:

- Tạo index riêng cho test hoặc xóa và tạo lại index trước mỗi test.
- Không để một test phụ thuộc vào dữ liệu do test khác tạo.
- Nếu truy vấn có sắp xếp, khai báo tiêu chí sort rõ ràng trước khi dùng `containsExactly`.
- Refresh index khi cần kiểm tra kết quả search ngay sau thao tác ghi.
- Dùng image có version cố định và tương thích với Spring Data Elasticsearch.
- Không dùng chung index test với ứng dụng đang chạy hoặc dữ liệu của developer khác.
- Tránh bật chế độ reuse container trên máy CI nếu không có quy trình quản lý trạng thái rõ ràng.

Khi cần chạy test song song, việc chỉ dùng một tên index cố định có thể khiến hai test xóa hoặc ghi dữ liệu của nhau. Hãy đưa một hậu tố duy nhất theo test run vào tên index, hoặc tắt song song cho nhóm test dùng chung index.

## 9. Chạy test trong môi trường phát triển và CI

Trước khi chạy, Docker daemon phải hoạt động và user chạy test phải có quyền truy cập Docker. Lần đầu chạy, Docker có thể cần tải image Elasticsearch nên thời gian thực thi lâu hơn những lần sau.

Với tên class `ProductRepositoryIntegrationTest`, Maven Surefire thường nhận diện class này như một test thông thường:

```bash
./mvnw -Dtest=ProductRepositoryIntegrationTest test
```

Để chạy toàn bộ test:

```bash
./mvnw test
```

Trên Windows PowerShell, có thể dùng wrapper tương ứng:

```powershell
mvnw.cmd -Dtest=ProductRepositoryIntegrationTest test
```

Nếu dự án đặt tên integration test theo hậu tố `*IT`, hãy cấu hình Maven Failsafe để chạy nhóm đó trong pha `integration-test` và `verify`, sau đó dùng:

```bash
./mvnw verify
```

Trong CI, runner cần có Docker hoặc dịch vụ container tương thích. Nên chạy nhóm integration test ở một job có tài nguyên phù hợp, vì Elasticsearch cần bộ nhớ và thời gian khởi động lớn hơn một mock thông thường. Giữ log container khi test thất bại sẽ giúp phân biệt lỗi khởi động server, lỗi kết nối và lỗi assertion.

## 10. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không kết nối được Elasticsearch | Docker chưa chạy, container chưa sẵn sàng hoặc URI sai | Kiểm tra log container và giá trị `spring.elasticsearch.uris` |
| Kết nối thất bại do xác thực | Server bật security nhưng test không gửi thông tin đăng nhập phù hợp | Kiểm tra cấu hình security của container và properties Spring |
| Index không tồn tại | Index chưa được tạo hoặc tên index trong entity khác tên index test | Kiểm tra `@Document` và bước `createWithMapping()` |
| Truy vấn không tìm thấy document vừa lưu | Index chưa refresh hoặc truy vấn không khớp mapping | Refresh index rồi kiểm tra kiểu field và điều kiện truy vấn |
| Lỗi mapping khi tạo index | Annotation hoặc mapping không hợp lệ với phiên bản server | Kiểm tra phản hồi Elasticsearch và mapping được sinh ra |
| Test chạy riêng thì qua, chạy cả suite thì lỗi | Dữ liệu hoặc index bị dùng chung; context cache trỏ tới container đã dừng | Kiểm tra vòng đời container, context và tên index |
| Test lỗi sau khi nâng phiên bản image | Server mới không tương thích với client hoặc mapping hiện tại | Đối chiếu phiên bản Spring Data, Java client và Elasticsearch server |

Không nên khắc phục lỗi kết nối bằng cách tăng timeout hoặc thêm thời gian chờ một cách máy móc. Trước tiên hãy xác định container đã sẵn sàng chưa, Spring đang nhận URI nào và Elasticsearch có chấp nhận giao thức/xác thực mà client sử dụng hay không.

## 11. Quy trình thực hành đề xuất

Có thể triển khai bài kiểm thử theo trình tự sau:

1. Chọn phiên bản Elasticsearch tương thích với phiên bản Spring Data Elasticsearch của ứng dụng.
2. Thêm dependency Testcontainers cho Elasticsearch và JUnit Jupiter.
3. Khai báo một document và repository đại diện cho dữ liệu ứng dụng.
4. Tạo container với image cố định, sau đó đăng ký URI bằng `@DynamicPropertySource`.
5. Tạo index từ mapping của document trong bước chuẩn bị test.
6. Kiểm tra ghi, đọc theo ID và một truy vấn tìm kiếm thực tế.
7. Bổ sung refresh, dọn dữ liệu và chiến lược index riêng để test chạy độc lập.
8. Chạy test trong CI có Docker và lưu log khi thất bại.

Một bài integration test tốt phải chứng minh được hành vi mà ứng dụng phụ thuộc vào: Spring tạo đúng kết nối, mapping phù hợp, repository gửi truy vấn đúng và kết quả thực tế đáp ứng kỳ vọng. Testcontainers cung cấp Elasticsearch có thể tái tạo cho quá trình xác minh đó, giúp phát hiện lỗi tích hợp sớm trước khi triển khai ứng dụng.

