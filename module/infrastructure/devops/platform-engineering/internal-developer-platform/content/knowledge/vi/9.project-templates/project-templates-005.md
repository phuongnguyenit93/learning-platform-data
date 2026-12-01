# Kiểm tra nội dung sinh ra bằng build, test và kiểm tra chính sách

## 1. Vì sao project template phải được kiểm tra như một sản phẩm?

Trong một **Internal Developer Platform (IDP)**, developer tạo dịch vụ bằng một project template được tổ chức hỗ trợ. Kết quả có thể gồm repository, mã ứng dụng, dependency lockfile, pipeline CI/CD, manifest triển khai, metadata service catalog và cấu hình quan sát. Nếu một phần trong đó lỗi, trải nghiệm **self-service** bị gián đoạn ngay sau thao tác “Create service”.

Ví dụ, template `node-http-service` sinh repo `orders-api` với cấu trúc có vẻ hợp lệ, nhưng `npm run build` thất bại vì thiếu file `tsconfig.json`; hoặc pipeline chạy xanh nhưng Kubernetes Deployment yêu cầu container đặc quyền, trái chính sách nền tảng. Cả hai trường hợp đều cho thấy **render thành công không đồng nghĩa dự án có thể sử dụng và đủ điều kiện vận hành**.

Project template cần được kiểm tra ở ba thời điểm riêng:

1. **Trước khi phát hành template:** đội nền tảng render các tổ hợp đầu vào đại diện, chạy build/test và kiểm tra policy trên những repository thử nghiệm.
2. **Trong mỗi lần tạo dự án:** scaffolder xác thực đầu vào, render, kiểm tra những thuộc tính bắt buộc và áp chính sách trước khi cấp tài nguyên.
3. **Sau khi tạo repository:** CI của chính repository tiếp tục xác minh ứng dụng mỗi lần code hoặc dependency thay đổi; control plane thực thi lại các chính sách có ảnh hưởng đến tài nguyên.

Mục tiêu không phải chạy tất cả phép kiểm tra ở mọi bước, mà là **đặt mỗi kiểm tra ở nơi phát hiện lỗi sớm, đáng tin và có khả năng chặn hành động không phù hợp**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế chuỗi kiểm định từ schema, render, cấu trúc file đến build, test, policy và integration.
- Tạo bộ fixture để kiểm thử project template với những tổ hợp đầu vào hợp lệ và không hợp lệ.
- Kiểm chứng repository được sinh bằng công cụ build/test thực của stack.
- Phân biệt kiểm tra policy tĩnh trong CI với quyền và chính sách thực thi khi provisioning/deploy.
- Thiết kế trạng thái thất bại, kết quả kiểm định, retry và trách nhiệm sửa lỗi.
- Đo chất lượng template bằng tỷ lệ build xanh, lỗi chính sách và thời gian đến lần chạy đầu tiên.

## 2. Phân biệt các cấp chất lượng và nơi thực thi

Một vòng kiểm tra hoàn chỉnh thường có nhiều cổng nối tiếp. Mỗi cổng chứng minh một khía cạnh khác nhau của “dự án sẵn sàng”.

| Lớp | Câu hỏi cần trả lời | Công cụ hoặc cách kiểm chứng | Khi nào chạy |
| --- | --- | --- | --- |
| Hợp đồng đầu vào | Tên, owner, workload, environment có hợp lệ? | JSON Schema + semantic validation | Form/API và tạo dự án |
| Render | Biến có thay đúng, file bắt buộc có đủ? | Render smoke test, tree inspection | Template PR và tạo dự án |
| Cú pháp/cấu trúc | YAML, JSON, IaC, workflow, metadata đọc được? | Parser, schema validator, lint | Template PR, CI |
| Build | Mã có compile/package được từ checkout sạch? | `npm ci`, `npm run build` hoặc tương đương | Template PR, CI của repo |
| Test | Hành vi khởi tạo có đúng? | Unit, contract, integration, smoke test | Template PR, CI, sandbox |
| Security/supply chain | Artifact có bí mật, lỗ hổng, dependency không tin cậy? | Secret scan, SCA, SBOM, signature/provenance | Template PR, CI phát hành |
| Policy | Repository, CI, workload có đáp ứng guardrail? | Policy-as-code + provider/admission check | Trước provisioning, CI, deploy |
| Tích hợp | Repo/catalog/pipeline/tài nguyên có kết nối đúng? | Sandbox end-to-end và API readback | Test phát hành, sau provisioning |
| Vận hành | Service start, health và telemetry hoạt động? | Runtime smoke, metrics/log/trace check | Sandbox và môi trường dev |

Có thể hình dung chuỗi kiểm định như sau:

~~~mermaid
flowchart TD
    A[Template PR hoặc Create Project] --> B[Validate input & identity]
    B --> C[Render skeleton]
    C --> D{File + schema hợp lệ?}
    D -->|Không| X[FAIL: báo lỗi và ngừng]
    D -->|Có| E[Build + unit / integration test]
    E --> F{Test đạt?}
    F -->|Không| X
    F -->|Có| G[Static security + policy check]
    G --> H{Policy đạt?}
    H -->|Không| X
    H -->|Có| I[Provision với authorization / quota]
    I --> J[Readback provider + runtime smoke]
    J --> K{Đạt output contract?}
    K -->|Có| L[READY]
    K -->|Không| M[PARTIAL_FAILURE / hướng khôi phục]
~~~

Sơ đồ là **luồng logic**, không bắt buộc triển khai đồng bộ toàn bộ build trước mọi yêu cầu tạo repo. Ví dụ một scaffolder có thể dựa vào bản template đã qua kiểm thử phát hành, chỉ render/validate trong lúc tạo, rồi để pipeline của repo mới chạy build thật. Hợp đồng phải nói rõ trạng thái `READY` có bao gồm **first green build** hay chỉ chứng minh repo và tích hợp bắt buộc đã được cấu hình.

## 3. Định nghĩa đầu ra bắt buộc và tiêu chí nghiệm thu

Trước khi viết test, cần biết project template cam kết tạo những gì. Đội nền tảng nên quản lý **output contract** theo từng loại workload và template version.

Ví dụ HTTP service `orders-api`:

| Hạng mục | Artifact hoặc trạng thái mong đợi | Điều kiện đạt |
| --- | --- | --- |
| Mã ứng dụng | `src/`, entry point, health handler | Compile; start và phản hồi health request |
| Kiểm thử | `test/`, script test | Chạy từ checkout sạch, exit code 0 |
| Dependency | `package.json`, `package-lock.json` | `npm ci` hoàn thành, lockfile nhất quán |
| Container | `Dockerfile`, `.dockerignore` | Build image được; không chạy mặc định với root nếu policy cấm |
| CI | `.github/workflows/ci.yml` | YAML/workflow hợp lệ, chỉ gọi scripts tồn tại |
| Triển khai | `deploy/` hoặc module được version hóa | Manifest/IaC hợp lệ, vượt qua policy tương ứng |
| Catalog | `catalog-info.yaml` | Đúng schema, owner tồn tại, entity đăng ký được |
| Quan sát | Instrumentation và cấu hình hợp lệ | Cùng `service.name`; smoke test phát tín hiệu khi yêu cầu |
| Tài liệu | `README.md`, hướng dẫn vận hành | Lệnh hướng dẫn khớp với repo được sinh |
| Nguồn template | `template.lock.yaml` hoặc metadata tương đương | Ghi template version không nhạy cảm |

Điều kiện nghiệm thu phải **định lượng hoặc kiểm chứng được**. “Có file pipeline” yếu hơn “pipeline parse thành công, gọi script có thật và một lần chạy kiểm định xanh”. “Có catalog YAML” khác với “entity đã xuất hiện trong catalog với đúng owner”.

Không đòi mọi workload có artifact không phù hợp. Library có thể không có Deployment; background worker không nhất thiết có HTTP health endpoint; worker cần test retry/idempotency và queue metrics. Output contract nên công bố file **bắt buộc**, **có điều kiện** và **không áp dụng**.

### Ba tập điều kiện cần tách

- **Acceptance của template release:** chất lượng skeleton cho mọi tổ hợp được hỗ trợ.
- **Acceptance của một operation tạo dịch vụ:** tài nguyên, owner, link và trạng thái đã cấp phát theo hợp đồng.
- **Acceptance của service runtime:** build hiện tại, health, policy admission và telemetry khi chạy thực tế.

Nếu gộp ba tập vào một cờ “success”, đội nền tảng sẽ khó biết lỗi do generator, pipeline, catalog hay ứng dụng sau khi người dùng chỉnh sửa.

## 4. Dựng bộ fixture kiểm thử template

Một template có tham số: `serviceName`, `ownerTeam`, `workloadKind`, `visibility`, `dataClassification`, `deploymentTarget`. Chỉ render một input “happy path” dễ bỏ sót những nhánh có điều kiện.

### Ví dụ fixture đầu vào hợp lệ

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "parameters": {
    "serviceName": "orders-api",
    "displayName": "Orders API",
    "ownerTeam": "group:default/team-checkout",
    "dataClassification": "internal",
    "visibility": "private",
    "deploymentTarget": "kubernetes",
    "region": "ap-southeast-1"
  }
}
~~~

Đây là dữ liệu **minh họa**, không khẳng định tổ chức hỗ trợ region hay template version này. Fixture thực tế phải dùng các giá trị mà môi trường kiểm thử cấp quyền.

Nên có các nhóm fixture:

| Nhóm | Input ví dụ | Kết quả mong đợi |
| --- | --- | --- |
| Đường chuẩn | `orders-api`, owner hợp lệ, triển khai dev | Render, build, test và policy đạt |
| Tối giản | Deploy target `none`, trường tùy chọn bỏ trống | Không sinh manifest không dùng |
| Ranh giới | Tên dài đúng mức tối đa, ký tự Unicode ở display name | Canonical slug đúng quy tắc, text được escape |
| Sai cú pháp | `Orders_API`, path `../x`, unknown field | Từ chối trước render với lỗi theo field |
| Sai tham chiếu | Owner group không tồn tại | Từ chối bằng semantic validation |
| Không được phép | Caller tạo dự án cho đội khác | Từ chối bằng authorization |
| Vượt quota | Tạo yêu cầu hạ tầng vượt hạn mức | Từ chối bằng policy/quota |
| Trùng tên | Hai request cùng slug/scope | Chỉ một reservation thành công |
| Retry | Cùng idempotency key/payload | Cùng operation, không tạo tài nguyên thứ hai |
| Lỗi một phần | Repo tạo được, catalog đăng ký lỗi | Giữ repo; báo trạng thái và bước retry |

**Không cần kiểm tra toàn bộ tích Descartes** của mọi tham số. Hãy dùng pairwise hoặc risk-based testing: đảm bảo những cặp có ảnh hưởng đến cấu hình/security (data classification × visibility, workload × deployment target, runtime × CI workflow) có đại diện; tăng độ phủ khi lỗi thực tế chỉ ra tổ hợp chưa được kiểm chứng.

### Đảm bảo kết quả render tái lập

Để test ổn định, cố định template version, input, phiên bản công cụ, clock/timestamp nếu có trong artifact, dependency được lock và seed khi sinh dữ liệu giả. Tránh snapshot chứa URL/ID ngẫu nhiên từ provider thật.

Nếu file chứa giá trị thời gian hoặc random ID bắt buộc, so sánh **hình dạng và invariant** thay vì ép trùng byte với bản snapshot. Ví dụ kiểm tra URL đúng loại, ref đúng owner, revision có định dạng hợp lệ và không trùng nơi không được phép.

## 5. Kiểm tra file sau render: nhanh, cụ thể và không gây tác dụng phụ

Đây là lớp test dễ chạy nhất và nên chặn sớm lỗi của generator. Nội dung cần xác nhận cả **sự tồn tại**, **định dạng**, **quan hệ giữa file**, **an toàn đường dẫn** và **việc thay placeholder**.

### Những kiểm tra nên có

1. Các file được yêu cầu theo output contract đều tồn tại và không rỗng ở chỗ bắt buộc.
2. Không còn token placeholder như `{{ serviceName }}`, `__OWNER__` hoặc biến renderer chưa thay.
3. Mọi file nằm dưới output root cho phép; không có path traversal, symlink thoát workspace hoặc tên file bị cấm.
4. JSON/YAML/TOML/HCL được parse bằng công cụ/schema tương ứng; file cấu hình không mâu thuẫn.
5. `package.json`, lockfile và lệnh được tham chiếu trong pipeline/README nhất quán.
6. Catalog component, image, metric `service.name` và tên repository ánh xạ từ cùng canonical slug.
7. Không có secret, token, khóa riêng hoặc dữ liệu nhạy cảm trong nội dung sinh ra.
8. File không vô tình chứa shell expression hoặc nội dung có thể bị thực thi do đầu vào được render sai ngữ cảnh.

Lưu ý: một biểu thức như `${{ github.sha }}` trong GitHub Actions là **cú pháp hợp lệ của pipeline**. Test phát hiện placeholder chưa render phải biết phạm vi engine của template, để tránh gắn nhãn nhầm những biểu thức runtime hợp lệ.

### Minh họa một phép kiểm tra cấu trúc

~~~typescript
// Pseudocode kiểm định cây file sau render; không phụ thuộc framework cụ thể.
async function verifyGeneratedProject(root: string, contract: OutputContract) {
  assertAllFilesInsideRoot(root);
  assertRequiredPaths(root, contract.requiredFiles);
  assertNoUnresolvedScaffolderTokens(root, contract.templateSyntax);
  assertNoSensitiveValues(root);

  const packageJson = readJson(root, "package.json");
  assertHasScripts(packageJson, ["lint", "test", "build"]);
  assertLockfileMatchesManifest(root);

  const ci = readYaml(root, ".github/workflows/ci.yml");
  assertCiCallsExistingScripts(ci, packageJson.scripts);
  assertCiPermissions(ci, { contents: "read" });

  const catalog = readYaml(root, "catalog-info.yaml");
  assertEqual(catalog.metadata.name, contract.serviceName);
  assertEqual(catalog.spec.owner, contract.ownerRef);
}
~~~

Hàm trên là **pseudocode** để biểu đạt invariant; các hàm như `assertAllFilesInsideRoot` cần xử lý đường dẫn canonical và symlink thực sự. Không coi việc tìm chuỗi bằng regex là đủ để kiểm định YAML, GitHub Actions hay manifest Kubernetes.

### Snapshot/golden tests có giới hạn nào?

Snapshot hữu ích để phát hiện file bị thay ngoài ý muốn, nhưng test chỉ so toàn bộ nội dung dễ bị nhiễu bởi whitespace, formatter và version của generator. Kết hợp snapshot với kiểm tra ngữ nghĩa: field catalog khớp owner, quyền CI đúng, health endpoint có, policy không bị tắt. Khi thay snapshot, reviewer cần hiểu **vì sao hành vi đã đổi**; không duyệt hàng loạt ảnh chụp mới mà bỏ qua khác biệt.

## 6. Kiểm định build trên repository được sinh

Mục tiêu của build test là chứng minh một developer có thể checkout repo mới, cài dependency qua lộ trình chuẩn và tạo artifact mà không cần chỉnh sửa thủ công.

Với dự án Node.js/TypeScript, một chuỗi kiểm chứng thường gồm:

~~~bash
# Chạy trong thư mục repo ĐÃ RENDER, với công cụ/runtime đã pin.
npm ci
npm run lint
npm test
npm run build
~~~

Template cần sinh đủ `package.json`, `package-lock.json`, `tsconfig.json`, các script tương ứng, file nguồn và test. `npm ci` chỉ thành công khi manifest/lockfile phù hợp; đó là lợi thế của test từ checkout sạch, thay vì `npm install` có thể tự cập nhật lockfile và che lỗi generator.

### Build/test cần khớp stack

| Loại project | Kiểm định tham khảo | Điểm lưu ý |
| --- | --- | --- |
| Node.js/TypeScript | `npm ci`, lint, unit test, `tsc` hoặc bundler | Pin Node và package manager phù hợp |
| Java/Gradle | Build + test qua wrapper đã kiểm duyệt | Không giả định máy runner có Gradle toàn cục |
| Java/Maven | Maven wrapper, test và package | JDK/toolchain và repository artifact |
| Python | Tạo environment, cài package theo lock, test, build wheel | Pin interpreter, kiểm tra sdist/wheel |
| Go | `go test ./...` và `go build ./...` | Module dependency và toolchain version |
| Container | Build image trong môi trường cô lập, kiểm tra metadata | Base image, user, architecture, provenance |
| Terraform/IaC | Format, init/validate, plan trong sandbox có quyền | Không apply vào tài nguyên thật ở vòng unit test |

Đây là các **lộ trình ví dụ**, cần điều chỉnh theo các runtime còn được đội nền tảng hỗ trợ. Không chạy workflow bằng toolchain “có sẵn trên máy developer” mà không khai báo version: template sẽ sinh dự án khó tái lập.

### Build trong môi trường sạch

Một test chỉ chạy được trên máy người soạn template có thể đã phụ thuộc vào global package, file `.env`, cache hoặc credential cũ. Runner test nên có image/toolchain được quản lý; cài dependency từ nguồn được phê duyệt; loại bỏ file ngoài repository và không cấp quyền production.

Khi cần kết nối dependency thật (database, message queue), nên chạy test containers/service containers tạm thời hoặc sandbox riêng. Phần unit test phải chạy độc lập với tài nguyên production.

## 7. Kiểm thử hành vi của ứng dụng được sinh

Build xanh chỉ chứng minh mã có thể biên dịch/đóng gói. Template cần cung cấp **hành vi tối thiểu dùng được ngay**: entry point, health/readiness phù hợp, cấu hình validation, shutdown an toàn và kết nối telemetry khi được yêu cầu.

### Các mức kiểm thử

- **Unit test:** cấu hình parse đúng, handler trả kết quả kỳ vọng, lỗi đầu vào được xử lý.
- **Contract test:** API/SDK hoặc interface do template hứa hẹn tuân theo schema/format.
- **Integration test:** ứng dụng kết nối các dependency được dựng trong sandbox; xác nhận cấu hình endpoint, credential ngắn hạn và retry.
- **Runtime smoke test:** khởi động binary/container đã build, kiểm tra health và shutdown.
- **Observability smoke:** gửi một request rồi xác nhận metric/span/log có identity đúng, không chứa bí mật.

Ví dụ ma trận cho HTTP template:

| Tình huống | Điều kiện đạt |
| --- | --- |
| Khởi động với config tối thiểu hợp lệ | App chạy và trả status healthy |
| Thiếu biến cấu hình bắt buộc | App báo lỗi dễ hiểu, không in secret |
| Request đến `GET /healthz` | Trả HTTP 200 khi sẵn sàng theo hợp đồng |
| Shutdown theo tín hiệu | Ngừng nhận request và hoàn tất graceful shutdown |
| Downstream không kết nối được | Trả lỗi phù hợp, log có correlation |
| Một request thử nghiệm | Thấy `service.name=orders-api` trong tín hiệu telemetry |

Không đánh đồng **liveness** với **readiness**. Một dịch vụ có thể còn chạy nhưng chưa sẵn sàng nhận traffic do thiếu kết nối quan trọng; những probe này phải phản ánh nhu cầu thật của workload. Với background worker, bài smoke test nên kiểm tra xử lý message, idempotency, retry và hành vi khi shutdown, thay vì ép có endpoint HTTP.

### Ví dụ BDD cho template

~~~text
Given: node-http-service@2.1.0 đã render với serviceName=orders-api
When:  cài dependency từ lockfile và chạy build/test
Then:  mọi lệnh được README/CI tham chiếu đều có script tương ứng
And:   test cơ bản và build hoàn thành
When:  chạy artifact trong sandbox với cấu hình tối thiểu hợp lệ
Then:  health endpoint đáp ứng theo hợp đồng
And:   ứng dụng gắn định danh orders-api vào telemetry
~~~

Không dùng test “`assert(true)`” hoặc test chỉ xác nhận có một file `app.ts` để chứng minh dự án chạy được. Test có giá trị phải bao phủ hành vi người dùng thật sẽ gặp sau khi bấm Create service.

## 8. Kiểm tra chính sách: điều gì phải được chặn?

**Policy check** là phép đối chiếu artifact hoặc yêu cầu tạo tài nguyên với quy tắc bảo vệ mà tổ chức công bố. Nó bổ sung cho build/test: mã compile thành công vẫn có thể vi phạm quyền truy cập, phân loại dữ liệu, cấu hình bảo mật hoặc ngân sách.

Những lớp policy phổ biến trong IDP:

| Phạm vi | Ví dụ quy tắc | Nơi thực thi đáng tin cậy |
| --- | --- | --- |
| Quyền tạo dịch vụ | Người gọi được phép tạo cho `ownerTeam` | Backend/API authorization |
| Repository | Dữ liệu `confidential` không được tạo public repo | Self-service API + Git host policy |
| Branch/CI | Nhánh chính cần checks và review bắt buộc | Git host branch/ruleset |
| CI token | Verify job chỉ có quyền tối thiểu | Workflow lint + CI provider enforcement |
| Container | Không privileged, không chạy bằng quyền root theo policy | Image scan + admission policy |
| Hạ tầng | Chỉ region/instance class được cho phép, đủ quota | Policy engine + provisioning backend |
| Network | Giới hạn ingress/egress; không mở public không cần thiết | IaC checks + network/admission controls |
| Data/logging | Không đưa secret và PII ra telemetry | Code review, test, collector/policy |
| Catalog | Entity có owner tồn tại và lifecycle hợp lệ | Catalog validation + API readback |
| Chi phí | Request/limit và ngân sách của đội phù hợp | Quota, policy, cost controls |

**Điểm phân biệt trọng yếu:** một CI job cảnh báo policy giúp developer sửa nhanh nhưng **không thay thế** việc từ chối ở nơi có quyền tạo/sửa tài nguyên. Nếu ai đó tắt check trong file repo, backend vẫn phải xác thực quyền; admission controller hoặc provider vẫn phải chặn cấu hình trái policy ở bước áp dụng.

### Ví dụ kiểm tra Kubernetes Deployment bằng policy-as-code

Dưới đây là ví dụ **Rego v1 minh họa** cho cấu trúc Deployment đã được parse thành JSON. Policy từ chối container yêu cầu `privileged: true`:

~~~rego
package idp.kubernetes

import rego.v1

deny contains msg if {
  input.kind == "Deployment"
  some c in input.spec.template.spec.containers
  c.securityContext.privileged == true
  msg := sprintf("Container %s yêu cầu privileged=true", [c.name])
}
~~~

Nếu container bỏ trống `securityContext.privileged`, quy tắc trên **không tự yêu cầu field tồn tại**. Tổ chức có thể cần thêm policy bắt buộc `allowPrivilegeEscalation: false`, `runAsNonRoot`, seccomp, capabilities hoặc các quyền khác tùy môi trường. Rego là ngôn ngữ được dùng trong một số hệ thống OPA; hệ thống của tổ chức phải xác định phiên bản, input shape và cách nạp policy trước khi chạy kiểm thử.

Một phép kiểm định trong CI có thể được tổ chức bằng công cụ phù hợp như Conftest, Gatekeeper/Kyverno policies, Terraform plan policy hoặc cơ chế kiểm tra của cloud provider. Chọn công cụ theo **artifact đích** và vị trí enforcement, không cố dùng một parser cho mọi định dạng.

### Ba thời điểm thực thi policy

1. **Trước render/provision:** kiểm tra caller, owner, template version, region/quota và phân loại dữ liệu; từ chối yêu cầu chưa hợp lệ.
2. **Trên artifact đã render:** scan CI/IaC/manifest/container, báo rule, file, dòng và cách sửa trước khi tạo tài nguyên.
3. **Khi áp dụng ở hệ thống đích:** provider, Git host, Kubernetes admission hoặc cloud IAM xác thực lại trạng thái thực tế, kể cả khi file đã từng qua CI.

Ở bước ba, cần xử lý **TOCTOU** (time-of-check to time-of-use): tên, quota hoặc quyền có thể thay đổi giữa lúc preview và lúc tạo. Backend dùng reservation/authorization tại thời điểm thao tác; CI pass hôm qua không phải giấy phép dùng tài nguyên hôm nay.

## 9. Bảo vệ supply chain và dữ liệu khi chạy kiểm định

Khi test repository được sinh, runner có thể tải package từ mạng, thực thi install script và chạy mã chưa được tin cậy. Điều này cần có mô hình bảo mật riêng, nhất là nếu tổ chức cho phép cộng tác ngoài nhóm.

### Các loại kiểm tra cần phối hợp

- **Secret scanning:** chặn token, khóa riêng, mật khẩu thật trong file sinh, lịch sử commit hoặc artifact test.
- **SCA/dependency scan:** theo dõi lỗ hổng và license policy trong dependency lockfile; quyết định chặn dựa trên rủi ro và ngưỡng đã công bố.
- **SAST:** kiểm tra mẫu lỗi ở source; dùng như tín hiệu chứ không thay thế review và runtime policy.
- **IaC/container scan:** phân tích manifest, Dockerfile, base image, tài nguyên và quyền.
- **SBOM/provenance:** ghi danh sách thành phần và nguồn gốc artifact khi phát hành theo yêu cầu của tổ chức.
- **Artifact integrity:** tag được kiểm soát, hash/digest bất biến; deploy đúng artifact đã kiểm định.

Một pipeline có thể có **false positive**. Quy trình ngoại lệ nên yêu cầu rule ID, lý do, owner, người duyệt, phạm vi và thời hạn hết hiệu lực; không cho phép tắt toàn bộ bộ kiểm tra bằng một biến môi trường không được giám sát.

### Nguyên tắc chạy kiểm định an toàn

- Chạy build/test của pull request trong runner cô lập, quyền tối thiểu, không đưa secret production hoặc write token vào job kiểm định.
- Pin runtime, actions, base image và dependency theo cơ chế phù hợp; với GitHub Actions dùng commit SHA đã phê duyệt khi đưa vào thực tế.
- Phân tách pipeline verify với pipeline publish/deploy, chỉ cấp quyền OIDC/registry cho job và môi trường đã được bảo vệ.
- Kiểm soát egress và quyền truy cập registry để hạn chế dependency confusion hoặc tải mã từ nguồn chưa tin cậy.
- Bảo vệ log, test report và artifact khỏi dữ liệu nhạy cảm; sanitize dữ liệu người dùng trước khi render vào shell/YAML.
- Dùng image/runner chuẩn và xóa workspace tạm theo chính sách sau test.

Không cho caller truyền tùy ý command, URL template source hoặc script để CI chạy với credential của nền tảng. Nếu có script plugin mở rộng, cần chính sách trust, sandbox và giới hạn quyền rõ ràng.

## 10. Tổ chức pipeline kiểm định template và repository tiêu thụ

Có **hai pipeline khác nhau** với mục đích bổ trợ:

- **Template CI:** chạy khi đội nền tảng sửa skeleton/generator hoặc component dùng chung. Nó render các fixture, kiểm tra mọi file và build/test output thử nghiệm.
- **Service CI:** được tạo/đăng ký cho từng repository ứng dụng. Nó kiểm tra thay đổi mã của đội sản phẩm, sử dụng workflow hoặc công cụ nền tảng được version hóa.

Một lỗi thường gặp là template CI chỉ test mã của generator (ví dụ unit test thay placeholder) nhưng **không build repository sau render**; test như vậy bỏ sót script, lockfile, config và dependency thực tế.

### Ví dụ job trong Template CI

~~~text
template-ci
  |
  +-- schema-and-parameter-tests
  |     +-- valid/invalid fixtures
  |     +-- reserved names / authorization mocks
  |
  +-- render-matrix
  |     +-- render HTTP service, deploy=none
  |     +-- render HTTP service, deploy=kubernetes
  |     +-- render worker, queue target (nếu được hỗ trợ)
  |
  +-- generated-output-lint
  |     +-- parse YAML/JSON/catalog/CI
  |     +-- unresolved placeholders / path-safety / secrets
  |
  +-- generated-project-build
  |     +-- clean install + lint + unit test + build
  |     +-- runtime smoke (sandbox)
  |
  +-- generated-policy-check
  |     +-- CI permissions + IaC/container policy
  |     +-- required metadata / ownership
  |
  +-- publish-template-version
        +-- chỉ khi các cổng bắt buộc đạt và được phê duyệt
~~~

Luồng trên có thể chạy song song những job độc lập, nhưng **phát hành template** phải phụ thuộc vào tập kết quả bắt buộc. Dữ liệu test có quyền tạo tài nguyên thật nên tách khỏi job untrusted PR và chỉ chạy theo chính sách cho những revision đã được tin cậy.

### Ví dụ workflow verify được sinh trong repository

Ví dụ GitHub Actions dành cho repo Node.js, nơi skeleton chắc chắn sinh `package-lock.json`, `.nvmrc` và các scripts tương ứng:

~~~yaml
name: Verify generated service
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - name: Install from lockfile
        run: npm ci
      - name: Lint
        run: npm run lint
      - name: Unit tests
        run: npm test
      - name: Build
        run: npm run build
~~~

`actions/checkout@v4` và `actions/setup-node@v4` mang tính minh họa; workflow production nên pin bằng **commit SHA được đội nền tảng phê duyệt** và nâng cấp có kiểm thử. Nếu công ty dùng reusable workflow, template có thể sinh một file mỏng gọi workflow chung ở revision bất biến, với kiểm thử contract giữa caller và called workflow.

**Không nên cấp token có quyền triển khai hoặc registry credential cho job verify** vì code từ pull request có thể chưa được tin cậy. Các bước publish cần chạy sau điều kiện merge/approval phù hợp, được provider bảo vệ và có kiểm tra policy riêng.

## 11. Kiểm thử policy phủ định và những lỗi thường bị bỏ sót

Một bộ kiểm thử tốt không chỉ chứng minh input hợp lệ được nhận, mà còn chứng minh cấu hình nguy hiểm bị **từ chối đúng lý do**.

| Tình huống | Kỳ vọng |
| --- | --- |
| Deployment có `privileged: true` | Policy từ chối và chỉ rõ container/rule |
| Container chạy root khi môi trường cấm | Policy từ chối theo chuẩn tương ứng |
| Secret thật xuất hiện trong YAML/README | Secret scan chặn phát hành template |
| CI job verify có `contents: write` không cần thiết | Policy/workflow lint từ chối |
| Image không thuộc registry được duyệt | Kiểm tra policy chặn trước deploy |
| Repo `public` nhưng `dataClassification=confidential` | Backend từ chối trước khi tạo |
| `catalog-info.yaml` thiếu owner | Catalog schema/semantic validation báo lỗi |
| `ownerTeam` bị mạo nhận | Authorization từ chối dù schema hợp lệ |
| Đổi flag bỏ kiểm tra security của pipeline | Rule bắt buộc không thể bị tắt từ repo ứng dụng |
| Tên có `../` hoặc ký tự điều khiển | Validation/path safety từ chối trước render |
| Fixture có shell metacharacters trong description | Renderer escape thành dữ liệu, không thực thi |
| Registry/module dùng ref không tồn tại | Build/init fail với thông báo liên quan version |

**Lưu ý tính đầy đủ của rule:** một rule từ chối `privileged: true` không tự chứng minh container an toàn. Có thể cần những rule khác về user, capability, seccomp, network, provenance và quyền deploy. Tương tự, pass secret scanning không chứng minh repo không chứa mọi dữ liệu nhạy cảm. Mỗi cổng có phạm vi rõ và phải được kết hợp phù hợp với loại service.

### Test idempotency và xử lý cạnh tranh

Hai request có thể cùng thấy tên `orders-api` còn trống khi preview. Backend cần thao tác đặt giữ chỗ mang tính nguyên tử hoặc unique constraint ở scope phù hợp; CI test cần mô phỏng hai request đồng thời và xác minh **chỉ một** operation nhận được định danh.

Retry với cùng idempotency key + payload phải trả cùng operation ID hoặc kết quả, không tạo thêm repo. Retry dùng key cũ nhưng payload khác phải báo conflict. Lỗi xảy ra sau khi tạo repo phải giữ trạng thái thực tế, không trả “template invalid” chung chung.

## 12. End-to-end verification trong sandbox

Để chứng minh template tạo được một dịch vụ có thể dùng thật, cần chạy thử tích hợp với Git host, service catalog, CI provider và provisioning API. Vì các bước này có tác dụng phụ, chỉ dùng **sandbox hoặc tenant chuyên kiểm thử**, quota, danh tính riêng và chính sách dọn dẹp đã định nghĩa.

### Quy trình integration test tham khảo

1. Chọn fixture hợp lệ với tên duy nhất trong namespace sandbox.
2. Gọi self-service API bằng danh tính test có quyền tối thiểu.
3. Nhận `operationId`, theo dõi state transition và đợi trạng thái kết thúc theo timeout hữu hạn.
4. Truy cập repo bằng URL thật từ provider; clone bằng credential test được giới hạn.
5. Xác nhận chính sách repository, pipeline và artifact không cần quyền cao hơn phạm vi đã cho.
6. Kiểm tra entity catalog đọc lại được với owner và link đúng.
7. Nếu được cấp workload dev, kiểm tra deployment status, health và telemetry cơ bản.
8. Lưu báo cáo pass/fail có mã lỗi, component/version và artifact test đã làm sạch dữ liệu.
9. Dọn tài nguyên theo quy trình sandbox, chỉ khi chắc chắn ownership và phạm vi dọn dẹp.

Có thể dùng các điều kiện chờ có timeout/retry hợp lý cho provider eventual consistency: catalog index chưa cập nhật ngay không nhất thiết là lỗi cuối cùng. Tuy nhiên, việc chờ quá lâu không hạn chế cũng là lỗi chất lượng; phải đặt deadline và trả trạng thái cụ thể.

### Không nhầm “tạo được” với “bàn giao được”

| Cột mốc | Kết quả cần xác minh |
| --- | --- |
| `RENDERED` | File đầy đủ, parse/build/policy ban đầu đạt |
| `REPOSITORY_CREATED` | Repo tồn tại, đúng quyền và revision |
| `PIPELINE_CONFIGURED` | Workflow được ghi nhận, được quyền chạy theo hợp đồng |
| `CATALOG_REGISTERED` | Entity thực sự có thể truy vấn |
| `DEPLOYED_DEV` | Workload đã được tạo đúng đích, khi có yêu cầu |
| `RUNTIME_VERIFIED` | Health và tín hiệu vận hành được quan sát |
| `READY` | Điều kiện bàn giao đã cam kết được đáp ứng |

Nếu một template không yêu cầu triển khai dev, nó không cần `DEPLOYED_DEV` để đánh dấu `READY`. Cần công bố **định nghĩa trạng thái theo template** và tránh quảng cáo hoàn tất những bước không có thật.

## 13. Xử lý kết quả test và thất bại một phần

Đối với developer, thông báo `Something went wrong` không đủ để tự khắc phục. Mỗi check nên báo **tên cổng**, **đối tượng liên quan**, **rule hoặc mã lỗi**, **thao tác sửa**, và **liên kết tới log đã được làm sạch**.

Ví dụ lỗi có cấu trúc:

~~~json
{
  "operationId": "op-8127",
  "status": "VALIDATION_FAILED",
  "check": "generated-policy-check",
  "ruleId": "K8S_DENY_PRIVILEGED",
  "file": "deploy/base/deployment.yaml",
  "message": "Container api có privileged=true",
  "remediation": "Bỏ privileged và dùng security context chuẩn",
  "retryable": false
}
~~~

Đây là **định dạng API minh họa**, không phải schema chuẩn của một IDP cụ thể. Mã lỗi, file và hướng dẫn nên nhất quán trong CLI, portal và API; không trả nội dung secret hoặc payload nhạy cảm trong lỗi.

### Phân loại lỗi để quyết định hành động

| Loại thất bại | Ví dụ | Hành động đúng |
| --- | --- | --- |
| `INVALID_INPUT` | Slug sai regex hoặc owner không hợp lệ | Người dùng chỉnh form, không provisioning |
| `RENDER_FAILED` | Placeholder không được cung cấp | Đội nền tảng sửa template/generator |
| `BUILD_FAILED` | Script hoặc lockfile không nhất quán | Chặn template release; cung cấp log đã làm sạch |
| `POLICY_DENIED` | Repo public trái phân loại dữ liệu | Từ chối; giải thích rule và yêu cầu có thể sửa |
| `PROVIDER_TRANSIENT` | Git/catalog API timeout | Retry có giới hạn và idempotency |
| `PARTIAL_FAILURE` | Repo đã tạo, catalog lỗi | Giữ output thành công, retry bước còn thiếu |
| `RUNTIME_FAILED` | Container crash hoặc readiness fail | Giữ trạng thái chính xác và cung cấp log/dashboard |

**Không rollback mù quáng** sau khi đã tạo repository hoặc resource. Một repo có thể chứa commit do developer thêm ngay khi được cấp; xóa tự động sẽ gây mất dữ liệu. Cơ chế bù trừ chỉ áp dụng khi có bằng chứng tài nguyên do operation tạo ra, chưa được người dùng tiếp quản và đã được cho phép dọn dẹp.

Một hệ thống đáng tin cậy lưu kết quả từng bước cùng `operationId`, template version và resource identifiers; chỉ retry bước cần thiết. Thông tin này cũng phục vụ audit, support và kiểm tra chất lượng template sau phát hành.

## 14. Quy trình phát hành template có cổng chất lượng

Đội nền tảng nên vận hành template như một sản phẩm có owner, version, changelog và pipeline release. Mọi thay đổi cấu trúc dự án, dependency, workflow hoặc policy đều có thể tác động nhiều repo được sinh trong tương lai.

### Một quy trình phê duyệt điển hình

~~~mermaid
flowchart LR
    A[PR sửa template] --> B[Review owner / security khi cần]
    B --> C[Render fixture matrix]
    C --> D[Build + unit/integration tests]
    D --> E[Security + policy gates]
    E --> F[Canary tạo repo sandbox]
    F --> G{Đạt acceptance?}
    G -->|Không| H[Fix và chạy lại]
    H --> C
    G -->|Có| I[Release template version]
    I --> J[Portal chỉ định version hỗ trợ]
~~~

Nên ghi version của cả template và **các thành phần được tham chiếu** như reusable workflow, package, Terraform module hoặc chart. Nếu template mới dùng version của dependency cũ, kiểm thử có thể pass hôm nay nhưng bỏ lỡ bản vá security. Vì vậy vừa cần pin/version để tái lập, vừa cần lịch đề xuất nâng cấp.

**Thay đổi tương thích:** thêm tài liệu, sửa log hoặc cải thiện test có thể không làm đổi hợp đồng đầu vào; vẫn cần build/render test. **Thay đổi không tương thích:** đổi tên file script, bỏ input, đổi interface CI/SDK, đổi định danh catalog hoặc naming rule cần version/migration rõ và thông báo cho người dùng.

### Khi nào cần re-test repository đã sinh?

Template mới **không tự cập nhật** những repository cũ. Nhưng các thay đổi ở reusable workflow, SDK, image nền tảng hoặc module IaC có thể làm ảnh hưởng những repo đang tiêu thụ phiên bản đó. Cần xây inventory biết repo nào dùng component/version nào, kiểm thử một cohort đại diện và phát PR nâng cấp có review.

Không nên làm “kiểm tra chính sách để sửa” bằng cách tự ghi đè mọi repository cũ. Đội sản phẩm cần review tác động đến business logic và deployment; đội nền tảng cung cấp automation, hướng dẫn và cơ chế rollback.

## 15. Đo hiệu quả kiểm định và trải nghiệm nhà phát triển

Một IDP tốt không chỉ có nhiều bước kiểm tra, mà giúp developer **phát hiện vấn đề sớm, sửa được và có first green build nhanh**.

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ template release pass | Version đạt cổng / số bản release candidate | Chất lượng kiểm định trước phát hành |
| Tỷ lệ render hợp lệ | Render thành công / yêu cầu hợp lệ | Chất lượng generator/fixture |
| First green build rate | Repo mới có CI xanh đầu tiên / repo tạo thành công | Khả năng dùng ngay của skeleton |
| Time to first green build | Từ repo tạo đến CI xanh đầu tiên | Ma sát developer thực gặp |
| Tỷ lệ policy denied | Yêu cầu bị chặn / yêu cầu hợp lệ, phân theo rule | Cần cải thiện form/default hay rủi ro tăng? |
| False-positive rate | Exception hợp lý / số cảnh báo theo nhóm rule | Độ tin cậy của policy gate |
| Tỷ lệ lỗi một phần | Operation có tài nguyên tạo dở / số operation | Độ tin cậy của workflow cấp phát |
| Recovery time | Từ lỗi đến retry/khắc phục hoàn tất | Khả năng tự phục hồi và hỗ trợ |
| Ticket sau khởi tạo | Số ticket / 100 repo mới | Chất lượng tài liệu, pipeline, thông báo lỗi |

Mỗi metric nên phân theo template ID/version, workload, cổng kiểm định và loại lỗi, với cardinality được kiểm soát. Không dùng email, token hoặc request body làm metric label; log/audit cần phù hợp chính sách bảo mật và retention.

Ví dụ: nếu **render success 99%** nhưng first green build thấp, hãy kiểm tra lockfile, scripts, toolchain và runner CI, thay vì chỉ tối ưu tốc độ scaffolder. Nếu policy denied tập trung vào một mặc định do template sinh, đây là **lỗi của sản phẩm nền tảng** cần sửa tại nguồn, không nên bắt từng developer xin ngoại lệ.

## 16. Tình huống thực hành: kiểm định template tạo `orders-api`

**Bối cảnh:** tổ chức cung cấp `node-http-service@2.1.0`. Developer nhóm Checkout muốn sinh một HTTP service tên `orders-api`, repository private, có CI, catalog và triển khai môi trường dev theo policy.

**Bước 1 — Kiểm tra hợp đồng.** Fixture đầu vào có owner, tên, data classification và deployment target hợp lệ. Backend kiểm tra người gọi có quyền tạo dịch vụ cho đội, quota và tên chưa bị giữ. Test từ chối được owner giả mạo hoặc slug không hợp lệ.

**Bước 2 — Render và kiểm tra cấu trúc.** Generator sinh bộ file dự kiến; kiểm tra placeholder, JSON/YAML, đường dẫn, script, workflow, `catalog-info.yaml`, file telemetry và secret scan. `serviceName` phải là `orders-api` ở repo, catalog và `service.name`.

**Bước 3 — Chạy build/test.** Trong runner sạch, thực hiện `npm ci`, lint, unit test và build. Khởi động artifact trong sandbox, kiểm tra health endpoint và cấu hình sai phải báo lỗi rõ. Test telemetry có thể dùng collector giả hoặc collector sandbox.

**Bước 4 — Kiểm tra policy.** Lint quyền CI; kiểm tra container/IaC, không privileged, registry/network/resource rules phù hợp. Backend xác thực lại visibility, owner, quota tại thời điểm cấp phát; Kubernetes admission/nhà cung cấp cloud tiếp tục enforce khi apply.

**Bước 5 — Integration test.** Tạo repo sandbox, đọc lại repository policy, pipeline và catalog entity; nếu tạo workload dev thì xác nhận health và dấu hiệu telemetry. Dùng operation ID để biết bước nào đang chạy hoặc thất bại.

**Bước 6 — Bàn giao.** Chỉ thông báo trạng thái `READY` khi những điều kiện đã công bố hoàn thành; trả liên kết thực tế đến repo, CI, catalog và tài liệu. Nếu bước catalog lỗi, trả `PARTIAL_FAILURE` kèm repo đã tạo, không yêu cầu tạo project mới với tên khác.

### Checklist nghiệm thu template trước khi công bố

- [ ] Có output contract rõ cho từng loại workload và template version.
- [ ] Fixture bao phủ happy path, input sai, ranh giới và tổ hợp policy có rủi ro.
- [ ] Render không để sót placeholder, không ghi ra ngoài workspace và không sinh secret.
- [ ] JSON/YAML/workflow/catalog/IaC được parse và validate theo schema thực tế.
- [ ] Mọi lệnh README/CI gọi đều tồn tại, dependency lockfile và toolchain nhất quán.
- [ ] Repository sinh từ checkout sạch vượt qua lint, unit test, build và runtime smoke phù hợp.
- [ ] Kiểm tra security, supply chain và policy có rule ID, mức chặn, cách khắc phục.
- [ ] Backend/provisioner và provider/admission thực thi quyền, quota và policy độc lập với CI.
- [ ] Sandbox integration xác minh repo, pipeline, catalog và tài nguyên thực tế.
- [ ] Test tên trùng, idempotency, retry, timeout và trạng thái lỗi một phần.
- [ ] Báo cáo lỗi có ngữ cảnh mà không lộ dữ liệu nhạy cảm.
- [ ] Có version, changelog, compatibility test, canary và chỉ số first green build.

Một project template đạt chuẩn phải chứng minh rằng **nội dung được sinh ra có thể build, được kiểm thử bằng hành vi thực và đáp ứng các chính sách ở đúng điểm thực thi**. Khi tổ chức hóa việc kiểm chứng này trong pipeline phát hành template và CI của từng dịch vụ, Internal Developer Platform mới có thể cung cấp con đường tự phục vụ vừa nhanh, vừa an toàn và đủ đáng tin để mở rộng cho nhiều đội phát triển.
