# Truyền context qua HTTP và W3C Trace Context

Hai dịch vụ đều có traces nhưng một request xuất hiện thành hai cây riêng. HTTP vẫn trả thành công, logs của hai bên vẫn có, nhưng người điều tra không đi được từ thao tác gọi phụ thuộc sang thao tác xử lý bên nhận. Một khả năng cần kiểm tra là context đã không được truyền hoặc được diễn giải không tương thích.

Context propagation giúp bên nhận biết quan hệ với công việc phía gửi. Qua HTTP, thông tin đó thường nằm trong các header theo những format được hai bên hỗ trợ. **W3C Trace Context** chuẩn hóa các header `traceparent` và `tracestate` để các hệ thống tương thích trao đổi ngữ cảnh tracing.

Bài học giải thích cấu trúc, vòng đời inject/extract và cách kiểm chứng trong Datadog APM. Các ID trong bài là giá trị giả để học; không dùng chúng làm ID cố định cho mọi request.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trace context với service tags, request ID và thông tin xác thực.
- Đọc các phần của `traceparent` phiên bản 00.
- Giải thích vai trò của `tracestate` cùng giới hạn của sampled flag.
- Mô tả quan hệ giữa span HTTP client và span HTTP server.
- Tìm ranh giới mất context ở tracer, async, proxy hoặc cấu hình format.
- Nhận diện điều kiện cross-origin khi truyền từ trình duyệt.
- Kiểm chứng một request qua nhiều dịch vụ mà không tự sửa ID.

Bạn nên hiểu trace gồm nhiều span, instrumentation tạo dữ liệu còn Agent hoặc bộ thu nhận chuyển tiếp. Không cần thay header của request production để làm bài tập.

## 2. Context là gì trong một lần xử lý?

Trace context chứa thông tin cho phép định danh và nối quan hệ tracing theo cơ chế hỗ trợ. Nó không phải toàn bộ trạng thái nghiệp vụ của request.

| Thông tin | Mục đích | Không thay thế được |
| --- | --- | --- |
| Trace ID | Nhận diện trace | Danh tính người dùng hoặc quyền truy cập |
| Span ID | Nhận diện một thao tác trong trace | Tên service hoặc route |
| Quan hệ parent | Nối thao tác hiện tại với thao tác trước | Suy luận nguyên nhân chỉ từ thời gian |
| Trace flags và state | Truyền những trạng thái tracing theo format | Quyền bắt buộc giữ mọi span |
| `env`, `service`, `version` | Mô tả nguồn cùng phiên bản | Context của một lần xử lý cụ thể |
| Request ID của ứng dụng | Mã tham chiếu theo hợp đồng ứng dụng | W3C context nếu chưa có cơ chế chuyển đổi rõ |

Cùng `service` và timestamp gần nhau giúp khoanh vùng nhưng không tự tạo quan hệ trace. Cùng request ID trong logs cũng không có nghĩa hai tracer đã dùng cùng trace context.

## 3. Từ span phía gửi tới span phía nhận

Một cấu trúc minh họa:

```text
Trace T
└─ checkout-api: nhận POST /orders
   └─ checkout-api: HTTP client gọi payment-api
      └─ payment-api: HTTP server nhận request
         └─ payment-api: xử lý thanh toán
```

Khi instrumentation tạo HTTP client span, context được inject vào request cần phản ánh span gửi tương ứng. HTTP server phía nhận extract context và tạo span server mới có quan hệ phù hợp.

```mermaid
sequenceDiagram
    participant A as checkout-api
    participant C as HTTP client instrumentation
    participant P as Proxy / gateway nếu có
    participant B as payment-api instrumentation
    A->>C: Gọi phụ thuộc trong context hiện tại
    C->>C: Tạo client span và inject context
    C->>P: HTTP request + trace headers
    P->>B: Chuyển tiếp theo chính sách
    B->>B: Extract remote context, tạo server span
    B-->>A: HTTP response
```

### Giữ trace ID, tạo span ID mới

Trong mô hình cùng trace, các thao tác liên quan chia sẻ trace ID. Mỗi span mới có span ID riêng. Server span không dùng lại chính span ID của client như thể hai bên là cùng một thao tác.

`parent-id` trong header là tham chiếu tới span phía gửi được propagate, không phải một giá trị bất biến đại diện root span của toàn trace.

Nếu có instrumentation proxy hoặc gateway tạo span riêng, quan hệ và header phía sau có thể phản ánh một chặng mới. Cần kiểm tra topology thực tế.

## 4. Cấu trúc traceparent phiên bản 00

Một header giả hợp lệ về hình dạng:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Tách thành:

```text
00
-
4bf92f3577b34da6a3ce929d0e0e4736
-
00f067aa0ba902b7
-
01
```

| Phần | Độ dài trong phiên bản 00 | Vai trò |
| --- | --- | --- |
| `version` | 2 ký tự hex | Phiên bản format |
| `trace-id` | 32 ký tự hex | ID trace 16 byte |
| `parent-id` | 16 ký tự hex | ID span phía gửi 8 byte |
| `trace-flags` | 2 ký tự hex | Cờ tracing theo định nghĩa format |

Giá trị header phiên bản 00 có tổng độ dài 55 ký tự theo cấu trúc trên. Tên header HTTP không phân biệt hoa thường; giá trị cần được xử lý theo quy tắc định dạng của chuẩn và propagator.

### Các điều kiện cần chú ý

Với phiên bản 00, các trường hex và dấu phân cách phải đúng cấu trúc; trace ID hoặc parent ID toàn số 0 không hợp lệ. Không dùng `ff` như một phiên bản hợp lệ.

Một propagator tương thích phải xử lý input hợp lệ và không hợp lệ theo quy tắc tương ứng. Với phiên bản chưa biết, không tự áp một bộ parser tự viết chỉ hiểu 00 rồi đoán phần còn lại.

Hãy để thư viện propagation được hỗ trợ làm nhiệm vụ parse, validate và tạo ID. Bảng trên phục vụ đọc cùng chẩn đoán, không yêu cầu tự viết implementation của chuẩn.

## 5. Sampled flag không bảo đảm mọi dữ liệu sẽ xuất hiện

Trong ví dụ, `01` có bit sampled được đặt. Ví dụ `00` không đặt bit đó. Trạng thái này truyền một phần quyết định hoặc ý định sampling theo mô hình tracing.

Không suy ra:

```text
sampled = 1
→ mọi span chắc chắn được index và giữ đủ ở mọi đích.
```

Dữ liệu còn phụ thuộc:

- Instrumentation có tạo span không.
- Exporter, Agent và mạng có hoạt động không.
- Các chính sách thu thập, xử lý hoặc giữ dữ liệu tiếp theo.
- Thời gian lưu và quyền của người xem.
- Cấu hình tương tác giữa những hệ tracing.

Tương tự, không đặt hoặc sửa cờ bằng tay để ép một hệ thống bên kia thu toàn bộ mà không hiểu chính sách. Header không phải một cơ chế cấp quyền tài nguyên.

Khi điều tra trace thiếu, sampled flag là một bằng chứng cần đọc, không phải lời giải duy nhất.

## 6. tracestate bổ sung trạng thái riêng của hệ tracing

`tracestate` mang các mục trạng thái theo vendor theo quy tắc của chuẩn. Một ví dụ hình dạng giả:

```http
tracestate: vendor1=opaque-value,vendor2=another-value
```

Nội dung có thể phục vụ sự tương tác của các hệ tracing. Nó không phải nơi ứng dụng tùy ý ghi secret hoặc payload nghiệp vụ.

### Traceparent và tracestate có vai trò khác nhau

- `traceparent` cung cấp cấu trúc nền tảng để nhận diện trace và span phía gửi.
- `tracestate` bổ sung trạng thái theo những hệ tracing tham gia.

Giữ `traceparent` nhưng làm mất `tracestate` có thể vẫn để lại một phần quan hệ nền tảng trong một số trường hợp, nhưng không bảo đảm mọi ngữ nghĩa vendor hoặc sampling còn nguyên.

Không tự ghép hoặc sửa một entry Datadog bằng phỏng đoán. Dùng propagator của tracer phù hợp để quản lý state theo cơ chế tương thích.

Thứ tự, giới hạn và cú pháp entries có ý nghĩa. Proxy hoặc ứng dụng không nên coi đây là chuỗi tự do để nối vô hạn.

## 7. Baggage là một cơ chế khác

W3C Trace Context không định nghĩa `traceparent` như một túi thuộc tính nghiệp vụ tùy ý. Bạn có thể gặp header `baggage` trong một cơ chế propagation riêng được SDK hỗ trợ.

Cần tách:

```text
Trace context:
Nối quan hệ tracing và truyền trạng thái tương ứng.

Baggage:
Những cặp thông tin được propagate theo cơ chế riêng.

Span attributes:
Thông tin được ghi trên một span.
```

Gắn một attribute vào span không tự làm nó trở thành baggage. Có baggage cũng không tự chứng minh mọi giá trị được lưu thành attribute trong Datadog.

Nếu dùng, chọn dữ liệu hữu hạn, được phép và cần thiết. Không truyền token, password, thông tin thanh toán hoặc dữ liệu cá nhân không cần thiết trong metadata qua nhiều dịch vụ.

Bài học này chỉ cần trace context để nối HTTP request; không yêu cầu bổ sung baggage.

## 8. Inject và extract đúng lúc

### Phía gửi

Khi có một lời gọi HTTP đi ra:

1. Xác định context của thao tác hiện tại.
2. Tạo client span nếu đó là mô hình instrumentation.
3. Inject context của thao tác gửi theo những format được cấu hình.
4. Gửi HTTP request.
5. Ghi kết quả và kết thúc client span theo vòng đời đúng.

### Phía nhận

Khi có request:

1. Đọc context từ những header được hỗ trợ và được phép chấp nhận.
2. Validate theo propagator.
3. Tạo server span cùng quan hệ phù hợp, hoặc tạo root mới theo trường hợp.
4. Kích hoạt context trong phạm vi xử lý.
5. Kết thúc cùng đóng scope đúng khi công việc hoàn tất.

Một mã giả thể hiện ý định:

```text
# Mã giả, không phải API cụ thể.
remoteContext = propagator.extract(request.headers)
serverSpan = tracer.startServerSpan(remoteContext)

with tracer.activate(serverSpan):
    try:
        handleRequest(request)
    catch error:
        recordErrorAccordingToContract(serverSpan, error)
        throw error
    finally:
        serverSpan.end()
```

API thật có thể quản lý một số phần tự động. Không thêm một server span thủ công ngoài instrumentation HTTP đang hoạt động chỉ để làm đúng hình mã giả.

## 9. Tự động propagation và phần thủ công cần bổ sung

Instrumentation của HTTP client/server được hỗ trợ có thể thực hiện inject/extract. Trong trường hợp đó, ưu tiên kiểm tra cấu hình và phiên bản trước khi tự gắn header.

Các trường hợp có thể cần bổ sung:

- Client HTTP tự viết hoặc thư viện chưa được hỗ trợ.
- Một wrapper giữ hoặc tạo request theo cách integration chưa bao phủ.
- Chuyển công việc qua thread hoặc future mà context chưa được nối.
- Gateway có chính sách truyền hoặc tạo context riêng.

Cần dùng API propagation được hỗ trợ, không copy nguyên một header từ request trước sang mọi request sau.

### Khi tạo lại request object

Một middleware có thể inject đúng header rồi một lớp khác dựng request mới và chỉ chép một tập header cho phép. Context bị mất ở lớp sau, dù tracer đầu tiên đã làm đúng.

Kiểm tra request tại ranh giới gửi thật và bên nhận, không chỉ một object trung gian trước khi những middleware khác xử lý.

### Async cần context cục bộ đúng trước inject

Nếu lời gọi HTTP chạy trên thread khác mà context hiện tại đã mất, client có thể tạo một trace mới. Header vẫn hợp lệ nhưng không nối về request gốc.

Sửa truyền context trong ứng dụng theo cơ chế tracer trước khi kết luận proxy đã bỏ header.

## 10. Tương thích giữa Datadog và W3C

Một triển khai có thể dùng W3C `tracecontext`, những header Datadog hoặc nhiều format trong giai đoạn tương tác theo khả năng tracer.

Các header Datadog mà bạn có thể gặp gồm:

```text
x-datadog-trace-id
x-datadog-parent-id
x-datadog-sampling-priority
```

Chúng không có cùng biểu diễn wire như `traceparent`. Không tự chuyển một phần ID hex thành decimal rồi coi đã thực hiện đầy đủ mọi quy tắc tương tác, nhất là khi có ID dài và vendor state.

### Cần thống nhất hai phía

| Phía | Cần xác nhận |
| --- | --- |
| Tracer gửi | Đang inject format nào theo cấu hình có hiệu lực? |
| HTTP middleware/proxy | Header nào được giữ, đổi hoặc loại? |
| Tracer nhận | Đang extract format nào và dùng ưu tiên gì? |
| Mô hình nhiều format | Những context nhận cùng lúc có nhất quán không? |

Tên biến cấu hình cùng mặc định có thể khác theo ngôn ngữ và phiên bản. Không lấy cấu hình của một tracer rồi mặc định mọi runtime đều dùng cùng lựa chọn.

### Nhiều format không tự giải quyết mọi lỗi

Nếu hai bộ header mang context không nhất quán, bên nhận có thể ưu tiên một format hoặc xử lý theo cơ chế khác. Kết quả cần được kiểm tra trong đúng phiên bản.

Khi chuyển đổi, có kế hoạch cho những dịch vụ cũ và mới, tạo một request lab rồi đối chiếu cây trace. Đừng tắt mọi format đang dùng trên production chỉ để thử một giả định chưa được xác nhận.

## 11. Proxy và gateway phải được xem như một ranh giới

Một proxy không instrument có thể cần chuyển tiếp những header theo chính sách. Một gateway có instrumentation có thể extract, tạo span riêng rồi inject context mới cho chặng tiếp theo.

Cần hiểu gateway đang ở vai trò nào:

```text
Chuyển header gần như nguyên vẹn theo chính sách?
Hay tham gia tracing bằng một span riêng?
Hay cố ý bắt đầu lại context ở ranh giới tin cậy?
```

Không kết luận header bị thay đổi là lỗi nếu gateway đang hợp lệ trở thành một chặng trong trace. Parent ID phía sau có thể khác trong khi trace ID vẫn giữ đúng.

### Những cấu hình dễ làm mất context

- Allowlist header không có những header propagation cần dùng.
- Middleware loại các header không nhận diện.
- Request retry được dựng lại thiếu header.
- Load balancer hoặc proxy có chính sách khác giữa những route.
- Một gateway inject context riêng từ active span sai.

Dùng một request lab theo đúng đường mạng thực tế. Gọi thẳng service thành công không chứng minh đường qua gateway cũng giữ context.

## 12. Từ trình duyệt: cross-origin có điều kiện riêng

Nếu instrumentation phía trình duyệt được cấu hình truyền context tới backend, cần kiểm tra SDK, tập URL được phép và chính sách cross-origin tương ứng.

Các header tracing không nên được mặc định gửi tới mọi hostname mà trang web gọi. Giới hạn đích nhận theo nhu cầu và khả năng cấu hình.

### CORS liên quan request, không chỉ việc đọc response

Thêm header không thuộc tập đơn giản trong một request cross-origin có thể dẫn tới preflight. Backend hoặc gateway cần cho phép origin, phương thức và những request header phù hợp theo chính sách.

`Access-Control-Expose-Headers` liên quan những response header mà script được đọc; nó không thay `Access-Control-Allow-Headers` cho việc cho phép request headers trong preflight.

Nếu SDK không chọn URL đó để propagate hoặc preflight không được chấp nhận, việc frontend và backend đều có dữ liệu không bảo đảm cùng trace.

### Không ép qua ranh giới ngoài ý định

Không dùng CORS cho mọi origin hoặc chuyển trace context tới bên thứ ba chỉ để làm một cây trace trông liền mạch. Chọn đúng đường được phép và kiểm tra theo SDK cùng chính sách của ứng dụng.

Mô hình RUM liên kết APM còn có điều kiện riêng về cấu hình, dữ liệu được giữ và quyền. Bài này tập trung vào việc truyền context trên HTTP.

## 13. Ranh giới tin cậy và input không hợp lệ

Trace context từ bên ngoài là input. Nó không phải bằng chứng người gọi đáng tin và không thay thông tin xác thực của API.

Một tổ chức có thể chọn chấp nhận remote parent, giới hạn đích propagation hoặc bắt đầu context mới tại một ranh giới theo khả năng sản phẩm. Những quyết định đó cần được ghi vì chúng ảnh hưởng cách đọc trace.

### Điều cần kiểm tra

- Header sai cấu trúc không làm ứng dụng lỗi ngoài thiết kế.
- ID toàn số 0 hoặc dữ liệu không hợp lệ được propagator xử lý đúng.
- Header quá lớn hoặc lặp được xử lý theo các giới hạn HTTP và thư viện.
- Sampled flag từ ngoài không được hiểu thành quyền bắt buộc dùng tài nguyên không giới hạn.
- Dữ liệu nhạy cảm không bị đưa vào tracestate hoặc metadata khác.

Không cần tự dựng regex làm lớp propagation thay cho thư viện. Dùng cơ chế được hỗ trợ và thử hành vi ở những tình huống liên quan.

## 14. Kiểm chứng một request từ checkout tới payment

Dùng môi trường lab có hai dịch vụ cùng HTTP client/server được instrument. Chọn một route ổn định, tạo một request và ghi khoảng thời gian UTC.

Thực hiện theo thứ tự:

1. Xác nhận tracer đã được nạp ở cả hai tiến trình.
2. Xác nhận service, env và version đúng riêng từng dịch vụ.
3. Xem cấu hình inject/extract có hiệu lực.
4. Tạo request đi qua đường thật, gồm proxy nếu thuộc mô hình.
5. Kiểm tra header ở ranh giới được phép, chỉ giữ giá trị giả hoặc ID cần thiết.
6. Tìm trace phía checkout cùng khoảng thời gian.
7. Xác nhận có client span và server span payment với quan hệ mong muốn.
8. Đối chiếu những span bị thiếu với coverage, sampling và đường export.

Không log toàn bộ HTTP headers vì có thể chứa credential hoặc dữ liệu cá nhân. Chỉ quan sát những header được phép trong lab và dừng cấu hình chẩn đoán tạm khi xong.

### Bằng chứng quan hệ mong muốn

Trong một mô hình HTTP client/server đơn giản không có span trung gian:

```text
Trace ID của hai phía tương thích cùng trace.
Parent context ở payment tương ứng client span phía checkout.
Server span payment có span ID mới.
Service cùng version vẫn thuộc đúng nguồn của chúng.
```

Nếu có gateway instrument, cần tính thêm span trung gian. Không dùng mô hình đơn giản để kết luận gateway đã làm sai chỉ vì parent trực tiếp khác dự kiến ban đầu.

## 15. Thử song song và retry để phát hiện context rò

Một request đơn có thể hoạt động trong khi nhiều request cùng lúc bị lẫn context do mã tự quản lý scope sai.

Tập thử có thể gồm:

| Tình huống | Kỳ vọng cần kiểm tra |
| --- | --- |
| Hai request độc lập đồng thời | Không cùng trace chỉ vì dùng chung thread pool |
| Một request gọi hai phụ thuộc | Quan hệ mỗi lời gọi phù hợp, không copy span ID như một thao tác duy nhất |
| Một lần retry HTTP | Span và parent phản ánh mô hình instrumentation thực tế |
| Async hoàn tất sau handler | Context không rò sang công việc không liên quan |
| Header không hợp lệ | Hành vi theo propagator, không phá xử lý request ngoài thiết kế |
| Không có header | Bên nhận tạo context mới theo mô hình |
| Qua proxy | Quan hệ vẫn đúng theo vai trò proxy |

Với retry, instrumentation có thể biểu diễn một wrapper và nhiều lần thử hoặc một cách khác theo integration. Đặt hợp đồng và kiểm tra, không dùng một cây cố định cho mọi thư viện.

Không giữ active context trong biến global dùng chung giữa request. Sử dụng phạm vi cùng API được thiết kế cho sự đồng thời của runtime.

## 16. Khi header đúng nhưng trace vẫn tách hoặc thiếu

Header hợp lệ là một điều kiện, chưa phải toàn bộ kết quả.

Những hướng kiểm tra tiếp:

- Header đã tới đúng tiến trình hoặc route được instrument chưa?
- Bên nhận có bật extraction format đó không?
- Có middleware tạo root mới hoặc ghi đè context không?
- Có nhiều bộ header mâu thuẫn không?
- Context bị mất trước khi công việc async tạo span không?
- Span có được xuất qua đúng Agent, site và organization không?
- Sampling hoặc thời gian lưu có khiến chỉ thấy một phần không?
- Giao diện có đang lọc khác service hoặc môi trường không?

Một phần trace không hiện chưa chứng minh propagation hỏng. Ngược lại, hai trace được tạo đầy đủ nhưng không có quan hệ cũng cần phân biệt với việc bên nhận chưa gửi dữ liệu.

## 17. Bảng khoanh vùng lỗi

| Hiện tượng | Bước kiểm tra phù hợp |
| --- | --- |
| Không có trace headers ở request gửi | Active context, client instrumentation và cấu hình inject |
| Có ở request trung gian nhưng không ở bên nhận | Middleware dựng lại request, proxy và allowlist |
| Header tới nơi nhưng server tạo trace mới | Extraction format, input hợp lệ, ưu tiên hoặc policy ranh giới |
| Trace ID đúng nhưng parent không như mong đợi | Client/gateway span thực tế, scope và điểm inject |
| Context lẫn giữa request | Quản lý scope, async và biến dùng chung |
| Browser không gửi context tới backend | SDK chọn URL, cross-origin, preflight và chính sách header |
| Chỉ thấy checkout, không thấy payment | Instrumentation, export, sampling và phạm vi dữ liệu payment |
| Nhiều format header không đồng nhất | Thành phần nào inject, cấu hình ưu tiên và tương tác version |
| Cây trace trùng nhiều lớp HTTP | Instrumentation tự động, thủ công hoặc nhiều SDK chồng nhau |

Không đổi API key để sửa context mất trong executor. Không chỉnh parent ID bằng tay để che một gateway hoặc scope chưa được hiểu.

## 18. Dữ liệu và chi phí đi cùng propagation

Propagation đúng giúp nối dữ liệu đã được tạo. Nó không có nghĩa nên tạo span cho mọi hàm, truyền mọi thuộc tính hoặc giữ mọi trace.

Cần kiểm soát:

- Tập header và destination được phép truyền.
- Dữ liệu vendor hoặc baggage theo chính sách.
- Những thuộc tính có giá trị điều tra.
- Cardinality khi sinh metrics từ thuộc tính tracing.
- Độ chi tiết instrumentation cùng chính sách thu thập.

Trace ID có mục đích nhận diện một lần xử lý; không dùng nó làm tag cho mọi custom metric. Một token hoặc dữ liệu cá nhân không trở nên phù hợp chỉ vì đặt vào metadata tracing.

Khi đánh giá sampling cùng liên kết logs, xác nhận dữ liệu thực sự còn sẵn. Header có ID không tự giữ trace tương ứng mãi.

## 19. Mẫu hợp đồng propagation

```text
Dịch vụ gửi / dịch vụ nhận:
HTTP client / server / phiên bản tracer:
Proxy hoặc gateway trên đường:

Format inject:
Format extract và quy tắc ưu tiên:
Vai trò mỗi ranh giới: chuyển tiếp / tạo span / bắt đầu mới theo chính sách
Cơ chế async cần kiểm tra:
Điều kiện trust và URL được phép:
CORS nếu có browser:

Request lab và khoảng UTC:
Header được quan sát trong phạm vi được phép:
Quan hệ client / gateway / server mong đợi:
Trace và span đã xác nhận:
Sampling, export và giới hạn dữ liệu:

Các đường invalid / retry / song song đã thử:
Cấu hình chẩn đoán đã dọn:
Người phụ trách và mốc kiểm tra lại:
```

Mẫu là ghi chú kiểm chứng, không phải schema cấu hình tracer. Không đưa credential, token hoặc toàn bộ request headers vào hồ sơ.

## 20. Bài tập thực hành tư duy

Checkout tạo client span nhưng dùng một thư viện HTTP tùy chỉnh chưa inject context. Developer copy một `traceparent` cố định vào mọi request. Gateway giữ header đó, payment extract được và tất cả request có vẻ liên quan nhau. Ở một đường khác, frontend gửi cross-origin nhưng preflight không cho phép header tracing.

Hãy trả lời:

1. Vì sao một header hợp lệ nhưng cố định vẫn sai ngữ nghĩa?
2. Trace ID và parent ID cần đến từ context nào ở thời điểm gửi?
3. Phần nào nên được bổ sung bằng API propagation thay vì tự tạo ID?
4. Cần thử hai request đồng thời để xác nhận điều gì?
5. Vì sao gateway giữ nguyên header chưa đủ chứng minh quan hệ đúng?
6. Với frontend, cần kiểm tra SDK và những điều kiện CORS nào?
7. `Access-Control-Expose-Headers` có thay việc cho phép request headers không?
8. Nếu payment không xuất hiện trong Datadog dù header đúng, còn những chặng nào cần kiểm tra?

Bài làm đạt yêu cầu khi tách cấu trúc header khỏi context thực tế, giữ span ID theo thao tác và phân biệt propagation với export cùng lưu giữ.

## 21. Tự kiểm tra

1. Context propagation khác tag service và request ID ứng dụng ở mục đích nào?
2. Bốn phần của traceparent phiên bản 00 là gì?
3. Parent ID trong header chỉ tới root span hay thao tác gửi được propagate?
4. Sampled flag cung cấp trạng thái gì và không bảo đảm điều gì?
5. Tracestate khác baggage và span attributes ra sao?
6. HTTP client/server tự động còn cần những điều kiện nào để nối đúng trace?
7. Gateway instrument có thể đổi parent ID hợp lệ như thế nào?
8. Async và nhiều format propagation có thể làm context sai ở những điểm nào?
9. Những bằng chứng nào xác nhận quan hệ HTTP đầu cuối mà không vượt phạm vi dữ liệu được phép?

Hãy trả lời bằng một request, các span tham gia và header tại từng ranh giới. Truyền context đúng giúp trace thể hiện quan hệ công việc thực tế, đồng thời vẫn giữ rõ những giới hạn của instrumentation, sampling và dữ liệu đang có.
