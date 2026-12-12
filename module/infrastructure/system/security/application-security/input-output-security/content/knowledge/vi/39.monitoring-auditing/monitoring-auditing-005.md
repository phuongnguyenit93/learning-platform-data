# Audit thay đổi schema, sanitizer và policy

## Mục tiêu

Schema, HTML sanitizer và security policy quyết định dữ liệu không tin cậy được chấp nhận, biến đổi và đưa ra ngoài ứng dụng như thế nào. Một thay đổi nhỏ như cho phép thêm HTML attribute, mở rộng URL scheme, tăng giới hạn kích thước hoặc đổi kiểu field có thể làm thay đổi ranh giới bảo mật của nhiều endpoint và service.

Vì vậy, các thay đổi này cần có lịch sử kiểm toán rõ ràng: ai đề xuất, ai phê duyệt, thay đổi gì, vì sao, đã kiểm thử ra sao, triển khai ở đâu và có cần rollback hay không. Audit giúp điều tra sự cố, phát hiện thay đổi trái phép, chứng minh quy trình kiểm soát và xác định version policy đang áp dụng khi một payload được xử lý.

Sau bài học này, bạn có thể:

- Xác định thay đổi schema, sanitizer và policy nào cần được kiểm toán.
- Thiết kế record audit có danh tính, thời gian, version, diff, lý do và bằng chứng.
- Phân biệt audit log với log vận hành và log debug.
- Thiết lập review, phê duyệt, phân tách nhiệm vụ và quản lý thay đổi khẩn cấp.
- Theo dõi triển khai, phát hiện configuration drift và liên kết sự kiện runtime với version policy.
- Lưu bằng chứng an toàn, bảo vệ audit trail và thực hiện rollback có truy vết.

## 1. Vì sao phải audit thay đổi bảo mật?

Một schema hoặc policy không chỉ là cấu hình kỹ thuật. Nó xác định dữ liệu nào được chấp nhận và ứng dụng sẽ xử lý dữ liệu đó ra sao.

Ví dụ:

- Thêm style vào allowlist HTML có thể cho phép CSS mà trước đó bị loại bỏ.
- Cho phép URL scheme mới có thể mở thêm đường điều hướng hoặc tải tài nguyên.
- Bỏ giới hạn độ sâu JSON có thể làm tăng nguy cơ tiêu thụ CPU và bộ nhớ.
- Đổi một field từ integer sang string có thể làm thay đổi validation và cách dữ liệu được dùng ở sink tiếp theo.
- Thêm subtype vào polymorphic deserialization có thể mở rộng tập kiểu được khởi tạo.
- Thêm content type hoặc header có thể thay đổi cách browser hay service downstream diễn giải response.

Nếu không lưu lịch sử thay đổi, khi xảy ra XSS, injection, file upload độc hại hoặc rò rỉ dữ liệu, đội vận hành khó xác định policy nào đang hoạt động tại thời điểm sự cố. Audit trail cần trả lời được:

1. Ai tạo hoặc yêu cầu thay đổi?
2. Ai review và phê duyệt?
3. Version cũ và mới khác nhau ở đâu?
4. Lý do nghiệp vụ và đánh giá rủi ro là gì?
5. Test nào đã chạy và bằng chứng nằm ở đâu?
6. Thay đổi được triển khai vào môi trường nào, khi nào?
7. Có rollback, hotfix hoặc ngoại lệ nào sau đó không?

Audit không thay thế kiểm thử bảo mật hoặc review chuyên môn. Nó tạo bằng chứng và khả năng truy vết để các kiểm soát đó có thể được xác minh.

## 2. Phạm vi thay đổi cần kiểm toán

Hãy lập danh mục các artifact có thể thay đổi cách hệ thống tiếp nhận, chuẩn hóa, sanitize, serialize hoặc xuất dữ liệu.

| Nhóm | Ví dụ thay đổi | Tác động cần xem xét |
| --- | --- | --- |
| API schema | Thêm field, đổi type, đổi enum, nới range | Dữ liệu mới có thể đi vào logic hoặc sink chưa được kiểm tra |
| JSON constraints | Đổi max depth, max bytes, cardinality | Tác động tới parser, memory và CPU |
| HTML sanitizer | Thêm tag, attribute, URL protocol hoặc hook | Mở rộng markup và hành vi được phép |
| URL policy | Thay allowlist host, scheme, port hoặc redirect | Open redirect, tải tài nguyên hoặc SSRF ở server-side fetch |
| Output encoding | Đổi template, serializer hoặc encoder | Có thể thay đổi cách dữ liệu được diễn giải ở browser/API |
| Deserialization | Thêm subtype hoặc bật type metadata | Mở rộng class/type có thể được khôi phục |
| File validation | Đổi extension, MIME, signature hoặc parser | Tệp trước đây bị từ chối có thể được chấp nhận |
| HTTP policy | Đổi CORS, CSP, cache hoặc security headers | Thay đổi browser behavior và khả năng truy cập dữ liệu |
| Logging policy | Đổi field, redaction hoặc retention | Tác động tới rò rỉ dữ liệu và điều tra |
| Runtime configuration | Đổi feature flag hoặc policy reference | Có thể thay đổi hành vi mà không sửa code |

Không chỉ audit file cấu hình. Schema có thể được định nghĩa trong code, database migration, API gateway, schema registry, service mesh hoặc dashboard quản trị. Cần nhận diện nguồn sự thật và đường triển khai thực tế của từng policy.

## 3. Xác định một thay đổi có ý nghĩa bảo mật

Không phải mọi thay đổi văn bản đều có cùng mức rủi ro. Hãy đánh giá thay đổi theo cách nó tác động đến dữ liệu và hành vi.

### 3.1. Thay đổi mở rộng quyền chấp nhận

Các thay đổi sau thường làm tăng bề mặt đầu vào:

- Thêm HTML tag hoặc attribute vào allowlist.
- Cho phép thêm URL scheme, hostname hoặc redirect destination.
- Tăng giới hạn bytes, độ sâu, số phần tử hoặc độ dài chuỗi.
- Thêm enum value hoặc subtype có thể deserialize.
- Nới pattern, range hoặc validation constraint.
- Cho phép content type, file extension hoặc định dạng mới.

Những thay đổi này cần nêu rõ lý do, endpoint và consumer chịu ảnh hưởng, cùng test chứng minh dữ liệu mới không tạo đường thực thi ngoài dự kiến.

### 3.2. Thay đổi giảm hoặc chuyển đổi kiểm soát

Việc đổi sanitizer, encoder, parser hoặc middleware có thể làm thay đổi hành vi dù allowlist nhìn bề ngoài không đổi. Ví dụ, phiên bản parser mới có thể xử lý markup lỗi khác trước; serializer mới có thể thay đổi kiểu dữ liệu; framework mới có thể đổi auto-escaping mặc định.

Audit cần ghi phiên bản thư viện, cấu hình, dependency liên quan và kết quả regression test. Không chỉ ghi “nâng cấp dependency” mà bỏ qua tác động tới policy.

### 3.3. Thay đổi khẩn cấp

Hotfix để chặn lỗ hổng hoặc khôi phục dịch vụ vẫn cần audit. Có thể rút gọn thời gian phê duyệt theo quy trình emergency change, nhưng cần ghi người thực hiện, lý do khẩn cấp, phạm vi, người chấp thuận, thời điểm và review hồi cứu sau triển khai.

## 4. Thiết kế audit record cho thay đổi policy

Một record audit nên có schema ổn định và field type rõ ràng. Không dùng một message tự do duy nhất để ghi toàn bộ thông tin thay đổi.

Ví dụ record:

~~~json
{
  "event_name": "security.policy.changed",
  "schema_version": 1,
  "event_time": "2026-12-12T13:00:00Z",
  "actor_id": "user_184",
  "actor_type": "engineer",
  "action": "update",
  "resource_type": "html_sanitizer_policy",
  "resource_id": "rich_text_default",
  "previous_version": "12",
  "new_version": "13",
  "change_request_id": "CHG-2048",
  "approval_reference": "APR-991",
  "environment": "production",
  "result": "applied",
  "reason_code": "allow_required_link_attribute",
  "diff_reference": "artifact://policy-diff/sha256:..."
}
~~~

Đây là ví dụ schema minh họa. Tên field và ID cần phù hợp với hệ thống quản lý thay đổi thực tế. Record không nên chứa raw payload, secret, access token hoặc toàn bộ nội dung người dùng đã gửi.

Các field quan trọng:

| Field | Ý nghĩa |
| --- | --- |
| event_time | Thời điểm sự kiện theo UTC, có nguồn thời gian đáng tin |
| actor_id / actor_type | Danh tính đã xác thực của người hoặc workload thực hiện |
| action | Tạo, sửa, phê duyệt, triển khai, rollback hoặc từ chối |
| resource_type / resource_id | Schema, sanitizer, encoder hoặc policy nào thay đổi |
| previous_version / new_version | Liên kết phiên bản trước và sau |
| change_request_id | Ticket hoặc change request chứa mục đích và phạm vi |
| approval_reference | Bằng chứng phê duyệt theo quy trình |
| environment | Development, staging, production hoặc môi trường cụ thể |
| result | Thành công, thất bại, rollback hoặc bị từ chối |
| reason_code | Mã lý do ổn định để truy vấn và tổng hợp |
| diff_reference | Tham chiếu tới diff hoặc artifact bất biến |

Có thể bổ sung repository commit, build ID, deployment ID, service name, region, correlation ID và policy checksum nếu các giá trị đó giúp xác định chính xác artifact đang chạy.

## 5. Lưu diff và version có thể tái lập

Một audit record chỉ nói “policy đã thay đổi” là chưa đủ để điều tra. Cần liên kết sự kiện với version cụ thể và diff có thể xem lại.

### 5.1. Version hóa artifact

Mỗi schema, sanitizer policy và security policy nên có version hoặc định danh bất biến. Có thể dùng:

- Version tăng dần theo quy trình phát hành.
- Git commit hoặc release tag đã được review.
- Schema registry version.
- Artifact digest/checksum để xác minh nội dung.
- Policy bundle ID gắn với deployment.

Không dùng tên file hoặc nhãn latest làm bằng chứng duy nhất vì nội dung có thể bị thay đổi tại chỗ.

### 5.2. Ghi diff có ngữ nghĩa

Diff nên làm rõ:

- Field nào được thêm, xóa hoặc đổi type.
- Constraint min/max, pattern và cardinality nào thay đổi.
- HTML tag, attribute, protocol hoặc hostname nào được mở/đóng.
- Directive, source hoặc exception nào trong CSP/CORS được thay đổi.
- Sanitizer/parser/library version nào được nâng cấp.
- Endpoint, service, tenant hoặc environment nào chịu ảnh hưởng.

Với file generated hoặc format có thứ tự không ổn định, hãy tạo canonical diff để loại bỏ thay đổi trình bày không có ý nghĩa. Tuy nhiên, không bỏ qua thay đổi thứ tự nếu thứ tự có tác động đến cách policy được áp dụng.

### 5.3. Lưu artifact và checksum

Lưu artifact được phê duyệt trong repository hoặc artifact store có quyền truy cập kiểm soát. Ghi digest của nội dung để xác minh artifact triển khai giống artifact đã review. Digest không thay chữ ký hoặc quyền truy cập, nhưng giúp phát hiện nội dung bị thay đổi giữa review và deployment.

Không ghi toàn bộ cấu hình có secret vào audit log. Tách phần policy công khai/không nhạy cảm khỏi secret reference; audit chỉ lưu ID tham chiếu hoặc digest phù hợp.

## 6. Phê duyệt và phân tách nhiệm vụ

Người tạo thay đổi không nên tự phê duyệt thay đổi có ảnh hưởng lớn tới ranh giới bảo mật nếu tổ chức có thể áp dụng phân tách nhiệm vụ.

Một quy trình điển hình:

1. Người đề xuất mở change request, mô tả lý do, phạm vi và tác động dự kiến.
2. Chủ sở hữu service hoặc policy reviewer kiểm tra diff.
3. Security reviewer xem xét thay đổi mở rộng input, sanitizer allowlist, output sink hoặc quyền.
4. CI chạy schema validation, unit/integration test và security regression test.
5. Người có quyền phát hành phê duyệt deployment theo môi trường.
6. Deployment ghi nhận artifact version, actor và kết quả.
7. Monitoring xác nhận policy đang chạy đúng version và không có hành vi bất thường.

Không phải mọi thay đổi đều cần cùng cấp phê duyệt. Có thể phân loại:

| Mức thay đổi | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- |
| Thấp | Sửa mô tả, comment không ảnh hưởng semantics | Review thông thường, CI |
| Trung bình | Thêm field optional hoặc đổi giới hạn không nhạy cảm | Owner review, contract test, deployment trace |
| Cao | Mở HTML attribute, URL scheme, deserialization subtype hoặc giảm sanitizer | Security review, negative tests, staged rollout, rollback plan |
| Khẩn cấp | Chặn lỗ hổng đang bị khai thác | Emergency approval, ghi lý do, review hồi cứu và theo dõi tăng cường |

Quyền chỉnh sửa policy production nên được giới hạn theo role. Không để tài khoản service runtime có quyền sửa policy hoặc xóa audit record nếu chức năng chỉ cần đọc và thực thi policy.

## 7. Bằng chứng kiểm thử phải gắn với version

Test evidence cần liên kết với đúng artifact được phê duyệt. Một bộ test chạy trên commit cũ không chứng minh commit mới an toàn.

Với schema:

- Kiểm tra payload hợp lệ và payload sai type/range/cardinality.
- Kiểm tra consumer tương thích với version mới.
- Kiểm tra trường mới không bị mass assignment hoặc dùng tại sink không an toàn.
- Kiểm tra dữ liệu cũ khi migration hoặc revalidation.

Với sanitizer:

- Kiểm tra allowlist tag/attribute/protocol trước và sau thay đổi.
- Kiểm tra event handler, URL scheme, namespace và markup lỗi.
- Kiểm tra mutation sau sanitization và DOM cuối trong browser.
- Kiểm tra regression corpus đã được phê duyệt.

Với policy:

- Kiểm tra request/response thực tế và các nhánh lỗi.
- Kiểm tra endpoint, service và environment chịu ảnh hưởng.
- Kiểm tra negative case chứng minh hành vi bị cấm vẫn bị chặn.
- Kiểm tra cache, fallback và behavior khi policy không tải được.

Record audit nên lưu kết quả, test run ID, build ID và tham chiếu tới báo cáo. Không cần nhúng toàn bộ log test vào audit record; giữ bằng chứng ở hệ thống CI có quyền truy cập và retention phù hợp.

## 8. Triển khai theo giai đoạn và xác nhận trạng thái thực tế

Một policy có thể được review đúng nhưng triển khai sai, chỉ cập nhật một phần instance hoặc bị gateway ghi đè. Vì vậy, audit cần ghi cả ý định thay đổi lẫn trạng thái đã áp dụng.

Quy trình triển khai có thể gồm:

1. Validate artifact và signature/digest trước deployment.
2. Deploy vào staging hoặc một nhóm canary.
3. Xác nhận service tải đúng version và checksum.
4. Chạy smoke test và security regression test.
5. Theo dõi error rate, validation reject rate, sanitizer reject rate và các event liên quan.
6. Mở rộng deployment theo từng nhóm.
7. Ghi trạng thái hoàn tất và danh sách instance/region đã xác nhận.

Nếu policy được phân phối động, mỗi service nên xuất metadata version đang áp dụng vào health/diagnostic endpoint hoặc telemetry có kiểm soát. Không expose nội dung nhạy cảm của policy cho client công khai; chỉ cung cấp thông tin cần thiết cho observability nội bộ.

Không coi deployment job exit code 0 là bằng chứng mọi instance đang chạy version mới. Xác minh runtime state và phát hiện instance còn giữ version cũ.

## 9. Phát hiện configuration drift và thay đổi ngoài quy trình

Configuration drift xảy ra khi cấu hình đang chạy khác artifact đã được phê duyệt. Nguyên nhân có thể là chỉnh sửa thủ công, rollout một phần, cache, lỗi đồng bộ hoặc một automation ngoài pipeline chuẩn.

Các biện pháp:

- So sánh checksum/version runtime với artifact được phê duyệt.
- Phát hiện policy update không có change request hoặc approval reference.
- Ghi nhận ai thay đổi, từ control plane hoặc workload nào.
- Cảnh báo khi sanitizer allowlist hoặc schema constraint khác baseline.
- Rà soát định kỳ policy production và quyền chỉnh sửa.
- Phát hiện version không còn được hỗ trợ hoặc dependency có lỗ hổng.

Nếu phát hiện drift, không tự động ghi đè trước khi hiểu nguyên nhân. Thu thập bằng chứng, xác định thay đổi có chủ đích hay ngoài quy trình, đánh giá tác động và khôi phục theo quy trình kiểm soát.

## 10. Bảo vệ audit trail khỏi sửa hoặc xóa trái phép

Audit trail chỉ hữu ích nếu người bị audit không thể âm thầm thay đổi bằng chứng. Áp dụng:

- Quyền append-only hoặc write-once khi nền tảng hỗ trợ.
- Tách quyền tạo audit event khỏi quyền xóa hoặc quản trị log.
- Lưu log ở hệ thống tập trung có access control và audit riêng.
- Bật retention/immutability phù hợp với yêu cầu pháp lý và điều tra.
- Đồng bộ thời gian bằng nguồn tin cậy và lưu timestamp theo UTC.
- Theo dõi việc thay đổi quyền, retention và cấu hình audit backend.
- Sao lưu và kiểm tra khả năng truy xuất bằng chứng.

Có thể dùng hash chain hoặc chữ ký cho một số luồng audit cần kiểm tra tính toàn vẹn. Cơ chế này cần quản lý khóa, xử lý rotation và xác minh chuỗi; chỉ thêm một trường hash mà không có quy trình kiểm tra không tạo ra audit trail đáng tin cậy.

Không ghi secret, raw payload hoặc PII không cần thiết vào audit trail. Audit log thường có thời hạn lưu dài và quyền truy cập rộng hơn dữ liệu nghiệp vụ; ghi quá nhiều dữ liệu có thể biến chính hệ thống audit thành nguồn rò rỉ.

## 11. Audit nội dung nhạy cảm và giảm thiểu dữ liệu

Để chứng minh một policy đã thay đổi, thường chỉ cần lưu diff, version, digest và tham chiếu tới ticket. Không cần sao chép nội dung request gây ra thay đổi hoặc toàn bộ dữ liệu người dùng.

Nếu cần lưu mẫu để điều tra:

- Xác định mục đích và thời hạn lưu.
- Redact token, cookie, password, key và PII.
- Giới hạn kích thước và loại content được lưu.
- Phân quyền đọc mẫu theo vai trò điều tra.
- Ghi audit khi truy cập hoặc export bằng chứng.
- Ưu tiên payload tổng hợp hoặc fixture test đã khử định danh.

Khi audit một thay đổi sanitizer, lưu allowlist diff thường có ích hơn lưu raw HTML của người dùng. Khi audit schema, lưu field/type/constraint change thường đủ; không cần sao chép record production.

## 12. Rollback và thay đổi tương thích

Rollback phải là một sự kiện có kiểm toán, không phải thao tác sửa tay không dấu vết. Record rollback nên liên kết:

- Version bị thay thế và version được khôi phục.
- Lý do rollback và sự kiện kích hoạt.
- Người phê duyệt và người thực hiện.
- Environment, service, instance hoặc region chịu ảnh hưởng.
- Kết quả xác minh sau rollback.
- Các dữ liệu đã được xử lý trong khoảng thời gian policy mới hoạt động.

Không phải mọi thay đổi đều có thể rollback đơn giản. Ví dụ:

- Schema mới có thể đã tạo dữ liệu không tương thích với version cũ.
- Sanitizer mới có thể đã loại bỏ markup khỏi nội dung đã lưu.
- Policy mới có thể đã cho phép file hoặc message đi vào hệ thống.
- Consumer mới có thể đã ghi field mà producer cũ không hiểu.

Trước deployment, xác định backward/forward compatibility, migration và cách xử lý dữ liệu đã phát sinh. Với thay đổi có thể mở rộng input, cân nhắc feature flag hoặc staged rollout để giảm phạm vi ảnh hưởng. Khi rollback, kiểm tra cả dữ liệu và cache đã được tạo trong giai đoạn thay đổi.

## 13. Xử lý thay đổi khẩn cấp

Khi cần chặn lỗ hổng đang bị khai thác, tổ chức có thể dùng emergency change. Quy trình cần nhanh nhưng vẫn giữ bằng chứng tối thiểu:

1. Ghi incident ID và lý do cần thay đổi ngay.
2. Xác định policy hoặc service bị tác động.
3. Ghi người đề xuất, người chấp thuận và người thực hiện.
4. Lưu diff hoặc artifact được triển khai.
5. Chạy các kiểm tra tối thiểu an toàn trước hoặc ngay sau triển khai theo quy trình.
6. Xác minh runtime state và theo dõi kết quả.
7. Thực hiện review hồi cứu, bổ sung test và cập nhật tài liệu.

Không dùng nhãn emergency để bỏ qua audit hoặc để giữ ngoại lệ vô thời hạn. Mỗi ngoại lệ cần owner, phạm vi, hạn hết hiệu lực và kế hoạch loại bỏ.

## 14. Ví dụ quy trình audit thay đổi sanitizer

Giả sử sản phẩm cần cho phép thuộc tính rel trên liên kết rich text. Thay đổi này có thể hợp lý, nhưng vẫn cần kiểm soát:

**Trước thay đổi**

- Ghi nhận policy version hiện tại và digest.
- Xác định endpoint và template sử dụng sanitizer.
- Xác định tag/attribute hiện được cho phép.
- Tạo change request mô tả nhu cầu và rủi ro.

**Review và kiểm thử**

- Reviewer xác nhận rel chỉ áp dụng trên a.
- Kiểm tra giá trị attribute được giới hạn hoặc chuẩn hóa theo yêu cầu.
- Chạy regression corpus cho event handler, URL scheme và markup lỗi.
- Kiểm tra DOM cuối trong browser.
- Lưu test run ID và artifact diff.

**Triển khai**

- Phát hành policy version mới có digest.
- Triển khai canary và xác nhận runtime version.
- Theo dõi số nội dung bị sanitize, lỗi render và cảnh báo XSS.
- Mở rộng deployment nếu kết quả phù hợp.

**Audit record**

- Actor, reviewer và approver.
- Change request và lý do.
- Version cũ/mới cùng diff reference.
- Test evidence và build ID.
- Environment, deployment ID và kết quả.
- Rollback reference nếu cần.

Ví dụ này minh họa rằng ngay cả một attribute tưởng nhỏ cũng phải có mục đích, giới hạn và bằng chứng rõ ràng.

## 15. Kiểm thử hệ thống audit

Không chỉ kiểm thử policy; cần kiểm thử chính cơ chế audit để bảo đảm không mất hoặc làm sai bằng chứng.

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Actor identity | Người dùng không xác thực hoặc service account sai | Không thể tạo thay đổi được chấp nhận |
| Approval | Thay đổi mức cao thiếu approver | Bị chặn hoặc chuyển theo emergency workflow |
| Version | Artifact không có version/digest | Không được triển khai theo policy |
| Diff | Field, constraint hoặc allowlist thay đổi | Diff chỉ ra chính xác nội dung thay đổi |
| Test evidence | Test chạy trên commit khác artifact | Pipeline phát hiện mismatch |
| Deployment | Một số instance chưa nhận policy mới | Trạng thái rollout không được đánh dấu hoàn tất |
| Runtime drift | Cấu hình bị sửa thủ công | Có cảnh báo và audit event |
| Audit integrity | Tài khoản deploy thử xóa record | Bị từ chối hoặc được ghi nhận bằng audit độc lập |
| Sensitive data | Diff hoặc metadata có secret/PII | Được redact hoặc không ghi |
| Rollback | Khôi phục version cũ | Có event liên kết version, lý do và xác minh |
| Emergency change | Hotfix thiếu review trước deployment | Có incident reference và review hồi cứu bắt buộc |
| Retention | Audit record hết thời hạn | Xử lý theo retention policy, có bằng chứng quản trị |

Kiểm tra cả đường ghi event, collector, storage, tìm kiếm, export và quyền truy cập. Một event được tạo trong ứng dụng nhưng bị drop ở collector vẫn tạo khoảng trống kiểm toán.

## 16. Danh sách rà soát khi triển khai

- Đã lập danh mục schema, sanitizer, encoder và policy có ảnh hưởng bảo mật chưa?
- Mỗi artifact có version hoặc định danh bất biến và digest không?
- Diff có nêu rõ field, type, constraint, allowlist và directive thay đổi không?
- Change request có lý do, phạm vi, owner và đánh giá tác động không?
- Có review độc lập và phân tách nhiệm vụ phù hợp với mức rủi ro không?
- Test evidence có gắn với đúng commit, build và artifact version không?
- Deployment có ghi environment, instance/region, actor và kết quả không?
- Runtime có thể xác nhận version policy đang thực sự áp dụng không?
- Có phát hiện drift hoặc thay đổi ngoài quy trình không?
- Audit trail có quyền truy cập, retention và tính toàn vẹn phù hợp không?
- Record có tránh chứa raw payload, secret và PII không cần thiết không?
- Rollback và emergency change có lưu đầy đủ lịch sử và review hồi cứu không?
- Có kiểm thử cơ chế audit từ producer tới storage và export không?

Audit thay đổi schema, sanitizer và policy giúp tổ chức biết chính xác ranh giới bảo mật đã thay đổi khi nào, bởi ai và với bằng chứng nào. Hãy version hóa artifact, lưu diff có ngữ nghĩa, gắn test/deployment evidence, bảo vệ audit trail và xác minh trạng thái runtime. Khi thay đổi có thể mở rộng dữ liệu được chấp nhận, cần review và kiểm thử tương xứng trước khi đưa vào production.
