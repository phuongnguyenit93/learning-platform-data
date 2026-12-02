# Thiết kế thao tác lặp lại an toàn và điều kiện thử lại sau lỗi

Trong một ứng dụng Spring Data KeyValue, một yêu cầu lưu hoặc cập nhật có thể được gửi nhiều lần vì client retry, mạng timeout, worker xử lý lại message hoặc ứng dụng khởi động lại giữa chừng. Nếu mỗi lần thực hiện đều tạo một ID mới hoặc lặp lại side effect, dữ liệu có thể bị trùng, trạng thái sai hoặc một hành động nghiệp vụ bị thực hiện nhiều lần.

Hai kỹ thuật cần được thiết kế cùng nhau:

- **Idempotency (tính lặp lại an toàn):** thực hiện cùng một yêu cầu nhiều lần vẫn đưa hệ thống về cùng một trạng thái nghiệp vụ như thực hiện một lần.
- **Retry (thử lại):** thực hiện lại thao tác khi lỗi có khả năng tạm thời và lần thử tiếp theo có cơ hội thành công.

Retry chỉ an toàn khi thao tác có tính idempotent hoặc đã có cơ chế chống trùng tương đương. Đặc biệt, timeout không chứng minh lần ghi trước thất bại: backend có thể đã ghi xong nhưng phản hồi không đến được ứng dụng.

Trong Spring Data KeyValue, cặp **keyspace + ID** là nền tảng để nhận diện bản ghi. Tuy nhiên, một repository hoặc KeyValueTemplate không tự cung cấp bảo đảm exactly-once cho mọi thao tác. Ứng dụng phải xác định khóa idempotency, quy tắc ghi, khả năng nguyên tử của adapter và cách xử lý kết quả không chắc chắn.

## 1. Idempotency là gì?

Một thao tác được xem là idempotent nếu lặp lại nó với cùng đầu vào không làm thay đổi kết quả nghiệp vụ sau lần thực hiện đầu tiên.

Có thể mô tả bằng trạng thái S và thao tác f:

\[
f(f(S)) = f(S)
\]

Ví dụ, đặt trạng thái đơn hàng thành CONFIRMED có thể idempotent nếu mọi lần gọi đều đặt cùng trạng thái. Ngược lại, tăng số lượng lên 1 không idempotent vì mỗi lần gọi đều làm giá trị tăng thêm.

| Thao tác | Có thể idempotent? | Điều kiện |
|---|---|---|
| Đọc entity theo ID | Có về mặt side effect | Không làm thay đổi dữ liệu; kết quả có thể khác nếu dữ liệu đồng thời thay đổi |
| Ghi cùng entity vào cùng ID | Có thể | Backend có semantics ghi đè phù hợp và payload không sinh giá trị thay đổi mỗi lần |
| Đặt trạng thái thành một giá trị cố định | Có thể | Cùng request luôn đặt cùng trạng thái |
| Xóa một ID | Thường idempotent về trạng thái cuối | Bản ghi vắng mặt được xem là trạng thái mong muốn; side effect đi kèm phải được chống trùng |
| Tăng bộ đếm | Không | Mỗi lần gọi làm thay đổi giá trị |
| Thêm phần tử vào danh sách | Không mặc nhiên | Cần ID phần tử hoặc cơ chế loại trùng |
| Gửi email/thanh toán/gửi message | Không mặc nhiên | Hệ thống nhận phải hỗ trợ idempotency hoặc deduplication |

Idempotency nói về **hiệu ứng nghiệp vụ**, không chỉ về việc một dòng code có thể chạy nhiều lần. Ví dụ, ghi lại cùng một entity có thể giữ nguyên dữ liệu chính nhưng vẫn tạo thêm audit event, gửi thông báo hoặc cập nhật timestamp. Khi đó toàn bộ thao tác chưa chắc idempotent.

## 2. Phân biệt idempotency với exactly-once

Idempotency giúp xử lý an toàn khi cùng một yêu cầu được thực hiện nhiều lần. Exactly-once là một bảo đảm mạnh hơn về việc một hiệu ứng chỉ xảy ra đúng một lần trong một phạm vi xác định.

Trong hệ thống phân tán, ứng dụng thường không thể biết chắc một request đã được xử lý hay chưa nếu kết nối đứt sau khi backend nhận request. Vì vậy, thiết kế phổ biến là:

1. Cho phép request được gửi lại.
2. Dùng một khóa idempotency ổn định để nhận diện cùng một yêu cầu.
3. Lưu kết quả hoặc trạng thái xử lý để lần gọi sau có thể nhận lại kết quả cũ.
4. Dùng thao tác nguyên tử hoặc transaction phù hợp để ngăn hai request cùng chiếm một khóa.
5. Làm cho consumer của event/message có thể deduplicate.

Đây là cách đạt được hiệu ứng gần với xử lý một lần ở cấp nghiệp vụ. Không nên quảng cáo một thao tác KeyValueTemplate là exactly-once nếu backend và quy trình xử lý không có các bảo đảm cần thiết.

## 3. Dùng keyspace và ID ổn định

Với Spring Data KeyValue, entity thường được ánh xạ vào keyspace và có thuộc tính ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Nếu mỗi lần retry lại sinh một UUID mới, mỗi lần có thể tạo một bản ghi Customer khác nhau. Hãy tạo ID một lần ở ngoài vùng retry hoặc suy ra ID ổn định từ một khóa nghiệp vụ phù hợp.

Ví dụ:

```java
String customerId = request.customerId();

// Giữ nguyên customerId cho mọi lần thử lại.
Customer customer = new Customer(
        customerId,
        request.name(),
        request.email()
);

return retryExecutor.execute(() -> repository.save(customer));
```

Trong ví dụ, request.customerId() phải ổn định giữa các lần gửi lại cùng yêu cầu. Nếu ID được tạo ngẫu nhiên, hãy tạo nó trước khi retry bắt đầu và lưu lại để lần retry sau dùng đúng ID đó.

Cần phân biệt:

- **Entity ID:** định danh entity trong keyspace.
- **Idempotency key:** định danh yêu cầu nghiệp vụ để nhận diện các lần gửi lại.
- **Event ID:** định danh sự kiện để consumer chống xử lý trùng.

Ba giá trị có thể trùng nhau trong một thiết kế đơn giản, nhưng không nhất thiết phải là một. Ví dụ nhiều thao tác cập nhật cùng một Customer có thể có entity ID giống nhau nhưng idempotency key khác nhau.

## 4. Thiết kế bản ghi idempotency

Với một API tạo đơn hàng hoặc khách hàng, client có thể gửi header Idempotency-Key. Server dùng giá trị đó để nhận diện request logic.

Một bản ghi idempotency có thể lưu:

| Trường | Mục đích |
|---|---|
| id | Idempotency key, được đánh dấu @Id |
| requestFingerprint | Hash của payload đã chuẩn hóa |
| status | IN_PROGRESS, COMPLETED hoặc trạng thái xử lý cần thiết |
| resultReference | ID entity hoặc mã kết quả đã tạo |
| createdAt | Thời điểm bắt đầu xử lý |
| completedAt | Thời điểm hoàn thành |
| expiresAt | Thời điểm hết hạn của khóa, nếu chính sách cho phép |

Ví dụ entity:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("idempotency-records")
public class IdempotencyRecord {

    @Id
    private String id;

    private String requestFingerprint;
    private String status;
    private String resultReference;
    private Instant createdAt;
    private Instant completedAt;

    protected IdempotencyRecord() {
    }

    // Constructor và accessor được lược bớt trong ví dụ.
}
```

Khi nhận request:

1. Chuẩn hóa payload theo quy tắc ổn định.
2. Tính request fingerprint.
3. Tìm bản ghi theo idempotency key.
4. Nếu đã COMPLETED và fingerprint giống nhau, trả lại kết quả đã lưu.
5. Nếu key đã tồn tại nhưng fingerprint khác, từ chối vì cùng key đang bị dùng cho request khác.
6. Nếu chưa có, chiếm quyền xử lý khóa bằng một thao tác nguyên tử.
7. Thực hiện nghiệp vụ và lưu kết quả.
8. Đánh dấu bản ghi COMPLETED.

Không dùng timestamp hiện tại, UUID mới hoặc thứ tự field không ổn định trong fingerprint. Hai payload có cùng ý nghĩa cần được chuẩn hóa thành cùng một biểu diễn trước khi hash.

## 5. Tránh race condition khi chiếm idempotency key

Một lỗi phổ biến là thực hiện chuỗi thao tác:

```java
IdempotencyRecord existing =
        operations.findById(idempotencyKey, IdempotencyRecord.class);

if (existing == null) {
    operations.insert(newRecord);
}
```

Đoạn code này không tự bảo đảm tính duy nhất khi có hai request chạy đồng thời. Cả hai có thể cùng đọc thấy null rồi cùng ghi. Kiểm tra trước khi ghi và ghi sau đó là hai thao tác riêng biệt.

Để chống race condition, backend cần cung cấp một cơ chế nguyên tử như:

- Insert-if-absent hoặc put-if-absent.
- Unique constraint trên idempotency key.
- Compare-and-set.
- Transaction có isolation phù hợp.
- Một cơ chế khóa phân tán có thời hạn và fencing token khi cần.

KeyValueAdapter chung không bảo đảm mọi triển khai có compare-and-set hoặc conditional insert. Nếu dùng KeyValueTemplate, phải kiểm tra adapter thực tế có hỗ trợ thao tác nguyên tử nào. Không nên giả định repository.save() tự tạo unique constraint hoặc khóa phân tán.

Có thể đóng gói khả năng này trong một abstraction riêng:

```java
public interface IdempotencyStore {

    /**
     * Atomically creates a record if the key is not already claimed.
     * Returns true only for the caller that successfully claims it.
     */
    boolean tryStart(
            String key,
            String requestFingerprint,
            Instant startedAt
    );

    IdempotencyRecord find(String key);

    void markCompleted(
            String key,
            String resultReference,
            Instant completedAt
    );
}
```

Đây là contract do ứng dụng định nghĩa. Implementation phải dùng primitive nguyên tử của backend; một implementation chỉ gọi find rồi save không đáp ứng contract khi có nhiều request đồng thời.

## 6. Xử lý cùng idempotency key nhưng payload khác

Một idempotency key chỉ nên đại diện cho một request logic. Nếu client gửi cùng key nhưng payload khác, server không nên trả lại kết quả cũ một cách âm thầm hoặc ghi đè bản ghi idempotency.

Ví dụ:

| Lần gọi | Idempotency key | Payload | Kết quả |
|---|---|---|---|
| 1 | req-1001 | Tạo khách hàng An | Xử lý và lưu kết quả |
| 2 | req-1001 | Tạo khách hàng An | Trả lại kết quả lần 1 |
| 3 | req-1001 | Tạo khách hàng Bình | Báo conflict |
| 4 | req-1002 | Tạo khách hàng Bình | Một request mới |

Fingerprint cần bao gồm những field quyết định ý nghĩa nghiệp vụ. Không nên hash toàn bộ JSON thô nếu thứ tự field, định dạng ngày hoặc khoảng trắng có thể khác nhau giữa các lần serialize.

Khi phát hiện cùng key nhưng fingerprint khác, có thể trả lỗi HTTP 409 Conflict hoặc lỗi nghiệp vụ tương ứng. Phản hồi cần hướng dẫn client dùng một idempotency key mới cho request mới.

## 7. Timeout và kết quả không chắc chắn

Timeout là tình huống nguy hiểm nhất khi retry ghi dữ liệu. Ví dụ:

1. Ứng dụng gửi lệnh ghi tới backend.
2. Backend ghi thành công.
3. Phản hồi bị mất trên mạng.
4. Ứng dụng nhận timeout và không biết dữ liệu đã được ghi hay chưa.

Nếu tạo ID mới và gửi lại, dữ liệu có thể bị trùng. Nếu lặp lại một thao tác tăng bộ đếm hoặc phát thanh toán, hiệu ứng có thể xảy ra hai lần.

Cách xử lý:

- Dùng lại cùng entity ID và idempotency key.
- Đọc lại trạng thái theo khóa ổn định nếu backend cho phép.
- So sánh fingerprint hoặc version để xác định request trước đã được áp dụng chưa.
- Nếu kết quả đã hoàn tất, trả lại kết quả đã lưu.
- Nếu chưa có record và lỗi được phân loại là transient, mới thực hiện retry.
- Nếu trạng thái vẫn mơ hồ, giữ trạng thái pending/unknown và thực hiện reconciliation thay vì tạo một request mới.

Không nên coi "không đọc thấy ngay" là bằng chứng tuyệt đối rằng ghi chưa thành công nếu backend có eventual consistency. Khi backend có độ trễ nhất quán, cần chính sách đọc lại, thời gian chờ và cơ chế đối soát phù hợp.

## 8. Phân loại lỗi trước khi retry

Không phải exception nào cũng đáng thử lại. Hãy phân loại theo nguyên nhân và khả năng lỗi tự hết.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi tạm thời | Backend tạm unavailable, connection reset, throttling | Có thể retry có giới hạn |
| Timeout với kết quả mơ hồ | Request ghi có thể đã được áp dụng | Reconcile bằng idempotency key trước khi retry |
| Xung đột đồng thời | Optimistic locking conflict, compare-and-set thất bại | Đọc lại state, tính lại thao tác nếu nghiệp vụ cho phép |
| Lỗi validation | Thiếu field, email sai định dạng | Không retry; sửa dữ liệu đầu vào |
| Lỗi xác thực/phân quyền | Credentials sai, access denied | Không retry mù; sửa quyền hoặc cấu hình |
| Lỗi mapping/serialization | Không chuyển đổi được kiểu dữ liệu | Không retry nếu đầu vào và cấu hình không đổi |
| Lỗi cấu hình | Sai keyspace, thiếu bean, adapter không hỗ trợ thao tác | Sửa cấu hình hoặc code |
| Không tìm thấy dữ liệu | ID không tồn tại | Thường không retry; chỉ retry nếu backend có eventual consistency và nghiệp vụ cho phép |
| Trùng khóa | ID hoặc idempotency key đã tồn tại | Đọc và đối chiếu record; không retry cùng payload một cách mù quáng |

Spring DAO có các nhánh exception như TransientDataAccessException và NonTransientDataAccessException để mô tả nhóm lỗi. Tuy nhiên, adapter cụ thể có thể ném exception riêng hoặc không chuyển đổi mọi lỗi sang cùng hệ phân cấp. Hãy kiểm tra exception thực tế của backend và chuẩn hóa chúng ở ranh giới adapter/service.

Không nên retry mọi DataAccessException. Nhóm này bao gồm cả lỗi tạm thời lẫn lỗi không tạm thời.

## 9. Chính sách retry: số lần thử, backoff và jitter

Một chính sách retry tốt cần giới hạn:

- **Max attempts:** tổng số lần thực hiện tối đa, thường bao gồm lần đầu.
- **Backoff:** thời gian chờ tăng dần giữa các lần thử.
- **Jitter:** độ ngẫu nhiên để nhiều client không cùng retry một thời điểm.
- **Deadline:** tổng thời gian tối đa cho toàn bộ request.
- **Retry budget:** giới hạn tỷ lệ retry để không làm backend quá tải.
- **Retry-After:** tôn trọng thời gian chờ do backend hoặc gateway yêu cầu nếu có.

Backoff lũy thừa có thể được mô tả:

\[
delay_n = \min(delay_{max}, delay_{base} \times multiplier^{n-1})
\]

Jitter thêm một khoảng ngẫu nhiên vào thời gian chờ để phân tán tải. Không retry vô hạn hoặc chờ một khoảng cố định ngắn khi backend đang quá tải.

Ví dụ cấu hình với Spring Retry:

```java
import java.util.Map;

import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

RetryTemplate retryTemplate = new RetryTemplate();

SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy(
        3,
        Map.of(TransientDataAccessException.class, true),
        true
);

ExponentialBackOffPolicy backOffPolicy =
        new ExponentialBackOffPolicy();

backOffPolicy.setInitialInterval(100L);
backOffPolicy.setMultiplier(2.0);
backOffPolicy.setMaxInterval(1000L);

retryTemplate.setRetryPolicy(retryPolicy);
retryTemplate.setBackOffPolicy(backOffPolicy);
```

Sau đó thực hiện thao tác:

```java
Customer saved = retryTemplate.execute(context ->
        customerRepository.save(customer)
);
```

Spring Retry là thư viện riêng, không tự động được thêm chỉ vì dự án dùng Spring Data KeyValue. Cần khai báo dependency và cấu hình theo phiên bản dự án. Ví dụ này chỉ retry TransientDataAccessException; trong hệ thống thực tế cần xác nhận exception của adapter được phân loại đúng. Cấu hình trên cũng minh họa exponential backoff cơ bản, chưa thêm jitter hoặc deadline riêng.

RetryTemplate không tự làm một thao tác non-idempotent trở nên idempotent. Chỉ dùng wrapper này cho thao tác đã có cơ chế chống lặp hoặc được xác nhận an toàn khi thực hiện lại.

## 10. Không sinh lại ID hoặc side effect bên trong retry callback

Một lỗi thường gặp là sinh ID mới trong mỗi lần thực hiện callback:

```java
// Không an toàn: mỗi lần retry có thể tạo một entity khác.
Customer saved = retryTemplate.execute(context -> {
    String id = UUID.randomUUID().toString();

    Customer customer =
            new Customer(id, request.name(), request.email());

    return customerRepository.save(customer);
});
```

Cách sửa là tạo ID một lần trước khi retry:

```java
String customerId = UUID.randomUUID().toString();

Customer customer =
        new Customer(customerId, request.name(), request.email());

Customer saved = retryTemplate.execute(context ->
        customerRepository.save(customer)
);
```

Nếu client có thể gửi lại request qua nhiều lần gọi HTTP độc lập, ID ngẫu nhiên chỉ được tạo một lần trong lần gọi đầu tiên là chưa đủ. Cần nhận idempotency key ổn định từ client hoặc lưu mapping giữa key request và kết quả.

Tương tự, không gửi email, publish message hoặc gọi dịch vụ thanh toán bên trong callback retry nếu chưa có cơ chế deduplicate. Callback có thể chạy nhiều lần.

## 11. Thiết kế thao tác theo loại nghiệp vụ

### 11.1. Tạo entity

Dùng idempotency key hoặc entity ID ổn định. Nếu request đã hoàn thành, trả lại kết quả cũ. Nếu cùng key nhưng payload khác, trả conflict.

Không dựa vào việc kiểm tra findById rồi insert như một bảo đảm duy nhất khi có concurrent request. Backend phải hỗ trợ thao tác chiếm khóa nguyên tử.

### 11.2. Cập nhật entity

Một lệnh đặt giá trị cố định thường dễ làm idempotent hơn lệnh cộng/trừ:

```java
Customer updated = new Customer(
        existing.getId(),
        request.name(),
        request.email()
);

repository.save(updated);
```

Nếu lặp lại cùng payload và cùng ID, trạng thái mong muốn không thay đổi. Tuy nhiên, cần xem xét timestamp tự cập nhật, version, domain event hoặc audit side effect.

### 11.3. Tăng bộ đếm hoặc cộng dồn

Thao tác sau không idempotent:

```java
counter.setValue(counter.getValue() + 1);
repository.save(counter);
```

Nếu retry, bộ đếm có thể tăng nhiều lần. Có thể thay bằng lệnh đặt giá trị tuyệt đối nếu client có version, hoặc dùng operation ID để deduplicate từng lần tăng. Backend cần cung cấp atomic increment hoặc compare-and-set nếu nhiều writer cùng cập nhật.

### 11.4. Xóa entity

Xóa theo ID có thể idempotent về trạng thái cuối nếu mục tiêu là "bản ghi không còn tồn tại". Nhưng event, audit hoặc notification phát ra khi xóa vẫn có thể lặp lại. Nếu nghiệp vụ cần phát đúng một sự kiện xóa, hãy dùng event ID hoặc trạng thái xử lý riêng để deduplicate.

## 12. Optimistic locking và thao tác read-modify-write

Một chuỗi đọc, tính toán rồi ghi có thể mất cập nhật khi hai request cùng thao tác:

1. Request A đọc version 4.
2. Request B cũng đọc version 4.
3. A ghi giá trị mới.
4. B ghi dựa trên dữ liệu cũ và ghi đè kết quả của A.

Nếu backend và mapping infrastructure hỗ trợ version property/optimistic locking, có thể phát hiện xung đột và đọc lại state trước khi tính toán lại. Khả năng này phụ thuộc adapter và backend; không nên giả định mọi KeyValueAdapter đều hỗ trợ optimistic locking.

Ví dụ entity có version metadata trong mô hình Spring Data:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("inventory")
public class InventoryItem {

    @Id
    private String id;

    @Version
    private Long version;

    private int quantity;
}
```

Annotation @Version chỉ có ý nghĩa nếu store/adapter và mapping infrastructure đang dùng hỗ trợ versioning. Nếu adapter không hỗ trợ, việc thêm field version không tự tạo compare-and-set hoặc bảo vệ cập nhật đồng thời.

Khi gặp conflict, chỉ retry sau khi đọc state mới và tính lại thao tác theo quy tắc nghiệp vụ. Không lặp lại nguyên trạng một object cũ vì nó có thể ghi đè thay đổi của request khác.

## 13. Xử lý lỗi sau khi một phần nghiệp vụ đã hoàn tất

Một request có thể gồm nhiều bước:

1. Ghi entity vào KeyValue store.
2. Gửi event.
3. Gọi dịch vụ bên ngoài.
4. Đánh dấu idempotency record COMPLETED.

Nếu bước 3 lỗi sau khi bước 1 thành công, retry toàn bộ có thể ghi lại entity và gửi event lần nữa. Hãy xác định ranh giới nhất quán:

- Nếu tất cả thao tác nằm trong cùng transaction được backend hỗ trợ, dùng transaction theo hợp đồng đó.
- Nếu không có transaction xuyên suốt, thiết kế từng bước có thể lặp lại và có trạng thái tiến trình.
- Dùng outbox khi cần ghi dữ liệu và thông điệp trong cùng ranh giới transaction.
- Dùng idempotency key ở dịch vụ downstream nếu API của nó hỗ trợ.
- Lưu kết quả từng bước để lần retry tiếp tục từ trạng thái đã hoàn thành.

Không nên đánh dấu COMPLETED trước khi các hiệu ứng bắt buộc đã được xác nhận. Ngược lại, nếu side effect đã hoàn tất nhưng không thể ghi trạng thái COMPLETED, lần retry cần có cách xác minh hoặc deduplicate ở hệ thống nhận.

## 14. Map adapter và giới hạn khi triển khai idempotency

MapKeyValueAdapter phù hợp để học mapping, repository và thao tác key-value trong bộ nhớ. Nhưng nó không cung cấp một cơ chế idempotency bền vững cho nhiều instance.

Các giới hạn cần nhớ:

- Dữ liệu Map mất khi JVM kết thúc.
- Mỗi instance ứng dụng có vùng dữ liệu riêng.
- Không có unique constraint dùng chung giữa nhiều tiến trình.
- Một chuỗi find rồi save không phải thao tác nguyên tử.
- Không có bảo đảm transaction bền vững hoặc distributed lock chỉ vì dùng KeyValueTemplate.
- Idempotency record lưu trong Map cũng mất khi restart, nên không thể chống retry xuyên qua lần khởi động lại.

Với môi trường production, idempotency record và dữ liệu nghiệp vụ cần được lưu trong backend có primitive nguyên tử phù hợp. Nếu dùng Redis, database quan hệ hoặc một key-value store chuyên dụng, hãy dùng module tích hợp và tính năng atomic/transaction tương ứng của backend đó.

## 15. Kiểm thử tính idempotent và chính sách retry

Không chỉ kiểm thử lần gọi thành công. Cần mô phỏng request lặp, timeout mơ hồ, lỗi transient và lỗi permanent.

Một số trường hợp:

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Cùng idempotency key, cùng payload gửi hai lần | Cùng một kết quả nghiệp vụ, không tạo bản ghi trùng |
| Cùng key, payload khác | Conflict rõ ràng |
| Timeout sau khi backend đã ghi | Lần gọi lại nhận ra kết quả đã hoàn tất |
| Lỗi transient trước khi ghi | Retry trong giới hạn và cuối cùng thành công hoặc trả lỗi |
| Lỗi validation | Không retry |
| Hai request đồng thời cùng key | Chỉ một request chiếm được khóa |
| Callback retry chạy nhiều lần | ID và request fingerprint vẫn ổn định |
| Consumer nhận event trùng | Side effect downstream chỉ được áp dụng một lần theo deduplication policy |
| Hết retry budget | Trả lỗi có thể quan sát và có đường xử lý tiếp theo |

Ví dụ kiểm thử callback không sinh ID mới:

```java
String stableId = "customer-request-1001";

Customer customer =
        new Customer(stableId, "An", "an@example.com");

AtomicInteger attempts = new AtomicInteger();

Customer result = retryTemplate.execute(context -> {
    attempts.incrementAndGet();

    return repository.save(customer);
});
```

Trong test thực tế, có thể cấu hình mock adapter/repository ném transient exception ở lần đầu và thành công ở lần tiếp theo. Xác minh tất cả lần gọi dùng cùng stableId và payload.

Cần có test concurrency với backend thật nếu hệ thống dựa vào unique constraint, conditional insert hoặc compare-and-set. Mock đơn giản không chứng minh thao tác nguyên tử hoạt động trong môi trường nhiều writer.

## 16. Quan sát và vận hành retry

Retry cần được quan sát như một phần của hệ thống, không chỉ là vòng lặp trong code.

Nên ghi nhận:

- Số lần retry theo loại thao tác và nhóm exception.
- Số request thành công sau retry.
- Số request hết retry budget.
- Thời gian chờ tổng cộng và latency cuối cùng.
- Số idempotency key bị conflict.
- Số request đang IN_PROGRESS quá thời hạn.
- Số lần reconciliation phát hiện thao tác đã hoàn tất trước timeout.

Không ghi idempotency key hoặc payload nhạy cảm làm metric label nếu chúng có cardinality cao. Log nên che thông tin cá nhân và giữ correlation ID đủ để truy vết.

Khi backend quá tải, retry có thể làm tăng tải và kéo dài sự cố. Hãy kết hợp circuit breaker, rate limit, queue hoặc bulkhead nếu phù hợp. Không retry đồng thời ở nhiều tầng mà không tính tổng số lần gọi; ví dụ HTTP client retry ba lần, service retry ba lần và worker retry ba lần có thể tạo số lần gọi lớn hơn dự kiến.

## 17. Checklist thiết kế thao tác lặp lại an toàn

1. Xác định thao tác có thực sự idempotent ở cấp nghiệp vụ hay không.
2. Dùng entity ID và idempotency key ổn định giữa các lần retry.
3. Tạo ID ngoài retry callback; không sinh ID mới cho mỗi lần thử.
4. Tính fingerprint từ payload đã chuẩn hóa.
5. Từ chối cùng idempotency key nếu payload khác.
6. Dùng thao tác atomic claim/unique constraint khi có concurrent request.
7. Phân loại exception transient và permanent theo backend thực tế.
8. Với timeout ghi, reconcile trước khi gửi lại.
9. Đặt max attempts, backoff, jitter, deadline và retry budget.
10. Không retry side effect không idempotent nếu không có deduplication.
11. Dùng optimistic locking/compare-and-set khi cần bảo vệ read-modify-write và backend hỗ trợ.
12. Kiểm thử request lặp, concurrency, timeout mơ hồ và lỗi permanent.
13. Theo dõi retry và trạng thái idempotency record.
14. Xác minh Map adapter có đáp ứng yêu cầu vòng đời hay không; không dùng Map làm kho idempotency production cần độ bền.

Thiết kế retry an toàn bắt đầu từ việc nhận diện cùng một yêu cầu qua nhiều lần gửi, giữ ổn định keyspace và ID, rồi chỉ thử lại những lỗi có khả năng tạm thời. Spring Data KeyValue cung cấp abstraction entity, keyspace, repository và adapter; tính nguyên tử, độ bền và khả năng chống xử lý trùng vẫn phụ thuộc backend cùng thiết kế của ứng dụng.
