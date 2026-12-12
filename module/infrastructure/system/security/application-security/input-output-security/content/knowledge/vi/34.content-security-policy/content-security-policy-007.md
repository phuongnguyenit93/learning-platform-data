# Theo dõi violation để phát hiện regression

Content Security Policy (CSP) là một lớp phòng vệ của trình duyệt giúp giới hạn nguồn và cách tài nguyên được phép tải hoặc thực thi trên trang. Khi policy chặn một script, style, frame, kết nối hoặc tài nguyên không phù hợp, trình duyệt có thể gửi CSP violation report đến endpoint được cấu hình. Theo dõi các báo cáo này giúp nhóm phát hiện thay đổi ngoài dự kiến sau khi phát hành: một bundle mới cần nguồn chưa được cho phép, nonce bị thiếu, policy bị nới lỏng hoặc một tích hợp bên thứ ba bắt đầu tải tài nguyên từ host khác.

CSP report là tín hiệu quan sát, không phải kết luận rằng ứng dụng đang bị tấn công hay chắc chắn có lỗi. Một báo cáo có thể đến từ code hợp lệ vừa thay đổi, extension của trình duyệt, tích hợp bên thứ ba, trang cũ còn mở, policy Report-Only hoặc request độc hại bị trình duyệt chặn. Cần đặt báo cáo trong ngữ cảnh route, phiên bản phát hành, directive, chế độ thực thi và nguồn tài nguyên để phân biệt regression với hoạt động bình thường.

Trong module bảo mật dữ liệu vào/ra, việc thu thập CSP violation cũng là một bài toán xử lý dữ liệu không tin cậy. Nội dung report do trình duyệt gửi qua mạng; URL, referrer, blocked URI, user agent và policy gốc có thể chứa dữ liệu nhạy cảm hoặc giá trị do người dùng kiểm soát. Collector phải xác thực cấu trúc, giới hạn tài nguyên, chuẩn hóa dữ liệu và tránh phản chiếu nội dung thô vào log hoặc dashboard.

## 1. CSP violation cho biết điều gì?

Khi một trang được phục vụ với CSP, trình duyệt so sánh hành vi tải hoặc thực thi tài nguyên với các directive trong policy. Nếu hành vi vi phạm policy, trình duyệt có thể phát sinh một violation event và gửi report nếu có endpoint báo cáo được cấu hình.

Ví dụ, policy cho phép script cùng origin nhưng một trang cố tải script từ host khác:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /_reports/csp
~~~

Nếu trang yêu cầu script từ một host không được phép, trình duyệt sẽ chặn việc tải script theo policy đang enforce và có thể gửi báo cáo đến endpoint. Trong chế độ Report-Only, trình duyệt ghi nhận hành vi vi phạm nhưng không chặn hành vi đó theo policy Report-Only.

Cần phân biệt hai chế độ:

| Chế độ | Header | Hành vi | Ý nghĩa báo cáo |
|---|---|---|---|
| Enforce | **Content-Security-Policy** | Trình duyệt áp dụng policy và chặn hành vi vi phạm | Cho biết một hành vi đã bị policy thực thi chặn |
| Report-Only | **Content-Security-Policy-Report-Only** | Trình duyệt quan sát policy nhưng không chặn theo policy này | Cho biết hành vi sẽ vi phạm nếu policy được enforce |

Một response có thể mang policy enforce và policy Report-Only cùng lúc. Mỗi policy có thể tạo báo cáo riêng, vì vậy collector hoặc pipeline phân tích cần phân biệt nguồn policy và disposition. Không cộng tất cả báo cáo thành một con số rồi gọi đó là số request bị chặn.

Violation report thường cung cấp một số thông tin như:

- Directive có hiệu lực, ví dụ **script-src**, **style-src**, **img-src**, **connect-src**, **frame-src** hoặc **default-src**.
- URI của tài liệu, tài nguyên bị chặn hoặc nguồn phát sinh vi phạm.
- Chế độ xử lý, chẳng hạn enforce hay report.
- HTTP status của tài liệu và một số thông tin vị trí như file, dòng hoặc cột nếu trình duyệt cung cấp.
- Policy ban đầu hoặc một phần mẫu script/style nếu policy yêu cầu báo cáo mẫu và trình duyệt hỗ trợ.

Các trường và tên thuộc tính phụ thuộc định dạng báo cáo và trình duyệt. Báo cáo có thể thiếu trường, bị rút gọn hoặc không được gửi. Vì vậy, hãy xem schema là dữ liệu có thể thay đổi và xử lý trường tùy chọn một cách an toàn.

## 2. Cấu hình endpoint báo cáo

Có hai cơ chế thường gặp:

- **Reporting API với report-to:** khai báo endpoint group trong header **Reporting-Endpoints**, sau đó tham chiếu group bằng directive **report-to** trong CSP.
- **report-uri:** cơ chế cũ hơn, vẫn hữu ích làm đường tương thích với các trình duyệt chưa hỗ trợ đầy đủ Reporting API.

Ví dụ cấu hình:

~~~http
Reporting-Endpoints: csp="https://reports.example.net/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; report-to csp; report-uri /_reports/csp
~~~

Giá trị nonce trong ví dụ chỉ là chỗ giữ chỗ. Ứng dụng phải sinh nonce ngẫu nhiên, khó đoán cho từng response HTML và dùng cùng nonce đó trong policy cùng các thẻ script/style được phép. Không tái sử dụng nonce cố định giữa các request hoặc đưa nonce bí mật vào log.

Nếu hỗ trợ trình duyệt cũ, giữ **report-uri** làm fallback trong giai đoạn chuyển đổi. Việc trình duyệt sử dụng cơ chế nào tùy mức hỗ trợ; không giả định mọi browser gửi cùng định dạng hoặc gửi đủ mọi violation. Endpoint nên được triển khai trước khi bật policy Report-Only hoặc policy enforce có báo cáo.

Endpoint có thể nằm cùng origin hoặc ở một dịch vụ thu thập telemetry riêng. Khi chọn nơi nhận, cân nhắc:

- Khả năng truy cập từ trình duyệt của người dùng và chính sách mạng/CORS liên quan.
- Tải đột biến khi phát hành hoặc khi policy gây ra nhiều violation.
- Giới hạn request body, rate limit, chống lạm dụng và khả năng xử lý batch.
- Quyền truy cập, mã hóa khi truyền, thời gian lưu và vị trí lưu dữ liệu.
- Tách collector khỏi API nghiệp vụ để một đợt report lớn không làm suy giảm request quan trọng.

CSP report endpoint là endpoint công khai mà trình duyệt cần gửi dữ liệu đến; không nên yêu cầu cookie phiên đăng nhập hoặc token ứng dụng của người dùng. Vì report có thể bị giả mạo hoặc gửi trực tiếp bởi client khác, không dùng nó để thực hiện hành động nghiệp vụ, khóa tài khoản, thay đổi policy hoặc chứng minh một người dùng đã thực hiện hành vi cụ thể.

## 3. Hiểu hai định dạng báo cáo phổ biến

### Legacy CSP report

Với **report-uri**, trình duyệt thường gửi JSON có object **csp-report**. Các tên trường thường gặp gồm:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.com/account",
    "referrer": "https://app.example.com/",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "original-policy": "default-src 'self'; script-src 'self'; object-src 'none'",
    "blocked-uri": "https://cdn.other.example/widget.js",
    "disposition": "report",
    "status-code": 200,
    "source-file": "https://app.example.com/assets/account.js",
    "line-number": 42,
    "column-number": 9
  }
}
~~~

Các thuộc tính có thể khác nhau giữa phiên bản trình duyệt. Một số trường như **referrer**, **source-file** hoặc **blocked-uri** có thể vắng mặt, được rút gọn hoặc chỉ chứa origin thay vì URL đầy đủ. **violated-directive** có thể phản ánh directive trong policy, còn **effective-directive** cho biết directive thực sự áp dụng cho hành vi đó; khi có cả hai, giữ cả hai trong dữ liệu chuẩn hóa để điều tra.

### Reporting API report

Với **report-to**, trình duyệt có thể gửi một batch report theo định dạng Reporting API. Dữ liệu thường là một mảng report, trong đó report có type như **csp-violation**, cùng các thuộc tính như **age**, **url**, **user_agent** và object **body**. Trong body có thể có các trường camelCase như **documentURL**, **blockedURL**, **effectiveDirective**, **originalPolicy**, **sourceFile**, **disposition** hoặc **statusCode**.

~~~json
[
  {
    "type": "csp-violation",
    "age": 120,
    "url": "https://app.example.com/account",
    "user_agent": "Example browser",
    "body": {
      "documentURL": "https://app.example.com/account",
      "blockedURL": "https://cdn.other.example/widget.js",
      "effectiveDirective": "script-src-elem",
      "originalPolicy": "default-src 'self'; script-src 'self'; object-src 'none'",
      "disposition": "report",
      "statusCode": 200
    }
  }
]
~~~

Đây là ví dụ rút gọn để minh họa cấu trúc; không phải mọi browser gửi đủ các thuộc tính trên. Collector nên nhận diện type, xác thực kiểu dữ liệu và ánh xạ hai định dạng vào cùng một mô hình nội bộ. Không giả định body luôn là object đơn, hoặc mọi request đều có một report duy nhất.

## 4. Xây dựng pipeline thu thập có kiểm soát

Một pipeline cơ bản có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A[Browser phát hiện CSP violation] --> B[Reporting API hoặc report-uri]
    B --> C[Collector công khai]
    C --> D[Giới hạn kích thước và rate]
    D --> E[Kiểm tra content type và schema]
    E --> F[Chuẩn hóa URL, directive và disposition]
    F --> G[Loại bỏ hoặc che dữ liệu nhạy cảm]
    G --> H[Queue / kho telemetry]
    H --> I[Aggregate theo route, release, directive]
    I --> J[Dashboard và cảnh báo regression]
    J --> K[Điều tra policy hoặc thay đổi ứng dụng]
~~~

Collector cần có các lớp bảo vệ sau:

1. **Giới hạn đầu vào:** giới hạn kích thước body, số report trong một batch, độ dài chuỗi và thời gian parse. Từ chối hoặc cắt bỏ batch vượt giới hạn theo quy tắc rõ ràng; không cho payload lớn tiêu thụ bộ nhớ không giới hạn.
2. **Kiểm tra định dạng:** kiểm tra content type được hỗ trợ, JSON hợp lệ, cấu trúc top-level, type report và kiểu của từng trường. Không tin rằng request đến từ browser thật chỉ vì nó giống schema của trình duyệt.
3. **Chuẩn hóa schema:** ánh xạ tên trường legacy và Reporting API vào một cấu trúc nội bộ. Giữ giá trị thiếu ở trạng thái thiếu; không tự tạo dữ liệu giả để lấp trường.
4. **Lọc và giảm dữ liệu:** bỏ query string, fragment, thông tin xác thực và phần URL không cần thiết; không lưu raw policy, script sample hoặc referrer đầy đủ nếu không có lý do rõ ràng.
5. **Rate limit và chống trùng:** áp dụng quota theo IP/edge và giới hạn tổng thể. Gộp các report giống nhau trong một khoảng thời gian để giảm nhiễu, nhưng vẫn lưu số lần quan sát và thời điểm đầu/cuối.
6. **Tách ingestion khỏi phân tích:** đưa sự kiện đã chuẩn hóa vào queue hoặc kho telemetry. Dashboard và cảnh báo đọc dữ liệu tổng hợp, không xử lý trực tiếp request body công khai.
7. **Giám sát collector:** theo dõi tỷ lệ lỗi parse, request bị giới hạn, queue backlog, dropped event và độ trễ xử lý. Một pipeline mất report có thể khiến dashboard trông yên tĩnh giả tạo.

Report có thể bị gửi lại, đến trễ hoặc bị mất do browser, mạng, chính sách quyền riêng tư hay giới hạn của nền tảng. Số lượng report vì vậy là chỉ báo xu hướng, không phải số lần vi phạm chính xác tuyệt đối.

## 5. Chuẩn hóa sự kiện để phân tích regression

Tạo một mô hình sự kiện nội bộ nhỏ và ổn định. Ví dụ:

| Trường chuẩn hóa | Nguồn có thể dùng | Quy tắc |
|---|---|---|
| **received_at** | Thời điểm collector nhận | Do server ghi nhận; không tin timestamp do client tự khai báo |
| **document_origin** | document-uri hoặc documentURL | Parse URL, chỉ giữ scheme/host/port nếu cần; bỏ query và fragment |
| **route_key** | URL tài liệu sau chuẩn hóa | Ánh xạ sang route template đã biết hoặc nhóm path; không giữ path có ID cá nhân |
| **effective_directive** | effective-directive hoặc effectiveDirective | Chuẩn hóa tên directive; lưu unknown nếu không nhận diện |
| **violated_directive** | violated-directive hoặc tên tương đương | Giữ riêng nếu có, không gộp nhầm với effective directive |
| **blocked_origin** | blocked-uri hoặc blockedURL | Chỉ giữ origin hoặc phân loại inline/eval/data/blob/other; bỏ query và fragment |
| **source_origin** | source-file hoặc sourceFile | Parse và chỉ giữ origin khi cần |
| **disposition** | disposition | Chuẩn hóa thành enforce, report hoặc unknown |
| **http_status** | status-code hoặc statusCode | Chỉ nhận số nguyên trong phạm vi hợp lệ |
| **browser_family** | user agent đã phân loại | Dùng nhóm browser/version ở mức cần thiết; tránh lưu chuỗi UA đầy đủ |
| **release_id** | Context phát hành từ hệ thống triển khai | Gắn ở phía server theo route/host/deployment, không lấy từ report body |
| **policy_id** | Phiên bản policy do ứng dụng quản lý | Gắn theo cấu hình đã phát hành, không tin original-policy từ report |

Không dùng raw URL, script sample, full user agent, nonce hoặc policy string làm metric label. Những giá trị này có cardinality cao, có thể chứa bí mật và làm hệ thống telemetry tốn kém. Hãy giữ một fingerprint đã chuẩn hóa, chẳng hạn tổ hợp route key, effective directive, blocked origin, disposition và release ID.

Có thể phân loại **blocked_origin** thành các nhóm phục vụ điều tra:

- **self:** cùng origin với tài liệu.
- **known-third-party:** host đã được phê duyệt và có trong danh mục tích hợp.
- **unknown-third-party:** host chưa được ghi nhận trong inventory.
- **inline:** hành vi inline bị policy chặn.
- **eval:** hành vi thực thi dạng eval bị policy chặn.
- **data/blob:** nguồn data hoặc blob.
- **browser-extension:** nguồn thuộc extension nếu browser cung cấp đủ dấu hiệu.
- **opaque-or-missing:** không đủ dữ liệu để phân loại.

Không tự động bỏ mọi report từ extension hoặc third-party. Hãy gắn nhãn riêng và xem xét theo route, browser và tần suất; một extension có thể gây nhiễu nhưng một nguồn third-party mới cũng có thể là regression thật.

## 6. Phân biệt regression với tín hiệu nhiễu

Một regression thường có mối liên hệ với thay đổi trong code, tài nguyên, cấu hình hoặc policy. Ví dụ:

- Sau khi phát hành bundle mới, **script-src** xuất hiện violation từ một CDN chưa có trong inventory.
- Một template mới không gắn nonce đúng cách, khiến inline script hợp lệ bị chặn.
- Build pipeline chuyển tên asset hoặc host static, nhưng CSP allowlist chưa được cập nhật.
- Một widget bên thứ ba thêm iframe hoặc kết nối mới, tạo violation ở **frame-src** hoặc **connect-src**.
- Policy bị thay đổi, directive cụ thể bị bỏ và fallback sang **default-src**, khiến hành vi khác dự kiến.
- Một trang cũ còn mở trong browser sau deployment gửi report dựa trên policy của phiên bản trước.

Tín hiệu nhiễu thường gặp:

- Browser extension chèn script hoặc style vào trang.
- Plugin chặn quảng cáo hoặc công cụ riêng tư làm thay đổi request.
- Một tích hợp bên thứ ba có hành vi không ổn định giữa browser hoặc khu vực.
- Report bị gửi lại, batch lặp hoặc crawler mở trang với môi trường khác người dùng thật.
- Report-Only ghi nhận hành vi mà policy enforce hiện tại vẫn cho phép.
- Trang cũ, tab ngủ hoặc service worker còn tồn tại sau khi deployment đã thay đổi.

Quy trình điều tra nên đi theo thứ tự:

1. Xác định **disposition** và policy ID: violation có bị enforce chặn hay chỉ được ghi nhận trong Report-Only?
2. Xác định **effective directive**: directive nào thực sự áp dụng và nguồn nào bị chặn?
3. Nhóm theo **route_key**, browser family và release ID: lỗi bắt đầu ở route hoặc phiên bản nào?
4. Kiểm tra thay đổi gần nhất trong policy, HTML template, bundler, asset host và tích hợp bên thứ ba.
5. So sánh với inventory nguồn được phê duyệt và các report cùng fingerprint trước đó.
6. Tái hiện trên browser sạch, không extension, cùng phiên bản ứng dụng và policy.
7. Quyết định sửa code, sửa policy có kiểm soát, cập nhật inventory hoặc phân loại thành nhiễu có lý do.

Không thêm một host vào allowlist chỉ để làm dashboard hết đỏ. Trước khi mở rộng policy, xác minh chủ sở hữu, nhu cầu, độ tin cậy và phạm vi tài nguyên cần cho phép. Nếu regression đến từ script inline, ưu tiên nonce hoặc hash phù hợp thay vì thêm **unsafe-inline**. Nếu báo cáo đến từ nguồn không rõ, tiếp tục chặn trong enforce policy và điều tra thay vì tự động cho phép.

## 7. Dashboard và cảnh báo theo baseline

Dashboard nên giúp trả lời các câu hỏi vận hành, không chỉ hiển thị tổng số report.

Các góc nhìn hữu ích:

| Góc nhìn | Câu hỏi cần trả lời |
|---|---|
| Enforce so với Report-Only | Có bao nhiêu violation bị chặn và bao nhiêu chỉ là cảnh báo trước khi enforce? |
| Theo release ID | Regression bắt đầu sau lần phát hành nào? |
| Theo route key | Trang hoặc nhóm endpoint nào phát sinh thay đổi? |
| Theo effective directive | Script, style, frame, image hay connection đang gặp vấn đề? |
| Theo blocked origin class | Nguồn self, third-party, inline, extension hay unknown nào tăng? |
| Theo browser family | Vấn đề chỉ xảy ra trên một browser hoặc phiên bản cụ thể? |
| Theo thời gian | Đây là spike ngắn, report lặp hay xu hướng kéo dài? |
| Sức khỏe collector | Có mất report, tăng lỗi parse hoặc backlog không? |

Dùng baseline của các release ổn định gần nhất để phát hiện thay đổi. Một số tín hiệu có thể tạo cảnh báo:

- Fingerprint mới xuất hiện trên route quan trọng sau deployment.
- Violation enforce tăng rõ rệt so với baseline trong cùng nhóm route/browser.
- Một blocked origin chưa được phê duyệt bắt đầu xuất hiện.
- Một directive nhạy cảm như **script-src** hoặc **object-src** có thay đổi bất thường.
- Report-Only tăng mạnh trước đợt chuyển policy sang enforce.
- Collector có tỷ lệ parse failure, dropped event hoặc backlog vượt ngưỡng vận hành.

Ngưỡng cần được xác định theo lưu lượng và mức độ quan trọng của từng dịch vụ; không có một con số chung phù hợp cho mọi ứng dụng. Dùng cả tỷ lệ trên số page view/request đủ điều kiện và số fingerprint mới, thay vì chỉ dùng tổng count. Một route ít traffic có thể có một violation mới rất đáng chú ý dù tổng số thấp.

Gắn sự kiện deployment vào biểu đồ để so sánh trước và sau phát hành. Có thể tạo cảnh báo theo cửa sổ thời gian, yêu cầu mức tăng kéo dài hoặc xuất hiện trên nhiều phiên truy cập để giảm false positive. Với nguồn mới hoặc violation có khả năng ảnh hưởng thực thi, gửi cảnh báo sớm cho chủ sở hữu route và policy.

Không biến từng report thành alert riêng. Hãy aggregate theo fingerprint và thời gian, giới hạn số alert đang mở và cung cấp link đến truy vấn dashboard. Nếu không, một lỗi cấu hình tạo hàng nghìn report sẽ làm đội vận hành bỏ qua cảnh báo.

## 8. Ví dụ collector chuẩn hóa report

Đoạn mã sau minh họa một collector Node.js đơn giản. Nó nhận cả legacy object và Reporting API batch, chỉ lấy trường cần thiết, giới hạn số report và không phản hồi lại nội dung thô.

~~~javascript
const MAX_BODY_BYTES = 64 * 1024;
const MAX_BATCH_ITEMS = 50;

function safeOrigin(raw) {
  if (typeof raw !== "string" || raw.length > 2048) return null;

  try {
    const url = new URL(raw);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    return url.origin;
  } catch {
    return null;
  }
}

function safeDirective(value) {
  if (typeof value !== "string" || value.length > 80) return "unknown";
  return /^[a-z][a-z0-9-]*$/i.test(value) ? value.toLowerCase() : "unknown";
}

function normalizeReport(item, receivedAt, releaseContext) {
  const legacy = item && item["csp-report"];
  const body = legacy || (item && item.body) || {};
  const documentUrl = legacy
    ? body["document-uri"]
    : body.documentURL || (item && item.url);
  const blockedUrl = legacy
    ? body["blocked-uri"]
    : body.blockedURL;
  const directive = legacy
    ? body["effective-directive"] || body["violated-directive"]
    : body.effectiveDirective;
  const disposition = body.disposition;

  return {
    receivedAt,
    documentOrigin: safeOrigin(documentUrl),
    blockedOrigin: safeOrigin(blockedUrl),
    effectiveDirective: safeDirective(directive),
    disposition: disposition === "enforce" || disposition === "report"
      ? disposition
      : "unknown",
    releaseId: releaseContext.releaseId,
    policyId: releaseContext.policyId
  };
}

async function handleCspReports(req, res) {
  const raw = await readBodyWithLimit(req, MAX_BODY_BYTES);
  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch {
    return res.status(400).json({ code: "INVALID_REPORT" });
  }

  const isLegacy = parsed && typeof parsed === "object" && parsed["csp-report"];
  const isBatch = Array.isArray(parsed);

  if (!isLegacy && !isBatch) {
    return res.status(400).json({ code: "INVALID_REPORT" });
  }

  const items = isLegacy ? [parsed] : parsed;
  if (items.length > MAX_BATCH_ITEMS) {
    return res.status(413).json({ code: "REPORT_BATCH_TOO_LARGE" });
  }

  const events = items
    .filter((item) => isLegacy || item?.type === "csp-violation")
    .map((item) => normalizeReport(item, new Date().toISOString(), req.releaseContext));

  await telemetryQueue.publishBatch(events);
  return res.status(204).end();
}
~~~

Đây là khung minh họa, không phải middleware có thể đưa vào production nguyên trạng. **readBodyWithLimit** phải thực sự giới hạn số byte trong lúc đọc stream, không đợi đọc toàn bộ body rồi mới kiểm tra. **releaseContext** phải được gắn ở phía server theo host/deployment, không lấy từ JSON report. Collector thực tế cần xử lý content type, lỗi queue, rate limit, timeout, batch rỗng, schema chi tiết và logging an toàn.

Ví dụ cũng cố ý chỉ giữ origin thay vì URL đầy đủ. Nếu cần route để điều tra, hãy ánh xạ document URL vào route template từ inventory ứng dụng, bỏ query string và fragment, rồi lưu route key. Không lưu **originalPolicy**, **script-sample**, referrer hoặc user agent đầy đủ nếu chưa chứng minh được nhu cầu.

## 9. Bảo vệ quyền riêng tư và dữ liệu telemetry

CSP report có thể chứa nhiều dữ liệu hơn mức cần thiết để phát hiện regression:

- **document-uri/documentURL:** có thể chứa query string, mã định danh hoặc tham số nhạy cảm.
- **blocked-uri/blockedURL:** có thể chứa path hoặc query của dịch vụ bên thứ ba.
- **referrer:** có thể tiết lộ trang trước đó và thông tin trong URL.
- **source-file/sourceFile:** có thể để lộ cấu trúc đường dẫn hoặc tên file nội bộ.
- **original-policy/originalPolicy:** có thể chứa nonce hoặc chi tiết cấu hình.
- **script-sample/sample:** có thể chứa đoạn mã hoặc dữ liệu nhạy cảm nằm trong inline script/style.
- **user_agent:** có thể tạo fingerprint thiết bị khi kết hợp với các thuộc tính khác.

Các biện pháp nên áp dụng:

1. Thu thập tối thiểu các trường cần cho phân tích directive, nguồn bị chặn, route và release.
2. Parse URL bằng thư viện, chỉ giữ origin hoặc route template; bỏ userinfo, query, fragment và phần path chứa định danh.
3. Không bật **report-sample** trừ khi có nhu cầu điều tra cụ thể, đánh giá quyền riêng tư và giới hạn truy cập.
4. Không lưu policy string, nonce, script sample hoặc raw body vào log ứng dụng.
5. Giới hạn thời gian lưu dữ liệu chi tiết; giữ dữ liệu aggregate lâu hơn nếu cần theo dõi xu hướng.
6. Phân quyền dashboard và kho telemetry; che dữ liệu trong công cụ hỗ trợ và export.
7. Không dùng URL, user agent, nonce hoặc nội dung sample làm metric label hay khóa phân vùng có cardinality cao.
8. Tài liệu hóa mục đích thu thập, chủ sở hữu dữ liệu, retention và quy trình xóa.

Báo cáo gửi đến collector là input không tin cậy. Không hiển thị nguyên giá trị report trong HTML dashboard; dùng output encoding theo ngữ cảnh, giới hạn độ dài và escape ký tự điều khiển khi ghi log. Collector cũng không nên trả lại lỗi parser hoặc nội dung nhận được trong response, vì endpoint báo cáo không cần phản chiếu dữ liệu để hoạt động.

## 10. Kiểm thử và vận hành khi phát hành policy

CSP policy và report pipeline đều cần được kiểm tra trước khi triển khai rộng.

**Kiểm thử policy và ứng dụng:**

- Kiểm tra response HTML có đúng CSP header, policy ID và nonce mới cho từng response hay không.
- Xác minh script/style hợp lệ được tải hoặc thực thi, còn nguồn không được phép bị chặn trong chế độ enforce.
- Chạy Report-Only trên tập route và browser đại diện trước khi bật enforce cho policy mới.
- Kiểm tra cả directive cụ thể và fallback, ví dụ **script-src-elem**, **script-src-attr** và **default-src**.
- Kiểm tra thay đổi bundler, asset host, iframe, worker, WebSocket/API endpoint và tích hợp bên thứ ba.
- Kiểm tra endpoint nhận legacy report và Reporting API batch; kiểm tra body sai định dạng, batch quá lớn và report có trường thiếu.
- Kiểm tra report trùng, report không có URL, blocked URI dạng inline/eval/data/blob và giá trị chứa ký tự điều khiển.
- Xác minh dashboard không hiển thị HTML từ report và log không lưu query string, token hoặc sample nhạy cảm.

**Quy trình rollout gợi ý:**

1. Tạo policy mới và gắn policy ID/version trong hệ thống phát hành.
2. Bật Report-Only ở phạm vi phù hợp, thu thập baseline theo route và browser.
3. Điều tra fingerprint mới; phân biệt lỗi ứng dụng, tích hợp được duyệt và nhiễu từ môi trường client.
4. Sửa code hoặc policy có lý do, sau đó chạy lại kiểm thử tự động và browser test.
5. Chuyển sang enforce theo từng nhóm route hoặc phần trăm traffic nếu kiến trúc cho phép.
6. Theo dõi blocked violation, lỗi collector và chỉ số ứng dụng sau khi enforce.
7. Giữ khả năng rollback policy về phiên bản đã biết an toàn nếu regression ảnh hưởng người dùng.

Không xóa toàn bộ báo cáo sau mỗi lần phát hành. Giữ baseline và release history để nhận biết regression tái diễn. Khi policy được thay đổi có chủ đích, ghi lại lý do, chủ sở hữu, nguồn được thêm/bớt và ngày hiệu lực để dashboard có thể giải thích sự thay đổi.

## 11. Checklist phát hiện regression qua CSP report

- [ ] Policy có endpoint báo cáo được cấu hình và collector đã được kiểm tra trước khi bật policy.
- [ ] Enforce và Report-Only được phân biệt rõ trong dữ liệu, dashboard và cảnh báo.
- [ ] Collector nhận biết legacy CSP report và Reporting API batch, kiểm tra schema và giới hạn kích thước.
- [ ] Report được chuẩn hóa theo route, effective directive, blocked origin, disposition và release.
- [ ] Query string, fragment, nonce, raw policy, script sample và dữ liệu nhạy cảm được loại bỏ hoặc bảo vệ.
- [ ] Report trùng được aggregate; report giả mạo không thể kích hoạt hành động nghiệp vụ.
- [ ] Dashboard có baseline ổn định và lọc được theo release, route, browser và directive.
- [ ] Cảnh báo dựa trên fingerprint mới, mức tăng so với baseline và mức độ ảnh hưởng; không alert từng report riêng.
- [ ] Có quy trình điều tra extension, third-party, tab cũ và các nguồn nhiễu.
- [ ] Không mở rộng allowlist chỉ để xóa violation; mọi thay đổi policy có chủ sở hữu và lý do.
- [ ] Collector được giám sát về lỗi parse, rate limit, queue backlog và dropped event.
- [ ] Có kiểm thử regression cho policy, nonce, asset host, iframe, worker và các endpoint kết nối.

Theo dõi CSP violation hiệu quả khi mỗi report được xem là một tín hiệu có ngữ cảnh: directive nào bị vi phạm, trang nào phát sinh, nguồn nào bị chặn, policy đang enforce hay chỉ report, và thay đổi phát hành nào có liên quan. Khi chuẩn hóa và bảo vệ dữ liệu report đúng cách, nhóm có thể phát hiện regression sớm, giữ CSP chặt chẽ và tránh biến hệ thống telemetry thành nơi lưu trữ hoặc phát tán dữ liệu không tin cậy.
