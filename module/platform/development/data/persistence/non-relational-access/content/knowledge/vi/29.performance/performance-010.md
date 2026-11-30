# Tối ưu với điều kiện vẫn đáp ứng yêu cầu đúng và bền vững của dữ liệu

## 1. Đặt hiệu năng trong hợp đồng dữ liệu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Mỗi hệ quản trị có cách tổ chức dữ liệu, mô hình nhất quán, cơ chế ghi bền và mức hỗ trợ giao dịch khác nhau. Khi chọn driver, chỉ mục, mô hình truy vấn, cache, batch hay chiến lược mở rộng, mục tiêu không phải đơn giản là làm thao tác nhanh hơn; kết quả vẫn phải **đúng** theo quy tắc nghiệp vụ và **bền vững** theo mức đã cam kết.

Ví dụ dịch vụ đặt hàng đọc tồn kho từ cache trong 2 ms thay vì MongoDB trong 20 ms. Nếu cache trả số lượng cũ và dịch vụ chấp nhận hai đơn hàng cuối cùng cho cùng một sản phẩm, tốc độ cao hơn đã đổi lấy lỗi nghiệp vụ. Tương tự, API trả HTTP 200 ngay khi ghi vào bộ nhớ đệm Redis có thể rất nhanh, nhưng nếu dữ liệu chưa đạt mức lưu bền yêu cầu, một lần tắt máy có thể khiến lời xác nhận đó mất giá trị.

Một cách đặt mục tiêu có thể kiểm chứng:

> **Giảm p95 của API tạo đơn xuống dưới 200 ms ở tải dự kiến, trong khi không bán vượt tồn kho, không trừ tiền hai lần khi retry và không xác nhận đơn hàng trước khi trạng thái đơn đã đạt mức ghi bền đã thống nhất.**

Các số liệu trong ví dụ là giả định để luyện tập, không phải tiêu chuẩn chung.

Sau bài học, người học có thể:

- Chuyển khái niệm “đúng dữ liệu” và “bền vững dữ liệu” thành các bất biến cùng mức bảo đảm có thể kiểm tra.
- Phân tích tác động đến correctness, consistency và durability khi đổi cache, read/write concern, consistency level, transaction, retry hay batch.
- Chọn chiến thuật tối ưu phù hợp với MongoDB, Redis, Cassandra, Neo4j và quan hệ giữa các kho dữ liệu.
- Đo kết quả và kiểm thử lỗi để xác nhận một thay đổi hiệu năng vẫn đáp ứng hợp đồng dữ liệu.

## 2. Phân biệt các thuộc tính cần bảo vệ

**Tính đúng (correctness)** là việc dữ liệu và kết quả thao tác tuân thủ quy tắc nghiệp vụ: tồn kho không âm, số dư không bị trừ hai lần, một đơn không chuyển từ CANCELLED về PAID trái quy tắc. Có hệ quản trị lưu và đọc dữ liệu “nhất quán” theo cơ chế của nó nhưng ứng dụng vẫn sai vì thiếu kiểm tra cạnh tranh hoặc xử lý retry không đúng.

**Tính nhất quán quan sát được (consistency)** xác định các bản đọc ở những thời điểm và node khác nhau được phép thấy giá trị nào. Ví dụ: đọc được dữ liệu đã cam kết nhưng có thể cũ; đọc lại chính lần ghi của mình; hoặc cần một thao tác đọc/ghi có tính tuyến tính hóa trong phạm vi hỗ trợ. Consistency là một phần của hợp đồng đúng dữ liệu, không phải từ đồng nghĩa tuyệt đối với correctness.

**Tính bền vững (durability)** trả lời: sau khi hệ thống thông báo ghi thành công, dữ liệu còn được giữ qua những loại sự cố nào? Ghi vào RAM, ghi vào log trên đĩa, được nhiều replica xác nhận và có bản sao lưu/phục hồi là những mức khác nhau. Có backup không có nghĩa mọi thay đổi được xác nhận đều đã an toàn.

**Tính nguyên tử (atomicity)** là một đơn vị thay đổi hoặc được áp dụng trọn vẹn, hoặc không được áp dụng. Atomicity của một document không tự mở rộng thành transaction giữa hai document, hai collection hay hai database độc lập.

**Khả năng chịu lỗi và phục hồi** là mức đáp ứng khi node, mạng, tiến trình hoặc cả vùng triển khai gặp sự cố. Một ghi đã được xác nhận theo cấu hình nhất định không đồng nghĩa tồn tại trước mọi thảm họa; cần định nghĩa miền lỗi và mục tiêu phục hồi (RPO/RTO).

| Yêu cầu nghiệp vụ | Bất biến hoặc quan sát bắt buộc | Ví dụ kiểm chứng |
| --- | --- | --- |
| Không bán quá tồn kho | Mọi lần giữ hàng thành công phải thỏa available ≥ 0; tổng hàng giữ không vượt nguồn hàng | Nhiều client đặt cùng SKU song song |
| Chống lặp thao tác | Cùng requestId chỉ có một hiệu ứng nghiệp vụ | Gửi lại yêu cầu sau timeout hoặc mất phản hồi |
| Đọc sau ghi | Người vừa đổi địa chỉ thấy địa chỉ mới trong luồng xác nhận | Viết xong rồi đọc qua replica hoặc cache |
| Bền vững đơn hàng | Đơn được báo tạo thành công không mất sau các sự cố đã đưa vào hợp đồng | Tắt tiến trình, failover node sau ACK |
| Lịch sử sự kiện | Mỗi thay đổi trạng thái quan trọng có thể đối soát hoặc phát lại | Đứt mạng giữa commit và publish event |
| Phân tích thống kê | Được phép chậm vài giây nhưng không được làm sai nghiệp vụ đặt hàng | So sánh báo cáo eventual với dữ liệu nguồn |

Không cần bắt mọi màn hình đọc dữ liệu mới nhất hoặc bắt mọi ghi đồng bộ với mọi hệ thống bên ngoài. Cần chỉ rõ **ở nơi nào** dữ liệu cũ được chấp nhận, **trong bao lâu**, **ai** chịu trách nhiệm sửa sai và **lúc nào** dữ liệu được coi là đã cam kết.

## 3. Xác lập hợp đồng trước khi tối ưu

Trước khi thay cấu hình driver hoặc cách lưu dữ liệu, lập bảng cho từng loại thao tác:

| Thao tác | Tính đúng không thể giảm | Độ mới chấp nhận được | Yêu cầu bền vững | Được phép tối ưu |
| --- | --- | --- | --- | --- |
| Giữ một món hàng | Không trừ tồn kho dưới 0; retry không giữ hàng hai lần | Quyết định dựa trên trạng thái đã được cập nhật nguyên tử | Ghi nhận giữ hàng trước khi báo thành công | Conditional update, chỉ mục, giảm số lần gọi |
| Xem danh sách sản phẩm | Không hiển thị sai định danh hoặc giá nếu giá dùng để thanh toán | Có thể cũ vài giây theo chính sách | Có thể tái tạo cache từ nguồn | Redis cache, phân trang, precompute |
| Thanh toán | Không tạo hai lần thu tiền cho cùng yêu cầu | Cần trạng thái đủ mới để quyết định | Có thể truy vết qua sự cố | Idempotency, transaction/outbox, giới hạn retry |
| Cập nhật quan hệ gợi ý | Quan hệ graph tuân thủ ràng buộc ứng dụng | Có thể cập nhật trễ | Phục hồi được từ event hoặc nguồn dữ liệu | Ghi bất đồng bộ, batch vào Neo4j |
| Báo cáo hoạt động | Tổng hợp chính xác theo khoảng thời gian và quy tắc đã định | Có thể trễ có đo lường | Dữ liệu đầu vào phải có khả năng phát lại | Cassandra theo truy vấn, tổng hợp nền |

Với mỗi mục, ghi rõ **phạm vi** (một bản ghi, một phân vùng, một transaction, một vùng dữ liệu hay toàn hệ thống), **điều kiện thành công** và **hành vi khi không chắc lần ghi đã thành công**. Đây là đầu vào để đánh giá mọi đề xuất giảm độ trễ.

## 4. Hiểu mô hình bảo đảm của từng NoSQL

### 4.1. MongoDB: atomic document, transaction và read/write concern

MongoDB bảo đảm tính nguyên tử cho một thao tác ghi trên **một document**, kể cả khi thao tác sửa nhiều field trong document đó. Vì vậy, gộp những trường luôn cần cập nhật cùng nhau vào một document có thể giảm nhu cầu transaction nhiều document. Tuy nhiên, document rất lớn, mảng không giới hạn hoặc nhiều thao tác cùng tranh chấp một document sẽ làm thiết kế kém hiệu quả; không nên nhồi tất cả dữ liệu vào một document.

**Write concern** quyết định mức xác nhận ghi. Ví dụ **w: "majority"** chờ đa số thành viên có quyền bỏ phiếu ghi nhận thay đổi theo ngữ nghĩa và cấu hình của replica set, giúp giảm nguy cơ mất acknowledged write khi bầu primary mới. **j: true** yêu cầu xác nhận journal theo phạm vi hỗ trợ; cần hiểu cấu hình journaling và mức bền vững đang cam kết. Đọc **readConcern: "majority"** ưu tiên dữ liệu đã được đa số cam kết nhưng tự nó không bảo đảm mỗi lần đọc đều thấy giá trị mới nhất từ mọi client. Nếu nghiệp vụ cần thao tác đọc tuyến tính hóa cho một document trong điều kiện được hỗ trợ, cần xem xét **readConcern: "linearizable"** và read/write concern phù hợp, chấp nhận chi phí latency và availability.

**Transaction** nhiều document/collection cho phép giữ các thay đổi liên quan trong một đơn vị nguyên tử, nhưng giữ transaction quá lâu làm tăng xung đột và tài nguyên. Khi dùng transaction, thiết kế đường retry, xử lý kết quả commit không xác định và idempotency ở cấp nghiệp vụ. Retryable writes của driver không thay thế khóa idempotency đối với mọi luồng API.

Ví dụ Java với MongoDB synchronous driver: giảm tồn kho bằng **một atomic conditional update**, không thực hiện chuỗi “đọc số lượng rồi tự ghi lại” dễ gặp race condition:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;

public final class InventoryRepository {
    private final MongoCollection<Document> inventory;

    public InventoryRepository(MongoCollection<Document> inventory) {
        this.inventory = inventory;
    }

    public boolean reserve(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }
        return inventory.updateOne(
            and(eq("_id", sku), gte("available", quantity)),
            Updates.inc("available", -quantity)
        ).getModifiedCount() == 1;
    }
}
~~~

Điều kiện **available ≥ quantity** và phép trừ được thực hiện nguyên tử trên cùng document; hai người giữ cùng đơn vị hàng cuối cùng không cùng vượt qua điều kiện. Cần có chỉ mục phù hợp với truy vấn (trong ví dụ **_id** đã có chỉ mục mặc định).

**Giới hạn quan trọng:** đoạn mã bảo vệ bất biến số lượng nhưng **chưa idempotent**. Nếu request thành công ở database rồi client mất phản hồi, chạy lại cùng requestId có thể trừ hàng lần nữa. Trong nghiệp vụ đặt hàng, phải lưu một dấu vết requestId duy nhất cùng kết quả giữ hàng, thường bằng unique constraint và transaction phù hợp, hoặc mô hình document chứa trạng thái giữ hàng và cập nhật nguyên tử; khi retry hãy kiểm tra kết quả đã tồn tại thay vì thực hiện lại một tác động không an toàn.

### 4.2. Redis: atomic command không đồng nghĩa ghi bền

Redis rất phù hợp cho cache, counter ngắn hạn và truy cập key-value có độ trễ thấp. Các lệnh đơn như **INCR** được thực thi nguyên tử trong phạm vi Redis instance đang xử lý; có thể dùng **MULTI/EXEC**, **WATCH** hoặc Lua script cho một số logic nhiều lệnh. Nhưng tính nguyên tử này khác với khả năng khôi phục sau tắt máy.

Chính sách persistence cần được chọn theo dữ liệu:

- **Không bật persistence:** giá trị trong RAM có thể mất khi tiến trình hoặc máy chủ gặp sự cố.
- **RDB snapshot:** hữu ích cho khôi phục snapshot, nhưng những thay đổi sau snapshot gần nhất có thể không có trong file đã lưu.
- **AOF:** ghi lại lệnh thay đổi; chính sách fsync như **everysec** hay **always** đánh đổi chi phí ghi và cửa sổ mất dữ liệu, phụ thuộc cả thiết bị lưu trữ và tình huống sự cố.
- **Replication và WAIT:** giúp yêu cầu chờ một số replica xác nhận đã nhận ghi; **WAIT không biến Redis thành hệ thống giao dịch đồng thuận và không bảo đảm dữ liệu đã fsync hoặc tuyệt đối không mất khi failover**.

Nếu tồn kho, số dư hoặc trạng thái thanh toán cần ghi bền, không mặc nhiên chuyển chúng sang Redis chỉ vì tốc độ tốt. Một kiến trúc thường phù hợp hơn là để Redis làm cache/accelerator, còn dữ liệu quyết định nghiệp vụ nằm ở nguồn có mức consistency và durability rõ ràng.

**Cache-aside** thường hoạt động như sau:

~~~text
READ:  cache hit -> trả dữ liệu theo chính sách cho phép
       cache miss -> đọc nguồn -> đưa vào cache có TTL -> trả

WRITE: cập nhật nguồn với mức xác nhận phù hợp
       -> invalidation hoặc cập nhật cache có kiểm soát
       -> trả kết quả
~~~

Ngay cả khi xóa cache sau ghi, vẫn có race: một reader đã lấy giá trị cũ từ nguồn, writer ghi và xóa cache, rồi reader đưa lại giá trị cũ vào cache. Nếu dữ liệu phải được đọc mới ngay, hãy bỏ qua cache trên đường quyết định nghiệp vụ, dùng cơ chế phiên bản/điều kiện cập nhật cache hoặc thiết kế invalidation có kiểm chứng. TTL giúp giới hạn tuổi lưu trữ thông thường, không tự cung cấp cam kết nhất quán mạnh.

### 4.3. Cassandra: consistency level, bản sao và điều kiện ghi

Cassandra phân phối dữ liệu theo partition và replication factor. Consistency level cho phép chọn số replica phải phản hồi cho một thao tác đọc/ghi. Trong một data center có **RF = 3**, ghi và đọc với **LOCAL_QUORUM** thường yêu cầu hai replica trong data center đó phản hồi; điều này tạo giao nhau giữa tập replica trả lời cho đọc và ghi trong điều kiện mô hình cho phép. Tuy nhiên, lựa chọn **LOCAL_QUORUM** không thay thế mọi ràng buộc đồng thời: Cassandra có mô hình hòa giải theo timestamp, nên các thao tác đọc-sửa-ghi cạnh tranh vẫn có thể gây lost update nếu không thiết kế đúng.

Với thao tác cần kiểm tra điều kiện một cách nhất quán, xem xét **Lightweight Transaction (LWT)** như **INSERT ... IF NOT EXISTS** hoặc **UPDATE ... IF ...** dựa trên cơ chế đồng thuận của Cassandra, chấp nhận chi phí bổ sung. Không dùng điều kiện ghi ở tầng Java kiểu “SELECT rồi UPDATE” như một bảo đảm chống race condition.

Việc tăng tốc ghi bằng giảm consistency level xuống ONE có thể làm giảm chi phí chờ nhưng thay đổi mức quan sát và kháng lỗi. Nếu nghiệp vụ yêu cầu xác nhận từ đa số replica trong data center, mức ONE không đáp ứng hợp đồng đó. Đánh giá **durable_writes**, commit log, lỗi đĩa, timeout, cơ chế read repair và phục hồi trước khi tuyên bố một bản ghi đã bền vững.

Thiết kế **partition key** theo truy vấn giúp tránh truy vấn quét nhiều partition, nhưng đừng gom toàn bộ hoạt động một tài khoản rất nóng vào một partition thiếu giới hạn. TTL phù hợp với dữ liệu có vòng đời xác định, song việc xóa bằng tombstone có chi phí đọc/compaction; TTL không được thay cho quy trình xóa có bằng chứng hoặc các yêu cầu lưu trữ bắt buộc. Batch trong Cassandra cũng không đơn thuần là “gom mọi INSERT lại sẽ nhanh”: batch xuyên nhiều partition có thể tăng tải coordinator và phục vụ mục đích nguyên tử/điều phối khác với bulk ingestion.

### 4.4. Neo4j: transaction cho graph và đọc theo quan hệ nhân quả

Neo4j hỗ trợ transaction ACID cho các thao tác graph trong phạm vi database. Khi tối ưu traversal và ghi quan hệ, cần giữ các thay đổi liên quan trong transaction phù hợp; không tách một thay đổi logic thành hai commit độc lập nếu nghiệp vụ đòi hỏi kết quả cùng thành công hoặc cùng thất bại.

Trong Java, **Driver** có thể dùng chung trong vòng đời ứng dụng, còn **Session** thường tạo ngắn hạn theo đơn vị công việc. Managed transaction của driver có thể chạy lại transaction function khi gặp lỗi tạm thời; vì vậy, callback không nên trực tiếp gọi cổng thanh toán hoặc gửi email không idempotent.

Với cluster, **bookmark** hỗ trợ causal consistency để lần đọc tiếp theo phụ thuộc vào lần ghi trước có thể chờ thấy tiến trình dữ liệu tương ứng, tùy cách truyền bookmark và cấu hình. Nếu chỉ để đọc danh sách gợi ý có thể trễ, việc dùng đường đọc cho phép dữ liệu cũ hơn có thể giảm tải; nếu đang xác nhận một quan hệ vừa tạo, phải giữ mức quan sát mà người dùng được cam kết.

Tối ưu graph nên bắt đầu từ **EXPLAIN/PROFILE**, chỉ mục và ràng buộc cho điểm bắt đầu truy vấn; giới hạn chiều sâu và kích thước kết quả traversal. Một truy vấn graph nhanh nhưng bỏ sót điều kiện lọc quan hệ hoặc trả kết quả từ trạng thái cũ tại thời điểm quyết định sẽ không đáp ứng correctness.

## 5. Những thủ thuật tăng tốc và điều kiện sử dụng an toàn

| Kỹ thuật | Lợi ích dự kiến | Rủi ro với dữ liệu | Điều kiện để chấp nhận |
| --- | --- | --- | --- |
| Cache kết quả đọc bằng Redis | Giảm latency và tải nguồn | Trả dữ liệu cũ, cache invalidation race | Phân loại thao tác được phép stale; cơ chế TTL/phiên bản và đường đọc nghiêm ngặt |
| Bất đồng bộ hóa ghi | API ít phải chờ | Báo thành công trước khi dữ liệu sống qua sự cố | Chỉ xác nhận theo mức bền vững thực tế; dùng hàng đợi/nhật ký có bảo đảm thích hợp |
| Giảm write concern/consistency level | Ít chờ replica hơn | Tăng rủi ro mất ACKed write hoặc đọc cũ | Chỉ khi hợp đồng nghiệp vụ và miền lỗi cho phép |
| Batch và bulk write | Giảm round trip và overhead | Partial success, retry lặp, giao dịch lớn | Theo dõi kết quả từng item; idempotency; giới hạn batch; transaction khi cần |
| Denormalization, precomputed view | Đọc nhanh hơn | Nhiều bản sao bị lệch, khó cập nhật | Nguồn sự thật rõ ràng; event/outbox; đối soát và sửa sai |
| Tăng pool/concurrency | Phục vụ thêm thao tác song song | Tranh chấp, timeout và overload làm latency xấu đi | Đo pool wait, in-flight, p95/p99, tài nguyên database; giới hạn hàng đợi |
| Tăng replica, sharding | Phân tán đọc, lưu trữ và tải | Đọc qua replica có thể chậm cập nhật; cross-shard phức tạp | Chọn routing/consistency đúng, thử failover và kiểm soát hot partition |
| Ghi/đọc với timeout ngắn | Tránh giữ thread quá lâu | Kết quả ghi có thể **không xác định** khi client timeout | RequestId, truy vấn trạng thái và retry an toàn |
| Nén payload và chỉ lấy field cần dùng | Giảm băng thông, giải mã và bộ nhớ | Bỏ sót field dùng để kiểm tra bất biến | Bảo toàn các trường cần cho quyết định và xác nhận |

Không tối ưu dựa trên một phép đo latency đơn lẻ. Ví dụ, giảm p50 trong lúc p99 và số lần mất trạng thái tăng lên là một kết quả không đạt yêu cầu.

## 6. Các tình huống dễ gây sai sau khi tăng hiệu năng

### 6.1. Đọc–sửa–ghi có cạnh tranh

~~~text
Tồn kho hiện tại: 1

Client A: đọc 1
Client B: đọc 1
Client A: ghi 0 -> xác nhận giữ hàng
Client B: ghi 0 -> xác nhận giữ hàng
                 => hai yêu cầu cùng được chấp nhận
~~~

Để tránh lỗi, dùng conditional update nguyên tử, transaction, compare-and-set hoặc cơ chế điều kiện của datastore phù hợp. Khóa chỉ nằm trong một JVM sẽ không giải quyết cạnh tranh khi triển khai nhiều instance.

### 6.2. Timeout không chứng minh ghi thất bại

~~~text
Client gửi ghi -> Database commit -> mạng mất ACK -> Client timeout
                                           |
                                           v
                                     Client retry?
~~~

Nếu retry một lệnh “trừ 100.000 đồng” mà không có requestId bảo vệ, tiền có thể bị trừ hai lần. Với thao tác không idempotent, hãy dùng khóa nghiệp vụ duy nhất và lưu kết quả để retry trả cùng trạng thái; khi trạng thái không xác định, kiểm tra tình trạng đã cam kết trước khi tạo hiệu ứng mới. Đặt deadline tổng, backoff và giới hạn retry để tránh retry storm.

### 6.3. Hai hệ thống không commit cùng lúc

~~~text
MongoDB: lưu đơn thành công
      |
      X (tiến trình chết)
      |
Broker: chưa nhận "OrderCreated"
      |
      v
Cassandra/Neo4j: chưa cập nhật projection
~~~

Gọi database rồi publish sự kiện theo hai bước độc lập có khoảng hở như trên. Nếu dữ liệu phụ thuộc chỉ phục vụ tìm kiếm/báo cáo, một lựa chọn phù hợp là **transactional outbox**: ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction **ở database nguồn**; worker có thể publish lại outbox cho tới khi nhận xác nhận. Consumer phải idempotent, có kiểm tra thứ tự/version và cơ chế đối soát. Outbox bảo vệ khả năng không bỏ sót sự kiện đã ghi trong giao dịch nguồn, nhưng **không tự tạo giao dịch nguyên tử xuyên MongoDB, Redis, Cassandra và Neo4j**; hệ thống vẫn có khoảng thời gian hội tụ.

### 6.4. Cập nhật cache không đúng thứ tự

Ngay cả thao tác **database commit -> delete cache** cũng có thể bị chen bởi reader cũ. Trường hợp bắt buộc đọc mới sau khi cập nhật (ví dụ giá cuối cùng khi chốt thanh toán), quyết định trên dữ liệu nguồn hoặc phiên bản có bảo đảm, thay vì tin một bản cache có TTL.

### 6.5. Acknowledge trước durability

Một hàng đợi trong RAM hoặc một Redis instance không có chính sách persistence phù hợp có thể rất nhanh, nhưng không đáp ứng lời hứa “gửi thành công là không mất”. Nếu API chủ động trả **202 Accepted** cho quy trình bất đồng bộ, phải quy định rõ “đã nhận” nghĩa là gì và trạng thái nào người dùng cần chờ để coi nghiệp vụ hoàn tất. Đổi từ 200 sang 202 không giải quyết vấn đề nếu công việc đã nhận vẫn có thể mất vô dấu.

## 7. Một thiết kế tham chiếu cho dịch vụ đặt hàng

Giả sử ứng dụng Java dùng:

- **MongoDB** làm nguồn trạng thái đơn hàng và tồn kho cần cập nhật nguyên tử/transaction.
- **Redis** cache thông tin sản phẩm phục vụ màn hình duyệt sản phẩm, cho phép dữ liệu cũ trong ngưỡng quy định.
- **Cassandra** lưu dữ liệu sự kiện đã chuẩn hóa để đọc theo thời gian hoặc truy vấn thống kê.
- **Neo4j** lưu quan hệ gợi ý sản phẩm và đường đi giữa các thực thể.

~~~text
               +---------------------+
               | API đặt hàng Java   |
               +----------+----------+
                          |
                    requestId duy nhất
                          |
                          v
      +------------------------------------------+
      | MongoDB: transaction/atomic update      |
      | - Kiểm tra và giữ hàng                   |
      | - Ghi đơn, trạng thái, idempotency key    |
      | - Ghi outbox event                       |
      +----------------------+-------------------+
                             |
                   commit được xác nhận
                             |
                +------------+-------------+
                | Trả kết quả theo hợp đồng|
                +--------------------------+
                             |
                    Outbox publisher
                             |
                        Event broker
                             |
             +---------------+---------------+
             |                               |
     Cassandra projection           Neo4j projection
       (event/history)                (gợi ý)

  Redis cache sản phẩm: đọc nhanh cho màn hình;
  không dùng cache để quyết định giữ tồn kho.
~~~

**Đường ghi quan trọng** có thể tốn thêm chi phí để có bảo đảm đúng: yêu cầu có requestId; thay đổi dữ liệu trong transaction hoặc conditional atomic update; write concern được chọn theo yêu cầu chịu lỗi; sau đó mới trả trạng thái thành công. Nếu client mất kết nối sau commit, cùng requestId phải tra lại trạng thái cũ và không tạo đơn mới. Các tác vụ dựng báo cáo và graph có thể xử lý bất đồng bộ, có giới hạn lag và khả năng phát lại.

**Đường đọc khác nhau có mức bảo đảm khác nhau:** trang sản phẩm được phép cache; trang xác nhận giữ hàng truy vấn nguồn hoặc kết quả đã được commit; báo cáo Cassandra ghi rõ thời điểm cập nhật cuối và không điều khiển quyết định giao dịch; graph suggestion là phép chiếu có thể trễ.

**Ràng buộc kiến trúc:** chỉ dùng một hệ thống là nguồn sự thật cho mỗi bất biến cụ thể. Nếu hai datastore cùng có quyền quyết định việc trừ tồn kho, sẽ cần một cơ chế phối hợp nhất quán bổ sung và chi phí không nhỏ. Với các thao tác liên hệ nhiều dịch vụ, có thể dùng saga và bù trừ, nhưng bù trừ không phải phép đảo ngược hoàn hảo đối với mọi tác động ngoài hệ thống như gửi hàng hoặc thu tiền.

## 8. Đo đồng thời hiệu năng, tính đúng và khả năng sống qua lỗi

### 8.1. Baseline và thử nghiệm thay đổi

1. **Định nghĩa workload.** Ghi số thao tác đọc/ghi, phân bố key nóng/lạnh, kích thước payload, p95/p99 theo API, số instance Java và topology database. Đưa cả truy vấn không có cache hit vào bài thử.
2. **Viết bất biến kiểm tra được.** Ví dụ không có inventory âm; không có hai đơn với cùng requestId được coi là thành công; tổng lượng giữ ≤ nguồn hàng đã ghi nhận.
3. **Đo cấu hình nền.** Ghi mức consistency/durability, cache strategy, transaction, timeout, retry và tỷ lệ lỗi. Đây là đường chuẩn cho mọi so sánh.
4. **Thay từng yếu tố.** Ví dụ thêm cache cho catalog hoặc đổi bulk size; duy trì cùng dữ liệu thử và cùng tỷ lệ tải. Chạy warm-up đủ và đo đến trạng thái ổn định.
5. **Tiêm lỗi và kiểm tra phục hồi.** Tắt tiến trình sau ACK, chuyển primary, ngắt mạng, làm chậm replica/broker, khởi động lại consumer, gửi lại cùng requestId. Đối soát dữ liệu sau khi ổn định.
6. **Đánh giá bằng cả hai chiều.** Chỉ chấp nhận tối ưu khi chỉ tiêu latency/throughput tốt hơn hoặc đạt mục tiêu và toàn bộ bất biến cùng mức bền vững vẫn đạt.

### 8.2. Các chỉ số cần quan sát

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Hiệu năng API | RPS, p50/p95/p99, timeout, tỉ lệ 4xx/5xx | Có cải thiện ở tải thực tế và lúc cao điểm? |
| Tài nguyên | CPU, RAM, GC pause, connection pool wait, in-flight, queue depth | Có đang chuyển nút thắt từ database sang ứng dụng? |
| Database | Query latency, slow query, lock/write conflicts, replication lag, ổ đĩa | Nút nghẽn là truy vấn, tài nguyên hay replication? |
| Đúng dữ liệu | Số lần vi phạm invariant, duplicate effects, lost update, sai số projection | Kết quả thực tế có đúng sau cạnh tranh và retry? |
| Độ mới | Cache age, replica lag, outbox lag, thời gian hội tụ | Dữ liệu đến chậm nhất có vượt hợp đồng không? |
| Độ bền và phục hồi | Ghi được ACK rồi mất, backlog chưa publish, phục hồi/replay, RPO/RTO đo được | Hệ thống có giữ lời hứa khi gặp lỗi đã dự kiến? |

Độ trễ p95/p99 phải được đo ở phía gọi API lẫn tầng database; ghi nhiều dữ liệu hơn vào buffer có thể làm API nhanh tạm thời trong khi thời gian commit thực tế, kích thước backlog hoặc độ trễ projection đang xấu đi.

### 8.3. Ma trận tình huống kiểm thử

| Tình huống | Thao tác thực hiện | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| Nhiều client giữ một sản phẩm còn 1 đơn vị | 100 yêu cầu đồng thời tới cùng SKU | Tối đa một lần giữ thành công; nguồn không âm |
| Mất phản hồi sau commit | Commit xong, cắt mạng trước khi trả ACK | Retry cùng requestId không nhân đôi tác động |
| Failover sau acknowledged write | Ghi với mức bền đã chọn, chuyển node giữ vai trò primary | Dữ liệu đã cam kết tồn tại theo bảo đảm đã công bố |
| Cache bị trễ và cập nhật chen nhau | Cho reader cũ chạy chậm hơn writer | Luồng quyết định nghiệp vụ không dùng giá trị cũ ngoài mức cho phép |
| Consumer dừng 5 phút | Tiếp tục tạo sự kiện, khởi động lại consumer | Projection bắt kịp, không thiếu hoặc lặp hiệu ứng; lag được đo |
| Bùng nổ retry | Database tăng latency, nhiều client timeout | Hàng đợi không vô hạn; request được từ chối/giảm tải theo chính sách |
| Schema hay index đổi | Thực hiện migration dưới tải | Kết quả truy vấn và constraint còn đúng trước và sau triển khai |

Khi đối soát, đừng chỉ đếm bản ghi. So sánh cả **giá trị và quan hệ**: tổng số lượng, trạng thái chuyển tiếp hợp lệ, requestId, version, thứ tự sự kiện, khóa tham chiếu và dữ liệu đã được xác nhận. Dữ liệu bị mất hoặc trùng có thể không lộ ra qua một thống kê tổng đơn giản.

## 9. Bài thực hành: quyết định có nên đổi consistency để giảm độ trễ

Một nhóm vận hành dịch vụ đặt hàng thử ba cấu hình sau. Mục tiêu là **p95 tạo đơn dưới 180 ms** ở lưu lượng mục tiêu, **không oversell**, **mỗi requestId có nhiều nhất một hiệu ứng**, và **không mất những đơn đã xác nhận trong nhóm lỗi failover được đưa vào yêu cầu**.

| Cấu hình | Đường ghi đơn và tồn kho | Đường đọc danh mục | Kỳ vọng cần kiểm chứng |
| --- | --- | --- | --- |
| A — Baseline | MongoDB conditional update/transaction; write concern theo mức chịu lỗi đã định | Đọc MongoDB | Có căn cứ về correctness và durability; latency hiện tại |
| B — Giữ an toàn, tối ưu đường đọc | Giữ nguyên mức ghi và kiểm tra bất biến | Redis cache cho danh mục, còn chốt giá/tồn kho dùng nguồn | p95 của đường duyệt giảm, thao tác chốt đơn vẫn đúng |
| C — Đổi bảo đảm ghi | Hạ write concern hoặc xác nhận trước khi ghi bền | Redis cache | Có thể nhanh hơn nhưng cần đánh giá đã vi phạm yêu cầu xác nhận hay chưa |

**Nhiệm vụ 1:** tạo ít nhất 50 request đồng thời vào một SKU chỉ còn 3 đơn vị. Dùng requestId duy nhất cho từng yêu cầu, sau đó chủ động gửi lại một số requestId. Đo số lần giữ hàng thành công, số requestId có nhiều hơn một hiệu ứng và tồn kho còn lại.

**Nhiệm vụ 2:** chạy cùng workload cho A, B và C. Ghi p50/p95/p99, throughput, cache hit rate, MongoDB write conflict/latency và thời gian chờ connection. Đừng coi một cấu hình đạt yêu cầu chỉ dựa trên p95.

**Nhiệm vụ 3:** làm gián đoạn node/tiến trình sau khi thao tác được xác nhận, rồi đọc lại toàn bộ requestId và kết quả. Phải so sánh dữ liệu đã thực sự được commit, kết quả client quan sát và khả năng phục hồi của hệ thống. Nếu C không đáp ứng điều kiện chịu lỗi, loại C dù nhanh hơn.

**Nhiệm vụ 4:** giả lập consumer cập nhật Cassandra và Neo4j bị dừng, sau đó chạy lại. Kiểm tra projection có hội tụ, xử lý trùng lặp và báo được độ trễ. Đưa thời gian hội tụ tối đa vào tiêu chí chấp nhận đối với trang báo cáo hoặc gợi ý.

**Nhiệm vụ 5:** đề xuất phương án cuối dựa trên bảng kết quả có chứng cứ. Có thể chọn B nếu cache chỉ phục vụ đường đọc được phép stale, các yêu cầu tạo đơn giữ nguyên hợp đồng và toàn bộ test lỗi đạt. Cấu hình nhanh nhất không mặc nhiên là cấu hình đúng nhất.

### Câu hỏi tự kiểm tra

1. Vì sao **readConcern: "majority"** của MongoDB không nên được diễn giải thành “mọi lần đọc đều mới nhất”?
2. Vì sao Cassandra **LOCAL_QUORUM** không tự loại bỏ tất cả race condition trong thao tác đọc–sửa–ghi?
3. Nếu Redis báo lệnh ghi thành công và **WAIT** trả về đủ replica, vì sao vẫn cần cân nhắc persistence và failover trước khi cam kết dữ liệu không mất?
4. Vì sao một transaction được driver tự động retry không nên chứa việc gọi dịch vụ thanh toán không idempotent?
5. Outbox giúp giải quyết khoảng hở nào giữa lưu đơn và publish event? Nó có biến nhiều database khác nhau thành một transaction chung không?
6. Khi tăng throughput nhưng số duplicate và độ trễ projection cùng tăng, những thay đổi nào cần kiểm tra lại trước khi phát hành?

## 10. Nguyên tắc áp dụng khi vận hành

Tối ưu NoSQL cần bắt đầu bằng **hợp đồng dữ liệu**, gồm bất biến, độ mới chấp nhận được, mức bền vững, miền lỗi, khả năng khôi phục và ý nghĩa của ACK. Sau đó mới chọn cách làm nhanh hơn: chỉ mục phù hợp, truy vấn ít dữ liệu, client được tái sử dụng, concurrency hữu hạn, cache cho đường đọc cho phép stale, ghi theo batch có kiểm soát, transaction hoặc thao tác điều kiện khi bắt buộc.

Đối với MongoDB, Redis, Cassandra và Neo4j, hãy dùng đúng ngữ nghĩa của driver và datastore thay vì áp một cấu hình chung. Không đánh đổi một bảo đảm nghiệp vụ ngầm định lấy vài mili giây latency; mọi thay đổi mức nhất quán hoặc bền vững phải được nêu rõ, thử dưới tải đồng thời và sự cố, rồi đo lại bằng cùng các tiêu chí chấp nhận. Một tối ưu chỉ thực sự thành công khi hệ thống **nhanh hơn trong phạm vi dữ liệu vẫn đúng và còn khả năng phục hồi như đã cam kết**.
