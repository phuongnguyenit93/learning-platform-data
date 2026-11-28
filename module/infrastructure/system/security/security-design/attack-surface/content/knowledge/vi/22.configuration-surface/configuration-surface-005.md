# Cờ tính năng (Feature flag)

Feature flag là cơ chế bật hoặc tắt một nhánh hành vi của ứng dụng thông qua cấu hình được đánh giá khi chạy. Nhóm phát triển có thể dùng flag để triển khai code trước khi công khai tính năng, mở tính năng cho một nhóm người dùng, giới hạn rollout, chạy thử nghiệm, tắt nhanh một chức năng gặp sự cố hoặc điều khiển hành vi theo môi trường. Flag thường được quản lý qua file cấu hình, database, control plane hoặc dịch vụ feature management; SDK trong ứng dụng lấy giá trị và quyết định nhánh code cần thực thi.

Feature flag làm thay đổi bề mặt tấn công vì nó có thể mở ra endpoint, workflow, tích hợp bên thứ ba, giao diện quản trị hoặc thao tác dữ liệu mà trước đó ít người dùng tiếp cận. Một flag cấu hình sai có thể vô tình bật chức năng chưa hoàn thiện, bỏ qua kiểm tra, mở rộng đối tượng được truy cập hoặc kích hoạt xử lý nhạy cảm. Nếu quyền quản trị flag bị chiếm, attacker có thể thay đổi hành vi của nhiều service mà không cần phát hành bản build mới.

Cần xem feature flag là một phần của control plane cấu hình và một đầu vào có ảnh hưởng tới hành vi bảo mật. Flag giúp điều khiển rollout nhưng không tự thay thế authorization, authentication, network policy hay kiểm tra quyền ở server. Giá trị flag hiển thị trong trình duyệt hoặc ứng dụng client có thể bị quan sát và sửa; không được dùng nó làm bí mật hoặc bằng chứng rằng người dùng có quyền thực hiện hành động.

Bài học này tập trung vào việc kiểm kê, thiết kế, bảo vệ và vận hành feature flag trong ứng dụng, API, hạ tầng cloud và chuỗi triển khai. Nội dung bao gồm phân loại flag, nơi đánh giá, targeting, tenant isolation, quyền quản trị, phân phối cấu hình, cache, rollout, kill switch, vòng đời, audit, kiểm thử và ứng phó sự cố.

## 1. Feature flag là gì?

Feature flag là một biến điều khiển hành vi, thường có giá trị boolean, chuỗi, số hoặc cấu trúc rule. Ứng dụng đánh giá flag tại một điểm trong luồng xử lý và chọn hành vi tương ứng.

Ví dụ:

- Bật giao diện thanh toán mới cho một nhóm người dùng.
- Giới hạn tính năng export ở một số tenant trong giai đoạn rollout.
- Tắt tích hợp với nhà cung cấp đang gặp sự cố.
- Chuyển một phần traffic sang thuật toán xử lý mới.
- Bật chế độ đọc dữ liệu mới nhưng chưa bật ghi dữ liệu.
- Bật tính năng nội bộ cho nhóm QA hoặc support.
- Tạm ngừng một tác vụ nền khi phát hiện tải bất thường.

Flag có thể được đánh giá ở server, worker, edge, mobile app hoặc trình duyệt. Mỗi vị trí có mức tin cậy khác nhau và cần policy phù hợp.

### 1.1. Các loại feature flag thường gặp

| Loại flag | Mục đích | Rủi ro cần chú ý |
|---|---|---|
| Release flag | Ẩn hoặc mở tính năng theo tiến độ phát hành | Mở nhầm chức năng chưa sẵn sàng |
| Operational flag | Điều khiển hành vi vận hành hoặc giảm tải | Tắt nhầm cơ chế bảo vệ hoặc làm mất dữ liệu |
| Kill switch | Dừng nhanh một tính năng hoặc tích hợp | Bị lạm dụng để gây gián đoạn |
| Experiment flag | Phân nhóm người dùng để thử nghiệm | Rò rỉ dữ liệu hoặc phân nhóm sai |
| Permission-related flag | Ẩn chức năng theo nhóm hoặc gói dịch vụ | Bị nhầm với authorization |
| Migration flag | Chuyển traffic hoặc dữ liệu giữa hệ thống | Sai lệch dữ liệu, ghi kép hoặc mất nhất quán |
| Entitlement flag | Điều khiển khả năng theo hợp đồng/gói dịch vụ | Bypass quyền lợi hoặc truy cập chéo tenant |

Tên gọi không quyết định mức độ nhạy cảm. Một release flag có thể mở chức năng xóa dữ liệu hoặc truy cập thông tin tài chính; khi đó phải áp dụng kiểm soát tương ứng với tác động thực tế.

## 2. Feature flag trong bề mặt tấn công cấu hình

Flag tạo thêm một lớp điều khiển nằm giữa code đã triển khai và hành vi đang hoạt động. Bề mặt tấn công bao gồm:

- Control plane hoặc dashboard quản trị flag.
- API tạo, đọc, sửa, archive và xóa flag.
- Identity và role có thể thay đổi flag.
- SDK và cơ chế lấy cấu hình trong runtime.
- File cấu hình, environment variable và secret store.
- Targeting rule, segment, tenant context và user attribute.
- Cache, polling, streaming update và fallback value.
- Pipeline tạo hoặc đồng bộ flag.
- Audit log, approval và rollback.
- Client application có thể nhận flag value.
- Các service downstream chịu tác động của flag.

Một flag chỉ có một dòng trong dashboard vẫn có thể điều khiển nhiều service, region, tenant và workflow. Vì vậy cần biết nơi flag được khai báo, nơi được đánh giá, principal có thể thay đổi và tài sản chịu ảnh hưởng.

## 3. Threat model và đường tấn công qua feature flag

Các kịch bản phổ biến:

- Attacker chiếm tài khoản quản trị flag và bật tính năng nhạy cảm.
- Người dùng sửa giá trị flag ở client để hiển thị chức năng ẩn.
- API chỉ ẩn nút giao diện mà không kiểm tra quyền ở server.
- Targeting rule dựa trên tenant ID do caller tự gửi.
- Flag được bật cho toàn bộ production do rollout percentage hoặc environment sai.
- SDK nhận cấu hình từ endpoint không xác thực hoặc không kiểm tra integrity.
- Token quản trị flag bị lưu trong browser bundle, log hoặc repository.
- Một flag cũ bị quên vẫn điều khiển code path dễ bị khai thác.
- Kill switch bị attacker tắt để khôi phục tích hợp đang bị cô lập.
- Cache giữ giá trị cũ sau khi flag bị thu hồi.
- Một thay đổi flag không được audit nên khó xác định ai đã mở tính năng.
- Flag service bị gián đoạn và ứng dụng dùng fallback không an toàn.

~~~mermaid
flowchart TD
    A[Admin account or automation] --> C[Flag control plane]
    C --> R[Flag rules and configuration]
    R --> D[SDK / configuration delivery]
    D --> E[Application evaluation]
    E --> F[New endpoint or behavior]
    F --> G[Data, identity or downstream service]
    U[Untrusted client context] --> E
    U --> H[Client-side flag value]
    H --> I[UI visibility]
    I -. must not grant access .-> F
    C --> L[Audit and monitoring]
~~~

Đánh giá từng đường đi: ai thay đổi flag, ai cung cấp context, SDK tin nguồn nào, giá trị được cache bao lâu và server nào thực thi quyền cuối cùng. Không giả định việc dashboard chỉ cho phép admin truy cập là đủ; pipeline, service account, API token và quyền của nhà cung cấp cũng nằm trong trust boundary.

## 4. Kiểm kê feature flag và owner

Tổ chức cần inventory tập trung hoặc cơ chế discovery để tìm flag đang hoạt động, flag cũ và flag không còn owner.

Nguồn phát hiện:

- Source code và SDK call.
- Flag management dashboard và API.
- Configuration repository.
- Environment variable và deployment manifest.
- CI/CD pipeline và automation.
- Mobile/web client bundle.
- Runtime telemetry và flag evaluation log.
- Service catalog và ownership register.
- IaC hoặc policy-as-code repository.

Trường inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Flag key | Định danh ổn định |
| Description | Hành vi mà flag điều khiển |
| Type | Release, operational, kill switch, experiment, migration |
| Owner | Nhóm kỹ thuật và owner nghiệp vụ |
| Service / component | Ứng dụng hoặc workload đánh giá flag |
| Environment | Development, staging, production |
| Evaluation location | Server, worker, edge, browser hoặc mobile |
| Default value | Giá trị khi chưa có cấu hình |
| Targeting | User, tenant, region, cohort hoặc attribute |
| Data sensitivity | Context hoặc dữ liệu có liên quan |
| Privilege impact | Quyền hoặc hành động có thể mở |
| Dependencies | API, database, provider và downstream |
| Change approver | Người hoặc role phê duyệt |
| Expiry / review date | Ngày hết hạn hoặc rà soát |
| Rollback behavior | Hành vi khi tắt hoặc mất cấu hình |
| Audit source | Nơi lưu thay đổi và evaluation |

Không đưa token, password, private key hoặc dữ liệu cá nhân thô vào inventory. Dùng reference, phân loại dữ liệu và mô tả attribute cần thiết.

## 5. Phân loại flag theo tác động bảo mật

Phân loại dựa trên điều mà flag thực sự cho phép code thực hiện, không chỉ dựa trên tên.

Có thể dùng các nhóm:

- **Low impact:** thay đổi giao diện hoặc nội dung không nhạy cảm.
- **Operational:** ảnh hưởng tải, retry, cache, queue hoặc tích hợp.
- **Data access:** mở đường đọc, export hoặc đồng bộ dữ liệu.
- **Write/action:** tạo, sửa, xóa hoặc thực hiện giao dịch.
- **Identity/security control:** ảnh hưởng authentication, authorization, logging hoặc policy.
- **Migration:** chuyển đường đọc/ghi hoặc nguồn dữ liệu.
- **Emergency kill switch:** dừng tính năng hoặc kết nối để containment.

Flag điều khiển authentication, authorization, encryption, audit hoặc kiểm soát truy cập phải được xem là cấu hình bảo mật nhạy cảm. Chúng cần quyền thay đổi hẹp, approval rõ, kiểm thử fallback và giám sát độc lập.

Không gom mọi flag vào một role `feature-admin` có quyền sửa tất cả. Tách quyền theo project, environment, flag type và impact.

## 6. Phân biệt feature flag với authorization

Đây là ranh giới quan trọng nhất: feature flag điều khiển code path; authorization quyết định principal có được phép thực hiện hành động trên resource hay không.

Ví dụ không an toàn:

~~~javascript
if (flags.newAdminExport) {
  exportCustomerData();
}
~~~

Nếu flag được đánh giá ở client hoặc API không kiểm tra quyền của người gọi, việc bật flag có thể làm lộ chức năng mà không có authorization phù hợp.

Thiết kế đúng cần kiểm tra quyền ở server:

~~~javascript
if (flags.newAdminExport && authorization.canExport(user, tenant, dataset)) {
  exportCustomerData();
} else {
  denyRequest();
}
~~~

Đây là pseudocode minh họa. Authorization cần kiểm tra identity đã xác thực, role/permission, tenant ownership, resource và context của request. Flag có thể bổ sung điều kiện triển khai hoặc tắt chức năng, nhưng không được cấp quyền thay cho policy engine.

Một cách kiểm tra hữu ích: nếu người dùng tự đặt flag thành true trong browser hoặc gửi request trực tiếp tới endpoint, server có còn từ chối khi họ không có quyền không? Nếu không, flag đang bị dùng như một security boundary sai chỗ.

## 7. Client-side flag và server-side flag

### 7.1. Client-side evaluation

Flag được gửi tới browser hoặc mobile app để quyết định hiển thị UI hoặc hành vi phía client.

Đặc điểm:

- Giá trị có thể được quan sát qua network, memory hoặc bundle.
- Người dùng có thể sửa JavaScript, local state hoặc request.
- Context do client gửi có thể bị giả mạo.
- Không thể giữ bí mật trong public client.
- Không được dựa vào UI visibility để bảo vệ API hoặc dữ liệu.

Client-side flag phù hợp cho presentation, trải nghiệm người dùng và rollout giao diện. Nếu flag ảnh hưởng hành động nhạy cảm, server phải đánh giá policy độc lập.

### 7.2. Server-side evaluation

Flag được đánh giá trong backend, worker hoặc service đáng tin cậy. Context nên lấy từ identity và dữ liệu đã xác minh phía server.

Kiểm soát:

- SDK dùng credential dành riêng cho server.
- Credential không được đóng gói vào client.
- Quyền đọc flag được giới hạn theo project/environment.
- Context được tạo từ authenticated principal và resource lookup.
- Server không nhận quyết định quyền từ client.
- Có timeout, cache và fallback rõ ràng.
- Evaluation log không ghi dữ liệu nhạy cảm thừa.

Một hệ thống có thể dùng cả client-side và server-side evaluation cho cùng tính năng, nhưng hai bên không được coi kết quả của nhau là bằng chứng authorization.

## 8. Không đặt secret trong flag hoặc client configuration

Feature flag thường được phân phối tới nhiều runtime và đôi khi tới client. Vì vậy không dùng flag value làm kho lưu secret.

Không lưu trong flag:

- Password, API key, access token hoặc refresh token.
- Private key, signing key hoặc certificate private material.
- Connection string có credential.
- Recovery code hoặc session secret.
- Encryption key.
- Dữ liệu cá nhân hoặc thông tin khách hàng không cần cho targeting.

Nếu cần điều khiển việc sử dụng secret, flag chỉ nên bật/tắt một code path; secret được lấy từ secret manager bằng workload identity và quyền tối thiểu. Không đưa secret vào description, targeting rule, experiment metadata hoặc audit note.

Giá trị flag client-side phải được coi là có thể công khai. Một chuỗi khó đoán hoặc mã hóa nhẹ không biến flag thành secret.

## 9. Naming, description và metadata

Flag key và description cần giúp người vận hành hiểu tác động, owner và thời hạn.

Quy ước nên có:

- Key ổn định, duy nhất trong project.
- Prefix hoặc namespace theo service/domain.
- Mô tả hành vi, không chỉ ghi "new feature".
- Owner kỹ thuật và owner nghiệp vụ.
- Ticket hoặc release reference.
- Ngày tạo, ngày review và ngày dự kiến xóa.
- Environment và loại flag.
- Default/fallback behavior.
- Mức tác động và yêu cầu approval.
- Link tới runbook hoặc rollback procedure.

Tránh tên như `temporary`, `test2`, `new-feature-final` mà không có ngữ cảnh. Không đưa username, email hoặc dữ liệu cá nhân vào flag key. Metadata cần đủ để tìm người chịu trách nhiệm khi có flag bất thường.

## 10. Targeting rule và evaluation context

Targeting rule xác định ai hoặc workload nào nhận giá trị flag. Điều kiện có thể dựa trên user, tenant, region, plan, app version, device hoặc cohort.

Rủi ro:

- Caller tự gửi tenant ID hoặc role để thỏa rule.
- Rule có wildcard hoặc điều kiện quá rộng.
- Segment chứa người dùng đã rời tổ chức.
- Attribute cũ được cache sau khi quyền thay đổi.
- Rule theo IP bị ảnh hưởng bởi NAT, proxy hoặc VPN.
- Một lỗi cú pháp khiến rule match tất cả.
- Thứ tự rule làm một nhóm nhạy cảm được bật ngoài ý muốn.

Nguyên tắc:

- Context nhạy cảm được lấy từ nguồn server đã xác minh.
- Không tin role, tenant, isAdmin hoặc entitlement do client tự khai báo.
- Dùng allowlist cho nhóm đặc quyền.
- Review rule trước khi áp dụng production.
- Kiểm tra default và fallthrough rule.
- Giới hạn số attribute và kích thước context.
- Ghi version của rule và evaluation result.
- Kiểm tra thay đổi khi user hoặc tenant bị disable.

Targeting quyết định flag value, không thay thế authorization theo resource. Ngay cả khi một user match rule, request cụ thể vẫn phải được kiểm tra quyền.

## 11. Tenant isolation và phân vùng dữ liệu

Trong ứng dụng multi-tenant, flag có thể bật tính năng theo tenant hoặc gói dịch vụ. Nếu context sai, một tenant có thể nhận tính năng, dữ liệu hoặc route dành cho tenant khác.

Kiểm soát:

- Tenant context lấy từ authenticated session hoặc token đã xác minh.
- Server kiểm tra user thuộc tenant trước khi evaluate.
- Flag key và rule có namespace phù hợp.
- Không cho caller tự chọn tenant chỉ bằng query parameter.
- Tách project/environment nếu yêu cầu cách ly mạnh.
- Kiểm thử tenant A không thể tác động evaluation của tenant B.
- Không đưa PII hoặc identifier nhạy cảm vào targeting log.
- Xử lý tenant merge, split, suspend và deletion.
- Review segment khi entitlement hoặc hợp đồng thay đổi.

Nếu flag service hỗ trợ shared project, policy cần giới hạn ai được tạo rule và đọc evaluation data theo tenant. Không xem tenant ID trong client context là nguồn sự thật.

## 12. Control plane và quyền quản trị flag

Dashboard và API quản trị là control plane có thể thay đổi hành vi của nhiều workload. Cần bảo vệ chúng như hệ thống quản trị production.

Kiểm soát:

- SSO và MFA cho admin.
- RBAC/ABAC theo project, environment và action.
- Tách quyền read, create, edit, approve, archive và delete.
- Giới hạn service account và API token.
- Không dùng shared admin account.
- Bảo vệ session và recovery method.
- Review thành viên project và vendor support access.
- Hạn chế quyền tạo targeting segment hoặc sửa security-sensitive flag.
- Yêu cầu approval cho thay đổi production có tác động lớn.
- Bật audit log và gửi ra hệ thống độc lập.

Quyền quản trị flag có thể tương đương quyền thay đổi hành vi ứng dụng production. Cần đưa nó vào privileged access review và identity lifecycle.

## 13. API token, SDK key và credential scope

Flag platform thường có nhiều loại key: client SDK key, server SDK key, API token và service credential. Chúng có quyền và mức độ bí mật khác nhau.

Rà soát:

- Key nào được phép đọc evaluation config?
- Key nào có thể sửa hoặc xóa flag?
- Key có giới hạn project và environment không?
- Client key có được thiết kế để public không?
- Server key có bị bundle vào browser/mobile artifact không?
- API token có scope hẹp và expiry không?
- Có rotation và revoke procedure không?
- Log hoặc telemetry có làm lộ key không?
- CI/CD secret có được giới hạn cho release workflow?
- Token cũ còn tồn tại sau khi owner/service bị xóa không?

Tên gọi client key không đủ để kết luận an toàn khi public; đọc chính sách của SDK/vendor. Chỉ đưa key được thiết kế công khai vào client. API token có quyền sửa cấu hình phải giữ trong secret manager.

## 14. Phân phối cấu hình, integrity và transport

SDK có thể lấy flag qua polling, streaming update, bootstrap payload hoặc file cấu hình. Cần bảo vệ nguồn cấu hình và tính toàn vẹn trong quá trình phân phối.

Kiểm soát:

- Dùng TLS và xác minh certificate.
- Chỉ kết nối tới endpoint được cấu hình tin cậy.
- Xác thực SDK theo cơ chế được hỗ trợ.
- Hạn chế quyền đọc config theo environment.
- Xác minh signature hoặc integrity metadata nếu nền tảng hỗ trợ.
- Bảo vệ file config trong repository và deployment.
- Không cho request tùy ý chỉ định config URL.
- Quản lý DNS, proxy và egress.
- Có version hoặc revision để phát hiện config rollback.
- Theo dõi config source và last successful update.

TLS bảo vệ kênh truyền nhưng không ngăn admin hợp lệ hoặc token bị chiếm thay đổi cấu hình. Cần kết hợp authentication, authorization, approval và audit ở control plane.

## 15. Cache, stale value và consistency

SDK thường cache flag để giảm latency và tiếp tục hoạt động khi flag service tạm gián đoạn. Cache tạo rủi ro khi giá trị đã bị thu hồi nhưng runtime vẫn dùng cấu hình cũ.

Cần xác định:

- Cache TTL và refresh interval.
- Hành vi khi stream/polling bị gián đoạn.
- Cách xử lý stale configuration.
- Thời gian tối đa để kill switch có hiệu lực.
- Cache có tồn tại qua restart không?
- Có thể invalidate theo flag hoặc project không?
- Có version/revision và timestamp không?
- Clock skew ảnh hưởng expiry ra sao?
- Nhiều instance có thể dùng giá trị khác nhau bao lâu?
- Có metric cho last update và stale state không?

Với flag điều khiển bảo mật hoặc hành động nguy hiểm, cần fail-safe behavior được thiết kế rõ. Có thể cần chặn hành động nhạy cảm khi không xác minh được policy mới, trong khi các chức năng ít rủi ro có thể dùng last-known-good trong thời gian giới hạn. Không áp dụng một fallback chung cho mọi flag.

## 16. Default value và fail-open/fail-closed

Default value được dùng khi flag chưa tồn tại, chưa tải được hoặc evaluation thất bại. Đây là một phần của security design.

Chọn fallback theo tác động:

- Tính năng mới có thể gây thay đổi dữ liệu: mặc định tắt.
- Tích hợp ngoài đang gây sự cố: kill switch cần trạng thái an toàn được xác định.
- Chức năng bảo vệ hoặc kiểm tra quyền: không được mặc định bỏ qua.
- UI experiment: có thể dùng control/default cohort.
- Migration write path: tránh bật ghi kép hoặc chuyển nguồn khi chưa xác nhận.

Không mặc định false luôn an toàn. Nếu flag false làm tắt logging hoặc security monitoring, fallback đó có thể nguy hiểm. Cũng không mặc định true để hệ thống hoạt động; fail-open có thể mở quyền hoặc bỏ qua kiểm soát. Mỗi flag nhạy cảm cần ghi rõ failure mode, owner và test case.

## 17. Rollout percentage và cohort

Rollout theo tỷ lệ giúp bật tính năng từng phần. Tuy nhiên, phần trăm không phải ranh giới bảo mật và có thể tạo hành vi không nhất quán.

Kiểm soát:

- Xác định cohort bằng identifier ổn định, không dùng dữ liệu nhạy cảm.
- Giới hạn environment và tenant.
- Đánh giá blast radius ở mỗi bước rollout.
- Theo dõi lỗi, latency, data integrity và security signal.
- Có ngưỡng tự dừng hoặc rollback.
- Không dùng rollout percentage để quyết định quyền truy cập.
- Kiểm tra phân phối khi thay đổi salt hoặc hashing strategy.
- Tránh rollout ngẫu nhiên cho thao tác có side effect không thể đảo ngược.
- Ghi lại từng thay đổi percentage và thời điểm.

Với migration hoặc tính năng ghi dữ liệu, cần đảm bảo tương thích và idempotency giữa cohort cũ/mới. Rollout cần có kế hoạch xử lý dữ liệu đã được ghi bởi nhánh mới nếu phải rollback.

## 18. Kill switch và emergency disable

Kill switch cho phép dừng nhanh một tính năng, integration hoặc workflow khi phát hiện lỗi hoặc rủi ro. Nó có thể giảm blast radius nhưng bản thân nó là quyền điều khiển nhạy cảm.

Thiết kế:

- Xác định rõ hành vi bị dừng và hành vi vẫn cần hoạt động.
- Có owner trực và runbook kích hoạt.
- Quyền toggle giới hạn cho role được chỉ định.
- Cảnh báo độc lập khi trạng thái thay đổi.
- Thời gian propagation được đo và đặt mục tiêu.
- Kiểm tra cache và instance chưa nhận update.
- Có cơ chế local fallback nếu flag service mất kết nối.
- Xác minh tắt flag không làm mất dữ liệu đang xử lý.
- Có quy trình khôi phục và approval khi bật lại.
- Ghi lại incident reference và lý do.

Kill switch không nên là công tắc duy nhất để ngăn hành động nguy hiểm. Với thao tác có tác động lớn, cần có authorization và control độc lập tại server hoặc downstream.

## 19. Thay đổi flag qua CI/CD và configuration-as-code

Một số tổ chức quản lý flag bằng API, pipeline hoặc file cấu hình có version control. Điều này tạo cơ hội review nhưng cũng thêm quyền đặc biệt vào CI/CD.

Kiểm soát:

- Quản lý config trong repository được bảo vệ.
- Review và approval cho thay đổi production.
- Pipeline dùng identity riêng và scope hẹp.
- Không lưu API token trong source.
- Chỉ deploy config từ branch/tag được bảo vệ.
- Kiểm tra schema, environment và allowed flag keys.
- Phát hiện thay đổi ngoài pipeline.
- Ghi commit SHA, pipeline run và config revision.
- Tách quyền đọc config khỏi quyền apply.
- Có rollback tới revision đã xác minh.

Không để pipeline của pull request không tin cậy truy cập API token production. Nếu dashboard cho phép chỉnh sửa trực tiếp, cần phát hiện drift và đồng bộ trạng thái thực tế về repository hoặc inventory.

## 20. Flag trong database migration và thay đổi dữ liệu

Flag thường điều khiển chuyển đổi từ schema hoặc data path cũ sang mới. Lỗi flag có thể gây ghi sai, mất dữ liệu hoặc tạo trạng thái không nhất quán.

Các pattern cần kiểm soát:

- Expand-and-contract schema migration.
- Dual read hoặc dual write.
- Shadow traffic.
- Backfill và reconciliation.
- Cutover theo tenant hoặc cohort.
- Rollback và forward-fix.

Rủi ro:

- Hai nhánh ghi khác nhau tạo dữ liệu lệch.
- Flag bị bật trước khi schema đã sẵn sàng.
- Rollback code nhưng không rollback dữ liệu.
- Cache khiến một số instance dùng path cũ, số khác dùng path mới.
- Targeting rule bỏ sót tenant.
- Backfill chạy lại tạo duplicate.

Cần xác định thứ tự deploy schema, code và flag; kiểm tra idempotency; ghi metric đối soát; và có kế hoạch xử lý dữ liệu đã thay đổi trước khi chuyển ngược.

## 21. Experiment flag, privacy và dữ liệu targeting

Experiment có thể phân nhóm người dùng và thu thập event để so sánh hành vi. Dữ liệu targeting và analytics có thể chứa thông tin cá nhân hoặc thuộc tính nhạy cảm.

Nguyên tắc:

- Chỉ thu thập attribute cần thiết.
- Không dùng dữ liệu nhạy cảm làm targeting attribute nếu không có cơ sở và kiểm soát phù hợp.
- Ưu tiên identifier giả danh hoặc cohort ID.
- Giới hạn quyền xem audience và experiment result.
- Đặt retention và deletion policy.
- Không ghi PII trong flag key hoặc event label.
- Xem xét data residency và vendor/subprocessor.
- Kiểm tra SDK có gửi context hoặc telemetry ra ngoài không.
- Có cơ chế opt-out hoặc consent khi yêu cầu.
- Không dùng experiment assignment làm authorization.

Experiment không nên vô tình bật chức năng xử lý dữ liệu nhạy cảm cho người tham gia ngoài phạm vi. Cần kiểm tra cả assignment rule lẫn server-side permission.

## 22. Observability, audit và drift detection

Cần phân biệt hai loại bằng chứng:

- **Configuration audit:** ai đã tạo, sửa, bật, tắt hoặc xóa flag và rule nào thay đổi.
- **Evaluation telemetry:** runtime đã đánh giá flag nào, với phiên bản cấu hình nào và kết quả ra sao.

Audit nên ghi:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm thay đổi |
| Actor / principal | Người hoặc service thực hiện |
| Action | Create, update, enable, disable, archive |
| Flag key | Đối tượng thay đổi |
| Project / environment | Phạm vi |
| Old/new revision | So sánh cấu hình |
| Rule/targeting diff | Nội dung thay đổi đã kiểm soát |
| Approval / ticket | Căn cứ thay đổi |
| API / client identity | Nguồn yêu cầu |
| Result | Thành công hoặc bị từ chối |

Evaluation telemetry có thể gồm flag key, config revision, service, environment, evaluation reason và fallback status. Tránh ghi user attribute nhạy cảm hoặc payload đầy đủ.

Drift detection cần phát hiện dashboard change ngoài pipeline, flag không có owner, flag production thay đổi ngoài giờ, token mới, rule quá rộng và flag không được đánh giá trong thời gian dài.

## 23. Monitoring và cảnh báo

Các tín hiệu hữu ích:

- Flag nhạy cảm chuyển từ off sang on.
- Thay đổi targeting từ nhóm nhỏ sang toàn bộ user/tenant.
- Thay đổi environment hoặc project scope.
- Principal mới hoặc service account lạ sửa flag.
- API token được tạo, rotate hoặc dùng từ runner không dự kiến.
- Flag service không khả dụng hoặc SDK dùng stale config.
- Kill switch không propagation trong thời gian mục tiêu.
- Evaluation error hoặc fallback rate tăng.
- Client và server có kết quả flag khác nhau bất thường.
- Một cohort có lỗi hoặc side effect tăng mạnh.
- Flag cũ tiếp tục điều khiển code path không còn owner.
- Config revision thay đổi mà không có approval/ticket.

Cảnh báo cần liên kết tới owner và runbook. Với flag điều khiển security control, alert phải tới security operations qua kênh có khả năng hoạt động độc lập với flag platform.

## 24. Vòng đời flag và loại bỏ flag cũ

Flag tạm thời thường tồn tại lâu hơn dự kiến. Flag cũ làm tăng số nhánh code, tạo trạng thái chưa được kiểm thử và khiến hành vi runtime khó dự đoán.

Vòng đời đề xuất:

1. Tạo flag với owner, mục đích, loại và ngày review.
2. Định nghĩa default, targeting và fallback.
3. Review code path và security impact.
4. Triển khai code với flag ở trạng thái an toàn.
5. Bật trong development/staging.
6. Rollout theo cohort có giám sát.
7. Xác nhận tính năng ổn định.
8. Chuyển flag sang trạng thái cuối cùng.
9. Xóa flag khỏi code và config.
10. Archive metadata và giữ audit theo retention.

Không chỉ archive flag trong dashboard nếu code vẫn còn nhánh điều kiện. Cần xóa call site, rule, segment, SDK config và test không còn cần thiết. Flag security-sensitive hoặc kill switch có thể cần vòng đời dài hơn nhưng vẫn phải có owner và review.

## 25. Kiểm thử feature flag có phạm vi

Kiểm thử cần bao phủ các trạng thái và chuyển đổi, không chỉ hai giá trị true/false.

### 25.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Default | Flag chưa có hoặc chưa tải | Hành vi fallback an toàn |
| Enabled | Flag bật trong scope được phép | Tính năng hoạt động theo policy |
| Disabled | Flag tắt | Code path mới không được thực thi |
| Client tampering | Sửa flag value trong browser/request | Server vẫn kiểm tra authorization |
| Tenant isolation | Thay tenant context | Không nhận flag hoặc dữ liệu của tenant khác |
| Targeting | Rule match/non-match | Đúng cohort và đúng fallback |
| Admin authorization | Principal không có quyền sửa flag | Bị từ chối |
| Production approval | Thay đổi nhạy cảm không có approval | Không được apply |
| Stale cache | SDK mất kết nối sau khi flag đổi | Hành vi trong giới hạn TTL/fallback |
| Kill switch | Tắt tính năng khi incident giả lập | Propagation trong mục tiêu |
| Rollback | Trở lại revision trước | Không gây sai lệch dữ liệu |
| Migration | Chuyển read/write path | Reconciliation đạt |
| SDK failure | Timeout hoặc malformed config | Không bypass security control |
| Secret exposure | Inspect client bundle/config | Không có credential bí mật |
| Audit | Toggle và denied update | Có log actor, diff và result |
| Cleanup | Xóa flag khỏi code/config | Không còn evaluation call site |

### 25.2. Phương pháp

- Dùng project và environment test.
- Dùng tenant/user giả lập và dữ liệu không nhạy cảm.
- Test server-side authorization độc lập với flag.
- Kiểm tra cả client, backend, worker và cache.
- Mô phỏng flag service unavailable hoặc config lỗi.
- Kiểm tra rollout, pause, rollback và kill switch.
- Xác minh audit log và alert.
- Ghi flag key, config revision, environment và kết quả.
- Dọn test flag và credential sau khi hoàn tất.

### 25.3. Giới hạn an toàn

- Không bật flag production có thể gây giao dịch hoặc thay đổi dữ liệu thật chỉ để test.
- Không thử sửa flag của tenant khác ngoài môi trường được phê duyệt.
- Không dùng API token production trong test client.
- Không tắt authorization hoặc audit để kiểm tra flag.
- Không tạo rollout lớn gây tải ngoài kế hoạch.
- Dừng nếu flag test có thể ảnh hưởng production workload.

## 26. Ứng phó khi feature flag bị lạm dụng

Khi phát hiện flag bị bật sai, targeting bị sửa hoặc control plane bị compromise:

1. Xác định flag key, project, environment và config revision.
2. Xác định actor, API token, session hoặc pipeline đã thay đổi.
3. Đánh giá hành vi và tài sản được mở bởi flag.
4. Tạm dừng rollout hoặc áp dụng kill switch theo runbook nếu phù hợp.
5. Thu hồi session/token và khóa principal bị compromise.
6. Khôi phục revision đã xác minh hoặc apply cấu hình containment.
7. Kiểm tra cache, SDK instance và thời gian propagation.
8. Xác minh server-side authorization vẫn hoạt động.
9. Kiểm tra request, data access, transaction và downstream side effect.
10. Lưu audit, evaluation telemetry và incident evidence.
11. Rotate credential và review trust policy.
12. Xác định các tenant/user/workload bị ảnh hưởng.
13. Hậu kiểm, sửa rule và bổ sung test để ngăn tái diễn.

Không chỉ tắt flag rồi kết luận sự cố đã kết thúc. Cần xác minh các instance đã nhận cấu hình mới, cache cũ đã hết hiệu lực và side effect đã xảy ra được đối soát.

## 27. Sai lầm thường gặp

**Dùng flag làm authorization.** Người dùng có thể sửa giá trị client-side. Kiểm tra quyền tại server trên mỗi request nhạy cảm.

**Đưa secret vào flag.** Flag có thể được phân phối tới nhiều client và log. Lưu secret trong secret manager.

**Cho mọi developer sửa flag production.** Một thay đổi nhỏ có thể mở tính năng diện rộng. Giới hạn role và yêu cầu approval theo impact.

**Dùng targeting attribute do client tự khai báo.** User có thể giả mạo tenant hoặc role. Tạo context từ identity và dữ liệu server đã xác minh.

**Không định nghĩa fallback.** SDK outage có thể khiến ứng dụng bật nhầm nhánh. Đặt failure mode riêng cho từng flag.

**Dùng cùng fallback cho mọi flag.** False có thể tắt security monitoring; true có thể mở hành động nhạy cảm. Đánh giá theo tác động.

**Tin kill switch có hiệu lực tức thời.** Cache và polling delay có thể giữ flag cũ. Đo propagation và có control độc lập cho hành động nguy hiểm.

**Không audit thay đổi flag.** Khó xác định ai đã mở chức năng. Ghi actor, diff, revision và approval.

**Không xóa flag sau rollout.** Code path và trạng thái chưa được kiểm thử tiếp tục tồn tại. Đặt expiry và cleanup owner.

**Dùng rollout percentage làm kiểm soát quyền.** Cohort không phải security boundary. Authorization phải độc lập.

**Chỉ test UI.** API có thể vẫn gọi trực tiếp code path. Test backend, worker và downstream.

**Không kiểm tra migration side effect.** Rollback flag không tự hoàn tác dữ liệu. Có reconciliation và recovery plan.

## 28. Checklist rà soát feature flag

- [ ] Đã kiểm kê flag, owner, service, environment và evaluation location.
- [ ] Mỗi flag có mục đích, type, impact và ngày review.
- [ ] Flag nhạy cảm có owner và approval policy rõ.
- [ ] Feature flag không được dùng thay authentication hoặc authorization.
- [ ] Server kiểm tra quyền độc lập với giá trị flag từ client.
- [ ] Client bundle không chứa secret hoặc server API token.
- [ ] Targeting context lấy từ identity và dữ liệu server đã xác minh.
- [ ] Tenant isolation được kiểm tra.
- [ ] Control plane dùng SSO/MFA và RBAC phù hợp.
- [ ] Quyền read, edit, approve, archive và delete được tách.
- [ ] API token có scope hẹp, rotation và revocation.
- [ ] Config delivery dùng TLS và endpoint tin cậy.
- [ ] Cache TTL, stale value và fallback được định nghĩa.
- [ ] Flag security-sensitive có failure mode được review.
- [ ] Rollout có cohort, blast-radius limit và rollback.
- [ ] Kill switch có owner, runbook và propagation test.
- [ ] CI/CD thay đổi config có protected workflow và approval.
- [ ] Migration flag có data reconciliation và recovery plan.
- [ ] Experiment context giảm thiểu dữ liệu cá nhân.
- [ ] Audit ghi actor, config diff, revision và result.
- [ ] Monitoring phát hiện thay đổi nhạy cảm và drift.
- [ ] Flag cũ có expiry, cleanup owner và removal evidence.
- [ ] Có test client tampering, tenant isolation, stale cache và SDK failure.
- [ ] Có incident playbook cho control plane/token compromise.

## 29. Đầu ra cần có

Một hoạt động rà soát feature flag nên tạo ra:

1. **Feature flag inventory:** key, type, owner, service, environment, default và expiry.
2. **Flag impact matrix:** hành vi được mở, dữ liệu, quyền và downstream effect.
3. **Evaluation architecture:** client/server/worker, SDK, config source và cache path.
4. **Authorization boundary map:** flag condition, server-side permission check và resource ownership.
5. **Targeting policy:** trusted context, tenant isolation, segment và rule review.
6. **Control-plane access matrix:** principal, action, project, environment và approval.
7. **Credential register:** client/server/API key classification, scope, owner và rotation.
8. **Fallback standard:** default, stale value, timeout và fail-open/fail-closed decision.
9. **Rollout and kill-switch runbook:** cohort, threshold, pause, rollback và propagation target.
10. **Lifecycle register:** creation, review, expiry, archive và code cleanup.
11. **Audit/monitoring plan:** config change, evaluation, drift, alert và retention.
12. **Test evidence:** flag key, revision, environment, principal, scenario và result.
13. **Incident playbook:** contain, revoke token, restore config, verify cache và reconcile side effect.
14. **Exception register:** legacy flag, broad admin role, missing owner và remediation deadline.

Các đầu ra cần liên kết mỗi flag với code path, owner, quyền thay đổi, context đánh giá, runtime chịu tác động và cách khôi phục. Khi một flag mới được thêm hoặc một rule production thay đổi, nhóm có thể xác định chính xác hành vi nào được mở, ai được phép thay đổi và cách xác minh rằng quyền truy cập vẫn được thực thi độc lập.

Feature flag giúp thay đổi hành vi ứng dụng nhanh và có kiểm soát, nhưng cũng tạo một control plane có thể mở rộng attack surface. Khi flag được phân loại theo tác động, quản trị bằng identity và quyền hẹp, context được xác minh, fallback rõ ràng, thay đổi có audit, rollout có giới hạn và authorization luôn được thực thi ở server, tổ chức có thể tận dụng feature flag mà không biến nó thành đường bypass bảo mật.

