# Kịch bản di chuyển ngang và đánh cắp danh tính workload

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt thiết kế image, build, kiểm tra lỗ hổng, SBOM, phân phối qua registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Mô hình đe dọa.  
> **Trọng tâm của bài:** Mô hình hóa đường tấn công từ một workload ban đầu sang workload, dịch vụ hoặc mặt phẳng quản lý khác thông qua danh tính, credential, mạng và quyền được cấp. Đánh giá lớp kiểm soát có thể cắt từng bước của đường tấn công.

## 1. Bối cảnh: một container bị xâm nhập có thể đi xa đến đâu?

Hãy xét một ứng dụng `invoice-api` chạy trong Pod thuộc namespace `payments`. Ứng dụng nhận yêu cầu từ Internet, được cấp một tài khoản cơ sở dữ liệu để đọc hóa đơn và chạy bằng Kubernetes service account `invoice-api`. Trong một đợt kiểm thử, nhóm bảo mật phát hiện một lỗi xử lý dữ liệu đầu vào có thể cho phép thực thi lệnh trong tiến trình ứng dụng.

Có hai khả năng rất khác nhau:

- **Khả năng A:** Container chạy với quyền hạn chế, không tự mount token Kubernetes API, chỉ được kết nối tới DB cần thiết, credential DB chỉ đọc đúng dữ liệu, node được vá và hành vi bất thường được theo dõi. Sự cố vẫn nghiêm trọng nhưng có nhiều rào cản hạn chế hậu quả.
- **Khả năng B:** Container có token service account được cấp quyền đọc Secrets rộng, network egress cho phép truy cập nhiều dịch vụ, ứng dụng có credential chung với workload khác và node còn cấu hình đặc quyền không cần thiết. Một điểm vào ban đầu có thể tạo cơ hội tiếp tục sử dụng danh tính, lấy thông tin và tiếp cận tài nguyên khác.

Bảo mật container không chỉ hỏi “Pod có bị khai thác không?” mà còn hỏi:

1. Kẻ tấn công đã chiếm được **quyền của ai** trong môi trường nào?
2. Họ có thể **nhìn thấy hoặc sử dụng những credential nào**?
3. Credential đó được dịch vụ nào **chấp nhận để xác thực**, còn hiệu lực bao lâu và dùng cho audience nào?
4. Danh tính được xác thực có **quyền thực sự** làm gì trong hệ thống đích?
5. Đường mạng và policy nào cho phép hoặc từ chối kết nối?
6. Kiểm soát nào ngăn sự cố đi từ ứng dụng sang Pod khác, dữ liệu, node hoặc toàn cụm?

Đây chính là phạm vi của bài học về **di chuyển ngang** (*lateral movement*) và **đánh cắp danh tính workload** (*workload identity theft*) trong threat modeling.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **điểm xâm nhập**, **chiếm quyền tiến trình**, **đánh cắp credential**, **di chuyển ngang**, **nâng quyền**, **lấy dữ liệu** và **duy trì quyền truy cập**.
- Nhận diện Kubernetes service account, token, workload identity trên cloud, mTLS/service mesh identity, API key, DB credential và những đường chúng có thể bị lạm dụng.
- Vẽ **attack path** có điều kiện rõ ràng từ Pod ban đầu tới tài nguyên đích; tránh kết luận “chiếm một Pod = chiếm cả cụm”.
- Đánh giá RBAC, NetworkPolicy, admission policy, cấu hình container, secrets, node, registry và runtime telemetry như các lớp phòng vệ.
- Chọn biện pháp kiểm soát, bằng chứng phát hiện và cách ứng phó tương ứng với từng bước trong đường tấn công.
- Thực hiện một bài rà soát cấu hình **chỉ đọc** và xây bảng nguy cơ có thể dùng trong cuộc họp thiết kế bảo mật.

## 2. Các khái niệm và ranh giới cần phân biệt

### 2.1. Di chuyển ngang (lateral movement) là gì?

**Di chuyển ngang** xảy ra khi một tác nhân sau khi có quyền truy cập ở một vị trí sử dụng quyền, quan hệ tin cậy, credential hoặc kênh kết nối để tiếp cận tài nguyên khác mà ban đầu họ chưa kiểm soát.

Ví dụ ở cấp phòng thủ:

- Từ một tiến trình API đã bị chiếm → gọi một dịch vụ nội bộ bằng token mà ứng dụng đang sở hữu.
- Từ Pod A → sử dụng thông tin truy cập DB dùng chung để tác động dữ liệu của Pod B.
- Từ service account của Pod A → gọi Kubernetes API và đọc một tài nguyên không cần thiết cho ứng dụng, **nếu RBAC cho phép**.
- Từ một workload có quyền truy cập secret → lấy credential cloud có phạm vi rộng và tương tác với tài nguyên cloud được cấp quyền.
- Từ container có đường truy cập host quá rộng → cố ảnh hưởng các workload cùng node.

**Di chuyển ngang không đồng nghĩa nâng quyền.** Một danh tính có thể di chuyển sang hệ thống khác mà vẫn giữ cùng mức quyền ở một hệ thống riêng biệt. Ngược lại, việc được cấp quyền rộng hơn trên chính hệ thống đích là **nâng quyền**. Một đường tấn công có thể chứa cả hai.

### 2.2. “Đánh cắp danh tính workload” có nghĩa gì?

**Workload identity** là danh tính dùng để ứng dụng, Pod hoặc dịch vụ xác thực với hệ thống khác. Nó có thể được chứng minh bằng **bearer token**, khóa/chứng chỉ, thông tin định danh do nền tảng cấp, hoặc cơ chế liên kết danh tính (*federation*).

Các hình thức thông dụng:

| Dạng danh tính | Thường dùng để làm gì? | Rủi ro khi bị lộ/lạm dụng |
|---|---|---|
| Kubernetes service account + token | Gọi Kubernetes API theo RBAC và audience phù hợp | Lệnh API dưới danh tính Pod, giới hạn bởi token và quyền API |
| Cloud workload identity (OIDC federation, role/managed identity) | Nhận token/credential ngắn hạn để gọi cloud API | Lạm dụng quyền cloud tương ứng khi cơ chế xác thực chấp nhận |
| Chứng chỉ mTLS / service mesh identity | Xác thực workload với workload khác | Kết nối dưới danh tính dịch vụ, trong phạm vi certificate/policy |
| DB username/password hoặc DB token | Truy cập database | Đọc/ghi/xóa dữ liệu theo DB role, không phụ thuộc trực tiếp Kubernetes RBAC |
| API key, OAuth client credential | Gọi dịch vụ nội bộ/bên ngoài | Sử dụng API theo scope và điều kiện hiệu lực của credential |
| Registry credential | Pull hoặc push image | Đọc artifact, thay artifact hoặc chuỗi cung ứng nếu được cấp quyền push |
| CI/CD runner identity | Build, ký, publish hoặc triển khai | Có thể ảnh hưởng nhiều workload thông qua artifact và pipeline |

Không phải credential nào được sao chép cũng dùng được trong mọi ngữ cảnh. Dịch vụ đích phải **tin issuer**, kiểm tra audience, thời hạn, chữ ký và các thuộc tính liên quan. Sau xác thực còn một bước độc lập: **ủy quyền** (*authorization*).

### 2.3. Phân biệt bốn tình trạng bảo mật

| Tình trạng | Điều đã biết | Điều chưa được phép tự suy ra |
|---|---|---|
| Ứng dụng bị RCE | Đối phương có thể thực thi mã trong ngữ cảnh tiến trình bị ảnh hưởng | Chưa chứng minh có token, quyền Kubernetes, hay quyền node |
| Credential có dấu hiệu bị lộ | Dữ liệu chứng thực có thể nằm ngoài phạm vi tin cậy ban đầu | Chưa chứng minh token còn hợp lệ hoặc đã được sử dụng |
| API audit ghi nhận thao tác dưới service account | Danh tính đó đã được dùng cho một yêu cầu API | Chưa chắc thao tác thành công; cần xem response/authorization |
| Node có dấu hiệu bị chiếm | Ranh giới host có thể đã bị vượt qua | Chưa mặc nhiên có quyền control plane/toàn cụm; phải điều tra bằng chứng |

Một báo cáo threat model tốt luôn tách **điều kiện tiên quyết**, **khả năng xảy ra**, **quan sát thực tế** và **hậu quả nếu kiểm soát thất bại**.

## 3. Kiến trúc mẫu cho bài học

Xét hệ thống dịch vụ xử lý hóa đơn:

- `public-gateway` nhận lưu lượng HTTP từ bên ngoài.
- `invoice-api` chạy trong namespace `payments`, gọi `invoice-db`.
- `report-worker` chạy trong namespace `analytics` và lấy dữ liệu tổng hợp qua API riêng.
- `notification-service` chạy trong namespace `communications`.
- Cluster có Kubernetes API server, các worker node, hệ thống cấp secrets, registry và CI/CD.
- Một số workload dùng cloud workload identity để gọi object storage; một số workload dùng database credential riêng.

```mermaid
flowchart LR
    EXT["Client Internet"] --> GW["public-gateway"]
    GW --> API["Pod invoice-api<br/>SA: payments/invoice-api"]
    API --> DB[("invoice-db")]
    API -->|"API nội bộ nếu được phép"| RPT["Pod report-worker<br/>SA: analytics/report-worker"]
    RPT --> STORAGE[("Object storage / cloud API")]
    API -. "Token/K8s API nếu có" .-> KAPI["Kubernetes API<br/>Authentication + RBAC"]
    RPT -. "Cloud workload identity nếu có" .-> IAM["Cloud token / identity service"]
    IAM --> STORAGE
    CI["CI + image registry"] --> API
    CI --> RPT
```

**Ranh giới cần đánh dấu trên sơ đồ:**

1. **Internet → gateway/API:** dữ liệu không tin cậy đi vào logic nghiệp vụ.
2. **API → filesystem/credential của Pod:** tiến trình có thể đọc gì trong container?
3. **Pod → Kubernetes API:** token có tồn tại, còn hiệu lực và có quyền nào?
4. **Pod → dịch vụ nội bộ/DB:** network và quyền của dịch vụ đích có cho phép?
5. **Pod → cloud identity endpoint/cloud API:** cơ chế federation/metadata/token exchange tin những danh tính nào?
6. **Container → node:** mounts, capabilities, runtime socket, host namespace và kernel có làm yếu cô lập?
7. **CI/registry → workload:** một image bị thay đổi có thể đưa mã không mong muốn vào Pod khi được triển khai.

Bài học tập trung vào những đường sử dụng **danh tính và quan hệ tin cậy**, bởi đó là cách sự cố có thể lan ngay cả khi container không thoát khỏi namespace/kernel isolation.

## 4. Chuỗi tấn công: từ điểm đặt chân ban đầu đến mục tiêu khác

Một mô hình phòng thủ hữu ích chia đường tấn công thành những **bước có điều kiện**:

```mermaid
flowchart TB
    ENTRY["Điểm xâm nhập: lỗi ứng dụng / image giả mạo / cấu hình sai"]
    EXEC["Thực thi trong ngữ cảnh workload"]
    DISC["Xác định danh tính, credential và đích có thể truy cập"]
    ACCESS{"Có credential hợp lệ, quyền và đường mạng?"}
    LATERAL["Truy cập dịch vụ/API/tài nguyên khác bằng danh tính đó"]
    DENY["Một hoặc nhiều lớp kiểm soát chặn đường đi"]
    IMPACT["Tác động: lộ dữ liệu, thay đổi tài nguyên hoặc mở rộng phạm vi"]
    DETECT["Phát hiện + cô lập + thu hồi credential + khắc phục"]
    ENTRY --> EXEC
    EXEC --> DISC
    DISC --> ACCESS
    ACCESS -->|"Có"| LATERAL
    ACCESS -->|"Không"| DENY
    LATERAL --> IMPACT
    EXEC -. "Telemetry" .-> DETECT
    LATERAL -. "Audit/network logs" .-> DETECT
```

### 4.1. Giai đoạn 1 — Điểm xâm nhập

Nguồn thường gặp:

- Ứng dụng có lỗi RCE, injection, xử lý file/parser không an toàn, SSRF hoặc sai kiểm soát truy cập.
- Image chứa dependency độc hại hay mã không mong muốn do chuỗi cung ứng bị ảnh hưởng.
- Developer/debug endpoint cho phép chạy chức năng không cần thiết ở production.
- Credential cho dịch vụ đầu vào bị lộ hoặc bị cấp nhầm.

**Kiểm soát:** secure coding, authorization, review, test, SAST/SCA, kiểm tra image, xác minh registry/digest/provenance và chính sách phát hành.

### 4.2. Giai đoạn 2 — Quyền trong tiến trình và Pod

Sau khi chiếm một tiến trình, tác nhân có thể tương tác với **những gì tiến trình được phép dùng**: file, biến môi trường, mounted volumes, socket, network, secrets và API client.

**Điểm quyết định:** container có chạy non-root, drop capabilities, seccomp/MAC, read-only rootfs, mount tối thiểu và service account phù hợp không?

Bảo mật tại bước này hạn chế cả đường tới credential lẫn cơ hội tác động lên node.

### 4.3. Giai đoạn 3 — Sử dụng danh tính ở đích khác

Việc chuyển sang tài nguyên khác chỉ thành công khi có nhiều điều kiện cùng đúng:

- Credential có thể sử dụng và chưa hết hạn hoặc bị thu hồi.
- Dịch vụ đích chấp nhận issuer/audience/chứng chỉ/token.
- Danh tính được **ủy quyền** thực hiện thao tác.
- Kết nối tới đích được phép và điều kiện thiết lập phiên đáp ứng.
- Không có policy hoặc kiểm soát phía dịch vụ đích chặn yêu cầu.

Trong Kubernetes, một bearer token service account hợp lệ chứng thực danh tính service account; **RBAC vẫn quyết định** được làm gì. Token không biến tiến trình thành cluster-admin nếu không có cấu hình quyền tương ứng.

### 4.4. Giai đoạn 4 — Hậu quả và phát hiện

Tác động có thể bao gồm:

- Đọc dữ liệu có độ nhạy cao, tạo truy vấn hoặc thay đổi dữ liệu ngoài mục đích ban đầu.
- Gọi API dịch vụ khác bằng danh tính đã bị lợi dụng.
- Đọc/tạo/sửa tài nguyên Kubernetes, chỉ khi policy cho phép.
- Lạm dụng cloud API, storage hoặc queue theo phạm vi cloud role.
- Phá hoại hoạt động, gây gián đoạn hoặc duy trì quyền truy cập qua credential còn hiệu lực.

Đừng vẽ chuỗi “có token → chiếm toàn cụm” mà không ghi rõ điều kiện về **audience, RBAC, network, admission và quyền ở đích**.

## 5. Kịch bản A: đánh cắp Kubernetes service account token

### 5.1. Service account token là gì?

Trong Kubernetes, **service account** là danh tính mà workload có thể dùng để gọi Kubernetes API. Nhiều Pod được cấu hình để tự động mount token vào filesystem của container. Các phiên bản Kubernetes hiện đại thường sử dụng **projected service account token** có thời hạn, audience và liên kết với đối tượng như Pod; kubelet hỗ trợ thay token khi cần.

Một token service account có đặc tính **bearer**: bên nào sở hữu token hợp lệ có thể trình nó cho dịch vụ chấp nhận, trong phạm vi điều kiện token và quyền hiện có. Việc token **bound to Pod** thường giúp kiểm tra tính hợp lệ gắn với đối tượng/vòng đời; điều đó không tự ràng buộc người trình token phải thực sự chạy từ bên trong chính Pod ấy.

Vì vậy:

- Giới hạn lifetime, audience và liên kết với Pod giúp **giảm cửa sổ và phạm vi lạm dụng**.
- Nếu token bị sao chép trong khoảng còn hợp lệ và dịch vụ chấp nhận, token vẫn có thể bị trình từ ngữ cảnh không mong đợi.
- Xóa Pod hoặc thay service account có thể tác động tính hợp lệ của bound token, nhưng hiệu lực thực tế còn phụ thuộc cơ chế kiểm chứng, bộ nhớ đệm, dịch vụ đích và tình trạng token; trong ứng phó sự cố phải kiểm chứng và **không chỉ trông chờ vào việc xóa Pod**.
- Kubernetes API server luôn còn bước **authorization**; nếu không có quyền tương ứng, yêu cầu sẽ bị từ chối.

### 5.2. Đường tấn công giả định

Giả sử ứng dụng `invoice-api` bị RCE. Pod có token service account. RoleBinding không phù hợp cấp quyền `get`/`list` đối với Secrets trong namespace.

```mermaid
flowchart TB
    RCE["RCE trong invoice-api"]
    TOK{"Token K8s API có sẵn, còn hợp lệ?"}
    API{"API chấp nhận audience và danh tính?"}
    RBAC{"RBAC cho đọc Secrets?"}
    SECRET["Có nguy cơ đọc Secret được phép"]
    BLOCK["Đường truy cập bị chặn tại lớp kiểm soát"]
    USE["Có thể tìm thấy credential khác trong Secret"]
    TARGET{"Credential đích còn hợp lệ và có quyền?"}
    MOVE["Nguy cơ truy cập dịch vụ khác"]
    RCE --> TOK
    TOK -->|"Không"| BLOCK
    TOK -->|"Có"| API
    API -->|"Không"| BLOCK
    API -->|"Có"| RBAC
    RBAC -->|"Không"| BLOCK
    RBAC -->|"Có"| SECRET
    SECRET --> USE
    USE --> TARGET
    TARGET -->|"Không"| BLOCK
    TARGET -->|"Có"| MOVE
```

Trong threat model, đường đi gồm **nhiều chặng độc lập**:

1. Lỗi ứng dụng tạo điểm xâm nhập.
2. Token có thể bị tiếp cận trong ngữ cảnh tiến trình.
3. Kubernetes API xác thực danh tính, kiểm tra token.
4. RBAC quyết định khả năng đọc từng loại tài nguyên.
5. Nếu truy cập được Secret, giá trị bên trong có thể là credential của dịch vụ khác.
6. Nếu credential thứ hai hợp lệ và có quyền, có thể xuất hiện đường di chuyển ngang.

**Cách cắt đường đi:** sửa RCE; tắt automount token cho ứng dụng không cần Kubernetes API; giảm RBAC; thu hẹp secret usage; bảo vệ mạng; giám sát bất thường trên API và các dịch vụ đích.

### 5.3. Những quyền Kubernetes phải được review kỹ

| Quyền hoặc khả năng | Vì sao đáng chú ý trong threat model? | Kiểm soát đề xuất |
|---|---|---|
| `get/list/watch secrets` | Có thể tiếp cận credential nhạy cảm trong phạm vi quyền | Chỉ cho controller thực sự cần; hạn theo namespace/resource khi khả thi |
| `create/update/patch deployments` | Có thể thay hành vi workload, image hoặc cấu hình | RBAC tối thiểu, admission image/Pod policy, audit thay đổi |
| `create pods` | Có thể khởi chạy workload mới; tác động phụ thuộc policy admission, mount, service account và scheduling | Kiểm soát quyền tạo Pod và admission; hạn chế service account có thể sử dụng |
| `create pods/exec`, `pods/attach` | Có thể tương tác tiến trình trong Pod khác thuộc phạm vi quyền | Hạn chế quyền debug/exec ở production và ghi audit |
| `create serviceaccounts/token` | Có thể yêu cầu phát hành token cho danh tính mục tiêu theo phạm vi quyền | Chỉ cấp cho chủ thể thực sự cần; audit TokenRequest |
| `bind`, `escalate`, `impersonate` | Có thể mở những hướng lạm dụng quyền RBAC nếu cấp quá rộng | Giới hạn rất chặt các verbs nhạy cảm |
| `create/update rolebindings` hoặc `clusterrolebindings` | Có thể thay quan hệ ủy quyền trong giới hạn các quy tắc RBAC hiện hành | Review phân quyền, admission/audit, tách nhiệm vụ |
| `get pods/log` | Có thể đọc log chứa thông tin hoạt động, đôi khi có secrets do ứng dụng log sai | Redact log, hạn quyền xem log, tránh ghi secrets |

**Lưu ý quan trọng:** Có quyền `create pods` **không tự động** đồng nghĩa chiếm node. Khả năng ảnh hưởng đến host còn tùy admission policy, security context, host mounts, service account được chọn, node và các kiểm soát khác.

### 5.4. Namespace không giải quyết vấn đề này một mình

Kubernetes namespace giúp phân nhóm tài nguyên API và tổ chức một số quyền/chính sách. Nó **không phải một kernel riêng** và **không tự chặn network giữa các namespace**.

- Một **RoleBinding** trong namespace có thể cấp quyền trên tài nguyên namespace đó cho một subject.
- **ClusterRole** mô tả tập quyền; khi được gắn qua RoleBinding, quyền của các tài nguyên namespace vẫn nằm trong namespace của RoleBinding.
- **ClusterRoleBinding** có thể cấp quyền ở phạm vi toàn cụm theo vai trò và loại tài nguyên.
- Việc các Pod nằm ở những namespace khác nhau **không loại trừ** nguy cơ dùng chung DB credential, bucket, queue hay cluster-scoped quyền.

Chỉ đọc tên namespace hoặc tên service account không đủ để suy ra phạm vi quyền; phải kiểm tra Role/ClusterRole và binding thực tế.

## 6. Kịch bản B: lạm dụng cloud workload identity

Trong hệ thống cloud, Pod có thể nhận quyền gọi object storage, secret manager, message queue hoặc database thông qua:

- Credential tĩnh được gắn dưới dạng secret.
- Token hoặc credential tạm do **cloud workload identity** cung cấp.
- Cơ chế **OIDC federation** từ Kubernetes service account/token sang danh tính cloud.
- Cơ chế metadata/identity endpoint do môi trường cung cấp, tùy nhà cung cấp và cấu hình.

**Cloud workload identity là một quan hệ tin cậy riêng với Kubernetes RBAC.** Một Pod không có quyền đọc Kubernetes Secrets vẫn có thể có quyền truy cập bucket cloud nếu đã được cloud IAM cho phép.

### 6.1. Đường tấn công giả định

```mermaid
flowchart LR
    P["Tiến trình trong Pod bị chiếm"]
    ID["Danh tính / credential cloud mà Pod sử dụng"]
    CHECK{"Issuer, audience, điều kiện trust và thời hạn hợp lệ?"}
    IAM{"Cloud IAM cho phép thao tác?"}
    DATA[("Object storage / queue / secret manager")]
    BLOCK["Đường đi bị từ chối"]
    P --> ID
    ID --> CHECK
    CHECK -->|"Không"| BLOCK
    CHECK -->|"Có"| IAM
    IAM -->|"Không"| BLOCK
    IAM -->|"Có"| DATA
```

Hậu quả phụ thuộc **cloud role** chứ không chỉ các quyền của Pod trên Kubernetes API. Chẳng hạn, một ứng dụng chỉ cần ghi một prefix trong bucket nhưng cloud role được cấp quyền đọc toàn bucket sẽ tăng phạm vi ảnh hưởng khi credential bị lạm dụng.

### 6.2. Các giả định cần xác minh

1. Cơ chế identity cloud nào đang được dùng: federated token, metadata endpoint hay credential tĩnh?
2. Danh tính Kubernetes nào được ánh xạ sang cloud role nào?
3. Quy tắc trust ràng buộc với issuer, audience, namespace/service account, subject hoặc thuộc tính gì?
4. Quyền cloud IAM giới hạn resource/action đến đâu?
5. Token/credential có thời hạn sống và cơ chế rotation/revocation nào?
6. Workload khác trong cùng node/namespace có thể tiếp cận identity endpoint hoặc material được mount không?
7. Cloud audit ghi nhận danh tính, nguồn, hành động và resource như thế nào?

Những câu hỏi này phải được trả lời theo nền tảng thực tế. **Không giả định mọi cloud provider, identity federation hay metadata service hoạt động giống nhau.**

### 6.3. Phòng vệ phù hợp

- Ưu tiên credential **ngắn hạn và có phạm vi** khi nền tảng hỗ trợ; tránh khóa cloud tĩnh nhúng vào image/manifest/log.
- Thiết lập trust policy theo workload cụ thể; không cho phép nhiều service account không liên quan cùng nhận cloud role có quyền rộng.
- Giảm resource/action của cloud role, tách đọc/ghi/quản trị.
- Kiểm soát quyền truy cập metadata/identity endpoint theo cơ chế của nền tảng và phân đoạn network thích hợp.
- Bảo vệ projected token, volume, process và quyền đọc file; test việc injection token vào workload.
- Dùng cloud audit log để phát hiện hành động khác thường và kiểm chứng hiệu quả thu hồi.
- Khi nghi ngờ lộ, thu hồi quyền hoặc credential đúng loại, kiểm tra các phiên/credential tạm còn hiệu lực và tài nguyên đã bị truy cập.

Tắt `automountServiceAccountToken` hữu ích khi Pod **không cần** token Kubernetes API, nhưng workload identity liên kết cloud có thể **cần một projected token dành cho audience cloud** theo cấu hình của nhà cung cấp. Không nên vô hiệu hóa tùy tiện mà không hiểu đường xác thực thực tế.

## 7. Kịch bản C: di chuyển ngang bằng credential ứng dụng và danh tính dịch vụ

Không phải mọi đường di chuyển ngang đều thông qua Kubernetes API.

Ví dụ, `invoice-api` và `report-worker` sử dụng chung một mật khẩu DB để “dễ quản lý”. Cả hai có thể kết nối tới database ở cùng network. Nếu credential của `invoice-api` bị lộ, danh tính đó có thể cấp quyền dữ liệu vượt quá nhiệm vụ API.

### 7.1. Ba đường thường gặp

| Đường | Điều kiện tiên quyết | Hậu quả có thể xảy ra | Cách giảm rủi ro |
|---|---|---|---|
| Dùng chung DB credential | Credential bị lộ, DB có thể truy cập, DB role rộng | Đọc/sửa dữ liệu của dịch vụ khác | DB user riêng, least privilege theo schema/role, network và audit |
| API key chung giữa microservices | Token được dịch vụ đích tin cậy, scope rộng | Gọi API dưới danh tính dịch vụ có quyền nhiều hơn | Mỗi workload có identity riêng, scope/audience chặt, rotation và authz đích |
| Chứng chỉ/khóa mTLS bị lộ | Khóa có thể sử dụng; cert còn hiệu lực; đích tin issuer | Thiết lập kết nối dưới danh tính đã bị lạm dụng | Hạn chế key exposure, cấp phát động, rotate/revoke, policy theo danh tính |

### 7.2. mTLS làm gì và không làm gì?

**Mutual TLS** giúp hai đầu kết nối xác thực chứng chỉ của nhau và bảo vệ dữ liệu trên đường truyền. Trong service mesh, chính sách có thể ràng buộc danh tính workload với việc gọi dịch vụ.

Nhưng mTLS **không tự quyết định quyền nghiệp vụ**. Một kết nối có chứng chỉ hợp lệ vẫn cần kiểm soát “dịch vụ này được đọc loại hóa đơn nào?”. Nếu khóa/chứng chỉ hoặc môi trường sử dụng danh tính bị chiếm, mTLS có thể xác thực **một chủ thể mà kẻ tấn công đang lợi dụng**.

Giảm thiểu gồm:

- Danh tính riêng cho từng workload/service, tránh dùng chung khóa.
- Thời hạn chứng chỉ phù hợp, quản lý rotation và thu hồi theo nền tảng.
- Authorization policy theo danh tính nguồn và hành động/đích.
- Không gắn private key không cần thiết vào image hoặc volume chia sẻ.
- Ghi log cho thay đổi certificate identity, các kết nối bất thường và quyền dịch vụ đích.

### 7.3. Secrets không chỉ là file `Secret` của Kubernetes

Credential có thể xuất hiện qua:

- Environment variables.
- Mounted files hoặc CSI/secret store.
- Kết quả gọi identity provider/metadata endpoint.
- Cache trong tiến trình hoặc sidecar.
- Log, debug dump, crash report, CI artifact hoặc image layer do cấu hình sai.
- Shared volume được nhiều container/Pod sử dụng.

Khi đánh giá, cần xác định **vị trí credential xuất hiện, quyền đọc thực tế, vòng đời và kịch bản lộ**. Kubernetes Secret sử dụng mã hóa base64 cho trường dữ liệu khi biểu diễn; **base64 không phải mã hóa bảo mật**. Bảo vệ Secret còn cần RBAC, encryption at rest nếu nền tảng hỗ trợ/được cấu hình, kiểm soát audit và bảo vệ đường vận chuyển.

## 8. Kịch bản D: từ workload tới node hoặc runtime

Một số đường di chuyển ngang bắt đầu từ **đặc quyền trên host**, không cần đánh cắp Kubernetes API token.

Các cấu hình cần đặc biệt chú ý:

- Container chạy `privileged`.
- Có quyền truy cập Linux capability mạnh không cần thiết.
- Mount đường dẫn host quan trọng bằng `hostPath` hoặc mount socket runtime có đặc quyền.
- Dùng `hostPID`/`hostNetwork` ngoài yêu cầu.
- Kubelet, container runtime hoặc kernel tồn tại lỗ hổng có điều kiện khai thác phù hợp.
- Credential node hoặc cơ chế quản trị host bị lộ.

### 8.1. Phân tích phạm vi ảnh hưởng

Nếu một tiến trình bị chiếm trong container nhưng **chưa có bằng chứng vượt container**, điều tra đầu tiên tập trung Pod, danh tính, volume và network của nó.

Nếu có **dấu hiệu tiếp cận thành công tài nguyên node** hoặc khai thác kernel/runtime, cần mở rộng sang:

1. Những Pod đang hoặc đã chạy trên node trong khoảng thời gian liên quan.
2. Volumes, secrets và credential khả dụng tại node.
3. Hoạt động kubelet, runtime, host process, filesystem và network.
4. Những lời gọi control plane dưới danh tính node hoặc danh tính khác có thể bị lộ.
5. Tính toàn vẹn node và yêu cầu thay node/khôi phục từ baseline tin cậy.

**Node compromise không tự động đồng nghĩa cluster compromise**, nhưng làm tăng số đối tượng cần điều tra. Cần bằng chứng để xác định liệu control plane, workload khác hoặc credential diện rộng đã bị tác động hay chưa.

### 8.2. Phòng vệ theo lớp

- Hạn chế đặc quyền container: non-root, drop capabilities, chặn privilege escalation, seccomp và MAC khi áp dụng.
- Không mount runtime socket, thiết bị hoặc hostPath nhạy cảm cho workload thông thường.
- Cập nhật kernel, kubelet, runtime và thành phần networking/storage của node.
- Phân tách node pool hoặc runtime sandbox cho workload ít tin cậy theo threat model.
- Giới hạn quyền node và IAM; tránh credential dài hạn không cần thiết.
- Theo dõi event/process/network trên node, thay đổi Pod spec và dấu hiệu truy cập tài nguyên host.

## 9. Dựng threat model từng bước

Một threat model tốt phải dẫn đến quyết định cụ thể về **quyền, cấu hình và quan sát**, không chỉ là danh sách thuật ngữ tấn công.

### Bước 1 — Chọn phạm vi và tài sản

Với ví dụ `invoice-api`, tài sản cần bảo vệ gồm:

- Dữ liệu hóa đơn, khóa xác thực người dùng, DB credential.
- Service account token và RBAC của Pod.
- Cloud role/bucket nếu ứng dụng sử dụng.
- Các secret của namespace, log và volume.
- Node và workload cùng node.
- Tính toàn vẹn image, build/pipeline và registry.

Ghi rõ **tài sản nào nhạy cảm nhất** và **ai chịu trách nhiệm**.

### Bước 2 — Vẽ luồng dữ liệu và ranh giới tin cậy

Mỗi mũi tên trên sơ đồ phải có thông tin:

- Ai gọi ai?
- Kết nối bằng protocol/port nào?
- Xác thực bằng credential/identity gì?
- Quyền của danh tính ở đích?
- Có policy network hoặc admission ảnh hưởng không?
- Có chứa dữ liệu nhạy cảm hay truyền token không?

Không mặc định “cùng namespace nên tin cậy” hay “khác namespace nên bị chặn”.

### Bước 3 — Chọn điểm xâm nhập hợp lý

Đưa vào các đầu vào và điều kiện có khả năng xảy ra:

- Endpoint công khai, upload parser hoặc kết nối đến hệ thống ngoài.
- Dependency/image có nguồn chưa được xác minh.
- Debug interface/CI credential lộ.
- Container chạy với cấu hình quá rộng.
- Các dịch vụ nội bộ tin tưởng credential dùng chung.

Điểm xâm nhập là **giả định phục vụ đánh giá**, không phải kết luận có lỗ hổng thực tế.

### Bước 4 — Liệt kê các quyền có thể bị lợi dụng

Lập bảng **Principal → Credential → Destination → Permitted action → Exposure path**:

| Chủ thể | Credential/định danh | Đích | Quyền cần có thực tế | Nơi có thể lộ |
|---|---|---|---|---|
| `payments/invoice-api` | K8s SA projected token nếu được mount | Kubernetes API | Ví dụ: đọc một ConfigMap đã định danh | Mounted token / tiến trình |
| `invoice-api` | DB credential | `invoice-db` | Đọc/ghi đúng bảng phục vụ nghiệp vụ | Secret volume / app memory |
| `analytics/report-worker` | Cloud workload identity | Object storage | Chỉ đọc prefix báo cáo | Identity binding/token |
| `notifications/sender` | API key | Notification provider | Chỉ gửi thông báo theo scope | Secret manager / app |
| CI publisher | Registry token | Registry | Push đúng repository | Pipeline credential |

Nếu hai dịch vụ dùng chung credential, đó là **liên kết tin cậy cần được giải thích**. Đặt câu hỏi liệu có thể tách danh tính để giảm phạm vi sự cố không.

### Bước 5 — Mô hình hóa đường tấn công có điều kiện

Một attack path nên ghi rõ:

| Bước | Điều kiện phải đúng | Bằng chứng cần kiểm tra | Kiểm soát cắt đường đi |
|---|---|---|---|
| Có thực thi trong Pod A | Lỗi ứng dụng hoặc artifact bị chiếm | Logs, code, image provenance, telemetry | Sửa code, pipeline integrity, runtime restrictions |
| Tiếp cận credential | Credential có mặt/đọc được trong ngữ cảnh bị chiếm | Pod spec, mount, runtime config, secret inventory | Không mount khi không cần, chia nhỏ secret, hạn quyền |
| Trình credential tới đích | Token còn hiệu lực, đúng audience/issuer; đường mạng khả dụng | Token policy metadata, API/network telemetry | Short lifetime, audience, egress restriction |
| Được quyền ở đích | RBAC/IAM/DB/API authorization cho phép | RBAC bindings, IAM policies, DB roles | Least privilege, authz theo resource |
| Tác động tài nguyên khác | Dịch vụ cho phép thao tác và không có kiểm soát độc lập khác | API audit, DB logs, cloud audit | Admission, resource constraints, service-level controls |
| Duy trì/quay lại | Credential/quan hệ tin cậy còn khả dụng hoặc artifact rủi ro được tái triển khai | CI/registry audit, deployment, token lifecycle | Thu hồi, rotate, rebuild, kiểm soát release |

Nếu một điều kiện chưa được kiểm chứng, đánh dấu **UNKNOWN** và ghi người chịu trách nhiệm xác minh. Không điền “PASS” chỉ vì chưa thấy sự cố.

### Bước 6 — Chọn biện pháp và khả năng phát hiện

Với mỗi đường tấn công ưu tiên, chọn:

- **Phòng ngừa:** sửa lỗi gốc, giảm quyền, loại bỏ credential không cần, cô lập mạng, policy.
- **Giảm hậu quả:** resource-scope, identity-scope, node isolation, token expiry, quotas.
- **Phát hiện:** API audit, cloud audit, DB audit, telemetry process/network, đối chiếu với baseline.
- **Ứng phó:** cách vô hiệu hóa danh tính/credential, cô lập workload, bảo toàn bằng chứng và khôi phục.

### Bước 7 — Xác minh các giả định

Threat model chỉ hữu ích khi có phương thức kiểm chứng:

- Manifest có đúng `automountServiceAccountToken`?
- Vai trò RBAC có phát sinh quyền ngoài dự kiến qua ClusterRoleBinding không?
- NetworkPolicy có thực thi nhờ CNI hay chỉ tồn tại trên API?
- Cloud trust mapping có hạn đúng service account/audience?
- Token/credential hết hạn và rotation có hoạt động như kỳ vọng?
- Audit có đủ chi tiết để truy vết thao tác theo workload?

## 10. Dùng STRIDE để nhìn rõ kiểu rủi ro

STRIDE hỗ trợ đặt câu hỏi ở từng ranh giới:

| Nhóm STRIDE | Câu hỏi cho workload identity và lateral movement | Ví dụ kiểm soát |
|---|---|---|
| **S — Spoofing** (giả mạo) | Một tiến trình có thể trình credential của workload khác không? | Mỗi workload một identity, bảo vệ token/key, audience và trust policy |
| **T — Tampering** (sửa đổi) | Danh tính bị lạm dụng có sửa Deployment, ConfigMap, DB record hay artifact không? | RBAC/IAM/DB ACL, admission, ký artifact, audit |
| **R — Repudiation** (chối bỏ) | Có xác định được ai, token nào, Pod/node nào thực hiện thao tác? | Kubernetes/cloud/DB audit, đồng bộ thời gian, gắn workload metadata |
| **I — Information disclosure** (lộ thông tin) | Credential bị chiếm có đọc Secrets, object storage hoặc dữ liệu dịch vụ khác? | Secret scoping, hạn quyền đọc, encryption, redaction |
| **D — Denial of service** (từ chối dịch vụ) | Một danh tính có thể xóa/scaling workload, làm đầy queue hay cạn tài nguyên? | RBAC, quotas, rate limits, limits, API policy |
| **E — Elevation of privilege** (nâng quyền) | Có quan hệ RoleBinding, cloud trust hay quyền node cho phép mở rộng quyền? | Hạn quyền bind/escalate/impersonate, admission, patching |

STRIDE không thay thế attack-path analysis. STRIDE giúp **không bỏ sót loại mối đe dọa**; attack path chỉ rõ **cách các điều kiện kết nối thành một chuỗi**.

## 11. Cấu hình Kubernetes: tắt token khi không cần API

Đối với một ứng dụng chỉ phục vụ HTTP và truy cập DB qua credential riêng, không gọi Kubernetes API, có thể đặt mặc định không tự mount token.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-api
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      serviceAccountName: invoice-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          # Ví dụ: thay giá trị bên dưới bằng digest thật, đã kiểm tra.
          image: registry.example.com/payments/invoice-api@sha256:<verified-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Giải thích các giới hạn:**

- `automountServiceAccountToken: false` tại Pod tránh tự gắn token Kubernetes API của service account vào workload khi không cần.
- Cấu hình service account cùng giá trị giúp ghi rõ mặc định mong muốn; cấu hình ở Pod có thể quyết định khác tùy ngữ cảnh.
- `runAsNonRoot` và UID cụ thể hạn chế quyền tiến trình.
- `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false` và `seccompProfile: RuntimeDefault` giảm quyền và giao diện tương tác kernel.
- `readOnlyRootFilesystem` giảm khả năng sửa nội dung root filesystem; thư mục `/tmp` là volume ghi tạm được cấp riêng.
- Requests/limits góp phần kiểm soát tài nguyên, không trực tiếp xử lý credential theft.

**Không áp dụng nguyên xi:** namespace `payments` phải tồn tại, digest là placeholder, image cần tương thích UID, quyền filesystem, network, health checks và cách lưu secrets. Nếu workload dùng cloud federation hoặc API Kubernetes thật sự, phải thiết kế lại token/audience và RBAC; tắt automount không thể thay thế việc hiểu nhu cầu danh tính.

## 12. Cấu hình Kubernetes: workload thực sự cần gọi API

Một controller nhỏ tên `config-observer` cần **đọc duy nhất ConfigMap `public-settings` trong namespace `payments`**. Thay vì cấp quyền `list secrets` hoặc `cluster-admin`, cấp Role cho một resource cụ thể.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-observer
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-observer-read
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-observer-read-binding
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: config-observer
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-observer-read
```

Pod nào thực sự cần dùng identity đó phải gán `serviceAccountName: config-observer` và được cấp **token phù hợp cho Kubernetes API** theo cơ chế của cluster, thường là projected token có audience và thời hạn phù hợp. Việc tạo ServiceAccount + RoleBinding tự nó không buộc Pod nào phải mount token.

**Hệ quả bảo mật:**

- Danh tính này có quyền `get` trên **một ConfigMap**, không có quyền đọc Kubernetes Secrets từ Role vừa tạo.
- Quyền thực tế có thể còn đến từ **binding khác** đã tồn tại; muốn kết luận phải rà soát tất cả quyền được cấp cho danh tính.
- Quyền `get` trên resource cụ thể có thể phù hợp hơn `list/watch` toàn namespace. Với `list/watch` và `resourceNames`, Kubernetes có các yêu cầu về field selector, nên không áp mẫu trên như một cơ chế liệt kê toàn bộ tài nguyên.
- Nếu ứng dụng không cần Kubernetes API nữa, thu hồi binding và không mount token; tránh giữ identity có quyền “để phòng sau này cần”.

### 12.1. Authentication và authorization là hai bước độc lập

Giả sử Pod trình token:

1. **Authentication:** API server có thể xác định token hợp lệ và danh tính `system:serviceaccount:payments:config-observer`.
2. **Authorization:** RBAC (và các authorizer khác nếu cấu hình) quyết định verb/resource/namespace có được cho phép.
3. **Admission:** với một số thao tác tạo/cập nhật, admission policy có thể kiểm tra hoặc từ chối đối tượng dù authorization đã cho phép.

Đừng nhầm một token hợp lệ với quyền quản trị cụm. Đồng thời, đừng tin rằng một RoleBinding hẹp là đủ nếu Cloud IAM hoặc DB credential gắn với cùng workload vẫn có quyền quá rộng.

## 13. NetworkPolicy: giảm cơ hội tiếp cận đích

Network segmentation giúp hạn chế các đường di chuyển ngang qua TCP/UDP. Nhưng nó **không tự thay thế quyền ở đích**. Nếu DB vẫn dùng tài khoản quản trị, việc chỉ cho API gọi DB không biến DB role thành least privilege.

### 13.1. Isolate Pod nhạy cảm theo mặc định

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-default-deny
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Ingress
    - Egress
```

Chính sách chọn các Pod có nhãn `app: invoice-api` và, nếu CNI hỗ trợ NetworkPolicy đúng chuẩn, thiết lập trạng thái cách ly cả ingress và egress. Chỉ các luồng được **allow policy** khác cho phép mới đi qua.

### 13.2. Chỉ cho phép kết nối cần thiết tới DB cùng namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-allow-db
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
```

Ví dụ trên cho phép Pod API kết nối TCP 5432 tới Pod DB **cùng namespace** có nhãn phù hợp; còn phải có ingress rule phía DB nếu DB cũng được cách ly ingress.

**Các điều kiện cần kiểm chứng trước triển khai:**

- NetworkPolicy yêu cầu CNI/network dataplane có hỗ trợ và thực thi.
- Các allow policy **cộng gộp**; một policy mới có thể mở thêm luồng ngoài mong đợi, không có thứ tự “deny ghi đè allow” theo chuẩn NetworkPolicy cơ bản.
- Quy tắc này không xử lý DNS, gateway, metrics hoặc các kết nối hợp lệ khác. Phải lập danh sách luồng thật và thêm rule cụ thể.
- Ví dụ chỉ dùng selector Pod trong namespace; nếu DB là dịch vụ cloud hoặc nằm namespace khác, cần thiết kế policy riêng.
- NetworkPolicy chuẩn không cung cấp chính sách xác thực API/DB hoặc điều kiện theo URL/path; các extension của CNI có thể hỗ trợ thêm khả năng nhưng không nên mặc định.
- Cloud metadata/identity endpoint, node-local traffic và đường đi qua proxy có thể chịu cơ chế thực thi khác nhau; phải kiểm tra trên hạ tầng thật.

Trong threat modeling, **“không có đường mạng” chỉ là một rào cản**, còn **“không có quyền ở đích” là rào cản độc lập**. Kết hợp hai rào cản sẽ giảm phụ thuộc vào một biện pháp duy nhất.

## 14. Secrets và vòng đời credential: kiểm soát quan trọng nhất tại điểm giao

Dưới đây là ma trận nguy cơ khi một credential xuất hiện trong workload:

| Giai đoạn | Câu hỏi cần trả lời | Kiểm soát được ưu tiên |
|---|---|---|
| **Cấp phát** | Ai được phép xin token? Dựa trên danh tính và điều kiện trust nào? | Phân quyền cấp phát, trust policy hẹp, issuer/audience phù hợp |
| **Phân phối** | Token vào Pod qua volume, environment, identity endpoint hay sidecar? | Chỉ gắn khi cần, quyền file hạn chế, tránh chia sẻ volume |
| **Sử dụng** | Token trình tới những API nào? Dịch vụ kiểm tra audience/scope ra sao? | Least privilege, workload authz, network policy, audit |
| **Lưu vết** | Có in token vào log/debug, image, build artifact, trace? | Redaction, secret scan, logging an toàn, kiểm tra artifact |
| **Làm mới** | Token có thời hạn/rotation hay bất biến dài hạn? | Token ngắn hạn, auto-rotation phù hợp, cảnh báo bất thường |
| **Thu hồi** | Khi nghi ngờ bị lộ, vô hiệu hóa identity/credential thế nào? | Runbook rotate/revoke, kiểm tra cache/phiên còn hợp lệ |
| **Kết thúc workload** | Pod bị xóa/thay có còn credential hoặc phiên tồn tại ở nơi khác? | Kiểm tra token binding, cloud session, DB/API keys và logs |

### 14.1. “Token ngắn hạn” khác “token không thể đánh cắp”

Thời hạn ngắn giảm khoảng thời gian có thể lợi dụng credential, nhưng **không ngăn đọc token nếu tiến trình bị chiếm quyền có quyền đọc vật liệu chứng thực**. Một token bearer còn hợp lệ vẫn có thể được trình từ nơi khác nếu phía kiểm chứng chấp nhận.

Một thiết kế tốt kết hợp:

- Không cấp token khi không cần.
- Tách identity theo ứng dụng/namespace và role.
- Scope/audience đúng đích.
- Thời hạn và rotation phù hợp.
- RBAC/IAM/service authz tối thiểu.
- Network segmentation.
- Audit bất thường và kế hoạch thu hồi.

### 14.2. Không dùng chung credential để “đơn giản hóa”

Dùng một DB password cho cả `invoice-api`, `report-worker` và `notification-service` có vẻ tiện, nhưng làm **tăng blast radius**: khi một workload bị xâm nhập, credential có thể hoạt động ở những hệ thống khác mà workload không cần truy cập.

Thay thế bằng identity hoặc credential riêng cho từng chức năng; nếu phải dùng chung vì giới hạn hệ thống, cần tài liệu hóa lý do, scope nhỏ nhất có thể và cơ chế phát hiện/rotate nhất quán.

## 15. Ma trận phát hiện: làm sao biết một danh tính đang bị lạm dụng?

Một token bị lộ thường không tự tạo ra cảnh báo nếu kẻ tấn công thực hiện các yêu cầu hợp lệ về mặt giao thức. Cần **đối chiếu hành vi với chức năng được thiết kế**.

| Nguồn quan sát | Dấu hiệu cần quan tâm | Cách diễn giải thận trọng |
|---|---|---|
| **Kubernetes API audit** | Service account ứng dụng gọi API không thường dùng, ví dụ liệt kê Secrets hoặc sửa Deployment | Có thể là lỗi ứng dụng/config hoặc hành vi ác ý; xem verb, user, response, object, thời gian |
| **RBAC authorization events** | Nhiều yêu cầu 403 với resource nhạy cảm | Cho thấy yêu cầu bị từ chối; chưa tự chứng minh truy cập thành công |
| **Container runtime/process events** | Shell/process lạ trong image ứng dụng, truy cập đường dẫn token bất thường | Cần baseline tiến trình hợp lệ; tiến trình debug có thể tạo false positive |
| **Network flows/DNS** | Egress tới API/endpoint cloud hoặc dịch vụ khác chưa thuộc sơ đồ dữ liệu | Xác minh đích, identity, thay đổi rollout và policy |
| **Cloud IAM/API audit** | Identity workload đọc bucket, Secrets hoặc tài nguyên ngoài phạm vi thường ngày | Đối chiếu cloud role, tài nguyên, nguồn, giờ hoạt động và phiên |
| **Database audit** | DB principal ứng dụng truy vấn bảng khác thường, lượng dữ liệu lớn | Đối chiếu nghiệp vụ, service owner, query patterns và DB permissions |
| **Service mesh telemetry** | Service identity truy cập đích mới hoặc nhiều lần bị từ chối | Xem thay đổi topology/policy, release và tính hợp lệ |
| **Registry/CI audit** | Image digest hoặc deployment đổi không theo release được phê duyệt | Kiểm tra provenance, quyền push và deploy change |
| **Node telemetry** | Truy cập host socket, bất thường kubelet/runtime, process trên node | Nâng phạm vi điều tra nếu có chỉ dấu vượt ranh giới Pod |

### 15.1. Dữ liệu tối thiểu để nối các sự kiện

Để xác định liệu nhiều sự kiện có thuộc một đường tấn công, nên có:

- Timestamp và time zone được đồng bộ.
- Cluster, namespace, Pod name và **Pod UID**, container ID, image digest, node.
- Service account, user/subject và cloud identity tương ứng.
- API verb, resource/subresource, namespace, response code và audit ID khi có.
- Network destination, protocol, flow metadata, application trace/request ID khi phù hợp.
- Deployment version, thay đổi RBAC/policy gần thời điểm sự kiện.

Thông tin trên không phải lúc nào được ghi đầy đủ từ mọi hệ thống; phải đánh giá **lỗ hổng khả năng quan sát** trong threat model. Log chứa token/secret cần được xử lý như dữ liệu nhạy cảm và **không đưa raw credential vào alert hoặc ticket**.

### 15.2. Tín hiệu và ngưỡng phát hiện

Ví dụ một ý tưởng phát hiện có thể được mô tả:

> “Service account của ứng dụng chỉ xử lý HTTP bất ngờ thực hiện thao tác `list secrets` trên Kubernetes API hoặc phát sinh quyền truy cập cloud resource ngoài danh mục cho phép.”

Để triển khai tin cậy, cần phân biệt:

1. Workload có thực sự cần Kubernetes API/cloud API không?
2. Có thay đổi release hoặc tính năng mới vừa được phê duyệt?
3. Yêu cầu trả 200/201 hay 403/404?
4. Danh tính/token được dùng đúng vùng và thời điểm mong đợi không?
5. Có process/network event bất thường ở Pod nguồn không?

Cảnh báo 403 có thể là dấu hiệu **nỗ lực bị chặn**; không được báo cáo như dữ liệu đã lộ nếu thiếu bằng chứng.

## 16. Quy trình ứng phó khi nghi ngờ đánh cắp workload identity

Tình huống có thể bắt đầu từ cảnh báo audit hoặc một Pod có process bất thường. Phản ứng nên dựa trên **bằng chứng, mức độ khẩn cấp và khả năng khôi phục**.

### Bước 1 — Ghi nhận và phân loại

- Xác định danh tính bị nghi ngờ: Kubernetes service account, cloud role, DB user, mTLS identity hay API key.
- Ghi cluster/namespace/Pod UID/node/image digest, thời gian và nguồn cảnh báo.
- Phân biệt **token có khả năng bị lộ**, **token được trình**, **yêu cầu được chấp nhận** và **tài nguyên đã bị tác động**.
- Ưu tiên theo độ nhạy của dữ liệu, quyền danh tính và dấu hiệu khai thác đang diễn ra.

### Bước 2 — Giảm khả năng lan rộng

Tùy điều kiện sản xuất và runbook:

- Cô lập kết nối trái phép hoặc ngăn workload nghi vấn phát sinh thêm yêu cầu.
- Tạm thu hẹp/thu hồi quyền RBAC, IAM, DB hoặc API liên quan.
- Vô hiệu hóa hoặc luân chuyển credential đã hoặc có thể bị lộ, kiểm tra các phiên còn hiệu lực.
- Cân nhắc tạm dừng rollout có liên quan nếu artifact hoặc cấu hình bị nghi ngờ.
- Nếu có dấu hiệu node compromise, xem xét cách ly/rotation node và các Pod liên quan.

Tránh xóa sạch bằng chứng trước khi thu thập thích hợp. Việc giảm thiểu cần tính tới sẵn sàng dịch vụ và các phụ thuộc nghiệp vụ, nhưng không nên trì hoãn biện pháp cần thiết khi nguy cơ đang diễn ra.

### Bước 3 — Bảo toàn bằng chứng

Thu thập theo chính sách nội bộ:

- Kubernetes audit về danh tính và verbs/resources đã truy cập.
- Pod spec, service account, bindings, projected-token configuration, volume mounts.
- Runtime process/network/file events, logs ứng dụng, image digest, node placement.
- Cloud audit/DB audit của principal tương ứng.
- CI/registry/provenance nếu có nghi vấn artifact bị thay.
- Lịch sử thay đổi policy, quyền, deployment và secret rotation.

Không in bearer token hoặc khóa riêng vào báo cáo. Lưu bằng chứng ở nơi có phân quyền, thời hạn lưu và tính toàn vẹn phù hợp.

### Bước 4 — Xác định phạm vi

Lập bảng thực tế:

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Điểm nhập ban đầu là gì? | Lỗi ứng dụng, image/provenance, process events, request logs |
| Credential nào đã bị tiếp cận? | Secret inventory, mounts, token configuration, access telemetry |
| Credential nào đã được trình và chấp nhận? | Kubernetes/cloud/DB/service audit với thời gian và kết quả |
| Quyền nào đã được dùng? | RBAC, IAM policy, DB grants, response records |
| Tài nguyên nào đã bị đọc/sửa? | Audit đối tượng, DB logs, cloud object access, thay đổi dữ liệu |
| Node hoặc Pod khác có bị ảnh hưởng? | Node/process telemetry, network flows, Pod placement, shared volumes |
| Đường đi còn khả dụng sau khi cô lập? | Token expiry/revocation, sessions, deploy configs, tồn tại credential phụ |

Nếu không đủ telemetry, ghi **UNCERTAIN** và xác định mức bảo thủ cần áp dụng. Không đưa ra khẳng định “an toàn hoàn toàn” chỉ vì một nguồn log không có event.

### Bước 5 — Khắc phục nguyên nhân và khôi phục

- Sửa lỗ hổng ứng dụng/CI nếu đó là điểm nhập.
- Xóa quyền rộng, tách identity, giới hạn service-to-service/network.
- Rotate/revoke credential và thay đổi trust policy cần thiết.
- Build/deploy image mới từ nguồn tin cậy, xác minh digest/provenance.
- Nếu node bị ảnh hưởng, thay/khôi phục node theo quy trình tin cậy và xác minh kernel/runtime.
- Kiểm tra lại RBAC, admission, cloud IAM, DB role và cảnh báo; diễn tập đường tấn công đã mô hình hóa.

**Chỉ xóa Pod hoặc restart workload là chưa đủ** nếu credential đã bị sao chép, policy còn quyền rộng hoặc artifact sai vẫn là nguồn để Kubernetes tạo Pod thay thế.

## 17. Bài thực hành an toàn: rà soát quyền mà không truy xuất token

Thực hành trên cluster **được phép truy cập** với tài khoản có quyền đọc. Mục đích là **xem cấu hình và phạm vi RBAC**, không in token/Secret ra màn hình.

### 17.1. Xác định Pod dùng service account nào

```bash
kubectl get pods -n payments -o wide
kubectl get serviceaccounts -n payments

# Thay tên Pod thật từ kết quả phía trên.
kubectl get pod <pod-name> -n payments -o yaml
```

Trong manifest Pod, tìm:

- `spec.serviceAccountName`.
- `spec.automountServiceAccountToken`.
- `spec.volumes` và `containers[*].volumeMounts`.
- `securityContext`, `hostNetwork`, `hostPID`, `hostPath`.
- Image và container/runtime identity nếu có trong status.

**Lưu ý:** Nếu trường `automountServiceAccountToken` không có tại Pod, còn phải kiểm tra cấu hình ServiceAccount và cách admission/runtime của cluster gán token. Không kết luận một Pod không có token chỉ vì trường đó vắng mặt.

### 17.2. Quan sát Role và Binding

```bash
kubectl get role,rolebinding -n payments
kubectl get clusterrole,clusterrolebinding

# Xem một RoleBinding cụ thể khi được cấp quyền đọc:
kubectl describe rolebinding <binding-name> -n payments
```

Chỉ cần xem danh sách chưa đủ để hiểu quyền tổng hợp của một chủ thể; phải xác định tất cả bindings (kể cả cluster-scoped nếu có) và resource/verbs.

### 17.3. Đặt câu hỏi “danh tính có quyền này không?”

```bash
# Kiểm tra quyền của chính danh tính đang đăng nhập:
kubectl auth can-i list secrets -n payments

# Chỉ dùng nếu tài khoản được cấp quyền impersonate phù hợp:
kubectl auth can-i list secrets -n payments \
  --as=system:serviceaccount:payments:invoice-api

kubectl auth can-i get configmaps -n payments \
  --resource-name=public-settings \
  --as=system:serviceaccount:payments:config-observer
```

**Diễn giải kết quả:**

- `kubectl auth can-i --as` dùng quyền impersonation. Nếu người chạy không được phép impersonate, thao tác có thể bị từ chối vì quyền của **người chạy**, không chứng minh workload bị kiểm tra không có quyền.
- Kết quả `yes` phản ánh authorization theo ngữ cảnh hỏi, **không chứng minh token đang tồn tại/khả dụng trong Pod** hoặc đường mạng đến API thông suốt.
- Kết quả `no` đối với một verb/resource cụ thể không chứng minh ứng dụng không có những quyền khác ở DB, cloud hay service nội bộ.

### 17.4. Xem NetworkPolicy ở trạng thái cấu hình

```bash
kubectl get networkpolicy -n payments
kubectl describe networkpolicy <policy-name> -n payments
```

Kiểm chứng hiệu quả thật cần biết **CNI có thực thi NetworkPolicy**, rule nào đang được cộng gộp và đường lưu lượng thực tế. Việc API trả về một đối tượng NetworkPolicy không tự đảm bảo gói tin bị chặn.

### 17.5. Bảng ghi nhận kết quả

| Thông tin | Giá trị quan sát | Câu hỏi tiếp theo |
|---|---|---|
| Namespace / Pod / node | … | Có workload khác mức tin cậy chạy cùng node? |
| Service account | … | Pod có thực sự cần Kubernetes API? |
| Token mount | … | Audience, lifetime, giới hạn quyền thế nào? |
| Role/ClusterRole + binding | … | Có quyền secrets, exec, create pods, bindings ngoài nhu cầu? |
| Image digest và provenance | … | Có xác minh đúng artifact đã scan? |
| NetworkPolicy | … | Đường egress/ingress nào thật sự cần? |
| Cloud/DB identity | … | Có dùng chung credential hoặc quyền rộng? |
| Runtime telemetry | … | Có đủ audit để nhận biết identity bị lạm dụng? |

Hoàn thành bảng này giúp biến kết quả học thành **đầu vào thật cho threat model và backlog sửa lỗi**.

## 18. Đánh giá và ưu tiên các đường tấn công

Một đường tấn công có thể nguy hiểm ngay cả khi xác suất thành công thấp, nếu hậu quả là đọc dữ liệu đặc biệt nhạy cảm hoặc sửa quyền cụm. Tuy nhiên, không nên cho tất cả cảnh báo mức “critical”.

### 18.1. Chấm điểm có căn cứ

Dùng mô hình định tính minh họa:

- **Khả năng (L):** 1 = thấp, 2 = trung bình, 3 = cao.
- **Tác động (I):** 1 = giới hạn, 2 = đáng kể, 3 = nghiêm trọng.
- **Điểm ưu tiên sơ bộ:** `L × I` (1–9).

Đây là **cách ưu tiên nội bộ đơn giản**, không phải tiêu chuẩn CVSS hay phép đo xác suất chính xác. Điểm số phải kèm bằng chứng và giả định.

Ví dụ giả định:

| Attack path | L | I | Điểm | Căn cứ và hành động |
|---|---:|---:|---:|---|
| RCE → token được mount → service account có `list secrets` toàn namespace | 3 | 3 | 9 | Nhiều điều kiện đã xác nhận; sửa RCE, RBAC, token mount và rà soát secrets |
| Pod dùng DB credential đọc được dữ liệu của dịch vụ khác | 2 | 3 | 6 | Cần kiểm tra truy cập DB; tách DB identity và scope |
| Pod không có token nhưng được mặc định cho egress rộng tới nhiều dịch vụ | 2 | 2 | 4 | Network rộng chưa tự đủ để di chuyển; kiểm tra các credential còn lại |
| Cloud role gắn đúng workload, chỉ đọc một prefix ngắn hạn | 1 | 2 | 2 | Vẫn cần audit và test các điều kiện trust |

Điểm trên là **minh họa cách suy luận**, không mô tả rủi ro thực tế của một cụm cụ thể.

### 18.2. Mẫu một threat record để đưa vào backlog

```text
THREAT-ID: TM-WI-007
Tài sản: Secrets của namespace payments; DB credentials
Điểm nhập giả định: RCE trong invoice-api
Danh tính nguồn: payments/invoice-api
Đường đi: RCE -> token có thể đọc -> Kubernetes API ->
            RBAC cho phép đọc Secret -> credential đích còn hiệu lực
Điều kiện chưa xác minh: khả năng truy cập Kubernetes API qua mạng,
                         tất cả RoleBinding/ClusterRoleBinding hiện có
Tác động: có khả năng đọc credential ngoài nhu cầu API
Kiểm soát hiện có: image scan, non-root
Khoảng trống: automount token không cần thiết, RBAC quá rộng
Hành động: tắt automount, thu hẹp RBAC, kiểm tra audit, sửa RCE
Chủ sở hữu: application owner + platform owner + security owner
Bằng chứng hoàn tất: manifest đã cập nhật, RBAC review, test can-i
                     với quyền phù hợp, telemetry kiểm chứng
Trạng thái: OPEN / IN_PROGRESS / VERIFIED
```

Mẫu này buộc người review nêu rõ **điều kiện chưa biết**, tránh lời khẳng định quá mức như “đánh cắp token chắc chắn chiếm cụm”.

## 19. Bài tập tình huống có lời giải định hướng

### Tình huống 1 — Service account token còn hợp lệ nhưng RBAC từ chối

Nhóm bảo mật nhận thấy service account `payments/invoice-api` phát sinh nhiều yêu cầu `list secrets` với phản hồi HTTP 403. API không bao giờ cần gọi Kubernetes API.

**Câu hỏi:**

1. Có thể kết luận Secret đã bị lộ không?
2. Kiểm soát nào đã ngăn thao tác?
3. Nên điều tra và sửa những gì?

**Gợi ý đáp án:**

1. Không. Mã 403 thường cho thấy yêu cầu bị từ chối; chỉ riêng log đó chưa chứng minh dữ liệu đã được trả về.
2. Nếu audit cho biết bị chặn ở authorization, RBAC/authorizer đã hạn chế thao tác cụ thể đó.
3. Đối chiếu ứng dụng, process events, Pod metadata, nơi token được mount và nhu cầu API. Tắt automount nếu không cần, sửa điểm nhập bất thường, giới hạn network/audit và kiểm tra liệu có những tài khoản hoặc credential khác đã bị lạm dụng.

### Tình huống 2 — Cloud role quá rộng dù Kubernetes RBAC tối thiểu

Pod `analytics/report-worker` không có quyền đọc Kubernetes Secrets và chạy non-root. Nó dùng cloud workload identity để đọc object storage. Cloud role lại cho phép đọc nhiều bucket không liên quan.

**Câu hỏi:** Đường di chuyển ngang tồn tại ở đâu?

**Gợi ý đáp án:** Qua **cloud IAM**, không cần quyền Kubernetes Secrets. Nếu tiến trình bị chiếm và sử dụng được identity cloud hợp lệ, có thể phát sinh truy cập trong phạm vi role cloud. Thu hẹp trust mapping, role resource/action, kiểm soát identity endpoint, cloud audit và phân tách bucket/prefix. RBAC Kubernetes vẫn cần đúng, nhưng không giải quyết độc lập cloud permission.

### Tình huống 3 — Hai Pod khác namespace nhưng dùng chung credential

`invoice-api` trong `payments` và `report-worker` trong `analytics` dùng cùng một DB user có quyền đọc/ghi toàn bộ schema.

**Câu hỏi:** Namespace Kubernetes có đủ tách hai ứng dụng?

**Gợi ý đáp án:** Không. Hai ứng dụng vẫn dùng cùng danh tính DB. Nếu credential bị lộ ở một bên, DB sẽ thấy cùng principal; blast radius phụ thuộc DB grants và network. Tách DB user/schema permission, thu hẹp network, audit, rotate credential và sửa lý do chia sẻ danh tính.

### Tình huống 4 — Mất token không có nghĩa là mất quyền lâu dài

Pod bị nghi ngờ lộ một projected service account token. Đội vận hành xóa Pod và cho rằng sự cố kết thúc. Hệ thống còn một API key dài hạn trong mounted Secret, và audit cho thấy có yêu cầu cloud bất thường.

**Câu hỏi:** Những gì còn phải làm?

**Gợi ý đáp án:** Xác minh hiệu lực token/điều kiện binding và audit; kiểm tra token có từng được dùng không. Với API key và credential khác, phải đánh giá nguy cơ lộ, rotate/revoke đúng dịch vụ, xác định resource đã truy cập và session còn sống. Đồng thời điều tra điểm nhập, policy, network, image và node. Xóa Pod không tự thu hồi tất cả credential khác.

### Tình huống 5 — Thấy process lạ trên node

Runtime sensor báo một container bị chiếm quyền cố truy cập tài nguyên host. Sau đó xuất hiện tiến trình bất thường trên node.

**Câu hỏi:** Phạm vi điều tra thay đổi thế nào?

**Gợi ý đáp án:** Nâng mức nghi ngờ từ Pod sang **node**, điều tra workload cùng node, kubelet/runtime logs, credential node và các kết nối tới control plane/cloud. Không kết luận cluster compromise nếu chưa có bằng chứng; cần hành động cô lập và khôi phục host theo playbook đồng thời thu thập bằng chứng.

### Tình huống 6 — Bản phát hành mới làm xuất hiện lời gọi API khác thường

Sau release, service account của `config-observer` bắt đầu thực hiện `get configmaps` đối với `public-settings` đúng nhu cầu và được cho phép. Tuy nhiên, detector cảnh báo vì trước đây workload chưa gọi Kubernetes API.

**Câu hỏi:** Đây có phải tấn công?

**Gợi ý đáp án:** Chưa thể kết luận. Đối chiếu change record, Role và RoleBinding, source/digest, endpoint, thời điểm, các event bất thường khác. Detector cần baseline cập nhật khi hành vi hợp lệ thay đổi; không được tự động bỏ qua mọi hành vi mới mà chưa review.

## 20. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Chiếm một Pod là chiếm cả cụm.” | Còn phụ thuộc quyền danh tính, tài nguyên được chia sẻ, network, node và policy; cần bằng chứng từng bước. |
| “Token K8s service account hợp lệ là cluster-admin.” | Token xác thực danh tính; authorization quyết định quyền của danh tính đó. |
| “Token bound/short-lived không thể bị sao chép và dùng nơi khác.” | Bearer token có thể bị trình từ ngữ cảnh khác khi còn hợp lệ và phía đích chấp nhận; binding/lifetime giảm rủi ro. |
| “Dùng namespace khác là chặn di chuyển ngang.” | Namespace Kubernetes không tự chặn network, shared credentials hoặc quyền cloud. |
| “Không có Kubernetes RBAC là không thể đọc dữ liệu cloud.” | Cloud IAM, DB role và API permissions là những hệ quyền riêng. |
| “Có mTLS thì không cần authorization.” | mTLS xác thực/bảo vệ kênh; quyền nghiệp vụ vẫn phải kiểm soát ở đích. |
| “NetworkPolicy chặn được mọi lạm dụng danh tính.” | Chỉ kiểm soát những đường network thuộc phạm vi dataplane; quyền ở đích vẫn cần giới hạn. |
| “Image quét sạch CVE là an toàn với credential theft.” | Lỗi logic, quyền runtime, secret exposure và CI/identity misconfiguration vẫn tạo rủi ro. |
| “Xóa Pod đã bị chiếm là thu hồi toàn bộ credential.” | Còn phụ thuộc token lifecycle, DB/API keys, cloud sessions, identity provider và artifact gốc. |
| “403 nghĩa là dữ liệu đã bị lộ.” | Thường là từ chối; cần xem status và bằng chứng khác trước khi khẳng định thành công. |
| “Chạy non-root loại bỏ mọi nguy cơ đánh cắp token.” | Tiến trình không phải root vẫn có thể đọc credential được cấp cho chính nó. |

## 21. Checklist threat modeling dành cho workload identity

Sử dụng như danh sách rà soát cho một workload mới hoặc khi thay đổi quyền:

- [ ] Đã mô tả điểm xâm nhập khả dĩ và dữ liệu/tài sản đích.
- [ ] Biết workload dùng những identity nào: Kubernetes, cloud, DB, mTLS, API key, CI/registry.
- [ ] Có sơ đồ Principal → Credential → Destination → Action và chủ sở hữu.
- [ ] Không dùng chung credential giữa các workload nếu không có lý do và kiểm soát bù trừ rõ ràng.
- [ ] Không tự mount Kubernetes API token khi ứng dụng không dùng API.
- [ ] Service account có RBAC tối thiểu, được review cả RoleBinding và ClusterRoleBinding.
- [ ] Đã xem xét quyền nhạy cảm: Secrets, create Pod/Deployment, exec/attach, TokenRequest và RBAC escalation.
- [ ] Cloud trust policy hạn đúng workload/subject/audience; cloud role hạn resource/action.
- [ ] Projected/temporary token có lifetime, rotation và kế hoạch xử lý khi lộ.
- [ ] Secrets không nằm trong image, build log, debug log hay shared volume ngoài nhu cầu.
- [ ] NetworkPolicy/egress policy phản ánh luồng giao tiếp thật và được CNI thực thi.
- [ ] Quyền ở DB/API đích được giới hạn, không chỉ giới hạn network.
- [ ] Container hạn quyền Linux, node/kernel/runtime được duy trì bản vá.
- [ ] Có API/cloud/DB audit và runtime telemetry đủ để truy vết identity tới Pod UID/node/image digest.
- [ ] Có runbook cô lập, revoke/rotate, bảo toàn bằng chứng và kiểm chứng khôi phục.
- [ ] Mỗi attack path có điều kiện, mức độ ưu tiên, owner và bằng chứng hoàn tất.

## 22. Thuật ngữ quan trọng

- **Lateral movement / di chuyển ngang:** Từ một ngữ cảnh đã tiếp cận mở rộng sang tài nguyên hoặc hệ thống khác qua quyền, credential hoặc quan hệ tin cậy.
- **Initial foothold / điểm đặt chân:** Vị trí đầu tiên tác nhân không được phép giành quyền hoặc khả năng điều khiển.
- **Workload identity:** Danh tính dành cho ứng dụng, container, Pod hoặc dịch vụ để xác thực tới hệ thống khác.
- **Bearer token:** Credential được chấp nhận dựa trên việc bên gửi sở hữu và trình token hợp lệ; cần bảo vệ khỏi sao chép.
- **Audience:** Dịch vụ hoặc nhóm dịch vụ đích mà token được dự định sử dụng.
- **Issuer:** Thực thể phát hành danh tính/token mà bên kiểm chứng phải tin cậy.
- **Kubernetes service account:** Danh tính Kubernetes dùng cho workload và các yêu cầu API tương ứng.
- **Projected service account token:** Token được gắn vào Pod qua projected volume, thường có thời hạn, audience và liên kết đối tượng phù hợp.
- **RBAC:** Cơ chế ủy quyền Kubernetes dựa trên Role/ClusterRole và các binding.
- **Workload identity federation:** Quan hệ tin cậy cho phép xác thực/đổi danh tính workload giữa hệ thống phát hành và nhà cung cấp dịch vụ khác theo điều kiện cụ thể.
- **mTLS:** Mutual TLS xác thực hai đầu kết nối bằng chứng chỉ đồng thời bảo vệ kênh truyền.
- **NetworkPolicy:** Chính sách chọn Pod và mô tả luồng ingress/egress được phép, cần CNI/dataplane hỗ trợ.
- **Blast radius:** Phạm vi ảnh hưởng tiềm năng khi một danh tính hoặc thành phần bị chiếm.
- **Attack path:** Chuỗi bước và điều kiện cho phép một tác nhân đi từ điểm ban đầu tới mục tiêu.
- **STRIDE:** Phương pháp gợi ý nhóm mối đe dọa: giả mạo, sửa đổi, chối bỏ, lộ thông tin, từ chối dịch vụ, nâng quyền.
- **Defense in depth:** Nhiều lớp kiểm soát cùng giới hạn khả năng và hậu quả khi một lớp bị vượt qua.

## 23. Kết nối với vòng đời DevSecOps container

Di chuyển ngang không chỉ là vấn đề của Pod đang chạy. Nó có thể xuất phát từ artifact không được xác minh, quyền CI/registry quá rộng, secret bị đưa vào layer, cấu hình service account sai hoặc một quyền cloud IAM bị cấp dư.

Vì vậy hãy giữ bốn câu hỏi xuyên suốt vòng đời:

1. **Build và supply chain:** Artifact, SBOM, dependency, digest và provenance đã được kiểm tra chưa? CI/registry identity được cấp đúng quyền chưa?
2. **Deploy:** Service account, admission policy, token mount, RBAC, secrets, network và node placement có thể tạo đường lạm dụng nào?
3. **Runtime:** Nếu tiến trình ứng dụng bị chiếm, credential nào vẫn dùng được, dịch vụ đích cho phép gì, telemetry có phát hiện lời gọi khác thường không?
4. **Incident response:** Danh tính nào cần thu hồi, resource nào đã bị tác động, ảnh hưởng có vượt Pod/node/namespace không và làm sao khôi phục từ artifact tin cậy?

**Điểm cần nhớ:** Khả năng di chuyển ngang được quyết định bởi **chuỗi điều kiện về quyền thực thi, credential, trust, authorization và network**. Threat modeling phải ghi rõ từng điều kiện, bằng chứng và lớp phòng vệ tương ứng. Nhờ vậy, đội DevSecOps có thể giảm **blast radius** của một workload bị xâm nhập và ứng phó dựa trên dữ kiện, thay vì suy đoán từ một cảnh báo đơn lẻ.

