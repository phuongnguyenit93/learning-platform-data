# Debug port

Debug port là cổng mạng hoặc endpoint cục bộ mà runtime, ứng dụng hay công cụ phát triển mở để cho phép một debugger kết nối. Debugger có thể đọc trạng thái chương trình, xem biến, đặt breakpoint, điều khiển luồng thực thi hoặc đánh giá biểu thức trong tiến trình đang chạy. Những khả năng này rất hữu ích khi phát triển và xử lý sự cố, nhưng nếu endpoint debug có thể truy cập từ vùng mạng không phù hợp, người kết nối có thể quan sát dữ liệu nhạy cảm hoặc điều khiển ứng dụng với quyền của tiến trình.

**Debug port** là một điểm truy cập phục vụ chẩn đoán và gỡ lỗi, thường được cung cấp bởi runtime, framework, máy chủ ứng dụng, IDE agent hoặc công cụ vận hành. Bề mặt tấn công của nó gồm cổng TCP/UDP, Unix domain socket, named pipe, giao diện HTTP/WebSocket, tunnel, port-forward, quyền hệ điều hành, cấu hình xác thực và các đường mạng dẫn tới endpoint.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê debug port giúp xác định tiến trình nào đang mở giao diện chẩn đoán, giao diện đó có thể làm gì, ai có thể kết nối và cổng được mở trong bao lâu. Mục tiêu là ngăn giao diện debug xuất hiện ngoài môi trường hoặc thời gian cần thiết, giới hạn người được phép truy cập, giảm quyền của tiến trình và phát hiện cấu hình debug bất thường.

## 1. Debug port hoạt động như thế nào?

Khi một ứng dụng chạy ở chế độ debug, runtime hoặc agent có thể mở một endpoint để debugger từ IDE hoặc công cụ khác kết nối. Endpoint có thể sử dụng giao thức riêng, HTTP, WebSocket, TCP, Unix domain socket hoặc named pipe. Tùy công nghệ, debugger có thể:

- Đọc stack trace, thread, heap hoặc trạng thái runtime.
- Xem và thay đổi giá trị biến trong phiên debug.
- Đặt breakpoint và tạm dừng tiến trình.
- Step qua từng lệnh hoặc tiếp tục luồng thực thi.
- Đánh giá biểu thức trong context của chương trình.
- Gọi method hoặc thực hiện hành động thông qua runtime debug API.
- Lấy thông tin môi trường, cấu hình và dữ liệu đang nằm trong bộ nhớ.

Không phải mọi debug endpoint đều hỗ trợ toàn bộ khả năng trên. Quyền thực tế phụ thuộc giao thức, phiên bản runtime, cấu hình, adapter và quyền của tiến trình. Tuy nhiên, cần coi debug endpoint là giao diện đặc quyền vì nó thường có thể quan sát sâu hoặc thay đổi trạng thái ứng dụng.

### Một số ví dụ công nghệ

| Công nghệ | Cơ chế/giao diện thường gặp | Ví dụ cổng phổ biến |
|---|---|---:|
| Node.js | Inspector protocol qua HTTP/WebSocket | 9229 |
| Java/JVM | Java Debug Wire Protocol (JDWP) | 5005 trong nhiều cấu hình mẫu |
| Python | debugpy remote debugger | 5678 |
| .NET | Diagnostic/diagnostic IPC và debugger transport | Thường dùng socket/pipe động hoặc cấu hình riêng |
| PHP | Xdebug remote debugging | Thường cấu hình qua cổng riêng, ví dụ 9003 ở Xdebug 3 |
| Ruby | Debugger/IDE adapter tùy runtime và công cụ | Phụ thuộc cấu hình |
| Native application | GDB server, LLDB server hoặc remote debug stub | Phụ thuộc thiết bị và cấu hình |
| Mobile/emulator | Debug bridge, inspector hoặc emulator console | Phụ thuộc nền tảng |

Các số cổng chỉ là ví dụ thường gặp, không phải danh sách đầy đủ hoặc bằng chứng để kết luận một cổng đang chạy debug service. Cổng có thể thay đổi, được ánh xạ qua container, proxy hoặc tunnel, hoặc dùng socket không phải TCP. Cần xác minh process và giao thức thực tế.

## 2. Vì sao debug port thuộc attack surface?

Debug endpoint thường được thiết kế cho developer hoặc operator có quyền cao. Một số giao thức không có authentication mạnh vì giả định chỉ được truy cập từ máy cục bộ hoặc mạng phát triển. Nếu cổng bị bind ra tất cả interface, publish qua container, mở trong security group hoặc chuyển tiếp qua tunnel, giả định ban đầu có thể không còn đúng.

Các rủi ro chính:

- Người không được phép đọc dữ liệu nhạy cảm trong memory, environment hoặc runtime state.
- Kẻ tấn công điều khiển luồng thực thi hoặc đánh giá biểu thức trong tiến trình.
- Secret, token, connection string hoặc dữ liệu khách hàng bị lộ qua debugger.
- Ứng dụng bị pause, restart hoặc thay đổi trạng thái, gây gián đoạn dịch vụ.
- Quyền của process bị lạm dụng để truy cập filesystem, network hoặc cloud API.
- Một cổng debug bị quên sau khi xử lý sự cố tạo điểm vào lâu dài.
- Port-forward hoặc tunnel tạo đường truy cập vượt qua firewall policy dự kiến.
- Endpoint debug trong pod hoặc container có thể mở rộng tác động sang workload hoặc node nếu quyền quá rộng.

Độ nghiêm trọng phụ thuộc vào khả năng của debugger, quyền của tiến trình, mức nhạy cảm của dữ liệu và khả năng tiếp cận. Một debug port chỉ bind trên loopback trong máy phát triển dùng riêng có rủi ro khác với một JDWP hoặc inspector endpoint không xác thực được mở trên interface public của production.

## 3. Các loại debug endpoint cần nhận diện

Không nên chỉ tìm một danh sách cổng cố định. Debug surface có thể xuất hiện dưới nhiều dạng:

| Loại | Mô tả | Điểm cần kiểm tra |
|---|---|---|
| TCP debug listener | Runtime lắng nghe trên địa chỉ IP và port | Bind address, firewall, authentication |
| HTTP/WebSocket inspector | Giao diện debug qua HTTP hoặc WebSocket | Host, path, token, origin và proxy |
| Unix domain socket | Giao tiếp cục bộ qua filesystem socket | Owner, group, mode và mount |
| Named pipe | IPC trên hệ điều hành hỗ trợ | ACL, process identity và phạm vi |
| IDE remote agent | Agent cho phép IDE kết nối từ xa | Credential, tunnel, version và lifetime |
| Container-exposed port | Port trong container được publish ra host/network | Port mapping và network policy |
| Kubernetes port-forward | Đường truy cập tạm từ máy operator tới pod/service | RBAC, audit, session và thời gian |
| SSH tunnel/reverse tunnel | Cổng được chuyển tiếp qua SSH | Account, key, destination và tunnel lifetime |
| Device/emulator debug bridge | Giao diện quản lý hoặc debug thiết bị | USB/network exposure, pairing và authorization |
| Runtime diagnostics endpoint | API hoặc socket cung cấp dump, profiling, attach | Quyền đọc dữ liệu và khả năng điều khiển process |

Một số endpoint diagnostics chỉ cung cấp metric hoặc dump, trong khi endpoint debug đầy đủ có thể điều khiển chương trình. Inventory cần ghi rõ chức năng thay vì gộp tất cả dưới nhãn “debug”.

## 4. Bind address và phạm vi lắng nghe

Bind address quyết định interface nào nhận kết nối tới debug port. Đây là một trong những cấu hình quan trọng nhất.

Các kiểu bind thường gặp:

- **Loopback:** chỉ nhận kết nối từ cùng host, thường là 127.0.0.1 hoặc ::1.
- **Private interface:** nhận kết nối trên interface thuộc mạng nội bộ cụ thể.
- **All interfaces:** lắng nghe trên mọi interface IPv4/IPv6, tùy cách runtime cấu hình.
- **Unix socket/named pipe:** không dùng cổng IP nhưng vẫn có thể bị truy cập bởi process hoặc user có quyền phù hợp.

### Nguyên tắc

- Ưu tiên tắt debug listener khi không cần.
- Nếu phải dùng, bind loopback hoặc socket cục bộ và truy cập qua kênh quản trị được kiểm soát.
- Không bind mọi interface chỉ để tiện kết nối từ IDE.
- Kiểm tra cả IPv4 và IPv6; một listener chỉ được kiểm tra qua IPv4 có thể vẫn lắng nghe trên IPv6.
- Xác minh địa chỉ bind thực tế sau khi process khởi động.
- Không cho container hoặc host proxy tự động mở rộng listener ra mạng ngoài.
- Với Unix socket/named pipe, giới hạn owner, group và ACL.

Loopback giảm khả năng truy cập trực tiếp từ mạng nhưng không tự bảo vệ khỏi user hoặc process độc hại trên cùng host. Nếu máy chủ đa người dùng hoặc nhiều workload dùng chung kernel, cần kiểm soát quyền cục bộ và khả năng truy cập socket.

## 5. Môi trường phát triển, staging và production

Debug port có mục đích hợp lệ trong phát triển và điều tra sự cố, nhưng chính sách cần khác nhau theo môi trường.

| Môi trường | Chính sách đề xuất |
|---|---|
| Local development | Có thể bật debug theo nhu cầu; chỉ bind loopback hoặc socket cục bộ |
| Shared development | Chỉ mở cho nhóm được cấp quyền; có authentication, network restriction và audit |
| CI/test runner | Chỉ bật khi test yêu cầu; listener tắt sau job và runner được cô lập |
| Staging | Mặc định tắt; ngoại lệ cần owner, thời hạn và đường truy cập kiểm soát |
| Production | Tắt mặc định; nếu cần điều tra, dùng quy trình break-glass/JIT có phê duyệt, giới hạn thời gian và giám sát |

Không nên để cờ debug được bật trong artifact production chỉ vì nó được dùng ở staging. Cấu hình cần được quản lý theo environment và kiểm tra trong pipeline phát hành.

### Debug tạm thời trong production

Có trường hợp cần attach debugger để xử lý sự cố nghiêm trọng. Quy trình nên:

1. Xác định incident/ticket và người chịu trách nhiệm.
2. Chọn đúng instance hoặc workload cần điều tra.
3. Cấp quyền JIT cho operator và giới hạn thời gian.
4. Mở đường truy cập qua bastion, tunnel hoặc công cụ quản trị được phê duyệt.
5. Hạn chế source/destination, port và danh tính.
6. Theo dõi phiên, ghi audit và tránh thu thập dữ liệu nhạy cảm không cần thiết.
7. Đóng listener/tunnel và thu hồi quyền sau khi hoàn tất.
8. Xác minh không còn cổng hoặc agent debug ngoài dự kiến.

Nếu không thể bật debugger mà vẫn giữ ranh giới an toàn, ưu tiên log, trace, profile hoặc dump đã được lọc theo chính sách dữ liệu.

## 6. Authentication và authorization cho debug access

Một số debug protocol được thiết kế cho môi trường tin cậy và không có cơ chế xác thực mạnh. Khi đó, không nên phơi endpoint trực tiếp ra mạng; hãy đặt nó sau một lớp truy cập được xác thực và giới hạn.

Các kiểm soát:

- Chỉ cho phép operator hoặc developer được phê duyệt.
- Dùng danh tính cá nhân, không dùng tài khoản dùng chung.
- Yêu cầu MFA hoặc step-up authentication cho môi trường nhạy cảm.
- Dùng JIT access và thời hạn ngắn.
- Giới hạn theo host, workload, namespace, project hoặc environment.
- Tách quyền xem log/metric khỏi quyền attach debugger.
- Không để debug access mặc nhiên đi kèm quyền quản trị cloud hoặc cluster.
- Ghi lại người mở phiên, mục tiêu, thời gian và hành động quản trị phù hợp.

Nếu debug protocol không hỗ trợ authentication, kiểm soát truy cập phải được thực thi ở lớp ngoài như bastion, authenticated proxy, VPN/ZTNA hoặc tunnel có quản lý. Lớp ngoài cần xác minh danh tính và giới hạn đích; chỉ đặt cổng trong subnet private chưa đủ.

## 7. SSH tunnel, port-forward và đường truy cập gián tiếp

Debug port có thể không xuất hiện trực tiếp trên firewall public nhưng vẫn có thể được truy cập qua một đường chuyển tiếp.

Các cơ chế phổ biến:

- SSH local port forwarding.
- SSH remote/reverse forwarding.
- Kubernetes port-forward.
- IDE remote development tunnel.
- VPN hoặc ZTNA application connector.
- Bastion/jump host.
- Service mesh proxy hoặc sidecar.
- Container port publishing và host networking.

### Rủi ro

- Tunnel có thể tạo đường tới listener chỉ bind trên localhost.
- Tài khoản bastion có thể chuyển tiếp tới nhiều host/port hơn nhu cầu.
- Port-forward tồn tại sau khi người dùng kết thúc tác vụ.
- Audit chỉ ghi phiên SSH nhưng không ghi target debug endpoint.
- Reverse tunnel có thể tạo kết nối outbound từ workload tới máy ngoài.
- Một operator có quyền port-forward tới mọi pod có thể truy cập debug endpoint trong nhiều namespace.

### Kiểm soát

- Quản lý tunnel qua account và tool được phê duyệt.
- Giới hạn destination host/port và namespace.
- Tắt forwarding không cần thiết trong SSH policy.
- Dùng session recording hoặc audit metadata theo chính sách.
- Đặt timeout và tự động đóng phiên.
- Giám sát port-forward, reverse tunnel và kết nối outbound bất thường.
- Thu hồi key/token và quyền khi phiên kết thúc.

## 8. Debug port trong container và Kubernetes

Container có thể lắng nghe debug port bên trong network namespace. Nếu port được publish lên host, gắn vào host network hoặc expose qua Service/Ingress, listener có thể tiếp cận từ phạm vi rộng hơn dự kiến.

### Container

- Không publish debug port trong image hoặc deployment production nếu không cần.
- Tránh hostNetwork cho workload debug khi không có lý do.
- Kiểm tra ports, hostPort, port mapping và network mode.
- Dùng user không đặc quyền và filesystem hạn chế.
- Không mount Docker/container runtime socket vào container debug.
- Không mount host filesystem hoặc secrets rộng chỉ để debugger hoạt động.
- Dùng image production không chứa công cụ debug không cần thiết nếu policy yêu cầu giảm bề mặt.

### Kubernetes

- Kiểm tra container args/env có bật inspector hoặc debug agent không.
- Kiểm tra containerPort, hostPort, Service, Ingress và NetworkPolicy.
- Giới hạn quyền pods/portforward trong RBAC.
- Xác minh namespace và workload mà operator có thể port-forward tới.
- Ghi audit cho exec, attach và port-forward.
- Hạn chế quyền tạo ephemeral container hoặc sửa command của pod.
- Kiểm tra sidecar debug có thể truy cập localhost hoặc shared process namespace không.
- Tắt debug container và ephemeral debugging access sau incident.

containerPort trong manifest không tự động làm port public; khả năng tiếp cận phụ thuộc Service, hostPort, network, node và policy. Ngược lại, listener có thể được truy cập qua port-forward dù không có Service công khai. Cần kiểm tra đường truy cập thực tế.

## 9. Debug port trong cloud và hạ tầng mạng

Trong cloud, một debug listener có thể bị mở rộng phạm vi bởi security group, firewall rule, load balancer, private endpoint, peering hoặc route.

Kiểm tra:

- Security group/firewall có cho phép nguồn rộng truy cập debug port không?
- Rule có dùng 0.0.0.0/0 hoặc IPv6 tương đương không?
- Có rule tạm cho IP operator nhưng không có expiry không?
- Listener có được expose qua public load balancer hoặc bastion không?
- VPC/VNet peering hoặc transit gateway có mở đường từ mạng khác không?
- Private endpoint có được truy cập bởi account/project ngoài dự kiến không?
- Cloud shell hoặc management agent có thể tunnel tới debug port không?
- Có flow log để xác minh nguồn kết nối không?

Ưu tiên mở đường truy cập theo danh tính và session quản trị, không mở cổng trực tiếp cho toàn subnet chỉ vì cần hỗ trợ. Với production, nên sử dụng control plane hoặc session manager được quản lý nếu nền tảng hỗ trợ.

## 10. Secrets và dữ liệu trong phiên debug

Debugger thường có khả năng quan sát trạng thái tiến trình. Memory hoặc environment có thể chứa:

- Access token, refresh token và session secret.
- Database connection string và credential.
- API key và cloud credential tạm thời.
- Dữ liệu cá nhân hoặc dữ liệu nghiệp vụ đang xử lý.
- Nội dung request/response.
- Encryption key hoặc dữ liệu trước/sau giải mã.
- Cấu hình nội bộ và đường dẫn filesystem.

Vì vậy, người có quyền debug có thể có khả năng quan sát dữ liệu vượt quá quyền đọc log thông thường. Cần xem debug access là quyền đặc biệt và quản lý theo least privilege.

Biện pháp:

- Không dùng debugger trong production nếu log/trace đủ để giải quyết.
- Giới hạn người được attach và thời gian phiên.
- Không lưu heap dump hoặc core dump vào vùng public/shared.
- Mã hóa dump khi lưu và giới hạn người được đọc.
- Che hoặc loại bỏ secret khỏi diagnostic output khi công cụ hỗ trợ.
- Đặt retention ngắn cho dump và artifact điều tra.
- Ghi audit khi dump được tạo, tải xuống, chia sẻ hoặc xóa.
- Thu hồi credential nếu có bằng chứng secret đã bị lộ qua dump hoặc phiên debug.

## 11. Debug port và quyền của tiến trình

Một debugger thường thao tác trong context của process được debug. Nếu process chạy bằng quyền quản trị hoặc workload identity rộng, khả năng debug có thể tạo tác động tương ứng.

Đánh giá:

- Process chạy bằng user/group nào?
- Có quyền ghi vào executable, config hoặc thư mục ứng dụng không?
- Có thể đọc file chứa secret hoặc dữ liệu của workload khác không?
- Có quyền gọi cloud API, metadata service hoặc Kubernetes API không?
- Có network egress tới database, control plane hoặc hệ thống quản trị không?
- Có capability, privilege hoặc host namespace đặc biệt không?

Giảm quyền runtime giúp giảm blast radius nếu debug endpoint bị lạm dụng. Dùng workload identity riêng, filesystem read-only khi phù hợp, network egress policy và secret scope hẹp. Không cấp quyền quản trị chỉ để debugger hoạt động thuận tiện.

## 12. Debug endpoint qua HTTP và WebSocket

Một số runtime inspector hoặc debug adapter dùng HTTP để thiết lập session rồi chuyển sang WebSocket. Khi đặt sau reverse proxy, API gateway hoặc ingress, cần xác minh cả lớp HTTP lẫn giao thức nâng cấp kết nối.

Các điểm cần rà soát:

- Path debug có bị route ra public hostname không?
- Proxy có chuyển tiếp WebSocket upgrade không?
- Có token hoặc authentication ở endpoint không?
- Origin/Host được xác minh theo policy không?
- Có thể truy cập endpoint qua alternate hostname hoặc path không?
- Access log có vô tình ghi token trong query string không?
- CORS có bị hiểu nhầm là cơ chế xác thực không?
- Rate limit và connection timeout có được áp dụng không?

Không nên cho endpoint inspector dùng chung host/origin với ứng dụng public nếu không có nhu cầu và ranh giới rõ. CORS không bảo vệ endpoint khỏi client không phải trình duyệt và không thay thế authentication.

## 13. Discovery và inventory debug port

Inventory cần kết hợp cấu hình, process state và network observation. Chỉ quét một dải cổng thường gặp sẽ bỏ sót listener dùng cổng tùy chỉnh hoặc socket cục bộ.

### Nguồn khám phá

- Runtime flags, environment variables và application configuration.
- Process command line và service definition.
- Container image, Docker/Compose/Kubernetes manifest.
- IDE agent, debug adapter và remote development configuration.
- Firewall, security group, load balancer và ingress policy.
- Host listening socket và process-to-port mapping.
- Cloud asset inventory và network flow log.
- SSH/bastion/session manager audit.
- CI job và staging deployment configuration.
- Runtime diagnostic socket và filesystem permissions.

### Những trường cần ghi

| Trường | Nội dung |
|---|---|
| Debug surface ID | Mã định danh |
| Application/workload | Tên service, process, pod hoặc host |
| Environment | Local, dev, test, staging, production |
| Runtime/tool | Node inspector, JDWP, debugpy, Xdebug, GDB server hoặc loại khác |
| Protocol/endpoint | TCP/UDP, HTTP/WebSocket, Unix socket hoặc named pipe |
| Bind address | Loopback, private interface, all interfaces hoặc local IPC |
| Port/path | Cổng hoặc đường dẫn socket |
| Access path | Direct, VPN, bastion, SSH tunnel, port-forward hoặc proxy |
| Authentication | Cơ chế xác thực và danh tính được phép |
| Capability | Read state, evaluate, pause, attach, dump hoặc action khác |
| Process identity | User, group, service account hoặc workload identity |
| Network policy | Firewall, security group, NetworkPolicy và route |
| Owner | Nhóm ứng dụng/vận hành chịu trách nhiệm |
| Lifetime | Thời gian bật, expiry và cách tắt |
| Evidence | Cấu hình, process mapping, flow log và lần xác minh |

### Đối chiếu cấu hình và runtime

- Cấu hình khai báo có thể nói debug tắt nhưng process thực tế được khởi động với cờ bật.
- Firewall có thể chặn port nhưng tunnel vẫn tạo đường truy cập.
- Container manifest có thể không khai báo Service nhưng hostPort hoặc host network vẫn expose listener.
- Runtime có thể mở socket cục bộ không xuất hiện trong network scan.
- Cổng phổ biến có thể được dùng bởi dịch vụ khác; cần map port tới process và giao thức.

Do đó, kết luận cần dựa trên process-to-listener mapping và đường truy cập thực tế, không chỉ dựa trên số cổng.

## 14. Controlled discovery và xác minh

Discovery debug port phải có phạm vi rõ vì một số thao tác attach, pause, dump hoặc đánh giá biểu thức có thể ảnh hưởng tiến trình.

Quy trình:

1. Xác nhận host, cluster, account, workload và environment thuộc phạm vi.
2. Ưu tiên đọc cấu hình runtime, manifest, process list và network policy.
3. Đối chiếu listener với process owner và runtime/tool.
4. Xác định bind address, route, firewall và đường tunnel.
5. Kiểm tra authentication và danh sách operator được phép.
6. Xác định capability của endpoint và dữ liệu process có thể quan sát.
7. Xác minh trạng thái từ máy kiểm thử được cấp quyền bằng phương pháp ít tác động.
8. Kiểm tra log và audit cho việc mở, sử dụng và đóng phiên.
9. Đóng listener/tunnel thử nghiệm và xác nhận không còn truy cập.
10. Ghi bằng chứng, giới hạn và owner.

Không gửi lệnh debug, không attach, không pause process và không tạo dump trên production chỉ để kiểm kê nếu chưa được phê duyệt cụ thể. Có thể xác minh bằng cấu hình, socket ownership, policy và một workload thử nghiệm.

### Kiểm tra an toàn trong staging

- Khi debug disabled, listener không xuất hiện.
- Khi bật debug cho phép, listener chỉ bind địa chỉ đã định.
- Nguồn không được phép không thể thiết lập kết nối.
- Chỉ danh tính operator được cấp mới có thể mở tunnel/port-forward.
- Hết TTL, listener hoặc tunnel được đóng và quyền bị thu hồi.
- Container/worker không expose debug port ra host/network ngoài policy.
- Log ghi lại operator, target và thời gian mà không lưu secret.
- Runtime identity của process vẫn có quyền tối thiểu.

## 15. Giám sát và phát hiện debug port bất thường

Debug port có thể chỉ mở trong thời gian ngắn, vì vậy cần kết hợp cấu hình mong muốn với telemetry runtime.

### Tín hiệu cần theo dõi

- Process khởi động với debug flag hoặc diagnostic agent mới.
- Listener mới xuất hiện trên cổng hoặc socket không nằm trong inventory.
- Listener chuyển từ loopback sang private/all-interface bind.
- Firewall/security group/NetworkPolicy mở thêm rule cho debug port.
- Container hoặc pod mới publish port debug.
- Có phiên port-forward, SSH tunnel hoặc remote IDE agent ngoài lịch.
- Kết nối từ subnet, account hoặc identity không thường dùng.
- Debugger attach, runtime pause hoặc diagnostic dump được tạo.
- File dump hoặc core file xuất hiện ở vị trí không được phép.
- Debug port vẫn tồn tại sau khi incident/change kết thúc.

### Log và audit

Ghi nhận:

- Host/workload và process ID.
- Runtime/tool và debug endpoint.
- Bind address, port/socket path.
- Người mở hoặc identity khởi tạo tunnel.
- Target, namespace, project và environment.
- Thời điểm mở, sử dụng và đóng.
- Ticket/change/incident ID.
- Kết quả xác minh và lý do ngoại lệ.

Không ghi nội dung biến, token, cookie hoặc dữ liệu memory nhạy cảm vào log giám sát. Với dump, ghi metadata và vị trí lưu có kiểm soát thay vì thu thập nội dung vào hệ thống log chung.

## 16. Xử lý khi phát hiện debug port bị mở ngoài dự kiến

Khi phát hiện listener không nằm trong inventory hoặc có thể truy cập từ vùng không phù hợp:

1. Xác định process, host/workload, owner và môi trường.
2. Thu thập cấu hình, listener state và log kết nối theo quy trình điều tra.
3. Đánh giá khả năng truy cập, authentication và capability của endpoint.
4. Nếu không có nhu cầu hợp lệ, đóng listener hoặc chặn đường truy cập theo quy trình vận hành.
5. Nếu đang phục vụ điều tra, chuyển sang kênh truy cập có xác thực, scope và thời hạn rõ.
6. Kiểm tra xem endpoint có bị sử dụng hay không và liệu memory/dump/secret có thể đã bị truy cập.
7. Thu hồi hoặc rotate credential nếu có khả năng bị lộ.
8. Kiểm tra các tunnel, port-forward, security group và policy liên quan.
9. Cập nhật inventory, incident record và biện pháp ngăn tái diễn.

Không xóa log hoặc dump có thể là bằng chứng điều tra trước khi quy trình incident response quyết định cách xử lý. Khi cần cô lập khẩn cấp, phối hợp với owner để giảm tác động lên dịch vụ và bảo toàn bằng chứng phù hợp.

## 17. Lỗi cấu hình thường gặp và biện pháp

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| Debug listener bind all interfaces | Có thể bị truy cập từ mạng ngoài dự kiến | Tắt hoặc bind loopback/private interface được kiểm soát |
| Debug port không có authentication | Người kết nối có thể điều khiển runtime | Không expose trực tiếp; dùng authenticated access layer |
| Production image bật debug flag | Mở giao diện đặc quyền trong môi trường thật | Environment-specific config và release validation |
| Container publish debug port | Listener trong container có thể truy cập từ host/network | Bỏ port mapping, giới hạn network policy |
| Kubernetes RBAC cho phép port-forward quá rộng | Operator có thể tiếp cận debug endpoint của nhiều pod | Thu hẹp quyền theo namespace/workload và audit |
| SSH tunnel không có expiry | Đường truy cập tồn tại lâu hơn nhu cầu | TTL, session management và auto-close |
| Process chạy bằng quyền quản trị | Debug access có blast radius lớn | Least privilege và workload identity riêng |
| Heap/core dump lưu ở public/shared storage | Lộ token, dữ liệu và secret trong memory | Private encrypted storage, access control và retention |
| Debug agent còn sót sau incident | Điểm truy cập lâu dài, không có owner | Cleanup checklist và xác minh listener |
| Chỉ kiểm tra cổng mặc định | Bỏ sót cổng tùy chỉnh hoặc socket | Process-to-endpoint inventory và config discovery |
| Firewall đóng nhưng có port-forward | Đường truy cập gián tiếp vẫn tồn tại | Kiểm soát RBAC, bastion và tunnel |
| Debug access không có audit | Khó xác định ai đã truy cập process | Session audit và change/incident linkage |

## 18. Ưu tiên rủi ro

Đánh giá dựa trên mức độ tiếp cận, khả năng của debugger, quyền process, dữ liệu trong memory và môi trường.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Debug protocol có khả năng điều khiển process được mở trên public interface | Có thể dẫn tới điều khiển ứng dụng và truy cập dữ liệu theo quyền process | Rất cao |
| Production debug port không authentication nhưng chỉ qua mạng quản trị rộng | Người có foothold trong vùng đó có thể attach hoặc quan sát process | Cao |
| Kubernetes port-forward được cấp cho nhóm quá rộng | Có thể tiếp cận debug endpoint của nhiều workload | Cao |
| Staging debug port có dữ liệu production và không có access control | Lộ dữ liệu thật hoặc credential | Cao |
| Loopback listener trên máy dev riêng, không có tunnel và dữ liệu thử | Phạm vi tiếp cận hẹp hơn | Thấp hơn, vẫn cần quản lý |
| Debug listener được mở theo JIT, scope hẹp, audit và tự đóng | Rủi ro được giới hạn theo quy trình | Theo dõi |

Không xếp hạng chỉ dựa trên port number. Cần biết listener thuộc process nào, protocol có capability gì, ai có thể kết nối và process có quyền gì.

## 19. Quản lý vòng đời debug access

Debug access nên được xem là ngoại lệ có thời hạn, không phải cấu hình vận hành mặc định.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi lý do, incident/ticket, target và thời gian cần |
| Phê duyệt | Owner xác nhận môi trường, người truy cập và capability |
| Cấp quyền | JIT identity, tunnel/bastion và scope host/port |
| Mở debug | Bật listener trong thời gian ngắn, bind đúng interface |
| Giám sát | Theo dõi session, target, audit và dữ liệu được thu thập |
| Đóng | Tắt listener, tunnel và debug agent |
| Thu hồi | Thu hồi token/key/temporary role và xóa ngoại lệ firewall |
| Xác minh | Kiểm tra process, socket, port mapping và policy trở về trạng thái mong muốn |

Với môi trường production, cần tách người yêu cầu và người phê duyệt khi mức tác động cao. Ngoại lệ phải có thời hạn tự hết hiệu lực hoặc cơ chế nhắc/thu hồi rõ ràng.

## 20. Ví dụ áp dụng: Node.js inspector trong Kubernetes

Một nhóm phát triển cần debug một service Node.js trong staging. Container được khởi động với inspector trên cổng thường dùng 9229. Ban đầu, manifest tạo Service để tiện kết nối từ máy phát triển, nhưng Service có thể truy cập từ nhiều pod trong cluster.

Nhóm lập bản đồ:

| Thành phần | Hiện trạng | Kiểm soát |
|---|---|---|
| Node.js process | Inspector được bật bằng runtime argument | Chỉ bật trong deployment debug tạm thời |
| Pod network | Listener có thể nhận kết nối từ interface của pod | Bind loopback nếu mô hình tool cho phép |
| Service | Expose cổng debug trong namespace | Bỏ Service thường trực; dùng port-forward có kiểm soát |
| Kubernetes RBAC | Nhóm developer có quyền port-forward rộng | Role giới hạn namespace và workload staging |
| Access path | Máy developer qua cluster credentials | MFA, JIT và session audit theo nền tảng |
| Runtime identity | Service account có quyền đọc secrets rộng | Tách workload identity và thu hẹp scope |
| Lifecycle | Deployment debug có thể bị quên | TTL, cleanup job và kiểm tra sau phiên |

Nhóm tạo một deployment debug riêng từ cùng artifact, dùng dữ liệu staging giả lập và bật inspector trong thời gian giới hạn. Operator được cấp quyền port-forward cho đúng pod, phiên có ticket và thời hạn. Sau khi điều tra, deployment debug bị xóa, quyền JIT được thu hồi và nhóm xác minh không còn listener hoặc Service debug.

Họ cũng kiểm tra rằng service account của ứng dụng không thể đọc secret ngoài phạm vi và log audit ghi nhận người mở phiên, pod mục tiêu cùng thời gian. Bài học được cập nhật vào inventory để các lần debug sau dùng cùng quy trình.

Ví dụ cho thấy port-forward có thể hữu ích mà không cần công khai debug service trong cluster. Tuy nhiên, quyền port-forward và identity của pod vẫn là các phần của ranh giới bảo mật cần được quản lý.

## 21. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số debug listener theo environment, runtime và service.
- Tỷ lệ listener bind loopback hoặc socket cục bộ theo policy.
- Số debug port được phát hiện nhưng chưa có owner.
- Số listener production đang hoạt động và thời gian tồn tại.
- Số phiên debug/JIT access theo user, target và incident.
- Số port-forward hoặc tunnel ngoài lịch.
- Thời gian từ khi mở tới khi đóng listener.
- Số ngoại lệ firewall/security group/NetworkPolicy quá hạn.
- Số debug access không có ticket hoặc audit.
- Số lần phát hiện debug flag trong production artifact.

Định nghĩa rõ nguồn dữ liệu và phạm vi. Chỉ số “không có debug port” chỉ đáng tin khi inventory bao gồm TCP listener, socket cục bộ, container mapping, tunnel và runtime diagnostic endpoint.

## 22. Danh sách tự kiểm tra

Trước khi coi debug port đã được quản lý, hãy kiểm tra:

1. Đã xác định runtime, debugger, agent và endpoint diagnostics đang được dùng chưa?
2. Đã map listener tới đúng process, host, container hoặc pod chưa?
3. Bind address có giới hạn ở loopback/socket cục bộ khi phù hợp không?
4. IPv4, IPv6, private interface và đường truy cập gián tiếp đã được xem xét chưa?
5. Debug access có authentication, authorization và danh tính cá nhân không?
6. Có MFA/JIT, scope target và thời hạn cho môi trường nhạy cảm không?
7. SSH tunnel, reverse tunnel, bastion và Kubernetes port-forward có được quản lý không?
8. Container, Service, Ingress, hostPort và NetworkPolicy có expose debug port ngoài dự kiến không?
9. Cloud security group/firewall có rule rộng hoặc ngoại lệ quá hạn không?
10. Process identity có quyền tối thiểu và không mount secrets/host resource rộng không?
11. Heap/core dump có storage riêng, encryption, access control và retention không?
12. Debug flag có bị tắt trong production artifact mặc định không?
13. Phiên debug có audit, ticket và cleanup sau khi hoàn tất không?
14. Có cảnh báo listener, tunnel hoặc debug agent mới xuất hiện không?
15. Có bằng chứng xác minh listener đã đóng và quyền đã thu hồi không?

Nếu chưa thể trả lời, hãy ghi rõ process, endpoint, bind address, access path, identity, capability và owner cần xác minh. Một debug-port inventory hữu ích phải cho biết ai có thể kết nối tới debugger nào, qua đường nào, có thể làm gì trong process và cách hệ thống giới hạn cũng như thu hồi quyền đó sau khi nhu cầu chẩn đoán kết thúc.
