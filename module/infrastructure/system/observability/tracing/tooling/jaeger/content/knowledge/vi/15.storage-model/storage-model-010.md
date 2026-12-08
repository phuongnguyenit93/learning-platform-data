# Retention, TTL và trách nhiệm quản lý vòng đời dữ liệu

Jaeger lưu trace để đội vận hành có thể điều tra request đã xảy ra, so sánh hành vi giữa các service và tìm nguyên nhân của lỗi hoặc độ trễ. Dữ liệu truy vết có giá trị nhất định sau khi request hoàn thành, nhưng lưu vô thời hạn sẽ làm tăng dung lượng storage, chi phí index, thời gian backup và phạm vi dữ liệu nhạy cảm cần bảo vệ. Vì vậy, hệ thống cần chính sách retention rõ ràng và cơ chế TTL phù hợp với backend.

Retention là khoảng thời gian hoặc quy tắc quyết định dữ liệu được giữ lại. TTL (Time To Live) là cơ chế hết hạn theo thời gian mà một thành phần lưu trữ hoặc xử lý áp dụng cho dữ liệu. Hai khái niệm liên quan nhưng không đồng nghĩa: retention là chính sách vòng đời ở cấp hệ thống, còn TTL thường là một cách thực thi chính sách ở một lớp cụ thể. Thời gian tìm kiếm trong Jaeger UI cũng không phải retention; giới hạn time range chỉ điều khiển truy vấn, không xóa dữ liệu cũ.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung tập trung vào cách thiết kế retention cho trace, hiểu hành vi TTL của các loại storage, tính dung lượng, phân công trách nhiệm giữa ứng dụng, Collector, Jaeger và nền tảng lưu trữ, đồng thời kiểm chứng dữ liệu được hết hạn và xóa theo đúng kỳ vọng.

## 1. Phân biệt retention, TTL và query lookback

Ba thiết lập thường bị nhầm lẫn:

| Khái niệm | Câu hỏi nó trả lời | Tác động |
|---|---|---|
| Retention policy | Dữ liệu nào được giữ trong bao lâu? | Quy định vòng đời mong muốn của trace |
| TTL | Bản ghi hoặc đối tượng hết hạn khi nào? | Cơ chế tự hết hạn tại storage hoặc cache |
| Query lookback/time range | Người dùng tìm dữ liệu trong khoảng thời gian nào? | Giới hạn phạm vi truy vấn, không xóa dữ liệu |

Ví dụ, tổ chức có thể quy định trace production được giữ 14 ngày. Storage backend áp dụng cơ chế TTL hoặc lifecycle policy để hết hạn dữ liệu sau khoảng thời gian đó. Người vận hành mở Jaeger UI và chọn tìm kiếm trong 2 giờ gần nhất. Ba giá trị này có mục đích khác nhau: retention 14 ngày không thay đổi vì UI chỉ hiển thị 2 giờ, và query lookback 30 ngày cũng không thể khôi phục trace đã bị storage xóa.

### 1.1. Retention không phải sampling

Sampling quyết định trace nào được gửi tới backend. Retention quyết định trace đã được lưu sẽ tồn tại bao lâu.

- Head sampling loại trace ngay tại SDK hoặc agent trước khi export.
- Tail sampling chọn trace sau khi Collector nhận span và có thêm thông tin về kết quả.
- Retention áp dụng với dữ liệu đã được ghi vào storage hoặc được quản lý bởi một lớp lưu trữ.

Nếu một trace bị sampling loại bỏ, tăng retention không thể làm trace đó xuất hiện. Ngược lại, giảm retention không phải cách giảm số span export từ ứng dụng; nó chỉ làm dữ liệu đã lưu hết hạn sớm hơn.

### 1.2. Retention không phải giới hạn dung lượng

Một backend có thể đầy trước khi tới ngày hết hạn nếu ingest rate vượt dự báo. Retention 30 ngày không đảm bảo hệ thống luôn đủ dung lượng cho 30 ngày; cần ước lượng tốc độ ghi, kích thước span, index overhead, replication và tốc độ tăng trưởng.

Giới hạn số trace trong memory storage hoặc giới hạn queue của Collector cũng không phải retention policy. Các giới hạn đó có thể gây eviction hoặc drop khi quá tải, ngay cả khi dữ liệu chưa tới tuổi hết hạn.

### 1.3. TTL không nhất thiết xóa vật lý ngay lập tức

Khi TTL hết hạn, backend có thể đánh dấu dữ liệu đã hết hạn hoặc làm cho dữ liệu không còn được trả về trong truy vấn. Việc thu hồi dung lượng vật lý có thể diễn ra sau đó qua compaction, segment merge, tombstone cleanup hoặc xóa index theo lịch.

Do đó, cần phân biệt:

- Dữ liệu đã hết hạn theo logic.
- Dữ liệu không còn được query trả về.
- Dung lượng vật lý đã được thu hồi.
- Bản sao trong backup hoặc archive cũng đã hết hạn.

Không cam kết rằng một bản ghi biến mất khỏi UI thì byte tương ứng đã được xóa khỏi mọi thiết bị lưu trữ.

## 2. Vòng đời của trace trong Jaeger v2

Một trace đi qua nhiều lớp trước khi được lưu và hết hạn:

~~~mermaid
flowchart TD
    A["Ứng dụng tạo span"] --> B["SDK sampler và exporter"]
    B --> C["OTLP receiver"]
    C --> D["Collector / Jaeger v2 pipeline"]
    D --> E["Storage exporter"]
    E --> F[("Trace storage")]
    F --> G["Jaeger Query / UI"]
    F --> H["Backup hoặc archive (nếu cấu hình)"]
    F --> I["Retention / TTL / lifecycle"]
    H --> J["Archive retention"]
    I --> K["Hết hạn và cleanup"]
    J --> L["Archive hết hạn theo chính sách riêng"]
~~~

Các giai đoạn chính:

1. **Tạo span:** ứng dụng instrument operation và gắn Resource, attributes, events, status.
2. **Sampling:** SDK hoặc agent quyết định trace có được export hay không.
3. **Tiếp nhận:** OTLP receiver của Collector hoặc Jaeger nhận dữ liệu.
4. **Xử lý pipeline:** processor có thể batch, enrich, filter hoặc áp dụng các chính sách khác.
5. **Lưu trữ:** exporter ghi trace vào backend được cấu hình.
6. **Truy vấn:** Jaeger Query đọc dữ liệu để phục vụ UI hoặc API.
7. **Backup/archive:** nếu tổ chức cấu hình, dữ liệu được sao lưu hoặc chuyển sang lớp lưu trữ khác.
8. **Hết hạn:** TTL hoặc lifecycle policy làm dữ liệu hết hạn.
9. **Cleanup:** backend thu hồi tài nguyên vật lý theo cơ chế riêng.

Jaeger v2 dùng kiến trúc dựa trên OpenTelemetry Collector và storage extensions. Cấu hình storage, query và pipeline phụ thuộc release cùng backend được triển khai. Không giả định mọi image Jaeger v2 đều có cùng storage backend hoặc cùng cú pháp TTL. Hãy đọc cấu hình và tài liệu của đúng phiên bản đang chạy. [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 3. Thiết kế retention policy cho trace

Retention nên được xác định theo mục đích sử dụng và chi phí, không chọn một con số tùy tiện cho mọi dữ liệu.

### 3.1. Phân loại theo môi trường

Ví dụ một chính sách khởi đầu để thảo luận:

| Môi trường | Retention minh họa | Mục đích |
|---|---:|---|
| Local development | 1 ngày | Kiểm tra instrumentation và lỗi gần nhất |
| CI/test | 1–3 ngày | Điều tra test thất bại và hồi quy ngắn hạn |
| Staging | 3–7 ngày | Xác minh trước/sau release |
| Production | 7–30 ngày | Điều tra incident và xu hướng ngắn hạn |
| Archive được phê duyệt | Theo chính sách riêng | Lưu một tập dữ liệu chọn lọc cho nhu cầu đặc biệt |

Các con số trên chỉ là ví dụ, không phải mặc định của Jaeger hay khuyến nghị pháp lý. Chọn thời gian thực tế dựa trên thời gian phát hiện sự cố, thời gian phản hồi, yêu cầu audit, ngân sách storage, sampling và mức độ nhạy cảm của dữ liệu.

### 3.2. Phân loại theo loại dữ liệu

Không phải mọi dữ liệu liên quan đến observability đều cần cùng retention:

- **Trace spans:** dùng để điều tra request và dependency.
- **Service/operation metadata:** có thể được lưu hoặc suy ra từ trace; cần hiểu cách backend quản lý metadata.
- **Dependency data:** có thể được tổng hợp riêng và có lifecycle khác với raw spans.
- **Metrics:** thường có retention do Prometheus hoặc metrics backend quản lý.
- **Logs:** có retention do log backend quản lý.
- **Collector queues/buffers:** giữ dữ liệu trong thời gian ngắn để retry hoặc xử lý.
- **Backups/archives:** có thời gian lưu riêng, không tự động tuân theo TTL của primary storage.

Nếu trace được lưu 14 ngày nhưng backup snapshot giữ 90 ngày, dữ liệu vẫn tồn tại trong backup sau khi hết hạn ở primary storage. Chính sách tổng thể cần ghi rõ cả bản sao, archive và quy trình xóa.

### 3.3. Gắn retention với mục tiêu vận hành

Một số câu hỏi cần trả lời trước khi chọn retention:

- Sự cố thường được phát hiện sau bao lâu?
- Đội trực vận hành cần bao nhiêu thời gian để điều tra?
- Trace được dùng cho audit hay chỉ debugging?
- Sampling có làm giảm xác suất trace của sự kiện hiếm xuất hiện không?
- Có thể truy xuất log/metrics để bổ sung khi trace đã hết hạn không?
- Dữ liệu có chứa thông tin nhạy cảm hoặc định danh cá nhân không?
- Storage có đủ năng lực cho retention mục tiêu trong giờ cao điểm không?

Retention quá ngắn có thể khiến trace đã hết hạn trước khi incident được phát hiện. Retention quá dài làm tăng chi phí và phạm vi dữ liệu cần kiểm soát. Cần cân bằng hai phía và xem xét lại sau khi có số liệu sử dụng thực tế.

## 4. TTL theo loại storage backend

Cách thực thi TTL phụ thuộc backend. Không nên dùng một cấu hình duy nhất cho mọi loại storage.

### 4.1. Elasticsearch và OpenSearch

Với backend dạng index, dữ liệu thường được ghi vào các index theo chiến lược đặt tên và rollover của cấu hình triển khai. Retention có thể được thực hiện bằng lifecycle policy hoặc công cụ quản trị index để xóa index đã vượt tuổi.

Các điểm cần xác minh:

- Index nào chứa span và metadata.
- Index nào chứa service/operation hoặc dependency data nếu được lưu riêng.
- Chính sách rollover dựa trên tuổi, kích thước hay số document.
- Tuổi index được tính từ thời điểm tạo index hay thời điểm dữ liệu được ghi.
- Lifecycle policy áp dụng cho mọi index liên quan hay chỉ một pattern.
- Replica, snapshot và backup có thời gian lưu riêng hay không.

Xóa index theo tuổi là thao tác ở cấp index. Một index vừa được tạo nhưng nhận cả dữ liệu cũ có thể không có hành vi giống TTL theo từng span. Nếu yêu cầu retention chính xác theo tuổi từng bản ghi, phải kiểm tra cách Jaeger ghi dữ liệu và cơ chế lifecycle mà backend hỗ trợ.

Không xóa index theo wildcard rộng khi chưa xác nhận pattern, vì có thể xóa nhầm dữ liệu khác hoặc index đang được ứng dụng sử dụng. Thử policy trên staging và xác minh query sau khi rollover/deletion.

### 4.2. Cassandra

Cassandra có cơ chế TTL cho dữ liệu ghi vào bảng. Khi hết TTL, dữ liệu hết hạn về mặt logic và được xử lý qua tombstone/compaction theo cấu hình storage.

Các điểm cần hiểu:

- TTL có thể được áp dụng ở mức write hoặc default table tùy cách schema và client được cấu hình.
- TTL của span records và các bảng metadata có thể không giống nhau.
- Dữ liệu hết hạn không nhất thiết làm dung lượng đĩa giảm ngay lập tức.
- Tombstone và compaction có ảnh hưởng tới hiệu năng đọc/ghi.
- Cần tính đến gc_grace_seconds, repair và quy trình vận hành Cassandra theo tài liệu backend.

Hãy xác nhận Jaeger storage extension đang dùng truyền TTL theo cách nào và các bảng nào được áp dụng. Không tự thay đổi TTL ở schema hoặc bảng đang chạy mà chưa kiểm tra migration, write behavior và tương thích của release Jaeger.

### 4.3. Kafka và queue trung gian

Kafka có thể được dùng trong kiến trúc telemetry như lớp truyền đệm hoặc buffer. Retention của Kafka topic điều khiển thời gian giữ message trong Kafka, không phải thời gian trace được giữ trong Jaeger storage.

Ví dụ:

- Kafka giữ message 2 ngày để Collector/backend có thể đọc lại.
- Jaeger storage giữ trace 14 ngày để người vận hành truy vấn.
- Backup storage giữ snapshot theo lịch riêng.

Ba khoảng thời gian này độc lập. Nếu consumer xử lý chậm hơn Kafka retention, message chưa được tiêu thụ có thể bị xóa khỏi topic trước khi vào Jaeger. Nếu Jaeger đã lưu trace rồi, việc Kafka hết hạn message không xóa trace khỏi Jaeger.

### 4.4. Memory và local storage

Memory storage thường phục vụ demo hoặc thử nghiệm. Dữ liệu có thể mất khi process restart và có thể bị eviction khi vượt giới hạn dung lượng. Giới hạn số trace hoặc bộ nhớ không tương đương retention bền vững theo ngày.

Local embedded storage, nếu được sử dụng trong một deployment, phụ thuộc filesystem, volume, backup và cách process quản lý dữ liệu. Trong Kubernetes, dữ liệu trên filesystem container có thể mất khi pod được tạo lại nếu không gắn persistent volume phù hợp.

Không dùng memory storage làm bằng chứng rằng retention policy production đã hoạt động. Kiểm tra backend thật và vòng đời volume/index/bảng đang được dùng.

## 5. Tính dung lượng cần thiết cho retention

Retention ảnh hưởng trực tiếp tới dung lượng cần dự trù. Một ước lượng đơn giản có thể bắt đầu từ tốc độ ingest trung bình và kích thước dữ liệu sau khi được lưu.

\[
D_{\text{raw/day}} =
R_{\text{spans}} \times S_{\text{stored-span}} \times 86{,}400
\]

Trong đó:

- \(R_{\text{spans}}\): số span được lưu mỗi giây.
- \(S_{\text{stored-span}}\): kích thước trung bình của một span sau encoding hoặc ước lượng theo backend.
- 86.400: số giây trong một ngày.

Dung lượng lưu trong khoảng retention:

\[
D_{\text{retention}} =
D_{\text{raw/day}} \times T_{\text{days}} \times F_{\text{overhead}}
\]

\(F_{\text{overhead}}\) đại diện cho index, metadata, replication, compression và overhead backend. Giá trị này cần đo từ storage thật, không lấy một hệ số chung áp dụng cho mọi backend.

### 5.1. Ví dụ ước lượng

Giả sử hệ thống lưu trung bình 5.000 span/giây, kích thước lưu 1,5 KB/span và retention 14 ngày. Dữ liệu thô mỗi ngày:

\[
5{,}000 \times 1.5 \text{ KB} \times 86{,}400
\approx 648 \text{ GB/day}
\]

Trong 14 ngày, dung lượng thô xấp xỉ:

\[
648 \times 14 = 9{,}072 \text{ GB}
\]

Đây chưa phải dung lượng đĩa cuối cùng. Cần tính compression, index, replica, metadata, temporary space khi compaction và headroom. Con số 1,5 KB/span cũng chỉ là giả định; span có nhiều attributes/events có thể lớn hơn đáng kể.

### 5.2. Dùng số liệu thực tế thay vì chỉ dựa vào ước lượng

Đo:

- Span ingest rate theo giờ và theo ngày.
- Kích thước document/record trung bình.
- Storage growth mỗi ngày.
- Index size và replica overhead.
- Tốc độ compaction/merge.
- Dung lượng backup.
- Peak traffic và burst.
- Tỷ lệ trace bị sampling và tỷ lệ span được lưu.

Ước lượng retention phải dựa trên số span thực sự đến storage, không phải số request của ứng dụng. Một request có thể tạo nhiều span; một trace có thể bị sampling; một số span có thể bị drop trước storage.

### 5.3. Dự phòng và ngưỡng cảnh báo

Không vận hành storage sát 100% dung lượng. Chừa headroom cho burst, index rollover, compaction, repair, snapshot và tăng trưởng. Đặt cảnh báo ở các ngưỡng phù hợp với tốc độ tăng thực tế, ví dụ cảnh báo sớm khi dung lượng hoặc storage growth vượt ngân sách đã thống nhất.

Khi storage gần đầy, không tùy tiện giảm retention trong production mà không đánh giá ảnh hưởng tới incident đang điều tra. Thực hiện thay đổi theo quy trình, ghi lại thời điểm và kiểm tra backend đã áp dụng policy mới.

## 6. TTL trong Collector khác với retention của Jaeger

Collector có thể giữ dữ liệu trong queue, batch buffer hoặc processor state. Các khoảng thời gian này thường ngắn và phục vụ truyền/ghép dữ liệu, không phải chính sách lưu trace lâu dài.

Ví dụ:

| Thành phần | TTL/timeout có thể gặp | Mục đích |
|---|---|---|
| Batch processor | Timeout gom batch | Đợi thêm span để export theo lô |
| Sending queue | Thời gian retry hoặc giới hạn queue | Chờ backend phục hồi |
| Tail sampling | Decision wait | Chờ đủ span trước khi quyết định giữ/bỏ trace |
| Servicegraph connector | TTL của cặp span chờ ghép | Ghép client/server span đến gần nhau |
| Jaeger storage | Retention/TTL dữ liệu trace | Giữ trace để truy vấn trong nhiều ngày |
| Kafka topic | Retention message | Giữ message trong queue trung gian |

Các giá trị này không thay thế nhau. Ví dụ, servicegraph connector giữ cặp span trong vài giây không có nghĩa Jaeger chỉ giữ trace vài giây. Tail sampling decision_wait 15 giây không phải retention 15 giây.

Khi đọc cấu hình, luôn xác định component nào sở hữu trường TTL và đối tượng nào hết hạn. Một trường có tên ttl trong connector không nhất thiết áp dụng cho storage backend.

## 7. Sampling, filtering và retention tác động theo thứ tự

Một trace có thể bị loại ở nhiều giai đoạn:

1. SDK head sampler không export trace.
2. Collector filter hoặc tail sampler loại trace.
3. Exporter không gửi được vì queue đầy hoặc retry hết hạn.
4. Jaeger pipeline nhận trace nhưng storage write thất bại.
5. Storage ghi thành công, sau đó retention/TTL làm dữ liệu hết hạn.
6. Query lookback không bao phủ thời điểm trace hoặc UI filter không phù hợp.

Các trường hợp này cần chẩn đoán khác nhau. Nếu trace không tồn tại vì sampling, thay TTL không giải quyết. Nếu trace đã được lưu nhưng bị xóa theo retention, tăng sampling cũng không giúp truy vấn dữ liệu cũ.

Khi điều tra “mất trace”, hãy lần theo metrics/log ở từng giai đoạn để xác định trace chưa từng được lưu, bị drop trong pipeline, không query được hay đã hết hạn.

## 8. Trách nhiệm quản lý vòng đời dữ liệu

Retention không chỉ là việc cấu hình storage. Cần phân công trách nhiệm rõ ràng để policy được thực thi và có thể kiểm chứng.

| Vai trò | Trách nhiệm chính |
|---|---|
| Application team | Chỉ instrument dữ liệu cần thiết; đặt service identity; tránh thu thập secret/PII; hiểu sampling |
| Observability/platform team | Thiết kế pipeline, storage, retention defaults, capacity và cảnh báo |
| Storage/database team | Vận hành TTL/lifecycle, index, compaction, replication, backup và restore |
| Security/privacy | Xác định phân loại dữ liệu, quyền truy cập, yêu cầu xóa và thời gian lưu phù hợp |
| SRE/on-call | Theo dõi ingest/storage, điều tra lỗi, xác nhận dữ liệu cần thiết còn trong retention |
| Service owner | Xác nhận nhu cầu truy vết, chi phí và thời gian giữ phù hợp với service |

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng người chịu trách nhiệm cuối cùng cho từng quyết định phải rõ ràng. Ví dụ platform team có thể cấu hình index lifecycle, nhưng service owner cần cung cấp dự báo lưu lượng và use case; security/privacy cần xác nhận dữ liệu nào được phép giữ.

### 8.1. Ownership của policy

Mỗi policy nên có:

- Tên policy và phạm vi áp dụng.
- Loại dữ liệu hoặc backend.
- Thời gian retention.
- Cơ chế thực thi (TTL, index lifecycle, topic retention, backup expiry).
- Owner chịu trách nhiệm.
- Cách xác minh policy đang hoạt động.
- Ngoại lệ và quy trình phê duyệt.
- Ngày review tiếp theo.

Không để một giá trị retention ẩn trong Helm values hoặc database schema mà không có tài liệu ownership. Khi thay đổi version, người vận hành cần biết trường nào thực sự kiểm soát lifecycle.

### 8.2. Quy trình thay đổi retention

Khi thay đổi retention:

1. Ghi lại retention hiện tại và policy/backend đang áp dụng.
2. Xác định phạm vi dữ liệu bị ảnh hưởng.
3. Tính dung lượng và thời gian cần thiết để policy mới có hiệu lực.
4. Kiểm tra backup/archive và yêu cầu xóa dữ liệu.
5. Thử nghiệm trên staging hoặc index/table mẫu.
6. Review bởi owner storage, platform và security/privacy khi cần.
7. Triển khai thay đổi có kiểm soát.
8. Kiểm tra dữ liệu cũ, dữ liệu mới và metrics storage.
9. Cập nhật tài liệu, dashboard và lịch review.

Giảm retention có thể làm dữ liệu hết hạn sớm hơn và không thể truy vấn lại sau khi cleanup. Tăng retention cần xác nhận storage đủ dung lượng và policy backup phù hợp.

## 9. Backup, archive và xóa dữ liệu

### 9.1. Backup không phải retention chính

Backup bảo vệ khả năng phục hồi; retention quyết định thời gian dữ liệu hoạt động được giữ để truy vấn. Hai policy cần được thiết kế cùng nhau.

Ví dụ, primary storage giữ 14 ngày nhưng snapshot được giữ 60 ngày. Khi trace hết hạn ở primary, một bản sao vẫn có thể tồn tại trong snapshot. Nếu có yêu cầu xóa dữ liệu, cần xác định cách xử lý backup theo chính sách tổ chức và khả năng kỹ thuật của nền tảng.

### 9.2. Archive cần có đường truy cập và thời hạn riêng

Nếu một số trace cần lưu lâu hơn, không nên mặc định kéo dài retention cho toàn bộ traffic. Có thể thiết kế một pipeline archive có kiểm soát, chỉ chuyển một tập dữ liệu đã được phê duyệt sang lớp lưu trữ khác.

Archive cần ghi rõ:

- Điều kiện trace được chọn.
- Định dạng và khả năng đọc lại.
- Mã hóa và quyền truy cập.
- Thời hạn lưu.
- Quy trình phục hồi hoặc truy xuất.
- Cơ chế xóa hết hạn.

Jaeger UI không tự động truy vấn mọi archive. Nếu dữ liệu được chuyển khỏi backend Jaeger, cần có quy trình hoặc công cụ riêng để đọc lại.

### 9.3. Xóa theo yêu cầu và dữ liệu nhạy cảm

Trace có thể chứa thông tin nhạy cảm nếu instrumentation ghi sai. Trước hết, ngăn dữ liệu nhạy cảm đi vào pipeline bằng allowlist, redaction hoặc filter phù hợp. Retention ngắn hơn làm giảm thời gian tồn tại nhưng không thay thế kiểm soát thu thập.

Nếu cần xóa một nhóm dữ liệu, xác định backend, index/table, bản sao, backup và archive liên quan. Xóa ở Jaeger UI hoặc xóa một trace query result không đồng nghĩa dữ liệu đã bị xóa khỏi storage. Cơ chế xóa theo ID phụ thuộc backend và API được hỗ trợ; kiểm tra tài liệu đúng release và thực hiện theo quy trình được phê duyệt.

## 10. Triển khai và vận hành trên Kubernetes

Trong Kubernetes, Jaeger và storage backend có thể được triển khai dưới dạng Deployment, StatefulSet hoặc dịch vụ quản lý bên ngoài. Retention cần được cấu hình ở đúng lớp:

- Jaeger v2 nhận và ghi trace theo storage extension.
- Collector xử lý retry, queue và sampling trước khi gửi.
- Storage backend thực thi TTL hoặc lifecycle.
- Backup controller hoặc storage platform quản lý snapshot.
- Prometheus/Grafana theo dõi dung lượng và tình trạng hết hạn.

### 10.1. Persistent storage

Nếu backend lưu dữ liệu trên volume, kiểm tra:

- PersistentVolumeClaim có đúng storage class và capacity.
- Volume có tồn tại qua pod reschedule hay không.
- Snapshot có nhất quán với backend không.
- Quy trình mở rộng volume có được hỗ trợ.
- Compaction hoặc index merge có cần dung lượng tạm thời.
- Pod termination có thể làm gián đoạn cleanup hoặc backup không.

Không lưu dữ liệu cần bền vững trên filesystem tạm của container. Với storage bên ngoài cluster, kiểm tra network, TLS, authentication và chính sách backup của dịch vụ đó.

### 10.2. Theo dõi các chỉ số storage

Tạo dashboard cho:

- Tổng dung lượng và tỷ lệ sử dụng.
- Tốc độ tăng dung lượng mỗi ngày.
- Ingest spans/second và write failures.
- Index count/size hoặc bảng dữ liệu tương ứng.
- TTL expiration hoặc lifecycle deletion nếu backend cung cấp metric.
- Compaction/merge backlog.
- Snapshot/backup success và restore test.
- Query latency và lỗi truy vấn.

Đặt cảnh báo trước khi storage chạm ngưỡng nguy hiểm. Cảnh báo dung lượng cần kết hợp với tốc độ tăng trưởng để ước lượng thời gian còn lại trước khi đầy.

### 10.3. Thay đổi storage retention trong rollout

Không thay đổi TTL đồng loạt trên production mà chưa hiểu backend áp dụng policy mới cho dữ liệu cũ hay chỉ dữ liệu mới. Một số cơ chế gắn TTL khi ghi; một số khác áp dụng theo index hoặc table; hành vi với dữ liệu hiện có khác nhau.

Trong staging, ghi trace trước và sau khi đổi policy, đợi qua khoảng hết hạn và kiểm tra truy vấn cùng backend. Với cơ chế xóa bất đồng bộ, quan sát cả trạng thái logic lẫn dung lượng vật lý.

## 11. Thực hành: kiểm chứng retention end-to-end

Mục tiêu là chứng minh trace mới được lưu, truy vấn được trong cửa sổ retention và hết hạn theo policy.

### Bước 1: Ghi nhận policy

Ghi rõ:

- Backend đang dùng.
- Cơ chế TTL/lifecycle.
- Thời gian retention mục tiêu.
- Index/table/topic hoặc pattern chịu tác động.
- Query lookback của Jaeger.
- Backup/archive policy.

### Bước 2: Tạo trace thử có thể nhận diện

Gửi một request test có service.name và attribute không nhạy cảm, dễ nhận diện. Ghi lại TraceId và thời điểm tạo. Không dùng dữ liệu người dùng thật.

### Bước 3: Xác nhận lưu trữ

Mở Jaeger UI và tìm TraceId. Xác nhận span, Resource và thời điểm. Kiểm tra storage metrics/log để chắc chắn dữ liệu đã được ghi.

### Bước 4: Kiểm tra trước thời điểm hết hạn

Trong cửa sổ retention, tìm trace bằng time range phù hợp. Phân biệt lỗi query filter với việc dữ liệu không còn trong storage.

### Bước 5: Kiểm tra hết hạn

Trong môi trường thử nghiệm, dùng retention ngắn để không phải chờ nhiều ngày. Sau khi vượt thời hạn và backend cleanup hoàn tất, truy vấn trace thử không còn trả kết quả. Nếu backend có metric/log TTL cleanup, xác nhận trạng thái đó.

### Bước 6: Kiểm tra backup/archive

Nếu có backup, xác minh bản sao tuân theo policy riêng. Nếu yêu cầu là xóa hoàn toàn, kiểm tra cách hết hạn hoặc xóa backup và archive theo quy trình của tổ chức.

### Bước 7: Kiểm tra khả năng phục hồi

Thử restore backup vào môi trường cô lập và xác nhận dữ liệu được khôi phục đúng. Restore test cũng giúp xác nhận backup không chỉ tạo file thành công mà thực sự đọc được.

Không dùng một trace production đang phục vụ incident để thử TTL ngắn hoặc xóa index. Thực hiện thử nghiệm với dữ liệu test và backend cô lập.

## 12. Chẩn đoán lỗi retention và TTL

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Trace cũ vẫn tìm thấy | TTL chưa áp dụng, lifecycle job chưa chạy hoặc query đọc index chưa bị xóa | Kiểm tra backend policy và lịch cleanup |
| Trace biến mất sớm | TTL sai đơn vị, timezone/age calculation hoặc index bị xóa quá sớm | Kiểm tra cấu hình, thời điểm ghi và audit log |
| UI không tìm thấy trace nhưng storage còn dữ liệu | Query lookback/filter hoặc query service không đọc đúng backend | Mở rộng time range, kiểm tra query config và storage |
| Storage đầy trước retention | Ingest cao, span lớn, index/replica overhead hoặc policy không chạy | Đo growth, kiểm tra index lifecycle và capacity |
| Dung lượng không giảm sau TTL | Cleanup/compaction chưa chạy hoặc backend thu hồi bất đồng bộ | Kiểm tra tombstone, merge, segment và disk metrics |
| Trace còn trong backup sau khi primary hết hạn | Backup retention độc lập | Kiểm tra snapshot lifecycle và quy trình xóa |
| Collector báo drop nhưng Jaeger không có trace | Queue đầy, retry hết hạn hoặc exporter lỗi | Kiểm tra Collector queue/retry và Jaeger receiver |
| Chỉ trace cũ của một index biến mất | Pattern hoặc rollover policy không đồng nhất | Kiểm tra index template và policy attachment |
| Dữ liệu Cassandra hết hạn nhưng disk vẫn lớn | Tombstone/compaction chưa thu hồi vật lý | Kiểm tra compaction và vận hành Cassandra |
| Trace bị mất sau pod restart | Memory hoặc ephemeral storage | Xác nhận backend bền vững và persistent volume |

### 12.1. Phân biệt query failure với expiration

Khi không tìm thấy trace, thử:

1. Xác nhận TraceId và thời điểm request.
2. Chọn time range bao phủ thời điểm tạo.
3. Bỏ bớt filter service/operation để tránh lọc nhầm.
4. Kiểm tra query service trỏ đúng storage backend.
5. Kiểm tra backend có record/index tương ứng hay không.
6. Kiểm tra TTL/lifecycle policy và thời điểm cleanup.

Nếu backend còn dữ liệu nhưng Jaeger không truy vấn được, vấn đề có thể nằm ở query configuration, mapping, index pattern hoặc lỗi backend. Nếu backend không còn dữ liệu và audit/metrics xác nhận policy hết hạn, trace đã được retention xử lý.

### 12.2. Đo thời gian cleanup thực tế

TTL có thể làm record không còn hợp lệ tại thời điểm hết hạn nhưng cleanup vật lý diễn ra sau. Hãy đo:

- Thời điểm record đạt tuổi TTL.
- Thời điểm query không còn trả record.
- Thời điểm backend cleanup hoàn tất.
- Thời điểm dung lượng vật lý giảm.

Các mốc này giúp xác định policy có đúng về logic và có đáp ứng yêu cầu dung lượng hay không. Đừng dùng dung lượng đĩa tức thời làm tiêu chí duy nhất để xác nhận TTL.

## 13. Nguyên tắc quản lý vòng đời dữ liệu

- Xác định retention theo mục tiêu điều tra, chi phí và phân loại dữ liệu.
- Ghi rõ policy cho trace, metrics, logs, queue, backup và archive.
- Phân biệt TTL storage với query lookback, sampling và processor timeout.
- Dùng cơ chế hết hạn phù hợp với backend và release Jaeger đang triển khai.
- Ước lượng dung lượng từ span ingest thực tế và đo storage growth.
- Chừa headroom cho burst, replica, compaction, snapshot và tăng trưởng.
- Không giả định TTL hết hạn đồng nghĩa byte được xóa ngay.
- Không dùng memory storage hoặc ephemeral volume cho dữ liệu cần bền vững.
- Kiểm tra backup/archive có retention riêng và quyền truy cập phù hợp.
- Phân công owner cho policy, triển khai, kiểm chứng và ngoại lệ.
- Thử policy trong staging trước khi thay đổi production.
- Dùng trace test để xác minh lưu, truy vấn và hết hạn.
- Theo dõi write failure, cleanup, dung lượng và query health.
- Ghi lại phiên bản, cấu hình và ngày review retention policy.

## 14. Checklist hoàn thành

- [ ] Phân biệt retention policy, TTL, query lookback và sampling.
- [ ] Hiểu TTL hết hạn logic khác với thu hồi dung lượng vật lý.
- [ ] Xác định đúng Jaeger v2 storage backend đang dùng.
- [ ] Xác định cơ chế retention cho từng index/table hoặc storage object.
- [ ] Phân biệt Kafka retention, Collector queue TTL và Jaeger storage retention.
- [ ] Có retention policy theo môi trường và loại dữ liệu.
- [ ] Đã ước lượng dung lượng theo span ingest và retention.
- [ ] Đã tính index, replica, backup, compaction và headroom.
- [ ] Có owner cho policy, storage, backup và privacy.
- [ ] Backup/archive có lifecycle và thời hạn riêng.
- [ ] Đã thử retention ngắn trên dữ liệu test trong staging.
- [ ] Xác minh trace được ghi, truy vấn và hết hạn đúng.
- [ ] Đã kiểm tra cleanup/compaction và dung lượng vật lý.
- [ ] Có cảnh báo storage growth, write failures và cleanup failures.
- [ ] Có quy trình thay đổi retention và rollback.
- [ ] Không nhầm trace hết hạn với trace bị sampling hoặc export thất bại.

## Tài liệu tham khảo

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Storage Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Elasticsearch — Index lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [OpenSearch — Index State Management](https://opensearch.org/docs/latest/im-plugin/ism/index/)
- [Apache Cassandra — Expiring data with TTL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html#ttl)
- [Apache Kafka — Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
