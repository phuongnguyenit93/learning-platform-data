# Nguồn cấu hình bí mật hoặc vault được hỗ trợ

Keycloak cần nhiều bí mật để hoạt động: mật khẩu kết nối cơ sở dữ liệu, thông tin bind LDAP, mật khẩu SMTP hoặc client secret khi kết nối một nhà cung cấp danh tính bên ngoài. Chọn nơi lưu các giá trị này chỉ là một phần công việc. Người vận hành còn phải biết Keycloak đọc chúng bằng cơ chế nào, ở thời điểm nào và trong phạm vi nào.

Trong chương **Khóa và bí mật**, bài này phân biệt nguồn cấu hình máy chủ với cơ chế vault ở cấp realm, giải thích các lựa chọn Keycloak cung cấp và cách nối chúng với hệ thống quản lý bí mật của hạ tầng. Nội dung áp dụng cho nền tảng quản lý danh tính tập trung nói chung, không đi vào lập trình Java, Spring hay triển khai SPI bằng một ngôn ngữ cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn cơ chế cung cấp secret theo thành phần thực sự sử dụng nó.
- Phân biệt `keycloak.conf`, biến môi trường, nguồn cấu hình keystore và Vault SPI.
- Nhận biết file vault và keystore vault tích hợp sẵn, cùng giới hạn của từng cơ chế.
- Ánh xạ biểu thức `${vault.key}` sang đúng tên file hoặc alias theo realm.
- Thiết kế việc cấp quyền, phân phối, thay đổi và khôi phục bí mật trên nhiều instance.
- Kiểm chứng một tích hợp với kho bí mật bên ngoài thay vì suy ra khả năng hỗ trợ từ tên sản phẩm.

Phạm vi hỗ trợ thay đổi theo phiên bản Keycloak và bản phân phối. Khi triển khai, cần đối chiếu tài liệu của đúng phiên bản, các tùy chọn có trong `build --help`, `start --help` và các trường mà thành phần đó thực sự hỗ trợ. Ví dụ trong bài là các mảnh cấu hình minh họa, không phải cấu hình production hoàn chỉnh.

## 2. Bốn câu hỏi trước khi chọn nguồn secret

Với mỗi bí mật, hãy xác định:

1. **Ai sử dụng?** Máy chủ Keycloak khi khởi động, một thành phần của realm hay ứng dụng client bên ngoài?
2. **Đọc bằng cơ chế nào?** Tùy chọn cấu hình máy chủ, tham chiếu Vault SPI hay logic của một tích hợp khác?
3. **Đọc lúc nào?** Khi tiến trình khởi động, khi thành phần được tạo, khi mở kết nối hay ở một thao tác nghiệp vụ?
4. **Ai được quyền thay đổi?** Quản trị hạ tầng, quản trị realm, nhóm sở hữu dịch vụ đích hay bộ điều khiển tự động?

Ví dụ, mật khẩu database cần sẵn sàng để máy chủ tạo kết nối. Trong khi đó, LDAP bind credential thuộc cấu hình một user federation provider trong realm. Cùng là chuỗi mật khẩu nhưng hai giá trị này đi qua hai đường phân giải khác nhau.

```text
Kho quản lý bí mật của tổ chức
    ├─ cơ chế phân phối cấu hình máy chủ
    │      → biến môi trường / cấu hình / config keystore
    │      → tùy chọn máy chủ, ví dụ db-password
    │
    └─ cơ chế phân phối cho Vault SPI
           → thư mục file / vault keystore
           → tham chiếu trong trường được hỗ trợ của realm
```

Không nên bắt đầu bằng câu “tất cả secret đều cho vào vault” mà chưa xác định nhánh nào cung cấp được giá trị cho thành phần đích.

## 3. Các nguồn cấu hình máy chủ và thứ tự ưu tiên

Keycloak cung cấp bốn nguồn cấu hình máy chủ. Thứ tự ưu tiên từ cao xuống thấp là tham số dòng lệnh, biến môi trường, file cấu hình và nguồn cấu hình keystore. Nếu một tùy chọn xuất hiện ở nhiều nguồn, nguồn có ưu tiên cao hơn quyết định giá trị. Cú pháp tương ứng có thể biểu diễn như bảng dưới. [Keycloak — Configuring sources](https://www.keycloak.org/server/configuration#_configuring_sources_for_keycloak).

| Nguồn | Tên của cùng một tùy chọn | Đặc điểm vận hành |
|---|---|---|
| Dòng lệnh | `--db-password` | Dễ thấy trong lệnh khởi chạy và công cụ quản lý tiến trình |
| Biến môi trường | `KC_DB_PASSWORD` | Thuận tiện cho runtime hoặc nền tảng điều phối cấp giá trị |
| File cấu hình | `db-password` | Mặc định thường dùng `conf/keycloak.conf` |
| Config keystore | `kc.db-password` | Giá trị nhạy cảm được lưu trong keystore cấu hình |

### 3.1. Nguồn cấu hình không tự quyết định độ an toàn

Biến môi trường không tự được mã hóa chỉ vì nó không nằm trong Git. Người có quyền phù hợp với tiến trình, container hoặc công cụ quản trị vẫn có thể đọc nó. File cấu hình cũng có thể an toàn hơn một lệnh chứa secret nếu file được cấp quyền hẹp và không bị sao chép vào image, log hoặc bản sao lưu ngoài kiểm soát.

Ngược lại, tên “keystore” không làm biến mất vấn đề phân phối mật khẩu mở kho. Độ an toàn phụ thuộc vào cả vòng đời: tạo giá trị, phân phối, đọc, sử dụng trong bộ nhớ, thay đổi, thu hồi và xóa bản sao.

### 3.2. Xung đột nguồn là một nguyên nhân lỗi phổ biến

Giả sử nhóm vận hành cập nhật mật khẩu trong config keystore nhưng một biến `KC_DB_PASSWORD` cũ vẫn tồn tại trong Deployment. Keycloak tiếp tục nhận giá trị từ biến môi trường có ưu tiên cao hơn. Việc “đã sửa trong kho” không chứng minh tiến trình đang dùng giá trị mới.

Với một secret, nên có một nguồn có thẩm quyền và một đường cấp giá trị được ghi rõ. Khi chuyển nguồn, cần xóa hoặc vô hiệu hóa nguồn cũ đúng thời điểm và kiểm tra cấu hình khởi chạy thực tế mà không in secret.

Không giữ mật khẩu mặc định dự phòng trong cấu hình production để tiến trình vẫn chạy khi nguồn secret lỗi. Hành vi đó có thể che giấu sự cố phân phối và vô tình dùng thông tin xác thực không còn được kiểm soát.

## 4. Biến môi trường và file cấu hình

Biến môi trường phù hợp khi nền tảng triển khai đã có cơ chế cấp secret vào môi trường của tiến trình. Có thể dùng trực tiếp tên tùy chọn như `KC_DB_PASSWORD`, hoặc cấu hình file tham chiếu một biến môi trường theo cú pháp được hỗ trợ:

```properties
# Mảnh keycloak.conf minh họa
db=postgres
db-url=jdbc:postgresql://database.internal:5432/keycloak
db-username=keycloak_service
db-password=${KEYCLOAK_DATABASE_PASSWORD}
```

Trong ví dụ, hệ thống triển khai phải cấp `KEYCLOAK_DATABASE_PASSWORD` trước khi Keycloak khởi động. File chỉ chứa tên tham chiếu, nhưng giá trị thực vẫn tồn tại trong môi trường và bộ nhớ khi sử dụng.

Hai loại biểu thức cần phân biệt:

| Biểu thức | Ngữ cảnh |
|---|---|
| `${KEYCLOAK_DATABASE_PASSWORD}` | Phân giải thuộc tính cấu hình máy chủ từ biến môi trường |
| `${vault.ldapBind}` | Phân giải secret qua Vault SPI tại một trường hỗ trợ của realm |

Không thể thay mọi mật khẩu máy chủ bằng `${vault.tenBatKy}` rồi mặc định nó được Vault SPI xử lý. Ngược lại, một trường cấu hình realm không tự được quyền đọc mọi biến môi trường của máy chủ chỉ vì biểu thức có dạng `${...}`.

### Ký tự đặc biệt và nội dung nguyên vẹn

Một secret có thể chứa `$`, dấu gạch chéo, dấu nháy hoặc ký tự xuống dòng. Chuỗi giá trị còn đi qua shell, YAML, bộ phân giải cấu hình và thư viện kết nối. Vì vậy cần kiểm thử việc bảo toàn giá trị ở đúng đường triển khai.

Không sửa mật khẩu thật bằng cách xóa ký tự đặc biệt chỉ để tránh lỗi cấu hình. Hãy dùng quy tắc quote, escape hoặc cơ chế truyền giá trị literal được tài liệu của phiên bản hỗ trợ. Không bật shell tracing hoặc in toàn bộ môi trường để điều tra.

Tương tự, không tự giả định mọi biến `KC_...` đều có biến thể `_FILE` để đọc secret từ đường dẫn. Chỉ dùng biến thể hoặc tùy chọn đọc file khi Keycloak hoặc lớp entrypoint đang dùng thực sự công bố khả năng đó.

## 5. Nguồn cấu hình keystore của máy chủ

Config keystore là một nguồn cung cấp các tùy chọn nhạy cảm của máy chủ. Keycloak có các tùy chọn `config-keystore`, `config-keystore-password` và `config-keystore-type`; kiểu mặc định được tài liệu công bố là `PKCS12`. Entry cho mật khẩu database dùng tên `kc.db-password` và phải được tạo theo định dạng secret entry mà Keycloak yêu cầu. [Keycloak — Sensitive options using a KeyStore](https://www.keycloak.org/server/configuration#_setting_sensitive_options_using_a_java_keystore_file).

Ví dụ khởi chạy khi file kho đã được chuẩn bị, còn mật khẩu mở kho được runtime cấp qua biến cấu hình tương ứng:

```bash
bin/kc.sh start --optimized \
  --config-keystore=/run/keycloak-config/config-secrets.p12 \
  --config-keystore-type=PKCS12
```

Mật khẩu mở kho có thể được cấp qua `KC_CONFIG_KEYSTORE_PASSWORD`. Lệnh trên không hiển thị hay gán giá trị secret đó. Các tùy chọn máy chủ khác, TLS và cấu hình build phải được chuẩn bị riêng.

Điều cần kiểm tra:

- File keystore được mount vào đúng đường dẫn trên mọi instance.
- Tài khoản chạy Keycloak đọc được file; tài khoản không liên quan không được quyền đọc.
- Mật khẩu mở kho được cấp bằng đường được quản trị, tách khỏi file kho ở mức phù hợp.
- Alias dùng tên thuộc tính máy chủ, chẳng hạn `kc.db-password`, đúng với tùy chọn đích.
- Không còn giá trị ghi đè từ CLI, environment hoặc file cấu hình.

### Config keystore khác vault keystore

Hai cơ chế đều có thể dùng file PKCS12 nhưng khác công dụng và không gian tên:

| Thuộc tính | Config keystore | Vault keystore |
|---|---|---|
| Người tiêu thụ | Cấu hình máy chủ | Trường realm có tích hợp vault |
| Tùy chọn đường dẫn | `config-keystore` | `vault-file` |
| Tùy chọn mật khẩu | `config-keystore-password` | `vault-pass` |
| Ví dụ alias | `kc.db-password` | `learning_ldapBind` với resolver mặc định |
| Cách tham chiếu | Theo tên thuộc tính máy chủ | `${vault.ldapBind}` trong realm tương ứng |

Không đưa alias `kc.db-password` vào vault keystore rồi kỳ vọng tùy chọn `db-password` tự đọc nó. Cũng không dùng đường dẫn config keystore thay cho `vault-file` chỉ vì hai file có cùng phần mở rộng.

## 6. Vault SPI tích hợp sẵn hỗ trợ những gì?

Keycloak có hai triển khai Vault SPI tích hợp sẵn: **file vault** và **keystore vault**. File vault đọc secret từ các file trong một thư mục; keystore vault đọc secret từ kho được bảo vệ bằng mật khẩu. Các giá trị lựa chọn tương ứng là `file` và `keystore`. [Keycloak — Using a vault](https://www.keycloak.org/server/vault).

Điều đó không có nghĩa tùy chọn `--vault` nhận tên bất kỳ của một sản phẩm quản lý secret. Tên “vault” trong Keycloak chỉ cơ chế tích hợp, không mặc định là kết nối trực tiếp đến HashiCorp Vault, AWS Secrets Manager, Azure Key Vault hoặc Google Secret Manager.

### Phạm vi trường được hỗ trợ

Các trường thường gặp có tích hợp vault gồm:

- Mật khẩu SMTP của realm.
- LDAP bind credential của LDAP user federation.
- Client secret của OIDC identity provider khi Keycloak đóng vai trò broker.

Tài liệu Server Administration hiện hành còn nêu client secret của confidential OIDC client. Cần xác nhận điều này trên đúng phiên bản đang dùng, vì phạm vi trong các bản cũ và các trang hướng dẫn có thể khác nhau. Việc một ô có nhãn “Client Secret” không đủ để suy ra mọi loại client authenticator hay mọi luồng đều đọc Vault SPI. [Keycloak Server Administration — Using a vault to obtain secrets](https://www.keycloak.org/docs/latest/server_admin/#_vault-administration).

Một số nhầm lẫn cần tránh:

| Đối tượng | Có tự chuyển sang Vault SPI chỉ vì bật vault không? |
|---|---|
| Mật khẩu kết nối database của máy chủ | Không; cần nguồn cấu hình máy chủ phù hợp |
| Tất cả mật khẩu người dùng trong realm | Không; đây là dữ liệu credential với cơ chế lưu trữ riêng |
| Mọi khóa riêng ký token của realm | Không; realm key provider là một cơ chế khác |
| Tất cả client secret đã có trong database | Không có thao tác chuyển đổi hàng loạt tự động chỉ bằng việc bật provider |
| Các trường realm có hỗ trợ tham chiếu vault | Chỉ dùng vault khi cấu hình tham chiếu đúng và provider phân giải được |

Vault SPI giúp thay việc ghi giá trị trực tiếp ở điểm tích hợp bằng một tham chiếu. Nó không phải lớp mã hóa tổng quát cho mọi dữ liệu trong database Keycloak.

## 7. File vault: ánh xạ realm và tên secret

Để sử dụng file vault trong một bản build tối ưu hóa, bật provider ở giai đoạn build:

```bash
bin/kc.sh build --vault=file
```

Khi chạy, cấu hình thư mục secret:

```bash
bin/kc.sh start --optimized --vault-dir=/run/keycloak-vault
```

Đây là các mảnh lệnh; tùy chọn build khác và cấu hình runtime cần được cung cấp theo môi trường. Không chép secret vào image chỉ để thư mục tồn tại ở bước build.

Với realm `learning`, tên logic `ldapBind` và resolver mặc định, cấu trúc minh họa là:

```text
/run/keycloak-vault/
    learning_ldapBind
```

Nội dung file `learning_ldapBind` là giá trị bind credential. Trong trường **Bind Credential** của LDAP provider thuộc realm `learning`, dùng:

```text
${vault.ldapBind}
```

Realm được resolver đưa vào tên entry. Trong trường của realm, không lặp lại realm thành `${vault.learning_ldapBind}` nếu mục tiêu là đọc file `learning_ldapBind` bằng resolver mặc định. Đây là khác biệt giữa **tên logic trong biểu thức** và **tên vật lý sau phân giải**.

### Dấu gạch dưới và resolver

Resolver mặc định `REALM_UNDERSCORE_KEY` nối realm với key bằng một dấu `_`; các dấu `_` có sẵn trong từng thành phần được escape bằng cách nhân đôi. Ví dụ:

```text
realm:          customer_east
key logic:      ldap_bind
biểu thức:      ${vault.ldap_bind}
entry vật lý:   customer__east_ldap__bind
```

`KEY_ONLY` bỏ phần realm, làm giảm sự tách biệt theo tên. Thêm nó như resolver dự phòng có thể khiến nhiều realm đọc cùng một secret khi lookup theo realm thất bại. Chỉ dùng chủ đích khi đã đánh giá ranh giới truy cập. [Keycloak Server Administration — Key resolvers](https://www.keycloak.org/docs/latest/server_admin/#_vault-administration).

Quy ước tên không thay thế quyền hệ điều hành. Nếu cùng một tiến trình được phép đọc tất cả file trong thư mục, nó vẫn có khả năng truy cập các dữ liệu đó. Khi cần cách ly tenant mạnh hơn, phải đánh giá cả kiến trúc tiến trình, quyền quản trị và phạm vi mount.

### Thuộc tính an toàn của file vault

File vault không tự mã hóa nội dung file. Nếu file được tạo từ một kho quản lý secret đã mã hóa, secret vẫn xuất hiện dưới dạng đọc được tại điểm sử dụng.

Cần bảo vệ:

- Quyền truy cập thư mục và file theo tài khoản chạy Keycloak.
- Quyền ghi để ngăn thay credential hoặc thay đường dẫn bất hợp pháp.
- Mount chỉ đọc cho container tiêu thụ nếu không cần ghi.
- Các bản sao, snapshot ổ đĩa, công cụ thu thập chẩn đoán và bản sao lưu.
- Nội dung nguyên vẹn, đặc biệt lỗi thêm newline khi tạo file từ lệnh shell.

Không dùng thao tác đọc và in file secret làm cách kiểm tra cấu hình. Có thể kiểm tra sự tồn tại, quyền, độ dài phù hợp và hoạt động kết nối đích mà không công bố giá trị.

## 8. Keystore vault: thêm mật khẩu bảo vệ kho

Một lựa chọn khác là build với:

```bash
bin/kc.sh build --vault=keystore
```

Khi chạy, cấp đường dẫn và kiểu kho:

```bash
bin/kc.sh start --optimized \
  --vault-file=/run/keycloak-vault/realm-secrets.p12 \
  --vault-type=PKCS12
```

Mật khẩu mở vault được cấp qua tùy chọn `vault-pass`, chẳng hạn bằng biến `KC_VAULT_PASS` từ runtime. Các tên tùy chọn và biến môi trường được công bố trong danh mục cấu hình Keycloak. [Keycloak — Vault configuration options](https://www.keycloak.org/server/all-config#category-vault).

Alias bên trong kho tuân theo resolver, ví dụ `learning_ldapBind`; trường LDAP của realm vẫn dùng `${vault.ldapBind}`. Nội dung cần được tạo dưới dạng secret entry tương thích với provider, không phải một certificate entry chỉ có khóa công khai.

Keystore vault phù hợp khi cần bảo vệ tập secret trên đĩa bằng mật khẩu, nhưng vẫn phải trả lời:

1. Ai giữ mật khẩu mở kho và cấp nó cho Keycloak?
2. Người lấy được cả file và mật khẩu có thể làm gì?
3. Ai tạo kho mới và xác minh alias không bị thiếu?
4. Khi thay file kho, các instance đọc lại vào thời điểm nào?
5. Cách khôi phục khi file hoặc mật khẩu mở kho bị mất là gì?

Không lưu mật khẩu mở kho ngay cạnh file trong cùng một gói triển khai không được bảo vệ rồi coi đó là hai lớp độc lập. Có thể dùng danh tính workload, hệ thống cấp secret hoặc cơ chế bảo vệ của nền tảng để cấp mật khẩu mở kho; cần ghi rõ ai có quyền truy cập từng phần.

File vault và keystore vault là các lựa chọn provider khác nhau trong ví dụ này. Không suy ra rằng chạy hai lệnh build liên tiếp sẽ tạo chuỗi fallback giữa hai kho. Nếu cần nhiều nguồn hoặc fallback, phải có cơ chế được hỗ trợ và chính sách rõ ràng.

## 9. Kubernetes Secret và kho bí mật bên ngoài

Kubernetes Secret có thể cấp dữ liệu thành biến môi trường hoặc thành file mount. Base64 trong trường `data` là biểu diễn dữ liệu, không phải cơ chế mã hóa bí mật. Cần quản trị RBAC, quyền tạo Pod và mã hóa lưu trữ của cụm theo chính sách hạ tầng. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 9.1. Cấp mật khẩu database qua biến môi trường

Ví dụ mảnh Pod specification dưới đây tham chiếu một Secret đã tồn tại:

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_DB_PASSWORD
        valueFrom:
          secretKeyRef:
            name: keycloak-database-credentials
            key: password
```

Đường đi ở đây là Kubernetes Secret → biến môi trường → nguồn cấu hình máy chủ. Không có tham chiếu Vault SPI trong ví dụ.

### 9.2. Cấp LDAP bind credential qua file vault

Một mảnh cấu hình mount cho file vault có thể như sau:

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_VAULT_DIR
        value: /run/keycloak-vault
    volumeMounts:
      - name: realm-vault
        mountPath: /run/keycloak-vault
        readOnly: true
volumes:
  - name: realm-vault
    secret:
      secretName: keycloak-learning-vault
      items:
        - key: ldapBind
          path: learning_ldapBind
```

Image của container phải được build có file vault; mảnh YAML này không tự bật provider ở giai đoạn build. Cũng cần cấu hình quyền file và user/group đọc phù hợp với chính sách Pod thực tế.

Secret có key `ldapBind`, nhưng `items.path` ánh xạ thành tên file `learning_ldapBind`. Trường realm dùng `${vault.ldapBind}`. Ba tên này có vai trò riêng, không nhất thiết giống nhau.

### 9.3. Kho bên ngoài có thể nối qua lớp phân phối

Một hệ thống quản lý secret bên ngoài có thể cấp dữ liệu qua agent, sidecar, CSI driver, controller đồng bộ hoặc hệ thống triển khai. Khi đó cần phân biệt:

```text
Kho bí mật bên ngoài
    → thành phần đồng bộ / cấp dữ liệu
    → biến môi trường hoặc file mà Keycloak đọc được
    → cơ chế gốc của Keycloak
```

Trong mô hình này, Keycloak không nhất thiết gọi API của kho bên ngoài. Khả năng xác thực với kho, refresh, cache và audit có thể thuộc thành phần phân phối.

Nếu dùng một provider mở rộng để gọi trực tiếp kho bên ngoài, đó là tích hợp khác: cần xác nhận nguồn cung cấp, phiên bản tương thích, vòng đời hỗ trợ và khả năng xử lý lỗi. Việc Keycloak có điểm mở rộng Vault SPI không chứng minh mọi provider bên thứ ba được dự án Keycloak hỗ trợ. [Keycloak Server Developer Guide — Vault SPI](https://www.keycloak.org/docs/latest/server_development/#_vault-spi).

Bài học không yêu cầu viết provider. Khi lựa chọn giải pháp, ưu tiên bằng chứng về đường đọc secret và hành vi vận hành, thay vì chỉ tìm một tên sản phẩm giống “vault”.

## 10. Khi dùng Keycloak Operator

Keycloak Operator có các trường tham chiếu Secret cho một số cấu hình, ví dụ mật khẩu database, TLS và các tùy chọn bổ sung. Khi có trường chính thức trong Custom Resource, dùng trường đó để Operator quản lý đầy đủ cấu hình.

Ví dụ mảnh Keycloak CR:

```yaml
spec:
  db:
    vendor: postgres
    passwordSecret:
      name: keycloak-database-credentials
      key: password
```

`additionalOptions` có thể dùng tham chiếu Secret cho tùy chọn không có trường chuyên biệt. Không đưa mọi cấu hình vào `spec.env`: một phần logic của Operator không đọc những giá trị này để ra quyết định. Operator cũng có cơ chế theo dõi Secret được tham chiếu và thực hiện rolling restart khi phát hiện thay đổi có ý nghĩa; cần kiểm tra hành vi của phiên bản Operator tương ứng. [Keycloak Operator — Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Không sửa trực tiếp Deployment do Operator sinh rồi coi đó là cấu hình lâu dài. Lần reconcile sau có thể ghi lại trạng thái theo CR. Tương tự, một thay đổi Secret ngoài đường tham chiếu mà Operator biết không tự được bảo đảm có cùng hành vi cập nhật.

## 11. Thay đổi secret không đồng nghĩa được đọc lại ngay

Quá trình đổi bí mật có nhiều mốc:

```text
Giá trị mới được tạo
    → dịch vụ đích chấp nhận
    → hệ thống phân phối cập nhật
    → file / environment / kho ở từng instance thay đổi
    → Keycloak đọc giá trị mới
    → kết nối hoặc thao tác mới dùng giá trị mới
    → giá trị cũ bị thu hồi
```

Đối với secret được cấp thành biến môi trường, môi trường của tiến trình đã chạy không tự thay đổi khi đối tượng nguồn được sửa. Cần một lần tạo lại tiến trình hoặc cơ chế triển khai tương ứng.

Kubernetes cập nhật Secret volume theo cơ chế nhất quán cuối cùng; mount qua `subPath` không nhận cập nhật tự động. Dù nội dung file đã đổi, vẫn cần biết thành phần Keycloak có đọc lại hay đang giữ giá trị hoặc kết nối cũ. [Kubernetes — Using Secrets as files](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

Vì vậy không cam kết “xoay secret không cần restart” chỉ dựa vào việc vault nằm ngoài database. Hãy kiểm tra từng provider, phiên bản và nơi tiêu thụ. Khi chưa có bảo đảm đọc lại được tài liệu hóa, lên kế hoạch restart hoặc tạo lại thành phần theo cách đã kiểm chứng.

### Kết nối đang mở có thể che giấu vấn đề

Database hoặc LDAP connection pool có thể tiếp tục hoạt động trên những kết nối được xác thực trước đó. Bài kiểm tra ngay sau đổi mật khẩu vẫn thành công không chứng minh lần mở kết nối tiếp theo sẽ dùng credential mới.

Kế hoạch xác minh cần tạo một thao tác buộc kết nối hoặc xác thực mới trong môi trường thử nghiệm. Đo được thời điểm toàn bộ instance dùng phiên bản mới rồi mới thu hồi giá trị cũ, trừ khi ứng phó sự cố yêu cầu chặn ngay.

## 12. Build, runtime và nguy cơ đưa secret vào image

Chọn provider như `vault=file` là quyết định build trong mô hình tối ưu hóa. Đường dẫn mount và secret thực tế thuộc môi trường chạy. Tách hai thời điểm này giúp cùng một image đi qua các môi trường mà không chứa credential của môi trường đó.

Một nguyên tắc quan trọng của Keycloak là build options được lưu dưới dạng văn bản rõ; không đặt dữ liệu nhạy cảm vào build options, kể cả khi nguồn đầu vào là keystore. Hãy cấp credential runtime bằng cơ chế cấu hình phù hợp. [Keycloak — Creating an optimized build](https://www.keycloak.org/server/configuration#_creating_an_optimized_keycloak_build).

Các đường dễ tạo bản sao ngoài dự kiến gồm:

- `COPY` file secret vào một layer container rồi xóa ở layer sau.
- Gán secret trong Dockerfile hoặc biến build được ghi lại trong metadata.
- In câu lệnh khởi động có giá trị secret trong log CI/CD.
- Xuất toàn bộ môi trường hoặc cấu hình khi debug.
- Đưa realm export, bản sao lưu hoặc artifact chẩn đoán vào nơi chia sẻ rộng.

Lưu tham chiếu vault trong realm có thể giảm việc đặt giá trị trực tiếp tại trường đó, nhưng không làm mọi bản export an toàn tự động. Bản export có thể còn chứa dữ liệu nhạy cảm khác hoặc thông tin cấu trúc nội bộ. Cần bảo vệ artifact theo dữ liệu thực sự có trong nó.

## 13. Ranh giới quyền và tính sẵn sàng

### 13.1. Quyền đọc và quyền thay đổi phải cùng được quản trị

Người có quyền đọc secret có thể sử dụng credential. Người có quyền ghi có thể thay đổi nơi Keycloak kết nối hoặc làm gián đoạn xác thực. Với mật khẩu của một tài khoản có quyền rộng, tác động có thể vượt xa chức năng đang sử dụng.

Do đó nên:

- Cấp tài khoản dịch vụ quyền tối thiểu ở database, LDAP hoặc SMTP đích.
- Giới hạn secret mà từng deployment được mount hoặc lấy qua API.
- Tách quyền quản trị nội dung secret khỏi quyền đọc secret khi nền tảng cho phép.
- Ghi audit việc truy cập và thay đổi mà không ghi giá trị.
- Định kỳ kiểm tra secret không còn sử dụng và đường cấp quyền cũ.

Tham chiếu theo realm giúp tổ chức tên và hạn chế nhầm lẫn, nhưng không bảo vệ khỏi một quản trị viên hạ tầng đã có toàn quyền trên tiến trình hoặc filesystem.

### 13.2. Kho ngoài là một phụ thuộc vận hành

Nếu Keycloak phải gọi kho ngoài trong đường xử lý, độ trễ hoặc mất kết nối có thể ảnh hưởng đăng nhập, gửi mail hay kết nối LDAP. Nếu secret được đồng bộ thành file trước, cần biết file cũ có còn dùng được khi hệ thống đồng bộ mất kết nối hay không.

Với mọi mô hình, cần xác định:

| Câu hỏi | Quyết định cần có |
|---|---|
| Chưa lấy được secret lúc khởi động | Có chặn readiness hoặc dừng khởi động không? |
| Secret biến mất hoặc rỗng | Thành phần báo lỗi rõ hay vô tình thử xác thực rỗng? |
| Kho ngoài lỗi tạm thời | Timeout, retry và backoff do ai quản lý? |
| Có bản sao cục bộ | Thời hạn chấp nhận giá trị cũ là bao lâu? |
| Hết hạn credential dịch vụ | Có thông báo trước và quy trình gia hạn không? |
| Phải khôi phục sau sự cố | Có lấy được cả secret và thông tin mở kho không? |

Không xử lý lỗi lookup bằng cách chuyển sang mật khẩu hard-code dự phòng. Nếu một chức năng cần secret mà không có giá trị hợp lệ, chức năng đó phải thất bại có thể quan sát được. Đồng thời phân biệt lỗi phụ thuộc hạ tầng với lỗi người dùng nhập sai mật khẩu.

## 14. Chọn cơ chế theo nhu cầu

| Nhu cầu | Hướng lựa chọn | Điểm phải kiểm chứng |
|---|---|---|
| Mật khẩu database từ runtime | Biến môi trường, file cấu hình được bảo vệ hoặc config keystore | Thứ tự ưu tiên; restart; mở kết nối mới |
| LDAP/SMTP secret được mount sẵn | File vault tại trường được hỗ trợ | Tên entry; quyền file; cách đọc lại |
| Bí mật realm cần kho file được mã hóa | Keystore vault | Loại entry; alias; mật khẩu mở kho |
| Quản lý deployment bằng Operator | Secret reference trong CR phù hợp | Phạm vi trường; reconcile; rolling restart |
| Tổ chức đã có secret manager tập trung | Cấp env/file qua thành phần phân phối hoặc provider được thẩm định | Danh tính workload; phiên bản; audit; hành vi lỗi |
| Yêu cầu mọi secret tự chuyển ra ngoài database | Cần kiểm kê từng loại dữ liệu và tích hợp | Không có kết luận chung chỉ từ việc bật Vault SPI |

Không cần dùng cùng một cơ chế cho mọi loại secret. Một hệ thống có thể dùng Operator Secret reference cho database và file vault cho LDAP. Điều cần giữ nhất quán là nguồn có thẩm quyền, ranh giới quyền và quy trình cập nhật.

## 15. Thực hành kiểm chứng tích hợp

Trong realm và môi trường thử nghiệm, chọn một secret của chức năng cụ thể, chẳng hạn LDAP bind credential. Dùng tài khoản thử có quyền hẹp và giá trị có thể thay đổi an toàn.

1. Xác định trường đó có hỗ trợ vault trên phiên bản đang dùng.
2. Chọn file hoặc keystore provider, build đúng tùy chọn và triển khai artifact.
3. Tạo entry theo realm và resolver, cấp secret bằng đường triển khai được quản trị.
4. Cấu hình tham chiếu logic, ví dụ `${vault.ldapBind}`.
5. Thực hiện thao tác kết nối thực sự để xác nhận secret được sử dụng.
6. Thử tên entry sai hoặc quyền đọc thiếu, xác nhận chức năng không âm thầm dùng giá trị khác.
7. Đổi secret cả ở dịch vụ đích và nguồn cấp theo quy trình có thứ tự.
8. Kiểm tra tất cả instance, kể cả lần tạo kết nối mới và lần restart.
9. Xác nhận log, manifest và artifact không chứa giá trị ngoài nơi được phép.
10. Kiểm thử khôi phục file/kho, mật khẩu mở kho và cấu hình tham chiếu trong môi trường biệt lập.

Ghi lại bằng chứng bằng phiên bản secret hoặc mã định danh không nhạy cảm, thời điểm cập nhật, trạng thái từng instance và kết quả kết nối. Không dùng việc in giá trị secret làm bằng chứng.

Khi hoàn thành, đội vận hành cần mô tả được đường đi của từng bí mật từ nguồn đến nơi sử dụng, lý do cơ chế đó được hỗ trợ và cách hệ thống phản ứng khi không đọc được giá trị. Đó là điều làm cấu hình bí mật có thể quản trị, thay đổi và phục hồi trong một hệ thống Keycloak có nhiều realm và nhiều instance.
