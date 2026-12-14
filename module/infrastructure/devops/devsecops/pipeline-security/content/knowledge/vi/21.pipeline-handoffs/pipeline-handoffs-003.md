# Giới hạn tham số chuyển tiếp và quyền được kế thừa

Trong module `DEVSECOPS_PIPELINE_SECURITY`, một pipeline thường gọi pipeline khác, khởi chạy reusable workflow, tạo child pipeline hoặc bàn giao công việc cho hệ thống triển khai. Mỗi lần bàn giao đều chuyển dữ liệu và có thể tạo ra một ngữ cảnh thực thi mới. Nếu pipeline gửi toàn bộ biến môi trường, token, artifact hoặc quyền của job cha sang job con, một bước ít tin cậy có thể nhận được khả năng truy cập vượt quá nhiệm vụ của nó.

Tham số chuyển tiếp thường bị xem là dữ liệu cấu hình đơn giản. Trên thực tế, chúng có thể quyết định repository/ref được checkout, image được triển khai, cluster/account được chọn, script được gọi hoặc quyền được yêu cầu. Một giá trị do pull request hoặc người gọi cung cấp có thể trở thành lệnh hoặc selector có tác động production nếu pipeline nhận không kiểm tra.

Thiết kế an toàn cần một **handoff contract** rõ ràng: chỉ truyền các trường đã định nghĩa, kiểm tra kiểu và giá trị theo allowlist, ràng buộc với run/source/artifact bất biến, và cấp identity/quyền mới theo policy của pipeline nhận. Quyền của pipeline cha không tự động trở thành quyền của pipeline con. Secret, token và approval phải được cấp riêng, đúng thời điểm và đúng phạm vi.

## 1. Xem mỗi lần bàn giao là một ranh giới tin cậy

Pipeline handoff xảy ra khi một job hoặc workflow gửi dữ liệu để một tiến trình khác tiếp tục thực hiện. Một số dạng phổ biến:

- Job gọi reusable workflow hoặc workflow template.
- Workflow phát sự kiện để workflow khác chạy.
- Parent pipeline tạo child/downstream pipeline.
- Pipeline ở repository/project khác được kích hoạt qua API hoặc trigger token.
- CI gọi Jenkins, Argo CD, Tekton, Spinnaker hoặc deployment service.
- Job build upload artifact để job release/deploy tải về.
- Một job phát hành metadata, output hoặc biến cho job tiếp theo.

Mỗi dạng có semantics khác nhau về biến, token, secret, identity, artifact và quyền. Không giả định nền tảng sẽ tự động giới hạn dữ liệu được kế thừa theo nguyên tắc least privilege.

| Thành phần bàn giao | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Parameters/inputs | `release_id`, `target_env`, `image_digest` | Ai kiểm soát giá trị? Có validate kiểu, format và allowlist không? |
| Outputs | Job output, dotenv report, pipeline variable | Có thể bị sửa hoặc chứa dữ liệu do mã không tin cậy tạo không? |
| Environment variables | `CI_*`, `DEPLOY_TARGET`, `PATH` | Có biến nào chứa token, endpoint hoặc selector đặc quyền không? |
| Secrets | Registry token, cloud credential, signing key | Có thực sự cần chuyển không? Scope, lifetime và audience là gì? |
| Identity/token | CI job token, OIDC assertion, service account | Pipeline nhận được xác thực với identity nào và được phép làm gì? |
| Artifacts | Binary, image, manifest, report, script | Nguồn tạo, run ID, digest và provenance có được xác minh không? |
| Permissions | Repository write, registry push, cloud deploy | Quyền được cấp ở đâu và có bị kế thừa rộng hơn cần thiết không? |
| Approval/context | Environment approval, release record | Approval có gắn với đúng digest, target và run không? |

### Nguyên tắc phân tách

Pipeline gửi chịu trách nhiệm xác định dữ liệu cần chuyển và nguồn của dữ liệu. Pipeline nhận chịu trách nhiệm xác minh lại dữ liệu trước khi dùng. Việc pipeline cha đã xác minh một input không miễn cho pipeline con khỏi kiểm tra, vì dữ liệu có thể bị thay đổi, replay hoặc đi qua một đường khác.

## 2. Định nghĩa handoff contract

Handoff contract là schema có version mô tả chính xác những gì pipeline gửi được phép chuyển và pipeline nhận được phép chấp nhận.

Một contract nên xác định:

- Tên và version của contract.
- Trường bắt buộc/tùy chọn, kiểu dữ liệu, format và giới hạn độ dài.
- Nguồn hợp lệ của từng trường: CI control plane, release registry, artifact attestation hay user input.
- Allowlist giá trị như repository ID, ref, environment, region, cluster và service.
- Quan hệ giữa các trường, ví dụ digest phải thuộc image repository đã được duyệt.
- Trường nào là metadata, trường nào có thể ảnh hưởng hành vi.
- Trường nào được phép công khai và trường nào nhạy cảm.
- Cách xác minh chữ ký, run identity, source SHA và artifact digest.
- Version tương thích, thời hạn và quy trình thay đổi contract.
- Hành vi khi thiếu trường, schema không hỗ trợ hoặc validation thất bại.

Ví dụ contract mô tả:

```yaml
handoff_contract:
  name: production-release
  version: 2
  required:
    release_id:
      type: string
      pattern: "^rel-[a-z0-9-]{8,40}$"
    source_commit:
      type: string
      pattern: "^[0-9a-f]{40}$"
    image_digest:
      type: string
      pattern: "^sha256:[0-9a-f]{64}$"
    target_environment:
      type: string
      enum: [staging, production]
  forbidden_fields:
    - access_token
    - cloud_secret_key
    - private_key
    - raw_environment_dump
  artifact:
    repository: registry.example.internal/payments/api
    require_provenance: true
    require_signed_sbom: true
  approval:
    required_for: [production]
    bind_to: [release_id, image_digest, target_environment]
```

Đây là schema minh họa; cần dùng validator và contract registry thực tế. Regex chỉ kiểm tra hình dạng, không chứng minh commit hoặc digest tồn tại. `target_environment` cần được đối chiếu với release policy và approval; một input đúng enum vẫn không tự cấp quyền production.

### Không dùng “truyền tất cả” làm contract

Các cách truyền toàn bộ environment, tất cả pipeline variables hoặc tất cả secrets làm contract trở nên không xác định. Khi pipeline cha thêm biến mới, pipeline con có thể nhận thêm quyền hoặc dữ liệu nhạy cảm mà không qua review. Hãy dùng allowlist field cụ thể và xem mỗi field mới là thay đổi bảo mật cần review.

## 3. Phân loại tham số theo mức độ tin cậy

Không phải mọi input đều có cùng nguồn hoặc độ tin cậy. Phân loại trước khi thiết kế validation.

| Loại input | Ví dụ | Mức tin cậy và cách xử lý |
|---|---|---|
| User-controlled | Workflow dispatch input, comment, form, PR field | Không tin cậy; validate chặt, allowlist và authorize riêng |
| Source-controlled | File config, manifest, script, build parameter trong repo | Có thể bị thay đổi trong PR; review và policy trước khi dùng đặc quyền |
| CI control-plane metadata | Repository ID, run ID, event type, protected ref claim | Lấy từ nền tảng, xác minh issuer và ràng buộc với run |
| Trusted release metadata | Release record đã ký, approved target, artifact digest | Xác minh chữ ký, owner, freshness và liên kết với run |
| Derived output | Job output, dotenv artifact, generated manifest | Có thể chịu ảnh hưởng từ code chạy trong job; kiểm tra schema và nguồn |
| Secret/credential | Token, key, password, session | Không truyền như parameter thông thường; cấp qua secret/identity mechanism riêng |
| Deployment selector | Account, cluster, namespace, region, role | Allowlist từ policy quản trị; không để caller chọn tùy ý |

Giá trị do nền tảng cung cấp cũng cần kiểm tra ngữ cảnh. Ví dụ, `run_id` xác định một lần chạy nhưng không chứng minh lần chạy thuộc workflow/repository được phép. Cần xác minh cả repository/project, event, ref, workflow revision và kết quả.

## 4. Kiểm tra kiểu, format và giới hạn đầu vào

Pipeline nhận cần validate mọi input trước khi dùng. Không dựa vào giao diện form hoặc YAML type của caller vì API, webhook hoặc pipeline khác có thể gửi giá trị ngoài dự kiến.

Các kiểm tra cơ bản:

- Kiểu dữ liệu chính xác: string, integer, boolean, enum hoặc danh sách có schema.
- Độ dài tối đa và số lượng phần tử.
- Regex/format cho ID, digest, commit SHA và version.
- Allowlist cho repository, environment, account, cluster, namespace và region.
- Canonicalization: chuẩn hóa case, Unicode, path và URL trước khi so sánh.
- Chặn ký tự điều khiển, newline, null byte và giá trị có thể thay đổi cách parse.
- Kiểm tra quan hệ giữa các field, ví dụ release ID phải khớp record có digest tương ứng.
- Từ chối field không biết hoặc field dư thừa trong contract version nghiêm ngặt.
- Giới hạn kích thước payload và nesting depth.

### Validate theo allowlist

Nếu pipeline nhận một `target_environment`, dùng danh sách môi trường được cấu hình trong policy tin cậy. Không xây tên account/cluster từ input tùy ý rồi gọi API. Nếu input là `region`, chỉ chấp nhận region mà service đó được triển khai. Nếu input là repository, so sánh repository ID/URI chuẩn hóa với danh sách cho phép.

### Regex không thay thế authorization

Một chuỗi `prod-us-east-1` có thể đúng format nhưng caller vẫn không có quyền triển khai tới môi trường đó. Validation xác định dữ liệu có hình dạng hợp lệ; authorization xác định actor/workflow có được phép thực hiện hành động trên resource hay không. Hai bước phải độc lập.

## 5. Không chuyển tham số thành lệnh shell

Input thường nguy hiểm khi được nối vào shell, SQL, template, path hoặc URL. Một trường có vẻ chỉ là tên branch hoặc release label có thể chứa ký tự làm thay đổi cú pháp.

Tránh:

```yaml
- name: Unsafe command
  run: deploy-tool --environment ${{ inputs.target_environment }}
```

Expression được thay trực tiếp vào script trước khi shell phân tích. Nếu input chứa dấu nháy hoặc metacharacter, có thể làm thay đổi command. Dùng environment mapping và quote đúng, đồng thời validate allowlist:

```yaml
- name: Validate and deploy
  env:
    TARGET_ENV: ${{ inputs.target_environment }}
  run: |
    set -euo pipefail
    case "$TARGET_ENV" in
      staging|production) ;;
      *) echo "Unsupported target" >&2; exit 1 ;;
    esac
    /opt/trusted-deploy/bin/deploy --environment "$TARGET_ENV"
```

Đây là ví dụ cho Bash runner. Trong PowerShell hoặc cmd, dùng cơ chế truyền argument an toàn tương ứng. Không dùng `eval`, `Invoke-Expression`, `sh -c` với chuỗi input, hoặc ghép input vào script động. Nếu tool hỗ trợ API/argument array, ưu tiên truyền từng argument riêng.

### Path và URL cũng cần canonicalize

Nếu input chọn file, artifact path hoặc endpoint, chặn path traversal, URL scheme không được phép, userinfo/query credential và redirect tới host ngoài allowlist. Chỉ kiểm tra prefix chuỗi có thể sai khi path chứa `..`, symlink hoặc encoding khác nhau. Dùng canonical path và kiểm tra nó vẫn nằm trong root được phép.

## 6. Giới hạn quyền được kế thừa

Quyền có thể được kế thừa qua nhiều cơ chế: token mặc định, service account, runner identity, environment variables, job token, cloud role, group/folder credential hoặc quyền của workflow được gọi.

Nguyên tắc:

- Không giả định job con có quyền thấp hơn job cha nếu chưa kiểm tra semantics nền tảng.
- Không truyền token cha qua input/output hoặc artifact.
- Không dùng chung service account chỉ để tiện gọi pipeline con.
- Job con tự nhận identity riêng qua workload identity hoặc credential broker.
- Giới hạn quyền token theo repository/project, resource, action và thời gian.
- Nếu pipeline con chỉ cần đọc artifact, chỉ cấp read permission cho artifact repository.
- Nếu cần deploy, cấp deploy role sau khi xác minh release và approval.
- Không để child pipeline nâng quyền vượt caller nếu platform không cho phép; xác minh enforcement thực tế.
- Audit quyền hiệu lực trong job, không chỉ khai báo trong YAML.

### Phân biệt quyền gọi và quyền thực hiện

Một pipeline có thể có quyền gọi downstream nhưng downstream có quyền riêng trên hệ thống đích. Quyền tạo trigger không nên tự động mang theo quyền deploy. Pipeline nhận cần xác thực caller, kiểm tra release context và lấy identity đúng mục đích. Một trigger token hợp lệ chỉ chứng minh ai đã gọi endpoint theo cơ chế đó; nó không chứng minh artifact hoặc parameters an toàn.

## 7. Secret không phải tham số thông thường

Secret nên được cấp qua secret manager, protected variable hoặc workload identity có policy rõ ràng, thay vì đóng gói trong parameter payload.

Không chuyển:

- Cloud access key hoặc refresh token.
- CI job token/personal access token.
- Registry password hoặc publish token.
- SSH/TLS/GPG private key.
- Database password hoặc connection string có credential.
- Kubeconfig chứa bearer token/client key.
- Nội dung toàn bộ environment hoặc credential file.

Thay vào đó:

- Pipeline nhận xác minh identity qua OIDC hoặc cơ chế workload identity.
- Secret manager cấp credential ngắn hạn sau khi policy kiểm tra caller, workflow, ref và environment.
- Credential chỉ có quyền với resource cần dùng và hết hạn nhanh.
- Secret được inject trong đúng step, không xuất ra job output, cache hoặc artifact.
- Job con không nhận secret của job cha nếu không có nhu cầu và authorization riêng.

### Tránh `secrets: inherit` hoặc truyền toàn bộ secrets

Một số nền tảng cho phép reusable workflow kế thừa toàn bộ secrets từ caller. Cơ chế này tiện nhưng làm contract rộng và dễ bị mở rộng ngoài ý muốn. Ưu tiên map từng secret được phép và chỉ khi cần. Nếu buộc phải dùng inheritance, xác minh danh sách secret caller có thể cung cấp, quyền truy cập của workflow được gọi và mọi thay đổi workflow revision; không dùng nó giữa trust domain khác nhau.

## 8. OIDC và workload identity tại ranh giới handoff

OIDC có thể giúp pipeline nhận lấy credential riêng mà không cần pipeline cha gửi secret. Tuy nhiên, token claim cần ràng buộc chính xác với workflow và môi trường.

Verifier hoặc cloud trust policy nên kiểm tra:

- Issuer đúng nền tảng CI.
- Audience đúng dịch vụ nhận token.
- Repository/project ID hoặc namespace chính xác.
- Workflow identity/path và revision nếu nền tảng hỗ trợ.
- Protected ref, event type và commit SHA.
- Environment claim, approval/protection status nếu có.
- Caller/downstream relationship và run identity.
- Thời gian phát hành, expiry và nonce/replay protection theo cơ chế hỗ trợ.

Không tin một claim chỉ vì nó xuất hiện trong parameter payload. Claim phải đến từ token được ký bởi issuer tin cậy và được xác minh cryptographically. Không dùng một OIDC role chung cho test, staging và production.

### Audience và token forwarding

Token được phát hành cho một audience không nên được chuyển tiếp sang service khác. Pipeline nhận nên yêu cầu token có audience của chính nó hoặc lấy token mới từ identity provider. Tránh dùng bearer token như một thông điệp handoff; ai có token có thể dùng quyền của token trong thời hạn hiệu lực.

## 9. Artifact và output không phải dữ liệu tin cậy mặc định

Artifact có thể được tạo bởi source code, build script hoặc dependency không tin cậy. Một file JSON hợp lệ về cú pháp có thể chứa image digest của attacker; một dotenv file có thể ghi đè biến môi trường; một archive có thể chứa script hoặc symlink.

Khi nhận artifact từ pipeline khác:

- Xác minh repository/project, workflow, run ID và source revision của lần tạo.
- Lấy artifact theo ID/run cụ thể, không theo tên chung hoặc “latest”.
- Tính digest và xác minh attestation/provenance cho đúng subject.
- Kiểm tra schema của manifest/metadata; từ chối field không được hỗ trợ.
- Không thực thi script, binary hoặc plugin từ artifact nếu chưa có kiểm soát riêng.
- Giải nén trong sandbox, chống path traversal/symlink và giới hạn kích thước.
- Không dùng artifact để truyền secret, token hoặc credential.
- Sau khi promote/copy, xác minh digest vẫn đúng.

### Output do job tạo

Job output thường là chuỗi do step ghi ra. Nếu step chạy mã không tin cậy, output đó cũng không đáng tin. Không để output tự chọn `role`, `cluster`, `namespace`, `deploy_command`, `workflow_ref` hoặc đường dẫn thực thi trong job đặc quyền. Output nên chỉ mang dữ liệu cần thiết và được xác minh với nguồn có thẩm quyền.

## 10. Handoff giữa các stage trong cùng pipeline

Ngay cả trong một workflow, quyền và dữ liệu giữa các job cần được tách. Job test không nên truyền toàn bộ environment sang job deploy. Job build chỉ cần gửi artifact ID/digest và metadata cần thiết.

Một mẫu handoff hợp lý:

```text
build job:
  source_commit = immutable SHA
  artifact_digest = sha256 digest
  provenance_ref = attestation reference
  sbom_ref = SBOM reference
  scan_evidence_ref = scan evidence reference

deploy job:
  receives only those references
  verifies source, digest, signer and policy
  obtains a new deployment identity
  requests approval for exact digest and target
  deploys the same digest
```

Không truyền `GITHUB_TOKEN`, `CI_JOB_TOKEN`, cloud key hoặc toàn bộ `env`. Nếu job deploy cần một thông tin khác, thêm field vào contract, ghi rõ nguồn và review tác động.

### Output phải có namespace và version

Tránh output chung chung như `value`, `token`, `target` hoặc `status`. Dùng tên có nghĩa như `artifact_digest`, `source_commit`, `release_record_id`. Version hóa schema để pipeline nhận biết thay đổi tương thích và từ chối payload không hỗ trợ.

## 11. GitHub Actions: reusable workflow với inputs và secrets tường minh

Reusable workflow nên khai báo contract bằng `workflow_call`, định nghĩa type cho input và chỉ nhận secrets cần thiết. Ví dụ:

```yaml
# .github/workflows/deploy-reusable.yml
name: deploy-reusable

on:
  workflow_call:
    inputs:
      image_digest:
        required: true
        type: string
      target_environment:
        required: true
        type: string
    secrets:
      DEPLOY_OIDC_AUDIENCE:
        required: true

permissions:
  contents: read

jobs:
  deploy:
    environment: ${{ inputs.target_environment }}
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Validate target
        env:
          TARGET_ENV: ${{ inputs.target_environment }}
          IMAGE_DIGEST: ${{ inputs.image_digest }}
        run: |
          set -euo pipefail
          [[ "$TARGET_ENV" == "staging" || "$TARGET_ENV" == "production" ]]
          [[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
      - name: Verify and deploy
        env:
          IMAGE_DIGEST: ${{ inputs.image_digest }}
          OIDC_AUDIENCE: ${{ secrets.DEPLOY_OIDC_AUDIENCE }}
        run: /opt/deploy/bin/verify-and-deploy "$IMAGE_DIGEST" "$TARGET_ENV"
```

Caller:

```yaml
jobs:
  release-deploy:
    uses: acme/platform-workflows/.github/workflows/deploy-reusable.yml@<FULL_COMMIT_SHA>
    with:
      image_digest: ${{ needs.build.outputs.image_digest }}
      target_environment: staging
    secrets:
      DEPLOY_OIDC_AUDIENCE: ${{ secrets.STAGING_OIDC_AUDIENCE }}
```

Các SHA là placeholder cần thay bằng revision đã review. Ví dụ minh họa typed input và secret mapping rõ ràng; workflow thực tế phải kiểm tra target bằng allowlist quản trị, xác minh digest/provenance và chỉ cấp identity sau approval. Nếu cùng reusable workflow có thể deploy production, dùng environment protection và trust policy riêng. Không truyền `secrets: inherit` nếu chỉ cần một credential.

### Permissions của reusable workflow

Trong GitHub Actions, quyền `GITHUB_TOKEN` của reusable workflow không thể được nâng vượt quyền caller đã cấp; workflow được gọi có thể giảm quyền thêm. Tuy vậy, caller có thể cấp quyền rộng và secret mapping vẫn có thể mở đường truy cập. Vì vậy, khai báo `permissions` tối thiểu ở caller và job, tránh quyền mặc định rộng, và không coi giới hạn nâng quyền là lý do để chia sẻ secrets.

## 12. GitHub Actions: workflow_run và artifact handoff

`workflow_run` có thể chạy workflow sau khi một workflow khác hoàn tất. Workflow nhận có thể chạy trong context tin cậy hơn, do đó artifact từ workflow nguồn phải được coi là dữ liệu không tin cậy cho đến khi xác minh.

Trước khi dùng artifact:

- Xác minh workflow nguồn theo ID/path đã allowlist, không chỉ tên hiển thị.
- Kiểm tra repository ID, event, head repository, protected ref, head SHA và run ID.
- Kiểm tra conclusion là success và workflow revision thuộc allowlist.
- Tải artifact theo run ID cụ thể.
- Kiểm tra digest, provenance, schema và nguồn tạo.
- Không chạy script hoặc binary trong artifact từ workflow PR.
- Không dùng token của workflow nguồn; workflow nhận lấy identity mới với scope riêng.

Nếu artifact chứa manifest hoặc release metadata, parse như input không tin cậy. Verifier phải xác nhận image digest và release record từ nguồn tin cậy. Một workflow nguồn thành công không đồng nghĩa artifact an toàn.

## 13. GitLab CI: giới hạn variables và downstream pipeline

GitLab CI có nhiều loại biến: predefined, project/group variables, job variables, dotenv report và variables truyền khi trigger downstream. Một biến có thể được kế thừa hoặc override tùy cấu hình, trigger strategy và loại pipeline.

Nguyên tắc:

- Dùng `inherit:variables: false` khi job/downstream không cần kế thừa các biến mặc định từ upstream.
- Truyền biến cụ thể qua `trigger:variables` hoặc API payload có schema.
- Không forward toàn bộ pipeline variables nếu không có nhu cầu được phê duyệt.
- Không đặt secret trong dotenv report hoặc artifact.
- Kiểm tra protected/masked/hidden variable semantics theo ref và runner; masking không phải access control.
- Giới hạn `CI_JOB_TOKEN` bằng project/group allowlist và quyền tài nguyên cần thiết.
- Không để merge request pipeline ghi cache/artifact mà protected downstream tin cậy.
- Xác minh pipeline source, project ID, ref và commit SHA trước khi thực hiện tác động đặc quyền.

Ví dụ job trigger downstream với biến được chọn:

```yaml
trigger_release:
  stage: release
  inherit:
    variables: false
  variables:
    RELEASE_COMMIT: "$CI_COMMIT_SHA"
    RELEASE_PIPELINE_ID: "$CI_PIPELINE_ID"
    RELEASE_PROJECT_ID: "$CI_PROJECT_ID"
  trigger:
    project: platform/release-controller
    branch: main
    strategy: mirror
```

Đây là khung minh họa; `strategy: mirror` phụ thuộc phiên bản GitLab. Pipeline downstream vẫn phải xác minh project ID, source SHA, pipeline ID và nguồn gọi qua API/control plane; không tin chỉ các biến do caller truyền. Không truyền toàn bộ group/project variables. Nếu pipeline nhận cần credential deploy, cấp identity riêng từ secret manager/OIDC sau khi xác minh.

### Dotenv report không phải kênh secret

Dotenv report hữu ích để chuyển output như version hoặc digest, nhưng các biến trong đó có thể được tạo bởi script trong job. Không dùng dotenv để truyền secret hoặc role selector. Pipeline nhận phải xác minh nội dung với registry/provenance. Kiểm tra quy tắc precedence để tránh biến do dotenv ghi đè biến bảo mật do quản trị viên đặt.

## 14. Jenkins: truyền parameters rõ ràng

Trong Jenkins, downstream job thường được gọi bằng `build` step và danh sách parameters. Tránh truyền toàn bộ environment hoặc credential binding từ upstream.

Ví dụ:

```groovy
build job: 'release/verify-artifact',
  wait: true,
  parameters: [
    string(name: 'RELEASE_ID', value: releaseId),
    string(name: 'SOURCE_COMMIT', value: sourceCommit),
    string(name: 'IMAGE_DIGEST', value: imageDigest)
  ]
```

Job nhận cần xác minh `RELEASE_ID`, source commit và digest trong release registry. Không truyền token qua string parameter, không dùng `withCredentials` ở upstream để tạo biến rồi gửi xuống downstream, và không cho parameter chọn credential ID hoặc Jenkins folder tùy ý.

Credential nên được bind trong đúng stage của job nhận, sau khi kiểm tra release và approval. Giới hạn quyền `Job/Build`, `Job/Configure`, folder credential và shared library. Jenkins parameter có thể được cung cấp qua UI/API; luôn coi chúng là input không tin cậy cho tới khi được validate.

## 15. Downstream pipeline ở project hoặc tổ chức khác

Khi bàn giao qua ranh giới project/organization, contract cần rõ hơn vì quyền quản trị và trust root có thể khác nhau.

- Xác thực caller bằng identity/service principal riêng, không dùng token cá nhân của developer.
- Allowlist project/repository ID và workflow/service được phép gọi.
- Dùng audience/endpoint riêng cho receiver.
- Không tin `caller_name` hoặc project string do payload tự khai; xác minh token issuer/subject hoặc signed request.
- Ký payload hoặc dùng API có request authentication, timestamp và replay protection.
- Ràng buộc request với release ID, source SHA, artifact digest và target.
- Giới hạn quyền trigger: chỉ được tạo pipeline hoặc gửi release request, không tự động có quyền deploy.
- Ghi audit ở cả sender và receiver, có correlation ID chung.
- Xử lý retry/idempotency để một request lặp không tạo nhiều deployment.

Nếu receiver có quyền cao hơn sender, receiver phải thực hiện authorization độc lập. Không dùng shared secret chung cho mọi project nếu có thể dùng workload identity và policy theo caller.

## 16. Bảo vệ khỏi replay và confused deputy

Replay xảy ra khi một payload hợp lệ được gửi lại sau đó để lặp hành động. Confused deputy xảy ra khi một pipeline có quyền cao thực hiện hành động theo yêu cầu của caller không có quyền đó.

Biện pháp chống replay:

- Dùng request ID/nonce duy nhất và lưu trạng thái đã xử lý.
- Gắn timestamp/expiry và từ chối request quá hạn.
- Ràng buộc request với run ID, source SHA, artifact digest và environment.
- Dùng idempotency key cho thao tác deploy/promotion.
- Không chấp nhận lại approval cũ cho digest hoặc target khác.
- Ghi nhận và phát hiện cùng request ID được gửi nhiều lần.

Biện pháp chống confused deputy:

- Pipeline nhận xác minh caller và quyền của caller đối với resource được yêu cầu.
- Không cho caller chọn arbitrary account, role, cluster, namespace hoặc credential.
- Policy xác định target từ release record/approval, không từ input tự do.
- Tách identity trigger khỏi identity deploy.
- Kiểm tra resource scope ở hệ thống đích; không chỉ dựa vào validation trong CI.

Ví dụ: một pipeline test có thể được phép gọi release controller để yêu cầu staging deployment, nhưng không được gửi `target=production` rồi khiến controller dùng role production. Release controller phải xác minh caller, branch, release approval và policy trước khi cấp production identity.

## 17. Tham số nhạy cảm và metadata không được trộn lẫn

Giữ các lớp dữ liệu tách biệt:

| Lớp | Ví dụ | Kênh phù hợp |
|---|---|---|
| Public/non-sensitive metadata | Commit SHA, release ID, image digest | Typed parameters/output |
| Trusted control-plane context | Repository ID, run ID, workflow identity | CI event/token claims được xác minh |
| Artifact references | Registry URI, digest, attestation reference | Artifact registry/release manifest có integrity |
| Approval | Approver, environment, approved digest, timestamp | Environment protection/change management service |
| Secret | Token, key, password | Secret manager hoặc short-lived workload identity |
| Permission | Read/publish/deploy role | IAM/RBAC policy được quản trị độc lập |

Không serialize tất cả vào một JSON rồi ký bằng key có sẵn trong job không tin cậy. Chữ ký chỉ có giá trị nếu signer identity và nguồn dữ liệu được tin cậy. Một payload do PR tạo có thể tự khai `approved: true`; receiver phải tra approval trong hệ thống authority, không tin boolean trong payload.

## 18. Thay đổi contract và tương thích phiên bản

Khi thêm field, đổi type hoặc thay semantics, pipeline nhận có thể vô tình xử lý dữ liệu theo cách cũ nhưng với quyền mới.

Quy trình thay đổi:

1. Tăng contract version khi thay đổi không tương thích hoặc thêm field ảnh hưởng quyền/hành vi.
2. Ghi nguồn và mục đích của field mới.
3. Phân loại độ nhạy, kiểu, allowlist và authorization cần thiết.
4. Cập nhật sender và receiver có kiểm thử tương thích.
5. Không cho field lạ tự động được chấp nhận trong contract nghiêm ngặt.
6. Có giai đoạn chuyển tiếp với telemetry, nhưng không nới quyền mặc định.
7. Xóa field cũ và credential forwarding không còn cần.
8. Lưu version/schema digest trong audit record.

Không dùng một field `mode` hoặc `options` chứa JSON tự do để lén thêm quyền mới mà không thay contract. Schema version cần gắn với behavior và policy version, không chỉ tên file.

## 19. Kiểm thử handoff contract

Kiểm thử cần chứng minh pipeline nhận chỉ chấp nhận dữ liệu hợp lệ và không kế thừa quyền ngoài ý muốn.

| Tình huống | Kết quả mong đợi |
|---|---|
| Required field bị thiếu | Từ chối request |
| Input sai type/format/quá dài | Từ chối trước khi gọi tool hoặc API |
| Environment ngoài allowlist | Từ chối; không thử fallback sang production |
| Repository ID không được phép | Từ chối caller |
| Source SHA không khớp release record | Từ chối |
| Digest không khớp provenance subject | Từ chối artifact |
| Field lạ xuất hiện trong contract strict | Từ chối hoặc yêu cầu version mới |
| Input chứa shell metacharacter/newline | Không thể thay đổi command; validation từ chối |
| Path chứa traversal hoặc symlink escape | Từ chối |
| Caller gửi token trong parameter | Từ chối payload và không log giá trị |
| Downstream cố dùng token của upstream | Không có token hoặc bị audience/scope từ chối |
| OIDC audience/subject không đúng | Identity provider/verifier từ chối |
| Approval thuộc digest khác | Từ chối deploy |
| Request ID bị replay | Idempotency/replay protection ngăn tác động lặp |
| Child pipeline nhận biến không được allowlist | Biến không được forward hoặc bị reject |
| Artifact do PR tạo chứa script | Receiver không thực thi script |
| Sender có trigger permission nhưng không có deploy permission | Downstream authorization vẫn từ chối deploy |

### Kiểm thử quyền hiệu lực

Không chỉ đọc YAML. Chạy test trong sandbox để xác nhận job con không thể đọc secret cha, push registry, sửa production resource hoặc lấy cloud role ngoài policy. Kiểm tra cả token claims và resource authorization. Một biến không xuất hiện trong log không chứng minh secret không được kế thừa.

### Kiểm thử precedence và override

Với nền tảng có nhiều nguồn biến, test trường hợp cùng tên biến được đặt ở workflow, project, group, job, dotenv và trigger. Xác định precedence thực tế và bảo đảm biến nhạy cảm không thể bị override bằng giá trị do PR cung cấp.

## 20. Logging và audit cho pipeline handoff

Mỗi lần bàn giao cần có correlation ID để truy vết từ sender tới receiver.

Ghi nhận:

- Sender repository/project ID, workflow, job và run ID.
- Receiver project/service, workflow/job và invocation ID.
- Contract name/version/schema digest.
- Caller identity, issuer, subject, audience và authorization decision.
- Danh sách field đã nhận ở dạng không nhạy cảm; không ghi secret value.
- Source SHA, artifact digest, provenance reference và release ID.
- Target environment/resource được policy xác định.
- Permission/role được cấp, thời điểm cấp và thu hồi.
- Approval ID, approver và digest/target được duyệt.
- Request ID/idempotency key, timestamp, expiry và retry count.
- Validation errors, rejection reason và kết quả downstream.

Không ghi toàn bộ environment, token, secret, private key hoặc payload chứa dữ liệu nhạy cảm. Có thể log field name và validation result, nhưng redact giá trị nhạy cảm. Bảo vệ log khỏi sửa/xóa trái phép và liên kết với audit của hệ thống đích.

## 21. Xử lý khi phát hiện quyền hoặc tham số bị chuyển quá mức

Nếu phát hiện job con nhận credential hoặc quyền không cần thiết, xử lý như sự cố có khả năng lộ credential.

1. Dừng sender/receiver workflow và disable đường forwarding liên quan.
2. Thu hồi token, session, job credential hoặc role session có thể đã được sử dụng.
3. Xác định run, caller, receiver, artifact, parameters và resource đã bị tác động.
4. Kiểm tra audit log của CI, secret manager, cloud IAM, registry và deployment service.
5. Xác định có replay, confused deputy hoặc command injection xảy ra không.
6. Cô lập/hủy runner và workspace liên quan nếu có khả năng bị kiểm soát.
7. Sửa contract, thu hẹp permission, loại bỏ inheritance và thêm negative test.
8. Rotate credential và kiểm tra các tài nguyên có thể đã bị thay đổi.
9. Ghi incident timeline, owner và thời hạn khắc phục.

Không chỉ xóa biến khỏi YAML nếu token đã được cấp hoặc sử dụng. Thu hồi session/credential và kiểm tra quyền ở hệ thống đích.

## 22. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Forward toàn bộ environment | Lộ token, endpoint và biến ngoài nhu cầu | Allowlist field cụ thể |
| Dùng `secrets: inherit` rộng | Reusable workflow có thể đọc secret không cần thiết | Map secret từng cái hoặc dùng OIDC |
| Truyền cloud key qua parameter | Token xuất hiện trong log/output/artifact | Cấp workload identity ngắn hạn ở receiver |
| Tin `target=production` từ caller | Caller ít quyền có thể yêu cầu hành động đặc quyền | Allowlist và authorization độc lập |
| Dùng input trực tiếp trong shell | Command injection | Environment mapping, quote và validate |
| Tin output/dotenv như control-plane metadata | Code trong job có thể giả mạo giá trị | Xác minh với nguồn authority |
| Dùng branch name thay commit SHA | Reference có thể di chuyển | Ràng buộc immutable SHA và run ID |
| Tải artifact theo tên/latest | Có thể nhận artifact từ run khác | Tải theo run ID và xác minh digest/provenance |
| Kế thừa quyền upstream | Job con có quyền vượt nhu cầu | Identity riêng, permission explicit |
| Không chống replay | Request hợp lệ bị gửi lại gây deploy lặp | Nonce, expiry và idempotency key |
| Dùng chung trigger token nhiều project | Khó xác định caller và thu hồi phạm vi | Identity riêng theo caller/project |
| Cho phép field lạ | Schema drift thay đổi hành vi âm thầm | Version hóa và reject unknown fields |
| Approval là boolean trong payload | Caller có thể tự khai đã được duyệt | Tra approval từ hệ thống có thẩm quyền |

## 23. Checklist review handoff

- [ ] Có contract versioned cho mỗi ranh giới pipeline.
- [ ] Chỉ chuyển field cần thiết; không forward toàn bộ environment/variables/secrets.
- [ ] Mỗi field có type, format, length, source, sensitivity và validation rule.
- [ ] Repository/project, workflow, run ID, source SHA và artifact digest được xác minh.
- [ ] Environment, account, cluster, namespace và role lấy từ allowlist/policy quản trị.
- [ ] Input không được nối trực tiếp vào shell, SQL, URL hoặc path.
- [ ] Secret không nằm trong parameter, output, dotenv report hoặc artifact.
- [ ] Pipeline nhận lấy identity riêng qua OIDC/secret manager với scope và lifetime hẹp.
- [ ] Quyền của sender, trigger và receiver được tách biệt.
- [ ] Reusable workflow/downstream workflow được pin và caller được allowlist.
- [ ] Artifact được tải theo run ID, xác minh digest/provenance và không thực thi script không tin cậy.
- [ ] Approval gắn với release ID, digest, target và thời điểm.
- [ ] Có replay protection/idempotency cho request gây tác động.
- [ ] Contract version và field mới có review bảo mật.
- [ ] Negative tests kiểm tra secret inheritance, permission escalation, injection và artifact spoofing.
- [ ] Audit nối sender/receiver, identity, parameters, approval và deployment result.
- [ ] Có quy trình thu hồi credential và điều tra khi handoff vượt quyền.

## 24. Câu hỏi tự đánh giá

1. Pipeline sender đang chuyển những field nào và field nào thực sự cần cho receiver?
2. Pipeline nhận có thể kế thừa token, secret, biến môi trường hoặc quyền nào từ pipeline cha?
3. Ai có thể thay đổi parameter và ai xác minh nguồn của nó?
4. Input có thể chọn tùy ý production account, cluster, namespace hoặc deploy role không?
5. Artifact được nhận theo run ID và digest nào; provenance được xác minh ở đâu?
6. Secret có được cấp lại qua OIDC/secret manager hay bị chuyển dưới dạng parameter?
7. Reusable workflow có nhận toàn bộ secrets hoặc permission rộng không?
8. Request có thể bị replay hoặc khiến downstream trở thành confused deputy không?
9. Thay đổi contract có version, review và negative test không?
10. Audit có thể truy ngược một deployment tới sender, receiver, caller identity, source SHA, artifact digest và approval không?

Giới hạn tham số chuyển tiếp và quyền được kế thừa giúp mỗi pipeline chỉ nhận dữ liệu và authority cần cho công việc của nó. Khi contract được version hóa, input được validate theo nguồn tin cậy, artifact được xác minh theo digest và identity được cấp riêng ở phía nhận, pipeline handoff trở thành một ranh giới có thể kiểm soát thay vì một đường truyền quyền ngầm định.
