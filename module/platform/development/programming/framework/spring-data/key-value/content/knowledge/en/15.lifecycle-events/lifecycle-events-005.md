# Đăng ký ApplicationListener hoặc @EventListener

Trong module **SPRING_DATA_KEY_VALUE**, Spring Data KeyValue quản lý entity qua `KeyValueTemplate`, repository, keyspace và adapter. Ở một số điểm trong vòng đời lưu trữ, hạ tầng có thể phát sự kiện để ứng dụng phản ứng khi entity được lưu hoặc xóa. Spring Framework cung cấp hai cách đăng ký listener phổ biến: triển khai `ApplicationListener` hoặc đánh dấu một phương thức bằng `@EventListener`.

Listener giúp tách phần phản ứng sau một thao tác lưu trữ khỏi service thực hiện thao tác đó. Ví dụ, ứng dụng có thể ghi log, cập nhật một bộ đếm, làm mới cache hoặc phát một thông báo nội bộ sau khi entity được lưu. Cần chọn đúng loại sự kiện và thời điểm xử lý; listener không tự thay thế transaction, cơ chế retry hay hàng đợi bền vững.

## 1. Sự kiện vòng đời trong Spring

Spring sử dụng cơ chế application event để một thành phần phát sự kiện và các thành phần khác đăng ký nhận. Thành phần phát sự kiện thường dùng `ApplicationEventPublisher`; listener nhận sự kiện khi publisher gửi nó vào `ApplicationContext`.

Với Spring Data, các event vòng đời có thể biểu thị những mốc như trước khi lưu, sau khi lưu hoặc sau khi xóa. Tên và tập event cụ thể phụ thuộc module Spring Data và phiên bản được dùng. Với adapter KeyValue, hãy kiểm tra event mà `KeyValueTemplate`/adapter đang dùng thực sự phát ra trước khi chọn listener.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Service gọi Repository hoặc KeyValueTemplate] --> B[Spring Data thực hiện thao tác]
    B --> C[ApplicationEventPublisher phát event nếu được hỗ trợ]
    C --> D[ApplicationContext phân phối event]
    D --> E[ApplicationListener]
    D --> F[@EventListener]
    E --> G[Log / cache / metric / xử lý nội bộ]
    F --> G
```

Listener chỉ nhận được event khi thao tác và cấu hình thực tế có phát event đó, publisher được nối với Spring context và bean listener được đăng ký.

## 2. Phân biệt ApplicationListener và @EventListener

| Cách đăng ký | Cách hoạt động | Khi phù hợp |
|---|---|---|
| `ApplicationListener<E>` | Một bean triển khai interface và định nghĩa `onApplicationEvent` | Listener có cấu trúc rõ, cần kiểu event cụ thể hoặc muốn tái sử dụng như một bean độc lập |
| `@EventListener` | Đánh dấu phương thức trong bean; Spring đăng ký phương thức làm listener | Muốn viết handler gọn, một bean có thể có nhiều phương thức xử lý event |

Cả hai cách đều sử dụng cơ chế event của Spring. Thông thường, chỉ cần chọn một cách cho cùng một xử lý. Nếu đăng ký cả hai listener cho cùng một event, xử lý có thể chạy hai lần.

## 3. Đăng ký listener bằng ApplicationListener

Một listener dạng interface triển khai `ApplicationListener` và chỉ định kiểu event cần nhận. Ví dụ dưới đây minh họa việc nhận event sau khi lưu entity; import và loại event cụ thể cần đối chiếu với phiên bản Spring Data KeyValue trong dự án:

```java
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.AfterSaveEvent;

@Component
public class CustomerSavedListener
        implements ApplicationListener<AfterSaveEvent> {

    @Override
    public void onApplicationEvent(AfterSaveEvent event) {
        Object savedObject = event.getSource();
        // Ghi log hoặc thực hiện xử lý nội bộ nhẹ
    }
}
```

`@Component` giúp component scan đăng ký listener thành bean. Listener khai báo kiểu event mà nó nhận; nếu cần xử lý riêng một entity type, có thể kiểm tra payload của event hoặc dùng cơ chế lọc event phù hợp với API của phiên bản đang dùng.

Nếu listener chỉ quan tâm một kiểu entity nhưng event không cung cấp generic type phù hợp, có thể kiểm tra kiểu đối tượng nguồn:

```java
@Override
public void onApplicationEvent(AfterSaveEvent event) {
    Object source = event.getSource();

    if (source instanceof Customer customer) {
        // Xử lý riêng cho Customer
    }
}
```

Không nên thực hiện công việc kéo dài hoặc gọi hệ thống ngoài trong listener đồng bộ nếu nó làm tăng thời gian của thao tác lưu. Nếu cần xử lý nặng, hãy chuyển công việc sang executor, message broker hoặc cơ chế xử lý nền phù hợp.

## 4. Đăng ký listener bằng @EventListener

`@EventListener` cho phép đánh dấu trực tiếp phương thức xử lý event. Bean chứa phương thức vẫn phải được Spring quản lý, thường bằng `@Component` hoặc `@Service`.

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.data.keyvalue.core.event.AfterSaveEvent;

@Component
public class CustomerEventHandlers {

    @EventListener
    public void onCustomerSaved(AfterSaveEvent event) {
        Object source = event.getSource();

        if (source instanceof Customer customer) {
            // Ghi log, cập nhật metric hoặc xử lý nội bộ
        }
    }
}
```

Spring phát hiện phương thức `@EventListener` trong bean và đăng ký nó với event multicaster của application context. Không cần tự tạo `ApplicationListener` cho phương thức này.

Nếu event type được xác định rõ, có thể khai báo tham số trực tiếp theo kiểu event. Điều này giúp handler dễ đọc và tránh phải lọc nhiều loại event trong cùng phương thức.

## 5. Chọn event theo thời điểm vòng đời

Tên event phản ánh thời điểm mà listener được gọi. Với các event vòng đời được store hỗ trợ, những nhóm thường gặp có ý nghĩa như sau:

| Thời điểm | Mục đích xử lý | Lưu ý |
|---|---|---|
| Trước khi chuyển đổi/lưu | Chuẩn hóa hoặc kiểm tra dữ liệu trước khi ghi | Không dùng listener thay validation nghiệp vụ chính |
| Trước khi ghi vào adapter | Quan sát dữ liệu chuẩn bị được lưu | Không giả định mọi store phát event này |
| Sau khi lưu thành công | Ghi log, metric hoặc yêu cầu làm mới cache | Xác minh thao tác lưu đã hoàn tất theo hợp đồng event |
| Sau khi xóa | Dọn cache hoặc cập nhật trạng thái phụ | Xác định event có mang entity, ID hay keyspace |

Một số module Spring Data dùng các event như `BeforeSaveEvent` và `AfterSaveEvent`; module hoặc adapter khác có thể có tên và payload khác. Đừng sao chép tên event từ Spring Data MongoDB, Redis hoặc JDBC sang KeyValue mà chưa kiểm tra API của đúng dependency.

## 6. Đăng ký handler cho nhiều event

Một bean có thể chứa nhiều phương thức `@EventListener`, mỗi phương thức nhận một event type:

```java
@Component
public class CustomerLifecycleHandlers {

    @EventListener
    public void afterCustomerSaved(AfterSaveEvent event) {
        if (event.getSource() instanceof Customer customer) {
            // Xử lý sau lưu
        }
    }

    @EventListener
    public void afterCustomerDeleted(AfterDeleteEvent event) {
        Object source = event.getSource();
        // Xử lý sau xóa theo payload mà event cung cấp
    }
}
```

Đoạn mã minh họa cách tổ chức handler khi phiên bản đang dùng cung cấp các event tương ứng. Hãy xác nhận package, tên class, generic type và nội dung `source` của event trước khi biên dịch. Nếu adapter không phát event xóa, handler tương ứng sẽ không được gọi.

Không nên gộp mọi event vào một phương thức lớn với nhiều nhánh `instanceof` nếu các hành vi có mục đích khác nhau. Các handler nhỏ giúp dễ kiểm thử và theo dõi.

## 7. Đảm bảo publisher được kết nối với ApplicationContext

Listener có thể được đăng ký đúng nhưng vẫn không nhận event nếu nơi phát sự kiện không sử dụng publisher của Spring. Với bean được Spring quản lý, `ApplicationEventPublisher` có thể được inject:

```java
@Component
public class CustomerEventPublisher {

    private final ApplicationEventPublisher publisher;

    public CustomerEventPublisher(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void publishCustomerSaved(Customer customer) {
        publisher.publishEvent(new CustomerSavedApplicationEvent(customer));
    }
}
```

Ví dụ trên dùng một custom application event do ứng dụng định nghĩa. Nó minh họa cơ chế publish event của Spring, không khẳng định Spring Data KeyValue tự phát `CustomerSavedApplicationEvent`.

Với event do Spring Data KeyValue phát, template/adapter phải được cấu hình để phát event vào application context theo API của phiên bản đang dùng. Khi sử dụng cấu hình Spring Boot hoặc bean template được tạo thủ công, hãy kiểm tra cách `ApplicationEventPublisher` được gắn vào template và adapter. Không chỉ dựa vào việc listener có `@Component` để kết luận event sẽ tự xuất hiện.

## 8. Phân biệt Spring Data event và custom application event

Hai loại event có mục tiêu khác nhau:

| Loại event | Ai phát | Ví dụ mục đích |
|---|---|---|
| Spring Data lifecycle event | Hạ tầng Spring Data/template/adapter khi thao tác lưu trữ đạt một mốc | Quan sát trước/sau lưu hoặc xóa |
| Custom application event | Mã ứng dụng chủ động phát qua `ApplicationEventPublisher` | Báo nghiệp vụ đã đăng ký khách hàng, duyệt đơn hoặc thay đổi cấu hình |

Không nên dùng lifecycle event của persistence để biểu diễn mọi sự kiện nghiệp vụ. Một thao tác `save` có thể chỉ là lưu bản nháp hoặc cập nhật kỹ thuật, không nhất thiết có nghĩa một nghiệp vụ đã hoàn tất.

Nếu cần thông báo “khách hàng đã được kích hoạt” hoặc “đơn hàng đã được duyệt”, service nghiệp vụ nên phát event có tên và payload thể hiện đúng sự kiện đó sau khi quy tắc nghiệp vụ hoàn tất.

## 9. Thứ tự xử lý và tính đồng bộ

Trong cấu hình Spring mặc định, event multicaster thường gọi listener đồng bộ trên thread phát event nếu không được cấu hình khác. Khi đó, thời gian listener có thể ảnh hưởng trực tiếp đến thời gian hoàn thành thao tác lưu.

Ví dụ, nếu `AfterSaveEvent` được phát trong luồng gọi repository, listener gửi email hoặc gọi HTTP chậm có thể làm request lưu entity chậm theo. Nếu listener ném exception, exception có thể truyền ngược về publisher tùy event multicaster và cách framework gọi listener.

Các nguyên tắc nên áp dụng:

1. Giữ listener đồng bộ ngắn và ít lỗi.
2. Không đặt validation nghiệp vụ quan trọng duy nhất trong listener sau lưu.
3. Không giả định thứ tự giữa nhiều listener nếu ứng dụng không cấu hình thứ tự rõ ràng.
4. Nếu dùng `@Order`, chỉ dùng khi có phụ thuộc thứ tự thực sự và đã kiểm thử.
5. Nếu xử lý bất đồng bộ, xác định cách truyền context, xử lý exception và retry.

Có thể đánh dấu phương thức `@EventListener` với `@Async` nếu ứng dụng đã bật async processing và cấu hình executor:

```java
@Async
@EventListener
public void onCustomerSaved(AfterSaveEvent event) {
    // Xử lý nền; không chặn thread phát event
}
```

`@Async` thay đổi thời điểm thực thi và cách exception được quan sát. Nó không bảo đảm event được lưu bền vững hoặc tự retry khi ứng dụng dừng đột ngột.

## 10. Listener không thay thế transaction hoặc outbox

Application event trong cùng tiến trình thường chỉ là cơ chế thông báo nội bộ. Nếu ứng dụng lưu dữ liệu vào Map adapter, dữ liệu và event đều phụ thuộc vòng đời tiến trình; chúng không tự được lưu bền vững.

Ngay cả khi backend có transaction, việc phát event trước/sau transaction cần được xem xét cẩn thận. Listener chạy trước commit có thể quan sát dữ liệu chưa được commit; listener chạy sau khi method repository trả về cũng không mặc nhiên đồng nghĩa transaction bên ngoài đã commit.

Với nghiệp vụ cần phát thông báo ra hệ thống khác một cách tin cậy, cân nhắc transaction-bound event hoặc transactional outbox khi backend hỗ trợ transaction và độ bền cần thiết. Với Map adapter trong bộ nhớ, không thể dựa vào nó để cung cấp bảo đảm outbox bền vững qua restart.

## 11. Kiểm thử ApplicationListener và @EventListener

Kiểm thử listener nên xác minh rằng event đúng loại được nhận và hành vi mong đợi được thực hiện. Có thể kiểm tra listener trực tiếp bằng cách tạo event phù hợp với API:

```java
@Test
void listenerHandlesCustomerSavedEvent() {
    CustomerSavedListener listener = new CustomerSavedListener();
    Customer customer = new Customer("cus-1001", "Lan", "ACTIVE");

    AfterSaveEvent event = createAfterSaveEventForTest(customer);

    listener.onApplicationEvent(event);

    // Assert hành vi quan sát được của listener
}
```

`createAfterSaveEventForTest` ở đây đại diện cho cách khởi tạo event theo constructor thật của phiên bản đang dùng; không nên đoán constructor vì payload có thể gồm entity, keyspace hoặc ID.

Với `@EventListener`, nên dùng Spring test context để xác nhận bean được phát hiện và phương thức được gọi:

```java
@SpringBootTest
class CustomerEventHandlerTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void publishesApplicationEvent() {
        publisher.publishEvent(new CustomerSavedApplicationEvent(
                new Customer("cus-1001", "Lan", "ACTIVE")
        ));

        // Assert listener xử lý custom event
    }
}
```

Với Spring Data lifecycle event, nên kiểm thử qua thao tác thật trên template/repository và adapter được cấu hình. Điều này xác nhận cả publisher wiring lẫn thời điểm event được phát. Có thể dùng spy hoặc một collector bean để quan sát event mà không phụ thuộc vào log.

Các tình huống cần kiểm tra:

- Listener bean được đăng ký trong application context.
- Đúng event được phát khi thực hiện thao tác tương ứng.
- Event chứa payload đúng theo API phiên bản đang dùng.
- Event không bị xử lý hai lần do đăng ký listener trùng.
- Exception trong listener có tác động đúng như thiết kế.
- Listener async được kiểm tra bằng cơ chế chờ phù hợp, không dùng sleep tùy tiện.

## 12. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Listener không được gọi | Bean không nằm trong component scan hoặc phương thức không được đăng ký | Kiểm tra application context và package scan |
| Listener được đăng ký nhưng không nhận event | Template/adapter không phát event hoặc publisher chưa được gắn | Kiểm tra cấu hình event publisher và thao tác thực tế |
| Sai kiểu event | Dùng event của module Spring Data khác | Đối chiếu package và API của Spring Data KeyValue đang dùng |
| Handler nhận event nhưng không lấy được entity như dự kiến | Payload/source của event khác giả định | Kiểm tra constructor, getter và nội dung event |
| Một hành vi chạy hai lần | Cùng logic được đăng ký bằng cả ApplicationListener và @EventListener | Loại bỏ đăng ký trùng hoặc phân chia rõ trách nhiệm |
| Request lưu dữ liệu bị chậm | Listener đồng bộ thực hiện công việc nặng | Rút ngắn handler hoặc chuyển xử lý nền |
| Exception listener làm thao tác gọi thất bại | Exception truyền ngược từ listener | Xác định chính sách exception và ranh giới transaction |
| Event bị mất khi restart | Dùng application event trong bộ nhớ như cơ chế message bền vững | Dùng broker/outbox phù hợp nếu cần bảo đảm bền vững |

## 13. Quy trình đăng ký listener

Khi tích hợp listener vào ứng dụng Spring Data KeyValue, thực hiện theo trình tự:

1. Xác định lifecycle event thực sự được phát bởi template/adapter của phiên bản đang dùng.
2. Chọn `ApplicationListener` cho listener dạng interface hoặc `@EventListener` cho handler dạng phương thức.
3. Đăng ký listener bean bằng component scan hoặc cấu hình bean tường minh.
4. Xác nhận `ApplicationEventPublisher` được nối với hạ tầng phát event.
5. Chỉ xử lý payload mà event thực sự cung cấp; kiểm tra entity, ID hoặc keyspace theo API.
6. Giữ handler ngắn; chọn async/executor nếu công việc có thể kéo dài.
7. Tách custom business event khỏi persistence lifecycle event.
8. Kiểm thử thao tác thật để xác nhận event được phát đúng một lần và đúng thời điểm.
9. Nếu cần thông báo bền vững giữa các hệ thống, chọn broker/outbox và backend có bảo đảm phù hợp.

`ApplicationListener` và `@EventListener` là hai cách đăng ký nhận event trong Spring. Chúng giúp ứng dụng phản ứng với các mốc vòng đời mà Spring Data KeyValue/adapter phát ra, đồng thời cho phép mã nghiệp vụ phát custom event riêng. Hãy xác minh event type và publisher của đúng phiên bản, giữ listener gọn và thiết kế riêng cơ chế transaction hoặc thông báo bền vững khi nghiệp vụ yêu cầu.
