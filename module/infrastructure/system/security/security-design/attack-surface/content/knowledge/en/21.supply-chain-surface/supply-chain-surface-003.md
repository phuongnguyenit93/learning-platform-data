# Plugin: kiểm kê và bảo vệ bề mặt tấn công của tiện ích mở rộng

**Plugin** là thành phần phần mềm mở rộng chức năng của một ứng dụng hoặc nền tảng thông qua một giao diện tích hợp được định nghĩa trước. Plugin có thể chạy trong tiến trình của ứng dụng, trong sandbox, trên máy chủ của nhà cung cấp, trong browser, IDE, CI/CD runner hoặc dưới dạng dịch vụ riêng giao tiếp qua API. Plugin thường được cài đặt từ marketplace, package registry, repository nội bộ hoặc do đội phát triển tự xây dựng.

Trong quản lý bề mặt tấn công, **plugin surface** gồm catalog và nguồn phân phối, publisher, package/artifact, manifest, quyền được yêu cầu, cơ chế cài đặt và cập nhật, runtime, API, secret, dữ liệu mà plugin có thể đọc/ghi, network egress, callback/webhook và đường quản trị. Một plugin nhỏ có thể kế thừa quyền của host application hoặc nhận token có phạm vi rộng. Nếu plugin bị xâm phạm, lỗi trong plugin hoặc tài khoản publisher có thể trở thành đường truy cập vào dữ liệu, danh tính, mạng và tài nguyên của tổ chức.

Không thể kết luận plugin an toàn chỉ vì nó có mặt trong marketplace, có nhiều lượt cài đặt hoặc được ký. Chữ ký giúp xác minh nguồn phát hành theo trust policy; nó không chứng minh mã không có lỗ hổng hay publisher không bị xâm phạm. Cần xác định chính xác plugin làm gì, chạy ở đâu, được cấp quyền nào, giao tiếp với hệ thống nào và ai chịu trách nhiệm cho vòng đời của nó.

## 1. Plugin trong bề mặt tấn công supply chain

Plugin cho phép host application bổ sung chức năng mà không phải đưa toàn bộ mã tích hợp vào lõi sản phẩm. Ví dụ gồm extension của trình duyệt/IDE, plugin cho hệ thống quản trị nội dung, integration cho nền tảng SaaS, package mở rộng cho CI/CD, module của server, connector dữ liệu và add-on cho ứng dụng doanh nghiệp.

Plugin có thể thực hiện các hoạt động sau:

- Đọc hoặc thay đổi nội dung trong host application.
- Truy cập file, workspace, repository, document hoặc database được host cung cấp.
- Gọi API nội bộ hoặc dịch vụ bên thứ ba bằng credential được cấp.
- Nhận event và thực thi callback khi có thay đổi.
- Thêm endpoint, command, UI action, job hoặc webhook.
- Đọc context người dùng, tenant, project hoặc session.
- Gửi telemetry, log, dữ liệu nghiệp vụ hoặc file ra ngoài.
- Tự cập nhật hoặc tải dependency trong lúc cài đặt/chạy.

Plugin mở rộng attack surface vì nó tạo thêm code path, identity, package, quyền và luồng dữ liệu. Một plugin có quyền đọc mọi repository có thể làm tăng đáng kể tác động của một lỗi trong plugin. Một plugin có quyền quản trị workspace có thể thay đổi pipeline hoặc cấu hình production. Một plugin chỉ hiển thị UI vẫn có thể gửi dữ liệu đến server của publisher hoặc tạo request bằng session của người dùng.

### 1.1. Phân biệt plugin, extension, integration và connector

Tên gọi khác nhau giữa các nền tảng. Về kiểm kê, cần quan tâm khả năng thực tế thay vì tên sản phẩm:

| Loại | Cách hoạt động thường gặp | Bề mặt cần kiểm tra |
|---|---|---|
| In-process plugin | Nạp module vào tiến trình host | Quyền process, memory, filesystem và dependency |
| Sandboxed extension | Chạy trong sandbox/runtime riêng | Permission grant, message bridge và sandbox escape |
| Browser/IDE extension | Chạy trong browser hoặc editor | Host permissions, workspace/file access, token và network |
| SaaS integration | Dịch vụ ngoài gọi API của host hoặc ngược lại | OAuth scope, webhook, data sharing và vendor identity |
| CI/CD plugin/action | Chạy trong workflow hoặc runner | Runner state, secret, token permission và artifact integrity |
| Server connector | Kết nối data source hoặc hệ thống nội bộ | Database/API credential, egress và tenant boundary |
| Native module | Thư viện hoặc binary được nạp vào host | Quyền hệ điều hành, ABI, memory safety và update chain |

Một plugin có thể kết hợp nhiều kiểu: UI extension gửi request đến backend của publisher, backend dùng OAuth token để gọi SaaS API, rồi webhook kích hoạt một job khác. Inventory cần mô tả toàn bộ chuỗi đó.

## 2. Kiến trúc plugin và trust boundary

Một kiến trúc điển hình gồm người quản trị hoặc người dùng chọn plugin, catalog cung cấp metadata và package, installer xác minh rồi cài plugin, runtime khởi tạo plugin và host cấp context/API theo quyền. Plugin có thể giao tiếp với dịch vụ bên ngoài hoặc gửi event về host.

```mermaid
flowchart LR
    A[User / administrator] --> B[Plugin catalog]
    B --> C[Publisher and package registry]
    C --> D[Install and verification]
    D --> E[Host application]
    E --> F[Plugin runtime / sandbox]
    F --> G[Host API and permission broker]
    G --> H[Files / data / identity]
    F --> I[External plugin service]
    I --> J[Third-party APIs]
    E --> K[Audit and telemetry]
    F --> K
```

Các trust boundary cần xác định:

- Từ marketplace/catalog đến package source và publisher.
- Từ package đã tải đến installer và host runtime.
- Từ host application đến plugin process/sandbox.
- Từ plugin đến host API, file, secret và user context.
- Từ plugin/backend đến dịch vụ bên thứ ba và mạng nội bộ.
- Từ người dùng cài plugin đến admin/organization policy.
- Từ pipeline build plugin đến package được phát hành.
- Từ cơ chế auto-update đến plugin version đang chạy.

Plugin có thể chạy với quyền của người dùng hiện tại, quyền của host process hoặc service identity riêng. Ba mô hình này có tác động khác nhau. Cần xác minh runtime thực tế và không suy luận mức cô lập chỉ từ việc plugin chạy trong process/container riêng.

## 3. Kiểm kê plugin surface

Inventory phải bao gồm plugin đang cài, plugin được phép cài, plugin đã bị vô hiệu hóa nhưng còn credential, plugin do đội nội bộ phát triển và integration chạy ngoài nền tảng. Một plugin có thể được cài ở cấp user, project, workspace, organization hoặc toàn hệ thống.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Plugin ID, name, version, host platform | Thành phần nào đang được sử dụng? |
| Publisher | Organization, maintainer, contact, reputation | Ai chịu trách nhiệm phát hành? |
| Source | Marketplace, registry, Git repository, internal feed | Package đến từ đâu? |
| Artifact | Package digest, signature, provenance, build ID | Có thể xác minh đúng artifact không? |
| Install scope | User, project, workspace, tenant, organization | Plugin được cài ở phạm vi nào? |
| Runtime | In-process, sandbox, remote service, runner | Mã chạy ở đâu và dưới identity nào? |
| Permissions | Host API, file, network, data, admin scope | Plugin có thể làm gì? |
| Identity | User context, service account, OAuth client | Plugin gọi hệ thống bằng danh tính nào? |
| Secrets | Token, key, certificate, secret reference | Credential nào được cấp và lưu ở đâu? |
| Data flow | Source, destination, event, telemetry | Dữ liệu nào rời host? |
| Network | Domains, IPs, ports, webhook, egress | Plugin giao tiếp với ai? |
| Dependencies | Libraries, SDK, native module, transitive package | Thành phần nào ảnh hưởng runtime? |
| Update | Auto-update, channel, version policy | Ai có thể thay đổi mã đang chạy? |
| Operations | Owner, support, incident contact, SLA | Ai xử lý sự cố? |
| Lifecycle | Active, disabled, deprecated, expiry | Khi nào cần rà soát hoặc gỡ bỏ? |

### 3.1. Nguồn phát hiện

Kết hợp plugin manager/marketplace, host application admin API, endpoint management, browser/IDE policy, package registry, software inventory, CI/CD configuration, OAuth application inventory, secret manager, network egress logs và audit trail. Đối chiếu danh sách được phê duyệt với plugin thực tế trên từng user/workspace/host.

Không chỉ kiểm tra plugin đang hoạt động. Plugin disabled có thể còn OAuth grant, API token, webhook hoặc dữ liệu đã chia sẻ. Plugin bị gỡ có thể vẫn còn service account, scheduled job hoặc callback. Ghi nhận cả plugin cài thủ công, plugin sideload, plugin nội bộ và extension được phân phối qua policy.

### 3.2. Shadow plugin

Shadow plugin là plugin được cài hoặc sử dụng mà đội quản trị không biết hoặc chưa phê duyệt. Nó có thể xuất hiện qua marketplace cá nhân, package cài trực tiếp, extension browser hoặc integration do một team tự tạo. Phát hiện bằng inventory endpoint, admin audit, OAuth grants và network telemetry; không dựa duy nhất vào danh sách cài đặt trung tâm.

## 4. Publisher, marketplace và nguồn package

Marketplace có thể cung cấp metadata, review, rating, quyền được yêu cầu và cơ chế ký. Tuy nhiên, marketplace là một nguồn phân phối, không phải bằng chứng bảo đảm an toàn. Publisher có thể bị chiếm tài khoản, package có thể bị thay đổi, dependency có thể bị cài cắm hoặc bản cập nhật mới có thể mở rộng quyền.

Khi đánh giá publisher:

- Xác minh danh tính tổ chức/nhà phát triển và kênh hỗ trợ chính thức.
- Kiểm tra lịch sử phát hành, thay đổi maintainer và ownership transfer.
- Xem quyền được yêu cầu và so sánh với chức năng công bố.
- Kiểm tra security policy, vulnerability disclosure và quy trình phản hồi sự cố.
- Xem dependency, build provenance, chữ ký và cách phát hành update.
- Kiểm tra lịch sử CVE/advisory và thời gian khắc phục.
- Xác định dịch vụ backend, subprocessor và dữ liệu được chia sẻ.
- Đánh giá điều khoản retention, deletion, residency và sử dụng dữ liệu.

Lượt cài đặt, đánh giá và huy hiệu marketplace chỉ là tín hiệu tham khảo. Không dùng chúng thay cho review quyền, data flow và bằng chứng supply chain.

### 4.1. Package source và namespace

Ưu tiên catalog/registry được tổ chức kiểm soát hoặc nguồn chính thức đã xác minh. Với package nội bộ, bảo vệ namespace, quyền publish và quy trình transfer ownership. Tránh cài package từ tên gần giống plugin phổ biến hoặc link trong issue/chat mà không xác minh publisher. Pin version/digest khi nền tảng hỗ trợ và ghi rõ kênh stable/beta/nightly.

### 4.2. Plugin nội bộ

Plugin do nội bộ phát triển vẫn cần threat model, review code, kiểm tra dependency, signing, release process và owner. Không mặc định plugin nội bộ an toàn vì nằm trong repository private; contributor, build runner hoặc package registry có thể bị xâm phạm.

## 5. Manifest và permission model

Manifest mô tả metadata, entry point, version, dependency và quyền plugin yêu cầu. Permission có thể là đọc file, sửa workspace, truy cập tab/browser, gọi host API, nhận event, quản lý user, truy cập repository hoặc gửi request đến domain bên ngoài.

Một manifest cần được rà soát theo nguyên tắc least privilege:

- Quyền nào cần cho chức năng chính và quyền nào chỉ phục vụ tiện ích phụ?
- Có thể thay quyền rộng bằng quyền theo resource hoặc thao tác không?
- Quyền có được yêu cầu ngay khi cài hay chỉ khi người dùng gọi tính năng?
- Có thể thu hồi từng permission mà không gỡ toàn bộ plugin không?
- Permission có được mở rộng sau update mà không cần approval mới không?
- Plugin có nhận dữ liệu hoặc event ngoài phạm vi user đang thao tác không?
- Có quyền truy cập toàn bộ workspace/repository khi chỉ cần một project không?

Không chấp nhận wildcard permission nếu chức năng có thể hoạt động với scope hẹp. Permission cần được mô tả bằng ngôn ngữ dễ hiểu cho admin/user và có thể đối chiếu với API thực tế mà plugin gọi.

### 5.1. Permission khác nhau giữa host platforms

Tên permission không đồng nghĩa giữa các nền tảng. `read`, `storage`, `host`, `workspace`, `repository` hoặc `admin` có thể bao phủ phạm vi rất khác nhau. Cần tra cứu semantics theo phiên bản host/plugin API đang sử dụng, ghi lại resource/action cụ thể và xác minh bằng telemetry hoặc policy test.

### 5.2. Permission escalation khi cập nhật

Một plugin có thể ban đầu chỉ yêu cầu đọc dữ liệu, sau đó thêm quyền ghi hoặc truy cập domain mới. So sánh manifest và permission diff giữa các phiên bản. Nếu scope mở rộng, yêu cầu review và approval tương ứng; không tự động chấp nhận chỉ vì plugin đã được cài từ trước.

## 6. Plugin runtime và isolation

Mức độ cô lập phụ thuộc host platform và kiểu plugin. Plugin in-process thường có thể truy cập API và tài nguyên của process theo quyền runtime; sandboxed plugin có thể bị giới hạn bởi capability broker; remote plugin chạy ở hạ tầng publisher nhưng vẫn nhận dữ liệu/token từ host.

Các biện pháp theo kiến trúc:

- Ưu tiên sandbox/capability model với quyền được cấp tường minh.
- Tách plugin có độ tin cậy khác nhau khỏi cùng process hoặc runner khi có thể.
- Chạy dưới user/service identity riêng, không dùng quyền admin của host.
- Giới hạn filesystem, process spawning, device, IPC và environment variable.
- Giới hạn CPU, memory, thread, file descriptor và thời gian thực thi.
- Áp dụng seccomp/LSM/container policy phù hợp khi plugin chạy trên server.
- Không mount Docker socket, host filesystem hoặc credential store vào plugin nếu không cần.
- Kiểm soát communication bridge giữa plugin và host bằng schema/API allowlist.
- Thu hồi capability khi plugin bị disable hoặc uninstall.

Container hoặc process riêng không tự bảo đảm isolation nếu dùng chung kernel, filesystem, socket hoặc identity có quyền rộng. Với remote plugin, cần đánh giá data residency, backend security và credential delegation giống một SaaS integration.

### 6.1. Host API broker

Host API broker là lớp trung gian cho phép plugin yêu cầu một thao tác cụ thể thay vì truy cập tài nguyên trực tiếp. Broker cần xác thực plugin identity, kiểm tra permission theo resource/action, validate input, giới hạn rate và audit kết quả. Không để plugin tự khai báo user/tenant hoặc truyền object ID tùy ý mà host không kiểm tra quyền.

### 6.2. Browser và IDE extension

Browser/IDE extension có thể yêu cầu quyền đọc trang web, clipboard, tab, file workspace, terminal hoặc repository. Một extension có quyền đọc mọi trang có thể quan sát session/data nhạy cảm; extension IDE có quyền chạy task/terminal có thể thực thi mã trong workspace. Cần xem host permission, content script scope, command activation, workspace trust, update channel và khả năng extension gửi dữ liệu ra ngoài.

## 7. Data flow và quyền truy cập dữ liệu

Plugin có thể đọc dữ liệu từ host, biến đổi, lưu cache và gửi đến backend của publisher hoặc dịch vụ thứ ba. Cần lập bản đồ data flow để biết dữ liệu nào rời khỏi ranh giới tổ chức.

Các câu hỏi cần trả lời:

- Plugin đọc dữ liệu nào: nội dung, metadata, file, message, user profile hay secret?
- Dữ liệu đến từ user hiện tại, tenant hiện tại hay nhiều tenant?
- Dữ liệu có được gửi đến publisher, analytics hoặc subprocessor không?
- Có gửi toàn bộ document/repository trong khi chỉ cần metadata không?
- Dữ liệu được mã hóa khi truyền và lưu trữ không?
- Cache/log/telemetry có chứa PII, token hoặc nội dung nhạy cảm không?
- Ai có thể truy cập dữ liệu sau khi plugin gửi đi?
- Khi uninstall, dữ liệu ở backend plugin có được xóa theo yêu cầu không?

### 7.1. Data minimization

Chỉ cấp dữ liệu cần cho chức năng. Ưu tiên field/record scope, chọn resource cụ thể và lọc event ở host trước khi gửi. Không gửi toàn bộ workspace hoặc conversation nếu plugin chỉ cần một file hoặc một hành động. Pseudonymization có thể giảm khả năng nhận diện nhưng không phải lúc nào cũng loại bỏ dữ liệu cá nhân; cần xem khả năng liên kết lại.

### 7.2. Tenant và user context

Với ứng dụng multi-tenant, plugin không được dùng tenant ID do client/plugin tự khai báo làm bằng chứng quyền. Host phải ràng buộc token và context với principal đã xác minh, kiểm tra object-level authorization và giới hạn dữ liệu theo tenant. Nếu một plugin backend phục vụ nhiều tổ chức, cần phân tách credential, storage và key theo tenant phù hợp.

### 7.3. Dữ liệu nhạy cảm và secret

Không chuyển password, private key, bearer token hoặc session cookie cho plugin nếu chức năng không thực sự cần. Nếu plugin cần OAuth access, cấp scope tối thiểu và token có thời hạn; ưu tiên token audience/resource-specific. Không để plugin ghi secret vào log, analytics, crash report hoặc cache không bảo vệ.

## 8. OAuth, API token và delegated identity

Plugin thường dùng OAuth hoặc API token để gọi host API và dịch vụ bên thứ ba. Consent screen cần mô tả rõ scope, client identity, redirect URI và dữ liệu được truy cập.

Kiểm soát cần có:

- Dùng OAuth authorization code flow với PKCE cho public client khi phù hợp.
- Xác minh redirect URI chính xác; không cho redirect wildcard tùy ý.
- Dùng state/nonce và kiểm tra issuer/audience theo giao thức.
- Giới hạn scope theo resource/action, tránh scope admin hoặc wildcard.
- Dùng access token ngắn hạn; refresh token được bảo vệ và rotation theo khả năng provider.
- Không đặt token trong URL, browser local storage không bảo vệ hoặc log.
- Ràng buộc token với user/tenant/resource và kiểm tra quyền ở mỗi API call.
- Thu hồi grant/token khi uninstall, disable hoặc offboard publisher.
- Tách OAuth client theo environment và plugin deployment.

### 8.1. User-delegated và app-only permission

User-delegated token hoạt động trong phạm vi quyền của user đã consent; app-only token có thể hoạt động bằng quyền của ứng dụng/service principal và có phạm vi rộng hơn. Cần ghi rõ plugin dùng loại nào. Không nâng app-only permission lên quyền tenant-wide chỉ để tránh yêu cầu consent người dùng.

### 8.2. Consent và admin approval

Với plugin được triển khai toàn tổ chức, admin cần xem publisher, scope, data flow, tenant impact và cách thu hồi. Consent nên gắn với phiên bản/plugin client đã kiểm tra; nếu publisher thay scope hoặc client identity, yêu cầu review lại. Người dùng cuối không nên tự cấp quyền admin-wide qua consent cá nhân.

## 9. Network egress, callback và webhook

Plugin có thể mở kết nối outbound đến API của publisher, analytics, update server hoặc domain do cấu hình điều khiển. Một plugin bị xâm phạm có thể dùng egress để gửi dữ liệu ra ngoài hoặc truy cập dịch vụ nội bộ nếu network không được giới hạn.

Các kiểm soát:

- Ghi nhận domain, port, protocol và mục đích của từng luồng egress.
- Allowlist destination khi kiến trúc hỗ trợ; giới hạn outbound của server/plugin runner.
- Chặn truy cập metadata service, loopback, link-local và private network nếu không cần.
- Kiểm tra DNS resolution và redirect khi plugin fetch URL do user/config cung cấp.
- Dùng TLS với certificate/hostname validation.
- Webhook receiver xác minh signature, timestamp và chống replay.
- Giới hạn webhook event type, tenant, payload size và retry.
- Không cho plugin mở listener/public endpoint ngoài thiết kế được duyệt.
- Theo dõi destination mới, traffic tăng đột biến và DNS anomaly.

Nếu plugin có chức năng fetch URL, import document hoặc preview link, cần đánh giá SSRF. Validate URL sau parse chuẩn, kiểm tra DNS/IP, redirect và egress policy; không dựa chỉ vào blocklist hostname.

## 10. Plugin dependency và software supply chain

Plugin thường phụ thuộc thư viện, SDK, native binary, package manager hoặc remote service. Một dependency bị xâm phạm có thể thay đổi hành vi plugin mà publisher không sửa mã ứng dụng chính.

Kiểm soát:

- Lock dependency và pin version/digest/commit theo khả năng hệ sinh thái.
- Dùng registry/namespace được quản lý; tránh dependency confusion và typosquatting.
- Kiểm tra dependency bắc cầu và package post-install script.
- Quét lỗ hổng và license; theo dõi advisory sau khi cài.
- Dùng SBOM để ghi nhận thành phần trong plugin artifact.
- Xác minh chữ ký và provenance của release nếu publisher cung cấp.
- Bảo vệ build runner, signing key và release credential của plugin.
- Không tải mã động từ URL mutable khi plugin chạy, trừ khi có kiểm soát và xác minh riêng.
- Có quy trình xử lý dependency bị compromise và phát hành bản thay thế.

Plugin marketplace có thể đóng gói dependency nhưng không nhất thiết hiển thị toàn bộ build input. Với plugin quan trọng, yêu cầu publisher cung cấp SBOM, vulnerability disclosure, build provenance hoặc bằng chứng tương đương theo mức rủi ro.

## 11. Signing, integrity và xác minh artifact

Package signing giúp xác minh artifact được ký bởi một key hoặc publisher được tin cậy. Integrity check giúp phát hiện package bị thay đổi. Provenance mô tả nguồn và quy trình build. Những bằng chứng này bổ sung cho nhau nhưng không chứng minh mã không có lỗ hổng.

Khi cài hoặc cập nhật plugin:

- Lấy package từ source đã đăng ký.
- Xác minh publisher identity và signature theo trust store chính thức.
- So sánh digest với metadata/release record đáng tin cậy.
- Kiểm tra version, platform compatibility và permission diff.
- Ghi package digest, signer, version, timestamp và install actor.
- Từ chối package không rõ nguồn hoặc integrity verification thất bại.
- Bảo vệ trust store và quy trình thêm publisher/key mới.
- Xác minh lại khi restore từ cache, mirror hoặc backup.

Không tự động tin chữ ký nếu key không được gắn với publisher đã xác minh hoặc key đã bị thu hồi. Khi publisher chuyển quyền sở hữu hoặc thay signing key, cần xác minh ngoài băng và đánh giá lại trust.

## 12. Cài đặt, phê duyệt và quản trị plugin

Quyền cài plugin có thể cho phép thực thi code hoặc cấp quyền truy cập dữ liệu. Tổ chức cần quyết định ai được cài, cài ở phạm vi nào và loại plugin nào được phép.

Các kiểm soát:

- Dùng allowlist plugin/publisher cho môi trường có dữ liệu nhạy cảm.
- Hạn chế sideload hoặc cài package từ URL tùy ý.
- Yêu cầu admin approval cho plugin có quyền rộng hoặc triển khai toàn organization.
- Tách quyền cài đặt khỏi quyền quản trị host application.
- Dùng policy để chặn plugin không được duyệt hoặc version quá cũ.
- Kiểm tra permission diff khi cài lần đầu và khi update.
- Có quy trình exception với owner, lý do, scope và expiry.
- Ghi audit actor, plugin ID/version, package digest, scope và consent.
- Có thể disable/revoke plugin tập trung khi có sự cố.

### 12.1. Cài theo user và cài toàn tổ chức

Plugin cài theo user có thể chỉ truy cập dữ liệu user đó, nhưng vẫn có thể dùng session hoặc dữ liệu được chia sẻ. Plugin cài toàn tổ chức thường có blast radius lớn hơn, đặc biệt khi dùng app-only permission hoặc admin consent. Không suy ra phạm vi quyền chỉ từ nơi plugin được cài; kiểm tra token và host API scope thực tế.

### 12.2. Quy trình phê duyệt

Review nên ghi nhận chức năng, publisher, permissions, data flow, dependencies, runtime, update policy, support contact, retention và cách thu hồi. Với plugin có quyền đọc repository, mail, document hoặc tenant-wide data, cần security/privacy review theo chính sách tổ chức.

## 13. Update channel và quản lý phiên bản

Auto-update giúp nhận bản vá nhanh nhưng cũng là đường đưa mã mới vào runtime. Nếu update server hoặc publisher bị chiếm, plugin có thể tự nhận phiên bản độc hại. Nếu tắt update hoàn toàn, plugin có thể giữ lỗ hổng đã biết.

Một chính sách cập nhật cần:

- Phân biệt stable, beta, preview và nightly channel.
- Pin hoặc giới hạn version trong môi trường quan trọng khi phù hợp.
- Kiểm tra signature, digest và publisher mỗi lần update.
- So sánh permission/manifest/dependency diff.
- Thử bản mới trên pilot group hoặc staging trước rollout rộng.
- Theo dõi crash, network, API call và data access sau update.
- Có cơ chế rollback đến package đã xác minh nếu host hỗ trợ.
- Ghi nhận version thực tế trên từng user/host/workspace.
- Thu hồi release hoặc block version bị xâm phạm.

Không coi rollback là đủ nếu plugin đã gửi dữ liệu ra ngoài hoặc tạo credential mới. Khi nghi ngờ compromise, cần revoke token, webhook, session và quyền đã cấp, sau đó điều tra dữ liệu bị truy cập.

## 14. Runtime configuration và feature exposure

Plugin có thể nhận config từ host, file local, environment variable, remote service hoặc admin console. Cần xác định precedence và nguồn tin cậy. Không cho user-controlled config thay đổi endpoint, secret reference hoặc permission scope mà không validation.

Các điểm cần kiểm tra:

- Plugin có thể tự tải module hoặc script khác không?
- Có thể đổi API base URL, telemetry destination hoặc update channel không?
- Có thể bật debug mode hoặc logging nhạy cảm không?
- Có thể nhận event từ tenant khác không?
- Có thể sửa host setting hoặc security policy không?
- Config có schema/version và validation không?
- Runtime có áp dụng thay đổi atomically và audit không?

Không để plugin tự cấp thêm quyền cho chính nó. Permission grant phải được host/admin policy kiểm soát, không phụ thuộc vào cấu hình do plugin cung cấp.

## 15. Logging, telemetry và giám sát hành vi

Cần quan sát plugin đang thực hiện hành vi gì và liệu hành vi đó có phù hợp với chức năng đã phê duyệt. Audit của host cần ghi cài đặt, update, permission grant, API call nhạy cảm và uninstall. Runtime telemetry có thể ghi network destination, file access hoặc event usage tùy nền tảng.

Thông tin nên ghi nhận:

- Plugin ID, version, publisher, package digest và runtime instance.
- User/admin actor, install scope và approval/exception reference.
- Permission được yêu cầu, cấp, thay đổi hoặc thu hồi.
- OAuth client/grant/scope và thời điểm token được cấp/thu hồi.
- API/resource action nhạy cảm và tenant context đã xác minh.
- Network destination, protocol, volume và event type theo policy.
- Update channel, previous/new version và signature result.
- Crash, runtime error, resource usage và sandbox violation.
- Uninstall/disable event và trạng thái cleanup.

Không ghi token, session cookie, private key hoặc payload nhạy cảm vào log. Giới hạn telemetry theo mục đích và retention; dữ liệu quan sát cũng có thể chứa thông tin cá nhân.

Các cảnh báo hữu ích:

- Plugin mới được cài hoặc cài ở phạm vi organization.
- Publisher, signer hoặc package digest thay đổi ngoài quy trình.
- Permission được mở rộng sau update.
- Plugin gọi API hoặc đọc dữ liệu ngoài baseline.
- Destination/domain mới hoặc egress tăng đột biến.
- OAuth grant mới, token scope tăng hoặc refresh token bất thường.
- Plugin cố truy cập secret, file hoặc tenant ngoài scope.
- Runtime crash, sandbox violation hoặc resource usage bất thường.
- Plugin bị gỡ nhưng credential/webhook/service account còn tồn tại.

## 16. Kiểm thử plugin có phạm vi

Kiểm thử cần xác định host application/version, plugin ID/version, publisher, user/project/tenant, permission, API và môi trường thuộc phạm vi. Dùng test tenant, tài khoản thử nghiệm và dữ liệu giả; không cài plugin chưa đánh giá vào môi trường chứa dữ liệu production.

Các bước xác minh phù hợp:

1. Đối chiếu plugin inventory với danh sách được phê duyệt và host runtime.
2. Xác minh publisher, package source, signature, digest và release metadata.
3. So sánh manifest/permission giữa các phiên bản.
4. Kiểm tra plugin chỉ nhận scope/resource cần thiết.
5. Xác minh user/tenant context không thể bị giả mạo để truy cập dữ liệu khác.
6. Kiểm tra OAuth redirect URI, scope, token storage và revoke behavior.
7. Quan sát network egress và xác minh destination theo policy.
8. Kiểm tra dữ liệu telemetry/log có chứa PII, secret hoặc nội dung không cần thiết không.
9. Kiểm tra sandbox, filesystem, process, workspace và host API boundary theo khả năng nền tảng.
10. Thử update lên bản test và xác minh permission diff/approval/signature.
11. Kiểm tra disable/uninstall có thu hồi token, webhook, scheduled task và cache không.
12. Xác minh audit có actor, version, digest, scope và approval.
13. Kiểm tra alert khi plugin gọi resource hoặc domain ngoài baseline.

Không thử sandbox escape, exfiltrate dữ liệu thật hoặc gọi API tenant khác trên production. Dùng fixture và test environment để xác minh authorization, isolation và egress. Nếu cần kiểm thử mã plugin, dùng static/dynamic analysis trong môi trường cách ly và tuân thủ scope đã phê duyệt.

## 17. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Tài khoản publisher bị chiếm | Marketplace tự động phân phối update | Phát hành plugin độc hại → cài lên nhiều host |
| Plugin có wildcard permission | Host không giới hạn API/file scope | Lỗi plugin → đọc hoặc sửa dữ liệu vượt nhu cầu |
| OAuth grant rộng | Token tenant-wide hoặc app-only | Backend plugin truy cập nhiều dữ liệu tổ chức |
| Browser/IDE extension bị xâm phạm | Có quyền đọc trang/workspace/terminal | Thu thập session hoặc mã nguồn → gửi ra ngoài |
| Dependency bị cài cắm | Build không pin/verify package | Mã độc chạy trong plugin runtime |
| Update channel mutable | Không kiểm tra signature/permission diff | Phiên bản mới mở rộng quyền hoặc thay behavior |
| Remote plugin service bị chiếm | Host gửi dữ liệu/token cho backend | Dữ liệu tổ chức bị truy cập hoặc chuyển tiếp |
| Webhook không xác minh | Không signature/replay protection | Event giả kích hoạt hành động hoặc import dữ liệu |
| Plugin có SSRF/URL fetch | Egress không giới hạn | Truy cập metadata/private service từ host network |
| Uninstall không revoke | Token/webhook vẫn hoạt động | Truy cập tiếp tục sau khi plugin bị gỡ |

Các đường này phụ thuộc kiến trúc và quyền thực tế. Một plugin chạy remote không trực tiếp có quyền filesystem của host nhưng vẫn có thể nhận token hoặc dữ liệu mà host gửi. Một plugin sandbox không có nghĩa mọi API do host expose đều an toàn; broker và authorization vẫn cần được kiểm tra.

## 18. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Plugin không rõ publisher/source | Khó xác minh mã và update | Disable theo quy trình, xác minh nguồn và thay bằng bản tin cậy |
| Plugin yêu cầu wildcard/admin scope | Blast radius lớn khi bị xâm phạm | Giảm scope, giới hạn install và yêu cầu approval |
| Management/API token nằm trong plugin client | Credential có thể bị trích xuất | Thu hồi/rotate và chuyển sang delegated identity phù hợp |
| Plugin gửi dữ liệu đến domain không khai báo | Rò rỉ dữ liệu hoặc C2 | Chặn egress, điều tra data flow và publisher |
| Không xác minh signature/digest | Package có thể bị thay trên đường phân phối | Enforce integrity verification và trusted publisher policy |
| Auto-update không review permission diff | Quyền mở rộng ngoài ý muốn | Approval cho scope change và staged rollout |
| Plugin dùng chung service account | Khó giới hạn và quy trách nhiệm | Identity riêng theo plugin/tenant/function |
| Remote plugin nhận dữ liệu/secret quá mức | Vendor compromise gây lộ dữ liệu | Data minimization, token scope hẹp và contract controls |
| Không có tenant binding server-side | Truy cập chéo tenant | Context đã xác minh và object-level authorization |
| Webhook không có signature/replay control | Event giả hoặc lặp | Xác minh chữ ký, timestamp, nonce/event ID |
| Plugin disabled nhưng OAuth grant còn hiệu lực | Credential vẫn cho phép truy cập | Revoke grant/token và xóa webhook/service account |
| Không có owner hoặc expiry | Plugin cũ không được rà soát | Gán owner, review date và lifecycle policy |

Ưu tiên cao với plugin có quyền admin, đọc dữ liệu nhạy cảm, truy cập repository/workspace, quản lý identity, chạy trên CI runner hoặc gửi dữ liệu đến dịch vụ ngoài. Plugin ít quyền vẫn cần kiểm tra update source, data flow và dependency.

## 19. Ví dụ inventory và approval policy

Ví dụ YAML sau mô tả plugin tích hợp quản lý issue với quyền đọc/ghi một project cụ thể. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
plugin:
  id: issue-sync-extension
  name: Issue Sync Extension
  version: 3.4.2
  host_platform: engineering-workspace
  publisher:
    id: verified-publisher-042
    contact: security-contact-on-file
    source: approved-marketplace
  artifact:
    package_digest: sha256:approved-package-digest
    signature_verification: required
    provenance: reviewed
  installation:
    scope: project
    project_id: engineering-project-a
    approval: security-and-project-owner
  runtime:
    type: sandboxed-extension
    identity: issue-sync-service-identity
  permissions:
    host_api:
      - issues.read
      - issues.write.project-scoped
    filesystem: none
    admin: false
  oauth:
    grant_type: delegated
    scopes:
      - issues.read
      - issues.write.project-a
    token_storage: managed-secret-store
  network:
    egress_allowlist:
      - api.publisher.example
    webhook_signature: required
  data:
    categories:
      - issue-metadata
    tenant_binding: server-verified
    raw_content_logging: prohibited
    retention: policy-defined
  lifecycle:
    owner_team: engineering-platform
    review_date: policy-defined
    expiry_date: policy-defined
    status: active
```

Metadata trên không tự chứng minh permission hoặc network control đang được enforce. Cần xác minh manifest, token grant, runtime API calls, DNS/egress và audit từ host thực tế. Nếu plugin yêu cầu thêm quyền hoặc đổi publisher, phải đánh giá lại trước khi update.

## 20. Ví dụ quy trình cấp quyền tối thiểu

Pseudocode sau minh họa host kiểm tra plugin identity và permission trước khi cấp một thao tác. API thực tế phụ thuộc nền tảng:

```python
def invoke_plugin_action(plugin_id, principal, resource_id, action, payload):
    plugin = load_registered_plugin(plugin_id)
    if plugin is None or plugin.status != "approved":
        raise PermissionError("plugin_not_approved")

    if not verify_installed_artifact(plugin.package_digest):
        raise PermissionError("plugin_artifact_unverified")

    tenant = resolve_verified_tenant(principal)
    resource = load_resource(resource_id)
    if resource.tenant_id != tenant.id:
        raise PermissionError("resource_out_of_tenant_scope")

    if not permission_policy.allows(
        plugin_id=plugin.id,
        action=action,
        resource=resource,
        principal=principal,
    ):
        raise PermissionError("plugin_permission_denied")

    validate_plugin_payload(action, payload)
    result = host_api_broker.invoke(plugin, action, resource, payload)
    audit_plugin_action(plugin, principal, resource, action, result.status)
    return result
```

Đây là cấu trúc minh họa. Trong triển khai thật, cần chống race condition giữa kiểm tra và thực thi, giới hạn payload/rate, xác minh plugin runtime identity và không để plugin tự quyết định tenant hoặc permission. Artifact verification cần gắn với version đang chạy, không chỉ package name.

## 21. Vòng đời và quản lý thay đổi

Plugin có thể thay đổi owner, publisher, permission, dependency, endpoint, backend service hoặc update channel. Gỡ plugin khỏi UI không nhất thiết thu hồi OAuth grant, token, webhook hay dữ liệu đã gửi. Vì vậy, lifecycle cần bao phủ cả host và hệ thống bên ngoài.

Một vòng đời tham khảo:

1. **Đề xuất:** ghi mục đích, ứng dụng host, owner và nhóm người dùng.
2. **Inventory:** xác minh publisher, source, artifact, version và dependency.
3. **Threat model:** xác định runtime, permission, identity, data flow và network.
4. **Privacy/security review:** đánh giá dữ liệu, subprocessor, retention và quyền truy cập.
5. **Phê duyệt:** giới hạn install scope, permission và update policy.
6. **Cài đặt:** xác minh signature/digest, ghi audit và cấp token tối thiểu.
7. **Vận hành:** theo dõi version, permission, egress, API call và incident.
8. **Cập nhật:** so sánh manifest, dependency, publisher và artifact; thử trên pilot group.
9. **Rà soát:** xác minh owner, business need, grant, endpoint và exception expiry.
10. **Gỡ bỏ:** disable plugin, revoke OAuth/token, xóa webhook/job, thu hồi secret và xử lý dữ liệu theo policy.

Các thay đổi cần kích hoạt review gồm publisher transfer, signer rotation, permission expansion, dependency lớn, backend endpoint mới, thay đổi data category, install scope mới, SDK/API version change và incident/advisory. Ngoại lệ cần owner, lý do, scope, kiểm soát bù và ngày hết hạn.

## 22. Checklist kiểm kê plugin

- [ ] Đã liệt kê plugin theo user, project, workspace, tenant và organization.
- [ ] Đã phát hiện plugin sideload, shadow plugin, plugin nội bộ và plugin disabled.
- [ ] Publisher, package source, owner và support contact được xác minh.
- [ ] Version, digest, signature, provenance và dependency được ghi nhận.
- [ ] Manifest và permission được review theo chức năng thực tế.
- [ ] Permission wildcard/admin được hạn chế và có approval riêng.
- [ ] Permission diff được kiểm tra mỗi lần update.
- [ ] Runtime model, sandbox và host API broker được hiểu rõ.
- [ ] Plugin chạy dưới identity riêng hoặc quyền user được giới hạn đúng scope.
- [ ] Data flow, telemetry, backend service và subprocessor được lập bản đồ.
- [ ] Tenant/user context được xác minh server-side; object-level authorization được enforce.
- [ ] Secret/token không bị nhúng vào plugin package, log hoặc client storage không bảo vệ.
- [ ] OAuth redirect, scope, token lifetime, storage và revocation được kiểm soát.
- [ ] Network egress, webhook, callback và URL fetch được allowlist/validate.
- [ ] Dependency được pin, quét và theo dõi advisory; SBOM có khi phù hợp.
- [ ] Package signature/digest được xác minh từ trust source đáng tin.
- [ ] Cài đặt toàn organization cần admin/security approval theo policy.
- [ ] Auto-update có channel, staged rollout, permission review và rollback.
- [ ] Audit ghi install/update/permission/API/disable/uninstall và actor.
- [ ] Có cảnh báo cho destination mới, scope expansion và hành vi bất thường.
- [ ] Uninstall thu hồi token, webhook, service account và scheduled job liên quan.
- [ ] Plugin có owner, review date, expiry và quy trình incident/offboarding.
- [ ] Kiểm thử chỉ dùng host, plugin, account, tenant và dữ liệu thuộc phạm vi được duyệt.

## Kết luận

Plugin mở rộng chức năng nhưng đồng thời thêm mã, dependency, danh tính, quyền và luồng dữ liệu vào hệ thống. Kiểm kê cần xác định publisher, nguồn package, manifest, runtime, permission, OAuth grant, secret, network egress, backend và update channel. Cần cấp quyền tối thiểu, tách tenant context, bảo vệ host API broker, xác minh artifact và permission diff, giới hạn egress, theo dõi hành vi và thu hồi đầy đủ credential khi disable/uninstall. Marketplace, chữ ký và sandbox là các lớp hỗ trợ; chúng không thay thế việc đánh giá chức năng, data flow và quyền thực tế. Khi mỗi plugin có owner, mục đích, phạm vi, bằng chứng integrity và vòng đời rõ ràng, tổ chức có thể giảm nguy cơ plugin trở thành đường truy cập ngoài kiểm soát vào dữ liệu và hạ tầng.
