# Nạp dữ liệu ban đầu và tránh nạp lặp ngoài ý muốn

Trong module **SPRING_DATA_KEY_VALUE**, ứng dụng lưu entity qua keyspace và ID bằng `KeyValueTemplate`, repository và adapter. Khi khởi động, một ứng dụng có thể cần tạo dữ liệu mẫu, dữ liệu tham chiếu hoặc cấu hình mặc định để các chức năng khác sử dụng. Việc nạp dữ liệu này nên có thời điểm rõ ràng, có thể bật/tắt theo môi trường và có hành vi lặp lại an toàn.

Điểm cần phân biệt là `MapKeyValueAdapter` giữ dữ liệu trong bộ nhớ của tiến trình, còn một backend bền vững có thể giữ dữ liệu qua nhiều lần khởi động. Với Map adapter, dữ liệu có thể cần được nạp lại sau mỗi lần JVM khởi động. Với kho bền vững, seeder chạy mỗi lần khởi động nhưng không được vô tình ghi đè các thay đổi nghiệp vụ hoặc tạo thêm bản ghi mới với ID ngẫu nhiên.

## 1. Các loại dữ liệu nạp ban đầu

Không phải dữ liệu nào cũng nên được nạp theo cùng một cách:

| Loại dữ liệu | Ví dụ | Chiến lược phù hợp |
|---|---|---|
| Dữ liệu demo/test | Khách hàng mẫu, sản phẩm minh họa | Chỉ bật trong profile phát triển hoặc kiểm thử |
| Dữ liệu tham chiếu | Danh mục trạng thái, loại giao dịch, mã vùng | Seed có ID ổn định, chỉ tạo mục còn thiếu hoặc quản lý bằng migration |
| Cấu hình mặc định | Ngưỡng, tùy chọn hệ thống ban đầu | Tạo mặc định khi chưa có, cho phép quản trị viên thay đổi sau đó |
| Dữ liệu nghiệp vụ thật | Khách hàng, đơn hàng, lịch sử giao dịch | Không tự nạp lại như dữ liệu demo; cần quy trình import/migration có kiểm soát |
| Dữ liệu cache có thể tái tạo | Kết quả tổng hợp, lookup cache | Nạp lại từ source of truth hoặc để cache được làm nóng theo nhu cầu |

Trước khi viết seeder, hãy xác định dữ liệu thuộc nhóm nào, ai sở hữu dữ liệu, nó có được phép thay đổi sau khi tạo hay không và hệ thống có cần giữ nó qua restart không.

## 2. Chọn đúng thời điểm nạp dữ liệu

Với ứng dụng Spring Boot, hai extension point thường dùng là `ApplicationRunner` và `CommandLineRunner`. Cả hai chạy sau khi Spring application context được khởi tạo và trước khi ứng dụng phát tín hiệu sẵn sàng hoàn toàn.

| Cơ chế | Thời điểm | Khi phù hợp |
|---|---|---|
| `ApplicationRunner` | Trong giai đoạn chạy startup runner, nhận `ApplicationArguments` đã phân tích | Nạp dữ liệu cần hoàn tất trong quy trình khởi động |
| `CommandLineRunner` | Cùng giai đoạn runner, nhận mảng chuỗi command-line arguments | Công việc startup cần đọc trực tiếp tham số dòng lệnh |
| `ApplicationReadyEvent` | Khi Spring Boot đã phát thông báo ứng dụng sẵn sàng | Công việc tùy chọn cần bắt đầu sau khi ứng dụng chuyển sang trạng thái ready |
| `@PostConstruct` | Trong quá trình khởi tạo bean | Khởi tạo nội bộ đơn giản, không phụ thuộc vào việc toàn bộ ứng dụng đã sẵn sàng |

Với dữ liệu cần có trước khi request nghiệp vụ được xử lý, `ApplicationRunner` thường là lựa chọn rõ ràng. Nếu seeder thất bại và dữ liệu là điều kiện bắt buộc để ứng dụng hoạt động, để exception truyền lên có thể làm startup thất bại, giúp lỗi được phát hiện ngay.

Không đăng ký cùng một seeder ở cả `ApplicationRunner` và `ApplicationReadyEvent`, nếu không nó có thể chạy hai lần trong một lần khởi động. Chọn một điểm vào và kiểm soát nó bằng cấu hình.

## 3. Tạo seeder bằng ApplicationRunner

Ví dụ entity và repository:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Seeder triển khai `ApplicationRunner`:

```java
@Component
@Profile("local")
@ConditionalOnProperty(
        prefix = "app.seed.customers",
        name = "enabled",
        havingValue = "true"
)
public class CustomerDataInitializer implements ApplicationRunner {

    private final CustomerRepository customerRepository;

    public CustomerDataInitializer(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Override
    public void run(ApplicationArguments args) {
        seedIfMissing("seed-customer-001", "Lan Nguyen", "ACTIVE");
        seedIfMissing("seed-customer-002", "Minh Tran", "ACTIVE");
        seedIfMissing("seed-customer-003", "Hoa Le", "SUSPENDED");
    }

    private void seedIfMissing(String id, String name, String status) {
        if (!customerRepository.existsById(id)) {
            customerRepository.save(new Customer(id, name, status));
        }
    }
}
```

Ví dụ sử dụng hai lớp bảo vệ:

- `@Profile("local")` chỉ đăng ký seeder khi profile `local` đang hoạt động.
- `@ConditionalOnProperty` chỉ tạo bean khi thuộc tính bật rõ ràng.

Nếu ứng dụng không dùng Spring Boot, có thể tạo bean khởi tạo theo lifecycle phù hợp của Spring Framework hoặc gọi service nạp dữ liệu từ thành phần điều phối startup. Không nên đưa logic import lớn vào constructor của bean.

## 4. Bật/tắt seeder theo môi trường

Có thể đặt thuộc tính trong `application-local.yml`:

```yaml
app:
  seed:
    customers:
      enabled: true
```

Trong cấu hình mặc định hoặc production, để thuộc tính không tồn tại hoặc đặt `false`:

```yaml
app:
  seed:
    customers:
      enabled: false
```

Khi chạy ứng dụng với profile `local`, seeder chỉ được tạo nếu thuộc tính `enabled` bằng `true`. Ở production, profile và thuộc tính cần được cấu hình riêng theo quy trình triển khai.

Không bật dữ liệu demo trong production chỉ để tránh màn hình trống. Dữ liệu demo có thể gây nhầm lẫn trong báo cáo, làm sai dữ liệu khách hàng thật hoặc tạo ra các tài khoản không được phép tồn tại.

## 5. Vì sao seeder cần idempotent?

Một thao tác idempotent có thể được thực hiện nhiều lần mà không làm thay đổi kết quả cuối theo cách ngoài dự kiến. Seeder thường chạy mỗi lần ứng dụng khởi động; do đó, nếu mỗi lần chạy đều tạo ID mới, dữ liệu sẽ tăng thêm sau mỗi lần restart.

Ví dụ không an toàn:

```java
void seed() {
    customerRepository.save(new Customer(
            UUID.randomUUID().toString(),
            "Lan Nguyen",
            "ACTIVE"
    ));
}
```

Mỗi lần chạy sinh một ID mới. Với backend bền vững, mỗi lần restart có thể tạo thêm một khách hàng mẫu mới.

Nên dùng ID ổn định cho dữ liệu seed:

```java
private void seedIfMissing(String id, String name, String status) {
    if (customerRepository.findById(id).isEmpty()) {
        customerRepository.save(new Customer(id, name, status));
    }
}
```

Khi dùng cùng keyspace và ID, thao tác lưu KeyValue thường ghi vào cùng một vị trí logic. ID ổn định giúp seeder nhận diện cùng một mục dữ liệu qua các lần chạy. Kiểm tra tồn tại trước khi lưu giúp tránh ghi đè giá trị đã được người dùng thay đổi trong trường hợp một tiến trình khởi động đơn lẻ.

## 6. Phân biệt create-if-missing và upsert

Hai chiến lược này có ý nghĩa khác nhau:

| Chiến lược | Hành vi | Khi phù hợp |
|---|---|---|
| Create-if-missing | Chỉ tạo nếu ID chưa tồn tại; giữ nguyên mục đã có | Dữ liệu tham chiếu hoặc cấu hình mặc định có thể được chỉnh sửa |
| Upsert/refresh | Ghi lại dữ liệu seed mỗi lần chạy, có thể ghi đè giá trị hiện tại | Dữ liệu mẫu bất biến hoặc dữ liệu được quản lý hoàn toàn bằng mã nguồn |
| Versioned migration | Áp dụng thay đổi theo phiên bản, ghi nhận migration đã chạy | Dữ liệu tham chiếu có lịch sử thay đổi và cần cập nhật có kiểm soát |

Ví dụ `save` với ID đã tồn tại có thể thay thế giá trị hiện tại tùy semantics của adapter. Vì vậy, không dùng `saveAll(seedData)` mỗi lần khởi động nếu mục tiêu là chỉ bổ sung dữ liệu thiếu. Hãy xác định rõ seeder có quyền ghi đè dữ liệu hay không.

Nếu dữ liệu tham chiếu cần được cập nhật khi phiên bản ứng dụng thay đổi, dùng migration có phiên bản hoặc một quy trình cập nhật tường minh. Không âm thầm biến mọi lần khởi động thành một lần đồng bộ ghi đè.

## 7. Hạn chế của existsById rồi save

Đoạn mã sau dễ đọc và thường đủ cho một seeder chạy đơn luồng trong một JVM:

```java
if (!customerRepository.existsById(id)) {
    customerRepository.save(customer);
}
```

Nhưng hai lời gọi là hai thao tác riêng. Nếu hai instance cùng dùng một backend và cùng chạy seeder, cả hai có thể đồng thời thấy ID chưa tồn tại rồi cùng ghi. Nếu backend dùng ngữ nghĩa upsert, một lần ghi có thể thay thế lần còn lại; với dữ liệu phức tạp, có thể xuất hiện race hoặc trạng thái một phần.

Để bảo đảm duy nhất khi nhiều instance khởi động đồng thời, cần cơ chế mà backend thực hiện nguyên tử, ví dụ:

- Unique constraint hoặc insert-if-absent.
- Conditional write/compare-and-set.
- Transaction và khóa phù hợp.
- Một migration runner hoặc distributed lock có bảo đảm rõ ràng.

Map adapter cục bộ không cung cấp một thao tác tạo duy nhất dùng chung giữa các JVM. Nếu mỗi instance có Map riêng, dữ liệu seed của chúng cũng riêng biệt.

## 8. Khác biệt quan trọng giữa Map adapter và kho bền vững

### Với MapKeyValueAdapter

Map adapter giữ dữ liệu trong bộ nhớ của tiến trình. Khi một JVM mới khởi động và tạo adapter mới, Map thường bắt đầu rỗng. Vì vậy, seeder có thể cần chạy lại ở mỗi lần khởi động để tạo lại dữ liệu tham chiếu hoặc demo.

Đây không phải là nạp lặp vào cùng một kho bền vững: dữ liệu cũ đã mất cùng tiến trình trước. Tuy nhiên, nếu adapter được giữ sống trong cùng tiến trình hoặc context được khởi tạo lại mà vẫn dùng chung adapter, ID ổn định và create-if-missing vẫn hữu ích.

### Với backend bền vững

Dữ liệu tồn tại qua restart, nên seeder sẽ nhìn thấy các mục đã tạo ở lần trước. Nếu không có kiểm tra tồn tại hoặc migration tracking, seeder có thể ghi đè dữ liệu hoặc tạo mục mới nếu ID không ổn định.

### Với nhiều instance

Nếu nhiều instance dùng một backend chung, mỗi instance có thể chạy runner. Cần bảo vệ việc seed bằng một cơ chế dùng chung, hoặc thiết kế seeder sao cho các thao tác insert idempotent và atomic ở backend. Một marker trong Map cục bộ không điều phối được các instance.

## 9. Tách dữ liệu seed khỏi dữ liệu nghiệp vụ do người dùng tạo

Đặt quy ước ID dễ nhận biết cho dữ liệu seed, ví dụ `seed-customer-001`, hoặc đặt chúng trong keyspace riêng nếu mô hình domain cho phép. Điều này giúp:

- Nhận diện bản ghi mẫu khi kiểm tra dữ liệu.
- Tránh trùng ID với dữ liệu do người dùng tạo.
- Dễ dọn dữ liệu demo trong môi trường phát triển.
- Có thể áp dụng chính sách quyền hoặc retention riêng.

Không dùng `deleteAll()` để làm sạch dữ liệu trước khi seed nếu repository đang trỏ tới keyspace chứa dữ liệu thật. `deleteAll()` có thể xóa cả dữ liệu người dùng. Nếu cần reset môi trường demo, hãy giới hạn thao tác vào namespace hoặc ID thuộc quyền sở hữu của seeder và chỉ bật ở profile phù hợp.

## 10. Nạp dữ liệu từ file resource

Khi tập dữ liệu seed lớn hoặc cần chỉnh sửa mà không biên dịch lại mã Java, có thể đặt file trong `src/main/resources` và đọc qua Spring `Resource` abstraction. Ví dụ với JSON và Jackson:

```java
@Component
@Profile("local")
@ConditionalOnProperty(
        prefix = "app.seed.customers",
        name = "enabled",
        havingValue = "true"
)
public class CustomerFileInitializer implements ApplicationRunner {

    private final CustomerRepository repository;
    private final ObjectMapper objectMapper;
    private final Resource seedFile;

    public CustomerFileInitializer(
            CustomerRepository repository,
            ObjectMapper objectMapper,
            ResourceLoader resourceLoader) {
        this.repository = repository;
        this.objectMapper = objectMapper;
        this.seedFile = resourceLoader.getResource(
                "classpath:seed/customers.json");
    }

    @Override
    public void run(ApplicationArguments args) throws IOException {
        try (InputStream input = seedFile.getInputStream()) {
            List<CustomerSeed> rows = objectMapper.readValue(
                    input,
                    new TypeReference<List<CustomerSeed>>() {}
            );

            for (CustomerSeed row : rows) {
                if (!repository.existsById(row.id())) {
                    repository.save(new Customer(
                            row.id(), row.name(), row.status()));
                }
            }
        }
    }
}

record CustomerSeed(String id, String name, String status) {
}
```

Đoạn mã cần các import Jackson, Spring Resource và Java I/O tương ứng. Nếu dùng CSV, nên dùng thư viện parser CSV thay vì `String.split(",")`, vì dữ liệu có thể chứa dấu phẩy được quote, dấu xuống dòng hoặc escape.

File seed cần được kiểm tra schema, encoding, ID trùng và giá trị bắt buộc trước khi ghi. Với tập dữ liệu lớn, hãy đọc theo batch và kiểm soát kích thước batch thay vì nạp toàn bộ file vào heap.

## 11. Kiểm tra dữ liệu trước khi ghi

Seeder cũng là một luồng nhập dữ liệu. Không nên tin rằng file seed luôn hợp lệ. Có thể kiểm tra các điều kiện cơ bản trước khi gọi repository:

```java
private void validate(CustomerSeed row) {
    if (row.id() == null || row.id().isBlank()) {
        throw new IllegalArgumentException("Seed customer id is required");
    }
    if (row.name() == null || row.name().isBlank()) {
        throw new IllegalArgumentException("Seed customer name is required");
    }
}
```

Nên phát hiện ID trùng ngay trong chính file seed trước khi ghi. Nếu cùng một ID xuất hiện hai lần với payload khác nhau, cần quy định rõ dòng nào hợp lệ hoặc dừng startup để tránh kết quả phụ thuộc thứ tự đọc.

Với dữ liệu tham chiếu có quan hệ, cần xác minh bản ghi được tham chiếu đã tồn tại hoặc được nạp trước. Ví dụ, phải nạp danh mục quốc gia trước khi nạp khách hàng phụ thuộc vào mã quốc gia đó.

## 12. Kiểm soát thứ tự giữa các seeder

Nếu nhiều seeder độc lập, có thể dùng `@Order` trên các bean `ApplicationRunner` để quy định thứ tự gọi runner:

```java
@Component
@Order(10)
class ReferenceDataInitializer implements ApplicationRunner {
    @Override
    public void run(ApplicationArguments args) {
        // Nạp danh mục tham chiếu
    }
}

@Component
@Order(20)
class CustomerDataInitializer implements ApplicationRunner {
    @Override
    public void run(ApplicationArguments args) {
        // Nạp khách hàng phụ thuộc danh mục tham chiếu
    }
}
```

`@Order` áp dụng cho thứ tự các runner trong giai đoạn startup; nó không phải cơ chế transaction hoặc dependency graph tổng quát. Nếu các bước có phụ thuộc phức tạp, một `ApplicationRunner` điều phối gọi các seeder theo trình tự rõ ràng sẽ dễ kiểm soát hơn.

Không để nhiều runner cùng ghi một keyspace mà không có quy ước sở hữu dữ liệu. Thứ tự chạy đúng không thể sửa được xung đột nếu hai seeder cùng ghi cùng ID với giá trị khác nhau.

## 13. Xử lý lỗi khi nạp dữ liệu

Trước khi triển khai, quyết định seeder là bắt buộc hay tùy chọn:

| Loại seeder | Khi lỗi | Cách xử lý |
|---|---|---|
| Dữ liệu bắt buộc để ứng dụng hoạt động | Không thể phục vụ request đúng | Cho startup thất bại và ghi log nguyên nhân |
| Dữ liệu demo tùy chọn | Chức năng chính vẫn hoạt động | Có thể tắt seeder hoặc báo lỗi rõ ràng theo chính sách môi trường |
| Import dữ liệu lớn | Có thể đã ghi một phần trước khi lỗi | Ghi nhận tiến độ, hỗ trợ retry và đối chiếu dữ liệu |
| Migration phiên bản | Có nguy cơ schema/data ở trạng thái trung gian | Dùng công cụ migration và cơ chế khóa/transaction phù hợp |

Không bắt exception rồi bỏ qua:

```java
try {
    customerRepository.save(customer);
} catch (Exception ignored) {
    // Không nên: ứng dụng tưởng rằng dữ liệu đã được nạp đầy đủ
}
```

Nếu seeder bắt buộc, hãy để lỗi truyền lên hoặc chuyển thành exception có ngữ cảnh và giữ nguyên cause. Nếu seeder tùy chọn, ghi log có mã dữ liệu, keyspace và nguyên nhân phù hợp; không ghi payload nhạy cảm.

## 14. Nạp một phần và khả năng chạy lại

Nếu seeder ghi 100 bản ghi nhưng thất bại ở bản ghi thứ 60, lần khởi động sau cần xử lý được trạng thái một phần. Cách create-if-missing với ID ổn định có thể bỏ qua 59 bản ghi đã tồn tại và tiếp tục tạo phần còn thiếu.

Tuy nhiên, điều này chỉ an toàn nếu:

- Mỗi ID luôn đại diện cho cùng một bản ghi seed.
- Seeder không ghi đè các bản ghi đã được chỉnh sửa ngoài ý muốn.
- Các bước phụ thuộc đã được xác định.
- Backend không cần transaction nguyên tử cho toàn bộ tập dữ liệu.
- Bản ghi đã ghi không ở trạng thái dở dang mà seeder hiểu nhầm là hoàn tất.

Với một migration nhiều bước, nên có bảng/namespace theo dõi phiên bản và trạng thái, hoặc dùng công cụ migration chuyên dụng. Chỉ ghi marker “đã chạy” sau khi toàn bộ bước hoàn tất theo bảo đảm của backend. Nếu không có transaction, marker có thể được ghi trong khi một phần dữ liệu chưa hoàn thành hoặc ngược lại.

## 15. Seed version và migration dữ liệu tham chiếu

Khi dữ liệu mặc định thay đổi theo phiên bản ứng dụng, cần phân biệt:

- **Seed lần đầu:** tạo các mục chưa tồn tại.
- **Migration:** biến đổi dữ liệu đã tồn tại theo một phiên bản cụ thể.
- **Reconciliation:** đối chiếu dữ liệu hiện tại với quy tắc mong muốn và báo sai lệch.

Ví dụ metadata migration:

```text
keyspace: application-seed-metadata
id: reference-data-v2
fields:
  version: 2
  appliedAt: 2026-11-28T10:00:00Z
```

Metadata trên chỉ là ví dụ về cách biểu diễn; không nên chỉ dựa vào marker nếu cập nhật dữ liệu và marker không nằm trong cùng transaction. Một migration cần có quy tắc chạy lại, kiểm tra trạng thái và cách phục hồi khi lỗi giữa chừng.

Nếu dữ liệu tham chiếu chỉ được bổ sung, create-if-missing có thể đủ. Nếu cần sửa hoặc xóa dữ liệu cũ, migration nên nêu rõ ID nào được thay đổi, giá trị trước/sau và cách bảo toàn thay đổi do quản trị viên tạo.

## 16. Giới hạn transaction với Map adapter

Map adapter trong bộ nhớ không tự cung cấp transaction nhiều entity với rollback như một relational database. Nếu seeder ghi nhiều mục rồi gặp lỗi, những mục đã ghi trước đó có thể vẫn tồn tại trong Map.

Vì vậy:

- Không giả định `@Transactional` tự làm các lệnh Map rollback.
- Thiết kế seeder có thể chạy lại an toàn sau khi ghi một phần.
- Với dữ liệu bắt buộc cần atomic migration, chọn backend có transaction và transaction manager phù hợp.
- Nếu phải xóa dữ liệu khi seed thất bại, chỉ xóa các ID do chính lượt chạy đó tạo và cân nhắc race với writer khác.

Đối với dữ liệu demo trong Map, một chiến lược đơn giản là tạo lại toàn bộ adapter cùng dữ liệu seed khi khởi động môi trường test. Đối với dữ liệu bền vững, nên dùng migration/versioning thay vì xóa toàn keyspace để seed lại.

## 17. Kiểm thử seeder

Seeder cần được kiểm thử độc lập với lifecycle ứng dụng và qua integration test với adapter thực tế.

### Kiểm thử chạy hai lần

```java
@Test
void seedingTwiceDoesNotCreateAdditionalCustomers() {
    CustomerDataInitializer initializer =
            new CustomerDataInitializer(repository);

    initializer.run(null);
    long firstCount = repository.count();

    initializer.run(null);
    long secondCount = repository.count();

    assertEquals(firstCount, secondCount);
}
```

Ví dụ này giả định `ApplicationArguments` không được dùng trong `run` và repository được cấu hình với dữ liệu fixture riêng. Có thể kiểm tra thêm ID và field để xác nhận lần chạy thứ hai không ghi đè thay đổi đã có.

### Kiểm thử giữ nguyên dữ liệu đã tồn tại

```java
@Test
void doesNotOverwriteExistingCustomer() {
    repository.save(new Customer(
            "seed-customer-001", "Edited by operator", "SUSPENDED"));

    initializer.run(null);

    Customer actual = repository.findById("seed-customer-001").orElseThrow();
    assertEquals("Edited by operator", actual.getName());
    assertEquals("SUSPENDED", actual.getStatus());
}
```

Test này xác minh create-if-missing. Nếu yêu cầu của seeder là upsert, kỳ vọng phải khác và cần ghi rõ quyền ghi đè.

### Kiểm thử profile và property

Kiểm tra seeder không được tạo khi profile không phải `local` hoặc `app.seed.customers.enabled=false`. Điều này quan trọng để tránh dữ liệu mẫu được nạp vào môi trường ngoài ý muốn.

### Kiểm thử integration

Khởi tạo Spring context với Map adapter, bật profile/property, xác nhận runner nạp dữ liệu và kiểm tra repository đọc được các ID mong đợi. Với backend bền vững, cần test restart/context mới để xác nhận seeder bỏ qua mục đã tồn tại.

## 18. Lưu ý khi chạy nhiều instance

Trong môi trường có nhiều replica, mỗi instance có thể thực thi `ApplicationRunner`. Nếu backend dùng chung, tất cả có thể chạy seed cùng lúc. `@Profile` và `@ConditionalOnProperty` chỉ bật/tắt theo cấu hình; chúng không tạo khóa phân tán.

Các lựa chọn an toàn hơn gồm:

1. Chạy migration/seed job như một deployment job duy nhất trước khi scale ứng dụng.
2. Dùng backend có insert-if-absent/unique constraint để thao tác tạo là nguyên tử.
3. Dùng distributed lock có lease, timeout và fencing phù hợp khi backend không có primitive khác.
4. Thiết kế mỗi bản ghi seed có ID ổn định và xử lý conflict có chủ đích.

Nếu dùng Map adapter, mỗi replica giữ Map riêng nên seed ở replica A không tạo dữ liệu trong replica B. Để nhiều instance dùng chung dữ liệu, cần một backend dùng chung; seeder phải được thiết kế theo semantics của backend đó.

## 19. Khi nào dùng seeder, khi nào dùng công cụ migration?

| Nhu cầu | Công cụ/chiến lược |
|---|---|
| Dữ liệu demo trong môi trường local | `ApplicationRunner` với profile và property |
| Tạo một số giá trị mặc định nếu chưa có | Seeder idempotent với ID ổn định |
| Bổ sung dữ liệu tham chiếu theo phiên bản | Versioned data migration |
| Thay đổi cấu trúc schema relational | Công cụ migration schema phù hợp như Flyway hoặc Liquibase |
| Import file lớn, có thể chạy lại | Batch import với checkpoint và reconciliation |
| Nạp dữ liệu cho nhiều replica | Job chạy một lần hoặc thao tác atomic/lock ở backend |
| Tạo cache có thể tái tạo | Cache warming hoặc lazy loading |

Không dùng `ApplicationRunner` như một hệ thống migration tổng quát cho mọi thay đổi dữ liệu. Runner phù hợp với công việc startup đơn giản; migration cần lịch sử phiên bản, kiểm soát thứ tự, rollback/recovery và khả năng chạy đúng một lần theo backend.

## 20. Checklist thiết kế nạp dữ liệu ban đầu

| Câu hỏi | Điều cần xác định |
|---|---|
| Dữ liệu thuộc loại nào? | Demo, tham chiếu, cấu hình, nghiệp vụ hay cache |
| Nạp ở thời điểm nào? | `ApplicationRunner`, `CommandLineRunner` hay `ApplicationReadyEvent` |
| Có bật ở production không? | Profile và property rõ ràng, mặc định tắt dữ liệu demo |
| ID có ổn định không? | Tránh UUID mới cho cùng một seed mỗi lần chạy |
| Hành vi là create-if-missing hay upsert? | Quy định rõ có được ghi đè dữ liệu hiện có không |
| Chạy lại có an toàn không? | Test chạy hai lần và test dữ liệu đã được chỉnh sửa |
| Có nhiều instance không? | Job một lần, unique constraint, atomic insert hoặc distributed lock |
| Nạp file lớn không? | Streaming/batch, validation và checkpoint |
| Có phụ thuộc thứ tự? | Orchestrator hoặc `@Order` rõ ràng |
| Có thể lỗi giữa chừng không? | Retry, partial-load recovery và marker phiên bản |
| Backend có transaction không? | Không giả định Map adapter rollback nhiều thao tác |
| Dữ liệu có tồn tại qua restart không? | Phân biệt Map volatile và backend bền vững |

## 21. Quy trình triển khai khuyến nghị

1. Phân loại dữ liệu cần nạp và xác định source of truth.
2. Chọn lifecycle hook phù hợp, thường là `ApplicationRunner` cho dữ liệu bắt buộc trước khi ứng dụng ready.
3. Bật seeder bằng profile/property có chủ đích.
4. Dùng ID ổn định và quy định create-if-missing, upsert hoặc migration.
5. Validate toàn bộ dữ liệu nguồn trước khi ghi nếu có thể.
6. Với dữ liệu có quan hệ, xác định thứ tự nạp và kiểm tra tham chiếu.
7. Thiết kế xử lý partial failure và chạy lại an toàn.
8. Nếu có nhiều instance, dùng cơ chế atomic/lock hoặc job seed riêng.
9. Kiểm thử profile, chạy lặp, dữ liệu đã tồn tại, lỗi giữa chừng và restart.
10. Theo dõi số bản ghi tạo mới, bỏ qua, cập nhật và thất bại; không log payload nhạy cảm.

Nạp dữ liệu ban đầu là một phần của vòng đời ứng dụng và cần được thiết kế như một thao tác nhập dữ liệu có kiểm soát. Với Map adapter, seed thường được tạo lại sau khi tiến trình mới khởi động vì dữ liệu trong heap không bền vững. Với backend bền vững, ID ổn định và create-if-missing giúp tránh ghi đè ngoài ý muốn; với nhiều instance, cần atomic insert, migration job hoặc cơ chế phối hợp ở backend. Hãy tách dữ liệu demo khỏi dữ liệu nghiệp vụ, bật seeder theo môi trường và kiểm thử khả năng chạy lại trước khi đưa vào vận hành.
