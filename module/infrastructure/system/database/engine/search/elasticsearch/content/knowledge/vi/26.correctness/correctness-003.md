# Translog durability, acknowledgement và kịch bản mất dữ liệu

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Tính đúng đắn** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Khi ứng dụng gửi lệnh index, update, delete hoặc bulk tới Elasticsearch, câu hỏi quan trọng không chỉ là request có trả về thành công hay không. Ta cần biết operation đã được ghi ở đâu, những shard copy nào đã xử lý nó, thời điểm nào dữ liệu được xác nhận bền vững, khi nào có thể tìm thấy bằng search và điều gì xảy ra nếu node hoặc ổ đĩa gặp sự cố.

Elasticsearch dùng **translog** (transaction log) để bảo vệ các thao tác mới sau Lucene commit gần nhất. Mỗi shard copy duy trì translog riêng. Primary shard điều phối write và replication; các replica trong tập **in-sync copies** phải xử lý operation trước khi primary xác nhận thành công. Cấu hình translog durability quyết định Elasticsearch chờ fsync sau mỗi request hay đồng bộ theo chu kỳ nền.

Bài học tập trung vào mối quan hệ giữa translog durability, write acknowledgement, replication và các failure window có thể gây mất dữ liệu.

Sau bài học, bạn có thể:

1. Giải thích vai trò của translog trong quá trình ghi và phục hồi shard.
2. Phân biệt ghi vào translog, fsync, Lucene commit, flush và refresh.
3. Hiểu hai chế độ **request** và **async** của **index.translog.durability**.
4. Mô tả write path qua coordinating node, primary và in-sync replicas.
5. Đọc acknowledgement cùng trường **_shards** trong response.
6. Phân biệt **wait_for_active_shards** với replication acknowledgement.
7. Phân tích lỗi node, replica, primary, ổ đĩa, timeout và mất toàn bộ shard copies.
8. Thiết kế retry idempotent khi client không biết request đã được áp dụng hay chưa.
9. Dùng sequence number, primary term và optimistic concurrency control.
10. Thiết lập monitoring, snapshot, recovery và kiểm thử failure scenario.
11. Tích hợp write acknowledgement vào Java/Spring Boot.

> **Nguyên tắc:** Với dữ liệu quan trọng, giữ **index.translog.durability: request**, triển khai replica trên các failure domain độc lập, kiểm tra kết quả từng item của bulk, thiết kế retry idempotent và duy trì snapshot ngoài cluster. Acknowledgement, khả năng search và backup là ba cam kết khác nhau.

## 2. Các lớp dữ liệu trong một shard

Để hiểu durability, cần tách ba thành phần thường bị gọi chung là “dữ liệu đã ghi”.

- **Indexing buffer:** vùng bộ nhớ Elasticsearch/Lucene dùng để gom thay đổi trước khi tạo segment.
- **Lucene segments và commit point:** dữ liệu được tổ chức thành segment bất biến; commit point xác định tập segment thuộc trạng thái đã commit của shard.
- **Translog:** nhật ký operation của shard, giữ các thao tác cần thiết để phục hồi trạng thái sau commit point gần nhất.

Khi một document được index, Elasticsearch cập nhật trạng thái Lucene nội bộ và ghi operation vào translog. Các thao tác mới có thể chưa nằm trong Lucene commit point cuối cùng, nhưng vẫn có thể được phục hồi bằng cách replay translog.

~~~mermaid
flowchart TD
    WRITE["Index / Update / Delete"] --> PRIMARY["Primary shard"]
    PRIMARY --> LUCENE["Lucene indexing state"]
    PRIMARY --> TRANSLOG["Append operation to translog"]
    TRANSLOG --> SYNC{"Durability mode"}
    SYNC -->|request| FSYNC["Fsync after request"]
    SYNC -->|async| TIMER["Background sync interval"]
    FSYNC --> ACK["Acknowledgement after required copies"]
    TIMER --> ACK_ASYNC["Acknowledgement may precede fsync"]
    LUCENE --> REFRESH["Refresh: searchable segments"]
    LUCENE --> FLUSH["Flush: Lucene commit + new translog generation"]
    TRANSLOG --> RECOVERY["Replay after last commit during recovery"]
~~~

Một operation có thể đã được xác nhận nhưng chưa được đưa vào Lucene commit point. Điều đó không đồng nghĩa operation bị mất: với translog durability phù hợp, Elasticsearch có thể replay nó khi shard phục hồi.

## 3. Translog hoạt động như write-ahead log

Translog là nhật ký theo từng shard copy. Nó ghi nhận các operation index/delete/update cần thiết để đưa shard về trạng thái nhất quán sau khi khởi động lại.

Quy trình khái quát:

1. Request được định tuyến tới primary shard của replication group.
2. Primary kiểm tra và thực hiện operation.
3. Operation được ghi vào translog của shard copy.
4. Operation được chuyển tới các replica thuộc in-sync copies.
5. Các shard copy xử lý operation và đồng bộ translog theo durability setting.
6. Khi điều kiện replication/durability của request được đáp ứng, primary trả acknowledgement.
7. Sau này, flush tạo Lucene commit point mới và bắt đầu translog generation mới.
8. Khi phục hồi, Elasticsearch nạp Lucene commit point gần nhất rồi replay những operation còn cần thiết trong translog.

Translog giúp Elasticsearch không phải thực hiện Lucene commit sau mỗi document. Lucene commit tương đối tốn kém; translog cho phép ghi nhận operation thường xuyên hơn và replay chúng khi cần.

### 3.1. Mỗi shard copy có translog riêng

Primary và mỗi replica duy trì trạng thái dữ liệu cục bộ, gồm translog của shard copy đó. Replication truyền operation để các bản sao áp dụng cùng thay đổi.

Replica không đơn giản nhận một bản sao file translog từ primary trong mỗi request. Nó xử lý operation trên shard copy của mình và duy trì translog tương ứng.

### 3.2. Translog không phải backup

Translog phục vụ durability và recovery của shard. Nó không thay thế snapshot, không phải bản lưu trữ độc lập ngoài cluster và không phải cơ chế khôi phục khi toàn bộ shard copies cùng bị mất.

Nếu mọi bản sao của shard cùng mất hoặc storage bị hỏng không thể phục hồi, cần snapshot hoặc nguồn dữ liệu có thể replay để khôi phục.

## 4. Fsync và ý nghĩa của durability

Ghi byte vào buffer hoặc gọi write() chưa đồng nghĩa dữ liệu đã được bảo đảm trên thiết bị lưu trữ. Hệ điều hành có thể giữ dữ liệu trong page cache. **fsync** yêu cầu hệ điều hành đồng bộ dữ liệu cùng metadata cần thiết xuống storage theo semantics của filesystem.

Elasticsearch chỉ coi translog đã được đồng bộ bền vững sau khi translog được fsync và commit theo cơ chế của nó. Nếu JVM, OS hoặc phần cứng dừng trước lần sync, dữ liệu chỉ còn trong vùng chưa được bảo đảm có thể bị mất.

Cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Write vào buffer | Dữ liệu đã được chuyển tới buffer của tiến trình hoặc filesystem |
| Append translog | Operation đã được ghi vào transaction log của shard |
| Fsync translog | Yêu cầu đồng bộ translog xuống storage |
| Translog commit | Hoàn tất commit của translog generation theo cơ chế Elasticsearch |
| Lucene commit | Tạo commit point cho các segment Lucene |
| Refresh | Mở segment để search có thể nhìn thấy thay đổi |

Fsync phụ thuộc storage stack thực hiện đúng cam kết. Một thiết bị hoặc controller báo hoàn tất khi dữ liệu vẫn nằm trong volatile cache có thể làm suy yếu durability. Thiết kế production cần storage được hỗ trợ, filesystem phù hợp và cache protection theo yêu cầu nền tảng.

## 5. Hai chế độ index.translog.durability

Setting **index.translog.durability** có hai giá trị chính:

| Chế độ | Cách đồng bộ | Hành vi khi có sự cố |
|---|---|---|
| **request** | Fsync và commit translog sau mỗi index, delete, update hoặc bulk request | Operation đã được acknowledge được bảo vệ khỏi các crash thông thường theo cam kết fsync của storage |
| **async** | Fsync và commit translog nền theo **index.translog.sync_interval** | Operation được acknowledge sau lần sync gần nhất có thể mất nếu crash xảy ra trước lần sync kế tiếp |

**request** là mặc định. Với **async**, **index.translog.sync_interval** mặc định là 5 giây; giá trị nhỏ hơn 100 ms không được chấp nhận theo tài liệu setting hiện hành.

### 5.1. Chế độ request

Với **request**, Elasticsearch chỉ trả thành công cho index/delete/update/bulk request sau khi translog đã được fsync và commit trên primary cùng các replica liên quan theo cơ chế replication.

Ví dụ cấu hình tường minh:

~~~http
PUT /orders/_settings
{
  "index.translog.durability": "request"
}
~~~

Đây là lựa chọn phù hợp cho dữ liệu đơn hàng, thanh toán, trạng thái workflow hoặc dữ liệu mà mất một operation đã xác nhận là không chấp nhận được.

### 5.2. Chế độ async

Với **async**, Elasticsearch xác nhận request mà không chờ fsync translog cho từng request. Translog được đồng bộ theo chu kỳ nền.

~~~http
PUT /telemetry/_settings
{
  "index.translog.durability": "async",
  "index.translog.sync_interval": "5s"
}
~~~

Nếu node hoặc shard gặp crash trước lần sync tiếp theo, các operation được acknowledge sau lần sync gần nhất có thể bị mất khi shard phục hồi.

**async** có thể giảm chi phí fsync trên workload ghi lớn, nhưng đổi lại là một cửa sổ mất dữ liệu. Chỉ sử dụng khi nghiệp vụ chấp nhận rõ ràng RPO đó, có nguồn dữ liệu replay hoặc có cơ chế khôi phục khác.

### 5.3. Không suy ra chính xác RPO chỉ từ sync_interval

Với **sync_interval: 5s**, có thể hình dung cửa sổ rủi ro xấp xỉ khoảng thời gian kể từ lần sync gần nhất. Tuy nhiên, không nên coi 5 giây là cam kết chính xác rằng mọi failure chỉ mất tối đa đúng 5 giây dữ liệu. Thời điểm sync thực tế, in-flight requests, tình trạng node và storage đều có ảnh hưởng.

Nếu yêu cầu RPO nghiêm ngặt, dùng **request** và kiểm chứng trên kiến trúc storage/replication thật.

## 6. Write acknowledgement và replication model

Mỗi index operation được định tuyến tới replication group của shard, thông thường dựa trên document ID. Coordinating node chuyển request tới primary shard.

Primary thực hiện các bước:

1. Validate operation và document.
2. Áp dụng operation lên primary.
3. Forward operation tới các replica thuộc tập in-sync copies.
4. Chờ các bản sao trong tập này xử lý và phản hồi.
5. Nếu một replica gặp lỗi, primary yêu cầu master loại shard copy đó khỏi in-sync set; chỉ sau khi thay đổi này được xác nhận, primary mới có thể acknowledge operation mà không vi phạm invariant.
6. Khi điều kiện đã đáp ứng, primary trả kết quả về client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R1 as In-sync replica 1
    participant R2 as In-sync replica 2
    participant M as Master
    C->>P: Index operation
    P->>P: Validate and apply
    P->>R1: Replicate operation
    P->>R2: Replicate operation
    R1-->>P: Applied
    R2-->>P: Applied
    P-->>C: Acknowledge
~~~

Khi một replica không phản hồi, luồng xử lý có thêm bước cập nhật in-sync set:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    participant M as Master
    P->>R: Replicate operation
    R--xP: Failure / timeout
    P->>M: Remove failed copy from in-sync set
    M-->>P: Change acknowledged
    P-->>C: Acknowledge operation
    M->>M: Schedule replacement shard copy
~~~

Điểm quan trọng: acknowledgement dựa trên invariant của in-sync copies, không có nghĩa mọi replica đã cấu hình từ trước luôn phải online trong suốt vòng đời request. Một replica bị lỗi có thể bị loại khỏi in-sync set trước khi operation được xác nhận; khi đó redundancy giảm cho tới khi replica mới được dựng lại.

Tài liệu Elastic mô tả write acknowledgement sau khi các in-sync copies đã xử lý operation: <https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents>.

## 7. Acknowledgement không đồng nghĩa search visibility

Một write request có thể được acknowledge trước khi document xuất hiện trong kết quả search. Đây là hành vi bình thường vì Elasticsearch là near-real-time search engine.

Sau write:

- GET theo ID thường có thể đọc trạng thái mới qua real-time GET.
- Search chỉ thấy document sau refresh.
- Acknowledgement xác nhận write path và durability theo cấu hình, không phải tín hiệu refresh.

Ví dụ:

~~~http
PUT /orders/_doc/ORD-7001
{
  "status": "paid",
  "amount_minor": 250000
}
~~~

Request có thể trả thành công nhưng search ngay sau đó chưa tìm thấy document. Nếu use case cần search thấy dữ liệu trước khi response trả về:

~~~http
PUT /orders/_doc/ORD-7001?refresh=wait_for
{
  "status": "paid",
  "amount_minor": 250000
}
~~~

**refresh=wait_for** chờ refresh tự nhiên làm thay đổi visible cho search. **refresh=true** buộc refresh ngay và có thể tạo nhiều segment nhỏ, tăng chi phí indexing, search và merge. Không dùng refresh=true cho mọi write chỉ để tạo cảm giác dữ liệu được lưu an toàn hơn.

## 8. Refresh, flush và translog sync khác nhau

Ba thao tác này giải quyết ba vấn đề khác nhau:

| Cơ chế | Mục đích | Có làm dữ liệu searchable? | Có tạo Lucene commit point? | Có đồng bộ translog? |
|---|---|---:|---:|---:|
| Refresh | Mở segment mới cho search | Có | Không | Không phải mục đích |
| Flush | Lucene commit và tạo translog generation mới | Segment đã flush có thể search sau refresh | Có | Flush hoàn tất trạng thái translog/Lucene |
| Translog fsync | Bảo đảm operation log được đồng bộ xuống storage | Không | Không | Có |

Refresh không phải backup và không thay thế fsync. Flush không cần gọi thủ công sau từng request để bảo đảm write acknowledgement; Elasticsearch tự flush theo heuristic nhằm giới hạn translog và chi phí recovery. Manual flush thường không cần thiết trong vận hành bình thường.

Ví dụ API flush:

~~~http
POST /orders/_flush
~~~

Chỉ dùng API này khi có lý do vận hành cụ thể và hiểu tác động. Không gọi flush sau mỗi document hoặc mỗi bulk.

Tài liệu:
- <https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter>
- <https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush>

## 9. Đọc write response và kiểm tra acknowledgement

Một response index thành công thường có các trường:

~~~json
{
  "_index": "orders",
  "_id": "ORD-7001",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 2,
    "successful": 2,
    "failed": 0
  },
  "_seq_no": 1842,
  "_primary_term": 3
}
~~~

Ý nghĩa:

- **result**: operation tạo mới, cập nhật hoặc không thay đổi theo loại API.
- **_shards.total**: số shard copies được tính trong kết quả replication.
- **_shards.successful**: số shard copies xử lý thành công.
- **_shards.failed**: số shard copies báo lỗi.
- **_seq_no**: sequence number do primary cấp cho operation.
- **_primary_term**: primary term dùng để phân biệt thế hệ primary.

Không chỉ kiểm tra HTTP status. Với write response, hãy kiểm tra result, _shards và error details nếu có. Với bulk, còn phải kiểm tra từng item.

### 9.1. Bulk có thể thành công một phần

Bulk API có thể trả HTTP 200 trong khi một số item thất bại. Trường **errors** ở cấp response cho biết có item error hay không; mỗi item chứa status và error riêng.

~~~http
POST /orders/_bulk
{"index":{"_id":"ORD-7002"}}
{"status":"paid","amount_minor":100000}
{"index":{"_id":"ORD-7003"}}
{"status":"paid","amount_minor":"not-a-number"}
~~~

Nếu mapping của amount_minor yêu cầu số, item thứ hai có thể thất bại trong khi item thứ nhất thành công. Ứng dụng phải đọc errors và từng item response, sau đó retry hoặc đưa item lỗi vào dead-letter flow theo nguyên nhân.

Ví dụ response rút gọn:

~~~json
{
  "took": 8,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "ORD-7002",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "ORD-7003",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [amount_minor]"
        }
      }
    }
  ]
}
~~~

Trong ứng dụng, chỉ retry item có lỗi tạm thời. Item lỗi mapping cần được sửa dữ liệu hoặc mapping; gửi lại nguyên payload sẽ tiếp tục thất bại.

### 9.2. Write success nhưng shard failed

Trong replication failure, response có thể chứa thông tin shard failure dù operation đã được primary xử lý và lỗi replica được xử lý bằng cập nhật in-sync set. Hãy quan sát _shards, cluster health và allocation để biết redundancy hiện tại.

Không suy luận rằng result=created có nghĩa mọi replica được cấu hình đều đã nhận operation.

## 10. wait_for_active_shards không phải acknowledgement policy

Tham số **wait_for_active_shards** xác định số shard copies cần active trước khi write bắt đầu. Mặc định là **1**, tức primary shard.

Ví dụ yêu cầu primary và một replica phải active trước khi bắt đầu:

~~~http
PUT /orders/_doc/ORD-7004?wait_for_active_shards=2
{
  "status": "paid",
  "amount_minor": 500000
}
~~~

Có thể dùng **wait_for_active_shards=all** để yêu cầu tất cả shard copies đã cấu hình phải active trước khi request bắt đầu.

Tuy nhiên, đây là precondition tại thời điểm bắt đầu. Trong lúc operation chạy, replica vẫn có thể lỗi; Elasticsearch có thể loại replica đó khỏi in-sync set sau khi master xác nhận và tiếp tục xử lý write. Do đó, wait_for_active_shards=all không phải distributed transaction và không bảo đảm tất cả replica sẽ luôn online trong suốt request.

| Cơ chế | Câu hỏi nó trả lời |
|---|---|
| wait_for_active_shards | Trước khi bắt đầu, có đủ shard copies active không? |
| In-sync replication acknowledgement | Các bản sao còn thuộc in-sync set đã xử lý operation chưa? |
| index.translog.durability | Translog được fsync theo từng request hay theo chu kỳ? |
| refresh | Khi nào search nhìn thấy thay đổi? |

Nếu index có một replica, **wait_for_active_shards=2** yêu cầu cả primary và replica active trước write. Nếu một replica không active, request chờ cho tới khi có đủ shard hoặc timeout.

Tài liệu API: <https://www.elastic.co/docs/api/elasticsearch/operation/operation-index>.

## 11. Kịch bản mất dữ liệu theo failure window

Điểm mấu chốt là phân biệt request đã được acknowledge hay chưa, durability đang ở chế độ nào và bao nhiêu shard copies còn tồn tại.

| Tình huống | request durability | async durability | Điều client nên làm |
|---|---|---|---|
| JVM/OS crash trước fsync | Request chưa được acknowledge; kết quả operation có thể chưa rõ với client | Operation chưa sync có thể mất dù request đã được acknowledge | Xem kết quả là unknown nếu mất response; retry idempotent |
| Node crash sau acknowledgement | Operation đã fsync theo cam kết trên các shard copies liên quan | Operation sau lần sync gần nhất vẫn có thể mất | Kiểm tra recovery và dữ liệu bằng ID |
| Primary mất trong lúc replication | Elasticsearch xử lý failover; response có thể timeout hoặc operation được retry nội bộ | Tương tự, nhưng còn thêm cửa sổ async chưa sync | Không đoán kết quả từ timeout; dùng idempotency key |
| Replica mất | Replica có thể bị loại khỏi in-sync set sau khi master xác nhận; redundancy giảm | Tương tự, cộng thêm rủi ro async | Theo dõi shard allocation và phục hồi replica |
| Toàn bộ shard copies bị mất | Không có replica để phục hồi; cần snapshot hoặc replay nguồn ngoài | Có thể mất thêm acknowledged writes chưa sync | Khôi phục từ snapshot/nguồn dữ liệu |
| Storage không thực hiện đúng fsync | Cam kết durability bị suy yếu | Cam kết durability bị suy yếu | Dùng storage stack được hỗ trợ và kiểm thử failure thực tế |

### 11.1. Crash trước khi response tới client

Client timeout không chứng minh Elasticsearch chưa ghi document. Có thể:

- Request chưa tới primary.
- Primary đã áp dụng operation nhưng chưa replicate xong.
- Operation đã được acknowledge nội bộ nhưng response bị mất trên network.
- Client nhận timeout trong khi server vẫn đang xử lý.

Đây là **ambiguous outcome**: ứng dụng không biết chắc operation đã được áp dụng hay chưa. Không retry bằng cách tạo ID ngẫu nhiên mới nếu điều đó có thể tạo duplicate business event.

### 11.2. Mất primary sau khi operation được acknowledge

Với request durability và replica in-sync được triển khai trên node/storage độc lập, operation đã acknowledge có thể được phục hồi từ replica nếu primary mất. Cluster sẽ bầu/promote một shard copy phù hợp và phục hồi replication group.

Nếu index không có replica hoặc replica duy nhất nằm cùng failure domain với primary, khả năng chịu lỗi vật lý giảm đáng kể.

### 11.3. Mất replica

Primary vẫn có thể tiếp tục write sau khi shard copy lỗi được loại khỏi in-sync set theo quy trình của cluster. Tuy nhiên, trong thời gian chưa tạo lại replica, shard chỉ còn ít bản sao hơn và dễ tổn thương hơn nếu xảy ra thêm sự cố.

### 11.4. Mất toàn bộ bản sao

Translog request không bảo vệ trước việc tất cả bản sao và storage cùng mất. Ví dụ xóa nhầm index, hỏng cả vùng lưu trữ, lỗi thao tác vận hành hoặc thảm họa vùng có thể vượt quá phạm vi bảo vệ của replication.

Cần snapshot định kỳ ở repository ngoài cluster và kiểm thử restore. Với dữ liệu quan trọng, giữ nguồn event/database gốc để có thể replay khi phù hợp.

## 12. Recovery sau crash

Khi shard khởi động lại, Elasticsearch sử dụng Lucene commit point gần nhất làm nền, sau đó replay các operation cần thiết từ translog.

~~~mermaid
flowchart TD
    CRASH["Node / shard stopped"] --> STORE["Open last Lucene commit point"]
    STORE --> LOG["Read translog generations"]
    LOG --> REPLAY["Replay operations after commit"]
    REPLAY --> CHECK["Validate shard state"]
    CHECK --> READY["Shard becomes available"]
    CHECK --> FAIL["Corruption / unrecoverable copy"]
    FAIL --> REPLICA["Recover from another in-sync copy"]
    FAIL --> SNAPSHOT["Restore snapshot if no usable copy"]
~~~

Nếu translog bị hỏng hoặc checksum không hợp lệ, Elasticsearch có thể từ chối allocate shard copy đó và phục hồi từ replica khác nếu có. Không tự xóa file translog, chỉnh file shard trên disk hoặc copy thủ công translog giữa các node để chữa lỗi.

### 12.1. Replica recovery

Khi một replica quay lại sau thời gian offline, Elasticsearch có thể đồng bộ operation history nếu retention/soft deletes và trạng thái shard cho phép; nếu không, có thể phải thực hiện file-based recovery. Việc giữ đủ lịch sử operation giúp recovery hiệu quả hơn, nhưng không thay thế replica đang hoạt động.

### 12.2. Snapshot recovery

Snapshot là bản backup ở repository ngoài cluster. Snapshot có thể phục hồi index sau khi xóa nhầm hoặc mất hạ tầng; nó cũng có thể bảo vệ cluster state và feature state theo phạm vi snapshot.

Snapshot có RPO theo lịch chạy. Nếu snapshot cuối cách thời điểm sự cố một giờ, các thay đổi sau snapshot có thể cần replay từ nguồn khác. Không coi snapshot là thay thế request durability.

Tài liệu: <https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore>.

## 13. Retry an toàn và idempotency

Khi client mất kết nối sau khi gửi write, kết quả có thể unknown. Retry là cần thiết cho lỗi tạm thời, nhưng retry không an toàn có thể tạo duplicate hoặc ghi đè dữ liệu mới hơn.

### 13.1. Dùng ID ổn định cho event

Nếu một business event có ID duy nhất, dùng ID đó làm document ID:

~~~http
PUT /payments/_doc/payment-event-2026-000123
{
  "event_id": "payment-event-2026-000123",
  "payment_id": "PAY-9001",
  "status": "captured",
  "amount_minor": 250000
}
~~~

Retry cùng request sẽ nhắm tới cùng document ID thay vì tạo document mới với ID ngẫu nhiên. Tuy nhiên, Index API ghi lại toàn bộ document; retry một payload cũ có thể ghi đè thay đổi mới hơn nếu có writer khác. Chọn semantics phù hợp với nghiệp vụ.

### 13.2. Dùng create để chống ghi đè

Nếu chỉ muốn tạo event một lần, dùng Create API:

~~~http
PUT /payments/_create/payment-event-2026-000123
{
  "event_id": "payment-event-2026-000123",
  "payment_id": "PAY-9001",
  "status": "captured"
}
~~~

Lần đầu tạo mới sẽ thành công. Retry khi document đã tồn tại trả HTTP 409. Ứng dụng có thể GET theo ID và so sánh event identity/payload để xác nhận đó là lần gửi lặp của cùng event.

Không coi mọi 409 là success: conflict có thể do một event khác đã dùng ID đó.

### 13.3. Retry theo loại lỗi

| Lỗi | Hành động gợi ý |
|---|---|
| 429 / quá tải tạm thời | Retry có exponential backoff và jitter |
| 502/503/504 hoặc network timeout | Kết quả có thể unknown; kiểm tra bằng ID rồi retry idempotent |
| Mapping/parsing 400 | Không retry cùng payload; sửa dữ liệu hoặc schema |
| 409 create conflict | GET theo ID và xác minh event identity |
| Version conflict 409 | Đọc lại trạng thái và áp dụng business merge/retry |
| Authentication/authorization | Sửa credential/quyền; không retry liên tục |

Giới hạn số lần retry và tổng deadline. Ghi lại event ID, request ID và loại lỗi để có thể đối soát.

## 14. Sequence number và primary term

Elasticsearch cấp **_seq_no** cho từng operation và **_primary_term** cho thế hệ primary. Hai giá trị này hỗ trợ optimistic concurrency control, giúp tránh ghi đè thay đổi mới hơn bằng một request dựa trên trạng thái cũ.

Ví dụ response:

~~~json
{
  "_id": "PAY-9001",
  "_seq_no": 362,
  "_primary_term": 2,
  "result": "updated"
}
~~~

Ứng dụng đọc document, giữ seq_no/primary_term rồi gửi update có điều kiện:

~~~http
PUT /payments/_doc/PAY-9001?if_seq_no=362&if_primary_term=2
{
  "payment_id": "PAY-9001",
  "status": "settled",
  "amount_minor": 250000
}
~~~

Nếu document đã được thay đổi sau lần đọc, Elasticsearch trả version conflict thay vì âm thầm ghi đè.

Phân biệt hai mục đích:

- **Idempotency key/document ID:** chống tạo cùng business event nhiều lần.
- **if_seq_no + if_primary_term:** chống lost update khi nhiều writer sửa cùng document.

Chúng bổ trợ nhau nhưng không thay thế nhau.

Tài liệu: <https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control>.

## 15. Cấu hình và kiểm tra translog durability

Đọc setting hiện tại cùng default:

~~~http
GET /orders/_settings?include_defaults=true
~~~

Tìm các thuộc tính:

- **index.translog.durability**
- **index.translog.sync_interval**
- **index.translog.flush_threshold_size**

Đặt durability về request:

~~~http
PUT /orders/_settings
{
  "index.translog.durability": "request"
}
~~~

Nếu có lý do nghiệp vụ để dùng async, cấu hình rõ và ghi nhận RPO:

~~~http
PUT /telemetry/_settings
{
  "index.translog.durability": "async",
  "index.translog.sync_interval": "5s"
}
~~~

Các setting này được cập nhật động theo index trong Elasticsearch. Thay đổi durability không phải thao tác sửa dữ liệu cũ; nó thay đổi cách các write request tiếp theo được đồng bộ.

Không thay request bằng async chỉ để tăng throughput khi chưa đo tác động tới RPO, chưa có nguồn replay và chưa được chủ sở hữu dữ liệu chấp nhận.

## 16. Thiết kế replica và failure domains

Durability phụ thuộc cả translog lẫn vị trí các bản sao.

- Đặt primary và replica trên node khác nhau.
- Với cluster nhiều rack/zone, dùng allocation awareness để phân bố shard copies qua failure domains.
- Đảm bảo node có đủ disk, CPU, heap và network để recovery.
- Theo dõi trạng thái yellow/red và unassigned replicas.
- Không coi tăng number_of_replicas là đủ nếu các replica vẫn nằm cùng một vùng rủi ro.
- Kiểm thử node loss và replica recovery trước khi tuyên bố RPO/RTO.

Một replica đang active có thể bảo vệ khi node primary mất. Nhưng nếu toàn bộ node cùng zone, rack hoặc storage backend gặp sự cố, các bản sao có thể cùng mất.

### 16.1. Cluster health

- **Green:** primary và tất cả replica shard đã được allocate.
- **Yellow:** primary đã allocate nhưng còn replica chưa allocate.
- **Red:** ít nhất một primary shard chưa allocate.

Yellow không có nghĩa dữ liệu chắc chắn đã mất, nhưng redundancy đang giảm. Red nghĩa một phần dữ liệu không thể phục vụ đầy đủ vì primary shard unavailable; cần điều tra nguyên nhân và phục hồi.

## 17. Snapshot, backup và replay nguồn dữ liệu

Một chiến lược bảo vệ dữ liệu có nhiều lớp:

| Lớp | Bảo vệ trước | Không thay thế |
|---|---|---|
| Translog request | Crash thông thường của node/shard copy theo fsync | Backup ngoài cluster |
| Replica | Mất một node/shard copy khi replica còn hợp lệ | Mất toàn bộ failure domain |
| Snapshot repository | Xóa nhầm, hỏng cluster, phục hồi sang cluster khác | Replay các event mới hơn snapshot nếu cần RPO thấp |
| Source database/event log | Tái tạo dữ liệu từ hệ thống nguồn | Snapshot cấu hình và trạng thái toàn bộ Elastic Stack |

Dùng Snapshot Lifecycle Management (SLM) để lên lịch snapshot, đặt retention và thường xuyên kiểm thử restore. Snapshot nên nằm ở storage độc lập với cluster cần bảo vệ.

Đặt mục tiêu:
- **RPO:** chấp nhận mất tối đa bao nhiêu dữ liệu theo thời gian.
- **RTO:** cần bao lâu để phục hồi dịch vụ.
- **Retention:** giữ bao nhiêu phiên bản backup.
- **Restore test:** ai thực hiện, tần suất và tiêu chí xác nhận.

Đừng chỉ kiểm tra snapshot job trả success. Hãy thử restore vào môi trường khác, kiểm tra số document, mapping, alias, template và pipeline.

## 18. Monitoring và chẩn đoán

Theo dõi cả durability, replication và trạng thái cluster.

### 18.1. Index stats

~~~http
GET /orders/_stats/translog,flush,indexing?level=shards
~~~

Các nhóm số liệu hữu ích:

- Translog operations và translog size.
- Số lần flush.
- Tổng thời gian flush.
- Indexing operations và thời gian indexing.
- Chênh lệch giữa shard copies khi có sự cố.

### 18.2. Cluster và shard allocation

~~~http
GET /_cluster/health/orders?level=shards
~~~

~~~http
GET /_cat/shards/orders?v
~~~

Dùng các API này để kiểm tra primary/replica đang ở node nào, shard có unassigned không và cluster đang green/yellow/red.

### 18.3. Alert nên có

- Replica unassigned kéo dài.
- Cluster chuyển yellow/red.
- Write rejection, timeout hoặc bulk item error tăng.
- Disk watermark hoặc disk gần đầy.
- Translog size/recovery time tăng bất thường.
- Node restart hoặc shard recovery lặp lại.
- Snapshot thất bại hoặc quá hạn.
- Replica recovery không hoàn tất trong SLA.

Không đặt alert chỉ dựa vào HTTP 5xx. Một bulk response HTTP 200 vẫn có thể chứa item errors; phải theo dõi lỗi ở cấp item.

## 19. Hiệu năng và trade-off

**request** durability có thêm chi phí fsync và replication acknowledgement trên write path. **async** gom sync theo chu kỳ, có thể tăng throughput nhưng mở cửa sổ mất dữ liệu.

Một số cách tối ưu ít ảnh hưởng tới durability:

- Dùng bulk để gom nhiều document trong một request.
- Đặt batch size phù hợp, tránh bulk quá lớn gây áp lực heap và network.
- Dùng replica ở failure domain độc lập và đủ tài nguyên.
- Giữ refresh interval theo nhu cầu search visibility; không ép refresh sau mọi write.
- Tránh flush thủ công liên tục.
- Dùng connection pooling và retry có backoff ở client.
- Đo P50/P95/P99 write latency, throughput, fsync/flush time và replication lag theo workload.
- Tách index có SLA durability khác nhau nếu business domain thực sự khác nhau.

Không nên chọn async chỉ vì một benchmark nhỏ nhanh hơn. Hãy chạy benchmark với failure test, workload production-like và chấp nhận RPO bằng văn bản.

## 20. Tích hợp Java API Client

Ví dụ gửi một index request và đọc metadata trả về:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

public class OrderWriteService {
    private final ElasticsearchClient client;

    public OrderWriteService(ElasticsearchClient client) {
        this.client = client;
    }

    public WriteReceipt index(OrderDocument order) throws Exception {
        IndexResponse response = client.index(request -> request
            .index("orders")
            .id(order.id())
            .document(order)
        );

        int failedCopies = response.shards().failed();

        if (failedCopies > 0) {
            // Ghi nhận trạng thái replication và cảnh báo theo policy.
            // Không tự kết luận operation chưa được áp dụng.
        }

        return new WriteReceipt(
            response.id(),
            response.result().jsonValue(),
            response.seqNo(),
            response.primaryTerm(),
            response.shards().successful(),
            failedCopies
        );
    }

    public record WriteReceipt(
        String id,
        String result,
        long sequenceNumber,
        long primaryTerm,
        int successfulCopies,
        int failedCopies
    ) {}
}
~~~

Kiểu response và builder có thể khác nhẹ giữa các phiên bản **elasticsearch-java**; hãy dùng đúng dependency version của dự án. Khi tích hợp, lưu document ID, seq_no, primary_term và thông tin shard response đủ để đối soát.

### 20.1. Gửi request chờ shard copies active

REST API minh họa:

~~~http
PUT /orders/_doc/ORD-8001?wait_for_active_shards=2
{
  "status": "paid"
}
~~~

Nếu Java API Client version đang dùng expose waitForActiveShards, có thể cấu hình tương ứng trong request builder. Hãy kiểm tra generated API của dependency hiện tại thay vì giả định mọi version có cùng method signature.

### 20.2. Bulk response

Với bulk, kiểm tra errors() trước, sau đó duyệt từng item để lấy status, ID và error. Không coi bulk request thành công ở cấp HTTP là tất cả document đã được index.

## 21. Thiết kế retry trong Spring Boot

Một service production nên tách việc gửi write khỏi quyết định retry:

1. Tạo business event ID ổn định.
2. Dùng ID đó làm document ID hoặc idempotency key.
3. Gửi request với timeout phù hợp.
4. Nếu nhận response, lưu result và seq_no/primary_term.
5. Nếu timeout/network reset, đánh dấu outcome unknown.
6. GET theo ID hoặc dùng create semantics để xác định event đã tồn tại chưa.
7. Retry lỗi tạm thời với exponential backoff và jitter.
8. Đưa lỗi dữ liệu hoặc mapping vào dead-letter flow.
9. Ghi metric cho success, duplicate, conflict, unknown outcome và exhausted retries.

Pseudo-code:

~~~java
public WriteOutcome writeWithRetry(OrderEvent event) {
    String documentId = event.eventId();

    try {
        return createEvent(documentId, event);
    } catch (DuplicateDocumentException duplicate) {
        return verifyExistingEvent(documentId, event);
    } catch (TimeoutException | IOException uncertain) {
        return verifyThenRetry(documentId, event);
    }
}
~~~

Đây là cấu trúc minh họa; exception type cụ thể phụ thuộc HTTP transport và Java API Client version. verifyExistingEvent cần so sánh event ID và nội dung nghiệp vụ, không chỉ kiểm tra document tồn tại.

### 21.1. Retry không đồng nghĩa exactly-once

Network có thể làm mất response sau khi server đã áp dụng operation. Client không thể suy ra trạng thái commit chỉ từ việc không nhận được response.

Exactly-once ở cấp business thường được xây dựng bằng:
- ID/idempotency key ổn định.
- Create hoặc conditional update.
- Kiểm tra duplicate.
- Optimistic concurrency control.
- Outbox/inbox hoặc event log ở hệ thống nguồn.
- Quy trình reconciliation cho trạng thái unknown.

## 22. Kiểm thử failure scenario

Không kiểm thử mất dữ liệu bằng cách kill node production. Dùng môi trường lab có snapshot/seed data và kịch bản lặp lại.

| Thử nghiệm | Cách thực hiện trong lab | Điều cần quan sát |
|---|---|---|
| Node restart bình thường | Restart một node có shard | Shard recovery và translog replay |
| Primary node loss | Dừng node đang giữ primary | Promotion, request retry, cluster health |
| Replica node loss | Dừng node replica | In-sync set, shard allocation, redundancy |
| Network timeout | Giới hạn hoặc ngắt network có kiểm soát | Ambiguous outcome, retry theo ID |
| Bulk partial failure | Gửi một item sai mapping | errors và từng item response |
| async durability window | Chạy write liên tục rồi dừng node trong lab trước sync | Operation được acknowledge nhưng có thể mất |
| Snapshot restore | Tạo snapshot rồi restore sang index/cluster lab | RPO, số document, mapping và alias |

### 22.1. So sánh GET và Search

Sau khi index document mà không refresh:

- GET theo ID có thể trả document mới ngay.
- Search có thể chưa thấy document.
- Sau refresh, Search mới thấy document.

Thử nghiệm này chứng minh visibility khác durability. Đừng kết luận document chưa được lưu chỉ vì search chưa thấy.

### 22.2. Kiểm tra dữ liệu sau recovery

Dùng deterministic IDs để đối chiếu:
- Số event nguồn.
- Số document Elasticsearch.
- Event ID bị thiếu hoặc duplicate.
- Sequence/version mới nhất.
- Bulk item failures và retry queue còn tồn.

Ghi lại thời điểm request, response, timeout và node failure để tái dựng timeline.

## 23. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách hiểu đúng |
|---|---|---|
| HTTP 200 nghĩa mọi bulk item thành công | Bỏ sót document lỗi | Kiểm tra errors và từng item |
| Acknowledged nghĩa Search thấy ngay | Báo sai dữ liệu chưa searchable | Refresh kiểm soát search visibility |
| Refresh đồng nghĩa fsync | Đánh giá sai durability | Refresh mở segment; translog fsync là việc khác |
| Flush sau mỗi write sẽ an toàn hơn | Tăng chi phí và tạo overhead | Dùng durability request; để Elasticsearch tự flush |
| wait_for_active_shards=all là transaction | Nghĩ tất cả replica chắc chắn sống suốt write | Đây là precondition trước request |
| Có replica là không thể mất dữ liệu | Bỏ qua correlated failure và mất toàn bộ copies | Bổ sung failure domains và snapshot |
| async chỉ tăng latency nhẹ | Không tính acknowledged writes có thể mất | Chấp nhận RPO và nguồn replay rõ ràng |
| Timeout nghĩa write thất bại | Retry tạo duplicate | Xem outcome là unknown và xác minh theo ID |
| Retry PUT luôn an toàn | Payload cũ có thể ghi đè bản mới | Dùng ID ổn định, OCC hoặc create semantics |
| seq_no thay thế idempotency key | Không chống duplicate business event | OCC và idempotency giải quyết hai vấn đề khác nhau |
| Snapshot thay translog | Bỏ lỡ thay đổi sau snapshot | Snapshot là backup theo lịch, translog là recovery log |
| Replica cùng rack vẫn đủ an toàn | Một sự cố rack có thể mất mọi copies | Phân bố qua failure domains |

## 24. Quy trình vận hành đề xuất

Khi thiết kế một index có yêu cầu correctness:

1. **Phân loại dữ liệu:** xác định dữ liệu có thể replay, dữ liệu quan trọng và dữ liệu không được mất.
2. **Đặt RPO/RTO:** thống nhất mục tiêu với owner nghiệp vụ.
3. **Chọn durability:** mặc định request cho dữ liệu quan trọng; chỉ dùng async khi chấp nhận loss window.
4. **Thiết kế replicas:** phân bố primary/replica trên failure domains độc lập.
5. **Chọn active-shard precondition:** quyết định có cần chờ một hay nhiều shard copies trước write.
6. **Thiết kế ID và retry:** deterministic ID, create semantics hoặc OCC tùy use case.
7. **Xử lý bulk:** kiểm tra từng item và tách lỗi dữ liệu khỏi lỗi tạm thời.
8. **Thiết lập refresh:** chỉ chờ search visibility khi use case cần.
9. **Thiết lập snapshot:** repository ngoài cluster, retention và restore test.
10. **Theo dõi:** shard health, translog, flush, indexing latency, rejected writes và snapshot status.
11. **Diễn tập sự cố:** node loss, timeout, replica failure, recovery và reconciliation.

## 25. Bài tập thực hành

### Bài 1 — Quan sát translog settings

Tạo index lab và đọc settings với include_defaults=true. Ghi lại durability, sync_interval và flush_threshold_size.

### Bài 2 — So sánh request và async

Chạy cùng workload với hai cấu hình. Đo throughput và P95 write latency. Trong lab, thử restart node ở các thời điểm khác nhau và đối chiếu các operation đã acknowledge.

### Bài 3 — Acknowledgement và replica

Tạo index có một replica. Gửi write khi cả hai copies active, sau đó tắt replica trong lab. Theo dõi response, _shards, in-sync copies và cluster health.

### Bài 4 — wait_for_active_shards

Thử wait_for_active_shards=1, 2 và all khi replica active/unassigned. Ghi nhận request chờ, timeout và giới hạn của precondition.

### Bài 5 — Refresh và GET

Index document không refresh. So sánh GET by ID và search; sau đó thử refresh=wait_for và refresh thủ công.

### Bài 6 — Bulk partial failure

Gửi bulk gồm document hợp lệ và document sai mapping. Viết client kiểm tra top-level errors và từng item response.

### Bài 7 — Idempotent retry

Mô phỏng timeout sau khi gửi request. Retry cùng event ID bằng create semantics; xử lý 409 bằng GET và so sánh payload.

### Bài 8 — Optimistic concurrency

Đọc seq_no/primary_term, cập nhật document từ hai client. Xác minh request dùng token cũ nhận version conflict.

### Bài 9 — Snapshot và restore

Tạo snapshot, xóa index lab và restore. Kiểm tra document count, mapping, alias, template và thời gian phục hồi.

### Bài 10 — Failure drill

Viết runbook cho primary loss, replica loss, network timeout và toàn bộ shard copies unavailable. Mỗi tình huống phải có cách xác định dữ liệu đã acknowledge, cách phục hồi và bước reconciliation.

## 26. Kiến thức cần ghi nhớ

- Translog ghi operation cần thiết để phục hồi shard sau Lucene commit point gần nhất.
- Mỗi shard copy có translog riêng.
- Fsync translog là mốc durability; append vào buffer chưa đồng nghĩa dữ liệu đã được đồng bộ xuống storage.
- index.translog.durability=request là mặc định và chờ fsync/commit sau mỗi write request.
- async sync theo index.translog.sync_interval; operation đã acknowledge sau lần sync gần nhất có thể mất khi crash.
- sync_interval mặc định là 5 giây; không coi đó là RPO chính xác trong mọi failure.
- Write acknowledgement dựa trên primary và in-sync copies; replica lỗi có thể bị loại khỏi in-sync set sau khi master xác nhận.
- wait_for_active_shards kiểm tra số shard copies active trước khi write bắt đầu.
- Acknowledgement không đồng nghĩa document đã searchable; refresh kiểm soát search visibility.
- Flush tạo Lucene commit point và translog generation mới; thường để Elasticsearch tự quản lý.
- Bulk có thể trả HTTP 200 nhưng một số item thất bại.
- Timeout có thể là ambiguous outcome; dùng ID ổn định và retry idempotent.
- if_seq_no cùng if_primary_term bảo vệ cập nhật cạnh tranh; chúng không thay thế idempotency key.
- Replica giúp chịu lỗi node; snapshot ngoài cluster giúp khôi phục khi mất toàn bộ shard copies.
- Monitoring cần bao gồm shard health, translog, flush, write errors, timeouts, recovery và snapshot.
- Correctness là kết hợp durability, replication, retry, backup và reconciliation.

Translog bảo vệ các operation mới trong vòng đời của shard; acknowledgement xác định khi nào Elasticsearch có thể xác nhận write theo replication và durability policy; refresh quyết định khi nào search nhìn thấy thay đổi. Hiểu riêng từng mốc và kiểm thử failure window giúp ứng dụng tránh mất dữ liệu, duplicate event và kết luận sai khi request timeout.

## 27. Tài liệu tham khảo

- [Translog settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/translog)
- [Reading and writing documents](https://www.elastic.co/docs/deploy-manage/distributed-architecture/reading-and-writing-documents)
- [The refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Flush API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-flush)
- [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Create API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Index settings API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-put-settings)
