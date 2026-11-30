# Liên kết yêu cầu trình duyệt với backend traces

Khi người dùng báo màn hình giỏ hàng chậm, biểu đồ CPU của API và thời gian tải trang chỉ cho thấy những phần riêng của sự việc. Để đi tới nguyên nhân, cần chọn đúng yêu cầu mà trình duyệt đã gửi, mở trace xử lý yêu cầu đó ở backend, rồi đối chiếu các span, lỗi và tài nguyên liên quan.

Bài học thuộc chương **RUM và Session Replay**, tập trung vào Datadog Browser RUM và APM cho các yêu cầu HTTP bằng Fetch hoặc XMLHttpRequest. Người học sẽ hiểu cách truyền trace context, cấu hình đích được phép, xác minh liên kết và điều tra khi dữ liệu không khớp. Các tên miền, dịch vụ, phiên bản và số liệu bên dưới là ví dụ tự dựng. Code và bài thực hành dành cho môi trường lab đã có quyền sử dụng; bài viết không thực hiện thay đổi hệ thống thật.

## 1. Hai luồng dữ liệu gặp nhau ở đâu

Browser RUM mô tả trải nghiệm phía trình duyệt. APM mô tả xử lý phía dịch vụ. Kết nối hai tín hiệu giúp chuyển từ một resource HTTP tới trace tương ứng, rồi quay lại bối cảnh frontend. Khả năng này được mô tả trong [Monitoring Resource Performance của Datadog](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_resource_performance/).

```mermaid
flowchart LR
    UI[Người dùng thao tác] --> BR[Trình duyệt có Browser RUM]
    BR -->|Resource và bối cảnh view| RI[Thu nhận RUM]
    BR -->|HTTP kèm trace context| GW[Gateway hoặc reverse proxy]
    GW --> API[cart-api có APM]
    API --> INV[inventory-api có APM]
    API -->|Spans| TI[Thu nhận APM]
    INV -->|Spans| TI
    RI --> DD[Liên kết trong Datadog]
    TI --> DD
```

Sơ đồ tách đường gửi telemetry khỏi đường gọi API nghiệp vụ. API vẫn xử lý giỏ hàng; Browser SDK gửi dữ liệu quan sát theo cấu hình riêng. Việc gọi API thành công không tự chứng minh dữ liệu RUM đã tới Datadog, cũng như thấy RUM không chứng minh backend đã xuất span.

Ví dụ, cùng màn hình có ba resource: tải ảnh sản phẩm, đọc giỏ hàng và lấy gợi ý từ bên thứ ba. Bài điều tra giỏ hàng cần chọn resource đọc giỏ hàng. Một trace của API gợi ý xuất hiện gần thời điểm đó chưa đủ chứng minh nó là nguyên nhân.

## 2. Phân biệt session, view, resource và trace

Bối cảnh RUM có nhiều cấp. Resource và các event khác được liên kết với view bằng `view.id`; `session.id` nhận diện phiên RUM. Resource có thông tin như phương thức, URL và mã trạng thái HTTP cho Fetch/XHR. Đây là mô hình được mô tả trong [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

| Định danh hoặc khái niệm | Dùng để trả lời | Điều cần giữ riêng |
| --- | --- | --- |
| RUM session | Các view thuộc hành trình quan sát nào? | Một session có thể chứa nhiều lần gọi API |
| RUM view | Resource xuất hiện trong bối cảnh màn hình nào? | Một view có nhiều resource song song |
| RUM resource | Lần yêu cầu cụ thể nào đang được xem? | Cùng URL có thể được gọi nhiều lần |
| Trace ID | Các span thuộc lần xử lý phân tán nào? | Không dùng session ID thay trace ID |
| Span ID và parent relationship | Thao tác nào sinh thao tác tiếp theo? | ID của span con khác ID của span cha |
| Business operation ID | Nghiệp vụ nào có thể trải qua nhiều request? | Không thay thế cấu trúc trace |

W3C Trace Context dùng `traceparent` để mang định danh trace, định danh parent và flags; `tracestate` mang trạng thái bổ sung của hệ thống tracing. Các hop tiếp nối trace có thể tạo span mới và cập nhật parent context. Vì vậy, không yêu cầu mọi span ID phải bằng nhau. Xem [đặc tả W3C Trace Context](https://www.w3.org/TR/trace-context/).

Khi đọc ảnh chụp hoặc bản ghi chẩn đoán, giữ ID dưới dạng chuỗi nguyên vẹn. Không tự chuyển ID dài qua kiểu số JavaScript để so sánh: thao tác chuyển đổi không cần thiết có thể làm mất chính định danh cần đối chiếu.

## 3. Điều kiện để một request có liên kết hữu ích

Theo [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum), Browser RUM cần khai báo `service`, chọn URL qua `allowedTracingUrls` và có backend HTTP được instrument để tiếp nhận distributed tracing.

Trước khi chỉnh code, lập bản đồ một đường gọi cụ thể:

```text
Ứng dụng: storefront-web
Môi trường: lab
View: cart
Request: GET https://api.example.test/v1/cart
Đường đi: edge -> cart-api -> inventory-api
Dữ liệu quan sát: RUM app lab và APM lab trong phạm vi Datadog đã xác định
Chủ sở hữu: nhóm web, nhóm edge, nhóm cart
```

Bản đồ giúp tìm đúng người kiểm tra từng điểm. Người quản lý RUM không nhất thiết sở hữu cấu hình gateway; nhóm API cần biết request có qua edge nào trước khi vào server.

Xác nhận riêng rằng tài khoản đang xem được cả RUM và APM phù hợp. Nếu ứng dụng lab gửi sang một tổ chức hoặc site khác với nơi đang tìm trace, chỉnh bộ lọc màn hình sẽ không đưa dữ liệu về đúng nơi.

Một bằng chứng hoàn chỉnh gồm resource RUM, request đã phát, server span tương ứng và đường nối có thể kiểm tra. Chỉ nhìn thấy một nút dẫn tới APM mà chưa kiểm tra nội dung trace vẫn có thể chọn nhầm lần gọi.

## 4. Gắn tên frontend và backend theo vai trò

Ví dụ frontend mang `service: storefront-web`, backend mang `service: cart-api`, còn dịch vụ tồn kho mang `service: inventory-api`. Tên khác nhau giúp hiểu ranh giới trách nhiệm. Không đổi mọi service thành một tên để làm chúng có vẻ đã kết nối.

Tổ chức quy ước `env` để nhóm dữ liệu đúng môi trường, đồng thời giữ `version` theo bản phát hành thực của từng thành phần. Web phiên bản `web-lab-01` có thể gọi API phiên bản `api-lab-03`; số phiên bản của hai sản phẩm không cần bằng nhau.

Khi điều tra hồi quy sau deploy, ghi cả hai phiên bản và cửa sổ rollout. Nếu chỉ ghi version frontend, người đọc có thể bỏ qua thay đổi API xảy ra cùng lúc. Nếu chỉ giữ URL, họ có thể trộn request lab với request thật có cùng đường dẫn.

Danh tính service hỗ trợ định hướng và phân nhóm. Quan hệ giữa một resource với đúng trace vẫn cần context truyền theo request và dữ liệu của lần xử lý đó.

## 5. Cấu hình Browser RUM cho một API lab

Ví dụ sau là mẫu tích hợp npm cho ứng dụng lab dùng Browser SDK tương thích. Giả định luồng consent của ứng dụng đã cho phép thu thập trước khi thực thi đoạn khởi tạo; SDK chỉ được khởi tạo một lần. Thay placeholder bằng cấu hình lab thực và chọn `site` theo tổ chức Datadog. Giá trị `datadoghq.com` bên dưới chỉ minh họa site US1.

```javascript
import { datadogRum } from '@datadog/browser-rum';

function isLabCartApi(rawUrl) {
  try {
    const target = new URL(rawUrl);
    return target.origin === 'https://api.example.test'
      && target.pathname.startsWith('/v1/');
  } catch {
    return false;
  }
}

// Chạy một lần sau quyết định consent của ứng dụng lab.
datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID_LAB>',
  clientToken: '<CLIENT_TOKEN_LAB>',
  site: 'datadoghq.com',
  service: 'storefront-web',
  env: 'lab',
  version: 'web-lab-01',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  defaultPrivacyLevel: 'mask',
  trackResources: true,
  trackUserInteractions: true,
  trackLongTasks: true,
  propagateTraceBaggage: false,
  traceSampleRate: 100,
  traceContextInjection: 'sampled',
  allowedTracingUrls: [
    {
      match: isLabCartApi,
      propagatorTypes: ['tracecontext'],
    },
  ],
});
```

`allowedTracingUrls` chấp nhận matcher và cấu hình propagator. `traceSampleRate`, `traceContextInjection` và `propagateTraceBaggage` là các tham số tracing riêng. Đối chiếu kiểu và tùy chọn với [API RumInitConfiguration](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html) của phiên bản đã cài.

Mẫu cố ý dùng sampling cao cho ít thao tác kiểm chứng trong lab. Khi áp dụng vào lưu lượng thật, chọn chính sách thu thập dựa trên nhu cầu điều tra và ngân sách. Không để một buổi kiểm chứng ngắn trở thành cấu hình thu thập toàn bộ vô thời hạn.

Mẫu không ghi Replay vì mục tiêu bài là nối request với trace. Việc RUM có resource và trace không phụ thuộc vào việc có bản quay Session Replay cho cùng phiên.

## 6. Chọn URL theo origin và phạm vi API

Chuỗi trong `allowedTracingUrls` được so khớp theo tiền tố URL; regex cần được ràng buộc rõ. Matcher dạng hàm cho phép kiểm tra thêm. Xem quy tắc tại [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

Hàm trong ví dụ kiểm tra `origin` rồi mới kiểm tra path. Do đó các đầu vào sau có kết quả theo chính logic của hàm:

| URL kiểm chứng của ví dụ | Match | Lý do |
| --- | --- | --- |
| `https://api.example.test/v1/cart` | Có | Đúng origin và prefix path |
| `https://api.example.test/v1/items?limit=5` | Có | Query không thay đổi path được xét |
| `https://api.example.test/admin` | Không | Ngoài phạm vi `/v1/` |
| `https://api.example.test.evil.test/v1/cart` | Không | Host thuộc origin khác |
| `https://third-party.example/v1/cart` | Không | Bên thứ ba |
| `http://api.example.test/v1/cart` | Không | Scheme khác |
| `https://api.example.test:8443/v1/cart` | Không | Port khác |

Các tên miền trên chỉ dùng minh họa, không phải địa chỉ để gửi thử lưu lượng. Nếu lab dùng port hoặc origin khác, cập nhật quy tắc có chủ đích rồi kiểm tra lại các trường hợp đúng và sai.

Đừng mở matcher thành mọi URL chỉ vì một request chưa có trace. Trước tiên xem URL thực trong Network, gồm host, path và redirect. URL của RUM intake, CDN ảnh hoặc nhà cung cấp thanh toán không tự trở thành backend do nhóm mình quản lý.

## 7. Hai phía phải hiểu cùng định dạng context

Ví dụ dùng `tracecontext`, nên backend phải tiếp nhận W3C Trace Context. Nếu hệ thống dùng Datadog propagator hoặc một định dạng hỗ trợ khác, chọn định dạng phù hợp cho đường đi và phiên bản SDK; không thêm tất cả định dạng chỉ để thử vận may. Datadog mô tả tương thích OpenTelemetry tại [Correlate RUM and Traces](https://docs.datadoghq.com/opentelemetry/correlate/rum_and_traces/).

Ở phía dịch vụ, tracing cần thực hiện hai chiều:

1. Đọc context đến trước khi tạo span server tương ứng.
2. Giữ active context trong quá trình xử lý đồng bộ hoặc bất đồng bộ.
3. Truyền context phù hợp khi gọi HTTP tới dịch vụ tiếp theo.
4. Gửi span qua đường thu nhận APM đã cấu hình.

Các tùy chọn extract và inject có thể khác nhau theo thư viện. Tài liệu [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/?tab=java) của Datadog phân biệt hai chiều này và cách tùy chỉnh theo ngôn ngữ.

Nếu `cart-api` đọc đúng context nhưng thư viện gọi `inventory-api` không được instrument, đoạn đầu vẫn có thể nối được trong khi downstream bị tách. Lúc đó sửa phần truyền context giữa hai dịch vụ; thay cấu hình Browser RUM không khắc phục được một hop backend đã mất context.

Không tự ghép header bằng session ID, copy trace ID cũ vào mọi request hoặc ghi đè context do tracer đang quản lý. Mục tiêu là để instrumentation và propagator bảo toàn quan hệ của từng lần gọi.

## 8. Cross-origin cần CORS phù hợp với header thực tế

Giả sử frontend là `https://shop.example.test`, API là `https://api.example.test`. Hai origin khác nhau. Việc thêm tracing headers có thể làm phát sinh preflight. Browser kiểm tra method và headers qua request `OPTIONS`; kết quả preflight có thể được cache. Xem [hướng dẫn CORS của MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

Ví dụ trao đổi HTTP dưới đây được tự dựng cho một request POST JSON dùng W3C Trace Context. Danh sách header cần khớp request thật; đây không phải cấu hình server hoàn chỉnh.

```http
OPTIONS /v1/cart HTTP/1.1
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,traceparent,tracestate
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: content-type,traceparent,tracestate
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Response của request POST thực cũng cần chính sách CORS phù hợp, chẳng hạn `Access-Control-Allow-Origin` tương ứng. Nếu có credential như cookie cross-origin, cần cấu hình credential và origin cụ thể theo chính sách ứng dụng; không dùng wildcard để thay thế việc xác định quyền truy cập.

Nếu đổi propagator hoặc bật baggage, xem lại `Access-Control-Request-Headers` thực. Cấu hình cho `traceparent` và `tracestate` không bao quát tự động các header `x-datadog-*`, `b3` hay `baggage`.

`Access-Control-Allow-Headers` cho phép header request. `Access-Control-Expose-Headers` có vai trò cho phép JavaScript đọc thêm header response. Đổi expose headers không giải quyết việc trình duyệt bị chặn trước khi gửi request đã instrument.

## 9. Gateway, CDN và reverse proxy là các điểm cần quan sát

Lập bảng theo đường đi của ví dụ, dùng một request lab đã được nhận diện:

| Điểm kiểm tra | Bằng chứng cần đối chiếu | Câu hỏi tiếp theo |
| --- | --- | --- |
| Browser | Headers của request thực sau preflight | Context đã được thêm chưa? |
| Edge nhận request | Sự hiện diện của tracing header, theo công cụ được phép | Edge đã nhận đúng request nào? |
| Edge chuyển upstream | Chính sách forward hoặc context của span edge | Header được giữ hay context được tiếp nối? |
| Server entry | Trace ID và parent relationship của span server | Tracer có extract đúng không? |
| HTTP client backend | Span client và context downstream | Hop tiếp theo có cùng đường trace không? |

Gateway có tracing có thể tạo span mới rồi truyền context tiếp. Khi đó parent ID thay đổi là điều có thể hợp lý. Điều cần xác minh là quan hệ tiếp nối, thay vì yêu cầu mọi byte header giữ nguyên qua mọi thành phần.

Nếu proxy không được instrument và có chính sách lọc header, kiểm tra đúng allowlist hoặc cấu hình forward đang áp dụng. Nếu proxy có chủ đích restart trace ở ranh giới tin cậy, ghi lại quyết định kiến trúc và cơ chế liên kết được hỗ trợ; không tự bỏ chính sách bảo vệ để làm đường trace liền nét.

Chỉ thu bằng chứng đủ cho chẩn đoán. Không ghi toàn bộ header request vào log dùng chung vì chúng có thể chứa credential hoặc dữ liệu nghiệp vụ không liên quan.

## 10. Xác minh từ Browser Network trước

Thực hiện một thao tác được kiểm soát sau khi SDK đã khởi tạo, chẳng hạn mở giỏ hàng chứa sản phẩm giả. Mở Developer Tools, tìm đúng Fetch/XHR theo method, URL và thời điểm.

Tại request thực, kiểm tra:

- Đích có đúng origin và path theo matcher không.
- Context có đúng định dạng đã chọn không.
- Nếu có preflight, server có trả lời cho bộ headers thực không.
- Request có được gửi tiếp, bị chặn CORS, bị hủy hay nhận response không.
- Có redirect, cache hoặc Service Worker làm đường đi khác giả định ban đầu không.

Tài liệu Datadog giới hạn liên kết tracing này ở các request phát sau khi SDK được khởi tạo; tài liệu HTML đầu tiên và request quá sớm không có bảo đảm liên kết theo cơ chế đó. Xem [giới hạn Browser RUM–APM](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

Việc thu được resource sớm và việc chèn context trước khi request rời trình duyệt là hai vấn đề khác nhau. Không suy luận rằng một resource xuất hiện trong danh sách có nghĩa Browser SDK đã kịp thêm tracing header cho lần gọi ấy.

Không dùng cURL thay cho toàn bộ kiểm chứng trình duyệt. Một HTTP client gửi thành công chưa chứng minh browser đã vượt qua kiểm tra CORS hoặc SDK đã instrument đúng thời điểm.

## 11. Đi từ RUM resource tới APM rồi quay lại

Trong Datadog, chọn đúng RUM application, môi trường và cửa sổ thời gian. Mở view chứa thao tác giỏ hàng, tìm resource API đã đối chiếu ở Browser Network. Kiểm tra URL, method, status và thời lượng của resource đó.

Tài liệu Datadog nêu truy vấn `@_dd.trace_id:*` để tìm resource có trace reference và mô tả điều hướng hai chiều giữa RUM và APM. Tham khảo [Correlate RUM and Traces](https://docs.datadoghq.com/opentelemetry/correlate/rum_and_traces/). Tên vùng giao diện có thể khác theo phiên bản sản phẩm; chọn phần trace của đúng resource.

```text
@type:resource @_dd.trace_id:*
```

Truy vấn trên là điểm bắt đầu trong RUM Explorer, cần thêm bộ lọc application, env, host hoặc view tương ứng. Có trace reference chưa chứng minh trace còn mở được tại thời điểm điều tra; tiếp tục kiểm tra trong APM.

Khi trace mở được, xác nhận server span có đúng service và endpoint, đúng cửa sổ thời gian và chuỗi downstream hợp lý. Nếu quay lại RUM, kiểm tra resource đang xem có đúng lần gọi ban đầu, nhất là khi trang polling liên tục hoặc có retry.

Lưu liên kết điều tra theo quyền truy cập của nhóm và ghi bối cảnh tối thiểu. Đồng nghiệp mở được một trace nhưng thiếu phiên bản web hoặc view sẽ khó hiểu tại sao người dùng gặp vấn đề ở thao tác đó.

## 12. Sampling có nhiều lớp và nhiều mục tiêu

`sessionSampleRate` điều khiển mức thu thập session RUM; `sessionReplaySampleRate` áp dụng trong phạm vi session được thu thập để chọn Replay. Hai tham số này không thay nhau. Xem [hướng dẫn Browser RUM sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

`traceSampleRate` là điều khiển tracing từ browser. Với `traceContextInjection: 'sampled'`, phần không được browser chọn không bị áp quyết định sampling của browser; backend tiếp tục theo chính sách của mình. Nó không bảo đảm mọi trace backend đều nối ngược về một RUM resource. Xem [cách phối hợp sampling RUM–APM](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/?tab=browserrum).

Trong một lần kiểm chứng thiếu trace, ghi rõ cấu hình thực của cả browser lẫn backend. Đừng kết luận propagation hỏng chỉ từ một request không được chọn mẫu. Ngược lại, nâng sampling cũng không sửa được header bị proxy bỏ hoặc tracer không hoạt động.

Không dùng phép nhân đơn giản các tỷ lệ cấu hình để khẳng định tỷ lệ request liên kết quan sát được. Đơn vị chọn mẫu có thể khác đơn vị request; lưu lượng mỗi phiên và quan hệ giữa quyết định chọn mẫu cũng khác nhau. Tài liệu [nâng cấp Browser SDK](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/) nêu thay đổi sampling xác định theo session ở v7, nên cần ghi rõ phiên bản khi phân tích.

Đối với bài lab ít request, sampling cao giúp giảm một nguồn nhiễu. Khi vận hành, đo kết quả thực theo cohort thay vì coi tỷ lệ cấu hình là cam kết độ phủ.

## 13. Ingestion khác retention và khả năng mở lại trace

Trace phải đi qua pipeline thu nhận trước khi có thể được giữ lại theo chính sách lưu trữ. Retention filter tác động lên span đã được ingest; một filter không thể phục hồi request chưa từng được instrument hoặc span chưa từng được gửi. Xem [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Một tình huống thường gặp là resource còn có trace reference nhưng không tìm được trace trong cửa sổ lịch sử đang xem. Tách các câu hỏi:

1. Trace có từng đến Datadog ở thời điểm request xảy ra không?
2. Dữ liệu có thuộc phạm vi retention còn hiệu lực không?
3. Bộ lọc env, service, thời gian và quyền truy cập có đúng không?
4. Có đang chọn tập dữ liệu tìm kiếm phù hợp với tình trạng trace không?

Trong lab, kiểm chứng sớm sau thao tác rồi ghi lại bằng chứng. Nếu chờ lâu mới mở lần đầu, khó phân biệt lỗi truyền context với giới hạn lưu trữ.

Đối với vận hành dài hạn, chọn nhóm endpoint hoặc hành trình cần giữ bằng chứng để điều tra, xác định owner và ngân sách. Mở rộng retention là một thay đổi chính sách dữ liệu; không mặc nhiên là cách sửa mọi trường hợp thiếu liên kết.

## 14. Resource duration và server span đo hai ranh giới

Performance Resource Timing mô tả các mốc trong quá trình lấy resource của browser. Một số trường bị giới hạn với resource cross-origin nếu không có `Timing-Allow-Origin` phù hợp. Đây là vấn đề khả năng nhìn timing, khác với CORS cho request và khác với trace propagation. Xem [PerformanceResourceTiming trên MDN](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming).

Ví dụ, resource ở browser mất 1.200 ms, còn server span của `cart-api` mất 750 ms. Phần chênh không tự bằng “network latency = 450 ms”. Hai khoảng đo có thể có điểm đầu và điểm cuối khác nhau, đồng thời có proxy, xếp hàng, kết nối, tải response hoặc các đoạn không được instrument.

Tương tự, action hiển thị kết quả có thể mất lâu hơn cả resource vì còn parse dữ liệu, chạy JavaScript và render. Cần đặt ba lớp cạnh nhau:

| Khoảng đo | Câu hỏi thích hợp |
| --- | --- |
| Hành động hoặc readiness ở frontend | Người dùng chờ kết quả hữu ích bao lâu? |
| HTTP resource của browser | Lần lấy dữ liệu này diễn ra ra sao? |
| Server và downstream spans | Backend đã tiêu thời gian ở thao tác nào? |

Không cộng mọi span con vì các nhánh có thể chạy song song và span cha có thể bao trùm span con. Không trừ hai số tổng rồi gắn nhãn nguyên nhân nếu chưa có bằng chứng thời gian ở ranh giới tương ứng.

## 15. Tình huống: nút giỏ hàng chờ hơn hai giây

Giả sử một phiên lab có timeline tự dựng:

```text
0 ms       Người dùng mở giỏ hàng
120 ms     Frontend phát GET /v1/cart
1.520 ms   Resource hoàn tất, tổng resource khoảng 1.400 ms
2.250 ms   Giao diện hiển thị giỏ hàng đầy đủ
```

Trace của đúng resource cho thấy server span khoảng 1.100 ms. Trong đó, một thao tác gọi tồn kho kéo dài khoảng 900 ms; các span khác nhỏ hơn. Điều này tạo hai hướng kiểm tra độc lập:

- Trong request đã chọn, backend có một nhánh tồn kho chiếm phần đáng kể thời gian server.
- Sau khi resource hoàn tất, frontend vẫn cần thêm thời gian trước khi hiển thị kết quả hữu ích.

Đừng tổng hợp thành kết luận “tồn kho gây toàn bộ 2.250 ms”. Tiếp tục đối chiếu span tồn kho, log theo context có sẵn, và các tín hiệu hạ tầng trong cùng khoảng thời gian. Phía frontend cần xem long task, xử lý dữ liệu và render tương ứng.

Thử nghiệm có thể tách thành thay đổi tối ưu lời gọi tồn kho và thay đổi render giỏ hàng, mỗi lần có giả thuyết riêng. Đo lại cùng thao tác, dữ liệu giả, thiết bị và mức tải để thấy cơ chế nào thực sự cải thiện.

Một trace giải thích một lần xử lý. Trước khi quyết định rollout rộng, so sánh thêm phân phối và số mẫu của nhóm người dùng liên quan.

## 16. Retry, polling và cache làm quan hệ khó đọc hơn

Giả sử frontend gọi `GET /v1/cart`, nhận timeout rồi retry. Có thể có hai resource và hai lần xử lý backend khác nhau. Cùng path, cùng session và cách nhau rất ít thời gian vẫn chưa đủ coi đó là một request.

Khi chọn resource, ghi thứ tự lần thử, thời điểm, status và kết quả người dùng nhìn thấy. Nếu request đầu bị hủy từ browser, backend có thể vẫn đang làm việc tùy kiến trúc và cơ chế hủy; đừng dùng trạng thái frontend để suy đoán chắc chắn vòng đời server.

Polling có thể tạo nhiều request đúng về kỹ thuật nhưng không phải request quan trọng cho thao tác hiện tại. Xác định thao tác nào cần dữ liệu nào, rồi chọn lần gọi tương ứng thay vì mở trace đầu tiên trong cửa sổ.

Nếu browser hoặc CDN trả dữ liệu từ cache mà không gọi origin, việc không có server trace ở origin có thể phù hợp với đường đi thực. Xác minh cache và edge trước khi tăng sampling hoặc kết luận SDK hỏng.

Nếu Service Worker tham gia, ghi rõ request bị xử lý ở đâu và runtime nào phát yêu cầu tiếp. Đừng giả định toàn bộ đường gọi được instrument giống HTTP phát trực tiếp từ trang.

## 17. Có lỗi frontend nhưng không có server error, và ngược lại

HTTP 200 ở resource chỉ xác nhận mã trạng thái của response. Ứng dụng có thể không xử lý được payload, vi phạm hợp đồng dữ liệu hoặc phát sinh lỗi render sau đó. Khi điều tra, xem error frontend và logic nghiệp vụ liên quan mà không thu toàn bộ response body vào telemetry.

Ở chiều ngược lại, một downstream span có lỗi có thể được backend xử lý bằng fallback. Người dùng vẫn thấy màn hình thành công nhưng chất lượng hoặc độ trễ thay đổi. Cần đọc đường điều khiển của request thay vì đồng nhất mọi span lỗi với sự cố mà người dùng đã nhìn thấy.

CORS hoặc lỗi kết nối có thể khiến browser không đọc được một response dù backend đã xử lý yêu cầu. Bằng chứng Network và server giúp phân biệt với trường hợp request bị chặn trước khi rời browser.

Khi viết kết luận, tách bốn trạng thái: thao tác người dùng, request browser, kết quả backend và kết quả hiển thị. Chỉ ghép chúng thành nguyên nhân khi quan hệ đã được kiểm tra.

## 18. Chẩn đoán theo điểm đầu tiên mất bằng chứng

| Triệu chứng | Kiểm tra gần nhất | Hướng xử lý theo bằng chứng |
| --- | --- | --- |
| Không có session hoặc resource RUM | SDK, consent, sampling, intake và bộ lọc | Khôi phục việc thu nhận RUM trước |
| Có resource, không có tracing headers | Init timing, URL matcher, propagator và sampling | Kiểm chứng trên một request mới sau init |
| Preflight thất bại | Bộ method và headers thực, response OPTIONS | Sửa CORS đúng origin và nhu cầu request |
| Browser gửi context, server không nhận | Đường edge/proxy và chính sách forwarding | Khoanh hop làm mất context |
| Server nhận context nhưng mở trace mới | Extractor, định dạng và chính sách tiếp nối | Đối chiếu cấu hình tracer của runtime |
| Server span có nhưng downstream tách | Instrumentation HTTP client và async context | Sửa ở hop backend bị đứt |
| Trace reference có, trace không mở được | Thời gian, retention, quyền và phạm vi dữ liệu | Phân biệt liên kết với khả năng lưu/mở lại |
| Trace mở được nhưng không đúng request | Retry, polling, redirect và cửa sổ thời gian | Chọn lại resource với định danh phù hợp |
| Backend nhanh nhưng người dùng vẫn chậm | Resource timing, long tasks và readiness | Điều tra phần ngoài server span |

Datadog liệt kê ad blocker, hạn chế mạng, CSP và thứ tự khởi tạo là những nguyên nhân thiếu dữ liệu Browser RUM. Xem [Troubleshooting Browser SDK Issues](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/). Với một browser không gửi được RUM, sửa extractor backend sẽ không tạo ra session còn thiếu.

Bảng trên là cách tổ chức điều tra, không phải danh sách thay đổi cần áp dụng đồng loạt. Mỗi lần chọn một giả thuyết, một bằng chứng xác nhận hoặc bác bỏ, rồi kiểm tra lại.

## 19. Giữ context trong phạm vi tin cậy

Trace context là dữ liệu từ client và có thể bị tạo hoặc sửa ngoài luồng ứng dụng bình thường. Không dùng trace ID, sampled flag hoặc một giá trị baggage để xác thực người dùng, phân quyền hoặc quyết định nghiệp vụ. Các cân nhắc tin cậy được nêu trong [phần bảo mật của W3C Trace Context](https://www.w3.org/TR/trace-context/#security-considerations).

Browser SDK v7 bật `propagateTraceBaggage` theo mặc định; tùy chọn liên quan việc truyền user/account context và có thể làm thay đổi yêu cầu CORS. Ví dụ bài học đặt `false` rõ ràng vì không cần truyền danh tính đó. Xem [hướng dẫn nâng cấp Browser SDK](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Không đưa email, access token, số thẻ hoặc ID nghiệp vụ nhạy cảm vào trace header tự dựng. Hạn chế URL query chứa bí mật ngay ở thiết kế ứng dụng; việc mask nội dung Replay không tự xử lý toàn bộ metadata URL, error hoặc log.

Khi gửi bằng chứng điều tra, ưu tiên liên kết nội bộ và các trường đã giảm nhạy cảm. Nếu cần xem header, chỉ kiểm tra các trường cần thiết ở môi trường được phép; không phát tán HAR đầy đủ chứa cookie hoặc authorization.

## 20. Đo độ phủ liên kết và chi phí bằng mẫu số rõ ràng

Một chỉ số vận hành tự định nghĩa cho cohort có thể là:

```text
Độ phủ trace reference trong cohort RUM
  = số resource HTTP đủ điều kiện có trace reference
    / số resource HTTP đủ điều kiện được quan sát trong RUM
```

Phải định nghĩa “đủ điều kiện”: đúng application, env, first-party API, loại request, cửa sổ thời gian và phiên bản cấu hình. Chỉ số này mô tả tập resource RUM quan sát được, không phải toàn bộ request của mọi người truy cập.

Theo dõi thêm tỷ lệ reference có thể mở thành trace trong điều kiện truy cập và cửa sổ điều tra đã chọn. Đó là chỉ số khác, chịu tác động của việc thu nhận và lưu trữ. Gộp hai chỉ số sẽ làm khó phân biệt propagation hỏng với trace không còn khả dụng.

Khi thay sampling hoặc SDK, đối chiếu byte ingest và số span indexed, cùng service/env và ingestion reason. Datadog cung cấp các usage metrics như `datadog.estimated_usage.apm.ingested_bytes` và `datadog.estimated_usage.apm.indexed_spans`; xem [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Một phiên có thể phát nhiều request và mỗi request có nhiều span. Vì thế không dự toán chi phí APM chỉ bằng số session RUM. Đặt owner, cửa sổ thử, tín hiệu sử dụng và điều kiện thu hồi trước khi tăng độ phủ thu thập trên lưu lượng lớn.

## 21. Thực hành nối một request lab tới backend

Bài thực hành này là hướng dẫn để người học tự làm trên lab, không phải kết quả đã thực thi. Cần một frontend và API do nhóm quản lý, có dữ liệu giả, Browser SDK phù hợp, APM đang hoạt động và quyền xem telemetry liên quan.

1. **Chọn một đường gọi.** Ghi view, method, URL, service backend và các hop proxy. Chọn request phát sau init và không dùng thao tác thanh toán thật.
2. **Giữ phạm vi nhỏ.** Bật tracing cho đúng origin/path lab, chọn một propagator mà backend hỗ trợ, kiểm tra consent và giới hạn lượng request.
3. **Xác minh browser.** Thực hiện một thao tác, kiểm tra request thực, tracing headers và preflight nếu có. Không chỉ xác minh bằng HTTP client ngoài browser.
4. **Xác minh RUM.** Mở đúng application/env/window, tìm resource tương ứng và kiểm tra trace reference.
5. **Xác minh APM.** Mở trace, đối chiếu server span, service, endpoint, parent relationship và downstream. Quay lại đúng resource ban đầu.
6. **Tạo một tình huống chậm có kiểm soát.** Dùng khả năng mô phỏng được chuẩn bị trong lab, chẳng hạn trì hoãn ở một endpoint thử; tránh phát tải hoặc thay đổi dịch vụ dùng chung.
7. **Đối chiếu ranh giới.** So resource timing, server span và thời điểm UI sẵn sàng. Ghi điều biết được và phần chưa được instrument.
8. **Thu hồi cấu hình thử.** Trả chính sách sampling và mô phỏng về trạng thái lab đã thỏa thuận, giữ lại ghi chép kết quả đã giảm dữ liệu nhạy cảm.

Có thể thử trường hợp âm bằng cách chọn một URL lab nằm ngoài matcher và xác minh hành vi dự kiến. Không phá CORS hoặc tắt tracer trên môi trường dùng chung để tạo lỗi minh họa.

Tiêu chí đạt của bài thực hành là giải thích được đường đi của một request cụ thể và chứng minh bằng RUM cùng APM. Chỉ thấy một flame graph hoặc chỉ có ảnh header chưa hoàn thành chuỗi bằng chứng.

## 22. Mẫu bàn giao điều tra liên kết RUM–APM

```text
Phạm vi:
  RUM application, site/tổ chức và env:
  Service/version frontend và backend:
  View, cửa sổ thời gian, loại browser:

Request đã chọn:
  Method và URL đã giảm dữ liệu nhạy cảm:
  Lần thử, trạng thái và thời lượng resource:
  Đường proxy/CDN/Service Worker nếu có:

Chuỗi liên kết:
  Thời điểm SDK init và matcher đang áp dụng:
  Propagator và bằng chứng header cần thiết:
  Resource RUM, trace reference và server span:
  Downstream nối đúng hoặc hop mất context:

Phân tích:
  Kết quả người dùng nhìn thấy:
  Ranh giới resource, server và readiness:
  Sampling, retention hoặc giới hạn quan sát:
  Giả thuyết, bằng chứng và điều chưa kết luận:

Hành động:
  Thay đổi đề xuất và owner:
  Cách kiểm chứng, phạm vi rollout và thu hồi:
  Tác động tới dữ liệu thu thập và ngân sách:
```

Liên kết trình duyệt với backend có giá trị khi người vận hành giữ được danh tính của từng request qua các ranh giới. Chọn đúng resource, truyền context tương thích, kiểm tra từng hop và hiểu sampling cùng retention sẽ giúp chuyển từ trải nghiệm người dùng tới bằng chứng backend. Kết hợp trace với timing frontend, log và hạ tầng để chọn thay đổi có thể kiểm chứng trong đúng phạm vi sự cố.
