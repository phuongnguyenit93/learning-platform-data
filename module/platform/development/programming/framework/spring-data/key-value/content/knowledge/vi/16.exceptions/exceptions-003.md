# KeyValuePersistenceExceptionTranslator và UncategorizedKeyValueException

Khi thao tác với kho khóa–giá trị thất bại, adapter có thể phát sinh exception từ thư viện backend hoặc từ chính quá trình xử lý dữ liệu. Spring Data KeyValue dùng `KeyValuePersistenceExceptionTranslator` để chuyển các lỗi runtime phù hợp sang hệ thống exception chung của Spring DAO. Khi không thể xác định một nhóm lỗi cụ thể hơn, `UncategorizedKeyValueException` là loại exception dành cho lỗi KeyValue chưa được phân loại rõ.

Trong `SPRING_DATA_KEY_VALUE`, cơ chế này tạo ranh giới giữa exception riêng của adapter/backend và exception mà tầng Repository hoặc service có thể xử lý. Nó giúp ứng dụng làm việc với hệ thống `DataAccessException` thống nhất, nhưng không xóa mất nguyên nhân gốc. Khi nhận một lỗi chưa phân loại, cần đọc message, cause và root cause để xác định lỗi thật sự.

## 1. Vì sao cần dịch exception?

Mỗi backend có thể sử dụng thư viện và kiểu exception riêng. Một lỗi kết nối, lỗi dữ liệu, lỗi thao tác hoặc lỗi trạng thái có thể mang kiểu exception khác nhau giữa các adapter. Nếu tầng nghiệp vụ phải hiểu toàn bộ các exception riêng của từng backend, mã ứng dụng sẽ phụ thuộc chặt vào công nghệ lưu trữ.

Spring DAO cung cấp một hệ thống exception chung dựa trên `DataAccessException`. `PersistenceExceptionTranslator` định nghĩa hợp đồng để chuyển một `RuntimeException` thành exception trong hệ thống này nếu có thể.

Lợi ích chính:

- **Giảm phụ thuộc backend:** service có thể bắt nhóm `DataAccessException` thay vì phải biết mọi exception từ thư viện adapter.
- **Giữ ngữ nghĩa lỗi:** các lỗi đã nhận diện có thể được chuyển thành loại cụ thể hơn, ví dụ lỗi truy xuất hoặc lỗi trùng key khi implementation cung cấp mapping tương ứng.
- **Giữ nguyên nguyên nhân:** exception được dịch thường giữ exception gốc làm `cause`, giúp chẩn đoán sâu hơn.
- **Tạo điểm mở rộng:** ứng dụng hoặc adapter có thể cung cấp translator tùy chỉnh khi cần quy tắc ánh xạ riêng.

Exception translation không phải retry, rollback hay sửa dữ liệu. Nó chỉ thay đổi cách lỗi được biểu diễn ở ranh giới Spring Data.

## 2. Hợp đồng `PersistenceExceptionTranslator`

`KeyValuePersistenceExceptionTranslator` triển khai interface `PersistenceExceptionTranslator` trong Spring DAO. Phương thức chính là:

```java
DataAccessException translateExceptionIfPossible(RuntimeException exception);
```

Kết quả có thể là:

- Một `DataAccessException` nếu translator nhận diện và chuyển được exception.
- `null` nếu translator không xử lý exception đó; khi đó cơ chế gọi có thể tiếp tục ném exception runtime ban đầu.

Việc trả về `null` là một phần của hợp đồng. Vì vậy, không nên giả định mọi `RuntimeException` đều được chuyển thành `UncategorizedKeyValueException`.

```mermaid
flowchart TD
    A[RuntimeException từ thao tác lưu trữ] --> B[PersistenceExceptionTranslator]
    B --> C{Có thể dịch exception?}
    C -->|Có| D[DataAccessException]
    C -->|Không| E[Trả về null]
    D --> F[Caller nhận exception đã dịch]
    E --> G[Caller tiếp tục nhận exception gốc]
```

Hợp đồng translator cho phép nhiều implementation tham gia. Một adapter có thể cung cấp translator riêng để nhận diện exception của thư viện backend, trong khi translator chung của KeyValue cung cấp cách chuyển đổi cơ bản cho hạ tầng KeyValue.

## 3. Vai trò của `KeyValuePersistenceExceptionTranslator`

`KeyValuePersistenceExceptionTranslator` nằm trong package:

```java
org.springframework.data.keyvalue.core
```

Đây là implementation `PersistenceExceptionTranslator` dành cho các kho key–value. Nhiệm vụ của nó là chuyển runtime exception sang hệ thống `org.springframework.dao` khi có thể.

Trong `KeyValueTemplate`, translator mặc định được sử dụng cho việc chuyển đổi runtime exception phát sinh khi thực thi thao tác với adapter. Template cũng cung cấp cấu hình `setExceptionTranslator(...)` để thay translator mặc định bằng một implementation khác.

Luồng xử lý khái niệm:

1. Repository gọi `KeyValueOperations`.
2. `KeyValueTemplate` thực thi thao tác thông qua `KeyValueAdapter`.
3. Adapter hoặc backend phát sinh `RuntimeException`.
4. Template gọi `translateExceptionIfPossible` trên translator đã cấu hình.
5. Nếu nhận được `DataAccessException`, Template ném exception đã dịch.
6. Nếu translator trả `null`, Template giữ nguyên exception runtime ban đầu.

```mermaid
sequenceDiagram
    participant Repo as Repository
    participant Template as KeyValueTemplate
    participant Translator as KeyValuePersistenceExceptionTranslator
    participant Adapter as KeyValueAdapter
    participant Backend as Backend

    Repo->>Template: gọi thao tác KeyValue
    Template->>Adapter: thực thi đọc/ghi/xóa
    Adapter->>Backend: thao tác backend
    Backend-->>Adapter: RuntimeException
    Adapter-->>Template: RuntimeException
    Template->>Translator: translateExceptionIfPossible(exception)
    alt Translator chuyển được
        Translator-->>Template: DataAccessException
        Template-->>Repo: ném exception đã dịch
    else Không có ánh xạ phù hợp
        Translator-->>Template: null
        Template-->>Repo: ném exception runtime ban đầu
    end
```

Không nên coi translator là nơi duy nhất có thể tạo exception trong toàn bộ luồng. Một số lỗi được phát trực tiếp bởi Template, Repository hoặc validation trước khi gọi adapter; các lỗi đó có thể đã thuộc `DataAccessException` hoặc một loại exception khác ngay từ đầu.

## 4. `UncategorizedKeyValueException` là gì?

`UncategorizedKeyValueException` là exception trong package `org.springframework.data.keyvalue.core`. Lớp này kế thừa `UncategorizedDataAccessException`, thuộc hệ thống `DataAccessException` của Spring.

Phân cấp kế thừa:

```text
RuntimeException
  └── NestedRuntimeException
      └── DataAccessException
          └── NonTransientDataAccessException
              └── UncategorizedDataAccessException
                  └── UncategorizedKeyValueException
```

Ý nghĩa của tên “Uncategorized” là lỗi lưu trữ đã được đưa vào hệ exception của Spring, nhưng chưa thể gắn với một nhóm lỗi cụ thể hơn. Đây là kiểu exception có ích khi cần giữ nguyên ranh giới KeyValue trong khi vẫn bảo toàn thông tin về nguyên nhân backend.

Constructor công khai nhận message và cause:

```java
public UncategorizedKeyValueException(String message, Throwable cause)
```

Ví dụ tạo exception để minh họa cấu trúc cause:

```java
RuntimeException backendCause = new RuntimeException(
        "Underlying key-value operation failed"
);

UncategorizedKeyValueException exception =
        new UncategorizedKeyValueException(
                "Key-value operation could not be classified",
                backendCause
        );
```

Trong ứng dụng thông thường, không cần tự tạo exception này cho mọi lỗi. Hãy để Template và translator thực hiện chuyển đổi theo cấu hình. Việc tự bọc exception chỉ phù hợp khi đang triển khai adapter hoặc một ranh giới tích hợp cần biểu diễn lỗi chưa phân loại theo hợp đồng Spring DAO.

## 5. Phân biệt lỗi chưa phân loại với các loại `DataAccessException` cụ thể

`DataAccessException` là lớp gốc chung cho lỗi truy cập dữ liệu. Các lớp con cụ thể hơn biểu đạt loại lỗi mà tầng gọi có thể xử lý khác nhau.

| Exception | Ý nghĩa khái quát | Cách ứng dụng thường phản ứng |
|---|---|---|
| `DuplicateKeyException` | Thao tác thêm mới gặp key đã tồn tại | Trả lỗi xung đột hoặc xử lý theo quy tắc cập nhật |
| `DataRetrievalFailureException` | Không thể lấy dữ liệu theo thao tác yêu cầu | Kiểm tra dữ liệu, trạng thái backend và cause |
| `InvalidDataAccessApiUsageException` | API truy cập dữ liệu được gọi sai cách hoặc tham số không hợp lệ | Sửa logic gọi API hoặc validation |
| `UncategorizedKeyValueException` | Lỗi KeyValue chưa được phân loại cụ thể hơn | Đọc cause/root cause, log đầy đủ và quyết định cách xử lý theo nguyên nhân |

Bảng trên mô tả ngữ nghĩa chung của các loại exception, không phải cam kết rằng `KeyValuePersistenceExceptionTranslator` ánh xạ mọi lỗi backend vào chính xác từng lớp đó. Việc ánh xạ cụ thể phụ thuộc translator, adapter và phiên bản Spring Data. Một số exception như `DuplicateKeyException` có thể được tạo trực tiếp bởi thao tác insert trong Template hoặc adapter thay vì được translator suy luận từ exception backend.

## 6. Vì sao vẫn cần giữ cause?

`UncategorizedKeyValueException` có hai thông tin khác nhau:

- **Message bên ngoài:** mô tả thao tác KeyValue thất bại ở mức mà ứng dụng có thể hiểu.
- **Cause bên trong:** giữ exception gốc do adapter hoặc thư viện backend phát ra.

Ví dụ một stack trace có thể cho thấy:

```text
UncategorizedKeyValueException: Key-value operation failed
  caused by: IllegalStateException: backend connection is closed
```

Loại exception bên ngoài giúp caller xử lý theo hệ exception Spring. Cause cho biết lý do cụ thể hơn. Nếu chỉ log message ngoài hoặc tạo exception mới mà không truyền cause, thông tin quan trọng như timeout, kết nối đóng, dữ liệu sai định dạng hoặc lỗi thư viện có thể bị mất.

Khi chẩn đoán, nên xem:

- `getMessage()` để đọc thông báo ở lớp ngoài.
- `getCause()` để kiểm tra exception trực tiếp gây ra lỗi.
- `getRootCause()` hoặc `getMostSpecificCause()` để lần tới nguyên nhân sâu nhất.
- Stack trace đầy đủ để xác định lớp adapter/backend nơi lỗi phát sinh.

Không nên trả nguyên stack trace nội bộ cho HTTP client. Hãy log ở server với correlation ID và trả thông báo an toàn, phù hợp với API.

## 7. Cách bắt và xử lý lỗi ở tầng service

Service có thể bắt `DataAccessException` để xử lý nhóm lỗi lưu trữ thống nhất:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer create(Customer customer) {
        try {
            return repository.save(customer);
        } catch (DataAccessException ex) {
            // Ghi log kỹ thuật với context phù hợp.
            // Chuyển sang exception của ứng dụng nếu cần.
            throw new CustomerStorageException(
                    "Unable to save customer", ex
            );
        }
    }
}
```

`CustomerStorageException` là exception do ứng dụng định nghĩa. Việc giữ `ex` làm cause giúp không mất thông tin của `UncategorizedKeyValueException` hoặc exception DAO cụ thể bên dưới.

Nếu muốn xử lý riêng lỗi chưa phân loại:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.keyvalue.core.UncategorizedKeyValueException;

try {
    repository.save(customer);
} catch (UncategorizedKeyValueException ex) {
    Throwable rootCause = ex.getMostSpecificCause();
    // Ghi nhận lỗi chưa phân loại và root cause để điều tra.
} catch (DataAccessException ex) {
    // Xử lý các lỗi truy cập dữ liệu khác.
}
```

Đặt catch cụ thể trước catch tổng quát vì `UncategorizedKeyValueException` cũng là một `DataAccessException`. Không bắt `RuntimeException` quá rộng nếu service không có chính sách xử lý cho mọi lỗi runtime; làm vậy có thể che giấu lỗi lập trình không liên quan tới backend.

## 8. Khi nào nên retry?

Không nên retry chỉ vì exception thuộc `DataAccessException` hoặc có tên `UncategorizedKeyValueException`. Việc retry phụ thuộc nguyên nhân gốc và tính an toàn của thao tác.

| Nguyên nhân có thể | Retry có thể phù hợp? | Điều cần kiểm tra |
|---|---|---|
| Timeout tạm thời hoặc kết nối bị gián đoạn | Có thể, nếu thao tác an toàn khi chạy lại | Backend có thể đã xử lý yêu cầu trước khi timeout hay chưa? |
| Dữ liệu hoặc tham số không hợp lệ | Thường không | Sửa dữ liệu đầu vào hoặc logic gọi API |
| Key trùng khi insert | Thường không lặp nguyên thao tác insert | Xác định nghiệp vụ muốn từ chối hay cập nhật |
| Lỗi trạng thái hoặc cấu hình adapter | Không nên retry liên tục | Kiểm tra cấu hình và trạng thái tài nguyên |
| Lỗi chưa xác định | Chưa thể quyết định | Phân tích cause/root cause và đối chiếu log backend |

Nếu thao tác có thể đã được backend thực hiện trước khi phản hồi bị mất, retry có thể tạo tác dụng phụ lặp. Hãy sử dụng idempotency key, thao tác ghi có điều kiện hoặc bước đối soát khi nghiệp vụ yêu cầu.

## 9. Tùy chỉnh translator cho adapter riêng

Nếu ứng dụng tích hợp adapter có exception đặc thù, có thể cung cấp `PersistenceExceptionTranslator` riêng. Translator tùy chỉnh nên:

1. Nhận diện đúng các exception thuộc thư viện/backend mà nó phụ trách.
2. Chuyển chúng thành loại `DataAccessException` phù hợp khi có đủ thông tin.
3. Trả `null` khi không thể xử lý để translator khác hoặc caller có cơ hội xử lý tiếp.
4. Giữ exception gốc làm cause khi tạo exception mới.
5. Không biến lỗi lập trình hoặc lỗi tham số thành lỗi backend một cách tùy tiện.

`KeyValueTemplate` cung cấp `setExceptionTranslator(PersistenceExceptionTranslator)` để thay translator được dùng khi chuyển đổi runtime exception. Nếu cấu hình translator riêng, cần xác minh nó vẫn giữ các mapping mặc định mà ứng dụng cần hoặc đã thay thế chúng bằng quy tắc tương đương.

Ví dụ minh họa cấu hình translator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Bean
public KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
    KeyValueTemplate template = new KeyValueTemplate(adapter);
    template.setExceptionTranslator(new ApplicationKeyValueExceptionTranslator());
    return template;
}
```

`ApplicationKeyValueExceptionTranslator` là lớp do ứng dụng định nghĩa và cần triển khai `PersistenceExceptionTranslator`. Chữ ký bean cùng cách tạo adapter phải điều chỉnh theo cấu hình thực tế của dự án. Không đăng ký translator mới nếu chưa xác định rõ translator mặc định đang được thay thế và những exception nào cần tiếp tục được xử lý.

## 10. Chẩn đoán lỗi theo chuỗi nguyên nhân

Khi nhận `UncategorizedKeyValueException`, hãy đi từ lớp ngoài vào nguyên nhân gốc:

1. **Xác định thao tác:** lỗi xảy ra khi insert, update, find, query, delete hay khi callback gọi adapter?
2. **Xác định keyspace và key:** kiểm tra namespace, ID và kiểu entity được truyền vào thao tác.
3. **Đọc message và cause:** xác định exception trực tiếp được translator bọc lại.
4. **Kiểm tra root cause:** tìm timeout, kết nối đóng, lỗi chuyển đổi, lỗi trạng thái hoặc lỗi từ thư viện backend.
5. **Kiểm tra adapter:** xác định adapter có chuyển đổi exception riêng trước khi ném lên Template hay không.
6. **Kiểm tra translator:** xác minh translator nào đang được cấu hình và có trả về `DataAccessException` hay `null`.
7. **Chọn hành động:** sửa input, sửa cấu hình, xử lý xung đột, retry có điều kiện hoặc chuyển lỗi thành phản hồi ứng dụng.

| Triệu chứng | Điểm kiểm tra | Hướng xử lý |
|---|---|---|
| Exception ngoài chung chung, cause là timeout | Kết nối, timeout và trạng thái backend | Retry có giới hạn nếu thao tác idempotent; kiểm tra sức khỏe backend |
| Cause là lỗi chuyển đổi hoặc định dạng | Converter, serializer và kiểu value | Sửa mapping/codec và kiểm tra dữ liệu cũ |
| Cause là lỗi trạng thái adapter | Lifecycle, cấu hình và resource của adapter | Khôi phục hoặc cấu hình lại resource; tránh retry mù |
| Translator trả `null` | Kiểu exception và translator chain | Giữ nguyên exception hoặc bổ sung mapping đúng phạm vi |
| Exception bị mất cause | Cách bọc và ném lại exception | Truyền exception gốc làm cause và giữ stack trace |

## 11. Kiểm thử exception translation

Kiểm thử translator nên xác nhận cả loại exception và quan hệ cause:

1. Khi đầu vào đã là `DataAccessException`, xác minh hành vi giữ nguyên theo implementation đang sử dụng.
2. Với exception mà translator hỗ trợ, xác minh kết quả là `DataAccessException` phù hợp.
3. Với exception không thuộc phạm vi translator, xác minh hành vi `null` hoặc giữ nguyên exception theo hợp đồng.
4. Khi tạo `UncategorizedKeyValueException`, xác minh message và cause được bảo toàn.
5. Qua `KeyValueTemplate.execute`, tạo lỗi từ adapter và xác nhận translator được gọi.
6. Cấu hình translator tùy chỉnh và xác nhận mapping riêng không làm mất xử lý các lỗi cần thiết khác.
7. Kiểm tra service chuyển lỗi lưu trữ sang exception ứng dụng mà vẫn giữ cause.

Ví dụ kiểm tra cấu trúc exception:

```java
RuntimeException cause = new RuntimeException("backend failure");

UncategorizedKeyValueException exception =
        new UncategorizedKeyValueException("Key-value failure", cause);

assertThat(exception.getCause()).isSameAs(cause);
assertThat(exception.getMostSpecificCause()).isSameAs(cause);
```

Đây là unit test cho quan hệ cause của exception. Để xác minh translator mặc định của phiên bản đang dùng, cần viết test riêng cho các loại exception đầu vào và kiểm tra đúng kết quả theo implementation đó. Integration test với adapter thực tế giúp xác nhận exception đi qua Template và tới service như dự kiến.

## 12. Ghi nhớ

- `KeyValuePersistenceExceptionTranslator` triển khai `PersistenceExceptionTranslator` và chuyển runtime exception phù hợp sang hệ thống `org.springframework.dao`.
- `translateExceptionIfPossible` có thể trả `DataAccessException` hoặc `null`; `null` có nghĩa translator không xử lý exception đó.
- `KeyValueTemplate` sử dụng translator mặc định và cho phép thay bằng translator khác qua `setExceptionTranslator`.
- `UncategorizedKeyValueException` kế thừa `UncategorizedDataAccessException`, nằm trong nhánh `DataAccessException` và biểu diễn lỗi KeyValue chưa phân loại cụ thể hơn.
- Exception này giữ message cùng cause; hãy kiểm tra `getCause`, `getRootCause` hoặc `getMostSpecificCause` để tìm nguyên nhân backend.
- Không phải mọi lỗi runtime đều trở thành `UncategorizedKeyValueException`; mapping phụ thuộc translator, adapter và phiên bản Spring Data.
- Không retry chỉ dựa vào tên exception. Hãy xác định root cause, tính idempotent và trạng thái thực tế của thao tác trước khi chạy lại.

## Tài liệu API tham khảo

- [KeyValuePersistenceExceptionTranslator – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [UncategorizedKeyValueException – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/UncategorizedKeyValueException.html)
- [Spring DAO exception hierarchy – Spring Framework](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/package-summary.html)

Kiểm tra Javadoc tương ứng với phiên bản Spring Data được khai báo trong dự án trước khi dựa vào chi tiết mapping cụ thể.

