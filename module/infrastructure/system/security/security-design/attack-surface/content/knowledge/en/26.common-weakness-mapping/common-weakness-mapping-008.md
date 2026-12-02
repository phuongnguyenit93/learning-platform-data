# Identification failure

Identification failure là điểm yếu khiến hệ thống không xác định đúng principal, account, workload, tenant hoặc đối tượng đang tham gia một thao tác. Lỗi có thể xuất hiện khi tạo danh tính, tra cứu account, chuẩn hóa identifier, liên kết identity giữa nhiều hệ thống, xử lý account trùng, thay đổi email/phone, phục hồi account hoặc ánh xạ claim từ identity provider. Khi hệ thống gắn request với sai principal, attacker có thể mạo danh người khác, truy cập nhầm tenant, chiếm account đã tái sử dụng hoặc làm sai lệch audit.

Identification, authentication và authorization là ba bước liên quan nhưng khác nhau. Identification trả lời “đây là principal nào”; authentication xác minh requester kiểm soát authenticator của principal đó; authorization quyết định principal được làm gì trên resource. Một login thành công không chứng minh mapping identity chính xác, và một identifier hợp lệ không chứng minh người gửi request sở hữu identity đó.

Trong attack surface, cần theo dõi identifier từ điểm nhập tới nơi được dùng để chọn account, tenant, session, credential, role hoặc resource. Mục tiêu là bảo đảm identifier duy nhất trong đúng namespace, được chuẩn hóa nhất quán, gắn với identity đã xác minh, có lifecycle rõ ràng và không thể bị requester tùy ý thay thế để chuyển sang principal khác.

## 1. Identification failure là gì?

Identification failure xảy ra khi hệ thống không thể xác định hoặc duy trì đúng danh tính của subject trong một hoạt động. Nguyên nhân có thể là identifier không duy nhất, mapping sai, dữ liệu định danh stale, normalization không nhất quán, account bị tái sử dụng, trust federation quá rộng hoặc logic lookup dựa trên input chưa được xác minh.

Ví dụ:

- Hai account có cùng email sau khi import hoặc migration.
- Hệ thống bỏ dấu chấm hoặc đổi chữ hoa/thường theo quy tắc không phù hợp với identity provider.
- Một account đã đóng được gán lại email/phone cho người mới nhưng record cũ vẫn còn.
- API nhận tenant ID do client gửi rồi dùng trực tiếp để chọn identity context.
- OIDC/SAML subject được ánh xạ bằng thuộc tính có thể thay đổi thay vì identifier ổn định.
- Account recovery liên kết authenticator mới với sai account.
- Service dùng chung một service account nên không xác định được workload thực tế.

Lỗi identification có thể dẫn đến authentication bypass, account takeover, cross-tenant access, privilege confusion hoặc audit attribution sai. Cần phân tích đường dữ liệu và trust relationship để xác định chính xác điểm sai.

## 2. Phân biệt identification, authentication và authorization

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Identification | Principal được nhắc tới là ai? | Account ID, subject identifier, workload identity |
| Authentication | Requester chứng minh quyền kiểm soát identity bằng gì? | Password, passkey, certificate, token |
| Authorization | Principal được phép thực hiện action nào? | Role, scope, resource policy |
| Accountability | Có thể truy vết ai thực hiện hành động không? | Audit actor, session, correlation |

Một hệ thống có thể xác thực đúng password nhưng vẫn chọn sai account nếu lookup identifier sai. Ngược lại, hệ thống có thể xác định đúng account nhưng authorization bị lỗi. Khi phân loại weakness, ghi rõ bước nào thất bại và hậu quả phát sinh.

## 3. Identifier không phải authenticator

Identifier thường được dùng để tìm một record hoặc principal; nó không phải bằng chứng sở hữu identity.

Ví dụ identifier:

- Username, email address, phone number.
- Immutable internal ID hoặc subject ID.
- Tenant ID, organization ID, project ID.
- Service account name hoặc workload subject.
- Device ID, certificate subject hoặc URI SAN.
- External identity key từ IdP.

Authenticator hoặc proof có thể là password, passkey, private key, certificate, token hoặc factor khác. Không cho phép truy cập chỉ vì requester biết account ID, email hoặc username. Mọi thao tác nhạy cảm phải xác minh authenticator và authorization theo policy.

## 4. Identity namespace và uniqueness

Identifier chỉ có ý nghĩa duy nhất trong một namespace được xác định. Username có thể duy nhất trong tenant nhưng không duy nhất trên toàn hệ thống; account number có thể trùng giữa hai hệ thống; external subject chỉ duy nhất trong phạm vi issuer.

Thiết kế:

- Xác định namespace rõ ràng cho từng identifier.
- Dùng immutable internal ID làm khóa liên kết chính.
- Kết hợp issuer/tenant với external subject khi mapping federation.
- Enforce uniqueness ở database hoặc identity store, không chỉ ở UI.
- Quy định collision handling khi import/migration.
- Không giả định email là globally unique hoặc immutable.
- Không tái sử dụng ID đã bị xóa nếu có thể làm nhầm audit hoặc reference cũ.

Một identifier có thể hợp lệ trong namespace A nhưng trỏ tới principal khác trong namespace B. Mọi lookup phải bao gồm context cần thiết.

## 5. Immutable ID và mutable attributes

Email, phone, username, display name và department có thể thay đổi. Immutable subject/account ID được thiết kế để giữ liên kết ổn định trong vòng đời identity.

Nguyên tắc:

- Dùng internal immutable ID làm primary key.
- Lưu email/phone như attribute có trạng thái xác minh và lịch sử.
- Lưu external issuer và subject khi liên kết identity federation.
- Có mapping table rõ ràng giữa internal ID và external identity.
- Không thay primary key khi user đổi email hoặc tên.
- Giữ lịch sử thay đổi để audit và xử lý account merge.
- Xác minh quyền sở hữu attribute trước khi dùng nó để recovery hoặc link account.

Không dùng email làm khóa duy nhất chỉ vì nó thuận tiện cho login. Email có thể được đổi, tái cấp hoặc thuộc domain được quản lý bởi bên khác.

## 6. Normalization và canonicalization

Normalization biến identifier về dạng chuẩn trước khi so sánh hoặc lookup. Nếu các thành phần chuẩn hóa khác nhau, cùng một input có thể được hiểu thành hai identity hoặc nhiều input khác nhau có thể bị gộp thành một.

Rà soát:

- Quy tắc chữ hoa/chữ thường có thống nhất giữa UI, API, database và IdP không?
- Unicode normalization có được xác định không?
- Có xử lý khoảng trắng, ký tự điều khiển và ký tự vô hình không?
- Email local-part có bị lowercase hoặc biến đổi theo giả định không phù hợp không?
- Phone number có chuẩn hóa country code và extension không?
- Username có ký tự tương tự về hình dạng (confusable) không?
- Database collation có khác với logic ứng dụng không?

Không áp dụng một quy tắc normalization chung cho mọi loại identifier. Tuân thủ semantics của từng namespace và lưu cả giá trị hiển thị lẫn canonical value khi cần. Tránh tự gộp hai identity chỉ vì chuỗi trông giống nhau.

## 7. Unicode, confusable và homoglyph

Unicode cho phép nhiều ký tự có hình dạng gần giống nhau hoặc có nhiều cách biểu diễn. Attacker có thể đăng ký tên hiển thị gần giống người dùng thật, tạo nhầm lẫn trong giao diện hoặc lợi dụng các hệ thống so sánh không nhất quán.

Biện pháp:

- Chọn character repertoire phù hợp cho username và identifier.
- Dùng Unicode normalization được xác định và kiểm thử.
- Phát hiện ký tự confusable hoặc mixed-script theo policy.
- Hiển thị domain/issuer và immutable ID trong màn hình quản trị nhạy cảm.
- Không dùng display name làm bằng chứng identity.
- Giữ nguyên dữ liệu gốc để audit khi cần.
- Kiểm tra cách identifier được render trong log, email và approval UI.

Confusable detection hỗ trợ phát hiện lừa đảo nhưng không thay uniqueness, authentication hoặc review. Không tự động gộp account chỉ vì tên gần giống.

## 8. Account enumeration và thông tin phản hồi

Account enumeration xảy ra khi response hoặc timing cho phép attacker xác định identifier nào tồn tại. Enumeration có thể hỗ trợ phishing, credential stuffing, password spraying hoặc nhắm mục tiêu account đặc quyền.

Kiểm soát:

- Dùng response phù hợp và nhất quán cho account không tồn tại, password sai hoặc account bị hạn chế.
- Tránh tiết lộ quá nhiều chi tiết trong login, recovery và invitation flow.
- Rate limit theo account, IP, device và risk signal.
- Phát hiện pattern dò nhiều identifier.
- Không để timing khác biệt rõ rệt giữa các nhánh lookup.
- Giữ thông tin hỗ trợ chi tiết trong audit nội bộ có kiểm soát.
- Cân bằng giữa privacy và khả năng người dùng khôi phục account hợp lệ.

Thông báo chung không nên làm mất khả năng hỗ trợ người dùng. Có thể cung cấp hướng dẫn tiếp theo qua kênh đã xác minh mà không tiết lộ account có tồn tại cho requester chưa được xác thực.

## 9. Signup và identity proofing

Đăng ký account cần xác định requester có quyền tạo identity trong namespace hay không. Mức proofing phụ thuộc tác động của account và dữ liệu được truy cập.

Rà soát:

- Email/phone được xác minh trước khi dùng cho recovery hoặc notification không?
- Organization/tenant membership được xác minh bởi owner hay chỉ do requester khai?
- Có chống invitation reuse và token enrollment replay không?
- Có kiểm soát domain ownership và account claim không?
- Có quy trình duyệt cho privileged identity hoặc vendor account không?
- Duplicate identity được xử lý thế nào?
- Có audit ai tạo, ai approve và nguồn invitation không?

Không coi việc user nhập email thuộc domain công ty là bằng chứng họ là nhân viên. Dùng nguồn authoritative hoặc quy trình sponsor/approval phù hợp.

## 10. Login identifier và account lookup

Login thường nhận username, email, phone hoặc external subject rồi tìm account tương ứng. Lookup phải rõ namespace và không cho input điều khiển truy vấn ngoài phạm vi.

Kiểm soát:

- Dùng parameterized query hoặc ORM an toàn.
- Chuẩn hóa theo rule của identifier type.
- Giới hạn lookup trong tenant/issuer context được xác minh.
- Xử lý duplicate record theo trạng thái lỗi, không chọn tùy tiện record đầu tiên.
- Không fallback sang match gần đúng cho authentication.
- Không dùng display name hoặc alias mơ hồ làm khóa.
- Ghi audit cho login attempt và account resolution outcome.

Nếu lookup trả nhiều record, hệ thống phải xử lý collision theo quy trình quản trị. Chọn record đầu tiên hoặc record mới nhất có thể liên kết authentication với sai principal.

## 11. Account linking và identity merge

Account linking kết nối nhiều identity provider hoặc phương thức đăng nhập với cùng một internal account. Merge gộp hai account record thành một. Đây là thao tác nhạy cảm vì có thể chuyển quyền, dữ liệu và lịch sử.

Yêu cầu:

- Xác thực cả account hiện tại và identity được liên kết.
- Không chỉ dựa vào email trùng để link.
- Có xác nhận người dùng qua session đã xác thực và step-up authentication.
- Kiểm tra tenant, issuer và subject.
- Đánh giá xung đột role, ownership và data classification.
- Lưu audit before/after và actor.
- Có quy trình rollback hoặc hỗ trợ khi link nhầm.

Không cho phép người dùng link một external identity đã gắn với account khác mà không có quy trình giải quyết ownership. Merge phải bảo toàn provenance và tránh chuyển quyền ngầm.

## 12. Email, phone và thuộc tính có thể tái sử dụng

Email address và số điện thoại có thể được đổi chủ hoặc tái cấp. Nếu hệ thống dùng chúng làm identifier lâu dài, account cũ có thể bị gắn với người mới.

Biện pháp:

- Tách immutable account ID khỏi email/phone.
- Xác minh quyền sở hữu trước khi thêm hoặc thay đổi attribute.
- Yêu cầu re-authentication hoặc step-up cho thay đổi nhạy cảm.
- Thông báo thay đổi qua kênh cũ đã xác minh khi phù hợp.
- Thu hồi recovery method cũ và cập nhật session theo policy.
- Có grace period hoặc review khi thay đổi recovery factor quan trọng.
- Xử lý domain/email recycling và số điện thoại tái cấp.

Email hiện tại không nhất thiết là email đã dùng khi account được tạo. Hệ thống cần quản lý lịch sử và trạng thái verification thay vì suy luận từ giá trị hiện tại.

## 13. Identifier lifecycle: create, change, disable và delete

Identity có lifecycle; mỗi trạng thái cần quy tắc lookup và access rõ ràng.

| Trạng thái | Yêu cầu |
|---|---|
| Pending | Chưa được dùng cho quyền nhạy cảm trước khi proofing hoàn tất |
| Active | Identifier được gắn với principal đã xác minh |
| Suspended | Không cho authentication hoặc access theo policy |
| Renamed | Giữ immutable ID và audit lịch sử alias |
| Merged | Lưu mapping nguồn/đích và provenance |
| Disabled | Thu hồi session, token và assignment liên quan |
| Deleted/retired | Giữ tombstone hoặc reference cần thiết để ngăn reuse nhầm |

Không xóa record ngay khi user rời tổ chức nếu các hệ thống khác còn reference tới ID đó. Thiết kế retention và tombstone để tránh account mới vô tình nhận quyền hoặc lịch sử của account cũ.

## 14. Identifier reuse và stale reference

Identifier reuse xảy ra khi một giá trị từng thuộc principal A được gán cho principal B. Stale reference xảy ra khi hệ thống vẫn giữ mapping tới identity đã đổi hoặc ngừng hoạt động.

Rủi ro:

- Email/username cũ được cấp cho người mới.
- External subject thay đổi sau migration nhưng mapping cũ còn tồn tại.
- Cache giữ account resolution cũ.
- Foreign key hoặc ACL tham chiếu ID đã bị tái sử dụng.
- Token cũ vẫn chứa claim được ánh xạ sang account mới.

Kiểm soát:

- Không tái sử dụng immutable ID.
- Quản lý alias và tombstone.
- Version hóa identity mapping.
- Invalidate cache khi thay đổi identity.
- Kiểm tra token/session cũ sau merge, rename hoặc disable.
- Có reconciliation giữa IdP, application và directory.

## 15. Federation mapping và external identity

Federation liên kết identity giữa nhiều tổ chức hoặc hệ thống. Một external subject cần được ánh xạ đúng với internal principal trong đúng issuer và tenant.

Rà soát:

- Issuer có được allowlist chính xác không?
- Subject identifier có ổn định theo hợp đồng của IdP không?
- Audience và client có đúng application không?
- Claim nào được dùng để link account?
- Email/UPN có thể thay đổi hoặc tái sử dụng không?
- Tenant mapping có được kiểm tra server-side không?
- Khi user bị disable ở IdP, application session và assignment được thu hồi thế nào?
- Ai có thể thay federation configuration?

Không dùng `email` hoặc display name làm federation key nếu issuer không bảo đảm tính ổn định và duy nhất. Thường cần cặp issuer + subject hoặc identifier bất biến được hai bên thống nhất.

## 16. OIDC subject và claim validation

Với OpenID Connect, client cần xác minh token và claim trước khi tạo hoặc tìm local account. Subject (`sub`) được định nghĩa trong phạm vi issuer; không nên so sánh `sub` giữa các issuer như cùng một namespace.

Kiểm tra:

- Signature và thuật toán được cho phép.
- Issuer (`iss`) đúng cấu hình trust.
- Audience (`aud`) đúng client.
- Subject (`sub`) có mặt và được mapping theo issuer.
- Expiry (`exp`) và thời điểm hợp lệ.
- Nonce khớp request nếu dùng.
- Tenant/organization claim có nguồn và semantics rõ.
- Email verification claim chỉ được dùng theo policy của issuer.

Không tự động link account chỉ vì ID token chứa email giống account hiện có. Phải có quy trình xác minh ownership và chống account collision.

## 17. SAML NameID và attribute mapping

SAML assertion có thể mang NameID và attributes để xác định user. Format và persistence của NameID ảnh hưởng khả năng mapping qua thời gian.

Rà soát:

- Issuer, audience, recipient, destination và signature.
- NameID format và tính ổn định.
- Attribute mapping có namespace và source rõ không?
- `InResponseTo`, thời hạn và replay protection được kiểm tra không?
- Có xử lý account rename và duplicate attribute không?
- Có thể bị XML Signature Wrapping hoặc parser ambiguity không?
- Khi IdP thay đổi attribute, mapping cũ được reconcile thế nào?

Không lấy một attribute không ổn định làm primary key chỉ vì nó dễ đọc. Dùng thư viện SAML được duy trì và kiểm tra toàn bộ assertion theo protocol.

## 18. Tenant và organization identification

Trong hệ thống multi-tenant, tenant context xác định boundary dữ liệu và quyền. Nếu tenant được lấy từ header hoặc query parameter do client tự gửi mà không ràng buộc với authenticated identity, có thể xảy ra cross-tenant confusion.

Kiểm soát:

- Derive tenant từ identity/session đã xác minh hoặc kiểm tra membership server-side.
- Kiểm tra principal có membership active trong tenant.
- Ràng buộc resource ownership với tenant context.
- Không tin `tenant_id` trong payload như nguồn duy nhất.
- Kiểm tra tenant khi token exchange và service-to-service delegation.
- Giữ tenant context qua queue, cache và background job.
- Không dùng default tenant khi lookup thất bại.

Một principal có thể thuộc nhiều tenant. Hệ thống cần xác định tenant đang được chọn trong session và xác minh quyền tại từng request.

## 19. Resource identifier và object ownership

Resource ID giúp xác định object, nhưng không chứng minh requester sở hữu hoặc được phép truy cập object đó. Đây là nơi identification thường bị nhầm với authorization.

Rà soát:

- Resource ID có global unique hay chỉ unique trong tenant?
- Lookup có bao gồm tenant/owner context không?
- Có thể thay ID trên URL/body để chọn object khác không?
- Background job có giữ actor và tenant provenance không?
- Cache key có bao gồm tenant và authorization context không?
- Export/download link có gắn đúng principal và expiry không?

Không coi UUID khó đoán là authorization. Sau khi xác định resource, vẫn phải kiểm tra ownership và policy trên action cụ thể.

## 20. Service identity và workload identification

Workload identity cần phân biệt service, deployment, environment, namespace, cluster và tenant. Tên Pod hoặc hostname có thể thay đổi và không phải identity ổn định.

Thiết kế:

- Dùng identity platform cấp, có issuer và subject rõ.
- Ràng buộc identity với service account, namespace, workload attributes hoặc deployment.
- Tách dev/staging/prod và workload không liên quan.
- Không dùng một service account cho nhiều ứng dụng.
- Xác minh identity tại resource server.
- Thu hồi mapping khi workload bị decommission.
- Giữ audit về workload identity và version triển khai.

Không dựa vào header `X-Service-Name` do client gửi để xác định workload. Dùng mTLS, signed token hoặc identity assertion được xác minh.

## 21. Device identity và device enrollment

Device ID có thể được dùng cho device trust, session risk hoặc access policy. Device identifier do app tự tạo hoặc có thể reset không nên được coi là bằng chứng mạnh về thiết bị.

Rà soát:

- Device được enrollment bằng quy trình nào?
- Device certificate hoặc attestation được xác minh ra sao?
- Device ID có thể clone hoặc reset không?
- Ownership thay đổi hoặc thiết bị mất được xử lý thế nào?
- Device record cũ có còn được coi là compliant không?
- User có thể tự đăng ký thiết bị không giới hạn không?
- Device identity có được gắn với user và organization đúng không?

Device signal nên là một thuộc tính trong policy, không thay thế user authentication hoặc workload identity.

## 22. Directory, SCIM và identity synchronization

Directory và SCIM đồng bộ user, group, attribute và lifecycle giữa IdP với ứng dụng. Mapping sai hoặc đồng bộ trễ có thể tạo duplicate account, giữ quyền cũ hoặc gán nhầm identity.

Kiểm soát:

- Xác định source of truth cho từng attribute.
- Dùng immutable external ID để correlate record.
- Kiểm tra uniqueness và collision khi provision.
- Xử lý disable/deprovision, không chỉ create/update.
- Audit thay đổi group và role mapping.
- Có retry/reconciliation khi sync lỗi.
- Không để stale group membership duy trì quyền đặc quyền.
- Giới hạn SCIM token theo application và operation.

Không dùng email làm correlation key duy nhất nếu hệ thống nguồn có immutable identifier. Kiểm tra cách migration, rename và rehire được xử lý.

## 23. Duplicate account và identity collision

Duplicate account có thể hình thành qua import, signup nhiều lần, federation, migration hoặc account recovery. Collision có thể làm một credential xác thực vào record không đúng hoặc dữ liệu bị gộp nhầm.

Quy trình xử lý:

1. Phát hiện record trùng theo nhiều thuộc tính và namespace.
2. Xác minh owner bằng nguồn authoritative hoặc proofing phù hợp.
3. Kiểm tra role, resource ownership, session và credential của từng record.
4. Chọn canonical account theo policy có audit.
5. Chuyển dữ liệu/permission có kiểm soát.
6. Revoke session và credential cũ.
7. Giữ alias/tombstone và provenance.
8. Kiểm tra downstream mapping và access review.

Không tự merge chỉ vì email hoặc tên giống nhau. Account có thể thuộc hai người khác nhau hoặc hai tenant độc lập.

## 24. Impersonation và confused identity

Impersonation là cơ chế một principal hành động dưới danh nghĩa principal khác. Nó có thể hợp lệ cho support hoặc delegation nhưng phải thể hiện rõ actor gốc và subject được đại diện.

Kiểm soát:

- Chỉ cấp impersonation cho role và purpose cụ thể.
- Yêu cầu approval hoặc justification khi nhạy cảm.
- Giới hạn tenant, resource, action và thời gian.
- Ghi cả actor lẫn effective subject trong audit.
- Không cho client tự đặt header actor/subject.
- Hiển thị rõ khi support đang impersonate user.
- Có thể chấm dứt session và revoke delegation.

Audit chỉ ghi subject cuối cùng sẽ làm mất attribution. Cần giữ actor chain để phân biệt người dùng thực và administrator/service đang thay mặt.

## 25. Error handling và account discovery

Thông báo lỗi có thể tiết lộ account state hoặc mapping. Ví dụ account disabled, pending, federated-only, locked hoặc không tồn tại có thể được phân biệt qua response.

Thiết kế:

- Chuẩn hóa response công khai cho các trạng thái nhạy cảm.
- Không trả stack trace, internal ID hoặc directory path.
- Giới hạn thông tin trong password reset và invitation flow.
- Ghi chi tiết ở audit nội bộ có quyền truy cập phù hợp.
- Giữ correlation ID để support tra cứu.
- Kiểm tra timing và rate limit.
- Không tiết lộ tenant membership cho requester chưa được xác thực.

Không làm response quá chung đến mức người dùng hợp lệ không thể hoàn tất recovery. Cung cấp hướng dẫn qua kênh đã xác minh.

## 26. Logging và identity attribution

Log cần xác định đúng actor, subject, issuer, tenant và session. Nếu identifier bị thay đổi hoặc mapping sai, audit có thể quy hành động cho nhầm người.

Nên ghi:

- Immutable principal ID và issuer/namespace.
- Actor và effective subject nếu có delegation.
- Tenant/organization context đã xác minh.
- Authentication method và session reference.
- Identifier resolution result hoặc mapping version.
- Resource ID, action và authorization decision.
- Identity link/merge/rename/disable events.
- Correlation ID, timestamp và source system.

Không log password, token, private key hoặc toàn bộ PII không cần thiết. Mask identifier ở nơi không cần hiển thị giá trị đầy đủ; bảo vệ log integrity và retention.

## 27. Privacy và minimization của identifier

Identifier có thể là dữ liệu cá nhân hoặc tiết lộ quan hệ tổ chức. Thu thập và sử dụng đúng mục đích giúp giảm rủi ro enumeration, correlation và tracking ngoài ý muốn.

Biện pháp:

- Chỉ thu thập identifier cần cho authentication, routing và audit.
- Không dùng email/phone làm public identifier nếu không cần.
- Dùng opaque internal ID cho URL hoặc external reference khi phù hợp.
- Hạn chế ai có thể tra cứu mapping.
- Tách dữ liệu hiển thị khỏi khóa liên kết nội bộ.
- Có retention và deletion policy.
- Pseudonymize identifier trong analytics và telemetry.

Opaque ID không thay authorization. Người dùng vẫn không được phép truy cập object chỉ vì họ đoán hoặc nhận được ID.

## 28. Identity migration và account recovery

Migration và recovery thường thay đổi mapping hoặc authenticator, do đó có nguy cơ liên kết nhầm identity.

Rà soát:

- Migration có giữ immutable ID và issuer provenance không?
- Có collision report trước khi chuyển dữ liệu không?
- Recovery có yêu cầu proof đủ mạnh cho account value không?
- Ai được phép thay primary email, phone hoặc external identity?
- Có revoke session/token cũ sau recovery không?
- Có thông báo thay đổi qua kênh đã xác minh không?
- Rollback có khôi phục mapping cũ mà không mở lại quyền đã thu hồi không?

Không dùng câu hỏi bảo mật hoặc email hiện tại làm proof duy nhất cho account có quyền cao. Recovery cần có assurance tương xứng với authentication ban đầu.

## 29. Threat modeling cho identification failure

Khi phân tích, lập bản đồ nguồn identifier và mọi nơi nó được dùng:

1. Xác định principal, namespace và authoritative identity source.
2. Liệt kê identifier được nhận từ user, token, directory, API hoặc workload.
3. Theo dõi normalization, lookup, mapping, cache và persistence.
4. Xác định nơi identifier ảnh hưởng account, tenant, session, role hoặc resource.
5. Kiểm tra collision, reuse, stale mapping và cross-issuer ambiguity.
6. Xác định attacker có thể sửa identifier hoặc attribute nào.
7. Đánh giá hậu quả nếu hệ thống chọn sai principal.
8. Ghi control hiện tại, evidence và gap.

Các threat scenario thường gặp: account enumeration, account linking takeover, tenant confusion, external subject collision, identifier reuse, recovery misbinding và workload identity spoofing.

## 30. Control design và prevention

Các lớp kiểm soát chính:

- Immutable internal ID và namespace rõ ràng.
- Uniqueness constraint tại data store.
- Normalization theo loại identifier.
- Identity proofing cho signup, recovery và privileged identity.
- Issuer/subject/audience validation cho federation.
- Server-side tenant membership và resource ownership check.
- Secure account linking và merge workflow.
- Lifecycle synchronization và stale mapping cleanup.
- Rate limit và privacy-preserving error handling.
- Audit mapping change và privileged identity operation.

Không chỉ sửa lookup function. Cần kiểm tra mọi consumer của identifier: API, background job, cache, search index, export, event consumer và integration.

## 31. Inventory cho identity identifier và mapping

Inventory cần liên kết identifier với principal và nguồn phát hành mà không lưu authenticator.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Principal | Immutable ID, type, status | Nhận diện nội bộ |
| Namespace | Tenant, issuer, directory, domain | Xác định phạm vi uniqueness |
| Identifier | Type, canonical form, verified state | Biết giá trị và trạng thái |
| Source | IdP, HR, SCIM, application, device platform | Nguồn authoritative |
| Mapping | External issuer/subject tới internal ID | Truy vết federation |
| Lifecycle | Created, renamed, merged, disabled, retired | Theo dõi thay đổi |
| Authentication | Allowed methods, assurance, session policy | Phân biệt proof |
| Tenant | Membership và context source | Bảo vệ isolation |
| Ownership | Identity owner, business owner, approver | Trách nhiệm |
| Governance | Link/merge approval, recovery evidence | Kiểm soát |
| Monitoring | Enumeration, collision, mapping drift | Phát hiện |
| Evidence | Last verified, review date, audit reference | Xác minh |

Ví dụ bản ghi:

```yaml
identity_mapping_id: workforce-user-4821
principal:
  internal_id: usr-immutable-4821
  type: human
  status: active
namespace:
  tenant: corporate-workforce
  issuer: approved-workforce-idp
identifier:
  type: external_subject
  value_reference: identity-directory-record
  verified: true
mapping:
  issuer: https://idp.example.invalid
  subject_reference: stable-subject-4821
  key_strategy: issuer-and-subject
attributes:
  email:
    verified: true
    mutable: true
  display_name:
    mutable: true
lifecycle:
  last_reconciled: recorded-in-evidence
  reuse_policy: prohibited-for-internal-id
governance:
  owner: identity-platform
  review_date: scheduled-date
```

Các giá trị chỉ minh họa. Không lưu password, token hoặc authenticator trong inventory. Reference có thể trỏ tới record được bảo vệ; chỉ lưu identifier cần thiết và metadata xác minh.

## 32. Kiểm thử identification failure có phạm vi

Kiểm thử phải xác định tenant, IdP, account, namespace và loại identifier nằm trong scope. Dùng account thử nghiệm, email/phone canary và synthetic federation claims.

Kế hoạch nên ghi:

- Application, tenant, issuer và directory trong scope.
- Identifier types được kiểm tra.
- Account lifecycle state và expected mapping.
- Test lookup, normalization, collision, link/merge, recovery hoặc deprovision.
- Không thử chiếm account người thật hoặc link identity production ngoài phê duyệt.
- Không thu thập danh sách user thật để enumeration.
- Giới hạn request và tránh làm khóa account.
- Điều kiện dừng, owner, rollback và contact.
- Evidence lưu mapping metadata, không lưu authenticator.

Các bước xác minh an toàn:

1. Kiểm tra uniqueness constraint và namespace definition.
2. Thử case/Unicode/whitespace normalization bằng test identifier.
3. Xác minh duplicate record bị từ chối hoặc đưa vào quy trình review.
4. Kiểm tra login/recovery không tiết lộ account state ngoài policy.
5. Xác minh email/phone chưa verify không thể link hoặc reset account.
6. Thử federation token với issuer/subject/audience sai trong sandbox.
7. Kiểm tra tenant context không thể bị đổi bằng client input.
8. Xác minh rename/disable/merge cập nhật session, cache và downstream mapping.
9. Kiểm tra resource lookup vẫn áp dụng ownership/authorization sau identification.
10. Xác minh audit giữ immutable principal, actor và mapping change.
11. Sau khắc phục, lặp lại test và cập nhật inventory.

Không dò account thật hàng loạt, không link identity của người khác và không thay recovery factor production trong bài kiểm thử thông thường.

## 33. Ứng phó khi identity mapping bị sai hoặc bị chiếm

Khi phát hiện account collision, mapping sai hoặc identity bị liên kết trái phép, cần xác định principal và resource nào bị ảnh hưởng.

Quy trình:

1. Xác định internal ID, issuer, external subject, tenant và thời gian.
2. Bảo toàn directory history, mapping audit, login event và account-link record.
3. Tạm dừng mapping hoặc link path bị nghi ngờ theo runbook.
4. Revoke session, refresh token và authenticator bị ảnh hưởng.
5. Xác minh ownership bằng nguồn authoritative và proofing độc lập.
6. Xác định resource, role, group và dữ liệu đã được truy cập qua mapping sai.
7. Sửa mapping, tách hoặc merge account theo quy trình có approval.
8. Thu hồi quyền được cấp nhầm và kiểm tra downstream cache/token.
9. Kiểm tra persistence như external identity mới hoặc recovery method lạ.
10. Thông báo và hỗ trợ chủ thể bị ảnh hưởng theo policy.
11. Cập nhật detection, lifecycle và inventory.

Không chỉ đổi email hoặc username nếu internal mapping đã bị chiếm. Cần thu hồi session và credential dẫn xuất, xác minh ownership, kiểm tra quyền và bảo toàn audit.

## 34. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên mức độ tin cậy của identity source, độ ổn định của identifier, tác động của mapping và khả năng chuyển account/tenant.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Identifier stability | Identifier có thể đổi hoặc tái sử dụng không? |
| Namespace | Uniqueness được enforce trong phạm vi nào? |
| Proofing | Ownership có được xác minh không? |
| Federation | Issuer/subject/audience có ràng buộc không? |
| Tenant | Tenant context có lấy từ identity đáng tin không? |
| Lifecycle | Rename, merge, disable và delete có đồng bộ không? |
| Recovery | Kẻ khác có thể gắn authenticator mới không? |
| Enumeration | Response có tiết lộ account state không? |
| Attribution | Audit có giữ actor và immutable principal ID không? |
| Downstream | Cache, token và resource mapping có được cập nhật không? |

Các trường hợp thường cần ưu tiên cao:

- Email/phone là khóa identity duy nhất và có thể tái sử dụng.
- Federation mapping dựa trên display name hoặc email không ổn định.
- Duplicate account được xử lý bằng cách chọn record đầu tiên.
- Tenant ID do client điều khiển mà không xác minh membership.
- Account linking chỉ dựa vào email trùng.
- Recovery có thể thay authenticator mà không proof đủ mạnh.
- Disable account không revoke session/token hoặc group membership.
- Resource lookup coi ID là bằng chứng quyền truy cập.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ principal có immutable ID và namespace rõ | Đo identity integrity |
| Số duplicate/collision chưa xử lý | Phát hiện mapping risk |
| Tỷ lệ external mapping dùng issuer + stable subject | Đo federation quality |
| Số account link/merge có approval và evidence | Đo governance |
| Thời gian deprovision tới revoke session/assignment | Đo lifecycle |
| Số enumeration anomaly và recovery abuse | Đo detection |
| Tỷ lệ identifier có verified state và source | Đo proofing |
| Số tenant mismatch bị chặn | Đo isolation |
| Số stale mapping/cache sau rename hoặc disable | Đo consistency |
| Tỷ lệ identity change có audit actor | Đo accountability |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá identity integrity chỉ bằng số account duy nhất; cần kiểm tra mapping, namespace, lifecycle và nguồn xác minh.

## 35. Ví dụ thực hành: account linking sau khi đổi email

Một ứng dụng doanh nghiệp cho phép user đăng nhập bằng local account hoặc SSO. Local account được tạo bằng email làm khóa lookup. Sau khi nhân viên đổi email, IdP cập nhật email mới; một người khác sau này được cấp lại email cũ. Ứng dụng tự động link SSO identity với local account dựa trên email không phân biệt issuer và không yêu cầu xác nhận.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Email là primary identity key | Email tái sử dụng có thể gắn sai account | Dùng immutable internal ID |
| Link dựa trên email trùng | Account takeover qua identity collision | Yêu cầu xác minh ownership và approval |
| Không lưu issuer/subject | External identity mapping mơ hồ | Dùng issuer + stable subject |
| Session cũ vẫn tồn tại sau link | Credential cũ tiếp tục truy cập | Revoke session và refresh token |
| Audit chỉ ghi email | Không truy vết được account thực | Ghi immutable principal và actor |

Nhóm chuyển sang internal immutable ID, lưu federation mapping theo issuer và stable subject, yêu cầu user đã xác thực cả hai account trước khi link và gửi thông báo qua kênh đã xác minh. Họ thêm collision review, revoke session sau link/merge và kiểm thử sandbox với email tái sử dụng. Kết quả xác nhận email trùng không thể tự động chuyển ownership.

Ví dụ cho thấy identifier thuận tiện cho liên hệ không nên được dùng làm bằng chứng identity. Cần tách thuộc tính mutable khỏi principal ID và kiểm soát quy trình liên kết.

## 36. Sai lầm thường gặp

- **Coi username/email là authenticator:** biết identifier không chứng minh quyền sở hữu.
- **Dùng email làm primary key vĩnh viễn:** email có thể đổi hoặc tái cấp.
- **So sánh subject giữa issuer khác nhau:** bỏ qua namespace của federation.
- **Tự động link account theo email:** tạo account takeover khi collision hoặc recycling.
- **Chọn record đầu tiên khi duplicate:** có thể xác thực vào sai principal.
- **Chuẩn hóa mọi identifier giống nhau:** có thể gộp hai identity khác nhau.
- **Tin tenant ID từ client:** cho phép tenant confusion.
- **Chỉ disable account trong directory:** session/token hoặc downstream mapping vẫn tồn tại.
- **Dùng display name làm khóa:** display name không ổn định và có thể trùng.
- **Dựa vào UUID khó đoán để authorize:** identifier không thay authorization.
- **Không giữ actor trong impersonation audit:** mất attribution.
- **Phản hồi login/recovery quá chi tiết:** hỗ trợ account enumeration.
- **Merge account không lưu provenance:** khó điều tra và rollback.
- **Không reconcile SCIM/federation:** stale mapping và group membership tồn tại.

## 37. Checklist quản lý identification failure

- [ ] Identification, authentication và authorization được phân biệt rõ.
- [ ] Identifier có namespace và uniqueness constraint.
- [ ] Immutable internal ID được dùng làm khóa liên kết chính.
- [ ] Email, phone, username và display name được coi là mutable attributes.
- [ ] Normalization/canonicalization được định nghĩa theo từng loại identifier.
- [ ] Unicode confusable và mixed-script được xử lý theo policy.
- [ ] Login, signup và recovery hạn chế account enumeration.
- [ ] Identity proofing phù hợp mức độ nhạy cảm của account.
- [ ] Account linking/merge xác minh ownership và giữ provenance.
- [ ] Identifier reuse, tombstone và stale reference có lifecycle policy.
- [ ] Federation mapping gắn với issuer và stable subject.
- [ ] OIDC/SAML validation đầy đủ trước khi map local identity.
- [ ] Tenant context được xác minh server-side.
- [ ] Resource ID không được coi là bằng chứng ownership hoặc authorization.
- [ ] Workload/device identity có nguồn cấp và trust boundary rõ.
- [ ] SCIM/directory sync xử lý create, update, disable và reconcile.
- [ ] Impersonation ghi cả actor và effective subject.
- [ ] Log giữ immutable principal, issuer, tenant và mapping event.
- [ ] Privacy minimization và retention của identifier được xác định.
- [ ] Kiểm thử dùng account/identifier canary và không dò account thật hàng loạt.
- [ ] Incident response revoke session, credential và downstream mapping.
- [ ] Inventory có source, owner, verified state, review date và evidence.

Identification failure xảy ra khi hệ thống gắn một request, session hoặc resource với sai principal hoặc sai namespace. Khi tổ chức dùng identifier ổn định, xác minh nguồn và ownership, quản lý mapping/federation theo issuer, kiểm soát lifecycle và tenant context, đồng thời giữ audit có attribution, hệ thống giảm nguy cơ account collision, impersonation và cross-tenant confusion trong toàn bộ attack surface.
