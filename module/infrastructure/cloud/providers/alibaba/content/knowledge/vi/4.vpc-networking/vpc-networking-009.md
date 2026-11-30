# Kết nối IPv6 và triển khai dual stack

## 1. Bối cảnh và mục tiêu

IPv4 vẫn được sử dụng rộng rãi trong mạng doanh nghiệp và các ứng dụng, nhưng không gian địa chỉ IPv4 hữu hạn, trong khi nhiều mạng truy nhập và thiết bị hiện đại đã hỗ trợ IPv6. Một hệ thống chỉ phục vụ IPv4 có thể gặp hạn chế về phạm vi kết nối, mở rộng địa chỉ hoặc tối ưu đường đi của người dùng. **Dual stack** là mô hình cho phép thành phần mạng và ứng dụng sử dụng cả **IPv4 lẫn IPv6** trong cùng giai đoạn chuyển đổi.

Trong **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless, sự kiện, giám sát và quản trị chi phí. Bài thuộc chương **Nền tảng mạng VPC** này tập trung vào cách thiết kế và vận hành **kết nối IPv6 trong Alibaba Cloud VPC**, đồng thời duy trì khả năng phục vụ các client IPv4. Mục tiêu là triển khai có kiểm soát, kiểm thử được cả hai họ địa chỉ và tránh vô tình mở thêm bề mặt tấn công.

Sau bài học, người học có thể:

- Phân biệt IPv4, IPv6, dual stack, IPv6-only và các kiểu triển khai dual stack ở biên hoặc xuyên suốt.
- Mô tả quan hệ giữa **VPC IPv6 CIDR**, **vSwitch IPv6 CIDR**, **ENI/ECS**, **route table**, **IPv6 Gateway** và **IPv6 Internet bandwidth**.
- Thiết kế đường đi của lưu lượng IPv6 nội bộ, Internet inbound và Internet outbound.
- Phân biệt bản ghi DNS `A` và `AAAA`, khả năng IPv6 ở load balancer với khả năng IPv6 ở backend.
- Bổ sung chính sách truy cập, kiểm thử, giám sát, rollback và tối ưu chi phí cho từng họ địa chỉ.
- Thực hành chuyển một dịch vụ web/API từ IPv4 sang dual stack trên Alibaba Cloud mà vẫn bảo toàn đường truy cập IPv4.

> **Phạm vi kỹ thuật:** Cấu hình và khả năng IPv6 phụ thuộc region, loại instance, dịch vụ, endpoint và phiên bản runtime. Với VPC Alibaba Cloud tại thời điểm tài liệu tham chiếu, mô hình là **IPv4-only hoặc IPv4/IPv6 dual stack**, chưa phải VPC IPv6-only thuần túy. Các bước thực hành phải xác minh hỗ trợ tại region/account đang dùng và biểu phí hiện hành.

## 2. Nền tảng IPv6 đủ dùng cho kiến trúc cloud

### 2.1. IPv4 và IPv6 khác nhau ở điểm nào?

| Đặc điểm | IPv4 | IPv6 |
|---|---|---|
Độ dài địa chỉ | 32 bit | 128 bit |
Cách viết | Bốn số thập phân, ví dụ `10.20.1.10` | Tám nhóm hex có thể rút gọn, ví dụ `2001:db8:20:1::10` |
CIDR | Ví dụ `10.20.0.0/16` | Ví dụ `2001:db8:20::/48` |
Địa chỉ trong VPC | Thường dùng dải private IPv4 | VPC được cấp một IPv6 prefix; địa chỉ có phạm vi duy nhất toàn cầu nhưng chỉ kết nối nội bộ theo cấu hình mặc định |
Internet | Có thể cần public IPv4/EIP, NAT Gateway tùy đường kết nối | Cần cấu hình IPv6 Gateway và quyền/băng thông Internet phù hợp, không mặc định đi qua IPv4 NAT |
Phân giải tên | DNS `A` | DNS `AAAA` |
Chẩn đoán | `ping -4`, `curl -4` | `ping -6`, `curl -6` |

Các địa chỉ dạng `2001:db8::/32` trong bài là **dải dành riêng cho tài liệu theo RFC 3849**, không phải địa chỉ để cấp phát thật cho tài nguyên. Trong thực tế, dùng IPv6 prefix do Alibaba Cloud cấp từ hệ thống hoặc pool được hỗ trợ.

### 2.2. Thuật ngữ cần nắm

- **CIDR/prefix:** `/64` nói về số bit mạng; một prefix IPv6 `/64` có không gian địa chỉ rất lớn. Không suy ra mô hình “/24 để có 254 host” của IPv4.
- **Dual stack host:** hệ điều hành hoặc network interface có cả IPv4 và IPv6, đồng thời dịch vụ mạng có thể dùng cả hai.
- **Dual stack service:** client có thể kết nối bằng hai họ địa chỉ. Điều này **không nhất thiết** yêu cầu mọi kết nối bên trong cũng là IPv6.
- **Link-local address:** địa chỉ `fe80::/10` phục vụ trao đổi trong một link; không dùng nó như địa chỉ public Internet hoặc endpoint ứng dụng ổn định.
- **Neighbor Discovery/ICMPv6:** các thành phần cốt lõi của IPv6, bao gồm tìm láng giềng và một số thông báo phục vụ Path MTU Discovery. Chặn toàn bộ ICMPv6 có thể gây lỗi kết nối khó chẩn đoán.
- **NAT64/DNS64:** kỹ thuật kết nối giữa mạng chỉ có IPv6 và đích IPv4; không mặc định xuất hiện khi bật dual stack trên Alibaba Cloud.
- **Happy Eyeballs:** cơ chế một số client dùng để chọn đường kết nối IPv4/IPv6 phù hợp khi hostname có cả A và AAAA. Không nên phụ thuộc vào cơ chế này để che giấu cấu hình IPv6 hỏng.

### 2.3. Ba mức hỗ trợ dual stack

| Mức | Đường từ client | Đường tới backend | Khi nào phù hợp |
|---|---|---|---|
**Dual stack ở biên (edge)** | Client IPv4 hoặc IPv6 → load balancer/edge hỗ trợ hai họ | Có thể vẫn là IPv4 | Bắt đầu phục vụ người dùng IPv6 với thay đổi backend ít nhất |
**Dual stack end-to-end** | Client và load balancer hỗ trợ hai họ | ECS/ứng dụng, luồng nội bộ cũng có IPv6 | Khi workload nội bộ có nhu cầu IPv6 hoặc yêu cầu chuyển đổi sâu |
**IPv6-only workload** | Chỉ có IPv6 | Chỉ có IPv6 | Một mô hình chuyển đổi chuyên biệt; **không giả định** Alibaba Cloud VPC hiện cho phép IPv6-only natively |

Với phần lớn ứng dụng đã chạy ổn định trên IPv4, **bắt đầu từ edge dual stack**, quan sát lưu lượng rồi mở rộng vào backend khi có nhu cầu là hướng chuyển đổi dễ kiểm soát.

## 3. Các thành phần Alibaba Cloud tham gia kết nối IPv6

### 3.1. VPC, vSwitch và địa chỉ IPv6

Để một ECS instance có thể giao tiếp IPv6 trên VPC, cần cấu hình theo nhiều lớp:

1. **Region hỗ trợ IPv6 dual stack.** Không mặc định mọi region và mọi dịch vụ đều có cùng tính năng.
2. **VPC được bật IPv6.** Với hình thức cấp phát theo hệ thống, VPC thường nhận một IPv6 CIDR **/56**; Alibaba Cloud còn cung cấp phương án quản lý địa chỉ qua IPAM tại những nơi hỗ trợ.
3. **vSwitch được bật IPv6.** Một vSwitch nhận prefix IPv6 **/64** thuộc phạm vi VPC tương ứng. Việc bật IPv6 ở VPC không thay thế kiểm tra prefix ở từng vSwitch.
4. **ENI/ECS có địa chỉ IPv6.** Kiểm tra instance family, hạn mức IPv6 per ENI và địa chỉ đã được cấp.
5. **Hệ điều hành có cấu hình IPv6 đúng.** Tùy image hoặc cách cấp địa chỉ, cần xác minh địa chỉ/route/IPv6 stack trong OS.
6. **Security group và network path cho phép.** Quy tắc IPv4 không tự trở thành quy tắc IPv6.

Ví dụ tổ chức địa chỉ minh họa:

| Tài nguyên | IPv4 minh họa | IPv6 minh họa | Ghi chú |
|---|---|---|---|
VPC `commerce-prod` | `10.20.0.0/16` | Prefix /56 do hệ thống/IPAM cấp | Prefix IPv6 thật phải lấy từ console/API |
vSwitch ứng dụng zone A | `10.20.1.0/24` | Một prefix /64 thuộc VPC | Nằm trong một zone |
vSwitch ứng dụng zone B | `10.20.2.0/24` | Một prefix /64 khác | Tách vùng khả dụng |
ECS API A | `10.20.1.10` | Một IPv6 thuộc /64 của zone A | Địa chỉ trên ENI |
ECS API B | `10.20.2.10` | Một IPv6 thuộc /64 của zone B | Giữ đường IPv4 song song |

Địa chỉ IPv6 có thể được hệ thống cấp và quản lý; ví dụ trên cố ý không tự gán một IPv6 thực. Cần lập kế hoạch sớm: theo tài liệu giới hạn của IPv6 Gateway, **IPv6 CIDR đã bật cho VPC/vSwitch không thể gỡ riêng theo cách thông thường**. Đây là một ràng buộc quan trọng khi muốn rollback hoặc thay đổi tổ chức địa chỉ.

### 3.2. Route table và IPv6 Gateway

Một VPC có route table để điều hướng lưu lượng. Khi bật IPv6, các route cho prefix vSwitch nội bộ cho phép giao tiếp IPv6 trong phạm vi mạng; để đi Internet IPv6 cần có đường mặc định đúng và quyền/băng thông thích hợp.

- **Đường nội bộ:** địa chỉ đích thuộc prefix vSwitch trong VPC, đi theo route IPv6 nội bộ của VPC.
- **Đường Internet:** route đích `::/0` thường trỏ tới **IPv6 Gateway** trên các route table có cấu hình phù hợp.
- **Bảng route tùy chỉnh:** nếu vSwitch dùng custom route table, phải kiểm tra route `::/0` tới IPv6 Gateway có tồn tại hay không; không dựa vào giả định route của system table áp dụng cho mọi custom table.
- **Kết nối VPC/hybrid:** IPv6 qua peering, Transit Router, Express Connect hoặc thành phần kết nối khác phụ thuộc chức năng hỗ trợ, CIDR và route ở từng đầu. Bật IPv6 trong một VPC không tự quảng bá route tới mọi mạng khác.

**IPv6 Gateway** quản lý kết nối IPv6 Internet cho tài nguyên VPC theo cấu hình. Tài liệu Alibaba Cloud quy định một gateway IPv6 cho mỗi VPC trong các phạm vi được hỗ trợ. Gateway **không có nghĩa** mọi instance đã được mở Internet.

### 3.3. IPv6 Internet bandwidth và egress-only rule

Alibaba Cloud mặc định để IPv6 của tài nguyên **giao tiếp nội bộ** sau khi bật IPv6 cho VPC/vSwitch. Để ECS có thể giao tiếp qua IPv6 Internet, cần kích hoạt **IPv6 Internet bandwidth** cho địa chỉ IPv6 tương ứng và cấu hình route, security group, host firewall thích hợp.

Nếu workload chỉ cần **khởi tạo kết nối ra Internet** (ví dụ gọi một dịch vụ đối tác IPv6), có thể sử dụng **egress-only rule** trên IPv6 Gateway theo điều kiện sản phẩm, để chặn kết nối từ Internet chủ động đi vào. Đây không phải tính năng tương đương NAT66; một instance vẫn có IPv6 riêng, còn gateway áp chính sách hướng kết nối.

| Mục đích | Cách tiếp cận | Chú ý |
|---|---|---|
Giao tiếp ECS ↔ ECS qua IPv6 trong VPC | IPv6 VPC/vSwitch, ENI và route nội bộ | Mặc định không cần mua băng thông IPv6 Internet |
ECS gọi đích IPv6 công khai | IPv6 Gateway, bật Internet bandwidth cho IPv6, `::/0`, egress rule phù hợp | Dùng egress-only nếu không muốn Internet chủ động kết nối vào |
Internet truy cập trực tiếp IPv6 ECS | Bật Internet bandwidth, `::/0`, SG/host firewall inbound, dịch vụ lắng nghe IPv6 | Chỉ nên cho phép với endpoint thật sự công khai |
Internet truy cập website qua ALB dual stack | Tạo/cấu hình **dual-stack ALB** và bật Internet IPv6 của ALB theo kiểu instance | Quy trình Internet IPv6 của ALB có thể **khác** ECS qua IPv6 Gateway |
Ứng dụng chỉ cần client IPv6 tới API | Edge dual stack, backend có thể vẫn IPv4 | Xác minh đường backend được load balancer và sản phẩm hỗ trợ |

## 4. Thiết kế kiến trúc dual stack cho ứng dụng

Giả sử một backend Spring Boot trên ECS phục vụ API thương mại điện tử, sử dụng RDS và OSS, có yêu cầu cho phép cả client IPv4 và IPv6. Một sơ đồ khái niệm:

```mermaid
flowchart TB
    V4["Client IPv4"]
    V6["Client IPv6"]
    DNS["DNS: A và AAAA hoặc CNAME theo endpoint"]
    ALB["ALB dual stack: HTTPS 443"]
    V4 --> DNS
    V6 --> DNS
    DNS --> ALB

    subgraph VPC["Alibaba Cloud VPC - IPv4 + IPv6"]
        subgraph ZA["vSwitch Zone A"]
            APP1["Spring Boot ECS A - IPv4 + IPv6"]
        end
        subgraph ZB["vSwitch Zone B"]
            APP2["Spring Boot ECS B - IPv4 + IPv6"]
        end
        DB[("RDS - endpoint theo hỗ trợ thực tế")]
        GATE["IPv6 Gateway"]
    end

    ALB --> APP1
    ALB --> APP2
    APP1 --> DB
    APP2 --> DB
    APP1 -. "IPv6 outbound khi được phép" .-> GATE
    APP2 -. "IPv6 outbound khi được phép" .-> GATE
    GATE --> OUT["Dịch vụ ngoài VPC hỗ trợ IPv6"]
```

Sơ đồ có ba đường đi cần phân biệt:

1. **Client → ALB:** ALB tiếp nhận IPv4 hoặc IPv6 tùy cấu hình phiên bản địa chỉ, listener và Internet accessibility. Đây là việc **publish dịch vụ**.
2. **ALB → ECS:** có thể đi qua IPv4 hoặc cơ chế được sản phẩm hỗ trợ; **không được suy ra** backend bắt buộc phải nhận IPv6 chỉ vì ALB tiếp nhận IPv6 ở phía client.
3. **ECS → Internet IPv6:** là kết nối outbound riêng, có route `::/0`, IPv6 Internet bandwidth và chính sách gateway/security group phù hợp. Không phụ thuộc việc backend đang được publish qua ALB.

Ứng dụng kết nối RDS, OSS, cache, queue hoặc API của Alibaba Cloud phải xem **từng endpoint** có hỗ trợ IPv6 trong region và hình thức kết nối đã chọn hay không. Giữ IPv4 cho những phụ thuộc chưa hỗ trợ hoặc không có lý do chuyển đổi. Chuyển sang dual stack không bắt buộc phải đổi toàn bộ kết nối cơ sở dữ liệu sang IPv6 trong một lần phát hành.

### 4.1. Hai phương án triển khai

**Phương án A — dual stack tại lớp public entry:**

- Dùng ALB hoặc dịch vụ biên có IPv4/IPv6 được hỗ trợ.
- Client IPv6 kết nối lớp biên; backend/DB vẫn dùng private IPv4 như hiện tại.
- Ít thay đổi ứng dụng, phù hợp lần triển khai đầu tiên.
- Cần phân tích log để biết IP gốc của client và áp dụng rate limit/WAF cho IPv6 đúng cách.

**Phương án B — dual stack thêm ở tầng backend:**

- Bật IPv6 cho VPC, vSwitch, ENI/ECS; mở rule và OS theo nhu cầu.
- Ứng dụng có thể lắng nghe IPv4 + IPv6; service discovery và health check phải tương thích.
- Kiểm thử riêng các kết nối tới cache, message broker, database, hệ thống quan sát và partner.
- Phức tạp hơn về network policy, firewall, dependency và giám sát.

Chọn A nếu mục tiêu chỉ là mở kết nối cho người dùng cuối IPv6. Chọn B khi có yêu cầu giao tiếp IPv6 nội bộ, hệ thống đối tác IPv6 hoặc chiến lược chuyển đổi mạng dài hạn.

## 5. DNS: xuất bản A/AAAA mà không phá đường IPv4

DNS là bước quyết định **client có thử kết nối bằng IPv6 hay không**. Có địa chỉ IPv6 trên ECS nhưng không công bố hostname không tạo ra một dịch vụ Internet IPv6; ngược lại, thêm AAAA quá sớm có thể khiến client gặp lỗi nếu đường IPv6 chưa hoàn chỉnh.

| Loại bản ghi | Kết quả | Ví dụ minh họa |
|---|---|---|
`A` | Hostname → IPv4 | `api.example.com → 203.0.113.10` |
`AAAA` | Hostname → IPv6 | `api.example.com → 2001:db8::10` |
`CNAME` | Hostname → hostname đích | `api.example.com → my-alb.example.net` |

Các IP ở bảng thuộc dải tài liệu; tên `example.com` dùng cho minh họa. Với ALB và dịch vụ biên có **DNS name do Alibaba Cloud cung cấp**, ưu tiên cách trỏ DNS theo tài liệu sản phẩm, thường là CNAME hoặc cơ chế alias tương đương, thay vì giả định một IP tĩnh sẽ không đổi. Tránh cố đặt đồng thời A/AAAA và CNAME tại cùng hostname khi vi phạm quy tắc DNS.

Một quy trình publish tốt:

1. Chuẩn bị hostname kiểm thử, ví dụ `ipv6-test.example.com`, không ảnh hưởng hostname production.
2. Kiểm tra IPv4/IPv6 từ client thực tế bằng `curl -4` và `curl -6`.
3. Đo handshake TLS, HTTP status, độ trễ và log cho từng họ địa chỉ.
4. Xác minh certificate TLS khớp hostname, listener thực sự nhận IPv6 và backend health check bình thường.
5. Publish bản ghi tương thích cho hostname production sau khi kiểm thử; theo dõi tỷ lệ request và lỗi theo `ip_family`.
6. Khi rollback DNS, xóa/điều chỉnh AAAA hoặc cấu hình public IPv6 theo kế hoạch; dự kiến thời gian cache DNS theo TTL và kiểm chứng cả client cache/recursive resolver.

**Lưu ý:** AAAA chỉ cung cấp dữ liệu phân giải tên, không thay security group, Internet bandwidth, listener hoặc route.

## 6. Mạng bảo mật: đánh giá IPv4 và IPv6 song song

Chuyển sang dual stack mở thêm một đường đi tới hệ thống. Một quy tắc IPv4 như `0.0.0.0/0` không đồng nghĩa đã cấu hình tương ứng cho IPv6, và `::/0` có nghĩa là **mọi nguồn IPv6** — cần thận trọng khi đưa vào inbound rule.

### 6.1. Ma trận rule gợi ý

| Vị trí | IPv4 | IPv6 | Mục đích |
|---|---|---|---|
Public ALB inbound HTTPS | Cho phép TCP/443 từ nguồn được yêu cầu | Cho phép TCP/443 từ nguồn IPv6 được yêu cầu | Phục vụ web; áp WAF/rate limiting theo sản phẩm |
ECS API phía sau ALB | Giới hạn nguồn/backend service | Chỉ mở IPv6 khi ALB hoặc dịch vụ thực sự dùng IPv6 tới backend | Không để ECS API trực tiếp public nếu không cần |
SSH/RDP/bastion | Chỉ nguồn quản trị cụ thể | Chỉ nguồn quản trị IPv6 cụ thể hoặc không mở | Tránh cổng quản trị public đại trà |
RDS/cache | Chỉ private CIDR/SG của app | Chỉ IPv6 private path nếu service hỗ trợ và có yêu cầu | Không mở dữ liệu ra Internet |
ECS outbound Internet | Theo use case | IPv6 Internet bandwidth, route và egress-only nếu cần | Chặn inbound không mong muốn, giới hạn egress |

Security group ECS có thể quản lý `ICMPv4` và `ICMPv6` riêng. Không chặn mù quáng mọi ICMPv6 vì có loại message phục vụ Neighbor Discovery/Path MTU Discovery và vận hành mạng. Thiết kế rule theo loại message và nhu cầu kiểm thử; host firewall trong Linux/Windows là một lớp khác nữa.

Kiểm tra cả **network ACL** (nếu triển khai), route, security group, OS firewall và rule ở load balancer/WAF. Cấu hình bảo mật ở một lớp đúng vẫn có thể bị chặn ở lớp khác. Khi có kết nối VPC peering hoặc kết nối hybrid, phải xét quyền và route ở **cả hai chiều**.

### 6.2. Lỗi điển hình khi chuyển đổi

- Cho phép IPv4 `443` nhưng bỏ qua IPv6 `443`; client IPv6 timeout.
- Mở `::/0` cho SSH chỉ để “thử nhanh”, rồi quên thu hồi.
- Đóng toàn bộ ICMPv6 làm lỗi MTU lớn hoặc mất kết nối trong một số đường mạng.
- Ghi nhận IP client trong ứng dụng mà không xử lý IPv6 hoặc proxy header; hệ thống anti-abuse hoạt động sai.
- Mở trực tiếp Internet IPv6 ở ECS dù kiến trúc yêu cầu mọi inbound phải đi qua ALB/WAF.
- Cho rằng “địa chỉ IPv6 là global nên mặc định public”; trong VPC Alibaba Cloud, **public Internet access cần bật và kiểm soát riêng**.

## 7. Các bước triển khai ECS dual stack trên Alibaba Cloud

Quy trình bên dưới mang tính thực hành theo thứ tự phụ thuộc. Tên màn hình/thao tác có thể thay đổi; chỉ áp dụng tại region, image và instance family hỗ trợ.

### Bước 1 — Kiểm kê và lên kế hoạch

Xác định VPC/region, tất cả vSwitch, route table (system hay custom), ECS/ENI, security group, ALB, public DNS, service dependencies. Chọn rõ yêu cầu: kết nối nội bộ IPv6, outbound IPv6 hay inbound IPv6. Ước tính chi phí Internet bandwidth, các quota IP/ENI và độ phức tạp quan sát.

### Bước 2 — Bật IPv6 cho VPC và vSwitch

Trên VPC console, chọn hình thức cấp IPv6 theo hệ thống hoặc IPAM khi được hỗ trợ; xác nhận prefix VPC. Tiếp tục bật IPv6 cho vSwitch liên quan, kiểm tra prefix /64 và khả năng chia địa chỉ hợp lý giữa các zone. Ghi lại VPC ID, vSwitch ID, CIDR và người sở hữu cấu hình. **Không xem việc bật prefix là thao tác dễ hoàn tác**, do ràng buộc không thể gỡ CIDR sau khi kích hoạt trong các tình huống được tài liệu sản phẩm nêu.

### Bước 3 — Cấp IPv6 cho ECS/ENI

Trong ECS console, gán địa chỉ IPv6 vào ENI/instance được hỗ trợ; kiểm tra giới hạn số IPv6 trên ENI và bản ghi địa chỉ trong console. Sau đó đăng nhập hệ điều hành qua kênh quản trị an toàn và xác minh `ip -6 addr` hoặc công cụ tương ứng. Nếu OS chưa nhận địa chỉ, áp dụng hướng dẫn theo image/distribution và cách cấp phát của Alibaba Cloud.

### Bước 4 — Kiểm tra route nội bộ

Kiểm tra route IPv6 cho các prefix vSwitch. Từ ECS A, thử giao tiếp IPv6 tới ECS B trong cùng VPC theo security group được cấp phép. Nếu lỗi, phân biệt **không có địa chỉ**, **không có route**, **bị chặn bởi policy** và **ứng dụng không lắng nghe IPv6** trước khi chỉnh Internet Gateway.

### Bước 5 — Chỉ khi cần, bật IPv6 Internet

Với ECS cần truy cập Internet IPv6, xác nhận IPv6 Gateway, route `::/0` (đặc biệt nếu vSwitch gắn custom route table), kích hoạt IPv6 Internet bandwidth cho địa chỉ đích và cấu hình rule. Nếu chỉ cần outbound, xem xét **egress-only rule**. Tránh bật public IPv6 cho database, máy quản trị hoặc máy không cần Internet.

### Bước 6 — Cấu hình ứng dụng và public entry

Xác định ứng dụng có cần listener IPv6 trên ECS hay không; nếu có, cấu hình bind address, TLS, host firewall. Nếu dùng ALB dual stack, kiểm tra riêng chế độ IPv6 của ALB: một ALB có kiểu `DualStack` chưa chắc đã cung cấp **public IPv6** khi chế độ IPv6 vẫn private; tùy loại ALB cần bật Internet IPv6 của ALB. Không mặc định trạng thái public IPv4 kéo theo public IPv6.

### Bước 7 — Kiểm thử theo họ địa chỉ rồi mới bật DNS production

Chạy `curl -4` và `curl -6` tới hostname thử nghiệm, kiểm tra TLS/health, log, metric và timeout. Bổ sung DNS public khi đường IPv6 đã hoạt động. Giữ IPv4 trong suốt quá trình dual stack, điều chỉnh có kiểm soát qua IaC/change request.

## 8. Lệnh chẩn đoán trên Linux và từ client

Các ví dụ sau dành cho môi trường thử nghiệm có quyền phù hợp. Interface có thể là `eth0`, `ens*` hoặc tên khác tùy OS; không hard-code interface trong tài liệu tự động hóa khi chưa kiểm tra.

```bash
# 1. Kiểm tra IPv4 và IPv6 trên instance Linux
ip -4 address show
ip -6 address show

# 2. Kiểm tra bảng định tuyến hai họ địa chỉ
ip -4 route show
ip -6 route show

# 3. Kiểm tra service đang lắng nghe TCP
ss -lnt

# 4. Xem khả năng phân giải DNS
dig A api.example.com +short
dig AAAA api.example.com +short

# 5. Buộc kết nối HTTPS qua từng họ địa chỉ
curl -4 -I --connect-timeout 5 https://api.example.com/health
curl -6 -I --connect-timeout 5 https://api.example.com/health

# 6. Thử đường ICMPv6 (chỉ có ý nghĩa khi đối tác/rule cho phép)
ping -6 -c 3 2001:db8::10
```

**Chú ý:** địa chỉ `2001:db8::10` chỉ là ví dụ RFC 3849, không thể kỳ vọng `ping` thành công ngoài lab giả lập. `/health` và hostname chỉ là ví dụ; thay bằng endpoint thử nghiệm hợp lệ. Một số hệ thống không cài sẵn `dig` hoặc công cụ ping/curl có tùy chọn khác, cần điều chỉnh theo OS.

### 8.1. Đọc kết quả theo lớp

| Kết quả | Điều biết được | Hướng kiểm tra tiếp |
|---|---|---|
Không thấy địa chỉ IPv6 global trên ENI/OS | Vấn đề cấp phát hoặc cấu hình host | Kiểm tra VPC/vSwitch IPv6, gán ENI, image, giới hạn instance |
Có IPv6 nhưng `ip -6 route` thiếu đường đích | Lỗi định tuyến/route table | Xem prefix vSwitch, `::/0`, custom table, IPv6 Gateway |
`dig AAAA` rỗng | Hostname không công bố IPv6 | Kiểm tra DNS record/ALB DNS; chưa suy ra server IPv6 hỏng |
`curl -4` thành công, `curl -6` timeout | Đường IPv6 không tới được endpoint | Xem ALB public IPv6, security group, bandwidth, route, listener |
`curl -6` kết nối được nhưng HTTP 5xx | Hạ tầng IPv6 tới ứng dụng; lỗi có thể ở backend | Kiểm tra trace, database/downstream, app log |
TLS thất bại trên IPv6, IPv4 thành công | Có thể cấu hình TLS/SNI/listener khác nhau | So sánh hostname, certificate, listener, termination |
Internal IPv6 OK, public IPv6 lỗi | Vấn đề Internet path hoặc quyền inbound/outbound | Xem Internet bandwidth, gateway/route/egress-only, SG |
Chỉ một ISP/thiết bị client thất bại | Có thể do đường mạng ngoài cloud, MTU hoặc resolver | So sánh mạng truy cập và packet/metric; tránh đổ lỗi cho DNS ngay |

**Mẹo kiểm thử:** nếu chỉ kiểm tra `curl https://api.example.com` không ép họ địa chỉ, client có thể tự chọn IPv4 nên bài kiểm tra **không chứng minh** IPv6 hoạt động. Phải kiểm tra độc lập cả hai, và ghi dấu family trong log.

## 9. Spring Boot và dịch vụ ứng dụng trong dual stack

Để ứng dụng Java nhận request IPv6, các yếu tố sau cần đồng thời đúng:

- Hệ điều hành có IPv6 và network interface/route phù hợp.
- Listener thực sự bind được trên IPv6 (thường là `::` hoặc cấu hình không hạn chế họ địa chỉ tùy Java/OS/server).
- ECS security group, host firewall và load balancer có đường tới listener.
- Ứng dụng không ép tất cả kết nối ra thành IPv4.
- Các dependency như RDS/Redis/OSS được truy cập qua endpoint hỗ trợ họ địa chỉ cần dùng.

**Không mặc định `0.0.0.0` và `::` là đồng nghĩa.** Binding tới `0.0.0.0` có ý nghĩa IPv4 wildcard; `::` là IPv6 wildcard và khả năng nhận IPv4-mapped socket có thể phụ thuộc OS/JVM. Hãy xác minh bằng `ss` và phép thử kết nối thật thay vì dựa vào mỗi cấu hình.

Ví dụ cấu hình port và actuator của Spring Boot, **không tự đảm bảo dual stack**:

```yaml
# application.yml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Kiểm tra ứng dụng đang lắng nghe ở đâu bằng `ss -lnt`; nếu thiết lập bind address riêng, phải thử lại IPv4 và IPv6. Không tự mở cổng actuator ra Internet chỉ để health check. Đối với Java HTTP client, cần dùng hostname/URL hợp lệ, để resolver và thư viện thực hiện lựa chọn family phù hợp và đặt timeout rõ ràng.

### 9.1. Các vấn đề ứng dụng cần sửa khi xuất hiện IPv6

| Vấn đề | Biểu hiện | Cách xử lý |
|---|---|---|
Code regex chỉ chấp nhận `x.x.x.x` | Từ chối IP IPv6 của người dùng | Dùng thư viện parser IP chuẩn, lưu dạng nhị phân/canonical đúng kiểu |
Lưu IP vào cột quá ngắn | Bị cắt địa chỉ và hỏng audit | Thiết kế schema chứa cả IPv4/IPv6 (ví dụ đủ cho địa chỉ IPv6 dạng chuỗi) |
Ghép IP và port bằng dấu `:` | URL sai với IPv6 | Dùng cú pháp `[2001:db8::1]:443` trong URL và URI builder |
Rate limiting theo IP chuỗi | Bị bypass do nhiều biểu diễn IPv6 | Chuẩn hóa địa chỉ, cân nhắc phân nhóm prefix theo chính sách nghiệp vụ |
Whitelist chỉ có IPv4 | Client IPv6 hoặc đối tác bị chặn | Tách danh sách IPv4/IPv6 và review chính sách |
Đọc IP gốc sai qua proxy | Log chỉ thấy IP ALB hoặc tin header giả | Cấu hình trusted proxy/header theo tài liệu ALB và framework |
Health check chỉ qua IPv4 | Bỏ sót sự cố IPv6 | Health/check synthetic ở cả hai họ |

Việc chọn IPv4 hay IPv6 trên đường outbound phải tuân theo DNS và đặc tính thư viện. Không ép `java.net.preferIPv4Stack=true` một cách vô thức rồi cho rằng ứng dụng đã sẵn sàng nhận IPv6; kiểm tra các tham số JVM và stack mạng khi chẩn đoán.

## 10. Container, ACK và serverless: lưu ý riêng

Khi workload chạy trên ACK hoặc nền tảng quản lý container, có thêm lớp network: địa chỉ node, Pod, Service, CNI, Ingress và LoadBalancer. **ECS node có IPv6** không tự chứng minh **Pod và Service hỗ trợ dual stack**. Phải kiểm tra phiên bản Kubernetes, CNI, loại cluster, region và tính năng cụ thể của Alibaba Cloud ACK.

Với SAE, Function Compute, API Gateway hoặc các dịch vụ serverless:

1. Xác minh liệu endpoint công khai hỗ trợ inbound IPv6 hay không.
2. Xác minh luồng tới VPC và các dependency có IPv6 hay chỉ IPv4.
3. Đảm bảo subnet/vSwitch, security policy và DNS phù hợp với runtime thật.
4. Kiểm tra quota, runtime lifecycle, log và cách roll back trước khi bật production.

Tương tự, OSS, RDS, Redis/cache, message queue và event bus có phạm vi hỗ trợ IPv6 **khác nhau theo sản phẩm/endpoint**. Không đưa ra kết luận “đã bật IPv6 cho VPC thì tất cả endpoint dịch vụ Alibaba Cloud nhận IPv6”. Nên giữ đường IPv4 với dependency chưa xác minh được.

## 11. Quy trình chuyển đổi production theo pha

Thay đổi mạng production cần chia nhỏ để có thể xác định lỗi và khôi phục trong giới hạn thay đổi.

```mermaid
flowchart LR
    AUDIT["Kiểm kê và điều kiện hỗ trợ"]
    LAB["Lab VPC / IPv6 test"]
    EDGE["Bật dual stack tại biên"]
    PROBE["Synthetic IPv4 & IPv6"]
    DNS["Mở DNS/traffic production theo kế hoạch"]
    OBS["Theo dõi metric theo ip_family"]
    BACK["Rollback và điều tra"]
    DONE["Ổn định rồi mở rộng nội bộ"]
    AUDIT --> LAB --> EDGE --> PROBE
    PROBE -->|"Đạt"| DNS --> OBS
    PROBE -->|"Không đạt"| BACK
    OBS -->|"Có lỗi"| BACK
    OBS -->|"Đạt SLO"| DONE
```

### Pha 0 — Xác định tiêu chí thành công

Chọn SLO và điều kiện rõ ràng, ví dụ **giả định cho bài tập**: `p95 HTTPS < 500 ms`, tỷ lệ lỗi HTTP `< 1%` trên cả IPv4/IPv6, thời gian khôi phục trong phạm vi change window. Các số này **không phải** cam kết mặc định của Alibaba Cloud, phải đo bằng tải và vùng truy cập cụ thể. Lập ma trận thiết bị/ISP/region/client, bao gồm mạng IPv4-only, dual stack và IPv6-preferred.

### Pha 1 — Xây thử trên non-production

Tạo/bật VPC dual stack ở region hỗ trợ; cấp prefix cho vSwitch, IPv6 cho ENI, kiểm thử security group, route nội bộ và Internet nếu cần. Dùng endpoint thử nghiệm, không lấy log chứa dữ liệu khách hàng thật. Kiểm thử DNS `AAAA`, TLS, host routing, Java outbound, ICMPv6/path MTU.

### Pha 2 — Bật IPv6 ở entry point

Cấu hình ALB dual stack hoặc sản phẩm entry hỗ trợ. Kiểm tra đúng cách bật IPv6 Internet cho **ALB**. Duy trì backend qua IPv4 nếu mục tiêu chỉ là client IPv6. Cấu hình WAF, logging, IP allowlist/rate limiting theo hai họ địa chỉ. Đo riêng `curl -4`, `curl -6` và synthetic probe theo vị trí.

### Pha 3 — Chuyển DNS production

Chọn thời điểm phù hợp, kiểm tra trạng thái public IPv6, cấp phát certificate/TLS và log. Publish record theo cách được sản phẩm hỗ trợ. Giữ `A`/đường IPv4 đang hoạt động và theo dõi cả lượng truy cập từ client IPv4 lẫn IPv6. Lưu trạng thái DNS và tham số hạ tầng đã deploy để rollback.

### Pha 4 — Mở rộng vào backend (nếu cần)

Chỉ khi có yêu cầu: cấu hình ECS/ACK/ứng dụng nhận IPv6, cập nhật dependency, test chức năng/hiệu năng/security. Xử lý từng thành phần theo thứ tự phụ thuộc, không chuyển mọi service cùng lúc.

### Pha 5 — Đánh giá sau rollout

Tổng hợp tỷ lệ truy cập qua hai family, lỗi theo ISP/region, độ trễ, log network, chi phí băng thông IPv6, rule đang mở và tài nguyên phát sinh. Chốt tài liệu vận hành, dashboard, runbook và lịch rà soát.

## 12. Rollback và những thay đổi khó đảo ngược

Rollback phải phân biệt **đường phục vụ công khai** và **cấu hình địa chỉ ở VPC**:

- Nếu lỗi chỉ ở public IPv6, có thể **ngừng công bố hostname IPv6**, đổi cấu hình public IPv6/ALB hoặc hạn chế truy cập theo quy trình được phê duyệt; IPv4 vẫn phục vụ. Cần tính TTL DNS, cache resolver và các kết nối đang tồn tại.
- Nếu lỗi ở ứng dụng, rollback bản deploy, rule hoặc listener theo cấu hình đã biết hoạt động; dùng metric/trace để xác nhận hồi phục.
- Nếu lỗi ở custom route table, kiểm tra đường `::/0`, các route nội bộ và dependency trước khi chỉnh. Sửa route có thể ảnh hưởng nhiều instance trong cùng vSwitch.
- **Không coi việc tắt IPv6 VPC/vSwitch là nút rollback đơn giản.** Prefix IPv6 đã kích hoạt có ràng buộc không thể gỡ như tài liệu giới hạn sản phẩm nêu; thay đổi kiến trúc địa chỉ có thể đòi hỏi kế hoạch thay thế tài nguyên.
- Trước mọi sửa đổi lớn, lưu IaC plan, ảnh chụp cấu hình, dữ liệu liên quan và đường truy cập quản trị dự phòng.

Rollback thành công khi thử lại **IPv4 health, IPv6 health theo mục tiêu mới, tỷ lệ lỗi, độ trễ và nghiệp vụ thực tế**; không chỉ khi màn hình console hiển thị xanh.

## 13. Quan sát hệ thống theo `ip_family`

Nếu gom cả IPv4 và IPv6 vào một số tổng, sự cố chỉ ảnh hưởng IPv6 dễ bị che khuất. Nên bổ sung nhãn `ip_family=4|6` cho các phép đo ở lớp entry; chỉ thêm nhãn nếu dữ liệu/nguồn log đủ để xác định đúng family.

| Tín hiệu | Cần theo dõi | Cách phát hiện bất thường |
|---|---|---|
Traffic | Request/giây và băng thông theo IPv4/IPv6 | IPv6 đột ngột bằng 0 sau cập nhật DNS |
Availability | Kết quả synthetic `curl -4` và `curl -6` | IPv4 OK nhưng IPv6 timeout |
Latency | p50/p95/p99 TLS+HTTP theo family và region | IPv6 p95 tăng riêng tại một ISP |
HTTP errors | 4xx/5xx theo family | 403 do IPv6 allowlist, 5xx do backend |
Connection errors | DNS, TCP timeout, TLS, retransmission | Phân biệt DNS và routing/listener |
Security events | Rule change, deny logs, WAF/rate limit | Mở `::/0` ngoài ý muốn |
Infrastructure | IPv6 Gateway Internet bandwidth, quota, ALB metrics | Băng thông gần giới hạn hoặc phát sinh chi phí |
Dependencies | Lỗi tới RDS/OSS/queue theo endpoint và family được dùng | API tốt nhưng downstream thiếu hỗ trợ IPv6 |

Tận dụng **CloudMonitor**, **Simple Log Service (SLS)**, **ARMS** và log load balancer theo khả năng thực tế. Không giả định mọi metric của mọi dịch vụ tự có nhãn IPv4/IPv6; khi thiếu, cần chủ động tạo synthetic check hoặc ghi log ứng dụng/proxy với trường family được chuẩn hóa. Không log token, cookie hoặc dữ liệu cá nhân chỉ để phục vụ phân tích network.

## 14. Chi phí và năng lực khi dùng IPv6

IPv6 giúp mở rộng kết nối nhưng không đồng nghĩa giảm toàn bộ chi phí Internet. Với Alibaba Cloud, một số hoạt động cần **kích hoạt IPv6 Internet bandwidth** theo địa chỉ/tài nguyên; có thể phát sinh phí theo băng thông hoặc lưu lượng tùy lựa chọn, cộng với chi phí ALB, log, giám sát và lưu lượng qua các dịch vụ khác.

| Hạng mục | Câu hỏi chi phí | Gợi ý |
|---|---|---|
IPv6 Internet bandwidth | Địa chỉ nào thật sự cần Internet IPv6? Phương thức tính phí nào? | Chỉ bật cho tài nguyên cần và đo egress |
IPv6 Gateway | Cấu hình nào thuộc phạm vi tính phí? | Xem biểu phí/quota theo region |
Public ALB dual stack | Public IPv6 của ALB được tính phí/giới hạn ra sao? | So sánh với giải pháp edge đang dùng |
Traffic & data transfer | Tăng/giảm outbound và cross-region khi chuyển đường đi? | Xem hóa đơn theo tài nguyên/loại traffic |
Observability | Log, metric, trace có tăng số lượng trường/bản ghi? | Chọn retention và sampling phù hợp |
Tính sẵn sàng | Có phát sinh bản sao, endpoint test, kiểm thử từ nhiều region? | Gắn với SLO và kế hoạch rollout |

Không đưa một con số giá cố định vào thiết kế nếu chưa xác nhận ngày, region, phương án thanh toán và tài nguyên. Theo dõi ngân sách/cảnh báo cho môi trường thử nghiệm; tránh để tài nguyên public bandwidth test chạy vô hạn sau khi hoàn tất.

## 15. Tình huống thực hành: bật IPv6 cho API Java

**Bối cảnh:** ứng dụng thương mại điện tử có Spring Boot API, hai ECS ở hai zone sau một ALB, RDS làm cơ sở dữ liệu, OSS lưu ảnh. Hiện tại khách hàng chỉ truy cập IPv4. Nhóm muốn phục vụ người dùng IPv6 mà không thay đổi kết nối RDS trong đợt đầu.

### 15.1. Yêu cầu thiết kế

- Giữ nguyên đường API IPv4 đã chạy ổn định.
- Khách hàng có thể truy cập HTTPS qua IPv6 nếu mạng của họ hỗ trợ.
- Không public IPv6 trực tiếp cho RDS, cache hoặc ECS backend.
- Có dashboard tách tỷ lệ lỗi và độ trễ IPv4/IPv6.
- Có cách rollback nếu lượng lỗi IPv6 vượt ngưỡng thí điểm.
- Mọi chi phí IPv6 phát sinh có owner và cảnh báo.

### 15.2. Thiết kế đề xuất

**Giai đoạn đầu:** cấu hình **ALB dual stack ở biên**, bật khả năng Internet IPv6 cho ALB theo hướng dẫn của sản phẩm, cấu hình HTTPS/listener và mạng liên quan. Giữ ALB → ECS, ECS → RDS/OSS ở đường kết nối hiện có nếu hỗ trợ. Dùng tên miền thử nghiệm để kiểm tra IPv6 thật, sau đó chuyển public DNS theo change window. Vì không cần ECS gọi Internet IPv6 trực tiếp, **không bật IPv6 Internet bandwidth cho mọi ECS** một cách máy móc.

**Giai đoạn sau (nếu có nhu cầu nội bộ):** bật IPv6 tại VPC/vSwitch, gán địa chỉ cho ECS, bổ sung SG/OS/firewall và kiểm thử kết nối giữa các zone. Chỉ thêm IPv6 outbound/egress-only khi API thực sự cần gọi partner IPv6 qua Internet.

### 15.3. Checklist triển khai

- [ ] Region và sản phẩm ALB/ECS có hỗ trợ IPv6 yêu cầu.
- [ ] Có tài liệu VPC/vSwitch, IPv4 CIDR, IPv6 CIDR, route table và owner.
- [ ] Đã xác minh loại ALB và trạng thái public IPv6 riêng, listener HTTPS hoạt động.
- [ ] Backend và database chỉ nhận các đường kết nối cần thiết.
- [ ] DNS thử nghiệm giải quyết đúng `A`/`AAAA` hoặc CNAME theo ALB.
- [ ] Chạy thành công `curl -4` và `curl -6` từ mạng thử nghiệm tương ứng.
- [ ] Security group/WAF/host firewall và ICMPv6 được đánh giá phù hợp.
- [ ] Có synthetic probe, dashboard, alert cho traffic/error/p95 theo family.
- [ ] Có rollback DNS/cấu hình entry, người thực hiện và ngưỡng kích hoạt.
- [ ] Đã ghi nhận chi phí và dọn tài nguyên lab sau kiểm thử.

### 15.4. Bảng phép thử mẫu

| Phép thử | Kết quả mong đợi |
|---|---|
IPv4-only client gọi API | Vẫn thành công |
IPv6-capable client ép `curl -6` | HTTPS và business response thành công |
`dig A` và `dig AAAA` | Phản ánh thiết kế DNS/ALB đang được dùng |
IPv6 client gọi endpoint không được phép | Bị chặn theo chính sách |
ECS backend không public IPv6 | Không thể khởi tạo kết nối từ Internet trực tiếp vào backend |
Lỗi public IPv6 được mô phỏng | Cảnh báo IPv6, đường IPv4 tiếp tục đáp ứng |
Rollback record/cấu hình ALB | Khôi phục trải nghiệm đã định sau TTL, được đo bởi probe |

## 16. Các sai lầm phổ biến

| Nhận định sai | Hướng hiểu và sửa |
|---|---|
“Bật IPv6 ở VPC là ECS đã ra Internet IPv6.” | Cần cấp IPv6 cho ENI, cấu hình OS, route, Internet bandwidth và security theo loại kết nối |
“IPv6 global address nghĩa là máy đã public.” | Trên Alibaba Cloud VPC, IPv6 mặc định chỉ phục vụ giao tiếp nội bộ khi chưa bật Internet bandwidth |
“Security group IPv4 tự áp dụng IPv6.” | Phải kiểm tra các rule IPv6 riêng, nhất là nguồn `::/0` |
“ALB dual stack có nghĩa mọi backend đã dual stack.” | Client-facing protocol family và đường tới backend là hai phạm vi riêng |
“ALB dual stack đã public IPv6 khi IPv4 public.” | Cần kiểm tra trạng thái public IPv6 của ALB theo tính năng sản phẩm |
“Cứ thêm AAAA trước rồi kiểm tra sau.” | DNS AAAA khiến client thử IPv6; phải kiểm thử network, TLS và health trước khi publish |
“Dùng IPv6 là không cần firewall.” | Cần giới hạn inbound/outbound, audit và bảo vệ host như IPv4 |
“Chặn toàn bộ ICMPv6 cho an toàn.” | Có thể làm hỏng cơ chế thiết yếu và MTU; lọc đúng loại thông điệp |
“VPC có IPv6 thì OSS/RDS/ACK mặc nhiên hỗ trợ IPv6.” | Khả năng của từng endpoint/service và region phải kiểm chứng |
“Rollback chỉ cần tắt IPv6 ở mọi chỗ.” | Prefix IPv6 VPC/vSwitch có ràng buộc khó đảo ngược; ưu tiên rollback public path |
“Curl bình thường thành công là chứng minh dual stack.” | Cần kiểm tra ép cả `curl -4` lẫn `curl -6` |

## 17. Câu hỏi ôn tập

1. Dual stack khác IPv6-only như thế nào? Vì sao một ứng dụng có thể hỗ trợ client IPv6 dù backend còn dùng IPv4?
2. Điều kiện tối thiểu để hai ECS liên lạc với nhau bằng IPv6 trong cùng VPC Alibaba Cloud là gì?
3. IPv6 Gateway, route `::/0` và IPv6 Internet bandwidth giữ những vai trò khác nhau ra sao?
4. Vì sao cần kiểm tra custom route table khi bật Internet IPv6 cho ECS?
5. Sự khác biệt giữa egress-only rule và việc mở Internet inbound trực tiếp đến ECS là gì?
6. Tại sao thêm AAAA cho một hostname trước khi cấu hình ALB/public path có thể khiến một phần người dùng bị lỗi?
7. Có cần bật IPv6 cho RDS ngay khi triển khai dual stack ở ALB không? Hãy giải thích.
8. Một ứng dụng Java lưu log IP client vào cột chỉ dài 15 ký tự sẽ có vấn đề gì khi chuyển dual stack?
9. Tại sao health check và alert cần phân tách IPv4/IPv6 thay vì chỉ đo tổng request?
10. Với sự cố IPv6 production, bạn sẽ rollback thành phần nào trước và xác nhận hồi phục bằng tín hiệu nào?

## 18. Tài liệu tham khảo và giới hạn áp dụng

Các nguồn chính thức sau giúp đối chiếu thao tác, hỗ trợ theo region, hạn mức và biểu phí hiện hành:

- [Alibaba Cloud VPC — Enable IPv6 for a VPC](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/enable-ipv6-for-a-vpc)
- [Alibaba Cloud ECS — Enable IPv6 for ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/step-1-create-a-vpc-that-supports-ipv6-addressing-step-1-create-a-vpc-that-supports-ipv6-addressing)
- [Alibaba Cloud IPv6 Gateway — Create and manage an IPv6 Gateway](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/create-and-manage-an-ipv6-gateway/)
- [Alibaba Cloud IPv6 Gateway — IPv6 Internet bandwidth](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/enable-and-manage-ipv6-internet-bandwidth)
- [Alibaba Cloud IPv6 Gateway — Egress-only rules](https://www.alibabacloud.com/help/en/ipv6-gateway/user-guide/create-and-manage-an-egress-only-rule)
- [Alibaba Cloud IPv6 Gateway — Limits](https://www.alibabacloud.com/help/en/ipv6-gateway/product-overview/limits)
- [Alibaba Cloud VPC — Route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/)
- [Alibaba Cloud ECS — Security group rules](https://www.alibabacloud.com/help/en/ecs/user-guide/security-group-rules)
- [Alibaba Cloud ALB — EnableLoadBalancerIpv6Internet](https://www.alibabacloud.com/help/en/slb/application-load-balancer/developer-reference/api-alb-2020-06-16-enableloadbalanceripv6internet)
- [Alibaba Cloud DNS — Add DNS records](https://www.alibabacloud.com/help/en/dns/pubz-add-parsing-record)

**Thời điểm đối chiếu:** tháng 11/2026. Tài liệu sản phẩm thay đổi theo thời gian; trước triển khai production cần kiểm tra lại tính khả dụng ở region, phiên bản, hạn mức và cấu hình đang sử dụng.

Kết nối IPv6 thành công là kết quả của **đúng địa chỉ + đúng route + đúng chính sách + đúng listener + đúng DNS + kiểm thử độc lập hai họ địa chỉ**. Thiết kế dual stack trên Alibaba Cloud nên bắt đầu từ yêu cầu của client và workload, mở rộng theo pha, bảo vệ Internet path, đo cả IPv4 lẫn IPv6 và có phương án rollback phù hợp với các ràng buộc của VPC.
