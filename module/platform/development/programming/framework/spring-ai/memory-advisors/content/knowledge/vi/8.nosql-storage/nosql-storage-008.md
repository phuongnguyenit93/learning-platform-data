# Chọn JDBC, Cassandra, Neo4j, MongoDB hoặc Redis theo nhu cầu

> **Chương:** Lưu trữ NoSQL  
> **Phạm vi:** Spring AI Memory Advisors — chọn backend cho `ChatMemoryRepository` trong một ứng dụng nhiều lượt dùng `ChatClient`, `ChatMemory` và Advisor. Mục tiêu là lựa chọn theo **dữ liệu, tải, độ bền, quyền truy cập, chi phí và khả năng vận hành** thay vì chọn theo tên công nghệ.

## Mục tiêu bài học

Khi chatbot bước ra khỏi môi trường demo, bạn phải quyết định lịch sử hội thoại được lưu ở đâu. JDBC, Cassandra, Neo4j, MongoDB và Redis đều có thể là lựa chọn trong một kiến trúc Spring AI, nhưng chúng không có đặc tính giống nhau. Một hệ thống chỉ cần vài nghìn cuộc trò chuyện sẽ khác hệ thống phục vụ hàng triệu lượt chat trên nhiều vùng; một hội thoại phải lưu nhiều năm cũng khác bộ nhớ phiên tự hết hạn sau vài giờ.

Sau bài học, bạn sẽ:

1. Giải thích vai trò của `ChatMemoryRepository` và ranh giới với chính sách `ChatMemory`, `MessageWindowChatMemory` cùng `MessageChatMemoryAdvisor`.
2. So sánh JDBC, Cassandra, Neo4j, MongoDB, Redis theo mô hình truy cập, độ bền, khả năng mở rộng, consistency, TTL và chi phí vận hành.
3. Chọn backend bằng một quy trình đặt câu hỏi rõ ràng, đưa ra được lý do cho lựa chọn và giới hạn của nó.
4. Hiểu việc thay repository ảnh hưởng đến dữ liệu, cấu hình và kiểm thử như thế nào nhưng không tự giải quyết bài toán giới hạn context của LLM.
5. Thiết kế bài thử về lưu/đọc/xóa, restart, đồng thời, phân quyền, retention và di chuyển dữ liệu trước khi triển khai thực tế.

**Lưu ý về phiên bản:** ví dụ dưới đây sử dụng abstraction và phong cách API của Spring AI có `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Không mặc định mọi phiên bản Spring AI đều cung cấp starter, implementation repository hoặc cùng cách auto-configuration cho cả năm backend. Khi áp dụng, phải đối chiếu dependency, API, schema và hướng dẫn của đúng phiên bản đang dùng; nếu thiếu adapter phù hợp, cần xây dựng hoặc tích hợp adapter có kiểm thử.

## 1. Chọn backend đúng là chọn cho lớp nào?

Trước khi chọn database, phải trả lời ứng dụng đang muốn **lưu thứ gì**.

```mermaid
flowchart LR
    U["Người dùng + câu hỏi"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory: chính sách"]
    M <--> R["ChatMemoryRepository"]
    R --> DB[("JDBC / Cassandra / Neo4j / MongoDB / Redis")]
    C --> L["ChatModel / LLM"]
    X["Tài liệu / ký ức ngữ nghĩa"] --> V[("Vector Store")]
    V -. "Truy xuất khi cần" .-> C
    T["Transcript nghiệp vụ / audit"] --> TDB[("Kho lưu riêng nếu cần")]
```

| Lớp | Câu hỏi cần trả lời | Phạm vi |
| --- | --- | --- |
| `ChatMemoryRepository` | **Message được lưu và đọc ở đâu?** | Truy xuất theo conversation ID; cơ chế persistence do backend/adapter quyết định |
| `ChatMemory` | **Message nào còn thuộc bộ nhớ hội thoại?** | `add/get/clear` và chính sách, ví dụ cửa sổ giới hạn số message |
| Memory Advisor | **Khi nào lấy history đưa vào prompt và cập nhật bộ nhớ?** | Điều phối trong pipeline `ChatClient` |
| `VectorStore` | **Đoạn thông tin cũ nào liên quan tới câu hỏi hiện tại?** | Embedding và truy xuất ngữ nghĩa; khác việc lấy history theo ID |
| Kho transcript / audit riêng | **Sự kiện nào cần lưu dài hạn để tra cứu, kiểm toán?** | Toàn bộ dữ liệu nghiệp vụ được phép giữ, theo retention và ACL riêng |

Một repository sử dụng Cassandra hay JDBC vẫn có thể được bọc bởi cùng chính sách `MessageWindowChatMemory.maxMessages(10)`. Việc đổi database không tự làm model nhớ được 100 lượt, vì memory có thể chỉ giữ 10 **message**. Cũng không có gì bảo đảm dữ liệu bị cửa sổ loại bỏ còn trong repository đó.

**Ba khái niệm phải giữ riêng:**

- **Persistence:** dữ liệu còn sau restart và có thể khôi phục được.
- **Memory window:** tập thông điệp có thể được giữ/đưa vào ngữ cảnh ở các lượt tiếp theo.
- **Full transcript:** lịch sử đầy đủ theo chính sách nghiệp vụ; nếu yêu cầu, phải thiết kế và vận hành một nguồn dữ liệu có chức năng đó.

## 2. So sánh nhanh năm lựa chọn

| Backend | Phù hợp nhất khi | Điểm mạnh cần khai thác | Điểm phải kiểm tra kỹ |
| --- | --- | --- | --- |
| **JDBC / RDBMS** | Ứng dụng đã có PostgreSQL, MySQL hoặc RDBMS khác; lượng tải vừa đến cao, cần transaction và công cụ vận hành quen thuộc | SQL, chỉ mục, backup, giao dịch và quy trình migration rõ ràng | Tải ghi rất lớn, tranh chấp cập nhật, connection pool, schema/serializer theo Spring AI |
| **Cassandra** | Nhiều lượt ghi, dữ liệu lớn phân tán nhiều node/vùng, truy cập có thể thiết kế theo conversation ID | Mở rộng ngang, ghi phân tán, TTL và mức consistency có thể điều chỉnh | Thiết kế partition và clustering key, hot partition, tombstone, đọc theo thứ tự, vận hành cluster |
| **Neo4j** | Sản phẩm thật sự cần khai thác quan hệ giữa người dùng, cuộc hội thoại, chủ đề và thực thể | Truy vấn quan hệ và các đường đi trong graph | Chi phí mô hình graph cho history tuyến tính, cardinality, index, truy vấn theo thứ tự, adapter tương thích |
| **MongoDB** | Hệ thống đã dùng document DB, message có metadata thay đổi và cách truy cập phù hợp mô hình document | Schema linh hoạt, index, truy vấn theo document, nhiều lựa chọn scale | Thiết kế một document mỗi message hay mỗi conversation, document lớn, transaction/consistency theo topology |
| **Redis** | Bộ nhớ phiên ngắn hạn, cần truy xuất nhanh và TTL rõ ràng, chấp nhận/đã quản lý rủi ro lưu bền | Độ trễ thấp, cấu trúc dữ liệu và cơ chế hết hạn | Eviction, cấu hình persistence/replication, memory cost, mất dữ liệu khi failover hoặc reset, đảm bảo thứ tự |

Đây là **định hướng thiết kế**, không phải bảng xếp hạng hiệu năng tuyệt đối. Hiệu năng còn phụ thuộc schema, adapter `ChatMemoryRepository`, dữ liệu thực, cấu hình hạ tầng và số lượt đồng thời. Ví dụ, một PostgreSQL có chỉ mục tốt có thể đáp ứng rất nhiều phiên chat; Cassandra cấu hình partition không phù hợp cũng có thể chậm và khó vận hành.

### 2.1. Câu trả lời nhanh theo tình huống

- **Đang có RDBMS và chưa chứng minh được nút thắt lưu message:** bắt đầu với JDBC để dùng hạ tầng quen thuộc.
- **Lưu lượng ghi cực lớn, phân tán, đã có năng lực vận hành Cassandra:** khảo sát Cassandra, thiết kế khóa và kiểm thử consistency trước.
- **Nhu cầu chính là truy vấn mạng quan hệ giữa thực thể:** khảo sát Neo4j; đừng chuyển sang graph chỉ vì dữ liệu gọi là “memory”.
- **Ứng dụng đang dùng MongoDB và message có metadata linh hoạt:** MongoDB là ứng viên hợp lý nếu adapter và kiểu lưu đáp ứng readback.
- **Lịch sử chỉ sống ngắn, yêu cầu tốc độ cao và TTL đơn giản:** Redis là ứng viên phù hợp nếu cấu hình durability/eviction khớp cam kết sản phẩm.

## 3. Tám tiêu chí chọn backend trước khi xem công nghệ

Không nên bắt đầu bằng câu hỏi “NoSQL nào nhanh hơn?”. Hãy mô tả yêu cầu theo bảng sau và gắn cho từng tiêu chí một mục tiêu có thể đo.

| Tiêu chí | Câu hỏi làm rõ | Ví dụ yêu cầu |
| --- | --- | --- |
| **Độ bền (durability)** | Mất bao nhiêu lượt chat sau sự cố là chấp nhận được? | Không được mất lượt đã xác nhận; hoặc phiên có thể tạo lại |
| **Thời hạn lưu (retention)** | Dữ liệu phải sống bao lâu và được xóa thế nào? | Session tự hết hạn sau 24 giờ; transcript giữ theo chính sách khác |
| **Mẫu truy cập** | Chủ yếu lấy toàn bộ history theo ID, lấy cửa sổ gần nhất hay tìm kiếm phức tạp? | `get(conversationId)` lấy message theo thứ tự |
| **Quy mô** | Có bao nhiêu conversation đang hoạt động, lượt/giây và dung lượng một message? | Ước lượng p95 tải đọc/ghi khi cao điểm |
| **Tính nhất quán** | Hai request cùng ID có cần xử lý đúng thứ tự tuyệt đối không? | Không được mất lượt hoặc ghi trùng sau retry |
| **Phân vùng & bảo mật** | Có tenant, nhiều người dùng, data residency hoặc quyền xóa không? | Một người không đọc được history của người khác |
| **Đặc tính dữ liệu** | Có text, metadata, tool call, ảnh, âm thanh không? | Phải bảo toàn những trường cần thiết sau serialize/readback |
| **Vận hành và chi phí** | Đội ngũ biết quản trị hệ nào, có budget backup/monitoring không? | Dùng RDBMS hiện có, hoặc dịch vụ managed với SLO rõ ràng |

### 3.1. Ước lượng lưu lượng trước khi chọn

Một mô hình tính thô:

```text
Số message tạo mới/ngày
  ≈ số hội thoại hoạt động/ngày
    × số lượt hỏi-đáp/hội thoại
    × số message cần lưu/lượt

Dung lượng message/ngày
  ≈ số message tạo mới/ngày
    × kích thước trung bình đã serialize

Dung lượng thực tế
  = payload + index + replication + backup + metadata + overhead
```

Ví dụ giả định 50.000 cuộc hội thoại/ngày, mỗi cuộc có 8 lượt, mỗi lượt thường gồm 2 message được lưu: khoảng **800.000 message/ngày** trước khi tính tool message hoặc các nguồn khác. Nếu mỗi message đã serialize trung bình 2 KiB, dữ liệu payload mới vào khoảng 1,6 GiB/ngày, **chưa** bao gồm index, replication, backup và policy cắt bớt history. Đây là phép ước lượng cho lập kế hoạch, không phải số đo hiệu năng hay dung lượng thực tế của bất kỳ backend nào.

Ứng dụng dùng `MessageWindowChatMemory` có thể thay thế/cắt tập message được giữ trong kho, nên **số message tạo ra không đồng nghĩa số message còn lưu**. Hãy đo đường ghi của implementation thực tế trước khi tính dung lượng dài hạn.

## 4. JDBC: mặc định hợp lý cho nhiều ứng dụng Spring Boot

JDBC làm việc với cơ sở dữ liệu quan hệ. Với Spring Boot, đây thường là lựa chọn dễ quản lý khi đội ngũ đã có kết nối datasource, pool, migration, backup và cách giám sát truy vấn.

**Phù hợp khi:** chatbot có quy mô chưa cần phân tán một kho lịch sử cực lớn, ứng dụng đã dùng RDBMS, cần độ bền và quy trình quản trị dữ liệu rõ ràng.

**Điểm mạnh:**

1. Dễ tích hợp vào hạ tầng Spring Boot đã dùng SQL.
2. Có nhiều công cụ giao dịch, backup/restore và migration trưởng thành.
3. Dễ kết hợp với bảng quyền sở hữu conversation ở tầng ứng dụng.
4. Có thể xây chỉ mục theo khóa truy vấn thông dụng nếu schema/implementation cho phép.

**Giới hạn cần thử:** read–modify–write khi nhiều lượt vào cùng conversation, cạnh tranh connection, phân vùng dữ liệu, lịch sử dài, text/tool/media khó serialize, và thay đổi định dạng của repository khi nâng Spring AI.

Một database quan hệ không tự hiểu “ngữ cảnh LLM”; nó chỉ trả dữ liệu mà implementation `ChatMemoryRepository` đã lưu. Transaction của RDBMS cũng không tự bao phủ cuộc gọi `ChatModel` ngoài database.

### Khi JDBC là phương án tốt

Một hệ thống hỏi đáp nội bộ có 2.000 người dùng, backend Spring Boot đã sử dụng PostgreSQL và cần giữ các message gần nhất sau restart. Nếu chưa đo thấy vấn đề về tải, dùng cùng họ hạ tầng SQL để triển khai repository thường giảm chi phí quản trị và rủi ro vận hành.

Đừng kết luận một backend NoSQL sẽ tốt hơn chỉ vì ứng dụng được gọi là AI.

## 5. Cassandra: ưu tiên workload ghi lớn và khả năng phân tán

Cassandra là cơ sở dữ liệu wide-column phân tán, thường được cân nhắc khi khối lượng ghi lớn, cần mở rộng ngang và truy cập theo khóa được thiết kế trước.

**Phù hợp khi:** sản phẩm có rất nhiều message, tải ghi lớn liên tục, hạ tầng phân tán và đội ngũ có khả năng thiết kế partition, quan sát node/replica và xử lý vận hành Cassandra.

Thiết kế cho lịch sử hội thoại cần suy nghĩ về:

- **Partition key:** thường phải nhóm theo định danh hội thoại và, nếu có nhiều tenant, cần bảo đảm khóa/namespace không va chạm. Không dùng conversation ID không được kiểm chứng để vượt quyền.
- **Clustering/order:** xác định cách sắp xếp message theo thời gian hoặc số thứ tự; timestamp cùng độ phân giải chưa chắc là một khóa thứ tự duy nhất.
- **Kích thước partition:** một cuộc hội thoại rất dài hoặc “conversation chung” có thể tạo partition quá lớn/hot. Có thể cần bucket theo giai đoạn nếu ứng dụng yêu cầu.
- **Tombstone và TTL:** xóa/hết hạn nhiều message có thể ảnh hưởng hiệu năng đọc/compaction; phải đo.
- **Consistency level:** chọn mức đọc/ghi phù hợp với yêu cầu nhất quán, replica và latency; không gọi mọi cấu hình Cassandra là nhất quán mạnh.
- **Mutation semantics:** kiểm tra cách adapter cập nhật tập message khi cửa sổ thay đổi; không tự giả định `saveAll` là append-only.

**Ví dụ thiết kế khái niệm** (không phải schema của một Spring AI starter):

```text
partition key: (tenant_id, conversation_id, bucket)
clustering key: (sequence_number)
columns: message_type, payload, created_at, version

Query chính:
  Lấy các message thuộc conversation, đúng thứ tự.
Mutation chính:
  Ghi lượt mới và xử lý các message rời cửa sổ.
```

Cấu trúc chính xác phải phù hợp contract của adapter và cách bạn đọc/ghi. Một hệ thống yêu cầu xóa nhanh cả cuộc hội thoại hoặc giao dịch mạnh xuyên nhiều partition cần đánh giá kỹ chi phí và giới hạn của Cassandra.

**Không nên chọn Cassandra chỉ vì sợ SQL “không đủ scale”** khi chưa có số liệu tải, dự báo tăng trưởng và năng lực vận hành thực tế.

## 6. Neo4j: khi quan hệ là một phần cốt lõi của sản phẩm

Neo4j là cơ sở dữ liệu đồ thị. Nó phù hợp khi bài toán cần truy vấn **mối quan hệ** giữa người dùng, cuộc hội thoại, sự kiện, thực thể, chủ đề hoặc nguồn tri thức.

Ví dụ một trợ lý học tập có các mối quan hệ:

```mermaid
flowchart LR
    U["Người học A"] -->|HAS_CONVERSATION| C["Hội thoại 42"]
    C -->|HAS_MESSAGE| M1["Message 1"]
    C -->|HAS_MESSAGE| M2["Message 2"]
    M2 -->|MENTIONS| T["Spring AI"]
    T -->|RELATED_TO| B["ChatMemory"]
    U -->|PREFERS| J["Ví dụ Java"]
```

Sơ đồ chỉ là mô hình nghiệp vụ minh họa, **không phải cấu trúc lưu nội bộ được cam kết của Spring AI Neo4j repository**.

**Phù hợp khi:** có các truy vấn như “những chủ đề nào người dùng đã học dẫn tới bài hiện tại?”, “những thực thể nào liên kết qua nhiều cuộc hội thoại?” hoặc “quan hệ giữa người dùng, dự án, chủ đề và sự kiện nào cần được khám phá?”.

Nếu nhu cầu chỉ là `get(conversationId)` để lấy 10 message gần nhất, đồ thị thường chưa mang lại lợi thế rõ ràng so với repository đơn giản hơn. Một hệ thống dùng Neo4j cho knowledge graph vẫn có thể lưu chat history trong JDBC/Redis nếu phân tách trách nhiệm mang lại lợi ích.

**Cần đánh giá:** chi phí traversal, truy vấn lịch sử theo thứ tự, index/constraint, số cạnh/nút theo tăng trưởng, phân quyền mối quan hệ và cách adapter `ChatMemoryRepository` tái dựng message đúng role.

Đừng đồng nhất Neo4j với `VectorStore`. Quan hệ đồ thị và tìm kiếm tương đồng bằng embedding là hai cơ chế khác nhau; khả năng vector của một phiên bản sản phẩm cũng không tự thay thế contract của memory repository.

## 7. MongoDB: linh hoạt khi metadata/message phù hợp document

MongoDB thường được cân nhắc khi ứng dụng đã dùng document database, cần cấu trúc document linh hoạt hoặc schema dữ liệu nhiều trường metadata có thể thay đổi.

**Phù hợp khi:** đội ngũ vận hành MongoDB, muốn lưu message cùng metadata trong document và các truy vấn chủ yếu theo conversation ID, thời điểm hoặc những thuộc tính đã lập index.

Hai kiểu mô hình hóa **khái niệm của ứng dụng**:

| Kiểu | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Một document cho một message** | Mỗi bản ghi có conversation ID, sequence, role và payload | Dễ thêm lượt và lập index theo ID/thứ tự; cần truy vấn nhiều document |
| **Một document cho một conversation** | Lịch sử nằm trong mảng message của một document | Thuận tiện đọc cùng lúc nhưng document tăng kích thước, gặp giới hạn kích thước và cạnh tranh cập nhật |

MongoDB có giới hạn kích thước cho một BSON document; vì vậy, mô hình gom một hội thoại có khả năng dài không giới hạn vào một document là rủi ro. **Cách lưu thực tế của adapter Spring AI phải được kiểm tra**, không suy ra từ hai ví dụ tự thiết kế này.

Những câu hỏi cần trả lời:

1. Adapter giữ được role, text, metadata, tool/media references sau serialization không?
2. Có chỉ mục thích hợp cho conversation ID và thứ tự message không?
3. Có cập nhật đồng thời một conversation gây lost update không?
4. Chính sách TTL/retention áp dụng trên bản ghi nào, xóa theo conversation có sạch không?
5. Phần nào cần transaction đa document và cấu hình topology hỗ trợ?

**Giá trị của schema linh hoạt không có nghĩa được phép lưu dữ liệu vô hạn hoặc thiếu kiểm soát.** Vẫn cần version payload, migration, giới hạn kích thước và kiểm thử dữ liệu cũ.

## 8. Redis: memory phiên nhanh nhưng phải nói rõ cam kết độ bền

Redis phù hợp với dữ liệu cần độ trễ truy xuất thấp và thời gian sống rõ ràng, đặc biệt khi ứng dụng muốn quản lý **short-lived conversation memory** hoặc hệ thống đã dùng Redis làm tầng dữ liệu tạm.

**Phù hợp khi:** hội thoại có thể hết hạn, tải truy cập cao, cần TTL hoặc memory cache nhanh; đồng thời doanh nghiệp hiểu rõ rủi ro mất/loại dữ liệu.

Những điều phải quyết định trước:

- **Persistence:** Redis có các cơ chế ghi xuống đĩa tùy cấu hình, nhưng không được giả định mọi cấu hình đều bảo đảm không mất dữ liệu sau sự cố.
- **Eviction:** khi đạt giới hạn bộ nhớ, chính sách eviction có thể loại key dù ứng dụng chưa chủ động gọi `clear`; chính sách triển khai phải phù hợp cam kết lưu.
- **TTL:** key có thể hết hạn khi không còn hoạt động; TTL không tương đương cửa sổ 10 message. Có thể cần reset hạn sử dụng sau mỗi lượt tùy yêu cầu.
- **Replicas/failover:** cần kiểm tra dữ liệu còn đến đâu khi node lỗi hoặc failover; replication không tự thay thế backup và chính sách durability.
- **Thứ tự/đồng thời:** nhiều request cùng conversation cần quy tắc tránh ghi đè hoặc trộn lượt.
- **Chi phí RAM:** kích thước dữ liệu và overhead của cấu trúc Redis ảnh hưởng trực tiếp chi phí.

Ví dụ chính sách:

```text
Ứng dụng hỗ trợ khách trong lúc duyệt sản phẩm
- Mỗi conversation tồn tại tối đa 24 giờ kể từ hoạt động gần nhất.
- Không cam kết dùng history này làm hồ sơ kiểm toán.
- Người dùng được thông báo phiên sẽ hết hạn.
- Thông tin cần lưu lâu hơn nằm ở hệ thống nghiệp vụ riêng.
```

Đây là trường hợp Redis đáng xem xét. Nếu một hệ thống bắt buộc không mất bất kỳ lượt đã xác nhận nào, đừng mặc định Redis là nơi lưu duy nhất chỉ vì nó rất nhanh; đánh giá chính xác cấu hình persistence, chiến lược phục hồi và yêu cầu dữ liệu.

## 9. Cây quyết định thực tế

```mermaid
flowchart TD
    A["Đã có dữ liệu tải và mục tiêu vận hành?"] -->|Chưa| A1["Đo workload, retention, RPO/RTO, chi phí"]
    A -->|Có| B{"Chỉ cần history theo ID?"}
    B -->|Có| C{"Đã có RDBMS đáp ứng SLO?"}
    C -->|Có| J["Ưu tiên khảo sát JDBC"]
    C -->|Không| D{"Ghi rất lớn, phân tán, có năng lực Cassandra?"}
    D -->|Có| CA["Khảo sát Cassandra"]
    D -->|Không| E{"Đã dùng MongoDB và dữ liệu hợp document?"}
    E -->|Có| MO["Khảo sát MongoDB"]
    E -->|Không| F{"Phiên ngắn, TTL rõ và mất dữ liệu nằm trong mức chấp nhận?"}
    F -->|Có| RE["Khảo sát Redis"]
    F -->|Không| J
    B -->|Không| G{"Cần truy vấn quan hệ thực thể/phức tạp?"}
    G -->|Có| NE["Khảo sát Neo4j hoặc kho graph bổ sung"]
    G -->|Không| H["Xem lại bài toán: search, vector, audit hay media?"]
```

Cây này giúp lập **danh sách ứng viên**, không phải thuật toán tự chọn database. Trước khi quyết định phải kiểm chứng adapter Spring AI, dữ liệu thực tế, consistency, khả năng backup/restore, bảo mật và tổng chi phí sở hữu.

### 9.1. Khi nào nên dùng nhiều kho dữ liệu?

Một hệ thống có thể dùng:

- JDBC cho lịch sử hội thoại và quyền sở hữu.
- Redis cho cache/phiên tạm có TTL.
- Neo4j cho knowledge graph hoặc quan hệ giữa thực thể.
- Vector Store cho ký ức ngữ nghĩa.
- Object storage cho ảnh/âm thanh; kho audit theo quy định nghiệp vụ.

Kiến trúc nhiều kho chỉ nên dùng khi mỗi kho có **mục đích và vòng đời rõ ràng**. Việc thêm nhiều database tạo thêm chi phí đồng bộ, phân quyền, backup, xóa dữ liệu và xử lý lỗi. Không cần tạo đủ năm loại chỉ vì có năm lựa chọn.

## 10. Ví dụ Spring AI: giữ API, thay implementation repository

Ví dụ Spring AI dưới đây chỉ sử dụng interface để tránh gắn mã nghiệp vụ với một backend. **Dự án phải cấu hình đúng một bean `ChatMemoryRepository` tương thích**, do starter hoặc cấu hình backend cung cấp.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

Nếu Spring Boot auto-configuration đã đăng ký repository hoặc `ChatClient`, kiểm tra các bean đang tồn tại để tránh trùng/không rõ implementation nào được dùng. Chọn adapter qua dependency và cấu hình phù hợp với **phiên bản Spring AI**, không hardcode tên class repository đoán từ tên backend.

Service gọi model không cần biết repository là JDBC hay MongoDB:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class StudyAssistant {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    StudyAssistant(ChatClient chatClient, ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    String ask(String currentUserId, String conversationId, String question) {
        access.requireOwner(currentUserId, conversationId);

        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Hợp đồng ví dụ của tầng ứng dụng, KHÔNG phải interface của Spring AI.
interface ConversationAccess {
    void requireOwner(String userId, String conversationId);
}
```

Trong hệ thống thật, `currentUserId` phải được lấy từ danh tính đã xác thực ở server. Không cho client tự chọn `userId` hoặc `tenantId` để vượt qua kiểm tra quyền. ID hội thoại nên có tính duy nhất trong phạm vi phù hợp và được gắn với chủ sở hữu trong kho quản lý quyền.

**Đổi repository ≠ đổi chính sách memory:** giữ nguyên cấu hình `MessageWindowChatMemory.maxMessages(12)` sẽ tiếp tục áp dụng chính sách đó. Nếu muốn giữ tất cả message lâu dài, phải thiết kế transcript riêng hoặc chính sách memory phù hợp; thay database không tự giải quyết việc này.

### 10.1. Tại sao không đưa thông số backend vào service?

Đoạn code `StudyAssistant` cần biết `conversationId` và quyền truy cập. Nó không nên cần biết Redis key, Cassandra partition, MongoDB collection hay Neo4j relationship. Phần đó thuộc adapter/repository và hạ tầng. Cách tách lớp giúp thử nghiệm và chuyển backend mà không sửa logic hội thoại ở mọi nơi.

Tuy nhiên, **thay backend vẫn là thay đổi dữ liệu quan trọng**. Bạn phải xác minh semantics lưu/đọc/xóa, sắp xếp message, transaction, serializer, loại message, monitoring, quyền và cấu hình trước khi chuyển trong môi trường thật.

## 11. Ba vấn đề chung không backend nào tự giải quyết

### 11.1. Thứ tự và tính nhất quán khi có nhiều request

Ví dụ hai yêu cầu cùng một conversation:

```text
T1: đọc history [U1, A1]
T2: đọc history [U1, A1]
T1: sinh câu trả lời A2 cho U2
T2: sinh câu trả lời A3 cho U3 mà không thấy U2/A2
T1: ghi memory
T2: ghi memory
```

Cả JDBC, Cassandra, Neo4j, MongoDB và Redis đều có các khả năng kiểm soát đồng thời riêng, nhưng **không backend nào tự bảo đảm trình tự suy luận LLM đúng như hội thoại một luồng**. Nếu nghiệp vụ cần thứ tự tuyệt đối, ứng dụng phải tuần tự hóa request theo conversation hoặc xây cơ chế version/optimistic locking và retry phù hợp.

Điều này càng quan trọng khi `ChatMemory` thực hiện đọc–sửa–ghi một tập message giới hạn. Hành vi của adapter dưới tải đồng thời phải được kiểm thử, không suy từ tài liệu marketing về “high availability” hoặc “atomic”.

### 11.2. Lỗi giữa lời gọi model và thao tác ghi

LLM đã trả lời nhưng repository ghi lỗi: người dùng có câu trả lời, lượt sau lại không có lịch sử. Một transaction database cục bộ không thể rollback câu trả lời đã sinh từ model bên ngoài.

Quy trình xử lý có thể cần:

1. Một `turnId`/idempotency key cho mỗi lượt.
2. Trạng thái đang xử lý, đã có phản hồi, đã lưu thành công hoặc cần đối soát.
3. Retry an toàn khi ghi dữ liệu; tránh nhân đôi message.
4. Quan sát lỗi và kiểm thử khi backend timeout/failover.
5. Chính sách cho trường hợp streaming bị ngắt giữa chừng.

Ở luồng có tool, tuyệt đối không mặc định replay tool có tác dụng phụ chỉ để khôi phục history. Hãy tách event nghiệp vụ khỏi message memory.

### 11.3. Conversation ID không phải giấy phép truy cập

Một người dùng biết hoặc đoán được `conversationId` của người khác không được phép đọc dữ liệu đó. Backend phải kiểm tra quyền **trước** khi gọi `ChatMemory.get/add/clear` hoặc truyền ID vào Advisor. Trong hệ thống multi-tenant, filter ở vector store và kho media cũng phải dùng danh tính do backend xác nhận.

Một repository có thể dùng key theo ID mà không chứa toàn bộ thông tin ownership. Khi đó, cần bảng/quy tắc phân quyền riêng. Không dựa vào prompt để yêu cầu LLM “đừng tiết lộ dữ liệu của user khác” sau khi dữ liệu đã được truy xuất.

## 12. TTL, cửa sổ hội thoại, retention và quyền xóa

Đây là bốn cơ chế rất dễ bị nhầm:

| Cơ chế | Mục đích | Ví dụ |
| --- | --- | --- |
| **TTL** | Hết hạn bản ghi/key sau một khoảng thời gian | Redis key sống 24 giờ; Cassandra row có TTL theo thiết kế |
| **Memory window** | Chỉ giữ số message gần nhất theo chính sách | `MessageWindowChatMemory.maxMessages(12)` |
| **Retention** | Quy định dữ liệu được phép/cần giữ bao lâu | Xóa transcript và event sau thời hạn được phê duyệt |
| **Quyền xóa** | Người có quyền yêu cầu xóa dữ liệu thuộc phạm vi của mình | `ChatMemory.clear(id)` và xử lý các bản sao liên quan |

TTL không biết một message có ý nghĩa với mô hình không; cửa sổ memory không biết dữ liệu đã hết hạn về pháp lý chưa. Một hệ thống có TTL ở repository nhưng chưa có quy trình xóa vector index, media và backup thì chưa hoàn tất bài toán vòng đời dữ liệu.

Nếu cần ghi nhớ sở thích lâu dài ngoài cửa sổ, bạn có thể dùng kho preference được kiểm soát hoặc truy xuất ngữ nghĩa qua `VectorStore`. Tuy nhiên, dữ liệu đó cũng cần provenance, owner, cập nhật và xóa rõ ràng.

### 12.1. Các loại message phức tạp

Một số hội thoại có assistant tool call, tool response, ảnh, âm thanh hoặc metadata tùy biến. Repository/adapter có thể không bảo toàn mọi trường hoặc không hỗ trợ lưu media gốc ở mọi phiên bản.

Khi chọn bất kỳ backend nào, phải kiểm thử **serialize → save → readback → restart → readback** cho các kiểu message thật sự dùng. Với media lớn, thường cần object storage kèm tham chiếu và quyền truy cập riêng. Không kết luận MongoDB lưu JSON, Neo4j lưu property hay Redis lưu chuỗi có nghĩa mọi payload Spring AI sẽ được khôi phục nguyên vẹn.

## 13. Kiểm thử trước khi quyết định công nghệ

Lập bộ kiểm thử chạy **cùng một dữ liệu mẫu và cùng workload** trên các backend ứng viên. Không có số đo công bằng nếu mỗi backend được thử với số connection, replication, thời hạn lưu hoặc query khác nhau.

| Nhóm kiểm thử | Kịch bản | Tiêu chí PASS |
| --- | --- | --- |
| Ghi/đọc cơ bản | Tạo conversation, thêm user/assistant, đọc lại | Đúng ID, role, text, thứ tự |
| Sau restart | Ghi rồi restart service và kết nối lại backend | Dữ liệu còn theo cam kết durability |
| Cửa sổ | Gửi nhiều lượt vượt `maxMessages` | Chính sách giữ/cắt đúng, không nhầm với TTL |
| Đồng thời | Hai request vào cùng ID, nhiều ID khác nhau | Hệ thống phát hiện/kiểm soát lệch thứ tự và lost update |
| Tách biệt quyền | A thử đọc/xóa ID của B | Bị từ chối trước khi truy xuất |
| Dữ liệu đặc biệt | Tool message, metadata, media reference | Chỉ ghi nhận hỗ trợ khi readback đầy đủ |
| Retention/xóa | Xóa một conversation và các bản sao liên quan | Không còn truy xuất trái chính sách; có audit/xác nhận phù hợp |
| Failover | Node/connection lỗi trong lúc gọi | Ứng dụng xử lý được lỗi, không nói đã lưu khi chưa lưu |
| Hiệu năng | Tải đọc/ghi thực tế, nhiều hội thoại, burst | p95/p99 latency, throughput và chi phí đạt SLO |
| Migration | Đọc dữ liệu viết bằng version/adapter cũ | Không mất role, thứ tự hoặc những trường bắt buộc |

Khi đo, lưu metric không nhạy cảm: số lượt, kích thước, latency, lỗi, count message. Hạn chế log nguyên văn prompt, lịch sử, khóa truy cập hoặc thông tin cá nhân.

### 13.1. Thử nghiệm thực hành A — JDBC và Redis

Thiết kế một chatbot demo với 2 cuộc hội thoại A/B, mỗi cuộc 6 lượt. Chạy cùng thao tác trên JDBC và Redis phù hợp phiên bản dự án:

1. Đọc lại từng ID sau mỗi lượt, xác minh history không lẫn nhau.
2. Restart và kiểm tra dữ liệu theo cấu hình persistence.
3. Thử TTL của Redis trong môi trường riêng; phân biệt hết hạn key với giới hạn cửa sổ.
4. Ghi nhận độ trễ, số message còn trong memory và các tình huống lỗi.

**Tiêu chí đạt:** đưa ra quyết định dựa trên yêu cầu lưu và kết quả quan sát; không kết luận Redis “luôn mất dữ liệu” hoặc JDBC “luôn chậm hơn”.

### 13.2. Thử nghiệm thực hành B — MongoDB và dữ liệu nhiều metadata

Tạo các `UserMessage` có metadata minh họa thuộc tính nguồn, tạo lượt chat và đọc lại qua repository adapter. Kiểm tra những trường nào còn nguyên sau restart. Quan sát document/schema và index được adapter sử dụng bằng công cụ quản trị phù hợp.

**Tiêu chí đạt:** biết mức hỗ trợ serializer và không nhầm document tự thiết kế với schema thực tế của repository.

### 13.3. Thử nghiệm thực hành C — Cassandra dưới tải ghi

Dùng các conversation ID khác nhau và một conversation ID có rất nhiều lượt. Đo độ trễ khi một conversation trở thành điểm nóng; quan sát phân vùng, thứ tự và dữ liệu sau khi policy cắt message. Chạy thử mức consistency phù hợp môi trường, sau đó mô phỏng node không sẵn sàng.

**Tiêu chí đạt:** giải thích được tác động của partition design và consistency, thay vì chỉ so throughput tổng.

### 13.4. Thử nghiệm thực hành D — Neo4j và quan hệ thực sự cần thiết

Xây một tập dữ liệu nhỏ gồm người dùng, hội thoại, chủ đề và bài học liên quan. Chạy hai truy vấn: lấy các message mới nhất theo ID và tìm đường liên hệ giữa các chủ đề. So sánh tính cần thiết của graph cho hai bài toán.

**Tiêu chí đạt:** chỉ ra được truy vấn nào hưởng lợi từ graph và truy vấn nào vẫn chỉ là lấy history tuyến tính; nếu dùng adapter memory, cần test readback đúng message.

### 13.5. Thử nghiệm thực hành E — Backend xảy ra lỗi

Giả lập backend ngắt kết nối khi một lượt model đã có phản hồi. Quan sát API trả gì, message nào đã commit, và tác động đến lượt sau. Bổ sung idempotency/retry ở tầng ứng dụng nếu sản phẩm cần đảm bảo không mất/ghi trùng lượt.

**Tiêu chí đạt:** mô tả được điểm mà backend chịu trách nhiệm và điểm mà ứng dụng phải quyết định xử lý.

## 14. Kế hoạch chuyển backend an toàn

Khi hệ thống đã có dữ liệu thật, đổi từ JDBC sang MongoDB hoặc từ Redis sang Cassandra không chỉ là thay dependency:

1. **Chốt hợp đồng dữ liệu:** ID, role, nội dung, metadata, thứ tự, loại message, chính sách cửa sổ, TTL và quyền sở hữu.
2. **Chuẩn bị adapter/schema mới:** kiểm tra API `ChatMemoryRepository` của đúng phiên bản, index, partition, migration và schema initialization.
3. **Chuyển dữ liệu có kiểm tra:** xuất/nhập theo thứ tự, tránh trùng bằng ID/sequence, đối chiếu count và checksum hoặc trường bắt buộc.
4. **Kiểm tra quyền:** xác nhận mọi ID vẫn gắn với chủ sở hữu và tenant đúng; không dùng key mới gây collision.
5. **Kiểm tra chênh lệch:** cùng một conversation phải trả history tương ứng từ hai nguồn, có xử lý khác biệt về TTL và thứ tự.
6. **Chuyển lưu lượng theo từng giai đoạn:** có kế hoạch rollback, chỉ số giám sát, backup và cửa sổ chuyển đổi dữ liệu phù hợp.
7. **Ngừng backend cũ có kiểm soát:** xử lý data retention/xóa, bảo vệ bản sao và tài nguyên liên quan.

Dual write có thể được cân nhắc trong một quá trình migration, nhưng nó tạo nguy cơ một hệ thống ghi thành công còn hệ kia thất bại. Cần cơ chế đối soát, idempotency và quy tắc nguồn sự thật rõ ràng, không mặc định hai kho luôn đồng bộ chỉ vì cùng nhận request.

## 15. Ngộ nhận thường gặp

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “NoSQL luôn nhanh hơn JDBC.” | Phụ thuộc query, schema, tải, index, tài nguyên và triển khai. Phải benchmark công bằng |
| “Cassandra mở rộng ngang nên không cần quan tâm conversation hot.” | Partition rất lớn/hot vẫn tạo nút thắt và ảnh hưởng compaction/đọc |
| “Neo4j là lựa chọn mặc định cho AI memory.” | Graph hữu ích khi bài toán yêu cầu quan hệ; history theo ID thường không cần graph |
| “MongoDB schema linh hoạt nghĩa là không có giới hạn.” | Vẫn có giới hạn document, yêu cầu index, concurrency, migration và serializer |
| “Redis lưu trong RAM nên chắc chắn không bền vững.” | Có các chế độ persistence; cam kết thực tế tùy cấu hình, failover và backup |
| “Redis có TTL thì không cần chính sách memory.” | TTL theo thời gian khác `maxMessages` theo số message |
| “JDBC lưu được tất cả nên có full transcript.” | Memory policy và đường ghi có thể bỏ/cắt message; repository không mặc nhiên là kho audit đầy đủ |
| “Đổi repository sẽ giúp model nhớ nhiều hơn.” | Cách Advisor chọn và đưa context, giới hạn token và chính sách memory vẫn cần xử lý |
| “Cùng conversation ID nghĩa là truy cập hợp lệ.” | Phải xác thực và kiểm tra quyền ở backend |
| “Có backup database là đủ để khôi phục chat đa phương thức.” | Media gốc, vector index và event nghiệp vụ có thể ở các kho khác |
| “Database có transaction là toàn bộ lượt chat nguyên tử.” | Model, tool và repository không nằm tự nhiên trong một transaction phân tán |

## 16. Câu hỏi tự kiểm tra

1. `ChatMemoryRepository` khác `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` ở trách nhiệm nào?
2. Một ứng dụng đang có PostgreSQL, chưa có nút thắt hiệu năng: vì sao JDBC thường là điểm khởi đầu hợp lý?
3. Mẫu truy cập và partition key nào khiến Cassandra phù hợp hoặc gặp rủi ro với một conversation quá lớn?
4. Neo4j có ưu điểm gì khi cần truy vấn quan hệ? Vì sao ưu điểm đó chưa chắc có ích khi chỉ lấy 10 message gần nhất?
5. Hai cách tổ chức message trong MongoDB (một document mỗi message hoặc mỗi conversation) có đánh đổi gì?
6. Những cấu hình Redis nào ảnh hưởng đến TTL, nguy cơ mất dữ liệu và khả năng phục hồi?
7. Vì sao `maxMessages(12)` không đồng nghĩa lưu 12 lượt hoặc 12.000 token?
8. Tại sao việc chuyển database chưa bảo đảm mọi tool response, ảnh và âm thanh đều được lưu đầy đủ?
9. Khi hai request đồng thời cùng một conversation ID, repository cần phối hợp với chính sách ứng dụng như thế nào?
10. Vì sao cần tách history dùng cho LLM với transcript hoặc audit nghiệp vụ dài hạn?
11. Bạn sẽ xây bộ kiểm thử nào để so sánh hai backend trên cùng một workload?
12. Khi chuyển backend đang hoạt động, làm sao giảm nguy cơ mất message, thay đổi thứ tự và lẫn tenant?

**Ghi nhớ:** chọn **JDBC** khi hạ tầng quan hệ đáp ứng nhu cầu và giúp vận hành đơn giản; cân nhắc **Cassandra** khi tải ghi lớn, phân tán và thiết kế khóa phù hợp; **Neo4j** khi truy vấn quan hệ là trọng tâm; **MongoDB** khi dữ liệu và hạ tầng phù hợp mô hình document; **Redis** khi cần phiên nhanh, TTL và cam kết độ bền rõ ràng. Dù chọn backend nào, hãy giữ đúng ranh giới `ChatMemoryRepository` – `ChatMemory` – Advisor, bảo vệ conversation ID theo quyền sở hữu, đo chất lượng truy xuất, giới hạn token/chi phí và thử nghiệm readback, lỗi, đồng thời trước khi đưa vào sản phẩm.
