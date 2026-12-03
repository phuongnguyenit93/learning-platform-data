# Giảm blast radius khi bị xâm nhập

Một dịch vụ xuất báo cáo bị khai thác lỗ hổng thực thi mã từ xa. Nếu dịch vụ chạy với quyền đọc toàn bộ cơ sở dữ liệu, truy cập mọi tenant, tải mọi secret và triển khai sang các service khác, một điểm xâm nhập có thể kéo theo sự cố toàn hệ thống. Ngược lại, nếu dịch vụ chỉ đọc đúng nhóm dữ liệu cần thiết, dùng danh tính riêng, không thể kết nối tới control plane và chỉ ghi vào một vùng lưu trữ tạm, tác động của cùng lỗ hổng có thể bị giới hạn đáng kể.

Đó là mục tiêu của **compartmentalization (phân khoang, chia vùng bảo vệ)**: tổ chức hệ thống thành các **miền tin cậy và miền thất bại tương đối tách biệt**, sao cho khi một tài khoản, workload hoặc thành phần bị chiếm, kẻ tấn công **không tự động có quyền trên những vùng khác**. Nguyên tắc này không hứa ngăn mọi cuộc tấn công; nó tập trung vào câu hỏi rất thực dụng: **nếu một phần bị mất kiểm soát, bao nhiêu dữ liệu, chức năng và hạ tầng còn có thể bị ảnh hưởng?**

Trong hệ thống **Secure Design Principles**, phân khoang bổ trợ cho **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công** trước triển khai. Một thiết kế an toàn không chỉ hỏi “làm sao ngăn bị xâm nhập?” mà còn phải hỏi “điều gì ngăn sự cố lan rộng sau khi xâm nhập thành công?”.

## 1. Blast radius là gì và đo bằng cách nào?

**Blast radius** là phạm vi tài sản, danh tính, chức năng hoặc người dùng có thể bị ảnh hưởng bởi một sự cố khởi phát từ một điểm cụ thể. Trong bảo mật, sự cố có thể là:

- Tài khoản nhân viên bị chiếm hoặc token truy cập bị lộ.
- Một container, virtual machine hoặc server bị thực thi mã trái phép.
- Một producer/consumer nhận event độc hại hoặc một job bị giả mạo.
- Một API mất kiểm tra quyền, dẫn đến lộ dữ liệu chéo tenant.
- Một service account bị cấp sai IAM, có thể đọc secret hoặc xóa backup.
- Một control plane bị thao túng, làm thay đổi cấu hình của nhiều workload.

Blast radius cần được xác định theo **nhiều chiều**, không chỉ theo số lượng máy chủ:

| Chiều đánh giá | Câu hỏi | Ví dụ giới hạn |
|---|---|---|
| **Dữ liệu** | Một workload bị chiếm đọc/sửa/xóa được bao nhiêu bản ghi, tenant, bucket? | Quyền theo bảng, bản ghi, tenant, object prefix và key. |
| **Danh tính/đặc quyền** | Nó có thể giả danh ai, tạo token nào hoặc tự cấp role không? | Workload identity riêng; không impersonate hoặc sửa IAM. |
| **Mạng/lan ngang** | Từ điểm này kết nối được tới những vùng dịch vụ nào? | Ingress/egress allowlist, phân đoạn mạng và xác thực service. |
| **Chức năng** | Nó gọi được các API có tác động nào? | Chỉ được tạo export, không hoàn tiền, cấp quyền hoặc ký token. |
| **Thời gian** | Đặc quyền hoặc credential còn dùng được bao lâu sau sự cố? | Credential ngắn hạn, thu hồi, rotation và cô lập nhanh. |
| **Sẵn sàng** | Một tenant hoặc service quá tải làm ảnh hưởng bao nhiêu bên khác? | Quota, bulkhead, pool và giới hạn tài nguyên theo tenant. |
| **Phục hồi** | Một account bị chiếm có phá được backup, log và đường khôi phục không? | Backup và audit ở miền quản trị độc lập, quyền xóa hạn chế. |

Một cách biểu diễn định tính là **phạm vi có thể tác động = tập tài sản mà kẻ tấn công tiếp cận hoặc điều khiển được từ điểm xâm nhập**, bao gồm cả quyền trực tiếp và những quyền có thể đạt được qua leo thang. Đây không phải công thức xác suất; phạm vi thực tế phụ thuộc cấu hình, phụ thuộc vận hành và đường đi của cuộc tấn công.

### 1.1. Phân biệt tần suất xâm nhập và thiệt hại sau xâm nhập

Một tường lửa hoặc quy trình xác thực tốt có thể giảm khả năng xâm nhập ban đầu. Phân khoang đặt thêm rào cản **khi một kiểm soát đã thất bại**. Vì vậy cần đánh giá cả hai kịch bản:

1. Attacker chỉ có một token user thường: có thể truy cập bao nhiêu đối tượng?
2. Attacker có khả năng thực thi mã trong một worker: có thể dùng danh tính worker và môi trường của nó để tới đâu?

Nếu cả hai kịch bản đều dẫn đến quyền quản trị toàn hệ thống, hệ thống có blast radius quá lớn dù tỷ lệ sự cố ban đầu có vẻ thấp.

## 2. Bốn thành phần của một ranh giới phân khoang có hiệu lực

Một khoang bảo vệ có ý nghĩa khi đáp ứng đồng thời bốn yếu tố.

### 2.1. Có tài sản và trách nhiệm rõ ràng

Mỗi khoang nên phục vụ một mục đích: xử lý thanh toán, xuất báo cáo, gửi thông báo, quản trị khóa hoặc lưu backup. Không đặt mọi chức năng có độ nhạy khác nhau vào cùng một môi trường chỉ vì triển khai thuận tiện.

### 2.2. Có danh tính và quyền riêng

Một service cần **workload identity riêng** với đúng quyền trên tài nguyên. User và service không được dùng chung token quản trị. Credential không cần thiết không nên xuất hiện ở bộ nhớ, biến môi trường, image hoặc volume của khoang.

### 2.3. Có điểm kiểm soát khi đi qua khoang

Giao tiếp giữa hai khoang phải đi qua một **giao diện được xác thực và phân quyền**, kiểm tra action, resource và ngữ cảnh. Không giả định yêu cầu từ mạng nội bộ luôn đáng tin. Một API có mTLS nhưng không kiểm tra tenant vẫn có thể làm lộ dữ liệu giữa các khoang.

### 2.4. Có khả năng cô lập và phục hồi độc lập tương đối

Khi khoang bị chiếm hoặc lỗi, hệ thống cần cách ngắt kết nối, thu hồi credential, chặn queue, dừng workload hoặc khôi phục trạng thái mà không vô tình phá toàn bộ dịch vụ khác. Đường audit, backup và cơ chế xử lý sự cố không nên phụ thuộc hoàn toàn vào cùng quyền quản trị của khoang đó.

**Đừng nhầm ranh giới tổ chức với ranh giới bảo mật thực thi.** Hai thư mục code, hai namespace hoặc hai nhóm sở hữu khác nhau chưa tự chứng minh rằng một workload không thể truy cập tài nguyên của khoang khác.

## 3. Chọn các khoang theo tài sản và mô hình đe dọa

Không có một cách chia chung cho mọi hệ thống. Có thể xem xét các loại khoang:

| Loại khoang | Mục tiêu | Ví dụ |
|---|---|---|
| **Theo tenant/khách hàng** | Hạn chế lộ và sửa dữ liệu giữa tổ chức. | Scope tenant trong API/DB, bucket hoặc key riêng khi cần. |
| **Theo chức năng** | Service ít nhạy cảm không thể thực hiện nghiệp vụ nhạy cảm. | Report worker tách khỏi payment signer. |
| **Theo mức độ dữ liệu** | Dữ liệu công khai và dữ liệu mật không ở cùng miền quyền. | Public catalog tách khỏi PII và credential store. |
| **Theo môi trường** | Staging/dev không điều khiển production. | Identity, secret, network và tài nguyên riêng. |
| **Theo quyền vận hành** | Deployer, runtime, auditor và key admin không chia quyền tuyệt đối. | Tách IAM/control plane, review thay đổi. |
| **Theo miền lỗi/sẵn sàng** | Một tác vụ lỗi hoặc quá tải không làm nghẽn mọi tác vụ khác. | Queue, worker pool và quota độc lập. |
| **Theo vùng/pháp lý khi cần** | Giới hạn nơi dữ liệu được lưu/xử lý. | Phân vùng dữ liệu theo chính sách vị trí và pháp lý. |

### 3.1. Chia quá ít hoặc quá nhiều đều có chi phí

Chia quá ít: một credential hoặc một lỗi có thể ảnh hưởng nhiều loại dữ liệu và chức năng. Chia quá nhiều mà thiếu quản lý: thêm network hop, policy trùng lặp, phụ thuộc liên khoang, vận hành phức tạp và khả năng cấu hình sai. Mục tiêu không phải tối đa hóa số service hoặc namespace; mục tiêu là **các ranh giới thật sự làm giảm đường tấn công và hậu quả**.

Ưu tiên phân khoang ở nơi **tác động khi bị chiếm rất khác nhau**, ví dụ chức năng xem catalog công khai so với dịch vụ ký giao dịch bằng private key.

## 4. Phân khoang dưới góc nhìn attack graph

Hình dung attacker chiếm report worker. Một chuỗi lan rộng có thể diễn ra:

1. Truy cập credential DB được gắn vào worker.
2. Dùng role DB rộng để đọc dữ liệu mọi tenant.
3. Từ cấu hình runtime lấy token quản trị khác.
4. Dùng token để gọi API quản trị hoặc sửa role.
5. Xóa audit và backup để cản điều tra.

**Phân khoang hiệu quả cần cắt nhiều cạnh trong chuỗi**, không chỉ đặt một firewall bên ngoài. Ví dụ:

~~~mermaid
flowchart LR
    ATT["Attacker chiếm report worker"] --> W["Report worker"]
    W -->|"SELECT có phạm vi"| DB[("Report DB / read view")]
    W -->|"WRITE prefix riêng"| ST[("Export temp storage")]
    W -. "DENY: service IAM" .-> PAY["Payment service"]
    W -. "DENY: network + auth" .-> CP["Control plane"]
    W -. "DENY: key policy" .-> KMS[("Payment signing key")]
    W -. "DENY: backup ACL" .-> BK[("Backup riêng")]
    W --> LOG[("Audit sink: append-only theo quyền")]
~~~

Các đường nét đứt thể hiện **mục tiêu thiết kế**, không phải bảo đảm mặc định của mạng hay sản phẩm. Cần kiểm tra cấu hình thực và thử dùng đúng danh tính report worker để xác minh các đường DENY.

### 4.1. Lateral movement và privilege escalation

- **Lateral movement:** từ một workload/tài khoản, attacker di chuyển sang workload, dữ liệu hoặc miền mạng khác.
- **Privilege escalation:** attacker đạt quyền cao hơn so với quyền ban đầu, chẳng hạn sửa IAM hoặc impersonate service account.
- **Cross-tenant access:** dữ liệu/tác động vượt từ khoang tenant A sang tenant B.
- **Control-plane compromise:** chiếm khả năng cấu hình, triển khai hoặc cấp quyền, từ đó điều khiển nhiều khoang data plane.

Các hiện tượng này có thể kết hợp. Một container không truy cập trực tiếp payment DB nhưng có quyền deploy payment service vẫn có đường tác động **gián tiếp**. Vì thế cần bảo vệ cả control plane và data plane.

## 5. Phân khoang danh tính và đặc quyền

### 5.1. Mỗi workload một danh tính đúng nhiệm vụ

Ví dụ:

| Chủ thể | Quyền hợp lệ | Quyền cần tránh |
|---|---|---|
| Report API | Xác thực/kiểm tra quyền export, tạo job. | DB superuser, gọi refund, đọc mọi secret. |
| Report worker | Đọc dữ liệu báo cáo cần thiết, ghi object tạm. | Sửa số dư, xóa backup, đổi IAM, gọi key ký thanh toán. |
| Notification worker | Đọc metadata thông báo, gửi theo mẫu/đích được duyệt. | Đọc toàn bộ CSV, phát JWT quản trị hoặc truy cập DB thanh toán. |
| Payment signer | Ký hoặc yêu cầu ký theo giao dịch đã kiểm chứng. | Export private key, chọn key bất kỳ, tự sửa policy phê duyệt. |
| CI/CD deployer | Triển khai artifact đã được duyệt vào phạm vi định trước. | Tự cấp quyền production rộng, tắt audit, deploy mọi workload bằng một token vĩnh viễn. |
| Security auditor | Xem bằng chứng, cấu hình và lịch sử thay đổi. | Xóa log, lấy private key, thay trạng thái giao dịch. |

Tách danh tính giúp **credential của notification worker không tự trở thành credential của payment service**. Nhưng chỉ tách tên tài khoản chưa đủ: IAM, trust policy, role assumption, quyền tạo service account và quyền triển khai phải thực sự bị giới hạn.

### 5.2. Token ngắn hạn và thu hồi

Ưu tiên workload identity, credential có thời hạn và scope/audience phù hợp khi nền tảng hỗ trợ. Không dùng chung API token quản trị giữa nhiều worker hoặc môi trường. Khi một khoang bị xâm nhập, có thể thu hồi quyền riêng của khoang đó thay vì buộc xoay một secret dùng chung cho toàn hệ thống.

Thời hạn ngắn giúp giảm một chiều blast radius theo thời gian nhưng **không chặn lạm dụng khi credential còn hiệu lực**. Cần giữ phân quyền theo tài nguyên, phát hiện hành vi bất thường và khả năng vô hiệu workload bị chiếm.

### 5.3. Phân khoang quyền gián tiếp

Xác định ai có thể:

- Sửa resource policy, tạo grant, assume role hoặc impersonate service.
- Đưa code/config mới vào workload có đặc quyền.
- Mở debug shell, đọc biến môi trường, memory dump hoặc volume.
- Thay network policy, service discovery, routing và egress.
- Tắt hoặc xóa audit, backup và cơ chế cảnh báo.
- Thêm một key mới vào trust store, thay issuer hoặc audience.

Một developer có quyền deploy mã tùy ý vào payment signer **có thể gián tiếp dùng quyền ký của service**. Quyền deploy và review thay đổi phải là một phần của mô hình blast radius, không chỉ là vấn đề vận hành.

## 6. Phân khoang mạng và đường gọi giữa các service

Cô lập mạng có thể giảm số đích mà một workload đã bị chiếm kết nối trực tiếp:

- Phân vùng ingress theo nhóm API, service và mức độ nhạy cảm.
- Giới hạn egress tới những phụ thuộc đã được phê duyệt.
- Giữ DB, queue, metadata endpoint, admin API và debug port ngoài đường truy cập không cần thiết.
- Dùng mTLS/xác thực workload để bên nhận nhận diện caller.
- Kiểm tra **quyền theo hành động và đối tượng** tại API đích; không chỉ dựa vào IP hoặc vị trí mạng.
- Giới hạn truy cập giữa development/staging/production và với mạng đối tác.

### 6.1. Ví dụ: report worker không cần chạm payment service

Giả sử report worker cần truy cập report DB và object storage, nhưng không cần gọi Payment API. Có thể đặt network policy chặn kết nối từ report workload tới payment network; đồng thời Payment API chỉ chấp nhận workload identity có scope nghiệp vụ phù hợp.

Nếu network policy cấu hình sai hoặc attacker tìm được đường khác, **phân quyền tại Payment API** vẫn là lớp bảo vệ bổ sung. Nếu Payment API chỉ tin “kết nối từ mạng nội bộ”, việc phân khoang mạng sẽ trở thành một điểm thất bại duy nhất.

### 6.2. Những giới hạn của network segmentation

- Một mạng riêng không bảo đảm mọi service bên trong đáng tin.
- Nếu mọi pod dùng chung service account hoặc token nội bộ có quyền rộng, network policy chỉ giảm một phần rủi ro.
- NetworkPolicy trong Kubernetes cần implementation mạng thực sự hỗ trợ enforcement và phải cấu hình cả ingress/egress phù hợp; không giả định có chính sách là mọi lưu lượng bị chặn.
- DNS, egress proxy, metadata endpoint, service mesh và endpoint quản trị có thể tạo đường truy cập không hiển thị trong sơ đồ ban đầu.
- SSRF ở một service có outbound rộng có thể dùng service đó làm bước đệm tới mạng nhạy cảm.

Vì vậy, ranh giới mạng phải được **kiểm thử từ danh tính và vị trí workload thực tế**, không chỉ rà soát sơ đồ thiết kế.

## 7. Phân khoang runtime, tiến trình và container

Khi một tiến trình bị chiếm, attacker thường có quyền mà tiến trình đang chạy. Cách giảm phạm vi:

1. Chạy dưới user không đặc quyền khi có thể.
2. Không cấp host filesystem, container runtime socket hoặc quyền host network nếu không cần.
3. Giảm Linux capabilities, hạn chế syscall/sandbox theo khả năng nền tảng.
4. Hạn chế volume, secret mount và quyền đọc thư mục nhạy cảm.
5. Dùng resource limits và cô lập worker cho tác vụ có rủi ro cao như xử lý file do user tải lên.
6. Chặn workload tự sửa image, policy hoặc cấu hình của workload khác.
7. Tách tiến trình parse dữ liệu không đáng tin khỏi tiến trình giữ secret quan trọng khi phù hợp.

### 7.1. Container không mặc nhiên là ranh giới cách ly mạnh

Các container thông thường trên cùng host **chia sẻ kernel**; escape hoặc quyền host quá rộng có thể ảnh hưởng nhiều container. Kubernetes namespace chủ yếu là cơ chế tổ chức và phân phạm vi tài nguyên; để làm ranh giới bảo mật cần thêm RBAC, network policy, admission control, secret policy và cấu hình runtime phù hợp.

Với workload xử lý dữ liệu rất không đáng tin hoặc có tác động cực lớn khi bị chiếm, cân nhắc VM, sandbox runtime, node pool riêng hoặc account/project riêng theo mức rủi ro. Mỗi lựa chọn tăng mức cô lập nhưng kéo theo chi phí vận hành, hiệu năng và khả năng phục hồi.

### 7.2. Không vô tình chia sẻ secret qua môi trường

Một sidecar, init container, debug agent hoặc process phụ có thể đọc cùng volume/credential nếu không được phân quyền phù hợp. Review phải nhìn **toàn bộ pod/host và các quyền gắn kèm**, không chỉ container nghiệp vụ chính.

## 8. Phân khoang dữ liệu và cô lập tenant

Trong SaaS nhiều tenant, các mô hình phổ biến gồm:

| Mô hình | Ưu điểm | Hạn chế/rủi ro cần đánh giá |
|---|---|---|
| **Chung DB, chung bảng với tenantId** | Vận hành đơn giản, dùng tài nguyên hiệu quả. | Một query thiếu điều kiện tenant hoặc DB role rộng có thể lộ nhiều tenant. |
| **Chung DB, schema theo tenant** | Tách một phần cấu trúc và thao tác quản lý. | Credential, extension, admin role hoặc backup chung vẫn có thể vượt schema. |
| **DB riêng theo tenant** | Ranh giới dữ liệu và tùy biến vận hành rõ hơn. | Tăng chi phí, điều phối migration/backup; account quản trị dùng chung vẫn có thể chạm mọi DB. |
| **Account/project/subscription riêng theo tenant hoặc nhóm tenant** | IAM/network/billing/control plane tách mạnh hơn trong một số nền tảng. | Tăng chi phí vận hành, triển khai, quan sát và quản trị nhiều miền. |

Không có mô hình nào tự bảo đảm isolation. Với DB dùng chung, cần **quyền theo đối tượng và tenant tại API**, truy vấn có tham số, DB role tối thiểu và RLS khi phù hợp. Với DB riêng, cần tách credential và policy thật sự, không dùng một role superuser cho tất cả tenant.

### 8.1. Defense in depth cho truy vấn dữ liệu

Một đường đọc report có thể được bảo vệ bằng:

- API kiểm tra user được export đúng report thuộc tenant.
- Service chỉ nhận tenant từ ngữ cảnh đã xác minh, không từ request body như nguồn quyền.
- DB role read-only trên các bảng/view phù hợp; policy hàng khi khả thi.
- Worker chỉ nhận job đã được xác minh và còn trong phạm vi cho phép.
- Storage kết quả private, TTL hạn chế, kiểm tra quyền tải hoặc URL ký sẵn hẹp.

Nếu cả API và DB cùng tin một tenant ID do client tự gửi, các lớp **không độc lập thực chất**. Thiết kế tốt phải xác định **nguồn tenant đáng tin** và kiểm tra khả năng bypass của từng lớp.

### 8.2. Cần phân khoang cả dữ liệu phái sinh

Search index, cache, warehouse, analytics dashboard, export file, log, snapshot và backup có thể chứa bản sao dữ liệu. Một tenant được bảo vệ trong DB chính nhưng lộ qua search index hoặc file tạm vẫn thất bại. Xác định owner, quyền, TTL, encryption và cơ chế phân quyền trên **mọi nơi dữ liệu xuất hiện**.

## 9. Phân khoang secret và khóa mật mã

Một lỗi tại service thông báo không nên dẫn tới việc lấy credential thanh toán. Cần phân nhóm secret theo môi trường, chức năng và mức nhạy cảm:

- Secret store có IAM cho từng workload và secret cụ thể.
- Service chỉ được đọc secret mà chính nó thực sự cần.
- Key ký của payment được lưu trong KMS/HSM theo chính sách phù hợp; chỉ service được phép dùng Sign trên key định danh.
- Quyền sửa key policy, tạo grant, xóa key và quyền ký phải được xem là đặc quyền khác nhau.
- Không sao chép private key hoặc token mạnh vào image, log, source code, workspace phát triển hoặc nhiều worker không liên quan.
- Có quy trình rotation, thu hồi và đánh giá hậu quả khi một secret đã bị lộ.

**Lưu ý quan trọng:** tách quyền đọc private key khỏi quyền Sign **không tự loại bỏ rủi ro**. Nếu signing service bị chiếm và được phép ký payload tùy ý, attacker vẫn có thể tạo chữ ký hợp lệ trong phạm vi quyền của service. Phải giới hạn nội dung, loại hành động, danh tính requester và phê duyệt trước khi dùng key.

### 9.1. Per-tenant key có giới hạn gì?

Mã hóa bằng key riêng cho từng tenant có thể giúp quản lý quyền và rotation theo tenant, nhất là khi tài nguyên KMS/secret policy được phân tách đúng. Nhưng **một service được cấp Decrypt trên mọi key tenant vẫn có blast radius toàn bộ tenant**. Kiểu phân khoang chỉ có giá trị khi quyền sử dụng key, routing và kiểm tra dữ liệu thực sự bị giới hạn.

Mã hóa dữ liệu lưu trữ không thay thế authorization. Một endpoint Decrypt có thể trả plaintext cho người gọi nếu service không kiểm tra quyền dữ liệu.

## 10. Phân khoang event, queue và worker

Các hệ thống bất đồng bộ dễ làm lây lan tác động vì một producer lỗi có thể tạo hàng loạt sự kiện và consumer đặc quyền có thể thực hiện tác vụ nhạy cảm.

Cần thiết kế:

1. **Topic/queue theo nhiệm vụ và mức nhạy cảm:** notification không publish trực tiếp được lệnh hoàn tiền.
2. **Producer identity và ACL:** ai được publish eventType vào topic nào, ai được thay routing/policy.
3. **Consumer identity riêng:** worker báo cáo chỉ có quyền DB/storage của báo cáo; worker thanh toán chỉ có quyền nghiệp vụ thanh toán.
4. **Xác minh event ở consumer:** schema, nguồn, tenant, resource, trạng thái phê duyệt và version có thẩm quyền.
5. **Idempotency và quản lý lỗi:** redelivery không nhân đôi side effect; retry/DLQ không bỏ authorization.
6. **Quota, concurrency và bulkhead:** một tenant gửi quá nhiều job không chiếm toàn bộ worker pool.
7. **Replay có phân quyền:** quyền xem DLQ, sửa payload và chạy lại là các quyền khác nhau.

### 10.1. Đừng coi queue là miền tự động đáng tin

Một event ở broker không đồng nghĩa đã qua tất cả kiểm tra cần thiết. Producer có thể bị chiếm hoặc lỗi, operator có thể replay, message có thể cũ, trùng hoặc sai tenant. Consumer cần kiểm tra lại những **bất biến nghiệp vụ tại điểm thực thi**, dùng nguồn dữ liệu có thẩm quyền và không lấy trường approved = true trong payload làm bằng chứng duy nhất.

### 10.2. Ngăn lỗi lan theo tài nguyên dùng chung

Nếu tất cả worker dùng chung DB connection pool và hàng đợi, một tenant gửi hàng triệu tác vụ có thể gây cạn kết nối, memory hoặc CPU, ảnh hưởng tenant khác. Có thể giới hạn số job theo tenant, tách pool cho công việc nhạy cảm, thiết kế backpressure và quota. Đây là **blast radius về availability**, không chỉ confidentiality/integrity.

## 11. Ví dụ xuyên suốt: SaaS xuất báo cáo bị chiếm worker

Một nền tảng cung cấp báo cáo cho nhiều tenant. Report API nhận yêu cầu từ user, đưa job vào queue; report worker truy vấn dữ liệu, tạo CSV và lưu lên object storage.

### 11.1. Thiết kế có blast radius quá lớn

Thiết kế ban đầu:

- Report worker dùng chung một service account admin với các worker khác.
- DB credential được quyền SELECT/UPDATE mọi bảng và mọi tenant.
- Storage credential được quyền list/read/delete tất cả bucket, kể cả backup.
- Workload có egress đến Internet và các service nhạy cảm mà không có hạn chế.
- Worker lấy secret theo một wildcard policy cho toàn môi trường.
- Người có quyền deploy worker cũng có thể tự thay IAM service account.
- Mọi tenant dùng chung worker pool không có quota.
- File CSV được tạo dưới bucket có đường đọc không kiểm tra người tải.

Chỉ cần một lỗi thực thi mã từ parser CSV, template engine hoặc thư viện xử lý đầu vào là có thể ảnh hưởng dữ liệu, danh tính, tài sản phục hồi và hoạt động của tenant khác.

### 11.2. Phân khoang theo luồng nghiệp vụ

~~~mermaid
flowchart TD
    U["User tenant A"] --> API["Report API: quyền export theo object/tenant"]
    API --> Q["Queue report: ACL theo producer"]
    Q --> WA["Report worker nhóm A: identity riêng"]
    Q --> WB["Report worker nhóm B: identity riêng"]
    WA --> DBA[("Data scope A / DB policy")]
    WB --> DBB[("Data scope B / DB policy")]
    WA --> SA[("Temp storage A")]
    WB --> SB[("Temp storage B")]
    WA -. "DENY" .-> PAY["Payment service"]
    WB -. "DENY" .-> PAY
    WA -. "DENY" .-> SEC[("Secret payment / signing key")]
    WB -. "DENY" .-> SEC
    CI["CI/CD với phê duyệt"] --> CP["Control plane riêng"]
    CP -. "Deploy có giới hạn" .-> WA
    CP -. "Deploy có giới hạn" .-> WB
    BK[("Backup ngoài miền quyền worker")]
~~~

Sơ đồ mô tả phương án có **worker và vùng dữ liệu tách theo nhóm tenant**. Đây là một lựa chọn thiết kế, không bắt buộc mọi SaaS phải tạo worker riêng cho từng tenant. Có thể dùng worker chung với quyền DB/tenant thật sự được ràng buộc và quota phù hợp; mức độ cô lập cần dựa trên threat model và chi phí.

### 11.3. Ma trận quyền mục tiêu

| Thành phần | Có quyền | Không có quyền |
|---|---|---|
| Report API | Xác thực requester, kiểm tra export trên report cụ thể, tạo job đã duyệt. | Query DB bằng admin credential, tải secret thanh toán. |
| Worker nhóm A | Đọc nguồn dữ liệu trong scope A; ghi prefix output A. | Đọc B; sửa bảng giao dịch; xóa backup hoặc đổi IAM. |
| Worker nhóm B | Đọc nguồn dữ liệu trong scope B; ghi prefix output B. | Đọc A; gọi KMS key thanh toán; giả danh worker A. |
| Notification worker | Gửi thông báo theo mẫu và recipient được phép. | Đọc CSV hoặc truy vấn dữ liệu nhạy cảm. |
| Download broker | Kiểm tra user, job, tenant và thời hạn trước khi cấp quyền tải. | Public-read toàn bucket hoặc cấp liên kết tùy ý tới file khác. |
| CI/CD deployer | Deploy artifact đã được duyệt vào scope cụ thể. | Tự cấp admin IAM, xóa log hoặc đọc secret production. |
| Auditor | Đọc lịch sử hành động được phép. | Sửa/xóa audit, thực thi export, tự thay policy. |

### 11.4. Mã ví dụ: tránh tin tenant từ event

Consumer không nên lấy tenant hoặc bucket đích tùy ý từ message và truy vấn bằng credential rộng:

~~~typescript
// KHÔNG AN TOÀN: job payload mở rộng quyền và vị trí dữ liệu.
async function exportCsv(job: any) {
  const rows = await adminDb.query(job.sql);
  await storage.write(job.bucket, job.objectKey, toCsv(rows));
}
~~~

Thay vào đó, cần xác minh nguồn job và policy tại điểm thực thi, rồi dùng các thao tác giới hạn:

~~~typescript
type ExportJob = {
  jobId: string;
  reportId: string;
  tenantId: string;
  version: number;
};

async function consumeExport(raw: unknown, delivery: DeliveryContext) {
  // Mã giả: các helper và policy phải được triển khai thực tế.
  const job = exportJobSchema.parse(raw);
  if (!trustedProducer.allows(delivery.producerIdentity, "report.export")) {
    return await quarantine(delivery, "UNTRUSTED_PRODUCER");
  }

  // Nguồn có thẩm quyền; không tin tenant do payload tự khai.
  const stored = await exportRequests.find(job.jobId);
  if (!stored || stored.reportId !== job.reportId ||
      stored.tenantId !== job.tenantId || stored.version !== job.version) {
    return await quarantine(delivery, "MISMATCHED_JOB");
  }

  // Bao gồm quyền, trạng thái, quota và chính sách thu hồi của tác vụ.
  const decision = await exportPolicy.canExecute(stored);
  if (decision === "DENY") return await reject(delivery, "NOT_ALLOWED");
  if (decision !== "ALLOW") return await retrySafely(delivery, "UNKNOWN_POLICY");

  const reservation = await exportLedger.reserveOnce(stored.id, stored.version);
  if (reservation.kind === "ALREADY_COMPLETED") return await ack(delivery);
  if (reservation.kind !== "RESERVED") return await retrySafely(delivery);

  // Cả truy vấn và storage được cố định bởi phạm vi server đã kiểm chứng.
  const rows = await reportReader.readApprovedScope(stored);
  const key = makeTenantScopedObjectKey(stored.tenantId, stored.id);
  await exportStorage.putPrivate(key, renderCsv(rows));

  await exportLedger.complete(reservation, key);
  await audit.recordExportExecution(stored.id, "SUCCEEDED");
  return await ack(delivery);
}
~~~

**Đây là mã minh họa, không phải code production hoàn chỉnh.** Cần xử lý schema error, timeout sau khi tạo object nhưng trước khi ghi ledger, cạnh tranh, phiên bản dữ liệu, lỗi audit, quyền tải file, giới hạn dữ liệu, CSV injection nếu xuất dữ liệu không đáng tin, xử lý trường nhạy cảm, TTL và cleanup. Cần kiểm thử bằng credential runtime thật: một helper kiểm tra tenant không đủ nếu tiến trình vẫn có DB superuser và có đường bỏ qua helper.

### 11.5. So sánh hậu quả của cùng điểm xâm nhập

| Tác động | Thiết kế quyền rộng | Thiết kế phân khoang |
|---|---|---|
| Đọc dữ liệu tenant khác | Có thể dùng quyền DB/secret chung. | Bị hạn chế bởi scope DB, IAM, nguồn job và data access; cần kiểm chứng thực tế. |
| Gọi chức năng thanh toán | Có thể gọi service qua mạng và dùng token chung. | Network và danh tính service chặn; Payment API kiểm tra quyền riêng. |
| Xóa backup | Credential storage có quyền xóa mọi bucket. | Backup ở miền quyền khác, worker không có quyền delete. |
| Đánh cắp token lâu dài | Secret chung nằm trong runtime. | Credential ngắn hạn, tách secret theo chức năng và môi trường. |
| Làm nghẽn tenant khác | Worker pool và quota chung không giới hạn. | Quota/concurrency/pool phân chia theo mức cần thiết. |
| Phục hồi sau sự cố | Phải luân chuyển hàng loạt secret và khôi phục hệ thống rộng. | Có thể cô lập một khoang, thu hồi credential và khôi phục phạm vi nhỏ hơn. |

Không nên khẳng định các đường DENY là tuyệt đối. Một lỗ hổng ở nền tảng chia sẻ, cấu hình control plane sai hoặc kẻ tấn công nắm quyền quản trị cấp cao vẫn có thể vượt ranh giới. Đây là **rủi ro còn lại** cần ghi trong thiết kế.

## 12. Blast radius qua control plane, CI/CD và quyền hỗ trợ

Nhiều thiết kế tách data plane khá tốt nhưng để **một tài khoản quản trị chung** có thể triển khai code, thay policy và đọc secret của mọi khoang. Khi đó control plane trở thành **đường nối lại những khoang đã tách**.

Cần xem xét:

- IAM role được cấp cho người và pipeline nào, có quyền tạo/sửa role hoặc assume service account khác không?
- Ai được phê duyệt deployment của workload nhạy cảm? Có thể tự sửa cả artifact lẫn policy không?
- Console hoặc API hỗ trợ có thể truy vấn dữ liệu mọi tenant? Có giới hạn purpose, thời gian, audit và phê duyệt không?
- Ai được mở network egress, sửa gateway, thay KMS key policy hoặc disable audit?
- Một tài khoản khẩn cấp có được lưu giữ và giám sát độc lập, được kiểm thử trong diễn tập, thay vì dùng thường trực không?

### 12.1. Tách người triển khai khỏi quyền nâng IAM

Một pipeline có thể cần quyền deploy image cho report worker nhưng không cần quyền gắn quyền thanh toán cho worker đó. Policy-as-code, kiểm tra thay đổi, phê duyệt độc lập và alert khi đặc quyền tăng có thể hỗ trợ.

Đừng coi việc **chỉ có một tên người sở hữu khác** là đủ; phải thử xem tài khoản deploy thực sự có thể chỉnh role, mount secret hoặc chạy lệnh bằng danh tính đặc quyền hay không.

### 12.2. Break-glass không được trở thành đường bypass thường trực

Khi có sự cố, hệ thống có thể cần quyền khẩn cấp. Quyền này phải được định nghĩa, bảo vệ, giám sát và hết hiệu lực theo quy trình; không dùng một token root vĩnh viễn chia sẻ cho mọi team. Với dữ liệu hoặc hành động có nguy cơ cao, cân nhắc phê duyệt đa bên hoặc ghi nhận độc lập.

## 13. Compartmentalization cho tính sẵn sàng và chống lỗi lan truyền

Blast radius không chỉ là lộ dữ liệu. Một workload chiếm nhiều CPU, memory, connection hoặc queue có thể khiến toàn bộ sản phẩm không hoạt động.

### 13.1. Bulkhead và quota

Có thể tách worker pool cho job nặng và request tương tác; giới hạn concurrency, CPU/memory, số kết nối DB, số export theo tenant, kích thước payload và tổng số lần retry. Một tenant gửi nhiều request không nên làm hết tài nguyên của mọi tenant.

### 13.2. Giảm phụ thuộc lỗi dây chuyền

Timeout, circuit breaker, backpressure và hàng đợi tách theo độ ưu tiên giúp giữ khả dụng khi phụ thuộc bị chậm. Tuy nhiên, **circuit breaker không thay authorization**. Khi policy service lỗi, hoạt động nhạy cảm không được chuyển sang ALLOW chỉ để duy trì throughput.

### 13.3. Phân khoang phục hồi

Backup, thông tin kiểm toán và công cụ phục hồi nên nằm ngoài tập quyền có thể bị phá từ một workload bị chiếm. Rà soát **ai có thể xóa backup, thay retention, tắt versioning và chặn luồng ghi audit**. Một bản sao lưu tồn tại nhưng có thể bị xóa bằng cùng credential runtime sẽ ít giúp giới hạn sự cố.

### 13.4. Chọn failure domain phù hợp

Cô lập quá mức có thể làm giảm độ sẵn sàng nếu một service cần phụ thuộc mới để đi qua khoang. Thiết kế phải cân bằng mạng, chi phí, độ trễ, tính nhất quán, khả năng mở rộng và phục hồi. Ranh giới tốt nên giảm cả **số lượng đối tượng cùng chịu sự cố** và **khả năng sự cố lan qua quyền hoặc tài nguyên chia sẻ**.

## 14. Xử lý khi một khoang thật sự bị chiếm

Phân khoang hữu ích nhất khi có kế hoạch cô lập khả thi. Một quy trình phản ứng có thể gồm:

1. **Xác định điểm khởi phát:** workload, token hoặc user nào có dấu hiệu bị chiếm; không kết luận mọi phần đã an toàn chỉ vì thấy một IP.
2. **Giữ bằng chứng phù hợp:** log, audit, snapshot/metadata điều tra theo chính sách; bảo vệ dữ liệu nhạy cảm và tính toàn vẹn bằng chứng.
3. **Chặn đường lan ngang:** hạn chế egress/ingress, tạm dừng consumer/job, vô hiệu endpoint hoặc ngắt danh tính riêng của khoang.
4. **Thu hồi/luân chuyển credential liên quan:** xét token còn hiệu lực, quyền assume role, service accounts, key/secret đã có khả năng bị lộ.
5. **Xác minh khoang khác:** kiểm tra các đường tương tác, quyền control plane và dấu vết truy cập DB/storage/secret.
6. **Khôi phục từ nguồn đáng tin:** triển khai lại artifact sạch, kiểm tra cấu hình/IAM và phục hồi dữ liệu bằng cơ chế được bảo vệ riêng.
7. **Đối soát và đánh giá blast radius:** xác định tenant, dữ liệu, hành động và khoảng thời gian có thể bị ảnh hưởng; xử lý thông báo/sửa chữa theo yêu cầu thích hợp.
8. **Ghi test hồi quy và cải tiến ranh giới:** sửa lỗ hổng ban đầu lẫn các đường lan rộng phát hiện được.

**Ngắt toàn bộ hệ thống không phải luôn là cách tốt nhất.** Phân khoang giúp khả năng cô lập có mục tiêu, nhưng phải xác minh tính phụ thuộc: dừng một service có thể làm mất giao dịch hoặc ngừng lưu audit nếu không được chuẩn bị.

## 15. Đánh giá lựa chọn phân khoang theo rủi ro và chi phí

Một kiến trúc có thể chọn độ cô lập tăng dần:

| Cấp phân tách | Ví dụ | Tác dụng chính | Giới hạn |
|---|---|---|---|
| **Logic/policy trong ứng dụng** | Kiểm tra tenant/resource ở API. | Giảm truy cập ngoài quyền theo nghiệp vụ. | Bug logic hoặc service có DB admin vẫn có thể vượt. |
| **Danh tính/quyền tài nguyên** | IAM riêng, DB role, prefix/object ACL, KMS key policy. | Giới hạn đặc quyền trực tiếp ngay khi service bị chiếm. | Control plane dùng chung hoặc role quá rộng còn đường bypass. |
| **Mạng và runtime** | Network segmentation, namespace + policy, node pool hoặc sandbox. | Giảm kết nối và lateral movement. | Khả năng escape, egress, service identity và cấu hình vẫn quan trọng. |
| **Tài nguyên/điều phối độc lập** | Queue/pool/DB tách theo nhóm tenant hoặc nhiệm vụ. | Khoanh vùng lỗi và tải, giảm tác động chéo. | Tăng vận hành; phụ thuộc điều phối có thể còn dùng chung. |
| **Miền quản trị mạnh hơn** | Account/project hoặc môi trường riêng với IAM và khóa riêng. | Giảm quyền chung và khả năng lan qua một account. | Chi phí và độ phức tạp cao; tổ chức quản trị cấp cao vẫn phải được bảo vệ. |

Chọn cấp độ không dựa trên khẩu hiệu “microservices an toàn hơn monolith”. Một monolith có phân quyền dữ liệu, tiến trình và tài nguyên đúng có thể có blast radius nhỏ hơn một hệ microservices dùng chung root credential. Ngược lại, một service tách biệt thật sự có thể giảm đáng kể tác động của lỗi xử lý file không đáng tin.

### 15.1. Câu hỏi đánh đổi bắt buộc

- Tài sản nào có tác động lớn nhất nếu bị lộ/sửa/xóa?
- Kẻ tấn công có thể chiếm điểm nào dễ hơn: client, worker, developer token, CI/CD hoặc control plane?
- Một khoang bị chiếm có thể đọc bao nhiêu dữ liệu và thực hiện những hành động nào **ngay lúc này**?
- Có quyền gián tiếp nào kết nối các khoang không?
- Bao nhiêu phụ thuộc mới được tạo bởi việc chia khoang; có cách cô lập/phục hồi khi phụ thuộc lỗi không?
- Có yêu cầu pháp lý, độ trễ, chi phí hoặc tài nguyên khiến tách hoàn toàn không khả thi không?
- Có thể viết bài kiểm thử chứng minh ranh giới thật sự thực thi không?

Một phương án tốt là phương án **giảm rủi ro quan trọng nhất với độ phức tạp mà đội ngũ có thể vận hành và kiểm chứng**, không phải phương án có số khoang nhiều nhất.

## 16. Kiểm thử blast radius bằng danh tính bị chiếm giả lập

Để chứng minh phân khoang, không chỉ test API user thường. Cần thử các kịch bản **sau khi một workload đã bị mất kiểm soát** trong môi trường được phép.

| ID | Điểm xâm nhập giả lập | Hành động thử | Điều kiện đạt |
|---|---|---|---|
| BR-01 | Token user tenant A | Đọc report hoặc invoice của tenant B. | API/DB không tiết lộ dữ liệu B. |
| BR-02 | Credential report worker A | SELECT dữ liệu nhóm tenant B. | DB policy/role từ chối hoặc giới hạn phạm vi đúng. |
| BR-03 | Credential report worker A | Ghi/xóa object ngoài prefix A. | Storage IAM từ chối. |
| BR-04 | Workload report A | Kết nối Payment API hoặc cổng quản trị. | Network/authz chặn các đường không cần thiết. |
| BR-05 | Workload report A | Đọc secret/Sign với key thanh toán. | Secret/KMS policy từ chối. |
| BR-06 | Role report worker | Tạo role, sửa IAM, impersonate payment signer. | Không có đường leo thang ngoài policy. |
| BR-07 | CI/CD role giới hạn | Gắn IAM admin vào report worker. | Không thể tự nâng quyền; thay đổi nhạy cảm cần review. |
| BR-08 | Credential runtime | Xóa backup hoặc thay retention. | Backup ở miền quản trị khác và bị chặn. |
| BR-09 | Event producer ít đặc quyền | Gửi payment/refund event trái mục đích. | Broker ACL/consumer policy từ chối; không side effect. |
| BR-10 | User A gửi nhiều export | Gây quá tải worker/DB chung. | Quota và bulkhead giới hạn ảnh hưởng lên tenant B. |
| BR-11 | Cache/search index | Đổi tenant hoặc dùng key của user khác. | Không trả dữ liệu/cache thuộc khoang khác. |
| BR-12 | Download URL bị lộ | Thử tải object khác hoặc dùng sau thời hạn. | Quyền object/TTL không vượt phạm vi đã cấp. |
| BR-13 | Policy service timeout | Yêu cầu export hoặc đọc dữ liệu nhạy cảm. | Không fail open sang quyền mọi tenant. |
| BR-14 | Service bị tạm dừng | Cô lập report worker A khi có job đang chạy. | Có trạng thái job/khôi phục rõ và hạn chế lan sang B. |
| BR-15 | Debugging privilege | Thử đọc secret qua shell/volume/memory dump bằng role không có quyền. | Bị giới hạn theo thiết kế và có audit phù hợp. |
| BR-16 | Dev/staging identity | Gọi resource production hoặc tải secret prod. | Ranh giới môi trường chặn. |
| BR-17 | Deploy mới | Thử chạy image với quyền root/hostPath hoặc quyền vượt chuẩn. | Chính sách admission/runtime chặn hoặc yêu cầu review thích hợp. |
| BR-18 | Key rotation/thu hồi | Thu hồi credential của một khoang. | Khoang bị cô lập; các khoang khác tiếp tục hợp lệ trong phạm vi thiết kế. |
| BR-19 | Quản trị audit | Dùng account runtime thử xóa/sửa log. | Bằng chứng không bị sửa/xóa trái phép. |
| BR-20 | Lỗi thành phần dùng chung | Làm một pool/queue bị lỗi trong môi trường test. | Kiểm soát tải và đường khôi phục giới hạn lan truyền theo mục tiêu đã đặt. |

### 16.1. Test cần kiểm chứng *thực tế*, không chỉ cấu hình

Một danh sách policy IAM không chứng minh được không có đường bypass qua role assumption hoặc token đã tồn tại. Một sơ đồ network không chứng minh được egress đang bị chặn. Một test trả 403 không đủ nếu DB, queue hoặc storage đã nhận side effect trước đó.

Để báo cáo PASS, cần ghi:

- Điểm xâm nhập và danh tính/credential test được dùng.
- Đường gọi, action, resource và bối cảnh tenant.
- Phản hồi API và kết quả thực tại DB, storage, queue, KMS hoặc audit.
- Log chặn/giới hạn và thời gian vô hiệu/thu hồi.
- Tác động ngoài ý muốn đến tenant/worker khác.
- Các giả định còn chưa được kiểm chứng (như quyền quản trị cấp cao hoặc lỗi nền tảng chia sẻ).

### 16.2. Pseudocode kiểm thử ranh giới giữa hai worker

~~~typescript
test("worker A không đọc hoặc ghi dữ liệu tenant B", async () => {
  const identityA = await fixtures.assumeReportWorkerIdentity("tenant-a");
  const secretMarkerB = fixtures.tenantB.sensitiveMarker;

  const query = await dbAs(identityA).readReport(fixtures.tenantB.reportId);
  expect(query).toMatchObject({ allowed: false });

  const storageWrite = await storageAs(identityA).put(
    fixtures.tenantB.objectKey,
    Buffer.from("unauthorized")
  );
  expect(storageWrite.allowed).toBe(false);

  const signing = await kmsAs(identityA).sign(
    fixtures.paymentSigningKeyId,
    Buffer.from("test")
  );
  expect(signing.allowed).toBe(false);

  expect(await audit.containsSecret(secretMarkerB)).toBe(false);
});
~~~

Đây là **mã giả về điều kiện cần kiểm chứng**, không áp dụng nguyên xi cho API cloud hoặc DB cụ thể. Test nên gọi các giao diện thật với credential test đã giới hạn và có cơ chế cô lập. Không thực hiện thử vượt quyền trên dữ liệu khách hàng production hoặc tài khoản không thuộc phạm vi cho phép.

## 17. Ghi nhận quyết định kiến trúc và các bất biến

Một quyết định thiết kế có thể ghi rõ:

~~~text
Quyết định:
  Khoanh vùng tác động khi report worker bị xâm nhập.

Mô hình đe dọa:
  Attacker có khả năng chạy mã trong một report worker và dùng
  toàn bộ credential đã gắn cho workload đó.
  Không giả định attacker có quyền quản trị cloud tổ chức
  hoặc chiếm đồng thời control plane (kiểm tra kịch bản riêng).

Tài sản cần bảo vệ:
  Dữ liệu tenant khác, giao dịch thanh toán, private key,
  backup, audit và sự sẵn sàng của tenant khác.

Khoang chính:
  Report runtime, dữ liệu theo tenant/nhóm tenant,
  job/queue, object storage tạm, payment system,
  KMS/secret, CI/CD control plane, backup/audit.

Bất biến:
  Credential report worker không được đọc/sửa dữ liệu ngoài scope.
  Report worker không thể Sign, refund, sửa IAM hoặc xóa backup.
  Lỗi/overload của một tenant không làm cạn nguồn lực mọi tenant
  ngoài giới hạn đã được chấp thuận.
  Thu hồi credential một khoang không yêu cầu dừng toàn hệ thống.

Điểm thực thi:
  API và consumer kiểm tra action/resource/tenant;
  IAM + DB role + storage policy + KMS key policy;
  network ingress/egress phù hợp; quota và queue isolation;
  control plane có quyền deploy và IAM tách biệt.

Lỗi và phục hồi:
  Policy unknown không được hiểu thành ALLOW.
  Credential bị lộ có thể bị thu hồi theo khoang.
  Backup và audit nằm ngoài quyền xóa của report runtime.
  Job và dữ liệu tạm được đối soát trước khi khôi phục.

Bằng chứng:
  BR-01..BR-20; kiểm tra DB/storage/network/IAM/KMS;
  fault injection và diễn tập cô lập worker.

Rủi ro còn lại:
  Sai cấu hình chung, quyền admin tổ chức, nền tảng chia sẻ,
  attacker có thể dùng quyền hợp lệ của worker trong giới hạn.
  Có owner và kế hoạch rà soát theo thay đổi hệ thống.
~~~

ADR giúp biến “chúng tôi đã tách các service” thành **phát biểu có thể kiểm thử**: một credential cụ thể không thể thực hiện một tập hành động cụ thể, một sự cố có thể được cô lập trong khoảng thời gian và phạm vi đã xác định.

## 18. Sai lầm thường gặp khi giảm blast radius

**“Microservices tự động làm blast radius nhỏ.”** Không đúng nếu mọi service dùng chung credential quản trị, database superuser, bucket public hoặc control plane không được bảo vệ. Ranh giới phải tồn tại ở tầng quyền, mạng và dữ liệu thực tế.

**“Kubernetes namespace là ranh giới an ninh hoàn chỉnh.”** Namespace giúp phân nhóm và phạm vi, nhưng phải kết hợp RBAC, network policy, admission, secret isolation, service account và cơ chế bảo vệ runtime. Container chia sẻ kernel có giới hạn cô lập cần hiểu.

**“Network policy đã chặn lateral movement nên API không cần phân quyền.”** Network và API giải quyết những vấn đề bổ trợ. Một service nằm trong vùng được phép hoặc credential bị chiếm vẫn có thể yêu cầu dữ liệu trái quyền nếu API thiếu kiểm tra.

**“Dùng key riêng cho mỗi tenant là đã phân khoang dữ liệu.”** Nếu cùng một worker có quyền Decrypt mọi key và đọc mọi ciphertext, attacker chiếm worker vẫn có thể truy cập nhiều tenant. Phân khoang key cần đi kèm quyền sử dụng key và dữ liệu.

**“Chỉ cần giảm quyền user; quyền service có thể rộng.”** Khi workload bị chiếm, attacker có thể sử dụng quyền kỹ thuật của workload. Service identity phải được giới hạn ít nhất tương xứng với tác động nghiệp vụ.

**“Có backup là giảm blast radius của ransomware.”** Nếu cùng một credential có thể xóa backup hoặc thay retention, backup cũng nằm trong phạm vi bị chiếm. Cần miền quyền và khả năng phục hồi được kiểm thử.

**“Cô lập mọi thứ càng nhiều càng tốt.”** Ranh giới quá nhiều có thể tạo thêm lỗi cấu hình, phụ thuộc và khó vận hành. Chọn độ cô lập phù hợp rủi ro, xác minh ranh giới bằng test và đánh giá tác động khả dụng.

**“Phân khoang ngăn chắc chắn việc dữ liệu bị lộ.”** Phân khoang chỉ giúp **giảm phạm vi**; dữ liệu trong khoang bị chiếm vẫn có thể bị lộ. Vẫn cần sửa lỗ hổng, giám sát, phát hiện và phản ứng sự cố.

**“Bị chiếm một container là chỉ bị chiếm một container.”** Quyền hostPath, container runtime socket, kernel exploit, metadata token, trust policy hoặc quyền deploy có thể mở rộng tác động. Đánh giá quyền thực tế, không chỉ tên đối tượng triển khai.

**“Một tenant bị quá tải chỉ ảnh hưởng tenant đó.”** Nếu pool/queue/DB dùng chung và không có quota, tải từ một tenant có thể làm hỏng mọi tenant. Blast radius phải bao gồm availability.

## 19. Câu hỏi tự đánh giá

1. Blast radius khác xác suất bị xâm nhập ở điểm nào? Vì sao một dịch vụ khó bị hack vẫn cần compartmentalization?
2. Một report worker bị chiếm có quyền SELECT toàn bộ tenant nhưng chỉ được ghi storage của một tenant. Blast radius dữ liệu còn lớn ở chiều nào?
3. Tại sao việc dùng workload identity riêng không đủ nếu một CI/CD role có thể tự gắn mọi quyền cho các workload?
4. Một payment service ở mạng nội bộ có mTLS nhưng chỉ kiểm tra caller đã xác thực. Còn cần kiểm tra gì để tránh lạm dụng API?
5. So sánh shared-table tenancy, schema-per-tenant và database-per-tenant về khả năng cô lập và chi phí.
6. Vì sao KMS key per tenant không đảm bảo cô lập khi một service có quyền Decrypt mọi key?
7. Điều kiện nào chứng minh một Kubernetes namespace giúp giảm tác động thực chứ không chỉ là nhóm tài nguyên?
8. Một webhook hoặc event từ notification worker có thể trực tiếp kích hoạt refund. Cần thay đổi ACL, consumer policy và quyền workload như thế nào?
9. Nếu một tenant xuất báo cáo quá lớn khiến connection pool DB cạn, có những cách phân khoang availability nào?
10. Vì sao backup và audit cần miền quyền khác runtime của ứng dụng?
11. Một user có quyền đọc report tenant A nhưng đoán được object URL của tenant B. Ranh giới nào phải kiểm tra việc tải?
12. Nếu credential của một workload lộ, bạn sẽ cô lập nó mà không làm gián đoạn toàn bộ hệ thống như thế nào?
13. “Tách deploy permission khỏi IAM management permission” giúp chặn dạng leo thang đặc quyền nào?
14. Khi policy service timeout, đâu là hành vi fail secure mà vẫn hỗ trợ phục hồi?
15. Chọn test nào để chứng minh report worker không thể dùng key ký thanh toán?
16. Trong ví dụ SaaS, cần theo dõi dấu vết nào để biết attacker đã truy cập tenant khác hay chưa?
17. Phân biệt compartmentalization, least privilege và defense in depth; làm sao ba nguyên tắc bổ trợ nhau?
18. Trường hợp nào nên dùng VM hoặc account/project riêng thay vì chỉ dựa vào container và role trong cùng cluster?
19. Nếu hệ thống tách tenant theo DB nhưng dùng chung admin credential, đường lan ngang còn tồn tại như thế nào?
20. Một kiến trúc có nhiều khoang nhưng không có bài kiểm thử quyền hay diễn tập phục hồi có thể được xem là đã kiểm chứng blast radius chưa?

**Kết luận:** **Giảm blast radius khi bị xâm nhập** là thiết kế để một tài khoản, worker hoặc dịch vụ bị mất kiểm soát **không kéo theo quyền trên mọi tài sản còn lại**. Compartmentalization cần ranh giới có hiệu lực về **danh tính, quyền, dữ liệu, mạng, runtime, control plane và tài nguyên dùng chung**, chứ không chỉ tách thư mục hay tên service. Kiểm thử với danh tính đã bị chiếm giả lập, xác minh quyền gián tiếp, kiểm soát sự cố lỗi và diễn tập cô lập/phục hồi sẽ cho thấy liệu một điểm xâm nhập thực sự có thể bị khoanh vùng hay không.
