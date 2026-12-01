# Không công khai realm export có dữ liệu nhạy cảm

Realm export là một bản chụp cấu hình và có thể chứa dữ liệu danh tính, thông tin xác thực hoặc cấu hình kết nối của Keycloak. Một file JSON thuận tiện cho di chuyển môi trường cũng có thể trở thành đường làm lộ bí mật nếu được đưa vào repository công khai, artifact có quyền đọc rộng hoặc bài viết hướng dẫn.

Trong chương **Khóa và bí mật**, bài này giải thích cách đánh giá một bản export trước khi chia sẻ, phân biệt các kiểu export và xây dựng quy trình xử lý phù hợp. Phạm vi là nền tảng quản lý danh tính tập trung Keycloak nói chung, từ client, người dùng và realm đến LDAP, SMTP, liên kết nhà cung cấp danh tính và khóa ký; không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao bản export phải được phân loại và bảo vệ ngay từ lúc tạo.
- Phân biệt export CLI với partial export qua Admin Console.
- Nhận biết secret, credential người dùng, dữ liệu cá nhân và thông tin kiến trúc trong JSON.
- Tạo mẫu cấu hình có thể chia sẻ bằng dữ liệu giả và danh sách trường được phép.
- Tổ chức lưu trữ, kiểm tra và trao đổi bản export có kiểm soát.
- Xử lý sự cố lộ export theo đúng loại dữ liệu bị lộ.

Nguyên tắc làm việc là xem bản export thô như dữ liệu nhạy cảm cho đến khi đã xác định nguồn, phạm vi và nội dung của nó. Tên file `realm-export.json`, việc không có trường `password` ở cấp đầu tiên hoặc kết quả quét không phát hiện secret đều chưa đủ để kết luận có thể công khai.

## 2. Một bản export có thể mang theo những gì?

Tùy phiên bản, phương thức export, tùy chọn xuất người dùng và provider đang cấu hình, dữ liệu có thể khác nhau. Không có một danh sách đường dẫn JSON ngắn áp dụng an toàn cho mọi realm.

| Nhóm dữ liệu | Ví dụ cần kiểm tra | Tác động khi bị lộ |
|---|---|---|
| Secret của client | Client secret của confidential client, cấu hình xác thực client | Có thể bị dùng để xác thực client hoặc gọi các luồng mà client được cấp quyền |
| Credential kết nối | Mật khẩu SMTP, LDAP bind credential, secret của identity provider | Có thể ảnh hưởng hệ thống bên ngoài Keycloak |
| Credential người dùng | Dữ liệu credential cục bộ, hash mật khẩu, dữ liệu bí mật của OTP nếu được export | Tạo khả năng tấn công ngoại tuyến hoặc lộ yếu tố xác thực tùy loại credential |
| Vật liệu khóa và cấu hình provider | Khóa riêng được cấu hình trực tiếp, thông tin mở kho hoặc tham số provider nếu có trong kết quả | Có thể ảnh hưởng khả năng ký hoặc sử dụng khóa |
| Dữ liệu cá nhân | Username, email, họ tên, số điện thoại, thuộc tính mở rộng, liên kết danh tính | Nhận diện người dùng, liên hệ hoặc suy ra quan hệ tài khoản |
| Quan hệ phân quyền | Role mapping, group, service account, authorization policy | Tiết lộ tài khoản đặc quyền và cấu trúc phân quyền |
| Kiến trúc nội bộ | URL LDAP/SMTP, redirect URI, domain nội bộ, issuer liên kết | Hỗ trợ trinh sát hệ thống hoặc tiết lộ tổ chức nội bộ |
| Dữ liệu do extension thêm | Cấu hình tùy chỉnh và thuộc tính có tên không gợi ý secret | Có thể lọt qua bộ lọc chỉ tìm tên trường phổ biến |

Không khẳng định mọi bản export đều chứa mọi mục trong bảng. Ví dụ, một provider dùng khóa ở hệ thống bên ngoài có thể chỉ xuất cấu hình tham chiếu; private key do bên ngoài giữ không tự xuất hiện chỉ vì realm sử dụng provider đó. Ngược lại, một khóa riêng từng được nhập trực tiếp vào cấu hình cần được kiểm tra đặc biệt khi dữ liệu component được xuất.

Một public client không có client secret cũng không làm toàn bộ realm trở thành dữ liệu công khai. Realm vẫn có thể có confidential client khác, tài khoản người dùng và các kết nối nhạy cảm.

## 3. Export CLI và partial export có đặc tính khác nhau

Keycloak có các đường export phục vụ mục đích khác nhau. CLI hỗ trợ xuất realm và người dùng theo các chiến lược; `--users skip` chỉ bỏ phần người dùng. Partial export qua Admin Console không xuất người dùng và che các giá trị nhạy cảm như mật khẩu hoặc client secret bằng dấu `*`. [Keycloak — Importing and exporting realms](https://www.keycloak.org/server/importExport).

| Phương thức | Điểm cần nhớ khi đánh giá nội dung |
|---|---|
| CLI export có người dùng | Cần kiểm tra cả cấu hình realm và những file chứa người dùng/credential |
| CLI export với `--users skip` | Vẫn có cấu hình realm, client và provider cần đánh giá |
| Admin Console partial export | Có cơ chế che secret chuẩn; vẫn cần rà soát dữ liệu và cấu hình còn lại |
| Công cụ tự viết dùng Admin API | Phụ thuộc endpoint, quyền tài khoản và logic ghép dữ liệu của công cụ |
| File đã qua script biến đổi | Phụ thuộc phạm vi và độ đúng của phép biến đổi; cần xem cả dữ liệu mới được thêm |

### Bỏ người dùng chưa loại hết bí mật

Một nhóm chỉ cần cấu hình client nên chọn không export người dùng. Đây là cách giảm dữ liệu đầu vào hữu ích, nhưng client secret, identity provider config, SMTP hoặc LDAP vẫn có thể thuộc phần cấu hình realm.

Tương tự, chỉ chọn đúng một realm giúp tránh vô tình xuất thêm realm khác, nhưng không thay thế việc kiểm tra nội dung của realm đã chọn.

### Che bằng dấu sao không phải dữ liệu có thể khôi phục

Một giá trị `**********` trong partial export là dấu hiệu giá trị gốc đã bị che, không phải bản mã có thể giải ngược thành secret. Không nhập một file đã che rồi mặc định mọi tích hợp sẽ có lại credential ban đầu.

Partial export phù hợp để xem hoặc trao đổi một phần cấu hình theo phạm vi chức năng. Nó không cung cấp cùng dữ liệu như export đầy đủ. Khi phục hồi, cần biết secret nào phải được cấp lại từ nguồn có thẩm quyền.

### Export không thay thế toàn bộ kế hoạch sao lưu

Export realm có giới hạn về tính nhất quán và phạm vi dữ liệu; chẳng hạn không bao gồm persisted sessions hay các nhóm dữ liệu vận hành nhất định. Tài liệu Keycloak khuyến nghị dừng các node trước khi export để tránh thay đổi đồng thời làm dữ liệu không nhất quán. Kế hoạch backup/restore cần được thiết kế riêng cho kiến trúc đang chạy. [Keycloak — Import/export limitations](https://www.keycloak.org/server/importExport).

## 4. Credential người dùng cần được xem là nhạy cảm

Trong biểu diễn dữ liệu Keycloak, một người dùng có thể có danh sách `credentials`; biểu diễn credential có các trường như `secretData` và `credentialData`. Ý nghĩa phụ thuộc loại credential, không thể đánh giá chỉ từ tên chung `value`. [Keycloak Admin REST API — CredentialRepresentation](https://www.keycloak.org/docs-api/latest/rest-api/index.html#CredentialRepresentation).

Ví dụ sơ đồ sau chỉ minh họa cấu trúc, không chứa credential thật:

```json
{
  "username": "synthetic-learner-01",
  "credentials": [
    {
      "type": "password",
      "secretData": "<du-lieu-bi-mat-cua-credential>",
      "credentialData": "<tham-so-cua-loai-credential>"
    }
  ]
}
```

### Hash mật khẩu không có nghĩa được phép công khai

Hash không phải mật khẩu văn bản rõ và thường không được dùng như mật khẩu để đăng nhập. Tuy nhiên, bên có hash cùng tham số liên quan có thể thực hiện các phép đoán mật khẩu ngoại tuyến. Salt và thuật toán có chi phí cao giúp giảm hiệu quả tấn công, không biến hash thành dữ liệu không nhạy cảm. [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

Giới hạn thử đăng nhập ở Keycloak không kiểm soát được tốc độ thử của bên đã sao chép dữ liệu để tính toán ngoại tuyến. Vì vậy quyết định xử lý lộ hash phải dựa trên loại dữ liệu, thuật toán, chi phí, thời điểm và phạm vi tài khoản ảnh hưởng.

### OTP và WebAuthn không có cùng loại bí mật

Với OTP dựa trên shared secret, lộ seed có thể ảnh hưởng khả năng tạo mã. Với WebAuthn, khóa riêng của authenticator không được suy ra là nằm trong realm export chỉ vì có credential WebAuthn trong hệ thống. Cần phân tích đúng loại dữ liệu bị lộ, tránh áp dụng một kết luận cho tất cả credential.

Ngoài credential, việc bỏ tên nhưng giữ nguyên email, định danh liên kết hoặc tập thuộc tính riêng biệt có thể vẫn giúp nhận diện một người. Thay một vài trường bằng mã giả chưa chứng minh bộ dữ liệu đã ẩn danh đủ để công khai.

## 5. Vì sao xử lý bằng tìm và xóa vài trường thường không đủ?

Các script đơn giản thường chỉ xóa `users` và `clients[].secret`. Cách đó có thể bỏ sót:

- Secret nằm sâu trong `config` của identity provider hoặc component.
- Giá trị chứa trong một chuỗi JSON lồng bên trong JSON ngoài.
- Trường cũ, trường mới hoặc kiểu biểu diễn do phiên bản khác sinh ra.
- Thuộc tính do tổ chức tự đặt, như một tên không chứa từ `secret` hay `password`.
- File người dùng tách riêng và file export còn nằm ở thư mục khác.
- Dữ liệu cá nhân và thông tin kiến trúc không khớp mẫu secret.

Thay tất cả chuỗi dài cũng không phải cách làm sạch đáng tin cậy. Secret có thể ngắn, còn public key, ID hoặc chuỗi cấu hình không bí mật có thể dài. Hơn nữa, thay nhầm dữ liệu có thể làm mẫu không còn thể hiện được lỗi hoặc hành vi cần chia sẻ.

Điều cần xác định là **dữ liệu nào được phép xuất hiện ở bản chia sẻ**, sau đó kiểm tra bản chia sẻ có đúng phạm vi đó hay không.

## 6. Ba loại artifact nên có cách xử lý riêng

| Artifact | Mục đích | Cách quản lý phù hợp |
|---|---|---|
| Bản export thô | Di chuyển hoặc phục hồi có kiểm soát | Mã hóa, hạn chế truy cập, retention và audit rõ ràng |
| Bản chẩn đoán đã giảm dữ liệu | Giúp người có thẩm quyền phân tích một vấn đề cụ thể | Chỉ giữ phần cần thiết, rà soát nội dung, chia sẻ qua kênh được bảo vệ |
| Mẫu cấu hình công khai | Hướng dẫn, tái hiện bằng dữ liệu giả, ví dụ trong repository | Tạo có chủ đích bằng danh sách trường được phép và dữ liệu tổng hợp |

Một bản được chia sẻ nội bộ không nhất thiết được phép đưa lên repository public. Cũng không mặc định mọi người có quyền đọc source code đều có quyền tải bản export production.

Phân loại nên gắn với artifact và vị trí lưu. Nếu chỉ ghi nhãn “confidential” trong tên file nhưng đặt file ở một bucket public, ranh giới truy cập thực tế vẫn bị phá vỡ.

## 7. Quy trình xuất và giữ bản thô có kiểm soát

### 7.1. Giảm dữ liệu trước khi xuất

Xác định mục đích trước: cần di chuyển cả người dùng, chỉ cần cấu hình một client hay cần mô tả một authentication flow? Nếu có thể lấy đúng một cấu hình cần thiết qua công cụ quản trị có thẩm quyền, không tạo bản dump lớn chỉ để lấy một phần nhỏ.

Với CLI export, dùng phạm vi realm và chiến lược người dùng phù hợp. Ví dụ minh họa trong môi trường được quản trị:

```bash
# Thư mục đích phải được tạo và cấp quyền phù hợp trước.
# Dừng hoặc điều phối các node theo kế hoạch export đã kiểm chứng.
umask 077
bin/kc.sh export \
  --realm learning \
  --dir /secure/keycloak-export/raw \
  --users skip
```

Lệnh trên chỉ giảm phần người dùng. Đầu ra vẫn phải được xử lý như dữ liệu nhạy cảm. Các cấu hình kết nối database cho tiến trình export cần được cấp bằng nguồn được quản trị; không thêm mật khẩu thật vào dòng lệnh hoặc log.

`umask` trong ví dụ là cơ chế của shell Unix. Trên Windows, dùng ACL phù hợp cho thư mục đích và tài khoản thực hiện export. Quyền của thư mục đã tồn tại cũng phải được kiểm tra; thay umask không sửa ngược mọi quyền cũ.

### 7.2. Tạo file ngay tại nơi được bảo vệ

Nên chọn thư mục ngoài workspace thường được commit, ngoài web root và ngoài vùng artifact tự động tải lên. Trong container, xác nhận volume đích, quyền đọc/ghi và việc dữ liệu có còn tồn tại sau khi container dừng hay không.

Tránh tạo bản thô trong thư mục public rồi dự định chuyển đi sau. Khoảng thời gian tồn tại tạm cũng đủ để hệ thống đồng bộ hoặc thu thập artifact tạo thêm bản sao.

### 7.3. Bảo vệ cả lưu trữ và đường truyền

Nếu lưu dài hơn nhu cầu xử lý ngắn hạn, dùng lưu trữ có mã hóa và quản lý quyền truy cập. Tách quyền lấy bản export khỏi quyền quản lý khóa giải mã ở mức tổ chức yêu cầu. Khi truyền, dùng kênh có xác thực và giới hạn người nhận.

Nén thành `.zip` hoặc đổi phần mở rộng không tự cung cấp tính bí mật. Mật khẩu yếu của file nén và việc gửi mật khẩu cùng kênh với file cũng cần được đánh giá.

### 7.4. Có metadata quản trị nhưng không sao chép secret vào metadata

Ghi nhận mã artifact, realm/môi trường nguồn theo mức được phép, phiên bản Keycloak, thời điểm, người tạo, mục đích, phạm vi người dùng, vị trí lưu và thời hạn giữ. Có thể ghi checksum để kiểm tra tính toàn vẹn.

Checksum không mã hóa nội dung và không làm artifact an toàn để công khai. Metadata cũng không nên chứa credential, đường dẫn có token truy cập hoặc toàn bộ nội dung cấu hình.

## 8. Tạo mẫu công khai từ dữ liệu tổng hợp

Đối với hướng dẫn hoặc bug report công khai, cách kiểm soát tốt là xây một realm thử tối thiểu tái hiện hành vi, dùng tên giả và credential mới không liên quan production. Cấu hình chỉ giữ các trường cần thiết để người khác hiểu hoặc tái hiện vấn đề.

Ví dụ mẫu cấu hình mô tả role và một public client:

```json
{
  "realm": "learning-example",
  "enabled": true,
  "roles": {
    "realm": [
      { "name": "learner" },
      { "name": "instructor" }
    ]
  },
  "clients": [
    {
      "clientId": "learning-web-example",
      "protocol": "openid-connect",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "redirectUris": [
        "https://app.example.invalid/callback"
      ],
      "webOrigins": [
        "https://app.example.invalid"
      ]
    }
  ]
}
```

Mẫu dùng domain dành cho ví dụ và không chứa người dùng, secret hay vật liệu khóa. Đây là ví dụ về **phạm vi dữ liệu chia sẻ**; các yêu cầu tích hợp đầy đủ như PKCE, scope, mapper hoặc chính sách client cần được cấu hình theo bài toán riêng.

Nếu bài toán cần confidential client, tạo secret mới trong môi trường thử hoặc cấp secret khi triển khai. Không giữ lại secret production chỉ để file mẫu “chạy ngay”. Với hướng dẫn công khai, secret dùng chung trong ví dụ cũng không được dùng cho môi trường có dữ liệu thật.

### Dùng placeholder có chủ đích

Có thể dùng placeholder cho giá trị được cấp lúc import, nhưng phải biết cơ chế import có phân giải biến môi trường và giá trị đó đi vào trường nào. Tài liệu Keycloak lưu ý việc tham chiếu biến môi trường trong realm import cần tránh làm lộ giá trị nhạy cảm vào vị trí không phù hợp. [Keycloak — Environment variables in realm configuration files](https://www.keycloak.org/server/importExport#_using_environment_variables_within_the_realm_configuration_files).

File chứa `${SOME_SECRET}` chưa chứa giá trị thật, nhưng bước render hoặc import có thể tạo ra giá trị thật trong artifact tiếp theo. Vì vậy phải kiểm tra toàn bộ chuỗi tạo và xuất bản, không chỉ file template ban đầu.

## 9. Rà soát nội dung mà không in secret ra log

Các bước kiểm tra nên chạy trong môi trường có quyền truy cập bản thô, với kết quả giới hạn ở đường dẫn hoặc mã lỗi. Không dùng `cat`, dump toàn bộ JSON hoặc lệnh debug in dữ liệu lên CI để chứng minh “đã kiểm tra”.

Ví dụ sau dùng `jq` để liệt kê **đường dẫn có tên gợi ý nhạy cảm**, không in giá trị:

```bash
jq -r '
  paths(scalars) as $p
  | select(
      ($p | map(tostring) | join("."))
      | test("password|secret|credential|private.?key|token"; "i")
    )
  | $p | map(tostring) | join(".")
' /secure/keycloak-export/raw/learning-realm.json
```

Đây là công cụ hỗ trợ rà soát, không phải bộ xác nhận an toàn. Những giới hạn quan trọng:

- Tên trường vô hại có thể chứa giá trị nhạy cảm.
- Chuỗi JSON lồng không tự được parse thành cây con.
- Cấu hình tùy chỉnh và thuộc tính người dùng có thể nằm ngoài mẫu tên.
- Đường dẫn JSON có thể chứa tên hoặc ID nhạy cảm nếu chúng được dùng làm key.
- Đầu ra rỗng chỉ cho biết không khớp mẫu này.

Với mẫu công khai có schema cố định, nên kiểm tra danh sách key được phép, kiểu dữ liệu và số lượng phần tử. Một trường mới không nằm trong danh sách cần làm kiểm tra thất bại để người duyệt xem xét, thay vì được đưa ra công khai mặc định.

### Kết hợp nhiều lớp kiểm tra

Một quy trình có thể gồm:

1. Kiểm tra schema và danh sách trường được phép.
2. Quét các kiểu credential, khóa riêng và secret đã biết.
3. Kiểm tra email, hostname, URL và định danh có liên quan môi trường thật.
4. Rà soát những phần có cấu hình tự do hoặc extension.
5. Xác minh rằng dữ liệu giả đủ để tái hiện mục đích chia sẻ.
6. Duyệt artifact cuối cùng đúng phiên bản sẽ công bố.

Secret scanner có thể không nhận dạng được client secret dạng ngẫu nhiên hoặc một giá trị nội bộ không có định dạng chuẩn. Không dùng kết quả “0 finding” làm chứng nhận rằng toàn bộ dữ liệu được phép công khai.

## 10. Repository, CI/CD và container image

### Repository

Một quy tắc ignore có thể giúp tránh commit nhầm thư mục chứa bản thô:

```gitignore
# Ví dụ: thư mục chỉ dùng xử lý export thô cục bộ
private-keycloak-exports/
```

Quy tắc này không chặn file đã được Git theo dõi từ trước và không xóa lịch sử commit. Nó cũng không thay thế quyền truy cập hay kiểm tra trước khi push. Nên phân biệt rõ nơi lưu template có thể version control với nơi lưu export vận hành.

Repository private vẫn có nhiều người dùng, token tích hợp, runner và bản clone. Quyền đọc source code không nên mặc định kéo theo quyền đọc dữ liệu danh tính production.

### CI/CD

Những nguồn bản sao thường bị bỏ quên gồm artifact wildcard, cache workspace, log lỗi, file tạm, test report, attachment của job và bản dump phục vụ debug.

Một pipeline tạo bản mẫu cần có đường đi rõ:

```text
Bản thô trong vùng hạn chế
    → bước tạo bản giảm dữ liệu
    → kiểm tra phạm vi và nội dung
    → artifact đã duyệt
    → nơi chia sẻ được chỉ định
```

Mỗi bước chỉ được xuất đúng artifact cần thiết. Không tải cả thư mục làm việc lên vì trong đó có thể còn bản thô hoặc file tạm. Cấu hình log masking cũng không bảo đảm che được mọi secret sau khi bị mã hóa, tách dòng hoặc biến đổi định dạng.

### Container image

Nếu `COPY` export thô vào image rồi xóa ở layer sau, dữ liệu có thể còn trong layer trước. Image dùng để seed môi trường thử cũng có thể bị chia sẻ qua registry, cache build và máy phát triển.

Chỉ đóng gói mẫu đã kiểm tra và dữ liệu tổng hợp. Credential của từng môi trường được cấp vào runtime hoặc trong bước triển khai có kiểm soát, không được thừa hưởng từ một realm production export.

## 11. Bản sao thử nghiệm không được mang theo quyền truy cập production

Import một bản export production vào môi trường thử có thể tạo rủi ro ngay cả khi file chưa từng được công khai. Cấu hình SMTP, LDAP, identity provider hoặc endpoint bên ngoài có thể vẫn trỏ về hệ thống thật.

Trước khi bật môi trường thử, cần xác nhận:

- Dữ liệu người dùng và credential đã được xử lý đúng mục đích thử nghiệm.
- Client secret và tài khoản dịch vụ dùng riêng cho môi trường thử.
- SMTP không gửi mail ngoài phạm vi thử đã duyệt.
- LDAP và các nhà cung cấp danh tính không gọi hệ thống thật ngoài chủ đích.
- Redirect URI, web origin và endpoint liên quan thuộc môi trường thử.
- Realm key không bị sao chép để dùng chung ngoài kế hoạch quản lý khóa.

Có thể cách ly network hoặc tạm vô hiệu hóa tích hợp trước khi cho môi trường thử hoạt động. Việc đổi hostname của Keycloak không tự sửa mọi hostname, secret và quyền được lưu trong cấu hình realm.

## 12. Nếu realm export đã bị lộ

Việc đầu tiên là xác định và giới hạn nơi còn truy cập được, đồng thời đánh giá dữ liệu bị lộ để thu hồi hoặc xoay credential liên quan. Chỉ xóa file mới nhất khỏi repository không loại bỏ các bản đã clone, lịch sử commit hoặc bản sao ở hệ thống khác.

GitHub khuyến nghị xử lý secret đã lộ bằng thu hồi hoặc xoay trước; việc xóa dữ liệu khỏi lịch sử cần phối hợp vì có ảnh hưởng đến commit và các bản clone. Làm sạch lịch sử không thu hồi được giá trị mà bên khác đã sao chép. [GitHub Docs — Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

### 12.1. Khoanh vùng artifact và thời gian

Ghi nhận phiên bản file, thời điểm công bố, vị trí, quyền truy cập và các lần tải xuống có thể quan sát. Bảo quản bằng chứng ở nơi có quyền hạn chế. Không tiếp tục phát tán bản export trong quá trình báo sự cố.

Kiểm kê những nơi có thể giữ bản sao: branch, tag, pull request, fork, release attachment, CI artifact, container registry, bucket, CDN cache, máy phát triển và hệ thống hỗ trợ đã nhận file.

### 12.2. Xử lý theo loại dữ liệu

| Dữ liệu bị lộ | Hướng xử lý cần xem xét |
|---|---|
| Client secret | Tạo giá trị mới, cấp lại cho client, thu hồi giá trị cũ và đánh giá luồng/quyền đã có |
| SMTP/LDAP/IdP credential | Phối hợp dịch vụ đích, đổi credential, cập nhật mọi nơi dùng và xem lại hoạt động truy cập |
| Password hash | Đánh giá khả năng đoán ngoại tuyến và phạm vi người dùng; xác định yêu cầu đổi mật khẩu theo ứng phó sự cố |
| OTP shared secret | Đánh giá thu hồi credential và yêu cầu đăng ký lại yếu tố bị ảnh hưởng |
| Khóa riêng ký token | Thực hiện quy trình thay khóa khẩn cấp, cập nhật bên xác minh và kiểm soát khóa cũ |
| Dữ liệu cá nhân | Đánh giá mức độ nhận diện, người bị ảnh hưởng và quy trình thông báo của tổ chức |
| Endpoint hoặc policy nội bộ | Đánh giá khả năng bị khai thác kết hợp với quyền và dữ liệu khác |

Đổi client secret không tự làm mọi access token đã cấp mất hiệu lực. Tương tự, xóa khóa công khai khỏi nguồn không bảo đảm mọi ứng dụng lập tức xóa khóa đang cache. Phần ứng phó cần bao gồm vòng đời token, phiên và hành vi của hệ thống sử dụng Keycloak.

### 12.3. Đóng quyền truy cập không kết thúc toàn bộ sự cố

Sau khi hạn chế nơi lưu, cần theo dõi việc sử dụng credential cũ, xác nhận các hệ thống đã nhận giá trị mới và kiểm tra không còn đường phát tán tự động. Nếu đã lộ dữ liệu không thể “xoay”, như thông tin cá nhân, xử lý không thể chỉ dựa vào đổi secret.

Việc sửa history, purge cache hoặc xóa artifact phải theo quy trình có kiểm soát của hệ thống lưu trữ. Không kỳ vọng một lệnh xóa tại một nơi có thể thu hồi mọi bản sao trên mạng.

## 13. Tiêu chí chấp nhận trước khi chia sẻ

Đối với một bản mẫu dự định công khai, đội thực hiện cần trả lời được:

- Artifact được tạo từ môi trường nào và có cần dùng dữ liệu thật không?
- Từng nhóm dữ liệu xuất hiện có mục đích cụ thể nào trong ví dụ?
- Có user, credential, secret, khóa riêng hoặc dữ liệu tự do chưa rà soát không?
- URL, email, ID và tên tổ chức đã dùng dữ liệu tổng hợp phù hợp chưa?
- Bước render hoặc import có tạo ra một bản chứa giá trị thật không?
- File nào chính xác sẽ được tải lên, và có file thô đi kèm không?
- Kiểm tra có bao phủ schema, dữ liệu lồng và extension đang dùng không?
- Người nhận có cần artifact này hay chỉ cần một trích đoạn nhỏ hơn?

Đối với export phục hồi nội bộ, tiêu chí khác là quyền truy cập, mã hóa, tính nhất quán, retention, khả năng phục hồi và tính toàn vẹn. Một file không phù hợp để công khai vẫn có thể cần được giữ nguyên để khôi phục; lúc đó phải bảo vệ bằng cơ chế lưu trữ và vận hành tương ứng.

## 14. Thực hành với dữ liệu giả

Tạo một realm thử có public client, một confidential client dùng secret chỉ dành cho thử nghiệm và một vài tài khoản tổng hợp. Không kết nối SMTP, LDAP hoặc identity provider production.

Thực hiện:

1. Export bằng CLI có người dùng, quan sát các nhóm dữ liệu và file được tạo trong vùng hạn chế.
2. Export cùng realm với `--users skip`, so sánh phạm vi còn lại mà không đưa giá trị secret vào báo cáo.
3. Partial export qua Admin Console, kiểm tra cách che giá trị và tài nguyên được chọn.
4. Tạo mẫu tối thiểu chỉ chứa cấu hình cần chia sẻ bằng dữ liệu tổng hợp.
5. Chạy kiểm tra schema và rà soát tên trường; thêm một trường tùy chỉnh giả lập để thấy giới hạn của tìm kiếm theo từ khóa.
6. Kiểm tra pipeline chỉ xuất bản mẫu cuối cùng, không xuất bản thô hoặc file tạm.
7. Mô phỏng việc lộ một secret thử nghiệm, sau đó thay secret và xác nhận giá trị cũ không còn dùng được theo cơ chế liên quan.

Kết quả cần ghi lại phạm vi dữ liệu ở mỗi phương thức export, nơi giữ bản thô, bản mẫu được phép chia sẻ và bằng chứng kiểm tra artifact cuối cùng. Báo cáo chỉ dùng tên trường hoặc định danh không nhạy cảm.

Một quy trình tốt giữ được cả khả năng phục hồi lẫn sự kiểm soát dữ liệu: bản export vận hành được bảo vệ đúng mức, còn nội dung công khai được tạo từ phạm vi tối thiểu và dữ liệu tổng hợp đã kiểm tra.
