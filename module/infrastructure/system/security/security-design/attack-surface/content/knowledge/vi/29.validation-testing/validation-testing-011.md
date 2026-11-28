# Secret scan

## Bối cảnh

Secret là dữ liệu xác thực hoặc vật liệu mật mã cho phép một người hay workload truy cập tài nguyên: mật khẩu, API key, access token, refresh token, private key, chứng thư, webhook signing secret, connection string và credential của cloud. Nếu secret xuất hiện trong mã nguồn, lịch sử Git, file cấu hình, image container, artifact build, log CI/CD hoặc tài liệu chia sẻ, người có quyền đọc những nơi đó có thể chiếm quyền tương ứng.

Secret scanning là hoạt động tìm kiếm có hệ thống các giá trị có khả năng là secret trong repository, lịch sử phiên bản và những nơi lưu trữ liên quan. Mục tiêu là phát hiện sớm credential bị đưa nhầm vào tài sản phát triển hoặc vận hành, đánh giá mức độ phơi lộ, thu hồi hoặc luân chuyển secret và ngăn tái diễn.

Trong quản lý bề mặt tấn công, secret là một điểm nối giữa danh tính và tài nguyên. Một API key trong repository có thể tạo đường đi từ tài khoản nhà phát triển tới cloud project; một private key trong image có thể cho phép giả mạo dịch vụ; một token trong log có thể mở quyền truy cập tới dữ liệu. Vì vậy, kết quả scan cần được liên kết với owner, loại credential, phạm vi quyền, nơi xuất hiện và trạng thái còn hiệu lực.

## Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định các loại secret và vị trí thường bị lộ.
- Thiết kế phạm vi secret scan cho source, Git history, cấu hình, artifact và môi trường build.
- Chọn quy tắc phát hiện phù hợp và xử lý false positive có kiểm soát.
- Đánh giá mức rủi ro theo hiệu lực, quyền, phạm vi phơi lộ và khả năng khai thác.
- Tổ chức thu hồi hoặc luân chuyển credential, điều tra việc sử dụng và xử lý bản sao.
- Tích hợp secret scanning vào quy trình phát triển, CI/CD và quản lý vòng đời secret.

## 1. Secret là gì và vì sao cần quét?

Secret là giá trị cần được giữ bí mật vì nó chứng minh danh tính, cấp quyền hoặc cho phép giải mã. Các nhóm thường gặp:

| Nhóm | Ví dụ | Tác động khi bị lộ |
|---|---|---|
| Cloud credential | Access key, service account key, workload token | Truy cập tài nguyên, dữ liệu hoặc control plane |
| Source control token | Personal access token, deploy token, CI token | Đọc mã, sửa repository hoặc chạy pipeline |
| API credential | API key, bearer token, client secret | Gọi API dưới danh tính của ứng dụng |
| Database credential | Username/password, connection string | Đọc hoặc sửa dữ liệu |
| Private key và certificate | SSH private key, TLS private key, signing key | Giả mạo dịch vụ, giải mã hoặc ký dữ liệu |
| Application secret | Session signing key, encryption key, OAuth secret | Giả mạo phiên, giải mã dữ liệu hoặc chiếm luồng tích hợp |
| Webhook và integration secret | Signing secret, shared secret | Giả mạo sự kiện hoặc gọi dịch vụ tích hợp |
| Recovery material | Recovery code, seed MFA, backup key | Vượt qua hoặc khôi phục quyền truy cập |

Không phải mọi chuỗi dài hoặc giá trị có entropy cao đều là secret. ID, hash công khai, checksum và test fixture có thể trông giống credential. Ngược lại, secret có thể ngắn hoặc có cấu trúc dễ nhận diện. Cần kết hợp pattern, entropy, ngữ cảnh và xác minh với hệ thống phát hành credential.

Secret scan giúp phát hiện dấu vết nhưng không thay thế secret manager, chính sách cấp quyền, luân chuyển, thu hồi hoặc kiểm soát truy cập. Một kết quả scan sạch cũng không chứng minh tổ chức chưa từng làm lộ secret: công cụ có thể bỏ sót định dạng mới, repository chưa được quét hoặc credential được lưu ở nguồn ngoài phạm vi.

## 2. Xác định bề mặt cần quét

Không giới hạn scan ở thư mục source hiện tại. Secret có thể tồn tại trong nhiều lớp:

| Khu vực | Ví dụ nội dung | Điểm cần kiểm tra |
|---|---|---|
| Working tree | `.env`, YAML, JSON, XML, script, notebook | Giá trị nhạy cảm được hardcode hoặc copy từ môi trường |
| Git history | Commit cũ, branch, tag, merge request | Secret đã xóa khỏi phiên bản hiện tại nhưng còn trong lịch sử |
| Repository metadata | CI variables export, issue, snippet, release note | Token hoặc credential được dán vào trao đổi và metadata |
| CI/CD | Log job, cache, workspace, build parameter | Secret bị in ra, lưu artifact hoặc truyền qua command line |
| Artifact | Package, binary, source map, image, archive | File cấu hình hoặc secret được đóng gói vào bản build |
| Container và image | Layer, environment, build argument, history | Secret còn trong layer dù đã xóa ở layer sau |
| Infrastructure as Code | Terraform, Helm, Kubernetes manifest, template | Credential trong variable mặc định hoặc manifest |
| Documentation | Runbook, wiki export, sample config | Secret thật được dùng làm ví dụ hoặc hướng dẫn |
| Log và telemetry | Application log, trace, crash dump | Header, query string hoặc exception chứa token |
| Storage và backup | Object storage, snapshot, backup archive | Bản sao cũ còn chứa credential đã bị thay thế |

Ghi rõ repository, tổ chức, project, branch, tag, registry, artifact và môi trường nằm trong phạm vi. Với hệ thống của nhà cung cấp hoặc bên thứ ba, chỉ quét dữ liệu mà tổ chức có quyền truy cập và được phép xử lý. Không mở rộng scan sang repository công khai hoặc tenant của người khác khi chưa có ủy quyền.

## 3. Chuẩn bị dữ liệu và quyền quét

Trước khi chạy công cụ, xác định:

1. Owner của repository, pipeline, registry và secret manager.
2. Phạm vi branch, tag, commit history, submodule và repository mirror.
3. Định dạng file, kích thước giới hạn, file nhị phân và thư mục loại trừ có lý do.
4. Nơi lưu report, thời hạn giữ, người được đọc và cách che giá trị.
5. Cách xử lý khi phát hiện credential có quyền cao hoặc đã bị lộ ra ngoài.
6. Cách kiểm thử scanner bằng fixture giả để xác nhận quy tắc hoạt động.

Scanner cần quyền đọc tối thiểu đối với nội dung cần quét. Tránh cấp token quản trị toàn tổ chức nếu chỉ cần đọc một repository. Nếu công cụ cần credential để truy cập source control, lưu credential trong secret manager hoặc cơ chế tích hợp an toàn, không đặt token đó trong command history.

Ưu tiên chạy trên bản sao hoặc workspace được kiểm soát, giới hạn concurrency và tài nguyên để không ảnh hưởng hệ thống build. Report có thể chứa vị trí và một phần giá trị secret; bật chế độ redact nếu có, hạn chế quyền đọc và không đính kèm report thô vào ticket công khai.

## 4. Các kỹ thuật phát hiện

Một quy trình tốt thường kết hợp nhiều phương pháp:

### Pattern và signature

Tìm chuỗi có định dạng đã biết, như tiền tố API key, cấu trúc token, private key header hoặc connection string. Pattern thường có độ chính xác tốt với credential do nhà cung cấp phát hành, nhưng dễ bỏ sót định dạng tùy chỉnh hoặc secret đã được mã hóa.

### Entropy

Đánh giá độ ngẫu nhiên của chuỗi để tìm giá trị có khả năng là token hoặc khóa. Entropy cao có thể chỉ là ID, hash hoặc dữ liệu nén; entropy thấp không loại trừ mật khẩu yếu. Dùng entropy như tín hiệu bổ trợ, không phải kết luận độc lập.

### Ngữ cảnh và từ khóa

Tìm tên biến như `password`, `secret`, `token`, `private_key`, `client_secret`, `connection_string` hoặc trường cấu hình liên quan. Xem dòng xung quanh, tên file, loại resource và cách giá trị được sử dụng. Một biến tên `secret_example` có thể chứa placeholder; một trường `value` chung chung có thể chứa credential thật.

### Xác minh với nhà phát hành

Một số nền tảng hỗ trợ kiểm tra trạng thái credential hoặc nhận diện secret do họ phát hành. Chỉ dùng cơ chế xác minh chính thức trong phạm vi được phép và tránh gửi giá trị nhạy cảm tới dịch vụ ngoài chính sách. Không thử đăng nhập hoặc gọi API bằng secret nghi ngờ để “xem có hoạt động không” nếu chưa có quy trình và ủy quyền rõ ràng.

### Phân tích lịch sử và artifact

Quét commit history, tag, branch và các layer của artifact. Một secret đã bị xóa khỏi file hiện tại vẫn có thể còn trong commit cũ hoặc image layer. Quét source tree mà không quét history và artifact sẽ để lại khoảng trống đáng kể.

## 5. Tổ chức một lượt secret scan

Quy trình mẫu:

1. Lấy danh sách repository, artifact và owner trong phạm vi.
2. Xác định phiên bản scanner, rule set và cấu hình loại trừ.
3. Tạo fixture giả đại diện cho các định dạng cần phát hiện.
4. Chạy scan trên working tree và lịch sử phiên bản được phê duyệt.
5. Quét cấu hình, image, package, log và artifact theo phạm vi.
6. Chuẩn hóa kết quả theo loại secret, vị trí và repository.
7. Redact giá trị, loại trùng và đánh giá false positive.
8. Liên kết phát hiện với owner, secret manager và hệ thống phát hành credential.
9. Thu hồi hoặc luân chuyển credential có rủi ro theo playbook.
10. Quét lại và xác minh credential cũ không còn được chấp nhận.
11. Cập nhật ticket, inventory, ngoại lệ và quy tắc phòng ngừa.

```mermaid
flowchart TD
    A[Chốt scope và owner] --> B[Chuẩn bị scanner và rule]
    B --> C[Kiểm tra bằng fixture giả]
    C --> D[Quét source, history và artifact]
    D --> E[Chuẩn hóa và redact kết quả]
    E --> F{Secret thật và còn rủi ro?}
    F -- Không --> G[Ghi false positive hoặc giá trị đã vô hiệu]
    F -- Có --> H[Xác định owner và quyền của secret]
    H --> I[Thu hồi hoặc luân chuyển]
    I --> J[Điều tra việc sử dụng và bản sao]
    J --> K[Quét lại và xác minh]
    G --> L[Cập nhật báo cáo và kiểm soát]
    K --> L
```

## 6. Ví dụ sử dụng scanner trong repository

Có thể sử dụng công cụ secret scanning như Gitleaks hoặc TruffleHog. Chốt phiên bản công cụ, đọc hướng dẫn tương ứng với phiên bản đó và cấu hình để không làm lộ giá trị trong report.

Ví dụ với Gitleaks phiên bản hỗ trợ lệnh `detect`, chạy trong repository đã được ủy quyền:

```bash
gitleaks detect \
  --source . \
  --redact \
  --report-format json \
  --report-path secret-scan-report.json
```

Đây là ví dụ cấu hình; xác nhận cú pháp với phiên bản được tổ chức phê duyệt trước khi đưa vào pipeline. Report vẫn có thể chứa đường dẫn, commit, rule ID và metadata nhạy cảm, vì vậy phải lưu trong vùng hạn chế truy cập.

Một ví dụ khác là quét filesystem bằng TruffleHog trong workspace được phép:

```bash
trufflehog filesystem . --json
```

Đầu ra JSON có thể chứa thông tin nhạy cảm tùy cấu hình và phiên bản. Không gửi output thô vào chat, log build công khai hoặc artifact có quyền đọc rộng. Kiểm tra tùy chọn redact và nơi lưu report trước khi chạy trên repository thật.

Nếu muốn kiểm tra cấu hình scanner, tạo fixture giả rõ ràng, ví dụ:

```text
EXAMPLE_API_KEY=TEST_ONLY_NOT_A_REAL_CREDENTIAL_123456
EXAMPLE_PASSWORD=placeholder-for-secret-scan-test
```

Fixture không được chứa credential thật hoặc token có thể sử dụng. Sau khi kiểm tra rule, loại fixture khỏi repository production hoặc giữ trong thư mục test đã được loại trừ có chủ đích và có giải thích.

## 7. Quét Git history

Secret có thể đã được commit rồi xóa trong commit sau. Vì vậy, quét working tree hiện tại không đủ. Phạm vi lịch sử nên bao gồm các branch, tag và commit có thể được clone hoặc checkout theo chính sách repository.

Khi scan history, ghi nhận:

- Repository và commit chứa dấu vết.
- Branch hoặc tag có thể truy cập commit đó.
- Tác giả commit và thời điểm, nếu cần cho điều tra.
- Secret thuộc loại nào và hệ thống phát hành nào quản lý nó.
- Commit đã được chia sẻ, fork, mirror hoặc đưa vào release hay chưa.

Không giả định xóa commit hoặc rewrite history làm credential mất hiệu lực. Bản clone, fork, cache và artifact có thể vẫn giữ nội dung. Ưu tiên thu hồi hoặc luân chuyển credential trước; sau đó đánh giá việc làm sạch lịch sử theo quy trình quản trị source control. Rewrite history có thể làm thay đổi hash commit, ảnh hưởng branch và pipeline, vì vậy cần kế hoạch phối hợp, backup và phê duyệt của owner.

## 8. Quét container, package và artifact

Secret có thể lọt vào image qua Dockerfile, build argument, biến môi trường, file cấu hình hoặc layer trung gian. Xóa file trong layer mới không nhất thiết xóa dữ liệu khỏi layer cũ. Kiểm tra:

- Image filesystem và từng layer theo khả năng của scanner.
- Image history, build metadata và environment mặc định.
- Package, archive, binary, source map và artifact release.
- Cache của build runner và thư mục workspace.
- Manifest Kubernetes, Helm values và file render trước triển khai.
- SBOM hoặc metadata build nếu có tham chiếu secret không phù hợp.

Không đưa secret vào Docker build argument nếu cơ chế build có thể lưu giá trị trong metadata hoặc history. Sử dụng cơ chế secret mount phù hợp với nền tảng build. Không bake credential vào image dùng chung; cấp secret khi workload chạy bằng danh tính và secret manager.

Khi phát hiện secret trong artifact đã phát hành, xác định registry, tag, môi trường đã triển khai và bên nhận artifact. Thu hồi credential, thay artifact, cập nhật tag hoặc digest theo quy trình release và kiểm tra các bản sao được lưu trong cache hoặc mirror.

## 9. Quét cấu hình, IaC và CI/CD

Các file `.env`, YAML, JSON, Terraform, Helm, Kubernetes manifest và script triển khai thường chứa cấu hình nhạy cảm. Secret scan cần phân biệt biến tham chiếu tới secret manager với giá trị bí mật được ghi trực tiếp.

Ví dụ cấu hình tốt hơn là tham chiếu tên secret:

```yaml
database:
  credentialRef:
    provider: secret-manager
    name: commerce/database/runtime
```

Giá trị thực được workload lấy từ secret manager theo danh tính được cấp quyền. Không lưu secret thật trong file manifest hoặc commit.

Trong CI/CD, kiểm tra các vị trí có thể làm lộ secret:

- Lệnh shell in biến môi trường hoặc bật chế độ debug.
- Test thất bại ghi request header hoặc connection string.
- Artifact chứa `.env`, file cấu hình hoặc file credentials.
- Cache và workspace không được xóa theo chính sách.
- Pipeline dùng chung quyền đọc secret của nhiều project.
- Pull request từ nguồn không tin cậy có thể truy cập secret của pipeline.

Masking trong log chỉ là lớp bảo vệ bổ sung. Nếu một secret được biến đổi, encode, chia nhỏ hoặc in qua một định dạng khác, masking có thể không nhận diện. Thiết kế pipeline phải hạn chế secret được cấp cho job, thời gian sống và quyền truy cập theo ngữ cảnh.

## 10. Triage và phân loại rủi ro

Không phải phát hiện nào cũng có cùng mức ưu tiên. Đánh giá các yếu tố:

1. **Tính xác thực:** có phải credential thật hay placeholder, test fixture hoặc dữ liệu ngẫu nhiên?
2. **Trạng thái:** còn hiệu lực, đã hết hạn, đã thu hồi hay không rõ?
3. **Quyền:** credential có thể đọc dữ liệu, triển khai mã, quản trị tenant hay thay đổi billing không?
4. **Phạm vi phơi lộ:** repository public, private, nội bộ, log rộng, artifact phát hành hay máy cá nhân?
5. **Thời gian và khả năng truy cập:** commit mới hay cũ, có fork hoặc bản sao, có dấu hiệu sử dụng bất thường không?
6. **Phụ thuộc:** secret được dùng bởi dịch vụ nào và việc luân chuyển có thể gây gián đoạn gì?
7. **Bằng chứng:** nguồn phát hiện, rule, commit, đường dẫn và mức tin cậy.

Ví dụ, private key còn hiệu lực trong repository public cần xử lý khẩn cấp. Một placeholder rõ ràng trong thư mục test có thể là false positive. Một token đã thu hồi nhưng còn trong Git history vẫn cần xem xét nguy cơ trước thời điểm thu hồi, bản sao và yêu cầu làm sạch lịch sử.

Ghi riêng severity kỹ thuật, risk theo môi trường và priority xử lý. Không hạ mức chỉ vì secret đã bị xóa khỏi working tree; phải xác minh trạng thái credential và các bản sao.

## 11. Xử lý secret bị lộ

Khi xác nhận secret thật có thể bị lộ, thực hiện theo playbook và phối hợp owner:

1. **Xác định credential:** loại, chủ sở hữu, hệ thống phát hành, phạm vi quyền và thời hạn.
2. **Đánh giá mức phơi lộ:** repository, commit, artifact, log, fork, mirror và người có thể đọc.
3. **Thu hồi hoặc luân chuyển:** vô hiệu hóa credential cũ hoặc thay bằng credential mới theo quy trình của nhà cung cấp.
4. **Cập nhật consumer:** chuyển workload sang secret mới, kiểm tra hoạt động và loại bỏ tham chiếu cũ.
5. **Điều tra việc sử dụng:** xem audit log, API activity, đăng nhập, thay đổi quyền và truy cập dữ liệu trong khoảng thời gian có liên quan.
6. **Xử lý bản sao:** thay artifact, xóa log hoặc bản lưu theo chính sách, đánh giá fork và mirror; làm sạch lịch sử khi được phê duyệt.
7. **Quét lại:** xác nhận secret cũ không còn được chấp nhận và dấu vết trong phạm vi đã được xử lý.
8. **Ghi nhận:** lưu owner, thời gian, quyết định, bằng chứng, tác động và biện pháp phòng ngừa.

Nếu credential có quyền cao hoặc có dấu hiệu bị sử dụng, kích hoạt quy trình ứng phó sự cố. Không chờ scan toàn bộ tổ chức mới thu hồi một secret đang bị lạm dụng. Nếu việc thu hồi tức thời có thể làm gián đoạn dịch vụ, incident commander và owner cần quyết định thứ tự giảm thiểu dựa trên tác động; ghi lại thời hạn và biện pháp bù đắp.

Không đưa giá trị secret vào ticket hoặc báo cáo. Dùng định danh credential, fingerprint đã được thiết kế an toàn, rule ID hoặc tham chiếu tới secret manager để trao đổi.

## 12. False positive và ngoại lệ

False positive có thể đến từ test key, chuỗi ngẫu nhiên, hash, ID hoặc ví dụ tài liệu. Quy trình xử lý:

- Kiểm tra ngữ cảnh và nguồn phát sinh.
- Xác nhận giá trị không được nhà cung cấp cấp và không được ứng dụng dùng làm credential.
- Ghi lý do, bằng chứng và người xác nhận.
- Tạo allowlist hẹp theo rule, file, đường dẫn hoặc fingerprint không nhạy cảm khi công cụ hỗ trợ.
- Đặt owner và ngày rà soát lại cho ngoại lệ.

Không loại trừ toàn bộ thư mục cấu hình hoặc file extension chỉ vì scanner tạo nhiều nhiễu. Một allowlist quá rộng có thể che credential thật trong lần scan tiếp theo. Ưu tiên sửa fixture hoặc quy tắc nhận diện cụ thể và chạy lại kiểm thử bằng dữ liệu giả.

Secret đã hết hạn hoặc thu hồi vẫn có thể cần xử lý nếu nó còn xuất hiện trong nơi công khai, nếu có thể được kích hoạt lại hoặc nếu tổ chức cần loại bỏ dữ liệu theo chính sách. Ghi trạng thái đã vô hiệu hóa cùng bằng chứng từ hệ thống phát hành.

## 13. Phòng ngừa secret xuất hiện trở lại

Secret scanning hiệu quả nhất khi được đặt ở nhiều điểm trong vòng đời phát triển:

- Pre-commit hoặc pre-push để cảnh báo trước khi chia sẻ commit.
- Pull request để chặn merge khi có secret mới chưa được xử lý.
- CI pipeline để quét source và lịch sử theo phạm vi.
- Build và release để quét image, package và artifact.
- Registry và storage để rà soát định kỳ các bản phát hành.
- Log pipeline và ứng dụng để phát hiện secret bị in ra.
- Repository lịch sử để tìm credential cũ hoặc bị bỏ quên.

Chặn merge nên có quy trình xử lý ngoại lệ cho tình huống khẩn cấp, nhưng ngoại lệ phải có owner, lý do và thời hạn. Không biến cảnh báo thành một cổng tự động mà đội ngũ không hiểu hoặc có thể bỏ qua hàng loạt.

Các biện pháp thiết kế bổ sung:

- Dùng secret manager hoặc vault thay cho giá trị hardcode.
- Ưu tiên workload identity và credential ngắn hạn.
- Áp dụng least privilege, tách credential theo ứng dụng và môi trường.
- Giới hạn quyền đọc secret theo job, branch, repository và người dùng.
- Che dữ liệu nhạy cảm trong log, trace, exception và support bundle.
- Luân chuyển định kỳ hoặc theo sự kiện và thu hồi credential không còn sử dụng.
- Theo dõi truy cập secret manager và cảnh báo hành vi bất thường.
- Đào tạo cách dùng placeholder và mẫu cấu hình an toàn.

## 14. Quản trị kết quả và chỉ số

Mỗi finding nên lưu ID, repository hoặc artifact, vị trí, commit, rule, loại secret, owner, trạng thái xác minh, trạng thái credential, mức ưu tiên, ngày phát hiện, ngày thu hồi, kết quả quét lại và ngoại lệ liên quan. Report phải được redact và có kiểm soát truy cập.

Các chỉ số hữu ích:

- Số secret đã xác minh theo loại và nơi phát hiện.
- Tỷ lệ repository, branch, tag và artifact nằm trong phạm vi scan.
- Thời gian từ phát hiện đến thu hồi hoặc luân chuyển credential.
- Tỷ lệ secret thật được xử lý trong SLA.
- Số credential còn hiệu lực xuất hiện trong repository hoặc artifact.
- Tỷ lệ false positive và ngoại lệ quá hạn.
- Tỷ lệ pipeline có secret scan và tỷ lệ chặn merge đúng chính sách.
- Số lần tái xuất hiện sau khi đã khắc phục.
- Số credential dài hạn được thay bằng workload identity hoặc credential ngắn hạn.

Không đánh giá thành công chỉ bằng số finding giảm. Một lượt scan có thể ít finding hơn vì rule bị nới lỏng hoặc phạm vi bị thu hẹp. Luôn theo dõi độ bao phủ, chất lượng rule, trạng thái credential và bằng chứng xác minh.

## 15. Sai lầm thường gặp

**Chỉ quét working tree.** Secret có thể còn trong Git history, image layer, artifact, log và backup.

**Xóa secret mà không thu hồi.** Bản sao có thể tồn tại ở fork, clone hoặc cache. Credential vẫn có thể dùng được cho đến khi bị vô hiệu hóa.

**In giá trị vào report.** Báo cáo trở thành một nơi lưu secret mới. Bật redact và hạn chế truy cập.

**Tin hoàn toàn vào entropy.** Chuỗi ngẫu nhiên có thể là ID; secret có thể không có entropy cao. Kết hợp pattern và ngữ cảnh.

**Allowlist quá rộng.** Bỏ qua cả file hoặc thư mục có thể che credential thật. Ngoại lệ phải hẹp, có owner và được rà soát.

**Dùng một credential cho nhiều workload.** Khi lộ một secret, nhiều hệ thống bị ảnh hưởng và khó luân chuyển độc lập.

**Không kiểm tra log CI/CD.** Secret có thể được bảo vệ trong source nhưng bị in ra trong bước build hoặc test.

## 16. Checklist secret scan

- [ ] Phạm vi repository, history, artifact, image, log và storage đã được xác định.
- [ ] Owner, quyền quét, phiên bản scanner và rule set đã được ghi nhận.
- [ ] Scanner được kiểm tra bằng fixture giả, không chứa credential thật.
- [ ] Report được redact và lưu trong kho có kiểm soát truy cập.
- [ ] Branch, tag, commit history và artifact liên quan đã được bao phủ.
- [ ] Finding được xác minh theo ngữ cảnh, trạng thái và quyền của credential.
- [ ] Secret thật có rủi ro được thu hồi hoặc luân chuyển theo playbook.
- [ ] Audit log và hoạt động sử dụng credential được điều tra khi cần.
- [ ] Bản sao, fork, mirror, cache và artifact đã được xem xét.
- [ ] False positive và allowlist có lý do, owner và ngày rà soát.
- [ ] Quét lại xác nhận secret cũ không còn hiệu lực và dấu vết được xử lý.
- [ ] Secret scanning được tích hợp vào pre-commit, CI/CD và release.

## 17. Bài tập áp dụng

Một tổ chức phát hiện bốn kết quả từ secret scan:

| Finding | Vị trí | Ngữ cảnh |
|---|---|---|
| F-01 | Git history của repository public | Chuỗi có định dạng cloud access key, commit cách đây ba tháng |
| F-02 | File test fixture | Giá trị có tiền tố `TEST_ONLY`, được tạo cho unit test |
| F-03 | Log CI của pipeline production | Header Authorization xuất hiện trong log job có nhiều người đọc |
| F-04 | Image container cũ | Private key được tìm thấy trong layer build, image từng triển khai ở staging |

Hãy lập kế hoạch xử lý:

1. Xác định bằng chứng cần thu thập để xác minh từng finding mà không in giá trị secret.
2. Phân loại secret thật, false positive và secret đã hết hiệu lực; nêu dữ liệu còn thiếu.
3. Xếp ưu tiên theo hiệu lực, quyền, phạm vi phơi lộ và nơi có bản sao.
4. Chọn hành động thu hồi hoặc luân chuyển cho F-01, F-03 và F-04; nêu cách duy trì dịch vụ khi đổi credential.
5. Xác định cách xử lý Git history, log CI và image layer sau khi credential đã được vô hiệu hóa.
6. Thiết kế rule hoặc allowlist hẹp cho F-02 và cách kiểm tra lại.
7. Đề xuất các điểm tích hợp scan để ngăn tái diễn và chỉ số theo dõi.

Kết quả cần có bảng finding, owner, trạng thái xác minh, priority, hành động, thời hạn và bằng chứng đóng. Không sao chép secret vào bài nộp; dùng ID finding hoặc giá trị giả lập.

## Kết luận

Secret scan giúp phát hiện credential bị đưa vào source, lịch sử, cấu hình, pipeline và artifact trước khi chúng trở thành đường truy cập lâu dài. Xác định phạm vi đầy đủ, kết hợp pattern với ngữ cảnh, bảo vệ report, xác minh trạng thái credential và thu hồi hoặc luân chuyển khi cần. Đưa scanning vào các điểm kiểm soát của vòng đời phát triển, đồng thời quản lý secret qua secret manager, workload identity và quyền tối thiểu để giảm khả năng secret xuất hiện trở lại.
