# Ảnh hưởng của sampling, retention và quyền truy cập đến kết quả

Một lần tìm kiếm trong Jaeger có thể trả về trace, trả về một phần trace hoặc không có kết quả. Kết quả rỗng không nhất thiết có nghĩa request chưa từng chạy. Dữ liệu có thể đã bị loại bởi sampling, đã hết thời gian lưu trữ, chưa được ghi hoặc index, hay người dùng hiện tại không có quyền đọc phạm vi dữ liệu đó.

Trong Jaeger v2, ứng dụng thường gửi span qua OpenTelemetry/OTLP, pipeline ingest xử lý và ghi dữ liệu vào storage, còn Query Service đọc dữ liệu để Jaeger UI và Query API tìm kiếm. Ba yếu tố sampling, retention và quyền truy cập tác động ở những giai đoạn khác nhau:

- **Sampling** quyết định trace/span nào được giữ để tiếp tục đi vào pipeline hoặc storage.
- **Retention** quyết định dữ liệu đã lưu còn tồn tại và có thể truy vấn trong bao lâu.
- **Quyền truy cập** quyết định người dùng hoặc client nào được phép đọc dữ liệu và phạm vi dữ liệu được nhìn thấy.

Hiểu rõ ba yếu tố này giúp phân biệt trace chưa từng được lưu, trace đã bị xóa theo chính sách, và trace tồn tại nhưng không hiển thị trong phạm vi quyền hiện tại.

## 1. Kết quả tìm kiếm phản ánh dữ liệu có thể truy vấn

Jaeger UI không tìm kiếm trực tiếp trong mọi ứng dụng đang chạy. UI gửi yêu cầu đến Query Service; Query Service đọc backend storage và trả về những trace phù hợp với điều kiện tìm kiếm, dữ liệu còn được giữ và quyền truy cập của request.

Luồng tổng quát:

~~~text
Ứng dụng + OpenTelemetry SDK
        |
        | span / OTLP
        v
Sampling tại SDK (nếu có)
        |
        v
Jaeger v2 ingest pipeline
  receiver -> processors -> storage exporter
        |                       |
        | sampling/filter       v
        |                  Trace storage
        |                       |
        |                 retention / TTL
        |                       |
        +-----------------------+
                                v
Người dùng -> UI / Query API -> Query Service
                    |
                    v
            Authentication / authorization
                    |
                    v
           Kết quả trong phạm vi được phép
~~~

Sơ đồ thể hiện các điểm kiểm soát logic; vị trí xác thực có thể nằm ở ingress, API gateway, proxy hoặc lớp backend tùy cách triển khai. Sampling thường nằm ở SDK hoặc collector processor. Retention thường do storage/backend quản lý. Query Service chỉ có thể trả dữ liệu mà storage cung cấp và request được phép đọc.

Kết quả tìm kiếm vì vậy phụ thuộc đồng thời vào:

1. Trace/span có được tạo và export hay không.
2. Sampling và các processor có giữ dữ liệu hay không.
3. Exporter có ghi thành công vào đúng storage hay không.
4. Dữ liệu còn nằm trong retention và index đã sẵn sàng hay không.
5. Người dùng đang truy vấn đúng môi trường, tenant hoặc phạm vi được cấp quyền hay không.
6. Bộ lọc service, operation, time range, tags và duration có loại trace khỏi kết quả hay không.

## 2. Sampling ảnh hưởng đến trace xuất hiện trong tìm kiếm

Sampling giảm lượng dữ liệu truy vết được gửi và lưu. Khi trace bị loại trước khi đến storage, Jaeger không thể tìm thấy trace đó. Đây là hành vi theo chính sách, không nhất thiết là lỗi pipeline.

### Head sampling ở OpenTelemetry SDK

Head sampling quyết định sớm, thường khi root span được tạo. Nếu sampler không chọn trace, SDK có thể không ghi hoặc không export các span tương ứng. Khi đó:

- Trace ID có thể vẫn xuất hiện trong log ứng dụng nếu log correlation được ghi trước hoặc độc lập với quyết định export.
- Jaeger không có trace để trả về nếu không có span nào được gửi và lưu.
- Tìm theo service, operation hoặc trace ID đều không thể khôi phục dữ liệu đã bị loại ở SDK.
- Tỷ lệ trace thấy được trong Jaeger thường thấp hơn tổng số request ứng dụng xử lý.

Với parent-based sampling, quyết định của parent thường được truyền cho span con qua trace context. Điều này giúp các dịch vụ giữ tính nhất quán của trace, nhưng cũng có nghĩa một trace không được chọn ở đầu có thể không xuất hiện ở các dịch vụ phía sau.

### Tail sampling trong collector

Tail sampling trì hoãn quyết định đến khi collector đã nhận được các span của trace trong một khoảng chờ. Processor có thể ưu tiên giữ trace có status lỗi, duration cao hoặc thuộc tính phù hợp. Trace không thỏa policy sẽ không được chuyển đến storage exporter.

Nếu một trace không xuất hiện, cần kiểm tra:

- SDK có head-sample loại trace trước khi gửi hay không.
- Tail sampling processor có được bật trong pipeline không.
- Các span của cùng trace có được định tuyến đến cùng tail-sampling instance không.
- Span chứa status lỗi hoặc thuộc tính cần thiết có đến trước khi hết thời gian quyết định không.
- Policy có thực sự khớp giá trị span/resource đang được gửi không.
- Buffer hoặc giới hạn bộ nhớ có làm trace bị loại/evict không.

Tail sampling chỉ đánh giá các span đã đến processor. Nó không thể khôi phục span bị loại ở SDK, bị mất trên mạng hoặc bị filter ở một collector upstream.

### Trace đầy đủ và trace thiếu span

Sampling hoặc lỗi export có thể khiến trace chỉ còn một phần span. Ví dụ, span từ API gateway được lưu nhưng nhánh gọi payment service không xuất hiện. Nguyên nhân có thể là service phía sau dùng sampler không nhất quán, context propagation bị đứt, exporter thất bại hoặc processor lọc span.

Không nên kết luận ngay rằng dịch vụ không được gọi chỉ vì span không có trong trace. Hãy kiểm tra log của dịch vụ, trace ID ở từng chặng, sampling policy và lỗi export. Nếu downstream tạo trace ID mới do mất context, tìm theo trace ID gốc sẽ không hiển thị trace mới đó.

## 3. Retention quyết định trace còn được giữ bao lâu

Retention là khoảng thời gian storage giữ dữ liệu trước khi xóa hoặc làm dữ liệu không còn khả dụng theo chính sách. Khi trace hết retention, Query Service không thể trả trace đó dù request ban đầu đã được xử lý và span từng được ghi thành công.

Retention thường được cấu hình ở backend storage hoặc lớp quản lý dữ liệu. Cách cấu hình cụ thể phụ thuộc loại storage và cách triển khai Jaeger v2; không nên giả định mọi backend có cùng một biến hoặc cùng cách đặt TTL.

### Retention ảnh hưởng đến danh sách và kết quả ra sao?

- Trace cũ có thể không còn xuất hiện khi tìm theo trace ID.
- Service hoặc operation chỉ có dữ liệu lịch sử có thể biến mất khỏi danh mục truy vấn sau khi dữ liệu tương ứng bị xóa hoặc index được cập nhật.
- Một service vẫn đang chạy có thể không xuất hiện nếu nó chưa gửi trace trong khoảng dữ liệu còn được giữ.
- Dashboard hoặc liên kết trace lưu lâu hơn retention có thể trỏ đến trace không còn tồn tại.
- Việc tăng time range trong UI không thể vượt qua giới hạn retention của storage.

Ví dụ, storage chỉ giữ trace trong bảy ngày. Một request xảy ra mười ngày trước có thể đã hết hạn. Tìm theo trace ID, service và operation vẫn không có kết quả; đây là kết quả phù hợp với chính sách lưu trữ.

### Retention không giống time range

Time range là bộ lọc do người dùng chọn cho một truy vấn. Retention là giới hạn dữ liệu thực sự còn tồn tại trong backend.

| Khái niệm | Điều khiển bởi | Tác động |
|---|---|---|
| Time range/lookback | Người dùng hoặc client truy vấn | Chọn khoảng thời gian cần tìm trong dữ liệu hiện có |
| Retention/TTL | Storage/backend hoặc chính sách lưu trữ | Xác định dữ liệu cũ còn được giữ hay đã bị xóa |
| Index refresh/visibility | Storage và Query Service | Ảnh hưởng thời điểm dữ liệu mới có thể tìm thấy |

Nếu time range là 30 ngày nhưng retention chỉ bảy ngày, truy vấn chỉ có thể trả dữ liệu còn tồn tại trong bảy ngày gần nhất. Nếu time range chỉ một giờ, trace từ hai giờ trước sẽ không xuất hiện dù retention là 30 ngày.

### Độ trễ ingest và index

Trace vừa được export có thể chưa xuất hiện ngay trong UI do batch processor, exporter queue, storage write hoặc index refresh. Đây là độ trễ khả dụng dữ liệu, khác với retention. Nếu trace chưa xuất hiện ngay sau request, chờ khoảng thời gian phù hợp với backend rồi truy vấn lại; đồng thời kiểm tra lỗi ingest và storage.

Không nên tăng retention để xử lý lỗi index hoặc exporter. Retention giữ dữ liệu lâu hơn sau khi ghi; nó không làm trace chưa được ghi xuất hiện.

## 4. Quyền truy cập có thể giới hạn kết quả tìm kiếm

Jaeger UI và Query API là giao diện đọc dữ liệu truy vết. Trong môi trường dùng chung, quyền truy cập cần được kiểm soát để người dùng chỉ xem được trace thuộc phạm vi công việc được phép.

Jaeger có thể được triển khai sau ingress, reverse proxy, API gateway hoặc lớp xác thực của nền tảng. Backend storage cũng có thể có credential và cơ chế phân quyền riêng. Cơ chế cụ thể phụ thuộc kiến trúc; không nên mặc định mọi bản Jaeger v2 đều tự cung cấp cùng một mô hình RBAC hoặc multi-tenancy.

### Các lớp kiểm soát thường gặp

| Lớp | Vai trò | Ví dụ kiểm soát |
|---|---|---|
| UI/Ingress/API gateway | Xác thực người dùng và bảo vệ endpoint | OIDC, session, access token, allowlist |
| Authorization layer | Quyết định user/group được gọi API nào và đọc phạm vi nào | Role, group, tenant, project scope |
| Query Service | Thực hiện truy vấn theo request được chấp nhận | Giới hạn API và backend reader |
| Storage backend | Bảo vệ dữ liệu khi đọc/ghi trực tiếp | Credential, role, index/database permissions |
| Kubernetes network | Giới hạn workload nào được kết nối | NetworkPolicy, Service exposure, namespace isolation |

Đặt UI sau một cổng đăng nhập chưa chắc đã đủ nếu Query API có thể được gọi trực tiếp từ mạng khác. Bảo vệ cả các endpoint đọc dữ liệu, bao gồm danh sách service/operation và endpoint lấy trace. Đồng thời giới hạn truy cập trực tiếp vào storage.

### Kết quả khác nhau theo quyền

Tùy cách triển khai, khi user không có quyền, hệ thống có thể:

- Trả 401 Unauthorized nếu chưa xác thực hoặc token không hợp lệ.
- Trả 403 Forbidden nếu đã xác thực nhưng không được phép truy cập.
- Chỉ trả dữ liệu trong tenant/project được cấp quyền.
- Chặn request tại gateway trước khi Query Service nhận được.

Một số hệ thống multi-tenant có thể trả danh sách rỗng khi phạm vi tenant hiện tại không có dữ liệu, dù trace tồn tại ở tenant khác. Đây là hành vi của lớp tenant/access scope, không phải bằng chứng trace bị sampling hoặc hết retention.

Không có một quy tắc chung rằng mọi lỗi quyền đều trả 403. Proxy có thể trả 404, redirect đến trang đăng nhập hoặc ẩn tài nguyên để tránh tiết lộ sự tồn tại của dữ liệu. Hãy kiểm tra response status, header, gateway log và danh tính request trước khi kết luận.

## 5. Phân biệt kết quả rỗng với lỗi quyền truy cập

Khi Search không trả trace, hãy quan sát cả kết quả UI lẫn HTTP request mà UI gửi đến Query API.

| Dấu hiệu | Khả năng | Bước kiểm tra |
|---|---|---|
| API trả 200 và danh sách rỗng | Không có dữ liệu khớp trong phạm vi truy vấn; sampling, retention, filter hoặc tenant scope | Nới bộ lọc, kiểm tra trace ID, retention và tenant |
| API trả 401 | Thiếu hoặc hết hạn xác thực | Đăng nhập lại, kiểm tra token/cookie |
| API trả 403 | User đã xác thực nhưng không có quyền | Kiểm tra role, group và policy |
| API trả 404 | Sai path, base path, hoặc gateway cố ý ẩn tài nguyên | Kiểm tra route và log gateway |
| API trả 5xx | Query Service, storage hoặc proxy gặp lỗi | Kiểm tra log và health của các dependency |
| UI redirect liên tục | Session/cookie hoặc cấu hình callback/auth proxy | Kiểm tra domain, TLS, cookie và identity provider |
| Chỉ một số service xuất hiện | Scope/tenant hoặc dữ liệu ingest khác nhau | So sánh quyền và resource của trace |

HTTP 200 với danh sách rỗng không chứng minh user có quyền xem mọi dữ liệu. Nếu lớp authorization lọc dữ liệu theo tenant, kết quả rỗng có thể là phạm vi được phép nhưng không có trace phù hợp. Cần xác minh bằng một tài khoản kiểm thử có quyền đã biết và một trace ID được tạo trong đúng tenant.

## 6. Kết hợp ba yếu tố khi điều tra một trace không tìm thấy

Sampling, retention và quyền truy cập có thể cùng tác động đến một lần tìm kiếm. Hãy kiểm tra theo thứ tự để tránh nhầm nguyên nhân:

1. **Xác minh danh tính và phạm vi truy vấn.** Xác nhận đang đăng nhập đúng user, project/tenant, môi trường và cluster.
2. **Kiểm tra API có được phép gọi không.** Xem response status, gateway log và Query Service log.
3. **Nới các bộ lọc tìm kiếm.** Bỏ operation, tag và duration; mở rộng time range trong giới hạn dữ liệu còn giữ.
4. **Kiểm tra retention.** Xác định trace timestamp có nằm trong khoảng dữ liệu backend còn lưu hay không.
5. **Kiểm tra sampling.** Xác minh SDK sampler, tail sampling policy và processor filter.
6. **Kiểm tra ingest/storage.** Xác nhận receiver chấp nhận span, exporter ghi đúng backend và index đã sẵn sàng.
7. **Truy vấn bằng trace ID.** Dùng trace ID đầy đủ qua UI/API trong đúng phạm vi quyền.

Nếu trace ID được ghi trong log nhưng không tìm thấy, log chỉ chứng minh ứng dụng đã có context tại thời điểm ghi. Nó không chứng minh SDK đã export span, collector đã giữ trace hoặc storage còn lưu dữ liệu.

## 7. Ví dụ: trace bị loại bởi sampling

Một ứng dụng dùng head sampling với tỷ lệ 10%. Một request có trace ID hợp lệ và log ghi nhận trace ID đó. Sampler quyết định không chọn trace nên SDK không export span. Người vận hành mở Jaeger, chọn đúng service và time range nhưng không tìm thấy trace.

Các bước xác minh:

- Kiểm tra cấu hình sampler trong đúng process ứng dụng.
- Xác nhận request thuộc nhóm không được sample.
- Kiểm tra log exporter hoặc metric tổng hợp để xác định SDK không gửi trace.
- Gửi một request thử được sampler chọn trong môi trường kiểm thử và xác nhận trace xuất hiện.

Trong tình huống này, tăng retention hoặc thay đổi Query API không giải quyết được vấn đề vì dữ liệu chưa từng được gửi đến storage. Nếu cần giữ trace lỗi, cân nhắc tail sampling và bảo đảm SDK không loại trace cần đánh giá trước đó.

## 8. Ví dụ: trace đã hết retention

Một trace được ghi thành công vào storage nhưng chính sách chỉ giữ dữ liệu trong bảy ngày. Người vận hành nhận được trace ID từ ticket cũ sau mười ngày và tìm kiếm trong Jaeger. Query Service trả kết quả rỗng.

Các bước xác minh:

- Kiểm tra timestamp của request và thời gian retention hiện hành.
- Xác nhận backend đã xóa dữ liệu theo TTL hoặc lifecycle policy.
- Kiểm tra snapshot/archive nếu tổ chức có quy trình lưu trữ dài hạn riêng.
- Nếu cần điều tra dài hạn, điều chỉnh retention hoặc lưu bản archive theo chính sách trước khi dữ liệu hết hạn.

Không thể khôi phục trace chỉ bằng cách mở rộng time range nếu backend đã xóa dữ liệu. Khôi phục chỉ khả thi khi có bản backup/archive hoặc bản sao còn tồn tại.

## 9. Ví dụ: trace tồn tại nhưng user không được phép xem

Giả sử hai nhóm cùng dùng một Jaeger Query Service. Nhóm A có quyền đọc project commerce; nhóm B chỉ có quyền đọc project payments. Một trace thuộc commerce được ghi thành công, nhưng user của nhóm B tìm theo trace ID đó.

Tùy lớp phân quyền, request có thể bị từ chối hoặc chỉ trả dữ liệu trong phạm vi payments. Người dùng có thể thấy kết quả rỗng dù trace vẫn tồn tại trong storage.

Để xác minh:

1. Kiểm tra user và group hiện tại.
2. Kiểm tra tenant/project scope được gateway hoặc authorization layer áp dụng.
3. Dùng tài khoản kiểm thử có quyền commerce để truy vấn cùng trace ID.
4. So sánh response và log của gateway/Query Service mà không tiết lộ nội dung trace cho user không có quyền.
5. Cấp quyền tối thiểu nếu người dùng có nhu cầu nghiệp vụ hợp lệ.

Không cấp quyền đọc toàn bộ storage chỉ để xử lý một yêu cầu xem trace đơn lẻ. Dùng nhóm, project hoặc tenant scope theo mô hình phân quyền của nền tảng.

## 10. Tìm kiếm bằng Query API trong phạm vi được phép

Jaeger Query API có các endpoint đọc phổ biến:

| Endpoint | Mục đích |
|---|---|
| GET /api/services | Liệt kê service có dữ liệu truy vấn được |
| GET /api/operations?service=... | Liệt kê operation của service |
| GET /api/traces | Tìm trace theo điều kiện |
| GET /api/traces/{traceID} | Lấy trace theo ID |

Ví dụ truy vấn service và trace:

~~~bash
# Danh sách service
curl -i http://localhost:16686/api/services

# Danh sách operation của service
curl -i --get http://localhost:16686/api/operations --data-urlencode 'service=order-service'

# Lấy trace theo ID
curl -i http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
~~~

Các ví dụ giả định Query Service được expose tại localhost:16686 và không yêu cầu xác thực bổ sung. Trong môi trường có gateway, TLS hoặc authentication, dùng URL và credential theo hướng dẫn của tổ chức. Không ghi token thật vào shell history hoặc chia sẻ log có chứa token.

API có thể hỗ trợ các tham số thời gian, duration, service, operation và tags. start và end trong Jaeger Query API thường dùng Unix microsecond; không đưa timestamp nanosecond của OTLP vào các tham số đó mà không chuyển đổi. Dù request hợp lệ, kết quả vẫn chịu sampling, retention và access scope.

## 11. Thiết kế retention phù hợp với mục tiêu điều tra

Retention nên dựa trên mục tiêu vận hành, chi phí storage, lưu lượng trace và yêu cầu tuân thủ. Một số câu hỏi cần trả lời:

- Nhóm vận hành thường cần điều tra sự cố trong bao nhiêu ngày sau khi xảy ra?
- Trace lỗi hoặc trace chậm có cần được giữ lâu hơn trace thông thường không?
- Backend có hỗ trợ policy retention theo index, tenant hoặc loại dữ liệu không?
- Dung lượng tăng theo lưu lượng và kích thước span ra sao?
- Có archive/snapshot để điều tra sự cố cũ hay không?
- Dữ liệu nhạy cảm cần được xóa theo thời hạn nào?

Không giả định Jaeger v2 tự cung cấp một chính sách retention thống nhất cho mọi storage. Elasticsearch/OpenSearch, Cassandra, ClickHouse hoặc backend khác có cơ chế TTL/lifecycle và cách vận hành riêng. Hãy cấu hình theo tài liệu backend đang dùng, xác nhận dữ liệu thực sự bị xóa đúng hạn và theo dõi dung lượng.

Sampling và retention là hai nút điều khiển khác nhau. Sampling giảm dữ liệu trước khi lưu; retention xóa dữ liệu đã lưu sau một khoảng thời gian. Tăng retention không khôi phục trace bị sampling, còn tăng tỷ lệ sampling không giữ trace lâu hơn.

## 12. Thiết kế quyền truy cập an toàn cho Jaeger UI/API

Trace có thể chứa URL, tên service nội bộ, lỗi, SQL metadata và thuộc tính nghiệp vụ. Quyền đọc trace cần được xem là quyền truy cập dữ liệu vận hành nội bộ.

Các nguyên tắc:

- Đặt Jaeger UI và Query API sau cơ chế authentication phù hợp.
- Áp dụng authorization theo vai trò, nhóm, project hoặc tenant nếu nền tảng hỗ trợ.
- Bảo vệ cả API, không chỉ trang UI.
- Hạn chế truy cập trực tiếp storage và cấp credential riêng cho reader/writer.
- Dùng TLS trên các đường truy cập qua mạng không tin cậy.
- Dùng NetworkPolicy hoặc firewall để giới hạn workload có thể gọi endpoint query.
- Tránh expose Query API công khai nếu chưa có xác thực và phân quyền.
- Không ghi response trace đầy đủ vào access log nếu có thể chứa dữ liệu nhạy cảm.
- Định kỳ rà soát quyền và thu hồi quyền khi người dùng chuyển nhóm hoặc rời dự án.

Nếu dùng multi-tenancy, cần xác minh tenant được xác định bằng cơ chế tin cậy như identity hoặc gateway-injected header. Không cho client tự chọn tenant bằng một header tùy ý nếu backend không xác thực giá trị đó; nếu không, người dùng có thể truy cập dữ liệu ngoài phạm vi được cấp.

## 13. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Sampling | Retention | Quyền truy cập / scope |
|---|---|---|---|
| Trace ID có trong log nhưng UI không thấy | Có thể trace không được export hoặc bị tail sampler loại | Có thể dữ liệu đã hết hạn | Có thể user không thuộc tenant chứa trace |
| Service không xuất hiện | Không có span được giữ cho service | Dữ liệu service đã hết hạn | Danh mục bị giới hạn theo scope |
| Trace chỉ có một phần span | Một số span bị loại hoặc trace bị chia | Một số dữ liệu cũ đã hết hạn trong backend có lifecycle khác nhau | Một phần dữ liệu không nằm trong phạm vi user được phép |
| API trả 401/403 | Không phải dấu hiệu sampling | Không phải dấu hiệu retention | Xác thực hoặc authorization thất bại |
| API trả 200 nhưng rỗng | Trace không được lưu hoặc không khớp filter | Trace không còn trong storage | Tenant/scope hiện tại không có dữ liệu phù hợp |
| Trace mới xuất hiện chậm | Tail sampling chờ quyết định | Không phải nguyên nhân retention thông thường | Gateway hoặc policy có thể làm chậm request, nhưng cần kiểm tra riêng |

Ma trận chỉ giúp định hướng. Một triệu chứng có thể có nhiều nguyên nhân đồng thời. Hãy dùng trace ID, timestamp, API response và log ở từng lớp để xác nhận.

## 14. Checklist trước khi kết luận trace đã mất

1. Xác nhận trace ID đầy đủ và thời điểm request theo UTC.
2. Xác nhận user, role, tenant/project và môi trường đang truy vấn.
3. Gọi Query API và kiểm tra HTTP status, không chỉ dựa vào UI.
4. Bỏ tạm operation, tags và duration; mở rộng time range phù hợp.
5. Kiểm tra retention/TTL của storage tại thời điểm trace phát sinh.
6. Kiểm tra head sampler trong SDK và tail sampling policy trong collector.
7. Kiểm tra OTLP receiver, processor, exporter và backend có nhận/ghi dữ liệu không.
8. Xác nhận Query Service đang đọc đúng backend mà ingest ghi vào.
9. Nếu trace có một phần span, so sánh trace ID, parent span ID, service và sampling ở từng dịch vụ.
10. Ghi lại bằng chứng và phân loại kết quả: không export, bị sampling/filter, hết retention, không có quyền, chưa index hoặc sai bộ lọc.

Không thay đổi đồng thời sampling rate, retention và quyền truy cập khi đang điều tra. Thay từng yếu tố trong phạm vi kiểm thử có kiểm soát để biết nguyên nhân nào thực sự làm thay đổi kết quả.

## 15. Nguyên tắc cần nhớ

- Sampling quyết định trace nào được giữ trước khi lưu; trace bị loại không thể được Query Service khôi phục.
- Tail sampling chỉ đánh giá span đã đến collector; định tuyến và thời gian chờ ảnh hưởng tính đầy đủ.
- Retention xác định dữ liệu đã lưu còn tồn tại bao lâu; mở rộng time range không vượt qua dữ liệu đã hết hạn.
- Index/ingest delay có thể làm trace mới chưa xuất hiện ngay, khác với sampling và retention.
- Quyền truy cập có thể chặn API hoặc giới hạn kết quả theo role, project hay tenant.
- HTTP 401, 403, 404, 5xx và 200 rỗng mang ý nghĩa khác nhau; kiểm tra response và gateway log.
- Không giả định mọi triển khai Jaeger v2 có cùng mô hình RBAC/multi-tenancy; xác minh lớp bảo vệ thực tế.
- Bảo vệ cả UI, Query API và storage; cấp quyền đọc tối thiểu và dùng TLS phù hợp.
- Dùng trace ID cùng timestamp, log và metric để kiểm chứng; metric tổng hợp không xác nhận riêng một trace.

Kết quả tìm kiếm trong Jaeger là giao điểm của dữ liệu đã được sampling giữ lại, dữ liệu còn trong retention, phạm vi truy vấn và quyền đọc của người dùng. Khi không tìm thấy trace, hãy xác minh quyền và phạm vi trước, kiểm tra time range cùng retention, rồi lần theo sampling và pipeline ingest. Cách phân loại này giúp tránh nhầm một trace bị loại có chủ đích, một trace đã hết hạn hoặc một trace bị giới hạn quyền thành sự cố mất dữ liệu.
