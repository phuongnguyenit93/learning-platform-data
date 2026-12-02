# Vòng đời ApplicationContext, Template và adapter

Trong Spring Data KeyValue, `ApplicationContext`, `KeyValueTemplate` và `KeyValueAdapter` có vòng đời liên quan chặt chẽ với nhau. `ApplicationContext` tạo và quản lý các bean; template cung cấp API thao tác dữ liệu cho ứng dụng; adapter thực hiện các thao tác đó trên cơ chế lưu trữ cụ thể. Hiểu mối quan hệ này giúp bạn cấu hình đúng một adapter dùng chung, tránh tạo nhiều kho Map ngoài ý muốn và giải phóng tài nguyên backend khi ứng dụng dừng.

Trong module **SPRING_DATA_KEY_VALUE**, phần này tập trung vào vòng đời từ lúc Spring khởi động, tạo các thành phần KeyValue, xử lý yêu cầu lưu trữ cho đến lúc đóng context. Các ví dụ dùng `MapKeyValueAdapter` để minh họa; cùng nguyên tắc quản lý bean có thể áp dụng khi tích hợp adapter khác, nhưng cách khởi tạo và giải phóng tài nguyên phụ thuộc backend.

## 1. Vai trò của từng thành phần

### 1.1. ApplicationContext

`ApplicationContext` là container IoC của Spring. Nó đọc cấu hình, đăng ký bean definition, tạo đối tượng, kết nối dependency, áp dụng các cơ chế hậu xử lý và quản lý vòng đời của các bean do nó sở hữu.

Trong một ứng dụng Spring Boot, framework khởi tạo context khi ứng dụng bắt đầu và đóng context trong quá trình shutdown có trật tự. Trong ứng dụng Spring độc lập hoặc test, bạn có thể tạo và đóng context trực tiếp. Các thành phần KeyValue được đăng ký trong context sẽ được quản lý theo vòng đời đó.

### 1.2. KeyValueAdapter

`KeyValueAdapter` là ranh giới giữa API KeyValue và nơi lưu trữ thực tế. Nó thực hiện các thao tác nền tảng như ghi, đọc, xóa và tìm kiếm dữ liệu theo khả năng của backend. Với ví dụ Map, `MapKeyValueAdapter` giữ các entry trong cấu trúc dữ liệu nằm trong bộ nhớ của tiến trình.

Adapter có thể chỉ quản lý cấu trúc dữ liệu trong bộ nhớ hoặc có thể giữ tham chiếu tới tài nguyên bên ngoài như client, connection factory hay pool. Vòng đời cần quản lý vì vậy khác nhau:

- Adapter Map đơn giản không cần đóng kết nối tới máy chủ.
- Adapter dùng backend từ xa cần dùng lại client/connection factory phù hợp và giải phóng tài nguyên nếu adapter là thành phần sở hữu chúng.
- Nếu client được một bean khác quản lý, adapter không nên tự ý đóng client dùng chung đó.

### 1.3. KeyValueTemplate

`KeyValueTemplate` triển khai API `KeyValueOperations` để ứng dụng thao tác với dữ liệu qua adapter. Template nhận adapter và metadata mapping cần thiết, sau đó điều phối thao tác ở mức đối tượng miền.

Template là lớp truy cập dữ liệu, không phải kho lưu trữ độc lập và cũng không phải máy chủ. Nếu template được tạo với adapter Map A, thao tác qua template đó đi tới Map A. Một template khác được tạo với adapter Map B có thể nhìn thấy một tập dữ liệu khác dù cả hai cùng dùng kiểu entity và cùng API.

### 1.4. Repository

Repository cung cấp API gần với miền nghiệp vụ, ví dụ `save`, `findById` và `deleteById`. Spring Data tạo implementation/proxy repository dựa trên cấu hình KeyValue và template được tham chiếu. Repository và template cần dùng cùng hạ tầng lưu trữ nếu bạn mong đợi dữ liệu được ghi qua một API có thể đọc lại qua API còn lại.

## 2. Quan hệ phụ thuộc giữa các bean

Một cấu trúc ứng dụng thường có thể hình dung như sau:

```mermaid
flowchart TD
    A[ApplicationContext] --> B[Mapping metadata]
    A --> C[KeyValueAdapter]
    A --> D[KeyValueTemplate]
    C --> D
    B --> D
    D --> E[Repository proxy]
    E --> F[Service]
    F --> G[Controller hoặc application code]
```

Sơ đồ thể hiện quan hệ khái niệm: context quản lý các bean; template cần adapter và mapping metadata; repository sử dụng template; service gọi repository hoặc template. Chi tiết bean nào được tạo tự động và bean nào do ứng dụng khai báo phụ thuộc cấu hình, module Spring Data và phiên bản thư viện.

Điều quan trọng là biểu đạt dependency bằng constructor hoặc tham số của phương thức `@Bean`. Khi Spring thấy một bean cần adapter, nó sẽ tạo và inject adapter phù hợp trước khi hoàn tất bean phụ thuộc. Nhờ vậy, thứ tự khởi tạo xuất phát từ đồ thị dependency thay vì dựa vào thứ tự dòng trong file cấu hình.

Không nên tạo adapter hoặc template bằng `new` rải rác trong service hay controller. Những đối tượng đó nằm ngoài sự quản lý của Spring, dễ tạo nhiều instance, không chia sẻ cùng kho dữ liệu và không được container tự động áp dụng callback khởi tạo hoặc hủy.

## 3. Vòng đời bean trong ApplicationContext

Với các singleton bean thông thường, quá trình diễn ra theo các giai đoạn chính sau:

1. **Nạp cấu hình:** Spring đọc các cấu hình Java, component scan và các khai báo bean; những registrar của Spring Data có thể đăng ký hạ tầng repository.
2. **Tạo bean:** container tạo các singleton và giải quyết dependency. Adapter được tạo trước template nếu template cần adapter đó.
3. **Inject dependency và hậu xử lý:** Spring gán các dependency, gọi các callback nhận biết container phù hợp và cho phép `BeanPostProcessor` xử lý bean. Hạ tầng repository có thể tạo proxy ở giai đoạn này.
4. **Khởi tạo:** các callback như `@PostConstruct`, `InitializingBean.afterPropertiesSet()` hoặc `initMethod` được thực hiện theo quy trình khởi tạo của Spring.
5. **Sử dụng:** sau khi context refresh hoàn tất, ứng dụng lấy repository hoặc template từ context để thực hiện thao tác dữ liệu.
6. **Đóng context:** Spring dừng các bean có hỗ trợ lifecycle và gọi callback hủy của các singleton do context quản lý. Các tài nguyên mà bean sở hữu cần được giải phóng tại đây.

Các callback có thứ tự cụ thể trong lifecycle của Spring; không nên dựa vào một thứ tự tự suy đoán giữa nhiều callback khác nhau. Nếu một thành phần cần adapter hoặc client sẵn sàng, hãy khai báo dependency trực tiếp để container bảo đảm bean phụ thuộc được khởi tạo sau dependency của nó.

### 3.1. Singleton là phạm vi mặc định

Bean khai báo bằng `@Bean` có scope singleton theo mặc định. Singleton ở đây nghĩa là một instance cho mỗi bean definition trong một container, không phải một instance toàn JVM hay một instance dùng chung giữa mọi `ApplicationContext`.

Vì vậy:

- Một template singleton được inject vào nhiều service sẽ dùng cùng instance template.
- Nếu template và repository cùng tham chiếu một adapter bean, chúng có thể thao tác trên cùng store.
- Hai context độc lập có hai adapter Map riêng nếu mỗi context tự tạo adapter của mình.
- Nếu cố tình chia sẻ một đối tượng Map hoặc client bên ngoài giữa các context, phạm vi dữ liệu phụ thuộc vào đối tượng được chia sẻ đó, không phải do scope singleton tự mở rộng.

Singleton cũng không tự bảo đảm thread safety. Khi nhiều request đồng thời sử dụng cùng adapter, cần xem xét bảo đảm đồng thời của chính adapter và backend. Đừng suy ra Map, adapter tùy chỉnh hay các thao tác đọc-sửa-ghi đều an toàn chỉ vì bean là singleton.

## 4. Cấu hình một adapter và template dùng chung

Ví dụ dưới đây cấu hình Map adapter thành bean, tạo một template từ adapter đó và yêu cầu repository sử dụng đúng template có tên `keyValueTemplate`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog",
        keyValueTemplateRef = "keyValueTemplate"
)
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Package chứa repository cần được thay theo ứng dụng. Ví dụ minh họa việc đăng ký một adapter và template tường minh; tên annotation, constructor và cách cấu hình repository cần được đối chiếu với phiên bản Spring Data đang dùng.

Điểm cần quan sát là phương thức `keyValueTemplate` nhận adapter qua tham số. Spring inject bean `keyValueAdapter` đã đăng ký, vì vậy template và repository được cấu hình tham chiếu đến template đó cùng sử dụng một hạ tầng Map. Nếu bạn tạo thêm một `new MapKeyValueAdapter()` bên trong mỗi template, mỗi adapter có thể giữ store riêng và dữ liệu ghi ở nơi này sẽ không tự xuất hiện ở nơi kia.

Trong cấu hình dựa trên auto-configuration hoặc repository registrar khác, hãy kiểm tra bean template mà repository thực sự tham chiếu. Đừng chỉ nhìn thấy một bean `KeyValueTemplate` trong context rồi kết luận mọi repository đều dùng bean đó.

## 5. Inject và sử dụng template trong service

Sau khi template được đăng ký, service có thể nhận dependency qua constructor:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductService {

    private final KeyValueOperations keyValueOperations;

    ProductService(KeyValueOperations keyValueOperations) {
        this.keyValueOperations = keyValueOperations;
    }

    Product find(String id) {
        return keyValueOperations.findById(id, Product.class);
    }
}
```

Trong ứng dụng có nhiều template hoặc nhiều backend, hãy dùng qualifier hoặc tên bean để xác định rõ template cần inject. Nếu chỉ có một bean phù hợp, Spring có thể tự giải quyết theo kiểu; khi có nhiều bean cùng kiểu, injection sẽ mơ hồ nếu không có thêm chỉ dẫn.

Constructor injection giúp dependency hiện rõ ngay khi tạo service. Nó cũng giúp kiểm thử dễ hơn vì có thể cung cấp một implementation hoặc template phù hợp trong test mà không cần thay đổi logic nghiệp vụ.

## 6. Khởi tạo và hủy tài nguyên của adapter

Adapter Map thường không giữ socket hay pool kết nối cần đóng. Với adapter tùy chỉnh hoặc adapter kết nối backend từ xa, bạn cần xác định rõ bean nào sở hữu client và bean nào chỉ sử dụng client đó.

Nếu adapter tự tạo và sở hữu một client có phương thức `close()`, có thể khai báo callback hủy cho bean:

```java
@Bean(destroyMethod = "close")
CustomKeyValueAdapter keyValueAdapter() {
    return new CustomKeyValueAdapter(/* cấu hình backend */);
}
```

`CustomKeyValueAdapter` ở đây là tên minh họa cho adapter của ứng dụng; lớp thực tế phải có phương thức `close()` và cần được triển khai theo hợp đồng backend. Khi context đóng, Spring gọi destroy method của bean. Spring cũng hỗ trợ các cơ chế lifecycle như `@PreDestroy` và `DisposableBean`; hãy chọn một cơ chế phù hợp và tránh đóng cùng một tài nguyên nhiều lần.

Nếu client do một bean connection factory hoặc một thư viện bên ngoài quản lý, hãy inject client đó vào adapter và để bean sở hữu client chịu trách nhiệm đóng. Đóng một client dùng chung từ adapter có thể làm hỏng các thành phần khác vẫn đang sử dụng nó.

Với các tài nguyên cần khởi động và dừng theo lifecycle, có thể cân nhắc `SmartLifecycle` hoặc cơ chế lifecycle phù hợp của Spring. Chỉ sử dụng khi thành phần thực sự có giai đoạn start/stop; một adapter Map đơn giản không cần thêm lifecycle phức tạp.

## 7. Điều gì xảy ra khi ApplicationContext đóng?

Khi context đóng bình thường, Spring gọi các callback hủy của singleton bean và giải phóng những tài nguyên do chúng sở hữu. Với template và adapter Map, các tham chiếu do context giữ sẽ được giải phóng khi các bean không còn được sử dụng; bộ nhớ được thu hồi theo cơ chế quản lý bộ nhớ của JVM.

Điều này **không có nghĩa dữ liệu Map được ghi xuống đĩa**. Đóng `ApplicationContext` không tự tạo persistence, không tự xuất dữ liệu ra file và không bảo đảm có thể khôi phục dữ liệu sau khi tiến trình khởi động lại. Nếu adapter giữ tham chiếu tới một Map do thành phần khác sở hữu, đối tượng Map có thể vẫn còn sống, nhưng dữ liệu vẫn chỉ tồn tại trong bộ nhớ và không có bảo đảm bền vững khi JVM kết thúc.

Với backend bên ngoài, đóng context thường giải phóng client hoặc connection pool theo cấu hình sở hữu tài nguyên. Dữ liệu có thể vẫn còn trên backend sau khi ứng dụng dừng, nhưng điều đó là đặc tính của backend và chính sách lưu trữ, không phải kết quả của `KeyValueTemplate` tự ghi dữ liệu khi shutdown.

Không dùng `ContextClosedEvent` như cơ chế duy nhất để bảo vệ dữ liệu quan trọng. Nếu cần backup, flush, snapshot hoặc ghi dữ liệu, hãy sử dụng cơ chế được backend hỗ trợ và thiết kế quy trình vận hành riêng. Shutdown hook chỉ chạy khi tiến trình có cơ hội kết thúc có trật tự; lỗi máy, kill cưỡng bức hoặc mất điện có thể bỏ qua các callback đó.

## 8. Quản lý nhiều ApplicationContext và nhiều adapter

Một số ứng dụng tạo context riêng cho từng khu vực hoặc test. Mỗi context có thể chứa template và adapter riêng. Điều này hữu ích để cô lập cấu hình, nhưng cũng có thể tạo ra dữ liệu khác nhau ngoài dự kiến.

Ví dụ, nếu hai context đều khai báo:

```java
@Bean
MapKeyValueAdapter keyValueAdapter() {
    return new MapKeyValueAdapter();
}
```

thì mỗi lần tạo context sẽ tạo adapter Map mới. Một repository trong context A lưu `product-1` không có nghĩa repository trong context B đọc được entry đó. Nếu mục tiêu là dùng chung dữ liệu, hãy kết nối cả hai context tới cùng backend phù hợp hoặc chia sẻ một đối tượng store theo cách có chủ đích và được kiểm soát.

Trong test, nên tạo context cô lập để kết quả không phụ thuộc trạng thái của test khác. Đóng context sau khi hoàn tất để giải phóng tài nguyên. Nếu dùng context cache của framework kiểm thử, cần hiểu thời điểm context được tái sử dụng hoặc loại bỏ để tránh nhầm lẫn về vòng đời dữ liệu trong Map.

## 9. Kiểm tra vòng đời bằng một bài thực hành

Tạo một ứng dụng nhỏ với `Product`, một Map adapter, một `KeyValueTemplate` và repository. Thực hiện các bước sau:

1. Khởi động ứng dụng và xác nhận các bean adapter, template và repository được tạo thành công.
2. Lưu một sản phẩm thông qua repository.
3. Đọc sản phẩm đó qua template đang dùng cùng adapter và so sánh kết quả.
4. Cập nhật sản phẩm qua một API rồi đọc lại qua API còn lại để kiểm tra hai thành phần dùng chung store.
5. Đóng context một cách có trật tự.
6. Tạo một context mới với cấu hình Map tương tự và thử đọc lại sản phẩm.
7. Quan sát rằng adapter Map mới không tự khôi phục entry từ context trước.

Bạn cũng có thể viết test kiểm tra việc đóng tài nguyên của một adapter giả lập:

```java
class TrackingAdapter implements AutoCloseable {

    private boolean closed;

    @Override
    public void close() {
        closed = true;
    }

    boolean isClosed() {
        return closed;
    }
}
```

Đăng ký `TrackingAdapter` thành bean có destroy method phù hợp, đóng context rồi kiểm tra `isClosed()`. Test này xác nhận callback hủy được thực hiện khi Spring sở hữu bean. Trong test thực tế, nên lấy adapter từ context trước khi đóng và giữ tham chiếu để kiểm tra sau khi context đã đóng.

## 10. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ghi qua template nhưng repository không tìm thấy dữ liệu | Hai thành phần đang dùng adapter hoặc template khác nhau | Kiểm tra bean name, qualifier và `keyValueTemplateRef`. |
| Dữ liệu mất sau khi tạo context mới | Context mới tạo Map adapter mới | Kiểm tra phạm vi sở hữu store và xác định có cần backend bền vững hay không. |
| Có nhiều bean `KeyValueOperations` gây lỗi inject | Nhiều template cùng kiểu nhưng chưa chỉ định bean | Dùng `@Qualifier` hoặc tên bean rõ ràng. |
| Client backend không được đóng | Bean sở hữu client không có destroy callback phù hợp | Kiểm tra `close()`, `@PreDestroy`, `destroyMethod` hoặc lifecycle contract. |
| Một service đóng client khiến service khác lỗi | Adapter đóng tài nguyên dùng chung mà không sở hữu nó | Chuyển trách nhiệm đóng về bean sở hữu client. |
| Lỗi truy cập đồng thời khi tải cao | Adapter hoặc backend không bảo đảm cách truy cập đang dùng | Đọc hợp đồng thread safety và kiểm thử concurrency. |
| Mong đợi dữ liệu Map còn sau khi JVM dừng | Nhầm vòng đời bean với độ bền lưu trữ | Chọn backend có persistence nếu cần dữ liệu bền vững. |

## 11. Checklist tự đánh giá

- [ ] Tôi giải thích được vai trò của `ApplicationContext`, adapter, template và repository.
- [ ] Tôi hiểu Spring tạo dependency theo đồ thị bean và vì sao nên dùng constructor injection.
- [ ] Tôi cấu hình template dùng chung đúng adapter với repository.
- [ ] Tôi hiểu singleton là một instance trong một container và không đồng nghĩa thread-safe.
- [ ] Tôi biết cách khai báo destroy callback cho adapter sở hữu tài nguyên cần đóng.
- [ ] Tôi phân biệt việc đóng context với việc lưu dữ liệu bền vững.
- [ ] Tôi giải thích được vì sao hai context độc lập có thể giữ hai Map store khác nhau.
- [ ] Tôi kiểm tra được hành vi khởi tạo, sử dụng và shutdown trong một bài test.

Khi nắm được vòng đời này, bạn có thể lần theo một thao tác dữ liệu từ service qua repository hoặc template, tới adapter và backend; đồng thời biết thành phần nào chịu trách nhiệm khởi tạo, chia sẻ và giải phóng tài nguyên. Đây là nền tảng để cấu hình Spring Data KeyValue ổn định và đánh giá đúng giới hạn của adapter Map trong bộ nhớ.
