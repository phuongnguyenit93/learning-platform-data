# Cấp môi trường theo yêu cầu với mức cô lập và quota phù hợp

Một developer muốn kiểm tra pull request mới của **orders-api**. Để có môi trường tích hợp riêng, họ cần namespace, database, quyền truy cập, địa chỉ ứng dụng, dữ liệu kiểm thử và dashboard. Nếu mọi lần tạo môi trường đều phải nhờ nhiều nhóm hạ tầng thực hiện, thời gian chờ có thể dài hơn thời gian chạy kiểm thử. Nhưng nếu IDP cho phép bất kỳ ai tạo môi trường không giới hạn bằng một nút bấm, tổ chức sẽ đối mặt với **chi phí tăng không kiểm soát, tranh chấp tài nguyên, rò rỉ quyền và dữ liệu, cùng những môi trường bị bỏ quên**.

Giải pháp không nằm ở việc chọn giữa “tất cả đều cần phê duyệt” và “ai cũng được tự tạo mọi thứ”. **Cấp môi trường theo yêu cầu (on-demand environment provisioning)** là khả năng để người dùng đã được ủy quyền khai báo mục đích, chọn một profile được hỗ trợ và tự nhận môi trường có thể sử dụng, trong những **giới hạn cô lập, quota, ngân sách và vòng đời rõ ràng**.

Đây là một phần quan trọng của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: xây Internal Developer Platform (IDP) như **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai theo golden paths. Service catalog, software templates, self-service API, guardrails, observability và hoạt động vận hành nền tảng kết nối thành một trải nghiệm: từ **yêu cầu môi trường** tới **môi trường thực sự sẵn sàng**, rồi được **thu hồi an toàn** khi không còn cần.

**Thông điệp chính:** self-service phải giảm thao tác phối hợp thủ công **mà không đẩy rủi ro chi phí, an toàn và độ tin cậy sang những nhóm khác**.

## 1. “Cấp môi trường” nghĩa là cấp những gì?

Môi trường không chỉ là một namespace hay máy ảo. Đó là **ngữ cảnh logic** có mục đích, owner, ranh giới và chính sách, trong đó một hoặc nhiều service có thể được triển khai, kiểm thử và vận hành.

Ví dụ một **preview environment** cho pull request có thể cần:

1. Một environment ID ổn định gắn với service, team và pull request.
2. Target thực thi như namespace, cloud project hoặc sandbox cluster.
3. Quota CPU, RAM, storage, số workload và giới hạn tạo tài nguyên.
4. Network policy, identity và permissions theo môi trường.
5. Database/queue và dữ liệu giả hoặc bộ fixtures được quản lý.
6. DNS/TLS hoặc endpoint truy cập theo quyền.
7. Cấu hình và **secret references**, không phải mật khẩu ghi trong response.
8. Deployment có artifact digest được truy vết, health và kết quả test.
9. Logs, metrics, resource inventory, owner và liên kết vào service catalog.
10. TTL và chính sách thu hồi khi PR đóng hoặc môi trường hết hạn.

**Cấp thành công** không đồng nghĩa một API đã nhận yêu cầu. Backend phải kiểm chứng các kết quả được cam kết, chẳng hạn network và identity đã áp dụng, database sẵn sàng, endpoint có thể truy cập theo quyền và tài nguyên được ghi inventory.

### Phân biệt các đối tượng

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Environment class** | Nhóm mục đích và policy chuẩn. | testing, development, preproduction. |
| **Environment instance** | Môi trường logic cụ thể được cấp cho một yêu cầu. | orders-pr-217. |
| **Environment profile** | Gói khả năng, mức cô lập, quota và lifecycle được hỗ trợ. | preview-small-shared. |
| **Execution target** | Nơi tài nguyên thực sự chạy. | sandbox-cluster-a / namespace riêng. |
| **Deployment** | Artifact và config đang triển khai vào một environment. | orders-api digest A trong orders-pr-217. |
| **Resource binding** | Quan hệ service/environment với resource. | PostgreSQL test instance và workload identity. |
| **Policy decision** | Kết quả xét quyền, quota, dữ liệu, chi phí, thời hạn. | Allow, deny hoặc requires approval. |

Không gộp tất cả vào một trường environment = cluster. Một instance có thể chuyển execution target khi hạ tầng thay đổi mà vẫn giữ environment ID; một target có thể chứa nhiều environment instances với ranh giới phù hợp.

## 2. Bắt đầu từ những hành trình có nhu cầu thật

Trước khi thiết kế API, Platform Engineering cần hiểu **vì sao người dùng muốn tạo môi trường**. Các hành trình khác nhau có profile rủi ro và tài nguyên khác nhau.

| Hành trình | Kết quả người dùng muốn | Mức độ tồn tại và sử dụng |
| --- | --- | --- |
| **Developer sandbox** | Chạy và debug tính năng độc lập. | Có thể theo cá nhân, vài giờ hoặc vài ngày. |
| **PR preview** | Có endpoint và dữ liệu test gắn với một PR cụ thể. | Ephemeral; thường dọn khi PR đóng hoặc TTL hết. |
| **Integration testing** | Kiểm tra giao tiếp thật giữa service/database/queue. | Có thể tạo theo test run hoặc dùng môi trường chia sẻ được reset. |
| **Performance/load testing** | Đánh giá hiệu năng và sức chứa. | Tài nguyên cao, cần đặt lịch và tránh noisy neighbor. |
| **Demo/UAT** | Trình diễn hoặc nghiệm thu với dữ liệu kiểm soát. | Thời hạn và nhóm truy cập được xác định. |
| **Preproduction** | Xác minh release candidate trong điều kiện quan trọng gần production. | Thường ổn định hơn, quản lý thay đổi và dữ liệu cẩn thận hơn. |
| **Production footprint** | Phục vụ người dùng thật theo SLO/kiểm soát. | Dài hạn, phê duyệt/risk controls theo chính sách. |

Một platform không cần cung cấp tất cả ngay. **PR preview với gói nhỏ, dữ liệu giả và TTL rõ** thường là ứng viên pilot tốt nếu việc tạo môi trường hiện gây nhiều ticket; ngược lại, nếu nhu cầu cấp isolated production accounts có rủi ro cao, không nên bắt đầu bằng quyền admin tự động vô hạn.

### “Tạo môi trường” và “deploy vào môi trường” là hai hành động

Environment có thể tồn tại độc lập với một bản ứng dụng cụ thể. Cần phân biệt:

- **Provision environment:** tạo ngữ cảnh, quyền, quota, hạ tầng và tài nguyên cần thiết.
- **Deploy workload:** đưa một artifact và cấu hình ứng dụng vào environment đã đủ điều kiện.
- **Update environment:** thay đổi profile, quota, tài nguyên hoặc policy theo hợp đồng.
- **Decommission environment:** kết thúc vòng đời, thu hồi và kiểm tra dữ liệu/phụ thuộc.

Với golden path, developer có thể nhìn thấy một thao tác đầu-cuối, nhưng hệ thống cần các trạng thái và ownership riêng cho từng phần.

## 3. Cấu trúc sản phẩm: lựa chọn profile thay vì hàng chục tham số cloud

Nếu self-service yêu cầu developer điền mọi trường về VPC, IAM role, instance class, subnet, scheduler, storage, encryption và monitoring, gánh nặng nhận thức chỉ chuyển từ đội hạ tầng sang người dùng.

Một **environment profile** là tập mặc định đã được kiểm thử, kết hợp **isolation tier + quota plan + policy + lifecycle** cho một lớp nhu cầu.

| Profile ví dụ | Đối tượng | Cô lập | Quota/vòng đời đặc trưng |
| --- | --- | --- | --- |
| **preview-small** | PR tests tiêu chuẩn | Namespace + network + service identity theo env trong sandbox chia sẻ. | Nhỏ, tối đa một số instance đồng thời; TTL ngắn. |
| **dev-team** | Nhóm phát triển | Workspace/namespace riêng trong account chia sẻ. | Quota theo team; có thể tồn tại lâu hơn. |
| **integration-isolated** | Kiểm thử phụ thuộc và dữ liệu nhạy cảm đã được cho phép | Account/cluster hoặc network boundary mạnh hơn theo chính sách. | Ít instance hơn, cost cap và audit chặt. |
| **loadtest-reserved** | Test tải | Capacity được dành hoặc điều phối theo lịch. | Quota lớn trong khoảng thời gian được duyệt. |
| **preprod-controlled** | Release validation | Tách quyền, dữ liệu và network theo profile. | Quản lý thay đổi, thời gian tồn tại tương đối ổn định. |
| **production-managed** | Workload production | Ranh giới và quản trị theo mức quan trọng/dữ liệu. | SLO, backup, quyền, quota, vòng đời nghiêm ngặt. |

Các tên profile và giới hạn ở đây chỉ **minh họa**. Không có quy tắc toàn ngành rằng environment production bắt buộc một cluster riêng hoặc rằng namespace luôn đủ cô lập cho test. **Chính sách phải xét threat model, dữ liệu, SLO và hạ tầng thực tế**.

### Giảm lựa chọn nhưng không giấu rủi ro

Cho developer chọn “preview-small” có thể đơn giản hơn chọn 30 thông số. Tuy nhiên, UI/API vẫn cần cho thấy:

- Mức cô lập và những gì **không** được đảm bảo.
- Quota sử dụng và phần hạn mức còn lại.
- Quyền truy cập, dữ liệu được phép dùng và region.
- Chi phí ước tính hoặc cách tính ngân sách.
- TTL, sự kiện dọn dẹp và khả năng gia hạn.
- Mức hỗ trợ và cách xử lý khi provisioning thất bại.

Một profile không phù hợp cần có **đường ngoại lệ** thay vì khuyến khích developer tự vượt guardrails.

## 4. Mức cô lập là một tập thuộc tính, không phải nhãn “isolated”

**Isolation** là khả năng giới hạn ảnh hưởng, quyền truy cập và chia sẻ tài nguyên giữa môi trường. Có ít nhất tám chiều cần đánh giá:

| Chiều cô lập | Rủi ro nếu thiếu | Cơ chế gợi ý |
| --- | --- | --- |
| **Compute và memory** | Noisy neighbor chiếm CPU/RAM, gây eviction hoặc suy giảm hiệu năng. | Resource requests/limits, quotas, node pools, scheduling isolation. |
| **Network** | Test environment gọi production hoặc truy cập dịch vụ khác ngoài phạm vi. | Network policies, firewall, VPC/account segmentation, egress controls. |
| **Identity/authorization** | Credential test được dùng để sửa hoặc đọc tài nguyên prod. | Scoped roles, workload identity riêng, IAM boundaries, short-lived credentials. |
| **Data** | Lộ dữ liệu thật, ghi nhầm database production hoặc trộn tenant. | Data classification, database riêng, synthetic fixtures, access controls. |
| **Storage/backup** | Tranh chấp IOPS, dữ liệu còn tồn tại sau khi xóa namespace. | Storage quotas, encryption, resource inventory, retention policies. |
| **Control plane** | Một nhóm có quyền thay đổi cấu hình của nhóm khác. | RBAC, tách management roles, protected deployment targets. |
| **Cost/capacity** | Team tự tạo hàng trăm instances, vượt ngân sách hoặc ảnh hưởng người dùng khác. | Quota phân cấp, budgets, concurrency caps, TTL, reservations. |
| **Failure domain** | Sự cố cluster, zone hoặc provider kéo sập nhiều môi trường. | Account/cluster/region separation, redundancy theo mức tin cậy. |

**Namespace isolation không tự động là bảo mật tuyệt đối.** Nó có thể giúp phân đoạn workload và quota nhưng vẫn chia sẻ kernel nodes, control plane và những thành phần chung. Mức cô lập thực tế phụ thuộc cấu hình RBAC, network, pod security, storage, các controller và dịch vụ được truy cập.

### Các tier có thể công bố cho người dùng

| Tier | Kiến trúc điển hình | Hữu ích khi | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Shared sandbox** | Namespace/workspace riêng trong cluster hoặc account dùng chung. | Preview, dev, integration đơn giản. | Chia sẻ failure domain/capacity, cần RBAC và network enforcement đúng. |
| **Dedicated workload pool** | Node pool/compute pool và quota riêng trong hạ tầng chung. | Tải cao hoặc cần cách ly hiệu năng hơn. | Có thể vẫn chia sẻ control plane, account và networking. |
| **Dedicated account/cluster** | Account/project/cluster, network và identity riêng theo môi trường/tenant. | Workload có rủi ro dữ liệu, compliance hoặc noise cao. | Chi phí và vận hành tăng; còn các phụ thuộc chung khác. |
| **Restricted/regulated boundary** | Boundary được thiết kế theo threat model và tiêu chuẩn bắt buộc. | Dữ liệu nhạy cảm, yêu cầu vùng hoặc phân quyền đặc biệt. | Cần đánh giá độc lập; tên tier không thay bằng chứng kiểm soát. |

Không nên tuyên bố tier cao nhất luôn tốt nhất. **Isolation là một quyết định đánh đổi** giữa an toàn, tốc độ cấp, chi phí, khả năng quan sát và độ phức tạp vận hành.

## 5. Chọn isolation tier từ nhu cầu và rủi ro

Một tổ chức có thể dùng **ma trận phân loại** trước khi cho phép cấp môi trường:

1. **Data classification:** synthetic, internal, confidential hay restricted theo quy định nội bộ?
2. **Connectivity:** môi trường có truy cập production, partner APIs, hệ thống thanh toán hay tài nguyên dùng chung?
3. **Blast radius:** lỗi môi trường này có ảnh hưởng người dùng hoặc tenant khác?
4. **Performance sensitivity:** workload có tạo tải cao, job dài, disk IO hoặc noisy-neighbor risk?
5. **Identity privilege:** cần quyền đặc biệt hay chỉ quyền đọc/ghi tài nguyên test giới hạn?
6. **Recovery expectations:** có dữ liệu không thể tạo lại, backup hoặc SLO đặc biệt không?
7. **Compliance/region:** có điều kiện về nơi lưu trữ hoặc chứng cứ audit không?

### Ví dụ quyết định có điều kiện

~~~mermaid
flowchart TD
    R["Environment request"]
    D{"Dữ liệu nhạy cảm / quyền đặc biệt?"}
    C{"Có khả năng ảnh hưởng prod hoặc tenant khác?"}
    L{"Có tải lớn cần bảo đảm hiệu năng?"}
    SH["Shared sandbox với IAM, network và quota"]
    POOL["Reserved/dedicated compute pool theo policy"]
    STRONG["Boundary mạnh hơn / security review"]
    POL["Policy, budget và capacity admission"]
    R --> D
    D -->|"Có"| STRONG
    D -->|"Không"| C
    C -->|"Có"| STRONG
    C -->|"Không"| L
    L -->|"Có"| POOL
    L -->|"Không"| SH
    SH --> POL
    POOL --> POL
    STRONG --> POL
~~~

Đây là sơ đồ định hướng, không phải công cụ threat modeling đầy đủ. **Policy cụ thể phải được xác định trước khi vận hành**, không để người dùng tự khai thấp mức phân loại dữ liệu nhằm được quota lớn hoặc thời gian cấp ngắn.

### Đừng chỉ hỏi “môi trường này có phải production không?”

Một môi trường có tên testing nhưng:

- Chứa dữ liệu khách hàng chưa được xử lý.
- Có quyền gọi dịch vụ thanh toán production.
- Chạy workload nặng trên cụm dùng chung với sản phẩm đang phục vụ người dùng.

... có thể mang **rủi ro production thực tế**. Mức cô lập phải được chọn theo **tác động và dữ liệu**, không chỉ dựa vào tên environment class.

## 6. Quota là gì và khác limit, budget, capacity ra sao?

**Quota** là hạn mức tổng tài nguyên hoặc số hành động mà một đối tượng được phép sử dụng trong phạm vi nhất định. Nó là **quy tắc phân bổ** giúp tổ chức bảo vệ tài nguyên dùng chung và phân phối khả năng tự phục vụ công bằng.

Các thuật ngữ dễ nhầm:

| Khái niệm | Ví dụ | Bảo vệ điều gì? |
| --- | --- | --- |
| **Resource quota** | Team A có tổng tối đa 16 vCPU requested và 64 GiB RAM requested cho preview. | Tổng mức phân bổ theo scope. |
| **Per-workload limit** | Một container có CPU/memory limit theo profile. | Mức tài nguyên một workload có thể dùng, tùy semantics runtime. |
| **Concurrency quota** | Team chỉ có tối đa 5 preview environments đang hoạt động. | Số phiên đồng thời và áp lực provisioning. |
| **Rate limit** | Tối đa 10 yêu cầu tạo môi trường mỗi giờ theo actor/team. | Bảo vệ API, workflow và backend khỏi spam/burst. |
| **Budget/financial guardrail** | Cảnh báo khi forecast chi phí vượt mức được duyệt. | Rủi ro tài chính theo đơn vị tiền tệ và chu kỳ. |
| **Capacity constraint** | Sandbox cluster còn tài nguyên thực để scheduling. | Khả năng hệ thống hiện có thực sự đáp ứng yêu cầu. |
| **Policy constraint** | Không được cấp public IP cho preview. | An toàn, compliance hoặc quy định tổ chức. |

**Quota không bảo đảm còn capacity thực.** Một team có hạn mức 8 vCPU còn trống nhưng cluster có thể đã cạn node. Ngược lại, cluster nhiều tài nguyên rảnh không cho phép một team vượt quota hoặc policy.

### CPU request, CPU limit và chi phí

Trong môi trường container:

- **CPU request** thường phục vụ lập lịch và bảo đảm phân bổ tương đối theo runtime/scheduler.
- **CPU limit** thường giới hạn mức dùng CPU; có thể gây throttling tùy workload và hệ thống.
- **Memory limit** thường dẫn đến tình huống bị kill khi vượt mức; ứng dụng không được coi đó là dung lượng bảo đảm.
- **Actual utilization** là mức dùng quan sát được, khác với yêu cầu/limit.

Không thể tính chi phí thực tế chính xác chỉ bằng tổng CPU requests nếu nhà cung cấp tính theo tài nguyên đã cấp, node chạy, storage, network, managed services hoặc các cơ chế khác.

## 7. Quota phân cấp và ranh giới tiêu dùng

Quotas có thể được quản lý theo **tổ chức → business unit → team → environment class → instance → resource**. Cần xác định **cấp nào là hạn mức cứng**, cấp nào là cảnh báo hay phần phân bổ mềm.

~~~mermaid
flowchart TB
    ORG["Organization capacity / financial envelope"]
    BU["Business unit allocation"]
    TEAM["Team-checkout quota"]
    PREV["Preview class: max 5 active envs"]
    SHARED["Team dev shared allocation"]
    ENV1["orders-pr-217"]
    ENV2["orders-pr-218"]
    DB["DB / compute / storage bindings"]
    ORG --> BU --> TEAM
    TEAM --> PREV
    TEAM --> SHARED
    PREV --> ENV1
    PREV --> ENV2
    ENV1 --> DB
~~~

Quotas phải được kiểm tra ở **mọi phạm vi liên quan**. Một request có thể nằm trong hạn mức riêng của namespace nhưng vẫn vượt tổng quota của team hoặc bị giới hạn bởi tài nguyên shared account.

### Ví dụ quy tắc giả định

Team-checkout có thể:

- Duy trì tối đa **5 preview environments** đồng thời.
- Mỗi preview dùng profile **small**, tối đa **2 vCPU requested**, **4 GiB RAM requested** và **20 GiB storage**.
- Tổng preview allocation không vượt **8 vCPU requested**, **16 GiB RAM requested** và **80 GiB storage**.
- Chỉ được tạo trong sandbox region được cho phép.
- Mỗi preview có **TTL mặc định 48 giờ**, gia hạn một cách có kiểm soát.

**Chú ý hai tầng:** năm môi trường mỗi cái tối đa 2 vCPU không có nghĩa team được dùng 10 vCPU nếu quota tổng chỉ là 8 vCPU. API phải kiểm tra **cả per-instance và aggregate limits**.

### Minh họa quyết định admission

Giả sử team đã có ba preview environments với requests CPU lần lượt **2, 2 và 1 vCPU**. Tổng đang reserved là **5 vCPU**. Một yêu cầu mới có CPU request **2 vCPU** sẽ đưa tổng lên **7**, vẫn trong quota tổng 8. Một yêu cầu khác **2 vCPU** ngay sau đó, nếu cùng được xét trên trạng thái 5 ban đầu, có thể dẫn đến việc cả hai cùng vượt quota tổng khi chạy đồng thời.

Do đó admission không chỉ là phép so sánh tại UI; cần **reservation/transaction hoặc cơ chế đồng bộ hóa đáng tin** để xử lý các yêu cầu cạnh tranh và release reservation khi provisioning thất bại hoặc resource được thu hồi.

## 8. Quota không thể chỉ kiểm tra ở form

Một hệ thống tự phục vụ có thể gặp các tình huống **TOCTOU** (*time-of-check to time-of-use*): policy hoặc quota hợp lệ lúc kiểm tra nhưng thay đổi trước lúc tài nguyên được cấp.

Ví dụ hai workflow cùng đọc quota còn 2 vCPU, cùng được chấp thuận và cùng cấp 2 vCPU. Nếu không có reservation hoặc enforcement cuối cùng, tổng sử dụng có thể vượt hạn mức.

Thiết kế phòng ngừa:

1. **Identity + authorization:** xác minh actor và team owner tại API.
2. **Admission:** kiểm yêu cầu so với per-instance quota, team quota, budget và policy.
3. **Reservation:** giữ phần quota cần dùng bằng thao tác atomic/concurrency-safe, có lease hoặc trạng thái được kiểm soát.
4. **Provisioning:** cấp tài nguyên có resource IDs và trạng thái bất đồng bộ.
5. **Enforcement tại backend:** runtime/cloud/namespace vẫn phải có quota/limits; không tin tuyệt đối giá trị từ portal.
6. **Reconciliation:** đối chiếu reserved, provisioned, consumed và resource thực tế.
7. **Release quota:** khi môi trường xóa thành công hoặc cấp thất bại, giải phóng reservation đúng điều kiện.

### Luồng admission tham khảo

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Portal / CLI
    participant API as Environment API
    participant IAM as Identity + Policy
    participant Q as Quota ledger / reservation
    participant W as Workflow
    participant R as Runtime / Cloud

    Dev->>UI: Tạo preview-small cho PR 217
    UI->>API: Request + idempotency key
    API->>IAM: Validate actor, team, data, target
    alt Không đạt policy
      IAM-->>API: Deny + reason
      API-->>Dev: Từ chối và hướng xử lý
    else Đạt policy
      IAM-->>API: Allowed
      API->>Q: Reserve quota an toàn khi đồng thời
      alt Vượt quota hoặc chưa có capacity
        Q-->>API: Rejected / wait / alternative
        API-->>Dev: Thông tin quota, lựa chọn và hỗ trợ
      else Đã giữ quota
        Q-->>API: Reservation ID
        API->>W: Start provisioning workflow
        API-->>Dev: Accepted + request ID
        W->>R: Cấp namespace, identity, data resources
        R-->>W: IDs và trạng thái từng bước
        alt Ready
          W->>Q: Convert reservation to allocation
          W-->>API: Environment Ready
        else Failed
          W->>Q: Reconcile / release sau cleanup an toàn
          W-->>API: Failed + recovery action
        end
      end
    end
~~~

Một hệ thống thật có thể sử dụng quota primitive sẵn có của cloud/Kubernetes cộng với quota ledger để điều phối cấp team. **Không nên xây ledger tùy biến khi cơ chế hiện có đã giải quyết đúng nhu cầu**; nhưng vẫn cần xác định cách chống race giữa các workflow và cách đối soát tài nguyên ngoài hệ thống.

## 9. Hạn mức theo tài nguyên: compute, storage, network và managed services

Chỉ đặt CPU/memory quota là chưa đủ nếu môi trường cũng tạo database, load balancer, IP, disk, log streams hoặc cloud services có chi phí riêng.

| Nhóm quota | Ví dụ định mức | Điều cần lưu ý |
| --- | --- | --- |
| **CPU/RAM** | Tổng requests và limits, per-instance plans. | Scheduler capacity, overcommit, noisy neighbor. |
| **Storage** | PVC count, dung lượng dự trữ, snapshot count. | Storage có thể tiếp tục tồn tại sau khi workload xóa. |
| **Database** | Số instance, size, connection/IOPS plan. | Backup, migration, credential, billing của managed service. |
| **Network** | Load balancers, public IP, egress volume. | Rủi ro bảo mật, giá egress và giới hạn nhà cung cấp. |
| **Objects/queues** | Bucket count, message retention, queue/topic plans. | Data retention và quyền của consumer. |
| **Build/CI** | Concurrent runners, build minutes, artifact retention. | Cost có thể đến từ pipeline chứ không chỉ runtime. |
| **Observability** | Log ingestion, metrics cardinality, trace sampling. | Nguồn tăng chi phí đột biến và lộ dữ liệu nhạy cảm. |
| **Environments** | Số instances active, TTL, creation rate. | Điều phối fairness giữa teams và tránh request storms. |

### Quota cứng, quota mềm và cấp thêm

- **Hard quota:** request vượt ngưỡng sẽ bị từ chối hoặc chờ khả năng được phân bổ.
- **Soft quota/notification:** ghi nhận và cảnh báo khi đạt một tỷ lệ nhất định, nhưng không tự chặn.
- **Temporary burst:** cho phép thêm hạn mức có thời hạn theo chính sách.
- **Priority/capacity reservation:** dành tài nguyên cho những workload quan trọng hoặc test theo lịch.

Không áp dụng một kiểu quota cho tất cả. Batch load test cần burst có kiểm soát, trong khi preview environments có thể cần giới hạn cứng theo team để bảo vệ tài nguyên chia sẻ.

### Khi quota và capacity khác nhau

Một yêu cầu có thể **đạt quota** nhưng vẫn **không cấp được** vì thiếu storage class hoặc node phù hợp. Thông báo lỗi phải phân biệt:

- **Quota exceeded:** người dùng/team đang yêu cầu vượt giới hạn được phân bổ.
- **Capacity unavailable:** hạ tầng chưa có đủ tài nguyên theo target/profile, dù quota còn.
- **Policy denied:** yêu cầu vi phạm ràng buộc quyền hoặc dữ liệu.
- **Provider failure:** API/backend lỗi, timeout hoặc quota bên thứ ba.

Nếu gộp mọi lỗi vào “quota exceeded”, developer có thể cố giảm cấu hình trong khi vấn đề thật là hạ tầng chưa có capacity.

## 10. Công cụ thực thi quota: ví dụ Kubernetes

Kubernetes có các cơ chế như **ResourceQuota**, **LimitRange**, RBAC, NetworkPolicy và scheduling constraints. Chúng giúp thực thi một phần của profile cho namespace, nhưng **không tự giải quyết ownership, cloud budget, quyền IAM ngoài cluster hay vòng đời database managed**.

### ResourceQuota mẫu

~~~yaml
# Minh họa Kubernetes namespace quota.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-quota
  namespace: orders-pr-217
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "12"
    persistentvolumeclaims: "3"
    requests.storage: 20Gi
    services: "5"
~~~

### LimitRange mẫu

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-defaults
  namespace: orders-pr-217
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: 128Mi
      default:
        cpu: "500m"
        memory: 512Mi
      max:
        cpu: "1"
        memory: 2Gi
~~~

Hai manifest trên là **ví dụ kỹ thuật để giải thích**, chưa phải cấu hình production-ready. Giá trị cần được chọn theo workload và runtime thật. ResourceQuota giới hạn tổng ở **namespace**; nếu một team có nhiều namespaces, cần thêm lớp quản trị quota ở team level. LimitRange tạo mặc định/giới hạn cho từng container; nó không tự áp đặt quy tắc network, bảo vệ tenant hay budget.

**Không nên để developer tự tạo hoặc nâng ResourceQuota của namespace bằng quyền admin** nếu điều đó cho phép họ bỏ qua quota đã được phân bổ. Backend cần tạo các cấu hình theo profile và quyền quản lý đã xác định.

### Chính sách mạng và quyền ở đâu?

Một preview profile cần thêm:

- RBAC cho team và workload.
- Workload identity chỉ truy cập data/resources được cấp.
- Network isolation, egress restrictions và ingress theo quyền.
- Secret references có lifecycle và rotation phù hợp.
- Pod/container security policies và image checks được tổ chức hỗ trợ.
- Logging/audit về các hành động và resource IDs.

Việc **có NetworkPolicy object** không tự đảm bảo chặn traffic nếu plugin mạng không thực thi theo kỳ vọng. Phải kiểm chứng bằng phép thử từ workload và quan sát thực tế.

## 11. Hợp đồng API tự phục vụ cho môi trường

Một platform API tốt giúp người dùng khai báo **ý định**, không bắt họ ghép các yêu cầu tạo namespace, database, DNS và secret thành nhiều ticket.

### Ví dụ EnvironmentRequest

~~~yaml
# Schema minh họa cho IDP, không phải CRD được cài sẵn.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRequest
metadata:
  name: orders-pr-217
spec:
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentClass: testing
  purpose: pull-request-preview
  source:
    repository: orders-api
    pullRequest: 217
    revision: "commit-7f21"
  profile:
    name: preview-small
    isolationTier: shared-sandbox
    quotaPlan: small
  target:
    region: region-a
  data:
    classification: synthetic
    fixtures: orders-integration-v3
  lifecycle:
    ttlHours: 48
    cleanupOnPullRequestClosed: true
  deployment:
    artifactRef: "registry.example.org/orders-api:pr-217"
  observability:
    profile: testing-standard
~~~

Các định danh, hostname và trường đều dùng cho bài học. Trong triển khai thật, lựa chọn isolationTier hoặc quotaPlan **phải được platform kiểm tra và áp chính sách**; không tin rằng người dùng tự khai “synthetic” là đủ để xác nhận dữ liệu an toàn.

### Những trường không nên là input tự do

- Cloud admin credentials, service account tokens.
- Tên IAM role có quyền rộng không được cấp.
- Tên resource production để nối trực tiếp từ preview.
- Quota vô hạn hoặc TTL không giới hạn.
- Giá trị secrets dạng rõ.
- Network CIDR hoặc firewall rules tùy ý nếu policy không cho phép.

API có thể cho người dùng chọn từ **allowed profiles**; backend chọn và cấp những giá trị an toàn còn lại.

### Response bất đồng bộ

~~~json
{
  "requestId": "req-env-217",
  "environmentId": "orders-pr-217",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-env-217",
  "quotaReservationId": "reservation-217",
  "ownerTeamId": "team-checkout"
}
~~~

Không trả “ready” chỉ vì API phản hồi HTTP thành công. Người dùng cần tra cứu theo request ID để biết **validation, reservation, provisioning, deployment, verification** đang ở bước nào và bước nào thất bại.

## 12. Workflow đầu-cuối từ yêu cầu đến môi trường sẵn sàng

Một luồng chuẩn có thể gồm những bước:

1. **Receive:** nhận request và idempotency key, xác thực actor.
2. **Validate:** kiểm tra schema, owner, profile, mục đích, data classification và region.
3. **Authorize:** kiểm quyền team, môi trường, tài nguyên và policy ngoại lệ.
4. **Admit/reserve:** xét per-instance quota, team quota, budget, capacity và reservation.
5. **Provision boundary:** tạo namespace/project/account, RBAC, network, secrets reference.
6. **Provision resources:** database/queue/storage và workload identity theo profile.
7. **Seed/prepare:** dữ liệu test và dependency endpoint được phép.
8. **Deploy (nếu contract gồm deploy):** đưa artifact vào target, gắn config và chạy checks.
9. **Verify:** xác nhận network/identity/resource readiness, health và kết quả kiểm thử.
10. **Publish:** ghi inventory, owner, endpoint, status, logs và catalog links.
11. **Maintain:** quan sát, refresh policy, manage TTL/quota, thay đổi hoặc gia hạn.
12. **Decommission:** xóa an toàn, kiểm chứng cleanup và release quota.

~~~mermaid
flowchart TB
    A["Request từ CLI / Portal / Git / CI"]
    B["Validate + AuthZ + Policy"]
    C{"Quota, budget, capacity và isolation hợp lệ?"}
    D["Reserve quota + request ID"]
    E["Provision identity, network và target"]
    F["Provision data resources"]
    G["Deploy / seed / verify"]
    H{"Các tiêu chí Ready đạt?"}
    I["Publish endpoints, inventory, catalog"]
    R["Failed / partial state + retry/reconcile"]
    X["Reject / alternative profile / exception"]
    L["TTL, update, cleanup, release quota"]
    A --> B --> C
    C -->|"Không"| X
    C -->|"Có"| D --> E --> F --> G --> H
    H -->|"Có"| I --> L
    H -->|"Không"| R
    R -. "khắc phục an toàn" .-> E
~~~

**Không bắt buộc các bước phải tuần tự tuyệt đối.** Một số resource có thể cấp song song, nhưng phải quản lý dependency, lỗi từng phần và idempotency. Nếu database chưa Ready mà endpoint đã được công bố là usable, developer sẽ lại phải hỏi hỗ trợ thủ công.

## 13. Mô hình trạng thái và điều kiện hoàn tất

Có thể dùng state machine theo workflow, nhưng phải phân biệt **trạng thái cấp môi trường** với **trạng thái ứng dụng đang deploy**.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: invalid / unauthorized
    Validating --> Waiting: quota / approval / capacity
    Waiting --> Provisioning: admitted
    Validating --> Provisioning: admitted
    Provisioning --> Verifying
    Verifying --> Ready: conditions pass
    Provisioning --> Failed: backend error
    Verifying --> Failed: checks fail
    Failed --> Provisioning: safe resume
    Ready --> Updating: quota / profile / config update
    Updating --> Ready: verified
    Updating --> Failed: error
    Ready --> Deleting: TTL / owner request
    Failed --> Deleting: cleanup approved
    Deleting --> Deleted: resource reconciliation pass
    Deleted --> [*]
    Rejected --> [*]
~~~

### Conditions thay vì một trạng thái chung mơ hồ

Ví dụ:

~~~json
{
  "environmentId": "orders-pr-217",
  "status": "provisioning",
  "conditions": [
    {"type": "QuotaReserved", "status": "True"},
    {"type": "IdentityReady", "status": "True"},
    {"type": "NetworkReady", "status": "True"},
    {"type": "DatabaseReady", "status": "False", "reason": "ProviderPending"},
    {"type": "DeploymentHealthy", "status": "Unknown"}
  ],
  "lastUpdatedAt": "2026-11-25T09:05:00Z"
}
~~~

Chỉ khi các **conditions bắt buộc theo contract** đạt yêu cầu mới đánh dấu environment **Ready**. Nếu artifact chưa được yêu cầu deploy, DeploymentHealthy có thể không phải điều kiện cho **environment readiness**; phải nêu rõ sự khác biệt trong hợp đồng.

Các trạng thái của request, environment, resource và deployment nên có **ID riêng** nhưng liên kết với nhau để điều tra và cleanup.

## 14. Idempotency, retry và thất bại một phần

Tạo môi trường liên quan nhiều hệ thống: Git, IAM, cloud, IaC, runtime, DNS, secrets và monitoring. Không thể giả định tất cả hoạt động như một giao dịch cơ sở dữ liệu nguyên tử.

### Các tình huống cần dự liệu

| Tình huống | Rủi ro | Hành vi nền tảng nên cung cấp |
| --- | --- | --- |
| Gửi cùng yêu cầu hai lần do mạng lỗi. | Tạo hai environments hoặc cấp quota hai lần. | Idempotency key; trả cùng kết quả/trạng thái cho cùng ý định. |
| Namespace đã tạo, database cấp lỗi. | Resource mồ côi hoặc trạng thái không nhất quán. | Ghi resource IDs theo bước; resume hoặc cleanup có chủ đích. |
| Cloud API timeout sau lệnh create. | Không biết tài nguyên đã được tạo chưa. | Reconcile bằng stable request/resource identity trước khi retry. |
| Quota reservation thành công, workflow chết. | Giữ quota mãi dù không có resource. | Reservation lease và reconciliation có kiểm tra thực trạng. |
| Thất bại khi xóa storage/DB. | Release quota quá sớm, rò rỉ dữ liệu/chi phí. | Trạng thái deleting/cleanup-failed, retry và audit. |
| Cùng PR được force-push nhiều lần. | Race giữa environment revisions. | Stable environment ID, revision tracking và policy update/replace. |
| TTL hết lúc có test đang chạy. | Phá test quan trọng, mất logs. | Thông báo, gia hạn có giới hạn hoặc graceful cleanup theo contract. |

### Idempotency là hợp đồng, không chỉ retry HTTP

Một cách là tạo **environment identity** từ service, PR ID và scope đã chuẩn hóa; với một key, backend chỉ cấp **một environment logical instance**. Khi input thay đổi hợp lệ, hãy dùng thao tác **Update** hoặc version mới thay vì lặng lẽ tạo bản thứ hai.

**Cleanup quota phải đi sau xác minh trạng thái thực.** Nếu tài nguyên vẫn tồn tại nhưng ledger đã release quota, một nhóm có thể tạo thêm trong khi resource cũ vẫn tiêu tiền hoặc mang rủi ro bảo mật.

## 15. Dữ liệu, secrets và identity cho môi trường tự phục vụ

Cô lập hạ tầng không đủ nếu môi trường test dùng chung database production hoặc credentials của môi trường khác.

### Nguyên tắc data boundary

- **Synthetic data** là mặc định phù hợp cho phần lớn preview/integration tests.
- Fixtures nên có version và khả năng reset để test có thể tái lập.
- Nếu cần dữ liệu xuất phát từ production, phải đánh giá phân loại, quyền truy cập, khử nhận dạng, retention và rủi ro tái nhận dạng; không mặc định sao chép.
- Test environments không được gọi dịch vụ thanh toán, gửi email/SMS hoặc ghi dữ liệu người dùng thật ngoài phạm vi được cho phép.
- Resource dùng chung phải có quan hệ consumer rõ, không xóa vì environment request đầu tiên đã kết thúc.

### Nguyên tắc identity và secrets

- Actor được phép yêu cầu môi trường **khác** với machine identity thực thi provisioning.
- Workload identity của môi trường test **khác** production identity.
- Secrets được cấp qua hệ thống có thẩm quyền và trả **reference**, không ghi giá trị nhạy cảm vào catalog hoặc log.
- Scope IAM/network được giới hạn theo service/team/environment/resource.
- Quyền tạm thời có thời hạn; credential và token được thu hồi khi môi trường kết thúc.
- Có kiểm tra quyền **ở điểm thực thi**, không chỉ ẩn nút trong portal.

### Một bài test cô lập đơn giản

Sau khi tạo preview, hãy kiểm tra từ workload:

1. Có truy cập đúng service test và database fixtures được cấp không?
2. Có bị từ chối khi truy cập production resource không?
3. Một identity của team khác có đọc secrets của preview này được không?
4. Egress ngoài allowlist có bị chặn đúng như profile mô tả không?
5. Sau cleanup, credential có còn dùng được hay không?

Những test này giúp phát hiện **policy chỉ tồn tại trên giấy** hoặc network plugin không thực thi như kỳ vọng.

## 16. Cost guardrails và trách nhiệm chi phí

Self-service có thể tăng tốc rất tốt, nhưng nếu môi trường được tạo dễ hơn mà xóa khó hơn, hóa đơn hạ tầng sẽ tăng theo số resource bỏ quên.

Một policy chi phí cần trả lời:

| Câu hỏi | Gợi ý thiết kế |
| --- | --- |
| Ai chịu chi phí môi trường? | Bắt buộc owner team, service ID, cost labels và cost center khi phù hợp. |
| Dự đoán chi phí thế nào? | Ước tính theo profile, provider rates hoặc lịch sử sử dụng; ghi rõ độ không chắc chắn. |
| Ngưỡng nào cảnh báo? | Soft budget/forecast, thông báo cho owner và người quản lý ngân sách. |
| Ngưỡng nào chặn? | Hard quota/cost cap theo chính sách; lưu ý chi phí có thể đến chậm. |
| Khi hết tiền hoặc quota thì sao? | Gợi ý plan nhỏ, chờ capacity, dọn env cũ hoặc xin ngoại lệ. |
| Môi trường còn sống bao lâu? | TTL và max extension theo class, ngoại lệ có owner. |
| Khi nào hóa đơn thực sự dừng? | Sau khi đối soát resource ngoài runtime, storage, LB, IP, snapshots, logs. |

**Budget alert không phải ràng buộc tài nguyên tức thời.** Billing data có thể cập nhật chậm; dựa hoàn toàn vào ngân sách tiền tệ để chặn request có thể không bảo vệ được trước một burst lớn. Quota kỹ thuật, TTL và kiểm soát resource types cần phối hợp với budget monitoring.

### Giá trị của việc “cấp đúng cỡ”

Một profile quá lớn có thể tăng chi phí mà không cải thiện test; profile quá nhỏ gây timeout và retry, làm giảm DX. Nên dùng utilization và failure data để cải thiện defaults. **Rightsizing** không chỉ cắt tài nguyên; phải giữ headroom và performance theo mục tiêu kiểm thử.

## 17. TTL và cleanup là một phần của provisioning

Với ephemeral environments, **thu hồi an toàn** phải được thiết kế ngay từ khi tạo. Nếu chỉ xây đường Create, một thời gian sau sẽ có nhiều namespace không còn PR, cloud databases không có owner và quyền chưa được thu hồi.

### Những trigger có thể dùng

- PR merged/closed.
- Branch bị xóa hoặc pipeline bị hủy.
- TTL hết hạn và không có gia hạn hợp lệ.
- Owner chủ động yêu cầu delete.
- Policy/review yêu cầu thu hồi resource không được phép.
- Capacity pressure khiến môi trường có độ ưu tiên thấp phải được dọn theo quy tắc đã công bố.

**Webhook không phải nguồn đảm bảo duy nhất.** Sự kiện PR close có thể bị mất, lặp hoặc đến sai thứ tự. Cần một **reconciler định kỳ** so sánh environment registry, Git source và resource inventory.

### Quy trình thu hồi tham khảo

~~~mermaid
flowchart TD
    TR["TTL / PR closed / owner delete"]
    AUTH["Authorize delete + kiểm tra dependency"]
    NOTIFY["Thông báo và thời gian gia hạn nếu policy cho phép"]
    STOP["Dừng workload / đóng ingress / revoke access"]
    DATA["Đánh giá data retention + backup requirements"]
    DELETE["Xóa resources theo ownership và dependency"]
    VERIFY{"Inventory / provider xác nhận đã dọn?"}
    DONE["Đánh dấu Deleted, release quota, ghi audit"]
    RETRY["CleanupFailed: retry + alert owner"]
    TR --> AUTH --> NOTIFY --> STOP --> DATA --> DELETE --> VERIFY
    VERIFY -->|"Có"| DONE
    VERIFY -->|"Chưa"| RETRY
    RETRY -. "reconcile" .-> DELETE
~~~

Khi có resource **dùng chung với nhiều environment**, không thể xóa chỉ vì một environment hết TTL. Hệ thống cần kiểm tra bindings/consumers và policy giữ dữ liệu trước thao tác hủy.

### Các bẫy cleanup

1. Namespace đã xóa nhưng **cloud load balancer** vẫn tồn tại.
2. Database chính đã xóa nhưng **backup/snapshot** còn lưu.
3. DNS record còn trỏ tới endpoint đã ngừng.
4. CI token hoặc secrets reference vẫn có thể truy cập.
5. Resource owner thay đổi nhưng metadata chưa đồng bộ.
6. Monitoring/log retention kéo dài và tiếp tục tạo chi phí.
7. Quota ledger đã release nhưng tài nguyên thực vẫn tồn tại.

Cleanup nên có **trạng thái riêng** và các checks rõ ràng để không tuyên bố thành công khi mới xóa một phần.

## 18. Từ CI đến PR preview: một golden path cụ thể

Giả sử **team-checkout** mở PR #217 trên orders-api. Golden path mong muốn: tạo preview, seed fixtures, triển khai build từ PR, chạy tests, trả endpoint và dọn khi PR đóng.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Git as Git / CI
    participant IDP as Environment Self-service API
    participant Guard as Identity / Policy / Quota
    participant WF as Provisioning workflow
    participant Target as Sandbox runtime + managed services
    participant Cat as Catalog / Observability

    Dev->>Git: Open PR 217
    Git->>IDP: CreateOrUpdate preview (PR, revision, owner)
    IDP->>Guard: Authorize và reserve quota
    alt Denied hoặc quota exhausted
      Guard-->>IDP: Reason + allowed alternatives
      IDP-->>Git: Failed admission / guidance
    else Admitted
      Guard-->>IDP: Reservation granted
      IDP->>WF: Start run (idempotent)
      IDP-->>Git: Request ID + status link
      WF->>Target: Provision namespace, IAM, network
      WF->>Target: Create DB, seed synthetic fixtures
      WF->>Target: Deploy PR artifact
      Target-->>WF: Health + resource IDs
      WF->>Cat: Publish environment and links
      WF-->>Git: Ready + preview URL
      Git->>Target: Run integration / smoke tests
      Target-->>Git: Test results
      Dev->>Git: Merge / close PR
      Git->>IDP: Request cleanup
      IDP->>WF: Delete and reconcile resources
      WF->>Guard: Release quota after verification
    end
~~~

### Những trạng thái người dùng cần nhìn thấy

| Thời điểm | Thông tin cần có |
| --- | --- |
| Ngay sau request | Request ID, owner, profile, quota dự kiến, trạng thái accepted hoặc rejected. |
| Khi provisioning | Bước hiện tại, tài nguyên đã tạo, bước chờ, thời gian cập nhật. |
| Khi Ready | Preview URL, artifact, môi trường, database reference, logs, dashboard và expiry. |
| Khi test fail | Lỗi thuộc ứng dụng, môi trường, dữ liệu fixture hay provider được phân biệt. |
| Khi PR đóng | Cleanup pending/running/deleted, quota đã release hay còn resource chờ xử lý. |

Điều này giúp developer **tự phục vụ** mà không phải quay lại chat hỏi từng nhóm hạ tầng. Đồng thời, platform team có dữ liệu để xử lý những lỗi không thể tự động khắc phục.

## 19. Môi trường dài hạn và ngoại lệ mức cô lập

Preview không phải loại môi trường duy nhất. **Integration shared, preproduction, loadtest và production** có thể cần chính sách khác:

### Integration shared

Có thể dùng database/service chung để tiết kiệm chi phí, nhưng cần kiểm soát **xung đột dữ liệu test**, khả năng reset, quyền và lịch sử schema. Nếu các test thường xuyên gây ảnh hưởng lẫn nhau, chuyển sang isolated fixtures hoặc tách một phần workload.

### Load/performance test

Thường cần capacity lớn trong khoảng thời gian ngắn. Thay vì cấp quota cứng khổng lồ cho từng team mãi mãi, có thể dùng **reservations theo lịch**, peak windows và riêng node pool nếu cần. Kết quả performance test chỉ có ý nghĩa khi hiểu noisy neighbor và topology thực thi.

### Preproduction

Ưu tiên fidelity về runtime, deployment policy, IAM model, migration và observability cho release validation. Không cần mặc định cùng scale hoặc dùng cùng secrets production; mức tương đồng phải gắn với những rủi ro cần kiểm chứng.

### Production

Thường là môi trường tồn tại dài hạn với owner, SLO, back-up/recovery, policy, kiểm soát thay đổi và hỗ trợ. Self-service có thể tạo hoặc điều chỉnh **những resource được phê duyệt theo profile**, nhưng không đồng nghĩa bỏ bảo vệ trước xóa dữ liệu hay thay đổi gây gián đoạn.

**Tính tự phục vụ là khả năng cung cấp kết quả theo hợp đồng, không phải quyền làm mọi thứ không giới hạn.**

## 20. Thay đổi quota hoặc profile sau khi đã cấp

Quyền tạo môi trường không phải điểm kết thúc. Developer có thể cần nâng gói từ small lên medium, gia hạn TTL hoặc thay isolation tier khi phát hiện yêu cầu dữ liệu mới.

### Các thao tác cần contract rõ

| Thao tác | Điều cần kiểm tra | Rủi ro |
| --- | --- | --- |
| **Increase quota** | Team aggregate quota, capacity, budget, quyền yêu cầu. | Vượt tổng phân bổ hoặc ảnh hưởng tenant khác. |
| **Decrease quota** | Mức dùng thực tại thời điểm giảm, khả năng eviction/throttling. | Workload đang chạy bị lỗi. |
| **Extend TTL** | Owner, max extension, lý do, ngân sách. | Môi trường tạm biến thành lâu dài không có vận hành. |
| **Change region** | Data locality, dependency, network, trạng thái dịch chuyển. | Không phải mọi resource có thể “đổi region” tại chỗ. |
| **Upgrade isolation** | Identity/network/data migration và khả năng ngừng dịch vụ. | Rò rỉ hoặc mất dữ liệu nếu di chuyển thiếu kiểm soát. |
| **Change resource plan** | Quota reservation mới, khả năng thay đổi managed service. | Downtime, cost tăng, giới hạn provider. |
| **Delete** | Retention, consumer/dependency, quyền và owner. | Hủy nhầm dữ liệu hoặc resource dùng chung. |

### Re-provision hay mutate?

Một số thay đổi có thể cập nhật tại chỗ; một số yêu cầu tạo môi trường mới rồi chuyển workload/dữ liệu. **IDP phải công bố hỗ trợ thao tác nào**, trạng thái ra sao và có mất dữ liệu/gián đoạn không. Không nên hứa “chuyển từ shared sang dedicated chỉ bằng một click” khi kiến trúc hạ tầng không bảo đảm chuyển đổi an toàn.

## 21. Observability, catalog và vận hành environment capability

Platform cần vận hành **dịch vụ cấp môi trường** như một sản phẩm nội bộ có người dùng, thay vì chỉ chạy script IaC và coi như hoàn tất.

### Telemetry cho workflow

- Request ID, environment ID, actor, owner team và profile.
- Policy decision ID, quota reservation ID và lý do từ chối.
- Thời gian từng bước: validation, waiting, reservation, provisioning, verification.
- Provider resource IDs và trạng thái observed.
- Retry count, partial failures, stuck runs và cleanup failures.
- Resource allocation, utilization, expiration, cost attribution.
- Link catalog, dashboard, runbook và incident.

### Nguồn sự thật theo thuộc tính

| Thuộc tính | Nguồn thường có thẩm quyền | IDP/catalog làm gì? |
| --- | --- | --- |
| Environment intent, TTL, owner | Environment API/control plane hoặc registry được quy định. | Quản lý contract và metadata logic. |
| Policy/authorization | IAM và policy engine có quyền thực thi. | Gắn quyết định và hướng xử lý. |
| Quota reserved/allocated | Quota controller và enforcement layer. | Hiển thị available/reserved/used đúng scope. |
| Resource thực tế | Cloud/provider/IaC reconciler, runtime. | Liên kết IDs, phát hiện drift và cleanup. |
| Deployment/health | CI/CD, runtime, monitoring. | Tóm tắt có nguồn và thời điểm, deep link. |
| Chi phí | Billing/cost platform. | Hiển thị chi phí/ước tính với độ trễ dữ liệu rõ. |

Không đánh dấu môi trường “healthy” khi monitoring chưa có dữ liệu. Nếu backend đang mất kết nối, hiển thị **Unknown/Stale/Unavailable** với source/time, không mặc định green.

### Hai độ tin cậy khác nhau

**Environment capability SLO** có thể đo tỷ lệ yêu cầu preview đủ điều kiện đạt Ready trong một ngưỡng thời gian. **Application SLO** đo chất lượng phục vụ của ứng dụng sử dụng environment đó. API provisioning hoạt động không chứng minh business behavior chính xác, và ứng dụng healthy không chứng minh workflow tạo môi trường mới đang tốt.

## 22. Các chỉ số đo tự phục vụ, cô lập và quota

Khi đưa capability vào IDP, cần đo **giá trị với developer**, **độ tin cậy backend** và **an toàn tài nguyên** cùng lúc.

| Chỉ số | Định nghĩa gợi ý | Điều cần phân biệt |
| --- | --- | --- |
| **Time to environment Ready** | Từ request hợp lệ tới khi điều kiện environment Ready đạt. | Tách queue, policy approval, capacity wait và provisioning. |
| **Self-service completion rate** | Tỷ lệ request thuộc profile được hỗ trợ hoàn tất không cần thao tác thủ công ngoài contract. | Có xử lý failed/canceled/abandoned trong mẫu số. |
| **First-time-right rate** | Tỷ lệ request đạt kết quả mà không phải sửa input/trạng thái nhiều lần. | Lỗi người dùng khác lỗi provider hoặc platform. |
| **Quota admission failure** | Tỷ lệ request bị từ chối bởi quota theo team/profile. | Phân biệt quota exhausted với capacity unavailable. |
| **Capacity utilization** | Requests/reservations so với capacity sẵn có, actual usage và headroom. | Tránh xem quota = khả năng cấp thực. |
| **Noisy-neighbor incidents** | Sự cố hiệu năng do tranh chấp tài nguyên shared target. | Cần dữ liệu chứng minh, không suy diễn từ việc cluster chung. |
| **Isolation violations** | Số sự kiện vượt boundary IAM/network/data được xác minh. | Không đánh đổi an toàn để tăng tốc. |
| **Ephemeral cleanup timeliness** | Tỷ lệ môi trường hết hạn được dọn trong mục tiêu. | Phải đối soát resources ngoài namespace. |
| **Orphaned resources** | Resource tồn tại nhưng thiếu environment/owner hợp lệ. | Phân biệt retention được duyệt với leak. |
| **Environment provisioning failure/stuck rate** | Tỷ lệ workflow lỗi hoặc mắc kẹt theo bước. | Policy rejection đúng không phải hệ thống lỗi. |
| **Developer satisfaction** | Mức dễ dùng, rõ trạng thái và quyền, số lần phải hỏi hỗ trợ. | Kết hợp telemetry với quan sát user. |
| **Cost per usable environment-hour** | Chi phí quy đổi theo thời gian môi trường usable. | Cần dữ liệu billing và phương pháp phân bổ nhất quán. |

### Ví dụ công thức quota utilization

Nếu một team có quota CPU request tổng **8 vCPU** và đang reserve/allocate **6 vCPU**, tỷ lệ phân bổ là:

\[
\text{Quota allocation ratio} = \frac{6}{8}\times100\%=75\%
\]

Đây **không phải CPU utilization thực tế**. Nếu application chỉ dùng trung bình 2 vCPU, thực tế sử dụng so với quota là 25%, nhưng việc giảm requests phải xét peak load, memory, latency và ảnh hưởng scheduling.

### Ví dụ đo cleanup

Giả sử có **100 preview environments** hết TTL trong một tuần và **94 môi trường** đã được xác nhận xóa sạch tất cả tài nguyên thuộc quyền kiểm soát trong thời hạn mục tiêu. **Cleanup timeliness** tương ứng là **94%** với mẫu số và tiêu chí đã nêu. Sáu trường hợp còn lại cần phân tích: shared resource được giữ hợp lệ, lỗi provider, thiếu owner hay quota ledger chưa đối soát?

Không nên báo 100% cleanup chỉ vì 100 namespace đã bị xóa nếu database, IP, snapshots hoặc credentials còn tồn tại.

## 23. Quota fairness, ưu tiên và cơ chế chống lạm dụng

Khi nhiều nhóm tự tạo môi trường đồng thời, nền tảng cần tránh việc một team chiếm toàn bộ tài nguyên trong lúc nhóm khác không thể kiểm thử.

### Các chính sách thường dùng

| Chính sách | Tác dụng | Đánh đổi |
| --- | --- | --- |
| **Per-team concurrency cap** | Tránh một team tạo hàng trăm preview. | Có thể làm nghẽn khi nhóm đông hoặc nhiều PR. |
| **Per-profile size limit** | Giữ từng environment trong gói kiểm soát. | Workload đặc thù cần đường ngoại lệ. |
| **Priority classes / scheduling** | Tăng khả năng phục vụ test quan trọng. | Phải tránh starvation và chiếm tài nguyên bất công. |
| **TTL và idle detection** | Thu hồi môi trường không còn giá trị. | Cần không xóa nhầm môi trường đang sử dụng. |
| **Rate limiting / admission queue** | Giảm burst gọi cloud/API và áp lực worker. | Làm tăng chờ khi nhu cầu tăng đột biến. |
| **Fair-share reservations** | Phân bổ có chủ đích theo team/project. | Cần số liệu nhu cầu và điều chỉnh định kỳ. |

Chính sách không nên biến thành game mà team cố khai thấp resource requests hoặc giấu resource ngoài IDP. Tạo **profile hợp lý, giải thích quota minh bạch và cung cấp đường xin thêm** thường thúc đẩy adoption tốt hơn chỉ chặn không có hướng dẫn.

### Khi capacity thật không đủ

Hãy trả về nguyên nhân cụ thể, chẳng hạn “quota team còn 2 vCPU nhưng target sandbox hiện không có node capacity phù hợp”. Có thể:

- Cho lựa chọn target khác nằm trong policy.
- Xếp hàng có trạng thái và cơ chế hủy.
- Gợi ý profile nhỏ hơn nếu workload chấp nhận.
- Lập lịch vào capacity window phù hợp.
- Chuyển tới quy trình tăng capacity có người chịu trách nhiệm.

Không nên hứa thời gian hoàn thành khi chưa có dữ liệu dự đoán đáng tin.

## 24. Khi nào nên tự động phê duyệt, khi nào cần người quyết định?

Một nguyên tắc là **phê duyệt theo rủi ro**, không theo tên công cụ hay cảm giác rằng “tài nguyên cloud luôn phải có ticket”.

| Yêu cầu | Cách xử lý gợi ý |
| --- | --- |
| Preview-small, synthetic data, quota còn, target sandbox | Tự động chấp thuận theo guardrails. |
| Thêm preview thứ sáu khi team limit = 5 | Từ chối có giải thích, gợi ý dọn/gia hạn quota có thời hạn. |
| Load test cần CPU lớn theo lịch | Kiểm tra capacity reservation, approval theo chính sách nếu cần. |
| Environment cần kết nối production network | Đánh giá security/network và rủi ro data access. |
| Environment dùng data production-derived nhạy cảm | Kiểm tra phân loại, quyền, phương pháp xử lý, retention và phê duyệt thích hợp. |
| Dedicated account với yêu cầu ngân sách cao | Quy trình quyết định chi phí và ownership. |
| Xóa môi trường chứa dữ liệu quan trọng | Kiểm tra backup, consumer, retention và authorization trước thao tác phá hủy. |

Khi cần approval, hệ thống vẫn nên cung cấp **trạng thái waiting-for-approval, người phụ trách, thông tin yêu cầu và bằng chứng**. Sau quyết định, workflow tiếp tục từ bước thích hợp, không bắt developer nhập lại toàn bộ thông tin.

**Guardrail phải được cưỡng chế ở backend/IAM/runtime**. UI ẩn lựa chọn chưa đủ nếu API hoặc machine identity vẫn có thể vượt chính sách.

## 25. Hành trình triển khai và đánh giá một pilot

Để triển khai mà không ôm quá nhiều rủi ro, một tổ chức có thể đi theo các cổng sau:

### Cổng A — Có nhu cầu đủ rõ

Quan sát một hành trình thật, ví dụ “tạo preview cho PR và chạy integration tests”. Ghi baseline: số ticket, thời gian chờ, lý do lỗi, chi phí và các môi trường bỏ quên.

### Cổng B — Có owner và contract

Chỉ định platform product/technical owner, nhóm dùng thử, người quyết định policy, owner data và kênh hỗ trợ. Định nghĩa profile đầu tiên: input/output, Ready conditions, isolation, quota, TTL, retry, cleanup và quyền.

### Cổng C — Cơ chế bảo vệ có hiệu lực

Thử actor không có quyền, quota exhausted, cross-team secret access, network egress trái phép và data classification không đạt. Phải có bằng chứng rằng backend thực thi ranh giới, không chỉ UI.

### Cổng D — Workflow chống được lỗi

Thử concurrent requests, duplicate events, cloud timeout, partial resource creation, failed cleanup, quota leak, retry và lost PR-close webhook. Đảm bảo ID/observability đủ để điều tra.

### Cổng E — Developer hoàn tất nhiệm vụ

Nhóm pilot tự tạo preview, deploy artifact, chạy tests, xem logs, cập nhật PR, xóa environment mà không cần kỹ sư platform làm hộ mọi bước. Ghi phản hồi về tài liệu, quyền và lỗi.

### Cổng F — Có bằng chứng mở rộng

So sánh lead time, completion, quota fairness, cleanup, support cost, isolation incidents và mức hài lòng. Khi đạt tiêu chí, mở thêm team/profile hoặc tích hợp sâu hơn với catalog và templates.

~~~mermaid
flowchart LR
    N["User journey + baseline"]
    C["Contract + owner + policy"]
    P["Safe provisioning + quotas"]
    T["Failure / security tests"]
    U["Pilot developer usage"]
    M{"Đạt outcome và guardrails?"}
    G["Mở rộng profile/teams"]
    F["Sửa contract hoặc giảm scope"]
    N --> C --> P --> T --> U --> M
    M -->|"Có"| G
    M -->|"Không"| F
    F -. "học từ feedback" .-> C
~~~

**Không có yêu cầu phải xây developer portal trước.** API, CLI hoặc Git-based workflow có thể là giao diện phù hợp nếu đáp ứng nhu cầu người dùng. Portal có ích khi việc khám phá profile, quota, status và support trở thành nút thắt.

## 26. Các anti-pattern dễ gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| **Self-service nghĩa là quota vô hạn.** | Chi phí và tranh chấp resource tăng không kiểm soát. | Profile, team quota, budget và TTL được công bố. |
| **Chỉ giới hạn namespace.** | Managed database, LB và IP vượt hạn mức; tài nguyên mồ côi. | Inventory và quota ở cloud/managed-service layer. |
| **Gọi shared namespace là fully isolated.** | Hiểu sai boundary và đe dọa bảo mật. | Mô tả isolation theo compute/network/IAM/data/failure domain. |
| **Cho tất cả preview dùng một production credential.** | Lộ dữ liệu và vượt quyền production. | Scoped workload identities, sandbox services và secret references. |
| **Kiểm quota chỉ ở portal.** | API/CI/direct cloud vẫn vượt giới hạn. | Admission tại backend và enforcement nơi có thẩm quyền. |
| **Check-then-create không có reservation.** | Race condition làm vượt aggregate quota. | Reservation atomic hoặc enforcement concurrency-safe. |
| **Quota và capacity gộp thành một lỗi.** | Người dùng điều chỉnh sai, platform khó tìm nguyên nhân. | Phân loại admission, capacity và provider errors. |
| **Accepted được coi là Ready.** | Developer chạy tests vào tài nguyên chưa sẵn sàng. | Verify conditions và công bố trạng thái theo bước. |
| **Retry tạo mới vô điều kiện.** | Nhiều resources và chi phí trùng sau timeout. | Stable IDs, idempotency và reconciliation. |
| **Xóa namespace rồi release quota.** | DB/snapshots/IP còn tồn tại ngoài namespace. | Xác minh cleanup theo resource inventory trước release. |
| **Không có TTL cho preview.** | Resource tồn tại mãi sau khi PR đóng. | TTL, lost-event reconciliation, gia hạn có giới hạn. |
| **Một profile cho mọi workload.** | Quá yếu cho performance test hoặc quá đắt cho PR preview. | Các profiles theo mục tiêu, rủi ro và dữ liệu. |
| **Đồng nhất quota utilization với actual utilization.** | Sai quyết định capacity và chi phí. | Đo cả reserved, allocated, observed và billed usage. |
| **Không có owner hoặc đường hỗ trợ.** | Khi workflow lỗi, developer bị chuyển giữa các đội. | Catalog ownership, runbooks, request ID và escalation. |
| **Mọi yêu cầu đều phải ticket dù đạt policy.** | Không giảm được phối hợp thủ công. | Phê duyệt theo rủi ro, tự động với yêu cầu chuẩn. |
| **Cleanup không có audit/data retention.** | Xóa nhầm dữ liệu hoặc bỏ qua nghĩa vụ lưu giữ. | Lifecycle contract và quyền xóa/khôi phục rõ. |

## 27. Bài tập tình huống: sáu nhóm cùng cần PR previews

Một doanh nghiệp có **sáu nhóm backend** dùng chung một sandbox Kubernetes cluster. Mỗi nhóm chạy trung bình ba PR previews đồng thời. Họ muốn một nút “Create preview” trong IDP. Platform team dự định cho mỗi preview **2 vCPU requests**, **4 GiB memory requests**, **20 GiB PVC** và một PostgreSQL managed instance nhỏ. Cluster hiện có giới hạn capacity; database managed có quota riêng từ cloud provider. Một số previews dùng nhầm secret của production và môi trường cũ thường còn tồn tại nhiều ngày sau khi PR đóng.

### Nhiệm vụ

1. **Mô hình:** xác định serviceId, environmentClass, environmentId, ownerTeam, targetProfile, resource bindings và deployment artifact.
2. **Isolation:** đề xuất boundary tối thiểu cho compute, network, identity, data, storage và failure domain. Nêu giới hạn của namespace isolation.
3. **Quota:** thiết kế per-preview max, per-team aggregate, concurrency cap, cloud DB quota và budget alerts. Giải thích vì sao quota không giống capacity.
4. **Race condition:** hai requests đồng thời khi team chỉ còn một slot phải xử lý reservation như thế nào?
5. **Security:** xử lý secrets production hiện đang bị dùng ở preview; lập bài test chứng minh không thể truy cập ngoài allowlist.
6. **Workflow:** phác thảo các bước từ PR creation đến environment Ready, tests và cleanup; nêu status/error message ở mỗi điểm quan trọng.
7. **Reliability:** nếu cloud database API timeout sau khi tạo tài nguyên, workflow phải làm gì để không tạo trùng?
8. **Cost/lifecycle:** thiết kế TTL, cleanup-on-PR-close, reconciliation và cách xác nhận không còn database/volume/IP bị bỏ quên.
9. **Exception:** có nhóm cần load test với 16 vCPU trong hai giờ; nên dùng cùng preview-small hay profile/reservation riêng?
10. **Measurement:** chọn các chỉ số provisioning lead time, self-service completion, capacity wait, cleanup timeliness, isolation incidents và developer satisfaction.

### Gợi ý phân tích nhu cầu tài nguyên

Nếu trung bình **18 previews đồng thời** (6 team × 3), với mỗi preview **2 vCPU requests**, tổng requests có thể là **36 vCPU** trước khi tính hệ thống nền và headroom. Tổng memory requests tương ứng **72 GiB**, storage requests **360 GiB** nếu mỗi preview giữ tối đa và không chia sẻ. Đây chỉ là **phép tính dự trù ở mức yêu cầu**, không phải cam kết capacity thực, không đại diện actual utilization và chưa bao gồm managed databases, LB, logs, network, CI và chi phí khác.

Nếu giới hạn hạ tầng không đáp ứng, giải pháp có thể gồm **giảm profile khi phù hợp, giới hạn số preview đồng thời, reservations, scale sandbox capacity hoặc thay đổi chiến lược kiểm thử**. Không nên lặng lẽ gỡ quota và hy vọng scheduler giải quyết mọi rủi ro.

### Một phương án khởi đầu

Triển khai **preview-small** trên sandbox được giới hạn với RBAC/network policy, synthetic fixtures, workload identity riêng, team quota và TTL ngắn; backend tự cấp quyền/nguồn lực qua contract, ghi stable resource IDs, có reconciliation và kiểm tra cleanup. Tách **loadtest-reserved** thành profile khác có capacity theo lịch. Đội platform sở hữu API/workflow và runtime capability; application team sở hữu test, artifact và dữ liệu logic của service; security/SRE tham gia guardrails, monitoring và ngoại lệ theo phạm vi đã định.

Không có một topology đúng cho mọi doanh nghiệp: nếu sandbox chia sẻ không đáp ứng threat model hoặc compliance, cần thiết kế boundary mạnh hơn trước khi mở self-service.

## 28. Checklist thiết kế trước khi phát hành capability

### Nhu cầu và hợp đồng

- [ ] Xác định đối tượng, hành trình, environment class và profile hỗ trợ.
- [ ] Định nghĩa owner, input, output, điều kiện Ready, status/error và đường hỗ trợ.
- [ ] Phân biệt environment provisioning với application deployment.
- [ ] Có API/CLI/portal hoặc Git workflow thuận tiện cho developer.

### Cô lập và chính sách

- [ ] Mô tả boundary compute, network, IAM, data, storage, control plane và failure domain.
- [ ] Có đánh giá data classification, resource access và target region.
- [ ] Cưỡng chế IAM, network, quota, admission và audit ở backend/nguồn có thẩm quyền.
- [ ] Có đường ngoại lệ hợp lệ với người chịu trách nhiệm và thời hạn.

### Quota và tài chính

- [ ] Có per-instance plans, per-team aggregates và concurrency/rate controls thích hợp.
- [ ] Phân biệt quota, actual utilization, capacity và budget.
- [ ] Admission xử lý race bằng reservation/serialization hoặc enforcement tương đương.
- [ ] Có quota ở các dịch vụ cloud và resource ngoài namespace.

### Vòng đời và vận hành

- [ ] Có idempotency, partial-failure handling và reconciliation.
- [ ] Có TTL, cleanup events, lost-event reconciliation và resource inventory.
- [ ] Release quota sau khi xác minh cleanup; không còn secrets/permissions có thể dùng.
- [ ] Gắn status, logs, metrics, owner và hỗ trợ vào service catalog.
- [ ] Đo provisioning time, completion, fairness, cleanup, violations và feedback.

Nếu một yêu cầu chưa đủ bảo đảm an toàn, có thể **giảm phạm vi** xuống môi trường thử nghiệm dữ liệu giả, dùng quota thấp hoặc giữ bước phê duyệt có kiểm soát trong pilot; không nên bỏ guardrails chỉ để tăng adoption.

## 29. Ghi nhớ

- **Cấp môi trường theo yêu cầu** là cung cấp một ngữ cảnh logic có owner, tài nguyên, identity, policy, trạng thái và vòng đời thông qua hợp đồng tự phục vụ, không chỉ chạy lệnh tạo namespace.
- **Isolation gồm nhiều chiều**: compute, network, IAM, dữ liệu, storage, control plane, chi phí và failure domain. Một label “isolated” hoặc một namespace không tự bảo đảm tất cả.
- **Environment profiles** giúp developer chọn đúng mức cô lập và quota mà không phải học toàn bộ cấu hình cloud; các rủi ro và giới hạn phải được công bố.
- **Quota, per-workload limits, capacity và budget khác nhau**. Quota là giới hạn phân bổ; capacity là khả năng thực thi; budget là kiểm soát chi phí có thể có độ trễ.
- **Admission phải chống race condition** bằng reservation hoặc enforcement an toàn khi đồng thời; quota của team cần xét tổng mọi environment instances.
- **Self-service phải có status, idempotency và xử lý thất bại một phần**. Accepted chưa phải Ready; retry không được tạo tài nguyên trùng.
- **TTL, cleanup và reconciliation là phần của provisioning**. Xóa namespace chưa đủ khi còn database, snapshots, IP hoặc credentials; quota chỉ release theo trạng thái được kiểm chứng.
- **Guardrails bảo vệ quyền và dữ liệu** ở API, IAM, cloud và runtime; approval theo rủi ro, không bắt mọi yêu cầu tiêu chuẩn đi ticket.
- **Đo cả giá trị và rủi ro**: lead time, tỷ lệ hoàn tất, quota fairness, cleanup, isolation, reliability, chi phí và trải nghiệm developer.

**Câu hỏi tự ôn tập:** Khi một team yêu cầu tạo đồng thời sáu preview environments nhưng quota chỉ cho phép năm, cluster đang thiếu capacity và hai request đến cùng lúc, IDP nên **xác thực quyền, giữ quota, thông báo trạng thái, lựa chọn phương án thay thế và thu hồi tài nguyên** như thế nào để vừa giữ self-service thuận tiện vừa không gây vượt hạn mức hoặc rò rỉ quyền?
