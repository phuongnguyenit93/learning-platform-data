# Phát hiện đường vòng xuất hiện sau khi áp dụng biện pháp quá khó dùng

Một biện pháp bảo mật có thể đúng về mặt kỹ thuật nhưng vẫn làm tăng rủi ro nếu người dùng không thể hoàn thành công việc theo cách được hỗ trợ. Khi security gate chậm, yêu cầu phê duyệt không rõ, runner thiếu công cụ, credential hết hạn liên tục hoặc quy trình ngoại lệ mất nhiều ngày, nhóm phát triển có thể tìm cách làm việc bên ngoài luồng chuẩn. Họ có thể dùng personal access token, tải artifact về máy rồi upload thủ công, chạy build trên laptop, bỏ qua scanner, dùng registry khác hoặc tạo workflow riêng không có kiểm soát. Những hành động này thường xuất phát từ nhu cầu hoàn thành công việc, nhưng tạo ra vùng mù về danh tính, nguồn gốc artifact, secret và kiểm toán.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xem đường vòng là tín hiệu cho thấy thiết kế kiểm soát và trải nghiệm vận hành đang không khớp. Mục tiêu không phải chỉ tìm người vi phạm. Cần phát hiện hành vi lệch khỏi luồng chuẩn, đánh giá nguyên nhân gây ma sát, đo rủi ro phát sinh và cải tiến quy trình để con đường an toàn cũng là con đường dễ sử dụng. Việc phát hiện phải dựa trên telemetry, xu hướng và ngữ cảnh; không suy luận ý định xấu chỉ từ một lần thao tác thủ công.

## 1. Đường vòng là gì trong pipeline CI/CD?

Đường vòng là hành động hoặc luồng xử lý được tạo ra để tránh, thay thế hoặc làm mất hiệu lực một kiểm soát đã được thiết kế. Đường vòng có thể là cố ý, tạm thời hoặc phát sinh từ công cụ phụ trợ mà nhóm không nhận ra đang vượt ranh giới tin cậy.

Ví dụ thường gặp:

- Dùng personal access token hoặc credential cá nhân vì workload identity/OIDC khó cấu hình.
- Copy artifact qua máy trạm, file share hoặc storage cá nhân vì pipeline handoff không ổn định.
- Chạy build trên laptop hoặc runner tự quản lý vì runner chuẩn đang xếp hàng quá lâu.
- Tắt security gate, đánh dấu `continue-on-error` hoặc bỏ required check để kịp release.
- Dùng registry, package mirror hoặc image tag khác vì registry chuẩn bị chặn hoặc chậm.
- Tạo pipeline riêng để tránh reusable workflow hoặc approval bắt buộc.
- Đưa secret vào biến thường, file `.env`, cache hoặc script để tránh quy trình cấp quyền.
- Dùng tài khoản dùng chung để nhiều người có thể deploy khi approval workflow khó thao tác.
- Chạy scanner ngoài pipeline rồi chỉ upload kết quả cuối, làm mất liên kết với commit/digest.
- Dùng tag `latest` hoặc tải artifact từ run gần nhất vì cơ chế handoff chính xác khó sử dụng.

Không phải mọi thao tác ngoài luồng đều là đường vòng nguy hiểm. Một bước thủ công có thể là kiểm soát break-glass được phê duyệt. Cần phân biệt quy trình ngoại lệ có kiểm soát với hành động không có owner, không có bằng chứng hoặc không được policy cho phép.

## 2. Vì sao kiểm soát quá khó dùng tạo ra rủi ro?

Khi con đường chuẩn tốn quá nhiều thời gian hoặc không giải quyết được nhu cầu thực tế, người dùng tối ưu cho việc hoàn thành công việc trước mắt. Nếu không có lựa chọn an toàn tương đương, họ có thể tự tạo giải pháp với ít kiểm soát hơn.

Nguyên nhân ma sát thường gặp:

- **Thời gian chờ:** runner, scanner, approval hoặc access request chậm và không có SLA rõ.
- **Thiếu khả năng tự phục vụ:** developer phải nhờ admin cho các quyền đọc thông thường hoặc tạo project scanner.
- **Lỗi khó hiểu:** gate báo fail nhưng không chỉ ra finding, owner, hướng sửa hoặc cách yêu cầu review.
- **Quy tắc không nhất quán:** repository khác nhau áp dụng policy hoặc template khác nhau cho cùng loại workload.
- **Thiếu tài liệu:** người dùng không biết cách cấu hình OIDC, cache, artifact handoff hoặc exception.
- **Tích hợp kém:** scanner không hỗ trợ ngôn ngữ/framework, registry không tương thích hoặc output không đến được ticket/PR.
- **Yêu cầu quá rộng:** gate chặn cả finding cũ, môi trường thử nghiệm hoặc thay đổi không có đường xử lý phù hợp.
- **Phê duyệt khó dự đoán:** không rõ ai duyệt, cần bằng chứng gì và mất bao lâu.
- **Không có cơ chế phục hồi:** token/runner bị revoke nhưng không có hướng dẫn thay thế hoặc rollback.

Khi những vấn đề này lặp lại, đường vòng có thể trở thành “quy trình thực tế” dù không có tài liệu hay người chịu trách nhiệm. Vì vậy, số lượng bypass và hành vi ngoài luồng cần được phân tích cùng với latency, tỷ lệ lỗi và phản hồi của người dùng.

## 3. Xác định luồng chuẩn và ranh giới cần giám sát

Không thể phát hiện đường vòng nếu không biết quy trình được phê duyệt trông như thế nào. Hãy lập bản đồ luồng chuẩn từ source đến deploy:

1. Source được lấy từ repository, branch/ref và commit đã xác minh.
2. Workflow được review, pin dependency/action và chạy trên runner phù hợp.
3. Job nhận identity/secret theo scope tối thiểu.
4. Build tạo artifact có digest, SBOM và provenance.
5. Scanner và security gate đánh giá đúng commit hoặc digest.
6. Artifact được lưu trong registry/kho đã phê duyệt.
7. Promotion/deploy dùng digest bất biến và approval theo environment.
8. Audit record liên kết source, workflow run, artifact, identity và deployment.

Với mỗi bước, ghi rõ hệ thống được phép, identity, permission, artifact location, event và owner. Luồng chuẩn cần mô tả cả cách xử lý lỗi, retry và ngoại lệ; nếu không, người dùng sẽ phải tự tìm đường khi luồng bình thường gặp sự cố.

## 4. Xây dựng danh mục tín hiệu đường vòng

Kết hợp các tín hiệu kỹ thuật với tín hiệu ma sát vận hành. Một sự kiện đơn lẻ có thể vô hại; một chuỗi sự kiện lặp lại hoặc xảy ra trên tài sản nhạy cảm có thể cho thấy kiểm soát đang bị né tránh.

| Nhóm tín hiệu | Ví dụ quan sát | Rủi ro cần đánh giá |
|---|---|---|
| Bypass gate | Required check bị tắt, skip hoặc override thường xuyên | Artifact đi tiếp mà thiếu kiểm soát |
| Credential lệch chuẩn | Personal token, key dài hạn hoặc user credential xuất hiện trong job | Mất truy vết workload và tăng quyền |
| Runner ngoài luồng | Runner cá nhân, pool lạ hoặc build ngoài CI | Mất kiểm soát môi trường thực thi |
| Artifact di chuyển thủ công | Upload/download từ file share hoặc storage không duyệt | Mất provenance và digest continuity |
| Registry/dependency khác | Pull/push đến endpoint ngoài allowlist | Package bị thay thế hoặc kiểm tra không đầy đủ |
| Workflow riêng | Pipeline mới bỏ qua reusable workflow/template | Policy drift và thiếu audit |
| Secret handling bất thường | Secret xuất hiện trong log, file hoặc cache | Credential leakage |
| Approval ngoại lệ | Bypass/exception lặp lại cho cùng bước | Policy không phù hợp hoặc thiếu năng lực xử lý |
| Build/release không tương ứng | Deploy digest không có producer run hợp lệ | Source-to-deploy trace bị đứt |
| Ma sát người dùng | Thời gian chờ cao, ticket bị mở lại, yêu cầu trợ giúp lặp | Nguyên nhân gốc thúc đẩy đường vòng |

Danh mục cần được điều chỉnh theo nền tảng CI, registry, identity provider và cách deploy thực tế. Không thu thập dữ liệu cá nhân không cần thiết; tập trung vào workload, repository, workflow, credential reference và sự kiện kỹ thuật.

## 5. Theo dõi dấu hiệu bỏ qua security gate

Gate bị bypass có thể để lại dấu vết trong cấu hình, event hoặc trạng thái job. Theo dõi:

- Thay đổi required status check, branch protection hoặc environment protection.
- Job scan bị xóa, đổi tên, đổi dependency hoặc condition để không chạy.
- `continue-on-error`, `allow_failure`, skip flag hoặc override được thêm vào workflow.
- Finding được suppress hàng loạt hoặc baseline tăng bất thường trước release.
- Release được tạo khi scanner timeout, report thiếu hoặc trạng thái là incomplete.
- Người dùng yêu cầu bypass cùng một rule qua nhiều release.
- Workflow thủ công chạy publish/deploy nhưng không có decision record tương ứng.

Liên kết sự kiện với commit thay đổi workflow, reviewer, run ID/attempt và artifact digest. Một thay đổi có approval vẫn cần được đánh giá về tác động; approval không tự chứng minh gate mới tương đương gate cũ.

## 6. Phát hiện credential và secret được dùng ngoài thiết kế

Credential cá nhân hoặc token dài hạn thường xuất hiện khi workload identity khó dùng hoặc quyền cần thiết không được cấp đúng lúc. Đây là tín hiệu để rà soát cả hành vi lẫn trải nghiệm cấp quyền.

Các dấu hiệu:

- User token được dùng từ runner hoặc service account thay cho workload identity.
- Một credential xuất hiện ở nhiều repository/job không có quan hệ.
- Token có scope rộng hơn hành động thực tế, ví dụ admin token chỉ để tải package.
- Secret manager audit ghi nhận secret được đọc bởi workflow/job mới.
- Credential được dùng ngoài thời gian run hoặc từ IP/agent khác runner đã cấp.
- Secret bị copy vào variable, `.env`, cache, artifact hoặc command line.
- Tài khoản dùng chung được dùng để deploy thay cho approval theo danh tính cá nhân.

Không ghi giá trị secret vào alert. Chỉ lưu loại credential, principal ID, secret reference đã khử giá trị, scope, nguồn sử dụng và request ID. Nếu có dấu hiệu lộ credential, kích hoạt quy trình revoke/rotate và điều tra các tài nguyên mà credential có thể truy cập.

## 7. Phát hiện artifact đi qua kênh không được kiểm soát

Khi handoff chính thức chậm hoặc không ổn định, nhóm có thể chuyển artifact bằng cách thủ công. Đường đi này dễ làm mất liên kết giữa source, producer run, digest và deployment.

Theo dõi:

- Artifact/package được tải lên storage hoặc registry không nằm allowlist.
- File build được gửi qua file share, object storage cá nhân hoặc thiết bị ngoài quy trình.
- Deployment sử dụng digest không có producer run/attestation tương ứng.
- Cùng version label nhưng digest thay đổi giữa các môi trường.
- Artifact được build ngoài runner được quản lý hoặc thiếu SBOM/provenance.
- Một máy trạm hoặc user identity thực hiện publish trực tiếp.
- Registry tag bị di chuyển hoặc artifact được ghi đè sau khi gate pass.

Không chỉ chặn endpoint lạ. Hãy cải thiện tốc độ, độ tin cậy và khả năng truy xuất của registry chuẩn; cung cấp cách promote cùng digest qua staging/production và thông báo rõ khi artifact hết retention.

## 8. Phát hiện runner và build ngoài luồng

Runner chuẩn có thể thiếu capacity hoặc toolchain cần thiết, khiến nhóm tự dựng runner hoặc build trên máy cá nhân. Những môi trường này có thể không được vá, không có network policy và có credential lưu lâu dài.

Telemetry nên bao gồm:

- Runner ID, pool, image digest, OS/architecture và owner.
- Job/run ID được phân công và workflow revision.
- Thời điểm provision, registration, de-registration và cleanup.
- Image/toolchain thay đổi ngoài quy trình.
- Kết nối đến registry, package mirror và cloud API.
- Cache/workspace còn tồn tại sau job.
- Build/deploy event không có runner identity được quản lý.

Nếu cần self-hosted runner cho workload đặc biệt, cung cấp pool được quản lý với image pin, isolation, egress control và lifecycle rõ ràng. Đừng để người dùng phải chọn giữa chờ runner vô thời hạn và dùng máy cá nhân.

## 9. Phát hiện workflow hoặc integration tự tạo

Workflow riêng có thể là nhu cầu hợp lệ, nhưng cũng có thể trở thành cách né template, scan hoặc approval chuẩn.

Tín hiệu cần xem xét:

- Repository mới tạo workflow publish/deploy không dùng template được duyệt.
- Workflow gọi action/reusable workflow từ nhánh hoặc tag di động.
- Permission mặc định tăng hoặc job nhận secret không có trong contract.
- Pipeline mới dùng runner pool hoặc registry khác.
- Workflow file thay đổi ngay trước release mà không có review tương ứng.
- Integration/webhook mới có quyền trigger workflow đặc quyền.
- Một nhóm duy trì nhiều script release riêng thay vì dùng pipeline chung.

Phân biệt thử nghiệm có kiểm soát với pipeline phát hành. Có thể cho phép workflow tùy chỉnh nếu nó đăng ký owner, khai báo risk tier, kế thừa policy bắt buộc và cung cấp bằng chứng tương đương.

## 10. Liên kết tín hiệu ma sát với hành vi ngoài luồng

Để tìm nguyên nhân gốc, cần nối sự kiện kỹ thuật với dữ liệu vận hành. Ví dụ, bypass gate tăng sau khi thời gian scanner P95 tăng; personal token xuất hiện sau khi yêu cầu OIDC mất nhiều ngày; artifact copy thủ công tăng khi registry gặp outage.

Các tín hiệu ma sát nên đo:

- Thời gian chờ runner theo pool và loại workload.
- Thời gian scan và tỷ lệ timeout/failure do hạ tầng.
- Thời gian chờ approval/access request và tỷ lệ yêu cầu bị trả lại.
- Tỷ lệ finding không có owner hoặc thiếu hướng dẫn khắc phục.
- Số ticket hỗ trợ lặp lại cho cùng integration/template.
- Tỷ lệ workflow phải dùng exception để hoàn tất release.
- Tỷ lệ retry, re-run và job bị hủy trước gate.
- Mức độ hài lòng của developer với quy trình release và self-service.

Khi một tín hiệu ma sát tăng cùng lúc với bypass, hãy kiểm tra quan hệ thời gian và repository/workflow bị ảnh hưởng. Tương quan không chứng minh nguyên nhân; cần phỏng vấn owner, xem log và thử tái hiện quy trình.

## 11. Chuẩn hóa event để tương quan

Hệ thống phát hiện cần nối event từ CI, source control, identity, secret manager, runner, network, registry, ticket và deployment.

Trường dữ liệu hữu ích:

- Timestamp UTC, event ID, source system và correlation ID.
- Organization/project/repository ID và service owner.
- Workflow ID/revision, run ID/attempt, job/step ID và trigger.
- Actor/workload identity, issuer/audience/subject và permission scope.
- Runner ID/pool/image digest.
- Secret reference, credential type và action (không chứa secret value).
- Artifact ID/digest, registry location và provenance reference.
- Gate/policy ID, decision, exception ID và approver.
- Request/ticket ID, wait duration và trạng thái hỗ trợ.
- Environment, deployment ID và runtime digest.

Chuẩn hóa timestamp và identity giúp phát hiện một chuỗi hành động xuyên hệ thống. Dùng ID ổn định thay cho tên hiển thị có thể đổi. Giữ dữ liệu nhạy cảm trong kho bằng chứng có kiểm soát và chỉ đưa trường cần thiết vào alert.

## 12. Tạo quy tắc phát hiện dựa trên chuỗi hành vi

Không nên coi một lần upload thủ công hoặc một lần override là bằng chứng vi phạm. Kết hợp nhiều tín hiệu, mức nhạy cảm của tài sản và lịch sử hành vi để ưu tiên điều tra.

Ví dụ chuỗi đáng chú ý:

1. Runner chuẩn có thời gian chờ tăng mạnh.
2. Repository bắt đầu chạy build trên runner chưa đăng ký.
3. Một user token cá nhân được dùng để push artifact.
4. Artifact xuất hiện trong registry ngoài allowlist.
5. Pipeline deploy production sử dụng digest đó mà không có provenance.

Chuỗi này có mức rủi ro cao hơn từng event riêng lẻ. Tuy nhiên, có thể tồn tại release khẩn cấp đã được phê duyệt; cần kiểm tra incident/change record và người chịu trách nhiệm trước khi kết luận.

### Ví dụ rule khái niệm

```yaml
rule:
  id: ci-release-workaround-pattern
  description: Detect release artifacts produced outside the approved pipeline path
  match:
    all:
      - artifact.publish == true
      - target.environment in [staging, production]
    any:
      - producer.runner_managed == false
      - producer.identity_type == personal_token
      - artifact.provenance_verified == false
      - artifact.registry_in_allowlist == false
      - required_gate.overridden == true
  enrich:
    include_wait_metrics: true
    include_recent_exceptions: true
    include_service_owner: true
  severity: risk_based
  response: validate_context_and_preserve_evidence
```

Đây là logic minh họa, không phải schema SIEM cụ thể. Cần ánh xạ field từ nguồn telemetry thật, xác minh event và thử trên dữ liệu lịch sử trước khi bật cảnh báo tự động.

## 13. Phân loại và ưu tiên điều tra

Ưu tiên dựa trên tác động có thể xảy ra, độ tin cậy của tín hiệu và khả năng đường vòng đã được dùng để phát hành.

| Mức | Ví dụ | Hành động ban đầu |
|---|---|---|
| Critical | Artifact production không provenance; secret/signing key bị dùng từ runner lạ; deploy ngoài approval | Kích hoạt incident response, bảo toàn bằng chứng, hạn chế identity và đánh giá artifact/runtime |
| High | Personal token ghi registry, gate bị override lặp lại, runner không quản lý xử lý release | Điều tra ưu tiên, tạm dừng luồng nhạy cảm theo policy, xác minh owner và credential |
| Medium | Workflow riêng bỏ template, approval/access request chậm, registry ngoài luồng chỉ dùng ở staging | Xác minh lý do, rà soát quyền và đưa vào kế hoạch cải tiến |
| Low/Informational | Thử nghiệm runner hoặc thao tác thủ công có ticket và giới hạn rõ | Ghi nhận, theo dõi xu hướng và cải thiện hướng dẫn |

Không mặc định hành vi ngoài chuẩn là độc hại. Alert cần nêu bằng chứng, context, tài sản, owner và câu hỏi cần xác minh. Hành vi lặp lại trên production hoặc có credential rộng cần ưu tiên cao hơn thao tác thử nghiệm không có secret.

## 14. Quy trình điều tra một đường vòng

Khi nhận tín hiệu:

1. Xác định hành động quan sát được, event ID, run ID/attempt, repository và target.
2. Xác minh source identity, trigger, workflow revision và actor/effective principal.
3. Tìm security control tương ứng: gate, runner, credential, registry, approval hoặc provenance.
4. Xác định luồng chuẩn và bước nào bị bỏ qua/thay thế.
5. Kiểm tra change/incident/exception record để xác định có ủy quyền hợp lệ không.
6. Đánh giá artifact digest, secret access, permission và deployment có thể bị ảnh hưởng.
7. Phỏng vấn owner về nguyên nhân ma sát: latency, lỗi, thiếu tài liệu, quyền hoặc thiếu tính năng.
8. Nếu có nguy cơ compromise, containment theo incident playbook; không chờ hoàn tất phân tích UX.
9. Ghi nguyên nhân gốc, hành động giảm thiểu và owner cải tiến.
10. Theo dõi xem đường vòng có giảm sau khi cải tiến hay chỉ chuyển sang cách khác.

Không xóa workflow, runner hoặc artifact đáng ngờ trước khi bảo toàn bằng chứng cần thiết. Nếu phải dừng hành động đang gây tác động, ghi rõ thời điểm và phạm vi containment.

## 15. Cải tiến kiểm soát để con đường an toàn dễ sử dụng

Phát hiện đường vòng chỉ có giá trị khi kết quả được dùng để sửa nguyên nhân. Một biện pháp tốt cần đạt mục tiêu bảo mật với chi phí sử dụng hợp lý.

Các cách cải tiến:

- **Paved road:** cung cấp template build/scan/release được duy trì, có ví dụ và mặc định an toàn.
- **Self-service:** cho phép owner tạo workload identity, scanner project, registry namespace hoặc access request theo policy mà không cần thao tác thủ công của admin.
- **Fast feedback:** đưa finding và lý do gate fail vào pull request, kèm hướng sửa và owner.
- **Predictable approval:** công bố approver, bằng chứng cần có, SLA và trạng thái request.
- **Risk-based gate:** phân biệt rủi ro mới/nghiêm trọng với backlog đã biết, môi trường thử nghiệm và finding không áp dụng.
- **Reliable runner:** tăng capacity, hỗ trợ toolchain chuẩn và cung cấp pool riêng cho workload đặc biệt.
- **Artifact continuity:** cung cấp handoff theo run ID/digest, promotion cùng digest và retention phù hợp.
- **Credential ergonomics:** làm mẫu OIDC/workload identity dễ tái sử dụng, token ngắn hạn và scope rõ.
- **Exception workflow:** có quy trình break-glass được audit, giới hạn target, thời hạn và review sau sự kiện.
- **Documentation/support:** hướng dẫn ngắn, troubleshooting và kênh hỗ trợ có owner.

Không giải quyết ma sát bằng cách tắt kiểm soát hoặc mở quyền rộng. Hãy giữ mục tiêu bảo mật và thay đổi cách đạt mục tiêu đó.

## 16. Thiết kế ngoại lệ có kiểm soát

Đôi khi cần hành động ngoài luồng trong sự cố, release khẩn cấp hoặc outage của hệ thống CI. Ngoại lệ phải được thiết kế trước, có thể quan sát và tự hết hiệu lực.

Hồ sơ ngoại lệ nên có:

- Requester, owner và approver độc lập nếu policy yêu cầu.
- Lý do, incident/change ticket và bước chuẩn không thể sử dụng.
- Action/target cụ thể, repository, environment và artifact digest.
- Credential/capability được cấp, scope và thời hạn.
- Biện pháp bù như review thủ công, scan độc lập, checksum và log bổ sung.
- Thời điểm bắt đầu, expiry và điều kiện thu hồi sớm.
- Người review sau sự kiện và kế hoạch quay lại luồng chuẩn.

Không dùng exception vô thời hạn để che một quy trình chuẩn bị lỗi. Nếu cùng một ngoại lệ xuất hiện thường xuyên, cần xem đó là backlog cải tiến của nền tảng.

## 17. Đo lường mức ma sát và mức độ đường vòng

Không có một chỉ số đơn lẻ thể hiện chất lượng kiểm soát. Kết hợp chỉ số ma sát, hành vi ngoài luồng, chất lượng bảo mật và kết quả khắc phục.

| Nhóm | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Runner | Median/P95 queue time, timeout rate, retry rate | Thời gian chờ cao có thể thúc đẩy build ngoài luồng |
| Scanner/gate | Scan duration, failure rate, gate false-positive rate | Gate chậm hoặc khó hiểu làm tăng yêu cầu override |
| Approval | Median/P95 approval wait, requests returned for missing evidence | Quy trình phê duyệt khó dự đoán tạo động lực tìm người duyệt ngoài luồng |
| Identity | OIDC setup lead time, personal token count, long-lived credential count | Khó cấu hình workload identity có thể thúc đẩy dùng credential cá nhân |
| Artifact | Manual transfer count, external registry use, provenance coverage | Handoff thiếu ổn định làm đứt chuỗi nguồn gốc |
| Bypass | Gate override rate, exception recurrence, skipped required check | Đo mức kiểm soát bị né và tần suất ngoại lệ |
| Adoption | Approved template adoption, managed runner usage, paved-road completion | Đo mức độ luồng chuẩn được sử dụng |
| Security outcome | Unverified deploy count, credential exposure, incidents from shadow paths | Đo tác động rủi ro thực tế |

Phân tích theo repository, service criticality, environment và loại workflow. Báo cáo cả mẫu số: số release, số run hoặc số request có liên quan. Một số lượng bypass tăng có thể do telemetry tốt hơn; cần đối chiếu với coverage và mức xác nhận.

## 18. Kiểm tra cải tiến có thực sự giảm đường vòng

Sau khi thay đổi runner, gate hoặc quy trình cấp quyền, theo dõi trước/sau trong một khoảng thời gian đủ đại diện.

- Xác định baseline: queue time, approval latency, override rate, token type, artifact path và exception recurrence.
- Chọn nhóm pilot có repository/service tương tự.
- Công bố thay đổi, owner, cách dùng và kênh phản hồi.
- Theo dõi adoption của template/runner/identity mới.
- So sánh tỷ lệ đường vòng trên số release/run tương ứng.
- Kiểm tra chất lượng kiểm soát: scan coverage, provenance verification, least privilege và audit completeness.
- Phỏng vấn nhóm dùng thử về bước còn khó và trường hợp không được hỗ trợ.
- Kiểm tra xem hành vi ngoài luồng có giảm thật hay chuyển sang một kênh khác.
- Mở rộng khi kết quả tốt và có kế hoạch rollback nếu kiểm soát bị suy yếu.

Một cải tiến thành công vừa giảm ma sát vừa giữ hoặc nâng chất lượng bằng chứng. Nếu thời gian release giảm nhưng số deploy không provenance tăng, đó không phải cải tiến bảo mật.

## 19. Ví dụ luồng phát hiện và cải tiến

```mermaid
flowchart TD
    A[Collect CI, identity, runner, registry and support signals] --> B[Normalize by repository, run and artifact digest]
    B --> C[Detect behavior outside approved path]
    C --> D[Correlate with queue, scan and approval friction]
    D --> E{Authorized exception?}
    E -->|Yes| F[Verify scope, expiry and compensating controls]
    E -->|No or unclear| G[Assess artifact, credential and deployment risk]
    G --> H{Potential compromise or unsafe release?}
    H -->|Yes| I[Contain and preserve evidence]
    H -->|No| J[Interview owner and identify friction cause]
    F --> J
    I --> K[Remediate security exposure]
    J --> L[Improve paved road, self-service or feedback]
    K --> L
    L --> M[Measure adoption, bypass rate and control quality]
    M --> N[Review whether workaround behavior declined]
```

Ví dụ: nhiều nhóm dùng token cá nhân để publish image vì OIDC trust setup cần yêu cầu admin cho từng repository. Nhóm platform ghi nhận personal token trong audit log registry, liên kết với workflow/run và đo thời gian cấp identity. Sau đó họ tạo reusable OIDC template có subject claim theo repository/workflow, tài liệu cấu hình và self-service onboarding. Họ theo dõi số token cá nhân, tỷ lệ publish bằng workload identity, thời gian onboarding và provenance coverage. Token cũ được revoke sau khi owner xác nhận chuyển đổi và kiểm tra quyền cũ không còn hoạt động.

## 20. Checklist phát hiện và xử lý đường vòng

- [ ] Luồng chuẩn từ source đến deploy được mô tả cùng identity, permission, runner, artifact và owner.
- [ ] Có inventory các gate, exception, runner pool, registry và credential được phê duyệt.
- [ ] Theo dõi thay đổi required check, bypass, suppression và continue-on-error.
- [ ] Theo dõi personal token, long-lived credential và secret access ngoài pattern.
- [ ] Theo dõi build ngoài runner, workflow riêng và runner image không được quản lý.
- [ ] Theo dõi artifact transfer, registry ngoài allowlist và deploy thiếu provenance.
- [ ] Thu thập queue time, scan latency, approval wait và support request để đo ma sát.
- [ ] Event được chuẩn hóa và liên kết bằng repository, run/attempt, identity và digest.
- [ ] Alert có context, owner, mức rủi ro và bước xác minh; không suy đoán ý định.
- [ ] Ngoại lệ có requester, approver, target, digest, mitigation, expiry và review.
- [ ] Có playbook containment cho credential, runner và artifact đáng ngờ.
- [ ] Cải tiến paved road, self-service, fast feedback và runner capacity theo nguyên nhân gốc.
- [ ] Đo adoption của luồng chuẩn cùng tỷ lệ bypass và chất lượng security evidence.
- [ ] Kiểm tra đường vòng có giảm hay chỉ chuyển sang kênh khác sau cải tiến.
- [ ] Loại bỏ workflow/credential/exception cũ sau khi luồng thay thế được xác minh.

## 21. Hồ sơ cần lưu để kiểm toán

Với mỗi hành vi ngoài luồng hoặc đợt cải tiến, lưu:

1. **Hành vi:** event ID, loại đường vòng, thời điểm, repository, workflow/run/attempt và target.
2. **Danh tính/quyền:** initiator, workload identity, credential type/reference, scope, runner và effective principal.
3. **Artifact:** artifact ID/digest, registry, producer run, provenance, SBOM, scan và deployment digest.
4. **Kiểm soát:** gate/policy revision, trạng thái required check, override/exception ID, approver và expiry.
5. **Ngữ cảnh ma sát:** queue/scan/approval latency, lỗi tích hợp, ticket hỗ trợ và phản hồi owner.
6. **Đánh giá:** mức rủi ro, bằng chứng, quyết định có được ủy quyền không và người triage.
7. **Phản hồi:** containment, revoke/rotate, quarantine, rollback, remediation và người chịu trách nhiệm.
8. **Cải tiến:** nguyên nhân gốc, thay đổi template/runner/identity/gate, owner, rollout và rollback plan.
9. **Kết quả:** adoption, bypass/exception rate, latency, provenance coverage, least-privilege compliance và incident trend.
10. **Bảo toàn:** log/report reference, digest, access control, retention và hold liên quan.

Rà soát lại khi thay security gate, runner platform, identity flow, registry hoặc quy trình approval. Đường vòng lặp lại là dữ liệu về chất lượng thiết kế kiểm soát. Phát hiện đúng cần nối hành vi với rủi ro và nguyên nhân ma sát; cải tiến đúng cần làm cho luồng chuẩn dễ dùng, nhanh và có bằng chứng hơn, đồng thời giữ nguyên yêu cầu đặc quyền tối thiểu và khả năng truy vết từ source đến deploy.
