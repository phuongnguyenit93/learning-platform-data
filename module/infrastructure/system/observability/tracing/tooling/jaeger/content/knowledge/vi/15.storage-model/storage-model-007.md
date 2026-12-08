# ClickHouse: trạng thái hỗ trợ thử nghiệm và yêu cầu xác minh theo phiên bản

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này giúp đánh giá ClickHouse khi cân nhắc dùng làm backend lưu trữ trace cho Jaeger v2. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và vận hành trên nền pipeline OpenTelemetry Collector; dữ liệu sau đó cần được ghi vào storage và đọc lại qua lớp truy vấn của Jaeger. ClickHouse là cơ sở dữ liệu phân tích dạng cột, có thể phù hợp với workload truy vấn và tổng hợp lớn, nhưng việc một integration hoặc plugin xuất hiện trong mã nguồn không đồng nghĩa mọi bản Jaeger v2 đều hỗ trợ chính thức hoặc sẵn sàng cho production.

Trạng thái hỗ trợ ClickHouse phải được xác minh theo đúng phiên bản Jaeger, bản phân phối binary/container, integration được đóng gói và cấu hình storage/query đi kèm. Nếu tài liệu của release đang dùng ghi tính năng ở trạng thái thử nghiệm, hãy xem đó là giới hạn vận hành thực tế: API, schema, migration, hiệu năng, khả năng nâng cấp và mức hỗ trợ có thể thay đổi. Bài học này trình bày cách xác minh phạm vi hỗ trợ, kiểm tra đường ghi và đọc, đánh giá mô hình dữ liệu, thử nghiệm tải và quyết định có nên triển khai hay không.

## 1. Hiểu đúng ý nghĩa của trạng thái thử nghiệm

Một backend được mô tả là **experimental** có thể đã chạy được trong một số môi trường hoặc đã có integration ban đầu, nhưng chưa có cùng mức cam kết ổn định như backend được công bố hỗ trợ đầy đủ. Tùy dự án và release, trạng thái thử nghiệm có thể hàm ý một hoặc nhiều điều sau:

- Cấu hình hoặc schema có thể thay đổi giữa các phiên bản.
- Một số tính năng truy vấn, bộ lọc hoặc loại dữ liệu chưa được hỗ trợ đầy đủ.
- Migration dữ liệu và nâng cấp phiên bản chưa có quy trình bảo đảm tương thích.
- Hiệu năng và khả năng mở rộng chưa được kiểm chứng trên workload production đa dạng.
- Tài liệu, dashboard, công cụ vận hành hoặc quy trình khôi phục còn hạn chế.
- Integration có thể thuộc một distribution, extension hoặc dự án riêng thay vì có sẵn trong binary Jaeger chính thức.

Không suy ra rằng ClickHouse luôn không dùng được trong production chỉ vì có nhãn thử nghiệm. Cũng không suy ra rằng một thử nghiệm thành công chứng minh integration đã được hỗ trợ chính thức. Quyết định phải dựa trên tài liệu release, phạm vi tính năng, cam kết hỗ trợ và kết quả kiểm thử của đúng bản triển khai.

Cần phân biệt ba trạng thái:

| Trạng thái | Cách hiểu | Hành động |
|---|---|---|
| Được release hỗ trợ đầy đủ | Tài liệu của phiên bản công bố backend và tính năng cần dùng được hỗ trợ | Đánh giá theo yêu cầu production và SLA |
| Experimental / preview | Có thể thử nghiệm nhưng còn giới hạn hoặc thay đổi | Dùng PoC, giới hạn phạm vi và chuẩn bị phương án quay lui |
| Community/custom integration | Được cung cấp ngoài distribution hoặc do tổ chức tự duy trì | Xác minh chủ sở hữu, mã nguồn, bảo trì, bảo mật và tương thích |

Tên gọi có thể khác giữa các dự án. Hãy dùng đúng thuật ngữ trong tài liệu Jaeger và integration cụ thể đang đánh giá, không tự đổi nhãn experimental thành stable.

## 2. Xác định chính xác phiên bản và bản phân phối

Trước khi thử cấu hình ClickHouse, ghi lại chính xác phần mềm đang chạy. Chỉ biết “Jaeger v2” là chưa đủ vì các bản phát hành khác nhau có thể đóng gói component khác nhau hoặc thay đổi schema cấu hình.

Thu thập tối thiểu:

- Phiên bản Jaeger v2 và build/commit nếu được công bố.
- Tên image, tag và digest của container.
- Bản phân phối Collector hoặc Jaeger binary đang sử dụng.
- Danh sách extension, receiver, processor, connector và exporter có trong binary.
- Phiên bản ClickHouse server, engine/table features và giao thức kết nối.
- Phiên bản integration hoặc storage adapter kết nối Jaeger với ClickHouse.
- Phiên bản schema và trạng thái migration hiện tại.

Trong Kubernetes, có thể bắt đầu bằng cách kiểm tra workload và image thực tế:

~~~bash
kubectl -n <namespace> get deployments,statefulsets,pods
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> describe pod <jaeger-pod>
~~~

Thay **<namespace>** và **<jaeger-pod>** bằng tên trong cụm. Xác nhận image tag và digest từ pod spec hoặc mô tả workload; không chỉ dựa vào tag trong file Helm values vì tag có thể đã được thay đổi hoặc resolve sang digest khác.

Sau đó đối chiếu release đó với tài liệu và mã nguồn cùng phiên bản. Ưu tiên tài liệu gắn với tag/release đang chạy thay vì trang tài liệu nhánh phát triển mới nhất. Nếu ClickHouse chỉ xuất hiện trong tài liệu của nhánh phát triển, điều đó chưa chứng minh binary release đang triển khai có component tương ứng.

## 3. Xác minh integration có đủ cả đường ghi và đường đọc

Một hệ thống lưu trace cần ít nhất hai khả năng độc lập:

1. **Write path:** nhận span, chuyển đổi dữ liệu cần thiết và ghi trace vào ClickHouse.
2. **Read/query path:** tìm trace theo Trace ID, service, operation, thời gian, duration và tags, rồi trả kết quả cho Jaeger UI hoặc API tương thích.

Một exporter ghi OTLP hoặc span vào ClickHouse không tự động tạo ra backend storage hoàn chỉnh cho Jaeger. Nếu không có reader/query adapter hiểu schema đó, dữ liệu có thể nằm trong database nhưng Jaeger không thể tìm hoặc hiển thị trace.

Hãy lập sơ đồ thành phần của integration thực tế:

~~~text
Ứng dụng
   |
   | OTLP
   v
Jaeger v2 / OpenTelemetry Collector
   |
   v
Receiver và traces pipeline
   |
   v
Storage writer / adapter
   |
   v
ClickHouse
   ^
   |
Storage reader / query adapter
   |
Jaeger Query / API / UI
~~~

Sơ đồ là mô hình logic. Tên component, cách kết nối và vị trí adapter phụ thuộc integration cụ thể. Không giả định rằng một ClickHouse exporter bất kỳ có thể thay thế storage backend của Jaeger.

Các câu hỏi cần trả lời:

- Component nào nhận span và component nào thực hiện ghi dữ liệu?
- Writer có được đóng gói trong binary đang dùng hay cần extension riêng?
- Reader/query adapter có tồn tại và tương thích với Jaeger v2 release đó không?
- Jaeger Query có thể truy vấn theo Trace ID, service, operation, tags và time range không?
- Trace detail có giữ được quan hệ parent-child, span links, events, status và resource attributes không?
- Có hỗ trợ pagination/limit, timeout và truy vấn đồng thời không?
- Có cơ chế migration và kiểm tra schema tương ứng không?

Nếu chỉ xác minh được đường ghi, hãy ghi nhận kết quả là “đã thử ghi dữ liệu”, chưa phải “Jaeger hỗ trợ ClickHouse làm storage hoàn chỉnh”.

## 4. Đánh giá mô hình dữ liệu trace

Một span không chỉ là tên thao tác và duration. Backend cần lưu đủ thông tin để dựng lại trace và thực hiện các truy vấn mà Jaeger yêu cầu.

Các nhóm dữ liệu quan trọng gồm:

| Nhóm dữ liệu | Ví dụ | Vì sao cần |
|---|---|---|
| Định danh | Trace ID, Span ID, Parent Span ID | Ghép các span thành trace và dựng cây |
| Thời gian | Start timestamp, duration | Tìm theo thời gian, sắp xếp và phân tích latency |
| Nhận diện thao tác | Service name, span name, span kind | Lọc service và operation |
| Kết quả | Span status, status description | Tìm trace lỗi và phân tích kết quả |
| Thuộc tính | Span attributes, resource attributes | Tìm theo HTTP, RPC, database hoặc dữ liệu nghiệp vụ |
| Sự kiện | Span events và timestamp | Giữ exception hoặc mốc xảy ra trong span |
| Liên kết | Span links và context đích | Biểu diễn quan hệ bất đồng bộ hoặc nhiều nguồn |
| Context bổ sung | Tracestate và dữ liệu cần thiết khác | Bảo toàn ngữ cảnh theo khả năng backend |

ClickHouse lưu dữ liệu theo mô hình cột, phù hợp với một số workload phân tích và quét dữ liệu lớn. Tuy nhiên, truy vấn trace thường kết hợp điều kiện theo thời gian, service, operation, Trace ID và thuộc tính có cardinality khác nhau. Thiết kế bảng, sort key, partition, index hoặc data skipping phải phản ánh các truy vấn thực tế.

Không nên mặc định một schema dạng cột sẽ tự động nhanh cho mọi truy vấn trace. Truy vấn tìm trace theo tag ít phổ biến, dựng toàn bộ span của một Trace ID hoặc lọc trên thuộc tính động có thể có đặc tính chi phí khác nhau. Cần kiểm tra cách integration ánh xạ thuộc tính vào cột cố định, map, JSON hoặc cấu trúc khác, cũng như cách reader tạo câu truy vấn.

## 5. Xem xét lợi thế và giới hạn của ClickHouse

ClickHouse thường được chọn cho workload phân tích dữ liệu lớn nhờ lưu trữ dạng cột, nén và khả năng thực hiện truy vấn tổng hợp. Những đặc điểm này có thể hữu ích khi cần phân tích số lượng lớn span hoặc kết hợp trace data với dữ liệu quan sát khác.

Tuy nhiên, workload trace có những yêu cầu riêng:

- **Tra cứu Trace ID:** người vận hành thường cần lấy nhanh toàn bộ span của một trace cụ thể.
- **Tìm kiếm theo service và thời gian:** danh sách trace cần được lọc trong một cửa sổ thời gian.
- **Lọc tags:** thuộc tính span có thể đa dạng, thưa và có cardinality cao.
- **Đọc chi tiết:** UI cần dựng cây span, event, link và metadata đầy đủ.
- **Ghi liên tục:** ingestion phải chịu được burst, retry và tải từ nhiều Collector replica.
- **Retention:** dữ liệu cũ cần được xóa hoặc lưu theo chính sách đã định.
- **Nâng cấp:** schema và adapter cần tương thích khi Jaeger hoặc ClickHouse thay đổi.

Một số lợi ích phân tích không bảo đảm latency truy vấn tương tác thấp. Việc ghi nhanh không chứng minh đọc trace nhanh; benchmark một truy vấn Trace ID không chứng minh tìm kiếm service/tag nhanh. Cần benchmark riêng từng loại truy vấn và workload hỗn hợp.

## 6. Xác minh schema và migration

Backend storage cần một schema có thể được tạo mới, kiểm tra và nâng cấp. Trước khi triển khai, xác định integration quản lý schema theo cách nào:

- Tự tạo bảng khi khởi động.
- Yêu cầu chạy migration bằng công cụ riêng.
- Dùng schema SQL được đóng gói cùng release.
- Yêu cầu người vận hành tạo database, user, table hoặc policy trước.
- Có version metadata để biết schema hiện tại.

Không tự tạo bảng dựa trên phỏng đoán tên cột hoặc sao chép schema từ một phiên bản khác. Writer và reader phải thống nhất schema; một bảng ghi thành công vẫn có thể không tương thích với query adapter.

Trước khi nâng cấp:

1. Ghi lại phiên bản Jaeger, adapter và ClickHouse.
2. Xác định schema version đang dùng.
3. Đọc hướng dẫn migration đúng phiên bản đích.
4. Tạo backup hoặc snapshot theo khả năng backend.
5. Thử migration trên bản sao dữ liệu đại diện.
6. Kiểm tra đọc trace cũ và ghi trace mới sau migration.
7. Chuẩn bị quy trình rollback, gồm cả tương thích dữ liệu và binary.

Nếu integration thử nghiệm không có migration được hỗ trợ hoặc không có cách khôi phục đã kiểm chứng, đó là rủi ro production đáng kể. Không coi việc pod khởi động thành công là bằng chứng schema đã được nâng cấp an toàn.

## 7. Kiểm tra cấu hình theo đúng release

Cấu hình Jaeger v2 dựa trên mô hình component và pipeline của OpenTelemetry Collector, nhưng tên component, trường cấu hình và cách khởi tạo storage phụ thuộc distribution và extension được build. Do đó, không có một đoạn YAML ClickHouse dùng chung có thể đảm bảo hoạt động trên mọi Jaeger v2.

Hãy kiểm tra theo thứ tự:

1. Tài liệu storage của đúng Jaeger release.
2. Danh sách component có trong binary hoặc image đang chạy.
3. Schema cấu hình của đúng storage adapter.
4. Cách khai báo endpoint, database, TLS và authentication.
5. Cách cấu hình writer và reader/query.
6. Cách migration schema và quyền database.
7. Cách nối component vào traces pipeline hoặc storage provider tương ứng.

Khi kiểm tra cấu hình, phân biệt cấu hình được parser chấp nhận với cấu hình có thể vận hành. Một YAML hợp lệ về cú pháp vẫn có thể tham chiếu component không được build, dùng tên trường đã thay đổi hoặc thiếu query backend.

Thông tin kết nối cần được quản lý an toàn. Dùng Secret hoặc secret manager cho username/password, chứng thư và khóa; không commit credential vào values hoặc file cấu hình công khai. Kiểm tra TLS, xác thực, quyền tối thiểu và giới hạn mạng giữa Collector, Jaeger Query và ClickHouse.

## 8. Thử nghiệm PoC có thể tái lập

Một PoC hữu ích phải kiểm tra cả write path, read path, truy vấn và vận hành. Tạo tập trace thử nghiệm có cấu trúc biết trước, bao gồm:

- Một trace có nhiều span cha-con.
- Một trace có span links hoặc nhánh bất đồng bộ.
- Span có status UNSET, OK và ERROR.
- Span có attributes, events và resource attributes.
- Nhiều service và operation.
- Trace có thời lượng ngắn, dài và các span chồng lấp.
- Một trace có số lượng span lớn hơn mức thông thường.

Sau khi gửi qua OTLP, kiểm tra lần lượt:

| Kiểm tra | Kết quả cần xác nhận |
|---|---|
| Ingestion | Writer nhận và ghi trace, không có lỗi hoặc drop ngoài dự kiến |
| Trace ID lookup | Truy vấn trả về đúng toàn bộ span của trace thử nghiệm |
| Service/operation search | Tìm được trace theo service và operation |
| Time range | Kết quả nằm trong cửa sổ thời gian yêu cầu |
| Duration filter | Bộ lọc duration cho kết quả đúng với dữ liệu thử |
| Tags/attributes | Truy vấn theo key/value trả về đúng trace |
| Trace structure | Parent-child, links, events và status được giữ |
| UI/API | Jaeger hiển thị chi tiết và truy vấn được qua đường đọc thực tế |
| Restart/recovery | Sau khi restart component, trace đã ghi vẫn truy vấn được |
| Retention | Dữ liệu hết hạn được xử lý theo policy đã cấu hình |

Không chỉ kiểm tra bằng cách query trực tiếp ClickHouse. Truy vấn SQL thành công chứng minh dữ liệu có trong database, nhưng chưa chứng minh Jaeger Query có thể đọc và dựng trace đúng. Bài kiểm tra cuối cùng phải đi qua chính API/UI mà người vận hành sẽ dùng.

## 9. Benchmark truy vấn và ingestion

Đo riêng các loại tải thay vì dùng một con số throughput chung:

**Ingestion**

- Span/giây trung bình và đỉnh.
- Độ trễ từ lúc Collector nhận tới lúc dữ liệu có thể truy vấn.
- Retry, lỗi ghi, queue backlog và số span bị drop.
- CPU, RAM, disk I/O và network của ClickHouse.

**Truy vấn**

- Tìm theo Trace ID.
- Tìm theo service và time range.
- Tìm theo operation và tags.
- Truy vấn trace có nhiều span.
- Truy vấn đồng thời từ nhiều người dùng hoặc dashboard.
- Độ trễ p50/p95/p99 của query và tỷ lệ timeout.

**Vòng đời dữ liệu**

- Dung lượng tăng theo ngày.
- Hiệu quả nén và chi phí index.
- Thời gian xóa hoặc hết hạn dữ liệu.
- Tác động của merge, replication và backup tới query.
- Thời gian phục hồi sau lỗi node hoặc mất kết nối.

Dùng dữ liệu có phân phối tương tự production. Một tập nhỏ, ít thuộc tính và chỉ có một service sẽ không thể đại diện cho workload có nhiều tenant, nhiều service, tags đa dạng và trace lớn.

## 10. Triển khai và vận hành an toàn

Khi integration còn experimental, nên bắt đầu ở môi trường cô lập hoặc một nhóm service có thể giới hạn phạm vi. Tránh chuyển toàn bộ trace production sang backend mới trước khi đã xác minh truy vấn, retention, migration và rollback.

Các biện pháp vận hành:

- Pin image theo tag và digest; ghi lại phiên bản Jaeger, adapter và ClickHouse.
- Giới hạn quyền database theo nhu cầu writer, reader và migration.
- Tách credential cho ingestion và query nếu integration hỗ trợ.
- Bật TLS và giới hạn network policy.
- Theo dõi lỗi ghi, lỗi đọc, queue, query latency và dung lượng.
- Đặt cảnh báo khi storage không nhận span hoặc query không trả dữ liệu.
- Có backup/snapshot và thử khôi phục định kỳ.
- Ghi rõ chủ sở hữu integration và quy trình nâng cấp.
- Giữ phương án quay lại backend đã được kiểm chứng.

Nếu chạy nhiều Collector replica, đánh giá hành vi ghi đồng thời và khả năng retry để tránh tạo dữ liệu trùng hoặc mất dữ liệu. Nếu query service scale riêng, kiểm tra connection pool và tải truy vấn đồng thời. Không giả định khả năng scale của ClickHouse tự động giải quyết mọi giới hạn của adapter hoặc schema.

## 11. Tiêu chí quyết định có dùng cho production hay không

Có thể dùng bảng sau để ghi nhận kết quả đánh giá:

| Tiêu chí | Đạt khi | Nếu chưa đạt |
|---|---|---|
| Release support | Tài liệu đúng phiên bản xác nhận phạm vi hỗ trợ và trạng thái | Giữ ở PoC, không tuyên bố stable |
| Component availability | Binary thực tế có writer và reader/query cần thiết | Chọn distribution/integration khác hoặc dừng |
| Query completeness | Tìm và dựng đúng trace theo các trường cần thiết | Không dùng làm backend chính |
| Schema lifecycle | Có migration, backup và rollback được kiểm chứng | Chưa phù hợp production |
| Performance | Ingestion và truy vấn đạt SLO trong tải đại diện | Điều chỉnh hoặc không chọn |
| Reliability | Có retry, recovery và quan sát lỗi rõ ràng | Giới hạn phạm vi thử nghiệm |
| Security | TLS, secret, quyền tối thiểu và network controls được xác minh | Không kết nối dữ liệu nhạy cảm |
| Operations | Có người sở hữu, runbook, alert và quy trình nâng cấp | Chưa đủ điều kiện vận hành |
| Data lifecycle | Retention, backup và restore đáp ứng yêu cầu | Chưa đưa dữ liệu quan trọng vào |

Kết luận nên ghi rõ phiên bản đã thử, commit/image digest, integration, cấu hình, kết quả benchmark, giới hạn đã biết và quyết định. Tránh ghi chung “Jaeger v2 hỗ trợ ClickHouse” nếu kết quả chỉ đúng với một extension hoặc một bản build cụ thể.

## 12. Quy trình xác minh theo phiên bản

1. Ghi lại Jaeger v2 release, image digest, distribution và phiên bản ClickHouse.
2. Mở tài liệu storage của đúng release và xác định trạng thái ClickHouse được công bố.
3. Xác định integration là component chính thức, extension của distribution hay adapter cộng đồng.
4. Kiểm tra binary có writer và reader/query tương ứng; xác nhận schema cấu hình.
5. Xác minh schema, migration, quyền database, TLS và secret.
6. Dựng PoC có trace đại diện và xác nhận cả write path lẫn read path qua Jaeger.
7. Benchmark ingestion, tìm kiếm, query đồng thời, retention và phục hồi.
8. Kiểm tra nâng cấp trên bản sao dữ liệu và thử rollback.
9. Đối chiếu kết quả với SLO, yêu cầu bảo mật, retention và năng lực đội vận hành.
10. Ghi kết luận theo đúng release và giới hạn đã kiểm chứng; đánh giá lại khi nâng cấp Jaeger hoặc integration.

## 13. Checklist trước khi chấp nhận ClickHouse làm storage

- [ ] Đã xác định chính xác Jaeger v2 version, image digest và distribution.
- [ ] Đã đọc tài liệu gắn với release, không suy từ nhánh phát triển mới.
- [ ] Đã xác minh ClickHouse integration được đóng gói hoặc cài đặt theo cách nào.
- [ ] Đã xác nhận có cả writer và reader/query adapter.
- [ ] Đã kiểm tra schema, migration và tương thích dữ liệu.
- [ ] Đã kiểm tra trace ID lookup, service search, operation, duration và tags.
- [ ] Đã xác nhận parent-child, span links, events, status và resource attributes được bảo toàn.
- [ ] Đã thử truy vấn qua Jaeger API/UI, không chỉ query SQL trực tiếp.
- [ ] Đã benchmark ingestion, query latency, tải đồng thời và retention.
- [ ] Đã thử restart, recovery, backup, restore và rollback.
- [ ] Credential được lưu trong Secret/secret manager; TLS và quyền tối thiểu được bật.
- [ ] Đã có metrics, logs, alerts và runbook cho lỗi ghi/đọc storage.
- [ ] Kết luận nêu rõ trạng thái experimental hay stable của đúng phiên bản đã thử.

ClickHouse có thể là một lựa chọn đáng đánh giá cho workload trace, nhưng trạng thái hỗ trợ và mức độ sẵn sàng phụ thuộc release, distribution và integration cụ thể. Chỉ chấp nhận backend sau khi xác minh cả đường ghi lẫn đường đọc, schema và migration, truy vấn Jaeger, hiệu năng cùng khả năng khôi phục. Ghi kết luận gắn với phiên bản đã thử để lần nâng cấp sau có thể đánh giá lại trên bằng chứng thay vì giả định tương thích.
