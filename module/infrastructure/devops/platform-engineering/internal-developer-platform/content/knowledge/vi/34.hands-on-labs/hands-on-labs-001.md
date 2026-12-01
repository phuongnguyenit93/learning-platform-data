# Khảo sát một hành trình tạo và đưa dịch vụ mới vào vận hành

## 1. Bài lab: từ yêu cầu của developer tới service đang chạy

Một nhóm sản phẩm cần tạo service mới để cung cấp API tra cứu trạng thái đơn hàng. Developer muốn có repository, pipeline, môi trường chạy, database nhỏ, secret binding, endpoint và dashboard. Nếu tự làm từng việc, họ phải tìm đúng repository mẫu, hỏi team hạ tầng, chờ cấp quyền, viết CI, xin cấu hình network, tạo manifest và tự tìm cách đưa service vào production.

Trong một Internal Developer Platform (IDP), developer bắt đầu từ **service catalog và một golden path**. Họ chọn template phù hợp, khai báo thông tin service, để nền tảng tạo repository và pipeline, cấp tài nguyên theo policy, build artifact có bằng chứng nguồn gốc, rồi triển khai qua release workflow được kiểm soát. Sau khi deploy, service xuất hiện trong catalog cùng owner, endpoint, dashboard và runbook.

Bài thực hành này khảo sát toàn bộ hành trình đó. Bạn sẽ làm việc như một developer đang đưa service mới vào vận hành, đồng thời quan sát các điểm platform tự động hóa và các guardrail bảo vệ hệ thống. Kết quả không chỉ là một container chạy được: bạn phải chứng minh service có owner, dependency và artifact có thể truy vết, tài nguyên được cấp theo policy, deployment đúng digest và runtime có tín hiệu vận hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Bài lab kết nối các năng lực cốt lõi: service catalog, template, self-service API, policy, provisioning, supply-chain security, deployment, operations và developer experience.

**Mục tiêu thực hành:** hoàn thành một hành trình có thể lặp lại từ service request tới service được triển khai và quan sát, đồng thời thu thập bằng chứng tại từng chặng để hiểu IDP đang làm gì thay cho developer và platform team.

## 2. Kết quả học tập

Sau khi hoàn thành, bạn có thể:

1. Đọc service catalog và chọn template phù hợp với loại workload.
2. Khai báo service metadata, owner, lifecycle, criticality và môi trường mục tiêu.
3. Dùng self-service interface để tạo service/repository từ template.
4. Kiểm tra cấu trúc repository, pipeline, manifest và tài liệu được sinh.
5. Theo dõi quá trình provisioning tài nguyên qua API/workflow của IDP.
6. Hiểu cách policy kiểm tra quyền, quota, network, secrets và deployment target.
7. Build artifact có digest, SBOM, provenance và signature theo khả năng môi trường.
8. Đưa artifact qua release gate và deploy đúng digest.
9. Xác minh runtime, health, logs, metrics, traces và service catalog.
10. Thực hiện một thay đổi nhỏ, quan sát pipeline và rollout.
11. Đọc trạng thái lỗi, xác định owner và khôi phục qua quy trình được phép.
12. Thu thập evidence để đánh giá mức độ self-service và developer experience.

## 3. Phạm vi và quy ước của lab

Lab dùng service giả lập tên `order-status-api`. Service nhận request HTTP để trả trạng thái đơn hàng mẫu. Không kết nối hệ thống thanh toán, không truy cập dữ liệu khách hàng thật và không cần quyền production.

Các tên CLI/API trong bài là **cú pháp minh họa**, không đại diện cho một sản phẩm cụ thể. Tùy môi trường, thao tác có thể nằm trong portal, CLI, GitOps repository, API hoặc workflow engine. Hãy ánh xạ ý nghĩa của từng thao tác sang giao diện thực tế của tổ chức.

### Quy ước placeholder

| Placeholder | Ý nghĩa |
| --- | --- |
| `<IDP_PORTAL>` | URL portal nội bộ của lab |
| `<IDP_CLI>` | CLI được tổ chức cung cấp |
| `<GIT_HOST>` | Git host được lab cho phép |
| `<REGISTRY>` | Container/package registry |
| `<CLUSTER>` | Cluster hoặc runtime target của lab |
| `<NAMESPACE>` | Namespace được cấp riêng cho lab |
| `<TEAM>` | Team/owner của người thực hành |
| `<SERVICE_REPO>` | Repository do template tạo |
| `<IMAGE_DIGEST>` | Digest của artifact đã build |
| `<LAB_ID>` | Mã nhận diện phiên lab |

Không thay placeholder bằng endpoint, token hoặc account thật trong tài liệu chia sẻ. Dùng các giá trị do instructor hoặc lab environment cấp.

### Ký hiệu kết quả

- **Expected:** điều bạn cần quan sát sau thao tác.
- **Checkpoint:** điều kiện phải xác minh trước khi sang bước kế tiếp.
- **Evidence:** dữ liệu cần lưu lại để chứng minh kết quả.
- **Stop condition:** trường hợp cần dừng và nhờ owner/instructor xử lý.

## 4. Kiến thức và môi trường cần có

### Kiến thức nền

- Git cơ bản: clone, branch, commit và pull request.
- HTTP/API và JSON.
- Container image và khái niệm registry.
- YAML cơ bản.
- CI/CD và deployment ở mức khái niệm.
- Biết đọc logs và trạng thái workload.

Bạn không cần tự tạo cluster, cài registry hoặc cấp cloud account. Các capability đó phải được chuẩn bị trong lab environment.

### Thành phần môi trường

| Thành phần | Mục đích | Quyền tối thiểu |
| --- | --- | --- |
| IDP portal/API | Catalog, template, service request và operation status | Tạo service trong sandbox |
| Git provider | Lưu source và cấu hình | Tạo repository trong namespace/team lab |
| CI runner | Build/test/scan | Chạy pipeline theo policy |
| Artifact registry | Lưu image/package | Push vào project/namespace lab |
| Provisioning broker | Cấp database/network/secret reference | Tạo tài nguyên trong quota lab |
| Policy engine | Kiểm tra request, artifact và deployment | Evaluate; không sửa policy |
| Runtime target | Chạy service | Deploy vào namespace lab |
| Observability | Logs, metrics, traces, dashboards | Đọc dữ liệu lab |
| Identity provider | Xác thực user/workload | Role được cấp cho lab |

### Kiểm tra trước khi bắt đầu

1. Đăng nhập portal bằng tài khoản lab.
2. Xác nhận bạn thuộc team/namespace lab.
3. Xác nhận Git provider và registry có thể truy cập.
4. Xác nhận có runtime target và quota dành cho lab.
5. Mở trang operation/status để biết cách theo dõi job.
6. Xác định support contact/instructor nếu request bị block.

**Checkpoint:** bạn có thể xem catalog và biết mình được phép tạo service ở môi trường nào. Nếu không có sandbox hoặc quota rõ ràng, dừng trước khi provision.

## 5. Kiến trúc hành trình thực hành

~~~mermaid
flowchart LR
    Dev["Developer"] --> Portal["IDP portal / self-service API"]
    Portal --> Catalog["Service catalog + template"]
    Catalog --> Scaffold["Repository + CI workflow"]
    Portal --> Broker["Provisioning broker"]
    Broker --> Resources["Database / secret reference / network"]
    Scaffold --> CI["CI: test, scan, build"]
    CI --> Evidence["SBOM / provenance / signature"]
    Evidence --> Registry["Artifact registry"]
    Registry --> Policy["Release / admission policy"]
    Resources --> Deploy["Deployment workflow"]
    Policy --> Deploy
    Deploy --> Runtime["Sandbox runtime"]
    Runtime --> Obs["Logs / metrics / traces"]
    Runtime --> Catalog
    Obs --> Dev
~~~

Các thành phần có trách nhiệm khác nhau:

- **Catalog** giúp tìm capability và service, đồng thời thể hiện ownership/lifecycle.
- **Template/scaffolder** tạo cấu trúc service và workflow ban đầu.
- **Self-service API** nhận request có schema và authorization.
- **Provisioning broker** thực hiện thao tác có quyền cao thay developer.
- **CI** kiểm thử và tạo artifact.
- **Evidence services** ghi nhận digest, SBOM, provenance và signature.
- **Policy engine** đánh giá request/artifact/deployment.
- **Deployment controller** đưa exact artifact vào runtime.
- **Observability** cung cấp tín hiệu vận hành cho developer và operator.

## 6. Service mẫu và yêu cầu sản phẩm

Service `order-status-api` có endpoint `GET /orders/{orderId}/status`. Lab chỉ dùng dữ liệu giả lập:

~~~json
{
  "orderId": "LAB-1001",
  "status": "processing",
  "updatedAt": "2026-12-01T10:00:00Z"
}
~~~

Yêu cầu:

- Có health endpoint để runtime kiểm tra.
- Có owner/team và kênh hỗ trợ.
- Có môi trường development và staging trong sandbox.
- Có database nhỏ hoặc managed data resource giả lập nếu lab hỗ trợ.
- Không lưu secret trực tiếp trong repository.
- Có CI chạy test và build image.
- Có security scan và artifact evidence theo capability môi trường.
- Deploy theo digest, không dựa trên tag mutable.
- Có logs, metrics cơ bản và dashboard/runbook link.
- Có cách rollback hoặc redeploy known-good digest.
- Có lifecycle state và tài liệu service trong catalog.

### Phân biệt mục tiêu lab và sản phẩm thật

Lab chứng minh workflow và control path. Nó không chứng minh service đã sẵn sàng phục vụ khách hàng thật, đáp ứng tải production hoặc tuân thủ mọi quy định. Các cấu hình quota, retention, backup, HA và SLO phải được thiết kế riêng khi chuyển sang production.

## 7. Bước 0 — Tạo phiên lab an toàn

Trước khi tạo tài nguyên, ghi nhận session và phạm vi.

Ví dụ khai báo:

~~~yaml
lab:
  id: LAB-<LAB_ID>
  team: <TEAM>
  service: order-status-api
  environment: sandbox
  namespace: <NAMESPACE>
  expiresAt: "<LAB_EXPIRY>"
  owner: "<TEAM_CONTACT>"
  costCenter: "training"
~~~

### Việc cần làm

1. Xác nhận namespace/project là sandbox.
2. Ghi quota CPU, memory, storage và số resource tối đa.
3. Ghi expiry của lab và quy trình cleanup.
4. Xác nhận policy cấm public ingress hoặc external egress nếu không cần.
5. Xác nhận secrets được cấp dưới dạng reference/binding.
6. Xác nhận log/audit của thao tác self-service có thể xem.
7. Ghi LAB_ID để gắn vào service metadata và resource labels.

### Expected

Bạn có một session ID, owner, namespace và expiry rõ. Mọi resource tạo trong lab có thể truy về session hoặc owner.

### Checkpoint 0

- [ ] Đang ở sandbox.
- [ ] Biết quota và expiry.
- [ ] Biết cách xóa resource.
- [ ] Không dùng production credential.
- [ ] Có support contact.

## 8. Bước 1 — Khám phá service catalog

Mở `<IDP_PORTAL>` và vào Service Catalog. Tìm các template/capability dùng cho API service.

### Quan sát các trường

| Trường | Câu hỏi |
| --- | --- |
| Name/description | Template giải quyết loại workload nào? |
| Owner/maintainer | Ai duy trì template và nhận issue? |
| Version/channel | Version nào stable, preview hoặc deprecated? |
| Supported runtime | Ngôn ngữ/framework/runtime nào được hỗ trợ? |
| Dependencies | Có database, queue, cache hoặc integration nào? |
| Provisioning | Tài nguyên được cấp tự động hay cần approval? |
| Security defaults | Có non-root, network policy, secret binding, scan không? |
| CI/CD | Workflow nào được sinh và release theo cách nào? |
| Documentation | Có quickstart, runbook và migration guide không? |
| Lifecycle | Supported, deprecated, end-of-support hay blocked? |

### Chọn template

Chọn template API service stable, phù hợp runtime được lab hỗ trợ. Không chọn template chỉ vì tên giống ví dụ; đọc maintainer, compatibility, required resources và lifecycle.

Nếu catalog có nhiều lựa chọn, ghi lại lý do chọn: runtime, mức hỗ trợ, dependency, security defaults và khả năng vận hành.

### Expected

Bạn xác định được:

- Tên và version template.
- Owner/maintainer.
- Runtime và resource requirement.
- CI/release path.
- Security defaults và policy constraints.

### Evidence 1

Lưu template ID/version, catalog entry reference và lý do lựa chọn. Không chụp hoặc lưu token/secret.

## 9. Bước 2 — Khai báo service request

Chọn Create Service/Use Template. Điền thông tin service theo schema của IDP.

Ví dụ payload minh họa:

~~~yaml
apiVersion: platform.example.internal/v1
kind: ServiceRequest
metadata:
  name: order-status-api
  labels:
    lab-id: LAB-<LAB_ID>
    team: <TEAM>
spec:
  description: "API tra cứu trạng thái đơn hàng mẫu"
  owner: <TEAM>
  system: order-management-lab
  lifecycle: experimental
  criticality: low
  runtime:
    language: nodejs
    framework: express
  repository:
    visibility: internal
    name: order-status-api
  environments:
    - development
    - staging
  resources:
    cpu: "500m"
    memory: "512Mi"
    replicas:
      min: 1
      max: 2
  data:
    type: managed-postgresql
    size: small
    backup: lab-default
  network:
    ingress: internal
    egressProfile: restricted
  secrets:
    bindings:
      - name: order-db
        source: secret-manager
        delivery: workload-identity
~~~

Schema và field cụ thể phụ thuộc IDP. Nếu môi trường không hỗ trợ một resource, chọn option tương đương được catalog công bố; không tự thêm field để yêu cầu capability ngoài policy.

### Ý nghĩa các lựa chọn

- `owner`: team chịu trách nhiệm service, không phải tên cá nhân tùy ý.
- `lifecycle`: trạng thái phù hợp với service mới trong lab.
- `criticality`: phân loại để áp policy/operational expectation.
- `resources`: request trong quota, không phải quyền tự cấp vô hạn.
- `network`: xác định exposure cần thiết.
- `secrets`: yêu cầu binding qua identity/secret manager, không khai báo giá trị secret.

### Submit và đọc kết quả

Khi submit, IDP thường xác thực identity, schema, naming, quota, owner, template compatibility và policy.

Ví dụ lệnh minh họa:

~~~bash
idp service request validate order-status-api.yaml
idp service request submit order-status-api.yaml
idp operation get <OPERATION_ID>
~~~

### Expected

- Request có ID.
- Operation chuyển qua các trạng thái như Pending, Validating, Provisioning, Ready hoặc Failed.
- Nếu bị block, có reason code và thông tin rule/owner.
- Request không tạo resource nếu validation thất bại ở bước preflight.

### Checkpoint 2

Không tiếp tục nếu request đang Failed/Denied. Đọc reason code, sửa field/request theo catalog hoặc liên hệ owner; không cố bypass bằng quyền khác.

### Evidence 2

Ghi service request ID, operation ID, policy outcome và reason code (nếu có).

## 10. Bước 3 — Theo dõi scaffolding và repository được tạo

Khi request được chấp nhận, scaffolder tạo repository từ template đã chọn.

### Những gì có thể được sinh

~~~text
order-status-api/
├── src/
│   ├── app
│   └── routes/
├── tests/
├── Dockerfile
├── package.json
├── lockfile
├── .github/              # hoặc CI config tương đương
├── deploy/
│   ├── base/
│   └── overlays/
│       ├── development/
│       └── staging/
├── catalog-info.yaml
├── service.yaml
├── README.md
├── RUNBOOK.md
└── .platform/
    ├── policy.yaml
    └── ownership.yaml
~~~

Cấu trúc trên là ví dụ. Template thực tế có thể dùng monorepo, Helm, Kustomize, Terraform, reusable workflow hoặc pipeline config khác.

### Kiểm tra repository

1. Mở link repository từ operation result.
2. Kiểm tra owner/team và repository visibility.
3. Kiểm tra source revision hoặc template version được ghi nhận.
4. Đọc README để xác nhận quickstart.
5. Đọc CI workflow và xem permissions.
6. Kiểm tra Dockerfile/build definition.
7. Kiểm tra manifest có resource requests/limits và health probe.
8. Kiểm tra secret chỉ là reference, không có literal credential.
9. Kiểm tra catalog metadata và runbook.
10. Xác nhận action references/dependencies được pin theo policy.

### Expected

Repository tồn tại, có owner, cấu trúc nhất quán và CI workflow. Nếu scaffolder fail giữa chừng, operation phải cho biết resource/repository nào đã được tạo và cách retry/cleanup.

### Evidence 3

Ghi repository URL/ID, initial commit, template version/digest nếu có và operation ID.

## 11. Bước 4 — Đọc và chạy service ở development

Clone repository được tạo bằng Git provider của lab.

~~~bash
git clone <SERVICE_REPO>
cd order-status-api
~~~

Cài dependency theo lockfile và package manager mà template chỉ định. Không tự đổi major version của runtime/package manager trong bài lab.

~~~bash
npm ci
npm test
npm run dev
~~~

Các lệnh trên chỉ dùng nếu template sinh Node.js/npm. Nếu template dùng runtime khác, chạy quickstart trong README.

### Kiểm tra API

~~~bash
curl http://localhost:3000/health
curl http://localhost:3000/orders/LAB-1001/status
~~~

Expected response:

~~~json
{
  "status": "ok"
}
~~~

và:

~~~json
{
  "orderId": "LAB-1001",
  "status": "processing"
}
~~~

### Nếu service dùng database

- Kiểm tra connection qua secret binding.
- Chạy migration/seed command do template cung cấp.
- Dùng dữ liệu lab giả lập.
- Không copy credential vào `.env` rồi commit.
- Xác nhận local developer flow dùng credential test riêng, không lấy production secret.

### Checkpoint 4

- [ ] Dependency cài theo lockfile.
- [ ] Unit test pass.
- [ ] Health endpoint trả trạng thái tốt.
- [ ] API trả dữ liệu lab.
- [ ] Không có secret trong source hoặc Git history.

### Evidence 4

Lưu commit SHA, test report và kết quả gọi health/API ở local.

## 12. Bước 5 — Xác nhận service metadata và ownership

Mở catalog metadata được sinh trong repository, thường là `catalog-info.yaml` hoặc file tương đương. Kiểm tra các trường tối thiểu:

~~~yaml
apiVersion: catalog.platform.example/v1
kind: Component
metadata:
  name: order-status-api
  description: "API tra cứu trạng thái đơn hàng mẫu"
  tags:
    - api
    - training
    - lab
  annotations:
    platform.example.internal/lab-id: "LAB-<LAB_ID>"
    platform.example.internal/template-version: "<TEMPLATE_VERSION>"
spec:
  type: service
  lifecycle: experimental
  owner: <TEAM>
  system: order-management-lab
~~~

Đây là cấu trúc tham khảo. Catalog implementation có thể dùng entity schema khác.

### Kiểm tra ownership

- Owner là team/nhóm có thể nhận ticket và vận hành service.
- Có support channel hoặc escalation route.
- Có system/domain liên quan để người khác tìm được service.
- Lifecycle phản ánh trạng thái thử nghiệm.
- Metadata không chứa secret hoặc thông tin nhạy cảm.
- Template version/source reference có thể truy vết.

### Đăng ký hoặc đồng bộ catalog

Một số IDP tự đồng bộ metadata từ repository; một số yêu cầu thao tác register/import. Theo dõi catalog ingestion operation nếu có.

### Expected

Service xuất hiện trong catalog với đúng tên, owner, system và lifecycle. Nếu catalog chưa nhận metadata, kiểm tra repository location, schema validation và sync status.

### Evidence 5

Ghi catalog entity ID, owner, lifecycle, sync timestamp và repository revision.

## 13. Bước 6 — Quan sát CI workflow đầu tiên

Tạo một pull request nhỏ nếu template yêu cầu để kích hoạt CI; nếu scaffold tự chạy pipeline thì mở run đầu tiên từ operation result.

### Các stage thường gặp

~~~mermaid
flowchart LR
    Checkout["Checkout source"] --> Validate["Lint / format"]
    Validate --> Test["Unit / contract tests"]
    Test --> SCA["Dependency / secret scan"]
    SCA --> Build["Build image"]
    Build --> SBOM["Generate SBOM"]
    SBOM --> Provenance["Generate provenance"]
    Provenance --> Sign["Sign / attest"]
    Sign --> Publish["Publish by digest"]
~~~

### Kiểm tra mỗi stage

| Stage | Điều cần xác minh |
| --- | --- |
| Checkout | Đúng repository và commit |
| Validate | Format/lint theo template |
| Test | Kết quả test và report |
| Dependency scan | Package/version và findings |
| Secret scan | Không phát hiện secret đã commit |
| Build | Builder identity và build logs |
| SBOM | Subject/digest và tool/version |
| Provenance | Source revision, builder, invocation |
| Sign/attest | Signer identity và verification result |
| Publish | Registry và immutable digest |

### Nếu pipeline fail

1. Xác định stage đầu tiên thất bại.
2. Đọc log của stage đó và reason code.
3. Phân biệt lỗi source/test, quota, credential, runner và policy.
4. Tìm owner của template/pipeline nếu lỗi thuộc platform.
5. Sửa source hoặc request theo hướng dẫn rồi chạy lại.
6. Không tắt scan, bỏ required check hoặc nới permission để làm pipeline xanh.

### Expected

Pipeline có run ID, source commit, stage results và trạng thái cuối. Nếu build thành công, có artifact digest được publish.

### Evidence 6

Lưu pipeline run ID, commit SHA, test summary, scan summary, SBOM reference, provenance reference và artifact digest. Không lưu token hoặc raw secret trong evidence.

## 14. Bước 7 — Yêu cầu cấp tài nguyên qua provisioning broker

Quay lại operation của service request. Xem tài nguyên nào đã được provision: database, network binding, service identity, secret reference, registry namespace hoặc runtime namespace.

### Provisioning flow

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant I as IDP API
    participant P as Policy Engine
    participant B as Provisioning Broker
    participant C as Cloud/Cluster Provider
    D->>I: Submit resource request
    I->>P: Validate identity, quota, schema
    P-->>I: Allow / Review / Deny
    I->>B: Authorized operation
    B->>C: Provision with scoped identity
    C-->>B: Resource ID and status
    B-->>I: Operation result
    I-->>D: Resource reference and status
~~~

### Kiểm tra resource result

| Resource | Evidence cần thấy |
| --- | --- |
| Database | Resource ID, endpoint reference, size/tier, owner, expiry |
| Secret binding | Secret reference, workload identity, access scope |
| Network | Ingress/egress profile, endpoint exposure, policy |
| Runtime namespace | Namespace, quota, labels và owner |
| Registry project | Repository path và pull/push permissions |
| Service identity | Principal, audience/scope và expiry/rotation policy |

### Nguyên tắc bảo mật

- Developer gửi request; broker dùng identity có quyền giới hạn để thực hiện.
- Không cấp cloud administrator credential cho developer.
- Secret value không xuất hiện trong request, log hoặc repository.
- Mỗi resource phải gắn owner, service, environment và LAB_ID.
- Operation phải có trạng thái, audit ID và cách retry/compensate.
- Resource không được tạo nếu policy deny.

### Expected

Provisioning operation thành công hoặc trả lý do cụ thể. Service có reference để kết nối resource; không cần biết secret value.

### Checkpoint 7

- [ ] Resource nằm đúng sandbox/namespace.
- [ ] Owner và LAB_ID được gắn.
- [ ] Quota nằm trong giới hạn.
- [ ] Secret chỉ được bind bằng workload identity/reference.
- [ ] Không có credential được ghi ra terminal/log.

## 15. Bước 8 — Quan sát policy evaluation và guardrails

Mở policy evaluation liên quan tới service request/provisioning. Ghi lại policy version, rule IDs và outcome.

### Các nhóm guardrail

- Identity: requester có role tạo service trong team không?
- Naming: tên service/repository có đúng convention?
- Ownership: owner có tồn tại và được phép sở hữu?
- Quota: resource request có nằm trong quota?
- Network: ingress/egress có phù hợp sandbox?
- Secrets: workload identity có scope tối thiểu?
- Image: base image/registry có trong approved set?
- Build: required checks và provenance có đủ?
- Deployment: environment và artifact digest có được phép?
- Lifecycle: template/service có supported hay deprecated?

### Thử một request bị từ chối an toàn

Nếu lab hỗ trợ dry-run, tạo bản request test trong chế độ validate-only với resource vượt quota một cách nhỏ, rõ ràng, không submit provision thật. Ví dụ tăng memory request vượt quota được công bố. Quan sát policy trả DENY/REVIEW và reason code.

~~~bash
idp service request validate order-status-api-over-quota.yaml
~~~

Lệnh chỉ minh họa. Không submit request vượt quota vào provisioning thật.

### Expected

Bạn nhìn thấy outcome và rule gây ra kết quả. Request hợp lệ tiếp tục; request vượt quota bị chặn trước khi resource được tạo.

### Evidence 8

Lưu policy evaluation ID, policy version, outcome, rule IDs và reason code. Không thay policy hoặc tìm cách vượt qua guardrail.

## 16. Bước 9 — Xác minh artifact và supply-chain evidence

Sau khi CI build, kiểm tra artifact được publish. Lấy digest từ registry/run output.

Ví dụ reference:

~~~text
<REGISTRY>/training/order-status-api@sha256:<IMAGE_DIGEST>
~~~

### Kiểm tra artifact identity

- Image/package được tham chiếu bằng digest bất biến.
- Digest trong pipeline output trùng digest trong registry.
- Registry project đúng team/lab.
- Artifact không được promote bằng cách đổi tag mà không kiểm tra digest.
- Base image và dependency sources nằm trong approved set.

### Kiểm tra SBOM

SBOM giúp biết package nào nằm trong artifact. Kiểm tra:

- Subject digest có khớp image không?
- Có package name/version/ecosystem không?
- Có direct/transitive dependency relation không?
- Tool/version và generation time có được ghi?
- Findings có được liên kết với advisory không?
- Coverage/limitations có rõ?

### Kiểm tra provenance

Provenance cần cho biết artifact được build từ source revision nào, bằng builder/workflow nào và invocation nào. Xác minh subject digest và source commit trùng run đã xem.

### Kiểm tra signature/attestation

- Signature verify thành công theo trust policy của lab.
- Signer identity đúng publisher/workflow.
- Signer chưa bị revoke.
- Attestation subject trùng artifact digest.
- Evidence được tạo sau build và không copy từ artifact khác.

### Expected

Có artifact digest và các evidence reference tương ứng. Nếu môi trường lab chưa tích hợp một loại evidence, ghi rõ NOT_AVAILABLE và owner/capability; không giả định evidence tồn tại.

### Checkpoint 9

- [ ] Digest đã xác định.
- [ ] SBOM gắn đúng subject nếu được hỗ trợ.
- [ ] Provenance trỏ đúng source commit/builder nếu được hỗ trợ.
- [ ] Signature/attestation được verify nếu được hỗ trợ.
- [ ] Không có evidence stale hoặc gắn nhầm digest.

## 17. Bước 10 — Tạo release candidate và qua release gate

Release candidate kết hợp artifact, source revision, evidence, target và policy evaluation.

### Release record minh họa

~~~yaml
release:
  service: order-status-api
  source:
    repository: <SERVICE_REPO>
    revision: "<COMMIT_SHA>"
  artifact:
    reference: "<REGISTRY>/training/order-status-api"
    digest: "sha256:<IMAGE_DIGEST>"
  evidence:
    sbom: "<SBOM_REFERENCE>"
    provenance: "<PROVENANCE_REFERENCE>"
    signature: "<SIGNATURE_REFERENCE>"
  target:
    environment: development
    namespace: <NAMESPACE>
  policy:
    bundleVersion: "<POLICY_VERSION>"
    evaluationId: "<POLICY_EVALUATION_ID>"
~~~

### Gate có thể kiểm tra

- Artifact digest và registry source.
- Required tests và scan results.
- Provenance/signature policy.
- Vulnerability threshold.
- Deployment manifest và resource quota.
- Target environment và requester authorization.
- Approval nếu environment/risk tier yêu cầu.

### Nếu outcome là REVIEW hoặc BLOCK

- Đọc policy reason và evidence references.
- Xác định owner của finding.
- Thực hiện remediation hoặc yêu cầu review đúng quy trình.
- Không dùng exception nếu hard gate không cho phép.
- Nếu exception hợp lệ, phải có approver, scope, mitigation và expiry.
- Đánh giá lại đúng artifact/target sau khi quyết định.

### Expected

Release candidate có trạng thái PASS/READY hoặc reason code cụ thể. Chỉ exact digest được phép mới đi tiếp.

## 18. Bước 11 — Deploy vào development/staging sandbox

Dùng release workflow hoặc deploy action được IDP cung cấp. Chọn environment trong phạm vi lab.

Ví dụ lệnh minh họa:

~~~bash
idp service deploy order-status-api \
  --environment development \
  --artifact "<REGISTRY>/training/order-status-api@sha256:<IMAGE_DIGEST>"
~~~

Không dùng tag mutable như `latest` làm deployment identity. Nếu portal tự resolve tag, kiểm tra resolved digest trong operation record.

### Theo dõi deployment operation

- Target cluster/namespace.
- Requested digest và observed digest.
- Replica count và rollout status.
- Resource requests/limits.
- Health/readiness checks.
- Admission decision và policy version.
- Event/log nếu pod không start.

### Expected

Deployment controller tạo operation ID, kiểm tra admission và rollout workload. Khi hoàn tất, runtime quan sát đúng digest.

### Checkpoint 11

- [ ] Target là sandbox.
- [ ] Admission policy pass.
- [ ] Desired digest là digest đã release.
- [ ] Rollout hoàn tất.
- [ ] Observed digest trùng desired digest.

## 19. Bước 12 — Xác minh service đang chạy

Lấy endpoint từ deployment operation hoặc catalog. Gọi health endpoint và API.

~~~bash
curl https://<SERVICE_ENDPOINT>/health
curl https://<SERVICE_ENDPOINT>/orders/LAB-1001/status
~~~

Kiểm tra:

- HTTP status đúng.
- Response schema và dữ liệu mẫu.
- Readiness/liveness state.
- Replica count.
- Restart count.
- Runtime image digest.
- Service identity và secret binding.
- Network exposure đúng yêu cầu internal.
- Không có lỗi startup/migration.

### Expected

Service trả response đúng và runtime state là Ready/Healthy. Nếu chỉ có một replica trong lab, ghi rõ đây là cấu hình lab; không suy ra HA.

### Evidence 12

Lưu endpoint nội bộ (nếu được phép), operation ID, observed digest, health result và thời điểm kiểm tra. Không chia sẻ endpoint private ra ngoài môi trường học tập.

## 20. Bước 13 — Đọc logs, metrics và traces

Mở observability link từ catalog hoặc deployment view.

### Logs

Tìm startup log, request log và error. Kiểm tra logs có correlation/request ID nhưng không chứa token, password hoặc dữ liệu nhạy cảm.

### Metrics

Các metric tối thiểu:

- Request count/rate.
- Error rate hoặc HTTP 5xx.
- Request latency (p50/p95 nếu lab có).
- CPU/memory usage.
- Replica/restart count.
- Dependency/database connection errors.

### Traces

Nếu tracing được tích hợp, tìm một request mẫu và xem span từ API tới dependency. Kiểm tra trace không ghi secret hoặc payload nhạy cảm.

### Tạo một request kiểm tra

Gọi endpoint vài lần với dữ liệu LAB-1001. Sau đó tìm request trong dashboard/log explorer theo service name, namespace hoặc correlation ID.

### Expected

Bạn có thể nối một request từ client tới log/metric/trace và biết service đang hoạt động ra sao.

### Checkpoint 13

- [ ] Dashboard trỏ đúng service/environment.
- [ ] Logs có service/context fields.
- [ ] Metrics hiển thị request và resource.
- [ ] Trace có nếu tracing được hỗ trợ.
- [ ] Không có secret trong telemetry.

## 21. Bước 14 — Kiểm tra runbook và thao tác vận hành cơ bản

Mở RUNBOOK hoặc operation guide do template tạo. Xác nhận tài liệu có các mục:

- Service purpose và owner.
- Dependency/resource liên quan.
- Health/readiness endpoint.
- Dashboard, logs và traces.
- Cách xem deployment/operation status.
- Các lỗi phổ biến và cách triage.
- Quy trình rollback/redeploy.
- Kênh escalation.
- Data handling và secret rotation contact.
- Cách deprovision/cleanup.

### Thử thao tác read-only

1. Xem trạng thái service trong catalog.
2. Xem deployment operation gần nhất.
3. Xem resource inventory của namespace.
4. Xem dashboard và logs.
5. Xem policy evaluation và release evidence.
6. Xác nhận owner/support route.

Không thực hiện restart, scale, secret rotation hoặc resource deletion nếu lab chưa cấp quyền và chưa hướng dẫn thao tác đó.

### Expected

Bạn có thể tìm được người chịu trách nhiệm và các liên kết vận hành từ catalog mà không phải hỏi người đã tạo service.

### Evidence 14

Ghi RUNBOOK revision, dashboard link, support owner và các thao tác read-only đã xác minh.

## 22. Bước 15 — Thực hiện thay đổi nhỏ và quan sát vòng đời release

Thay đổi response của API theo cách an toàn, ví dụ thêm trường `source: "lab"` vào response của endpoint status. Không thay schema database hoặc permission.

### Quy trình

1. Tạo branch trong repository.
2. Thực hiện thay đổi nhỏ và thêm/cập nhật unit test.
3. Chạy test local.
4. Commit và push branch.
5. Tạo pull request.
6. Đọc review/check status.
7. Chờ CI chạy validate, test, scan và build.
8. Review dependency/permission diff nếu có.
9. Merge theo quy trình Git của lab.
10. Theo dõi release/deploy workflow và digest mới.

### So sánh trước/sau

| Thuộc tính | Bản trước | Bản mới |
| --- | --- | --- |
| Source commit | Commit cũ | Commit mới |
| Artifact digest | Digest cũ | Digest mới |
| SBOM/provenance | Evidence của artifact cũ | Evidence mới gắn digest mới |
| Policy evaluation | Evaluation trước | Evaluation mới |
| Deployment operation | Operation trước | Operation mới |
| Runtime observation | Digest cũ | Digest mới sau rollout |

Không tái sử dụng approval của digest cũ cho artifact mới. Không force-push vào protected branch hoặc bỏ review.

### Expected

PR và pipeline tạo được một release candidate mới. Sau khi deploy, runtime quan sát digest mới và API trả response có trường bổ sung.

### Evidence 15

Lưu PR ID, commit SHA, CI run ID, digest cũ/mới, policy evaluation và deployment operation.

## 23. Bước 16 — Quan sát rollout và health sau thay đổi

Theo dõi rollout qua IDP operation view hoặc runtime dashboard.

### Kiểm tra

- Rollout có đúng environment không?
- Requested digest có đúng release candidate không?
- Có replica nào chưa cập nhật?
- Readiness/liveness có ổn định?
- Error rate/latency có thay đổi bất thường?
- Restart count có tăng?
- Có database migration hoặc permission delta không?
- Có rollback/hold condition nào được kích hoạt?

### Nếu lab hỗ trợ canary

Quan sát phần trăm traffic hoặc số replica được cập nhật theo từng wave. Ghi lại điều kiện để tiếp tục wave kế tiếp. Không tăng traffic bằng tay nếu controller quản lý rollout.

### Expected

Rollout hoàn tất khi mọi target trong scope được quan sát ở digest mới và health đạt threshold. Nếu agent/runtime chưa cập nhật, ghi trạng thái pending/unknown.

## 24. Bước 17 — Thử tình huống lỗi an toàn

Mục tiêu là hiểu cách IDP thể hiện lỗi và khôi phục, không gây sự cố thật.

Chỉ chọn một trong các cách sau nếu lab có hỗ trợ:

- Chạy unit test có assertion sai trong branch riêng để quan sát CI fail.
- Dùng dry-run request có tên trùng để quan sát validation error mà không provision.
- Dùng manifest test thiếu một field bắt buộc trong validate-only.
- Tạo một endpoint test trả lỗi có kiểm soát trong local/dev, không đưa lên production.
- Dùng simulator/fault injection do instructor cung cấp.

### Quan sát response

- Operation ID và correlation ID.
- Stage/rule bị fail.
- Reason code và message.
- Owner được gợi ý.
- Resource nào đã tạo trước khi failure xảy ra.
- Retry có idempotent không?
- Có cleanup/compensation operation không?

### Expected

Bạn xác định được lỗi nằm ở source, CI, policy, provisioning, deployment hay runtime. Thông báo lỗi giúp xác định bước tiếp theo và owner.

### Stop condition

Dừng nếu thao tác có thể ảnh hưởng namespace ngoài lab, xóa data thật, đổi IAM/production policy hoặc tạo public endpoint. Không cố tạo sự cố bằng cách xóa credential, kill node hoặc tắt control plane.

## 25. Bước 18 — Thực hành rollback/redeploy có kiểm soát

Nếu lab cung cấp hai artifact digest và rollback action, chọn digest trước đó đã được xác minh là known-good. Không rollback bằng tag mutable hoặc version không rõ nguồn.

Ví dụ lệnh minh họa:

~~~bash
idp service rollback order-status-api \
  --environment development \
  --to-digest "sha256:<KNOWN_GOOD_DIGEST>"
~~~

Nếu không có rollback command, dùng deployment history để tạo release/deploy operation mới trỏ exact digest known-good theo hướng dẫn.

### Kiểm tra trước rollback

- Digest đích có trong release history?
- Signature/provenance có hợp lệ theo trust policy hiện tại?
- Artifact có bị revoke hoặc vulnerability block không?
- Schema/data migration có tương thích ngược không?
- Secret/permission có thay đổi không?
- Có approval/authorization cho action không?

### Sau rollback

- Xác minh operation và observed digest.
- Gọi health/API.
- Kiểm tra error rate, latency và logs.
- Ghi lý do và operation ID.
- Xác nhận catalog thể hiện release/runtime version hiện tại.

Không rollback về artifact bị revoke hoặc đã biết compromise. Nếu digest cũ không còn được policy chấp nhận, giữ gate đóng và hỏi owner/instructor về forward-fix path.

## 26. Bước 19 — Hoàn thiện catalog và thông tin vận hành

Quay lại service catalog và xác nhận service entry có đầy đủ liên kết.

| Catalog field/link | Expected |
| --- | --- |
| Owner/team | Đúng team chịu trách nhiệm |
| Lifecycle | Experimental hoặc trạng thái lab tương ứng |
| Repository | Link repository mới |
| Runtime/deployment | Environment và operation hiện tại |
| Endpoint | Endpoint nội bộ nếu lab công bố |
| Dashboard | Link quan sát service |
| Runbook | Hướng dẫn vận hành |
| Dependencies | Resource/service dependencies |
| Artifact | Digest/release reference nếu catalog hỗ trợ |
| Last updated | Timestamp sync gần nhất |

Nếu metadata không đồng bộ, xem ingestion status và sửa source-of-truth trong repository hoặc portal theo quy trình. Không sửa trực tiếp database catalog.

### Expected

Một developer khác có thể tìm service, biết owner, xem source, trạng thái deploy và hướng dẫn vận hành từ catalog.

## 27. Bước 20 — Cleanup và deprovision tài nguyên lab

Lab có expiry; tài nguyên phải được thu hồi theo quy trình để tránh chi phí và dữ liệu tồn đọng.

### Trước cleanup

- Lưu evidence cần nộp.
- Xác định data nào được phép giữ và thời hạn.
- Kiểm tra resource inventory theo LAB_ID.
- Xác nhận service không còn workload cần dùng.
- Kiểm tra có resource được tạo thủ công ngoài IDP không.
- Hỏi owner/instructor nếu resource không rõ nguồn gốc.

### Cleanup flow

1. Đánh dấu service lifecycle là decommissioning/lab-complete nếu workflow yêu cầu.
2. Dừng hoặc xóa workload qua IDP operation.
3. Deprovision database/test resources theo policy.
4. Revoke secret bindings và workload identity.
5. Xóa network/registry resources lab nếu được yêu cầu.
6. Giữ repository/evidence theo retention của khóa học.
7. Kiểm tra operation status và resource inventory.
8. Xác nhận không còn resource gắn LAB_ID ngoài retention.
9. Ghi cleanup operation ID và thời điểm hoàn tất.

### Cẩn trọng

Không tự xóa Git repository, registry artifact hoặc evidence nếu retention policy yêu cầu giữ lại. Không xóa shared resource hoặc tài nguyên không gắn LAB_ID. Nếu cleanup thất bại, tạo ticket cho owner và ghi rõ resource còn tồn tại.

### Expected

Workload dừng, ephemeral resources được thu hồi, bindings/grants được revoke và inventory phản ánh trạng thái cuối. Repository/evidence được giữ hoặc xóa đúng policy.

## 28. Tổng hợp evidence của toàn hành trình

Một bài lab tốt để lại bằng chứng có thể kiểm tra. Dùng bảng sau làm lab journal.

| Mốc | Evidence | Đã thu thập |
| --- | --- | --- |
| 0. Session | LAB_ID, namespace, owner, expiry, quota | [ ] |
| 1. Catalog | Template ID/version, maintainer, lifecycle | [ ] |
| 2. Request | Service request ID, operation ID, policy result | [ ] |
| 3. Scaffold | Repository ID, initial commit, template digest | [ ] |
| 4. Development | Test result, health/API response | [ ] |
| 5. Ownership | Catalog entity ID, owner, lifecycle | [ ] |
| 6. CI | Pipeline run, commit SHA, scan/test summary | [ ] |
| 7. Provisioning | Resource IDs/references, owner, quota, audit ID | [ ] |
| 8. Guardrails | Policy version, evaluation ID, rule outcome | [ ] |
| 9. Artifact | Digest, SBOM, provenance, signature references | [ ] |
| 10. Release | Release candidate ID, approval/evaluation | [ ] |
| 11. Deploy | Operation ID, target, requested digest | [ ] |
| 12. Runtime | Observed digest, health/API result | [ ] |
| 13. Observability | Dashboard/log/metric/trace references | [ ] |
| 14. Operations | Runbook, support owner, dashboard links | [ ] |
| 15. Change | PR, commit, new digest, rollout evidence | [ ] |
| 18. Rollback | Target digest, operation, health result (nếu đã thử) | [ ] |
| 20. Cleanup | Deprovision operation, final inventory | [ ] |

Không đưa token, password, secret value, customer data hoặc private key vào lab journal. Dùng ID/reference và hash phù hợp.

## 29. Trạng thái cuối mong đợi

Sau khi hoàn thành lab và cleanup, bạn có thể chứng minh các kết quả sau:

| Capability | Kết quả mong đợi |
| --- | --- |
| Service catalog | Tìm được template và service entry có owner/lifecycle |
| Self-service request | Tạo request hợp lệ và theo dõi operation |
| Scaffolding | Repository được tạo từ template có version/reference |
| Developer workflow | Service chạy local và test pass |
| Provisioning | Resource references được cấp trong quota/sandbox |
| Policy | Request/artifact/deploy có evaluation và reason code |
| CI/CD | Pipeline kiểm thử, scan và build |
| Supply chain | Artifact digest có evidence phù hợp với capability lab |
| Release | Release candidate gắn exact digest, source và target |
| Deployment | Workload chạy đúng digest trong sandbox |
| Operations | Health, logs, metrics và runbook có thể truy cập |
| Change | Thay đổi nhỏ đi qua PR/CI/release workflow |
| Rollback | Có thể chọn known-good digest và xác minh lại |
| Cleanup | Resource tạm được thu hồi, inventory được đối soát |

Nếu một capability không được môi trường lab cung cấp, ghi rõ **NOT_AVAILABLE**, lý do và owner. Không tự đánh dấu PASS hoặc giả định hệ thống đã thực hiện bước đó.

## 30. Troubleshooting — đọc lỗi theo chặng

| Triệu chứng | Nơi kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Không thấy template | Catalog filter, permission, lifecycle | Kiểm tra quyền và template owner |
| Template deprecated/blocked | Catalog status và migration note | Chọn template supported |
| Request bị validation deny | Schema, owner, naming, quota | Sửa request theo reason code |
| Operation pending lâu | Operation events và broker status | Xác định dependency/owner; không submit trùng |
| Repository không được tạo | Scaffolder logs, Git provider permission | Kiểm tra team namespace và provider integration |
| Catalog không hiện service | Entity schema, repository location, sync status | Sửa metadata source và trigger sync |
| Local install fail | Runtime/package manager/lockfile | Dùng đúng version/toolchain trong README |
| Unit test fail | Test report và code diff | Sửa logic/test, chạy lại local |
| CI không start | Branch protection, runner availability, workflow trigger | Kiểm tra runner/permissions với owner |
| Secret scan fail | Finding location và history | Revoke secret nếu là secret thật; remove khỏi history theo runbook |
| Build fail | Dockerfile/base image/cache | Đọc builder logs; không dùng cache không tin cậy |
| SBOM/provenance missing | Pipeline stage và evidence service | Xác minh capability/integration và owner |
| Signature verify fail | Signer identity/trust bundle/digest | Dừng release; nhờ owner xử lý trust |
| Policy REVIEW/BLOCK | Rule ID, policy version, context | Remediate hoặc đi qua review được phép |
| Provisioning fail | Broker operation/provider audit | Kiểm tra quota, permission, provider availability |
| Database connection fail | Secret reference, identity, network | Kiểm tra binding/endpoint; không in secret |
| Deployment denied | Admission reason và target | Kiểm tra digest/evidence/authorization |
| Pod không Ready | Events, startup logs, probe/resource limits | Sửa config hoặc resource request trong quota |
| API trả 5xx | Application logs, dependency/trace | Tìm lỗi code/config/dependency |
| Runtime digest không khớp | Deployment history và actual image ID | Dừng rollout, kiểm tra tag resolution/operation |
| Dashboard không có dữ liệu | Telemetry labels, scrape/export status | Kiểm tra instrumentation và service labels |
| Rollback bị block | Trust/revocation/policy state | Không ép rollback; dùng known-good replacement/forward-fix |
| Cleanup còn resource | Resource inventory và cleanup operation | Tạo ticket cho owner, giữ evidence |

### Quy tắc triage

1. Bắt đầu từ operation ID/correlation ID.
2. Xác định chặng đầu tiên thất bại.
3. Đọc reason code, event và log của đúng owner.
4. Xác định failure thuộc developer source hay platform capability.
5. Sửa tại source-of-truth.
6. Retry theo idempotency/compensation guidance.
7. Ghi lại kết quả và bằng chứng.

Không chạy lại operation tạo resource nếu chưa biết lần trước đã tạo những gì. Kiểm tra operation state và inventory trước để tránh duplicate resources.

## 31. Tiêu chí đánh giá lab

Có thể dùng rubric 100 điểm sau để tự đánh giá hoặc chấm bài.

| Hạng mục | Điểm | Tiêu chí |
| --- | ---: | --- |
| Catalog/template selection | 10 | Chọn template supported và giải thích được lựa chọn |
| Service request/metadata | 10 | Owner, lifecycle, criticality, environment và request hợp lệ |
| Scaffolding/development | 10 | Repository đúng, service chạy local, test pass |
| Provisioning/policy | 15 | Resource đúng scope/quota, đọc được policy result |
| CI/supply-chain evidence | 20 | CI pass, digest, SBOM/provenance/signature theo capability |
| Release/deployment | 15 | Deploy exact digest, admission pass, observed digest đúng |
| Operations/observability | 10 | Health, logs, metrics/dashboard và runbook |
| Change/rollback/cleanup | 10 | Theo dõi thay đổi, rollback/decision đúng và cleanup đầy đủ |

### Điều kiện bắt buộc

Dù tổng điểm cao, lab chưa đạt nếu có một trong các lỗi sau:

- Tạo hoặc dùng resource ngoài sandbox.
- Commit secret hoặc ghi credential vào evidence/log.
- Bypass policy/approval hoặc dùng quyền ngoài scope.
- Deploy artifact không xác định được digest.
- Không kiểm tra observed runtime digest.
- Xóa shared resource hoặc resource không thuộc LAB_ID.
- Bỏ qua cleanup khi lab hết hạn.

### Mức hoàn thành

- **90–100:** Hoàn thành tốt, giải thích được luồng và evidence.
- **75–89:** Hoàn thành các capability chính, còn thiếu một số evidence/operations.
- **60–74:** Đã tạo và deploy được service nhưng còn thiếu kiểm chứng supply chain/operation.
- **Dưới 60:** Cần làm lại các chặng bị thiếu hoặc chưa xác minh.

## 32. Bài tập mở rộng

Chỉ thực hiện trong sandbox và theo quyền được cấp.

### Bài tập A — So sánh hai template

Chọn hai template API có runtime hoặc security defaults khác nhau. So sánh owner, support status, generated files, permissions, CI, resource request và migration path. Đề xuất template phù hợp với service có traffic public và giải thích lý do.

### Bài tập B — Quan sát một policy deny

Tạo request validate-only vượt quota hoặc dùng một template không được phép trong lab. Ghi policy rule, reason code, owner và cách sửa hợp lệ. Không submit request gây provision thật.

### Bài tập C — Theo dõi lineage

Vẽ đường từ source commit tới build run, artifact digest, release record, deployment và runtime observation. Chỉ ra evidence ở từng cạnh và nơi có thể mất lineage.

### Bài tập D — Tạo dashboard service

Tạo hoặc tùy chỉnh dashboard với request rate, error rate, latency, CPU/memory và restart count. Đặt một ngưỡng cảnh báo lab và chỉ ra runbook tương ứng.

### Bài tập E — Đánh giá developer experience

Đo thời gian từ lúc mở catalog tới lúc service Ready. Ghi số thao tác, số lần phải hỏi platform team, thời gian chờ và bước gây khó hiểu. Đề xuất một cải tiến cụ thể cho template hoặc portal.

### Bài tập F — Thử lifecycle

Đưa service lab qua trạng thái experimental → supported (nếu lab có workflow) hoặc decommissioning. Quan sát policy/approval cần thiết và cách catalog hiển thị lifecycle. Không tự tuyên bố production-ready.

## 33. Câu hỏi phản tư sau lab

1. Tại bước nào IDP loại bỏ nhiều thao tác thủ công nhất?
2. Bước nào vẫn cần developer hiểu hạ tầng hoặc nhờ platform team?
3. Catalog có đủ thông tin để chọn template đúng không?
4. Template đã tạo sẵn những guardrail nào?
5. Provisioning broker bảo vệ credential và quyền cloud như thế nào?
6. Policy deny có giải thích được điều kiện cần sửa không?
7. Có thể truy vết artifact từ source commit tới runtime bằng evidence nào?
8. Approval/release gate gắn với version hay exact digest?
9. Nếu deployment Ready nhưng API lỗi, bạn tìm signal nào trước?
10. Rollback có thể bị block trong trường hợp nào?
11. Ai chịu trách nhiệm khi owner/service metadata sai?
12. Cleanup có tìm được mọi resource được tạo trong lab không?
13. Những bước nào nên tự động hóa thêm?
14. Những quyết định nào vẫn cần con người phê duyệt?
15. Bạn sẽ đo cải thiện developer experience bằng metric nào?

### Viết một bản handoff ngắn

Tóm tắt:

- Service và owner.
- Repository/source revision.
- Resource references và environment.
- Artifact digest/evidence.
- Deployment operation và observed runtime state.
- Dashboard/runbook.
- Known limitations hoặc follow-up.
- Cleanup status.

Handoff phải đủ để một developer khác tiếp tục vận hành mà không cần hỏi lại toàn bộ lịch sử thao tác.

## 34. Checklist hoàn thành

- [ ] Đã xác nhận sandbox, quota, expiry và support contact.
- [ ] Đã khám phá catalog và chọn template supported.
- [ ] Đã ghi template ID/version/owner.
- [ ] Đã submit service request hợp lệ.
- [ ] Đã theo dõi operation và đọc policy result.
- [ ] Đã kiểm tra repository, template lineage và workflow.
- [ ] Đã chạy service local và test.
- [ ] Đã xác nhận service metadata/owner trong catalog.
- [ ] Đã xem CI, scan, build và pipeline evidence.
- [ ] Đã kiểm tra provisioning result, resource owner và quota.
- [ ] Đã xác minh secret binding không lộ giá trị.
- [ ] Đã kiểm tra artifact digest và SBOM/provenance/signature nếu lab hỗ trợ.
- [ ] Đã đọc release gate outcome.
- [ ] Đã deploy vào đúng sandbox target.
- [ ] Đã xác minh desired digest và observed runtime digest.
- [ ] Đã gọi health/API endpoint.
- [ ] Đã đọc logs, metrics, traces và runbook.
- [ ] Đã thực hiện một thay đổi nhỏ qua PR/CI.
- [ ] Đã theo dõi rollout và health sau thay đổi.
- [ ] Đã thử rollback hoặc ghi rõ vì sao lab không hỗ trợ.
- [ ] Đã cập nhật/kiểm tra catalog links.
- [ ] Đã lưu lab journal không chứa secret.
- [ ] Đã deprovision tài nguyên tạm và đối chiếu inventory.
- [ ] Đã ghi handoff/follow-up cho owner.

## 35. Kết luận

Bài lab **“Khảo sát một hành trình tạo và đưa dịch vụ mới vào vận hành”** giúp bạn nhìn IDP như một sản phẩm nội bộ có workflow đầu-cuối. Developer bắt đầu từ service catalog, chọn template, khai báo request và nhận repository cùng cấu hình ban đầu. Self-service API và provisioning broker xử lý việc cấp tài nguyên theo identity, quota và policy. CI tạo artifact cùng evidence; release gate đánh giá điều kiện; deployment controller đưa exact digest vào sandbox. Sau đó developer xác minh runtime, đọc telemetry, thực hiện thay đổi và theo dõi rollout.

Điều quan trọng là mỗi bước đều để lại dấu vết: owner, operation ID, policy result, source revision, artifact digest, SBOM/provenance/signature, deployment record và runtime observation. Những bằng chứng này giúp xác định ai chịu trách nhiệm, service đang chạy phiên bản nào và có thể điều tra khi xảy ra lỗi.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, một golden path tốt giảm thời gian chờ và thao tác lặp lại, đồng thời giữ guardrail nhất quán. Developer có thể tự phục vụ trong phạm vi được cấp; platform team quản lý template, broker, policy, build/deploy capability và trải nghiệm chung. Catalog kết nối ownership với vận hành, còn observability và runbook giúp service tiếp tục được hỗ trợ sau ngày tạo.

Kết thúc lab khi service đã được xác minh trong sandbox, evidence được lưu, catalog có thông tin cần thiết và tài nguyên tạm đã được cleanup. **Một hành trình self-service hoàn chỉnh phải đi từ yêu cầu có owner tới runtime có thể quan sát và quản lý được**, chứ không dừng ở việc tạo repository hoặc chạy thành công một lệnh deploy.


