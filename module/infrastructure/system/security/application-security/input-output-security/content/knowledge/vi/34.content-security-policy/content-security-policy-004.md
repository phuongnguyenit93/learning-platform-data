# Report-only trước khi enforce

Content Security Policy (CSP) giới hạn những nguồn và hành vi mà trình duyệt được phép sử dụng trong một trang, chẳng hạn script, style, ảnh, kết nối mạng, frame và plugin. Một policy quá chặt có thể làm hỏng chức năng hợp lệ; một policy quá rộng lại giảm khả năng hạn chế XSS và tải tài nguyên ngoài ý muốn. Vì vậy, trước khi bật policy ở chế độ chặn, đội phát triển nên triển khai `Content-Security-Policy-Report-Only` để quan sát vi phạm trong môi trường thực tế.

Report-Only cho phép trình duyệt đánh giá policy và gửi báo cáo khi nội dung vi phạm, nhưng không chặn tài nguyên hoặc hành động chỉ vì policy Report-Only đó. Đây là giai đoạn thu thập bằng chứng để điều chỉnh policy, phân biệt nguồn hợp lệ với nội dung ngoài dự kiến và giảm rủi ro khi chuyển sang enforce. Report-Only không phải một lớp bảo vệ đang chặn XSS; nếu chưa có CSP enforce, các tải tài nguyên vẫn tiếp tục theo các quy tắc khác của trình duyệt.

## 1. Phân biệt Report-Only và Enforce

CSP có hai response header chính:

| Header | Hành vi |
|---|---|
| `Content-Security-Policy` | Policy được enforce; trình duyệt chặn hành vi/tài nguyên vi phạm và có thể gửi report nếu policy có cấu hình báo cáo |
| `Content-Security-Policy-Report-Only` | Policy chỉ được đánh giá và báo cáo; không chặn hành vi/tài nguyên vi phạm theo policy này |

Ví dụ response:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri https://app.example.com/csp-report
~~~

Nếu trang tải một script từ origin khác, trình duyệt có thể gửi báo cáo vi phạm policy Report-Only, nhưng script đó vẫn được tải nếu không có policy enforce khác chặn nó.

Nếu response đồng thời có một CSP enforce và một CSP Report-Only, hai policy được đánh giá độc lập. Policy enforce vẫn chặn theo quy tắc của nó; Report-Only bổ sung quan sát cho policy đang thử nghiệm. Report-Only không nới lỏng, ghi đè hoặc làm yếu policy enforce hiện có.

Có thể gửi nhiều CSP enforce headers; các policy enforce cùng áp dụng và kết hợp theo hướng hạn chế hơn. Thêm một policy mới không mở quyền mà policy cũ đã chặn. Khi thử policy mới, hãy hiểu rõ các header hiện tại và thứ tự triển khai ở CDN, reverse proxy và ứng dụng.

## 2. Vì sao nên triển khai Report-Only trước?

Một policy CSP được soạn trong môi trường phát triển có thể thiếu nguồn tài nguyên chỉ xuất hiện trong production. Trang thực tế có thể tải script analytics, font, ảnh CDN, API, widget thanh toán, bản đồ hoặc nội dung từ hệ thống đối tác.

Report-Only giúp:

- Quan sát tài nguyên và hành vi hiện có sẽ vi phạm policy dự kiến.
- Phát hiện inline script/style còn phụ thuộc vào `unsafe-inline` hoặc chưa có nonce/hash.
- Xác định tích hợp bên thứ ba cần allowlist, thay thế hoặc loại bỏ.
- Tìm khác biệt giữa route, tenant, loại trang và phiên bản frontend.
- Đánh giá tác động trước khi chặn tài nguyên hợp lệ của người dùng.
- Theo dõi regression khi deploy code hoặc thay đổi CDN/configuration.

Báo cáo không tự cho biết một vi phạm là lỗi bảo mật hay chức năng hợp lệ. Ví dụ, một script bị báo cáo có thể là analytics đã được phê duyệt, một đoạn inline còn sót lại, một extension của trình duyệt hoặc một payload XSS. Cần đối chiếu với source code, network request, release và luồng nghiệp vụ trước khi thay đổi policy.

## 3. Chỉ định report destination

CSP có thể gửi report qua hai cơ chế thường gặp:

- `report-to`: dùng Reporting API và một endpoint group được khai báo bằng response header `Reporting-Endpoints`.
- `report-uri`: cơ chế CSP reporting cũ hơn, vẫn hữu ích làm fallback cho browser chưa hỗ trợ đầy đủ `report-to`.

Ví dụ response headers:

~~~http
Reporting-Endpoints: csp="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; report-to csp; report-uri https://app.example.com/csp-report
~~~

Tên group `csp` trong `report-to csp` phải khớp tên được khai báo trong `Reporting-Endpoints`. Khi cần hỗ trợ nhiều browser generation, có thể cấu hình cả `report-to` và `report-uri`; kiểm tra browser mục tiêu để xác nhận cơ chế nào thực sự gửi report.

Endpoint nhận report nên dùng HTTPS, có giới hạn kích thước và khả năng chịu burst. Report được gửi tự động từ browser nên không thể giả định request có session cookie của ứng dụng. Thiết kế endpoint ingestion riêng, không yêu cầu người dùng đăng nhập theo session web thông thường.

Không dùng thẻ `<meta http-equiv>` để bật `Content-Security-Policy-Report-Only`. Report-Only phải được gửi qua HTTP response header. CSP trong meta tag cũng không hỗ trợ đầy đủ mọi directive; với policy cần kiểm soát framing hoặc reporting, cấu hình header ở server/CDN.

## 4. Ví dụ cấu hình Report-Only với nonce

Một policy thử nghiệm nên phản ánh hướng bảo vệ mà đội muốn enforce sau này. Ví dụ dưới đây cho phép tài nguyên cùng origin, một API cụ thể và inline script/style có nonce được tạo riêng cho từng response:

~~~js
import { randomBytes } from 'node:crypto';

app.use((req, res, next) => {
  const nonce = randomBytes(16).toString('base64');
  res.locals.cspNonce = nonce;

  res.setHeader(
    'Reporting-Endpoints',
    'csp="https://reports.example.com/csp"'
  );

  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'`,
    `style-src 'self' 'nonce-${nonce}'`,
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self' https://api.example.com",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "report-to csp",
    "report-uri https://app.example.com/csp-report"
  ].join('; ');

  res.setHeader('Content-Security-Policy-Report-Only', policy);
  next();
});
~~~

Trong template, chỉ gắn nonce vào script/style inline do ứng dụng kiểm soát:

~~~html
<script nonce="{{ cspNonce }}">
  initializePage();
</script>
~~~

Nonce phải được tạo bằng bộ sinh số ngẫu nhiên mật mã, đủ khó đoán và duy nhất theo response. Không lấy nonce từ query, cookie do client tự đặt hoặc cấu hình tĩnh. Template phải escape đúng attribute; giá trị Base64 do server tạo có tập ký tự phù hợp. Nonce áp dụng cho inline `<script>` hoặc `<style>` element tương ứng; nó không tự cho phép thuộc tính `style="..."`. Với style attribute, ưu tiên class CSS do ứng dụng kiểm soát hoặc một policy riêng phù hợp.

Ví dụ này là policy khởi đầu để quan sát, không phải allowlist hoàn chỉnh cho mọi ứng dụng. Chỉ thêm origin mà ứng dụng thực sự cần. `data:` ở `img-src` chỉ nên giữ nếu chức năng cần ảnh data URL; nếu không, bỏ nó. Không thêm `'unsafe-inline'`, `'unsafe-eval'` hoặc wildcard chỉ để làm báo cáo biến mất.

Nếu response có CSP enforce hiện tại, header Report-Only ở trên chỉ thử policy mới song song. Nếu chưa có enforce, các chỉ thị trong ví dụ chưa chặn tải tài nguyên; chúng chỉ tạo báo cáo.

## 5. Nonce, hash và xử lý inline code

Report-Only thường làm lộ các inline script/style hiện có. Có ba hướng xử lý:

- **Nonce:** server tạo nonce mới cho từng response và gắn cùng giá trị vào directive `script-src`/`style-src` và các element inline hợp lệ.
- **Hash:** tính hash của nội dung inline cố định và khai báo hash tương ứng trong CSP. Phù hợp với đoạn inline ổn định, được review và ít thay đổi.
- **Refactor sang file ngoài:** chuyển logic inline sang file JavaScript/CSS cùng origin hoặc nguồn đã duyệt.

Không dùng nonce cố định qua nhiều response. Nếu cache HTML, cần bảo đảm nonce trong header và body khớp nhau, đồng thời tránh tái sử dụng nonce giữa người dùng/response. Với CDN cache HTML, cân nhắc cách tạo nonce ở edge hoặc tránh cache HTML chứa nonce tĩnh.

Hash phải được tính trên đúng byte/nội dung theo quy tắc CSP, không phải hash của file đã qua một bước format khác. Mọi thay đổi whitespace hoặc nội dung inline đều có thể làm hash không khớp. Tự động cập nhật hash từ nội dung do người dùng kiểm soát sẽ làm mất ý nghĩa bảo vệ.

Nonce/hash không phải cách để hợp thức hóa script do người dùng gửi. Chỉ áp dụng cho inline code do ứng dụng sở hữu và đã review. Nội dung không tin cậy phải được render như text hoặc sanitize theo đúng context.

## 6. Đọc và phân loại violation report

Một report thường có thông tin về trang gây vi phạm, directive, URI bị chặn, vị trí nguồn và chế độ policy. Tên field khác nhau giữa định dạng CSP report cũ và Reporting API; cần chuẩn hóa trước khi phân tích.

Các trường thường hữu ích:

| Trường | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `document-uri` / `documentURL` | URL của document xảy ra vi phạm | Nhóm theo route/page; loại bỏ query nhạy cảm trước khi lưu |
| `violated-directive` / `effectiveDirective` | Directive bị vi phạm | Xác định nhóm script, style, image, connect, frame... |
| `blocked-uri` / `blockedURL` | URI hoặc nguồn bị chặn/vi phạm | Xác định host hoặc loại tài nguyên; giá trị có thể bị rút gọn |
| `source-file` / `sourceFile` | File nguồn liên quan nếu browser cung cấp | Đối chiếu bundle/release; có thể thiếu |
| `line-number`, `column-number` | Vị trí gần nơi phát sinh | Hỗ trợ điều tra, không luôn chính xác |
| `disposition` | `report` hoặc `enforce` | Phân biệt policy chỉ báo cáo với policy đang chặn |
| `status-code` | HTTP status của document | Đối chiếu route và response |

Không phải browser nào cũng gửi mọi trường. Một số URI có thể bị rút gọn; dữ liệu line/column có thể không đủ để xác định chính xác đoạn code. Dùng report làm tín hiệu điều tra, không coi nó là log đầy đủ của mọi hoạt động.

Ví dụ payload CSP report kiểu cũ có thể trông như sau:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.com/account",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "blocked-uri": "https://cdn.example.net/widget.js",
    "disposition": "report",
    "status-code": 200
  }
}
~~~

Reporting API có envelope khác, thường chứa `type`, `url`, `age` và `body`; đừng giả định mọi report đều có key `csp-report`. Parser ingestion cần nhận biết content type/format, kiểm tra schema và chuẩn hóa về một model nội bộ.

## 7. Phân loại báo cáo: hợp lệ, lỗi cấu hình hay dấu hiệu tấn công

Một quy trình triage có thể chia report thành các nhóm:

1. **Nguồn hợp lệ chưa được khai báo:** ví dụ API hoặc CDN thực sự được sản phẩm dùng. Xác minh owner, hostname, scheme và môi trường trước khi thêm nguồn cụ thể.
2. **Inline code của ứng dụng:** xác định template/bundle phát sinh; chuyển sang nonce/hash hoặc file ngoài thay vì thêm `'unsafe-inline'`.
3. **Tích hợp bên thứ ba:** xác minh script thực sự cần thiết, nguồn có kiểm soát và phạm vi directive tối thiểu. Ưu tiên loại bỏ hoặc sandbox nếu rủi ro cao.
4. **Extension hoặc browser tooling:** một số report có thể đến từ extension, devtools hoặc môi trường người dùng. Phân biệt nguồn này với request do ứng dụng phát hành.
5. **Markup hoặc script injection:** report bất thường trên route, payload hoặc vị trí không dự kiến có thể là dấu hiệu XSS attempt hoặc dữ liệu không tin cậy được render sai.
6. **Policy sai hoặc thiếu directive:** ví dụ `connect-src` chưa có API cần thiết hoặc `font-src` chưa có CDN hợp lệ.

Không thêm `blocked-uri` vào allowlist một cách tự động. Attacker có thể tạo report chứa domain tùy ý; nếu hệ thống tự mở quyền theo report, cơ chế quan sát trở thành đường mở rộng CSP.

Khi cần thêm nguồn, xác minh với chủ sở hữu ứng dụng và chỉ thêm vào directive phù hợp. Một host cần cho ảnh không nên tự động được thêm vào `script-src`; tránh wildcard subdomain nếu chỉ một hostname cụ thể được sử dụng.

## 8. Quản lý report endpoint an toàn

Report endpoint nhận dữ liệu từ browser và có thể bị gọi trực tiếp bởi client ngoài browser. Xem payload là input không tin cậy:

- Giới hạn request body, số report mỗi request và độ dài từng field.
- Chỉ nhận content type/format được hỗ trợ; parse JSON bằng parser chuẩn.
- Validate schema và bỏ field thừa hoặc dữ liệu không cần thiết.
- Rate limit theo IP, route hoặc tín hiệu phù hợp; tránh để report flood làm cạn storage.
- Không yêu cầu cookie session để nhận report tự động; không dùng report như lệnh thay đổi cấu hình.
- Không thực hiện DNS lookup, fetch hoặc mở URL từ `blocked-uri` do report cung cấp.
- Lưu trữ có retention, quyền truy cập và phân vùng phù hợp.
- Dedupe theo fingerprint để giảm noise nhưng vẫn giữ số lượng/tần suất.

Report có thể chứa URL, tên file, route nội bộ hoặc thông tin phản ánh dữ liệu người dùng. Không đưa token, email, query string nhạy cảm hoặc raw payload vào dashboard rộng quyền. Trước khi lưu, loại bỏ query/fragment hoặc áp dụng redaction theo policy; giữ dữ liệu tối thiểu cần cho điều tra.

Khi hiển thị report trong dashboard, render các field như text, giới hạn độ dài và encode theo HTML context. Không dùng `innerHTML` để hiển thị `blocked-uri`, `document-uri` hoặc dữ liệu report khác. Không coi nội dung report là đáng tin chỉ vì nó đến từ browser.

## 9. Bảo vệ quyền riêng tư và tránh report sample quá mức

Directive `report-sample` có thể yêu cầu browser đưa một phần source inline liên quan vào violation report trong những trường hợp hỗ trợ. Sample có thể chứa dữ liệu nhạy cảm, tên biến, URL hoặc đoạn nội dung không nên rời khỏi browser.

Chỉ bật `report-sample` khi có nhu cầu điều tra cụ thể và đã đánh giá dữ liệu có thể bị thu thập. Không mặc định thu thập sample trên toàn bộ site. Cân nhắc loại bỏ query string khỏi URL, giới hạn retention và hạn chế quyền đọc report.

CSP report không phải audit log có đầy đủ danh tính người dùng. Không cố gắng suy ra user chỉ từ IP hoặc URL. Nếu cần correlation, dùng request ID không nhạy cảm và chỉ gắn thông tin user ở hệ thống server-side theo chính sách riêng.

## 10. Rollout theo từng giai đoạn

Một rollout thực tế nên có checkpoint và tiêu chí chuyển giai đoạn:

| Giai đoạn | Hoạt động | Điều kiện đi tiếp |
|---|---|---|
| 1. Inventory | Liệt kê script, style, API, image, font, frame và nguồn bên thứ ba theo route | Có owner cho nguồn và chức năng chính |
| 2. Baseline | Tạo policy Report-Only gần với policy enforce mong muốn | Report endpoint nhận được report và dashboard phân loại được |
| 3. Observe | Thu thập trên staging và production/canary đại diện cho luồng người dùng | Đã bao phủ route, role, tenant và browser chính |
| 4. Triage | Phân loại violation, sửa inline code và xác minh nguồn hợp lệ | Không còn vi phạm chức năng quan trọng chưa giải thích |
| 5. Enforce pilot | Bật CSP enforce cho một nhóm route hoặc nhóm người dùng phù hợp | Theo dõi lỗi chức năng và report trong thời gian đủ dài |
| 6. Expand | Mở rộng dần phạm vi enforce | Không có regression nghiêm trọng; có rollback plan |
| 7. Maintain | Theo dõi report sau release và thay đổi dependency | Có owner, alert và quy trình review allowlist |

Không chuyển sang enforce chỉ vì report count bằng zero. Có thể report endpoint hỏng, browser không gửi report, người dùng chưa đi qua luồng hiếm hoặc test chưa bao phủ route quan trọng. Kết hợp telemetry với automated browser tests, inventory nguồn và kiểm thử nghiệp vụ.

Cũng không cần chờ tuyệt đối không còn report. Một số report do extension hoặc môi trường ngoài kiểm soát có thể tiếp tục xuất hiện. Điều cần thiết là phân loại được nguồn, hiểu tác động và chứng minh policy không phá chức năng hợp lệ.

## 11. Đo lường hiệu quả và đặt ngưỡng cảnh báo

Theo dõi ít nhất:

- Tổng report theo thời gian và theo directive.
- Số document/route có violation.
- Số host/source chưa được phân loại.
- Tỷ lệ report mới sau mỗi release.
- Tỷ lệ report `report` so với `enforce`.
- Report endpoint error rate, latency, queue lag và ingestion drop.
- Vi phạm trên route đăng nhập, thanh toán, quản trị và nội dung rich HTML.

Alert nên tập trung vào thay đổi bất thường, nguồn chưa được duyệt hoặc directive quan trọng. Không gửi alert cho mọi report đơn lẻ; noise quá lớn khiến nhóm vận hành bỏ qua tín hiệu. Dedupe theo effective directive, blocked host, route và release version, đồng thời giữ count để nhận ra spike.

Gắn release ID hoặc build version vào telemetry server-side nếu có thể mà không làm lộ dữ liệu nhạy cảm. So sánh trước/sau deploy giúp tìm regression nhanh hơn.

## 12. Chuyển từ Report-Only sang Enforce

Trước khi enforce:

1. Xác nhận policy được đánh giá là policy đích, không phải bản tạm nới rộng.
2. Xác minh mọi nguồn hợp lệ có owner và được giới hạn theo directive cần thiết.
3. Loại bỏ inline script/style không cần hoặc chuyển sang nonce/hash.
4. Xác nhận `object-src`, `base-uri`, `frame-ancestors`, `form-action` và các directive quan trọng phù hợp kiến trúc.
5. Kiểm thử route, đăng nhập, thanh toán, upload, rich text, iframe và luồng bên thứ ba.
6. Bật enforce theo canary/route, theo dõi lỗi và có khả năng rollback cấu hình.
7. Giữ report telemetry sau khi enforce để quan sát vi phạm thực sự bị chặn.

Có thể giữ một policy Report-Only thứ hai để thử policy nghiêm ngặt hơn trong khi policy enforce hiện tại đang bảo vệ production. Khi làm vậy, hãy ghi rõ policy nào đang chặn và policy nào chỉ quan sát; không trộn lẫn report của hai mục tiêu.

Khi chuyển sang enforce, có thể tiếp tục nhận báo cáo từ policy enforce thông qua `report-to`/`report-uri`. `disposition` giúp phân biệt report đến từ policy chỉ báo cáo hay policy enforce. Kiểm tra browser và định dạng thực tế vì khả năng reporting khác nhau.

## 13. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Nghĩ Report-Only đang chặn script | Tạo cảm giác bảo vệ giả; nội dung vi phạm vẫn chạy | Dùng enforce cho policy cần chặn; Report-Only chỉ quan sát |
| Chuyển enforce ngay sau khi thêm header | Có thể làm hỏng chức năng chưa được inventory | Observe, triage và rollout từng giai đoạn |
| Chỉ dựa vào số report bằng zero | Có thể endpoint hỏng hoặc chưa có traffic đại diện | Kiểm tra ingestion, browser coverage và test nghiệp vụ |
| Thêm mọi blocked host vào allowlist | Attacker có thể mở rộng policy qua report giả | Xác minh owner và nguồn trước khi sửa policy |
| Thêm `'unsafe-inline'` để hết report | Làm giảm mạnh khả năng chống XSS của script/style | Nonce, hash hoặc refactor code inline |
| Dùng nonce cố định | Attacker có thể tái sử dụng nonce nếu biết giá trị | Nonce ngẫu nhiên mới theo response |
| Không đặt `Vary`/cache policy cho response động | Header hoặc nonce có thể bị cache sai giữa response | Thiết kế cache và nonce cùng nhau |
| Chỉ cấu hình `report-to` mà không kiểm tra hỗ trợ | Một số browser có thể không gửi report như mong đợi | Kiểm thử browser; cân nhắc `report-uri` fallback |
| Dùng meta tag cho Report-Only | Browser không áp dụng Report-Only từ meta | Gửi HTTP response header |
| Lưu raw report vô hạn | Tốn storage và tăng rủi ro lộ dữ liệu | Giới hạn, redaction, dedupe và retention |

## 14. Kiểm thử Report-Only

Kiểm thử nên xác nhận cả policy evaluation lẫn report ingestion:

- Response có đúng `Content-Security-Policy-Report-Only` header trên route cần theo dõi.
- Một resource vi phạm policy thử nghiệm vẫn tải được nếu không bị CSP enforce khác chặn.
- Browser gửi report đến endpoint đã cấu hình; endpoint nhận được đúng format browser phát ra.
- `report-to` group khớp `Reporting-Endpoints`; fallback `report-uri` hoạt động ở browser mục tiêu.
- Khi có CSP enforce song song, resource bị enforce chặn dù Report-Only policy không chặn.
- Report endpoint từ chối body quá lớn, JSON sai, field quá dài và request flood.
- Dashboard render report như text, redaction URL và không thực thi nội dung report.
- Nonce thay đổi giữa các response và khớp giữa header với inline element.
- Browser extension/noise được phân loại mà không tự động mở allowlist.
- Sau khi enforce pilot, chức năng quan trọng vẫn hoạt động và report phản ánh disposition phù hợp.

Dùng browser automation trên các luồng thực tế và kiểm tra cả network panel lẫn server-side ingestion. Không chỉ dùng `curl` để kết luận CORS/CSP browser behavior vì công cụ HTTP không thực thi CSP như trình duyệt.

## 15. Checklist triển khai

- [ ] Xác định policy CSP đích và các route/browser cần được quan sát.
- [ ] Gửi `Content-Security-Policy-Report-Only` qua HTTP response header.
- [ ] Không nhầm Report-Only với enforce; kiểm tra CSP enforce hiện có nếu có.
- [ ] Cấu hình `Reporting-Endpoints` và `report-to` đúng group; thêm `report-uri` fallback khi cần.
- [ ] Bảo đảm report endpoint HTTPS, có body limit, schema validation, rate limit và retention.
- [ ] Tạo nonce ngẫu nhiên theo response hoặc hash cho inline code tĩnh đã review.
- [ ] Không dùng wildcard, `'unsafe-inline'` hoặc `'unsafe-eval'` như cách dập report mặc định.
- [ ] Thu thập traffic đại diện từ route, role, tenant, browser và luồng nghiệp vụ chính.
- [ ] Phân loại report; xác minh owner trước khi thêm nguồn vào allowlist.
- [ ] Redact URL/query và không thu thập `report-sample` nếu không cần.
- [ ] Render report như text; coi payload là input không tin cậy và chống report flood.
- [ ] Đặt metric/alert cho violation mới, ingestion failure và regression theo release.
- [ ] Enforce theo canary sau khi triage; giữ rollback plan và telemetry sau enforce.
- [ ] Kiểm thử resource loading, nonce/hash, report formats, cache và hành vi browser.

Report-Only là giai đoạn quan sát policy CSP trước khi bật chặn. Hãy gửi policy qua HTTP header, cấu hình report destination có kiểm soát, thu thập traffic đại diện và phân loại vi phạm dựa trên bằng chứng. Chỉ chuyển sang enforce khi nguồn hợp lệ đã được hiểu, inline code đã xử lý, report pipeline hoạt động và các luồng quan trọng đã được kiểm thử. Trong suốt quá trình, không coi report là dữ liệu đáng tin hoặc tự động mở rộng allowlist từ những gì browser báo về.
