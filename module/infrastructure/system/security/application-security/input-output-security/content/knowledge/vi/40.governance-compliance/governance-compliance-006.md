# Security review cho output mới và integration mới

Mỗi output mới và mỗi integration mới đều tạo thêm một đường đi cho dữ liệu. Một endpoint trả JSON, màn hình hiển thị nội dung do người dùng gửi, webhook gọi dịch vụ đối tác, chức năng export CSV hay tác vụ chạy lệnh đều có thể đưa dữ liệu qua một parser hoặc ranh giới tin cậy mới. Vì vậy, review bảo mật cần được thực hiện ngay khi thiết kế thay đổi, trước khi dữ liệu thật đi qua luồng mới.

Security review trong phạm vi input-output security tập trung vào ba câu hỏi: dữ liệu đến từ đâu và có đáng tin không; ứng dụng biến đổi, lưu trữ hoặc chuyển dữ liệu như thế nào; và dữ liệu cuối cùng được diễn giải ở đâu. Review cần phân biệt validation, canonicalization, sanitization và output encoding, đồng thời xem xét quyền truy cập, bí mật, logging, lỗi, replay và vòng đời dữ liệu ở các integration.

## 1. Khi nào cần security review

Tạo review khi thay đổi làm xuất hiện nguồn dữ liệu, đích dữ liệu, parser, định dạng hoặc ranh giới tin cậy mới. Không chỉ review tính năng mới hoàn toàn; thay đổi nhỏ về template, header, thư viện serialize, proxy, schema hoặc cấu hình đối tác cũng có thể thay đổi cách dữ liệu được hiểu.

Các tình huống thường cần review:

- Thêm trang hoặc component hiển thị nội dung do người dùng, đối tác hoặc hệ thống khác cung cấp.
- Thêm API request/response, GraphQL field, export, import, báo cáo hoặc endpoint tải tệp.
- Thêm webhook, callback URL, kết nối SaaS, message broker, queue hoặc event consumer.
- Thêm tích hợp với filesystem, object storage, database, search engine, email, shell command hoặc dịch vụ xử lý tài liệu.
- Thay đổi cách tạo URL, redirect, HTML, JavaScript, JSON, CSV, XML, log hoặc thông báo lỗi.
- Thêm rich text, Markdown renderer, template engine, sanitizer, parser hoặc thư viện chuyển đổi định dạng.
- Thay đổi authentication, authorization, tenant routing, proxy headers, secret handling hoặc cơ chế retry/replay.
- Mở rộng loại dữ liệu được nhận, kích thước, định dạng tệp, số lượng trường hoặc phạm vi origin được phép.

Không phải mọi thay đổi đều có cùng mức rủi ro. Có thể dùng phân loại ban đầu để quyết định chiều sâu review, nhưng không được dùng mức rủi ro thấp để bỏ qua kiểm tra khi dữ liệu đi vào một sink nguy hiểm hoặc vượt ranh giới tin cậy.

## 2. Thu thập thông tin trước khi review

Người đề xuất thay đổi cần cung cấp đủ thông tin để reviewer theo dõi được luồng dữ liệu. Một mô tả chỉ nói “thêm integration với hệ thống X” chưa đủ để đánh giá.

Tối thiểu hãy ghi nhận:

| Thông tin | Nội dung cần mô tả |
|---|---|
| Mục đích | Tính năng giải quyết việc gì, ai sử dụng và điều gì xảy ra khi lỗi. |
| Nguồn dữ liệu | Người dùng, browser, service nội bộ, đối tác, queue, file, database hoặc hệ thống bên ngoài. |
| Đích dữ liệu | HTML, DOM, JavaScript, URL, JSON API, log, shell, filesystem, database, email hoặc dịch vụ khác. |
| Định dạng và parser | Content type, charset, schema version, encoding, multipart, serialization và parser liên quan. |
| Dữ liệu nhạy cảm | Dữ liệu cá nhân, credential, token, thông tin thanh toán, dữ liệu tenant hoặc bí mật nghiệp vụ. |
| Ranh giới tin cậy | Proxy, gateway, browser, service account, tenant, partner, vùng mạng và kho lưu trữ. |
| Kiểm soát hiện có | Validation, canonicalization, sanitizer, output encoding, authorization, encryption, logging và retention. |
| Tác động và phục hồi | Side effect, retry, replay, idempotency, rollback và cách xử lý dữ liệu đã gửi sai. |

Vẽ sơ đồ data flow ngắn để chỉ rõ các bước chuyển dữ liệu. Đánh dấu điểm giải mã, chuẩn hóa, xác thực, lưu trữ, serialize và hiển thị. Nếu một giá trị đi qua nhiều parser, ghi rõ thứ tự và chủ thể thực hiện từng bước.

```mermaid
flowchart LR
    S[Nguồn dữ liệu không tin cậy] --> P[Parser tại ingress]
    P --> V[Validation và canonicalization]
    V --> B[Logic nghiệp vụ và authorization]
    B --> T[Storage hoặc integration]
    B --> E[Output encoding theo ngữ cảnh]
    E --> O[Browser, API hoặc client]
    B --> L[Log và audit đã lọc]
```

Sơ đồ là khung tham khảo. Một luồng thực tế có thể có nhiều nguồn, nhiều đích hoặc nhiều lần parse. Đặc biệt, không mặc định rằng dữ liệu đã được một service nội bộ xử lý là đáng tin cậy ở mọi bước tiếp theo.

## 3. Đánh giá nguồn dữ liệu và ranh giới tin cậy

Review phải xác định ai có thể kiểm soát từng trường dữ liệu. Dữ liệu đến từ browser, file upload, webhook, message queue, đối tác và service nội bộ đều có thể sai định dạng hoặc bị thao túng. Một hệ thống nội bộ có thể bị xâm nhập, cấu hình sai hoặc gửi dữ liệu theo phiên bản schema cũ.

Với mỗi nguồn, đặt các câu hỏi:

- Danh tính của bên gửi được xác thực bằng cách nào? TLS có xác thực đúng peer hay chỉ mã hóa kết nối?
- Người gửi có được phép gửi loại dữ liệu này cho tenant hoặc tài nguyên đích không?
- Schema, kích thước, số lượng, charset và encoding có giới hạn không?
- Có trường nào được dùng trực tiếp làm path, URL, tên tệp, tên topic, câu truy vấn hoặc command không?
- Có thể gửi trường lặp, header trùng, dữ liệu bị cắt cụt hoặc giá trị không đúng phiên bản không?
- Khi upstream bị lỗi, dữ liệu có được retry, lưu tạm hoặc replay về sau không?

Đối với integration, cần phân biệt xác thực transport, xác thực message và authorization nghiệp vụ. Chữ ký webhook xác nhận message đến từ bên có khóa tương ứng và không bị sửa đổi trên đường truyền; nó không chứng minh người gửi được phép thực hiện mọi hành động trong message. Ứng dụng vẫn phải kiểm tra tenant, đối tượng, trạng thái nghiệp vụ, thời gian và chống replay theo yêu cầu.

Không tin các header như `X-Forwarded-Host`, `X-Forwarded-Proto`, tenant ID hoặc user ID chỉ vì chúng có tên giống metadata nội bộ. Xác định proxy hoặc gateway nào được tin cậy, cách loại bỏ giá trị do client tự gửi và nơi tạo danh tính đã xác thực.

## 4. Review từng lớp kiểm soát input và output

Bốn thao tác thường bị gọi chung là “sanitize input”, nhưng chúng giải quyết các vấn đề khác nhau. Reviewer cần thấy rõ mỗi thao tác được dùng ở đâu và mục tiêu của nó.

| Kiểm soát | Mục đích | Câu hỏi review |
|---|---|---|
| Input validation | Xác định dữ liệu có phù hợp hợp đồng nghiệp vụ và schema không. | Có allowlist loại, độ dài, phạm vi, số lượng, định dạng và quan hệ giữa các trường không? |
| Canonicalization | Đưa dữ liệu về biểu diễn chuẩn trước khi so sánh hoặc áp dụng policy. | Có giải mã hoặc chuẩn hóa đúng số lần, đúng thứ tự và nhất quán giữa proxy, framework và app không? |
| Sanitization | Loại bỏ hoặc biến đổi cấu trúc nguy hiểm trong nội dung cần cho phép một phần. | Có thư viện phù hợp, cấu hình allowlist và kiểm tra sau parse không? |
| Output encoding | Biểu diễn dữ liệu an toàn với parser ở đích cuối. | Có encode theo đúng ngữ cảnh HTML, attribute, JavaScript, URL, JSON, CSV hoặc shell không? |

Validation không thay thế output encoding. Một tên người dùng hợp lệ vẫn có thể chứa ký tự đặc biệt khi được hiển thị trong HTML. Canonicalization không phải sanitization: chuẩn hóa URL giúp xác định scheme và host thực tế, nhưng không tự quyết định đích đó có được phép hay không. Sanitization không thay thế authorization và không làm dữ liệu gốc trở nên đáng tin cậy.

### Review theo sink

**HTML và DOM:** Ưu tiên template có auto-escape hoặc API đặt text như `textContent`. Nếu cần rich HTML, review allowlist tag, attribute và URL scheme của sanitizer; kiểm tra DOM cuối cùng trong browser. Không đưa dữ liệu không tin cậy vào `innerHTML`, event handler hoặc thuộc tính có thể kích hoạt nội dung.

**JavaScript:** Không nối chuỗi người dùng vào source code. Ưu tiên truyền dữ liệu qua JSON endpoint hoặc cơ chế dữ liệu của framework. Nếu nhúng JSON trong HTML, serializer phải bảo vệ cả ngữ cảnh HTML script; JSON hợp lệ không tự bảo vệ khỏi việc chuỗi `</script>` kết thúc phần tử script.

**URL và redirect:** Parse URL bằng parser chuẩn, sau đó kiểm tra scheme, hostname/origin, port, userinfo và đích cuối cùng. Không dùng so sánh chuỗi con hoặc chỉ kiểm tra prefix. Với server fetch URL, review DNS resolution, IP private/loopback, redirect và giới hạn network egress để giảm SSRF.

**JSON API:** Dùng serializer của framework, schema rõ ràng và content type đúng. JSON serialization bảo vệ cấu trúc JSON, nhưng không che dữ liệu nhạy cảm và không đảm bảo chuỗi an toàn khi được đưa tiếp vào HTML hoặc JavaScript.

**CSV và export:** Xem xét spreadsheet formula injection khi trường dữ liệu không tin cậy có thể được mở bằng ứng dụng bảng tính. Quy định cách xử lý ô bắt đầu bằng ký tự có thể bị diễn giải như công thức, đồng thời giữ đúng ý nghĩa dữ liệu và kiểm tra bằng công cụ tiêu thụ thực tế.

**Log và audit:** Dùng structured logging với allowlist trường. Không ghi token, cookie, password, payload multipart hoặc nguyên văn exception có thể chứa dữ liệu đầu vào. Loại bỏ ký tự điều khiển để ngăn log injection; đặt retention và quyền đọc theo độ nhạy cảm.

**Shell và process:** Tránh tạo command bằng nối chuỗi. Dùng API gọi process với executable cố định, arguments tách biệt và allowlist tham số. Kiểm tra path, quyền file, working directory, environment và timeout.

**Filesystem và upload:** Không dùng trực tiếp filename làm path lưu trữ. Canonicalize và kiểm tra containment, chống symlink/race condition khi phù hợp, giới hạn kích thước và số lượng, xác minh định dạng nội dung, lưu ngoài web root và có quy trình quét hoặc xử lý tệp theo chính sách.

## 5. Review integration và hợp đồng dữ liệu

Integration làm tăng số bên có thể gửi, nhận hoặc lưu dữ liệu. Hợp đồng tích hợp phải định nghĩa cả cấu trúc lẫn hành vi bảo mật khi thành công và khi lỗi.

### API và webhook

- Dùng TLS và xác thực peer phù hợp; quản lý secret, certificate và quá trình xoay vòng.
- Xác thực webhook bằng chữ ký trên raw body theo hướng dẫn của nhà cung cấp; so sánh chữ ký theo cách an toàn và kiểm tra timestamp hoặc nonce để chống replay khi giao thức hỗ trợ.
- Kiểm tra schema, version, content type, kích thước và trường bắt buộc trước khi thực hiện side effect.
- Áp dụng authorization cho từng tenant và đối tượng; không xem một API key hợp lệ là quyền truy cập mọi dữ liệu.
- Giới hạn retry, timeout, redirect và outbound destination. Không cho phép input điều khiển URL hoặc header của request đi ra mà không có policy.
- Trả lỗi với mã ổn định và nội dung tối thiểu; không tiết lộ stack trace, credential hoặc thông tin nội bộ của đối tác.

### Message broker và event

- Xác thực producer và consumer bằng identity riêng; giới hạn ACL theo topic/queue.
- Kiểm tra schema version và xử lý message cũ hoặc không tương thích một cách có kiểm soát.
- Định nghĩa idempotency, thứ tự, retry, dead-letter queue và replay. Replay cần kiểm tra lại authorization và validation theo trạng thái hiện tại.
- Không sao chép credential hoặc payload nhạy cảm vào DLQ, log, metric label hay trace span khi không cần thiết.
- Bảo đảm dữ liệu trong queue, DLQ và bản export có retention, encryption và audit phù hợp.

### File, storage và dịch vụ xử lý nội dung

- Kiểm tra loại tệp dựa trên nội dung và parser phù hợp; không tin filename hoặc MIME do client gửi.
- Giới hạn dung lượng upload, số part, kích thước sau giải nén, thời gian xử lý và tài nguyên parser.
- Lưu object với key do server tạo; bucket/container không được public mặc định và quyền đọc phải gắn với người dùng hoặc tenant được phép.
- Kiểm tra callback hoặc URL mà dịch vụ xử lý tài liệu gọi; không cho nội dung tệp quyết định destination tùy ý.
- Định nghĩa xóa, retention, backup, versioning và cách xử lý bản sao khi có yêu cầu xóa dữ liệu.

### Đồng bộ dữ liệu và đối tác

- Chỉ chia sẻ trường cần thiết; phân loại dữ liệu và xác định cơ sở cho việc chia sẻ.
- Định nghĩa mapping, canonical format, timezone, null semantics, duplicate handling và versioning.
- Xác định ai là nguồn dữ liệu có thẩm quyền khi hai hệ thống có giá trị mâu thuẫn.
- Kiểm tra quyền truy cập của service account, phạm vi token và giới hạn tenant.
- Quy định cách xử lý khi đối tác ngừng hoạt động, trả dữ liệu sai, gửi trùng hoặc yêu cầu phát lại.

## 6. Đánh giá rủi ro và mức độ review

Mức review nên dựa trên tác động nếu dữ liệu bị diễn giải sai hoặc chuyển tới sai đích. Một cách phân loại thực tế:

| Mức | Dấu hiệu | Review tối thiểu |
|---|---|---|
| Thấp | Dữ liệu ít nhạy cảm, sink đơn giản, không có side effect hoặc ranh giới mới. | Owner tự kiểm tra theo checklist và lưu bằng chứng test. |
| Trung bình | Có dữ liệu người dùng, API mới, parser mới, storage hoặc service bên ngoài. | Peer review, data-flow review, test âm tính và xác nhận quyền truy cập. |
| Cao | Có credential, dữ liệu cá nhân nhạy cảm, rich HTML, file processing, server-side URL fetch, shell hoặc multi-tenant boundary. | Security reviewer tham gia; threat model, test tích hợp, kiểm tra cấu hình và kế hoạch rollout/rollback. |
| Rất cao | Có thể gây truy cập trái phép diện rộng, thực thi mã, lộ dữ liệu lớn hoặc tác động tài chính/nghiệp vụ nghiêm trọng. | Review chuyên sâu và phê duyệt theo quy trình rủi ro của tổ chức trước khi phát hành. |

Phân loại này là điểm bắt đầu. Nếu chưa rõ mức độ, chọn mức review cao hơn cho đến khi có đủ thông tin. Thay đổi ở một thành phần dùng chung như template engine, sanitizer, API gateway hoặc thư viện serialization có thể ảnh hưởng nhiều luồng và cần đánh giá phạm vi rộng hơn một endpoint đơn lẻ.

## 7. Bằng chứng cần có trước khi phê duyệt

Review cần dựa trên bằng chứng có thể kiểm tra lại, không chỉ dựa vào tuyên bố “đã sanitize” hoặc “đã test”. Tùy loại thay đổi, tập bằng chứng có thể gồm:

- Sơ đồ data flow và danh sách nguồn, sink, ranh giới tin cậy.
- Schema hoặc API contract, content type, giới hạn kích thước và quy tắc canonicalization.
- Cấu hình sanitizer, output encoder, URL allowlist, CORS policy, ACL/IAM hoặc secret scope.
- Unit test cho validation và canonicalization; integration test cho middleware, parser, storage và outbound call.
- Browser test cho HTML/DOM/URL và test qua ingress khi proxy có thể chuẩn hóa request.
- Test âm tính cho dữ liệu sai, dữ liệu biên, header lặp, multipart lỗi, redirect và replay.
- Bằng chứng log không chứa bí mật, audit có đủ thông tin và retention được cấu hình.
- Kế hoạch rollout, feature flag, giám sát, rollback và người chịu trách nhiệm xử lý sự cố.

Không cần đính kèm payload thật hoặc credential vào ticket review. Dùng dữ liệu tổng hợp, fixture vô hại, request đã loại bỏ bí mật và ảnh chụp cấu hình không chứa secret. Bằng chứng phải đủ để reviewer tái hiện quyết định mà không tạo thêm một bản sao dữ liệu nhạy cảm.

## 8. Quy trình review và xử lý ngoại lệ

Một quy trình gọn có thể đi theo các bước sau:

1. **Intake:** người đề xuất mô tả mục đích, nguồn, đích, dữ liệu nhạy cảm và thời điểm phát hành dự kiến.
2. **Triage:** owner hoặc security champion phân loại rủi ro, xác định reviewer và yêu cầu bằng chứng phù hợp.
3. **Design review:** rà soát data flow, trust boundary, parser, sink, authorization, retention và failure mode.
4. **Implementation review:** kiểm tra code, cấu hình, dependency, secret handling và test.
5. **Decision:** ghi nhận kết quả, điều kiện cần hoàn thành, owner và hạn xử lý. Chỉ phê duyệt khi các kiểm soát bắt buộc có bằng chứng.
6. **Release verification:** triển khai theo phạm vi kiểm soát, theo dõi tín hiệu và xác nhận rollback hoạt động.
7. **Post-release:** rà soát log, cảnh báo, lỗi đối tác và thay đổi schema; mở review mới khi luồng dữ liệu hoặc trust boundary thay đổi.

Nếu cần chấp nhận rủi ro còn lại, ngoại lệ phải ghi rõ rủi ro, lý do, phạm vi ảnh hưởng, biện pháp bù, người chịu trách nhiệm, người phê duyệt có thẩm quyền và ngày hết hạn. Không dùng ngoại lệ để bỏ qua yêu cầu pháp lý hoặc chính sách bắt buộc. Khi ngoại lệ hết hạn, hệ thống cần được đưa về trạng thái tuân thủ hoặc thực hiện review lại trước khi tiếp tục.

## 9. Các dấu hiệu cần dừng phát hành

Tạm dừng phát hành và chuyển lại owner/security reviewer nếu xuất hiện một trong các dấu hiệu sau:

- Không xác định được nguồn dữ liệu hoặc parser nào đã biến đổi dữ liệu.
- Dữ liệu không tin cậy đi vào `innerHTML`, JavaScript source, shell command hoặc đường dẫn filesystem mà không có kiểm soát thích hợp.
- Redirect hoặc server-side fetch cho phép destination do người dùng kiểm soát mà không có allowlist và kiểm soát mạng.
- Integration dùng credential chia sẻ, quyền quá rộng hoặc không có quy trình xoay vòng/revoke.
- Không có ranh giới tenant khi đọc, ghi, export, replay hoặc lấy object.
- Log, trace, error response hoặc DLQ chứa token, payload nhạy cảm hoặc thông tin nội bộ ngoài nhu cầu.
- Upload không có giới hạn tài nguyên, kiểm tra định dạng hoặc cleanup khi lỗi.
- Test chỉ kiểm tra happy path, không kiểm tra dữ liệu sai và side effect.
- Không có owner, audit trail, kế hoạch rollback hoặc cách thu hồi quyền khi đối tác bị xâm nhập.

## 10. Checklist review có thể dùng trong pull request

- [ ] Mục đích, owner, nguồn dữ liệu, đích dữ liệu và trust boundary đã được mô tả.
- [ ] Dữ liệu nhạy cảm được phân loại và chỉ thu thập/chia sẻ ở mức cần thiết.
- [ ] Validation, canonicalization, sanitization và output encoding có mục tiêu riêng, đặt đúng thứ tự và đúng ngữ cảnh.
- [ ] HTML, JavaScript, URL, JSON, CSV, log, shell và filesystem được review theo sink thực tế.
- [ ] API hoặc integration có authentication, authorization, schema/version, timeout, retry và giới hạn phù hợp.
- [ ] Secret, token, certificate, service identity và quyền tenant được quản lý đúng phạm vi.
- [ ] Có test âm tính và test tích hợp cho parser, proxy, browser, upload hoặc outbound request khi liên quan.
- [ ] Không có credential hoặc payload nhạy cảm trong log, trace, error response, export hay DLQ ngoài nhu cầu được duyệt.
- [ ] Retention, deletion, backup, audit và xử lý sự cố đã được xác định.
- [ ] Có bằng chứng review, quyết định phê duyệt, owner, kế hoạch rollout và rollback.
- [ ] Ngoại lệ (nếu có) có phạm vi, biện pháp bù, người phê duyệt và ngày hết hạn.

Security review có giá trị khi theo được dữ liệu từ nguồn tới sink và chứng minh được từng kiểm soát ở đúng tầng. Hãy yêu cầu sơ đồ luồng dữ liệu, hợp đồng tích hợp, test âm tính và bằng chứng vận hành tương ứng với mức rủi ro. Khi output hoặc integration thay đổi, review lại các parser, ranh giới tin cậy và nơi dữ liệu có thể được lưu, hiển thị hoặc chuyển tiếp.
