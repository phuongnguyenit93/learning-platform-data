# Chọn và lưu trace vào archive để phục vụ điều tra dài hạn

Trace trong Jaeger thường được giữ ở kho chính trong một khoảng thời gian phù hợp với truy vấn hằng ngày. Khi một sự cố nghiêm trọng được phát hiện sau vài ngày, trace liên quan có thể đã gần hết retention hoặc sắp bị backend xóa. Archive cho phép nhóm vận hành chọn những trace có giá trị điều tra và lưu chúng vào vùng lưu trữ riêng để có thể tra cứu lâu hơn theo chính sách của tổ chức.

Trong Jaeger v2, ứng dụng gửi trace qua OpenTelemetry/OTLP; pipeline tiếp nhận và xử lý span trước khi ghi vào primary trace storage. Archive là một quy trình lưu trữ có chủ đích, phụ thuộc khả năng của Jaeger Query, storage extension và backend trong bản dựng đang triển khai. Không nên giả định rằng cấu hình thêm một archive backend sẽ tự động chuyển mọi trace cũ sang đó. Cần xác định trace nào đáng lưu, thao tác archive được môi trường hỗ trợ, cách xác minh bản lưu và cách truy vấn lại khi cần.

## 1. Archive giải quyết vấn đề gì?

Primary trace storage phục vụ truy vấn thường xuyên: tìm trace theo service, operation, thời gian, tag hoặc trace ID. Để kiểm soát dung lượng và chi phí, backend thường có retention giới hạn. Khi hết hạn, trace có thể bị xóa theo lifecycle policy.

Archive phục vụ một mục tiêu khác: giữ lại một số trace có giá trị sau khi chúng không còn nằm trong cửa sổ lưu trữ thông thường. Ví dụ:

- Trace đại diện cho một sự cố production có ảnh hưởng lớn.
- Trace thể hiện một lỗi hiếm, khó tái hiện hoặc chỉ xảy ra trong điều kiện tải đặc biệt.
- Trace của một giao dịch nghiệp vụ quan trọng cần được xem lại trong quá trình hậu kiểm.
- Trace dùng làm bằng chứng kỹ thuật trong phân tích sau sự cố.
- Trace trước và sau một thay đổi kiến trúc để so sánh hành vi dài hạn.

Archive không thay thế primary storage. Primary store vẫn phục vụ điều tra trace mới; archive giữ các trace được lựa chọn theo quy trình riêng. Archive cũng không đồng nghĩa với backup: archive là lưu trữ có chọn lọc để tra cứu, còn backup phục vụ khôi phục khi dữ liệu hoặc backend bị hỏng, xóa nhầm hay mất khả dụng.

## 2. Phân biệt archive, retention và backup

| Khái niệm | Phạm vi dữ liệu | Mục tiêu | Cách vận hành |
|---|---|---|---|
| Primary retention | Trace được ingest vào kho chính | Giữ dữ liệu gần đây để truy vấn nhanh | Backend tự xóa dữ liệu quá hạn theo retention/lifecycle |
| Archive | Trace được chọn và lưu riêng | Giữ bằng chứng hoặc mẫu điều tra dài hạn | Người dùng hoặc workflow archive đưa trace vào kho archive |
| Backup/snapshot | Bản sao dữ liệu backend theo phạm vi backup | Phục hồi sau sự cố hoặc thao tác phá hủy | Lịch backup, kiểm tra tính toàn vẹn và quy trình restore |

Không nên xem archive là một tầng cold storage tự động. Một backend có thể hỗ trợ lifecycle tiering ở mức storage, nhưng đó là cơ chế của backend và cần cấu hình riêng. Chức năng archive của Jaeger thường liên quan đến việc lưu một trace cụ thể vào archive storage qua giao diện hoặc API mà deployment hỗ trợ.

Cũng không nên giả định thao tác archive sẽ xóa trace khỏi primary store. Trong nhiều quy trình, archive tạo một bản lưu riêng; trace gốc vẫn tồn tại cho đến khi retention của primary store xóa nó. Hãy xác minh semantics của phiên bản và backend đang dùng trước khi thiết kế dung lượng hoặc quy trình xóa.

## 3. Chọn trace nào để archive?

Không phải mọi trace đều cần lưu dài hạn. Archive toàn bộ trace sẽ làm chi phí tăng nhanh và khiến kho lưu trữ dài hạn trở thành bản sao thứ hai của primary store. Nên có tiêu chí chọn dựa trên giá trị điều tra.

| Tiêu chí | Ví dụ | Lý do archive |
|---|---|---|
| Sự cố nghiêm trọng | Trace có lỗi xuyên nhiều service trong incident lớn | Bảo tồn đường đi và span liên quan để hậu kiểm |
| Lỗi hiếm | Timeout chỉ xuất hiện dưới một điều kiện tải | Khó tái hiện sau khi sự cố kết thúc |
| Latency bất thường | Trace có critical path khác thường | Phân tích bottleneck và so sánh với trace bình thường |
| Giao dịch quan trọng | Một luồng nghiệp vụ có trạng thái bất thường | Hỗ trợ điều tra theo mã case nội bộ |
| Thay đổi trước/sau release | Trace mẫu của phiên bản cũ và mới | So sánh hành vi sau triển khai |
| Điều tra bảo mật | Trace liên quan đến hành vi đáng ngờ | Bảo tồn bằng chứng kỹ thuật theo quy trình được phê duyệt |

Một trace có duration cao không tự động đáng archive. Cần xem nó có đại diện cho một vấn đề cần điều tra dài hạn hay chỉ là request bất thường đơn lẻ không có giá trị bổ sung. Ngược lại, một trace không có status ERROR vẫn có thể quan trọng nếu nó minh họa một đường đi nghiệp vụ hiếm hoặc hành vi trước/sau thay đổi.

Nên định nghĩa người có quyền archive, tiêu chí duyệt, thời hạn giữ và lý do bắt buộc. Với sự cố lớn, có thể lưu một nhóm trace đại diện gồm trace lỗi, trace chậm và trace thành công tương ứng để có mẫu so sánh.

## 4. Kiểm tra trace trước khi archive

Trước khi lưu, hãy mở trace trong Jaeger và xác nhận nó có đủ thông tin cần thiết. Một trace được lưu dài hạn nhưng thiếu span quan trọng sẽ không giúp ích nhiều khi điều tra lại.

Checklist nội dung:

- Trace ID đúng với incident hoặc case cần lưu.
- Có root span và các span downstream quan trọng.
- `service.name`, `service.version` và environment xác định được nguồn phát sinh.
- Parent span ID và span links thể hiện quan hệ mong đợi.
- Timestamps và duration hợp lý; lưu ý clock skew giữa các host.
- Status, attributes và events có đủ bằng chứng kỹ thuật.
- Không có dữ liệu nhạy cảm vượt chính sách được lưu vào trace.
- Sampling hoặc filter không làm trace thiếu phần quan trọng.

Nếu trace chỉ có một phần span vì sampling, exporter drop hoặc instrumentation chưa đầy đủ, hãy ghi rõ giới hạn đó trong metadata của case. Không nên mô tả một trace thiếu span là toàn bộ hành trình request. Nếu cần lưu nhiều trace liên quan, archive từng trace ID hoặc dùng workflow nhóm theo cách mà nền tảng hỗ trợ; không giả định archive một trace sẽ tự lưu tất cả trace có liên quan.

## 5. Quy trình archive từ phát hiện đến xác minh

Một workflow có kiểm soát có thể gồm các bước:

1. **Phát hiện:** dashboard/alert hoặc quá trình điều tra xác định một trace có giá trị.
2. **Chọn:** lọc trace theo service, operation, thời gian, status hoặc trace ID.
3. **Kiểm tra:** mở trace, xác nhận span, attributes, events và phạm vi dữ liệu.
4. **Ghi lý do:** gắn trace với incident/case ID và lý do lưu theo quy trình quản lý hồ sơ của tổ chức.
5. **Archive:** dùng thao tác archive trên Jaeger UI hoặc API nếu bản dựng và storage backend hỗ trợ.
6. **Xác minh:** truy vấn lại từ archive storage và so sánh trace ID, số span cùng nội dung quan trọng.
7. **Theo dõi retention:** ghi nhận thời hạn giữ, chủ sở hữu và thời điểm cần xem xét/xóa.
8. **Đóng hồ sơ:** lưu thông tin tham chiếu để nhóm khác tìm lại trace khi cần.

Không được coi thông báo thao tác thành công là bằng chứng duy nhất. Hãy truy vấn lại trace từ đường đọc archive, xác nhận trace ID và kiểm tra các span chính. Nếu archive operation chạy bất đồng bộ, cần chờ trạng thái hoàn tất theo cơ chế của hệ thống rồi mới đánh dấu case đã lưu.

## 6. Thành phần Jaeger v2 liên quan đến archive

Jaeger v2 sử dụng kiến trúc dựa trên OpenTelemetry Collector. Luồng ghi trace chính thường gồm receiver, processors và storage exporter. Query service đọc trace từ primary storage. Archive storage, nếu được hỗ trợ và cấu hình, là backend riêng mà Query/API dùng cho thao tác archive và truy vấn trace đã lưu.

Các vai trò cần phân biệt:

- **Receiver:** tiếp nhận OTLP từ ứng dụng hoặc Collector upstream.
- **Processors:** batch, filter, sampling hoặc chuẩn hóa dữ liệu trước khi ghi.
- **Storage exporter:** ghi trace mới vào primary trace backend.
- **Storage extension/backend:** cung cấp kết nối tới backend trace và archive mà bản dựng hỗ trợ.
- **Query/API:** tìm trace trong primary store và cung cấp chức năng archive/retrieval nếu được bật.

Không nên giả định archive được cấu hình bằng cách thêm một tên backend tùy ý vào bất kỳ YAML nào. Cấu trúc extension, cách khai báo archive backend và khả năng của API phụ thuộc phiên bản Jaeger v2 distribution. Hãy dùng schema và ví dụ cấu hình của đúng bản dựng; xác minh binary có component cần thiết và Query service đang trỏ đến archive backend mong muốn.

Mô hình khái niệm:

    Ứng dụng --OTLP--> Jaeger v2 receiver
                           |
                       processors
                           |
                    storage exporter
                           |
                           v
                    Primary trace store
                           |
                      Jaeger Query
                           |
                 Archive operation/API
                           |
                           v
                     Archive store
                           |
                 Archive retrieval/query

Sơ đồ mô tả vai trò logic, không cam kết một endpoint hoặc tên component cụ thể có trong mọi phiên bản. Trước khi triển khai, cần kiểm tra khả năng archive của Jaeger UI/API và backend thực tế.

## 7. Archive qua giao diện hoặc API

Nếu deployment cung cấp thao tác archive trong Jaeger UI, người vận hành thường chọn trace đang xem và thực hiện chức năng lưu archive. Nếu dùng API, workflow cần gọi đúng API được phiên bản Jaeger triển khai hỗ trợ, với quyền truy cập phù hợp.

Một quy trình tích hợp API nên có các bước logic:

- Nhận trace ID đã được chọn và xác minh thuộc đúng môi trường.
- Kiểm tra trace còn truy vấn được trong primary storage.
- Gửi yêu cầu archive theo contract API của phiên bản.
- Xử lý lỗi xác thực, trace không tồn tại, backend không khả dụng hoặc request timeout.
- Kiểm tra kết quả archive và truy vấn lại từ archive storage.
- Ghi lại trạng thái, thời gian, actor và case ID ở hệ thống quản lý sự cố.

Không nên tự tạo endpoint theo suy đoán hoặc hard-code một API từ phiên bản Jaeger khác. Đọc tài liệu API/route của Jaeger v2 distribution đang chạy, kiểm tra authentication và response semantics. Nếu UI/API không có archive support, cần chọn workflow lưu trữ khác đã được kiểm thử; không được gọi một thao tác copy dữ liệu tùy ý là archive của Jaeger.

## 8. Metadata đi kèm trace archive

Trace ID đủ để nhận diện dữ liệu, nhưng thường không đủ để hiểu vì sao trace được lưu. Nên quản lý metadata hồ sơ bên ngoài trace nếu archive backend không hỗ trợ metadata tùy chỉnh.

Một manifest nội bộ có thể gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| case_id | INC-2026-0412 | Liên kết với incident |
| trace_id | Trace ID của Jaeger | Tìm trace |
| service | checkout-api | Xác định service liên quan |
| environment | production | Phân biệt môi trường |
| reason | payment timeout sau release | Giải thích lý do lưu |
| archived_by | nhóm vận hành | Trách nhiệm thao tác |
| archived_at | thời điểm UTC | Theo dõi vòng đời |
| retention_until | ngày hết hạn | Thực thi chính sách giữ |
| completeness | full/partial/unknown | Ghi rõ mức đầy đủ của trace |

Đây là ví dụ metadata quản lý hồ sơ, không phải schema mặc định của Jaeger. Không đưa thông tin bí mật, access token hoặc dữ liệu cá nhân vào manifest. Nếu cần liên kết đến ticket/incident, chỉ lưu mã tham chiếu và dùng hệ thống quản lý hồ sơ có kiểm soát quyền.

## 9. Xác minh trace sau khi archive

Sau khi archive, cần xác nhận bản lưu có thể truy vấn và còn nguyên nội dung cần thiết. Các bước xác minh:

1. Lấy trace ID từ hồ sơ archive.
2. Truy vấn trace bằng chức năng archive retrieval của deployment.
3. Xác nhận trace được trả về từ archive backend, không nhầm với bản còn nằm trong primary store.
4. So sánh số span và tập span ID với dữ liệu trước khi archive nếu có thể.
5. Kiểm tra parent span ID, links, timestamps, duration, status, attributes và events.
6. Xác nhận resource attributes như service/version/environment còn được giữ.
7. Ghi kết quả kiểm tra và thời điểm xác minh.

Nếu archive backend chuyển đổi hoặc serialize dữ liệu theo cách riêng, hãy kiểm tra những trường quan trọng sau khi đọc lại. Một trace tìm thấy theo ID nhưng mất events hoặc attributes quan trọng vẫn có thể không đáp ứng mục tiêu điều tra.

Nếu primary store vẫn chứa trace, cần xác định truy vấn đã đọc từ kho nào. Thử nghiệm trong môi trường staging bằng một trace riêng, xác minh archive retrieval sau khi xóa bản primary theo quy trình thử nghiệm, nếu semantics và chính sách cho phép. Không xóa trace production chỉ để chứng minh archive hoạt động.

## 10. Retention và vòng đời của archive

Archive thường có thời hạn giữ dài hơn primary store, nhưng không nên giữ vô hạn nếu không có yêu cầu rõ ràng. Chính sách cần xác định:

- Loại incident hoặc trace nào đủ điều kiện archive.
- Ai phê duyệt và ai thực hiện.
- Thời hạn giữ theo mức độ quan trọng.
- Cách gia hạn khi incident còn mở.
- Cách xóa an toàn khi hết hạn.
- Cách xử lý yêu cầu legal hold hoặc bảo tồn đặc biệt nếu tổ chức có quy trình đó.
- Cách kiểm tra trace không bị xóa khỏi archive trước thời hạn.

Ví dụ chính sách:

| Phân loại | Ví dụ | Thời hạn minh họa |
|---|---|---:|
| Trace sự cố thông thường | Lỗi đã khắc phục, cần hậu kiểm ngắn hạn | 30 ngày |
| Sự cố nghiêm trọng | Ảnh hưởng nhiều service hoặc khách hàng | 90 ngày |
| Trace phục vụ phân tích release | Mẫu trước/sau thay đổi lớn | 60 ngày |
| Trace đặc biệt theo yêu cầu nội bộ | Case được phê duyệt riêng | Theo quyết định của chủ sở hữu |

Các mốc trên chỉ là ví dụ, không phải mặc định Jaeger hoặc yêu cầu pháp lý. Tổ chức cần áp dụng chính sách retention và xóa dữ liệu phù hợp quy định nội bộ.

## 11. Dung lượng và chi phí archive

Chi phí archive phụ thuộc số trace được chọn, kích thước span, thời gian giữ, replication, compression và backend. Nếu trace trung bình có nhiều attributes/events hoặc chứa nhiều span, dung lượng archive sẽ lớn hơn trace đơn giản.

Ước lượng ban đầu:

    archive_bytes
      ≈ archived_trace_count
        × average_trace_size_bytes
        × replication_or_storage_factor

Nên đo average trace size từ backend thực tế. Không lấy số span trung bình rồi bỏ qua attributes/events, index hoặc metadata. Nếu archive backend có chi phí đọc cao hơn primary, cần tính cả số lần truy vấn dự kiến và thời gian phục hồi.

Các cách kiểm soát chi phí:

- Chỉ archive trace có giá trị điều tra.
- Tránh lưu nhiều bản sao của cùng trace nếu không có lý do.
- Dùng compression hoặc storage class phù hợp nếu backend hỗ trợ.
- Tách retention theo phân loại incident.
- Theo dõi dung lượng, số trace, tốc độ archive và lỗi archive.
- Định kỳ rà soát trace hết hạn và thực thi xóa theo chính sách.

## 12. Bảo mật và quyền truy cập

Trace có thể chứa URL, database statement, exception, user metadata và attributes nghiệp vụ. Archive thường giữ dữ liệu lâu hơn nên hậu quả của việc truy cập trái phép có thể kéo dài hơn.

Các biện pháp cần áp dụng:

- Chỉ cho phép nhóm hoặc service account được ủy quyền thực hiện archive.
- Tách quyền đọc archive, ghi archive và xóa archive nếu backend hỗ trợ.
- Dùng TLS/mTLS giữa Query service và storage backend khi có hỗ trợ.
- Quản lý credentials qua secret manager hoặc cơ chế secret của nền tảng.
- Hạn chế attributes nhạy cảm trước khi trace được ghi vào storage.
- Audit thao tác archive/retrieve/delete theo khả năng hệ thống.
- Bảo vệ manifest và mã incident liên kết.
- Áp dụng retention và xóa dữ liệu đồng nhất cho cả primary và archive.

Archive không phải nơi để lưu dữ liệu nhạy cảm ngoài chính sách chỉ vì nó ít được truy cập. Hãy xử lý/redact dữ liệu trước khi ingest và xác định quyền truy vấn theo vai trò.

## 13. Chẩn đoán khi archive không hoạt động

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không thấy thao tác archive trong UI | Tính năng không được bật hoặc bản dựng không hỗ trợ | Kiểm tra phiên bản Jaeger, Query config và capability |
| API archive trả lỗi | Sai route/contract, thiếu quyền hoặc backend lỗi | Đọc API docs đúng phiên bản, auth và Query logs |
| Archive request thành công nhưng không tìm thấy trace | Backend chưa ghi xong, query đang trỏ sai archive store | Kiểm tra operation status, storage health và đường truy vấn archive |
| Trace archive thiếu span | Trace nguồn đã thiếu span hoặc quá trình lưu/đọc không giữ đủ dữ liệu | So sánh span ID và metadata trước/sau archive |
| Trace còn ở primary nhưng archive không có | Chưa thực hiện archive hoặc thao tác thất bại | Xác nhận workflow và kết quả từ archive API/UI |
| Archive storage tăng dung lượng bất thường | Archive quá rộng hoặc trùng lặp trace | Kiểm tra selection policy, duplicate IDs và retention |
| Trace hết hạn trước khi archive | Workflow archive chạy quá muộn hoặc không có cảnh báo | Tạo quy trình chọn/lưu sớm và cảnh báo gần retention deadline |
| Người dùng không truy vấn được archive | Thiếu quyền hoặc Query service không cấu hình archive backend | Kiểm tra RBAC, credentials và query configuration |

Quy trình điều tra:

1. Xác nhận trace còn tồn tại trong primary store và trace ID chính xác.
2. Xác nhận Jaeger v2 deployment có archive support và backend được cấu hình.
3. Kiểm tra actor/service account có quyền archive.
4. Đọc log/response của archive operation và trạng thái backend.
5. Truy vấn lại qua archive retrieval path được hỗ trợ.
6. So sánh span count, attributes và events với trace nguồn.
7. Kiểm tra retention, lifecycle, dung lượng và quyền truy cập.

## 14. Tự động hóa archive có kiểm soát

Một số tổ chức muốn archive trace theo incident severity hoặc điều kiện vận hành. Có thể xây dựng workflow tự động, nhưng cần có tiêu chí rõ ràng và giới hạn để tránh archive quá nhiều dữ liệu.

Ví dụ logic:

    Incident được đánh dấu cần hậu kiểm
              |
       Truy vấn trace liên quan
              |
       Kiểm tra trace completeness
              |
       Kiểm tra quyền và retention
              |
       Gửi archive operation
              |
       Truy vấn lại từ archive
              |
       Ghi manifest và kết quả

Một workflow tự động cần có:

- Idempotency hoặc cơ chế tránh archive lặp.
- Retry có giới hạn và backoff.
- Xử lý trace không còn trong primary store.
- Giới hạn số trace/incident và ngân sách dung lượng.
- Audit actor, thời điểm và lý do.
- Xác minh sau archive trước khi đóng trạng thái.
- Cơ chế rollback hoặc xử lý khi archive backend không khả dụng.

Không nên archive mọi trace có status ERROR mà không có giới hạn. Một sự cố có thể tạo hàng triệu trace lỗi; cần chọn mẫu đại diện, trace có giá trị hoặc một tập được phê duyệt. Cũng không nên tự động xóa trace nguồn sau archive nếu chưa xác nhận semantics, tính toàn vẹn và chính sách retention.

## 15. Thực hành tốt

- Chọn trace theo giá trị điều tra, không archive toàn bộ dữ liệu theo mặc định.
- Xác nhận trace có đủ span và metadata quan trọng trước khi lưu.
- Gắn trace với case/incident ID trong hệ thống quản lý hồ sơ.
- Dùng đúng chức năng UI/API archive được phiên bản Jaeger v2 hỗ trợ.
- Không giả định archive tự động chuyển dữ liệu cũ hoặc xóa bản primary.
- Xác minh bằng cách truy vấn lại archive và so sánh trace ID, span ID, attributes, events.
- Đặt retention, quyền truy cập, audit và quy trình xóa riêng cho archive.
- Bảo vệ credentials, dùng TLS và kiểm soát dữ liệu nhạy cảm trong trace.
- Theo dõi archive operation failures, storage capacity và trace gần hết hạn.
- Dùng workflow tự động có giới hạn, idempotency, retry và xác minh sau thao tác.
- Kiểm tra backup/restore cho archive backend; archive không thay thế backup.
- Xác nhận capability và schema theo Jaeger v2 distribution thực tế trước khi cấu hình.

## 16. Tóm tắt

Archive cho phép chọn và lưu những trace có giá trị điều tra dài hạn ngoài vòng retention thông thường của primary trace storage. Nên ưu tiên trace của sự cố nghiêm trọng, lỗi hiếm, latency bất thường hoặc giao dịch quan trọng; kiểm tra tính đầy đủ và dữ liệu nhạy cảm trước khi lưu. Archive khác primary retention và backup: đây là quy trình lưu trace có chọn lọc, không mặc định tự động chuyển mọi trace cũ sang cold storage.

Trong Jaeger v2, khả năng archive phụ thuộc Query/API, storage extension và backend của bản dựng đang chạy. Hãy thực hiện archive qua chức năng được hỗ trợ, xác minh bằng cách truy vấn lại trace từ archive, so sánh span và metadata, rồi quản lý retention, quyền truy cập và audit. Một workflow archive tốt giữ được bằng chứng cần thiết để điều tra sau sự cố mà vẫn kiểm soát chi phí và vòng đời dữ liệu.
