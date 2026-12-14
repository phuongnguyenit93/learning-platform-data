# Bảo vệ token kích hoạt giữa hệ thống và giới hạn phạm vi tác động

Pipeline CI/CD thường không hoạt động độc lập. Một hệ thống quản lý mã nguồn có thể gọi CI; CI có thể yêu cầu hệ thống build, signing service, artifact registry hoặc deployment controller thực hiện bước tiếp theo; một pipeline release có thể kích hoạt pipeline triển khai ở repository hay môi trường khác. Mỗi lần chuyển quyền điều khiển như vậy là một ranh giới tin cậy. Nếu token kích hoạt có quyền quá rộng, tồn tại quá lâu hoặc được truyền qua payload không được xác minh, một sự kiện ở hệ thống nguồn có thể trở thành quyền thực thi ngoài dự kiến ở hệ thống đích.

Trong `DEVSECOPS_PIPELINE_SECURITY`, cần bảo vệ cả token và ngữ cảnh của lần bàn giao. Hệ thống nhận phải xác minh ai đã gửi yêu cầu, sự kiện có thật và còn hiệu lực không, nguồn có quyền kích hoạt loại hành động đó không, target nằm trong phạm vi nào, và artifact/configuration nào được phép đi tiếp. Một token hợp lệ chỉ chứng minh khả năng xác thực theo cơ chế cấp token; nó không tự chứng minh payload an toàn, caller được phép triển khai production hay artifact được yêu cầu là artifact đã được phê duyệt.

Nguyên tắc cốt lõi là cấp quyền kích hoạt tối thiểu, ràng buộc token với một workload hoặc quan hệ bàn giao cụ thể, giới hạn thời gian và phạm vi, xác minh payload độc lập, chống replay, truyền artifact bằng digest bất biến, và ghi audit ở cả hai đầu. Không dùng một token dùng chung cho mọi repository, branch, pipeline và môi trường.

## 1. Nhận diện các kiểu bàn giao giữa hệ thống

Token kích hoạt có thể xuất hiện ở nhiều luồng khác nhau:

| Luồng bàn giao | Ví dụ | Quyền cần giới hạn |
|---|---|---|
| SCM → CI | Webhook hoặc event từ repository kích hoạt workflow | Repository, event type, ref và workflow được phép |
| CI → CI khác | Pipeline build gọi pipeline integration hoặc release | Project/pipeline đích, ref và loại job được phép chạy |
| CI → signing service | Build job yêu cầu ký artifact hoặc phát hành attestation | Artifact digest, source identity và signing purpose |
| CI → artifact registry | Push, promote hoặc tạo release metadata | Repository/namespace và thao tác read/write cụ thể |
| CI → deployment controller | Yêu cầu deploy vào staging/production | Environment, resource scope, digest và approval |
| Release system → downstream consumer | Thông báo bản phát hành hoặc cập nhật manifest | Consumer, channel và artifact/version được phép |
| Scheduler → pipeline | Cron hoặc event nội bộ kích hoạt định kỳ | Job identity, lịch chạy và tham số được phép |
| Hệ thống ngoài → CI | Ticketing, vulnerability platform hoặc release orchestration | Provider identity, event schema và action allowlist |

Không phải mọi luồng đều dùng bearer token. Có thể dùng HMAC secret cho webhook, OIDC workload identity, mutual TLS, signed request hoặc credential do nền tảng cấp. Dù cơ chế nào, vẫn phải xác minh authorization và giới hạn tác động sau bước authentication.

## 2. Phân biệt authentication với authorization

Authentication trả lời “ai hoặc workload nào gửi yêu cầu?”. Authorization trả lời “principal đó được phép kích hoạt hành động nào, trên target nào và với điều kiện gì?”. Hai bước phải độc lập.

Ví dụ, chữ ký HMAC của webhook hợp lệ có thể chứng minh request được tạo bởi hệ thống có secret tương ứng. Nhưng request vẫn có thể yêu cầu triển khai production, thay vì chỉ chạy kiểm tra pull request. Nếu webhook secret được dùng chung cho nhiều repository, chữ ký cũng không xác định được repository nào có quyền gọi hành động nhạy cảm.

Ở đầu nhận, cần kiểm tra:

- Principal/provider đã được xác thực.
- Principal có quyền gửi đúng loại event/action.
- Repository/project/source và target thuộc allowlist.
- Ref/branch/tag hoặc environment đáp ứng policy.
- Payload không yêu cầu quyền vượt phạm vi đã cấp.
- Artifact digest và bằng chứng cần thiết đã được xác minh.
- Approval bổ sung có tồn tại nếu hành động cần phê duyệt.

Không dùng một điều kiện như “token tồn tại” hoặc “HMAC đúng” làm điều kiện duy nhất để chạy deploy job.

## 3. Phân loại token và credential kích hoạt

Các loại credential có vòng đời và đặc tính khác nhau. Phải biết token nào được dùng ở mỗi ranh giới:

- **Webhook signing secret:** dùng tạo/xác minh HMAC trên request body. Thường là shared secret giữa sender và receiver.
- **Trigger token:** cho phép gọi API kích hoạt pipeline/project/job. Một số nền tảng cấp token theo project hoặc pipeline.
- **Personal access token (PAT):** gắn với người dùng hoặc bot; có thể có phạm vi rộng nếu không giới hạn.
- **Project/group/service token:** gắn với project, group hoặc service identity; quyền phụ thuộc nền tảng.
- **Job token:** credential ngắn hạn được cấp cho một job để truy cập API hoặc project khác.
- **OIDC token:** token identity ngắn hạn do CI issuer cấp, dùng để xác thực workload với cloud hoặc service bên ngoài.
- **mTLS client certificate:** xác thực workload/service ở tầng transport; authorization vẫn cần thực hiện ở tầng ứng dụng.
- **Signed event/request:** payload hoặc metadata được ký để bảo vệ nguồn gốc và tính toàn vẹn.

Không gọi mọi credential là “pipeline token” rồi quản lý chung một cách. Mỗi loại cần owner, scope, TTL, rotation, revocation và audit riêng.

## 4. Tránh token quyền rộng và dùng chung

Token có quyền truy cập toàn bộ group, organization hoặc nhiều environment làm tăng blast radius. Nếu một token bị lộ từ job xử lý pull request, kẻ tấn công có thể kích hoạt pipeline đặc quyền, sửa repository, đọc secret hoặc triển khai sang môi trường khác.

Thiết kế tốt hơn:

- Một identity/token cho mỗi quan hệ bàn giao hoặc nhóm chức năng có cùng trust boundary.
- Chỉ cho phép thao tác cần thiết: trigger một pipeline cụ thể, đọc một artifact hoặc ghi một namespace.
- Tách quyền trigger khỏi quyền sửa workflow, quản lý secret và deploy.
- Tách staging và production; token staging không thể gọi deployment production.
- Tránh dùng PAT cá nhân cho automation lâu dài nếu có workload identity hoặc service token hẹp hơn.
- Không dùng chung token giữa nhiều repository chỉ vì chúng thuộc cùng một team.
- Giới hạn quyền tạo, xem và thu hồi token cho một nhóm quản trị nhỏ.

Nếu nền tảng không hỗ trợ scope đủ hẹp, đặt một broker/gateway trung gian để kiểm tra identity, payload và target rồi mới phát hành yêu cầu downstream với quyền giới hạn. Broker phải có policy độc lập và audit đầy đủ; không nên trở thành một service account quyền admin dùng cho mọi việc.

## 5. Dùng OIDC workload identity khi phù hợp

OIDC workload identity có thể thay thế secret dài hạn bằng token ngắn hạn gắn với claim của job. Service đích xác minh issuer, audience và subject/claims rồi cấp quyền tạm thời.

Các điều kiện cần ràng buộc:

- Issuer đúng CI platform hoặc identity provider được tin cậy.
- Audience dành riêng cho service đích, tránh token dùng lại ở dịch vụ khác.
- Subject/claims xác định repository/project, workflow, ref, environment hoặc protected context.
- Token lifetime ngắn và không lưu trong artifact/cache.
- Trust policy ở service đích chỉ cho phép claim cụ thể.
- Quyền được assume chỉ bao gồm thao tác cần thiết và có thời hạn.
- Token không được chuyển tiếp cho downstream khác nếu audience/subject không phù hợp.

Không chỉ allowlist issuer. Nếu policy chấp nhận mọi subject từ một issuer, bất kỳ repository hoặc workflow nào trong issuer đó có thể trở thành caller được tin. Hãy xác minh các claim thực tế mà CI provider phát hành và kiểm thử điều kiện trust với cả identity hợp lệ lẫn identity không được phép.

## 6. Ràng buộc token với đúng audience và target

Audience giúp giới hạn nơi token được chấp nhận. Token cấp cho deployment controller không nên được dùng để gọi registry hoặc signing service nếu các dịch vụ đó không phải audience dự kiến.

Khi thiết kế:

- Đặt audience riêng cho từng service hoặc trust domain khi nền tảng hỗ trợ.
- Kiểm tra `iss`, `aud`, `sub`, thời hạn `exp`, thời điểm `nbf` và các claim bắt buộc.
- Từ chối token có audience không khớp, claim thiếu hoặc claim có định dạng ngoài dự kiến.
- Không tự suy ra target từ tên token hoặc tên job.
- Kiểm tra target theo policy server-side; không chỉ tin target trong payload do caller gửi.
- Không dùng token của môi trường development để kích hoạt production.

Audience không phải quyền truy cập. Một token có audience đúng vẫn có thể đến từ repository hoặc workflow không được phép. Authorization phải kết hợp audience với identity và action scope.

## 7. Bảo vệ webhook bằng chữ ký trên raw request body

Với webhook dùng HMAC, receiver cần xác minh chữ ký dựa trên chính byte body nhận được theo quy tắc của provider. Nếu parse JSON rồi serialize lại trước khi xác minh, khoảng trắng, thứ tự field hoặc encoding có thể thay đổi và làm chữ ký không còn tương ứng với request gốc.

Quy trình tổng quát:

1. Nhận request qua TLS.
2. Đọc raw body trong giới hạn kích thước.
3. Lấy signature header theo định dạng được provider quy định.
4. Tính HMAC bằng secret đang có hiệu lực.
5. So sánh chữ ký theo cách constant-time.
6. Chỉ sau khi xác minh mới parse và validate payload.
7. Kiểm tra event ID, timestamp, source identity và authorization.
8. Ghi nhận kết quả trước khi enqueue công việc.

Ví dụ pseudocode:

```text
raw_body = read_request_body_with_limit(request)
provided_signature = parse_signature_header(request.headers)
expected_signature = HMAC_SHA256(active_webhook_secret, raw_body)

if not constant_time_equal(provided_signature, expected_signature):
    reject(401)

payload = parse_json(raw_body)
validate_schema(payload)
authorize_event(payload, authenticated_provider)
enqueue_idempotently(payload.event_id)
```

Tên header, thuật toán, encoding và cách xử lý secret rotation phụ thuộc provider. Hãy dùng cơ chế xác minh chính thức của nền tảng và test bằng request fixture. Không tự phát minh định dạng chữ ký rồi giả định tương thích.

## 8. Chống replay webhook và trigger request

Một request đã ký hợp lệ có thể bị gửi lại. Nếu receiver không phát hiện replay, một webhook cũ có thể kích hoạt build/deploy nhiều lần hoặc lặp lại thao tác không idempotent.

Các biện pháp:

- Yêu cầu timestamp hoặc thời hạn request nếu provider hỗ trợ.
- Từ chối request quá cũ hoặc nằm ngoài clock-skew window đã định.
- Lưu event/delivery ID đã xử lý trong kho chống replay có TTL phù hợp.
- Dùng idempotency key cho thao tác tạo downstream job/deployment.
- Ràng buộc event với repository, ref, action và target cụ thể.
- Không coi timestamp là bằng chứng duy nhất; chữ ký vẫn phải hợp lệ.
- Phân biệt retry hợp lệ từ provider với replay do người khác gửi lại.

Nếu provider không có event ID hoặc timestamp đáng tin, receiver cần tạo cơ chế deduplication theo request identity/payload digest và giới hạn tác động. Không dùng payload hash đơn lẻ làm idempotency key nếu hai lần phát hành hợp lệ có nội dung giống nhau nhưng phải được xử lý riêng.

## 9. Xác minh payload và schema trước khi kích hoạt

Payload là dữ liệu không tin cậy cho đến khi được xác minh và validate. Ngay cả khi request đến từ hệ thống đã xác thực, field có thể sai định dạng, bị thiếu, chứa giá trị bất ngờ hoặc được thao tác bởi user có quyền tạo event nhưng không có quyền triển khai.

Validate:

- Schema version và event type nằm trong allowlist.
- Repository/project ID là giá trị được biết và khớp authenticated source.
- Ref/branch/tag theo định dạng và policy được phép.
- Action nằm trong danh sách hành động hỗ trợ.
- Environment/target do server-side policy xác định hoặc được đối chiếu allowlist.
- Artifact reference/digest hợp lệ và thuộc registry/repository được phép.
- Không nhận shell command, script path hoặc URL tùy ý từ payload.
- Kích thước, số lượng item và độ sâu payload nằm trong giới hạn.

Không ghép trực tiếp payload field vào shell command, path filesystem, URL fetch hoặc tên resource mà không validate/encode. Ưu tiên truyền dữ liệu qua input có kiểu và dùng mapping cố định từ event type sang workflow/job.

## 10. Chỉ cho phép ref và event có độ tin cậy phù hợp

Không phải event nào từ repository cũng có quyền kích hoạt cùng một pipeline. Pull request từ fork, branch chưa bảo vệ, tag do người dùng không được phép tạo và push vào protected branch có mức tin cậy khác nhau.

Một policy có thể phân loại:

| Event/source | Hành động thường phù hợp | Hạn chế |
|---|---|---|
| Pull request từ fork | Lint, unit test và scan không có secret/quyền deploy | Không cấp write token, signing key hoặc production credential |
| Pull request nội bộ | CI validation với quyền đọc cần thiết | Không mặc định tin mọi script hoặc artifact của PR |
| Push vào protected branch | Build/release candidate theo policy | Xác minh commit, review và workflow revision |
| Protected release tag | Tạo release candidate hoặc promotion | Xác minh tag protection, commit và approval |
| Manual dispatch | Job được phép theo actor/environment | Validate input và yêu cầu approval khi cần |
| Scheduled trigger | Scan/maintenance job đã định nghĩa | Không nhận target tùy ý từ lịch hoặc biến không được bảo vệ |
| External webhook | Action tương ứng provider và repository | Xác minh chữ ký, event ID, source và scope |

Không cho event pull request chọn `environment=production` hoặc gọi job deploy chỉ bằng cách sửa payload. Mức tin cậy phải được quyết định từ metadata xác thực và policy phía server.

## 11. Ngăn confused deputy giữa pipeline nguồn và hệ thống đích

Confused deputy xảy ra khi hệ thống đích có quyền rộng và bị một caller ít tin cậy lợi dụng để thực hiện hành động mà caller không được phép tự làm. Ví dụ, webhook từ repository thử nghiệm gọi broker có quyền deploy production; broker xác thực token hợp lệ nhưng không kiểm tra repository/ref, rồi sử dụng service account production để triển khai.

Để ngăn:

- Không để downstream service tự động nâng quyền caller chỉ vì request đi qua service trung gian.
- Giữ nguyên source identity và context đã xác minh khi chuyển tiếp.
- Authorization ở broker phải dựa trên allowlist và policy độc lập.
- Tách quyền trigger, build, sign, promote và deploy.
- Ràng buộc target/environment với source identity và approval.
- Không cho caller chọn service account/role mà downstream sẽ assume.
- Ghi lại cả initiator và effective principal của thao tác cuối.

Broker phải hoạt động như một policy enforcement point, không phải một đường vòng để biến mọi token yếu thành quyền admin.

## 12. Giới hạn blast radius bằng ma trận nguồn–hành động–đích

Trước khi cấp token, lập ma trận xác định source nào được gọi action nào trên target nào:

| Source identity | Action | Target | Điều kiện |
|---|---|---|---|
| Repo A protected main | Trigger build | Pipeline A | Commit đã merge, workflow được bảo vệ |
| Repo A release workflow | Request signing | Signing service | Artifact digest và provenance hợp lệ |
| Release controller | Promote artifact | Release registry A | Publication gate đạt |
| Release controller | Request deployment | Staging | Digest đã publish, policy staging đạt |
| Approved release identity | Request deployment | Production | Approval, signature/provenance và policy production đạt |
| Fork PR identity | Run validation | Ephemeral CI job | Không có secret hoặc quyền ghi/deploy |

Mỗi dòng là một quyền cụ thể. Nếu một source cần nhiều action, tạo các permission riêng hoặc token riêng. Không gộp mọi hàng thành “CI can trigger pipeline” mà không xác định target và điều kiện.

## 13. Token một lần, token ngắn hạn và idempotency

Token kích hoạt nên có thời hạn ngắn và chỉ dùng cho một mục đích. Nếu hệ thống hỗ trợ one-time token, hãy đánh dấu đã sử dụng ngay khi chấp nhận request và ngăn dùng lại. Nếu không hỗ trợ, kết hợp TTL, event ID, nonce và idempotency store.

Thiết kế cần cân nhắc:

- Token lifetime ngắn hơn vòng đời của workflow/approval nếu có thể.
- Một token chỉ gọi một action hoặc một pipeline target.
- Token gắn với source identity, audience và scope.
- Nonce/event ID được lưu atomic để tránh hai request đồng thời cùng được chấp nhận.
- Retry có idempotency key và trả về kết quả job hiện có khi phù hợp.
- Token được revoke khi change bị hủy hoặc identity không còn được tin cậy.

One-time token không thay thế việc chống replay payload nếu request có thể bị gửi lại qua một token khác. Idempotency cũng không thay thế authorization; một request trái phép vẫn phải bị từ chối trước khi ghi nhận key.

## 14. Không truyền token trong URL hoặc payload log được

Token trong query string có thể xuất hiện trong reverse proxy log, browser history, referrer, tracing, analytics hoặc error report. Không gửi bearer token qua URL nếu giao thức có header authorization hoặc cơ chế an toàn hơn.

Thực hành:

- Dùng header được provider hỗ trợ hoặc credential exchange server-to-server.
- Không ghi authorization header, cookie, signature secret hoặc token vào log.
- Không truyền token qua command-line argument nếu process listing hoặc debug log có thể đọc được.
- Không lưu token trong artifact, cache, workspace hoặc output của job.
- Không gửi token qua chat, issue, comment hoặc webhook payload không được mã hóa/bảo vệ.
- Dùng secret masking nhưng không xem masking là biện pháp bảo vệ duy nhất.
- Giới hạn quyền truy cập trace/log có metadata xác thực.

Nếu token bị lộ, thu hồi hoặc chờ hết hạn theo cơ chế khẩn cấp, đánh giá các event đã dùng token và rotate/revoke credential liên quan. Xóa token khỏi log không thay thế việc thu hồi.

## 15. Bảo vệ token trong CI job và môi trường thực thi

Token có thể bị lộ qua shell trace, debug output, environment dump, process arguments, temporary file, cache hoặc tiến trình con. Job nhận token nên có quyền tối thiểu và thời gian chạy giới hạn.

Biện pháp:

- Chỉ expose token cho step cần sử dụng.
- Tắt shell tracing/debug cho vùng xử lý credential.
- Không `printenv`, dump toàn bộ environment hoặc echo biến token.
- Dùng file descriptor/secret mount hoặc credential helper khi phù hợp.
- Đặt file tạm với permission chặt và xóa an toàn sau khi dùng.
- Không cho job untrusted chạy trên runner/workspace có token đặc quyền.
- Không truyền token qua output variable có thể đọc bởi downstream job không tin cậy.
- Làm sạch workspace/cache và hủy runner ephemeral theo thiết kế.

Không giả định secret masking có thể phát hiện mọi dạng mã hóa, substring hoặc biến đổi token. Tránh để token đi vào output ngay từ đầu.

## 16. Token giữa các pipeline: chuyển tiếp hay đổi danh tính?

Khi pipeline A kích hoạt pipeline B, cần quyết định B nhận token của A hay dùng identity riêng. Chuyển tiếp nguyên bearer token có thể mở rộng phạm vi và làm khó xác định principal thực tế.

Mô hình nên ưu tiên:

1. Pipeline A xác thực với broker/target bằng workload identity của chính A.
2. Broker kiểm tra A được phép yêu cầu action cụ thể.
3. Broker tạo một downstream request/job token hẹp, ngắn hạn và gắn với B.
4. Pipeline B xác minh source context và chỉ thực hiện action được phép.
5. Audit liên kết initiator A, broker, downstream identity và job B.

Nếu nền tảng hỗ trợ job token ngắn hạn với scope cụ thể, có thể dùng trực tiếp theo policy. Tránh truyền PAT của người tạo pipeline qua nhiều tầng. Nếu cần delegation, ghi rõ delegator, delegate, audience, scope và expiry.

## 17. Truyền artifact bằng digest thay vì tin tên/tag

Trigger payload thường mang tên artifact, tag hoặc version. Những giá trị này có thể bị thay đổi sau khi request được tạo. Downstream pipeline cần lấy artifact theo digest bất biến và xác minh chữ ký/provenance theo policy.

Payload nên chứa hoặc tham chiếu:

- Registry/repository được allowlist.
- Artifact digest đầy đủ.
- Source repository và commit.
- Producer workflow/run ID.
- Signature/attestation reference hoặc bundle location.
- Release channel và target environment dự kiến.
- Parent deployment/change ID.

Consumer cần xác minh digest từ registry và so sánh với release record. Không resolve tag lại sau khi approval; không tin `artifact_url` tùy ý trong payload; không tải file từ host do caller tự chọn. Nếu artifact được transform ở downstream, tạo digest mới và bằng chứng liên kết transform với input/output.

## 18. Không để payload điều khiển URL, script hoặc command tùy ý

Một hệ thống trigger có thể nhận `branch`, `ref`, `artifact_url`, `script`, `environment` hoặc `deployment_target`. Nếu đưa trực tiếp các giá trị đó vào shell hoặc HTTP client, payload có thể điều khiển hành động vượt ngoài mục đích.

Biện pháp:

- Dùng enum/allowlist cho action, environment và pipeline ID.
- Parse ref theo định dạng của SCM và kiểm tra repository association.
- Resolve artifact từ registry cố định; không fetch URL tự do.
- Map event type sang workflow/job cố định trong server-side config.
- Không cho payload cung cấp command, script path hoặc container image của job đặc quyền.
- Validate path sau chuẩn hóa và ngăn traversal/symlink nếu cần truy cập file.
- Encode dữ liệu theo đúng context thay vì nối chuỗi shell.

Nếu cần tham số động, định nghĩa schema có kiểu, giới hạn độ dài/giá trị và kiểm thử input âm tính. Không coi JSON hợp lệ là input an toàn.

## 19. Xác minh approval và environment protection ở đầu nhận

Một pipeline nguồn có thể được phép yêu cầu deploy nhưng không có nghĩa yêu cầu đó đã được phê duyệt. Approval phải gắn với target và artifact cụ thể.

Kiểm tra:

- Approval identity thuộc nhóm được phép.
- Approval còn hiệu lực và chưa bị thu hồi.
- Approval gắn với digest, source revision, environment và change ID.
- Người phê duyệt không phải chính actor yêu cầu nếu separation of duties bắt buộc.
- Thay đổi artifact/target sau approval làm approval mất hiệu lực hoặc cần phê duyệt lại.
- Production environment protection được thực thi ở deployment controller/platform.
- Token trigger không thể tự tạo hoặc bỏ qua approval.

Không dùng một biến payload `approved=true` làm bằng chứng. Lấy approval từ control plane hoặc hệ thống change management có identity và audit riêng.

## 20. Bảo vệ webhook receiver và trigger broker

Receiver/broker là điểm tập trung quyền kích hoạt. Nếu service này có credential để gọi nhiều pipeline hoặc environment, compromise của nó có thể ảnh hưởng diện rộng.

Hardening:

- Public endpoint chỉ nhận traffic cần thiết; dùng TLS và network controls phù hợp.
- Xác minh chữ ký, timestamp, event ID và schema trước khi enqueue.
- Rate limit theo provider/repository/identity; chống flood và queue exhaustion.
- Kích thước payload và thời gian xử lý có giới hạn.
- Queue message được ký hoặc bảo vệ integrity khi đi giữa các service.
- Worker dùng identity riêng với quyền theo action, không dùng quyền admin của API server.
- Secrets nằm trong secret manager và được rotate.
- Tách management endpoint khỏi webhook endpoint.
- Log decision và event ID nhưng redact credential/payload nhạy cảm.
- Theo dõi request bất thường, replay, authorization deny và queue backlog.

Không để webhook request đồng bộ thực hiện một deployment dài. Xác minh và enqueue idempotently, sau đó worker xử lý theo policy. Queue phải bảo vệ message integrity và giữ source identity đã xác thực.

## 21. Bảo vệ queue và message giữa các hệ thống

Sau khi webhook được chấp nhận, message có thể đi qua queue, event bus hoặc scheduler. Ranh giới tin cậy vẫn tồn tại ở từng bước.

Kiểm tra:

- Producer được xác thực và chỉ publish vào topic/queue cần thiết.
- Consumer chỉ đọc topic/queue được phép.
- Message có event ID, source identity, issued time và schema version.
- Integrity/authentication của message được bảo vệ qua transport và lưu trữ.
- Retry/dead-letter không làm message cũ được thực thi ngoài policy.
- Consumer kiểm tra expiry và authorization lại khi thực thi, không chỉ lúc enqueue nếu thời gian chờ dài.
- Message không thể chọn queue/consumer hoặc role đích tùy ý.
- Dead-letter queue có access control và retention phù hợp.

Một event có thể hợp lệ khi enqueue nhưng không còn được phép khi xử lý sau vài giờ: branch bị xóa, token bị revoke, approval hết hạn hoặc artifact bị quarantine. Với hành động nhạy cảm, revalidate trạng thái hiện tại trước khi thực thi.

## 22. Xử lý retry, duplicate và ordering

Provider có thể gửi webhook nhiều lần; queue có thể deliver at-least-once; pipeline trigger API có thể timeout sau khi job đã được tạo. Nếu caller retry mà không có idempotency, downstream có thể tạo hai deployment hoặc hai lần cấp quyền.

Thiết kế:

- Dùng event/delivery ID và idempotency key duy nhất.
- Lưu trạng thái accepted/processing/completed/rejected theo transaction phù hợp.
- Trả lại reference của job đã tạo khi request duplicate hợp lệ.
- Phân biệt retry cùng event với event mới cùng payload.
- Dùng version/resource sequence để xử lý event đến sai thứ tự.
- Không cho event cũ ghi đè trạng thái mới hơn.
- Đặt giới hạn retry và backoff; dead-letter sau ngưỡng.
- Mỗi attempt có ID và audit record riêng.

Idempotency store phải có integrity và retention đủ dài để bao phủ cửa sổ retry. Nếu record bị xóa quá sớm, replay cũ có thể được chấp nhận lại.

## 23. Xử lý token hết hạn, bị thu hồi hoặc mất trust

Token có thể hợp lệ lúc phát hành nhưng không còn đáng tin khi downstream xử lý. Một user bị khóa, repository bị chuyển quyền, workflow bị xâm nhập hoặc provider signing key bị rotate/compromise có thể làm trust decision thay đổi.

Trước khi thực hiện action nhạy cảm, kiểm tra:

- Token còn hạn và chưa bị revoke nếu cơ chế hỗ trợ.
- Issuer/key/certificate còn được trust.
- Source repository/project và workflow identity còn nằm trong allowlist.
- Ref/branch/environment vẫn đáp ứng policy.
- Approval chưa hết hạn và chưa bị thu hồi.
- Artifact digest chưa bị quarantine/revoke.
- Policy version hiện tại vẫn chấp nhận action.

Nếu hệ thống không hỗ trợ introspection/revocation tức thời, dùng TTL ngắn, denylist hoặc trust policy có phiên bản và giới hạn thời gian cache. Không giả định token JWT đã phát hành sẽ tự mất hiệu lực ngay khi user bị khóa; hành vi phụ thuộc issuer và consumer.

## 24. Rotation và quản lý vòng đời webhook secret

Webhook HMAC secret là shared secret; mọi bên có thể tạo chữ ký hợp lệ nếu biết secret. Cần hạn chế ai có thể đọc secret và có quy trình rotation không tạo khoảng trống kiểm soát.

Quy trình rotation:

1. Tạo secret mới trong secret manager với version/ID riêng.
2. Cấu hình receiver chấp nhận secret mới và, trong cửa sổ chuyển tiếp có kiểm soát, secret cũ.
3. Cập nhật sender dùng secret mới.
4. Xác nhận webhook mới được xác minh bằng secret mới.
5. Thu hồi secret cũ ngay khi các sender đã chuyển đổi hoặc hết cửa sổ.
6. Lưu actor, thời điểm và kết quả rotation; không ghi giá trị secret.
7. Điều tra và rotate khẩn cấp nếu secret có khả năng bị lộ.

Nếu hỗ trợ key ID trong signature header, dùng key ID để chọn secret phù hợp và giới hạn thời gian overlap. Nếu không, receiver cần một cơ chế chuyển tiếp rõ ràng; không chấp nhận nhiều secret cũ vô thời hạn.

## 25. Rotation và thu hồi trigger token

Trigger token có thể được cấp bởi project, bot hoặc service account. Quản lý token cần inventory và owner để tránh credential mồ côi.

Inventory nên lưu metadata:

- Token ID/fingerprint (không lưu plaintext token).
- Owner/service identity và mục đích.
- Scope, target pipeline/project và environment.
- Ngày cấp, expiry, last-used và issuer.
- Nơi token được lưu/tiêu thụ.
- Quy trình rotate/revoke và người có quyền thực hiện.

Thu hồi khi owner rời vai trò, pipeline không còn dùng, token không có hoạt động trong thời hạn quy định, scope thay đổi hoặc có dấu hiệu lộ. Sau rotation, xác minh sender mới hoạt động và token cũ bị từ chối. Không xóa inventory record của token đã thu hồi; giữ trạng thái revoked để audit.

## 26. Không để token nằm trong artifact, cache hoặc log

Token có thể vô tình đi vào artifact khi job lưu workspace, debug bundle hoặc file cấu hình. Cache có thể được chia sẻ với job khác hoặc được restore trong trust domain khác.

Kiểm soát:

- Loại secret mount và file credential khỏi build context.
- Không đóng gói `.env`, credential file, CI config chứa token hoặc debug dump.
- Không cache thư mục home/config có credential.
- Không đưa token vào build arg, image ENV, label hoặc layer.
- Quét secret trên artifact và report trước publication.
- Hạn chế download log/artifact của job đặc quyền.
- Dùng ephemeral workspace và xóa file tạm theo lifecycle.
- Nếu token xuất hiện trong artifact, quarantine artifact và revoke credential.

Xóa file trong layer sau đó không loại bỏ secret khỏi image history nếu layer trước vẫn chứa dữ liệu. Cần rebuild image sạch từ source, kiểm tra các digest bị ảnh hưởng và thu hồi token.

## 27. Phân tách quyền trigger với quyền deploy

Quyền kích hoạt pipeline không nên đồng nghĩa với quyền thực hiện deployment. Trigger service có thể yêu cầu một deployment candidate, còn deployment controller kiểm tra artifact, policy và approval trước khi cấp quyền thực thi.

Một chuỗi có thể là:

```mermaid
flowchart TD
    A[SCM event hoặc upstream pipeline] --> B[Webhook/trigger receiver]
    B --> C{Signature, source và event hợp lệ?}
    C -- Không --> X[Reject và audit]
    C -- Có --> D[Authorize action và target]
    D --> E{Được phép kích hoạt?}
    E -- Không --> X
    E -- Có --> F[Enqueue event với ID và context]
    F --> G[Downstream pipeline identity]
    G --> H[Verify artifact digest và provenance]
    H --> I[Security policy và approval gate]
    I --> J{Được phép deploy?}
    J -- Không --> X
    J -- Có --> K[Deployment controller với quyền hẹp]
    K --> L[Post-deploy verification và audit]
```

Trigger receiver không cần giữ credential có quyền trực tiếp thay đổi mọi production resource. Deployment controller chỉ nhận yêu cầu đã xác thực và tự thực hiện policy gate với identity riêng.

## 28. Ghi audit tại cả hai đầu bàn giao

Sender và receiver cần ghi lại cùng một correlation/event ID để xác định request đã được gửi, nhận, xác minh và thực thi ra sao.

Sender nên ghi:

- Principal/workload identity đã gửi.
- Target service/action và event ID.
- Payload digest hoặc các field không nhạy cảm cần thiết.
- Token/credential ID hoặc identity exchange reference, không phải token value.
- Thời gian gửi, response code và retry attempt.

Receiver nên ghi:

- Authenticated principal, issuer/audience và credential ID.
- Signature/authentication result.
- Event ID, source repository/ref và schema version.
- Authorization decision, target/action và policy version.
- Replay/deduplication result.
- Downstream job/deployment ID nếu được tạo.
- Error/reject reason và thời gian xử lý.

Không ghi raw authorization header, HMAC secret hoặc payload có secret. Nếu payload chứa dữ liệu nhạy cảm, lưu digest/reference và các field đã redact.

## 29. Phát hiện bất thường trong hoạt động trigger

Theo dõi hành vi kích hoạt giúp phát hiện token bị lộ hoặc workflow bị lợi dụng:

- Một token gọi nhiều project/pipeline ngoài baseline.
- Trigger production từ branch/ref chưa bảo vệ.
- Tăng đột biến số lần trigger hoặc duplicate event.
- Request đến từ provider/source không khớp inventory.
- Audience/issuer/subject claim bất thường.
- Nhiều lần signature failure hoặc replay detection.
- Token được dùng ngoài giờ hoặc từ network/context khác thường nếu dữ liệu đó phù hợp policy.
- Pipeline downstream chạy target/environment không thường lệ.
- Trigger job tạo ra action vượt quyền thông thường của source.

Alert cần kèm token ID/identity, event ID, target và decision. Không đưa token value vào alert. Phân biệt automation retry hợp lệ với hành vi bất thường bằng delivery ID, provider metadata và idempotency record.

## 30. Xử lý sự cố token bị lộ hoặc trigger bị lạm dụng

Khi nghi ngờ token bị lộ:

1. Xác định token ID, owner, scope, issuer và mọi nơi token được sử dụng.
2. Thu hồi token/secret hoặc vô hiệu hóa trust relationship theo quy trình khẩn cấp.
3. Chặn trigger source hoặc action bị ảnh hưởng nếu cần.
4. Truy vấn audit sender/receiver và downstream để xác định event đã được chấp nhận.
5. Liệt kê pipeline run, artifact promotion, signing request và deployment phát sinh.
6. Quarantine artifact hoặc rollback/contain resource nếu có hành động trái phép.
7. Rotate credential liên quan và kiểm tra token có nằm trong log/artifact/cache không.
8. Khôi phục bằng credential mới, scope hẹp hơn và test negative.
9. Lưu incident timeline, evidence và quyết định remediation.

Không chỉ xóa secret khỏi CI variable. Nếu token đã bị lộ, phải revoke/rotate và đánh giá hành động đã xảy ra trong thời gian credential còn hiệu lực.

## 31. Kiểm thử bảo mật cho luồng bàn giao

Kiểm thử nên bao gồm cả trường hợp hợp lệ và trường hợp phải bị từ chối:

- Webhook có chữ ký đúng, source/ref được phép và event mới được chấp nhận.
- Chữ ký sai hoặc thiếu bị từ chối.
- Request body thay đổi sau khi ký bị từ chối.
- Timestamp/event ID cũ bị nhận diện là replay.
- Token đúng issuer nhưng sai audience bị từ chối.
- Token đúng audience nhưng subject/repository không được allowlist bị từ chối.
- Pull request từ fork không thể gọi signing/deploy job.
- Payload yêu cầu environment hoặc pipeline ngoài allowlist bị từ chối.
- Artifact tag trỏ sang digest khác không làm thay đổi artifact đã phê duyệt.
- Token hết hạn/revoked không kích hoạt action.
- Duplicate delivery không tạo deployment trùng ngoài ý muốn.
- Queue message bị sửa hoặc thiếu source identity bị từ chối.
- Policy service hoặc identity provider unavailable tạo trạng thái unknown/hold theo policy.
- Token không xuất hiện trong log, artifact, image layer hoặc cache.
- Downstream audit ghi đúng initiator, effective principal và correlation ID.

Chạy test trên project/secret canary và target staging được kiểm soát. Không dùng token production thật để kiểm thử replay hoặc lạm dụng quyền.

## 32. Ma trận trạng thái xử lý trigger

Chuẩn hóa kết quả để sender và receiver không hiểu nhầm response:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `ACCEPTED` | Authentication và authorization đạt; event được ghi nhận để xử lý | Trả event/job ID, chưa khẳng định deploy hoàn tất |
| `REJECTED_AUTHN` | Token/chữ ký/issuer không hợp lệ | Không enqueue; audit và cảnh báo theo mức độ |
| `REJECTED_AUTHZ` | Principal không được phép action/target | Không enqueue; lưu policy reason |
| `REJECTED_REPLAY` | Event/token đã được dùng hoặc quá cũ | Không thực thi lần nữa |
| `INVALID_PAYLOAD` | Schema/field/size không hợp lệ | Không thực thi; trả lỗi an toàn |
| `DUPLICATE` | Event đã được xử lý hoặc đang xử lý | Trả reference hiện có nếu phù hợp |
| `PENDING` | Event đã enqueue nhưng downstream chưa hoàn tất | Theo dõi bằng event/deployment ID |
| `FAILED` | Downstream action lỗi | Giữ audit và trạng thái partial nếu có |
| `UNKNOWN` | Không thể xác định kết quả do dependency hoặc audit thiếu | Không coi là success; điều tra/reconcile |

`ACCEPTED` chỉ xác nhận receiver đã nhận request hợp lệ. Sender không được diễn giải response này thành deployment thành công. Kết quả cuối phải được lấy từ downstream job/deployment record và post-deployment verification.

## 33. Ví dụ cấu hình trust policy cho workload trigger

Một trust policy có thể ràng buộc issuer, audience, repository và workflow identity. Ví dụ dưới đây là pseudoconfiguration:

```yaml
triggerTrust:
  issuer: "https://ci.example.internal"
  audience: "pipeline-trigger.example.internal"
  subjects:
    - repository: "team/service-api"
      workflow: "release.yml"
      ref: "refs/heads/main"
      actions:
        - "request-staging-deploy"
  targetAllowlist:
    - "staging/service-api"
  token:
    maxAgeSeconds: 300
    requireUniqueEventId: true
  authorization:
    requireProtectedRef: true
    requireApprovalForProduction: true
```

Đây là cấu trúc minh họa, không phải schema OIDC hoặc CI provider. Hệ thống thực tế có thể biểu diễn subject bằng claim string, condition hoặc IAM trust policy. Hãy ánh xạ chính xác claim provider phát hành; không tự tạo claim rồi giả định issuer bảo đảm giá trị đó.

## 34. Checklist cấp và sử dụng token kích hoạt

Trước khi cấp token hoặc cấu hình một luồng trigger, hãy xác nhận:

- [ ] Token type, issuer, owner và mục đích được ghi trong inventory.
- [ ] Scope giới hạn theo source, action, target và environment.
- [ ] Token có TTL ngắn hoặc rotation/expiry rõ ràng.
- [ ] Không dùng PAT cá nhân hoặc token group-wide nếu có credential hẹp hơn.
- [ ] OIDC audience/issuer/subject được ràng buộc cụ thể khi sử dụng workload identity.
- [ ] Webhook signature được xác minh trên raw body bằng cơ chế provider hỗ trợ.
- [ ] Timestamp, event ID, nonce hoặc idempotency key chống replay/duplicate.
- [ ] Payload schema, ref, action, target và artifact reference được validate.
- [ ] Không nhận command/script/URL tùy ý từ payload.
- [ ] Approval và environment protection được kiểm tra ở đầu nhận.
- [ ] Trigger permission tách biệt với quyền signing, promotion và deployment.
- [ ] Token không đi qua URL, log, artifact, cache hoặc image layer.
- [ ] Receiver, queue và downstream worker có identity/quyền riêng.
- [ ] Audit sender/receiver liên kết bằng event/correlation ID.
- [ ] Có quy trình rotate, revoke và incident response khi token bị lộ.
- [ ] Có negative tests cho sai chữ ký, sai audience, replay, sai source và target ngoài allowlist.

## 35. Checklist kiểm soát blast radius và hậu kiểm bàn giao

Định kỳ rà soát:

- [ ] Ma trận source–action–target phản ánh quyền thực tế.
- [ ] Không có token dùng chung giữa repository hoặc môi trường khác trust domain.
- [ ] Token mồ côi, không sử dụng hoặc owner không còn hợp lệ đã được thu hồi.
- [ ] Broker không thể nâng quyền caller vượt policy.
- [ ] Queue message giữ nguyên identity/context và được xác minh lại trước action nhạy cảm.
- [ ] Artifact downstream được lấy theo digest và xác minh provenance/signature.
- [ ] Retry/duplicate không tạo action lặp không an toàn.
- [ ] Expiry, revocation, issuer rotation và stale policy được xử lý đúng.
- [ ] Log không chứa secret và audit trail được bảo vệ khỏi sửa/xóa.
- [ ] Bất thường về trigger volume, source, audience hoặc target có cảnh báo.
- [ ] Có bằng chứng kiểm thử định kỳ cho các trường hợp bị từ chối.
- [ ] Response `ACCEPTED` không bị hiểu nhầm thành deployment `VERIFIED`.

## 36. Nguyên tắc áp dụng

Bảo vệ token kích hoạt bằng cách giới hạn identity, audience, action, target và thời gian sử dụng. Xác minh webhook signature trên raw body, chống replay và duplicate, validate payload theo schema, kiểm tra ref/environment/approval từ nguồn tin cậy và không cho payload điều khiển command hoặc URL tùy ý. Ưu tiên workload identity ngắn hạn và token riêng cho từng trust boundary; tách quyền trigger khỏi quyền ký, promote và deploy.

Khi bàn giao qua broker hoặc queue, giữ source identity và correlation ID, revalidate authorization trước hành động nhạy cảm, lấy artifact bằng digest bất biến và xác minh bằng chứng ở downstream. Ghi audit ở sender, receiver và hệ thống đích; quản lý rotation/revocation và kiểm thử các trường hợp token sai, hết hạn, replay, sai audience hoặc target ngoài allowlist. Chỉ coi một lần bàn giao hoàn tất khi downstream đã xác minh và báo trạng thái cuối; `ACCEPTED` chỉ có nghĩa request đã được tiếp nhận.
