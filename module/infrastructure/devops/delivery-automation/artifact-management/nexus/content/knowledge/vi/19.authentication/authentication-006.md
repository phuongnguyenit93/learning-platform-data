# Tích hợp LDAP theo mô hình danh tính của tổ chức

## 1. Mục tiêu và nguyên tắc thiết kế

Sonatype Nexus Repository thường nằm giữa nhiều nhóm người dùng: developer, CI/CD, release manager, security, auditor và quản trị viên. Khi tổ chức đã quản lý danh tính tập trung bằng LDAP hoặc Active Directory, tích hợp LDAP giúp người dùng đăng nhập Nexus bằng tài khoản tổ chức và cho phép quản trị quyền theo nhóm directory.

Một thiết kế tốt cần trả lời bốn câu hỏi:
1. Nexus kết nối tới directory nào, qua giao thức bảo mật nào và bằng tài khoản bind nào?
2. Nexus tìm user theo base DN, filter và thuộc tính định danh nào?
3. Nhóm LDAP/AD nào đại diện cho vai trò trong Nexus?
4. Nếu directory mất kết nối, đổi cấu trúc OU hoặc người dùng chuyển nhóm thì quyền thay đổi ra sao?

Cần giữ hai lớp riêng biệt:
- **Authentication (xác thực):** LDAP xác minh danh tính và credential.
- **Authorization (ủy quyền):** Nexus quyết định danh tính đó được browse, read, upload, delete hoặc quản trị repository nào.

LDAP xác nhận user hợp lệ không có nghĩa user tự động có quyền quản trị Nexus. Quyền phải được ánh xạ và cấp theo role/privilege tối thiểu.

**Phạm vi:** Bài hướng dẫn mô hình LDAP/Active Directory tích hợp với Nexus Repository 3. Tên menu, cấu hình LDAP realm, thuộc tính hỗ trợ, khả năng group mapping và failover phụ thuộc version/edition. Tên miền, DN và OU bên dưới là giả định; xác minh schema và tài liệu đúng phiên bản trước triển khai.

## 2. Mô hình danh tính tổ chức

### 2.1. Ví dụ cấu trúc directory

Giả sử domain LDAP của tổ chức Acme là:

```text
dc=acme,dc=example
```

Cấu trúc minh họa:

```text
dc=acme,dc=example
├── ou=People
│   ├── uid=linh
│   ├── uid=minh
│   └── uid=ci-publisher
├── ou=Groups
│   ├── cn=nexus-readers
│   ├── cn=nexus-developers
│   ├── cn=nexus-publishers
│   ├── cn=nexus-release-managers
│   └── cn=nexus-admins
└── ou=ServiceAccounts
    └── uid=svc-nexus-ldap
```

Directory thật có thể dùng sAMAccountName, userPrincipalName, uid, cn, nested groups hoặc OU khác. Trước cấu hình Nexus, làm việc với directory owner để xác định:
- LDAP/AD endpoints và máy chủ dự phòng.
- Base DN cho user và group.
- Thuộc tính login ổn định.
- Schema group và cách biểu diễn thành viên.
- Service account được phép bind/search.
- CA certificate và yêu cầu TLS.
- Chính sách lockout, password expiry và account disable.

### 2.2. Dùng group theo chức năng

| LDAP/AD group | Mục đích tổ chức | Quyền Nexus dự kiến |
| --- | --- | --- |
| nexus-readers | Chỉ xem/tải artifact | Read trên repository được phép |
| nexus-developers | Developer tiêu thụ artifact | Read/browse trên group repository |
| nexus-publishers | CI hoặc nhóm publish | Add/upload vào hosted repository cụ thể |
| nexus-release-managers | Người phê duyệt release | Quyền release theo quy trình |
| nexus-admins | Quản trị nền tảng | Administrative privileges theo phân công |

Tách nhóm directory giúp quản lý vòng đời nhân sự và phân quyền từ nguồn tập trung. Tuy nhiên, LDAP group chỉ cung cấp dữ liệu thành viên; Nexus cần mapping sang role/privilege.

### 2.3. Tránh nhóm quá rộng

Không ánh xạ Domain Users, All Employees hoặc Authenticated Users sang role có quyền ghi rộng. Không cấp admin cho nhóm IT chung chỉ vì họ quản lý máy chủ. Mỗi group cần owner, mục đích, người duyệt thành viên và review định kỳ.

## 3. Luồng xác thực và ủy quyền

```mermaid
sequenceDiagram
    participant U as User / CI
    participant N as Nexus Repository
    participant L as LDAP / Active Directory
    participant R as Nexus Roles & Privileges
    U->>N: Login bằng username/password
    N->>L: Bind/search user theo cấu hình
    L-->>N: User entry và thuộc tính
    N->>L: Xác minh credential
    L-->>N: Authentication result
    N->>L: Tra cứu group membership
    L-->>N: Group memberships
    N->>R: Ánh xạ group/user sang role
    R-->>N: Effective privileges
    N-->>U: Session và quyền truy cập
```

Sơ đồ mô tả luồng logic; chi tiết bind/search, cache membership và thứ tự xử lý phụ thuộc Nexus version và cấu hình realm.

- LDAP trả lời user có đăng nhập hợp lệ không.
- Group membership giúp Nexus xác định vai trò.
- Nexus role/privilege quyết định user được hành động nào.
- User có thể thuộc nhiều group; quyền hiệu lực có thể là hợp của nhiều role.
- Khi user bị disable hoặc xóa khỏi group, thời điểm quyền thay đổi phụ thuộc session/cache và cơ chế của sản phẩm.

Không dùng LDAP group membership để suy ra quyền nếu chưa kiểm tra effective privileges trong Nexus.

## 4. Chuẩn bị kết nối LDAP an toàn

### 4.1. Chọn endpoint và giao thức

Directory có thể cung cấp LDAP qua TLS (LDAPS) hoặc LDAP với StartTLS, tùy chính sách tổ chức và hỗ trợ của Nexus version. Endpoint ví dụ:

```text
ldaps://ldap01.acme.example:636
ldaps://ldap02.acme.example:636
```

Không dùng LDAP clear-text qua mạng không tin cậy để truyền password hoặc dữ liệu danh tính. Dùng hostname DNS ổn định và certificate có Subject Alternative Name (SAN) khớp hostname.

### 4.2. Trust certificate

Nếu directory dùng CA nội bộ:
1. Lấy root/intermediate CA từ PKI owner qua kênh đáng tin.
2. Xác minh fingerprint và thời hạn certificate.
3. Cài CA vào trust store mà JVM/Nexus thực sự sử dụng theo hướng dẫn triển khai.
4. Kiểm tra TLS từ đúng host/container chạy Nexus.
5. Kiểm tra từng LDAP node dự phòng.
6. Lập lịch gia hạn CA/server certificate và thay trust anchor.

Không tắt certificate validation hoặc chuyển sang LDAP clear-text để né lỗi trust. Khi TLS handshake lỗi, điều tra hostname, SAN, chain, expiry, protocol/cipher và trust store.

### 4.3. Bind account chỉ có quyền đọc

Tạo service account riêng, ví dụ svc-nexus-ldap, chỉ có quyền bind/search/read trên OU cần thiết.

Không dùng Domain Administrator, directory manager/root account hoặc tài khoản cá nhân quản trị viên. Tách credentials LDAP bind khỏi credentials đăng nhập Nexus. Lưu bind password trong cơ chế secret/config được bảo vệ theo hướng dẫn Nexus; hạn chế quyền đọc và không đưa password vào Git, shell history hoặc log.

### 4.4. Availability và timeout

Xác định endpoint dự phòng nếu directory có HA. Kiểm tra hành vi khi LDAP primary down, DNS lỗi, certificate hết hạn, bind account bị khóa/password hết hạn, directory chậm hoặc hai node trả membership khác nhau.

Failover, connection pooling và timeout phụ thuộc Nexus version. Không suy luận rằng khai báo hai URL tự động bảo đảm failover; phải thử.

## 5. Cấu hình user search

### 5.1. Base DN

User search base xác định vùng directory mà Nexus tìm tài khoản. Ví dụ:

```text
ou=People,dc=acme,dc=example
```

Thu hẹp base DN giúp tránh tìm nhầm service account hoặc user ngoài phạm vi. Nếu user nằm ở nhiều OU, phối hợp directory owner để chọn base phù hợp và hiểu cách subtree search hoạt động.

### 5.2. Username attribute

Thuộc tính login phải ổn định và duy nhất trong phạm vi search. Ví dụ phổ biến:
- uid trong OpenLDAP.
- sAMAccountName trong Active Directory.
- userPrincipalName nếu tổ chức dùng UPN làm login.

Không đổi thuộc tính theo phỏng đoán. Thử user hợp lệ, alias, tên có ký tự đặc biệt và tài khoản bị disable.

### 5.3. User search filter

Filter khái niệm cho OpenLDAP:

```text
(&(objectClass=inetOrgPerson)(uid={0}))
```

Filter khái niệm cho Active Directory:

```text
(&(objectCategory=person)(objectClass=user)(sAMAccountName={0}))
```

Placeholder {0} chỉ minh họa vị trí username; cú pháp chính xác phụ thuộc cấu hình LDAP realm của Nexus version. Xác minh trường cấu hình và cách escape LDAP filter value trước khi áp dụng.

Có thể thêm điều kiện user hoạt động theo thuộc tính directory hỗ trợ. Không tự suy đoán thuộc tính trạng thái account; tham khảo schema và chính sách AD/LDAP của tổ chức.

### 5.4. Escape và input không tin cậy

Username do client gửi là input không tin cậy. Nếu tự viết filter hoặc script kiểm tra ngoài Nexus, dùng LDAP library có chức năng escape filter assertion value theo RFC, không nối chuỗi raw. Chú ý ký tự *, (, ), backslash và null byte có thể làm thay đổi ý nghĩa filter nếu không được xử lý.

## 6. Cấu hình group search và membership

### 6.1. Group base DN

Ví dụ:

```text
ou=Groups,dc=acme,dc=example
```

Giới hạn phạm vi group giúp Nexus chỉ xem các nhóm được thiết kế cho repository access.

### 6.2. Schema membership

OpenLDAP có thể biểu diễn membership trên group entry bằng member, uniqueMember hoặc memberUid. Active Directory thường dùng member trên group và có thể cung cấp memberOf trên user. Không giả định tất cả LDAP server dùng cùng schema.

Làm rõ với directory owner:
- Group object class và thuộc tính tên group.
- Membership nằm trên group hay user.
- DN hay username được lưu làm member value.
- Có nested group không.
- Có dynamic/expiring membership không.
- User disabled có còn là member không.

### 6.3. Nested groups

Nếu nexus-publishers là thành viên của nexus-developers, user trong publisher có thể hoặc không được coi là member developers tùy cách Nexus/LDAP query nested membership.

Không giả định nested group được mở rộng đệ quy. Kiểm tra hành vi của đúng Nexus version và directory schema. Nếu chưa được hỗ trợ hoặc không nhất quán, dùng group trực tiếp dành riêng cho Nexus để làm rõ quyền.

### 6.4. Group mapping

Cần mapping từng group sang role/privilege do Nexus tạo. Không dùng tên group làm bằng chứng quyền nếu role mapping thiếu hoặc trỏ nhầm.

## 7. Ánh xạ LDAP group sang Nexus roles

### 7.1. Tách vai trò theo hành động

| Nexus role logic | Privileges minh họa | LDAP group |
| --- | --- | --- |
| role-nexus-read | Read/browse repository được duyệt | nexus-readers |
| role-nexus-developer | Read group repository developer | nexus-developers |
| role-nexus-publish-maven | Add/upload Maven hosted cụ thể | nexus-maven-publishers |
| role-nexus-publish-npm | Add/upload npm hosted cụ thể | nexus-npm-publishers |
| role-nexus-release | Quyền release được xác định riêng | nexus-release-managers |
| role-nexus-admin | Administrative privileges cần thiết | nexus-admins |

Tên role và privilege thực tế phải lấy từ Nexus version/format. Bảng mô tả mục tiêu quyền, không phải tên privilege bảo đảm tồn tại nguyên văn.

### 7.2. Least privilege

Không tạo một role Nexus User toàn quyền mọi repository. Phân chia:
- Read trên group repository cần tiêu thụ.
- Upload chỉ vào hosted repository đúng format.
- Delete/edit theo quy trình và giới hạn người.
- Repository administration cho platform administrators.
- User/security administration cho nhóm chịu trách nhiệm.

CI publisher thường cần read dependency qua group và upload artifact vào hosted; không cần quản trị realm, tạo repository hay xóa asset team khác.

### 7.3. Quyền cộng dồn

User có thể thuộc nhiều group và nhận nhiều role. Role giới hạn không nhất thiết phủ định privilege rộng từ role khác. Kiểm tra effective permissions của user thực tế, gồm LDAP mappings, local Nexus roles, built-in roles, anonymous access và role inheritance.

Không chỉ kiểm từng role; đăng nhập test account và xác minh hành động được phép/bị từ chối.

## 8. Realm và tài khoản cục bộ khẩn cấp

Nexus có cơ chế security realm để bật phương thức xác thực. LDAP realm cần cấu hình và kích hoạt theo hướng dẫn version. Nếu nhiều realm cùng hoạt động, thứ tự/ưu tiên có thể ảnh hưởng cách user được xác minh; kiểm tra hành vi thực tế trước khi thay đổi.

### 8.1. Break-glass account

Giữ một tài khoản quản trị cục bộ khẩn cấp theo chính sách để xử lý khi LDAP/DNS/certificate lỗi. Tài khoản phải có credential mạnh, lưu trong vault, không dùng hằng ngày, chỉ người được ủy quyền truy cập, có checkout/audit/rotation và được kiểm tra định kỳ.

Break-glass là phương án khôi phục được kiểm soát, không phải tài khoản dùng thường xuyên. Không tạo nhiều local admin không owner.

### 8.2. Identity collision

Tùy version/cấu hình, LDAP user có thể được tìm/đăng nhập và ánh xạ role khi cần; không giả định mọi user tự động provision giống nhau. Kiểm tra cách Nexus tạo identity, lưu user state và xử lý user local cùng username.

Đặc biệt thử local user và LDAP user trùng tên, user đổi UPN/login attribute, user bị xóa rồi tạo lại với DN khác, hoặc username được tái sử dụng cho nhân sự mới. Không để account mới kế thừa quyền của người trước.

## 9. Quy trình triển khai

### 9.1. Chuẩn bị

Làm việc với directory owner để nhận LDAP URLs, base DN, user/group attributes và filters, bind account/read scope, CA chain, TLS policy, group names, timeout/failover expectation và contact escalation.

Ghi lại cấu hình hiện tại, backup theo quy trình Nexus và xác định đường quay lại đăng nhập cũ. Không lưu bind password dạng plaintext trong tài liệu/ticket.

### 9.2. Cấu hình logic trong Nexus

Tên menu phụ thuộc version; trong phần quản trị, tìm Security/LDAP hoặc realm tương ứng theo tài liệu.

1. Khai báo LDAP server endpoint và TLS.
2. Kiểm tra kết nối từ host/container Nexus tới directory.
3. Khai báo bind DN/service account và credential.
4. Khai báo user base DN, login attribute và search filter.
5. Khai báo group base DN, group object/name attribute và membership.
6. Tạo Nexus roles/privileges theo mục đích.
7. Map LDAP groups sang role trong cơ chế Nexus hỗ trợ.
8. Test authentication và authorization bằng account mẫu.
9. Chỉ đưa LDAP realm vào luồng đăng nhập chính sau khi test đạt.

Một số version có chức năng test connection/user mapping hoặc cách cấu hình UI/API khác nhau. Dùng chức năng được công bố; không sửa database hay file nội bộ nếu tài liệu không yêu cầu.

### 9.3. Ma trận thử nghiệm

| Test identity | LDAP status/group | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| dev-read-01 | Active, nexus-readers | Browse/pull | Read repository cho phép |
| dev-read-01 | Không có publisher group | Upload hosted | Bị từ chối |
| ci-publish-01 | Active, publisher group | Upload đúng hosted | Thành công |
| ci-publish-01 | Publisher group | Admin UI/repository config | Bị từ chối |
| former-user | Disabled/removed from group | Login/action | Bị từ chối theo policy |
| multi-role-user | Reader + publisher | Read và upload đúng scope | Chỉ quyền đã duyệt |
| unknown-user | Không tồn tại | Login | Bị từ chối |
| break-glass-admin | Local account | Login khi LDAP gián đoạn | Khôi phục theo runbook |

Dùng test identity được directory owner tạo/xóa; tránh dùng tài khoản nhân viên thật nếu có thể.

## 10. Kiểm tra sau khi bật LDAP

### 10.1. Authentication

Xác minh user hợp lệ đăng nhập được; password sai và user không tồn tại bị từ chối; user disabled/locked bị xử lý đúng policy; bind account search đúng OU; TLS certificate được validate; LDAP secondary hoạt động.

### 10.2. Authorization

Reader tải được nhưng không upload/delete; publisher upload đúng hosted nhưng không quản trị repository; release manager chỉ có hành động được duyệt; admin có quyền theo phạm vi; user ngoài group bị từ chối; anonymous access không mở rộng quyền vô tình.

### 10.3. Group change và revocation

Thử chuyển test user từ publisher sang reader:
1. Xóa user khỏi group publisher.
2. Thêm user vào group reader.
3. Kiểm thời gian Nexus phản ánh membership mới.
4. Kiểm session đang đăng nhập và request mới.
5. Nếu cần, dùng cơ chế logout/session/token revocation được hỗ trợ.
6. Ghi nhận cache/session delay và kỳ vọng vận hành.

Không hứa rằng xóa user khỏi LDAP group lập tức chấm dứt mọi session/token nếu chưa kiểm chứng.

## 11. Vận hành, giám sát và audit

Theo dõi connection failures, bind/search errors, authentication failure/success bất thường, login latency/timeout, TLS certificate expiry, service account lockout/password expiry, group mapping changes, user được cấp role và repository actions theo principal.

Audit log cần trả lời user nào thực hiện action gì, ở repository nào và thời điểm nào. Không ghi password, bind secret, token hoặc raw credential. Giới hạn người đọc log vì username, group và path có thể là thông tin nội bộ.

### 11.1. Review membership

Directory owner và Nexus owner cùng review định kỳ:
- Ai đang ở nexus-admins?
- Publisher group còn đúng thành viên và CI service account không?
- Service account có quyền dư không?
- Group cũ không còn dùng có thể loại bỏ?
- Người rời tổ chức đã bị disable/mất quyền đúng hạn?
- Có local account trùng identity LDAP?

Joiner/mover/leaver process phải bao phủ quyền Nexus, tránh quyền repository tồn tại sau khi nhân sự đổi nhóm hoặc rời dự án.

## 12. Xử lý sự cố LDAP

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Connection timeout | DNS, firewall, route hoặc LDAP down | Resolve hostname, port, network path, server health |
| TLS handshake/certificate error | CA chưa trust, SAN mismatch, cert hết hạn | Chain, hostname, JVM trust store, expiry |
| Bind failed | DN/password sai, account locked/expired | Bind DN, secret rotation, account status |
| User không tìm thấy | Base DN/filter/attribute sai | Search base, login attribute, filter |
| Login được nhưng không có quyền | Group search/mapping/role sai | Group base, membership attribute, role mapping |
| User có quá nhiều quyền | Group overlap/role cộng dồn | Effective privileges, nested groups, anonymous/local roles |
| Nested group không nhận | Behavior khác kỳ vọng | Xác minh support; dùng direct group nếu cần |
| LDAP primary down | Failover chưa hoạt động | Secondary, timeout và DNS |
| User bị xóa khỏi group vẫn thao tác | Session/token/cache còn hiệu lực | Logout/revoke theo cơ chế hỗ trợ |
| Admin bị khóa | Realm/realm order hoặc directory outage | Break-glass theo runbook, phục hồi LDAP |
| Chỉ CI bị 401/403 | CI dùng identity khác developer | Secret, service account, role mapping, endpoint |
| Login chậm | Search scope rộng/filter kém/LDAP latency | Base DN, directory index, timeout, pool |

Runbook:
1. Ghi thời điểm, Nexus version, LDAP endpoint và request/correlation ID.
2. Phân loại lỗi: kết nối, TLS, bind, user search, authentication hay authorization.
3. Kiểm DNS/network từ host/container Nexus.
4. Xác minh certificate chain và trust store.
5. Kiểm bind account bằng công cụ directory được duyệt, không log secret.
6. Thử user search bằng base DN/filter đã cấu hình.
7. Kiểm group membership và effective role trong Nexus.
8. Đối chiếu session/cache và thời gian revocation.
9. Nếu cần, chuyển endpoint dự phòng hoặc break-glass theo runbook.
10. Sau khôi phục, kiểm lại quyền test accounts và audit.

Không sửa filter, role mapping hoặc cấp admin rộng trên production theo phỏng đoán chỉ để một user đăng nhập được.

## 13. Thay đổi directory và nâng cấp Nexus

LDAP integration chịu ảnh hưởng khi tổ chức đổi domain/base DN, chuyển OU, đổi login attribute, group naming/schema, nested membership, CA, LDAPS endpoint, bind account password hoặc Nexus/Java runtime.

Trước thay đổi:
1. Xác nhận Nexus version đích và khả năng cấu hình LDAP.
2. Cập nhật cấu hình bản staging bằng secret mechanism an toàn.
3. Test user search, group search, role mapping và TLS.
4. Test identity cũ/mới và trường hợp deny.
5. Test failover và break-glass.
6. Rollout có change window.
7. Theo dõi login, authorization và audit.
8. Lưu config đã redaction và rollback plan.

Khi thay base DN hoặc username attribute, đánh giá identity đã tồn tại trong Nexus. Không giả định user cũ tự liên kết đúng với entry mới nếu DN/login thay đổi.

## 14. Tình huống thực hành

**Tình huống A.** User đăng nhập thành công nhưng không nhìn thấy repository.

**Đáp án:** Authentication đạt, authorization có thể thiếu group mapping hoặc role. Kiểm group search base/filter, privilege và effective permissions; không đổi mật khẩu LDAP để sửa lỗi quyền.

**Tình huống B.** User trong nexus-publishers nhưng upload nhận 403.

**Đáp án:** Xác minh Nexus tìm được group theo membership schema, group đã map role upload, role trỏ đúng hosted repository/format và client dùng đúng identity.

**Tình huống C.** Tất cả user LDAP không đăng nhập được sau khi thay certificate.

**Đáp án:** Điều tra TLS chain, SAN, expiry và JVM trust store. Kiểm từng LDAP endpoint dự phòng. Dùng break-glass chỉ theo runbook.

**Tình huống D.** Nhân viên rời publisher group nhưng còn dùng session đang mở.

**Đáp án:** Membership mới có thể chưa áp dụng cho session/token/cache hiện tại. Kiểm cơ chế revocation, thực hiện logout/session revocation được hỗ trợ và xác minh request mới.

**Tình huống E.** nexus-admins tăng thành viên sau khi bật nested group.

**Đáp án:** Nested membership có thể kéo theo group ngoài dự kiến. Thử trong staging, rà membership graph và role mapping; dùng direct group có owner nếu cần.

**Tình huống F.** Bind account bị khóa sau nhiều lần login lỗi.

**Đáp án:** Đây là service account Nexus dùng bind/search, không phải password người dùng. Kiểm credential rotation, lockout, secret store và kết nối; phối hợp directory owner để mở khóa theo quy trình.

**Tình huống G.** LDAP primary down nhưng secondary vẫn khỏe.

**Đáp án:** Xác minh failover được cấu hình theo khả năng version, timeout hợp lý và certificate/credential hợp lệ ở secondary. Kiểm log để xác nhận request đã chuyển endpoint.

## 15. Checklist nghiệm thu

- [ ] Directory owner xác nhận endpoint, base DN, schema và group owner.
- [ ] Nexus version/edition hỗ trợ cấu hình LDAP dự kiến.
- [ ] TLS/LDAPS hoặc StartTLS được xác minh từ host/container Nexus.
- [ ] CA chain, SAN và thời hạn certificate hợp lệ.
- [ ] Bind account riêng, chỉ có quyền search/read cần thiết.
- [ ] User base DN, login attribute và filter đã thử với test account.
- [ ] Group base DN, membership attribute và nested-group behavior đã xác minh.
- [ ] LDAP groups được map sang Nexus roles/privileges tối thiểu.
- [ ] Effective permissions, anonymous access và local roles được kiểm tra.
- [ ] Reader không upload; publisher không admin; admin group có owner.
- [ ] Break-glass local admin được bảo vệ và diễn tập.
- [ ] Failover, timeout, bind account rotation và cert renewal có runbook.
- [ ] Session/cache/revocation behavior được hiểu và kiểm thử.
- [ ] Audit/log không chứa password, token hoặc bind secret.
- [ ] Staging test, rollback và monitoring đạt trước production.
- [ ] Membership được review theo joiner/mover/leaver.

## 16. Kết luận

Tích hợp LDAP hiệu quả bắt đầu từ mô hình danh tính của tổ chức: directory cung cấp user/group có owner; Nexus dùng bind account tối thiểu để tìm danh tính; TLS bảo vệ kết nối; group mapping chuyển thành role/privilege đúng phạm vi. Xác thực và ủy quyền phải được kiểm tra riêng.

Trước production, thử user search, group membership, quyền allow/deny, nested groups, session revocation, TLS, failover và break-glass trên staging. Khi directory thay đổi, đánh giá lại base DN, login attribute và group mapping. Cách làm này giúp Nexus dùng danh tính tập trung mà vẫn giữ quyền truy cập artifact rõ ràng, có thể kiểm toán và phục hồi khi LDAP gián đoạn.

