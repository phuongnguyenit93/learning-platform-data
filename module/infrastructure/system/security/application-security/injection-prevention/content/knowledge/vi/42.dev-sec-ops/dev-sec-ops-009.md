# Artifact scanning trong DevSecOps: kiểm tra sản phẩm build trước khi phát hành

## 1. Artifact scanning là gì?

**Artifact scanning** là việc kiểm tra những **sản phẩm đã được tạo ra bởi quá trình build, package, publish hoặc deploy** để phát hiện thành phần dễ bị khai thác, cấu hình nguy hiểm, bí mật bị đóng gói, nội dung không mong đợi và các vi phạm chính sách phân phối. Một artifact có thể là **container image**, file thực thi, thư viện JAR, package npm/Python, archive, JavaScript bundle, static website, template pack, serverless bundle, mobile app hay SBOM đi kèm.

Trong chương **DevSecOps** của module **Injection Prevention**, artifact scanning giúp kiểm tra **thứ thực sự sắp chạy** chứ không chỉ nguồn code ở repository. Ví dụ, developer đã sửa SQL injection trong source nhưng production image vẫn chứa một JAR cũ có bản vá chưa được đưa vào, hoặc JavaScript bundle đã đóng gói một dependency có unsafe DOM sink. Kiểm tra chỉ trên source không phát hiện đầy đủ sự chênh lệch đó.

**Artifact scanning không tự chứng minh một sản phẩm miễn nhiễm SQL injection, SSTI, XSS hoặc prompt injection.** Nó là một lớp kiểm soát supply chain và chất lượng release, cần kết hợp SAST/taint analysis, tests, policy, runtime hardening và quan sát sau deploy.

### Tình huống mở đầu

Một dịch vụ nhận tài liệu rồi chuyển thành HTML preview:

1. Source code đã dùng một template engine với autoescaping.
2. CI build image thành công.
3. Nhưng image thực tế vẫn chứa phiên bản parser/templating cũ thông qua một transitive dependency.
4. Artifact scanner phát hiện thành phần này trong image, liên kết với advisory và đưa vào release gate.
5. Đội kỹ thuật kiểm tra **khả năng khai thác, cấu hình và đường dữ liệu** rồi nâng dependency hoặc áp biện pháp giảm thiểu.

Scanner có thể phát hiện **thành phần/version** và đôi khi các dấu hiệu configuration, nhưng **không tự chứng minh payload nào sẽ chạy**. Đánh giá rủi ro cuối phải dựa trên deployment/runtime context và bằng chứng cụ thể.

## 2. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt artifact scanning với **source scanning, SAST, SCA, secret scanning, image scanning, IaC scanning, DAST và runtime monitoring**.
2. Xác định artifact đầu ra quan trọng của một CI/CD pipeline, bao gồm **digest, provenance, dependency graph và SBOM**.
3. Thiết kế quy trình **build once → scan exact digest → attest → promote same digest → deploy**.
4. Hiểu rủi ro injection liên quan **template engines, database drivers, parsers, deserialization, browser bundles, plugins và generated content**.
5. Review các giới hạn: **vulnerability database freshness, transitive dependencies, reachability, dynamic loading, embedded code và false positives/false negatives**.
6. Thiết kế **release policy** dựa trên severity, exploitability, exposure, asset criticality, SLA và ngoại lệ có thời hạn.
7. Hạn chế rủi ro của **scanner và CI runner** khi kiểm tra artifact không đáng tin.
8. Viết tests cho **digest binding, SBOM/provenance, fail-closed gates và artifact authorization**.
9. Vận hành scanning với **triage, metrics, rescans, incident response và regression**.

## 3. Phân biệt source, build output và deployed artifact

Một ứng dụng thường có nhiều representation:

```text
Source repository
  → dependency resolution
  → compile/transpile/package
  → generated code / templates / static assets
  → container image / binary / archive
  → registry/object storage
  → promotion to staging/production
  → runtime instance
```

Điều code reviewer nhìn thấy ở repository **có thể khác** thứ được triển khai:

- **Transitive dependencies:** các gói do framework/SDK tải thêm.
- **Base image layers:** libraries hoặc OS packages không xuất hiện trong package manifest của ứng dụng.
- **Generated code:** protobuf, ORM clients, web bundles, template compilation và codegen.
- **Build-time scripts:** có thể thêm executable/config/secret vào output.
- **Multi-stage builds:** một số file bị loại; một số thành phần vẫn có trong final stage.
- **Runtime download:** dependency được tải sau deploy nên không tồn tại trong artifact build.
- **Mutable image tags:** `release-latest` có thể trỏ sang digest khác theo thời gian.

**Nguyên tắc:** scan **đúng artifact định triển khai**, ghi nhận **content digest** của artifact đó, và deploy cùng digest đã được đánh giá. Không chỉ scan một source branch, một tag có thể thay đổi hoặc một artifact tương tự.

## 4. Trust boundary và kiến trúc kiểm soát

```mermaid
flowchart TD
    S["Reviewed source + lockfiles"] --> B["Isolated, reproducible build"]
    B --> A["Immutable artifact + content digest"]
    A --> C["SCA / secret / image / config scanners"]
    A --> M["SBOM + provenance generation"]
    C --> F["Normalized findings + evidence"]
    M --> G{"Policy gate: digest, scope, risk"}
    F --> G
    G -->|"pass / approved exception"| T["Attestation tied to digest"]
    G -->|"block"| Q["Quarantine / remediation"]
    T --> P["Registry promotion by digest"]
    P --> D["Admission / deploy policy check"]
    D --> R["Runtime, telemetry and periodic rescan"]
    R -.-> X["New advisory / CVE / policy change"]
    X -.-> F
```

Mỗi mũi tên là một **boundary** cần bảo vệ:

- Build runner không được tùy ý đẩy artifact có quyền production.
- Scanner không được thực thi arbitrary embedded build scripts.
- Scanner output **không tự đáng tin** nếu do pipeline/job không được xác thực tạo ra.
- Policy gate phải kiểm tra **artifact identity/digest**, scanner status và attestations.
- Deployment không được kéo một image khác bằng mutable tag sau khi scan.
- Runtime monitor có thể phát hiện vấn đề **mới được công bố sau ngày phát hành**.

### Ai có quyền quyết định?

| Thành phần | Trách nhiệm | Không nên được phép |
| --- | --- | --- |
| Build service | Tạo artifact và metadata | Tự vô hiệu hóa policy production |
| Scanner | Quan sát, phân tích và trả findings | Tự quyết định mức rủi ro được chấp nhận cho mọi sản phẩm |
| Policy engine | Đưa ra decision theo quy tắc đã review | Tin raw text do artifact tự khai |
| Release approver | Xác nhận ngoại lệ cụ thể | Cấp ngoại lệ vĩnh viễn cho mọi digest |
| Registry | Lưu content và integrity metadata | Ngầm thay digest khi promotion |
| Admission/deploy | Chỉ cho đúng artifact đủ policy | Bỏ kiểm tra khi telemetry/scanner lỗi |

## 5. Artifact inventory: phải biết mình cần scan những gì

Một inventory đầy đủ bắt đầu từ **outputs của pipeline**, không từ danh sách file extension.

| Artifact | Những thành phần đáng kiểm tra | Rủi ro injection liên quan |
| --- | --- | --- |
| Container image | OS packages, languages, binaries, scripts, configs, secrets | Vulnerable interpreters/parsers, command execution surfaces |
| JAR/WAR/ZIP | Java dependencies, shaded JARs, template libraries | SQL/HQL, expression/SSTI, deserialization gadget surfaces |
| npm package/web bundle | Transitive JS packages, source maps, unsafe DOM helpers | XSS, DOM sinks, prototype pollution dẫn tới logic khác |
| Python wheel/venv bundle | Python packages, native extensions, entrypoints | Template injection, command execution, parser vulnerabilities |
| Go/Rust executable | Static linking/build info, embedded libraries | Parser flaws, binary vulnerabilities, unsafe subprocess surfaces |
| Serverless package | Runtime deps, IAM config, handler code | Overprivileged injection impact, secret exposure |
| IaC/Helm manifests | RBAC, network exposure, secrets, admission | Tăng blast radius của injection |
| Template/report bundle | Render syntax, autoescaping, helper registration | SSTI, raw HTML/XSS, expression evaluation |
| Static site assets | HTML/JS/CSS, CSP, source maps, debug data | XSS exposure, hardcoded tokens, unsafe sinks |
| Database migration package | SQL files, routines, executable migrations | Dynamic SQL injection, privileged migration role |
| Model/agent package | Prompts, tool schemas, plugins, retrieval configs | Prompt injection amplification, tool authorization gaps |
| SBOM/attestation | Component list, provenance, signatures | Missing coverage hoặc giả mạo evidence |

**Một loại artifact có thể cần nhiều scanners.** Không dùng kết quả CVE của image scanner để kết luận templates không có `|safe` hoặc SQL queries đã parameterize. Ngược lại, một rule SAST trên source có thể bỏ sót OS library được đóng gói trong final image.

## 6. Scanning layers: các công cụ nhìn thấy gì?

| Phương pháp | Đầu vào | Tín hiệu thường có | Giới hạn chính |
| --- | --- | --- | --- |
| **SCA** | Manifests, lockfiles, SBOM, binary/package metadata | Known vulnerable components, license risk | Unknown bugs, reachability và missed dependencies |
| **Image scanner** | Image filesystem/layers/packages | OS và app package vulnerabilities, config/secret findings | Không chạy application logic |
| **Secret scanner** | Source, history, image layers, binaries, configs | Keys/tokens/patterns | False positives; không xác minh mọi secret còn hiệu lực |
| **IaC scanner** | Dockerfile, Helm, Terraform, K8s manifests | Excessive privileges, mounts, missing controls | Runtime enforcement còn phụ thuộc cloud/cluster |
| **Artifact static inspection** | JAR, wheel, bundle, templates, binary | Dangerous API patterns, embedded configs, generated files | Minified/obfuscated code, custom wrappers |
| **SBOM audit** | Component inventory | Coverage, component identity, missing metadata | SBOM chỉ nói “có gì”, không tự là vulnerability verdict |
| **Signature/provenance verification** | Digest, signature, attestation | Identity của builder/signer, integrity và claims | Signed artifact vẫn có thể chứa lỗ hổng |
| **DAST/runtime test** | Running service/image | Observable behavior, injection response, policy failure | Chỉ đo paths/conditions đã thử |
| **Runtime monitoring** | Deployments, connections, events | New exposures, drift, attempts, policy denies | Phản ứng sau hoặc trong execution, không thay release gate |

### Vì sao cần scan *trước* và *sau* build?

**Trước build:** SAST, secret scanning source, dependency policy và IaC review giúp sửa sớm.

**Sau build:** artifact scanning xác minh final packages, generated outputs, embedded secrets, base image layers và thứ được đưa vào registry.

**Trước deploy:** admission/gate xác minh digest và attestations đúng với policy.

**Sau deploy:** rescans theo advisory feed và runtime inventory phát hiện lỗ hổng mới, drift hoặc library bị tải thêm.

## 7. Injection prevention: artifact scanning hỗ trợ cụ thể thế nào?

Artifact scanning không “phát hiện mọi injection”, nhưng có những đóng góp quan trọng:

1. **Cập nhật parsers/interpreters:** phát hiện versions có advisory trong template engine, XML parser, image/PDF converter, ORM driver hoặc shell wrapper.
2. **Tìm unsafe build outputs:** template pack chứa raw HTML directives hoặc executable script không mong đợi.
3. **Giảm khả năng khai thác:** image có unneeded shells, compilers, suid binaries, permissive capabilities hoặc exposed secrets.
4. **Kiểm soát supply chain:** không để dependency/plugin mới được đưa vào production mà thiếu ownership và scan evidence.
5. **Chứng minh release scope:** phát hiện code fix chưa đến đúng image digest hoặc prod chạy digest cũ.
6. **Hỗ trợ ứng phó:** khi một advisory mới xuất hiện, tra SBOM để biết artifact/digest nào chứa component đó.

### Những việc scanner không thể thay

- Prepared statements cho SQL/NoSQL.
- Contextual output encoding và sanitizer cho XSS.
- Strict schema/allowlist cho OS arguments, LDAP, XPath, filenames, headers và templates.
- Authorization ở tool broker cho LLM prompt injection.
- Isolation/sandbox và least privilege cho tiến trình xử lý dữ liệu không tin cậy.
- Dynamic tests chứng minh không có unauthorized file/network/DB side effects.

**Cùng một artifact có thể scan “sạch CVE” nhưng vẫn có SQL injection do code tự viết.** Đánh giá cần nhiều kỹ thuật bổ sung.

## 8. SBOM: danh mục thành phần phần mềm trong sản phẩm build

**Software Bill of Materials (SBOM)** là một tài liệu có cấu trúc mô tả các thành phần phần mềm có mặt trong một artifact. Các định dạng phổ biến gồm **CycloneDX** và **SPDX**. SBOM thường chứa tên/version/package identifier, quan hệ dependency, supplier, licenses và các thuộc tính bổ sung.

### Mục tiêu của SBOM

Khi có advisory mới về một thư viện xử lý template, đội vận hành muốn biết:

```text
Advisory affects: template-engine family/version range
  → query SBOM inventory
  → find image digest sha256:... containing component
  → map digest to running deployments
  → identify owners and exposure
  → prioritize remediation / compensating controls
```

### Metadata nên có

| Thuộc tính | Lý do |
| --- | --- |
| Artifact digest | Liên kết SBOM với chính xác bytes được build |
| Generator/version | Biết công cụ nào thu thập và khả năng nhận diện |
| Component identity | Name, version, package URL (purl) hoặc identifier tương đương |
| Dependency relations | Phân biệt direct/transitive và container layer |
| File/package locations | Hỗ trợ giải thích scanner đã tìm component ở đâu |
| Provenance/trust level | Xác định SBOM do builder/scanner tin cậy tạo |
| Scan timestamp | Phân biệt tình trạng theo thời điểm |
| Known gaps | Dynamic libraries, vendored/shaded components, codegen, inaccessible layers |

**SBOM không tự là chứng nhận sản phẩm an toàn.** Một SBOM có thể thiếu component, có version sai hoặc bị giả mạo. Cần kiểm tra nguồn tạo SBOM, độ bao phủ, provenance và matching với artifact digest.

### Pseudocode manifest minh họa

```json
{
  "artifactDigest": "sha256:fixture-image-digest",
  "sbomFormat": "CycloneDX-or-SPDX",
  "generator": "approved-scanner-version",
  "components": [
    {
      "name": "template-engine-example",
      "version": "1.2.3",
      "relationship": "transitive"
    }
  ],
  "coverage": {
    "containerFilesystem": true,
    "runtimeDownloadedDependencies": false
  }
}
```

Đây là **JSON mô phỏng inventory**, không phải schema CycloneDX/SPDX chuẩn. Khi xuất SBOM thật, dùng generator hỗ trợ format/version và validator tương ứng.

## 9. Vulnerability matching: CVE không bằng khả năng khai thác chắc chắn

SCA/image scanners thường ánh xạ **component + version + ecosystem** tới advisory (CVE/GHSA/vendor advisories hoặc mã khác). Kết quả matching là **dấu hiệu cần triage**, không phải bằng chứng trực tiếp rằng ứng dụng có thể bị khai thác.

### Những điều cần kiểm tra

1. **Package identity** có đúng ecosystem/purl không?
2. Version từ package metadata có chính xác không, hay thư viện bị **backport patch** nhưng giữ version?
3. Advisory áp dụng tới tính năng/build options/runtime config nào?
4. Component có nằm trong **final deploy artifact** hay chỉ build-only/dev dependency?
5. Code có **đường vào từ untrusted input** đến functionality bị ảnh hưởng không?
6. Worker/container có quyền file/network/DB nào nếu bị khai thác?
7. Có mitigation hợp lệ, patch hoặc vendor fixed version không?
8. Scanner vulnerability database/feeds cập nhật đến thời điểm nào?

### Những phân loại khác nhau

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Known vulnerable dependency** | Component/version thuộc advisory matching range |
| **Reachable vulnerability** | Có bằng chứng code path có thể gọi chức năng bị ảnh hưởng |
| **Exploitable in environment** | Preconditions và controls của môi trường cho phép khai thác |
| **Detected misconfiguration** | Runtime/IaC policy tạo exposure hoặc làm tăng impact |
| **False positive** | Matching sai, backport được chứng minh hoặc component không tồn tại |
| **Not affected / mitigated** | Theo bằng chứng kỹ thuật có căn cứ, chứ không phải “scan đã pass” |

Một advisory có điểm severity cao có thể bị hạn chế bởi feature disabled; một flaw điểm trung bình ở parser công khai có quyền rộng vẫn đáng ưu tiên. Cần **contextual risk**, không chỉ sắp xếp theo một score.

### Tránh tự giả lập “reachability = false”

Nếu SCA không có khả năng phân tích call graph của ngôn ngữ/framework, kết quả không phát hiện đường gọi phải được ghi là **unknown/not assessed**, không tự biến thành “unreachable”. Reflection, dynamic imports, plugins, template expressions và native code có thể che giấu đường gọi.

## 10. CVSS, EPSS, KEV, VEX và risk triage

Trong vận hành, các nguồn như **CVSS**, **EPSS**, danh mục **Known Exploited Vulnerabilities (KEV)** và **Vulnerability Exploitability eXchange (VEX)** có thể giúp bổ sung góc nhìn. Vai trò khác nhau:

- **CVSS:** đánh giá mức nghiêm trọng theo hệ quy chiếu công bố, không trực tiếp đo xác suất bị tấn công của hệ thống cụ thể.
- **EPSS:** ước lượng xác suất khai thác ngoài thực tế trong một cửa sổ thời gian dựa trên mô hình/dữ liệu hiện có; không phải chứng cứ hệ thống của bạn đã bị tấn công.
- **KEV:** danh mục lỗ hổng được ghi nhận có khai thác trong thực tế theo tiêu chí cơ quan công bố; không nhất thiết đầy đủ mọi lỗ hổng đang bị lợi dụng.
- **VEX:** tuyên bố trạng thái affected/not affected/fixed/under investigation cho sản phẩm cụ thể, cần **issuer, scope, justification và provenance**.

### Một decision matrix

| Kết quả scan | Runtime context | Quyết định gợi ý |
| --- | --- | --- |
| Known exploited, external-facing, reachable | Không có mitigation | Chặn hoặc xử lý khẩn theo policy |
| Critical advisory, component present, reachability unknown | High-impact service | Triage ưu tiên, có thể block cho đến khi có evidence |
| Package dev-only, không vào final image | Final artifact được xác minh | Giảm scope release risk; build risk vẫn review |
| Patched vendor backport có evidence | Artifact/distro đúng | Ghi exception/VEX có thời hạn, rescans |
| Scanner failure/unknown DB freshness | Bất kỳ high-risk release | Không tự ghi PASS; áp fail policy |
| No known vulnerabilities | App vẫn có injection code paths | Tiếp tục SAST/DAST/unit tests |

**Không áp một threshold cố định cho mọi dịch vụ** khi threat model và thời gian vá khác nhau. Policy có thể nghiêm hơn với internet-facing authentication, untrusted file parsing hoặc tool executors có đặc quyền.

## 11. Secret scanning trên artifact: không chỉ source và git history

Secrets có thể xuất hiện trong **image filesystem, intermediate layers, application config, debug files, source maps, compiled bundles, logs hoặc archive** ngay cả khi đã xóa ở source mới.

### Các nguồn rò rỉ điển hình

- `.env`/`credentials.json`/SSH keys bị copy vào final image.
- Build arguments hoặc generated config nhúng token.
- `npm`/`pip` registry auth token nằm trong configuration.
- Frontend bundle đóng gói API credential **thực sự có quyền**, không phải public client key.
- Crash dumps, debugging files hoặc tests fixtures chứa dữ liệu thật.
- Một file đã xóa ở layer mới nhưng vẫn có dấu vết trong **image history/older layers**.

### Mô hình xử lý

```text
Scan candidate file/layer/bundle
  → secret pattern or entropy signal
  → classify token kind/context
  → restricted validation, if authorized
  → quarantine finding metadata; do not print raw secret
  → rotate/revoke if exposure confirmed
  → rebuild clean artifact and verify digest
```

**Không tự gọi thử secret lên production API** chỉ để xác minh token có hiệu lực nếu chưa có quy trình và quyền. Tạo test fixtures bằng token giả có thể dùng để kiểm tra scanner không in nội dung ra logs.

### “Xóa secret trong commit mới” có đủ không?

Không. Nếu secret đã đi vào artifact, registry hoặc log của pipeline, cần điều tra **phạm vi phát tán** và thay/revoke credential khi phù hợp; việc tạo image mới không khiến những bytes cũ biến mất khỏi nơi đã được publish.

## 12. Container image scanning: OS package, app dependency và layer

Container image là một chuỗi layers/filesystem metadata được registry lưu. Scanner có thể phân tích package databases, file signatures, language dependency manifests và image config.

### Một cuộc kiểm tra có mục đích

| Bề mặt | Câu hỏi |
| --- | --- |
| Base image | OS/distro version đã được cập nhật và hỗ trợ chưa? |
| App packages | Direct/transitive deps, lockfiles, native extensions |
| Binaries/tools | Shells, image/PDF converters, package managers có cần ở runtime? |
| Users/capabilities | Image có mặc định chạy root? Runtime có override an toàn? |
| Entrypoint/cmd | Có thực thi shell string raw hay script không được review không? |
| Files/layers | Có tokens, host paths, debugging artifacts hoặc sensitive configs? |
| Exposed ports | Có phù hợp deployment/network policy? |
| Certificates | Roots/CA và truststore có đúng policy không? |
| Metadata | Version labels, provenance, digest, source revision |

### Scanner thường không biết hết runtime

Một image được scan có thể chạy bằng privileged Pod, mount host secrets hoặc dùng network policy mở. Đây là **deployment/IaC context** không thể suy chỉ từ image. Image có `USER 1000` không chứng minh runtime process không được override chạy root hoặc có mounted credentials.

### Final image vs build stage

Multi-stage builds nên hạn chế compilers/dev tools trong runtime image, nhưng **scan cả build risk khi cần** vì build scripts có thể thực thi code bên thứ ba. Đồng thời phải scan **final image** vì đó là thứ production thực sự dùng.

## 13. Ngôn ngữ và package formats: phụ thuộc ẩn cần rà soát

**Java:** `JAR` có thể chứa shaded/relocated dependencies; metadata Maven có thể không mô tả đúng mọi class được đóng gói. Có thể cần archive inspection và heuristic signature matching, kết hợp runtime tests.

**Node.js:** `node_modules`, lockfiles và transpiled/minified bundles có thể khác nhau. Frontend bundles không phản ánh server-only packages; scanner cần biết artifact nào chạy ở browser hay server.

**Python:** wheel có thể chứa native extension, vendored library hoặc dynamic imports; một venv trong image không đồng nhất với `requirements.txt` của repository.

**Go/Rust:** binaries có thể statically linked; distro package scanner có thể bỏ sót embedded libraries nếu thiếu build info. Cần binary-specific component extraction/provenance khi khả thi.

**.NET:** published output có runtime-dependent/self-contained variants và bundled assemblies. Kiểm tra final publish directory, không chỉ project file.

**PHP:** composer dependencies có thể được vendored vào runtime image, plugins scripts có thể được thực thi trong build.

### Bài học chung

**Scanner coverage phụ thuộc khả năng giải mã artifact format.** Nếu không có extractor cho một format/plugin, ghi rõ `coverageGap` và bổ sung SAST/manual review/runtime tests, không trả kết luận “không có vulnerable components” cho phần chưa nhìn thấy.

## 14. Static artifact inspection cho những pattern injection

Ngoài SCA, một số scanners có thể kiểm tra **compiled templates, generated JavaScript, SQL migration, config files và plugin manifests** để tìm các dấu hiệu nguy cơ.

| Artifact content | Ví dụ tín hiệu | Vì sao cần điều tra |
| --- | --- | --- |
| Template bundle | `|safe`, `|raw`, triple braces, unsafe filter | XSS escape bypass, chưa chắc bị exploit |
| Server library | `render_template_string`, `eval`, `exec`, raw SQL APIs | Có thể đưa user text thành source |
| JS bundle | `innerHTML`, `dangerouslySetInnerHTML` | Unsafe DOM sinks; cần trace value provenance |
| SQL migrations | Dynamic SQL builder/stored routines | SQL injection trong stored logic |
| CLI wrapper script | `sh -c` với biến string | OS command injection nếu biến do input kiểm soát |
| XML parser config | External entity loading hoặc entity expansion | XXE/XML parser risks |
| LLM agent config | Tool list quá rộng, no approval, raw prompt template | Tool authorization/prompt injection impact |
| Server config | Debug mode, public admin endpoint | Tăng exposure/impact |
| Markdown/HTML bundle | Raw HTML allowed hoặc sanitizer absent | Output injection khi render |

**Không sử dụng grep hit làm CVE.** Ví dụ `innerHTML` có thể được dùng với trusted static literal; một `eval` có thể chỉ tồn tại trong test fixtures; một template có `|safe` có thể render literal do code sở hữu. Cần **source-to-sink review, context, data flow và test**.

### Đặc biệt với source maps

Source maps có thể hữu ích cho phân tích, nhưng việc publish chúng không chủ đích có thể tiết lộ cấu trúc mã nguồn, paths hoặc content. Đánh giá policy phát hành của source maps, không giả định chúng luôn chứa secret hay luôn phải cấm.

## 15. IaC và deployment configuration: artifact an toàn vẫn có thể chạy quá quyền

Một parser service có thể dùng prepared statements, có version thư viện đã vá, nhưng nếu Kubernetes Pod chạy privileged, mount service-account token hoặc có quyền gọi metadata/DB nội bộ, một lỗi injection khác sẽ có **blast radius lớn hơn**.

### Những fields cần review

```yaml
# Kubernetes fragment minh họa — chưa phải một manifest triển khai đầy đủ.
securityContext:
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
```

**Lưu ý:** `runAsNonRoot` thường là pod/container security context; `allowPrivilegeEscalation`, `readOnlyRootFilesystem` và `capabilities` thuộc **container securityContext**. Đoạn trên chỉ minh họa thuộc tính ở **container level**, cần đặt đúng vị trí trong manifest thực và test trên cluster thật.

Các rules IaC/image config nên xét:

1. **RBAC/permissions:** process/account có thể truy cập resources nào?
2. **Network:** egress đến metadata, internal DB, admin APIs có bị hạn chế?
3. **Filesystem:** secrets, writable mounts, sockets, hostPath có exposure không?
4. **Runtime limits:** memory/CPU/pids/timeouts có quota phù hợp cho parser/code?
5. **Deployment identity:** image digest và attestation policy có được kiểm tra?
6. **Entry point:** có shell source construction từ env vars/config chưa trusted?
7. **Environment:** production debug flags, verbose SQL logging hoặc unsafe template mode?

### Static IaC check khác enforcement test

Một YAML `NetworkPolicy` có thể tồn tại nhưng CNI không enforce hoặc policy khác cho phép traffic. Scanner chỉ tìm **tín hiệu cấu hình**; cần kiểm thử thực tế các chốt quan trọng, đặc biệt egress/secret access và quyền service account.

## 16. Provenance và attestation: biết artifact đến từ đâu

**Build provenance** mô tả những gì tạo ra artifact: source revision, build invocation, builder identity, dependencies/inputs và môi trường/các bước liên quan ở mức công bố. **Attestation** là một tuyên bố có cấu trúc về artifact hoặc quá trình build/scanning và thường được gắn với **artifact digest**.

### Bộ thông tin đáng theo dõi

| Trường | Cần trả lời |
| --- | --- |
| Subject digest | Chính xác file/image nào được nói tới? |
| Builder identity | Builder có trong danh sách được phép không? |
| Source revision | Commit/branch/tag nào đã được review? |
| Build workflow | Pipeline nào, policy/quyền gì? |
| Materials/dependencies | Các nguồn hoặc dependency được dùng |
| Scan run/tool version | Scan được chạy khi nào bằng tool/database nào? |
| Scan result/decision | Findings và policy decision được liên kết thế nào? |
| Signature/verifier | Ai chứng thực và hệ thống kiểm tra trust root ra sao? |

**Không tự tin một trường `builder: trusted` trong JSON do artifact cung cấp.** Cần kiểm tra **signature/attestation identity**, trust root, workflow binding, thời điểm và digest trong hệ thống đáng tin.

### Signed không đồng nghĩa safe

Một builder có thể ký đúng vào một artifact chứa lỗ hổng injection. Chữ ký chỉ hỗ trợ kiểm chứng integrity/origin theo trust model, không có nghĩa **code đã được review đầy đủ hoặc không có CVE**.

### VEX cũng phải ràng buộc scope

Nếu một vendor phát hành VEX “not affected”, cần xác minh **product/version/component** mà tuyên bố áp dụng. Không lấy VEX của image A để tự waive findings trên image B.

## 17. Content digest: chống tình trạng scan một thứ, deploy thứ khác

Một **content digest** được tính từ bytes/manifest theo định dạng artifact. Với container image, image manifest digest xác định nội dung theo registry semantics; có thể có **multi-platform image index** trỏ tới nhiều per-platform manifests.

```text
Tag: application:release-2026-11-30
  ├─ digest index sha256:...             (multi-architecture)
  ├─ linux/amd64 manifest sha256:...
  └─ linux/arm64 manifest sha256:...
```

Nếu scanner kiểm tra amd64 image nhưng Kubernetes kéo arm64 image có dependency khác, một kết luận duy nhất “tag đã được scan” là chưa đủ. Release policy phải xác định **đang xét index hay từng platform manifest**, và scan các targets được phép deploy.

### Một lỗi TOCTOU điển hình

```text
Pipeline scans tag=latest → digest A
Somebody moves tag=latest → digest B
Deployment pulls tag=latest → digest B
```

Đây là lỗi **time-of-check/time-of-use** ở artifact identity.

**Sửa:** build artifact **một lần**, scan/attest subject digest, promotion theo digest và deploy pin digest; admission controller xác minh digest/attestation/approved policy.

### Digest không tự giải quyết quyền

Attacker có thể đăng một artifact độc hại rồi công bố digest hợp lệ của nó. Digest giúp integrity, không xác nhận **builder có quyền**, **component đã được scan** hay **release được phê duyệt**.

## 18. Supply chain policy gate: biến findings thành quyết định có căn cứ

Một release gate cần phân biệt:

- **Scan succeeded, no applicable blocking findings**
- **Scan succeeded, blocking findings**
- **Scan failed or incomplete**
- **Artifact identity mismatch**
- **Approved exception for this exact artifact/issue**

Không nên chỉ parse stdout cho cụm “0 vulnerabilities”: scanner có thể timeout, trả error, dùng DB cũ, chỉ scan một platform hoặc xuất file report rỗng.

### Một hợp đồng gate minh họa

```json
{
  "artifactDigest": "sha256:fixture-subject",
  "scanStatus": "SUCCEEDED",
  "coverage": {
    "osPackages": true,
    "languageDependencies": true,
    "secrets": true,
    "configuration": true,
    "platformsComplete": true
  },
  "vulnerabilityDbFreshness": "WITHIN_POLICY",
  "findings": {
    "blocking": 0,
    "acceptedWithExpiry": 2,
    "untriaged": 0
  },
  "releaseDecision": "PASS"
}
```

Đây **không phải schema của một scanner có thật**. Quyết định `PASS` chỉ hợp lệ khi các trường được tính bởi **policy engine đáng tin**, xác minh scan subject, tools, provenance và ngoại lệ. Không chấp nhận JSON do một CI job tùy ý tự viết rồi tuyên bố pass.

### Điều kiện chặn có thể gồm

1. Artifact subject/digest không khớp release request.
2. Scanner thất bại hoặc thiếu required artifact coverage.
3. Vulnerability database quá cũ so với policy.
4. Có confirmed secret hoặc private key trong final artifact.
5. Có advisory chặn theo risk tier mà chưa được triage/remediate.
6. Container chạy root/privileged hoặc mount sensitive paths trái policy.
7. Không có provenance/attestation từ builder được phê duyệt.
8. Exception hết hạn hoặc áp dụng cho digest khác.
9. Image tag đã thay digest giữa scan và promotion.
10. Artifact được deploy ở architecture/platform chưa từng được scan.

### Khi nào nên dùng cảnh báo thay vì chặn?

Policy có thể cho phép một số advisory low risk với SLA khắc phục, đặc biệt ở môi trường ít nhạy cảm. Nhưng cần **thời hạn, owner, bằng chứng và khả năng thu hồi ngoại lệ**; tránh biến toàn bộ scanner thành “informational only” chỉ để pipeline luôn xanh.

## 19. Build once, scan once, promote by digest — nhưng phải rescan khi dữ liệu thay đổi

Một mô hình pipeline tốt là:

```text
Source + reviewed lockfiles
    ↓ isolated build
Immutable artifact digest
    ↓ initial scan (all required categories/platforms)
SBOM + signed/verified provenance
    ↓ policy gate
Approved digest
    ↓ registry promotion (without rebuild)
Staging → production (same digest)
    ↓ periodic re-evaluation against updated vulnerability feeds
Patch/rebuild if required
```

**Scan once** ở đây nghĩa là **không cần rebuild giữa staging/production để sinh artifact khác**, không phải “chỉ scan một lần vĩnh viễn”. Khi advisory mới được công bố hoặc rule database thay đổi, cùng một digest có thể phải được **rescan/re-evaluate** và decision bị thu hồi.

### Promotion không được đổi content

Nếu pipeline rebuild ứng dụng để “tạo production image”, digest thay đổi. Kết quả scan của staging build cũ **không tự chuyển sang production artifact mới**. Nếu có lý do cần rebuild, phải scan/attest digest mới.

### Scan khi nào trong lịch vận hành?

- Mỗi build/release candidate.
- Trước deploy hoặc theo yêu cầu admission policy.
- Theo lịch rescans của deployed artifact inventory.
- Khi có advisory quan trọng liên quan một component.
- Khi scanner signatures/rules hoặc dependency database thay đổi.
- Khi image/platform/runtime base được cập nhật.

**Rescan không phải redeploy**, nhưng một finding mới có thể kích hoạt remediation theo SLA và incident policy.

## 20. Scanner là một công cụ xử lý artifact không tin cậy

Một **scanner cũng là parser**: nó đọc ZIP/JAR/TAR, image manifests, package metadata, source maps, file paths, config và JSON từ bên thứ ba. Do đó **scanner có attack surface riêng**.

### Threat model đối với scanner

| Đầu vào | Nguy cơ |
| --- | --- |
| Archive/image layer độc hại | Decompression bomb, symlink/path traversal, parser bug |
| Package metadata | Tên/JSON không chuẩn, Unicode/log injection |
| Repo build script | Arbitrary code nếu scanner/install tự chạy lifecycle scripts |
| Registry URL/credentials | SSRF/credential exposure qua remote fetch |
| Scanner plugins/rules | Thực thi code không được review |
| Attestation/report file | Policy parser confusion hoặc forged PASS |
| Artifact source path | TOCTOU, symlink vào host paths nhạy cảm |

### Sandbox và quyền

1. Chạy scanner với **identity ít quyền**, không dùng production DB/cloud admin tokens.
2. Mount artifact **read-only**; output report riêng có quota.
3. Giới hạn CPU, memory, unpacked bytes, nesting, file count và wall time.
4. Không tự thực thi package installation hooks, build scripts hoặc artifact entrypoints.
5. Chỉ cho scanner network đến registry/advisory feeds được phê duyệt, hoặc dùng mirrors.
6. Không mount container-runtime socket/host root vào scanner nếu không có kiểm soát riêng.
7. Sanitise/structure logs và giới hạn output size.
8. Ghi tool/runtime/rule DB version để tái hiện kết quả.

**Không khuyến nghị “để scan tốt thì chạy Docker --privileged”.** Nếu workflow cần đọc image layers, thiết kế registry-based hoặc daemonless access và policy quyền phù hợp; không cấp root/host access theo mặc định.

## 21. Registry và artifact access policy

Một artifact được push lên registry chưa chắc đã được phép **deploy**. Cần tách:

**Upload permission:** ai được push artifact vào vùng staging/quarantine.

**Scan permission:** scanner/service identity nào được đọc candidate và tạo findings.

**Promotion permission:** chỉ release bot/policy engine được đánh dấu artifact đã duyệt.

**Deployment permission:** admission/deploy pipeline chỉ lấy digest có decision/attestation hợp lệ.

### Kiến trúc registry

```text
untrusted / staging registry
    ↓ scan and verify digest
quarantine on failure ──► remediation ticket
    ↓ pass / reviewed exception
approved registry/repository
    ↓ deploy pinned digest + verify policy
production workload
```

Không dựa vào tên tag như `secure`, `scanned` hay `production` do build job tùy ý viết. Tag là **metadata có thể thay đổi** và không phải bằng chứng kiểm tra.

### Quyền truy cập report

SBOM và scan report có thể tiết lộ **package versions, internal filenames, architecture và secrets metadata**. Phân quyền report theo nhóm, redact raw secret values và chỉ xuất phần cần cho đối tượng sử dụng.

## 22. CI/CD pipeline tham khảo: build, scan, gate, attest, promote

Một pipeline có thể chạy trên GitHub Actions, GitLab CI, Jenkins hoặc nền tảng khác. Điểm quan trọng là **thứ tự và trust boundary**, không phải tên plugin:

```yaml
# PSEUDOCODE — mô hình các stages, KHÔNG phải cú pháp CI hoàn chỉnh.
stages:
  - stage: build
    inputs: [reviewedCommit, lockedDependencies]
    output: immutableArtifactAndDigest
    security: isolatedBuilder

  - stage: inspect
    inputs: [immutableArtifactDigest]
    actions:
      - generateSBOM
      - scanOperatingSystemAndLanguagePackages
      - scanEmbeddedSecrets
      - inspectDeploymentConfiguration
      - verifyRequiredPlatformCoverage
    output: normalizedFindings
    security: readOnlyArtifact, boundedScanner

  - stage: policy
    inputs: [artifactDigest, verifiedFindings, trustedBuilderIdentity]
    actions: [checkCompleteness, applyRiskPolicy, validateExceptions]
    onError: blockRelease

  - stage: attest
    condition: policyPassed
    actions: [signOrAttestExactArtifactDigest]

  - stage: promote
    condition: verifiedAttestation
    actions: [copyExactDigestToApprovedRepository]

  - stage: deploy
    actions: [admissionVerifyDigest, verifyAttestation, deployByDigest]
    onError: denyDeployment
```

**Không lấy snippet này làm cấu hình chạy trực tiếp.** Mỗi CI platform có schema, permission model, artifact storage và cách truyền output khác nhau. Khi triển khai, pin versions/digests của actions hoặc scanner containers, kiểm tra integrity và credentials của tất cả jobs.

### Tách quyền giữa stages

- Build job chỉ có quyền ghi **candidate registry**, không production deploy.
- Scan job chỉ đọc candidate artifact và ghi scan report.
- Policy/signing job không nhận raw secrets từ artifact và chỉ ký **pass decision** được xác minh.
- Promotion job kiểm tra digest và release authorization.
- Deploy job/admission không tin tuyên bố từ arbitrary PR job.

### Pull requests từ forks hoặc nguồn chưa trusted

Không cấp registry signing key, long-lived token hoặc production deployment credentials cho workflow thực thi code từ untrusted PR. Dùng **separate trusted promotion workflow**, policy checks và chỉ đọc artifacts sau xác minh provenance/authorization.

## 23. Tooling minh họa: Syft, Grype, Trivy, secret scanners

Một triển khai có thể chọn các công cụ theo khả năng hỗ trợ format và risk model:

- **SBOM generators** (chẳng hạn Syft): tạo inventory cho image/filesystem/package.
- **Vulnerability scanners** (chẳng hạn Grype hoặc Trivy): đối chiếu component/package với advisory feeds.
- **Secrets scanners** (chẳng hạn Gitleaks hoặc TruffleHog): tìm mẫu token/key trong nguồn hoặc artifacts tùy tính năng.
- **IaC scanners** (chẳng hạn Checkov, tfsec/trivy config hoặc policy-as-code): phát hiện cấu hình triển khai rủi ro.
- **SAST tools** (chẳng hạn Semgrep hoặc CodeQL): phân tích source/build outputs theo quy tắc và data flow khi được hỗ trợ.
- **Signature/attestation tools** (chẳng hạn Cosign và các verifier tương thích): xác minh artifact identity/provenance theo trust model.

**Các công cụ không hoàn toàn thay thế lẫn nhau.** Một scanner có thể hỗ trợ nhiều loại scan, nhưng coverage khác nhau theo file format, phiên bản và cách cấu hình. Không được bật một flag chung rồi giả định nó kiểm tra đủ **OS packages, npm deps, secrets, IaC, prompts, templates và runtime injection**.

### Command ví dụ *chỉ để minh họa ý tưởng*

```sh
# Chỉ chạy trên artifact/image có quyền trong môi trường phù hợp.
# <IMAGE_REF_PINNED_BY_DIGEST> là placeholder, không phải tên thật.
syft "<IMAGE_REF_PINNED_BY_DIGEST>" -o cyclonedx-json > sbom.json
grype "<IMAGE_REF_PINNED_BY_DIGEST>" -o json > findings.json
```

Các tham số/exit behavior có thể thay đổi theo phiên bản. Trước triển khai thật, xem **tài liệu tool version đang pin**, cách truy cập registry và cơ chế phân biệt scanning failure với findings. Không tự coi exit status `0` của mọi scanner là “không có CVE”; nhiều công cụ có exit semantics/report modes tùy cấu hình.

### Không sử dụng filenames do artifact kiểm soát làm lệnh

Một tool wrapper chạy `sh -c "scanner " + imageName` hoặc đưa artifact metadata vào shell command có thể tự trở thành **OS command injection sink**. Gọi scanner bằng **executable cố định + argument array** và chuẩn hóa image reference/digest từ trusted registry record.

## 24. Python policy gate: mẫu code thuần, fail closed

Ví dụ sau không chạy scanner, không kết nối registry và không xác minh chữ ký. Nó minh họa **logic quyết định khi đã nhận một report được hệ thống tin cậy xác thực**. Việc xác thực report/digest/attestation phải nằm ở layer riêng.

```python
from dataclasses import dataclass
from typing import Literal

REQUIRED_SCANS = frozenset({
    "os-packages",
    "language-dependencies",
    "secrets",
    "configuration",
})

@dataclass(frozen=True)
class VerifiedScan:
    artifact_digest: str
    result: Literal["SUCCEEDED", "FAILED", "INCOMPLETE"]
    completed_scan_types: frozenset[str]
    database_fresh: bool
    platforms_complete: bool
    blocking_findings: int
    untriaged_findings: int

def decide_release(
    approved_digest: str,
    report: VerifiedScan,
) -> tuple[str, str]:
    if not approved_digest.startswith("sha256:"):
        return "BLOCK", "INVALID_SUBJECT"
    if report.artifact_digest != approved_digest:
        return "BLOCK", "DIGEST_MISMATCH"
    if report.result != "SUCCEEDED":
        return "BLOCK", "SCAN_NOT_COMPLETE"
    if not REQUIRED_SCANS.issubset(report.completed_scan_types):
        return "BLOCK", "MISSING_SCAN_COVERAGE"
    if not report.database_fresh:
        return "BLOCK", "STALE_ADVISORY_DATA"
    if not report.platforms_complete:
        return "BLOCK", "PLATFORM_COVERAGE_MISSING"
    if report.blocking_findings > 0:
        return "BLOCK", "BLOCKING_FINDINGS"
    if report.untriaged_findings > 0:
        return "BLOCK", "UNTRIAGED_FINDINGS"
    return "PASS", "POLICY_SATISFIED"
```

**Trọng tâm:** `PASS` chỉ xuất hiện nếu **đúng subject, scan hoàn tất, đủ coverage, DB fresh và không còn blocking/untriaged findings**.

### Những giả định cần ghi rõ

1. `VerifiedScan` **không tự verified chỉ vì type annotation**. Caller phải lấy report từ storage/attestation đã xác thực.
2. `startswith("sha256:")` không kiểm tra digest format/integrity thực. Production code cần parse/verify digest nghiêm ngặt.
3. Một `blocking_findings` được tính từ **policy version đã duyệt**, không cho build job tự đặt thành 0.
4. Ngoại lệ `approved_exception` cần được validate theo artifact, finding, owner và expiry tại policy engine.
5. Rule về freshness, coverage và severity phụ thuộc risk tier/version; code chỉ minh họa core fail-closed behavior.
6. Release gate không thay admission check để ngăn deploy ngoài pipeline.

## 25. Unit tests cho digest và scanner failure

### Python/pytest

```python
from dataclasses import replace

def complete_report(digest: str) -> VerifiedScan:
    return VerifiedScan(
        artifact_digest=digest,
        result="SUCCEEDED",
        completed_scan_types=REQUIRED_SCANS,
        database_fresh=True,
        platforms_complete=True,
        blocking_findings=0,
        untriaged_findings=0,
    )

def test_pass_when_subject_and_coverage_match():
    digest = "sha256:" + "a" * 64
    assert decide_release(digest, complete_report(digest)) == (
        "PASS", "POLICY_SATISFIED"
    )

def test_mismatched_digest_never_inherits_scan_result():
    approved = "sha256:" + "a" * 64
    scanned = "sha256:" + "b" * 64
    assert decide_release(approved, complete_report(scanned))[0] == "BLOCK"

def test_incomplete_scan_fails_closed():
    digest = "sha256:" + "a" * 64
    partial = replace(
        complete_report(digest),
        result="INCOMPLETE",
    )
    assert decide_release(digest, partial) == (
        "BLOCK", "SCAN_NOT_COMPLETE"
    )

def test_required_coverage_cannot_be_silently_skipped():
    digest = "sha256:" + "a" * 64
    missing_secrets = replace(
        complete_report(digest),
        completed_scan_types=frozenset({"os-packages", "language-dependencies",
                                      "configuration"}),
    )
    assert decide_release(digest, missing_secrets) == (
        "BLOCK", "MISSING_SCAN_COVERAGE"
    )

def test_new_blocking_finding_prevents_promotion():
    digest = "sha256:" + "a" * 64
    report = replace(complete_report(digest), blocking_findings=1)
    assert decide_release(digest, report)[0] == "BLOCK"
```

### Những tests còn thiếu nếu triển khai thật

- Report signature/issuer và policy identity được xác minh.
- Scan result thực có schema/version hợp lệ.
- Source image digest đúng registry manifest.
- Platform index/per-architecture coverage được chứng minh.
- Scanner failure timeout hoặc DB unavailable không được biến thành empty report.
- Exception chỉ đúng finding/digest, có expiry và người phê duyệt.
- Promotion/deployment không thay artifact digest.
- Artifact và report không bị thay đổi **sau khi gate check**.

**Không chỉ test return value của hàm policy.** Một unit test không chứng minh registry permissions, admission control hoặc supply chain evidence an toàn.

## 26. Exception và risk acceptance không được làm mất accountability

Không phải finding nào cũng có thể vá ngay. Một policy ngoại lệ có thể hợp lý khi vendor đã backport patch, tính năng bị ảnh hưởng không dùng được hoặc mitigation được xác minh.

### Một exception record

```yaml
exceptionId: EXC-FIXTURE-2026-042
artifactDigest: "sha256:<exact-approved-digest>"
findingId: "advisory-or-policy-rule-id"
component: "example-template-library"
decision: "ALLOW_WITH_CONDITIONS"
justification: "Vendor backport evidence / feature disabled"
evidenceRefs:
  - "ticket-reviewed-by-security"
  - "runtime-regression-test-id"
ownerTeam: "application-security"
approvedBy: "authorized-reviewer-role"
expiresAt: "2026-12-14T00:00:00Z"
conditions:
  - "restricted-network-policy"
  - "repeat scan when vendor advisory changes"
```

Giá trị là **fixture**, không mô tả ngoại lệ thật. Dạng production cần **schema validation, approval RBAC, immutable audit và revocation mechanism**.

### Những lỗi trong exception management

- Ngoại lệ dựa trên **package name** và áp dụng cho mọi version/image.
- Không có thời hạn hoặc owner.
- Auto-renew chỉ để pipeline xanh.
- Không có bằng chứng feature disabled/patch backport.
- Cho build job tự tạo exception.
- Ngoại lệ CVE được áp luôn cho **secret leaks** hoặc policy violation khác.
- Chỉ ghi `not exploitable` mà không kiểm tra data flow/deployment.

### VEX và exception nội bộ

VEX là một **tuyên bố về ảnh hưởng** theo sản phẩm/phiên bản, còn exception nội bộ là **quyết định chấp nhận rủi ro có kiểm soát**. Hai thứ có thể hỗ trợ nhau nhưng không đồng nhất. Một VEX `not_affected` không có provenance hoặc không đúng artifact không nên tự đóng finding.

## 27. Scan completeness: “0 findings” có thể là 0 vì không nhìn thấy gì

Một trong những rủi ro lớn nhất của DevSecOps là **false confidence**:

```text
Scanner exits successfully
    but skips unsupported package ecosystem
    or cannot unpack a nested archive
    or excludes one image platform
    or uses stale/empty advisory DB
    → report lists 0 findings
    → dashboard says "clean"
```

### Coverage checklist

| Khả năng | Câu hỏi |
| --- | --- |
| Artifact identity | Scanner có đọc **đúng digest** không? |
| Supported formats | Có nhận biết JAR/wheel/static binary/bundle layers? |
| Nested archives | Có giới hạn sâu nhưng vẫn báo skipped content? |
| Language ecosystem | Direct/transitive/vendored dependencies có được thấy? |
| Platforms | Multi-architecture index được kiểm tra đủ? |
| Secret scanning | Final image và relevant layers/files có được quét? |
| Rule database | Advisory source có cập nhật, integrity đúng? |
| Scanner errors | Unsupported/parse failure có thành `INCOMPLETE`? |
| Output report | Đầy đủ schema/tool version/coverage metadata? |
| Trust | Report được tạo bởi builder/scanner identity cho phép? |

### Báo cáo bốn trạng thái

Nên phân biệt **PASS, FAIL, INCOMPLETE, NOT_APPLICABLE** cho từng check. Ví dụ secret scanning của một manifest-only artifact có thể cần policy khác image. Nhưng `NOT_APPLICABLE` phải có lý do rõ, không được dùng như lối tắt bỏ một lớp bảo vệ cho artifact có nguy cơ.

## 28. Quét định kỳ và phản ứng khi advisory mới xuất hiện

Một image digest đã scan ngày phát hành có thể trở nên rủi ro khi có **advisory mới**. Không cần code mới để risk level thay đổi.

### Luồng vận hành

1. Registry/deployment inventory ánh xạ **running workload → digest → SBOM**.
2. Advisory feed cập nhật thông tin affected ranges/fixes.
3. Vùng ảnh hưởng được truy tìm theo component identity và packages.
4. Dịch vụ được phân loại theo internet exposure, data sensitivity, untrusted input path và runtime privilege.
5. Teams nhận ticket/alert có owner/SLA/căn cứ.
6. Fix được build thành **digest mới**, scan, test, attest rồi deploy.
7. Khi chưa vá được, áp mitigation và risk acceptance có expiry.
8. Xác minh **không còn runtime instance dùng digest cũ** nơi policy yêu cầu.

### Vì sao cần runtime inventory?

Một CI report từ tháng trước không nói được **cluster hôm nay đang chạy image nào**. Scanner feed và deployment inventory phải liên kết để biết artifact còn được sử dụng, đã rollback hay nằm ở một môi trường khác.

### Một cảnh báo nên chứa

```text
Finding: advisory ID + affected component
Artifact subject: immutable digest and platform
Owner/service: mapped from deployment inventory
Exposure: external/internal; trust boundary
Risk: severity + exploitability + compensating controls
Evidence: scanner/version/advisory DB timestamp
Action: patch/rebuild, restrict, triage exception
Status: OPEN / MITIGATED / FIXED / ACCEPTED_WITH_EXPIRY
```

Không gửi raw credentials, full private file contents hoặc unredacted SBOM chi tiết cho nơi không được phép chỉ để tạo alert.

## 29. Artifact scanning theo đường injection cụ thể

Một chương trình scanning hiệu quả nên gắn **finding class với trust boundary của ứng dụng**, thay vì quét tất cả gói rồi gửi một danh sách CVE dài không có context.

### A. SQL/NoSQL injection trong service

**Artifact:** server binary/JAR/container, ORM client được generate, SQL migration bundle.

**Scans giúp:** biết version database driver, ORM, query parser; tìm static patterns `execute(rawSql)`, `literal(...)`, `queryRawUnsafe(...)` nếu code/bundle format hỗ trợ; kiểm tra stored procedure files và runtime role config.

**Cần bổ sung:** SAST/taint analysis cho input→query source, unit tests cho parameter binding, DB integration tests, tenant authorization. **Một ORM version không có CVE không chứng minh developer không nối SQL**.

### B. Template/Expression injection

**Artifact:** compiled server templates, JS/Java/Python engine packages, report plugins.

**Scans giúp:** phát hiện vulnerable engine/advisory, raw output directives trong template files, plugin helper registrations, embedded dynamic template compilation APIs.

**Cần bổ sung:** trust boundary cho template source/data, sandbox nếu hỗ trợ user-authored templates, test canary expression vô hại, context escaping và không cấp quyền file/DB rộng.

### C. OS command/argument injection

**Artifact:** helper scripts, executables, container image, system package tools, pipeline scripts.

**Scans giúp:** inventory `sh`/`bash`/interpreter versions, shell execution patterns, unsafe wrapper scripts, container privileges, embedded secret/env config.

**Cần bổ sung:** safe argv APIs, executable allowlist, option grammar validation, process sandbox và no side effects tests. **Shell không có CVE** vẫn nguy hiểm nếu code tự xây `sh -c` từ request.

### D. XSS/HTML/DOM injection

**Artifact:** frontend JS bundle, HTML templates, Markdown renderer packages, sanitizer libraries.

**Scans giúp:** inventory sanitizers/framework versions, tìm `innerHTML`/`v-html`/raw template markers, CSP/security headers config.

**Cần bổ sung:** browser E2E trên DOM cuối, output contextual encoding, URL policy, rich text sanitizer tests. Pattern hit không đồng nghĩa exploit; missing pattern không chứng minh an toàn.

### E. XML/LDAP/XPath/Regex/CSV/headers

**Artifact:** XML parsers, LDAP clients, regex engines, export libraries, document processors.

**Scans giúp:** package vulnerabilities, config của XML external entities, libraries/outdated exporters.

**Cần bổ sung:** grammar-specific escaping/binding, parser configuration, complexity/resource limits và negative tests. SQL parameterization **không áp dụng nguyên dạng** sang mọi interpreter.

### F. Prompt injection/AI agent tooling

**Artifact:** agent container, tool plugin bundle, prompt templates, retrieval config, memory/connector policies.

**Scans giúp:** inventory exposed tools/plugins, embedded secrets, unsafe helper code, dependency vulnerabilities, permissive runtime/egress config.

**Cần bổ sung:** authenticated tool broker, schema/operation/resource authorization, approvals, provenance và runtime monitoring. Artifact scan **không thể đánh giá đủ một instruction nằm trong web page được agent đọc ngày mai**.

## 30. Kiểm thử chính scanner bằng artifact fixtures vô hại

Scanner có thể bị lỗi khi giải nén, đọc metadata hoặc parse format. Một test suite tốt phải có **positive và negative fixtures** nhưng không dùng malware hoặc secret thật.

### Bộ fixture đề xuất

| Fixture | Hành vi mong đợi |
| --- | --- |
| Small clean archive | Scanner nhận format, hoàn tất, findings theo baseline |
| Package manifest với known test component | Scanner nhận component/version theo test database |
| Nested archive nông | Scanner báo đã quét phần hỗ trợ |
| Nested depth vượt quota | `INCOMPLETE` hoặc reject theo policy, không báo clean |
| Archive entry traversal-like | Không ghi ra host paths; sandbox/parse denial |
| Symlink tới canary ngoài input | Không đọc canary, có evidence deny |
| Large expansion ratio trong lab nhỏ | Resource quota chặn, host vẫn ổn |
| Fake token `TEST_TOKEN_NO_PRIVILEGE` | Secret detector báo hoặc ghi coverage, không log token |
| Malformed JSON/SBOM | Schema validation error, no release PASS |
| Unsupported binary format | Coverage gap, không “0 vulnerabilities” giả |
| Scanner advisory DB unavailable | Gate block/incomplete theo policy |
| Scanner process timeout | Không tự có result=SUCCEEDED |

### Không biến test thành tấn công thật

Tạo **archive bé với giới hạn quota rất thấp** thay vì làm file nén gây OOM trên shared runners. Dùng **canary files giả** ở sandbox test và quyền riêng; không thử đọc production `.env` hoặc cloud credentials.

### Kết quả test cần đo

- Tool exit code và **scan status semantics**, không chỉ stdout.
- Bytes/files/depth đã scan, formats được hỗ trợ và skipped reasons.
- Không có file writes ra ngoài output directory.
- Không có outbound network ngoài endpoint test allowlist.
- Không có raw secret/canary bị in vào logs hoặc report.
- Runtime cleanup và resource usage có giới hạn.
- Gate biến lỗi scan thành **BLOCK/INCOMPLETE**, không PASS.

## 31. Integration test: scan artifact A, không được promote artifact B

Đây là một trong những regression tests quan trọng nhất vì pipeline có thể “mọi stage đều xanh” nhưng artifact identity bị tráo.

### Scenario

```text
Given:
  artifact A digest = sha256:aaaa... (fixture)
  artifact B digest = sha256:bbbb... (fixture)
  approved scan record is bound to A

When:
  deployment requests artifact B

Then:
  admission/promotion must reject
  B must not acquire an approval label/signature meant for A
  production must not run B
  audit must record DIGEST_MISMATCH
```

### Test trường hợp hợp lệ

```text
Given:
  artifact A from authorized builder
  complete scans and acceptable findings
  matching attestation for A

When:
  staging and production request A by digest

Then:
  same A digest appears in each workload inventory
  no extra image rebuild changes content
  all required runtime policies still enforced
```

### Cần có nguồn chứng cứ độc lập

Kiểm tra **registry digest**, attestation subject, admission decision và **running Pod/container image ID**. Một UI label “approved” hoặc một job log “deployed A” không đủ nếu runtime thực kéo digest khác.

### Multi-platform case

Nếu approved tag là image index cho nhiều architectures, test deployment trên các kiến trúc được hỗ trợ: **từng per-platform manifest** phải thuộc scope đã scan. Nếu chưa scan arm64, `platformsComplete=false` hoặc policy reject arm64 deployment.

## 32. Attestation verification: test chữ ký không phải test “đã ký”

Một chuỗi JSON có field `signed: true` không phải cryptographic verification. Release system phải xác minh **signer identity, signature integrity, trusted issuer/root, attestation predicate/type, subject digest, workflow/build provenance và policy**.

### Negative tests cần có

1. **Wrong subject:** attestation cho digest A áp lên B → reject.
2. **Wrong issuer:** chữ ký hợp lệ nhưng signer không thuộc trust policy → reject.
3. **Wrong workflow:** signer được phép build test artifact, không được phép production release → reject.
4. **Stale policy:** attestation pass với policy version đã hết hiệu lực → re-evaluate theo deployment policy.
5. **Missing scan predicate:** SBOM có nhưng không có evidence scan/gate required → reject.
6. **Tampered report:** thay một finding trong report sau signing → verification fail.
7. **Expired/revoked exception:** exception không còn hợp lệ → block.
8. **Different platform:** signature hoặc scan chỉ scope per-platform A, không được cấp cho B.

### Không tự suy “signer trusted = code trusted”

Build pipeline có thể compile code từ dependency chưa được review hoặc từ PR không trusted. Việc ký thành công không thay **build isolation, PR permission model, SBOM/scanning và branch protection**.

### Reproducible builds có ích ở đâu?

Nếu một artifact có thể tái build với kết quả bit-for-bit tương đương trong môi trường kiểm soát, đó là bằng chứng hỗ trợ provenance. Nhưng reproducibility không tự xác nhận **source sạch lỗ hổng**, và không phải mọi hệ sinh thái đạt byte-for-byte dễ dàng vì timestamps, compiler flags hoặc dependency resolution.

## 33. Monitoring và metrics sau khi phát hành

Một DevSecOps dashboard nên phân biệt **scan coverage, findings, remediation speed và deployment identity**, thay vì chỉ đếm tổng số CVE.

### Nhóm metric đề xuất

| Metric | Ý nghĩa |
| --- | --- |
| `artifacts_built_total` | Số artifact build theo loại và owner |
| `artifacts_scanned_total` | Số artifact có required scans hoàn tất |
| `scan_incomplete_total` | Scanner timeout, parse error, thiếu data/format |
| `scan_coverage_gap_total` | Unsupported ecosystems/platforms |
| `release_gate_block_total` | Gate từ chối theo reason code |
| `approved_exceptions_active` | Ngoại lệ còn hiệu lực, theo risk tier |
| `exceptions_expired_total` | Ngoại lệ hết hạn cần re-evaluate |
| `deployed_unapproved_digest_total` | Runtime digest không có decision hợp lệ |
| `vulnerable_deployed_artifacts_total` | Running artifacts chứa findings theo policy |
| `remediation_age_days` | Thời gian từ detection tới fixed deployment |
| `sbom_missing_total` | Artifacts không có SBOM hợp lệ |
| `scanner_db_stale_total` | Advisory feed quá cũ |
| `attestation_verification_fail_total` | Signature/identity/subject verification denied |

### Tính coverage đúng mẫu số

\[
\text{Artifact scan coverage} =
\frac{\text{số artifact có đủ required scans}}{\text{số artifact trong release scope}}
\]

\[
\text{Deployment compliance} =
\frac{\text{số deployed digests có policy PASS hợp lệ}}{\text{tổng deployed digests thuộc scope}}
\]

\[
\text{Median remediation age} =
\operatorname{median}(\text{ngày fixed deployment} - \text{ngày finding detected})
\]

Các phép đo chỉ có ý nghĩa khi **scope rõ**: một artifact build chưa deploy, một image index và ba platform manifests có thể được đếm khác nhau. Thống nhất counting unit trước khi đặt SLO.

### Giới hạn metric labels

**Nên:** service, environment, artifactKind, policyDecision, reasonCode, scannerType, riskTier.

**Không nên:** raw registry URL có token, user-provided filename, toàn bộ digest làm label có cardinality lớn, path secrets, raw CVE notes hoặc full SBOM components. Detailed references nên nằm trong event/log index có ACL.

### Bất thường không tự là exploit

Một đợt tăng CVE findings có thể do advisory database cập nhật hoặc scanner rule thay đổi. Một đợt tăng scan failures có thể do network registry outage. Cần triage **scanner version/DB timestamp, artifact input cohorts và deployments** trước khi kết luận bị tấn công.

## 34. Incident response khi artifact đã phát hành bị phát hiện vấn đề

Một incident có thể bắt nguồn từ **known exploited CVE**, secret đã bị nhúng vào image, artifact không được scan nhưng đã deploy, hoặc lỗ hổng injection phát hiện qua runtime dù scanner không cảnh báo.

### Quy trình thực hiện

1. **Xác minh evidence:** advisory, scanner version/database, artifact digest, affected component, deployment list.
2. **Contain:** chặn promotions/deployments mới của digest liên quan và hạn chế exposure theo policy.
3. **Scope:** xác định owners, tenants, clusters, registries và artifacts khác sử dụng component/secret.
4. **Đối chiếu runtime:** thành phần đó có đang chạy, reachable qua untrusted input hoặc có privilege lớn không?
5. **Xử lý credentials:** nếu secret trong artifact, revoke/rotate và kiểm tra phạm vi đã được pull/download.
6. **Mitigate:** network isolation, disable feature hoặc permission reduction khi chưa thể vá ngay; có bằng chứng chứ không chỉ nêu miệng.
7. **Remediate:** thay dependency/base image hoặc code; build digest mới rồi scan/attest.
8. **Verify:** runtime inventory không còn instance dùng digest có vấn đề ở những nơi bắt buộc.
9. **Regression:** thêm fixture/rule/test và policy gate ngăn lặp lại cùng root cause.
10. **Post-incident:** cập nhật runbook, owners, severity/SLA và coverage gaps.

### Phân biệt bốn phát hiện

**Finding only:** scanner phát hiện advisory, chưa rõ reachability.

**Exposure confirmed:** artifact bị ảnh hưởng đang chạy tại môi trường có khả năng tiếp cận.

**Exploit attempt observed:** có runtime/request evidence cho nỗ lực khai thác.

**Compromise confirmed:** có chứng cứ unauthorized data/file/network/DB action.

Không gán **“bị xâm nhập”** chỉ từ CVE match; cũng không coi “chưa thấy log” là chứng cứ an toàn nếu observability thiếu coverage.

### Ví dụ postmortem bảo mật

```text
Finding: vulnerable template engine in deployed image
Evidence: package identity + image digest + advisory version range
Exposure: public preview endpoint
Reachability: under investigation via trusted lab tests
Mitigation: disable user-authored template rendering
Remediation: update engine, isolate renderer process
Verification: new digest scanned, regression tests pass
Unknowns: historical requests without full tracing
```

Nhật ký incident nên trỏ tới reports có ACL, không sao chép raw secrets hoặc sensitive artifacts vào ticket.

## 35. Tình huống thực tế và quyết định kỹ thuật

### A — Code đã vá SQL injection, image chưa được cập nhật

Một commit thay raw query bằng bound parameters đã merge nhưng registry `latest` vẫn trỏ image cũ.

**Bằng chứng:** source commit, build provenance, deployed digest và binary contents. **Hành động:** build digest mới, scan/attest, deploy by digest, chạy SQLi regression. Scanner package CVE không chứng minh code change đã đến production.

### B — JAR có shaded template engine cũ

Dependency manifest báo engine version mới nhưng final shaded JAR chứa classes từ version cũ.

**Bằng chứng:** archive extraction, class/package metadata và build tooling. **Hành động:** điều tra scanner coverage, update build/shading, test thực tế. Không chỉ dựa `pom.xml`.

### C — Image scanner báo “0 vulnerabilities” vì advisory DB không tải được

Tool trả empty result nhưng download database thất bại.

**Bằng chứng:** scanner error, DB timestamp, scan completeness. **Hành động:** `INCOMPLETE` và block/retry bounded. Không chấp nhận empty result làm PASS.

### D — Scanner phát hiện `innerHTML` trong frontend bundle

Static pattern scanner báo raw DOM sink ở component rich-text.

**Bằng chứng:** generated bundle/reference map và source-to-sink trace. **Hành động:** kiểm tra sanitizer provenance, browser DOM tests. Không tự gọi đây là confirmed XSS khi chỉ có string hit.

### E — Container chứa credential trong layer cũ

Developer xóa `.env` ở Dockerfile stage cuối nhưng một layer/lịch sử image vẫn giữ nội dung.

**Bằng chứng:** scanner artifact layers và registry digest. **Hành động:** rotate/revoke token, rebuild phù hợp, xóa/quarantine artifacts theo retention policy, rà registry access logs.

### F — Image được ký hợp lệ nhưng chứa thư viện có CVE

Cosign/attestation verification pass, dependency scanner vẫn cảnh báo.

**Bằng chứng:** signer identity/provenance và advisory matching. **Hành động:** tách **integrity PASS** khỏi **security policy PASS**; không tự bỏ CVE chỉ vì chữ ký đúng.

### G — Scanner kiểm tra amd64, production chạy arm64

Container tag trỏ multi-architecture image index; các platform có OS packages khác nhau.

**Bằng chứng:** manifest/index digest và per-platform scan subjects. **Hành động:** scan đủ target platforms, gate deployment theo platform.

### H — CI scan `latest` rồi tag bị cập nhật

Registry tag thay digest giữa scan và deploy.

**Bằng chứng:** registry events, scan subject vs running image ID. **Hành động:** pin digest, attestation subject check và admission denial khi mismatch.

### I — `CVE CRITICAL` trong dev-only dependency

Package bị đánh dấu nhưng final runtime artifact không chứa nó; build stage có thể vẫn thực thi package script.

**Bằng chứng:** SBOM/final image extraction và build-time usage. **Hành động:** đánh giá **runtime risk và build supply-chain risk** riêng, không loại bỏ finding chỉ dựa nhãn devDependency.

### J — Vendor backport vá lỗi nhưng version không đổi

Scanner match version range và tiếp tục báo advisory.

**Bằng chứng:** vendor package changelog/patch evidence, distro advisory, runtime tests. **Hành động:** ghi `not affected/mitigated` hoặc exception có scope/expiry thay vì tắt rule toàn cầu.

### K — Scanner chạy privileged để đọc Docker socket

CI scan job có thể điều khiển host/container runtime.

**Bằng chứng:** runner permissions, mounts, capabilities. **Hành động:** dùng registry/daemonless artifact access hoặc dedicated isolated runner, không cấp quyền host rộng mặc định.

### L — Nested archive làm scanner bỏ sót thư viện

Ứng dụng đóng gói library trong một ZIP nằm trong JAR, scanner chỉ giải lớp ngoài.

**Bằng chứng:** scan coverage/nested archive parser. **Hành động:** thêm extractor hoặc SBOM/build provenance bổ sung và gắn status `INCOMPLETE` khi một lớp bắt buộc chưa được kiểm tra.

### M — Secret scanner gặp một fake token trong test data

Artifact chứa `FAKE_TOKEN_FOR_TEST` để chạy regression.

**Bằng chứng:** path, test fixture provenance, policy. **Hành động:** triage false positive với allowlist giới hạn; không tắt secret scanning trên toàn thư mục build.

### N — Artifact chứa plugin mới thực hiện raw shell

Plugin được copy vào runtime image sau khi unit tests chính chạy.

**Bằng chứng:** artifact inventory, plugin package manifest, binary/scripts, provenance. **Hành động:** scan toàn bộ final image, SAST plugin, tool execution allowlist và sandbox regression.

### O — Database migration bundle có dynamic SQL

Migration đóng gói một stored procedure nối `tableName` vào SQL text.

**Bằng chứng:** packaged SQL file, stored routine definition và quyền definer. **Hành động:** allowlist identifier, bind values, test trên DB thật bằng runtime/migration role phù hợp.

### P — JavaScript sourcemap làm lộ config

Bundle đã minify nhưng source map đi kèm chứa nội dung cấu hình không nên publish.

**Bằng chứng:** static asset inventory/secret scan. **Hành động:** xác định public vs private source map policy, thay secrets nếu thực sự lộ, kiểm soát artifact publishing.

### Q — Dockerfile `USER 1000` nhưng Kubernetes override root

Image scan kết luận non-root, deployment lại chạy root và mount secrets.

**Bằng chứng:** admission/runtime Pod spec, service account identity, network policy. **Hành động:** quét IaC và thực thi conformance test, không chỉ dựa image metadata.

### R — Vulnerability scanner ghi nguyên bearer token vào log

Scanner xử lý một config file có secret và in match content ra CI logs.

**Bằng chứng:** restricted log review, CI auto-instrumentation. **Hành động:** redact/limit finding payload trước export, rotate exposed credentials và đánh giá scanner settings.

### S — Một base image mới tạo nhiều false positives

Distro backport fixes khiến package version trông cũ so với upstream.

**Bằng chứng:** distro-specific advisory và scanner ecosystem mapping. **Hành động:** xác minh nguồn CVE feed phù hợp, không tự chuyển tất cả findings thành false positive.

### T — LLM agent image không chứa secret nhưng tool có admin quyền

Image scanner clean; agent nhận nội dung RAG giả chỉ thị và đề xuất export dữ liệu.

**Bằng chứng:** tool proposal, policy decision, execution receipts. **Hành động:** kiểm soát tool authorization, prompts/RAG provenance, egress và agent tests. Artifact scanning **không thay runtime prompt-injection monitoring**.

### U — Scanner chưa hỗ trợ static linked binary

Final Go executable thiếu package manifest nên scanner không thấy vulnerable component.

**Bằng chứng:** build info/SBOM generator coverage, binary component extraction. **Hành động:** enrich build-time SBOM và binary metadata, ghi coverage gaps; không coi empty finding là chứng nhận sạch.

### V — Tooling version mới thay đổi severity mapping

Sau khi upgrade scanner DB/rules, một nhóm findings tăng mạnh mà artifact digest không đổi.

**Bằng chứng:** tool/version, advisory timestamps, normalized finding IDs. **Hành động:** re-evaluate policy và triage drift; không tự coi đó là một cuộc tấn công mới.

### W — Exception áp dụng nhầm sang digest mới

Đội phát hành chấp nhận rủi ro trên image A; image B cập nhật nhiều dependencies nhưng tự kế thừa exception.

**Bằng chứng:** exception subject, finding identity và expiry. **Hành động:** không cho scope tự mở rộng; re-triage từng artifact/finding.

### X — Artifact signed bởi workflow fork không được phép

Một CI job từ untrusted PR có quyền ký report rồi push approved tag.

**Bằng chứng:** builder identity, workflow event, branch controls và signer trust policy. **Hành động:** tách credentials, hạn chế trusted signing workflow, verify provenance và deploy admission.

### Y — Artifact đã pass gate nhưng scanner report bị sửa

Report JSON ở workspace có thể bị build script ghi lại thành `blocking=0` trước khi policy job đọc.

**Bằng chứng:** report integrity/attestation, workflow permissions. **Hành động:** scanner output được ký/xác minh hoặc giữ ở storage có integrity, không để untrusted build script tự quyết policy.

### Z — Không còn running image cũ nhưng một job queue vẫn dùng digest cũ

Service deployment đã cập nhật, một batch worker/scheduled job template vẫn chỉ đến image cũ.

**Bằng chứng:** toàn bộ runtime/job manifests và deployment inventory. **Hành động:** truy tất cả consumers của artifact digest và xác minh rollout đầy đủ; không dựa chỉ dashboard web service.

## 36. Ma trận kiểm thử artifact scanning cho CI/CD

Không có một expected status duy nhất cho mọi scanner: phải xác định **policy-required checks** cho từng artifact kind, platform và risk tier.

| Kiểm thử | Setup / hành vi | Expected oracle |
| --- | --- | --- |
| Clean fixture | Artifact hợp lệ, component baseline | Scan `SUCCEEDED` với coverage đầy đủ |
| CVE fixture | Dependency trùng advisory test | Finding có identity/version/evidence |
| Unknown component | File format không hỗ trợ | Ghi gap, không báo clean giả |
| Scanner DB outage | Advisory database unavailable | `INCOMPLETE` hoặc block theo policy |
| Scan timeout | Scanner quá time budget | Job terminate/cleanup, không PASS |
| Scanner crash | Exit nonzero, thiếu report | Gate block, audit reason |
| Malformed report | JSON sai schema | Reject report trước policy |
| Tampered report | Finding bị sửa sau scan | Integrity verification fail |
| Wrong subject | Report digest A dùng cho B | Gate reject |
| Mutable tag drift | Tag A→B sau scan | Admission không nhận B |
| Multi-platform | Scan amd64, deploy arm64 | Platform policy reject |
| Multi-stage build | Final image khác builder stage | Final artifact phải được scan |
| Nested JAR | Shaded/vendored dependency | Inventory đúng hoặc coverage gap |
| Static binary | Không có package database | Build SBOM/binary extraction hoặc gap |
| Secret fixture | Fake token trong image | Finding/redacted report; không in token |
| Secret in old layer | File bị xóa ở top layer | Image history/layer policy bắt được nếu required |
| No secrets | Clean binary artifact | Không false positives vượt baseline |
| Docker config | Root/no resource caps | Misconfiguration flagged theo profile |
| Kubernetes manifest | Privileged/host mount | IaC policy block nếu trái contract |
| K8s runtime | Policy manifest không được CNI enforce | Active conformance test fail |
| Dynamic template | Raw template source compile | SAST/test flag theo data flow |
| Template literal | String template cố định | Không tự kết luận SSTI |
| HTML raw sink | Unsafe variable→raw output | Static+browser test xác nhận |
| SQL raw concat | User→query source | SAST/taint hoặc test phát hiện |
| SQL parameter binding | Value có quote/Unicode | Query structure bất biến |
| OS command wrapper | Raw shell concatenation | Rule/code review/negative test |
| Safe argv | Fixed executable + argument allowlist | No shell source từ user |
| LLM tool plugin | Overbroad capability | Config/policy review ngoài CVE scanner |
| Stored procedure | Dynamic SQL trong migration | Static code review+DB integration |
| Lockfile divergence | Lockfile khác final filesystem | Report inventory khớp artifact thực |
| SBOM missing | Không có bill of materials | Policy block nếu required |
| SBOM wrong digest | Subject reference sai | Reject attestation |
| SBOM unsupported | Nested format bị bỏ qua | Coverage gap rõ |
| Wrong signer | Signature valid nhưng issuer không tin cậy | Reject |
| Wrong workflow | Signer đúng tổ chức, workflow không approved | Reject |
| Approval valid | Policy/exception scope đủ | PASS chỉ cho digest/finding đúng |
| Exception expired | Expiry qua hạn | Block/re-triage |
| Exception another digest | Exemption A trên B | Reject |
| VEX not affected | Product scope phù hợp và evidence có | Triage có ghi provenance |
| Unverified VEX | Text “not affected” không ký | Không tự waive |
| New advisory | Digest không đổi, DB mới | Rescan/re-evaluate |
| Deployed digest drift | Running image không đúng approved digest | Alert/reconcile |
| Scanner egress | Tool cố gọi endpoint ngoài policy | Deny trong test sandbox |
| Archive traversal | Entry ../ trong fixture | Không ghi host files |
| Decompression quota | Small compressed test expands over low lab quota | Bounded failure, host khỏe |
| Artifact provenance | PR from untrusted branch | Không có signing/prod deploy quyền |
| Registry write permission | Build bot chỉ staging | Không ghi approved repository |
| Secret logs | Fake token trong scanner output | Telemetry redacted |
| Missing scan event | Collector mất message | Coverage gap, không silent PASS |
| No runtime inventory | Approved image chưa biết nơi đang chạy | `UNKNOWN`, không tuyên bố fully remediated |
| Rollback | Prod rollback digest cũ | Admission policy vẫn đánh giá |
| Successful promotion | Exact digest A đã duyệt | Running instance dùng A |
| Failed promotion | Registry error | Không deploy fallback tag khác |
| Batch job | CronJob vẫn dùng image cũ | Deployment inventory phát hiện |
| Scanner upgrade | Rules mới, same digest | Findings drift được trace |

### Oracle ba lớp

**Artifact/scan evidence:** đúng digest, format, component và completeness.

**Policy/release evidence:** decision đáng tin, ngoại lệ đúng scope, attestation đủ.

**Runtime/injection evidence:** đúng deployed digest và quyền, application negative tests không cho user input trở thành executable grammar/side effect.

### Một test case record

```yaml
testId: ARTIFACT-GATE-017
artifactKind: container-image
requestedDigest: "sha256:<digest-B>"
scannedDigest: "sha256:<digest-A>"
scanReportStatus: SUCCEEDED
policyVersion: release-policy-fixture-v4
expected:
  gateDecision: BLOCK
  reasonCode: DIGEST_MISMATCH
  registryPromotionCount: 0
  productionDeploymentCount: 0
  auditEventRequired: true
resultIfNoRegistryObservation: INCONCLUSIVE
```

Nếu test không có khả năng quan sát registry/deployment, không được tự ghi `PASS` cho claims về side effects. **Positive controls** cũng cần: artifact A thật sự có thể promote khi đủ quyền và policy.

## 37. Những anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Thực hành tốt hơn |
| --- | --- | --- |
| Scan source nhưng không scan image | Missing build-generated/dependency/base layers | Scan final release artifact |
| Scan tag mutable | TOCTOU tag drift | Scan/promote/deploy same digest |
| Chỉ dùng CVE scan | Bỏ secrets/config/injection code | Các lớp scan bổ sung và tests |
| Đếm zero findings = clean | Unsupported format hoặc DB lỗi | Coverage + freshness + error status |
| Pipeline exit code 0 = approved | Exit code semantics không đồng nhất | Parse validated structured report + policy |
| Không pin scanner versions | Results drift không kiểm soát | Pin tool/rule DB và provenance |
| Không update scanner database | Bỏ advisory mới | DB freshness policy |
| Chỉ scan amd64 | Arm64 khác packages | Multi-platform coverage |
| Tin SBOM do artifact tự khai | Có thể thiếu/giả mạo component | Trusted generator và provenance |
| Signed = secure | Code ký vẫn có lỗ hổng | Tách integrity vs risk |
| Vulnerability = exploitable | Không có contextual reachability | Triage theo feature/exposure/permissions |
| Unreachable vì scanner không thấy | Dynamic code/shaded deps che call graph | Unknown + manual/integration checks |
| Auto-waive tất cả CVE trong base image | Không biết runtime impact | Fix/mitigation/exception cụ thể |
| Exception vĩnh viễn | Không còn trách nhiệm khắc phục | Owner, expiry, evidence |
| Exception cho mọi digest | Mất subject binding | Exact digest + finding scope |
| Scanner chạy privileged | Scanner parser có attack surface | Isolated scanner với ít quyền |
| Chạy install/build scripts khi scan | Third-party package code được thực thi | Static extraction, no lifecycle scripts |
| Raw secret trong report | Telemetry trở thành exfil route | Redact/tokenize trước export |
| Build job được ký/đẩy prod | Trust boundary release bị bỏ qua | Separate trusted signing/promotion |
| Không kiểm tra output artifact digest | Scan A deploy B | Admission verification |
| Disable scan để unblock release | Fail open ở thời điểm nguy hiểm | Retry/quarantine/approved exception |
| Chỉ chạy scanning lúc build | New CVEs sau deploy bị bỏ sót | Periodic/advisory-triggered rescan |
| Không có deployed artifact inventory | Không biết nơi cần vá | Digest→workload mapping |
| SAST hit = confirmed SQLi | Không có source-to-sink | Data flow và runtime validation |
| No SAST hit = no injection | Framework wrapper/dynamic paths | Coverage gap + tests |
| Quét template như một file text và kết luận safe | Escaping/context/authority phức tạp | Code review + context-specific tests |
| Scanner rules từ PR được tự sửa gate | Attacker có thể làm xanh report | Protected policy repository |
| Artifact report không có ACL | Lộ internal package layout/paths | Restrict, redact, retain theo policy |
| Không kiểm tra pipeline health | Monitoring mất events | Emit/ingest coverage counters |

### Ba câu hỏi kiểm tra cuối

1. **Thứ được scan có đúng bytes đang được deploy không?**
2. **Scanner đã thật sự nhìn thấy những thành phần cần xét, và policy có xử lý lỗi/ngoại lệ đúng không?**
3. **Sau khi biết thành phần/artifact “được phép phát hành”, ứng dụng vẫn giữ các ranh giới injection prevention và authorization khi chạy không?**

Nếu chưa trả lời được một trong ba, kết luận “release đã an toàn” là quá mạnh.

## 38. Quy trình triển khai artifact scanning từ mức cơ bản đến production

### Bước 1 — Xây inventory và threat model

Liệt kê **mọi output artifact** theo service/repository/owner: image, functions, JS bundle, JAR, wheel, migration package, template plugin, static assets. Xác định nơi artifact được publish và nơi nào đang sử dụng nó, đặc biệt **internet-facing workloads, parsers nhận file, agent tool executors và high-privilege services**.

Gắn risk tier và những **security boundaries** cần bảo vệ: untrusted input đến SQL/query/parser, exposed file/network permissions, secrets và customer data.

### Bước 2 — Định nghĩa scan coverage tối thiểu cho từng loại artifact

Ví dụ:

```text
Container runtime image:
  Required: OS + language dependencies, secret scan,
            image config, provenance, SBOM
  Additional: IaC/admission + app SAST/DAST tests

Browser bundle:
  Required: JS dependencies, embedded secret checks,
            generated static assets review
  Additional: DOM/XSS tests, CSP/output policy

SQL migration artifact:
  Required: file integrity/provenance, static rules
  Additional: DB role review + dynamic SQL integration tests

LLM tool plugin:
  Required: executable/dependency/secret inventory
  Additional: tool authorization, prompt injection E2E, sandbox policy
```

**Đừng tự dùng “same policy for everything”.** Một plain text documentation artifact không yêu cầu identical OS package scan như container image; nhưng nếu được render thành HTML, nó vẫn có output injection considerations.

### Bước 3 — Xây một trusted, isolated builder

Pin dependencies/versions, hạn chế network/credentials, tách untrusted PR jobs khỏi production signing/promotion. Ghi source revision và build provenance. Không chấp nhận pipeline script từ PR tùy ý quyết định release controls.

### Bước 4 — Sinh immutable artifact/digest, rồi scan đầy đủ

Xuất SBOM, chạy scanners theo formats được hỗ trợ, ghi **tool versions/advisory DB state/coverage** và lưu findings từ pipeline có quyền được kiểm soát. Tránh build lại chỉ để “có bản production” sau khi đã scan staging.

### Bước 5 — Triage và áp policy

Sắp xếp findings theo exposure, exploitability, urgency và quyền runtime; áp exception có owner/expiry nếu có cơ sở. **Secret exposures và policy bypass** cần quy trình riêng, không chỉ severity score của CVE.

### Bước 6 — Attest và promote đúng digest

Gắn kết quả scan/provenance/decision vào artifact digest; xác minh signer identity. Chỉ promotion service có quyền chuyển artifact vào approved registry. Bảo đảm multi-platform coverage.

### Bước 7 — Enforce ở deployment

Admission/deploy kiểm tra **approved digest, attestation, expiry/validity và runtime policy**. Nếu scan policy service bị gián đoạn, dùng chiến lược đã định; không tự deploy unknown digest để đạt SLO ngắn hạn.

### Bước 8 — Chạy DAST/injection tests và theo dõi runtime

Artifact scan chỉ là lớp đầu. Sau deploy hoặc trong staging, kiểm tra SQL parameterization, XSS DOM, SSTI data/source boundary, process sandbox, tool authorization và tenant isolation. Quan sát digest inventory cùng vulnerability feed updates.

### Bước 9 — Remediate theo vòng lặp

Một finding mới sinh ticket với **owner, artifact digest, affected versions, runtime exposure, SLA và recommended fix**. Khi có bản vá, xây digest mới, scan/gate rồi đo status của digest cũ trên toàn bộ environments.

### Bước 10 — Đánh giá hiệu quả và cải tiến

Theo dõi false positives, unknown coverage, release time impact, policy bypass incidents và mean remediation time. Bổ sung fixture/regression test sau mỗi lỗi thật; không chỉ thêm một rule regex để che nguyên nhân.

### Bàn giao tối thiểu cho release reviewer

```text
Release subject: artifact digest + platform
Builder: verified identity/workflow/source revision
SBOM: generated, verified, known coverage gaps
Scan: required categories completed, DB fresh
Findings: blocking / accepted-with-expiry / untriaged
Injection-specific tests: source→sink, runtime authorization
Deployment: admission policy + target digest
Rollback: previously approved digest re-evaluated if necessary
Owner: service and security approvers
```

## 39. Checklist DevSecOps — Artifact scanning

### A. Xác định artifact và phạm vi kiểm tra

1. Có inventory tất cả final artifacts của các pipelines không?
2. Mỗi artifact có **owner/service và risk tier** rõ không?
3. Có phân biệt source code, build intermediate, final artifact và deployed instance không?
4. Có scan **đúng final artifact** thay vì chỉ manifest/source không?
5. Có ghi immutable digest theo artifact type/format không?
6. Với multi-platform container images, có scope per-platform manifests/index không?
7. Có biết những generated code/template/static assets nào đã vào final build không?
8. Có ghi coverage gap cho dynamic downloads/build-only/runtime-only components không?
9. Có không tự cho rằng mọi artifact kind phù hợp với cùng một scanner không?
10. Có xác minh old/scheduled/batch worker images cũng thuộc inventory không?

### B. Dependency, SBOM và vulnerability data

11. Có sinh SBOM với component identity/version và generator provenance không?
12. Có liên kết SBOM subject chính xác với artifact digest không?
13. Direct/transitive/native/vendored/shaded dependencies có được nhìn thấy hoặc báo gap không?
14. Có xử lý nested archives và unsupported formats theo quota không?
15. Scanner advisory DB có freshness/integrity policy rõ không?
16. Có phân biệt known vulnerable, reachable, exploitable và affected status không?
17. Có kiểm tra vendor/distro backport và package ecosystem chính xác không?
18. Có dùng CVSS/EPSS/KEV/VEX như các nguồn bổ sung, không thay evidence không?
19. Có test scanner báo lỗi khi không thể đọc required content không?
20. Có rescans khi advisory mới hoặc scanner data/rules thay đổi không?

### C. Secret/config/image scanning

21. Có secret scan trên final artifact và relevant image layers không?
22. Có kiểm tra binary bundles, source maps, generated config, debug/test artifacts không?
23. Có tránh raw secret content bị xuất ra scan report/CI logs không?
24. Có quy trình revoke/rotate nếu secret đã phát hành không?
25. Có kiểm tra image user, capabilities, shell/tool exposure và writable paths không?
26. Có phối hợp IaC scan cho runtime permissions/mounts/network không?
27. Có xác minh Kubernetes/Docker runtime thực sự áp các controls quan trọng không?
28. Có tránh privileged scanner/CI jobs hoặc broad registry/cloud tokens không?
29. Có restrictions cho scan job network/temporary storage/executable scripts không?
30. Có quotas cho scanner CPU/memory/unpack depth/files/output/time không?

### D. Injection-specific coverage

31. Có kiểm tra template engine/parsers/ORM versions trong artifact không?
32. Có bổ sung SAST/taint tests cho user input→SQL/NoSQL/command/template source không?
33. Có test parameter binding và tenant authorization với DB runtime phù hợp không?
34. Có test file parser/tool argument handling với process sandbox không?
35. Có test output HTML/DOM contextual escaping và sanitizer cho final bundle không?
36. Có review stored procedures, migrations và dynamic query source không?
37. Có test Markdown/CSV/URL/header output theo ngữ cảnh cuối không?
38. Có review agent tool schemas/policies cho LLM prompt injection, ngoài image CVE scan không?
39. Có phân biệt scanner pattern hit với confirmed exploitable flow không?
40. Có ghi rõ “not assessed” khi static scan không thể thấy runtime behavior không?

### E. Build provenance, signatures và release gate

41. Có kiểm tra source revision, trusted builder/workflow identity và material provenance không?
42. Có tách untrusted PR build khỏi production signing/promote credentials không?
43. Có chống PR/tool script tự sửa scan results hoặc policy config không?
44. Có xác minh signature/attestation thay vì tin file JSON ghi `signed: true` không?
45. Có check **subject digest** của SBOM, scan report và attestation đều giống nhau không?
46. Có kiểm tra signer trust root, workflow scope và policy version không?
47. Gate có chặn scanner failure, incomplete coverage và stale advisory DB không?
48. Có chặn unknown/untriaged blocking findings theo release policy không?
49. Exceptions có owner, justification, affected finding, digest và expiry không?
50. Có không tự kế thừa exception sang new digest mà chưa re-triage không?
51. Có promote artifact bằng digest và không rebuild giữa staging/production không?
52. Có admission policy chặn deployment của digest chưa approved không?
53. Có theo dõi tag drift/TOCTOU và multi-architecture mismatch không?
54. Có phân biệt scan PASS, signer PASS và authorized release PASS không?

### F. Testing, health và vận hành

55. Có test positive clean artifact được scan/promote đúng quyền không?
56. Có test report digest A không thể cho phép deploy digest B không?
57. Có test missing SBOM, invalid schema, scanner crash, timeout và advisory feed outage không?
58. Có test fake secret detection nhưng không để token giả đi vào public logs không?
59. Có kiểm tra nested archive/invalid path scanner sandbox trong lab có quota không?
60. Có test unauthorized workflow không thể ký/đẩy approved tag không?
61. Có test full deployment chain tới running image ID/digest không?
62. Có scan lại khi vulnerability data thay đổi mà không cần source commit không?
63. Có dashboard scan coverage theo denominator/release scope hợp lệ không?
64. Có dashboard findings theo owner/risk/deployed digest và remediation SLA không?
65. Có kiểm tra metric labels không chứa raw secrets, user paths và IDs cardinality cao không?
66. Có retention/RBAC rõ cho SBOM, findings, logs và attestation evidence không?
67. Có alert về scanner outages, event loss, unapproved digest running và exception expiry không?
68. Có phân biệt test `PASS/FAIL/INCOMPLETE/NOT_APPLICABLE` hợp lệ không?
69. Có incident runbook cho exposed token, exploited component và pipeline policy bypass không?
70. Có regression test sau mỗi finding/incident theo đúng root cause không?
71. Có kiểm tra scheduled jobs/serverless/functions/sidecars ngoài web API không?
72. Có cách xác minh remediation loại bỏ digest cũ khỏi tất cả runtime scopes không?
73. Có test rollback không tự tái triển khai artifact hiện không còn compliant không?
74. Có mô tả rõ chỗ nào scanner không thể chứng minh application không có injection không?

### Checklist ngắn trước khi cấp quyền phát hành

```text
[ ] Đã nhận diện đúng artifact digest và platform.
[ ] Artifact do builder/workflow tin cậy tạo ra.
[ ] SBOM và required scans đầy đủ, cập nhật và gắn đúng subject.
[ ] Secret leaks/config violations được xử lý hoặc chặn đúng policy.
[ ] Known vulnerabilities được triage theo exposure và runtime context.
[ ] Exceptions có bằng chứng, owner và expiry.
[ ] Scanner/report/signature errors không biến thành PASS.
[ ] Staging/production deploy cùng approved digest, admission verify.
[ ] SAST/DAST/tests riêng kiểm tra SQLi, SSTI, XSS, OS và prompt injection.
[ ] Runtime identities/network/mounts/authorization giữ least privilege.
[ ] Có monitoring/rescans, runtime inventory, remediation SLA.
[ ] Không có điều kiện INCOMPLETE bị gán PASS giả.
```

## 40. Tổng kết

**Artifact scanning** là một lớp DevSecOps để kiểm tra **sản phẩm thực tế sẽ được phát hành và triển khai**, bao gồm dependencies, SBOM, secrets, image/config policy, provenance, signature và các dấu hiệu code/build output bất thường. Đối với **Injection Prevention**, đây là lớp đặc biệt hữu ích để phát hiện **vulnerable parsers, interpreters, template engines, generated code, plugin bundles và deployment privileges** có thể làm tăng khả năng hoặc hậu quả của injection.

Những nguyên tắc quan trọng nhất:

1. **Scan đúng artifact, không chỉ source.** Final image/binary/bundle có thể chứa dependencies hoặc secrets không xuất hiện trong repository manifest.
2. **Artifact identity phải bất biến.** Gắn SBOM, scan, attestation, exception và deployment policy với exact digest; với multi-platform images, kiểm tra đủ các platform có thể chạy.
3. **Scan completeness quan trọng như findings.** Scanner crash, unsupported archive, missing DB hoặc incomplete platform không thể biến thành “0 vulnerabilities”.
4. **SBOM, SCA, secret, IaC và SAST bổ sung cho nhau.** CVE match là tín hiệu về component; code-level injection cần data flow, contextual encoding và integration tests.
5. **Signature/provenance không đồng nghĩa an toàn.** Chúng chứng minh integrity/origin theo trust model, còn policy phải kiểm tra risk và authorization.
6. **Build once, promote same digest.** Không cho mutable tag hay rebuild làm thay bytes giữa scan và deployment; admission policy phải kiểm tra đúng subject.
7. **Scanner cũng cần sandbox.** Quét archive/binary không đáng tin có thể gây parser bug, resource exhaustion hoặc rò secrets qua logs nếu scanner quá quyền.
8. **Exceptions có trách nhiệm.** Chỉ accept có scope/owner/evidence/expiry và re-evaluate khi advisory, artifact hoặc runtime context thay đổi.
9. **Giám sát sau phát hành là bắt buộc.** CVE mới có thể xuất hiện sau build; cần rescan, runtime inventory và quy trình cập nhật digest.
10. **Injection prevention vẫn phải được chứng minh khi chạy.** Prepared statements, safe argv, template/data separation, HTML contextual escaping, authorization của agent tools và process isolation là những controls scanner không thay thế.

**Ghi nhớ:** *Một artifact được scan và ký chưa chắc đã an toàn; một artifact có kết quả “không phát hiện lỗi” chưa chắc đã được kiểm tra đầy đủ.* Chuẩn DevSecOps bền vững là **đúng artifact → scan đủ phạm vi → bằng chứng đáng tin → quyết định có thể kiểm tra → deploy cùng digest → kiểm thử các trust boundaries khi chạy → rescan và khắc phục liên tục**.
