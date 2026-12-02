# Thao tác mức thấp bằng execute và KeyValueCallback

`KeyValueOperations` và `KeyValueTemplate` cung cấp các thao tác ở mức entity như thêm, cập nhật, tìm theo ID, truy vấn và xóa. Khi một thành phần cần làm việc trực tiếp hơn với adapter, Spring Data KeyValue cung cấp điểm truy cập thông qua `execute` và `KeyValueCallback`. Callback cho phép thực hiện một đoạn logic với `KeyValueAdapter` đang được Template sử dụng, từ đó gọi các thao tác lưu trữ mức thấp.

Trong module `SPRING_DATA_KEY_VALUE`, cơ chế này hữu ích cho những tác vụ hạ tầng cần truy cập trực tiếp keyspace, chẳng hạn kiểm tra số lượng, kiểm tra sự tồn tại hoặc thực hiện một chuỗi thao tác adapter chưa được biểu diễn thuận tiện ở API mức entity. Vì callback làm việc gần với adapter, caller cần tự quản lý keyspace, key và kiểu dữ liệu theo hợp đồng adapter. `execute` không tự biến thao tác mức thấp thành một giao dịch hoặc bảo đảm độ bền dữ liệu.

## 1. `execute` mở ra điểm truy cập adapter

Trong cấu trúc Spring Data KeyValue, `KeyValueTemplate` triển khai `KeyValueOperations` và giữ một `KeyValueAdapter` để làm việc với backend. Khi gọi `execute`, Template chuyển callback cho adapter mà nó đang sử dụng. Callback thực thi phần logic và trả kết quả kiểu `T` về cho caller.

```mermaid
sequenceDiagram
    participant App as Application service
    participant Ops as KeyValueOperations
    participant Template as KeyValueTemplate
    participant Callback as KeyValueCallback
    participant Adapter as KeyValueAdapter
    participant Store as Backend

    App->>Ops: execute(callback)
    Ops->>Template: chuyển lời gọi
    Template->>Callback: thực thi callback với adapter
    Callback->>Adapter: gọi thao tác mức thấp
    Adapter->>Store: đọc/ghi keyspace và key
    Store-->>Adapter: kết quả
    Adapter-->>Callback: trả kết quả thao tác
    Callback-->>Template: trả giá trị T
    Template-->>App: kết quả execute
```

`KeyValueCallback<T>` là callback có kiểu kết quả `T`. Tham số callback cung cấp adapter cho đoạn logic cần thực thi. Nhờ vậy, caller không cần tự lấy hoặc khởi tạo một adapter khác; thao tác được thực hiện trên adapter mà Template đang quản lý.

## 2. Cú pháp cơ bản với lambda

Vì `KeyValueCallback` là một functional interface, có thể truyền lambda vào `execute`. Ví dụ, đếm số value trong keyspace `customers`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerDiagnostics {

    private final KeyValueOperations operations;

    public CustomerDiagnostics(KeyValueOperations operations) {
        this.operations = operations;
    }

    public long countCustomers() {
        return operations.execute(
                adapter -> adapter.count("customers")
        );
    }
}
```

Trong ví dụ này:

1. Service gọi `execute` trên `KeyValueOperations`.
2. Lambda nhận adapter mà Template đang sử dụng.
3. `adapter.count("customers")` thực hiện thao tác đếm ở mức adapter.
4. Giá trị `long` được trả từ callback và trở thành kết quả của `execute`.

Kiểu trả về của callback được suy luận từ biểu thức lambda. Nếu callback trả `long`, lời gọi `execute` cũng trả kết quả tương ứng. Nếu callback trả về một object hoặc collection, kiểu `T` được suy luận theo giá trị đó.

## 3. Dùng callback tường minh khi logic dài

Với logic có nhiều bước, có thể tách callback thành một lớp hoặc một biến riêng để dễ đọc và kiểm thử. Ví dụ dưới đây minh họa việc kiểm tra một key trong keyspace:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerKeyInspector {

    private final KeyValueOperations operations;

    public CustomerKeyInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    public boolean exists(String customerId) {
        return operations.execute(
                adapter -> adapter.contains(customerId, "customers")
        );
    }
}
```

Ở đây, callback gọi `contains` trực tiếp trên adapter và trả về `boolean`. Tên keyspace được truyền tường minh. Nếu ứng dụng dùng keyspace resolver động, callback mức thấp cần nhận hoặc tính đúng tên keyspace theo cùng quy tắc mà các thao tác entity đang dùng.

Khi callback dài, có thể viết lớp triển khai `KeyValueCallback<T>` thay vì lambda. Cách này hữu ích khi logic có nhiều nhánh, cần đặt tên theo nghiệp vụ hoặc được tái sử dụng. Hãy dùng đúng phương thức callback và chữ ký mà phiên bản Spring Data đang cung cấp.

## 4. `execute` khác với các thao tác mức entity như thế nào?

Các phương thức mức entity của `KeyValueOperations` biết kiểu domain và thường phối hợp metadata để xử lý entity. Callback mức thấp làm việc trực tiếp với adapter, vì vậy caller phải chủ động cung cấp thông tin cần thiết.

| Tiêu chí | Thao tác mức entity | `execute` với `KeyValueCallback` |
|---|---|---|
| Đối tượng làm việc | Entity và kiểu domain | Adapter và cấu trúc lưu trữ mức thấp |
| Keyspace | Có thể được phân giải từ metadata hoặc cấu hình | Thường được caller truyền trực tiếp trong từng thao tác adapter |
| ID | Có thể lấy từ thuộc tính `@Id` | Caller truyền key/ID vào adapter |
| Mapping | Template phối hợp metadata và mapping | Không nên mặc định callback tự áp dụng đầy đủ mapping entity |
| Mục tiêu | CRUD và truy vấn thông thường | Tác vụ hạ tầng đặc thù cần API adapter |
| Mức phụ thuộc | Phụ thuộc vào abstraction của Spring Data | Phụ thuộc nhiều hơn vào hợp đồng của adapter |

Ví dụ, `operations.findById(id, Customer.class, "customers")` diễn đạt việc lấy một entity theo kiểu domain. Một callback gọi trực tiếp `adapter.get(...)` hoặc `adapter.contains(...)` làm việc ở mức adapter. Hãy chọn API mức entity cho luồng nghiệp vụ thông thường; chỉ dùng callback khi có lý do rõ ràng để thao tác ở mức thấp.

## 5. Những loại công việc phù hợp với callback

Callback phù hợp khi cần gọi một thao tác adapter mà API mức entity không diễn đạt trực tiếp hoặc khi muốn gom một đoạn logic kỹ thuật gần với backend:

- Đếm value trong keyspace phục vụ diagnostics hoặc thống kê vận hành.
- Kiểm tra một key có tồn tại trước khi thực hiện bước tiếp theo.
- Đọc hoặc thao tác trên cấu trúc dữ liệu mức adapter theo hợp đồng backend.
- Tạo tiện ích dùng chung cho một số thao tác lưu trữ cấp thấp.
- Trả về một kết quả tổng hợp nhỏ từ thao tác adapter.

Không nên dùng callback chỉ để thay thế toàn bộ Repository. Nếu callback phải tự đọc entity, tự kiểm tra ID, tự chuyển đổi dữ liệu và tự tái tạo các quy tắc mapping ở nhiều nơi, mã sẽ khó duy trì hơn so với việc dùng Repository hoặc `KeyValueOperations`.

## 6. Ranh giới mapping, keyspace và kiểu dữ liệu

Khi thao tác trực tiếp với adapter, caller cần hiểu rõ dữ liệu mà adapter nhận. Một số điểm cần kiểm tra:

1. **Keyspace:** dùng đúng namespace của entity. Tên keyspace gõ sai có thể khiến thao tác đọc không tìm thấy dữ liệu hoặc ghi sang vùng khác.
2. **Key/ID:** truyền đúng kiểu và giá trị ID mà adapter đang sử dụng. Không tự ý đổi ID thành một biểu diễn khác nếu backend không áp dụng cùng quy tắc.
3. **Value:** hiểu adapter lưu object trực tiếp, kiểu đã chuyển đổi hay payload đã mã hóa. Không giả định callback luôn nhận entity đã được mapping đầy đủ.
4. **Kết quả:** kiểm tra kiểu dữ liệu trả về từ adapter trước khi ép kiểu hoặc chuyển tiếp lên tầng gọi.
5. **Keyspace resolver:** nếu ứng dụng sử dụng `@KeySpace` hoặc resolver tùy chỉnh, callback cần tuân theo cùng quy tắc namespace để tránh tạo hai đường truy cập không nhất quán.

Ví dụ, nếu `Customer` được ánh xạ vào keyspace `customers`, callback dùng `"customer"` sẽ truy cập một namespace khác. Đây là lỗi cấu hình hoặc logic ở tầng gọi, không phải lỗi của `KeyValueTemplate`.

## 7. Giới hạn và lưu ý khi dùng `execute`

`execute` cung cấp quyền truy cập mức adapter; nó không bổ sung những khả năng mà adapter/backend không hỗ trợ. Cần lưu ý:

- **Không tự tạo transaction:** callback thực thi trong một lời gọi `execute` không đồng nghĩa mọi thao tác bên trong được bao bởi transaction nguyên tử. Chỉ dựa vào transaction khi adapter/backend và cấu hình xác nhận rõ hỗ trợ.
- **Không tự bảo đảm thread safety:** callback không làm adapter an toàn khi nhiều luồng truy cập đồng thời. Cần xem đặc tính đồng thời của backend.
- **Không tự sinh ID:** nếu callback ghi value, caller phải cung cấp key hợp lệ hoặc dùng cơ chế sinh ID đã cấu hình riêng.
- **Không tự áp dụng quy tắc nghiệp vụ:** validate, authorization và kiểm tra tham chiếu vẫn thuộc tầng phù hợp của ứng dụng.
- **Không tự đảm bảo durability:** với `MapKeyValueAdapter`, dữ liệu vẫn nằm trong bộ nhớ của tiến trình và không tự tồn tại sau khi tiến trình kết thúc.
- **Tăng phụ thuộc adapter:** callback truy cập trực tiếp API của adapter nên có thể làm việc thay backend khó hơn nếu logic phụ thuộc vào đặc điểm riêng của một implementation.

Hãy giữ callback ngắn và tập trung vào thao tác lưu trữ. Quy tắc nghiệp vụ phức tạp nên được đặt ở service/domain layer, nơi có thể kiểm thử độc lập.

## 8. Xử lý lỗi trong callback

Lỗi phát sinh từ adapter có thể truyền ngược qua callback và `execute` tới thành phần gọi. Không nên nuốt exception rồi trả về một giá trị mặc định, vì điều đó khiến caller không phân biệt được “không có dữ liệu” với “backend không thể truy cập”.

Ví dụ xử lý tại service:

```java
public long countCustomers() {
    try {
        return operations.execute(
                adapter -> adapter.count("customers")
        );
    } catch (RuntimeException ex) {
        // Ghi nhận lỗi kỹ thuật và chuyển đổi sang exception của ứng dụng
        throw new CustomerStorageException(
                "Cannot count customers", ex);
    }
}
```

`CustomerStorageException` là exception do ứng dụng định nghĩa. Trong thực tế, nên bắt loại exception cụ thể mà adapter/backend phát ra khi có thể. Retry chỉ phù hợp khi thao tác an toàn để thực hiện lại; với thao tác ghi, cần đánh giá tính idempotent và khả năng ghi trùng.

## 9. Kiểm thử callback

Có thể kiểm thử thành phần gọi callback bằng mock `KeyValueOperations`, xác nhận callback được truyền vào và kết quả được xử lý đúng. Tuy nhiên, unit test kiểu này không xác minh hành vi thật của adapter.

Kiểm thử tích hợp nên dùng `KeyValueTemplate` với adapter đã cấu hình để xác nhận:

1. `execute` gọi callback với adapter đang gắn với template.
2. Callback truyền đúng keyspace và key.
3. Các thao tác `count`, `contains` hoặc thao tác adapter được chọn trả kết quả mong đợi.
4. Lỗi từ adapter được chuyển lên caller theo cách có thể quan sát và xử lý.
5. Callback không vô tình dùng namespace khác với thao tác Repository/Template.

Với `MapKeyValueAdapter`, test xác minh hành vi trong bộ nhớ của adapter đó. Nếu ứng dụng triển khai một adapter khác, cần chạy integration test trên backend thực tế để xác nhận kiểu dữ liệu, concurrency, transaction và durability theo đúng nhu cầu.

## 10. Ghi nhớ

- `execute` là điểm mở rộng cho phép chạy một `KeyValueCallback<T>` với `KeyValueAdapter` mà `KeyValueTemplate` đang sử dụng.
- `KeyValueCallback<T>` trả về kết quả kiểu `T`; lambda giúp viết callback ngắn gọn.
- Callback phù hợp với thao tác hạ tầng mức thấp như đếm hoặc kiểm tra key; Repository và các phương thức mức entity vẫn phù hợp hơn cho CRUD nghiệp vụ.
- Khi gọi adapter trực tiếp, caller cần quản lý keyspace, ID, kiểu value và kết quả theo đúng hợp đồng adapter.
- `execute` không tự cung cấp transaction, thread safety, sinh ID, validation hay durability.
- Với `MapKeyValueAdapter`, callback thao tác trên dữ liệu trong bộ nhớ; không suy rộng các đặc tính đó thành bảo đảm của backend khác.

