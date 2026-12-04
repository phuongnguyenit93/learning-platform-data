# Thay secret dài hạn bằng danh tính workload khi hạ tầng hỗ trợ

Trong mô hình machine-to-machine (M2M), một dịch vụ thường cần xác thực với authorization server (AS) để lấy access token trước khi gọi API khác. Cách làm cũ hay đặt một `client_secret` tĩnh trong biến môi trường, file cấu hình hoặc secret store. Dù secret được bảo vệ, nó vẫn là một bí mật dài hạn phải phân phối, xoay vòng và thu hồi; nếu bị sao chép từ máy chạy, pipeline hoặc log, kẻ tấn công có thể giả mạo workload cho đến khi credential bị vô hiệu hóa.

Khi nền tảng hạ tầng hỗ trợ, có thể thay secret dài hạn bằng **workload identity**: danh tính được cấp cho workload đang chạy, gắn với môi trường thực thi và có thể chứng minh bằng assertion hoặc credential thời hạn ngắn. AS hoặc một security token service (STS) xác minh danh tính đó, ánh xạ nó sang client/workload được phép và cấp access token ngắn hạn với audience, scope và quyền tối thiểu. Ứng dụng không cần mang theo một client secret tĩnh dùng lâu dài.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, mô hình này giúp dịch vụ, job nền, container và workload trong CI/CD xác thực với nhau an toàn hơn. Cần hiểu rõ workload identity không phải một tính năng OAuth duy nhất: cách lấy danh tính và đổi nó thành token phụ thuộc nền tảng, IdP và AS. Các nguyên tắc dưới đây áp dụng chung cho web, mobile và dịch vụ, không phụ thuộc Java, Spring hay Spring Security.

## 1. Workload identity là gì?

Workload identity là định danh đại diện cho một tiến trình hoặc workload, chẳng hạn một service, container, pod, máy ảo, function hoặc job tự động. Danh tính thường gắn với các thuộc tính do nền tảng quản lý như:

- Tổ chức hoặc trust domain.
- Cluster, namespace, service account hoặc workload name.
- Môi trường triển khai như production, staging hoặc development.
- Project, subscription, account hoặc resource group.
- Danh tính của workload trong pipeline triển khai.

Workload chứng minh danh tính thông qua cơ chế mà nền tảng kiểm soát, ví dụ token service account được cấp tự động, identity endpoint của máy ảo, chứng thư workload hoặc token/assertion từ một identity provider (IdP) tin cậy. Credential này thường có thời hạn ngắn và được cấp theo runtime thay vì được nhúng cố định vào artifact ứng dụng.

### Workload identity khác client ID như thế nào?

`client_id` là định danh đăng ký của OAuth client tại AS. Nó không phải bí mật và tự nó không chứng minh client đang gọi token endpoint là workload hợp lệ. Workload identity là bằng chứng về workload đang chạy trong một môi trường được tin cậy. AS có thể ánh xạ workload principal đó tới một `client_id` đã đăng ký hoặc áp dụng policy trực tiếp cho workload principal.

Ví dụ:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Workload principal | `cluster-a/namespace-orders/service-account/order-worker` | Danh tính runtime được nền tảng xác nhận. |
| OAuth `client_id` | `order-worker-client` | Client registration được AS quản lý. |
| Resource/audience | `https://inventory.api.example` | API mà access token được phép dùng. |
| Scope | `inventory.read` | Quyền tối thiểu mà workload cần. |

Không được cho rằng biết `client_id` là đủ để lấy token. AS phải xác minh credential hoặc workload assertion và kiểm tra mapping/policy tương ứng.

## 2. Vì sao nên thay secret dài hạn?

Secret tĩnh thường phải được tạo, đưa vào secret store, phân phối tới workload, xoay vòng định kỳ và thu hồi khi có sự cố. Mỗi bản sao secret tạo thêm một điểm có thể bị lộ. Trong môi trường có nhiều instance hoặc autoscaling, cập nhật secret có thể không đồng bộ và tạo thời gian mà cả secret cũ lẫn mới cùng tồn tại.

Workload identity giảm các vấn đề này khi nền tảng hỗ trợ:

- Runtime lấy credential ngắn hạn theo danh tính đã gán.
- Không cần nhúng secret dài hạn trong image, source code hoặc biến môi trường.
- Credential được làm mới tự động theo vòng đời nền tảng.
- Quyền được gắn với workload cụ thể, namespace, service account hoặc trust policy.
- Có thể thu hồi hoặc vô hiệu hóa binding của workload mà không phải tìm mọi bản sao secret tĩnh.
- Audit log có thể ghi nhận workload principal thực tế thay vì chỉ thấy một secret dùng chung.

Workload identity không loại bỏ mọi credential. Hệ thống vẫn có thể sử dụng private key, chứng thư hoặc assertion ngắn hạn để chứng minh danh tính. Điểm khác biệt là credential gốc được nền tảng cấp và quản lý theo vòng đời workload, thay vì một secret lâu dài được nhúng và chia sẻ thủ công.

## 3. Các mô hình workload identity phổ biến

| Mô hình | Cách workload nhận diện | Cách đưa danh tính vào OAuth/API | Phù hợp với |
| --- | --- | --- | --- |
| Managed workload identity | Nền tảng cloud gắn danh tính cho VM, container, function hoặc service. | Workload lấy assertion/token từ identity endpoint hoặc SDK nền tảng, sau đó đổi lấy token cho resource. | Workload chạy trên hạ tầng có identity service tích hợp. |
| Workload identity federation | AS/STS tin cậy issuer bên ngoài và kiểm tra assertion ngắn hạn do runtime/IdP cấp. | Token exchange hoặc giao thức federation riêng đổi assertion thành access token. | Kubernetes, CI/CD và workload đa cloud hoặc nhiều trust domain. |
| Service account token | Runtime cấp token có issuer, subject và audience xác định cho service account. | AS xác minh token qua issuer/JWKS hoặc cơ chế federation được cấu hình. | Container orchestrator và nền tảng có service account identity. |
| SPIFFE/SPIRE hoặc workload certificate | Workload nhận SVID/chứng thư ngắn hạn gắn với workload identity. | Dùng mTLS trực tiếp hoặc tích hợp với STS/AS để đổi sang token API. | Hệ thống dịch vụ cần danh tính mật mã giữa các workload. |

Các mô hình này không hoàn toàn thay thế nhau. Ví dụ, SPIFFE SVID có thể dùng để xác thực mTLS giữa dịch vụ; nếu API yêu cầu OAuth access token, tổ chức cần một cơ chế tích hợp hoặc token exchange rõ ràng. Không phải mọi SVID hoặc service account token đều tự động là OAuth access token.

## 4. Workload identity federation và token exchange

Một cách triển khai thường gặp là AS/STS tin cậy một issuer bên ngoài. Workload nhận một assertion ngắn hạn từ runtime hoặc IdP, sau đó gửi assertion đến STS để đổi lấy access token dành cho API.

Quy trình khái niệm:

1. Quản trị viên cấu hình trust relationship giữa AS/STS và issuer của nền tảng.
2. Policy chỉ định issuer, subject, audience và các điều kiện workload được phép.
3. Workload lấy assertion ngắn hạn từ runtime identity provider.
4. Workload gửi assertion đến STS/AS qua token exchange hoặc endpoint federation mà nền tảng hỗ trợ.
5. STS xác minh chữ ký, issuer, audience, thời hạn, subject và các điều kiện trust.
6. STS ánh xạ workload principal sang client/resource/policy đã đăng ký.
7. STS cấp access token ngắn hạn với audience và scope được phép.
8. Workload gọi resource server bằng access token; API xác minh token và quyền.

```mermaid
sequenceDiagram
    participant W as Workload
    participant IdP as Runtime identity provider
    participant STS as STS / Authorization server
    participant API as Resource server
    W->>IdP: Yêu cầu workload assertion
    IdP-->>W: Assertion ngắn hạn
    W->>STS: Token exchange + subject_token
    STS->>STS: Xác minh issuer, chữ ký, aud, sub, exp và trust policy
    STS-->>W: Access token ngắn hạn
    W->>API: API request với access token
    API->>API: Xác minh token, audience và scope
    API-->>W: Kết quả được phép hoặc từ chối
```

RFC 8693 định nghĩa OAuth 2.0 Token Exchange, trong đó client có thể gửi `subject_token` và các tham số liên quan để đổi token theo chính sách AS. Tuy nhiên, việc dùng token exchange cho workload federation cần được AS hỗ trợ và cấu hình đúng profile. Một số nền tảng dùng endpoint hoặc grant riêng; không giả định mọi token endpoint đều chấp nhận cùng một loại assertion.

Ví dụ body theo mô hình token exchange (đã lược bỏ giá trị thực):

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<short-lived-workload-assertion>&
subject_token_type=urn:ietf:params:oauth:token-type:jwt&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

Các tham số được chấp nhận và cách xác thực client phụ thuộc cấu hình AS. Nếu workload exchange token cũng là một confidential OAuth client, AS có thể yêu cầu client authentication bổ sung như mTLS hoặc `private_key_jwt`; workload assertion không tự động thay thế mọi hình thức client authentication.

## 5. Trust policy phải ràng buộc đúng workload

Thiết lập federation quá rộng có thể khiến một workload không liên quan lấy token thay cho workload được phép. Trust policy cần ràng buộc nhiều thuộc tính, không chỉ kiểm tra chữ ký của issuer.

Các điều kiện thường cần kiểm tra:

| Điều kiện | Câu hỏi bảo mật |
| --- | --- |
| Issuer (`iss`) | Assertion đến từ đúng IdP/runtime issuer đã được phê duyệt? |
| Subject (`sub`) | Assertion đại diện đúng service account, workload hoặc pipeline cụ thể? |
| Audience (`aud`) | Assertion được phát hành cho đúng STS/AS, không phải một dịch vụ khác? |
| Thời hạn (`exp`, `iat`, `nbf`) | Assertion còn hiệu lực và thời gian hợp lý? |
| Tenant/namespace/project | Workload nằm trong phạm vi môi trường được phép? |
| Runtime attributes | Có đáp ứng điều kiện về service account, cluster, image hoặc môi trường triển khai không? |
| Client/resource mapping | Workload được phép nhận token cho đúng client và API nào? |

Không dùng wildcard rộng như “mọi subject từ issuer này” nếu chỉ một service account cần truy cập. Tránh cho workload ở môi trường development nhận token production chỉ vì cả hai cùng dùng một issuer. Tách trust policy theo môi trường và theo workload có quyền khác nhau.

### Audience của assertion và audience của access token

Hai audience này có mục đích khác nhau:

- Assertion đầu vào phải được phát hành cho STS/AS đang xác minh nó.
- Access token đầu ra phải dành cho resource server/API mà workload cần gọi.

Không dùng assertion có audience dành cho một API khác để đổi token, và không cấp access token có audience quá rộng. STS phải kiểm tra audience đầu vào theo trust configuration; resource server phải kiểm tra audience đầu ra của access token.

## 6. Gắn workload identity với OAuth client và quyền tối thiểu

Sau khi xác minh workload, AS cần quyết định nó được đại diện cho OAuth client nào và được cấp quyền gì. Có thể dùng mapping tường minh:

```text
Issuer:   https://runtime-id.example
Subject:  system:serviceaccount:orders:order-worker
Audience: https://sts.example.com
Mapping:  client_id = order-worker-client
Resource: https://inventory.api.example
Scopes:   inventory.read
```

Mapping nên cụ thể và được quản trị như một phần của cấu hình bảo mật. Không để workload tự gửi `client_id`, `scope` hoặc audience tùy ý rồi AS chấp nhận mà không kiểm tra policy. Client ID có thể là một tham số tra cứu, nhưng quyền cuối cùng phải đến từ trust binding và authorization policy.

Áp dụng least privilege:

- Cấp scope tối thiểu cho nhiệm vụ, ví dụ `inventory.read` thay vì `inventory.*`.
- Giới hạn resource/audience cho một API cụ thể.
- Tách danh tính giữa workload đọc dữ liệu, workload ghi dữ liệu và workload triển khai.
- Tách production, staging, development và từng tenant.
- Dùng access token có thời hạn ngắn, phù hợp rủi ro và khả năng làm mới.
- Không cấp quyền quản trị nền tảng cho workload chỉ cần gọi một API nghiệp vụ.

## 7. Bảo vệ assertion và access token

Assertion workload và access token đều là bearer credential nếu người giữ chúng có thể sử dụng mà không cần chứng minh thêm quyền sở hữu. Nếu bị đánh cắp, chúng có thể bị phát lại trong thời hạn còn hiệu lực.

Biện pháp bảo vệ:

- Chỉ lấy assertion qua identity endpoint hoặc API runtime được nền tảng bảo vệ; không đưa assertion vào log hoặc output pipeline.
- Yêu cầu audience cụ thể và TTL ngắn khi runtime hỗ trợ.
- Không lưu assertion trong image, source code, file cấu hình dài hạn hoặc artifact build.
- Hạn chế tiến trình và người dùng có thể đọc token file hoặc gọi metadata endpoint.
- Không truyền token qua query string; dùng header Authorization qua TLS.
- Giữ access token trong bộ nhớ hoặc kho bảo vệ phù hợp; giới hạn chia sẻ giữa workload.
- Dùng `jti`/replay protection nếu profile assertion hỗ trợ và AS có cơ chế kiểm tra; không tự giả định mọi JWT đều có chống replay.
- Không ghi `subject_token`, access token hoặc refresh token vào log, trace, crash dump và hệ thống giám sát.

Nếu nền tảng cấp token dạng file được mount vào container, cần giới hạn quyền đọc file, bảo vệ mount và bảo đảm token được cập nhật an toàn. Nếu dùng metadata service, phải ngăn truy cập trái phép từ tiến trình hoặc container không thuộc workload; kiểm tra cấu hình network và cơ chế chống SSRF theo hướng dẫn nền tảng.

## 8. Vòng đời ngắn hạn, làm mới và thu hồi

Workload identity thường dựa trên credential ngắn hạn được runtime cấp lại. Cần tách vòng đời của ba đối tượng:

| Đối tượng | Vòng đời | Hành động khi hết hạn hoặc bị thu hồi |
| --- | --- | --- |
| Runtime assertion | Ngắn hạn, do IdP/runtime cấp | Lấy assertion mới qua cơ chế identity đã được cấp. |
| OAuth access token | Theo TTL do AS cấp | Xin token mới bằng cơ chế federation/token exchange hoặc grant được hỗ trợ. |
| Trust binding/workload principal | Cấu hình dài hạn do quản trị viên quản lý | Vô hiệu hóa binding, service account hoặc workload identity khi không còn tin cậy. |

Không nhất thiết cấp refresh token dài hạn cho workload nếu runtime có thể cấp assertion mới và workload có thể exchange lại. Điều này giảm credential có thể tồn tại lâu sau khi workload ngừng hoạt động. Nếu AS cấp refresh token, cần có lý do rõ ràng, ràng buộc client và áp dụng rotation/revocation phù hợp.

Access token JWT được xác minh cục bộ có thể còn được chấp nhận đến `exp` nếu API không kiểm tra trạng thái hoặc không có cơ chế thu hồi bổ sung. Khi cần vô hiệu hóa sớm, tổ chức có thể dùng token ngắn hạn hơn, introspection, denylist/session version, token revocation hoặc cơ chế policy cập nhật nhanh theo khả năng hệ thống.

## 9. Triển khai trên container, VM và CI/CD

### Container và Kubernetes-like runtime

Workload có thể dùng service account identity được runtime cấp token có audience và thời hạn giới hạn. Cần:

- Tạo service account riêng cho từng workload có quyền khác nhau.
- Không gắn service account quyền cao cho mọi pod.
- Dùng projected/short-lived token nếu nền tảng hỗ trợ; tránh token service account tĩnh lâu dài.
- Ràng buộc federation theo issuer, namespace, service account và audience.
- Không mount credential vào container không cần truy cập.
- Kiểm soát ai có quyền tạo pod hoặc thay đổi service account, vì quyền đó có thể cho phép chạy workload dưới danh tính mạnh hơn.

### Máy ảo và managed runtime

Gắn managed identity riêng cho workload hoặc nhóm nhiệm vụ. Giới hạn quyền truy cập identity endpoint và kiểm tra audience/resource khi lấy token. Tránh dùng một identity quản trị chung cho toàn bộ VM trong cùng subnet.

### CI/CD pipeline

Pipeline có thể nhận identity token ngắn hạn từ hệ thống CI rồi exchange để truy cập cloud hoặc deployment API. Trust policy nên ràng buộc repository/project, workflow, branch/tag, environment và chủ thể phát hành. Không cấp quyền production cho mọi pipeline hoặc mọi branch; yêu cầu approval và tách quyền build khỏi quyền deploy khi cần.

Ví dụ, pipeline chỉ được triển khai production khi workflow chạy từ repository đã phê duyệt và environment đã qua bước approval. Token từ pull request không đáng tin cậy không nên nhận cùng quyền như pipeline release.

## 10. Xử lý workload bị compromise

Nếu một pod, VM, runner hoặc service account bị chiếm quyền, attacker có thể yêu cầu runtime cấp assertion mới khi workload vẫn được xem là hợp lệ. Vì vậy, chỉ chờ token hết hạn có thể không đủ.

Quy trình phản ứng nên:

1. Xác định workload principal, issuer, subject, client mapping, resource và scope bị ảnh hưởng.
2. Dừng hoặc cô lập workload/runner bị xâm nhập.
3. Vô hiệu hóa service account, managed identity assignment hoặc federation trust binding liên quan.
4. Thu hồi access token/refresh token liên quan nếu AS và API hỗ trợ; giảm thời hạn token và cập nhật policy khi cần.
5. Kiểm tra audit log của STS/AS, token issuance và resource server để xác định API, dữ liệu và thời điểm bị truy cập.
6. Xoay credential bổ sung nếu private key, certificate hoặc secret khác cũng bị lộ.
7. Tạo workload identity mới hoặc khôi phục từ môi trường sạch, với policy đã được rà soát.
8. Ghi nhận sự cố và kiểm tra xem quyền của workload có rộng hơn nhiệm vụ cần thiết hay không.

Nếu chỉ xóa public key hoặc cấu hình federation nhưng token cũ còn hiệu lực, API có thể tiếp tục chấp nhận token đó cho đến khi hết hạn. Cần biết rõ thời gian propagation của policy, cache JWKS, introspection và revocation trong nền tảng.

## 11. Ví dụ: worker xử lý đơn hàng gọi Inventory API

Một `order-worker` chạy trong namespace `orders` cần đọc tồn kho. Trước đây nhóm vận hành lưu client secret tĩnh trong biến môi trường của deployment. Khi hạ tầng hỗ trợ workload identity federation, nhóm có thể chuyển sang quy trình sau:

1. Nền tảng cấp cho service account `orders/order-worker` một assertion ngắn hạn có issuer và audience dành cho STS.
2. AS đã cấu hình trust chỉ chấp nhận subject `system:serviceaccount:orders:order-worker` từ issuer cluster production.
3. Worker lấy assertion qua runtime, không chứa secret dài hạn trong image hoặc manifest.
4. Worker gửi assertion đến STS để exchange lấy access token cho audience `https://inventory.api.example` với scope `inventory.read`.
5. STS xác minh chữ ký, issuer, subject, audience, thời hạn và mapping của workload; chỉ cấp quyền đọc tồn kho.
6. Worker gọi Inventory API bằng access token qua TLS.
7. Khi token sắp hết hạn, worker lấy assertion mới từ runtime và exchange lại theo policy.
8. Nếu service account bị xâm nhập, đội vận hành vô hiệu hóa trust binding, dừng workload và xử lý token đã cấp.

Trong thiết kế này, secret dài hạn được loại khỏi cấu hình ứng dụng. Danh tính được gắn với runtime và scope được giới hạn theo nhiệm vụ. Nếu workload chạy ở namespace khác hoặc dùng service account khác, STS từ chối exchange trừ khi có trust binding riêng được phê duyệt.

## 12. Khi nào workload identity chưa khả dụng?

Không phải mọi môi trường đều có identity provider hoặc federation endpoint phù hợp. Với hệ thống cũ hoặc nhà cung cấp không hỗ trợ workload identity, có thể cần tiếp tục dùng credential client truyền thống trong thời gian chuyển đổi.

Khi chưa thể chuyển đổi:

- Dùng client authentication phù hợp cho confidential client, ưu tiên cơ chế có thể quản lý vòng đời tốt.
- Lưu secret/private key trong secret manager hoặc KMS/HSM; không đóng gói vào image.
- Cấp credential riêng cho từng workload và môi trường.
- Xoay secret định kỳ, có overlap và giám sát.
- Giới hạn scope, audience và TTL access token.
- Lập kế hoạch chuyển sang workload identity khi nền tảng hỗ trợ.

Không tự xây dựng một metadata endpoint không được bảo vệ rồi gọi đó là workload identity. Nếu chưa có nguồn danh tính runtime đáng tin cậy và trust policy được kiểm soát, việc đổi tên secret thành “identity token” không làm mô hình an toàn hơn.

## 13. Checklist thiết kế workload identity

- [ ] Xác định workload principal cụ thể cho từng service, job, namespace và môi trường.
- [ ] Nguồn assertion/credential do runtime hoặc IdP được tin cậy cấp; không nhúng secret dài hạn trong artifact.
- [ ] Federation trust ràng buộc chính xác issuer, subject, audience và thuộc tính môi trường.
- [ ] Audience assertion dành cho STS/AS; audience access token dành cho API đích.
- [ ] Mapping workload sang OAuth client và resource được quản trị rõ ràng.
- [ ] Scope và quyền chỉ đủ cho nhiệm vụ; tách read/write/admin và production/non-production.
- [ ] Assertion và access token có TTL phù hợp, được làm mới qua kênh tin cậy.
- [ ] Không giả định workload assertion tự động thay thế mọi client authentication hoặc trở thành access token.
- [ ] Bảo vệ token file, metadata endpoint, network path và log.
- [ ] Có audit trail để truy vết workload principal, token exchange và API access.
- [ ] Có quy trình disable workload identity, thu hồi token và cô lập runtime khi compromise.
- [ ] Nếu chưa hỗ trợ workload identity, bảo vệ và xoay credential hiện tại; không tự tạo cơ chế federation thiếu trust.

Thay secret dài hạn bằng workload identity giúp gắn quyền truy cập với workload thực sự đang chạy và giảm số bí mật phải phân phối thủ công. Mô hình chỉ an toàn khi issuer, subject, audience và trust policy được ràng buộc chặt; token được cấp ngắn hạn với quyền tối thiểu; và tổ chức có khả năng thu hồi danh tính workload khi runtime bị xâm nhập.
