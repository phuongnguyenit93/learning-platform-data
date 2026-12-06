# Chọn propagator tương thích khi tích hợp hệ thống cũ

Một ứng dụng Java/Spring Boot hiện đại có thể dùng W3C Trace Context, trong khi một dịch vụ cũ vẫn truyền trace bằng B3 hoặc header riêng của nền tảng tracing trước đây. Nếu hai phía không hiểu cùng định dạng, trace sẽ bị tách tại ranh giới tích hợp: dịch vụ mới tạo trace ID khác, hoặc request downstream không nhận được parent context.

OpenTelemetry dùng **propagator** để đọc context từ metadata của request đến và ghi context vào metadata của request đi. Khi kết nối hệ thống cũ, cần chọn định dạng tương thích ở ranh giới, sau đó chuẩn hóa luồng bên trong hệ thống. W3C Trace Context thường là lựa chọn phù hợp cho giao tiếp mới; B3, Jaeger hoặc AWS X-Ray có thể cần thiết khi một phụ thuộc cũ chưa thể nâng cấp.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, việc chọn propagator cần bảo đảm trace ID, parent span và sampling flags được giữ đúng qua HTTP hoặc message broker, đồng thời tránh phát nhiều định dạng mâu thuẫn hoặc truyền metadata nhạy cảm.

## 1. Propagator làm gì?

Propagator chuyển `Context` qua ranh giới tiến trình. Với HTTP, nó đọc và ghi headers; với message broker, nó đọc và ghi message metadata/headers. Propagator không tự tạo span nghiệp vụ và không thay thế instrumentation của HTTP client/server.

Hai thao tác chính:

- **Extract:** đọc trace context từ carrier của request đến và tạo một `Context` chứa remote parent.
- **Inject:** lấy context hiện tại và ghi thông tin trace vào carrier của request đi.

```mermaid
flowchart LR
    A[Legacy service] -->|B3 headers| B[Compatibility boundary]
    B -->|Extract B3| C[OpenTelemetry Context]
    C -->|Inject W3C| D[Spring Boot service]
    D -->|traceparent / tracestate| E[Modern downstream]
```

Ở ví dụ này, lớp tương thích hiểu định dạng B3 ở đầu vào rồi chuyển tiếp trace context theo W3C. Các dịch vụ mới không cần mang logic B3 đi khắp mã nguồn; chúng dùng W3C thống nhất sau ranh giới chuyển đổi.

## 2. Các định dạng thường gặp

| Định dạng | Header thường gặp | Đặc điểm |
|---|---|---|
| W3C Trace Context | `traceparent`, `tracestate` | Chuẩn phổ biến của W3C; phù hợp làm định dạng mặc định cho hệ thống mới |
| W3C Baggage | `baggage` | Truyền metadata ngữ cảnh bổ sung, tách biệt với traceparent |
| B3 single-header | `b3` | Gói trace ID, span ID và sampling state trong một header |
| B3 multi-header | `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled`, `X-B3-Flags` | Biểu diễn B3 bằng nhiều header riêng |
| Jaeger | `uber-trace-id` | Định dạng propagation của hệ sinh thái Jaeger cũ |
| AWS X-Ray | `X-Amzn-Trace-Id` | Định dạng trace header của AWS X-Ray |

Không phải mọi OpenTelemetry Java distribution đều đóng gói mọi propagator. W3C Trace Context và Baggage là lựa chọn nền tảng phổ biến; B3, Jaeger, X-Ray hoặc các định dạng khác có thể cần extension hoặc module riêng. Kiểm tra danh sách propagator và tên cấu hình được hỗ trợ bởi đúng phiên bản Java Agent/SDK đang chạy.

## 3. W3C Trace Context làm định dạng mặc định

W3C Trace Context truyền quan hệ trace bằng `traceparent` và có thể mang trạng thái vendor qua `tracestate`.

`traceparent` có dạng tổng quát:

```text
version-trace-id-parent-id-trace-flags
```

Ví dụ:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong đó:

- `version` xác định phiên bản định dạng header.
- `trace-id` định danh trace và được giữ nguyên qua các dịch vụ trong cùng hành trình.
- `parent-id` là span ID của hoạt động gửi request ngay trước đó.
- `trace-flags` chứa cờ như sampled flag.

Khi dịch vụ nhận request, server instrumentation extract context và tạo server span làm con của remote parent. Khi dịch vụ đó gọi downstream, client instrumentation inject context mới với span ID của client span làm parent ID tiếp theo. Vì vậy, trace ID giữ nguyên nhưng parent span ID thay đổi theo từng hop.

Với dịch vụ mới, nên bật `tracecontext` và chỉ bật `baggage` nếu ứng dụng thực sự cần truyền baggage:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

Tương đương bằng JVM system property:

```bash
-Dotel.propagators=tracecontext,baggage
```

## 4. Khi nào cần B3?

B3 thường xuất hiện trong hệ thống đã dùng Zipkin hoặc các thư viện tracing cũ. Một số dịch vụ gửi B3 single-header (`b3`), số khác gửi B3 multi-header (`X-B3-*`). Đây là hai cách biểu diễn của cùng họ định dạng, nhưng cấu hình propagator phải khớp với dạng mà peer thực sự gửi và mong đợi.

Ví dụ cấu hình thường gặp trong các bản Java Agent/SDK có hỗ trợ B3:

```bash
# B3 single-header
OTEL_PROPAGATORS=b3

# Hoặc B3 multi-header
OTEL_PROPAGATORS=b3multi
```

Không đặt cả hai giá trị theo kiểu tùy ý. Xác nhận peer dùng `b3` hay nhóm `X-B3-*`, sau đó kiểm tra tên propagator được hỗ trợ trong bản phát hành đang dùng. Nếu cần tương thích cả hai kiểu ở một gateway, hãy dùng adapter hoặc cấu hình composite có chủ đích và quy định rõ cách xử lý khi cả hai cùng xuất hiện.

## 5. Jaeger và AWS X-Ray trong hệ thống cũ

Một số hệ thống có thể còn truyền `uber-trace-id` của Jaeger hoặc `X-Amzn-Trace-Id` của AWS X-Ray. Các propagator tương ứng giúp OpenTelemetry đọc hoặc ghi định dạng mà peer cũ yêu cầu.

Ví dụ cấu hình có thể gặp ở các bản phân phối hỗ trợ các extension này:

```bash
OTEL_PROPAGATORS=jaeger
```

Hoặc:

```bash
OTEL_PROPAGATORS=xray
```

Tên chính xác và khả năng hỗ trợ phụ thuộc Java Agent/SDK distribution. Nếu không tìm thấy propagator trong runtime, không tự thay bằng `tracecontext` rồi giả định header cũ sẽ được hiểu. Hãy bổ sung extension tương ứng hoặc chuyển đổi tại gateway.

Không nên giữ nhiều định dạng legacy chỉ vì một hệ thống từng sử dụng chúng. Ghi nhận rõ peer nào cần định dạng nào, chủ sở hữu của integration và kế hoạch loại bỏ khi dịch vụ được nâng cấp.

## 6. Chọn chiến lược tương thích

Có ba cách triển khai thường gặp:

| Chiến lược | Cách hoạt động | Khi phù hợp | Rủi ro cần quản lý |
|---|---|---|---|
| Một định dạng chung | Tất cả dịch vụ dùng W3C Trace Context | Hệ thống mới hoặc đã nâng cấp đồng bộ | Dịch vụ cũ không hiểu header W3C có thể làm đứt trace |
| Chuyển đổi tại gateway | Gateway extract định dạng legacy và inject W3C vào mạng nội bộ | Hệ thống có ranh giới legacy rõ ràng | Gateway phải bảo toàn trace ID, sampling semantics và xử lý lỗi header |
| Dual-read/dual-write tạm thời | Một ranh giới đọc hoặc phát nhiều định dạng trong giai đoạn chuyển đổi | Di chuyển theo từng dịch vụ | Header xung đột, tăng kích thước request và khó xác định nguồn sự thật |

Ưu tiên chuẩn hóa tại một ranh giới tương thích. Khi đã chuyển đổi, các dịch vụ nội bộ dùng một định dạng chính. Chỉ duy trì dual-write trong thời gian di trú có thời hạn, có đo lường và có tiêu chí kết thúc rõ ràng.

## 7. Tránh xung đột khi có nhiều loại header

Một request có thể đồng thời mang `traceparent` và B3 headers. Điều này có thể xảy ra khi gateway dual-write hoặc khi một client cũ và mới cùng thêm header. Nếu hai định dạng chứa trace ID hoặc parent span ID khác nhau, dịch vụ nhận không thể tự suy ra header nào là nguồn đúng.

Không nên để nhiều propagator cạnh tranh mà không có quy tắc. Hãy quyết định trước:

1. Header nào là nguồn ưu tiên tại từng ranh giới.
2. Nếu header ưu tiên không hợp lệ, có được fallback sang định dạng khác không.
3. Nếu hai header hợp lệ nhưng khác nhau, chọn một nguồn theo cấu hình tin cậy và ghi nhận sự kiện chẩn đoán; không ghép các trường từ hai trace khác nhau.
4. Định dạng nào sẽ được inject ra downstream.
5. Thời điểm loại bỏ header legacy.

Composite propagator có thể extract hoặc inject nhiều định dạng, tùy cấu hình và thứ tự. Nó không thay thế một chính sách phân giải xung đột nghiệp vụ. Nếu dual-read, cần kiểm thử trường hợp chỉ có W3C, chỉ có B3, cả hai giống nhau, cả hai khác nhau và một header sai định dạng.

## 8. Ví dụ chuyển đổi B3 đầu vào sang W3C đầu ra

Một compatibility adapter có thể đọc B3 từ request legacy rồi phát W3C cho dịch vụ mới. Đoạn mã dưới đây minh họa phần extract và inject với B3 multi-header. Trong ứng dụng Spring Boot, thao tác này thường được đặt ở gateway filter hoặc middleware tại ranh giới, không rải trong từng service method.

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.extension.trace.propagation.B3Propagator;

import java.util.Map;

TextMapGetter<Map<String, String>> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

Context extracted = B3Propagator.injectingMultiHeaders()
        .extract(Context.root(), legacyHeaders, getter);

Map<String, String> downstreamHeaders = new java.util.HashMap<>();
W3CTraceContextPropagator.getInstance()
        .inject(extracted, downstreamHeaders, setter);
```

Ví dụ giả định dependency `opentelemetry-extension-trace-propagators` tương thích đã được thêm và `legacyHeaders` chứa header của request cũ. Trong code thực tế, cần kiểm tra `SpanContext` được extract có hợp lệ trước khi quyết định chuyển tiếp; nếu không hợp lệ, áp dụng chính sách tạo trace mới hoặc từ chối header theo yêu cầu của gateway. Không lấy trace ID từ B3 và parent span ID từ W3C để ghép thành một context mới.

Khi đã cấu hình SDK với propagator chuẩn, các HTTP client instrumentation có thể tự inject W3C. Adapter chỉ cần xử lý định dạng legacy ở phía nhận. Tránh tự inject thêm W3C nếu HTTP instrumentation đã làm việc đó, vì có thể tạo header trùng hoặc bị ghi đè.

## 9. Composite propagator và dual-write

Nếu một giai đoạn chuyển đổi cần phát cả W3C và B3, OpenTelemetry Java cho phép kết hợp nhiều `TextMapPropagator`:

```java
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.extension.trace.propagation.B3Propagator;

TextMapPropagator dualFormat = TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        B3Propagator.injectingMultiHeaders());

ContextPropagators propagators = ContextPropagators.create(dualFormat);
```

Composite propagator có thể inject cả hai định dạng trên cùng carrier. Khi dùng để extract, thứ tự và hành vi kết hợp của các propagator cần được hiểu và kiểm thử theo phiên bản API. Nếu hai định dạng đầu vào có trace context khác nhau, không dựa vào thứ tự composite như một chính sách ưu tiên ngầm.

Dual-write làm tăng kích thước headers và có thể tạo nhiều nguồn dữ liệu không thống nhất nếu một proxy chỉ sửa một định dạng. Chỉ bật khi có peer cần nó, theo dõi tỷ lệ lưu lượng legacy và đặt mốc loại bỏ cụ thể.

## 10. Baggage không phải trace context

W3C Baggage truyền metadata bổ sung qua header `baggage`. Nó không xác định trace ID hoặc parent span ID. Baggage có thể hữu ích khi downstream cần một số thông tin ngữ cảnh nhỏ như phân nhóm tenant đã được mã hóa hoặc loại luồng xử lý, nhưng không nên dùng để mang dữ liệu nhạy cảm.

Không đưa vào baggage:

- Access token, session ID, cookie hoặc API key.
- Email, số điện thoại, thông tin thanh toán hoặc dữ liệu cá nhân.
- Payload request hoặc giá trị có kích thước lớn.
- Giá trị có cardinality rất cao nếu không cần thiết cho mục tiêu quan sát.

Baggage có thể được truyền qua nhiều dịch vụ và ra khỏi vùng tin cậy ban đầu. Chỉ cho phép các key nằm trong danh sách rõ ràng, giới hạn kích thước và loại bỏ key không được phép tại gateway. Đừng nhầm việc có header `baggage` với việc trace context đã được truyền đúng.

## 11. Trust boundary và sampling flags

Trace headers là metadata phục vụ quan sát, không phải cơ chế xác thực. Một client bên ngoài có thể tự gửi `traceparent`, B3 hoặc baggage. Không dùng trace ID để cấp quyền, xác định danh tính người dùng hoặc liên kết một giao dịch bảo mật.

Sampling flags từ bên ngoài cũng cần được xem xét theo ranh giới tin cậy. Nếu một nguồn không đáng tin có thể ép sampled flag bật, nó có thể làm tăng lượng trace được giữ và chi phí telemetry. Với traffic công khai, gateway có thể cần chuẩn hóa hoặc thay đổi chính sách sampling cho remote parent theo cấu hình của SDK/Collector. Không thay trace ID một cách tùy tiện nếu vẫn cần liên kết request; hãy tách quyết định tin cậy sampling khỏi việc giữ định danh trace.

Khi nhận header:

1. Kiểm tra định dạng và độ dài theo chuẩn.
2. Không tin baggage hoặc trace metadata như dữ liệu xác thực.
3. Chọn rõ nguồn header được phép tại ranh giới.
4. Đặt chính sách sampling phù hợp với nguồn nội bộ và bên ngoài.
5. Tránh ghi toàn bộ header vào log vì có thể chứa metadata nhạy cảm hoặc không kiểm soát.

## 12. HTTP và messaging cần cùng một chiến lược

Với HTTP, propagator thao tác trên headers. Với message broker, propagator thao tác trên message properties hoặc headers. Producer inject context khi publish; consumer extract context trước khi xử lý. Cần thống nhất định dạng qua cả hai loại ranh giới.

Nếu HTTP dùng W3C nhưng message producer chỉ ghi B3, trace có thể bị tách khi công việc chuyển từ request sang queue. Có thể dùng adapter tại producer/consumer hoặc cấu hình cùng propagator ở cả hai phía. Với batch consumer nhận nhiều message thuộc các trace khác nhau, cân nhắc span links thay vì chọn một message làm parent duy nhất.

Đối với message headers, xác nhận broker không loại bỏ hoặc biến đổi các header như `traceparent`, `tracestate`, `b3` hay `uber-trace-id`. Kiểm tra giới hạn kích thước header và cách serialize metadata của client library.

## 13. Quy trình di trú từ B3 sang W3C

Một lộ trình có kiểm soát có thể gồm các bước:

1. **Lập bản đồ peer:** xác định dịch vụ nào phát/nhận W3C, B3 single, B3 multi, Jaeger hoặc X-Ray.
2. **Chọn định dạng nội bộ:** thống nhất W3C Trace Context cho các dịch vụ mới và giao tiếp nội bộ sau gateway.
3. **Đặt adapter tại biên:** extract định dạng legacy từ peer cũ rồi inject W3C sang dịch vụ mới.
4. **Dual-write có chọn lọc:** chỉ phát thêm định dạng cũ cho peer chưa thể nâng cấp; ghi rõ thời hạn và chủ sở hữu.
5. **Kiểm tra liên thông:** so sánh trace ID, parent span ID và sampled flag ở từng hop.
6. **Đo mức sử dụng legacy:** theo dõi tỷ lệ request còn dùng header cũ và xác định dịch vụ chưa di trú.
7. **Loại bỏ legacy:** tắt dual-write, sau đó tắt dual-read khi không còn peer cần định dạng cũ.
8. **Xác nhận sau di trú:** kiểm tra trace qua HTTP và messaging, đồng thời xác nhận baggage và sampling policy vẫn đúng.

Không nên để chế độ dual-format tồn tại vô thời hạn. Mỗi định dạng bổ sung làm tăng bề mặt tương thích và số tình huống cần kiểm thử.

## 14. Ma trận kiểm thử propagator

| Đầu vào | Propagator nhận | Đầu ra mong đợi | Kiểm tra |
|---|---|---|---|
| Chỉ `traceparent` hợp lệ | W3C | W3C `traceparent` mới với cùng trace ID | Parent span ID đổi theo span gửi |
| Chỉ B3 single | B3 single | W3C tại ranh giới chuẩn hóa | Trace ID và sampling semantics được giữ |
| Chỉ B3 multi | B3 multi | W3C tại ranh giới chuẩn hóa | Các trường X-B3 được đọc đúng |
| Chỉ `uber-trace-id` | Jaeger extension | W3C tại ranh giới chuẩn hóa | Trace ID và parent được chuyển đổi |
| Chỉ `X-Amzn-Trace-Id` | X-Ray extension | W3C nếu adapter hỗ trợ | Kiểm tra mapping và sampled state |
| Cả W3C và B3, giống nhau | Chính sách dual-read đã chọn | Một context thống nhất | Không tạo span hoặc trace trùng |
| Cả W3C và B3, khác nhau | Chính sách conflict rõ ràng | Chọn nguồn theo trust boundary hoặc từ chối | Không ghép trường từ hai trace |
| Header sai định dạng | Extractor xử lý theo chuẩn | Context mới hoặc fallback theo chính sách | Không làm request lỗi ngoài ý muốn |
| Không có trace header | Không có remote parent | Tạo root span mới | Trace ID mới được sinh tại dịch vụ |

Với mỗi ca, kiểm tra cả trace ID, parent span ID, sampled flag và `tracestate` nếu có. Chỉ xác nhận trace ID giống nhau là chưa đủ để chứng minh parent-child relationship đúng.

## 15. Chẩn đoán lỗi propagation

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace bị tách ở dịch vụ cũ | Dịch vụ chỉ hiểu B3 hoặc Jaeger | Xác định header mà peer thực sự nhận và cấu hình adapter |
| Dịch vụ không nhận parent | Propagator không được bật hoặc header bị proxy xóa | Kiểm tra `OTEL_PROPAGATORS`, gateway và message metadata |
| Trace ID đúng nhưng parent span sai | Inject sai context hoặc header bị ghi đè | Kiểm tra span current tại thời điểm inject |
| Hai định dạng có trace ID khác nhau | Dual-write hoặc client gửi header xung đột | Áp dụng quy tắc nguồn ưu tiên và kiểm tra gateway |
| Không tìm thấy B3 propagator | Extension không có trong distribution | Thêm dependency/agent extension tương thích hoặc chuyển đổi tại gateway |
| Trace bị sample quá nhiều | Tin sampled flag từ nguồn không tin cậy | Kiểm tra remote parent sampling policy |
| Baggage bị mất hoặc quá lớn | Proxy lọc header hoặc metadata vượt giới hạn | Kiểm tra allowlist, kích thước và cấu hình broker |

Khi điều tra, bắt đầu từ một request cụ thể và thu thập headers tại từng ranh giới được phép kiểm tra. Đối chiếu trace ID và parent span ID trước/sau gateway. Không chỉ xem cấu hình ở ứng dụng: proxy, service mesh, API gateway và broker client đều có thể xóa hoặc sửa metadata.

## 16. Checklist chọn propagator cho hệ thống Java/Spring Boot

- W3C Trace Context được chọn làm định dạng mặc định cho dịch vụ mới.
- Mỗi hệ thống legacy được ghi rõ định dạng và kiểu header đang dùng.
- B3 single và B3 multi được phân biệt; không giả định chúng là cùng một cấu hình.
- Jaeger hoặc X-Ray chỉ được bật khi có peer thực sự cần và runtime có extension tương ứng.
- Extract/inject được đặt tại ranh giới HTTP hoặc messaging phù hợp.
- Có quy tắc rõ ràng khi nhiều định dạng cùng xuất hiện và xung đột.
- Composite/dual-write chỉ dùng trong giai đoạn tương thích có thời hạn.
- Trace ID, parent span ID và sampled flag được kiểm tra qua nhiều hop.
- Baggage có allowlist, giới hạn kích thước và không chứa dữ liệu nhạy cảm.
- Trace headers không được dùng làm cơ chế xác thực hoặc phân quyền.
- Chính sách sampling xem xét trust boundary của remote parent.
- Có kế hoạch đo lường và loại bỏ định dạng legacy sau di trú.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chiến lược phù hợp thường là dùng W3C Trace Context làm chuẩn bên trong, chuyển đổi định dạng cũ tại gateway hoặc adapter, và chỉ dual-read/dual-write trong thời gian cần thiết. Cách tổ chức này giữ trace liên tục qua các dịch vụ Java/Spring Boot mà vẫn cho phép tích hợp có kiểm soát với hệ thống chưa thể nâng cấp ngay.
