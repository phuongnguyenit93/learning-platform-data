# Nhúng trang tìm kiếm hoặc trace bằng embedded mode

## Mục tiêu và bối cảnh

Trong quá trình vận hành, người dùng thường bắt đầu điều tra từ một hệ thống khác: trang quản trị đơn hàng, màn hình hỗ trợ khách hàng, dashboard SLO, alert hoặc trang chi tiết một request. Nếu phải mở thêm Jaeger, chọn đúng môi trường rồi tìm lại service hoặc trace ID, luồng làm việc bị ngắt quãng và dễ chọn nhầm dữ liệu.

Jaeger UI có thể được nhúng vào ứng dụng khác bằng `iframe`. Embedded mode giúp hiển thị phần nội dung Jaeger phù hợp hơn trong một vùng giao diện nhỏ. Có thể nhúng trang tìm kiếm với bộ lọc đã điền sẵn hoặc mở thẳng trang chi tiết của một trace khi ứng dụng đã có trace ID.

Trong Jaeger UI, chế độ nhúng được bật bằng query parameter `uiEmbed=v0`. Ví dụ, thêm tham số này vào URL trang search hoặc trang trace để dùng giao diện nhúng. Đây là cách nhúng giao diện người dùng, không phải một API dữ liệu mới. Với tích hợp máy-máy, truy vấn dữ liệu có cấu trúc hoặc tự động hóa, vẫn nên dùng Query API được tài liệu hóa của Jaeger v2.

Bài học này thuộc chương **Tùy biến và tích hợp** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là tạo deep link đến trang search hoặc trace, nhúng bằng iframe, truyền bộ lọc an toàn, xử lý xác thực và chính sách trình duyệt, đồng thời bảo đảm người dùng chỉ xem được dữ liệu thuộc môi trường họ được phép truy cập.

## Embedded mode hoạt động như thế nào?

Ứng dụng chủ (host application) tạo một iframe trỏ đến URL Jaeger UI. Jaeger Query phục vụ giao diện và truy vấn trace storage như khi người dùng mở Jaeger trong tab riêng. Tham số `uiEmbed=v0` yêu cầu UI chạy ở chế độ phù hợp cho vùng nhúng, giảm các phần điều hướng không cần thiết.

```mermaid
flowchart LR
    HOST[Ứng dụng chủ / portal] -->|Tạo iframe URL| FRAME[iframe: Jaeger UI uiEmbed=v0]
    FRAME -->|HTTP(S)| PROXY[Ingress / reverse proxy / auth gateway]
    PROXY --> UI[Jaeger Query và UI]
    UI --> API[Query API nội bộ của UI]
    API --> STORE[(Trace storage)]
```

Luồng này có một số đặc điểm:

- Trình duyệt tải Jaeger UI trong một browsing context riêng của iframe.
- Jaeger UI vẫn tự gọi các endpoint query của nó để lấy dữ liệu.
- Ứng dụng chủ điều khiển URL ban đầu và kích thước iframe.
- Nếu hai ứng dụng khác origin, same-origin policy ngăn host đọc trực tiếp DOM của Jaeger iframe.
- Quyền xem trace vẫn được quyết định bởi authentication, authorization và phạm vi dữ liệu ở gateway/backend.

`uiEmbed=v0` không biến Jaeger thành một widget có API JavaScript công khai để host điều khiển mọi thao tác. Hãy coi iframe là một trang UI độc lập. Nếu cần trao đổi dữ liệu có cấu trúc giữa hai ứng dụng, dùng API được hỗ trợ hoặc thiết kế một lớp tích hợp riêng; không dựa vào việc đọc DOM bên trong iframe khác origin.

## Nhúng trang tìm kiếm

Trang tìm kiếm phù hợp khi người dùng cần tiếp tục khám phá trace theo service, operation hoặc khoảng thời gian. URL search có thể chứa một số bộ lọc để mở Jaeger với ngữ cảnh ban đầu.

Ví dụ mở trang tìm kiếm của `checkout-service` trong một giờ gần nhất:

```text
https://jaeger.example.com/search?service=checkout-service&lookback=1h&uiEmbed=v0
```

Nhúng URL đó vào ứng dụng chủ:

```html
<iframe
  src="https://jaeger.example.com/search?service=checkout-service&amp;lookback=1h&amp;uiEmbed=v0"
  title="Trace search for checkout service"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; height: 720px; border: 0;"
></iframe>
```

Trong HTML, dấu `&` trong attribute có thể viết thành `&amp;`. Trình duyệt sẽ gửi query string đúng khi tải URL. Đặt `title` mô tả mục đích iframe để hỗ trợ accessibility; chiều cao cần đủ để người dùng thao tác với bộ lọc và danh sách kết quả.

Các bộ lọc thường dùng trên trang search gồm:

| Query parameter | Mục đích | Lưu ý |
|---|---|---|
| `service` | Chọn service cần tìm | Giá trị phải khớp service name được ghi trong trace. |
| `operation` | Giới hạn operation | Operation phụ thuộc instrumentation và có thể thay đổi theo phiên bản ứng dụng. |
| `lookback` | Khoảng thời gian lùi từ hiện tại | Chọn khoảng phù hợp với thời điểm sự cố và retention. |
| `minDuration` | Chỉ tìm trace có duration tối thiểu | Dùng định dạng duration mà UI phiên bản triển khai hỗ trợ. |
| `maxDuration` | Giới hạn duration tối đa | Có thể kết hợp với min duration để khoanh vùng. |
| `limit` | Giới hạn số kết quả | Giữ giá trị vừa đủ để tránh truy vấn quá rộng. |
| `uiEmbed` | Bật embedded mode | Dùng `v0` theo UI hỗ trợ của Jaeger. |

Các query parameter và cách parse có thể thay đổi theo phiên bản Jaeger UI. Hãy kiểm tra trên phiên bản đang triển khai trước khi đưa URL vào ứng dụng chính thức. Không truyền các giá trị không được UI hỗ trợ và không xem query parameter là cơ chế phân quyền.

## Nhúng trang chi tiết của một trace

Nếu ứng dụng chủ đã có trace ID, có thể mở trực tiếp trang trace thay vì yêu cầu người dùng tìm lại.

Ví dụ:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

Iframe tương ứng:

```html
<iframe
  src="https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0"
  title="Distributed trace details"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; height: 800px; border: 0;"
></iframe>
```

Trace ID phải lấy từ nguồn đáng tin cậy của ứng dụng, chẳng hạn log correlation field hoặc response header do backend tạo. Với trace context OpenTelemetry phổ biến, Trace ID có 128 bit (32 ký tự hexadecimal). Hãy xác minh format mà Jaeger version đang chạy hỗ trợ; không tự chuyển đổi một request ID nghiệp vụ thành trace ID.

Nếu trace không tồn tại hoặc đã hết retention, iframe sẽ hiển thị trạng thái không tìm thấy dữ liệu hoặc lỗi query. Ứng dụng chủ nên có thông báo dự phòng và liên kết mở Jaeger trong tab riêng để người dùng tiếp tục điều tra.

## Tạo URL động an toàn từ ứng dụng chủ

Không nối chuỗi URL trực tiếp từ dữ liệu không tin cậy. Hãy xác thực trace ID, dùng một Jaeger base URL được cấu hình trước và dùng `URL`/`URLSearchParams` để encode query parameter.

Ví dụ JavaScript:

```javascript
const JAEGER_BASE_URL = new URL("https://jaeger.example.com/");

function buildTraceUrl(traceId) {
  if (!/^[0-9a-fA-F]{32}$/.test(traceId)) {
    throw new Error("Trace ID không hợp lệ");
  }

  const url = new URL(`trace/${traceId.toLowerCase()}`, JAEGER_BASE_URL);
  url.searchParams.set("uiEmbed", "v0");
  return url.toString();
}

function buildSearchUrl(serviceName, lookback = "1h") {
  const url = new URL("search", JAEGER_BASE_URL);
  url.searchParams.set("service", serviceName);
  url.searchParams.set("lookback", lookback);
  url.searchParams.set("uiEmbed", "v0");
  return url.toString();
}

const frame = document.querySelector("#jaeger-frame");
frame.src = buildTraceUrl("4bf92f3577b34da6a3ce929d0e0e4736");
```

HTML:

```html
<iframe
  id="jaeger-frame"
  title="Jaeger trace details"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; min-height: 720px; border: 0;"
></iframe>
```

Nếu Jaeger được publish dưới path prefix, ví dụ `https://observability.example.com/jaeger/`, hãy đặt `JAEGER_BASE_URL` đúng path và kiểm tra reverse proxy chuyển tiếp path đó nhất quán. Không dùng địa chỉ DNS nội bộ như `jaeger-query.observability.svc.cluster.local` trong HTML được tải trên trình duyệt người dùng nếu máy người dùng không thể phân giải và truy cập địa chỉ đó.

### Chuyển giữa search và trace

Ứng dụng có thể hiển thị search iframe mặc định, sau đó chuyển sang trace iframe khi người dùng chọn một kết quả từ hệ thống nghiệp vụ. Chỉ cập nhật `src` sau khi trace ID đã được xác thực và người dùng có quyền xem môi trường tương ứng.

Không lấy hostname hoặc scheme từ query string do người dùng cung cấp. Nếu người dùng có thể điều khiển `src` tùy ý, iframe có thể trở thành điểm nhúng trang độc hại hoặc một kênh truy cập vào mạng nội bộ.

## Responsive layout và trải nghiệm người dùng

Jaeger UI được thiết kế như một trang web có kích thước viewport riêng. Khi nhúng, hãy dành đủ chiều cao cho timeline, danh sách span và bộ lọc.

Ví dụ CSS:

```css
.jaeger-embed {
  width: 100%;
  min-height: 720px;
  border: 0;
  display: block;
}

@media (max-width: 768px) {
  .jaeger-embed {
    min-height: 620px;
  }
}
```

Một số lưu ý UX:

- Đặt tiêu đề và mô tả rõ iframe đang hiển thị môi trường nào.
- Hiển thị service, trace ID hoặc thời gian tìm kiếm ở phần host nếu cần ngữ cảnh.
- Cho phép mở cùng URL trong tab riêng khi cần toàn màn hình.
- Tránh đặt iframe trong container có chiều cao cố định quá thấp gây nested scroll khó dùng.
- Dùng `loading="lazy"` nếu iframe nằm dưới fold và không cần tải ngay.
- Không tự động tải lại iframe theo chu kỳ ngắn; việc reload có thể tạo query traffic và làm người dùng mất trạng thái đang xem.
- Có trạng thái loading/error ở host nếu ứng dụng cần báo cho người dùng, nhưng lưu ý host không thể đọc nội dung lỗi nội bộ của iframe khác origin.

## Xác thực khi Jaeger được nhúng

Nhúng iframe không bỏ qua authentication. Trình duyệt vẫn phải xác thực với Jaeger Query hoặc gateway đứng trước nó.

Các mô hình thường gặp:

1. **Cùng origin:** ứng dụng chủ và Jaeger được publish dưới cùng origin qua reverse proxy. Browser có thể dùng session hiện tại theo cấu hình cookie/gateway.
2. **Cùng site, khác subdomain:** ví dụ portal và Jaeger nằm dưới cùng site. Cần cấu hình cookie domain, `Secure`, `SameSite` và gateway đúng cách.
3. **Khác site:** cookie phiên có thể bị chặn như third-party cookie; đăng nhập OIDC redirect bên trong iframe có thể thất bại hoặc bị browser chặn.
4. **Identity-aware proxy:** gateway xác thực người dùng và chuyển tiếp danh tính đến Jaeger; phải bảo đảm quyền query được kiểm tra ở server-side.

Không nhúng bearer token vào URL query string hoặc fragment. URL có thể xuất hiện trong browser history, proxy log, analytics hoặc referrer. Nếu cần token, dùng cơ chế session/cookie an toàn hoặc gateway server-side đã được phê duyệt.

Với cross-site iframe, có thể cần mở trang đăng nhập hoặc Jaeger trong tab riêng để hoàn tất SSO, sau đó quay lại portal. Không tắt authentication hoặc nới quyền query toàn bộ production chỉ để iframe hiển thị được.

## CSP, frame policy và reverse proxy

Để browser cho phép nhúng, cần kiểm tra cả chính sách của trang chủ và trang Jaeger.

### Chính sách phía ứng dụng chủ

Content Security Policy của host cần cho phép Jaeger origin trong `frame-src`, ví dụ:

```http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://jaeger.example.com;
```

Chỉ thêm origin Jaeger cụ thể. Tránh `frame-src *` vì nó mở rộng phạm vi iframe đến mọi host.

### Chính sách phía Jaeger/reverse proxy

Response của Jaeger cần cho phép origin ứng dụng chủ trong `frame-ancestors`, ví dụ:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com;
```

Nếu reverse proxy gửi `X-Frame-Options: DENY` hoặc `SAMEORIGIN`, browser có thể chặn iframe khi host khác origin. Không xóa header một cách rộng rãi; cấu hình policy cho đúng origin được phép và bảo đảm không xung đột giữa `X-Frame-Options` với CSP `frame-ancestors`.

CORS không phải cơ chế cho phép một trang hiển thị trang khác trong iframe. CORS kiểm soát một số request đọc tài nguyên cross-origin; chính sách nhúng được quyết định bởi CSP `frame-src`, CSP `frame-ancestors`, X-Frame-Options và authentication/cookie. Đừng bật `Access-Control-Allow-Origin: *` với mục đích sửa lỗi iframe.

### Reverse proxy và path prefix

Khi Jaeger chạy sau ingress hoặc reverse proxy:

- Dùng public URL mà browser có thể truy cập.
- Chuyển tiếp đúng scheme, host và path prefix.
- Đảm bảo route `/search`, `/trace/...` và các static assets của UI đều được proxy.
- Không chỉ proxy trang HTML mà bỏ sót API calls mà UI cần.
- Giữ Web security headers nhất quán và không ghi bearer token vào access log.
- Nếu bật authentication ở proxy, kiểm tra request từ iframe và các API call bên trong iframe cùng được xác thực.

Nếu Jaeger được đặt dưới `/observability/jaeger/`, hãy kiểm tra base path trong cấu hình/proxy của phiên bản Jaeger đang dùng. Một URL mở được ở tab riêng chưa chắc nhúng được nếu static asset hoặc API route bị rewrite sai.

## Same-origin policy và giao tiếp giữa host với iframe

Nếu host và Jaeger khác origin, JavaScript của host không thể đọc DOM, URL hiện tại hoặc nội dung trace bên trong iframe. Đây là bảo vệ mặc định của trình duyệt.

Nếu cần phối hợp giữa hai ứng dụng:

- Ưu tiên điều khiển từ host bằng cách cập nhật URL iframe.
- Dùng API được tài liệu hóa để lấy dữ liệu cần hiển thị ở host.
- Chỉ dùng `window.postMessage` khi cả hai phía có code hỗ trợ một contract riêng.
- Khi nhận message, kiểm tra chính xác `event.origin`, `event.source` và schema payload.
- Khi gửi message, chỉ định `targetOrigin` cụ thể, không dùng `*` cho dữ liệu nhạy cảm.

Jaeger UI không mặc định cung cấp một postMessage contract chung cho mọi thao tác. Không giả định có thể gửi message để chọn span hoặc đọc trace state nếu phiên bản đang triển khai không tài liệu hóa chức năng đó.

## Bảo vệ dữ liệu và quyền truy cập

Trace có thể chứa URL, user ID, exception, SQL, tên topic, metadata nghiệp vụ và các thuộc tính nhạy cảm. Nhúng trace vào một portal làm dữ liệu đó xuất hiện trong một ngữ cảnh người dùng khác.

- Phân quyền query ở Jaeger/gateway theo người dùng, tenant và môi trường.
- Không dựa vào việc ẩn iframe hoặc không hiển thị link để bảo vệ trace.
- Không nhúng trace production vào trang mà người dùng ngoài phạm vi được phép có thể truy cập.
- Kiểm soát log ở reverse proxy, tránh ghi query string hoặc token nhạy cảm.
- Không gửi trace ID hoặc URL đầy đủ qua analytics công khai.
- Dùng `referrerpolicy="no-referrer"` hoặc policy phù hợp để tránh gửi URL chứa trace ID sang origin khác.
- Redact span attributes ở instrumentation/pipeline trước khi dữ liệu vào storage nếu cần bảo vệ lâu dài.
- Xem xét retention và quyền truy cập của cả portal lẫn Jaeger backend.

Trace ID không phải secret xác thực, nhưng nó có thể giúp truy xuất một trace nếu người dùng đã có quyền query. Vì vậy, tránh phát tán trace ID production ra các hệ thống không được bảo vệ.

## Mở trace trong tab riêng làm fallback

Một số môi trường không cho phép iframe do CSP, cookie policy hoặc chính sách SSO. Cung cấp link mở Jaeger trực tiếp là fallback hợp lý:

```html
<a
  href="https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736"
  target="_blank"
  rel="noopener noreferrer"
>
  Mở trace trong Jaeger
</a>
```

Nếu URL được tạo bằng JavaScript, vẫn dùng base URL đã allowlist và validate trace ID. Khi mở tab mới, `noopener noreferrer` ngăn trang đích truy cập `window.opener` và hạn chế gửi referrer. Không mở URL host tùy ý từ dữ liệu alert hoặc ticket.

## Chẩn đoán khi iframe không hiển thị

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Browser báo refused to connect | CSP `frame-ancestors` hoặc X-Frame-Options chặn | Xem response headers của Jaeger và cấu hình reverse proxy. |
| Console báo vi phạm `frame-src` | CSP của host không cho phép Jaeger origin | Thêm đúng origin Jaeger vào `frame-src`. |
| Iframe trắng hoặc static assets 404 | Reverse proxy rewrite path/base path sai | Kiểm tra request HTML, JS, CSS và API route trong Network tab. |
| Tab riêng mở được nhưng iframe yêu cầu login liên tục | Cookie third-party/SameSite hoặc OIDC không hỗ trợ iframe | Dùng same-site proxy/session hoặc fallback mở tab riêng. |
| HTTP 401 | Session/token không được gửi hoặc hết hạn | Kiểm tra cookie domain, Secure, SameSite và gateway auth. |
| HTTP 403 | Người dùng không có quyền query môi trường/tenant | Kiểm tra authorization ở proxy và Jaeger query layer. |
| Search không có kết quả | Bộ lọc service/time range sai hoặc trace hết retention | Thử URL search không filter, xác nhận service name và lookback. |
| Trace route báo không tìm thấy | Trace ID sai, môi trường sai hoặc trace đã hết hạn | Kiểm tra ID, môi trường và quyền query. |
| Iframe quá thấp hoặc có hai thanh cuộn | Container height/layout không phù hợp | Điều chỉnh min-height và layout host. |
| URL chứa query bị cắt | `&` chưa được encode trong HTML attribute hoặc URL builder | Dùng `URLSearchParams` và escape HTML đúng cách. |
| UI mở nhưng filter không được áp dụng | Query parameter không được phiên bản UI hỗ trợ | Xác minh tên/format parameter trên Jaeger version hiện tại. |

### Quy trình kiểm tra theo lớp

1. Copy URL `src` của iframe và mở trong tab riêng để xác định URL có hợp lệ không.
2. Kiểm tra HTTP status và redirect chain.
3. Xem Console để tìm CSP, frame policy hoặc JavaScript errors.
4. Xem Network tab để kiểm tra static assets và Query API calls.
5. Kiểm tra cookie/auth ở request đầu tiên và các API call bên trong iframe.
6. Kiểm tra CSP của host (`frame-src`) và response Jaeger (`frame-ancestors`).
7. Kiểm tra reverse proxy path, host header và forwarded scheme.
8. Thử URL search không có filter, sau đó thêm từng parameter.
9. Xác nhận user có quyền truy cập service/trace trong đúng môi trường.
10. Nếu iframe vẫn không phù hợp với chính sách browser/SSO, dùng link mở tab riêng.

## Phân biệt embedded UI và Query API

| Nhu cầu | Cách phù hợp | Lý do |
|---|---|---|
| Hiển thị trang search Jaeger ngay trong portal | iframe + `uiEmbed=v0` | Tái sử dụng UI và trải nghiệm tương tác của Jaeger. |
| Hiển thị trang chi tiết trace theo trace ID | iframe route `/trace/{trace-id}` + `uiEmbed=v0` | Mở đúng trace mà không cần người dùng nhập lại. |
| Lấy span, attributes và timestamps để tạo báo cáo riêng | Query API v3 | Dữ liệu có cấu trúc, phù hợp tích hợp máy-máy. |
| Tạo dashboard latency/error tùy chỉnh | Metrics backend hoặc API được hỗ trợ | Không nên parse HTML của UI để lấy số liệu. |
| Điều khiển state bên trong iframe | Chỉ khi có contract tích hợp được hỗ trợ | Same-origin policy ngăn host thao tác DOM cross-origin. |

Embedded mode phù hợp để hiển thị UI. Nó không phải cách thay thế API và không nên dùng như một giao thức trao đổi dữ liệu giữa ứng dụng.

## Checklist triển khai

- [ ] Đã xác nhận Jaeger UI version hỗ trợ `uiEmbed=v0`.
- [ ] Đã thử URL search và trace trực tiếp trong tab riêng trước khi nhúng.
- [ ] Đã dùng public URL/proxy path mà browser truy cập được.
- [ ] URL được tạo từ base URL tin cậy; trace ID và query parameter được validate/encode.
- [ ] Iframe có `title`, kích thước phù hợp và fallback mở tab riêng.
- [ ] Host CSP cho phép đúng Jaeger origin qua `frame-src`.
- [ ] Jaeger/reverse proxy cho phép đúng host qua `frame-ancestors`.
- [ ] X-Frame-Options không xung đột với chính sách nhúng mong muốn.
- [ ] Authentication hoạt động trong iframe; không nhúng token vào URL.
- [ ] Cookie `Secure`/`SameSite` và luồng SSO được kiểm thử trên browser mục tiêu.
- [ ] Authorization vẫn giới hạn service, tenant và môi trường.
- [ ] Reverse proxy chuyển tiếp UI assets và API paths đầy đủ.
- [ ] Không giả định CORS cho phép iframe hoặc host đọc DOM cross-origin.
- [ ] Không phụ thuộc vào DOM hoặc endpoint nội bộ của Jaeger UI.
- [ ] Trace ID và URL nhạy cảm không bị phát tán qua referrer/analytics/log ngoài phạm vi.

## Ghi nhớ

Để nhúng trang tìm kiếm hoặc trace của Jaeger, tạo URL UI đúng route rồi thêm `uiEmbed=v0`, sau đó đặt URL vào iframe. Search page phù hợp để mở với service/lookback đã chọn; route `/trace/{trace-id}` phù hợp khi ứng dụng đã có trace ID. Hãy dùng `URL` và `URLSearchParams`, xác thực trace ID và chỉ chọn Jaeger host từ cấu hình tin cậy.

Embedded mode chỉ là cách hiển thị Jaeger UI. Nó không bỏ qua authentication, không tạo quyền truy cập mới và không cung cấp một API JavaScript ổn định cho host. Kiểm tra `frame-src`, `frame-ancestors`, X-Frame-Options, cookie/SameSite, SSO và reverse proxy. Nếu browser hoặc chính sách xác thực không cho phép iframe, cung cấp link mở Jaeger trong tab riêng. Khi cần dữ liệu có cấu trúc, dùng Query API thay vì đọc DOM hoặc endpoint nội bộ của UI.

## Tài liệu tham khảo

- [Jaeger v2.23 – UI Features](https://www.jaegertracing.io/docs/2.23/features/): các chức năng UI và cách sử dụng giao diện Jaeger.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API v3 cho tích hợp máy-máy.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình Jaeger Query và triển khai sau proxy.
- [MDN – iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe): thuộc tính iframe, loading, title và sandbox.
- [MDN – Content Security Policy: frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): kiểm soát nguồn iframe ở trang chủ.
- [MDN – Content Security Policy: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): kiểm soát origin được phép nhúng trang.
- [MDN – Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): giới hạn truy cập giữa host và iframe khác origin.
- [MDN – URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): xây dựng query string an toàn.
