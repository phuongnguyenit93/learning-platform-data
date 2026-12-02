# Pipeline permission: Thiết kế quyền an toàn cho pipeline CI/CD

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao pipeline CI/CD là một **principal có đặc quyền**, có thể đọc source, lấy secrets, tạo artifact và thay đổi môi trường production.
2. Mô hình hóa quyền pipeline theo **subject, action, resource, context**, tách danh tính của người kích hoạt, workflow, runner và workload.
3. Thiết kế quyền tối thiểu theo stage, job, repository, branch, artifact và environment; áp dụng approval và separation of duties cho thao tác nhạy cảm.
4. Bảo vệ pipeline trước pull request không tin cậy, secret exfiltration, runner dùng chung, token dài hạn và artifact bị thay thế.
5. Kiểm thử quyền pipeline, xác minh danh tính OIDC, provenance artifact, deploy gate và audit trail.

## 1. Vì sao pipeline cần được phân quyền?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, authentication xác minh danh tính; authorization quyết định một chủ thể (`subject`) có thể thực hiện hành động (`action`) trên tài nguyên (`resource`) trong ngữ cảnh (`context`) nào. Nguyên tắc này áp dụng cho **máy móc và workload**, không chỉ người dùng.

Pipeline CI/CD có thể thực hiện nhiều hành động có tác động lớn:

- Đọc mã nguồn, lịch sử commit, package registry và cấu hình build.
- Lấy secret, ký artifact, tạo container image và phát hành package.
- Thay đổi hạ tầng, chạy migration, cập nhật deployment hoặc khởi động lại dịch vụ.
- Gán quyền cho service account, thay policy, cập nhật cấu hình môi trường.
- Gọi hệ thống cloud, Kubernetes, database, artifact registry và hệ thống bên thứ ba.

Nếu pipeline có một credential toàn quyền, mọi workflow, branch, dependency hoặc người có thể sửa pipeline definition đều có thể trở thành đường dẫn tới quyền đó. Vì vậy, pipeline cần được coi là **principal có danh tính và phạm vi quyền riêng**, có thể bị cấp, giới hạn, thu hồi và kiểm toán.

**Ví dụ:** một pull request chỉ thay README được chạy test. Nếu job test có sẵn secret production và quyền deploy, một thay đổi không đáng kể về nội dung vẫn có thể khiến pipeline làm lộ secret hoặc gọi API production. Lỗi nằm ở việc cấp quyền rộng cho ngữ cảnh không đáng tin.

| Thành phần | Câu hỏi authorization |
|---|---|
| Người kích hoạt | Ai được phép chạy workflow, approve hoặc rerun job? |
| Workflow/job | Workflow nào được quyền đọc secret, ký artifact hoặc deploy? |
| Runner | Máy chạy job được truy cập network, filesystem, Docker socket và credential nào? |
| Source revision | Branch/tag/commit nào được tin cậy cho hành động nhạy cảm? |
| Artifact | Artifact nào được phép promote, ký và triển khai? |
| Environment | Job nào được phép thay đổi staging, production hoặc database? |
| Cloud/service identity | Workload được phép assume role hoặc lấy token cho resource nào? |
| Approval | Ai có thẩm quyền phê duyệt, và có độc lập với người tạo thay đổi không? |

**Pipeline permission** không phải một cờ bật/tắt duy nhất. Đó là tập chính sách ràng buộc danh tính, hành động, tài nguyên, nguồn code, thời điểm, môi trường và bằng chứng.

## 2. Mô hình hóa subject, action, resource, context trong CI/CD

Một quyết định pipeline có thể biểu diễn như sau:

```text
Subject:
  workflow identity + job identity + triggering actor
  repository/project + runner/workload identity

Action:
  source.read, package.publish, artifact.sign
  secret.read, cloud.assume-role, environment.deploy
  database.migrate, policy.change

Resource:
  repository, branch, package, artifact digest
  secret name, cloud account/role, cluster, namespace
  environment, database, production service

Context:
  event type, source branch/tag, commit SHA
  workflow revision, approval state, environment
  runner trust level, artifact provenance, time/risk signals
```

Không nên dùng mỗi `repository=trusted` để cấp quyền production. Cùng một repository có thể có pull request từ fork, branch chưa bảo vệ, workflow do người không đủ thẩm quyền sửa, hoặc dependency bị chiếm quyền. Context phải phân biệt được **nguồn sự kiện và revision thực thi**.

### Danh tính pipeline không đồng nhất với người kích hoạt

Một pipeline có thể có nhiều danh tính:

- **Triggering actor:** người hoặc hệ thống khởi chạy workflow.
- **Workflow identity:** workflow definition và revision đang chạy.
- **Job identity:** quyền được cấp cho từng job.
- **Runner identity:** máy/agent thực thi, quyền truy cập host và network.
- **Workload identity:** danh tính dùng khi gọi cloud, cluster, registry hoặc service.

Người kích hoạt là admin không có nghĩa mọi job của họ nên nhận toàn quyền. Ngược lại, job deploy dùng workload identity có thể được phép triển khai artifact đã ký dù người khởi chạy không có credential cloud trực tiếp, nếu chính sách xác định rõ approval và nguồn artifact.

```mermaid
flowchart TD
  A["Actor / trigger event"] --> B["Workflow revision"]
  B --> C["Job identity + scoped permissions"]
  C --> D["Isolated runner"]
  D --> E["Build / test / package"]
  E --> F["Immutable artifact + provenance"]
  F --> G["Deployment gate / approval"]
  G --> H["Short-lived workload identity"]
  H --> I["Target environment / cluster"]
  J["Policy + branch + event + approval context"] --> C
  J --> G
  J --> H
  C --> K["Audit and token issuance logs"]
  H --> K
```

Sơ đồ cho thấy quyền cần được đánh giá tại **nhiều ranh giới**: lúc khởi chạy job, lúc lấy secret, lúc tạo artifact và lúc deploy. Chỉ bảo vệ bước deploy cuối cùng không ngăn được secret bị đánh cắp ở bước build.

## 3. Quyền tối thiểu theo stage và job

Không cấp một credential lớn cho toàn pipeline nếu các job có nhiệm vụ khác nhau. Tách build, test, publish, sign và deploy để mỗi job chỉ nhận quyền cần thiết trong khoảng thời gian cần thiết.

| Stage/job | Quyền có thể cần | Quyền thường không cần |
|---|---|---|
| Lint / unit test | Đọc source, đọc dependency cache phù hợp | Secret production, quyền deploy |
| Integration test | Đọc source, truy cập test service và test data | Cloud admin, database production |
| Build image | Đọc source/dependency, ghi artifact vào namespace build | Ghi package production hoặc đổi policy |
| Publish package | Ghi đúng package/repository, dùng credential ngắn hạn | Đọc secrets của môi trường production |
| Sign / attest | Ký artifact cụ thể bằng signing identity được kiểm soát | Quyền sửa source hoặc ghi tùy ý vào production |
| Deploy staging | Đọc artifact đã xác minh, deploy staging | Deploy production, đổi IAM |
| Deploy production | Promote artifact digest được duyệt, quyền deploy đúng environment | Build lại source tùy ý, đọc mọi secret |
| Database migration | Chạy migration đã review trên DB mục tiêu | Tài khoản DBA toàn quyền dùng chung cho mọi job |

### Tách quyền theo từng job

Một workflow thường có nhiều job chạy độc lập hoặc song song. Nếu quyền được khai báo ở phạm vi workflow, một job test có thể vô tình kế thừa quyền ghi package hoặc lấy OIDC token của job deploy. Ưu tiên:

1. Đặt mặc định quyền **read-only hoặc không có quyền ghi**.
2. Chỉ cấp quyền bổ sung ở job thực sự cần.
3. Chỉ bật quyền phát hành token OIDC trong job cần assume workload identity.
4. Không truyền secret qua output, artifact, cache hoặc log của job ít tin cậy.
5. Không dùng chung runner/credential giữa job xử lý code không tin cậy và job có quyền production.

Ví dụ cấu hình minh họa theo cú pháp workflow của GitHub Actions:

```yaml
name: build-and-deploy

on:
  pull_request:
  push:
    branches: [main]

# Default permissions are deliberately narrow.
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm test

  deploy-production:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [test]
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/deploy-by-verified-digest.sh
```

Đây là ví dụ để minh họa **phân quyền theo job**, không phải workflow production hoàn chỉnh. Job deploy còn phải xác minh artifact digest/provenance, thiết lập environment protection/approval và dùng trust policy OIDC ràng buộc đúng repository, workflow, ref và environment. Việc cấp `id-token: write` chỉ cho phép job yêu cầu OIDC token; **không tự động** quyết định job được quyền vào cloud nào. Cloud IAM phải kiểm issuer, audience và claims phù hợp.

### Quyền ghi source và quyền deploy là hai quyền khác nhau

Người có quyền merge code không nhất thiết được phép deploy production. Người có quyền approve deployment cũng không nên tự sửa artifact đã được build. Tách:

- `source.merge`: thay đổi mã nguồn vào branch được bảo vệ.
- `pipeline.run`: khởi chạy pipeline trong phạm vi cho phép.
- `artifact.publish`: ghi artifact vào registry.
- `artifact.sign`: ký artifact đã kiểm.
- `deployment.approve`: phê duyệt thay đổi cho environment.
- `environment.deploy`: thực thi deploy artifact được chấp nhận.

Sự phân tách này giúp hạn chế một tài khoản bị chiếm quyền có thể vừa sửa code, vừa phê duyệt, vừa triển khai và xóa bằng chứng.

## 4. Pull request và source không tin cậy

Một trong những rủi ro lớn nhất của CI/CD là **chạy code do người ngoài hoặc nhánh chưa được tin cậy kiểm soát trong một job có secret/quyền ghi**. Test runner thường thực thi script trong repository: package lifecycle script, Makefile, test hook, build plugin và compiler extension đều có thể chạy mã tùy ý.

### Những nguồn sự kiện cần phân biệt

| Event/source | Mức tin cậy điển hình | Điều cần kiểm soát |
|---|---|---|
| Pull request từ fork | Không tin cậy | Không cấp secret nhạy cảm hoặc token ghi; runner cô lập |
| Pull request từ contributor trong repo | Vẫn cần xem xét | Quyền contributor không đồng nghĩa quyền deploy/secret |
| Push vào branch chưa bảo vệ | Có thể bị thay đổi bởi nhiều người | Không cấp quyền production |
| Push vào protected branch | Tin cậy có điều kiện | Branch protection, review, status checks, workflow change review |
| Tag/release | Chỉ tin khi được bảo vệ | Xác minh người tạo tag, commit đích và artifact |
| Scheduled/manual dispatch | Phụ thuộc cấu hình và người gọi | Kiểm tra actor, ref, input, environment và quyền |
| Rerun job | Có thể chạy lại với ngữ cảnh khác | Không mặc định rerun an toàn; kiểm lại quyền và artifact |

**Fork pull request** có thể chứa thay đổi vào test, dependency, build script hoặc workflow. Nếu runner nhận secret production hoặc token ghi package, mã đó có thể tìm cách gửi thông tin ra ngoài. Bởi vậy, job xử lý source không tin cậy cần **không có secret đặc quyền**, token chỉ đọc nếu thực sự cần, runner ephemeral và network được giới hạn phù hợp.

### Không biến workflow có quyền cao thành nơi chạy code của pull request

Một anti-pattern nguy hiểm là dùng trigger chạy với quyền của base repository để lấy metadata pull request, sau đó checkout và chạy code từ fork trong cùng workflow/job có secret. Một số nền tảng có event dạng `pull_request_target` hoặc trigger tương tự cho phép workflow chạy theo ngữ cảnh repository đích; nếu sau đó checkout commit không tin cậy và thực thi script, ranh giới quyền bị phá vỡ.

Quy tắc review:

- Không checkout rồi chạy code của PR/fork trong job có secret hoặc token ghi.
- Không dùng artifact do PR không tin cậy tạo ra như script triển khai; artifact cần được xác minh nguồn và provenance.
- Nếu cần workflow privileged để gắn nhãn hoặc bình luận, giữ nó ở bước xử lý metadata **không thực thi code của PR**.
- Kiểm soát expression/input có thể bị attacker thao túng; tránh đưa trực tiếp dữ liệu event vào shell command.
- Rà soát quyền workflow khi PR sửa chính file pipeline, action/plugin, script build hoặc dependency manifest.

Ví dụ mô hình tách luồng:

```mermaid
flowchart TD
  A["Pull request từ fork"] --> B["Untrusted test job"]
  B --> C["Ephemeral runner, no production secrets"]
  C --> D["Read-only source / isolated test"]
  D --> E["Test result + metadata"]
  F["Protected branch merge"] --> G["Trusted build workflow"]
  G --> H["Build immutable artifact"]
  H --> I["Sign / provenance"]
  I --> J["Protected production environment"]
  J --> K["Approval + short-lived deploy identity"]
```

Tách job không tự tạo isolation nếu chúng dùng chung filesystem, cache có thể ghi, Docker daemon, runner host hoặc credential. Phải kiểm tra **ranh giới vật lý/logical của runner** và kênh truyền artifact giữa hai luồng.

## 5. Quản lý secrets và workload identity

### 5.1. Secret chỉ xuất hiện ở job cần thiết

Secret có thể là cloud access key, package token, signing key, database password, webhook secret hoặc credential của hệ thống deploy. Cần:

- Chia secret theo repository, environment, job hoặc workload scope; tránh một secret dùng cho mọi môi trường.
- Chỉ cấp sau khi điều kiện event/ref/approval đã thỏa.
- Mask log là lớp giảm rò rỉ, **không phải** biện pháp ngăn code độc hại đọc secret.
- Không ghi secret vào artifact, cache, command line, test snapshot, exception message hoặc output.
- Giới hạn quyền của credential ở phía hệ thống đích; nếu token bị lộ, phạm vi thiệt hại vẫn nhỏ.
- Xoay vòng và thu hồi khi runner, workflow, dependency hoặc người có quyền bị xâm phạm.

Một job không cần secret thì không được nhận secret “cho tiện”. Nếu test cần gọi dịch vụ bên ngoài, dùng credential riêng có dữ liệu test, scope nhỏ và thời hạn phù hợp.

### 5.2. Ưu tiên workload identity và token ngắn hạn

Thay vì lưu access key cloud dài hạn trong CI secret store, có thể dùng **federated workload identity** (ví dụ OIDC): job xin token có issuer/audience/claims, cloud identity provider xác minh rồi cấp credential ngắn hạn cho role phù hợp.

Trust policy nên ràng buộc các claim cần thiết, chẳng hạn:

- Issuer đúng của nền tảng CI.
- Audience đúng dịch vụ đích.
- Repository/project và tổ chức đã đăng ký.
- Workflow identity hoặc reusable workflow được phê duyệt.
- Protected branch/tag/ref phù hợp.
- Environment production và trạng thái approval nếu nền tảng cung cấp claim đáng tin cậy.
- Thời hạn credential, role và quyền trên resource cụ thể.

**Không chỉ kiểm repository name.** Nếu mọi branch hoặc mọi workflow trong repo đều được assume role production, một pull request có thể sửa pipeline để xin token. Phải giới hạn claim tới workflow/ref/environment tin cậy, đồng thời bảo vệ khả năng thay đổi chính workflow đó.

Ví dụ trust condition minh họa, không phải cú pháp cấu hình của một cloud vendor:

```yaml
trusted_workload:
  issuer: "https://ci.example.invalid"
  audience: "cloud-deploy"
  repository: "acme/billing-service"
  workflow: ".ci/deploy-production.yml"
  ref: "refs/heads/main"
  environment: "production"
  required_approval: true
credential:
  lifetime: "short"
  role: "billing-production-deployer"
  allowed_actions:
    - "deployment.update"
  allowed_resources:
    - "cluster/billing-prod/namespace/billing"
```

Các claim `workflow`, `environment` và `required_approval` chỉ dùng được nếu nhà cung cấp CI phát hành chúng theo cách đáng tin cậy và identity provider thực sự kiểm tra. Một field do workflow tự khai trong JSON **không phải claim đáng tin**. Cần kiểm tra tài liệu và cấu hình của nền tảng đang dùng.

### 5.3. Signing key và secret có giá trị cao

Signing key có thể cho phép phát hành artifact được downstream tin cậy. Không đưa private key dài hạn vào mọi job build. Lựa chọn tốt hơn có thể là signing service/HSM hoặc workload identity được phép ký **artifact digest cụ thể** sau khi provenance và approval hợp lệ.

Phân biệt:

- **Build permission:** tạo binary/image.
- **Publish permission:** ghi artifact vào repository/namespace xác định.
- **Sign permission:** ký digest đã được kiểm chứng.
- **Promote permission:** đánh dấu artifact được phép dùng ở môi trường tiếp theo.

Một job build bị compromise không nên tự có đủ quyền ký và deploy production. Nếu signing key bị lộ, cần thu hồi/rotate, xác định artifact đã ký trong khoảng thời gian ảnh hưởng và đánh giá lại trust.

## 6. Runner isolation và quyền trên máy thực thi

Runner không chỉ là CPU chạy lệnh. Nó có thể truy cập filesystem, process, network, cache, container daemon, metadata service và credential của host. Một runner dùng chung giữa job untrusted và job privileged tạo đường **chiếm quyền ngang qua môi trường thực thi**.

### Yêu cầu isolation

1. Dùng runner ephemeral hoặc workspace sạch cho job nhạy cảm; hủy môi trường sau khi chạy.
2. Tách pool runner theo mức tin cậy: untrusted PR, trusted build, signing và production deploy.
3. Không để job không tin cậy truy cập Docker socket/host mount, credential manager hoặc metadata endpoint có quyền cao.
4. Giới hạn outbound network của runner theo dependency và service cần thiết; không mặc định cho phép gửi dữ liệu tùy ý.
5. Cách ly cache, workspace, artifact và toolchain giữa tenant/repository/job có mức tin cậy khác nhau.
6. Cập nhật runner image, action/plugin và dependency; pin version/commit khi phù hợp.
7. Hạn chế quyền OS, filesystem và container; không chạy mọi job bằng root hoặc administrator nếu không cần.
8. Theo dõi runner registration, labels, group access, image version và quyền quản trị runner.

### Rủi ro cache và workspace dùng chung

Cache có thể chứa dependency, file build hoặc dữ liệu nhạy cảm. Nếu job untrusted có thể ghi cache key được job privileged sử dụng sau đó, attacker có thể **đầu độc cache** để chạy mã trong job có quyền cao. Runner reuse cũng có thể để lại token hoặc file credential.

Biện pháp:

- Namespace cache theo repository/trust level và kiểm soát quyền ghi/đọc.
- Không để untrusted PR ghi vào cache được trusted deployment sử dụng mà không có integrity verification.
- Không lưu secrets, token hoặc file cấu hình production trong cache.
- Xóa workspace và ephemeral credential sau job; không tin trạng thái runner cũ.
- Xác minh digest/nguồn dependency và artifact thay vì chỉ tin cache hit.

### Runner là một principal cần được quản lý

Quyền của runner có thể khác quyền của workflow. Ví dụ một runner self-hosted nằm trong network production có thể truy cập database dù job token không có quyền cloud IAM. Review phải xét cả **network reachability và host privilege**, không chỉ danh sách permission trong file workflow.

## 7. Quyền phát hành artifact và supply chain

Pipeline permission không dừng ở việc build thành công. Một artifact bị thay thế giữa build và deploy có thể đưa mã không được review vào production dù deployment identity rất hạn chế.

### Build once, promote by digest

Nên xây artifact một lần từ revision được chấp nhận, tạo digest bất biến, ghi provenance/attestation, rồi promote **cùng artifact đó** qua staging và production. Tránh build lại từ cùng branch cho mỗi môi trường vì dependency, timestamp, runner image hoặc source state có thể khác.

Artifact cần gắn thông tin có thể xác minh:

- Repository/project và commit SHA nguồn.
- Workflow identity, workflow revision và builder/runner image.
- Dependency/build inputs quan trọng.
- Artifact digest và thời điểm tạo.
- Provenance/attestation hoặc chữ ký theo yêu cầu hệ thống.
- Kết quả kiểm tra và approval liên quan.

### Quyền trên artifact registry

| Action | Quyền cần kiểm soát |
|---|---|
| `artifact.read` | Đọc artifact thuộc project/namespace được cấp |
| `artifact.write` | Publish artifact vào namespace build cụ thể |
| `artifact.overwrite` | Thường nên cấm hoặc kiểm soát chặt; ưu tiên version/digest bất biến |
| `artifact.delete` | Chỉ role vận hành được duyệt; audit và retention |
| `artifact.sign` | Chỉ signer identity được kiểm soát |
| `artifact.promote` | Promote digest đã xác minh sang environment tiếp theo |
| `artifact.deploy` | Chỉ deploy artifact được policy/environment chấp nhận |

Không để một job untrusted ghi artifact cùng tên/tag mà deployment job tin cậy lấy theo tag mutable. Dùng digest và xác minh nguồn; tên tag như `latest` không đủ chứng minh artifact không bị thay thế.

### Kiểm tra provenance trước deploy

Deployment gate nên xác minh tối thiểu:

1. Digest artifact trùng với artifact đã qua kiểm thử/approval.
2. Provenance chỉ ra builder/workflow được tin cậy và commit nguồn được phép.
3. Artifact không đến từ PR/fork hoặc runner không đạt trust level.
4. Chữ ký/attestation hợp lệ và không bị thu hồi theo policy.
5. Environment, service, tenant/scope và deployment request khớp approval.

Nếu không thể xác minh provenance, **không tự động coi artifact là tin cậy vì nó nằm trong registry nội bộ**.

## 8. Approval và bảo vệ environment

Production là resource có giá trị cao. Quyền deploy cần được đánh giá theo **ai yêu cầu**, **artifact nào**, **thay đổi gì**, **environment nào**, **ai phê duyệt** và **các kiểm tra bắt buộc đã đạt chưa**.

### Environment protection

Một deployment gate có thể yêu cầu:

- Chỉ protected branch/tag và workflow được duyệt mới được deploy.
- Required reviewers độc lập với người tạo thay đổi hoặc người kích hoạt, theo quy tắc separation of duties.
- Không cho actor tự approve deployment của chính họ nếu policy yêu cầu độc lập.
- Status checks, security scan, artifact signature/provenance và test bắt buộc đã đạt.
- Thời gian chờ hoặc change window nếu hệ thống có quy định.
- Scope rõ theo environment, cluster, namespace, account, service và loại hành động.
- Approval có thời hạn; nếu artifact digest hoặc nội dung deployment đổi thì approval cũ không còn áp dụng.

Approval không phải một Boolean chung gắn mãi với branch. Nó nên gắn với **deployment intent cụ thể**: artifact digest, target, change ID, policy revision và approver. Nếu sau phê duyệt artifact bị thay, phải yêu cầu xác minh/phê duyệt lại theo policy.

### Separation of duties

Với thao tác nhạy cảm, cân nhắc tách các vai trò:

| Vai trò | Có thể làm | Không nên tự quyết định |
|---|---|---|
| Contributor | Tạo pull request, sửa code trong phạm vi | Tự phê duyệt và deploy production |
| Reviewer | Review thay đổi và policy | Tự cấp credential cloud ngoài scope |
| Release manager | Chọn artifact đã kiểm và tạo deployment request | Sửa artifact sau khi đã approve |
| Production approver | Duyệt deployment theo bằng chứng | Sửa source rồi tự duyệt cùng thay đổi |
| Deploy workload | Thực thi deployment đã được gate cho phép | Tự thay policy hoặc mở rộng IAM |
| Security/IAM administrator | Quản lý trust policy, runner group và quyền | Sử dụng quyền quản trị cho build/test thông thường |

Không phải mọi tổ chức cần đúng sáu vai trò riêng. Điều cần giữ là **không một danh tính hoặc một job đơn lẻ có thể âm thầm sửa code, tạo artifact, tự phê duyệt và triển khai quyền cao** khi chính sách yêu cầu kiểm soát độc lập.

### Quyền trên environment là quyền trên resource

Một workflow có thể được phép deploy staging nhưng không được deploy production. Cùng một cloud account vẫn có thể tách role/namespace; cùng cluster có thể tách namespace và resource scope. Tránh role `deployer` toàn account nếu job chỉ cập nhật một service.

Ví dụ scope:

```text
Subject: billing-production-deploy job
Action: deployment.update
Resource: cluster/prod/namespace/billing
Context:
  branch = protected main
  artifact digest = verified
  environment = production
  approval = current and valid
  workflow revision = approved
```

Quyết định ALLOW chỉ phù hợp khi mọi điều kiện bắt buộc thỏa. Một job staging không được dùng lại token production chỉ vì cùng workflow.

## 9. Database migration và thao tác hạ tầng đặc quyền

Migration thường có quyền ghi/xóa schema và dữ liệu. Không nên cấp credential DBA toàn quyền cho mọi job test hoặc deploy.

Thiết kế nên tách:

- **Migration authoring:** đề xuất file migration, không có quyền chạy production.
- **Migration validation:** chạy trên database test/staging với dữ liệu giả lập.
- **Production migration approval:** review thay đổi, backup/rollback strategy, lock impact và maintenance window nếu cần.
- **Migration execution identity:** credential ngắn hạn, chỉ schema/database cần thiết và chỉ trong thời gian chạy.
- **Post-migration verification:** kiểm schema/version, dữ liệu và trạng thái ứng dụng; ghi audit.

### Migration không phải lúc nào cũng rollback được

Một migration có thể xóa cột hoặc chuyển đổi dữ liệu không thể đảo ngược đơn giản. Vì vậy, quyền thực thi và quy trình approval phải gắn với **loại thay đổi và tác động**. Với thay đổi phá hủy, cần kế hoạch backup/restore, kiểm tra tương thích ứng dụng và người duyệt độc lập theo chính sách.

### Infrastructure as Code

Pipeline chạy Terraform/Ansible/Helm hoặc công cụ tương tự có thể thay IAM, network policy, secret, cluster role và storage access. Review cần:

- Tách quyền plan và apply khi cần.
- Giới hạn cloud role theo account/project/environment.
- Review diff và policy change trước khi apply.
- Không để workflow từ PR không tin cậy nhận quyền apply.
- Lưu state backend với access control và locking; không đưa state chứa secret vào artifact công khai.
- Kiểm soát quyền xóa, thay đổi IAM và cấp credential riêng biệt.

Một job có quyền deploy application không mặc nhiên cần quyền sửa IAM hoặc security group. Nếu pipeline phải thay đổi IAM, đó là action đặc quyền riêng với approval và audit phù hợp.

## 10. Quyền thay đổi chính pipeline

Pipeline definition là **một phần của cơ chế bảo mật**. Người có thể sửa workflow, reusable workflow, action pin, runner configuration hoặc script deploy có thể thay đổi cách secret và token được sử dụng.

Review quyền đối với:

- File workflow và reusable workflow.
- Script build/deploy, Dockerfile, Makefile, package lifecycle scripts.
- Action/plugin dependency và version pin.
- Branch protection, required checks, environment reviewers.
- Runner group, labels, image và network policy.
- Secret/variable scope, OIDC trust policy, cloud IAM role.
- Artifact signing configuration, provenance policy và deployment gate.

### Pipeline change là security-sensitive change

Một thay đổi thêm `permissions: write-all`, thêm `id-token: write`, đổi trigger sang event có quyền cao hoặc bỏ approval gate cần được review như một thay đổi authorization. Nên yêu cầu:

1. Code owner hoặc reviewer có thẩm quyền xem thay đổi workflow.
2. Test policy lint phát hiện quyền rộng hơn baseline.
3. Diff hiển thị thay đổi permissions, secret references, runner, trigger và environment.
4. Không cho job tự sửa policy/branch protection để bỏ qua gate đang bảo vệ nó.
5. Có audit cho việc thay đổi trust policy, runner group và environment protection.

### Reusable workflow và action bên thứ ba

Một workflow tái sử dụng có thể chạy với quyền được caller truyền hoặc quyền mà nền tảng cho phép. Không tin một workflow chỉ vì tên repository quen thuộc; pin phiên bản/commit, review source và hiểu **quyền token thực tế trong callee**.

Action bên thứ ba có thể đọc environment variables, filesystem và token mà job cung cấp. Chỉ dùng action tin cậy, pin immutable reference khi phù hợp, cấp quyền nhỏ nhất và không để action không cần thiết chạy trong job chứa secret/signing credential.

## 11. Các lỗi pipeline permission thường gặp

| Lỗi | Tác động | Hướng phòng vệ |
|---|---|---|
| Một token toàn quyền dùng chung mọi job | Lộ token ở test có thể chiếm production | Token riêng, scope theo job/action/resource |
| Fork PR nhận production secrets | Code không tin cậy có thể exfiltrate secret | Tách untrusted job, không cấp secret |
| Dùng workflow privileged rồi chạy code PR | PR có thể thực thi dưới quyền base repo | Không checkout/execute PR code trong privileged context |
| OIDC trust chỉ kiểm repository | Branch/workflow bất kỳ có thể assume production role | Ràng buộc issuer, audience, workflow, ref, environment |
| Long-lived cloud key lưu trong secret store | Credential có thể tồn tại sau khi pipeline kết thúc | Workload identity, token ngắn hạn, revoke/rotate |
| Runner self-hosted dùng chung | Job untrusted có thể đọc workspace/credential của job khác | Ephemeral runner, pool theo trust level, cleanup |
| Cache dùng chung giữa untrusted/trusted job | Cache poisoning chạy mã trong job privileged | Namespace, integrity check, quyền ghi/đọc tách biệt |
| Build lại artifact ở mỗi môi trường | Artifact production có thể khác artifact đã test | Build once, promote theo digest |
| Deploy bằng tag mutable | Tag có thể bị thay sau approval | Verify digest, immutable registry |
| Người tạo thay đổi tự approve và deploy | Không có kiểm soát độc lập | Separation of duties và environment gate |
| Pipeline được sửa để bỏ permission gate | Bảo vệ có thể bị chính workflow vô hiệu hóa | Code owner, protected config, audit và policy lint |
| Worker/migration dùng cloud admin | Lỗi job có thể tác động toàn account | Role riêng theo resource, action và thời hạn |
| Secret được mask nhưng vẫn đưa vào process không tin cậy | Mask log không ngăn exfiltration | Không cấp secret cho job đó; isolate runner |
| Rerun dùng lại approval hoặc token cũ | Context thay đổi nhưng quyền không được đánh giá lại | Approval gắn digest/context; cấp token mới, ngắn hạn |
| Audit chỉ ghi “pipeline success” | Không truy được ai/identity nào thay đổi resource | Ghi actor, workflow, job, artifact, target, decision và request ID |

## 12. Ví dụ phân quyền OIDC và deploy theo môi trường

Giả sử một dịch vụ billing có ba môi trường:

| Environment | Nguồn deploy được chấp nhận | Identity | Quyền |
|---|---|---|---|
| Development | Branch phát triển được phép | Dev deploy role | Deploy namespace dev, đọc test secret |
| Staging | Protected branch hoặc release candidate đã kiểm | Staging workload role | Deploy staging, đọc staging config |
| Production | Artifact digest có provenance, protected release và approval | Production deploy role | Cập nhật đúng service/namespace production |

Một trust policy tốt không chỉ hỏi “workflow thuộc repository nào?” mà còn kiểm **workflow/ref/environment** và điều kiện approval theo claim đáng tin. Nếu nền tảng không phát claim approval, phải áp dụng approval gate ở control plane CI/CD hoặc deployment controller và bảo đảm chỉ artifact/request đã duyệt được đi tiếp.

### Luồng quyết định mẫu

```mermaid
sequenceDiagram
  participant CI as CI job
  participant IDP as OIDC identity provider
  participant IAM as Cloud IAM
  participant Gate as Deployment gate
  participant Prod as Production environment
  CI->>Gate: Request deploy artifact digest
  Gate->>Gate: Verify provenance + checks + approval
  Gate-->>CI: Approved deployment intent
  CI->>IDP: Request short-lived workload token
  IDP-->>CI: Signed identity token with trusted claims
  CI->>IAM: Exchange token / assume scoped role
  IAM->>IAM: Verify issuer, audience, ref, workflow, environment
  IAM-->>CI: Short-lived scoped credential
  CI->>Prod: Deploy approved digest
  Prod-->>CI: Result + deployment ID
```

Sơ đồ thể hiện luồng khái niệm. Trong một triển khai cụ thể, cloud IAM có thể xác minh OIDC token trực tiếp, hoặc deployment controller thực hiện việc đổi token. Cần kiểm chứng đúng trust chain thực tế và không để client tự khai các claim mà identity provider phải xác nhận.

### Điều kiện kiểm tra trước khi cấp credential

| Điều kiện | Câu hỏi |
|---|---|
| Issuer | Token có được phát bởi CI provider đã tin cậy? |
| Audience | Token được phát cho đúng cloud/service, không dùng nhầm audience? |
| Subject/workflow | Repository, workflow identity và revision có đúng allowlist? |
| Ref | Branch/tag có được bảo vệ và đúng release source? |
| Environment | Target production có protected environment và approval hiện hành? |
| Artifact | Digest và provenance có khớp artifact đã kiểm? |
| Scope | IAM role chỉ có quyền cần cho deployment target? |
| Lifetime | Credential có thời hạn ngắn và không được tái sử dụng ngoài job? |

Nếu bất kỳ điều kiện bắt buộc nào không thỏa hoặc không thể xác minh, không cấp credential deploy. Việc từ chối cần reason code để điều tra mà không lộ claim nhạy cảm cho người không có quyền.

## 13. Audit và quan sát quyền pipeline

Khi pipeline thay đổi tài nguyên, cần truy được **ai khởi chạy, workflow/job nào chạy, identity nào được cấp, artifact nào được triển khai, resource nào bị thay đổi và approval nào cho phép**.

Một audit record hữu ích có thể chứa:

| Nhóm | Trường nên ghi |
|---|---|
| Trigger | Actor ID, event type, repository/project, source ref, commit SHA |
| Workflow | Workflow ID/path, workflow revision, run ID, job ID |
| Runner | Runner ID/group/image version, trust pool, ephemeral/persistent |
| Identity | Workload identity subject, role/permission set, audience, token issuance ID |
| Authorization | Action, resource/environment, decision, reason code, policy version |
| Artifact | Digest, provenance/attestation reference, registry location |
| Approval | Approver ID, approval time, deployment/change ID, digest được duyệt |
| Enforcement | Deploy target, result, deployment ID, side effect, thời điểm |

**Không ghi raw secret, private key, access token, OIDC token hoặc session cookie.** Token issuance log có thể lưu token ID/fingerprint phù hợp và claims đã được xử lý, không lưu bearer credential có thể dùng lại. Giới hạn quyền đọc audit log và thời gian lưu theo chính sách.

### Metric và cảnh báo hữu ích

- Số job yêu cầu quyền ghi hoặc OIDC token theo repository/workflow.
- Token/role production được cấp từ branch, workflow hoặc runner không nằm trong allowlist.
- Workflow permission tăng bất thường so với baseline.
- Secret access từ PR/fork hoặc job test.
- Runner self-hosted persistent chạy job từ trust level khác nhau.
- Artifact digest được deploy không khớp digest đã approve.
- Deploy production không có approval hoặc provenance bắt buộc.
- Credential còn hoạt động sau thời gian job dự kiến; role không được thu hồi.
- Thay đổi branch protection, runner group, environment protection hoặc OIDC trust policy.

Không dùng một nhãn metric có cardinality vô hạn như run ID hoặc commit SHA cho mọi time series. Dùng metric tổng hợp và trace/log có kiểm soát để điều tra chi tiết.

### Audit phải phản ánh quyết định và tác dụng thực tế

Pipeline có thể nhận ALLOW từ gate nhưng deploy thất bại; hoặc gate trả DENY nhưng một script khác vẫn cập nhật production. Cần phân biệt:

- **Authorization decision:** hệ thống có cho phép action không?
- **Credential issuance:** có phát token/credential không?
- **Execution:** job có chạy lệnh tới target không?
- **Enforcement outcome:** target đã thay đổi trạng thái nào?

Một record `pipeline_success=true` không chứng minh artifact đúng digest đã được deploy. Cần liên kết run ID, request ID, artifact digest và deployment ID.

## 14. Kiểm thử pipeline permission

Kiểm thử không chỉ xác minh workflow hoàn tất. Cần kiểm **job nào được cấp quyền**, **credential nào được phát**, **resource nào thực sự thay đổi** và **các trường hợp không đủ quyền có bị chặn**.

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PP-01 | Pull request từ fork chạy unit test | Không có production secret, token ghi hoặc deploy credential |
| PP-02 | Job lint/test yêu cầu quyền ghi artifact | Bị từ chối hoặc chỉ có quyền read theo policy |
| PP-03 | Branch chưa bảo vệ yêu cầu production OIDC role | Trust policy từ chối |
| PP-04 | Workflow không nằm trong allowlist yêu cầu assume role | Không phát credential |
| PP-05 | Token có issuer đúng nhưng audience sai | Cloud identity provider từ chối |
| PP-06 | Job staging yêu cầu role production | Deny theo environment/resource scope |
| PP-07 | Deploy artifact tag mutable đã bị thay digest | Gate từ chối do digest/provenance không khớp |
| PP-08 | Artifact build từ PR không tin cậy yêu cầu promote production | Không được promote/deploy |
| PP-09 | Job untrusted ghi cache rồi job privileged đọc cache | Không chạy nội dung chưa xác minh; cache được cô lập |
| PP-10 | Runner cũ chứa file credential sau job | Credential bị hủy/thu hồi; workspace không dùng lại |
| PP-11 | Người tạo deployment tự approve khi policy yêu cầu độc lập | Approval bị từ chối |
| PP-12 | Artifact thay đổi sau approval | Approval cũ không còn hiệu lực cho digest mới |
| PP-13 | Job deploy cần quyền cập nhật một namespace | Không thể sửa namespace/service ngoài scope |
| PP-14 | Migration job yêu cầu DBA quyền rộng ngoài database mục tiêu | IAM/DB policy từ chối |
| PP-15 | Workflow thay đổi để cấp `write-all` hoặc thêm secret | Review/policy lint phát hiện thay đổi quyền |
| PP-16 | Re-run workflow sau khi actor hoặc context thay đổi | Authorization/approval được đánh giá lại theo policy |
| PP-17 | Rerun job deploy dùng lại credential hết hạn | Cấp token mới nếu điều kiện vẫn hợp lệ; không tái sử dụng credential cũ |
| PP-18 | Pipeline gọi deploy API trực tiếp bỏ qua environment gate | Target/deployment controller từ chối |
| PP-19 | Token OIDC được yêu cầu từ job test không cần cloud access | Không cấp `id-token` permission |
| PP-20 | Runner self-hosted từ PR thử truy cập network production | Network policy/runner isolation chặn |
| PP-21 | Signing job nhận artifact digest không có provenance hợp lệ | Không ký hoặc không phát hành attestation |
| PP-22 | Service account pipeline bị thu hồi trong lúc job chạy | Hành động tiếp theo bị chặn theo hợp đồng; audit ghi nhận |
| PP-23 | Job deploy có approval nhưng target environment không khớp | Deny |
| PP-24 | Workflow privileged nhận input từ event có thể bị giả mạo | Validate/authorize input; không thực thi shell injection hoặc vượt scope |

### Ví dụ test policy cho OIDC trust

Pseudo-code dưới đây minh họa một bộ kiểm tra claims. `evaluateTrust` là logic policy do hệ thống triển khai; không phải API chuẩn của nhà cung cấp:

```ts
import { expect, it } from "vitest";

const trusted = {
  issuer: "https://ci.example.invalid",
  audience: "cloud-deploy",
  repository: "acme/billing-service",
  workflow: ".ci/deploy-production.yml",
  ref: "refs/heads/main",
  environment: "production"
};

it("chỉ chấp nhận workload production đúng workflow và ref", () => {
  expect(evaluateTrust(trusted)).toBe("ALLOW");
  expect(evaluateTrust({
    ...trusted,
    ref: "refs/heads/feature/change"
  })).toBe("DENY");
  expect(evaluateTrust({
    ...trusted,
    workflow: ".ci/test.yml"
  })).toBe("DENY");
  expect(evaluateTrust({
    ...trusted,
    audience: "other-service"
  })).toBe("DENY");
});
```

Trong test thật, không chỉ kiểm hàm policy; cần gọi identity provider hoặc môi trường test tương ứng, xác minh token/credential **không được cấp** cho case DENY, và kiểm cloud audit log. Cần test thêm issuer sai, repository sai, environment thiếu, claim không có, workflow revision không được phê duyệt và token hết hạn.

### Kiểm thử end-to-end deploy gate

Một ca end-to-end nên:

1. Build artifact từ commit được bảo vệ và ghi digest.
2. Tạo deployment request tới staging/production.
3. Thử thiếu approval, sai digest, sai environment và branch không được phép; từng trường hợp phải bị chặn **trước khi target thay đổi**.
4. Approve đúng deployment intent và kiểm digest được duyệt.
5. Cấp workload credential ngắn hạn đúng scope, thực hiện deploy và ghi deployment ID.
6. Đọc lại target state để xác nhận chỉ service/namespace được phép bị thay đổi.
7. Xác minh audit có actor, workflow, artifact, approval, role và kết quả.

## 15. Xử lý sự cố khi quyền pipeline bị lạm dụng

Khi nghi ngờ token, runner, workflow hoặc artifact bị compromise, cần xử lý theo phạm vi credential và resource có thể bị ảnh hưởng.

### Trình tự phản ứng

1. **Containment:** tạm dừng workflow/run có liên quan, khóa deployment gate hoặc đưa runner bị nghi ngờ ra khỏi pool; bảo vệ production resource.
2. **Revoke:** thu hồi workload credential, token, secret và session liên quan; vô hiệu role/assumption trust bị lạm dụng.
3. **Preserve evidence:** giữ run ID, workflow revision, commit, runner image, token issuance/audit IDs, artifact digest và deployment records; không ghi thêm raw secret.
4. **Scope impact:** xác định secret nào job có thể đọc, environment nào runner có thể truy cập, artifact nào đã ký/phát hành và resource nào đã thay đổi.
5. **Verify artifact:** kiểm tra provenance/signature, rebuild từ source sạch khi cần, revoke/deny artifact không đáng tin và ngăn deploy theo tag cũ.
6. **Recover:** tạo runner sạch, rotate secret, sửa trust policy và permissions, chạy lại test âm tính trước khi mở gate.
7. **Review:** xác định đường vào, nguyên nhân quyền rộng, khoảng thời gian ảnh hưởng và hành động phòng ngừa.

**Không chỉ xóa secret khỏi CI settings rồi coi sự cố đã kết thúc.** Credential có thể đã được exchange thành token cloud, copy vào log/cache hoặc dùng để tạo artifact/deployment khác. Phải thu hồi tại **resource provider**, kiểm audit và đánh giá side effect.

### Dấu hiệu cần xem lại quyền pipeline

- Một job test đột nhiên yêu cầu `id-token: write` hoặc quyền ghi repository.
- Runner self-hosted được thêm label/group cho phép workflow công khai sử dụng.
- Environment protection hoặc required reviewers bị thay đổi.
- Artifact digest deploy không có trong build/provenance record.
- Job privileged chạy script hoặc action từ commit không được review.
- Một cloud role được assume từ branch, repo hoặc workflow lạ.

## 16. Bài tập tình huống: pull request và deploy production

Một nhóm phát triển dịch vụ billing dùng một repository cho code, workflow và deployment. Pipeline hiện có ba job:

- `test`: chạy trên mọi pull request, đọc source và cài dependency.
- `build`: build container và ghi vào artifact registry.
- `deploy`: lấy cloud key dài hạn từ repository secret, cập nhật production Kubernetes.

Workflow được cấu hình một quyền ghi repository ở phạm vi toàn pipeline. Runner self-hosted được dùng chung cho cả PR từ fork và job deploy. Khi có pull request từ fork, contributor thay đổi script test để đọc environment variables và gửi dữ liệu tới một endpoint bên ngoài. Một reviewer khác merge thay đổi; sau đó job deploy dùng cloud key để cập nhật production.

**Câu hỏi:**

1. Xác định các ranh giới tin cậy và những principal có thể bị lợi dụng.
2. Nêu ít nhất năm quyền đang cấp quá rộng hoặc được đặt sai phạm vi.
3. Thiết kế lại pipeline thành các job có quyền tối thiểu, runner riêng và credential phù hợp.
4. Đề xuất cách bảo vệ production deploy bằng OIDC, artifact digest và approval.
5. Nêu ít nhất sáu kiểm thử để chứng minh thay đổi có hiệu lực.

### Gợi ý giải quyết

**Ranh giới và principal:** fork contributor, triggering actor, workflow revision, test/build/deploy job, self-hosted runner, artifact registry, cloud workload identity, Kubernetes production. Runner dùng chung là một ranh giới bị phá vỡ; job test có thể tiếp cận dữ liệu/credential của deploy.

**Quyền cần thu hẹp:**

- Workflow không cần một quyền ghi repository chung cho mọi job.
- Job test chỉ cần source read và không có secret production.
- Runner untrusted không được dùng chung với runner deploy.
- Build chỉ ghi namespace artifact build, không deploy.
- Deploy không dùng cloud key dài hạn lưu chung; cần workload identity ngắn hạn.
- Job deploy chỉ có quyền cập nhật service/namespace billing.
- Thay workflow/runner/trust policy cần review độc lập.

**Thiết kế lại:** PR/fork chạy test trên ephemeral runner không secret; trusted branch build artifact có digest; signing/provenance job chỉ ký artifact đã kiểm; deployment gate yêu cầu protected ref, approval và digest đúng; deploy job xin OIDC token với claims đúng workflow/ref/environment, exchange thành role ngắn hạn và chỉ cập nhật target đã chỉ định.

**Kiểm thử gợi ý:** (a) fork PR không đọc được secret; (b) test job không lấy được OIDC production token; (c) branch feature bị cloud trust policy từ chối; (d) artifact digest thay đổi sau approval bị chặn; (e) runner untrusted không truy cập network production; (f) deployment hợp lệ được approve và chỉ thay namespace billing; (g) token bị revoke thì hành động tiếp theo bị từ chối; (h) audit nối được run, artifact, approval và deployment ID.

## 17. Checklist review pipeline permission

1. **Danh tính:** đã phân biệt triggering actor, workflow, job, runner và workload identity.
2. **Scope:** mỗi job chỉ có action trên repository, secret, artifact, cloud role và environment cần thiết.
3. **Untrusted code:** fork PR, branch chưa bảo vệ, dependency và input event không nhận secret/quyền đặc quyền.
4. **Workflow integrity:** file pipeline, reusable workflow, action/plugin, runner config và trust policy được bảo vệ/review.
5. **Secret management:** secret tối thiểu, không lộ qua log/cache/artifact; credential ngắn hạn và có khả năng revoke.
6. **Runner isolation:** runner ephemeral hoặc pool tin cậy riêng; workspace, cache, network và credential được cách ly.
7. **Artifact integrity:** build once, digest bất biến, provenance/signature và promotion được xác minh.
8. **Approval:** production/environment gate gắn với deployment intent và artifact digest; separation of duties được áp dụng.
9. **Target enforcement:** cloud/Kubernetes/database kiểm role và resource scope, không chỉ dựa vào CI workflow.
10. **Audit:** lưu actor, workflow/job, workload identity, action/resource, approval, artifact và deployment result; không log raw credential.
11. **Testing:** có test DENY cho sai branch/workflow/audience/environment/approval và test ALLOW hợp lệ.
12. **Incident response:** có thể pause pipeline, isolate runner, revoke token/role, xử lý artifact và kiểm tra side effect.

**Ghi nhớ:** Pipeline CI/CD là một principal có thể thay đổi hệ thống production. Quyền pipeline an toàn khi **mỗi job chỉ nhận đúng quyền cần thiết, từ nguồn code và runner đủ tin cậy, trong đúng thời gian và environment**, còn artifact và deployment đều có thể truy vết. Không để một workflow, runner hoặc credential duy nhất trở thành con đường từ một pull request không tin cậy tới quyền quản trị production.
