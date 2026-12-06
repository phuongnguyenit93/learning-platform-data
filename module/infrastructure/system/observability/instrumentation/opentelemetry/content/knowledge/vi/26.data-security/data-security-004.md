# Ngữ cảnh nhận từ bên ngoài và ranh giới tin cậy

Ứng dụng Java/Spring Boot thường nhận trace context và baggage từ một dịch vụ khác, API gateway, đối tác, trình duyệt hoặc message broker. OpenTelemetry dùng các trường ngữ cảnh này để liên kết span qua nhiều thành phần. Tuy nhiên, dữ liệu đến từ bên ngoài là đầu vào do bên gửi kiểm soát. Một trace ID, parent span ID, cờ sampled hoặc baggage hợp lệ về cú pháp không chứng minh bên gửi được tin cậy.

Khi một request đi qua ranh giới tin cậy, ứng dụng cần quyết định có tiếp tục trace bên ngoài hay bắt đầu trace mới, có chấp nhận baggage nào, và có chuyển tiếp ngữ cảnh đó sang dịch vụ kế tiếp hay không. Quyết định này ảnh hưởng đến khả năng tương quan trace, chi phí sampling, quyền riêng tư và khả năng cô lập dữ liệu giữa tenant. Xác thực người dùng, phân quyền và xác định tenant phải được thực hiện bằng cơ chế bảo mật của ứng dụng; trace context chỉ phục vụ observability.

Bài này giải thích W3C Trace Context và Baggage, cách tiếp nhận context qua HTTP và messaging, chính sách ở ingress, remote parent và sampled flag, lọc baggage, truyền context qua Java/Spring Boot và Collector, bảo vệ dữ liệu nhạy cảm, cùng cách kiểm thử các tình huống context giả mạo hoặc không hợp lệ.

## Ngữ cảnh bên ngoài gồm những gì?

OpenTelemetry thường truyền ngữ cảnh qua HTTP headers hoặc metadata của message. Với W3C propagation, các trường phổ biến là:

| Trường | Nội dung | Vai trò |
|---|---|---|
| traceparent | Trace ID, Parent Span ID và trace flags | Cho dịch vụ nhận biết trace và span cha từ xa |
| tracestate | Các mục trạng thái dành cho vendor | Mang thông tin bổ sung theo quy ước của các hệ thống tracing |
| baggage | Các cặp key/value ứng dụng | Chuyển một số thông tin nghiệp vụ hoặc phân loại qua nhiều dịch vụ |

Ví dụ một HTTP request có thể mang:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
baggage: request.class=priority,tenant.tier=gold
~~~

traceparent theo W3C Trace Context có dạng gồm version, Trace ID, Parent ID và flags. Trong ví dụ, flags 01 có bit sampled được bật. tracestate là dữ liệu opaque theo quy ước vendor; ứng dụng thông thường không nên tự phân tích hoặc chỉnh sửa từng phần nếu không hiểu semantics. baggage là dữ liệu key/value có thể được chuyển tiếp qua nhiều dịch vụ.

Các trường này có thể đến từ:

- API gateway hoặc reverse proxy.
- Dịch vụ nội bộ hoặc dịch vụ của đối tác.
- Client SDK, ứng dụng web hoặc mobile.
- Header/metadata của Kafka, RabbitMQ hoặc message broker khác.
- Một job, webhook hoặc batch worker khởi tạo request.

Không phải mọi nguồn đều có cùng mức tin cậy. Context từ service nội bộ đã xác thực qua mTLS có thể được xử lý khác context đến từ endpoint công khai.

## Trace context không phải security context

Trace ID và Span ID là định danh dùng để liên kết dữ liệu observability. Chúng không chứng minh danh tính người dùng, service, tenant hoặc quyền truy cập. Bất kỳ client nào có thể gửi HTTP request đều có thể tự đặt traceparent theo ý mình.

Không dùng các trường sau làm căn cứ cấp quyền:

- Trace ID hoặc Span ID.
- tracestate hoặc giá trị vendor-specific.
- Baggage như tenant.id, user.role, account.id.
- Cờ sampled trong traceparent.
- Span attributes do upstream cung cấp.

Ví dụ, nếu API nhận baggage tenant.id=tenant-a rồi dùng giá trị đó để chọn database hoặc backend của tenant A, client có thể sửa baggage thành tenant khác. Ứng dụng phải xác thực credential/session, tra cứu tenant từ nguồn tin cậy, sau đó mới gắn tenant identity đã xác minh vào context nội bộ.

Phân biệt hai loại ngữ cảnh:

| Ngữ cảnh | Nguồn xác lập | Dùng để |
|---|---|---|
| Security identity | Authentication, mTLS, token đã xác minh, session hoặc workload identity | Xác định ai đang gọi và được phép làm gì |
| Trace context | Propagator đọc từ header/metadata | Liên kết span qua các dịch vụ |
| Trusted request attributes | Ứng dụng/gateway tạo sau khi xác minh | Phân loại request, route telemetry hoặc hỗ trợ truy vấn |
| Baggage từ bên ngoài | Bên gửi cung cấp | Chỉ dùng sau khi kiểm tra và giới hạn |

Một request có trace context hợp lệ vẫn có thể không được xác thực. Ngược lại, request đã xác thực vẫn có thể không có trace context; ứng dụng có thể bắt đầu một trace mới.

## Xác định ranh giới tin cậy

Trước khi bật propagation, phân loại từng điểm nhận dữ liệu:

| Nguồn gửi | Mức tin cậy thường gặp | Chính sách cần cân nhắc |
|---|---|---|
| Service nội bộ qua mTLS và service identity | Có thể tin cậy hơn sau khi xác minh workload | Tiếp tục trace nếu chính sách cho phép; lọc baggage theo allowlist |
| API gateway do tổ chức quản lý | Phụ thuộc xác thực và cấu hình gateway | Xác minh gateway, chuẩn hóa headers và loại bỏ header do client tự đặt |
| Đối tác bên ngoài | Tin cậy có giới hạn | Giới hạn baggage/tracestate; áp dụng sampling và trace-continuation policy riêng |
| Internet/public client | Không tin cậy | Xem context là đầu vào không đáng tin; giới hạn kích thước và quyết định có tiếp tục parent hay không |
| Message broker | Phụ thuộc producer, topic và ACL | Xác thực producer/consumer; kiểm tra metadata và context khi consume |

Ranh giới tin cậy không chỉ là ranh giới mạng. Một gateway nội bộ vẫn có thể chuyển tiếp header do client bên ngoài gửi nguyên trạng. Cần xác định thành phần nào thực sự xác thực caller và thành phần nào chỉ chuyển tiếp byte.

## Tiếp nhận W3C Trace Context trong Java/Spring Boot

OpenTelemetry Java dùng TextMapPropagator để extract context từ carrier như HTTP request headers và inject context vào request gửi đi. W3C Trace Context propagator xử lý traceparent/tracestate; W3C Baggage propagator xử lý baggage.

Với Java Agent hoặc Spring Boot instrumentation đã tự động instrument HTTP server/client, việc extract và inject thường đã được thực hiện. Không thêm filter thủ công chỉ để extract cùng headers lần nữa; duplicate instrumentation có thể tạo span lồng sai hoặc thay đổi parent ngoài ý muốn. Hãy kiểm tra agent/starter đang sở hữu HTTP instrumentation.

Java Agent có thể cấu hình propagator qua biến OTEL_PROPAGATORS. Ví dụ chỉ bật W3C Trace Context:

~~~bash
OTEL_PROPAGATORS=tracecontext
~~~

Nếu policy cho phép baggage, có thể bật cả hai:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

Khi bỏ baggage propagator, baggage không được tự động extract/inject qua propagator composite đó. Kiểm tra danh sách propagator được hỗ trợ trong Java Agent/SDK version đang chạy; cấu hình này không thay thế việc lọc baggage nếu ứng dụng vẫn tự đọc hoặc tự chuyển tiếp header.

Khi tự quản lý một transport hoặc integration chưa được instrument, có thể dùng propagator theo mẫu:

~~~java
TextMapGetter<HttpServletRequest> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(HttpServletRequest request) {
        return Collections.list(request.getHeaderNames());
    }

    @Override
    public String get(HttpServletRequest request, String key) {
        return request.getHeader(key);
    }
};

Context extracted = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), request, getter);
~~~

Đoạn mã minh họa bước extract, không phải một servlet filter hoàn chỉnh. Sau khi extract, ứng dụng phải áp dụng chính sách trust/baggage của mình trước khi dùng context cho request. Nếu dùng Java Agent, hãy ưu tiên cơ chế instrumentation có sẵn và tránh extract lần thứ hai.

Để inject vào request outbound, dùng propagator trên context đã được chọn:

~~~java
openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(safeContext, outboundRequest, setter);
~~~

Trong ví dụ, safeContext là context đã được chọn và làm sạch theo policy trước khi gọi outbound service. Không tự copy toàn bộ header từ inbound request sang outbound request. Chỉ inject các trường propagation được phép; không chuyển tiếp Authorization, cookie, session token hoặc header nội bộ khác trừ khi giao thức ứng dụng có quy định riêng và có kiểm soát.

## Chính sách tiếp tục trace hay tạo trace mới

Khi nhận một remote parent hợp lệ, ứng dụng có thể tiếp tục trace để nối span hiện tại với upstream. Điều này hữu ích khi các service nội bộ cùng tuân thủ một chính sách tracing và có thể xác thực nguồn gửi.

Tại public ingress hoặc ranh giới với đối tác, cần quyết định liệu remote parent có được tin cậy để nối trực tiếp hay không. Có hai lựa chọn kiến trúc:

1. **Tiếp tục trace bên ngoài:** dùng remote span context làm parent sau khi kiểm tra tính hợp lệ và nguồn gửi. Giữ liên kết xuyên dịch vụ, nhưng phải kiểm soát ảnh hưởng của trace flags, tracestate và baggage.
2. **Bắt đầu trace mới tại ranh giới:** tạo root span mới theo chính sách nội bộ; nếu cần liên hệ với trace bên ngoài, có thể thêm link đến remote SpanContext đã parse hợp lệ. Không mang theo baggage bên ngoài nếu chưa được lọc.

Ví dụ ý tưởng bắt đầu root span mới và giữ liên hệ bằng link:

~~~java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("public-api.request")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent();

if (remote.isValid()) {
    builder.addLink(remote);
}

Span serverSpan = builder.startSpan();
try (Scope scope = Context.root().with(serverSpan).makeCurrent()) {
    handleRequest();
} finally {
    serverSpan.end();
}
~~~

Đây là mẫu minh họa cho một ingress chủ động tách trace. Cần áp dụng baggage đã lọc vào context nội bộ nếu nghiệp vụ cần các giá trị được cho phép. setNoParent() ngăn remote span trở thành parent; addLink() lưu quan hệ tham chiếu mà không nhập trace bên ngoài vào cây parent-child mới.

Không phải mọi public endpoint đều cần tạo trace mới. Quyết định phụ thuộc threat model, khả năng xác thực upstream, yêu cầu liên kết phân tán và chính sách sampling. Hãy ghi rõ chính sách cho từng ingress thay vì để hành vi phụ thuộc ngẫu nhiên vào client.

## Cờ sampled không phải quyết định bảo mật

Trace flags trong traceparent có thể cho biết upstream đánh dấu trace là sampled. Với sampler kiểu ParentBased, quyết định từ remote parent có thể ảnh hưởng đến việc span ở service hiện tại được sample hay không. Vì vậy, một caller bên ngoài có thể cố gửi sampled flag để tăng lượng trace được ghi, làm tăng chi phí hoặc tạo áp lực lên pipeline.

Các nguyên tắc:

- Không coi sampled flag là quyền được phép ghi dữ liệu hoặc vượt qua rate limit.
- Kiểm tra sampler thực tế của Java SDK/Agent; ParentBased sampler có hành vi khác root sampler.
- Với upstream không tin cậy, cân nhắc policy tại ingress để không phụ thuộc mù quáng vào sampled flag.
- Nếu tạo trace mới tại trust boundary, dùng sampling policy nội bộ cho root span mới.
- Theo dõi tỷ lệ sampled, export volume và bất thường theo caller/tenant.

Sampling là quyết định về chi phí và khả năng quan sát, không phải authorization. Dù trace bị unsampled, request vẫn phải đi qua authentication, authorization và audit logging của ứng dụng.

## Baggage cần allowlist và giới hạn

Baggage được thiết kế để chuyển các cặp key/value qua nhiều service. Vì được propagation, một giá trị được thêm ở ingress có thể đi qua nhiều hop và đến các backend telemetry. Baggage không phải nơi lưu bí mật hoặc hồ sơ người dùng.

Không đưa các dữ liệu sau vào baggage:

- Access token, refresh token, API key hoặc session cookie.
- Password, credential, private key hoặc secret.
- Email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân nếu không có mục đích và cơ sở xử lý phù hợp.
- Nội dung request, query string đầy đủ hoặc dữ liệu thanh toán.
- Thông tin phân quyền như isAdmin=true để dịch vụ sau tin dùng.

Chỉ cho phép key thực sự cần qua nhiều service. Với mỗi key, xác định nguồn tạo, kiểu dữ liệu, độ dài tối đa, thời gian tồn tại và nơi được phép nhận.

Ví dụ allowlist ở mức ứng dụng:

~~~java
Baggage safeBaggage = Baggage.builder()
    .put("request.class", validatedRequestClass)
    .put("tenant.tier", tierFromTrustedTenantRegistry)
    .build();

Context safeContext = safeBaggage.storeInContext(internalContext);
~~~

Ví dụ chỉ đưa vào baggage hai giá trị đã được xác minh và chuẩn hóa. Không lấy tenant.tier trực tiếp từ header hoặc baggage inbound; lấy từ registry hoặc identity layer đáng tin cậy.

Nếu ứng dụng cần giữ trace context inbound nhưng không muốn chuyển baggage, có thể tạo context nội bộ mới chỉ chứa span đã chọn và baggage allowlist. Không mặc định rằng extract xong thì toàn bộ baggage nên được giữ lại.

### Giới hạn kích thước và cardinality

Một caller có thể gửi baggage rất lớn, nhiều key hoặc value dài để tăng CPU, memory và kích thước header ở mọi hop. Cần:

- Giới hạn tổng header size tại gateway/server.
- Giới hạn số key và độ dài value được ứng dụng chấp nhận.
- Từ chối hoặc loại bỏ key ngoài allowlist.
- Chuẩn hóa ký tự và encoding.
- Không đưa giá trị thay đổi theo từng request vào metric labels nếu gây cardinality cao.
- Theo dõi baggage bị loại bỏ và request bị từ chối vì header không hợp lệ.

Không cần giữ baggage chỉ vì propagator có thể parse nó. Propagation là khả năng kỹ thuật; việc chấp nhận và chuyển tiếp là quyết định của chính sách dữ liệu.

## Xử lý tracestate tại trust boundary

tracestate có thể chứa thông tin vendor-specific và được chuyển tiếp qua các hệ thống tracing. Ở ranh giới với bên ngoài:

- Không dùng tracestate để xác thực caller, tenant hoặc quyền.
- Không tự diễn giải các key vendor không thuộc quyền kiểm soát của ứng dụng.
- Cân nhắc loại bỏ hoặc chỉ giữ phần được phép khi rời khỏi trust domain.
- Giới hạn tổng header theo HTTP server/proxy policy.
- Tránh ghi nguyên header vào application log.

Nếu hệ thống cần giữ tracestate để liên kết trace với vendor backend, xác định rõ vendor và dữ liệu nào được phép vượt qua ranh giới. Tracestate có thể tiết lộ topology hoặc thông tin nội bộ nếu được chuyển tiếp không kiểm soát.

## Propagation qua message broker

Với Kafka, RabbitMQ hoặc broker khác, trace context thường được inject vào message headers/metadata khi publish và extract khi consume. Message có thể nằm trong queue nhiều giờ hoặc nhiều ngày, được replay hoặc chuyển qua dead-letter queue. Do đó, context bên ngoài có thể tồn tại lâu hơn một HTTP request.

Các nguyên tắc:

- Xác thực producer bằng broker ACL và workload identity.
- Chỉ đọc các propagation headers đã quy định; không tin mọi header tùy ý.
- Kiểm tra kích thước và giá trị của trace context/baggage.
- Không lưu token hoặc PII trong baggage vì message có thể được giữ lâu và replay.
- Khi chuyển message sang trust domain khác, áp dụng lại policy propagation.
- Với batch consumer, tạo quan hệ span phù hợp; không gộp context của nhiều message thành một parent duy nhất nếu chúng có nguồn khác nhau.
- Khi retry hoặc dead-letter, giữ correlation cần thiết nhưng tránh lan truyền baggage không còn phù hợp.

Trace context của message giúp liên kết producer và consumer. Nó không thay thế xác thực message, kiểm tra chữ ký, ACL topic hoặc kiểm soát quyền xử lý nghiệp vụ.

## Bảo vệ ranh giới tại OpenTelemetry Collector

Collector có thể là điểm ingress tập trung cho telemetry từ nhiều service. Receiver cần được bảo vệ như một API:

- Dùng TLS hoặc mTLS khi dữ liệu đi qua network không hoàn toàn tin cậy.
- Cấu hình authentication extension/receiver auth phù hợp với Collector version và deployment.
- Dùng network policy/firewall để giới hạn workload có thể gửi OTLP.
- Tách receiver hoặc Collector pool theo trust domain khi cần cách ly mạnh.
- Giới hạn request size, connection, rate và resource usage.
- Không cho phép public client gửi telemetry trực tiếp vào Collector production nếu không có gateway/auth policy.

Collector processors có thể lọc hoặc xóa attributes trước khi export. Ví dụ, transform processor với OTTL có thể xóa một key nhạy cảm trong span attributes:

~~~yaml
processors:
  transform/redact:
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "http.request.header.authorization")
~~~

Đây là ví dụ minh họa; key thực tế và component syntax cần khớp Collector version. Redaction tại Collector là lớp phòng vệ bổ sung. Tốt nhất không thu thập secret ngay từ instrumentation, vì dữ liệu có thể đã đi qua network và tồn tại trong receiver/buffer trước khi processor xóa.

Không dùng routing theo tenant.id hoặc baggage để thay thế authentication. Nếu Collector route telemetry theo tenant, tenant attribute phải được tạo từ nguồn tin cậy hoặc được xác minh ở gateway trước khi tới Collector. Backend credentials và quyền truy cập cần bảo vệ riêng.

## Ngữ cảnh request và Resource attributes

Resource mô tả nguồn phát telemetry, còn request context mô tả một thao tác cụ thể. Trong một JVM phục vụ nhiều tenant, không gắn tenant hiện tại vào Resource vì Resource được chia sẻ bởi nhiều span/log/metric của tiến trình.

| Thông tin | Vị trí phù hợp thường gặp | Lưu ý |
|---|---|---|
| service.name | Resource | Tên service ổn định |
| service.instance.id | Resource | Định danh instance |
| deployment.environment.name | Resource | Môi trường triển khai |
| Tenant đã xác thực cho request | Span/log attributes | Gắn sau authentication và theo chính sách dữ liệu |
| Request class đã kiểm tra | Span/log attributes hoặc baggage allowlist | Không dùng làm quyền truy cập |
| User ID | Chỉ ghi nếu có nhu cầu hợp lệ và đã giảm định danh | Ưu tiên pseudonymous identifier; tránh PII trực tiếp |

Nếu một workload chỉ phục vụ một tenant và được cô lập riêng, tenant identity có thể là Resource attribute sau khi deployment identity được xác minh. Cần bảo đảm pod/process không xử lý request của tenant khác.

## Nhật ký và dữ liệu nhạy cảm

Trace context thường được log để hỗ trợ correlation. Tuy nhiên, không ghi toàn bộ inbound headers hoặc baggage vào log. Các header như Authorization, Cookie, Set-Cookie, X-Api-Key và dữ liệu định danh có thể chứa thông tin nhạy cảm.

Khi ghi log:

- Chỉ ghi Trace ID và Span ID cần thiết để correlation.
- Không ghi nguyên baggage hoặc tracestate.
- Redact authorization/cookie/token trước khi ghi.
- Không ghi body hoặc query string đầy đủ nếu chứa dữ liệu cá nhân/secret.
- Kiểm soát quyền truy cập log backend và retention.
- Kiểm tra exception message có thể chứa request values hoặc credentials.

Logs và traces thường được lưu trong hệ thống khác nhau. Chính sách bảo mật cần áp dụng nhất quán ở cả hai nơi, bao gồm quyền truy cập, retention, export và xóa dữ liệu theo yêu cầu.

## Kiểm thử context bên ngoài

Tạo test matrix cho từng ingress:

| Tình huống | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Context hợp lệ từ service nội bộ đã xác thực | traceparent/tracestate chuẩn | Tiếp tục trace theo trust policy |
| Request public không có context | Không có trace headers | Tạo trace mới theo sampler nội bộ |
| Traceparent sai định dạng | Trace ID/Span ID không hợp lệ | Propagator bỏ context không hợp lệ; request vẫn theo authentication bình thường |
| Sampled flag bị bật từ client không tin cậy | trace flags yêu cầu sampled | Không để caller tự quyết định quota/authorization; áp dụng ingress sampling policy |
| Baggage chứa token | authorization=... | Loại bỏ; không log hoặc forward |
| Baggage có key ngoài allowlist | tenant.id=... do client tự gửi | Không dùng làm security identity; chỉ giữ nếu policy cho phép |
| Baggage/header quá lớn | Nhiều key hoặc value dài | Từ chối hoặc loại bỏ theo giới hạn server/gateway |
| Tracestate vendor không được phép | Vendor entry không nằm trong policy | Loại bỏ hoặc không forward qua trust boundary |
| Message được replay | Context cũ trong message header | Xác thực message và áp dụng policy consumer hiện tại |
| Tenant header giả mạo | Client gửi tenant khác | Identity layer xác định tenant thật; route theo giá trị đã xác minh |

Các bước kiểm thử:

1. Gửi request không có context và xác nhận server span được tạo.
2. Gửi traceparent hợp lệ từ upstream tin cậy và xác nhận parent/trace ID theo policy.
3. Gửi traceparent hợp lệ từ public client và kiểm tra hành vi continue/new-root đã định.
4. Thử sampled flag bật/tắt và đo sampling/export volume.
5. Gửi baggage hợp lệ, ngoài allowlist, chứa secret và quá kích thước.
6. Kiểm tra headers outbound chỉ chứa context được phép.
7. Xác minh logs/traces không lưu token, cookie hoặc PII bị cấm.
8. Kiểm tra Collector receiver auth, processor redaction và backend tenant isolation.
9. Thử message replay/DLQ nếu hệ thống dùng messaging.

Không chỉ kiểm tra span có xuất hiện hay không. Cần xác minh trace parent/link, baggage được giữ hay loại đúng chính sách, sampling rate và không có dữ liệu nhạy cảm trong backend.

## Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Request public gắn vào trace không mong muốn | Ingress tiếp tục remote parent không tin cậy | Kiểm tra trust policy và parent/link behavior |
| Trace bị sample nhiều bất thường | Remote sampled flag được ParentBased sampler tôn trọng | Kiểm tra sampler và nguồn traceparent |
| Tenant route sai | Dùng tenant.id từ baggage/header chưa xác thực | Lấy tenant từ identity layer và ghi đè giá trị ngoài |
| Baggage xuất hiện ở backend không liên quan | Propagator tự động forward baggage qua nhiều hop | Kiểm tra allowlist và outbound injection |
| Header quá lớn hoặc request chậm | Baggage/tracestate không bị giới hạn | Kiểm tra proxy/server limits và giới hạn key/value |
| Trace bị đứt tại gateway | Gateway không forward traceparent hoặc tạo root mới theo policy | Kiểm tra propagator và quyết định trust boundary |
| Trace có span cha giả | Caller tự tạo traceparent và được tiếp tục không kiểm tra | Phân loại ingress, cân nhắc new-root/link |
| Secret xuất hiện trong log | Log toàn bộ headers hoặc exception chứa request data | Redact tại nguồn và kiểm tra pipeline log |
| Context bị nhân đôi hoặc span lồng sai | Java Agent và filter thủ công cùng extract/instrument | Chọn một cơ chế sở hữu HTTP instrumentation |
| Collector nhận telemetry từ nguồn lạ | Receiver thiếu auth hoặc network policy | Bật TLS/auth và giới hạn ingress |

## Checklist thiết kế

- Phân loại nguồn gửi theo trust domain trước khi bật propagation.
- Xác thực caller bằng authentication/mTLS; không dùng trace context làm danh tính.
- Xác định khi nào tiếp tục remote parent và khi nào tạo root span mới.
- Dùng link nếu cần giữ quan hệ với trace bên ngoài mà không nhận nó làm parent.
- Kiểm tra ảnh hưởng của remote sampled flag đến sampler thực tế.
- Allowlist baggage keys, giới hạn số key và độ dài value.
- Không đưa secret, token, PII hoặc quyền truy cập vào baggage/tracestate.
- Chỉ gắn tenant identity sau khi xác thực; không tin header/baggage do client tự gửi.
- Không gắn tenant theo request vào Resource của JVM phục vụ nhiều tenant.
- Không tự extract/inject trùng khi Java Agent đã instrument HTTP.
- Kiểm soát propagation qua messaging, retry và dead-letter queue.
- Bảo vệ Collector receiver bằng TLS/mTLS, auth và network policy.
- Redact dữ liệu nhạy cảm trước khi export; tránh thu thập secret ngay từ đầu.
- Kiểm thử context hợp lệ, giả mạo, thiếu, quá lớn và sampled flag bất thường.
- Xác minh dữ liệu cuối ở traces, logs và backend theo tenant.

Ngữ cảnh nhận từ bên ngoài giúp nối trace qua gateway, service và message broker, nhưng mọi header đều cần được xem xét theo ranh giới tin cậy. Trace context phục vụ tương quan, baggage chỉ nên mang dữ liệu tối thiểu đã được cho phép, còn danh tính và quyền truy cập phải đến từ authentication của ứng dụng. Khi xác định chính sách remote parent, kiểm soát sampled flag, lọc baggage và bảo vệ Collector ingress, hệ thống Java/Spring Boot có thể giữ được khả năng quan sát xuyên dịch vụ mà không biến propagation thành đường đưa dữ liệu giả mạo hoặc nhạy cảm vào hệ thống.
