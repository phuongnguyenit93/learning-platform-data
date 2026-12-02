# Thiếu hoặc trùng bean KeyValueOperations và sai keyValueTemplateRef

Khi ứng dụng có một hoặc nhiều cấu hình Spring Data KeyValue, repository cần được nối với đúng bean KeyValueOperations (thường là một KeyValueTemplate). Ba lỗi thường gặp là không có bean template, có nhiều bean cùng kiểu khiến injection theo type bị mơ hồ, hoặc repository tham chiếu sai tên qua keyValueTemplateRef.

Điểm cần phân biệt là **injection theo type** và **tham chiếu theo bean name** là hai cơ chế khác nhau. Constructor injection nhận KeyValueOperations thường cần một ứng viên phù hợp theo type; còn @EnableMapRepositories(keyValueTemplateRef = "...") chỉ rõ bean name mà repository infrastructure phải sử dụng. @Primary có thể giải quyết một số trường hợp injection theo type, nhưng không sửa một keyValueTemplateRef bị viết sai hoặc trỏ nhầm bean.

## KeyValueOperations và KeyValueTemplate

KeyValueOperations là interface cung cấp các thao tác như đọc, ghi, xóa, tìm kiếm và lấy mapping context. KeyValueTemplate là implementation phổ biến, điều phối các thao tác đó xuống KeyValueAdapter.

Một cấu hình tối thiểu có một adapter và một template:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog.repository")
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Tên phương thức keyValueTemplate trở thành bean name mặc định vì không khai báo tên khác trong @Bean. @EnableMapRepositories mặc định tham chiếu template theo tên quy ước keyValueTemplate; có thể khai báo keyValueTemplateRef khi bean dùng tên khác hoặc khi ứng dụng có nhiều template.

Kiểu trả về của factory method được khai báo là KeyValueOperations, còn object thực tế là KeyValueTemplate. Đây là cách khai báo phù hợp khi thành phần sử dụng chỉ cần interface. Có thể khai báo kiểu trả về là KeyValueTemplate nếu ứng dụng cần API cụ thể của implementation, nhưng không nên phụ thuộc implementation khi interface đã đủ.

## Phân biệt hai cách Spring tìm bean

| Cơ chế | Ví dụ | Spring giải quyết bằng |
|---|---|---|
| Injection theo type | Constructor nhận KeyValueOperations | Kiểu bean, sau đó xét qualifier, primary và các quy tắc chọn ứng viên |
| Injection theo qualifier | @Qualifier("catalogKeyValueTemplate") | Bean phù hợp với qualifier/name được chỉ định |
| Repository template reference | keyValueTemplateRef = "catalogKeyValueTemplate" | Bean name được repository configuration tham chiếu |
| Tên mặc định | @Bean keyValueTemplate(...) | Tên method keyValueTemplate |

keyValueTemplateRef cần trỏ tới bean triển khai KeyValueOperations. Không truyền tên của KeyValueAdapter vào thuộc tính này: adapter là dependency bên dưới template, không phải repository operations.

## Lỗi thiếu bean KeyValueOperations

Nếu Spring cần một bean KeyValueOperations nhưng application context không có bean phù hợp, quá trình khởi tạo có thể thất bại với NoSuchBeanDefinitionException hoặc một BeanCreationException bao ngoài. Các nguyên nhân thường gặp:

- Chưa khai báo KeyValueTemplate hoặc bean KeyValueOperations.
- Configuration class khai báo bean không được component scan.
- @EnableMapRepositories nằm trong package không được import/scan.
- Bean name được chỉ định trong keyValueTemplateRef không tồn tại.
- Factory method bị profile hoặc condition loại khỏi application context.
- Bean template được khai báo trong test configuration nhưng test không import cấu hình đó.

Kiểm tra theo thứ tự:

1. Xác nhận cấu hình repository được nạp.
2. Xác nhận có bean triển khai KeyValueOperations.
3. Kiểm tra bean name thực tế, thường lấy từ tên method @Bean.
4. Đối chiếu bean name với keyValueTemplateRef.
5. Kiểm tra template được tạo với adapter dự kiến.

Đừng sửa bằng cách tạo thêm một template mặc định nếu ứng dụng đã có template đúng nhưng configuration chưa được nạp. Trước hết xác định bean nào phải sở hữu repository đó.

## Lỗi nhiều bean KeyValueOperations cùng kiểu

Nhiều template có thể là thiết kế hợp lệ, ví dụ catalog dùng một adapter và session dùng adapter khác. Lỗi xuất hiện khi một điểm injection theo type không chỉ rõ ứng viên:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(KeyValueOperations operations) {
        this.operations = operations;
    }
}
~~~

Nếu context có catalogKeyValueTemplate và sessionKeyValueTemplate, Spring có thể báo NoUniqueBeanDefinitionException vì có nhiều bean phù hợp với type KeyValueOperations.

Giải pháp ưu tiên là chỉ rõ bean theo qualifier:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(
            @Qualifier("catalogKeyValueTemplate")
            KeyValueOperations operations
    ) {
        this.operations = operations;
    }
}
~~~

@Qualifier làm rõ dependency của class và tránh phụ thuộc vào bean nào được đánh dấu primary. Nếu ứng dụng có một template mặc định được dùng phổ biến, có thể đánh dấu nó bằng @Primary; tuy nhiên các service cần store khác vẫn nên dùng qualifier tường minh.

## Vai trò và giới hạn của @Primary

@Primary đánh dấu một bean ưu tiên khi Spring phải chọn giữa nhiều ứng viên cùng type trong quá trình autowiring. Ví dụ:

~~~java
@Bean
@Primary
KeyValueOperations keyValueTemplate(
        @Qualifier("defaultKeyValueAdapter") KeyValueAdapter adapter
) {
    return new KeyValueTemplate(adapter);
}
~~~

Khi constructor chỉ nhận KeyValueOperations mà không có qualifier, template primary có thể được chọn. Nhưng @Primary không đổi tên bean và không ghi đè giá trị keyValueTemplateRef. Nếu repository khai báo:

~~~java
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
~~~

repository vẫn tìm bean tên catalogKeyValueTemplate, dù một bean khác đang được đánh dấu @Primary. Nếu tên ref không tồn tại, cần sửa ref hoặc khai báo đúng bean name; thêm @Primary không giải quyết được.

## Sai keyValueTemplateRef

keyValueTemplateRef là thuộc tính của @EnableMapRepositories, dùng để chỉ định bean KeyValueOperations mà các repository trong vùng scan sẽ sử dụng. Ví dụ:

~~~java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
public class CatalogRepositoryConfiguration {
}
~~~

Các lỗi cấu hình phổ biến:

| Cấu hình | Hậu quả có thể gặp |
|---|---|
| Ref viết sai chính tả | Không tìm thấy bean được tham chiếu khi tạo repository |
| Ref trỏ đến tên adapter | Bean tồn tại nhưng không có type KeyValueOperations |
| Ref trỏ đến template của domain khác | Repository chạy trên adapter/store hoặc mapping context không mong muốn |
| Bỏ ref trong khi bean không tên keyValueTemplate | Repository tìm tên mặc định và không tìm thấy |
| Hai repository configuration scan cùng package | Repository có thể được đăng ký lặp hoặc cấu hình chồng lấn |

Khi ref trỏ tới một template hợp lệ nhưng sai store, ứng dụng có thể khởi động thành công. Lỗi chỉ xuất hiện khi đọc không thấy dữ liệu, ghi dữ liệu sang kho khác, hoặc keyspace được phân giải khác dự kiến. Đây là lỗi nguy hiểm hơn lỗi khởi động vì nó có thể trông giống dữ liệu bị mất.

## Cấu hình nhiều template có chủ đích

Nếu ứng dụng thực sự cần hai vùng lưu trữ, hãy đặt tên bean rõ ràng và chỉ định ref cho từng repository package. Ví dụ catalog và session dùng hai Map adapter độc lập:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.SpelQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.repository",
        keyValueTemplateRef = "catalogKeyValueTemplate"
)
class CatalogKeyValueConfiguration {

    @Bean
    KeyValueAdapter catalogKeyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean("catalogKeyValueTemplate")
    KeyValueOperations catalogKeyValueTemplate(
            @Qualifier("catalogKeyValueAdapter") KeyValueAdapter adapter
    ) {
        return new KeyValueTemplate(adapter);
    }
}

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.session.repository",
        keyValueTemplateRef = "sessionKeyValueTemplate"
)
class SessionKeyValueConfiguration {

    @Bean
    KeyValueAdapter sessionKeyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new SpelQueryEngine()
        );
    }

    @Bean("sessionKeyValueTemplate")
    KeyValueOperations sessionKeyValueTemplate(
            @Qualifier("sessionKeyValueAdapter") KeyValueAdapter adapter
    ) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Hai cấu hình phải scan các package repository tách biệt. Các tên bean adapter cũng được qualifier tường minh để tránh constructor injection nhầm adapter khi có nhiều bean KeyValueAdapter. Nếu hai nhóm repository cần dùng chung một kho và cùng mapping context, có thể chia sẻ một template thay vì tạo hai store riêng.

Map adapter trong ví dụ giữ dữ liệu trong bộ nhớ của tiến trình. Hai adapter được tạo riêng sẽ có hai vùng Map riêng, không tự đồng bộ với nhau và không bền vững qua restart. Cấu hình này chỉ minh họa cách định tuyến repository tới template; backend thực tế cần được chọn theo yêu cầu durability và chia sẻ dữ liệu.

## Kiểm tra bean name và type trong ApplicationContext

Khi chẩn đoán, kiểm tra cả tên và type của các bean:

~~~java
import java.util.Map;

import org.springframework.context.ApplicationContext;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class KeyValueBeanDiagnostics {

    public void inspectKeyValueBeans(ApplicationContext context) {
        Map<String, KeyValueOperations> templates =
                context.getBeansOfType(KeyValueOperations.class);

        templates.forEach((name, operations) ->
                System.out.println(
                        "KeyValueOperations bean=" + name
                                + ", implementation=" + operations.getClass().getName()
                )
        );
    }
}
~~~

Kết quả giúp xác định:

- Không có bean nào: configuration tạo template chưa được nạp.
- Có đúng một bean: kiểm tra bean đó có đúng adapter không.
- Có nhiều bean: xác định service nào cần qualifier và repository nào cần ref riêng.
- Tên bean khác ref: sửa keyValueTemplateRef hoặc đổi tên bean theo quy ước.

Trong môi trường production, không nên in thông tin nhạy cảm hoặc dữ liệu entity; chỉ cần tên bean, implementation class và các metadata cấu hình cần thiết.

## Phân biệt duplicate bean name và nhiều bean cùng type

Hai tình huống này tạo ra lỗi khác nhau:

| Tình huống | Ví dụ | Lỗi thường thấy |
|---|---|---|
| Nhiều bean cùng type, khác name | catalogKeyValueTemplate, sessionKeyValueTemplate | NoUniqueBeanDefinitionException nếu injection không có qualifier/primary |
| Nhiều definition cùng bean name | Hai cấu hình cùng đăng ký keyValueTemplate | Có thể gặp BeanDefinitionOverrideException khi override bị tắt |
| Ref tới bean name không tồn tại | keyValueTemplateRef = "catalogTemplate" nhưng bean tên khác | Lỗi resolve bean/reference khi tạo repository |
| Ref tới bean sai type | Tên trỏ đến KeyValueAdapter | Lỗi type khi repository infrastructure yêu cầu operations |

Không đổi tên bean hàng loạt để chữa lỗi injection mơ hồ. Trước tiên quyết định ứng dụng cần một template hay nhiều template; sau đó quy định tên, qualifier và repository reference theo vai trò.

## Quy trình chẩn đoán theo triệu chứng

~~~mermaid
flowchart TD
    A["ApplicationContext khởi động lỗi hoặc repository dùng sai store"] --> B{"Có bean KeyValueOperations?"}
    B -->|Không| C["Kiểm tra configuration scan, @Bean và profile"]
    B -->|Có| D{"Có nhiều bean cùng type?"}
    D -->|Có| E["Thêm @Qualifier cho injection; chọn @Primary nếu cần default"]
    D -->|Không| F{"keyValueTemplateRef có đúng bean name?"}
    E --> F
    F -->|Không| G["Sửa ref hoặc bean name; ref phải trỏ tới KeyValueOperations"]
    F -->|Có| H{"Template dùng đúng adapter/store?"}
    H -->|Không| I["Sửa dependency của template và kiểm tra mapping context"]
    H -->|Có| J["Kiểm thử repository đọc/ghi theo domain và keyspace"]
~~~

Thực hiện lần lượt:

1. Đọc exception gốc bên trong BeanCreationException; xác định bean đang được tạo và dependency đang thiếu/mơ hồ.
2. Liệt kê bean KeyValueOperations theo name và implementation type.
3. Đọc giá trị keyValueTemplateRef trên cấu hình repository liên quan.
4. Kiểm tra template được tạo từ adapter nào và mapping context nào.
5. Kiểm tra package scan có chồng lấn hoặc repository được đăng ký bởi nhiều cấu hình không.
6. Chạy integration test ghi rồi đọc lại một entity bằng repository cần kiểm tra.

## Kiểm thử cấu hình repository

Nên có kiểm thử application context hoặc integration test để xác nhận wiring:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class KeyValueConfigurationTest {

    @Autowired
    private ApplicationContext context;

    @Autowired
    @Qualifier("catalogKeyValueTemplate")
    private KeyValueOperations catalogOperations;

    @Test
    void namedTemplateExistsAndIsSelected() {
        Object namedBean = context.getBean("catalogKeyValueTemplate");

        assertNotNull(namedBean);
        assertSame(namedBean, catalogOperations);
    }
}
~~~

Test trên xác nhận bean name và qualifier trỏ tới cùng object. Cần thêm integration test qua repository để xác nhận repository registrar thực sự dùng template được tham chiếu:

1. Lưu một entity qua repository catalog.
2. Đọc lại entity bằng cùng repository và xác nhận nội dung.
3. Nếu có session store riêng, lưu một entity session và xác nhận nó không xuất hiện trong catalog store.
4. Xác nhận repository package không bị đăng ký hai lần.
5. Khởi tạo context với cấu hình ref sai trong một test âm để kiểm tra lỗi được phát hiện sớm.

Không chỉ kiểm tra context khởi động thành công. Nếu ref trỏ đến một template hợp lệ nhưng sai adapter, context vẫn có thể khởi động; test đọc/ghi theo repository mới phát hiện được định tuyến sai.

## Checklist trước khi nâng cấp hoặc thêm adapter

- Mỗi repository package được một cấu hình repository quản lý rõ ràng.
- Mỗi keyValueTemplateRef trỏ tới bean name tồn tại.
- Bean được tham chiếu triển khai KeyValueOperations.
- Mọi injection theo type có một ứng viên duy nhất, qualifier hoặc primary có chủ đích.
- Adapter dependency của từng template được qualifier đúng nếu có nhiều adapter.
- Không có hai cấu hình đăng ký trùng tên bean ngoài ý muốn.
- Repository package scan không chồng lấn.
- Mapping context và keyspace resolver phù hợp với domain.
- Integration test chứng minh repository đọc/ghi đúng store.
- Không nhầm @Primary với việc sửa một bean reference tường minh.

## Kết luận

Lỗi bean KeyValueOperations cần được chẩn đoán bằng cách kiểm tra riêng **bean name**, **bean type** và **adapter mà template đang sử dụng**. Injection theo type có thể mơ hồ khi có nhiều template; dùng @Qualifier cho dependency cần store cụ thể và @Primary chỉ cho lựa chọn mặc định có chủ đích. Repository dùng keyValueTemplateRef để chọn bean theo tên, nên ref phải trỏ đúng một bean triển khai KeyValueOperations. Khi có nhiều store, tách package scan, đặt tên bean rõ ràng và kiểm thử repository đọc/ghi đúng adapter.
