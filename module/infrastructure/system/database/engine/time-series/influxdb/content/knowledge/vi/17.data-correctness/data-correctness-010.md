# Giới hạn giao dịch, tính nhất quán và bảo đảm đọc sau ghi theo sản phẩm

> **Chương:** Tính đúng đắn dữ liệu  
> **Phạm vi:** Làm rõ InfluxDB bảo đảm điều gì khi ghi một điểm hoặc một batch; phân biệt tính nguyên tử, độ bền, tính nhất quán và khả năng đọc sau ghi; đối chiếu InfluxDB 1.x, 2.x và 3.x theo từng sản phẩm, endpoint và topology triển khai.
>
> **Kết quả cần đạt:** Đọc đúng ý nghĩa phản hồi ghi; biết khi nào batch có thể được ghi một phần; hiểu ảnh hưởng của WAL, hinted handoff và replication; thiết kế luồng ghi/đọc có retry an toàn; và không áp đặt giả định ACID của cơ sở dữ liệu quan hệ lên time-series database.

## 1. Bốn khái niệm cần tách biệt

Khi ứng dụng gửi metrics, dữ liệu cảm biến hoặc sự kiện tới InfluxDB, một phản hồi HTTP thành công không tự động trả lời tất cả câu hỏi về dữ liệu. Cần phân biệt bốn khái niệm:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tính nguyên tử (atomicity)** | Nếu một batch có dòng lỗi, các dòng hợp lệ có được ghi không? | Batch 100 điểm, 2 điểm sai kiểu |
| **Độ bền (durability)** | Sau khi server xác nhận, dữ liệu đã được ghi vào vùng lưu trữ bền vững nào? | WAL đã được đồng bộ hay mới nằm trong bộ đệm |
| **Khả năng đọc sau ghi (read-after-write visibility)** | Sau phản hồi thành công, truy vấn có thấy dữ liệu vừa ghi không? | Ghi một điểm rồi query ngay |
| **Tính nhất quán giữa replica (replica consistency)** | Node khác hoặc query replica đã nhìn thấy cùng dữ liệu chưa? | Ingest node xác nhận nhưng query node đang bắt kịp WAL |

Các khái niệm này liên quan nhưng không đồng nghĩa:

- Batch được xử lý toàn bộ hoặc không xử lý gì không chứng minh dữ liệu đã bền vững trên đĩa/object store.
- Dữ liệu đã bền vững không có nghĩa mọi replica đã nhận dữ liệu.
- Một điểm có thể đọc được trên node nhận ghi nhưng chưa đọc được trên query node khác.
- HTTP 2xx có thể chỉ có nghĩa request đã được đưa vào hàng đợi, tùy sản phẩm.

### 1.1. InfluxDB không phải hệ quản trị giao dịch quan hệ tổng quát

InfluxDB tối ưu cho ingest liên tục, dữ liệu có timestamp và truy vấn theo chuỗi thời gian. Mô hình ghi bằng line protocol và API write không cung cấp hợp đồng giao dịch ACID nhiều câu lệnh như một hệ quản trị quan hệ.

Không thiết kế luồng nghiệp vụ dựa trên giả định có thể:

1. Mở một transaction.
2. Ghi nhiều measurement hoặc nhiều batch.
3. Đọc các thay đổi chưa commit từ một session khác.
4. Commit tất cả cùng lúc hoặc rollback toàn bộ.

Các API ghi được mô tả theo request/batch; SQL query API được thiết kế để truy vấn. Tính nguyên tử của một request, nếu có, không mở rộng thành transaction xuyên nhiều request, nhiều bucket/database hoặc nhiều dịch vụ.

Nếu nghiệp vụ cần một thao tác nhiều bước không được phép dở dang, hãy điều phối bằng ứng dụng: ghi trạng thái công việc, lưu checkpoint, retry idempotent và chỉ công bố kết quả sau khi tất cả bước đã được xác minh.

### 1.2. Phân biệt point, line và batch

Trong line protocol:

- Một **line** mô tả một point, gồm measurement/table, tag set, field set và timestamp.
- Một **batch** thường là nhiều line gửi trong cùng HTTP request.
- Một request có thể chứa nhiều measurement và nhiều tag set.

Ví dụ:

~~~text
temperature,device_id=s01,site=hcm value=25.4,quality=1i 1796544000000000000
temperature,device_id=s02,site=hcm value=26.1,quality=1i 1796544000000000000
humidity,device_id=s01,site=hcm value=62.5 1796544000000000000
~~~

Đây là ba line trong cùng payload. Việc server chấp nhận hoặc từ chối chúng phụ thuộc endpoint, sản phẩm và tùy chọn partial write.

Không suy ra rằng ba line tạo thành một transaction nghiệp vụ. Nếu line thứ hai lỗi, kết quả của line thứ nhất và thứ ba có thể khác nhau theo sản phẩm.

---

## 2. Đọc phản hồi ghi: HTTP 2xx chưa đủ để kết luận

Mã HTTP phải được diễn giải theo đúng API và sản phẩm:

| Phản hồi | Ý nghĩa thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| 204 No Content | Request được ghi thành công theo hợp đồng endpoint | Sản phẩm có ghi đồng bộ không; batch có đầy đủ không |
| 201 Created | Một số sản phẩm InfluxDB 3 dùng khi batch được ghi một phần | Đọc response body để biết dòng nào bị từ chối |
| 400 Bad Request | Cú pháp hoặc dữ liệu không hợp lệ; có thể toàn bộ hoặc một phần bị từ chối | Response body và tùy chọn partial write |
| 422 Unprocessable Entity | InfluxDB 2.x OSS có thể ghi các điểm hợp lệ và từ chối điểm lỗi | Không retry nguyên batch một cách mù quáng |
| 401/403 | Xác thực hoặc quyền không hợp lệ | Token, scope, bucket/database |
| 413 | Payload quá lớn | Chia batch và xác minh lại |
| 429/503 | Bị giới hạn hoặc tạm thời không nhận ghi | Retry có backoff theo hướng dẫn và header |

Không dùng riêng mã trạng thái để suy ra tính nguyên tử. Ví dụ InfluxDB OSS 2.x có thể trả 422 khi một phần điểm bị từ chối, trong khi InfluxDB 3 Core native write endpoint mặc định cũng có thể trả 400 khi đã ghi các line hợp lệ và loại line lỗi.

Một response có thể chứa thông tin dòng bị lỗi. Ứng dụng cần lưu lại:

- HTTP status.
- Response body.
- Endpoint và phiên bản server.
- Batch identifier do ứng dụng tạo.
- Số line gửi, số line được xác nhận và số line bị từ chối.
- Timestamp precision và bucket/database đích.

Nếu không lưu thông tin này, việc retry có thể tạo điểm trùng hoặc bỏ mất dữ liệu hợp lệ đã được server nhận.

---

## 3. InfluxDB 1.x: WAL, ghi cục bộ và Enterprise cluster consistency

### 3.1. InfluxDB 1.x OSS: WAL và cache trên một node

InfluxDB 1.x sử dụng storage engine TSM. Trên một node, luồng ghi điển hình:

1. Server nhận line protocol và xác thực dữ liệu.
2. Point được append vào Write-Ahead Log (WAL).
3. WAL được fsync xuống đĩa.
4. Dữ liệu được đưa vào cache trong bộ nhớ.
5. Phản hồi thành công được gửi về client.
6. Query đọc dữ liệu bằng cách kết hợp cache và TSM files.

WAL cho phép khôi phục điểm mới sau khi process khởi động lại. Cache làm điểm mới có thể được query mà không cần chờ compaction thành TSM file.

~~~mermaid
flowchart TD
    A["HTTP /write"] --> B["Parse và validate"]
    B --> C["Append WAL"]
    C --> D["fsync WAL"]
    D --> E["Update cache"]
    E --> F["HTTP success"]
    E --> G["Query cache + TSM"]
    C --> H["Snapshot / compaction"]
    H --> I["TSM files"]
~~~

Với một node OSS khỏe mạnh, phản hồi ghi thành công gắn với việc ghi WAL bền vững và cache được cập nhật. Query trên node đó có thể đọc dữ liệu mới từ cache.

Điều này không tạo ra transaction nhiều request. Nó mô tả đường đi của một write request trong storage engine.

### 3.2. Batch ở InfluxDB 1.x không phải transaction nghiệp vụ

Một payload có nhiều line có thể phát sinh lỗi từng điểm, ví dụ:

- Sai cú pháp line protocol.
- Timestamp không hợp lệ.
- Field type conflict.
- Vi phạm retention policy.
- Giới hạn series/tag của cấu hình.

InfluxDB có thể báo partial write nếu một số điểm trong batch lỗi trong khi điểm khác đã được ghi. Nếu client chỉ thấy một thông báo lỗi tổng quát và retry toàn bộ payload, các điểm đã được ghi có thể được gửi lại.

Cần xử lý lỗi theo từng line hoặc chia batch đủ nhỏ để có thể xác định chính xác phần đã được nhận.

### 3.3. InfluxDB 1.x Enterprise: consistency là số replica xác nhận

Trong InfluxDB Enterprise v1 cluster, tham số **consistency** của endpoint **/write** quy định số replica phải xác nhận trước khi node điều phối trả thành công.

| Mức | Điều kiện trả thành công |
| --- | --- |
| **any** | Một node xác nhận hoặc node nhận ghi đưa dữ liệu vào hinted handoff |
| **one** | Ít nhất một replica xác nhận; chỉ đưa vào hinted handoff thì chưa đủ |
| **quorum** | Đa số replica xác nhận |
| **all** | Tất cả replica của shard xác nhận |

Ví dụ:

~~~text
POST /write?db=metrics&consistency=quorum
~~~

Với replication factor bằng 2, **quorum** tương đương **all**. Với replication factor lớn hơn 2, **quorum** yêu cầu đa số replica.

Mức consistency này điều chỉnh **write acknowledgement** trong cluster. Nó không phải một transaction bao trùm nhiều request và không thay thế việc hiểu cách query được định tuyến tới replica.

### 3.4. Hinted handoff làm cho write failure không đồng nghĩa dữ liệu chắc chắn mất

Khi replica không khả dụng, InfluxDB Enterprise có thể xếp write vào hinted handoff để gửi lại khi node phục hồi.

Hệ quả:

- Với **any**, việc đưa vào hinted handoff có thể đủ để node điều phối trả success.
- Với **one** hoặc **quorum**, request có thể trả failure nếu chưa đủ replica xác nhận, nhưng dữ liệu vẫn có thể được ghi thành công sau đó khi hinted handoff được phát lại.
- Với **all**, client chỉ nhận success khi tất cả replica xác nhận; nếu một replica lỗi, client có thể nhận failure dù một số node đã ghi hoặc queue dữ liệu.

Do đó, retry ngay sau mọi HTTP failure có thể gửi lại dữ liệu đã được một phần cluster nhận. Client cần có chiến lược idempotency và đối soát.

### 3.5. Read-after-write trong Enterprise v1

Một query trong cluster được điều phối tới các node chứa replica của shard. Với write consistency thấp như **one**, một replica có thể đã xác nhận trong khi replica khác vẫn đang nhận dữ liệu qua hinted handoff.

Vì vậy:

- Query đọc từ replica đã nhận ghi có thể thấy điểm mới.
- Query đọc từ replica chưa bắt kịp có thể chưa thấy điểm đó.
- Hinted handoff hoàn tất giúp replica hội tụ, nhưng không biến từng request thành transaction đồng bộ trên mọi node.

Nếu nghiệp vụ cần khả năng đọc tức thì trên mọi đường query, phải thiết kế và kiểm thử cả write consistency, replication factor, định tuyến query và trạng thái hinted handoff. Không suy ra bảo đảm đọc toàn cluster chỉ từ việc một write trả success.

---

## 4. InfluxDB 2.x OSS: ghi đồng bộ trên TSM

### 4.1. Write API và WAL

InfluxDB OSS 2.x tiếp tục sử dụng storage engine TSM. API phổ biến là:

~~~text
POST /api/v2/write?org=ORG&bucket=BUCKET&precision=ns
~~~

Trong OSS, write endpoint xử lý đồng bộ. Storage engine ghi WAL, fsync, cập nhật cache và trả response sau khi dữ liệu được ghi thành công. Điểm mới có thể được query từ cache và TSM.

Luồng này phù hợp với ứng dụng ghi một điểm hoặc batch rồi truy vấn lại trên cùng instance sau phản hồi thành công.

### 4.2. Partial write ở InfluxDB OSS 2.x

API có thể trả:

- **204 No Content:** tất cả dữ liệu của request đã được ghi.
- **422 Unprocessable Entity:** một phần hoặc toàn bộ dữ liệu bị từ chối; các điểm hợp lệ vẫn được ingest và queryable.

Ví dụ batch có hai line:

~~~text
sensor_reading,device_id=s01 temperature_c=25.4 1796544000000000000
sensor_reading,device_id=s02 temperature_c="hot" 1796544000000000000
~~~

Giả sử field **temperature_c** đã được xác lập kiểu float. Line thứ hai ghi string nên bị schema conflict. InfluxDB có thể ghi line thứ nhất, từ chối line thứ hai và trả 422 cùng thông tin lỗi.

**Không diễn giải 422 là toàn bộ batch đã rollback.** Các điểm hợp lệ có thể đã được ghi và queryable.

### 4.3. Đọc sau ghi trên OSS 2.x có giới hạn gì?

Trên một instance OSS 2.x, API write đồng bộ và storage engine đưa dữ liệu vào WAL/cache trước khi trả success. Tuy nhiên, điều này không đồng nghĩa với một mức cô lập transaction mạnh cho nhiều request hoặc nhiều query đồng thời.

Tài liệu thiết kế InfluxDB cũng lưu ý hệ thống ưu tiên read/write throughput hơn strong consistency; ở tốc độ ingest rất cao, query có thể không bao gồm dữ liệu mới nhất ngay tại thời điểm thực thi. Vì vậy:

- Chờ phản hồi write trước khi gửi query phụ thuộc vào dữ liệu vừa ghi.
- Khi tải ingest cao, kiểm thử read-after-write bằng workload thật.
- Nếu query phục vụ một quyết định không thể sai, cần cơ chế xác minh hoặc trạng thái xử lý ở ứng dụng.
- Không xem một query chạy đồng thời với nhiều write là snapshot transaction xuyên suốt các request.

### 4.4. Cập nhật và xóa không phải thao tác transaction tổng quát

InfluxDB hạn chế update/delete để tối ưu luồng dữ liệu chủ yếu là append. Ghi lại point trùng identity có quy tắc merge field riêng; xóa dữ liệu có thể được xử lý qua tombstone và compaction.

Không dùng update/delete như các câu lệnh SQL transactional có thể rollback cùng với các lần ghi khác.

---

## 5. InfluxDB Cloud (TSM): 2xx có thể chỉ xác nhận đã xếp hàng

InfluxDB Cloud powered by TSM có đường ghi bất đồng bộ:

1. API xác thực request.
2. Nếu request được queue, API trả HTTP 2xx.
3. Hệ thống xử lý write bất đồng bộ.
4. Dữ liệu trở nên queryable sau một khoảng Time To Become Readable (TTBR).

**HTTP 204 không có nghĩa điểm đã queryable ngay.** Nó có nghĩa request đã được thêm vào durable write queue.

### 5.1. TTBR thay đổi theo loại query

Với tài liệu InfluxDB Cloud TSM:

| Trường hợp | Flux | InfluxQL |
| --- | ---: | ---: |
| Field đã tồn tại | Khoảng 1 giây | Khoảng 1 giây |
| Field mới | Khoảng 1 giây | Có thể khoảng 10–15 phút |

Đây là số liệu mô tả hành vi được tài liệu ghi nhận, không phải SLA cố định cho mọi cluster, mọi thời điểm hoặc mọi tải.

InfluxQL sử dụng metadata cache cho field/series. Khi ghi một field mới, metadata cache có thể chưa được cập nhật. Flux không phụ thuộc cache metadata đó theo cùng cách.

### 5.2. Giữ thứ tự các request

Nếu cần Cloud TSM xử lý các write/delete theo thứ tự ứng dụng gửi:

1. Chờ response success của request trước.
2. Sau đó mới gửi request tiếp theo.
3. Nếu cần query ngay, chờ TTBR hoặc dùng polling có backoff.
4. Không coi response 204 là tín hiệu hoàn tất xử lý dữ liệu.

Một request được queue trước request khác không đồng nghĩa dữ liệu đã đọc được ở mọi query path.

### 5.3. Phân biệt Cloud TSM với các sản phẩm Cloud mới

InfluxDB Cloud powered by TSM và các sản phẩm InfluxDB 3 Cloud Serverless/Cloud Dedicated có storage engine, API và semantics khác nhau. Không áp dụng TTBR của Cloud TSM cho Cloud Serverless hoặc Cloud Dedicated.

Luôn xác định tên sản phẩm trong trang About/cluster hoặc endpoint trước khi thiết kế kiểm tra read-after-write.

---

## 6. InfluxDB 3 Core: WAL persistence, partial write và no_sync

### 6.1. Đường đi của dữ liệu trong Core

InfluxDB 3 Core sử dụng storage engine IOx. Luồng ghi chính:

1. Validate line protocol và đưa dữ liệu vào write buffer trong bộ nhớ.
2. Flush WAL ra object storage.
3. Đưa dữ liệu vào queryable buffer.
4. Persist dữ liệu cũ hơn thành Parquet theo chu kỳ.
5. Dùng cache để tăng tốc query trên dữ liệu đã persist.

Theo cấu hình mặc định được tài liệu mô tả, WAL được flush khoảng mỗi giây. Sau khi WAL persistence hoàn tất, dữ liệu được chuyển vào queryable buffer để query.

~~~mermaid
flowchart TD
    A["POST /api/v3/write_lp"] --> B["Validate"]
    B --> C["Write buffer in memory"]
    C --> D["WAL persistence to object store"]
    D --> E["Queryable buffer"]
    E --> F["Query can read recent data"]
    E --> G["Parquet persistence"]
    G --> H["Longer-term storage"]
~~~

Điểm cần tách biệt là thời điểm server xác nhận request và thời điểm dữ liệu đi qua từng giai đoạn. Cấu hình **no_sync** quyết định server có chờ WAL persistence trước khi xác nhận hay không.

### 6.2. no_sync=false: mặc định, chờ WAL persistence

Với native endpoint:

~~~text
POST /api/v3/write_lp?db=metrics&no_sync=false
~~~

**no_sync=false** là mặc định. Server xác nhận write sau khi WAL được flush ra object storage. Điều này giảm rủi ro mất dữ liệu khi process gặp sự cố trước khi WAL persistence hoàn tất, đổi lại độ trễ phản hồi có thể cao hơn.

Sau khi WAL persistence hoàn tất, dữ liệu chuyển sang queryable buffer. Khi API trả 204 cho một batch được chấp nhận đầy đủ, tài liệu write API mô tả dữ liệu trong batch đã được ghi và queryable.

### 6.3. no_sync=true: phản hồi sớm, giảm bảo đảm độ bền

~~~text
POST /api/v3/write_lp?db=metrics&no_sync=true
~~~

Với **no_sync=true**, server có thể phản hồi trước khi WAL persistence hoàn tất. Dữ liệu đã được validate và đưa vào WAL path nhưng chưa có cùng mức xác nhận bền vững như mặc định.

Rủi ro:

- Process hoặc máy chủ gặp sự cố trước khi WAL được persist có thể làm mất dữ liệu vừa được xác nhận sớm.
- Không dùng phản hồi sớm này như một cam kết durability cho dữ liệu không thể tái tạo.
- Không giả định một query ngay sau response sẽ luôn thấy dữ liệu nếu persistence/query availability chưa hoàn tất.

Chỉ chọn **no_sync=true** khi ưu tiên throughput/latency hơn bảo đảm durability của từng request và ứng dụng có khả năng chấp nhận hoặc phục hồi mất dữ liệu.

### 6.4. accept_partial điều khiển tính nguyên tử của batch native

Native endpoint **/api/v3/write_lp** có tham số **accept_partial**:

| Giá trị | Hành vi |
| --- | --- |
| **true** (mặc định) | Ghi các line hợp lệ; từ chối line lỗi; response chỉ ra partial write |
| **false** | Nếu có line lỗi, từ chối toàn bộ batch và không ghi line nào |

Ví dụ yêu cầu all-or-none trong một batch:

~~~text
POST /api/v3/write_lp?db=metrics&accept_partial=false&no_sync=false
~~~

Đây là lựa chọn để tránh batch có một phần dữ liệu được ghi. Tuy nhiên, nó chỉ áp dụng cho **một request/batch** của endpoint này. Nó không tạo transaction xuyên nhiều HTTP request, nhiều database hoặc các bước xử lý ở ứng dụng.

### 6.5. API tương thích v1/v2 trong InfluxDB 3 có semantics riêng

InfluxDB 3 Core cung cấp các endpoint tương thích:

- **/write** cho client InfluxDB 1.x.
- **/api/v2/write** cho client InfluxDB 2.x.

Với các endpoint tương thích này, tài liệu API mô tả hành vi batch khác native v3:

- Nếu bất kỳ line nào không hợp lệ, toàn bộ batch bị từ chối.
- Không hỗ trợ partial write trên các endpoint tương thích này.
- Tham số **accept_partial** bị bỏ qua.
- Tham số **consistency** kiểu InfluxDB 1.x được chấp nhận vì tương thích nhưng bị InfluxDB 3 bỏ qua.

Do đó, cùng server InfluxDB 3 Core nhưng endpoint khác nhau có thể có semantics batch khác nhau. Phải ghi lại endpoint thực tế trong tài liệu tích hợp và kiểm thử.

---

## 7. InfluxDB 3 Enterprise: ingest node, query node và độ trễ replication

### 7.1. Tách vai trò ingest và query

Trong triển khai Enterprise nhiều node, có thể chuyên biệt:

- **Ingest node:** nhận line protocol và xử lý ghi.
- **Query node:** thực thi truy vấn và trả dữ liệu.
- **Compactor node:** xử lý compaction.
- **Process node:** chạy plugin theo trigger.

Một write được ingest node nhận không đồng nghĩa tất cả query node đã có cùng dữ liệu ngay lập tức.

### 7.2. WAL replication đến query node

Query node nhận các WAL file mới từ ingest node qua cơ chế replication. Trong cấu hình storage engine hiện hành, **--replication-interval** có mặc định 250ms để poll WAL mới.

Đây là chu kỳ polling, không phải cam kết rằng mọi điểm đều đọc được sau đúng 250ms. Độ trễ thực tế còn phụ thuộc:

- Ingest node đã flush WAL hay chưa.
- Object storage có đáp ứng tốt hay không.
- Query node có theo kịp replication queue không.
- Node có đang recovery/catch-up sau outage không.
- Tải ingest và tải query tại thời điểm đó.

Nếu query được load balance tới một node đang lag, query có thể trả dữ liệu cũ hơn so với node đã nhận ghi.

### 7.3. Đọc sau ghi trên cluster cần xác định đường đọc

Giả sử client ghi vào ingest node A, nhận success, rồi gửi query qua load balancer tới query node B.

Có hai mốc khác nhau:

1. Write được xác nhận theo durability contract của ingest endpoint.
2. WAL mới đã được query node B replicate và merge vào buffer của node.

Nếu B chưa bắt kịp, query có thể chưa thấy điểm vừa ghi. Khi cần xác minh read-after-write:

- Biết request được route tới ingest node nào.
- Biết query được route tới query node nào.
- Theo dõi trạng thái replication/catch-up.
- Kiểm tra **--replication-interval** và các replication queue/concurrency.
- Không xem object store strong read-after-write là bằng chứng mọi query replica đã đồng bộ.

### 7.4. Object-store consistency là điều kiện hạ tầng riêng

InfluxDB 3 Enterprise yêu cầu object store hỗ trợ:

- Strong read-after-write: GET ngay sau PUT phải thấy object vừa ghi.
- Strong list-after-write: LIST ngay sau PUT phải thấy key mới.
- Conditional PUT-if-not-exists để serialize các thao tác tạo catalog object.

Các yêu cầu này bảo vệ catalog và trạng thái cluster. Chúng không đồng nghĩa với một hợp đồng đọc ngay dữ liệu metrics từ bất kỳ query node nào.

Cần phân biệt hai câu hỏi:

- **Object store:** node có đọc thấy object catalog/WAL đã được ghi không?
- **Query replica:** node đã nhận, merge và phục vụ dữ liệu WAL mới chưa?

Đảm bảo của object store là một điều kiện cần cho cluster hoạt động đúng, không thay thế việc theo dõi WAL replication.

---

## 8. InfluxDB 3 Cloud Serverless và Cloud Dedicated

Các sản phẩm InfluxDB 3 Cloud sử dụng engine/API của thế hệ 3, không nên gộp semantics với Cloud TSM.

Tài liệu write API của Cloud Serverless và Cloud Dedicated mô tả write đồng bộ theo request:

- **204 No Content:** toàn bộ batch được ingest.
- Một response partial-write riêng có thể được trả khi cấu hình cho phép một phần điểm được ingest và phần còn lại bị từ chối.
- **400 Bad Request:** toàn bộ batch bị từ chối khi không có phần hợp lệ hoặc request không thể được chấp nhận.

Cloud Dedicated có thể trả **201 Created** khi cluster cho phép partial write và một phần điểm được ghi/queryable. Cloud Serverless có tài liệu endpoint tương ứng; kiểm tra response contract của đúng sản phẩm và release.

Không lấy mã 204 của Cloud TSM làm quy tắc chung cho Cloud Serverless/Dedicated, cũng không lấy **no_sync** của Core áp dụng mặc định cho mọi dịch vụ managed.

---

## 9. Ma trận semantics theo sản phẩm

| Sản phẩm | Ghi thành công có nghĩa gì? | Partial batch | Đọc sau ghi |
| --- | --- | --- | --- |
| InfluxDB 1.x OSS, một node | WAL đã fsync và cache được cập nhật trước success | Có thể có partial write | Thường queryable trên node nhận ghi sau success |
| InfluxDB 1.x Enterprise | Phụ thuộc any/one/quorum/all và replica ack | Có thể partial write | Replica chưa bắt kịp/hinted handoff có thể làm query khác nhau |
| InfluxDB 2.x OSS | Write đồng bộ; 204 khi tất cả điểm đã ghi | 422 có thể là partial acceptance | Storage engine đưa điểm vào cache/WAL; tải ingest rất cao cần kiểm thử |
| InfluxDB Cloud (TSM) | 2xx xác nhận request được queue | Theo API và rejected-point response | Eventual consistency; phải tính TTBR |
| InfluxDB 3 Core native /api/v3/write_lp | Mặc định chờ WAL persistence nếu no_sync=false | accept_partial=true mặc định; false từ chối cả batch | Sau WAL persistence, dữ liệu vào queryable buffer |
| InfluxDB 3 Core /write hoặc /api/v2/write compatibility | Theo contract endpoint tương thích; thành công trả 204 | Batch bị từ chối toàn bộ nếu có line lỗi | 204 mô tả dữ liệu được ghi và queryable |
| InfluxDB 3 Enterprise cluster | Ingest node xác nhận theo WAL/durability path | Phụ thuộc write API | Query node có thể lag do WAL replication |
| InfluxDB 3 Cloud Serverless/Dedicated | Theo write API của sản phẩm managed | Có thể hỗ trợ partial write theo cấu hình | Đọc theo contract của sản phẩm, không dùng giả định Cloud TSM |

**Cách đọc bảng:** Đây là các semantics được tài liệu sản phẩm mô tả, không phải một SLA độ trễ chung. Cùng một phiên bản lớn nhưng OSS, Cloud, Enterprise và compatibility endpoint có thể khác nhau.

---

## 10. Thiết kế luồng ghi/đọc an toàn

### 10.1. Chờ phản hồi trước khi phụ thuộc vào dữ liệu vừa ghi

Nếu bước tiếp theo cần đọc dữ liệu của bước trước:

1. Gửi write.
2. Chờ response.
3. Kiểm tra response body nếu có partial/error.
4. Xác nhận đúng sản phẩm có synchronous write.
5. Query đúng bucket/database, measurement/table và time range.
6. Nếu dịch vụ eventual hoặc query replica lag, dùng polling có giới hạn và backoff.

Ví dụ quy trình logic:

~~~text
write(batch)
if response indicates complete success:
    query exact series and timestamp
    if point is visible:
        continue
    else:
        wait with bounded backoff
        retry query
else if response indicates partial success:
    inspect rejected lines
    reconcile accepted and rejected points
else:
    classify error before retry
~~~

Không lặp write chỉ vì query chưa thấy điểm nếu endpoint đang có eventual visibility. Việc retry write có thể tạo duplicate hoặc conflict.

### 10.2. Idempotency khi retry

InfluxDB point identity được xác định bởi measurement/table, tag set và timestamp. Retry cùng point identity có thể merge hoặc ghi đè field theo semantics của engine.

Để retry an toàn:

- Giữ timestamp gốc ổn định qua các lần gửi lại.
- Giữ tag set ổn định.
- Lưu batch ID hoặc event ID ở tầng ứng dụng để đối soát.
- Phân biệt retry cùng sự kiện với một sự kiện mới.
- Đọc response body để biết line nào đã được ghi.
- Không tăng timestamp tùy tiện mỗi lần retry để né duplicate.

Với các phiên bản TSM, ghi lại cùng point identity có thể hợp nhất field set và giá trị field mới có thể ghi đè field cũ. InfluxDB 3 Core không nên được dùng như cơ chế upsert dựa vào giả định “lần ghi sau luôn thắng”.

### 10.3. Không retry toàn bộ batch partial mà không phân tích

Giả sử batch có 100 line và server báo 3 line lỗi, 97 line hợp lệ đã được ghi.

Nếu retry nguyên 100 line:

- 97 line cũ có thể gặp lại cùng point identity.
- 3 line lỗi có thể tiếp tục lỗi nếu chưa sửa payload.
- Có thể tạo field conflict hoặc làm thay đổi dữ liệu nếu payload khác.
- Ứng dụng không biết chính xác batch đã hoàn tất hay chưa.

Quy trình đúng:

1. Parse danh sách line bị từ chối.
2. Lưu trạng thái 97 line đã được nhận.
3. Sửa nguyên nhân của 3 line lỗi.
4. Gửi lại chỉ phần chưa được chấp nhận.
5. Query/đối soát theo identity nghiệp vụ nếu cần.

### 10.4. Phân biệt timeout với server reject

Nếu client timeout trước khi nhận response, không thể kết luận server chưa ghi dữ liệu. Request có thể đã đến server và được xử lý nhưng response bị mất trên đường về.

Trước khi retry:

- Query theo point identity nếu có thể.
- Kiểm tra batch/event ledger của ứng dụng.
- Dùng timestamp/tag/field ổn định để retry idempotent.
- Với InfluxDB Enterprise v1, kiểm tra hinted handoff khi có cluster outage.
- Với InfluxDB 3 Enterprise, kiểm tra trạng thái ingest/replication.

Timeout là trạng thái không xác định từ phía client; không đồng nghĩa write failure ở server.

### 10.5. Không biến read-after-write thành vòng polling vô hạn

Một ứng dụng nên đặt:

- Deadline tổng cho bước xác minh.
- Khoảng backoff tăng dần.
- Số lần retry tối đa.
- Metric đo thời gian từ write success đến query visibility.
- Log endpoint, node, bucket/database, timestamp và error.

Nếu vượt deadline, trả trạng thái pending/unknown hoặc đưa vào quy trình reconciliation. Không tạo tải query vô hạn làm tình trạng lag nặng hơn.

---

## 11. Ví dụ thực hành theo từng sản phẩm

### 11.1. InfluxDB OSS 2.x: ghi rồi đọc

Ghi một point:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=acme&bucket=factory&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor_temperature,device_id=s01 temperature_c=25.4 1796544000000000000'
~~~

Nếu response là 204, write API OSS xác nhận dữ liệu của request đã được ghi. Query lại đúng time range:

~~~flux
from(bucket: "factory")
    |> range(
        start: 2026-12-06T00:00:00Z,
        stop: 2026-12-07T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_temperature" and
        r.device_id == "s01" and
        r._field == "temperature_c"
    )
~~~

Nếu nhận 422, đọc body để biết line nào bị từ chối; không mặc định batch đã rollback.

### 11.2. InfluxDB Cloud TSM: đợi TTBR

Sau khi /api/v2/write trả 204, request đã được queue. Query ngay có thể chưa thấy point.

Ứng dụng cần tách trạng thái:

- **accepted_by_queue:** API đã nhận request.
- **visible_to_query:** query đã thấy point.
- **reconciled:** ứng dụng đã xác minh đủ các point mong đợi.

Không đánh dấu visible_to_query chỉ dựa trên HTTP 204.

### 11.3. InfluxDB 3 Core: yêu cầu all-or-none cho một batch

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=factory&accept_partial=false&no_sync=false&precision=nanosecond" \
  --header "Authorization: Bearer $DATABASE_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'sensor_temperature,device_id=s01 temperature_c=25.4 1796544000000000000
sensor_temperature,device_id=s02 temperature_c=26.1 1796544000000000000'
~~~

Với accept_partial=false, nếu có line lỗi, endpoint từ chối toàn bộ batch. no_sync=false giữ hành vi chờ WAL persistence mặc định.

Đây là atomicity của một write batch, không phải transaction nhiều request.

### 11.4. InfluxDB 3 Core: partial write có chủ ý

~~~text
POST /api/v3/write_lp?db=factory&accept_partial=true&no_sync=false
~~~

Nếu một line sai schema, các line hợp lệ vẫn có thể được ghi và response chỉ ra line bị từ chối. Client phải parse lỗi, sửa phần đó và gửi lại có kiểm soát.

### 11.5. InfluxDB Enterprise v1: chọn write consistency

Ví dụ gửi ghi yêu cầu quorum:

~~~text
POST /write?db=factory&consistency=quorum
~~~

Chọn quorum khi cần đa số replica xác nhận. Nếu dùng one, response success không chứng minh tất cả replica đã có dữ liệu. Nếu cần tất cả replica xác nhận trước success, chọn all và chấp nhận độ trễ/khả năng thất bại cao hơn khi một replica không khả dụng.

### 11.6. InfluxDB 3 Enterprise: kiểm tra query node lag

Trong cluster nhiều node:

1. Gửi write tới ingest endpoint.
2. Lưu thời điểm và response.
3. Query qua load balancer hoặc query node cụ thể.
4. Nếu dữ liệu chưa thấy, kiểm tra replication/catch-up.
5. Không gửi lại point chỉ vì query node chưa nhận WAL.

Mặc định --replication-interval hiện được tài liệu ghi là 250ms. Đây là polling interval; không phải SLA read-after-write.

---

## 12. Kiểm thử tính nguyên tử và read-after-write

Một bài kiểm thử tích hợp nên kiểm tra riêng từng thuộc tính.

### 12.1. Test batch atomicity

Tạo payload gồm:

- Một line hợp lệ A.
- Một line hợp lệ B.
- Một line lỗi kiểu dữ liệu C.

Chạy cùng payload trên endpoint/sản phẩm đang dùng và ghi nhận:

| Câu hỏi | Kết quả cần xác minh |
| --- | --- |
| HTTP status là gì? | 204, 400, 422 hoặc 201 tùy endpoint |
| A có tồn tại không? | Query theo identity A |
| B có tồn tại không? | Query theo identity B |
| C có tồn tại không? | Xác nhận bị từ chối |
| Response có chỉ rõ line lỗi không? | Lưu body và line number |

Lặp lại với cấu hình all-or-none nếu endpoint hỗ trợ. Không dùng test một sản phẩm để kết luận semantics của sản phẩm khác.

### 12.2. Test read-after-write

1. Tạo một point có tag/test ID duy nhất và timestamp đã biết.
2. Gửi write và lưu response.
3. Ngay sau response, query đúng series và khoảng thời gian.
4. Ghi thời điểm query đầu tiên thấy point.
5. Lặp lại đủ nhiều lần để quan sát phân bố độ trễ.
6. Thực hiện khi ingest thấp và khi ingest cao.
7. Với cluster, query từ nhiều node/đường load balancer.

Các chỉ số nên thu thập:

- Write response latency.
- Time to become queryable (TTBR).
- Tỷ lệ query thấy point ngay lần đầu.
- Độ trễ lớn nhất và percentile p95/p99.
- Replication lag/catch-up khi có cluster.
- Số lần retry và số write không rõ kết quả do timeout.

### 12.3. Test crash/durability chỉ trong môi trường thử nghiệm

Nếu cần kiểm chứng durability, phải mô phỏng crash/restart trong môi trường test:

- So sánh request dùng mặc định với request dùng no_sync=true ở InfluxDB 3 Core.
- Kiểm tra điểm sau khi server khởi động lại.
- Kiểm tra log/WAL và response của request.
- Không thử bằng cách kill production server hoặc xóa WAL.

Một query thấy dữ liệu trước crash không chứng minh dữ liệu đã được persist bền vững nếu endpoint cho phép xác nhận sớm.

---

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| HTTP 204 luôn có nghĩa mọi replica đã đồng bộ | 204 chỉ mang nghĩa theo contract của endpoint; Cloud TSM dùng nó để xác nhận đã queue |
| Batch là transaction | Batch là payload của một request; có thể partial tùy API |
| Write failure có nghĩa không có dữ liệu nào được ghi | Enterprise v1 hinted handoff hoặc partial write có thể khiến một phần dữ liệu vẫn tồn tại |
| Query ngay sau write luôn thấy điểm | Cloud TSM và query node replication có thể có độ trễ |
| WAL flush xong đồng nghĩa đã compaction thành Parquet/TSM | WAL durability và compaction là các giai đoạn khác nhau |
| no_sync=true chỉ là tối ưu latency vô hại | Nó làm yếu bảo đảm durability của write acknowledgement |
| consistency=all của InfluxDB 1.x có tác dụng trên InfluxDB 3 | InfluxDB 3 compatibility API bỏ qua tham số consistency |
| accept_partial=false tạo transaction toàn hệ thống | Nó chỉ điều khiển một batch của native v3 write endpoint |
| Retry toàn bộ batch luôn an toàn | Có thể gửi lại các line đã ghi và gây conflict/duplicate |
| Query node lag thì nên ghi lại cùng dữ liệu ngay | Cần kiểm tra replication/visibility trước khi retry |

---

## 14. Quy trình lựa chọn theo yêu cầu nghiệp vụ

### Nếu cần throughput cao

- Gửi batch vừa đủ lớn.
- Chọn partial write hay all-or-none có chủ ý.
- Chỉ dùng no_sync=true khi chấp nhận rủi ro durability.
- Theo dõi rejected points và write queue.
- Tách write latency khỏi read visibility latency.

### Nếu cần xác minh ngay sau ghi

- Chọn endpoint đồng bộ phù hợp với sản phẩm.
- Chờ response trước khi query.
- Dùng cùng database/bucket và timestamp precision.
- Với Cloud TSM, đo TTBR và polling có backoff.
- Với InfluxDB 3 Enterprise, xác định query node và replication lag.

### Nếu cần batch không được ghi một phần

- Dùng endpoint có all-or-none rõ ràng.
- InfluxDB 3 Core native endpoint: cân nhắc accept_partial=false.
- Không giả định /api/v2/write trong InfluxDB 2.x OSS có cùng hành vi.
- Không gửi nhiều batch độc lập nếu nghiệp vụ cần rollback toàn bộ; hãy điều phối trạng thái ở ứng dụng.

### Nếu cần tính nhất quán giữa nhiều replica

- InfluxDB Enterprise v1: hiểu any, one, quorum, all và hinted handoff.
- InfluxDB 3 Enterprise: hiểu ingest/query node topology và WAL replication.
- Kiểm tra object-store consistency cho catalog của InfluxDB 3 Enterprise.
- Đo query-node lag thay vì suy luận từ write response.

### Nếu cần transaction nghiệp vụ nhiều bước

Dùng một lớp điều phối ở ứng dụng hoặc một hệ thống transactional phù hợp cho phần nghiệp vụ. InfluxDB lưu time-series facts; ứng dụng quản lý workflow, commit state, retry, deduplication và reconciliation.

---

## 15. Checklist production

### Transaction và batch

- [ ] Đã xác định ứng dụng có cần atomicity theo point, batch hay workflow nhiều request.
- [ ] Đã xác nhận endpoint hỗ trợ partial write hay all-or-none.
- [ ] Đã kiểm tra cách xử lý line lỗi và response body.
- [ ] Không giả định nhiều HTTP request nằm trong một transaction.
- [ ] Có batch ID hoặc cơ chế đối soát khi cần retry.

### Durability và acknowledgement

- [ ] Đã biết write acknowledgement xảy ra sau WAL fsync, WAL object-store persistence hay chỉ sau queue.
- [ ] Đã xác định có dùng no_sync=true hay không.
- [ ] Đã phân biệt WAL với TSM/Parquet compaction.
- [ ] Có chính sách cho timeout và response không rõ kết quả.
- [ ] Không đánh dấu dữ liệu durable chỉ vì client đã gửi request.

### Read-after-write và replication

- [ ] Đã xác định sản phẩm OSS, Enterprise, Cloud TSM hay Cloud 3.
- [ ] Đã xác định endpoint v1/v2/v3 thực tế.
- [ ] Đã kiểm tra query có đi tới node/replica khác node nhận ghi không.
- [ ] Có đo TTBR hoặc query-node replication lag.
- [ ] Có polling deadline và backoff.
- [ ] Có test ở cả tải thấp và tải ingest cao.

### Retry và reconciliation

- [ ] Timestamp/tag set ổn định giữa các lần retry.
- [ ] Không retry mù toàn bộ batch partial.
- [ ] Đã phân biệt timeout với server reject.
- [ ] Có log rejected line và trạng thái batch.
- [ ] Có quy trình đối soát dữ liệu chưa rõ kết quả.

**Ghi nhớ:** Hãy xác định chính xác điều gì được xác nhận khi write trả về. InfluxDB 1.x Enterprise có write consistency theo replica; InfluxDB 2.x OSS ghi đồng bộ còn Cloud TSM queue bất đồng bộ; InfluxDB 3 Core có accept_partial và no_sync; InfluxDB 3 Enterprise có thêm độ trễ WAL replication tới query node. Không có một bảo đảm transaction/read-after-write duy nhất áp dụng cho mọi sản phẩm và endpoint.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL fsync, cache, query và compaction.
2. [InfluxDB 1 Enterprise — Write API](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/) — consistency any/one/quorum/all.
3. [InfluxDB 1 Enterprise — Clustering](https://docs.influxdata.com/enterprise_influxdb/v1/concepts/clustering/) — write consistency, hinted handoff và query replica.
4. [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — khác biệt ghi đồng bộ giữa OSS và Cloud TSM.
5. [InfluxDB OSS 2.x — Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — 204, 422, partial writes và rejected points.
6. [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, fsync, cache và queryability.
7. [InfluxDB OSS 2.x — Design principles](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/design-principles/) — giới hạn strong consistency, update/delete và duplicate data.
8. [InfluxDB Cloud (TSM) — Time To Become Readable](https://docs.influxdata.com/influxdb/cloud/reference/internals/ttbr/) — queue, eventual consistency và độ trễ Flux/InfluxQL.
9. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — accept_partial, no_sync và WAL acknowledgement.
10. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — partial write, compatibility endpoints và HTTP response.
11. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — WAL persistence và query availability.
12. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — replication interval và query-node buffers.
13. [InfluxDB 3 Enterprise — Object storage requirements](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — strong read-after-write và list-after-write cho catalog.
14. [InfluxDB 3 Cloud Serverless — Write API](https://docs.influxdata.com/influxdb3/cloud-serverless/api/write-data/) — response và partial write theo sản phẩm.
15. [InfluxDB 3 Cloud Dedicated — Write API](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/write-data/) — response đồng bộ và partial writes theo cấu hình.
