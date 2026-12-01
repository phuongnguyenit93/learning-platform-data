# Chuẩn bị phát hành khẩn cấp với kiểm soát và bằng chứng phù hợp

Phát hành khẩn cấp (emergency release) là thay đổi phần mềm hoặc cấu hình cần được đưa vào môi trường đang vận hành nhanh hơn chu kỳ phát hành thông thường vì một rủi ro hoặc tác động nghiêm trọng cần được xử lý ngay. Ví dụ có thể là vá lỗ hổng đang bị khai thác, ngăn mất dữ liệu, khắc phục lỗi làm gián đoạn hành trình nghiệp vụ cốt lõi hoặc vô hiệu hóa một hành vi gây ảnh hưởng diện rộng.

Tính khẩn cấp làm thay đổi thời gian và cách phối hợp, nhưng không làm biến mất trách nhiệm kiểm soát. Một bản vá đưa vào production quá nhanh có thể gây outage mới, phá vỡ dữ liệu, mở thêm lỗ hổng hoặc khiến nhóm không thể quay lui. Vì vậy, emergency release cần một quy trình riêng có tiêu chí kích hoạt, người có thẩm quyền, phạm vi tối thiểu, kiểm tra phù hợp rủi ro, artifact có thể truy vết, kế hoạch rollout/rollback và đánh giá sau triển khai.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nhóm phải chứng minh có thể chuẩn bị và thực hiện phát hành khẩn cấp trong điều kiện áp lực mà vẫn giữ được các kiểm soát quan trọng. Operational Readiness Review (ORR) cần xem xét runbook, quyền khẩn cấp, kênh liên lạc, bằng chứng test, release record, quan sát sau triển khai và quy trình đóng ngoại lệ. Mục tiêu là rút ngắn thời gian xử lý rủi ro mà vẫn duy trì tính toàn vẹn, bảo mật và khả năng kiểm toán của production.

## 1. Khi nào cần emergency release?

Không phải mọi yêu cầu “cần deploy sớm” đều là khẩn cấp. Emergency release chỉ nên được dùng khi việc chờ chu kỳ thông thường tạo ra rủi ro lớn hơn việc thực hiện thay đổi nhanh theo quy trình khẩn cấp.

Các tình huống thường gặp:

- Lỗ hổng bảo mật nghiêm trọng đang bị khai thác hoặc có khả năng bị khai thác trong phạm vi hệ thống.
- Credential, signing key hoặc cấu hình bảo mật bị lộ cần thay đổi để hạn chế truy cập.
- Lỗi production làm mất dữ liệu, ghi sai dữ liệu hoặc tạo giao dịch không thể khôi phục.
- Dịch vụ cốt lõi ngừng hoạt động hoặc SLI/SLO vượt ngưỡng ảnh hưởng nghiêm trọng đến khách hàng.
- Một dependency hoặc provider thay đổi đột ngột khiến luồng nghiệp vụ quan trọng không thể hoạt động.
- Cấu hình sai đang tạo tác động diện rộng và cần vô hiệu hóa nhanh.
- Một thay đổi bắt buộc theo thời hạn pháp lý hoặc nghĩa vụ bảo mật không thể chờ chu kỳ chuẩn.

Các lý do như muốn đưa tính năng mới ra sớm, trễ kế hoạch sprint, yêu cầu từ một cá nhân hoặc áp lực thương mại đơn thuần không tự động đáp ứng điều kiện emergency. Nếu có thể giảm tác động bằng feature flag, rate limit, traffic isolation hoặc tắt chức năng tùy chọn, hãy đánh giá biện pháp giảm thiểu đó trước khi tạo release khẩn cấp.

### Kiểm tra mức độ khẩn cấp

Trước khi chọn quy trình, hãy trả lời:

1. Sự cố hoặc rủi ro nào đang xảy ra?
2. Người dùng, dữ liệu, hệ thống hoặc nghĩa vụ nào bị ảnh hưởng?
3. Tác động có đang tiếp diễn hoặc tăng theo thời gian không?
4. Điều gì có thể xảy ra nếu chờ quy trình release thông thường?
5. Có biện pháp giảm thiểu tạm thời ít rủi ro hơn không?
6. Thay đổi nào là nhỏ nhất để giảm rủi ro ngay?
7. Ai có quyền xác nhận mức khẩn cấp và chấp nhận rủi ro còn lại?

Emergency release phải gắn với một incident, security advisory, data integrity issue hoặc change record có thể truy vết. Nếu không có sự kiện hoặc lý do cụ thể, cần xem lại việc phân loại.

## 2. Phân loại mức độ và đường phê duyệt

Tổ chức nên định nghĩa các mức khẩn cấp phù hợp với quy mô và nghĩa vụ của mình. Không nên dùng cùng một quy trình cho một lỗi hiển thị nhỏ và một lỗ hổng cho phép chiếm quyền hệ thống.

| Mức | Ví dụ | Cách xử lý điển hình |
|---|---|---|
| Critical emergency | Đang bị khai thác, mất dữ liệu đang diễn ra, dịch vụ cốt lõi ngừng trên diện rộng | Kích hoạt incident command, phê duyệt khẩn cấp theo danh sách được ủy quyền, kiểm tra tối thiểu bắt buộc và triển khai có giám sát |
| High priority emergency | Tác động lớn nhưng có biện pháp giảm thiểu tạm thời hoặc phạm vi hạn chế | Rút gọn thời gian review, giữ required checks và xác nhận rollback |
| Expedited change | Cần phát hành sớm nhưng không có rủi ro tức thời nghiêm trọng | Dùng change process rút ngắn đã được phê duyệt, không gắn nhãn emergency để bỏ gate |

Tên mức và ngưỡng cụ thể phải được tổ chức phê duyệt. Một emergency có thể bắt đầu ở mức critical nhưng được hạ cấp khi biện pháp giảm thiểu đã kiểm soát được tác động. Mọi thay đổi mức phải có người quyết định và lý do.

### Ai được quyền tuyên bố và phê duyệt?

Vai trò có thể gồm:

- **Incident commander:** Điều phối incident, xác định mức độ, ưu tiên và thời điểm cần quyết định.
- **Service owner:** Chịu trách nhiệm kỹ thuật về dịch vụ, phạm vi thay đổi và readiness.
- **Release/change approver:** Phê duyệt thay đổi production theo ủy quyền.
- **Security incident lead:** Đánh giá lỗ hổng, credential exposure và biện pháp bảo vệ.
- **Data owner:** Đánh giá tác động tới dữ liệu, migration và khả năng phục hồi.
- **Operations/on-call:** Xác nhận runbook, cửa sổ triển khai, quan sát và phương án dừng.
- **Business owner:** Chấp nhận tác động nghiệp vụ hoặc gián đoạn chức năng.

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng quyết định và trách nhiệm phải được ghi rõ. Người viết thay đổi không nên tự phê duyệt mọi rủi ro của chính thay đổi đó nếu chính sách yêu cầu independent review.

### Quyền khẩn cấp có giới hạn

Break-glass hoặc emergency approval phải được cấp trước về mặt quy trình:

- Danh sách vai trò được phép sử dụng.
- Điều kiện kích hoạt và phạm vi hệ thống.
- Quyền tối thiểu cần thiết.
- MFA hoặc xác thực mạnh.
- Audit log và ghi nhận người sử dụng.
- Thời hạn quyền và cơ chế thu hồi.
- Review bắt buộc sau khi sử dụng.

Không dùng tài khoản dùng chung hoặc credential cá nhân không thể truy vết. Nếu hệ thống phê duyệt chính không khả dụng, runbook cần chỉ rõ kênh thay thế, người nhận thông tin và cách ghi lại quyết định sau khi công cụ hoạt động lại.

## 3. Tách containment, mitigation và emergency release

Trong incident, có thể cần nhiều hành động khác nhau. Phân biệt chúng giúp nhóm chọn biện pháp nhanh và ít rủi ro nhất.

- **Containment:** Hạn chế sự lan rộng ngay lập tức, ví dụ chặn endpoint bị khai thác, revoke token hoặc cô lập một worker.
- **Mitigation:** Giảm tác động để dịch vụ có thể tiếp tục hoạt động, ví dụ tắt feature flag, chuyển traffic hoặc giới hạn request.
- **Emergency release:** Đưa một thay đổi phần mềm/cấu hình đã chuẩn bị và kiểm tra vào production để khắc phục nguyên nhân hoặc loại bỏ rủi ro.
- **Permanent remediation:** Hoàn tất sửa lỗi, kiểm thử đầy đủ và xử lý nguyên nhân gốc theo quy trình chuẩn.

Containment hoặc mitigation có thể được thực hiện trước khi build một release mới nếu đó là hành động an toàn và nằm trong quyền được ủy quyền. Emergency release không nên được dùng thay cho biện pháp giảm thiểu tức thời nếu build/test/deploy sẽ mất nhiều thời gian hơn.

Ví dụ, khi một endpoint có lỗ hổng đang bị khai thác, nhóm có thể tạm chặn route ở gateway, revoke credential liên quan và sau đó triển khai bản vá. Việc chặn route phải có điều kiện thoát, owner và bằng chứng; bản vá vẫn cần kiểm tra tương thích và xác minh sau deploy.

## 4. Chọn phạm vi thay đổi nhỏ nhất

Thay đổi càng rộng thì số lượng thành phần, phụ thuộc và hành vi có thể bị ảnh hưởng càng lớn. Emergency release nên giải quyết đúng rủi ro đã xác định với phạm vi nhỏ nhất có thể.

Trước khi triển khai, mô tả:

- Hành vi hiện tại gây ra rủi ro.
- Hành vi mong muốn sau thay đổi.
- Thành phần và môi trường bị ảnh hưởng.
- Những file, service, API, schema hoặc policy được thay đổi.
- Những thành phần không nằm trong phạm vi.
- Tác động tới client, dependency và dữ liệu.
- Cách kiểm chứng thay đổi đã giải quyết vấn đề.

Tránh gộp refactor, cleanup, feature mới hoặc dependency upgrade không cần thiết vào emergency patch. Nếu cần thay đổi phụ để bản vá hoạt động, ghi rõ quan hệ và lý do. Các thay đổi không liên quan làm tăng độ khó review và khiến rollback phức tạp hơn.

### Phân tích blast radius

Đánh giá phạm vi tác động theo:

| Chiều | Câu hỏi |
|---|---|
| Service | Bao nhiêu service, worker hoặc API bị thay đổi? |
| Environment | Chỉ production hay cả shared platform và region khác? |
| Tenant/user | Toàn bộ khách hàng hay một nhóm cụ thể? |
| Data | Có thay đổi schema, record, index, queue hoặc cache không? |
| Dependency | Có nâng version library, runtime, provider hoặc API contract không? |
| Security | Có thay đổi identity, policy, secret, network hoặc encryption không? |
| Traffic | Có ảnh hưởng route, load balancer, rate limit hoặc retry không? |
| Rollback | Có thể quay lại artifact cũ mà không mất dữ liệu hoặc tạo incompatibility không? |

Nếu không thể xác định blast radius, cần giảm phạm vi triển khai hoặc bổ sung quan sát trước khi mở rộng.

## 5. Tạo emergency change record

Mỗi emergency release cần một hồ sơ thay đổi duy nhất liên kết incident, source, review, test, artifact, approval và deployment. Hồ sơ có thể được tạo trong change management tool, incident system hoặc release platform, miễn là có ID và audit.

Các trường tối thiểu:

- Emergency change ID và incident/security case ID.
- Mức khẩn cấp và lý do.
- Tác động hiện tại và rủi ro nếu trì hoãn.
- Service, environment và phạm vi thay đổi.
- Người yêu cầu, owner kỹ thuật, approver và người trực.
- Source revision, PR/MR và commit SHA.
- Pipeline/build run và artifact digest.
- Kết quả kiểm tra và ngoại lệ.
- Kế hoạch rollout, stop condition và rollback.
- Thời điểm dự kiến, thời điểm thực tế và deployment ID.
- Kết quả xác minh sau triển khai.
- Hành động follow-up và thời hạn đóng ngoại lệ.

Không để hồ sơ chỉ là một tin nhắn trong chat hoặc cuộc gọi. Nếu quyết định phải đưa ra qua bridge trong incident, người ghi timeline cần ghi lại nội dung, người quyết định, thời điểm và lý do vào change record khi có thể.

## 6. Review mã nguồn và kiểm tra thay đổi khẩn cấp

Emergency không đồng nghĩa bỏ review. Thời gian review có thể rút ngắn và reviewer có thể được gọi trực tiếp, nhưng cần một người đủ năng lực xem xét rủi ro của thay đổi.

### Review tối thiểu

Reviewer cần xác nhận:

- Thay đổi giải quyết đúng incident/risk đã nêu.
- Phạm vi diff phù hợp và không chứa thay đổi không liên quan.
- Có xử lý lỗi, timeout và boundary condition cần thiết.
- Không thêm secret, debug logging hoặc quyền quá rộng.
- Không làm suy yếu authentication, authorization, encryption hoặc audit.
- Tương thích với phiên bản runtime, API và dependency đang chạy.
- Có cách kiểm tra kết quả và nhận biết khi thay đổi thất bại.
- Có rollback hoặc recovery path phù hợp với tác động dữ liệu.

Nếu không thể có reviewer độc lập trước khi deploy trong tình huống critical, chính sách phải quy định ai có thể cho phép ngoại lệ, giới hạn nào được áp dụng và thời hạn review sau triển khai. Ngoại lệ phải được ghi rõ; không được biến thành thói quen.

### Review theo rủi ro

| Loại thay đổi | Trọng tâm review |
|---|---|
| Code logic không thay đổi schema | Diff, unit test, regression và behavior ở critical path |
| Dependency/security patch | Nguồn package, version, advisory, compatibility và scan |
| Runtime/configuration | Giá trị thay đổi, scope, secret reference, policy và restart behavior |
| Database migration | Lock, duration, backward compatibility, backup và recovery |
| IAM/network policy | Least privilege, blast radius, audit và cách thu hồi |
| Certificate/key rotation | Trust chain, consumer compatibility, overlap window và rollback |
| Gateway/traffic rule | Route scope, rate limit, health check và cách khôi phục traffic |

Thay đổi có ảnh hưởng dữ liệu, identity, network hoặc schema thường cần reviewer tương ứng ngoài reviewer ứng dụng.

## 7. Bộ kiểm tra tối thiểu trước khi phát hành

Required checks cần được xác định trước theo loại thay đổi. Emergency process có thể cho phép bỏ một số kiểm tra dài nếu rủi ro được đánh giá và có phê duyệt, nhưng không được bỏ những kiểm soát cốt lõi mà chính sách bắt buộc.

### Các kiểm tra thường cần

| Kiểm tra | Mục đích | Bằng chứng |
|---|---|---|
| Diff/format/lint | Phát hiện thay đổi bất thường hoặc lỗi cơ bản | PR checks, diff summary |
| Unit test mục tiêu | Xác minh logic được sửa | Test report và commit SHA |
| Regression test liên quan | Bảo vệ hành trình bị ảnh hưởng | Test result và scenario |
| Build/package | Xác nhận artifact có thể tạo | Pipeline run, build status |
| Dependency/security scan | Phát hiện package hoặc code có rủi ro | Scan report, advisory reference |
| Secret scan | Ngăn credential lọt vào source/artifact | Scan result |
| Configuration/policy validation | Phát hiện cấu hình sai hoặc quyền vượt mức | Policy report, rendered config |
| Migration validation | Kiểm tra tương thích và khả năng phục hồi dữ liệu | Dry-run, schema check, backup status |
| Smoke test | Xác minh artifact chạy và endpoint thiết yếu hoạt động | Test output sau deploy |
| Business validation | Xác nhận hành trình cốt lõi | Synthetic transaction hoặc business sign-off |

### Khi nào có thể hoãn một kiểm tra?

Chỉ xem xét hoãn khi:

- Kiểm tra không khả thi trong thời gian xử lý và không phải gate bắt buộc theo chính sách.
- Phạm vi rủi ro của phần bị hoãn đã được đánh giá.
- Có biện pháp giảm thiểu và giám sát thay thế.
- Có người đủ thẩm quyền chấp nhận ngoại lệ.
- Có owner và deadline cụ thể để hoàn tất sau deploy.
- Có điều kiện rollback/stop nếu tín hiệu xấu xuất hiện.

Không hoãn kiểm tra chỉ vì pipeline đang đỏ hoặc vì không muốn chờ. Nếu một kiểm tra bắt buộc thất bại, phải xử lý lỗi hoặc dùng quy trình ngoại lệ được quy định rõ.

### Không đánh đồng test pass với production readiness

Một unit test pass không chứng minh migration an toàn; một image scan pass không chứng minh logic đúng; một health endpoint trả 200 không chứng minh giao dịch nghiệp vụ thành công. Chọn kiểm tra theo failure mode và xác minh sau triển khai trên hành trình bị ảnh hưởng.

## 8. Quản lý artifact và bằng chứng release

Emergency artifact vẫn phải có định danh và nguồn gốc rõ. Không build trực tiếp trên máy production, chép binary thủ công hoặc tải một file không rõ provenance chỉ để rút ngắn thời gian.

Hồ sơ artifact cần:

- Repository và commit SHA.
- PR/MR hoặc change reference.
- Build pipeline và run ID.
- Builder identity và toolchain version.
- Test/scan result gắn với source hoặc artifact.
- Artifact repository, tag và digest.
- SBOM/provenance/signature nếu quy trình yêu cầu.
- Release manifest hoặc emergency release record.
- Previous known-good release và rollback target.

### Dùng artifact bất biến

Build artifact một lần trong pipeline được quản lý, lưu digest và promote chính nội dung đó. Nếu cần build lại do sửa lỗi, tạo run và digest mới; không ghi đè tag đã được phê duyệt.

Khi triển khai, xác minh runtime digest khớp với emergency change record. Sau deploy, lưu deployment ID, environment, actor, timestamp và kết quả smoke test.

Nếu buộc phải dùng một quy trình build thay thế vì hệ thống CI chính bị sự cố, quy trình đó phải được định nghĩa trước, có builder identity, nguồn dependency tin cậy, scan tối thiểu và cách tạo evidence. Không tạo một “build thủ công” không thể truy vết rồi coi đó là ngoại lệ bình thường.

## 9. Chuẩn bị rollback và phương án phục hồi

Emergency patch có thể làm lỗi nghiêm trọng hơn hoặc không giải quyết được vấn đề. Trước khi deploy, xác định cách dừng, quay lui hoặc chuyển sang phương án an toàn.

### Rollback plan phải cụ thể

Ghi rõ:

- Release hiện tại và known-good artifact digest.
- Config revision và feature flag state trước thay đổi.
- Lệnh hoặc pipeline rollback được phép dùng.
- Người có quyền quyết định và thực hiện.
- Điều kiện kích hoạt rollback.
- Thời gian dự kiến và dependency cần có.
- Cách xác minh rollback thành công.
- Hành vi dữ liệu sau rollback.

Không chỉ ghi “rollback nếu lỗi”. Phải xác định lỗi nào kích hoạt, ai quyết định và trạng thái nào chứng minh đã quay lại phiên bản an toàn.

### Khi rollback không an toàn

Một migration phá vỡ tương thích, thay đổi dữ liệu hoặc rotation key có thể khiến artifact cũ không hoạt động. Khi đó, phương án có thể là roll-forward bằng bản sửa mới, tắt chức năng, chuyển read-only, restore dữ liệu hoặc thực hiện migration bù.

Đánh giá:

- Schema mới có tương thích với ứng dụng cũ không?
- Có dữ liệu đã ghi theo format mới chưa?
- Message mới có được consumer cũ hiểu không?
- Secret/certificate cũ đã bị revoke chưa?
- Có thể khôi phục key hoặc trust chain không?
- Có cần backup/snapshot trước thay đổi không?

Nếu rollback không thể đảo ngược, cần phê duyệt rõ phương án phục hồi thay thế trước khi deploy.

## 10. Rollout có kiểm soát trong tình huống khẩn cấp

Ngay cả khi cần xử lý nhanh, rollout theo từng bước giúp giới hạn blast radius và phát hiện lỗi sớm. Phương thức phụ thuộc kiến trúc và khả năng kiểm soát traffic.

Các lựa chọn:

- **Canary:** Triển khai cho một phần instance hoặc traffic nhỏ, quan sát rồi mở rộng.
- **Rolling:** Thay dần instance, theo dõi health và error rate giữa các batch.
- **Blue/green:** Chuẩn bị môi trường mới và chuyển traffic khi validation đạt.
- **Feature flag:** Deploy code nhưng chỉ bật hành vi mới trong phạm vi được chọn.
- **Targeted configuration:** Áp dụng thay đổi cho tenant, region hoặc route bị ảnh hưởng.

Không phải mọi tình huống đều có thể canary. Ví dụ, lỗ hổng đang bị khai thác có thể yêu cầu vá đồng loạt nhanh hơn; khi đó cần compensating control, kiểm tra sau deploy và theo dõi chặt. Với thay đổi có nguy cơ làm hỏng dữ liệu, rollout theo phần nhỏ hoặc chạy ở một vùng trước có thể giảm tác động.

### Guardrail và stop condition

Định nghĩa trước ngưỡng dừng:

- Error rate hoặc latency vượt ngưỡng.
- Tỷ lệ giao dịch thất bại tăng.
- Data integrity check fail.
- Authentication/authorization behavior thay đổi ngoài dự kiến.
- Resource saturation hoặc queue lag tăng nhanh.
- Health/readiness check không đạt.
- Alert quan trọng không được gửi.

Khi guardrail bị vi phạm, pause rollout hoặc chuyển sang rollback/mitigation theo runbook. Không tiếp tục mở rộng chỉ vì thời gian phát hành đã được thông báo.

### Ramp-up traffic

Sau khi canary đạt, tăng traffic theo từng bước và giữ cửa sổ quan sát đủ dài để thấy hành vi. Cửa sổ phải tính tới đặc điểm tải, batch job và hành vi theo thời gian; một vài request thành công ngay sau deploy chưa đủ.

## 11. Truyền thông trong emergency release

Phát hành khẩn cấp thường diễn ra khi nhiều nhóm đang xử lý cùng một incident. Thiếu thông tin có thể khiến một nhóm thay đổi cấu hình trong khi nhóm khác đang rollback hoặc chạy migration.

Kênh và nội dung thông báo cần có:

- Incident/change ID và mức khẩn cấp.
- Service, environment và chức năng bị ảnh hưởng.
- Thay đổi dự kiến và mục tiêu giảm rủi ro.
- Người điều phối, người thực hiện và approver.
- Thời gian bắt đầu, cửa sổ dự kiến và trạng thái hiện tại.
- Rủi ro, guardrail và điều kiện dừng.
- Rollback/mitigation plan.
- Tác động dự kiến tới người dùng và support.
- Kết quả sau deploy và thời điểm bàn giao.

### Phân biệt audience

| Nhóm nhận thông tin | Nội dung cần biết |
|---|---|
| Engineering/on-call | Diff, pipeline, deployment status, dashboard, rollback |
| Security | Threat/advisory, exposure, containment, verification |
| Data/platform owner | Migration, backup, consistency, dependency |
| Support/customer operations | Tác động người dùng, workaround và trạng thái cập nhật |
| Business owner | Rủi ro, chức năng bị ảnh hưởng, quyết định và thời điểm phục hồi |
| Incident leadership | Mức độ, tiến độ, blocker, quyết định cần đưa ra |

Không đưa secret, token, dữ liệu cá nhân hoặc chi tiết khai thác nhạy cảm vào kênh thông báo rộng. Chia sẻ theo quyền và chính sách incident.

## 12. Quan sát và xác minh sau triển khai

Emergency release chưa hoàn tất khi pipeline báo deploy thành công. Cần xác minh artifact đang chạy, hành vi được sửa và các chỉ số không xấu đi.

### Kiểm tra sau deploy

1. Xác nhận deployment ID và artifact digest thực tế.
2. Kiểm tra rollout hoàn tất và không còn instance ở trạng thái không mong muốn.
3. Chạy smoke test cho endpoint và hành trình bị ảnh hưởng.
4. Kiểm tra SLI, error rate, latency và saturation.
5. Kiểm tra log/trace để xác nhận lỗi gốc giảm hoặc biến mất.
6. Với security patch, xác minh lỗ hổng hoặc đường khai thác đã được chặn.
7. Với data fix, chạy consistency check và đối soát.
8. Với config/IAM change, xác nhận quyền đúng và không mở rộng ngoài ý muốn.
9. Theo dõi trong cửa sổ quan sát đã quy định.
10. Ghi kết quả và quyết định đóng hoặc tiếp tục incident.

### Quan sát theo mục tiêu của thay đổi

Không chỉ nhìn CPU hoặc pod health. Chọn tín hiệu phản ánh mục tiêu:

| Loại emergency | Tín hiệu xác minh |
|---|---|
| Security patch | Phiên bản đã vá, exploit probe an toàn, scan/advisory status và access log |
| Data integrity fix | Invariant, reconciliation, duplicate/lost record và audit |
| Availability fix | SLI, error budget burn, latency, traffic success và dependency health |
| Configuration fix | Effective config, policy evaluation, permission test và drift |
| Provider workaround | Success rate, timeout, fallback state, quota và data reconciliation |

Nếu lỗi gốc chưa thể xác minh vì thiếu telemetry, cần giữ incident mở hoặc ghi rõ mức độ chưa chắc chắn.

## 13. Hoàn tất kiểm tra bị hoãn và đóng ngoại lệ

Một số kiểm tra có thể được hoãn theo quy trình khẩn cấp. Việc deploy xong không tự động đóng ngoại lệ.

Mỗi ngoại lệ cần:

- Mã ngoại lệ và liên kết emergency change.
- Gate hoặc kiểm tra bị hoãn.
- Lý do không thể hoàn tất trước deploy.
- Rủi ro được đánh giá và biện pháp giảm thiểu.
- Người phê duyệt.
- Owner thực hiện kiểm tra bổ sung.
- Deadline cụ thể.
- Điều kiện escalation nếu quá hạn.
- Kết quả cuối và bằng chứng đóng.

Ví dụ, performance test đầy đủ có thể được hoãn nếu bản vá chỉ thay đổi một điều kiện kiểm tra bảo mật nhỏ và rủi ro đã được đánh giá. Tuy nhiên, nếu patch thay đổi query database hoặc concurrency, cần ít nhất kiểm tra hiệu năng mục tiêu và giám sát sau deploy; không thể bỏ qua chỉ vì emergency.

### Không để emergency trở thành đường phát hành mặc định

Theo dõi số lần emergency release, nguyên nhân, nhóm dịch vụ, thời gian phê duyệt, kiểm tra bị hoãn và số lỗi phát sinh. Nếu một nhóm thường xuyên cần emergency vì quy trình chuẩn chậm hoặc chất lượng thay đổi thấp, đó là vấn đề hệ thống cần cải thiện.

## 14. Post-implementation review và cập nhật quy trình

Sau khi tác động khẩn cấp đã được kiểm soát, tổ chức cần xem lại cách phát hành để bảo đảm các quyết định, ngoại lệ và bằng chứng được hoàn thiện.

### Nội dung review

- Mức khẩn cấp có được phân loại đúng không?
- Biện pháp containment/mitigation có được cân nhắc trước release không?
- Phạm vi thay đổi có tối thiểu và phù hợp không?
- Review, test và approval có đáp ứng chính sách không?
- Ngoại lệ nào đã được sử dụng và đã đóng chưa?
- Artifact, digest và deployment record có đầy đủ không?
- Rollout có tuân thủ guardrail và stop condition không?
- Có tác động phụ, lỗi mới hoặc dữ liệu cần đối soát không?
- Runbook và danh bạ escalation có chính xác không?
- Có thể giảm thời gian xử lý ở lần sau mà không giảm kiểm soát không?

### Hành động follow-up

Chuyển phát hiện thành task có owner và deadline:

- Thêm test hồi quy cho lỗi đã xảy ra.
- Sửa pipeline hoặc policy gate.
- Tự động hóa bước xác minh thủ công.
- Cập nhật runbook, dashboard và alert.
- Thu hồi quyền khẩn cấp đã cấp tạm.
- Đóng hoặc gia hạn ngoại lệ theo phê duyệt.
- Cập nhật release manifest và known-good rollback mapping.
- Cải thiện quy trình build, signing hoặc artifact retention.

Không đóng incident chỉ vì patch đã deploy nếu vẫn còn hành động containment, kiểm tra dữ liệu hoặc rủi ro bảo mật chưa được xử lý.

## 15. Mẫu emergency release record

Mẫu YAML sau minh họa cách liên kết incident, lý do, thay đổi, kiểm tra, approval, artifact, rollout và follow-up. Điều chỉnh theo công cụ quản lý thực tế.

~~~yaml
emergency_release:
  id: "ER-2026-041"
  incident_id: "INC-2026-318"
  severity: "critical"
  reason: "Vulnerability affecting an exposed production endpoint"
  impact:
    services:
      - "order-api"
    environments:
      - "production"
    user_impact: "Checkout requests are at risk"
  decision:
    declared_by: "Incident Commander"
    approved_by:
      - "Service Owner"
      - "Security Incident Lead"
    decided_at: "2026-12-01T10:15:00Z"
  change:
    repository: "scm.example.internal/orders/order-api"
    commit: "[full commit SHA]"
    pull_request: "[PR reference]"
    scope: "Validate and reject malformed request header"
  validation:
    unit_tests: "passed"
    targeted_regression: "passed"
    security_scan: "passed"
    integration_test:
      status: "deferred"
      reason: "External test environment unavailable during incident"
      owner: "Order Platform"
      due: "[approved deadline]"
  artifact:
    repository: "registry.example.internal/orders/order-api"
    tag: "[release tag]"
    digest: "[immutable artifact digest]"
    build_run: "[pipeline run ID]"
  rollout:
    strategy: "canary_then_progressive"
    stop_conditions:
      - "Error rate exceeds approved threshold"
      - "Checkout synthetic test fails"
    rollback_target:
      release: "[known-good release]"
      digest: "[known-good digest]"
  deployment:
    deployment_id: "[deployment ID]"
    started_at: "[timestamp]"
    completed_at: "[timestamp]"
    runtime_digest_verified: true
    post_deploy_validation: "passed"
  follow_up:
    - item: "Complete deferred integration test"
      owner: "Order Platform"
      due: "[date]"
      status: "open"
  review:
    reviewer: "[post-implementation reviewer]"
    due: "[date]"
~~~

Các giá trị trong dấu ngoặc vuông là chỗ điền dữ liệu thực. Không đưa secret, token hoặc thông tin khai thác nhạy cảm vào record dùng chung. Ngoại lệ phải được theo dõi đến khi có kết quả đóng.

## 16. Ví dụ: phát hành khẩn cấp để vá lỗi xác thực

Một API production phát hiện lỗ hổng cho phép một dạng request header bất thường vượt qua validation. Security team xác định endpoint đang public và cần vá ngay. Trong lúc chuẩn bị patch, nhóm gateway có thể chặn tạm pattern request nguy hiểm bằng một rule đã được kiểm tra, giúp giảm khả năng khai thác trong thời gian build.

**Phân loại:** Incident commander xác nhận mức critical dựa trên khả năng khai thác và phạm vi endpoint. Security lead và service owner được gọi vào incident bridge. Emergency change record được tạo và gắn với security case.

**Phạm vi:** Nhóm chỉ sửa validation của header và thêm regression test cho request gây lỗi. Không gộp refactor middleware hoặc nâng framework nếu không cần thiết.

**Kiểm tra:** Reviewer độc lập xem diff và xác nhận logic không làm suy yếu các header hợp lệ. Unit test, regression test, build, secret scan và dependency scan đạt. Integration suite bên ngoài tạm thời chưa chạy được; ngoại lệ có owner, deadline và test thay thế được phê duyệt.

**Artifact:** Pipeline tạo image mới từ commit đã review. Release record lưu build run, digest, scan result và known-good digest. Image được triển khai canary trên một phần instance; synthetic request hợp lệ phải pass và request lỗi phải bị từ chối.

**Rollout:** Khi canary đạt, nhóm mở rộng rollout theo batch. Nếu error rate tăng hoặc checkout synthetic test fail, dừng rollout và quay lại artifact đã biết tốt, đồng thời giữ gateway mitigation nếu cần.

**Xác minh:** Sau deploy, runtime digest được đối chiếu với release record. Security team chạy kiểm tra an toàn để xác nhận request bất thường không còn vượt validation; nhóm theo dõi error rate, latency và checkout success. Integration test bị hoãn được hoàn tất theo deadline và ngoại lệ được đóng.

**Review:** Nhóm đánh giá vì sao validation ban đầu thiếu, bổ sung regression test và cập nhật security test suite. Gateway rule tạm thời được gỡ sau khi xác nhận bản vá và điều kiện bảo vệ thay thế đã hoạt động.

Ví dụ này thể hiện emergency release là một chuỗi quyết định và bằng chứng. Containment giảm rủi ro tức thời; patch được review và test theo phạm vi; artifact có thể truy vết; rollout có guardrail; ngoại lệ được đóng sau deploy.

## 17. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh tổ chức có thể phát hành khẩn cấp mà vẫn giữ được khả năng truy vết, quyết định và phục hồi. Reviewer nên xem hồ sơ đã hoàn thành hoặc kết quả diễn tập, không chỉ một quy trình trên giấy.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Emergency criteria | Severity model, trigger và ví dụ phân loại | Khi nào được dùng emergency path? |
| Authority | Role matrix, break-glass procedure, MFA và audit | Ai được tuyên bố, phê duyệt và triển khai? |
| Incident/change linkage | Incident ID, emergency change record và timeline | Lý do và quyết định có truy vết được không? |
| Scope/blast radius | Diff, component inventory, data/dependency impact | Thay đổi có nhỏ nhất và phạm vi đã rõ không? |
| Review | PR/MR, reviewer, approval và exception | Có review phù hợp rủi ro không? |
| Validation | Test matrix, scan, policy report và deferred check | Kiểm tra nào bắt buộc, kiểm tra nào hoãn và ai chấp nhận? |
| Artifact | Build run, digest, provenance/signature và registry record | Artifact production có đúng nội dung đã phê duyệt không? |
| Rollout | Canary/batch plan, guardrail, stop condition và dashboard | Có thể phát hiện lỗi và dừng kịp thời không? |
| Rollback | Known-good digest, compatibility và recovery plan | Có thể quay lui hoặc roll-forward an toàn không? |
| Communication | Incident channel, audience và status update | Các nhóm liên quan có nhận thông tin đúng lúc không? |
| Post-deploy | Runtime verification, smoke test, SLI và security validation | Thay đổi đã đạt mục tiêu chưa? |
| Exception closure | Owner, deadline, review và completion evidence | Các kiểm tra bị hoãn có được hoàn tất không? |
| Post-implementation review | Review record và corrective actions | Quy trình có được cải thiện sau emergency không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao quy trình emergency release, cần chứng minh:

- Có tiêu chí phân loại emergency và điều kiện không được dùng emergency path.
- Có vai trò tuyên bố, phê duyệt, triển khai và chấp nhận rủi ro.
- Quyền break-glass có MFA, audit, scope và thời hạn.
- Emergency change record liên kết incident, source, test, artifact và deployment.
- Phạm vi thay đổi và blast radius được đánh giá.
- Có review mã nguồn phù hợp rủi ro hoặc ngoại lệ có thẩm quyền.
- Required checks được xác định; kiểm tra bị hoãn có owner và deadline.
- Artifact được build trong quy trình có thể truy vết và có digest.
- Có rollout strategy, guardrail, stop condition và rollback/roll-forward plan.
- Có kênh thông báo và người điều phối.
- Runtime verification, smoke/business/security validation được thực hiện.
- Ngoại lệ và follow-up được đóng bằng bằng chứng.
- Có post-implementation review và hành động cải tiến.

Nếu tổ chức chưa thử quy trình dưới điều kiện áp lực, hãy diễn tập một tình huống phù hợp và đo thời gian ra quyết định, cấp quyền, build, approval, deploy và rollback. Không đánh dấu readiness chỉ vì tài liệu có đầy đủ các tiêu đề.

## 18. Checklist kết thúc đánh giá

Trước khi ORR xác nhận emergency release sẵn sàng, hãy kiểm tra:

- Tình huống đáp ứng tiêu chí khẩn cấp và có incident/change ID.
- Containment và mitigation đã được cân nhắc.
- Mức độ, tác động và lý do không thể chờ release thông thường được ghi rõ.
- Incident commander, service owner, approver và on-call được chỉ định.
- Quyền khẩn cấp có scope, MFA, audit và thời hạn.
- Phạm vi thay đổi nhỏ nhất và blast radius đã được đánh giá.
- Source revision, PR/MR và review có thể truy vết.
- Test/scan tối thiểu phù hợp rủi ro đã đạt; ngoại lệ có người duyệt và deadline.
- Artifact có build run, digest và provenance phù hợp.
- Release record liên kết source, evidence, artifact và deployment.
- Rollout có guardrail, stop condition và người theo dõi.
- Rollback hoặc roll-forward plan phù hợp với thay đổi dữ liệu.
- Truyền thông đến đúng nhóm và không làm lộ thông tin nhạy cảm.
- Runtime digest, smoke test, SLI và mục tiêu sửa lỗi được xác minh.
- Kiểm tra bị hoãn đã hoàn tất và ngoại lệ được đóng.
- Post-implementation review có owner và hành động cải tiến.

Emergency release tốt giúp tổ chức xử lý rủi ro nhanh nhưng vẫn biết ai quyết định, thay đổi gì, artifact nào được triển khai, kiểm tra nào đã thực hiện và cách phục hồi nếu kết quả không như mong đợi. Khi những thông tin đó được ghi nhận ngay trong incident và release record, việc phát hành khẩn cấp vẫn có thể được kiểm toán, bàn giao và cải thiện sau sự cố.
