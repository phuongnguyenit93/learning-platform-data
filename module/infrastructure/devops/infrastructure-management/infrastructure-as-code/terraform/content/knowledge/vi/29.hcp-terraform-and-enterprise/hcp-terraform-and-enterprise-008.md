# Hiểu vai trò agent trong kết nối mạng riêng

## 1. Bài toán kết nối mạng riêng khi chạy Terraform

Nhiều hệ thống hạ tầng không có endpoint công khai. API quản trị có thể chỉ truy cập được từ VPC, mạng nội bộ, private endpoint hoặc data center của tổ chức. Ví dụ:

- Kubernetes API chỉ mở trong mạng riêng.
- Database và dịch vụ nội bộ không có public address.
- Cloud API được truy cập qua private endpoint.
- DNS nội bộ chỉ phân giải được từ mạng doanh nghiệp.
- Hệ thống ảo hóa hoặc thiết bị mạng chỉ cho phép kết nối từ subnet quản trị.
- Registry, module source hoặc API nội bộ cần route và certificate riêng.

HCP Terraform cung cấp control plane để quản lý workspace, state, run queue, policy, approval và lịch sử. Tuy nhiên, nếu Terraform chạy ở môi trường không có đường mạng tới các hệ thống riêng, provider hoặc data source sẽ không thể truy cập chúng.

**HCP Terraform agent** giải quyết bài toán này bằng cách chạy Terraform trong môi trường do tổ chức kiểm soát, nơi đã có kết nối mạng tới các hệ thống cần quản lý. Agent chủ động kết nối ra HCP Terraform để nhận công việc và gửi trạng thái, còn các lệnh Terraform chạy từ môi trường mạng riêng của agent.

Cách làm này cho phép giữ control plane ở HCP Terraform nhưng đặt execution environment gần các tài nguyên riêng.

## 2. Agent là gì và agent làm nhiệm vụ nào?

Agent là một tiến trình chạy trong hạ tầng của tổ chức. Nó xác thực với HCP Terraform thông qua agent token, tham gia một agent pool và nhận các run được phân công cho pool đó.

Trong execution mode dùng agent:

- HCP Terraform tiếp tục quản lý workspace, state, run lifecycle, quyền và approval.
- Agent nhận cấu hình và công việc thực thi từ HCP Terraform.
- Terraform CLI chạy trong môi trường của agent.
- Provider và data source gọi API từ network mà agent có thể truy cập.
- Agent gửi log, trạng thái và kết quả về HCP Terraform.
- State vẫn được quản lý theo mô hình remote state của HCP Terraform.

Agent là cầu nối thực thi giữa control plane và mạng riêng. Nó không phải VPN server, không tự tạo route vào VPC và không làm cho mọi hệ thống nội bộ tự động truy cập được.

## 3. Phân biệt control plane và execution environment

Hai thành phần cần được hiểu riêng:

| Thành phần | Trách nhiệm | Vị trí |
|---|---|---|
| HCP Terraform control plane | Workspace, state, run queue, policy, approval, RBAC và lịch sử | Dịch vụ HCP Terraform |
| Agent | Nhận run, khởi chạy Terraform và truyền log/trạng thái | Máy ảo, container hoặc compute trong mạng tổ chức |
| Provider | Gọi API để đọc/tạo/cập nhật/xóa tài nguyên | Chạy trong execution environment của agent |
| Private services | API, cluster, database hoặc endpoint nội bộ được Terraform quản lý | Mạng riêng của tổ chức |

Khi dùng remote execution thông thường, Terraform chạy trong execution environment do HCP Terraform cung cấp. Khi dùng agent execution, Terraform chạy trên agent trong mạng mà tổ chức quản lý.

Agent không chuyển toàn bộ control plane vào VPC. HCP Terraform vẫn điều phối run và lưu state; agent chỉ cung cấp nơi thực thi có network reachability phù hợp.

## 4. Luồng kết nối của agent

Agent chủ động mở kết nối outbound tới HCP Terraform. Mô hình này thường không yêu cầu HCP Terraform mở kết nối inbound trực tiếp vào VPC của tổ chức.

Luồng khái quát:

~~~mermaid
flowchart LR
    subgraph HCP["HCP Terraform control plane"]
      W["Workspace / Run queue"]
      S["Remote state / Policy / Approval"]
    end

    subgraph PRIVATE["Mạng riêng của tổ chức"]
      A["HCP Terraform agent"]
      T["Terraform CLI"]
      P["Provider / Data source"]
      R["Private API / Cluster / Database"]
      A --> T --> P --> R
    end

    A -- "Outbound TLS connection" --> W
    W -- "Run assignment / configuration" --> A
    A -- "Logs / status / result" --> W
    T -. "State operations through HCP run context" .-> S
~~~

Tùy cách triển khai và dịch vụ được dùng, agent cần truy cập các endpoint HCP Terraform và các nguồn dependency cần thiết. Đường mạng từ agent đến provider API hoặc dịch vụ riêng là đường mạng của tổ chức.

Không nên hiểu sơ đồ là agent tạo một tunnel hai chiều để HCP Terraform truy cập trực tiếp mọi địa chỉ private. Agent nhận việc qua kết nối do chính nó khởi tạo; provider chạy từ agent mới là thành phần gọi các API nội bộ.

## 5. Vì sao không cần mở inbound từ Internet vào VPC?

Trong mô hình agent, tiến trình agent khởi tạo kết nối ra HCP Terraform qua TLS. Agent duy trì kết nối hoặc cơ chế liên lạc được dịch vụ hỗ trợ để nhận run và gửi kết quả.

Nhờ đó, tổ chức thường có thể:

- Giữ private API không có public ingress.
- Không mở cổng quản trị từ Internet vào VPC chỉ để HCP Terraform gọi provider.
- Dùng firewall egress policy để kiểm soát đích kết nối.
- Đặt agent trong subnet quản trị hoặc network segment riêng.
- Dùng private DNS và route nội bộ cho các endpoint của provider.

Điều này không có nghĩa mạng agent không cần firewall. Agent vẫn cần outbound tới HCP Terraform, provider registry hoặc mirror, module source và các dịch vụ mà cấu hình cần dùng.

Nếu môi trường yêu cầu proxy outbound, TLS inspection hoặc egress allowlist, hãy cấu hình theo yêu cầu mạng của tổ chức và tài liệu phiên bản agent đang chạy.

## 6. Agent pool là gì?

Agent pool là nhóm logic chứa các agent được đăng ký trong một tổ chức HCP Terraform. Workspace được cấu hình để sử dụng một pool cụ thể khi execution mode là Agent.

Một pool có thể có nhiều agent để tăng khả năng xử lý run đồng thời. Mỗi agent thực hiện một công việc tại một thời điểm; khi không còn agent sẵn sàng, run có thể phải chờ cho đến khi có capacity.

Có thể phân pool theo ranh giới:

- Mạng production và mạng non-production.
- Cloud account hoặc subscription.
- Khu vực địa lý hoặc data center.
- Nhóm vận hành hoặc domain ứng dụng.
- Mức độ nhạy cảm và quyền truy cập của workload.
- Mạng có private endpoint hoặc proxy khác nhau.

Ví dụ:

~~~text
Organization
├── agent-pool-dev
│   ├── agent-dev-01
│   └── agent-dev-02
├── agent-pool-staging
│   └── agent-staging-01
└── agent-pool-production
    ├── agent-prod-01
    └── agent-prod-02
~~~

Mỗi workspace nên gắn với pool có network access và quyền phù hợp. Không gắn workspace production vào pool chỉ có route tới dev hoặc ngược lại.

## 7. Agent token và xác thực agent

Khi tạo agent pool, HCP Terraform cung cấp cơ chế tạo token để agent đăng ký và xác thực với pool. Token này là bí mật vận hành và phải được bảo vệ như credential.

Cần phân biệt:

- **Agent token:** xác thực tiến trình agent với HCP Terraform và pool.
- **Cloud credential:** xác thực provider với AWS, Azure, Google Cloud hoặc API khác.
- **Backend credential:** xác thực tới state backend nếu kiến trúc có backend riêng.
- **Application secret:** bí mật mà workload được triển khai sẽ dùng.

Agent token không tự cấp quyền tạo EC2, cập nhật Kubernetes hoặc đọc database. Các quyền đó đến từ credential và policy mà Terraform/provider sử dụng trong execution environment.

Một agent token bị lộ có thể cho phép một tiến trình khác tham gia pool. Vì vậy:

- Không commit token vào Git.
- Không ghi token vào Dockerfile hoặc image layer.
- Không đưa token vào log hoặc output debug.
- Dùng secret store hoặc cơ chế secret injection của nền tảng chạy agent.
- Giới hạn quyền đọc secret cho đúng service identity.
- Thu hồi hoặc tạo lại token khi nghi ngờ bị lộ.
- Không dùng chung token giữa các tổ chức hoặc môi trường có ranh giới tin cậy khác nhau.

## 8. Đặt agent ở đâu trong mạng riêng?

Agent cần chạy ở vị trí có đủ route và quyền truy cập tới cả control plane lẫn tài nguyên mục tiêu.

Một số vị trí triển khai:

| Vị trí | Khi phù hợp | Lưu ý |
|---|---|---|
| VM trong private subnet | Cần môi trường ổn định và dễ quản trị | Quản lý OS, patch, disk và service lifecycle |
| Container trên VM | Muốn đóng gói runtime và dependency | Quản lý image, volume, secret và update |
| Kubernetes trong cluster quản trị | Tổ chức đã có nền tảng orchestration | Cần giới hạn service account, namespace và egress |
| Compute trong data center | Quản lý hệ thống on-premises | Cần route tới HCP Terraform qua firewall/proxy |
| Mạng quản trị chuyên dụng | Resource có quyền truy cập nhạy cảm | Cần tách pool và policy theo trust boundary |

Đặt agent gần hệ thống cần quản lý giúp giảm phụ thuộc vào public ingress hoặc các jump host thủ công. Tuy nhiên, không nên đặt agent vào subnet có quyền truy cập rộng hơn mức cần thiết.

## 9. Các luồng mạng cần kiểm tra

Trước khi đăng ký agent, hãy vẽ rõ luồng kết nối:

| Nguồn | Đích | Mục đích |
|---|---|---|
| Agent | HCP Terraform service | Nhận run, gửi log và trạng thái |
| Agent | Provider API/private endpoint | Terraform quản lý cloud resource hoặc hệ thống nội bộ |
| Agent | Provider registry hoặc mirror | Tải provider plugin khi init |
| Agent | Module registry/Git source | Lấy module dependency nếu execution cần |
| Agent | Internal DNS | Phân giải private hostname |
| Agent | Proxy hoặc certificate service | Tuân thủ chính sách outbound của tổ chức |
| Agent | Secret manager | Lấy credential nếu module/provider cần và được cấp quyền |

Các hostname và endpoint cụ thể phụ thuộc HCP Terraform region, dịch vụ, registry, VCS source và cấu hình mạng. Hãy dùng tài liệu kết nối của nền tảng đang triển khai để tạo allowlist chính xác.

Không mở toàn bộ outbound Internet chỉ để agent chạy được. Hãy xác định đích thực sự cần thiết và kiểm tra log firewall/DNS khi có lỗi.

## 10. Phân biệt đường điều khiển và đường dữ liệu

Có hai nhóm kết nối chính:

- **Control channel:** agent liên lạc với HCP Terraform để nhận nhiệm vụ và gửi trạng thái.
- **Execution/data path:** Terraform CLI và provider truy cập API, registry, module source, DNS và dịch vụ nội bộ.

Hai đường này có thể có chính sách mạng khác nhau. Một agent có thể đăng ký thành công với HCP Terraform nhưng plan vẫn thất bại vì không truy cập được Kubernetes API hoặc private DNS.

Ngược lại, agent có thể truy cập provider API nhưng không nhận được run nếu firewall chặn kết nối tới HCP Terraform.

Khi troubleshooting, hãy kiểm tra riêng từng đường thay vì chỉ kiểm tra một lệnh ping hoặc một kết nối HTTPS.

## 11. Cấu hình workspace sử dụng agent pool

Sau khi pool và agent sẵn sàng, workspace cần được cấu hình dùng execution mode Agent và chọn pool phù hợp.

Quy trình khái quát:

1. Tạo agent pool trong organization.
2. Tạo token cho pool.
3. Triển khai một hoặc nhiều agent trong mạng phù hợp.
4. Xác nhận agent xuất hiện ở trạng thái sẵn sàng trong pool.
5. Mở workspace cần chạy Terraform.
6. Chọn execution mode là Agent.
7. Gán workspace vào agent pool đã tạo.
8. Chạy một plan thử nghiệm.
9. Xác minh log, provider connectivity và state behavior.
10. Mở rộng sang các workspace khác sau khi kiểm chứng.

Một workspace dùng agent pool cần có pool hoạt động và đủ capacity. Nếu pool không có agent sẵn sàng, run có thể chờ hoặc không được xử lý.

Tên mục cài đặt có thể thay đổi theo giao diện HCP Terraform và Terraform Enterprise. Hãy kiểm tra hướng dẫn sản phẩm hiện hành khi cấu hình organization/workspace.

## 12. Chạy Terraform trong mạng riêng

Khi run được phân công, agent nhận cấu hình và khởi chạy Terraform trong execution environment của nó. Các provider và data source thực hiện kết nối từ máy agent.

Ví dụ cấu hình provider Kubernetes:

~~~hcl
provider "kubernetes" {
  host                   = var.kubernetes_api_endpoint
  cluster_ca_certificate = base64decode(var.kubernetes_cluster_ca)
  token                  = var.kubernetes_token
}
~~~

Nếu API endpoint chỉ phân giải và truy cập được từ private network, agent phải có:

- Route tới subnet hoặc private endpoint.
- DNS resolver có bản ghi nội bộ phù hợp.
- Firewall cho phép kết nối tới port API.
- Certificate chain được tin cậy.
- Credential có quyền cần thiết.
- Phiên bản provider tương thích với API.

Ví dụ này chỉ minh họa network requirement. Không nên truyền token Kubernetes tĩnh qua variable nếu có thể dùng workload identity hoặc cơ chế credential ngắn hạn phù hợp.

## 13. Agent không thay thế provider credential

Agent token chỉ xác thực agent với HCP Terraform. Nó không đại diện cho quyền cloud mà Terraform cần.

Provider credential có thể đến từ:

- Workload identity hoặc OIDC federation.
- IAM role gắn với VM/compute identity.
- Service account hoặc managed identity.
- Credential chain của SDK.
- Secret store được bảo vệ.
- Cơ chế xác thực nội bộ của provider.

Ví dụ AWS provider có thể dùng credential chain của SDK:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

Nếu agent chạy trên compute có IAM role phù hợp, AWS SDK có thể lấy credential từ môi trường đó theo cấu hình. Cần bảo đảm role chỉ có quyền cho đúng resource và account.

Không đưa static cloud access key vào agent image hoặc Terraform code. Một agent có thể phục vụ nhiều workspace; vì vậy cần cân nhắc rất kỹ quyền mặc định của machine identity.

## 14. Tách agent pool theo trust boundary

Một agent có thể có đường mạng tới nhiều hệ thống. Nếu dùng chung pool cho workspace có mức độ tin cậy khác nhau, một cấu hình không đáng tin có thể khai thác quyền network hoặc credential mà agent host có thể truy cập.

Nên tách pool theo các ranh giới như:

- Production so với non-production.
- Tenant hoặc business unit.
- Account/subscription.
- Mạng quản trị và mạng ứng dụng.
- Workload có quyền đọc secret so với workload không cần.
- Hệ thống có yêu cầu compliance khác nhau.

Ví dụ, agent pool production chỉ nên có route tới các endpoint production cần quản lý, và chỉ workspace được phê duyệt mới được gán vào pool đó.

Không xem agent pool chỉ là cách tăng concurrency. Pool còn là ranh giới thực thi và network trust.

## 15. Least privilege cho agent host

Agent host cần quyền để:

- Chạy tiến trình agent.
- Đọc agent token từ secret injection.
- Tải cấu hình và dependency cần thiết.
- Chạy Terraform CLI và provider plugin.
- Kết nối tới endpoint được cho phép.
- Ghi log và dữ liệu tạm trong phạm vi cần thiết.

Agent không nên chạy bằng quyền root nếu không cần. Trên VM hoặc container, hãy dùng user riêng, filesystem permission hẹp, hạn chế capabilities và không mount Docker socket hoặc host path nhạy cảm nếu không có lý do rõ ràng.

Cũng cần kiểm soát quyền của workload trên agent. Provider plugin, module, provisioner và external data source có thể thực thi mã trong context của agent. Vì vậy, người có quyền thay đổi cấu hình được chạy trên pool thực chất có thể tác động tới execution environment và network mà pool truy cập.

## 16. Chạy agent bằng container

Container giúp chuẩn hóa môi trường và dễ quản lý phiên bản. Có thể chạy agent bằng image chính thức của HashiCorp, với version được pin theo chính sách của tổ chức.

Ví dụ minh họa:

~~~bash
docker run -d \
  --name tfc-agent \
  --restart unless-stopped \
  --env TFC_AGENT_TOKEN \
  hashicorp/tfc-agent:<pinned-version>
~~~

Trong ví dụ, biến môi trường `TFC_AGENT_TOKEN` đã được cung cấp an toàn cho Docker daemon. Không thay placeholder bằng token thật trong tài liệu hoặc commit file chứa secret.

Các điểm cần chú ý:

- Pin agent image version hoặc digest thay vì dùng tag mutable.
- Lấy token từ secret manager hoặc secret injection.
- Giới hạn quyền container.
- Dùng filesystem tạm hoặc volume được bảo vệ.
- Giới hạn CPU/memory để tránh ảnh hưởng workload khác.
- Cấu hình restart policy và health monitoring.
- Thu thập log mà không lộ token.
- Cập nhật agent theo quy trình có kiểm thử.

Không bake token vào image bằng `ENV` hoặc `ARG` trong Dockerfile vì token có thể tồn tại trong image metadata hoặc layer.

## 17. Triển khai nhiều agent để tăng capacity

Một agent xử lý một run tại một thời điểm. Khi nhiều workspace cùng gửi run vào một pool, số agent sẵn sàng ảnh hưởng trực tiếp tới thời gian chờ.

Ví dụ:

~~~text
agent-pool-production
  agent-prod-01  -> đang xử lý run A
  agent-prod-02  -> đang xử lý run B
  agent-prod-03  -> sẵn sàng nhận run C
~~~

Khi pool có nhiều agent, HCP Terraform có thể phân phối công việc tới agent có capacity. Điều này tăng khả năng xử lý song song giữa các workspace, nhưng không có nghĩa một workspace sẽ tự động chạy nhiều apply đồng thời trên cùng state.

Hãy xác định capacity dựa trên:

- Số workspace có run thường xuyên.
- Thời gian trung bình của plan/apply.
- Tần suất VCS-triggered run.
- Giờ cao điểm.
- Tài nguyên CPU, RAM và network của agent host.
- Quota API và giới hạn dịch vụ nội bộ.
- Yêu cầu cách ly môi trường.

Không scale agent chỉ dựa vào số lượng workspace. Cần theo dõi queue time, agent utilization, run duration và lỗi provider.

## 18. Availability và vận hành agent pool

Agent là thành phần trong đường thực thi. Nếu tất cả agent trong pool dừng, run có thể bị chờ dù HCP Terraform control plane vẫn hoạt động bình thường.

Các biện pháp:

- Chạy nhiều agent khi workload cần high availability hoặc concurrency.
- Đặt agent trên host hoặc failure domain khác nhau.
- Theo dõi trạng thái agent và tiến trình.
- Dùng process supervisor hoặc orchestration restart policy.
- Giám sát disk, memory, CPU và network.
- Có quy trình thay agent bị lỗi.
- Giữ agent version tương thích với nền tảng.
- Kiểm tra token và connectivity sau khi restart.

Nhiều agent trong cùng một host không bảo vệ khỏi sự cố host. Nếu cần chịu lỗi máy hoặc zone, đặt agent trên các failure domain khác nhau.

## 19. Agent và private DNS

Private API thường dùng hostname chỉ phân giải trong mạng nội bộ. Agent cần dùng đúng DNS resolver và search domain của môi trường.

Một số lỗi phổ biến:

- Agent dùng DNS public nên không tìm thấy private hostname.
- Split-horizon DNS trả địa chỉ khác với môi trường mong đợi.
- Resolver không có route tới DNS server nội bộ.
- Certificate hostname không khớp tên truy cập.
- TTL hoặc cache DNS khiến agent dùng địa chỉ cũ.
- Container không kế thừa DNS config như host.

Khi kiểm tra, hãy thực hiện từ chính execution environment của agent. Việc hostname phân giải được trên laptop developer không chứng minh container/VM agent cũng phân giải được.

Không sửa provider endpoint thành IP tĩnh chỉ để vượt lỗi DNS nếu kiến trúc yêu cầu hostname và TLS validation.

## 20. Proxy, firewall và TLS

Môi trường enterprise thường yêu cầu agent đi qua outbound proxy hoặc firewall egress.

Cần kiểm tra:

- Agent có kết nối TLS tới HCP Terraform endpoints không?
- Proxy có hỗ trợ các kiểu kết nối mà agent cần không?
- Certificate chain của proxy có được trust trong agent runtime không?
- Firewall có chặn provider API/private endpoint không?
- DNS có phân giải đúng khi đi qua proxy không?
- Provider plugin có cần truy cập registry hoặc mirror không?
- Internal API có yêu cầu client certificate hoặc custom CA không?

Không tắt TLS verification để xử lý lỗi certificate. Hãy cài CA certificate phù hợp và cấu hình trust store của runtime/provider.

Nếu bật TLS inspection, cần xác minh agent và mọi công cụ chạy bên trong có thể xác minh certificate chain được proxy phát hành. Không đưa private key CA vào image dùng chung.

## 21. Agent truy cập provider registry và module source

Agent cần chạy Terraform CLI, vì vậy execution environment phải có dependency cần thiết:

- Terraform CLI version đúng.
- Provider plugin theo `.terraform.lock.hcl`.
- Module source theo cấu hình.
- Private registry credential nếu cần.
- Network access tới registry hoặc mirror.
- CA/proxy phù hợp.

Nếu mạng private không cho phép truy cập public registry, tổ chức có thể dùng provider mirror hoặc registry nội bộ theo kiến trúc được hỗ trợ.

Ví dụ cấu hình provider installation mirror trong CLI configuration:

~~~hcl
provider_installation {
  filesystem_mirror {
    path    = "/opt/terraform/provider-mirror"
    include = ["registry.terraform.io/*/*"]
  }

  direct {
    exclude = ["registry.terraform.io/*/*"]
  }
}
~~~

File CLI configuration này thuộc môi trường agent, không phải Terraform module HCL. Cần bảo đảm mirror có đủ provider version và checksum theo lock file.

Module source cũng cần được truy cập từ agent hoặc được cung cấp qua cơ chế phù hợp. Không giả định agent tự có quyền đọc mọi private Git repository chỉ vì agent đã đăng ký với HCP Terraform.

## 22. Agent không tự giải quyết private VCS connectivity

Cần phân biệt nguồn cấu hình và execution network.

HCP Terraform có thể tích hợp VCS để nhận thay đổi từ repository và tạo run. Agent giúp Terraform thực thi trong mạng riêng, nhưng không nên giả định việc có agent tự động giải quyết mọi vấn đề kết nối từ HCP Terraform control plane tới VCS server riêng.

Nếu VCS server chỉ truy cập nội bộ, hãy kiểm tra phương thức tích hợp VCS được hỗ trợ, yêu cầu network connectivity và cách phân phối configuration version. Agent execution và private VCS integration là hai vấn đề kiến trúc liên quan nhưng khác nhau.

Đối với private module source hoặc provider mirror mà Terraform CLI cần tải trong lúc run, hãy kiểm tra kết nối từ agent tới nguồn đó.

## 23. Agent và remote state

Khi workspace dùng HCP Terraform làm remote state, HCP Terraform tiếp tục quản lý state version và locking theo run context. Agent thực thi Terraform trong mạng riêng nhưng không biến state thành local state lâu dài trên agent host.

Điều này có một số lợi ích:

- State và lịch sử run tập trung ở control plane.
- Quyền truy cập workspace và state vẫn theo RBAC của HCP Terraform.
- Agent không cần trở thành nơi lưu trữ state lâu dài.
- Nhiều agent trong pool có thể thực thi các run theo cơ chế điều phối của HCP Terraform.

Tuy nhiên, execution environment vẫn có thể tạm thời xử lý dữ liệu nhạy cảm từ cấu hình, provider hoặc plan. Cần bảo vệ filesystem, log, cache và host lifecycle.

Nếu cấu hình dùng backend khác ngoài HCP Terraform, credential và network requirement của backend đó cần được thiết kế riêng. Agent không tự cấp quyền backend.

## 24. Quyền cloud và quyền truy cập private service

Agent host có network route không đồng nghĩa Terraform có quyền gọi API. Cần đồng thời thỏa mãn:

1. Có route và firewall path.
2. DNS phân giải đúng.
3. TLS certificate được xác minh.
4. Credential hợp lệ.
5. IAM/RBAC cho phép hành động.
6. Provider endpoint và version đúng.

Ví dụ, agent có thể kết nối tới Kubernetes API nhưng provider bị từ chối vì token thiếu quyền đọc namespace. Hoặc credential có quyền đầy đủ nhưng route tới private endpoint bị firewall chặn.

Hãy phân loại lỗi theo network, DNS, TLS, authentication, authorization và provider schema để tìm đúng nguyên nhân.

## 25. Quan sát agent và run

Cần theo dõi cả trạng thái agent lẫn trạng thái run:

**Agent health**

- Agent có đang online/ready không?
- Agent version có phù hợp không?
- Agent có kết nối HCP Terraform ổn định không?
- Host còn đủ CPU, RAM và disk không?
- Token có bị thu hồi hoặc cấu hình sai không?
- Có lỗi DNS, proxy hoặc TLS không?

**Run health**

- Run có được đưa vào queue không?
- Pool có agent sẵn sàng không?
- Terraform init có tải được provider/module không?
- Provider có kết nối được private endpoint không?
- Plan/apply có bị từ chối do IAM/RBAC không?
- State lock có được lấy và nhả đúng không?
- Log có chỉ ra lỗi ở control channel hay execution path không?

Không chỉ dựa vào trạng thái “agent online”. Agent online chứng minh nó liên lạc được với control plane ở mức cần thiết, không chứng minh mọi private API đều truy cập được.

## 26. Troubleshooting theo lớp

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
|---|---|---|
| Agent không xuất hiện trong pool | Token/control channel | Kiểm tra token, organization/pool và outbound TLS |
| Agent online nhưng run chờ lâu | Pool capacity/queue | Kiểm tra số agent, run queue và workspace assignment |
| Agent nhận run nhưng init thất bại | Registry/module dependency | Kiểm tra DNS, proxy, mirror, lock file và credentials |
| Provider timeout | Network path | Kiểm tra route, firewall, private endpoint và DNS |
| TLS handshake failure | Certificate/proxy | Kiểm tra CA trust, hostname và TLS inspection |
| API trả 401 | Authentication | Kiểm tra token hoặc cloud credential |
| API trả 403 | Authorization | Kiểm tra IAM/RBAC và resource scope |
| Private hostname không resolve | DNS | Kiểm tra resolver từ chính agent runtime |
| Agent dừng giữa run | Host/runtime | Kiểm tra OOM, disk, process supervisor và host events |
| Run bị lock hoặc stale | State/run lifecycle | Kiểm tra workspace queue, state lock và run trước đó |

Khi troubleshooting, ghi nhận run ID, workspace, agent name, thời điểm và lớp lỗi. Không gửi agent token, cloud credential hoặc raw state vào ticket/log công khai.

## 27. Những giới hạn cần hiểu

Agent giúp đưa execution vào mạng riêng, nhưng không giải quyết mọi vấn đề kết nối hoặc bảo mật:

- Không tự tạo VPN hoặc route tới private subnet.
- Không tự cấp credential cho provider.
- Không thay thế IAM/RBAC.
- Không làm cho HCP Terraform control plane truy cập trực tiếp mọi private endpoint.
- Không tự giải quyết private VCS integration.
- Không loại bỏ nhu cầu truy cập registry/module source.
- Không thay thế state locking hoặc workspace access control.
- Không làm cho provider plugin và mã cấu hình trở nên đáng tin.
- Không bảo đảm high availability nếu chỉ có một agent/host.
- Không bảo vệ dữ liệu tạm nếu agent host và filesystem không được bảo vệ.

Cần thiết kế network, identity, execution và state như các lớp độc lập nhưng phối hợp với nhau.

## 28. Checklist triển khai agent cho mạng riêng

**Kiến trúc**

- Đã xác định API/private endpoint nào Terraform cần truy cập chưa?
- Agent được đặt trong subnet hoặc network segment phù hợp chưa?
- Control plane và execution path đã được phân biệt chưa?
- Workspace đã được gán đúng agent pool chưa?
- Có tách pool theo production/non-production và trust boundary không?

**Kết nối**

- Agent có outbound TLS tới HCP Terraform không?
- DNS, proxy và CA trust đã đúng chưa?
- Có route tới provider API/private endpoint không?
- Provider registry, module source hoặc mirror có truy cập được không?
- VCS connectivity đã được đánh giá riêng chưa?

**Danh tính và quyền**

- Agent token được lưu an toàn và có quy trình thu hồi chưa?
- Cloud credential có tách khỏi agent token không?
- Agent host và provider role có least privilege không?
- Workspace được phép dùng pool đã được kiểm soát chưa?
- Có tránh chạy mã không tin cậy trên pool production không?

**Vận hành**

- Agent có monitoring và restart policy không?
- Capacity có đáp ứng số run đồng thời không?
- Có nhiều agent trên các failure domain khi cần HA không?
- Agent version có được quản lý và cập nhật không?
- Có log và runbook cho network, DNS, TLS, IAM và cleanup không?

## 29. Ghi nhớ

HCP Terraform agent cho phép Terraform chạy trong mạng riêng do tổ chức kiểm soát, trong khi HCP Terraform tiếp tục quản lý workspace, run lifecycle, policy, approval và remote state. Agent chủ động kết nối outbound tới control plane, nhận run và gửi log/trạng thái; Terraform CLI và provider chạy từ môi trường agent nên có thể truy cập private API, DNS và endpoint mà mạng của agent cho phép.

Agent pool là ranh giới nhóm thực thi và capacity. Hãy gán workspace vào pool phù hợp, tách pool theo trust boundary, bảo vệ agent token, cấp cloud credential riêng với quyền tối thiểu và kiểm soát outbound network. Agent online không chứng minh provider API đã truy cập được; cần kiểm tra riêng control channel, registry/module source, DNS, route, TLS, authentication và authorization.

Agent không phải VPN, không tự cấp quyền provider và không làm HCP Terraform control plane truy cập trực tiếp vào mạng nội bộ. Thiết kế tốt kết hợp agent placement, egress policy, identity federation, state/RBAC, monitoring và quy trình vận hành để triển khai hạ tầng riêng một cách có kiểm soát.
