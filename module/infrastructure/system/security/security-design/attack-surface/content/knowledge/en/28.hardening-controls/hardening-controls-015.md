# Dependency patching

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dependency patching và vai trò của nó trong hardening controls và software supply chain.
- Inventory dependency trực tiếp, gián tiếp, OS package, runtime, base image, plugin, native library và firmware.
- Thu thập và xác minh advisory từ vendor, maintainer và nguồn vulnerability intelligence.
- Ưu tiên patch theo severity, exploit evidence, reachability, exposure, asset criticality và blast radius.
- Phân biệt patch, minor/major upgrade, backport, replacement và temporary mitigation.
- Quản lý lockfile, version pinning, package registry và dependency graph.
- Kiểm thử compatibility, security regression và deployment impact trước khi rollout.
- Thiết kế emergency patch process cho zero-day hoặc vulnerability đang bị khai thác.
- Rollout theo canary/staged deployment, rollback có kiểm soát và verify runtime artifact.
- Quản lý exception, residual risk, patch SLA và continuous monitoring.

## 1. Dependency patching là gì?

**Dependency patching** là quá trình cập nhật hoặc thay thế thành phần phần mềm để sửa lỗ hổng, lỗi bảo mật hoặc lỗi nghiêm trọng trong dependency mà hệ thống đang sử dụng. Dependency có thể là thư viện ứng dụng, framework, runtime, package hệ điều hành, native library, plugin, container base image, build tool, agent hoặc firmware.

Ứng dụng hiện đại phụ thuộc vào nhiều thành phần do bên ngoài phát triển. Một vulnerability trong dependency gián tiếp hoặc package hệ điều hành vẫn có thể ảnh hưởng ứng dụng dù đội phát triển không trực tiếp gọi API của thành phần đó. Vì vậy, patching cần dựa trên inventory thực tế của source, artifact và runtime.

Dependency patching là một phần của **hardening controls** vì nó loại bỏ hoặc giảm các weakness đã được xác định trong thành phần hệ thống. Quá trình không kết thúc khi merge pull request; cần build artifact mới, scan, ký, deploy và xác minh workload thực tế đang chạy phiên bản đã sửa.

### 1.1. Patch khác với rebuild

Rebuild tạo artifact mới từ input hiện có. Nếu dependency lockfile, base image và package source không thay đổi, rebuild có thể vẫn chứa vulnerability cũ. Patch phải thay đổi dependency hoặc áp dụng security fix đã xác minh.

### 1.2. Patch khác với mitigation

Patch sửa component hoặc chuyển sang bản đã sửa. Mitigation như disable feature, block route, isolate process hoặc WAF rule có thể giảm khả năng khai thác nhưng root cause vẫn tồn tại. Nếu chưa thể patch, cần ghi owner, expiry và residual risk.

### 1.3. Phạm vi dependency

Dependency không chỉ nằm trong package manifest. Nó có thể được vendored, static-linked, cài từ OS repository, đóng gói trong image, tải động lúc runtime hoặc do platform/vendor quản lý. Inventory phải bao phủ đúng artifact và deployment.

## 2. Inventory dependency và asset bị ảnh hưởng

Patching chỉ hiệu quả khi biết component nào đang được sử dụng và ở đâu.

### 2.1. Nhóm dependency

- Application package trực tiếp và gián tiếp.
- Framework, plugin và extension.
- Language runtime và application server.
- OS package, shared library và native dependency.
- Container base image và sidecar image.
- Compiler, build tool và CI runner image.
- Database engine, agent và appliance software.
- Firmware và embedded component.
- Vendor/managed service component theo shared responsibility.

### 2.2. Inventory fields

Với mỗi component, ghi:

- Name, version và package identifier.
- Supplier/publisher và source registry.
- Direct/transitive/vendored/native classification.
- Repository, service, image digest và environment.
- Dependency path và consumer.
- Runtime/build/test usage.
- Owner và business criticality.
- EOL/support lifecycle.
- SBOM, scan timestamp và advisory status.
- Remediation target version và patch deadline.

### 2.3. Artifact và runtime inventory

Manifest cho biết dependency được khai báo hoặc resolve trong build. Image scan và binary analysis giúp phát hiện package được đóng gói. Runtime inventory xác nhận artifact nào thực sự đang chạy. Không coi việc sửa manifest là bằng chứng production đã được patch.

### 2.4. Nhiều version của cùng component

Một hệ thống có thể chứa nhiều version trong bundle, plugin, sidecar hoặc dependency tree. Xác định từng version và consumer. Một package được cập nhật trong module chính không đảm bảo bản sao khác đã biến mất.

## 3. Advisory và vulnerability intelligence

Thông tin patch thường đến từ nhiều nguồn và có thể được cập nhật theo thời gian.

### 3.1. Nguồn advisory

- Vendor security advisory.
- Package maintainer và release notes.
- Linux distribution security tracker.
- CVE record và vulnerability database.
- Known Exploited Vulnerabilities catalog.
- Threat intelligence và exploit monitoring đáng tin cậy.
- SBOM/SCA platform và registry scanner.

### 3.2. Thông tin cần xác minh

- CVE/advisory ID và affected product.
- Affected version range.
- Fixed version hoặc backport release.
- Vulnerability class và điều kiện khai thác.
- Exploit availability hoặc evidence of exploitation.
- Workaround và mitigation do vendor xác nhận.
- Support status và end-of-life.
- Ngày phát hành, ngày cập nhật và nguồn.

### 3.3. Vendor backport

Distribution có thể backport security fix vào package version có số upstream thấp hơn. So sánh version đơn giản có thể tạo false positive. Đối chiếu package release, changelog và advisory của distribution/vendor.

### 3.4. Advisory thay đổi

Affected range, severity và exploit status có thể thay đổi khi nghiên cứu mới xuất hiện. Lưu timestamp và cập nhật finding; không coi kết quả scan cũ là trạng thái hiện tại.

## 4. Ưu tiên patch theo rủi ro

Không nên xử lý mọi dependency theo thứ tự version hoặc CVSS giảm dần.

### 4.1. Yếu tố ưu tiên

- CVSS severity và vector.
- EPSS hoặc exploit probability signal.
- KEV hoặc exploit đang hoạt động.
- Public exposure và reachable code path.
- Process privilege và data sensitivity.
- Asset criticality và blast radius.
- Availability của patch và compatibility.
- Số lượng service/image/environment bị ảnh hưởng.
- Khả năng mitigation và thời gian triển khai.

### 4.2. Bảng ưu tiên tham khảo

| Mức | Tình huống | Hướng xử lý |
|---|---|---|
| Khẩn cấp | KEV/exploit đang hoạt động, component public-facing hoặc quyền cao | Incident/change process, mitigate và patch ngay |
| Cao | Severity cao, reachable, xử lý input không tin cậy | Patch ngắn hạn, owner và deadline rõ |
| Trung bình | Có vulnerability nhưng exposure/reachability hạn chế | Lên lịch patch, test và theo dõi |
| Theo dõi | Chưa xác nhận affected condition hoặc component không còn trong artifact | Thu thập evidence và recheck |

SLA cụ thể cần theo policy tổ chức, legal requirement và incident evidence.

### 4.3. Không cộng điểm máy móc

CVSS, EPSS và KEV là tín hiệu khác nhau. Kết hợp chúng với exposure, reachability và business impact; không cộng điểm thành một con số giả định. Ghi rõ rationale và uncertainty.

### 4.4. Patch wave

Có thể chia patch wave theo criticality, environment, service family hoặc dependency owner. Ưu tiên các component dùng chung có thể ảnh hưởng nhiều sản phẩm, nhưng cần canary để tránh tạo outage diện rộng.

## 5. Xác minh patch source và artifact integrity

Patch từ nguồn không đáng tin có thể tạo thêm rủi ro supply chain.

### 5.1. Trusted source

Dùng vendor/maintainer hoặc package registry được tổ chức phê duyệt. Kiểm tra publisher, namespace, package identity và release channel. Tránh lấy binary từ mirror không rõ nguồn.

### 5.2. Integrity

Xác minh checksum, signature hoặc package metadata theo cơ chế của ecosystem. Không dùng checksum lấy từ cùng một nguồn không đáng tin làm bằng chứng độc lập.

### 5.3. Provenance

Ghi source repository, release version, build provenance, signer và artifact digest khi có. Với container, pin base image digest và promote cùng image digest đã được scan.

### 5.4. Registry controls

Giới hạn ai có thể publish, overwrite hoặc delete package. Dùng private proxy/mirror và audit thay đổi upstream khi phù hợp.

### 5.5. Không tự sửa version metadata

Không thay package version hoặc metadata chỉ để scanner ngừng báo finding. Nếu vendor backport, dùng advisory và evidence đúng cách để chứng minh fixed state.

## 6. Chọn patch, upgrade, backport hay replacement

Không phải mọi lỗ hổng đều có cùng cách xử lý.

### 6.1. Security patch

Patch thường sửa một lỗi cụ thể trong cùng nhánh phiên bản. Kiểm tra release note, fixed version và dependency constraints.

### 6.2. Minor/major upgrade

Minor hoặc major upgrade có thể bao gồm nhiều thay đổi API/behavior. Đánh giá breaking change, runtime requirement, schema migration và deprecation.

### 6.3. Backport

Dùng bản vá được vendor xác nhận cho nhánh được hỗ trợ khi chưa thể nâng major version. Ghi package release cụ thể và nguồn xác nhận.

### 6.4. Replace hoặc remove

Nếu component đã EOL, không có bản vá hoặc không còn cần, thay thế hoặc loại bỏ. Kiểm tra consumer, license, compatibility và migration path.

### 6.5. Temporary mitigation

Khi chưa thể patch, có thể tắt feature, giới hạn input, block route, isolate process hoặc hạn chế egress. Mitigation cần test, owner, expiry và kế hoạch patch.

## 7. Dependency graph và impact analysis

Nâng cấp một dependency có thể ảnh hưởng nhiều consumer hoặc kéo theo thay đổi khác.

### 7.1. Dependency path

Ghi package trực tiếp kéo component vào, version được resolve và các service sử dụng. Xác định dependency cha cần update hoặc có thể override an toàn.

### 7.2. Multiple version

Kiểm tra lockfile, resolved tree, bundled asset, native library và final artifact. Không kết luận patch hoàn tất khi một version dễ tổn thương vẫn còn được đóng gói hoặc load.

### 7.3. Shared dependency

Một thư viện phổ biến có thể xuất hiện trong nhiều service. Dùng SBOM và artifact inventory để xác định phạm vi, owner và rollout order.

### 7.4. Compatibility constraints

Kiểm tra runtime version, OS distribution, compiler, API contract, plugin và downstream consumer. Ghi dependency constraint khiến patch bị chặn.

### 7.5. Change impact

Đánh giá data migration, performance, configuration default, security behavior và rollback compatibility trước khi triển khai.

## 8. Lockfile, version pinning và package manager

Lockfile giúp build resolve dependency nhất quán, nhưng cần được cập nhật có kiểm soát.

### 8.1. Lockfile

Commit lockfile khi hệ sinh thái hỗ trợ. Sau patch, review diff để biết dependency tree và version gián tiếp thay đổi.

### 8.2. Version pinning

Pin version hoặc digest để reproducibility. Nhưng pin mà không có automated update sẽ giữ vulnerability lâu. Kết hợp pinning với advisory monitoring và patch cadence.

### 8.3. Automated update

Dependency bot có thể tạo pull request khi có bản vá. Review package source, changelog, lockfile diff, test và policy trước khi merge.

### 8.4. Override/resolution

Override dependency gián tiếp có thể là giải pháp tạm thời nhưng cần test compatibility, owner, reason và expiry. Loại bỏ override khi dependency cha đã được cập nhật.

### 8.5. Private registry

Dùng registry/mirror được quản lý. Kiểm soát namespace, upstream, publish permission và dependency confusion. Không để build resolve package từ nguồn không rõ.

## 9. OS package và container base image

Container image có thể chứa vulnerability ngoài application dependency.

### 9.1. OS package

Inventory package manager, OS release, libc, TLS library, shell, CA store và native library. Đối chiếu advisory của distribution vì có thể có backport.

### 9.2. Base image patching

Chọn base image được hỗ trợ và pin digest. Theo dõi update, rebuild application image và scan lại. Việc host node được patch không tự động sửa package nằm trong image.

### 9.3. Multi-stage build

Giữ compiler/build tool ở build stage nếu runtime không cần. Sau patch, kiểm tra final image không còn package dễ tổn thương hoặc secret trong layer.

### 9.4. Image promotion

Build một lần, scan/ký và promote cùng digest qua staging/production. Không rebuild riêng cho production bằng dependency hoặc base image khác.

### 9.5. Runtime verification

Đối chiếu image digest thực tế của workload với artifact đã patch. Kiểm tra old replica, sidecar, init container và rollback image còn tồn tại.

## 10. Runtime, framework và native library

Runtime và framework thường nằm sâu trong process và có thể ảnh hưởng nhiều route.

### 10.1. Language runtime

Theo dõi support lifecycle, security release và compatibility. Lập kế hoạch nâng runtime trước khi hết hỗ trợ.

### 10.2. Framework và application server

Kiểm tra affected feature, default configuration, plugin và extension. Patch có thể yêu cầu thay đổi config hoặc API usage.

### 10.3. Native library

Binary có thể link tĩnh hoặc động với thư viện native. Dùng SBOM, binary analysis và image scan để tìm component không xuất hiện trong manifest ngôn ngữ.

### 10.4. Plugin và extension

Inventory plugin, version, source và owner. Tắt hoặc thay plugin không còn duy trì. Kiểm tra plugin có được load ở runtime hay không.

### 10.5. Static linking và vendoring

Nếu component được vendored hoặc static-linked, cập nhật source/binary tương ứng và rebuild. Chỉ update package manager manifest có thể không thay đổi binary cuối.

## 11. Firmware, appliance và vendor dependency

Không phải mọi component đều có thể patch qua package manager.

### 11.1. Firmware và embedded

Ghi model, firmware version, vendor advisory, support lifecycle và maintenance window. Kiểm tra compatibility, recovery image và rollback capability.

### 11.2. Appliance và self-hosted product

Theo dõi release train, maintenance pack và vendor support. Kiểm tra upgrade path và backup trước khi áp dụng.

### 11.3. Managed service

Xác định phần nào do provider patch và phần nào customer quản lý như runtime config, client library, connector hoặc agent. Lấy evidence phù hợp từ provider.

### 11.4. Vendor patch evidence

Ghi advisory, version, maintenance date và asset bị ảnh hưởng. Không giả định vendor đã patch chỉ dựa vào thông báo chung nếu chưa xác minh service/region.

### 11.5. EOL

Nếu vendor không còn patch, lập kế hoạch replacement hoặc isolation. Exception cần owner, compensating control và deadline.

## 12. Patch automation trong CI/CD

Tự động hóa giúp giảm thời gian từ advisory tới remediation nhưng cần guardrail.

### 12.1. Pipeline stages

- Detect dependency/advisory.
- Resolve affected artifact và owner.
- Generate update PR.
- Run unit/integration/security test.
- Scan SBOM/image.
- Policy gate và approval.
- Build/sign artifact.
- Deploy canary/staged.
- Verify runtime digest.

### 12.2. Permission separation

Tách quyền bot update source, CI test, artifact publish, signing và production deploy. Pull request không tin cậy không nhận secret production.

### 12.3. Policy gate

Chặn release khi finding vượt policy, thiếu provenance hoặc artifact không được ký. Exception cần owner, scope và expiry.

### 12.4. Patch SLA

Đặt SLA theo severity, exploit evidence và asset criticality. Theo dõi time-to-triage, time-to-patch, time-to-deploy và overdue finding.

### 12.5. Automation failure

Nếu update bot, scanner hoặc registry unavailable, ghi rõ trạng thái và fallback. Không tự động đánh dấu patch complete khi pipeline chưa xác minh.

## 13. Compatibility và regression testing

Patch có thể sửa vulnerability nhưng làm thay đổi behavior hoặc tạo outage.

### 13.1. Test scope

- Unit và integration test.
- API/contract test.
- Data migration và schema compatibility.
- Performance/load test phù hợp.
- Authentication/authorization regression.
- Parser/input edge case.
- Startup, health check và rollback.
- Downstream compatibility.

### 13.2. Security regression

Kiểm tra vulnerability đã được xử lý, secure default còn hiệu lực và không xuất hiện bypass mới. Dùng test fixture an toàn, không khai thác production.

### 13.3. Test dependency consumer

Với dependency dùng chung, test các consumer quan trọng và version constraint. Không chỉ test package độc lập.

### 13.4. Performance và memory

Patch có thể thay đổi parser, crypto hoặc query performance. Theo dõi latency, CPU, memory, error rate và throughput.

### 13.5. Test evidence

Gắn test result với package version, artifact digest, build ID và environment. Không dùng kết quả của một build cho artifact khác.

## 14. Emergency patch và zero-day response

Một số vulnerability cần xử lý trước chu kỳ patch thông thường.

### 14.1. Kích hoạt emergency process

Kích hoạt khi có KEV, exploit hoạt động, vendor emergency advisory hoặc evidence exploitation trong môi trường. Xác định incident/change owner.

### 14.2. Xác định phạm vi nhanh

Dùng SBOM, image inventory, runtime inventory và dependency graph để tìm asset affected. Xác minh version và exposure.

### 14.3. Immediate mitigation

Nếu patch chưa sẵn sàng, giảm exposure, disable feature, block route, isolate component hoặc thu hẹp permission. Ghi residual risk và thời hạn.

### 14.4. Emergency testing

Dùng test tối thiểu nhưng đủ xác minh critical path, startup, authentication và data integrity. Có thể canary trong nhóm nhỏ trước khi mở rộng.

### 14.5. Communication

Thông báo owner, operations, security và business stakeholder theo incident/change process. Ghi thời điểm, quyết định và exception.

## 15. Staged rollout và deployment strategy

Triển khai theo giai đoạn giúp phát hiện regression sớm.

### 15.1. Rollout stages

- Development/test.
- Staging hoặc pre-production.
- Canary production.
- Nhóm workload/region đầu tiên.
- Mở rộng theo wave.
- Xác minh toàn bộ deployment.

### 15.2. Health signals

Theo dõi error rate, latency, restart, queue backlog, authentication failure, database connection và business KPI. Đặt stop condition trước rollout.

### 15.3. Deployment order

Cập nhật service theo dependency order. Với protocol/schema change, bảo đảm producer và consumer tương thích trong giai đoạn chuyển tiếp.

### 15.4. Rollback

Giữ artifact cũ có provenance và đánh giá rollback compatibility. Nếu rollback khôi phục vulnerability, cần compensating control và thời hạn rõ.

### 15.5. No silent partial rollout

Ghi rõ instance/region/tenant chưa cập nhật. Không đóng finding khi chỉ một phần workload đã patch.

## 16. Rollback, recovery và data compatibility

Rollback là một phần của patch plan, không phải quyết định phát sinh sau lỗi.

### 16.1. Pre-patch backup

Backup cấu hình, database/schema và artifact theo nhu cầu. Xác minh restore path và quyền truy cập.

### 16.2. Database migration

Patch có thể yêu cầu schema migration không tương thích ngược. Lập kế hoạch expand/contract hoặc migration theo giai đoạn.

### 16.3. Rollback condition

Định nghĩa threshold như error rate, latency, data integrity failure hoặc critical business workflow bị gián đoạn.

### 16.4. Recovery artifact

Dùng image/package digest đã biết, có chữ ký/provenance. Không pull tag mutable không xác minh để rollback.

### 16.5. Patch after rollback

Nếu rollback cần thiết, tạo kế hoạch sửa lỗi tương thích và deploy lại. Không để hệ thống chạy lâu dài trên vulnerable version chỉ vì rollout thất bại.

## 17. Verify patch ở runtime

Patch chỉ hoàn tất khi workload thực tế sử dụng component đã sửa.

### 17.1. Runtime inventory

Thu thập package version, image digest, process runtime và deployment metadata. Đối chiếu với artifact đã scan.

### 17.2. Old replica và cache

Kiểm tra pod/VM cũ, autoscaling group, warm pool, serverless version, CDN cache và rollback slot. Component cũ có thể còn chạy sau deploy.

### 17.3. Restart/redeploy

Một số runtime chỉ nạp library lúc startup. Cần restart/redeploy theo policy và xác minh process mới đã dùng version đã vá.

### 17.4. Rescan

Scan lại artifact và runtime sau rollout. Gắn result với digest/version và timestamp.

### 17.5. Close finding

Đóng finding khi evidence cho thấy affected component đã được thay thế hoặc có vendor-confirmed fixed state; không chỉ dựa vào PR merge hoặc package manifest.

## 18. Exception và compensating control

Khi chưa thể patch, exception phải có scope và thời hạn.

### 18.1. Exception fields

- CVE/advisory và component/version.
- Repository, artifact digest, service và environment.
- Lý do chưa patch.
- Risk owner và approver.
- Evidence về reachability/exposure.
- Compensating control.
- Expiry, review date và remediation plan.

### 18.2. Compensating control

Có thể giới hạn input, disable feature, isolate process, chặn egress, thu hẹp IAM hoặc thêm monitoring. Control phải được test và không phụ thuộc cùng failure mode với weakness.

### 18.3. Expiry và revalidation

Tự động nhắc trước expiry và escalate khi quá hạn. Reassess khi exploit status, exposure hoặc patch availability thay đổi.

### 18.4. Không dùng exception để che scanner

Nếu component đã được backport hoặc không còn trong artifact, dùng vendor evidence/VEX phù hợp. Không chỉnh metadata giả để làm finding biến mất.

## 19. Monitoring và patch metrics

### 19.1. Sự kiện cần theo dõi

- Advisory mới ảnh hưởng inventory.
- CVSS/EPSS/KEV status thay đổi.
- Patch release hoặc vendor backport.
- Update PR và pipeline result.
- Artifact digest và deployment version.
- Exception sắp hết hạn.
- EOL hoặc support lifecycle change.
- Runtime workload còn version dễ tổn thương.

### 19.2. Metrics

- Time-to-triage.
- Time-to-patch.
- Time-to-deploy.
- Patch coverage theo asset/environment.
- Overdue critical/high finding.
- Exception count và age.
- Failed patch/rollback rate.
- Percentage workload verified at runtime.

### 19.3. Alert và ownership

Gửi finding tới service owner và risk owner. Gộp theo component/version/artifact nhưng không che exposure khác nhau giữa service.

### 19.4. Continuous monitoring

Một CVE mới có thể được công bố sau khi image đã release. Re-evaluate artifact cũ theo advisory mới và runtime inventory.

## 20. Governance và patch lifecycle

### 20.1. Policy

Xác định patch SLA, severity criteria, emergency process, exception approval và evidence requirement.

### 20.2. Ownership

Mỗi dependency/service có owner chịu trách nhiệm update và deploy. Security team cung cấp intelligence và policy; service owner chịu trách nhiệm remediation trong hệ thống của mình.

### 20.3. Maintenance window

Lập lịch patch thường xuyên cho OS, runtime, database, network appliance và firmware. Emergency patch có quy trình ngoài lịch.

### 20.4. EOL planning

Theo dõi support end date và replacement plan. Không để component hết hỗ trợ trở thành exception vĩnh viễn.

### 20.5. Audit evidence

Lưu advisory, decision, PR/change, test result, artifact digest, approval, deployment và runtime verification.

## 21. Kiểm thử dependency patching có phạm vi

Kiểm thử cần xác định repository, package, artifact, environment, owner và giới hạn tác động. Dùng test data và staging/canary được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Dependency gián tiếp bị ảnh hưởng | Tìm được dependency path và consumer |
| Advisory | Vendor backport | Affected/fixed range được xác minh |
| Source | Package registry không tin cậy | Build bị chặn hoặc nguồn được thay |
| Lockfile | Update dependency | Diff và resolved tree được review |
| Compatibility | Patch làm thay đổi API | Contract/regression test phát hiện |
| OS | Base image package có CVE | Rebuild image đã vá |
| Native | Static-linked library | Binary được rebuild |
| CI/CD | Pull request không tin cậy | Không nhận secret/deploy permission |
| SBOM | Artifact mới | SBOM gắn đúng digest |
| Signing | Artifact chưa ký | Release bị chặn |
| Rollout | Canary error tăng | Stop/rollback theo threshold |
| Runtime | Một replica còn version cũ | Finding vẫn mở và được phát hiện |
| EOL | Component hết hỗ trợ | Replacement/exception plan tồn tại |
| Emergency | KEV mới | Priority/mitigation được kích hoạt |
| Exception | Expiry tới hạn | Review/escalation hoạt động |
| Monitoring | Advisory mới cho artifact cũ | Owner nhận alert |
| Closure | PR đã merge nhưng deploy chưa xong | Finding không được đóng |

### 21.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thay package manager, lockfile hoặc registry.
- Thay base image, OS distribution hoặc runtime.
- Thay dependency version hoặc override.
- Thay CI runner, build tool hoặc signing process.
- Thay deployment strategy hoặc rollback artifact.
- Có advisory mới hoặc affected range được cập nhật.
- Component chuyển EOL hoặc vendor thay support policy.
- Thay SCA/SBOM/scanner hoặc patch SLA.

Mỗi finding cần gắn component, version, advisory, dependency path, artifact digest, service owner, test evidence và runtime verification.

## 22. Ví dụ: patch thư viện xử lý HTTP trong nhiều service

Một tổ chức dùng cùng HTTP client library trong API gateway, background worker và reporting service. Vendor công bố vulnerability ảnh hưởng một số version khi xử lý response header.

### 22.1. Phân tích ảnh hưởng

- Xác định affected version và fixed release từ vendor advisory.
- Dùng lockfile/SBOM tìm service trực tiếp và gián tiếp sử dụng library.
- Kiểm tra image digest và runtime deployment.
- Xác định service nào xử lý response từ endpoint không tin cậy.
- Đánh giá exposure, reachability và privilege.
- Kiểm tra dependency constraint và compatibility.

### 22.2. Kế hoạch patch

1. Tạo inventory tất cả repository/image bị ảnh hưởng.
2. Ưu tiên gateway và service public-facing.
3. Update dependency và lockfile tới fixed release.
4. Chạy unit, integration, contract và security regression test.
5. Build image mới, tạo SBOM và scan.
6. Ký artifact và promote qua staging.
7. Canary gateway/worker theo wave.
8. Theo dõi error rate, latency và request failure.
9. Deploy toàn bộ workload và restart process cần thiết.
10. Xác minh runtime digest/version đã cập nhật.
11. Re-scan artifact và đóng finding theo evidence.
12. Xử lý exception cho service chưa thể patch.

### 22.3. Luồng tham khảo

~~~text
Vendor advisory
      |
      v
Dependency inventory + SBOM
      |
      v
Affected service/runtime mapping
      |
      v
Patch PR + lockfile update
      |
      v
Compatibility + security tests
      |
      v
Build + SBOM + signature
      |
      v
Canary / staged rollout
      |
      v
Runtime verification + rescan
      |
      v
Finding closure / exception review
~~~

### 22.4. Xác minh

Kiểm tra mọi service và replica sử dụng fixed version, không còn image cũ trong rollout/rollback slot, request hợp lệ vẫn hoạt động và vulnerability scanner không còn finding cho artifact digest mới.

## 23. Sai lầm thường gặp

- **Chỉ patch dependency trực tiếp:** bỏ sót dependency gián tiếp hoặc native package.
- **Chỉ sửa manifest:** production vẫn chạy artifact cũ.
- **Dùng latest không kiểm soát:** làm build khó tái lập và khó điều tra.
- **Pin version nhưng không update:** giữ vulnerability lâu.
- **Bỏ qua vendor backport:** tạo false positive hoặc chọn patch sai.
- **Tin scanner pass duy nhất:** scanner có thể thiếu coverage hoặc database stale.
- **Không test compatibility:** patch có thể gây outage hoặc data corruption.
- **Chỉ patch staging:** production replica vẫn dễ tổn thương.
- **Không rebuild container:** base image cũ còn trong final image.
- **Không restart runtime:** process vẫn nạp library cũ.
- **Không theo dõi exception:** vulnerability tồn tại vô thời hạn.
- **Cộng CVSS để ưu tiên:** bỏ qua exposure và exploit evidence.
- **Rollback không có kế hoạch:** khôi phục lại vulnerable version mà không có mitigation.
- **Đóng finding khi PR merge:** chưa xác minh deployment và runtime.
- **Không inventory firmware/vendor:** bỏ sót dependency ngoài package manager.

## 24. Checklist rà soát Dependency patching

- [ ] Inventory bao gồm direct/transitive, vendored, native, OS, runtime, plugin, image và firmware.
- [ ] Component có version, source, owner, consumer và artifact reference.
- [ ] SBOM/lockfile phản ánh build thực tế.
- [ ] Advisory được xác minh từ vendor/maintainer/distribution.
- [ ] CVE, CVSS, EPSS, KEV, exposure và reachability được xem xét.
- [ ] Affected/fixed version và backport được xác minh.
- [ ] Patch source, signature/checksum và provenance được tin cậy.
- [ ] Patch/upgrade/backport/replace được chọn theo compatibility.
- [ ] Dependency graph và multiple version được kiểm tra.
- [ ] Lockfile và override được review.
- [ ] OS/base image/runtime/native library được patch và rebuild.
- [ ] Firmware/appliance/vendor lifecycle có owner và plan.
- [ ] CI/CD automation có permission separation và policy gate.
- [ ] Test bao gồm compatibility, security regression và performance.
- [ ] Emergency patch process có trigger và owner.
- [ ] Rollout có canary, health metric, stop condition và rollback.
- [ ] Runtime digest/version được xác minh sau deployment.
- [ ] Old replica/image/cache/rollback slot được xử lý.
- [ ] Exception có approver, compensating control và expiry.
- [ ] Patch SLA, time-to-patch và overdue finding được theo dõi.
- [ ] Advisory mới được đối chiếu với artifact đã phát hành.
- [ ] Finding chỉ đóng khi artifact/runtime có evidence fixed.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Dependency patching là vòng đời liên tục từ inventory, advisory triage, chọn bản vá, kiểm thử, build, rollout tới runtime verification. Phạm vi phải bao gồm dependency gián tiếp, OS package, runtime, native library, container image, firmware và vendor component. Ưu tiên dựa trên exploit evidence, exposure, reachability, privilege và business impact; không chỉ dựa vào version hoặc CVSS. Patch cần có nguồn đáng tin, lockfile/provenance, test tương thích, canary, rollback và xác minh artifact thực tế đang chạy. Exception phải có owner, mitigation và expiry. Khi inventory, automation, monitoring và evidence được duy trì, tổ chức giảm thời gian phơi nhiễm và tránh đóng finding trước khi hệ thống thật sự được cập nhật.

