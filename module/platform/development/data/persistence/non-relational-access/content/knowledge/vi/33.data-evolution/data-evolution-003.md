# Thay đổi khóa, tách collection hoặc chuyển dữ liệu sang phân vùng mới

Một ứng dụng Java có thể bắt đầu với collection `orders` dùng `orderId` làm khóa, sau đó chuyển thành dịch vụ đa khách hàng cần khóa `(tenantId, orderId)`. Khi dữ liệu tăng lên, một tài liệu lớn có thể cần tách thành các collection chuyên trách, hoặc các bản ghi phải được phân bố lại để tránh partition quá nóng. Những thay đổi này ảnh hưởng đến cách truy cập, tính duy nhất, thứ tự cập nhật và đường khôi phục dữ liệu.

Trong các hệ NoSQL như MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), **đổi mô hình khóa hoặc vị trí lưu dữ liệu thường là một cuộc di chuyển dữ liệu thực sự**. Dù tên trường hay collection được đổi rất nhanh, dữ liệu hiện có và các phiên bản ứng dụng đang chạy vẫn phải tiếp tục đọc/ghi đúng. Mục tiêu là thực hiện quá trình tiến hóa an toàn, đo được tiến độ, có điểm chuyển đổi rõ ràng và có phương án phục hồi.

## 1. Ba dạng thay đổi cần phân biệt

| Thay đổi | Trước → sau | Lý do | Rủi ro chủ yếu |
| --- | --- | --- | --- |
| **Đổi khóa định danh** | `_id = orderId` → `_id = tenantId + orderId` | Đa tenant, hợp nhất hệ thống, thay quy tắc định danh | Trùng khóa, tham chiếu cũ mất hiệu lực, sự kiện cập nhật sai bản ghi |
| **Tách collection / mô hình dữ liệu** | `profiles` chứa cả thông tin cá nhân và tùy chọn → `profiles` + `preferences` | Giảm kích thước tài liệu, phân quyền, nhịp cập nhật khác nhau | Dữ liệu giữa các phần không đồng bộ, truy vấn cũ bị thiếu trường |
| **Đổi khóa phân vùng hoặc phân bố lại** | Cassandra partition theo `tenantId` → `(tenantId, monthBucket)` | Tránh partition quá lớn/hot, phục vụ cách truy vấn mới | Bản ghi cũ và mới nằm ở hai vị trí, sai thứ tự ghi, bỏ sót dữ liệu khi quét |

Phải phân biệt **đổi khóa logic** với **di chuyển vật lý do hệ cơ sở dữ liệu điều phối**. Chẳng hạn, thêm node để Cassandra tự phân bố lại token range hay dùng chức năng resharding được MongoDB hỗ trợ là những thao tác topology cụ thể. Chuyển `tenantId` sang `(tenantId, monthBucket)` là đổi *mô hình khóa của ứng dụng*, đòi hỏi thiết kế dữ liệu và truy vấn mới. Không dùng hai khái niệm này thay thế cho nhau.

Đối với dịch vụ Java, mọi nơi phụ thuộc khóa phải được rà soát: entity, repository, cache, event payload, API, URL, phân quyền tenant, key của message broker, chỉ mục, các batch job, báo cáo và tiến trình phục hồi.

## 2. Xác định các bất biến trước khi di chuyển

Đừng bắt đầu bằng câu lệnh copy. Trước hết, hãy mô tả những điều phải đúng ở mọi trạng thái của hệ thống:

1. **Tính duy nhất:** một thực thể nghiệp vụ chỉ có một định danh chuẩn trong không gian khóa mới. Ví dụ, `(tenantId, orderId)` là duy nhất dù hai tenant được phép cùng dùng `orderId`.
2. **Bảo toàn dữ liệu:** mọi đối tượng đang hoạt động tại mốc chuyển phải tìm được trong cấu trúc mới, kể cả bản ghi tạo/cập nhật/xóa trong khi backfill chạy.
3. **Không đảo ngược phiên bản:** sự kiện cũ không được ghi đè lên giá trị mới hơn; xóa cũ không được làm sống lại bản ghi.
4. **Đúng hợp đồng truy cập:** API Java trả đúng kết quả và kiểm tra tenant; truy vấn đọc không phụ thuộc cách lưu cũ.
5. **Khả năng chuyển tiếp/khôi phục:** có thể xác định đang ở pha nào, thành phần nào giữ vai trò nguồn chuẩn (*source of truth*), và cần phát lại phần thay đổi nào.
6. **Đúng giới hạn vận hành:** tốc độ backfill không làm hỏng SLO, không gây hết tài nguyên, quá tải write amplification hoặc làm tăng độ trễ quá mức.

Ví dụ đổi từ `orderId` sang khóa gồm tenant:

| Đối tượng | Khóa cũ | Khóa mới | Hợp đồng bắt buộc |
| --- | --- | --- | --- |
| Đơn hàng | `ORD-42` | `(shop-a, ORD-42)` | Không nhập nhằng với `(shop-b, ORD-42)` |
| Cache Redis | `order:ORD-42` | `order:v2:shop-a:ORD-42` | Cache cũ không được trả nhầm dữ liệu khác tenant |
| Event | `orderId` | `tenantId`, `orderId`, `revision` | Consumer có thể định tuyến và bỏ qua bản cập nhật quá cũ |
| Endpoint Java | `GET /orders/{id}` | `GET /tenants/{tenant}/orders/{id}` | Quyền truy cập theo tenant phải được kiểm tra phía server |

Nếu dữ liệu cũ thiếu `tenantId`, cần quy tắc xác định tenant và hàng đợi xử lý ngoại lệ. **Không được tự điền tenant mặc định** khi không thể chứng minh nó đúng.

## 3. Khảo sát dữ liệu và thiết kế mô hình đích

Một bản thiết kế migration tốt có ba thành phần:

- **Bản đồ ánh xạ:** cách biến đổi mỗi record cũ thành record mới, gồm default có căn cứ, chuẩn hóa khóa, kiểu dữ liệu, cấu trúc tham chiếu và quy tắc xử lý record không hợp lệ.
- **Phương án đọc/ghi:** nơi ứng dụng tiếp nhận cập nhật trong từng pha; cơ chế lan truyền thay đổi sang cấu trúc mới; cách tránh đọc thiếu hoặc đọc nhầm.
- **Bằng chứng hoàn tất:** chỉ số độ phủ, kiểm tra bất biến, offset/điểm nước (*watermark*), quy tắc cutover và điều kiện xóa cấu trúc cũ.

Khảo sát trước về số bản ghi, kích thước, số tenant, tỷ lệ khóa null, trùng lặp, skew, TTL, lưu lượng update/delete, chỉ mục, giới hạn batch và đường truy vấn. Ví dụ, nếu 70% dữ liệu thuộc một tenant, phân vùng theo mỗi `tenantId` có thể tiếp tục tạo một partition nóng dù đã đổi từ khóa đơn sang khóa ghép.

### Chuẩn hóa khóa và phát hiện va chạm

Cách ghép `tenant + ":" + orderId` chỉ an toàn nếu quy tắc escape/encoding được xác định. Với hai chuỗi chưa chuẩn hóa, `a:b + c` và `a + b:c` có thể sinh cùng kết quả. Hãy dùng kiểu khóa ghép thực của database khi có thể; nếu cần chuỗi khóa cho cache, encode từng thành phần.

Ví dụ Java dùng Base64 URL-safe để giữ ranh giới từng phần:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class OrderKeys {
    private static String component(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing key component");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }

    public static String cacheKey(String tenantId, String orderId) {
        return "order:v2:" + component(tenantId) + ":" + component(orderId);
    }
}
~~~

Mã này tạo chuỗi biểu diễn không nhập nhằng cho các thành phần đã nhận, nhưng **không tự xử lý** quy tắc nghiệp vụ như phân biệt chữ hoa/thường, Unicode normalization hoặc alias tenant. Những quy tắc đó phải được thống nhất trước khi backfill. Nếu mã hiện hành đã có một chiến lược encoding an toàn, cần duy trì tính tương thích của nó.

## 4. Quy trình online migration: mở rộng → đồng bộ → chuyển → thu gọn

Đối với hệ đang phục vụ lưu lượng thật, mô hình `expand–migrate–contract` giúp phiên bản ứng dụng cũ và mới cùng tồn tại trong giai đoạn chuyển đổi:

~~~mermaid
flowchart TD
    A[1. Mở rộng: tạo cấu trúc và chỉ mục mới] --> B[2. Thu thay đổi: outbox hoặc CDC]
    B --> C[3. Backfill dữ liệu lịch sử theo checkpoint]
    C --> D[4. Bắt kịp thay đổi và đối soát]
    D --> E{Đạt các điều kiện cutover?}
    E -- Không --> F[Tiếp tục replay / sửa sai lệch]
    F --> D
    E -- Có --> G[5. Chuyển đọc, rồi chuyển nguồn ghi]
    G --> H[6. Theo dõi và giữ cửa sổ rollback]
    H --> I[7. Thu hồi đường cũ sau khi hết phụ thuộc]
~~~

### Pha 1 — Expand: chuẩn bị trước khi copy

Tạo collection/table/index/schema mới, cập nhật code chấp nhận cả hai định dạng và phát hành các phiên bản tương thích. Đường đọc cũ vẫn hoạt động. Với dữ liệu đa tenant, kiểm soát truy cập mới phải sẵn sàng trước khi mở endpoint mới.

Xác lập một **nguồn chuẩn duy nhất** trong từng giai đoạn. Chẳng hạn, khi MongoDB `orders_v1` vẫn là nguồn chuẩn, cập nhật từ người dùng ghi vào `orders_v1` và sự kiện thay đổi; `orders_v2` là bản sao có thể tái dựng. Hai bên không nên tự nhận cập nhật nghiệp vụ độc lập mà thiếu cơ chế giải quyết xung đột.

### Pha 2 — Thu thay đổi đồng thời

Backfill có thể mất nhiều giờ. Nếu chỉ copy lúc 09:00 và kết thúc lúc 11:00, tất cả thay đổi 09:00–11:00 có thể bị mất trong bản đích. Cần **ghi nhận thay đổi từ trước hoặc tại mốc bắt đầu snapshot** và có chiến lược xử lý chồng lấp giữa backfill với luồng thay đổi.

Các cách phổ biến:

- **Transactional outbox:** cập nhật dữ liệu nguồn và ghi event vào outbox trong **cùng giao dịch hỗ trợ bởi database**. Worker chuyển event sang hệ đích; thao tác lặp lại phải idempotent.
- **Change Data Capture (CDC):** đọc thay đổi từ oplog/change stream/log được hỗ trợ, lưu checkpoint và theo dõi nguy cơ log hết thời gian lưu trước khi backfill xong.
- **Application dual write:** ghi đồng thời vào hai nơi; đơn giản để thử nhưng có thể thành công ở nguồn và lỗi ở đích. Nếu dùng, cần cơ chế retry bền vững, đối soát và mô tả rõ bên nào là nguồn chuẩn.

Cặp thao tác cập nhật nguồn và publish trực tiếp sang broker thường **không nguyên tử**. Nếu process crash giữa hai lệnh sẽ mất sự kiện. Outbox trong giao dịch nguồn giảm khoảng trống này, còn việc chuyển event và xác nhận offset thường là *at-least-once*: worker cần xử lý trùng.

### Pha 3 — Backfill có checkpoint

Quét theo khóa ổn định, dùng phân trang theo cursor/range và giới hạn tốc độ; chia work unit nhỏ để có thể retry. Tránh dùng offset pagination trên một tập đang liên tục thêm/xóa vì vị trí bản ghi sẽ dịch chuyển; đừng dùng một transaction/snapshot giữ mở quá lâu nếu nó gây áp lực retention.

Mỗi work unit nên lưu `lastProcessedKey`, thông tin mốc snapshot, số bản ghi đã xử lý, số thất bại và phiên bản chương trình. Khi retry, cùng một record được áp dụng lại phải cho cùng kết quả. Lỗi cấu trúc hoặc dữ liệu không khớp cần ghi vào danh sách đối soát có thể xử lý lại, không được âm thầm bỏ qua.

### Pha 4 — Bắt kịp và đối soát

Replay log/outbox tới watermark được chọn, theo dõi độ trễ giữa nguồn và đích. Do thứ tự backfill và event có thể đảo, việc ghi đích phải dựa trên **phiên bản có thứ tự theo từng thực thể**, không dựa vào “job chạy sau thì mới hơn”. Sau đó so sánh số lượng, khóa, hash nội dung chuẩn hóa, các bất biến và các mẫu dữ liệu đại diện.

### Pha 5 — Cutover có kiểm soát

Dùng feature flag hoặc bộ định tuyến request để chuyển đọc theo tỷ lệ nhỏ trước; quan sát chênh lệch và lỗi. Chỉ chuyển nguồn ghi khi đường mới đã ổn định, quyền truy cập đúng và lộ trình rollback đã được kiểm nghiệm. Nếu có phiên bản ứng dụng còn ghi cấu trúc cũ, phải xử lý dứt điểm khả năng ghi đó trước khi bỏ nguồn cũ.

### Pha 6 — Contract: thu hồi sau thời gian quan sát

Chỉ xóa dữ liệu, index, alias, endpoint hoặc consumer cũ sau khi xác nhận không còn người dùng, job nền, hệ tích hợp hoặc bản phát hành cũ phụ thuộc chúng; giữ bản sao lưu phù hợp chính sách. Thu hồi quá sớm biến một lỗi rollback đơn giản thành mất dữ liệu.

## 5. Đổi khóa trong MongoDB: tạo bản mới rồi chuyển tham chiếu

MongoDB có trường `_id` bất biến trong tài liệu hiện hữu. Vì vậy khi muốn đổi `_id` của một order, hướng đi thông dụng là tạo tài liệu với khóa mới trong collection đích, sau đó chuyển các đường đọc/ghi; không thể cập nhật `_id` tại chỗ như một trường thông thường.

Ví dụ document nguồn:

~~~json
{
  "_id": "ORD-42",
  "tenantId": "shop-a",
  "status": "PAID",
  "revision": 18
}
~~~

Định dạng đích:

~~~json
{
  "_id": {"tenantId": "shop-a", "orderId": "ORD-42"},
  "tenantId": "shop-a",
  "orderId": "ORD-42",
  "status": "PAID",
  "revision": 18,
  "schemaVersion": 2
}
~~~

Ở ví dụ này, khóa `_id` là document lồng nhau trong MongoDB; đảm bảo mapper/serializer dùng **thứ tự field cố định** khi biểu diễn khóa document, hoặc chọn một giá trị khóa canonical ổn định. Tạo các index phục vụ truy vấn thực tế và kiểm tra query planner. Cấu trúc khóa mới phải được áp dụng đồng bộ trong API và cache.

Nếu hai order cũ cùng `orderId` nhưng khác tenant đã từng bị ép về một bản ghi, backfill không thể tự phục hồi dữ liệu bị ghi đè; phải xác định dữ liệu gốc từ audit/event log hoặc đánh dấu cần xử lý thủ công.

### Tham chiếu và alias

Khi client hoặc bảng khác đang lưu `orderId` cũ, có thể duy trì lớp ánh xạ:

| Khóa cũ | Tenant xác thực | Khóa đích |
| --- | --- | --- |
| `ORD-42` | `shop-a` | `(shop-a, ORD-42)` |
| `ORD-42` | `shop-b` | `(shop-b, ORD-42)` |

Ở đây **không thể** tra chỉ theo `ORD-42`: thiếu tenant làm ánh xạ không đơn trị. Hãy thay đổi hợp đồng API hoặc lấy tenant từ ngữ cảnh đã được xác thực và kiểm soát quyền. Alias chỉ dùng trong cửa sổ chuyển đổi, có thời hạn và chỉ số sử dụng để quyết định lúc thu hồi.

## 6. Tách collection: nhất quán dữ liệu và hợp đồng đọc

Giả sử một collection MongoDB `customer_profiles` lưu cả thông tin nền tảng và tùy chọn thay đổi thường xuyên:

~~~json
{
  "_id": "user-73",
  "displayName": "Lan",
  "contactEmail": "lan@example.test",
  "notificationPreferences": {"email": true, "push": false},
  "theme": "dark",
  "revision": 7
}
~~~

Sau migration:

~~~text
customer_profiles_v2:
  { _id: "user-73", displayName, contactEmail, revision }

customer_preferences:
  { _id: "user-73", notificationPreferences, theme, revision }
~~~

Tách giúp cập nhật preferences không kéo theo tài liệu profile, nhưng **hai collection không tự trở thành một cập nhật nguyên tử**. Trong MongoDB, có thể dùng giao dịch nhiều tài liệu nếu deployment hỗ trợ và đã cấu hình phù hợp. Cần cân nhắc chi phí giao dịch và contention; không nên mặc định mọi đường ghi buộc dùng transaction.

Nếu profile và preferences không cần đồng bộ tức thời, mô hình nguồn chuẩn + outbox/projection thường phù hợp hơn. Với hệ thống có độ trễ cho phép, đường đọc có thể ghép hai record cùng `revision` logic hoặc chấp nhận eventual consistency có mô tả rõ. Nếu nghiệp vụ yêu cầu cùng phiên bản, kiểm tra marker/version và retry khi hai phía chưa bắt kịp.

**Quy tắc tách data** cần làm rõ:

- Trường nào thuộc collection nào; trường được phép null; default từ schemaVersion nào.
- Ranh giới giao dịch: tạo/xóa account phải xử lý preferences ra sao; có cho phép preferences đến trễ không?
- Index và uniqueness: index cũ trên profile có còn ý nghĩa khi trường đã được chuyển?
- Bảo mật và vòng đời: dữ liệu nhạy cảm, TTL, chính sách xóa và backup giữa hai collection có cần chung mốc không?
- Hiệu năng: tăng số lần đọc hay `$lookup` có thể làm chậm endpoint; cần tải thử trước cutover.

Nếu tách để giảm hotspot, hãy kiểm tra thực tế rằng các cập nhật hai phần đã tách contention. Không có lợi ích nếu mọi request vẫn ghi cả hai collection.

## 7. Chuyển sang khóa phân vùng mới trong Cassandra

Trong Cassandra, `PRIMARY KEY` quyết định partition key và clustering columns, đồng thời ràng buộc các dạng truy vấn hiệu quả. **Không thể đổi partition key của một row tại chỗ** bằng lệnh `UPDATE` như đổi giá trị thuộc tính thông thường. Để thay mô hình khóa, tạo table mới, ghi dữ liệu theo khóa mới rồi chuyển reader/writer.

Giả sử table cũ gom đơn theo tenant:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id uuid,
    status text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), order_id)
);
~~~

Khi tenant lớn tạo partition quá rộng, có thể chia theo tháng:

~~~sql
CREATE TABLE orders_by_tenant_month (
    tenant_id text,
    yyyy_mm text,
    order_id uuid,
    status text,
    revision bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, yyyy_mm), order_id)
);
~~~

Ở schema đích, mỗi `(tenant_id, yyyy_mm)` là một partition. Ứng dụng Java phải biết tháng của đơn hoặc có cơ chế tra cứu để định tuyến; muốn đọc nhiều tháng cần nhiều truy vấn hoặc bảng phụ được thiết kế sẵn. Nếu lưu lượng một tenant trong một tháng vẫn quá nóng, cần thêm bucket khác (ví dụ hash bucket) theo mục tiêu truy vấn và kích thước dữ liệu.

Những rủi ro đặc thù:

- **Phân vùng và truy vấn:** đọc chỉ theo `tenantId` không còn là một truy vấn có partition key đầy đủ. Không dựa vào `ALLOW FILTERING` như giải pháp thay thế chiến lược truy cập.
- **Replica và consistency:** backfill có thể đọc từ replica chưa nhận đủ bản cập nhật. Chọn consistency level và quy trình repair/đối soát phù hợp; nó không thay cho cơ chế capture change trong khi migration.
- **Timestamp, tombstone, TTL:** Cassandra có cơ chế hòa giải cell theo timestamp và tombstone. Đổi thứ tự copy/replay, viết lại timestamp hoặc không giữ đúng TTL có thể làm sống lại bản ghi đã xóa hoặc khiến dữ liệu tồn tại quá lâu.
- **Thứ tự sự kiện:** viết vào partition mới không bảo đảm mọi sự kiện từ các partition nguồn khác nhau có thứ tự toàn cục. Dùng `revision` theo thực thể và cơ chế conditional write (ví dụ LWT nếu thực sự cần) hoặc một worker được sắp thứ tự cho mỗi khóa.
- **Quản trị lưu trữ:** migration có thể tăng gấp đôi lượng ghi/disk trong thời gian dài; compaction, GC, latency và dung lượng đĩa cần được theo dõi.

Nếu yêu cầu là cân bằng lại token range do thêm/bớt node **mà không đổi primary key**, hãy dùng quy trình vận hành cluster được Cassandra hỗ trợ thay vì tự copy qua table mới. Tác vụ đó giải quyết bài toán vật lý khác.

## 8. Redis và Neo4j: khóa và tham chiếu có đặc điểm riêng

### Redis: đổi keyspace an toàn

Redis thường có key phân tầng như `order:{tenant}:{orderId}`. Khi đổi prefix hoặc thêm tenant, cần xét TTL, kiểu dữ liệu, encoding, cache stampede và khả năng client còn đọc key cũ.

- `SCAN` phù hợp để duyệt keyspace dần dần nhưng không phải một snapshot nhất quán; key có thể thay đổi trong quá trình quét, có thể thấy lặp và không bảo đảm không bỏ lỡ thay đổi đồng thời. Cần kết hợp ghi nhận mutation hoặc xây lại từ nguồn dữ liệu chuẩn.
- `RENAME` có ý nghĩa thao tác trên key trong phạm vi máy/cluster được hỗ trợ. Với Redis Cluster, thao tác nhiều key thường bị ràng buộc **cùng hash slot**; không xem một lệnh rename xuyên slot như cách migration phổ quát.
- Khi sao chép key cần bảo toàn hoặc tính lại TTL có chủ ý; cache của dữ liệu cũ có thể hết hạn trong lúc copy. Với dữ liệu cache tái tạo được, phát hành code đọc key v2 và nạp lại từ nguồn chuẩn thường dễ kiểm soát hơn chuyển mọi key cũ.
- Với dữ liệu nghiệp vụ dùng Redis làm nguồn chuẩn, cần snapshot/backup và giao thức đồng bộ rõ ràng; không mặc định có thể xóa cache và dựng lại.

Nếu có cả key v1 và v2, đặt quy tắc nhất quán: dữ liệu v2 được chọn khi nào, trường hợp fallback có thể xảy ra và thời điểm ngừng đọc v1. Tránh dùng giá trị key v1 của một tenant để trả cho tenant khác.

### Neo4j: dùng khóa nghiệp vụ ổn định

Trong Neo4j, hãy ưu tiên property định danh nghiệp vụ cùng unique constraint phù hợp, thay vì dựa vào internal node ID như một định danh ổn định cho API hoặc migration.

Ví dụ định danh đơn hàng theo tenant trong graph:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Constraint compound-property có thể phụ thuộc edition/phiên bản được triển khai; cần kiểm tra khả năng hỗ trợ của hệ Neo4j thực tế. Có thể dùng một property `orderKey` canonical và unique constraint trên property đó khi cần tính tương thích.

Khi đổi ID nghiệp vụ, những relationship đang nối với node hiện hữu cần được kiểm tra. Nếu giữ cùng node và sửa property có transaction/constraint phù hợp, các relationship vẫn gắn với node đó; nếu tạo node mới rồi chuyển dữ liệu, phải tái liên kết các relationship trước khi xóa node cũ. `MERGE` hỗ trợ định danh theo mẫu có index/constraint phù hợp nhưng bản thân nó không giải quyết tự động xung đột giữa nhiều nguồn cập nhật.

## 9. Backfill và change stream: ngăn mất cập nhật và hồi sinh bản ghi xóa

Đây là lỗi tinh vi nhất trong migration online:

~~~mermaid
sequenceDiagram
    participant Source as Dữ liệu nguồn
    participant Copy as Backfill
    participant Events as Luồng thay đổi
    participant Target as Dữ liệu đích
    Copy->>Source: Đọc order O, revision = 5
    Source->>Events: Order O cập nhật revision = 6
    Events->>Target: Ghi revision = 6
    Copy->>Target: Ghi revision = 5 (đến muộn)
    Note over Target: Nếu ghi đè mù, bản mới bị thay bởi dữ liệu cũ
~~~

Vì thế, **áp dụng ở đích phải có điều kiện**: chỉ nhận sự kiện nếu phiên bản cao hơn phiên bản đã áp dụng cho cùng khóa. Việc kiểm tra và ghi cần nguyên tử ở đích, hoặc ít nhất được tuần tự hóa theo entity; một lượt “đọc phiên bản rồi ghi” qua hai request riêng có thể bị race.

Pseudocode Java mô tả giao thức (các phương thức `applyIfNewer` và `commit` phải được triển khai theo datastore/broker thật):

~~~java
record OrderChange(
        String tenantId,
        String orderId,
        long revision,
        boolean deleted,
        String payload) {}

void consume(OrderChange event, String partition, long offset) {
    String key = OrderKeys.cacheKey(event.tenantId(), event.orderId());

    // CAS hoặc upsert có điều kiện, nguyên tử theo một thực thể.
    // Kể cả deletion cũng ghi tombstone/revision đủ lâu.
    target.applyIfNewer(key, event.revision(),
            event.deleted(), event.payload());

    // Ack sau khi cập nhật đích đã bền vững.
    // Nếu crash trước ack, broker gửi lại: xử lý trùng phải an toàn.
    checkpoints.commit(partition, offset);
}
~~~

**Không xóa vật lý ngay** nếu sự kiện cũ còn có thể đến sau. Ví dụ order ở revision 8 đã bị xóa, nhưng backfill mang revision 5 chạy muộn: nếu target không còn record hay tombstone thì nó có thể ghi lại revision 5 và “hồi sinh” order. Hãy lưu tombstone với revision/cutoff phù hợp tới khi chắc chắn mọi nguồn replay cũ đã hết khả năng quay lại. Thời gian giữ tombstone phải tính cả thời gian backfill, retry, log retention và cửa sổ rollback.

Một `updatedAt` do các service tự ghi từ đồng hồ máy là cơ sở thứ tự yếu: clock skew có thể đảo dấu thời gian. Tốt hơn là sequence/revision đơn điệu theo thực thể tại nguồn chuẩn, hoặc token/offset được định nghĩa rõ theo stream (không tự so sánh offset giữa partition khác nhau). Khi có sửa đồng thời, phải xác định cơ chế giải quyết xung đột theo nghiệp vụ.

### Ghi dữ liệu nguồn và outbox từ Java

Ví dụ ý tưởng với Spring Data MongoDB:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void changeStatus(String tenantId, String orderId, String status) {
        OrderEntity order = orders.findByTenantIdAndOrderId(tenantId, orderId)
                .orElseThrow();
        order.changeStatus(status);

        // Entity có @Version và optimistic locking phù hợp.
        orders.save(order);

        // Cùng transaction MongoDB với cập nhật nguồn.
        outbox.save(OrderChangedEvent.from(order));
    }
}
~~~

Đoạn mã minh họa **ý tưởng nghiệp vụ**, phụ thuộc các class repository/entity do dự án định nghĩa. `@Transactional` chỉ có tác dụng như mong muốn khi đã cấu hình `MongoTransactionManager`, sử dụng transaction-capable deployment và cùng resource/session phù hợp. `@Version` giúp tránh lost update theo phiên bản tại nguồn nếu cấu hình đúng; outbox event cần có `eventId` và `revision` ổn định. Không nên coi đoạn mã như một giao dịch xuyên MongoDB, Redis, Cassandra và Neo4j.

Worker CDC/outbox nên ghi tiến độ theo từng partition, đo lag, có retry với backoff và dead-letter/reconciliation queue. Nếu thay đổi **partition key của event broker**, cùng một entity có thể chuyển sang partition mới; thứ tự theo partition cũ không còn tự được đảm bảo trên cả hai partition. Cần version fencing hoặc một pha drain/barrier rõ ràng.

## 10. Chuyển đọc/ghi mà không gây split-brain

Một ma trận trạng thái vận hành giúp tránh để hai bên cùng là nguồn chuẩn:

| Pha | Đọc của ứng dụng | Ghi nghiệp vụ | Đồng bộ | Điều kiện rời pha |
| --- | --- | --- | --- | --- |
| Chuẩn bị | Nguồn v1 | V1 | Bắt đầu outbox/CDC | Log capture sẵn sàng, schema v2 ổn định |
| Backfill | V1 | V1 | Copy lịch sử + replay sang v2 | Độ phủ đạt yêu cầu, sai lệch có thể giải quyết |
| Shadow/canary | Chủ yếu v1; so sánh kết quả v2 | V1 | Theo dõi offset/lag | Sai lệch về ngưỡng cho phép, p95 đạt yêu cầu |
| Cutover | V2 cho nhóm đã chuyển | V2 theo kế hoạch chuyển nguồn chuẩn | Ngăn ghi v1 độc lập, duy trì đường phục hồi | Không có writer cũ, checkpoint phù hợp |
| Ổn định | V2 | V2 | Theo dõi, đồng bộ ngược nếu chiến lược rollback yêu cầu | Hết cửa sổ rollback, các phụ thuộc v1 hết |
| Thu hồi | V2 | V2 | Dừng path cũ | Đã xác minh backup/restore và kế hoạch lưu trữ |

Lưu ý ở **cutover**: nếu v2 đã nhận ghi mới, việc “gạt feature flag về v1” có thể gây mất dữ liệu. Muốn rollback an toàn phải có một trong các phương án đã kiểm chứng: giữ đồng bộ ngược có kiểm soát, tạm dừng ghi để replay thay đổi từ v2 về v1, hoặc giữ một bản ghi sự kiện chuẩn để dựng lại. Cần một thời điểm quyết định sau đó rollback có thể phải trở thành **forward fix**.

Đối với một API truy cập chéo hệ, route thống nhất tại service gateway/repository, tránh tình huống một request đọc v1 rồi ghi v2 trong cùng giao dịch nghiệp vụ mà không có quy tắc tương thích. Với nhiều instance Java, phiên bản cấu hình, schema contract và trạng thái cutover nên được theo dõi tập trung; cache cấu hình cũ có thể khiến instance tiếp tục ghi sai vị trí.

## 11. Đối soát: phải chứng minh đúng, không chỉ đủ số lượng

So sánh `count(*)` hay tổng số document chỉ phát hiện một phần lỗi. Hai bộ dữ liệu có cùng số record vẫn có thể khác nội dung hoặc đảo nhầm tenant.

Các lớp kiểm tra nên gồm:

- **Coverage:** phần trăm khóa nguồn đã ánh xạ sang đích; số khóa không xác định tenant; số bản ghi lỗi chuyển kiểu; số trùng đích.
- **Tính mới:** `revision` hoặc watermark đích đã bắt kịp theo khóa/partition; event lag và số lần retry.
- **Tính đúng:** so sánh một dạng serialize canonical của trường nghiệp vụ, checksum theo bucket hoặc tập mẫu phân tầng; kiểm tra cả dữ liệu bị xóa/tombstone.
- **Bất biến nghiệp vụ:** mỗi đơn thuộc đúng tenant, không trùng khóa, tổng tiền đúng, order và payment có quan hệ hợp lệ, không sinh thông tin nhạy cảm ra tenant khác.
- **Tính năng và hiệu năng:** các truy vấn chính cho kết quả và thứ tự tương đương theo hợp đồng; latency, error rate, hot key/partition, chi phí index và dung lượng disk nằm trong hạn mức.
- **Khả năng phục hồi:** thử restart worker từ checkpoint, replay trùng một đoạn log, fail một batch và khôi phục dữ liệu sau khi rollback có kiểm soát.

**Mẫu báo cáo đối soát** cho mỗi đơn vị migration:

~~~yaml
migrationId: "orders-tenant-key-v2"
sourceOfTruth: "orders_v1"
target: "orders_v2"
range: "tenant=shop-a; orderId=[0000,1000)"
capturedChangePosition: "checkpoint-from-source-capture"
lastBackfilledKey: "ORD-0999"
sourceRecordsExamined: 1000
targetRecordsVerified: 1000
unresolvedMappings: 0
staleRevisions: 0
missingDeletes: 0
comparisonResult: PASS
~~~

Các vị trí log, số lượng và khoảng dữ liệu trong ví dụ là minh họa; khi áp dụng cần lấy từ cơ chế checkpoint thực sự, có cách đối chiếu dữ liệu đang thay đổi và ghi nhận bằng chứng. Đừng lưu một con số `PASS` mà không lưu phiên bản code đối soát, phạm vi và thời điểm đo.

## 12. Một số bẫy triển khai quan trọng

| Bẫy | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Bắt đầu backfill trước khi thu thay đổi và không giữ snapshot mốc | Bỏ sót các cập nhật đang chạy | Thiết lập CDC/outbox cùng watermark trước; xác minh khoảng log liên tục |
| Sao chép ghi đè vô điều kiện | Backfill revision cũ thay thế update mới | CAS/version monotonic tại đích |
| Xóa vật lý ngay khi nhận delete event | Bản copy cũ hồi sinh dữ liệu | Tombstone/revision marker đủ dài |
| Đổi khóa mà quên hệ thống sử dụng tham chiếu | API, cache hoặc consumer đọc nhầm/không tìm thấy | Danh sách phụ thuộc và giai đoạn alias có kiểm soát |
| Ghi v1 và v2 trực tiếp rồi bỏ qua lỗi một bên | Hai nguồn dữ liệu khác nhau lâu dài | Một source of truth + outbox/CDC, idempotent replay |
| Đổi partition key nhưng giữ nguyên truy vấn | Full scan, hotspot hoặc truy vấn không thực hiện được | Thiết kế bảng theo access pattern và benchmark |
| Chuyển toàn bộ traffic cùng lúc | Không có tín hiệu sớm trước khi quá tải | Shadow read, canary và threshold rollback |
| Thử rollback mà không nghĩ đến ghi mới v2 | Mất các thay đổi sau cutover | Cửa sổ rollback có replay/sync-back hoặc forward fix |
| Quên TTL và dữ liệu hết hạn | Tồn tại dữ liệu quá lâu hoặc mất dữ liệu sớm | Quy tắc TTL tại mốc copy, kiểm thử expiration |
| Chỉ chạy test với dữ liệu tĩnh | Không phát hiện race khi cập nhật/xóa đồng thời | Tạo concurrent traffic và inject failure trong môi trường thử |

## 13. Bài thực hành: từ khóa `orderId` sang `(tenantId, orderId)`

Xây dựng một ứng dụng Java thử nghiệm trên MongoDB với hai collection `orders_v1` và `orders_v2`. Dữ liệu ban đầu gồm nhiều tenant và có một số đơn ở hai tenant cùng `orderId` (lưu ý cấu trúc v1 phải cho phép hiện diện các bản ghi hợp lệ, chẳng hạn đang dùng khóa nội bộ hoặc dữ liệu nằm ở các namespace riêng; không thể tạo hai document cùng `_id` trong một collection).

1. **Thiết kế:** mô tả khóa logic/khóa vật lý nguồn, ánh xạ đích, index, API có tenant và quy tắc xử lý khóa trùng; xác định bất biến bảo mật theo tenant.
2. **Chuẩn bị:** tạo collection v2 và index cần thiết; cập nhật ứng dụng để ghi nguồn v1 cùng outbox trong transaction MongoDB được hỗ trợ.
3. **Tạo tải:** chạy các luồng tạo/sửa/xóa order trong khi worker backfill đang quét từng batch với checkpoint.
4. **Đồng bộ:** tiêu thụ outbox sang v2 theo `revision`; cố tình gửi lại event cũ và thử ghi backfill sau event mới; xác nhận không xảy ra ghi đè phiên bản.
5. **Kiểm tra:** đối chiếu số khóa, checksum thuộc tính, tombstone, cùng tenant; chạy shadow reads và đo độ trễ.
6. **Chuyển đổi:** bật đọc v2 cho một nhóm traffic, chuyển nguồn ghi khi đạt tiêu chí; mô phỏng lỗi consumer và khôi phục từ checkpoint.
7. **Rollback:** thử quay lại nguồn v1 sau khi có ghi mới ở v2 bằng phương án đồng bộ ngược hoặc replay đã thiết kế; ghi rõ lúc nào không còn rollback an toàn.

Có thể mở rộng cùng bài thực hành với Redis cache `order:v2:...` hoặc Cassandra `orders_by_tenant_month` để đánh giá tác động lên partition key và truy vấn. Nếu thử migration trên hệ đa node, chạy tải với phân bố tenant lệch thực tế và theo dõi write amplification.

**Tiêu chí hoàn thành:** giải thích được mốc thu thay đổi, chứng minh bản ghi cập nhật/xóa trong lúc backfill không bị mất, không có va chạm khóa xuyên tenant, xác định được nguồn chuẩn ở từng pha và có bằng chứng đối soát trước/sau cutover.

## 14. Checklist quyết định trước khi vận hành

Trước khi chạy migration, nhóm triển khai phải trả lời rõ: khóa mới có duy nhất và định tuyến đúng không; mọi writer/reader và tham chiếu đã được liệt kê chưa; log thay đổi bắt đầu từ mốc nào; retention có đủ để backfill và retry không; quy tắc revision/tombstone có ngăn dữ liệu cũ ghi đè không; Cassandra/MongoDB/Redis/Neo4j có hỗ trợ đúng thao tác định thực hiện không; đã thử rollback sau khi phát sinh ghi vào cấu trúc mới chưa; và ai có quyền quyết định cutover khi các chỉ số không đạt.

Một cuộc tiến hóa dữ liệu an toàn kết thúc khi **mô hình mới đã trở thành nguồn chuẩn được xác nhận**, tất cả luồng cập nhật và truy vấn đáp ứng bất biến, backup/restore được kiểm thử và không còn phụ thuộc bắt buộc vào khóa hoặc collection cũ. Thời điểm job copy hoàn tất chỉ là một cột mốc trong quá trình đó.

