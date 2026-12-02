# Hệ thống ngoại lệ `org.springframework.dao` và vai trò chuyển đổi ngoại lệ

Spring cung cấp hệ thống ngoại lệ truy cập dữ liệu thống nhất trong package `org.springframework.dao`. Thay vì buộc service phải hiểu từng loại exception riêng của JDBC, JPA, Redis hoặc một key-value store, tầng truy cập dữ liệu có thể chuyển lỗi đặc thù của công nghệ sang các kiểu `DataAccessException` có ý nghĩa chung. Nhờ đó, code phía trên có thể xử lý theo bản chất lỗi như vi phạm dữ liệu, truy vấn sai, xung đột đồng thời, timeout hoặc lỗi tài nguyên.

Với Spring Data KeyValue, `KeyValueTemplate` sử dụng một `PersistenceExceptionTranslator` để chuyển các `RuntimeException` phát sinh trong thao tác với adapter. Module cung cấp `KeyValuePersistenceExceptionTranslator` và `UncategorizedKeyValueException`; ứng dụng cũng có thể cài translator riêng để ánh xạ exception đặc thù của backend vào đúng nhánh `org.springframework.dao`.

## 1. Vì sao cần một hệ thống ngoại lệ chung?

Mỗi thư viện lưu trữ có cách biểu diễn lỗi riêng. JDBC dùng `SQLException` cùng mã SQLState/vendor code; một ORM có thể ném exception riêng; thư viện Redis hoặc một adapter tự viết cũng có các exception theo API của nó. Nếu service phụ thuộc trực tiếp vào tất cả các kiểu này, việc đổi backend sẽ lan thay đổi lên nhiều lớp ứng dụng.

Spring định nghĩa `DataAccessException` làm gốc cho hệ thống lỗi truy cập dữ liệu. Các module tích hợp có thể chuyển lỗi của công nghệ cụ thể thành những subtype có ý nghĩa chung. Ví dụ:

- Vi phạm khóa duy nhất có thể được biểu diễn bằng `DuplicateKeyException`.
- Vi phạm constraint hoặc tính toàn vẹn dữ liệu có thể được biểu diễn bằng `DataIntegrityViolationException`.
- Truy vấn trả về số lượng phần tử không như hợp đồng có thể được biểu diễn bằng `IncorrectResultSizeDataAccessException`.
- Timeout có thể được biểu diễn bằng `QueryTimeoutException`.
- Xung đột cập nhật đồng thời có thể được biểu diễn bằng `OptimisticLockingFailureException` hoặc `PessimisticLockingFailureException`.

Service có thể xử lý theo nhóm lỗi mà không cần biết thư viện bên dưới đã phát ra class exception nào. Exception gốc vẫn nên được giữ làm `cause` để phục vụ log và chẩn đoán.

## 2. `DataAccessException` là unchecked exception

`DataAccessException` nằm trong package `org.springframework.dao` và kế thừa `NestedRuntimeException`, vì vậy nó là một unchecked exception. Phương thức repository/service không cần khai báo `throws DataAccessException` và caller không bị buộc phải catch exception ở mọi cấp.

`DataAccessException` là lớp trừu tượng gốc. Ba nhánh chính trực tiếp dưới nó phân loại khả năng phục hồi:

```mermaid
classDiagram
    DataAccessException <|-- NonTransientDataAccessException
    DataAccessException <|-- TransientDataAccessException
    DataAccessException <|-- RecoverableDataAccessException

    NonTransientDataAccessException <|-- DataIntegrityViolationException
    DataIntegrityViolationException <|-- DuplicateKeyException
    NonTransientDataAccessException <|-- DataRetrievalFailureException
    DataRetrievalFailureException <|-- IncorrectResultSizeDataAccessException
    IncorrectResultSizeDataAccessException <|-- EmptyResultDataAccessException
    NonTransientDataAccessException <|-- InvalidDataAccessApiUsageException
    NonTransientDataAccessException <|-- InvalidDataAccessResourceUsageException
    NonTransientDataAccessException <|-- UncategorizedDataAccessException
    UncategorizedDataAccessException <|-- UncategorizedKeyValueException

    TransientDataAccessException <|-- ConcurrencyFailureException
    ConcurrencyFailureException <|-- OptimisticLockingFailureException
    ConcurrencyFailureException <|-- PessimisticLockingFailureException
    TransientDataAccessException <|-- QueryTimeoutException
    TransientDataAccessException <|-- TransientDataAccessResourceException
```

Sơ đồ chỉ thể hiện những lớp tiêu biểu thường gặp trong xử lý ứng dụng; `org.springframework.dao` còn có nhiều subtype khác. Một số class cũ có thể đã deprecated trong các phiên bản Spring Framework mới. Hãy xem Javadoc của phiên bản Spring Framework mà dự án đang sử dụng trước khi phụ thuộc vào một subtype cụ thể.

## 3. Phân loại theo khả năng phục hồi

| Nhánh | Ý nghĩa | Cách suy nghĩ khi xử lý |
| --- | --- | --- |
| `NonTransientDataAccessException` | Thử lại nguyên thao tác thường vẫn thất bại nếu nguyên nhân chưa được sửa. | Kiểm tra dữ liệu, schema, query, quyền truy cập hoặc cách dùng API. |
| `TransientDataAccessException` | Lỗi có thể tự hết; thử lại có thể thành công mà không cần sửa cấu hình hay dữ liệu. | Có thể retry có giới hạn nếu thao tác an toàn khi chạy lại. |
| `RecoverableDataAccessException` | Có thể phục hồi bằng một bước recovery rồi chạy lại toàn bộ transaction hoặc transaction branch. | Làm recovery cần thiết, chẳng hạn thay connection, rồi chạy lại transaction theo đúng ranh giới. |

Phân loại này là hướng dẫn về bản chất lỗi, không phải chính sách retry tự động. `TransientDataAccessException` không có nghĩa mọi thao tác ghi đều có thể lặp an toàn. Nếu request có thể đã được backend xử lý nhưng kết nối bị ngắt trước khi client nhận kết quả, chạy lại thao tác có thể tạo dữ liệu trùng. Cần xét idempotency và trạng thái transaction trước khi retry.

## 4. Những exception thường gặp

| Exception | Nhóm / ý nghĩa | Ví dụ tình huống |
| --- | --- | --- |
| `DataIntegrityViolationException` | Non-transient; vi phạm tính toàn vẹn dữ liệu | Giá trị không thỏa constraint mà backend bảo đảm. |
| `DuplicateKeyException` | Non-transient; vi phạm primary key hoặc unique key | Chèn key đã tồn tại ở backend có kiểm tra uniqueness. |
| `DataRetrievalFailureException` | Non-transient; không lấy được dữ liệu mong đợi | Backend không thể trả dữ liệu được xác định theo metadata hoặc định danh. |
| `IncorrectResultSizeDataAccessException` | Non-transient; số kết quả khác số lượng hợp đồng yêu cầu | Phương thức đơn kết quả nhưng truy vấn khớp nhiều entity. |
| `EmptyResultDataAccessException` | Non-transient; cần ít nhất một kết quả nhưng không có | API yêu cầu một phần tử nhưng backend trả tập rỗng. |
| `InvalidDataAccessApiUsageException` | Non-transient; sử dụng API sai | Truyền tham số không hợp lệ hoặc gọi API không đúng thứ tự. |
| `InvalidDataAccessResourceUsageException` | Non-transient; sử dụng resource sai | Cấu trúc truy vấn hoặc cách truy cập resource không được hỗ trợ. |
| `DataAccessResourceFailureException` | Lỗi resource truy cập dữ liệu | Không thể kết nối hoặc resource đã hỏng theo cách không thể tiếp tục. |
| `QueryTimeoutException` | Transient; truy vấn vượt thời gian cho phép | Backend dừng truy vấn do timeout. |
| `OptimisticLockingFailureException` | Transient/concurrency; cập nhật dựa trên version không còn hợp lệ | Entity đã bị một luồng khác cập nhật trước. |
| `PessimisticLockingFailureException` / `CannotAcquireLockException` | Transient/concurrency; không lấy được lock | Backend không cấp được lock cần thiết cho thao tác. |
| `UncategorizedDataAccessException` | Non-transient; không phân loại được lỗi cụ thể hơn | Translator chỉ xác định được rằng resource truy cập dữ liệu đã phát sinh lỗi. |

Tên exception mô tả nhóm lỗi, nhưng chi tiết thực tế vẫn phụ thuộc backend. Ví dụ `DuplicateKeyException` chỉ phù hợp khi backend có khái niệm uniqueness và translator nhận diện được lỗi đó. Không nên giả định `MapKeyValueAdapter` sẽ ném `DuplicateKeyException` khi hai entity có cùng một thuộc tính nghiệp vụ; Map adapter chủ yếu định vị entry bằng key/ID trong keyspace.

## 5. Exception translation hoạt động như thế nào?

Exception translation là bước chuyển một exception đặc thù của thư viện lưu trữ sang exception chung của Spring. Hợp đồng quan trọng là `PersistenceExceptionTranslator` trong package `org.springframework.dao.support`:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public interface PersistenceExceptionTranslator {

    DataAccessException translateExceptionIfPossible(RuntimeException exception);
}
```

Phương thức `translateExceptionIfPossible(...)` nhận runtime exception. Nếu translator hiểu lỗi và có thể ánh xạ, nó trả về một `DataAccessException` phù hợp. Nếu exception không thuộc persistence hoặc translator không nhận diện được, nó có thể trả về `null`. Không nên chuyển mọi exception của ứng dụng thành lỗi truy cập dữ liệu một cách máy móc; lỗi lập trình hoặc lỗi nghiệp vụ cần giữ đúng bản chất.

Một translator tốt cần:

- Nhận diện đúng exception đặc thù của backend.
- Chọn subtype Spring phản ánh đúng loại lỗi.
- Giữ exception gốc làm `cause` để không mất mã lỗi và stack trace.
- Trả về `null` khi không đủ thông tin để phân loại.
- Tránh ánh xạ một lỗi dữ liệu không thể phục hồi thành lỗi transient chỉ để kích hoạt retry.

## 6. Cơ chế chuyển đổi qua `@Repository`

Spring Framework có `PersistenceExceptionTranslationPostProcessor`. Bean post-processor này tìm các bean triển khai `PersistenceExceptionTranslator`, sau đó áp dụng advisor chuyển đổi exception cho bean được đánh dấu `@Repository`.

Ví dụ một DAO dùng API native của thư viện lưu trữ:

```java
import org.springframework.stereotype.Repository;

@Repository
public class NativeCustomerDao {

    private final NativeCustomerStore store;

    public NativeCustomerDao(NativeCustomerStore store) {
        this.store = store;
    }

    public void put(Customer customer) {
        store.put(customer);
    }
}
```

Khi bean được quản lý bởi Spring và infrastructure exception translation đã được đăng ký, exception native được translator nhận diện có thể được chuyển thành `DataAccessException` trước khi đi tới caller. Những bean không nằm trong cơ chế proxy này hoặc không có translator phù hợp có thể tiếp tục ném exception gốc.

Spring Boot và các module Spring Data có thể đăng ký infrastructure repository/translation phù hợp thông qua cấu hình tự động. Nếu tự cấu hình một DAO hoặc adapter riêng, hãy kiểm tra application context có translator và post-processor cần thiết hay chưa. Chỉ thêm annotation `@Repository` không thể tự đoán cách chuyển đổi một exception mà không có translator hiểu nó.

## 7. Chuyển đổi ngoại lệ trong Spring Data KeyValue

Spring Data KeyValue có hai thành phần liên quan trực tiếp:

- `KeyValuePersistenceExceptionTranslator` triển khai `PersistenceExceptionTranslator` và chuyển runtime exception của key-value store sang hệ thống `org.springframework.dao`.
- `UncategorizedKeyValueException` là subtype của `UncategorizedDataAccessException`, dùng cho trường hợp không thể phân loại lỗi resource cụ thể hơn.

`KeyValueTemplate` cung cấp `setExceptionTranslator(PersistenceExceptionTranslator)` để cấu hình translator dùng khi chuyển `RuntimeException` phát sinh trong quá trình thực hiện thao tác KeyValue. Điều này giúp adapter có thể ném exception theo API của backend trong khi tầng dùng template nhận được exception thuộc hệ thống Spring.

Ví dụ cấu hình template với translator của module:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValuePersistenceExceptionTranslator;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class KeyValueExceptionConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setExceptionTranslator(
                new KeyValuePersistenceExceptionTranslator());
        return template;
    }
}
```

Ví dụ trên thể hiện cách gắn translator vào template. Nếu ứng dụng đã dùng template được Spring Data cấu hình sẵn, hãy kiểm tra translator hiện tại trước khi tạo thêm template hoặc ghi đè cấu hình. Repository cần tham chiếu đúng bean `KeyValueOperations` đã được cấu hình nếu muốn dùng cùng translator.

Với Map adapter, nhiều lỗi backend phân tán như mất kết nối mạng, lỗi cluster hoặc lỗi transaction sẽ không xuất hiện vì dữ liệu nằm trong bộ nhớ của tiến trình. Tuy vậy, lỗi từ mapping, query engine, cấu hình hoặc code adapter tùy chỉnh vẫn có thể xảy ra. Với Redis hoặc adapter bên ngoài, translator cụ thể có thể nhận diện thêm các lỗi kết nối, timeout, serialization hoặc constraint mà backend cung cấp.

## 8. Tùy chỉnh translator cho backend riêng

Nếu adapter sử dụng thư viện có exception riêng, có thể viết translator để ánh xạ những lỗi đã biết sang subtype Spring phù hợp. Ví dụ sau minh họa hai loại exception giả định do SDK của backend cung cấp:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.dao.support.PersistenceExceptionTranslator;

public class StoreExceptionTranslator implements PersistenceExceptionTranslator {

    @Override
    public DataAccessException translateExceptionIfPossible(RuntimeException ex) {

        if (ex instanceof StoreDuplicateKeyException) {
            return new DuplicateKeyException(
                    "The key already exists in the store", ex);
        }

        if (ex instanceof StoreUnavailableException) {
            return new TransientDataAccessResourceException(
                    "The key-value store is temporarily unavailable", ex);
        }

        return null;
    }
}
```

`StoreDuplicateKeyException` và `StoreUnavailableException` là tên minh họa, cần thay bằng exception thực tế của backend. `return null` có nghĩa translator này không nhận diện exception; nó không được dùng để bỏ qua hoặc nuốt lỗi.

Gắn translator tùy chỉnh vào template:

```java
KeyValueTemplate template = new KeyValueTemplate(adapter);
template.setExceptionTranslator(new StoreExceptionTranslator());
```

Nếu cần xử lý cả những exception đã được Spring phân loại trước đó, hãy giữ nguyên `DataAccessException` hiện có thay vì bọc lại thành một exception khác. Trong một hệ thống nhiều backend, có thể dùng nhiều translator được sắp thứ tự hoặc một translator tổng hợp; cần tránh để một translator quá rộng nhận nhầm exception thuộc thư viện khác.

## 9. Xử lý theo nhóm lỗi ở tầng service

Service nên catch subtype cụ thể khi có hành động nghiệp vụ rõ ràng. Ví dụ, khi backend có thể phát hiện trùng key:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;

@Service
public class CustomerRegistrationService {

    private final CustomerRepository customers;

    public CustomerRegistrationService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer register(Customer customer) {
        try {
            return customers.save(customer);
        } catch (DuplicateKeyException ex) {
            throw new CustomerAlreadyExistsException(customer.getId(), ex);
        }
    }
}
```

`CustomerAlreadyExistsException` là exception nghiệp vụ do ứng dụng định nghĩa. Việc chuyển đổi chỉ phù hợp khi adapter/backend thực sự báo trùng key bằng lỗi có thể ánh xạ tới `DuplicateKeyException`. Với Map adapter, nếu ghi đè key là hành vi hợp lệ của adapter, không có cơ sở để chờ exception này tự xuất hiện.

Một ví dụ khác là lỗi lạc quan khi hai luồng cùng cập nhật một entity:

```java
try {
    customerRepository.save(updatedCustomer);
} catch (OptimisticLockingFailureException ex) {
    // Đọc lại phiên bản mới nhất, hợp nhất thay đổi theo nghiệp vụ,
    // rồi quyết định yêu cầu người dùng thử lại hay thực hiện retry có kiểm soát.
}
```

Không nên retry mù quáng với lỗi optimistic locking. Dữ liệu người khác vừa cập nhật có thể chứa thay đổi nghiệp vụ cần được giữ lại hoặc hợp nhất.

## 10. Chính sách retry: transient không đồng nghĩa với retry vô hạn

`TransientDataAccessException` cho biết lỗi có khả năng tạm thời. Khi quyết định retry, hãy kiểm tra:

1. Thao tác có idempotent không? Nếu chạy hai lần có tạo hai entity hoặc thực hiện tác động phụ hai lần không?
2. Backend có thể đã hoàn tất thao tác trước khi kết nối bị ngắt không?
3. Có thể retry ở ranh giới transaction/use case hay chỉ một câu lệnh riêng lẻ?
4. Có giới hạn số lần thử, backoff và jitter để tránh dồn tải lên backend không?
5. Khi hết số lần thử, ứng dụng sẽ trả lỗi nào và ghi nhận thông tin gì?

Gợi ý xử lý theo nhóm:

| Nhóm | Hành động phù hợp |
| --- | --- |
| `TransientDataAccessException` | Retry có giới hạn nếu thao tác an toàn khi chạy lại; dùng backoff và quan sát số lần retry. |
| `RecoverableDataAccessException` | Thực hiện bước recovery được yêu cầu, thay resource/connection nếu cần và retry toàn bộ transaction. |
| `NonTransientDataAccessException` | Không retry nguyên trạng; sửa dữ liệu, query, cấu hình, quyền hoặc cách dùng API. |
| `UncategorizedDataAccessException` | Ghi log đầy đủ cause, kiểm tra backend/adapter và bổ sung translator nếu đã hiểu loại lỗi. |

Không giữ transaction hoặc connection lỗi rồi lặp lại cùng một câu lệnh trên resource đã hỏng. Với thao tác ghi có thể bị thực thi hai lần, dùng idempotency key, khóa nghiệp vụ hoặc cơ chế kiểm tra trạng thái ở backend.

## 11. Giữ nguyên cause và thông tin chẩn đoán

`DataAccessException` kế thừa `NestedRuntimeException`, cung cấp các phương thức như `getRootCause()` và `getMostSpecificCause()`. Khi log, nên giữ cả exception Spring lẫn cause để có ngữ cảnh phân loại và chi tiết của thư viện lưu trữ.

Ví dụ:

```java
try {
    customerRepository.save(customer);
} catch (DataAccessException ex) {
    Throwable rootCause = ex.getMostSpecificCause();

    log.error("Cannot persist customer id={}; rootCauseType={}",
            customer.getId(),
            rootCause.getClass().getName(),
            ex);

    throw ex;
}
```

Nếu exception đã được xử lý ở tầng service, không cần ném lại lỗi gốc như một lỗi mới không liên quan. Hãy giữ `ex` làm cause khi tạo exception nghiệp vụ. Tránh log toàn bộ payload entity nếu nó chứa token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

## 12. Những lỗi thường gặp khi chuyển đổi ngoại lệ

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Caller vẫn nhận exception native của backend | Không có translator phù hợp hoặc đường gọi không đi qua template/proxy có translation | Kiểm tra `PersistenceExceptionTranslator`, `KeyValueTemplate` và repository configuration. |
| Lỗi bị chuyển thành `UncategorizedKeyValueException` | Translator không phân loại được exception cụ thể | Kiểm tra cause và bổ sung mapping cho exception backend đã hiểu. |
| Không bắt được `DuplicateKeyException` | Backend không báo lỗi trùng hoặc translator không ánh xạ lỗi đó | Xác minh semantics uniqueness và translator thực tế. |
| Retry làm tạo dữ liệu trùng | Thao tác không idempotent hoặc backend đã hoàn tất lần ghi đầu | Dùng idempotency key và retry ở ranh giới phù hợp. |
| Lỗi nghiệp vụ bị biến thành lỗi persistence | Translator bắt mọi `RuntimeException` mà không kiểm tra nguồn gốc | Chỉ chuyển exception của backend; trả `null` nếu không nhận diện. |
| Mất thông tin lỗi gốc | Tạo `DataAccessException` mới mà không truyền cause | Truyền exception gốc vào constructor có tham số cause. |
| Bắt `DataAccessException` quá rộng rồi trả kết quả mặc định | Che giấu lỗi hạ tầng và làm caller tưởng thao tác thành công | Chỉ xử lý subtype có hành động rõ ràng; lỗi chưa xử lý cần được truyền tiếp. |

## 13. Kiểm thử exception translation

Nên kiểm thử translator độc lập và kiểm thử tích hợp qua `KeyValueTemplate`/repository.

Kiểm thử translator tùy chỉnh:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class StoreExceptionTranslatorTest {

    private final StoreExceptionTranslator translator =
            new StoreExceptionTranslator();

    @Test
    void translatesDuplicateKeyException() {
        RuntimeException nativeException = new StoreDuplicateKeyException("duplicate");

        var translated = translator.translateExceptionIfPossible(nativeException);

        assertThat(translated).isInstanceOf(DuplicateKeyException.class);
        assertThat(translated.getCause()).isSameAs(nativeException);
    }

    @Test
    void leavesUnknownExceptionsUntranslated() {
        RuntimeException unknown = new IllegalStateException("application bug");

        assertThat(translator.translateExceptionIfPossible(unknown)).isNull();
    }
}
```

`StoreDuplicateKeyException` là exception giả định của backend trong ví dụ. Bài test xác nhận translator giữ cause và không nhận nhầm exception ngoài phạm vi.

Với integration test, cấu hình một adapter hoặc test double chủ động ném exception native khi thực hiện thao tác, rồi gọi qua `KeyValueTemplate`. Xác nhận exception caller nhận được là subtype Spring dự kiến và cause vẫn là exception native. Cũng nên kiểm tra trường hợp translator trả `null`, để bảo đảm lỗi không được nuốt âm thầm.

## 14. Checklist sử dụng hệ thống `org.springframework.dao`

- Bắt đầu từ `DataAccessException` khi cần xử lý chung lỗi truy cập dữ liệu.
- Catch subtype cụ thể khi có hành động nghiệp vụ hoặc recovery rõ ràng.
- Phân biệt non-transient, transient và recoverable trước khi thiết kế retry.
- Giữ cause khi chuyển exception native sang exception Spring hoặc exception nghiệp vụ.
- Dùng `PersistenceExceptionTranslator` để chuyển exception của backend; không chuyển lỗi code tùy tiện.
- Với KeyValue, kiểm tra `KeyValueTemplate.setExceptionTranslator(...)` và `KeyValuePersistenceExceptionTranslator`.
- Dùng `UncategorizedKeyValueException` như dấu hiệu lỗi KeyValue chưa được phân loại cụ thể; kiểm tra root cause để tìm nguyên nhân.
- Không giả định Map adapter tạo các lỗi constraint giống database quan hệ.
- Bảo đảm retry có giới hạn, idempotent và chạy ở đúng ranh giới transaction.
- Viết test cho mapping đã biết, exception không nhận diện và việc giữ cause.

Hệ thống `org.springframework.dao` tạo một hợp đồng lỗi chung giữa tầng truy cập dữ liệu và code ứng dụng. Exception translation giúp tách service khỏi API lỗi riêng của backend; phân loại transient/non-transient/recoverable giúp chọn cách khắc phục phù hợp. Với Spring Data KeyValue, hãy cấu hình translator đúng tại `KeyValueTemplate` hoặc repository infrastructure, giữ nguyên nguyên nhân gốc và chỉ retry khi thao tác cùng backend thực sự cho phép.

## Tài liệu tham khảo

- [Spring Framework — DAO Support và Consistent Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html)
- [Spring Framework — `DataAccessException` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html)
- [Spring Framework — `PersistenceExceptionTranslator` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/support/PersistenceExceptionTranslator.html)
- [Spring Framework — `PersistenceExceptionTranslationPostProcessor` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/annotation/PersistenceExceptionTranslationPostProcessor.html)
- [Spring Data KeyValue — `KeyValuePersistenceExceptionTranslator` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValuePersistenceExceptionTranslator.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — `UncategorizedKeyValueException` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/UncategorizedKeyValueException.html)
