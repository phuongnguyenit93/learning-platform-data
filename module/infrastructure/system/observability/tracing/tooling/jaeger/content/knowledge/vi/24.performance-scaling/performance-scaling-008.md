# Tối ưu tìm kiếm bằng thời gian, điều kiện lọc và số lượng kết quả

Jaeger giúp tìm trace theo service, operation, thời gian và các thuộc tính của span. Khi hệ thống có nhiều service và lưu lượng lớn, một truy vấn quá rộng có thể buộc storage backend đọc nhiều index hoặc nhiều shard, làm tăng latency, tải CPU, bộ nhớ và I/O. Người vận hành cũng dễ nhận về một tập kết quả lớn nhưng ít liên quan đến sự cố đang điều tra.

Cách hiệu quả là bắt đầu bằng khoảng thời gian ngắn nhất có thể, chọn service và operation cụ thể, thêm các điều kiện lọc có ích, rồi giới hạn số trace trả về. Nếu chưa tìm thấy kết quả, mở rộng từng bước và ghi lại phạm vi đã thử. Tối ưu truy vấn không chỉ làm UI nhanh hơn; nó còn giúp giảm áp lực lên backend để những truy vấn quan trọng khác vẫn hoạt động ổn định.

## 1. Hiểu một truy vấn trace đang yêu cầu điều gì

Tìm kiếm trace thường gồm một số điều kiện kết hợp:

- Service: service tạo span cần tìm.
- Operation: thao tác cụ thể trong service.
- Time range: khoảng thời gian mà trace được bắt đầu hoặc được ghi nhận theo semantics của query backend.
- Duration: thời lượng tối thiểu hoặc tối đa của trace/span theo chức năng truy vấn.
- Tags/attributes: điều kiện trên metadata đã được lưu và hỗ trợ tìm kiếm.
- Status: trạng thái thành công/lỗi nếu query interface và backend hỗ trợ.
- Result limit: số trace tối đa muốn nhận trong một lần tìm kiếm.

Các điều kiện này thu hẹp tập ứng viên trước khi người vận hành mở chi tiết từng trace. Tuy nhiên, không phải mọi attribute được lưu trong span đều có thể dùng làm search filter. Khả năng lọc phụ thuộc index và mapping của storage backend, query service cùng phiên bản Jaeger đang chạy.

Tìm kiếm trace khác với lấy trace theo ID. Nếu đã có trace ID từ log, metric exemplar hoặc ticket, truy vấn trực tiếp theo ID thường tránh được bước tìm kiếm trên một tập trace lớn.

## 2. Thu hẹp time range trước tiên

Time range thường là bộ lọc có tác động lớn nhất đến lượng dữ liệu cần xét. Khoảng tìm kiếm vài phút quanh thời điểm lỗi thường rẻ hơn nhiều so với truy vấn cả ngày hoặc nhiều tuần.

Một quy trình thực tế:

1. Lấy timestamp từ alert, log hoặc dashboard.
2. Bắt đầu với cửa sổ ngắn quanh thời điểm đó, ví dụ 5–15 phút.
3. Nếu không có trace, mở rộng sang 30 phút hoặc 1 giờ.
4. Chỉ mở rộng nhiều giờ/ngày khi có lý do điều tra rõ ràng.
5. Kiểm tra timezone và clock skew giữa hệ thống phát sinh sự kiện, Collector và storage.

Nên dùng UTC hoặc một quy ước timezone thống nhất khi so sánh timestamp giữa log, metrics và trace. Nếu dashboard hiển thị local time nhưng query API nhận Unix timestamp, hãy chuyển đổi rõ ràng để tránh tìm nhầm cửa sổ.

Khoảng thời gian quá hẹp cũng có thể bỏ sót trace nếu đồng hồ các node lệch nhau hoặc timestamp được ghi ở một service khác với thời điểm alert. Khi không tìm thấy kết quả, nới cửa sổ một cách có kiểm soát thay vì ngay lập tức bỏ toàn bộ các filter khác.

## 3. Chọn service trước khi chọn operation

Service là một điều kiện quan trọng để tránh tìm trên toàn bộ hệ thống. Nếu alert chỉ ra checkout-api, hãy bắt đầu với service đó thay vì để trống service selector.

Sau khi chọn service, chọn operation tương ứng với đường xử lý đang điều tra. Ví dụ một service có thể có các operation:

- POST /orders
- GET /orders/{id}
- payment.authorize
- inventory.reserve
- database query hoặc RPC nội bộ

Tên operation phụ thuộc instrumentation và semantic conventions. Một số service có thể đặt tên route theo template; service khác có thể dùng tên method hoặc tên RPC. Hãy chọn đúng operation được Jaeger liệt kê trong phạm vi service thay vì đoán chuỗi tên.

Nếu operation không xuất hiện, thử tìm chỉ với service và time range trước. Operation có thể khác giữa phiên bản ứng dụng, span kind hoặc instrumentation library.

## 4. Dùng tags/attributes có chọn lọc

Tags và attributes giúp phân biệt trace theo trạng thái HTTP, error type, vùng triển khai hoặc một điều kiện nghiệp vụ. Một số ví dụ hữu ích:

| Nhóm | Ví dụ attribute | Mục đích |
|---|---|---|
| HTTP | http.request.method, http.response.status_code, http.route | Lọc request theo method, status hoặc route |
| RPC | rpc.system, rpc.service, rpc.method | Xác định lời gọi RPC |
| Database | db.system, db.operation.name | Tìm trace có thao tác database liên quan |
| Service/resource | service.name, service.version, deployment.environment.name | Phân biệt service, release và môi trường |
| Lỗi | error.type hoặc status/error fields theo instrumentation | Thu hẹp trace có lỗi |
| Hạ tầng | cloud.region, k8s.namespace.name | Phân biệt vùng hoặc namespace nếu được ghi |

Tên attribute có thể thay đổi theo phiên bản OpenTelemetry semantic conventions và instrumentation. Cần kiểm tra dữ liệu thực tế trong span trước khi tạo filter.

Chỉ thêm những điều kiện giúp trả lời câu hỏi điều tra. Một truy vấn có quá nhiều filter có thể không trả kết quả vì một attribute không tồn tại, khác kiểu dữ liệu hoặc được ghi dưới tên khác. Khi không tìm thấy trace, bỏ từng filter một để xác định điều kiện nào loại toàn bộ kết quả.

## 5. Phân biệt attribute được lưu với attribute được index

Một span có thể chứa nhiều attributes, nhưng storage backend không nhất thiết index tất cả chúng để tìm kiếm. Có ba tình huống:

- Attribute được lưu và index: có thể dùng trực tiếp làm điều kiện tìm kiếm nếu Query service hỗ trợ.
- Attribute được lưu nhưng không index: có thể nhìn thấy khi mở trace, nhưng tìm kiếm theo attribute đó có thể chậm hoặc không được hỗ trợ.
- Attribute không được ghi: không thể dùng làm filter vì dữ liệu không tồn tại trong storage.

Với OpenSearch/Elasticsearch, khả năng search phụ thuộc mapping và index template của Jaeger storage schema. Với backend khác, cơ chế index và điều kiện hỗ trợ cũng khác. Không nên giả định mọi key/value hiển thị trong span detail đều có thể truy vấn hiệu quả.

Nếu một filter không hoạt động, kiểm tra lần lượt: span có attribute đó không, key có đúng tên không, kiểu dữ liệu có khớp không, backend có index field không và Query API có hỗ trợ điều kiện tương ứng không.

## 6. Dùng duration filter để tìm trace bất thường

Duration filter giúp tập trung vào trace chậm hoặc trace ngắn bất thường. Ví dụ, nếu checkout-api thường hoàn tất trong 200 ms nhưng alert báo p95 tăng lên 2 giây, có thể tìm trace với duration tối thiểu khoảng 1 giây trong cửa sổ xảy ra sự cố.

Duration có thể được biểu diễn bằng đơn vị thời gian trong UI hoặc request API. Cần xác minh đơn vị và semantics của phiên bản đang dùng: một số chức năng lọc theo duration của trace, một số có thể áp dụng trên span hoặc operation tùy query model.

Không đặt min duration quá cao chỉ vì muốn có ít kết quả. Làm vậy có thể bỏ qua các trace chứa lỗi nhanh hoặc một downstream call ngắn nhưng gây tác động lớn. Nên kết hợp duration với service, operation, status và time range.

## 7. Giới hạn số lượng kết quả

Result limit đặt giới hạn số trace mà một lần tìm kiếm có thể trả về. Giới hạn hợp lý giúp:

- Giảm kích thước response.
- Giảm bộ nhớ cần dùng ở Query service và client.
- Giảm thời gian serialize và truyền dữ liệu.
- Giúp UI hiển thị nhanh hơn.
- Hạn chế truy vấn vô tình tải hàng nghìn trace không cần thiết.

Một limit nhỏ phù hợp khi tìm một số trace đại diện cho sự cố. Nếu mục tiêu là phân tích phân phối hoặc thống kê tổng thể, nên dùng metrics hoặc công cụ phân tích phù hợp thay vì tải tất cả trace vào trình duyệt.

Limit không nhất thiết là pagination. Tùy API, nó có thể chỉ trả về tối đa N trace và không cung cấp continuation token. Nếu cần duyệt hết kết quả, kiểm tra API có pagination hay không; nếu không, chia time range thành các cửa sổ nhỏ hơn và tránh giả định có thể lấy trang tiếp theo bằng cách tăng offset tùy ý.

## 8. Hiểu tác động của result limit đến kết quả điều tra

Giới hạn kết quả là giới hạn hiển thị/trả về, không phải phép tính thống kê toàn bộ dữ liệu. Nếu query chỉ trả 100 trace đầu tiên, không thể kết luận tổng số trace khớp điều kiện là 100.

Một số hệ quả:

- Trace trả về có thể được sắp xếp theo thời gian hoặc quy tắc backend; cần xác minh trước khi kết luận trace nào mới nhất.
- Một số trace hiếm hoặc có lỗi có thể không nằm trong tập kết quả bị giới hạn.
- Tăng limit làm tăng payload và chi phí xử lý.
- Giảm limit có thể làm UI nhanh hơn nhưng làm giảm độ bao phủ điều tra.
- Limit của UI, Query service và storage backend có thể là các giới hạn khác nhau.

Nếu đang tìm một trace lỗi cụ thể, thêm filter status/error hoặc tag đã index thường hữu ích hơn việc chỉ tăng limit. Nếu đang so sánh mẫu, chọn một số trace đại diện theo nhiều điều kiện và ghi rõ rằng đây là sample để phân tích.

## 9. Kết hợp filter theo thứ tự có chủ đích

Một thứ tự tìm kiếm hiệu quả thường là:

1. Time range.
2. Service.
3. Operation.
4. Status hoặc duration.
5. Tags/attributes có index.
6. Result limit.

Ví dụ điều tra checkout-api có latency tăng:

- Chọn khoảng 10 phút quanh thời điểm alert.
- Chọn service checkout-api.
- Chọn operation POST /orders.
- Thêm min duration 1 s.
- Thêm status/error filter nếu query hỗ trợ.
- Giới hạn kết quả ở mức đủ để mở các trace đại diện.

Nếu kết quả bằng 0, mở rộng time range trước; sau đó kiểm tra operation name và attribute. Đừng đồng thời bỏ tất cả filter vì sẽ khó biết điều kiện nào gây ra kết quả rỗng.

## 10. Ví dụ truy vấn theo từng bước

Giả sử có alert p95 của payment-api tăng trong khoảng 14:05–14:15 UTC.

**Lần 1 – phạm vi hẹp**

- Time: 14:05–14:15 UTC.
- Service: payment-api.
- Operation: POST /payments.
- Duration: tối thiểu 800 ms.
- Limit: 50 trace.

Nếu có kết quả, mở một số trace đại diện để xem span nào chiếm critical path.

**Lần 2 – mở rộng có kiểm soát**

Nếu không có kết quả:

- Mở time range thành 14:00–14:20 UTC.
- Giữ service.
- Bỏ operation nếu tên route có thể thay đổi.
- Giữ duration filter nếu mục tiêu vẫn là tìm trace chậm.

**Lần 3 – tìm lỗi nhanh**

Nếu sự cố có thể là lỗi nhanh thay vì latency:

- Bỏ min duration.
- Thêm status/error filter hoặc attribute lỗi được index.
- Giữ time range và service.
- Dùng limit nhỏ để xem trace đại diện.

Mỗi lần thay đổi chỉ nên nới một hoặc hai điều kiện. Ghi lại truy vấn nào đã tìm được trace để người khác có thể lặp lại.

## 11. Truy vấn theo trace ID khi đã có định danh

Nếu log ứng dụng chứa trace ID, không cần chạy search rộng. Dùng thao tác get trace theo ID của Query API tương ứng với Jaeger v2 release.

Trace ID phải được chuyển sang đúng định dạng mà API yêu cầu. Kiểm tra độ dài, encoding và môi trường để tránh nhầm ID giữa staging và production. Nếu trace không tìm thấy, có thể do:

- Trace chưa được ingest hoặc export thất bại.
- Sampling đã loại trace.
- Trace chưa được ghi vào backend hoặc chưa searchable.
- Retention đã xóa trace.
- Query service đang trỏ đến storage/tenant khác.
- Trace ID được lấy từ log đã bị truncate hoặc biến đổi.

Truy vấn theo ID giảm chi phí search, nhưng không bỏ qua authorization và tenant scope nếu deployment có multi-tenancy.

## 12. Time range, retention và độ trễ ingest

Tìm kiếm chỉ có thể trả dữ liệu đã được lưu và còn trong retention. Nếu trace vừa được gửi, có thể cần chờ batch/export và refresh/index visibility trước khi search thấy kết quả. Ngược lại, trace quá cũ có thể đã bị storage lifecycle xóa.

Khi điều tra, phân biệt ba mốc:

- Event time: thời điểm span xảy ra.
- Ingest/write time: thời điểm Jaeger hoặc backend nhận và ghi span.
- Search visibility time: thời điểm document có thể được truy vấn.

Nếu search không thấy trace ngay sau request, kiểm tra exporter queue, storage write errors và refresh delay trước khi kết luận instrumentation không phát trace.

Nếu truy vấn thời gian cũ không có kết quả, kiểm tra retention policy của storage backend và khoảng dữ liệu thực tế còn lưu. Không mở rộng time range vượt quá retention rồi kỳ vọng dữ liệu đã bị xóa sẽ xuất hiện.

## 13. Giảm chi phí truy vấn ở storage backend

Query service thường chuyển điều kiện tìm kiếm thành truy vấn backend. Chi phí phụ thuộc cách backend lưu và index trace:

- Time range rộng có thể đọc nhiều index hoặc shard.
- Service/operation filter hữu ích nếu backend có index tương ứng.
- Tag filter trên field không được index có thể tốn kém hoặc không được hỗ trợ.
- Result limit giảm payload nhưng không nhất thiết giảm toàn bộ chi phí tìm kiếm nếu backend vẫn phải xét nhiều document.
- Sort và aggregation có thể tốn tài nguyên tùy query plan.
- Concurrent searches lớn có thể gây áp lực lên thread pool, heap, disk và network.

Với OpenSearch/Elasticsearch, theo dõi search latency, rejected requests, shard health, heap pressure và query thread pools. Với backend khác, dùng metrics tương ứng để xác định read amplification, query queue và storage latency.

Không khắc phục query chậm bằng cách chỉ tăng timeout. Trước tiên hãy giảm phạm vi, kiểm tra index/mapping, giới hạn concurrency và xem storage có đang quá tải hay không.

## 14. Tránh filter có cardinality hoặc giá trị không ổn định

Một số attributes có giá trị thay đổi theo từng request như user ID, order ID, session ID hoặc URL đầy đủ. Chúng có thể hữu ích để điều tra một trường hợp cụ thể nhưng không phải lúc nào cũng được index hoặc phù hợp làm dimension phổ biến.

Nguyên tắc:

- Dùng http.route template thay vì URL có ID động khi có thể.
- Chỉ index attributes có nhu cầu truy vấn rõ ràng.
- Không thêm mọi attribute vào mapping vì chi phí index và storage tăng.
- Tránh tạo filter dựa trên giá trị không chuẩn hóa.
- Giữ kiểu dữ liệu ổn định giữa các service/version.
- Bảo vệ dữ liệu cá nhân và bí mật khỏi trace attributes.

Nếu một filter cụ thể không được hỗ trợ, có thể tìm trace theo service/time rồi mở chi tiết để kiểm tra attribute; hoặc dùng log/metrics để xác định trace ID trước.

## 15. Giới hạn concurrency và deadline

Query service có thể bị quá tải nếu nhiều người dùng chạy truy vấn rộng cùng lúc. Cần kiểm soát concurrency ở gateway/client và đặt deadline hợp lý.

- Dùng giới hạn request đồng thời theo người dùng hoặc tenant nếu cần.
- Đặt timeout phù hợp với phạm vi query.
- Hủy truy vấn khi client không còn cần kết quả.
- Retry có backoff cho lỗi tạm thời; không retry liên tục truy vấn nặng.
- Giới hạn response size và số trace trả về.
- Tách dashboard query thường xuyên khỏi truy vấn điều tra chuyên sâu nếu workload khác nhau.

Nếu query timeout, thử time range ngắn hơn và ít filters hơn nhưng vẫn giữ điều kiện quan trọng. Kiểm tra Query service logs và storage metrics để phân biệt client deadline, server timeout và backend timeout.

## 16. Quy trình tìm kiếm có thể lặp lại

Một runbook ngắn giúp nhiều người điều tra cùng một sự cố theo cách nhất quán:

1. Ghi incident ID và timestamp chuẩn UTC.
2. Chọn time range ban đầu.
3. Chọn service và operation nếu đã biết.
4. Chọn duration/status/tag filters có ý nghĩa.
5. Đặt result limit đủ nhỏ để duyệt.
6. Ghi lại điều kiện tìm kiếm và số kết quả trả về.
7. Mở trace đại diện và lưu trace ID vào incident record.
8. Nếu không có kết quả, mở rộng từng điều kiện một.
9. Nếu có trace ID, dùng get-by-ID thay vì lặp search.
10. Kiểm tra retention, sampling và ingest health khi kết quả thiếu.

Ghi lại cả truy vấn không có kết quả cũng có ích: nó cho biết khoảng thời gian, service và filter đã được kiểm tra. Tránh ghi trace payload nhạy cảm vào ticket; dùng trace ID và quyền truy cập có kiểm soát.

## 17. Chẩn đoán khi tìm kiếm chậm hoặc trả kết quả rỗng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Search rất chậm với time range lớn | Backend phải xét nhiều dữ liệu/index | Thu hẹp thời gian, chọn service và operation |
| Filter tag không trả kết quả | Attribute không được ghi/index hoặc sai kiểu | Mở trace mẫu, kiểm tra key/value và mapping |
| Search trả quá nhiều trace | Thiếu service/operation filter hoặc limit quá cao | Thêm filter và giảm result limit |
| Search trả 0 trace ngay sau ingest | Export/batch/refresh chưa hoàn tất | Kiểm tra queue, storage write và refresh delay |
| Trace cũ không tìm thấy | Retention đã xóa dữ liệu | Kiểm tra lifecycle và thời gian lưu |
| Operation không có trong selector | Sai service hoặc tên operation khác instrumentation | Tìm theo service/time trước rồi kiểm tra span names |
| Kết quả không bao gồm trace lỗi | Result cap hoặc filter không phù hợp | Dùng error/status filter được hỗ trợ, chia time range |
| Query timeout khi nhiều người dùng | Concurrency hoặc storage overload | Giới hạn đồng thời, kiểm tra backend và deadline |
| Kết quả khác nhau giữa UI và API | Khác timezone, filter, default limit hoặc API version | So sánh request thực tế và semantics cùng release |
| Tìm theo ID nhưng không có trace | Sai ID, sampling, ingest failure, tenant/storage khác | Kiểm tra log, trace ID, authorization và ingest pipeline |

## 18. Thực hành tốt

- Bắt đầu với time range nhỏ quanh timestamp của sự cố.
- Chọn service trước, sau đó operation phù hợp.
- Thêm duration, status và tags chỉ khi có mục tiêu cụ thể.
- Xác minh attribute tồn tại và được backend hỗ trợ index trước khi phụ thuộc vào filter.
- Đặt result limit vừa đủ để xem trace đại diện; không xem limit là pagination.
- Dùng get-by-trace-ID khi đã có ID từ log hoặc exemplar.
- Mở rộng từng điều kiện một khi kết quả rỗng.
- Chuẩn hóa UTC và tính đến clock skew, ingest delay, refresh delay.
- Theo dõi storage search latency, rejected requests và shard/heap health.
- Giới hạn concurrency, response size và query deadline.
- Không index tùy tiện mọi attribute hoặc dữ liệu có cardinality cao.
- Bảo vệ tenant scope và authorization trong mọi search/get operation.
- Ghi lại query criteria và trace ID để người khác có thể lặp lại điều tra.
- Xác minh default limit, pagination và filter semantics theo Jaeger v2 release cùng storage backend thực tế.

## 19. Tóm tắt

Tìm kiếm trace hiệu quả bắt đầu bằng time range ngắn, service và operation cụ thể, sau đó thêm duration, status hoặc attributes có thể tìm kiếm. Result limit giúp giới hạn response và tải cho Query service/client, nhưng không tự bảo đảm pagination hoặc cho biết tổng số trace khớp điều kiện. Nếu đã có trace ID, truy vấn trực tiếp theo ID thường phù hợp hơn search rộng.

Khả năng lọc và chi phí thực tế phụ thuộc Query API, index/mapping và storage backend. Hãy phân biệt event time, ingest time và search visibility; kiểm tra sampling, retention, queue và refresh khi không thấy trace. Thu hẹp truy vấn, giới hạn concurrency và chỉ index attributes có giá trị giúp Jaeger v2 phục vụ điều tra nhanh hơn mà không tạo tải không cần thiết lên trace storage.
