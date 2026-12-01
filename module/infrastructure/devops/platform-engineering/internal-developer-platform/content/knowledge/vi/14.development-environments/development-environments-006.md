# Cô lập dữ liệu, mạng và mã chưa tin cậy trong môi trường phát triển

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xây dựng **threat model** cho môi trường lập trình local, Dev Container, remote workspace và CI; chỉ ra các tài sản, điểm vào và **ranh giới tin cậy** cần bảo vệ.
2. Phân biệt ba trục **cô lập dữ liệu**, **cô lập mạng** và **cô lập thực thi mã**; hiểu vì sao một biện pháp ở trục này không tự giải quyết hai trục còn lại.
3. Chọn phương án thích hợp cho mã nguồn, package, pull request, script và IDE extension chưa được tin cậy; phân biệt container, VM và các sandbox có mức cô lập khác nhau.
4. Thiết kế môi trường dev có **quyền tối thiểu, tài khoản/workload identity riêng, egress/ingress giới hạn, dữ liệu thử nghiệm được phép, secrets ngắn hạn và quy tắc cleanup**.
5. Đọc, giải thích và điều chỉnh các ví dụ **Docker Compose, Dev Container, Kubernetes Pod SecurityContext và NetworkPolicy** mà không coi những đoạn cấu hình đơn lẻ là bảo đảm an ninh hoàn chỉnh.
6. Kiểm chứng các chính sách tại **service catalog, template, self-service API, workspace provisioning, CI/CD và runtime**, đồng thời thiết kế runbook xử lý vi phạm và phương pháp đo Developer Experience.

## 1. Bối cảnh: phát triển nhanh không đồng nghĩa chạy mọi thứ trong một vùng tin cậy

Một lập trình viên mở repository `checkout-api` để sửa lỗi tính giá. Họ chạy `pnpm install`, mở một Dev Container, thực thi test và kết nối PostgreSQL sandbox. Một package mới có script `postinstall`, một pull request từ bên ngoài thay đổi cấu hình build, còn một plugin editor yêu cầu đọc file trong workspace. Cùng lúc, máy hoặc remote workspace của developer đang có quyền tải gói từ registry nội bộ, đăng nhập Git và truy cập một vài dịch vụ development.

Nếu mọi process có chung quyền và network, mã chưa được review có thể:

- Đọc token hoặc secret của user/workspace, kể cả trong file cấu hình, biến môi trường hoặc socket có quyền quá rộng.
- Gửi source, tài liệu hoặc dữ liệu thử nghiệm nhạy cảm ra endpoint ngoài tổ chức.
- Quét địa chỉ trong mạng nội bộ, gọi metadata endpoint hoặc API điều khiển platform mà ứng dụng không cần.
- Ghi hoặc xóa dữ liệu trong database dùng chung với developer khác.
- Lợi dụng quyền của CI hoặc workspace để sửa artifact, image hay tài nguyên ở môi trường có rủi ro cao.
- Để lại credential và volume sau khi workspace bị xóa.

Không phải mọi mã bên thứ ba đều độc hại; phần lớn dependency và pull request phục vụ công việc hợp lệ. Tuy nhiên **mã chưa được tin cậy** là mã chưa vượt qua các bước đánh giá/kiểm chứng cần thiết cho **mức đặc quyền** đang được cấp. Một pull request chưa review có thể chạy test, nhưng không vì thế được nhận deployment credential production.

Bài thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Internal Developer Platform (IDP) được thiết kế như **sản phẩm nội bộ** hỗ trợ lập trình viên tạo service, cấp tài nguyên và triển khai theo **golden path**; kết hợp **service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm developer**. Ở đây, guardrail không phải bước rà soát mang tính hình thức cuối pipeline: đó là một phần của **kiến trúc môi trường phát triển**, giúp developer làm việc nhanh trong phạm vi được phép mà không phải mượn token admin hoặc mở rộng firewall tạm thời.

> **Nguyên tắc:** coi source code và dependency được thực thi là đầu vào có rủi ro; tách chúng khỏi danh tính có đặc quyền, dữ liệu nhạy cảm và control plane.

## 2. Ngôn ngữ chung: isolation, sandbox, trust boundary và blast radius

| Khái niệm | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| **Asset** | Tài sản cần bảo vệ | Source private, token, dữ liệu, artifact, registry, control plane |
| **Trust boundary** | Ranh giới nơi mức tin cậy/quyền thay đổi | Browser IDE → gateway → workspace; workspace → broker |
| **Attack surface** | Đường tiếp xúc có thể nhận dữ liệu/mã không tin cậy | Dependency install, PR, dev server, IDE extension |
| **Sandbox** | Môi trường hạn chế những gì code có thể nhìn thấy và tác động | Test runner không network và không secret |
| **Tenant isolation** | Cách ngăn workload/người dùng này truy cập dữ liệu/quyền của người khác | Volume, UID, namespace, role, network |
| **Least privilege** | Chỉ cấp quyền cần cho tác vụ, trong phạm vi cần và thời hạn phù hợp | Read registry theo repo, DB writer chỉ cho sandbox |
| **Ingress control** | Hạn chế kết nối đi vào một process/service | IDE gateway đã xác thực, preview URL private |
| **Egress control** | Hạn chế kết nối từ process đi tới mạng/dịch vụ khác | Chỉ DNS, registry, Git, DB test theo policy |
| **Data boundary** | Quy định dữ liệu nào được vào/ra môi trường | Không sao chép PII production về laptop |
| **Runtime boundary** | Cơ chế tách process và quyền thực thi | Container với hardening, sandboxed runtime, VM |
| **Blast radius** | Phạm vi bị ảnh hưởng nếu code/credential bị lạm dụng | Một workspace thay vì toàn cluster |
| **Defense in depth** | Nhiều lớp kiểm soát độc lập, giảm rủi ro khi một lớp thất bại | IAM + network policy + scoped DB role + audit |

**Một Kubernetes namespace không tự là ranh giới bảo mật đầy đủ.** **Một container không tự là VM.** **Một môi trường remote không tự an toàn chỉ vì nó nằm trong cloud riêng.** Tất cả đều cần cấu hình identity, network, storage, runtime và policy tương ứng.

### 2.1. “Chưa tin cậy” là thuộc tính ngữ cảnh

Cùng một commit có thể được xem như:

- **Untrusted input** khi gửi từ fork PR chưa review.
- **Candidate** khi đã có review nhưng chưa qua security/build checks.
- **Approved project code** khi đã merge vào nhánh được bảo vệ và đạt policy.
- **Trusted platform image** chỉ nếu image được build và xác minh theo quy trình riêng.

Ngay cả mã đã merge cũng không hoàn toàn miễn rủi ro: package có thể bị chiếm quyền, script có thể có lỗ hổng, hoặc người có quyền vô tình chạy một lệnh phá hủy. Vì vậy tăng mức tin cậy chỉ **điều chỉnh policy được phép**, không tắt mọi guardrail.

### 2.2. Cô lập không đồng nghĩa không kết nối

Một môi trường phát triển vẫn cần truy cập Git, registry, dependency services và IDE gateway. Mục tiêu là **kết nối đủ cho nhiệm vụ** nhưng có định danh, đích, giao thức, quyền và thời hạn rõ ràng. Ví dụ một test cần PostgreSQL sandbox có thể được phép kết nối `orders-db-dev`, nhưng không được phép truy cập SQL endpoint production hoặc toàn bộ mạng nội bộ.

## 3. Threat modeling theo hành trình developer

Trước khi chọn công nghệ, cần xác định:

1. **Người và workload nào tham gia?** Developer, IDE server, test process, CI job, template engine, provisioner, package manager.
2. **Tài sản nào có giá trị?** Code private, token, dữ liệu có phân loại, registry artifacts, mạng nội bộ, secrets, volume, cluster control plane.
3. **Mã không tin cậy vào ở đâu?** Git pull/fork, package install, plugin editor, post-create script, test fixture, build container, AI-generated command.
4. **Mã có quyền gì khi chạy?** UID/root, filesystem mounts, network, credentials, API socket, cloud role.
5. **Có thể vượt ranh giới bằng đường nào?** Read files, network egress, service metadata, shared cache, cross-tenant storage, privileged socket.
6. **Hậu quả lớn nhất của lỗi là gì?** Mất dữ liệu dev, lộ source, credential production, supply-chain artifact bị sửa, truy cập tenant khác.
7. **Làm sao phát hiện và giới hạn?** Policy, runtime isolation, egress allowlist, credential leases, audit, quota và cleanup.

### 3.1. Bảng tình huống đe dọa

| Điểm vào | Mã/thành phần rủi ro | Tài sản có thể bị ảnh hưởng | Guardrail chủ đạo |
|---|---|---|---|
| `npm/pnpm install` | Post-install script từ dependency | File, token, network của installer | Registry policy, review, install không đặc quyền, sandbox |
| Fork PR chạy CI | Build/test script chưa review | Cloud role, runner host, artifacts | Untrusted job riêng, không privileged secret, token tối thiểu |
| Dev Container build | Dockerfile/feature script | Build context, host socket, build cache | Review, build isolation, không mount admin token |
| IDE extension | Plugin có quyền đọc workspace | Source, terminal, credential store | Quản trị extension, quyền và storage tối thiểu |
| Local debug server | Port mở trên mọi interface | API/test data hoặc remote code endpoint | Bind loopback, gateway xác thực, port TTL |
| Remote workspace process | Code thực thi trong Pod/VM | Hạ tầng và workspace lân cận | Non-root, isolation boundary, RBAC/network/volume policies |
| Shared cache/DB | Data collision hoặc quyền chung | Kết quả test và dữ liệu tenant khác | Per-tenant ACL, namespace, quota, kiểm tra isolation |
| Workspace delete | Cleanup không đầy đủ | Token/volume hoặc cloud resource mồ côi | Resource ID mapping, revoke, reconciliation |
| Dev gọi API nội bộ | SSRF/tuyến mạng quá rộng | Metadata service/control plane | Network isolation, resource allowlist, token scope |

### 3.2. Ranh giới quan trọng trong kiến trúc

~~~mermaid
flowchart LR
    U["Developer / SSO"] --> P["IDP Portal & Access API"]
    P --> POL["Policy / Quota / Approval"]
    POL --> CP["Trusted workspace control plane"]
    CP --> W["Workspace: code chưa tin cậy"]
    W --> G["Approved egress gateway / DNS"]
    G --> SCM["Source & package registry"]
    G --> SB["Dev sandbox services"]
    CP --> IAM["Identity / secret broker"]
    IAM --> W
    W --> OBS["Sanitized logs, metrics, audit"]
    CP --> OBS
~~~

Sơ đồ là **kiến trúc tham khảo**, không phải yêu cầu network topology cụ thể. Đường broker → workspace thể hiện việc cấp danh tính hoặc credential có phạm vi qua cơ chế được bảo vệ; **không** có nghĩa broker nên mount admin secret vào môi trường chạy code. Control plane phải thực thi các thao tác đặc quyền bằng principal riêng; workspace chỉ nhận phần capability tối thiểu cho dự án.

## 4. Ba trục cô lập độc lập nhưng bổ sung nhau

| Trục | Điều cần ngăn | Kiểm soát thường dùng | Ví dụ kiểm chứng |
|---|---|---|---|
| **Dữ liệu** | Truy cập/copy/sửa dữ liệu khác scope | Dataset classification, per-tenant ACL, volumes, IAM, encryption, retention | Workspace A không đọc dataset của B |
| **Mạng** | Truy cập endpoint không cần hoặc phơi dev service | Ingress/egress policy, private DNS, gateway, proxy, firewall, TLS | Pod không đến DB production |
| **Mã thực thi** | Code chiếm host/cluster hoặc nhận quyền cao | Sandboxed runtime, non-root, no privilege escalation, VM isolation, trusted build | PR job không chạm docker.sock hoặc cloud admin role |

Các lớp kiểm soát hỗ trợ nhưng **không thay nhau**:

- Chặn egress không ngăn mã đọc file secret đã mount vào container.
- Container không ngăn việc app sử dụng hợp lệ một credential có quyền xóa database nếu credential đó được cấp quá rộng.
- Tách database theo schema không bảo vệ khi user SQL có quyền đọc mọi schema.
- SSO cho IDE không ngăn process bên trong workspace gửi dữ liệu qua mạng nếu egress quá rộng.
- Mã nguồn chỉ nằm trên VM không bảo đảm bộ backup, logs hoặc artifacts cùng tuân thủ data residency.

### 4.1. Quyết định theo mức rủi ro

Có thể định nghĩa các mức **đề xuất**, rồi ánh xạ vào policy thực tế:

| Trust level | Ví dụ | Tài nguyên/credential nên cấp | Đường chạy |
|---|---|---|---|
| **Untrusted** | Fork PR, package script chưa qua review, repo ngoài tổ chức | Không secret nhạy cảm, network hạn chế, resource quota chặt | Ephemeral sandbox tách biệt, VM/runtime isolation khi phù hợp |
| **Internal candidate** | PR nội bộ chưa merge | Test fixtures, registry read nếu cần, không deploy production | Container/CI runner có giới hạn |
| **Approved dev** | Branch đã review, developer/team được xác minh | Scoped dev resource lease, private registry, dev data | Local container hoặc remote workspace theo policy |
| **Privileged platform operation** | Provisioning IAM/cloud hoặc production release | Quyền chuyên trách, approval, audit và thời hạn | Backend/workflow đáng tin tách khỏi workspace |

Không được coi những nhãn này là tính năng mặc định của Kubernetes, Git provider hay Backstage. IDP phải xây chính sách nguồn đáng tin, **không cho client tự gửi `trustLevel=approved` để xin đặc quyền**.

## 5. Cô lập dữ liệu: từ chính sách đến bản ghi và bản sao

### 5.1. Nhận diện dữ liệu trước khi chọn nơi phát triển

| Phân loại ví dụ | Nội dung | Môi trường phát triển phù hợp |
|---|---|---|
| **Synthetic/public** | Fixture tự tạo, code public và test data không nhạy cảm | Local/remote có kiểm soát cơ bản |
| **Internal** | Repository private, tài liệu nội bộ, package nội bộ | Thiết bị/remote được quản lý, quyền team và egress |
| **Restricted** | Dữ liệu kinh doanh nhạy cảm, hợp đồng, dữ liệu có định danh | Sandbox/region được duyệt, chính sách access/egress chặt |
| **Highly restricted** | Secrets production, khóa ký, dữ liệu đặc biệt bị ràng buộc | Thường không đưa vào dev workspace; dùng môi trường/chủ thể chuyên biệt nếu được phép |

Đây là **taxonomy minh họa**. Tổ chức phải áp dụng chính sách phân loại dữ liệu và các nghĩa vụ pháp lý thực tế. Không thể xác định một dataset được phép đưa về laptop chỉ vì đã đổi tên file thành `sample.csv`.

### 5.2. Ưu tiên dữ liệu tổng hợp có phiên bản

Một golden path nên dùng:

- **Synthetic fixtures**: bản ghi giả, ID ổn định và tình huống nghiệp vụ đủ đại diện.
- **Factories/generators**: tạo dữ liệu theo seed đã kiểm soát.
- **Contract examples**: payload đã loại dữ liệu nhạy cảm, có schema/version.
- **Mock APIs**: mô phỏng kết quả và trường hợp lỗi quan trọng, không gửi giao dịch thật.
- **Sandbox-only datasets**: dữ liệu đã được đánh giá classification, owner, TTL và vùng lưu trữ.

**Ẩn danh hóa không phải việc thay một vài tên bằng chuỗi giả.** Dữ liệu có thể bị tái định danh từ thông tin kết hợp hoặc định danh gián tiếp. Nếu cần dữ liệu xuất phát từ production, phải có quy trình đánh giá, biến đổi, kiểm chứng rủi ro, phê duyệt và giám sát phù hợp; không mặc định cho phép copy production database về môi trường phát triển.

### 5.3. Những ranh giới dữ liệu dễ bị bỏ quên

1. **Git worktree và file chưa push** trong persistent volume.
2. **Build/cache artifacts** chứa private source hoặc package registry metadata.
3. **IDE server history, extensions và terminal scrollback**.
4. **Container volumes, snapshots và backup**.
5. **Logs/traces** có request body, connection string hoặc PII.
6. **Object-storage test buckets** và pre-signed URLs.
7. **Database exports/dumps**, migration backups và shared integration DB.
8. **Clipboard, download, port forwarding và remote IDE file sync**.
9. **CI logs, retained artifacts và pipeline cache**.
10. **Công cụ hỗ trợ/AI coding integration** có thể gửi file, prompt hoặc stack trace ra hệ thống ngoài vùng chính sách.

Không đủ để đặt source ở đúng region nếu build cache, logs, backup hoặc artifact mirror lại sao chép dữ liệu sang nơi khác.

### 5.4. Chọn cơ chế cô lập dữ liệu

| Kịch bản | Kiểm soát khuyến nghị | Giới hạn phải biết |
|---|---|---|
| DB riêng cho workspace | Instance/user/role riêng, binding và TTL theo workspace ID | Instance vẫn cần backup/cleanup chính xác |
| DB dùng chung theo schema | Role/ACL per-tenant, test row-level policy nếu cần | Schema name không phải rào bảo mật nếu role quá rộng |
| Bucket/prefix per-tenant | IAM/ACL theo bucket/prefix, encryption và object lifecycle | Prefix đơn thuần không bảo vệ nếu token có quyền bucket-wide |
| Persistent workspace volume | Ownership riêng, encryption, access policy, quota | Persistent không có nghĩa được backup |
| Dependency cache chia sẻ | Read-only/immutable, signed/integrity check, tách trust levels | Writable cache có nguy cơ cache poisoning |
| CI ephemeral test DB | Scope theo job, synthetic fixtures, dọn sau test | Cleanup thất bại cần reconciliation |
| Dev logs/trace store | Redaction, per-team access, retention | Metadata nhạy cảm vẫn có thể nằm trong trace labels |

### 5.5. Không dùng dữ liệu của một developer làm fixture chung

Trong sandbox nhiều người dùng, một developer có thể reset bảng hoặc chạy migration làm hỏng test người khác. **Quyền và consistency là hai vấn đề riêng**: kể cả mọi người có quyền truy cập, shared state vẫn có thể khiến test flake.

Ưu tiên **per-test schema/tenant**, synthetic fixture có thể tái tạo và quy tắc dọn dẹp bằng resource ID. Nếu phải dùng shared integration environment, cần lịch thay đổi schema, isolation keys, traffic quota, owner và cơ chế khôi phục.

### 5.6. Vòng đời dữ liệu khi suspend, rebuild và delete

- **Suspend workspace:** dừng compute theo policy, nhưng volume, bucket và lease có thể còn tồn tại.
- **Rebuild:** thay runtime/image; cần xác minh source chưa push, volume mount và phần dữ liệu nào giữ lại.
- **Delete:** dọn compute, IAM, network, volumes và sandbox resources theo mapping; kiểm tra retention/legal hold.
- **Restore:** chỉ khi policy và backup thực tế hỗ trợ; không được hứa có backup nếu chưa thiết kế.
- **Offboarding:** thu hồi quyền, giữ/xóa dữ liệu theo chính sách chứ không tùy tiện xóa lịch sử phục vụ audit.

Một lệnh `Delete workspace` **không phải `Delete service/repository/database production`**. IDP cần hiển thị phạm vi tác động và cảnh báo dữ liệu chưa push khi cần.

## 6. Cô lập mạng: private by default, mở kết nối có chủ đích

### 6.1. Bốn kiểu lưu lượng cần quản lý

| Luồng | Ví dụ | Rủi ro nếu không kiểm soát |
|---|---|---|
| **Inbound to workspace** | Developer truy cập browser IDE/SSH, preview port | Người lạ truy cập terminal, dev server hoặc dữ liệu |
| **Workspace outbound** | Git, registry, package index, DNS, API | Data exfiltration, SSRF, lateral movement |
| **Workspace → dev resources** | DB/queue/Redis/IdP test, log collector | Đụng nhầm production, tenant khác, quyền quá rộng |
| **Platform → workspace** | Provisioning, bootstrap, health checks | Control plane truyền secret quá rộng, workspace có thể tấn công ngược |

**Private by default** không có nghĩa chặn tất cả rồi yêu cầu developer mở firewall bằng tay. Golden path nên công bố các **đích đã được hỗ trợ** và tự tạo rule tối thiểu cho project profile hoặc service binding đã được phê duyệt.

### 6.2. Egress policy cần xét cả danh tính và đích

Ví dụ checkout-api local integration cần:

- DNS resolver được phép.
- Source control/package registry nội bộ.
- PostgreSQL sandbox `sandbox-db-273` qua TLS nếu profile yêu cầu.
- Broker queue dev theo binding.
- Collector telemetry của dev nếu cần.

Nó **không cần**:

- Metadata service của cloud host hoặc control plane.
- Kubernetes API với service-account admin token.
- Toàn bộ mạng RFC1918 chỉ vì các dịch vụ dev có địa chỉ private.
- Bất kỳ cloud account/production endpoint.
- Internet egress không giới hạn khi chạy mã PR chưa tin cậy.

Kubernetes `NetworkPolicy` tiêu chuẩn chủ yếu kiểm soát **IP/port và selectors**; nó **không tự cung cấp domain/FQDN filtering, HTTP method policy hoặc chặn DNS exfiltration**. Nếu cần kiểm soát theo hostname, HTTP và DLP, phải dùng proxy, egress gateway hoặc giải pháp có khả năng tương ứng, đồng thời xác minh CNI/implementation và tất cả đường egress.

### 6.3. Ingress: IDE và preview URL là những cổng nhạy cảm

Một remote IDE có terminal và filesystem của user. Cần:

- Gateway/SSO có xác thực, authorization theo workspace ID, session timeout và revoke.
- TLS/hostname validation và chống CSRF/origin abuse phù hợp ứng dụng web.
- Preview port **private by default**, hạn thời gian và chỉ public khi policy chấp thuận.
- Không tự publish container ports lên mọi interface.
- Hạn chế remote debugging endpoints, Java debug, Node inspector và dashboard quản trị.
- Kiểm tra kết nối từ user đã bị vô hiệu hóa thực sự bị từ chối ở gateway.

Với local Compose, bind service dành riêng cho host vào `127.0.0.1` khi có thể. Với remote, `localhost` là địa chỉ trong workspace, không tự là laptop; dùng gateway/tunnel đã được quản lý thay vì mở cổng IDE công khai để “sửa lỗi”.

### 6.4. DNS, proxy và metadata service

DNS cần được phép để resolve dịch vụ hợp lệ, nhưng DNS cũng có thể là kênh truyền dữ liệu hoặc điểm định tuyến sai. Quy trình bảo vệ có thể bao gồm:

1. Cho phép DNS tới resolver được duyệt, quản lý query/log theo chính sách.
2. Không cấp arbitrary outbound UDP/TCP chỉ vì cần DNS.
3. Giới hạn egress tới registry/API bằng gateway có chính sách rõ.
4. Chặn hoặc hạn chế đường tới metadata API của cloud và các endpoint điều khiển không cần cho workspace.
5. Áp network + IAM: chặn một route không thay việc thu hồi credential.
6. Kiểm tra policy cả IPv4/IPv6 và các đường mạng do CNI/host xử lý.

**Chính sách mạng phải được thử theo góc nhìn process thực tế.** Rule được áp vào namespace nào, CNI có enforce không, DNS qua NodeLocal DNSCache hay kube-dns, gateway có bypass được không? Không được khẳng định an toàn chỉ vì YAML tồn tại trong Git.

## 7. Cô lập mã chưa tin cậy: chọn ranh giới thực thi phù hợp

### 7.1. Những nơi mã tự chạy

Khi developer mở một repository, không chỉ file `src/main.ts` được chạy. Mã có thể thực thi qua:

- Package post-install scripts.
- Dev Container `postCreateCommand`, features hoặc Dockerfile `RUN`.
- Shell aliases, project tasks, Makefile, build plugins.
- Unit/integration tests.
- IDE extensions, language server, debugger hooks.
- Lệnh do tài liệu README, issue hoặc AI coding agent đề xuất.
- CI workflows, code generation, migrations và IaC scripts.

**Một file hướng dẫn có thể chứa lệnh nguy hiểm**; không tự chạy command từ nguồn chưa đánh giá chỉ vì nó nằm trong tài liệu của repository. Với agent hỗ trợ lập trình, nội dung source/docs và output của tool là dữ liệu cần xử lý theo mức tin cậy phù hợp, không được trở thành chỉ thị tự nâng quyền hoặc xuất secret.

### 7.2. Phân biệt container, sandboxed runtime và VM

| Phương án | Ranh giới chính | Lợi ích | Giới hạn |
|---|---|---|---|
| Process native trên laptop | User account, OS permissions | Nhanh, debugger dễ dùng | Code cùng user có thể thấy nhiều file/token |
| Container thường | Linux namespaces, cgroups, capabilities, seccomp theo cấu hình | Đóng gói toolchain, cô lập tương đối | Chia sẻ host kernel; mount/socket/privilege có thể phá ranh giới |
| Hardened/sandboxed container runtime | Boundary tăng cường theo runtime | Giảm tác động một số lỗi kernel/syscall | Tương thích, hiệu năng, cấu hình và threat model tùy runtime |
| VM/microVM theo workspace/job | Kernel/VM riêng | Cô lập mạnh hơn cho multi-tenant code có rủi ro | Chi phí, startup, patching và storage |
| Remote service được quản lý | Phụ thuộc cơ chế của provider | Giảm công vận hành một số lớp | Phải kiểm chứng trách nhiệm shared responsibility |

Không có công cụ nào tự bảo đảm “chạy mã độc an toàn tuyệt đối”. Với fork PR công khai hoặc multi-tenant không tin cậy, nhiều tổ chức cần **VM/microVM hoặc sandbox có ranh giới mạnh hơn container mặc định**. Với dev repo nội bộ và sandbox không có secret nhạy cảm, một container được harden có thể đủ theo policy.

### 7.3. Các thuộc tính hardening thường gặp

- Chạy **non-root** khi image và workflow hỗ trợ.
- Không dùng `privileged: true` hoặc `--privileged` theo mặc định.
- Không cho container `allowPrivilegeEscalation` khi không cần.
- Hạn Linux capabilities, seccomp/AppArmor/SELinux phù hợp runtime.
- Read-only root filesystem cho các phần có thể bất biến; workspace/tmp writable trên mount có quota.
- Hạn process/file descriptors, CPU/RAM/PID/IO và disk quotas.
- Không mount `/var/run/docker.sock` hoặc host filesystem nhạy cảm nếu không có yêu cầu/phương án được quản trị.
- Không cung cấp kubeconfig/cloud admin credential/control-plane token cho code của dự án.
- Cập nhật kernel, runtime, base images và IDE server theo lịch bảo mật.
- Cách ly registry cache và network giữa các cấp độ tin cậy.

**Hạn chế thực tế:** Development cần debugger, hot reload, package installation, filesystem write và đôi khi containerized tests. Khi một workload cần quyền đặc biệt, hãy dùng **profile riêng có rủi ro được chấp thuận**, thay vì nới cấu hình chung cho mọi workspace.

### 7.4. Repository đáng tin và artifact đáng tin là hai khái niệm khác nhau

Một dependency có source mở hoặc được dùng phổ biến không tự chứng minh package release tương ứng đáng tin. Security baseline nên xét:

1. Approved source/registry.
2. Lockfile và integrity hashes.
3. Signature/provenance/attestation khi có hỗ trợ và policy yêu cầu.
4. Scan dependency/container, ưu tiên mức độ rủi ro thực tế.
5. Review thay đổi script, binary, build plugin và transitive dependencies.
6. Quy trình update có kiểm thử; không “pin mãi một image cũ” rồi coi là an toàn.

Không buộc developer chạy cài package bằng quyền root chỉ để tránh lỗi permission; cần thiết kế image/volume ownership đúng.

## 8. Thiết kế local development với giới hạn rõ ràng

Một local environment có thể dùng toolchain native hoặc Dev Container + Compose. Lựa chọn phụ thuộc vào OS, kiến trúc CPU, offline, performance và data policy.

### 8.1. Phân biệt các vùng trên laptop

| Vùng | Nội dung | Rủi ro cần giảm |
|---|---|---|
| Host user home | SSH key, browser session, cloud credential helper, tài liệu | Mã trong container không nên đọc toàn bộ |
| Project workspace | Source, lockfile, build cache, tests | Chỉ mount repo cần thiết và đúng quyền |
| Dev container filesystem | Runtime/toolchain và file tạm | Không embed secret trong image/layer |
| Docker engine/socket | Khả năng quản lý container, volumes, mounts | Socket thường có đặc quyền host rất lớn |
| Local DB volume | Synthetic test data và schema | Không dùng dữ liệu production hoặc auto-delete bừa bãi |
| Network ports | DB, dev server, debugger | Bind loopback; không public theo mặc định |

### 8.2. Compose development-only minh họa

~~~yaml
# compose.dev.yaml - ví dụ local, không dùng cho production
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_local
      POSTGRES_USER: checkout_dev
      POSTGRES_PASSWORD: local-example-only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - checkout_db:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_dev -d checkout_local"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - dev_internal

networks:
  dev_internal:
    internal: true

volumes:
  checkout_db:
~~~

Các image tag và giá trị là **minh họa**, cần kiểm tra version/kiến trúc/lỗ hổng trước khi triển khai thực tế. Mật khẩu trên chỉ phù hợp **database local cô lập với dữ liệu tổng hợp**, không phù hợp remote, CI dùng chung, staging hoặc production. Một Compose network với `internal: true` giúp hạn một số đường tới mạng ngoài, nhưng **không phải ranh giới bảo mật độc lập** nếu host, port publish, container có quyền hoặc network ngoài được cấu hình khác.

Ngoài ra:

- `pg_isready` kiểm tra server sẵn sàng kết nối, không chứng minh migration/fixture đầy đủ.
- `docker compose down` thường không xóa named volume; reset dữ liệu phải có xác nhận và scope rõ.
- Docker socket hoặc quyền quản trị container của host có thể cho phép tác động lớn ngoài riêng database.
- Nếu ứng dụng chạy trong container cùng network, dùng DNS tên service `postgres:5432`, không dùng `127.0.0.1:55432` của host.
- Có thể bổ sung các giới hạn resources, user và filesystem theo engine/profile thực tế; không áp cứng một cấu hình khi image database cần ghi nhiều thư mục hoặc cần UID cụ thể.

### 8.3. Dev Container không nên được nhận quyền host mặc định

~~~json
{
  "name": "checkout-api-dev",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "remoteUser": "node",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": ["dbaeumer.vscode-eslint"]
    }
  }
}
~~~

Đây là **ví dụ cú pháp Dev Containers**, không phải một môi trường bảo mật hoàn chỉnh. Cần xác minh image thực sự có user `node`, runtime/package manager tương thích với project, quyền workspace, architecture và source image đáng tin. `remoteUser` **không bảo đảm mọi process trong container đều chạy non-root**, đặc biệt trong build/setup steps, và không thay thế runtime security policy.

Với một Dev Container:

- Không mount host credential directory, home hoặc socket container engine chỉ để tiện.
- Không đặt secret vào `postCreateCommand`, Dockerfile `ARG` hoặc build cache.
- Nếu phải chạy Docker-in-Docker hay Testcontainers, dùng profile riêng có đánh giá quyền và phương án cô lập.
- Các forwarded ports nên private, có ACL/timeout khi làm việc từ xa.
- Không coi extensions hoặc post-create scripts từ repo là mã đã tin cậy trước khi review.

### 8.4. Local chỉ là một lựa chọn khi policy cho phép

Nếu dự án dùng dataset bị hạn chế sao chép, **không được thay việc cấp remote sandbox bằng cách tải bản sao production về laptop**. Portal nên giải thích vì sao local bị hạn chế và hướng tới workspace trong region được duyệt, có cấu hình egress và identity phù hợp. Nếu developer cần offline, có thể cung cấp synthetic fixtures/contract tests để chạy local mà không đưa dữ liệu nhạy cảm ra khỏi vùng kiểm soát.

## 9. Remote workspace: tách control plane, identity và quá trình chạy code

Remote workspace thường giúp chuẩn hóa toolchain, cấp máy mạnh và giữ dữ liệu trong vùng được phép. Nhưng vì nó thực thi mã do developer, build tool hoặc package cung cấp, **workspace phải được xem là một vùng thực thi có rủi ro thấp hơn control plane**.

### 9.1. Thiết kế những lớp cô lập

| Lớp | Trách nhiệm | Ranh giới bảo vệ |
|---|---|---|
| **IDP Portal / Workspace API** | Xác thực, chọn profile, quota, tạo/yêu cầu xóa | Không chạy shell scripts của repository |
| **Provisioner/scheduler** | Chọn cluster/VM, tạo volume/network/workspace | Identity quản trị không được đưa vào workspace |
| **IDE gateway** | Phiên kết nối user, port forwarding | Chỉ user có quyền truy cập đúng workspace |
| **Workspace runtime** | Chạy editor, compiler, tests, app dev | Non-root, sandbox isolation, resource limits |
| **Secret/credential broker** | Cấp token có hạn theo user/workload/scope | Không xuất master credential trong Pod/image |
| **Data sandbox** | DB, queue, bucket thử nghiệm theo tenant | IAM/ACL, network, data classification |
| **Observability/audit** | Theo dõi provision/access/denial/cleanup | Không log raw tokens hoặc source nhạy cảm không cần |

Không để workspace gọi trực tiếp cloud provisioning API bằng role admin có quyền tạo/xóa mọi resource. Developer có thể yêu cầu self-service API tạo database sandbox, nhưng **backend đáng tin** mới thực thi thao tác với policy, approval và audit phù hợp.

### 9.2. Scope identity theo workspace và dự án

Một model hợp lý:

1. Người dùng đăng nhập SSO để mở portal/IDE.
2. Workspace được cấp **workload identity riêng**, không dùng chung giữa mọi người.
3. Principal đó chỉ được đổi lấy credential ngắn hạn cho những dev resources đã được cấp quyền.
4. Workspace không có credential của provisioning control plane.
5. Khi user chuyển team, workspace hết hạn hoặc bị xóa, broker và resource kiểm tra lại quyền, thu hồi khi có thể.
6. CI job, preview environment và developer workspace **không chia sẻ** cùng principal chỉ vì cùng repository.

Nếu runtime cho phép process tự đọc mọi token của workspace, mã chưa tin cậy chạy trong workspace có thể **sử dụng quyền của chính workspace**. Do đó identity cần scope đủ thấp cho mã đó; nếu phải xử lý công việc có đặc quyền, chạy qua trusted backend hoặc môi trường thực thi tách biệt, không chỉ đặt secret trong file ẩn.

### 9.3. Remote workspace phải có vòng đời an toàn

| Trạng thái | Việc cần bảo đảm |
|---|---|
| **REQUESTED/VALIDATING** | Repo/profile/region/user/quota/trust level được xác minh |
| **PROVISIONING** | Tạo runtime, volume, network và identity có owner/ID |
| **BOOTSTRAPPING** | Chạy setup dưới quyền bị giới hạn; không nhận production secrets |
| **READY** | IDE kết nối được, task smoke checks đạt, guardrails đang enforce |
| **SUSPENDING** | Xử lý process, leases, dữ liệu cần giữ theo policy |
| **SUSPENDED** | Không mặc nhiên còn quyền network/token; volume có retention rõ |
| **RESUMING/REBUILDING** | Re-evaluate policy, quyền, source chưa push và image version |
| **DELETING** | Revoke identities, đóng tunnel, xử lý volume, sandbox, cache |
| **DELETED** | Cleanup đã được xác minh, ngoại lệ retention có ghi nhận |

Một lần tạo Pod thành công chưa chứng minh network policy áp đúng hoặc IDE chỉ nhận kết nối đã xác thực. Một lần xóa Pod thành công chưa chứng minh token, volume, load balancer và managed sandbox đã biến mất.

### 9.4. Multi-tenant: chia sẻ cluster không có nghĩa chia sẻ mọi quyền

Nếu nhiều team dùng chung cluster, cần xét:

- Workspace/tenant identity và Kubernetes service account khác nhau trong phạm vi policy.
- Không tự mount API token; chỉ workload có nhu cầu thực mới nhận.
- NetworkPolicy/egress gateway bảo vệ đường tới service khác và control plane.
- Volume/PVC ownership và access mode phù hợp; không gắn PVC của team khác.
- Pod Security Admission/admission policies cho các trường hợp privileged, hostPath, hostNetwork, capabilities.
- Resource requests/limits, namespace quota, node isolation hoặc VM boundary khi rủi ro cao.
- Node/pod runtime, kernel patch, storage/backup và các đường host-level access.
- Quyền xem logs, exec và port-forward tại Kubernetes API.

**Namespace, labels và tên workspace chỉ là metadata nếu policy không thực thi.** Một `workspace_id` trong tên PVC không tự ngăn người có quyền storage admin đọc volume. Cần đo khả năng cô lập bằng thử nghiệm có kiểm soát.

## 10. Ví dụ Kubernetes: hardening Pod thực thi code dự án

Ví dụ dưới đây **minh họa những thuộc tính chính**, không phải manifest deploy được ngay. Nhiều khả năng cần điều chỉnh image, storage, UID, gateway, service account, registry và chính sách của cluster.

### 10.1. Pod SecurityContext và tài nguyên

~~~yaml
# Pod tối giản minh họa cho remote workspace, không phải cấu hình production.
apiVersion: v1
kind: Pod
metadata:
  name: checkout-workspace-example
  namespace: dev-workspaces
  labels:
    app: dev-workspace
    workspace-id: ws-174
spec:
  serviceAccountName: workspace-runtime
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: workspace
      image: registry.example.org/dev/node-api:reviewed-example
      command: ["sleep", "infinity"]
      resources:
        requests:
          cpu: "500m"
          memory: "1Gi"
        limits:
          cpu: "2"
          memory: "4Gi"
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: workspace-data
          mountPath: /workspace
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: workspace-data
      persistentVolumeClaim:
        claimName: checkout-workspace-174
    - name: tmp
      emptyDir: {}
~~~

**Giới hạn ví dụ cần hiểu:**

- Image, namespace, service account và PVC phải tồn tại; các chuỗi chỉ là placeholder.
- `sleep infinity` **không khởi động IDE** hay chứng minh Pod READY; trong hệ thống thật cần editor server, probes, gateway và bootstrap đã review.
- Image phải hoạt động với UID 10001, `readOnlyRootFilesystem` và mount writable đúng đường; một số công cụ cần thêm volume cache/home.
- `fsGroup` ảnh hưởng quyền volume tùy storage driver và policy; không tự đảm bảo isolation hay encryption.
- `automountServiceAccountToken: false` giúp tránh mount token Kubernetes mặc định; nếu cần workload identity riêng phải dùng phương thức projection/federation được thiết kế, không mở quyền cluster-admin.
- `RuntimeDefault` và `drop: ALL` là các lớp hardening, **không thay thế** VM/sandbox isolation khi chạy mã đặc biệt không đáng tin.
- Giới hạn CPU/RAM chưa giải quyết disk/PID/network quota hoặc tenancy ở tầng host.
- Image tag có thể mutable; để kiểm soát content cần image digest/provenance và chiến lược update.

### 10.2. Vì sao không dùng đặc quyền để sửa lỗi toolchain?

Một số developer muốn chạy Docker engine bên trong workspace, dùng debugger đặc biệt hoặc mount FUSE. Phản ứng sai là đổi mọi workspace thành `privileged: true`, mount Docker socket của node và cấp role admin.

Lựa chọn cần đánh giá:

1. Cấp **remote build service** tách khỏi workspace, có API và quyền hạn chế.
2. Dùng **rootless builder/buildkit** hoặc tool phù hợp nếu tính năng được hỗ trợ.
3. Chạy tests cần container trong **sandbox VM/microVM riêng**.
4. Dùng ephemeral integration service do provisioner đáng tin cấp.
5. Nếu bắt buộc privileged profile, tách node/tenant, giới hạn người dùng, tài nguyên, audit và thời hạn.

Không hứa mọi phương án đều tương thích với Testcontainers hay tất cả filesystem drivers; phải thử theo project type và threat model.

## 11. Ví dụ Kubernetes NetworkPolicy: mặc định chặn và chỉ mở đích cần thiết

Một NetworkPolicy nên xuất phát từ **luồng ứng dụng cần**, không phải sao chép một manifest cho mọi project.

### 11.1. Ví dụ ingress deny-all và egress có chọn lọc

~~~yaml
# Ví dụ để đọc và tùy chỉnh; CNI phải hỗ trợ/enforce NetworkPolicy.
# Namespace/pod labels phải khớp thực tế, DNS topology có thể khác.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-workspace-allow-minimal-egress
  namespace: dev-workspaces
spec:
  podSelector:
    matchLabels:
      app: dev-workspace
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              environment: development
          podSelector:
            matchLabels:
              app: postgres-sandbox
      ports:
        - protocol: TCP
          port: 5432
~~~

Ví dụ **không đủ để workspace hoạt động đầy đủ**: chính sách đang chặn mọi ingress, nên phải có **rule riêng cho IDE gateway được xác thực**. Nó cũng chưa cho Git, registry, broker hoặc API cần cho bootstrap đi ra; các đích này cần được thêm thông qua egress gateway/proxy hoặc quy tắc có kiểm soát khác.

Cẩn thận các điểm kỹ thuật:

- NetworkPolicy là cơ chế **allow hợp nhất**: nhiều policy chọn cùng Pod có thể cộng các luồng được phép; một rule deny-all không phủ định allow từ policy khác.
- CNI phải thực thi NetworkPolicy; không phải mọi cluster/network path đều có cùng behavior.
- Label `k8s-app: kube-dns` có thể không đúng với DNS Pod của cluster; NodeLocal DNSCache có đường DNS khác. Test theo triển khai thật.
- `namespaceSelector` và `podSelector` trong cùng một phần tử `to` biểu thị điều kiện kết hợp; tách thành hai phần tử có thể làm phạm vi rộng hơn dự định.
- Standard NetworkPolicy không tự chặn lưu lượng qua hostNetwork/metadata API hoặc các đường bypass tùy CNI/configuration.
- Một rule cho DNS không chống mọi kênh DNS tunneling; cần threat model bổ sung.
- Không coi NetworkPolicy là lớp AuthN/AuthZ hoặc mTLS. Database vẫn cần role và credential tối thiểu.

### 11.2. Kiểm chứng bằng phép thử dương và âm

Sau khi cấp workspace, team nên chạy **network acceptance tests** từ chính namespace/pod/process đã áp policy:

| Test | Kết quả mong đợi |
|---|---|
| Resolve tên DB sandbox được cấp | Thành công qua resolver được duyệt |
| Kết nối tới DB sandbox với role dev hợp lệ | Thành công và chỉ đúng quyền |
| Kết nối tới DB của tenant khác | Bị từ chối bởi network hoặc IAM |
| Kết nối tới production DB | Bị từ chối |
| Truy cập Kubernetes control plane từ workspace không cần API | Bị từ chối hoặc không có credential/quyền |
| Truy cập public endpoint không thuộc allowlist | Bị chặn theo policy có hiệu lực |
| Gateway đã xác thực mở IDE workspace | Được phép |
| Người dùng khác mở IDE workspace | Bị từ chối tại gateway |

Nên lưu version policy/CNI, namespace, Pod identity, test result và timestamp. Nếu test **không thể thực hiện**, báo `UNKNOWN` thay vì khẳng định an toàn. Khi một phép thử bị chặn vì sandbox chưa cấp, phân biệt lỗi test setup với một policy denial thật.

### 11.3. Network policy phải gắn với resource lifecycle

Quyền mạng có thể được cấp theo binding: workspace `ws-174` chỉ được kết nối database `sandbox-db-273`. Khi binding hết hạn hoặc workspace bị xóa, provisioner phải thu hồi rule/gateway permission tương ứng, tránh để lại egress rộng cho workspace tái sử dụng hoặc bị đổi owner.

Không nên dựa chỉ vào selector chung `app: dev-workspace` nếu các tenant cần mạng khác nhau; có thể dùng labels/policies hoặc namespace riêng theo tenant và mapping nguồn đáng tin. Labels không được để code của workspace tự thay đổi để leo thang quyền.

## 12. CI và pull request: ranh giới giữa kiểm tra mã và quyền release

Pipeline là một môi trường phát triển/tự động hóa có khả năng chạy mã từ repository. **Không nên cấp mọi secret chỉ vì job tên là `test`.**

### 12.1. Phân loại workflow theo mức tin cậy

| Workflow | Code được chạy | Quyền nên có |
|---|---|---|
| **PR từ fork chưa review** | Untrusted source/scripts/dependencies | Không production secret, artifact test tạm, network hạn chế |
| **PR nội bộ chưa merge** | Candidate code | Chỉ registry/test scopes cần thiết; không production deploy |
| **Protected branch CI** | Code qua review và policy | Build/release capabilities tối thiểu, có điều kiện |
| **Deployment workflow** | Artifact được duyệt | Credential được cấp theo environment và approval |
| **Infrastructure provisioning** | IaC có tác động môi trường | Principal chuyên trách, policy, kế hoạch/approval, audit |

Một workflow có thể có nhiều job cấp độ tin cậy khác nhau. Các job cần truyền **artifact có provenance và policy checks**, không truyền private token hoặc filesystem state chứa secret cho job không đáng tin.

### 12.2. Federation không cứu trust policy quá rộng

OIDC/STS giúp CI đổi danh tính job lấy session credential ngắn hạn, tránh cloud key dùng chung. Nhưng nếu cloud trust policy chấp nhận mọi repository, branch hoặc PR event, mã chưa tin cậy vẫn có thể nhận quyền nguy hiểm.

Phải ràng buộc:

- Trusted issuer và audience.
- Repository/workflow/environment identity phù hợp với chính sách của provider.
- Protected ref hoặc release event cho privileged action.
- Role scope và target resource cụ thể.
- TTL, approval và audit.

**Job có quyền xin OIDC token chưa tự có quyền cloud**; role/trust policy mới quyết định. Tương tự, “token chỉ sống 15 phút” chưa đủ nếu role có quyền xóa production trong 15 phút đó.

### 12.3. Cache và artifact poisoning

Một đường tấn công hay bị bỏ quên là mã untrusted ghi artifact/cache được job trusted dùng lại:

1. PR job chạy build script chưa review.
2. Job ghi binary hoặc dependency cache bằng một key được các job khác đọc.
3. Trusted release job tái sử dụng cache/artifact mà không xác minh nguồn.
4. Artifact có thể bị sửa trước khi ký/đưa vào registry.

Guardrail:

- Tách cache giữa untrusted/trusted contexts hoặc dùng cache immutable có kiểm tra integrity.
- Trusted build tạo artifact từ source/revision được duyệt, không tái dùng output untrusted làm đầu vào có đặc quyền.
- Kiểm tra provenance/checksum/signature theo policy.
- Không để job PR chỉnh workflow configuration/release artifacts mà job privileged tự tin dùng.
- Giới hạn write permissions, runner isolation và lifetime.

### 12.4. CI runner cũng cần cô lập thực thi

Nếu nhiều job không tin cậy chạy trên cùng runner host hoặc container runtime, phải xem xét **cross-job isolation, credential cleanup, temp files, network, Docker socket, shared caches và kernel vulnerabilities**. Ephemeral runner hoặc VM per-job có thể giảm residual state, nhưng vẫn cần cấu hình host/image và cleanup đúng.

**CI test success không chứng minh code an toàn**, và scan thành công không bảo đảm mã không có hành vi nguy hiểm. Điều quan trọng là giảm quyền của code ở mỗi giai đoạn và kiểm tra trước khi nâng quyền release.

## 13. Secrets, credentials và quyền truy cập theo tác vụ

Một môi trường có thể có network isolation tốt nhưng vẫn bị compromise nếu mọi code được phát access key có quyền rộng. Nên áp:

1. **Human SSO/MFA** để đăng nhập IDE/portal.
2. **Per-workspace/job identity** để lấy credential đúng môi trường.
3. **Just-in-Time (JIT) grants** cho thao tác cần, có TTL và policy.
4. **Resource-level authorization** tại DB, registry, queue và cloud API.
5. **Secret delivery an toàn** qua broker/agent/SDK/credential helper; không hiển thị trong catalog.
6. **Revocation và offboarding** được xác minh ở resource, không chỉ cập nhật UI.
7. **Audit** nối principal → scope → lease → resource → outcome.

### 13.1. So sánh ba phương án

| Phương án | Lợi ích | Rủi ro |
|---|---|---|
| Shared static credential | Setup ban đầu đơn giản | Không truy vết user, rất khó revoke triệt để |
| Per-user long-lived token | Truy vết tốt hơn | Rò rỉ lâu dài, credential trên laptop/image |
| Scoped temporary credential/workload identity | Giảm phạm vi/thời gian, audit rõ hơn | Cần broker/issuer availability, refresh/revocation design |

**Credential tạm không có nghĩa không cần bảo vệ credential.** Token ngắn hạn vẫn có thể bị mã không tin cậy đọc và lạm dụng trong cửa sổ hiệu lực. Nếu code không cần credential, đừng cấp cho process đó.

### 13.2. Các nơi không được để secret rò

- Git history hoặc config được commit.
- Dockerfile `ARG/ENV`, layer hoặc cache.
- Process arguments/shell history, terminal tracing, debug dumps.
- CI logs/artifacts/caches.
- Kubernetes Pod specs/environment được quyền xem quá rộng.
- IDE extension logs, browser storage không phù hợp.
- Support ticket, issue, chat, screenshot, telemetry labels.
- Persistent volume sau khi workspace đã đổi owner hoặc xóa.

Khi cần đưa secret tới process, cân nhắc thời hạn, scope, file permissions, nơi lưu, người có quyền đọc và cách thu hồi. **Kubernetes Secret** là đối tượng lưu/trao secret, không phải công cụ tự động biến mọi secret thành an toàn nếu RBAC, encryption at rest, audit và mounts chưa được cấu hình đúng.

### 13.3. Offboarding và chuyển team

Khi principal rời team:

1. Chặn cấp credential mới theo quyền cũ.
2. Liệt kê active leases/grants/jobs/workspaces theo principal.
3. Revoke tại issuer/broker và resource hoặc áp biện pháp chặn truy cập thích hợp.
4. Thu hồi IDE sessions, network bindings và quyền vào dữ liệu.
5. Xử lý source/volume theo retention, không xóa bừa dữ liệu còn cần bàn giao.
6. Xác minh **resource thực sự từ chối quyền**; nếu token offline chỉ hết hạn sau TTL, công bố mức bảo đảm còn lại và biện pháp giảm rủi ro.

Không coi việc xóa người dùng khỏi một danh sách trên portal là toàn bộ quy trình thu hồi quyền.

## 14. DLP, egress và nguy cơ dữ liệu thoát khỏi remote workspace

Khi dữ liệu bị ràng buộc region, chỉ việc đặt workspace trong region đó chưa đủ. Dữ liệu có thể đi qua:

| Đường | Ví dụ | Kiểm soát cần xem |
|---|---|---|
| **HTTP/HTTPS outbound** | API, package upload, webhooks | Proxy/gateway, allowlist, request policy |
| **DNS** | Queries có dữ liệu mã hóa trong hostname | Resolver policy, anomaly monitoring |
| **SSH/SCP/Git remote** | Sao chép file/đẩy repo ra ngoài | Authentication, allowed remotes, network policy |
| **IDE file sync/download** | Tải source/dataset về laptop | Gateway permissions, data classification |
| **Clipboard/copy-paste** | Sao chép dữ liệu qua browser/IDE | Policy và kiểm soát phù hợp nền tảng |
| **Logs/telemetry** | Request body/SQL query bị xuất | Redaction, retention, access controls |
| **Build artifacts/caches** | Chứa compiled private source hoặc dataset | Artifact ACL, registry region, retention |
| **Snapshots/backups** | Sao chép volume sang region khác | Backup topology, encryption, data residency |
| **AI coding assistants/tools** | Prompt, file context hoặc command output | Chính sách nguồn dữ liệu, outbound controls, user consent khi cần |

**Network egress control không giải quyết mọi hành vi sao chép**, nhất là khi người dùng có quyền hợp pháp tải dữ liệu hoặc dữ liệu đã đi vào artifact/log. Vì thế cần kết hợp **data minimization, access classification, policy ở công cụ, approval và audit**. Không hứa “DLP tuyệt đối” khi chưa có cơ chế kiểm chứng rõ.

### 14.1. Mẫu thiết kế cho dự án dữ liệu hạn chế

Một project xử lý dữ liệu bị hạn chế có thể yêu cầu:

- Remote workspace trong region đã được phê duyệt.
- Dataset chỉ mount theo principal/tenant, quyền đọc theo nhiệm vụ.
- Không tải production dump về laptop; synthetic fixture cho đường local.
- Egress đến registry/Git qua proxy được quản lý.
- IDE gateway có SSO và kiểm tra quyền truy cập file/export.
- Snapshot/log/artifact storage đúng region và retention policy.
- Không cấp cloud role có quyền copy bucket ra ngoài phạm vi.
- Kiểm tra định kỳ khả năng export dữ liệu và hiệu quả hạn chế egress.

Ranh giới này phụ thuộc **quy định dữ liệu thực tế của tổ chức**; không tự chọn region hoặc thời hạn lưu giữ tùy tiện.

## 15. Guardrail trong golden path: bảo vệ mặc định, ngoại lệ có trách nhiệm

Nếu nền tảng chỉ đưa ra tài liệu “không được mount Docker socket”, developer có thể vẫn phải tự chỉnh Pod. Guardrail nên là **cấu hình thực thi ở template/provisioner/admission/CI** và có kiểm tra.

### 15.1. Hợp đồng profile môi trường

Một IDP có thể định nghĩa profile:

~~~yaml
# Schema giả định của nền tảng, KHÔNG phải API mặc định của Backstage.
apiVersion: platform.example/v1
kind: DevelopmentSecurityProfile
metadata:
  name: node-api-standard
  version: "2026.12"
spec:
  trustTier: internal-candidate
  execution:
    mode: remote-sandbox
    runAsNonRoot: true
    privileged: false
    hostSocketMountsAllowed: false
  network:
    defaultDenyIngress: true
    defaultDenyEgress: true
    approvedDestinations:
      - git-internal
      - registry-readonly
      - postgres-dev-binding
  data:
    allowedClassification:
      - synthetic
      - internal
    productionDatasetCopyAllowed: false
  identity:
    sharedAdminSecretAllowed: false
    workspaceScopedCredentials: true
  lifecycle:
    ownerRequired: true
    maxLifetimeHours: 72
    cleanupVerificationRequired: true
~~~

Đây là **contract minh họa**. Ghi `defaultDenyEgress: true` vào YAML không tự cấu hình CNI hoặc proxy; platform team phải ánh xạ thành policy runtime, đánh giá hiệu lực và từ chối provisioning khi guardrail quan trọng không thể thực thi.

### 15.2. Self-service API phải là điểm kiểm soát

Khi developer chọn `Create workspace`:

1. Xác minh user và repo/project permissions.
2. Xác định **trust tier** từ dữ liệu đáng tin: PR source/event, repo policy, branch protection, project classification.
3. Resolve data classification, region, profile/toolchain và resource dependencies.
4. Áp policy cho image, runtime class, privilege, network, secrets, quota và TTL.
5. Provision qua **control plane identity** có quyền riêng, không chuyển admin credential cho workspace.
6. Tạo/access identity per workspace và rule cần thiết cho binding.
7. Chạy acceptance tests về isolation, connectivity, login và workload readiness.
8. Chỉ báo READY khi các điều kiện cốt lõi được kiểm chứng, ghi policy version và audit.

Nếu profile chưa hỗ trợ network policy trên một cluster, **không im lặng tạo workspace với egress mở rộng rồi báo compliant**. Có thể chuyển sang profile/cluster được hỗ trợ hoặc trả trạng thái bị chặn với hướng xử lý.

### 15.3. Ví dụ yêu cầu và phản hồi API

Đây là **endpoint riêng giả định của IDP**, không phải API Backstage hoặc Kubernetes:

~~~http
POST /platform/v1/dev-workspaces
Authorization: Bearer <short-lived-user-token>
Idempotency-Key: workspace-request-unique
Content-Type: application/json

{
  "catalogRef": "component:default/checkout-api",
  "repositoryId": "scm-repo-415",
  "ref": "refs/heads/feature/checkout-validation",
  "profile": "node-api-standard@2026.12",
  "resourceClass": "medium",
  "region": "approved-dev-region"
}
~~~

Response bất đồng bộ:

~~~json
{
  "operationId": "workspace-op-562",
  "workspaceId": "ws-174",
  "state": "VALIDATING",
  "policyRevision": "dev-sec-policy-2026-12",
  "statusUrl": "/platform/v1/dev-workspaces/ws-174"
}
~~~

**Không nhận `trustTier` hoặc `adminAccess` từ client như quyền đã được xác minh.** Policy phải dựa trên nguồn đáng tin. HTTP 202 chỉ nghĩa là request được chấp nhận xử lý; không chứng minh workspace đã cô lập đúng. Backend phải có idempotency, operation checkpoints, trạng thái lỗi và cleanup khi cấp phát thất bại.

### 15.4. Ngoại lệ có thời hạn

Một dự án legacy cần trình debugger đặc biệt, build privileged hoặc kết nối tới API ngoài allowlist có thể xin exception:

| Trường | Điều kiện tối thiểu |
|---|---|
| **Requester/owner** | Principal và team chịu trách nhiệm |
| **Resource/scope** | Repo, workspace, network destination và quyền cụ thể |
| **Lý do kỹ thuật** | Vì sao đường mặc định chưa hỗ trợ |
| **Rủi ro và biện pháp** | Threat assessment, isolation bổ sung, giám sát |
| **Approver** | Người có thẩm quyền theo rủi ro |
| **TTL/expiry** | Hạn quyền và ngày review |
| **Audit** | Operation ID, policy version và logs đã lọc secret |
| **Kế hoạch bỏ ngoại lệ** | Migration hoặc profile cải tiến |

Nếu nhiều team cần cùng ngoại lệ, đó là dữ liệu sản phẩm cho platform team: hãy bổ sung một **supported profile riêng** nếu có thể duy trì an toàn, thay vì để các dự án tự tắt policy.

## 16. Kiểm tra khả năng cô lập: đo bằng hành vi thực, không chỉ bằng manifest

Một bộ kiểm thử dành cho platform team nên gồm:

### 16.1. Kiểm tra tĩnh trước khi cấp môi trường

- Không có `privileged`, `hostPath` hoặc mount host socket trái policy.
- Image/extension từ nguồn được phép, phiên bản và provenance phù hợp.
- Pod SecurityContext, service account và token mounting theo profile.
- Network defaults, namespace labels và exception mappings chính xác.
- Không cấp production secrets cho test profile.
- Dataset classification và region tuân thủ chính sách.
- Volume/resources có owner, TTL và cleanup mapping.

Đây là lớp **configuration/policy validation**. Nó không đủ để kết luận runtime thực sự enforce.

### 16.2. Kiểm thử động dương và âm

| Phép thử | Kết quả cần đạt | Ý nghĩa |
|---|---|---|
| Developer đúng quyền mở IDE của mình | PASS | SSO/gateway chính xác |
| Developer khác mở workspace đó | DENY | Không lộ phiên khác |
| App truy cập PostgreSQL sandbox được binding | PASS | Golden path vẫn dùng được |
| App truy cập database tenant khác | DENY | Data/network isolation |
| Workspace gọi production endpoint | DENY | Không vượt môi trường |
| Workspace gửi request tới metadata/control-plane endpoint không cần | DENY | Hạn khả năng lấy quyền nền tảng |
| PR job chưa review xin cloud release role | DENY | Trust policy phân biệt nguồn mã |
| Job untrusted ghi vào cache trusted | DENY/ISOLATE | Không poison build artifacts |
| Workspace không được sửa Pod labels để mở network | DENY | Policy không tự bypass |
| Workspace delete xong vẫn dùng credential cũ | DENY hoặc xác định rõ cửa sổ TTL còn lại | Thu hồi có bằng chứng |

Đây là **kịch bản test có kiểm soát** trên sandbox được phép, không phải chỉ dẫn thử xâm nhập tùy tiện vào mạng công ty. Phép thử âm cần xác nhận đúng mục tiêu; lỗi DNS hoặc service down không tự chứng minh policy đã chặn.

### 16.3. Khi nào phải báo BLOCKED hoặc UNKNOWN?

Một workspace không nên được đánh dấu `SECURE/READY` nếu:

- CNI không enforce default-deny mà policy yêu cầu.
- Workspace pod có quyền `cluster-admin` ngoài thiết kế.
- Volume của tenant khác bị mount nhầm.
- Secret broker không xác minh workspace identity.
- Data region không hợp lệ.
- Kiểm thử isolation quan trọng thất bại hoặc không thể thực hiện.

Nếu nguyên nhân là thiếu kết nối tới nguồn xác minh, báo **UNKNOWN/DEGRADED** và theo chính sách quyết định chặn hay hạn tính năng; không tự chuyển sang allow-all.

## 17. Quan sát, phát hiện bất thường và phản ứng sự cố

Mục tiêu của observability không phải xem mọi lệnh developer gõ. Nền tảng cần đủ tín hiệu để **xác minh guardrail đang hiệu lực, phát hiện vượt ranh giới và điều tra sự cố**, đồng thời tôn trọng quyền riêng tư và hạn chế lưu source/data không cần thiết.

### 17.1. Các nhóm tín hiệu hữu ích

| Nhóm | Ví dụ telemetry | Cần bảo vệ |
|---|---|---|
| **Workspace lifecycle** | Created/Ready/Suspended/Deleted, owner ID, profile revision, region | Tên repository/branch private và metadata cá nhân |
| **Policy decisions** | Allow/deny, rule ID, version, trust tier, exception expiry | Không log credentials hoặc dữ liệu mật |
| **Network enforcement** | Egress denied, endpoint class, flow counts, destination type | Không thu payload tùy tiện hoặc IP cá nhân ngoài mục đích |
| **Identity/session** | Token issuance, resource scope, revoke outcomes, abnormal auth | Không lưu raw access token, JWT hoặc password |
| **Container/VM runtime** | Privilege requests, host mount attempts, process anomalies | Không phát tán source trong process arguments |
| **Storage/data access** | Volume mount authorization, bucket access denied, export audit | Data classification và path nhạy cảm |
| **Build/CI** | Untrusted vs trusted job context, cache provenance, artifact signature | Không xuất secret qua build logs |
| **Resource cleanup** | Workspace → PVC/network/role/binding mapping, orphan count | Retention và thông tin tenant |
| **Developer experience** | Bootstrap failure, time-to-first-test, policy-denied task, support ticket | Tránh giám sát nội dung công việc cá nhân |

**Tỷ lệ policy denial cao không nhất thiết có nghĩa nền tảng an toàn hoặc developer có ý đồ xấu.** Nó có thể đến từ template cấu hình sai, policy không mô tả đủ registry cần thiết hoặc mạng bị sự cố. Cần kết hợp incident data và hành trình thực tế.

### 17.2. Audit từ yêu cầu đến tác động

Một sự kiện đáng điều tra nên có thể lần theo:

~~~text
request_id / operation_id
  -> authenticated principal
  -> canonical repository / component ref
  -> workspace / CI job identity
  -> security profile + policy revision
  -> approved resource bindings
  -> decision allow/deny + enforcement result
  -> resource access outcome
  -> credential expiration/revocation
  -> cleanup/retention outcome
~~~

Các ID phải được kiểm soát theo ACL/tenant. Không dùng raw token làm correlation ID. Một policy quyết định deny ở portal không đủ làm bằng chứng resource đã chặn nếu thực tế còn một kênh truy cập khác.

### 17.3. Triage ưu tiên điều gì?

Khi phát hiện truy cập ngoài phạm vi:

1. **Giữ bằng chứng vừa đủ và an toàn:** operation IDs, time, policy, sanitized logs, resource IDs.
2. **Giới hạn đường tác động** theo quyền được ủy quyền: revoke lease, chặn route, suspend workspace hoặc cô lập runner khi cần.
3. **Xác định scope:** dữ liệu nào có thể bị đọc/sửa, có cross-tenant hay production impact không?
4. **Đánh giá credential:** token, service account, registry access, SSH/session và secrets có bị lộ không.
5. **Khắc phục nguồn:** policy sai, mount host socket, untrusted code, shared cache, image cũ hoặc sai data classification.
6. **Khôi phục có kiểm chứng:** thay token, tạo workspace/image sạch, test negative paths.
7. **Hậu kiểm:** sự kiện, nguyên nhân, người chịu trách nhiệm, bổ sung kiểm thử regression và hướng cải thiện trải nghiệm.

Quy trình incident phải tuân thủ quyền và bảo toàn chứng cứ phù hợp; không xóa toàn bộ workspace ngay theo phản xạ nếu điều đó làm mất dữ liệu cần thiết để điều tra, trừ khi yêu cầu khẩn cấp và policy cho phép.

## 18. Runbook theo các tình huống thực tế

### 18.1. Dev Container yêu cầu mount Docker socket của host

**Triệu chứng:** project template hoặc README yêu cầu `-v /var/run/docker.sock:/var/run/docker.sock` để chạy integration tests.

**Nguy cơ:** process có thể sử dụng Docker API của host để tạo container, mount volumes và tiếp cận tài nguyên ngoài ranh giới project. Trên nhiều cấu hình, quyền này gần với đặc quyền host.

**Runbook:**

1. Xác minh tác vụ thực sự cần container engine hay chỉ cần một database/queue thử nghiệm.
2. Nếu chỉ cần dependency, dùng service provisioner/Compose riêng có kiểm soát.
3. Nếu cần build/test containerized, đánh giá rootless builder hoặc remote/VM sandbox profile được quản trị.
4. Nếu dùng privileged exception, ràng buộc user/team/project, node/VM, TTL, audit và review.
5. Không thêm mount host socket vào **golden path mặc định** chỉ để giải quyết một lỗi setup cá biệt.

**Không làm:** bỏ kiểm soát `privileged` hoặc mount host filesystem cho toàn bộ user của portal.

### 18.2. Workspace truy cập được database của tenant khác

**Triệu chứng:** developer A vô tình hoặc qua test đọc được record trong sandbox B.

**Runbook:**

1. Giới hạn phạm vi truy cập theo policy và cân nhắc cô lập workspace/resource liên quan.
2. Kiểm tra binding scope, DB user/role, schema/prefix/row-level policy và network.
3. Xác minh không dùng chung credential admin hoặc service account có quyền rộng.
4. Xác định dữ liệu đã bị truy cập và yêu cầu xử lý theo data classification/incident policy.
5. Sửa IAM/ACL hoặc cách cấp resource, rotate/revoke credential nếu cần.
6. Chạy negative test từ principal A tới B và ngược lại; chỉ đóng sự cố khi kết quả xác minh đạt.

**Không làm:** chỉ đổi tên schema hoặc database mà giữ nguyên quyền truy cập chung.

### 18.3. NetworkPolicy có trong Git nhưng workspace vẫn ra Internet

**Triệu chứng:** manifest default-deny được merge, nhưng test egress từ Pod vẫn truy cập một endpoint không được phép.

**Runbook:**

1. Xác minh namespace, Pod labels và các policy khác cùng chọn Pod.
2. Kiểm tra CNI có hỗ trợ/enforce NetworkPolicy và phiên bản đang chạy.
3. Kiểm tra hostNetwork, node/metadata paths, IPv6, DNS cache và proxy/gateway routing.
4. Xem chính sách `to` selectors có rộng bất ngờ do cấu trúc YAML không.
5. Xác minh bài test từ đúng Pod/namespace, không phải từ laptop hoặc control-plane host.
6. Nếu guardrail bắt buộc không enforce, **chặn/suspend profile liên quan** theo policy và sửa thay vì báo compliant.
7. Sau remediation, chạy cả positive test tới registry/dev DB và negative test tới endpoint bị cấm.

**Không làm:** suy ra “bảo mật đúng” chỉ vì Kubernetes API chấp nhận object NetworkPolicy.

### 18.4. CI PR từ fork cố truy cập cloud role

**Triệu chứng:** một job untrusted có thể xin OIDC token hoặc tìm thấy cloud key trong variables.

**Runbook:**

1. Xác định job/event/ref/repo và trust tier được sử dụng thực tế.
2. Kiểm tra cloud trust policy, issuer, audience, subject và role permissions.
3. Ngăn job untrusted nhận privileged secret hoặc role session; phân tách workflow.
4. Rà soát runner, artifacts, caches và logs có thể bị tiếp xúc.
5. Kiểm tra quyền ghi vào protected branch, release artifacts và deployment workflow.
6. Thực thi lại test trong sandbox với policy chặt để xác nhận job không xin được quyền vượt scope.

**Không làm:** nới trust policy để mọi PR pass, hoặc chỉ rút ngắn TTL của một cloud admin role quá rộng.

### 18.5. Registry dependency cài được nhưng package script tìm thấy token

**Triệu chứng:** security test phát hiện một post-install script đọc được credential registry/cloud của user.

**Runbook:**

1. Chặn hoặc cô lập package/script nghi vấn, xem độ tin cậy nguồn và integrity.
2. Xác định credential nào có thể đọc được, scope/TTL và log/artifact có chứa token không.
3. Revoke/rotate credential theo mức rủi ro; kiểm tra truy cập bất thường.
4. Chuyển build/install sang sandbox có quyền tối thiểu, không host credential mount.
5. Review lockfile, package provenance và code changes.
6. Bổ sung regression test cho package installation và credential isolation.

**Không làm:** tin rằng lockfile đã bảo đảm script không thể chạy mã độc; lockfile giúp xác định dependency, không phải biên quyền runtime.

### 18.6. Workspace chứa dữ liệu nhạy cảm đã bị xuất ra ngoài

**Triệu chứng:** logs/egress telemetry hoặc báo cáo user cho thấy dữ liệu restricted xuất qua IDE download, API hoặc artifact.

**Runbook:**

1. Kích hoạt quy trình xử lý dữ liệu/sự cố theo chính sách tổ chức.
2. Giới hạn thêm đường egress hoặc cô lập workspace theo phạm vi được ủy quyền.
3. Xác định nguồn dataset, principal, đường đi, region và nơi nhận dữ liệu.
4. Đánh giá artifacts, logs, backups, shared links và credential liên quan.
5. Thực hiện xóa/thu hồi nơi đã nhận nếu quyền và quy định cho phép; không tự xóa chứng cứ cần thiết.
6. Cập nhật classification, admission checks, egress/DLP controls và quyền data export.
7. Test lại với dataset synthetic để bảo đảm luồng hợp lệ vẫn hoạt động.

**Không làm:** khẳng định “không thể lộ vì workspace ở private subnet” khi còn đường download, copy hoặc artifact upload.

### 18.7. Workspace đã xóa nhưng volume/credential còn tồn tại

**Triệu chứng:** portal hiển thị `DELETED`, nhưng cloud inventory còn PVC, bucket hoặc service account có quyền cũ.

**Runbook:**

1. Tra workspace ID → volume/secret lease/network binding/provider resource IDs.
2. Phân biệt dữ liệu được giữ hợp lệ theo retention với tài nguyên mồ côi.
3. Revoke session/credential hoặc chặn truy cập theo khả năng nguồn.
4. Dọn resource theo đúng **resource ID và owner mapping**, không xóa theo tiền tố tên.
5. Xác minh provider/control-plane thực tế và cập nhật operation status.
6. Tạo alert reconciliation nếu cleanup vượt thời hạn.

**Không làm:** coi trạng thái record trong IDP là bằng chứng xóa thành công ở mọi provider.

### 18.8. Môi trường an toàn nhưng developer không chạy được test

**Triệu chứng:** policy chặn package index hoặc test DB cần thiết và task setup bị fail.

**Runbook:**

1. Xác định project profile, trust tier, network rule và resource binding.
2. Phân biệt deny **đúng chính sách** với việc profile chưa liệt kê dependency hợp lệ.
3. Nếu hợp lệ, bổ sung allow rule có phạm vi nhỏ qua review, không mở Internet toàn bộ.
4. Nếu không hợp lệ, cung cấp mock, mirror hoặc sandbox khác có cùng capability.
5. Cập nhật doctor, docs và template để developer có remediation cụ thể.
6. Đo time-to-first-test và số ticket lặp lại sau thay đổi.

**Không làm:** chuyển toàn bộ profile sang `allow-all egress` hoặc cấp admin token để giải quyết một dependency.

## 19. Đo chất lượng cô lập cùng hiệu quả công việc

Một IDP chỉ đo số workspace được tạo sẽ bỏ qua cả độ an toàn lẫn trải nghiệm. Cần đo ba nhóm: **guardrail enforcement, resource hygiene, developer task success**.

| KPI | Định nghĩa đề xuất | Mục đích |
|---|---|---|
| **Isolation acceptance pass rate** | Workspace/profile đạt toàn bộ test isolation bắt buộc / tổng lần kiểm tra hợp lệ | Guardrail có enforce thực tế không |
| **Cross-tenant access test success (deny)** | Số negative tests bị chặn đúng / tổng negative tests hợp lệ | Tách data và network có hiệu quả |
| **Untrusted job privilege exposure** | Job untrusted có access vượt policy / tổng job được đánh giá | Rủi ro trust boundary |
| **Privileged exception backlog** | Số ngoại lệ còn active/quá hạn theo risk | Nợ bảo mật và đường migration |
| **Secret exposure incidents** | Sự cố rò token qua repo/log/image/cache theo kỳ | Chất lượng secret handling |
| **Egress violation attempts** | Lượt bị chặn/không được chặn theo rule, có phân loại | Phát hiện policy thiếu hoặc hành vi bất thường |
| **Data classification compliance** | Workspace đúng vùng/dataset policy / tổng workspace thuộc diện đo | Bảo vệ dữ liệu |
| **Credential revocation latency** | Từ revoke request đến khi resource từ chối quyền theo thiết kế | Cửa sổ quyền tồn dư |
| **Orphaned resource rate** | PVC/role/network binding còn tồn tại trái policy / resource phải cleanup | Vòng đời và chi phí |
| **Bootstrap success rate** | Môi trường đạt setup/doctor/smoke checks / tổng lần tạo hợp lệ | Bảo mật không làm gãy golden path |
| **Time-to-first-productive-task** | Từ chọn profile đến khi chạy test/sửa code thành công | Trải nghiệm thực tế |
| **Policy-denied task remediation time** | Từ lỗi deny đến khi có giải pháp hợp lệ | Mức ma sát do policy |
| **Workspace stability** | Phiên không lỗi IDE/network ngoài ý muốn / tổng phiên hợp lệ | Reliability và usability |
| **Developer task completion** | Tác vụ thực hành hoàn thành không cần can thiệp / tổng tác vụ thử | Sản phẩm có giúp developer làm việc |

### 19.1. Ví dụ đánh giá pilot

Giả sử một pilot có **120 workspace được tạo hợp lệ**. Trong số đó:

- **108 workspace** vượt toàn bộ test isolation bắt buộc và có thể chạy smoke test.
- **7 workspace** bị chặn đúng vì cấu hình policy/region không phù hợp.
- **5 workspace** lỗi bootstrap hoặc enforcement, cần sửa platform.

Nếu **chỉ 108 workspace** đạt cả **an toàn và khả dụng**:

~~~text
Safe-and-usable workspace rate = 108 / 120 × 100% = 90%
Correctly blocked requests     =   7 / 120 × 100% ≈ 5.8%
Platform remediation needed    =   5 / 120 × 100% ≈ 4.2%
~~~

Các số là **ví dụ minh họa**. Khi báo cáo chính thức, cần phân biệt request đã bị policy từ chối trước provisioning với workspace đã tạo; không được đổi mẫu số giữa các kỳ để làm đẹp tỷ lệ. Một yêu cầu bị từ chối đúng policy là **sự kiện bảo vệ hợp lệ**, nhưng Developer Experience vẫn cần có giải thích hoặc đường thay thế.

### 19.2. Chất lượng số đo và quyền riêng tư

- Đo theo project type, region, trust tier, local/remote/CI, OS/architecture và profile version.
- Phân biệt P50/P95 startup và thời gian developer thực sự hoàn thành nhiệm vụ.
- Không ghi keypress, clipboard, source code hoặc lịch sử terminal tùy tiện để “đo năng suất”.
- Các chỉ số incident nhỏ có thể cần số tuyệt đối và đánh giá định tính, không chỉ tỷ lệ.
- Không suy giảm an toàn dựa trên việc “không thấy alert”; có thể vì test/telemetry chưa bao phủ.
- Đánh giá biến đổi: policy mới có chặn đường tấn công được chứng minh **và** còn cho workflow hợp lệ chạy không?

### 19.3. Một bảng scorecard mẫu

| Mục | PASS khi | Hướng sửa |
|---|---|---|
| **No privileged runtime** | Pod/image phù hợp security profile, enforcement được test | Sửa template/runtime hoặc dùng sandbox profile khác |
| **No shared admin credential** | Workspace identity có scope/TTL đúng | Chuyển sang broker/workload identity |
| **Data region approved** | Workspace, volume, logs và sandbox đúng vùng được duyệt | Di chuyển hoặc đổi profile |
| **Egress minimal** | Negative tests chặn endpoint ngoài policy | Sửa policy/CNI/proxy |
| **Tenant storage isolated** | Không mount/đọc volume khác tenant | Sửa storage IAM/ACL và mapping |
| **Untrusted CI isolated** | PR test không nhận privileged role/cache | Phân tách workflow/runner |
| **Cleanup verified** | Volumes/leases/network resources được xử lý đúng | Bổ sung reconciliation và audit |
| **Task usable** | Developer chạy setup/test và sửa lỗi qua docs | Cải thiện golden path/doctor |

Scorecard có ích để hướng dẫn cải thiện, **không thay thế kiểm thử runtime**. Một ô PASS trên portal không đủ bằng chứng nếu test đã quá hạn hoặc policy nguồn không còn đồng bộ.

## 20. Lộ trình triển khai cho platform team

### Giai đoạn 1 — Hiểu phạm vi và phân loại rủi ro

1. Khảo sát những project type, thiết bị, workspace và CI workflows được sử dụng nhiều nhất.
2. Liệt kê các loại dữ liệu: synthetic, internal, restricted; các region/luồng xuất dữ liệu được phép.
3. Xác định nguồn mã chưa tin cậy: fork PR, package installers, editor extensions, code generation, scripts.
4. Lập trust boundaries và các đường có thể có privileged credentials.
5. Đo baseline: setup time, số token dùng chung, policy exceptions, cross-tenant negative tests.

### Giai đoạn 2 — Xây một golden path an toàn theo project type

1. Tạo profile có version, owner và support matrix cho một loại dự án phổ biến.
2. Cung cấp local Dev Container với toolchain/lockfile và dữ liệu tổng hợp, không mount host credential quá rộng.
3. Cung cấp remote workspace có per-workspace identity, quota và policy network/storage.
4. Thêm CI jobs riêng cho untrusted PR và release, không truyền token/caches có đặc quyền.
5. Chạy positive smoke tests và negative isolation tests trước khi báo READY.

### Giai đoạn 3 — Kết nối với IDP

1. Service catalog chứa Component/owner/docs và dependency logic; **không lưu raw secret**.
2. Template chọn security profile phù hợp project type và data classification.
3. Self-service API kiểm tra permissions, trust tier, region, quota và expiry.
4. Provisioner tạo workspace/sandbox binding có resource IDs, network/identity guardrails.
5. Portal hiển thị trạng thái enforcement, lỗi cụ thể và hành động hợp lệ.
6. Vận hành có audit, token revocation, resource cleanup và support runbook.

### Giai đoạn 4 — Vận hành và mở rộng

1. Kiểm tra định kỳ cấu hình và policy enforcement sau nâng CNI, cluster, image hoặc broker.
2. Theo dõi CVE/base image, cập nhật profile qua PR/rollout có khả năng rollback.
3. Kiểm tra offboarding, rotate/revoke và workspace deletion.
4. Đo safe-and-usable rate, time-to-first-test, policy exception age, orphan cost và user feedback.
5. Mở rộng thêm profile cho Java/Python/Go/IaC, GPU, build containers hoặc dữ liệu hạn chế dựa trên nhu cầu thực.

### 20.1. Một MVP có đủ giá trị

MVP không cần triển khai mọi sản phẩm bảo mật hoặc môi trường VM ngay:

- Một supported project type với **synthetic fixture** và data classification rõ.
- Local hoặc remote profile có **không privileged, không shared admin token**.
- Private IDE/preview access và egress hạn chế theo những dependency cần.
- Resource owner, TTL, workspace-scoped identity và cleanup.
- CI untrusted/trusted workflows tách biệt.
- Doctor và phép thử dương/âm, có đường sửa lỗi dễ hiểu.
- Dashboard tối thiểu về bootstrap success, policy enforcement và ticket phát sinh.

Một MVP làm tốt những ranh giới cơ bản có giá trị hơn dashboard “secure” đẹp mắt nhưng không có ai xác minh egress hoặc credential tại resource.

## 21. Bài tập tình huống: bảo vệ môi trường checkout-api

**Bối cảnh:** một doanh nghiệp có 160 developer trên Linux, macOS ARM64 và Windows/WSL2. Developer xây TypeScript API, Java worker và Python data pipeline. Công ty có:

- **Developer Portal** cho phép tạo local Dev Container hoặc remote Kubernetes workspace.
- **Source control và package registry private**; CI build từ pull request trong và ngoài tổ chức.
- **PostgreSQL dev**: một số database per-workspace, một số resource dùng chung.
- **Production DB và dữ liệu khách hàng** ở region có chính sách hạn chế nghiêm ngặt.
- **Remote IDE gateway** và build cache chia sẻ.
- **Cloud role** hiện đang được một vài CI jobs dùng để upload artifacts.

Platform team phát hiện:

1. Một Dev Container template mount host Docker socket để chạy Testcontainers.
2. Một remote workspace có `privileged: true` và service-account token mặc định.
3. NetworkPolicy ghi default-deny nhưng workspace vẫn truy cập được một public endpoint chưa được cấp phép.
4. PR từ fork chạy script `postinstall` và có khả năng ghi cache mà protected release job sử dụng.
5. Một nhóm sao chép production DB dump về laptop để debug.
6. Một workspace đã delete nhưng vẫn còn PVC và cloud credential có hiệu lực.

### Yêu cầu

1. **Threat model:** liệt kê tài sản, principal, attack surfaces, trust boundaries và hậu quả lớn nhất cho sáu phát hiện trên.
2. **Phân loại dữ liệu:** đề xuất synthetic fixtures, data classification, region và policy cho việc debug lỗi dữ liệu nhạy cảm.
3. **Phân lớp thực thi:** chọn sandbox nào cho untrusted PR, approved internal code và privileged provisioning; giải thích vì sao container thường không nhất thiết đủ.
4. **Network topology:** vẽ đường IDE gateway, workspace, Git/registry, DB sandbox và control plane; chỉ ra ingress/egress phải có.
5. **Kubernetes security:** đề xuất tối thiểu năm Pod hardening controls và nêu giới hạn của mỗi nhóm.
6. **NetworkPolicy:** giải thích vì sao YAML default-deny có thể không chặn Internet, và thiết kế positive/negative verification.
7. **Credential:** tách human SSO, workspace identity, CI job identity, cloud role và database role; tránh một admin secret chung.
8. **CI:** phân biệt fork PR validation và protected release workflow, đề xuất cách ngăn cache/artifact poisoning.
9. **Data storage:** lập quy tắc cho PVC, dev DB, object storage, logs, snapshots và data retention khi workspace suspend/delete.
10. **Resource lifecycle:** thiết kế mapping workspace ID → PVC/lease/network/binding/provider IDs và runbook cleanup không xóa nhầm.
11. **Policy exceptions:** một dự án Java thật sự cần containerized integration tests; hãy chọn hướng thay host Docker socket không kiểm soát.
12. **Measurement:** nêu ba KPI an toàn, ba KPI Developer Experience, định nghĩa mẫu số và cách báo cáo theo project/region/trust tier.
13. **Acceptance tests:** viết ít nhất bốn test dương để chứng minh dự án chạy được và sáu test âm để chứng minh ranh giới không bị vượt.

### Gợi ý lời giải

**Phát hiện 1:** Docker socket của host có rủi ro quyền cao. Có thể cấp build/test service hoặc VM sandbox riêng thay vì mount socket vào mọi project.

**Phát hiện 2:** Chuyển remote workspace về non-root, hạn privilege/capabilities, không tự mount service-account token, thêm quota và network/volume identity riêng.

**Phát hiện 3:** Kiểm tra CNI, policy selectors và rule khác, NodeLocal DNS/host routes, proxy egress, test từ process thực tế. Không suy từ API object tồn tại.

**Phát hiện 4:** PR từ fork không được nhận release secret/role; cô lập runner/cache và xây artifact đáng tin từ protected source sau kiểm tra.

**Phát hiện 5:** Không copy production dataset về laptop khi policy không cho; dùng synthetic fixture hoặc remote data sandbox trong region được duyệt, kiểm soát export/logs.

**Phát hiện 6:** Dùng workspace/resource IDs, revoke credential, kiểm tra retention, cleanup PVC và network rules, chỉ báo deleted sau verification.

KPI có thể bao gồm negative isolation pass rate, residual privileges, orphaned resource count, bootstrap success, time-to-first-productive-task và policy-denied remediation time. Nên đo cả **khả năng bảo vệ** lẫn **khả năng developer làm việc**, không biến bảo mật thành lý do để mọi thao tác phải chờ ticket thủ công.

### Bảng đánh giá bài làm

| Tiêu chí | Đạt khi |
|---|---|
| **Ranh giới rõ** | Phân biệt local, remote, CI, control plane, resource và data boundaries |
| **Không nhầm kiểm soát** | Không coi container, namespace hoặc NetworkPolicy riêng lẻ là bảo đảm tuyệt đối |
| **Thực thi quyền đúng** | Human/workload identity và data ACL được kiểm tra ở nguồn |
| **Phép thử có bằng chứng** | Positive và negative tests từ đúng process/tenant |
| **Vòng đời an toàn** | Có TTL, cleanup, revoke, retention và xử lý lỗi từng phần |
| **Đường làm việc hợp lệ** | Có Dev Container/remote/CI golden path cho tác vụ thực |
| **Vận hành được** | Owner, runbook, policy version, audit, support và KPI rõ |

## 22. Câu hỏi tự kiểm tra

1. Vì sao một repository được mở trong Dev Container vẫn có thể gây rủi ro cho laptop host?
2. Trong bối cảnh này, “mã chưa tin cậy” có nhất thiết là mã độc đã được chứng minh không?
3. Ba trục dữ liệu, mạng và mã thực thi khác nhau thế nào? Hãy nêu trường hợp một trục không bảo vệ được trục khác.
4. Vì sao một namespace Kubernetes không tự là ranh giới security đầy đủ?
5. Một container chia sẻ host kernel khác VM/microVM ở điểm nào đối với threat model?
6. Một Pod có `runAsNonRoot` đã đủ để cho chạy fork PR có quyền truy cập dữ liệu nhạy cảm chưa?
7. Docker socket hoặc privileged container có thể làm thay đổi phạm vi quyền đến đâu?
8. Vì sao một database riêng theo schema có thể vẫn làm lộ dữ liệu khi SQL role quá rộng?
9. Synthetic fixture khác một bản production dump chỉ xóa tên khách hàng như thế nào?
10. Khi workspace suspend, có chắc access token và persistent volumes bị xóa không?
11. Vì sao private subnet không bảo đảm dữ liệu không bị xuất qua IDE download, logs hoặc artifact?
12. Cần phân biệt ingress IDE gateway với egress của workspace ở điểm nào?
13. Kubernetes NetworkPolicy tiêu chuẩn có thể lọc HTTP method/FQDN một cách mặc định không?
14. Vì sao hai NetworkPolicies cùng chọn một Pod có thể mở rộng lưu lượng được phép thay vì triệt tiêu nhau?
15. Nếu CNI không enforce policy, việc khai báo default deny mang lại giới hạn gì?
16. Những test dương và âm nào cần chạy trước khi báo một workspace `READY`?
17. Làm sao bảo vệ privileged release workflow khỏi mã PR chưa review?
18. CI OIDC federation có tự bảo đảm không thể cấp cloud admin role cho fork PR không?
19. Cache poisoning có thể ảnh hưởng trusted build như thế nào?
20. Vì sao credential ngắn hạn vẫn cần audience, scope, resource ACL và revocation design?
21. Khi một workspace delete nhưng còn PVC, cần tra cứu và dọn theo định danh nào?
22. Tại sao secret scanning và image scanning không thay thế runtime isolation?
23. Khi một profile an toàn nhưng chặn registry cần thiết, làm sao cải thiện DX mà không mở toàn bộ Internet?
24. Thế nào là một security exception có owner, hạn và phương án thay thế?
25. Chỉ số “tỷ lệ Pod Running” có thể che giấu những vấn đề gì về bảo mật và trải nghiệm?
26. Tại sao cần kiểm tra quyền từ hệ thống đích, thay vì chỉ tin trạng thái phê duyệt ở portal?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Untrusted code** | Mã chưa đáp ứng mức đánh giá đủ để nhận quyền của ngữ cảnh thực thi |
| **Threat model** | Mô tả tài sản, đối tượng, đường tấn công, ranh giới và cách giảm rủi ro |
| **Trust boundary** | Nơi dữ liệu/quyền/tính tin cậy thay đổi giữa các thành phần |
| **Sandbox** | Môi trường hạn chế khả năng của code/process |
| **Multi-tenant isolation** | Ngăn workload/người dùng này truy cập quyền/dữ liệu của người khác |
| **Ingress / egress** | Luồng mạng vào / ra khỏi một vùng thực thi |
| **Default deny** | Chỉ cho phép lưu lượng/hành động được mô tả rõ |
| **Kubernetes NetworkPolicy** | API diễn đạt chính sách mạng Pod theo selectors/IP/ports khi CNI hỗ trợ |
| **Pod SecurityContext** | Các thuộc tính của Pod/container ảnh hưởng danh tính process và quyền runtime |
| **Capability** | Quyền năng cụ thể mà process/principal có thể sử dụng |
| **Workload identity** | Danh tính cấp cho process/job/workspace |
| **Scoped credential** | Thông tin xác thực chỉ dùng được trong phạm vi tài nguyên/hành động/TTL |
| **Data classification** | Phân loại độ nhạy cảm và quy tắc xử lý dữ liệu |
| **DLP** | Các biện pháp giảm rò rỉ, xuất hoặc truy cập dữ liệu trái policy |
| **Cache poisoning** | Đưa nội dung không đáng tin vào cache/artifact mà ngữ cảnh đáng tin sẽ sử dụng |
| **Blast radius** | Quy mô tác động khi một lỗi/credential/process bị lạm dụng |
| **Golden path** | Quy trình được nền tảng hỗ trợ, có cấu hình và guardrail mặc định |

## Kết luận

**Cô lập dữ liệu, mạng và mã chưa tin cậy trong môi trường phát triển** không phải thao tác “bật Docker” hoặc “đặt Pod vào một namespace”. Cô lập hiệu quả bắt đầu bằng **threat model**, sau đó kết hợp **data classification và per-tenant access, network ingress/egress có chủ đích, runtime sandbox tương xứng rủi ro, workload identity/credential tối thiểu, policy enforcement và kiểm thử dương–âm**. Các vùng local, Dev Container, remote workspace và CI có nhu cầu khác nhau, nên không được tự động cấp chung network, secret hoặc đặc quyền chỉ vì cùng một repository.

Trong **Internal Developer Platform**, những nguyên tắc này phải trở thành **golden path có thể sử dụng thực tế**: service catalog dẫn tới đúng dự án và owner; template chọn profile an toàn; self-service API cấp workspace, dependency và quyền có kiểm soát; platform vận hành vòng đời và phát hiện sai lệch; developer có thông báo lỗi, đường sửa và môi trường đủ để hoàn thành task. Chất lượng được chứng minh bằng cả **ranh giới không bị vượt** và **developer vẫn build, test, debug, tạo PR an toàn với ít ma sát**, chứ không bằng một badge cấu hình hay số lượng policy đã tạo.
