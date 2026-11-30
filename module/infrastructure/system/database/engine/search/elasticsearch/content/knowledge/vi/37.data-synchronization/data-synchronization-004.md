# Thiết kế document ID ổn định và xử lý sự kiện trùng

Khi đồng bộ dữ liệu từ cơ sở dữ liệu, message broker hoặc một dịch vụ khác vào Elasticsearch, cùng một thay đổi có thể được gửi nhiều lần. Consumer có thể gửi lại sau timeout, broker có thể phát lại message chưa được xác nhận, hoặc tiến trình có thể dừng ngay sau khi Elasticsearch đã ghi thành công nhưng trước khi consumer kịp xác nhận message. Đây là hành vi bình thường của hệ thống phân tán.

Muốn pipeline chịu được những lần gửi lại đó, mỗi thực thể cần có một document ID ổn định và mỗi sự kiện cần có cách nhận diện, kiểm tra thứ tự riêng. Hai cơ chế này giải quyết hai vấn đề khác nhau: document ID xác định document đại diện cho thực thể nào; event ID và phiên bản nguồn xác định sự kiện nào đã được xử lý và trạng thái nào mới hơn.

## 1. Phân biệt định danh thực thể và định danh sự kiện

Giả sử hệ thống bán hàng phát ra các sự kiện cập nhật sản phẩm. Một sản phẩm có thể thay đổi tên, giá và trạng thái nhiều lần. Elasticsearch thường lưu một document đại diện cho trạng thái hiện tại của sản phẩm.

| Định danh | Ví dụ | Mục đích |
|---|---|---|
| Business key | `tenant-7` + `product-1007` | Xác định sản phẩm trong miền nghiệp vụ |
| Document ID (`_id`) | `p1_a81...` | Xác định document trong một index Elasticsearch |
| Event ID | `evt-8f21...` | Nhận diện duy nhất một sự kiện phát ra từ nguồn |
| Source version | `42` | Xác định thứ tự trạng thái của sản phẩm |

Không nên dùng một định danh cho tất cả mục đích. Một sản phẩm có thể có hàng trăm event ID theo thời gian nhưng vẫn chỉ có một document ID. Ngược lại, một sự kiện có thể cập nhật nhiều document, vì vậy event ID cũng không nhất thiết là document ID.

Elasticsearch dùng `_id` để định danh document trong một index. `_id` không phải khóa duy nhất trên toàn cluster hoặc trên mọi index. Nếu hai index khác nhau chứa document có cùng `_id`, cả hai document vẫn tồn tại. Khi cần truy vấn hoặc đối soát theo khóa nghiệp vụ, hãy lưu khóa đó thành field có mapping phù hợp, thường là `keyword`, thay vì chỉ dựa vào `_id`.

## 2. Chọn document ID ổn định

Một document ID tốt cần đáp ứng các yêu cầu sau:

- Cùng một thực thể luôn tạo ra cùng một ID qua mọi lần retry, replay và chạy lại batch.
- Hai thực thể khác nhau không vô tình dùng chung ID.
- ID không phụ thuộc vào thuộc tính có thể thay đổi như tên, email, địa chỉ, trạng thái hoặc thời điểm cập nhật.
- ID được tạo nhất quán ở mọi consumer và mọi phiên bản ứng dụng.
- ID có phạm vi rõ ràng khi hệ thống có nhiều tenant, nhiều nguồn dữ liệu hoặc nhiều loại thực thể.

Có ba cách thường dùng.

### Dùng ID do hệ thống nguồn cấp

Nếu cơ sở dữ liệu nguồn đã có khóa chính ổn định, có thể dùng khóa đó trực tiếp hoặc kết hợp thêm namespace. Ví dụ, khóa `1007` chỉ duy nhất trong bảng `products` của một tenant, vì vậy ID logic nên chứa cả loại thực thể và tenant.

```text
product:tenant-7:1007
```

Đây là cách đơn giản và dễ điều tra khi ID nguồn có định dạng an toàn, độ dài phù hợp và không chứa dữ liệu nhạy cảm. Nếu nguồn đã cấp UUID cho thực thể, hãy tạo UUID một lần khi thực thể được tạo và lưu lại ở nguồn. Không tạo UUID mới mỗi lần consumer nhận message.

### Tạo ID từ khóa ghép

Khi khóa chính chỉ duy nhất trong một phạm vi, hãy ghép các thành phần tạo nên danh tính thực thể. Ví dụ:

```text
<entity-type> + <tenant-id> + <source-id> + <business-key>
```

Quy tắc ghép phải tránh nhập nhằng. Ghép bằng dấu phân cách tùy ý có thể tạo ra va chạm logic nếu giá trị thành phần cũng chứa dấu phân cách. Có thể mã hóa riêng từng thành phần trước khi ghép, hoặc dùng định dạng length-prefixed được quy định rõ.

Chuẩn hóa dữ liệu đầu vào cũng phải có quy tắc thống nhất. Unicode có thể biểu diễn cùng một ký tự bằng các chuỗi code point khác nhau; nếu miền nghiệp vụ coi chúng là tương đương, hãy chuẩn hóa trước khi tạo ID. Chỉ chuyển chữ thường khi khóa nghiệp vụ thực sự không phân biệt hoa thường. Không tự ý thay đổi khoảng trắng, dấu hoặc cách viết nếu điều đó làm thay đổi ý nghĩa khóa.

### Băm khóa ghép thành ID ngắn, ổn định

Nếu khóa ghép dài hoặc chứa dữ liệu không phù hợp để đưa vào `_id`, có thể băm biểu diễn chuẩn hóa của khóa. SHA-256 tạo ra kết quả cố định cho cùng đầu vào và có xác suất va chạm thực tế rất thấp. Hãy thêm tiền tố phiên bản để có thể thay đổi quy tắc tạo ID trong tương lai.

Ví dụ Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Objects;

public final class ElasticsearchDocumentIds {
    private ElasticsearchDocumentIds() {}

    private static String encodePart(String value) {
        String normalized = Normalizer.normalize(
            Objects.requireNonNull(value, "ID component"),
            Normalizer.Form.NFC
        );
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(normalized.getBytes(StandardCharsets.UTF_8));
    }

    public static String productId(String tenantId, String productId) {
        if (tenantId == null || tenantId.isBlank()
                || productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Tenant and product IDs are required");
        }

        // Base64 URL không chứa dấu |, nên các thành phần không nhập nhằng.
        String canonicalKey = "product:v1|"
            + encodePart(tenantId) + "|"
            + encodePart(productId);

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonicalKey.getBytes(StandardCharsets.UTF_8));
            return "p1_" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }
}
```

Trong ví dụ này, `tenantId` và `productId` là các thành phần bất biến của danh tính sản phẩm. Tên sản phẩm, giá và `updatedAt` không tham gia tạo ID. Tiền tố `product:v1` nằm trong đầu vào băm để phân biệt loại thực thể và phiên bản quy tắc. Nếu đổi thuật toán hoặc cách chuẩn hóa, cần có kế hoạch di trú ID; đổi quy tắc âm thầm sẽ khiến cùng một thực thể được ghi thành document mới.

Không dùng `Object.hashCode()`, `String.hashCode()` hoặc hash của JSON tùy tiện làm document ID. Các cách đó không phải định dạng định danh bền vững giữa các ngôn ngữ, phiên bản hoặc thay đổi thứ tự field. Nếu băm payload, chỉ một thay đổi về tên, giá hoặc timestamp cũng tạo ID mới, khiến mỗi phiên bản trở thành một document riêng.

## 3. Giữ nhất quán giữa index, routing và tenant

`_id` được kiểm tra duy nhất trong phạm vi shard. Khi không cấu hình custom routing, Elasticsearch tính shard từ ID. Nếu ứng dụng dùng custom routing, cùng một document phải luôn được gửi với cùng giá trị routing trong các thao tác index, get, update và delete.

Ví dụ, nếu dùng `tenant_id` làm routing để gom dữ liệu của tenant vào cùng shard, mọi event của sản phẩm phải gửi cùng `tenant_id` làm routing. Cùng `_id` nhưng routing khác nhau có thể đưa hai lần ghi đến hai shard khác nhau và tạo ra hai document. Vì vậy, routing là một phần của quy tắc định danh vận hành và phải được lưu hoặc tái tạo nhất quán.

Routing theo tenant có thể giúp truy vấn theo tenant hiệu quả hơn, nhưng một tenant rất lớn có thể tạo shard nóng. Chỉ bật custom routing khi có lý do đo đạc rõ ràng; nếu bật, cần kiểm thử phân bố dữ liệu và tải giữa các shard.

Phạm vi index cũng rất quan trọng. Một alias ghi có thể trỏ đến index hiện tại và được chuyển sang index mới khi rollover. Sau rollover, cùng `_id` được ghi vào index mới không tự động thay thế document ở index cũ. Khi truy vấn qua alias đọc bao gồm cả hai index, ứng dụng có thể nhìn thấy hai document của cùng một thực thể.

Với dữ liệu trạng thái hiện tại, hãy chọn chiến lược ghi và di trú để bảo đảm một thực thể chỉ có một bản hiện hành trong phạm vi truy vấn. Với dữ liệu lịch sử hoặc event theo thời gian, việc cùng một khóa xuất hiện ở nhiều index có thể là chủ đích; khi đó cần thêm thời điểm, phiên bản hoặc quy tắc chọn bản mới nhất để phân biệt các bản ghi.

## 4. Chọn thao tác ghi có tính idempotent

Một thao tác idempotent là thao tác có thể thực hiện lại nhiều lần mà kết quả cuối cùng vẫn như nhau. Document ID ổn định giúp Elasticsearch ghi đè đúng document, nhưng bản thân nó chưa bảo đảm toàn bộ xử lý event là idempotent.

### `index`: thay thế toàn bộ trạng thái document

`index` với `_id` xác định sẽ tạo document nếu chưa có và thay thế nội dung document nếu đã có. Đây là lựa chọn phù hợp khi mỗi event mang toàn bộ trạng thái mới nhất của thực thể.

Nếu cùng một payload được gửi lại, kết quả cuối cùng vẫn giống nhau. Tuy nhiên, nếu event cũ đến sau event mới, `index` không tự biết event nào mới hơn và có thể ghi đè trạng thái mới bằng dữ liệu cũ. Cần kết hợp kiểm soát phiên bản nguồn.

### `create`: chỉ tạo khi document chưa tồn tại

`create` chỉ thành công khi `_id` chưa tồn tại trong index đích. Nếu gửi lại thao tác tạo, Elasticsearch trả về xung đột `409`. Cách này phù hợp với dữ liệu chỉ ghi một lần như một số bản ghi sự kiện bất biến. Consumer có thể xem xung đột là bản gửi lại đã tồn tại sau khi xác minh ngữ cảnh phù hợp.

Không nên tự động coi mọi `409` là duplicate hợp lệ. Xung đột cũng có thể cho thấy hai thực thể bị gán cùng ID hoặc hai payload khác nhau đang tranh cùng một khóa.

### `update`: cập nhật một phần document

`update` hữu ích khi event chỉ mang một số field. Các phép gán giá trị cố định, ví dụ đặt `status` thành `PAID`, có thể idempotent nếu cùng event được áp dụng nhiều lần. Ngược lại, script tăng số lượng như `ctx._source.quantity += params.amount` sẽ tăng thêm mỗi lần retry. Nếu phải dùng phép cộng dồn, cần có cơ chế ghi nhận event đã áp dụng hoặc thiết kế phép cập nhật có điều kiện theo phiên bản.

Với event chứa trạng thái đầy đủ, dùng thao tác `index` thường dễ suy luận và đối soát hơn. Với event dạng delta, phải thiết kế rõ thứ tự, event ID và cơ chế chống áp dụng delta hai lần.

## 5. Kiểm soát thứ tự bằng phiên bản từ nguồn

Thời điểm nhận message ở consumer không phản ánh chắc chắn thứ tự thay đổi ở hệ thống nguồn. Một event phát ra trước có thể bị retry lâu hơn và đến sau event mới. Không nên dùng thời gian xử lý tại consumer để quyết định trạng thái nào mới hơn.

Ưu tiên một phiên bản tăng đơn điệu do nguồn cấp cho từng thực thể, chẳng hạn số revision, sequence hoặc version của aggregate. Lưu phiên bản đó trong document để quan sát và đối soát:

```json
{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "last_event_id": "evt-8f21",
  "name": "Bàn phím cơ",
  "price": 1290000,
  "updated_at": "2026-11-29T08:30:00Z"
}
```

Elasticsearch hỗ trợ external versioning. Consumer gửi version từ nguồn trong metadata của thao tác ghi:

```http
PUT /products-write/_doc/p1_a81...?version=42&version_type=external
Content-Type: application/json

{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 42,
  "last_event_id": "evt-8f21",
  "name": "Bàn phím cơ",
  "price": 1290000
}
```

Với `version_type=external`, Elasticsearch chỉ chấp nhận lần ghi có version lớn hơn version đang lưu. Event cũ đến sau sẽ bị từ chối do version conflict, nhờ đó không ghi đè trạng thái mới. Một lần retry cùng version cũng có thể nhận `409`, vì vậy consumer cần phân biệt replay hợp lệ với xung đột dữ liệu thực sự.

`version_type=external_gte` chấp nhận version lớn hơn hoặc bằng version đang lưu. Nó thuận tiện khi cùng một version luôn đại diện cho đúng một payload bất biến: replay có thể ghi lại cùng trạng thái. Chỉ dùng chế độ này khi nguồn bảo đảm điều kiện đó. Nếu hai payload khác nhau có cùng version, lần ghi đến sau có thể thay thế nội dung trước mà không bị phát hiện.

Khi nhận version conflict, có thể đọc document hiện tại và so sánh `source_version` cùng `last_event_id`:

- Version hiện tại lớn hơn event: event đến muộn; có thể đánh dấu đã xử lý nếu chính sách đồng bộ cho phép bỏ qua trạng thái cũ.
- Version bằng nhau và event ID giống nhau: nhiều khả năng là replay của cùng event.
- Version bằng nhau nhưng event ID hoặc payload khác nhau: cần xem là xung đột dữ liệu để điều tra.
- Version hiện tại nhỏ hơn event: cần kiểm tra lại thao tác ghi, routing và index đích vì event mới hơn lẽ ra phải được chấp nhận.

Nếu nguồn không cung cấp version tăng đơn điệu, có thể dùng optimistic concurrency control với `if_seq_no` và `if_primary_term` khi đọc rồi cập nhật document. Cơ chế này ngăn một lần ghi dựa trên trạng thái cũ ghi đè thay đổi mới trong Elasticsearch. Nó không thay thế event ID hoặc version nguồn: consumer vẫn cần logic để quyết định event nào hợp lệ và retry ra sao.

## 6. Chống xử lý trùng bằng event ID

Document ID ổn định bảo vệ việc tạo document trùng cho cùng một thực thể, nhưng không ngăn một event bị thực thi nhiều lần. Ví dụ, hai lần nhận cùng event `OrderPaid` có thể cùng ghi một document đơn hàng nhưng vẫn gửi hai email, trừ tiền hai lần hoặc tăng bộ đếm hai lần.

Mỗi event nên có ID duy nhất, bất biến từ hệ thống phát. Consumer có thể duy trì một inbox hoặc bảng idempotency với khóa duy nhất theo phạm vi consumer:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Khi nhận event, consumer kiểm tra hoặc ghi event ID vào inbox theo cơ chế có ràng buộc unique. Nếu event đã được xử lý, bỏ qua phần xử lý lặp. Nếu chưa, thực hiện công việc và ghi nhận trạng thái hoàn tất theo quy trình phù hợp. Với các thay đổi nằm trong cùng một cơ sở dữ liệu, ghi inbox và cập nhật dữ liệu nghiệp vụ trong cùng transaction giúp tránh trạng thái ghi nhận event nhưng nghiệp vụ chưa được cập nhật, hoặc ngược lại.

Elasticsearch và cơ sở dữ liệu quan hệ không tham gia chung một transaction ACID mặc định. Nếu consumer ghi Elasticsearch rồi mới đánh dấu inbox, tiến trình có thể dừng giữa hai bước. Khi retry, thao tác ghi Elasticsearch phải an toàn khi chạy lại, thường nhờ document ID ổn định và version nguồn. Nếu đánh dấu inbox trước khi ghi Elasticsearch, tiến trình có thể dừng sau khi đánh dấu và làm mất cập nhật. Vì vậy, không được coi hai thao tác độc lập này là một transaction nguyên tử.

Với hệ thống nguồn dùng database, transactional outbox là một mẫu phù hợp: transaction nghiệp vụ đồng thời ghi một bản ghi outbox; publisher hoặc CDC chuyển bản ghi đó đến broker; consumer cập nhật Elasticsearch bằng ID ổn định và version nguồn. Publisher có thể phát lại bản ghi outbox, nên consumer vẫn cần idempotency. Mẫu này bảo đảm thay đổi nghiệp vụ và ý định phát event được lưu cùng transaction ở nguồn.

Không nên chỉ lưu event ID cuối cùng trong document rồi coi đó là cơ chế dedupe đầy đủ. Nếu các event đến sai thứ tự, event ID mới nhất không cho biết mọi event cũ hơn đã được xử lý hay chưa. Một field `last_event_id` hữu ích cho chẩn đoán và nhận diện replay gần nhất, còn việc dedupe lâu dài hoặc chống side effect cần kho lưu event ID có ràng buộc duy nhất và thời hạn lưu phù hợp.

## 7. Xử lý event xóa và nguy cơ document sống lại

Xóa cũng là một thay đổi có thứ tự. Giả sử event version 43 xóa sản phẩm, nhưng event cập nhật version 42 được retry sau đó. Nếu consumer không giữ thông tin về lần xóa, event cũ có thể tạo lại document đã bị xóa.

Một lựa chọn là ghi tombstone thay cho xóa vật lý ngay lập tức:

```json
{
  "tenant_id": "tenant-7",
  "product_id": "product-1007",
  "source_version": 43,
  "last_event_id": "evt-delete-43",
  "is_deleted": true
}
```

Tombstone giữ lại version của lần xóa, giúp consumer từ chối các event cũ hơn. Ứng dụng đọc dữ liệu phải lọc `is_deleted: false`, và quy trình dọn tombstone cần xét thời gian replay tối đa, thời hạn lưu event và khả năng đồng bộ lại toàn bộ dữ liệu.

Nếu dùng thao tác delete vật lý, Elasticsearch có cơ chế lưu dấu xóa trong một khoảng thời gian giới hạn để hỗ trợ kiểm tra version của các lần xóa gần nhau. Dấu này không phải sổ ghi nhận vĩnh viễn. Khi cần chống event cũ làm sống lại document sau thời gian dài, hãy lưu version hoặc tombstone ở một nơi có thời hạn lưu đủ dài, hoặc giữ tombstone trong index cho đến khi chắc chắn không còn event cũ có thể được phát lại.

## 8. Tổ chức mapping và bulk request

Các field phục vụ đối soát nên có kiểu dữ liệu rõ ràng. Ví dụ mapping cho index sản phẩm:

```json
PUT products-v1
{
  "mappings": {
    "properties": {
      "tenant_id":     { "type": "keyword" },
      "product_id":    { "type": "keyword" },
      "source_id":     { "type": "keyword" },
      "source_version":{ "type": "long" },
      "last_event_id": { "type": "keyword" },
      "is_deleted":    { "type": "boolean" },
      "updated_at":    { "type": "date" },
      "name":          { "type": "text", "fields": { "keyword": { "type": "keyword" } } },
      "price":         { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
```

`tenant_id`, `product_id`, `source_id` và `last_event_id` thường dùng để lọc hoặc đối chiếu chính xác nên phù hợp với `keyword`. `source_version` cần kiểu số để so sánh. Field `updated_at` dùng cho quan sát và truy vấn theo thời gian; không nên thay thế version nguồn nếu timestamp không bảo đảm thứ tự duy nhất và đơn điệu.

Bulk API giảm chi phí mạng khi đồng bộ nhiều document. Mỗi thao tác có metadata riêng, vì vậy có thể gửi ID và version cho từng document:

```http
POST /products-write/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"p1_a81...","version":42,"version_type":"external"}}
{"tenant_id":"tenant-7","product_id":"product-1007","source_version":42,"last_event_id":"evt-8f21","name":"Bàn phím cơ","price":1290000}
{"index":{"_id":"p1_b92...","version":18,"version_type":"external"}}
{"tenant_id":"tenant-7","product_id":"product-1008","source_version":18,"last_event_id":"evt-9a32","name":"Chuột không dây","price":450000}
```

Bulk request phải có newline ở cuối body. HTTP response thành công không có nghĩa mọi item đều thành công; consumer phải đọc `errors` và kết quả của từng item. Chỉ retry item lỗi có thể retry, giữ nguyên `_id`, routing, payload và version. Không gửi lại toàn bộ batch một cách mù quáng vì batch có thể chứa item đã thành công và item thất bại do lỗi dữ liệu.

Một luồng xử lý thường có các bước:

1. Nhận event và kiểm tra schema, event ID, business key cùng source version.
2. Xác định index đích, document ID và routing theo quy tắc ổn định.
3. Chuyển event thành document hoặc thao tác cập nhật có tính idempotent.
4. Gửi bulk request và kiểm tra kết quả của từng item.
5. Retry lỗi tạm thời như timeout hoặc quá tải với backoff và giới hạn số lần thử.
6. Phân loại version conflict, lỗi mapping và dữ liệu không hợp lệ; đưa lỗi không thể tự phục hồi vào dead-letter queue để xử lý.
7. Chỉ xác nhận message sau khi kết quả đã được xử lý theo chính sách của consumer.

Nếu timeout xảy ra sau khi Elasticsearch đã ghi nhưng trước khi consumer nhận response, consumer không thể biết chắc thao tác đã hoàn tất hay chưa. Hãy retry cùng document ID và cùng version; đây chính là tình huống mà thiết kế idempotent cần xử lý.

## 9. Theo dõi và đối soát pipeline

Để phát hiện lỗi đồng bộ, nên theo dõi ít nhất các chỉ số sau:

| Chỉ số | Điều cần quan sát |
|---|---|
| Số event nhận, thành công và retry | Phát hiện broker phát lại hoặc consumer gặp sự cố |
| Số version conflict | Phân biệt event cũ, duplicate và xung đột version bất thường |
| Số lỗi bulk theo loại | Phát hiện mapping error, lỗi dữ liệu và quá tải |
| Độ trễ từ nguồn đến Elasticsearch | Đo mức chậm của pipeline |
| Số bản ghi trong dead-letter queue | Theo dõi dữ liệu cần xử lý thủ công |
| Số document theo tenant hoặc nguồn | Phát hiện thiếu hoặc tăng bất thường |

Định kỳ đối chiếu số lượng và tập khóa giữa nguồn với Elasticsearch. Với dữ liệu quan trọng, có thể phân vùng theo tenant hoặc khoảng khóa, sau đó so sánh checksum của các field nghiệp vụ và version. Khi phát hiện lệch, hãy xác định nguyên nhân trước khi chạy lại: thiếu event, sai routing, ghi vào index khác sau rollover, mapping lỗi hay event cũ ghi đè trạng thái mới.

Replay từ một checkpoint cần giữ nguyên quy tắc tạo ID và version. Nếu thay đổi thuật toán ID, mapping hoặc cách chuyển đổi document, hãy xem đó là một lần migration có kế hoạch: tạo index đích, backfill có kiểm soát, kiểm tra số lượng và version, chuyển alias khi đã xác minh, rồi mới dọn dữ liệu cũ theo chính sách lưu trữ.

## 10. Những lỗi thiết kế thường gặp

- **Tạo UUID mới mỗi lần retry:** cùng một thực thể trở thành nhiều document. Hãy cấp ID một lần ở nguồn hoặc tạo ID xác định từ khóa bất biến.
- **Dùng field có thể thay đổi để tạo ID:** đổi tên hoặc email làm phát sinh document mới. Chỉ dùng các thành phần định danh ổn định.
- **Băm toàn bộ payload:** timestamp, thứ tự field hoặc thay đổi nghiệp vụ làm thay đổi ID. Hãy băm business key đã chuẩn hóa.
- **Bỏ tenant hoặc source khỏi khóa ghép:** hai nguồn có cùng ID có thể ghi đè dữ liệu của nhau. Hãy thêm namespace cần thiết.
- **Thay routing giữa các lần ghi:** cùng `_id` có thể nằm trên các shard khác nhau. Hãy cố định routing hoặc bỏ custom routing.
- **Chỉ dùng document ID để chống duplicate event:** ID ổn định không ngăn script cộng dồn hoặc side effect chạy hai lần. Hãy quản lý event ID riêng.
- **Dùng thời gian nhận event để sắp thứ tự:** retry và độ trễ mạng có thể đảo thứ tự. Hãy dùng version hoặc sequence từ nguồn.
- **Coi mọi `409` là replay hợp lệ:** xung đột có thể che giấu ID collision hoặc hai payload khác nhau dùng cùng version. Hãy phân loại theo version và event ID.
- **Không xét index rollover:** cùng ID ở index mới không thay thế document trong index cũ. Hãy thiết kế phạm vi index và chiến lược migration rõ ràng.
- **Retry toàn bộ bulk mà không đọc item response:** lỗi dữ liệu bị lặp vô hạn và làm tăng tải. Hãy retry có chọn lọc, có backoff và dead-letter queue.

## 11. Quy trình thiết kế trước khi triển khai

Trước khi xây consumer, hãy trả lời rõ các câu hỏi sau:

1. Khóa nghiệp vụ nào xác định duy nhất một thực thể? Khóa có cần thêm tenant, loại thực thể hoặc nguồn dữ liệu không?
2. Nguồn cấp ID ổn định hay consumer phải tạo ID xác định? Quy tắc chuẩn hóa và phiên bản thuật toán được quản lý ở đâu?
3. Document nằm trong index nào? Alias có rollover không? Phạm vi duy nhất cần bảo đảm là một index hay nhiều index?
4. Có dùng custom routing không? Mọi thao tác đọc, ghi, cập nhật và xóa có tái tạo đúng routing không?
5. Event có ID duy nhất và source version tăng đơn điệu không? Hai event cùng version có thể mang payload khác nhau không?
6. Consumer dùng `index`, `create`, `update` hay delete? Thao tác đó có an toàn khi retry không?
7. Cách ghi nhận event đã xử lý là gì? Side effect ngoài Elasticsearch được bảo vệ khỏi chạy hai lần ra sao?
8. Xóa được biểu diễn bằng tombstone hay delete vật lý? Hệ thống giữ thông tin chống event cũ sống lại trong bao lâu?
9. Bulk item lỗi được phân loại, retry và đưa vào dead-letter queue như thế nào?
10. Có chỉ số và quy trình đối soát nào để phát hiện document thiếu, trùng hoặc cũ hơn nguồn?

Một thiết kế tốt kết hợp khóa thực thể ổn định, event ID riêng, version có thứ tự, thao tác ghi idempotent và quy trình retry có quan sát. Khi các quy tắc này được dùng nhất quán từ lúc ingest đến lúc replay hoặc migration, pipeline có thể chịu được message trùng, timeout và event đến sai thứ tự mà vẫn duy trì trạng thái Elasticsearch có thể kiểm chứng.
