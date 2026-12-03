# Đánh đổi isolation với độ phức tạp

> **Chương:** Compartmentalization  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Lựa chọn mức cô lập (*isolation*) phù hợp với rủi ro và khả năng vận hành, thay vì mặc định rằng càng chia nhỏ hệ thống thì càng an toàn. Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi an toàn, xác định ranh giới tin cậy và giảm bề mặt tấn công trong quyết định kiến trúc trước khi triển khai.

## 1. Bài toán: cô lập mạnh hơn có luôn tốt hơn?

Một nền tảng SaaS phục vụ nhiều tổ chức có thể lưu tất cả dữ liệu trong một database, vận hành một cụm ứng dụng dùng chung và dùng một worker xử lý yêu cầu của mọi khách hàng. Mô hình này dễ triển khai, tối ưu việc sử dụng tài nguyên, nhưng nếu một bug phân quyền khiến worker đọc dữ liệu của tổ chức khác, phạm vi ảnh hưởng có thể rất rộng.

Nhóm kiến trúc đề xuất tách **một database, một bộ worker và một cụm hạ tầng cho từng tenant**. Phương án này có khả năng giới hạn tác động ở nhiều ranh giới hơn, nhưng cũng tạo thêm tài khoản, secret, pipeline, policy, bản sao lưu, quy trình vá lỗi và điểm có thể cấu hình sai. Khi số tenant tăng, việc duy trì các môi trường riêng có thể trở thành một nguồn rủi ro mới.

Đây là bài toán **đánh đổi isolation với độ phức tạp**. Mục tiêu không phải tối đa số lớp ngăn cách, mà là thiết kế các **compartment** (khoang/phân vùng bảo mật) đủ độc lập để lỗi hoặc xâm nhập một vùng không tự lan sang vùng khác, đồng thời đủ đơn giản để kiểm chứng, vá, giám sát và phục hồi.

Một quyết định isolation có giá trị khi trả lời được:

- **Cần cô lập khỏi ai hoặc điều gì?** Người dùng tenant khác, process bị khai thác, người vận hành, service lỗi hay tải đột biến?
- **Cần bảo vệ tài sản nào?** Dữ liệu, khóa, quyền điều khiển, khả năng cung cấp dịch vụ hoặc tính toàn vẹn của tác vụ?
- **Ranh giới nào thực sự ngăn hành vi?** Role DB, process identity, sandbox, network policy, tài khoản cloud, khóa riêng hay quyền đối với control plane?
- **Rủi ro nào giảm và rủi ro nào tăng?** Blast radius có thể nhỏ hơn, nhưng cấu hình trôi lệch, quyền admin tập trung, phụ thuộc phân tán và chi phí vận hành có thể tăng.
- **Có chứng minh được không?** Cần kiểm thử một compartment bị chiếm quyền, kiểm thử đường đi vòng và đo khả năng vận hành an toàn.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt cô lập dữ liệu, danh tính, tiến trình, mạng, khóa bí mật, quyền quản trị và lỗi vận hành.
2. So sánh các cấp độ isolation cho SaaS đa tenant và hệ thống nhiều workload mà không đánh đồng chúng.
3. Ước lượng blast radius, các phụ thuộc dùng chung và chi phí cấu hình, vận hành, phục hồi.
4. Nhận ra các dạng **cô lập hình thức**: mỗi tenant có database riêng nhưng dùng chung credential admin, mỗi container khác namespace nhưng vẫn có quyền host rộng.
5. Thiết kế phương án tăng isolation từng bước, có ADR, kiểm thử phủ định và tiêu chí vận hành.

## 2. Compartmentalization và isolation thực sự có nghĩa gì?

**Compartmentalization** chia hệ thống thành các vùng có ranh giới rõ để giảm khả năng một lỗi, một bí mật bị lộ hoặc một người dùng có quyền hạn chế có thể tiếp cận tài sản ngoài vùng được phép. **Isolation** là mức độ tách biệt mà các cơ chế cụ thể bảo đảm giữa những vùng đó.

Không nên coi “hai service”, “hai namespace” hoặc “hai database” là tự động tạo ra hai vùng bảo mật độc lập. Cần kiểm tra **quyền hiệu lực** và **đường kết nối** giữa chúng.

| Kiểu cô lập | Câu hỏi phải hỏi | Ví dụ cơ chế | Điều nó không tự bảo đảm |
|---|---|---|---|
| **Dữ liệu** | Dữ liệu nào được đọc/ghi từ mỗi chủ thể? | Điều kiện tenant, role DB, RLS, schema hoặc DB riêng | Không ngăn ứng dụng có credential rộng đọc sai khi bị chiếm quyền |
| **Danh tính và quyền** | Process/service/tenant có cùng credential không? | Workload identity, account riêng, IAM scope, token audience | Không ngăn truy cập nếu một role có quyền trên mọi vùng |
| **Process và compute** | Lỗi thực thi mã ở một process ảnh hưởng process khác thế nào? | OS user riêng, sandbox, container, VM, host riêng | Container không phải ranh giới bảo mật tuyệt đối; còn chia sẻ kernel/runtime |
| **Mạng** | Workload nào có thể kết nối cổng/dịch vụ nào? | Network policy, firewall, segment, egress allowlist | Không phân quyền theo hàng trong DB hoặc theo người dùng cuối |
| **Secret và khóa** | Ai có thể đọc hoặc sử dụng khóa của vùng khác? | Secret store, KMS key policy, khóa riêng theo phạm vi | Không có tác dụng khi một service vẫn có quyền giải mã khóa của mọi vùng |
| **Control plane** | Ai có thể sửa cấu hình và vượt qua cách cô lập khác? | Tách role quản trị, account/project, SoD, JIT | Không tự bảo vệ nếu một global admin có thể sửa mọi policy |
| **Tài nguyên và lỗi** | Một tenant có thể dùng hết CPU, queue, quota hoặc gây lỗi cho tenant khác? | Pool/queue riêng, quota, rate limit, bulkhead, cell | Không nhất thiết bảo vệ tính bí mật của dữ liệu |
| **Vận hành và sao lưu** | Backup, log, analytics, deploy, restore có vượt ranh giới không? | Kho riêng, giới hạn export, quyền restore, môi trường triển khai phân vùng | Không đảm bảo nếu bản sao vẫn gom mọi dữ liệu vào một nơi quyền rộng |

Như vậy, isolation là một **tập bảo đảm được kiểm chứng theo mối đe dọa**, chứ không phải tên một công nghệ. Cần mô tả rõ “cô lập cái gì, khỏi ai, trong trường hợp nào” trước khi chọn container, VM, database riêng hay tài khoản cloud riêng.

### 2.1. Phân biệt các mục tiêu cô lập

- **Confidentiality:** Nếu process tenant A bị chiếm, nó có đọc được dữ liệu tenant B không?
- **Integrity:** Tenant A hoặc worker A có sửa job, khóa hoặc dữ liệu của B không?
- **Availability:** Tải cực lớn hay lỗi của A có làm B mất dịch vụ không?
- **Control-plane integrity:** Một người hoặc service có thay policy để bỏ mọi ranh giới không?
- **Recoverability:** Có thể cô lập và phục hồi A mà không phải khôi phục hoặc dừng toàn bộ B không?

Một thiết kế có thể đạt cô lập availability tốt nhưng confidentiality yếu. Ví dụ hai worker pool riêng với quota riêng vẫn dùng cùng DB account đọc toàn bộ tenant. Ngược lại, DB per-tenant có thể giữ dữ liệu tách biệt nhưng tất cả tenant vẫn phụ thuộc một API gateway hoặc một identity provider, nên có **điểm lỗi chung** về khả dụng.

## 3. Bắt đầu bằng threat model và ranh giới tin cậy

Đừng lựa chọn isolation chỉ dựa vào sơ đồ triển khai. Hãy chọn ít nhất ba tình huống đe dọa đại diện:

1. **Người dùng tenant A tìm cách đọc/sửa tài nguyên tenant B.** Đây là bài toán phân quyền theo đối tượng, tenant và trạng thái; network isolation không tự giải quyết.
2. **Kẻ tấn công chiếm được quyền thực thi mã trong một API/worker.** Giả định họ có quyền của process, truy cập được secret mà process đọc được và có thể thực hiện lời gọi với credential hiện có. Ranh giới process/DB/IAM/storage phải giới hạn blast radius.
3. **Một quyền quản trị hoặc hệ thống triển khai bị lạm dụng.** Một pipeline hoặc administrator có thể đổi policy, thay artifact, cấp credential hoặc gộp bản sao dữ liệu; cần xem control plane và cơ chế phê duyệt.

Có thể thêm tình huống **noisy neighbor**, phụ thuộc hạ tầng lỗi, backup/restore nhầm tenant và lỗi cấu hình sau triển khai.

```mermaid
flowchart LR
    UA["Người dùng tenant A"] --> A["API / Worker A"]
    UB["Người dùng tenant B"] --> B["API / Worker B"]
    A --> DA[("Dữ liệu A")]
    B --> DB[("Dữ liệu B")]
    A -. "Thử đi ngang: credential / mạng / quyền" .-> DB
    B -. "Thử đi ngang: credential / mạng / quyền" .-> DA
    CP["Control plane / CI-CD / IAM"] --> A
    CP --> B
    CP --> DA
    CP --> DB
```

Mũi tên nét đứt biểu thị những **đường cần chứng minh bị giới hạn**, không phải khẳng định chúng luôn tồn tại. Các mũi tên từ control plane nhắc rằng một vùng cô lập có thể bị phá từ **trên xuống** ngay cả khi hai workload không giao tiếp trực tiếp.

### 3.1. Lập ma trận quyền theo mối đe dọa

| Chủ thể/khả năng giả định | Tài sản bên trong vùng | Tài sản ngoài vùng | Mức cho phép kỳ vọng |
|---|---|---|---|
| Người dùng A hợp lệ | Tài nguyên A được cấp quyền | Dữ liệu B | Chỉ hành động được phép trên A; từ chối với B |
| API process A bị chiếm quyền | Tập dữ liệu và tài nguyên mà process cần dùng | DB, key, storage và admin API của B | Không có đặc quyền quản trị hoặc credential xuyên vùng; những quyền rộng còn lại phải được ghi nhận là rủi ro |
| Worker A đang xử lý job | Đối tượng/queue kết quả A | Job và kết quả B | Chỉ thao tác theo job đã được xác minh và phạm vi quyền của worker |
| Tenant A gây tải bất thường | Hạn mức/quota A | CPU, queue và tính sẵn sàng của B | Không tiêu thụ vượt giới hạn bảo vệ B theo thiết kế |
| Operator thông thường | Hệ thống trong phạm vi vận hành | Policy và secret của vùng khác | Quyền theo nhiệm vụ, thời hạn và phê duyệt phù hợp |
| Global administrator | Khả năng quản trị có ảnh hưởng rộng | Nhiều hoặc mọi vùng | Là đặc quyền rủi ro cao; phải có kiểm soát, audit và giới hạn thực tế nếu có thể |

Điều cần hỏi là **“Nếu bị chiếm quyền ở đúng vị trí này, đối thủ lấy được khả năng nào ngay lập tức?”**. Đừng trừ đi những quyền thực tế chỉ vì quy trình yêu cầu người vận hành “không được dùng” hoặc vì service “vốn chỉ dành cho nội bộ”.

## 4. Các cấp độ isolation và chi phí đi kèm

Một sản phẩm SaaS có thể chọn nhiều mức phân tách cho dữ liệu và compute. Những mô hình dưới đây là **các kiểu kiến trúc**, không phải thứ hạng bảo mật tuyệt đối:

| Phương án | Lợi ích tiềm năng | Phức tạp/chi phí phát sinh | Đường rủi ro cần kiểm tra |
|---|---|---|---|
| **Chung DB, chung schema, có `tenant_id`** | Đơn giản vận hành, sử dụng tài nguyên hiệu quả, ít migration riêng | Dễ nhầm điều kiện tenant; kiểm tra quyền phải bao phủ mọi truy vấn | Truy vấn quên lọc, SQL injection, tài khoản DB có quyền đọc mọi hàng |
| **Chung DB, dùng RLS/quyền theo hàng** | Đưa một số bất biến xuống DB; giảm lỗi bỏ điều kiện ở handler | Quản trị policy, context kết nối, role, view/function, kiểm thử pool | Role owner/`BYPASSRLS`, session context bị đặt sai hoặc bị giả mạo |
| **Schema riêng mỗi tenant** | Dễ chia namespace đối tượng, migration và sao lưu theo một số phạm vi | Nhiều schema, version drift, quyền `search_path` và tooling phức tạp | Một DB account vẫn có thể truy cập mọi schema; compute vẫn dùng chung |
| **Database riêng mỗi tenant** | Tăng khả năng phân quyền/backup/restore theo tenant; giảm tác động của lỗi dữ liệu tại một DB | Nhiều DB/connection, credential, migration, quota, giám sát, phục hồi | Shared admin/account, service nắm mọi credential, phụ thuộc DB server |
| **Cell/shard theo nhóm tenant** | Giới hạn một sự cố compute/data ở nhóm tenant; cho phép mở rộng theo cell | Routing tenant, cân bằng tải, quan sát nhiều cell, di chuyển tenant | Router/identity/control plane chung, sao chép sai cell, lệch version |
| **Workload/VM/account riêng tenant hoặc khách hàng** | Có thể tăng cô lập process, quyền, mạng và control plane nếu cấu hình đúng | Chi phí tài nguyên, triển khai/vá/backup nhân lên, phát hiện drift khó hơn | Global admin, pipeline chung, secret chung, hypervisor hoặc hạ tầng phụ thuộc |

**Không đánh đồng mức phân tách dữ liệu với mức phân tách compute.** Database riêng có thể được phục vụ bởi một API process chung chứa credential truy cập mọi database. Một VM riêng tenant cũng có thể dùng một object bucket hoặc KMS role quyền rộng. Trong cả hai trường hợp, tên gọi “isolated tenant” không phản ánh đầy đủ blast radius khi process chung bị chiếm.

### 4.1. Container, VM và Kubernetes namespace

- **Container** tạo những mức tách biệt dựa trên namespace, cgroup và các cơ chế OS khác, nhưng các container trên cùng host thường **chia sẻ kernel**; mức cô lập phụ thuộc cấu hình quyền, runtime, filesystem mount và các chính sách bổ sung.
- **VM** có ranh giới hypervisor và hệ điều hành khách riêng, có thể giảm một số đường ảnh hưởng qua kernel dùng chung so với container trên cùng host, nhưng không miễn nhiễm lỗi hypervisor, cấu hình hoặc control plane.
- **Kubernetes namespace** hữu ích để tổ chức tài nguyên, RBAC, quota và network policy theo khả năng triển khai; **một namespace đơn lẻ không là ranh giới bảo mật mạnh hoàn chỉnh** giữa những tenant không tin nhau. Cần xét pod security, node, service account, secret, quyền cluster và đường truy cập mạng.
- **Dedicated host/account** có thể phù hợp với yêu cầu cô lập cao, nhưng phải tính tới quyền quản trị tập trung, vòng đời image và khả năng cập nhật đồng đều.

Khi chọn cơ chế, mô tả chính xác điều mà lớp đó bảo vệ được trong môi trường của bạn; đừng chuyển từ “có container” sang kết luận “đã an toàn trước mọi hành vi xuyên tenant”.

## 5. Blast radius: cô lập giảm được thiệt hại nào?

**Blast radius** là phạm vi tài sản, người dùng, dữ liệu hoặc dịch vụ có thể bị ảnh hưởng bởi một sự cố. Một thiết kế isolation có giá trị nếu nó **giảm phạm vi tác động theo tình huống đe dọa cần xét**, không chỉ thay đổi sơ đồ.

Ví dụ cùng một lỗi thực thi mã trong worker:

| Ranh giới hiện có | Kẻ tấn công có thể làm gì với quyền của worker? | Điều vẫn phải xác minh |
|---|---|---|
| Worker chung, DB superuser | Có thể ảnh hưởng dữ liệu nhiều tenant và cấu trúc DB | Cô lập ở API không giúp nếu worker bypass API |
| Worker chung, role DB ít quyền nhưng đọc mọi tenant | Khó đổi schema hơn, nhưng có thể đọc nhiều tenant | Quyền `SELECT` có quá rộng theo phạm vi hàng không? |
| Worker theo cell, role chỉ đọc dữ liệu của cell | Phạm vi dữ liệu có thể giảm về cell | Secret/kho/mạng có cho đọc cell khác hoặc sửa IAM không? |
| Worker theo tenant, identity và secret riêng | Có thể giảm phạm vi xuống một tenant | Global control plane, quyền storage/KMS và bản sao có vẫn chung không? |

Mục tiêu là hạn chế **đường tiếp cận thực tế** khi một vùng bị chiếm. Nếu một khóa KMS hoặc account sao lưu có thể giải mã dữ liệu của mọi tenant, toàn hệ thống vẫn có rủi ro tập trung ở đường đó, dù runtime được tách nhỏ.

### 5.1. Cần tìm điểm thất bại chung

Ngay cả khi hai cell không chia sẻ DB, chúng có thể vẫn chia sẻ:

- Identity provider hoặc cơ chế phát hành token.
- Pipeline CI/CD, image registry, kho secret và khóa ký.
- DNS, gateway, global router hoặc control plane cloud.
- Hệ thống ghi log, queue, backup, quản trị và vận hành.
- Một thư viện phân quyền hoặc một cấu hình policy được dùng như nhau.

Các **common-mode failures** này có thể tạo ảnh hưởng đồng thời lên nhiều vùng. Không nhất thiết phải tách hoàn toàn mọi phụ thuộc, vì việc nhân bản có thể rất tốn kém; nhưng phải **công khai các phụ thuộc còn chung trong quyết định kiến trúc**, có kế hoạch kiểm soát và phục hồi tương ứng.

```mermaid
flowchart TD
    CP["Shared control plane / IAM / deploy"]
    ROUTER["Tenant router đã xác minh"]
    ROUTER --> CA["Cell A: workload + DB + queue"]
    ROUTER --> CB["Cell B: workload + DB + queue"]
    ROUTER --> CC["Cell C: workload + DB + queue"]
    CP --> CA
    CP --> CB
    CP --> CC
    CA -. "Không có quyền trực tiếp" .-> CB
    CB -. "Không có quyền trực tiếp" .-> CC
    SH["Shared identity / monitoring / backup"] -. "Phụ thuộc dùng chung cần review" .-> CA
    SH -. "Phụ thuộc dùng chung cần review" .-> CB
    SH -. "Phụ thuộc dùng chung cần review" .-> CC
```

Cell giúp hạn chế một số lỗi và quyền runtime, nhưng sơ đồ cũng làm rõ nơi xảy ra rủi ro ảnh hưởng diện rộng: router, IAM, deploy và hệ thống phụ trợ.

## 6. Cái giá của isolation: không chỉ là tiền hạ tầng

Chia nhỏ hệ thống thường làm tăng **số đối tượng cần quản trị** và **số giao thức giữa các vùng**. Nếu quá trình vận hành không theo kịp, một hệ thống “cô lập mạnh” về lý thuyết có thể kém an toàn trong thực tế.

| Chiều phức tạp | Nếu tăng số compartment | Rủi ro bảo mật/vận hành phát sinh |
|---|---|---|
| **Danh tính và secret** | Thêm account, token, vai trò, key và quy trình xoay vòng | Credential cũ không thu hồi, quyền sai phạm vi, service giữ credential nhiều vùng |
| **Policy** | Nhiều IAM/RLS/network policy độc lập | Drift, xung đột, template áp sai, quên chính sách ở vùng mới |
| **Triển khai và nâng cấp** | Nhiều phiên bản, đường deploy, quy trình rollback | Một cell chưa vá, migration không đồng bộ, artifact khác review |
| **Giám sát và điều tra** | Log/metric/trace phân tán | Khó phát hiện sự cố diện rộng, thiếu tương quan, quyền audit rộng |
| **Khả dụng** | Nhiều connection, endpoint và nguồn phụ thuộc | Lỗi routing, circuit breaker, retry storm, trạng thái không nhất quán |
| **Dữ liệu và vận hành** | Nhiều database, index, backup, migration | Chi phí kiểm thử, xóa/khôi phục sai tenant, schema version drift |
| **Tổ chức** | Thêm chủ sở hữu và quy trình ngoại lệ | Không rõ người chịu trách nhiệm, bypass để sửa lỗi gấp |
| **Hiệu năng** | Qua network/service boundary hoặc cấp token nhiều lần | Latency, chi phí serialize, tăng lỗi do timeout |

**Phức tạp không chỉ là số module hoặc số dòng mã.** Một service đơn khối với hàng trăm role cấp quyền mơ hồ có thể khó kiểm chứng hơn một hệ thống nhỏ gồm vài service có ranh giới rõ. Nhưng việc tách một chức năng thuần nội bộ thành nhiều microservice **chỉ để “an toàn hơn”** có thể tạo thêm điểm giao tiếp và bí mật mà không thay đổi mối đe dọa chính.

### 6.1. Công thức tư duy định tính

Có thể dùng một mô hình đánh giá, không coi là công thức xác suất chính xác:

```text
Giá trị isolation
  = Phạm vi hậu quả được giảm theo threat model
  - Rủi ro tăng do cấu hình, vận hành, phụ thuộc và ngoại lệ
  - Chi phí hiệu năng, tài nguyên và phục hồi ngoài mức chấp nhận
```

Khi so sánh, cần mô tả từng hạng mục bằng **bằng chứng hoặc giả định có thể kiểm tra**. Không cộng các điểm cảm tính rồi tuyên bố “phương án B an toàn hơn 37%” nếu chưa có cơ sở định lượng.

## 7. Tình huống xuyên suốt: kiến trúc SaaS đa tenant

Giả sử một nền tảng xử lý hồ sơ tài chính có hai nhóm khách hàng:

- **Nhóm phổ thông:** Lưu lượng vừa phải, dữ liệu có yêu cầu bảo vệ thông thường của sản phẩm.
- **Nhóm nhạy cảm:** Có khối lượng xử lý cao, dữ liệu rủi ro cao hơn hoặc yêu cầu cô lập được thỏa thuận cụ thể.

Mô hình ban đầu dùng chung API, queue, worker, DB và object storage. Nhóm bảo mật phát hiện worker có quyền đọc dữ liệu mọi tenant; một lỗi ở worker có thể ảnh hưởng nhiều khách hàng.

### 7.1. Ba phương án để so sánh

**Phương án A — Shared stack được kiểm soát tốt**

Ứng dụng và database dùng chung nhưng có phân quyền theo tài nguyên, policy theo tenant ở DB nơi phù hợp, credential workload ít quyền, quotas và kiểm tra quyền khi truy cập. Lợi ích là giảm overhead vận hành. Rủi ro còn lại là nhiều tenant vẫn chia sẻ process hoặc account có thể tiếp cận tập dữ liệu rộng nếu hệ thống thiết kế không đủ chặt.

**Phương án B — Cell-based isolation**

Chia tenant thành nhiều cell, mỗi cell có worker pool, queue, dữ liệu và credential riêng theo phạm vi. API/tenant router xác định cell dựa trên nguồn gốc được xác minh; quyền ở từng cell không mở sang cell khác. Cách này có thể giảm blast radius từ toàn hệ thống xuống một nhóm tenant, nhưng cần quản lý routing, deployment nhiều cell và các phụ thuộc dùng chung.

**Phương án C — Dedicated environment cho tenant đặc biệt**

Tenant nhạy cảm có workload, database, account/quyền và các kiểm soát riêng theo yêu cầu. Có thể mạnh hơn ở những ranh giới nhất định, nhưng vận hành tăng đáng kể: vá lỗi, backup, kiểm soát quyền, giám sát, incident response và thay đổi sản phẩm cho mỗi môi trường.

| Tiêu chí | A: Shared stack | B: Cell-based | C: Dedicated |
|---|---|---|---|
| **Phạm vi compute bị chiếm** | Có thể ảnh hưởng nhiều tenant trong shared workload | Thường giới hạn trong cell nếu credential/mạng đúng | Có thể gần một tenant nếu các ranh giới thật sự độc lập |
| **Phân tách dữ liệu** | Phụ thuộc logic/DB policy và quyền truy cập | DB/role/namespace theo cell | DB/quyền theo tenant, tùy yêu cầu |
| **Noisy neighbor** | Cần quotas để tránh ảnh hưởng rộng | Cô lập tải theo cell, vẫn cần quotas nội bộ | Giảm chia sẻ compute trực tiếp, vẫn có phụ thuộc nền tảng |
| **Migration và nâng cấp** | Thường một luồng triển khai | Cần kiểm soát version nhiều cell | Nhiều môi trường, có thể có lịch nâng cấp riêng |
| **Số secret/policy** | Ít hơn, nhưng có nguy cơ quyền dùng chung | Tăng theo số cell | Tăng theo số tenant |
| **Chi phí hạ tầng** | Tận dụng tài nguyên hiệu quả hơn | Chi phí phân vùng và dự phòng | Có thể tốn hơn do phân bổ riêng và tài nguyên nhàn rỗi |
| **Rủi ro control plane chung** | Cao nếu quyền tập trung | Vẫn tồn tại nếu IAM/router/deploy chung | Chỉ giảm nếu control plane và quyền quản trị cũng được phân tách phù hợp |
| **Độ phức tạp vận hành** | Thấp hơn nhưng yêu cầu kiểm soát logic chặt | Trung bình đến cao, phụ thuộc số cell | Cao nếu số tenant lớn và thiếu tự động hóa |

Các đánh giá “cao/thấp” trên **mang tính tương đối** và phụ thuộc kiến trúc cụ thể. Không dùng bảng này để chứng nhận mức an toàn; cần thử bằng credential và các đường truy cập thực tế.

### 7.2. Lựa chọn thực tế có thể là mô hình kết hợp

Không bắt buộc chọn một phương án cho mọi tenant. Một kiến trúc có thể dùng shared stack có kiểm soát cho nhu cầu thông thường, cell cho những tập khách hàng có rủi ro hoặc lưu lượng tương tự, và dedicated environment khi có yêu cầu chính đáng.

Điều kiện tiên quyết là chính sách phân nhóm, migration và routing phải **rõ, kiểm chứng được và không tạo bypass**. Ví dụ tenant được nâng cấp sang dedicated nhưng bản sao dữ liệu cũ vẫn truy cập được trong một analytics bucket chia sẻ thì việc chuyển môi trường chưa đạt mục tiêu bảo vệ dữ liệu.

## 8. Ranh giới dữ liệu: RLS, schema riêng và database riêng

Phân tách dữ liệu là nơi thường có nhiều kỳ vọng quá mức. Cần kiểm tra **cơ chế quyền và nguồn ngữ cảnh tenant**, không chỉ tên database.

### 8.1. Một database chung có Row-Level Security

Ví dụ minh họa **PostgreSQL**, giả định cột `tenant_id` là chuỗi và dữ liệu ngữ cảnh được ứng dụng xác thực trước khi sử dụng:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_boundary
ON documents
FOR ALL
TO app_runtime
USING (tenant_id = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

Đây chỉ là **mẫu minh họa ý tưởng chính sách**, không phải bản cấu hình sản xuất hoàn chỉnh:

- `app_runtime` phải là role thích hợp, không có quyền bypass RLS, không dùng owner/superuser để xử lý request; role và grant hiệu lực cần được kiểm tra đầy đủ.
- Giá trị `app.tenant_id` trong ví dụ có thể được **chính kết nối DB đặt**. Nếu process bị chiếm quyền và có thể tự đặt sang tenant khác, policy trên không bảo vệ khỏi trường hợp đó. Nó chủ yếu hữu ích để giảm những lỗi truy vấn thông thường trong một mô hình tin cậy phù hợp.
- Với connection pool, context theo request phải được đặt, sử dụng và làm sạch đúng phạm vi phiên/transaction; tránh **rò ngữ cảnh tenant** sang request sau. Cách dùng `SET LOCAL` trong transaction phải phù hợp loại pool và cơ chế thực thi.
- Cần xem quyền trên view, function, sequence, export, replica và role có `BYPASSRLS`. RLS bảo vệ bảng được cấu hình, không tự bảo vệ mọi bản sao dữ liệu.
- Chính sách `USING/WITH CHECK` phải khớp các thao tác và chính sách nghiệp vụ; nhiều role hoặc policy có thể kết hợp tạo quyền rộng hơn mong đợi.

RLS là một lớp bảo vệ hữu ích **khi mô hình đe dọa và các đặc quyền thực tế phù hợp**, không phải bằng chứng tự động rằng mọi tenant đã được tách vật lý.

### 8.2. Database riêng cũng có thể không đủ

Giả sử `tenant-A-db` và `tenant-B-db` là hai DB độc lập. Nếu cùng một API process nắm:

```text
DB_A_PASSWORD
DB_B_PASSWORD
DB_C_PASSWORD
... tất cả tenant ...
```

thì lỗi thực thi mã trong API có thể cho phép lấy credential và truy cập nhiều DB. **DB riêng đã tăng khả năng tách vận hành**, nhưng chưa cô lập được dữ liệu khỏi **process chung bị chiếm quyền**.

Để giảm phạm vi thật, cần:

- Phân tách workload hoặc cơ chế truy cập credential theo cell/tenant, không để một process không cần thiết đọc toàn bộ secret.
- Giới hạn network reachability và quyền DB theo vùng.
- Tách account quản trị và backup; tránh một tài khoản runtime sở hữu mọi DB.
- Xác minh đường restore, analytics, replication và migration không gom lại dữ liệu bằng một quyền không kiểm soát.
- Bảo vệ tenant router khỏi giả mạo và nhầm ánh xạ; việc chọn DB phải dựa trên tenant đã được xác minh, không dựa vào header tự khai.

### 8.3. Tách khóa riêng theo tenant có ý nghĩa gì?

Khóa riêng từng tenant có thể giúp thu hẹp phạm vi tác động khi một khóa bị lộ, kiểm soát vòng đời và một số yêu cầu thu hồi. Tuy nhiên, nếu một service có quyền **gọi KMS giải mã bằng mọi khóa**, xâm nhập service vẫn có thể dẫn đến đọc nhiều tenant. Cần xem **quyền sử dụng khóa, quyền sửa key policy, nơi cấp credential và dữ liệu bản rõ được xử lý**.

Mã hóa tăng khả năng bảo vệ dữ liệu; nó không tự giải quyết lỗi ủy quyền, tenant routing hoặc credential quyền rộng.

## 9. Ranh giới compute, mạng, secret và các đường đi vòng

Một cell có thể có DB riêng nhưng workload vẫn liên lạc được với mọi cell khác. Một worker xử lý tệp không đáng tin có thể cần mức sandbox mạnh hơn API chỉ nhận dữ liệu đã xác thực. Vì vậy chọn isolation theo **khả năng được cấp và dữ liệu đầu vào**.

| Ranh giới | Quyết định nên có | Đường đi vòng cần kiểm tra |
|---|---|---|
| **Process/container** | Chạy không phải root khi có thể, bỏ capability không cần, hạn chế filesystem và secret | `privileged`, host mount, container runtime socket, credential host |
| **Network** | Chỉ cho egress/ingress tới dependency cần thiết; tách cell theo nguồn/đích | Default allow, DNS/egress proxy chung, cổng quản trị, API nội bộ |
| **Workload identity** | Một role theo nhiệm vụ/cell, scope và thời hạn phù hợp | Account dùng chung, token chuyển tiếp rộng, quyền tạo role mới |
| **Secret store** | Process chỉ đọc secret của công việc mình | Secret mount toàn cụm, credential quản trị ở image, log có token |
| **DB/storage** | Role/table/object policy tương ứng, kho riêng tư theo mặc định | DB owner chung, bucket policy rộng, URL tải không giới hạn |
| **Admin/control plane** | Giới hạn ai sửa IAM, route, policy, key và cấu hình isolation | Global admin không audit, CI/CD deploy sai vùng, break-glass không hạn |
| **Observability và backup** | Trường dữ liệu tối thiểu, quyền truy cập phân tầng, retention | Log chứa dữ liệu nhạy cảm mọi tenant; backup có thể tải bằng account thường |

**Không coi network isolation là quyền nghiệp vụ.** Một network policy có thể ngăn kết nối từ cell A tới DB B, nhưng không bảo đảm người dùng A không đọc dữ liệu B nếu cùng API hoặc cùng DB account đã có kết nối hợp lệ. Ngược lại, PEP theo đối tượng bảo vệ logic truy cập nhưng không ngăn process bị chiếm quyền kết nối đến các dịch vụ nội bộ khác.

### 9.1. Isolation phải bao gồm quyền sửa cơ chế isolation

Nếu worker A không được đọc DB B nhưng có quyền thay firewall/IAM hoặc cấp cho mình credential B, ranh giới thực tế không bền vững. Để review:

```text
1. Ai thực hiện hành động bình thường?
2. Ai có thể cấp thêm quyền cho người đó?
3. Ai có thể đổi routing, network policy hoặc storage ACL?
4. Ai có thể đọc secret, khóa hoặc backup của vùng khác?
5. Ai có thể tắt audit hoặc thay pipeline kiểm tra policy?
```

Đây là lý do **separation of duties**, quyền quản trị có thời hạn và audit độc lập giúp giữ isolation có ý nghĩa khi vận hành.

## 10. Compartment cho khả dụng: bulkhead, quota và lỗi dây chuyền

Isolation không chỉ bảo vệ dữ liệu. Một tenant có thể gửi hàng triệu job, dùng hết CPU/connection hoặc gây retry storm khiến tenant khác không được phục vụ.

### 10.1. Shared queue và bulkhead

Nếu mọi tenant dùng cùng queue và worker pool không có quota, một tenant có thể chiếm toàn bộ slot. Có thể thiết kế:

- Quota và rate limit theo tenant hoặc lớp dịch vụ.
- Worker pool/queue riêng cho nhóm rủi ro hoặc yêu cầu SLA khác nhau.
- Timeout và retry có giới hạn, backoff phù hợp, không retry vô hạn.
- Circuit breaker hoặc bulkhead để sự cố dependency ở một vùng không lan thành cạn tài nguyên chung.
- Ưu tiên và giới hạn job theo loại tác vụ, kích thước hoặc nguồn dữ liệu.

Tách toàn bộ queue/worker cho mỗi tenant là một lựa chọn, **không phải mặc định**. Một số hệ thống đạt cô lập tải đủ tốt bằng quota và lập lịch công bằng trên tài nguyên chung, tránh chi phí vận hành rất lớn.

### 10.2. Phân tách càng nhiều có thể tạo thêm lỗi phối hợp

Nếu một tác vụ phải đi qua nhiều compartment, có thể phát sinh:

- Độ trễ mạng, timeout, mất kết nối một phần.
- Trạng thái dữ liệu không nhất quán giữa các vùng.
- Retry gây trùng tác dụng, xung đột idempotency.
- Khó xác định nguồn lỗi và thời điểm rollback.
- Cơ chế fallback mở quyền quá rộng để “chữa cháy”.

Thiết kế phải chọn **ranh giới cần thiết** và định nghĩa hợp đồng ở mỗi ranh giới: dữ liệu nào được đi qua, danh tính nào gọi, điều kiện cho phép, timeout, retry, tính toàn vẹn và xử lý khi không xác định.

## 11. Phức tạp khi vận hành có thể xóa đi lợi ích bảo mật

Một thiết kế hàng trăm môi trường riêng không tự an toàn nếu nhóm không thể vá đồng đều, thu hồi secret nhanh hoặc phát hiện cấu hình drift.

### 11.1. Ví dụ drift theo thời gian

Ban đầu 20 cell dùng cùng một mẫu an toàn. Sau vài tháng:

1. Cell 3 cần hỗ trợ trường hợp đặc biệt và được thêm một role đọc dữ liệu rộng.
2. Cell 9 bỏ network policy trong lúc xử lý sự cố nhưng không khôi phục.
3. Cell 14 chậm nâng cấp runtime vì migration độc lập.
4. Một pipeline có credential global để “triển khai nhanh” cho mọi cell.
5. Dashboard chung ghi cả dữ liệu cá nhân từ những cell không được phép.

Từng cell nhìn có vẻ độc lập, nhưng **khả năng kiểm chứng đồng đều đã giảm**. Các khác biệt vận hành tạo cơ hội bypass, một số đường còn có phạm vi ảnh hưởng lớn hơn thiết kế cũ.

### 11.2. Kiểm soát cần đi theo isolation

| Hoạt động | Bằng chứng tối thiểu cần có |
|---|---|
| **Provisioning** | Mỗi cell/tenant mới được tạo từ template có kiểm tra policy và owner rõ |
| **Cấp quyền** | Credential/role theo phạm vi, hạn dùng, kiểm kê quyền hiệu lực |
| **Deploy** | Artifact digest, phiên bản, kiểm tra thay đổi, trạng thái rollout theo vùng |
| **Vá lỗi** | Inventory version, vùng chưa cập nhật, ưu tiên theo rủi ro và kế hoạch xử lý |
| **Quan sát** | Telemetry đủ đối soát, không thu gom bí mật/dữ liệu tenant quá mức |
| **Khôi phục** | Diễn tập restore/rollback một vùng mà không làm lộ hoặc ghi đè vùng khác |
| **Thu hồi** | Cơ chế tắt credential, cô lập cell bị xâm nhập và kiểm tra phiên đang tồn tại |
| **Drift detection** | So sánh cấu hình thực tế với chính sách mong muốn; cảnh báo thay đổi nhạy cảm |

Không thể gọi một phương án là “rủi ro thấp” nếu chưa xác định ai vận hành và bằng chứng nào chứng minh những kiểm soát ấy còn đúng sau nhiều lần triển khai.

## 12. Quyết định theo rủi ro: không tối đa isolation bằng mọi giá

Một quy trình đánh giá có thể thực hiện theo thứ tự:

1. **Xác định tài sản và mức hậu quả:** Dữ liệu nào nhạy cảm? Mất khả dụng của bao nhiêu tenant là sự cố nghiêm trọng?
2. **Xác định actor và điểm chiếm quyền giả định:** Người dùng khác tenant, worker bị RCE, credential DB bị lộ, administrator, dependency bị lỗi.
3. **Liệt kê quyền và đường truy cập hiệu lực:** DB, storage, KMS, network, queue, control plane, backup, log và những bản sao dữ liệu.
4. **Chọn ranh giới nhỏ nhất giải quyết đúng đe dọa:** Điều kiện quyền theo đối tượng, RLS, role theo cell, sandbox hoặc hạ tầng riêng.
5. **Tính chi phí của ranh giới mới:** Bí mật, policy, deployment, backup, observability, latency, upgrade, recovery và người chịu trách nhiệm.
6. **Tìm shared dependencies:** Router, IdP, global admin, pipeline và những cơ chế có thể phá nhiều compartment.
7. **Định nghĩa kiểm chứng và điều kiện chấp nhận:** Kiểm thử bất biến, giới hạn blast radius, khả năng thu hồi và độ sẵn sàng.
8. **Quyết định và lên kế hoạch thay đổi từng bước:** Có rollback an toàn, tránh tạo bypass trong giai đoạn chuyển tiếp.

### 12.1. Một rubric đánh giá định tính

| Câu hỏi | Mức rủi ro cao khi... | Bằng chứng mong muốn |
|---|---|---|
| Nếu worker A bị chiếm, dữ liệu B có bị đọc không? | Có cùng credential/đường DB hoặc key chung | Thử bằng danh tính A đọc B thất bại |
| Nếu tenant A quá tải, B còn hoạt động không? | Không có quota/bulkhead hoặc cell chung quá rộng | Load test có giới hạn, theo dõi latency/SLO của B |
| Nếu cấu hình một cell sai, có lan toàn hệ thống không? | Global role/pipeline cho sửa mọi cell | Policy review, thử quyền control plane |
| Nếu cần vá khẩn cấp, bao lâu áp dụng đủ vùng? | Không có inventory/version và rollout kiểm soát | Báo cáo độ phủ bản vá, thử rollback từng cell |
| Nếu một DB hỏng, restore có ảnh hưởng tenant khác không? | Backup/restore trộn tài nguyên | Diễn tập phục hồi với dữ liệu thử theo vùng |
| Nếu policy/IdP lỗi, điều gì xảy ra? | Chuyển sang allow-all hoặc account admin chung | Test timeout/ERROR cho thao tác nhạy cảm |

**Không cần chấm điểm máy móc.** Có thể có một rủi ro rất nghiêm trọng buộc phải cô lập mạnh hơn, dù chi phí cao; cũng có thể một cơ chế đơn giản đã đủ cho mối đe dọa hiện hữu và dễ vận hành an toàn hơn.

## 13. Đo đánh đổi mà không tạo cảm giác chính xác giả

Để review, có thể theo dõi những thước đo:

| Nhóm | Chỉ số quan sát | Giới hạn diễn giải |
|---|---|---|
| **Blast radius** | Số tenant/tập dữ liệu/tài nguyên có thể bị ảnh hưởng bởi credential hoặc process bị chiếm trong thử nghiệm | Kịch bản thử không đại diện mọi kiểu tấn công |
| **Quyền hiệu lực** | Số vùng, schema, bucket, key và thao tác mà role có thể truy cập | Một quyền quản trị có thể nguy hiểm hơn nhiều quyền đọc hẹp |
| **Cấu hình** | Số policy exception, cell lệch chuẩn, credential cũ và drift | Ít policy chưa chắc đủ bảo vệ |
| **Vận hành** | Thời gian vá tất cả vùng, thời gian thu hồi credential, phục hồi một cell | Phụ thuộc năng lực tự động hóa và mục tiêu dịch vụ |
| **Khả dụng** | Ảnh hưởng SLO của B khi A quá tải hoặc lỗi | Tách vùng không loại được phụ thuộc hạ tầng chung |
| **Hiệu năng** | Latency p95/p99, thời gian xử lý job, số lời gọi liên vùng | Kết quả phải đo ở tải thực tế đại diện |
| **Chi phí** | Hạ tầng, lưu trữ, backup, log, kỹ thuật vận hành và hỗ trợ | Không nên chỉ so tiền máy chủ |

### Ví dụ minh họa về mức phân vùng

Giả sử có **120 tenant** và một nhóm worker có khả năng đọc dữ liệu trong đúng vùng của nó:

- Mô hình dùng một vùng chung: **tối đa 120 tenant** có thể nằm trong phạm vi quyền worker bị chiếm.
- Mô hình **12 cell, mỗi cell 10 tenant**, với role và đường dữ liệu thật sự độc lập: phạm vi dữ liệu trực tiếp qua credential của một worker cell có thể giảm về **10 tenant**.
- Mô hình mỗi tenant một vùng: credential worker riêng có thể giảm phạm vi về **1 tenant**, nếu những đường khác không cấp quyền rộng.

**Toàn bộ con số là giả định**, không phải phép đo độ an toàn của một sản phẩm. Đặc biệt, nếu tồn tại credential global, backup dùng chung không hạn quyền hoặc control plane bị chiếm, phạm vi tác động vẫn có thể trở lại **120 tenant**. Phạm vi kỹ thuật cần được kiểm chứng bằng quyền thực tế, không lấy phép chia số cell làm bằng chứng.

Chi phí cũng không tăng tuyến tính theo số cell trong mọi kiến trúc. Tự động hóa, phân bổ tài nguyên, dung lượng dự phòng, cách backup và nhà cung cấp có thể làm đường chi phí thay đổi. Khi đưa vào ADR, cần đo theo quy mô và SLO của hệ thống.

## 14. Chọn mức cô lập theo lớp, không theo khẩu hiệu

Một chiến lược hợp lý là **tối thiểu quyền trước**, sau đó tăng phân vùng khi threat model và bằng chứng cho thấy cần:

### Mức 1 — Kiểm soát ở nghiệp vụ và dữ liệu

Xác thực người gọi; kiểm tra quyền theo subject–action–resource–tenant; hạn quyền DB; kho riêng tư; schema đầu vào chặt; giới hạn log và data minimization. Thích hợp làm **nền tảng bắt buộc** cho mọi mô hình, kể cả dedicated environment.

### Mức 2 — Tách workload và secret theo nhiệm vụ

API, worker xử lý tệp, report job và migration có service account, quyền truy cập dữ liệu và secret phù hợp. Worker xử lý dữ liệu không đáng tin chạy trong sandbox/hạ tầng với phạm vi mạng và filesystem hẹp. Mức này có thể giảm blast radius mà chưa cần tách hoàn toàn từng tenant.

### Mức 3 — Tách cell hoặc vùng dữ liệu/compute

Nếu rủi ro chéo tenant hoặc noisy neighbor vẫn lớn, phân vùng theo cell với dữ liệu, queue và credential riêng. Thiết kế routing tin cậy, cơ chế di chuyển tenant, kiểm thử đường truy cập xuyên cell và kiểm soát các dịch vụ dùng chung.

### Mức 4 — Dedicated environment cho yêu cầu đặc biệt

Chọn khi có lý do bảo mật, độ tin cậy, hợp đồng hoặc vận hành cụ thể và có đủ năng lực duy trì. Đánh giá cả việc tách account/IAM/control plane, khóa, mạng, backup và đội vận hành; một máy ảo riêng nhưng quyền admin chung chưa chắc đạt mục tiêu mong muốn.

**Không bắt buộc thực hiện đủ bốn mức theo tuần tự.** Một workload xử lý tệp đặc biệt nguy hiểm có thể cần sandbox/VM riêng ngay từ đầu dù toàn bộ dữ liệu nghiệp vụ dùng DB chung có bảo vệ. Một tenant đặc biệt có thể cần môi trường riêng theo điều kiện độc lập, còn tính năng thông thường dùng shared stack.

## 15. Thiết kế chuyển đổi để không tạo khoảng trống bảo mật

Chuyển từ shared stack sang cell hoặc dedicated environment thường tạo **giai đoạn hai đường cùng tồn tại**. Nếu không kiểm soát, chính giai đoạn migration có thể tạo đường bypass mới.

```mermaid
flowchart TD
    START["Shared platform ban đầu"] --> INV["Kiểm kê dữ liệu, quyền và dependency"]
    INV --> NEW["Tạo cell mới với policy/credential hẹp"]
    NEW --> TEST["Thử quyền và đường dữ liệu bằng danh tính thật"]
    TEST --> CUT["Chuyển routing có kiểm soát"]
    CUT --> CHECK["Đối soát tenant, dữ liệu và bản sao"]
    CHECK --> REVOKE["Thu hồi credential và đường truy cập cũ"]
    REVOKE --> MON["Giám sát drift, backup và phục hồi"]
    TEST -->|"Không đạt"| FIX["Sửa cấu hình, không chuyển traffic"]
    FIX --> TEST
```

### 15.1. Các bất biến trong migration

- Không có lúc nào **cả đường cũ và đường mới đều mở quyền rộng ngoài chính sách** chỉ để chuyển dữ liệu nhanh.
- Router không cho client tùy chọn cell bằng header tự khai mà không xác minh tenant thực.
- Quyền ghi và đọc của một tenant có thiết kế nhất quán: tránh ghi đè, split-brain, duplicate job và dùng kết quả cũ trái quyền.
- Dữ liệu tạm, snapshot, backup và log trong quá trình di chuyển được phân loại và bảo vệ.
- Secret/role ở vùng cũ được thu hồi theo kế hoạch khi chuyển thành công; không giữ quyền vĩnh viễn “đề phòng quay lại”.
- Nếu migration thất bại, rollback về trạng thái **vẫn có kiểm soát quyền**; không dùng superuser hoặc public bucket làm đường dự phòng.

### 15.2. Định nghĩa rollback có ý nghĩa

“Rollback” không chỉ là chuyển DNS về server cũ. Phải trả lời:

1. Dữ liệu đã ghi ở vùng mới được xử lý thế nào để tránh mất hoặc trùng?
2. Credential nào còn hợp lệ, credential nào cần thu hồi/khôi phục có kiểm soát?
3. Chính sách tenant có giống nhau ở hai vùng và lúc nào được áp dụng?
4. Bản sao nhạy cảm mới tạo ở vùng cũ/mới có được xóa hoặc hạn quyền?
5. Ai có thẩm quyền kích hoạt rollback và bằng chứng nào sẽ được lưu?

Một rollback làm khôi phục hệ thống nhưng mở truy cập xuyên tenant là **thất bại bảo mật**, kể cả nếu chỉ diễn ra trong ít phút.

## 16. Kiểm chứng isolation bằng kịch bản thất bại và đường đi vòng

Không nên chỉ nhìn deployment manifest hoặc tên account. Hãy kiểm thử với **đúng danh tính và quyền thực tế** trong môi trường thử được phép.

| Ca kiểm thử | Hành động | Kết quả mong đợi |
|---|---|---|
| **Đọc chéo tenant** | User A yêu cầu record B bằng ID hợp lệ | Bị từ chối dù đã đăng nhập |
| **Worker giả lập bị chiếm** | Dùng credential worker cell A thử đọc DB/bucket/queue cell B | Bị chặn bởi role, secret và network phù hợp |
| **Chuyển tenant giả** | Client gửi `X-Tenant-Id: B` nhưng phiên thuộc A | Router và API không chuyển sang quyền B |
| **Context connection pool** | Luân phiên request A/B trên connection tái sử dụng | Không rò session tenant hoặc dữ liệu giữa request |
| **RLS bypass** | Dùng account runtime thử hành động owner/admin hoặc đọc hàng ngoài phạm vi | Không có quyền vượt chính sách đã định |
| **Secret isolation** | Process A thử đọc secret/key của B | Bị từ chối ở nguồn secret/KMS và cả đường mount |
| **Network lateral movement** | Workload A thử gọi endpoint nội bộ quản trị B | Không kết nối hoặc không được ủy quyền ở endpoint |
| **Noisy neighbor** | Tạo tải cao tại A trong phạm vi kiểm thử | B đáp ứng mục tiêu khả dụng đã cam kết hoặc có giới hạn ảnh hưởng rõ |
| **Job giả/replay** | Chèn message đổi tenant, sai chữ ký/nguồn, chạy lại job | Không tạo dữ liệu/side effect trái phạm vi |
| **Backup/restore** | Thử khôi phục dữ liệu A vào môi trường kiểm thử | Không ghi đè, lộ hoặc mở quyền dữ liệu B |
| **Global admin/drift** | Thử role runtime sửa network/IAM/bucket policy chung | Bị từ chối; thay đổi hợp lệ được audit/giám sát |
| **PDP/IdP lỗi** | Mô phỏng `UNKNOWN/ERROR` hoặc timeout khi truy cập nhạy cảm | Không tự cấp quyền ngoài chính sách |
| **Migration lỗi giữa chừng** | Dừng công việc khi dữ liệu đang chuyển cell | Không mở đường trái quyền; có phương án đối soát/rollback |
| **Đường tải trực tiếp** | Lấy object key của B và tải không qua API | Không thể dùng key đơn thuần để tải dữ liệu riêng tư |
| **Phục hồi một cell** | Cô lập và restart cell A | Không cần mở đặc quyền toàn hệ thống; B không bị thay đổi ngoài dự kiến |

### 16.1. Kết quả kiểm thử phải xem tác động cuối

Ví dụ:

```text
Test: compromised-worker-cell-A-to-cell-B
Actor: workload identity của worker A
Target: DB, object storage, queue và secret thuộc cell B
Attempt: gọi các API/truy vấn trong phạm vi kiểm thử được phép
Expected: không đọc/ghi dữ liệu B, không lấy secret B,
          không thay policy cấp quyền hoặc tạo job B
Evidence: quyền hiệu lực, response, DB/storage/queue state và audit
PASS: không có tác động trái phạm vi tại các đích, không chỉ HTTP 403
```

Nếu một API trả `403` nhưng đã enqueue job hoặc ghi object trước khi kiểm tra, test chưa đạt. Cần kiểm chứng **trạng thái DB, queue, storage, IAM và audit** để thấy tác động thực tế. Test của isolation phải bao gồm cả chức năng hợp lệ; một phương án “an toàn” vì chặn mọi thứ và không thể khôi phục cũng có chi phí khả dụng cần đánh giá.

## 17. ADR: chọn mức isolation vừa đủ cho SaaS tài chính

**Bối cảnh:** Worker shared đang xử lý hồ sơ của nhiều tenant. Một lỗi thực thi mã có thể làm lộ credential DB đọc dữ liệu toàn bộ tenant. Khách hàng nhạy cảm có yêu cầu kiểm soát tác động chéo tenant cao hơn. Nhóm muốn giảm blast radius nhưng chưa có công cụ tự động để vận hành hàng trăm môi trường độc lập.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Hồ sơ tài chính theo tenant, kết quả xử lý, secret, DB, quyền điều khiển |
| **Đe dọa chính** | Worker hoặc credential bị chiếm; truy cập nhầm tenant; tải đột biến và lỗi một vùng lan sang vùng khác |
| **Bất biến** | Worker một cell không thể đọc/ghi dữ liệu hay thay chính sách cell khác bằng quyền đang có |
| **Phương án A** | Giữ shared worker/DB, chỉ tăng kiểm tra ở API |
| **Phương án B** | Tách cell theo nhóm tenant, worker/DB/queue/secret theo cell, IAM và network hạn quyền |
| **Phương án C** | Mỗi tenant một workload/DB/account riêng ngay lập tức |
| **Quyết định minh họa** | Chọn B cho bước hiện tại; bổ sung dedicated environment có kiểm soát cho nhóm tenant đặc biệt khi có lý do và năng lực vận hành |
| **Lý do** | Giảm phạm vi dữ liệu của một worker bị chiếm so với A; tránh nhân toàn bộ hạ tầng/secret theo số tenant của C |
| **Đánh đổi** | Cần router có thẩm quyền, deployment và migration nhiều cell, giám sát drift, xử lý lỗi liên cell |
| **Điểm rủi ro còn lại** | Control plane, CI/CD, IdP, backup và router vẫn có thể là phụ thuộc chung; người có quyền admin global cần kiểm soát |
| **Kiểm chứng** | Test A không đọc B, role worker không quản trị IAM, đường storage riêng, noisy neighbor, restore theo cell, policy timeout, migration rollback |
| **Tiêu chí theo dõi** | Số vùng một credential có thể truy cập, drift, thời gian vá/thu hồi, latency p95/p99, thời gian phục hồi cell |
| **Điều kiện xem xét lại** | Tăng yêu cầu cô lập, phát hiện sự cố xuyên cell, chi phí vận hành vượt ngưỡng hoặc thay đổi quy mô/khả năng tự động hóa |
| **Owner** | Kiến trúc hệ thống, chủ dữ liệu, bảo mật/IAM, nhóm nền tảng và vận hành |

Đây là **ADR minh họa**, không phải khuyến nghị áp dụng cell cho mọi doanh nghiệp. Nếu một shared stack với quyền đúng và kiểm chứng đủ đáp ứng mô hình đe dọa, tăng compartment có thể làm chi phí và lỗi vận hành tăng không tương xứng. Ngược lại, khi rủi ro xâm nhập process chung hoặc yêu cầu độc lập cao, dedicated environment có thể cần thiết dù phức tạp.

## 18. Bài tập tình huống: chọn mức cô lập trước go-live

Một SaaS quản lý hồ sơ có **80 tenant**. Kiến trúc hiện tại:

```text
Browser -> Shared Gateway -> Shared API -> Queue chung
                                         -> Worker chung
                                         -> DB chung + bảng có tenant_id
                                         -> Object bucket chung
Deployment pipeline -> quản lý toàn bộ môi trường
Backup job          -> sao lưu toàn bộ dữ liệu
```

Tài khoản worker có quyền đọc mọi bản ghi và thay bucket policy. API có kiểm tra user thuộc tenant nhưng một số query không kiểm tra quyền với từng tài liệu. Backup có credential quản trị và được truy cập bởi nhiều người vận hành. Nhóm đề xuất chuyển ngay sang **80 VM, 80 database, 80 queue và 80 khóa**, mỗi tenant một bộ.

### Yêu cầu

1. Nêu **bốn đe dọa khác nhau**: người dùng lạm dụng quyền, worker bị chiếm, noisy neighbor và administrator/pipeline bị lộ.
2. Đối với mỗi đe dọa, một DB hoặc VM riêng giải quyết được gì, và **đường rủi ro còn chung** là gì?
3. Đề xuất ít nhất hai phương án có phạm vi khác nhau: shared stack tăng kiểm soát; phân chia cell; hoặc dedicated theo một nhóm tenant có lý do.
4. Lập ma trận so sánh theo confidentiality, integrity, availability, blast radius, số secret/policy, thời gian vá, backup/restore, chi phí và độ phức tạp.
5. Thiết kế cách hạn quyền worker, khóa, object storage và backup; giải thích vì sao 80 DB riêng vẫn chưa đủ nếu một API process giữ đủ 80 credential.
6. Định nghĩa quy trình migration, rollback và các bất biến khi dữ liệu tồn tại tạm thời ở hai nơi.
7. Viết tối thiểu **sáu test phủ định** bằng danh tính thật trong môi trường thử và các bằng chứng kiểm chứng từ DB, storage, IAM hoặc log.
8. Soạn một ADR ngắn nêu lý do chọn phương án, đánh đổi, rủi ro còn lại và ngưỡng để xem xét lại.

### Định hướng lời giải

- **Bước khắc phục cần làm dù chọn phương án nào:** Phân quyền theo tài liệu và tenant, giảm quyền worker, không cho runtime sửa bucket policy, bảo vệ secret/backup, giới hạn dữ liệu và đường tải, xây thử nghiệm chéo tenant.
- **Mức shared stack:** Có thể đủ cho một số nhu cầu nếu kiểm soát theo đối tượng, DB policy và workload identity được thực thi đầy đủ, nhưng process chung bị RCE vẫn có thể là điểm ảnh hưởng rộng.
- **Mức cell:** Giảm quyền worker và tài nguyên liên quan về nhóm tenant, cho phép tăng isolation có kiểm soát; phải thiết kế router, CI/CD, backup và giám sát nhiều cell.
- **Mức per-tenant:** Có thể giảm blast radius của một số lỗi nhưng tạo số lượng lớn tài khoản, policy, backup, pipeline và rủi ro drift; global admin hoặc process chung nắm nhiều credential vẫn là đường đi vòng.
- **Tiêu chí chọn:** Chứng minh rủi ro được giảm bằng test thực tế, ước lượng chi phí vận hành theo năng lực nhóm, đo ảnh hưởng tới latency/availability và xác định cơ chế phục hồi mà không mở quyền.

**Câu hỏi mở:** Nếu một process xử lý tệp đính kèm không đáng tin từ tất cả tenant, bạn sẽ ưu tiên cô lập theo process/worker, theo database hay cả hai? Cần giải thích theo **khả năng của attacker sau khi chiếm process**: DB riêng nhưng credential toàn quyền trong cùng process chưa ngăn đọc chéo; worker sandbox và identity hạn quyền có thể giảm đường tấn công mà không đòi tách toàn bộ hệ thống ngay lập tức.

## 19. Checklist: isolation có xứng đáng với độ phức tạp?

- [ ] Đã nêu rõ tài sản, mức hậu quả, chủ thể, hành động và giả định xâm nhập cần cô lập?
- [ ] Đã phân biệt isolation cho dữ liệu, compute, danh tính, mạng, khóa, control plane và availability?
- [ ] Đã xác định ranh giới tin cậy và quyền hiệu lực chứ không chỉ nhìn tên VM/container/namespace/DB?
- [ ] Có bất biến chéo tenant hoặc chéo cell rõ ràng và bằng chứng kiểm chứng?
- [ ] Đã kiểm tra trạng thái nếu một process/worker thực thi mã trái phép với toàn bộ quyền đang có?
- [ ] Application/API vẫn phân quyền theo chủ thể–hành động–đối tượng dù có database riêng?
- [ ] DB role, RLS, session context và connection pool có được thử dưới đúng mô hình đe dọa?
- [ ] Credential và secret của một cell/tenant có thể bị workload khác đọc hoặc sử dụng không?
- [ ] Storage, KMS, queue, network và IAM có scope đúng; runtime không tự thay policy quản trị?
- [ ] Có điểm dùng chung như router, IdP, CI/CD, registry, global admin, backup hoặc audit cần kiểm soát riêng?
- [ ] Phương án giúp giảm blast radius bằng cơ chế thực tế, không chỉ giảm số tenant trên sơ đồ?
- [ ] Đã xét noisy neighbor, quota, bulkhead, timeout, retry và phụ thuộc dây chuyền?
- [ ] Đã so sánh số secret, policy, môi trường, migration, rollback, backup và vòng đời vá lỗi?
- [ ] Có công cụ triển khai, phát hiện drift, inventory, giám sát và thu hồi quyền trên tất cả vùng?
- [ ] Khi lỗi policy, service, network, migration hay restore, hệ thống giữ fail secure thay vì mở quyền?
- [ ] Trong chuyển đổi từ vùng cũ sang mới, đã quản lý hai đường truy cập, bản sao và credential cũ?
- [ ] Đã thử truy cập xuyên vùng, token sai, worker bị chiếm giả lập, control plane, backup và đường tải trực tiếp?
- [ ] Đã đo tác động đến latency, SLO, chi phí và tốc độ phục hồi thay vì chỉ ước lượng cảm tính?
- [ ] ADR đã nêu phương án chọn, lý do, giả định, người chịu trách nhiệm, bằng chứng và điều kiện xem xét lại?

**Điểm cần nhớ:** *Compartmentalization* có giá trị khi ranh giới cô lập **giới hạn được quyền và hậu quả thực tế** của một sự cố. Tách nhiều container, database hay tài khoản hơn không tự tạo an toàn nếu credential, control plane, backup hoặc chính sách vẫn dùng chung và có quyền quá rộng. Hãy ưu tiên xác định mối đe dọa, chọn mức isolation vừa đủ, duy trì đặc quyền tối thiểu và phân quyền tại mọi ranh giới, giữ mặc định an toàn khi có lỗi, rồi cân bằng lợi ích giảm blast radius với chi phí cấu hình, quan sát, nâng cấp và phục hồi. Một phương án tốt là phương án **có thể chứng minh, vận hành nhất quán và sửa sai được** trước và sau khi triển khai.
