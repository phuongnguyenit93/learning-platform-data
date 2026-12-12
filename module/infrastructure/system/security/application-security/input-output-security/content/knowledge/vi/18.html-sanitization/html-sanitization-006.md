# Quyết định lưu sanitized content hay raw content

## Mục tiêu và phạm vi

Khi sản phẩm cho phép người dùng nhập rich text hoặc HTML, hệ thống phải quyết định lưu nội dung gốc (raw content), nội dung đã qua HTML sanitizer (sanitized content), hay cả hai. Quyết định này ảnh hưởng tới khả năng chỉnh sửa, bảo toàn ý nghĩa nội dung, tốc độ render, khả năng cập nhật chính sách bảo mật và mức độ bảo vệ dữ liệu nhạy cảm.

Không có một lựa chọn duy nhất phù hợp mọi sản phẩm. Với plain text, thường nên lưu văn bản nghiệp vụ và encode khi xuất ra từng sink; không cần biến nó thành HTML đã escape. Với rich text HTML, có thể lưu một bản nguồn để chỉnh sửa/tái xử lý và một bản sanitized để render, hoặc chỉ lưu bản sanitized nếu không cần giữ nội dung gốc. Dù chọn cách nào, raw content phải luôn được coi là dữ liệu không tin cậy và tuyệt đối không được render như HTML trực tiếp.

Bài học thuộc chương **HTML sanitization** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng; phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Trong phạm vi bài học, cần thiết kế vòng đời lưu trữ và sử dụng nội dung rich text sao cho mọi bản được render đều được sanitize theo policy hiện hành, có thể truy vết phiên bản và không làm lộ raw source.

Nguyên tắc cốt lõi:

- Raw content là nguồn không tin cậy, không phải bản an toàn để hiển thị.
- Sanitized content là một bản dẫn xuất theo một policy và phiên bản sanitizer cụ thể; nó có thể trở nên lỗi thời khi policy hoặc thư viện thay đổi.
- Chỉ render bản sanitized qua một sink có chủ đích dành cho HTML đã sanitize; dữ liệu vẫn cần encoding phù hợp nếu chuyển sang context khác.
- Chọn lưu raw, sanitized hay cả hai dựa trên nhu cầu chỉnh sửa, tái xử lý, audit, riêng tư, chi phí và khả năng vận hành.

## 1. Phân biệt raw content và sanitized content

**Raw content** là nội dung nhận từ người dùng hoặc nguồn bên ngoài trước khi áp dụng HTML sanitizer. Nó có thể chứa thẻ, attribute, URL, CSS hoặc cấu trúc mà ứng dụng không muốn cho phép. Raw content có thể cần thiết để người dùng tiếp tục chỉnh sửa hoặc để áp dụng lại policy mới, nhưng phải được bảo vệ như input không tin cậy.

**Sanitized content** là kết quả sau khi một sanitizer chuyên dụng parse nội dung và chỉ giữ lại cấu trúc được policy cho phép. Ví dụ, policy có thể cho phép `p`, `strong`, `em`, `ul`, `li` và một tập link `https` hợp lệ, đồng thời loại bỏ event handler, script, iframe, style nguy hiểm hoặc URL scheme không được hỗ trợ.

| Thuộc tính | Raw content | Sanitized content |
| --- | --- | --- |
| Nguồn | Nội dung nhận từ client/import/editor | Được tạo bởi sanitizer từ một raw revision cụ thể |
| Mức tin cậy | Không tin cậy | Chỉ được tin cậy trong phạm vi policy, phiên bản và sink đã xác định |
| Mục đích | Chỉnh sửa, lưu nguồn, tái xử lý hoặc audit khi có lý do | Render rich text theo policy |
| Có thể thay đổi khi policy cập nhật? | Không cần thay đổi nội dung gốc | Có thể phải tạo lại từ raw source |
| Có thể render trực tiếp? | Không | Chỉ qua API/slot dành cho sanitized HTML; không dùng cho JavaScript, URL hay SQL |
| Quyền truy cập | Hạn chế chặt; có thể chứa nội dung độc hại hoặc dữ liệu nhạy cảm | Có thể được cấp quyền đọc rộng hơn nếu nội dung đã được duyệt và không chứa dữ liệu ngoài phạm vi |

Sanitized không có nghĩa là “an toàn tuyệt đối”. Kết quả chỉ phù hợp với policy và mục đích mà sanitizer đã được cấu hình. Một chuỗi sanitized cho HTML body không tự an toàn trong JavaScript string, CSS, URL, SQL, shell hoặc log.

## 2. Bắt đầu từ loại nội dung và nhu cầu sản phẩm

Trước khi chọn mô hình lưu trữ, hãy xác định trường dữ liệu thực sự là loại nào:

- **Plain text**: tên, bình luận văn bản thuần, ghi chú không hỗ trợ markup. Lưu text theo quy tắc nghiệp vụ và output encode tại sink; không cần HTML sanitizer.
- **Rich text hạn chế**: người dùng được phép dùng một tập định dạng như đoạn văn, danh sách, in đậm, liên kết. Đây là trường hợp phù hợp với HTML sanitizer allowlist.
- **HTML tùy ý hoặc template**: người dùng được tạo markup phức tạp hoặc cấu trúc có thể thực thi. Cần đánh giá lại tính năng; nếu thật sự cần, phải có sandbox hoặc môi trường xem trước cô lập, policy và kiểm soát mạnh hơn.
- **Tệp HTML/SVG nhập từ bên ngoài**: không coi nó như rich text bình thường. Cần parser, sanitizer và chính sách file riêng; cân nhắc tải xuống hoặc rasterize thay vì inline.

Đừng áp dụng sanitizer HTML cho mọi string trong database. Một tên người dùng hoặc nội dung plain text nên được lưu như text; nếu encode HTML trước khi lưu, các consumer JSON, mobile, email hoặc export có thể nhìn thấy entity như `&amp;`. Ngược lại, rich text cần một quy trình sanitizer có phiên bản và sink render rõ ràng.

### 2.1. Các câu hỏi quyết định

1. Người dùng có cần mở lại và chỉnh sửa chính nội dung họ đã nhập không?
2. Có cần tái sanitize dữ liệu cũ khi policy hoặc thư viện phát hiện lỗ hổng không?
3. Có yêu cầu audit, lưu bằng chứng hoặc khôi phục nội dung trước khi biến đổi không?
4. Raw content có chứa dữ liệu cá nhân, bí mật, nội dung bị cấm hoặc thông tin cần thời hạn lưu ngắn không?
5. Có nhiều consumer render cùng nội dung trong HTML, email, PDF, mobile hoặc API không?
6. Có thể chấp nhận chi phí sanitize lúc ghi, lúc đọc, hoặc chạy batch nền không?
7. Policy có thể khác theo tenant, sản phẩm, loại nội dung hoặc mức quyền không?
8. Ai được phép đọc raw source, ai được phép xem sanitized output và ai được phép thay đổi policy?

Trả lời các câu hỏi này trước khi quyết định schema database. Không chọn lưu cả hai chỉ vì dung lượng rẻ; raw copy có thể làm tăng đáng kể nghĩa vụ bảo vệ dữ liệu và thời gian lưu giữ.

## 3. Mô hình chỉ lưu raw content

Trong mô hình này, database giữ nội dung nguồn. Khi cần render, ứng dụng lấy raw content, chạy sanitizer với policy hiện hành rồi trả kết quả.

```text
Editor/client
    │
    ▼
Validate request + authorization
    │
    ▼
Store raw revision (untrusted)
    │
    ▼
Read for display
    │
    ▼
Sanitizer(policy version hiện hành)
    │
    ▼
Sanitized HTML
    │
    ▼
HTML sink có chủ đích
```

### 3.1. Ưu điểm

- Luôn có nguồn đầu vào để áp dụng lại policy mới hoặc phiên bản sanitizer đã vá.
- Người dùng có thể chỉnh sửa nội dung gốc mà không mất markup hoặc định dạng bị policy hiện tại loại bỏ.
- Không cần lưu nhiều bản dẫn xuất nếu chỉ có một loại consumer.
- Có thể thay đổi policy theo từng lần render, ví dụ theo tenant hoặc loại trang, nếu kiến trúc và cache được thiết kế rõ.

### 3.2. Nhược điểm và rủi ro

- Sanitizer chạy mỗi lần đọc/render, làm tăng CPU, latency và tải lên hệ thống khi nội dung được xem nhiều.
- Lỗi hoặc thay đổi cấu hình sanitizer có thể ảnh hưởng trực tiếp mọi request; cần rollout và rollback cẩn thận.
- Raw source phải được bảo vệ trong database, backup, replica, search index, admin tool và log.
- Nếu bất kỳ đường code nào vô tình render raw field, XSS có thể xảy ra.
- Cache sanitized output cần gắn với content revision và sanitizer policy version; nếu không, cache cũ có thể tồn tại sau khi policy đổi.

Chỉ lưu raw không có nghĩa là được phép hiển thị raw. Mọi đường render phải gọi sanitizer thành công và dùng kết quả của lần sanitize đó. Nếu sanitizer lỗi hoặc vượt giới hạn, fail closed: không fallback sang raw HTML.

### 3.3. Khi phù hợp

Mô hình này có thể phù hợp khi nội dung ít được đọc, policy thay đổi thường xuyên, cần giữ nguồn để chỉnh sửa hoặc hệ thống đã có năng lực render-time sanitization ổn định. Cần có timeout, memory/concurrency limits và cache có version để tránh việc sanitize lặp làm quá tải.

## 4. Mô hình chỉ lưu sanitized content

Trong mô hình này, ứng dụng sanitize khi nhận/cập nhật nội dung rồi chỉ lưu kết quả. Raw source bị loại bỏ sau khi hoàn tất các bước cần thiết.

```text
Editor/client
    │
    ▼
Validate request + authorization
    │
    ▼
Sanitizer(policy version hiện hành)
    │
    ▼
Store sanitized revision + policy version
    │
    ▼
Read and render through HTML slot
```

### 4.1. Ưu điểm

- Không phải chạy sanitizer cho mỗi lần đọc; render có thể nhanh và ổn định hơn.
- Không giữ raw source lâu dài, giảm số bản dữ liệu không tin cậy cần bảo vệ.
- Mọi nội dung đã lưu đều có thể được yêu cầu đi qua cùng một policy tại thời điểm ghi.
- Đơn giản hơn cho sản phẩm không cần chỉnh sửa lại source hoặc tái tạo nội dung từ bản gốc.

### 4.2. Nhược điểm và rủi ro

- Sanitization thường là biến đổi mất thông tin. Thẻ, attribute hoặc markup bị loại bỏ có thể không khôi phục được.
- Khi policy thay đổi hoặc sanitizer có lỗ hổng, không thể tái tạo bản mới từ raw nếu raw đã bị xóa.
- Người dùng chỉnh sửa lại có thể chỉ nhận được nội dung đã bị lược bỏ, không còn bản gốc họ nhập.
- Nếu sanitize lỗi hoặc policy quá rộng lúc ghi, kết quả có thể được lưu lâu dài và lan tới nhiều consumer.
- Cần quy trình migration hoặc yêu cầu người dùng nhập lại nếu cần thay đổi policy mà không có raw source.

### 4.3. Khi phù hợp

Mô hình này phù hợp khi sản phẩm không cần giữ bản gốc, nội dung được phép rất hạn chế, yêu cầu giảm lưu giữ dữ liệu không tin cậy cao hoặc nội dung chủ yếu là một bản trình bày đã được duyệt. Cần chấp nhận rõ rằng thay đổi policy về sau có thể không thể tái xử lý chính xác.

Không dùng mô hình này chỉ để tránh thiết kế quyền truy cập raw. Nếu nghiệp vụ cần chỉnh sửa hoặc tái sanitize, xóa raw quá sớm có thể tạo chi phí khôi phục và rủi ro vận hành lớn hơn.

## 5. Mô hình lưu cả raw và sanitized

Với nhiều sản phẩm rich text, mô hình lai thường cân bằng được khả năng chỉnh sửa và hiệu năng render: lưu raw revision có kiểm soát, đồng thời lưu một sanitized derivative gắn với policy version.

```text
Raw content revision
        │
        ▼
Sanitizer + policy version + library version
        │
        ▼
Sanitized derivative
        │
        ▼
HTML render sink
```

Ví dụ schema khái niệm:

```sql
CREATE TABLE rich_content (
  id                         BIGINT PRIMARY KEY,
  owner_id                   BIGINT NOT NULL,
  source_revision            BIGINT NOT NULL,
  raw_content                TEXT,
  sanitized_html             TEXT NOT NULL,
  sanitizer_policy_version   VARCHAR(64) NOT NULL,
  sanitizer_library_version  VARCHAR(64) NOT NULL,
  sanitized_at               TIMESTAMP NOT NULL,
  content_status             VARCHAR(24) NOT NULL
);
```

Schema này chỉ minh họa. `raw_content` có thể nullable nếu sản phẩm xóa raw sau một khoảng thời gian; cũng có thể đặt raw ở bảng, object store hoặc vault riêng với quyền truy cập hẹp hơn. Trường revision và version giúp xác định sanitized derivative được tạo từ nguồn nào và bằng policy nào.

### 5.1. Lợi ích

- Có thể render nhanh từ sanitized derivative mà không chạy sanitizer trên mỗi request.
- Có raw source để chỉnh sửa hoặc tái sanitize khi policy được cập nhật, nếu retention cho phép.
- Có thể audit thời điểm, phiên bản thư viện và policy đã tạo ra derivative.
- Có thể chạy batch re-sanitization, so sánh kết quả và rollout trước khi chuyển bản đang phục vụ.

### 5.2. Rủi ro cần quản lý

- Raw source có mức độ nhạy cảm cao hơn; phải giới hạn quyền, mã hóa, audit và retention.
- Raw và sanitized có thể lệch revision nếu cập nhật không nguyên tử hoặc job nền thất bại.
- Sanitized derivative có thể cũ khi policy thay đổi; không được mặc định rằng bản đã lưu luôn còn phù hợp.
- Nhiều bản copy làm tăng dung lượng, backup footprint và phạm vi phải xóa khi người dùng yêu cầu xóa dữ liệu.
- Cache, search index, preview, export và CDN có thể giữ derivative cũ sau khi nội dung hoặc policy đổi.

### 5.3. Giữ revision nhất quán

Khi người dùng cập nhật nội dung, hãy gắn raw và sanitized với cùng `source_revision`. Quy trình có thể là:

1. Xác thực actor và quyền sửa đúng tài nguyên.
2. Tạo revision mới từ request body đã giới hạn kích thước.
3. Sanitize raw revision bằng policy đã chọn.
4. Lưu raw revision, sanitized output, policy version và library version trong cùng transaction hoặc một quy trình publish có trạng thái rõ.
5. Chỉ đánh dấu revision là published khi sanitized derivative đã được tạo và xác minh.
6. Vô hiệu hóa cache/index của revision cũ sau khi publish thành công.

Nếu sanitizer chạy bất đồng bộ, không để nội dung mới ở trạng thái published trước khi có derivative an toàn. Có thể giữ trạng thái `pending_sanitization`, tiếp tục phục vụ revision cũ đã sanitized, rồi chuyển atomically sang revision mới khi job hoàn tất.

## 6. Sanitize lúc ghi hay lúc đọc?

Đây là quyết định riêng với việc lưu raw hay sanitized. Có thể lưu raw và sanitize lúc đọc; lưu sanitized lúc ghi; hoặc kết hợp cả hai.

| Chiến lược | Khi chạy sanitizer | Điểm mạnh | Điểm cần quản lý |
| --- | --- | --- | --- |
| Write-time | Khi tạo/cập nhật nội dung | Render nhanh; derivative có sẵn để kiểm tra trước publish. | Phải re-sanitize khi policy/thư viện thay đổi. |
| Read-time | Mỗi lần cần render hoặc khi cache miss | Dùng policy hiện hành; không cần batch update toàn bộ nội dung ngay. | Tốn CPU/latency; lỗi sanitizer ảnh hưởng request; cần cache versioned. |
| Hybrid | Sanitize lúc ghi, lưu derivative; re-sanitize nền khi policy đổi và kiểm tra lúc đọc version | Cân bằng hiệu năng và khả năng cập nhật. | Cần quản lý version, queue, trạng thái stale và rollout. |

### 6.1. Write-time sanitization

Write-time sanitization thường phù hợp khi nội dung được đọc nhiều hơn ghi. Sanitizer chạy trước khi publish, nên có thể từ chối hoặc cách ly nội dung nếu parse lỗi, vượt giới hạn hoặc không thể tạo derivative. Render chỉ đọc sanitized output đã gắn policy version.

Nhược điểm là khi policy mới loại bỏ thêm một thẻ hoặc URL scheme, các bản cũ vẫn mang policy cũ. Cần theo dõi policy version và có kế hoạch re-sanitize.

### 6.2. Read-time sanitization

Read-time sanitization phù hợp khi muốn áp dụng policy mới ngay cho mỗi lần render hoặc khi nội dung ít được đọc. Nhưng request path phải có giới hạn CPU, memory, thời gian và concurrency. Không chạy sanitizer không giới hạn trong thread xử lý request; cân nhắc cache và worker pool.

Sanitizer lỗi, timeout hoặc không thể parse phải dẫn tới fallback an toàn như không hiển thị nội dung, hiển thị plain text đã encode hoặc trả lỗi có kiểm soát. Không được fallback sang raw HTML.

### 6.3. Cache sanitized output đúng cách

Cache key nên bao gồm ít nhất:

- Content ID và source revision.
- Sanitizer policy version.
- Sanitizer library/version hoặc build identifier khi nó ảnh hưởng kết quả.
- Tenant hoặc scope nếu policy khác nhau theo tenant.
- Locale/theme chỉ khi chúng làm thay đổi transformation.

Khi bất kỳ thành phần nào thay đổi, cache cũ không còn được coi là derivative hợp lệ. Dùng TTL đơn thuần không bảo đảm cập nhật kịp thời nếu policy vừa được siết chặt. Có thể dùng versioned cache key và invalidate chủ động.

## 7. Quản lý sanitizer policy và phiên bản

Sanitizer là thành phần bảo mật có thể thay đổi theo thời gian. Một policy có thể được siết chặt khi phát hiện bypass, thư viện có thể phát hành bản vá, hoặc sản phẩm có thể loại bỏ một thẻ/attribute không còn cần thiết.

### 7.1. Policy phải được định nghĩa tường minh

Policy nên mô tả:

- Thẻ HTML được phép và bị cấm.
- Attribute được phép theo từng thẻ; mặc định loại bỏ event handler như `onclick`.
- URL scheme được phép trong `href`/`src`; có thể yêu cầu `https` và giới hạn host theo tính năng.
- Cách xử lý `target`, `rel`, `id`, `class`, `style` và attribute tùy chỉnh.
- Có cho phép CSS inline không; nếu có, chỉ dùng CSS sanitizer/parser chuyên dụng với allowlist property/value.
- Có cho phép iframe, media embed, SVG, MathML, form hoặc custom element không; mặc định loại bỏ nếu không có yêu cầu rõ.
- Giới hạn kích thước, độ sâu, số node và thời gian xử lý.
- Cách xử lý comment, malformed markup, namespace và URL tương đối.

Không viết sanitizer bằng regex. Dùng thư viện HTML sanitizer được duy trì, hiểu parser/browser behavior và có cơ chế cập nhật policy.

### 7.2. Gắn version vào derivative

Mỗi sanitized derivative nên có metadata cho biết:

- `sanitizer_policy_version`: phiên bản allowlist và quy tắc sản phẩm.
- `sanitizer_library_version`: phiên bản thư viện thực thi.
- `source_revision`: raw content revision đã dùng làm đầu vào.
- `sanitized_at`: thời điểm tạo.
- `status`: current, stale, pending, failed hoặc trạng thái tương đương.

Không chỉ lưu một boolean `isSanitized=true`. Boolean không nói sanitizer nào, policy nào, source revision nào hoặc derivative có còn hiện hành không.

### 7.3. Nâng cấp thư viện và policy

Khi có bản vá sanitizer hoặc thay đổi policy:

1. Xác định các record đang dùng policy/library version cũ.
2. Đánh giá mức độ ảnh hưởng và chọn thứ tự ưu tiên, ví dụ nội dung công khai, nội dung nhiều lượt xem hoặc nội dung có thẻ bị ảnh hưởng.
3. Chạy re-sanitization trên raw source trong worker có quota và giới hạn tài nguyên.
4. So sánh derivative mới/cũ, kiểm tra các thay đổi markup và regression của tính năng.
5. Chỉ publish derivative mới sau khi validation và kiểm thử đạt yêu cầu.
6. Invalidate cache, search index, preview và bản export liên quan.
7. Theo dõi lỗi, tỷ lệ stale và số record chưa xử lý; có kế hoạch rollback policy nếu cần.

Nếu chỉ còn sanitized content, không thể tái tạo những phần đã bị loại bỏ. Khi đó cần đánh giá xem có thể giữ nguyên bản hiện tại, yêu cầu người dùng nhập lại, hay phục hồi từ backup có kiểm soát và hợp pháp.

## 8. Bảo vệ raw source và dữ liệu dẫn xuất

Raw content có thể chứa markup nguy hiểm, URL, thông tin cá nhân, bí mật hoặc nội dung bị cấm. Nó cần chính sách bảo vệ riêng:

- Chỉ cấp quyền đọc raw cho service/editor/admin thực sự cần; không đưa raw vào API public.
- Mã hóa khi truyền và khi lưu theo tiêu chuẩn của nền tảng; quản lý key riêng.
- Ghi audit cho thao tác đọc/export raw nếu dữ liệu nhạy cảm.
- Đặt retention cụ thể; xóa raw khi hết mục đích nghiệp vụ hoặc theo yêu cầu xóa dữ liệu.
- Không ghi raw vào application log, tracing span, analytics event hoặc error report.
- Kiểm soát backup, replica, search index và bản export; xóa dữ liệu theo quy trình tương ứng.
- Giới hạn kích thước và loại nội dung trước khi lưu; chống payload quá lớn hoặc cấu trúc gây tốn tài nguyên.

Không cho người dùng xem raw content của người khác chỉ vì họ có quyền xem sanitized page. Quyền đọc bản render và quyền đọc nguồn chỉnh sửa là hai quyền khác nhau. Tương tự, service tạo preview không cần quyền đọc toàn bộ dữ liệu nhạy cảm nếu chỉ cần một DTO tối thiểu.

### 8.1. Retention và quyền riêng tư

Lưu cả raw và sanitized làm tăng số bản dữ liệu cá nhân được giữ. Hãy xác định:

- Mục đích cụ thể cần raw source.
- Thời gian giữ raw source và điều kiện xóa.
- Cách xử lý backup và bản sao sau khi xóa.
- Quyền truy cập theo tenant, owner và vai trò.
- Cách xử lý yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu.

Nếu raw chỉ cần trong một khoảng thời gian để hỗ trợ chỉnh sửa hoặc re-sanitize, có thể xóa raw sau thời hạn đó và giữ sanitized derivative cùng metadata. Quyết định phải phù hợp nghĩa vụ pháp lý và nghiệp vụ; không giữ vô thời hạn chỉ vì có thể hữu ích trong tương lai.

### 8.2. Tách storage và API

Có thể lưu raw source trong vùng dữ liệu hạn chế và sanitized derivative trong bảng/collection phục vụ đọc. API public chỉ trả field sanitized được phép. Điều này giúp giảm nguy cơ một serializer vô tình lộ raw field khi entity thay đổi.

Tránh serialize nguyên ORM entity có cả `raw_content` và `sanitized_html`. Dùng DTO riêng:

```ts
function toPublicContentDto(record: ContentRecord) {
  return {
    id: record.id,
    title: record.title,
    sanitizedHtml: record.sanitizedHtml
  };
}

function toEditorDto(record: ContentRecord, actor: Actor) {
  authorize(actor, "content:edit", record);
  return {
    id: record.id,
    title: record.title,
    rawContent: record.rawContent
  };
}
```

Ví dụ chỉ minh họa tách DTO; authorization phải được thực thi và await đúng theo framework. Không để client tự chọn `includeRaw=true` mà không kiểm tra quyền.

## 9. Sanitized HTML vẫn cần xử lý đúng sink

Sanitized HTML được tạo cho một mục đích render cụ thể. Nó không trở thành dữ liệu tin cậy cho mọi ngữ cảnh.

| Nơi dùng tiếp | Cách xử lý |
| --- | --- |
| HTML rich-text slot | Render qua API/component dành riêng cho sanitized HTML; bảo đảm policy phù hợp với browser context. |
| HTML text node | Nếu muốn hiển thị markup như chữ, encode text hoặc dùng `textContent`; không render HTML. |
| JSON API | JSON serializer; không HTML-escape toàn bộ JSON. Có thể trả sanitized HTML trong field có tên/hợp đồng rõ. |
| Email HTML | Áp dụng policy phù hợp với email client và sanitize/encode theo pipeline email riêng. |
| PDF renderer | Kiểm tra khả năng parser, URL/resource loading và sandbox của renderer; HTML an toàn cho browser chưa chắc an toàn cho PDF engine. |
| JavaScript/CSS/URL | Không dùng sanitized HTML như source; trích dữ liệu cần thiết và xử lý theo context riêng. |
| Log | Không ghi nguyên rich text; log metadata hoặc mã lỗi cần thiết. |

Sanitizer có thể cho phép `href` trong HTML, nhưng link vẫn có thể cần policy bổ sung cho redirect, external navigation hoặc `rel` attributes. Sanitized HTML không thay authorization khi người dùng click hoặc tải tài nguyên.

Không tự decode entity hoặc chỉnh sửa chuỗi sanitized bằng regex sau khi sanitizer chạy. Nếu cần biến đổi nội dung, thực hiện trước sanitizer hoặc parse/modify bằng DOM/HTML library rồi sanitize lại trước khi publish.

## 10. Xử lý chỉnh sửa và migration dữ liệu

### 10.1. Người dùng chỉnh sửa nội dung

Nếu editor cần hiển thị lại nội dung đã lưu, hãy quyết định editor nhận raw source hay sanitized representation. Raw source giúp bảo toàn những phần chưa bị loại bỏ, nhưng chỉ được trả cho owner/editor có quyền và qua API riêng. Nếu chỉ có sanitized derivative, giao diện chỉnh sửa phải thông báo rằng một số markup không được hỗ trợ có thể đã bị loại bỏ.

Khi lưu bản sửa:

1. Kiểm tra quyền và revision hiện tại để tránh ghi đè thay đổi đồng thời.
2. Nhận raw input mới với giới hạn kích thước.
3. Sanitize bằng policy hiện hành.
4. Lưu source revision và derivative có version nhất quán.
5. Publish và invalidate cache sau khi transaction/step hoàn tất.

Không lấy sanitized HTML hiện tại, nối thêm raw input rồi đánh dấu toàn bộ là sanitized. Hãy xác định rõ nguồn của mỗi fragment và sanitize toàn bộ document cuối cùng.

### 10.2. Re-sanitize dữ liệu cũ

Batch re-sanitization cần có kiểm soát:

- Chạy theo batch có kích thước giới hạn và concurrency thấp để không ảnh hưởng request production.
- Ghi trạng thái `pending`, `failed` và `current`; có retry giới hạn, backoff và dead-letter cho record lỗi.
- Không ghi đè derivative đang phục vụ cho tới khi bản mới hoàn tất kiểm tra.
- Dùng source revision và policy version để tránh job cũ ghi đè kết quả mới hơn.
- Có checksum hoặc metadata để xác minh nguồn và kết quả; không cần log toàn bộ nội dung.
- Sau publish, invalidate cache, CDN, search index và preview đã tạo từ derivative cũ.

Không re-sanitize từ một bản sanitized cũ nếu raw source còn tồn tại và cần bảo toàn khả năng áp dụng policy mới. Sanitization có thể mất thông tin; đầu vào của lần chạy mới nên là raw revision gốc.

### 10.3. Khi raw source không còn

Nếu chỉ lưu sanitized content hoặc raw đã hết retention, cần xác định giới hạn khôi phục:

- Có thể giữ derivative cũ nếu policy mới không làm nó mất an toàn? Chỉ quyết định sau đánh giá rủi ro và policy.
- Có thể yêu cầu người dùng chỉnh sửa/nhập lại nội dung không?
- Có backup hợp pháp và được bảo vệ để khôi phục raw không?
- Có thể thay nội dung bằng plain text đã encode nếu không thể xác minh sanitized output cũ?

Không tự decode HTML entities hoặc “unsanitize” để tạo lại raw. Những biến đổi đã loại bỏ markup/attribute không thể đảo ngược một cách đáng tin cậy.

## 11. Cache, tìm kiếm và bản sao dẫn xuất

Nội dung sanitized có thể được sao chép sang cache, search index, preview thumbnail, email queue, CDN hoặc bản export. Khi content revision hoặc sanitizer policy thay đổi, tất cả các bản sao liên quan phải được cập nhật hoặc vô hiệu hóa.

Thiết kế cần:

- Gắn content revision và sanitizer policy version vào metadata/cache key.
- Không dùng cache key chỉ theo content ID nếu policy có thể thay đổi.
- Invalidate theo event sau khi sanitized derivative mới được publish.
- Đảm bảo job cũ không ghi đè derivative mới hơn.
- Đặt TTL/quota cho cache và search index; không giữ raw content trong cache công khai.
- Xóa hoặc tái tạo preview/export có chứa nội dung cũ theo chính sách.

Đối với CDN hoặc cache dùng chung, xác định rõ nội dung public hay phụ thuộc quyền/tenant. Không cache sanitized output cá nhân hóa dưới key dùng chung.

## 12. Ví dụ kiến trúc kết hợp

Giả sử một ứng dụng cộng tác cho phép người dùng viết bài với đoạn văn, danh sách, in đậm và liên kết. Một thiết kế có thể:

```text
1. Nhận HTML từ editor, giới hạn byte và kiểm tra quyền sửa bài.
2. Lưu raw revision vào storage hạn chế nếu retention cho phép.
3. Sanitize bằng allowlist HTML policy version 4.
4. Ghi sanitized derivative cùng source revision, library version và timestamp.
5. Chỉ publish khi derivative được tạo thành công.
6. API đọc public chỉ trả sanitized derivative trong DTO riêng.
7. UI render qua rich-text component có chủ đích; plain text field dùng textContent.
8. Khi policy lên version 5, batch job tạo derivative mới từ raw revision.
9. Kiểm tra kết quả, publish theo revision và invalidate cache/index cũ.
10. Xóa raw source theo retention; audit các lần đọc/export raw.
```

Ví dụ pseudo-code:

```ts
async function publishRichContent(actor: Actor, input: unknown) {
  const request = validateRichContentRequest(input);
  const current = await repository.getForEdit(request.contentId);
  await authorize(actor, "content:edit", current);

  const sourceRevision = current.revision + 1;
  const raw = request.html;
  const sanitized = sanitizer.sanitize(raw, {
    policy: "rich-text-v4"
  });

  await repository.saveRevision({
    contentId: current.id,
    revision: sourceRevision,
    rawContent: raw,
    sanitizedHtml: sanitized.html,
    sanitizerPolicyVersion: sanitized.policyVersion,
    sanitizerLibraryVersion: sanitized.libraryVersion,
    status: "published"
  });

  await cache.invalidateContent(current.id);
}
```

Đây là ví dụ khái niệm. Trong production, cần transaction hoặc publish state machine để tránh ghi raw thành công nhưng derivative thất bại, hoặc cache invalidation xảy ra trước khi commit. Kiểm tra optimistic locking/revision để tránh lost update; sanitizer phải có giới hạn kích thước, thời gian, memory và concurrency.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Lưu raw rồi render trực tiếp | XSS vì nội dung chưa qua sanitizer. | Chỉ render sanitized derivative; fail closed nếu sanitizer lỗi. |
| Lưu sanitized nhưng không ghi policy version | Không biết derivative được tạo bởi quy tắc nào hoặc có stale không. | Lưu policy/library version, source revision và timestamp. |
| Chỉ lưu sanitized nhưng sau đó cần áp dụng policy mới | Không thể khôi phục markup đã bị loại bỏ. | Quyết định retention raw theo nhu cầu; lưu raw hạn chế nếu cần tái xử lý. |
| Giữ raw vô thời hạn “phòng khi cần” | Tăng rủi ro rò rỉ và nghĩa vụ bảo vệ dữ liệu. | Mục đích, quyền truy cập và retention rõ ràng. |
| Sanitize mỗi lần đọc không giới hạn | Tốn CPU/latency và có thể gây DoS. | Giới hạn parser, cache versioned hoặc tạo derivative lúc ghi. |
| Sanitize một lần rồi coi an toàn mãi mãi | Policy hoặc thư viện mới có thể làm derivative cũ không còn phù hợp. | Re-sanitize có kiểm soát khi policy/library đổi. |
| Re-sanitize từ sanitized output thay vì raw | Biến đổi mất thông tin tích lũy, không khôi phục nội dung ban đầu. | Dùng raw source revision làm đầu vào khi còn được phép lưu. |
| Cập nhật raw và sanitized không cùng revision | Render nội dung cũ hoặc không khớp với editor. | Revision, transaction và publish state rõ ràng. |
| Cache không gắn policy version | Cache cũ có thể tiếp tục phục vụ sau khi policy siết chặt. | Versioned cache key và invalidate chủ động. |
| Trả raw trong API public cùng sanitized | Client hoặc log có thể vô tình lộ raw. | DTO riêng và quyền đọc raw tách biệt. |
| Dùng sanitized HTML trong JavaScript/URL/SQL | Dữ liệu bị đưa sang sink khác với policy ban đầu. | Xử lý theo context đích bằng API/encoder phù hợp. |
| Dùng regex hoặc sanitizer tự viết | Bỏ sót parser/browser edge case. | Thư viện sanitizer chuyên dụng, cập nhật và test. |

## 14. Kiểm thử và vận hành

### 14.1. Kiểm thử sanitizer và persistence

Với mỗi policy, kiểm thử:

- Markup được phép vẫn giữ được ý nghĩa mong muốn.
- Script, event handler, URL scheme không cho phép, iframe, embedded content và attribute ngoài policy bị loại bỏ.
- HTML malformed được parser/sanitizer xử lý nhất quán; không có bypass khi browser parse lại.
- Kết quả sanitized được lưu cùng source revision và policy/library version.
- Raw field không xuất hiện trong public DTO, log, cache công khai hoặc response không có quyền.
- Sanitizer exception/timeout không dẫn tới lưu hoặc render raw.
- Nội dung cũ có policy version khác được đánh dấu stale và có thể re-sanitize từ raw nếu còn.
- Cập nhật policy invalidates cache và derivative cũ.

### 14.2. Kiểm thử quyền và retention

- Người dùng A không thể đọc raw source của người dùng B hoặc tenant khác.
- Quyền xem sanitized output không tự động cấp quyền sửa/xuất raw.
- Admin access vào raw có audit và mục đích hợp lệ.
- Raw bị xóa theo retention; backup/export/index tuân theo quy trình xóa.
- Public API chỉ trả field đã allowlist.

### 14.3. Theo dõi vận hành

Theo dõi các metric hữu hạn và không chứa input tùy ý:

- Sanitizer duration p50/p95/p99, lỗi, timeout và số byte/node xử lý.
- Số derivative stale theo policy/library version.
- Số job re-sanitize pending/failed và thời gian queue.
- Cache hit/miss và số lần invalidate.
- Số lần fallback sang plain text hoặc không hiển thị nội dung.
- Số truy cập raw source, từ chối quyền và hoạt động export.

Không dùng raw content, user ID hoặc URL tùy ý làm metric label có cardinality cao. Log request ID, content ID theo chính sách, policy version và error code; không ghi nội dung rich text thô.

## 15. Checklist ra quyết định

- [ ] Đã xác định nội dung là plain text, rich text HTML, template hay file markup.
- [ ] Có lý do nghiệp vụ rõ ràng cho việc giữ raw source hoặc xóa raw sau sanitize.
- [ ] Raw content được đánh dấu untrusted và không có đường render trực tiếp.
- [ ] Sanitizer là thư viện chuyên dụng được duy trì với allowlist rõ ràng.
- [ ] Sanitized derivative gắn source revision, policy version, library version và thời điểm tạo.
- [ ] Chiến lược write-time/read-time/hybrid phù hợp với read/write ratio và ngân sách tài nguyên.
- [ ] Sanitizer lỗi hoặc quá giới hạn sẽ fail closed, không fallback sang raw HTML.
- [ ] Raw source có quyền truy cập, mã hóa, audit và retention riêng.
- [ ] Public API và editor API dùng DTO riêng; quyền đọc raw được kiểm tra độc lập.
- [ ] Khi policy/library đổi, có kế hoạch stale detection, re-sanitization, rollout và cache invalidation.
- [ ] Re-sanitize từ raw revision gốc khi còn được lưu; không cố unsanitize hoặc decode entity để phục hồi.
- [ ] Cache/search/export/CDN được cập nhật theo content revision và policy version.
- [ ] Sanitized HTML chỉ dùng ở HTML rich-text sink; các context khác có encoder/API riêng.
- [ ] Có test cho sanitizer output, revision consistency, quyền, retention, failure path và policy upgrade.

## Kết luận

Quyết định lưu raw hay sanitized content phải dựa trên nhu cầu chỉnh sửa, khả năng tái xử lý, hiệu năng, quyền riêng tư và vận hành. Raw source giữ được nội dung ban đầu nhưng phải được bảo vệ như input không tin cậy và không bao giờ render trực tiếp. Sanitized derivative thuận tiện cho render nhưng gắn với policy và phiên bản sanitizer cụ thể; nó có thể stale và thường không thể đảo ngược để khôi phục raw. Với rich text cần chỉnh sửa hoặc re-sanitize, mô hình lưu cả hai theo revision, quyền và retention riêng thường hữu ích. Với nội dung không cần giữ nguồn, chỉ lưu sanitized output có thể giảm phạm vi dữ liệu rủi ro. Dù chọn mô hình nào, chỉ render kết quả đã sanitize qua HTML sink có chủ đích, kiểm tra version khi policy đổi và vẫn áp dụng output encoding phù hợp cho các sink khác.
