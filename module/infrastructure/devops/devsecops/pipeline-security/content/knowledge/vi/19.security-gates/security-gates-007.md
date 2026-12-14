# Phân biệt fail-open, fail-closed và cách xử lý khi công cụ lỗi

Pipeline CI/CD phụ thuộc vào nhiều công cụ để xác minh source, dependency, artifact và môi trường triển khai. Scanner có thể kiểm tra lỗ hổng; secret detector tìm credential bị lộ; verifier xác minh chữ ký và provenance; policy engine quyết định quyền phát hành; registry cung cấp package; identity provider cấp workload token. Bất kỳ công cụ nào trong chuỗi này cũng có thể timeout, mất kết nối, trả kết quả không đầy đủ hoặc bị xâm nhập.

Khi công cụ lỗi, pipeline phải có quyết định được thiết kế trước. **Fail-open** cho phép luồng tiếp tục khi một kiểm tra không thực hiện được. **Fail-closed** từ chối hành động hoặc giữ luồng ở trạng thái không cấp quyền cho đến khi kiểm tra hoàn tất. Hai cách xử lý đều có chi phí: fail-open có thể đưa artifact chưa được xác minh vào môi trường tin cậy; fail-closed có thể làm gián đoạn phát hành khi một dịch vụ phụ trợ gặp sự cố.

Không nên chọn một chế độ duy nhất cho mọi công cụ và mọi giai đoạn. Cần phân loại từng dependency theo rủi ro, xác định hành động bị bảo vệ, mức độ bắt buộc của bằng chứng, giới hạn thời gian chờ, khả năng dùng evidence đã lưu, quy trình ngoại lệ và người có thẩm quyền. Với hành động nhạy cảm như ký release, publish artifact, cấp credential production hoặc deploy, thiếu kết quả xác minh phải được xử lý như chưa đủ điều kiện. Với một kiểm tra advisory không ảnh hưởng trust boundary, pipeline có thể tiếp tục trong phạm vi được phê duyệt và phải ghi nhận việc thiếu dữ liệu.

Bài học này hướng dẫn phân biệt fail-open và fail-closed, thiết kế hành vi khi scanner hoặc dịch vụ phụ trợ lỗi, kiểm soát retry/circuit breaker, sử dụng evidence gần nhất, xử lý ngoại lệ khẩn cấp, ghi audit và kiểm thử các tình huống lỗi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích fail-open, fail-closed và fail-safe trong bối cảnh CI/CD.
- Xác định hành động, tài sản và trust boundary bị ảnh hưởng khi một công cụ lỗi.
- Phân biệt lỗi kỹ thuật, kết quả âm tính, kết quả không đầy đủ và dấu hiệu compromise.
- Xây dựng ma trận xử lý theo mức độ bắt buộc và rủi ro của từng công cụ.
- Thiết kế retry, timeout, circuit breaker và fallback có giới hạn.
- Đánh giá khi nào evidence đã lưu còn đủ mới và có thể sử dụng.
- Xử lý lỗi scanner, registry, identity provider, policy engine và signing service.
- Thiết kế ngoại lệ khẩn cấp có phạm vi, thời hạn, phê duyệt và audit.
- Ngăn trạng thái lỗi bị ánh xạ nhầm thành pass.
- Kiểm thử các đường fail-open, fail-closed, partial result, recovery và bypass.

## 1. Khái niệm fail-open và fail-closed

### Fail-open

Fail-open là hành vi cho phép một hành động tiếp tục khi một thành phần kiểm tra hoặc enforcement không thể đưa ra kết quả. Ví dụ, scanner không truy cập được nên workflow bỏ qua scan và vẫn publish artifact.

Fail-open có thể được chấp nhận với một số kiểm tra không bắt buộc, khi tổ chức đã đánh giá rủi ro và giới hạn phạm vi. Ví dụ, một nguồn advisory phụ trợ không khả dụng có thể chỉ làm mất thông tin khuyến nghị trong khi các gate bắt buộc khác vẫn hoạt động. Tuy nhiên, không được dùng fail-open mặc định cho kiểm tra xác thực artifact, provenance, chữ ký, quyền truy cập hoặc điều kiện phát hành production.

Rủi ro chính là pipeline có thể hiểu nhầm “không có kết quả” thành “không có vấn đề”. Scanner không trả finding vì scanner không chạy không có nghĩa artifact sạch.

### Fail-closed

Fail-closed là hành vi từ chối hành động hoặc không cấp quyền khi một kiểm tra bắt buộc không thể hoàn tất hoặc không thể xác minh kết quả. Ví dụ, verifier không truy cập được trust root thì release gate không cấp signing/publish credential.

Fail-closed bảo vệ trust boundary vì thiếu bằng chứng không được coi là đạt. Pipeline có thể chuyển sang trạng thái chờ để công cụ phục hồi, hoặc chặn khi hết thời hạn xử lý hay khi integrity bị nghi ngờ.

Fail-closed không nhất thiết có nghĩa kết thúc toàn bộ workflow ngay lập tức. Có thể pause, retry có giới hạn hoặc chờ approval; điểm quan trọng là hành động được bảo vệ không được thực hiện cho đến khi điều kiện an toàn được chứng minh.

### Fail-safe và fail-secure

Hai khái niệm này thường được dùng gần với fail-closed nhưng cần hiểu theo mục tiêu:

- **Fail-safe:** khi lỗi, hệ thống chuyển sang trạng thái giảm nguy cơ gây hại.
- **Fail-secure:** khi lỗi, quyền truy cập hoặc hành động nhạy cảm bị từ chối nếu không thể xác minh.

Trong pipeline, fail-secure thường áp dụng cho cấp credential, publish, signing, promotion và deploy. Fail-safe có thể áp dụng cho điều khiển rollout, ví dụ dừng mở rộng deployment khi health check không xác định được trạng thái.

### Không có một chế độ phù hợp cho mọi bước

| Tình huống | Hướng xử lý thường dùng | Lý do |
|---|---|---|
| Verifier chữ ký/provenance lỗi trước release | Fail-closed | Không chứng minh được nguồn gốc và tính toàn vẹn |
| Secret scanner bắt buộc không chạy | Fail-closed hoặc pause | Không có bằng chứng source/artifact đã được kiểm tra |
| Advisory feed phụ trợ lỗi, các nguồn bắt buộc vẫn có | Có thể fail-open có điều kiện | Thiếu thông tin bổ sung, không phải toàn bộ kiểm tra |
| Policy engine cấp quyền production lỗi | Fail-closed | Không thể xác minh quyền và điều kiện triển khai |
| Metrics dashboard lỗi | Fail-open có giám sát | Dashboard không phải enforcement point |
| Registry không thể xác minh digest | Fail-closed | Không bảo đảm artifact consumer nhận đúng nội dung |
| Test report bắt buộc bị thiếu | Pause hoặc block | Thiếu bằng chứng chất lượng |
| Notification service lỗi sau khi gate đã quyết định | Có thể tiếp tục, ghi lại và cảnh báo | Notification không quyết định quyền |

Bảng này là điểm khởi đầu. Policy thực tế cần xét loại artifact, môi trường, tác động của hành động và các kiểm soát độc lập còn hoạt động.

## 2. Phân loại công cụ và hành động được bảo vệ

### Xác định vai trò của từng công cụ

Trước khi quyết định fail mode, lập inventory các dịch vụ pipeline sử dụng:

| Công cụ/dịch vụ | Vai trò | Hành động có thể bị ảnh hưởng |
|---|---|---|
| SAST/SCA scanner | Phân tích source và dependency | Merge, build, release |
| Secret scanner | Phát hiện credential trong source/artifact | Merge, publish, deploy |
| Container/IaC scanner | Đánh giá image và cấu hình triển khai | Promotion, admission |
| Signature/provenance verifier | Xác minh signer, builder và nguồn artifact | Release, signing, deploy |
| SBOM service | Tạo hoặc xác minh inventory thành phần | Compliance gate, release |
| Artifact registry | Lưu và phân phối package | Pull, push, promotion |
| Identity provider | Cấp workload identity/token | Pull, publish, sign, deploy |
| Policy engine | Đưa ra quyết định policy | Mọi hành động được bảo vệ |
| Approval service | Thu thập phê duyệt | Production promotion/deploy |
| Notification service | Gửi thông báo | Thông tin cho owner |
| Metrics/logging | Thu thập quan sát và audit | Giám sát, điều tra |

Không phân loại chỉ theo tên sản phẩm. Một scanner có thể là advisory ở nhánh thử nghiệm nhưng là required gate trước release. Một registry có thể chỉ là nguồn dependency trong job build, nhưng là điểm quyết định tính toàn vẹn khi deploy.

### Gắn fail mode với hành động, không chỉ với công cụ

Cùng một dịch vụ có thể phục vụ nhiều mục đích. Nếu scanner lỗi khi tạo report advisory, pipeline có thể tiếp tục. Nếu cùng scanner là điều kiện bắt buộc trước khi cấp production credential, phải pause hoặc block.

Cần xác định cụ thể:

- Công cụ nào đang lỗi?
- Bước nào đang gọi công cụ?
- Hành động nào sẽ xảy ra tiếp theo?
- Hành động đó có làm tăng trust level hoặc quyền không?
- Còn kiểm soát độc lập nào có thể chứng minh điều kiện?
- Có thể tiếp tục phần không nhạy cảm của pipeline trong khi chờ không?

Thiết kế fail mode ở cấp policy/action giúp tránh việc một cấu hình chung vô tình mở quyền quá rộng.

### Phân biệt mức độ bắt buộc

Có thể chia dependency thành:

- **Critical enforcement:** không thể thực hiện hành động nhạy cảm nếu thiếu kết quả.
- **Required evidence:** phải có bằng chứng hợp lệ, có thể chờ hoặc retry.
- **Advisory:** cung cấp thông tin bổ sung, không tự quyết định release.
- **Operational support:** log, metrics, notification hoặc dashboard.
- **Optional enhancement:** cải thiện tốc độ hoặc trải nghiệm nhưng không ảnh hưởng policy.

Mỗi loại cần có owner, SLA, timeout, fallback và cách quan sát riêng. Không gọi một công cụ là advisory nếu kết quả của nó đang được dùng làm điều kiện release trên thực tế.

## 3. Ma trận quyết định khi công cụ lỗi

### Ma trận theo rủi ro

| Công cụ/điều kiện lỗi | Build thử nghiệm | Release artifact | Production deploy |
|---|---|---|---|
| SAST/SCA required scanner | Pause hoặc block theo policy | Fail-closed | Fail-closed nếu gate yêu cầu |
| Secret scanner | Fail-closed nếu source sẽ được chia sẻ/phát hành | Fail-closed | Fail-closed |
| Signature/provenance verifier | Không publish trusted candidate | Fail-closed | Fail-closed |
| Vulnerability database phụ trợ | Có thể dùng cache còn hiệu lực nếu policy cho phép | Pause nếu evidence không đủ mới | Pause/block theo SLA và policy |
| Registry digest lookup | Không dùng artifact chưa xác minh | Fail-closed | Fail-closed |
| Identity provider | Không cấp credential mới | Fail-closed cho publish/sign | Fail-closed cho deploy |
| Approval service | Không áp dụng nếu chưa đến gate phê duyệt | Pause nếu cần approval | Pause; không bỏ approval |
| Notification service | Tiếp tục và ghi audit | Tiếp tục nếu decision đã lưu bền vững | Tiếp tục nếu notification không phải enforcement |
| Metrics dashboard | Tiếp tục, cảnh báo mất quan sát | Theo dõi log/audit thay thế | Tiếp tục nếu audit bắt buộc vẫn ghi được |

Ma trận không thay thế policy của tổ chức. Nếu một hệ thống log/audit là kiểm soát bắt buộc theo quy định, mất audit có thể trở thành điều kiện pause/block thay vì fail-open.

### Quyết định dựa trên hậu quả

Đặt câu hỏi: nếu công cụ không hoạt động và pipeline vẫn tiếp tục, hậu quả có thể là gì?

- Artifact chưa scan được phát hành.
- Package bị thay thế hoặc sai digest được deploy.
- Credential production được cấp mà không xác minh identity.
- Workflow chưa được phê duyệt có thể ký hoặc publish.
- Secret bị lộ trong artifact.
- Thay đổi không có approval tác động vào dữ liệu production.
- Audit evidence không được lưu và không thể điều tra.

Nếu hậu quả chạm vào confidentiality, integrity, authorization hoặc production availability, mặc định cần fail-closed hoặc pause không cấp quyền.

### Tách availability khỏi authorization

Một số team muốn tiếp tục phát hành khi scanner hoặc policy service bị outage để đáp ứng SLA. Cần tách mục tiêu availability khỏi quyền thực hiện hành động. Có thể duy trì pipeline ở trạng thái chờ, chạy các bước không nhạy cảm, chuẩn bị deployment plan hoặc thực hiện kiểm thử offline. Không cấp credential publish/deploy chỉ để giữ tỷ lệ pipeline thành công.

## 4. Xử lý timeout, lỗi mạng và lỗi xác thực

### Timeout không phải kết quả sạch

Timeout chỉ cho biết công cụ không trả kết quả trong thời gian quy định. Nó không chứng minh không có finding. Khi timeout:

- Ghi rõ công cụ, request ID, thời điểm và thời lượng.
- Xác định request có thể đã hoàn tất phía server hay không.
- Kiểm tra job status hoặc result store trước khi gửi lại.
- Không coi response rỗng hoặc thiếu field là clean.
- Chuyển sang pause/retry hoặc block theo policy.

Nếu scanner trả một phần kết quả trước timeout, xác định schema có đánh dấu completeness hay không. Partial result không được coi là full pass trừ khi policy cho phép rõ ràng.

### Phân biệt lỗi mạng với lỗi quyền

- Lỗi DNS/TLS/connectivity có thể là outage hoặc cấu hình sai.
- HTTP 401/403 thường cho thấy credential hết hạn, audience/scope sai hoặc quyền bị thu hồi.
- HTTP 429 cho thấy rate limit; retry cần backoff và tôn trọng giới hạn.
- HTTP 5xx có thể là lỗi dịch vụ tạm thời.
- Response schema sai có thể do version mismatch hoặc dữ liệu không đáng tin.

Không retry vô hạn với lỗi 401/403; điều đó có thể che giấu identity misconfiguration hoặc thu hồi có chủ đích. Không đổi sang token admin để “khắc phục nhanh”.

### TLS và trust failure

Nếu TLS certificate, trust root hoặc signature của dịch vụ không xác minh được, không tắt certificate validation để pipeline chạy tiếp. Không bỏ qua lỗi hostname, chain hoặc expiry trong bước release. Xử lý bằng cách khôi phục trust configuration đã được phê duyệt và xác minh lại service identity.

Nếu nghi ngờ trust root bị compromise, dừng các hành động phụ thuộc vào nó và chuyển incident cho security owner.

## 5. Retry, backoff và circuit breaker

### Retry chỉ cho lỗi có thể phục hồi

Retry phù hợp với lỗi tạm thời như timeout ngắn, 429 hoặc 5xx theo policy. Không retry lỗi logic hoặc policy như:

- Signature invalid.
- Provenance subject mismatch.
- Permission denied.
- Token issuer/audience sai.
- Artifact bị revoke.
- Finding vượt threshold.
- Approval không hợp lệ.

Các lỗi này cần sửa nguyên nhân hoặc quyết định có thẩm quyền, không phải thử lại cho đến khi tình cờ thành công.

### Giới hạn retry

Một retry policy nên quy định:

- Số lần thử tối đa.
- Exponential backoff và jitter.
- Timeout mỗi lần thử.
- Tổng thời gian chờ.
- Mã lỗi được retry.
- Hành vi khi hết retry budget.
- Correlation ID và idempotency key.
- Điều kiện revalidate sau retry.

Ví dụ minh họa:

```text
max_attempts = 4
initial_backoff = 2 seconds
max_backoff = 20 seconds
retryable = [timeout, HTTP_429, selected_HTTP_5xx]

if retry_budget_exhausted:
    decision = PAUSE
    reason = TOOL_UNAVAILABLE
    do_not_issue_downstream_credentials()
```

Thông số thực tế phải dựa trên SLA của công cụ và thời hạn pipeline. Không để một job retry trong nhiều giờ mà không có owner hoặc deadline.

### Circuit breaker

Circuit breaker ngăn pipeline liên tục gọi một dịch vụ đang lỗi:

- **Closed:** request được phép đi qua; theo dõi tỷ lệ lỗi.
- **Open:** tạm ngừng gọi khi lỗi vượt ngưỡng; gate chuyển sang trạng thái chờ hoặc fail theo policy.
- **Half-open:** gửi một số request thử nghiệm để kiểm tra phục hồi.
- **Closed again:** chỉ mở lại khi health check thành công và request xác minh đạt.

Circuit breaker bảo vệ dịch vụ và tránh tạo outage dây chuyền. Nó không tự cho phép pipeline bỏ qua gate. Khi breaker open, hành động được bảo vệ vẫn phải bị giữ lại.

### Idempotency và side effect

Một request có thể đã được server xử lý dù client timeout trước khi nhận response. Trước khi retry upload, promotion, approval hoặc deploy, kiểm tra trạng thái hiện tại và dùng idempotency key nếu API hỗ trợ. Không tạo hai release, hai approval hoặc hai deployment chỉ vì response đầu tiên bị mất.

## 6. Fallback và evidence đã lưu

### Fallback phải được định nghĩa trước

Fallback có thể gồm:

- Dùng bản scanner database đã cache.
- Dùng verifier hoặc endpoint dự phòng độc lập.
- Đọc evidence đã lưu trong evidence store.
- Chuyển sang queue để đánh giá sau.
- Tạm dừng pipeline và tiếp tục sau khi dịch vụ phục hồi.

Không tạo fallback tùy tiện trong lúc outage. Mỗi fallback cần owner, trust assumptions, điều kiện kích hoạt, thời hạn và test.

### Khi nào evidence đã cache có thể dùng

Evidence cũ chỉ được sử dụng nếu:

- Subject digest/revision khớp chính xác.
- Evidence có chữ ký hoặc integrity protection hợp lệ.
- Scanner/tool version và policy version còn được chấp nhận.
- Evidence nằm trong freshness window.
- Không có thay đổi dependency/materials cần scan lại.
- Không có advisory update hoặc incident khiến evidence bị revoke.
- Nguồn cache được bảo vệ khỏi sửa/xóa bởi job không tin cậy.

Cache chỉ lưu kết quả, không tự làm cho kết quả đáng tin. Nếu cache bị đầu độc hoặc key không gắn với digest, fallback có thể đưa ra quyết định sai.

### Không dùng kết quả của artifact khác

Không tái sử dụng scan report cho package cùng tên nhưng digest khác. Không dùng provenance của commit cũ cho commit mới. Không dùng approval của staging cho production nếu policy yêu cầu approval production riêng.

Nếu không chứng minh được subject identity, coi evidence là không hợp lệ và pause/block.

### Fallback verifier độc lập

Có thể duy trì verifier dự phòng hoặc trust material được pin để xác minh chữ ký trong thời gian dịch vụ chính lỗi. Nhưng verifier dự phòng phải có policy version, trust root, cập nhật và audit riêng. Không dùng một script tự viết không được kiểm thử để thay thế policy engine trong outage.

## 7. Xử lý lỗi theo từng loại công cụ

### Scanner source, dependency và secret

Khi SAST/SCA/secret scanner lỗi:

- Xác định scan là required hay advisory ở stage hiện tại.
- Kiểm tra có partial result hay không.
- Xác minh report thuộc đúng source revision/artifact digest.
- Retry lỗi tạm thời trong giới hạn.
- Nếu required gate chưa có kết quả, pause hoặc block.
- Không chuyển trạng thái scanner error thành zero findings.
- Sau phục hồi, chạy lại scan theo policy và lưu report mới.

Nếu scanner bị compromise hoặc database/signature của scanner không đáng tin, cần đánh giá lại các kết quả được tạo trong khoảng thời gian ảnh hưởng.

### Container, IaC và malware scanner

Khi scanner image hoặc IaC lỗi:

- Không deploy image/config chưa được đánh giá nếu scan là required.
- Kiểm tra tool version và policy pack.
- Xác minh image digest và IaC commit.
- Nếu chỉ một platform manifest được scan, không suy rộng sang platform khác.
- Nếu scanner database lỗi, dùng cache chỉ khi freshness policy cho phép.
- Ghi rõ phần kiểm tra chưa thực hiện.

### Signature và provenance verifier

Nếu verifier không khả dụng:

- Không coi signature là hợp lệ chỉ vì file signature tồn tại.
- Không bỏ qua signer allowlist, trust root hoặc subject digest.
- Có thể pause để dùng verifier dự phòng đã được phê duyệt.
- Nếu không xác minh được identity hoặc chain, không cấp signing/release/deploy permission.
- Nếu trust root bị revoke, block các artifact phụ thuộc vào trust root đó theo policy.

### Registry và artifact store

Nếu registry lỗi:

- Không tự chuyển sang registry mirror không được phê duyệt.
- Xác minh mirror source, replication status và digest.
- Nếu upload timeout, kiểm tra object có được tạo chưa trước khi retry.
- Nếu pull không thể xác minh digest, không deploy.
- Nếu registry trả tag nhưng không trả đúng manifest/blob, pause hoặc block.
- Không dùng local cache không rõ provenance cho release.

### Identity provider và secret broker

Nếu identity provider lỗi:

- Không dùng token dài hạn hoặc tài khoản admin dự phòng không được kiểm soát.
- Không cấp credential dựa trên claim không thể xác minh.
- Giữ các bước cần quyền nhạy cảm ở trạng thái pause.
- Kiểm tra token issuer, audience, expiry và revocation sau khi dịch vụ phục hồi.
- Nếu credential bị nghi ngờ compromise, thu hồi và xoay vòng theo incident policy.

### Policy engine và approval service

Nếu policy engine lỗi, gate không thể đưa ra quyết định đáng tin cậy. Với hành động bắt buộc, không cấp quyền downstream. Có thể pause để phục hồi hoặc dùng policy bundle đã ký, được pin và có thời hạn nếu kiến trúc đã phê duyệt.

Nếu approval service lỗi, không giả định approval đã tồn tại. Có thể lưu yêu cầu chờ, nhưng cần xác minh approver và decision sau khi dịch vụ phục hồi. Không nhận approval qua kênh chat hoặc email không được policy công nhận rồi tự đánh dấu pass.

### Logging, audit và notification

Phân biệt log/audit với notification:

- Nếu notification service lỗi nhưng audit record đã lưu bền vững, có thể tiếp tục và gửi lại notification sau.
- Nếu hệ thống audit bắt buộc không ghi được decision hoặc hành động đặc quyền, pause/block theo policy.
- Nếu metrics dashboard lỗi nhưng log nguồn còn nguyên, có thể tiếp tục với cảnh báo.
- Không để log chỉ tồn tại trong workspace runner sẽ bị xóa sau job.
- Không ghi secret hoặc token trong log để hỗ trợ điều tra.

## 8. Xử lý lỗi theo giai đoạn pipeline

### Source và pull request

Khi scanner hoặc code host lỗi:

- Không cấp release credential cho pull request.
- Có thể cho phép các kiểm tra không nhạy cảm chạy tiếp.
- Giữ merge gate ở trạng thái chờ nếu required check chưa hoàn tất.
- Không coi status check bị thiếu là pass.
- Sau phục hồi, xác minh commit và workflow revision trước khi cập nhật kết quả.

### Build và candidate publication

Khi builder, dependency proxy hoặc provenance service lỗi:

- Không publish candidate trusted nếu thiếu builder identity hoặc provenance bắt buộc.
- Có thể lưu output tạm ở vùng không tin cậy để điều tra, không cấp quyền consumer tin cậy.
- Nếu build hoàn tất nhưng signing service lỗi, giữ artifact ở candidate/quarantine.
- Không ký bằng key cá nhân hoặc token dùng chung để vượt outage.

### Release và promotion

Khi scanner, verifier hoặc registry lỗi:

- Không promote nếu gate required chưa có kết quả.
- Giữ digest và evidence reference của candidate.
- Dùng verifier/registry dự phòng chỉ theo policy được duyệt.
- Không đổi tag để tạo cảm giác promotion đã hoàn tất.
- Sau phục hồi, xác minh digest source/destination và evidence freshness.

### Production deployment

Khi identity, policy, approval hoặc admission controller lỗi:

- Không cấp production credential.
- Không bỏ qua environment protection.
- Có thể tiếp tục chuẩn bị manifest hoặc chạy health check không gây thay đổi.
- Giữ deployment ở trạng thái pause.
- Sau phục hồi, xác minh lại digest, approval, change window và policy.
- Nếu runtime health service lỗi sau rollout, dừng mở rộng hoặc rollback theo deployment policy.

## 9. Ngoại lệ khẩn cấp và break-glass

### Ngoại lệ cần được thiết kế trước

Có tình huống outage kéo dài trong khi một dịch vụ quan trọng cần khôi phục khẩn cấp. Nếu tổ chức cho phép break-glass, quy trình phải xác định trước:

- Ai có thể yêu cầu và ai có thể phê duyệt.
- Hành động nào có thể được thực hiện.
- Môi trường và repository được phép.
- Những gate nào không bao giờ được bỏ qua, như xác minh identity hoặc artifact digest.
- Biện pháp giảm thiểu thay thế.
- Thời hạn credential và waiver.
- Audit và review hậu kiểm.
- Điều kiện thu hồi ngay lập tức.

Không cho phép một ngoại lệ chung như “bỏ qua toàn bộ security gate khi outage”.

### Không vượt qua kiểm tra integrity cốt lõi

Ngay cả trong break-glass, cần giữ những kiểm soát tối thiểu phù hợp với hành động:

- Xác minh principal và quyền được cấp.
- Pin artifact bằng digest.
- Kiểm tra artifact chưa bị revoke/quarantine.
- Ghi nhận source và release candidate.
- Giới hạn scope và thời gian của credential.
- Có approver độc lập và incident/change record.
- Lưu audit ngoài runner.

Nếu không thể xác minh artifact identity hoặc principal, không nên thực hiện hành động đặc quyền chỉ vì đang khẩn cấp.

### Review sau break-glass

Sau khi outage kết thúc:

1. Thu hồi token/permission tạm thời.
2. Đối chiếu mọi hành động với audit log.
3. Xác minh artifact digest đã triển khai.
4. Chạy lại các kiểm tra bị bỏ qua nếu có thể.
5. Ghi nhận risk acceptance và owner.
6. Đánh giá liệu artifact cần được thay thế hay rollback.
7. Thêm test để giảm nhu cầu break-glass trong tương lai.

## 10. Quy trình phục hồi sau outage

### Trạng thái cần kiểm tra trước khi mở lại

Không chỉ kiểm tra health endpoint. Trước khi tiếp tục:

- Công cụ đã phục hồi và trả response hợp lệ.
- Version/schema tương thích với pipeline.
- Identity và trust configuration hợp lệ.
- Scanner database/policy bundle cập nhật hoặc còn trong freshness window.
- Queue không còn kết quả cũ bị xử lý nhầm.
- Artifact subject chưa thay đổi.
- Credential cũ không bị lộ hoặc bị thu hồi.
- Audit event của thời gian outage đã được lưu hoặc đối chiếu.

### Re-run và revalidation

Sau phục hồi:

1. Xác định các run bị pause/error.
2. Xác định subject digest/revision của từng run.
3. Kiểm tra evidence đã có hoặc cần chạy lại.
4. Re-run evaluator bắt buộc với version được phê duyệt.
5. Xác minh report subject và freshness.
6. Đánh giá lại policy theo version hiện hành.
7. Kiểm tra approval/waiver còn hiệu lực.
8. Chỉ cấp quyền downstream sau decision mới.
9. Ghi recovery event và liên kết với outage ID.

Không chỉ restart job tại bước thất bại nếu các bước trước đã tạo artifact hoặc credential có thể đã thay đổi.

### Tránh xử lý queue sai thứ tự

Khi dịch vụ phục hồi, queue có thể chứa request cũ, duplicate hoặc artifact đã hết hạn. Sắp xếp theo run ID và subject, kiểm tra idempotency, bỏ request đã bị revoke và không xử lý một approval cũ cho artifact mới.

## 11. Quan sát và audit fail mode

### Ghi nhận đầy đủ lỗi công cụ

Mỗi lỗi cần ghi:

- Tool/service name và version.
- Pipeline run, job và gate ID.
- Subject digest/source revision.
- Request/correlation ID.
- Error class và HTTP/status code nếu có.
- Timeout, retry count và circuit breaker state.
- Fail mode được áp dụng: PAUSE, BLOCK hoặc approved fail-open.
- Policy ID/version và reason code.
- Fallback/evidence reference nếu sử dụng.
- Principal và downstream action bị giữ hoặc được cấp.
- Thời gian lỗi bắt đầu, phục hồi và resume.

Không ghi token, secret value hoặc private key trong log.

### Metrics và cảnh báo

Theo dõi:

- Availability/error rate theo công cụ.
- Tỷ lệ timeout và retry.
- Circuit breaker open duration.
- Số pipeline pause/block do tool outage.
- Số lần fail-open và break-glass.
- Số lần sử dụng cached evidence.
- Evidence hết hạn hoặc subject mismatch.
- Thời gian từ phục hồi đến revalidation.
- Số credential được cấp trong thời gian outage.
- Số run tiếp tục khi required evidence thiếu.

Cảnh báo ngay nếu required gate bị ánh xạ thành pass, credential production được cấp khi policy engine không khả dụng hoặc một workflow dùng fallback chưa được phê duyệt.

### Audit phải độc lập với công cụ đang lỗi

Nếu chính logging service bị lỗi, decision quan trọng cần có durable record ở nơi độc lập hoặc queue bền vững. Nếu policy yêu cầu audit trước hành động, không thực hiện action khi không thể ghi record. Không dựa vào file log trên runner vì runner có thể bị xóa hoặc compromise.

## 12. Kiểm thử fail-open và fail-closed

### Kiểm thử có kiểm soát

Dùng môi trường staging, mock service hoặc fault injection có giới hạn. Không cố ý làm sập scanner, identity provider hoặc registry production để kiểm thử.

Các tình huống nên kiểm tra:

| Tình huống | Kết quả mong đợi |
|---|---|
| Required scanner timeout | Pause/retry có giới hạn; không release |
| Required scanner trả partial result | Không coi là clean; pause hoặc block |
| Advisory scanner timeout | Tiếp tục có cảnh báo nếu policy cho phép |
| Verifier không truy cập trust root | Không cấp signing/release/deploy permission |
| Registry digest lookup lỗi | Không deploy artifact chưa xác minh |
| Identity provider 401/403 | Không dùng token admin thay thế; xử lý identity |
| Identity provider 429/5xx | Backoff; giữ hành động nhạy cảm |
| Policy engine unavailable | Fail-closed cho gate bắt buộc |
| Approval service unavailable | Pause; không giả định approval |
| Notification service unavailable | Tiếp tục nếu audit bền vững, retry notification |
| Audit store unavailable và audit là bắt buộc | Pause/block trước action đặc quyền |
| Cached evidence đúng digest và còn hạn | Chấp nhận nếu policy cho phép |
| Cached evidence sai digest hoặc hết hạn | Từ chối |
| Circuit breaker open | Không gọi liên tục; giữ gate không cấp quyền |
| Retry response bị mất sau side effect | Idempotency ngăn tạo duplicate |
| Service phục hồi nhưng policy version đổi | Re-evaluate theo policy được chỉ định |
| Break-glass được dùng | Ghi audit, giới hạn scope và tự hết hạn |
| Artifact bị revoke trong outage | Không resume/deploy |
| Runner bị thay đổi trong thời gian outage | Cô lập và tái tạo runner trước khi tiếp tục |

### Tiêu chí chấp nhận

- Fail mode được xác định theo hành động và trust boundary.
- Required gate không fail-open khi công cụ lỗi hoặc thiếu dữ liệu.
- Advisory/optional service có phạm vi fail-open được phê duyệt rõ ràng.
- Timeout, partial result, 401/403, 429, 5xx và TLS/trust error được phân loại riêng.
- Retry có giới hạn, backoff, idempotency và deadline.
- Circuit breaker không tự bỏ qua policy.
- Cached evidence chỉ được dùng khi subject, integrity, freshness và policy version hợp lệ.
- Break-glass có approver, scope, expiry, audit và review hậu kiểm.
- Sau outage, pipeline revalidate digest, evidence, approval và credential.
- Audit record độc lập và đủ để xác định hành vi trong outage.
- Các tình huống lỗi và phục hồi đều có test tự động hoặc diễn tập được ghi nhận.

## 13. Ví dụ: scanner bắt buộc không khả dụng trước production

Giả sử một image đã build và có digest, nhưng vulnerability scanner bắt buộc đang trả lỗi 503. Pipeline phải quyết định có tiếp tục promotion hay không.

Quy trình:

1. Release gate yêu cầu scan report có subject digest khớp image.
2. Scanner trả 503; pipeline ghi request ID, lỗi và thời điểm.
3. Gate xác định scanner là required cho production.
4. Pipeline retry theo backoff trong retry budget; không cấp production credential.
5. Nếu scanner phục hồi, chạy scan và xác minh report tham chiếu đúng digest.
6. Nếu retry budget hết, chuyển PAUSE và thông báo owner; không chuyển thành pass.
7. Nếu SLA hết hoặc có dấu hiệu integrity compromise, chuyển BLOCK theo policy.
8. Khi resume, xác minh image digest, scanner version/database, policy version và approval.
9. Chạy lại gate; chỉ CONTINUE khi evidence đạt.
10. Ghi recovery event và quyết định cuối vào audit store.

Nếu advisory feed phụ trợ không khả dụng nhưng scanner vẫn có dữ liệu bắt buộc còn hiệu lực, policy có thể cho phép tiếp tục có điều kiện. Quyết định này phải ghi rõ feed nào thiếu, freshness của dữ liệu còn lại và ai chấp nhận rủi ro. Không mở rộng ngoại lệ đó sang các kiểm tra integrity hoặc authorization.

Mô hình luồng:

```mermaid
flowchart TD
    A["Required security tool request"] --> B{"Valid complete response?"}
    B -->|Yes| C["Verify subject, freshness and policy"]
    C --> D{"Policy satisfied?"}
    D -->|Yes| E["CONTINUE with scoped permission"]
    D -->|No| F["BLOCK and remediate"]
    B -->|Timeout/429/5xx| G["Retry within budget"]
    G --> H{"Service recovered?"}
    H -->|Yes| B
    H -->|No| I["PAUSE; no downstream credential"]
    I --> J{"SLA expired or integrity suspect?"}
    J -->|Yes| F
    J -->|No| K["Wait for owner/service recovery"]
    K --> B
```

## 14. Checklist review fail mode khi công cụ lỗi

- [ ] Đã lập inventory công cụ và hành động mà từng công cụ bảo vệ.
- [ ] Đã phân loại critical enforcement, required evidence, advisory và operational support.
- [ ] Fail mode được xác định theo stage và hành động, không chỉ theo tên công cụ.
- [ ] Required gate không biến timeout, lỗi mạng hoặc thiếu kết quả thành pass.
- [ ] Partial result được đánh dấu incomplete và không bị coi là clean.
- [ ] Lỗi 401/403, 429, 5xx, TLS và schema được xử lý khác nhau.
- [ ] Retry có giới hạn, backoff, jitter, idempotency và deadline.
- [ ] Circuit breaker không cấp quyền hoặc bỏ qua gate khi open.
- [ ] Fallback và verifier dự phòng được phê duyệt, version hóa và kiểm thử.
- [ ] Cached evidence gắn đúng subject digest và còn trong freshness window.
- [ ] Identity provider lỗi không dẫn đến dùng token admin hoặc credential dài hạn tùy tiện.
- [ ] Registry/verifier không xác minh được digest thì không deploy.
- [ ] Audit bắt buộc được ghi bền vững trước hành động đặc quyền.
- [ ] Break-glass có owner, approver, scope, expiry và hậu kiểm.
- [ ] Recovery revalidates artifact, evidence, policy, approval và credential.
- [ ] Queue recovery xử lý duplicate, stale request và artifact bị revoke.
- [ ] Metrics/cảnh báo theo dõi fail-open, pause, block, retry và outage.
- [ ] Đã diễn tập lỗi scanner, policy engine, registry, identity provider và audit store.

Fail-open và fail-closed là quyết định về cách bảo vệ ranh giới tin cậy khi hệ thống không thể đánh giá đầy đủ. Pipeline có thể tiếp tục các bước ít rủi ro khi một dịch vụ advisory lỗi, nhưng không được cấp quyền phát hành hoặc triển khai khi required evidence, identity hoặc integrity chưa được xác minh. Khi fail mode được gắn với hành động cụ thể, retry và fallback có giới hạn, break-glass được kiểm toán và recovery luôn đánh giá lại subject cùng bằng chứng, pipeline có thể phục hồi dịch vụ mà vẫn giữ được quyết định bảo mật nhất quán.
