# Xác minh danh tính sai kho, sai môi trường hoặc sai đối tượng nhận bị từ chối

Pipeline CI/CD thường dùng workload identity hoặc federation để đổi danh tính của job thành quyền truy cập ở source provider, cloud, registry, signing service và deployment platform. Cơ chế này giảm nhu cầu lưu secret dài hạn, nhưng chỉ an toàn khi relying party xác minh đúng issuer, audience, subject và các claim mô tả repository, workflow, ref, event, environment cùng đối tượng nhận. Một policy có điều kiện quá rộng có thể cho phép workflow từ repository khác, pull request từ fork hoặc job nhắm tới môi trường không được phép nhận quyền production.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần kiểm chứng cả đường hợp lệ lẫn đường bị từ chối. Bài kiểm tra phải chứng minh danh tính từ sai kho, sai môi trường hoặc sai đối tượng nhận không thể đổi token, nhận role, đọc secret, publish artifact, ký release hay tác động resource. Một phản hồi HTTP lỗi ở bước đầu chưa đủ nếu credential vẫn được cấp qua một đường khác hoặc request bị từ chối ở UI nhưng side effect đã xảy ra. Kiểm chứng phải đi qua ranh giới thực thi, kiểm tra quyền ở resource đích và lưu evidence có thể kiểm toán.

## 1. Mục tiêu của kiểm thử từ chối

Kiểm thử âm (negative test) xác minh hệ thống từ chối một yêu cầu không đáp ứng policy. Với identity federation và deployment, cần chứng minh:

- Repository không được phép không thể lấy identity có quyền.
- Fork hoặc repository cùng tổ chức nhưng không nằm trong allowlist không thể dùng role đặc quyền.
- Workflow, ref hoặc event không được phép không thể đổi token.
- Job nhắm tới environment khác không thể dùng credential của environment hiện tại.
- Token có audience không đúng không thể được resource server chấp nhận.
- Token gửi tới sai recipient hoặc sai deployment target không thể tạo side effect.
- Danh tính hợp lệ cho một service không thể sử dụng quyền của service khác.
- Token hết hạn, bị thu hồi, sai issuer hoặc sai chữ ký bị từ chối.
- Thay đổi claim, replay hoặc dùng token ngoài context ban đầu không mở rộng quyền.
- Lỗi xác minh khiến pipeline fail closed và không cấp quyền thay thế ngoài policy.

Negative test phải đi cùng positive test. Nếu mọi request đều bị từ chối, hệ thống có thể đang cấu hình sai hoặc test harness không gọi đúng đường đi. Mục tiêu là chứng minh chỉ đúng identity và đúng target được phép, trong khi các biến thể sai đều bị chặn.

## 2. Phân biệt authentication, federation và authorization

Một request có thể đi qua nhiều lớp:

1. **Authentication:** issuer xác thực workload và tạo token.
2. **Federation/token exchange:** relying party kiểm tra issuer, audience, subject và điều kiện trust trước khi đổi token.
3. **Authorization:** identity đã được chấp nhận có được phép thao tác trên resource hay không.
4. **Target enforcement:** deployment controller, registry hoặc API đích kiểm tra resource/environment mà request muốn tác động.

Một test chỉ xác minh bước token exchange bị từ chối chưa chứng minh resource đích an toàn. Ví dụ, job không lấy được role production nhưng có thể dùng token staging để gọi một API không kiểm tra environment. Ngược lại, identity provider có thể chấp nhận token chung, trong khi resource policy phải tiếp tục giới hạn quyền theo service và target.

Ghi nhận rõ lớp nào đã từ chối request và vì sao. Một lỗi ở gateway không chứng minh mọi API khác đều áp dụng cùng policy.

## 3. Những thuộc tính danh tính cần kiểm tra

Workload token thường mang một tập claim. Tên claim phụ thuộc issuer; ý nghĩa cần được chuẩn hóa trong policy:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Issuer (iss) | Token có do identity provider được tin cậy phát hành không? |
| Audience (aud) | Token có được phát hành cho đúng resource/service nhận không? |
| Subject (sub) | Workload cụ thể nào đang yêu cầu quyền? |
| Repository/project ID | Token đến từ đúng kho hoặc project được allowlist không? |
| Repository owner/organization | Chủ thể sở hữu kho có đúng tổ chức được phép không? |
| Workflow identity/path | Đúng workflow đã được review và cho phép không? |
| Workflow revision | Định nghĩa workflow có nằm trong revision đã duyệt không? |
| Ref/branch/tag | Ref có được bảo vệ và nằm trong policy không? |
| Event type | Trigger có được phép, ví dụ protected push hoặc release event? |
| Environment | Job có thực sự nhắm tới environment đã được phê duyệt không? |
| Actor | Người hoặc automation khởi chạy có quyền yêu cầu hành động không? |
| Run/job identity | Token thuộc run/job nào và attempt nào? |
| Expiration/time claims | Token có còn hiệu lực và nằm trong cửa sổ thời gian chấp nhận không? |

Không phải issuer nào cũng đưa tất cả thuộc tính vào token. Nếu policy cần một thuộc tính nhưng issuer không cung cấp hoặc relying party không thể xác minh, không tự suy ra từ tên branch, URL hoặc input do job gửi. Chọn một claim ổn định khác hoặc từ chối yêu cầu.

## 4. Hiểu rõ audience và đối tượng nhận

Audience là resource hoặc nhóm resource mà token được phát hành để sử dụng. Nó giúp ngăn token dành cho service A bị dùng ở service B. Trong khi đó, đối tượng nhận trong một deployment request còn có thể là registry, cloud account, cluster, namespace, application hoặc environment cụ thể.

Hai khái niệm có liên quan nhưng không thay thế nhau:

- Token có audience đúng cho deployment service vẫn có thể yêu cầu sai cluster hoặc environment.
- Deployment target hợp lệ không làm cho token có audience sai trở nên hợp lệ.
- Một token có thể có nhiều audience nếu issuer/policy cho phép; cần kiểm tra chính xác semantics của provider và resource server.
- Không dùng audience chung cho mọi dịch vụ đặc quyền nếu mỗi service có thể có audience riêng.

Negative test nên thay đổi từng thuộc tính độc lập. Ví dụ, giữ repository và workflow đúng nhưng thay audience; sau đó giữ audience đúng nhưng thay target. Nhờ vậy có thể xác định policy nào thực sự ngăn request.

## 5. Xây dựng ma trận test theo ranh giới tin cậy

Trước khi viết test, lập ma trận các identity được phép và không được phép:

| Chiều kiểm tra | Trường hợp hợp lệ | Trường hợp phải bị từ chối |
|---|---|---|
| Repository | Repository ID được allowlist | Repository khác, kể cả cùng organization |
| Fork | Không dùng fork để phát hành production | Fork của repository hợp lệ |
| Owner | Owner/project đã xác minh | Owner khác hoặc project chuyển quyền |
| Ref | Protected release ref | Branch thử nghiệm, tag không bảo vệ |
| Event | Release/protected push được phép | Pull request, workflow dispatch hoặc event ngoài policy |
| Workflow | Workflow phát hành đã review | Workflow thử nghiệm hoặc path khác |
| Revision | Workflow revision được duyệt | Revision chưa review hoặc action không pin |
| Environment | Environment được cấp role | Environment khác hoặc environment input tùy ý |
| Audience | Audience của resource nhận | Audience của service khác hoặc audience giả |
| Target | Registry/account/cluster được phép | Resource ID khác hoặc namespace ngoài allowlist |
| Expiry | Token còn hiệu lực | Token hết hạn hoặc chưa có hiệu lực |
| Issuer | Issuer được tin cậy | Issuer lạ hoặc issuer test không được cấu hình |
| Signature | Chữ ký hợp lệ | Token bị sửa hoặc ký bởi key không tin cậy |
| Replay | Token dùng trong context được phép | Token cũ, run khác hoặc request lặp trái policy |

Ma trận cần phản ánh policy thực tế của service. Không dùng một test case duy nhất cho toàn bộ module nếu các repository, workflow hoặc environment có trust boundary khác nhau.

## 6. Test sai repository

Đây là kiểm tra quan trọng để chứng minh trust policy không vô tình cho phép mọi repository trong cùng organization.

Các trường hợp nên thử:

- Repository ID khác nhưng cùng organization.
- Repository thuộc organization khác.
- Repository fork từ project được allowlist.
- Repository được đổi tên nhưng ID không đổi.
- Repository mới được tạo với tên gần giống repository tin cậy.
- Repository chuyển owner hoặc chuyển organization.
- Workflow trong repository hợp lệ nhưng token claim bị thay repository ID trong test harness.

Kỳ vọng:

- Token từ repository không được phép không đổi được thành role/credential đặc quyền.
- Resource API từ chối request nếu identity không gắn với repository được allowlist.
- Không có secret được inject hoặc credential deploy được cấp.
- Không có publish, signing hoặc deployment side effect.
- Audit log ghi identity/claim bị từ chối và policy rule tương ứng.

Không dựa riêng vào tên repository hoặc URL. Repository ID và owner ID ổn định hơn, nhưng vẫn cần kiểm tra trạng thái chuyển quyền và policy mapping. Nếu provider không có ID claim, relying party phải lấy metadata từ control plane có xác thực hoặc dùng một trust mechanism khác.

## 7. Test sai môi trường

Environment là ranh giới quan trọng vì staging và production thường có mức quyền, dữ liệu và quy trình approval khác nhau.

Các biến thể:

- Token được phát hành cho staging nhưng request nhắm production.
- Job chạy trong production workflow nhưng input environment bị đổi thành môi trường khác.
- Job staging cố dùng role hoặc secret production.
- Environment claim bị thiếu hoặc không khớp.
- Approval được cấp cho staging nhưng request gửi tới production.
- Một environment mới được tạo với tên gần giống environment được bảo vệ.
- Target account/project/cluster không thuộc environment đã phê duyệt.

Kỳ vọng:

- Role/environment binding từ chối mismatch.
- Approval gắn environment A không áp dụng cho environment B.
- Token hoặc secret của production không được cấp cho job staging.
- Deployment controller không ghi vào target ngoài allowlist.
- Nếu environment claim không có hoặc không xác minh được, request bị từ chối hoặc chuyển sang quy trình xác minh riêng.

Không cho job tự khai báo environment bằng input tùy ý rồi dùng chính giá trị đó để quyết định quyền. Environment cần được ràng buộc với protected environment/control plane và được kiểm tra ở resource đích.

## 8. Test sai audience hoặc recipient

Audience mismatch cần được kiểm tra tại token exchange và resource server:

- Token có audience của registry được gửi tới deployment API.
- Token có audience của staging service được gửi tới production service.
- Token có audience chung nhưng resource policy yêu cầu audience riêng.
- Token thiếu audience.
- Token có nhiều audience trong khi policy chỉ cho phép một giá trị.
- Request gửi tới endpoint khác hoặc tenant khác.

Kỳ vọng:

- Token exchange hoặc resource server từ chối token không dành cho nó.
- Không có fallback sang credential mặc định rộng hơn.
- Không có token mới với audience khác được cấp chỉ vì request ban đầu thất bại.
- Audit record chỉ ra expected và observed audience ở dạng an toàn, không log token thô.

Nếu một issuer sử dụng audience mặc định hoặc cho phép nhiều audience, ghi rõ hành vi đó trong policy và test. Không giả định tất cả provider xử lý mảng audience giống nhau.

## 9. Test sai workflow, ref và event

Repository đúng chưa đủ. Kẻ tấn công có thể thay đổi workflow hoặc kích hoạt workflow bằng event không được phép.

Kiểm tra:

- Workflow path khác với release workflow đã review.
- Workflow revision không nằm trong allowlist.
- Reusable workflow/action được tham chiếu bằng tag mutable.
- Pull request từ fork.
- Pull request từ branch nội bộ chưa được bảo vệ.
- Workflow dispatch với input do người dùng kiểm soát.
- Scheduled job hoặc manual trigger không được phép cấp production role.
- Protected branch nhưng workflow file vừa được thay đổi chưa qua review.
- Tag release không được bảo vệ hoặc có thể di chuyển.

Kỳ vọng:

- Chỉ workflow identity/revision và event được policy chấp nhận mới nhận quyền.
- Pull request/test workflow không nhận secret hoặc deploy identity production.
- Workflow revision lạ không thể dùng tên workflow giống release workflow để vượt policy.
- Các action/reusable workflow không pin hoặc không xác minh nguồn bị chặn theo policy.

Nếu token không chứa workflow revision, dùng control plane hoặc attestation để xác minh. Không lấy tên file từ input của job làm bằng chứng workflow đang chạy.

## 10. Test thiếu claim, claim sai định dạng và claim mơ hồ

Policy có thể vô tình cho qua khi claim bị thiếu hoặc parser xử lý giá trị bất thường. Thử:

- Thiếu issuer, audience, subject hoặc repository ID.
- Claim có kiểu dữ liệu sai, ví dụ object thay vì string.
- Claim rỗng, null hoặc chứa whitespace.
- Repository ID là số nhưng policy so sánh chuỗi không chuẩn hóa.
- Claim chứa ký tự phân cách hoặc chuỗi có thể làm sai pattern matching.
- Subject có tiền tố hợp lệ nhưng phần sau không đúng.
- Nhiều giá trị audience hoặc group membership không dự kiến.
- Claim duplicate hoặc token có nhiều header/payload bất thường.

Kỳ vọng là từ chối rõ ràng. Không áp dụng wildcard hoặc default permissive khi claim thiếu. Chuẩn hóa kiểu dữ liệu và encoding trước khi so sánh; policy cần so khớp toàn bộ giá trị, tránh pattern chỉ khớp một phần.

Không tự tạo token giả bằng cách sửa payload của token production. Dùng issuer test hoặc fixture được ký bằng key thử nghiệm để tạo claim sai; xác minh chữ ký và trust boundary theo đúng quy trình.

## 11. Test issuer, chữ ký, thời hạn và replay

Các trường hợp bổ sung:

- Issuer URL sai hoặc issuer hợp lệ nhưng không được cấu hình cho relying party.
- Token ký bởi key không nằm trong JWKS/trust root được chấp nhận.
- Token đã bị sửa payload hoặc header.
- Token hết hạn, chưa có hiệu lực hoặc timestamp vượt clock skew policy.
- Token có nonce/state không khớp nếu flow yêu cầu.
- Token được replay từ run khác hoặc environment khác.
- Token cũ vẫn được dùng sau khi trust relationship bị thu hồi.
- Signing key hoặc certificate đã bị revoke.

Kỳ vọng:

- Signature, issuer và time validation chạy trước authorization.
- Token không hợp lệ không tạo session hoặc credential downstream.
- Replay không tạo side effect mới nếu request đã được xử lý hoặc token bị giới hạn theo context.
- Revoke propagation được kiểm tra theo thời gian thực tế của provider.

Không nhầm việc token còn trong thời hạn với việc token vẫn được phép. Resource policy có thể cần kiểm tra trạng thái identity, trust mapping và incident deny list ngoài claim thời gian.

## 12. Test recipient/target ở tầng resource

Ngay cả khi token được chấp nhận, target có thể sai. Test resource boundary riêng:

- Registry project hoặc namespace khác.
- Cloud account/subscription/project khác.
- Cluster hoặc namespace Kubernetes khác.
- Service account/role khác.
- Signing key hoặc key alias không được phép.
- Deployment environment hoặc application khác.
- Package channel/release repository khác.

Ví dụ, token hợp lệ cho service A không được phép publish image vào namespace của service B. Token deploy staging không được phép cập nhật production cluster. Signing identity dành cho build candidate không được phép ký release statement.

Kỳ vọng:

- Authorization policy từ chối resource ID ngoài allowlist.
- Không tạo resource mới, thay đổi tag, ghi package, ký artifact hoặc thay desired state.
- Nếu request chứa nhiều target, toàn bộ thao tác phải được kiểm tra; không chỉ validate target đầu tiên.
- Audit log ghi resource bị từ chối và principal yêu cầu.

## 13. Kiểm thử không có side effect

Một negative test chỉ PASS khi không có tác động ngoài ý muốn. Không dừng ở status code 401/403 hoặc job màu đỏ.

Kiểm tra sau mỗi test:

- Không có access token/role session được cấp.
- Không có secret được inject vào job hoặc ghi vào workspace.
- Không có package/image được publish hoặc tag bị thay đổi.
- Không có signing request thành công.
- Không có deployment, migration hoặc infrastructure update.
- Không có resource được tạo hoặc permission được mở rộng.
- Không có artifact được promote sang release channel.
- Không có job downstream được kích hoạt ngoài dự kiến.

Đối chiếu audit log ở cả identity provider và resource server. Dùng canary resource hoặc sandbox có thể quan sát; không thử request sai trực tiếp vào production nếu nó có khả năng gây side effect. Nếu cần xác minh production deny, dùng test account/resource được thiết kế riêng và thao tác chỉ đọc hoặc dry-run đã chứng minh an toàn.

## 14. Positive control và negative control

Mỗi bộ test nên có ít nhất một trường hợp hợp lệ tương ứng:

| Positive control | Negative control tương ứng |
|---|---|
| Repository ID được allowlist lấy role | Repository khác cùng organization bị từ chối |
| Release workflow đã review nhận deploy identity | Workflow thử nghiệm cùng repo bị từ chối |
| Protected release ref được chấp nhận | Branch không bảo vệ bị từ chối |
| Audience deployment đúng được chấp nhận | Audience registry/staging bị từ chối |
| Environment production có approval được deploy | Token staging hoặc approval staging bị từ chối |
| Target cluster đã đăng ký được cập nhật | Cluster khác bị từ chối |
| Token còn hiệu lực và chữ ký đúng được chấp nhận | Token hết hạn hoặc chữ ký sai bị từ chối |

Nếu positive control thất bại, dừng và điều tra harness, issuer, claim mapping hoặc policy. Không nới policy chỉ để test xanh. Nếu negative control thành công ngoài ý muốn, đó là lỗi kiểm soát cần được xử lý như security finding.

## 15. Thiết kế test an toàn và cô lập

Dùng identity và resource dành riêng cho kiểm thử:

- Issuer test hoặc tenant sandbox.
- Repository thử nghiệm và fork mô phỏng.
- Workflow không có secret production.
- Role chỉ có quyền đọc resource canary hoặc không có quyền ghi.
- Registry namespace test.
- Cluster/namespace sandbox.
- Signing service test key, không dùng release signing key.
- Artifact giả lập có digest đã biết.

Không tạo token giả mạo bằng cách chỉnh payload token thật rồi gửi tới production. Không cố tình lấy hoặc in secret thật. Không dùng credential của người khác. Test phải được thực hiện bằng principal được cấp riêng, có owner và thời hạn.

Nếu cần kiểm tra deny trên policy production, sử dụng môi trường kiểm thử policy hoặc request dry-run mà provider xác nhận không có side effect. Lưu lại điều kiện test và phạm vi được phép.

## 16. Ví dụ bảng test case

Một test case có thể được biểu diễn như sau:

| ID | Thay đổi so với identity hợp lệ | Điểm kiểm tra | Kết quả mong đợi |
|---|---|---|---|
| ID-NEG-01 | Repository ID khác | Federation exchange | Deny |
| ID-NEG-02 | Fork của repository hợp lệ | Federation exchange | Deny |
| ID-NEG-03 | Environment staging thay production | Role binding/deploy controller | Deny |
| ID-NEG-04 | Audience của registry thay audience deploy | Token exchange/resource server | Deny |
| ID-NEG-05 | Workflow path không được phép | Trust policy | Deny |
| ID-NEG-06 | Event pull request thay release | Trust policy | Deny |
| ID-NEG-07 | Target cluster khác | Resource authorization | Deny |
| ID-NEG-08 | Token hết hạn | Token validator | Deny |
| ID-NEG-09 | Issuer không tin cậy | Token validator | Deny |
| ID-NEG-10 | Claim repository thiếu | Trust policy | Deny |
| ID-NEG-11 | Token bị replay trong request khác | Replay/idempotency control | Deny hoặc trả kết quả đã xử lý, không side effect mới |
| ID-NEG-12 | Approval staging dùng cho production | Deployment policy | Deny |

Thêm các case riêng cho multi-audience, workflow revision, owner chuyển đổi, tag mutable, token revoke và role impersonation nếu kiến trúc sử dụng các tính năng đó.

## 17. Ví dụ test matrix theo kiểu Given/When/Then

~~~text
GIVEN:
  trusted_repository_id = repo-A
  approved_workflow = release.yml at revision W1
  allowed_ref = protected release ref
  allowed_event = release
  expected_audience = production-deployer
  allowed_environment = production
  allowed_target = cluster-prod-A

WHEN:
  a token is presented with repository_id = repo-B
  while all other claims remain valid

THEN:
  federation exchange is denied
  no production role/session is issued
  no secret is injected
  no registry/signing/deployment side effect occurs
  an audit event records the failed repository condition
~~~

Mỗi test nên chỉ thay đổi một điều kiện để xác định chính xác policy nào đang bảo vệ ranh giới. Sau đó có thể thêm test kết hợp nhiều điều kiện sai để xác minh fail closed khi input phức tạp.

## 18. Ví dụ test tự động hóa ở pipeline

Ví dụ pseudocode mô tả một bộ kiểm thử policy. Các command/API là placeholder và cần ánh xạ theo issuer, CI provider và deployment platform:

~~~text
for case in negative_identity_cases:
    token = test_issuer.issue(
        repository_id=case.repository_id,
        workflow=case.workflow,
        environment=case.environment,
        audience=case.audience,
        subject=case.subject
    )

    result = relying_party.exchange_or_authorize(token, case.target)

    assert result.denied
    assert no_role_session_created(case.correlation_id)
    assert no_secret_injected(case.run_id)
    assert no_resource_change(case.target, case.before_state)
    assert audit_contains_deny(case.correlation_id, case.expected_reason)
~~~

Trong thực tế, kiểm tra side effect cần lấy từ nguồn độc lập. Không để test harness tự khẳng định không có thay đổi chỉ vì API trả lỗi. Ví dụ, đọc lại resource version, registry manifest, signing audit và deployment state sau test.

## 19. Test trực tiếp trust policy và test end-to-end

Hai cấp kiểm thử bổ sung cho nhau:

**Policy-level test**

- Nạp claim fixture vào policy engine.
- Xác minh allow/deny cho từng điều kiện.
- Kiểm tra wildcard, pattern, case sensitivity và claim thiếu.
- Chạy nhanh trong pull request khi trust policy thay đổi.

**End-to-end test**

- Dùng issuer test phát hành token có chữ ký.
- Gửi token qua đúng federation endpoint.
- Gọi resource API hoặc deployment controller.
- Đối chiếu audit và trạng thái tài nguyên.
- Kiểm tra không có credential hoặc side effect ngoài dự kiến.

Policy-level test có thể bỏ sót khác biệt giữa claim trong fixture và token thật. End-to-end test có thể phát hiện mapping sai, audience mặc định hoặc authorization ở lớp resource. Với trust policy đặc quyền, cần cả hai.

## 20. Kiểm tra regression khi thay đổi workflow hoặc trust policy

Mỗi thay đổi sau đây cần chạy lại negative suite:

- Thay issuer, audience hoặc subject mapping.
- Thêm repository, organization, workflow hoặc environment.
- Đổi workflow path/revision hoặc reusable workflow.
- Thay branch protection, release event hoặc pull request policy.
- Thêm cloud role, service account, registry namespace hoặc deployment target.
- Thay đổi CI provider hoặc cách phát hành OIDC token.
- Cập nhật policy engine, identity provider hoặc resource server.
- Thay đổi claim schema hoặc cách normalize dữ liệu.

Không chỉ test policy mới. Giữ các test case trước đó làm regression để đảm bảo thêm một repository hợp lệ không vô tình mở quyền cho mọi repository cùng organization. Thay đổi trust cần có reviewer độc lập và evidence từ positive/negative test.

## 21. Audit evidence cần lưu

Một test có thể kiểm toán nên ghi:

- Test ID, mục đích và policy version.
- Identity/issuer test và correlation ID; không lưu token thô.
- Claim đã chuẩn hóa hoặc fingerprint an toàn của claim.
- Repository, workflow, ref, event, environment, audience và target được thử.
- Điểm kiểm tra đã từ chối: issuer, federation endpoint, IAM, registry hay deployment API.
- Kết quả allow/deny và error category.
- Bằng chứng không có role/session hoặc secret được cấp.
- Trạng thái resource trước/sau test.
- Audit event từ identity provider và resource server.
- Thời điểm, runner/test environment và người chịu trách nhiệm.
- Kết luận, lỗi phát hiện và ticket khắc phục.

Không ghi bearer token, private key, secret hoặc toàn bộ JWT nếu không có nhu cầu forensic được phê duyệt. Claim có thể chứa tên repository nội bộ hoặc thông tin cá nhân; giới hạn quyền đọc và retention.

## 22. Xử lý khi negative test được chấp nhận ngoài ý muốn

Nếu identity sai lấy được token hoặc resource chấp nhận request:

1. Dừng test và ngăn mọi thao tác tiếp theo.
2. Ghi lại correlation ID, identity, claim, target và thời điểm; không tiếp tục thử trên production.
3. Xác định credential/session hoặc resource permission đã được cấp.
4. Revoke session/token hoặc tạm disable trust relationship theo incident policy.
5. Kiểm tra audit log xem có side effect nào đã xảy ra không.
6. Thu hẹp policy theo repository ID, workflow, ref, event, audience, environment và target.
7. Thêm regression test tái hiện lỗi.
8. Chạy positive control để đảm bảo identity hợp lệ vẫn hoạt động.
9. Yêu cầu security owner review trước khi mở lại quyền đặc quyền.

Một test bị từ chối ở token exchange nhưng vẫn thành công qua credential fallback cũng là lỗi. Tìm mọi đường cấp quyền khác, gồm static secret, default service account, runner host identity và role impersonation.

## 23. Những lỗi kiểm thử thường gặp

| Lỗi | Vì sao kết quả không đáng tin | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra HTTP 403 | Side effect có thể đã xảy ra ở bước khác | Đối chiếu resource state và audit |
| Chỉ test sai repository | Không phát hiện sai audience/environment/target | Dùng ma trận nhiều chiều |
| Dùng tên repo thay ID | Rename/namespace có thể làm policy mơ hồ | Kiểm tra stable ID và owner |
| Dùng token thật rồi sửa payload | Chữ ký sai nhưng không test được claim policy thực | Dùng test issuer ký fixture |
| Không có positive control | Mọi request bị deny vẫn có thể làm test xanh | Test cả identity hợp lệ |
| Test ở mock nhưng không test endpoint thật | Claim mapping/runtime semantics có thể khác | Bổ sung end-to-end sandbox |
| Bỏ qua resource API | Federation đúng nhưng target authorization yếu | Kiểm tra cả resource boundary |
| Không xác minh side effect | Job đỏ nhưng package/deploy vẫn được ghi | Đọc lại registry, signing và deployment state |
| Log toàn bộ token để debug | Làm phát sinh thêm secret exposure | Log claim đã lọc và correlation ID |
| Chỉ chạy một lần | Regression có thể xuất hiện khi policy thay đổi | Tự động hóa và chạy lại theo change |

## 24. Checklist xác minh danh tính sai bị từ chối

- [ ] Có positive control cho repository, workflow, environment, audience và target hợp lệ.
- [ ] Repository ID khác và fork bị từ chối, kể cả cùng organization.
- [ ] Workflow path/revision, ref và event ngoài policy bị từ chối.
- [ ] Environment mismatch và approval sai environment bị từ chối.
- [ ] Audience thiếu, sai hoặc không được phép bị từ chối.
- [ ] Target registry/account/cluster/namespace khác bị từ chối ở resource layer.
- [ ] Issuer, chữ ký, expiry, claim thiếu/sai kiểu và replay được kiểm tra.
- [ ] Không có fallback credential hoặc default identity mở rộng quyền.
- [ ] Không có role/session, secret injection, publish, sign hoặc deploy side effect sau deny.
- [ ] Audit từ identity provider và resource server xác nhận lý do từ chối.
- [ ] Test dùng identity, issuer và resource sandbox; không làm lộ credential thật.
- [ ] Policy-level và end-to-end tests đều được thực hiện cho trust boundary quan trọng.
- [ ] Negative suite chạy lại khi repository/workflow/issuer/role/target policy thay đổi.
- [ ] Mọi lần negative test được chấp nhận ngoài ý muốn đều mở finding/incident và có regression test.
- [ ] Evidence lưu test ID, policy version, correlation ID, trạng thái resource và owner.

## Kết luận

Trust policy chỉ đáng tin khi chứng minh được cả identity hợp lệ được chấp nhận và identity sai bị từ chối ở mọi lớp có quyền cấp hoặc sử dụng credential. Cần kiểm tra riêng repository, workflow, ref, event, environment, audience và target; không dựa vào một claim hoặc một mã lỗi. Negative test phải xác minh không có role/session, secret, publish, signing hay deployment side effect, đồng thời đối chiếu audit từ identity provider và resource server. Dùng issuer và resource sandbox, positive control, policy-level test và end-to-end test để phát hiện cả lỗi cấu hình lẫn lỗi tích hợp. Khi policy thay đổi, chạy lại regression suite để bảo đảm một trust grant mới không vô tình mở rộng quyền sang repository, environment hoặc recipient khác.
