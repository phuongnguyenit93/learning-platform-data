# Thay backend hoặc môi trường và xác minh khả năng đọc dữ liệu cũ

Khi vận hành Jaeger v2, có thể cần chuyển trace storage sang backend khác, đổi cluster OpenSearch/Elasticsearch, di chuyển từ staging sang production hoặc tái tạo môi trường ở vùng triển khai mới. Việc chuyển endpoint cấu hình thành công chỉ chứng minh Jaeger có thể khởi động và kết nối đến backend mới. Nó không chứng minh dữ liệu trace cũ đã được chuyển đầy đủ, schema tương thích hoặc Query service có thể đọc lại các trace đã lưu trước đó.

Một lần di chuyển hoàn chỉnh phải xử lý cả dữ liệu và khả năng truy vấn. Cần xác định nguồn dữ liệu lịch sử, chọn phương thức chuyển phù hợp, xác minh index/schema và quyền truy cập, rồi kiểm tra bằng trace ID đã biết sau khi cutover. Đồng thời phải kiểm soát thời điểm dừng ghi, lượng dữ liệu phát sinh trong quá trình chuyển, retention và phương án quay lại backend cũ nếu kiểm chứng thất bại.

## 1. Phân biệt đổi backend với đổi môi trường

Hai thay đổi này có thể xảy ra riêng hoặc cùng lúc:

| Trường hợp | Thay đổi chính | Rủi ro cần kiểm tra |
|---|---|---|
| Đổi endpoint cùng loại backend | Cluster/hostname/credential mới | Kết nối, TLS, quyền, index alias và dữ liệu lịch sử |
| Nâng phiên bản backend | Phiên bản OpenSearch/Elasticsearch hoặc storage engine mới | Tương thích schema, mapping, snapshot format và query behavior |
| Đổi loại storage backend | Chuyển sang engine hoặc adapter khác | Khác biệt mô hình dữ liệu, khả năng export/import và semantics truy vấn |
| Chuyển môi trường | Cluster, namespace, region hoặc account mới | Network, identity, secrets, retention và dữ liệu có cần sao chép không |
| Tạo môi trường song song | Backend mới chạy cùng backend cũ | Phân luồng write/read, đồng bộ dữ liệu và tránh ghi trùng |

Đổi hostname sang một cluster trống không làm trace cũ tự xuất hiện. Jaeger chỉ đọc dữ liệu mà storage backend được cấu hình cung cấp. Nếu cần giữ lịch sử, phải chuyển hoặc phục hồi dữ liệu trước khi coi môi trường mới là nơi phục vụ truy vấn chính.

Cũng cần xác định mục tiêu di chuyển: giữ toàn bộ lịch sử, giữ một khoảng retention gần đây, chỉ giữ trace phục vụ incident đang mở hay khởi tạo môi trường sạch. Mục tiêu này quyết định dung lượng, thời gian dừng ghi và tiêu chí nghiệm thu.

## 2. Xác định thành phần và phạm vi dữ liệu cần chuyển

Trước khi thay backend, lập danh sách các thành phần tham gia vào trace lifecycle:

- Jaeger v2 receiver và pipeline ingest.
- Storage exporter và cấu hình backend.
- Query service và API/UI.
- Backend index, template, alias hoặc schema tương ứng.
- Archive hoặc object storage nếu deployment sử dụng.
- Kafka hoặc queue trung gian nếu có buffering.
- Retention, lifecycle và snapshot policy.
- Tenant mapping hoặc cơ chế phân vùng dữ liệu.
- Authentication, authorization và certificate.
- Dashboard, alert và client gọi Query API.

Xác định dữ liệu nào cần chuyển: trace documents, metadata phục vụ search, service/operation metadata, dependency data nếu được lưu riêng, archive records và các cấu hình index/template. Một snapshot của backend có thể chứa nhiều index ngoài Jaeger; cần xác định chính xác tập dữ liệu thuộc module và tránh phục hồi nhầm index của hệ thống khác.

Nếu backend mới được tạo cho một môi trường khác, xác định có cần giữ nguyên service/resource attributes hay cần thay đổi environment metadata. Không sửa trace lịch sử chỉ để đổi nhãn môi trường trừ khi có quy trình chuyển đổi dữ liệu được thiết kế và kiểm chứng riêng.

## 3. Kiểm tra tương thích trước khi sao chép dữ liệu

Khả năng đọc dữ liệu cũ phụ thuộc nhiều lớp tương thích:

1. **Storage engine:** backend mới có hỗ trợ định dạng dữ liệu hoặc phương thức restore từ nguồn không?
2. **Backend version:** phiên bản đích có hỗ trợ snapshot/index format của phiên bản nguồn không?
3. **Jaeger storage adapter:** adapter mới có hiểu schema/index mapping đang có không?
4. **Index/template/alias:** tên index, field mapping, analyzer và alias có đúng với cấu hình Jaeger mới không?
5. **Query API:** Query service có thể truy vấn cấu trúc dữ liệu đã phục hồi không?
6. **Security:** credential mới có quyền đọc/ghi và truy cập alias/index tương ứng không?
7. **Data semantics:** trace ID, span ID, timestamp, resource attributes, events và links có được bảo toàn không?

Không nên suy ra tương thích chỉ vì hai backend cùng dùng Elasticsearch-compatible API. Khác phiên bản hoặc khác storage adapter vẫn có thể có khác biệt mapping, index naming, template và query behavior.

Với Jaeger v2, kiểm tra đúng storage extension/exporter được đóng gói trong binary. Không phải mọi distribution đều hỗ trợ mọi backend hoặc cùng một migration utility. Nếu thay loại backend, cần xác nhận phương thức chuyển dữ liệu được hỗ trợ bởi cả nguồn, đích và phiên bản Jaeger cụ thể.

## 4. Chọn phương thức migration

Có một số phương thức thường gặp. Chọn theo loại backend, dung lượng, yêu cầu downtime và mức độ bảo toàn dữ liệu.

| Phương thức | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Snapshot/restore | Cùng storage engine và phiên bản tương thích | Cần kiểm tra snapshot compatibility, index set, repository và restore mode |
| Replication hoặc reindex | Backend hỗ trợ replication/reindex và schema tương thích | Theo dõi lag, mapping conflicts và tính nhất quán |
| Export/import qua công cụ hỗ trợ | Cần chuyển giữa schema hoặc backend khác | Phải kiểm tra trường được bảo toàn, throughput và khả năng resume |
| Đọc trace rồi ingest lại qua OTLP | Có thể lấy trace từ nguồn và gửi vào pipeline đích | Cần bảo toàn IDs/timestamps và kiểm tra duplicate/partial failures |
| Chuyển một phần dữ liệu | Chỉ cần giữ một khoảng thời gian hoặc tập trace nhất định | Phải ghi rõ phạm vi lịch sử không được chuyển |

Snapshot/restore thường hiệu quả với cùng backend engine khi phiên bản và format tương thích. Nó không phải phương pháp chung để chuyển từ Elasticsearch sang một storage engine hoàn toàn khác.

Export/import ở cấp trace có thể hữu ích khi thay storage type, nhưng không nên giả định Query API có sẵn một bulk export đầy đủ hoặc mọi trường OTLP đều được round-trip nguyên vẹn. Cần dùng công cụ được hỗ trợ hoặc xây dựng quy trình có kiểm thử cho đúng API/version.

## 5. Chuẩn bị snapshot và backup

Nếu chọn snapshot/restore, trước hết cần kiểm tra backend hỗ trợ snapshot repository, quyền truy cập repository và tương thích phiên bản nguồn/đích. Snapshot nên được tạo theo quy trình của storage engine, không sao chép trực tiếp thư mục data đang được backend sử dụng.

Checklist chuẩn bị:

- Ghi lại phiên bản backend nguồn và đích.
- Ghi lại Jaeger v2 version và storage adapter.
- Liệt kê index, alias, template và lifecycle policy liên quan đến Jaeger.
- Xác nhận snapshot repository truy cập được từ cluster nguồn và đích theo yêu cầu.
- Kiểm tra quyền snapshot/restore và encryption key nếu có.
- Xác nhận dung lượng đích đủ cho dữ liệu, replica và overhead.
- Ghi nhận thời điểm snapshot và phạm vi dữ liệu.
- Kiểm tra snapshot hoàn tất và trạng thái shard.
- Bảo vệ snapshot khỏi xóa nhầm và giới hạn người được phép restore.

Snapshot không thay thế backup strategy. Nếu nguồn và đích dùng chung repository hoặc credentials, thao tác xóa ở một phía có thể ảnh hưởng dữ liệu khôi phục. Cần kiểm tra chính sách retention của snapshot và thực hiện restore thử nghiệm nếu quy trình yêu cầu.

## 6. Chuyển index, template và alias đúng thứ tự

Với OpenSearch/Elasticsearch, dữ liệu trace có thể nằm trong các index theo ngày hoặc theo chiến lược naming của Jaeger storage adapter. Query service có thể dựa vào alias, template hoặc tên index được cấu hình.

Khi chuyển, cần xác định:

- Index pattern mà Jaeger writer tạo.
- Index pattern mà Query service đọc.
- Alias write/read nếu adapter sử dụng.
- Component template/index template và mapping.
- Lifecycle policy và rollover configuration.
- Analyzer, field type và dynamic mapping behavior.
- Replica/shard settings phù hợp cluster đích.

Một lỗi phổ biến là restore document nhưng thiếu alias hoặc template. Writer có thể tạo index mới theo mapping mặc định khác, trong khi Query service vẫn tìm pattern cũ. Kết quả là dữ liệu cũ có trong cluster nhưng UI không tìm thấy, hoặc trace mới được ghi vào một schema không tương thích.

Không tự đổi tên index bằng thao tác bulk rename không được hỗ trợ. Nếu cần đổi naming convention, kiểm tra storage adapter và query configuration có cho phép pattern mới hay không; thử trên index bản sao trước.

## 7. Lập kế hoạch downtime và write freeze

Trong lúc migration, trace mới vẫn có thể được ingest. Nếu nguồn tiếp tục ghi trong khi snapshot hoặc copy đang chạy, dữ liệu phát sinh sau snapshot có thể không xuất hiện ở đích.

Có ba chiến lược phổ biến:

**Downtime có kiểm soát**

- Tạm dừng hoặc chuyển hướng ingest.
- Chờ queue/exporter flush hết dữ liệu.
- Xác nhận write path đã dừng.
- Tạo snapshot hoặc copy dữ liệu.
- Restore và kiểm tra đích.
- Chuyển Query/ingest sang backend mới.
- Mở lại ingest.

Cách này dễ bảo đảm tính nhất quán hơn nhưng có thời gian ngừng thu thập trace.

**Migration online với replication**

- Thiết lập replication/reindex theo khả năng backend.
- Đồng bộ dữ liệu nền.
- Theo dõi replication lag.
- Chuyển sang write freeze ngắn hoặc dùng cơ chế checkpoint để bắt phần chênh lệch.
- Xác minh dữ liệu đích rồi cutover.

Cách này giảm downtime nhưng tăng độ phức tạp và cần hiểu semantics replication.

**Chạy song song có chủ đích**

- Ghi trace vào hai backend trong một giai đoạn.
- Giữ Query read path riêng cho từng backend.
- So sánh kết quả bằng trace ID và span count.
- Chọn backend mới sau khi đạt tiêu chí.
- Chấm dứt dual-write và xác định thời điểm giữ/xóa nguồn.

Dual-write có thể tạo partial success: backend A ghi thành công nhưng backend B thất bại. Nếu retry không idempotent, dữ liệu có thể bị trùng. Không dùng dual-write như bảo đảm nhất quán nếu chưa có cơ chế theo dõi và reconciliation.

## 8. Làm sạch backlog và queue trước khi cutover

Nếu Jaeger hoặc Collector dùng sending queue, Kafka hoặc persistent queue, phải xác định backlog đang nằm ở đâu. Chỉ đổi storage endpoint khi queue còn dữ liệu có thể khiến một phần trace cũ được gửi vào backend mới, phần khác vẫn ở backend cũ tùy thời điểm worker xử lý.

Trước cutover:

1. Kiểm tra exporter queue occupancy và retry state.
2. Kiểm tra Kafka consumer lag nếu có.
3. Xác định consumer đang đọc từ topic/partition nào.
4. Chờ queue drain hoặc ghi lại offset/checkpoint.
5. Dừng producer/consumer theo thứ tự phù hợp với pipeline.
6. Xác nhận không còn batch đang gửi.
7. Ghi lại timestamp và trace IDs ở ranh giới cutover.

Nếu dùng Kafka làm buffer, retention có thể xóa message chưa được consumer đọc khi vượt ngưỡng. Không coi Kafka là nguồn backup dài hạn nếu topic retention không được thiết kế cho mục đích đó.

## 9. Khởi tạo backend đích và cấu hình Jaeger v2

Trước khi trỏ Jaeger đến backend mới, chuẩn bị backend theo yêu cầu của storage adapter:

- Tạo cluster/index permissions hoặc database/schema.
- Cài template/mapping cần thiết.
- Tạo alias hoặc index pattern nếu adapter yêu cầu.
- Cấu hình TLS CA và client certificate.
- Tạo credential/role cho writer và reader.
- Cấu hình retention/lifecycle.
- Kiểm tra network path, DNS và port.
- Thiết lập resource limits và monitoring cho backend.

Sau đó cập nhật storage configuration trong Jaeger v2 theo schema của đúng distribution. Cấu hình có thể bao gồm endpoint, auth, TLS, index prefix, namespace hoặc các tham số backend khác. Không sao chép nguyên YAML từ phiên bản khác nếu component schema không khớp.

Tách cấu hình writer và Query service nếu kiến trúc cho phép. Dùng credential tối thiểu: writer có quyền ghi vào tài nguyên cần thiết; query component có quyền đọc/search. Không cấp quyền quản trị cluster chỉ để tránh lỗi 403.

## 10. Kiểm tra dữ liệu lịch sử sau restore

Sau khi dữ liệu được chuyển, không kết luận thành công chỉ dựa trên số index hoặc dung lượng disk. Cần xác minh qua Query service bằng các trace ID đã biết từ nguồn.

Chuẩn bị một tập kiểm chứng trước migration:

- Trace ID từ nhiều ngày khác nhau.
- Trace có nhiều span và nhiều service.
- Trace có events, links và error status.
- Trace có Resource attributes và Instrumentation Scope.
- Trace có thời lượng dài hoặc span bất đồng bộ.
- Trace thuộc các tenant hoặc môi trường khác nhau nếu có.
- Trace gần ranh giới retention hoặc thời gian cutover.

Sau restore, gọi Query API hoặc UI để lấy từng trace. So sánh trace ID, số span, span ID, parent span ID, start/end timestamps, status, attributes, events và links. Nếu hệ thống có archive hoặc dependency data riêng, kiểm tra chúng theo quy trình tương ứng.

Không chỉ kiểm tra một trace mới được gửi sau cutover. Trace mới có thể hoạt động bình thường trong khi toàn bộ dữ liệu cũ vẫn không đọc được do index pattern hoặc schema.

## 11. So sánh dữ liệu bằng trace ID và span count

Một phương pháp xác minh thực tế là lấy mẫu có chủ đích:

| Mẫu | Mục tiêu |
|---|---|
| Trace đơn giản một service | Xác minh đọc cơ bản |
| Trace đi qua nhiều service | Xác minh quan hệ parent/child và resource grouping |
| Trace có lỗi | Xác minh status và error attributes |
| Trace có events/links | Xác minh trường dữ liệu ít phổ biến |
| Trace cũ | Xác minh index lịch sử và retention |
| Trace gần thời điểm cutover | Phát hiện khoảng dữ liệu bị bỏ sót |
| Trace có metadata đặc biệt | Xác minh mapping và serialization |

Với mỗi trace ID, so sánh tập span ID ở nguồn và đích. Có thể so sánh thêm số ResourceSpans, ScopeSpans, attributes và timestamps. Không chỉ so sánh số lượng document tổng thể vì một index có thể chứa document ngoài phạm vi Jaeger hoặc một trace có nhiều span.

Nếu query API có giới hạn result size, dùng thao tác get-by-ID hoặc công cụ export được hỗ trợ để tránh kết quả bị cắt. Ghi rõ phiên bản client/API để tránh so sánh hai response khác schema.

## 12. Xác minh khả năng tìm kiếm, không chỉ khả năng get-by-ID

Get-by-trace-ID thành công chứng minh một đường đọc cụ thể hoạt động. Nó chưa chứng minh search index, service metadata hoặc operation lookup hoạt động đầy đủ.

Cần kiểm tra thêm:

- Service list có chứa service lịch sử không.
- Operation list có trả operation đã tồn tại trước migration không.
- Search theo time range có tìm được trace cũ không.
- Filter theo attribute/tag đã index có hoạt động không.
- Duration/status filter trả kết quả đúng không.
- Query theo tenant hoặc namespace không bị trộn dữ liệu.
- Pagination/result limit giữ semantics như trước không.
- UI có mở trace và hiển thị timeline/span detail đầy đủ không.

Nếu get-by-ID hoạt động nhưng search không tìm thấy, kiểm tra alias, index pattern, metadata index và mapping. Nếu search trả kết quả nhưng trace detail thiếu span, kiểm tra bulk import, partial failures và document mapping.

## 13. Kiểm tra dữ liệu mới sau cutover

Sau khi chuyển ingest sang backend mới, tạo một trace thử có trace ID biết trước và xác minh:

1. OTLP receiver nhận request.
2. Processor không loại trace ngoài dự kiến.
3. Exporter gửi thành công đến backend đích.
4. Backend xác nhận write.
5. Query service lấy được trace theo ID.
6. Search theo service/time cũng tìm thấy trace.
7. Span count và attributes khớp fixture.
8. Không có exporter retry/drop hoặc queue tăng bất thường.

Thực hiện kiểm tra write và read độc lập. Một response OTLP success có thể chỉ xác nhận receiver đã nhận request; không phải lúc nào cũng chứng minh backend đã ghi bền vững. Kiểm tra exporter và storage metrics để xác định trạng thái cuối.

## 14. Giữ đúng tenant, quyền và bảo mật khi đổi môi trường

Khi chuyển sang cluster hoặc account mới, identity và authorization thường thay đổi. Cần kiểm tra:

- ServiceAccount hoặc workload identity của Jaeger.
- OIDC issuer, audience, subject mapping.
- IAM role hoặc backend role.
- Index permissions, database grants hoặc Kafka ACL.
- TLS CA, hostname và certificate expiry.
- Secret references và external secret synchronization.
- NetworkPolicy, firewall và private endpoint.
- Tenant mapping và tenant-specific index/alias.

Một môi trường mới có thể cho phép Query service đọc dữ liệu nhưng writer không có quyền ghi, hoặc ngược lại. Kiểm thử cả read và write bằng danh tính thực tế của pod, không chỉ bằng admin credential từ máy vận hành.

Không copy secret production vào môi trường staging nếu không có phê duyệt và quy trình bảo mật. Với môi trường mới, tạo credential riêng và giới hạn quyền theo chức năng.

## 15. Retention và vòng đời dữ liệu sau migration

Backend mới có thể có retention policy khác nguồn. Nếu index lifecycle xóa dữ liệu sau 7 ngày trong khi nguồn giữ 30 ngày, trace lịch sử có thể biến mất sớm hơn sau cutover. Ngược lại, giữ dữ liệu quá lâu có thể làm tăng storage cost và phạm vi dữ liệu nhạy cảm.

Trước khi chuyển:

- Ghi lại retention hiện tại và số ngày dữ liệu thực tế có thể truy vấn.
- Xác định index/archive nào nằm trong phạm vi migration.
- So sánh lifecycle policy nguồn và đích.
- Kiểm tra timezone hoặc index date boundary.
- Xác minh snapshot/restore giữ đúng creation time và index metadata.
- Kiểm tra archive retrieval nếu archive tách khỏi primary storage.
- Định nghĩa chính sách xóa dữ liệu ở nguồn sau thời gian rollback.

Không xóa backend cũ ngay sau khi query smoke test thành công. Giữ nguồn theo cửa sổ rollback và chính sách retention/backup đã phê duyệt.

## 16. Cutover và rollback

Một cutover nên có điều kiện bắt đầu, tiêu chí thành công và điểm rollback rõ ràng.

**Trước cutover**

- Snapshot/backup đã hoàn tất hoặc phương thức copy đã đạt checkpoint.
- Backend đích healthy và có đủ capacity.
- Jaeger writer/query config đã được kiểm tra.
- Network, TLS, auth và authorization hoạt động.
- Trace lịch sử mẫu được truy vấn thành công.
- Ingest queue/backlog đã được drain hoặc có checkpoint.
- Có người chịu trách nhiệm và cửa sổ thay đổi.

**Trong cutover**

1. Dừng hoặc chuyển ingest theo chiến lược đã chọn.
2. Ghi lại mốc thời gian và offset/checkpoint.
3. Chuyển storage endpoint cho writer và Query service.
4. Khởi động/reload theo quy trình của deployment.
5. Kiểm tra health và self-telemetry.
6. Gửi trace fixture mới.
7. Đọc trace lịch sử và trace mới qua Query API/UI.
8. Theo dõi lỗi export, queue, query latency và backend rejection.

**Rollback**

- Giữ cấu hình endpoint cũ và credential còn hiệu lực.
- Xác định trace nào đã được ghi vào backend mới sau cutover.
- Nếu quay lại nguồn, quyết định xử lý phần dữ liệu mới phát sinh: bỏ, export ngược hoặc duy trì truy vấn ở backend mới.
- Tránh dual-write ngoài kế hoạch khi rollback.
- Kiểm tra lại query và ingest sau khi quay về.
- Ghi nhận khoảng dữ liệu có thể bị thiếu hoặc trùng.

Rollback endpoint không tự đồng bộ dữ liệu đã ghi vào backend mới trở lại nguồn. Cần có phương án reconciliation nếu yêu cầu không mất trace trong thời gian chuyển đổi.

## 17. Các lỗi thường gặp khi đổi backend

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Jaeger khởi động nhưng không thấy trace cũ | Backend mới trống hoặc query đọc sai index pattern | Restore/copy dữ liệu và kiểm tra alias/index config |
| Get-by-ID thành công nhưng search không có kết quả | Metadata index, alias hoặc mapping chưa đúng | Kiểm tra search index/template và Query service config |
| Trace cũ chỉ có một phần span | Copy/import bị partial failure hoặc batch bị cắt | So sánh span IDs và kiểm tra bulk item errors |
| Trace mới ghi được nhưng trace lịch sử không đọc được | Schema/index cũ không tương thích hoặc chưa restore | Kiểm tra adapter version, mapping và migration method |
| Writer nhận 403 | Credential/role mới thiếu quyền ghi | Cấp quyền tối thiểu trên index/topic đích |
| Query nhận 403 nhưng writer hoạt động | Query identity thiếu read/search permissions | Kiểm tra role và alias read |
| TLS handshake thất bại | CA/SAN/hostname hoặc certificate không khớp | Sửa trust chain và endpoint identity |
| Search chậm sau migration | Shard allocation, replica, mapping hoặc capacity chưa phù hợp | Kiểm tra cluster health và query metrics |
| Trace bị trùng | Dual-write, retry hoặc import lặp | Kiểm tra document ID và reconciliation |
| Mất dữ liệu quanh cutover | Queue chưa drain hoặc snapshot thiếu phần ghi mới | Đối chiếu checkpoint, offsets và trace IDs |
| Dữ liệu cũ bị xóa sớm | Retention/lifecycle đích ngắn hơn nguồn | Điều chỉnh lifecycle và kiểm tra archive |
| UI hiển thị sai service/operation | Resource metadata hoặc index mapping thay đổi | So sánh Resource attributes và metadata indexes |

## 18. Runbook xác minh migration

Một runbook có thể lặp lại cho mỗi lần thay backend/môi trường:

1. Ghi phiên bản Jaeger v2, storage adapter, backend nguồn và đích.
2. Ghi rõ phạm vi lịch sử cần giữ và retention mục tiêu.
3. Liệt kê index, alias, template, archive và tenant cần chuyển.
4. Chọn snapshot/restore, replication hoặc export/import được hỗ trợ.
5. Kiểm tra backup và restore trên môi trường thử nghiệm.
6. Chuẩn bị credential, TLS, network và backend roles.
7. Chốt write freeze, queue drain hoặc replication checkpoint.
8. Chuyển dữ liệu và xác minh index/shard health.
9. Query tập trace ID lịch sử đã chọn.
10. So sánh span IDs, timestamps, attributes, events và links.
11. Kiểm tra service/operation listing và search theo time range.
12. Gửi trace mới, xác minh write và query.
13. Theo dõi queue, exporter errors, query latency và backend health.
14. Chỉ kết thúc rollback window khi tiêu chí nghiệm thu đạt.

Lưu lại kết quả kiểm thử, trace ID mẫu, số span và thời điểm thực hiện. Không đưa toàn bộ trace payload hoặc credential vào change record; chỉ lưu định danh và thông tin đủ để lặp lại kiểm tra với quyền phù hợp.

## 19. Tiêu chí nghiệm thu

Một lần migration có thể được coi là đạt khi đáp ứng các điều kiện đã thống nhất:

| Hạng mục | Bằng chứng cần có |
|---|---|
| Backend readiness | Cluster health, capacity, index/template và endpoint đúng |
| Security | TLS, identity, writer/read permissions và network rules hoạt động |
| Historical get | Các trace ID mẫu trước migration đọc được |
| Historical search | Service/operation/time/tag queries trả kết quả phù hợp |
| Data fidelity | Span IDs, parent links, timestamps, attributes, events và status được bảo toàn theo phạm vi |
| New ingest | Trace mới được nhận và ghi vào backend đích |
| New query | Trace mới được lấy theo ID và tìm qua search |
| Queue/cutover | Backlog/offset được kiểm soát, không có khoảng dữ liệu chưa giải thích |
| Retention | Lifecycle và archive đáp ứng mục tiêu lưu trữ |
| Operations | Dashboard, alert và runbook trỏ đến backend mới |
| Rollback | Cấu hình và dữ liệu nguồn còn khả năng phục hồi trong cửa sổ đã định |

Không đánh dấu thành công chỉ vì pod Ready hoặc một trace mới xuất hiện. Cần cả dữ liệu lịch sử và dữ liệu mới được đọc đúng qua Query service.

## 20. Thực hành tốt

- Xác định rõ mục tiêu giữ toàn bộ lịch sử hay chỉ một khoảng dữ liệu trước khi chọn phương pháp.
- Kiểm tra tương thích Jaeger storage adapter, backend version, schema, mapping và alias.
- Dùng snapshot/restore chỉ khi storage engine và phiên bản hỗ trợ; dùng export/import có kiểm thử khi đổi loại backend.
- Backup và thử restore trước production cutover.
- Kiểm soát write freeze, queue drain, Kafka offsets hoặc replication checkpoint.
- Xác minh bằng trace ID đã biết và so sánh span-level fields, không chỉ đếm index.
- Kiểm tra cả get-by-ID lẫn search, service list, operation list và tenant filters.
- Kiểm thử trace mới sau khi đổi endpoint.
- Dùng credential riêng cho writer/query và xác minh TLS, IAM, RBAC, ACL.
- So sánh retention/lifecycle và archive policy giữa nguồn và đích.
- Giữ backend cũ trong rollback window; không xóa trước khi nghiệm thu.
- Theo dõi partial failures, retry, duplicate, queue lag và query latency.
- Ghi lại checkpoint, trace fixture và kết quả để có thể điều tra hoặc lặp lại migration.

## 21. Tóm tắt

Thay backend hoặc môi trường Jaeger v2 không chỉ là đổi endpoint storage. Dữ liệu trace lịch sử phải được chuyển bằng phương thức tương thích, schema/index/template và alias phải đúng, Query service phải có quyền đọc và hiểu dữ liệu đã phục hồi. Snapshot/restore phù hợp khi backend hỗ trợ tương thích; đổi loại storage thường cần export/import hoặc công cụ chuyển đổi có kiểm thử.

Trước cutover, cần kiểm soát ingest và backlog, chuẩn bị credential/TLS/network, rồi xác minh trace lịch sử bằng trace ID và search criteria. Sau cutover, kiểm tra cả trace mới, query API, service metadata, retention và dashboard. Giữ nguồn trong rollback window và xác định cách xử lý dữ liệu phát sinh sau cutover. Chỉ khi đọc được cả dữ liệu cũ lẫn dữ liệu mới theo tiêu chí nghiệm thu mới có thể kết luận migration thành công.
