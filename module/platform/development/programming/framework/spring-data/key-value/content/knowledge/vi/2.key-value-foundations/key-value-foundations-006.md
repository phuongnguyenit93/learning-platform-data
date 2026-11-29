# Đặc điểm lưu trữ trong tiến trình và mất dữ liệu khi khởi động lại

Spring Data KeyValue cung cấp abstraction để làm việc với entity theo mô hình keyspace–key–value. Khi dùng `MapKeyValueAdapter` mặc định, dữ liệu được giữ trong cấu trúc Map ở bộ nhớ của tiến trình Java. Cách lưu trữ này rất thuận tiện cho học tập, prototype và kiểm thử, nhưng có một hệ quả cần hiểu rõ: **dữ liệu chỉ tồn tại cùng vòng đời của vùng Map đang giữ nó**. Khi ứng dụng khởi động lại và tạo một adapter/store mới, các entry cũ không tự xuất hiện trở lại.

Điều này ảnh hưởng trực tiếp đến cách thiết kế ứng dụng. Một lệnh `save()` thành công với Map adapter cho biết đối tượng đã được ghi vào cấu trúc trong bộ nhớ hiện tại. Nó không có nghĩa dữ liệu đã được ghi xuống đĩa, sao lưu hoặc có thể phục hồi sau khi tiến trình kết thúc.

## 1. Lưu trữ trong tiến trình nghĩa là gì?

Một tiến trình Java có không gian bộ nhớ riêng. Các object mà ứng dụng tạo ra và còn được tham chiếu sẽ nằm trong heap của JVM. Map adapter giữ các entry trong những cấu trúc Map thuộc tiến trình đó, vì vậy ứng dụng có thể đọc lại dữ liệu mà không cần gửi yêu cầu tới một máy chủ lưu trữ bên ngoài.

Với mô hình KeyValue, có thể hình dung dữ liệu theo cấu trúc sau:

```text
Tiến trình Java
└── Spring ApplicationContext
    └── KeyValueTemplate / Repository
        └── MapKeyValueAdapter
            └── Store trong bộ nhớ
                ├── keyspace "sessions"
                │   ├── "session-42" -> Session(...)
                │   └── "session-43" -> Session(...)
                └── keyspace "feature-flags"
                    └── "checkout-v2" -> FeatureFlag(...)
```

Đây là sơ đồ khái niệm: mỗi keyspace nhóm các entry, mỗi key nhận diện một value trong vùng đó. `MapKeyValueAdapter` là lớp nối hạ tầng KeyValue với cấu trúc Map. Trong cấu hình Map thông thường, dữ liệu được giữ trong bộ nhớ và không có bước ghi bền vững xuống đĩa.

Ba khái niệm cần phân biệt:

- **Trong tiến trình (in-process):** dữ liệu được giữ bởi object đang tồn tại trong tiến trình JVM.
- **Trong bộ nhớ (in-memory):** dữ liệu được lưu trong RAM thay vì được ghi thành bản lưu bền vững trên thiết bị lưu trữ.
- **Bền vững (durable):** dữ liệu có thể được phục hồi sau khi tiến trình hoặc máy chủ dừng, nhờ một cơ chế lưu trữ và phục hồi phù hợp.

Một hệ thống có thể lưu dữ liệu trong RAM nhưng vẫn bền vững nếu có cơ chế ghi log, snapshot hoặc persistence riêng. Map adapter mặc định không tự cung cấp các cơ chế đó. Vì vậy, không nên đồng nhất hai khái niệm “đang ở RAM” và “chắc chắn mất khi tắt máy” trong mọi hệ thống; kết luận mất dữ liệu ở đây áp dụng cho Map store không có persistence bổ sung.

## 2. Dữ liệu đi qua các lớp nào?

Trong ứng dụng Spring, service thường gọi repository hoặc template. Các lớp này chuyển thao tác tới adapter, rồi adapter đọc hoặc ghi vào store:

```mermaid
flowchart LR
    SERVICE[Service] --> REPO[Repository]
    SERVICE --> TEMPLATE[KeyValueTemplate]
    REPO --> TEMPLATE
    TEMPLATE --> ADAPTER[MapKeyValueAdapter]
    ADAPTER --> STORE[Map store trong JVM]
    STORE --> ENTRY[Keyspace / Key / Value]
```

Ví dụ entity có thể khai báo keyspace và ID như sau:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;

    protected Session() {
    }

    public Session(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }

    public String getId() {
        return id;
    }

    public String getUserId() {
        return userId;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }
}
```

Repository có thể sử dụng các thao tác CRUD cơ bản:

```java
import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {
}
```

Với Map repositories, ứng dụng bật cấu hình tương ứng:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

Khi repository gọi `save()`, thao tác được chuyển tới hạ tầng KeyValue và adapter ghi entry vào store đang được sử dụng. Lệnh `findById()` sau đó đọc từ cùng store đó. Trong phạm vi một tiến trình và cùng một cấu hình store, thao tác đọc có thể nhìn thấy dữ liệu vừa ghi.

`@KeySpace("sessions")` xác định vùng logic cho entity; `@Id` xác định key của từng entity. Hai annotation này mô tả cách ánh xạ dữ liệu. Chúng không yêu cầu Spring tạo file, không bật ghi đĩa và cũng không tạo bản sao dữ liệu. Repository là abstraction truy cập; độ bền vẫn do adapter và backend quyết định.

## 3. Vì sao khởi động lại làm dữ liệu biến mất?

Vòng đời thông thường của ứng dụng dùng Map adapter có thể chia thành các bước:

1. JVM khởi chạy và Spring tạo `ApplicationContext`.
2. Cấu hình KeyValue tạo adapter cùng store Map trong bộ nhớ.
3. Ứng dụng ghi các entry vào Map thông qua repository hoặc template.
4. Các lần đọc tiếp theo trong cùng store tìm thấy những entry vừa ghi.
5. Khi tiến trình kết thúc, vùng nhớ của tiến trình được hệ điều hành thu hồi. Store trong bộ nhớ không được lưu thành bản phục hồi.
6. Khi ứng dụng khởi chạy lại, JVM và cấu hình tạo store mới. Store mới bắt đầu rỗng cho tới khi ứng dụng ghi dữ liệu vào.

Có thể mô tả kết quả bằng ví dụ:

```java
// Trong lần chạy thứ nhất:
repository.save(new Session("session-42", "user-7"));

boolean existsBeforeRestart = repository.findById("session-42").isPresent();
// true: entry đang có trong Map của tiến trình hiện tại.
```

Sau khi dừng rồi khởi động lại ứng dụng, nếu không có bước nạp lại dữ liệu từ một nguồn khác:

```java
// Trong lần chạy mới, với Map store mới:
boolean existsAfterRestart = repository.findById("session-42").isPresent();
// false: entry cũ không được phục hồi từ lần chạy trước.
```

Kết quả này là hành vi dự kiến của Map store trong bộ nhớ, không phải lỗi của `CrudRepository` hay dấu hiệu `save()` đã thất bại. Một lần `save()` thành công chỉ xác nhận thao tác trên store hiện tại đã hoàn tất.

### Khởi động lại ApplicationContext và khởi động lại JVM

Hai sự kiện này có phạm vi khác nhau:

| Sự kiện | Điều xảy ra với Map store mặc định |
| --- | --- |
| Tạo một repository mới nhưng vẫn dùng cùng adapter/store | Dữ liệu vẫn ở đó vì store chưa thay đổi. |
| Tạo lại `ApplicationContext` và tạo adapter/store mới trong cùng JVM | Store mới thường rỗng. Nếu ứng dụng chủ động tái sử dụng cùng object Map thì dữ liệu có thể còn trong thời gian JVM tiếp tục chạy. |
| Khởi động lại tiến trình JVM | Bộ nhớ của tiến trình cũ không còn; Map store cũ mất cùng tiến trình. |
| Khởi động container hoặc máy mới | Nếu chỉ dùng Map trong container/tiến trình, store mới không có dữ liệu của tiến trình trước. |

Điểm quyết định là vòng đời của object store và tiến trình sở hữu nó. Với cấu hình mặc định, không nên dựa vào việc giữ một object Map qua lần khởi động lại. Việc tạo một adapter mới thường cũng đồng nghĩa tạo một store mới, trừ khi ứng dụng chủ động cấp cho adapter một store dùng chung còn tồn tại trong cùng JVM.

## 4. Những tình huống có thể làm mất dữ liệu

Khởi động lại có chủ đích chỉ là một trường hợp. Bất kỳ sự kiện nào kết thúc hoặc thay thế tiến trình cũng có thể làm mất dữ liệu Map:

- Triển khai phiên bản mới và khởi động lại ứng dụng.
- Container bị dừng, thay thế hoặc được lập lịch chạy trên node khác.
- Tiến trình bị crash do lỗi nghiêm trọng hoặc bị hệ điều hành kết thúc.
- JVM dừng vì hết bộ nhớ (OutOfMemoryError) hoặc do thao tác vận hành.
- Máy chủ khởi động lại, mất điện hoặc node bị thu hồi.
- Hệ thống tăng hoặc giảm số instance và request được chuyển sang một tiến trình khác.

Trong các trường hợp này, dữ liệu chưa được ghi sang một backend bền vững sẽ không có nguồn để phục hồi. Cơ chế graceful shutdown có thể giúp đóng tài nguyên theo đúng thứ tự, nhưng bản thân việc shutdown sạch không tự động ghi Map xuống đĩa.

## 5. Phạm vi dữ liệu khi chạy nhiều instance

Mỗi tiến trình JVM có vùng nhớ riêng. Nếu triển khai hai instance của cùng một ứng dụng, mỗi instance tạo Map store riêng:

```mermaid
flowchart TB
    CLIENT[Client / Load Balancer]
    CLIENT --> APP1[Instance A]
    CLIENT --> APP2[Instance B]
    APP1 --> MAP1[Map store A]
    APP2 --> MAP2[Map store B]
    MAP1 -. dữ liệu độc lập .- MAP2
```

Giả sử request đầu tiên được chuyển tới instance A và lưu `session-42`. Request kế tiếp có thể được chuyển tới instance B. Instance B tìm trong Map riêng nên không thấy entry mà A vừa lưu. Kết quả có thể thay đổi theo instance xử lý request, gây ra lỗi khó tái hiện nếu ứng dụng giả định mọi instance chia sẻ cùng một kho dữ liệu.

Sticky session ở load balancer có thể làm cho một client thường xuyên quay lại cùng instance, nhưng không biến Map thành kho dùng chung và cũng không bảo vệ dữ liệu khi instance đó bị thay thế. Sticky session chỉ là cách điều phối request; nó không tạo persistence hoặc replication.

Nếu dữ liệu cần được chia sẻ giữa nhiều instance, hãy dùng backend mà các instance cùng truy cập, chẳng hạn Redis hoặc một database phù hợp. Khi đó, mỗi instance sử dụng adapter/kết nối tới cùng backend theo cấu hình. Cần đánh giá thêm tính sẵn sàng, consistency, khả năng phục hồi và cấu hình persistence của backend đó.

## 6. An toàn đồng thời không đồng nghĩa với độ bền

Map adapter mặc định sử dụng cấu trúc Map hỗ trợ truy cập đồng thời, thường là `ConcurrentHashMap`. Điều này giúp các thao tác trên cấu trúc Map an toàn hơn khi nhiều thread cùng truy cập. Tuy nhiên, có ba khái niệm khác nhau:

| Khả năng | Ý nghĩa | Map trong bộ nhớ có tự cung cấp không? |
| --- | --- | --- |
| Thread safety | Nhiều thread có thể truy cập cấu trúc dữ liệu theo các bảo đảm đồng thời của Map. | Có ở mức cấu trúc Map được dùng. |
| Transaction | Một nhóm thao tác được thực hiện với bảo đảm nguyên tử và rollback theo yêu cầu. | Không thể suy ra chỉ từ việc dùng `ConcurrentHashMap`. |
| Durability | Dữ liệu vẫn có thể phục hồi sau khi tiến trình hoặc máy dừng. | Không, với Map store mặc định. |

Ví dụ, một thao tác đọc rồi cập nhật rồi ghi lại có thể gồm nhiều bước. Việc từng lời gọi Map an toàn đồng thời không tự động biến cả chuỗi thao tác thành một transaction. Tương tự, việc nhiều thread nhìn thấy một entry vừa ghi không có nghĩa entry đó đã được lưu trên đĩa.

## 7. Giới hạn bộ nhớ và vòng đời entry

Map store chiếm RAM của tiến trình. Khi số lượng entry hoặc kích thước value tăng, mức tiêu thụ heap cũng tăng. Nếu ứng dụng không xóa những entry hết giá trị sử dụng, Map có thể tiếp tục giữ tham chiếu tới chúng và làm bộ nhớ không được thu hồi như mong muốn.

Một số điểm cần tính đến:

- **Dung lượng:** ước lượng số entry, kích thước trung bình của value và phần overhead của object/Map.
- **Vòng đời:** xác định lúc nào entry cần được cập nhật hoặc xóa. Không giả định Map tự hết hạn entry theo TTL nếu chưa có cơ chế triển khai cụ thể.
- **Giới hạn tiến trình:** bộ nhớ Map dùng chung heap với phần còn lại của ứng dụng; dữ liệu tăng có thể làm tăng áp lực GC hoặc dẫn tới hết heap.
- **Khả năng quan sát:** theo dõi số entry, dung lượng heap, tốc độ tăng dữ liệu và tỷ lệ thao tác đọc/ghi.
- **Dọn dẹp:** xóa entry khi không còn cần thiết và kiểm thử các đường đi tạo, cập nhật, hết hạn và xóa dữ liệu.

Map adapter là lựa chọn hợp lý cho dữ liệu nhỏ, ngắn hạn và có thể tái tạo. Nó không phù hợp làm nguồn dữ liệu chính cho giỏ hàng, đơn hàng, phiên làm việc hoặc trạng thái nghiệp vụ cần sống qua lần triển khai, trừ khi ứng dụng chấp nhận rõ ràng việc mất dữ liệu và có cơ chế tái tạo tương ứng.

## 8. Khi nào Map adapter là lựa chọn phù hợp?

Map adapter có giá trị trong những tình huống mà tính đơn giản và tốc độ phát triển quan trọng hơn độ bền:

- Bài thực hành để hiểu entity, keyspace, ID, repository và `KeyValueTemplate`.
- Prototype hoặc demo có dữ liệu mẫu được tạo lại mỗi lần khởi động.
- Cache tạm trong một tiến trình, khi ứng dụng có thể lấy lại dữ liệu từ nguồn chính.
- Kiểm thử service hoặc repository mà không cần cài đặt database ngoài.
- Công cụ nội bộ có dữ liệu chỉ cần tồn tại trong một phiên chạy.

Ngay cả với cache, cần xác định rõ cache miss sẽ được xử lý như thế nào. Ứng dụng phải có nguồn dữ liệu gốc hoặc quy trình tái tạo giá trị; Map không nên trở thành nơi duy nhất giữ dữ liệu quan trọng nếu dữ liệu đó cần tồn tại lâu hơn tiến trình.

## 9. Khi cần giữ dữ liệu qua lần khởi động lại

Nếu dữ liệu phải sống qua deploy, crash hoặc thay đổi instance, hãy chọn backend có khả năng lưu trữ bền vững. Spring Data KeyValue cung cấp abstraction và điểm mở rộng; bản thân module không biến một Map trong RAM thành kho bền vững.

Một số hướng thiết kế:

| Nhu cầu | Hướng xử lý |
| --- | --- |
| Dữ liệu nghiệp vụ cần lưu lâu dài, truy vấn và ràng buộc quan hệ | Dùng database quan hệ với Spring Data JPA hoặc JDBC. |
| Dữ liệu document cần truy vấn theo cấu trúc document | Dùng MongoDB với Spring Data MongoDB. |
| Dữ liệu key-value dùng chung qua mạng, cần TTL hoặc cấu trúc Redis | Dùng Spring Data Redis và cấu hình Redis theo yêu cầu persistence, replication và phục hồi. |
| Muốn tiếp tục mô hình KeyValue với một backend khác | Cung cấp adapter/store phù hợp với backend và xác minh semantics của đọc, ghi, xóa, query và độ bền. |
| Dữ liệu tạm, có thể tạo lại và chỉ cần trong một tiến trình | Tiếp tục dùng Map adapter. |

Một backend có hỗ trợ persistence cũng cần được cấu hình đúng. Ví dụ, Redis có các cơ chế persistence và replication có chính sách cùng giới hạn riêng. Chỉ chuyển sang Redis chưa đủ để kết luận mọi lần ghi đều được bảo vệ trước mọi sự cố. Hãy xác định mức mất dữ liệu tối đa chấp nhận được, chính sách snapshot/AOF, backup, replication và quy trình khôi phục.

Nếu tự triển khai adapter, cần xác minh tối thiểu các hành vi sau:

1. Entry được ghi ở đâu và dữ liệu có tồn tại qua lần khởi động lại không?
2. Nhiều instance có truy cập cùng một dữ liệu không?
3. Thao tác ghi thành công được xác nhận ở thời điểm nào: trong bộ nhớ, sau khi ghi log hay sau khi backend xác nhận bền vững?
4. Điều gì xảy ra khi backend mất kết nối giữa chừng hoặc tiến trình dừng trong lúc ghi?
5. Có cơ chế backup, restore, migration và quan sát lỗi hay không?

## 10. Kiểm chứng hành vi mất dữ liệu bằng một thử nghiệm nhỏ

Có thể xác minh giới hạn của Map adapter bằng một thử nghiệm thủ công:

1. Khởi chạy ứng dụng với Map repositories và một `SessionRepository`.
2. Lưu entity có ID cố định, ví dụ `session-42`.
3. Đọc lại entity trong cùng lần chạy và xác nhận repository tìm thấy dữ liệu.
4. Dừng hoàn toàn tiến trình ứng dụng.
5. Khởi chạy lại ứng dụng, không chạy seed dữ liệu và không kết nối backend ngoài.
6. Tìm `session-42` một lần nữa; repository sẽ không tìm thấy entry từ tiến trình cũ.

Đoạn mã minh họa hai phép kiểm tra trong từng lần chạy:

```java
// Sau khi lưu trong lần chạy đầu tiên:
repository.save(new Session("session-42", "user-7"));
boolean foundInFirstRun = repository.findById("session-42").isPresent();
// true

// Trong lần chạy tiếp theo, không thực hiện save/seed trước phép kiểm tra:
boolean foundInSecondRun = repository.findById("session-42").isPresent();
// false
```

Hai phép kiểm tra thuộc hai lần chạy riêng biệt. Nếu đặt chúng liên tiếp trong cùng một tiến trình và cùng store thì giá trị thứ hai vẫn là `true`, vì entry còn trong Map. Khi thử nghiệm, hãy chắc chắn tiến trình cũ đã dừng và lần chạy mới không nạp lại dữ liệu từ fixture, file hoặc backend khác.

Một lỗi thường gặp trong demo là ứng dụng tự tạo dữ liệu mẫu mỗi khi khởi động. Sau restart, dữ liệu xuất hiện trở lại khiến người học tưởng Map đã giữ dữ liệu. Thực tế, ứng dụng đã tạo một entry mới có cùng ID. Để phân biệt, hãy kiểm tra log seed, thời điểm tạo entity hoặc tắt bước khởi tạo dữ liệu mẫu trong lần chạy thứ hai.

## 11. Những nguyên tắc thiết kế cần nhớ

- Xem Map store là dữ liệu tạm gắn với vòng đời của object store và tiến trình sở hữu nó.
- Không diễn giải kết quả `save()` thành cam kết ghi bền vững.
- Không dùng Map mặc định làm nguồn dữ liệu duy nhất cho dữ liệu nghiệp vụ cần phục hồi sau restart.
- Không giả định các instance ứng dụng chia sẻ cùng Map hoặc tự đồng bộ dữ liệu.
- Phân biệt thread safety, transaction và durability; một thuộc tính không tự mang lại hai thuộc tính còn lại.
- Xác định giới hạn dung lượng, chính sách xóa và cách tái tạo dữ liệu.
- Khi cần persistence, chọn backend và cấu hình cơ chế phục hồi dựa trên mức mất dữ liệu mà nghiệp vụ chấp nhận.

Hiểu đúng vòng đời của dữ liệu trong tiến trình giúp chọn Map adapter đúng mục đích. Nó là công cụ tốt để học và thử nghiệm abstraction KeyValue, trong khi các yêu cầu về lưu trữ lâu dài, chia sẻ nhiều instance và khôi phục sự cố cần được giải quyết ở backend có độ bền phù hợp.
