# Không lưu bí mật trong kho cấu hình hoặc output CI/CD

Một deployment Keycloak có thể dùng mật khẩu database, client secret, credential LDAP/SMTP, token quản trị và khóa riêng. Repository cần mô tả deployment, còn pipeline cần đủ quyền để build hoặc triển khai. Hai nhu cầu đó không đòi hỏi giá trị bí mật xuất hiện trong file cấu hình được commit, log job, artifact hay container image.

Trong chương **Dữ liệu và cấu hình**, bài này trình bày cách giữ giá trị bí mật ngoài kho cấu hình và output CI/CD, đồng thời vẫn cho phép tự động hóa Keycloak. Nội dung tập trung vào ranh giới dữ liệu và vận hành đa môi trường; không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giá trị secret với tham chiếu, public key và dữ liệu cấu hình thông thường.
- Nhận diện các bản sao có thể sinh ra trong quá trình build, render, apply và debug.
- Cấp secret đúng thời điểm và đúng phạm vi cần sử dụng.
- Hiểu giới hạn của masking, biến môi trường và nhãn sensitive.
- Thiết kế log, artifact và bằng chứng triển khai không chứa giá trị bí mật.
- Kiểm thử pipeline và xử lý khi secret đã bị lộ.

Các ví dụ chỉ dùng tên biến, tham chiếu và dữ liệu giả. Tên chức năng, phạm vi secret và khả năng của công cụ phải được kiểm tra trên đúng phiên bản Keycloak và nền tảng CI/CD đang dùng.

## 2. Những dữ liệu nào cần được bảo vệ?

| Dữ liệu | Ví dụ trong hệ thống Keycloak | Cách nhìn nhận |
|---|---|---|
| Mật khẩu kết nối | Database, LDAP bind, SMTP | Secret của tài khoản dịch vụ tương ứng |
| Client secret | Ứng dụng confidential hoặc IdP broker | Dùng xác thực client trong những luồng liên quan |
| Token | Access/refresh token, registration access token, token automation | Có thể trao quyền hoặc chứa dữ liệu nhạy cảm |
| Khóa riêng và mật khẩu mở kho | Khóa ký, TLS private key, credential mở keystore | Có thể ảnh hưởng niềm tin và khả năng mạo danh |
| Credential bootstrap/admin | Tài khoản tạm hoặc service account quản trị | Có tác động lớn, cần giới hạn thời gian và quyền |
| Credential người dùng | Hash mật khẩu, OTP shared secret nếu nằm trong dữ liệu xử lý | Không đưa vào kho cấu hình hoặc log |
| Public key/certificate công khai | Khóa công khai trong JWKS | Không phải secret, nhưng cần bảo vệ tính toàn vẹn và nguồn gốc |
| Secret reference | Tên Secret, key hoặc đường truy cập trong secret manager | Không phải giá trị secret, song vẫn có thể là metadata nội bộ |

Không phải mọi chuỗi có tên `key` đều là bí mật. Ngược lại, một field có tên chung như `value` có thể chứa secret. Phân loại theo ý nghĩa và tác dụng, không chỉ theo tên field.

Một access token đã được Base64url encode vẫn là token. Mật khẩu được Base64 encode vẫn là mật khẩu có thể khôi phục. Encoding không cung cấp tính bí mật.

## 3. Theo dõi toàn bộ đường đi của secret

Một đường cấp dữ liệu có thể là:

```text
Kho secret có thẩm quyền
    → danh tính job được phép lấy giá trị
    → bộ nhớ hoặc vùng tạm của job/runtime
    → công cụ triển khai hoặc tiến trình Keycloak
    → secret được sử dụng
```

Những nhánh không mong muốn cần kiểm soát:

```text
Giá trị secret
    ├─ lệnh shell bị trace
    ├─ response API bị in nguyên văn
    ├─ file cấu hình sau render
    ├─ artifact/cache của job
    ├─ image layer hoặc build metadata
    ├─ state/plan của công cụ IaC
    └─ debug dump, support bundle hoặc thông báo lỗi
```

Chuyển secret ra khỏi Git mới xử lý một nguồn bản sao. Nếu pipeline lấy secret rồi ghi nguyên giá trị vào `deployment-rendered.yaml` và tải file đó làm artifact có quyền đọc rộng, ranh giới bảo vệ vẫn bị phá vỡ.

Với mỗi secret, cần biết nguồn có thẩm quyền, ai đọc được, nơi giá trị được materialize, thời gian tồn tại và cách thu hồi. Không nên có nhiều bản sao dài hạn mà không có chủ sở hữu.

## 4. Repository lưu tham chiếu và cấu trúc

Repository có thể lưu cấu hình không nhạy cảm, tên tham chiếu và schema cần thiết. Ví dụ một mảnh `keycloak.conf`:

```properties
hostname=https://sso.example.net
db-url-host=database.internal.example.net
db-username=keycloak_service
db-password=${DEPLOY_KEYCLOAK_DB_PASSWORD}
```

Giá trị `DEPLOY_KEYCLOAK_DB_PASSWORD` phải được runtime cấp từ nguồn quản trị. Không thay placeholder bằng password thật trước khi commit. Không dùng fallback chứa credential dùng chung để che lỗi thiếu secret.

Ví dụ Kubernetes chỉ tham chiếu Secret đã tồn tại:

```yaml
env:
  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-database-credentials
        key: password
```

Manifest trên không có giá trị password. Tuy nhiên, quyền đọc Secret và quyền chạy workload có thể truy cập Secret vẫn phải được quản trị. Một object Kubernetes Secret có `data` Base64 không tự trở thành tài liệu an toàn để commit công khai.

### File mẫu và ignore rule

File `.env.example` nên có tên biến cùng giá trị giả hoặc để trống có chú thích. File `.env` thực chứa secret cần nằm ngoài đường commit, có quyền phù hợp và được xử lý như dữ liệu nhạy cảm.

Ignore rule giúp giảm commit nhầm nhưng không xóa file đã được Git theo dõi, không ngăn mọi cách ép add và không thu hồi dữ liệu trong lịch sử. Kết hợp kiểm tra trước commit/push với quét repository và quy trình review.

### Nếu tổ chức dùng cấu hình được mã hóa

Có thể quản lý ciphertext trong repository theo một quy trình đã thiết kế, nhưng khóa giải mã và quyền giải mã phải được tách và kiểm soát. Cần biết ai có thể lấy cả ciphertext lẫn khóa, nơi pipeline tạo plaintext và các artifact sau giải mã.

Một file đã mã hóa không làm những bản plaintext trước đây hoặc output sau giải mã biến mất. Không commit khóa giải mã cạnh file rồi coi secret đã được bảo vệ.

## 5. Tách build khỏi runtime secret của Keycloak

Build artifact nên chứa chương trình, provider/theme và những tùy chọn build không nhạy cảm. Mật khẩu database hoặc credential môi trường được cấp khi chạy, theo nguồn cấu hình được hỗ trợ.

Keycloak lưu build options dưới dạng văn bản rõ và hướng dẫn không đưa dữ liệu nhạy cảm vào build options, kể cả khi giá trị đầu vào đến từ keystore. [Keycloak — Optimized build configuration](https://www.keycloak.org/server/configuration#_creating_an_optimized_keycloak_build).

Một pipeline build Keycloak không cần quyền đọc mọi secret production chỉ vì artifact sau này sẽ chạy ở production. Tách quyền build, quyền lấy secret triển khai và quyền thay đổi realm giúp thu hẹp tác động nếu một job bị xâm phạm.

### Container image và build cache

Không đặt secret bằng `ARG`/`ENV` trong Dockerfile hoặc chép credential vào layer rồi xóa ở layer sau. Giá trị có thể còn trong metadata, layer hoặc cache. Docker cung cấp secret mount/SSH mount cho những credential thực sự cần trong một build instruction. [Docker — Build secrets](https://docs.docker.com/build/building/secrets).

Secret mount không ngăn một lệnh trong build tự in hoặc chép nội dung secret vào đầu ra. Phải kiểm tra lệnh tiêu thụ secret và các file được copy sang final image.

Nếu build chỉ cần đọc một kho artifact riêng, cấp credential đọc kho đó với phạm vi hẹp. Không cấp credential quản trị Keycloak thay cho credential tải dependency.

## 6. Cấp secret đúng phạm vi và đúng thời điểm

Một mô hình tốt tách các nhóm công việc:

| Nhóm công việc | Quyền secret phù hợp |
|---|---|
| Kiểm tra schema/lint cấu hình | Thường không cần secret thật |
| Build/test không tích hợp production | Credential thử hoặc quyền đọc artifact cần thiết |
| Kiểm thử tích hợp staging | Secret staging với phạm vi tương ứng |
| Triển khai production | Chỉ secret production và quyền triển khai cần thiết |
| Quản trị realm tự động | Danh tính riêng, quyền tài nguyên đủ cho tác vụ |
| Bootstrap hoặc recovery | Credential tạm theo quy trình riêng |

Cấp secret ở mức job/step hoặc workload nhỏ nhất nền tảng hỗ trợ. Không khai báo toàn bộ secret production ở phạm vi mọi job trong workflow nếu chỉ một bước cần dùng.

Sau khi secret được cấp vào một tiến trình, mọi mã chạy trong phạm vi có thể đọc nó đều trở thành một phần ranh giới tin cậy. Masking không ngăn mã độc gửi secret đến một endpoint ngoài.

### Danh tính workload và token ngắn hạn

Nếu secret manager hoặc hệ thống triển khai hỗ trợ federation với CI, có thể dùng danh tính job để lấy quyền ngắn hạn thay vì lưu một credential dài hạn dùng chung. Trust policy cần ràng buộc đúng issuer, audience, repository/workflow/environment và những claim phù hợp.

GitHub Actions là một ví dụ có hỗ trợ OIDC để workflow trao đổi danh tính với hệ thống đích đã thiết lập trust. Khả năng và claim phải được đối chiếu với cấu hình thực tế. [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).

Token OIDC của CI không tự trở thành token quản trị Keycloak. Nếu muốn tích hợp, cần cấu hình xác thực và phân quyền được hỗ trợ ở từng bên; không chỉ bật một quyền workflow rồi mặc định có quyền admin.

## 7. Không để command line và shell tracing làm lộ giá trị

Secret có thể xuất hiện trong log khi shell chạy tracing, công cụ in lệnh hoặc tham số được ghi nhận bởi hệ thống quản lý tiến trình. Quote đúng giúp bảo toàn giá trị nhưng không tự giữ bí mật một tham số đã đưa lên command line.

Ưu tiên cơ chế công cụ hỗ trợ như environment có phạm vi hẹp, stdin, file tạm được bảo vệ hoặc SDK đọc trực tiếp trong bộ nhớ. Mỗi cơ chế vẫn có rủi ro riêng; cần kiểm tra hành vi log và lỗi.

Ví dụ wrapper runtime Bash chỉ kiểm tra sự tồn tại của secret rồi khởi chạy Keycloak:

```bash
set +x

if [ -z "${KC_DB_PASSWORD:-}" ]; then
  printf '%s\n' 'Missing required database credential' >&2
  exit 1
fi

exec /opt/keycloak/bin/kc.sh start --optimized
```

Ví dụ giả định runtime đã cấp `KC_DB_PASSWORD`, artifact và cấu hình khác đã chuẩn bị. Nó không ghi giá trị ra output và không truyền password bằng tham số. Tuy vậy, environment và bộ nhớ tiến trình vẫn cần bảo vệ; `set +x` không kiểm soát được mọi log do công cụ con tạo ra.

Không dùng các lệnh dump toàn bộ environment, trace HTTP có Authorization header hoặc in command đầy đủ như cách debug mặc định. Khi điều tra, chỉ xuất tập trường không nhạy cảm đã được phép.

## 8. API response, output và token phát sinh cũng là secret

Một tác vụ tạo client hoặc đổi credential có thể nhận response chứa secret mới. Một tác vụ lấy access token nhận JSON có token. Nếu bước tiếp theo chỉ cần một giá trị, không cần in toàn bộ response lên log để truyền dữ liệu giữa các bước.

Nguyên tắc xử lý:

- Parse response trong bộ nhớ hoặc vùng tạm có quyền hẹp.
- Chuyển giá trị đến kho hoặc tiến trình đích theo cơ chế có kiểm soát.
- Chỉ log client ID, change ID hoặc kết quả không nhạy cảm cần thiết.
- Xử lý lỗi mà không đính kèm nguyên request/response có credential.
- Cấp vòng đời và chính sách thu hồi cho token/secret mới sinh.

Các hệ thống output, summary, annotation hoặc thông báo trạng thái của CI không mặc định là secret store. Không đưa token vào output để người vận hành copy, hoặc lưu client secret trong một job summary như kết quả triển khai.

### Bí mật mới sinh phải được bảo vệ ngay

Một token do job tạo chưa chắc nằm trong danh sách masking của runner. Giá trị Base64, URL-encoded hoặc JWT được ký từ secret cũng có thể là dữ liệu nhạy cảm mới.

Nếu dùng cơ chế đăng ký mask động, thực hiện trước mọi khả năng ghi log và kiểm tra hành vi của nền tảng. Đây là lớp phòng ngừa bổ sung; thiết kế chính vẫn là không in giá trị.

## 9. Masking không phải ranh giới bảo mật đầy đủ

Masking thường dựa vào nhận dạng giá trị đã đăng ký. Nó có thể không che được một biến đổi, một phần chuỗi, một giá trị mới sinh hoặc một secret nằm trong dữ liệu có cấu trúc theo cách khác.

GitHub lưu ý redaction tự động không được bảo đảm khi secret bị biến đổi; JSON/XML/YAML chứa nhiều secret có thể làm giảm hiệu quả khớp giá trị. Tài liệu cũng khuyến nghị kiểm tra cả log thành công và lỗi. [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

| Biện pháp | Tác dụng | Giới hạn |
|---|---|---|
| Mask giá trị đã biết | Giảm khả năng hiện nguyên chuỗi trên log | Không chặn mã đọc hoặc gửi secret ra ngoài |
| `set +x` | Tắt shell xtrace ở phạm vi shell đó | Công cụ con vẫn có thể tự log |
| Log field được phép | Giảm dữ liệu đưa ra ngay từ đầu | Cần duy trì schema và kiểm tra nhánh lỗi |
| Job secret store | Bảo vệ nguồn cấp và quyền truy cập theo nền tảng | Secret đã inject vẫn tồn tại tại runner |
| Token ngắn hạn | Giảm thời gian sử dụng credential bị sao chép | Vẫn có thể bị lạm dụng trong thời gian còn hiệu lực |

Không thử khả năng mask bằng cách in secret production. Dùng một giá trị thử không cấp quyền thật trong môi trường kiểm thử để xác minh cơ chế log.

## 10. Artifact, cache và IaC state cần chính sách riêng

### Artifact và cache

Những file có thể chứa secret gồm cấu hình sau render, realm export, response API, file credential, support bundle, kubeconfig hoặc file kết nối. Không dùng wildcard tải toàn bộ workspace lên artifact vì dễ mang theo các file này.

Artifact hợp lệ cần có danh sách file được phép, phân loại dữ liệu, quyền đọc và retention. Cache phục vụ tăng tốc build không phải chỗ giữ credential qua nhiều job hoặc nhiều nhánh.

Một bước cleanup cuối job không bảo đảm đã xóa bản trong cache, snapshot runner hoặc artifact từng được tải lên. Cần phòng ngừa tạo bản sao và quản trị từng nơi lưu.

### State và plan của công cụ hạ tầng

Một provider quản lý Keycloak có thể nhận hoặc giữ client secret trong state/plan tùy schema và tính năng công cụ. Nhãn `sensitive` có thể che UI/CLI nhưng không tự bảo đảm giá trị không được lưu.

Terraform mô tả state và plan có thể chứa dữ liệu nhạy cảm; cần bảo vệ backend, quyền truy cập và dữ liệu trên đĩa. Một số khả năng ephemeral hoặc write-only còn phụ thuộc phiên bản và provider. [Terraform — Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).

Không cam kết “secret không được persist” chỉ từ một flag ở template. Phải kiểm tra file/state thực tế trong môi trường thử và khả năng của provider đang dùng.

### Bằng chứng triển khai không cần chứa secret

Có thể lưu artifact digest, revision cấu hình, tên tham chiếu secret, ID phiên bản được phép hiển thị, mã thay đổi và kết quả kiểm thử. Không cần lưu giá trị credential hoặc toàn bộ response token để chứng minh triển khai thành công.

## 11. Bảo vệ runner và mã có quyền dùng secret

Khi một job có quyền đọc secret, script, action, plugin, dependency hook và runner chạy trong phạm vi đó đều cần được xem xét. Một action in log sạch vẫn có thể gửi secret ra ngoài qua mạng.

Thiết kế cần:

- Tách job xử lý mã không tin cậy khỏi job có credential production.
- Review thay đổi workflow và script triển khai như thay đổi có quyền cao.
- Khóa phiên bản dependency/action theo định danh phù hợp, kiểm tra nguồn và phạm vi quyền.
- Giới hạn repository/environment có thể yêu cầu secret.
- Hạn chế egress của runner theo nhu cầu triển khai nếu hạ tầng hỗ trợ.
- Kiểm soát runner tự quản, workspace và credential còn sót giữa các job.

Không chạy mã từ pull request chưa được tin cậy trong một context có secret production chỉ để thuận tiện kiểm thử. Việc một event chạy theo quyền cao hoặc một job được phép checkout mã không tự chứng minh mã đó an toàn.

### Credential quản trị riêng cho automation

Automation cần một danh tính riêng với quyền đủ cho nhiệm vụ, tách theo môi trường. Không dùng tài khoản quản trị cá nhân hoặc một credential master realm toàn quyền cho mọi pipeline.

Với mỗi credential, ghi chủ sở hữu, mục đích, tài nguyên được quản lý, thời hạn và quy trình thu hồi. Nếu một job chỉ cập nhật client thử ở staging, quyền đó không nên đồng thời cho phép thay authentication flow production.

## 12. Credential bootstrap và recovery phải có vòng đời ngắn

Keycloak có các phương thức tạo tài khoản admin tạm để bootstrap hoặc recovery. Tài liệu xác định các tài khoản này chỉ cần tồn tại trong thời gian cần thiết và phải được xóa thủ công sau khi có quyền quản trị an toàn hơn. Các biến bootstrap lúc startup không phải cơ chế đổi lại password của tài khoản đã có trên mọi lần restart. [Keycloak — Bootstrapping and recovering admin access](https://www.keycloak.org/server/bootstrap-admin-recovery).

Với pipeline bootstrap:

1. Tạo/cấp credential tạm qua nguồn được quản trị.
2. Chỉ cho job đúng mục đích lấy giá trị.
3. Thiết lập quyền quản trị lâu dài theo quy trình đã chọn.
4. Xác minh truy cập quản trị mới.
5. Xóa tài khoản tạm và thu hồi nguồn cấp không còn cần.
6. Giữ audit không chứa credential.

Không để password bootstrap trong manifest vì “chỉ dùng một lần”. Giá trị và tài khoản có thể còn tồn tại lâu hơn dự kiến nếu bước cuối chưa được thực hiện hoặc job bị lỗi giữa chừng.

## 13. Kiểm thử để tìm rò rỉ ở cả nhánh thành công và lỗi

Dùng secret thử không truy cập dữ liệu thật, có định dạng đủ giống cách pipeline xử lý. Sau mỗi tình huống, kiểm tra nơi lưu dữ liệu bằng công cụ chạy trong vùng có quyền phù hợp; kết quả báo cáo không được in lại giá trị phát hiện.

| Tình huống thử | Nơi cần kiểm tra |
|---|---|
| Job thành công | Log, summary, artifact, file render và cache |
| Secret bị thiếu | Thông báo lỗi chỉ nêu thiếu trường, không dump môi trường |
| API trả lỗi | Request/response debug không chứa token, password hoặc header Authorization |
| Response sai định dạng | Parser không in nguyên body nhạy cảm khi lỗi |
| Công cụ bị timeout | File tạm, crash dump và output vẫn được bảo vệ |
| Secret có ký tự đặc biệt | Không bị biến đổi, cắt dòng hoặc xuất hiện qua shell expansion |
| Credential mới được tạo | Không lọt qua output giữa các step hoặc artifact |
| Cleanup không chạy vì job bị kill | Runner/workspace còn lại không để lộ dữ liệu ngoài phạm vi |

Quét repository cần bao phủ lịch sử theo mục đích kiểm tra; quét artifact cần nhìn artifact cuối được chia sẻ. Không chỉ quét template chưa được render.

Secret scanner có thể không nhận ra một client secret dạng ngẫu nhiên hoặc dữ liệu có tên field tùy chỉnh. Kết hợp kiểm tra schema, policy và rà soát đường dữ liệu. Bản thân scanner cũng phải được cấu hình để không đưa secret tìm thấy lên log/report không được bảo vệ.

## 14. Nếu secret đã xuất hiện trong repository hoặc output

Hạn chế tiếp tục truy cập và phát tán, đồng thời xác định credential đã lộ để thu hồi hoặc xoay. Không coi xóa một dòng log hoặc tạo commit xóa file là đã làm giá trị cũ mất tác dụng.

Các bước ứng phó cần xem xét:

1. Xác định secret, môi trường, phạm vi quyền và thời gian còn hiệu lực.
2. Thu hồi hoặc cấp lại credential theo thứ tự bảo đảm kiểm soát và phục hồi dịch vụ.
3. Cập nhật nơi tiêu thụ, xác nhận giá trị cũ không còn dùng được theo cơ chế liên quan.
4. Tìm bản sao trong history, artifact, cache, registry, runner và hệ thống hỗ trợ.
5. Giới hạn hoặc xóa dữ liệu lộ tại các nơi có quyền quản lý, bảo quản bằng chứng theo phạm vi cần thiết.
6. Kiểm tra log truy cập và thay đổi trái phép có thể xảy ra.
7. Sửa đường phát tán và kiểm thử lại trước khi dùng credential mới.

Token đã cấp, phiên đã tồn tại và private key bị lộ có thể cần biện pháp riêng. Đổi client secret không tự thu hồi mọi access token trước đó; cập nhật URL hoặc xóa log cũng không lấy lại dữ liệu đã bị sao chép.

Nếu phải làm sạch lịch sử Git, cần phối hợp các clone, branch, tag và dịch vụ lưu trữ. GitHub hướng dẫn ưu tiên thu hồi/xoay secret trước; xóa lịch sử không thể thu hồi bản sao mà bên khác đã lấy. [GitHub Docs — Removing sensitive data](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).

## 15. Tiêu chí chấp nhận một đường triển khai

Một pipeline quản trị hoặc triển khai Keycloak cần chứng minh:

- Repository chỉ có cấu trúc, giá trị không nhạy cảm và tham chiếu được phép.
- Build không cần hoặc không nhận secret production ngoài nhu cầu có chủ đích.
- Secret được cấp đúng môi trường, đúng job và đúng danh tính có quyền hẹp.
- Command line, shell trace, HTTP debug và lỗi không phát giá trị ra output.
- Secret mới sinh được xử lý với cùng mức bảo vệ như secret đầu vào.
- Artifact/cache/image/state có quyền, retention và phạm vi dữ liệu rõ ràng.
- Mã và runner có quyền đọc secret được bảo vệ trước mã không tin cậy.
- Có kiểm thử nhánh lỗi và quy trình thu hồi đã được kiểm chứng.

Giữ bí mật ngoài kho cấu hình và output CI/CD là kiểm soát toàn bộ đường dữ liệu, từ nguồn cấp đến nơi sử dụng và các bản sao trung gian. Khi pipeline chỉ xuất bằng chứng cần thiết và giá trị secret chỉ đến đúng tiến trình cần nó, tự động hóa Keycloak vẫn có thể tái lập, kiểm tra và vận hành mà không biến log hay artifact thành kho credential ngoài ý muốn.
