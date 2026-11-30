# Nhận diện thay đổi mạng có thể ngắt quyền truy cập của tiến trình Terraform

Terraform cần kết nối mạng trong suốt quá trình làm việc. Tiến trình Terraform phải đọc và ghi state qua backend, gọi API của cloud provider, tải provider/module khi khởi tạo và đôi khi kết nối trực tiếp tới máy đích qua provisioner hoặc công cụ kiểm thử. Nếu một thay đổi mạng làm mất một trong các đường kết nối này, lệnh `plan` hoặc `apply` có thể thất bại giữa chừng. Tài nguyên trên cloud thậm chí có thể đã thay đổi trong khi state chưa được cập nhật đầy đủ.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, thay đổi mạng có thể ảnh hưởng chính runner đang thực thi Terraform. Bài học này giúp xác định các đường kết nối cần bảo vệ, nhận diện rủi ro từ route, NAT, firewall, security group, DNS, proxy và private endpoint; sau đó thiết kế thứ tự triển khai để tiến trình Terraform vẫn truy cập được provider API và backend cho tới khi hoàn tất.

## Mục tiêu

Sau bài học, người học có thể:

- Liệt kê các hệ thống mà tiến trình Terraform cần truy cập trong một run.
- Phân biệt kết nối tới backend/state, provider API, VCS/registry và máy đích.
- Xác định runner đang chạy local, remote hoặc qua agent và hiểu khác biệt về network path.
- Phân tích tác động của route table, NAT, firewall, security group, DNS, proxy và private endpoint.
- Nhận diện thời điểm một thay đổi mạng có thể làm đứt kết nối giữa `plan`, `apply` và ghi state.
- Giải thích vì sao Terraform dependency graph không tự bảo đảm runner luôn còn đường mạng.
- Thiết kế triển khai theo giai đoạn, có đường quản trị dự phòng và kiểm tra kết nối.
- Xử lý an toàn khi provider operation đã thay đổi tài nguyên nhưng tiến trình mất kết nối.
- Lập checklist review thay đổi mạng trước khi apply.

## 1. Terraform cần những kết nối nào?

Một Terraform run có thể sử dụng nhiều đường kết nối độc lập. Khi điều tra rủi ro, đừng chỉ nhìn vào mạng của workload được tạo; hãy xác định mạng của chính tiến trình Terraform và các dịch vụ mà nó phụ thuộc.

| Đích kết nối | Mục đích | Ví dụ |
| --- | --- | --- |
| State backend | Đọc/ghi state, lấy và giải phóng lock | HCP Terraform, S3, Azure Storage, GCS hoặc backend khác |
| Provider API | Đọc trạng thái và tạo/cập nhật/xóa resource | AWS EC2 API, Azure Resource Manager, Google Cloud APIs |
| VCS | Checkout source hoặc nhận cấu hình khi pipeline khởi chạy | GitHub, GitLab, Bitbucket |
| Provider/module registry | Tải provider plugin và module source khi `init` | Terraform Registry hoặc private registry |
| HCP Terraform/TFE control plane | Nhận run, báo trạng thái và trao đổi với agent | HCP Terraform API và agent service |
| Target host/service | Thực hiện remote provisioner hoặc kiểm thử trực tiếp | SSH, WinRM, HTTP health endpoint |
| DNS/NTP/identity | Phân giải tên, xác thực hoặc đồng bộ thời gian | DNS resolver, OIDC endpoint, identity service |

Một thay đổi mạng có thể chỉ ảnh hưởng một số đường trong bảng. Ví dụ, chặn outbound tới provider API có thể làm provider call thất bại dù backend vẫn truy cập được. Ngược lại, runner có thể gọi cloud API thành công nhưng không ghi được state vì đường tới backend bị mất.

## 2. Vẽ network path của runner trước khi thay đổi

Hãy xác định vị trí thực thi trước khi đánh giá tác động. Một pipeline local trên máy quản trị, remote run trong HCP Terraform và agent đặt trong private subnet có các network path khác nhau.

```mermaid
flowchart LR
    R[Terraform runner] -->|HTTPS| B[State backend]
    R -->|HTTPS| P[Cloud provider API]
    R -->|HTTPS| V[VCS / module registry]
    R -->|DNS / identity| D[DNS and identity services]
    R -->|SSH / WinRM / HTTP, if used| T[Target hosts]
    C[CI or HCP control plane] --> R
```

Trước khi sửa route, firewall hoặc endpoint, hãy trả lời:

- Runner nằm ở subnet, VPC/VNet, project hoặc network segment nào?
- Default route hiện tại đi qua NAT, internet gateway, VPN, transit gateway hay firewall nào?
- Backend endpoint được truy cập qua public endpoint hay private endpoint?
- Provider API endpoint có dùng public DNS, private DNS hoặc proxy không?
- Runner có cần tải module/provider từ registry hoặc VCS trong run này không?
- Có remote provisioner hoặc health check cần kết nối tới workload không?
- Có DNS resolver, identity endpoint hoặc proxy nào dùng chung không?
- Đường dự phòng nào còn hoạt động nếu route chính bị thay đổi?

Không suy ra vị trí runner từ vị trí của resource được triển khai. Runner có thể nằm trong mạng CI riêng, trong mạng agent hoặc trên máy quản trị bên ngoài cloud account đang quản lý.

## 3. Phân biệt network của runner với network của workload

Đây là phân biệt quan trọng nhất khi review network change:

- **Runner network:** mạng mà tiến trình Terraform dùng để gọi backend, provider API, registry và target host.
- **Workload network:** mạng mà ứng dụng, database, VM hoặc container sau khi tạo sẽ sử dụng.

Ví dụ, Terraform runner nằm trong subnet quản trị có outbound tới AWS API qua NAT. Nó đang tạo một VPC mới với private subnet không có Internet route. Việc private subnet của workload không có Internet không nhất thiết ảnh hưởng runner. Nhưng nếu cùng một apply thay route của subnet quản trị đang chứa runner, tiến trình có thể mất kết nối tới API hoặc backend.

Một số kiến trúc đặt runner trong chính network mà Terraform quản lý. Khi đó, thay đổi network có thể tự tác động tới đường điều khiển của nó. Cần coi đây là self-management risk và có phương án triển khai an toàn riêng.

## 4. Local, remote và agent execution

### Local execution

Terraform CLI chạy trên máy của người vận hành hoặc runner do tổ chức quản lý. Các kết nối tới backend, provider API, registry và target đi từ máy đó hoặc network namespace của nó.

Rủi ro thường gặp:

- VPN bị ngắt khi thay route hoặc firewall.
- Máy runner mất default route hoặc DNS.
- Proxy environment bị thay đổi.
- Firewall outbound chặn endpoint provider/backend.
- Runner bị thay subnet hoặc security group trong lúc apply.

### Remote execution

Với remote execution trên HCP Terraform/Terraform Enterprise, lệnh Terraform chạy trong môi trường thực thi do nền tảng quản lý. Máy tính local chủ yếu gửi cấu hình/run request và nhận kết quả. Thay đổi route trên máy local thường không trực tiếp làm đứt provider API path của remote runner, nhưng có thể làm người vận hành mất giao diện hoặc kết nối tới control plane.

### Agent execution

Agent chạy trong network do tổ chức quản lý, thường được đặt gần private resources hoặc private API endpoints. Agent cần đường outbound tới HCP Terraform/TFE control plane theo yêu cầu nền tảng, đồng thời cần truy cập backend và provider API tương ứng.

Nếu Terraform đang chạy qua agent trong private subnet, thay route/NAT/DNS/firewall của subnet đó có thể làm mất cả kết nối điều khiển agent lẫn kết nối tới provider/backend. Cần kiểm tra agent network path riêng, không chỉ đường từ laptop tới HCP Terraform.

## 5. Những thay đổi mạng có rủi ro cao

Các thay đổi sau cần được xem xét đặc biệt khi runner phụ thuộc vào cùng network:

- Xóa hoặc thay default route `0.0.0.0/0` hoặc `::/0`.
- Thay NAT gateway, NAT instance hoặc egress firewall.
- Thay route tới transit gateway, VPN gateway, peering hoặc private WAN.
- Thay security group hoặc network security group của runner.
- Thay network ACL hoặc firewall rule outbound.
- Tắt private endpoint hoặc thay private DNS zone.
- Đổi DNS resolver, DNS forwarder hoặc DNS search domain.
- Đổi HTTP/HTTPS proxy hoặc certificate inspection.
- Thay subnet của runner, agent hoặc CI worker.
- Thay IP allowlist của backend, registry hoặc provider API proxy.
- Xóa route tới identity endpoint hoặc dịch vụ xác thực.

Mức độ rủi ro phụ thuộc network path thực tế. Xóa route tới Internet gateway có thể không ảnh hưởng runner nếu runner dùng private endpoint đầy đủ; nhưng thay route tới NAT có thể làm runner mất mọi outbound HTTPS nếu không có đường khác.

## 6. Default route và NAT gateway

Runner trong private subnet thường dùng NAT gateway hoặc egress firewall để truy cập endpoint public. Nếu thay default route sang một target không hoạt động, runner có thể không còn truy cập được provider API, registry hoặc backend public.

Ví dụ AWS route table:

```hcl
resource "aws_route" "private_default" {
  route_table_id         = aws_route_table.private.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.egress.id
}
```

Thay `nat_gateway_id`, xóa route hoặc thay route table association có thể thay đổi đường outbound của mọi instance trong subnet, bao gồm runner nếu runner nằm tại đó.

Trước khi apply, kiểm tra:

- Runner có đang ở subnet dùng route table này không?
- NAT gateway mới đã ở trạng thái available chưa?
- NAT gateway có public subnet, Elastic IP và route phù hợp không?
- Security group/NACL có cho phép outbound và return traffic không?
- DNS có phân giải được endpoint cần truy cập không?
- Có private endpoint thay thế cho provider/backend không?
- Có thể kiểm tra egress từ runner trước khi xóa đường cũ không?

Không xóa NAT cũ trong cùng giai đoạn tạo NAT mới nếu chưa xác nhận đường mới hoạt động và runner không còn phụ thuộc đường cũ.

## 7. Route tới provider API và state backend

Provider API và state backend có thể nằm ở hai mạng hoặc hai dịch vụ khác nhau. Cần kiểm tra cả hai.

Ví dụ:

```text
Terraform runner
  ├── HTTPS -> AWS API endpoint
  ├── HTTPS -> S3 state bucket endpoint
  └── HTTPS -> lock service (nếu backend sử dụng riêng)
```

Nếu runner mất kết nối provider API trước khi resource operation hoàn tất, provider call có thể timeout hoặc trả lỗi. Nếu runner mất kết nối backend khi ghi state, cloud resource có thể đã được thay đổi nhưng state chưa được cập nhật như mong đợi.

State backend có thể dùng endpoint public, private endpoint, service endpoint hoặc mạng riêng tùy kiến trúc. Một số backend sử dụng dịch vụ khóa riêng hoặc cơ chế lock nằm cùng storage. Hãy kiểm tra toàn bộ dependency của backend, không chỉ URL lưu state.

## 8. Security group, firewall và network ACL

Firewall rule có thể làm gián đoạn Terraform dù route table vẫn đúng.

Những lỗi phổ biến:

- Outbound TCP 443 bị chặn.
- DNS UDP/TCP 53 tới resolver bị chặn.
- Return traffic bị NACL chặn do ephemeral ports.
- Security group của endpoint không cho phép source từ runner.
- Firewall chỉ allowlist IP cũ của NAT hoặc proxy.
- TLS inspection thay certificate khiến client/provider không tin cậy CA.
- Rule mới chỉ cho phép traffic một chiều.

Ví dụ security group egress:

```hcl
resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.runner.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
  description       = "HTTPS egress for runner dependencies"
}
```

Đây chỉ là ví dụ minh họa. Trong môi trường production, có thể cần giới hạn destination bằng prefix list, private endpoint hoặc egress proxy thay vì mở HTTPS tới toàn Internet.

Không xóa rule cũ trước khi xác minh rule mới cho phép runner truy cập đủ các endpoint cần thiết. Với NACL stateless, phải xem cả chiều đi và chiều về; security group stateful có hành vi khác.

## 9. DNS và private endpoint

Một route có thể tồn tại nhưng Terraform vẫn không kết nối được nếu DNS phân giải sai hoặc private DNS được cấu hình không phù hợp.

Các thay đổi rủi ro:

- Thay resolver trong VPC/VNet.
- Xóa private hosted zone hoặc private DNS zone.
- Tắt private DNS trên interface endpoint.
- Thay conditional forwarder hoặc DNS peering.
- Đổi search suffix làm endpoint nội bộ phân giải sang địa chỉ khác.
- Thay record CNAME/A trong lúc provider/backend đang được truy cập.

Với private endpoint, cần kiểm tra:

- Endpoint tồn tại và ở trạng thái healthy/available.
- DNS record trỏ tới private IP đúng.
- Runner có route tới subnet endpoint.
- Security group/firewall cho phép traffic.
- Private DNS zone được liên kết với đúng VPC/VNet.
- Certificate và hostname TLS vẫn khớp.

Không kiểm tra chỉ bằng `ping`. Nhiều API endpoint không phản hồi ICMP. Hãy kiểm tra DNS resolution và kết nối TCP/TLS tới đúng hostname/port mà backend hoặc provider sử dụng.

## 10. Proxy và TLS inspection

Một số runner phải truy cập Internet thông qua HTTP/HTTPS proxy. Terraform CLI và provider SDK có thể sử dụng biến môi trường như `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` theo runtime.

Thay proxy hoặc certificate inspection có thể làm:

- Không kết nối được tới registry hoặc provider API.
- Backend request bị chuyển qua proxy không được allowlist.
- Private endpoint bị gửi nhầm qua proxy do `NO_PROXY` thiếu hostname.
- TLS handshake thất bại vì CA bundle không đúng.
- Credential hoặc request metadata bị ghi trong proxy log.

Khi thay proxy, kiểm tra cả biến môi trường của runner service và cấu hình của agent/CI executor. Một terminal tương tác hoạt động không chứng minh service runner dùng cùng environment.

## 11. Dependency graph không bảo vệ network path

Terraform dependency graph xác định thứ tự resource operation dựa trên tham chiếu và `depends_on`. Nó không tự mô hình hóa mọi network path mà tiến trình Terraform cần để tiếp tục gọi provider hoặc ghi state.

Ví dụ, nếu một apply vừa tạo NAT gateway mới vừa xóa NAT gateway cũ, Terraform có thể xác định thứ tự tạo trước xóa sau khi có dependency phù hợp. Nhưng graph không tự chứng minh:

- NAT mới đã cho phép runner truy cập provider API.
- DNS đã cập nhật và được resolver cache làm mới.
- Firewall đã cho phép đúng endpoint.
- Backend state vẫn truy cập được sau khi route đổi.
- Agent/control plane vẫn online.

`depends_on` chỉ sắp xếp operation trong graph; nó không phải health check. Khi tính đúng đắn phụ thuộc vào khả năng kết nối, cần có bước kiểm tra độc lập và một giai đoạn triển khai riêng.

## 12. Nguy cơ mất kết nối giữa apply

Một apply có thể thực hiện nhiều thao tác provider liên tiếp. Nếu network bị cắt giữa chừng:

1. Một số resource operation có thể đã thành công.
2. Một provider call tiếp theo có thể timeout hoặc không nhận được response.
3. Terraform có thể không biết chắc remote API đã xử lý yêu cầu hay chưa.
4. Việc ghi state hoặc giải phóng lock có thể thất bại nếu backend không truy cập được.
5. Các resource phụ thuộc phía sau có thể chưa được thực hiện.

Terraform không tự động rollback mọi thay đổi cloud đã thực hiện trước khi lỗi. Một request timeout cũng không luôn chứng minh cloud API chưa áp dụng thay đổi; cần kiểm tra trạng thái thực tế trước khi chạy lại.

Nếu backend lock bị giữ sau khi runner mất kết nối, không force-unlock ngay. Trước hết xác nhận tiến trình cũ đã dừng và không còn operation đang chạy.

## 13. State backend là một đường điều khiển độc lập

Để apply an toàn, runner cần duy trì kết nối tới backend trong những thời điểm Terraform đọc/ghi state và quản lý lock. Provider API và backend có thể có endpoint, DNS, IAM và network policy riêng.

Ví dụ các failure mode:

| Sự cố | Tác động có thể xảy ra |
| --- | --- |
| Mất provider API path | Resource read/create/update/delete timeout hoặc lỗi |
| Mất backend read path | Không thể đọc state hoặc bắt đầu operation |
| Mất backend write path sau provider change | Remote resource có thể đã đổi nhưng state update thất bại |
| Mất lock service path | Không lấy hoặc giải phóng được lock theo cơ chế backend |
| Mất DNS cho backend | Hostname backend không phân giải được dù route còn |

Trước thay đổi mạng, kiểm tra backend path riêng và xác định backend có hỗ trợ versioning/backup để phục hồi nếu state update gặp sự cố.

## 14. Self-management: Terraform thay đổi mạng của chính runner

Rủi ro cao nhất xuất hiện khi Terraform quản lý network mà runner đang dùng. Ví dụ:

- Runner nằm trong private subnet của VPC đang được Terraform quản lý.
- Terraform thay route table của chính subnet đó.
- Apply xóa NAT route mà runner đang dùng để gọi API.
- Sau đó tiến trình không còn kết nối để hoàn tất các operation hoặc ghi state.

Đây là vòng phụ thuộc vào chính hạ tầng điều khiển. Một lỗi trong thay đổi mạng có thể làm mất công cụ cần thiết để sửa lỗi.

Giảm rủi ro bằng cách:

- Dùng runner hoặc agent ở network quản trị độc lập với network đang thay đổi.
- Duy trì một đường quản trị ngoài băng (out-of-band) được kiểm soát.
- Tách state quản lý runner foundation khỏi state quản lý workload.
- Không để một apply vừa thay đổi đường điều khiển vừa phụ thuộc vào đường đó để hoàn tất.
- Có quy trình recovery qua console/API hoặc runner dự phòng.

## 15. Thay đổi mạng theo giai đoạn

Khi thay NAT, firewall, VPN hoặc private endpoint, hãy triển khai theo kiểu tạo đường mới, xác minh, chuyển traffic rồi mới xóa đường cũ.

```mermaid
flowchart TD
    A[Inventory runner dependencies] --> B[Create new route / NAT / endpoint]
    B --> C[Verify DNS, TCP/TLS and API access]
    C --> D{Runner and backend reachable?}
    D -->|No| E[Keep old path and remediate]
    D -->|Yes| F[Switch route or association]
    F --> G[Run a small plan and verify state access]
    G --> H{Stable?}
    H -->|No| I[Restore previous path]
    H -->|Yes| J[Remove old path in a later change]
```

Ví dụ chuyển NAT:

1. Tạo NAT gateway mới và route cần thiết.
2. Kiểm tra endpoint provider/backend từ runner qua đường mới.
3. Cập nhật route table association hoặc route target.
4. Chạy một operation không thay đổi hạ tầng để xác minh runner tiếp tục hoạt động.
5. Theo dõi agent, DNS, proxy và backend.
6. Chỉ xóa NAT cũ sau khi xác nhận không còn subnet hoặc runner nào sử dụng.

Không gộp mọi bước vào một apply nếu bước chuyển đổi có thể làm mất network path cần cho các bước sau.

## 16. Tách state và ranh giới quản trị

Tách state có thể giảm blast radius nhưng không tự bảo đảm network an toàn. Một cách tổ chức thường dùng:

| State/root module | Trách nhiệm |
| --- | --- |
| `runner-foundation` | Subnet, route, NAT, DNS và endpoint cho CI/agent |
| `shared-network` | VPC/VNet, transit, firewall và kết nối dùng chung |
| `workload-network` | Subnet và routing riêng của ứng dụng |
| `application` | Compute, database và service |

State `runner-foundation` nên có owner và quy trình thay đổi riêng. Nếu workload network cần được thay đổi bởi chính runner, hãy bảo đảm runner không phụ thuộc vào route đang bị sửa.

Không để hai state cùng quản lý một remote resource. Nếu network foundation được quản lý bởi một state, state workload nên nhận output/contract cần thiết qua interface rõ ràng thay vì import cùng route table hoặc NAT gateway.

## 17. Kiểm tra kết nối trước và sau thay đổi

Một kế hoạch kiểm tra nên bao phủ từng endpoint mà run cần truy cập.

| Kiểm tra | Mục tiêu | Cách xác minh |
| --- | --- | --- |
| DNS | Hostname phân giải tới IP dự kiến | `Resolve-DnsName`, `nslookup` hoặc resolver diagnostic |
| TCP | Có thể mở kết nối tới port cần thiết | `Test-NetConnection -Port 443` hoặc công cụ tương đương |
| TLS/HTTPS | TLS handshake và HTTP request hoạt động | Health endpoint hoặc request tới endpoint phù hợp |
| Backend | Runner đọc/ghi state và lock được | Kiểm tra backend health/permissions bằng quy trình an toàn |
| Provider API | Identity và endpoint hoạt động | Provider-specific read-only request hoặc plan an toàn |
| Agent/control plane | Agent online và nhận run | Trạng thái agent và heartbeat trên nền tảng |
| Target host | Provisioner/health check truy cập được | SSH/WinRM/HTTP test từ đúng runner context |

Ví dụ kiểm tra TCP trong PowerShell:

```powershell
Resolve-DnsName "api.example.internal"
Test-NetConnection "api.example.internal" -Port 443
```

Tên miền là ví dụ minh họa. Kiểm tra phải chạy từ chính runner/agent network context, không chỉ từ laptop của người vận hành.

Không đưa credential vào lệnh kiểm tra hoặc log. Với endpoint có xác thực, dùng phương thức read-only và identity tối thiểu.

## 18. Review plan khi có thay đổi network

Trước apply, review plan và đối chiếu với network path inventory:

- Route table nào thay đổi?
- Subnet nào đang dùng route table đó?
- Runner/agent có nằm trong các subnet bị ảnh hưởng không?
- NAT, VPN, transit gateway hoặc endpoint nào bị thay thế/xóa?
- Security group/NACL/firewall có thay đổi outbound/return path không?
- DNS zone, record hoặc resolver có thay đổi không?
- Backend/provider/VCS/registry endpoint nào phụ thuộc đường mạng này?
- Có thao tác destroy hoặc replace resource mạng đang hoạt động không?
- Có thể tạo và kiểm tra đường mới trước khi xóa đường cũ không?
- Có rollback path và người chịu trách nhiệm không?

Đặc biệt chú ý các action `delete` hoặc `replace` của route table, NAT gateway, firewall, endpoint và network interface. Một thay đổi tưởng như nhỏ ở route association có thể ảnh hưởng nhiều subnet.

## 19. `create_before_destroy` có giúp tránh mất kết nối không?

`create_before_destroy` có thể giúp Terraform tạo replacement trước khi xóa object cũ trong một số trường hợp:

```hcl
resource "example_network_component" "egress" {
  # Các thuộc tính của network component

  lifecycle {
    create_before_destroy = true
  }
}
```

Đây không phải giải pháp tổng quát cho network cutover:

- Resource type có thể không cho phép hai object cùng tồn tại.
- Hai object có thể cần cùng một tên, IP hoặc association duy nhất.
- Tạo replacement chưa chắc đã chuyển traffic sang đường mới.
- Terraform có thể tạo object mới nhưng route/DNS/firewall chưa sẵn sàng.
- `create_before_destroy` không tự kiểm tra runner còn truy cập provider/backend.

Hãy dùng lifecycle rule khi semantics của provider và resource hỗ trợ, đồng thời có bước cutover và connectivity validation riêng.

## 20. `depends_on` không thay thế kiểm tra sức khỏe

Có thể dùng `depends_on` để buộc một resource chờ resource khác:

```hcl
resource "example_runner_route_association" "runner" {
  # Thuộc tính route association

  depends_on = [example_nat_gateway.egress]
}
```

Điều này chỉ biểu diễn dependency trong Terraform graph. Nó không chứng minh:

- Route đã được propagate tới mọi network hop.
- DNS resolver đã cập nhật.
- Endpoint đã nhận traffic.
- Firewall đã đồng bộ policy.
- Runner có thể truy cập backend và provider API.

Nếu operation cần đợi một dịch vụ sẵn sàng, cần health check hoặc workflow stage riêng có tiêu chí pass/fail. Không nên coi việc resource tồn tại là bằng chứng đường mạng đã hoạt động.

## 21. Mất kết nối khi apply: quy trình ứng phó

Khi Terraform báo lỗi kết nối giữa apply:

1. Dừng việc khởi chạy thêm apply cho cùng state.
2. Ghi lại run ID, commit, workspace, state identity và thời điểm lỗi.
3. Xác định runner còn hoạt động hay process đã kết thúc.
4. Kiểm tra backend và lock status; không force-unlock khi chưa xác minh.
5. Khôi phục đường mạng tới backend và provider API từ network quản trị hoặc runner dự phòng.
6. Kiểm tra resource thực tế qua cloud control plane hoặc API độc lập.
7. So sánh remote state với Terraform state hiện tại.
8. Tạo plan mới để đánh giá drift và thay đổi chưa được ghi nhận.
9. Nếu cần, dùng refresh-only plan để review việc cập nhật state theo remote object.
10. Chỉ apply tiếp sau khi xác định rõ thay đổi đã thành công, thất bại hay ở trạng thái chưa chắc chắn.

Không chạy lại cùng lệnh ngay chỉ vì lần trước timeout. Nếu API đã thực hiện request nhưng response bị mất, lần chạy sau có thể tạo thêm thay đổi hoặc gặp xung đột.

## 22. Refresh-only và state reconciliation

Khi nghi ngờ remote resource đã thay đổi nhưng state chưa được cập nhật đầy đủ, có thể dùng refresh-only plan để xem Terraform sẽ đồng bộ state như thế nào:

```bash
terraform plan -refresh-only
```

Đọc plan và xác minh remote object trước khi apply refresh-only plan. Đây là thao tác cập nhật state theo thông tin provider đọc được; nó không tự sửa network resource hoặc hoàn tác thay đổi cloud.

Nếu resource đã tồn tại nhưng không được quản lý trong state, cần đánh giá import hoặc quy trình recovery phù hợp. Không xóa state, chỉnh state file thủ công hoặc force-unlock chỉ để làm mất thông báo lỗi.

## 23. Provider timeout và retry

Provider có thể hỗ trợ timeout cho một số resource operation. Retry có thể hữu ích với lỗi tạm thời, nhưng không thể khắc phục một route hoặc firewall rule đã chặn hoàn toàn endpoint.

Phân biệt:

- **Temporary service error:** API endpoint vẫn truy cập được nhưng dịch vụ trả lỗi tạm thời.
- **Network timeout:** request không nhận được response trong thời gian chờ.
- **DNS failure:** hostname không phân giải được.
- **TLS failure:** kết nối tới endpoint có nhưng handshake hoặc trust chain thất bại.
- **Authorization failure:** network hoạt động nhưng identity không có quyền.
- **Backend failure:** provider call có thể thành công nhưng state/lock path bị lỗi.

Không tăng timeout vô hạn để che lỗi network. Hãy khôi phục đường kết nối, sau đó dùng timeout/retry hợp lý cho các lỗi tạm thời còn lại.

## 24. Remote provisioner và target connectivity

Remote provisioner như SSH hoặc WinRM có network path khác với provider API. Runner phải kết nối được tới địa chỉ của máy đích, thường qua VPN, bastion, peering hoặc private routing.

Một apply có thể gọi provider API thành công để tạo VM nhưng thất bại khi provisioner không kết nối được VM. Khi đó resource có thể đã tồn tại và state có thể đã được cập nhật một phần.

Nếu thay đổi mạng ảnh hưởng đường tới target:

- Kiểm tra route từ đúng runner tới subnet máy đích.
- Kiểm tra security group/firewall ở cả hai đầu.
- Xác minh DNS hoặc IP target sau khi tạo.
- Kiểm tra bastion, proxy hoặc agent cần thiết.
- Cân nhắc thay provisioner bằng cloud-init, image build hoặc configuration management chuyên dụng khi phù hợp.

Không nhầm việc provider API truy cập được với việc runner có thể SSH/WinRM tới workload.

## 25. Thay đổi VPN, peering và transit gateway

VPN, peering và transit gateway thường mang traffic giữa các network segment. Thay đổi route propagation, attachment hoặc tunnel có thể làm gián đoạn runner dù subnet route table không bị xóa trực tiếp.

Trước khi thay đổi:

- Xác định route được học động và route tĩnh.
- Kiểm tra route propagation và association.
- Xác minh CIDR không chồng lấn.
- Kiểm tra cả hai chiều và return path.
- Kiểm tra tunnel health và failover behavior.
- Xác định runner/backend/provider endpoint có đi qua đường này không.
- Triển khai thay đổi theo giai đoạn nếu có thể.

Không giả định một tunnel `UP` có nghĩa mọi prefix cần thiết đã được quảng bá và định tuyến đúng.

## 26. Runner dự phòng và out-of-band recovery

Với network foundation quan trọng, nên có đường vận hành độc lập để khôi phục khi runner chính mất kết nối.

Ví dụ:

- Agent thứ hai ở subnet hoặc network segment khác.
- Runner quản trị ngoài VPC/VNet đang được thay đổi.
- Console/API access có MFA và quyền tối thiểu.
- Private endpoint dự phòng hoặc egress path thứ hai.
- Quy trình break-glass có audit và giới hạn thời gian.

Runner dự phòng cần được kiểm thử trước khi có sự cố. Nếu runner thứ hai dùng cùng NAT, DNS resolver hoặc firewall policy với runner chính, nó có thể mất kết nối trong cùng sự kiện.

Không duy trì credential quản trị rộng trên mọi runner chỉ để dự phòng. Hãy dùng identity ngắn hạn và cấp quyền theo quy trình break-glass.

## 27. Bảo vệ pipeline khi thay đổi network

Một pipeline an toàn nên có các stage riêng:

1. Inventory runner/backend/provider paths.
2. `fmt`, `validate`, test và review plan.
3. Policy check cho các route/firewall/endpoint nhạy cảm.
4. Tạo đường mạng mới.
5. Connectivity check từ runner/agent thật.
6. Chuyển traffic hoặc association.
7. Chạy plan/apply xác nhận trong state phù hợp.
8. Chỉ xóa đường cũ ở change window sau.
9. Ghi audit và cập nhật sơ đồ network path.

Các pipeline cùng state phải được điều phối bằng state lock và concurrency control. Tuy nhiên, state lock chỉ bảo vệ state; nó không bảo đảm đường mạng của runner còn hoạt động.

## 28. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider API timeout sau khi sửa route | Runner mất egress hoặc route tới endpoint | Khôi phục route/NAT/firewall từ network quản trị, rồi kiểm tra remote resource. |
| `terraform init` không tải provider | Registry/VCS/proxy/DNS không truy cập được | Kiểm tra DNS, TCP/TLS, proxy và plugin cache được phép dùng. |
| Không đọc/ghi được state | Backend endpoint hoặc lock service bị chặn | Kiểm tra backend path, private endpoint, DNS và IAM. |
| Agent offline sau khi sửa firewall | Agent mất kết nối control plane hoặc endpoint cần thiết | Khôi phục outbound path theo yêu cầu agent service. |
| Apply lỗi nhưng resource đã tồn tại | Provider operation thành công nhưng response/state update bị gián đoạn | Kiểm tra cloud object và state; tạo plan mới trước khi apply lại. |
| Remote provisioner không kết nối được | Target path khác provider API path | Kiểm tra VPN, bastion, route và firewall tới target. |
| DNS trả IP cũ | Resolver cache hoặc private zone chưa đồng bộ | Kiểm tra authoritative record, resolver và TTL; không xóa route để xử lý DNS. |
| TLS handshake lỗi sau khi đổi proxy | CA trust hoặc proxy interception thay đổi | Kiểm tra certificate chain, `NO_PROXY` và proxy configuration. |
| Lock còn sau khi runner mất mạng | Process chưa kết thúc hoặc backend chưa nhận release | Xác minh process/job owner và lock metadata trước force-unlock. |
| `depends_on` đã pass nhưng runner vẫn mất mạng | Dependency graph không kiểm tra connectivity | Bổ sung health check từ runner và chia cutover thành stage riêng. |

## 29. Checklist trước khi apply network change

Trước khi thay route, NAT, firewall, DNS, VPN hoặc endpoint, xác nhận:

- Runner/agent location và subnet đã được xác định.
- Backend/state và lock endpoints đã được liệt kê.
- Provider API endpoints đã được liệt kê.
- VCS, registry, identity và DNS dependencies đã được xem xét.
- Remote provisioner/target paths được đánh giá riêng.
- Route table và subnet association bị ảnh hưởng đã được xác định.
- Outbound, return path, ephemeral ports và TLS được kiểm tra.
- Có private endpoint hoặc egress path dự phòng nếu cần.
- Đường mới đã được tạo và kiểm tra trước khi xóa đường cũ.
- Runner còn truy cập được backend và provider API sau cutover.
- Có runner/out-of-band recovery độc lập.
- State lock và pipeline concurrency được cấu hình.
- Plan được review về destroy/replace và blast radius.
- Có owner, change window, rollback plan và audit evidence.
- Không tự động force-unlock hoặc retry apply khi chưa điều tra.

## 30. Bài thực hành

Giả sử một Terraform agent chạy trong private subnet `runner-subnet`. Subnet dùng route table có default route qua NAT gateway `nat-old`. Nhóm muốn chuyển sang NAT gateway `nat-new` và thay DNS resolver. State backend nằm ở object storage private endpoint; provider API được truy cập qua NAT hiện tại.

Mô hình ban đầu:

```mermaid
flowchart LR
    A[Terraform agent subnet] --> B[Route table]
    B --> C[NAT old]
    C --> D[Provider API]
    A --> E[Private backend endpoint]
    A --> F[DNS resolver old]
```

Mục tiêu sau thay đổi:

```mermaid
flowchart LR
    A[Terraform agent subnet] --> B[Updated route table]
    B --> C[NAT new]
    C --> D[Provider API]
    A --> E[Private backend endpoint]
    A --> F[DNS resolver new]
```

Thực hiện:

1. Lập danh sách hostname/IP và port cần cho provider API, backend, lock service, HCP Terraform control plane và registry.
2. Xác định những endpoint đi qua NAT và endpoint đi qua private endpoint.
3. Vẽ route, security group, NACL và DNS path hiện tại.
4. Tạo NAT mới và route thử nghiệm mà chưa xóa NAT cũ.
5. Kiểm tra DNS, TCP 443 và TLS từ đúng agent subnet.
6. Xác minh backend read/lock path và provider API read-only path.
7. Chuyển route association trong change stage riêng.
8. Chạy một operation plan an toàn để xác nhận agent vẫn hoạt động.
9. Mô tả cách xử lý nếu provider API path bị mất sau khi một resource đã được thay đổi.
10. Xác định điều kiện được phép xóa NAT cũ và cách rollback nếu health check thất bại.

Không cần tạo cloud resource thật để hoàn thành phần thiết kế. Có thể dùng sơ đồ, bảng endpoint và checklist. Nếu thực hành trên môi trường lab, dùng state riêng và không thay đổi network đang phục vụ production.

## Tự kiểm tra

- Những kết nối nào Terraform runner cần trong một run?
- Runner network khác workload network như thế nào?
- Vì sao mất provider API path và mất backend path gây ra hai loại sự cố khác nhau?
- Thay default route hoặc NAT gateway có thể ảnh hưởng tiến trình Terraform ra sao?
- Security group, NACL và DNS có thể làm gián đoạn kết nối theo cách nào?
- Local, remote và agent execution có network path khác nhau ra sao?
- Vì sao `depends_on` không chứng minh runner vẫn truy cập được API?
- Điều gì có thể xảy ra nếu provider operation thành công nhưng state write thất bại?
- Khi nào cần dùng refresh-only plan để reconcile state?
- Vì sao không nên force-unlock ngay sau khi runner mất kết nối?
- Làm thế nào triển khai NAT/private endpoint mới mà vẫn giữ đường cũ để rollback?
- Cần kiểm tra gì từ chính runner trước khi xóa route hoặc firewall rule cũ?

## Tài liệu tham khảo

- Terraform backends: https://developer.hashicorp.com/terraform/language/backend
- Terraform state locking: https://developer.hashicorp.com/terraform/language/state/locking
- Terraform plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- HCP Terraform agents: https://developer.hashicorp.com/terraform/cloud-docs/agents
- AWS VPC route tables: https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html
- AWS NAT gateways: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html
