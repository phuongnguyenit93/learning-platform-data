# Xác minh bên gọi, bên nhận và tham chiếu nguồn được phép

Khi một pipeline gọi pipeline khác, gửi yêu cầu phát hành hoặc chuyển artifact sang một hệ thống có quyền cao hơn, cần xác minh cả hai đầu của giao tiếp và nguồn mà yêu cầu đang tham chiếu. Một request hợp lệ về mặt cú pháp không có nghĩa caller được phép yêu cầu hành động đó; một token hợp lệ cũng không có nghĩa receiver đang được nhắm tới là dịch vụ được phép nhận dữ liệu. Tương tự, tên branch, tag hoặc artifact do caller gửi không đủ để chứng minh nội dung đến từ source đã được review.

Trong phần **Bàn giao giữa pipeline** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **xác minh bên gọi, bên nhận và tham chiếu nguồn được phép**. Mục tiêu là xác thực danh tính workload gọi và dịch vụ nhận, kiểm tra quyền của caller đối với hành động và target cụ thể, ràng buộc yêu cầu với repository/workflow/ref/commit/artifact bất biến, đồng thời chống giả mạo, replay và nhầm lẫn giữa các môi trường. Receiver phải tự xác minh các điều kiện này trước khi thực hiện hành động đặc quyền; không được dựa vào lời khẳng định của caller.

## 1. Ba câu hỏi cần trả lời trước khi chấp nhận handoff

Một handoff giữa pipeline có ít nhất ba đối tượng tin cậy riêng:

1. **Caller:** workload nào tạo yêu cầu? Nó có phải workflow/service identity được tổ chức cho phép không?
2. **Receiver:** yêu cầu được gửi tới đúng service, environment và API đích không? Receiver có xác thực caller và bảo vệ endpoint của mình không?
3. **Source reference:** yêu cầu đang nói đến repository, workflow, ref, commit, run và artifact nào? Những tham chiếu này có thuộc nguồn được phép và đã được xác minh không?

Ba câu hỏi không thay thế nhau. Ví dụ, caller có thể là workflow release hợp lệ nhưng gửi request tới endpoint staging trong khi payload yêu cầu production. Hoặc receiver là deployment broker chính thức nhưng request lại trỏ tới commit từ fork. Một workflow có quyền đọc repository cũng không tự động có quyền publish package hoặc deploy production.

Hãy coi handoff là một quyết định authorization mới. Receiver cần kiểm tra identity, action, resource, source evidence và policy hiện hành trước khi cấp quyền hoặc thực hiện side effect.

## 2. Phân biệt authentication, authorization và source validation

| Lớp kiểm tra | Điều cần chứng minh | Ví dụ |
|---|---|---|
| Authentication caller | Ai đang gửi request? | OIDC token, mTLS certificate, signed service identity |
| Authentication receiver | Caller đang kết nối đúng dịch vụ nào? | TLS hostname validation, certificate chain, audience |
| Authorization | Caller được phép làm hành động nào trên resource nào? | Chỉ workflow release được promote package của repository A |
| Source validation | Source/ref/artifact có nằm trong trust policy không? | Repository ID, protected ref, commit SHA, run ID, digest |
| Request integrity | Payload có bị sửa sau khi ký không? | Signature/MAC trên canonical request |
| Freshness/replay protection | Request có còn mới và chưa được dùng trước đó? | Issued-at, expiry, nonce, idempotency key |

Một OIDC token hợp lệ chứng minh token được issuer chấp nhận và mang claims nhất định. Nó không tự quyết định quyền deploy. Một chữ ký request hợp lệ chứng minh key đã ký payload, nhưng nếu key thuộc caller không được phép thì request vẫn phải bị từ chối. Một commit SHA hợp lệ xác định nội dung Git, nhưng không chứng minh commit đó đã được review hoặc thuộc branch được phép phát hành.

Các lớp này cần được kiểm tra theo thứ tự và policy rõ ràng. Không gộp tất cả vào một điều kiện như “token exists” hoặc “workflow succeeded”.

## 3. Xác minh danh tính caller bằng workload identity

Ưu tiên workload identity do CI platform hoặc identity provider cấp thay cho username, IP address hay tên runner do caller tự khai. Identity token cần được xác minh bằng issuer đã cấu hình và các claim cần thiết.

Với OIDC, receiver hoặc broker thường kiểm tra:

- Issuer chính xác, không chấp nhận issuer tự khai.
- Audience dành riêng cho receiver/service.
- Subject hoặc claims xác định organization, repository và workflow.
- Repository ID/owner, workflow identity/path và revision.
- Event type, ref, environment và actor khi policy yêu cầu.
- Thời điểm phát hành, thời điểm hết hạn và token chưa bị replay theo cơ chế hỗ trợ.
- Các claim bổ sung do nền tảng cung cấp để xác định reusable workflow hoặc protected environment.

Không chỉ allowlist toàn bộ organization nếu chỉ một số workflow được phép gọi service. Ví dụ, workflow test của repository không nên có cùng quyền với workflow release được bảo vệ. Dùng subject/audience cụ thể hoặc custom claims đã được kiểm chứng để phân biệt.

Nếu dùng mTLS, xác minh certificate chain, SAN/subject, issuer, expiry và trạng thái thu hồi theo khả năng của hệ thống. Certificate cần gắn với workload/service identity được cấp; không xem IP hoặc hostname là danh tính đủ mạnh. mTLS bảo vệ kênh và xác thực peer, còn authorization theo repository/workflow/action vẫn phải được thực hiện ở tầng ứng dụng.

## 4. Xác minh receiver và ràng buộc đúng đích

Caller cũng phải chắc chắn nó đang gửi request tới receiver dự kiến. Nếu endpoint có thể bị thay đổi bằng input hoặc config không được bảo vệ, attacker có thể chuyển token hoặc dữ liệu release sang một dịch vụ giả mạo.

Các kiểm soát ở phía caller:

- Dùng endpoint cố định trong configuration được bảo vệ hoặc service discovery đáng tin.
- Xác minh TLS certificate và hostname; không tắt certificate validation.
- Không cho PR/dispatch input chọn URL tùy ý.
- Gắn audience của OIDC token với đúng receiver, tránh token dùng được ở nhiều dịch vụ.
- Dùng allowlist hostname/account/region/environment.
- Không theo redirect tới host khác khi request có credential hoặc token.
- Không ghi authorization header, token hoặc signed request vào log.
- Kiểm tra response identity/request ID và trạng thái xử lý từ receiver.

Các kiểm soát ở phía receiver:

- Chỉ expose endpoint cần thiết và xác thực peer trước khi parse payload lớn.
- Tách endpoint theo environment hoặc yêu cầu target environment rõ ràng.
- Kiểm tra caller được phép gọi API operation đó.
- Không tin target/resource do caller gửi nếu chưa map qua allowlist.
- Trả response có request ID, decision và trạng thái; không tiết lộ secret hoặc chi tiết nội bộ.
- Ghi audit request/decision ở nơi caller không thể sửa.

Một token có audience dành cho service A không được chấp nhận tại service B. Nếu một broker phục vụ nhiều environment, policy phải kiểm tra environment/target độc lập với endpoint.

## 5. Xác minh source reference theo allowlist

Source reference là tập hợp metadata định vị nội dung và quy trình tạo artifact. Không nên chỉ nhận một branch hoặc tag name. Hãy ràng buộc ít nhất các trường sau:

| Tham chiếu | Cách xác minh |
|---|---|
| Repository | Repository ID và owner phải thuộc allowlist; kiểm tra cả source repo và base repo |
| Workflow | Workflow ID/path/revision thuộc workflow đã được review |
| Event | Chỉ chấp nhận event phù hợp, ví dụ push vào protected branch hoặc release event |
| Ref | Branch/tag nằm trong allowlist và được bảo vệ theo policy |
| Commit | Full commit SHA; kiểm tra commit thuộc repository/ref đã xác minh |
| Workflow run | Run ID được truy vấn từ CI control plane; kiểm tra repository, workflow, event, conclusion và head SHA |
| Artifact | Artifact ID/run ID và digest; không chỉ dựa vào tên file hoặc tag |
| Provenance | Builder identity, source, materials và predicate đáp ứng verifier policy |

Repository name có thể đổi hoặc trùng giữa các tổ chức; ưu tiên ID ổn định kết hợp owner. Ref có thể bị di chuyển nếu tag không immutable. Commit SHA là định danh nội dung tốt hơn nhưng vẫn cần kiểm tra commit thuộc repository và ref được phép. Artifact name chỉ là nhãn, không phải định danh bất biến.

Nếu source được lấy qua submodule, reusable workflow, action hoặc remote build module, xác minh cả revision phụ thuộc. Một source commit được bảo vệ vẫn có thể gọi action tag mutable hoặc image tag thay đổi; trust policy phải bao gồm các đầu vào này khi chúng ảnh hưởng artifact.

## 6. Chỉ cho phép ref và event phù hợp với hành động

Không phải mọi ref hợp lệ đều được phép thực hiện mọi hành động.

Ví dụ:

- Pull request từ fork có thể được phép chạy test trong sandbox, nhưng không được publish hoặc deploy.
- Push vào branch feature có thể tạo preview environment, nhưng không được cấp production credential.
- Push vào protected branch có thể tạo candidate, nhưng cần release gate trước khi publish.
- Tag release đã ký có thể được phép promotion nếu tag immutable và source commit đã được xác minh.
- Workflow dispatch có thể yêu cầu redeploy một release đã tồn tại, nhưng không được chọn commit tùy ý để ký hoặc publish.
- Workflow run thành công không đồng nghĩa với approval; kết luận success chỉ là một dữ kiện trong policy.

Receiver nên dùng bảng ánh xạ rõ ràng giữa action và source condition:

| Hành động | Source/event được phép | Điều kiện bổ sung |
|---|---|---|
| Chạy test | Pull request/branch được phép | Runner cách ly, không có secret production |
| Tạo preview | Pull request từ repository được duyệt | Target preview cố định, TTL và cleanup |
| Publish candidate | Protected branch push | Scan, SBOM, provenance và digest |
| Ký release | Release workflow được bảo vệ | Signer identity allowlist, approval và verified digest |
| Deploy staging | Artifact đã verify | Staging approval/policy và target allowlist |
| Deploy production | Release tag/ref được bảo vệ | Independent approval, signature/provenance và digest chính xác |

Nếu không xác định được ref/event hoặc API trả về metadata không đầy đủ, từ chối hành động đặc quyền và ghi lý do. Không fallback sang branch mặc định hoặc tag mới nhất.

## 7. Ràng buộc yêu cầu với artifact digest và provenance

Khi handoff yêu cầu publish hoặc deploy, source reference cần được liên kết với artifact thực tế. Không để caller gửi tên package rồi receiver tự resolve tag mutable.

Một release request nên mang:

- Repository ID và source commit SHA.
- Workflow ID/run ID và builder identity.
- Artifact URI hoặc registry/repository.
- Digest bất biến, ví dụ SHA-256.
- Provenance/attestation reference.
- Signature/certificate identity.
- Security gate result và policy revision.
- Target environment/resource.
- Approval reference.

Receiver phải tự lấy hoặc xác minh metadata qua API đáng tin, tính lại digest nếu có thể, xác minh signature/provenance và so sánh với policy. Không tin digest chỉ vì caller khai báo; digest phải khớp nội dung được tải hoặc registry trả về. Nếu artifact được copy giữa registry, tính lại digest ở đích và xác nhận nội dung không thay đổi.

Một request có signature hợp lệ nhưng digest không khớp artifact hoặc provenance trỏ tới workflow khác phải bị từ chối. Không “sửa” provenance để phù hợp request.

## 8. Chống giả mạo, thay đổi payload và replay

Handoff có thể bị giả mạo hoặc phát lại nếu receiver không xác minh integrity và freshness.

Các biện pháp:

- Dùng TLS; với service-to-service có quyền cao, cân nhắc mTLS.
- Ký payload hoặc dùng MAC khi cần integrity end-to-end ngoài TLS.
- Canonicalize payload trước khi ký để tránh khác biệt serialization.
- Ràng buộc signature với method, endpoint, audience, request body digest và target.
- Có `issued_at`, `expires_at`, nonce hoặc sequence.
- Lưu nonce/request ID đã dùng trong thời gian hiệu lực để từ chối replay.
- Dùng idempotency key cho thao tác có side effect như deploy/publish.
- Không cho cùng một request ID tạo nhiều release/deployment ngoài ý muốn.
- Giới hạn clock skew và ghi nhận collector/receiver timestamp.
- Xoay signing key/certificate và có quy trình thu hồi.

Idempotency không thay thế authorization. Nó chỉ ngăn lặp hành động cho cùng request key; receiver vẫn phải kiểm tra caller và policy. Nếu một request đã được xử lý, trả lại trạng thái đã ghi nhận thay vì thực hiện lại side effect.

## 9. Không dùng metadata caller làm bằng chứng độc lập

Caller có thể gửi các trường như repository, branch, actor, workflow name, approval status hoặc artifact digest. Những trường đó là dữ liệu đầu vào, không phải bằng chứng độc lập.

Receiver nên:

1. Xác thực token/certificate của caller.
2. Lấy run metadata từ CI control plane bằng API với credential read-only của receiver.
3. Đối chiếu repository ID, workflow ID, event, ref, head SHA và conclusion.
4. Lấy approval/environment status từ nguồn quản trị đáng tin.
5. Xác minh artifact digest, signature và provenance từ registry/attestation service.
6. Đánh giá quyền của caller đối với action/target theo policy.
7. Tạo quyết định allow/deny có policy version và audit record.

Nếu receiver không thể truy vấn control plane hoặc trust service, không coi payload caller là fallback. Với hành động đặc quyền, lỗi xác minh phải fail closed.

## 10. Ví dụ request envelope cho handoff

Một envelope có thể biểu diễn yêu cầu đã được xác thực như sau:

```json
{
  "schema": "pipeline-handoff/v1",
  "request_id": "req-7f2b9a",
  "issued_at": "2026-12-14T10:20:00Z",
  "expires_at": "2026-12-14T10:25:00Z",
  "audience": "deployment-broker.production",
  "caller": {
    "issuer": "https://token.actions.githubusercontent.com",
    "repository_id": "98765",
    "workflow_id": "release.yml",
    "run_id": "48152",
    "ref": "refs/tags/v4.8.2"
  },
  "source": {
    "repository_id": "98765",
    "commit_sha": "<FULL_COMMIT_SHA>",
    "artifact_digest": "sha256:<64_HEX_DIGEST>",
    "provenance_ref": "attestation://release/48152"
  },
  "action": "deploy",
  "target": "production/service-a",
  "approval_ref": "approval-2026-0142",
  "nonce": "<ONE_TIME_NONCE>"
}
```

Đây chỉ là cấu trúc minh họa. Các trường `caller`, `source` và `approval_ref` trong payload không tự trở thành sự thật chỉ vì có mặt. Receiver phải đối chiếu chúng với claims đã xác minh, CI control plane, artifact registry và approval system. Chữ ký/MAC cần bao phủ toàn bộ envelope theo serialization chuẩn, và audience phải khớp receiver.

Không đưa token OIDC, password, private key hoặc credential broker response vào envelope. Handoff nên chứa reference và bằng chứng có thể truy vấn, không chứa bí mật dài hạn.

## 11. Ví dụ policy kiểm tra caller, receiver và source reference

Một policy minh họa:

```yaml
policyVersion: "3"
receiver:
  audience: "deployment-broker.production"
  allowedHost: "deploy-broker.internal.example"

callers:
  - repositoryId: "98765"
    workflowId: "release.yml"
    allowedEvents:
      - "push"
    allowedRefs:
      - "refs/tags/v*"
    allowedEnvironments:
      - "production"
    allowedActions:
      - "deploy"

source:
  requireFullCommitSha: true
  requireVerifiedProvenance: true
  requireSignature: true
  requireArtifactDigest: true
  rejectForkRepository: true

request:
  maxAgeSeconds: 300
  requireNonce: true
  requireIdempotencyKey: true
  rejectUnknownFields: true

decision:
  missingEvidence: deny
  identityMismatch: deny
  sourceNotAllowed: deny
  digestMismatch: deny
```

Policy thực tế cần engine hỗ trợ glob/ref semantics chính xác, repository IDs, workflow identity và approval claims. Pattern `refs/tags/v*` chỉ là ví dụ; cần đảm bảo tag protection/immutability và xác minh tag trỏ tới commit được phép. Không dùng pattern rộng nếu attacker có thể tạo tag phù hợp. Policy phải được lưu ở nguồn được bảo vệ, version hóa và audit; caller không được cung cấp policy revision để tự chọn rule yếu hơn.

## 12. Ví dụ GitHub Actions: gửi handoff tới receiver cố định

Ví dụ dưới đây minh họa job release gửi metadata tới broker qua endpoint cố định và dùng OIDC token có audience riêng. Action/API client phải được pin và review; broker tự xác minh token, run metadata, source ref, artifact digest, provenance và approval.

```yaml
name: request-production-deploy

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  request-deploy:
    runs-on: ubuntu-24.04
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify release artifact
        run: ./trusted-tools/verify-release.sh

      - name: Request deployment from fixed broker
        env:
          BROKER_URL: "https://deploy-broker.internal.example"
          ARTIFACT_DIGEST: ${{ vars.RELEASE_ARTIFACT_DIGEST }}
          SOURCE_SHA: ${{ vars.RELEASE_SOURCE_SHA }}
        run: |
          set -euo pipefail
          set +x
          ./trusted-tools/request-deploy.sh \
            --broker "$BROKER_URL" \
            --audience "deployment-broker.production" \
            --artifact-digest "$ARTIFACT_DIGEST" \
            --source-sha "$SOURCE_SHA"
```

Các điểm phải hoàn thiện trước khi áp dụng:

1. `BROKER_URL` phải đến từ cấu hình được bảo vệ; không nhận URL từ PR title, dispatch input hoặc artifact.
2. Script request phải lấy OIDC token bằng cơ chế chính thức, dùng audience riêng và không in token ra stdout/stderr.
3. Broker phải xác minh issuer, audience, repository ID, workflow identity, event, ref, environment và thời hạn token.
4. Broker phải truy vấn CI control plane để xác minh run ID, source SHA, conclusion và protected ref; không tin source SHA do caller tự khai.
5. Broker phải lấy approval từ environment/deployment approval system và ràng buộc approval với target cùng artifact digest.
6. Artifact digest và provenance phải được xác minh độc lập; không dùng tag mutable làm định danh cuối.
7. Broker cần nonce/idempotency key, request expiry và audit record để chống replay.
8. Job caller chỉ có quyền đọc source và lấy OIDC token; broker cấp hành động deploy theo policy riêng, không trao credential cloud trực tiếp cho caller.

Workflow dispatch không tự chứng minh người gọi được phép deploy. Environment protection và broker authorization cần kiểm tra độc lập; nếu thiếu approval hoặc metadata không khớp, broker từ chối.

## 13. Xử lý lỗi xác minh và thay đổi giữa lúc handoff

Một handoff có thể trở nên không hợp lệ sau khi caller tạo request nhưng trước khi receiver thực hiện. Ví dụ, tag bị di chuyển, approval bị thu hồi, key bị revoke hoặc artifact bị quarantine.

Receiver nên xác minh lại các điều kiện có thể thay đổi ngay trước side effect:

- Approval còn hiệu lực và gắn đúng digest/target.
- Trust state của artifact vẫn là Trusted.
- Signature/provenance vẫn đáp ứng policy hiện tại.
- Caller identity chưa bị thu hồi hoặc disable.
- Source ref/tag vẫn trỏ tới commit được phê duyệt.
- Policy version hiện tại không yêu cầu điều kiện mới.
- Request chưa hết hạn và chưa được xử lý trước đó.

Nếu source reference thay đổi, không âm thầm chuyển sang commit/tag mới. Tạo request mới, chạy lại gate và approval. Nếu verifier hoặc control plane không truy cập được, giữ request ở trạng thái pending/denied theo policy; không thực hiện deploy bằng dữ liệu cache cũ nếu cache đã hết thời hạn tin cậy.

## 14. Kiểm thử âm và phát hiện handoff sai

Tạo test suite cho cả caller, receiver và source reference:

- Token đúng issuer nhưng sai audience.
- Caller là workflow hợp lệ nhưng repository ID không nằm trong allowlist.
- Repository đúng nhưng workflow ID/path không được phép.
- Workflow đúng nhưng event là pull request thay vì release event.
- Ref là branch feature hoặc tag không được bảo vệ.
- Commit SHA không thuộc repository/ref đã xác minh.
- Run ID thuộc repository khác hoặc workflow khác.
- Run conclusion là failure/cancelled/skipped.
- Artifact name đúng nhưng run ID/digest không khớp.
- Provenance thiếu, signer identity sai hoặc digest mismatch.
- Receiver hostname/certificate không hợp lệ hoặc endpoint bị thay đổi.
- Request hết hạn, nonce đã dùng hoặc idempotency key xung đột.
- Approval bị thu hồi hoặc target khác với target đã duyệt.
- Caller thêm trường ngoài schema hoặc yêu cầu action không được phép.
- CI control plane không truy cập được nhưng caller vẫn gửi payload success.

Mỗi trường hợp phải có kết quả rõ: deny, quarantine hoặc yêu cầu approval mới. Không biến lỗi verifier thành warning cho hành động production. Test cả retry để chứng minh cùng request không tạo side effect lặp và audit record vẫn liên kết đúng request ID.

## 15. Audit và checklist xác minh handoff

Audit record nên liên kết:

- Request ID, nonce/idempotency key fingerprint và thời điểm nhận.
- Caller issuer, subject, repository ID, workflow ID và run ID đã xác minh.
- Receiver identity, audience, endpoint/service và environment.
- Source repository, event, ref, commit SHA và workflow conclusion.
- Artifact URI, digest, signature/provenance reference và trust state.
- Action, target resource, approval reference và policy version.
- Quyết định allow/deny, lý do, verifier result và thời điểm thực hiện side effect.
- Retry/replay detection, request expiry và trạng thái idempotency.

Không ghi token OIDC, secret, private key hoặc authorization header. Nếu cần đối chiếu, ghi key ID, certificate fingerprint, token ID hoặc claim đã rút gọn theo policy.

Checklist:

- **Caller:** Identity có được xác minh từ issuer/certificate đáng tin và đúng workflow?
- **Receiver:** Endpoint, hostname, certificate và audience có khớp dịch vụ đích?
- **Authorization:** Caller có quyền đúng trên action và target cụ thể?
- **Source:** Repository ID, workflow, event, protected ref và full commit SHA có hợp lệ?
- **Run:** Run ID và conclusion được xác minh qua CI control plane?
- **Artifact:** Digest, signature và provenance khớp nội dung thực tế?
- **Approval:** Approval còn hiệu lực và gắn với đúng digest/environment?
- **Freshness:** Request còn hạn, nonce chưa dùng và thao tác có idempotency?
- **Input:** Schema allowlist được áp dụng; unknown field và dynamic URL/command bị từ chối?
- **Failure:** Thiếu evidence, verifier outage hoặc identity mismatch đều fail closed?
- **Audit:** Có thể tái dựng caller, receiver, source, policy và quyết định mà không lưu secret?

Security gate phải từ chối handoff khi caller/receiver identity không khớp, audience sai, source reference ngoài allowlist, commit/run/artifact không xác minh được, approval không còn hiệu lực hoặc request bị replay. Không chấp nhận “workflow success” hoặc tên branch/tag như bằng chứng duy nhất cho quyền publish/deploy.

## Kết luận

Một handoff an toàn cần xác minh đồng thời bên gọi, bên nhận và nguồn được tham chiếu. Hãy dùng workload identity và audience riêng để xác thực caller/receiver; áp dụng authorization theo action và target; kiểm tra repository, workflow, event, protected ref, commit SHA, run ID, artifact digest và provenance từ nguồn độc lập; đồng thời chống replay bằng expiry, nonce và idempotency. Receiver phải tự kiểm tra policy ngay trước side effect và fail closed khi thiếu bằng chứng. Khi request chỉ được chấp nhận từ workload đúng, gửi tới dịch vụ đúng và trỏ tới source/artifact đã xác minh, việc bàn giao giữa pipeline mới giữ được ranh giới tin cậy.
