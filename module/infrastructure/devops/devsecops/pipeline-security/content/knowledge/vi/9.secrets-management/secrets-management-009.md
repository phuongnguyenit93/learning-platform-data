# Luân chuyển, hết hạn và thu hồi thông tin xác thực

Thông tin xác thực trong pipeline CI/CD thường cấp quyền truy cập repository, registry, cloud, dịch vụ ký, cơ sở dữ liệu hoặc môi trường triển khai. Một token hay khóa bị lộ có thể tiếp tục bị sử dụng cho đến khi hết hạn hoặc bị thu hồi. Vì vậy, quản lý secret không kết thúc ở việc lưu giá trị trong secret manager: nhóm phải biết credential nào đang tồn tại, ai hoặc job nào sử dụng nó, khi nào cần thay mới, cách chuyển consumer sang giá trị mới và cách vô hiệu hóa nhanh khi có sự cố.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, luân chuyển (rotation), hết hạn (expiration) và thu hồi (revocation) là ba hoạt động liên quan nhưng khác nhau. Luân chuyển thay credential cũ bằng credential mới theo kế hoạch; hết hạn giới hạn thời gian credential có hiệu lực; thu hồi chặn credential hoặc quyền trước thời hạn khi không còn được phép sử dụng hoặc có nguy cơ bị lộ. Một quy trình tốt phải kiểm chứng được việc chuyển đổi đã hoàn tất, tránh gián đoạn phát hành và bảo đảm credential cũ thực sự không còn truy cập được.

## 1. Phân biệt luân chuyển, hết hạn và thu hồi

| Hoạt động | Mục đích | Khi nào thực hiện? | Bằng chứng hoàn tất |
|---|---|---|---|
| Luân chuyển (rotation) | Thay credential hiện tại bằng giá trị hoặc khóa mới | Theo lịch, khi thay đổi nhân sự/hệ thống, hoặc theo chính sách | Consumer dùng credential mới; credential cũ đã bị vô hiệu hóa |
| Hết hạn (expiration) | Giới hạn thời gian credential được chấp nhận | Theo TTL, ngày hết hạn của token/chứng thư hoặc chính sách | Credential hết hạn bị từ chối; consumer đã gia hạn hoặc chuyển sang credential mới |
| Thu hồi (revocation) | Chặn credential, token, certificate hoặc quyền trước khi hết hạn | Khi nghi ngờ lộ, sai phạm vi, tài khoản rời tổ chức hoặc thay đổi khẩn cấp | Dịch vụ nhận từ chối credential cũ và audit log ghi nhận quyết định |

Ba hoạt động không thay thế nhau. Xóa một secret khỏi CI secret store không thu hồi bản sao đã được job đọc trước đó. Chờ token hết hạn không đủ nhanh nếu token có TTL dài hoặc có thể được dùng từ nhiều hệ thống. Tạo một secret mới cũng chưa hoàn tất rotation nếu consumer vẫn dùng giá trị cũ.

Một credential được xem là đã thay thế an toàn khi:

1. Giá trị mới được tạo từ nguồn tin cậy và có quyền đúng phạm vi.
2. Các consumer được chuyển sang giá trị mới và xác minh hoạt động.
3. Credential cũ bị vô hiệu hóa tại hệ thống phát hành hoặc hệ thống nhận.
4. Các bản sao, phiên sử dụng và quyền liên quan được rà soát.
5. Audit record cho biết ai hoặc workload nào thực hiện, thời điểm nào và kết quả ra sao.

## 2. Lập danh mục credential và xác định owner

Không thể luân chuyển đúng hạn nếu tổ chức không biết credential nào tồn tại hoặc pipeline nào đang phụ thuộc vào chúng. Bắt đầu bằng danh mục tập trung, có chủ sở hữu và mối liên hệ đến consumer.

Các loại credential thường gặp:

| Loại | Ví dụ trong pipeline | Thuộc tính cần theo dõi |
|---|---|---|
| Token repository | Token đọc source, ghi release hoặc quản lý webhook | Owner, repository scope, permission, ngày tạo, hạn dùng và consumer |
| Credential registry | Token publish package hoặc container image | Registry/namespace, quyền push/pull, package và job sử dụng |
| Cloud credential | Access key, service principal hoặc workload role | Account/project, role, resource scope, trust policy và TTL |
| Secret ứng dụng | Mật khẩu database, API key, client secret | Dịch vụ nhận, môi trường, consumer, thời hạn và phương án đổi |
| Certificate | TLS client certificate, certificate ký hoặc xác thực | Subject, issuer, serial, ngày hết hạn, private key owner và trust chain |
| Khóa ký | Khóa ký package, image hoặc artifact | Key ID, thuật toán, dịch vụ ký, policy sử dụng và khóa xác minh tương ứng |
| Webhook secret | Shared secret xác thực webhook | Sender, endpoint, cách hỗ trợ nhiều secret và quy trình cập nhật |
| Token tạm thời | OIDC token hoặc credential sau federation | Issuer, audience, subject, TTL và role được cấp |

Mỗi bản ghi nên có ít nhất: ID định danh, loại credential, owner chịu trách nhiệm, hệ thống phát hành, hệ thống nhận, consumer/repository/job, môi trường, quyền, ngày tạo, ngày hết hạn hoặc lịch rotation, cách thu hồi và liên kết đến quy trình xử lý.

Không lưu giá trị secret thô trong danh mục. Danh mục chỉ giữ metadata và tham chiếu an toàn đến secret manager hoặc hệ thống quản lý identity. Quyền đọc danh mục cũng cần được kiểm soát nếu metadata có thể tiết lộ kiến trúc, tài khoản hoặc đường truy cập nội bộ.

### 2.1. Lập bản đồ phụ thuộc

Một credential có thể được dùng bởi nhiều workflow, runner, ứng dụng hoặc môi trường. Trước khi thay đổi, xác định:

- Job nào lấy secret và ở bước nào?
- Secret được đọc trực tiếp từ CI platform hay được lấy qua secret manager?
- Có script, action, container image hoặc service nào lưu bản sao không?
- Có connection pool, tiến trình nền hoặc session nào tiếp tục dùng credential cũ không?
- Credential có được nhúng vào artifact, cache, log hoặc file cấu hình không?
- Dịch vụ nhận có hỗ trợ hai credential đồng thời trong giai đoạn chuyển đổi không?

Mối quan hệ consumer–credential cần được cập nhật khi workflow hoặc ứng dụng thay đổi. Nếu chỉ có danh sách secret mà không có consumer, việc rotation có thể làm hỏng một tác vụ ít được sử dụng nhưng vẫn phụ thuộc vào credential cũ.

## 3. Thiết kế chính sách thời hạn

Thời hạn nên phản ánh mức độ nhạy cảm, khả năng thay thế, cách credential được sử dụng và tác động nếu bị lộ. Không nên đặt một TTL chung cho mọi loại credential.

Các nguyên tắc:

- Ưu tiên token ngắn hạn được cấp theo từng job thay cho khóa tĩnh tồn tại lâu.
- Giới hạn quyền và thời hạn độc lập; TTL ngắn không bù được quyền quá rộng.
- Không tạo credential không có owner hoặc không có quy trình gia hạn/thu hồi.
- Cảnh báo trước ngày hết hạn đủ lâu để consumer có thể chuyển đổi và kiểm thử.
- Từ chối credential hết hạn ở phía dịch vụ nhận; không chỉ dựa vào quy trình xóa secret tại CI.
- Dùng đồng bộ thời gian cho runner và hệ thống xác minh để tránh lỗi do clock skew.
- Có quy trình khẩn cấp khi credential phải bị thu hồi trước lịch.

Với token ngắn hạn, thời hạn hiệu lực nên đủ cho công việc cần làm và không dài hơn đáng kể so với thời gian job. Với certificate hoặc khóa ký, chính sách cần tính đến thời gian phân phối trust bundle, xác minh chữ ký của artifact cũ và khả năng chuyển đổi consumer.

### 3.1. Hết hạn phải được thực thi ở phía nhận

Một trường ngày hết hạn trong danh mục hoặc secret manager chỉ là metadata nếu dịch vụ nhận vẫn chấp nhận credential. Dịch vụ xác thực cần kiểm tra expiration, trạng thái thu hồi và policy liên quan.

Đối với JWT/OIDC token, kiểm tra các claim thời gian như exp và nbf, đồng thời áp dụng clock skew nhỏ theo chính sách. Đối với certificate, kiểm tra thời hạn chứng thư, chuỗi tin cậy và trạng thái thu hồi theo cơ chế của hệ thống. Với API key hoặc mật khẩu không có hạn dùng tích hợp, cần quản lý vòng đời ở hệ thống phát hành: tạo giá trị mới, vô hiệu hóa giá trị cũ và có thể áp dụng policy thời hạn ở gateway hoặc secret manager.

Không gia hạn vô hạn một credential tĩnh chỉ vì một consumer chưa được cập nhật. Nếu chưa thể chuyển đổi, cần ghi nhận ngoại lệ, owner, phạm vi, biện pháp giảm thiểu và ngày kết thúc rõ ràng.

## 4. Quy trình rotation có kiểm soát

Rotation theo kế hoạch nên được thực hiện như một thay đổi vận hành có thể kiểm tra và khôi phục. Một quy trình tổng quát gồm:

1. **Chuẩn bị:** xác định credential, owner, consumer, quyền, thời hạn, dịch vụ nhận và cửa sổ thay đổi.
2. **Tạo mới:** tạo credential mới tại hệ thống phát hành; cấp đúng scope và TTL; lưu trực tiếp vào secret manager.
3. **Phân phối:** cập nhật tham chiếu secret cho consumer hoặc cấu hình identity federation; tránh gửi giá trị qua ticket, chat hoặc log.
4. **Chuyển đổi:** triển khai consumer dùng credential mới theo từng nhóm hoặc môi trường.
5. **Xác minh:** chạy thao tác kiểm tra thực tế, xem audit log và xác nhận không còn consumer dùng credential cũ.
6. **Thu hồi giá trị cũ:** disable/revoke tại hệ thống phát hành hoặc dịch vụ nhận; không chỉ xóa bản sao trong CI.
7. **Dọn dẹp:** loại bỏ bản sao không cần thiết, cache/config cũ và cập nhật danh mục.
8. **Đóng thay đổi:** lưu người thực hiện, thời điểm, kết quả, credential ID mới và bằng chứng thu hồi.

~~~mermaid
flowchart TD
    A["Lập danh mục và consumer"] --> B["Tạo credential mới"]
    B --> C["Lưu trong secret manager"]
    C --> D["Chuyển consumer sang bản mới"]
    D --> E{"Kiểm tra truy cập thành công?"}
    E -->|Không| F["Dừng rollout / xử lý lỗi"]
    F --> D
    E -->|Có| G["Xác nhận không còn consumer dùng bản cũ"]
    G --> H["Thu hồi credential cũ"]
    H --> I["Kiểm tra bị từ chối và cập nhật audit"]
~~~

### 4.1. Chuyển đổi không gián đoạn

Một số hệ thống cho phép hai credential cùng hợp lệ trong thời gian ngắn. Khi đó, có thể:

- Tạo credential mới trong khi credential cũ vẫn hoạt động.
- Cập nhật một consumer canary và kiểm tra.
- Chuyển các consumer còn lại theo nhóm.
- Theo dõi lỗi xác thực và hoạt động sử dụng credential cũ.
- Thu hồi credential cũ ngay sau khi xác nhận chuyển đổi.

Khoảng thời gian chấp nhận đồng thời phải được giới hạn và giám sát. Không để credential cũ hoạt động vô thời hạn chỉ để giữ khả năng rollback. Nếu có thể quay lại, rollback nên chuyển consumer sang một credential mới được tạo riêng, thay vì mở lại một credential đã nghi bị lộ.

Không phải hệ thống nào cũng hỗ trợ hai key đồng thời. Với database password, webhook secret hoặc certificate, cần kiểm tra khả năng cập nhật hai phía, reload connection và thời gian propagate trước khi chọn trình tự. Nếu chỉ hỗ trợ một giá trị, có thể cần cửa sổ bảo trì hoặc cơ chế chuyển đổi có điều phối.

### 4.2. Ví dụ luân chuyển bằng secret manager

Ví dụ shell dưới đây chỉ minh họa cách consumer lấy secret theo tên tham chiếu từ secret manager. Các lệnh secret-manager là placeholder cho công cụ của tổ chức; không đưa giá trị secret vào đối số hoặc output.

~~~bash
# Lấy credential theo tham chiếu được cấp cho job.
# Công cụ cần ghi giá trị vào file tạm có quyền truy cập giới hạn,
# hoặc cung cấp qua cơ chế an toàn được nền tảng hỗ trợ.
umask 077
secret-manager read \
  --name "production/deployer/current" \
  --output-file "$RUNNER_TEMP/deployer-credential"

# Tiến trình deploy đọc file từ đường dẫn được bảo vệ.
./ci/deploy.sh --credential-file "$RUNNER_TEMP/deployer-credential"

# Xóa file tạm sau khi công việc hoàn tất.
trap 'rm -f "$RUNNER_TEMP/deployer-credential"' EXIT
~~~

Đây là minh họa về luồng tham chiếu, không phải lệnh dùng chung cho mọi nền tảng. Trên Windows runner, dùng cơ chế file/ACL phù hợp; trên Linux, bảo đảm quyền file và workspace. Cần xử lý dọn dẹp trong khối cleanup/finally của runner và nhớ rằng xóa file không thay thế việc thu hồi credential ở hệ thống phát hành.

Nếu công cụ secret manager trả secret qua stdout, phải bảo đảm stdout không bị lưu vào log. Tránh bật shell tracing, debug dump, echo biến môi trường hoặc đưa secret vào command-line argument vì các kênh này có thể làm lộ giá trị.

## 5. Luân chuyển theo từng loại credential

### 5.1. API key và token registry

Tạo key mới với đúng namespace và quyền cần thiết. Cập nhật CI secret reference hoặc secret manager version; kiểm tra thao tác pull/push phù hợp; theo dõi audit log của registry; sau đó disable key cũ. Nếu registry hỗ trợ token theo project hoặc package, không dùng token toàn tổ chức cho một pipeline.

Với token cá nhân, ưu tiên thay bằng bot identity hoặc workload identity. Khi người sở hữu token rời tổ chức hoặc thay đổi trách nhiệm, cần rà soát token họ tạo và consumer đang sử dụng, không chỉ khóa tài khoản người dùng.

### 5.2. Cloud access key và workload identity

Nếu cloud provider hỗ trợ OIDC federation, chuyển từ access key tĩnh sang credential ngắn hạn. Giới hạn trust policy theo issuer, audience, repository/project, branch/tag, workflow và environment. Chỉ job cần quyền mới được cấp OIDC permission.

Nếu phải giữ access key tĩnh, tạo key mới, cấp scope hẹp, cập nhật consumer, xác minh hoạt động và vô hiệu hóa key cũ. Theo dõi cả API call sau khi rotation để phát hiện key cũ còn được sử dụng. Không để key mới có quyền rộng hơn chỉ vì cần tránh gián đoạn.

### 5.3. Mật khẩu database và secret ứng dụng

Rotation có thể ảnh hưởng đến connection pool và tiến trình chạy dài. Xác định cách ứng dụng nạp lại secret, có cần restart hoặc drain connection không, và liệu database hỗ trợ nhiều credential cùng lúc. Thực hiện trong môi trường staging trước; kiểm tra connection mới và cũ; thu hồi mật khẩu cũ khi mọi consumer đã chuyển.

Với ứng dụng hỗ trợ secret version, dùng alias như current trỏ đến version đang hoạt động, nhưng lưu version ID cụ thể trong audit. Không để một alias bị thay đổi mà không ghi nhận phiên bản nào đã được consumer sử dụng.

### 5.4. Certificate và private key

Certificate rotation cần phối hợp giữa bên phát hành, bên tin cậy và consumer. Tạo key pair mới; yêu cầu certificate; phân phối chain hoặc trust bundle; cập nhật service; kiểm tra handshake; rồi thu hồi certificate cũ khi phù hợp.

Với TLS, có thể cần giai đoạn overlap để các bên cùng tin cậy chain mới. Theo dõi notBefore, notAfter, serial number và trạng thái thu hồi. Không chia sẻ private key giữa nhiều workload nếu có thể tạo danh tính riêng.

### 5.5. Khóa ký artifact

Khóa ký có tác động lớn vì chữ ký được dùng để xác minh nguồn gốc và tính toàn vẹn của package, image hoặc release. Ưu tiên dịch vụ ký hoặc HSM/KMS để private key không xuất hiện trong workspace runner.

Khi đổi khóa:

- Tạo key ID mới và cập nhật policy cho phép ký.
- Xác minh consumer có thể tin cậy public key hoặc certificate mới.
- Ghi lại key ID, thuật toán, thời điểm ký và artifact digest.
- Duy trì khả năng xác minh chữ ký của artifact cũ theo chính sách lưu trữ.
- Ngừng cấp quyền ký bằng key cũ và thu hồi nếu bị lộ.
- Không xóa public key cũ khỏi trust store nếu còn cần xác minh release hợp lệ trước đó; phân biệt ngừng ký mới với ngừng tin cậy chữ ký lịch sử.

## 6. Thu hồi khẩn cấp khi credential bị lộ

Khi có dấu hiệu lộ credential, ưu tiên chặn khả năng tiếp tục sử dụng. Quy trình ứng phó cần được chuẩn bị trước và có thể thực hiện ngoài lịch rotation thông thường.

1. **Xác định phạm vi:** credential ID, owner, quyền, hệ thống phát hành, consumer, tài nguyên và thời điểm có thể bị lộ.
2. **Ngăn sử dụng tiếp:** revoke token/key, disable service account hoặc role binding, chặn workload subject hoặc thu hẹp trust policy.
3. **Vô hiệu hóa phiên liên quan:** revoke session/refresh token nếu hệ thống hỗ trợ; dừng job và runner có thể giữ credential.
4. **Xoay vòng bí mật liên quan:** nếu một credential có thể đọc secret khác, đánh giá và thay các credential có nguy cơ bị truy cập.
5. **Điều tra hành động:** kiểm tra CI audit, identity provider, cloud, registry, network, log và artifact.
6. **Khôi phục:** cấp credential mới từ nguồn tin cậy, cập nhật consumer và xác minh thao tác hợp lệ.
7. **Theo dõi:** cảnh báo việc sử dụng credential cũ, token exchange bất thường hoặc hành động trên tài nguyên sau thời điểm revoke.

Nếu không thể thu hồi ngay vì hệ thống phụ thuộc, cần có quyết định rủi ro được ghi nhận, giới hạn network/resource, tắt chức năng nhạy cảm và đặt thời hạn xử lý ngắn. Không coi việc xóa secret khỏi repository hoặc CI setting là containment hoàn chỉnh.

## 7. Hiểu giới hạn của thu hồi token và certificate

Thu hồi không phải lúc nào cũng có hiệu lực tức thời trên mọi thành phần:

- **JWT tự chứa:** dịch vụ có thể xác minh chữ ký và thời hạn mà không gọi issuer mỗi lần. Một JWT đã phát hành có thể còn dùng được đến exp nếu dịch vụ không có cơ chế denylist hoặc introspection.
- **Credential sau token exchange:** cần thu hồi session/credential tại cloud provider hoặc giảm quyền role; thu hồi OIDC trust policy chỉ ngăn lần exchange mới và không nhất thiết vô hiệu hóa credential đã cấp.
- **Certificate:** cần cơ chế kiểm tra CRL/OCSP hoặc trust store được cập nhật; consumer có thể cache trạng thái.
- **API key/password:** hệ thống phát hành phải disable hoặc xóa key/password cũ; cần kiểm tra replica, cache và session đã xác thực.
- **Connection đang mở:** database hoặc service có thể giữ session hiện hữu sau khi mật khẩu đã đổi; cần terminate hoặc drain session theo chính sách.

Vì vậy, runbook phải nêu rõ nơi thu hồi, thời gian propagate dự kiến, cách xác minh từ chối và cách xử lý session đã tồn tại. TTL ngắn giúp giảm cửa sổ sử dụng khi không thể revoke tức thời.

## 8. Phát hiện rotation thất bại hoặc credential cũ còn hoạt động

Theo dõi các chỉ báo:

- Credential gần hết hạn nhưng vẫn có consumer chưa chuyển.
- Một consumer tiếp tục xác thực bằng key ID hoặc secret version cũ sau thời điểm thu hồi.
- Credential mới có quyền rộng hơn credential cũ hoặc được sử dụng từ nguồn ngoài dự kiến.
- Tỷ lệ lỗi xác thực tăng sau khi cập nhật secret reference.
- Job dùng secret từ version không được phê duyệt hoặc từ môi trường sai.
- Token được sử dụng sau khi job kết thúc hoặc từ runner không liên quan.
- Certificate sắp hết hạn, chain không được cập nhật hoặc handshake lỗi.
- Key ký cũ tiếp tục tạo chữ ký sau thời điểm ngừng sử dụng.

Alert nên chỉ rõ credential ID, owner, consumer, môi trường, ngày hết hạn và hành động tiếp theo. Không đưa giá trị bí mật vào nội dung cảnh báo. Đối với credential cũ, phân biệt lần sử dụng hợp lệ do session còn tồn tại với lần sử dụng mới đáng ngờ; dùng request ID, principal và timestamp để điều tra.

## 9. Tự động hóa và kiểm soát ngoại lệ

Rotation có thể được tự động hóa khi hệ thống phát hành, secret manager và consumer hỗ trợ API hoặc versioned secret. Tự động hóa cần có:

- Lịch hoặc trigger theo ngày hết hạn và chính sách rủi ro.
- Tạo credential mới với quyền được xác định trước.
- Cập nhật secret version hoặc workload binding.
- Kiểm tra kết nối và hành động thực tế bằng canary.
- Chuyển consumer theo nhóm và theo dõi lỗi.
- Thu hồi credential cũ sau khi điều kiện hoàn tất đạt.
- Ghi audit event và cập nhật danh mục.
- Cơ chế dừng/rollback có giới hạn nếu bước xác minh thất bại.

Không tự động thu hồi chỉ dựa vào việc secret mới đã được tạo. Cần bằng chứng consumer đã dùng bản mới và không còn hoạt động hợp lệ bằng bản cũ. Với thao tác production hoặc khóa ký, có thể yêu cầu phê duyệt con người trước bước revoke cuối cùng.

Ngoại lệ phải có owner, lý do, credential cụ thể, phạm vi quyền, biện pháp giảm thiểu và ngày hết hạn. Cảnh báo ngoại lệ sắp hết hạn và yêu cầu gia hạn có phê duyệt; không để ngoại lệ trở thành cấu hình vĩnh viễn.

## 10. Kiểm thử quy trình rotation và revocation

Một quy trình chỉ được xem là sẵn sàng khi đã được diễn tập. Thử nghiệm nên diễn ra trong môi trường không ảnh hưởng production trước khi áp dụng rộng.

Các tình huống cần kiểm tra:

1. Tạo credential mới và chuyển một consumer canary.
2. Consumer chuyển sang secret version mới mà không ghi giá trị ra log.
3. Credential cũ bị revoke và yêu cầu mới bằng credential cũ bị từ chối.
4. Token đã phát hành trước đó được xử lý đúng theo TTL và cơ chế revoke của hệ thống.
5. Session hoặc connection đang mở được terminate/drain khi policy yêu cầu.
6. Job thất bại giữa chừng không để cả credential mới lẫn cũ ở trạng thái không rõ.
7. Audit log liên kết được thay đổi với người thực hiện, job, credential ID và kết quả.
8. Có thể khôi phục dịch vụ bằng credential mới mà không tái kích hoạt credential đã bị lộ.

Đo thời gian từ lúc phát hiện đến khi credential bị chặn, thời gian chuyển consumer và thời gian xác minh. Các chỉ số này giúp đánh giá khả năng ứng phó thay vì chỉ kiểm tra rằng một ticket rotation đã được đóng.

## 11. Checklist quản lý vòng đời credential

- [ ] Có danh mục credential với ID, owner, consumer, quyền và hệ thống nhận.
- [ ] Không lưu giá trị secret thô trong danh mục, ticket, chat hoặc log.
- [ ] Credential có thời hạn hoặc lịch rotation theo mức rủi ro.
- [ ] Dịch vụ nhận thực thi expiration và trạng thái thu hồi.
- [ ] Ưu tiên OIDC/workload identity và credential ngắn hạn khi nền tảng hỗ trợ.
- [ ] Rotation tạo giá trị mới, cập nhật consumer, xác minh và thu hồi giá trị cũ.
- [ ] Khoảng thời gian hai credential cùng hoạt động được giới hạn và giám sát.
- [ ] Có quy trình riêng cho API key, cloud key, database password, certificate và signing key.
- [ ] Có thể revoke khẩn cấp và xử lý session/token đã phát hành.
- [ ] Log xác nhận credential cũ bị từ chối mà không ghi giá trị bí mật.
- [ ] Ngoại lệ có owner, biện pháp giảm thiểu và ngày kết thúc.
- [ ] Quy trình rotation/revocation được diễn tập và có số liệu thời gian xử lý.

## Kết luận

Luân chuyển, hết hạn và thu hồi credential là các kiểm soát vòng đời phải được thực thi xuyên suốt pipeline và hệ thống nhận. Rotation chỉ hoàn tất khi consumer đã dùng credential mới và bản cũ bị vô hiệu hóa; expiration phải được kiểm tra tại dịch vụ nhận; revocation cần tính đến token, session, certificate và cache đã tồn tại. Danh mục có owner, bản đồ consumer, credential ngắn hạn, quy trình chuyển đổi có kiểm chứng và audit log giúp nhóm giảm cửa sổ rủi ro mà vẫn duy trì hoạt động build, publish và deploy ổn định.
