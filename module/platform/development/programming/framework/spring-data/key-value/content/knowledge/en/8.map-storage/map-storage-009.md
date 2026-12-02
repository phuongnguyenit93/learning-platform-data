# Giải phóng dữ liệu và tài nguyên khi gọi `destroy`

`destroy()` là thao tác kết thúc vòng đời của adapter lưu trữ và dọn dẹp store mà adapter quản lý. Với `MapKeyValueAdapter`, dữ liệu được giữ trong các vùng Map theo keyspace; khi adapter bị destroy, store Map tương ứng được dọn để giải phóng các entry và tham chiếu mà nó đang giữ. Đây là thao tác ở phạm vi adapter/store, có thể ảnh hưởng tới toàn bộ entity trong các keyspace được store quản lý.

Vì vậy, cần phân biệt `destroy()` với thao tác xóa một entity. `delete(id, keyspace)` nhắm tới một entry cụ thể; `destroy()` kết thúc vòng đời adapter và dọn store. Hãy gọi nó ở thời điểm ứng dụng thực sự đóng hoặc khi chủ sở hữu store chủ động kết thúc vòng đời. Không gọi `destroy()` như một thao tác nghiệp vụ thông thường trong lúc ứng dụng còn phục vụ request.

## 1. `destroy()` giải quyết việc gì?

Một Map adapter giữ dữ liệu thông qua một `KeySpaceStore`. Store tổ chức các Map theo keyspace; adapter dùng chúng để đọc, ghi và xóa entity. Khi ứng dụng kết thúc, những object Map không còn được tham chiếu có thể được garbage collector thu hồi. Gọi `destroy()` giúp thực hiện bước dọn dẹp có chủ đích theo lifecycle contract của adapter.

Luồng khái niệm:

```mermaid
flowchart TB
    APP[Spring Application] --> TEMPLATE[KeyValueTemplate / Repository]
    TEMPLATE --> ADAPTER[MapKeyValueAdapter]
    ADAPTER --> STORE[KeySpaceStore]
    STORE --> KS1[Map: sessions]
    STORE --> KS2[Map: customers]
    STORE --> KS3[Map: feature-flags]
    SHUTDOWN[Application shutdown] --> DESTROY[adapter.destroy()]
    DESTROY --> CLEAN[Store cleanup]
    CLEAN --> RELEASE[Giải phóng entry và tham chiếu]
```

Ở Map store mặc định, dọn dẹp có nghĩa là xóa nội dung trong bộ nhớ do store quản lý. Sau đó, adapter không còn là nơi để ứng dụng tiếp tục đọc lại những entry cũ. Nếu ứng dụng tạo adapter/store mới, vùng Map mới bắt đầu theo trạng thái ban đầu.

`destroy()` không phải cơ chế backup hay ghi dữ liệu xuống đĩa. Nếu dữ liệu cần được giữ lại, hãy sao lưu hoặc chuyển dữ liệu sang backend bền vững trước khi destroy. Với store tùy biến có file, database connection hoặc tài nguyên ngoài heap, việc giải phóng tài nguyên cụ thể phụ thuộc vào implementation của store và adapter; không nên giả định thao tác xóa Map tự động đóng mọi tài nguyên ngoài bộ nhớ.

## 2. Phân biệt `delete`, `clear` và `destroy`

Các thao tác dọn dữ liệu có phạm vi khác nhau:

| Thao tác | Phạm vi | Mục đích |
| --- | --- | --- |
| `delete(id, keyspace)` | Một entry trong một keyspace | Xóa một entity theo định danh. |
| Xóa toàn bộ entry của một keyspace (nếu store/adapter cung cấp thao tác tương ứng) | Một vùng dữ liệu logic | Dọn dữ liệu của một loại entity. |
| `clear()` trên store hỗ trợ thao tác này | Nội dung của store | Xóa các entry mà store quản lý, theo hợp đồng của store. |
| `destroy()` trên adapter | Vòng đời adapter và store mà nó sở hữu/quản lý | Thực hiện cleanup khi adapter không còn được sử dụng. |

Ví dụ, nếu chỉ muốn xóa một phiên đăng nhập, dùng repository hoặc template để xóa theo ID:

```java
sessionRepository.deleteById("session-42");
```

Nếu cần xóa dữ liệu của một keyspace, hãy dùng API xóa theo keyspace mà adapter/store cụ thể hỗ trợ. Không gọi `destroy()` chỉ để dọn một nhóm entity, vì destroy có thể ảnh hưởng đến mọi keyspace nằm trong store của adapter.

Ví dụ, một adapter được chia sẻ bởi repository của `sessions`, `customers` và `feature-flags`. Nếu gọi destroy khi service phiên đăng nhập kết thúc, dữ liệu của hai nhóm còn lại cũng có thể bị dọn theo. Quyền sở hữu adapter vì thế cần rộng bằng phạm vi các repository sử dụng nó.

## 3. Quản lý lifecycle khi adapter là Spring bean

Trong ứng dụng Spring, adapter nên được tạo và quản lý bởi `ApplicationContext`. Khi context đóng, Spring thực hiện các callback hủy bean theo lifecycle contract mà bean hỗ trợ, chẳng hạn `DisposableBean.destroy()` hoặc destroy method được khai báo trong `@Bean`.

Ví dụ cấu hình Map adapter như một bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Ở cấu hình thực tế, hãy xác nhận `MapKeyValueAdapter` được Spring quản lý theo lifecycle contract của phiên bản đang dùng. Nếu implementation không tự tham gia lifecycle của Spring, khai báo destroy method phù hợp trên bean definition. Không cần gọi `adapter.destroy()` thủ công trong từng service khi adapter đã thuộc quyền quản lý của context.

Khi ứng dụng đóng context, các bean dùng adapter nên kết thúc công việc trước khi adapter bị destroy. Một trình tự shutdown hợp lý là:

1. Ngừng nhận request mới và chuyển ứng dụng sang trạng thái shutdown.
2. Chờ hoặc hủy có kiểm soát các tác vụ đang dùng repository/template.
3. Nếu dữ liệu cần được giữ, xuất hoặc sao lưu dữ liệu sang nơi lưu trữ khác trước khi dọn store.
4. Đóng `ApplicationContext` để Spring hủy các bean theo lifecycle đã cấu hình.
5. Xác nhận tài nguyên do adapter/store sở hữu đã được giải phóng.

Map store mặc định không có thao tác flush dữ liệu ra đĩa. Vì vậy, bước xuất dữ liệu chỉ cần thiết khi ứng dụng có yêu cầu giữ lại nội dung; nó không phải một phần tự động của `destroy()`.

## 4. Khi tự tạo adapter, ứng dụng phải quản lý vòng đời

Nếu tạo adapter bằng `new` bên ngoài Spring context, ứng dụng tự chịu trách nhiệm gọi cleanup đúng một lần sau khi ngừng sử dụng adapter:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

public class StandaloneKeyValueExample {

    public static void main(String[] args) {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();
        KeyValueOperations keyValues = new KeyValueTemplate(adapter);

        try {
            // Thực hiện thao tác với keyValues trong phạm vi sở hữu adapter.
            // Ví dụ: insert, findById hoặc delete.
        } finally {
            adapter.destroy();
        }
    }
}
```

Khối `finally` bảo đảm cleanup được gọi khi luồng xử lý kết thúc bình thường hoặc phát sinh exception. Trong ví dụ, `keyValues` không được dùng sau khi adapter đã bị destroy.

Không gọi `destroy()` hai lần từ hai nơi quản lý vòng đời khác nhau. Nếu Spring sở hữu adapter, hãy để Spring thực hiện callback. Nếu một factory hoặc container riêng sở hữu adapter, nơi đó chịu trách nhiệm cleanup. Quyền sở hữu duy nhất giúp tránh cleanup lặp, thao tác trên store đã đóng và khó xác định thành phần nào đang kiểm soát tài nguyên.

## 5. Điều gì xảy ra với dữ liệu sau khi destroy?

Với Map store trong bộ nhớ, destroy dọn các entry trong store được quản lý. Những tham chiếu tới entity được giữ bởi store được loại bỏ; các object chỉ được giữ bởi những tham chiếu khác trong ứng dụng vẫn có thể tồn tại cho tới khi những tham chiếu đó được giải phóng.

Điều này có nghĩa:

- Một biến Java vẫn đang giữ reference tới entity không tự biến mất chỉ vì adapter bị destroy.
- Repository/template còn giữ reference tới adapter đã destroy không nên tiếp tục được dùng như một store hoạt động bình thường.
- Tạo một Map adapter mới thường tạo store mới; dữ liệu cũ không tự được nạp lại.
- Dữ liệu đã được sao chép sang một backend hoặc file độc lập vẫn tồn tại theo lifecycle của nơi nhận dữ liệu đó.
- Destroy không tự tạo bản backup, snapshot hay bản ghi audit.

Ví dụ, nếu ứng dụng đã đọc một `Customer` ra biến local, rồi destroy adapter, biến local vẫn có thể tham chiếu tới object đó. Tuy nhiên, thao tác `findById` qua adapter đã dọn store không thể dựa vào entry cũ để trả về entity như trước.

## 6. Store tùy biến và tài nguyên ngoài bộ nhớ

Spring Data KeyValue tách adapter khỏi cách tổ chức store. Một `KeySpaceStore` tùy biến có thể sử dụng cấu trúc Map khác hoặc kết nối tới một thư viện lưu trữ riêng. Khi store sở hữu tài nguyên ngoài heap, người triển khai cần xác định rõ hai việc:

1. **Dọn dữ liệu:** xóa entry, keyspace hoặc dữ liệu tạm theo semantics mà ứng dụng mong muốn.
2. **Đóng tài nguyên:** đóng file handle, database connection, transaction, executor hoặc resource handle mà store đã mở.

Hai việc này không phải lúc nào cũng giống nhau. Ví dụ, `clear()` có thể xóa entry nhưng vẫn giữ kết nối đang mở để tái sử dụng; `close()` có thể đóng kết nối nhưng không xóa dữ liệu bền vững; `destroy()` có thể điều phối cả hai hoặc chỉ gọi một trong số đó tùy implementation.

Khi tự triển khai store, nên định nghĩa rõ lifecycle contract và bảo đảm adapter gọi đúng callback. Một cách tổ chức phổ biến là để store triển khai `AutoCloseable` hoặc `DisposableBean` nếu phù hợp, rồi adapter gọi cleanup tương ứng khi bị destroy. Nếu adapter và store đều được Spring quản lý độc lập, cần tránh cả hai cùng đóng một resource theo cách gây lỗi; xác định rõ bên nào sở hữu resource và bên nào chỉ sử dụng nó.

Ví dụ minh họa một store có tài nguyên cần đóng:

```java
public final class ResourceBackedStore implements AutoCloseable {

    private final ResourceHandle handle;

    public ResourceBackedStore(ResourceHandle handle) {
        this.handle = handle;
    }

    public void clearEntries() {
        handle.clearEntries();
    }

    @Override
    public void close() {
        handle.close();
    }
}
```

`ResourceHandle` ở đây là API giả định của thư viện lưu trữ cụ thể. Khi áp dụng, thay nó bằng resource thực tế và xác minh semantics của thư viện. Không sao chép ví dụ này như một API có sẵn của Spring Data KeyValue.

## 7. Không gọi destroy trong luồng request

Adapter thường được nhiều repository và service dùng chung trong toàn ứng dụng. Nếu một request gọi destroy, các request khác có thể đồng thời đang đọc hoặc ghi cùng store. Kết quả có thể là dữ liệu biến mất bất ngờ, lỗi truy cập hoặc trạng thái không nhất quán.

Các tình huống cần tránh:

- Gọi `adapter.destroy()` sau mỗi lần xử lý request.
- Gọi destroy trong `@Service` chỉ vì một nghiệp vụ đã hoàn tất.
- Destroy adapter dùng chung khi chỉ muốn xóa dữ liệu của một người dùng.
- Đóng store trong khi scheduled job hoặc background worker còn sử dụng repository.
- Gọi cleanup từ nhiều callback mà không có quy tắc sở hữu rõ ràng.

Nếu yêu cầu là xóa dữ liệu của một khách hàng, hãy xóa các entry liên quan bằng API repository/template. Nếu yêu cầu là dừng ứng dụng, hãy để lifecycle của ứng dụng điều phối việc dừng request, background task và cuối cùng mới dọn adapter.

## 8. Kiểm thử hành vi cleanup

Nên kiểm tra cả hành vi dữ liệu và lifecycle callback. Với Map adapter mặc định, có thể viết một integration test tạo adapter riêng cho test, chèn dữ liệu rồi gọi destroy:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.annotation.KeySpace;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueDestroyTest {

    @KeySpace("destroy-test")
    static class TestEntry {

        @Id
        private String id;

        protected TestEntry() {
        }

        TestEntry(String id) {
            this.id = id;
        }
    }

    @Test
    void destroyCleansTheAdapterStore() {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();
        KeyValueOperations operations = new KeyValueTemplate(adapter);

        try {
            operations.insert(new TestEntry("entry-1"));
            assertThat(operations.findById("entry-1", TestEntry.class))
                    .isPresent();
        } finally {
            adapter.destroy();
        }

        // Không tiếp tục dùng operations sau khi adapter đã bị destroy.
    }
}
```

Đoạn test trên xác nhận entry được đọc thành công trước cleanup và bảo đảm `destroy()` chạy trong `finally`. Không tiếp tục gọi repository/template sau destroy nếu API không cam kết hỗ trợ thao tác đó. Với store tùy biến, dùng một test double hoặc spy để xác nhận các callback `clear` và `close` được gọi đúng theo lifecycle contract.

Với store tùy biến, bổ sung test để xác nhận file handle/connection được đóng, callback chỉ chạy đúng số lần, và thao tác sau khi đóng được xử lý theo hợp đồng đã công bố. Với Spring context test, đóng context và xác nhận bean lifecycle callback được gọi; tránh tự gọi destroy lần nữa nếu Spring đã sở hữu bean.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dữ liệu của nhiều keyspace cùng biến mất | Gọi destroy trên adapter quản lý chung store | Chỉ destroy khi kết thúc vòng đời adapter; dùng delete cho từng entry. |
| Repository không còn đọc được dữ liệu | Adapter đã bị destroy hoặc store đã bị dọn | Tạo lại context/store theo lifecycle mới hoặc khôi phục dữ liệu từ backend có persistence. |
| Resource ngoài heap vẫn mở | Cleanup chỉ xóa entry mà chưa đóng resource | Bổ sung close/dispose cho store và nối vào lifecycle adapter. |
| Cleanup chạy hai lần | Spring và code ứng dụng cùng quản lý adapter | Chỉ định một chủ sở hữu lifecycle. |
| Dữ liệu không thể phục hồi sau destroy | Nhầm destroy với snapshot hoặc backup | Sao lưu/chuyển dữ liệu trước cleanup nếu cần giữ lại. |
| Request khác gặp lỗi khi đang chạy | Destroy được gọi trong lúc adapter còn được chia sẻ | Chuyển cleanup về giai đoạn shutdown sau khi ngừng các tác vụ sử dụng store. |

## 10. Checklist trước khi gọi `destroy()`

- Xác định chính xác adapter và store nào sẽ bị dọn.
- Kiểm tra repository/service nào còn sử dụng adapter đó.
- Ngừng request và background task có thể truy cập store.
- Sao lưu hoặc chuyển dữ liệu trước cleanup nếu nghiệp vụ cần giữ lại.
- Xác định ai sở hữu lifecycle: Spring context hay code tự quản lý.
- Đảm bảo cleanup dữ liệu và đóng resource ngoài heap đều được xử lý.
- Không gọi destroy theo từng request hoặc từng thao tác nghiệp vụ.
- Kiểm thử cleanup, callback và hành vi khi đóng context.

`destroy()` là điểm kết thúc vòng đời của adapter/store, vì vậy phạm vi tác động của nó phải khớp với phạm vi sở hữu tài nguyên. Khi quản lý đúng lifecycle, ứng dụng có thể dọn dữ liệu tạm và đóng tài nguyên có kiểm soát; nếu cần giữ dữ liệu sau shutdown, hãy chuyển dữ liệu sang một backend bền vững trước khi thực hiện cleanup.
