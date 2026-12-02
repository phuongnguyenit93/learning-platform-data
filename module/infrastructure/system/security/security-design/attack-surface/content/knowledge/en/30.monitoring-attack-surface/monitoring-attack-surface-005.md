# New port monitoring

## Mục tiêu

Một cổng mạng mới có thể xuất hiện khi service bắt đầu lắng nghe, container được publish port, load balancer thêm listener, firewall thay đổi rule hoặc workload được chuyển sang subnet khác. Thay đổi này có thể tạo đường truy cập mới đến dịch vụ quản trị, database, API hoặc giao thức nội bộ. Nếu cổng được mở ngoài dự kiến, dịch vụ có thể bị tiếp cận từ Internet hoặc từ một vùng mạng có mức tin cậy thấp hơn.

New port monitoring là hoạt động theo dõi liên tục các cổng và listener đang hoạt động, đối chiếu trạng thái runtime với cấu hình mạng đã phê duyệt, sau đó xác minh thay đổi về service, nguồn truy cập và mức phơi lộ. Mục tiêu là phát hiện sớm cổng mới, cổng đổi phạm vi truy cập, dịch vụ không có owner và rule mạng làm mở rộng bề mặt tấn công.

Sau bài học, người học có thể:

- Phân biệt cổng lắng nghe, listener, service và rule cho phép lưu lượng.
- Xây dựng baseline cổng theo tài sản, giao thức, môi trường và vùng mạng.
- Thu thập tín hiệu từ host, container, cloud, firewall, load balancer và Kubernetes.
- Đánh giá rủi ro dựa trên service, exposure, nguồn truy cập và quyền liên quan.
- Thiết kế cảnh báo, xác minh an toàn, xử lý drift và đo lường hiệu quả.

## 1. Cổng mạng và bề mặt tấn công

Cổng mạng là định danh logic trong giao thức truyền tải, thường là TCP hoặc UDP, giúp hệ điều hành chuyển lưu lượng đến ứng dụng hoặc service phù hợp. Một cổng được cấu hình trong firewall chưa chắc có service đang lắng nghe; ngược lại, một process có thể lắng nghe trên host nhưng chưa thể truy cập từ mạng bên ngoài nếu không có đường định tuyến và rule cho phép.

Đánh giá cổng cần xem xét toàn bộ đường đi:

1. Process hoặc container có socket lắng nghe trên địa chỉ và cổng nào.
2. Host firewall hoặc network policy cho phép nguồn nào truy cập.
3. Subnet, route table, security group, ACL và gateway có chuyển lưu lượng hay không.
4. Load balancer, ingress hoặc proxy có listener và backend tương ứng không.
5. Dịch vụ đích yêu cầu authentication, authorization và mã hóa như thế nào.

Không đồng nhất “port open” với “service dễ bị khai thác”. Cổng chỉ là một tín hiệu. Rủi ro phụ thuộc vào service thực tế, phiên bản, cấu hình, quyền, dữ liệu, khả năng tiếp cận và các lớp kiểm soát.

## 2. Phạm vi cổng cần theo dõi

Giám sát cần bao phủ cả cổng public, partner, internal, management và các listener chỉ tồn tại trong môi trường cloud hoặc container. Những thay đổi thường gặp gồm:

| Loại thay đổi | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Listener mới trên host | Process bắt đầu bind TCP 8080 | Dịch vụ mới có thể truy cập từ mạng ngoài dự kiến |
| Cổng publish từ container | Container port 8080 được map ra host 0.0.0.0:8080 | Service nội bộ bị đưa ra host hoặc Internet |
| Cloud security group | Thêm inbound TCP 22 từ dải nguồn rộng | Mở đường truy cập quản trị |
| Firewall/NACL | Thêm rule allow TCP/UDP | Thay đổi ranh giới mạng và đường đi |
| Load balancer listener | Thêm TCP 8443 hoặc UDP listener | Công bố service mới qua điểm biên |
| Kubernetes Service/Ingress | NodePort hoặc LoadBalancer mới | Mở cổng ở node hoặc tạo public endpoint |
| Service mesh | Thay đổi port và policy giữa workload | Thay đổi luồng service-to-service |
| Giao thức UDP | Mở DNS, syslog hoặc service media | Có thể bỏ sót nếu chỉ theo dõi TCP |
| Địa chỉ bind | Chuyển từ 127.0.0.1 sang 0.0.0.0 | Mở rộng phạm vi tiếp cận mà không đổi số port |

Theo dõi cả thay đổi địa chỉ bind và phạm vi nguồn, không chỉ số port. Cổng 8443 chỉ bind loopback có ý nghĩa khác với cùng cổng bind trên mọi interface và được cho phép từ Internet.

## 3. Thiết lập baseline cổng

Baseline cần mô tả trạng thái đã được phê duyệt cho từng tài sản và môi trường. Một bản ghi tối thiểu gồm:

| Trường | Mục đích |
|---|---|
| Asset ID/hostname | Định danh host, workload hoặc thiết bị |
| Environment/account/region | Vị trí triển khai và phạm vi quản lý |
| Protocol/port | TCP, UDP hoặc giao thức liên quan và số cổng |
| Bind address | Loopback, địa chỉ interface cụ thể hoặc wildcard |
| Process/service | Tên process, container, service hoặc workload |
| Exposure | Internet, partner, internal, management hoặc isolated |
| Allowed source | CIDR, security group, identity hoặc vùng mạng được phép |
| Network path | Firewall, security group, route, LB, ingress và policy |
| Owner/purpose | Nhóm phụ trách và lý do nghiệp vụ cần cổng |
| Lifecycle/approval | Active, temporary, deprecated, change ID và thời hạn |
| Evidence | Thời điểm thu thập, nguồn dữ liệu và kết quả xác minh |

Baseline phải phân biệt trạng thái mong muốn và trạng thái quan sát. Trạng thái mong muốn lấy từ cấu hình được review; trạng thái quan sát lấy từ socket, flow log, firewall và control plane. Không tự động biến mọi cổng vừa phát hiện thành cổng hợp lệ.

Với cổng tạm thời dùng cho migration hoặc troubleshooting, ghi người phê duyệt, nguồn được phép, thời điểm hết hạn và cách tự động đóng. Cổng không có mục đích, owner hoặc thời hạn cần được xem xét.

## 4. Nguồn tín hiệu giám sát

Kết hợp telemetry ở host, workload và lớp mạng:

| Nguồn | Tín hiệu | Điểm mù |
|---|---|---|
| Host socket/process inventory | Process mới bind địa chỉ/cổng, PID và executable | Snapshot có thể bỏ lỡ listener tồn tại ngắn |
| EDR/host telemetry | Process start, network bind và connection | Cần kiểm tra agent coverage và quyền thu thập |
| Host firewall | Rule allow/deny mới hoặc thay đổi | Không thể hiện đầy đủ rule ở network/cloud layer |
| Cloud audit/config | Security group, NACL, firewall, listener và route thay đổi | Phải bao phủ mọi account, region và subscription |
| VPC/VNet flow log | Kết nối tới port, source/destination và action | Chỉ thấy traffic đi qua điểm thu thập; không chứng minh service đang listen |
| Load balancer/proxy | Listener, frontend port, backend mapping | Có thể che khuất cổng thực tế ở backend |
| Container runtime | Port mapping, host network và process trong container | Workload ngắn hạn có thể bị bỏ lỡ nếu thu thập chậm |
| Kubernetes API/audit | Service type, NodePort, LoadBalancer, ingress và policy | Cần bao phủ cluster và namespace |
| Network scanner được phép | Cổng có thể truy cập từ điểm quan sát cụ thể | Kết quả phụ thuộc nguồn scan, thời điểm và policy mạng |
| CMDB/config repository | Cấu hình dự kiến và owner | Có thể không khớp trạng thái runtime |

Mỗi nguồn cần được gắn owner, tần suất, retention, độ tin cậy và trạng thái hoạt động. Cảnh báo khi nguồn quan trọng ngừng gửi dữ liệu vì thiếu telemetry có thể tạo điểm mù lớn hơn một thay đổi riêng lẻ.

## 5. Phát hiện thay đổi cổng

Chuẩn hóa dữ liệu để đối chiếu chính xác. Một sự kiện nên bao gồm asset, protocol, port, bind address, process/service, source scope, destination scope, environment và thời điểm. Tương quan nhiều nguồn để phân biệt cổng đang lắng nghe với cổng chỉ được mở trong firewall.

Quy trình đối chiếu:

1. Thu thập trạng thái socket, process, rule mạng và listener.
2. Chuẩn hóa địa chỉ IP, CIDR, protocol, port và định danh workload.
3. Ghép listener với process hoặc backend service nếu có bằng chứng.
4. So sánh trạng thái quan sát với baseline đã phê duyệt.
5. Phân loại added, removed, bind-address-changed, source-scope-expanded hoặc listener-remapped.
6. Làm giàu với owner, vulnerability, exposure, identity và data classification.
7. Tạo cảnh báo theo mức rủi ro và liên kết change record.

Ví dụ diff:

```text
Asset: app-prod-17
Environment: production

ADDED       TCP 0.0.0.0:8080  process=admin-console
FIREWALL    source=10.20.0.0/16 -> 0.0.0.0/0
SERVICE     admin-console  owner=unknown
BASELINE    no approved listener on TCP/8080
```

Sự kiện này có nhiều dấu hiệu cần ưu tiên: listener bind trên mọi interface, nguồn truy cập mở rộng ra mọi địa chỉ và service quản trị chưa có owner. Đội vận hành cần xác minh cấu hình, change record và đường mạng trước khi quyết định chặn hoặc cô lập.

Theo dõi cả cổng bị đóng. Cổng đã được gỡ khỏi security group có thể vẫn được phép qua firewall khác; process có thể tiếp tục lắng nghe; hoặc listener có thể được tạo lại bởi orchestration. Chỉ đóng cảnh báo khi trạng thái thực tế đã được xác minh ở các lớp liên quan.

## 6. Đánh giá rủi ro của cổng mới

Không dùng số cổng làm căn cứ duy nhất. Cổng phổ biến không mặc nhiên an toàn, và cổng không phổ biến không mặc nhiên nguy hiểm. Đánh giá theo các chiều:

| Chiều | Câu hỏi |
|---|---|
| Service identity | Process nào đang lắng nghe? Có khớp service dự kiến không? |
| Bind address | Chỉ loopback, interface nội bộ hay mọi interface? |
| Exposure | Có thể truy cập từ Internet, partner, user network hoặc workload khác không? |
| Source scope | CIDR hoặc security group được phép có rộng hơn nhu cầu không? |
| Authentication | Service có xác thực caller và bảo vệ credential không? |
| Authorization | Quyền có được kiểm tra ở service và tài nguyên đích không? |
| Encryption | Giao thức có bảo vệ dữ liệu khi truyền và xác thực peer không? |
| Vulnerability | Service/version có lỗ hổng đã biết hoặc cấu hình yếu không? |
| Privilege | Process chạy với quyền hệ điều hành hoặc cloud nào? |
| Data/function | Service xử lý dữ liệu nhạy cảm hay chức năng quản trị nào? |
| Ownership | Có owner, change record, mục đích và thời hạn không? |

Ưu tiên cao khi cổng mới mở ra Internet hoặc vùng không tin cậy, trỏ đến dịch vụ quản trị/database, chạy với quyền cao, xử lý dữ liệu nhạy cảm, dùng giao thức không mã hóa hoặc không có owner. Cổng nội bộ vẫn cần đánh giá nếu có thể được gọi từ workload bị xâm nhập.

## 7. Cảnh báo và triage

Một cảnh báo hữu ích nên chứa:

- Asset, environment, account/region và service owner.
- Protocol, port, bind address, process và container/workload identity.
- Rule mạng trước/sau, nguồn được phép và đường đi liên quan.
- Thời điểm phát hiện, nguồn telemetry và độ tin cậy.
- Baseline và change record hoặc commit có liên quan.
- Exposure, quyền, dữ liệu và mức ưu tiên.
- Hướng xác minh an toàn và hành động khuyến nghị.

Quy trình triage:

1. Xác nhận cổng và listener có tồn tại trong trạng thái hiện tại không.
2. Xác định process/service thực tế, owner và mục đích nghiệp vụ.
3. Tìm change record, pipeline, cloud audit hoặc thao tác quản trị tạo thay đổi.
4. Kiểm tra bind address, source scope, route, firewall và listener ở các lớp.
5. Đánh giá authentication, authorization, mã hóa, phiên bản và dữ liệu.
6. Chọn hành động: phê duyệt và cập nhật baseline; giới hạn nguồn; tắt listener; hoặc xử lý sự cố theo quy trình.
7. Xác minh sau hành động và lưu bằng chứng.

Nếu thay đổi hợp lệ, cập nhật baseline sau khi review hoàn tất. Nếu không được phê duyệt, xác định owner và thời hạn xử lý. Với cổng public có nguy cơ khai thác trực tiếp, áp dụng quy trình containment theo thẩm quyền, đồng thời ghi lại cấu hình và bằng chứng cần thiết.

## 8. Kiểm tra an toàn và xác minh

Ưu tiên kiểm tra thụ động từ cấu hình và telemetry. Khi cần xác minh chủ động, chỉ kiểm tra tài sản thuộc phạm vi và dùng nguồn scan được phê duyệt. Xác định trước địa chỉ nguồn, tốc độ, thời gian, giao thức và điều kiện dừng. Tránh quét rộng hoặc gửi payload đến dịch vụ sản xuất khi không cần thiết.

Các bước xác minh có thể gồm:

- Đọc inventory socket/process từ agent hoặc host được quản lý.
- Kiểm tra rule firewall/security group và route table từ control plane.
- Đối chiếu listener ở load balancer, ingress và service mesh.
- Kiểm tra flow log để xác định nguồn thực tế đã kết nối.
- Thử kết nối nhẹ từ một điểm nguồn được cho phép để xác nhận phạm vi truy cập.
- Xác minh từ một điểm nguồn không được phép rằng kết nối bị chặn, nếu kế hoạch kiểm thử cho phép.

Một kết quả scan “closed” chỉ phản ánh quan sát từ nguồn và thời điểm đó. Firewall có thể chặn scan nhưng vẫn cho phép nguồn khác; UDP có thể không trả lời dù service đang hoạt động. Ghi rõ giới hạn của phương pháp và kết hợp với dữ liệu cấu hình/runtime.

## 9. Kiểm soát vòng đời và drift

Mỗi cổng được phê duyệt cần có mục đích, owner, phạm vi nguồn, thời hạn và cách đóng. Đối với thay đổi tạm thời, dùng rule có expiry hoặc ticket nhắc tự động. Khi kết thúc migration hoặc troubleshooting, xác minh listener và rule đã được gỡ ở mọi lớp.

Tích hợp port review vào pull request và change management:

- Phân tích IaC diff để phát hiện inbound rule, listener và port mapping mới.
- Yêu cầu owner giải thích service, nguồn truy cập và lý do mở cổng.
- Kiểm tra cổng quản trị và database theo policy riêng.
- Chặn rule mở rộng từ CIDR hẹp sang toàn Internet nếu chưa có phê duyệt.
- Đối chiếu trạng thái runtime sau deploy để phát hiện cấu hình không khớp.

Định kỳ reconciliation giữa baseline, cấu hình cloud, host socket và flow log. Khi cổng không còn được dùng, xác nhận consumer đã chuyển đổi trước khi gỡ. Không giữ listener chỉ vì không biết ai đang sử dụng; cần tìm owner và quyết định vòng đời rõ ràng.

## 10. Ví dụ: cổng quản trị mới trong cluster

Một nhóm triển khai công cụ quản trị nội bộ trên Kubernetes. Service mới được tạo với `type: NodePort`, làm một cổng trên các node có thể nhận kết nối. Manifest không có ticket phê duyệt, và network policy hiện tại cho phép nguồn từ nhiều subnet.

Hệ thống giám sát tương quan Kubernetes audit event, service inventory và flow log. Cảnh báo chỉ ra namespace, service account, NodePort, node pool, nguồn truy cập và owner chưa xác định. Nhóm xác minh rằng công cụ chỉ cần truy cập từ mạng quản trị. Họ chuyển service sang mô hình private phù hợp, giới hạn network policy theo nguồn quản trị, bổ sung authentication và logging, rồi kiểm tra lại từ mạng quản trị và một vùng nguồn không được phép.

Sau khi xác minh, nhóm cập nhật baseline, owner và change record; đồng thời thêm policy trong pipeline để phát hiện NodePort mới hoặc LoadBalancer public ngoài danh sách cho phép. Ví dụ cho thấy port monitoring cần quan sát cả orchestration và network policy, vì một service có thể được công bố mà không thay đổi cấu hình host thủ công.

## 11. Chỉ số vận hành

Theo dõi các chỉ số có mẫu số và phạm vi rõ:

| Chỉ số | Ý nghĩa |
|---|---|
| Asset port coverage | Tỷ lệ host/workload quan trọng có inventory cổng cập nhật |
| Approved listener ratio | Tỷ lệ listener đang hoạt động khớp baseline được duyệt |
| Unapproved port count | Số cổng/listener mới chưa có owner hoặc change record |
| Public exposure drift | Số thay đổi mở cổng từ internal/partner sang Internet |
| Detection latency | Thời gian từ khi cổng xuất hiện đến khi phát hiện |
| Triage/remediation time | Thời gian xác nhận và xử lý thay đổi không mong muốn |
| Temporary rule overdue | Số rule tạm thời quá hạn chưa được đóng hoặc gia hạn |
| Telemetry health | Tỷ lệ nguồn host/cloud/network gửi dữ liệu đúng hạn |

Rà soát cả cảnh báo false positive và thay đổi bị bỏ sót. Nếu một môi trường có inventory thiếu, không so sánh số cổng chưa duyệt với môi trường có độ bao phủ tốt mà không ghi chú. Kiểm tra mẫu các sự kiện đã đóng để bảo đảm có bằng chứng xác minh.

## 12. Những lỗi thường gặp

- **Chỉ quét TCP:** bỏ sót UDP và một số listener đặc thù. Kết hợp host, cloud và telemetry phù hợp với giao thức.
- **Chỉ theo dõi security group:** bỏ qua process lắng nghe, host firewall, container mapping và listener ở proxy.
- **Chỉ theo dõi số port:** bỏ lỡ thay đổi bind address, source CIDR hoặc service backend.
- **Coi port open là lỗ hổng:** đánh giá quá mức nếu không biết service và exposure. Xác minh process, quyền và đường mạng.
- **Coi port nội bộ là an toàn:** bỏ qua nguy cơ từ workload bị xâm nhập. Kiểm tra identity và segmentation.
- **Bỏ qua cổng tạm thời:** rule troubleshooting có thể tồn tại lâu hơn dự kiến. Gắn expiry và tự động nhắc.
- **Đóng cảnh báo theo kết quả scan đơn lẻ:** kết quả phụ thuộc nguồn và thời điểm. Đối chiếu nhiều lớp.
- **Không giám sát sức khỏe agent/log:** mất dữ liệu khiến thay đổi không được phát hiện. Tạo cảnh báo cho nguồn telemetry ngừng hoạt động.
- **Không gắn owner:** không ai quyết định cổng có cần thiết hay không. Liên kết asset inventory và service catalog.

## 13. Checklist new port monitoring

- [ ] Xác định host, cloud account, region, cluster, subnet và thiết bị thuộc phạm vi.
- [ ] Thu thập TCP/UDP listener, bind address, process và workload identity.
- [ ] Thu thập firewall, security group, NACL, route, LB, ingress và network policy.
- [ ] Gắn mỗi cổng với service, owner, mục đích, exposure và nguồn được phép.
- [ ] Tạo baseline được phê duyệt và có version/thời điểm.
- [ ] Phát hiện port/listener mới, bind-address change và source-scope expansion.
- [ ] Tương quan sự kiện với change record, cloud audit và runtime telemetry.
- [ ] Ưu tiên cổng public, quản trị, database, không mã hóa hoặc không owner.
- [ ] Thiết lập cảnh báo cho rule tạm thời hết hạn và nguồn telemetry bị gián đoạn.
- [ ] Xác minh thay đổi bằng nhiều nguồn và kiểm tra an toàn trong phạm vi.
- [ ] Đóng listener/rule không cần thiết và xác minh ở mọi lớp.
- [ ] Theo dõi coverage, exposure drift, detection latency và remediation time.

## Kết luận

New port monitoring giúp phát hiện khi dịch vụ bắt đầu lắng nghe hoặc khi đường mạng cho phép truy cập được mở rộng. Chương trình hiệu quả kết hợp trạng thái socket/runtime với firewall, cloud control plane, container, Kubernetes và flow log; đánh giá service, bind address, exposure, nguồn truy cập và owner; sau đó xác minh và xử lý theo rủi ro. Baseline có phê duyệt, rule tạm thời có thời hạn và kiểm tra drift định kỳ giúp hạn chế cổng không cần thiết tồn tại trong bề mặt tấn công.
