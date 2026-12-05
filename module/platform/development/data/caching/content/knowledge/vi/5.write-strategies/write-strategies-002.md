# Chiến lược write-through và trách nhiệm ghi đồng bộ

> **Chương:** Chiến lược ghi  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế đường ghi đồng bộ qua cache và nguồn dữ liệu để giảm độ trễ đọc mà vẫn kiểm soát tính đúng đắn, độ mới, chi phí ghi và khả năng phục hồi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **write-through** là gì, điểm khác với *cache-aside*, *write-around* và *write-behind/write-back*.
2. Mô tả rõ **ai chịu trách nhiệm ghi**, **ghi vào đâu trước**, **khi nào được xác nhận thành công** và kết quả phải trả nếu một bước bị lỗi.
3. Phân biệt việc **chờ đồng bộ cả hai thao tác ghi** với một **giao dịch nguyên tử** thực sự giữa cơ sở dữ liệu và cache.
4. Nhận diện các tình huống ghi chồng lấn, cache stampede, cập nhật muộn và lỗi kết nối có thể làm cache chứa dữ liệu cũ.
5. Thiết kế write-through phù hợp trong ứng dụng dùng Spring Cache, Caffeine, Redis; đặt TTL, eviction, invalidation và đo chi phí vận hành.
6. Lập hợp đồng tính đúng đắn cho một API cập nhật và xây dựng kịch bản kiểm thử lỗi thực tế.

## 1. Write-through giải quyết vấn đề nào?

Trong hệ thống đọc nhiều, cache giữ bản sao để tránh truy vấn nguồn dữ liệu liên tục. Nhưng khi dữ liệu thay đổi, bản cache phải được cập nhật hoặc vô hiệu hóa đúng lúc. **Write-through** là một chiến lược ghi trong đó một thao tác ghi được xử lý qua **lớp cache có trách nhiệm đồng bộ thay đổi với kho dữ liệu phía sau**, và đường ghi không được xem là hoàn tất theo hợp đồng write-through cho đến khi bước ghi nguồn bắt buộc đã được xác nhận.

Mô hình kinh điển:

```text
Ứng dụng
   |
   | write(key, value)
   v
Lớp cache có write-through
   |\
   | \---- ghi kho dữ liệu bền vững (database / backing store)
   |
   \------ cập nhật giá trị cache
   |
   v
Xác nhận theo hợp đồng ghi
```

Tùy công nghệ, một **cache writer** có thể điều phối ghi nguồn trực tiếp. Trong ứng dụng Spring phổ biến, service có thể tự điều phối **ghi DB rồi cập nhật cache một cách đồng bộ trong cùng lời gọi**. Cách này thường được mô tả là đường ghi *theo tinh thần write-through*, nhưng không mặc nhiên là một write-through cache provider với tính nguyên tử tích hợp.

Điểm chung là: **bên chịu trách nhiệm ghi phải biết cả nguồn dữ liệu lẫn cache cần có trạng thái gì sau thao tác**. Điểm khác nằm ở bảo đảm mà công nghệ thật sự cung cấp.

### Vì sao cần chủ động chọn chiến lược ghi?

Giả sử nhiều người dùng xem thông tin sản phẩm theo `tenantId` và `productId`. Đọc cache có thể giảm độ trễ từ vài chục mili giây truy vấn DB xuống vài mili giây hoặc thấp hơn, tùy vị trí cache. Khi quản trị viên đổi tên sản phẩm, nếu đường ghi chỉ cập nhật DB mà không xử lý cache, các lượt đọc kế tiếp có thể tiếp tục thấy tên cũ.

Write-through cố gắng duy trì một bản cache phù hợp ngay trong luồng cập nhật, giúp các lượt đọc sau có cơ hội **cache hit với giá trị mới**. Đổi lại, thao tác ghi phải gánh thêm công việc, độ trễ và cách xử lý lỗi giữa nhiều hệ thống.

## 2. Định nghĩa các tác nhân và trách nhiệm

Trước khi viết code, phân biệt năm vai trò:

| Tác nhân | Trách nhiệm chính | Điều không nên mặc định |
| --- | --- | --- |
| **Caller** (API/controller) | Gửi lệnh ghi, nhận kết quả và biết khi nào thao tác có hiệu lực | HTTP 200 từ service không tự chứng minh mọi replica cache đã cập nhật |
| **Write coordinator** (cache provider hoặc service) | Điều phối các bước ghi, áp hợp đồng xác nhận, xử lý lỗi | Hai lệnh ghi riêng biệt không tự tạo giao dịch phân tán |
| **Nguồn có thẩm quyền** (DB/backing store) | Giữ trạng thái nghiệp vụ được công nhận, transaction/constraint/version | Cache không thay thế tính bền vững của DB |
| **Cache** (Caffeine/Redis/...) | Lưu bản phục vụ đọc nhanh, có thể hết hạn hoặc bị eviction | Một cache hit không tự bảo đảm giá trị mới nhất |
| **Cơ chế khôi phục** (outbox, retry, reconciliation) | Xử lý trạng thái lệch khi chỉ một bước thành công | Retry không có idempotency có thể nhân đôi tác động ghi |

Bài học giả định **database là nguồn có thẩm quyền**, còn cache là bản sao có thể tái tạo. Nếu hệ thống dùng một kho chuyên dụng làm nguồn có thẩm quyền hoặc có cache store cung cấp bảo đảm transaction riêng, cần đọc chính xác hợp đồng của công nghệ đó.

**Trách nhiệm ghi đồng bộ** phải trả lời được:

- Bước nào bắt buộc hoàn tất **trước khi** trả thành công?
- Bước nào chỉ cố gắng thực hiện và có thể sửa sau?
- “Thành công” nghĩa là DB đã commit, cache đã ghi, hay mọi lượt đọc sau đều chắc chắn thấy giá trị mới?
- Nếu ghi DB xong mà cache thất bại, API trả lỗi, trả trạng thái “đã lưu nhưng đang đồng bộ”, hay dùng một đường đọc có bảo vệ?
- Nếu có nhiều writer cùng ghi một key, phiên bản nào được phép tồn tại trong cache?

Không nên dùng thuật ngữ “đồng bộ” khi chưa xác định được **hợp đồng xác nhận**.

## 3. So sánh với các chiến lược ghi khác

| Chiến lược | Đường ghi chính | Cache sau khi ghi | Điểm đánh đổi |
| --- | --- | --- | --- |
| **Write-through** | Ghi qua lớp điều phối; ghi nguồn phía sau trong đường xử lý đồng bộ | Cố gắng cập nhật bản mới ngay | Đọc tiếp theo dễ hit giá trị mới, nhưng tăng độ trễ ghi và có bài toán ghi hai nơi |
| **Cache-aside + invalidate** | Ghi DB, sau commit xóa key liên quan | Trống cho đến khi lần đọc sau nạp lại | Không cần đẩy giá trị mới vào cache, nhưng lần đọc tiếp có thể miss; invalidation phải đáng tin cậy |
| **Write-around** | Ghi trực tiếp nguồn, tránh populate cache trong đường ghi | Thường để đọc sau mới nạp; bản cũ phải được xử lý | Hợp workload ghi nhiều/ít đọc lại; tránh ô nhiễm cache |
| **Write-behind / write-back** | Ghi cache/hàng đợi trước, đẩy xuống nguồn về sau | Có giá trị mới trong cache trước khi DB chắc chắn ghi xong | Đường ghi nhanh hơn nhưng cần xử lý độ bền, mất dữ liệu, thứ tự và replay |

**Phân biệt quan trọng:** một lời gọi `cache.put(key, value)` ngay sau `repository.save(value)` không tự chứng minh chiến lược write-through đạt được tính nhất quán mạnh. Cần xác định thứ tự transaction, cập nhật giữa nhiều instance và cách khôi phục khi một bước lỗi.

## 4. Trình tự ghi đồng bộ điển hình

Trong service dùng DB làm nguồn chính và Redis làm cache dùng chung, một cách tổ chức cơ bản là:

```mermaid
sequenceDiagram
    participant Client as Client
    participant App as Write service
    participant DB as Database
    participant Cache as Cache
    Client->>App: PUT /products/p-17
    App->>DB: BEGIN, cập nhật có version
    DB-->>App: Đã ghi trong transaction
    App->>DB: COMMIT
    DB-->>App: Commit thành công
    App->>Cache: Publish giá trị mới nếu version mới hơn
    Cache-->>App: Xác nhận cập nhật
    App-->>Client: Trả kết quả đồng bộ hoàn tất
```

Dòng thời gian trên là **một mẫu triển khai**, không phải giao thức nguyên tử có sẵn giữa DB và Redis. Nó giả định bước cập nhật cache chạy đồng bộ **sau khi DB đã commit**, và việc publish có cơ chế ngăn bản cũ ghi đè bản mới.

**Vì sao đặt cập nhật cache sau commit?** Nếu đưa giá trị mới vào cache trước khi DB commit, rồi transaction DB rollback, người đọc có thể thấy giá trị chưa từng được lưu hợp lệ. Nếu đẩy giá trị cache sau commit, nguy cơ “cache đi trước DB” giảm, nhưng xuất hiện **khoảng trống** từ thời điểm DB commit đến khi cache cập nhật: đọc đồng thời có thể gặp bản cũ.

Không có một thứ tự ghi đơn giản nào tự loại bỏ hết mọi cửa sổ bất nhất khi DB và cache là hai hệ thống độc lập.

### Điểm xác nhận

| Mốc | DB | Cache | Đã an toàn để nói gì? |
| --- | --- | --- | --- |
| Trước khi ghi | Bản cũ | Có thể có bản cũ | Chưa bắt đầu cập nhật |
| Sau DB commit, trước cache put | Bản mới | Có thể còn bản cũ | **Nguồn đã lưu**; chưa được khẳng định cache đồng bộ |
| Sau cache put thành công | Bản mới | Entry mục tiêu đã nhận lệnh cập nhật thành công | Đường ghi đã hoàn thành các bước bắt buộc; vẫn cần bảo vệ race và cache nhiều tầng |
| Cache put lỗi sau DB commit | Bản mới | Không rõ: cũ, trống hoặc chưa biết kết quả | Phải báo trạng thái một phần và kích hoạt phục hồi |
| DB commit lỗi | Không thể giả định thành công | Không được công bố bản mới như đã commit | Trả lỗi hoặc kết quả giao dịch không xác định, thực hiện xác minh |

“Cache put thành công” thường chỉ nghĩa là cache provider đã xác nhận thao tác theo semantics của nó. Nó **không** đồng nghĩa mọi reader, mọi replica L1, backup hay region đã nhìn thấy bản mới, cũng không mặc định dữ liệu cache được lưu bền vững sau sự cố.

## 5. Điều gì làm write-through đáng chọn?

Ba nhóm dữ liệu minh họa:

| Nhóm | Đặc điểm | Đánh giá ban đầu |
| --- | --- | --- |
| Metadata sản phẩm | Đọc lặp nhiều lần, sửa không thường xuyên, sau sửa người xem cần thấy bản mới | Write-through có thể hữu ích nếu cập nhật cache đáng tin cậy |
| Quy tắc định tuyến dùng chung | Nhiều request đọc một tập giá trị; khi quản trị sửa cần lan truyền nhanh | Có thể dùng write-through kết hợp version/invalidation toàn bộ nơi lưu |
| Log sự kiện một lần | Ghi liên tục, ít đọc lại cùng key | Dùng write-through dễ gây ghi cache vô ích; cân nhắc write-around |
| Tồn kho khi chốt đơn | Ghi và đọc thường xuyên, yêu cầu kiểm soát cạnh tranh | Cache có thể phục vụ hiển thị, còn quyết định chốt phải dựa vào nguồn/transaction có thẩm quyền |
| Tính phí theo phiên bản quy tắc bất biến | Nhiều đọc cùng phiên bản | Có thể cache theo version; một chiến lược invalidation/version có khi đơn giản hơn cập nhật đè |

**Không chọn chiến lược chỉ dựa vào tỷ lệ đọc/ghi.** Cần biết dữ liệu nào có thể stale, số cache key liên quan, chi phí ghi cache, cấu trúc nhiều instance và cách xử lý khôi phục.

## 6. Đồng bộ không có nghĩa là nguyên tử

Một transaction tại DB có thể bảo đảm tính nguyên tử cho nhiều hàng trong **cùng DB**. Redis và database SQL thường không thuộc cùng transaction đó. Nếu cập nhật bằng hai thao tác:

```text
DB COMMIT OK
REDIS SET lỗi mạng
```

DB đã thay đổi nhưng cache có thể chưa thay đổi. Không thể “rollback” một DB commit chỉ vì lệnh Redis thất bại khi thao tác rollback đó không còn thuộc transaction. Trong trường hợp timeout, còn có thể **không biết** Redis đã thực hiện lệnh hay chưa.

Cần phân biệt ba mức cam kết:

1. **Synchronous attempt:** service cố thực hiện cả hai thao tác ngay trong request, không hoãn toàn bộ cập nhật cache đến một job nền.
2. **Acknowledged sync:** API trả thành công sau khi cả DB commit và thao tác cache cần thiết đã được xác nhận; nếu lỗi ở giữa, API phải phản ánh trạng thái một phần theo hợp đồng.
3. **Strong read guarantee:** mọi request đến sau mốc xác nhận đều nhìn thấy phiên bản mới theo đúng phạm vi yêu cầu. Mức này cần thiết kế nhất quán bổ sung: transaction đồng nhất hoặc cơ chế version/fencing và đồng bộ đầy đủ các tầng đọc.

Write-through thông thường **không tự mang lại mức 3** trên hai hệ thống độc lập. Hệ thống đa vùng hoặc cache L1 tại từng instance càng cần làm rõ thời điểm nhìn thấy thay đổi.

Nếu nghiệp vụ cần tính đúng đắn mạnh như số dư hay quyết định thanh toán, không nên đặt niềm tin cuối cùng vào một bản cache chỉ được cập nhật bằng hai lệnh ghi không nguyên tử. Dùng transaction/kiểm tra có thẩm quyền hoặc cơ chế nhất quán được thiết kế và chứng minh riêng.

## 7. Trách nhiệm khi từng bước thất bại

Bảng xử lý lỗi phải được chốt **trước khi** triển khai:

| Điểm lỗi | Điều đã biết | Hướng xử lý thực tế | Điều phải tránh |
| --- | --- | --- | --- |
| Validate/authorize thất bại | Chưa cho phép ghi | Trả lỗi nghiệp vụ; không ghi DB/cache | Thao tác cache trước khi xác minh quyền |
| DB transaction rollback | Không có commit hợp lệ | Không publish giá trị mới; trả lỗi | Trả thành công chỉ vì cache đã cập nhật |
| DB commit thành công, cache update lỗi | Nguồn mới; cache có thể cũ | Ghi nhận trạng thái *repair pending*, retry có kiểm soát/invalidate hoặc chuyển read path sang nguồn | Giả vờ hai nơi đã đồng bộ |
| Redis timeout không rõ kết quả | DB đã commit, Redis có thể đã/không ghi | Retry idempotent dựa version; quan sát/đối chiếu | Retry mù mà có side effect không idempotent |
| Client ngắt kết nối sau DB commit | Ghi có thể đã thành công | Truy vết request ID, đọc trạng thái từ nguồn, idempotency cho retry | Tự động tạo giao dịch ghi trùng |
| Cache update hoàn tất sau một update mới hơn | DB có thể đã lên version mới | Chỉ publish version không cũ hơn; kiểm tra version nguyên tử | Ghi đè mù bằng giá trị tải/chạy trước |
| Lỗi ghi một L1 trong nhiều replica | Một số instance vẫn giữ bản cũ | Broadcast invalidation/version, giới hạn tuổi bản sao, kiểm tra freshness | Chỉ xóa cache trên instance đang xử lý write |

Có hai lựa chọn hợp đồng API thường thấy sau khi DB commit mà cache chưa đồng bộ:

- **Cho phép phục hồi bất đồng bộ có công bố trạng thái:** trả kết quả thể hiện nguồn đã commit nhưng đồng bộ cache đang chờ; phải có đường đọc tránh phục vụ cache sai trong thời gian đó, nếu hợp đồng độ mới đòi hỏi.
- **Đòi hỏi ack chặt:** không xác nhận thao tác write-through hoàn thành khi cache update chưa xác nhận; trả trạng thái rõ ràng để client tra cứu. Tránh báo “toàn bộ ghi đã thất bại” khi DB thực tế đã commit.

Cách nào đúng phụ thuộc nghiệp vụ. Retry cần idempotency key, optimistic locking hoặc version và trạng thái giao dịch để không phát sinh nhiều lần trừ tiền, đặt hàng hay phát sự kiện.

### Outbox giải quyết phần nào?

Một **transactional outbox** ghi sự kiện thay đổi cùng transaction DB. Consumer đọc sự kiện rồi cập nhật hoặc vô hiệu hóa cache khi có lỗi hoặc chậm. Nó giúp tránh mất vĩnh viễn thông báo thay đổi nếu tiến trình chết sau DB commit.

Tuy nhiên outbox **không tự biến hai nơi thành nhất quán tức thời**: consumer có độ trễ, event có thể bị giao lặp, đến sai thứ tự hoặc cần retry. Cần kết hợp version, metric backlog, xử lý idempotent và kiểm soát đường đọc trong cửa sổ bất nhất.

## 8. Cạnh tranh ghi: bản cũ hoàn tất sau bản mới

Giả sử hai người quản trị ghi cùng sản phẩm liên tiếp:

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant DB as DB
    participant Cache as Redis
    A->>DB: Commit tên A, revision 11
    DB-->>A: OK rev 11
    B->>DB: Commit tên B, revision 12
    DB-->>B: OK rev 12
    B->>Cache: PUT rev 12
    Cache-->>B: OK
    A->>Cache: PUT rev 11 (chậm)
    Cache-->>A: OK nếu ghi đè mù
    Note over Cache: Cache trở về rev 11 dù DB đang rev 12
```

Việc cả hai request **ghi đồng bộ** không bảo đảm thứ tự lệnh Redis trùng thứ tự commit DB. Delay mạng, retry hoặc scheduler vẫn có thể đảo thứ tự.

### Điều kiện cập nhật có version

Mỗi bản ghi nên có một `revision` **tăng đơn điệu do nguồn có thẩm quyền cấp**. Khi đưa giá trị vào cache:

- Nếu key chưa có dữ liệu, chỉ ghi bản phù hợp với quy tắc hiện hành.
- Nếu bản đang lưu có revision lớn hơn bản muốn ghi, bỏ qua bản cũ.
- Nếu revision ngang nhau, chỉ cho phép thao tác idempotent với nội dung tương đương.
- Nếu cache ở trạng thái không xác định hoặc có dấu tombstone/newer version, phải tuân thủ thứ tự được định nghĩa cho loại thao tác đó.

**So sánh revision và ghi phải là một thao tác nguyên tử tại cache**, ví dụ script/transaction thích hợp trong Redis hoặc compare-and-set được bảo đảm trong một vùng đồng bộ. Thao tác `GET revision → IF → SET` ở client không nguyên tử, vì writer khác có thể chen vào giữa.

Phiên bản ở cache cũng phải phản ánh **version nguồn**, không dùng thời gian đồng hồ của mỗi server làm thứ tự sự kiện nếu chưa có đồng bộ và quy tắc đáng tin cậy.

### Không chỉ writer: loader cũng có thể đưa dữ liệu cũ quay lại

Một request cache miss bắt đầu đọc DB lúc revision 11; writer commit revision 12, sau đó loader rev 11 hoàn tất và populate cache. Chỉ bảo vệ đường `write-through put` là **chưa đủ**; mọi đường populate hoặc refresh cache cần dùng cùng chính sách phiên bản/fencing hoặc một cách đồng bộ an toàn khác.

## 9. Thiết kế key và phạm vi invalidation

Ví dụ key dữ liệu sản phẩm:

```text
product:v3:{tenantId}:{productId}:{locale}
```

Nếu một thay đổi `product.name` ảnh hưởng nhiều locale hoặc nhiều bản tổng hợp (danh sách sản phẩm, trang chi tiết, đề xuất...), một write-through chỉ cập nhật **một key** là chưa đủ. Cần kiểm kê:

- **Key trực tiếp:** entity ID, tenant, locale, projection.
- **Key dẫn xuất:** category listing, search result, statistics hoặc report có tham chiếu entity.
- **Key phân quyền:** kết quả khác nhau theo role/permission scope.
- **Key nhiều tầng:** bản copy Caffeine L1 và Redis L2, thậm chí CDN nếu có.

Không nhất thiết phải đẩy nội dung mới vào mọi biến thể. Có thể write-through cho entry chính và **invalidate** các kết quả tổng hợp phụ thuộc, rồi nạp lại khi đọc. Điều quan trọng là cập nhật đủ những key mà business yêu cầu nhìn thấy bản mới, và chấp nhận có thể xảy ra cold miss.

Trong môi trường nhiều tenant, việc cache ghi đúng tenant là điều kiện an toàn cơ bản. Authorization vẫn phải được kiểm tra, không ủy thác cho tên key.

## 10. Minh họa Java/Spring: DB commit trước, publish cache đồng bộ

Đoạn code dưới đây minh họa **cấu trúc điều phối tại service**, không phải ví dụ project tự biên dịch độc lập. `ProductRepository`, `ChangeOutbox` và `VersionedProductCache` là các interface ứng dụng cần triển khai. Mục đích là làm rõ **ranh giới commit** và **kết quả từng phần**.

```java
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public final class ProductWriteService {
    private final TransactionTemplate tx;
    private final ProductRepository products;
    private final ChangeOutbox outbox;
    private final VersionedProductCache cache;

    public ProductWriteService(
            TransactionTemplate tx,
            ProductRepository products,
            ChangeOutbox outbox,
            VersionedProductCache cache) {
        this.tx = tx;
        this.products = products;
        this.outbox = outbox;
        this.cache = cache;
    }

    public WriteResult update(UpdateProduct command) {
        // execute() chỉ trả kết quả bình thường sau khi transaction hoàn tất.
        ProductSnapshot committed = Objects.requireNonNull(
            tx.execute(status -> {
                ProductSnapshot updated =
                    products.updateWithExpectedRevision(command);

                // Cùng transaction DB; event dùng để sửa cache khi cần.
                outbox.recordProductChanged(
                    updated.tenantId(),
                    updated.productId(),
                    updated.revision()
                );
                return updated;
            })
        );

        try {
            // API do ứng dụng định nghĩa:
            // atomically publish nếu revision không cũ hơn bản cache.
            cache.publishIfNewer(committed);
            return WriteResult.synced(committed);
        } catch (RuntimeException cacheError) {
            // DB đã commit: không thông báo giả rằng DB đã rollback.
            // Outbox sẽ retry; read path cần có quy tắc khi sync pending.
            return WriteResult.cacheRepairPending(committed);
        }
    }
}
```

**Những điều bắt buộc khi chuyển mã minh họa thành production:**

1. `updateWithExpectedRevision` phải kiểm tra optimistic lock/version trong DB để hai writer không âm thầm ghi chồng dữ liệu theo nghiệp vụ.
2. Outbox phải ghi cùng transaction DB; nếu không, vẫn có khe hở giữa commit và phát sự kiện.
3. `publishIfNewer` phải thực hiện kiểm tra version và cập nhật **nguyên tử**. Spring Cache `Cache.put()` thông thường không hứa cung cấp so sánh revision này.
4. `WriteResult.cacheRepairPending` phải là một trạng thái API rõ ràng; không được đánh đồng nó với `synced`. Phải có monitoring, deadline phục hồi và đường đọc phù hợp.
5. Code trên không hiện thực được bảo đảm mạnh “tất cả reader sau DB commit thấy ngay bản mới”. Nếu yêu cầu này bắt buộc, cần thêm cơ chế kiểm tra version/bypass cache/đồng bộ đầy đủ.
6. Khi commit DB gặp timeout hoặc kết quả không chắc chắn, phải tra cứu trạng thái giao dịch và chống retry trùng; nhánh `catch cacheError` ở trên chỉ áp dụng sau `tx.execute` đã trả về thành công.

**Tại sao không chỉ viết `@Transactional` và `@CachePut` trên cùng method?** Vì transaction advisor và cache advisor có thời điểm thực thi phụ thuộc cấu hình; cập nhật cache có thể xảy ra trước khi DB commit. `@CachePut` cũng không tự xử lý atomic dual-write, revision fencing hoặc phục hồi. Có thể dùng annotation khi đã kiểm chứng chính xác thứ tự, transaction và provider, nhưng không nên suy ra cam kết đồng bộ mạnh chỉ từ annotation.

## 11. Caffeine, Redis và Spring Cache thực thi trách nhiệm khác nhau

### 11.1. Caffeine (cache cục bộ)

Caffeine hoạt động trong JVM. Một service có thể gọi cache `put` đồng bộ sau khi DB commit, nhưng thao tác đó chỉ làm thay đổi **cache của instance hiện tại**. Nếu có bốn replica, ba replica còn lại vẫn có thể giữ bản cũ.

Khi dùng Caffeine L1, cần cân nhắc:

- Event invalidation/broadcast tới các replica hoặc key version thích hợp.
- TTL/expiry như giới hạn bổ sung, không thay thế hợp đồng độ mới ngắn.
- Một replica bỏ lỡ event do restart/partition sẽ phục hồi thế nào.
- Cạnh tranh giữa loader, refresh và writer trên từng JVM.

Caffeine phù hợp dữ liệu đọc thường xuyên, muốn chi phí lookup thấp; nó không tự tạo hệ thống write-through phân tán.

### 11.2. Redis (cache dùng chung)

Redis cho phép nhiều instance dùng chung entry. Một lệnh ghi có thể được Redis xác nhận nhanh, nhưng:

- Redis và DB là hai nơi ghi độc lập; lệnh `SET` thành công không cam kết DB commit.
- Redis replication/persistence có semantics riêng; không mặc định mọi replica đã nhận dữ liệu chỉ vì client nhận `OK`.
- Redis có thể eviction entry trước TTL hoặc entry có thể hết hạn; DB vẫn phải đủ khả năng phục vụ miss.
- Nếu key có revision, cập nhật điều kiện có thể cần thao tác atomic đặc thù Redis.

Mẫu dữ liệu cache minh họa:

```json
{
  "revision": 42,
  "tenantId": "tenant-42",
  "productId": "p-17",
  "name": "Bàn làm việc",
  "updatedAt": "2026-11-20T09:00:00Z"
}
```

Không dùng timestamp cập nhật làm replacement cho revision nếu timestamp không được bảo đảm tăng đơn điệu trong mọi đường ghi. Value metadata giúp so sánh/quan sát phiên bản, nhưng kiểm tra `revision` và ghi giá trị vẫn cần atomic.

### 11.3. Spring Cache (tầng trừu tượng)

Spring Cache tạo thuận tiện khi đọc/ghi/xóa bằng `@Cacheable`, `@CachePut`, `@CacheEvict` hoặc `CacheManager`. Nó không mặc định:

- Gộp transaction SQL và ghi Redis thành một transaction nguyên tử.
- Cập nhật mọi key dẫn xuất theo sự kiện thay đổi.
- Phát invalidation tới cache L1 ở mọi replica.
- Thực hiện so sánh revision trước khi `put`.
- Ngăn loader cũ hoàn tất muộn rồi populate giá trị cũ.

Với tính đúng đắn là tiêu chí trọng tâm, nên định nghĩa rõ *write coordinator* và giao diện publish/invalidate có điều kiện, đồng thời kiểm thử cache provider thực tế thay vì chỉ kiểm tra annotation.

## 12. TTL, eviction và write-through có mâu thuẫn không?

Không. Write-through quyết định **đường ghi**; TTL/eviction quyết định **vòng đời entry**. Một entry vừa được write-through vẫn có thể:

- Hết hạn do TTL theo chính sách.
- Bị eviction khi cache đầy hoặc chính sách quản lý bộ nhớ quyết định.
- Bị xóa bởi invalidation do một nguồn phụ thuộc khác thay đổi.
- Không được cache nếu kích thước quá lớn hoặc quy tắc admission loại trừ.

Khi entry biến mất, lần đọc kế tiếp phải load từ nguồn hoặc phục vụ theo chính sách của hệ thống. Vì vậy write-through không hứa “mọi lượt đọc sau luôn hit”.

**Write amplification:** nếu một sản phẩm được ghi 10.000 lần nhưng chỉ đọc 10 lần, write-through thêm nhiều thao tác cập nhật cache ít được dùng. Trường hợp này có thể cân nhắc write-around hoặc chỉ invalidate. Ngược lại, một giá trị được ghi hiếm và đọc hàng triệu lần có thể đáng được cập nhật cache chủ động.

### Negative caching và thao tác DELETE

Nếu cache có entry “không tồn tại” (negative cache), việc tạo bản ghi mới phải invalidate/đổi entry âm để tránh trả 404 lỗi thời. Khi xóa sản phẩm, không thể giữ nguyên payload cũ chỉ vì trước đó write-through luôn dùng `put`:

- Có thể xóa cache key, hoặc ghi tombstone có version và TTL phù hợp.
- Tombstone giúp ngăn write/load cũ tái tạo bản đã xóa trong một số kiến trúc, nhưng cần thiết kế monotonic version và giới hạn dung lượng.
- Nếu xóa một entity ảnh hưởng danh sách/tổng hợp, phải xử lý các key dẫn xuất.

Tránh cache kết quả quyền truy cập như “forbidden” dùng chung giữa người dùng khi key không phân biệt phạm vi quyền.

## 13. Tính chi phí đồng bộ khi quyết định triển khai

Giả sử một thao tác cập nhật theo ví dụ **giả định**:

- DB commit mất 15 ms.
- Redis update sau commit mất 3 ms.
- Điều phối và serialization thêm 1 ms.

Thời gian đường ghi tuần tự có thể gần:

\[
T_{\text{write}} \approx T_{\text{DB}} + T_{\text{cache}} + T_{\text{overhead}}
= 15 + 3 + 1 = 19\ \text{ms}
\]

Nếu không phải write-through, ghi DB có thể kết thúc gần 15 ms cộng overhead khác, nhưng sẽ cần cơ chế xử lý cache. Các con số chỉ minh họa; độ trễ mạng p95/p99, tranh chấp lock, retry, transaction và độ trễ replica có thể làm kết quả thực khác xa trung bình.

**Một điều nên đo thêm:** đường ghi có thể chậm hơn vài mili giây, nhưng các lượt đọc ngay sau ghi có thể tránh cache miss. Lợi ích ròng phụ thuộc tải đọc, hit rate, phần trăm write dẫn đến read, payload, chi phí DB và độ mới.

| Mục tiêu | Metric đo | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Ghi đồng bộ | `write_latency_p50/p95/p99`, DB commit time, cache publish time | P99 tăng khi Redis chậm hoặc mất kết nối |
| Kết quả từng phần | `cache_repair_pending_total`, `repair_age_seconds`, outbox backlog | DB đã commit nhưng cache còn cũ quá hạn |
| Tính đúng đắn | `cache_revision_lag`, số lần đọc stale, lỗi so version | Reader thấy revision thấp hơn nguồn |
| Tải nguồn | DB reads/write, query latency, connection saturation | Retry hoặc miss dồn tải lên DB |
| Hiệu quả cache | Hit/miss, eviction, memory, payload size | Ghi nhiều entry ít bao giờ được đọc |
| Concurrency | Số update chồng lấn, số publish bị từ chối do version cũ | Thứ tự write và retry cần kiểm tra |
| Nhiều replica | Thời gian lan truyền invalidation, số replica thiếu event | L1 trả dữ liệu lỗi thời |

Cần so sánh với baseline cùng workload, kiểm thử cả điều kiện cache lạnh, Redis chậm, DB failover và traffic đột biến. Không đánh giá chỉ theo số lượng `cache.put` thành công.

## 14. Kịch bản kiểm thử bắt buộc

Một write-through implementation có thể vượt qua unit test happy path mà vẫn có lỗi nhất quán. Các kịch bản dưới đây giúp xác minh **hợp đồng viết đã chọn**:

| Kịch bản | Thao tác mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Ghi thành công | DB commit và cache publish đều OK | API trả trạng thái hoàn tất, cache chứa revision phù hợp |
| DB rollback | Constraint hoặc transaction thất bại | Cache không công bố bản chưa commit |
| Cache publish lỗi sau commit | Redis timeout hoặc unreachable | API thể hiện kết quả từng phần; có cơ chế repair/read protection |
| Retry cùng lệnh | Client gọi lại với idempotency key | Không tạo side effect nghiệp vụ trùng |
| Hai writer chồng lấn | Rev 11 publish sau rev 12 | Cache không lùi về rev 11 |
| Loader cũ hoàn tất muộn | Load rev 11, writer commit rev 12 | Loader không đưa rev 11 vào cache dùng chung |
| Multi-instance L1 | Ghi qua replica A, đọc qua B | Phù hợp freshness contract hoặc B đọc nguồn/phiên bản mới |
| Xóa bản ghi | DELETE rồi một loader cũ hoàn tất | Bản đã xóa không xuất hiện lại |
| Cache eviction/TTL | Entry mất ngay sau put | Reader load lại đúng từ nguồn |
| Crash giữa commit và publish | Kill service sau DB commit | Outbox/reconciliation xử lý trạng thái thiếu cache |
| Event replay sai thứ tự | Nhận rev 12 rồi rev 11 | Xử lý idempotent/versioned, không ghi lùi |
| Thay đổi quyền | User mất quyền xem sau update | Cache không bỏ qua authorization |

Dùng fault injection hoặc test có điều khiển thời gian hoàn tất để tái tạo thứ tự race; không thể kiểm chứng bằng cách chạy một số request tuần tự trong môi trường luôn ổn định.

## 15. Tình huống thực tế: đổi quy tắc phí giao hàng

Giả sử dịch vụ tính phí vận chuyển có các rule theo `tenantId + regionId`. Mỗi ngày có hàng trăm nghìn lượt đọc quy tắc, nhưng quản trị viên chỉ sửa vài lần. Quy định nghiệp vụ:

> Sau khi thay đổi rule được xác nhận thành công, mọi lượt tính phí mới phải dùng phiên bản rule hợp lệ trong tối đa 5 giây. Không được chốt đơn bằng giá trị quá cũ.

Một phương án tiếp cận:

1. **DB là nguồn có thẩm quyền:** mỗi thay đổi rule tăng `rulesVersion` trong transaction.
2. **Luồng ghi:** commit dữ liệu và outbox, rồi đồng bộ publish version mới vào Redis; ghi nhận trạng thái nếu publish thất bại.
3. **Luồng đọc:** dùng cache theo `tenantId + regionId + rulesVersion` hoặc cơ chế xác minh version có kiểm soát; không tin vào TTL dài đơn thuần.
4. **Nhiều instance:** nếu có Caffeine L1, cần lan truyền event hoặc kiểm tra version để không phục vụ rule cũ vượt quá 5 giây.
5. **Giới hạn nhất quán:** quyết định chốt đơn có thể cần đọc/xác minh phiên bản hiện hành tại nguồn hoặc dùng snapshot rule được chứng thực bởi nghiệp vụ.
6. **Khôi phục:** consumer outbox retry idempotent theo version, đo `repair_age` và cảnh báo khi độ trễ vượt ràng buộc.

**Tại sao vẫn cần test end-to-end?** Vì thời gian DB commit, Redis update, phân phối event đến L1 và việc client tải bản mới đều ảnh hưởng thời điểm thay đổi thực sự được nhìn thấy. “Đã gọi write-through” chưa đủ làm bằng chứng đáp ứng giới hạn 5 giây.

## 16. Bài thực hành: chọn hợp đồng ghi và xử lý lỗi

Cho một dịch vụ quản lý cấu hình giao diện:

- 100.000 reads/ngày, 200 key tương ứng `tenant + locale`.
- 30 writes/ngày, thao tác đổi nội dung do quản trị viên thực hiện.
- DB là nguồn có thẩm quyền; ứng dụng có ba replica, dùng Redis chung và Caffeine L1.
- Khi người quản trị nhận thông báo “đã áp dụng”, người dùng phải nhìn thấy cấu hình mới trên mọi replica trong tối đa 10 giây.
- Redis thỉnh thoảng timeout trong 2 giây; các replica có thể mất kết nối event ngắn hạn.

**Câu hỏi:**

1. Write-through theo đường DB commit → Redis update có thể đem lại lợi ích gì với workload này?
2. Nếu DB đã commit nhưng Redis timeout, API được phép nói gì và không được nói gì?
3. Vì sao chỉ cập nhật Redis vẫn chưa đủ bảo đảm các instance Caffeine L1 thấy giá trị mới?
4. Nếu writer A commit rev 20, writer B commit rev 21 nhưng A publish muộn hơn, cache phải xử lý ra sao?
5. Lựa chọn một cách phục hồi khi service crash sau DB commit và trước Redis update.
6. Những metric và kịch bản test nào chứng minh mục tiêu “mọi replica trong 10 giây” đã đạt?

### Đáp án gợi ý

- **Lợi ích:** đường ghi cập nhật chủ động giúp các lượt đọc tiếp theo ít phải miss hơn, phù hợp nhóm dữ liệu đọc nhiều và sửa ít; vẫn cần đo write latency và memory.
- **Lỗi Redis:** DB đã commit nên không trả thông điệp sai rằng toàn bộ giao dịch DB bị rollback. Có thể thông báo “nguồn đã lưu, đang đồng bộ”, hoặc trạng thái chưa xác nhận apply theo hợp đồng. Phải bảo đảm đường đọc không phục vụ cấu hình cũ vượt quá 10 giây.
- **Caffeine L1:** mỗi replica có bộ nhớ riêng; cập nhật Redis không tự xóa entry đã nằm trong Caffeine. Cần invalidation đa instance, version check và giới hạn tuổi dữ liệu.
- **Thứ tự revision:** publish revision theo cơ chế atomic compare-and-set; yêu cầu rev 20 không ghi đè rev 21. Dữ liệu cũ từ loader cũng phải qua cơ chế bảo vệ.
- **Khôi phục:** ghi outbox trong transaction DB và có consumer retry/invalidation; replay idempotent, có metric backlog và ngăn event cũ ghi lùi.
- **Kiểm chứng:** đo thời gian từ commit đến thời điểm mỗi replica đọc được revision mới; kiểm tra cache mismatch, stale age, failover, timeout Redis, event bị mất và tranh chấp writer.

### Bảng quyết định triển khai

Hãy điền cho hệ thống của bạn trước khi viết code:

| Câu hỏi | Quyết định cần ghi lại |
| --- | --- |
| Nguồn nào có thẩm quyền? | DB/bản ghi/transaction cụ thể |
| Sau mốc nào ghi được xem là hoàn tất? | DB commit? Cache publish? Tất cả reader nhìn thấy version mới? |
| Có cần trạng thái partial success không? | API response, idempotency key, cách client truy vấn |
| Cache nào nhận bản mới? | Redis, từng instance Caffeine, các key dẫn xuất |
| Cơ chế ngăn write cũ ghi đè là gì? | Revision, CAS/fencing, kiểm tra monotonic |
| Khi publish lỗi hoặc crash thì sao? | Outbox, retry, reconciliation, read fallback |
| Độ mới cho phép là bao lâu? | Chỉ tiêu theo nghiệp vụ và đường đo thực tế |
| Khi nào hết hạn/eviction? | TTL, capacity, cảnh báo và cold miss |
| Đo thành công bằng gì? | Latency, load, revision lag, stale, lỗi và memory |

## Kết luận

**Write-through** đặt trách nhiệm ghi nguồn và cập nhật cache vào một đường xử lý có hợp đồng xác nhận rõ ràng. Nó đặc biệt phù hợp khi dữ liệu được đọc lặp lại nhiều lần và việc chủ động đưa bản mới vào cache có lợi hơn chờ lần đọc sau nạp lại. Tuy nhiên, **ghi đồng bộ hai thao tác không đồng nghĩa với một giao dịch nguyên tử giữa DB và Redis**, cũng không tự đồng bộ Caffeine giữa nhiều replica.

Thiết kế tốt phải chỉ rõ DB commit, điểm xác nhận cache, phản hồi khi thành công một phần, xử lý thứ tự cập nhật, invalidation của các bản sao, cơ chế phục hồi và khả năng đo độ mới. Những quyết định đó giúp cân bằng mục tiêu giảm độ trễ đọc/tải nguồn với yêu cầu tính đúng đắn và chi phí vận hành của hệ thống cache.
