# Lựa chọn cấu trúc và định dạng tuần tự hóa giá trị

> **Module:** DATA_CACHING · **Chương:** Khóa và giá trị
>
> Cache giúp giảm độ trễ và tải nguồn dữ liệu, nhưng giá trị đưa vào cache phải **đúng nội dung, phù hợp dung lượng, đọc được qua các phiên bản ứng dụng và an toàn khi giải mã**. Bài này tập trung vào câu hỏi: *Nên lưu dữ liệu gì, theo cấu trúc nào, với định dạng tuần tự hóa nào?* Những quyết định này ảnh hưởng trực tiếp đến cache hit, băng thông, bộ nhớ, TTL, eviction, invalidation, chống cache stampede và khả năng vận hành Caffeine, Redis hoặc Spring Cache.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cấu trúc dữ liệu nghiệp vụ**, **cấu trúc giá trị cache** và **định dạng tuần tự hóa**.
2. Chọn giữa giá trị nguyên khối, bản chiếu (projection), đối tượng bất biến, cấu trúc phân mảnh và các kiểu dữ liệu Redis theo đặc điểm truy cập.
3. So sánh JSON, CBOR/MessagePack, Protocol Buffers, Avro và tuần tự hóa riêng của ngôn ngữ về kích thước, hiệu năng, khả năng tương thích và an toàn.
4. Xây dựng hợp đồng dữ liệu có version, TTL và chính sách giải mã lỗi để ứng dụng triển khai cuốn chiếu vẫn hoạt động ổn định.
5. Đo chi phí encode/decode, bộ nhớ, băng thông, độ trễ và mức giảm tải nguồn thay vì chọn định dạng theo cảm tính.

## 2. Phân biệt ba lớp thường bị nhầm

Giả sử API cần hiển thị một thẻ sản phẩm gồm tên, giá tham khảo và ảnh đại diện. Bản ghi nguồn có thể chứa nhiều thuộc tính hơn: nội dung dài, lịch sử sửa đổi, quan hệ với danh mục, dữ liệu quản trị và thông tin nội bộ.

| Lớp | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Mô hình nguồn** | Hệ thống có thẩm quyền lưu dữ liệu như thế nào? | Bảng `product`, `price`, `image`, quan hệ ORM |
| **Giá trị cache** | Một cache hit cần trả đúng những trường nào? | `ProductCardV2(productId, title, amount, currency, imageUrl, updatedAt)` |
| **Định dạng lưu/truyền** | Biến giá trị thành byte hoặc cấu trúc của cache store thế nào? | JSON UTF-8, Protocol Buffers, Redis Hash, hoặc object Java trong Caffeine |

Không nhất thiết, và thường không nên, sao chép toàn bộ entity nguồn vào cache. Cache value là một **hợp đồng đọc** phục vụ mục đích rõ ràng. Cấu trúc nguồn thay đổi vì lưu trữ; giá trị cache thay đổi vì nhu cầu đọc và chính sách tương thích.

```mermaid
flowchart LR
    A["Nguồn dữ liệu có thẩm quyền"] --> B["Truy vấn + ánh xạ sang Cache DTO"]
    B --> C["Giá trị có schema version"]
    C --> D{"Cache provider"}
    D -->|Caffeine| E["Object trong JVM"]
    D -->|Redis| F["Serialize / encode"]
    F --> G["Bytes / String / Hash ở Redis"]
    G --> H["Decode + validate"]
    E --> I["Phục vụ đường đọc"]
    H --> I
```

**Điểm phân biệt:** Caffeine có thể giữ trực tiếp reference tới object Java, nên có những trường hợp không cần serialize mỗi lượt đọc/ghi. Redis là một dịch vụ bên ngoài: dữ liệu đi qua mạng và cần quy ước encoding/serializer phù hợp. Spring Cache là lớp trừu tượng; cách lưu vật lý phụ thuộc `CacheManager`/provider được cấu hình.

## 3. Chọn hình dạng giá trị trước khi chọn định dạng

### 3.1. Lưu giá trị vừa đủ cho ca sử dụng

Giả sử entity có 35 trường, nhưng trang danh sách chỉ hiển thị 6 trường. Lưu một bản chiếu nhỏ thường tốt hơn lưu cả entity:

```java
// Giá trị dành riêng cho cache của thẻ sản phẩm.
public record ProductCardV2(
        int schemaVersion,
        long productId,
        String title,
        String amount,       // Decimal string, không dùng double cho tiền.
        String currency,
        String thumbnailUrl,
        long updatedAtEpochMillis
) {}
```

Lợi ích của DTO/bản chiếu:

- Giảm kích thước mỗi value, lưu được nhiều mục hơn trong cùng giới hạn RAM.
- Giảm dữ liệu phải tuần tự hóa, truyền mạng và giải mã.
- Tránh vô tình cache trường nhạy cảm, quan hệ ORM hoặc đối tượng nội bộ.
- Ổn định cấu trúc phục vụ người đọc dù entity lưu trữ thay đổi.

**Không tự động cắt bớt trường mà bỏ qua yêu cầu nghiệp vụ.** Nếu một API khác cần thêm dữ liệu, hãy dùng DTO phù hợp hoặc một cache riêng có vòng đời rõ ràng. Tránh một DTO “siêu tập hợp” chỉ để mọi màn hình dùng chung nếu phần lớn trường không được dùng.

### 3.2. Nguyên khối hay chia nhỏ?

| Cấu trúc value | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **Nguyên khối** (*whole-object*) | Đọc và cập nhật gần như toàn bộ object cùng nhau | Một trường đổi có thể phải ghi lại cả value |
| **Bản chiếu nhỏ theo màn hình/API** | Từng use case cần bộ trường ổn định, ít | Có thể có nhiều bản sao cùng một dữ liệu ở các cache khác nhau |
| **Phân mảnh theo thành phần** | Các thành phần có tần suất cập nhật hoặc TTL rất khác nhau | Nhiều lần đọc hơn; cần xử lý dữ liệu không đồng bộ giữa các mảnh |
| **Tập hợp có cấu trúc** | Cần thao tác riêng phần tử như thêm/xóa thành viên, xếp hạng | Đòi hỏi thiết kế nhất quán, giới hạn số phần tử và quy trình làm mới |
| **Giá trị tính toán/snapshot** | Tổng hợp đắt tiền, nhiều lượt đọc cùng đầu vào | Phải gắn với kỳ dữ liệu hoặc version để không dùng snapshot quá cũ |

Ví dụ, mô tả sản phẩm và tồn kho thường có mức độ mới yêu cầu rất khác nhau. Không nên buộc chúng vào một value với TTL chung nếu mô tả cần làm mới hàng giờ còn tồn kho trên màn hình cần làm mới thường xuyên. Dù cache tồn kho để hiển thị, **xác nhận đơn hàng vẫn phải kiểm tra và cập nhật tồn kho tại nguồn có thẩm quyền với cơ chế đồng thời phù hợp**.

Ngược lại, chia một thẻ sản phẩm thành mười khóa riêng có thể làm tăng số lần gọi Redis từ một lên mười. Cần tính chi phí round-trip, khó khăn nhất quán khi ghép dữ liệu và khả năng dùng pipeline/batching trước khi quyết định chia nhỏ.

### 3.3. Ưu tiên dữ liệu bất biến tại ranh giới cache

Với cache cục bộ Caffeine, cùng một object có thể được chia sẻ cho nhiều thread. Nếu một request sửa list/map bên trong value rồi request khác đọc lại, dữ liệu cache có thể bị thay đổi mà không có thao tác cập nhật nguồn.

```java
// Không nên đưa trực tiếp entity ORM có trạng thái mutable/lazy vào cache.
@Cacheable("productCards")
public ProductEntity getProduct(long id) { /* ... */ }

// Tốt hơn: dùng bản chiếu không chia sẻ trạng thái mutable.
@Cacheable("productCards")
public ProductCardV2 getProductCard(long id) { /* ... */ }
```

Với dữ liệu tập hợp, dùng immutable copy (ví dụ `List.copyOf(...)` khi phần tử bên trong cũng an toàn) hoặc thiết kế DTO bất biến sâu. `record` chỉ bảo đảm các field không thể gán lại qua accessor, **không** tự biến một `List` chứa phần tử mutable thành bất biến sâu.

Không đưa Hibernate proxy, lazy association hay object gắn với transaction/session vào cache dùng chung. Ngoài vấn đề serialization, truy cập lại có thể gây lỗi lazy loading, vòng tham chiếu hoặc lộ trường nội bộ.

## 4. Redis lưu value bằng cấu trúc gì?

Redis có nhiều kiểu dữ liệu; lựa chọn cấu trúc có ý nghĩa hơn là “Redis chứa JSON”. Mục đích là hỗ trợ thao tác thật sự cần thực hiện, với vòng đời và kích thước giới hạn.

| Kiểu Redis | Ví dụ sử dụng | Thế mạnh | Điều cần cân nhắc |
| --- | --- | --- | --- |
| **String** (binary-safe) | JSON hoặc byte Protobuf của một DTO; số đếm đơn giản | Một key, một value; lấy/ghi toàn bộ thuận tiện; TTL theo key | Muốn đổi một trường thường phải đọc/ghi lại toàn bộ payload; giới hạn kích thước và băng thông |
| **Hash** | Nhiều field của một đối tượng nhỏ | `HGET`/`HSET` truy cập field mà không cần lấy hết object | Giá trị field vẫn cần encode; vòng đời các field và tính nhất quán nhiều field cần cân nhắc |
| **List** | Danh sách có thứ tự, hàng đợi đơn giản | Push/pop ở hai đầu, truy cập dải | Không phải lựa chọn mặc định cho mọi collection; cần giới hạn độ dài |
| **Set** | Tập ID không thứ tự, kiểm tra thành viên | Thêm/xóa/kiểm tra thành viên | Không bảo đảm thứ tự; dữ liệu liên quan có thể cần key bổ sung |
| **Sorted Set** | Bảng xếp hạng, top-N, ưu tiên theo điểm | Sắp xếp theo score, lấy khoảng thứ hạng | Score có giới hạn biểu diễn số thực; yêu cầu cập nhật thứ hạng và loại bỏ phần tử cũ |

Ví dụ lưu nguyên khối bằng String:

```text
SET catalog:card:v2:tenant:42:id:982
    '{"schemaVersion":2,"productId":982,"title":"Sổ tay","amount":"129000","currency":"VND"}'
    EX 120
```

Các dòng trên là **minh họa cú pháp khái niệm**: trong Redis CLI, `SET` và value JSON cần được truyền đúng cách trong một lệnh hoặc qua Redis client. Không copy nguyên ba dòng như một lệnh CLI đã hoàn chỉnh. Nếu dùng `StringRedisTemplate`, có thể ghi JSON thành một Redis String và đặt TTL hai phút trong cùng thao tác `set(key, json, Duration)`.

Nếu ứng dụng cần cập nhật độc lập các field như `title`, `thumbnail` trong Redis Hash, có thể chọn Hash, nhưng lúc đó phải cân nhắc việc độc giả thấy các field ở những thời điểm cập nhật khác nhau. Redis bảo đảm một lệnh đơn là nguyên tử; **nhiều lệnh riêng không tự tạo thành một bản cập nhật nguyên tử cho cả object**. Có thể sử dụng thao tác nguyên tử phù hợp hoặc đóng gói toàn bộ snapshot nếu nghiệp vụ cần tính nhất quán giữa các trường.

**TTL theo key** là quy tắc phổ biến của Redis. Khả năng đặt TTL cho từng field trong Hash phụ thuộc phiên bản và tính năng Redis đang dùng; không được mặc nhiên giả định Hash field có cùng cách hết hạn như key. Việc cập nhật một field cũng không có nghĩa TTL toàn key sẽ tự được gia hạn đúng như mong muốn.

## 5. Chọn định dạng tuần tự hóa

*Serialization* chuyển giá trị thành chuỗi/byte để lưu hoặc truyền; *deserialization* tái tạo giá trị có ý nghĩa cho ứng dụng. Định dạng phù hợp phụ thuộc ngôn ngữ của consumer, mức độ thay đổi schema, kích thước và độ trễ.

| Định dạng | Ưu điểm | Hạn chế / điều kiện sử dụng | Phù hợp |
| --- | --- | --- | --- |
| **JSON (UTF-8)** | Dễ quan sát và debug; phổ biến đa ngôn ngữ; thay đổi field thường linh hoạt | Tên field lặp lại, payload thường lớn hơn binary; parse tốn CPU; cần quy định kiểu số/ngày giờ | DTO vừa và nhỏ, dịch vụ hỗn hợp ngôn ngữ, cần minh bạch vận hành |
| **MessagePack / CBOR** | Biểu diễn nhị phân gọn hơn JSON trong nhiều tập dữ liệu; giữ cấu trúc kiểu dữ liệu | Không đọc trực tiếp bằng mắt; thư viện và quy ước kiểu cần đồng bộ | Payload lớn/nhiều và hệ thống đồng ý một codec rõ ràng |
| **Protocol Buffers** | Schema có định nghĩa; nhị phân gọn; hỗ trợ đa ngôn ngữ; quản lý thay đổi field có quy tắc | Cần quản lý .proto, field number, tương thích schema; khó debug raw bytes | Nhiều service cùng dùng cache/value hoặc quan tâm kích thước/CPU |
| **Avro** | Schema xác định, phù hợp hệ thống dữ liệu và schema evolution | Cần thống nhất cách cung cấp/nhận diện schema; vận hành phức tạp hơn JSON | Pipeline và hệ thống dữ liệu đã có cơ chế quản lý schema |
| **Java native serialization** | Có thể dùng thuận tiện trong một số môi trường Java cũ | Gắn chặt class và phiên bản JVM, nhiều rủi ro tương thích và bảo mật khi giải mã dữ liệu không tin cậy | **Không nên là mặc định** cho Redis/cache chia sẻ |

Không có định dạng nào nhanh hoặc nhỏ nhất trên mọi dữ liệu. Với một DTO rất nhỏ, JSON có thể đủ tốt và lợi thế dễ điều tra lớn hơn vài byte tiết kiệm. Với hàng triệu value lớn, một codec nhị phân ổn định có thể giảm chi phí đáng kể. Kết luận phải dựa trên benchmark **cùng dữ liệu đại diện, cùng môi trường và cùng mức nén**.

### 5.1. JSON: dễ triển khai nhưng phải định nghĩa kiểu dữ liệu

Ví dụ payload:

```json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "title": "Sổ tay",
  "amount": "129000.00",
  "currency": "VND",
  "updatedAtEpochMillis": 1796000000000
}
```

- **Tiền:** dùng `BigDecimal` hoặc decimal string với quy tắc làm tròn; tránh `double` cho số tiền cần độ chính xác thập phân. Quy ước đơn vị (đồng, xu, minor units) phải được ghi rõ.
- **Thời gian:** dùng ISO 8601 có offset/UTC hoặc epoch với đơn vị ghi trong tên field. `1796000000000` phải được hiểu là **mili giây**; nhầm với giây sẽ tạo dữ liệu sai.
- **Số nguyên lớn:** khi có client JavaScript, một số nguyên JSON vượt giới hạn chính xác của IEEE-754 có thể cần đưa về string; không mặc định mọi consumer xử lý được `long` tùy ý.
- **Unicode:** thống nhất UTF-8, quy tắc chuẩn hóa chuỗi nếu cần so sánh/hashing; đừng cắt chuỗi theo byte tùy tiện.
- **Null và field thiếu:** phân biệt “field không tồn tại”, “field tồn tại với null” và “dữ liệu có giá trị rỗng”. Cần định nghĩa hành vi mặc định khi deserialize.

JSON field order thường không quan trọng khi đọc object. Tuy nhiên nếu dùng hash/checksum trên chính bytes của payload, thứ tự field và cách encode số/khoảng trắng sẽ ảnh hưởng kết quả; khi đó cần canonical encoding được đặc tả rõ.

### 5.2. Binary codec và schema evolution

Với Protocol Buffers, hãy giữ số field ổn định và tuân thủ quy tắc thêm/bỏ/đổi kiểu của schema. Ví dụ:

```proto
syntax = "proto3";

message ProductCard {
  int64 product_id = 1;
  string title = 2;
  string amount_decimal = 3;
  string currency = 4;
  int64 updated_at_epoch_millis = 5;
}
```

Giữ nguyên field number khi thay đổi schema; không tái sử dụng field number cũ cho ý nghĩa mới. Thêm field có thể tương thích với nhiều consumer nếu được thiết kế theo đúng quy tắc của Protobuf, nhưng đổi ý nghĩa của field hiện hữu có thể tạo lỗi nghiệp vụ dù parse vẫn thành công. Cần kiểm tra reader cũ trước khi rollout.

Với MessagePack/CBOR, độ gọn nhị phân không tự mang lại một hợp đồng schema ổn định. Nếu ghi map có tên field, cần phiên bản và quy ước xử lý field không biết; nếu ghi array theo vị trí, đổi thứ tự field có thể phá dữ liệu. Việc chọn binary không thay thế quản lý schema.

### 5.3. Không dùng giải mã đối tượng tùy ý

Không deserialize byte không đáng tin bằng cơ chế có thể tạo tùy ý class hoặc thực thi hành vi nguy hiểm. Với JSON, ưu tiên deserialize vào DTO **đã định nghĩa cụ thể**, giới hạn kích thước và độ sâu payload, tránh bật polymorphic default typing tổng quát với dữ liệu không tin cậy. Với Java native serialization, nguy cơ gadget/deserialization là một lý do lớn để không dùng làm mặc định.

Redis nằm trong mạng nội bộ vẫn không phải căn cứ để coi mọi dữ liệu là tin cậy tuyệt đối: cấu hình sai, ghi nhầm key, lỗi vận hành hoặc nhiều dịch vụ cùng truy cập đều có thể tạo payload không hợp lệ.

## 6. Version của key và version của value khác nhau

Xét key:

```text
catalog:card:key-v3:tenant:42:id:982
```

Ở đây `key-v3` là phiên bản **quy tắc đặt key**. Payload có thể có `schemaVersion: 2` — phiên bản **cấu trúc value**. Hai version này cần được quản lý độc lập.

| Thay đổi | Key version | Value schema version |
| --- | --- | --- |
| Bổ sung tenant vào key để cô lập dữ liệu | Thường cần đổi | Có thể giữ nguyên |
| Bổ sung field tùy chọn mà reader cũ có thể bỏ qua | Có thể giữ | Có thể tăng theo chính sách tương thích |
| Đổi đơn vị `amount` từ đồng sang xu nhưng giữ tên field | Có thể cần namespace mới để tách dữ liệu | **Phải coi là đổi ngữ nghĩa**; nên đổi field/schema rõ ràng |
| Đổi từ JSON sang Protobuf | Có thể cần đổi key hoặc codec marker | Cần nhận diện định dạng và kiểm tra khả năng đọc của các phiên bản |
| Chỉ tăng TTL từ 2 lên 5 phút | Không nhất thiết | Không nhất thiết |

Để triển khai cuốn chiếu nhiều instance:

1. Xác định phiên bản ứng dụng cũ và mới **cùng tồn tại bao lâu**.
2. Chọn chiến lược reader: reader mới đọc được payload cũ, hoặc chuyển namespace và chấp nhận cache miss để tái nạp.
3. Chọn thời điểm writer bắt đầu tạo payload mới. Không để writer mới ghi định dạng reader cũ không đọc được vào namespace dùng chung.
4. Giới hạn TTL của payload cũ và có kế hoạch dọn dẹp namespace cũ; theo dõi hit/miss và lỗi decode khi triển khai.

**Không chỉ dựa vào tên class Java** làm schema lâu dài cho cache phân tán. Đổi tên package, class hoặc triển khai hai phiên bản cùng lúc có thể khiến payload cũ không đọc được.

## 7. Minh họa Spring + Redis: cache một DTO JSON có hợp đồng rõ

Ví dụ sau minh họa ranh giới giữa DTO, JSON và Redis. Value cache có version cùng các trường cần thiết cho màn hình; source vẫn là nơi có dữ liệu đúng.

```java
// ProductCardPayloadV2.java
public record ProductCardPayloadV2(
        int schemaVersion,
        long tenantId,
        long productId,
        String title,
        String amount,
        String currency,
        long updatedAtEpochMillis
) {}
```

Giả sử đã có `ProductCardSource` với method `load(long tenantId, long productId)` trả `ProductCardPayloadV2`. Một lớp lưu/đọc Redis String có thể được xây dựng như sau:

```java
// ProductCardCache.java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCardCache {
    private static final int SCHEMA = 2;
    private static final Duration TTL = Duration.ofMinutes(2);

    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final ProductCardSource source;

    public ProductCardCache(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            ProductCardSource source
    ) {
        this.redis = redis;
        this.mapper = mapper;
        this.source = source;
    }

    public ProductCardPayloadV2 get(long tenantId, long productId)
            throws JsonProcessingException {
        // tenantId phải lấy từ ngữ cảnh đã xác thực và được kiểm tra quyền.
        String key = "catalog:card:key-v3:tenant:"
                + tenantId + ":id:" + productId;

        String json = redis.opsForValue().get(key);
        if (json != null) {
            try {
                ProductCardPayloadV2 cached =
                        mapper.readValue(json, ProductCardPayloadV2.class);
                if (cached.schemaVersion() == SCHEMA
                        && cached.tenantId() == tenantId
                        && cached.productId() == productId) {
                    return cached;
                }
            } catch (JsonProcessingException badPayload) {
                // Ghi metric decode_error; coi là miss và nạp lại nguồn.
            }
        }

        ProductCardPayloadV2 fresh = source.load(tenantId, productId);
        if (fresh.schemaVersion() != SCHEMA
                || fresh.tenantId() != tenantId
                || fresh.productId() != productId) {
            throw new IllegalStateException("Invalid source projection");
        }
        redis.opsForValue().set(key, mapper.writeValueAsString(fresh), TTL);
        return fresh;
    }
}
```

Đây là ví dụ kiến trúc, chưa phải triển khai production hoàn chỉnh. Các điểm cần hoàn thiện:

- Kiểm tra **authorization** trước khi đọc/trả kết quả; ở đây chỉ minh họa kiểm tra scope được encode trong value.
- Bắt và đo lỗi kết nối Redis, timeout, deserialize sai; quyết định fallback sang source hoặc trả lỗi theo tính chất nghiệp vụ. Không để payload lỗi gây vòng lặp không kiểm soát.
- Xử lý các request đồng thời miss một key nóng (single-flight hoặc cơ chế phù hợp) để tránh cache stampede.
- Đặt timeout, TTL, maximum memory/eviction trên hệ thống Redis theo yêu cầu vận hành; không cache mọi lỗi hoặc mọi response null một cách mặc định.
- Xác định **invalidation sau commit** khi thông tin sản phẩm đổi; TTL 2 phút là ví dụ, không phải giá trị áp dụng chung.
- Cân nhắc race: một request cũ có thể ghi snapshot cũ sau khi request khác vừa invalidation. Với yêu cầu độ mới chặt, dùng revision/version nguồn hoặc cơ chế cập nhật có kiểm soát.

Với Spring Cache, có thể trả DTO trực tiếp từ method `@Cacheable` và cấu hình `RedisCacheManager` dùng serializer JSON cho value. Điều quan trọng là **chọn serializer tường minh và kiểm soát tương thích**, không mặc định mọi `CacheManager` đều lưu JSON hoặc có cùng cách encode. Với Caffeine, trả DTO bất biến thường phù hợp và không cần serialize từng lượt, nhưng phải chú ý cùng object có thể được nhiều thread dùng chung.

## 8. Nén payload: khi nào đáng thử?

Nén có thể giảm dung lượng Redis và số byte truyền qua mạng, nhưng tăng CPU để nén/giải nén, cấp phát bộ nhớ và có thể tăng độ trễ p95/p99.

Ví dụ giả định với một value 40 KiB:

```text
JSON gốc:        40 KiB
Sau nén:         12 KiB
Tiết kiệm bytes: 28 KiB
Chi phí thêm:    compress + decompress + header/codec
```

Kết quả thực tế phụ thuộc nội dung, codec, mức nén, CPU, mạng và kích thước value. Một JSON 200 byte có thể **to hơn** sau nén vì header và metadata.

Nếu cần nén:

1. Benchmark riêng theo nhóm kích thước và loại payload; thiết lập ngưỡng nén dựa trên số đo.
2. Gắn **codec identifier/version** vào envelope để reader biết phải giải mã thế nào.
3. Đặt giới hạn kích thước giải nén và độ sâu cấu trúc để tránh payload gây cạn tài nguyên.
4. Theo dõi thời gian encode/decode và CPU, không chỉ dung lượng Redis.
5. Kiểm tra tương thích khi deploy cuốn chiếu: reader cũ có đọc được envelope mới không?

Nén không giải quyết value chứa dư trường, cardinality quá cao hay TTL/invalidation thiết kế sai. Hãy tối ưu cấu trúc trước.

## 9. Kích thước value, bộ nhớ và vòng đời

Một ước lượng bộ nhớ thô:

```text
RAM payload ≈ số mục đang lưu × kích thước payload trung bình
RAM thực tế > RAM payload
```

Ví dụ 200.000 key × 6 KiB/value ≈ **1,14 GiB chỉ tính payload** (200.000 × 6.144 byte ≈ 1,23 GB theo hệ thập phân). Redis còn tốn bộ nhớ cho key, cấu trúc nội bộ, allocator, bảng băm, fragmentation và các cơ chế vận hành khác. Caffeine còn có overhead object và GC của JVM. Các số đo từ payload đơn thuần **không phải** phép đo RAM thực.

Những quy tắc thực tế:

- Không cache object hoặc collection không giới hạn kích thước; đặt ngưỡng cho số phần tử và byte.
- Đặt TTL tương ứng với độ mới nghiệp vụ; giữ lâu hơn có thể tăng hit nhưng cũng giữ bản cũ và chiếm RAM lâu hơn.
- Chọn eviction policy theo access pattern và kiểm tra khi cache đầy; eviction thường xuyên có thể làm nguồn bị truy vấn lặp lại.
- Với giá trị quá lớn, cân nhắc cache dữ liệu tổng hợp nhỏ hoặc danh sách ID rồi đọc chi tiết theo batch, **nếu** số round-trip và sự nhất quán được kiểm soát.
- Thử cold start, khi cache mất dữ liệu hoặc khi nhiều key hết hạn cùng lúc; đọc nguồn phải chịu được số lượng miss tăng đột biến.

### Đối tượng thay đổi thường xuyên

Không nên đóng gói dữ liệu ổn định và biến động rất nhanh trong cùng một value rồi đặt TTL dài chỉ vì phần ổn định có nhiều hit. Ví dụ `ProductDescription` đổi hiếm, trong khi `StockDisplay` đổi nhiều; việc tách cache theo vòng đời có thể giảm nguy cơ stale. Tuy nhiên, **giá/stock dùng để quyết định thanh toán** vẫn phải kiểm chứng tại nguồn có thẩm quyền và dùng thao tác đồng thời thích hợp.

## 10. Null, không tìm thấy và dữ liệu lỗi

Các trạng thái sau khác nhau:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **Cache miss** | Chưa có key hoặc key đã hết hạn/evicted | Đọc nguồn và cân nhắc nạp lại |
| **Có key, value hợp lệ** | Đã có snapshot dùng được theo hợp đồng | Trả về khi scope, schema và độ mới phù hợp |
| **Không tìm thấy ở nguồn** | Đối tượng thực sự chưa tồn tại tại thời điểm đọc | Có thể negative-cache ngắn hạn nếu nghiệp vụ cho phép |
| **Không được phép xem** | Đối tượng có thể tồn tại nhưng caller không có quyền | Không nhập nhằng với “không tồn tại”; không tái sử dụng giữa quyền khác nhau |
| **Payload không đọc được/sai schema** | Lỗi serializer, deploy, ghi nhầm key hoặc dữ liệu hỏng | Ghi metric, tránh sử dụng payload, nạp lại nguồn hoặc xử lý có kiểm soát |
| **Nguồn timeout/lỗi 500** | Không biết chắc dữ liệu nghiệp vụ có tồn tại không | Không mặc định cache thành null/404 |

Nếu cache giá trị null, phải biết provider đang biểu diễn null ra sao; trong Spring Cache và Redis các cấu hình cho phép/lược bỏ null có thể khác nhau. Một *sentinel* “not-found” nên có loại trạng thái rõ ràng, TTL ngắn và key đúng phạm vi truy cập. Tránh cache kết quả 403 thành 404 có thể dùng chung.

Value lỗi cần được xử lý an toàn. Với schema không tương thích, coi là miss và đọc nguồn thường hợp lý, nhưng nếu tất cả instance liên tục decode lỗi cùng một key nóng, cần cơ chế xóa key lỗi hoặc ngăn retry dồn dập. Không deserialize không kiểm soát chỉ để “cố đọc cho được”.

## 11. Đo hiệu quả toàn tuyến

Chi phí của một cache hit phân tán không chỉ là thời gian Redis đọc bytes:

```text
L_hit ≈ network round-trip
      + lookup
      + transfer(value)
      + deserialize/decompress
      + xử lý sau khi đọc

L_miss ≈ cache lookup
       + truy vấn/tính từ nguồn
       + serialize/compress
       + cache write
       + overhead khác
```

Ví dụ nguồn chỉ cần 3 ms nhưng việc đọc Redis + truyền value lớn + giải mã cần 5 ms thì hit có thể chậm hơn đọc trực tiếp. Cần kiểm tra thêm tải nguồn, độ ổn định và hiệu quả dưới lưu lượng lớn trước khi kết luận. Với Caffeine, chi phí network có thể bằng 0 nhưng kích thước object ảnh hưởng đến heap, GC và chính sách eviction.

| Nhóm đo | Chỉ số nên thu thập | Điều cần học từ số đo |
| --- | --- | --- |
| Payload | Kích thước p50/p95/p99, tổng byte theo cache name, tỷ lệ nén | Định dạng/cấu trúc có làm quá nhiều dữ liệu bị lặp lại không? |
| CPU | Thời gian serialize/deserialize, GC, allocation rate | Codec có tạo nút thắt khi lưu lượng lớn không? |
| Độ trễ | p50/p95/p99 end-to-end của hit/miss, thời gian Redis | Cache có cải thiện trải nghiệm, kể cả đuôi chậm không? |
| Bộ nhớ | Redis used memory, fragmentation, số key/eviction; JVM heap cho Caffeine | Dung lượng có phù hợp với giới hạn vận hành không? |
| Tái sử dụng | Hit rate, miss rate, key cardinality, hot key | Giá trị có được tái sử dụng đủ nhiều để có lợi không? |
| Độ đúng | Decode error, schema mismatch, dữ liệu stale vượt ngưỡng | Rollout, serializer và invalidation có hoạt động đúng không? |
| Bảo vệ nguồn | QPS, CPU, độ trễ và lỗi DB/API gốc | Cache có giảm tải thực tế hay chỉ chuyển tải sang chỗ khác? |

### Một bài benchmark tối thiểu

1. Lấy ba nhóm value đại diện: nhỏ (vài trăm byte), vừa (vài KiB), lớn (hàng chục KiB); dữ liệu có kiểu và giá trị gần với production.
2. Với mỗi nhóm, đo JSON và một codec thay thế (nếu có lý do cần thay): kích thước bytes, thời gian encode/decode, allocation, khả năng đọc qua phiên bản cũ/mới.
3. Thử với Caffeine và/hoặc Redis theo kiến trúc dự kiến; đo hit, miss, cold start và tải cao.
4. Kiểm tra cập nhật nguồn, xóa key, hết TTL, eviction, lỗi payload và mất kết nối Redis.
5. Chỉ chọn phương án khi lợi ích về độ trễ/tải nguồn đủ lớn so với RAM, CPU, băng thông và phức tạp vận hành.

Không dùng một lần đo local với dữ liệu giả quá đơn giản làm bằng chứng cuối cùng; kết quả phải được tái kiểm tra với phân bố key, độ lớn value và concurrency đại diện.

## 12. Tình huống áp dụng

### Tình huống A — Caffeine cho cấu hình tra cứu nội bộ

Ứng dụng Java đọc bảng mã trạng thái nhỏ, ít đổi, nhiều thread truy cập. Đề xuất: cache một `Map`/DTO bất biến với TTL hoặc invalidation khi cập nhật; đặt maximum size; đo hit rate, RAM và GC. Không cần ép object sang JSON cho mỗi lượt đọc nếu không có nhu cầu chia sẻ giữa instance.

### Tình huống B — Redis cho thẻ sản phẩm đa instance

Nhiều instance Spring cùng trả một thẻ sản phẩm gồm ID, tên, giá tham khảo và ảnh. Đề xuất: DTO nhỏ có `schemaVersion`, key tách tenant và locale nếu có, Redis String JSON hoặc một codec binary đã được benchmark; TTL hữu hạn và invalidation sau khi cập nhật nguồn. Nếu giá cần xác nhận thanh toán, kiểm tra lại qua đường nghiệp vụ chính thức. Đo kích thước value, thời gian parse, băng thông và khả năng đọc khi deploy cuốn chiếu.

### Tình huống C — Bảng xếp hạng cập nhật liên tục

API lấy top 100 từ nhiều nghìn mục, score thay đổi thường xuyên. Đề xuất: cân nhắc Redis Sorted Set nếu cần cập nhật và đọc thứ hạng trực tiếp, thay vì serialize lại cả danh sách JSON lớn sau mỗi thay đổi. Kiểm tra tính phù hợp của loại score, quy tắc hòa điểm, giới hạn số phần tử, TTL và cơ chế đồng bộ với nguồn có thẩm quyền. Nếu cập nhật cực thường xuyên hoặc cần giao dịch chặt chẽ, đánh giá thêm kiến trúc dữ liệu phù hợp trước khi dùng Redis làm nơi lưu duy nhất.

### Tình huống D — Cache toàn bộ entity ORM

Một nhóm lưu object `OrderEntity` chứa quan hệ lazy, thông tin thanh toán và nhiều trường nội bộ bằng Java native serialization vào Redis. Sau deploy, lỗi decode tăng và phát hiện trường nhạy cảm trong cache. Đề xuất: dừng cách lưu entity trực tiếp; xác định dữ liệu thực sự cần cho view; tạo DTO giới hạn trường, serializer an toàn, schema version và namespace mới; thiết lập TTL/xóa dữ liệu cũ theo chính sách phù hợp. Kiểm tra chặt quyền truy cập và không dùng cache làm nguồn quyết định giao dịch.

## 13. Checklist trước khi chọn value/serializer

- [ ] Cache value được định nghĩa từ **use case đọc**, không sao chép entity nguồn vô điều kiện.
- [ ] Đã cân nhắc nguyên khối, projection, chia nhỏ hoặc cấu trúc Redis theo thao tác truy cập.
- [ ] Đã xác định kích thước value, số lượng key, tần suất thay đổi và yêu cầu độ mới.
- [ ] Đã thống nhất cách biểu diễn tiền, thời gian, số lớn, chuỗi Unicode, null và trạng thái không tìm thấy.
- [ ] Đã chọn định dạng theo consumer, benchmark và yêu cầu tương thích; có lý do rõ ràng nếu dùng binary/nén.
- [ ] DTO/cache value có version và quy trình triển khai cuốn chiếu; không buộc vào tên class ngôn ngữ.
- [ ] Đã kiểm soát deserialization và loại bỏ dữ liệu nhạy cảm không cần thiết.
- [ ] Đã phân tách cache key theo tenant/ngữ cảnh và kiểm tra quyền trước khi trả value.
- [ ] Đã có TTL, eviction, invalidation, xử lý cache miss, decode lỗi, cold start và stampede.
- [ ] Đã đo kích thước, CPU encode/decode, RAM, p95/p99, hit rate và tải nguồn.

**Ghi nhớ:** Cấu trúc cache value quyết định *lưu những gì*; serializer quyết định *biểu diễn và trao đổi chúng như thế nào*. Một thiết kế tốt giữ payload đủ nhỏ để truy cập nhanh, đủ rõ để thay đổi an toàn, và đủ kiểm soát để dữ liệu cũ hoặc lỗi không làm sai nghiệp vụ.
