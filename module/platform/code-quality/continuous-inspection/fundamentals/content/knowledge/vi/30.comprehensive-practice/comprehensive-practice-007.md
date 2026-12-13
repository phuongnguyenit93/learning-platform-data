# Xử lý một báo sai và ghi ngoại lệ có giới hạn

Trong continuous inspection, scanner có thể tạo finding mà sau khi kiểm tra source và ngữ cảnh thực tế, nhóm xác định rule đã báo nhầm. Đây là false positive. Nhóm cần xử lý finding đó để tránh lãng phí thời gian triage và làm giảm niềm tin vào công cụ. Tuy nhiên, việc đánh dấu false positive hoặc thêm suppression cũng có thể che mất một vấn đề thật nếu quyết định dựa trên phỏng đoán, phạm vi miễn trừ quá rộng hoặc không có thời hạn xem xét.

Quy trình đúng bắt đầu bằng việc xác minh finding, thu thập bằng chứng, phân biệt false positive với các quyết định khác, rồi tạo ngoại lệ có phạm vi hẹp và có thể truy vết. Ngoại lệ cần nêu finding/rule nào được miễn, ở đâu, trên nhánh hoặc module nào, vì sao, ai phê duyệt, biện pháp giảm thiểu nào vẫn áp dụng và khi nào phải xem xét lại. Sau khi triển khai suppression, nhóm phải chạy lại analysis để xác nhận chỉ finding đã được phê duyệt bị ảnh hưởng.

Bài thực hành này dùng một tình huống giả định: scanner báo một đường dữ liệu có vẻ đưa input không tin cậy tới SQL sink. Developer cho rằng giá trị đã được bind qua parameterized query và cảnh báo là false positive. Nhiệm vụ là kiểm tra lập luận đó, ghi quyết định có bằng chứng và tạo ngoại lệ giới hạn cho đúng finding nếu kết luận được xác nhận.

## 1. Kết quả cần đạt

Sau bài thực hành, người xử lý có thể:

- Xác định đúng finding, revision, rule, source location và analysis.
- Phân biệt false positive, not applicable, accepted risk, duplicate và unresolved.
- Kiểm tra data flow, code context và rule behavior bằng bằng chứng.
- Viết rationale đủ rõ để người khác review lại được.
- Tạo exception record có scope hẹp, owner, approver, mitigation và expiry.
- Chuyển quyết định sang cơ chế suppression mà scanner hỗ trợ.
- Xác minh suppression không làm mất các finding khác.
- Theo dõi ngoại lệ, tái đánh giá và thu hồi khi điều kiện thay đổi.

Kết quả cuối không chỉ là một finding biến mất khỏi dashboard. Kết quả cần gồm quyết định có thể kiểm toán, liên kết tới evidence và một ngoại lệ có giới hạn nếu thật sự cần.

## 2. Phân biệt các quyết định trước khi suppress

Không phải mọi finding mà developer không muốn sửa đều là false positive. Chọn sai loại quyết định có thể khiến rủi ro thật bị che đi.

| Quyết định | Ý nghĩa | Có cần ngoại lệ không? |
| --- | --- | --- |
| False positive | Finding không phản ánh vấn đề thực tế theo semantics của rule và code hiện tại. | Có thể cần suppression để scanner không tiếp tục báo cùng instance; phải có bằng chứng. |
| Not applicable | Rule không áp dụng cho thành phần hoặc ngữ cảnh cụ thể theo phạm vi policy. | Có thể cần ghi nhận phạm vi không áp dụng; phải bảo đảm scope hẹp. |
| Accepted risk | Vấn đề có thật nhưng người có thẩm quyền chấp nhận tạm thời hoặc có điều kiện. | Có; cần owner, rationale, mitigation, approver và expiry/review date. |
| Duplicate | Finding là bản ghi trùng với một issue đã được theo dõi. | Thường liên kết tới canonical issue; không dùng suppression để che instance độc lập. |
| Won't fix | Nhóm quyết định không sửa vì lý do đã được đánh giá. | Đây không đồng nghĩa false positive; cần policy và phê duyệt phù hợp. |
| Needs investigation | Chưa đủ dữ liệu để xác nhận hoặc bác bỏ finding. | Chưa được suppress; tiếp tục điều tra hoặc áp dụng quy trình xử lý tạm thời được duyệt. |

### 2.1. False positive

False positive nghĩa là cảnh báo không đúng trong code context hiện tại. Ví dụ, rule nhận diện chuỗi SQL được nối bằng toán tử cộng nhưng không hiểu rằng giá trị đó chỉ là tên bảng lấy từ một allowlist bất biến, còn dữ liệu người dùng được bind qua parameterized query. Tuy vậy, chỉ nói “đầu vào đã validate” chưa đủ. Cần xác minh đúng luồng dữ liệu và sink.

### 2.2. Accepted risk

Accepted risk nghĩa là finding phản ánh một vấn đề thật nhưng tổ chức chấp nhận rủi ro theo một quyết định có thẩm quyền. Ví dụ, một endpoint nội bộ chỉ truy cập được trong mạng giới hạn nhưng vẫn có một thiếu sót kiểm soát; nhóm chấp nhận tạm thời trong lúc chờ thay đổi kiến trúc. Đây không phải false positive.

### 2.3. Not applicable

Not applicable phù hợp khi điều kiện áp dụng của rule không tồn tại trong scope cụ thể. Ví dụ, một rule yêu cầu kiểm tra servlet endpoint được gán nhầm cho module chỉ chứa DTO và không có endpoint. Không dùng not applicable để miễn trừ toàn bộ module nếu sau này module có thể bổ sung endpoint.

### 2.4. Needs investigation

Nếu chưa biết framework wrapper có parameterize query hay không, chưa truy được source tới sink hoặc chưa xác minh runtime behavior, giữ trạng thái cần điều tra. Không biến sự thiếu bằng chứng thành kết luận false positive.

## 3. Tình huống thực hành

Scanner tạo một finding có thông tin giả định như sau:

~~~text
Project: billing-service
Branch: pull-request/482
Revision: 7c91a4e
Analysis: analysis-2026-12-13-482
Rule: SEC-INPUT-017
Type: SQL injection
Severity: High
File: src/main/java/com/acme/billing/InvoiceRepository.java
Symbol: InvoiceRepository.findByStatus
Line: 86
Issue: ISSUE-4821
Status: Open
~~~

Developer nhận định finding là false positive vì:

- Giá trị trạng thái được lấy từ enum nội bộ, không phải chuỗi tùy ý từ request.
- Giá trị được truyền làm bind parameter.
- Tên cột và thứ tự sắp xếp được chọn từ một allowlist cố định.
- Scanner không nhận diện wrapper QueryExecutor.bind(...) là API parameterization.

Đây mới là giả thuyết. Người triage cần kiểm tra source code, wrapper implementation, call path, rule behavior và bằng chứng analysis trước khi quyết định.

## 4. Bước 1 — Xác minh finding và nguồn dữ liệu

Trước khi xem code, xác nhận finding thuộc đúng project và revision. Một dashboard có thể hiển thị issue từ branch cũ hoặc analysis chưa hoàn tất.

Kiểm tra:

- Project key và repository.
- Branch hoặc pull request.
- Commit SHA.
- Analysis ID và trạng thái completed.
- Rule key, rule description và analyzer version.
- Severity/type và issue status.
- File path, symbol và line range.
- Fingerprint hoặc native issue key nếu có.
- Profile và rule parameters được áp dụng.

Lưu liên kết tới finding và report gốc. Nếu analysis stale hoặc source scope không đúng, yêu cầu chạy lại trước khi đưa ra kết luận.

### 4.1. Kiểm tra finding có còn tồn tại

Mở revision được scanner phân tích, không chỉ xem working tree hiện tại. Xác nhận file và symbol còn tồn tại tại commit đó. Nếu developer đã push một commit sửa sau analysis, chạy lại scan trên head revision mới.

### 4.2. Kiểm tra rule đang thực thi

Đọc rule description, input assumptions, supported framework và known limitations. Xác minh rule key không bị thay đổi do analyzer upgrade và parameter có đang ở giá trị dự kiến.

Một rule có thể cố ý cảnh báo theo hướng conservative vì không thể chứng minh an toàn qua một abstraction tùy chỉnh. Khi đó, việc scanner không hiểu wrapper chưa tự động chứng minh finding là false positive; cần kiểm tra wrapper và cấu hình model.

## 5. Bước 2 — Thu thập bằng chứng kỹ thuật

Một quyết định false positive cần evidence đủ để người review độc lập kiểm tra. Không dựa vào câu trả lời ngắn của người viết code hoặc một comment trong PR.

### 5.1. Kiểm tra source-to-sink flow

Với finding security, lần theo:

1. Source: dữ liệu bắt đầu từ đâu?
2. Transform: dữ liệu được parse, validate, encode hoặc chuyển kiểu như thế nào?
3. Control: có allowlist, authorization hoặc parameter binding không?
4. Sink: dữ liệu đi vào API nhạy cảm nào?
5. Context: API được gọi trong transaction, framework hoặc runtime context nào?

Đối với SQL injection, phân biệt rõ:

- Query structure: cú pháp SQL, tên bảng/cột, toán tử hoặc fragment.
- Query value: giá trị dữ liệu được bind qua parameter.

Parameterized query bảo vệ query value khi dùng đúng cách. Nó không tự động làm an toàn identifier hoặc SQL fragment được nối trực tiếp. Identifier thường cần allowlist cố định hoặc API query builder có semantics rõ.

### 5.2. Kiểm tra wrapper và abstraction

Nếu dự án có wrapper riêng như QueryExecutor.bind(...), xem implementation của wrapper:

- Có dùng prepared statement hoặc API parameter binding thực sự không?
- Giá trị được truyền vào có trở thành bind parameter không?
- Có nhánh fallback nhận chuỗi SQL được nối không?
- Có overload khác không an toàn không?
- Wrapper có được dùng nhất quán ở call site này không?

Nếu có thể, tạo unit/integration test xác nhận giá trị đầu vào đặc biệt được truyền như data, không trở thành cú pháp truy vấn.

### 5.3. Kiểm tra allowlist

Nếu lập luận dựa trên allowlist, xác minh:

- Allowlist có tập giá trị hữu hạn, được kiểm soát không?
- Giá trị có thể bị người dùng sửa qua config hoặc request không?
- Có fallback nhận giá trị bất kỳ không?
- Có default an toàn khi giá trị không hợp lệ không?
- Các nhánh code khác có bỏ qua allowlist không?

Một comment nói “đây là enum nội bộ” không đủ nếu enum được tạo từ input bên ngoài hoặc được ánh xạ không an toàn.

### 5.4. Bằng chứng phù hợp

Có thể đính kèm:

- Link tới commit và code lines.
- Implementation của wrapper.
- Unit/integration test.
- API documentation của framework.
- Rule documentation và supported model.
- Reproduction hoặc test case chứng minh input không thể thay đổi query structure.
- Kết quả analysis trên revision đã xác minh.

Không đưa credential, dữ liệu khách hàng hoặc payload nhạy cảm vào exception record. Nếu evidence có dữ liệu hạn chế, lưu ở hệ thống được phân quyền và chỉ tham chiếu.

## 6. Bước 3 — Đưa ra kết luận có căn cứ

Sau khi thu thập evidence, ghi rõ conclusion và reasoning.

Ví dụ kết luận false positive trong tình huống giả định:

~~~text
Conclusion: False positive for this finding instance.

Evidence:
- The status value is selected from a closed internal enum.
- The value is passed to QueryExecutor.bind(...).
- QueryExecutor uses PreparedStatement parameters for values.
- Dynamic column identifiers are selected from a fixed allowlist.
- No user-controlled string is concatenated into the SQL structure.
- An integration test verifies that special characters remain data.

Limitation:
- The scanner does not model QueryExecutor.bind as a parameter-binding API.
- This conclusion applies only to this call path and current wrapper implementation.
~~~

Kết luận này không nói rằng mọi lời gọi QueryExecutor đều an toàn. Nó chỉ áp dụng cho finding instance và call path đã kiểm tra. Nếu wrapper thay đổi, kết luận phải được xem xét lại.

### 6.1. Khi bằng chứng chưa đủ

Ghi Needs investigation, chỉ định owner và thời hạn. Có thể yêu cầu security reviewer hoặc người hiểu framework xem xét. Không thêm suppression tạm thời chỉ để pipeline xanh.

Nếu quy trình phát hành cần quyết định trước khi điều tra xong, sử dụng cơ chế risk acceptance khẩn cấp đã được tổ chức phê duyệt; ghi rõ đó là accepted risk tạm thời, không phải false positive.

### 6.2. Khi finding là vấn đề thật

Nếu data flow có thể bị kiểm soát từ bên ngoài, wrapper có nhánh nối chuỗi hoặc allowlist có thể bị bypass, finding là valid. Tạo remediation task, chọn priority theo risk và không suppress. Nếu cần trì hoãn sửa, dùng accepted risk với mitigation và expiry.

## 7. Bước 4 — Xác định phạm vi ngoại lệ

Khi false positive được xác nhận, chọn phạm vi nhỏ nhất đủ để ngăn cảnh báo lặp lại cho đúng instance.

Các mức scope thường gặp, từ hẹp đến rộng:

1. Một finding instance cụ thể.
2. Một symbol hoặc method cụ thể.
3. Một file cụ thể.
4. Một rule trên một path pattern hẹp.
5. Một module hoặc project.
6. Toàn bộ rule/profile trên nhiều project.

Ưu tiên mức hẹp nhất mà công cụ hỗ trợ. Ngoại lệ càng rộng, càng nhiều code path có thể bị bỏ qua trong tương lai.

### 7.1. Scope theo finding identity

Nếu scanner hỗ trợ suppression theo issue key/fingerprint ổn định, ưu tiên dùng cho finding instance đã được triage. Cần kiểm tra cách công cụ xử lý issue sau rename/refactor; suppression theo fingerprint có thể không còn khớp nếu identity thay đổi.

### 7.2. Scope theo file hoặc path

Chỉ dùng khi finding instance không có suppression key phù hợp. Path phải cụ thể và có kiểm tra pattern. Tránh wildcard rộng như src/main/** hoặc toàn bộ package nếu chỉ một method có false positive.

### 7.3. Scope theo rule

Không tắt toàn rule chỉ vì một finding false positive. Nếu rule có vấn đề hệ thống với một framework, cần:

- Bằng chứng từ nhiều finding đại diện.
- Phân tích false positive rate.
- Đánh giá những trường hợp thật rule đang phát hiện.
- Phê duyệt từ policy/rule owner.
- Kiểm soát bù trừ và kế hoạch sửa model.
- Phạm vi module/framework chính xác và thời hạn xem xét.

### 7.4. Scope theo branch

Nếu suppression chỉ áp dụng cho nhánh maintenance hoặc release branch, ghi rõ branch pattern và ngày kết thúc. Không mặc định ngoại lệ trên feature branch tự động áp dụng cho main hoặc mọi branch khác.

## 8. Bước 5 — Tạo exception record

Exception record là quyết định có cấu trúc, không chỉ là comment “false positive”. Nó cần cho biết ai quyết định, vì sao, áp dụng ở đâu, trong bao lâu và điều gì khiến quyết định hết hiệu lực.

### 8.1. Các trường bắt buộc

| Trường | Nội dung |
| --- | --- |
| Exception ID | Định danh duy nhất. |
| Finding reference | Issue key, fingerprint, rule và analysis liên quan. |
| Classification | False positive, not applicable hoặc accepted risk. |
| Rationale | Lý do cụ thể, không dùng mô tả chung chung. |
| Evidence | Code, test, report hoặc tài liệu chứng minh. |
| Scope | Project, module, branch, path, symbol hoặc finding instance. |
| Suppression mechanism | Cách triển khai trong scanner/CI. |
| Owner | Người chịu trách nhiệm theo dõi. |
| Approver | Người có thẩm quyền phê duyệt. |
| Mitigation | Kiểm soát còn lại hoặc biện pháp giảm thiểu. |
| Created/approved/effective time | Thời điểm tạo, duyệt và bắt đầu áp dụng. |
| Review/expiry date | Ngày xem xét lại và ngày hết hiệu lực. |
| Reopen conditions | Điều kiện làm ngoại lệ phải được xem xét lại. |
| Status | Draft, pending, approved, active, expired, revoked hoặc superseded. |

### 8.2. Mẫu exception record

~~~yaml
exception:
  id: EXC-2026-0048
  classification: false-positive
  finding:
    project: billing-service
    issue_key: ISSUE-4821
    rule_key: SEC-INPUT-017
    analysis_id: analysis-2026-12-13-482
    revision: 7c91a4e
    file: src/main/java/com/acme/billing/InvoiceRepository.java
    symbol: InvoiceRepository.findByStatus
  rationale:
    summary: >
      This finding instance is a false positive because query values are
      bound through the verified PreparedStatement wrapper and dynamic
      identifiers are selected from a fixed allowlist.
    evidence:
      - commit: 7c91a4e
      - test: InvoiceRepositorySecurityTest
      - wrapper: QueryExecutor.bind
  scope:
    project: billing-service
    branch: main
    path: src/main/java/com/acme/billing/InvoiceRepository.java
    symbol: InvoiceRepository.findByStatus
    finding_instance_only: true
  ownership:
    owner: billing-team
    approver: application-security
  mitigation:
    - "Keep parameter binding for all query values."
    - "Keep dynamic identifiers restricted to the approved enum allowlist."
    - "Retain the integration test for special-character input."
  timing:
    created_at: 2026-12-13T10:00:00Z
    approved_at: 2026-12-13T12:00:00Z
    effective_from: 2026-12-13T13:00:00Z
    review_at: 2027-03-13T00:00:00Z
    expires_at: 2027-03-20T00:00:00Z
  status: active
~~~

Đây là ví dụ minh họa, không phải schema mặc định của scanner. Tên field và định dạng cần phù hợp với hệ thống exception registry của tổ chức. Không ghi false-positive nếu chưa hoàn thành xác minh.

### 8.3. Owner và approver phải rõ

Owner chịu trách nhiệm theo dõi ngoại lệ, bảo đảm mitigation còn đúng và thực hiện review trước expiry. Approver chịu trách nhiệm cho quyết định theo quyền hạn policy.

Với finding security High/Critical, người đề xuất không nên là người duy nhất phê duyệt. Dùng separation of duties theo quy trình nội bộ. Ngoại lệ cho code smell mức thấp có thể dùng quy trình nhẹ hơn nếu policy cho phép.

## 9. Bước 6 — Chọn expiry và điều kiện tái đánh giá

Ngoại lệ false positive cũng cần được xem xét lại vì code, rule, framework và analyzer có thể thay đổi. Ngoại lệ vĩnh viễn dễ trở thành suppression lỗi thời.

### 9.1. Phân biệt review date và expiry date

- Review date: ngày owner phải kiểm tra lại evidence và scope.
- Expiry date: thời điểm ngoại lệ tự hết hiệu lực hoặc không còn được áp dụng nếu chưa gia hạn.

Review date có thể đến trước expiry. Nếu ngoại lệ là tạm thời, nên có cả hai. Với một false positive ổn định, policy có thể cho phép thời hạn dài hơn nhưng vẫn cần review khi rule/analyzer hoặc code path thay đổi.

### 9.2. Chọn thời hạn theo rủi ro và độ ổn định

Không có một thời hạn đúng cho mọi trường hợp. Cân nhắc:

- Severity/risk của rule.
- Độ chắc chắn của bằng chứng.
- Mức độ ổn định của wrapper/framework.
- Tần suất code path được sửa.
- Khả năng scanner hỗ trợ custom model.
- Mức độ dễ phát hiện nếu điều kiện an toàn bị thay đổi.

Một ngoại lệ cho finding security nghiêm trọng cần review thường xuyên hơn một finding style ít rủi ro. Nếu suppression dựa trên implementation wrapper, thay đổi wrapper phải kích hoạt review ngay cả khi chưa tới lịch.

### 9.3. Điều kiện hết hiệu lực sớm

Ngoại lệ cần được xem xét lại khi:

- File hoặc method được refactor/rename.
- Wrapper hoặc API được thay đổi.
- Rule/analyzer version thay đổi semantics.
- Source scope hoặc project key thay đổi.
- Allowlist được mở rộng hoặc chuyển sang nguồn động.
- Test bảo vệ bị xóa hoặc không còn chạy.
- Finding tái xuất hiện ở code path khác.
- Owner rời nhóm hoặc không còn chịu trách nhiệm.
- Mitigation không còn được duy trì.

Không chờ tới expiry nếu evidence gốc đã thay đổi.

## 10. Bước 7 — Triển khai suppression an toàn

Sau khi exception được phê duyệt, chuyển quyết định vào cơ chế mà scanner hỗ trợ. Cách triển khai cụ thể phụ thuộc sản phẩm: issue status, suppression annotation, configuration file, server-side exception hoặc CI filter.

### 10.1. Chọn cơ chế phù hợp

Ưu tiên cơ chế:

- Có scope hẹp và có thể review trong code/config.
- Gắn với finding identity nếu identity ổn định.
- Có owner, rationale và expiry hoặc liên kết tới registry.
- Có audit event.
- Có thể kiểm tra bằng automated validation.

Nếu scanner không hỗ trợ expiry hoặc owner metadata, lưu chúng trong exception registry và xây bước kiểm tra hết hạn ở CI/governance workflow.

### 10.2. Không dùng comment suppression thiếu lý do

Một annotation không nên chỉ có dạng:

~~~java
// NOSONAR
~~~

Comment này không cho biết finding nào được miễn, ai duyệt, vì sao và đến khi nào. Nếu bắt buộc dùng inline suppression, hãy theo convention có thể parse và liên kết tới exception ID, ví dụ:

~~~java
// Suppression: EXC-2026-0048
// Reason: verified parameter binding; review by 2027-03-13
~~~

Ví dụ chỉ minh họa. Chỉ dùng cú pháp annotation/comment mà scanner hỗ trợ và policy đã phê duyệt. Không tự đặt cú pháp khiến công cụ bỏ qua code ngoài dự kiến.

### 10.3. Kiểm tra phạm vi suppression

Sau khi áp dụng:

- Xác nhận finding được phê duyệt không còn block gate theo đúng cơ chế.
- Xác nhận finding khác cùng rule vẫn được phát hiện.
- Xác nhận suppression không áp dụng cho file/method/branch ngoài scope.
- Kiểm tra generated/test source và exclusions không bị ảnh hưởng ngoài ý muốn.
- Lưu config revision và analysis ID sau thay đổi.

Không kết luận thành công chỉ vì số finding giảm. Phải chứng minh finding mục tiêu được xử lý đúng và rule vẫn hoạt động với các trường hợp khác.

## 11. Bước 8 — Xác minh bằng test và analysis

Suppression chỉ là một phần của kết quả. Cần xác nhận code path vẫn an toàn và công cụ không mất khả năng phát hiện vấn đề khác.

### 11.1. Test behavior

Trong tình huống SQL giả định:

- Kiểm tra query value có chứa ký tự đặc biệt vẫn được bind như data.
- Kiểm tra giá trị identifier ngoài allowlist bị từ chối.
- Kiểm tra nhánh fallback không nối chuỗi input.
- Kiểm tra wrapper được dùng ở tất cả call sites liên quan.
- Kiểm tra test thực sự chạy trong CI và report hợp lệ.

### 11.2. Test scanner

Chuẩn bị fixture hoặc code path tương đương:

- Positive case: input không tin cậy được nối trực tiếp vào SQL structure phải bị phát hiện.
- Negative case: query parameterized qua wrapper đã xác minh không nên tạo finding tương ứng.
- Boundary case: identifier động ngoài allowlist phải bị phát hiện hoặc bị chặn bởi validation.

Nếu scanner chưa hiểu wrapper, negative case có thể tiếp tục báo. Khi đó cần đánh giá custom model hoặc mapping rule thay vì mở rộng suppression sang mọi call site.

### 11.3. Chạy lại analysis

Sau khi cấu hình suppression:

1. Chạy scan trên đúng revision.
2. Xác minh project/branch/commit và analysis ID.
3. Xác nhận finding mục tiêu được xử lý theo exception.
4. Xác nhận các finding khác vẫn hiện diện.
5. Kiểm tra quality gate và trạng thái import.
6. Lưu report và config revision làm evidence.

Nếu finding vẫn xuất hiện, đừng tiếp tục mở rộng suppression ngay. Kiểm tra fingerprint, path, branch và cơ chế suppression có khớp với instance hiện tại không.

## 12. Xử lý ngoại lệ khi code thay đổi

Ngoại lệ không nên tự động theo mọi code mới chỉ vì file hoặc rule key giống nhau.

### 12.1. Refactor trong cùng file

Nếu method được tách hoặc gộp, suppression theo line có thể trỏ sai. Review code context và cập nhật exception scope. Nếu finding instance đã thay đổi đáng kể, tạo finding relation mới và triage lại.

### 12.2. Rename hoặc move file

Kiểm tra SCM history và scanner fingerprint. Chỉ chuyển ngoại lệ nếu chứng minh code path vẫn là instance đã được duyệt và evidence còn đúng. Ghi old path/new path và commit move.

### 12.3. Thay wrapper hoặc framework

Nếu wrapper QueryExecutor.bind được thay implementation, kiểm tra lại parameter binding. Ngoại lệ dựa trên wrapper cũ phải tạm ngừng hoặc được review trước khi áp dụng cho wrapper mới.

### 12.4. Thay rule hoặc analyzer

Rule mới có thể kiểm tra thêm điều kiện mà rule cũ không có. Không tự động chuyển suppression sang rule mới. Tạo mapping, chạy fixtures và phê duyệt lại nếu semantics khác.

## 13. Theo dõi và thu hồi ngoại lệ

Exception registry cần được review định kỳ. Một ngoại lệ active phải có owner, trạng thái và ngày review rõ ràng.

### 13.1. Dashboard ngoại lệ

Theo dõi:

- Số exception active theo loại và severity.
- Exception sắp tới review/expiry.
- Exception quá hạn.
- Exception không có owner hoặc approver.
- Exception có mitigation chưa được xác minh.
- Exception liên quan rule/analyzer đã nâng cấp.
- Finding tái xuất hiện sau khi được suppress.
- Tỷ lệ ngoại lệ được gia hạn và lý do gia hạn.

### 13.2. Gia hạn ngoại lệ

Gia hạn là một quyết định mới, không chỉ thay ngày hết hạn. Owner cần:

1. Xác minh finding vẫn là false positive hoặc accepted risk vẫn được chấp nhận.
2. Kiểm tra code context, rule và mitigation hiện tại.
3. Cung cấp evidence mới nếu có thay đổi.
4. Đề xuất thời hạn mới và lý do.
5. Xin phê duyệt theo mức rủi ro.
6. Ghi event gia hạn và ngày hiệu lực.

Không gia hạn tự động chỉ vì ngoại lệ chưa được xử lý.

### 13.3. Thu hồi ngoại lệ

Thu hồi khi:

- Code path không còn đáp ứng rationale.
- Finding được xác nhận là vấn đề thật.
- Mitigation bị loại bỏ.
- Ngoại lệ hết hạn mà không được gia hạn.
- Scope không còn hợp lệ.
- Rule/analyzer mới đã giải quyết false positive.
- Owner/approver yêu cầu dừng.

Sau thu hồi, xóa suppression khỏi cấu hình đang hoạt động theo quy trình, chạy lại analysis và xác nhận rule phát hiện đúng các trường hợp cần thiết. Giữ lịch sử exception ở trạng thái revoked/expired, không xóa record.

## 14. Ví dụ thực hành từ đầu tới cuối

### 14.1. Tiếp nhận

Developer mở ticket SEC-4821 cho finding ISSUE-4821, rule SEC-INPUT-017, trong InvoiceRepository.findByStatus. Họ đề nghị đánh dấu false positive vì wrapper bind parameter.

### 14.2. Xác minh

Reviewer lấy đúng commit 7c91a4e, đọc rule description, theo dõi input từ enum nội bộ tới repository method và kiểm tra implementation QueryExecutor.bind. Code dùng PreparedStatement cho giá trị; identifier được chọn từ allowlist hằng. Integration test kiểm tra ký tự đặc biệt.

### 14.3. Kết luận

Application Security reviewer xác nhận false positive cho đúng finding instance. Kết luận ghi rõ wrapper version và giới hạn áp dụng. Reviewer nhắc rằng các call site khác phải được triage riêng.

### 14.4. Phê duyệt ngoại lệ

Billing team làm owner. Application Security làm approver. Exception có scope một project, một branch, một file, một symbol và một finding instance. Review date đặt trước expiry. Mitigation yêu cầu giữ parameter binding, allowlist và integration test.

### 14.5. Triển khai

Platform owner áp dụng suppression theo issue identity nếu scanner hỗ trợ. Nếu chỉ hỗ trợ annotation, dùng convention có exception ID và kiểm tra parser. Config revision được lưu trong change record.

### 14.6. Xác minh

Chạy analysis mới trên cùng revision. Finding mục tiêu không còn làm gate fail; positive fixture với SQL concatenation vẫn được phát hiện; finding khác cùng rule vẫn xuất hiện. Report và test evidence được gắn vào exception record.

### 14.7. Theo dõi

Trước review date, owner xác minh wrapper và test vẫn giữ nguyên. Nếu framework hoặc wrapper đổi, review sớm. Nếu rule mới hiểu wrapper, thu hồi suppression và xác nhận finding không còn xuất hiện tự nhiên.

## 15. Mẫu comment triage và quyết định

Một comment triage nên ngắn nhưng đủ dữ liệu:

~~~text
Classification: False positive
Finding: ISSUE-4821
Rule: SEC-INPUT-017
Analysis/revision: analysis-2026-12-13-482 / 7c91a4e

Reason:
The query value is bound through the verified PreparedStatement wrapper.
Dynamic identifiers are selected from a fixed allowlist.

Evidence:
- QueryExecutor.bind implementation
- InvoiceRepositorySecurityTest
- Positive/negative scanner fixture results

Scope:
This finding instance in InvoiceRepository.findByStatus only.

Exception:
EXC-2026-0048
Owner: billing-team
Approver: application-security
Review: 2027-03-13
Expiry: 2027-03-20
~~~

Không dùng comment này thay cho exception registry nếu tổ chức yêu cầu record tập trung. Comment nên liên kết tới record có thẩm quyền.

## 16. Các lỗi thường gặp

**Đánh dấu false positive vì developer khẳng định code an toàn:** lời khẳng định chưa phải evidence. Kiểm tra data flow, API semantics và test.

**Nhầm accepted risk với false positive:** vấn đề thật vẫn tồn tại và cần risk owner chấp nhận. Ghi đúng classification.

**Suppress toàn rule vì một finding:** làm mất các phát hiện hợp lệ khác. Dùng scope hẹp hoặc sửa model/rule nếu vấn đề có tính hệ thống.

**Dùng wildcard rộng:** ngoại lệ có thể áp dụng cho code mới chưa được review. Kiểm tra pattern và số file/method bị ảnh hưởng.

**Không có expiry hoặc review date:** suppression có thể tồn tại vô thời hạn. Gán owner và lịch xem xét.

**Không có approver độc lập cho finding nghiêm trọng:** quyết định thiếu kiểm soát. Áp dụng separation of duties theo policy.

**Chỉ lưu comment, không có exception ID:** khó tìm và audit. Liên kết với registry có cấu trúc.

**Không kiểm tra suppression sau refactor:** fingerprint/path có thể đổi hoặc suppression trỏ sai. Review khi code context thay đổi.

**Coi finding biến mất là đã xử lý:** có thể scanner không phân tích file hoặc rule bị tắt. Xác minh source scope và positive fixture.

**Gia hạn ngoại lệ tự động:** mitigation có thể đã lỗi thời. Yêu cầu review và phê duyệt lại.

**Xóa record khi thu hồi:** làm mất lịch sử quyết định. Giữ record với trạng thái revoked/expired.

## 17. Checklist xử lý một false positive có ngoại lệ giới hạn

- [ ] Finding thuộc đúng project, branch, revision và analysis completed.
- [ ] Rule key, description, parameters và analyzer version đã được xác minh.
- [ ] Source location và code context khớp finding.
- [ ] Data flow/source-to-sink hoặc điều kiện rule đã được kiểm tra.
- [ ] Wrapper/framework/allowlist được xác minh từ implementation và test.
- [ ] Có evidence cụ thể, không chỉ có nhận định của developer.
- [ ] Finding được phân loại đúng: false positive, not applicable, accepted risk, duplicate hoặc needs investigation.
- [ ] Phạm vi exception nhỏ nhất có thể.
- [ ] Exception ID và finding reference được lưu.
- [ ] Rationale nêu rõ lý do và giới hạn áp dụng.
- [ ] Owner, approver và separation of duties phù hợp.
- [ ] Mitigation và test bảo vệ được xác định.
- [ ] Effective time, review date và expiry date được ghi.
- [ ] Reopen conditions khi code/rule/framework thay đổi được nêu.
- [ ] Suppression dùng cơ chế được scanner hỗ trợ.
- [ ] Không tắt toàn rule/profile hoặc mở rộng path ngoài phê duyệt.
- [ ] Analysis sau suppression xác nhận finding mục tiêu được xử lý.
- [ ] Positive fixture và finding khác cùng rule vẫn được phát hiện.
- [ ] Exception được theo dõi, gia hạn hoặc thu hồi có kiểm soát.
- [ ] Audit record giữ evidence và lịch sử trạng thái.

Một false positive chỉ nên được miễn trừ sau khi đã xác minh bằng evidence và được ghi thành quyết định có phạm vi rõ. Exception record cần giữ finding reference, rationale, owner, approver, mitigation, thời điểm hiệu lực và expiry. Sau khi áp dụng suppression, nhóm phải chứng minh đúng finding mục tiêu được xử lý trong khi các trường hợp hợp lệ khác vẫn được phát hiện. Cách làm này giảm nhiễu cho developer mà vẫn giữ độ tin cậy của rule, quality profile và quality gate.
