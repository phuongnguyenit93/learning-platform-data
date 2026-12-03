# Thu hồi quyền khi service thay đổi

## 1. Case study: thay đổi service nhưng quyền cũ vẫn hoạt động

Một nền tảng SaaS quản lý hóa đơn có dịch vụ `billing-service` vừa xử lý thanh toán, vừa tạo chứng từ và xuất báo cáo. Theo kế hoạch hiện đại hóa, nhóm tách phần xuất dữ liệu thành `invoice-export-service`, thay đổi API nội bộ và chuyển các job cũ sang queue mới. Việc triển khai thành công: endpoint mới trả lời, worker mới nhận message, dashboard không báo lỗi.

Tuy nhiên, service account cũ của `billing-service` vẫn có quyền **đọc toàn bộ hóa đơn và ghi file xuất**. Một token truy cập còn hiệu lực, một queue consumer cũ chưa bị dừng hoặc một đường gọi nội bộ chưa được đóng có thể tiếp tục thực hiện công việc mà kiến trúc mới đã chuyển sang service khác. Đây là dạng rủi ro **quyền tồn dư sau thay đổi kiến trúc**.

Vấn đề không chỉ là đổi role IAM. Khi service thay đổi, quyền có thể tồn tại ở nhiều tầng:

- **Danh tính workload:** service account, chứng chỉ, API key, token đang lưu trong tiến trình.
- **Ủy quyền người dùng:** role/scope được truyền qua access token, delegation hoặc phiên làm việc.
- **Đường mạng:** policy service mesh, ingress, egress, firewall, allowlist, đường admin.
- **Quyền tài nguyên:** database grant, row-level policy, object storage, encryption key, queue topic.
- **Quyền vận hành:** CI/CD, secret manager, release controller, break-glass.
- **Capability đã phát hành:** pre-signed URL, job ticket, signed message, token với thời hạn dài.
- **Các bản sao và tác vụ đang chạy:** cache, sidecar, long-running job, cron, consumer cũ, bản deployment rollback.

**Thu hồi quyền khi service thay đổi** là quá trình xác định chính xác quyền nào không còn hợp lệ, dừng các điểm sử dụng chúng, bảo đảm việc thu hồi có hiệu lực đúng thời điểm và kiểm tra toàn bộ đường truy cập, đồng thời giữ các chức năng hợp lệ tiếp tục hoạt động.

Case study này sử dụng hệ thống, tên role, mốc thời gian và số liệu **giả định để học tập**. Không phải mô tả một vụ việc đã xảy ra hoặc cấu hình sẵn có của sản phẩm.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, bài học minh họa các nguyên tắc:

1. **Đặc quyền tối thiểu:** sau khi chức năng tách khỏi service, service cũ không tiếp tục giữ quyền cũ chỉ để “phòng khi cần rollback”.
2. **Mặc định an toàn:** service không có grant tường minh hoặc không xác minh được trạng thái quyền thì không được thực hiện hành động nhạy cảm.
3. **Phòng vệ chiều sâu:** thu hồi tại identity, policy, network, data plane và storage thay vì chỉ xóa một biến môi trường.
4. **Xử lý lỗi theo hướng bảo vệ:** timeout, mất control plane hoặc cache stale không tự phục hồi quyền đã thu hồi.
5. **Ranh giới tin cậy:** mỗi service, queue, workload và tenant là một vùng cần xác thực/ủy quyền thích hợp.
6. **Giảm bề mặt tấn công:** xóa đường gọi cũ, tài khoản dùng chung, secret và policy mở rộng không còn cần thiết.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **thu hồi grant**, **vô hiệu credential**, **dừng phiên**, **chặn đường thực thi** và **xóa quyền tài nguyên**.
- Lập bản đồ quyền trước/sau khi tách, đổi tên, gộp, chuyển vùng hoặc ngừng một service.
- Xác định chủ thể, object, action, scope, trust boundary và **điểm thực thi thực tế**.
- Thiết kế hợp đồng thu hồi có mốc hiệu lực, xử lý request đang chạy và phân vùng mạng.
- Kiểm soát IAM, token, database, message queue, cache, capability và quyền triển khai trong migration.
- Kiểm thử rằng service cũ không còn đường đọc/ghi, đồng thời service mới chỉ có quyền cần thiết.
- Tổ chức rollout, rollback, audit, containment và bằng chứng hoàn tất việc thu hồi.

## 2. Vì sao thay đổi topology không tự thu hồi quyền?

Trong thiết kế phân tán, **service discovery, network routing và authorization là các cơ chế khác nhau**. Khi DNS hoặc router không còn chuyển traffic tới service cũ, quyền truy cập của danh tính service đó có thể vẫn tồn tại ở database, queue hoặc bucket. Nếu một workload còn chạy, một scheduled job được kích hoạt lại hoặc credential cũ bị lộ, những quyền đó có thể bị sử dụng.

Một trường hợp khác: nhóm đổi tên `billing-service` thành `billing-core`. Tên container thay đổi, nhưng token do nhà cung cấp danh tính cấp cho service account cũ vẫn hợp lệ tới khi hết hạn. Nếu bên nhận chỉ kiểm tra chữ ký token mà không kiểm tra `audience`, `subject`, scope và trạng thái thu hồi, “đổi tên service” không chặn được quyền cũ.

### 2.1. Các thay đổi kiến trúc có thể làm quyền bị lệch

| Thay đổi | Quyền cần kiểm tra | Nguy cơ nếu bỏ sót |
| --- | --- | --- |
| **Tách service** | Grant của workload cũ và mới, queue producer/consumer, DB, object store | Cả hai service giữ quyền rộng |
| **Gộp service** | Hai bộ quyền trước đây, owner và đường quản trị | Quyền được cộng dồn vô điều kiện |
| **Đổi workload identity** | Principal cũ, token, cert, API key, policy theo subject | Caller cũ tiếp tục được nhận |
| **Đổi tenant model** | Tenant scope trong DB, token, cache, policy | Truy cập nhầm dữ liệu tenant khác |
| **Đổi vùng/cluster** | Role binding ở cả vùng cũ/mới, replication, routes | Một vùng dùng policy cũ |
| **Đổi queue/topic** | Producer/consumer grants, dead-letter/retry paths | Worker cũ vẫn nhận message |
| **Đổi database/schema** | DB roles, stored procedures, connection string | Role cũ vẫn có toàn quyền |
| **Đổi đối tác hoặc SDK** | API key, webhook secret, network allowlist, egress | Tích hợp cũ vẫn gọi tài nguyên |
| **Decommission** | Danh tính, role, secrets, endpoints, jobs, storage, CI | Tài khoản mồ côi trở thành đường tấn công |
| **Rollback** | Phiên bản identity/policy được phép, phạm vi credential | Bản cũ tái kích hoạt quyền đã cấm |

### 2.2. Không đồng nhất “secret bị xóa” với “quyền đã thu hồi”

Xóa API key khỏi file cấu hình không vô hiệu hóa một bản sao đã bị lấy trước đó. Thu hồi quyền ở hệ thống phát hành, thay/revoke credential khi cần và bảo vệ tài nguyên ở bên nhận mới ngăn việc sử dụng tiếp. Tương tự:

- Xóa deployment không tự xóa quyền IAM của service account.
- Xóa ACL của queue không tự làm dừng job đã được lấy về xử lý.
- Gỡ role trong identity store không tự xóa claim đang nằm trong JWT còn hạn.
- Xóa một pre-signed URL trong log không làm URL đã trao hết hiệu lực.
- Thay policy nguồn không chứng minh các PEP ở mọi vùng đã kích hoạt bản mới.

Vì vậy, phải quản lý **cấp quyền, thời hạn hiệu lực, khả năng sử dụng và đường tới tài nguyên** riêng biệt.

## 3. Thuật ngữ: grant, credential, session, capability và enforcement

| Thành phần | Bản chất | Thu hồi thực sự cần gì? |
| --- | --- | --- |
| **Principal / workload identity** | Danh tính của user/service/job | Vô hiệu danh tính nếu không còn sử dụng; ngăn principal xác thực theo chính sách |
| **Grant / entitlement** | Quyền subject thực hiện action trên resource/scope | Bỏ hoặc thu hẹp binding tại nguồn có thẩm quyền và mọi nơi thực thi |
| **Credential** | Bí mật/chứng chỉ dùng chứng minh danh tính | Revoke/rotate ở issuer/verifier và xử lý các bản còn tồn tại |
| **Access token** | Bằng chứng quyền/danh tính tại thời điểm được cấp | Expiry, introspection, epoch hoặc kiểm tra trạng thái theo yêu cầu |
| **Session / connection** | Phiên đã xác thực và kết nối đang hoạt động | Định nghĩa có chấm dứt/kiểm tra lại khi quyền thay đổi hay không |
| **Capability** | Handle/URL/token trao quyền trên object/action nhất định | Hết hạn, scope chặt hoặc cơ chế thu hồi ở nơi thực thi |
| **Policy artifact** | Bộ quy tắc hoặc snapshot kiểm tra quyền | Kích hoạt phiên bản đủ mới, chống replay/rollback |
| **PEP** | Điểm thực thi quyết định cấp quyền | Bảo đảm mọi đường đến tài nguyên đều bị kiểm soát |
| **Resource permission** | DB grant, bucket ACL, KMS key use, queue ACL | Thu hồi hoặc giới hạn ở nguồn tài nguyên tương ứng |

**Revocation** là sự thay đổi trạng thái hợp lệ của một quyền theo một hợp đồng. Mục tiêu phải đủ rõ để kiểm chứng: **quyền nào**, của **chủ thể nào**, đối với **tài nguyên/hành động nào**, **từ thời điểm nào**, và trong điều kiện lỗi nào hành động không được tiếp tục.

### 3.1. Phân biệt hai trục thu hồi

Một request xuất hóa đơn thường có ít nhất hai principal:

1. **Người dùng gốc:** subject có quyền yêu cầu export của tenant.
2. **Workload thực hiện:** service account của export worker được phép đọc nguồn và ghi vào bucket.

Thu hồi quyền của người dùng không tự làm mất IAM grant của worker. Thu hồi IAM grant của service account cũng không tự xóa queue message và quyền của người dùng. Thiết kế cần bảo vệ **cả quyền được ủy nhiệm từ người dùng lẫn quyền kỹ thuật của workload**, ở đúng thời điểm tạo side effect.

### 3.2. Thu hồi một quyền không có nghĩa xóa toàn bộ vai trò

Khi `billing-service` không còn xuất file, có thể cần thu hồi `objectstorage:PutObject` cho prefix `exports/*` nhưng vẫn giữ quyền ghi log hoặc đọc metadata hóa đơn theo scope cần thiết. Xóa toàn bộ service identity có thể làm ngừng các tác vụ còn hợp lệ.

**Least privilege** yêu cầu xác định tập grant tối thiểu cho chức năng còn lại, không chỉ “giảm số role”. Quyền cũ phải được truy vết tới hành động thật, chủ sở hữu và phương án thay thế.

## 4. Bối cảnh chi tiết: từ billing monolith đến các service riêng

### 4.1. Kiến trúc trước thay đổi

~~~text
                 [User / Tenant A]
                        |
                        v
                    [Gateway]
                        |
                        v
                 [billing-service]
               account: billing-svc
                  /    |     \
                 v     v      v
          [Invoice DB] [Export Queue] [Object Bucket]
                |
                v
          [Shared tenant data]

  billing-svc có quyền đọc/sửa invoice, tạo export,
  ghi object, tiêu thụ queue và đọc một số secrets.
~~~

Thiết kế giả định này tích lũy quyền theo thời gian. Khả năng tồn tại những đường admin và batch sử dụng cùng principal `billing-svc` khiến rất khó xác định một grant được dùng bởi chức năng nào.

### 4.2. Kiến trúc mục tiêu

~~~text
                        [API Gateway]
                              |
                   +----------+-----------+
                   |                      |
                   v                      v
            [billing-core]          [export-api]
           billing-core-sa          export-api-sa
                   |                      |
                   v                 [Export Queue]
             [Invoice DB]                 |
                                          v
                                   [export-worker]
                                   export-worker-sa
                                        /   \
                                       v     v
                               [Invoice Read API]
                               [Restricted Bucket]
~~~

**Mục tiêu tách quyền:** `billing-core-sa` không còn `export.submit`/ghi bucket; `export-api-sa` chỉ tạo job trong tenant hợp lệ; `export-worker-sa` chỉ tiêu thụ queue đã định và ghi prefix riêng, truy xuất hóa đơn qua interface được kiểm soát. Service account `billing-svc` cũ phải được xác định là còn cần cho đường legacy nào trước khi vô hiệu hóa.

Không có yêu cầu phải dùng một mô hình topology duy nhất. Có thể giữ một database nhưng tách quyền hoặc dùng một service trung gian để giảm phạm vi truy cập. Điều quan trọng là **không để principal mới kế thừa tất cả grants của principal cũ theo quán tính**.

### 4.3. Dữ liệu và quyền nhạy cảm

| Tài sản | Dữ liệu/hành động nhạy cảm | Chủ sở hữu kiểm soát |
| --- | --- | --- |
| Invoice DB | Đọc hóa đơn theo tenant, thay số tiền/trạng thái | Billing domain + DBA |
| Export Queue | Gửi/nhận job với principal và scope hợp lệ | Messaging platform |
| Export Bucket | Ghi/tải/xóa artifact có dữ liệu nhạy cảm | Data platform |
| Identity/Entitlements | Role người dùng, workload identity, token | IAM/Identity team |
| Policy Registry | Rule cấp quyền trên action/tenant/object | Security + domain owner |
| Secret Store | Credentials đến DB, queue, provider | Platform Security |
| CI/CD | Build, deploy, rollback và quyền đổi role | Release engineering |

Một thay đổi service có thể ảnh hưởng tất cả chủ sở hữu này. Không xác định ownership sẽ dễ tạo “khoảng trống trách nhiệm”: nhóm API tưởng IAM đã thu hồi, nhóm IAM tưởng deploy đã xóa service, còn storage vẫn chấp nhận credential cũ.

## 5. Xây ma trận quyền trước và sau thay đổi

### 5.1. Ma trận subject–action–resource

Giả sử mục tiêu vận hành:

| Principal | `invoice.read` tenant-scoped | `invoice.update` | `export.enqueue` | `export.consume` | `bucket.put` |
| --- | --- | --- | --- | --- | --- |
| `billing-svc` (legacy) | Trước: có | Trước: có | Trước: có | Trước: có | Trước: có |
| `billing-core-sa` | Sau: có theo scope | Sau: có theo policy | Sau: không | Sau: không | Sau: không |
| `export-api-sa` | Sau: metadata tối thiểu nếu cần | Sau: không | Sau: có theo tenant/job | Sau: không | Sau: không |
| `export-worker-sa` | Sau: có qua read interface hẹp | Sau: không | Sau: không | Sau: có trên queue đích | Sau: có trên prefix riêng |
| `support-admin` | Chỉ theo ticket đặc quyền | Không theo mặc định | Không theo mặc định | Không | Không |

Các ô “có” ở bảng là **yêu cầu minh họa**, không phải tên quyền của một IAM product cụ thể. Mỗi grant thực cần được chi tiết hóa theo resource ARN/path, action, tenant, môi trường và điều kiện.

### 5.2. Phân tích phần dư bằng tập hợp

Gọi:

- \(G_{\text{before}}(s)\): tập grants trước thay đổi của service \(s\).
- \(G_{\text{required}}(s)\): tập grants tối thiểu sau thay đổi.
- \(G_{\text{residual}}(s)\): grants vẫn đang có nhưng không còn cần.

Khi đó:

\[
G_{\text{residual}}(s) =
G_{\text{before}}(s)\setminus G_{\text{required}}(s)
\]

Đây chỉ là bước **đối chiếu quyền khai báo**. Quyền có hiệu lực thực tế còn phụ thuộc role inheritance, resource policies, group membership, deny/allow precedence, temporary credentials và cấu hình ở nơi nhận. Một grant có thể nằm ngoài IAM role được xem xét nhưng vẫn cho phép qua **bucket policy hoặc DB owner grant**.

### 5.3. Kiểm tra “effective permissions”

Tập quyền thực tế nên được kiểm tra từ các nguồn:

1. Role/service account và nhóm role liên quan.
2. Resource-based policy ở database, queue, bucket, KMS hoặc API downstream.
3. Network admission và service-mesh authorization.
4. Credentials/token đã cấp và hạn sử dụng.
5. Bất kỳ đường impersonation/delegation/cross-account nào.
6. Các workflow đặc quyền: cron, admin, break-glass, migration, rollback.

**Đừng kết luận “đã thu hồi” chỉ từ diff của một IAM file.** Cần quan sát bên nhận có từ chối yêu cầu bằng danh tính cũ hay không.

## 6. Viết bất biến bảo mật và hợp đồng thu hồi

Trước khi triển khai, cần thống nhất điều kiện nào buộc phải đúng bất kể route, vùng, queue hay phiên bản service.

### 6.1. Các bất biến cho case study

1. **Không còn quyền dư:** sau mốc cutover được xác nhận, `billing-svc` không đọc hoặc ghi export artifact nếu chức năng đó đã chuyển đi.
2. **Không có đường bypass:** endpoint cũ, admin route, scheduler hoặc worker cũ không được thực hiện export trái chính sách.
3. **Không vượt tenant:** mỗi job và object được truy xuất thuộc scope tenant được xác minh; service credential không tự tạo quyền trên dữ liệu người dùng.
4. **Không dùng grant đã thu hồi:** mọi quyết định mới về export theo contract phải tôn trọng revocation, kể cả token còn hạn hoặc cache ở vùng khác.
5. **Không tự allow khi lỗi:** PDP/IAM/entitlement store timeout, message thiếu thuộc tính, policy không hợp lệ hoặc credential bị từ chối không dẫn đến thực thi.
6. **Không rollback làm mở quyền:** bản deployment cũ không được phép dùng lại danh tính đã vô hiệu hoặc policy chứa đường yếu.
7. **Audit truy vết được:** các quyết định deny/allow và thay đổi grant có đủ bằng chứng để đối chiếu với mốc triển khai.

### 6.2. Xác định chính xác thời điểm hiệu lực

Các khái niệm cần tách:

| Mốc | Sự kiện | Điều nó **chưa** chứng minh |
| --- | --- | --- |
| \(T_{\text{request}}\) | Owner gửi yêu cầu thu hồi | Policy ở nguồn đã thay đổi |
| \(T_{\text{commit}}\) | Nguồn quản trị ghi nhận thay đổi grant | Mọi bên nhận đã chặn |
| \(T_{\text{propagate}}\) | Bản cập nhật được gửi/nhận ở PEP | PEP đang dùng revision mới |
| \(T_{\text{enforce}}\) | Điểm thực thi xác nhận chuyển sang trạng thái mới | Mọi request in-flight bị dừng |
| \(T_{\text{cutover}}\) | Traffic/job đã chuyển sang service mới theo hợp đồng | Không còn cron hoặc đường access cũ |
| \(T_{\text{verify}}\) | Negative tests và kiểm tra quyền thực tại tài nguyên đạt | Không có rủi ro mới sau thay đổi sau này |

Không nên gọi \(T_{\text{commit}}\) là “quyền đã bị thu hồi khắp hệ thống” nếu architecture chỉ có **eventual consistency** và còn các token được chấp nhận offline.

### 6.3. Thiết kế hợp đồng có thể kiểm thử

Ví dụ một yêu cầu mạnh:

> “Sau khi cutover được xác nhận thành công, mọi thao tác tạo export mới bằng `billing-svc` đều bị từ chối ở queue, Invoice Read API và bucket, kể cả khi token cũ chưa hết hạn. Các export job đã chạy trước cutover được xử lý theo một chính sách in-flight được phê duyệt riêng.”

Để đáp ứng yêu cầu này, hệ thống có thể cần **guardrail ở tài nguyên**, **kiểm tra trạng thái hiện hành tại PEP** hoặc **vô hiệu credential ở bên nhận**, chứ không thể dựa vào TTL token. Nếu không có cơ chế chặn phù hợp khi phân vùng mạng, phải sửa hợp đồng hoặc chặn hành động nhạy cảm trong vùng không xác minh được.

### 6.4. In-flight requests và long-running jobs

Một job export bắt đầu trước cutover và chạy 30 phút. Cần định nghĩa:

- Cho hoàn tất theo phiên quyền còn hạn hay yêu cầu hủy ngay?
- Nếu hủy, dọn file tạm và hạn chế truy cập phần dữ liệu đã tạo thế nào?
- Nếu chỉ kiểm tra quyền khi bắt đầu, có được phép tiếp tục sau khi revoke không?
- Request đang ở transaction DB có phải rollback, chờ hoàn thành hoặc kiểm tra lại?
- Khi job retry hoặc được chuyển queue, có coi là thao tác mới hay không?

**Một quyết định allow ở T1 không tự là quyền thực thi mãi ở T2.** Với hành động nhạy cảm, thiết kế có thể cần kiểm tra lại ở checkpoint hoặc tại nơi truy cập tài nguyên, theo contract đã được định nghĩa.

## 7. Workload identity: chuyển danh tính mà không kế thừa đặc quyền

Khi tách service, mỗi workload cần **danh tính riêng** để nơi nhận phân biệt ai đang gọi. Nếu `billing-core` và `export-worker` tiếp tục dùng credential chung, việc thu hồi riêng quyền export của service cũ có thể đồng thời làm ngừng service mới hoặc không thực hiện được vì khó phân biệt hai bên.

### 7.1. Danh tính công việc và danh tính người dùng

Một service có thể nhận request **thay mặt user**, nhưng việc xác thực workload và kiểm tra quyền user là hai phép khác nhau:

~~~text
                  User: alice / tenant-A
                       |
                       | user session / delegated scope
                       v
                export-api-sa
                       |
                       | signed, scoped job metadata
                       v
                export-worker-sa
                       |
                       | workload authentication
                       v
                 Invoice Read API
                       |
                  object authorization
                       v
                 Invoice resource
~~~

Export worker được xác thực là workload hợp lệ chỉ chứng minh **worker được phép gọi interface**, không chứng minh **Alice vẫn có quyền xuất invoice cụ thể**. Cần ghép identity workload với scope ủy nhiệm và trạng thái quyền hiện hành, tùy hợp đồng nghiệp vụ.

### 7.2. Kế hoạch đổi principal

1. Cấp danh tính mới `billing-core-sa`, `export-api-sa`, `export-worker-sa` với permission tối thiểu theo công việc.
2. Gắn permission vào **đúng resource/action**; không sao chép toàn bộ role của `billing-svc`.
3. Đảm bảo trust policy chỉ cho workload đã xác minh nhận danh tính mới.
4. Xác minh token `issuer`, `audience`, `subject`, `expiry` và `scope` tại bên nhận tương ứng.
5. Deploy đường mới và chạy test hành vi hợp lệ.
6. Thu hồi grants của danh tính cũ tại các nguồn và resource policies.
7. Kiểm thử request với principal cũ phải bị từ chối ở từng điểm thực thi.
8. Khi không còn phụ thuộc hợp lệ, vô hiệu/xóa principal cũ theo quy trình quản trị.

Nếu môi trường có service mesh hoặc identity runtime như SPIFFE, việc chuyển đổi vẫn cần kiểm tra **định danh workload được cấp đúng pod/process**, cách xác minh audience và liệu policy ở bên nhận vẫn cho phép tên identity cũ hay không. Không tin tên Kubernetes Deployment là một bằng chứng phân quyền nếu service account hoặc policy không đổi.

### 7.3. Nguy cơ quyền bị hợp nhất ngoài ý muốn

Một lỗi có thể xảy ra khi gộp service là tạo `combined-sa` có **hợp của hai tập grants**:

~~~text
Service A: read invoice metadata
Service B: write export files

Combined service (naive):
  read all invoices + write all exports
~~~

Nếu một route chỉ cần đọc metadata bị lạm dụng, attacker có thể giành đường ghi export thông qua cùng runtime. Có thể cần tách process, role tạm thời theo tác vụ, adapter giới hạn quyền hoặc giữ một boundary riêng, thay vì gộp toàn bộ danh tính. **Refactor không phải lý do tự động cộng dồn quyền.**

### 7.4. Các trường hợp thay đổi tên nhưng không đổi quyền thực

| Hiện tượng | Rủi ro | Bằng chứng cần có |
| --- | --- | --- |
| Đổi Deployment nhưng dùng lại ServiceAccount | Identity ở bên nhận không đổi | Token subject, runtime identity, IAM binding |
| Tạo ServiceAccount mới nhưng gắn role cũ | Privilege creep | Diff effective grants |
| Tách service nhưng dùng chung API key của đối tác | Không thu hồi độc lập | Key inventory, quyền issuer và luồng sử dụng |
| Đổi certificate nhưng giữ ACL cho subject cũ | Mọi credential cũ có thể vẫn được tin | Verifier trust policy, deny test |
| Xóa pod cũ nhưng cron vẫn có thể spawn workload cũ | Quyền xuất hiện lại qua lịch chạy | Scheduler inventory và deployment permissions |

## 8. Token, session, cache và bằng chứng thu hồi

Khi service đổi danh tính hoặc role, nhiều token được phát hành **trước khi** bản ghi quyền thay đổi. Kiểm tra chữ ký thành công chỉ chứng minh token do issuer được tin phát hành và chưa bị sửa; nó không tự bảo đảm quyền trong token vẫn là quyền hiện hành.

### 8.1. Những giới hạn của JWT tự chứa

Giả định token:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "billing-svc",
  "aud": "invoice-read-api",
  "scope": "invoice.read invoice.export",
  "iat": 1796275800,
  "exp": 1796279400
}
~~~

Đây là payload minh họa, **không phải token thực**. Nếu service cũ bị thu hồi quyền export ở phút thứ 10 nhưng token còn hạn gần một giờ, bên nhận chỉ kiểm `iss/aud/exp/signature` có thể vẫn chấp nhận scope cũ. Mức bảo đảm thu hồi phải được định nghĩa rõ:

- **Hết hạn tự nhiên:** sau thời hạn token; đơn giản nhưng không hỗ trợ thu hồi ngay.
- **Introspection / online authorization:** bên nhận hỏi nguồn quyền/phiên hiện hành; cần bảo đảm về consistency và khả dụng.
- **Revocation list hoặc epoch:** từ chối token không đạt revision/epoch tối thiểu; nguồn epoch phải đáng tin và đủ mới.
- **Credential rotation:** thay khóa/key hoặc identity theo quy trình; cần xử lý verifier, các token đã phát hành và các ứng dụng cùng dùng khóa.
- **Guardrail tại resource:** chặn principal cũ ngay ở API/DB/queue/storage khi token còn hạn, nếu cơ chế đó có tính nhất quán phù hợp.

Đừng tùy tiện hủy toàn bộ signing key dùng chung nhiều service chỉ để thu hồi một principal, vì có thể ngắt các dịch vụ hợp lệ. **Thu hồi nên có phạm vi đủ hẹp**; nếu nghi lộ khóa cấp token, phạm vi xử lý có thể phải rộng hơn theo sự cố thực.

### 8.2. Sai lầm phổ biến ở cache

~~~typescript
// SAI: cache allow theo tên service mà không có revision/scope/action.
const permitted = await authzCache.get("billing-svc");
if (permitted === true) {
  await objectStore.writeObject(exportFile);
}
~~~

Một quyết định allow ở thời điểm T1 có thể không còn hợp lệ ở T2 sau khi policy hoặc grant thay đổi. Nếu cache được dùng, cần cân nhắc:

~~~text
cache_key dimensions:
    trusted_subject
    action
    target_resource + tenant_scope
    policy_digest / epoch
    entitlement_revision
    relevant_context

expiry conditions:
    authorized maximum staleness
    revocation / version change
    token/session expiry
    change of target resource state
~~~

Ví dụ trên là danh sách biến cần xét, không phải công thức đủ cho mọi hệ thống. Trong tác vụ xuất dữ liệu nhạy cảm, **không cache allow** hoặc dùng online check có thể là lựa chọn phù hợp hơn. Dùng TTL 5 phút có nghĩa vẫn có thể chấp nhận trạng thái cũ trong một cửa sổ; không được hứa thu hồi tức thì dựa vào TTL.

### 8.3. State của kết nối lâu dài

Không chỉ token HTTP: DB connection, gRPC stream hoặc session ở message broker có thể tiếp tục sống sau khi đổi grant. Cần biết:

- Bên nhận kiểm quyền lúc **mở kết nối** hay mỗi lần thao tác?
- Một connection pool có dùng lại session đã gán identity/tenant cũ không?
- Một service mesh policy mới có áp vào stream đã mở hay chỉ kết nối mới?
- Worker đã nhận message từ queue trước khi ACL thay đổi thì có thể hoàn tất công việc không?
- Kết nối cũ bị đóng/reauthenticate theo điều kiện nào?

Để chứng minh một contract thu hồi mạnh, có thể cần **đóng phiên**, kiểm lại tại mỗi thao tác nhạy cảm hoặc guardrail ở tài nguyên. Không suy rằng sửa một ACL sẽ lập tức dừng mọi stream đang có.

### 8.4. Revocation epoch và anti-rollback

Trong thiết kế có policy epoch, một nguồn có thẩm quyền phát hành revision tăng đơn điệu theo phạm vi:

~~~json
{
  "principal": "billing-svc",
  "resource_scope": "invoice-export",
  "min_allowed_epoch": 57,
  "revoked_actions": ["export.enqueue", "bucket.put"],
  "effective_contract": "no-new-export-after-confirmed-cutover",
  "released_by": "authorized-control-plane"
}
~~~

Metadata này phải **được xác thực**, không nhận từ request của caller. Node cũ ở epoch 56 không được tiếp tục cho phép action bị thu hồi nếu contract đã yêu cầu chặn toàn phạm vi. Version do mỗi vùng tự tăng độc lập không có sắp thứ tự toàn cục trừ khi được điều phối rõ.

## 9. IAM, network và quyền tại data plane

Mỗi tầng có mục đích riêng. Thu hồi ở một tầng giúp phòng vệ nhưng không đảm bảo các tầng khác đã mất khả năng truy cập.

### 9.1. So sánh nơi kiểm soát và nơi có tác động

| Đường thực thi | Thay đổi kiểm soát | Bài kiểm chứng cần chạy |
| --- | --- | --- |
| Service → Invoice API | Chặn subject cũ và kiểm tra resource/action ở API PEP | Token cũ gọi `invoice.export` phải deny |
| Service → Database | Thu hẹp grants, scope tenant, DB role/session | Credential cũ không `SELECT` ngoài scope và không ghi sai bảng |
| Service → Queue | Thu hồi producer/consumer ACL và connection policy | Principal cũ không publish/consume job mới |
| Worker → Bucket | Hạn chế resource policy/prefix và method | Principal cũ không `PutObject`, `GetObject` hoặc `DeleteObject` ngoài phạm vi |
| Service → KMS/Key service | Giới hạn action giải mã/đổi key | Identity cũ không dùng key để truy cập export |
| Workload → Secret Store | Thu hồi quyền đọc secret và rotate khi cần | Principal cũ không lấy được secret; bản secret cũ được xử lý |
| CI/CD → Runtime | Hạn chế quyền deploy/rollback role cũ | Pipeline không thể tái triển khai cấu hình bị cấm |
| Network → Endpoint | Đóng route và giới hạn service identity | Không có ingress/egress ngoài đường đã phê duyệt |

### 9.2. Một role IAM mới chưa chắc đã có least privilege

Đoạn pseudo-policy sau là ví dụ của **scope hẹp theo tài nguyên**, không phải template áp thẳng cho cloud cụ thể:

~~~yaml
principal: export-worker-sa
allow:
  - action: queue.consume
    resource: queues/invoice-export-production
  - action: invoice.read_for_export
    resource: api/invoice-read
    conditions:
      workload: export-worker
      environment: production
  - action: object.put
    resource: buckets/invoice-exports/tenant-scoped/*
deny_by_default: true
~~~

Policy thực tế phải đánh giá **quyền đọc object** cho thao tác kiểm tra/ghi, delete, list, KMS, retry và logging phù hợp. Không vì mục tiêu least privilege mà bỏ các quyền thực sự cần rồi giải quyết bằng một role admin chung khi gặp lỗi.

### 9.3. Quyền theo resource khác quyền theo workload

Service account của export worker có thể được phép **gọi một API đọc invoice** nhưng không được đọc mọi invoice vì dữ liệu là đa tenant. Trên đường đọc, vẫn cần:

1. Xác thực workload.
2. Kiểm tra worker được gọi action này.
3. Xác minh job được tạo bởi nguồn đáng tin.
4. Xác định tenant, user, tài nguyên và mục đích từ dữ liệu đáng tin.
5. Authorize **mỗi invoice hoặc tập object** theo chính sách.
6. Ràng quyền truy xuất vào đúng dữ liệu được phép.

Một token mTLS xác minh workload không thay thế việc kiểm tra quyền của người dùng gốc trên object.

### 9.4. Network allowlist không phải chính sách phân quyền đủ

Tắt route HTTP `/export` hoặc block cổng trên firewall giảm bề mặt tấn công, nhưng không thu hồi trực tiếp quyền database/bucket của principal. Ngược lại, một IAM grant hẹp không bảo vệ khỏi mọi hình thức gọi endpoint sai action nếu API không kiểm tra object-level authorization. **Defense in depth** cần kiểm chứng ở nơi phát sinh side effect, không chỉ ở biên mạng.

## 10. Queue, scheduler và các công việc đã được giao

Chuyển export sang queue mới không tự làm vô hiệu consumer cũ hoặc message đã nằm trong queue.

### 10.1. Các đường tồn dư cần tìm

~~~text
        [Legacy API] -> [Old Queue] -> [Old Worker] ---+
                                                      |
        [New API] ----> [New Queue] -> [New Worker] ---+--> [Export Bucket]
                                                      |
        [Cron Task] ----------------------------------+
                                                      |
        [Retry / DLQ replay] -------------------------+
~~~

Một release có thể đã đưa 100% request mới vào queue mới, nhưng **DLQ replay**, scheduled retry hoặc consumer cũ vẫn xử lý job khi được kích hoạt lại. Cần kiểm soát từ cả nguồn message, quyền consumer và điểm ghi file.

### 10.2. Quy trình chặn xử lý công việc cũ

1. Thống kê queue/topic và số job tồn tại; xác định message có chứa dữ liệu nhạy cảm hay quyền tự khai không.
2. Xác định có thể drain job hợp lệ hay phải hủy/tái xác thực trước khi chạy.
3. Tạm khóa việc tạo job mới qua đường legacy và giám sát.
4. Chuyển consumer mới, xác thực producer và schema message.
5. Thu hồi quyền của consumer/producer cũ ở broker, service và tài nguyên đích.
6. Vô hiệu scheduled task, retry handler và DLQ replay cũ hoặc bắt buộc qua PEP mới.
7. Test message cũ, message lặp, job sau revocation, broker reconnect và mạng lỗi.
8. Xác nhận không có side effect bằng credential cũ rồi mới đánh dấu cutover hoàn tất.

**Không xóa queue một cách mù quáng.** Một số job có thể chứa công việc hợp lệ cần di chuyển với kiểm soát quyền theo trạng thái hiện tại. Một số công việc yêu cầu xóa an toàn theo retention/chính sách. Quyết định drain/hủy cần owner và audit.

### 10.3. Pseudocode xử lý job an toàn

~~~typescript
type ExportJob = {
  jobId: string;
  requestedByRef: string;
  tenantRef: string;
  invoiceRefs: string[];
  createdAt: string;
};

async function executeExport(
  authenticatedMessage: VerifiedMessage<ExportJob>
): Promise<void> {
  const job = authenticatedMessage.payload;

  // 1. Phải xác minh producer và toàn vẹn message trước khi xử lý.
  if (!authenticatedMessage.allowedProducer) {
    throw new SecurityDeny("UNTRUSTED_PRODUCER");
  }

  // 2. Không tin cờ "authorized" được lưu lúc enqueue.
  const principal = await identityResolver.getTrustedSubject(
    job.requestedByRef
  );
  const invoices = await invoiceReader.loadWithinTenant({
    tenantRef: job.tenantRef,
    invoiceRefs: job.invoiceRefs
  });

  // 3. Deny nếu một object không nằm trong scope được phép.
  if (invoices.length !== new Set(job.invoiceRefs).size) {
    throw new SecurityDeny("INCOMPLETE_AUTHORIZED_SET");
  }

  // 4. Kiểm tra quyền theo thời điểm thực thi và độ mới được yêu cầu.
  const decision = await authorization.authorizeBatch({
    principal,
    action: "invoice.export",
    resources: invoices,
    tenantRef: job.tenantRef,
    requireCurrentEntitlement: true
  });
  if (decision.effect !== "allow") {
    throw new SecurityDeny("EXPORT_NOT_AUTHORIZED");
  }

  // 5. Checkpoint/recheck có thể cần cho export dài hoặc revoke tức thì.
  await controlledExporter.writeScopedArtifact({
    jobId: job.jobId,
    tenantRef: job.tenantRef,
    invoices,
    authorizationEvidence: decision.decisionId
  });
}
~~~

Đây là mã **minh họa luồng**, không phải implementation chạy được. Các interface như `VerifiedMessage`, `invoiceReader`, `authorization` và `controlledExporter` cần được thiết kế để chống TOCTOU, đảm bảo idempotency, giới hạn số lượng object, tránh lộ dữ liệu khi job bị hủy và không cho caller tự chọn tenant hoặc entitlement revision.

### 10.4. Cấp quyền cho job khác với cấp quyền cho consumer

Một consumer hợp lệ không nhất thiết có quyền xuất hóa đơn của mọi tenant. Quy trình cần phân biệt:

- **Producer permission:** ai được tạo loại job này.
- **Message authenticity:** có đúng nguồn và schema không, có thể replay không.
- **Delegated authorization:** subject gốc có quyền với object/action cụ thể không.
- **Consumer permission:** worker có được phép tiêu thụ queue và ghi tài nguyên tương ứng không.
- **Job state:** đã hủy, đã hết hạn, đã chạy hoặc bị revoke chưa.

Chỉ khi các điều kiện liên quan đều phù hợp mới có thể thực thi. Đó là cách giảm quyền đồng thời tại nhiều ranh giới tin cậy.

## 11. Database, object storage và capability đã cấp

Chuyển quyền từ service cũ sang mới cần đặc biệt chú ý những quyền **không nằm ở application code**.

### 11.1. Database role và connection pool

Một DB account `billing_legacy` có thể còn quyền đọc bảng `invoices` sau khi API cũ ngừng hoạt động. Cần:

- Review grants theo role inheritance và schema/object.
- Thu hồi những quyền không còn cần, tách account cho tác vụ migration.
- Kiểm tra RLS, quyền bypass/owner và các stored procedure.
- Đảm bảo connection pool không tái sử dụng tenant/session context từ một workload khác.
- Xác định giao dịch đang chạy và session cũ khi revoke.
- Kiểm thử DB login/SQL bằng danh tính cũ trong môi trường được phép.

Thu hồi quyền trong DB có thể có ảnh hưởng khác nhau lên **transaction đã chạy, prepared statements và session đang sống** tùy database/cấu hình. Không hứa chặn tức thì mọi thao tác từ một lệnh `REVOKE` nếu chưa kiểm chứng điều đó.

### 11.2. Object storage và URL đã ký

Nếu `billing-svc` từng có quyền `PutObject`, `GetObject` và phát URL tải file, việc xóa quyền IAM chỉ tác động lên những lần kiểm tra quyền mà storage thực hiện theo mô hình của nó. URL/capability đã phát có thể tiếp tục hợp lệ tới hết hạn hoặc bị vô hiệu theo cơ chế của nhà cung cấp.

Các bước:

1. Đánh giá resource policy, prefix và object ACL.
2. Thu hẹp quyền cho `billing-svc`, cấp quyền chính xác cho `export-worker-sa`.
3. Kiểm tra liệu URL hiện hành có cần vô hiệu vì phạm vi nhạy cảm.
4. Xem lại CDN cache, link chia sẻ, bản export đã tạo và retention.
5. Dùng principal cũ thử đọc/ghi object giả ở đúng scope trong môi trường được phép.
6. Bảo đảm quá trình cleanup không xóa mất chứng cứ cần cho incident/audit.

**Khả năng đã tải dữ liệu trước thu hồi không thể “thu hồi lại” bằng cách đổi IAM**. Nếu có dấu hiệu dữ liệu đã bị lộ, cần chuyển sang quy trình ứng cứu phù hợp.

### 11.3. KMS và các quyền giải mã

Thay quyền bucket nhưng quên key policy có thể vẫn cho service cũ dùng khóa cho tác vụ khác, hoặc làm service mới không thể đọc dữ liệu hợp lệ. Cần review IAM + key policies + context (nếu áp dụng), xác định có quyền mã hóa/giải mã riêng và bảo đảm rotation không làm mất khả năng giải mã dữ liệu được phép. **Không tự xóa key đang bảo vệ dữ liệu production** chỉ vì principal cũ không còn sử dụng nó.

### 11.4. Database migration không nên dùng quyền rộng mãi

Trong giai đoạn chuyển bảng, có thể cần role migration quyền cao. Hãy giới hạn:

| Vai trò | Phạm vi hợp lý | Hạn chế |
| --- | --- | --- |
| `migration-runner` | DDL/data backfill theo change được duyệt | Chỉ kích hoạt trong cửa sổ, audit, không dùng bởi web request |
| `billing-core-sa` | Read/update nghiệp vụ đúng bảng và tenant | Không tự có quyền export bucket |
| `export-worker-sa` | Đọc dữ liệu qua interface, ghi object theo prefix | Không tự thay IAM hay schema |
| `support-sa` | Chức năng hỗ trợ theo ticket | Không bypass tenant vĩnh viễn |

Không vì “migration còn có thể cần rollback” mà giữ role admin trong service account chạy 24/7. Một kế hoạch rollback tốt có thể dùng job migration riêng với phê duyệt và quyền có thời hạn.

## 12. Cập nhật policy phân tán và xử lý mất kết nối

Policy có thể được phát hành từ control plane rồi truyền đến nhiều PEP. **Đã cập nhật registry chưa đồng nghĩa các PEP đều thực thi policy mới**.

### 12.1. Một bản cập nhật phải đi qua nhiều trạng thái

~~~text
[Approved change]
       |
       v
[Commit authoritative grant]
       |
       v
[Publish / distribute release]
       |
       v
[Node verifies policy + compatibility]
       |
       v
[Activate PEP / resource guardrail]
       |
       v
[Negative test + effective-access evidence]
       |
       v
[Cutover complete]
~~~

Node có thể ở phiên bản cũ vì bị phân vùng, vì bundle không tương thích hoặc cache quá hạn. Cần biết **node nào thực sự nhận request** và **điều kiện nào khiến node cũ từ chối hoặc bị loại khỏi routing**.

### 12.2. Strong, bounded và eventual consistency

| Mức | Đặc điểm | Điều cần lưu ý khi revoke |
| --- | --- | --- |
| Strong/authoritative check | Quyết định dựa trên nguồn có bảo đảm nhất quán phù hợp phạm vi | Trong partition, request có thể phải từ chối/tạm hoãn |
| Bounded staleness | Giới hạn tuổi bản quyền/policy được phép dùng | Vẫn có cửa sổ cũ; phải công bố và chặn sau giới hạn |
| Eventual consistency | Bản sao hội tụ nếu kết nối phục hồi và không còn thay đổi | Không đảm bảo thời điểm mọi node đã từ chối |
| Local snapshot | Một request dùng bundle có phiên bản tương thích | Snapshot có thể nguyên tử nhưng vẫn stale so với revocation |

**Không thể dùng eventual consistency thuần túy để hứa thu hồi tức thì trên mọi vùng** nếu node mất liên lạc vẫn được phép xử lý action nhạy cảm. Có thể phải ưu tiên **bảo mật hơn availability** cho action đó.

### 12.3. Kịch bản split brain

~~~text
          IAM / Policy Authority
              revoke billing-svc
                    |
          +---------+----------+
          |                    X partition
          v                    |
      Region A              Region B
      epoch=57              epoch=56
          |                    |
       PEP deny             PEP stale?
~~~

Nếu vùng B còn nhận request, phải có cơ chế guardrail ngăn `billing-svc` xuất dữ liệu khi không xác minh được trạng thái mới. Lựa chọn có thể là online check được thiết kế đủ mạnh, giới hạn lease và deny sau khi hết hạn, cô lập đường export ở vùng không liên lạc hoặc chặn resource-level principal cũ theo hợp đồng. **Chỉ gửi một event revoke không đủ chứng minh vùng B đã ngừng allow.**

### 12.4. Quorum của control plane không đồng nghĩa data plane đã an toàn

Commit grant theo quorum có thể bảo đảm thứ tự thay đổi ở nguồn quản trị. Nhưng PEP nằm ngoài quorum vẫn có thể chạy bản policy cũ. Muốn tuyên bố cutover đã an toàn phải kiểm tra **enforcement reachability**: PEP nào còn nhận request, có bị giới hạn quyền không, node nào cần quarantine, và request cũ có còn side effect ở tài nguyên không.

## 13. Runbook cutover: thu hồi quyền có kiểm chứng

Thay đổi quyền cần được triển khai theo trình tự có thể quan sát, tránh hai cực đoan: **mở mọi quyền cũ mãi để bảo đảm rollback** hoặc **xóa danh tính cũ đột ngột làm gián đoạn công việc hợp lệ**.

### 13.1. Giai đoạn A — Inventory và baseline

Trước khi deploy:

- Chốt danh sách workload hiện chạy: API, worker, cron, batch, integration, admin tool và bản ở các vùng.
- Lấy bảng effective grants theo **principal, action, resource, environment** từ nguồn có thẩm quyền.
- Xác định token/credentials đã cấp, thời hạn, issuer, consumer và cách thu hồi.
- Inventory queue/topic, DLQ, retry, dữ liệu chờ, phiên DB/broker và file export đã phát hành.
- Vẽ tất cả đường thực thi `invoice.export`, gồm đường truy cập backup hoặc support nếu có.
- Định nghĩa mục tiêu SLO và bất biến an ninh, mốc `cutover` và cách đánh dấu thành công.
- Tạo regression tests với dữ liệu giả và owner cụ thể.

Kết quả bắt buộc là **ma trận trước/sau đã được review**, không phải chỉ một tệp policy mới.

### 13.2. Giai đoạn B — Chuẩn bị đường mới

1. Tạo danh tính workload riêng với privilege hẹp.
2. Bổ sung PEP ở `export-api` và `export-worker`; xác minh subject/action/tenant/object.
3. Thiết lập storage prefix và queue permissions cho service mới.
4. Bảo đảm policy engine/bundle có phiên bản được xác minh, lỗi được xử lý deny/restricted.
5. Chuẩn bị telemetry để nhận biết thực sự service nào đang tạo job và file.
6. Deploy đường mới trong trạng thái không tiếp nhận traffic nhạy cảm hoặc canary được bảo vệ.
7. Test service mới **làm được việc hợp lệ** và **không làm được việc ngoài phạm vi**.

Không nên cấp quyền quá rộng cho service mới chỉ để giảm chi phí tích hợp. Phát hiện “AccessDenied” trong test cần phân biệt **thiếu quyền hợp lệ** với **chặn đúng truy cập nguy hiểm**.

### 13.3. Giai đoạn C — Chuyển traffic và job có kiểm soát

Tại giai đoạn cutover:

- Ngừng chấp nhận yêu cầu export **mới** trên API cũ hoặc chuyển chúng qua điểm kiểm soát mới.
- Xác nhận việc route không cho caller chọn đường yếu hơn bằng header/query/version.
- Tắt hoặc cô lập consumer legacy sau khi có phương án xử lý message tồn.
- Chuyển scheduler, webhook, partner integration, các retry và DLQ theo scope đã duyệt.
- Xác minh job mới có producer identity hợp lệ, không mang cờ `authorized` vĩnh viễn.
- Theo dõi kết quả `allow/deny/error` theo service, action và policy digest.
- Với hệ nhiều vùng, xác nhận **điểm thực thi nào đã kích hoạt policy mới** và ngắt đường yếu.

Việc chuyển traffic chưa phải bước cuối. Một service legacy không có request HTTP mới vẫn có thể nhận message hoặc dùng credential qua đường nội bộ.

### 13.4. Giai đoạn D — Thu hồi theo nguồn và tại nơi nhận

Áp dụng thay đổi cho:

1. **Identity provider:** vô hiệu principal cũ hoặc thu hẹp những action không còn cần.
2. **Token/session:** thu hồi theo cơ chế phù hợp; xác định giới hạn hiệu lực của token đã cấp.
3. **PDP/PEP:** thêm deny/guardrail cho action bị thu hồi, bảo đảm đúng phiên bản ở mọi nơi có traffic.
4. **Database:** thu hồi grants và xử lý session/connection theo contract.
5. **Queue:** bỏ producer/consumer grants, xử lý in-flight/retry/scheduler.
6. **Object storage:** bỏ quyền đọc/ghi, kiểm tra URL/capability đã phát.
7. **KMS/Secret Store:** thu hẹp quyền và rotate secret khi cần, không xóa key dùng chung tùy tiện.
8. **Network/service mesh:** chặn đường cũ, không chỉ dựa vào DNS.
9. **CI/CD:** chặn bản rollback có role cũ hoặc deploy lại workload bị decommission.

Trình tự chi tiết phụ thuộc hệ thống. Nếu có cửa sổ chuyển tiếp, **guardrail tại nơi thực thi** phải ngăn action không còn được phép trong khi hai phiên bản cùng tồn tại. Không tạo “đồng thời hai bên đều có quyền admin” vô thời hạn.

### 13.5. Giai đoạn E — Verification rồi mới tuyên bố hoàn tất

Kết quả cần quan sát:

| Kiểm tra | Điều kiện PASS |
| --- | --- |
| Service cũ gọi Invoice Read API cho export | Deny; không đọc được dữ liệu qua đường export |
| Service cũ publish vào queue export mới/cũ | Deny ở các đường đã đóng; không tạo job |
| Service cũ đọc/ghi restricted export bucket | Deny theo resource policy/credential |
| Worker cũ xử lý lại message | Không có side effect ngoài contract, có audit |
| Token cũ nhưng còn `exp` | Không thể thực hiện action đã thu hồi ở điểm bắt buộc |
| Service mới đọc/sửa ngoài quyền | Deny, kể cả khác tenant |
| Service mới thực thi job hợp lệ | Allow theo scope, không phải qua role admin |
| PDP/IAM không liên lạc | Không chuyển sang allow với export nhạy cảm |
| Canary/rollback phiên bản cũ | Không tái mở đường yếu |
| Logs/metrics | Truy vết được điểm enforcement, policy revision và trạng thái cutover |

**Một check PASS trên registry không thay thế test request thật tại tài nguyên**. Khi mọi điều kiện bắt buộc đạt, mới phát hành xác nhận cutover và ghi lại bằng chứng theo release.

## 14. Ví dụ đặc tả policy theo quyền trước/sau

Để giảm lệch ngữ nghĩa, policy nên mô tả **action và resource cụ thể**, không chỉ “service A là trusted”.

### 14.1. Policy về workload và object

~~~text
Allowed before cutover:
  principal billing-svc:
    invoice.read (scoped)
    invoice.update (scoped)
    export.enqueue
    export.consume
    bucket.put (exports prefix)

Required after cutover:
  principal billing-core-sa:
    invoice.read (scoped)
    invoice.update (scoped)

  principal export-api-sa:
    export.enqueue (scoped job creation)

  principal export-worker-sa:
    export.consume (target queue)
    invoice.read_for_export (scoped through trusted API)
    bucket.put (restricted export prefix)

  principal billing-svc:
    no production export operations after confirmed cutover
~~~

Đây là một **hợp đồng quyền**; hiện thực ở IAM, resource policy và application authorization cần kiểm tra trạng thái hiệu lực thực tế. Đối với tính toàn vẹn của invoice, việc cho phép `billing-core-sa` gọi `invoice.update` không có nghĩa được sửa mọi invoice: API vẫn phải kiểm tra tenant, trạng thái, role và chính sách của subject.

### 14.2. Đừng dùng deny-all dễ gây gián đoạn nếu chỉ cần deny-scope

Khi identity cũ vẫn có tác vụ hợp lệ trong giai đoạn chuyển, có thể phải chặn riêng `export.*` nhưng giữ chức năng khác trong thời hạn đã duyệt. Sau khi di chuyển hoàn toàn, vô hiệu principal. Việc chọn phạm vi cần theo matrix quyền và kế hoạch xử lý phụ thuộc, không theo phản xạ “xóa hết hoặc giữ hết”.

Ví dụ một phương án chuyển tiếp:

~~~yaml
transition_id: cutover-export-2026-r2
legacy_principal: billing-svc
allowed_during_transition:
  - action: invoice.read_metadata
    scope: migration-verified
denied_after_cutover:
  - action: export.enqueue
  - action: export.consume
  - action: object.put_export
expires_on: "approved-cutover-event"
owner: billing-platform
verification:
  - legacy_export_api_denied
  - legacy_queue_permissions_denied
  - legacy_bucket_access_denied
~~~

Đây là **YAML mang tính mô tả**, không phải cú pháp tương thích với cloud IAM hoặc công cụ thực tế. `expires_on` phải được thực thi bởi cơ chế release/policy đáng tin, không chỉ tồn tại dưới dạng chuỗi trong tài liệu. Nếu việc đóng chuyển tiếp bị trì hoãn, cần escalate và đặt ngưỡng chặn thay vì giữ role legacy vô hạn.

### 14.3. Quản lý quyền theo positive allow và deny guardrail

Chính sách mới nên dựa vào **allow được định nghĩa tường minh**, trong khi deny guardrail giúp chặn principal/đường cũ ở những nơi cần bảo vệ. Nhưng ý nghĩa `deny` ưu tiên hơn `allow`, thứ tự đánh giá policy và phạm vi condition phải được kiểm tra theo hệ thống thực. Không tự suy rằng một policy ghi chữ “deny” sẽ thắng mọi quyền do resource owner hoặc role khác cấp.

### 14.4. Tính nhất quán của schema và evaluator

Nếu service mới dùng `invoice.read_for_export` nhưng PDP cũ chỉ biết `invoice.read`, không được xử lý action chưa biết thành allow. Nên có:

- Danh sách action chuẩn hóa và version contract.
- Kiểm tra tương thích schema và policy artifact trước activate.
- Default deny cho action không biết.
- Contract tests giữa API/worker/PDP.
- Triển khai theo thứ tự sao cho không có cửa sổ policy cũ tự cho phép quyền mới.

## 15. Kiểm thử theo ma trận principal–action–resource

### 15.1. Dữ liệu và môi trường kiểm thử

Sử dụng tài khoản/workload thử, tenant giả A/B, invoice giả và bucket/prefix thử. Không dùng credential production cũ bị thu hồi để đọc dữ liệu khách hàng thật hoặc cố gắng vượt phạm vi được cho phép. Mục tiêu là kiểm chứng **trạng thái phân quyền**, không tạo tác động nguy hiểm.

Ví dụ danh tính giả:

~~~text
billing-svc-test           (legacy workload)
billing-core-sa-test       (new billing workload)
export-api-sa-test         (new API)
export-worker-sa-test      (new worker)
alice / tenant-A           (user allowed to export A)
bob / tenant-B             (user allowed to read B only)
sam / support              (no active support ticket)
~~~

### 15.2. Ma trận positive và negative

| Principal | Action | Resource / Context | Expected |
| --- | --- | --- | --- |
| `billing-svc` cũ | `export.enqueue` | New/old queue after cutover | DENY |
| `billing-svc` cũ | `bucket.put` | Restricted export prefix | DENY |
| `billing-svc` cũ | `invoice.read_for_export` | Invoice Read API | DENY |
| `billing-core-sa` | `invoice.update` | Invoice A, có principal được phép | ALLOW theo object policy |
| `billing-core-sa` | `bucket.put` | Export bucket | DENY |
| `export-api-sa` | `export.enqueue` | Tenant A, job hợp lệ | ALLOW |
| `export-api-sa` | `export.consume` | Export queue | DENY |
| `export-worker-sa` | `export.consume` | Queue đích | ALLOW |
| `export-worker-sa` | `bucket.put` | Prefix ngoài phạm vi | DENY |
| `export-worker-sa` | `invoice.read_for_export` | Invoice B cho job tenant A | DENY |
| Alice / tenant A | `invoice.export` | Invoice A, quyền còn hiệu lực | ALLOW nếu đủ điều kiện |
| Alice / tenant A | `invoice.export` | Invoice B | DENY |
| Alice sau revoke | `invoice.export` | Job chạy sau effective point | DENY theo contract |
| Worker cũ từ DLQ | `export.execute` | Message replay | DENY / không có file |
| Principal không có danh tính | `bucket.put` | Restricted prefix | DENY |
| PDP timeout | `invoice.export` | Dữ liệu nhạy cảm | Không thực thi; deny/tạm hoãn |

Các expected results là **tiêu chí** chứ không phải kết quả test đã chạy. Cần lưu evidence theo phiên bản, ngày chạy, config và request/trace; không dùng bảng này thay cho log thực nghiệm.

### 15.3. Kiểm tra side effect tại tài nguyên

Chỉ thấy HTTP `403` chưa đủ nếu file đã được ghi trước khi handler trả lỗi. Với mọi negative test, hãy kiểm tra:

- Queue không có job mới trái quyền.
- Database không đọc lộ dữ liệu qua response, log hoặc cache.
- Bucket không có object được tạo hoặc quyền truy cập đã phát ngoài ý muốn.
- Job state không bị chuyển sang thành công.
- Không có URL download mới được phát.
- Audit ghi reason đúng mà không chứa secrets/PII.

Ở các tình huống cần từ chối, **không có side effect được bảo vệ** là kết quả quan trọng hơn response status.

### 15.4. Test token cũ, session cũ và key rotation

Tạo token thử trước thời điểm revoke, giữ lại các phiên có kiểm soát, thực hiện cutover rồi kiểm tra:

1. Access token còn hạn của principal cũ không cho phép action đã bị thu hồi.
2. Connection pool hoặc gRPC stream lâu dài không tạo side effect trái contract.
3. Credential bị rotate không được dùng ở verifier/tài nguyên đã quản lý.
4. Token đúng issuer nhưng sai audience không được chấp nhận.
5. Principal mới không thể dùng token cũ của workload khác để nhận quyền.
6. Việc quay về release cũ không tự kích hoạt lại quyền.

Nếu kết quả chỉ bị từ chối sau khi token hết hạn, test phải ghi rõ **giới hạn thực của revocation**; không đánh dấu đã hỗ trợ thu hồi tức thì.

## 16. Kiểm thử lỗi mạng, tương tranh và khả năng phục hồi

Thử nghiệm bình thường trên một node không đủ vì lỗi đặc trưng của revocation thường nằm ở **phân vùng, race và trạng thái cũ còn sống**.

### 16.1. Fault-injection matrix

| Lỗi giả lập | Điều cần quan sát | Kết quả an toàn |
| --- | --- | --- |
| Region B không nhận bản grant mới | B còn dùng policy cũ không, có nhận traffic không? | Không cho phép hành động đã bị thu hồi trái contract |
| PDP mất kết nối | PEP có fallback sang allow? | Deny/restricted cho export nhạy cảm |
| IAM update thành công một phần | Quyền cũ ở resource policy khác còn tồn tại không? | Cutover chưa được công bố, giữ guardrail |
| Token cache stale | Token cũ được chấp nhận bao lâu? | Không vượt ngưỡng đã duyệt; chặn nơi cần nhất quán mạnh |
| Worker crash sau kiểm tra quyền | Retry có kiểm tra lại không? | Không thực thi theo quyết định cũ ngoài hạn |
| Queue giữ message cũ | DLQ/replay có tái tạo export không? | Worker không bypass policy hiện hành |
| DB session sống sau revoke | Session cũ còn SQL quyền rộng không? | Không có side effect trái contract |
| Bucket URL đã phát còn hạn | Có thể tải file sau đổi quyền? | Phù hợp contract; nếu cần thu hồi ngay phải có cơ chế thực |
| Runtime rollout sai thứ tự | New action bị PDP cũ hiểu sai? | Unknown action không được allow |
| Rollback deployment | Principal cũ có được deploy lại không? | Deny hoặc chặn rollback không an toàn |
| Policy artifact bị replay | Runtime có kích hoạt bản cũ? | Anti-rollback/verification chặn |
| Audit sink không sẵn | Có mất dấu hiệu revoke không? | Cảnh báo/giới hạn theo mức audit bắt buộc |

### 16.2. Race khi revoke đúng lúc authorize

~~~text
T1: billing-svc có export permission.
T2: worker kiểm tra -> ALLOW.
T3: control plane revoke export permission.
T4: worker ghi file / phát URL.
~~~

Để yêu cầu “không có side effect mới sau effective point” đúng, cần cơ chế gắn **authorization với hành động**: transaction/guardrail, token/lease được định nghĩa chặt, kiểm tra lại tại lúc ghi hoặc checkpoint có khả năng hủy. Chỉ dùng `if (allow)` ở T2 không thể chứng minh điều kiện T4.

Không thể xây dựng một transaction chung trên mọi IAM, queue và storage một cách đơn giản. Vì vậy, cần thiết kế rõ **mốc effect**, chia giai đoạn xử lý, khả năng dừng tác vụ, policy tại nơi ghi và cleanup khi hủy.

### 16.3. Khả dụng và an toàn khi mất mạng

Khi PDP không liên lạc, ứng dụng có thể:

- Tiếp tục phục vụ **public metadata** theo policy công khai tường minh, độc lập với quyền nhạy cảm.
- Tạm hoãn các job export cho đến khi có bằng chứng quyền đủ mới.
- Trả lỗi có mã ổn định để client retry có kiểm soát.
- Ghi audit nguyên nhân `AUTHZ_UNAVAILABLE`, tránh lộ nội bộ.
- Bảo đảm queue không retry vô hạn gây quá tải hoặc tạo duplicate side effect.

**Fail closed** ở action nhạy cảm không đồng nghĩa tắt mọi chức năng. Mục tiêu là ưu tiên đúng bất biến bí mật/toàn vẹn trong khi giới hạn tác động availability.

### 16.4. Định nghĩa điều kiện phục hồi

Không bật lại export ngay khi một health check chuyển xanh. Cần xác nhận:

1. PEP/PDP và policy active version đủ mới ở vùng đang nhận traffic.
2. Principal legacy bị chặn ở mọi đường bắt buộc.
3. Worker mới có identity và permissions đúng scope.
4. Job tồn tại được kiểm tra lại quyền hiện hành trước retry.
5. Bucket/DB/queue có policy và monitoring đúng.
6. Audit ghi nhận được các quyết định thử và có owner trực.

Phục hồi cần **dựa trên kiểm chứng quyền**, không chỉ dựa trên liveness của hạ tầng.

## 17. Rollback và decommission không được tái cấp quyền cũ

Một số nhóm giữ `billing-svc` với quyền cũ vì “nếu service mới lỗi sẽ quay lại monolith”. Đây là **đường đặc quyền chờ sẵn** có thể bị dùng bởi phiên bản cũ, người vận hành hoặc attacker có credential. Rollback an toàn cần giữ các bất biến ngay cả khi phải giảm tính năng.

### 17.1. Ba tình huống rollback

| Tình huống | Phản ứng phù hợp | Không nên làm |
| --- | --- | --- |
| Export service mới lỗi hiệu năng, không vi phạm quyền | Rollback code trong cùng mô hình identity/policy an toàn hoặc giảm tải | Khôi phục role legacy toàn quyền |
| Policy mới từ chối sai job hợp lệ | Fix-forward rule/attribute, canary có guardrail và test | Dùng policy cũ chứa lỗ hổng chỉ để khôi phục tỷ lệ thành công |
| Nguồn quyền không thể xác minh trạng thái hiện hành | Tạm hoãn export nhạy cảm, chạy chế độ restricted | Cho phép queue cũ xử lý bằng claim stale |

Nếu thật sự cần một phương án quay lại sử dụng thành phần legacy, nó phải có **định danh và quyền giới hạn mới**, không đơn giản tái kích hoạt credential/role bị thu hồi. Cần test negative của cùng bất biến trên đường rollback, và owner phê duyệt riêng.

### 17.2. Decommission danh tính và đường truy cập

Checklist khi kết thúc migration:

- Không còn ingress, DNS, service discovery hoặc route vào API legacy cho thao tác bị cấm.
- Không còn cron, worker replica, automation, DLQ consumer hoặc scheduled deployment dùng principal cũ.
- Role/resource policies không còn cho principal cũ truy cập action nhạy cảm.
- Identity, token, API key và chứng chỉ cũ được xử lý theo quy trình revocation/rotation.
- Secret cũ không còn ở CI/CD variables, config, images hoặc nơi có thể dùng lại; xử lý bản sao theo chính sách.
- Không còn webhook/partner callback vẫn dùng key hoặc endpoint cũ.
- Backups, object artifacts, audit và legal hold có retention đúng; không xóa tùy tiện.
- Có bằng chứng negative tests từ tất cả vùng và điểm thực thi quan trọng.
- Bộ tài liệu dịch vụ, inventory, ownership và runbook được cập nhật.

**Xóa resource khỏi inventory không đồng nghĩa resource đã hết quyền.** Đầu ra decommission nên là bản ghi về những quyền đã bị chặn và những ngoại lệ còn sống có owner/expiry cụ thể.

### 17.3. Nếu có quyền cần tồn tại tạm thời

Trong migration phức tạp, có thể buộc phải duy trì một grant hẹp cho việc backfill hoặc replay. Hãy ghi:

~~~text
Exception ID: MIG-EXPORT-07
Principal: migration-runner-sa
Action: read legacy export metadata only
Resource: verified migration scope
Justification: reconcile job references
Owner: data-platform
Approval: designated security/domain owner
Expiry: explicit short transition window
Audit: mandatory
Fallback: pause reconciliation, not expand permissions
~~~

Thông tin là ví dụ. Nếu exception hết hạn hoặc chưa có bằng chứng kết thúc, không nên tự gia hạn vô hạn; cần review lại rủi ro và lựa chọn containment.

## 18. Audit và phát hiện quyền tồn dư sau thay đổi

Kiểm thử tại cutover chỉ là một mốc. Sau release, cần phát hiện trường hợp một workload/cron bị bật lại, policy có drift hoặc một resource mới vô tình cấp lại quyền cho principal legacy.

### 18.1. Ghi nhật ký thay đổi grant và quyết định sử dụng

Có hai loại bằng chứng cần liên kết:

1. **Control-plane change audit:** ai phê duyệt, sửa và kích hoạt policy/binding nào, mốc thời gian, version trước/sau, phạm vi.
2. **Data-plane decision/access audit:** request nào được allow/deny bởi PEP/DB/bucket, principal thực tế, action, resource scope, policy digest/revision và kết quả side effect.

Một event minh họa:

~~~json
{
  "event_type": "authorization.decision",
  "decision_id": "dec-example-332",
  "trace_id": "trace-example-081",
  "observed_at": "2026-12-03T10:20:00Z",
  "service": "invoice-read-api",
  "caller_workload": "billing-svc",
  "target_action": "invoice.read_for_export",
  "resource_scope": "tenant-scoped",
  "policy_id": "billing-export-access",
  "policy_epoch": 57,
  "effect": "deny",
  "reason_code": "LEGACY_PRINCIPAL_REVOKED",
  "cutover_id": "cutover-export-2026-r2"
}
~~~

Các giá trị chỉ để minh họa. Không đưa access token, private key, mật khẩu, toàn bộ message hay PII khách hàng vào audit. Nếu subject/resource references có thể liên kết đến cá nhân, cần RBAC, retention và quy trình điều tra thích hợp.

### 18.2. Tín hiệu giám sát

| Tín hiệu | Mục tiêu | Cách diễn giải đúng |
| --- | --- | --- |
| Access attempts của principal legacy | Phát hiện credential hoặc đường cũ còn được dùng | `DENY` có thể là test hợp lệ hoặc lỗi config; cần phân biệt nguồn |
| Access **allowed** từ principal đã revoke | Phát hiện vi phạm bất biến | Cần xác minh ở resource và triage ngay nếu có tác động |
| Active policy epoch theo node | Tìm node stale | Version mới trên registry không đủ |
| Job được thực thi bởi worker cũ | Tìm scheduler/retry/consumer bỏ sót | Không chỉ đếm job tạo mới |
| Token/session dùng subject cũ | Tìm đường phiên còn hiệu lực | Kiểm tra action được thực thi, không chỉ token tồn tại |
| Bucket/DB access theo principal | Xác nhận privilege thực tế | Có thể tồn tại session cũ hoặc principal được giả danh |
| Hàng đợi bị dồn sau deny | Phát hiện tác động availability | Không tự mở quyền để giải phóng queue |
| Tỷ lệ quyết định không có policy digest | Tìm khoảng trống audit | Không mặc định thiếu log là không có truy cập |

### 18.3. Một cảnh báo có ngữ cảnh

> “P1 — export-bucket production: phát hiện `PutObject` thành công từ principal `billing-svc` sau cutover đã xác nhận. Artifact liên quan job cũ, cần xác minh nguồn yêu cầu và phạm vi dữ liệu. Hành động: chặn principal ở resource policy, cô lập đường worker/queue, bảo toàn access audit và điều tra ngay với Billing + Security On-call.”

Đây là thông báo giả định về **dấu hiệu đã có side effect**, không tự chứng minh dữ liệu đã bị tiết lộ cho người không có quyền. Mức độ ưu tiên phải dựa trên dữ liệu thực tế, tính nhạy cảm và quy trình ứng cứu.

### 18.4. Alert không thay thế ngăn chặn

Nếu một principal legacy vẫn được phép xuất dữ liệu trong 10 phút nhưng cảnh báo chỉ gọi on-call sau 5 phút, ta vẫn có cửa sổ vi phạm. Alert hữu ích để phát hiện/ứng cứu, còn PEP và resource policy cần được thiết kế để giữ invariant ngay cả trước khi con người xử lý.

## 19. Timeline case study: cutover gần xong nhưng một đường cũ sống lại

### 19.1. Chuỗi sự kiện giả định

| Mốc | Sự kiện | Điều được quan sát |
| --- | --- | --- |
| 09:00 | Triển khai export worker mới và canary | Worker mới tạo file đúng scope |
| 09:10 | API chuyển 100% request export sang queue mới | Dashboard API không có traffic trên route cũ |
| 09:15 | Thu hồi IAM role export của `billing-svc` ở một nơi quản lý | Bản ghi IAM đã thay đổi |
| 09:18 | Nhóm xác nhận “cutover thành công” từ health check | Chưa có negative test ở bucket và DLQ |
| 09:23 | Một DLQ replay định kỳ đánh thức worker legacy | Worker cũ xử lý message lưu trước cutover |
| 09:24 | Bucket policy riêng vẫn cho phép principal legacy ghi prefix cũ | Có object mới từ principal cũ |
| 09:25 | Audit bucket phát hiện `PutObject` | Tín hiệu quyền tồn dư được xác nhận |

**Sai lầm thiết kế:** nhóm đồng nhất việc route mới hoạt động và một role IAM đã đổi với việc **mọi đường cũ không còn quyền ở data plane**. DLQ và bucket resource policy không nằm trong phạm vi kiểm chứng lúc xác nhận cutover.

### 19.2. Triage và containment

Khi thấy một tác động từ principal cũ:

1. Xác minh log nguồn, thời gian và trạng thái thực của object, tránh kết luận từ một metric sai.
2. Bảo toàn bằng chứng liên quan subject, bucket, queue, job ID, policy digest, access log.
3. Chặn đường ghi tiếp bằng resource policy/guardrail tương ứng đã được phê duyệt.
4. Tạm dừng replay/scheduler hoặc cô lập worker legacy cho đến khi biết nguồn.
5. Xác định các object đã tạo và liệu có dữ liệu ngoài scope hoặc đường tải đã được phát.
6. Kiểm tra các resource khác từng cấp quyền cho principal cũ, không chỉ bucket có tín hiệu.
7. Cập nhật đánh giá rủi ro và xử lý sự cố theo quy trình nếu có tác động khách hàng.

Không nên xoá ngay object, queue message hoặc log khi chưa xác định retention/evidence cần giữ. **Containment và bảo toàn chứng cứ** có thể diễn ra song song theo quyền được giao.

### 19.3. Sửa nguyên nhân gốc

- Bổ sung **inventory toàn bộ producer/consumer/DLQ/cron** vào checklist migration.
- Sử dụng một nguồn ma trận grants mà cả application owner, IAM, messaging và storage cùng review.
- Bổ sung negative tests `PutObject`/queue access với credential cũ.
- Không cho phép release controller xác nhận cutover khi resource-level verification chưa đạt.
- Tạo guardrail chặn `billing-svc` theo action nhạy cảm, không chỉ chờ xóa deployment.
- Bổ sung audit cho việc tái kích hoạt workload cũ và sửa bucket policy.
- Review rollback để một deployment trước đó không được dùng secret/role cũ.

Nếu chỉ sửa scheduler để không replay, bucket policy vẫn có quyền dư. Nếu chỉ sửa bucket policy, service account vẫn có thể truy cập queue hay database khác. **Root cause là phạm vi thu hồi không bao phủ toàn đồ thị quyền**.

### 19.4. Kết luận có thể kiểm thử

Sau khi sửa, kịch bản được xem là đạt khi:

~~~text
legacy identity -> old API                : DENY
legacy identity -> new export queue       : DENY
legacy identity -> old queue replay       : cannot execute protected action
legacy identity -> Invoice Read API       : DENY for export
legacy identity -> export bucket          : DENY read/write
new worker      -> authorized tenant job  : ALLOW with scoped object access
new worker      -> cross-tenant job       : DENY
PDP unavailable -> sensitive export       : no protected side effect
~~~

Đây là **kỳ vọng kiểm thử**, không phải bằng chứng đã chạy. Báo cáo cutover cần liên kết phiên bản config, kết quả kiểm thử thực, các ngoại lệ có owner và mốc xác minh.

## 20. Anti-pattern: những cách “thu hồi quyền” chỉ tạo cảm giác an toàn

| Anti-pattern | Vì sao không đủ | Cách tiếp cận phù hợp |
| --- | --- | --- |
| Xóa service khỏi DNS/ingress | Workload cũ vẫn có DB/bucket grants | Thu hồi tại nơi thực thi, test quyền tài nguyên |
| Đổi tên service nhưng giữ token | Verifier có thể vẫn tin principal cũ | Đổi identity + policy subject/audience, xử lý token cũ |
| Dùng chung role cho service cũ và mới | Không thể thu hồi độc lập | Workload identities riêng, quyền tối thiểu |
| Cấp role mới bằng cách copy role legacy | Di chuyển privilege creep sang service mới | Lập ma trận hành động/tài nguyên cần thiết |
| Chỉ sửa IAM role, bỏ resource policy | Bucket/queue/DB có thể vẫn allow | Effective permissions ở mọi nguồn |
| Chỉ thu hồi credential ở secret manager | Token/key đã lưu có thể vẫn dùng | Revoke ở issuer/verifier/resource |
| JWT có `exp` nên coi revocation tức thì | Claims cũ sống tới expiry | Contract freshness, online check/guardrail khi cần |
| Push event revoke rồi tin mọi vùng đã nhận | Node mất mạng hoặc cache stale | Kiểm tra active PEP và chặn đường cũ |
| Cutover API nhưng bỏ queue/DLQ/cron | Tác vụ cũ sống lại | Inventory và reauthorize ở execution |
| Worker tin `authorized:true` ở message | Grant cũ được dùng vô thời hạn | Xác thực message, kiểm quyền hiện hành |
| Mọi đường lỗi AuthZ đều fallback allow | Sự cố mạng mở quyền | Fail closed/restricted theo mức rủi ro |
| Chỉ test `HTTP 403` | Side effect có thể đã xảy ra | Kiểm tra DB/queue/bucket thực |
| Giữ admin role cũ để rollback nhanh | Quyền tồn dư tồn tại lâu dài | Rollback có guardrail hoặc containment |
| Decommission bằng cách xóa inventory | Không chứng minh quyền đã bị vô hiệu | Evidence trên identity, resource, session và routes |
| Log token/secret để debug việc thu hồi | Telemetry thành đường rò credential | Audit references + reason code, không log secrets |
| Gộp hai service bằng hợp permissions | Mọi route có quyền của cả hai | Tách workload hoặc quyền theo tác vụ |
| Coi deny ở API là đủ cho object store | URL/capability đã phát vẫn có thể hoạt động | Contract URL expiry/revocation và resource ACL |
| Quét quyền một lần rồi không theo dõi | IAM drift và deployment cũ có thể cấp lại | Drift detection, review-on-change và release gates |

### 20.1. “Deny luôn thắng” không phải câu thần chú

Các nền tảng IAM/policy có ngữ nghĩa kết hợp **explicit deny, allow, role inheritance, resource policy và exception** khác nhau. Một mẫu policy phủ định không chắc chắn thắng mọi quyền nếu được đặt ở sai scope hoặc không được runtime đánh giá. Cần **kiểm thử hành vi thực của bên nhận**, đặc biệt với các đường đặc quyền và cross-account.

### 20.2. Quên quyền đọc cũng nguy hiểm như quên quyền ghi

Khi tách export, nhiều nhóm chỉ thu hồi `bucket.put` vì chức năng “ghi file” đã chuyển đi. Nhưng nếu `billing-svc` vẫn có `bucket.get` hoặc quyền KMS decrypt, nó vẫn đọc được dữ liệu nhạy cảm đã xuất. Ma trận cần bao quát **read, write, list, delete, create token, assume role, decrypt và phát capability**, không chỉ một action nổi bật.

### 20.3. Quyền “inactive” có thể hoạt động lại

Role chỉ được sử dụng khi feature flag bật, một cron chạy mỗi tuần hoặc một event rất hiếm xuất hiện vẫn là quyền thực. Không có traffic trong 24 giờ không chứng minh không có consumer cũ. Cần xác minh **khả năng được kích hoạt lại**, không chỉ biểu đồ sử dụng ngắn hạn.

## 21. Checklist thiết kế và triển khai thu hồi quyền

Checklist nên được dùng trong design review và xác nhận lại trước cutover, chứ không phải đánh dấu một lần rồi quên. Với mục có rủi ro cao, bằng chứng phải được liên kết đến kiểm thử hoặc cấu hình thực.

### 21.1. Inventory và ownership

- [ ] Danh sách service/worker/cron/queue/region cũ và mới được cập nhật từ topology thực.
- [ ] Có owner của mỗi workload identity, role, secret, API key, certificate, token issuer và resource policy.
- [ ] Đã liệt kê đường gọi public, nội bộ, support, batch, retry, DLQ và rollback.
- [ ] Đã kiểm tra grants ở IAM, API/PDP, DB, queue, bucket, KMS và secret store.
- [ ] Đã xem quyền theo **effective access**, không chỉ một policy file.
- [ ] Đã tìm tài khoản dùng chung và đường impersonation/role inheritance.
- [ ] Từng grant còn lại có mục đích, action, resource, tenant scope và thời hạn.

### 21.2. Contract và ranh giới tin cậy

- [ ] Có bất biến rõ cho principal cũ, principal mới và user gốc.
- [ ] Mốc `commit`, `effective`, `cutover`, `verify` được định nghĩa.
- [ ] Có quy định cho request/session đã chạy, queue tồn và job retry.
- [ ] Không dùng workload identity để thay object-level authorization của user.
- [ ] Các thuộc tính tenant/action/resource lấy từ nguồn tin cậy, không từ message/header tự khai.
- [ ] PDP/PEP xử lý deny, missing context, timeout và policy invalid theo hướng bảo vệ.
- [ ] Mọi PEP có phiên bản policy tương thích; không có đường dùng revision cũ vượt bất biến.
- [ ] Token, cache, URL/capability và lease có freshness/revocation contract đã duyệt.

### 21.3. Quyền tối thiểu ở hạ tầng và dữ liệu

- [ ] Service mới có danh tính riêng và không copy toàn bộ grants legacy.
- [ ] DB roles, RLS/tenant scope, connection pools và các đường admin đã được kiểm tra.
- [ ] Broker có ACL producer/consumer đúng queue/topic và trạng thái kết nối cũ.
- [ ] Storage object/prefix, KMS và quyền tải được kiểm tra theo principal.
- [ ] Các URL đã ký, CDN cache và export artifact có scope/retention phù hợp.
- [ ] Secret rotation/revocation không làm mất key cần cho dữ liệu hợp lệ.
- [ ] CI/CD không thể tái triển khai role/bản policy legacy trái quy trình.
- [ ] Network route cũ đã đóng hoặc chịu kiểm soát mới, không chỉ thay DNS.

### 21.4. Verification và release gate

- [ ] Có negative test bằng principal legacy tại API, queue, DB, storage và worker.
- [ ] Có positive test bằng principal mới trong phạm vi hợp lệ.
- [ ] Có test cross-tenant, thiếu quyền, scope/action sai và unknown action.
- [ ] Có test token cũ còn hạn, cache stale, kết nối lâu dài, split brain và PDP timeout.
- [ ] Có test revoke-after-enqueue, retry/replay, DLQ và job đang chạy.
- [ ] Kiểm tra **không có side effect** ở tài nguyên khi deny, không chỉ HTTP status.
- [ ] Đã thử đường rollback/containment, không tái mở quyền đã thu hồi.
- [ ] Audit có decision ID, principal, action, scope, policy revision và reason, không log secrets.
- [ ] Các blocker có owner và không bị chuyển thành “accepted” khi chưa có thẩm quyền.
- [ ] Chỉ tuyên bố cutover hoàn tất khi bằng chứng từ data plane đạt yêu cầu.

### 21.5. Theo dõi sau release

- [ ] Có cảnh báo khi principal legacy thực hiện thành công action nhạy cảm.
- [ ] Theo dõi policy drift và trạng thái node/worker chưa cập nhật.
- [ ] Có dashboard queue backlog, job bị chặn và sự cố thu hồi.
- [ ] Có runbook khi thấy credential/service cũ sống lại.
- [ ] Các quyền chuyển tiếp có expiry, review trigger và owner chịu trách nhiệm.
- [ ] Inventory và ADR đã được cập nhật; bản cũ được supersede có lịch sử.
- [ ] Phát hiện thay đổi IAM/bucket/DB có thể tái cấp quyền ngoài dự kiến.

## 22. Bài tập thực hành

### 22.1. Bài tập A — Tìm quyền tồn dư trong service split

Một service `orders-service` trước đây dùng role:

~~~text
orders-role:
  orders.read
  orders.update
  payments.capture
  payments.refund
  queue.publish("payment-events")
  object.put("receipts/*")
  secret.read("payment-provider-key")
~~~

Nhóm tách thành `orders-core`, `payment-api`, `payment-worker`. Sau cutover, `orders-core` chỉ cần đọc/sửa đơn hàng và phát yêu cầu thanh toán qua interface phù hợp, không tự capture/refund hay đọc payment-provider key.

Yêu cầu:

1. Lập bảng `principal × action × resource` trước/sau.
2. Nêu những grant phải thu hồi khỏi `orders-core` và legacy `orders-role`.
3. Xác định điểm thực thi nào phải deny nếu deployment cũ xuất hiện lại.
4. Đề xuất cách cấp quyền khác nhau cho API, worker và migration runner.
5. Viết ba negative tests chứng minh service cũ không thể capture/refund hoặc đọc secret.
6. Đề xuất bằng chứng mà release owner cần xem trước khi tuyên bố cutover hoàn tất.

**Tiêu chí đạt:** không chỉ xóa secret khỏi file cấu hình; phải chặn principal cũ tại bên nhận và kiểm tra token/session đã phát hành.

### 22.2. Bài tập B — Token còn hạn sau khi thu hồi

Một service account được cấp JWT sống 45 phút chứa scope `invoice.export`. Lúc 14:00, control plane thu hồi grant. Worker ở vùng B mất kết nối tới policy source đến 14:12 nhưng vẫn có token cũ.

Hãy phân tích:

- Nếu verifier chỉ kiểm chữ ký, `aud` và `exp`, cửa sổ rủi ro có thể dài đến đâu?
- Vì sao push event, poll mỗi 30 giây hoặc TTL ngắn chưa tự bảo đảm thu hồi đúng lúc?
- Nếu yêu cầu là **không cho phép export mới sau xác nhận thu hồi**, vùng B phải làm gì khi không xác minh được?
- Nếu nghiệp vụ chỉ cần bounded staleness 60 giây, cơ chế nào ngăn node vượt giới hạn?
- Những mốc `commit`, `activate`, `enforce` và trạng thái job đang chạy cần được đo thế nào?

**Tiêu chí đạt:** tách rõ tính mới của nguồn quyền và tính mới của PEP, không coi registry update là chứng cứ mọi vùng đã deny.

### 22.3. Bài tập C — Queue cũ và replay

Sau khi chuyển `invoice-export-service` sang queue mới, nhóm chỉ dừng API cũ. Một job trong DLQ bị retry sau hai ngày. Consumer cũ vẫn có quyền đọc database và ghi bucket.

Hãy:

1. Vẽ đồ thị `API → queue/DLQ → consumer → DB → bucket`.
2. Liệt kê tất cả principal và nguồn quyền trên đường.
3. Phân biệt quyền tạo job lúc enqueue và quyền thực thi lúc retry.
4. Đề xuất các bước xử lý tồn đọng mà không xóa dữ liệu sai quy định.
5. Viết test replay với credential cũ và kiểm tra side effect trong bucket.
6. Nêu cách ngăn scheduler hoặc bản rollback tái kích hoạt consumer cũ.

### 22.4. Bài tập D — Hiệu lực của resource-based policy

Một IAM role của `billing-svc` đã bị bỏ quyền object storage, nhưng bucket có resource-based policy cho phép principal cũ ghi `exports/legacy/*`. Nhóm tuyên bố “IAM revoke completed”.

Yêu cầu:

- Xác định vì sao một policy diff chưa đủ kết luận.
- Chỉ ra những nơi cần tính **effective permission** và phép thử phù hợp.
- Nêu liệu session, access token hoặc pre-signed URL cũ có thể ảnh hưởng kết luận không.
- Viết tiêu chí PASS/FAIL cho hành động `PutObject`, `GetObject`, `List` và KMS decrypt nếu cần.
- Đề xuất bước containment nếu phát hiện object mới từ principal cũ sau cutover.

**Tiêu chí đạt:** kiểm chứng được quyền tại tài nguyên và phân biệt sự tồn tại của URL/capability với quyền request mới.

### 22.5. Bài tập E — Thiết kế một runbook cutover

Hãy lập runbook cho việc chuyển dịch vụ báo cáo từ monolith sang worker độc lập, gồm năm giai đoạn:

1. **Inventory:** service/identity/grants/queue/URL/session/owner.
2. **Prepare:** danh tính mới, PEP, policy, log và tests.
3. **Switch:** chuyển route, producer, consumer, scheduler.
4. **Revoke:** identity, IAM, DB, bucket, KMS, secret và rollback path.
5. **Verify:** positive/negative tests, fault injection, audit và release gate.

Với mỗi bước, bổ sung: người chịu trách nhiệm, điều kiện bắt đầu, bằng chứng hoàn thành, cách xử lý nếu không đạt và thời điểm được phép chuyển sang bước kế tiếp. Bổ sung một trường hợp **tạm hoãn export nhạy cảm** nếu không kiểm chứng được nguồn quyền.

### 22.6. Bài tập F — Review phương án rollback

Một nhóm phát hiện phiên bản export worker mới chạy chậm. Kỹ sư vận hành đề xuất khôi phục image và service account `billing-svc` cũ để đạt SLA, dù role đó từng có quyền đọc toàn bộ invoice.

Viết đánh giá gồm:

- Invariant nào sẽ bị đe dọa nếu dùng lại role cũ?
- Có thể rollback **application code** mà giữ identity/policy mới không?
- Có thể dùng degraded mode hoặc tạm hoãn job thay vì mở quyền không?
- Nếu cần quyền migration tạm thời, phải giới hạn scope, owner, expiry, audit thế nào?
- Test nào phải đạt trước khi thực hiện rollback?

### 22.7. Bài tập G — Ghi ADR và đánh giá rủi ro tồn dư

Một kế hoạch thay service có các giả định:

~~~text
ASM-1: Mọi request export mới đi qua export-api.
ASM-2: Không còn worker cũ hoặc DLQ replay.
ASM-3: Mọi vùng dùng policy epoch mới.
ASM-4: Token cũ không thể ghi object sau cutover.
ASM-5: Không có admin tool dùng service identity cũ.
~~~

Hãy tạo một ADR ngắn với:

1. Phạm vi và bất biến bảo mật.
2. Bằng chứng nào chứng minh hoặc bác bỏ từng assumption.
3. Những unknown cần owner xác minh.
4. Trade-off về availability, latency, chi phí migration và rủi ro dùng quyền cũ.
5. Điều kiện **BLOCKED/CONDITIONAL/ACCEPTED** theo evidence.
6. Trigger mở lại review khi thêm vùng, đổi issuer hoặc phát sinh queue mới.

Không được điền “ACCEPTED” khi ASM-2 hoặc ASM-4 chưa có bằng chứng nếu chúng là điều kiện cần của hợp đồng thu hồi.

## 23. Tổng kết

**Thu hồi quyền khi service thay đổi** không phải công việc phụ sau khi deploy xong. Nó là một phần cốt lõi của thiết kế kiến trúc an toàn, vì service, danh tính, queue, token và quyền tài nguyên **không tự thay đổi cùng nhau**. Một quyền đã hết mục đích nhưng vẫn có hiệu lực có thể biến bản rollback, worker cũ hoặc credential bị lộ thành đường truy cập dữ liệu nhạy cảm.

Bài học chính từ case study:

1. Bắt đầu bằng **ma trận quyền trước/sau** và định nghĩa các bất biến về subject–action–resource–scope.
2. Phân biệt **grant, identity, credential, session, capability, policy và điểm thực thi** để thu hồi đúng tầng.
3. Thiết kế **mốc hiệu lực** và độ mới theo yêu cầu, không dùng token expiry hoặc eventual propagation để hứa thu hồi tức thì.
4. Kiểm tra mọi đường **API, DB, queue, DLQ, cron, worker, object storage, KMS, CI/CD, admin và rollback**.
5. Duy trì **đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu**; thiếu bằng chứng quyền thì không tự chuyển thành allow.
6. Không công bố cutover hoàn tất cho đến khi **negative tests với principal cũ** và **positive tests trong scope của principal mới** được xác minh tại tài nguyên.
7. Gắn kết quả với **audit, owner, release gate và trigger review** để quyền không âm thầm được cấp lại trong lần nâng cấp sau.

Trước khi chốt một đợt migration, hãy hỏi: **“Nếu token cũ, worker cũ hoặc một deployment cũ được chạy lại ngay bây giờ, chúng còn có thể thực hiện hành động mà kiến trúc mới đã thu hồi không?”** Câu trả lời phải được chứng minh bằng kiểm thử ở nơi có side effect, không chỉ bằng việc không còn thấy tên service trong dashboard.
