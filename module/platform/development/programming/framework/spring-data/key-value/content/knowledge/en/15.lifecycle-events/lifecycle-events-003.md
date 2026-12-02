# Sự kiện trước và sau khi đọc hoặc xóa theo khóa

Một thao tác đọc hoặc xóa trong kho khóa–giá trị có thể cần tạo điểm móc để ghi audit, đo thời gian, kiểm tra quyền truy cập hoặc làm mới cache. Ứng dụng có thể phát sự kiện trước và sau thao tác, mang theo **keyspace** cùng **key/ID** để listener biết chính xác địa chỉ dữ liệu đang được xử lý.

Trong `SPRING_DATA_KEY_VALUE`, Repository và `KeyValueOperations` cung cấp API truy cập dữ liệu, còn `KeyValueTemplate` điều phối thao tác xuống `KeyValueAdapter`. Hợp đồng KeyValue chung không nên được hiểu là mọi adapter đều tự phát cùng một bộ sự kiện trước/sau cho mọi lần đọc hoặc xóa. Nếu cần hành vi nhất quán ở cấp ứng dụng, có thể phát application event tại service bao quanh thao tác Repository/Template; event riêng do adapter phát thì cần được xác minh theo implementation và phiên bản đang dùng.

## 1. Vì sao cần sự kiện quanh thao tác đọc và xóa?

Một thao tác theo ID thường được định vị bằng cặp `(keyspace, key)`. Chỉ có ID có thể chưa đủ để nhận diện bản ghi vì nhiều keyspace có thể dùng cùng một giá trị ID.

Ví dụ:

```text
customers / C-100 -> Customer
orders    / C-100 -> Order
```

Sự kiện nên mang cả keyspace và key để listener phân biệt hai địa chỉ. Các mục đích thường gặp:

| Thời điểm | Mục đích | Ví dụ |
|---|---|---|
| Trước khi đọc | Kiểm tra quyền, ghi dấu bắt đầu, đo thời gian | Ghi nhận service sắp đọc `customers/C-100` |
| Sau khi đọc | Audit kết quả, thống kê hit/miss, bổ sung cache | Ghi nhận có tìm thấy khách hàng hay không |
| Trước khi xóa | Kiểm tra quy tắc nghiệp vụ, ghi nhận ý định xóa | Kiểm tra khách hàng có đang được tham chiếu không |
| Sau khi xóa | Audit thao tác đã hoàn tất, làm mới cache hoặc phát sự kiện domain | Xóa cache khách hàng sau khi thao tác xóa trả về bình thường |

Sự kiện giúp tách phần quan sát và phản ứng phụ khỏi luồng truy cập dữ liệu chính. Tuy nhiên, listener không tự tạo transaction, không bảo đảm dữ liệu đã được lưu bền và cũng không thay thế kiểm tra quyền tại service.

## 2. Phân biệt event của framework/adapter và application event

Spring có cơ chế `ApplicationEventPublisher` và `@EventListener` để các bean trao đổi sự kiện trong cùng ApplicationContext. Ứng dụng có thể định nghĩa event riêng cho các thao tác đọc/xóa và phát event tại ranh giới service.

Một số module lưu trữ hoặc adapter có thể phát event riêng trong quá trình thao tác. Các event đó phản ánh chi tiết mà implementation cụ thể công bố. Không nên mặc định mọi `KeyValueAdapter` đều phát event trước và sau mỗi lần gọi `findById` hoặc `delete` với cùng tên, cùng payload và cùng thứ tự.

| Cách phát event | Ai quyết định thời điểm? | Phạm vi bảo đảm |
|---|---|---|
| Application event do service phát | Ứng dụng kiểm soát vị trí phát trước/sau lời gọi | Nhất quán theo những service đi qua điểm phát event đó |
| Event do adapter/backend phát | Implementation adapter/backend kiểm soát | Chỉ theo hành vi được adapter cụ thể công bố |
| Entity callback hoặc mapping callback | Mapping/store infrastructure gọi tại lifecycle point được hỗ trợ | Phục vụ bước mapping/chuyển đổi tương ứng, không mặc nhiên bao phủ mọi thao tác xóa/đọc |

Nếu yêu cầu là “mọi lần đọc/xóa qua ứng dụng đều phải phát event”, hãy đặt event ở service hoặc một lớp truy cập dữ liệu dùng chung mà mọi luồng đều đi qua. Nếu cần quan sát thao tác ở mức backend, hãy kiểm tra API event của adapter cụ thể và bổ sung integration test.

## 3. Thiết kế event mang keyspace và key

Một event nên chứa lượng thông tin đủ để listener hiểu thao tác mà không phải mang toàn bộ entity hoặc dữ liệu nhạy cảm. Ví dụ dưới đây dùng Java record để biểu diễn event do ứng dụng định nghĩa:

```java
public record KeyValueOperationEvent(
        Operation operation,
        Phase phase,
        String keyspace,
        String key,
        Boolean found
) {
    public enum Operation {
        READ,
        DELETE
    }

    public enum Phase {
        BEFORE,
        AFTER
    }
}
```

Ý nghĩa các trường:

- `operation`: loại thao tác, trong ví dụ là `READ` hoặc `DELETE`.
- `phase`: event được phát trước hay sau lời gọi lưu trữ.
- `keyspace`: namespace chứa dữ liệu.
- `key`: ID được dùng để định vị value trong keyspace.
- `found`: kết quả tìm thấy khi đọc; để `null` ở event trước khi đọc và trong event xóa.

Với entity dùng ID kiểu `UUID` hoặc kiểu khác, có thể chuẩn hóa ID thành một biểu diễn chuỗi ổn định theo quy ước ứng dụng. Tránh dùng `toString()` tùy tiện nếu định dạng đó không ổn định hoặc không thể khôi phục. Cũng không nên đưa toàn bộ entity vào event nếu listener chỉ cần biết keyspace và key.

## 4. Phát event trước và sau khi đọc theo key

`KeyValueOperations` cho phép tìm entity theo ID, kiểu domain và keyspace. Service có thể phát event trước khi gọi thao tác đọc, rồi phát event sau khi đã nhận kết quả:

```java
import java.util.Optional;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerKeyValueService {

    private static final String KEYSPACE = "customers";

    private final KeyValueOperations operations;
    private final ApplicationEventPublisher eventPublisher;

    public CustomerKeyValueService(
            KeyValueOperations operations,
            ApplicationEventPublisher eventPublisher) {
        this.operations = operations;
        this.eventPublisher = eventPublisher;
    }

    public Optional<Customer> findById(String id) {
        eventPublisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.BEFORE,
                KEYSPACE,
                id,
                null
        ));

        Customer customer = operations.findById(
                id,
                Customer.class,
                KEYSPACE
        );

        eventPublisher.publishEvent(new KeyValueOperationEvent(
                KeyValueOperationEvent.Operation.READ,
                KeyValueOperationEvent.Phase.AFTER,
                KEYSPACE,
                id,
                customer != null
        ));

        return Optional.ofNullable(customer);
    }
}
```

Luồng này có các điểm rõ ràng:

1. Event `READ/BEFORE` được phát trước khi gọi `findById`.
2. Service gọi `KeyValueOperations.findById` với ID, kiểu `Customer` và keyspace `customers`.
3. Khi lời gọi trả về bình thường, event `READ/AFTER` được phát; trường `found` cho biết có nhận được entity hay không.
4. Kết quả được trả về dưới dạng `Optional<Customer>`.

Nếu thao tác đọc ném exception, đoạn mã trên không phát `READ/AFTER`; exception tiếp tục truyền lên caller. Nếu muốn quan sát lỗi, có thể bổ sung phase `FAILED` và phát event trong nhánh `catch`, đồng thời bảo đảm listener lỗi không che mất exception gốc.

Event `READ/AFTER` có nghĩa thao tác đọc đã trả về bình thường. `found = false` biểu thị không có value tại key đó; đây không phải lỗi backend.

## 5. Phát event trước và sau khi xóa theo key

Xóa theo key cũng có thể được bao quanh bởi event trước/sau:

```java
public void deleteById(String id) {
    eventPublisher.publishEvent(new KeyValueOperationEvent(
            KeyValueOperationEvent.Operation.DELETE,
            KeyValueOperationEvent.Phase.BEFORE,
            KEYSPACE,
            id,
            null
    ));

    operations.delete(id, KEYSPACE);

    eventPublisher.publishEvent(new KeyValueOperationEvent(
            KeyValueOperationEvent.Operation.DELETE,
            KeyValueOperationEvent.Phase.AFTER,
            KEYSPACE,
            id,
            null
    ));
}
```

Event `DELETE/BEFORE` biểu thị ứng dụng chuẩn bị yêu cầu xóa địa chỉ `customers/id`. Event `DELETE/AFTER` biểu thị lời gọi `operations.delete` đã trả về bình thường.

Không nên diễn giải `DELETE/AFTER` thành bằng chứng chắc chắn rằng một value đã tồn tại và bị xóa. Một số hợp đồng xóa không trả về cờ cho biết key có tồn tại trước đó hay không; thao tác có thể hoàn tất bình thường ngay cả khi key không tồn tại. Nếu nghiệp vụ cần phân biệt “đã xóa” với “không có bản ghi”, cần một API/backend cung cấp kết quả phù hợp. Kiểm tra `contains` trước khi xóa có thể hữu ích cho thông báo, nhưng hai lời gọi riêng biệt có thể gặp race condition khi có tiến trình khác thay đổi key.

## 6. Đăng ký listener bằng `@EventListener`

Listener là một Spring bean có phương thức nhận event. Ví dụ:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class CustomerKeyValueListener {

    @EventListener
    public void onKeyValueOperation(KeyValueOperationEvent event) {
        if (event.operation() == KeyValueOperationEvent.Operation.READ
                && event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            if (Boolean.TRUE.equals(event.found())) {
                // Ghi nhận một lần đọc thành công.
            } else {
                // Ghi nhận cache/data miss.
            }
        }

        if (event.operation() == KeyValueOperationEvent.Operation.DELETE
                && event.phase() == KeyValueOperationEvent.Phase.AFTER) {
            // Làm mới cache hoặc ghi audit thao tác xóa đã hoàn tất.
        }
    }
}
```

`ApplicationEventPublisher` phát event trong ApplicationContext và listener phù hợp sẽ nhận event. Với cấu hình mặc định, listener thường chạy đồng bộ trong luồng phát event. Nếu listener đồng bộ ném exception, exception có thể truyền ngược về caller. Vì vậy listener audit hoặc metrics nên được thiết kế gọn, có xử lý lỗi phù hợp và tránh làm hỏng thao tác lưu trữ chỉ vì một bước quan sát thất bại.

Nếu chuyển listener sang xử lý bất đồng bộ, thao tác đọc/xóa có thể kết thúc trước khi listener chạy. Khi đó event không còn là điểm chặn để kiểm tra trước thao tác, và thứ tự xử lý giữa các event có thể khác thứ tự phát. Cần thiết kế lại nếu yêu cầu nghiệp vụ phụ thuộc thứ tự hoặc kết quả listener.

## 7. Ý nghĩa và giới hạn của từng phase

| Phase | Điều đã biết | Điều chưa thể kết luận |
|---|---|---|
| `READ/BEFORE` | Ứng dụng sắp gọi thao tác đọc key đã chỉ định | Chưa biết key có tồn tại hoặc backend có đọc thành công không |
| `READ/AFTER`, `found=true` | Lời gọi đọc trả về một entity | Không chứng minh entity không bị thay đổi ngay sau đó |
| `READ/AFTER`, `found=false` | Lời gọi đọc trả về không có entity | Không đồng nghĩa backend bị lỗi |
| `DELETE/BEFORE` | Ứng dụng sắp yêu cầu xóa key | Chưa biết key có tồn tại hoặc xóa có thành công không |
| `DELETE/AFTER` | Lời gọi xóa trả về bình thường | Không nhất thiết chứng minh trước đó có value và value đã bị loại bỏ |

Nếu cần phase `FAILED`, hãy định nghĩa rõ event được phát khi nào: lỗi trước khi gọi adapter, lỗi từ adapter, hay lỗi do listener. Ba trường hợp này có ý nghĩa khác nhau. Không nên gộp lỗi của listener sau thao tác thành lỗi của thao tác lưu trữ.

## 8. Event trước thao tác không tự thay thế authorization

Một listener nhận `READ/BEFORE` có thể ghi nhận ý định đọc hoặc kiểm tra một điều kiện bổ sung. Tuy nhiên, nếu listener không có cơ chế veto được thiết kế rõ ràng, việc phát event không tự ngăn thao tác đọc. Với listener đồng bộ, exception có thể dừng luồng gọi, nhưng dùng exception của listener như cơ chế authorization chung sẽ khiến luồng điều khiển khó hiểu.

Kiểm tra quyền nên được thực hiện rõ ràng trong service hoặc security layer trước khi phát event và gọi Repository/Template. Event phù hợp để quan sát hoặc thông báo một mốc vòng đời; nó không thay thế quy tắc bảo mật, validation hoặc kiểm soát tham chiếu.

Tương tự, `DELETE/BEFORE` có thể giúp ghi nhận yêu cầu xóa hoặc kiểm tra điều kiện nghiệp vụ, nhưng quy tắc như “không xóa khách hàng còn đơn hàng đang mở” nên được thể hiện rõ trong service/domain logic và cần bảo đảm nhất quán với backend.

## 9. Event và transaction: không mặc định có rollback

Application event đồng bộ chỉ có nghĩa listener được gọi trong luồng phát event. Nó không tự tạo transaction cho thao tác KeyValue. Nếu `DELETE/AFTER` được phát sau khi adapter đã xóa value, listener thất bại không tự khôi phục value đã xóa.

Nếu backend cùng transaction manager hỗ trợ transaction và thao tác thực sự tham gia transaction đó, có thể cân nhắc `@TransactionalEventListener` để gắn xử lý event với các phase transaction như `AFTER_COMMIT`. Nhưng điều này chỉ có ý nghĩa khi transaction tồn tại và adapter/backend tham gia đúng transaction. Không nên suy ra `MapKeyValueAdapter` có transaction chỉ vì service được gắn `@Transactional`.

Đối với xử lý phụ cần độ tin cậy cao, chẳng hạn gửi thông báo hoặc đồng bộ hệ thống ngoài, event trong bộ nhớ không bảo đảm giao nhận sau khi tiến trình dừng. Hãy cân nhắc outbox hoặc cơ chế message bền vững phù hợp với backend và yêu cầu nghiệp vụ.

## 10. Thiết kế listener an toàn và dễ vận hành

Listener nên làm công việc nhỏ và có giới hạn:

- Audit: ghi operation, phase, keyspace, key đã được chuẩn hóa và thời điểm.
- Metrics: tăng bộ đếm read hit/miss hoặc số lần xóa theo loại entity.
- Cache invalidation: xóa cache theo keyspace và key sau thao tác xóa hoàn tất.
- Quan sát lỗi: ghi nhận loại lỗi và correlation ID nếu ứng dụng cung cấp.

Tránh các việc sau:

- Gửi toàn bộ entity hoặc dữ liệu nhạy cảm vào event khi listener không cần.
- Gọi lại chính Repository trong listener mà không có kiểm soát, gây vòng lặp event.
- Thực hiện tác vụ mạng dài trong listener đồng bộ, làm tăng latency của request.
- Giả định listener bất đồng bộ hoàn tất trước khi service trả kết quả.
- Coi event sau xóa là bằng chứng về durability hoặc transaction commit nếu backend không cung cấp bảo đảm đó.

Key hoặc ID cũng có thể là dữ liệu nhạy cảm. Nếu dùng event cho audit/metrics, hãy cân nhắc băm, rút gọn hoặc thay bằng correlation token theo chính sách logging của ứng dụng.

## 11. Kiểm thử event trước và sau thao tác

Kiểm thử nên xác nhận cả thứ tự phát và trạng thái dữ liệu:

1. Gọi service đọc một key tồn tại và xác nhận event `READ/BEFORE` xuất hiện trước `READ/AFTER` với `found=true`.
2. Đọc key không tồn tại và xác nhận `READ/AFTER` có `found=false`, không xem đây là backend failure.
3. Gây lỗi khi đọc và xác nhận event `READ/AFTER` không được phát theo quy ước; nếu có `FAILED`, xác nhận phase đó được phát.
4. Gọi xóa và xác nhận event `DELETE/BEFORE` đứng trước lời gọi xóa, `DELETE/AFTER` chỉ xuất hiện khi lời gọi trả về bình thường.
5. Gây lỗi khi xóa và xác nhận không phát `DELETE/AFTER`.
6. Kiểm tra listener đồng bộ ném exception có ảnh hưởng caller như thiết kế hay không.
7. Nếu listener chạy async hoặc dùng transaction event, kiểm tra thứ tự và phase thực tế bằng integration test.

Unit test có thể dùng event collector hoặc mock `ApplicationEventPublisher` để xác minh service phát đúng event. Integration test với `KeyValueTemplate` và adapter thật cần xác minh thao tác đọc/xóa có hành vi như mong đợi. Test với Map adapter chỉ xác minh trạng thái trong bộ nhớ của adapter đó.

## 12. Ghi nhớ

- Địa chỉ dữ liệu nên được nhận diện bằng cặp `(keyspace, key)`; ID đơn lẻ có thể trùng giữa các keyspace.
- Application event do service phát giúp kiểm soát rõ thời điểm trước/sau thao tác đọc hoặc xóa.
- Không mặc định mọi `KeyValueAdapter` phát cùng một bộ framework event cho mỗi lần đọc/xóa; event tích hợp phụ thuộc implementation và phiên bản.
- `READ/AFTER` có thể ghi nhận hit/miss; `DELETE/AFTER` biểu thị lời gọi xóa hoàn tất bình thường, không nhất thiết chứng minh đã có value bị xóa.
- Listener đồng bộ có thể ảnh hưởng trực tiếp caller nếu ném exception; listener async không bảo đảm hoàn tất trước khi thao tác trả về.
- Event không tự cung cấp authorization, transaction, rollback hay durability. `@TransactionalEventListener` chỉ có ý nghĩa khi transaction manager và backend thực sự hỗ trợ.
- Giữ payload event tối thiểu, tránh lộ dữ liệu nhạy cảm và kiểm thử thứ tự event cùng hành vi adapter thực tế.

