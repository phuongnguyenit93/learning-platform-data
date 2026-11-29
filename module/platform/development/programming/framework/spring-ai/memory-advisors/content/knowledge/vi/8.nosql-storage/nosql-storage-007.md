# Đối chiếu hỗ trợ loại thông điệp, thứ tự và thời hạn lưu

Trong chương **Lưu trữ NoSQL** của module **SPRING_AI_MEMORY_ADVISORS**, việc thay `InMemoryChatMemoryRepository` bằng MongoDB, Cassandra, Neo4j hoặc Redis có vẻ đơn giản vì các giải pháp đều nằm sau interface `ChatMemoryRepository`. Nhưng khi vận hành chatbot thực tế, chúng có thể khác nhau ở ba điểm quyết định: **lưu được loại `Message` nào**, **đọc lại đúng thứ tự hay không**, và **thông điệp được giữ trong bao lâu**.

Chọn sai repository có thể khiến trợ lý nhớ các cặp hỏi–đáp đơn giản nhưng đánh mất kết quả gọi công cụ, trả lịch sử sai trình tự khi thông điệp có timestamp trùng nhau, hoặc xóa mất những dữ kiện còn cần dùng vì TTL. Bài học giải thích cách đối chiếu các lựa chọn, cấu hình thử, kiểm tra hợp đồng đọc–ghi và xác định phạm vi lưu trữ theo quyền riêng tư, chi phí và tính nhất quán.

> **Phạm vi phiên bản:** các `ChatMemoryRepository` như MongoDB, Cassandra, Neo4j và Redis thuộc dòng **Chat Memory** của Spring AI 1.x–2.x. Từ **Spring AI 2.1.0**, nhóm API `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và các repository tương ứng được **đánh dấu deprecated**, dự kiến loại bỏ ở 3.0.0. Tài liệu khuyến nghị chuyển sang **Session Memory**; ở thời điểm Spring AI 2.1, session repository tích hợp sẵn cho môi trường lưu bền là JDBC, còn các session store NoSQL đang nằm trong kế hoạch phát triển. Mọi ví dụ cần được đối chiếu với phiên bản dependency trong dự án.

## 1. Cần tách ba chính sách khác nhau

Trước khi so sánh NoSQL, hãy phân biệt các lớp liên quan:

| Lớp | Trách nhiệm | Điều không tự bảo đảm |
| --- | --- | --- |
| `ChatMemory` | Quản lý ngữ cảnh hội thoại theo `conversationId`. | Không phải kho ghi đầy đủ mọi tương tác từ lúc bắt đầu. |
| `MessageWindowChatMemory` | Giới hạn cửa sổ, thường bằng `maxMessages`; xử lý loại message cũ. | Không bảo đảm lưu trọn lịch sử dù backend là NoSQL bền vững. |
| `ChatMemoryRepository` | Lưu/đọc những message được Chat Memory giao cho nó. | Không phải repository nào cũng serialize mọi loại message như nhau. |
| `MessageChatMemoryAdvisor` | Đọc ngữ cảnh trước lời gọi `ChatClient`, ghi message sau phản hồi. | Theo vị trí Advisor, có thể không nhìn thấy message công cụ trung gian. |
| `VectorStoreChatMemoryAdvisor` / `VectorStore` | Truy xuất thông tin bằng tìm kiếm ngữ nghĩa. | Không phải bản sao của `ChatMemoryRepository`, không tự đồng bộ mọi message. |
| Chính sách retention/TTL | Quyết định dữ liệu trong kho tồn tại bao lâu. | Không tương đương số message của cửa sổ hoặc hạn sử dụng của prompt. |

Có hai thời gian cần theo dõi độc lập:

1. **Thời gian hiện diện trong prompt:** được quyết định bởi cửa sổ, lượt hội thoại, giới hạn token và quá trình chọn ngữ cảnh.
2. **Thời gian tồn tại tại kho lưu:** được quyết định bởi thiết kế repository, TTL, thao tác xóa, backup và yêu cầu tuân thủ.

Ví dụ một chatbot giữ 12 message gần nhất trong prompt nhưng MongoDB có TTL một ngày. Một lượt mới có thể làm message cũ bị loại khỏi cửa sổ ngay lập tức; mặt khác một cuộc hội thoại tạm ngừng quá một ngày có thể không còn dữ liệu để tiếp tục dù tổng số message chưa vượt 12. Hai điều kiện này tác động theo các cơ chế khác nhau.

## 2. Những loại Message cần đem ra kiểm thử

Spring AI phân biệt message bằng vai trò và cấu trúc. Không phải tất cả được biểu diễn đầy đủ bằng một cặp `role + text`.

| Loại | Ví dụ tình huống | Những gì cần giữ được khi lưu/đọc |
| --- | --- | --- |
| `UserMessage` | Người dùng đặt câu hỏi. | Vai trò, nội dung, metadata phù hợp. |
| `AssistantMessage` thông thường | Trợ lý giải thích hoặc trả lời. | Vai trò, text, metadata được hỗ trợ. |
| `SystemMessage` | Chỉ dẫn tin cậy do ứng dụng thiết lập. | Vai trò và nội dung; cần kiểm soát ai được phép tạo. |
| `AssistantMessage` chứa `toolCalls` | Trợ lý yêu cầu chạy công cụ. | Cấu trúc lời gọi: ID, tên hàm, tham số và vai trò. |
| `ToolResponseMessage` | Kết quả từ một hoặc nhiều công cụ. | ID lời gọi tương ứng, tên công cụ, kết quả và thứ tự. |
| Message đa phương thức | Ảnh/âm thanh hoặc các `Media` khác. | Kiểu dữ liệu, URL/binary tham chiếu và chính sách truy cập. |

Một bài kiểm thử chỉ thêm `UserMessage("A")` rồi đọc lại “A” **chưa đủ** để kết luận repository hỗ trợ đầy đủ tool calling, multimedia hoặc metadata. Cần kiểm tra *round-trip* đối tượng đã lưu: loại message, các trường quan trọng và vị trí trong cuộc hội thoại phải còn chính xác.

### Vì sao tool message đặc biệt?

Một lượt dùng công cụ có thể gồm:

```text
UserMessage(U1)
AssistantMessage(A1: toolCall id="call-17", name="lookupOrder")
ToolResponseMessage(T1: toolCallId="call-17", result="...")
AssistantMessage(A2: lời đáp cuối)
```

Nếu repository chỉ lưu `U1` và `A2`, người dùng vẫn có thể thấy một lời đáp hợp lý; nhưng khi cần audit, khôi phục tool state hoặc tiếp tục agent giữa chừng, những thông tin trung gian đã mất. Nếu chỉ một phía của cặp tool call/response được giữ, request tiếp theo còn có nguy cơ chứa transcript không hợp lệ với nhà cung cấp model.

**Kết luận về hỗ trợ type phải dựa trên cả repository lẫn vị trí Advisor.** Ở cấu hình `MessageChatMemoryAdvisor` nằm bên ngoài vòng `ToolCallingAdvisor` mặc định, Advisor thường chỉ thấy message người dùng và phản hồi cuối; việc kho hỗ trợ tool message chưa chắc đã được thử đến.

## 3. Bảng đối chiếu các repository NoSQL trong Spring AI 2.1

Bảng dưới tập trung vào những khả năng được tài liệu Spring AI công bố. Dấu **“kiểm thử”** nghĩa là không nên tự suy diễn mức hỗ trợ chỉ từ loại database, hoặc tài liệu chưa cam kết đầy đủ contract đó.

| Repository | Lưu trữ / định dạng | Thứ tự đọc lại theo tài liệu | Tool-call / tool-response | TTL hoặc retention |
| --- | --- | --- | --- | --- |
| **`CassandraChatMemoryRepository`** | Bảng time series trong Cassandra, lưu các phiên bản cửa sổ hội thoại. | Timestamp tăng dần (cũ → mới). | **Không lưu** assistant chứa tool calls và `ToolResponseMessage`: lọc bỏ khi save. | Có property TTL cho message; nên cấu hình thời hạn phù hợp. |
| **`MongoChatMemoryRepository`** | Collection tài liệu `ai_chat_memory`. | Timestamp tăng dần. | **Không lưu** hai nhóm message tool nêu trên: lọc bỏ khi save. | TTL theo giây qua Mongo TTL index; mặc định `0` là không hết hạn. |
| **`Neo4jChatMemoryRepository`** | Property graph với các node session, message, tool call/response, metadata/media. | Chỉ số message tăng dần (*message index*). | Có cấu trúc graph dành riêng cho tool call/response; cần thử round-trip theo version cụ thể. | Tài liệu Chat Memory không công bố property TTL tự động tương đương Mongo/Redis; cần thiết kế dọn dẹp riêng. |
| **`RedisChatMemoryRepository`** | Redis Stack, tài liệu JSON và search index. | Timestamp tăng dần. | Cần thử round-trip với phiên bản cụ thể; tài liệu không đưa cùng cam kết như Neo4j. | TTL dạng `Duration`, ví dụ `24h`/`30d`; mặc định không hết hạn. |
| **`CosmosDBChatMemoryRepository`** | Module **ngoài** Spring AI core do nhóm Azure Cosmos DB duy trì. | Phụ thuộc bản module và thiết kế hiện hành. | Kiểm tra tài liệu + contract test của module ngoài. | Đối chiếu TTL và chính sách phân vùng của module ngoài. |

Không có cột nào ở bảng này biểu thị “mọi trường của mọi message đều được bảo toàn”. Đặc biệt, hỗ trợ một loại message **khác** với hỗ trợ đầy đủ mọi metadata tùy chỉnh, nội dung đa phương thức hay những biến thể serialization của SDK provider.

Trong `CassandraChatMemoryRepository`, kho time series có thể giữ dấu vết các cửa sổ đã lưu phục vụ quản trị, nhưng không được mặc định coi đó là bản ghi hội thoại đầy đủ: message bị Advisor bỏ qua, tool message không hỗ trợ, TTL hết hạn và các thao tác xóa vẫn giới hạn dữ liệu có thể khôi phục.

## 4. So sánh cơ chế thứ tự: timestamp và message index

LLM cần lịch sử theo thứ tự logic từ **cũ đến mới**. Điều này không chỉ để hiển thị đẹp: đảo `U2` với `A2` hoặc đảo kết quả tool và lời gọi tool có thể làm phản hồi sai hoặc bị API từ chối.

### 4.1. Repository dựa vào timestamp

Tài liệu Spring AI mô tả Cassandra, MongoDB và Redis trả message theo **timestamp tăng dần**. Đây là thứ tự phù hợp khi mỗi message có mốc thời gian phân biệt.

```text
U1 @ 09:00:00.010
A1 @ 09:00:00.900
U2 @ 09:00:02.105
A2 @ 09:00:03.300
          ↓
get(id): [U1, A1, U2, A2]
```

Nhưng khi hai message có timestamp trùng nhau do độ phân giải thời gian, ghi theo lô hoặc nhiều node ghi đồng thời, **chỉ sắp theo timestamp không luôn đủ để tạo thứ tự tổng xác định**. Cần đọc implementation/giá trị tie-breaker và chạy thử trên database thật.

```text
U1 @ 09:00:00.000
A1 @ 09:00:00.000

Nếu sort chỉ theo timestamp:
[U1, A1] và [A1, U1] đều có cùng khóa sắp xếp.
```

Đừng khẳng định repository “luôn giữ đúng thứ tự gửi” chỉ vì một lần thử trả đúng. Trong hệ thống đòi hỏi ordering nghiêm ngặt, cần có sequence per conversation, event ID có thứ tự hoặc cơ chế serialize write ở tầng ứng dụng, tùy backend.

### 4.2. Repository dựa vào chỉ số message

`Neo4jChatMemoryRepository` công bố trả message theo **message index tăng dần**. Index này biểu thị vị trí logic của message trong hội thoại và tránh phụ thuộc hoàn toàn vào đồng hồ để sắp xếp. Tuy vậy, nếu hai request cùng ghi một cuộc hội thoại song song, cách sinh/cập nhật chỉ số vẫn cần kiểm thử concurrency; kiểu lưu graph không tự bảo đảm không có race condition.

Để nhận biết điểm mạnh/yếu của từng cách:

| Tình huống | Timestamp ordering | Message index ordering |
| --- | --- | --- |
| Các message được ghi tuần tự, timestamp khác nhau | Thường ổn định. | Ổn định khi index được tạo đúng. |
| Nhiều message trùng timestamp | Cần quy tắc phụ; dễ không xác định nếu chỉ sort một trường. | Không phụ thuộc timestamp nếu index là duy nhất và nhất quán. |
| Hai request cùng sửa một conversation | Vẫn có nguy cơ tranh chấp, mất cập nhật hoặc đảo thứ tự. | Vẫn cần xử lý đồng thời và bảo đảm cấp index đúng. |
| Backfill dữ liệu cũ | Phải quyết định timestamp/ID và cách suy thứ tự. | Phải tính chỉ số theo nguồn lịch sử đáng tin. |

### 4.3. Trật tự lượt và thuật toán cửa sổ

`MessageWindowChatMemory` còn có một lớp xử lý khác: giới hạn `maxMessages` và loại các lượt cũ. Ở các nhánh mới, khi điểm cắt rơi giữa một lượt, cửa sổ tiến đến `UserMessage` tiếp theo để tránh giữ phần đuôi một lượt.

Ví dụ:

```text
Có: [U1, A1, U2, A2]
Giới hạn: maxMessages=3
Nếu cắt thuần số lượng: [A1, U2, A2]
Nếu căn ranh giới lượt: [U2, A2]
```

Nếu repository đã trả sai thứ tự, thuật toán căn ranh giới sẽ xử lý **chuỗi bị sai**, không thể tự khôi phục logic gốc. Vì vậy phải xác minh thứ tự ngay ở lớp persistence trước khi kết luận cửa sổ hoạt động đúng.

## 5. TTL, retention và xóa dữ liệu là ba khái niệm khác nhau

**TTL (time-to-live)** xác định điều kiện dữ liệu hết hạn theo thời gian trong backend. **Retention policy** là quy tắc nghiệp vụ/quy định quyết định dữ liệu nào được giữ bao lâu. **Xóa theo yêu cầu** là thao tác chủ động loại dữ liệu của một chủ thể được xác thực.

Các khái niệm này có quan hệ nhưng không thay thế nhau. Ví dụ TTL 30 ngày không tự bảo đảm dữ liệu đã biến mất khỏi mọi backup ở ngày thứ 30, cũng không đáp ứng yêu cầu xóa ngay theo quyền riêng tư nếu không có luồng xóa riêng.

### 5.1. MongoDB: TTL index và dọn dẹp bất đồng bộ

Spring AI công bố:

- `spring.ai.chat.memory.repository.mongo.ttl`: số giây lưu message; mặc định `0` (không hết hạn).
- `spring.ai.chat.memory.repository.mongo.create-indices`: có tạo/tái tạo index lúc startup hay không; mặc định `false`.
- Khi thay đổi TTL và có cơ chế tạo index, index TTL có thể bị drop rồi tạo lại; cần đánh giá tác động tới hệ thống đang có dữ liệu.

Cấu hình minh họa cho môi trường thử, giữ tối đa khoảng 24 giờ theo TTL:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            ttl: 86400            # giây = 24 giờ
            create-indices: true
```

**Chú ý:** MongoDB TTL index sử dụng tiến trình dọn dẹp nền; khi đến thời điểm hết hạn, document không nhất thiết bị xóa tức khắc. Đừng viết logic bảo mật giả định rằng ở đúng giây hết hạn, mọi bản sao/đối tượng đã bị xóa. Việc thay TTL trên collection có nhiều dữ liệu cần kế hoạch vận hành vì có thể tạo một lượng xóa lớn.

Nếu cần quản lý index bằng migration hoặc DBA, tránh cho mọi instance cùng sửa index lúc startup. Trường hợp đó, ứng dụng nên áp dụng chính sách index nhất quán với công cụ triển khai.

### 5.2. Cassandra: TTL cho dữ liệu time series

`CassandraChatMemoryRepository` có property `spring.ai.chat.memory.cassandra.time-to-live`, áp dụng cho message lưu trong Cassandra. Kho này có thiết kế time series; tài liệu Spring AI khuyến nghị đặt TTL có thời hạn phù hợp (ví dụ vài năm theo nhu cầu governance), thay vì giữ mãi vô giới hạn.

Khác biệt cần nhớ:

- TTL của Cassandra gắn với dữ liệu được ghi; khi hết hạn, dữ liệu không còn được trả về trong kết quả truy vấn hợp lệ.
- Đơn vị/format cấu hình của starter cần đối chiếu đúng API/phiên bản sử dụng. Tài liệu Spring AI có các nhóm property tên gần giống nhau (`spring.ai.chat.memory.cassandra.*` và `spring.ai.chat.memory.repository.cassandra.*`); không suy đoán cách bind khi chuyển version.
- Dữ liệu hết hạn có thể được xử lý vật lý thông qua cơ chế tombstone/compaction của Cassandra; kết quả không thể hiện trong truy vấn không đồng nghĩa bytes đã biến mất ngay khỏi mọi bản lưu.
- Nếu một conversation có message ghi ở các thời điểm khác nhau, có thể chỉ một phần lượt cũ đã hết hạn. Muốn bảo toàn ranh giới lượt, cần chính sách ứng dụng hoặc cấu trúc lưu phù hợp.

Đừng dùng TTL ba năm như một giá trị “bắt buộc”; thời hạn lưu phải do nhu cầu nghiệp vụ, quy định quyền riêng tư, khối lượng dữ liệu và khả năng xóa quyết định.

### 5.3. Redis Stack: TTL của entry và index truy xuất

`RedisChatMemoryRepository` sử dụng **Redis Stack** với Redis Query Engine và RedisJSON. Đây không phải lời hứa rằng mọi Redis server chỉ có chức năng key-value cơ bản đều chạy được starter này.

Cấu hình mẫu:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: localhost
            port: 6379
            index-name: chat-memory-idx
            key-prefix: chat-memory:
            time-to-live: 24h
            initialize-schema: true
```

Theo tài liệu, `time-to-live` nhận dạng `Duration` như `24h`, `30d` và mặc định **không có thời điểm hết hạn**. Redis có cơ chế expiration trên key; lệnh `TTL key` trả về thời gian còn lại bằng giây, `-1` khi key không có hạn, `-2` khi key không tồn tại.

Tuy nhiên, **đừng tự cho rằng TTL được gia hạn mỗi khi người dùng chat tiếp**: hành vi gia hạn phụ thuộc cách `RedisChatMemoryRepository` ghi/tái ghi từng entry và phiên bản implementation. Hãy kiểm tra TTL của key liên quan ở các mốc sau `saveAll`. Nếu cần “đóng phiên sau 24 giờ không hoạt động”, phải kiểm thử chính sách idle-session, không chỉ đặt TTL 24 giờ rồi tin là đạt.

Với Redis Stack, dữ liệu hết hạn cũng phải nhất quán với search index: test cả `get(conversationId)` lẫn các API tìm kiếm được hỗ trợ để chắc chắn kết quả tìm kiếm không trả các entry đã hết hạn.

### 5.4. Neo4j và module Cosmos DB

Tài liệu `Neo4jChatMemoryRepository` không nêu một property TTL chuẩn tương đương Mongo/Redis. Neo4j quản lý node/relationship và index message; nếu cần retention, phải thiết kế job xóa theo conversation hoặc thời điểm, kèm xử lý quan hệ liên quan, phân quyền và kiểm thử không sót orphan data.

Cosmos DB là module bên ngoài: cần kiểm tra phiên bản package, chính sách phân vùng, TTL của tài liệu/collection và hành vi serializer từ tài liệu của **chính module**. Không gán mặc định hỗ trợ TTL hoặc tool message của MongoDB cho Cosmos DB chỉ vì cùng thuộc nhóm NoSQL.

### 5.5. TTL có thể cắt ngang một lượt

Giả sử TTL áp dụng trên từng message:

```text
09:00  U1 — "Tìm đơn hàng giúp tôi"
09:00  A1 — "Đang gọi công cụ"
09:01  T1 — Kết quả công cụ
09:01  A2 — "Đơn hàng đã giao"

Đến một mốc hết hạn:
U1 và A1 có thể biến mất trước T1, A2
```

Nếu repository cho phép các entry hết hạn độc lập, phần còn lại có thể thiếu context và không hợp lệ khi gửi lại LLM. Với nghiệp vụ cần nhất quán theo lượt, nên dùng thiết kế lưu/retention theo conversation hoặc theo turn; ít nhất phải có bước chuẩn hóa dữ liệu đọc lại, và không đưa một `ToolResponseMessage` lẻ vào prompt.

## 6. Chọn repository cho ba yêu cầu điển hình

| Yêu cầu | Phương án cân nhắc | Điều kiện phải xác minh |
| --- | --- | --- |
| Lưu hội thoại văn bản, cần TTL 24 giờ và số request lớn | Redis Stack hoặc MongoDB | Có đủ module RedisJSON/Query, TTL có hiệu lực, isolation, thứ tự và chi phí vận hành. |
| Cần khả năng mở rộng cao và vòng đời theo dữ liệu time series | Cassandra | Thiết kế phân vùng, TTL, compaction, thứ tự timestamp, số message/lượt. |
| Cần mô hình hóa liên kết giữa session, message, tool call, metadata | Neo4j | Round-trip tool/media thực tế, ràng buộc index, cách xóa toàn bộ subgraph theo chủ sở hữu. |
| Cần giữ đầy đủ bước agent/tool để có thể tiếp tục hội thoại dài | Session Memory (JDBC trong Spring AI 2.1) | Kiểm thử lưu mọi loại event, active view, compaction, schema và quyền truy cập. |
| Chỉ cần ngữ cảnh ngắn hạn của ChatClient, không có tool trung gian | Bất kỳ repository đã qua contract test phù hợp | Advisor đúng vị trí, thứ tự và TTL/retention đúng yêu cầu. |
| Cần nhớ sở thích qua nhiều phiên bằng tìm kiếm ngữ nghĩa | Thiết kế bộ nhớ dài hạn + Vector Store riêng | Quy trình chọn sự kiện được nhớ, embedding, quyền truy cập, cập nhật/xóa và nguồn gốc. |

Một cấu hình NoSQL có thể tối ưu tốc độ hoặc TTL nhưng chưa chắc phù hợp yêu cầu audit. Tài liệu chính thức phân biệt rõ **chat memory** (ngữ cảnh còn hoạt động) với **chat history** (bản ghi đầy đủ). Nếu phải giữ lịch sử đầy đủ vì nghiệp vụ, nên thiết kế kho history riêng hoặc Session Memory với chính sách quản lý event phù hợp.

## 7. Cấu hình thử ChatMemoryRepository với MongoDB

Ví dụ sau tách thao tác lưu thông điệp khỏi lời gọi mô hình. Nó phù hợp để thử serialization, thứ tự và TTL mà **không cần API key**.

### 7.1. Dependency và cấu hình

Với Gradle (giả định Spring AI BOM đã thống nhất phiên bản):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
}
```

Ứng dụng cần thông tin kết nối MongoDB theo Spring Boot/Data MongoDB của phiên bản đang dùng. Cấp URI từ secret manager hoặc biến môi trường, không commit user/password thật:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
  ai:
    chat:
      memory:
        repository:
          mongo:
            ttl: 86400
            create-indices: true
```

Đây là cấu hình mô phỏng **Spring Boot 3.x** (thường dùng `spring.data.mongodb.uri`). Spring Boot 4 có thể chuyển namespace sang `spring.mongodb.uri` tùy starter; cần kiểm tra Boot được chọn. Các property `spring.ai.chat.memory.repository.mongo.*` là cấu hình của Spring AI repository, không đồng nghĩa cấu hình kết nối chung của MongoDB.

### 7.2. Dùng MongoChatMemoryRepository trong ChatMemory

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.mongodb.MongoChatMemoryRepository;

// Repository được Spring AI auto-configure theo starter và MongoDB.
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(mongoRepository)
        .maxMessages(12)
        .build();

String conversationId = "a730dcbc-24e8-423d-b981-eb17dbe13da7";
memory.add(conversationId, new UserMessage("Tôi đang học NoSQL memory."));
memory.add(conversationId, new AssistantMessage("Hãy bắt đầu với MongoDB."));
List<Message> retrieved = memory.get(conversationId);
```

Đoạn minh họa được đặt trong một phương thức nơi `mongoRepository` đã được inject và các kiểu `UserMessage`, `AssistantMessage`, `List`, `Message` đã được import. Không sử dụng constructor/new repository tùy ý khi auto-configuration đã cung cấp một bean phù hợp.

**Quan sát:** dữ liệu được lưu bởi repository MongoDB có thể sống qua restart khi database vẫn tồn tại; nhưng `MessageWindowChatMemory` chỉ giữ cửa sổ đã chọn. TTL hoạt động ở database làm dữ liệu hết hạn theo thời gian, không phụ thuộc việc `ChatClient` có tiếp tục gọi model hay không.

## 8. Tạo bài kiểm thử hợp đồng tối thiểu cho mọi repository

Thay vì tin rằng “cùng implement interface nên dữ liệu giống nhau”, hãy chạy **cùng một bộ scenario** trên mỗi backend và ghi lại kết quả.

### 8.1. Round-trip vai trò và thứ tự

Đoạn ví dụ Java là một phép thử thủ công độc lập với LLM:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

// Được truyền vào: memory đã tạo từ đúng repository cần kiểm tra.
void checkBasicRoundTrip(ChatMemory memory, String conversationId) {
    memory.clear(conversationId);

    memory.add(conversationId, List.<Message>of(
            new SystemMessage("Bạn là trợ lý học Spring AI."),
            new UserMessage("U1: ChatMemoryRepository là gì?"),
            new AssistantMessage("A1: Kho lưu thông điệp."),
            new UserMessage("U2: Còn TTL?"),
            new AssistantMessage("A2: TTL là thời hạn lưu.")
    ));

    List<Message> readBack = memory.get(conversationId);
    List<MessageType> actualTypes = readBack.stream()
            .map(Message::getMessageType)
            .toList();

    List<MessageType> expectedTypes = List.of(
            MessageType.SYSTEM,
            MessageType.USER,
            MessageType.ASSISTANT,
            MessageType.USER,
            MessageType.ASSISTANT
    );

    if (!actualTypes.equals(expectedTypes)) {
        throw new IllegalStateException(
                "Message types/order mismatch: " + actualTypes);
    }
}
```

Đặt `maxMessages` đủ lớn để tránh bị cắt cửa sổ trong thử nghiệm cơ bản. Nên chạy thêm phép so sánh **nội dung từng message** và metadata mà nghiệp vụ phụ thuộc. Không xem một lần khớp thứ tự là bằng chứng xử lý đúng các timestamp trùng nhau.

### 8.2. Test fixture có tool call/response

Với kho có yêu cầu lưu cả vòng công cụ, cần xây fixture chứa:

```text
U1 -> A1(toolCalls=[{id:"call-17", name:"lookup"}])
   -> T1(responseTo="call-17")
   -> A2(final)
```

Bài kiểm thử phải kiểm tra:

1. Số lượng `Message` đọc lại, đặc biệt `AssistantMessage` chứa tool call và `ToolResponseMessage`.
2. `toolCallId` của response vẫn trùng ID trong assistant request.
3. Nội dung, role, thứ tự và metadata cần dùng được bảo toàn.
4. Không có **silent filtering** ngoài dự kiến; với MongoDB/Cassandra trong Spring AI 2.1, phải ghi nhận đây là giới hạn đã được công bố.
5. Có thể đưa chuỗi đọc lại vào provider model mà không bị lỗi format do mất một phía của cặp tool.

**Không nên viết assertion “mọi repository đều phải giữ bốn message”** trong test chung: tài liệu nói rõ MongoDB/Cassandra có filtering. Nếu nghiệp vụ bắt buộc giữ đủ, đó là lý do loại repository cũ khỏi danh sách lựa chọn hoặc chuyển sang Session Memory.

### 8.3. Thử thứ tự khi có nhiều message và đồng thời

Một ma trận thử nghiệm thực tế:

| Ca | Đầu vào | Kiểm tra |
| --- | --- | --- |
| O1 | 100 cặp User/Assistant thêm tuần tự | Thứ tự role + nội dung đúng sau `get`. |
| O2 | Nhiều message có timestamp bằng nhau (nếu có thể tạo fixture hợp lệ) | Có hay không tie-breaker ổn định; so sánh sau restart và nhiều lần đọc. |
| O3 | Hai yêu cầu đồng thời dùng cùng conversation ID | Không mất message, không đảo lượt hoặc trùng dữ liệu ngoài chủ đích. |
| O4 | Hai conversation ID của hai người dùng khác nhau | Không đọc chéo, không sửa/xóa chéo. |
| O5 | Vượt `maxMessages` với lượt có nhiều tool message | Cửa sổ không bắt đầu giữa lượt; nhận diện giới hạn repository. |
| O6 | Restart một node rồi đọc từ node khác | Tính bền và nhất quán theo cơ chế của backend/cluster. |

Với O3, không mặc định `ChatMemory.add` là thao tác append nguyên tử. Một implementation có thể dùng read–modify–saveAll, tạo nguy cơ lost update nếu hai node cùng sửa conversation. Cần kiểm soát trình tự theo conversation, transaction/version/locking hoặc chọn kiến trúc session/event log thích hợp.

### 8.4. Thử TTL bằng đồng hồ thật

Thiết lập TTL ngắn cho **database thử nghiệm** (ví dụ 60 giây) rồi thực hiện:

1. Thêm hai lượt mới, đọc ngay bằng `get`.
2. Ghi lại thời điểm tạo từng message và cách repository tính thời gian hết hạn.
3. Đọc sau TTL và đo thời gian message biến mất khỏi truy vấn; MongoDB TTL index có độ trễ xóa nền nên không đòi biến mất chính xác ở giây thứ 60.
4. Ghi một message mới trước mốc hết hạn; xem TTL của message cũ có thay đổi hay không (không đoán trước).
5. Xác minh expiration không để lại tool result mồ côi trong prompt.
6. Thử `clear(conversationId)` và kiểm tra xóa ngay khỏi đường đọc hoạt động; xác nhận thêm phạm vi backup/cache riêng nếu có yêu cầu xóa dữ liệu.

Đừng dùng dữ liệu cá nhân thật trong bài thử; chỉ cần message giả. Khi kiểm tra MongoDB/Redis TTL, bổ sung kiểm tra trạng thái index/key có expiration thực sự, ngoài việc chỉ đọc `ChatMemory.get`.

## 9. Tích hợp ChatClient và tránh ghi trùng

Một repository được kiểm chứng có thể được gắn vào `MessageWindowChatMemory` và memory Advisor của `ChatClient`:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

// conversationId đã được xác minh thuộc về người dùng hiện tại.
String answer = client.prompt()
        .user("Cho ví dụ lưu history trên MongoDB.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Đoạn này giả định đã có `chatModel`, `repository`, `conversationId` đúng kiểu và import tương ứng. Với nhánh Spring AI 2.1, nhóm API trên phát cảnh báo deprecated, nhưng vẫn mô tả được cách tích hợp Chat Memory ở các dự án đang dùng API cũ.

Nếu Advisor đã tự quản lý bộ nhớ lượt hiện tại, **không gọi thêm `memory.add` thủ công cho chính user/assistant message đó** trừ khi bạn đã thiết kế idempotency; điều này có thể tạo message trùng. Ngược lại, nếu cần lưu các vòng tool trung gian, phải xác định thứ tự Advisor và khả năng serialize message của backend, không chỉ thay sang NoSQL.

Dù nhà cung cấp dịch vụ hỗ trợ lưu dữ liệu qua Redis/Mongo, **API key mô hình không thuộc nội dung memory**. Secret phải được cấp cho backend qua cơ chế secret riêng; phân quyền conversation là trách nhiệm ứng dụng trước mọi lần thêm, đọc hoặc xóa.

## 10. Quyền riêng tư, chi phí và vận hành

### 10.1. Phân vùng và kiểm soát truy cập

`conversationId` phân nhóm dữ liệu, **không tự xác thực chủ sở hữu**. Mỗi request cần xác thực người dùng, tra quyền đối với cuộc hội thoại rồi mới gọi `ChatMemory.add/get/clear`. Có thể thêm `tenantId`/`ownerId` tại tầng dữ liệu nghiệp vụ, nhưng phải bảo đảm filter được áp dụng trước khi trả message vào prompt.

Đối với MongoDB collection, Redis index hoặc Neo4j graph dùng chung cho nhiều tenant, chính sách truy vấn đặc biệt quan trọng. Redis còn có API nâng cao tìm message theo nội dung, type và metadata; phải hạn chế chúng theo phạm vi quyền người dùng, thay vì cho phép truy vấn toàn cục trên một index chung.

### 10.2. Lưu và xóa theo chính sách

Bảo vệ **cả dữ liệu và bản sao**: TTL ở kho chính không tự xóa backup, snapshot, audit logs, traces hoặc embedding đã được sao chép sang Vector Store. Thiết kế quy trình xóa định danh/các bản lưu và thời hạn lưu rõ ràng. Khi người dùng yêu cầu xóa, phải xử lý đúng những nơi thực sự giữ dữ liệu.

Một chính sách ví dụ (chỉ mang tính minh họa thiết kế, không phải mặc định Spring AI):

| Dữ liệu | Mục đích | Vòng đời gợi ý theo nghiệp vụ |
| --- | --- | --- |
| Chat memory đang hoạt động | Tiếp nối hội thoại gần đây | TTL ngắn hoặc hết hạn phiên; tùy yêu cầu người dùng. |
| Chat history cần kiểm toán | Truy vết giao dịch và xử lý sự cố | Kho riêng, thời hạn do quy định/nhu cầu xác định, quyền chặt chẽ. |
| Sở thích dài hạn đã xác nhận | Cá nhân hóa | Có thể cập nhật/xóa theo yêu cầu, không suy từ TTL chat memory. |
| Embedding trong Vector Store | Tìm kiếm ngữ nghĩa | Quản lý nguồn, version, metadata quyền, xóa đồng bộ khi nguồn bị thu hồi. |

### 10.3. Chi phí và giới hạn tài nguyên

- **MongoDB:** TTL index có chi phí duy trì và dọn dẹp; thay TTL khi dữ liệu lớn có thể tạo đợt xóa lớn, cần cân nhắc capacity.
- **Cassandra:** TTL, tombstone và compaction tác động đến latency, dung lượng và hiệu suất truy vấn time series; kiểm tra cấu trúc partition.
- **Neo4j:** node/relationship và index làm tăng dung lượng/chi phí nếu không có retention và thiết kế xóa toàn bộ subgraph.
- **Redis Stack:** lưu JSON và index tìm kiếm có thể tiêu thụ nhiều RAM; TTL, key prefix, giới hạn truy vấn và chính sách eviction cần được đánh giá.
- **LLM:** `maxMessages` ít không đồng nghĩa prompt ít token nếu message dài; cần đo token, kích thước nội dung, chi phí và độ trễ thực tế.

### 10.4. Xử lý lỗi và quan sát

Nên ghi metric của repository (thời gian `saveAll`/`findByConversationId`, số lượng và loại message, số lần bị lọc, lỗi serialize) nhưng tránh log plaintext hội thoại hoặc secret. Đối với TTL, giám sát tỉ lệ hết hạn và độ trễ xóa; với ordering, ghi nhận các trường hợp message đầu tiên sau cắt không phải USER nếu không còn system message.

Không dùng payload lấy từ NoSQL làm `SystemMessage` đáng tin chỉ vì nó được lưu trong database. Chat history và tài liệu RAG đều có thể chứa prompt injection; xác thực nguồn chỉ dẫn hệ thống tách biệt với nội dung truy xuất.

## 11. Session Memory trong Spring AI 2.1 thay đổi tiêu chí lựa chọn

Ở Spring AI 2.1, `ChatMemoryRepository` truyền thống đã deprecated; thiết kế Session Memory mới dùng `SessionService` với `SessionRepository` và lưu **event log append-only**. Một view của log được chọn để dựng prompt; compaction thay đổi view nhưng không xóa các event gốc.

```mermaid
flowchart LR
    Q["ChatClient + SessionAdvisors"] --> S["SessionService"]
    S --> E[("SessionRepository: event log")]
    E --> V["Active view / compaction"]
    V --> P["Prompt gửi model"]
    E --> A["Audit và replay theo quyền"]
```

Điểm khác biệt khi cần so sánh:

| Chat Memory NoSQL cũ | Session Memory 2.1 |
| --- | --- |
| `ChatMemoryRepository` lưu message do `MessageWindowChatMemory` chọn; có thể bị ghi đè khi cửa sổ dịch chuyển. | `SessionRepository` lưu các sự kiện với ID, timestamp và metadata; compaction tạo boundary cho active view. |
| Tool message có thể bị lọc/không được Advisor nhìn thấy. | `SessionAdvisors` được thiết kế để lưu các event của vòng tool, khi dùng repository triển khai contract đầy đủ. |
| TTL tùy backend, có thể xóa một phần dữ liệu một lượt. | Retention của event log cần thiết kế ở tầng session repository; compaction không phải xóa vĩnh viễn. |
| Mongo/Cassandra/Neo4j/Redis là các Chat Memory repositories hiện có. | Session JDBC là lựa chọn lưu bền tích hợp sẵn ở 2.1; repository NoSQL cho session được lên kế hoạch cho các bản sau. |

Nếu mục tiêu là tiếp tục agent qua các lần deploy với đầy đủ lịch sử tool calls và khả năng replay, việc chọn “NoSQL nào nhanh hơn” có thể không còn là câu hỏi chính: **mô hình dữ liệu sự kiện và contract Session Memory** mới quyết định liệu có giữ đủ thông tin hay không.

## 12. Checklist lựa chọn và bài thực hành tổng hợp

Hãy chọn một repository trong số MongoDB, Redis Stack, Cassandra và Neo4j mà môi trường học có thể chạy được; sau đó viết lại các kết luận theo bằng chứng thu được.

1. **Loại message:** thêm `SystemMessage`, `UserMessage`, `AssistantMessage`; đọc lại role/content. Nếu có tool calling, thử `AssistantMessage.toolCalls` và `ToolResponseMessage` rồi ghi nhận kết quả.
2. **Thứ tự:** nạp 100 cặp hỏi–đáp; kiểm tra lấy ra đúng thứ tự, sau restart và khi timestamp gần nhau. Với Neo4j, kiểm tra message index; với Mongo/Redis/Cassandra, kiểm tra việc sắp theo timestamp.
3. **Cửa sổ:** đặt `maxMessages(3)`, thêm hai lượt `[U1,A1,U2,A2]` rồi giải thích kết quả của algorithm căn ranh giới. Không nhầm giới hạn cửa sổ với TTL.
4. **TTL:** dùng dữ liệu giả và TTL ngắn ở backend có hỗ trợ. Quan sát khi đến hạn, khi ghi tiếp và sau khi dừng/restart. Đối chiếu chuyện index/expiration bị lỗi hoặc dữ liệu chỉ mất sau độ trễ dọn dẹp.
5. **Đồng thời:** gửi hai yêu cầu vào cùng conversation ID để kiểm tra mất update hoặc trùng lượt; thiết kế cơ chế tuần tự hóa/transaction nếu thấy nguy cơ.
6. **Phân quyền:** hai người dùng dùng ID khác nhau; thử request mang ID không thuộc chủ sở hữu và xác minh backend từ chối **trước** bước truy xuất.
7. **Xóa:** gọi `clear` cho dữ liệu thử; xác minh repository và các index liên quan không còn trả message; nêu rõ giới hạn đối với backup/TTL.
8. **ChatClient:** gắn `MessageChatMemoryAdvisor`; so sánh message mà Advisor lưu với fixture thủ công, đặc biệt trong trường hợp tool calling.
9. **Phiên bản:** ghi rõ Spring AI, Spring Boot, driver và NoSQL server; so sánh với Session Memory 2.1 nếu nhu cầu cần log tool event đầy đủ.

**Tiêu chí đạt:** không đánh đồng hỗ trợ interface với hỗ trợ mọi message type; biết rõ key sắp xếp, cơ chế xử lý timestamp trùng nhau; TTL có hiệu lực theo policy và không bị hiểu lầm là giới hạn cửa sổ; dữ liệu được cách ly, có thể xóa, theo dõi được chi phí và nhất quán khi có nhiều request.

## Nguồn tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): danh sách NoSQL repository, giới hạn tool messages, thứ tự, cấu hình TTL của Cassandra/MongoDB/Redis và vị trí Advisor.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tác động của `MessageChatMemoryAdvisor` và `ToolCallingAdvisor` đến lịch sử được lưu.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): sự kiện, active view, compaction, JDBC repository và hướng nâng cấp.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): trạng thái deprecated của API Chat Memory và các repository.
- [MongoDB — TTL Indexes](https://www.mongodb.com/docs/manual/core/index-ttl/): cách MongoDB xóa document hết hạn trong tiến trình nền.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): cách expiration và gia hạn thời hạn key vận hành.
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/): kiểm tra thời gian còn lại và ý nghĩa `-1`/`-2`.

