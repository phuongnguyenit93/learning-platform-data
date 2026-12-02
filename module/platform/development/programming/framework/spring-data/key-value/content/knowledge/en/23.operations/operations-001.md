# Đánh giá nguy cơ mất dữ liệu khi dừng, lỗi hoặc khởi động lại JVM

Với Spring Data KeyValue dùng Map adapter, dữ liệu được giữ trong bộ nhớ của tiến trình JVM. Một lần gọi `save()` hoặc `insert()` thành công thường chỉ xác nhận object đã được đưa vào Map đang chạy; nó không có nghĩa dữ liệu đã được ghi xuống đĩa. Khi JVM kết thúc và Map bị giải phóng, dữ liệu đó mất nếu ứng dụng không có một cơ chế lưu trữ hoặc khôi phục riêng.

Vì vậy, trước khi dùng Map-backed repository cho một chức năng, cần xác định dữ liệu có thể tái tạo hay không, mất bao nhiêu dữ liệu là chấp nhận được và hệ thống sẽ làm gì sau restart. Map phù hợp với cache, dữ liệu tạm, demo và bài thực hành trong một tiến trình. Với dữ liệu nghiệp vụ cần tồn tại qua sự cố, phải có nguồn lưu trữ bền vững hoặc một chiến lược persistence được thiết kế và kiểm thử rõ ràng.

## 1. Map-backed store tồn tại trong vòng đời của JVM

Map adapter giữ các entry trong object graph của ứng dụng. Có thể hình dung:

~~~text
JVM process
  |
  +-- Spring ApplicationContext
        |
        +-- MapKeyValueAdapter
              |
              +-- keyspace "orders"
              |     +-- order-101 -> Order
              |     +-- order-102 -> Order
              |
              +-- keyspace "sessions"
                    +-- session-01 -> Session
~~~

Khi tiến trình còn sống và adapter còn được giữ tham chiếu, các entry vẫn có thể được đọc. Khi tiến trình kết thúc, toàn bộ heap của tiến trình không còn là nơi lưu dữ liệu để lần chạy tiếp theo sử dụng.

Các đặc điểm cần nhớ:

- Map store không tự serialize entity thành file.
- Repository API không tự tạo backup hoặc write-ahead log.
- `save()` thành công không phải xác nhận durability trên đĩa.
- Tạo JVM mới đồng nghĩa với một Map store mới, trừ khi ứng dụng chủ động nạp dữ liệu từ nguồn khác.
- GC không phải cơ chế persistence; GC chỉ thu hồi object không còn reachable trong JVM hiện tại.

## 2. Những tình huống có thể làm mất dữ liệu

| Tình huống | Điều gì xảy ra với Map trong heap? | Kết quả khi chạy lại |
|---|---|---|
| Đóng ApplicationContext và kết thúc JVM bình thường | Object store được giải phóng cùng tiến trình | Map mới rỗng nếu không có bước restore |
| Restart ứng dụng sau deploy | Tiến trình cũ dừng, tiến trình mới khởi tạo store mới | Entry cũ không tự xuất hiện |
| JVM crash hoặc process bị kill cưỡng bức | Shutdown callback có thể không chạy | Dữ liệu trong heap mất |
| Container bị OOM kill hoặc node khởi động lại | Bộ nhớ của container/process không còn | Map trong tiến trình bị mất |
| `OutOfMemoryError` trong lúc xử lý | JVM có thể ở trạng thái không an toàn; process có thể tiếp tục lỗi hoặc thoát tùy cấu hình | Có thể mất toàn bộ Map nếu tiến trình kết thúc |
| Chỉ một instance bị restart trong hệ thống nhiều instance | Map cục bộ của instance đó mất; Map instance khác vẫn độc lập | Dữ liệu không đồng nhất giữa các instance |

Một lần dừng bình thường có thể cho Spring cơ hội đóng bean và giải phóng tài nguyên. Điều đó không tự động biến dữ liệu trong Map thành dữ liệu bền vững. Khi bị kill cưỡng bức, hệ thống cũng không thể dựa vào callback để lưu trạng thái cuối.

## 3. Graceful shutdown không đồng nghĩa với persistence

Spring bean có các cơ chế lifecycle như `@PreDestroy`, `DisposableBean.destroy()` hoặc `SmartLifecycle.stop()`. Chúng hữu ích để đóng connection, dừng executor, hoàn tất công việc đang chạy hoặc thực hiện một bước shutdown do ứng dụng định nghĩa.

Ví dụ đóng tài nguyên của một adapter kết nối tới backend:

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class RemoteStoreResources {

    private final RemoteClient client;

    public RemoteStoreResources(RemoteClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
~~~

Đoạn code đóng client giả định backend có tài nguyên cần giải phóng. Nó không lưu dữ liệu Map và cũng không phải cơ chế backup. Nếu muốn chụp snapshot khi shutdown, ứng dụng phải tự triển khai serialization, ghi file hoặc ghi vào kho bền vững.

Ngay cả khi đã có callback snapshot, đây vẫn chỉ là một cơ hội lưu cuối cùng khi shutdown diễn ra có trật tự. Callback không được bảo đảm chạy khi process bị `SIGKILL`, máy chủ mất điện, container bị kill tức thời hoặc JVM crash nghiêm trọng. Không dùng shutdown hook làm bản sao dữ liệu duy nhất.

## 4. Dữ liệu mất khi tạo JVM mới

Ví dụ sau mô tả một Map adapter trong tiến trình hiện tại:

~~~java
import org.springframework.data.map.MapKeyValueAdapter;

public class MapStoreExample {

    public void demonstrateProcessLocalData() {
        MapKeyValueAdapter firstRun = new MapKeyValueAdapter();

        firstRun.put("order-101", "PAYMENT_PENDING", "orders");

        long beforeRestart = firstRun.count("orders");
        // beforeRestart == 1

        // Mô phỏng store mới được tạo trong một JVM mới.
        MapKeyValueAdapter nextRun = new MapKeyValueAdapter();

        long afterRestart = nextRun.count("orders");
        // afterRestart == 0
    }
}
~~~

Ví dụ tạo hai adapter để mô phỏng hai vòng đời store độc lập. Nó không thay thế một test khởi động và dừng process thật, nhưng thể hiện rõ rằng Map adapter mới không tự biết dữ liệu của adapter cũ.

Nếu ứng dụng chạy nhiều instance, mỗi instance có Map riêng. Request ghi vào instance A không tự làm thay đổi Map của instance B. Load balancer có thể gửi request đọc tới instance khác và khiến người dùng thấy dữ liệu “biến mất” dù instance ghi trước vẫn đang sống.

Sticky session không tạo durability và cũng không giải quyết việc instance bị restart. Nếu dữ liệu phải được chia sẻ giữa instance, cần một backend chung hoặc một cơ chế đồng bộ có độ bền phù hợp.

## 5. Phân loại dữ liệu trước khi chọn Map adapter

Không phải mọi dữ liệu mất sau restart đều là sự cố. Cần đánh giá theo vai trò của dữ liệu:

| Loại dữ liệu | Có thể dùng Map làm nơi giữ chính? | Cách xử lý khi restart |
|---|---|---|
| Cache có thể tái tạo | Có, nếu chấp nhận cache miss | Nạp lại từ nguồn dữ liệu chính |
| Kết quả tính toán tạm | Có, nếu có thể tính lại | Chạy lại tác vụ hoặc tính lại khi cần |
| Session ngắn hạn | Chỉ khi mất session được chấp nhận | Người dùng đăng nhập lại hoặc dùng session store bền vững |
| Trạng thái workflow đang xử lý | Không nên nếu cần tiếp tục sau crash | Lưu checkpoint/event ở backend bền vững |
| Đơn hàng, thanh toán, số dư | Không dùng Map làm nguồn dữ liệu duy nhất | Ghi vào database hoặc store có durability |
| Audit và lịch sử giao dịch | Không | Lưu vào kho bền vững, có backup và retention |

Một câu hỏi hữu ích là: “Nếu tiến trình bị xóa ngay sau khi repository trả về thành công, tổ chức có thể chấp nhận mất entry này không?” Nếu câu trả lời là không, Map không nên là nơi lưu duy nhất.

## 6. Các chiến lược bảo vệ dữ liệu

### Dùng backend bền vững làm nguồn dữ liệu chính

Đây là hướng phù hợp khi dữ liệu cần tồn tại qua restart hoặc phải được chia sẻ giữa nhiều instance. Ứng dụng ghi dữ liệu vào database hoặc key-value server có cơ chế persistence được cấu hình và vận hành phù hợp. Map có thể làm cache cục bộ để tăng tốc đọc.

Luồng thường gặp:

~~~mermaid
flowchart LR
    A[Application service] --> B[Durable store]
    A --> C[Local Map cache]
    B --> D[Backup / replication]
    B --> E[Recovery after restart]
    C --> F[Cache miss]
    F --> B
~~~

Với cache-aside, ứng dụng đọc Map trước; nếu không có entry thì đọc nguồn chính rồi nạp cache. Khi ghi, cần xác định thứ tự cập nhật nguồn chính và cache, cũng như cách xử lý lỗi giữa hai bước. Không báo thành công nghiệp vụ chỉ vì cache đã được cập nhật nếu database ghi thất bại.

### Write-through

Write-through yêu cầu ghi vào nguồn bền vững trước hoặc trong cùng hợp đồng thao tác với cache. Chỉ xác nhận thành công sau khi backend chính đã xác nhận ghi theo durability level mà ứng dụng yêu cầu.

Cách này giảm khoảng thời gian dữ liệu chỉ tồn tại trong RAM. Tuy nhiên, durability thực tế vẫn phụ thuộc backend: cấu hình flush, replication, acknowledgment, transaction và chính sách backup.

### Write-behind có hàng đợi bền vững

Write-behind ghi vào bộ nhớ trước rồi chuyển dữ liệu xuống backend sau. Cách này có thể tăng throughput, nhưng tạo một cửa sổ mất dữ liệu giữa lúc xác nhận request và lúc dữ liệu được persist.

Nếu dùng write-behind, hàng đợi cần được lưu bền vững hoặc có outbox/WAL để replay sau crash. Một `ExecutorService` và queue trong heap không đủ bảo đảm: chúng mất cùng JVM nếu chưa xử lý xong.

## 7. Snapshot và checkpoint nếu tự triển khai

Ứng dụng có thể tự chụp snapshot Map để rút ngắn thời gian khởi động lại, nhưng phải coi đây là một cơ chế persistence do ứng dụng sở hữu. Snapshot cần giải quyết:

- Phiên bản schema và khả năng tương thích khi entity thay đổi.
- Ghi snapshot nhất quán khi có request đang cập nhật.
- File tạm và thao tác thay thế nguyên tử để tránh file snapshot dở dang.
- Flush dữ liệu xuống thiết bị lưu trữ theo yêu cầu durability.
- Checksum hoặc metadata để phát hiện file hỏng.
- Backup snapshot và chính sách giữ nhiều phiên bản.
- Quy trình restore và xử lý snapshot không tương thích.

Một quy trình tổng quát:

~~~text
CREATE SNAPSHOT
  1. Chọn một điểm nhất quán của dữ liệu
  2. Serialize dữ liệu và metadata phiên bản
  3. Ghi ra file tạm
  4. Flush theo yêu cầu durability
  5. Kiểm tra checksum
  6. Thay thế snapshot hiện hành bằng thao tác atomic khi filesystem hỗ trợ

RESTORE
  1. Đọc snapshot mới nhất hợp lệ
  2. Kiểm tra checksum và schema version
  3. Deserialize vào store mới
  4. Kiểm tra số lượng/metadata
  5. Mở traffic sau khi restore hoàn tất
~~~

Snapshot định kỳ vẫn có thể mất các thay đổi kể từ snapshot gần nhất. Nếu snapshot chạy mỗi 5 phút, sự cố ngay trước lần snapshot tiếp theo có thể làm mất phần thay đổi chưa được ghi. Muốn giảm cửa sổ này, cần kết hợp log thay đổi bền vững (write-ahead log) hoặc ghi trực tiếp vào backend chính.

Không nên serialize tùy tiện toàn bộ Spring ApplicationContext, repository proxy, client hoặc object chứa tài nguyên. Chỉ snapshot dữ liệu miền cần khôi phục bằng định dạng có version và hợp đồng rõ ràng.

## 8. RPO, RTO và cửa sổ mất dữ liệu

Khi đánh giá nguy cơ, có thể dùng hai mục tiêu vận hành:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường quy đổi thành khoảng thời gian thay đổi.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ sau sự cố.

Ví dụ:

| Thiết kế | RPO thực tế | Ảnh hưởng tới RTO |
|---|---|---|
| Chỉ dùng Map trong JVM | Toàn bộ dữ liệu chưa tái tạo có thể mất khi process kết thúc | Cần nạp lại hoặc tính lại dữ liệu |
| Snapshot mỗi 5 phút | Có thể mất thay đổi sau snapshot gần nhất | Phải đọc và restore snapshot |
| Snapshot + WAL bền vững | Có thể replay log sau snapshot tới điểm commit được bảo đảm | Restore snapshot rồi replay log |
| Backend durable có backup/replication | Phụ thuộc cấu hình commit, replication và backup | Phụ thuộc quy trình failover/restore |

Không gán một RPO/RTO chung cho mọi database hoặc key-value server. Cần đọc cấu hình backend và kiểm thử kịch bản lỗi thực tế. Replication không tự thay thế backup; lỗi xóa nhầm hoặc ghi sai có thể được replicate sang bản sao.

## 9. Kiểm thử restart và crash

Một test chỉ tạo hai Map adapter trong cùng JVM giúp kiểm tra tính process-local, nhưng chưa kiểm chứng quy trình vận hành thật. Nên có kiểm thử tích hợp chạy ứng dụng như một process độc lập:

1. Khởi động ứng dụng với một thư mục dữ liệu hoặc backend test riêng.
2. Ghi một vài entity qua repository.
3. Xác nhận API đọc được dữ liệu trước khi dừng.
4. Dừng process theo cách graceful; khởi động lại process mới.
5. Kiểm tra dữ liệu có được restore đúng theo thiết kế hay không.
6. Lặp lại với kill cưỡng bức hoặc container restart để kiểm tra trường hợp shutdown callback không chạy.
7. Nếu có snapshot/WAL, thử khởi động từ snapshot cũ, snapshot hỏng và log chưa hoàn tất.
8. Nếu chạy nhiều instance, ghi ở instance A rồi đọc ở instance B và restart riêng từng instance.

Với Map adapter không có persistence bổ sung, kỳ vọng sau restart là keyspace bắt đầu rỗng. Test cần xác nhận đây là hành vi được chấp nhận cho cache/dữ liệu tạm, hoặc chứng minh ứng dụng đã có bước nạp lại từ nguồn bền vững.

Không dùng test chỉ gọi `context.close()` để đại diện cho crash. Đóng context là luồng shutdown có trật tự; kill process và mất node là các tình huống khác.

## 10. Checklist trước khi đưa vào vận hành

- [ ] Phân loại dữ liệu: cache tái tạo được hay dữ liệu nghiệp vụ bắt buộc giữ lại.
- [ ] Xác nhận `save()` vào Map chỉ cập nhật bộ nhớ của process.
- [ ] Xác định hành vi khi restart: chấp nhận rỗng, warm-up hay restore.
- [ ] Không dùng Map cục bộ làm nguồn dữ liệu duy nhất cho thanh toán, đơn hàng hoặc audit.
- [ ] Nếu chạy nhiều instance, xác định nơi lưu dữ liệu dùng chung.
- [ ] Nếu dùng backend khác, kiểm tra durability, replication, backup và acknowledgment thực tế.
- [ ] Không dựa vào `@PreDestroy` hoặc shutdown hook làm bảo đảm lưu dữ liệu.
- [ ] Nếu có snapshot, kiểm tra atomic write, checksum, schema version và restore.
- [ ] Nếu có write-behind, bảo đảm queue/log có độ bền phù hợp.
- [ ] Đo và công bố RPO/RTO theo kịch bản sự cố.
- [ ] Kiểm thử graceful shutdown, crash, OOM kill và restart.
- [ ] Kiểm tra dữ liệu sau recovery trước khi mở traffic.

Map-backed Spring Data KeyValue hữu ích khi dữ liệu có vòng đời gắn với một tiến trình và có thể tái tạo. Rủi ro mất dữ liệu trở nên nghiêm trọng khi ứng dụng xem Map như nguồn dữ liệu chính dù store không có persistence. Hãy quyết định durability từ yêu cầu nghiệp vụ, chọn backend hoặc cơ chế snapshot/log phù hợp và kiểm thử cả đường restart bình thường lẫn sự cố cưỡng bức.

## Tài liệu tham khảo

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Framework — Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Java Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)

