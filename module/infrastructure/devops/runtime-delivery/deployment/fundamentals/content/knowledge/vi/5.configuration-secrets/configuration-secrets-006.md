# Cấu hình và bí mật

## Cấp bí mật cho ứng dụng qua cơ chế được phân quyền

Ứng dụng thường cần mật khẩu database, token gọi API, khóa ký, chứng chỉ hoặc thông tin xác thực để truy cập dịch vụ khác. Những giá trị này được gọi là **bí mật (secret)** vì người không có quyền biết chúng có thể giả mạo danh tính, đọc dữ liệu hoặc thực hiện hành động trái phép. Cách cấp secret ảnh hưởng trực tiếp đến bảo mật và độ tin cậy của quá trình triển khai.

Một cách làm an toàn là để ứng dụng chứng minh danh tính của workload với một hệ thống quản lý secret, sau đó hệ thống kiểm tra quyền và chỉ trả về những secret mà workload được phép sử dụng. Nhờ vậy, secret không cần được nhúng vào mã nguồn, image hoặc file cấu hình dùng chung. Quyền truy cập có thể được giới hạn theo ứng dụng, môi trường, loại thao tác và thời gian sử dụng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cấp secret là một phần của việc chuẩn bị cấu hình và môi trường đích. Artifact cần giữ nguyên giữa các môi trường; danh tính và quyền của workload được thiết lập tại môi trường chạy để ứng dụng lấy đúng secret khi cần.

### 1. Phân biệt cấu hình thông thường và secret

Cấu hình mô tả cách ứng dụng hoạt động trong một môi trường. Một số giá trị không nhạy cảm, trong khi một số giá trị có thể cho phép truy cập hoặc giả mạo danh tính.

| Loại dữ liệu | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Cấu hình thông thường | Tên môi trường, mức log, timeout, địa chỉ endpoint công khai | File cấu hình hoặc biến môi trường có kiểm soát phiên bản |
| Thông tin định tuyến nội bộ | Hostname database, tên queue, endpoint private | Cấu hình theo môi trường; giới hạn quyền đọc nếu thông tin tiết lộ kiến trúc |
| Secret xác thực | Mật khẩu database, API token, client secret | Secret manager hoặc kho bí mật được bảo vệ |
| Khóa mật mã | Private key, khóa mã hóa dữ liệu, khóa ký | Key management service hoặc hệ thống quản lý khóa chuyên dụng |
| Chứng chỉ và khóa riêng | Certificate, private key của TLS | Certificate manager hoặc secret store với quyền và quy trình gia hạn riêng |

Một endpoint database có thể không phải secret, nhưng username và password dùng để kết nối thường là secret. Tương tự, tên bucket có thể không nhạy cảm nhưng credential cho phép đọc hoặc xóa bucket cần được bảo vệ.

Không nên coi mọi giá trị cấu hình đều là secret. Nếu đưa tất cả vào kho bí mật, việc phân quyền và vận hành sẽ phức tạp không cần thiết. Ngược lại, không được xem một giá trị là an toàn chỉ vì nó được đặt trong biến môi trường hoặc file YAML. Hãy phân loại theo khả năng mà giá trị đó trao cho người sở hữu nó.

### 2. Các khái niệm cần phân biệt khi cấp quyền

Quy trình cấp secret có hai câu hỏi riêng:

- **Xác thực (authentication):** workload là ai? Hệ thống secret cần xác minh danh tính của ứng dụng hoặc tiến trình đang yêu cầu truy cập.
- **Ủy quyền (authorization):** danh tính đó được phép làm gì? Chính sách quyền quyết định secret nào có thể được đọc, ghi, liệt kê, tạo phiên bản hoặc thu hồi.

Một workload có danh tính hợp lệ chưa chắc được phép đọc mọi secret. Ví dụ, dịch vụ `orders-api` có thể được xác thực bằng service account riêng nhưng chỉ được đọc credential của database production dành cho chính dịch vụ đó. Danh tính của `billing-api` không được dùng chung quyền này.

Các thành phần chính:

- **Workload identity:** danh tính gắn với ứng dụng, service, pod, task hoặc máy ảo. Danh tính này được nền tảng cấp hoặc xác minh.
- **Principal:** thực thể được cấp quyền, thường là service account, managed identity, workload identity hoặc role.
- **Secret manager:** nơi lưu secret, quản lý phiên bản, kiểm tra quyền và ghi nhận hoạt động truy cập.
- **Access policy / IAM policy:** quy tắc xác định principal được thực hiện thao tác nào trên secret hoặc nhóm secret nào.
- **Token hoặc assertion:** bằng chứng tạm thời để workload chứng minh danh tính khi gọi secret manager.
- **Audit log:** bản ghi về ai hoặc workload nào đã truy cập secret, vào thời điểm nào và thao tác gì.

Quyền đọc secret nên được cấp cho danh tính của workload cụ thể. Không nên cấp quyền rộng cho mọi ứng dụng trong cùng cluster hoặc cho toàn bộ nhóm phát triển nếu chỉ một dịch vụ cần giá trị đó.

### 3. Dùng danh tính của workload thay cho credential nhúng sẵn

Ứng dụng cần một cách xác thực với secret manager. Một số cơ chế thường gặp:

**Managed identity.** Nền tảng cloud gắn danh tính được quản lý vào máy ảo, ứng dụng hoặc dịch vụ. Workload lấy token từ cơ chế danh tính của nền tảng; nhà phát triển không phải tự lưu client secret dài hạn trong image.

**Service account hoặc workload identity.** Trong nền tảng điều phối, mỗi workload có thể chạy dưới một service account riêng. Nền tảng hoặc plugin identity phát hành token ngắn hạn cho workload, rồi liên kết danh tính đó với IAM role ở secret manager.

**OIDC workload federation.** Pipeline hoặc workload nhận một identity token từ nhà cung cấp tin cậy. Secret manager xác minh issuer, audience, subject và các điều kiện của token rồi trao quyền tương ứng. Cơ chế này giúp tránh tạo access key dài hạn chỉ để pipeline hoặc workload truy cập tài nguyên.

**Chứng chỉ workload.** Một số hệ thống dùng chứng chỉ client để xác thực workload. Chứng chỉ cần được cấp, gia hạn, lưu và thu hồi bằng quy trình bảo vệ khóa riêng.

Các cơ chế trên có tên gọi và cách cấu hình khác nhau theo nền tảng. Điểm chung là danh tính được xác minh từ môi trường tin cậy và có thể thu hồi hoặc giới hạn thời hạn. Nếu nền tảng chưa hỗ trợ workload identity, có thể phải dùng credential bootstrap; khi đó credential này cần được bảo vệ nghiêm ngặt, giới hạn quyền và có kế hoạch thay thế.

Không nên tạo một API key dài hạn rồi đưa vào Dockerfile, source code, file `.env` được commit hoặc image dùng chung. Khi image bị sao chép sang staging, registry hoặc máy phát triển, credential nhúng trong image cũng đi theo.

### 4. Luồng cấp secret có phân quyền

Một luồng cấp secret điển hình diễn ra như sau:

1. **Tạo danh tính riêng:** nền tảng gắn workload với một managed identity hoặc service account riêng cho ứng dụng và môi trường.
2. **Khai báo chính sách:** quản trị viên hoặc pipeline hạ tầng cấp quyền đọc đúng secret cần thiết, giới hạn thao tác và phạm vi tài nguyên.
3. **Khởi chạy workload:** ứng dụng chạy với danh tính đã được gắn; artifact không chứa credential truy cập secret manager.
4. **Lấy token danh tính:** workload yêu cầu token ngắn hạn từ identity provider của nền tảng.
5. **Yêu cầu secret:** ứng dụng dùng token để gọi secret manager và yêu cầu một secret cụ thể hoặc một phiên bản được phép.
6. **Kiểm tra quyền:** secret manager xác minh token, principal, audience, chính sách và trạng thái secret.
7. **Trả kết quả và ghi audit:** nếu được phép, secret manager trả secret qua kênh bảo mật và ghi nhận hoạt động truy cập.
8. **Sử dụng và gia hạn:** ứng dụng sử dụng secret trong phạm vi cần thiết, làm mới token hoặc secret theo TTL và chính sách rotation.

Sơ đồ:

~~~mermaid
sequenceDiagram
    participant App as Workload orders-api
    participant IdP as Identity provider
    participant IAM as IAM / Access policy
    participant Vault as Secret manager
    App->>IdP: Yêu cầu token bằng workload identity
    IdP-->>App: Token ngắn hạn
    App->>Vault: Yêu cầu secret kèm token
    Vault->>IAM: Xác minh principal và quyền đọc
    IAM-->>Vault: Cho phép hoặc từ chối
    Vault-->>App: Secret được phép truy cập
    Vault->>Vault: Ghi audit event
    App->>App: Dùng secret để kết nối dịch vụ
~~~

Nếu token không hợp lệ hoặc chính sách không cho phép, yêu cầu phải bị từ chối. Không nên xử lý lỗi phân quyền bằng cách chuyển sang một credential dự phòng có quyền rộng hơn, vì điều đó vô hiệu hóa chính sách bảo vệ.

### 5. Thiết kế quyền theo nguyên tắc đặc quyền tối thiểu

Nguyên tắc đặc quyền tối thiểu yêu cầu mỗi principal chỉ có quyền cần thiết để hoàn thành nhiệm vụ của nó. Khi áp dụng cho secret, cần giới hạn cả **ai**, **được làm gì**, **với secret nào**, **trong môi trường nào** và **trong bao lâu**.

Các nguyên tắc thực tế:

- Tạo danh tính riêng cho từng ứng dụng hoặc workload có ranh giới tin cậy riêng.
- Tách danh tính giữa development, staging và production; không dùng chung quyền production cho môi trường thử nghiệm.
- Chỉ cấp thao tác đọc secret khi ứng dụng cần đọc; không cấp quyền tạo, sửa, xóa hoặc liệt kê toàn bộ kho nếu không có lý do.
- Giới hạn resource scope đến đúng secret hoặc namespace cần thiết.
- Dùng role hoặc group có tên và mục đích rõ ràng; tránh policy wildcard trên mọi secret.
- Đặt thời hạn cho credential và token; định kỳ rà soát quyền còn hiệu lực.
- Tách quyền quản trị secret khỏi quyền sử dụng secret của ứng dụng.
- Dùng cơ chế phê duyệt riêng cho các thao tác nhạy cảm như thay đổi policy, xóa secret hoặc tạo credential mới.

Ví dụ ma trận quyền:

| Principal | Tài nguyên | Quyền được cấp | Quyền không cần cấp |
|---|---|---|---|
| `orders-api-prod` | Secret kết nối database của orders production | Đọc phiên bản đang hoạt động | Liệt kê mọi secret, sửa policy, xóa secret |
| `orders-api-staging` | Secret database staging | Đọc secret staging | Đọc secret production |
| CI pipeline của orders | Registry artifact và cấu hình triển khai được phép | Publish artifact, cập nhật deployment | Đọc password database production |
| Nhóm vận hành được ủy quyền | Nhóm secret theo phạm vi trực | Xem metadata hoặc thực hiện rotation theo quy trình | Quyền quản trị toàn bộ kho nếu không cần |

Ví dụ này là mô hình quyền khái niệm. Tên role và thao tác thực tế phải theo IAM của nền tảng. Một số hệ thống có thể cần quyền đọc metadata riêng với quyền đọc giá trị secret; cần kiểm tra phạm vi từng quyền.

### 6. Lấy secret lúc chạy hay đưa secret vào môi trường triển khai?

Có nhiều cách chuyển secret đến ứng dụng. Mỗi cách có đặc điểm riêng và cần chọn theo nền tảng, runtime cũng như mức độ nhạy cảm của dữ liệu.

| Cách cấp | Cơ chế | Ưu điểm | Rủi ro cần kiểm soát |
|---|---|---|---|
| SDK/API lấy lúc chạy | Ứng dụng xác thực với secret manager rồi đọc secret | Có thể lấy phiên bản mới, quyền được kiểm tra tại thời điểm truy cập, không cần nhúng secret vào artifact | Ứng dụng phụ thuộc mạng và secret manager; cần cache, timeout và xử lý lỗi |
| Agent hoặc sidecar | Agent lấy secret rồi ghi vào file hoặc cung cấp qua socket cục bộ | Ứng dụng ít phải tự triển khai logic xác thực với secret manager | Cần bảo vệ file/socket, quyền filesystem, vòng đời agent và cập nhật secret |
| File được mount | Nền tảng hoặc CSI provider mount secret vào đường dẫn được bảo vệ | Ứng dụng đọc file theo giao diện quen thuộc; có thể tránh secret trong biến môi trường | Phải kiểm soát quyền file, đồng bộ phiên bản và hành vi khi secret được rotation |
| Biến môi trường | Nền tảng đưa secret vào environment của process | Dễ tích hợp với ứng dụng cũ | Có thể lộ qua chẩn đoán tiến trình, dump, log hoặc công cụ quản trị; thường cần restart để nhận giá trị mới |
| Inject lúc triển khai | Pipeline hoặc bộ điều khiển lấy secret và gắn vào cấu hình triển khai | Phù hợp hệ thống chưa hỗ trợ lấy secret lúc chạy | Secret có thể lưu trong state, manifest, log hoặc lịch sử pipeline nếu cấu hình sai |

Khi có thể, nên ưu tiên workload identity và lấy secret từ secret manager hoặc mount qua cơ chế được nền tảng bảo vệ. Nếu dùng biến môi trường, cần hạn chế quyền xem cấu hình và process, tránh in toàn bộ environment vào log hoặc trang debug. Biến môi trường không tự mã hóa secret; nó chỉ là một cách chuyển giá trị vào tiến trình.

Nếu ứng dụng lấy secret trực tiếp bằng SDK, không nên gọi secret manager cho mọi request nghiệp vụ. Thay vào đó, lấy secret khi khởi động hoặc theo chu kỳ phù hợp, cache trong bộ nhớ với TTL giới hạn và làm mới trước khi hết hạn. Cache phải được thiết kế để không kéo dài việc sử dụng credential đã bị thu hồi ngoài khoảng thời gian chấp nhận.

### 7. Ví dụ cấu hình tham chiếu secret

Manifest hoặc cấu hình triển khai nên tham chiếu đến secret và danh tính, không chứa giá trị secret thực tế.

Ví dụ cấu hình khái niệm:

~~~yaml
workload:
  name: orders-api
  environment: production
  identity:
    provider: platform-workload-identity
    principal: orders-api-prod
  secrets:
    - name: DATABASE_PASSWORD
      source: secret-manager
      resource: production/orders/database-password
      version: current
      access: read
~~~

Đây là ví dụ minh họa, không phải schema chuẩn của Kubernetes hay nhà cung cấp cloud. Trường `resource` là định danh secret; giá trị password không xuất hiện trong manifest. Quyền đọc phải được cấu hình tại secret manager hoặc IAM tương ứng. Nếu nền tảng hỗ trợ version pinning, có thể cố định phiên bản cho một lần triển khai hoặc dùng alias được quản lý theo chính sách rotation.

Một cấu hình Kubernetes có thể tham chiếu Secret object hoặc dùng CSI Secret Store Provider để mount dữ liệu từ secret manager bên ngoài. Cần hiểu rõ nơi dữ liệu thực sự được lưu. Kubernetes Secret object thường biểu diễn dữ liệu dạng base64 trong manifest/API; base64 không phải mã hóa. Cần bật encryption at rest cho dữ liệu trong etcd theo hướng dẫn cụm, giới hạn RBAC, bảo vệ backup và cân nhắc dùng secret manager bên ngoài. Không đưa nội dung secret vào Git dưới dạng manifest đã mã hóa bằng một khóa mà mọi người có thể truy cập.

### 8. Quản lý vòng đời và rotation của secret

Secret không nên tồn tại vô thời hạn. Vòng đời thường gồm tạo, phân phối, sử dụng, gia hạn, rotation, thu hồi và xóa theo chính sách lưu giữ.

**Tạo.** Secret được sinh bằng nguồn ngẫu nhiên an toàn hoặc do hệ thống đích cấp. Không nên tự chọn password yếu hoặc dùng chung một giá trị giữa nhiều ứng dụng.

**Lưu trữ.** Secret được lưu trong secret manager hoặc dịch vụ quản lý khóa có kiểm soát truy cập, mã hóa khi lưu và khi truyền. Khóa mã hóa gốc cần được quản lý theo cơ chế riêng của hệ thống.

**Cấp phát.** Workload lấy secret bằng danh tính được phân quyền. Nên cấp đúng secret cho đúng môi trường và ghi nhận phiên bản đang dùng.

**Rotation.** Thay secret cũ bằng giá trị mới theo quy trình có thể kiểm soát. Với credential database, có thể tạo credential thứ hai, cập nhật ứng dụng dùng giá trị mới, xác minh kết nối rồi thu hồi credential cũ.

**Thu hồi.** Khi workload không còn cần quyền, nhân viên rời nhóm hoặc credential bị lộ, cần thu hồi quyền hoặc credential ngay theo quy trình ứng phó. Chỉ xóa secret khỏi cấu hình hiện tại không đảm bảo credential cũ đã mất hiệu lực ở hệ thống đích.

**Xóa.** Xóa secret khỏi kho khi hết nhu cầu và khi các bản backup, bản sao hoặc quy tắc lưu giữ cho phép. Việc xóa cần có kiểm soát để tránh làm hỏng workload vẫn đang sử dụng.

Một quy trình rotation không gián đoạn thường gồm:

1. Tạo phiên bản secret mới hoặc credential thứ hai ở hệ thống đích.
2. Cập nhật secret manager và xác minh quyền đọc của workload.
3. Làm mới secret trong ứng dụng theo cơ chế đã chọn.
4. Kiểm tra kết nối và các luồng nghiệp vụ quan trọng.
5. Thu hồi credential cũ sau khi xác nhận không còn workload sử dụng.
6. Ghi nhận phiên bản, thời gian và kết quả rotation trong audit hoặc change record.

Với token ngắn hạn hoặc dynamic secret, hệ thống có thể tự phát hành credential có TTL và thu hồi khi hết hạn. Cơ chế này giảm thời gian credential bị lạm dụng, nhưng ứng dụng cần làm mới đúng hạn và xử lý trường hợp secret manager tạm thời không truy cập được.

### 9. Xử lý secret trong pipeline CI/CD

Pipeline cần credential để lấy source, publish artifact hoặc triển khai workload. Các credential của pipeline phải có danh tính và quyền riêng, tách khỏi danh tính chạy ứng dụng.

Ví dụ, pipeline build `orders-api` có thể cần quyền đọc source và publish image lên registry. Khi triển khai, pipeline có thể cần quyền cập nhật workload hoặc tạo revision. Pipeline thường không cần đọc password database production; workload mới là principal cần quyền đó khi chạy.

Nên áp dụng các nguyên tắc sau:

- Ưu tiên OIDC federation hoặc credential ngắn hạn do nền tảng CI/CD cấp.
- Tách quyền build, publish artifact và deploy nếu các bước có ranh giới tin cậy khác nhau.
- Không lưu secret trong log, artifact, cache build, command line hoặc biến đầu ra có thể bị in.
- Masking log chỉ là lớp giảm rủi ro; không thay thế việc hạn chế secret có mặt trong pipeline.
- Chỉ expose secret cho job cần dùng và tránh chia sẻ giữa job không liên quan.
- Giới hạn quyền theo repository, branch, environment hoặc pipeline identity nếu hệ thống hỗ trợ.
- Yêu cầu phê duyệt hoặc điều kiện bảo vệ trước khi pipeline triển khai vào production.
- Thu hồi credential pipeline cũ khi thay runner, repository, người quản trị hoặc cấu hình tin cậy.

Nếu pipeline cần truyền tham chiếu secret cho workload, hãy truyền tên hoặc resource identifier cùng quyền truy cập phù hợp. Tránh để pipeline đọc giá trị rồi ghi nó vào manifest, file state hoặc output của job.

### 10. Xử lý lỗi truy cập và khả năng sẵn sàng

Ứng dụng có thể không lấy được secret vì nhiều nguyên nhân: danh tính chưa được gắn, token hết hạn, audience sai, policy thiếu quyền, secret bị đổi tên, version bị thu hồi hoặc đường mạng đến secret manager bị gián đoạn.

Nên phân loại lỗi theo từng lớp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không lấy được token | Workload identity chưa bật, service account sai hoặc token audience không khớp | Kiểm tra cấu hình identity, issuer, audience và subject |
| Bị từ chối quyền | Principal hợp lệ nhưng policy không cho đọc secret | Kiểm tra role, resource scope, action và điều kiện policy |
| Không tìm thấy secret | Sai tên, namespace, version hoặc secret đã bị xóa | Kiểm tra resource identifier và lịch sử phiên bản |
| Timeout hoặc lỗi kết nối | DNS, firewall, private endpoint hoặc secret manager gặp sự cố | Kiểm tra đường mạng, endpoint và trạng thái dịch vụ |
| Ứng dụng vẫn dùng credential cũ | Cache chưa hết TTL, file mount chưa đồng bộ hoặc process chưa reload | Kiểm tra chiến lược refresh, thời gian cache và cơ chế reload |
| Kết nối dịch vụ đích bị từ chối | Secret sai, credential hết hạn hoặc quyền ở hệ thống đích đã đổi | Kiểm tra phiên bản secret và audit tại hệ thống đích |

Không ghi giá trị secret vào log để chẩn đoán. Có thể ghi tên resource, version identifier, mã lỗi, correlation ID và principal đã yêu cầu, nếu các thông tin này không tiết lộ dữ liệu nhạy cảm. Audit log của secret manager giúp đối chiếu yêu cầu truy cập mà không cần in secret.

Ứng dụng cần có hành vi rõ ràng khi secret manager không sẵn sàng. Với secret bắt buộc để khởi động hoặc xác thực, lựa chọn an toàn thường là không nhận traffic khi chưa có credential hợp lệ. Với secret có thể làm mới trong lúc chạy, có thể tiếp tục dùng bản cache trong thời hạn ngắn đã xác định nếu chính sách bảo mật cho phép. Không nên tự động chuyển sang credential mặc định hoặc bỏ qua xác thực.

### 11. Ví dụ: cấp quyền đọc password database cho orders-api

Giả sử dịch vụ `orders-api` chạy trong production và cần kết nối đến database `orders-prod`. Password được lưu trong secret manager với resource identifier `production/orders/database-password`.

**Bước 1 — Tạo danh tính workload.** Nền tảng gắn `orders-api-prod` với managed identity hoặc service account riêng. Staging dùng một danh tính khác.

**Bước 2 — Cấp quyền.** Policy cho phép `orders-api-prod` đọc đúng secret `production/orders/database-password`. Danh tính này không được liệt kê hoặc đọc các secret của `billing-api`, cũng không được sửa policy.

**Bước 3 — Khởi động ứng dụng.** Deployment chỉ tham chiếu đến workload identity và resource identifier. Container image không chứa password.

**Bước 4 — Lấy secret.** Ứng dụng nhận token ngắn hạn từ identity provider, dùng token gọi secret manager và lấy phiên bản secret đang hoạt động.

**Bước 5 — Kết nối và quan sát.** Ứng dụng tạo connection pool, ghi log mã lỗi nếu kết nối thất bại và không in password. Secret manager ghi audit event cho lần đọc.

**Bước 6 — Rotation.** Khi đến kỳ thay password, nhóm tạo credential mới ở database, cập nhật secret manager, để ứng dụng làm mới kết nối, xác minh truy cập rồi thu hồi credential cũ.

Trong ví dụ này, quyền được gắn với workload và resource cụ thể. Nếu một image của `orders-api` bị sao chép sang môi trường staging, image đó không tự mang theo quyền production; staging chỉ có danh tính và policy của staging.

### 12. Những sai lầm thường gặp

**Đưa secret vào source code hoặc image.** Credential có thể bị lưu trong lịch sử Git, layer container, cache và bản sao artifact. Cần loại bỏ secret khỏi artifact, thu hồi credential đã lộ và chuyển sang cơ chế cấp phát runtime.

**Dùng chung một credential cho nhiều dịch vụ.** Khi một dịch vụ bị xâm nhập, các hệ thống dùng chung credential đều có thể bị ảnh hưởng. Nên cấp danh tính và secret riêng theo workload, môi trường và phạm vi truy cập.

**Cấp quyền đọc toàn bộ kho secret.** Quyền wildcard làm tăng phạm vi ảnh hưởng khi token bị đánh cắp. Hãy giới hạn resource scope và thao tác cần thiết.

**Cho rằng biến môi trường tự bảo vệ secret.** Giá trị có thể xuất hiện trong dump, log debug hoặc công cụ quản trị process. Cần kiểm soát quyền quan sát tiến trình và cân nhắc file mount hoặc SDK.

**Chỉ đổi secret trong kho mà không đổi ở hệ thống đích.** Secret manager có thể chứa giá trị mới nhưng database hoặc API vẫn chấp nhận credential cũ. Rotation phải cập nhật cả hai phía và xác minh kết nối.

**Thu hồi credential cũ quá sớm.** Một số instance hoặc job chưa nhận secret mới có thể bị gián đoạn. Cần có giai đoạn chuyển tiếp, theo dõi phiên bản đang sử dụng và chỉ thu hồi sau khi xác minh.

**Không có audit log.** Khi xảy ra sự cố, nhóm không thể biết principal nào đã đọc secret và vào thời điểm nào. Cần bật audit, giới hạn người xem log và lưu giữ theo chính sách.

**Dùng secret production trong staging hoặc CI.** Điều này làm tăng số môi trường có thể truy cập credential nhạy cảm. Nên tách secret và danh tính theo môi trường; pipeline chỉ có quyền cần cho nhiệm vụ triển khai.

### 13. Danh sách kiểm tra trước khi phát hành

Trước khi triển khai workload cần secret, hãy xác nhận:

- [ ] Mỗi workload có danh tính riêng và danh tính đó được xác minh bởi nền tảng tin cậy.
- [ ] Không có secret dài hạn được nhúng trong source, image, manifest hoặc artifact.
- [ ] Policy giới hạn principal, thao tác, resource và môi trường theo đặc quyền tối thiểu.
- [ ] Staging và production dùng danh tính cùng secret riêng.
- [ ] Token có audience và thời hạn phù hợp; quy trình làm mới đã được kiểm tra.
- [ ] Secret được truyền qua kênh bảo mật và không xuất hiện trong log hoặc debug output.
- [ ] File mount, environment variable hoặc SDK được chọn theo rủi ro và khả năng của nền tảng.
- [ ] Cache và refresh có TTL rõ ràng, xử lý được rotation và thu hồi.
- [ ] Audit log ghi nhận truy cập và thay đổi policy.
- [ ] Có quy trình rotation, thu hồi và ứng phó khi secret bị lộ.
- [ ] Ứng dụng xử lý được lỗi tạm thời của secret manager mà không bỏ qua xác thực.
- [ ] Pipeline CI/CD dùng identity riêng và không đọc secret runtime nếu không cần.

### Kết luận

Cấp secret an toàn bắt đầu từ việc gắn danh tính cho workload, xác thực danh tính đó với hệ thống quản lý secret và áp dụng policy theo nguyên tắc đặc quyền tối thiểu. Ứng dụng chỉ nhận những giá trị cần thiết thông qua SDK, agent, file mount hoặc cơ chế inject được kiểm soát. Secret cần có vòng đời rõ ràng, được rotation và thu hồi có kế hoạch, đồng thời mọi lần truy cập quan trọng phải có audit. Khi tách danh tính runtime khỏi credential của pipeline và khỏi cấu hình của môi trường khác, nhóm có thể triển khai cùng một artifact qua nhiều môi trường mà vẫn giữ quyền truy cập bí mật ở đúng phạm vi.
