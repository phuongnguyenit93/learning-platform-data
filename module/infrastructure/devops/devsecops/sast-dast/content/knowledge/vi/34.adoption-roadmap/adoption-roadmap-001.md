# Khảo sát hiện trạng mã nguồn, ứng dụng, pipeline và nhân lực

## 1. Vì sao cần khảo sát trước khi triển khai SAST và DAST?

Một tổ chức muốn đưa **SAST** và **DAST** vào quy trình phát triển thường bắt đầu bằng câu hỏi: nên cài **Semgrep, CodeQL hay OWASP ZAP**? Câu hỏi đó chưa đủ. Nếu chưa biết mã nguồn nằm ở đâu, ứng dụng nào đang chạy, API nào chứa dữ liệu nhạy cảm, pipeline nào thực sự phát hành phần mềm, ai sở hữu từng dịch vụ và đội ngũ có thể xử lý findings đến đâu, việc mua hoặc bật scanner có thể tạo ra rất nhiều cảnh báo mà không giảm được rủi ro.

**Khảo sát hiện trạng** giúp tổ chức hiểu chính xác:

- **Mã nguồn:** những repository, ngôn ngữ, framework, build system, dependency và nhánh phát triển nào cần được bảo vệ.
- **Ứng dụng:** các web apps, API, services, runtime environments, authentication flows, tenants và business operations đang tồn tại.
- **Pipeline:** cách code được review, build, test, deploy; nơi có thể tích hợp SAST/DAST; nơi lưu artifacts, reports và approvals.
- **Nhân lực và quy trình:** ai sở hữu code/app/platform, ai triage findings, ai có quyền phê duyệt risk và ai xử lý incident.
- **Năng lực đo lường:** hiện tổ chức biết gì về coverage, false positives, thời gian xác nhận, thời gian sửa và tình trạng tồn đọng.

Bài **“Khảo sát hiện trạng mã nguồn, ứng dụng, pipeline và nhân lực”** thuộc chương **Lộ trình áp dụng** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun tập trung phân biệt **SAST** với **DAST**, xác minh kết quả và đưa **Semgrep, CodeQL, OWASP ZAP** vào **CI/CD** cũng như vận hành thực tế. Vì vậy, kết quả khảo sát phải giúp tổ chức chọn được **phạm vi thí điểm khả thi**, xác định **điều kiện an toàn** và lập kế hoạch mở rộng có chủ sở hữu.

**Nguyên tắc:** Khảo sát để ra quyết định dựa trên bằng chứng, không phải để chấm điểm con người hoặc tạo một danh sách công cụ cần mua.

## 2. Kết quả học tập

Sau bài học, người học có thể:

1. Xác định phạm vi khảo sát, stakeholder, assets và nguồn bằng chứng.
2. Lập inventory repository, ngôn ngữ, framework, build, dependencies và owners.
3. Lập inventory ứng dụng, API, origins, runtime environments, authentication, data sensitivity và external integrations.
4. Phân tích CI/CD hiện tại: source control, pull requests, build/test, artifact registry, deployment và release gates.
5. Đánh giá SAST/DAST tools hiện có, cách cấu hình, coverage, kết quả, limitations và chi phí vận hành.
6. Khảo sát năng lực đội ngũ: secure coding, code review, triage, remediation, test automation và incident response.
7. Thu thập baseline metrics có denominator rõ ràng, tránh dùng số alert thô.
8. Xây maturity/gap assessment có bằng chứng, confidence và owner.
9. Ưu tiên pilot theo business risk, mức sẵn sàng và khả năng kiểm soát side effects.
10. Đề xuất roadmap theo giai đoạn với milestones, RACI, KPIs và điều kiện mở rộng.
11. Thiết kế quality gates không fail-open khi scanner lỗi, thiếu coverage hoặc authentication không hợp lệ.
12. Trình bày kết quả khảo sát thành một bộ hồ sơ có thể cập nhật sau mỗi chu kỳ.

## 3. Phạm vi khảo sát: sản phẩm, tổ chức và vòng đời phát hành

Khảo sát không chỉ giới hạn ở source repositories. Phạm vi tối thiểu gồm:

| Miền | Nội dung cần biết | Câu hỏi quyết định |
|---|---|---|
| **Source code** | Repositories, languages, frameworks, owners, branches | SAST có phân tích đúng source/build không? |
| **Dependencies** | Package managers, lockfiles, SBOM, private registries | Có nguồn cung cấp và version provenance không? |
| **Applications** | Web apps, APIs, services, mobile/backend surfaces | DAST target nào và route nào quan trọng? |
| **Architecture** | Ingress, service-to-service, queues, databases, identity | Data flows và trust boundaries nằm ở đâu? |
| **Environments** | Local, dev, test, staging, pre-prod, production | Có môi trường DAST an toàn và đại diện không? |
| **CI/CD** | PR, build, test, artifact, deploy, approvals | Có điểm tích hợp/gate phù hợp không? |
| **Security process** | Threat modeling, findings, risk acceptance, incident | Ai xác nhận và chịu trách nhiệm remediation? |
| **People** | Developers, AppSec, QA, platform, SRE, product | Năng lực và thời gian xử lý hiện có ra sao? |
| **Governance** | Policies, compliance, data retention, vendors | Ai có thẩm quyền và nghĩa vụ phê duyệt? |
| **Metrics** | Coverage, scan health, time-to-triage/fix, backlog | Làm sao biết chương trình cải thiện? |

**Không nên tự động quét toàn bộ assets chỉ vì chúng xuất hiện trong một inventory.** Inventory giúp xác định chủ sở hữu và phạm vi quyền; từng hoạt động DAST vẫn cần **authorization, target identity và side-effect review**.

## 4. Nguyên tắc khảo sát dựa trên bằng chứng

Mỗi nhận định quan trọng cần có **evidence, thời điểm, nguồn, owner và mức tin cậy**:

| Mức bằng chứng | Ví dụ | Cách dùng |
|---|---|---|
| **Verified** | Export repository inventory; pipeline run; deployed image digest; route list từ OpenAPI và runtime | Có thể dùng để ra quyết định trong scope đã xác minh |
| **Corroborated** | Owner phỏng vấn + CI config + một run sample nhất quán | Có thể dùng kèm giới hạn rõ |
| **Self-reported** | Team nói "mọi repo đã scan" nhưng không có report/manifest | Cần kiểm tra mẫu |
| **Assumed/unknown** | Không biết staging có dùng mail provider thật không | Không coi là an toàn; ghi gap |

Một dòng khảo sát nên có: **ID, domain, observation, evidence reference, observed_at, confidence, owner, impact, next action**. Không lưu raw secrets, access tokens, customer data hoặc source snippets rộng rãi chỉ để "đủ hồ sơ".

### 4.1. Tránh nhầm cấu hình với kết quả thực tế

- Có file workflow **không chứng minh pipeline đã chạy thành công**.
- Có scanner license **không chứng minh repository có coverage**.
- Có ZAP report **không chứng minh authenticated routes đã được truy cập**.
- Có staging URL **không chứng minh backend integrations đã tách khỏi production**.
- Có training attendance **không chứng minh developer đã biết xử lý một finding**.
- Có ticket trạng thái Closed **không chứng minh fix đã được verify trên artifact đang chạy**.

## 5. Tổ chức khảo sát: stakeholder và quyền quyết định

| Vai trò | Trách nhiệm trong khảo sát | Evidence thường cung cấp |
|---|---|---|
| **Sponsor / Engineering leader** | Mục tiêu, phạm vi, ngân sách, ưu tiên | Strategy, product/service priorities |
| **AppSec / Security champion** | Security requirements, rules, triage, risk model | Policies, threat models, finding workflow |
| **Repository owner / Tech lead** | Source inventory, build, code ownership, fix capacity | Repos, manifests, PR history |
| **Application/API owner** | Routes, actors, data, dependencies, side effects | OpenAPI, architecture, runbooks |
| **Platform/CI owner** | Runners, pipelines, secrets, artifact provenance | Workflow config, runner metrics, logs |
| **QA / Test automation** | Test fixtures, regression coverage, environment resets | Test suites, synthetic datasets |
| **SRE / Operations** | Runtime health, deployment, monitoring, incident response | Observability, release and recovery records |
| **Data/privacy owner** | Classification, retention, access, PII controls | Data catalog, privacy policies |
| **Procurement/vendor manager** | Contracts, support, licensing, data processing | Vendor terms and cost models |

**Không mặc định AppSec sở hữu mọi finding.** Nhóm phát triển thường sở hữu remediation trong code; platform sở hữu pipeline/runner; SRE sở hữu deployment/runtime; AppSec hướng dẫn triage và policy. Cần chỉ rõ **ai quyết định risk acceptance** và thời hạn review.

## 6. Khảo sát theo chuỗi giá trị từ commit tới runtime

```mermaid
flowchart LR
    A["Developer / source change"] --> B["Repository + PR review"]
    B --> C["Build + tests + SAST"]
    C --> D["Artifact registry + provenance"]
    D --> E["Deploy isolated test environment"]
    E --> F["DAST / API security tests"]
    F --> G["Findings triage + remediation"]
    G --> H["Release approval + production"]
    H --> I["Runtime monitoring + feedback"]
    I --> A
```

Ở mỗi bước cần hỏi **đầu vào nào, bằng chứng nào, chủ sở hữu nào, thất bại xử lý ra sao**. Ví dụ: SAST chạy trên PR nhưng không có source SHA trong report sẽ khó đối chiếu; DAST chạy trên staging nhưng không biết image digest sẽ khó chứng minh findings thuộc release nào.

## 7. Xác định phạm vi tổ chức và sản phẩm trước khi lấy inventory

Trước khi yêu cầu teams gửi dữ liệu, thống nhất:

1. **Business units / product groups** nào nằm trong đợt khảo sát?
2. Dịch vụ **critical** nào xử lý identity, payment, health, financial hoặc dữ liệu nhạy cảm?
3. Repositories nào thuộc sản phẩm, tooling, infrastructure-as-code hoặc shared libraries?
4. Những assets nào do vendor/third party quản lý và quyền kiểm thử tới đâu?
5. Có môi trường nào được phê duyệt cho **DAST passive, authenticated testing hoặc active testing**?
6. Những hệ thống nào **không được đụng tới** trong giai đoạn khảo sát?
7. Thời gian quan sát có bao gồm một chu kỳ release, incident và maintenance không?
8. Ai phê duyệt truy cập, evidence retention và kết luận?

**Ghi rõ exclusions** để không ai hiểu "module khảo sát" là giấy phép quét mọi domain, account hoặc vendor. Với từng asset ngoài quyền, ghi **external/third-party—owner and authorization required**, không đưa vào target list tự động.

## 8. Nguồn dữ liệu cần khảo sát

| Nguồn | Thông tin lấy | Cách xác minh |
|---|---|---|
| Git provider | Repository, branch, owners, activity | Export/API với quyền read-only |
| Build systems | Languages, build jobs, dependencies | Sample successful/failed runs |
| Artifact registry | Image/package versions, digests | Trace artifact tới commit |
| CI/CD config | SAST/DAST steps, secrets, gates | Review workflow definitions |
| API catalog | OpenAPI, GraphQL schemas, route owners | Compare runtime routes |
| Service catalog | Service dependencies, criticality, owners | Architecture review |
| Runtime platform | Deployments, ingress, environments | Verify live identity and config |
| Identity platform | Auth methods, roles, service accounts | Access model review |
| Ticketing/security platform | Findings, dispositions, aging | Sample case lifecycle |
| Observability | Errors, latency, queue, egress logs | Verify data coverage and retention |
| HR/training or team records | Role and skill coverage | Use aggregate/approved data |
| Vendor records | Licenses, terms, support, data processing | Procurement/legal review |

Ưu tiên **export tự động/read-only** để giảm công việc thủ công, nhưng cần kiểm data freshness, missing repos, pagination, archived projects và permission boundaries. Một export cũ không thể đại diện inventory hiện tại.

## 9. Repository inventory: mã nguồn nằm ở đâu?

Tối thiểu ghi:

| Field | Ví dụ | Vì sao cần |
|---|---|---|
| Repository ID/URL | `orders-service` | Định danh nguồn |
| Product/service | `orders-api` | Nối với asset runtime |
| Owner/team | `commerce-platform` | Người xử lý findings |
| Criticality | Critical/High/Medium/Low theo policy | Ưu tiên |
| Primary languages | Java, TypeScript | Chọn analyzer |
| Framework/build | Spring Boot, Gradle | Cần build context |
| Default branches | `main`, release branches | Xác định coverage |
| Activity | Commit/PR gần nhất | Phát hiện repo stale |
| Repository type | App, library, IaC, tool | Chọn scope rules |
| Visibility | Private/internal/public | Access and data risk |
| Security config | Semgrep/CodeQL config | Đánh giá baseline |
| Last successful scan | Timestamp + run ID | Đánh giá coverage thực |
| Exclusions | Paths/rules with rationale | Đánh giá false negatives |
| Artifact link | Image/package digest | Nối source với runtime |

### 9.1. Các trường hợp dễ bị bỏ sót

- **Archived repositories** vẫn có package/container đang được deploy hoặc được consumers dùng.
- **Forks/templates** có thể chứa secrets hoặc source không còn được duy trì.
- **Monorepos** có nhiều products và owners khác nhau; một scan pass không nói mọi module được cover.
- **Generated code/vendor directories** có thể được exclude hợp lý nhưng phải ghi rõ.
- **Infrastructure-as-code, build scripts và deployment manifests** cũng ảnh hưởng security posture.
- **Private submodules** hoặc package sources có thể không được scanner/build runner truy cập.
- **Repositories không hoạt động** có thể vẫn cung cấp library được deploy; đừng tự loại khỏi scope.

## 10. Phân loại ngôn ngữ, framework và build context

SAST phụ thuộc khả năng parse/analyze code và cách build. Ghi chi tiết:

| Nhóm | Thông tin khảo sát | Hệ quả cho triển khai |
|---|---|---|
| Java/Spring | Gradle/Maven, modules, bytecode, Spring security | CodeQL database build, Semgrep rules, framework models |
| JavaScript/TypeScript | npm/pnpm/yarn, monorepo, frontend/backend | Paths, generated bundles, framework-aware rules |
| Python | Poetry/pip, runtime, frameworks | Dependency/build context, source paths |
| .NET | SDK, solutions, build configuration | Build-based analysis and runner setup |
| Go | Modules, generated code, build tags | Package/module coverage |
| C/C++ | Build system, compilation database | Extraction/configuration complexity |
| IaC | Terraform, Kubernetes, Helm | Policy/config scanning separate from app code |
| Shell/CI | Scripts, workflow definitions | Secret and command-injection review |

**Không ghi "Java covered" chỉ vì một repository Java có report.** Cần biết **module nào, source nào, generated files nào, query/ruleset nào và có build/extraction errors không**. Với CodeQL, database extraction/query completion là một phần của evidence; với Semgrep, cần biết skipped files, parse errors và rule selection.

## 11. Dependency và supply-chain context

Khảo sát SAST không thay thế inventory dependency:

- Package managers, manifests và lockfiles.
- Internal/private registries và mirror configuration.
- Direct/transitive dependencies và version pinning.
- Build plugins, code generators, base images và runtime libraries.
- SBOM/provenance, artifact signing và release process nếu có.
- Dependency update ownership, patch cadence và exception policy.

**Semgrep/CodeQL** có thể giúp phân tích source patterns/dataflow; dependency/SCA và container/IaC scanning có phạm vi riêng. Đừng gọi một công cụ SAST là chương trình AppSec đầy đủ. Xác định **những control đã có, thiếu và nằm ở pipeline nào**.

## 12. Liên kết repository với ứng dụng đang chạy

Một khoảng trống thường gặp là tổ chức biết repo nhưng không biết nó đang deploy ở đâu. Xây mapping:

```mermaid
flowchart TD
    R["Repository + commit SHA"] --> B["Build job"]
    B --> A["Artifact digest"]
    A --> D1["Development deployment"]
    A --> D2["Staging deployment"]
    A --> D3["Production deployment"]
    D2 --> T["DAST run + target identity"]
    R --> S["SAST run + ruleset/query pack"]
    S --> F["Findings"]
    T --> F
    F --> O["Owner + remediation ticket"]
```

Nếu không truy được **commit → build → digest → deployment → DAST run**, findings có thể gắn nhầm version. Khảo sát cần tìm những bước thủ công/đổi tag mutable như `latest`, rebuild khác source, config drift và deploy không có provenance.

## 13. Application inventory: hệ thống nào thực sự đang tồn tại?

Với mỗi application/service, ghi:

- **Service ID, name, product, owner, criticality**.
- **Business purpose**, user populations, internal/external exposure.
- **Origins, hostnames, ports, environments**, ingress/gateway.
- **Runtime artifact/image digest, source SHA, config revision**.
- **APIs, routes, methods, protocols**, OpenAPI/GraphQL/async interfaces.
- **Authentication and authorization**: anonymous, user, admin, service-to-service, tenant.
- **Data classification**: public, internal, confidential, regulated/PII theo policy.
- **Downstream dependencies**: DB, cache, queue, mail, payment, webhook, identity.
- **Side effects**: create/update/delete, notifications, exports, external calls.
- **Monitoring/incident owner**, backup/recovery and test environment readiness.

### 13.1. Một URL không phải là một application inventory

Một ứng dụng SPA có thể có một hostname nhưng hàng trăm API operations, nhiều roles, GraphQL mutations, WebSockets và background jobs. Một API gateway có thể định tuyến nhiều microservices. DAST inventory phải thể hiện **origin + route/operation + method + actor + environment**, không chỉ hostname.

## 14. API và attack-surface inventory

Với mỗi API group, khảo sát:

| Trường | Nội dung |
|---|---|
| **API identity** | Service, base path, version, owner |
| **Exposure** | Public, partner, internal, admin-only |
| **Protocol** | REST, GraphQL, SOAP, gRPC, WebSocket |
| **Specification** | OpenAPI/schema, version, last updated |
| **Operations** | Path, method, operation ID, query/mutation |
| **Actors** | Anonymous, user, tenant admin, service account |
| **Authorization** | Role, object ownership, field-level, tenant boundaries |
| **Data** | Public/internal/PII/payment or other classification |
| **Side effects** | DB writes, events, emails, payments, callbacks |
| **Rate and limits** | Quotas, throttles, lockout and retry behavior |
| **Test readiness** | Synthetic fixtures, credentials, reset, audit logs |
| **Out-of-scope** | Vendor endpoints, destructive operations, sensitive routes |

OpenAPI là nguồn tốt để bắt đầu, nhưng có thể **lỗi thời hoặc thiếu routes nội bộ**. Đối chiếu schema với gateway config, runtime route catalog, code annotations và owner interviews. Mỗi mismatch cần có owner và quyết định: cập nhật schema, bổ sung route, hay xác nhận endpoint đã retired.

## 15. Data flow và trust boundary

Khảo sát một vài luồng dữ liệu quan trọng thay vì cố vẽ mọi chi tiết cùng lúc:

```mermaid
flowchart LR
    U["Browser / mobile / partner"] --> G["API gateway / WAF"]
    G --> A["Application service"]
    A --> DB["Database"]
    A --> Q["Queue / event bus"]
    Q --> W["Background workers"]
    W --> P["Payment / mail / webhook provider"]
    A --> I["Identity provider"]
    A --> O["Object storage"]
    A --> L["Logs / telemetry"]
```

Đánh dấu **trust boundaries**, nơi dữ liệu đi từ user/partner vào hệ thống, nơi service đổi identity, nơi queue chuyển context và nơi dữ liệu rời khỏi tổ chức. Các đường này giúp:

- Xác định nguồn dữ liệu và sink cho SAST/CodeQL.
- Chọn routes/actors cần authenticated DAST.
- Phát hiện integrations cần mock hoặc egress controls.
- Đánh giá secrets, PII, token propagation và log redaction.
- Xác định owner cho mỗi boundary và remediation.

## 16. Authentication và authorization readiness

Một DAST authenticated scan chỉ hữu ích nếu identity test đại diện đúng và có thể xác minh:

| Hạng mục | Câu hỏi khảo sát | Evidence |
|---|---|---|
| Login flow | Form, OAuth/OIDC, SAML, MFA, client certificate? | Auth design/approved test flow |
| Session | Cookie, bearer token, refresh, expiry, rotation? | Redacted session behavior |
| Roles | User, support, admin, service identity? | Role matrix |
| Tenants | Có isolation theo tenant/organization không? | Synthetic tenant fixtures |
| Object authorization | Ownership/relationship checks ở đâu? | API authorization tests |
| CSRF | Cookie-based state changes có protection không? | Security config/tests |
| Logout/expiry | Token invalidation và session expiry hoạt động? | Test evidence |
| Test credentials | Ai cấp, scope, expiry, rotation, revoke? | Secret manager record |
| Lockout/rate limit | Login scanner có làm khóa test user? | Auth telemetry and limits |
| SSO/third party | Có host ngoài scope trong login flow không? | Identity owner approval |

**Không lấy tài khoản admin production làm scan identity mặc định.** Ưu tiên **least-privilege synthetic accounts**, quyền được duyệt, tenant riêng và khả năng thu hồi. Nếu chưa có test identity an toàn, DAST authenticated readiness là **gap**, không phải lý do dùng credential thật.

## 17. Dữ liệu nhạy cảm và privacy constraints

Phân loại data theo policy của tổ chức, tối thiểu xem:

- PII và thông tin tài khoản.
- Credentials, session cookies, API keys, signing keys.
- Financial/payment data.
- Health/regulated data nếu có.
- Source snippets, stack traces và internal hostnames.
- Request/response bodies có thể chứa customer payloads.
- Test exports, screenshots, SARIF, ZAP/Burp projects và CI artifacts.

Với từng nhóm, xác định **data minimization, redaction, access, retention, encryption, residency và deletion**. Một scanner report có thể vô tình chứa raw secrets hoặc PII. Khảo sát cần xác định nơi report được lưu, ai đọc được và có bị đưa vào pull request/public logs không.

## 18. Side-effect inventory và DAST safety readiness

DAST target readiness cần khảo sát không chỉ routes mà cả **tác động downstream**:

| Hạng mục | Câu hỏi | Dấu hiệu chưa sẵn sàng |
|---|---|---|
| Database | Có schema/tenant test riêng? Có snapshot/reset? | Shared production DB |
| Queue/event bus | Topic/consumer staging riêng? | Worker dùng chung production topic |
| Email/SMS | Sink/mock hay provider thật? | Production API key được mount |
| Payment | Sandbox credentials, test account, spend cap? | Real payment credentials |
| Webhook | Owned test receiver, egress allowlist? | Callback arbitrary URL |
| Object storage | Bucket test riêng, lifecycle/cleanup? | Shared customer bucket |
| Identity | Synthetic actors, lockout monitoring? | Admin credentials không giới hạn |
| Rate limits | Request budget, RPS/in-flight controls? | Không có throttling/monitoring |
| Recovery | Có owner và rollback/reset procedure? | Không biết khôi phục data |
| Observability | Audit, trace, egress logs, sentinels? | Không thể xác minh side effects |

**Không xếp một staging environment là "safe for active DAST"** nếu chưa xác minh các điểm trên. Môi trường có thể đủ cho passive observation nhưng chưa đủ cho spider rộng hoặc active scan; readiness nên được gắn với **loại hoạt động cụ thể**.

## 19. Phân tầng môi trường và loại kiểm thử được phép

| Môi trường | SAST | DAST passive/manual | Authenticated API tests | Active DAST |
|---|---|---|---|---|
| Developer local | Có, theo code policy | Có trên local app | Có với synthetic data | Chỉ trong lab được kiểm soát |
| Shared development | Có | Theo scope/owner | Khi test identities riêng | Không mặc định |
| Isolated test | Có | Có sau preflight | Có với fixtures/reset | Có thể sau approval |
| Staging/pre-prod | Có | Có trong change window | Có với least privilege | Theo risk approval/guardrails |
| Production | SAST source/build vẫn có | Chỉ khi được phê duyệt | Chỉ test đã được phê duyệt | Không mặc định; thường bị hạn chế nghiêm ngặt |

Bảng là **khung tham khảo**, không thay policy của tổ chức hoặc hợp đồng với chủ tài sản. Production DAST cần đánh giá riêng về traffic, data, rate, business hours, monitoring và emergency stop; không được suy quyền từ việc đội có thể truy cập URL.

## 20. Khảo sát CI/CD: commit, build, test và deploy

Với từng pipeline family, ghi:

- Source provider, branch/PR rules và required reviews.
- Build commands, language versions, dependency resolution và test stages.
- Runner type, network access, CPU/RAM, concurrency và queue.
- Secrets injection, permissions, token scopes và fork PR behavior.
- Artifact creation, signing, digest, provenance và registry.
- Deploy mechanisms, approvals, rollback và environment promotion.
- Existing security checks, scan schedules, report destinations.
- Gate behavior khi tool timeout, report missing hoặc findings xuất hiện.
- Exception process, owners, expiry và audit.

### 20.1. Tìm điểm tích hợp SAST

Các điểm thường dùng:

| Điểm | Lợi ích | Điều cần khảo sát |
|---|---|---|
| Developer IDE/local | Feedback sớm | Developer workflow và rule noise |
| Pre-commit | Ngăn lỗi đơn giản trước commit | Latency và bypass behavior |
| Pull request | Review trước merge | Incremental/full scan semantics |
| Main branch | Coverage rộng, baseline | Schedule, runner capacity |
| Release build | Kiểm tra artifact sắp phát hành | Source/artifact provenance |

**Không chỉ chọn PR scan.** Full scheduled scans có thể phát hiện vấn đề ở paths/modules không được PR chạm tới; release checks giúp xác nhận đúng source/artifact. Cần tránh chạy trùng lặp quá nhiều mà không có mục tiêu rõ.

## 21. Tìm điểm tích hợp DAST

DAST cần **ứng dụng đang chạy**, vì vậy khảo sát:

1. Có deployment tự động tới ephemeral/isolated test environment không?
2. Có thể pin **image digest/config revision** để biết đúng bản được scan không?
3. Test data/tenants có được tạo và reset tự động không?
4. Có test credentials cho anonymous/user/admin roles và secret rotation không?
5. Có API specs/route inventories đủ mới không?
6. Có thể theo dõi HTTP requests, target health, DB writes, queue events và egress không?
7. Có test window, rate/concurrency limits và stop conditions không?
8. Có quy trình cleanup và incident escalation không?

Nếu chưa có môi trường an toàn, có thể bắt đầu bằng **API regression tests trên local/isolated fixtures** và DAST passive/manual scope hẹp. Không nên ép active scanner vào staging dùng chung chỉ để đáp ứng KPI.

## 22. CI/CD capability matrix

Một bảng capability cho từng pipeline giúp nhìn thấy lỗ hổng vận hành:

| Capability | Absent | Partial | Established |
|---|---|---|---|
| Repository inventory | Không có owner map | Một phần teams | Có ID/owner/criticality và refresh |
| SAST | Chạy thủ công/không có | Một số repos/rules | Required scope, reports, triage |
| DAST | Chạy ad hoc | Một vài staging | Approved targets, identities, health checks |
| Artifact provenance | Tag mutable | Có SHA ở một số bước | Commit→build→digest→deploy trace |
| Secrets | Hardcoded/manual | Một số secret stores | Least privilege, rotation, audit |
| Findings workflow | Email/spreadsheet | Ticketing chưa chuẩn | Dedup, owners, SLA/risk, verify |
| Quality gates | Không có | Chỉ chặn một số findings | Fail closed, exception audit |
| Telemetry | Không theo dõi | Logs rời rạc | Metrics/traces/egress/scan health |
| Recovery | Thủ công/không rõ | Runbook một phần | Tested reset/rollback and incident path |

Mức độ "Established" phải dựa trên **sample evidence và vận hành thực**, không phải chỉ có cấu hình khai báo.

## 23. Khảo sát Semgrep: từ cài đặt tới kết quả có thể hành động

Với Semgrep, kiểm:

- Repository và language coverage.
- Ruleset: built-in, organization rules, custom rules, version/revision.
- Config mode và cách rule được chọn cho từng repo.
- Paths/includes/excludes, generated code và test code policy.
- Parse errors, skipped files, timeouts và scan exit behavior.
- PR comments/SARIF/JSON integration và report retention.
- Baseline/ignore/suppression có owner, rationale, expiry không?
- Findings có liên kết source SHA, rule ID, file/line và ticket không?
- Developers có thể xác minh source-to-sink và tạo regression tests không?

**Chỉ số không nên dừng ở "Semgrep installed".** Hãy lấy một mẫu repository, kiểm số files/rules được đánh giá, report health, findings trùng, false-positive dispositions và thời gian xử lý.

## 24. Khảo sát CodeQL: build/extraction và query coverage

Với CodeQL, kiểm:

- Languages và repositories được hỗ trợ theo setup hiện tại.
- Build mode, build scripts, dependency access và runner requirements.
- Database extraction success, missing modules và generated code.
- Query suites, query pack versions và customization.
- Query timeouts, resource use và incomplete analysis.
- SARIF upload/processing status, alert state và source revision.
- Private repositories, forks, monorepos và branch coverage.
- Người có thể đọc dataflow/path explanations và validate source/sink.

**Một CodeQL run kết thúc với report không đồng nghĩa mọi query/module đã phân tích thành công.** Ghi riêng database extraction, query evaluation, report publication và alert ingestion.

## 25. Khảo sát OWASP ZAP: runtime, context và scan safety

Với ZAP, kiểm:

- Version, add-ons, rules và scan policies.
- Target origins, contexts, include/exclude patterns và redirect behavior.
- Passive, spider, AJAX spider, active scan và API import đang được dùng ở đâu.
- Authentication/session management, test users, roles, token refresh/expiry.
- Route/method coverage và authenticated positive controls.
- Passive queue completion, timeouts, alerts, report export.
- Rate limits, concurrency, maximum URLs/runtime và stop conditions.
- Data mutations, queues, mail/payment/webhook adapters và network egress.
- Raw HTTP evidence redaction, report storage và access control.

**ZAP chạy được không đồng nghĩa target an toàn để crawl/active scan.** Đánh giá readiness theo **mode**, route set và side effects. Một staging có thể chỉ sẵn sàng cho passive checks trên safe-read routes.

## 26. Tool overlap và những khoảng trống không tool nào tự giải quyết

| Nhu cầu | SAST | DAST | Cần thêm |
|---|---|---|---|
| Source-to-sink path | Semgrep/CodeQL phù hợp | Không thấy source path trực tiếp | Code review, dataflow models |
| Runtime header/cookie | Có thể tìm cấu hình/source | ZAP quan sát response | Browser/API tests |
| Authentication/authorization | Có thể review guards | Cần actor/route requests | Role/tenant matrix, manual review |
| Business workflow abuse | Source analysis hỗ trợ | DAST/API tests có fixtures | Threat modeling/business logic tests |
| External egress | Có thể tìm HTTP client/config | ZAP không thấy mọi backend calls | Network policy, egress telemetry |
| Dependency vulnerabilities | Một số khả năng tùy tool/config | Không đủ để đánh giá packages | SCA/SBOM/container scanning |
| Cloud/IaC misconfiguration | Một số rules có thể hỗ trợ | Runtime view hạn chế | IaC/cloud posture controls |
| Production incident | Không phải chức năng scanner | Không phải chức năng scanner | Monitoring, IR, audit |

Kết quả khảo sát cần ghi **tool capability gap** để không kỳ vọng một scanner giải quyết mọi loại rủi ro. SAST, DAST, SCA, IaC, secrets, container scanning, threat modeling và incident response bổ sung cho nhau.

## 27. Khảo sát finding lifecycle và remediation capacity

Theo một số findings đại diện, theo dõi:

1. Alert được tạo ở đâu và gắn với source/target version nào?
2. Ai triage? Có risk model và evidence criteria không?
3. Duplicate/fingerprint được xử lý ra sao?
4. False positive cần lý do, reviewer và expiry không?
5. Risk acceptance có owner, scope, expiry và compensating controls không?
6. Ticket có team/individual owner, deadline và escalation không?
7. Fix có regression test và security retest không?
8. Deployment có được xác minh trên đúng artifact không?
9. Reopened findings được ghi lại hay tạo ticket mới/reset clock?
10. Metrics có hiển thị case đang mở, backlog age và scan completeness không?

**Không dùng một con số MTTR duy nhất để đánh giá maturity.** Cần tách signal→ingest, ingest→triage, confirm→fix, fix→verified deployment và hiển thị các case chưa đóng.

## 28. Khảo sát nhân lực: có ai đủ khả năng dùng và xử lý kết quả?

Đánh giá năng lực theo **vai trò và công việc thực tế**, không chỉ theo chức danh:

| Nhóm | Năng lực cần có | Bằng chứng phù hợp |
|---|---|---|
| Developer | Secure coding, đọc findings, sửa root cause, viết regression test | PR samples, fix reviews |
| Tech lead | Threat modeling, design review, risk trade-offs | Design decisions, review records |
| AppSec | Rule tuning, source-to-sink validation, triage, risk model | Finding dispositions, custom rules |
| QA/security testing | API test, auth/session, fixtures, negative controls | Test suites, coverage matrix |
| Platform/CI | Runner hardening, secret scope, artifact provenance, gate reliability | Workflow reviews, pipeline evidence |
| SRE/Operations | Monitoring, stop conditions, incident response, recovery | Runbooks, drills |
| Product owner | Business impact, release prioritization, risk acceptance | Risk decisions, exception records |
| Management | Sponsorship, staffing, metrics governance | Roadmap decisions, capacity commitments |

### 28.1. Kỹ năng SAST

Khảo sát xem đội ngũ có thể:

- Đọc rule ID, source location, dataflow/source-to-sink trace.
- Phân biệt dangerous pattern với exploitability/reachability trong context.
- Tìm validation, sanitization, authorization guards và trust boundaries.
- Nhận ra generated code, framework behavior và false positives.
- Viết regression tests để chứng minh fix và ngăn tái diễn.
- Review suppression/exclusion có rationale, owner và expiry.

### 28.2. Kỹ năng DAST

Khảo sát xem đội ngũ có thể:

- Xác định target, scope, methods, actors và test window.
- Dùng proxy/HTTP history để đọc request/response.
- Xác minh session còn hiệu lực và đúng actor.
- Thiết kế positive/negative authorization controls.
- Nhận biết crawler/active scan side effects và external egress.
- Triage risk/confidence/evidence và phân biệt scan incomplete.
- Dừng quét, lưu bằng chứng, xử lý incident và cleanup fixtures.

**Nếu không có người đủ năng lực giám sát active DAST, chưa nên mở rộng active scan.** Có thể đầu tư đào tạo, hướng dẫn có giám sát và bắt đầu từ passive/API regression tests an toàn.

## 29. Năng lực và dung lượng xử lý findings

Một chương trình có thể tạo nhiều findings hơn khả năng remediation. Khảo sát:

- Số developers/teams và tỷ lệ thời gian có thể dành cho security work.
- AppSec capacity cho triage, rule tuning, architecture review và coaching.
- Số findings trung bình theo repo/service và theo severity/risk.
- Tỷ lệ findings có owner, thời gian chờ triage và backlog aging.
- Khả năng sửa framework/shared library để xử lý root causes hàng loạt.
- Release cadence, change freeze và thời gian chờ production deployment.
- QA capacity cho security regression và test data reset.
- On-call/incident capacity trong scan windows.

### 29.1. Tính năng lực theo workload thay vì headcount đơn giản

Ví dụ một tháng có 400 alert occurrences nhưng sau correlation chỉ còn 120 logical cases; 30% cần manual investigation, mỗi case trung bình 25 phút. Đây là **ước tính minh họa**, chưa bao gồm remediation, false positive tuning, retests và incident work. Cần đo workload thực qua pilot trước khi cam kết SLA/coverage toàn tổ chức.

Không quy mọi findings thành ticket riêng nếu cùng root cause; ngược lại, không gộp findings có owner/remediation khác nhau chỉ để giảm số. **Dedup logic và case ownership** ảnh hưởng trực tiếp đến năng lực cần thiết.

## 30. Quy trình phát triển và văn hóa bảo mật

Phỏng vấn và quan sát một vài PR/release để biết:

| Chủ đề | Câu hỏi |
|---|---|
| Security requirements | Security acceptance criteria được ghi ở đâu? |
| Design review | Khi nào có threat modeling/architecture review? |
| Code review | Có checklist về input, authz, secrets, logging không? |
| PR feedback | Developers nhận scanner results ở đâu và ai giúp xử lý? |
| Risk decisions | Ai có quyền chấp nhận risk và thời hạn bao lâu? |
| Learning loop | Findings/incident có chuyển thành rules/tests/training không? |
| Release pressure | Có quy trình xử lý blocking security findings khi gần deadline không? |
| Blameless improvement | Metrics dùng để cải thiện workflow hay đánh giá cá nhân? |

**Maturity không chỉ là tool adoption.** Nếu findings bị đóng để đạt chỉ tiêu, developers không hiểu evidence, hoặc security team không có quyền hỗ trợ owners, pipeline có thể có nhiều scanner nhưng hiệu quả thấp.

## 31. Khảo sát governance, policy và risk acceptance

Kiểm tra có tài liệu và người phê duyệt cho:

- Secure development policy và minimum security requirements.
- SAST/DAST scope, frequency, rule/query packs và version management.
- Severity/risk classification, triage deadlines và escalation.
- False-positive dispositions và suppressions.
- Risk acceptance, compensating controls, expiry và re-review.
- DAST authorization, target allowlists, active scan approval.
- Secrets, scanner tokens, test identities và report retention.
- Incident response khi scanner gây mutation hoặc external egress.
- Vendor/third-party assessment, license and data processing terms.
- Quality gate exceptions và audit trail.

**Policy phải phân biệt "scan required" với "scan permitted".** Một ứng dụng có thể cần DAST nhưng target hiện chưa an toàn để active scan; khi đó cần kế hoạch chuẩn bị môi trường và một loại kiểm thử phù hợp trong thời gian chuyển tiếp.

## 32. Baseline metrics: số liệu nào cần thu trước pilot?

Một baseline khả dụng:

| Nhóm | Metric | Denominator/định nghĩa |
|---|---|---|
| Inventory | Repositories mapped to owner | Tổng repos trong source provider thuộc scope |
| Inventory | Applications mapped to runtime | Tổng applications/services thuộc scope |
| SAST coverage | Required repos/modules scanned successfully | Tổng repos/modules bắt buộc |
| SAST health | Incomplete/failed scans | Tổng scan runs yêu cầu |
| DAST coverage | Required route×actor×method assertions verified | Tổng assertions trong inventory đã duyệt |
| DAST health | Runs completed with target identity/queue complete | Tổng runs bắt buộc |
| Findings | Unique confirmed findings by risk | Logical cases sau correlation |
| Quality | False-positive disposition rate | Unique alerts đã adjudicate |
| Workflow | Time to triage / confirm / fix / verify | Event definitions and cohorts |
| Backlog | Open cases by age and risk | Cases còn mở tại snapshot |
| Operations | Unexpected mutations/egress during DAST | Runs có telemetry đủ |
| Adoption | Teams using workflow with owner support | Teams trong pilot/rollout scope |

**Không lấy số findings giảm làm bằng chứng bảo mật tốt hơn** nếu scan coverage, ruleset, route inventory hoặc authentication coverage cũng giảm. Cần giữ denominators và scan health bên cạnh metrics chất lượng.

## 33. Đánh giá maturity: mô hình 5 mức tham khảo

Một mô hình đơn giản để thảo luận:

| Mức | Tên | Dấu hiệu |
|---:|---|---|
| **1** | Ad hoc | Quét thủ công, không inventory, findings rời rạc |
| **2** | Repeatable | Có tool/config cơ bản, một số repo/pipeline, xử lý ticket chưa đồng nhất |
| **3** | Integrated | SAST ở PR/build, DAST ở test env có scope, owners/gates/metrics rõ |
| **4** | Managed | Coverage có đo, rules/auth/fixtures được quản lý, exceptions và operations có audit |
| **5** | Optimized | Feedback loops, risk-based automation, root-cause trends và cải tiến liên tục |

Maturity cần đánh giá **theo domain**, không gán một nhãn chung cho toàn tổ chức. Ví dụ SAST có thể ở mức 3 nhưng DAST ở mức 1 vì chưa có authenticated staging environment; workforce triage có thể ở mức 2 dù pipeline tool đã tích hợp.

### 33.1. Không dùng maturity level làm chứng nhận tuân thủ

Đây là **mô hình quản trị nội bộ minh họa**, không phải tiêu chuẩn chứng nhận, audit framework hay thang đo phổ quát. Nếu tổ chức cần đáp ứng một tiêu chuẩn cụ thể, hãy mapping controls/evidence tới yêu cầu được công nhận và đánh giá bởi người có thẩm quyền.

## 34. Scoring: đánh giá từng control có evidence

Có thể chấm một control theo thang:

| Điểm | Diễn giải |
|---:|---|
| **0** | Không có hoặc chưa biết |
| **1** | Thực hiện thủ công/không nhất quán |
| **2** | Có quy trình/config ở một phần scope |
| **3** | Áp dụng lặp lại, có owner và evidence |
| **4** | Đo được hiệu quả, exception có quản lý |
| **5** | Có feedback loop và cải tiến dựa trên dữ liệu |

Mỗi điểm phải có **evidence reference, confidence và scope**. Nếu không có evidence, ghi **unknown/0 theo rubric nội bộ**, không nâng điểm dựa vào lời hứa. Có thể thêm **N/A** nếu control thực sự không áp dụng, kèm lý do và người duyệt.

### 34.1. Không tính trung bình che mất một control critical

Một service có điểm trung bình cao nhưng không có network egress isolation cho DAST active có thể vẫn **không đủ điều kiện active scan**. Do đó cần **hard blockers** bên cạnh điểm maturity. Không dùng trung bình số học để bù cho một control bắt buộc chưa đạt.

## 35. Ví dụ assessment matrix

Toàn bộ điểm dưới đây là **giả định cho một tổ chức giả lập**, dùng để minh họa cách ghi kết quả:

| Domain | Score giả định | Evidence | Gap / next action |
|---|---:|---|---|
| Repo inventory | 3/5 | Git export + owner map | Bổ sung archived/shared repos |
| Java SAST | 2/5 | Một số PR scans | Chuẩn hóa modules và CodeQL extraction |
| JS SAST | 3/5 | Semgrep PR reports | Kiểm generated files/exclusions |
| API inventory | 2/5 | OpenAPI không đồng nhất | Reconcile runtime routes |
| DAST staging | 1/5 | ZAP chạy ad hoc | Isolate environment, auth identities |
| Side-effect isolation | 0/5 | Mailer dùng config chưa xác minh | BLOCK active DAST cho tới khi tách |
| CI artifact provenance | 2/5 | Build IDs có nhưng tag mutable | Gắn immutable digest |
| Finding triage | 2/5 | Ticket có nhưng owner thiếu | Chuẩn hóa disposition và ownership |
| Workforce | 2/5 | Một security champion | Training có hands-on triage |
| Metrics | 1/5 | Chỉ đếm alerts | Bổ sung coverage/time/backlog |

**Kết luận hợp lý:** có thể pilot SAST rộng hơn trên repos đủ quyền và có owner; DAST chỉ nên chạy ở target local/isolated có test fixtures cho đến khi side-effect isolation đạt điều kiện tối thiểu. Không lấy điểm DAST thấp làm lý do ép chạy trên staging chưa an toàn.

## 36. Phân biệt risk, readiness và feasibility khi chọn pilot

Một pilot tốt không nhất thiết là service có score cao nhất hoặc thấp nhất. Xem ba trục:

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Business risk** | Nếu có lỗ hổng, impact/exposure ra sao? | API quản lý tài khoản/payment quan trọng |
| **Readiness** | Có owner, build, environment, fixtures, telemetry không? | Team có staging cô lập và test identities |
| **Feasibility** | Có thể hoàn tất trong thời gian/nguồn lực không? | Một repo Java, một API có OpenAPI |

Ưu tiên **risk cao nhưng có thể tạo readiness trong pilot**, hoặc chọn một service có đại diện kiến trúc nhưng blast radius kiểm soát được. Với critical systems chưa sẵn sàng, bắt đầu bằng inventory, threat modeling, SAST và chuẩn bị environment; không ép DAST active ngay.

### 36.1. Ma trận lựa chọn pilot minh họa

| Candidate | Risk | Readiness | Feasibility | Quyết định gợi ý |
|---|---|---|---|---|
| Shared Java library | High reach via consumers | High | High | SAST pilot trước |
| Orders API staging | High business impact | Medium | Medium | DAST passive/safe API tests sau isolation |
| Legacy admin portal | High exposure | Low | Low | Inventory + remediation prep |
| Internal docs app | Low/Medium | High | High | Dùng làm pilot học workflow |

Đây là ví dụ; quyết định thực cần owner approval và evidence. Không ưu tiên chỉ vì tool hỗ trợ language dễ nhất nếu service không có business owner hoặc deployment identity.

## 37. Gap analysis: từ observation đến hành động

Mỗi gap cần được mô tả theo cấu trúc:

1. **Observation:** hiện trạng đã quan sát.
2. **Expected state:** yêu cầu hoặc target capability.
3. **Evidence:** nguồn, timestamp, confidence.
4. **Risk/impact:** nếu không xử lý thì hậu quả gì?
5. **Root cause:** process, people, technology, ownership hay governance.
6. **Action:** thay đổi cụ thể và deliverable.
7. **Owner:** một accountable owner và contributors.
8. **Priority/dependency:** mức ưu tiên và điều kiện tiên quyết.
9. **Due/review date:** mốc và thời điểm đánh giá lại.
10. **Acceptance evidence:** bằng chứng để đóng gap.

### 37.1. Ví dụ một gap tốt và một gap yếu

**Yếu:** "Cần cải thiện DAST và nâng cao nhận thức."

**Có thể hành động:** "Orders API staging hiện dùng mailer adapter chưa xác minh; chưa có egress telemetry và test tenant riêng. Owner: Orders + Platform. Hành động: thay provider bằng stub, tách queue/topic, áp egress deny-by-default và thêm canary/side-effect sentinel. Chỉ mở authenticated crawler sau khi negative egress test và recovery drill có evidence."

## 38. Ưu tiên backlog khảo sát và roadmap

Có thể phân loại:

- **P0 — Blocker:** quyền kiểm thử không rõ, secrets production trong staging, shared production data/queues, không có stop/incident owner.
- **P1 — High:** thiếu repo/service owner, không truy được artifact identity, SAST không scan modules quan trọng, auth coverage không kiểm được.
- **P2 — Medium:** report/triage workflow chưa chuẩn, false positives cao, metrics thiếu denominator, thiếu training.
- **P3 — Improvement:** dashboards, rule customization, automation tối ưu, advanced DAST scenarios.

**Priority không phải chỉ severity của vulnerability**. Một gap platform có thể ảnh hưởng nhiều services; một gap quyền kiểm thử có thể block cả chương trình DAST. Gắn impact, scope, dependency và owner để sắp thứ tự.

## 39. Xây target state: trạng thái muốn đạt phải đo được

Một target state hợp lý cho chương trình SAST/DAST gồm:

| Domain | Target capability |
|---|---|
| Inventory | Mỗi repo/app/service trong scope có owner, criticality và source of truth |
| SAST | Required repositories/modules được scan theo policy, có health/provenance |
| DAST | Targets được phê duyệt, identity/route/side effects có test plan |
| CI/CD | Scan stages gắn với PR/build/artifact/deploy và quality gates |
| Findings | Logical case có evidence, owner, risk, disposition và verify |
| Environments | Test data, auth identities, queues và egress được cô lập |
| People | Developers, AppSec, QA, platform có năng lực theo vai trò |
| Metrics | Coverage, scan health, backlog, time metrics và reopen rate |
| Governance | Policy/version/exceptions/approvals có audit |
| Improvement | Findings và incident lessons cập nhật rules/tests/training |

Target state phải có **điều kiện nghiệm thu**, không chỉ là "đã triển khai tool". Ví dụ: "90% repos trong scope scan thành công" chỉ có nghĩa khi **scope/denominator và excluded repos** được xác định, scan health được kiểm và report gắn source SHA.

## 40. Lộ trình theo giai đoạn: Discover → Prepare → Pilot → Integrate → Scale

```mermaid
flowchart LR
    A["Discover: inventory + evidence"] --> B["Prepare: ownership + policies + environments"]
    B --> C["Pilot: bounded SAST/DAST"]
    C --> D["Integrate: CI/CD + triage + gates"]
    D --> E["Scale: coverage + metrics + feedback"]
    E --> F["Optimize: reduce noise + improve root causes"]
    F --> A
```

**Không có một lịch 30/60/90 ngày đúng cho mọi tổ chức.** Thời lượng phụ thuộc số teams, repo count, release cadence, tool access, regulatory obligations và environment readiness. Hãy lập milestone theo deliverable và exit criteria, sau đó mới ước tính lịch.

## 41. Giai đoạn 1 — Discover: lập bức tranh hiện trạng

**Mục tiêu:** có inventory và baseline đủ tin cậy để quyết định phạm vi pilot.

**Công việc:**

1. Thu repository/service inventory và mapping owner.
2. Phân loại languages/framework/build/dependencies.
3. Mapping source → artifact → deployment.
4. Lập application/API/actor/data/dependency inventory.
5. Phỏng vấn AppSec, developers, QA, platform, SRE và product owners.
6. Thu sample pipeline runs, scanner reports, tickets và release records.
7. Đánh giá DAST safety: synthetic data, queues, egress, credentials, telemetry.
8. Xác định gaps, unknowns và hard blockers.

**Deliverables:** inventory có owner; architecture/data-flow views; baseline metrics; assessment matrix; gap backlog; pilot candidates.

**Exit criteria:** mỗi candidate có owner, criticality, source/runtime identity và trạng thái authorization; unknowns có người xử lý. Không bắt đầu active DAST chỉ để hoàn thành giai đoạn Discover.

## 42. Giai đoạn 2 — Prepare: chuẩn hóa nền tảng và điều kiện an toàn

**Mục tiêu:** làm cho pilot có thể thực hiện, lặp lại và khôi phục.

**Công việc:**

- Chốt scope, owners, risk policy, target authorization và data classification.
- Chuẩn hóa runner access, secrets, tool versions, rules/query packs.
- Tạo CI templates và report storage có kiểm soát.
- Tạo isolated staging/local environments, synthetic tenants và test identities.
- Tách databases, queues, mail/payment/webhook adapters; áp egress policy.
- Thiết kế finding workflow, severity/business risk mapping, exceptions và audit.
- Chuẩn bị monitoring, stop conditions, incident contact và recovery drills.
- Đào tạo cơ bản về đọc SAST findings, HTTP history, auth/session và triage.

**Deliverables:** approved scope; pipeline templates; environment readiness evidence; secret policy; finding workflow; training plan; incident/recovery runbooks.

**Exit criteria:** có thể chạy **SAST pilot** trên source scope đã duyệt; có thể chạy **DAST mode cụ thể** trên target được owner xác nhận, với identity, coverage, egress và stop controls đạt yêu cầu. Nếu chỉ đủ điều kiện passive/safe routes, ghi rõ và chưa mở active scan.

## 43. Giai đoạn 3 — Pilot: chọn ít nhưng đại diện

Một pilot nên kiểm chứng toàn bộ vòng đời thay vì chỉ chứng minh scanner chạy:

1. Chọn **một hoặc vài repositories** đại diện ngôn ngữ/framework và có owner.
2. Chọn **một ứng dụng/API** có staging cô lập, routes/actors và test fixtures.
3. Chạy baseline SAST bằng Semgrep/CodeQL phù hợp codebase.
4. Kiểm report completeness, source SHA, parse/extraction, rules/query coverage.
5. Triage một nhóm findings: confirmed, false positive, duplicate, needs review.
6. Sửa ít nhất một finding có ý nghĩa và viết regression test.
7. Deploy đúng artifact vào test environment; ghi image digest/config revision.
8. Chạy DAST hẹp: public routes, authenticated actor và API assertions theo scope.
9. Kiểm side-effect sentinels, egress, passive queue, health và report.
10. Đo workload, scan latency, triage/fix/verify time và developer feedback.

### 43.1. Tiêu chí chọn pilot

| Tiêu chí | Vì sao cần |
|---|---|
| Owner có thời gian cam kết | Findings không bị bỏ mặc |
| Ngôn ngữ/framework đại diện | Rule/query fit được kiểm thực tế |
| Build tái lập được | SAST có source/build context |
| Artifact có provenance | DAST đúng version |
| API inventory đủ tốt | Route/actor coverage có thể đo |
| Test data và environment an toàn | Không tác động customer/production |
| Có monitoring và recovery | Có thể dừng/khôi phục |
| Có business value | Pilot tạo được quyết định triển khai |

Không chọn pilot chỉ vì repo nhỏ nhất hoặc tool dễ cài nhất; cần cân bằng **representativeness, risk và readiness**.

## 44. Thiết kế pilot SAST với Semgrep và CodeQL

Một pilot SAST có thể chia thành các bước:

| Bước | Semgrep | CodeQL |
|---|---|---|
| Scope | Repo/path/language/ruleset | Repo/language/build/database/query suite |
| Baseline | Chạy ruleset được duyệt | Tạo DB và chạy query suite |
| Health | Exit status, parse/skipped files, report | Extraction, query completion, resource/errors |
| Findings | Rule ID, location, evidence, metadata | Query ID, path/dataflow, alert metadata |
| Triage | Validate pattern và code context | Validate source/sink, reachability, framework context |
| Fix | PR + regression test | PR + regression test |
| Retest | Cùng ruleset trên source SHA mới | Database/query run trên source SHA mới |
| Gate | Policy severity/confidence + exceptions | Policy severity/confidence + exceptions |

**Không cần hai tool phải tạo cùng findings.** Chúng có coverage/rules khác nhau; khảo sát overlap giúp hiểu complementary value và chi phí vận hành. Tránh cộng occurrences của cả hai thành số logical vulnerabilities nếu chưa deduplicate.

## 45. Thiết kế pilot DAST với OWASP ZAP

Pilot DAST nên bắt đầu từ **scope hẹp và bằng chứng rõ**:

1. Xác định target origin, artifact digest và environment owner.
2. Chọn public routes/safe methods, rồi test authentication với synthetic actors.
3. Xác minh positive control và negative authorization controls.
4. Dùng ZAP Proxy/History để xác nhận traffic, sau đó passive analysis.
5. Chỉ mở crawler khi route inventory/GET semantics/side effects đã review.
6. Chỉ mở Active Scan khi được phê duyệt, có sandbox, rate budget và recovery.
7. Theo dõi app health, DB/queue, egress và scan queue.
8. Triage alerts, xác minh bằng raw HTTP và business context.
9. Liên kết findings với source/runtime owner và ticket.
10. Lặp lại sau fix trên đúng artifact mới.

### 45.1. Pilot DAST không nên đặt mục tiêu "tìm thật nhiều lỗi"

Mục tiêu đầu tiên là chứng minh **scope chính xác, authentication hợp lệ, coverage có thể đo, scan không gây side effects ngoài plan, findings có người xử lý và fix được verify**. Khi workflow ổn định mới tăng route coverage hoặc thêm active checks.

## 46. Giai đoạn 4 — Integrate: đưa controls vào CI/CD

**Mục tiêu:** tạo feedback sớm, quality gates nhất quán và evidence có thể truy vết.

Một luồng tham khảo:

```mermaid
flowchart TD
    A["Pull request + source SHA"] --> B["Semgrep SAST"]
    A --> C["CodeQL build/extract + queries"]
    B --> D["Normalize findings + scan health"]
    C --> D
    D --> E{"Required SAST scope complete?"}
    E -- "Không" --> X["BLOCKED"]
    E -- "Có" --> F["Review findings + PR gate"]
    F --> G["Build immutable artifact + provenance"]
    G --> H["Deploy isolated staging"]
    H --> I["ZAP/API tests with approved scope"]
    I --> J["Target identity + route/auth/side-effect checks"]
    J --> K{"DAST complete and operationally safe?"}
    K -- "Không" --> X
    K -- "Có" --> L["Triage + release decision"]
    L --> M["Deploy/verify + monitoring"]
```

### 46.1. Chia gate theo vòng đời

| Gate | Thời điểm | Điều kiện tối thiểu |
|---|---|---|
| PR SAST | Trước merge | Source identity đúng, scan complete, blocking findings theo policy |
| Main/release SAST | Build/release | Required modules/queries/rules complete |
| Artifact gate | Trước deploy | Provenance/digest và policy checks |
| DAST preflight | Trước scan | Scope, environment, identities, egress, monitoring, stop controls |
| DAST result | Sau scan | Queue/report complete, route/auth coverage, findings triage policy |
| Release gate | Trước production | Blocking issues xử lý/approved exceptions, verification evidence |
| Post-deploy | Sau rollout | Artifact/runtime identity, smoke/security checks và monitoring |

**Không gộp lỗi scanner với vulnerability finding.** Một report missing, CodeQL extraction fail hoặc ZAP auth setup fail thường là **BLOCKED/INCOMPLETE**, không phải PASS vì không có alerts.

## 47. Quality gate: PASS, FAIL, NEEDS_REVIEW và BLOCKED

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PASS** | Required scope complete, no blocking finding theo policy, evidence hợp lệ | Tiếp tục bước kế tiếp |
| **FAIL** | Finding được xác nhận vượt policy hoặc security assertion thất bại | Remediate hoặc dùng exception hợp lệ |
| **NEEDS_REVIEW** | Alert chưa đủ bằng chứng/risk classification | AppSec/owner review trước quyết định |
| **BLOCKED** | Scanner lỗi, thiếu coverage, target/auth identity sai, environment unsafe | Sửa điều kiện và chạy lại |
| **EXCEPTION_APPROVED** | Risk được chấp nhận bởi người có thẩm quyền trong scope/thời hạn | Theo dõi controls, expiry và re-review |

Một pipeline không nên **fail-open** khi scanner lỗi. Nhưng cũng không nên **fail-closed mọi alert raw** mà không có risk model và exception process; điều đó dễ gây noise và bypass. Policy phải định nghĩa finding severity, confidence, exploitability/context, asset criticality và thời hạn xử lý.

### 47.1. Exception không phải nút tắt gate vĩnh viễn

Mỗi exception cần **case ID, owner, reason, affected scope, compensating controls, approver, expiry/review date và audit**. Không dùng wildcard suppression không giới hạn hoặc chuyển false positive chỉ để PR xanh.

## 48. Giai đoạn 5 — Scale: mở rộng theo waves

Mở rộng theo nhóm có đặc điểm tương tự:

- **Wave 1:** repositories cùng ngôn ngữ/build và teams đã tham gia pilot.
- **Wave 2:** shared libraries, services quan trọng và pipelines có provenance.
- **Wave 3:** APIs có authenticated flows/tenant models, sau khi test environments sẵn sàng.
- **Wave 4:** ứng dụng legacy, complex integrations và services có rủi ro cao sau remediation/preparation.
- **Wave 5:** chuẩn hóa organization-wide policies, dashboards và exception review.

Với mỗi wave:

1. Reconfirm owner, inventory và authorization.
2. Reuse templates nhưng review language/framework/architecture differences.
3. Đo coverage/scan health trước khi tăng gate strictness.
4. Đào tạo champions và phân bổ triage capacity.
5. Thu feedback từ teams, xử lý false positives và pipeline friction.
6. Chỉ chuyển wave tiếp theo khi exit criteria được đạt và sign-off.

**Không mở rộng bằng cách bật một config toàn tổ chức trong một lần** nếu chưa kiểm resource limits, rules noise, permissions và readiness của từng nhóm.

## 49. Giai đoạn 6 — Optimize: cải tiến liên tục

Khi đã có coverage ổn định, ưu tiên:

- Giảm noise bằng rule tuning có test fixtures và review.
- Bổ sung rules theo root causes/incident trends.
- Mở rộng CodeQL models/queries và Semgrep custom rules có owner.
- Nâng authenticated DAST coverage và business-logic/API regression tests.
- Tự động hóa test data lifecycle, egress guardrails và evidence collection.
- Rút ngắn triage/remediation bottlenecks bằng ownership/feedback.
- Đánh giá lại scanner versions, rulesets, CI runner capacity và licensing.
- Revisit risk model, SLA/SLO, exceptions và target inventory.
- Dùng lessons learned để cập nhật developer training/threat models.

**Tối ưu không đồng nghĩa tăng số lần scan hoặc concurrency vô hạn.** Chất lượng được đo bằng coverage có ý nghĩa, findings chính xác, thời gian giảm exposure và vận hành ổn định.

## 50. RACI: ai chịu trách nhiệm cho từng hoạt động?

RACI dưới đây là mẫu; tổ chức cần điều chỉnh theo cơ cấu và quyền phê duyệt thực tế:

| Hoạt động | Sponsor | AppSec | Dev owner | Platform/CI | QA | SRE |
|---|---|---|---|---|---|---|
| Phê duyệt roadmap/budget | A | R | C | C | C | C |
| Repo/source inventory | I | C | A/R | C | I | I |
| App/API inventory | I | C | A/R | C | C | C |
| SAST rules/policy | I | A/R | C | C | I | I |
| SAST pipeline | I | C | R | A/R | I | C |
| DAST scope/authorization | I | R | A | C | C | C |
| DAST environment safety | I | C | R | C | C | A/R |
| Test fixtures/auth actors | I | C | R | C | A/R | C |
| Finding remediation | I | C | A/R | C | C | C |
| Risk acceptance | A* | R/C | C | I | I | C |
| Incident/recovery | I | C | R | C | C | A/R |
| Metrics/dashboard | A | R | C | R | C | C |

**R = Responsible, A = Accountable, C = Consulted, I = Informed.** Dấu * nhắc rằng risk acceptance có thể thuộc CISO/product/risk committee tùy policy; không mặc định Sponsor luôn là người có thẩm quyền pháp lý. Mỗi hoạt động nên có **một accountable owner rõ ràng**.

## 51. KPI/OKR: đo coverage, chất lượng và hiệu quả vận hành

Một dashboard roadmap nên có các nhóm:

| Nhóm | Metric | Cách diễn giải |
|---|---|---|
| Inventory | % repos/apps có owner + criticality | Denominator là inventory trong scope đã chốt |
| SAST coverage | % repos/modules required scan complete | Đếm module/files/query health, không chỉ run count |
| DAST coverage | % route×actor×method assertions được verify | Chỉ tính scope/actor hợp lệ |
| Scan reliability | % runs complete; failure/incomplete rate | Tách tool failure khỏi zero findings |
| Finding quality | Confirmed/FP/duplicate/needs-review mix | Theo logical cases và disposition |
| Remediation | Median/p90 confirm→fix→verified | Tách code fix khỏi deployment verification |
| Backlog | Open cases by risk/age | Không chỉ nhìn resolved cases |
| Operations | Unexpected mutations/egress during DAST | Theo dõi side-effect safety |
| Adoption | Teams using supported workflow | Có owner, triage và feedback thực |
| Learning | Regression tests/rules added from root causes | Đo cải tiến lặp lại |

### 51.1. Mẫu công thức có denominator

\[
\text{SAST coverage} =
\frac{\text{Required repositories/modules with valid completed scans}}
{\text{Total required repositories/modules}}
\times 100\%
\]

\[
\text{Authenticated DAST coverage} =
\frac{\text{Required actor-route assertions with valid response oracles}}
{\text{Total approved authenticated assertions}}
\times 100\%
\]

Mẫu số phải loại trừ **N/A có phê duyệt** nhưng giữ rõ **NOT_ASSESSED, BLOCKED và missing**. Không tự bỏ những ứng dụng khó hoặc những routes chưa có credentials để làm tỷ lệ đẹp hơn.

### 51.2. Không tối ưu KPI bằng cách giảm scope

Nếu coverage tăng từ 60% lên 90% vì team bỏ các repo legacy khỏi inventory, đây không phải cải thiện. Mọi thay đổi denominator, exclusions, ruleset hoặc target scope cần **versioning, reason và approval**. Báo cả coverage hiện tại và số assets bị loại/đang chờ.

## 52. Budget và total cost of ownership

Khảo sát chi phí:

- Scanner licenses/editions, add-ons, support và vendor terms.
- CI runners, compute, storage, network traffic và artifact retention.
- Build/database extraction overhead và pipeline duration.
- AppSec engineering, developer triage/remediation và QA test maintenance.
- DAST environments, synthetic data, mock services, monitoring và recovery.
- Training, onboarding, rule maintenance và custom integrations.
- False-positive handling và time spent on exceptions.
- Audit/compliance, privacy, data residency và legal review.

**Không so tool chỉ theo giá license hoặc số features.** Tính chi phí toàn vòng đời và năng lực tổ chức sử dụng. Một scanner rẻ nhưng cần nhiều giờ tuning/triage có thể đắt hơn; một công cụ mạnh nhưng không có owner/skill cũng không tạo giá trị.

## 53. Rủi ro khi triển khai và cách giảm thiểu

| Rủi ro | Dấu hiệu sớm | Biện pháp |
|---|---|---|
| Tool noise quá cao | PR bị spam, findings trùng | Pilot ruleset, dedup, tune có tests |
| SAST coverage giả | Report có nhưng modules skipped | Scan health gates, source/build manifest |
| DAST side effects | Data/queue/egress thay đổi | Isolated fixtures, route inventory, stop controls |
| Auth scan không hợp lệ | Protected routes đều 401 | Positive control, actor/session verification |
| CI quá chậm | PR queue tăng, runner bão hòa | Incremental vs full scan strategy, capacity planning |
| Developers bỏ qua gate | Suppressions/override tăng | Triage SLA, coaching, exception audit |
| Không ai sở hữu findings | Ticket không owner | RACI, service catalog, escalation |
| Risk acceptance tồn vô hạn | Exceptions quá hạn | Expiry/review and compensating controls |
| Report lộ secrets/PII | Raw request artifacts rộng quyền | Redaction, RBAC, retention |
| Chỉ số bị thao túng | Close ticket sớm, bỏ backlog | Balanced metrics, open-age and coverage |
| Vendor/tool lock-in | Rules/reports khó di chuyển | Data export, standard formats, exit plan |
| Mất provenance | DAST target deploy drift | Immutable digest/config revision |

## 54. Lập timeline theo deliverables, không áp một lịch cứng

Một roadmap tham khảo có thể được tổ chức theo **milestone**:

| Milestone | Deliverable | Điều kiện chuyển bước |
|---|---|---|
| M0 — Scope approved | Scope, stakeholders, access and exclusions | Sponsor/owners đồng ý |
| M1 — Inventory baseline | Repo/app/API/pipeline/people inventory | Owners và evidence đủ |
| M2 — Readiness gaps | Risk, maturity, DAST safety, capacity | Hard blockers có action/owner |
| M3 — Pilot ready | Tools, runners, environments, identities, fixtures | Preflight PASS |
| M4 — Pilot evidence | SAST/DAST reports, findings, fixes, metrics | Coverage/health và review PASS |
| M5 — CI integration | Templates, quality gates, finding workflow | Fail-closed/exception tests PASS |
| M6 — First rollout wave | Teams/repositories onboarded | Capacity/support đủ |
| M7 — Scale review | Coverage, backlog, cost, feedback | Sponsor quyết định wave tiếp |
| M8 — Continuous improvement | Rules, training, metrics, process changes | Review định kỳ |

**Không gắn mốc thời gian cứng** khi chưa biết quy mô và dependencies. Nếu tổ chức muốn 30/60/90-day plan, hãy estimate sau khi M0/M1 hoàn thành và owner xác nhận capacity.

## 55. Bộ câu hỏi phỏng vấn repository owner

Sử dụng câu hỏi ngắn, yêu cầu evidence:

1. Repo nào tạo artifact/service nào? Ai owner?
2. Ngôn ngữ, framework, build commands và modules chính?
3. PR/main/release pipeline hiện có những tests/scans nào?
4. Scanner nào đã bật? Report mới nhất và source SHA là gì?
5. Files/modules/rules nào bị exclude? Vì sao, ai duyệt?
6. Findings đến đâu? Ai triage và xử lý?
7. Có custom rules, suppressions hoặc baseline không?
8. Một finding gần đây được fix và retest thế nào?
9. Build có dùng secrets/private registries/dependencies nào?
10. Có thể cung cấp một pipeline run thành công và một run lỗi để khảo sát?

## 56. Bộ câu hỏi phỏng vấn application/API owner

1. App/service làm nghiệp vụ gì, criticality theo policy?
2. Public/internal origins và environments?
3. API spec/route inventory nằm ở đâu, cập nhật khi nào?
4. Authentication/roles/tenants và test identities?
5. Routes/methods nào đọc, ghi, xóa hoặc tạo workflow?
6. Những endpoints có payment, email, SMS, webhook, export hay reset?
7. Backend dependencies và external providers?
8. Staging có DB/queue/credentials tách production không?
9. Có egress policy, audit logs, tracing và side-effect sentinels không?
10. Có thể reset synthetic data và phục hồi sau test không?
11. DAST nào đã được cấp phép, bởi ai và trong khung thời gian nào?
12. Ai dừng test và ứng phó nếu có impact?

## 57. Bộ câu hỏi phỏng vấn platform/CI owner

1. Có bao nhiêu pipeline families và runner types?
2. Token/secret scopes của PR jobs, forks và deploy jobs?
3. Artifact được định danh bằng tag hay immutable digest?
4. Có trace commit→build→artifact→deployment không?
5. SAST jobs chạy ở PR, main hay release? Failure được xử lý ra sao?
6. DAST runner có network egress tới đâu?
7. Có thể tạo ephemeral staging và reset fixtures không?
8. Reports được lưu ở đâu, retention và access control?
9. Scan job có timeout, retry, concurrency và request budgets không?
10. Quality gate có fail-open khi tool/report lỗi không?
11. Có metrics về runner capacity, queue và scan duration?
12. Ai maintain templates, integrations và version upgrades?

## 58. Bộ câu hỏi phỏng vấn AppSec, QA và developers

| Nhóm | Câu hỏi trọng tâm |
|---|---|
| AppSec | Rule/query governance, triage evidence, risk model, exceptions và audit? |
| QA | Test data/actor matrix, API regression, reset/cleanup, coverage oracle? |
| Developers | Đọc findings, xác minh root cause, fix và regression test? |
| Security champions | Có thời gian/đào tạo/đường escalation không? |
| SRE | Health metrics, incident owner, egress logs, recovery drills? |
| Product | Business impact, release constraints và risk acceptance authority? |

Không thu thập dữ liệu cá nhân hoặc dùng câu hỏi để xếp hạng cá nhân. Mục tiêu là xác định **năng lực cần hỗ trợ, khoảng trống quy trình và nguồn lực**.

## 59. Template: repository assessment record

Mẫu YAML dưới đây là **schema nội bộ minh họa**, không phải file cấu hình Semgrep/CodeQL:

```yaml
repository:
  id: "orders-service"
  product: "commerce"
  owner: "commerce-platform"
  criticality: "high"
  languages: ["java"]
  framework: "spring"
  build: "gradle"
  default_branch: "main"
  repository_type: "application"
  runtime_service: "orders-api"
  artifact_provenance:
    source_sha_available: true
    image_digest_available: true
security:
  semgrep:
    enabled: true
    last_valid_run: "<UTC_TIMESTAMP>"
    ruleset_revision: "<REVISION>"
    skipped_files_known: true
  codeql:
    enabled: true
    database_extraction_complete: false
    query_suite_revision: "<REVISION>"
    last_valid_run: null
  finding_owner: "commerce-platform"
  triage_workflow: "central-security-ticketing"
evidence:
  repo_inventory_ref: "<SECURE_REFERENCE>"
  pipeline_run_ref: "<SECURE_REFERENCE>"
  last_report_ref: "<SECURE_REFERENCE>"
assessment:
  confidence: "corroborated"
  gaps:
    - "CodeQL extraction needs investigation"
  next_action_owner: "platform-security"
```

Không điền token, source code hoặc raw report vào record dùng chung. Các trường `true/false` trong ví dụ cần evidence; một record thật nên ghi timestamp và source references.

## 60. Template: application and DAST readiness record

```yaml
application:
  id: "orders-api"
  owner: "commerce-platform"
  criticality: "high"
  environment: "isolated-staging"
  source_sha: "<FULL_SHA>"
  artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
  config_revision: "<REVISION>"
  origins:
    - "https://orders-staging.example.test"
  api_inventory_ref: "<SECURE_REFERENCE>"
  authentication:
    test_actors_available: true
    role_tenant_matrix_available: true
    session_positive_control: true
  data:
    synthetic_dataset: true
    customer_data_present: false
  side_effects:
    database_isolated: true
    queue_isolated: false
    mailer_stubbed: true
    payment_sandbox: true
    webhook_egress_allowlisted: false
  observability:
    request_correlation: true
    database_audit: true
    queue_audit: false
    egress_telemetry: false
  dast_readiness:
    passive_safe_routes: "conditional"
    authenticated_crawl: "blocked"
    active_scan: "blocked"
  blockers:
    - "Queue is not isolated"
    - "Egress telemetry is missing"
  owner_approval_ref: "<APPROVAL_REFERENCE>"
```

Trong ví dụ, dù có synthetic dataset và mailer stub, **queue chưa cô lập và egress telemetry thiếu**, nên authenticated crawl/active scan vẫn bị block theo policy. Không tự suy readiness PASS từ một vài trường true.

## 61. Template: gap/action register

| Gap ID | Observation | Risk | Priority | Owner | Action | Acceptance evidence | Due/review |
|---|---|---|---|---|---|---|---|
| GAP-01 | Repo không có owner | Findings không ai xử lý | P1 | Engineering lead | Gán code owner | Ownership record | Date |
| GAP-02 | CodeQL extraction fail | Source coverage thiếu | P1 | Build owner | Sửa build/dependency access | Valid DB/query report | Date |
| GAP-03 | Staging mailer chưa rõ provider | DAST side effects | P0 | App/platform | Stub + egress isolation | Deny/allow test evidence | Date |
| GAP-04 | ZAP không có test identity | Private routes chưa assess | P1 | App owner | Least-privilege synthetic users | Positive control + role matrix | Date |
| GAP-05 | Ticket không có verify event | MTTR không đáng tin | P2 | AppSec/process owner | Chuẩn hóa lifecycle | Sample verified case | Date |

Đây là **dữ liệu mẫu**, cần thay bằng observation thật và owner được xác nhận. Không ghi ngày hoàn thành nếu chưa có acceptance evidence.

## 62. Case study: tổ chức giả định BlueRiver triển khai SAST/DAST

BlueRiver có 35 repositories, 12 ứng dụng web/API, hai nhóm phát triển Java/Spring và TypeScript, một CI platform team và nhóm AppSec nhỏ. Các con số **chỉ là bối cảnh giả định** để minh họa cách dùng khảo sát:

- 20 repositories có Semgrep ở một số PR, nhưng rulesets khác nhau và chưa có report health thống nhất.
- 6 repositories có CodeQL, trong đó một số build extraction chưa đầy đủ.
- 3 ứng dụng có ZAP report thủ công; chưa có route×actor coverage.
- Một staging environment dùng shared event bus và mailer config chưa được xác minh.
- Ticket có findings nhưng thiếu owner ở một số services; metrics chỉ đếm alerts.

### 62.1. Phân tích và quyết định

1. **SAST:** chuẩn hóa Semgrep rulesets và scan health cho repos pilot; sửa CodeQL extraction trước khi đặt gate.
2. **DAST:** chưa bật active scan ở staging shared queue; tạo isolated environment/fixtures và stub mailer.
3. **Inventory:** mapping source→artifact→deployment và route/actor ownership.
4. **People:** đào tạo tech leads đọc findings và QA thiết kế positive/negative API assertions.
5. **Process:** chuẩn hóa triage, exceptions, verified remediation và reopen.
6. **Metrics:** thêm denominator coverage, incomplete runs, open backlog và side-effect events.

### 62.2. Roadmap quyết định

| Giai đoạn | Deliverable BlueRiver giả định | Exit condition |
|---|---|---|
| Discover | 35 repo/12 apps mapped, owners assigned | Critical unknowns có action |
| Prepare | SAST templates, isolated DAST target, mock dependencies | Preflight and safety controls pass |
| Pilot | 3 repos + 1 API service | Findings triaged, fix verified, no unexpected impact |
| Integrate | PR SAST + staging DAST stages | Quality gates fail closed |
| Scale | Waves theo language/service ownership | Capacity/metrics đủ |
| Optimize | Rule tuning, auth coverage, feedback loop | Reassess maturity and risk |

**Không kết luận tổ chức này đã trưởng thành** chỉ vì đã cài 2 scanner; quyết định dựa trên coverage, correctness, ownership, remediation và environment safety.

## 63. Bài tập A: phát hiện khoảng trống trong repository inventory

Một team báo có 10 repositories. Export cho thấy 8 repos active, 1 archived repo vẫn cung cấp shared library đang được deploy, và 1 fork chứa pipeline config. Chỉ 5 repos có SAST report gần đây.

**Câu hỏi:**

1. Denominator nào nên dùng cho coverage?
2. Có thể bỏ archived repo khỏi scope không?
3. Fork có cần khảo sát không?
4. Những evidence nào cần để biết 5 reports có valid scan?
5. Ai quyết định exclusions?

### 63.1. Gợi ý trả lời

Không chọn denominator chỉ để đạt tỷ lệ cao. Xác định **scope policy**: archived repo vẫn có artifact/dependency được deploy nên có thể vẫn cần kiểm; fork cần review theo ownership/exposure và có thể chứa workflow/secrets. Với 5 reports, kiểm source SHA, required languages/modules, ruleset, scan health, skipped files và owner. Exclusions cần **rationale + approver + review date**.

## 64. Bài tập B: staging chưa sẵn sàng cho DAST

Application owner xác nhận staging có test login nhưng:

- DB dùng schema chung với một môi trường khác.
- Mailer dùng secret từ shared secret store, chưa rõ key là sandbox hay thật.
- Queue consumer chạy chung cluster.
- Không có egress logs.
- OpenAPI mới cập nhật một phần.

**Yêu cầu:** xếp readiness, xác định hard blockers, chọn hoạt động có thể làm ngay và deliverables để mở authenticated/active DAST.

### 64.1. Gợi ý trả lời

Gắn **BLOCKED_ENVIRONMENT** cho authenticated crawler/active DAST cho tới khi data/queue/credentials/egress được cô lập và quan sát. Có thể tiếp tục **read-only architecture review, source SAST, API inventory reconciliation và local test harness**. Để mở scan, cần DB/queue isolation, verified test secrets, stub adapters, egress policy/telemetry, route inventory, owner approval, recovery và canary evidence.

## 65. Bài tập C: chọn quality gate cho pilot

Một PR có Semgrep report complete và một finding High cần review. CodeQL extraction fail. Staging DAST report có 0 alerts nhưng ZAP auth preflight không xác minh được actor; image digest cũng không được ghi.

**Câu hỏi:** PR/release nên PASS, FAIL, NEEDS_REVIEW hay BLOCKED? Hành động tiếp theo?

### 65.1. Gợi ý trả lời

- Semgrep finding High cần disposition theo policy: **NEEDS_REVIEW** nếu chưa xác minh, hoặc **FAIL** nếu confirmed/blocking.
- CodeQL extraction fail nghĩa required SAST scope chưa complete: **BLOCKED** nếu CodeQL là control bắt buộc.
- ZAP 0 alerts không đủ vì auth preflight fail và target artifact không xác định: **BLOCKED_DAST_AUTH/IDENTITY**.
- Không nên PASS toàn gate chỉ vì một scanner không báo alerts. Cần sửa extraction, xác minh actor và artifact, rồi chạy lại.
## 66. Mẫu kế hoạch khảo sát 2–4 tuần

Đây là **lịch tham khảo**, chỉ áp dụng khi tổ chức nhỏ và stakeholder sẵn sàng; không phải cam kết tiến độ phổ quát:

| Tuần | Hoạt động | Deliverable |
|---|---|---|
| 1 | Kickoff, scope, stakeholder interviews, repo/app exports | Scope register + preliminary inventories |
| 2 | Pipeline/tool review, runtime/API/data-flow review | CI/CD matrix + DAST readiness |
| 3 | Findings/workforce/governance review, evidence sampling | Baseline metrics + maturity/gap matrix |
| 4 | Pilot selection, risk workshop, roadmap readout | Prioritized backlog + approved pilot charter |

Nếu số lượng assets lớn hoặc dữ liệu phân tán, kéo dài thời gian và khảo sát theo waves. Không rút ngắn bằng cách **bỏ xác minh owner/authorization hoặc bỏ qua environment side effects**.

## 67. Pilot charter: thống nhất trước khi bắt đầu

Một charter ngắn nên có:

| Trường | Nội dung |
|---|---|
| Business objective | Rủi ro/khả năng muốn cải thiện |
| Scope | Repo, app, APIs, environments, branches |
| Exclusions | Vendor/third party, destructive operations, unknown assets |
| Owners | Sponsor, AppSec, dev, QA, platform, SRE |
| Tools | Semgrep/CodeQL/ZAP versions, rule/query packs |
| Test model | SAST stages, DAST modes, actors, route matrix |
| Safety | Synthetic data, egress, queues, rate budgets, stop conditions |
| Findings workflow | Severity/risk, triage, owner, exceptions, verify |
| Success criteria | Coverage, scan health, fix loop, developer feedback |
| Time/capacity | Team commitment and support window |
| Evidence | Reports, manifests, artifacts, metrics, approvals |
| Exit decision | Expand, revise, pause or stop and why |

**Pilot charter phải được owner phê duyệt trước scan**. Nó là ranh giới về quyền và trách nhiệm, không chỉ là tài liệu trình bày.

## 68. Cách tổ chức workshop khảo sát hiệu quả

Một workshop 60–90 phút có thể chia:

1. **10 phút — mục tiêu và scope:** sản phẩm, owners, exclusions.
2. **15 phút — source/build:** repo, languages, PR, artifact, scan samples.
3. **15 phút — app/runtime:** routes, roles, data, dependencies, side effects.
4. **15 phút — pipeline/tooling:** Semgrep/CodeQL/ZAP, reports, gates, runner constraints.
5. **10 phút — people/process:** triage, remediation, training, escalation.
6. **10 phút — gaps/decisions:** unknowns, blockers, owners, due/review dates.

Không cố giải mọi issue trong workshop. Ghi **parking lot** cho câu hỏi cần evidence/technical follow-up và chỉ định người cung cấp.

### 68.1. Câu hỏi follow-up tốt hơn câu hỏi yes/no

Thay vì hỏi "Có chạy CodeQL không?", hỏi:

- Lần chạy gần nhất thuộc source SHA nào?
- Database extraction và query suite hoàn tất không?
- Có modules nào skipped hoặc timeout?
- Report được upload và ingest lúc nào?
- Ai đã review finding gần nhất và fix được verify ở đâu?

Thay vì hỏi "Staging có an toàn để DAST không?", hỏi:

- DB/queue/credentials nào được dùng chung?
- Route nào có mutation và external calls?
- Có thể chứng minh backend egress bị chặn không?
- Khi phát sinh event ngoài plan, ai dừng worker và khôi phục?

## 69. Chất lượng inventory: kiểm freshness và completeness

Inventory cần có **ngày cập nhật, nguồn và trạng thái xác minh**. Kiểm tra:

- Số lượng repo trong export so với project/team catalogs.
- Archived/fork/monorepo/submodule và repositories ít hoạt động.
- Service deployments không có repo mapping hoặc repo không biết runtime consumer.
- API spec thiếu operations hoặc không khớp runtime.
- Origins thay đổi, DNS/gateway aliases và legacy hosts.
- Owner rời team, service ownership stale hoặc shared ownership mơ hồ.
- Environments/credentials không có record hoặc không còn sử dụng.
- Tool configs thay đổi nhưng assessment chưa refresh.

Đặt **refresh cadence theo mức biến động và criticality**, ví dụ trước pilot/wave, khi service ownership/deployment thay đổi và trong review định kỳ. Không dùng một bản spreadsheet tĩnh làm source of truth nếu hệ thống có service catalog/API tự động.

## 70. Các anti-pattern khi khảo sát và lập roadmap

| Anti-pattern | Vì sao gây hại | Thay thế |
|---|---|---|
| Bắt đầu bằng mua tool | Chưa biết coverage/fit/owners | Inventory và pilot objectives trước |
| Chỉ khảo sát repo active | Bỏ sót shared libraries/artifacts đang deploy | Trace consumer/deployment |
| Đếm scan runs | Che modules/paths bị bỏ qua | Coverage + health + source identity |
| Đếm URLs visited | Che actor/method/state không được test | Route×actor×method×oracle |
| Bật active DAST trên staging dùng chung | Có thể mutation/external egress | Isolated environment + preflight |
| Dùng admin production credentials | Blast radius và audit risk cao | Least-privilege synthetic identities |
| Giao mọi findings cho AppSec | Bottleneck, dev owner mất trách nhiệm | RACI và service ownership |
| Chặn mọi raw alert | Noise, bypass và mất niềm tin | Risk-based gate + disposition |
| Chấp nhận suppression không expiry | Blind spots kéo dài | Reviewed exception + expiry |
| KPI chỉ đo MTTR | Có thể đóng ticket sớm | Coverage, open age, verified remediation |
| Dùng maturity average che blocker | Một gap critical vẫn tồn tại | Hard blockers + domain scores |
| Rollout toàn tổ chức ngay | Noise/resource/capacity chưa kiểm | Pilot và waves với exit criteria |

## 71. Định dạng báo cáo kết quả khảo sát

Một báo cáo quản trị dễ dùng có thể gồm:

1. **Executive summary:** mục tiêu, scope, key risks, decisions needed.
2. **Scope and exclusions:** products, repos, apps, environments, third parties.
3. **Inventory:** source/runtime/API/pipeline/people with owners.
4. **Evidence and confidence:** verified/corroborated/self-reported/unknown.
5. **Current capabilities:** Semgrep/CodeQL/ZAP and adjacent controls.
6. **Readiness:** build, artifact provenance, DAST environment, auth, egress, fixtures.
7. **People/process:** skill/capacity, triage, remediation, governance.
8. **Baseline metrics:** denominators, scan health, backlog, time and data quality.
9. **Maturity/gap analysis:** per-domain score, blockers and limitations.
10. **Pilot recommendation:** candidate, objectives, owners, safety and exit criteria.
11. **Roadmap:** phases, waves, dependencies, budget/capacity and RACI.
12. **Appendix:** interview notes, sanitized evidence refs, assessment records.

**Không đưa secrets, raw HTTP sessions hoặc source snippets nhạy cảm vào executive report.** Chỉ cung cấp secure evidence references theo quyền truy cập.

## 72. Checklist trước khi phê duyệt roadmap

### 72.1. Scope và inventory

- [ ] Business scope, products, owners và exclusions được phê duyệt.
- [ ] Repository inventory có languages, frameworks, build và owners.
- [ ] Archived/shared/fork/monorepo/IaC sources được đánh giá.
- [ ] Application/service inventory gắn với source, artifact và deployment.
- [ ] API inventory có paths, methods, operations, actors và owner.
- [ ] Data classification và trust boundaries được ghi.
- [ ] Third-party/vendor assets có quyền kiểm thử được xác định.
- [ ] Inventory có evidence source, timestamp, confidence và refresh plan.

### 72.2. Pipeline và công cụ

- [ ] CI/CD pipeline families, runners, secrets và permissions được khảo sát.
- [ ] Commit→build→artifact digest→deployment trace được đánh giá.
- [ ] Semgrep rules/config/exclusions/scan health được kiểm mẫu.
- [ ] CodeQL extraction/query completion/runner capacity được kiểm mẫu.
- [ ] ZAP contexts/auth/route coverage/queue/scan modes được kiểm mẫu.
- [ ] Report storage, retention, redaction và access controls được xác định.
- [ ] Gate behavior khi scanner fail, report missing hoặc auth invalid được biết.
- [ ] Tool overlap và control gaps được ghi, không giả định một tool bao phủ tất cả.

### 72.3. DAST safety và runtime readiness

- [ ] DAST target owner/authorization và scan windows được xác nhận.
- [ ] Staging/local environments có source/artifact/config identity.
- [ ] Synthetic test data, actors, tenants và reset procedure sẵn sàng.
- [ ] Database, queue, mail/payment/webhook integrations được cô lập.
- [ ] Backend egress và scanner-runner egress được kiểm soát riêng.
- [ ] Safe routes/mutating routes/destructive operations được phân loại.
- [ ] Redirects, callbacks, DNS/proxy paths và external dependencies được review.
- [ ] Request rate, concurrency, total budget, timeout và retry limits được duyệt.
- [ ] Monitoring, sentinels, kill switch, incident owner và recovery có bằng chứng.

### 72.4. Nhân lực, quy trình và đo lường

- [ ] Developers/QA/AppSec/Platform/SRE có vai trò và năng lực mục tiêu.
- [ ] Có triage owners, severity/risk model và remediation workflow.
- [ ] False-positive, duplicate, risk acceptance và suppression có audit/expiry.
- [ ] Regression/verification được thực hiện trên đúng source/artifact.
- [ ] Baseline metrics có denominator, cohort và open backlog.
- [ ] Maturity scores đi kèm evidence/confidence và hard blockers.
- [ ] Pilot chọn theo risk/readiness/feasibility và có charter.
- [ ] Roadmap có deliverables, exit criteria, capacity, budget và RACI.
- [ ] Có kế hoạch đào tạo, support, exception review và continuous improvement.

## 73. Tổng kết

**Khảo sát hiện trạng mã nguồn, ứng dụng, pipeline và nhân lực** là bước nền tảng để triển khai SAST/DAST có hiệu quả. Tổ chức cần biết **source nào tạo ra artifact nào, artifact chạy ở đâu, API/actors/data/dependencies nào nằm trong scope, pipeline có thể tích hợp control ở đâu và ai sẽ xử lý kết quả**. Inventory phải dựa trên bằng chứng có timestamp, owner, confidence và exclusions rõ ràng; cấu hình tool hoặc lời tự báo cáo không thay thế được kết quả vận hành đã xác minh.

Một roadmap thực tế bắt đầu bằng **Discover** để lập inventory/baseline, **Prepare** để chuẩn hóa policy/ownership/environments, **Pilot** để kiểm chứng toàn vòng đời, **Integrate** để gắn SAST/DAST vào CI/CD, rồi **Scale và Optimize** theo waves. Chọn pilot theo **business risk, readiness và feasibility**; đặt hard blockers cho những điều kiện như thiếu authorization, không có artifact identity, shared production data/queues hoặc không kiểm soát được egress. Đừng mở rộng DAST chỉ để đạt số lượng scan.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep và CodeQL** hỗ trợ phân tích source/build; **OWASP ZAP** kiểm tra hành vi runtime trên target được phép. Giá trị chỉ xuất hiện khi các findings có **evidence, owner, risk, triage, remediation và verification**; CI/CD phân biệt **PASS, FAIL, NEEDS_REVIEW và BLOCKED**; metrics đo coverage/health/backlog thay vì chỉ đếm alerts. **Khảo sát tốt kết thúc bằng một quyết định triển khai có người chịu trách nhiệm, điều kiện an toàn và tiêu chí nghiệm thu — không phải một danh sách công cụ được bật.**

