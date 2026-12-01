# Log file classification

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **log file classification (phân loại tệp nhật ký)** và vì sao log, dù được tạo cho mục đích vận hành, vẫn có thể chứa dữ liệu cá nhân, bí mật xác thực hoặc thông tin nội bộ nhạy cảm.
- Phân biệt **loại log**, **mức độ sự kiện** như `DEBUG`/`INFO`/`ERROR`, **mức phân loại bảo mật** và **quy tắc lưu giữ**; không dùng chúng thay cho nhau.
- Xác định đơn vị và tiêu chí phân loại từ **trường trong event → dòng/đoạn log → tệp/luồng log → index/kho tập trung → bản xuất và bản sao**.
- Thiết kế quy trình phát hiện dữ liệu nhạy cảm trong log phi cấu trúc, multiline stack trace, JSON, access log, log của dịch vụ ngoài và hệ thống observability.
- Đề xuất logging có kiểm soát: hạn chế thu thập, allowlist trường, redaction tại nguồn, quyền truy cập, nhãn phân loại, phân tách luồng, retention, xóa và bảo vệ bản sao.
- Thực hành kiểm kê, gắn nhãn và sửa thiết kế một pipeline log để bảo đảm dữ liệu nhạy cảm không bị lan truyền ngoài mục đích.

## 1. Log file classification là gì?

**Log file classification** là hoạt động **nhận diện, đánh giá và gắn mức bảo vệ phù hợp** cho các bản ghi nhật ký và những tập/tệp chứa chúng, dựa trên **nội dung, khả năng liên kết tới đối tượng, tác động khi bị lộ/sửa/mất, người nhận, mục đích xử lý và chính sách áp dụng**.

Ví dụ, một dịch vụ xử lý đơn hàng ghi log:

```text
2026-11-30T09:00:00Z INFO  checkout_started request_ref=REQ-A12
2026-11-30T09:00:02Z WARN  payment_retry request_ref=REQ-A12 reason=TIMEOUT
```

Hai dòng trên chủ yếu ghi metadata phục vụ vận hành. Nhưng nếu có lỗi và lập trình viên bổ sung `requestBody`, `Authorization` hoặc thông tin giao hàng nguyên văn vào log, **cùng tệp log đó có thể đột ngột chứa dữ liệu nhạy cảm hơn rất nhiều**. Không thể chỉ nhìn phần mở rộng `.log`, tên service hoặc mức `WARN` để kết luận tệp ít nhạy cảm.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, phân loại log giúp kết nối **data inventory, data map, purpose statement và chính sách classification** với những kiểm soát cụ thể: không thu payload thừa, che dữ liệu, giới hạn quyền truy cập log, retention theo mục đích, xóa đúng phạm vi và bảo vệ log ở collector, archive, backup, test.

> **Nguyên tắc:** Hãy phân loại log dựa trên **thông tin thật sự có thể xuất hiện trong log và hậu quả nếu bị xử lý sai**, chứ không dựa trên nhãn kỹ thuật “debug”, “access” hay “audit”.

### 1.1. Log phi cấu trúc là gì?

**Unstructured log** thường là văn bản tự do, chuỗi mô tả, exception message hoặc stack trace, nơi không có schema đủ chặt để dự đoán mọi thông tin sẽ xuất hiện. Ví dụ:

```text
ERROR Cannot dispatch order: partner rejected payload
java.lang.IllegalStateException: invalid partner response
    at app.shipping.PartnerClient.send(PartnerClient.java:118)
    at app.shipping.DispatchWorker.run(DispatchWorker.java:46)
```

Tệp trên chưa hiện thông tin khách hàng, nhưng nếu exception message bao gồm toàn bộ JSON request, URL có query nhạy cảm hoặc response của nhà cung cấp, thông tin cần phân loại sẽ thay đổi.

Không phải log có định dạng JSON thì tự động an toàn: `message`, `payload`, `details` hay `error` vẫn có thể chứa văn bản tự do. Ngược lại, một log text có quy tắc nghiêm về nội dung vẫn có thể được phân loại và bảo vệ hiệu quả nếu có kiểm chứng.

### 1.2. Tại sao log cần được phân loại riêng?

Log thường **tạo bản sao ngoài đường xử lý nghiệp vụ chính**. Trong cùng một yêu cầu API, dữ liệu có thể đi qua gateway, application logger, tracing agent, message broker, error reporter, log collector và hệ thống tìm kiếm. Người có quyền đọc log không nhất thiết là người được phép đọc thông tin khách hàng trong database.

Hơn nữa, log thường có các đặc điểm làm tăng rủi ro:

- Được thu **tự động và với khối lượng lớn**, kể cả dữ liệu sinh ra khi hệ thống lỗi.
- Có thể chứa **đầu vào do người dùng hoặc bên ngoài kiểm soát**, không tuân theo cấu trúc dự kiến.
- Được nhiều nhóm dùng để điều tra, đôi khi có **quyền truy cập rộng hơn dữ liệu nguồn**.
- Có nhiều **bản sao, vùng lưu trữ, index và bản xuất**; việc xóa ở ứng dụng không xóa log đã ghi.
- Có thể có **retention và cơ chế lưu bất biến** phục vụ an ninh, đối soát hoặc khôi phục.
- Lỗi cấu hình có thể làm **đường log mới** thu raw payload mà không qua review.

Vì vậy, phân loại log không chỉ là gắn nhãn một file một lần. Nó là kiểm soát liên tục cho **schema/event, pipeline và toàn bộ vòng đời**.

## 2. Bốn khái niệm tuyệt đối không nên nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Log type** | Nhật ký ghi hoạt động gì? | Application, access, audit, security, database, system, network |
| **Log severity/level** | Sự kiện kỹ thuật quan trọng đến đâu đối với logger? | `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR` |
| **Data classification label** | Nội dung log cần mức bảo vệ nào theo chính sách? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` (minh họa) |
| **Retention policy** | Log được giữ để làm gì, trong bao lâu và kết thúc thế nào? | Theo mục đích điều tra lỗi, an ninh, audit hoặc nghĩa vụ đã được xác định |

Một dòng `INFO` chứa số điện thoại đầy đủ có thể nhạy cảm hơn dòng `ERROR` chỉ chứa mã lỗi. Ngược lại, một security audit log có thể không có thông tin liên hệ nhưng vẫn rất nhạy cảm vì tiết lộ tài khoản đặc quyền, cấu hình hạ tầng hoặc hoạt động phòng thủ.

### 2.1. Các nhóm log thường gặp

| Loại log | Dữ liệu có thể xuất hiện | Điều cần xem khi phân loại |
|---|---|---|
| Application log | Request reference, nghiệp vụ, exception, trạng thái xử lý | Có serialize object, raw body, email, điện thoại hoặc lỗi chứa dữ liệu nguồn không? |
| Access log | IP, user agent, path, status, timestamp, cookie/header nếu cấu hình | IP và path có thể liên kết người; query string có token hay mã định danh không? |
| Authentication/security log | Tài khoản, lần xác thực, thay đổi quyền, cảnh báo bất thường | Có credential, secret, thông tin hạ tầng hoặc dấu vết nhạy cảm về người dùng không? |
| Audit log | Ai thực hiện hành động gì, lúc nào, trên đối tượng nào | Dùng để chứng minh hoạt động; không tự sao chép toàn bộ dữ liệu bị truy cập |
| Database/query log | SQL, parameters, lỗi truy vấn, slow query | Bind parameter có giá trị cá nhân hoặc secret; query text có thông tin nội bộ không? |
| API gateway/proxy log | Method, URL, headers, response, đôi khi body | Logging middleware có tự động ghi dữ liệu vượt nhu cầu không? |
| Tracing/APM | Trace ID, span, tags, baggage, exception, request attributes | Custom tags/baggage có chứa user ID, token, raw request không? |
| Container/system log | stdout/stderr, process output, đường dẫn, hostname | Có chứa output của service với dữ liệu nhạy cảm hoặc khóa cấu hình không? |
| ETL/batch/export log | Job ID, số dòng, file path, lỗi từng bản ghi | Lỗi parse có in nguyên dòng CSV, đường dẫn hoặc nội dung file không? |
| Log của vendor/SDK | Telemetry hoặc error reporting do thư viện phát sinh | SDK tự thu trường nào; dữ liệu được gửi tới bên nào và lưu ở đâu? |

Một hệ thống có thể gọi nhóm nhật ký là “audit”, nhưng **tên nhóm không bảo đảm tính đầy đủ, chống sửa đổi hoặc hợp lệ**. Phải xem thiết kế, phạm vi thu thập và kiểm chứng thực tế.

## 3. Những loại thông tin nhạy cảm có thể lọt vào log

### 3.1. Dữ liệu cá nhân trực tiếp và gián tiếp

Log có thể chứa tên, điện thoại, email, địa chỉ, mã tài khoản, IP, cookie ID, session ID, location, đường dẫn hoặc mốc thời gian chi tiết. Những giá trị này có thể là **personal data** khi liên quan tới người có thể nhận diện trực tiếp hoặc qua liên kết hợp lý với nguồn khác.

Ví dụ, `order_ref=ORDER-7F2` có thể chỉ là mã kỹ thuật nhưng vẫn cần đánh giá nếu có bảng ánh xạ tới khách hàng. Xóa tên khỏi log không tự bảo đảm log không còn dữ liệu cá nhân.

### 3.2. Bí mật xác thực và thông tin truy cập

Các dữ liệu sau cần đặc biệt chú ý vì có thể tạo rủi ro trực tiếp khi lộ:

- `Authorization` header, bearer token, access/refresh token, API key.
- Session cookie, one-time code, password, khóa riêng và chuỗi kết nối có credential.
- Signed URL hoặc đường dẫn tải chứa token có thời hạn.
- Dữ liệu có khả năng dùng để giả mạo phiên hoặc khôi phục quyền truy cập.
- Config dump, environment variables hoặc exception hiển thị secret.

**Không cố lưu secret rồi dựa hoàn toàn vào việc mã hóa log.** Cách ưu tiên là không đưa secret vào log từ đầu; đồng thời vẫn cần cơ chế bảo vệ và xử lý sự cố khi secret lộ.

### 3.3. Dữ liệu thanh toán, tài chính và giao dịch

Những bản ghi như nội dung hóa đơn, phương thức thanh toán, số tài khoản, số tiền hoặc thông tin giao dịch có thể phục vụ điều tra, nhưng mức rủi ro phụ thuộc **loại dữ liệu, phạm vi và yêu cầu chuyên ngành**. Log không phải nơi mặc định sao chép dữ liệu thẻ hoặc payload thanh toán. Nếu có hệ thống thanh toán, cần đánh giá yêu cầu chuyên biệt và quy định áp dụng trước khi quyết định trường được phép ghi.

### 3.4. Dữ liệu kinh doanh và nội bộ

Một log có thể không chứa personal data nhưng vẫn nhạy cảm: tên tài khoản đặc quyền, sơ đồ hệ thống, khóa định danh khách hàng doanh nghiệp, cấu hình firewall, URL quản trị, chiến lược giá hoặc chi tiết quy trình phát hiện gian lận.

**Data classification không chỉ dành cho thông tin cá nhân.** Với security log, tiết lộ topology, chính sách quyền hoặc cơ chế phát hiện có thể làm gia tăng nguy cơ tấn công.

### 3.5. Nội dung do người dùng và bên thứ ba đưa vào

Các trường `message`, `comment`, `search_query`, `notes`, HTTP path, query hoặc error response có thể chứa dữ liệu không dự đoán trước, kể cả chuỗi do đối tượng không đáng tin cậy cố tình chèn.

Ví dụ, một trường ghi chú giao hàng có thể chứa nội dung về tình trạng sức khỏe hoặc hoàn cảnh cá nhân, dù schema chỉ đặt tên `delivery_note`. Nếu logger ghi nguyên input, log sẽ chứa dữ liệu này.

Do đó, **kiểm tra tên trường, regex hoặc danh sách từ khóa là chưa đủ**. Cần kết hợp contract, kiểm tra luồng phát dữ liệu, phát hiện mẫu an toàn và rà soát bối cảnh.

## 4. Xác định đơn vị phân loại: field, event, file hay toàn bộ kho?

Log có nhiều cấp chứa dữ liệu và khả năng truy cập khác nhau. Cấp phù hợp tùy quyết định quản trị cần thực hiện.

| Cấp | Ví dụ | Ưu điểm và giới hạn |
|---|---|---|
| **Field/attribute** | `request_ref`, `error_code`, `client_ip`, `exception_message` | Hữu ích để thiết kế allowlist/redaction nhưng khó bao phủ văn bản tự do |
| **Event hoặc record** | Một event `payment_failed` | Gắn nhãn theo loại sự kiện và ngữ cảnh; cần xử lý khi payload thay đổi |
| **Log stream/source** | `checkout-api-prod`, `gateway-access` | Quản lý quyền/route theo nguồn; có thể trộn nhiều loại event |
| **File / object / partition** | `checkout-2026-11-30.log`, object lưu archive | Hỗ trợ ACL và retention; phải xét event nhạy cảm nhất có thể có trong container |
| **Index / dataset / tenant** | Index tập trung cho nhiều service | Dễ áp policy theo dataset; nguy cơ trộn dữ liệu nhiều mức và nhiều owner |
| **Export / dashboard / backup** | CSV tải từ search, snapshot log | Là tài sản mới có quyền và vòng đời riêng, cần đánh giá lại |

### 4.1. Quy tắc cho vùng lưu trộn mức

Giả sử index chứa hàng triệu event metadata bình thường nhưng có một luồng lỗi ghi raw token hoặc thông tin cá nhân. Nếu **không phân tách** được event, index cần được quản lý theo **mức bảo vệ đủ cho dữ liệu nhạy cảm nhất có thể hiện diện**, trong khi nhóm vận hành sửa nguyên nhân và xử lý dữ liệu đã ghi.

Phân tách stream theo loại dữ liệu/nhãn có thể giúp áp quyền và retention chi tiết hơn, nhưng chỉ đáng tin khi routing và redaction được kiểm thử. Đừng hạ nhãn cả index vì “99% dòng không nhạy cảm”.

### 4.2. Nhãn không tự lan truyền qua mọi bản sao

Dữ liệu từ ứng dụng có thể chuyển thành JSON, multiline message, tệp nén, object archive hoặc CSV export. Label cấp source cần được ánh xạ tới các nơi nhận; khi dữ liệu được **kết hợp**, phạm vi nhạy cảm có thể tăng.

Đối với bản sao không hỗ trợ metadata nhãn, áp chính sách ở cấp bucket, quyền, thư mục, index hoặc hệ thống; ghi rõ mapping để tránh mất kiểm soát trong quá trình chuyển định dạng.

## 5. Tiêu chí phân loại log

Một phương pháp phân loại tốt cần xét **tác động** chứ không chỉ khớp dữ liệu.

1. **Loại dữ liệu có thể xuất hiện:** định danh, liên hệ, behavioral data, giao dịch, secret, topology, thông tin điều tra bảo mật.
2. **Khả năng liên kết:** event có user ID, session ID, IP, trace ID hoặc mã đơn nối được tới cá nhân không?
3. **Độ nhạy do kết hợp:** một chuỗi URL, timestamp, request reference và nghiệp vụ có cho thấy hành vi hoặc thông tin riêng tư không?
4. **Tác động nếu bị đọc trái phép:** có tạo nguy cơ đối với người dùng, quyền truy cập, gian lận, hệ thống hoặc bí mật kinh doanh không?
5. **Tác động nếu bị sửa/hủy:** log có cần bảo toàn tính toàn vẹn cho audit hoặc điều tra sự cố không?
6. **Người nhận và quyền đọc:** nhóm kỹ thuật, nhân viên hỗ trợ, nhà cung cấp APM, đối tác và người có quyền export là ai?
7. **Mục đích và thời gian tồn tại:** cần giữ bao lâu để điều tra, vận hành, audit, phát hiện an ninh hoặc nghĩa vụ cụ thể?
8. **Phạm vi bản sao:** stream, index, file archive, backup, máy cá nhân hoặc môi trường test nào nhận dữ liệu?
9. **Độ tin cậy của nguồn:** schema được kiểm soát hay free text/stack trace phụ thuộc đầu vào bên ngoài?
10. **Chính sách pháp lý và hợp đồng:** có yêu cầu đặc thù về dữ liệu, thời hạn, truy cập hoặc tính toàn vẹn không?

Đối với log nhạy cảm, **tính toàn vẹn** có thể quan trọng không kém tính bí mật: một audit log bị sửa có thể khiến điều tra gian lận sai lệch. Phân loại nên ghi các yêu cầu bảo vệ liên quan, không chỉ “ai được xem”.

## 6. Ma trận mức phân loại minh họa

Mỗi tổ chức có thể dùng nhãn và quy tắc khác nhau. Bảng dưới đây là **mô hình học tập**, không phải danh mục mức pháp lý bắt buộc.

| Nhãn minh họa | Trường hợp log có thể phù hợp sau đánh giá | Hướng kiểm soát |
|---|---|---|
| `PUBLIC` | Log hoặc thống kê đã được phê duyệt công bố, không tiết lộ thông tin cần hạn chế | Kiểm tra kỹ dữ liệu kết hợp và khả năng nhận diện trước khi công bố |
| `INTERNAL` | Metadata kỹ thuật ít nhạy cảm, không có credential và không bộc lộ dữ liệu cá nhân ngoài nhu cầu phù hợp | Quyền nội bộ theo công việc, kiểm soát xuất, retention đã phê duyệt |
| `CONFIDENTIAL` | Log có định danh có thể liên kết, thông tin nghiệp vụ nhạy cảm, security activity hoặc topology đáng bảo vệ | Quyền hạn chế, mã hóa phù hợp, tìm kiếm/xuất có kiểm soát, ghi nhận truy cập |
| `RESTRICTED` | Log chứa bí mật truy cập hoặc dữ liệu cá nhân rất nhạy cảm do lỗi; hoặc log cần bảo vệ nghiêm ngặt theo chính sách | Ưu tiên ngăn ghi và khắc phục dữ liệu đã ghi; cô lập phạm vi, quyền chặt, kiểm tra sự cố và vòng đời |

**Quan trọng:** Mức `RESTRICTED` không phải giấy phép để tiếp tục lưu token trong log. Khi phát hiện secret bị ghi, cần **ngăn phát sinh, đánh giá mức phơi lộ và xử lý/thu hồi hoặc luân chuyển secret phù hợp**, đồng thời giải quyết các bản log tồn đọng theo quy trình.

Một log `INFO` chỉ có request reference vẫn có thể được gắn `CONFIDENTIAL` nếu mã tham chiếu liên kết được với cá nhân hoặc hoạt động nội bộ nhạy cảm. Không có quy tắc “mọi access log đều INTERNAL” dùng được cho mọi hệ thống.

### 6.1. Tác động bảo mật khác nhau theo nơi lưu

Một event giống hệt có thể có rủi ro khác khi ở:

- Hệ thống ứng dụng với quyền giới hạn.
- Search index mà nhiều nhóm cùng truy cập.
- Bản CSV tải về thiết bị cá nhân.
- Kho lưu của vendor quan sát bên ngoài.
- Snapshot archive tồn tại lâu hơn nhu cầu.
- Bản log staging được tạo từ dữ liệu production.

Nhãn của dữ liệu vẫn cần theo nội dung; kiểm soát bổ sung phải xét **môi trường, bên nhận và khả năng tạo bản sao**.

## 7. Quy trình kiểm kê và phân loại log thực tế

### Bước 1 — Xác định mục đích ghi log

Tách những mục đích: điều tra lỗi, độ tin cậy hệ thống, an ninh, audit, đối soát nghiệp vụ, phân tích sản phẩm. Với mỗi mục đích, xác định **câu hỏi thật sự cần trả lời**.

Ví dụ, để tìm nguyên nhân giao hàng lỗi, có thể chỉ cần `request_ref`, `partner_code`, `error_code`, thời điểm và số lần retry; không cần tên, điện thoại, địa chỉ hoặc toàn bộ payload.

**Purpose statement** giúp đặt giới hạn: nếu không có lý do cụ thể cho một trường, ưu tiên không ghi trường đó.

### Bước 2 — Kiểm kê nguồn và đường đi

Bắt đầu từ ứng dụng nhưng không dừng ở file `app.log`. Ghi nhận:

- Logger trong service, exception handler, middleware và SDK.
- Access log của gateway, reverse proxy, load balancer và web server.
- stdout/stderr của container và nơi nền tảng thu log tự động.
- Database slow query, audit query, ETL và các job export.
- Tracing/APM, error-reporting SDK, log forwarding agent và SIEM.
- Message broker, retry/dead-letter queue nếu payload lỗi được log lại.
- Search index, object storage, archive, snapshot, backup và bản restore.
- Bản export phục vụ điều tra, email đính kèm, ticket hỗ trợ và thiết bị quản trị.
- Môi trường staging/test và các nhà cung cấp bên ngoài.

Liên kết **asset ID, flow ID, owner, data category, purpose ID và retention rule**. Đối với nơi chưa rõ có chứa payload hay không, ghi `needs_review` và giao người xác minh.

### Bước 3 — Khám phá schema và nội dung an toàn

Thu metadata, contract và cấu hình trước khi xem nội dung thật. Có thể kiểm tra:

- Source code chỗ gọi logger, interceptor, HTTP logging middleware.
- Logging config, tracing attributes, access log format và cài đặt SDK.
- Schema cho log JSON, mô tả các event phổ biến và ngoại lệ.
- Lịch sử thay đổi các phiên bản làm tăng độ chi tiết log.
- Metadata index, kích thước, retention, quyền và vị trí lưu.

Nếu cần lấy mẫu nội dung, phải giới hạn quyền, số lượng, nơi xem và mục đích. Tránh **copy raw log nhạy cảm vào spreadsheet, ticket, chat hoặc công cụ ngoài**. Mẫu dùng cho đào tạo phải là dữ liệu giả định/sanitized.

### Bước 4 — Nhận diện dữ liệu nhạy cảm

Kết hợp nhiều phương pháp:

- **Allowlist/denylist theo contract:** những trường nào được log, những trường nào cấm.
- **Phân tích luồng dữ liệu:** xem một object nhạy cảm được serialize tại đâu.
- **Phát hiện mẫu:** nhận dạng loại dữ liệu như email, token hoặc thông tin liên hệ bằng quy tắc thích hợp.
- **Kiểm tra ngữ nghĩa:** đọc tên event và ngữ cảnh đối với các trường văn bản tự do.
- **Xác minh bởi owner:** phân biệt false positive/false negative và đánh giá khả năng liên kết.

Không dựa độc nhất vào regex. Token có thể có nhiều định dạng; dữ liệu riêng tư có thể nằm trong câu văn không khớp mẫu. Ngược lại, một chuỗi giống email trong dữ liệu test không chắc là thông tin người thật nhưng vẫn có thể cần xử lý theo chính sách môi trường.

### Bước 5 — Gắn nhãn và yêu cầu kiểm soát

Xác định nhãn theo chính sách đã được phê duyệt tại cấp trường/event và kế thừa phù hợp sang file, stream, index, export/backup. Nếu log trộn dữ liệu, phải áp mức bảo vệ tương ứng hoặc phân tách có kiểm chứng.

Cùng lúc ghi yêu cầu: ai được đọc, ai được export, retention, độ toàn vẹn cần thiết, nơi lưu, bảo vệ khi truyền/lưu, khả năng tìm kiếm dữ liệu liên quan cá nhân và đường xử lý xóa.

### Bước 6 — Xử lý nguyên nhân và kiểm chứng

Đối với một event ghi thừa dữ liệu:

1. Loại bỏ dữ liệu không cần ngay **tại nơi phát event**.
2. Dùng field allowlist, DTO an toàn hoặc error code chuẩn hóa.
3. Kiểm tra đường bình thường, exception, timeout, retry và thư viện ngoài.
4. Cập nhật chính sách cho collector/index và các bản sao liên quan.
5. Đánh giá log lịch sử đã ghi theo quy trình xử lý sự cố và retention được phê duyệt.
6. Kiểm chứng trên môi trường và phiên bản có tính đại diện; lưu bằng chứng không chứa dữ liệu thô.

### Bước 7 — Duy trì sau mỗi thay đổi

Các thay đổi cần kích hoạt review: thêm logger, bật debug, nâng SDK, thêm HTTP interceptor, đổi log format, thêm field API, tích hợp vendor, tăng retention, tạo archive hoặc thay quyền đọc.

Một lớp lọc đạt kiểm thử hôm nay **không bảo đảm** rằng một thư viện mới ngày mai không ghi raw request. Cần phát hiện drift và bổ sung kiểm thử hồi quy.

## 8. Ví dụ: phân loại một bộ log giả định

Các giá trị bên dưới đều **được tạo để học**, không phải log của người dùng thật. Tên trường và mã chỉ minh họa.

```text
L1  INFO  checkout_started request_ref=REQ-001 app_version=2.5
L2  WARN  partner_timeout request_ref=REQ-001 carrier_code=CARRIER_A
L3  ERROR dispatch_failed phone=0900000000 address="Dia chi gia lap"
L4  ERROR request_rejected auth_header="Bearer TEST-DO-NOT-USE"
L5  INFO  admin_role_changed actor_ref=ADMIN-TEST-2 role=export_manager
L6  DEBUG failed_validation body={"note":"Thong tin rieng tu mau","order":"ORD-TEST"}
```

| Dòng | Dữ liệu có thể xuất hiện | Đánh giá ban đầu và hành động |
|---|---|---|
| **L1** | Request reference và phiên bản | Có thể là metadata vận hành; kiểm tra `request_ref` có liên kết tới người không |
| **L2** | Request reference, mã đối tác, timeout | Đủ ích cho điều tra lỗi; xem quyền và khả năng liên kết |
| **L3** | Thông tin liên hệ và địa chỉ | Không nên ghi nếu không cần; loại raw field, xử lý log đã ghi và phân loại tương ứng |
| **L4** | Header xác thực giả lập | Trường hợp nghiêm trọng trong thực tế: không ghi token, đánh giá khả năng cần thu hồi/luân chuyển |
| **L5** | Sự kiện thay đổi quyền quản trị | Cần bảo vệ cả tính bí mật và toàn vẹn; có thể cần audit chuyên biệt |
| **L6** | Body tự do chứa ghi chú và mã đơn | Không log raw body; trường tự do có rủi ro nhận thông tin chưa dự đoán |

Một điểm quan trọng là L3 và L4 không nên được “chấp nhận” chỉ bằng cách chuyển file từ `INTERNAL` sang `RESTRICTED`. **Gắn nhãn để kiểm soát phần dữ liệu đã có, đồng thời phải sửa thiết kế không cần thiết ở nguồn**.

### 8.1. JSON vẫn có trường không cấu trúc

Ví dụ một event:

```json
{
  "timestamp": "2026-11-30T09:02:00Z",
  "level": "ERROR",
  "service": "shipping-service",
  "request_ref": "REQ-001",
  "message": "partner rejected request",
  "exception_detail": "Rejected payload: {recipient_phone: ...}"
}
```

Phần `exception_detail` có thể do thư viện bên ngoài tạo; dù JSON có schema, trường này vẫn **chứa nội dung khó dự đoán**. Chỉ dựa vào việc event thuộc `ERROR` hoặc dữ liệu “đã có schema” sẽ không bảo vệ đúng.

### 8.2. Minh họa trước và sau khi sửa logging

**Trước (tránh sử dụng):**

```java
// Ví dụ lỗi: log toàn bộ request, có thể chứa dữ liệu cá nhân.
log.error("Dispatch failed. payload={}", shippingRequest);
```

**Sau (mẫu tham khảo):**

```java
// Mã tham chiếu phải được cấp quyền, kiểm soát và không tự chứa secret.
log.warn(
    "Dispatch failed requestRef={} carrier={} errorCode={}",
    requestRef,
    approvedCarrierCode,
    safeErrorCode
);
```

Đoạn sau vẫn cần xem `requestRef` có thể liên kết tới cá nhân hay không, `approvedCarrierCode` có thuộc thông tin nội bộ cần hạn chế không và `safeErrorCode` có phải danh mục mã đã kiểm soát thay vì một message bất kỳ. Nó chỉ minh họa **thu hẹp payload**, không phải hệ thống phân quyền hoặc redaction hoàn chỉnh.

Với các lỗi cần chẩn đoán sâu, có thể ghi **mã tương quan, loại lỗi, số lần retry, thời điểm và những chỉ số kỹ thuật cần thiết**, sau đó truy xuất dữ liệu nguồn qua quy trình đã kiểm soát khi thật sự cần; không mở lại raw payload cho tất cả log.

## 9. Thiết kế metadata và chính sách cho log

Một bản ghi inventory/classification giúp nối log với những thành phần khác trong quản trị dữ liệu. Nó nên có owner, nguồn, mục đích, danh mục dữ liệu, nhãn, nơi nhận, retention, đường xóa và trạng thái xác minh.

### 9.1. Metadata YAML minh họa

```yaml
asset_id: logs.shipping.application
asset_type: log_dataset
environment: production
source_service: shipping-service
log_types:
  - application
  - operational_error

purpose_ids:
  - P-SHIPPING-RELIABILITY
business_owner: logistics-operations
technical_owner: platform-sre

allowed_fields:
  - timestamp
  - service
  - request_ref
  - event_name
  - safe_error_code
  - retry_count
prohibited_raw_fields:
  - authorization_header
  - session_cookie
  - recipient_phone
  - delivery_address
  - request_body
  - free_text_note

data_categories:
  - linkable_identifier
  - operational_metadata
classification: CONFIDENTIAL
classification_policy: organization-data-policy-v1

sources:
  - shipping-app-logger
downstream_assets:
  - log.collector
  - log.search_index
  - log.archive

access_policy: incident-operations-read-policy
retention_rule: shipping-operational-log-policy
deletion_workflow: log-lifecycle-and-exception-review
integrity_control_reference: log-integrity-policy

verification_state: pending_technical_review
last_reviewed_at: "2026-11-30"
review_triggers:
  - logging_schema_change
  - added_log_consumer
  - debug_mode_change
  - new_vendor
  - retention_change
```

Đây là **mô hình metadata giả định**, không phải cấu hình collector tự chạy. Nhãn `CONFIDENTIAL` và danh sách trường chỉ minh họa cho một chính sách nội bộ. `pending_technical_review` cho biết chưa được phép tuyên bố toàn bộ đường log đã tuân thủ.

### 9.2. Metadata cần lưu cho từng luồng log

| Thuộc tính | Mục đích |
|---|---|
| `asset_id`, `flow_id` | Liên kết stream/index/export với inventory và data map |
| `source`, `destination` | Xác định logger, agent, collector, index, vendor và bản sao |
| `purpose_id` | Cơ sở nghiệp vụ của việc ghi và truy cập log |
| `schema_version` | Phân biệt event contract trước/sau thay đổi |
| `data_categories`, `classification` | Nhận diện thông tin có thể xuất hiện và yêu cầu bảo vệ |
| `access_scope` | Vai trò hoặc hệ thống được đọc/tìm kiếm/xuất |
| `retention_trigger`, `retention_rule` | Mốc bắt đầu tính hạn và thời gian giữ theo chính sách |
| `deletion_path`, `exceptions` | Nơi xóa/hết hạn, ngoại lệ giữ và quy trình phục hồi |
| `evidence`, `last_verified_at` | Nguồn kiểm chứng và lần đánh giá gần nhất |
| `owner`, `open_findings` | Trách nhiệm đối với sai lệch chưa xử lý |

**Không lưu dữ liệu khách hàng thật trong hồ sơ classification** chỉ để chứng minh log đã được nhận diện. Trường mẫu nên được mô tả bằng tên, loại dữ liệu, nhãn và bằng chứng truy xuất có quyền.

## 10. Phân luồng, redaction và quyền truy cập

### 10.1. Ưu tiên giảm dữ liệu tại nơi phát sinh

Quy tắc hiệu quả nhất thường là **không đưa dữ liệu thừa vào log**, thay vì lưu nguyên rồi cố xóa mọi bản sao về sau.

- Dùng **allowlist sự kiện và trường** được phép.
- Tránh `toString()` của object khách hàng hoặc serialize body request/response.
- Tách `error_code` kiểm soát khỏi exception message hoặc text tùy ý.
- Không log password, token, header xác thực, session cookie, signed URL hay khóa.
- Nếu cần định danh liên kết sự cố, dùng request reference với phạm vi quyền thích hợp và hạn chế bảng ánh xạ.
- Giảm trường/độ chính xác thời gian, vị trí và nội dung khi mục đích cho phép.
- Kiểm soát cả log do middleware, gateway, tracing agent và vendor SDK phát sinh.

Redaction ở collector có thể là lớp phòng vệ bổ sung, nhưng **dữ liệu đã được truyền qua mạng và có thể bị ghi ở bước trước đó**. Vì vậy cần xử lý càng sớm càng tốt và bảo vệ pipeline trung gian.

### 10.2. Không nên dựa độc nhất vào regex redaction

Một filter thay mọi số điện thoại khớp mẫu có thể bỏ sót số có dấu cách, định dạng quốc tế, encoded values hoặc dữ liệu riêng tư trong câu văn. Nó cũng có thể che nhầm các mã kỹ thuật vô hại.

Hướng thiết kế tốt hơn là kết hợp **structured logging bằng schema hạn chế**, **không gửi field thừa**, **redaction tại nguồn** và **kiểm thử trên luồng thực tế**. Với free text không kiểm soát được, cân nhắc không log nội dung mà chỉ log mã lỗi, trạng thái và mã tham chiếu.

### 10.3. Tách log theo nhu cầu và mức nhạy cảm

Thay vì gom toàn bộ log vào một index có quyền đọc rộng, có thể phân tách:

- Operational metrics/log ít dữ liệu cho đội vận hành.
- Security event/audit log có tính toàn vẹn và phân quyền chuyên biệt.
- Log điều tra nhạy cảm được giới hạn truy cập, chỉ tồn tại khi có nhu cầu hợp lệ.
- Dashboard số liệu tổng hợp không cung cấp raw event cho người chỉ cần theo dõi xu hướng.

Phân tách phải có **routing và test đúng**. Một luồng bị gắn nhãn sai hoặc route sai index có thể làm mất lợi ích của thiết kế.

### 10.4. Mã hóa và tính toàn vẹn là lớp bổ sung

Mã hóa khi truyền và lưu, quản lý khóa, quyền theo vai trò và ghi nhận thao tác truy cập giúp bảo vệ log **đã được phép giữ**. Security/audit log còn có thể cần khả năng phát hiện sửa đổi, đồng bộ thời gian, bảo toàn nguồn gốc và lưu trữ phù hợp quy định.

Tuy nhiên, **mã hóa không hợp thức hóa dữ liệu không cần ghi**, và “immutable log” không tự miễn trừ yêu cầu đánh giá retention hay xử lý dữ liệu cá nhân. Cần thiết kế đồng thời các nghĩa vụ và ngoại lệ.

## 11. Data map cho pipeline log

Một pipeline có thể tồn tại nhiều nơi dữ liệu bị sao chép:

```mermaid
flowchart TD
    A[Ứng dụng / Gateway] -->|Log đã giảm dữ liệu| G[Forwarder / Agent]
    G -->|Log stream| C[Collector]
    C --> P[Parser / Redaction bổ sung]
    P --> I[(Search Index)]
    P --> O[(Archive Object Storage)]
    I --> D[Dashboard / Truy vấn theo quyền]
    I --> E[Export phục vụ điều tra]
    O --> B[(Backup / Snapshot)]
    C --> V[Vendor observability nếu được phê duyệt]
    A --> T[Log ở Staging/Test theo chính sách]
```

Trong thực tế, agent có thể buffer cục bộ, collector có dead-letter queue, index có replica và export có thể được gửi qua email hoặc ticket. **Cần kiểm kê cả những bản tạm** nếu chúng có thể giữ dữ liệu hoặc tạo luồng truy cập mới.

### 11.1. Mỗi điểm lưu có thể cần chính sách riêng

| Điểm lưu | Rủi ro | Câu hỏi quản trị |
|---|---|---|
| File trên host/container | File rotation tạo bản cũ; stdout được nền tảng gom thêm | Ai đọc, giữ bao lâu và file rotation xử lý thế nào? |
| Log forwarder/buffer | Retry làm lưu payload trên ổ đĩa | Buffer có mã hóa/giới hạn quyền/TTL không? |
| Collector/parser | Có bản gốc trước redaction và bản đã xử lý | Bản gốc có bị ghi vào log của collector không? |
| Search index | Trộn nhiều nguồn/nhãn; query và export dễ mở rộng | Có tách tenant/stream, ACL và retention chính xác không? |
| Archive/backup | Bản cũ có dữ liệu đã hết hạn tại index | Bao lâu, ai restore, xử lý yêu cầu xóa sau khôi phục? |
| APM/vendor | Dữ liệu được chuyển ra ngoài tổ chức | Điều kiện chia sẻ, trường SDK tự thu, thời gian lưu, đầu mối xác nhận? |
| Dashboard/export | CSV hoặc kết quả tìm kiếm bị tải, gửi cho nhóm khác | Có masking, quyền export và thời hạn tệp không? |
| Staging/test | Có thể in dữ liệu production do copy hoặc lỗi test | Ưu tiên dữ liệu tổng hợp, quản lý ngoại lệ và quyền theo môi trường? |

**Một yêu cầu xóa ở database nghiệp vụ không tự xóa access log**, và một policy lifecycle ở search index không tự xóa bản export hoặc archive. Quản lý log cần tham chiếu data inventory/lineage và bằng chứng xử lý từng nơi.

## 12. Retention, xóa và xử lý ngoại lệ cho log

### 12.1. Retention phải gắn với mục đích

Operational debug log, access log, security audit log và dữ liệu điều tra có thể cần thời gian giữ khác nhau. Không nên đặt một số ngày duy nhất cho mọi log chỉ vì tiện cấu hình. Quyết định phải tính đến:

1. Mục đích điều tra, độ ổn định, audit/an ninh hoặc nghĩa vụ áp dụng.
2. Loại dữ liệu và mức nhạy cảm thực tế có thể xuất hiện.
3. Nhu cầu truy xuất trong khoảng thời gian hữu ích.
4. Chi phí và rủi ro của việc giữ dài hơn.
5. Backup, archive, export, index replica và nơi vendor lưu.
6. Sự kiện kích hoạt retention và khả năng xác minh lifecycle.

Không có “thời hạn pháp lý chung” áp dụng cho mọi log. Một số hồ sơ có thể phải giữ theo nghĩa vụ cụ thể; một số nội dung thừa không nên thu thập ngay từ đầu.

### 12.2. Log có thể cần bảo vệ tính toàn vẹn

Audit/security log có thể cần bất biến hoặc kiểm soát sửa đổi để phục vụ điều tra. Đây là **yêu cầu thiết kế hợp lệ trong ngữ cảnh thích hợp**, nhưng phải được cân bằng với nguyên tắc thu thập tối thiểu, quyền, retention và xử lý yêu cầu dữ liệu theo chính sách/luật áp dụng.

Đừng thiết kế audit log bằng cách ghi toàn bộ nội dung trước và sau khi thay đổi của hồ sơ cá nhân nếu chỉ cần **actor, action, object reference, thời điểm và kết quả**. Bản thân object reference cũng có thể liên kết tới cá nhân và phải được bảo vệ.

### 12.3. Khi đến hạn hoặc phát sinh yêu cầu hợp lệ

Quy trình điển hình:

1. Xác minh tài sản, phạm vi yêu cầu, mục đích và nghĩa vụ/ngoại lệ cần giữ.
2. Tra inventory và data map để xác định index, archive, export, vendor, backup và các bản sao.
3. Xác định cơ chế xử lý từng nơi: hết hạn index, xóa object, thu hồi link, kiểm soát cache, thông báo bên nhận hoặc ngoại lệ.
4. Thực hiện và kiểm tra kết quả, retry lỗi, ghi nhận phần chưa xử lý.
5. Khi phục hồi từ backup cũ, áp dụng lại các quy tắc hết hạn hoặc yêu cầu xóa cần thiết trước khi dữ liệu khôi phục được đưa vào sử dụng.
6. Lưu bằng chứng tối thiểu: asset ID, phạm vi, thời điểm, kết quả, owner và ngoại lệ.

Đối với log bất biến/backup, có thể không khả thi hoặc không được phép xóa từng event ngay. Khi đó phải ghi **lý do, phạm vi, quyền hạn chế, thời hạn và cơ chế bảo vệ/khôi phục**; không hứa đã xóa sạch mọi nơi khi chưa có bằng chứng.

### 12.4. Log cũng là dữ liệu cần retention riêng

Trường hợp job xóa log ghi quá nhiều chi tiết về người yêu cầu có thể tạo **bản sao nhạy cảm mới**. Bằng chứng xử lý nên dùng mã yêu cầu được kiểm soát, trạng thái và metadata cần thiết, tránh lặp lại số điện thoại hoặc nội dung giao dịch.

## 13. Khi phát hiện log đã chứa dữ liệu nhạy cảm

Lỗi log có thể xảy ra khi debug tạm, bật HTTP body logging, nâng SDK, thêm exception formatter hoặc viết `log.error("{}", request)`. Cần coi đây là một finding cần xác minh và xử lý theo tác động, không tự kết luận đã có hành vi truy cập trái phép.

### 13.1. Quy trình phản ứng

```mermaid
flowchart TD
    D[Phát hiện dữ liệu nhạy cảm trong log] --> S[Ngăn tiếp tục ghi / giảm thu ở nguồn]
    S --> I[Kiểm kê collector, index, archive, vendor, export]
    I --> A[Đánh giá nội dung, quyền, thời điểm và phạm vi]
    A --> C{Có secret hoặc nguy cơ phơi lộ?}
    C -->|Có| R[Thực hiện biện pháp ứng cứu phù hợp]
    C -->|Không/Chưa rõ| V[Xác minh tác động và nghĩa vụ liên quan]
    R --> V
    V --> L[Xử lý log đã ghi theo chính sách và ngoại lệ]
    L --> T[Test đường thường, lỗi, retry và downstream]
    T --> F[Đóng finding có bằng chứng và owner]
```

Nếu phát hiện token hoặc thông tin xác thực thật, cần cân nhắc ngay biện pháp **thu hồi/luân chuyển**, điều tra khả năng bị truy cập và bảo vệ hệ thống liên quan theo quy trình sự cố. Không dán lại token đó vào ticket, chat hay bằng chứng điều tra.

Nếu phát hiện dữ liệu cá nhân, nhóm chịu trách nhiệm cần xem xét **phạm vi dữ liệu, quyền truy cập, có bị tiết lộ hay không, nghĩa vụ thông báo/báo cáo theo quy định áp dụng**, rồi quyết định biện pháp xử lý. Việc có một bản log nhạy cảm **không tự chứng minh sự cố rò rỉ ra bên ngoài**, nhưng cũng không được bỏ qua.

### 13.2. Sửa logger không tự sửa lịch sử

Một thay đổi code ngăn `requestBody` đi vào log kể từ hôm nay, nhưng log quá khứ có thể còn trong index, archive, replica, backup hoặc hệ thống vendor. Cần có bước riêng để rà soát và xử lý các bản đã lưu theo quyền và chính sách được phê duyệt.

**Bằng chứng phù hợp:** phiên bản code/config đã sửa, contract test, kết quả rà soát các index liên quan, quyết định xử lý lịch sử và trạng thái xác minh của owner. Tránh xuất toàn bộ raw log làm “bằng chứng”.

## 14. Phân công trách nhiệm và kiểm chứng

Một chương trình phân loại log cần phối hợp nhiều vai trò:

| Vai trò | Trách nhiệm mẫu | Bằng chứng |
|---|---|---|
| Product/Business Owner | Xác định mục đích nghiệp vụ và trường thực sự cần | Purpose statement, field-to-purpose mapping |
| Engineering Owner | Kiểm soát logger và event schema, hạn chế payload | Code review, schema diff, contract/log tests |
| SRE/Platform | Quản trị agent, collector, index, archive, backup và retention | Config, IAM, lifecycle jobs, restore test |
| Security | Xây tiêu chí nhãn, đánh giá tác động, log an ninh và finding | Classification policy, security review, quyền/trạng thái |
| Privacy/Legal theo phân công | Xem điều kiện xử lý, nghĩa vụ và ngoại lệ áp dụng | Hồ sơ đánh giá và quyết định có căn cứ |
| Data Governance | Liên kết inventory, data map, owner, nhãn và độ cập nhật | Asset ID, flow ID, review status |
| Vendor Management | Kiểm soát dữ liệu chuyển tới nhà cung cấp quan sát | Danh sách bên nhận, điều kiện, đầu mối và xác nhận phù hợp |

Không nên mặc định “SRE chịu trách nhiệm toàn bộ log nên Product không cần giải thích vì sao field được ghi”. Trách nhiệm nghiệp vụ, triển khai và bảo vệ cần có đầu mối rõ ràng.

### 14.1. Những kiểm tra nên đưa vào quy trình release

- **Static/code review:** phát hiện logger serialize raw object, headers hoặc body.
- **Contract test:** xác nhận event chỉ có allowlisted fields.
- **Runtime log test:** tạo luồng bình thường, lỗi, timeout, retry; xác nhận không có dữ liệu nhạy cảm không được phép.
- **Collector test:** xác nhận parser/routing/redaction không làm rơi nhãn hoặc tạo bản sao raw mới.
- **IAM test:** người không có quyền không xem hoặc export được stream nhạy cảm.
- **Retention test:** index, archive và export hết hạn theo policy; ngoại lệ được theo dõi.
- **Vendor review:** cấu hình SDK và metadata truyền ra ngoài đã được xác minh.
- **Restore test:** sau khôi phục không đưa dữ liệu đã hết hạn/xóa hợp lệ trở lại sử dụng ngoài phạm vi.

Một test PASS phải ghi **phiên bản, môi trường, loại log và giới hạn bao phủ**. Không dùng kết quả trên staging để tự khẳng định mọi cấu hình production tương đương.

## 15. Bài tập thực hành: phân loại log của dịch vụ đặt hàng

**Tình huống:** Một nền tảng đặt hàng dùng `checkout-api`, `shipping-worker`, API gateway và hệ thống log tập trung. Sau đợt nâng SDK, log của gateway bắt đầu lưu full URL, log của worker ghi nguyên JSON khi đối tác vận chuyển trả lỗi, còn ứng dụng gửi stack trace tới một nhà cung cấp observability. Log được giữ trong index, có archive và backup; đội QA đôi khi copy log từ production sang staging để tái hiện lỗi.

### 15.1. Nhiệm vụ

1. Lập **inventory ít nhất tám điểm có thể giữ log**: ứng dụng, gateway, container stdout, agent buffer, collector, index, archive, backup, vendor, staging hoặc export.
2. Phân biệt **log type**, **severity** và **data classification label** cho từng nguồn. Giải thích vì sao `ERROR` không phải nhãn nhạy cảm.
3. Viết bảng field cho các event `checkout_started`, `shipping_failed` và `admin_permission_changed`. Chỉ rõ trường được phép và trường phải loại/đánh giá thêm.
4. Chỉ ra ít nhất **bốn cách raw dữ liệu cá nhân hoặc secret có thể xuất hiện**: full URL/query, HTTP headers, raw body, exception text, stack trace hoặc vendor SDK.
5. Vẽ data map từ source tới collector/index/backup/vendor/export và đánh dấu ranh giới tổ chức, production/test.
6. Đề xuất quy tắc phân loại cho **stream bị trộn** một event chứa raw token với hàng triệu event metadata.
7. Viết phương án sửa logger, chính sách quyền, redaction, retention và xử lý lịch sử mà không đưa dữ liệu cá nhân thật vào bài làm.
8. Nêu **bằng chứng** cần có để xác nhận đã xử lý cả happy path, exception, retry và log do middleware/SDK tạo.

### 15.2. Gợi ý lời giải

**Purpose statement mẫu:** “Ghi các sự kiện kỹ thuật tối thiểu để nhận diện và xử lý sự cố đặt hàng, vận chuyển và truy cập đặc quyền trong phạm vi hệ thống được phê duyệt.”

| Event | Trường nên cân nhắc giữ | Dữ liệu cần loại hoặc review |
|---|---|---|
| `checkout_started` | Timestamp, event name, request reference được kiểm soát, phiên bản ứng dụng | Raw URL/query, cookie, email, điện thoại, nội dung giỏ nếu không cần |
| `shipping_failed` | Request reference, mã đối tác, loại lỗi chuẩn hóa, retry count | Payload JSON, tên và địa chỉ, số liên hệ, response nguyên văn |
| `admin_permission_changed` | Actor reference, action, object reference, thời điểm, kết quả | Secret, session token, giá trị đặc quyền chưa cần và chi tiết không liên quan |

**Gợi ý phân loại:** `checkout_started` và `shipping_failed` có thể cần bảo vệ vì request reference liên kết được với đơn; audit log thay đổi quyền cần bảo vệ tính toàn vẹn và quyền; stream/index nào **đã chứa raw token** phải được xử lý theo mức nhạy cảm phù hợp và quy trình ứng cứu, dù phần lớn event còn lại ít nhạy cảm. Không tự gán nhãn chính thức nếu chưa có chính sách.

**Gợi ý bảo vệ:** sửa chỗ phát event, tránh serialize body, dùng field allowlist, review HTTP logging middleware và SDK, giới hạn quyền index/export, tách security log khi cần, quản trị archive/backup, dừng copy log production sang test khi có thể dùng bản mô phỏng và có quy trình xử lý lịch sử.

**Gợi ý bằng chứng:** cấu hình gateway/collector; diff logging schema; test các luồng bình thường/lỗi/retry; ACL/read-export test; danh sách archive, vendor và bản sao; kết quả lifecycle; kết quả đánh giá token nếu có; quyết định về retention và exception.

### 15.3. Tự kiểm tra kết quả

Bài làm đạt nếu người duyệt xác định được **dữ liệu có thể xuất hiện ở từng nơi, mức bảo vệ cần thiết, người chịu trách nhiệm, mục đích thực tế, cách ngăn thu thừa, các bản sao phải xử lý và bằng chứng xác minh**. Không cần tự đặt thời hạn pháp lý hoặc kết luận đã có sự cố rò rỉ chỉ dựa trên một log chứa dữ liệu nhạy cảm.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| “`ERROR` nghĩa là dữ liệu RESTRICTED; `INFO` nghĩa là PUBLIC.” | Nhầm mức kỹ thuật với nhãn bảo mật | Gắn nhãn theo nội dung, tác động và chính sách |
| “Log chỉ là metadata nên không có dữ liệu cá nhân.” | IP, user ID, session ID và mã đơn có thể liên kết người | Đánh giá khả năng nhận diện qua nguồn khác |
| “Có JSON schema nên nội dung an toàn.” | `message`/`details`/`stack` vẫn có free text | Allowlist, quản lý schema và kiểm tra payload |
| “Đã redaction ở dashboard là đủ.” | Raw index, API tìm kiếm hoặc export vẫn chứa giá trị gốc | Bảo vệ tại source và mọi nơi lưu/truyền |
| “Regex phát hiện hết token và email.” | Bỏ sót biến thể, dữ liệu trong câu văn; che nhầm | Kết hợp contract, không log thừa, kiểm tra ngữ cảnh |
| “Log đã mã hóa nên cứ lưu raw request.” | Người có quyền/key vẫn đọc được; mục đích có thể không phù hợp | Loại dữ liệu không cần, sau đó áp kiểm soát bổ sung |
| “Xóa index thì đã xóa mọi log.” | Archive, backup, export, vendor và buffer vẫn tồn tại | Data map và xác minh lifecycle từng nơi |
| “Log ở staging không cần quản lý.” | Có thể chứa production dump hoặc dữ liệu khách thật | Synthetic data, quyền theo môi trường và retention |
| “Mọi log đều giữ cùng một thời hạn.” | Không phản ánh mục đích vận hành, an ninh, audit và nghĩa vụ | Retention theo loại/mục đích và chính sách đã duyệt |
| “Đánh dấu RESTRICTED là có thể tiếp tục ghi token.” | Bí mật vẫn tiếp tục phơi lộ qua nhiều bản sao | Ngăn ghi tại nguồn, ứng cứu, bảo vệ lịch sử |
| “Chỉ application logger mới ghi dữ liệu.” | Proxy, SDK, APM, database và exception handler có thể ghi thêm | Kiểm kê toàn bộ pipeline và source phát sinh |
| “Một test PASS chứng minh mọi log luôn an toàn.” | Thay config/SDK và đường lỗi có thể thay đổi dữ liệu | Test hồi quy, review change và giám sát drift |

## 17. Checklist áp dụng log file classification

- [ ] Phân biệt log type, severity, classification label và retention.
- [ ] Có purpose statement cho từng nhóm log được giữ, không mặc định cần raw payload.
- [ ] Đã kiểm kê application, gateway, database, stdout, agent, collector, index, archive, export, backup, test và vendor.
- [ ] Đã xem xét định danh trực tiếp/gián tiếp, credential, business secret, dữ liệu tự do và khả năng kết hợp.
- [ ] Có quy tắc nhãn ở cấp trường/event và xử lý stream/index/file trộn nhiều mức.
- [ ] Có event schema, field allowlist và kiểm soát logger không serialize object thừa.
- [ ] Redaction áp dụng ở nguồn hoặc điểm sớm nhất phù hợp; collector là lớp bổ sung chứ không phải lớp duy nhất.
- [ ] Đã kiểm thử normal, error, timeout, retry và các log do thư viện/middleware/SDK phát sinh.
- [ ] Quyền đọc, tìm kiếm, tải/export và thay đổi log phù hợp mức nhạy cảm và nhu cầu công việc.
- [ ] Security/audit log có yêu cầu tính toàn vẹn, truy xuất và retention riêng khi cần.
- [ ] Có data map cho index, archive, backup và bên thứ ba; nhãn và kiểm soát không bị mất khi chuyển định dạng.
- [ ] Có retention trigger, thời hạn được phê duyệt, cơ chế hết hạn/xóa và ngoại lệ được ghi nhận.
- [ ] Có quy trình xử lý log lịch sử nếu phát hiện secret hoặc dữ liệu cá nhân bị ghi không cần thiết.
- [ ] Không dùng raw log production làm dữ liệu test khi có thể dùng synthetic log.
- [ ] Có owner, bằng chứng review, trạng thái chưa xác minh và trigger đánh giá lại khi log pipeline thay đổi.

**Ghi nhớ:** **Log file classification không phải gán nhãn theo đuôi `.log` hay mức `INFO`/`ERROR`.** Nó là quá trình hiểu **loại thông tin log có thể chứa, hậu quả khi bị xử lý sai, nơi dữ liệu đi qua, người được truy cập và thời gian tồn tại**. Cách bảo vệ bền vững là **không ghi dữ liệu thừa ngay từ nguồn**, phân loại và hạn quyền cho dữ liệu thực sự cần, rồi kiểm soát các bản sao trong collector, index, archive, backup, export, môi trường kiểm thử và hệ thống bên thứ ba.
