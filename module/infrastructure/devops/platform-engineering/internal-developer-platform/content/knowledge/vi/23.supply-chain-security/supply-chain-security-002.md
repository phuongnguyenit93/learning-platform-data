# Kiểm tra mã, phụ thuộc và artifact trong quy trình mặc định

## 1. Vì sao kiểm tra bảo mật phải nằm trên đường đi mặc định?

Một developer dùng **Internal Developer Platform (IDP)** để tạo service `orders-api` từ template chuẩn, đưa code lên Git, chạy CI rồi triển khai staging. Pipeline xanh, ứng dụng đã chạy, nhưng vài tuần sau đội bảo mật phát hiện base image có gói lỗi thời, một dependency bắc cầu có lỗ hổng nghiêm trọng và một workflow có quyền ghi repository rộng hơn cần thiết.

Nếu những kiểm tra này chỉ tồn tại trong một tài liệu "nên làm", kết quả sẽ phụ thuộc vào trí nhớ từng developer. Khi hàng trăm service dùng chung template, một sai sót nhỏ có thể được nhân rộng. Ngược lại, nếu pipeline chạy quá nhiều scanner không có chính sách phân loại kết quả, mọi PR có thể bị chặn bởi cảnh báo trùng lặp và đội phát triển sẽ tìm cách né quy trình.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được vận hành như **một sản phẩm nội bộ**: developer tự tạo service, cấp tài nguyên và triển khai qua *golden paths*, với service catalog, template, self-service API, guardrail và đo lường trải nghiệm. Vì vậy, **kiểm tra mã, dependency và artifact** cần trở thành một phần **mặc định, có thể dự đoán và có thể hành động** trong các hành trình ấy.

**Nguyên tắc trung tâm:** kiểm tra **đúng đối tượng, đúng giai đoạn, đúng bằng chứng và đúng mức rủi ro**; mọi kết quả quan trọng đều được gắn vào version/commit/digest cụ thể, có người chịu trách nhiệm và đường khắc phục. Một nhãn "Security PASS" không phải lời bảo đảm phần mềm không có lỗi; nó xác nhận các **điều kiện chính sách đã được đánh giá** với công cụ và bằng chứng có giới hạn rõ.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Vẽ chuỗi kiểm tra mặc định từ source → dependency → build → artifact → deployment.
2. Phân biệt mục tiêu và giới hạn của SAST, secret scanning, SCA, IaC/config checks, image scanning, SBOM và provenance verification.
3. Thiết kế **security gates** theo rủi ro, môi trường và thời điểm mà không làm CI trở nên khó dùng.
4. Định nghĩa quy trình triage, exception, remediation và ownership cho phát hiện mới.
5. Tạo một golden-path pipeline có bằng chứng kiểm chứng được, artifact immutable và release promotion an toàn.
6. Tích hợp kết quả nhất quán qua PR, portal, CLI, API, GitOps và service catalog.
7. Kiểm thử sự cố, đo chất lượng tín hiệu và cải tiến độ tin cậy của quy trình.

## 2. "Mặc định" nghĩa là gì trong Internal Developer Platform?

Trong IDP, **mặc định** không chỉ là cung cấp nút "Scan" tùy chọn. Nó nên có nghĩa rằng khi developer tạo service bằng template được hỗ trợ, những kiểm tra cần thiết đã xuất hiện trong workflow **mà developer không phải tự lắp từng công cụ**.

Một số đặc tính của default security workflow:

- **Tự động gắn vào golden path:** template sinh CI/config tương thích; IDP biết service owner và phân loại môi trường.
- **Kiểm tra ở backend/CI đáng tin:** không chỉ ở portal hoặc máy developer.
- **Có kết quả máy đọc được:** code, status, đối tượng, phiên bản, bằng chứng, remediation.
- **Có ngưỡng và policy theo rủi ro:** khác biệt giữa thử nghiệm tạm thời và production có cơ sở.
- **Không thể bỏ qua dễ dàng:** đổi workflow file hoặc chạy CLI trực tiếp không được bypass bảo vệ ở điểm phát hành/triển khai.
- **Có khả năng sửa:** PR annotation, bản nâng cấp dependency, runbook hoặc đường review ngoại lệ.
- **Có khả năng đối soát:** biết artifact nào thực sự đã được scan, ký, promote và triển khai.
- **Có owner:** platform chịu trách nhiệm pipeline, service owner chịu trách nhiệm code và cập nhật ứng dụng, security định nghĩa risk policy.

### Mặc định không đồng nghĩa giống hệt nhau cho mọi service

| Loại workload | Kiểm tra chung | Kiểm tra bổ sung theo ngữ cảnh |
| --- | --- | --- |
| REST service từ template | Source/SCA/secrets/IaC/image và artifact checks | API security/runtime checks phù hợp |
| Job xử lý batch | Source/SCA/secrets/image và quyền | Data access, scheduled job permission |
| Frontend web | Source/SCA/secrets và build outputs | Client-side dependency, CSP/config |
| IaC repository | Secrets, policy/config, modules và provenance | Blast radius/plan review |
| IDP backend plugin | Source/SCA/artifact integrity, permissions | Plugin sandbox/compatibility |
| Service template | Source/dependencies, hook/output scanning | Kiểm tra repo/CI được sinh ra |
| Integration connector | Source/SCA, secret handling và image | OAuth scope, webhook và egress |

Đừng chạy một loại scanner vô nghĩa với repository không có loại dữ liệu tương ứng, rồi tính "0 findings" như thành công. Chọn kiểm tra từ **inventory và capability metadata**, có rule bắt buộc tối thiểu.

## 3. Trước khi quét: phân biệt mối đe dọa và tài sản cần bảo vệ

Các công cụ scan giải quyết những lớp rủi ro khác nhau. Nếu không có threat model, đội platform dễ dành nhiều tài nguyên cho các chỉ số dễ đếm mà bỏ sót đường chiếm quyền quan trọng.

### Tài sản có thể bị ảnh hưởng

- Source code, package manifest, lockfile và generated repository.
- Build pipeline, runner identity, artifact registry và signing keys.
- Dependencies trực tiếp/bắc cầu, base images, build actions và IaC modules.
- Secrets/token, workload identity và quyền Git/cloud/Kubernetes.
- Artifact thực sự được triển khai cùng provenance, SBOM và attestation.
- Service catalog metadata và lịch sử phiên bản template.
- Production data, downstream services và quyền truy cập của integration.

### Các đường tấn công hoặc sai sót điển hình

| Rủi ro | Bề mặt | Kiểm tra/giảm thiểu chủ yếu |
| --- | --- | --- |
| Mã có lỗi security | Source/logic | SAST, review, tests, threat modeling |
| Token bị commit | Source/log | Secret scanning, revoke/rotate, push protection |
| Dependency có CVE | Package/lockfile/image | SCA, remediation, context assessment |
| Dependency giả tên internal | Resolver/registry | Namespace policy, trusted registry, lockfile |
| Terraform/Kubernetes cấu hình thiếu an toàn | IaC/manifests | IaC/config policy checks và plan |
| Base image lỗi thời | Container image | Base image policy, vulnerability scan |
| Artifact bị thay sau scan | Registry/tag | Digest pinning, signing, integrity verification |
| Build runner bị xâm nhập | CI/build | Least privilege, isolation, provenance |
| Template hook chạy lệnh nguy hiểm | Scaffolder | Hook policy, sandbox, scan generated output |
| Plugin xin quyền rộng | Plugin manifest/runtime | Permission diff, review, scoped tokens |
| Webhook giả mạo | Integration boundary | Signature verification, replay/idempotency |
| Scanner bị tắt | Workflow/branch protection | Required checks, central enforcement, audit |

**Quét không thay thế review kiến trúc hoặc kiểm soát vận hành.** SAST có thể không phát hiện một API cấp quyền sai trong workflow thực; SBOM có thể đầy đủ nhưng không xác nhận dependency không độc hại; chữ ký artifact có thể đúng với một build chứa code lỗi.

## 4. Mô hình ba đối tượng: source, dependencies và artifact

Một pipeline cần biết **đối tượng nào đang được kiểm tra** và kết quả có thể áp dụng cho đối tượng nào.

| Đối tượng | Định danh cần lưu | Ví dụ kiểm tra |
| --- | --- | --- |
| **Source** | Repo + commit, branch/PR context | SAST, secret scanning, IaC, lint/config |
| **Dependency graph** | Manifest + lockfile/revision, resolved packages | SCA, license, provenance nguồn package |
| **Build artifact** | Registry path + immutable digest, build attestation | Image/package scan, SBOM, signature, provenance |
| **Deployment input** | Artifact digest + manifest/plan revision | Admission policy, environment eligibility |
| **Running workload** | Deployed digest + resource identity/time | Drift check, runtime config và vulnerability re-evaluation |

Một kết quả `PASS` của source commit A **không tự chuyển sang** artifact digest B nếu không có liên kết build đáng tin. Một image được scan trước khi push theo tag `latest` không chứng minh image được kéo sau đó là cùng byte.

### Sơ đồ dòng bằng chứng

~~~mermaid
flowchart TD
    PR["PR / Source revision"] --> SRC["Source + secret + IaC checks"]
    PR --> DEP["Dependency resolution + SCA"]
    SRC --> Gate1{"PR policy gate"}
    DEP --> Gate1
    Gate1 -- "Pass" --> Build["Isolated build"]
    Build --> Artifact["Immutable artifact digest"]
    Build --> Evidence["SBOM + provenance + signed attestation"]
    Artifact --> ImageScan["Artifact / image scan"]
    ImageScan --> ReleaseGate{"Release policy gate"}
    Evidence --> ReleaseGate
    ReleaseGate -- "Pass" --> Registry["Trusted registry / promotion"]
    Registry --> Admission{"Deploy admission / reverify"}
    Admission -- "Pass" --> Runtime["Running service"]
    Runtime --> Inventory["Runtime inventory + continuous re-evaluation"]
    Gate1 -- "Block" --> Feedback["PR remediation"]
    ReleaseGate -- "Block" --> Feedback
    Admission -- "Block" --> Feedback
~~~

Những gate có thể chia theo môi trường và rủi ro. Điểm quan trọng là **kết quả scan và artifact có liên kết có thể xác minh**, không phải pipeline chạy đủ số bước.

## 5. Mô hình kiểm tra theo thời điểm: càng sớm càng tốt, càng gần sử dụng càng chắc

Khái niệm *shift left* hữu ích để trả lỗi sớm, nhưng không nên hiểu rằng **chỉ cần scan ở PR là đủ**. Những thông tin như artifact digest hoặc chính sách production có thể chỉ biết sau build.

| Giai đoạn | Kiểm tra ưu tiên | Chặn cái gì? |
| --- | --- | --- |
| **Local/editor (tùy chọn)** | Secret/lint/type và một số SAST nhanh | Báo sớm, giảm vòng lặp |
| **Pull request** | Source scan, lockfile SCA, IaC/policy, secret scanning | Ngăn merge thay đổi vi phạm điều kiện PR |
| **Build** | Reproducibility/restricted dependencies, build identity | Ngăn build thiếu tin cậy hoặc sử dụng nguồn ngoài policy |
| **Artifact publish** | Image/package scan, SBOM, digest, provenance/signature | Ngăn phát hành artifact thiếu bằng chứng |
| **Environment promotion** | Policy + signatures + severity + entitlement | Ngăn đưa artifact chưa được duyệt vào staging/production |
| **Runtime/lifecycle** | Deployed inventory, drift và advisory re-evaluation | Phát hiện rủi ro mới sau khi triển khai |

**Local hooks không phải security boundary.** Developer có thể bỏ qua pre-commit hoặc chưa cài công cụ; việc phát hành cần kiểm tra trong hạ tầng tin cậy.

## 6. Tách ba loại gate để không làm mọi PR chậm và khó hiểu

Một quy trình mặc định có thể có các **gate với nhiệm vụ khác nhau**:

1. **Pull-request gate:** kiểm tra nguồn và cấu hình ở commit định merge.
2. **Artifact/release gate:** đánh giá nội dung đã build và bằng chứng phát hành.
3. **Deployment/admission gate:** xác thực artifact được đưa vào một môi trường cụ thể còn đáp ứng policy tại thời điểm áp dụng.

### Gợi ý phân tách

| Gate | Quyết định | Ví dụ điều kiện |
| --- | --- | --- |
| PR | Có cho merge commit này không? | Không có secret được xác nhận; critical issue mới không có exception |
| Release | Có cho publish/promote digest này không? | Scan + SBOM + provenance hợp lệ; policy đạt |
| Deployment | Digest này có được chạy ở environment đích không? | Publisher/attestation hợp lệ, không revoked; environment guardrail đạt |

Một tổ chức có thể thiết kế khác, nhưng cần tránh **đánh dấu "Secure" sau PR rồi bỏ kiểm tra artifact ở giai đoạn deploy**. Cần ghi rõ những check nào thuộc commit, những check nào thuộc digest và những check nào thuộc môi trường.

## 7. Kết nối kiểm tra với service catalog, golden path và ownership

IDP có sẵn service catalog và template; đây là nơi giúp loại bỏ việc cấu hình scanner bằng tay cho từng repo.

### Metadata đầu vào có ích

~~~yaml
# Minh họa metadata service/capability, không phải schema bắt buộc
service:
  id: team-commerce/orders-api
  owner: team-commerce
  lifecycle: production
  repository: https://git.example.internal/team-commerce/orders-api
  capability: rest-service
  template:
    id: service-node-standard
    version: "2.1.3"
  runtime:
    kind: container
  artifact:
    repository: registry.example.internal/team-commerce/orders-api
  security:
    dataClass: internal
    exposure: internal
    requiredPolicyProfile: service-production
~~~

Các URL, profile và định danh trong ví dụ là **giả định**. Backend phải tin vào canonical metadata đã quản trị, không dùng trường `security.requiredPolicyProfile` do tác giả PR tự hạ xuống để bỏ gate.

### Điều service template có thể cung cấp mặc định

- Một workflow gọi **reusable security checks** có version.
- Package manager lockfile và cấu hình registry được chấp thuận.
- Build image theo base image đã review.
- Quy tắc permission/secret cho CI.
- Cơ chế sinh SBOM/attestation/signature gắn digest.
- Metadata về owner, artifact và operation IDs.
- PR annotations và links tới remediation.
- Đường cập nhật khi scanner/policy thay đổi.

Template giúp áp dụng mặc định; **cổng build/release và policy backend** bảo đảm template bị sửa hoặc fork không mở đường bypass.

## 8. SAST: tìm lỗi trong code, không coi mọi warning là khai thác được

**Static Application Security Testing (SAST)** phân tích source/binary/intermediate representation để tìm các mẫu có thể gây rủi ro: injection, xử lý input không an toàn, cryptographic misuse, path traversal hoặc những dòng dữ liệu đáng nghi.

### Điểm mạnh

- Có thể phát hiện vấn đề ngay trong pull request.
- Thường chỉ được vị trí file, dòng và đường truyền dữ liệu.
- Có thể tích hợp với annotation tại dòng thay đổi.
- Tạo cơ sở cho review/rule hiệu quả theo ngôn ngữ.

### Giới hạn

- Không hiểu toàn bộ ngữ cảnh runtime và policy.
- Có thể có **false positives** và **false negatives**.
- Nhiều rule không chứng minh lỗ hổng có thể bị khai thác.
- Code generated/test fixtures có thể tạo noise nếu không phân biệt.
- Một số logic phân quyền/kinh doanh cần threat modeling và tests bổ sung.

### Phản hồi tốt cho developer

~~~text
Check: source-security / ACTION REQUIRED
Code: UNVALIDATED_PATH_INPUT
File: src/storage/export.ts
Lines: 88-94
Change: New finding on this PR
Risk: Path derived from request input may escape the intended export root.

Remediation:
- Constrain and validate path under an allowed base directory.
- Add a regression test for rejected traversal paths.
- Review the linked rule and example fix.
~~~

Đây là **thông điệp minh họa**, không phải kết luận lỗi thật. Đối với trường hợp có thể là false positive, cần đường triage có reviewer và bằng chứng, không chỉ một nút "Ignore forever".

## 9. Secret scanning: phát hiện chỉ là bước đầu của xử lý sự cố

Secret scanner có thể nhận diện credential pattern, khóa API, private key hoặc token bị commit. Tuy nhiên việc thấy một chuỗi "trông giống token" không chứng minh nó hoạt động; và việc xóa chuỗi khỏi commit mới **không vô hiệu token đã lộ**.

### Phân biệt phát hiện và khắc phục

| Giai đoạn | Hành động |
| --- | --- |
| Phát hiện trong PR | Chặn hoặc cảnh báo theo loại secret và confidence |
| Xác nhận có thể là credential thật | Xác định owner và hệ thống phát hành một cách an toàn |
| Thu hồi/rotate | Vô hiệu hóa credential cũ, phát hành credential mới theo secret manager |
| Đánh giá lộ lọt | Xem nơi credential đã đi qua: repo, logs, artifacts, forks, CI |
| Làm sạch source | Không giữ secret trong code; dùng secret reference/workload identity |
| Audit/incident | Theo dõi ảnh hưởng và hoàn tất biện pháp, tránh in lại secret |

**Không log lại giá trị secret trong kết quả scanner hoặc PR comment.** Thông điệp nên nêu loại, path, vị trí và tham chiếu đã che, không hiển thị credential nguyên vẹn.

### Phân tích tình huống

Một developer xóa token khỏi file rồi force-push. Git history, clone cũ hoặc log build có thể vẫn giữ bản đã lộ. Kết quả "scan của HEAD sạch" chưa giải quyết rủi ro; cần rotate/revoke và đối soát các nơi đã tiêu thụ.

## 10. SCA: kiểm tra dependency trực tiếp, bắc cầu và container packages

**Software Composition Analysis (SCA)** giúp nhận diện thành phần bên thứ ba, phiên bản, dependency graph, advisory và một số thuộc tính license. SCA không chỉ quét `package.json`, `pom.xml` hoặc `go.mod`; cần xét **phiên bản thực được resolve**.

### Các lớp dependency

1. Package trực tiếp mà service khai báo.
2. Dependency bắc cầu từ package khác.
3. Build tools và plugins.
4. CI workflow actions hoặc scripts có phụ thuộc.
5. Base image và OS packages.
6. IaC module/provider và code do template tạo.
7. Plugin runtime và integration SDK.

### Lockfile và resolution

| Trường hợp | Rủi ro |
| --- | --- |
| Chỉ dùng version range, không có lockfile phù hợp | Build mới có thể resolve phiên bản khác |
| Lockfile được commit nhưng CI bỏ qua | Scan lockfile A, build dependency B |
| Package name trùng public/internal | Dependency confusion hoặc source không như mong muốn |
| Cache không có integrity check | Build dùng nội dung khác lockfile |
| Base image chỉ dùng mutable tag | OS packages thay đổi sau khi source scan |
| Workflow action tham chiếu branch/tag không được kiểm soát | Code CI chạy thay đổi ngoài PR |

**Đường đúng:** dùng resolver/lockfile và registry policy nhất quán giữa scan–build, sau đó xác minh artifact thực đã build. Một lockfile có giá trị lớn nhưng không tự ngăn compromise của registry hoặc package maintainer.

## 11. Dependency confusion, typosquatting và namespace ownership

Vulnerability scan chỉ phát hiện các rủi ro đã biết theo dữ liệu quét. Nó không tự ngăn package giả tên gần giống hoặc package public chiếm tên internal.

### Kiểm soát cấu hình

- Tách và quản trị namespace package nội bộ.
- Pin registry/package scope phù hợp trong resolver.
- Không cho phép fallback âm thầm từ registry nội bộ sang public nếu policy cấm.
- Dùng package integrity/hash khi package manager hỗ trợ.
- Review việc thêm dependency mới, đặc biệt package ít được duy trì hoặc có install scripts.
- Ghi rõ nguồn tải/resolution trong SBOM hoặc build evidence khi khả thi.
- Giới hạn script chạy khi cài dependency, hoặc cô lập build khi phải chạy.
- Có quy trình cập nhật registry policy và kiểm thử trên runner thật.

### Tại sao "tên package hợp lệ" chưa đủ?

Một manifest yêu cầu `@internal/data-client` có thể trỏ tới package khác nếu registry/source mapping bị thay đổi. Cần **ràng buộc tên–nguồn–phiên bản–integrity** theo capability và package ecosystem. Từng hệ sinh thái có semantics lockfile khác nhau; không áp một cấu hình chung nếu nó không thực sự enforce.

## 12. Đánh giá vulnerability theo ngữ cảnh và mức độ khai thác

Một CVE có CVSS cao không nhất thiết đe dọa mọi artifact như nhau. Đồng thời, một lỗ hổng có mức chấm điểm trung bình có thể rất quan trọng nếu nằm trên đường xử lý public input trong production.

### Những tín hiệu hữu ích

| Tín hiệu | Câu hỏi |
| --- | --- |
| **Severity từ advisory** | Tác động tiềm năng của lỗi là gì? |
| **Reachability/usage** | Thành phần/đường mã dễ bị ảnh hưởng có được dùng không? |
| **Exposure** | Public-facing hay chỉ chạy sandbox build? |
| **Exploit evidence** | Có khai thác thực tế/được ưu tiên theo nguồn tin cậy không? |
| **Fix availability** | Có bản vá, bản thay thế hoặc mitigation không? |
| **Data sensitivity** | Có thể ảnh hưởng credential, dữ liệu nhạy cảm hay production? |
| **Runtime privilege** | Code chạy với quyền gì? |
| **Compensating controls** | Network, WAF, sandbox, feature flag có giảm rủi ro thực không? |
| **Dependency context** | Package thuộc runtime, dev dependency hay build tool? |
| **Confidence** | Scanner nhận diện đúng package/version/artifact chưa? |

Có thể tham khảo CVSS, CISA KEV, EPSS và thông tin nhà cung cấp khi tổ chức cho phép, nhưng cần hiểu **thời gian cập nhật và nguồn dữ liệu**. Không chỉ vì package được gắn "devDependency" mà tự coi vô hại: build tooling bị compromise vẫn có thể chạy trên runner có quyền.

### Quy tắc chính sách nên phân biệt

- **New finding:** phát sinh do thay đổi trong PR.
- **Existing finding/baseline:** đã tồn tại ở commit chính; có owner và remediation plan.
- **Unfixed finding:** chưa có bản vá phù hợp; cần mitigation/exception.
- **Unverified finding:** CPE/package match hoặc version mapping chưa đủ chắc.
- **Accepted risk:** có hồ sơ quyết định, phạm vi và thời hạn.
- **Revoked exception:** phát hiện mới làm quyết định cũ không còn đúng.

Không nên để một scanner "không phát hiện" đồng nghĩa đã giải quyết; có thể do dữ liệu không đầy đủ hoặc scan bị vô hiệu.

## 13. Policy không được thưởng cho việc bỏ kiểm tra

Một nguy cơ đặc biệt: build A chạy 10 bước và phát hiện lỗi; build B sửa config để scanner không chạy, báo "0 vulnerabilities" rồi PASS.

### Bảo đảm cần có

1. **Required checks** gắn với loại repository/environment từ nguồn policy độc lập với PR.
2. Scanner có định danh check/job và trạng thái **RUN/FAIL/SKIP/UNKNOWN** rõ.
3. **SKIP** chỉ hợp lệ nếu có điều kiện áp dụng được kiểm chứng, ví dụ repo không chứa container artifact.
4. Xác nhận artifact/commit/digest mà check áp dụng.
5. Cổng release đánh giá **bằng chứng kiểm tra**, không chỉ chuỗi status tổng.
6. Nếu scanner bị outage, có trạng thái **UNAVAILABLE** và chính sách xử lý riêng; không tự coi PASS.
7. Audit mọi thay đổi exception, policy profile và tắt gate.

**Không cho code thay đổi trong PR tự khai "securityScanRequired: false" rồi được backend tin ngay.** Những tín hiệu policy nhạy cảm phải đến từ service catalog, environment ownership và config được kiểm soát.

## 14. License và compliance: dependency "không có CVE" chưa chắc dùng được

Một gói có thể không có vulnerability được công bố nhưng license hoặc cách phân phối không phù hợp chính sách tổ chức. Kiểm tra license là một phần khác của supply chain governance.

### Những câu hỏi cần trả lời

- Package dùng ở build-time hay runtime?
- Có đưa code/library vào artifact phân phối không?
- Có nghĩa vụ attribution, disclosure hoặc phân phối source nào liên quan không?
- License metadata có thiếu, mâu thuẫn hoặc thay đổi giữa version không?
- Quy trình review cho trường hợp license không rõ ở đâu?
- Ai có quyền chấp nhận rủi ro pháp lý và theo phạm vi nào?

Không nên tuyên bố một loại license là luôn được phép hay luôn bị cấm chỉ từ tên. Cần **policy tổ chức và tư vấn pháp lý khi thích hợp**. Scanner gợi ý nguồn thông tin; quyết định vẫn phải xét bối cảnh sử dụng.

## 15. Kiểm tra IaC và cấu hình trước khi tạo tài nguyên

Trong IDP, nhiều thay đổi nguy hiểm không nằm trong code ứng dụng mà trong Terraform, Kubernetes manifests, Helm values, CI config, policy bindings hoặc storage settings.

### Những tình huống nên bắt

| Bề mặt | Misconfiguration minh họa | Phản hồi thích hợp |
| --- | --- | --- |
| Network | Mở ingress ngoài dự kiến | Diff, scope và đường điều chỉnh |
| IAM | Cấp `*` action/resource quá rộng | Nêu resource/action và least-privilege alternative |
| Storage | Tài nguyên chứa dữ liệu không có encryption theo policy | Chặn hoặc yêu cầu profile hỗ trợ |
| Database | Backup retention không đạt production policy | Field annotation, rule và phương án hợp lệ |
| Container | Privileged, root, writable host path | Policy kiểm tra theo workload |
| CI | Token có write permission cho job không cần | Nêu workflow/step và quyền cần thu hẹp |
| Kubernetes | Thiếu resource limits hoặc security context theo chuẩn | Gắn lỗi manifest path |
| GitOps | Resource đổi namespace/owner bất thường | Ownership và environment review |
| Secrets | Plaintext credential trong config | Chặn, hướng secret reference |

### Static check và plan là hai lớp khác nhau

**Static IaC check** phát hiện mẫu chưa phù hợp trong file; **plan/policy tại thời điểm apply** xét tài nguyên thực, quyền, quota và diff. Nên kết hợp, vì source manifest hợp lệ có thể tạo ra thay đổi có blast radius lớn khi áp dụng vào môi trường khác.

**Không tự động chấp nhận plan cũ** khi source, drift hoặc policy thay đổi. Trước apply cần xác minh version, environment và approval theo chính sách.

## 16. Container image: kiểm tra thứ thực sự sẽ chạy

Image scanning cần gắn với **digest được build**, không chỉ với source manifest hoặc base image tag. Một image có thể chứa:

- OS packages và thư viện hệ thống.
- Runtime dependencies của ứng dụng.
- Build tools bị mang sang final image ngoài ý muốn.
- Binary được copy từ stage khác.
- File secret hoặc credential do Dockerfile copy nhầm.
- Quyền mặc định/entrypoint và các cấu hình không an toàn.

### Những kiểm tra có thể áp dụng

1. Base image từ nguồn đã duyệt, digest được xác minh.
2. Vulnerability scan trên **final runtime image digest**.
3. Kiểm tra package/license policy và tạo SBOM.
4. Kiểm tra Dockerfile build context, quyền container và user khi policy yêu cầu.
5. Không nhúng secret vào build args/layers; dùng secret mount theo công cụ được kiểm soát.
6. Không copy toàn bộ repo/build context chứa credential vào final image.
7. Image signing/provenance sau build trong quy trình tin cậy.
8. Đẩy artifact theo digest và promotion không rebuild tùy ý.

**Image được scan sạch hôm nay có thể nhận advisory mới vào ngày mai.** Cần inventory và re-evaluation theo vòng đời, không dùng kết quả quét ban đầu như chứng nhận vĩnh viễn.

## 17. Build script, workflow action và runner cũng là dependency

Một pipeline chạy SAST/SCA nhưng gọi một action hoặc script không rõ nguồn với token ghi repository thì **bản thân pipeline là bề mặt supply chain**.

### Cần quản lý

- Reusable workflows và action versions/pinning.
- Runner identity, container image, installed tools và plugin versions.
- Quyền của job: read repository, write artifact, deploy, publish; tách job khi có thể.
- Untrusted PR context: không đưa production secrets vào job chạy code của contributor chưa tin.
- Scripts tải qua mạng: xác minh nguồn/digest, hoặc loại bỏ nếu có lựa chọn được quản lý.
- Dependency cache có integrity/isolation; tránh dùng cache không đáng tin cho bước ký.
- Tài liệu về inputs/outputs của reusable pipeline và change review.
- Build provenance và build step logs đủ điều tra, có lọc secret.

**Tránh kết hợp job xử lý input không tin cậy với quyền signing/deploy production.** Nếu build artifacts có thể bị tạo từ code chưa được review, bước promote/release phải xác minh đúng quy tắc đã phê duyệt.

## 18. Các kiểm tra động có ích, nhưng phải đúng phạm vi

SAST và SCA không nắm bắt toàn bộ vấn đề runtime. Tùy capability, pipeline có thể bổ sung:

- **DAST** đối với ứng dụng thử nghiệm được phép kiểm tra.
- **API contract/security tests** cho authentication/authorization paths.
- **Integration tests** cho secret/binding/network constraints.
- **Container runtime/config tests** với workload chạy trong sandbox.
- **Fuzz/property-based tests** cho parser hoặc input không tin cậy.
- **Threat modeling/manual review** cho tính năng có rủi ro cao.

### Cẩn trọng với kiểm tra động

- Chạy trong **môi trường cho phép**, không tự quét production hoặc hệ thống bên ngoài.
- Không sử dụng dữ liệu khách hàng/credential thật trong test nếu không có chính sách bảo vệ.
- Giới hạn tải và tác động phụ, có isolation và cleanup.
- DAST không chứng minh bảo mật đầy đủ; khó quan sát mọi trạng thái, authorization và luồng nghiệp vụ.
- Một staging test PASS không thay cho artifact integrity và admission policy ở production.

Golden path nên cung cấp test harness/preview environment phù hợp. **Không buộc mọi developer tự dựng hạ tầng security test** mới có thể triển khai một service chuẩn.

## 19. SBOM: kiểm kê những gì có trong artifact

**Software Bill of Materials (SBOM)** là danh sách thành phần phần mềm được nhận diện trong một đối tượng. Những định dạng phổ biến gồm SPDX và CycloneDX, nhưng **định dạng không tự bảo đảm chất lượng**.

### Thực hành cần có

| Vấn đề | Yêu cầu |
| --- | --- |
| Đối tượng | SBOM gắn với artifact digest, không chỉ nhãn build |
| Độ bao phủ | Bao gồm loại dependency phù hợp: OS, runtime, transitive |
| Chất lượng định danh | Package name/version/ecosystem và metadata cần để match advisory |
| Quá trình tạo | Công cụ/phiên bản/phương pháp có thể truy vết |
| Tính toàn vẹn | SBOM được phát hành và bảo vệ cùng artifact/evidence |
| Vòng đời | Lưu đủ lâu để xác định consumers khi CVE mới xuất hiện |
| Quyền truy cập | Không lộ cấu trúc/nội dung nhạy cảm ngoài scope |

**SBOM của source tree** có thể khác **SBOM của image cuối**. Với multi-stage build, một số dependency ở build stage không đi vào runtime image nhưng vẫn có thể là đường tấn công vào build. Hai lớp cần đánh giá theo mục tiêu khác nhau.

### SBOM không phải vulnerability report

SBOM trả lời "có những thành phần nào"; SCA/advisory matching hỏi "thành phần nào có rủi ro đã biết". SBOM có thể được dùng để re-evaluate khi xuất hiện advisory mới mà không cần build lại artifact.

## 20. Provenance và attestations: nối commit, build và digest

**Provenance** mô tả nguồn và quá trình tạo artifact: repository, revision, workflow/builder identity, output digest và một số input/build parameters. Những khung như SLSA/in-toto hỗ trợ tư duy về attestations, nhưng cách verify thực tế phụ thuộc hệ sinh thái.

### Một chuỗi bằng chứng cần ràng buộc

~~~text
source repository + immutable commit
               |
               v
approved build workflow / builder identity
               |
               v
artifact digest (subject)
               |
               +-- SBOM subject digest
               +-- scan result subject digest
               +-- signed provenance/attestation
               |
               v
release policy decision for this digest
               |
               v
deployed digest recorded in runtime inventory
~~~

Nếu attestation nói về digest A nhưng deployment kéo digest B, không thể dùng PASS của A để cho B đi qua gate.

### Dữ liệu provenance minh họa

~~~json
{
  "subject": {
    "name": "registry.example.internal/team-commerce/orders-api",
    "digest": {"sha256": "illustrative-only"}
  },
  "predicateType": "https://example.internal/predicate/build/v1",
  "predicate": {
    "sourceRepository": "https://git.example.internal/team-commerce/orders-api",
    "sourceRevision": "commit-abc123",
    "buildWorkflow": ".ci/release",
    "builderIdentity": "platform-trusted-builder"
  }
}
~~~

Đây là cấu trúc **giản lược để giảng giải**, không phải statement/attestation đầy đủ và digest không hợp lệ để triển khai. Production verifier phải kiểm tra chữ ký, trust root, danh tính builder và **subject digest chính xác**, không chỉ đọc JSON rồi tin các trường tự khai.

### Không đánh đồng provenance với an toàn tuyệt đối

Một build được chứng thực vẫn có thể tạo sản phẩm có code logic sai, dependency bị compromise hoặc test thiếu. Provenance giúp **xác định và đánh giá nguồn**, còn security decision cần nhiều tín hiệu.

## 21. Ký artifact: đừng ký một bản rồi triển khai bản khác

Ký digital signature cho artifact hoặc attestation giúp chứng minh tính toàn vẹn/danh tính theo trust policy. Mấu chốt là **nội dung cụ thể**.

### Quy trình an toàn ở mức logic

1. Build từ source revision được phép trong runner được kiểm soát.
2. Tính/lấy **artifact digest** sau build.
3. Scan final artifact và phát hành SBOM/evidence gắn digest.
4. Ký digest hoặc attestation từ publisher/builder identity được phép.
5. Publish artifact vào registry có quyền và immutability rules.
6. Promotion dùng **cùng digest**; không rebuild bất ngờ theo môi trường.
7. Admission ở môi trường đích xác minh digest, signer, provenance, scan policy và revocation.
8. Lưu deployed digest vào inventory, phục vụ incident/re-evaluation.

Nếu môi trường production yêu cầu rebuild từ source khi promote, cần một contract rõ rằng đó là **artifact mới**, phải có evidence riêng. Không thể kế thừa nguyên kết quả của digest cũ chỉ vì source commit trùng.

### Bẫy TOCTOU

**Time-of-check/time-of-use** xảy ra khi scanner đánh giá tag `stable`, nhưng deploy sau đó kéo một digest khác. Giảm rủi ro bằng **pin digest, verify ở điểm tiêu thụ và policy kiểm tra evidence gắn đúng digest**.

## 22. Pipeline mẫu: kiểm tra mặc định nhưng phân chia quyền đúng chỗ

Một golden path có thể sử dụng reusable pipeline để mọi service chuẩn được scan nhất quán. Cần tách **PR validation** khỏi **artifact signing/promotion**, vì hai giai đoạn có mức tin cậy đầu vào khác nhau.

### Pipeline minh họa (không phải cú pháp CI có thể chạy trực tiếp)

~~~yaml
# Pseudocode YAML minh họa thiết kế; tên steps/uses không phải action có thật.
pipeline: standard-service-security-v1
on:
  pullRequest:
    - validate-source
  approvedMainCommit:
    - build-release
  releasePromotion:
    - verify-and-promote

jobs:
  validate-source:
    identity: read-only
    permissions:
      repository: read
      secrets: none
    steps:
      - checkout-immutable-revision
      - validate-capability-and-lockfile
      - detect-secrets
      - static-source-analysis
      - software-composition-analysis
      - infrastructure-policy-check
      - publish-pr-findings

  build-release:
    identity: trusted-build-workload
    dependsOn:
      - required-pr-policy-gate
    steps:
      - checkout-reviewed-revision
      - resolve-approved-dependencies
      - build-in-isolated-runner
      - verify-final-artifact-digest
      - scan-final-artifact
      - generate-sbom
      - generate-provenance
      - sign-attestation
      - evaluate-release-policy
      - publish-approved-digest

  verify-and-promote:
    identity: environment-promotion-workload
    steps:
      - fetch-artifact-by-digest
      - verify-artifact-signature
      - verify-provenance-and-scan-evidence
      - verify-environment-policy
      - create-deployment-operation
~~~

**Mọi bước là tên giả định**, chỉ thể hiện kiến trúc. Một CI cụ thể phải được cấu hình với action/plugin chính thức đã được đánh giá; không copy vào repo rồi kỳ vọng có thể chạy.

### Tại sao phải tách jobs?

- Code PR không tin cậy có thể bị contributor thay đổi; không nên có token ký/publish.
- Build job cần quyền publish artifact nhưng không nhất thiết có quyền deploy production.
- Promotion job cần quyền môi trường nhưng **không nên** chạy lại script chưa kiểm soát.
- Security gate nên bảo vệ những quyền có tác động, không chỉ làm đẹp PR status.

## 23. Kết quả kiểm tra có cấu trúc: policy engine phải biết mình đang đánh giá gì

Các công cụ có format riêng. IDP nên chuẩn hóa metadata kết quả để quyết định và phản hồi nhất quán, nhưng không nhất thiết phải chuyển mọi tool output thành một schema duy nhất đầy đủ.

Một bản ghi findings **minh họa**:

~~~json
{
  "findingId": "finding-501",
  "category": "DEPENDENCY_VULNERABILITY",
  "ruleId": "CVE-EXAMPLE-001",
  "subject": {
    "kind": "artifact",
    "digest": "sha256:illustrative"
  },
  "dependency": {
    "name": "example-library",
    "version": "1.2.0",
    "ecosystem": "npm"
  },
  "severity": "HIGH",
  "confidence": "CONFIRMED_PACKAGE_MATCH",
  "introducedByChange": true,
  "fix": {
    "available": true,
    "candidateVersion": "1.2.1"
  },
  "status": "OPEN",
  "evidenceRef": "scan://assessment-501/findings/501"
}
~~~

Tên CVE, package, digest, version và URI trong ví dụ **không phải dữ liệu lỗ hổng thực**, chỉ mô tả các field.

### Những trường thường cần cho policy

- **Subject identity:** repo/commit, dependency graph revision hoặc artifact digest.
- **Category:** SAST, secret, dependency, IaC, image, license, policy.
- **Rule/advisory code** và scanner version/ruleset.
- **Severity và confidence**, phân biệt hai khái niệm.
- **Introduced vs baseline** nếu có cơ sở so sánh.
- **Environment/exposure** và resource/applicability.
- **Remediation availability** và next action.
- **Exception** nếu có: owner, scope, expiry, evidence.
- **Timestamp và policy version** được dùng quyết định.
- **Scan completeness:** thành công, một phần, không chạy, không có bằng chứng.

**Không gộp "scan chưa chạy" thành danh sách finding rỗng.** Đối với gate, **thiếu bằng chứng** là trạng thái riêng.

## 24. Policy-as-code: quyết định dựa vào bằng chứng, không vào màu status

Một policy profile có thể quy định điều kiện cho production service khác preview env hoặc tool build. Điểm quan trọng là rule **có thể kiểm thử** và được áp dụng ở backend/CI/admission.

### Ví dụ policy DSL tưởng tượng

~~~yaml
apiVersion: idp.example.internal/v1
kind: ArtifactSecurityPolicy
metadata:
  name: standard-production-service
spec:
  match:
    environments: [production]
    artifactKinds: [container-image]
  require:
    sourceScan: true
    secretScan: true
    dependencyAssessment: true
    imageScan: true
    sbomBoundToDigest: true
    provenanceVerified: true
    artifactSignatureVerified: true
    allowlistedBuilder: true
  block:
    confirmedActiveSecret: true
    forbiddenRuntimePermission: true
    revokedArtifact: true
    unreviewedCriticalFindings: true
  onScannerUnavailable: hold-release
  onPolicyMismatch: block
  exceptions:
    requireOwner: true
    requireExpiry: true
    requireAudit: true
~~~

Đây **không phải policy schema chạy được** của OPA/Kubernetes/CI. Nó minh họa những câu hỏi cần hiện diện. Với môi trường thật, "critical" cần định nghĩa theo risk model, evidence confidence, môi trường và exception rules, không chỉ một nhãn tự động của scanner.

### Các decision có thể dùng

| Decision | Ý nghĩa | Developer cần thấy |
| --- | --- | --- |
| `PASS` | Bằng chứng đáp ứng profile tại thời điểm đánh giá | Commit/digest, policy version và scope |
| `WARN` | Có phát hiện cần theo dõi nhưng không chặn theo policy | Finding, owner, due date nếu có |
| `BLOCK` | Điều kiện bắt buộc không đạt | Rule, evidence, remediation |
| `REVIEW_REQUIRED` | Cần đánh giá theo quyền | Reviewer, thông tin cần bổ sung |
| `UNKNOWN` | Thiếu hoặc không xác minh được evidence | Vì sao chưa kết luận và bước tiếp |
| `EXCEPTION_APPLIED` | Được phép theo ngoại lệ hợp lệ | Scope, expiry, owner và audit link |

**PASS luôn có phạm vi.** Source scan PASS không có nghĩa artifact đã được ký; một artifact PASS cho staging chưa chắc được promote production.

## 25. Severity gates: chỉ chặn điều mà chính sách thực sự muốn chặn

Nếu tất cả phát hiện mức "High" đều chặn mọi PR vô thời hạn, platform dễ tạo backlog lớn và khuyến khích bypass. Ngược lại, cho tất cả qua khi deadline gấp khiến kiểm soát mất ý nghĩa.

### Cách xây rule tương xứng

- **Loại lỗi:** secret thật, artifact tampered, unsigned production image có tính chất khác dependency advisory.
- **Mức chắc chắn:** confirmed vs heuristic/unverified.
- **Mới hay tồn tại trước:** giữ khả năng phát hiện regression không để baseline che issue mới.
- **Thời điểm:** PR, release hay admission.
- **Môi trường:** dev sandbox vs production chứa dữ liệu nhạy cảm.
- **Exposure:** public reachable, runtime loaded, build-only, isolated.
- **Có khắc phục không:** fix version, mitigation, thay profile.
- **Quyết định ngoại lệ:** ai chấp thuận, trong phạm vi và thời hạn nào.

### Ví dụ bảng quyết định minh họa

| Phát hiện | PR | Release production | Lý do |
| --- | --- | --- | --- |
| Credential hoạt động mới bị commit | BLOCK | BLOCK | Cần revoke/rotate và loại bỏ |
| Image digest không khớp evidence | Không áp dụng trước build | BLOCK | Tính toàn vẹn không được xác minh |
| Source SAST finding mới có độ tin cậy cao | REVIEW/BLOCK theo rule | Chặn nếu chưa xử lý theo policy | Cần đánh giá đường khai thác |
| CVE ở dependency đã dùng, rủi ro cao | Có thể BLOCK/REVIEW | BLOCK/REVIEW theo profile | Phải xét exposure/fix |
| Finding cũ được triage và có ngoại lệ còn hạn | WARN + evidence | Theo scope exception | Không kéo dài vô hạn |
| Quét bị outage | UNKNOWN | HOLD hoặc fallback được phê duyệt | Không có cơ sở nói PASS |
| Missing SBOM bắt buộc cho release | Có thể không áp dụng ở PR | BLOCK | Thiếu inventory cho digest |

Bảng chỉ là **ví dụ chính sách**. Quyết định cuối cùng phải thuộc policy của tổ chức và môi trường; không áp một ngưỡng CVSS cứng như chân lý chung.

## 26. Baseline không phải tấm vé miễn trách nhiệm

Đối với service lâu năm, bật security scan lần đầu có thể phát hiện rất nhiều finding. Nếu chặn tất cả ngay lập tức, pipeline của đội có thể tê liệt. Nếu coi mọi finding hiện tại là "accepted", backlog sẽ sống mãi.

### Phương pháp chuyển tiếp

1. Chạy baseline scan với **coverage và subject rõ ràng**.
2. Phân loại finding theo risk, exposure và confidence.
3. Chỉ định owner cho các issue phải xử lý; không để "platform team" gánh mọi code issue.
4. Đặt remediation SLA/target phù hợp rủi ro và nguồn lực.
5. Thiết kế **no-new-high-risk-regressions** nếu tổ chức chọn, cùng exception hợp lệ.
6. Có các milestone giảm backlog và deadline rõ.
7. Cập nhật khi advisory mới xuất hiện, ngay cả với dependency không đổi.
8. Đảm bảo baseline không được dùng để bỏ qua **missing checks, leaked credentials hoặc artifact integrity mismatch**.

### Điều gì làm một finding "mới"?

Một lỗ hổng có thể mới **được phát hiện** nhưng đã tồn tại từ lâu. Nên phân biệt:

- `introducedInChange`: do PR/code/dependency change đưa vào.
- `newlyDisclosed`: advisory mới cho dependency hiện hữu.
- `newlyDetected`: scanner/ruleset cải thiện khả năng thấy.
- `reopened`: exception hết hạn hoặc fix regression.

Những loại "mới" này cần workflow và reporting khác nhau. Chỉ dùng diff giữa hai lần quét mà không xét database/ruleset thay đổi dễ đưa ra kết luận sai.

## 27. Triage: biến cảnh báo thành một quyết định có trách nhiệm

Kết quả scan nên đi qua quy trình **triage** cho những trường hợp không thể tự kết luận.

~~~mermaid
flowchart TD
    Finding["Scanner finding"] --> Normalize["Normalize + deduplicate + identify subject"]
    Normalize --> Confidence{"Match/confidence đủ?"}
    Confidence -- "Chưa" --> Verify["Reproduce / verify package, context"]
    Confidence -- "Có" --> Context["Assess exposure, exploitability, fix"]
    Verify --> Context
    Context --> Action{"Có hướng xử lý?"}
    Action -- "Fix" --> Remediate["Patch / remove / constrain"]
    Action -- "Mitigation" --> Mitigate["Compensating controls + tests"]
    Action -- "Chấp nhận theo policy" --> Exception["Time-bound risk exception"]
    Remediate --> Rescan["Re-scan and verify new artifact"]
    Mitigate --> Review["Risk review"]
    Exception --> Review
    Review --> Decision["PASS / WARN / BLOCK per context"]
    Rescan --> Decision
~~~

### Một finding nên có vòng đời

| State | Ý nghĩa |
| --- | --- |
| `OPEN` | Đã phát hiện, chưa giải quyết |
| `TRIAGING` | Đang xác minh, phân loại |
| `FIX_IN_PROGRESS` | Có owner và remediation plan |
| `MITIGATED` | Có biện pháp giảm rủi ro, cần kiểm tra và theo dõi |
| `EXCEPTION_GRANTED` | Chấp nhận theo scope/expiry được duyệt |
| `FALSE_POSITIVE` | Có bằng chứng tool mapping sai theo quy trình |
| `RESOLVED` | Artifact/source mới được xác minh đã loại bỏ finding |
| `REOPENED` | Lỗi tái xuất hiện hoặc exception không còn hiệu lực |

Không sửa/xóa finding lịch sử để làm dashboard đẹp. Ghi **evidence và quyết định triage**; khi scanner/rules thay đổi, có thể đối chiếu lại.

## 28. Exception và waiver: đường hợp lệ, không phải nút "Ignore"

Trong tổ chức lớn luôn có trường hợp không thể cập nhật dependency ngay: không có bản vá, bản vá gây breaking change hoặc cần migration dữ liệu. **Ngoại lệ kiểm soát được** tốt hơn việc user lén tắt scanner.

### Hồ sơ ngoại lệ nên gồm

~~~yaml
# Ví dụ dữ liệu exception, không phải policy của công ty cụ thể
exceptionId: SEC-EX-2042
findingRefs:
  - finding-501
scope:
  serviceId: team-commerce/orders-api
  environment: staging
  artifactKind: container-image
  findingCategory: dependency-vulnerability
reason: "No compatible fix; mitigation assessed"
mitigation:
  description: "Restrict exposed feature and verify runtime behavior"
  evidenceRef: review-2042
owner: team-commerce
approvedByRole: security-reviewer
validUntil: "2026-12-31T00:00:00Z"
status: APPROVED
~~~

Đây là mẫu để minh họa **các thành phần cần có**, không cấp ngoại lệ thật. Để có hiệu lực, quy trình phải kiểm tra signer/reviewer, scope, risk acceptance, expiry và policy version.

### Quy tắc quản trị

- Không tạo ngoại lệ vô thời hạn mặc định.
- Không chấp nhận một exception của staging áp cho production.
- Không chấp nhận finding A làm miễn trừ toàn bộ scanner.
- Có owner và đường tái đánh giá khi advisory, exposure hoặc policy đổi.
- Audit ai xin, ai duyệt, vì sao và lúc nào.
- Khi hết hạn, gate quay lại đánh giá theo dữ liệu mới.
- Cho phép revoke exception sớm nếu có bằng chứng khai thác nghiêm trọng.

**Bất biến quan trọng:** thiếu signature/provenance bắt buộc hoặc artifact bị tampered không nên được bỏ qua bằng một exception chung của dependency vulnerability.

## 29. Quản lý false positives và chất lượng tín hiệu

Scanner quá ồn tạo ra "alert fatigue", làm developer mất niềm tin và coi cảnh báo thật như cảnh báo giả.

### Cách cải thiện

1. Chuẩn hóa finding fingerprint để deduplicate cùng một issue từ nhiều scanner.
2. Có confidence và loại evidence, không gộp mọi finding thành severity.
3. Gắn annotation đúng file/dòng/dependency/manifest path khi có thể.
4. Ưu tiên **finding mới và có thể hành động** trên PR; cho phép xem đầy đủ trên portal.
5. Cung cấp remediation link theo ecosystem/version, không nói "Fix it" chung chung.
6. Có owner cho rule và đường báo false positive kèm evidence.
7. Chạy regression tests cho rule khi tune.
8. Theo dõi false positive/false negative được phát hiện qua feedback.
9. Tránh suppress bằng glob rộng loại bỏ cả directory chứa code quan trọng.
10. Không dùng AI summary hoặc heuristic làm bằng chứng duy nhất để tự động bỏ chặn rủi ro cao.

### Phân biệt alert noise và missing coverage

Giảm số finding vì **quét ít hơn** không phải cải thiện chất lượng. Dashboard cần cả:
- *Findings per relevant artifact/scan*.
- *Coverage* theo loại artifact và quy trình bắt buộc.
- *Actionability* và tỷ lệ sửa thật.
- *False-positive rate* theo rule/tool.
- *Scanner failure/skipped rate*.

Không tối ưu duy nhất chỉ số "số cảnh báo giảm".

## 30. Kết quả phải có thể tái kiểm tra và audit

Một PR `PASS` tại 10:00 có thể không còn phù hợp khi main branch thay đổi lúc 11:00 hoặc khi advisory database cập nhật. Security evidence cần có **subject, timestamp và phiên bản chính sách**.

### Bản ghi assessment gợi ý

~~~json
{
  "assessmentId": "assessment-2042",
  "subject": {
    "kind": "container-image",
    "digest": "sha256:illustrative",
    "sourceCommit": "commit-abc123"
  },
  "policy": {
    "profile": "standard-production-service",
    "version": "security-policy-7"
  },
  "checks": [
    {"code": "SOURCE_SAST", "status": "PASS", "sourceCommit": "commit-abc123"},
    {"code": "SECRET_SCAN", "status": "PASS", "sourceCommit": "commit-abc123"},
    {"code": "SCA", "status": "PASS", "subjectDigest": "sha256:illustrative"},
    {"code": "SBOM", "status": "PASS", "subjectDigest": "sha256:illustrative"},
    {"code": "SIGNATURE", "status": "PASS", "subjectDigest": "sha256:illustrative"}
  ],
  "decision": "PASS",
  "evaluatedAt": "2026-12-01T08:10:00Z"
}
~~~

Đây là record **giả định**; digest có giá trị placeholder không hợp lệ và các status không phản ánh kết quả quét thật. API sản xuất phải liên kết evidence references có thể xác minh, scanner/tool version và quyền đọc phù hợp.

### Retention và provenance của chính bằng chứng

- Giữ evidence đủ lâu cho incident, audit, deprecation và migration.
- Bảo vệ nơi lưu assessment khỏi sửa/xóa trái quyền.
- Phân quyền access: chi tiết source path hoặc dependency có thể nhạy cảm.
- Không lưu secret/token/raw request payload gây rò rỉ.
- Có version của scanner ruleset/advisory snapshot khi cần đối chiếu.
- Có cơ chế biết đã scan **toàn bộ artifact** hay chỉ một phần.
- Nếu báo cáo được tái tạo từ scan mới, đừng âm thầm ghi đè lịch sử quyết định.

## 31. Promotion và deployment: cùng digest, kiểm tra policy mới nhất

Đường deploy an toàn thường dùng **artifact immutable** đã được build/test/scan/ký ở giai đoạn phát hành, sau đó promote cùng digest qua môi trường theo quy trình.

### Tránh build lại một cách mơ hồ

~~~text
Source commit abc123
    |
    v
Trusted build produces digest sha256:<A>
    |
    +-- SCA/image scan for digest A
    +-- SBOM for digest A
    +-- Provenance/signature for digest A
    |
    v
Staging deploy digest A
    |
    v
Production admission verifies digest A + current policy
    |
    v
Production deploy digest A
~~~

Nếu production build lại tạo digest B, phải tạo/verify evidence **cho B**, không mượn PASS của A.

### Chính sách có thể thay đổi trước deploy

Một artifact vừa được approve hôm qua có thể bị revoke sáng nay do sự cố publisher. Admission cần xem **revocation/trust policy hiện hành**. Nếu scan evidence cũ cần cập nhật, platform có thể re-evaluate advisory/exception mà không phải rebuild, tùy loại evidence và policy.

### Không nhầm các mốc

- Artifact **built** chưa phải **published**.
- Published chưa phải **approved for production**.
- Approved chưa phải **deployed**.
- Deployed chưa phải **READY**.
- READY ở thời điểm đầu không bảo đảm runtime luôn khỏe.

Operation/deployment status trong IDP phải diễn đạt các mốc này đúng ngữ nghĩa, không chỉ có một nhãn `SUCCESS`.

## 32. Runtime inventory và kiểm tra liên tục sau phát hành

An toàn chuỗi cung ứng không kết thúc khi deployment hoàn tất. Một CVE mới có thể ảnh hưởng image đang chạy, signing key có thể bị revoke hoặc template tạo hàng trăm service có chung dependency dễ tổn thương.

### Những mối liên kết cần giữ

- Source repository/commit → artifact digest.
- Artifact digest → SBOM, provenance, scan decision.
- Artifact digest → deployment/environment/service owner.
- Service → template ID/version và generated repository.
- Plugin release → installed IDP instances và effective permissions.
- Integration release → connected tenants/scopes/tokens.
- Finding/advisory → artifacts và running workloads bị ảnh hưởng.
- Revocation/exception → consumers và remediation state.

### Khi phát hiện rủi ro mới

1. Xác định advisory hoặc trust incident và mức chắc chắn.
2. Tìm các artifacts/deployments bị ảnh hưởng bằng inventory/SBOM.
3. Phân loại theo exposure, data class, environment và quyền.
4. Thông báo đúng owner, kèm resource/digest và remediation.
5. Hỗ trợ cập nhật, rebuild, redeploy hoặc revoke theo policy.
6. Kiểm tra artifact mới và deployment mới; tránh báo hoàn tất khi chỉ merge PR.
7. Audit trạng thái còn tồn và deadline/escalation.

Không nên giả định rằng một plugin bị gỡ là toàn bộ token, webhook hoặc dữ liệu đã gửi được thu hồi. Phải đánh giá lifecycle và side effects riêng.

## 33. Template, plugin và integration cần kiểm tra riêng theo quyền

### Template

Ngoài SAST/SCA của source template, cần **thử tạo repository mẫu** trong sandbox, kiểm tra:
- CI workflows và permissions được sinh.
- Base image/dependency versions và lockfile.
- IaC policies và default IAM/network.
- Hooks không tải/chạy script ngoài nguồn đã cho phép.
- Secret references thay vì plaintext.
- Build/test output có thể tạo artifact đúng contract.

### Plugin

Ngoài source/package/image checks, cần:
- Verify publisher, digest/signature/provenance theo trust policy.
- So sánh **permission delta** khi upgrade.
- Đánh giá backend vs browser runtime, isolation và egress.
- Kiểm thử plugin không vượt scope và không phá host khi failure.
- Pin phiên bản, kiểm tra tương thích với IDP API.
- Có disable/rollback/incident process.

### Integration

Ngoài SCA của connector adapter, cần:
- OAuth/API scopes đúng nhiệm vụ.
- Kiểm soát outbound egress/SSRF và callback domain.
- Webhook signature, replay và event idempotency.
- Tenant/repo/service binding.
- Secret rotation/revocation và support khi vendor down.
- Kiểm tra permission diff khi vendor/API version thay đổi.

**Không coi SCA PASS là đủ cho một plugin có quyền đọc secret hay integration có quyền deploy.** Kiểm tra runtime permissions thuộc những kiểm soát **bổ sung**, không phải chức năng thay thế của vulnerability scan.

## 34. Phản hồi tại PR: mã lỗi, đối tượng và cách sửa

Developer cần thấy **lý do và đường khắc phục** ngay nơi họ đang thay đổi code.

Một check hữu ích:

~~~text
Check: idp-security / BLOCKED
Service: team-commerce/orders-api
Change: PR #184, commit abc123
Policy: standard-production-service@security-policy-7

Finding: DEPENDENCY_VULNERABILITY
Dependency: example-library 1.2.0
Location: package-lock.json (resolved dependency)
Scope: runtime dependency
Status: NEW IN THIS CHANGE
Action:
  - Update to a version evaluated by the dependency policy.
  - Re-run lockfile resolution and tests.
  - If no compatible fix, request scoped risk review.

Evidence: /assessments/assessment-2042
Documentation: /docs/security/dependency-remediation
~~~

Đây là **thông báo minh họa**, không phải kết quả thật hay khuyến nghị một phiên bản package cụ thể.

### Quy tắc UX

1. Nhãn đầu tiên trả lời **PASS/WARN/BLOCK/REVIEW/UNKNOWN**.
2. Nêu **subject**: repo/commit, dependency/image digest, environment.
3. Mã lỗi máy đọc được và lời nhắn dễ hiểu.
4. Chỉ ra file/path hoặc resource, không yêu cầu mở 10MB logs để tìm dòng đầu.
5. Cung cấp remediation và link tài liệu đúng ecosystem.
6. Nếu là false positive, có quy trình report/triage.
7. Nếu cần exception, biết reviewer, scope và thời hạn.
8. Không lộ secret hoặc token trong annotation.
9. Phân biệt **scanner failure** với "0 findings".
10. Khi có scan nhiều bước, hiển thị kết luận policy và trạng thái từng check.

## 35. Portal, CLI, API và GitOps phải thống nhất về quyết định

Cùng một artifact không thể "được phép" trong portal nhưng "không bị kiểm tra" khi cài từ CLI.

| Kênh | Trình bày phù hợp | Bằng chứng/contract chung |
| --- | --- | --- |
| **Portal** | Security tab, summary, policy reason, owner và links | Assessment ID, digest, policy version |
| **Pull request** | Required check + annotation theo file/dependency | Findings, change context |
| **CLI** | Exit code, error code, JSON, remediation | Cùng assessment và decision |
| **API** | Structured checks/errors, links, operation ID | Same backend policy decision |
| **GitOps/admission** | Đánh giá trước apply, event và deployment status | Verify digest/signature/policy |
| **Service catalog** | Inventory và badge mô tả trạng thái theo scope | Summary có timestamp và provenance |

### API minh họa

~~~http
GET /v1/security/assessments/assessment-2042
Authorization: Bearer <authorized-token>
Accept: application/json
~~~

~~~json
{
  "assessmentId": "assessment-2042",
  "subject": {
    "kind": "container-image",
    "digest": "sha256:illustrative"
  },
  "policy": "standard-production-service",
  "decision": "BLOCK",
  "reasonCodes": ["UNREVIEWED_HIGH_RISK_FINDING"],
  "checks": [
    {"type": "IMAGE_SCAN", "status": "FAIL"},
    {"type": "SBOM", "status": "PASS"},
    {"type": "PROVENANCE", "status": "PASS"}
  ],
  "nextActions": [
    {"type": "REMEDIATE", "label": "Cập nhật dependency và build artifact mới"},
    {"type": "REQUEST_REVIEW", "label": "Đề nghị thẩm định rủi ro"}
  ]
}
~~~

Mọi giá trị đều là **ví dụ**; API thật phải bảo vệ findings, paths, evidence và operation IDs theo quyền. Chỉ **API backend/admission** có thẩm quyền quyết định, không dựa vào client tự gửi `decision: PASS`.

## 36. Thời gian và tài nguyên CI: kiểm tra tốt phải vận hành được

Một pipeline mặc định cần **đủ nhanh cho vòng lặp developer** nhưng không thể giảm thời gian bằng cách bỏ kiểm tra bắt buộc.

### Cách tối ưu thực dụng

- Chạy source/secret/lockfile/IaC checks **song song** ở PR khi độc lập.
- Sử dụng incremental scanning theo commit diff khi scanner hỗ trợ, nhưng có full scan theo policy để không bỏ coverage.
- Cache dependency theo **lockfile+runtime+source policy**, có integrity và cô lập giữa mức tin cậy.
- Reuse **content-addressed artifact/evidence** khi subject digest và policy freshness hợp lệ.
- Đẩy scan sâu như full image/SBOM/provenance sang release stage nếu PR chưa có final artifact.
- Không chạy DAST nặng cho mọi chỉnh sửa README nếu không có thay đổi hành vi; vẫn giữ required checks relevant.
- Giới hạn concurrency/worker resource để tránh làm chậm toàn tổ chức.
- Hiển thị ETA thống kê hoặc thời gian đã chạy **nếu có cơ sở**, không bịa thời gian hoàn tất.
- Với scanner outage, trả trạng thái riêng và đường khôi phục, không để job treo vô hạn.

### Rủi ro của cache

Cache giúp nhanh nhưng có thể mang dependency/artifact từ nguồn không tin cậy. Không chia sẻ cache nhạy cảm giữa PR từ nguồn không tin và job ký/release đặc quyền. Cache hit phải có integrity verification, và cache **scan result** chỉ được dùng cho **đúng subject và thời hạn chính sách**.

### Đo đúng điểm nghẽn

Không chỉ đo tổng CI duration; phân tách:
- Thời gian queue runner.
- Thời gian từng loại scan.
- Thời gian chờ review.
- Thời gian download advisory DB.
- Thời gian build/sign/publish.
- Thời gian từ PR tới artifact được approve/deployed.

Nếu chậm do runner queue, giảm số rule SAST có thể không giúp nhiều.

## 37. Khi scanner, registry hoặc nguồn advisory không khả dụng

Một lỗi kết nối tới scanner không có nghĩa code có vulnerability; cũng **không cho phép kết luận PASS**.

| Tình huống | Trạng thái trung thực | Hành vi theo policy |
| --- | --- | --- |
| Scan chạy xong không phát hiện finding trong phạm vi | `PASS` với coverage/evidence | Đi tiếp nếu các check khác đạt |
| Scan phát hiện lỗi bị chặn | `BLOCK` | Remediation/review |
| Scanner chưa chạy vì job chưa được schedule | `PENDING` | Chờ |
| Scanner crash hoặc timeout | `UNAVAILABLE` hoặc `ERROR` | Retry/backoff, fail-safe theo risk |
| Advisory DB lỗi thời | `STALE_EVIDENCE` | Có giới hạn freshness; re-evaluate |
| Registry mất kết nối lúc build | `UNKNOWN/RETRYABLE` | Không giả định artifact đã/ chưa tạo |
| Signature verification không thực hiện được | `VERIFICATION_UNAVAILABLE` | Không promote artifact quyền cao nếu policy bắt buộc |
| Artifact đã bị revoke | `BLOCKED/REVOKED` | Chặn, mở incident/remediation |

### Fail safe nhưng có đường hồi phục

Với artifact dùng production, nếu signature/provenance bắt buộc không thể kiểm tra, **giữ release** là hành vi dễ giải thích. Với các check ít quan trọng hơn, tổ chức có thể có **degraded mode được định nghĩa và được duyệt**, nhưng không được tự chuyển scanner error thành green check.

User cần:
- Biết lỗi ở scanner hay ở code.
- Thấy operation/check ID, trạng thái, thời điểm cập nhật.
- Biết có tự retry không, khi nào escalation.
- Không phải tự sửa code để giải quyết scanner outage.
- Không phải gửi lại toàn bộ deployment nếu backend đã nhận operation.

## 38. Quy trình incident khi phát hiện artifact hoặc build bị xâm nhập

Một artifact đã phát hành có thể bị nghi tampered hoặc build identity bị chiếm. Các bước phòng thủ phải vượt ngoài việc báo "scan failed".

~~~mermaid
flowchart TD
    Alert["Compromise signal: artifact/build/publisher"] --> Contain["Contain: pause promotion, revoke credentials as needed"]
    Contain --> Inventory["Map digests to deployed consumers"]
    Inventory --> Assess["Assess affected services, privileges, data impact"]
    Assess --> Fix["Rebuild from trusted source / patch / rotate"]
    Fix --> Verify["Re-scan + verify new provenance and signature"]
    Verify --> Deploy["Controlled rollout / rollback to trusted digest"]
    Deploy --> Observe["Monitor and confirm remediation"]
    Contain --> Audit["Preserve audit and forensic evidence"]
~~~

### Phân biệt các hành động

- **Tạm dừng cài mới**: ngăn artifact tiếp tục phát tán.
- **Thu hồi publisher/key**: ngăn dùng danh tính bị xâm nhập, có kế hoạch rotation.
- **Cô lập plugin/runtime**: hạn chế tác động của code đang chạy.
- **Xác định deployed consumers**: dựa trên inventory theo digest, không chỉ tag.
- **Xoay secret**: nếu đã có nguy cơ truy xuất hoặc lộ credential.
- **Rebuild/replace**: tạo artifact và evidence mới từ nguồn được tin cậy.
- **Rollback**: chỉ tới digest **không bị revoke và còn đáp ứng policy**.
- **Hậu kiểm**: xác nhận deployment đã chạy digest mới và health phù hợp.

Với template bị compromise, artifact đã sinh repo/service có thể tồn tại lâu hơn template; cần kiểm kê và đánh giá từng đầu ra. Việc xóa template khỏi catalog **không tự sửa những repository đã tạo**.

## 39. Ownership: ai sửa phát hiện nào?

Một quy trình không hiệu quả nếu mọi finding đều được gán cho "security team", trong khi security không sở hữu code hay deployment.

| Loại vấn đề | Owner khởi đầu | Vai trò phối hợp |
| --- | --- | --- |
| Lỗi ứng dụng/SAST | Service owner | Security tư vấn rủi ro |
| Dependency trực tiếp/bắc cầu | Service owner hoặc template owner tùy nguồn | Platform cung cấp update tooling |
| Base image chuẩn lỗi | Platform/base image owner | Service owner nâng digest/rebuild |
| Template phát tán workflow lỗi | Template/golden-path owner | Các service owners cập nhật |
| CI reusable workflow lỗi | CI/platform owner | Security và users bị ảnh hưởng |
| Signing/provenance infrastructure | Build/publisher owner | Platform security |
| Vulnerability policy thiếu rõ | Security policy owner | Platform product owner |
| Plugin permission quá rộng | Plugin owner + runtime owner | Security reviewer |
| Integration OAuth scope | Integration owner | IAM/security |
| Scanner outage | Platform security tooling owner | Service owner được thông báo trạng thái |
| Secret bị commit | Credential owner và service owner | Security/incident response |
| Exception approval | Người có thẩm quyền theo risk policy | Service owner chịu trách nhiệm remediation |

**Product owner của IDP** cần theo dõi kết quả developer: có thể tự sửa phát hiện, mất bao lâu đến ready, có bị chặn oan hoặc vòng lặp ticket hay không. **Security owner** chịu trách nhiệm risk policy và exceptions, nhưng không nên trở thành người gỡ dependency cho tất cả service.

## 40. Đo hiệu quả bảo vệ và Developer Experience

Để kiểm tra mặc định không biến thành gánh nặng, cần metric về **coverage, độ tin cậy quyết định, khả năng sửa và thời gian tới kết quả**.

| Chỉ số | Cách đo gợi ý | Câu hỏi |
| --- | --- | --- |
| **Required-check coverage** | % repos/builds/deployments có đủ kiểm tra phù hợp | Có đường bypass? |
| **Scan completeness** | % scans chạy xong, một phần, skipped hoặc unavailable | PASS có đáng tin? |
| **Median/p95 scan latency** | Theo loại check và quy mô repo | CI đang chậm ở đâu? |
| **Time to actionable feedback** | Từ PR đến thông báo lỗi có remediation | Developer chờ bao lâu? |
| **New high-risk finding rate** | Finding mới theo thay đổi/commit, phân loại | Golden path có giảm lỗi? |
| **False-positive/appeal rate** | Tỷ lệ triage xác nhận lỗi sai hoặc không liên quan | Công cụ có gây noise? |
| **Mean/percentile remediation time** | Từ finding xác nhận tới artifact mới đạt gate | Hỗ trợ sửa có hiệu quả? |
| **Exception age/expiry compliance** | Số ngoại lệ tồn tại/hết hạn/được thu hồi | Có nợ rủi ro kéo dài? |
| **Artifact evidence coverage** | % deployed digests có SBOM/provenance/signature cần thiết | Có kiểm chứng được release? |
| **Unpinned/mutable reference rate** | Tỷ lệ build/deploy dùng mutable tag/branch | Nguy cơ TOCTOU ra sao? |
| **Time to approved release** | Từ code sẵn sàng đến artifact được cho phép | Cân bằng tốc độ và risk |
| **Vulnerability exposure window** | Từ advisory quan trọng tới remediation deployed | Vòng đời sau phát hành ra sao? |
| **Affected-consumer discovery time** | Khi incident, bao lâu tìm đủ digests/services | Inventory có hiệu quả? |
| **Security-related support tickets** | Ticket theo rule và capability | Thông báo có rõ và self-service? |

### Đừng tối ưu chỉ một con số

- Scan càng nhiều không nhất thiết tốt nếu lặp, noise lớn hoặc thiếu coverage quan trọng.
- Tỷ lệ PASS cao có thể là công cụ đã bị tắt.
- Tỷ lệ BLOCK cao có thể do template mặc định phát tán issue.
- Mean remediation time thấp có thể do đóng false positive sai.
- CI nhanh nhưng artifact không được verify ở deployment là kiểm soát thiếu.
- "Số CVE = 0" không chứng minh an toàn; mức độ phát hiện phụ thuộc tool/advisory/coverage.

Phân tích theo **capability, template version, environment, artifact kind, check category và team owner**, tránh dùng kết quả scanning để gán nhãn năng lực cá nhân.

## 41. Tình huống thực hành A: template tạo service có token trong CI workflow

**Bối cảnh:** developer tạo `payments-api` từ template `service-node-standard`. File CI sinh ra dùng token có quyền ghi repository ở tất cả job, kể cả job chạy PR code không tin cậy. Secret scanner không phát hiện token vì token chỉ được cấp runtime, không nằm trong source.

### Tại sao các scan thông thường chưa đủ?

- Secret scan có thể PASS vì **không có literal secret** trong file.
- SCA có thể PASS vì dependency không có advisory đã biết.
- SAST có thể không hiểu **trust boundary của CI job**.
- Vấn đề nằm ở **CI permission model và cách cấp credential**.

### Thiết kế sửa

1. Bổ sung **CI workflow policy check** cho event context, token permission và secrets.
2. Tách PR validation job **read-only** khỏi release job có quyền publish.
3. Không đưa signing/deploy token vào job chạy code PR chưa review.
4. Dùng workload identity ngắn hạn khi có thể, scope theo nhiệm vụ.
5. Update template nguồn, test repo được sinh.
6. Lưu version/digest template, kiểm kê service đã tạo từ bản lỗi.
7. Tạo migration guide và hỗ trợ các repo tồn tại.
8. Chạy lại check và xác minh CI thật sử dụng permissions mới.

### Câu hỏi

- Vì sao "secret scan PASS" không đủ để cho phép job này?
- Vấn đề thuộc template owner hay developer? Ai cần phối hợp?
- Làm thế nào tìm service nào được sinh từ template có lỗi?
- Có nên dừng mọi CI ngay không, hay cần đánh giá impact và quyền thực tế theo incident policy?

## 42. Tình huống thực hành B: dependency CVE trong runtime image

**Bối cảnh:** PR nâng một package. SCA của lockfile không phát hiện vấn đề mới, nhưng sau build, image scan phát hiện một OS library có advisory nghiêm trọng. Release production bị chặn.

### Phân tích

- Lockfile SCA và image scan kiểm tra **hai tập thành phần khác nhau**.
- Vấn đề có thể đến từ **base image** chứ không phải package application.
- Nếu library ở final runtime image, cần đánh giá impact/exposure theo chính sách.
- Nếu chưa có bản fix, cần mitigation hoặc exception có phạm vi/thời hạn.
- "Đã merge PR" chưa đồng nghĩa có thể deploy an toàn.

### Hành trình phục hồi

| Bước | Hành động |
| --- | --- |
| Xác minh | Kiểm tra package identity/version, image digest, advisory confidence |
| Xác định owner | Base image của platform hay layer của service |
| Sửa | Cập nhật base image/package hoặc loại dependency nếu phù hợp |
| Nếu không có fix | Đánh giá exposure/compensating controls và risk review |
| Build lại | Tạo digest mới trong build được tin cậy |
| Scan/attest lại | Image scan, SBOM, provenance, signature cho digest mới |
| Promote | Verify current policy trước staging/production |
| Runtime | Xác nhận deployment dùng digest mới và đạt health |

### Câu hỏi

- Vì sao không dùng kết quả SCA của lockfile để phủ quyết image finding?
- Nếu dependency chỉ có trong build stage, có phải an toàn tuyệt đối không?
- Nếu artifact được ký đúng nhưng có CVE, policy có thể BLOCK không?
- Một exception cho staging có dùng được ở production không?

## 43. Tình huống thực hành C: artifact đã quét bị đổi trước triển khai

**Bối cảnh:** pipeline scan image mang tag `release-candidate` và lưu báo cáo PASS. Sau đó tag bị cập nhật bởi một job khác. GitOps deployment vẫn trỏ tới tag này và tải digest mới, chưa được quét.

### Sai lầm

- Gate kiểm tra **tag**, không bind evidence với digest.
- Deploy theo reference mutable.
- Không verify tại admission.
- Không có deployed digest inventory để đối chiếu.

### Thiết kế đúng

1. Sau build, lấy immutable digest A.
2. Tất cả scan/SBOM/provenance/signature trỏ tới **subject A**.
3. Chỉ promote digest A sau policy decision.
4. GitOps manifest trỏ tới digest A hoặc resolver bảo đảm nội dung bất biến.
5. Admission verify signature/evidence cho đúng A và policy hiện hành.
6. Runtime inventory ghi digest đã chạy.
7. Nếu cần bản B, thực hiện assessment riêng cho B.

### Câu hỏi

- Nếu tag có tên version cố định như `v1.2.3`, có thể bỏ digest pinning không?
- Nếu một attestation ký hợp lệ có subject B, có được dùng để cho A deploy không?
- Những bước nào cần fail-safe khi registry/verifier mất kết nối?

## 44. Ma trận nghiệm thu end-to-end

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tạo service từ template chuẩn | CI checks xuất hiện tự động, có owner/policy |
| PR thiếu scanner config | Required gate vẫn phát hiện thiếu evidence |
| PR chứa credential thật | Chặn theo policy, không in secret, có hướng rotate/revoke |
| PR chỉ có code generated không liên quan | Tool scope được giải thích, không skip thiếu căn cứ |
| Dependency transitively vulnerable | SCA định danh và chỉ ra đường dependency |
| Package public trùng tên internal | Resolver policy ngăn nguồn không cho phép |
| Image OS package có issue | Image scan trên final digest phát hiện, dù lockfile sạch |
| IaC mở quyền mạng ngoài policy | PR annotation field/line và fix |
| CI job chạy code PR với token ghi production | Workflow policy chặn/sửa permission |
| SBOM subject không khớp image | Release gate không chấp nhận |
| Provenance builder không nằm allowlist | Release/admission BLOCK theo profile |
| Artifact bị đổi giữa scan và deploy | Digest verification chặn |
| Tag mutable nhưng digest được pin và verify | Dùng đúng artifact đã đánh giá |
| Scanner outage | `UNKNOWN/UNAVAILABLE`, không tự PASS |
| Advisory DB stale | Evidence freshness được đánh giá theo policy |
| Finding mới có confidence thấp | Triage có bằng chứng, không tự dismiss |
| Finding cũ có exception đã hết hạn | Gate đánh giá lại và thông báo owner |
| Hai scanner báo cùng issue | Deduplicate cho UX nhưng giữ nguồn evidence |
| Fix dependency ở source chưa rebuild | Không tuyên bố image production đã sửa |
| Plugin update mở thêm scope | Permission diff và review độc lập với SCA |
| Integration webhook giả | Trust/policy gateway chặn, dù scan adapter PASS |
| GitOps PR merge nhưng admission BLOCK | Deployment chưa READY, có operation/error link |
| Artifact được ký nhưng bị revoke | Admission chặn theo trust policy mới |
| Runtime dùng digest cũ sau remediation | Inventory/rollout status chỉ ra chưa hoàn tất |
| User không có quyền xem finding chi tiết | API lọc dữ liệu, vẫn có đường hỗ trợ |
| Portal và CLI đưa cùng digest | Cùng policy decision/reason codes |
| Incident publisher compromise | Tìm impacted services theo digest/template lineage |
| Baseline nhiều issue | Có chủ sở hữu và lộ trình xử lý, không mặc định bỏ qua vĩnh viễn |
| DAST trên staging | Chạy trong scope được phép, có giới hạn tải |
| Scan cache hit | Đảm bảo cùng subject/policy freshness và isolation |
| Job bị cancel hoặc timeout | Không chuyển thành PASS; có trạng thái rõ |
| Developer thử lại workflow | Không nhân đôi release side effects; history giữ nguyên |

### Given–When–Then

**Given** developer tạo service từ một golden path được hỗ trợ, **when** họ mở pull request đầu tiên, **then** những source/dependency/config checks áp dụng cho service xuất hiện mà không cần họ tự lắp từng scanner.

**Given** image đã được quét theo digest A, **when** deployment tham chiếu digest B, **then** admission không chấp nhận evidence của A làm bằng chứng cho B.

**Given** dependency SCA phát hiện CVE nhưng không đủ độ tin cậy về package identity, **when** kết quả được đưa vào policy, **then** hệ thống ghi rõ confidence và đường triage; không giả vờ có kết luận chắc chắn.

**Given** secret thật được phát hiện trong PR, **when** developer xóa chuỗi khỏi file, **then** workflow vẫn hướng dẫn thu hồi/rotate credential có nguy cơ đã lộ, không coi xóa file là toàn bộ remediation.

**Given** scanner production bắt buộc không truy cập được, **when** pipeline định promote, **then** không nhận trạng thái PASS giả; có `UNAVAILABLE` và hành vi an toàn theo policy.

**Given** artifact được ký hợp lệ nhưng scanner phát hiện issue vượt ngưỡng, **when** policy đánh giá, **then** chữ ký không tự bypass vulnerability decision.

**Given** service owner đã khắc phục dependency và build image mới, **when** rollout hoàn tất, **then** evidence cùng deployed digest và current health xác nhận resource thật đã dùng bản mới.

## 45. Lộ trình triển khai cho đội platform

### Giai đoạn 1 — Chọn golden path có lưu lượng cao

Chọn một loại service có nhiều người dùng và build artifact rõ ràng, ví dụ REST service container từ template. Xác định source/dependency/artifact inventory và những rủi ro cần bảo vệ.

### Giai đoạn 2 — Các check mặc định ở PR

Tích hợp SAST, secret, SCA/lockfile, IaC/CI config checks và feedback. Có required status với semantics PASS/BLOCK/WARN/UNKNOWN; xác định owner và trường hợp skip hợp lệ.

### Giai đoạn 3 — Bằng chứng artifact và tách quyền build

Đưa build vào runner được quản lý, tách PR/release job, quét final image, sinh SBOM/provenance/signature và pin digest. Lưu evidence theo commit/digest.

### Giai đoạn 4 — Promotion và admission policy

Áp policy ở điểm publish/promote/deploy, kiểm tra subject digest, signer/builder, vulnerability decision, revocation và environment-specific guardrails. Cập nhật service catalog với deployed digest.

### Giai đoạn 5 — Remediation workflow và chất lượng tín hiệu

Chuẩn hóa triage, owner, exceptions, docs, PR annotations, quick fixes và support. Theo dõi false positives, thời gian sửa, scanner outage, baseline backlog.

### Giai đoạn 6 — Liên tục và mở rộng

Dùng SBOM/inventory để re-evaluate advisory mới và incident. Bảo vệ template, plugin, integration, IaC và build tooling theo risk model. Cập nhật reusable pipeline qua quy trình version/compatibility và thử nghiệm hồi quy.

**Đừng bắt đầu bằng việc mua nhiều scanner rồi mới hỏi developer cần gì.** Nên chốt **risk policy, ownership, artifact identity và hành trình sửa lỗi** cùng lúc với lựa chọn công cụ.

## 46. Checklist công bố "security checks by default"

- [ ] Golden path có inventory source, dependency, artifact, runtime và owner.
- [ ] Required checks gắn với capability/môi trường từ nguồn policy tin cậy.
- [ ] Source scan, secret scan, SCA/lockfile và IaC/config checks chạy đúng giai đoạn.
- [ ] Các kiểm tra được áp dụng ở CI/backend; local hook không là ranh giới duy nhất.
- [ ] Secret finding không làm lộ lại credential; có hướng revoke/rotate.
- [ ] Dependency policy xét direct, transitive, build/runtime và đúng resolved versions.
- [ ] Registry, namespace và resolver policy giảm dependency confusion.
- [ ] License/compliance findings có owner và quy trình review phù hợp.
- [ ] Image scan gắn đúng final image digest, không chỉ Dockerfile/base tag.
- [ ] Reusable CI workflows và action dependencies được quản trị và review.
- [ ] Build runner tách input không tin cậy với quyền ký/publish/deploy.
- [ ] Artifact có SBOM, provenance/signature theo profile và subject digest khớp.
- [ ] Promotion không sử dụng ngầm kết quả scan của artifact khác.
- [ ] GitOps/admission verify current trust policy và đúng deployed digest.
- [ ] Runtime inventory liên kết digest, service, environment, owner và phiên bản.
- [ ] Đủ dữ liệu để re-evaluate khi advisory hoặc signing trust thay đổi.
- [ ] Finding có code, severity, confidence, subject, timestamp và remediation.
- [ ] Policy decision phân biệt PASS/WARN/BLOCK/REVIEW/UNKNOWN.
- [ ] Scanner SKIP/ERROR/UNAVAILABLE không bị tính như PASS.
- [ ] Baseline và advisory mới có quy tắc xử lý, không che regression.
- [ ] Exceptions có phạm vi, owner, approver, expiry, audit và review.
- [ ] Permission/config checks bao gồm template/plugin/integration theo risk.
- [ ] PR/portal/CLI/API/Git dùng chung policy decision, có link evidence.
- [ ] Developer thấy file/dependency/step bị ảnh hưởng và cách sửa.
- [ ] Log/assessment không chứa secret, token hoặc dữ liệu ngoài quyền.
- [ ] Scan cache có integrity, isolation và freshness contract.
- [ ] Có test scanner outage, tag mutation, missing evidence, policy bypass, replay.
- [ ] Có runbook incident và khả năng tìm consumers khi artifact bị revoke.
- [ ] Có owner cho scanner, policy, golden path, base image, dependency và remediation.
- [ ] Đo coverage, quality, latency, time-to-fix, exception age, deployed risk.
- [ ] Không dùng "0 CVE" hoặc "signed" làm tuyên bố an toàn tuyệt đối.

## 47. Kết luận

**Kiểm tra mã, phụ thuộc và artifact trong quy trình mặc định** là cách biến bảo mật chuỗi cung ứng thành một khả năng **được cung cấp sẵn** của Internal Developer Platform. Thay vì yêu cầu từng developer tự nhớ cài scanner, cấu hình registry, ký image và đối soát pipeline, IDP đưa các bảo đảm phù hợp vào golden paths, CI/CD, artifact registry và admission policy.

Muốn các kiểm tra ấy thực sự có giá trị, nền tảng phải biết **đúng source revision nào**, **dependency graph nào**, **artifact digest nào**, **chính sách ở thời điểm nào** và **môi trường nào** đang được đánh giá. Cùng với chữ ký, provenance, SBOM, least privilege và khả năng phát hiện rủi ro sau phát hành, đó là nền tảng để ngăn một bản đã quét bị thay thế trước deploy hoặc một dependency lỗi thời âm thầm phát tán.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, kết quả mong muốn không chỉ là nhiều check xanh. Đó là một hành trình tự phục vụ mà developer **nhận phản hồi đúng lúc, hiểu lý do bị chặn, có cách sửa và mang đến production đúng artifact đã được đánh giá**, còn đội platform có bằng chứng, owner, audit và khả năng ứng phó khi rủi ro thay đổi. Khi bảo mật và trải nghiệm nhà phát triển được thiết kế cùng nhau, **quy trình mặc định trở thành con đường vừa an toàn vừa dễ sử dụng**.
