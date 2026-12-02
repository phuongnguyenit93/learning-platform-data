# Độ trễ, thông lượng, khả năng mở rộng và chi phí truy cập

## 1. Vì sao bốn tiêu chí này quyết định lựa chọn kho dữ liệu?

Khi xây dựng ứng dụng Java, chọn kho lưu trữ phi quan hệ không chỉ là chọn giữa document, key–value, wide-column và graph. Một thiết kế có mô hình dữ liệu hợp lý vẫn có thể thất bại nếu mỗi lần đọc mất quá lâu, hệ thống không xử lý nổi lưu lượng giờ cao điểm, không mở rộng được khi dữ liệu tăng hoặc có chi phí vận hành vượt ngân sách.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, các lựa chọn thường được khảo sát qua **MongoDB, Redis, Cassandra và Neo4j**. Mỗi công nghệ có mô hình dữ liệu, driver, kiểu truy vấn, chỉ mục, bảo đảm nhất quán, giao dịch và cách mở rộng riêng. Bài này tập trung vào bốn đại lượng có liên quan nhưng không thay thế được nhau:

- **Độ trễ (latency):** một thao tác mất bao lâu từ lúc bắt đầu đến khi có kết quả.
- **Thông lượng (throughput):** bao nhiêu thao tác hữu ích được hoàn tất trong một đơn vị thời gian.
- **Khả năng mở rộng (scalability):** hệ thống đáp ứng thế nào khi lưu lượng, dung lượng hoặc số lượng người dùng tăng.
- **Chi phí truy cập (access cost):** tài nguyên và tiền phải trả để thực hiện, duy trì và bảo vệ đường đọc/ghi.

Mục tiêu là biết cách **mô tả workload, đo đúng chỉ số, giải thích nguyên nhân và đưa ra quyết định có điều kiện**, thay vì chọn cơ sở dữ liệu chỉ theo một con số benchmark.

## 2. Độ trễ: người dùng đang chờ điều gì?

### 2.1. Xác định chính xác điểm bắt đầu và điểm kết thúc

Giả sử API \`GET /orders/{id}\` gọi repository MongoDB. Có ít nhất ba phạm vi đo:

| Phạm vi | Tính từ... đến... | Dùng để trả lời |
|---|---|---|
| **Database execution** | Máy chủ nhận và xử lý truy vấn | Truy vấn/index/đĩa trên server có hiệu quả không? |
| **Repository call** | Java bắt đầu gọi driver đến khi ánh xạ dữ liệu xong | Một thao tác lưu trữ thật sự chiếm bao nhiêu thời gian đối với ứng dụng? |
| **End-to-end request** | Client gửi yêu cầu đến khi nhận phản hồi | Người dùng hoặc dịch vụ gọi đang trải nghiệm điều gì? |

Độ trễ từ góc nhìn ứng dụng có thể được phân tích gần đúng thành:

\[
L_{\text{repository}} \approx L_{\text{wait-for-connection}} +
L_{\text{network}} + L_{\text{server}} +
L_{\text{transfer}} + L_{\text{decode/map}}
\]

Trong đó, mỗi thành phần có thể chịu ảnh hưởng của tải, topology, kích thước kết quả và cấu hình. Nếu use case gọi kho dữ liệu nhiều lần theo thứ tự, độ trễ của chúng có thể cộng dồn; nếu gọi song song, thời gian thường bị chi phối bởi nhánh chậm nhất cùng chi phí phối hợp.

Ví dụ minh họa: truy vấn máy chủ mất 4 ms nhưng chờ connection 8 ms, trao đổi qua mạng 6 ms và chuyển đổi dữ liệu 2 ms; repository mất khoảng **20 ms**. Việc chỉ xem chỉ số thời gian thực thi trên server rồi kết luận API “mất 4 ms” là thiếu căn cứ.

### 2.2. Trung bình không đủ: p50, p95, p99

Nếu sắp xếp 1.000 thời gian phản hồi từ thấp đến cao:

- **p50** (median): khoảng 50% mẫu không vượt mức này.
- **p95:** khoảng 95% mẫu không vượt mức này; 5% còn lại có thể chậm hơn.
- **p99:** khoảng 99% mẫu không vượt mức này; phản ánh một phần *tail latency*.

Ví dụ bộ đo có p50 = 12 ms, p95 = 45 ms, p99 = 150 ms. Một truy vấn trung bình có thể nhìn ổn nhưng 1% thao tác rất chậm. Với 10.000 thao tác, khoảng 100 thao tác nằm trong vùng chậm nhất theo phân vị p99; đây là mô tả phân bố quan sát được, không bảo đảm mỗi nhóm 100 thao tác tương lai có đúng một kết quả chậm.

**Service Level Objective (SLO)** nên nói rõ: *“Trong cửa sổ đo 30 ngày, ít nhất 99% yêu cầu tra cứu giỏ hàng hoàn tất dưới 100 ms, tính từ API ingress đến phản hồi.”* Cần bổ sung yêu cầu về tính đúng, tỷ lệ thành công, độ mới của dữ liệu và tải tương ứng. SLO API và SLO repository là hai phạm vi khác nhau.

### 2.3. Vì sao độ trễ tăng đột ngột khi tải cao?

Khi tài nguyên như CPU, connection pool, disk I/O hoặc network tiến gần giới hạn, yêu cầu phải chờ trong hàng đợi. Độ trễ tăng do **queueing** ngay cả khi thời gian xử lý từng lệnh trên server không thay đổi nhiều. Các nguyên nhân điển hình:

1. Truy vấn quét quá nhiều phần tử vì thiếu index hoặc điều kiện lọc không phù hợp.
2. Một vài khóa hoặc phân vùng bị truy cập quá mức (*hot key/hot partition*).
3. Nhiều tác vụ Java chờ connection, thread hoặc event loop bị chiếm dụng.
4. Replica, node hoặc mạng đang bận; truy vấn đi qua nhiều node.
5. Cache miss hoặc rebuild cache làm đường đọc đắt hơn.
6. Phân trang sâu, payload lớn, chuyển đổi đối tượng phức tạp hoặc GC pause.

**Độ trễ là kết quả của cả đường truy cập**, vì thế phải quan sát từ ứng dụng qua driver tới kho dữ liệu.

## 3. Thông lượng: bao nhiêu việc hữu ích được hoàn tất?

Thông lượng thường đo bằng:

- **Requests/second (RPS):** số request API hoàn tất mỗi giây.
- **Operations/second (ops/s):** số thao tác database hoàn tất mỗi giây, cần chỉ rõ đọc, ghi, batch hay lệnh.
- **Bytes/second:** tốc độ dữ liệu truyền qua mạng hoặc ghi/đọc ở tầng lưu trữ.

**Một API request không nhất thiết bằng một database operation.** Ví dụ, để trả lời một request có thể đọc profile, đọc bảng quyền và ghi một sự kiện. Một thao tác batch có thể xử lý 200 tài liệu nhưng chỉ tạo một số lượt đi mạng; driver vẫn có thể phải gửi nhiều lệnh hoặc máy chủ thực hiện nhiều đơn vị công việc.

Phải phân biệt **offered load** (lượng việc đưa vào) với **completed throughput** (lượng việc thực sự hoàn thành). Nếu generator gửi 20.000 request/s nhưng máy chủ chỉ hoàn tất 6.000 request/s và liên tục tăng queue, thông lượng bền vững không phải 20.000 request/s.

### 3.1. Công thức quy đổi workload

Với các loại request \`i\`:

\[
Q_{\mathrm{db}} \approx \sum_i R_i \times A_i
\]

Trong đó:

- \`R_i\`: request/giây của loại \`i\`.
- \`A_i\`: số thao tác database trung bình trên mỗi request loại \`i\`.
- \`Q_db\`: số thao tác database/giây ở mức xấp xỉ.

Nếu có cache, \`A_i\` phụ thuộc tỷ lệ hit/miss và hành vi refresh. Nếu thao tác chạm nhiều partition/nút, cùng số lệnh từ client cũng có thể tạo khối lượng công việc nội bộ rất khác nhau.

**Ví dụ có số liệu giả định:** một dịch vụ chịu tải đỉnh **3.000 request/s**, gồm 70% đọc và 30% ghi:

| Loại request | Số request/s | Database operations/request | Tổng operations/s |
|---|---:|---:|---:|
| Đọc | 2.100 | 2 | 4.200 |
| Ghi | 900 | 1 | 900 |
| **Tổng** | **3.000** | — | **5.100** |

Nếu mỗi thao tác database có kích thước kết quả trung bình 1,5 KiB thì riêng khối lượng dữ liệu phản hồi giả định đã khoảng \`5.100 × 1,5 = 7.650 KiB/s ≈ 7,47 MiB/s\`, **chưa tính** request payload, header, replica traffic và các dữ liệu khác. Phân tích mạng cần đo kích thước thực tế theo từng loại thao tác; không nên dùng một kích thước cho mọi lệnh nếu workload không đồng nhất.

### 3.2. Quan hệ giữa thông lượng, độ trễ và concurrency

Với một hệ thống trong trạng thái ổn định, **định luật Little** cho biết:

\[
N = \lambda \times W
\]

Trong đó \`N\` là số công việc trung bình đang ở trong hệ thống, \`\lambda\` là số công việc hoàn tất mỗi giây và \`W\` là thời gian trung bình mỗi công việc nằm trong hệ thống (tính cả chờ).

Nếu API hoàn tất 3.000 request/s với thời gian trung bình 40 ms thì:

\[
N = 3.000 \times 0,040 = 120 \text{ request đồng thời trung bình}
\]

Đây là quan hệ của **giá trị trung bình** trong một hệ ổn định, không phải công thức dự đoán p99 hoặc số thread/connection cần cấp phát. Nếu thời gian phản hồi tăng lên 200 ms trong khi vẫn giữ 3.000 request/s, số request đang xử lý/chờ trung bình tăng lên khoảng 600. Trên thực tế, số lượng request có thể bị giới hạn bởi thread, queue, pool hoặc cơ chế backpressure, khiến thông lượng giảm và lỗi tăng.

### 3.3. Batch và pipeline không miễn phí

Gom nhiều lệnh có thể giảm số lượt trao đổi mạng:

- **Redis pipelining** gửi nhiều lệnh mà không đợi từng response; giảm ảnh hưởng round trip, nhưng vẫn tiêu thụ CPU, mạng và bộ nhớ queue. Pipelining **không** tự tạo tính nguyên tử cho cả nhóm lệnh.
- **MongoDB bulk writes** có thể giảm overhead và tăng hiệu quả xử lý; cần phân biệt ordered/unordered, lỗi từng phần và tính idempotent.
- **Cassandra prepared statements** giảm chi phí chuẩn bị truy vấn và ràng buộc kiểu tham số; batch trong Cassandra chủ yếu có ngữ nghĩa phối hợp ghi, không mặc định là tối ưu tăng thông lượng, đặc biệt khi gom nhiều partition không liên quan.
- **Neo4j** nên tránh nhiều truy vấn nhỏ liên tiếp cho cùng một công việc duyệt đồ thị; gộp hợp lý vào một truy vấn Cypher có giới hạn giúp giảm số round trip, nhưng phải kiểm tra kế hoạch thực thi.

Kỹ thuật tối ưu phải được đo theo **hoàn thành công việc nghiệp vụ**: batch nhanh hơn trên giấy nhưng có thể làm một lệnh cực lớn gây tăng p99 và nguy cơ hết bộ nhớ.

## 4. Khả năng mở rộng: tăng cái gì, bằng cách nào?

### 4.1. Ba trục cần phân biệt

| Trục mở rộng | Câu hỏi | Rủi ro thường gặp |
|---|---|---|
| **Lưu lượng** | Từ 2.000 lên 20.000 thao tác/s có giữ được SLO? | CPU, index, queue, hot keys, connection pool |
| **Dung lượng** | Từ 100 GiB lên 20 TiB có còn truy vấn hiệu quả? | Index phình to, compaction, backup, phân vùng, migration |
| **Độ phủ/topology** | Nhiều vùng địa lý hoặc chịu lỗi nút/zone thế nào? | Độ trễ liên vùng, replication, quorum, failover, chi phí mạng |

**Vertical scaling (scale up)** là tăng tài nguyên của một máy/nút: CPU, RAM, ổ đĩa và băng thông. Cách này có thể đơn giản nhưng chịu giới hạn máy và giá mỗi mức cấu hình.

**Horizontal scaling (scale out)** là thêm nút. Điều này chỉ cải thiện workload nếu dữ liệu và truy vấn có thể phân phối hiệu quả, hệ thống có cơ chế phân vùng/điều phối phù hợp và không bị khóa nóng hoặc một tài nguyên chung làm nghẽn.

### 4.2. Phân vùng và điểm nóng

Với hệ phân tán, **partition key/shard key** quyết định dữ liệu và công việc được phân bổ như thế nào. Một khóa phân bố lệch khiến một nút chịu phần lớn lưu lượng dù tổng cụm còn dư tài nguyên.

Ví dụ lưu lịch sử lượt xem:

~~~text
Thiết kế dễ bị nóng:
  partition_key = "all-events"  -> mọi lượt xem cùng một phân vùng

Thiết kế có điều kiện:
  partition_key = (account_id, time_bucket)
  clustering_key = (event_time, event_id)
~~~

Mẫu thứ hai có thể phù hợp nếu truy vấn phổ biến là “lấy sự kiện gần đây của một tài khoản”. Tuy vậy, tài khoản cực lớn vẫn có thể tạo hot partition và time bucket cần được chọn theo tần suất truy vấn, tổng kích thước phân vùng và retention. Đây là ý tưởng mô hình hóa, **không phải cấu trúc hợp lệ chung cho mọi cơ sở dữ liệu**.

### 4.3. Bản sao đọc không giải quyết mọi bài toán

Read replicas có thể hỗ trợ phân phối một số lượt đọc, nhưng:

- Tăng replica không luôn tăng năng lực ghi.
- Đọc từ replica có thể có yêu cầu nhất quán/độ mới khác đọc từ primary hoặc từ quorum.
- Mỗi bản sao tăng chi phí lưu trữ, đồng bộ và đôi khi chi phí chuyển dữ liệu.
- Khi failover hoặc mất nút, đường truy cập và độ trễ có thể thay đổi.

Đánh giá mở rộng luôn phải có **ngữ nghĩa đọc/ghi thực tế và kịch bản lỗi**, không chỉ kết quả benchmark khi cụm khỏe mạnh.

## 5. Mô hình lưu trữ ảnh hưởng hiệu năng và mở rộng như thế nào?

Các nhận định dưới đây là **xu hướng dựa trên cấu trúc truy cập**, không phải bảng xếp hạng tốc độ tuyệt đối.

| Kho dữ liệu | Đường truy cập thuận lợi | Khó khăn thường gặp | Điều cần kiểm chứng trước khi chọn |
|---|---|---|---|
| **Redis — key–value và cấu trúc trong bộ nhớ** | Đọc/ghi theo khóa, TTL, đếm, trạng thái tạm | Dung lượng RAM, hot key, payload lớn, persistence/replication, cache invalidation | P99 của các lệnh thực tế, tỉ lệ hit, policy hết hạn/eviction, chi phí RAM và độ bền dữ liệu |
| **MongoDB — document** | Lấy tài liệu theo ID, truy vấn trường có index, đọc dữ liệu lồng nhau cùng một tổng thể | Truy vấn thiếu index, document lớn, aggregation tốn tài nguyên, chọn shard key | Query plan, cardinality, index, working set, replica read concern, cách tăng trưởng dữ liệu |
| **Cassandra — wide-column** | Đọc/ghi theo partition key, truy vấn đã biết trước, phân phối qua nhiều nút | Hot/wide partition, truy vấn lệch khóa phân vùng, tombstones, compaction, consistency level | Partition size, p99 read/write, write amplification, repair/compaction, hệ số replica |
| **Neo4j — graph** | Tìm nút khởi đầu và duyệt quan hệ theo mẫu, đường đi hữu hạn | Duyệt đồ thị quá rộng, nút có bậc rất lớn, truy vấn Cypher chưa tối ưu | EXPLAIN/PROFILE, nhãn/index khởi đầu, độ sâu và số quan hệ duyệt, dung lượng/kiến trúc cụm |

### 5.1. MongoDB: thời gian truy vấn phụ thuộc index và kích thước kết quả

Giả sử một trang cần **50 đơn mới nhất của khách hàng**. Với Java Sync Driver, phần truy vấn có thể trông như sau:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

MongoCollection<Document> orders = database.getCollection("orders");

// Thiết lập index qua migration/provisioning, tránh tạo lại ở mỗi request.
orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("customerId"),
        Indexes.descending("createdAt"),
        Indexes.descending("_id")
    )
);

List<Document> recent = orders
    .find(eq("customerId", customerId))
    .sort(descending("createdAt", "_id"))
    .limit(50)
    .into(new ArrayList<>());
~~~

Trong đó \`database\` là \`MongoDatabase\` đã được cấu hình, còn \`customerId\` là tham số đầu vào. Mã là đoạn minh họa nằm trong phương thức adapter; để chạy được cần đặt vào lớp/phương thức, khởi tạo các biến và thêm dependency driver.

Truy vấn có điều kiện bằng \`customerId\` và sắp xếp theo \`createdAt\`, \`_id\` để có thứ tự ổn định khi nhiều đơn cùng thời điểm. Index ghép nêu trên là **ứng viên cần kiểm tra**, không bảo đảm luôn tối ưu. Dùng \`explain\`, đo \`keysExamined\`, \`docsExamined\`, số tài liệu trả về và độ trễ trước khi kết luận. Dữ liệu trả về nhiều trường không cần thiết có thể khiến chi phí truyền và ánh xạ tăng; projection phù hợp có thể cải thiện.

Khi phân trang sâu, \`skip\` lớn thường tốn công bỏ qua nhiều kết quả. Phân trang theo **cursor/keyset** trên cặp \`(createdAt, _id)\` có thể giảm công việc, nhưng phải thiết kế đúng điều kiện so sánh, thứ tự và tình huống dữ liệu mới chèn vào giữa hai lượt đọc.

### 5.2. Redis: tránh đánh đổi sai giữa tốc độ và tính đúng

Redis phù hợp với dữ liệu có key rõ ràng, ví dụ:

~~~text
Key:   product:8421:summary
Value: { "name": "Sổ tay", "stock": 27 }
TTL:   60 giây
~~~

Đây có thể là **cache** của kho dữ liệu nguồn. Đo mức hiệu quả cần thêm:

- **Cache hit ratio:** tỷ lệ lần đọc tìm thấy dữ liệu hợp lệ trong cache.
- **Cache miss latency:** độ trễ phát sinh khi phải đọc nguồn và làm ấm cache.
- **Staleness:** thời gian dữ liệu cache có thể cũ so với nguồn.
- **Memory/eviction:** tỷ lệ loại bỏ khóa, tăng trưởng bộ nhớ và ảnh hưởng TTL.

Nếu hit rate 95% nhưng 5% miss trùng giờ cao điểm làm nguồn bị quá tải, p99 của API có thể xấu dù p50 của Redis rất thấp. Cần cân nhắc TTL có jitter, giới hạn tải khi cache miss và chiến lược invalidation theo nghiệp vụ.

**Không coi Redis là database bền vững mặc định chỉ vì thao tác trả về thành công:** yêu cầu durability phụ thuộc cấu hình AOF/RDB, replication, cách triển khai và thời điểm lỗi.

### 5.3. Cassandra: thông lượng cao cần mô hình khóa và vận hành phù hợp

Cassandra tổ chức dữ liệu theo partition key; các hàng trong một partition có thể được sắp theo clustering columns. Nếu use case là “đọc 100 sự kiện mới nhất của một khách hàng trong một tháng”, khóa phân vùng \`(customer_id, month)\` và sắp xếp theo thời gian có thể là điểm khởi đầu. Nhưng truy vấn “tìm mọi sự kiện có cùng từ khóa ở tất cả khách hàng” không tự nhiên nếu chưa xây dựng mô hình phục vụ truy vấn đó.

Tối ưu ở Cassandra cần xem xét thêm:

- **Replication factor** và consistency level quyết định số bản sao và mức xác nhận cần thiết.
- **Compaction/tombstones** tác động lên I/O, thời gian đọc và chi phí vận hành.
- **Phân phối partition và kích thước partition** tác động lên khả năng tăng nút.
- **Prepared statements, page size và backpressure** trong Java driver tác động lên tải thật khi truy vấn đồng thời.

Batch across partitions không nên được mặc định coi là cách tăng tốc ghi. Thực nghiệm phải so sánh write đơn lẻ bất đồng bộ có giới hạn concurrency với batch phù hợp ngữ nghĩa.

### 5.4. Neo4j: số nút không nói lên chi phí truy vấn đồ thị

Trong graph database, một truy vấn tìm người dùng theo ID rồi duyệt các cạnh \`FOLLOWS\` hai bước khác hẳn một truy vấn mở rộng không giới hạn từ nút có hàng triệu quan hệ.

~~~cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId
LIMIT 50
~~~

Cần tạo và kiểm tra ràng buộc/index phù hợp cho \`User.id\`, theo dõi execution plan bằng \`EXPLAIN\` hoặc \`PROFILE\`, và giới hạn số kết quả. **LIMIT** hạn chế kết quả trả về nhưng không bảo đảm mọi kế hoạch thực thi đều chỉ duyệt 50 quan hệ; bộ tối ưu, bộ lọc và phép sắp xếp có thể cần nhiều công việc hơn. Trong Java, cần đo cả thời gian nhận và **consume** kết quả vì một số driver trả dữ liệu theo luồng.

## 6. Chi phí truy cập: tính tổng chi phí, không chỉ giá máy chủ

### 6.1. Các nhóm chi phí

**Total Cost of Ownership (TCO)** cho đường truy cập dữ liệu có thể bao gồm:

| Nhóm chi phí | Thành phần cần tính | Ví dụ chi phí bị bỏ quên |
|---|---|---|
| **Compute** | CPU, RAM, instance/node, autoscaling, coordinator | Overprovision để chịu p99 giờ cao điểm |
| **Storage** | Dữ liệu gốc, index, bản sao, log, backup, snapshot | Index lớn hoặc replication factor 3 |
| **I/O và truy vấn** | Read/write units hoặc ops, IOPS, băng thông đĩa | Query quét nhiều dữ liệu hơn số bản ghi trả về |
| **Network** | Kết nối liên vùng, truyền dữ liệu ra ngoài, replication | Đọc cache ở vùng xa, sao chép đa vùng |
| **Vận hành** | Giám sát, bảo trì, backup/restore, upgrade, trực sự cố | Cần quản lý nhiều kho dữ liệu khác nhau |
| **Phát triển và rủi ro** | Migration, testing, kỹ năng đội ngũ, thời gian khắc phục lỗi | Trễ sản phẩm do đường đồng bộ phức tạp |

Đối với dịch vụ managed, nhà cung cấp có thể tính theo dung lượng, node, lưu lượng request, throughput được cấp hoặc tổ hợp các chỉ số. Đối với self-hosted, hóa đơn máy chủ không thể hiện đầy đủ công sức quản trị và xử lý sự cố.

Một mô hình ước lượng ở cấp cao:

\[
C_{\text{month}} \approx C_{\text{compute}} +
C_{\text{storage + replicas + backup}} +
C_{\text{I/O}} + C_{\text{network}} +
C_{\text{operations}} + C_{\text{risk}}
\]

Đây là khung phân tích, không phải một biểu giá cố định. Thành phần rủi ro có thể ước lượng bằng chi phí sự cố kỳ vọng, nhưng cần ghi rõ giả định.

### 6.2. Chi phí trên một công việc hữu ích

Thay vì chỉ hỏi “bao nhiêu tiền cho một triệu command?”, hãy hỏi:

\[
\text{Cost per useful operation} =
\frac{\text{Tổng chi phí trong kỳ}}
{\text{Số tác vụ nghiệp vụ hoàn tất đúng SLO trong kỳ}}
\]

Nếu truy vấn bị retry, phân trang sai, fanout sang nhiều partition hoặc thất bại nhiều lần, số database operations có thể tăng nhưng số tác vụ hữu ích không tăng tương ứng.

**Ví dụ giả định, không phải giá của nhà cung cấp nào:** hai phương án đều đáp ứng đúng nghiệp vụ:

| Chỉ số/tháng | Phương án A | Phương án B |
|---|---:|---:|
| Tổng chi phí (giả định) | 1.200 USD | 1.700 USD |
| Tác vụ hoàn tất đúng SLO | 100 triệu | 160 triệu |
| Chi phí trên 1 triệu tác vụ đạt SLO | 12 USD | 10,625 USD |

Phương án B đắt hơn theo tổng hóa đơn nhưng rẻ hơn trên một đơn vị công việc đạt yêu cầu nếu nhu cầu thực sự sử dụng được dung lượng đó. Khi tải thực tế chỉ 50 triệu tác vụ/tháng và chi phí phần lớn cố định, kết luận có thể đảo chiều. Vì vậy cần tính theo **mức tải hiện tại, tải đỉnh và kịch bản tăng trưởng**.

### 6.3. Cẩn thận với “tối ưu giá” làm tăng chi phí khác

- Nén dữ liệu giảm network/storage nhưng tăng CPU để encode/decode.
- Tăng số index làm đọc nhanh hơn một số truy vấn nhưng tốn dung lượng và công ghi index.
- Tăng TTL cache giảm số lần đọc nguồn nhưng tăng độ cũ dữ liệu; tăng cache size làm tăng RAM.
- Bổ sung replica có thể phục vụ đọc hoặc tăng khả năng chịu lỗi nhưng tăng chi phí đồng bộ.
- Dùng nhiều database chuyên dụng có thể tối ưu từng truy vấn nhưng phát sinh chi phí tích hợp và đồng bộ.

Một lựa chọn tốt cần đáp ứng tính đúng và SLO, sau đó mới so tổng chi phí.

## 7. Quy trình chọn kho dữ liệu từ workload thực tế

### Bước 1: mô tả các đường truy cập quan trọng

Với mỗi use case, ghi lại **khóa đầu vào**, điều kiện tìm, tỷ lệ đọc/ghi, kích thước dữ liệu, độ phức tạp truy vấn, độ mới cần thiết, tần suất và yêu cầu giao dịch. Ví dụ:

| Use case | Truy vấn/ghi | Yêu cầu cần làm rõ |
|---|---|---|
| Xem chi tiết đơn hàng | Đọc theo \`orderId\` | p99, kích thước tài liệu, quyền truy cập, độ mới |
| Xem danh sách đơn của khách | Theo \`customerId\`, thời gian, phân trang | Index, số dòng trả về, chiều sâu phân trang |
| Truy cập phiên đăng nhập | Đọc/ghi theo \`sessionId\`, TTL | Độ trễ, chính sách hết hạn, bảo mật |
| Lưu sự kiện hành vi | Ghi nhiều, đọc theo \`userId + thời gian\` | Tốc độ ghi đỉnh, partition, retention |
| Gợi ý theo mạng quan hệ | Duyệt quan hệ nhiều bước | Độ sâu, fanout, giới hạn tài nguyên |

### Bước 2: đặt ngưỡng không thể đánh đổi

Ví dụ (mọi số liệu dưới đây **giả định cho bài tập**):

- Đọc chi tiết đơn: p99 end-to-end không vượt 120 ms ở đỉnh 3.000 RPS.
- Ghi đơn: không được mất dữ liệu đã xác nhận theo cam kết độ bền được thống nhất.
- Danh sách đơn: trả tối đa 50 bản ghi/trang với thứ tự ổn định.
- Thời gian phục hồi sau sự cố và độ mới của cache được xác định thành chỉ tiêu cụ thể.

Cần đo cả tỷ lệ lỗi; một phương án trả lời rất nhanh do bỏ nhiều yêu cầu lỗi không phải phương án tốt.

### Bước 3: lập phương án ứng viên theo access pattern

Một hướng đánh giá ban đầu:

- **Redis** là ứng viên cho trạng thái truy cập theo key, TTL và cache.
- **MongoDB** là ứng viên cho document được đọc/ghi theo tổng thể, truy vấn trường có index.
- **Cassandra** là ứng viên cho dữ liệu ghi lớn và truy vấn dự kiến theo partition.
- **Neo4j** là ứng viên khi phép duyệt quan hệ là thao tác chính.

Không cần có mặt đủ bốn công nghệ. Cũng phải đưa cơ sở dữ liệu quan hệ hiện có vào tập phương án nếu nó đáp ứng nghiệp vụ với chi phí hợp lý. Chọn thêm kho mới chỉ khi lợi ích đủ bù cho độ phức tạp.

### Bước 4: xây dựng thí nghiệm so sánh công bằng

Giữ các điều kiện sau minh bạch: cùng tập dữ liệu có phân bố giống sản xuất, cùng tỷ lệ request, cùng quy tắc consistency/durability cần đáp ứng, cùng payload, cùng vị trí địa lý hoặc topology tương đương, và cùng cách tính tổng chi phí. Không so tốc độ của Redis chỉ lưu cache với Cassandra phải xác nhận bản sao bền vững rồi tuyên bố một hệ luôn nhanh hơn.

Đo theo thứ tự:

1. **Correctness trước:** dữ liệu trả về, điều kiện ghi, TTL, giao dịch và nhất quán đã đáp ứng yêu cầu chưa?
2. **Warm-up:** driver connection, cache, JIT và index có ở trạng thái được công bố chưa? Đo cả cold-start nếu nó có ý nghĩa vận hành.
3. **Tải cơ bản → tải đỉnh → burst:** tăng dần tải, ghi p50/p95/p99, completed throughput và error rate.
4. **Tải tăng trưởng:** mở rộng kích thước dữ liệu, số partition, số concurrent client và số node; đo thay đổi.
5. **Tình huống lỗi:** mất một node, timeout mạng, chuyển primary, cache miss hàng loạt hoặc compaction; quan sát chức năng và thời gian phục hồi.
6. **Tính tổng chi phí:** node, RAM, disk, replica, I/O, network, vận hành và thời gian xử lý sự cố.

Tạo tải theo **mô hình arrival rate** phù hợp để không che mất tail latency khi server chậm. Nếu công cụ chỉ gửi request mới sau khi request cũ hoàn thành (closed-loop), kết quả có thể không phản ánh đúng tải đến thực tế và gây hiện tượng **coordinated omission**. Cần công bố rõ công cụ, cách sinh tải và cách tính percentile.

### Bước 5: ra quyết định có điều kiện

Không nên cộng điểm một cách tùy tiện rồi cho phép “chi phí thấp” bù cho yêu cầu giao dịch bị vi phạm. Trước tiên loại các phương án **không đáp ứng điều kiện bắt buộc** về tính đúng, bảo mật, độ bền và SLO; sau đó mới so chi phí, độ phức tạp, khả năng vận hành và rủi ro mở rộng của các phương án còn lại.

## 8. Đo ngay tại lớp truy cập Java

Các công cụ điều hành database cung cấp metrics ở phía server, nhưng ứng dụng cần đo thời gian thực tế của **repository call**. Ví dụ dùng Micrometer với port \`OrderStore\`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;

interface OrderStore {
    List<String> findRecentOrderIds(String customerId, int limit);
}

final class TimedOrderStore implements OrderStore {
    private final OrderStore delegate;
    private final Timer readTimer;

    TimedOrderStore(OrderStore delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.readTimer = Timer.builder("data.access.duration")
            .description("Thoi gian doc danh sach don hang")
            .tag("store", "orders")
            .tag("operation", "find_recent")
            .register(registry);
    }

    @Override
    public List<String> findRecentOrderIds(String customerId, int limit) {
        // Timer.record đo cả thời gian chờ, truy vấn và ánh xạ trong delegate.
        // Nếu delegate ném exception, Timer vẫn đo lời gọi đồng bộ này.
        return readTimer.record(
            () -> delegate.findRecentOrderIds(customerId, limit)
        );
    }
}
~~~

Ví dụ chỉ mang tính minh họa cho **repository đồng bộ**; với reactive/non-blocking driver cần đo theo thời gian hoàn tất publisher/stream và kiểm soát ngữ cảnh truyền trace. Timer cần được cấu hình export/distribution phù hợp trong hệ quan sát để suy ra p95/p99; không phải mọi metrics backend đều tự cung cấp phân vị chính xác nếu chưa thiết lập histogram.

Các nguyên tắc khi gắn metrics:

- Tag các giá trị có tập hữu hạn như \`operation\`, \`database\`, \`result\` hoặc \`exception_category\`. **Không** tag \`customerId\`, \`orderId\` hoặc câu truy vấn động vì gây cardinality rất cao và có thể lộ dữ liệu.
- Đo riêng **queue/connection acquisition**, server response và application mapping khi driver hỗ trợ.
- Tách **success, not found, conflict, timeout, failure** khi tính error rate.
- Đo số kết quả trả về, kích thước payload, số round trip và tỷ lệ retry.
- Thêm tracing xuyên API → application → adapter để tìm thao tác chậm, nhưng che thông tin bí mật và dữ liệu nhạy cảm.

Ví dụ \`Timer.record\` ở trên đo cả lời gọi lỗi, song không tự phân loại lỗi. Nếu muốn error metrics riêng, adapter hoặc decorator phải ghi trạng thái bằng nhãn hữu hạn khi exception xảy ra; quan trọng là giữ tính nhất quán của cách đo.

### Cấu hình driver là một phần của kết quả benchmark

Khi so MongoDB/Redis/Cassandra/Neo4j trong Java, cần ghi lại phiên bản driver, cách quản lý client, kích thước connection pool, timeout, retry policy, độ song song, TLS, serialization và việc consume kết quả. Một thiết lập pool quá nhỏ có thể tạo p99 xấu dù database còn dư tài nguyên; pool quá lớn có thể làm server quá tải hoặc tăng số connection không cần thiết.

Đối với mã bất đồng bộ, phải giới hạn số thao tác in-flight bằng semaphore, bounded queue hoặc cơ chế backpressure phù hợp. Phát vô hạn \`CompletableFuture\`/reactive request chỉ chuyển áp lực sang driver và server, không tạo ra thông lượng bền vững.

## 9. Bài toán thực hành: thiết kế đường đọc sự kiện

**Bối cảnh:** Dịch vụ Java nhận 12.000 sự kiện/s vào giờ cao điểm. Mỗi sự kiện trung bình 700 byte ở dạng payload ứng dụng. Chức năng thường xuyên nhất là lấy 100 sự kiện mới nhất theo \`tenantId\` và khoảng thời gian; cần lưu dữ liệu 90 ngày. Thỉnh thoảng có yêu cầu lọc toàn cục theo nội dung, nhưng chưa xác định SLA.

Hãy lập bản thiết kế sơ bộ:

1. Tính lưu lượng payload đầu vào một giây và tổng dung lượng payload thô 90 ngày **nếu duy trì 12.000 sự kiện/s liên tục**.
2. Đề xuất ít nhất hai ứng viên lưu trữ và cách chọn partition/shard key hoặc index cho thao tác “100 sự kiện mới nhất của tenant”.
3. Nêu đường truy cập Java: API/service → port → adapter/driver → database; xác định chỗ đo latency và throughput.
4. Xác định cần đo chỉ tiêu nào ở tải thực tế trước khi chốt công nghệ.
5. Liệt kê những chi phí mà phép nhân số sự kiện với kích thước payload bỏ sót.

**Hướng giải có kiểm tra số học:**

Lưu lượng payload vào:

\[
12.000 \times 700 = 8.400.000\text{ byte/s}
\]

Tức khoảng **8,4 MB/s** theo đơn vị thập phân, hay khoảng **8,01 MiB/s**. Nếu tải đó kéo dài không ngừng trong 90 ngày:

\[
8.400.000 \times 90 \times 24 \times 3600
= 65.318.400.000.000\text{ byte}
\]

Tương đương khoảng **65,3 TB** dữ liệu payload thô (đơn vị thập phân), **chưa** tính index, metadata, replica, compaction, backup hoặc nén. Nếu 12.000 sự kiện/s chỉ là mức đỉnh kéo dài một phần nhỏ thời gian, dung lượng thực phải tính lại bằng đường tải theo giờ/ngày.

**Cassandra** có thể là một ứng viên nếu truy vấn chủ yếu theo tenant và time bucket, với mô hình partition và clustering key hỗ trợ trực tiếp thao tác đọc gần nhất. **MongoDB** cũng có thể là ứng viên nếu cần thêm lọc linh hoạt theo trường, nhưng phải kiểm tra index, thiết kế sharding và chi phí lưu trữ ở quy mô này. **Redis** có thể bổ sung cache kết quả mới nhất khi hợp lý, còn **Neo4j** chỉ có lý do được đưa vào nếu việc duyệt quan hệ giữa sự kiện thực sự là yêu cầu quan trọng.

Yêu cầu lọc toàn cục theo nội dung phải được khảo sát riêng: có thể cần index hoặc một hệ tìm kiếm chuyên dụng; không mặc định rằng cấu trúc tối ưu cho đọc theo tenant cũng tối ưu cho quét văn bản toàn cục.

## 10. Các sai lầm thường làm lệch quyết định

| Cách đánh giá sai | Cách làm có cơ sở |
|---|---|
| Chỉ so **độ trễ trung bình** | Đo p50/p95/p99 theo đúng cấp API và repository, kèm error rate |
| Báo **lượng request gửi vào** như thông lượng | Đo lượng tác vụ hoàn tất có kết quả đúng, queue và giới hạn tải bền vững |
| So workload cache với workload truy vấn disk bền vững | Đặt cùng yêu cầu tính đúng, consistency, durability và topology |
| Coi thêm node là đủ để mở rộng | Kiểm tra partition key, hot key, coordinator, network và giới hạn thiết kế |
| Dùng một bộ dữ liệu nhỏ toàn key ngẫu nhiên | Thử phân bố thực, key nóng, data growth, dữ liệu cũ/mới và cold cache |
| Chỉ tính tiền máy chủ | Tính index, replica, backup, I/O, network, vận hành và xử lý sự cố |
| Tăng concurrency cho tới khi RPS lớn nhất | Tìm ngưỡng vẫn đạt p99, tỷ lệ lỗi, backpressure và chi phí mục tiêu |
| Dùng một lần benchmark làm lời hứa lâu dài | Theo dõi hiệu năng theo phiên bản, dữ liệu, lưu lượng và sự cố vận hành |

## 11. Checklist quyết định cho nhóm phát triển

Trước khi chọn một kho NoSQL để Java truy cập, nhóm nên trả lời được:

- **Workload:** những thao tác đọc/ghi nào chiếm phần lớn lưu lượng, khóa đầu vào là gì và dữ liệu tăng nhanh thế nào?
- **Latency:** p95/p99 ở API và repository phải đạt mức nào, trong điều kiện tải nào?
- **Throughput:** năng lực hoàn tất hữu ích ở peak/burst là bao nhiêu, có giới hạn concurrency và retry không?
- **Scale:** tăng dung lượng, số người dùng và số vùng địa lý ảnh hưởng partition/index/replica thế nào?
- **Correctness:** yêu cầu về transaction, consistency, durability và xử lý timeout có được bảo đảm?
- **Cost:** tổng chi phí theo tháng và chi phí trên tác vụ đạt SLO có chấp nhận được qua các kịch bản tăng trưởng?
- **Evidence:** có kết quả kiểm tra truy vấn, metrics, benchmark và thử sự cố với workload đại diện chưa?

Quyết định tốt nhất là **kho dữ liệu đáp ứng các thao tác thật, tính đúng, SLO và ngân sách trong điều kiện tăng trưởng dự kiến**. Hiệu năng cần được chứng minh bằng đường truy cập của ứng dụng Java và chi phí phải được tính theo công việc hữu ích, không theo các con số tốc độ hoặc giá cả đứng riêng lẻ.
