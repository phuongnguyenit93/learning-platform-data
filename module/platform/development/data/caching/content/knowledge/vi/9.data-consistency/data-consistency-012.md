# Lựa chọn đọc trực tiếp nguồn cho quyết định cần tính đúng đắn cao

## 1. Một quyết định đúng không thể chỉ dựa trên bản sao nhanh

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải lên nguồn dữ liệu. Chúng ta học cách thiết kế cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, sử dụng Caffeine, Redis và Spring Cache để đạt hiệu quả vận hành. Nhưng có những thời điểm **tính đúng đắn của quyết định quan trọng hơn tốc độ lấy bản sao**.

Ví dụ, trang sản phẩm có thể hiển thị số lượng “còn khoảng 5 sản phẩm” từ cache. Khi khách thực sự đặt mua 3 sản phẩm, hệ thống không được chỉ đọc số 5 ấy rồi ghi nhận đơn thành công. Trong lúc khách xem trang, các giao dịch khác có thể đã giữ hoặc mua hàng. Quyết định nhận đơn phải được kiểm tra và thực hiện thông qua **nguồn có thẩm quyền** cùng cơ chế kiểm soát cạnh tranh phù hợp.

**Đọc trực tiếp nguồn** ở đây nghĩa là, tại thời điểm cần quyết định, ứng dụng lấy hoặc xác thực trạng thái qua thành phần đang có thẩm quyền đối với dữ liệu đó, thay vì tin một bản sao cache có thể cũ. Nguồn có thẩm quyền có thể là database chính, một dịch vụ sở hữu nghiệp vụ, một hệ thống sổ cái hoặc API thực hiện thao tác có điều kiện. Không nhất thiết mọi dịch vụ đều được kết nối trực tiếp tới database của dịch vụ khác.

Điểm then chốt còn mạnh hơn:

> **Đọc nguồn chuẩn là điều kiện quan trọng nhưng chưa đủ.** Nếu hai yêu cầu đọc cùng một trạng thái còn hợp lệ rồi cùng ghi sau đó, quyết định vẫn có thể sai. Với các bất biến nghiệp vụ, việc **kiểm tra và ghi** phải được phối hợp bằng giao dịch, cập nhật có điều kiện, khóa hoặc cơ chế đồng bộ có bảo đảm.

Bài học thuộc chương **Nhất quán dữ liệu** này tập trung vào cách nhận diện những quyết định cần đường truy cập có thẩm quyền, cách tách chúng khỏi đường đọc cache nhanh, và cách kiểm tra kết quả khi có đồng thời, lỗi mạng hay nguồn dữ liệu đọc bị trễ.

## 2. Phân biệt đọc để hiển thị với đọc để quyết định

Một trường dữ liệu có thể có **hai mục đích sử dụng**, dẫn tới hai mức độ nhất quán khác nhau.

| Dữ liệu và thao tác | Đọc để hiển thị hoặc gợi ý | Đọc để ra quyết định có hậu quả |
| --- | --- | --- |
| Giá sản phẩm | Hiển thị giá tham khảo trên trang danh mục | Chốt số tiền phải thanh toán |
| Tồn kho | Hiển thị “còn hàng” hoặc dự đoán thời gian giao | Giữ hàng, trừ tồn hoặc xác nhận đơn |
| Số dư tài khoản | Hiển thị số dư gần nhất trên dashboard theo chính sách | Chấp nhận rút/chuyển tiền và ghi sổ |
| Quyền truy cập | Hiển thị hoặc ẩn nút quản trị trong giao diện | Cho phép tải tài liệu nhạy cảm, xóa dữ liệu hoặc thực hiện hành động đặc quyền |
| Mã ưu đãi | Hiển thị mã có thể áp dụng | Sử dụng mã có giới hạn lượt, thời gian hoặc điều kiện |
| Hạn mức API | Hiển thị số lượt còn lại gần đúng | Cho phép một lượt tiêu thụ quota có giới hạn cứng |

**Cùng một giá trị được dùng theo hai cách không có nghĩa phải luôn đi qua hai database khác nhau.** Dịch vụ có thể dùng cache cho các lần hiển thị lặp lại và đi thẳng qua một đường xác minh có thẩm quyền tại bước quyết định.

### Phân loại theo hậu quả của dữ liệu cũ

| Mức | Hậu quả nếu dữ liệu cũ | Chính sách khởi đầu |
| --- | --- | --- |
| Thấp | Mô tả hoặc nhãn có thể lỗi thời trong thời gian ngắn | Cache-aside với TTL và invalidation phù hợp |
| Trung bình | Người dùng có thể nhận thông tin chưa cập nhật và phải thử lại | Cache để hiển thị; xác minh lại ở bước thực hiện |
| Cao | Sai tiền, vượt tồn kho, vi phạm quyền, phá bất biến nghiệp vụ | Quyết định tại nguồn có thẩm quyền với cơ chế đồng thời |
| Rất cao | Có thể gây mất tiền, mất dữ liệu hoặc ảnh hưởng an toàn | Xác minh mạnh, ghi bền, kiểm soát lỗi và đối soát theo yêu cầu nghiệp vụ |

Đây là khung quyết định ban đầu, không phải phân loại pháp lý hay cam kết kỹ thuật cố định. Đội phát triển phải xác định **mức dữ liệu cũ được phép**, hậu quả của quyết định sai, yêu cầu phản hồi khi nguồn không sẵn sàng và cơ chế phục hồi.

## 3. Vì sao TTL, eviction và invalidation không đủ làm chứng cứ?

### TTL kiểm soát tuổi bản sao tính từ khi nạp

Giả sử sản phẩm được cache lúc 10:00:00 với TTL 60 giây, tồn kho là 5. Tại 10:00:10, một giao dịch khác đặt hàng khiến tồn kho còn 2. Nếu không có invalidation tức thời, request lúc 10:00:20 có thể vẫn nhận số 5 hợp lệ theo TTL.

TTL **không** chứng minh “số 5 là tồn kho hiện tại”. Nếu một loader cũ đặt lại giá trị sau khi cache đã được xóa, thời gian tồn tại của bản sao cũ còn có thể bắt đầu lại từ thời điểm SET.

### Invalidation không đồng nhất với giao dịch nguồn

Đường ghi phổ biến là **commit nguồn chuẩn → xóa cache**. Trong khoảng giữa commit và xóa, cache có thể trả giá trị cũ; thêm vào đó, lượt đọc đã lấy giá trị cũ trước commit có thể **SET lại giá trị đó sau khi xóa**. Delayed double delete có thể giảm một số trường hợp, nhưng không có bảo đảm rằng mọi loader cũ sẽ kết thúc trước lần xóa cuối.

### Eviction và cache miss không bảo đảm lần đọc tiếp theo đủ mới

Cache miss chỉ có nghĩa không có entry dùng được trong cache đang tra. Nếu ứng dụng nạp từ **read replica đang chậm**, dịch vụ ngoài có bản sao riêng, hoặc một API trả dữ liệu theo mô hình eventual consistency, giá trị mới nạp vẫn có thể cũ so với nguồn có thẩm quyền.

### Caffeine và Redis có ranh giới nhất quán riêng

Một instance dùng Caffeine L1 có thể giữ giá trị khác instance B. Xóa Redis L2 không tự xóa mọi Caffeine L1. Dù Redis dùng chung và SET/DEL trên một key có thể thực thi nguyên tử tại Redis, **giao dịch DB và thao tác Redis không tự hợp thành một giao dịch nguyên tử giữa hai hệ thống**.

Vì vậy, TTL ngắn, invalidation sau commit, versioned key và các cách làm mới cache rất hữu ích để **giảm xác suất dữ liệu cũ**, nhưng một quyết định yêu cầu đúng ngay tại thời điểm chốt phải dựa trên cơ chế mạnh hơn.

## 4. Chọn đúng “nguồn” để đọc trực tiếp

Từ **source of truth** dễ khiến ta mặc định đó là database. Trong hệ thống có nhiều bounded context, nguồn chuẩn là **thành phần sở hữu quyết định về dữ liệu và bất biến**, chứ không nhất thiết là bảng mà ứng dụng hiện tại truy vấn được.

| Dữ liệu | Nguồn có thẩm quyền có thể là | Đường nên ưu tiên ở thời điểm quyết định |
| --- | --- | --- |
| Hàng sẵn bán | Inventory service và datastore quản lý giữ/trừ hàng | Lệnh **reserve/allocate** có điều kiện tại service sở hữu |
| Số dư có thể sử dụng | Ledger hoặc tài khoản giao dịch | Lệnh debit/transfer có kiểm tra và ghi nguyên tử |
| Quyền của tài khoản | IAM/authorization service hoặc policy engine | Kiểm tra quyền hiện hành theo yêu cầu thu hồi quyền |
| Số lần dùng mã ưu đãi | Promotion service có sổ theo dõi redemption | Lệnh redeem có ràng buộc giới hạn và chống dùng lặp |
| Cấu hình ít thay đổi | Configuration authority | Có thể cache nếu hậu quả của giá trị cũ đã được chấp nhận |

Một API đọc dữ liệu từ service sở hữu vẫn có thể phục vụ **read model** trễ hoặc cache của chính service đó. Nếu cần quyết định mạnh, hợp đồng API cần nói rõ **mức nhất quán** và thường cung cấp một lệnh nghiệp vụ có điều kiện, thay vì chỉ một GET trả về snapshot.

### Primary không giải quyết tất cả vấn đề

Đọc primary sau commit thường tránh được replication lag của read replica đối với dữ liệu đã commit ở primary, nhưng chỉ trong phạm vi cơ chế nhất quán mà database và đường đọc cung cấp. Đọc primary riêng lẻ **không bảo đảm** quyết định sau đó vẫn đúng: một giao dịch khác có thể sửa dữ liệu giữa SELECT và UPDATE.

Nếu quyết định trải qua nhiều database hoặc nhiều dịch vụ, còn phải xác định bất biến có được quản lý tại một nơi hay không. Hai API “đều là nguồn chuẩn” nhưng không có giao thức phối hợp có thể trả dữ liệu đúng tại những thời điểm khác nhau, không đủ để bảo đảm một quyết định tổng hợp.

## 5. Mô hình hai đường: đọc nhanh và quyết định có thẩm quyền

Thiết kế thường hợp lý là **tách đường truy vấn phục vụ trải nghiệm khỏi đường ra quyết định**:

~~~mermaid
flowchart TD
    U["Bên gọi"] --> Q{"Mục đích truy cập"}
    Q -->|"Xem / tìm / gợi ý"| R["Query path"]
    R --> C["Caffeine L1 hoặc Redis L2"]
    C -->|"Hit"| V["Dữ liệu hiển thị; có thể cũ trong giới hạn"]
    C -->|"Miss"| DS["Nguồn dữ liệu / read model"]
    DS --> V
    Q -->|"Chốt thao tác có hậu quả"| D["Decision / command path"]
    D --> A["Nguồn có thẩm quyền"]
    A --> T["Xác minh bất biến + ghi có điều kiện / giao dịch"]
    T --> O["Kết quả chấp nhận hoặc từ chối"]
    T -.-> I["Invalidation / cập nhật cache"]
~~~

Ví dụ: khách thấy “còn 5” từ Redis trên trang sản phẩm và nhấn “Đặt hàng”. Dịch vụ đặt hàng gọi **InventoryService.reserve(sku, quantity, orderId)**. InventoryService kiểm tra tồn khả dụng tại nguồn chuẩn và **giữ hàng bằng một thao tác bảo đảm không âm**. Kết quả reserve, thay vì số tồn trên trang sản phẩm, quyết định có nhận đơn được hay không.

Mô hình này cho phép dùng cache ở nơi đem lại nhiều lợi ích, đồng thời giữ bất biến ở đúng hệ thống sở hữu. Khi reserve thành công, dịch vụ phát thay đổi để các bản sao hiển thị sớm được làm mới; việc invalidation thất bại không được làm sai số hàng đã được giữ tại nguồn.

## 6. Nguy cơ TOCTOU: đọc đúng rồi vẫn quyết định sai

**Time-of-check to time-of-use (TOCTOU)** là khoảng đua giữa lúc kiểm tra điều kiện và lúc sử dụng kết quả kiểm tra. Nó xảy ra ngay cả khi lần đọc đầu tiên lấy từ database primary và trả một giá trị hoàn toàn đúng tại thời điểm đó.

Giả sử kho còn **1 sản phẩm**. Hai yêu cầu A và B cùng muốn mua 1:

~~~mermaid
sequenceDiagram
    participant A as Yêu cầu A
    participant B as Yêu cầu B
    participant D as Nguồn chuẩn
    A->>D: SELECT available = 1
    D-->>A: 1
    B->>D: SELECT available = 1
    D-->>B: 1
    A->>D: Ghi nhận mua 1
    B->>D: Ghi nhận mua 1
    Note over A,B: Nếu chỉ dựa vào SELECT, cả hai có thể nhận đơn sai
~~~

Cả hai SELECT đều có thể đúng tại thời điểm đọc, nhưng quyết định “có thể bán 1” phải loại trừ việc cùng một đơn vị tồn kho được cấp hai lần. **Đọc trực tiếp nguồn giải quyết vấn đề bản sao cũ, còn ghi có điều kiện hoặc giao dịch đồng bộ giải quyết khoảng đua kiểm tra–sử dụng.**

### Cập nhật có điều kiện là một cách giữ bất biến

Với một bảng inventory chứa số lượng khả dụng, có thể dùng một câu UPDATE có điều kiện:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Ứng dụng kiểm tra **số dòng bị cập nhật**. Nếu bằng 1, việc trừ hàng được chấp nhận; nếu bằng 0, không tồn tại dòng phù hợp hoặc không đủ hàng. Cần phân biệt hai lý do nếu hợp đồng API yêu cầu phản hồi chi tiết.

Trong database giao dịch có bảo đảm cập nhật hàng phù hợp, hai thao tác UPDATE cạnh tranh trên cùng dòng phải được phối hợp qua cơ chế khóa/ghi của DB; điều kiện **available >= quantity** được đánh giá theo quy tắc đồng thời của DB. Đây là cách giữ bất biến **không trừ tồn kho xuống âm** trong cùng một nguồn chuẩn. Nó không tự giải quyết các bước nghiệp vụ khác như thanh toán, hủy giữ hàng, gửi sự kiện hoặc chống retry trùng.

Các điều kiện của ví dụ gồm: số lượng đầu vào hợp lệ và dương; thao tác được thực hiện ở nguồn sở hữu tồn kho; DB cấu hình giao dịch đúng; mọi luồng trừ hàng quan trọng cùng tuân theo bất biến đó.

## 7. Các cách tạo điểm quyết định nguyên tử

Tùy dữ liệu và backend, có thể dùng nhiều kỹ thuật thay cho “SELECT rồi tin kết quả”:

| Kỹ thuật | Cơ chế | Khi phù hợp | Điều cần cẩn trọng |
| --- | --- | --- | --- |
| **Conditional UPDATE / DELETE / INSERT** | Ràng buộc kiểm tra và ghi trong một thao tác hoặc giao dịch | Tồn kho, quota, redeem số lượng | Số dòng cập nhật, unique constraint, logic retry |
| **Pessimistic lock** | Khóa dòng/tài nguyên trong transaction trong lúc kiểm tra và ghi | Quy trình nhiều bước trên cùng dữ liệu cần loại trừ cạnh tranh | Lock contention, deadlock, timeout, thứ tự khóa |
| **Optimistic concurrency** | Ghi với điều kiện version chưa đổi | Xung đột vừa phải, người dùng chấp nhận retry | Xử lý conflict và không áp lại quyết định từ snapshot cũ |
| **Unique constraint** | Database từ chối ghi trùng theo khóa nghiệp vụ | Một lượt đổi coupon, một order ID, idempotency key | Transaction rollback và phản hồi khi vi phạm ràng buộc |
| **Transaction isolation phù hợp** | Database kiểm soát lịch đọc/ghi trong transaction | Bất biến trải nhiều dòng hoặc nhiều truy vấn | Mức isolation, retry khi serialization failure, chi phí |
| **Lệnh nghiệp vụ tại service sở hữu** | Service gói xác minh và commit theo quy tắc của nó | Kiến trúc nhiều service | Không mặc định một GET trước lệnh là đủ an toàn |

**Không có một cấu hình isolation chung giải quyết mọi bất biến.** Ví dụ, ở isolation cho phép write skew, hai transaction có thể đọc cùng một điều kiện liên quan nhiều dòng rồi ghi các dòng khác nhau mà không tranh cùng một row lock. Với bất biến phức tạp, cần unique/check constraint, serializable, khóa hoặc một mô hình dữ liệu bảo đảm trực tiếp tùy database.

### Optimistic locking theo version

Giả sử một bản ghi có **version = 7**. Khi đọc để chỉnh sửa, ứng dụng nhớ version 7. Lúc commit:

~~~sql
UPDATE account_limits
SET daily_limit = :newLimit,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;
~~~

Nếu bản ghi bị thay đổi sang version 8 trước đó, UPDATE không cập nhật dòng nào. Ứng dụng phải thông báo conflict hoặc **đọc trạng thái mới và đánh giá lại quyết định**, thay vì retry vô điều kiện cùng giá trị cũ.

Giữ version trong cache có thể giúp phát hiện bản sao cũ, nhưng version trong cache không được coi là thẩm quyền nếu nó cũng có thể lỗi thời. Nguồn chuẩn phải quyết định cập nhật nào được chấp nhận.

### Giới hạn của transaction trong hệ thống phân tán

Transaction database chỉ bao phủ tài nguyên tham gia transaction đó. Một giao dịch cập nhật kho **không** tự làm thao tác gọi cổng thanh toán trở nên nguyên tử với database. Khi quy trình trải nhiều dịch vụ, cần thiết kế reservation, state machine, saga, idempotency, outbox hoặc điều phối tùy bài toán. Quyết định nguồn nào có thẩm quyền phải gắn với **bất biến được giữ ở đâu**.

## 8. Minh họa với Spring: tách phương thức đọc cache và lệnh xác nhận

Một dịch vụ Spring Boot có thể sử dụng Spring Cache cho đường hiển thị, còn đường xác nhận đi vào repository hoặc service sở hữu nghiệp vụ mà không đọc qua cache.

~~~java
@Service
public class InventoryDisplayService {
    private final InventoryReadRepository reader;

    public InventoryDisplayService(InventoryReadRepository reader) {
        this.reader = reader;
    }

    @Cacheable(
        cacheNames = "inventoryPreview",
        key = "#tenantId + ':' + #sku",
        unless = "#result == null"
    )
    public InventoryPreview preview(String tenantId, String sku) {
        // Giá trị này được dùng để HIỂN THỊ, không quyết định giữ hàng.
        return reader.loadPreview(tenantId, sku);
    }
}
~~~

~~~java
@Service
public class InventoryReservationService {
    private final InventoryWriteRepository writer;

    public InventoryReservationService(InventoryWriteRepository writer) {
        this.writer = writer;
    }

    @Transactional
    public void reserve(String tenantId, String sku, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        int affected = writer.decrementIfAvailable(tenantId, sku, quantity);
        if (affected != 1) {
            throw new InsufficientInventoryException(sku);
        }
        // Trong ứng dụng thực, ghi reservation/order/idempotency
        // vào cùng giao dịch nếu chúng cùng nguồn dữ liệu sở hữu.
    }
}
~~~

~~~java
// Ví dụ Spring Data JPA cho cùng một bảng nguồn chuẩn.
@Modifying
@Query("""
    update InventoryEntity i
    set i.available = i.available - :quantity
    where i.tenantId = :tenantId
      and i.sku = :sku
      and i.available >= :quantity
    """)
int decrementIfAvailable(
        @Param("tenantId") String tenantId,
        @Param("sku") String sku,
        @Param("quantity") long quantity);
~~~

Các đoạn Java là **minh họa luồng xử lý**, giả định đã có entity, repository, exception và transaction manager phù hợp. Cần thêm xử lý tính duy nhất của request, kiểm tra hợp lệ của SKU/tenant, bảo mật và ghi reservation có khả năng hủy trong ứng dụng thực. Sau bulk JPQL update, persistence context JPA có thể chứa entity cũ; cần quản lý trạng thái context nếu những entity đó còn được sử dụng trong cùng giao dịch.

Lưu ý:

- Annotation **@Cacheable** tăng tốc việc lấy dữ liệu hiển thị; nó không được gọi từ đường quyết định **reserve** làm nguồn kiểm tra tồn.
- **@Transactional** chỉ tạo ranh giới transaction khi được Spring quản lý và gọi qua cơ chế interception phù hợp; tự gọi nội bộ trong cùng bean có thể bỏ qua advice ở cấu hình proxy thông thường.
- Nếu nguồn tồn kho do **InventoryService khác** sở hữu, OrderService nên gọi API **reserve** của InventoryService, không tự bypass quyền sở hữu bằng cách truy cập thẳng bảng của dịch vụ đó.
- Thành công khi cập nhật số lượng phải dẫn đến làm mới/invalidate cache hiển thị phù hợp, nhưng **lỗi invalidation không được đảo ngược logic đúng đắn của reservation đã commit**.

### Redis và Caffeine vẫn có vai trò

Caffeine có thể giữ **inventoryPreview** trong một JVM để đáp ứng nhanh; Redis có thể cho nhiều instance dùng chung bản sao. Cả hai phù hợp với yêu cầu hiển thị có TTL và invalidation. Không nên dùng lệnh GET từ Redis với một số tồn kho có thể cũ để quyết định trừ hàng ở nguồn chuẩn. Nếu cố ý sử dụng Redis làm **nguồn có thẩm quyền cho reservation**, phải thiết kế và chứng minh riêng tính nguyên tử, độ bền, phục hồi và đồng bộ của hệ thống; khi đó Redis đang đảm nhận vai trò khác với cache-aside đơn thuần.

## 9. Tình huống giá: số tiền hiển thị và số tiền chốt

Giả sử giao diện hiển thị giá **100.000 đồng** từ Redis. Một chương trình khuyến mãi vừa hết hạn hoặc bảng giá đổi thành **120.000 đồng**. Có hai lỗi dễ gặp:

1. Dịch vụ nhận giá từ client hoặc cache và tạo khoản phải thu mà không kiểm tra giá hiện hành.
2. Dịch vụ đọc giá mới từ nguồn chuẩn, nhưng trước khi tạo order giá lại thay đổi, trong khi nghiệp vụ yêu cầu order và bảng giá phải phù hợp tại một mốc nhất quán.

Thiết kế cần xác định **chính sách giá tại thời điểm đặt hàng**. Có hệ thống chấp nhận giữ báo giá đã cấp trong một khoảng thời gian; khi đó báo giá cần có **quote ID, version, thời hạn và điều kiện sử dụng** được kiểm soát bởi service sở hữu. Hệ thống khác yêu cầu dùng giá đang có hiệu lực khi commit; khi đó phải kiểm tra giá trong transaction hoặc dùng cơ chế version/đồng bộ thích hợp.

~~~mermaid
sequenceDiagram
    participant U as Khách hàng
    participant P as Product Query
    participant C as Cache
    participant O as Order Service
    participant A as Pricing Authority
    U->>P: Xem sản phẩm
    P->>C: Đọc giá hiển thị
    C-->>P: Giá tham khảo (có thể cũ)
    P-->>U: Hiển thị giá
    U->>O: Xác nhận đặt hàng
    O->>A: Quote/validate price theo hợp đồng
    A-->>O: Giá/phiên bản hợp lệ hoặc từ chối
    O->>O: Tạo đơn theo điều kiện nhất quán đã thiết kế
    O-->>U: Giá được chốt hoặc yêu cầu xác nhận lại
~~~

Điểm quyết định là **giá được chấp nhận bởi hệ thống có thẩm quyền**, không phải giá client gửi và cũng không mặc nhiên là giá cache hiển thị.

Với quy trình thanh toán liên quan nhiều service, xác minh giá bằng một GET rồi vài giây sau mới ghi order có thể tạo TOCTOU. Một hợp đồng **quote đã được giữ hiệu lực** hoặc **lệnh chốt giá và đơn ở nơi có thẩm quyền** có thể cần thiết để ràng buộc quyết định; mức độ cần thiết tùy nghiệp vụ.

## 10. Quyền truy cập: không để cache biến một quyền đã thu hồi thành quyền còn hiệu lực

Giả sử nhân viên có quyền tải báo cáo hôm qua. Hôm nay quản trị viên thu hồi quyền. Một cache **permission:employee-42:report-9** với TTL 10 phút có thể vẫn trả **ALLOW** dù chính sách nguồn đã đổi.

Hai kiểu sử dụng cần phân biệt:

| Kiểu sử dụng | Quy tắc |
| --- | --- |
| Ẩn/hiện nút tải báo cáo | Có thể dùng kết quả cache để cải thiện giao diện; không quyết định bảo mật |
| Xác thực yêu cầu tải báo cáo thực tế | Phải kiểm tra quyền hiện hành theo hợp đồng an ninh đã chọn |

Tuy nhiên, **kiểm tra quyền một lần không loại trừ mọi race**. Quyền có thể bị thu hồi ngay sau kiểm tra nhưng trước khi dữ liệu được gửi. Hệ thống phải quy định **điểm tuyến tính hóa** của thao tác và yêu cầu khi quyền thay đổi đồng thời: việc kiểm tra ở lúc bắt đầu xử lý có đủ không, hay phải kiểm tra lại hoặc ràng buộc chính sách trong đường truy cập tài nguyên?

Trong kiến trúc IAM phân tán, API kiểm tra quyền cũng có thể sử dụng token hoặc replica có độ trễ. Nếu yêu cầu **thu hồi có hiệu lực tức thời**, phải chọn một đường kiểm tra có thẩm quyền với mức nhất quán đáp ứng hợp đồng; một JWT còn hạn tự nó có thể không phản ánh việc quyền bị thu hồi giữa kỳ. Có thể dùng token ngắn hạn, token introspection, session/revocation version hoặc cơ chế khác, nhưng phải định nghĩa rõ thời điểm thu hồi có hiệu lực.

**Không tin dữ liệu quyền do client cung cấp** chỉ vì đã có cache key theo user. Key phân vùng là cần thiết để không trả nhầm dữ liệu, nhưng không thay cho kiểm tra danh tính và ủy quyền.

## 11. Số dư, quota và mã dùng một lần: ưu tiên lệnh nguyên tử

Một số quyết định có thể được diễn đạt thành **bất biến**:

- **Số dư khả dụng không âm** sau khi chấp nhận một khoản rút.
- **Quota đã tiêu thụ không vượt giới hạn** của khoảng tính phí.
- **Mã dùng một lần chỉ được redeem đúng một lần**.
- **Reservation tồn kho không vượt số lượng khả dụng**.

Thay vì chỉ có API “GET remaining” rồi sau đó “POST consume”, có thể xây dựng **một lệnh consume/redeem/debit** bảo đảm kiểm tra và cập nhật trong cùng ranh giới thẩm quyền.

Ví dụ quota trong cùng database:

~~~sql
UPDATE quotas
SET used = used + 1
WHERE tenant_id = :tenantId
  AND window_id = :windowId
  AND used < quota_limit;
~~~

Nếu một dòng cập nhật, quota còn chỗ tại mốc ghi; nếu không, từ chối hoặc xác định nguyên nhân. Cần có ràng buộc và đường xử lý tạo mới window để tránh trường hợp thiếu bản ghi hoặc nhiều request cùng tạo window.

Với giao dịch tiền, số dư có thể là kết quả từ các bút toán; không nên đơn giản hóa việc trừ tiền thành một con số trong cache. Hệ thống ledger cần đảm bảo bất biến và độ bền theo mô hình kế toán/nhất quán đã thiết kế.

### Chống retry tạo quyết định trùng

Khi request bị timeout, client có thể gửi lại, trong khi lần trước **đã commit**. Đọc trực tiếp nguồn không ngăn thao tác bị thực thi hai lần. Với lệnh có hậu quả, cân nhắc **idempotency key** cùng ràng buộc duy nhất và ghi nhận kết quả trong giao dịch thích hợp.

~~~text
POST /reservations
Idempotency-Key: order-123-reserve

Trong ranh giới nghiệp vụ có thẩm quyền:
    tìm kết quả đã commit cho key này
    nếu có -> trả lại kết quả cũ
    nếu chưa có -> giành quyền xử lý key theo cơ chế duy nhất
                  kiểm tra và giữ tồn kho nguyên tử
                  ghi kết quả gắn với key
                  commit
~~~

Kiểm tra “chưa có key” và tạo reservation cần chống đua bằng unique constraint, khóa hoặc cơ chế nguyên tử tương đương; chỉ dùng một SELECT rồi INSERT không có ràng buộc vẫn có thể tạo trùng khi nhiều request cùng đến.

## 12. Read replica, cache nhiều tầng và độ mới của nguồn

Nếu quyết định yêu cầu dữ liệu đã commit mới nhất, việc “bỏ qua Redis” nhưng đọc từ **replica bất đồng bộ** có thể vẫn sai. Một đường đi có thể là:

~~~text
T1: Primary commit available = 0
T2: Replica chưa nhận thay đổi, vẫn thấy available = 1
T3: Dịch vụ bypass cache, SELECT replica -> 1
T4: Dịch vụ nhận đơn dựa vào SELECT -> quyết định sai
~~~

Ở đây miss trong Redis hay xóa Caffeine không giúp gì. Hệ thống cần biết truy vấn nào đọc primary, replica nào có bảo đảm đủ mới, hoặc lệnh có điều kiện nào thực hiện tại service sở hữu.

### Các cấp độ cam kết cần gọi đúng tên

| Cam kết | Diễn giải đơn giản | Đọc trực tiếp có đủ không? |
| --- | --- | --- |
| **Eventual consistency** | Khi ngừng cập nhật và các bản sao hội tụ, giá trị cuối cùng dần trở nên giống nhau | Có thể đọc phiên bản cũ trước khi hội tụ |
| **Read-your-writes** | Một phiên thấy các cập nhật mà chính nó đã thực hiện | Cần định tuyến hoặc phiên bản tối thiểu; không tự có khi qua replica |
| **Monotonic reads** | Trong một phiên, không thấy phiên bản lùi về cũ hơn sau khi đã thấy bản mới | Cần quản lý phiên bản/nguồn đọc, đặc biệt khi đổi node |
| **Linearizability** | Thao tác có vẻ xảy ra nguyên tử tại một thời điểm giữa bắt đầu và hoàn tất | Cần hệ thống và thao tác cung cấp bảo đảm đó |
| **Serializable transaction** | Các transaction có kết quả tương đương một thứ tự tuần tự | Cần database và thiết kế transaction đáp ứng; khác vấn đề độ mới của một replica |

Các thuật ngữ không thay thế nhau. **Serializable** xử lý tính tương đương thứ tự giữa các transaction; **linearizable** mô tả cả mối quan hệ thứ tự thời gian thực của thao tác. Không nên tuyên bố một hệ thống “strong consistency” chỉ vì endpoint đọc primary hay annotation **@Transactional** hiện diện.

Trong hệ thống đa vùng hoặc đang failover, ngay cả đường gọi “primary” cũng phải được kiểm tra theo semantics của database/cluster. Với quyết định quan trọng, cần nêu rõ nguồn và cơ chế quorum/leader/transaction thực tế thay vì giả định tên endpoint là đủ.

## 13. Khi nguồn chuẩn chậm hoặc lỗi: trả lỗi còn đúng hơn xác nhận sai

Cache tạo cảm giác luôn có dữ liệu để trả. Nhưng với một quyết định yêu cầu trạng thái hiện hành, việc nguồn có thẩm quyền **không sẵn sàng** là điều kiện phải xử lý rõ.

| Lỗi | Đường hiển thị | Đường quyết định |
| --- | --- | --- |
| Redis timeout | Có thể đọc trực tiếp nguồn nếu kiểm soát tải | Vẫn gọi nguồn có thẩm quyền; Redis không phải chứng cứ |
| Nguồn chuẩn timeout | Có thể hiển thị dữ liệu cũ nếu policy cho phép và đánh dấu phù hợp | Không xác nhận thành công chỉ dựa trên bản sao cũ; phản hồi chưa xác định hoặc lỗi theo hợp đồng |
| Replica lag | Có thể tạm chấp nhận trên dashboard | Đọc nguồn đủ mới hoặc dùng lệnh nghiệp vụ tại primary/authority |
| Lock timeout / serialization failure | Thường không liên quan truy vấn hiển thị | Retry có giới hạn nếu an toàn và idempotent, hoặc báo conflict/thử lại |
| Kết quả remote command không rõ do mất phản hồi | Có thể hiển thị trạng thái đang xử lý | Truy vấn kết quả theo idempotency key hoặc cơ chế đối soát; không gửi lệnh mới tùy tiện |

**Fail closed cho quyết định** nghĩa là không cấp phép hoặc xác nhận một thao tác chỉ vì không kiểm tra được điều kiện bắt buộc. Nó không có nghĩa lúc nào cũng phải trả 403. Với lỗi hạ tầng, mã phản hồi như **503**, trạng thái **PENDING** hay phản hồi “chưa xác định, vui lòng kiểm tra trạng thái” có thể đúng ngữ nghĩa hơn tùy API.

Ví dụ: payment provider nhận yêu cầu nhưng response bị timeout. Trạng thái “không nhận được phản hồi” **không chứng minh giao dịch thất bại**. Nếu thực hiện lại không kiểm soát idempotency có thể thu tiền hai lần; hệ thống cần hỏi lại theo ID hoặc đối soát trạng thái.

### Bảo vệ nguồn chuẩn khi bỏ qua cache

Đường quyết định không được biến thành đường truy cập DB vô hạn. Có thể giảm chi phí mà vẫn giữ đúng:

- Thiết kế **chỉ đọc các cột/dòng cần cho quyết định**, index theo key nghiệp vụ và transaction ngắn.
- Dùng **conditional update** để giảm số round trip SELECT rồi UPDATE.
- Hạn chế concurrency, connection pool, timeout và retry có backoff; không tạo retry storm.
- Đặt command ở **service sở hữu dữ liệu** để gom kiểm tra và commit.
- Cache phần **thông tin bất biến/tham khảo** và chỉ xác minh phần thay đổi cần quyết định.

Mục tiêu là tối ưu đường có thẩm quyền, không tự hạ yêu cầu nhất quán chỉ để đạt cache hit rate cao hơn.

## 14. Định lượng đánh đổi độ trễ, độ mới và chi phí

Giả sử một endpoint xem hàng được gọi **2.000 lần/giây**, nhưng có **20 lần/giây** là lệnh xác nhận giữ hàng. Các con số là ví dụ giả định:

- Đọc bản sao từ Caffeine/Redis: khoảng **2–5 ms**.
- Đọc tại database nguồn: khoảng **20 ms** khi không nghẽn.
- Command giữ hàng có điều kiện: khoảng **25 ms** ở trạng thái bình thường.

Nếu toàn bộ 2.000 lượt xem đều đọc trực tiếp database, tải nguồn tăng mạnh so với việc cache trang hiển thị. Nhưng nếu chỉ **20 lượt chốt/giây** đi qua đường quyết định nguyên tử, hệ thống có thể giữ được phần lớn lợi ích của cache mà vẫn bảo vệ bất biến tồn kho.

Không lấy những con số này làm benchmark cho Caffeine, Redis hay database thực tế. Độ trễ phụ thuộc kích thước dữ liệu, tải, chỉ mục, khoảng cách mạng, mức isolation và transaction contention. **p95/p99 tại đường quyết định** có thể tăng vì khóa hoặc hot row ngay cả khi số request ít.

### Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Cache hit rate theo **query path** | Phần traffic hiển thị được phục vụ nhanh tới đâu |
| Source QPS và transaction latency | Đường quyết định tạo tải và chi phí thế nào |
| p95/p99 **decision latency** | Người dùng mất bao lâu để nhận chấp nhận/từ chối |
| Conflict / conditional update rejected | Bao nhiêu quyết định bị từ chối vì trạng thái đã đổi |
| Lock wait, deadlock, serialization retry | Có cạnh tranh gây nghẽn tại nguồn không |
| Replica lag và stale-version read | Có đường quyết định nào còn lấy dữ liệu trễ không |
| Invalidation lag và cache freshness | Bản sao hiển thị hội tụ nhanh tới đâu sau khi ghi |
| Duplicate command / idempotency reuse | Retry có gây thực hiện lặp hoặc trạng thái mập mờ không |
| Vi phạm bất biến và số lần đối soát lệch | Hệ thống có thật sự giữ được tính đúng đắn nghiệp vụ không |

**Hit rate cao không thay thế metric đúng đắn.** Một cache 99% hit nhưng dùng để cấp quyền đã bị thu hồi là thiết kế không đáp ứng yêu cầu, bất kể độ trễ rất thấp.

## 15. Kiểm thử có chủ đích cho quyết định quan trọng

Các bài kiểm thử chỉ đọc rồi ghi tuần tự không đủ. Nên tạo các interleaving có thể tái hiện, sử dụng latch/barrier, fake repository hoặc môi trường tích hợp phù hợp.

### A. Hai người đặt cùng một đơn vị hàng cuối

1. Khởi tạo tồn kho bằng 1.
2. Gửi hai lệnh **reserve(1)** đồng thời, đồng bộ điểm bắt đầu.
3. Xác minh **chỉ một** lệnh được chấp nhận và tồn còn 0.
4. Kiểm tra không có đơn được xác nhận thành công nếu việc reserve bị từ chối.

### B. Dữ liệu cache cũ nhưng quyết định vẫn đúng

1. Cache hiển thị lưu tồn kho 5.
2. Nguồn chuẩn đã xuống còn 2, cố tình chưa invalidation.
3. Gửi yêu cầu giữ 3.
4. Xác minh quyết định ở nguồn **từ chối**, dù trang đang hiển thị 5.

### C. Quyền vừa bị thu hồi

1. Có một bản sao **ALLOW** trong Redis/Caffeine.
2. Thu hồi quyền ở nguồn có thẩm quyền, giữ nguyên cache cũ.
3. Gọi API thực hiện thao tác nhạy cảm; xác minh đường quyết định không dùng ALLOW cũ làm căn cứ.
4. Kiểm tra hành vi khi IAM timeout và khi việc thu hồi diễn ra đồng thời với request.

### D. Replica chậm và failover

1. Primary có version 8, replica còn version 7.
2. Thử endpoint hiển thị và endpoint quyết định.
3. Xác minh đường quyết định đi qua authority có bảo đảm đủ mới và không chấp nhận v7.
4. Mô phỏng nguồn không sẵn sàng; phản hồi không được ngụ ý giao dịch thành công khi chưa biết kết quả.

### E. Request bị gửi lại

1. Gửi lệnh với **idempotency key K** và cho transaction commit.
2. Giả lập mất response khiến client retry cùng K.
3. Xác minh chỉ có **một** reservation/debit, hệ thống trả kết quả đã ghi hoặc trạng thái có thể đối soát.

### F. Race giữa SELECT và UPDATE

1. Cho hai transaction đều đọc cùng snapshot hợp lệ.
2. Điều khiển để cả hai cùng cố ghi.
3. Xác minh điều kiện update, lock hoặc isolation ngăn vi phạm bất biến.
4. Đưa vào trường hợp transaction thất bại/rollback và retry để phát hiện việc tái sử dụng quyết định cũ.

Các kiểm thử cần quan sát **trạng thái nguồn sau cùng**, kết quả bên gọi và những side effect như gửi sự kiện hoặc thu tiền; một HTTP 200 đơn lẻ không đủ chứng minh hệ thống đúng.

## 16. Tình huống thiết kế tổng hợp: checkout có giá và tồn kho biến động

Một hệ thống thương mại có nhiều instance Spring Boot, dùng **Caffeine L1** và **Redis L2**. Trang sản phẩm phải phản hồi nhanh, trong khi checkout cần tính đúng đắn cao. Giả định InventoryService sở hữu tồn kho; PricingService sở hữu các quy tắc giá; OrderService điều phối tạo đơn.

### Luồng xem hàng

1. Client gọi Product API lấy chi tiết sản phẩm và trạng thái tồn gần đúng.
2. Product API tra Caffeine/Redis theo **tenant, productId, locale, phiên bản dữ liệu** và TTL của từng loại.
3. Nếu miss, query path lấy dữ liệu từ read model hoặc nguồn phù hợp rồi nạp cache.
4. Người dùng nhìn thấy dữ liệu hiển thị; giao diện không coi số tồn này là bảo đảm được mua.

### Luồng xác nhận checkout

1. OrderService xác thực khách, tenant, nội dung đơn và **idempotency key**.
2. Gọi PricingService để **chốt giá hoặc nhận quote có hiệu lực** theo chính sách giá được định nghĩa.
3. Gọi InventoryService thực hiện **reserve có điều kiện và ghi bền**, thay vì chỉ GET số tồn từ cache.
4. Lưu trạng thái đơn và điều phối thanh toán theo state machine/saga nếu các service không có một transaction chung. Các bước thất bại phải có chính sách release reservation/compensation.
5. Trả kết quả **CONFIRMED**, **REJECTED** hoặc **PENDING** theo kết quả thực sự đã biết; không suy diễn thành công từ một giá trị cache.
6. Phát sự kiện thay đổi để cache hiển thị được invalidation/làm mới; TTL là lớp dự phòng khi sự kiện bị chậm.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Khách
    participant P as Product API
    participant C as Cache
    participant O as Order Service
    participant PR as Pricing Authority
    participant IV as Inventory Authority
    U->>P: Xem sản phẩm
    P->>C: GET dữ liệu hiển thị
    C-->>P: HIT bản sao
    P-->>U: Giá/tồn tham khảo
    U->>O: Xác nhận đơn + idempotency key
    O->>PR: Chốt giá/quote hợp lệ
    PR-->>O: Giá có thẩm quyền hoặc từ chối
    O->>IV: Reserve số lượng có điều kiện
    IV-->>O: Reservation thành công hoặc thất bại
    O->>O: Ghi/điều phối trạng thái đơn
    O-->>U: Xác nhận, từ chối hoặc đang xử lý
    O-->>C: Sự kiện invalidation khi thay đổi đã có hiệu lực
~~~

Sơ đồ giản lược, chưa biểu diễn đầy đủ thao tác thanh toán, hoàn hàng, hủy đơn hoặc xử lý sự kiện đáng tin cậy. Điều quan trọng là **Product API trả dữ liệu cache để xem**, còn **Pricing/Inventory Authority quyết định** việc giá và hàng được chấp nhận tại checkout.

### Giới hạn cần nói rõ

Đọc trực tiếp PricingService rồi reserve InventoryService không tạo một transaction nguyên tử giữa hai service. Nếu giá, tồn và trạng thái order phải thống nhất theo một hợp đồng rất chặt, hệ thống cần bổ sung quote/reservation có thời hạn, các bước xác nhận hoặc giao thức điều phối thích hợp. “Dùng nguồn chuẩn” là điểm khởi đầu, không phải lời giải hoàn chỉnh cho atomicity đa service.

## 17. Checklist trước khi quyết định dùng hay bỏ cache

Một quyết định cần tính đúng đắn cao nên có bản mô tả ngắn về bất biến và điểm kiểm soát:

| Câu hỏi | Ví dụ câu trả lời cần có |
| --- | --- |
| **Quyết định gì đang được đưa ra?** | Chấp nhận giữ 3 đơn vị hàng cho đơn X |
| **Sai do dữ liệu cũ gây hậu quả gì?** | Bán vượt tồn kho, phải hủy đơn hoặc hoàn tiền |
| **Nguồn có thẩm quyền là ai?** | InventoryService với datastore giao dịch của nó |
| **Bất biến cần giữ là gì?** | Số hàng được giữ không vượt lượng khả dụng |
| **Điểm quyết định nguyên tử ở đâu?** | Conditional UPDATE + reservation trong transaction |
| **Cache được phép dùng ở đâu?** | Trang xem hàng, gợi ý trạng thái sẵn bán |
| **Có rủi ro đọc replica chậm không?** | Đường reserve thực hiện tại authority, không dùng replica eventual |
| **Lỗi nguồn và retry xử lý thế nào?** | Trả trạng thái chưa xác định/đang xử lý, idempotency và đối soát |
| **Làm mới cache sau commit bằng gì?** | Invalidation/sự kiện đáng tin cậy; TTL dự phòng |
| **Kiểm thử và theo dõi bất biến ra sao?** | Concurrency test, conflicts, oversell count, decision p99 |

Một ví dụ hợp đồng thiết kế ở mức kiến trúc:

~~~yaml
# Ví dụ mô tả thiết kế, không phải cấu hình Spring chạy trực tiếp
decision: reserve-inventory
authority: inventory-service
invariant: reserved-quantity-must-not-exceed-available
displayPath:
  cache: [caffeine-L1, redis-L2]
  staleness: explicitly-allowed-for-preview
decisionPath:
  cacheAsAuthority: false
  operation: conditional-reservation-command
  atomicBoundary: inventory-service-transaction
  replicaReadsForDecision: disallowed-without-freshness-guarantee
failureMode: do-not-confirm-if-decision-not-known
retry: idempotency-key-and-bounded-retry
cacheRefresh: invalidate-after-commit
observe:
  - reservation-conflicts
  - violated-invariant-count
  - decision-p99
  - stale-preview-rate
  - invalidation-lag
~~~

## 18. Kết luận thực hành

**Cache là công cụ tối ưu đường truy cập dữ liệu, không phải nguồn bảo đảm cho mọi quyết định nghiệp vụ.** Đọc qua Caffeine, Redis hoặc Spring Cache có thể rất phù hợp để hiển thị, tìm kiếm và gợi ý, miễn là mức độ cũ được nêu rõ và được kiểm soát bằng TTL, invalidation, eviction cùng quan sát vận hành.

Khi cần quyết định có hậu quả cao, hãy **đi qua nguồn có thẩm quyền**, đồng thời đặt bước **kiểm tra và ghi trong một ranh giới nguyên tử hoặc giao thức nghiệp vụ phù hợp**. Đọc trực tiếp một snapshot rồi hành động về sau vẫn có thể gặp TOCTOU; đọc replica hoặc một service có read model trễ vẫn có thể cũ; retry sau timeout vẫn có thể tạo side effect trùng. Các bất biến, mức nhất quán và chính sách lỗi phải được thiết kế rõ.

Thiết kế tốt trong **DATA_CACHING** là **cache phần có thể cũ, xác minh phần phải đúng, ghi kết quả bằng cơ chế chống cạnh tranh, rồi cập nhật bản sao để những lần đọc thường ngày tiếp tục nhanh**. Đo cả p95/p99, tải nguồn và tỷ lệ cache hit, nhưng luôn đặt việc giữ bất biến nghiệp vụ làm tiêu chí quyết định cuối cùng.
