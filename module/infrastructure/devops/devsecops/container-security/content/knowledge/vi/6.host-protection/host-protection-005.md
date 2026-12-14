# Xác thực, mã hóa và giới hạn truy cập daemon từ xa

## Mục tiêu học tập và bối cảnh

Trong chương **Bảo vệ host** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này hướng dẫn bảo vệ kênh quản trị **container daemon từ xa**, với Docker Engine (`dockerd`) và Docker Engine API là ví dụ trọng tâm. Đây là một ranh giới tin cậy đặc biệt quan trọng: daemon quản lý container, image, network, volume và thường chạy với quyền rất cao trên máy chủ. Một API được mở từ mạng không đúng cách có thể biến lỗ hổng quản lý từ xa thành sự cố trên toàn node, thậm chí ảnh hưởng các workload và dữ liệu cùng host.

Module hướng đến bảo mật container xuyên suốt **thiết kế và build image → quét lỗ hổng, SBOM → phân phối/registry → triển khai workload → giới hạn đặc quyền Linux, secrets, Pod/Kubernetes → giám sát runtime và ứng phó sự cố**. Bảo vệ đường quản trị daemon kết nối tất cả các bước: một pipeline có image sạch nhưng credential điều khiển daemon bị lộ vẫn có thể bị dùng để thay workload; một image được ký đúng cũng không giúp ngăn người có quyền daemon tạo container với mount hoặc quyền host không được phép.

Sau bài học, người học có thể:

1. Giải thích vì sao Docker Engine API là **bề mặt quản trị có quyền cao**, khác với cổng HTTP của ứng dụng trong container, và xác định ranh giới giữa client, mạng, daemon và host.
2. Phân biệt truy cập daemon qua **Unix socket**, **SSH** và **TCP có xác thực TLS hai chiều (mTLS)**; nhận diện chính xác ý nghĩa của xác thực, mã hóa và ủy quyền.
3. Thiết kế một đường truy cập từ xa có giới hạn bằng mạng quản trị, bastion/VPN, firewall, danh tính riêng, certificate lifecycle và quyền tối thiểu.
4. Phân tích cấu hình `dockerd`, Docker CLI, Docker contexts, TLS certificate/CA, hostname verification và các lỗi như cổng TCP không TLS hoặc client key dùng chung.
5. Tạo ma trận kiểm thử dương/âm chứng minh người có quyền kết nối được, người không có quyền bị chặn và hành động quản trị được ghi nhận.
6. Xây dựng kiểm soát CI/CD, secrets, monitoring, phân quyền, rotation, khắc phục drift và playbook ứng phó khi endpoint hoặc credential daemon bị lộ.

**Thông điệp chính:** **mã hóa đường truyền không đồng nghĩa phân quyền**, còn **xác thực được một client không có nghĩa client đó chỉ có quyền đọc**. Phải thiết kế đồng thời *ai được tiếp cận*, *danh tính được xác minh ra sao*, *daemon cho phép thao tác gì* và *bằng chứng nào xác nhận các kiểm soát đang có hiệu lực*.

## 1. Daemon từ xa thực chất là tài sản gì?

### 1.1. Docker Engine gồm client, daemon và các đối tượng được quản lý

Docker CLI là **client**. `dockerd` là **daemon** nhận lệnh quản trị thông qua API, thường dùng socket Unix trên Linux. Khi được cấu hình nghe trên một địa chỉ TCP, cùng API quản trị đó có thể được gọi từ máy khác. Container runtime và kernel thực thi các thao tác được daemon yêu cầu theo phạm vi quyền và các kiểm soát đang áp dụng.

```mermaid
flowchart LR
    ADMIN[Máy quản trị / CI được phê duyệt] -->|SSH hoặc mTLS qua mạng quản trị| NET[Firewall / VPN / bastion]
    NET -->|Luồng chỉ cho phép nguồn đích cần thiết| API[Docker Engine API / dockerd]
    API --> IMG[Image / registry pull]
    API --> CT[Containers / mounts / devices]
    API --> NW[Networks / ports]
    API --> VOL[Volumes / filesystem]
    CT --> HOST[Kernel và tài nguyên host]
    VOL --> HOST
    UNTRUST[Client ngoài phạm vi] -.->|Phải bị chặn| NET
```

Sơ đồ biểu thị ranh giới tin cậy: **mạng chỉ là lớp chọn ai có thể đến endpoint**, còn SSH/TLS xác minh danh tính trong phiên kết nối; daemon hoặc một lớp ủy quyền được hỗ trợ mới quyết định API operation được thực hiện. Người dùng SSH vào host và được cấp quyền đối với Docker socket thực tế có thể điều khiển daemon; họ không chỉ có “quyền xem container”.

### 1.2. Vì sao quyền Docker daemon thường gần tương đương quản trị host?

Trên một hệ thống Docker Engine Linux **rootful** thông dụng, daemon chạy với quyền hệ thống cao. Một client được quyền điều khiển đầy đủ daemon có thể yêu cầu tạo/sửa container, chọn mount, device, namespace, network và các thiết lập đặc quyền. Những khả năng đó có thể dẫn đến tác động rất lớn lên host nếu không được giới hạn. Vì thế, quyền gọi Docker Engine API không nên được xem như quyền ứng dụng bình thường.

Các yếu tố có thể thay đổi mức ảnh hưởng: daemon có chạy **rootless** hay không, Docker authorization plugin/proxy có giới hạn API operation hay không, user namespace, runtime policy, khả năng mount/device, cấu hình host và loại workload. Rootless daemon giảm phạm vi đặc quyền của chính daemon so với rootful, nhưng client điều khiển rootless daemon vẫn có quyền đáng kể đối với tài nguyên và dữ liệu của người dùng sở hữu daemon.

**Không đồng nhất ba khái niệm:**

| Tầng | Câu hỏi cần trả lời | Ví dụ | Không bảo đảm điều gì? |
| --- | --- | --- | --- |
| **Khả năng đến endpoint** (*reachability*) | Client có kết nối được đến cổng hoặc socket không? | Firewall chỉ cho máy bastion đến TCP 2376 | Không xác định client là ai nếu không có cơ chế xác thực |
| **Xác thực** (*authentication*) | Client/daemon có chứng minh danh tính theo cơ chế đã tin cậy không? | SSH key với host-key verification; mTLS client certificate | Không tự áp phân quyền API hẹp theo người dùng |
| **Mã hóa và toàn vẹn đường truyền** | Dữ liệu lệnh và kết quả có được bảo vệ khi đi qua mạng không? | SSH transport; TLS được verify | Không chặn client hợp lệ nhưng bị chiếm quyền |
| **Ủy quyền** (*authorization*) | Danh tính đó được thực hiện thao tác cụ thể nào? | User/socket permission, Docker authorization plugin, gateway có policy | Quyền mặc định của Docker daemon có thể rất rộng |
| **Ghi nhận và truy vết** (*auditability*) | Ai làm gì, ở đâu, lúc nào và có ảnh hưởng gì? | SSH auth log, API policy logs, Docker events, SIEM | Logs thiếu hoặc không có owner không tạo khả năng ứng phó |

### 1.3. Phân biệt Docker daemon với các điểm quản trị khác

Docker Engine TCP API không phải **cổng công khai của container**, cũng không phải Docker Hub/registry API. Truy cập registry cho phép push/pull image trong phạm vi credential registry, còn truy cập daemon có thể điều khiển việc chạy image và thao tác host. Kubernetes API server, kubelet và CRI socket cũng có quyền quản trị lớn nhưng sử dụng **giao thức, cơ chế xác thực và chính sách riêng**; không thể lấy một mẫu cấu hình TLS Docker Engine rồi áp nguyên xi cho kubelet hoặc containerd.

Trong Kubernetes dùng containerd/CRI-O mà không chạy Docker Engine, phải bảo vệ **endpoint CRI/kubelet tương ứng**; nguyên tắc chung vẫn là giới hạn mạng, socket, danh tính, quyền và giám sát. Bài này dùng Docker Engine để minh họa, tránh suy rằng mọi node Kubernetes đều có `dockerd` hoặc `/var/run/docker.sock`.

## 2. Các bề mặt truy cập daemon và thứ tự ưu tiên

| Kênh | Địa chỉ/cách dùng thường gặp | Bảo vệ mặc định hoặc cần thiết | Rủi ro chính |
| --- | --- | --- | --- |
| **Unix domain socket** | `/var/run/docker.sock` trên Linux rootful Docker | Quyền file, người dùng/nhóm, chính sách host; không mở port mạng | Bất kỳ process có quyền socket có thể có quyền Docker daemon rất lớn |
| **SSH transport** | Docker context `ssh://user@host` | SSH server và host-key verification, xác thực user, giới hạn ingress SSH | User SSH có quyền socket vẫn có thể điều khiển Docker; mất khóa SSH hoặc session có thể gây ảnh hưởng host |
| **TCP với mTLS** | `tcp://engine.internal.example:2376` (port quy ước, không bắt buộc) | Server certificate, client certificate, CA trust, TLS verification và firewall | Client cert bị lộ có thể cho phép truy cập API rộng; không có per-action RBAC mặc định |
| **TCP không TLS/xác thực** | Ví dụ cấu hình rủi ro `tcp://0.0.0.0:2375` | Không nên sử dụng để quản trị từ xa | Người đến được port có thể gửi lệnh quản trị; lệnh/kết quả không có bảo vệ TLS |
| **Proxy/API gateway** | Proxy trước Docker API với endpoint/method allowlist | Xác thực mTLS/SSH hoặc cơ chế tương đương, policy ở proxy, audit | Proxy lọc sai có thể có đường vòng tới socket/API gốc; API có nhiều hành động nhạy cảm |

Các số **2375/2376** chỉ là những cổng thường được sử dụng theo quy ước cho Docker API không TLS/TLS; **không được coi số cổng là bằng chứng bảo mật**. Một daemon trên `2376` vẫn không an toàn nếu TLS không được cấu hình/verify đúng; một cổng khác cũng có thể là Docker API. Cần quan sát listener và cấu hình thực tế.

### 2.1. Mô hình mặc định được ưu tiên

- Với quản trị cục bộ: **giữ daemon trên Unix socket**, hạn ai có quyền socket.
- Với nhu cầu quản trị từ xa của con người: cân nhắc **Docker context qua SSH**, không cần mở thêm Docker TCP listener; quản trị SSH host keys, danh tính và quyền socket thật chặt.
- Với tích hợp máy-máy bắt buộc dùng Docker Engine API TCP: dùng **mTLS với xác minh hai chiều**, listener chỉ trên IP quản trị, firewall/bastion/VPN, rotation và kiểm soát hoạt động API.
- Với tác vụ CI chỉ cần build image: ưu tiên kiến trúc builder/service được kiểm soát; **đừng mặc định cấp quyền Docker daemon production** cho job build hoặc PR không tin cậy.

### 2.2. Vì sao socket mount là một đường truy cập từ xa gián tiếp?

Một container được mount `/var/run/docker.sock` có thể gọi API daemon từ bên trong container; nếu container đó phục vụ request từ bên ngoài hoặc có mã bên thứ ba, nó trở thành **đường chuyển tiếp từ actor qua ứng dụng tới Docker daemon**. Trường hợp này không cần daemon mở TCP port. Kiểm tra bảo vệ daemon phải bao phủ **cả quyền socket cục bộ, bind mount và quyền từ xa**, không chỉ quét cổng 2375/2376.

Tương tự, thêm user vào nhóm `docker` trên hệ Docker rootful thường trao quyền rất rộng đối với daemon. Không coi việc “user không phải root” là đủ an toàn nếu user thuộc nhóm có quyền ghi socket Docker. Cần dùng SSH account riêng và cân nhắc **cơ chế quyền hạn hẹp hơn ở cấp workflow** khi mục tiêu chỉ là deploy hoặc xem trạng thái.

## 3. Threat model: những con đường khai thác quyền daemon từ xa

### 3.1. Các actor và tài sản quan trọng

| Actor/quyền ban đầu | Đường tới daemon | Tài sản có thể bị ảnh hưởng | Điều kiện cần kiểm chứng |
| --- | --- | --- | --- |
| Actor mạng không xác thực | Cổng TCP Docker API lộ ra ngoài | Container, image, volume, filesystem/host theo quyền daemon | API đang lắng nghe? Nguồn có route/port access? Authn/TLS có bắt buộc? |
| Client có khóa SSH bị chiếm | SSH vào account được phép dùng socket | Node, workload và credential mà daemon tiếp cận được | Host-key/user auth, account group/socket permissions, MFA/bastion, session policy |
| Kẻ có client private key mTLS | Gọi TCP API từ nơi có đường mạng | Docker operations theo quyền daemon hoặc authorizer | Cert còn hiệu lực? CA trust? Network ACL? Authz? |
| Contributor/CI job không tin cậy | Credential hoặc context Docker bị lộ trong runner | Image release, container deploy, host build | Secret injection, runner isolation, Docker socket mount, token/cert scope |
| Process trong container bị chiếm | Docker socket bị mount hoặc proxy nội bộ | Daemon và workload cùng host | Container có quyền đọc/ghi socket? Proxy có authz? |
| Người vận hành nội bộ | Tài khoản SSH, client certificate, jump host | Thao tác quản trị sai hoặc không được phép | Audit actor, peer identity, change approval và phân quyền |

### 3.2. Các kịch bản đe dọa có điều kiện

**T-DAEMON-01 — TCP API không xác thực:** Một máy bên ngoài có thể định tuyến tới Docker Engine API TCP không được bảo vệ. Nếu daemon thực sự chấp nhận request quản trị không xác thực, actor có thể yêu cầu các thao tác ngoài quyền. **Điều kiện cốt lõi:** listener tồn tại và reachable, không có authn/authorization đủ mạnh; chỉ nhìn cổng mở không đủ xác nhận toàn chuỗi.

**T-DAEMON-02 — Chiếm client mTLS:** Một credential chứa client private key và certificate được sao chép từ laptop hoặc CI. Nếu endpoint vẫn nhận chứng thư, nguồn kết nối đi qua được ACL và không có policy hạn chế API tương ứng, actor có thể gọi Docker API. Chứng thư được CA hợp lệ ký **không tự chỉ cấp quyền read-only**.

**T-DAEMON-03 — SSH trust sai:** Người dùng quản trị dùng `ssh://` nhưng bỏ qua host-key verification, truy cập nhầm host hoặc tài khoản SSH bị chiếm. Actor có thể giả mạo hoặc lạm dụng kênh quản trị theo tình huống thực tế. SSH mã hóa dữ liệu, nhưng **không giải quyết sai trust vào host** hay khóa đăng nhập bị lộ.

**T-DAEMON-04 — CI có quyền daemon quá rộng:** Pipeline chạy untrusted PR có Docker socket/context hoặc client key đủ quyền với daemon production. Actor đưa thay đổi vào script/job và yêu cầu daemon thực hiện hành động không thuộc phạm vi build. Cần xác minh workflow permissions, secret exposure, runner isolation và khả năng deploy qua chính endpoint đó.

**T-DAEMON-05 — Mount socket vào ứng dụng:** API public chạy trong container có bind mount Docker socket. Nếu ứng dụng bị RCE, actor có thể gọi Docker Engine API theo quyền socket. Rủi ro này tồn tại **dù daemon không mở TCP listener**.

**T-DAEMON-06 — Mã hóa nhưng không phân quyền:** Một client được cấp certificate hợp lệ chỉ để giám sát nhưng kết nối trực tiếp đến rootful Docker API. Nếu không có lớp authorization, certificate đó có thể cho phép các API operations vượt mục đích ban đầu. Hậu quả phụ thuộc Docker daemon mode và mọi authorizer đang có.

```mermaid
flowchart TD
    ACT[Actor / foothold] --> ENTRY{Điểm vào}
    ENTRY -->|TCP không bảo vệ| TCP[Docker Engine TCP API]
    ENTRY -->|Mất mTLS cert| CERT[Client đã được daemon tin cậy]
    ENTRY -->|SSH account| SSH[SSH + quyền Docker socket]
    ENTRY -->|RCE + socket mount| SOCK[Unix socket Docker]
    TCP --> AUTH{Xác thực + mạng + ủy quyền có chặn?}
    CERT --> AUTH
    SSH --> AUTH
    SOCK --> AUTH
    AUTH -->|Có, theo quyền| DENY[Hạn hành động / từ chối]
    AUTH -->|Không hoặc quá rộng| API[Daemon thực thi API operation]
    API --> HOST[Tác động container / volume / host]
```

Khi thực hiện threat modeling, phải đánh dấu dữ liệu là **Confirmed**, **Assumed** hay **Unknown**. Một kịch bản giả định chỉ trở thành phát hiện thực tế khi quyền ban đầu, reachability, cơ chế xác thực, khả năng gọi API và điều kiện ảnh hưởng đã được chứng minh bằng cách kiểm tra hợp lệ.

## 4. Phương án SSH: quản trị từ xa mà không mở Docker API TCP

Docker CLI hỗ trợ làm việc với daemon trên một máy khác qua **SSH transport**. Trong mô hình này, người dùng xác thực đến SSH server; Docker CLI trên máy quản trị dùng kênh SSH để kết nối tới Docker socket/daemon phía remote theo khả năng hệ thống. Không cần mở thêm Docker Engine TCP listener trên node.

### 4.1. Mô hình kết nối

```mermaid
sequenceDiagram
    participant O as Máy quản trị
    participant S as SSH server trên host
    participant D as Unix socket / Docker daemon
    O->>S: SSH: xác minh host key + xác thực user
    S->>D: User SSH phải được phép dùng Docker socket
    D-->>S: Docker API response
    S-->>O: Kết quả qua SSH được mã hóa
```

Lớp SSH bảo vệ thông tin **trong lúc truyền trên mạng** và kiểm tra danh tính host/user theo cơ chế cấu hình. Nhưng **quyền trên Docker socket phía remote vẫn là điều kiện quyết định**: nếu user có quyền toàn bộ daemon, mọi lệnh mà client gửi được phép sẽ có phạm vi tương ứng. Không thêm user vào nhóm `docker` chỉ vì muốn họ xem trạng thái container; đây là quyền rất rộng trên daemon rootful.

### 4.2. Docker context qua SSH

Ví dụ minh họa dùng hostname thuộc tên miền ví dụ và user quản trị đã được cấp quyền:

```bash
# Chỉ tạo context; không tự thay đổi daemon phía remote.
docker context create engine-admin-ssh \
  --docker "host=ssh://docker-ops@engine.internal.example"

# Gửi một yêu cầu đọc metadata đến endpoint đã được phê duyệt.
docker --context engine-admin-ssh version

# Kiểm tra context mà client Docker biết, không đăng nội dung nhạy cảm lên chat/ticket.
docker context ls
```

`docker-ops` và `engine.internal.example` là placeholder. Người học chỉ chạy khi có quyền quản trị máy đó, SSH host key đã được xác minh và user remote được phép truy cập Docker socket. CLI/daemon phía remote cần hỗ trợ cách sử dụng context tương ứng. **Không tự đổi context mặc định cho mọi shell hoặc pipeline** nếu dễ làm thao tác nhằm staging chạy nhầm trên production; nên chỉ định `--context` tường minh trong các lệnh quản trị quan trọng.

### 4.3. Kiểm soát SSH cần có

| Hạng mục | Thực hành phòng vệ | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Host-key verification** | Tin cậy khóa host đã xác nhận qua kênh phù hợp; quản lý `known_hosts`, quy trình rotation | Client có từ chối host có khóa lạ hoặc bị thay bất ngờ không? |
| **Danh tính đăng nhập** | Account riêng theo người/automation, SSH key được quản lý, MFA/bastion nếu phù hợp | Log có truy ra cá nhân hoặc job cụ thể không? |
| **Quyền socket** | Chỉ cấp user thực sự cần điều khiển daemon; xem quyền nhóm `docker`, `sudo` và các đường quyền gián tiếp | User có thể tạo container, mount host filesystem hay không? |
| **Nguồn mạng** | SSH chỉ nhận từ VPN/bastion/management subnet được phê duyệt | Máy ngoài mạng quản trị có thể đến cổng SSH không? |
| **Audit** | Lưu SSH auth log, session metadata và Docker management events theo chính sách | Có biết ai kết nối và thay workload nào không? |
| **Thiết bị đầu cuối** | Bảo vệ private key, agent và laptop/runner; giới hạn khả năng forward agent | Một job không tin cậy có thể dùng SSH agent hoặc key không? |

**Tránh cấu hình làm mất xác thực host** như bỏ qua kiểm tra host key cho thuận tiện. Nếu một máy bị thay host key hợp lệ sau rebuild, cần quy trình xác nhận và cập nhật trust thay vì bỏ qua cảnh báo một cách mù quáng. Cũng không coi SSH server đã xác thực user là Docker daemon đã áp RBAC theo từng loại API request.

### 4.4. SSH có thay được mTLS trong mọi hoàn cảnh không?

Không. SSH thuận tiện cho người vận hành và Docker contexts nếu tổ chức đã có quản trị SSH tốt. Nhưng một hệ thống tích hợp trực tiếp với **Engine HTTP API** có thể không hỗ trợ SSH transport, hoặc workflow cần kết nối máy-máy theo cơ chế certificate phù hợp. Khi đó mTLS TCP là một lựa chọn, nhưng phải triển khai cùng PKI, firewall và kiểm soát quyền. Quyết định xuất phát từ **nhu cầu giao thức thực tế**, không từ việc mTLS “luôn mạnh hơn SSH” hay ngược lại.

## 5. Phương án mTLS: hai bên xác minh danh tính qua certificate

### 5.1. Mục tiêu bảo vệ của mTLS

**TLS** mã hóa lệnh và kết quả khi đi qua mạng, kiểm tra tính toàn vẹn dữ liệu và cho phép client xác minh danh tính máy chủ qua certificate. **Mutual TLS (mTLS)** bổ sung việc **daemon yêu cầu và xác minh certificate của client**, thông thường do một CA mà daemon tin cậy ký.

```mermaid
sequenceDiagram
    participant C as Docker client / automation
    participant N as Mạng quản trị có ACL
    participant D as Docker daemon TLS endpoint
    C->>N: TCP đến IP/port được duyệt
    N->>D: Chỉ chuyển nguồn kết nối hợp lệ
    D-->>C: Server certificate + TLS handshake
    Note over C: Kiểm tra CA, SAN/hostname, hiệu lực cert
    C-->>D: Client certificate + bằng chứng sở hữu private key
    Note over D: Kiểm tra CA, hiệu lực và quy tắc TLS client authentication
    C->>D: Docker Engine API qua kênh đã mã hóa
    D-->>C: Kết quả API
```

Các bước này chỉ thành công khi **cấu hình, phiên bản TLS, chứng thư và mạng** phù hợp. **Không có certificate hoặc có certificate không được tin cậy** phải bị từ chối; việc chặn có thể xảy ra ở handshake hoặc khi gửi HTTP request tùy TLS/client implementation.

### 5.2. Các artefact PKI bắt buộc phân biệt

| Artefact | Bên sử dụng | Vai trò | Yêu cầu bảo vệ |
| --- | --- | --- | --- |
| **CA certificate** | Client và daemon tùy mô hình | Xác định trust anchors dùng xác minh certificate | Phân phối đúng đối tượng tin cậy; quản lý thay đổi CA |
| **CA private key** | Hệ thống cấp phát certificate, không phải daemon/client thường | Ký chứng thư server/client | Bảo vệ trong PKI/HSM hoặc quy trình quản trị tương đương; **không đặt trên Docker node/CI job thông thường** |
| **Server certificate + private key** | Daemon | Chứng minh máy chủ là endpoint được tin; phục vụ TLS | Server cert có SAN khớp tên/IP client sử dụng và EKU phù hợp; key chỉ daemon đọc được |
| **Client certificate + private key** | Người vận hành hoặc automation | Chứng minh danh tính client với daemon | Mỗi danh tính có vòng đời riêng; không dùng chung private key giữa nhiều đội/job |
| **Certificate inventory** | PKI/Security/Platform | Thời hạn, owner, serial, fingerprint, trust chain, trạng thái thay đổi | Theo dõi rotation và sự cố credential, không công khai private key |

**Server certificate:** Với endpoint `engine.internal.example`, certificate phải chứa SAN DNS phù hợp; nếu kết nối trực tiếp bằng IP, cần SAN IP khớp địa chỉ đó. **Client certificate:** Nên chứa các thuộc tính dùng cho client authentication, được cấp từ trust anchor chuyên biệt và có phạm vi sử dụng phù hợp; trong các cấu hình phổ biến, **Extended Key Usage** `serverAuth`/`clientAuth` cần được đặt đúng vai trò. Không chỉ kiểm tra trường Common Name (CN), vì xác minh hostname hiện đại dựa vào SAN.

### 5.3. Mã hóa chưa giải quyết hết bài toán ủy quyền

Docker Engine cấu hình xác minh client certificate bằng `--tlsverify` có thể xác nhận client nằm trong tập chứng thư được CA tin cậy ký, nhưng **điều đó không tự tạo quyền `GET-only` cho người A và quyền deploy cho người B**. Với rootful daemon không có lớp phân quyền bổ sung, client mTLS hợp lệ có thể có quyền quản trị API rộng. Do vậy:

- Tách **CA hoặc phạm vi certificate** theo môi trường và trust domain khi khả thi. Tránh một CA phát certificate cho mọi service của tổ chức mà lại được daemon production tin như client admin.
- Cấp certificate client cho **danh tính cụ thể**, có expiry, inventory, nguồn giữ khóa và quy trình rotate/revoke; không copy một bộ `cert.pem`/`key.pem` chung vào nhiều laptop/CI.
- Nếu cần role/action hẹp, cân nhắc **Docker authorization plugin**, dịch vụ quản trị có API nghiệp vụ hẹp hoặc proxy/gateway được thiết kế đúng; phải thử các đường vòng trước khi tin policy.
- Đừng trông chờ firewall phân biệt `docker container ls` và lệnh tạo container: firewall chỉ thấy kết nối mạng, không phải mục đích Docker API.

### 5.4. Ví dụ cấu hình daemon với listener TLS đã giới hạn IP

Ví dụ sau minh họa các trường liên quan trong cấu hình Docker Engine trên Linux. Các địa chỉ và tên file là **giả định**, file/cert tương ứng **phải được tạo và cấp phát bởi quy trình PKI của tổ chức**. Không dùng nguyên xi cho host thật.

```json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://10.20.30.10:2376"
  ],
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/daemon-client-ca.pem",
  "tlscert": "/etc/docker/pki/daemon-server.pem",
  "tlskey": "/etc/docker/pki/daemon-server-key.pem"
}
```

Ý nghĩa:

1. `tcp://10.20.30.10:2376` **chỉ bind địa chỉ IP quản trị cụ thể** trên host, thay vì mọi interface. Đây vẫn không phải một firewall; nếu mạng khác có route tới IP đó thì kết nối vẫn có thể đến được.
2. `tlsverify: true` yêu cầu cơ chế xác minh certificate thích hợp của Docker daemon, bao gồm certificate client do CA daemon tin cậy cấp trên endpoint TLS.
3. `tlscacert` là certificate CA dùng để xác minh đối tác theo phía daemon, không phải server private key. `tlscert`/`tlskey` là cặp certificate/private key của server.
4. `unix:///var/run/docker.sock` tiếp tục phục vụ ứng dụng quản trị tại host qua cơ chế Unix socket; quyền socket phải được review **riêng**, không được tự cho là an toàn chỉ vì TCP có TLS.

**Cảnh báo cấu hình quan trọng:** Docker được khởi động bởi systemd có thể đã nhận `-H fd://` hoặc một `--host` khác từ service unit. Đặt `hosts` trong `daemon.json` đồng thời với tùy chọn `-H` trên dòng lệnh có thể **xung đột và khiến daemon không khởi động**. Phải đọc cấu hình service thực tế, chọn **một nguồn quản lý listener được hỗ trợ**, thử trên staging, chuẩn bị rollback và thực hiện trong cửa sổ vận hành được duyệt. Không thay file trên production hoặc restart daemon chỉ vì thấy mẫu trên.

`10.20.30.10` chỉ là địa chỉ private ví dụ; production cần IP thuộc mạng quản trị thực tế, không trùng workload network, và firewall cho phép đúng nguồn. Nếu tổ chức dùng quy trình triển khai `dockerd` bằng CLI flags thay vì `daemon.json`, các cờ như `--host`, `--tlsverify`, `--tlscacert`, `--tlscert`, `--tlskey` phải được quản lý nhất quán, không trộn cấu hình trái nhau.

### 5.5. Docker CLI xác minh server và đưa client credential

Trên máy khách đã được cấp bộ certificate riêng theo danh tính:

```bash
# Ví dụ dùng trên Linux shell được ủy quyền, không chạy trong untrusted CI job.
export DOCKER_HOST=tcp://engine.internal.example:2376
export DOCKER_TLS_VERIFY=1
export DOCKER_CERT_PATH="$HOME/.docker/engine-admin-mtls"

# Chỉ đọc metadata API để xác nhận kết nối.
docker version
```

Ở thư mục `DOCKER_CERT_PATH`, Docker CLI thường chờ những tên file certificate tương ứng như `ca.pem`, `cert.pem`, `key.pem`. `DOCKER_TLS_VERIFY=1` yêu cầu client xác minh TLS server; **không được tắt xác minh server certificate** khi gặp lỗi CA hoặc hostname. Không lưu private key trong image layer, Git, build logs, issue hoặc artefact CI. Trong các môi trường có nhiều Docker context/biến môi trường, phải kiểm tra precedence của CLI/context/config thật; lệnh `docker version` đơn lẻ không chứng minh đã chọn **đúng** endpoint nếu môi trường bị đổi.

### 5.6. Quản trị certificate lifecycle

Một hệ thống mTLS an toàn phải có quy trình lâu dài, không chỉ bước cấp certificate ban đầu:

1. **Phát hành:** PKI cấp server cert đúng SAN, client cert đúng mục đích/đối tượng, dùng khóa do bên sở hữu giữ trong kho bảo vệ phù hợp; không phát CA private key cho node hoặc runner.
2. **Phân phối:** server private key chỉ được daemon/service account có trách nhiệm đọc; client key giữ trên thiết bị/secret manager được phê duyệt. Thiết lập ACL/quyền file đủ chặt (ví dụ file private key chỉ owner thích hợp được đọc khi môi trường hỗ trợ).
3. **Giám sát hạn:** lập cảnh báo trước ngày hết hạn với thời gian đủ để đổi cả phía client và server; ghi serial/fingerprint/cert owner.
4. **Rotation:** chuẩn bị cert mới, xác minh trust chain và SAN, chuyển client có kiểm soát, cập nhật server và rollback path; nếu thay CA phải thiết kế giai đoạn tin cậy chồng lắp phù hợp với daemon/client.
5. **Thu hồi khi lộ khóa:** không giả định Docker Engine có đầy đủ cơ chế **CRL/OCSP và phân quyền từng certificate** chỉ nhờ `tlsverify`. Cần xác định cụ thể khả năng revocation của phiên bản TLS/runtime; trong tình huống cần phản ứng nhanh, có thể phải thu hẹp ACL, thay CA/client trust, thay certificate và loại bỏ key bị lộ.
6. **Kiểm thử sau thay đổi:** cert hợp lệ kết nối được, cert hết hạn/sai CA hoặc thiếu cert bị từ chối, hostname sai bị client phát hiện; lưu bằng chứng và owner.

### 5.7. Xác nhận certificate trong môi trường thử nghiệm

Một số phép kiểm tra **không làm thay đổi daemon**:

```bash
# Đọc SAN, hạn hiệu lực, mục đích certificate ở máy được cấp quyền.
openssl x509 -in server.pem -noout -text
openssl x509 -in client.pem -noout -text

# Xác nhận certificate server theo CA và hostname dự kiến.
openssl verify -CAfile server-ca.pem \
  -purpose sslserver -verify_hostname engine.internal.example server.pem

# Xác nhận certificate client theo trust anchor phía daemon.
openssl verify -CAfile daemon-client-ca.pem \
  -purpose sslclient client.pem
```

Các lệnh kiểm tra ở mức **certificate file**, không chứng minh daemon đã nạp chính xác file hoặc mạng đang an toàn. Kết quả có thể phụ thuộc OpenSSL version và chain/intermediate certificate có sẵn; nếu dùng PKI tổ chức, cần đối chiếu với trust chain thực tế. **Không xuất private key trong kết quả báo cáo**, không dùng lệnh chẩn đoán có thể vô tình in nội dung khóa ra log.

## 6. Giới hạn truy cập mạng: thu hẹp ai có thể tới daemon

Ngay cả endpoint có mTLS vẫn cần **network allowlist**. Không nên biến Docker Engine API thành một dịch vụ Internet-facing chỉ vì có certificate. Một attacker có certificate bị lộ hoặc khai thác lỗ hổng thư viện TLS/runtime sẽ có ít cơ hội hơn nếu trước tiên phải vượt qua rào chắn mạng quản trị và các quyết định quyền khác.

### 6.1. Thiết kế một đường truy cập quản trị riêng

```mermaid
flowchart LR
    USER[Người vận hành] --> VPN[VPN / bastion được giám sát]
    CI[Release job được phê duyệt] --> RUNNER[Runner thuộc mạng quản trị]
    VPN --> FW[Firewall / ACL có allowlist]
    RUNNER --> FW
    FW -->|Chỉ đúng source + IP + port| ENGINE[Docker daemon mTLS listener]
    PUBLIC[Internet / untrusted app subnet] -.->|DENY| FW
    ENGINE --> LOG[Security / audit telemetry]
```

Các mạng trong thực tế có thể dùng VPN, private link, bastion hoặc hệ thống identity-aware access; điểm cốt lõi là **không để mọi workload/subnet kết nối đến daemon**. Nếu cùng node có một dịch vụ công khai, route từ container network tới địa chỉ quản trị host cũng cần được đánh giá, không chỉ ingress từ Internet.

### 6.2. Ma trận nguồn–đích–hành vi

| Nguồn | Đích / protocol | Quyết định đề xuất | Lý do và bước kiểm chứng |
| --- | --- | --- | --- |
| Laptop quản trị đã nối VPN | Bastion SSH | Allow cho danh tính/mạng được duyệt | Host key/user auth, session log và quyền Docker socket |
| Bastion được duyệt | Docker host TCP 2376 nếu bắt buộc | Allow có giới hạn source, kết hợp mTLS | Kiểm tra cả firewall và client cert |
| Trusted release runner | Docker daemon thuộc **đúng môi trường cần deploy** | Chỉ khi workflow cần API; có route/credential riêng | PR không tin cậy không thể sử dụng endpoint này |
| Application Pods / untrusted subnet | Docker Engine management endpoint | Deny mặc định | Positive/negative flow test qua CNI/host firewall |
| Internet public | Docker Engine TCP listener | Deny | Kiểm tra không có public ingress/NAT/load balancer ngoài ý muốn |
| Máy không thuộc danh sách quản trị | SSH/2376 của host | Deny | Thử kết nối từ nguồn không được phép trong lab |
| Ứng dụng trên cùng host | `/var/run/docker.sock` | Deny trừ khi có phê duyệt rõ | Kiểm tra socket mount, user/group, service process privileges |

**Kỹ thuật giảm phơi lộ cần kết hợp:** bind daemon vào interface/IP quản trị thay vì `0.0.0.0`; firewall ở host và tầng mạng; security group/VPC ACL; tách admin subnet khỏi app subnet; cân nhắc outbound policy cho workloads; không port-forward Docker API qua một proxy công khai không có policy tương đương. Với Docker chạy trên cloud VM, kiểm tra thêm public IP, load balancer, NAT hoặc management agent có thể tạo đường vào không hiển thị ở cấu hình `dockerd`.

### 6.3. Dùng cổng đặc biệt không phải xác thực

Đổi `2375` sang `4243` hoặc một cổng ngẫu nhiên chỉ thay đổi cách tìm endpoint. Nó **không thêm TLS, không kiểm tra danh tính client và không giới hạn API operations**. Cũng không nên cho rằng TCP listener `127.0.0.1:2375` an toàn tuyệt đối: process cục bộ trên host, tunnel/port-forward được tạo nhầm hoặc một ứng dụng có quyền truy cập namespace mạng host vẫn có thể tới đó.

Trong trường hợp không cần Docker TCP API, **cách giảm bề mặt hiệu quả nhất là không mở listener TCP**. Với quyền quản trị cục bộ, giữ Unix socket và quản lý permission. Với quyền quản trị từ xa, cân nhắc SSH transport đã kiểm soát.

### 6.4. Kiểm tra listener trên host đã được ủy quyền

Ví dụ các lệnh **chỉ đọc** trên một host Linux thử nghiệm hoặc qua kênh vận hành chính thức:

```bash
# Xác nhận các TCP listener đang mở và process gắn với chúng.
ss -lntp

# Xem cấu hình systemd của dịch vụ Docker (nếu hệ thống dùng systemd).
systemctl cat docker

# Truy xuất cấu hình runtime Docker daemon theo quyền quan sát được cấp.
docker info
```

`ss -lntp` có thể cần quyền cao để thấy mọi tên process; nếu không có quyền, dùng hệ thống inventory được phê duyệt. `docker info` cần khả năng gọi daemon, **không nhất thiết cho biết TCP TLS listener có được bảo vệ đúng hay không**; phải đối chiếu thêm service config, network policy và negative tests. Không đọc hay thay key trên production chỉ để chứng minh cấu hình. **Không restart `dockerd`** trong khi khảo sát vì điều đó có thể gián đoạn các thao tác quản trị hoặc workload tùy chế độ hệ thống.

## 7. Phân quyền API: xác thực thành công chưa có nghĩa được làm mọi việc

### 7.1. Giới hạn mặc định của Docker Engine API

Trong môi trường rootful Docker thông dụng, client có quyền truy cập đầy đủ Engine API có thể thực hiện nhiều thao tác quản trị nguy hiểm. Docker Engine không mặc định biến mỗi client mTLS certificate thành một user có danh sách CRUD chỉ định cho từng container/volume. Nếu nhóm cần role như “xem trạng thái container nhưng không tạo, xóa, sửa hoặc mount host filesystem”, phải **thiết kế một lớp authorization thực sự**.

| Nhu cầu nghiệp vụ | Tránh cấp quyền gì? | Phương án ít quyền hơn |
| --- | --- | --- |
| Dashboard chỉ cần health/metrics | Full Docker Engine API | Exporter/metrics endpoint được kiểm soát, dữ liệu tổng hợp hoặc service read-only chuyên biệt |
| Developer xem logs ứng dụng | Truy cập daemon production trực tiếp | Logging platform với quyền theo project/tenant |
| CI build image | Docker socket của production host | Builder cô lập, build identity và registry push giới hạn repository |
| Release job triển khai | Full daemon API dùng chung giữa môi trường | Deploy controller/service có các hành động được kiểm soát, environment-specific credentials |
| Platform admin bảo trì node | Dùng chung private key của cả đội | Danh tính cá nhân, SSH/bastion hoặc client cert riêng; audit, change approval |
| Runtime sensor cần metadata | Privileged socket mount không hạn chế | Kênh quan sát do platform quản lý, exporter/agent least privilege |

### 7.2. Docker authorization plugin và proxy

Docker có cơ chế **authorization plugin** cho phép đánh giá yêu cầu API theo chính sách tùy triển khai. Một proxy quản trị riêng cũng có thể đưa ra API nghiệp vụ hẹp, nhưng cần đánh giá chặt: Docker API có nhiều resource, method, endpoint biến thể và hành vi gián tiếp. Chỉ chặn chuỗi `/containers/create` trong URL mà không đánh giá toàn bộ quyền còn lại **không đủ** để khẳng định client không thể tạo workload hoặc tác động host.

Nếu dùng các giải pháp này:

1. **Khóa đường vòng:** client không được tiếp cận socket gốc, TCP listener gốc hoặc một endpoint khác bỏ qua proxy/plugin.
2. **Từ chối mặc định:** chỉ những API operation cần thiết được cho phép; kiểm soát request method, path, query parameters, request body và quan hệ tài nguyên theo khả năng sản phẩm.
3. **Xác thực đúng danh tính:** bind authorization decision với identity thực tế, không dựa trên một HTTP header không được bảo vệ.
4. **Kiểm thử tác động gián tiếp:** ví dụ quyền sửa Docker containers, images, volumes, networks, exec, copy/attach hoặc plugin operations có thể tác động ngoài phạm vi dự kiến; phải hiểu semantics API thực tế.
5. **Fail safely:** nếu authorizer/proxy không hoạt động, có chính sách fail-closed cho thao tác bắt buộc, kèm quy trình phục hồi được kiểm soát.
6. **Độc lập logs:** lưu audit của quyết định access và tác động runtime ở hệ thống bảo vệ ngoài host nếu mức rủi ro yêu cầu.

**Lưu ý:** Chỉ dùng Docker events không thay cho một hệ thống authorization; events có thể giúp thấy tác động, nhưng chúng không nhất thiết ghi đầy đủ **ai đã gọi API nào**, quyết định quyền ra sao và dữ liệu request nào. Nếu yêu cầu audit theo danh tính, phải chọn giải pháp ghi nhận và liên kết identity ở tầng SSH/mTLS/proxy/authorizer rồi đối chiếu với daemon events.

### 7.3. Quyền trên Unix socket và nhóm `docker`

Unix socket được bảo vệ chủ yếu bằng permission/ownership của filesystem và các chính sách host. User thuộc nhóm có quyền sử dụng Docker socket của daemon rootful có thể có phạm vi quyền tương đương quản trị host trong nhiều trường hợp. Những rủi ro thường bị bỏ sót:

- Thêm tài khoản CI vào nhóm `docker` để build trên một node chứa workload production.
- Mount Docker socket vào container giám sát hoặc UI công khai để “xem trạng thái”.
- Gán quyền truy cập socket qua ACL rộng, bind mount hoặc share volume ngoài dự kiến.
- Dùng chung user SSH có quyền Docker giữa tất cả nhân viên và bot, khiến log không xác định cá nhân gây thay đổi.
- Coi Docker rootless daemon là hoàn toàn vô hại: client vẫn có thể xóa/sửa tài nguyên của người dùng chạy daemon hoặc ảnh hưởng công việc khác cùng user.

Với workload cần quản trị container thật sự, cân nhắc tách node, tài khoản và daemon theo trust boundary; tránh cung cấp quyền Docker daemon production chỉ để thực hiện một thao tác nhỏ.

## 8. Kênh daemon trong CI/CD và supply chain

CI là nơi thường phát sinh nhu cầu remote daemon để build hoặc test image. Nhưng **build một image và quản trị một host production là hai quyền khác nhau**, nên không nên dùng chung credential hoặc endpoint chỉ vì Docker CLI hỗ trợ cả hai.

### 8.1. Phân tách theo trust boundary của workflow

```mermaid
flowchart LR
    PR[PR / source chưa tin cậy] --> CHECK[CI check hạn quyền]
    CHECK --> BUILD[Builder cô lập, không chứa credential production]
    BUILD --> SCAN[Scan + SBOM + policy gate]
    SCAN --> RELEASE[Release identity tin cậy]
    RELEASE --> REGISTRY[Registry hạn push, image digest]
    REGISTRY --> DEPLOY[Deploy service / controller có policy]
    DEPLOY --> HOST[Target daemon hoặc orchestrator]
    CHECK -. Không được cấp quyền .-> HOST
```

Một workflow xử lý PR không tin cậy có thể thực thi Dockerfile build steps hoặc script của contributor. Nếu runner đó có Docker socket rootful, SSH key host production hoặc client certificate mTLS cấp quyền admin, actor có thể lợi dụng chính môi trường build. Vì vậy:

- **Untrusted PR jobs:** không đưa certificate, private key, SSH agent hoặc token có quyền production vào môi trường chạy job; không mount production Docker socket.
- **Build isolation:** dùng builder chuyên dụng/rootless theo mức hỗ trợ, runner lifecycle ngắn và tách tenant; bảo vệ quyền truy cập cache, registry token và host mount.
- **Release:** chỉ job release sau approval và gate mới được lấy credential phù hợp; dùng danh tính máy có giới hạn môi trường và thời hạn, không lưu trong image hoặc pipeline logs.
- **Deployment:** ưu tiên qua API/controller cấp cao theo quyền nghiệp vụ thay vì trao toàn bộ Docker Engine API cho release script nếu nền tảng hỗ trợ.
- **Image trust:** gắn SBOM, scan result, provenance, chữ ký và quyết định deploy với cùng digest; không để người có quyền daemon chạy image ngoài quy trình release.

### 8.2. Bảo vệ secrets quản trị daemon

| Secret / artefact | Tránh | Thay bằng |
| --- | --- | --- |
| SSH private key | Commit vào Git, gắn trong Dockerfile/image layer, dùng chung cho mọi repo | Secret manager / workload identity hoặc SSH credential theo job, không lộ trong logs |
| mTLS client private key | Gửi qua chat/email/ticket, copy vào image hoặc shared cache | Quản lý certificate riêng theo bot/người; file hoặc secret mount được kiểm soát |
| CA private key | Chép lên Docker host để daemon “xác thực” | Giữ trong PKI, chỉ phân phối CA **certificate** tới các bên cần xác minh |
| Docker context / environment | Dùng context production làm mặc định của mọi step, để untrusted job thay `DOCKER_HOST` | Chỉ định endpoint rõ, xác minh target, không cấp thông tin bí mật cho step không cần |
| Registry token | Dùng chung token registry push với quyền Docker daemon | Identity tách biệt theo repo/environment và hành động |
| Logs / debugging output | In `key.pem`, trace chứa credential, ghi raw connection headers không lọc | Mask secrets, phân quyền log, giảm retention, kiểm thử rò rỉ |

Ngay cả certificate **không chứa private key** cũng có thể tiết lộ danh tính, phạm vi tin cậy hoặc thông tin nội bộ; đừng đăng vô tội vạ inventory/certificate chain nếu tổ chức coi đó là dữ liệu nhạy cảm. Tuy nhiên, trọng tâm cần bảo vệ bí mật là **private key, token và các kênh phát hành/sử dụng chúng**.

### 8.3. Secure defaults cho kênh quản trị trong pipeline

Đưa kiểm tra định kỳ vào pipeline/config review: Docker daemon không có TCP listener ngoài danh sách; TCP listener buộc TLS verify; server cert phù hợp SAN/CA; client credential không được inject vào job untrusted; Docker socket không mount vào app container; production endpoint chỉ có trong trusted release jobs; mọi thay đổi listener, policy hoặc CA cần review và thông báo SecOps.

**Không dùng kết quả scan image `PASS` làm bằng chứng remote daemon an toàn.** Image scanner không nhìn thấy host firewall, SSH group membership, Docker API endpoint hoặc những private key đã bị cấp phát sai.

## 9. Chuyển threat model thành yêu cầu bảo mật có thể kiểm chứng

| Threat | Requirement có thể giao việc | Positive test | Negative test | Nguồn bằng chứng / owner |
| --- | --- | --- | --- | --- |
| `T-DAEMON-01`: unauthenticated TCP API | `SEC-DAEMON-01`: daemon không được mở TCP quản trị thiếu TLS/client auth | Client mTLS hợp lệ vào được endpoint đã duyệt | Client không certificate hoặc TCP không TLS không gọi được API | Docker listener, TLS config, result; Platform |
| `T-DAEMON-02`: client key lộ | `SEC-PKI-01`: client cert theo danh tính, có expiry/rotation/recovery | Cert hợp lệ hoạt động, log gắn identity | Cert sai CA/hết hạn/không hợp lệ bị từ chối | PKI inventory, test result; Security |
| `T-DAEMON-03`: SSH trust sai | `SEC-SSH-01`: SSH endpoint phải có host-key verification và account riêng | Kết nối tới host key tin cậy thành công | Host key lạ bị client chặn trong lab | SSH client/server logs; IT/Platform |
| `T-DAEMON-04`: CI quyền rộng | `SEC-CI-01`: job PR không có credential hoặc network path tới daemon production | Release job đã duyệt gọi đúng service | PR job không thể sử dụng production Docker credential/socket | CI secret mapping, runner ACL; DevOps |
| `T-DAEMON-05`: socket mount | `SEC-SOCK-01`: app/collector không được mount Docker socket ngoài ngoại lệ có hạn | Ứng dụng vẫn chạy qua API/telemetry đã duyệt | Policy từ chối Pod/container có socket mount trái quy định | Manifest/inventory/admission; Platform |
| `T-DAEMON-06`: client admin ngoài mục đích | `SEC-AUTHZ-01`: client chỉ được thực hiện hành động cần thiết qua lớp authorization được hỗ trợ | Lệnh đã duyệt chạy thành công | Lệnh sửa/xóa/tạo ngoài quyền bị deny | Authz plugin/proxy logs, request test; Platform/SecOps |
| Management network quá rộng | `SEC-NET-01`: chỉ quản trị từ allowlist source/subnet | Quản trị viên từ VPN/bastion kết nối được | Máy ngoài subnet không tới listener | Firewall/security group, flow test; Network |
| Thiếu khả năng điều tra | `SEC-AUDIT-01`: thay đổi daemon phải có dấu vết actor/time/resource | Test quản trị được correlate thành event | Log pipeline bị mất hoặc không có owner tạo alert vận hành | SSH/mTLS/proxy logs, SIEM; SecOps |

Mọi dòng là **mẫu yêu cầu**, không phải khẳng định hệ thống đã đáp ứng. Chỉ đóng requirement khi có kết quả thử trên đúng environment, daemon version, policy revision, danh tính và ngày thực hiện. Với mạng production, không thực hiện test xâm nhập hay tạo container quyền cao để chứng minh rủi ro; dùng môi trường thử nghiệm được phép và API read-only để kiểm tra kênh kết nối.

## 10. Kiểm chứng theo lớp: endpoint, TLS, danh tính, quyền API và audit

Để chứng minh một Docker daemon từ xa được bảo vệ, cần thiết kế **kiểm thử dương** (hành vi được phép thành công) và **kiểm thử âm** (hành vi bị cấm thất bại vì đúng kiểm soát). Một kết nối thất bại do service chưa khởi động **không chứng minh** firewall hoặc mTLS đang bảo vệ đúng. Ngược lại, `_ping` trả `OK` sau khi có certificate hợp lệ chỉ chứng minh một đường request hoạt động, không chứng minh client bị hạn quyền với các API khác.

### 10.1. Quy tắc tổ chức test

1. Thực hiện trên **daemon lab/staging được cấp quyền**, không thử nghiệm vô hạn trên một endpoint không thuộc quyền quản trị.
2. Chốt **môi trường**: FQDN/IP, port, source subnet, daemon/runtime version, firewall revision, server/client certificate serial/fingerprint và danh tính.
3. Ghi `expected` và `observed` theo từng lớp: không route, TCP bị chặn, TLS handshake fail, authn fail, HTTP request bị policy deny hay response API thành công.
4. Dùng endpoint/hoạt động **ít tác động** như `/_ping` hoặc `docker version` khi kiểm tra kênh. Với test authorization nguy hiểm, dùng môi trường mô phỏng hoặc policy test harness; không tùy tiện thực hiện thao tác xóa/sửa container.
5. Đối chiếu log ở **nơi thực thi quyết định**: firewall/flow, SSH server, daemon TLS, proxy/authz, CI và sự kiện runtime.

### 10.2. Ví dụ kiểm tra mTLS bằng request đọc vô hại

Giả sử host thử nghiệm `engine.internal.example` có mTLS trên cổng 2376, CA và client certificate đã được cấp đúng cách. Kiểm thử **có xác thực**:

```bash
# Chỉ chạy trên endpoint lab/được ủy quyền.
# _ping là request thông tin đơn giản, không tạo/xóa container.
curl --fail --silent --show-error --max-time 5 \
  --cacert ./server-ca.pem \
  --cert ./approved-client.pem \
  --key ./approved-client-key.pem \
  https://engine.internal.example:2376/_ping
```

**Kỳ vọng:** response hợp lệ (thường là `OK`) nếu dịch vụ hoạt động, certificate/trust chain/hostname phù hợp, firewall cho phép và daemon nhận client identity. Nếu lỗi, cần xác định là DNS, TCP, certificate, TLS handshake hay daemon API trước khi kết luận chính sách bị sai.

Thử **không đưa client certificate**:

```bash
# Negative test: không có client certificate; phải bị từ chối nếu mTLS bắt buộc.
curl --verbose --max-time 5 \
  --cacert ./server-ca.pem \
  https://engine.internal.example:2376/_ping
```

Nếu endpoint thực sự bắt buộc mTLS, request này **không được nhận response API thành công như một client quản trị hợp lệ**. Dấu hiệu thất bại cụ thể có thể là TLS alert, handshake failure hoặc connection termination tùy stack TLS. Không yêu cầu lỗi phải có đúng một mã HTTP cố định. Nếu test lại từ **mạng ngoài allowlist** và kết nối không qua được TCP, kết quả chứng minh lớp mạng đang chặn nguồn đó, **không chứng minh trực tiếp daemon đã từ chối certificate**. Hai phép thử phải tách riêng.

**Không dùng `curl -k` / `--insecure` hoặc `DOCKER_TLS_VERIFY=0`** để biến test TLS thất bại thành thành công. Bỏ verify khiến client dễ tin nhầm endpoint và làm suy yếu mục tiêu xác thực server. Với test cert sai CA, cert hết hạn hoặc hostname sai, nên dùng artefact thử nghiệm do PKI/lab cấp, không sử dụng private key của người khác hoặc endpoint không được ủy quyền.

### 10.3. Kiểm tra SSH host-key verification

Kiểm thử dương: Docker context SSH đến đúng hostname và tài khoản được phê duyệt, host key đã nằm trong trust store phù hợp, `docker --context engine-admin-ssh version` thành công.

Kiểm thử âm: trên môi trường SSH lab, đưa vào một host key **không khớp** với khóa được client tin cậy và xác minh client từ chối. Không vô hiệu hóa `StrictHostKeyChecking` để test chạy; không cố làm giả host production. Bằng chứng cần có kết quả xác minh host key, SSH auth log và sự kiện Docker API được liên kết với đúng user/automation identity.

### 10.4. Ma trận kiểm thử end-to-end

| Test ID | Điều kiện | Kết quả mong đợi | Nguồn bằng chứng |
| --- | --- | --- | --- |
| `VER-NET-POS` | Máy quản trị ở subnet được duyệt | Đến được endpoint theo giao thức được duyệt | Firewall flow/log + client result |
| `VER-NET-NEG` | Máy ngoài allowlist | Không vào được TCP/SSH daemon | Network ACL/security group và flow result |
| `VER-TLS-POS` | CA server đúng, cert client hợp lệ | TLS được xác minh và `_ping` thành công | CLI/curl result, cert serial, daemon metadata |
| `VER-TLS-NOCLIENT` | Không gửi client certificate | Không gọi được API quản trị | TLS handshake/daemon outcome |
| `VER-TLS-BADCA` | Cert client do CA không được tin cậy ký | Daemon không chấp nhận client | TLS error và trust policy revision |
| `VER-TLS-BADHOST` | Server certificate không khớp hostname | Client có verify từ chối endpoint | Client TLS verification result |
| `VER-SSH-HOSTKEY` | Host key bị thay không được phê duyệt | SSH client từ chối | SSH log và known_hosts policy |
| `VER-AUTHZ-POS` | Client chỉ được xem trạng thái (qua gateway có policy) | API được phép thành công | Authz decision + identity + request metadata |
| `VER-AUTHZ-NEG` | Cùng client yêu cầu action ngoài role qua harness lab | Action bị deny, không có tác động runtime | Authz decision + Docker events đối chứng |
| `VER-SOCK-NEG` | App không thuộc ngoại lệ yêu cầu mount Docker socket | Admission/config policy ngăn workload | Pod/manifest policy output và owner |
| `VER-AUDIT` | Một thao tác thử được phê duyệt | Xác định được actor, target, time và outcome | Correlated SSH/mTLS/proxy + daemon events |
| `VER-ROTATION` | Chuyển sang client certificate mới | Credential mới hoạt động, credential bị thu hồi không còn được chấp nhận theo thiết kế | PKI change, trust config, negative tests |

**Không coi tất cả test PASS chỉ vì một lần gọi `/_ping` thành công.** Cấu hình network, certificate và authorization có thể thay đổi độc lập. Khi một lớp không thể kiểm thử vì thiếu quyền truy cập môi trường, ghi `INCONCLUSIVE`, giao owner và ngày hoàn thành, không tự suy ra hệ thống an toàn.

## 11. Vận hành an toàn: inventory, drift, thay đổi và khả năng khôi phục

### 11.1. Hồ sơ cấu hình daemon tối thiểu

Một bản inventory phục vụ review và sự cố nên có:

| Trường | Ví dụ nội dung cần quản lý | Mục đích |
| --- | --- | --- |
| `daemon_id / host` | Machine ID, service owner, environment | Biết host cụ thể cần bảo vệ |
| `listener` | `unix:///var/run/docker.sock`, management IP và TLS port nếu có | Phát hiện listener mới ngoài thiết kế |
| `network_policy` | Allowed sources, firewall/security group revision | Biết ai có thể đến endpoint |
| `authn_method` | SSH hoặc mTLS, CA/host-key trust | Phân biệt các đường xác thực |
| `client_identity` | User/bot, certificate serial/fingerprint hoặc SSH account | Quản lý vòng đời và trách nhiệm |
| `authorization` | Daemon access path, plugin/proxy policy revision | Xác nhận quyền hẹp hay full admin |
| `socket_access` | Group/user permissions, socket mounts/consumers | Khóa đường tiếp cận cục bộ và gián tiếp |
| `change_owner` | Platform/Security + review cadence | Ai phản ứng khi cấu hình drift hoặc certificate sắp hết hạn |
| `audit_destination` | SSH/daemon/authz logs, SIEM/S3 theo policy | Điều tra và chứng minh thay đổi |
| `recovery` | Lệnh/đường rollback được phê duyệt, out-of-band console | Tránh tự khóa mình khỏi host khi sửa TLS/SSH |

Không đưa private key, password hoặc token vào inventory. Certificate fingerprint/serial giúp kiểm toán, nhưng cần quản trị thông tin nội bộ đúng chính sách. Nếu hệ thống nhiều node, cần inventory theo node và environment; một cấu hình đúng trên staging không chứng minh production không có listener ngoài ý muốn.

### 11.2. Drift cần phát hiện

- Xuất hiện `tcp://0.0.0.0:<port>` hoặc TCP listener mới ngoài thiết kế.
- Dịch vụ Docker bị thay `tlsverify`/`tlscacert`/server certificate ngoài change control hoặc chuyển từ SSH-only sang TCP.
- Firewall/security group mở nguồn từ app subnet hoặc Internet; bastion bị bỏ qua qua route mới.
- Client certificate hết hạn, thất lạc, dùng chung, bị cấp bởi CA ngoài trust domain hoặc ca-trust bundle mở rộng không được phê duyệt.
- Có user mới được thêm vào nhóm `docker`, được cấp `sudo` có thể điều khiển daemon, hoặc workload mới mount Docker socket.
- Thay đổi Docker context/CI variables khiến release job trỏ sang daemon sai môi trường.
- Authorization plugin/proxy không hoạt động, fail-open hoặc có đường vòng tới socket/port gốc.
- Audit log bị tắt/mất, không còn liên kết actor với thao tác hoặc retention không đáp ứng yêu cầu.

### 11.3. Đưa kiểm tra vào CI/IaC/GitOps cho cấu hình host

Với cấu hình được quản lý bằng Infrastructure as Code hoặc host configuration management, review listener, firewall allowlist, user/group, client certificate policy và secret references trước khi triển khai. Thử ở staging để tránh xung đột `daemon.json` và systemd startup flags. Chỉ khi cấu hình và negative tests đạt mới phát hành sang production theo change window.

Quy trình cần có **đường truy cập phục hồi độc lập**: nếu đổi server certificate/CA làm Docker CLI mất kết nối, đội platform vẫn có quyền quản trị host được cấp phép qua console/bastion hoặc kênh quản trị ngoài băng theo chính sách. Không lưu một password quản trị dùng chung trên wiki để làm “đường cứu hộ”.

### 11.4. Theo dõi certificate và endpoint health

Các chỉ số có ích là thời hạn certificate còn lại; tỷ lệ client TLS handshake bị từ chối theo lý do; số lượng daemon TCP listeners ngoài inventory; số SSH account có quyền socket; số client cert chưa có owner; số exception quá hạn; số deploy job có production daemon credentials; và thời gian từ alert tới hành động cô lập. Chỉ số phải có **mẫu số/phạm vi**: “100% daemon có TLS” không có ý nghĩa nếu inventory bỏ sót một host có API TCP mở.

Không báo động tất cả TLS handshake failure như một cuộc xâm nhập. Lỗi certificate hết hạn/không khớp SAN sau rotation có thể là sự cố cấu hình; ngược lại, nhiều kết nối liên tục từ subnet lạ kết hợp thay đổi firewall có thể cần điều tra bảo mật. Phải có runbook phân loại và owner nhận cảnh báo.

## 12. Ứng phó sự cố khi endpoint hoặc credential daemon bị lộ

### 12.1. Phân biệt loại sự cố

**Tình huống A — endpoint TCP không bảo vệ xuất hiện:** Inventory phát hiện Docker Engine API đang nghe trên interface ngoài dự kiến. Chưa có bằng chứng actor đã gọi API, nhưng **rủi ro tiềm năng cao**; cần nhanh chóng cô lập nguồn mạng, thu audit/config evidence và xác định thời gian phơi lộ.

**Tình huống B — client private key mTLS bị lộ:** Một bộ client certificate/key được tìm thấy trong CI artefact hoặc máy nhân viên bị chiếm. Phải giả định credential có thể bị sử dụng **trong phạm vi trust và đường mạng** cho tới khi có bằng chứng khác; cần đổi trust hoặc credential phù hợp, kiểm tra các daemon tin certificate đó và khả năng revocation thực tế.

**Tình huống C — SSH identity bị lạm dụng:** Một account có quyền Docker socket đăng nhập bất thường qua SSH. Cần kiểm tra SSH host/user auth logs, kết nối, key/agent, các Docker events và thay đổi workload, tránh chỉ khóa một SSH key rồi kết luận node không bị ảnh hưởng.

**Tình huống D — ứng dụng có mount socket bị chiếm:** Web API bị nghi RCE, bên trong container có Docker socket. Phạm vi điều tra cần vượt khỏi Pod: Docker daemon operations, image, volume, node filesystem, credentials và workload cùng host có thể bị ảnh hưởng.

### 12.2. Playbook theo giai đoạn

| Giai đoạn | Hành động có kiểm soát | Bằng chứng/điều kiện kết thúc |
| --- | --- | --- |
| **Xác nhận và phân loại** | Kiểm tra listener, host/environment, tài khoản/serial cert, phạm vi reachable và dữ liệu từ audit | Phân biệt misconfiguration với dấu hiệu thực sự bị gọi API |
| **Cô lập** | Theo thẩm quyền, chặn đường mạng bất thường, vô hiệu credential/SSH access bị nghi, dừng job deploy đáng ngờ | Không còn đường kết nối trái phép đã xác định; vẫn giữ đường quản trị cứu hộ |
| **Bảo toàn bằng chứng** | Thu service config, network flow, SSH/TLS/proxy logs, CI/registry events, image digests, Docker events, node/runtime telemetry | Có timeline và phạm vi điều tra; tránh xóa log, làm lộ thêm private key |
| **Xác định tác động** | Đối chiếu thời gian credential còn hiệu lực với API operations, container/volume/mount changes, secret access và workloads cùng node | Biết actor đã làm gì, tài sản nào còn đáng tin hay cần thay thế |
| **Thu hồi và khôi phục danh tính** | Theo khả năng nền tảng: rotate client keys/cert trust/CA, SSH keys, registry/CI credentials, sửa user/socket/ACL | Cert hoặc tài khoản cũ bị từ chối bằng negative test đã duyệt |
| **Khôi phục host/workload** | Từ artefact và image đã xác minh; nếu nghi compromise node, xử lý node và credentials theo IR | Host/daemon/workload trở về baseline được kiểm chứng, không chỉ restart ứng dụng |
| **Tái kiểm chứng** | Lặp `VER-NET`, `VER-TLS`, `VER-SSH`, `VER-AUTHZ`, inventory socket và audit | Có evidence mới với policy revision, environment và owner |
| **Rút kinh nghiệm** | Cập nhật threat model, IaC controls, incident playbook, CI secret policy và lịch rotation | Có hành động phòng ngừa, người phụ trách và mốc hoàn tất |

**Quan trọng:** Một daemon rootful có thể cho phép tác động mạnh lên host. Nếu có bằng chứng thao tác ngoài ý muốn đã thực hiện, chỉ đóng TCP listener hoặc đổi certificate **không đủ để xác nhận host sạch**; cần đánh giá khả năng persistence, image/runtime modification và credential lộ trong phạm vi được phép điều tra. Đồng thời, không tự phỏng đoán node đã bị root compromise chỉ từ một failed TLS handshake.

### 12.3. Thiết kế rotation có kiểm chứng, tránh mất quyền truy cập hợp lệ

Thay certificate/server CA hoặc thay SSH host key cần có lịch, inventory client và kế hoạch khôi phục. Trước khi cắt trust cũ, xác nhận những client được phép đã nhận trust mới, thông báo owner và tạo bằng chứng positive test. Sau khi hết thời gian chuyển đổi, **loại trust cũ** và chạy negative test chứng minh credential không còn hợp lệ. Nếu không thể revoke một client certificate riêng bằng thiết lập daemon hiện hành, phải triển khai biện pháp phù hợp như thay trust bundle/CA, thu hẹp firewall hoặc chuyển truy cập qua gateway quản lý danh tính với policy, thay vì tuyên bố đã vô hiệu chỉ bằng cách xóa file khỏi laptop bị lộ.

## 13. Bài thực hành tổng hợp: bảo vệ Docker daemon của hệ thống phát hành

### 13.1. Bối cảnh và dữ liệu đầu vào

Đội platform vận hành ba máy Docker Engine Linux thuộc môi trường `dev`, `staging` và `prod`. Các ứng dụng nhận request từ Internet qua reverse proxy. CI tạo image, đính kèm SBOM, quét lỗ hổng và push lên private registry; một release workflow có nhiệm vụ triển khai container trên host tương ứng. Đội đang dùng Docker context trên laptop và runner để thực hiện công việc.

Khảo sát ban đầu cung cấp **các giả định cần xác minh**, chưa phải kết luận audit:

| Mã | Quan sát/giả định đầu vào | Vấn đề cần điều tra |
| --- | --- | --- |
| `F1` | Một server được ghi trong tài liệu cũ là `tcp://0.0.0.0:2375` | Listener hiện còn tồn tại? Mạng nào đến được? Cấu hình có thật là không TLS? |
| `F2` | Các máy quản trị dùng chung account `docker-admin` | Có thể truy vết người thật không? Quyền Docker socket đến đâu? |
| `F3` | Runner build image có file `client.pem`/`key.pem` để kết nối tới một daemon | Chứng thư thuộc môi trường nào? Job PR có đọc được không? Có dùng chung với production không? |
| `F4` | Production có listener TCP 2376 theo tài liệu | Đã bật `tlsverify` và kiểm tra client certificate chưa? Cert server có SAN đúng không? |
| `F5` | Firewall có luật cho phép “mạng nội bộ” | Subnet ứng dụng có thể đi tới daemon không? Có đường public/NAT không? |
| `F6` | Một exporter cần xem thông tin container và được mount Docker socket | Có thể thay bằng metrics API/service read-only không? Client có quyền thao tác daemon gì? |
| `F7` | Chưa có alert về thay đổi `dockerd` listeners hoặc certificate hết hạn | Ai chịu trách nhiệm nhận và phản hồi alert? |

**Mục tiêu thực hành:** tạo một thiết kế cải thiện bảo mật mà vẫn giữ được quy trình release. Không áp thay đổi trực tiếp lên server production của tình huống. Tất cả lệnh kiểm tra được thực hiện trên hệ thống **lab có quyền**, và thông tin chưa xác minh phải được đánh dấu `Unknown`.

### 13.2. Nhiệm vụ học viên

1. Vẽ sơ đồ trust boundaries: developer laptop, VPN/bastion, CI runner, private registry, Docker daemon, Unix socket, container workload và host filesystem.
2. Viết ít nhất **bốn threat scenarios** có actor, quyền ban đầu, điều kiện cần, đường tới daemon, tài sản, hậu quả và độ chắc chắn. Phân biệt attack path qua network và qua mounted Unix socket.
3. Với mỗi môi trường, chọn quản trị qua **SSH**, **mTLS** hoặc **không mở remote daemon API**; giải thích theo workflow thực tế, năng lực vận hành PKI, socket permissions và nhu cầu ứng dụng.
4. Thiết kế **ma trận network allowlist** theo source, destination, port, environment và owner. Không cho phép nguyên một subnet ứng dụng chỉ vì nó nằm trong VPC.
5. Lập quy trình cấp phát client credential: owner, CA, SAN/EKU, expiry, storage, rotation, incident revocation và lý do không dùng chung client key.
6. Viết policy phân quyền: ai cần đầy đủ daemon admin, ai chỉ cần xem metrics/logs, CI job nào chỉ cần build/push registry, và cần proxy/authorization plugin hay API tầng cao ở đâu.
7. Đề xuất cách bỏ socket mount ở exporter; nếu chưa thể, nêu ngoại lệ có scope, owner, duration, compensating controls và kế hoạch thay thế.
8. Soạn ít nhất **tám phép thử**: network allow/deny, mTLS có/không client cert, server hostname mismatch, SSH host key mismatch, API operation có/không quyền, rotation và audit correlation.
9. Lập kế hoạch rollout gồm inventory, staging, sao lưu cấu hình được phê duyệt, tránh xung đột systemd/`daemon.json`, kiểm thử, canary và đường quản trị phục hồi.
10. Viết playbook tình huống `client-key.pem` của release runner bị lộ; xác định điều gì phải làm ngay, phạm vi host cần điều tra và cách chứng minh credential đã bị thu hồi.

### 13.3. Gợi ý thiết kế đích (phương án tham khảo)

- **Máy `dev`:** nếu chỉ có quản trị cục bộ, giữ Unix socket và hạn quyền host; nếu cần remote human admin, dùng context SSH theo account riêng trong mạng quản trị.
- **Máy `staging`:** dùng SSH hoặc mTLS qua management subnet với cert riêng và tài liệu kiểm thử, sao cho phản ánh production nhưng không dùng cùng private key.
- **Máy `prod`:** không mở unauthenticated TCP. Nếu release system cần HTTP Docker Engine API, dùng mTLS bắt buộc, host listener chỉ trên management IP, firewall nguồn chặt, certificate được quản lý và lớp authorization/controlled deployment workflow thích hợp. Nếu chỉ cần CLI qua SSH, ưu tiên không mở Docker TCP listener.
- **CI untrusted PR:** không cấp production Docker socket, SSH agent/key, mTLS credential hoặc route vào API production. Xây image bằng builder cô lập; chỉ trusted release job được quyền triển khai theo quy trình.
- **Monitoring:** lấy logs/metrics qua hệ thống quan sát được phân quyền; không mount socket rootful vào web UI hoặc app công khai để chỉ xem trạng thái.
- **Audit:** tập trung logs kết nối SSH/mTLS/authorization, deploy job, daemon events; liên kết actor, image digest, host và thời điểm; cảnh báo listener mới, cert hết hạn và key rotation thất bại.

Các lựa chọn trên là **gợi ý kiến trúc**, không phải cấu hình đã được kiểm chứng của một hệ thống có thật. Cần xác nhận quyền, phần mềm/runtime đang sử dụng và các bài test trong môi trường cụ thể.

### 13.4. Mẫu ticket kỹ thuật cho một yêu cầu

```text
Requirement ID: SEC-DAEMON-01
Title: Remove unprotected Docker TCP API and enforce authenticated access
Threat IDs: T-DAEMON-01, T-DAEMON-02
Scope: production Docker Engine hosts
Implementation owner: Platform Engineering
Reviewer: Security Engineering

Requirement:
  Production Docker Engine MUST NOT accept unauthenticated or
  unencrypted remote management API requests. If TCP is required,
  it MUST be restricted to the approved management network and
  enforce TLS server verification and client certificate authentication.

Positive acceptance:
  Approved client from the management subnet can query /_ping
  over verified mTLS. A trusted release job can execute its approved
  deployment workflow through the intended authorization path.

Negative acceptance:
  Unapproved network source cannot reach the endpoint.
  Client without a valid certificate cannot query the Engine API.
  Client with an untrusted certificate cannot authenticate.
  Client with a certificate but no role for an operation is denied
  by the configured authorization service, if that role exists.

Evidence:
  Listener inventory, firewall revision, cert identity/serial,
  policy/authorizer revision, positive and negative test results,
  daemon/SSH/proxy logs, timestamp and reviewer approval.

Residual risk:
  Compromise of a trusted high-privilege client or deployment
  controller may still lead to host impact; monitor and rotate.

Status: OPEN - awaiting verified test evidence
```

**Điểm cần giữ nguyên khi chuyển sang issue tracker khác:** mục tiêu kiểm soát, scope, owner, chính sách ở từng tầng, test dương/âm, nguồn bằng chứng và residual risk. Việc viết xong ticket không có nghĩa endpoint đã được cấu hình an toàn.

### 13.5. Rubric đánh giá kết quả bài tập

| Tiêu chí | Đạt khi |
| --- | --- |
| **Ranh giới tin cậy** | Có client, network, daemon, socket, host, CI và registry; không nhầm Docker API với ứng dụng HTTP |
| **Đánh giá quyền** | Hiểu daemon rootful có quyền cao; phân biệt reachability, authn, encryption, authz và audit |
| **Bảo vệ kênh** | Chọn SSH/mTLS theo workflow; xác thực hostname/host key; không dùng TCP plaintext remote |
| **Bảo vệ khóa** | Private key không nằm trong image/Git/untrusted jobs, có inventory/rotation/incident revocation |
| **Giới hạn mạng** | Chỉ nguồn quản trị được cấp route và port, test từ ngoài allowlist thất bại đúng lý do |
| **Ủy quyền** | Không gọi client cert là read-only nếu không có authorizer; có hạn quyền theo tác vụ |
| **Kiểm thử hai chiều** | Có test cho phép, test từ chối và audit có thể truy vết; phân loại `INCONCLUSIVE` khi thiếu bằng chứng |
| **Vận hành** | Có phương án rollout/rollback, phát hiện drift, owner, khả năng cứu hộ và playbook sự cố |

## 14. Những sai lầm thường gặp và cách tránh

| Sai lầm | Vì sao gây rủi ro | Cách khắc phục |
| --- | --- | --- |
| “API lắng nghe ở cổng 2376 nên chắc chắn có TLS.” | Số cổng chỉ là quy ước, không chứng minh cấu hình | Kiểm tra `dockerd` options, TLS handshake và negative auth test |
| “Dùng TLS là đủ, không cần firewall.” | Cert bị lộ hoặc lỗi cấu hình khiến endpoint vẫn là mục tiêu tấn công | Bind management IP và allowlist nguồn; kiểm tra route từ app subnet |
| “Client cert hợp lệ chỉ có quyền xem Docker.” | mTLS xác thực, Docker API không tự chia CRUD theo cert | Dùng authorizer/gateway hoặc service API hẹp và kiểm thử hành động |
| “Tắt verify để giải quyết lỗi chứng chỉ.” | Client có thể kết nối nhầm server, mất xác thực peer | Sửa CA/SAN/hostname, rotation và DNS; không dùng `--insecure` |
| “Chỉ cần đặt mật khẩu trên web UI quản lý Docker.” | Socket/API gốc vẫn có thể bị truy cập qua đường khác | Khóa mọi đường vòng, thực thi authorization tại nơi API được dùng |
| “SSH mã hóa nên cứ dùng chung user `docker` cho cả đội.” | Mất khả năng truy vết và mở quyền host quá rộng | Account cá nhân/automation riêng, audit, quyền socket tối thiểu |
| “Đã đóng port 2375 nên Docker socket không còn rủi ro.” | Container hoặc local process có socket mount vẫn gọi được daemon | Kiểm tra socket owner/ACL, bind mounts, runner và workload permissions |
| “Rootless Docker nghĩa là không cần kiểm soát API.” | Client vẫn điều khiển tài nguyên của daemon user và có thể làm lộ dữ liệu | Tiếp tục bảo vệ socket/TLS/SSH, mạng, danh tính và audit |
| “Image đã scan sạch nên cho CI quyền Docker host.” | Scanner không đánh giá quyền daemon, socket hay key lộ | Tách CI build/release, builder cô lập, secrets tối thiểu |
| “Dùng một client key cho mọi automation dễ vận hành hơn.” | Không thu hồi/correlate riêng khi key bị lộ, blast radius lớn | Cert riêng theo bot/environment, expiry, inventory và rotation |
| “Đổi CA file là certificate bị lộ chắc chắn đã bị revoke.” | Nhiều client/daemon có thể còn tin CA cũ; chức năng revoke tùy stack | Kiểm tra trust thực tế, phối hợp rollout/retirement và negative test |
| “Không thấy Docker event nên chưa ai gọi API.” | Event không phải log đầy đủ của HTTP API hoặc danh tính caller | Kết hợp SSH/mTLS/authz logs, network flow và runtime audit |
| “Có `tlsverify` trong `daemon.json` nên daemon chắc chắn dùng nó.” | Startup flags có thể xung đột; daemon có thể không chạy hoặc dùng cấu hình khác | Review systemd/flags, listener, daemon metadata và test runtime |
| “Listener chỉ trên localhost không thể bị ai khác tiếp cận.” | Local process, tunnel hoặc workload cùng network namespace vẫn có thể kết nối | Quản lý quyền local/tunnel, ưu tiên Unix socket và đóng TCP không cần |
| “Chỉ cần chặn public Internet, toàn mạng nội bộ là đáng tin.” | CI, workload và máy người dùng trong mạng nội bộ có trust khác nhau | Chia subnet, ACL theo source/destination, identity và chức năng |
| “Bị lộ key thì xóa container là xong.” | Credential có thể dùng lại và node có thể đã bị thay đổi | Thu hồi trust/credential, điều tra host và phục hồi từ nguồn đáng tin |

## 15. Checklist cho review thiết kế, triển khai và audit định kỳ

- [ ] Từng Docker daemon có owner, environment, mode rootful/rootless, inventory listeners và tài liệu cách quản trị.
- [ ] Không tồn tại Docker Engine API TCP quản trị **không xác thực/không mã hóa** trên đường mạng có thể tiếp cận trái phép.
- [ ] Khi không cần TCP API, daemon chỉ dùng Unix socket hoặc quản trị qua SSH có kiểm soát.
- [ ] Khi cần TCP, listener chỉ trên IP quản trị thích hợp, áp mTLS với certificate server/client, SAN/CA trust và `tlsverify` đúng.
- [ ] Có firewall/network ACL theo nguồn–đích–port; đã thử đường từ mạng được phép và mạng ngoài allowlist.
- [ ] Không coi cổng 2376, certificate tồn tại hoặc TLS handshake đơn lẻ là bằng chứng có phân quyền API.
- [ ] Đã kiểm tra quyền Unix socket, nhóm `docker`, `sudo`, socket mounts, container runtime proxies và đường truy cập gián tiếp.
- [ ] SSH host-key verification không bị bỏ qua; account, MFA/bastion và SSH agent/key được quản trị theo danh tính.
- [ ] CA private key được giữ tại PKI; server/client private keys có owner, secret storage, quyền file, expiry và lịch rotation.
- [ ] Certificate server có SAN khớp endpoint; client certificate có mục đích xác thực phù hợp và được phát theo danh tính riêng.
- [ ] Đã có quy trình xử lý lộ client key, bao gồm đánh giá khả năng revocation thực tế và test chứng minh credential cũ không còn dùng được.
- [ ] Nếu cần quyền read-only hoặc thao tác hạn chế, có authorizer/proxy/service API phù hợp, không cho đường vòng tới daemon API/socket gốc.
- [ ] Untrusted CI/PR jobs không có credential, SSH agent, Docker socket hoặc đường mạng quản trị tới production.
- [ ] Build và release tách identity; image provenance/SBOM/scan/chữ ký được quản lý cùng digest; release workflow không cấp quyền daemon vượt nhu cầu.
- [ ] Có negative tests cho client thiếu/sai cert, server hostname mismatch, network ngoài allowlist, SSH host key sai, API action ngoài role.
- [ ] Các test có `environment`, `identity`, `policy_revision`, `expected`, `observed`, `timestamp`, `owner` và liên kết evidence; không đánh dấu `PASS` khi chỉ biết kết nối thất bại không rõ lý do.
- [ ] Audit cho phép liên kết identity SSH/mTLS/authz với thao tác quản trị và thay đổi container; logs được bảo vệ và có owner.
- [ ] Có cảnh báo listener mới, firewall drift, certificate expiry, client credential không owner, socket mount không được duyệt và thay đổi `dockerd` config.
- [ ] Trước khi sửa daemon config đã kiểm tra xung đột systemd `-H` và `daemon.json`, có canary/maintenance plan và đường khôi phục độc lập.
- [ ] Playbook IR bao phủ cô lập mạng, bảo toàn evidence, rotate key/CA khi cần, đánh giá node/workload, khôi phục từ image đáng tin và test xác minh lại.
- [ ] Threat model được cập nhật khi CI/runner, registry, SSH/PKI, Docker version, firewall, host topology hoặc quyền socket thay đổi.

## Kết luận

**Bảo vệ daemon từ xa là bảo vệ một giao diện quản trị có quyền rất cao**, không chỉ là bật HTTPS trên một cổng TCP. Một thiết kế an toàn bắt đầu bằng **giảm bề mặt tiếp cận**: không mở Docker TCP API nếu không cần; quản lý local socket; chọn SSH có host-key verification cho công việc phù hợp hoặc mTLS được quản lý bài bản khi bắt buộc có HTTP API. Sau đó tiếp tục **giới hạn mạng, danh tính và quyền thao tác**, tách CI build khỏi release, bảo vệ private key, giám sát daemon/node và diễn tập tình huống lộ credential.

Trong `DEVSECOPS_CONTAINER_SECURITY`, một hệ thống chỉ được coi đã giảm rủi ro khi các yêu cầu được **kiểm chứng trong môi trường tương ứng**: người được phép kết nối và thực hiện đúng tác vụ; người ngoài allowlist, thiếu certificate hoặc vượt quyền bị chặn; thay đổi được truy vết; certificate được luân chuyển; sự cố được ứng phó với phạm vi host thực tế. **Xác thực, mã hóa và giới hạn truy cập phải hoạt động cùng nhau**, được kiểm tra định kỳ và cập nhật theo thay đổi của hạ tầng container.
