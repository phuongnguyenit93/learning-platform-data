# Vị trí của KeyValue trong hệ sinh thái Spring Data

Spring Data là một tập hợp các module giúp ứng dụng Spring làm việc với nhiều loại kho dữ liệu bằng những cách tiếp cận phù hợp với từng mô hình lưu trữ. Spring Data KeyValue là module dành cho mô hình **khóa–giá trị**: một đối tượng được đặt trong một vùng khóa (*keyspace*) và được nhận diện bằng một khóa (*key* hoặc ID). Module này cung cấp hạ tầng mapping, template, repository và adapter để ứng dụng thao tác với dữ liệu theo mô hình đó.

Trong module `SPRING_DATA_KEY_VALUE`, ta học cách mô hình hóa entity, tổ chức keyspace, sử dụng `KeyValueTemplate` và repository, lưu dữ liệu bằng adapter Map, mở rộng adapter và quản lý vòng đời dữ liệu. Vì vậy, cần đặt KeyValue đúng vị trí trong hệ sinh thái Spring Data trước khi đi sâu vào từng API: đây là một lớp hạ tầng truy cập dữ liệu theo mô hình khóa–giá trị, không phải một máy chủ cơ sở dữ liệu độc lập.

## 1. Spring Data giải quyết bài toán gì?

Ứng dụng thường phải làm việc với nhiều loại hệ thống lưu trữ. Dữ liệu nghiệp vụ có thể nằm trong cơ sở dữ liệu quan hệ, tài liệu JSON, kho khóa–giá trị, cơ sở dữ liệu đồ thị hoặc dịch vụ tìm kiếm. Mỗi loại kho có cấu trúc và cách truy vấn riêng. Nếu mọi lớp nghiệp vụ đều gọi trực tiếp API của từng nhà cung cấp, mã ứng dụng sẽ phụ thuộc chặt vào công nghệ lưu trữ.

Spring Data đưa ra một mô hình lập trình nhất quán ở những phần có thể dùng chung, chẳng hạn abstraction repository, mapping đối tượng, chuyển đổi kiểu và tích hợp với Spring. Trên nền đó, từng module Spring Data bổ sung cách làm việc phù hợp với loại kho dữ liệu mà nó hỗ trợ.

Ví dụ:

- Spring Data JPA và Spring Data JDBC làm việc với dữ liệu quan hệ, nhưng có mô hình mapping và cách quản lý persistence khác nhau.
- Spring Data MongoDB làm việc với document và các cấu trúc truy vấn của MongoDB.
- Spring Data Redis cung cấp các API thao tác Redis, bao gồm template và repository cho đối tượng được ánh xạ vào cấu trúc Redis.
- Spring Data KeyValue cung cấp mô hình truy cập tổng quát cho dữ liệu được tổ chức theo keyspace và key.

Các module này cùng thuộc hệ sinh thái Spring Data, nhưng không có nghĩa mọi module đều dùng chung một mô hình lưu trữ hoặc có thể thay thế trực tiếp cho nhau. Khi chọn module, cần bắt đầu từ cách dữ liệu được tổ chức và những thao tác mà ứng dụng cần thực hiện.

## 2. KeyValue nằm ở đâu trong kiến trúc Spring Data?

Có thể hình dung các lớp chính như sau:

```mermaid
flowchart TB
    APP[Ứng dụng Spring Boot]
    REPO[Repository của ứng dụng]
    TEMPLATE[KeyValueOperations / KeyValueTemplate]
    MAPPING[Mapping context và chuyển đổi đối tượng]
    QUERY[QueryEngine]
    ADAPTER[KeyValueAdapter]
    MAP[MapKeyValueAdapter]
    STORE[Map trong bộ nhớ hoặc KeySpaceStore]
    CUSTOM[Adapter của kho lưu trữ khác]
    BACKEND[Kho dữ liệu cụ thể]

    APP --> REPO
    APP --> TEMPLATE
    REPO --> TEMPLATE
    TEMPLATE --> MAPPING
    TEMPLATE --> QUERY
    TEMPLATE --> ADAPTER
    ADAPTER --> MAP
    ADAPTER --> CUSTOM
    MAP --> STORE
    CUSTOM --> BACKEND
```

Mỗi lớp có một trách nhiệm riêng:

| Thành phần | Vai trò |
| --- | --- |
| Ứng dụng và domain object | Mô tả dữ liệu nghiệp vụ, ví dụ `Session`, `FeatureFlag` hoặc `ShoppingCart`. |
| Repository | Cung cấp giao diện hướng đối tượng cho các thao tác như lưu, tìm, liệt kê và xóa entity. |
| `KeyValueOperations` / `KeyValueTemplate` | API template để thực hiện thao tác khóa–giá trị trực tiếp. `KeyValueTemplate` triển khai `KeyValueOperations`. |
| Mapping context và converter | Xác định metadata của entity, ID, keyspace và cách chuyển đổi dữ liệu khi adapter cần biểu diễn riêng. |
| `QueryEngine` | Diễn giải và thực thi truy vấn theo khả năng mà adapter cung cấp. |
| `KeyValueAdapter` | Ranh giới giữa API KeyValue và cơ chế lưu trữ cụ thể. |
| Adapter và backend | Thực hiện đọc, ghi, xóa và các thao tác liên quan trên Map, Redis hoặc kho tùy biến. |

Repository giúp lớp nghiệp vụ ít phụ thuộc vào thao tác lưu trữ chi tiết. `KeyValueTemplate` phù hợp khi cần gọi các thao tác cụ thể hơn hoặc khi không muốn tạo repository cho mọi nhu cầu. Cả hai cùng dựa trên hạ tầng KeyValue và cuối cùng đi qua adapter.

Điểm quan trọng là `KeyValueAdapter` tạo ra ranh giới mở rộng. Phần phía trên làm việc với khái niệm keyspace, ID và entity; phần phía dưới quyết định dữ liệu thực sự được giữ ở đâu và được truy cập như thế nào. Khả năng truy vấn, hiệu năng, độ an toàn đồng thời và độ bền vẫn phụ thuộc vào adapter cùng backend.

## 3. Keyspace, key và value tạo thành mô hình dữ liệu

Trong mô hình KeyValue, dữ liệu thường được hiểu qua ba thành phần:

- **Keyspace** là vùng tên dùng để nhóm các entry cùng loại hoặc cùng mục đích. Có thể xem nó như một namespace hoặc một vùng chứa logic.
- **Key** là định danh duy nhất của một entry trong keyspace. Trong Spring Data, thuộc tính ID của entity thường đóng vai trò này.
- **Value** là dữ liệu được lưu dưới key đó. Với repository, value thường là một domain object.

Ví dụ, ứng dụng quản lý phiên đăng nhập có thể tổ chức dữ liệu như sau:

| Keyspace | Key | Value |
| --- | --- | --- |
| `sessions` | `session-42` | `{ userId: "user-7", expiresAt: "2026-11-28T22:00:00Z" }` |
| `sessions` | `session-43` | `{ userId: "user-9", expiresAt: "2026-11-28T23:00:00Z" }` |
| `feature-flags` | `checkout-v2` | `{ enabled: true }` |

`session-42` chỉ cần duy nhất trong keyspace `sessions`; cùng chuỗi đó có thể xuất hiện ở một keyspace khác mà không xung đột. Keyspace phân tách không gian định danh, còn key xác định một entry cụ thể.

Spring Data KeyValue hỗ trợ khai báo keyspace cho entity bằng `@KeySpace`. ID có thể được đánh dấu bằng annotation `@Id` của Spring Data Commons:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    // Constructor, getter và setter được lược bỏ.
}
```

Trong ví dụ, `@KeySpace("sessions")` gắn entity `Session` với keyspace `sessions`; `id` xác định từng phiên. Annotation keyspace có thể nhận giá trị tĩnh hoặc value expression khi cần xác định vùng lưu trữ theo ngữ cảnh. Nếu không khai báo tường minh, cơ chế phân giải keyspace của mapping context sẽ quyết định tên dựa trên metadata của kiểu entity.

Mô hình này phù hợp với thao tác tra cứu theo khóa. Nó không tự cung cấp quan hệ khóa ngoại, join hay ràng buộc toàn vẹn như mô hình quan hệ. Nếu nghiệp vụ cần các khả năng đó, cần cân nhắc module Spring Data phù hợp với loại kho dữ liệu.

## 4. Repository và Template là hai cách truy cập cùng hạ tầng

Repository biểu diễn thao tác dữ liệu qua một interface. Với Map repositories, Spring Data KeyValue có thể tạo implementation từ interface repository và hỗ trợ truy vấn dẫn xuất từ tên phương thức:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {

    List<Session> findByUserId(String userId);
}
```

Kích hoạt Map repositories trong cấu hình Spring:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

Đặt cấu hình và repository trong package được quét. Khi ứng dụng khởi động, Spring Data đăng ký repository và kết nối nó với `KeyValueTemplate` cùng Map adapter mặc định. Ví dụ này minh họa cách repository che giấu phần thao tác Map khỏi service:

```java
@Service
public class SessionService {

    private final SessionRepository sessions;

    public SessionService(SessionRepository sessions) {
        this.sessions = sessions;
    }

    public Session findRequired(String id) {
        return sessions.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Session not found: " + id));
    }
}
```

Khi cần gọi API template trực tiếp, có thể khai báo `KeyValueOperations` với `KeyValueTemplate` và một adapter:

```java
@Bean
KeyValueOperations keyValueOperations() {
    KeyValueAdapter adapter = new MapKeyValueAdapter();
    return new KeyValueTemplate(adapter);
}
```

`KeyValueTemplate` là lớp điều phối thao tác; adapter đảm nhận phần lưu trữ. Ví dụ trên dùng `MapKeyValueAdapter`, adapter mặc định dựa trên `ConcurrentHashMap`. Trong ứng dụng thực tế, hãy dùng cấu hình repository hoặc bean template theo đúng cách tích hợp mà ứng dụng chọn, tránh đăng ký hai cấu hình cùng tạo bean cho một vai trò.

Repository phù hợp khi muốn service phụ thuộc vào một hợp đồng nghiệp vụ ổn định, dễ thay thế và dễ kiểm thử. Template phù hợp khi cần điều khiển thao tác chi tiết, chạy truy vấn động hoặc tích hợp một quy trình lưu trữ đặc thù. Việc chọn repository hay template không làm thay đổi mô hình keyspace–key ở phía dưới.

## 5. Quan hệ giữa Spring Data KeyValue và các module lưu trữ khác

Spring Data KeyValue là một module riêng trong hệ sinh thái Spring Data. Nó không phải tên gọi chung cho mọi cơ sở dữ liệu NoSQL, cũng không có nghĩa tất cả module NoSQL đều được triển khai trên KeyValue.

| Module hoặc thành phần | Mô hình chính | Vị trí so với KeyValue |
| --- | --- | --- |
| Spring Data Commons | Abstraction và hạ tầng dùng chung như repository, metadata và conversion | Cung cấp nền tảng chung mà các module Spring Data sử dụng. |
| Spring Data KeyValue | Entity được tổ chức theo keyspace và key | Cung cấp template, repository infrastructure và adapter cho mô hình khóa–giá trị. |
| Spring Data Redis | Cấu trúc dữ liệu và lệnh của Redis | Có tích hợp KeyValue cho entity repository thông qua `RedisKeyValueAdapter` và `RedisKeyValueTemplate`; đồng thời cung cấp API Redis chuyên biệt như `RedisTemplate`. |
| Spring Data JPA / JDBC | Bảng, hàng, cột và quan hệ trong cơ sở dữ liệu quan hệ | Có mapping và cơ chế truy vấn riêng, không phải adapter KeyValue. |
| Spring Data MongoDB | Document và collection | Có mapping, repository và query API riêng cho MongoDB. |

Spring Data Redis là ví dụ hữu ích để thấy vai trò của adapter. `RedisKeyValueAdapter` triển khai `KeyValueAdapter` và ánh xạ entity vào Redis Hash; keyspace cùng ID được dùng để tạo định danh Redis. `RedisKeyValueTemplate` là biến thể Redis-specific kế thừa `KeyValueTemplate`. Tuy nhiên, thao tác Redis trực tiếp hoặc lưu các giá trị đơn giản có thể phù hợp hơn với `RedisTemplate`; không nên xem repository KeyValue là API bao trùm mọi khả năng của Redis.

Do đó, khi ứng dụng cần một kho key-value bên ngoài, cần chọn module tích hợp với kho đó và kiểm tra adapter có thực sự hỗ trợ mô hình cũng như các thao tác cần thiết hay không. Không thể chỉ thay `MapKeyValueAdapter` bằng một class adapter bất kỳ rồi mặc định nhận được đầy đủ tính năng, hiệu năng hoặc semantics giống nhau.

## 6. Map adapter dùng để làm gì và giới hạn ở đâu?

Map adapter giúp thực hành mô hình KeyValue mà không cần khởi chạy một máy chủ cơ sở dữ liệu. `MapKeyValueAdapter` cung cấp một implementation của `KeyValueAdapter`; mặc định nó dùng `ConcurrentHashMap` làm cấu trúc lưu trữ. Mỗi keyspace được biểu diễn bằng một vùng Map, nơi key ánh xạ tới value.

Map adapter hữu ích trong các trường hợp:

- Học cách entity, keyspace và ID được ánh xạ vào mô hình khóa–giá trị.
- Tạo ví dụ nhỏ hoặc prototype không cần cài đặt dịch vụ lưu trữ bên ngoài.
- Kiểm thử repository và service khi dữ liệu có thể sống trong bộ nhớ của tiến trình kiểm thử.
- Thử nghiệm query engine hoặc cấu trúc `KeySpaceStore` trước khi kết nối backend khác.

Giới hạn lớn nhất là độ bền dữ liệu. Map mặc định nằm trong bộ nhớ của tiến trình Java. Khi ứng dụng dừng hoặc khởi động lại, dữ liệu trong Map không được khôi phục từ đĩa. Mỗi instance ứng dụng có vùng nhớ riêng, vì vậy nhiều instance không tự chia sẻ cùng một tập dữ liệu. `ConcurrentHashMap` hỗ trợ truy cập đồng thời ở cấp cấu trúc Map, nhưng điều đó không tạo ra transaction phân tán, bản sao dữ liệu, backup hay khả năng phục hồi sau sự cố.

Spring Data KeyValue tách abstraction khỏi backend nên có thể mở rộng phần lưu trữ. Chẳng hạn, `KeySpaceStore` cho phép cung cấp cấu trúc Map theo từng keyspace; tài liệu Map repositories minh họa việc nối một `KeySpaceStore` với một backend như MapDB. Một adapter khác có thể triển khai `KeyValueAdapter` để làm việc trực tiếp với một kho dữ liệu khác. Dù chọn cách nào, độ bền thực tế đến từ backend và cách cấu hình nó, không đến từ tên gọi KeyValue.

Khi cần dữ liệu dùng chung giữa nhiều instance, lưu qua lần khởi động lại, TTL, replication hoặc cơ chế phục hồi, hãy chọn backend có hỗ trợ các yêu cầu đó và cấu hình chúng rõ ràng. Ví dụ, Redis có các tùy chọn persistence và replication riêng; việc dùng Redis không tự động đảm bảo dữ liệu luôn được ghi bền vững. Cần đánh giá cấu hình Redis, chính sách hết hạn, eviction và yêu cầu phục hồi của ứng dụng.

## 7. Chọn KeyValue hay một module Spring Data khác?

Hãy bắt đầu từ cách ứng dụng đọc và ghi dữ liệu:

| Nhu cầu | Hướng lựa chọn |
| --- | --- |
| Tra cứu entity chủ yếu bằng ID trong một keyspace, cần abstraction repository/template tổng quát | Spring Data KeyValue với adapter phù hợp. |
| Dữ liệu tạm thời, chỉ cần tồn tại trong vòng đời một tiến trình hoặc bài thực hành | Map adapter. |
| Cần kho key-value dùng chung qua mạng, có TTL hoặc cấu trúc dữ liệu Redis | Spring Data Redis; chọn repository, `RedisTemplate` hoặc API phù hợp với thao tác. |
| Cần join, ràng buộc quan hệ và truy vấn SQL | Spring Data JPA hoặc Spring Data JDBC tùy mô hình persistence. |
| Dữ liệu có cấu trúc document và truy vấn theo document | Spring Data MongoDB. |

Trước khi quyết định, hãy trả lời các câu hỏi sau:

1. Dữ liệu được truy cập chủ yếu bằng key hay cần truy vấn theo nhiều quan hệ và điều kiện phức tạp?
2. Dữ liệu có cần tồn tại sau khi tiến trình khởi động lại không?
3. Nhiều instance có cần nhìn thấy cùng một dữ liệu không?
4. Backend có hỗ trợ query, sort, TTL, atomic operation và transaction theo yêu cầu nghiệp vụ không?
5. Ứng dụng cần API repository tổng quát hay cần API chuyên biệt của nhà cung cấp?

Nếu câu trả lời cho thấy dữ liệu chủ yếu là các entry độc lập được định danh bằng key, mô hình KeyValue là lựa chọn đáng cân nhắc. Nếu hệ thống cần truy vấn quan hệ hoặc semantics chuyên sâu của một database, hãy ưu tiên module được thiết kế cho database đó.

## 8. Những điều cần ghi nhớ

- Spring Data KeyValue cung cấp hạ tầng truy cập dữ liệu theo mô hình keyspace–key–value.
- Spring Data Commons cung cấp nhiều abstraction nền tảng; KeyValue bổ sung mô hình lưu trữ và adapter dành cho khóa–giá trị.
- Repository và `KeyValueTemplate` là hai cách truy cập cùng hạ tầng; adapter quyết định cách dữ liệu được lưu và truy vấn.
- `MapKeyValueAdapter` là lựa chọn thuận tiện cho học tập và kiểm thử, nhưng dữ liệu mặc định chỉ nằm trong bộ nhớ của tiến trình.
- Spring Data Redis có adapter KeyValue riêng, song vẫn cung cấp các API Redis chuyên biệt. Khả năng và độ bền phụ thuộc backend cùng cấu hình.
- Việc chọn KeyValue cần dựa trên mô hình truy cập, yêu cầu truy vấn, chia sẻ dữ liệu và vòng đời dữ liệu của ứng dụng.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue — `EnableMapRepositories`](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Redis — `RedisKeyValueAdapter`](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/core/RedisKeyValueAdapter.html)
