# Feature flag service

Feature flag service là hệ thống quản lý các cờ tính năng và quy tắc quyết định tính năng nào được bật cho người dùng, nhóm người dùng, tenant hoặc môi trường cụ thể. Ứng dụng tích hợp SDK hoặc API để đánh giá flag khi xử lý request hoặc hiển thị giao diện. Đội sản phẩm và vận hành có thể dùng flag để rollout theo tỷ lệ, thử nghiệm A/B, giới hạn tính năng theo tenant, tắt nhanh chức năng gặp sự cố hoặc điều khiển hành vi ứng dụng mà không cần phát hành image mới.

Trong quản lý admin và operations attack surface, feature flag service là một control plane có thể thay đổi hành vi runtime của nhiều ứng dụng. Người có quyền sửa targeting rule có thể bật tính năng chưa sẵn sàng, mở endpoint thử nghiệm, thay đổi luồng thanh toán, tắt kiểm tra hoặc tác động đến một tenant cụ thể. Nếu SDK key, admin credential hoặc pipeline token bị lộ, attacker có thể đọc cấu hình hoặc thay đổi flag. Nếu ứng dụng coi flag là cơ chế authorization, người dùng có thể thao túng client-side state để truy cập chức năng mà server chưa bảo vệ.

Mục tiêu là kiểm kê service, project, environment, flag, rule, segment, SDK, identity và consumer; bảo vệ quyền quản trị; phân tách client-side và server-side credential; kiểm soát targeting và rollout; quản lý dữ liệu context; giám sát thay đổi; và có quy trình rollback/kill switch an toàn. Inventory cần liên kết từng flag với owner, mục đích, ứng dụng, environment, data classification, evaluation mode, rule scope, expiry, approval và bằng chứng xác minh.

## 1. Feature flag service là gì?

Feature flag (còn gọi là feature toggle) là một giá trị hoặc quy tắc điều khiển hành vi của ứng dụng tại runtime. Flag có thể bật/tắt một tính năng, chọn một implementation, thay đổi cấu hình hiển thị hoặc phân nhóm người dùng cho một thử nghiệm.

Feature flag service thường cung cấp:

- **Flag registry:** nơi khai báo tên, loại dữ liệu, mô tả, owner và trạng thái của flag.
- **Targeting rules:** quy tắc chọn người dùng, tenant, region, account hoặc thuộc tính context được phép.
- **Segments:** nhóm đối tượng dùng chung trong nhiều rule.
- **Rollout:** bật flag theo tỷ lệ hoặc theo nhóm được chọn.
- **Experimentation:** phân nhóm treatment/control và thu thập metric.
- **SDK/API:** thư viện hoặc endpoint để ứng dụng đánh giá flag.
- **Admin console:** giao diện quản trị flag, project, environment và quyền.
- **Audit/change history:** ghi nhận ai thay đổi rule, lúc nào và giá trị trước/sau.

Một flag có thể được đánh giá tại server, browser, mobile app, edge worker hoặc offline bằng cấu hình được cache. Mỗi mô hình có ranh giới tin cậy và rủi ro khác nhau; cần biết giá trị flag được tính ở đâu, ai có thể sửa nguồn và ai có thể quan sát kết quả.

## 2. Feature flag service nằm ở đâu trong admin/operations attack surface?

Feature flag service nằm giữa control plane quản trị và runtime của ứng dụng:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Admin console | Tạo flag, rule, segment và quyền | Account takeover, unauthorized change |
| Management API | Tự động hóa thay đổi cấu hình | Token quá quyền, pipeline compromise |
| Flag registry | Lưu định nghĩa và metadata | Flag không owner, stale hoặc cấu hình sai |
| Environment/project | Phân tách dev, staging và production | Cross-environment change |
| Targeting engine | Đánh giá rule và segment | Sai điều kiện, tenant exposure |
| SDK/API endpoint | Phân phối config hoặc đánh giá flag | Key leakage, endpoint abuse |
| Client SDK | Đọc flag trong browser/mobile | Public config, tampering, stale state |
| Server SDK | Đánh giá flag trong backend | Secret key exposure, overprivilege |
| Context provider | Cung cấp user/tenant attributes | PII leakage, identity spoofing |
| CI/CD/GitOps | Triển khai flag hoặc rule | Pipeline identity và config drift |
| Experiment/analytics | Thu thập exposure và outcome | Data leakage, metric manipulation |
| Audit/monitoring | Theo dõi thay đổi và trạng thái | Thiếu bằng chứng, log exposure |

Một thay đổi flag có thể tác động nhiều service cùng lúc. Inventory phải cho biết flag nào được ứng dụng nào đọc, SDK nào đang dùng, môi trường nào bị ảnh hưởng và ai có quyền thay đổi.

## 3. Control plane và evaluation plane

Nên phân biệt hai mặt phẳng:

- **Control plane:** admin console, management API, project/environment settings, flag definitions, targeting rules, segments, approval và audit.
- **Evaluation plane:** SDK, local evaluation engine, remote evaluation endpoint, cached configuration và kết quả flag mà ứng dụng sử dụng.

Control plane quyết định cấu hình được phát hành; evaluation plane phân phối hoặc tính kết quả ở runtime. Bảo vệ một plane không tự bảo vệ plane còn lại. Ví dụ, admin console có MFA nhưng server SDK key bị lộ vẫn có thể làm lộ dữ liệu flag; hoặc SDK key chỉ đọc bị lộ có thể cho phép quan sát cấu hình mà ứng dụng không muốn công khai.

```mermaid
flowchart TD
    A[Admin / Product Owner] --> C[Feature Flag Control Plane]
    P[CI/CD Identity] --> C
    C --> R[Flag Registry / Rules / Segments]
    R --> D[Config Distribution]
    D --> S[Server SDK]
    D --> B[Browser / Mobile SDK]
    S --> E[Backend Evaluation]
    B --> U[Client UI Evaluation]
    E --> API[Protected Application API]
    C --> L[Audit / Change Monitoring]
    S --> M[Evaluation Metrics]
    B --> M
```

Không dùng quyền đọc flag để cấp quyền quản trị rule. Tách quyền xem cấu hình, đánh giá flag, sửa targeting, quản lý SDK credential và quản trị organization/project.

## 4. Các loại flag và tác động bảo mật

Không phải flag nào cũng có cùng mức rủi ro. Cần phân loại theo hành vi mà flag điều khiển.

| Loại flag | Ví dụ | Tác động nếu bị thay đổi trái phép |
|---|---|---|
| Release flag | Bật giao diện checkout mới | Phát hành tính năng chưa sẵn sàng |
| Kill switch | Tắt xử lý một luồng lỗi | Có thể làm gián đoạn dịch vụ hoặc bỏ qua quy trình |
| Permission-related flag | Hiển thị chức năng theo nhóm | Có nguy cơ bị nhầm với authorization |
| Operational flag | Chọn backend hoặc thuật toán | Có thể chuyển traffic hoặc làm quá tải dependency |
| Experiment flag | Phân nhóm A/B | Sai lệch metric hoặc tác động trải nghiệm |
| Tenant flag | Bật tính năng cho tenant cụ thể | Cross-tenant exposure nếu targeting sai |
| Configuration flag | Điều khiển giới hạn, endpoint hoặc mode | Có thể làm yếu kiểm soát hoặc thay đổi data flow |

Flag điều khiển payment, identity, export, admin interface, data access, encryption hoặc security control cần mức bảo vệ cao hơn flag chỉ thay đổi màu sắc giao diện. Mỗi flag nên có impact classification và người chịu trách nhiệm.

## 5. Flag không thay thế authentication và authorization

Feature flag thường được dùng để quyết định có hiển thị hoặc kích hoạt một tính năng hay không. Nó không tự xác minh danh tính và không đảm bảo người dùng có quyền thực hiện hành động.

Các nguyên tắc:

- Backend phải kiểm tra authentication và authorization trên mọi API nhạy cảm.
- Không dùng flag phía browser/mobile làm ranh giới quyền truy cập dữ liệu.
- Không coi giá trị isAdmin, canExport hoặc premiumEnabled trong client state là bằng chứng quyền.
- Flag có thể kiểm soát rollout giao diện, nhưng server phải kiểm tra role, ownership, tenant và policy.
- Không gửi dữ liệu nhạy cảm xuống client với giả định UI sẽ ẩn đi khi flag false.
- Kiểm thử API trực tiếp khi flag tắt và khi người dùng sửa client state.

Ví dụ: flag invoice-export-ui-v2 có thể bật nút export mới. Endpoint export vẫn phải xác minh quyền export, phạm vi invoice và tenant ở backend. Nếu chỉ ẩn nút trong UI, người dùng vẫn có thể gọi endpoint trực tiếp.

## 6. Project và environment separation

Feature flag service thường hỗ trợ organization, project, environment hoặc SDK environment. Phân tách này giới hạn phạm vi cấu hình và credential giữa development, staging, production và các sản phẩm.

Rà soát:

- Production có project/environment riêng theo mô hình dịch vụ không?
- SDK key có scope theo project và environment không?
- Dev/test identity có thể sửa flag production không?
- Flag names giống nhau giữa environment có được quản lý đồng bộ không?
- Rule và segment có thể được promote qua môi trường bằng quy trình review không?
- Có shared project khiến nhiều ứng dụng có thể đọc flag của nhau không?
- Pipeline deploy có quyền chỉ trên environment đích không?
- Có môi trường sandbox chứa dữ liệu thật hoặc credential production không?

Không dựa vào tên environment để tạo ranh giới bảo mật. Cần xác minh quyền thực tế và scope của API key. Nếu service không hỗ trợ project separation đủ chặt, cân nhắc tổ chức hoặc tenant riêng cho workload có mức tin cậy khác nhau.

## 7. Admin identity và bảo vệ console

Admin console có thể thay đổi hành vi runtime của ứng dụng; do đó tài khoản quản trị là một identity có tác động cao.

Kiểm soát:

- Dùng SSO/federation và MFA cho administrator.
- Bắt buộc MFA hoặc step-up authentication cho thao tác production nhạy cảm nếu nền tảng hỗ trợ.
- Tách role organization admin, project admin, flag editor, approver, viewer và auditor.
- Dùng named account; không chia sẻ tài khoản quản trị.
- Thu hồi tài khoản khi nhân sự rời nhóm hoặc đổi vai trò.
- Giới hạn session lifetime, recovery flow và trusted device theo policy.
- Theo dõi đăng nhập bất thường, MFA reset và thay đổi role.
- Review thành viên organization/project định kỳ.
- Dùng break-glass account có giám sát và kiểm tra sau sử dụng.

Không cấp organization admin cho người chỉ cần sửa một flag hoặc xem experiment. Quyền quản trị cần giới hạn theo project/environment và được rà soát như quyền production infrastructure.

## 8. RBAC và quyền quản lý flag

Quyền trong feature flag service có thể gồm xem, đánh giá, tạo, sửa, archive, xóa flag, quản lý segment, thay rule, promote environment, quản lý key, tạo user và thay organization settings.

Mô hình quyền gợi ý:

| Vai trò | Quyền phù hợp |
|---|---|
| Viewer | Xem flag, trạng thái và lịch sử trong scope |
| Developer | Tạo/sửa flag dev hoặc flag được giao |
| Release operator | Thay rollout trong environment được phê duyệt |
| Approver | Phê duyệt thay đổi production có tác động cao |
| Experiment analyst | Xem experiment và metric, không sửa security-sensitive rule |
| Security auditor | Đọc policy, access và audit evidence |
| Project admin | Quản lý project, thành viên và cấu hình được giao |
| Organization admin | Quản trị toàn tổ chức, số lượng rất hạn chế |

Nguyên tắc:

- Tách quyền tạo flag khỏi quyền bật production.
- Tách quyền sửa rule khỏi quyền quản lý identity và credential.
- Hạn chế wildcard hoặc quyền quản trị toàn project.
- Dùng resource ownership hoặc team scope khi nền tảng hỗ trợ.
- Quyền xóa/archive cần kiểm soát vì có thể ảnh hưởng rollback và audit.
- Review quyền tự động hóa và service account như quyền con người.
- Xác minh role mapping từ IdP không vô tình cấp admin cho group rộng.

## 9. SDK key, client ID và server secret

Feature flag SDK thường dùng key để xác định project/environment và truy cập config. Cách đặt tên và quyền của key tùy sản phẩm. Một số client-side SDK key được thiết kế để nhúng trong browser/mobile; chúng thường chỉ cho phép lấy cấu hình client đã được công bố. Server-side SDK key hoặc management API token có thể có quyền đọc dữ liệu nhạy cảm hoặc thay đổi cấu hình và phải được bảo vệ như secret.

Rà soát:

- Key là client-side/public, server-side/private hay management token?
- Scope project/environment và action của từng key là gì?
- Client key có vô tình được cấp quyền server-side hoặc admin không?
- Server key có xuất hiện trong browser bundle, mobile binary, source map, log hoặc repository không?
- Key có được tách theo application và environment không?
- Có thể revoke/rotate key mà không làm gián đoạn mọi workload không?
- Ai có quyền tạo, xem hoặc thu hồi key?
- Có audit khi key được sử dụng từ source bất thường không?

Không xem mọi SDK key là bí mật như nhau. Hãy dựa vào tài liệu và permission thực tế của đúng sản phẩm. Dù client key được thiết kế để công khai, vẫn cần giới hạn scope, tránh để nó đọc flag server-only hoặc thông tin không dành cho client.

## 10. Secret lifecycle và credential rotation

Server-side SDK key, management API token, webhook secret và credential tích hợp cần có vòng đời rõ.

Biện pháp:

- Lưu server key trong secret manager hoặc vault.
- Không commit secret vào repository, Docker image hoặc build artifact.
- Inject secret qua runtime mechanism có quyền tối thiểu.
- Dùng key riêng cho từng ứng dụng, environment và mục đích.
- Hạn chế quyền đọc secret cho workload thực sự cần.
- Rotation có overlap ngắn và kế hoạch rollout.
- Thu hồi key cũ sau khi xác minh client đã chuyển.
- Revoke ngay khi phát hiện leak hoặc principal compromise.
- Không trả secret đầy đủ qua admin API sau lần tạo đầu tiên nếu service hỗ trợ one-time display.
- Quét source code, CI log, artifact và mobile/browser bundle theo policy.

Nếu một key được nhiều service dùng chung, việc rotate có thể gây outage và không thể xác định nguồn sử dụng. Tách key theo consumer để giảm blast radius và hỗ trợ incident response.

## 11. Targeting rule và điều kiện rollout

Targeting rule xác định người dùng hoặc context nào nhận giá trị flag. Rule có thể dựa trên user ID, tenant ID, account plan, region, device, app version hoặc custom attribute.

Rà soát:

- Attribute nào được dùng trong targeting và nguồn nào cung cấp?
- Có thể sửa attribute từ client mà không được xác minh không?
- Rule có thứ tự ưu tiên rõ ràng không?
- Default/fallthrough value có an toàn không?
- Có wildcard hoặc segment quá rộng không?
- Rule có vô tình bao gồm tenant hoặc nhóm người dùng ngoài dự kiến không?
- Rollout percentage có ổn định theo identity không?
- Rule có được test với positive và negative case không?
- Thay đổi targeting có approval và audit không?

Nếu flag điều khiển server behavior, context dùng để đánh giá phải đến từ nguồn tin cậy. Không lấy tenant ID, role hoặc account status trực tiếp từ request body mà không xác minh với session/token hoặc dữ liệu authoritative.

## 12. Segment và group membership

Segment là tập đối tượng được tái sử dụng trong nhiều flag. Segment có thể dựa trên danh sách ID, điều kiện thuộc tính hoặc đồng bộ từ hệ thống CRM/identity.

Rủi ro:

- Segment bị cập nhật sai làm mở tính năng cho quá nhiều user.
- Danh sách ID chứa tenant khác hoặc user đã bị thu hồi quyền.
- Sync job dùng credential quá quyền hoặc dữ liệu stale.
- Segment có thể tiết lộ customer list hoặc quan hệ account.
- Segment lớn hoặc rule phức tạp ảnh hưởng evaluation performance.

Kiểm soát:

- Gắn owner và business purpose cho mỗi segment.
- Giới hạn ai có thể tạo/sửa segment dùng trong production.
- Xác minh nguồn group membership và freshness.
- Tách segment theo tenant hoặc data classification.
- Dùng allowlist/approval cho segment nhạy cảm.
- Review segment không còn consumer.
- Không đưa PII không cần thiết vào segment nếu có thể dùng identifier opaque.

## 13. Rollout theo tỷ lệ và deterministic bucketing

Percentage rollout thường chọn một phần người dùng dựa trên hash của identity/context và flag key. Nếu bucketing ổn định, cùng một user sẽ nhận cùng treatment trong một khoảng thời gian.

Các điểm cần hiểu:

- Bucketing key là user, tenant, device hay session?
- Hash salt/namespace có ổn định giữa phiên bản SDK không?
- Một tenant có thể bị chia nhỏ ngoài ý muốn không?
- User chưa đăng nhập được gán identity tạm thời như thế nào?
- Rollout có khác nhau giữa browser, mobile và backend không?
- Thay đổi percentage có thể làm user chuyển treatment ra sao?
- Exposure event có ghi nhận đúng assignment không?

Với tính năng có tác động dữ liệu hoặc nghiệp vụ, cân nhắc rollout theo tenant/account thay vì user để tránh một tổ chức có nhiều phiên bản behavior cùng lúc. Kiểm tra tính ổn định của bucketing và tương thích dữ liệu trước khi tăng tỷ lệ.

## 14. Kill switch và emergency flag

Kill switch cho phép tắt nhanh một chức năng khi phát hiện lỗi hoặc rủi ro. Đây là công cụ vận hành quan trọng nhưng có thể trở thành điểm gây outage nếu quyền hoặc logic bị lạm dụng.

Thiết kế:

- Chỉ định owner và người có quyền kích hoạt.
- Xác định chính xác hành vi bị tắt và dependency bị ảnh hưởng.
- Có default behavior rõ khi flag service không truy cập được.
- Tách kill switch cho security control khỏi flag giao diện.
- Ghi audit event và gửi alert khi switch đổi trạng thái.
- Có quy trình xác minh, khôi phục và post-incident review.
- Test kill switch định kỳ trong staging hoặc diễn tập được phê duyệt.
- Tránh một global switch tác động không cần thiết đến mọi tenant/service.

Không dùng kill switch để tắt authentication, authorization, audit hoặc encryption nhằm khắc phục sự cố trừ khi có quy trình khẩn cấp được phê duyệt rõ ràng. Nếu một flag có thể vô hiệu hóa security control, cần bảo vệ quyền sửa và yêu cầu approval cao hơn.

## 15. Default value và hành vi khi service lỗi

SDK có thể không lấy được config do network failure, timeout, DNS, key revoke hoặc provider outage. Khi đó SDK có thể dùng cached value, bootstrap value hoặc default/fallback.

Chọn fallback theo tác động:

- Với tính năng giao diện không nhạy cảm, fallback có thể giữ behavior ổn định gần nhất.
- Với tính năng thử nghiệm, fallback thường nên quay về behavior mặc định đã được kiểm thử.
- Với chức năng có chi phí hoặc side effect, fallback cần giới hạn hành vi để tránh tạo tải.
- Với security-sensitive operation, không để flag thay thế authorization; server-side policy vẫn phải hoạt động độc lập.
- Với kill switch, xác định liệu cached value có thể khiến chức năng nguy hiểm tiếp tục chạy sau khi switch được bật.

Rà soát:

- SDK dùng cache trong bao lâu?
- Config refresh theo polling, streaming hay request?
- Khi kết nối lỗi, SDK giữ giá trị cuối hay dùng fallback?
- Flag mới chưa từng được tải có default nào?
- Có thể force refresh hoặc revoke config không?
- Có metric cho stale config và evaluation failure không?

Không chọn một default chung cho mọi flag. Mỗi flag cần xác định failure mode và kiểm thử khi service mất kết nối.

## 16. Client-side và server-side evaluation

Client-side evaluation chạy trong browser/mobile và thường cần một client key cùng cấu hình được phép công khai. Server-side evaluation chạy trong backend với key riêng, có thể đánh giá rule dựa trên context tin cậy và giữ flag nội bộ.

| Tiêu chí | Client-side | Server-side |
|---|---|---|
| Vị trí đánh giá | Browser/mobile/edge client | Backend/service |
| Key | Thường là client/public SDK key theo scope sản phẩm | Server-side key/private credential |
| Context | Có thể do client cung cấp hoặc thu thập | Có thể lấy từ identity và dữ liệu authoritative |
| Flag visibility | Giá trị/cấu hình client có thể quan sát được | Có thể giữ flag và rule nội bộ |
| Rủi ro chính | Key exposure, tampering, PII và UI-only gating | Secret leakage, overprivilege, server-side misconfiguration |
| Use case | UI, presentation và trải nghiệm client | Workflow, data access decision phụ trợ và behavior backend |

Không gửi server-side secret vào browser/mobile. Không đưa rule hoặc giá trị nội bộ vào client config nếu không cần. Dù evaluation chạy ở backend, flag vẫn không thay thế authorization.

## 17. Context attributes và quyền riêng tư

SDK thường gửi context để đánh giá flag: user ID, tenant ID, account tier, region, device type hoặc custom attribute. Dữ liệu này có thể được gửi đến nhà cung cấp feature flag và có thể xuất hiện trong evaluation event hoặc analytics.

Nguyên tắc:

- Chỉ gửi attribute cần cho targeting.
- Ưu tiên opaque identifier thay cho email, số điện thoại hoặc tên đầy đủ.
- Không gửi password, token, session cookie, payment detail hoặc dữ liệu nhạy cảm.
- Phân loại field và xác định mục đích xử lý.
- Kiểm tra data residency, retention, subprocessors và quyền truy cập của provider.
- Tắt hoặc giới hạn event capture không cần thiết.
- Không ghi context đầy đủ vào application log.
- Có quy trình xóa hoặc cập nhật identity khi user/tenant bị xóa.
- Kiểm tra context có được cache hoặc chia sẻ giữa request không.

Nếu context được dùng trong targeting security-sensitive, xác minh nguồn và tính toàn vẹn của attribute. Một client tự gửi plan=premium hoặc is_staff=true không phải bằng chứng quyền.

## 18. Evaluation events và experiment analytics

Feature flag platform có thể thu thập exposure event, assignment, conversion metric hoặc diagnostic. Dữ liệu analytics giúp đánh giá tính năng nhưng cũng tạo thêm data store và đường chia sẻ.

Rà soát:

- Event nào được gửi và có chứa user/tenant identifier không?
- Có thể tắt capture hoặc chọn field cần thiết không?
- Exposure event có được ghi đúng một lần theo semantics không?
- Metric có thể bị client giả mạo hoặc gửi trùng không?
- Ai có quyền xem experiment data và export?
- Data retention và deletion có phù hợp không?
- Có thể suy ra hành vi cá nhân từ metric hoặc segment không?
- Analytics integration có token và network destination riêng không?

Không dùng experiment metric làm bằng chứng duy nhất cho hành vi bảo mật. Client event có thể bị giả mạo; quyết định authorization và audit quan trọng phải dựa trên server-side evidence.

## 19. Flag value và remote configuration

Một số nền tảng cho phép flag chứa string, number, JSON hoặc cấu hình có cấu trúc. Khi đó feature flag service có thể trở thành remote configuration service, có khả năng điều khiển nhiều tham số runtime hơn một boolean toggle.

Rủi ro:

- URL hoặc endpoint được đổi sang host ngoài allowlist.
- Timeout, retry hoặc concurrency bị tăng quá cao.
- Authentication mode hoặc TLS verification bị giảm.
- Query/filter/template được cấu hình không an toàn.
- JSON config quá lớn hoặc có nesting bất thường.
- Secret bị nhúng trong giá trị string/JSON.
- Một thay đổi ảnh hưởng đồng thời nhiều service.

Biện pháp:

- Dùng schema và version cho từng loại config.
- Validate type, range, enum, URL scheme/host và kích thước.
- Không cho remote config chứa secret.
- Không diễn giải giá trị như code hoặc shell expression.
- Tách config nhạy cảm khỏi flag thông thường.
- Review và approval cho config điều khiển network, identity, data export hoặc security control.
- Kiểm tra compatibility và rollback trong staging.

## 20. Change management và approval

Thay đổi feature flag có thể triển khai ngay mà không qua release pipeline truyền thống. Điều này giúp phản ứng nhanh nhưng cũng làm giảm thời gian review nếu không có governance.

Một thay đổi production nên có:

- Flag ID/name và ứng dụng bị ảnh hưởng.
- Owner, mục đích và impact classification.
- Environment, targeting rule và rollout percentage.
- Segment/context được sử dụng.
- Expected behavior và fallback.
- Test evidence và kế hoạch rollback.
- Người thực hiện và người phê duyệt theo mức rủi ro.
- Thời hạn hoặc điều kiện kết thúc đối với flag tạm thời.

Có thể cho phép developer thay đổi flag dev tự do nhưng yêu cầu approval cho production flag có tác động cao. Emergency change cần được audit ngay và review sau sự cố. Approval không nên là bước hình thức; reviewer phải hiểu scope người dùng, tenant và behavior được bật.

## 21. Audit log và change history

Audit phải cho biết ai thay đổi flag, rule, segment, key, role hoặc environment, đồng thời xác định được đối tượng bị ảnh hưởng.

Sự kiện nên ghi:

- Flag create, update, archive và delete.
- Targeting rule và percentage rollout change.
- Segment create/update/member change.
- Environment/project setting change.
- SDK key/API token create, rotate, revoke và access.
- User invite/remove, role grant/revoke và SSO/MFA setting change.
- Approval, promotion và emergency override.
- Flag evaluation/config distribution failure.
- Experiment start/stop và analytics export.
- API call từ automation identity.

Audit record nên có actor, timestamp, source identity, project/environment, flag ID, before/after state hoặc secure diff reference, request ID và approval reference. Không đưa secret hoặc PII đầy đủ vào audit event.

Gửi audit về nơi lưu tập trung có quyền riêng, retention phù hợp và khả năng chống sửa đổi. Alert khi production flag nhạy cảm đổi ngoài change window, key bị tạo bất thường hoặc một identity cấp quyền admin cho chính mình.

## 22. CI/CD, GitOps và management API

Feature flag có thể được quản lý bằng console, API, Terraform provider, GitOps hoặc pipeline. Mỗi phương thức có identity và nguồn desired state riêng.

Rà soát:

- Management API token có scope tối thiểu không?
- Pipeline chỉ sửa project/environment cần thiết không?
- Token có lưu trong secret manager và được rotate không?
- Branch protection, code review và approval có áp dụng cho flag config không?
- Pipeline có log token hoặc response chứa secret không?
- Có phát hiện drift giữa Git và runtime không?
- Console mutation có được ghi nhận và reconcile không?
- Rollback có xác định version trước đó không?
- Có environment promotion có kiểm soát thay vì copy thủ công không?

Không cấp token admin toàn tổ chức cho pipeline chỉ cần cập nhật một nhóm flag. Tách token theo project và environment, đồng thời dùng policy để ngăn pipeline dev thay đổi production.

## 23. SDK lifecycle, dependency và supply-chain security

SDK chạy trong backend, browser, mobile hoặc edge runtime. SDK lỗi thời hoặc bị thay thế có thể làm lộ key, sai evaluation hoặc ảnh hưởng ứng dụng.

Kiểm soát:

- Dùng SDK chính thức từ nguồn tin cậy và version được hỗ trợ.
- Theo dõi CVE, release note và deprecation.
- Pin version và kiểm tra integrity qua package manager/lockfile.
- Review dependency transitive và build artifact.
- Không copy SDK script từ URL không kiểm soát vào production.
- Giới hạn quyền và network access của SDK.
- Test behavior khi service unavailable, key revoked và config stale.
- Cập nhật SDK theo quy trình release.
- Xác minh SDK không log context hoặc key ngoài ý muốn.

Với browser SDK, kiểm tra content security policy, script source, source map và cách client key được nhúng. Với mobile SDK, kiểm tra key có scope public đúng thiết kế và không chứa server credential trong binary.

## 24. Webhook, integration và automation xung quanh flag

Feature flag platform có thể tích hợp với chat, ticketing, incident management, analytics, data warehouse hoặc webhook. Các integration này có thể đọc event hoặc thực hiện action thay đổi flag.

Rà soát:

- Integration nào có quyền đọc hoặc sửa flag?
- Webhook event có chứa context, user ID hoặc flag value nhạy cảm không?
- Signing secret và OAuth token được lưu ở đâu?
- Destination URL có được xác minh và giới hạn không?
- Automation có thể bật/tắt production flag không?
- Bot identity có quyền tương đương admin không?
- Callback hoặc command từ chat có xác thực actor và approval không?
- Integration bị thu hồi có còn token hoặc subscription hoạt động không?

Tách quyền đọc notification khỏi quyền sửa cấu hình. Bot có thể gửi cảnh báo khi flag đổi nhưng không nhất thiết cần quyền update flag. Nếu automation được phép thực thi emergency action, giới hạn flag cụ thể, actor, scope và audit.

## 25. Flag lifecycle, stale flag và cleanup

Flag tạm thời có thể tồn tại lâu hơn mục đích ban đầu, tạo nợ vận hành và khiến nhiều nhánh logic khó hiểu. Stale flag cũng có thể còn targeting rule cũ hoặc segment chứa user không còn hợp lệ.

Quy trình lifecycle:

1. Khi tạo flag, khai báo owner, purpose, type, environment và expected removal date.
2. Phân loại flag permanent hay temporary.
3. Theo dõi rollout, experiment và dependency.
4. Khi rollout hoàn tất, xác nhận behavior mặc định và xóa nhánh code không còn cần.
5. Archive/delete flag sau khi xác minh không còn consumer.
6. Xóa segment, rule, SDK key hoặc integration không còn dùng.
7. Giữ audit history theo retention policy.

Không xóa flag chỉ vì không thấy traffic trong thời gian ngắn. Kiểm tra consumer, offline/mobile app, delayed job và phiên bản ứng dụng cũ trước khi cleanup.

## 26. Monitoring và operational safeguards

Feature flag service cần được giám sát như một dependency vận hành quan trọng. Các metric hữu ích:

- SDK initialization và evaluation error rate.
- Config fetch latency, refresh interval và stale age.
- Cache hit/miss và fallback usage.
- Flag change count theo project/environment.
- Số production flag thay đổi ngoài approval.
- Admin login failure, MFA reset và role change.
- SDK key usage theo source/application.
- Targeting rule/segment size change.
- Experiment exposure và event ingestion rate.
- Service availability và API rate limit.

Alert nên gắn với tác động. Ví dụ, server-side SDK không lấy được config có thể ảnh hưởng workflow; một flag kill switch thay đổi có thể cần alert ngay; một client-side flag giao diện đổi trong rollout được phê duyệt có thể chỉ cần ghi audit.

Không gửi giá trị flag nhạy cảm, context PII hoặc credential vào metrics label. Dùng flag ID, environment và outcome code đã được kiểm soát.

## 27. Inventory cho feature flag service

Inventory cần ghi cả flag và quan hệ của nó với ứng dụng, SDK, identity và rule. Một service có thể có hàng trăm flag, nhiều environment và nhiều consumer.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Provider, organization, project, environment, flag ID | Xác định tài sản |
| Ownership | Business owner, technical owner, team | Giao trách nhiệm |
| Purpose | Release, kill switch, experiment, config, permission-related | Phân loại tác động |
| Application | Service, repo, SDK, version, runtime | Xác định consumer |
| Evaluation | Client/server, local/remote, fallback, cache | Hiểu data path |
| Targeting | Attributes, segments, rollout percentage, default | Xác định scope |
| Sensitivity | Impact level, data classification, security dependency | Ưu tiên bảo vệ |
| Identity | Admin roles, automation identities, SDK key scope | Quản lý quyền |
| Lifecycle | Created, expiry, permanent/temporary, stale status | Cleanup |
| Change control | Approval, change ticket, Git source, rollback version | Truy vết thay đổi |
| Privacy | Context attributes, analytics, retention | Quản lý dữ liệu |
| Evidence | Audit reference, test date, observed_at, review date | Xác minh |

Ví dụ bản ghi:

```yaml
feature_flag_id: invoice-export-v2
provider: approved-feature-flag-service
project: billing-platform
environment: production
owner: billing-product-team
purpose: release
impact: high
consumers:
  - application: billing-api
    evaluation: server_side
  - application: billing-web
    evaluation: client_side
targeting:
  default: disabled
  attributes:
    - tenant_tier
  segment: approved-enterprise-pilot
authorization_dependency:
  server_enforced: true
  flag_is_authorization_boundary: false
credentials:
  client_key_scope: client_environment_read
  server_key_reference: vault://billing/feature-flags/prod
change_control:
  production_approval: required
  rollback_version: tracked
lifecycle:
  temporary: true
  review_date: recorded-in-evidence
audit:
  enabled: true
  destination: central-audit-store
```

Các giá trị chỉ minh họa. Không lưu server SDK key, management token hoặc context chứa PII vào inventory; chỉ lưu reference và metadata cần thiết.

## 28. Kiểm thử feature flag service có phạm vi

Kiểm thử cần xác định organization/project, environment, flag, user context, SDK identity và loại thao tác được phép. Dùng tenant/user giả lập và flag thử nghiệm để tránh thay đổi hành vi production ngoài ý muốn.

Kế hoạch nên ghi:

- Provider/service, organization, project và environment.
- Flag ID/name, owner và consumer.
- User/tenant context thử nghiệm và nguồn attribute.
- SDK key loại nào và scope nào được phép sử dụng.
- API action được phép: read, evaluate, update test flag hoặc admin read-only.
- Targeting rule/segment và rollout range nằm trong scope.
- Các flag security-sensitive hoặc production bị loại trừ.
- Giới hạn request rate, thời gian và số lần thay đổi.
- Điều kiện dừng, người liên hệ và rollback.
- Audit reference và cách lưu bằng chứng không chứa secret/PII.

Các bước xác minh an toàn:

1. Đối chiếu inventory flag với project/environment runtime và source of truth.
2. Kiểm tra SSO/MFA, member list, role mapping và quyền admin.
3. Xác minh client key không có quyền server/admin và server key không xuất hiện trong client artifact.
4. Kiểm tra pipeline token chỉ sửa environment được giao.
5. Kiểm tra targeting với positive/negative tenant và user context giả lập.
6. Xác minh backend authorization vẫn chặn API khi client flag bị bật thủ công.
7. Kiểm tra default/fallback khi SDK timeout, mất mạng hoặc key bị revoke.
8. Xác minh rollout bucketing ổn định và không trộn tenant ngoài ý muốn.
9. Kiểm tra audit có actor, before/after, approval và timestamp.
10. Thử rollback/kill switch trong staging theo runbook.
11. Kiểm tra context và analytics không chứa PII/secret ngoài policy.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không thay đổi flag production, bật tính năng thanh toán/export hoặc kích hoạt kill switch trong bài kiểm thử thông thường. Dùng project/environment thử nghiệm và dữ liệu giả lập; thay đổi khẩn cấp cần owner và approval riêng.

## 29. Ứng phó khi feature flag bị thay đổi trái phép

Khi phát hiện flag production bị bật/tắt bất thường, SDK key lộ hoặc targeting sai tenant, cần xác định cấu hình, consumer và khoảng thời gian ảnh hưởng.

Quy trình xử lý:

1. Xác định provider, organization/project, environment, flag ID và thời điểm.
2. Bảo toàn audit history, management API event, CI/CD run và identity log.
3. Xác định actor, key/token, rule, segment, rollout và consumer bị ảnh hưởng.
4. Nếu cần, rollback về phiên bản cấu hình đã xác minh hoặc pause flag theo runbook.
5. Thu hồi session, management token hoặc SDK credential bị lộ; rotate key liên quan.
6. Xác minh backend authorization và data access không bị bypass do flag.
7. Kiểm tra log nghiệp vụ để xác định user/tenant đã nhận behavior nào.
8. Kiểm tra experiment/analytics event có bị giả mạo hoặc thiếu không.
9. Khôi phục rule/segment đã phê duyệt và xác minh evaluation ở server/client.
10. Cập nhật RBAC, approval, alert, inventory và lifecycle.

Không chỉ rollback flag nếu pipeline hoặc automation vẫn chứa thay đổi sai; controller có thể áp dụng lại. Cần xử lý nguồn desired state, identity bị compromise và mọi environment bị ảnh hưởng.

## 30. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên tác động của flag, phạm vi consumer, quyền thay đổi, độ nhạy cảm của context và hành vi khi service lỗi.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Impact | Flag điều khiển UI, payment, identity, data export hay security control? |
| Scope | Bao nhiêu ứng dụng, tenant và user bị ảnh hưởng? |
| Identity | Ai có quyền sửa production rule, segment và key? |
| Credential | Server key/management token có scope và rotation phù hợp không? |
| Evaluation | Flag được tính ở client hay server, context có đáng tin không? |
| Authorization | Backend có enforce quyền độc lập với flag không? |
| Targeting | Rule/segment có thể bao gồm đối tượng ngoài dự kiến không? |
| Failure mode | Cache/fallback có duy trì behavior an toàn khi service lỗi không? |
| Change control | Production change có approval, audit và rollback không? |
| Lifecycle | Flag tạm thời có owner, expiry và cleanup không? |

Các trường hợp thường cần ưu tiên cao:

- Flag có thể tắt authentication, authorization, audit hoặc security validation.
- Production targeting thay đổi mà không có owner/approval.
- Management token hoặc server key nằm trong client artifact/repository.
- Client-side flag được dùng làm kiểm soát quyền truy cập API/dữ liệu.
- Segment hoặc context có thể bị client giả mạo để mở tính năng cho tenant khác.
- Pipeline dev có quyền sửa production.
- Kill switch có thể bị kích hoạt bởi nhiều user không được kiểm soát.
- Fallback hoặc cached config có thể tiếp tục bật chức năng rủi ro sau khi kill switch thay đổi.
- Context/analytics chứa PII hoặc secret vượt mục đích.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ flag có owner, purpose và expiry | Đo governance |
| Số production flag security-sensitive | Xác định phạm vi cần bảo vệ cao |
| Tỷ lệ admin dùng SSO/MFA | Đo bảo vệ identity |
| Số principal có quyền sửa production | Theo dõi blast radius |
| Tỷ lệ key tách theo app/environment | Đo credential isolation |
| Số management/server key phát hiện trong client artifact | Phát hiện secret leakage |
| Tỷ lệ production change có approval và audit | Đo change control |
| Tỷ lệ API nhạy cảm có authorization độc lập | Đo tách flag khỏi access control |
| Tỷ lệ SDK có fallback/cache behavior được test | Đo resilience |
| Số flag stale/quá hạn | Theo dõi lifecycle debt |
| Tỷ lệ context field được phân loại và tối thiểu hóa | Đo privacy |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng số flag được quản lý hoặc số lần rollout; cần xét quyền, consumer và behavior thực tế.

## 31. Ví dụ thực hành: rollout tính năng export hóa đơn

Một nền tảng billing dùng feature flag invoice-export-v2 để bật giao diện và API export mới cho nhóm khách hàng doanh nghiệp. Flag được đánh giá ở browser và backend. Khi rà soát, nhóm phát hiện UI ẩn nút export khi flag false nhưng API chỉ kiểm tra flag, không xác minh quyền export theo tenant; một developer có quyền chỉnh production targeting và server SDK key được đặt trong biến build frontend.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| API chỉ dựa vào flag | Người dùng có thể gọi API trực tiếp hoặc giả mạo client state | Enforce authorization theo role/tenant ở backend |
| Developer sửa production trực tiếp | Có thể bật tính năng cho tenant ngoài pilot | Tách role và yêu cầu approval |
| Server SDK key nằm trong frontend build | Có thể lộ credential có quyền cao | Thu hồi key, rotate và dùng client key đúng scope |
| Targeting dùng tenant ID từ client | Có thể giả mạo tenant context | Lấy tenant từ identity/session đã xác thực |
| Flag không có expiry | Tăng stale flag và rule cũ | Gắn owner, review date và cleanup plan |

Nhóm thu hồi server key, phát hành key mới cho backend, dùng client-side key theo scope public của sản phẩm, sửa API để kiểm tra quyền export độc lập và chuyển targeting context sang nguồn authoritative. Production flag được bảo vệ bằng approval; audit và rollback được kiểm thử trong staging. Kiểm thử xác nhận thay đổi client flag không thể cấp quyền export cho tenant không đủ quyền.

Ví dụ cho thấy feature flag giúp kiểm soát rollout nhưng không thay thế security policy. Nếu flag vừa điều khiển UI vừa là bằng chứng quyền, một thay đổi cấu hình có thể trở thành privilege escalation.

## 32. Sai lầm thường gặp

- **Coi feature flag là authorization:** client có thể sửa state hoặc gọi API trực tiếp.
- **Dùng chung admin account:** mất khả năng truy vết và tăng blast radius.
- **Cấp project admin cho mọi developer:** mở quyền thay đổi production rộng hơn nhu cầu.
- **Đưa server key vào browser/mobile:** làm lộ credential có quyền cao.
- **Coi mọi SDK key đều là secret hoặc đều public:** bỏ qua permission thực tế và scope sản phẩm.
- **Dùng tenant ID do client gửi:** cho phép targeting sai đối tượng.
- **Không đặt fallback:** service outage có thể gây behavior không dự đoán.
- **Dùng một default cho mọi flag:** bỏ qua tác động riêng của từng tính năng.
- **Bật kill switch không có audit:** có thể gây outage hoặc che giấu hành vi.
- **Không review segment:** thay đổi group membership có thể mở tính năng ngoài dự kiến.
- **Để flag tạm thời tồn tại vô hạn:** tăng độ phức tạp và rủi ro cấu hình cũ.
- **Không bảo vệ management API token:** pipeline hoặc script có thể sửa flag production.
- **Gửi PII vào context/analytics:** mở rộng data processing ngoài mục đích.
- **Không kiểm tra cache và stale config:** kill switch có thể không có hiệu lực đồng đều.
- **Tin audit của provider là đủ:** cần liên kết với IdP, CI/CD và application evidence.

## 33. Checklist quản lý feature flag service

- [ ] Đã kiểm kê organization, project, environment, flag, rule, segment và consumer.
- [ ] Mỗi flag có owner, purpose, impact classification và lifecycle date.
- [ ] Control plane và evaluation plane được phân biệt và bảo vệ riêng.
- [ ] Admin dùng SSO/MFA, named account và RBAC least privilege.
- [ ] Quyền xem, sửa rule, bật production, quản lý key và quản trị organization được tách.
- [ ] Dev/staging identity không thể sửa production ngoài quy trình.
- [ ] Client SDK key và server SDK key được phân loại theo permission thực tế.
- [ ] Server key và management token nằm trong secret manager, không có trong client artifact.
- [ ] Key được tách theo app/environment và có rotation/revocation.
- [ ] Flag không được dùng làm ranh giới authentication/authorization.
- [ ] Targeting context lấy từ nguồn tin cậy; tenant/role không do client tự khẳng định.
- [ ] Segment có owner, scope, freshness và review.
- [ ] Rollout bucketing ổn định và được kiểm thử theo user/tenant model.
- [ ] Kill switch có owner, approval, audit và runbook.
- [ ] Default/fallback/cache behavior được xác định theo tác động của từng flag.
- [ ] Client-side config không chứa rule hoặc dữ liệu nội bộ không cần thiết.
- [ ] Context/analytics được tối thiểu hóa và không chứa secret/PII ngoài policy.
- [ ] Remote config có schema, validation, allowlist và version.
- [ ] Production change có approval, before/after evidence và rollback.
- [ ] CI/CD/GitOps token có scope tối thiểu và drift detection.
- [ ] SDK/dependency được pin version, theo dõi CVE và cập nhật.
- [ ] Integration/bot không có quyền sửa flag vượt nhu cầu.
- [ ] Stale flag, segment và key được review/cleanup.
- [ ] Audit bao phủ admin, flag, rule, segment, key, approval và automation.
- [ ] Kiểm thử có scope, dữ liệu giả lập và không thay đổi production ngoài phê duyệt.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Feature flag service là một control plane có khả năng thay đổi hành vi của ứng dụng đang chạy. Khi tổ chức giới hạn quyền quản trị, phân loại SDK key, xác minh targeting context, giữ authorization ở backend, kiểm soát rollout/kill switch, bảo vệ dữ liệu analytics và giám sát mọi thay đổi, feature flag có thể hỗ trợ vận hành linh hoạt mà không trở thành đường vượt quyền hoặc gây thay đổi production trái phép.
