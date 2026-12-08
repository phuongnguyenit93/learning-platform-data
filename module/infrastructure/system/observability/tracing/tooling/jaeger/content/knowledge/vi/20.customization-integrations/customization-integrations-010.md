# Kiểm tra khả năng truy cập dữ liệu khi mở liên kết từ hệ thống khác

Một liên kết từ log, dashboard metric, cảnh báo hoặc hệ thống quản lý sự cố có thể đưa người vận hành thẳng tới trace trong Jaeger. Liên kết đó chỉ hữu ích khi người nhận mở được đúng Jaeger instance, được xác thực, có quyền xem dữ liệu và trace vẫn còn trong thời gian lưu trữ. Việc trình duyệt mở được trang Jaeger chưa chứng minh trace có thể truy cập; trang có thể tải thành công nhưng truy vấn bị từ chối, trỏ sai môi trường hoặc không tìm thấy trace.

Với Jaeger v2, cần kiểm tra toàn bộ đường đi từ hệ thống nguồn tới giao diện truy vấn: trace ID được ghi nhận đúng, URL deep link đúng với phiên bản UI, reverse proxy giữ nguyên base path, người dùng có quyền truy cập Query service, và backend vẫn lưu trace. Bài viết này trình bày quy trình kiểm tra các điều kiện đó khi tích hợp Jaeger với những hệ thống bên ngoài.

## 1. Liên kết tới trace hoạt động như thế nào?

Hệ thống nguồn thường giữ trace ID trong log record, exemplar của metric hoặc thông tin sự cố. Khi người dùng chọn liên kết, trình duyệt điều hướng tới Jaeger UI với trace ID. UI đọc ID từ URL rồi gọi Query service để lấy trace từ storage.

~~~text
Logs / Metrics / Alert / Incident portal
                |
                | trace_id
                v
        Link template / deep link
                |
                | browser navigation
                v
          Jaeger UI (Jaeger v2)
                |
                | authenticated query
                v
           Query service
                |
                v
           Trace storage
                |
                v
      Trace spans và timeline
~~~

Mỗi bước có thể hỏng độc lập:

- Hệ thống nguồn không ghi trace ID hoặc ghi sai field.
- Link template ghép nhầm ID, môi trường hoặc base URL.
- Reverse proxy loại bỏ path prefix hoặc chuyển sai route.
- Người dùng chưa đăng nhập hoặc không có quyền truy cập tenant.
- Trace chưa được ingest, đã bị sampling loại bỏ hoặc đã hết retention.
- Query service không truy cập được storage.
- UI và Query service không tương thích với cấu hình triển khai.

Do đó, kiểm tra deep link phải xác minh cả điều hướng lẫn quyền truy cập dữ liệu.

## 2. Phân biệt mở được giao diện và đọc được trace

Có ít nhất bốn kết quả khác nhau:

1. **Không mở được Jaeger:** lỗi DNS, TLS, ingress, reverse proxy hoặc mạng.
2. **Mở được Jaeger nhưng bị yêu cầu đăng nhập:** giao diện có thể hoạt động, nhưng phiên xác thực chưa sẵn sàng.
3. **Đăng nhập được nhưng không có quyền:** Query request bị từ chối theo authorization hoặc tenant policy.
4. **Có quyền nhưng không tìm thấy trace:** trace ID sai, trace chưa ingest, bị sampling/filter loại, hết retention hoặc query sai backend.

Một kiểm thử chỉ xác nhận HTTP 200 ở trang chủ sẽ bỏ qua ba nhóm lỗi sau. Kết quả cần xác minh cuối cùng là người dùng được phép nhìn thấy đúng trace ID và các span mong đợi.

## 3. Xác minh trace ID trong hệ thống nguồn

Trace ID là khóa liên kết chính giữa log/metric/alert và trace. Với định dạng W3C Trace Context, trace ID có 16 byte, thường được biểu diễn bằng 32 ký tự hexadecimal. Trace ID toàn số 0 không hợp lệ. Span ID có 8 byte, thường được biểu diễn bằng 16 ký tự hexadecimal.

Ví dụ một log record:

~~~json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "checkout-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Payment authorization timed out"
}
~~~

Đây là dữ liệu minh họa. Tên field có thể khác theo logging pipeline, nhưng giá trị cần được giữ nguyên và không bị cắt, chuyển chữ hoặc thay bằng request ID.

Trước khi tạo liên kết, xác nhận:

- Trace ID có đúng 32 ký tự hexadecimal nếu dùng W3C format.
- Giá trị không phải chuỗi rỗng hoặc toàn số 0.
- ID thuộc cùng request đang được điều tra.
- Span ID, nếu được lưu, có đúng định dạng và thuộc trace ID đó.
- Log pipeline không biến ID thành số, không bỏ số 0 ở đầu và không cắt chuỗi.
- Field được index/search đúng kiểu string/keyword thay vì numeric.

Không lấy trace ID từ một header tùy ý nếu ứng dụng chưa xác thực context propagation. Dữ liệu đầu vào không tin cậy có thể chứa ID giả hoặc được dùng để tạo liên kết gây nhầm lẫn.

## 4. Tạo deep link theo URL của Jaeger UI

Jaeger UI thường cung cấp một đường dẫn trực tiếp tới trang trace. Một dạng URL thường gặp trong các bản Jaeger là:

~~~text
https://jaeger.example.com/trace/{trace_id}
~~~

Đường dẫn trên chỉ là ví dụ. Route cụ thể, base path và cách triển khai UI có thể thay đổi theo phiên bản, reverse proxy hoặc cấu hình deployment. Cách an toàn là mở một trace mẫu trong chính Jaeger UI đang chạy, sao chép URL do UI tạo ra và dùng URL đó làm mẫu cho tích hợp.

Ví dụ cấu hình link template trong hệ thống log:

~~~text
https://jaeger.example.com/trace/{trace_id}
~~~

Placeholder phụ thuộc sản phẩm nguồn. Một hệ thống có thể dùng cú pháp template riêng, hệ thống khác dùng field mapping hoặc expression khác. Không sao chép nguyên placeholder nếu nền tảng nguồn không hỗ trợ.

### Các thành phần của URL cần xác minh

| Thành phần | Câu hỏi cần kiểm tra |
|---|---|
| Scheme | Có dùng HTTPS và certificate hợp lệ không? |
| Host | Đúng Jaeger instance của môi trường cần điều tra không? |
| Base path | Có path prefix do ingress hoặc reverse proxy thêm không? |
| Route | Có đúng route trace của UI release đang chạy không? |
| Trace ID | Có đúng ID và được URL-encode an toàn không? |
| Query parameters | Có cần tenant, view hoặc context filter được hỗ trợ không? |
| Redirect | Có chuyển qua SSO hoặc gateway mà vẫn giữ URL đích không? |

Không đưa password, bearer token, session cookie hoặc API key vào query string. URL thường xuất hiện trong browser history, proxy access log, analytics và ticket; credential trong URL có thể bị lộ qua các nơi đó.

## 5. Base path và reverse proxy

Jaeger UI có thể được phục vụ ở root domain hoặc dưới một path prefix. Ví dụ:

~~~text
https://observability.example.com/jaeger/
~~~

Nếu reverse proxy bỏ prefix hoặc chuyển tiếp sai path, trang chủ có thể mở nhưng static assets hoặc route trace bị 404. Một số cấu hình proxy cũng thay đổi path trước khi gửi tới Jaeger Query/UI.

Kiểm tra:

- Ingress rule có đúng host và path không.
- Proxy có giữ hoặc strip prefix đúng theo cấu hình Jaeger UI không.
- UI có biết public URL/base path cần dùng cho link nội bộ không.
- Redirect từ HTTP sang HTTPS hoặc tới SSO có giữ nguyên path và trace ID không.
- Static assets, API requests và trace route có cùng đi qua gateway đúng không.
- URL được tạo bởi UI có trùng với public URL mà hệ thống nguồn dùng không.

Đừng tự ghép path prefix dựa trên tên service Kubernetes. Hãy dùng URL public thực tế và thử mở trace qua đúng ingress, không chỉ gọi ClusterIP từ bên trong cluster.

## 6. Xác thực và quyền truy cập

Jaeger UI và Query service có thể nằm sau reverse proxy, identity-aware proxy hoặc cơ chế xác thực của nền tảng. Người dùng mở liên kết từ một hệ thống khác cần có danh tính hợp lệ tại Jaeger.

Các tình huống thường gặp:

- Cùng trình duyệt đã có phiên SSO: liên kết mở trace trực tiếp.
- Chưa đăng nhập: người dùng được chuyển tới IdP, sau đó quay lại Jaeger.
- Phiên đã hết hạn: cần đăng nhập lại.
- Có danh tính nhưng thiếu role: UI mở được nhưng query bị 403.
- Hệ thống nguồn và Jaeger dùng hai identity domain khác nhau: người dùng phải đăng nhập hoặc được federation đúng cách.

Kiểm tra cả UI và Query API. Một số triển khai bảo vệ UI ở ingress nhưng Query API có route hoặc service riêng; cấu hình bảo vệ không đồng nhất có thể khiến UI tải được nhưng truy vấn lỗi, hoặc vô tình để lộ dữ liệu qua endpoint không được bảo vệ.

Không chia sẻ một URL chứa token dùng chung cho toàn đội. Dùng SSO hoặc cơ chế cấp quyền cá nhân, kiểm soát role và audit theo chính sách của tổ chức.

## 7. Multi-tenant và môi trường

Một hệ thống có thể có nhiều tenant, namespace hoặc môi trường như development, staging và production. Trace ID có thể duy nhất trên toàn hệ thống theo xác suất rất cao, nhưng quyền truy cập và storage backend vẫn có thể được phân tách theo tenant hoặc môi trường.

Khi tạo link, cần biết:

- Link trỏ tới đúng Jaeger instance hay không.
- Người dùng đang ở đúng tenant/context không.
- Tenant được xác định từ identity, gateway hay một cơ chế đã được tin cậy.
- Trace thuộc production, staging hay môi trường khác.
- Quyền của người mở link có bao gồm dữ liệu đó không.

Không coi query parameter tenant do người dùng tự sửa là cơ chế authorization. Tenant boundary phải được xác thực ở gateway, identity layer hoặc Query service. Nếu một trace ID có thể tồn tại ở nhiều môi trường, host hoặc context phải phân biệt rõ.

Ví dụ link được tạo theo môi trường:

~~~text
Production: https://jaeger-prod.example.com/trace/{trace_id}
Staging:    https://jaeger-stg.example.com/trace/{trace_id}
Development:https://jaeger-dev.example.com/trace/{trace_id}
~~~

Không để alert production tạo link tới staging chỉ vì hai môi trường dùng chung một template mặc định.

## 8. Trace phải tồn tại và còn trong retention

Một deep link hợp lệ vẫn không mở được dữ liệu nếu trace chưa được lưu. Kiểm tra các điều kiện:

- SDK đã tạo span và export thành công.
- Collector nhận span qua OTLP.
- Sampling policy giữ lại trace.
- Processor không filter hoặc drop span.
- Exporter ghi được storage backend.
- Storage chưa hết retention hoặc xóa index/partition liên quan.
- Query service đang truy vấn đúng backend.

Sampling là nguyên nhân dễ bị bỏ qua. Nếu head sampler loại trace trước khi gửi, Jaeger không thể trả trace đó. Nếu tail sampling chỉ giữ lỗi hoặc latency cao, request bình thường có thể không có dữ liệu dù log vẫn có trace ID.

Retention cũng ảnh hưởng liên kết cũ. Một incident ticket có thể tồn tại nhiều tháng, trong khi trace chỉ được lưu vài ngày. Khi người dùng mở link sau khi hết retention, Jaeger có thể trả trang không tìm thấy trace. Đây không nhất thiết là lỗi URL.

Nếu yêu cầu điều tra dài hạn, cần chính sách archive hoặc retention phù hợp. Không kéo dài retention chỉ để mọi liên kết lịch sử tồn tại mà chưa đánh giá dung lượng, chi phí và dữ liệu nhạy cảm.

## 9. Liên kết từ log

Log là nguồn phổ biến nhất để mở trace. Mỗi log event liên quan tới request nên chứa trace ID và span ID nếu context có sẵn. Hệ thống log có thể tạo hyperlink từ field trace ID.

Quy trình kiểm tra:

1. Chọn một log event của request đã biết.
2. Xác nhận trace ID trong log.
3. Mở URL được tạo bởi field mapping.
4. Kiểm tra trace ID trên Jaeger UI trùng hoàn toàn với log.
5. Kiểm tra span tương ứng nếu log có span ID.
6. Xác nhận người dùng cùng tenant và môi trường có quyền xem trace.

Nếu log ghi trace ID nhưng Jaeger không tìm thấy, kiểm tra log có được ghi trước khi trace được export hay không, sampling policy, exporter errors và retention. Không suy luận trace bị mất chỉ từ một lần tìm kiếm với time range quá hẹp.

## 10. Liên kết từ metric và exemplar

Metric thường tổng hợp nhiều request nên không có một trace ID duy nhất. Exemplar có thể gắn một quan sát metric với trace ID mẫu, giúp người vận hành chuyển từ biểu đồ latency hoặc error rate tới trace cụ thể.

Luồng thường gặp:

~~~text
Metric dashboard
       |
       | chọn exemplar
       v
   trace_id
       |
       v
Jaeger deep link
       |
       v
Trace cụ thể
~~~

Để liên kết hoạt động:

- Metrics backend phải lưu và cung cấp exemplar.
- Instrumentation/collector phải tạo exemplar có trace context.
- Dashboard phải hỗ trợ hiển thị exemplar.
- Link template phải trỏ tới Jaeger UI đúng môi trường.
- Trace phải còn trong storage và người dùng có quyền xem.

Không phải mọi điểm dữ liệu metric đều có exemplar. Không có exemplar không có nghĩa không có trace; chỉ có nghĩa điểm đo đó không mang tham chiếu tới trace trong cấu hình hiện tại.

## 11. Liên kết từ alert và hệ thống incident

Alert có thể được tạo từ metric, log hoặc rule tổng hợp. Một alert thường đại diện cho nhiều request, do đó link nên truyền context hữu ích:

- Trace ID mẫu hoặc exemplar được chọn.
- Service và environment.
- Thời gian bắt đầu/kết thúc của alert.
- Incident ID hoặc dashboard URL liên quan.

Nếu alert không có trace ID, có thể dẫn tới Jaeger UI với service/time range để người vận hành tiếp tục tìm kiếm, nếu UI và query route của phiên bản triển khai hỗ trợ cách mở đó. Không tự tạo query parameters chưa được xác nhận.

Khi alert được gửi qua email hoặc chat, URL có thể bị client tự động rút gọn, encode hoặc thay đổi. Kiểm tra link sau khi đi qua toàn bộ hệ thống thông báo, không chỉ kiểm tra template gốc trong alert rule.

## 12. URL encoding và bảo vệ dữ liệu

Trace ID hexadecimal thường chỉ chứa ký tự URL-safe, nhưng các query parameters khác như service name, operation hoặc tag value có thể chứa dấu cách, dấu cộng, dấu gạch chéo hoặc ký tự đặc biệt.

Nguyên tắc:

- Encode từng parameter theo quy tắc URL encoding.
- Không nối chuỗi user input trực tiếp vào path/query.
- Không double-encode trace ID hoặc path prefix.
- Không đưa raw query, SQL, user identifier hoặc baggage nhạy cảm vào URL.
- Không đưa credential vào URL.
- Kiểm tra redirect không làm mất hoặc đổi parameter.

Ví dụ với một tham số service có dấu cách, phải dùng URL encoding đúng thay vì nối nguyên chuỗi vào query. Ưu tiên thư viện URL builder của ngôn ngữ hoặc nền tảng thay vì tự thay ký tự bằng các phép replace đơn giản.

Nếu link được tạo từ dữ liệu do người dùng kiểm soát, xác thực trace ID theo định dạng dự kiến và chỉ cho phép host Jaeger nằm trong allowlist. Điều này giảm nguy cơ open redirect hoặc tạo link tới host độc hại.

## 13. CORS có cần thiết không?

Khi người dùng bấm liên kết và trình duyệt điều hướng toàn trang tới Jaeger UI, đây là navigation thông thường; CORS không phải điều kiện để mở URL. CORS chủ yếu liên quan khi JavaScript ở origin khác gọi Query API bằng fetch/XHR hoặc truy cập tài nguyên cross-origin.

Phân biệt:

- **Top-level navigation:** trình duyệt mở URL Jaeger; cần DNS, TLS, routing và authentication phù hợp.
- **Cross-origin fetch:** ứng dụng nguồn gọi Query API bằng JavaScript; cần CORS policy, credentials behavior và authorization đúng.
- **Server-to-server request:** backend nguồn gọi Jaeger Query; CORS không áp dụng, nhưng cần network access và service authentication.

Không mở CORS rộng chỉ để một hyperlink hoạt động. Nếu tích hợp dùng fetch, giới hạn allowed origins, methods và headers theo đúng nhu cầu; không kết hợp wildcard origin với credentials.

## 14. Kiểm tra từ góc nhìn người dùng cuối

Kiểm thử trong mạng và phiên trình duyệt giống người vận hành thực tế. Một link có thể hoạt động từ máy admin trong cluster nhưng thất bại với người dùng qua VPN hoặc mạng văn phòng.

Ma trận kiểm tra:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Mở host Jaeger | DNS và TLS hợp lệ |
| Mở URL deep link | UI hiển thị trang trace hoặc yêu cầu đăng nhập |
| SSO redirect | Sau đăng nhập quay lại đúng trace URL |
| User có quyền | Query trả đúng trace |
| User không có quyền | Bị từ chối, không lộ span |
| Sai trace ID | UI báo không tìm thấy hoặc kết quả rỗng rõ ràng |
| Trace đã hết retention | Thông báo không có dữ liệu, không nhầm với lỗi mạng |
| Môi trường khác | Link không trỏ nhầm instance |
| Base path qua proxy | Static assets và trace route đều hoạt động |
| Mở từ email/chat | URL không bị cắt hoặc encode sai |

Thử với ít nhất một user thường và một user có quyền quản trị. Không chỉ kiểm tra bằng tài khoản có quyền cao vì có thể che giấu lỗi authorization.

## 15. Chẩn đoán theo mã lỗi và triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| DNS error hoặc TLS warning | Host sai, DNS hoặc certificate | Kiểm tra public hostname, certificate chain và DNS |
| 404 ở route trace | Sai UI route, base path hoặc trace ID | Sao chép link từ UI cùng release và kiểm tra proxy rewrite |
| 401 | Chưa đăng nhập hoặc token/session hết hạn | Kiểm tra SSO flow và cookie scope |
| 403 | User thiếu quyền hoặc sai tenant | Kiểm tra identity, role và tenant policy |
| 502/503 | Ingress hoặc Query service không sẵn sàng | Kiểm tra upstream health và service routing |
| UI mở nhưng trace rỗng | Trace chưa lưu, sampling, retention hoặc sai backend | Tìm trace ID trực tiếp và kiểm tra ingest/storage |
| Link hoạt động trong UI nhưng lỗi từ email | Email client đổi URL hoặc link scanner redirect | Kiểm tra URL thực tế sau khi gửi |
| Link mở sai môi trường | Template dùng base URL mặc định | Kiểm tra mapping environment-to-host |
| Log có ID nhưng trace không có span tương ứng | Span ID sai, log-context mismatch hoặc span bị drop | Đối chiếu trace ID/span ID và pipeline |
| JavaScript fetch bị CORS block | Origin hoặc CORS policy không phù hợp | Chỉ khi dùng fetch; kiểm tra preflight và allowed origins |

Khi điều tra, lưu timestamp, public URL, Jaeger version, trace ID đã mask theo chính sách, status code và request correlation ID. Không gửi cookie, token hoặc toàn bộ trace payload vào ticket.

## 16. Quy trình kiểm tra một deep link

Thực hiện theo thứ tự để khoanh vùng lỗi:

1. **Kiểm tra nguồn:** log/metric/alert có trace ID hợp lệ không?
2. **Kiểm tra template:** placeholder có lấy đúng field và đúng môi trường không?
3. **Kiểm tra URL:** host, scheme, base path và route có khớp URL do Jaeger UI tạo không?
4. **Kiểm tra mạng:** người dùng truy cập được host, DNS và TLS không?
5. **Kiểm tra đăng nhập:** SSO có quay lại URL ban đầu không?
6. **Kiểm tra quyền:** user có quyền xem tenant/service tương ứng không?
7. **Kiểm tra tồn tại:** trace có được ingest, giữ qua sampling và còn retention không?
8. **Kiểm tra Query:** Query service có đọc đúng storage backend không?
9. **Kiểm tra dữ liệu:** trace ID và span ID trên UI có trùng nguồn không?
10. **Kiểm tra đường tích hợp:** link có bị biến đổi qua dashboard, email, chat hoặc incident portal không?

Ghi kết quả từng bước để phân biệt lỗi tạo link, lỗi mạng, lỗi identity và lỗi dữ liệu. Không sửa URL template khi nguyên nhân thực tế là trace chưa được lưu.

## 17. Tự động kiểm tra liên kết

Có thể thêm kiểm tra định kỳ cho host Jaeger và một trace mẫu dành riêng cho môi trường test. Health check nên xác minh:

- Public endpoint có TLS và trả trạng thái dự kiến.
- Trang UI và tài nguyên tĩnh tải được.
- SSO hoặc service identity hoạt động theo cách kiểm thử.
- Query service có thể lấy trace test theo ID.
- Trace test chưa hết retention.
- Link được tạo từ hệ thống nguồn khớp URL chuẩn.

Không dùng trace production của người dùng thật làm health-check cố định nếu có thể tạo trace test riêng. Không kiểm tra bằng cách gửi token cá nhân vào URL. Với endpoint yêu cầu đăng nhập, dùng service account hoặc cơ chế kiểm thử được quản trị an toàn.

Health check chỉ chứng minh một đường đi và một identity hoạt động; nó không chứng minh mọi user/tenant đều có quyền. Bổ sung kiểm thử authorization theo role và tenant trong quy trình release.

## 18. Checklist tích hợp

Trước khi phát hành liên kết từ hệ thống khác tới Jaeger:

- Hệ thống nguồn lưu trace ID và span ID đúng định dạng.
- Field mapping không cắt, đổi kiểu hoặc làm mất số 0.
- URL mẫu được sao chép từ Jaeger UI đúng release.
- Host, scheme và base path đúng môi trường.
- Reverse proxy giữ route và redirect đúng.
- SSO quay lại trace URL sau khi đăng nhập.
- Authorization được kiểm tra bằng user có quyền và không có quyền.
- Tenant boundary không dựa vào query parameter do người dùng tự sửa.
- Sampling, ingest và retention đáp ứng thời gian điều tra mong muốn.
- Link từ log, metric exemplar, alert và incident portal đã được thử.
- URL encoding an toàn và không chứa credential/dữ liệu nhạy cảm.
- CORS chỉ cấu hình nếu có cross-origin fetch, không phải chỉ navigation.
- Có health check với trace test và cảnh báo khi Query/storage lỗi.
- Có runbook phân biệt 401, 403, 404, 502 và trace không tồn tại.

## 19. Kết luận

Liên kết từ hệ thống khác tới Jaeger chỉ có giá trị khi đúng trace ID, đúng URL, đúng môi trường, người dùng được xác thực và có quyền, đồng thời trace vẫn còn trong storage. Việc mở được Jaeger UI chỉ xác nhận điều hướng; cần xác minh Query service trả đúng trace và span tương ứng với dữ liệu nguồn.

Với Jaeger v2, hãy lấy deep link mẫu từ UI đang chạy, kiểm tra base path/reverse proxy, giữ trace ID nguyên vẹn, quản lý SSO và tenant ở lớp bảo mật, rồi thử từ góc nhìn người dùng cuối. Kết hợp kiểm tra ingest, sampling, retention và Query backend để phân biệt lỗi liên kết với lỗi dữ liệu. Cách kiểm tra theo từng bước giúp các liên kết trong log, metric, alert và incident portal trở thành đường vào trace đáng tin cậy.
