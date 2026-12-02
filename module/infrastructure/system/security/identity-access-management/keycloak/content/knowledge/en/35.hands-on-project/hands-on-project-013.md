# Khôi phục bản sao lưu và kiểm tra nâng cấp trên môi trường thử

## Mục tiêu thực hành

Một bản sao lưu chỉ có giá trị phục hồi khi có thể khôi phục và dùng được. Tương tự, một bản nâng cấp Keycloak chỉ đủ điều kiện triển khai khi đã kiểm tra dữ liệu, đăng nhập, phân quyền, các tích hợp và phương án quay lui với đúng phiên bản dự kiến.

Bài này kết hợp hai diễn tập trên môi trường cô lập:

1. Khôi phục một bộ backup bằng phiên bản Keycloak tương ứng và xác minh trạng thái đã phục hồi.
2. Nâng cấp bản khôi phục lên phiên bản đích, kiểm tra hành vi, rồi diễn tập quay lui bằng bộ ứng dụng và database trước nâng cấp.

Ví dụ lệnh database sử dụng PostgreSQL. Nếu triển khai dùng hệ quản trị khác, giữ nguyên các cổng kiểm chứng nhưng dùng công cụ backup/restore được nhà cung cấp database hỗ trợ. Các kiểm tra Keycloak áp dụng cho OIDC, SAML, MFA, role, group, IdP ngoài và hệ thống nhiều tenant; không phụ thuộc Java hoặc Spring Security.

## 1. Định nghĩa kết quả cần chứng minh

Có ít nhất ba kết luận độc lập:

| Kết luận | Bằng chứng cần có |
| --- | --- |
| Bộ backup khôi phục được | Database được dựng lại, cấu hình/secret cần thiết có đủ, phiên bản cũ hoạt động |
| Phiên bản mới tương thích | Migration hoàn tất và các hành vi chức năng/an ninh trọng yếu đạt |
| Có thể quay lui | Dựng lại được phiên bản cũ cùng database trước nâng cấp trong thời gian đã đo |

Một lệnh restore trả exit code 0 không đủ để chứng minh người dùng đăng nhập được. Một trang login mở được không đủ để chứng minh role/group hoặc chính sách tenant còn đúng. Một image cũ vẫn còn trong registry không đủ để chứng minh có thể chạy nó trên schema đã được phiên bản mới thay đổi.

Theo [hướng dẫn nâng cấp Keycloak](https://www.keycloak.org/docs/latest/upgrading/), không được coi database đã migration là có thể dùng lại an toàn với phiên bản server cũ. Khi cần quay lui sau thay đổi schema, phải khôi phục bộ cài/cấu hình cũ cùng database từ backup phù hợp.

## 2. Chốt phiên bản và phạm vi thay đổi

Dùng hai ký hiệu trong toàn bài:

```text
V0 = phiên bản Keycloak đang có, đã tạo dữ liệu nguồn
V1 = phiên bản Keycloak dự kiến nâng cấp
```

Trước khi chạy, thay chúng bằng phiên bản đầy đủ và digest image hoặc checksum bộ cài thật. Không dùng tag `latest` cho diễn tập vì kết quả sẽ không còn gắn với một hiện vật cụ thể.

Ghi lại:

- Phiên bản Keycloak, image digest, các feature được bật/tắt.
- Phiên bản database, công cụ dump/restore và driver được dùng theo cấu hình hỗ trợ.
- Custom provider, theme và checksum từng artifact.
- Các tùy chọn build, runtime, hostname, proxy, cache và cấu hình cụm.
- Tham chiếu secret, keystore, trust store, vault hoặc HSM cần thiết.
- Những thay đổi dự kiến về cấu hình và hành vi khi chuyển từ V0 sang V1.

Đọc migration note cho toàn bộ khoảng phiên bản đi qua, không chỉ trang giới thiệu của V1. Kiểm tra ma trận database được cả hai phiên bản hỗ trợ. Database mới nhất trên thị trường chưa chắc thuộc tập Keycloak hỗ trợ; đối chiếu [hướng dẫn database của Keycloak](https://www.keycloak.org/server/db) cho đúng release đang dùng.

Bài cơ bản giữ nguyên major version database và chỉ thay Keycloak. Nếu đồng thời đổi database engine/major version, hệ điều hành, proxy và nhiều provider, bạn sẽ khó xác định nguyên nhân khi có lỗi. Các thay đổi bổ sung cần được tách thành pha hoặc ghi rõ trong ma trận biến đổi.

## 3. Tạo môi trường diễn tập có ranh giới rõ ràng

### 3.1. Các nhánh dữ liệu

Chuẩn bị các database thử riêng:

```mermaid
flowchart TD
    S[Nguồn lab chạy V0] --> B0[Backup B0]
    B0 --> R[Database R: khôi phục V0]
    R --> D[Áp dụng lại thay đổi an ninh cần thiết]
    D --> B1[Backup B1 trước nâng cấp]
    B1 --> U[Database U: thử nâng cấp V1]
    B1 --> RB[Database RB: diễn tập quay lui V0]
```

Ví dụ tên:

| Nhánh | Database | Server dùng dữ liệu |
| --- | --- | --- |
| Nguồn lab | `kc_lab_source` | V0 |
| Khôi phục | `kc_rehearsal_restore` | V0 |
| Nâng cấp | `kc_rehearsal_upgrade` | V1 sau migration |
| Quay lui | `kc_rehearsal_rollback` | V0 từ B1 |

Không chạy các phiên bản cũ/mới lên cùng database một cách tùy ý. Các nhánh phải có quyền truy cập database, cấu hình cluster discovery và cache riêng để tránh vô tình gia nhập cùng cụm.

### 3.2. Cô lập trước khi khởi động clone

Clone Keycloak có thể chứa client secret, khóa ký, thông tin MFA, thông tin kết nối LDAP/SMTP/IdP và các cấu hình tích hợp khác. Dù mang tên “test”, nó vẫn có thể phát hành token hoặc gửi request tới hệ thống thật nếu không được cô lập.

Trước lần boot đầu tiên:

- Dùng network/namespace/database riêng; chỉ cho người kiểm thử truy cập.
- Chặn egress tới database, SMTP, LDAP, IdP, webhook, client logout URL và hệ thống production ngoài phạm vi được duyệt.
- Dùng SMTP sink, IdP thử và dữ liệu liên kết thử khi cần kiểm tra tích hợp.
- Tách cache/discovery, storage và secret identity khỏi production.
- Xác nhận không có node hoặc cơ chế tự khởi động nào đang trỏ nhầm tới database đích.
- Bảo vệ kho backup và khóa giải mã với mức kiểm soát phù hợp dữ liệu bên trong.

Lab mặc định dùng dữ liệu tổng hợp từ nguồn lab. Nếu dùng bản sao production, phải có phạm vi sử dụng được phép, kiểm soát dữ liệu cá nhân và quy trình xử lý secret. Việc đổi nhãn môi trường không làm giảm độ nhạy của dữ liệu.

### 3.3. URL và issuer trong diễn tập

Có thể dùng một hostname thử ổn định, ví dụ `https://sso-rehearsal.lab.example`, cho các pha chạy nối tiếp. Client thử được đăng ký với redirect URI của môi trường thử.

Issuer sẽ khác production nếu hostname khác. Điều này phải xuất hiện trong kỳ vọng kiểm thử. Không tắt kiểm tra issuer ở ứng dụng chỉ để token của clone được chấp nhận.

Những thay đổi bắt buộc để cô lập, chẳng hạn hostname, SMTP, IdP thử hoặc logout URL, cần có danh sách rõ ràng. Giữ các thay đổi này nhất quán khi so sánh V0 và V1; nếu không, bạn có thể nhầm khác biệt môi trường với lỗi nâng cấp.

## 4. Xác định một bộ backup đủ để phục hồi

Một bộ backup nên được quản lý như một tập hiện vật có cùng điểm phục hồi:

| Thành phần | Vì sao cần? |
| --- | --- |
| Backup database | Lưu dữ liệu realm, client, user và các dữ liệu bền vững thuộc database |
| Image/bộ cài V0 | Tái tạo đúng runtime trước nâng cấp |
| Cấu hình build/runtime | Tái tạo hostname, database, feature, proxy và cơ chế vận hành |
| Provider và theme | Tránh boot được nhưng mất flow, mapper hoặc giao diện quan trọng |
| Secret/keystore/vault reference | Có thể giải mã, xác thực và ký theo cấu hình đã phục hồi |
| Cấu hình hạ tầng | Tái tạo TLS, routing, DNS, quyền database và cluster |
| Manifest và checksum | Gắn các hiện vật đúng bộ và kiểm tra tính toàn vẹn |
| Điểm phục hồi và nhật ký thay đổi | Biết backup chứa trạng thái nào, phần nào cần áp dụng lại |

Nếu khóa nằm ngoài database, backup database không tự sao lưu được khóa đó. Nếu dữ liệu user nằm trong LDAP, dump Keycloak cũng không tự phục hồi LDAP. Nếu log/audit được chuyển sang hệ thống ngoài, cần biết nguồn nào giữ bằng chứng đó.

Realm export hữu ích cho chuyển cấu hình hoặc một số tình huống import, nhưng không mặc nhiên là bản backup đầy đủ. Tài liệu [import/export của Keycloak](https://www.keycloak.org/server/importExport) nêu các giới hạn về tính nhất quán và dữ liệu không được export như một số trạng thái phiên/sự kiện. Trong bài này, dùng backup database cùng hiện vật vận hành để kiểm thử khôi phục.

Không sao chép một thư mục dữ liệu database đang chạy như thể đó là snapshot nhất quán. Dùng phương thức backup của database và bảo đảm các storage/snapshot liên quan có quan hệ nhất quán theo tài liệu nhà cung cấp.

## 5. Tạo dữ liệu chuẩn và điểm phục hồi B0

### 5.1. Bộ dữ liệu tối thiểu

Trong nguồn lab V0, chuẩn bị:

| Dữ liệu | Kiểm tra sau khôi phục |
| --- | --- |
| Một realm thử | Tên, thiết lập đăng nhập và vòng đời phiên |
| Public client OIDC | Authorization Code + PKCE, redirect và scope |
| Client/API thử | Audience và quyền được thực thi |
| Confidential client/service account | Credential thử và quyền tối thiểu |
| User thường | Đăng nhập, thuộc tính và group đúng |
| User có role nghiệp vụ thử | Tác vụ được phép và tác vụ phải từ chối |
| User bị Disabled trước backup | Không tạo phiên mới |
| User có MFA | Đăng nhập bằng yếu tố đã đăng ký |
| IdP/SAML thử nếu có | Mapping, trust và phiên theo cơ chế tích hợp |

Lưu baseline bằng giao diện hoặc Admin REST API được phép. Ưu tiên định danh ổn định của đối tượng, cấu hình đã duyệt và kết quả giao dịch; không chỉ ghi tổng số user/client.

Đồng thời tạo user `revoked-after-backup`, hiện đang Enabled. User này phục vụ ca thử RPO và việc áp dụng lại thay đổi an ninh.

### 5.2. Đóng băng ghi cho lab

Đối với lần diễn tập đơn giản:

1. Hoàn tất giao dịch thử đang chạy.
2. Dừng mọi node Keycloak nguồn lab và các công cụ quản trị có thể ghi dữ liệu.
3. Ghi thời điểm điểm phục hồi và danh sách hiện vật V0 đi kèm.
4. Thực hiện backup database.

PostgreSQL `pg_dump` có thể tạo snapshot nhất quán của một database đang được sử dụng; dừng ghi trong lab giúp dễ đồng bộ database với bộ cấu hình và xác định baseline. Chính sách backup production có thể dùng phương thức khác, như physical backup và WAL/PITR; phải kiểm thử đúng phương thức mà tổ chức sẽ dùng khi có sự cố.

### 5.3. Ví dụ pg_dump

Chuẩn bị connection service `kc_lab_source` và cơ chế cấp credential an toàn của PostgreSQL. Không đặt password trực tiếp vào command line hoặc chuỗi được chia sẻ.

Ví dụ PowerShell:

```powershell
$archivePath = 'D:\restore-drill\B0-keycloak.dump'
pg_dump --dbname='service=kc_lab_source' --format=custom --file=$archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Tạo backup B0 thất bại.'
}
Get-FileHash -LiteralPath $archivePath -Algorithm SHA256
```

Thư mục đích phải được chuẩn bị và có quyền phù hợp trước đó. Lưu checksum, thời điểm, phiên bản công cụ, phiên bản database và exit code vào manifest của bộ backup. Checksum giúp phát hiện thay đổi hiện vật; nó không tự chứng minh nội dung có thể phục hồi hoặc nguồn backup đáng tin cậy.

`pg_dump` chỉ sao lưu một database; global object như role/tablespace và file cài extension cần có kế hoạch riêng. Dùng công cụ tương thích với database nguồn, chẳng hạn cùng major version trong lab. Tham khảo [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) và [connection service file](https://www.postgresql.org/docs/current/libpq-pgservice.html).

### 5.4. Tạo thay đổi sau backup

Khởi động lại nguồn lab V0, vô hiệu hóa `revoked-after-backup` và ghi sự kiện thay đổi vào danh sách delta an ninh. Có thể bổ sung một lần thu hồi quyền hoặc đổi secret của một client chỉ dùng cho lab.

Mục đích là có dữ liệu phân biệt:

```text
Tại B0: revoked-after-backup còn Enabled
Sau B0: tài khoản đã bị Disabled
```

Không sửa B0 để che khác biệt này. Ta cần quan sát chính xác hệ quả của việc quay về một điểm cũ.

## 6. Khôi phục B0 vào database R

### 6.1. Chuẩn bị đích rỗng

Yêu cầu người vận hành database chuẩn bị `kc_rehearsal_restore` rỗng trên hệ thống thử, cùng role sở hữu phù hợp. Connection service `kc_rehearsal_restore` phải trỏ đúng database đó.

Trước khi restore, xác minh cả tên database, địa chỉ server và user đang kết nối. Chứng thư/TLS hoặc cơ chế xác thực server phải phù hợp; chỉ tên service trong file không đủ chứng minh không trỏ nhầm môi trường.

Ví dụ truy vấn đọc:

```powershell
$targetService = 'kc_rehearsal_restore'
psql --dbname="service=$targetService" --no-psqlrc --command="SELECT current_database(), inet_server_addr(), current_user;"
if ($LASTEXITCODE -ne 0) {
    throw 'Không xác minh được database đích.'
}
```

Đối chiếu kết quả với đích đã được duyệt trước khi thực hiện lệnh ghi. Xác nhận database không có dữ liệu cần giữ và mọi Keycloak đích đang dừng.

### 6.2. Đọc danh mục và restore

```powershell
$archivePath = 'D:\restore-drill\B0-keycloak.dump'
pg_restore --list $archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Không đọc được archive B0.'
}

pg_restore --dbname='service=kc_rehearsal_restore' --no-owner --no-acl --role=keycloak_rehearsal --exit-on-error --single-transaction $archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Khôi phục B0 thất bại; chưa được khởi động Keycloak.'
}
```

Trong ví dụ, `keycloak_rehearsal` là role đã tạo riêng cho môi trường thử; tài khoản chạy restore phải được phép chuyển sang role đó. Các tùy chọn `--no-owner` và `--no-acl` nhằm không mang nguyên owner/quyền database của nguồn sang lab; chúng không loại bỏ role và quyền nghiệp vụ nằm trong dữ liệu Keycloak.

Lệnh không dùng `--clean` hoặc `--create` vì đích đã được chuẩn bị riêng. Nếu restore báo lỗi, tìm nguyên nhân; không bỏ `--exit-on-error` để biến ca thử thành thành công hình thức.

`--single-transaction` phù hợp minh họa và giúp tránh để lại một phần restore đã commit khi có lỗi. Với database lớn, lựa chọn transaction, tài nguyên và restore song song cần được thiết kế theo tài liệu database; không ghép tùy ý `--jobs` với tùy chọn không tương thích. Xem [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html).

Đọc được danh mục archive chỉ là một phép kiểm tra sơ bộ. Restore hoàn chỉnh và giao dịch Keycloak sau đó mới cung cấp bằng chứng phục hồi.

## 7. Khởi động V0 và xác minh trạng thái B0

Dùng đúng image/bộ cài V0 cùng cấu hình tương ứng đã phục hồi. Chỉ thay những giá trị đã ghi trong danh sách cô lập.

Ví dụ cấu hình runtime về mặt ý nghĩa:

```text
KC_DB=postgres
KC_DB_URL=jdbc:postgresql://db-rehearsal.lab.example:5432/kc_rehearsal_restore
KC_DB_USERNAME=keycloak_rehearsal
KC_HOSTNAME=https://sso-rehearsal.lab.example
```

Cấp password database qua cơ chế secret của môi trường. Nếu dùng optimized image, các tùy chọn build, provider và health/metrics cần được dựng đúng trước khi start. Không lấy một image khác rồi kỳ vọng các biến runtime bù lại mọi khác biệt build.

Trên bản phân phối đã chuẩn bị đúng, lệnh khởi động có thể là:

```text
bin/kc.sh start --optimized
```

Trên Windows dùng entry point `kc.bat` tương ứng; trong container dùng entry point của image. Cách chạy thực tế phải khớp hiện vật mà bạn sẽ triển khai, không trộn cấu hình `start-dev` vào một diễn tập production.

### 7.1. Cổng xác minh ban đầu

Kiểm tra theo thứ tự:

1. Log boot không có lỗi schema, provider, khóa, trust hoặc kết nối database.
2. Health/startup/readiness theo cấu hình vận hành đạt.
3. Discovery trả issuer và endpoint đúng hostname thử.
4. Admin Console truy cập được bằng tài khoản quản trị lab được phép.
5. Realm/client/user/group/role trọng yếu khớp baseline tại B0.
6. Giao dịch đăng nhập và API thực tế đạt.

Không sửa bảng nội bộ Keycloak bằng SQL để làm server boot qua. Một lỗi schema hoặc migration phải được xử lý theo quy trình hỗ trợ của phiên bản và database.

### 7.2. Ma trận chức năng và an ninh

| Mã | Ca thử trên bản phục hồi V0 | Kỳ vọng |
| --- | --- | --- |
| R01 | Đăng nhập OIDC Code + PKCE | Đúng user, đúng issuer/audience theo cấu hình thử |
| R02 | Redirect URI ngoài danh sách | Bị từ chối |
| R03 | User MFA đăng nhập mới | Hoàn tất yếu tố theo chính sách |
| R04 | User bị Disabled trước B0 | Không tạo phiên mới |
| R05 | User thường gọi tác vụ đặc quyền thử | Bị từ chối |
| R06 | User có quyền gọi đúng tác vụ | Thành công trong phạm vi được phép |
| R07 | User tenant A truy cập đối tượng tenant B | Bị từ chối, không rò dữ liệu |
| R08 | Service account thử | Lấy token và có đúng quyền tối thiểu |
| R09 | Logout rồi refresh phiên bị kết thúc | Theo đúng hợp đồng phiên đã chốt |
| R10 | IdP/SAML/LDAP thử thuộc phạm vi | Mapping, trust và trạng thái user đúng |

Nếu một tích hợp không tồn tại trong triển khai, đánh dấu không áp dụng và nêu lý do. Nếu có tích hợp nhưng lab chưa dựng được phụ thuộc, đánh dấu chưa kiểm chứng; không tự chuyển thành PASS.

### 7.3. Phiên và khóa sau restore

Không giả định mọi phiên đều được giữ, hoặc mọi phiên đều mất. Kết quả phụ thuộc dữ liệu đã backup, phiên bản và cấu hình lưu phiên, cache cùng phụ thuộc bên ngoài.

Đối với loại phiên cần duy trì, dùng hiện vật thử được quản lý an toàn và kiểm tra khả năng refresh hoặc tái xác thực theo chính sách. Với loại phiên chấp nhận mất sau khôi phục, xác minh người dùng có thể đăng nhập lại và không bị nhận nhầm quyền.

Kiểm tra khóa ký, client secret, credential MFA và vault/keystore bằng giao dịch tương ứng. Thấy cùng số lượng bản ghi không chứng minh một credential có thể được sử dụng hoặc giải mã đúng.

## 8. Ca quan trọng: restore có thể phục hồi trạng thái an ninh đã cũ

Trên bản R phục hồi từ B0, kiểm tra `revoked-after-backup`. Nó có thể trở lại Enabled vì tại điểm B0 tài khoản chưa bị vô hiệu hóa.

Đây không nhất thiết là lỗi restore. Nó chứng minh backup đang đưa hệ thống về đúng điểm thời gian cũ, đồng thời cho thấy hệ thống chưa đủ điều kiện mở phục vụ theo trạng thái an ninh hiện tại.

Tách hai kết quả:

```text
Khôi phục trạng thái B0:           Có thể PASS
Đủ điều kiện phục vụ hiện tại:     Chưa PASS nếu chưa áp dụng lại thu hồi
```

Thực hiện:

1. Đối chiếu nhật ký thay đổi sau điểm backup.
2. Áp dụng lại thao tác Disabled cho user thử.
3. Áp dụng lại các thu hồi quyền, thay đổi credential hoặc khóa thử nằm trong phạm vi đã mô phỏng.
4. Kiểm tra tài khoản/credential cũ không còn tạo phiên hoặc token mới trái mục tiêu.
5. Ghi thời điểm và bằng chứng delta đã được tái áp dụng.

Trong một sự cố thật, các thay đổi này có thể gồm khóa tài khoản bị xâm nhập, gỡ role, thu hồi secret hoặc loại khóa đã lộ. Không mở phục vụ chỉ vì server đã boot, trong khi backup làm sống lại một đường truy cập đã bị chặn.

Không coi việc áp dụng delta là đã tự thu hồi mọi JWT đã phát hành. Nếu yêu cầu bao gồm token cũ, phải kiểm chứng cơ chế thu hồi ở các điểm thực thi tương ứng.

## 9. Tạo B1 và chuẩn bị nâng cấp

Sau khi R đã được xác minh và áp dụng delta an ninh:

1. Dừng toàn bộ node V0 của nhánh R.
2. Tạo backup B1 của database R bằng phương thức đã kiểm chứng.
3. Lưu bộ image/cấu hình/provider V0 tương ứng với B1.
4. Khôi phục B1 vào database U rỗng, không dùng trực tiếp database R.
5. Xác nhận V0 không còn tiến trình hoặc cơ chế tự khởi động trỏ vào U.
6. Chuẩn bị image/cấu hình V1 đã ghim phiên bản và provider/theme tương thích.

B1 là mốc trước nâng cấp cho các pha tiếp theo. Manifest phải phân biệt B0 và B1; không chỉ dùng một file tên `backup.dump` bị ghi đè qua nhiều lần.

### 9.1. Chọn recreate hay rolling

Lab cơ bản dùng chiến lược recreate: các node phiên bản cũ của nhánh cần nâng cấp được dừng trước khi khởi động phiên bản mới. Điều này tránh tự suy ra rằng mọi cặp V0/V1 có thể chạy đồng thời.

Nếu mục tiêu production có rolling update, phải có diễn tập riêng theo chính cặp phiên bản, feature, cấu hình và provider đó. Những bản Keycloak hỗ trợ công cụ `update-compatibility` có thể dùng nó theo hướng dẫn release để đánh giá khả năng rolling.

Dạng lệnh được tài liệu công bố:

```text
bin/kc.sh update-compatibility metadata --file=/rehearsal/old-metadata.json
bin/kc.sh update-compatibility check --file=/rehearsal/old-metadata.json
```

Lệnh đầu dùng V0 cùng cấu hình cũ; lệnh sau dùng V1 cùng cấu hình mới. Chạy trong hiện vật/môi trường thử riêng và đưa đủ tùy chọn cấu hình; không chạy tùy tiện trên bộ cài đang phục vụ vì một số lệnh có thể ảnh hưởng optimized build.

Không tự phân tích cấu trúc metadata thay cho kết quả công cụ và migration note. Công cụ không có ở mọi phiên bản và một kết quả compatibility không thay thế kiểm thử hành vi. Tham khảo [update compatibility của Keycloak](https://www.keycloak.org/server/update-compatibility).

## 10. Khởi động V1 trên U và theo dõi migration

Bắt đầu với một node V1 theo kế hoạch migration đã đọc cho release. Theo dõi log và trạng thái database theo công cụ vận hành được hỗ trợ. Chờ migration hoàn tất và node sẵn sàng trước khi mở thêm node thử hoặc bắt đầu giao dịch kiểm chứng.

Không khởi động V0 lên U sau khi V1 đã thay đổi schema để “thử xem có chạy không”. Khi có lỗi:

- Dừng việc mở thêm lưu lượng hoặc node.
- Ghi log, thời điểm, cấu hình và hiện vật chính xác.
- Xác định migration đã thay đổi database tới đâu bằng quy trình được hỗ trợ.
- Chọn dựng lại U từ B1 để thử lại hoặc chuyển sang diễn tập rollback, không vá tay bảng nội bộ.

Nếu release yêu cầu migration SQL thủ công hoặc có giới hạn với dữ liệu lớn, làm theo hướng dẫn đúng release. Không sao chép một flag migration từ phiên bản khác và coi đó là tùy chọn ổn định cho mọi bản Keycloak.

## 11. So sánh hành vi trước và sau nâng cấp

Chạy lại cùng ma trận R01–R10 trên V1 với cùng danh tính thử, client thử và dữ liệu đối tượng. Điều chỉnh kỳ vọng chỉ khi migration note nêu thay đổi hành vi đã được đánh giá và phê duyệt trong phạm vi lab.

Bổ sung các kiểm tra:

| Nhóm | Điều cần so sánh |
| --- | --- |
| Authentication flow | MFA, required action, điều kiện xác thực và nhánh lỗi |
| Authorization | Quyền hiệu lực qua role/group/composite và chính sách đối tượng |
| Protocol | Claim, audience, issuer, redirect, discovery, refresh và logout |
| Identity broker | Link user có sẵn, user ngoài mới, mapping và chống ghép nhầm |
| Federation | Tìm user, đăng nhập, trạng thái vô hiệu hóa và đồng bộ trong phạm vi thử |
| Credential/khóa | Secret client, khóa ký, JWKS và trust ở bên nhận |
| Giao diện | Login/theme, Account Console và Admin Console theo tác vụ thực tế |
| Quan sát | Log, event listener, metrics, health và cảnh báo cần dùng |
| Cụm | Khởi động node, đổi node, drain và tình trạng cache theo topology thử |
| Hiệu năng | Độ trễ, lỗi, DB connection và tài nguyên với tải đại diện |

Đối với custom provider và theme, “không lỗi boot” chỉ là một cổng. Phải đi qua đúng execution/mapper/trang giao diện đó để biết nó còn hoạt động.

Một claim mới hoặc cách chuẩn hóa thuộc tính thay đổi có thể làm ứng dụng downstream xử lý khác. Kiểm tra qua ứng dụng/API thật của lab; không chỉ so sánh payload bằng mắt rồi bỏ qua điểm thực thi.

### 11.1. Kiểm tra phiên qua restart/nâng cấp

Nếu duy trì phiên là yêu cầu, lập ca riêng:

1. Tạo phiên thử ở V0 trước điểm backup tương ứng.
2. Ghi loại phiên và kỳ vọng theo tài liệu V0/V1.
3. Thực hiện diễn tập với dữ liệu phiên phù hợp.
4. Kiểm tra refresh hoặc tương tác sau nâng cấp.
5. Kiểm tra logout/thu hồi tiếp tục hoạt động.

Nếu cấu hình hoặc đường nâng cấp không giữ loại phiên đó, yêu cầu người dùng đăng nhập lại có thể là hành vi dự kiến. Kết luận phải gắn với hợp đồng được chấp nhận, không tự gọi mọi lần tái đăng nhập là lỗi hoặc mọi phiên còn dùng được là thành công an ninh.

### 11.2. So sánh tải có ý nghĩa

Dùng cùng bộ giao dịch, mức song song và thời gian làm nóng cho V0/V1. Ghi tài nguyên môi trường thử và chênh lệch so với production.

Một lần đăng nhập bằng tay không chứng minh hệ thống đáp ứng được tải production. Ngược lại, không cần tuyên bố benchmark quy mô lớn nếu mục tiêu của buổi thực hành chỉ là restore và kiểm tra tương thích chức năng. Ghi rõ phần hiệu năng nào đã được kiểm chứng.

## 12. Diễn tập quay lui bằng database RB

Sau khi kiểm tra V1, tạo một dấu mốc chỉ có sau nâng cấp, chẳng hạn một user thử `created-after-upgrade`. Ghi thời điểm; không sử dụng tài khoản này cho nghiệp vụ thật.

Sau đó diễn tập:

1. Dừng mọi node V1 đang dùng U và ngăn tự khởi động lại.
2. Chuẩn bị database RB rỗng trên hạ tầng thử.
3. Khôi phục B1 vào RB bằng quy trình đã kiểm chứng.
4. Khôi phục image/bộ cài, cấu hình, provider và secret tương ứng V0/B1.
5. Đổi cấu hình nhánh rollback để trỏ đúng RB, không phải U đã migration.
6. Khởi động V0 và chờ các cổng vận hành đạt.
7. Chạy lại ma trận chức năng/an ninh trọng yếu.

Điều kiện đạt:

- V0 hoạt động trên dữ liệu trước nâng cấp phù hợp.
- Những thay đổi an ninh đã nằm trong B1 vẫn còn hiệu lực.
- `created-after-upgrade` không xuất hiện vì nó được tạo sau điểm phục hồi B1.
- Có thời gian đo cho cả restore, cấu hình, boot và xác minh.
- Không có tiến trình V1 vô tình kết nối rồi migration lại RB.

Việc user tạo sau B1 bị mất là hệ quả điểm phục hồi, không phải lỗi ngẫu nhiên của restore. Khi lập kế hoạch production, phải xác định xử lý thay đổi phát sinh sau cutover và các thu hồi an ninh mới. Không tự hứa rằng rollback giữ nguyên mọi thay đổi của hệ thống mới.

Giữ U ở trạng thái cô lập nếu cần phân tích nguyên nhân. Không dùng một database đã bị nhiều phiên bản thử ghi chồng làm bằng chứng rằng phương án rollback có thể tái hiện.

## 13. Đo RPO, RTO và thời gian nâng cấp

Các mốc cần phân biệt:

```text
T_point     = điểm dữ liệu mà backup phục hồi được
T_incident  = thời điểm giả định sự cố hoặc bắt đầu yêu cầu khôi phục
T_start     = thời điểm bắt đầu thao tác khôi phục
T_ready     = thời điểm chức năng và chính sách cần thiết đạt điều kiện phục vụ
```

Có thể dùng:

```text
RPO quan sát = T_incident - T_point
RTO quan sát = T_ready - T_incident
Thời gian thao tác = T_ready - T_start
```

Không lấy thời điểm file dump ghi xong làm điểm phục hồi một cách máy móc. Với snapshot/dump hoặc PITR, ý nghĩa điểm dữ liệu cần được xác định theo phương thức backup thực tế.

RTO bao gồm lấy hiện vật, giải mã, restore, cấu hình phụ thuộc, migration nếu có, boot và xác minh cần thiết. Chỉ báo thời gian chạy `pg_restore` sẽ bỏ qua phần đáng kể của quy trình.

Khi so sánh với mục tiêu, ghi kích thước dữ liệu, băng thông lấy backup, I/O, số node và mức tải. Một database lab nhỏ không đủ để cam kết thời gian cho database production lớn.

## 14. Bằng chứng và tiêu chí chấp nhận

Mẫu manifest báo cáo:

```yaml
drillId: KC-RESTORE-UPGRADE-LAB
sourceVersion: <V0-thuc-te>
targetVersion: <V1-thuc-te>
sourceArtifactDigest: <digest-da-ghim>
targetArtifactDigest: <digest-da-ghim>
backupB0: <dinh-danh-bo-backup>
backupB1: <dinh-danh-truoc-nang-cap>
backupIntegrity: PASS
restoreV0: PASS
securityDeltaReapplied: PASS
upgradeV1: PASS
rollbackV0FromB1: PASS
productionPublished: false
```

Các giá trị là mẫu minh họa, chỉ điền PASS sau khi có bằng chứng. Không đặt password, private key, OTP seed hoặc token vào manifest.

Ma trận quyết định:

| Kết quả | Kết luận được phép |
| --- | --- |
| Archive đọc được nhưng chưa restore | Mới xác minh sơ bộ hiện vật |
| Restore thành công, chưa chạy giao dịch | Database dựng lại được, chưa chứng minh phục vụ |
| V0 hoạt động nhưng delta thu hồi chưa áp dụng | Đã phục hồi điểm cũ, chưa sẵn sàng theo trạng thái an ninh hiện tại |
| V1 boot nhưng ca nghiệp vụ/an ninh thất bại | Chưa đạt kiểm thử nâng cấp |
| V1 đạt, rollback chưa chạy | Nâng cấp có bằng chứng, phương án quay lui chưa được chứng minh |
| Restore, nâng cấp và rollback đều đạt trong phạm vi đã chốt | Đủ bằng chứng diễn tập cho phạm vi đó, cần đối chiếu điều kiện production trước triển khai |

Bộ bàn giao nên chứa log đã loại dữ liệu nhạy cảm, thời gian đo, checklist tích hợp, cấu hình thay đổi, digest/checksum và các giới hạn chưa kiểm chứng. Không cần lưu toàn bộ payload token hoặc dump dữ liệu user trong báo cáo kiểm thử.

## 15. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| Restore thiếu owner/role/extension | Phạm vi backup database, global object và thành phần ngoài archive |
| Boot lỗi giải mã/credential/keystore | Secret hoặc khóa ngoài database chưa được phục hồi đúng |
| Issuer sai, client từ chối token | Hostname/proxy và kỳ vọng client thử chưa đồng bộ |
| Login được nhưng quyền sai | Role/group/composite, mapper, default role và dữ liệu điểm phục hồi |
| IdP/LDAP không hoạt động | Cô lập egress có chủ ý hay thiếu phụ thuộc thử? |
| Provider/theme lỗi chỉ khi dùng | Tương thích artifact và đường chức năng chưa đi qua |
| Database bị migration lại ngoài ý muốn | Node/Operator/service tự restart hoặc connection string còn trỏ nhầm |
| V0 không chạy sau V1 | Đã dùng nhầm database U thay vì restore lại B1 |
| Tài khoản đã thu hồi lại dùng được | Backup cũ đã phục hồi trạng thái trước thay đổi; cần delta an ninh |
| Diễn tập nhanh nhưng production dự kiến chậm | Khác kích thước dữ liệu, I/O, mạng hoặc tải |

Khi một pha thất bại, ghi kết quả đó và quay về điểm đã xác định. Không xóa log, bỏ qua lỗi restore hay chỉnh dữ liệu nội bộ chỉ để có một bảng PASS.

## 16. Kết thúc diễn tập

Sau khi đã thu đủ bằng chứng, dừng các instance thử, thu hồi credential diễn tập và xử lý database/backup theo thời hạn lưu trữ được phép. Nếu cần giữ dữ liệu để điều tra lỗi nâng cấp, tiếp tục bảo vệ nó như dữ liệu có secret và thông tin danh tính.

Khôi phục mọi cấu hình tạm trên nguồn lab, xác nhận các thay đổi an ninh sau B0 vẫn đúng và cập nhật runbook bằng những bước đã thực sự kiểm chứng. Kết quả diễn tập cần nêu rõ cặp V0/V1, bộ backup, topology và phạm vi test; nó không tự động là phê duyệt triển khai production.
