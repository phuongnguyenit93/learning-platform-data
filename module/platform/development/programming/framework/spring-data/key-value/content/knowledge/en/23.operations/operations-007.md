# Cách ly dữ liệu theo nhóm sử dụng và giới hạn bảo mật của keyspace

Trong Spring Data KeyValue, **keyspace** là vùng namespace dùng để nhóm entity cùng loại hoặc cùng mục đích lưu trữ. Entity có thể khai báo keyspace bằng `@KeySpace`, sau đó được thao tác qua `KeyValueTemplate`, `KeyValueOperations` hoặc repository. Keyspace giúp tổ chức dữ liệu và tránh trộn các nhóm entity, nhưng bản thân nó không phải cơ chế xác thực, phân quyền hay mã hóa.

Với module `SPRING_DATA_KEY_VALUE`, dữ liệu thường được lưu trong Map adapter khi học tập và thử nghiệm; adapter khác có thể kết nối một store bên ngoài. Dù dùng adapter nào, ứng dụng vẫn phải kiểm soát ai được đọc, tạo, cập nhật hoặc xóa dữ liệu. Đặc biệt với ứng dụng nhiều tenant, việc lọc theo tenant phải xuất hiện ở mọi đường truy cập dữ liệu, kể cả khi gọi trực tiếp `KeyValueTemplate`.

## 1. Keyspace dùng để nhóm dữ liệu

Keyspace là tên vùng lưu trữ mà adapter dùng để phân biệt các nhóm entity. Một entity có thể khai báo keyspace tường minh:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public long getPrice() { return price; }
}
```

`@KeySpace("products")` xác định namespace của `Product`; `@Id` xác định khóa của từng entity trong namespace đó. Một entity khác có thể dùng keyspace riêng:

```java
@KeySpace("audit-events")
public class AuditEvent {
    @Id
    private String id;

    private String eventType;
    private String actorId;
}
```

Việc tách `products` và `audit-events` giúp tổ chức dữ liệu theo loại và vòng đời. Ví dụ, dữ liệu sản phẩm có thể được cập nhật thường xuyên, còn audit event cần chính sách lưu giữ và truy cập riêng.

Keyspace có thể được dùng để phân chia:

- Nhóm entity theo loại nghiệp vụ.
- Dữ liệu có vòng đời hoặc chính sách retention khác nhau.
- Dữ liệu tạm và dữ liệu cần lưu giữ lâu hơn, nếu adapter/store hỗ trợ cấu hình riêng.
- Các vùng dữ liệu có query pattern hoặc kích thước khác nhau.

Không nên tạo keyspace theo mọi giá trị do client gửi. Tên keyspace là một phần của cấu hình/mapping; nếu cần phân vùng theo tenant, phải thiết kế rõ cách routing và giới hạn của adapter.

## 2. Keyspace không phải ranh giới bảo mật

Một keyspace giúp phân loại dữ liệu, nhưng không tự trả lời các câu hỏi:

- Người dùng hiện tại có quyền đọc entity này không?
- Người dùng có thuộc tenant sở hữu entity không?
- Vai trò hiện tại có được phép cập nhật hoặc xóa dữ liệu không?
- Request có được phép truy cập keyspace `audit-events` không?

Các quyết định này thuộc về xác thực và phân quyền của ứng dụng hoặc store. `@KeySpace` không tự tạo ACL, không kiểm tra principal và không mã hóa dữ liệu.

Sơ đồ ranh giới trách nhiệm:

```text
HTTP request
    |
    v
Authentication: ai đang gọi?
    |
    v
Authorization: được phép làm gì?
    |
    v
Tenant scope: dữ liệu thuộc tenant nào?
    |
    v
Service / repository policy
    |
    v
KeyValueTemplate / KeyValueOperations
    |
    v
Keyspace + KeyValueAdapter + store
```

Nếu controller hoặc service gọi `repository.findAll()` rồi trả toàn bộ kết quả, keyspace không tự lọc theo người dùng. Nếu một bean có quyền truy cập `KeyValueOperations`, bean đó có thể thao tác trực tiếp trên dữ liệu mà không đi qua các quy tắc tenant trong một service khác. Vì vậy, cần kiểm soát cả nơi cấp quyền truy cập vào repository/template.

## 3. Các mô hình cách ly dữ liệu

Có nhiều mức cách ly; chọn theo yêu cầu bảo mật, quy mô tenant và khả năng của adapter.

| Mô hình | Cách tổ chức | Phù hợp khi | Giới hạn |
|---|---|---|---|
| Chung keyspace, có `tenantId` | Entity có tenant property; query luôn lọc tenant | Nhiều tenant, dữ liệu cùng schema và chia sẻ adapter | Mọi đường truy cập phải áp dụng tenant filter |
| Chung keyspace, ID ghép tenant | ID lưu trữ chứa tenant ID và entity ID | Muốn tra cứu theo ID có phạm vi tenant rõ ràng | Cần chuẩn hóa cách tạo ID và vẫn kiểm tra quyền ở service |
| Keyspace/store riêng theo nhóm | Entity hoặc adapter dùng namespace riêng | Nhóm dữ liệu có vòng đời/chính sách khác nhau | Keyspace tĩnh theo entity không tự thay đổi theo request tenant |
| Store hoặc namespace vật lý riêng từng tenant | Mỗi tenant có adapter/database/namespace riêng | Yêu cầu cách ly cao hoặc có chính sách vận hành riêng | Tăng chi phí vận hành và cần routing chính xác |

Các mô hình có thể kết hợp. Ví dụ, ứng dụng dùng store riêng cho nhóm tenant lớn, trong mỗi store vẫn dùng `tenantId` và ID ghép để bảo vệ truy cập ở tầng ứng dụng.

## 4. Chung keyspace: lưu tenantId cùng entity

Một cách phổ biến là lưu nhiều tenant trong cùng keyspace nhưng ghi tenant sở hữu vào mỗi entity:

```java
@KeySpace("tenant-products")
public class TenantProduct {

    @Id
    private String storageKey;

    private String tenantId;
    private String productId;
    private String category;

    protected TenantProduct() {
    }

    public TenantProduct(
            String storageKey,
            String tenantId,
            String productId,
            String category
    ) {
        this.storageKey = storageKey;
        this.tenantId = tenantId;
        this.productId = productId;
        this.category = category;
    }

    public String getStorageKey() { return storageKey; }
    public String getTenantId() { return tenantId; }
    public String getProductId() { return productId; }
    public String getCategory() { return category; }
}
```

Repository khai báo query luôn có tenant trong điều kiện:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface TenantProductRepository
        extends CrudRepository<TenantProduct, String> {

    List<TenantProduct> findByTenantIdAndCategory(
            String tenantId,
            String category
    );

    List<TenantProduct> findByTenantIdAndProductId(
            String tenantId,
            String productId
    );
}
```

Ví dụ này dùng `List` cho query theo `productId` để không ngầm giả định dữ liệu đã có ràng buộc duy nhất. Nếu nghiệp vụ bảo đảm mỗi tenant chỉ có một sản phẩm với `productId` đó, có thể đổi sang kiểu trả về đơn trị và bổ sung cơ chế bảo vệ uniqueness tương ứng.

Khi đọc danh sách theo category, luôn truyền tenant ID vào query. Một phương thức `findByCategory(category)` không có tenant filter sẽ có nguy cơ trả dữ liệu của nhiều tenant.

## 5. Ghép tenant ID vào khóa lưu trữ

Với thao tác đọc một entity theo ID, `CrudRepository.findById(id)` là phương thức dành riêng cho khóa định danh. Nó không tự thêm điều kiện `tenantId`. Có thể tạo khóa lưu trữ bao gồm tenant ID:

```java
public final class TenantKeys {

    private TenantKeys() {
    }

    public static String productKey(String tenantId, String productId) {
        // Ví dụ giả định hai thành phần đã chuẩn hóa và không chứa dấu ':'.
        return tenantId + ":" + productId;
    }
}
```

Nếu thành phần có thể chứa dấu phân cách, hãy dùng encoding không nhập nhằng hoặc biểu diễn có độ dài; không ghép chuỗi tùy tiện rồi giả định hai cặp giá trị khác nhau luôn tạo ra hai khóa khác nhau.

Service lấy tenant từ ngữ cảnh xác thực, không lấy tenant ID tùy ý từ body:

```java
public interface CurrentTenant {
    String requireTenantId();
}
```

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class TenantProductService {

    private final TenantProductRepository repository;
    private final CurrentTenant currentTenant;

    public TenantProductService(
            TenantProductRepository repository,
            CurrentTenant currentTenant
    ) {
        this.repository = repository;
        this.currentTenant = currentTenant;
    }

    public TenantProduct get(String productId) {
        String tenantId = currentTenant.requireTenantId();
        String storageKey = TenantKeys.productKey(tenantId, productId);

        TenantProduct product = repository.findById(storageKey)
                .orElseThrow(() -> new ProductNotFoundException(productId));

        // Kiểm tra phòng vệ nếu dữ liệu cũ hoặc mapping khóa bị sai.
        if (!tenantId.equals(product.getTenantId())) {
            throw new ProductNotFoundException(productId);
        }

        return product;
    }

    public TenantProduct create(String productId, String category) {
        String tenantId = currentTenant.requireTenantId();
        String storageKey = TenantKeys.productKey(tenantId, productId);

        return repository.save(new TenantProduct(
                storageKey,
                tenantId,
                productId,
                category
        ));
    }

    public List<TenantProduct> findByCategory(String category) {
        String tenantId = currentTenant.requireTenantId();
        return repository.findByTenantIdAndCategory(tenantId, category);
    }
}
```

`CurrentTenant` là abstraction của ứng dụng; implementation có thể đọc tenant claim đã được xác minh từ security principal hoặc một tenant context được thiết lập sau authentication. Không tin tenant ID do client tự gửi nếu chưa xác minh người gọi được phép đại diện cho tenant đó.

ID ghép giúp `findById` truy cập đúng khóa theo tenant. Điều kiện kiểm tra `tenantId` trên entity là lớp phòng vệ bổ sung, hữu ích khi dữ liệu cũ hoặc code tạo khóa sai. Nó không thay thế authorization và không bảo vệ các query khác nếu query không có tenant filter.

## 6. Bọc repository để tránh bỏ quên tenant filter

Nếu controller, batch job và nhiều service đều gọi trực tiếp repository, mỗi nơi có thể quên điều kiện tenant. Nên đặt repository phía sau một service hoặc gateway có API tenant-aware:

```java
public interface ProductCatalog {
    TenantProduct get(String productId);
    List<TenantProduct> findByCategory(String category);
    TenantProduct create(String productId, String category);
    void delete(String productId);
}
```

Implementation của `ProductCatalog` luôn lấy tenant từ `CurrentTenant`, tạo storage key đúng cách và dùng các query có tenant filter. Controller chỉ inject `ProductCatalog`, không inject `TenantProductRepository` hoặc `KeyValueTemplate` trực tiếp.

Với batch job hoặc message consumer không có HTTP principal, cần một cơ chế tenant context riêng: tenant có thể đến từ message đã xác thực, job partition hoặc danh sách tenant được cấp quyền. Không dùng một tenant mặc định nếu không có danh tính rõ ràng.

Nếu một thao tác cần truy cập dữ liệu của nhiều tenant (ví dụ tác vụ quản trị), hãy tạo API riêng, yêu cầu quyền quản trị rõ ràng và ghi audit. Không bỏ tenant filter trong một phương thức dùng chung rồi hy vọng caller luôn truyền tham số đúng.

## 7. Keyspace tĩnh và cách ly theo tenant

`@KeySpace("tenant-products")` gắn tên keyspace với loại entity. Nó không tự biến thành `tenant-products-<tenantId>` theo từng request. Nếu cần namespace vật lý riêng cho từng tenant, phải có routing hoặc adapter/store được thiết kế để chọn namespace theo tenant.

Một số hướng triển khai có thể gồm:

- Một adapter/store instance riêng cho từng tenant.
- Một database hoặc namespace riêng trong store, được chọn qua tenant-aware routing layer.
- Một adapter tùy biến nhận tenant context đã xác thực và áp dụng namespace tương ứng cho mọi thao tác.

Các cách trên là quyết định kiến trúc của ứng dụng và adapter. Cần xác minh adapter có hỗ trợ tạo/chọn namespace, vòng đời connection và cleanup hay không. Không giả định chỉ cần nối tenant ID vào chuỗi `@KeySpace` là Spring Data tự tạo isolation động.

Nếu dùng `ThreadLocal` để truyền tenant vào routing layer, phải dọn context sau mỗi request và bảo đảm propagation qua executor/async/reactive boundary. Thiếu cleanup có thể làm request sau dùng nhầm tenant. Với hệ thống reactive, nên dùng context propagation phù hợp thay vì dựa vào thread local thông thường.

## 8. Giới hạn bảo mật khi dùng KeyValueTemplate trực tiếp

Repository là một abstraction thuận tiện, nhưng `KeyValueTemplate` và `KeyValueOperations` cho phép thao tác ở mức thấp hơn. Ví dụ:

```java
Product product = keyValueTemplate.findById(id, Product.class)
        .orElseThrow();
```

Đoạn code này chỉ tìm theo ID và entity type. Nó không tự suy ra tenant hiện tại, không kiểm tra quyền của principal và không thêm điều kiện lọc tenant. Nếu dùng trực tiếp template trong service, hãy áp dụng cùng quy tắc tạo khóa hoặc kiểm tra quyền như khi dùng repository.

Không nên inject `KeyValueTemplate` vào controller để nhận tùy ý keyspace, ID hoặc class name từ request. Caller có thể thử truy cập dữ liệu ngoài phạm vi dự kiến nếu ứng dụng cho phép chọn namespace tùy ý. Hãy giữ template ở tầng persistence/service nội bộ và chỉ công khai các thao tác nghiệp vụ đã được kiểm soát.

Một quy tắc hữu ích là: mọi đường đọc/ghi phải đi qua một policy boundary. Nếu có nhiều repository hoặc template bean, hãy xác định rõ thành phần nào được phép truy cập từng nhóm dữ liệu và tenant.

## 9. Kiểm soát truy cập theo nhóm dữ liệu

Không phải mọi entity trong ứng dụng đều có cùng độ nhạy. Có thể xác định policy theo nhóm:

| Nhóm dữ liệu | Ví dụ | Kiểm soát nên có |
|---|---|---|
| Dữ liệu công khai | Danh mục sản phẩm được công bố | Chỉ cho đọc trường đã công khai; kiểm soát quyền ghi |
| Dữ liệu tenant | Hồ sơ, đơn hàng, cấu hình riêng của tenant | Tenant scope bắt buộc ở mọi query và thao tác theo ID |
| Dữ liệu nội bộ | Cấu hình vận hành, thông tin tích hợp | Role/service account chuyên biệt, không expose qua API thông thường |
| Audit/security event | Lịch sử truy cập, thay đổi quyền | Quyền ghi/đọc hạn chế, retention và audit policy riêng |
| Dữ liệu tạm | Cache hoặc trạng thái phiên | TTL/eviction theo khả năng adapter, không dùng làm nguồn dữ liệu bền vững |

Tên keyspace có thể phản ánh nhóm dữ liệu để dễ vận hành, nhưng không được xem tên keyspace là chính sách quyền. Ví dụ `audit-events` chỉ giúp phân loại; quyền đọc audit vẫn cần được kiểm tra ở service và/hoặc store.

## 10. Bảo vệ các thao tác CRUD

Tenant scope cần được áp dụng cho từng loại thao tác:

| Thao tác | Rủi ro nếu thiếu tenant scope | Cách bảo vệ |
|---|---|---|
| `findById` | Đọc entity của tenant khác nếu ID đoán được | Dùng ID ghép tenant và xác minh tenant sở hữu |
| `findAll` | Trả toàn bộ entity của mọi tenant | Không expose trực tiếp; dùng query tenant-aware |
| `findAllById` | Một tập ID có thể chứa khóa của tenant khác | Tạo khóa theo tenant hiện tại và lọc kết quả |
| `save` | Ghi đè entity tenant khác nếu dùng ID của họ | Tạo storage key từ tenant hiện tại; kiểm tra quyền update |
| `deleteById` | Xóa entity ngoài tenant | Dùng khóa tenant-scoped và xác minh quyền sở hữu |
| Query theo property | Truy vấn trả dữ liệu chéo tenant | Mọi predicate phải bao gồm tenant ID |
| Bulk operation | Cập nhật/xóa trên phạm vi quá rộng | Yêu cầu tenant filter hoặc quyền quản trị chuyên biệt |

Với thao tác cập nhật, không chỉ kiểm tra tenant của dữ liệu đầu vào. Hãy đọc entity đang tồn tại theo tenant-scoped key, xác minh quyền và sau đó mới cập nhật các field được phép. Không cho client ghi trực tiếp `tenantId` hoặc `storageKey` trong payload.

## 11. Kiểm thử cách ly giữa hai tenant

Một test quan trọng là tạo hai entity có cùng `productId` nhưng thuộc hai tenant khác nhau. Storage key phải khác nhau và query của tenant A không được trả dữ liệu của tenant B.

Ví dụ kiểm thử service với tenant context có thể thay đổi trong test:

Trong test class, tạo một `MutableCurrentTenant` và truyền cùng instance đó vào `TenantProductService` khi khởi tạo service. `repository` là Map-backed `TenantProductRepository` được inject từ test context.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

@Test
void tenantsMustNotReadEachOthersProducts() {
    currentTenant.set("tenant-a");
    service.create("p-100", "hardware");

    currentTenant.set("tenant-b");
    service.create("p-100", "books");

    currentTenant.set("tenant-a");
    assertEquals("hardware", service.get("p-100").getCategory());

    currentTenant.set("tenant-b");
    assertEquals("books", service.get("p-100").getCategory());
}
```

Trong test, `currentTenant` có thể là một fake triển khai `CurrentTenant`:

```java
final class MutableCurrentTenant implements CurrentTenant {

    private String tenantId;

    void set(String tenantId) {
        this.tenantId = tenantId;
    }

    @Override
    public String requireTenantId() {
        if (tenantId == null) {
            throw new IllegalStateException("Tenant chưa được thiết lập");
        }
        return tenantId;
    }
}
```

`currentTenant.set(...)` là API của test fixture; trong ứng dụng thật, tenant phải đến từ security context đã xác thực. Nếu fixture dùng thread local, phải reset tenant trong `@AfterEach` để không rò rỉ sang test khác.

Nên có thêm test âm:

- Tenant A không đọc được storage key của tenant B.
- Query category của tenant A không trả entity tenant B.
- Tenant A không cập nhật hoặc xóa entity tenant B.
- Request thiếu tenant identity bị từ chối trước khi truy cập repository.
- User có tenant đúng nhưng role không đủ vẫn bị từ chối thao tác nhạy cảm.
- Direct template path không được dùng để bypass policy của service.

Nếu adapter hỗ trợ namespace riêng, kiểm thử routing để xác nhận tenant A và B đi tới đúng namespace. Nếu production dùng store ngoài, chạy các kiểm thử này trên adapter thật, không chỉ dựa vào Map test.

## 12. Những lỗi thường gặp

**Coi keyspace là ACL.** `@KeySpace` phân loại namespace; nó không xác thực hoặc phân quyền người gọi. Thêm authorization ở service/store.

**Dùng `findById` mà không xét tenant.** Phương thức CRUD tìm theo ID của repository, không tự thêm tenant predicate. Dùng khóa ghép hoặc lookup tenant-aware.

**Chỉ lọc tenant ở controller.** Một batch job hoặc service khác có thể gọi repository trực tiếp và bỏ qua filter. Đặt policy ở tầng service/gateway chung.

**Tin tenant ID từ request.** Client có thể sửa tenant ID để thử truy cập dữ liệu người khác. Lấy tenant từ principal/claim đã xác minh và kiểm tra quyền.

**Expose `findAll()` hoặc `KeyValueTemplate` trực tiếp.** Các API này có thể đọc phạm vi rộng hơn tenant hiện tại. Không expose chúng qua controller hoặc service công khai.

**Giả định `@KeySpace` thay đổi theo request.** Keyspace mapping của entity không tự biến thành namespace riêng theo tenant. Cần routing/adapter có chủ đích nếu muốn tách namespace vật lý.

**Dùng ID ghép không có quy tắc encoding.** Hai cặp thành phần có thể tạo chuỗi trùng nếu delimiter xuất hiện trong dữ liệu. Chuẩn hóa hoặc dùng encoding không nhập nhằng.

**Quên tenant scope ở delete hoặc bulk operation.** Một query xóa thiếu tenant predicate có thể ảnh hưởng nhiều tenant. Bắt buộc xác minh phạm vi trước khi thực hiện.

**Để tenant context rò rỉ giữa request.** Thread-local hoặc context tùy biến cần được dọn và truyền đúng qua async/reactive boundary.

## 13. Quy trình thiết kế keyspace và tenant isolation

Khi thiết kế ứng dụng nhiều nhóm dữ liệu hoặc nhiều tenant, hãy đi theo các bước:

1. Phân loại entity theo nghiệp vụ, độ nhạy, vòng đời và retention.
2. Đặt keyspace ổn định cho từng nhóm entity; không lấy tên keyspace tùy ý từ client.
3. Chọn mô hình tenant: chung keyspace có tenant field, ID ghép tenant, hoặc store/namespace riêng.
4. Xác định tenant identity từ principal hoặc nguồn tin cậy đã xác thực.
5. Đặt repository sau service/gateway để mọi thao tác đều áp dụng tenant policy.
6. Bảo vệ `findById`, `findAll`, query methods, update, delete và bulk operation.
7. Hạn chế bean `KeyValueTemplate`/`KeyValueOperations` ở tầng persistence nội bộ.
8. Nếu routing namespace động, xác minh adapter hỗ trợ và quản lý tenant context an toàn.
9. Kiểm thử truy cập chéo tenant, truy cập thiếu quyền và thao tác quản trị.
10. Xác minh thêm trên adapter production về ACL, encryption, network security, durability và cleanup.

## 14. Checklist bảo mật keyspace

- [ ] Keyspace được đặt tên cố định theo nhóm entity hoặc mục đích lưu trữ.
- [ ] Không coi keyspace là cơ chế xác thực, authorization hoặc encryption.
- [ ] Tenant ID đến từ danh tính đã xác thực, không tin trực tiếp payload.
- [ ] ID lưu trữ có phạm vi tenant hoặc lookup luôn kiểm tra tenant sở hữu.
- [ ] Mọi query danh sách đều có tenant predicate.
- [ ] Update, delete và bulk operation đều giới hạn tenant.
- [ ] Controller không expose `findAll()` hoặc template API tùy ý.
- [ ] Quyền truy cập repository/template được giới hạn trong tầng phù hợp.
- [ ] Tenant context được dọn và truyền đúng qua async/reactive execution.
- [ ] Có test âm cho truy cập chéo tenant và thao tác thiếu quyền.
- [ ] Store production có ACL, credential, network protection và encryption phù hợp.
- [ ] Retention, backup và xóa dữ liệu được xác định theo nhóm sử dụng.

Keyspace giúp tổ chức entity và định tuyến thao tác trong key-value store. Ranh giới bảo mật phải được thực thi bằng authentication, authorization, tenant-aware key/query và quyền truy cập store. Khi phân biệt hai vai trò này, ứng dụng có thể tận dụng keyspace để quản lý dữ liệu mà không dựa nhầm vào nó như một cơ chế cách ly người dùng.
