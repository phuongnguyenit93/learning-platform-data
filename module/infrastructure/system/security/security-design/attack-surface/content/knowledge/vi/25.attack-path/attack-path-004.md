# Lateral movement path: nhận diện và giảm đường di chuyển ngang trong hệ thống

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích lateral movement và phân biệt nó với truy cập ban đầu, leo thang đặc quyền và di chuyển dữ liệu.
- Mô hình hóa các đường di chuyển giữa máy chủ, tài khoản, dịch vụ, tenant, mạng và môi trường cloud.
- Nhận diện quan hệ tin cậy, thông tin xác thực dùng chung và quyền truy cập từ xa có thể tạo thành điểm nối trong đường tấn công.
- Phân tích đường đi từ một tài sản bị xâm nhập tới tài sản quan trọng hơn bằng bằng chứng về danh tính, quyền và kết nối.
- Ưu tiên biện pháp phân đoạn, quản lý danh tính, giảm quyền, bảo vệ thông tin xác thực và giám sát để cắt đứt đường di chuyển ngang.
- Kiểm chứng hiệu quả kiểm soát bằng mô phỏng có phạm vi và dữ liệu đo lường.

## 2. Lateral movement là gì?

**Lateral movement (di chuyển ngang)** là hoạt động mà một tác nhân đã có chỗ đứng trong một môi trường sử dụng quyền, danh tính, kết nối hoặc quan hệ tin cậy hiện có để tiếp cận thêm hệ thống, tài khoản, dịch vụ hay vùng mạng khác. Mục tiêu có thể là tìm dữ liệu, chiếm quyền điều khiển rộng hơn, tiếp cận hệ thống trọng yếu hoặc tạo điều kiện duy trì quyền truy cập.

Di chuyển ngang thường diễn ra sau khi kẻ tấn công có được quyền truy cập ban đầu, nhưng không nhất thiết phải theo một chuỗi tuyến tính. Một tài khoản bị lộ có thể mở nhiều nhánh tới các hệ thống khác nhau. Một máy chủ ứng dụng bị xâm nhập có thể là điểm xuất phát để tiếp cận cơ sở dữ liệu, hệ thống quản trị, kho bí mật hoặc nền tảng triển khai.

Trong thiết kế an toàn, cần nhìn lateral movement như một **đường đi qua các quan hệ tin cậy**. Đường này có thể đi qua mạng, danh tính, quyền truy cập, giao thức quản trị, API, cơ chế liên kết cloud hoặc công cụ vận hành. Một đường đi chỉ tồn tại khi các điều kiện cần thiết cùng hội tụ, ví dụ:

- Tài khoản hoặc workload có thể xác thực tới hệ thống đích.
- Danh tính đó có quyền thực hiện một hành động có ích tại đích.
- Có đường kết nối mạng hoặc API cho phép yêu cầu tới đích.
- Hệ thống đích tin cậy danh tính, thiết bị, chứng thư hoặc token được trình ra.
- Không có kiểm soát bổ sung ngăn hành động hoặc phát hiện đủ sớm.

Vì vậy, chỉ nhìn firewall hoặc danh sách tài khoản riêng lẻ sẽ không cho thấy đầy đủ đường di chuyển.

### 2.1. Phân biệt các giai đoạn liên quan

| Khái niệm | Ý nghĩa | Câu hỏi bảo mật |
|---|---|---|
| Initial access | Có được quyền truy cập đầu tiên vào môi trường | Điểm vào nào bị khai thác hoặc sử dụng sai? |
| Lateral movement | Dùng vị trí hoặc quyền hiện có để tiếp cận tài sản khác | Từ tài sản này có thể đi tới tài sản nào? |
| Privilege escalation | Có được quyền cao hơn trong cùng hệ thống hoặc phạm vi | Danh tính có thể tăng quyền bằng cách nào? |
| Persistence | Duy trì khả năng truy cập qua thời gian hoặc sau khi khởi động lại | Quyền truy cập nào có thể tồn tại dai dẳng? |
| Collection và exfiltration | Thu thập và đưa dữ liệu tới nơi khác | Dữ liệu nào có thể bị đọc, gom hoặc gửi đi? |

Các hoạt động có thể đan xen. Ví dụ, một tài khoản dịch vụ có quyền quản trị trên nhiều máy chủ có thể cho phép di chuyển ngang và đồng thời tạo ra khả năng leo thang đặc quyền. Phân biệt các khái niệm giúp đội bảo mật xác định đúng biện pháp cần áp dụng ở từng điểm.

### 2.2. Đường di chuyển ngang và attack path

Một **lateral movement path** là chuỗi các bước hoặc quan hệ cho phép đi từ một điểm xuất phát tới một tài sản đích thông qua các quyền và kết nối sẵn có. Một mô hình đơn giản có thể biểu diễn:

**Tài sản bị xâm nhập → Danh tính có thể sử dụng → Hệ thống trung gian → Tài sản quan trọng**

Mỗi mũi tên phải có bằng chứng cụ thể. Ví dụ, một máy chủ ứng dụng có thể sử dụng danh tính dịch vụ để đọc secret trong kho bí mật; secret đó cho phép gọi API quản trị của nền tảng triển khai; nền tảng triển khai có quyền cập nhật workload trong môi trường production. Chuỗi này cho thấy một máy chủ có vẻ ít quan trọng vẫn có thể trở thành đường dẫn tới môi trường quan trọng.

Một cạnh trong đồ thị có thể đại diện cho:

- Kết nối mạng được phép giữa hai vùng.
- Quyền đăng nhập hoặc quản trị từ một danh tính tới máy chủ.
- Quyền gọi API, đọc secret hoặc giả lập vai trò.
- Quan hệ tin cậy giữa domain, tenant, account hoặc tổ chức.
- Khả năng triển khai phần mềm hoặc thay đổi cấu hình từ một hệ thống trung gian.

## 3. Vì sao di chuyển ngang làm tăng tác động của sự cố?

Một hệ thống có thể đã bảo vệ tốt điểm vào nhưng vẫn có rủi ro lớn nếu một tài khoản hoặc máy chủ bị chiếm quyền có thể tiếp cận quá nhiều tài sản. Khi đó, một sự cố cục bộ có thể lan sang nhiều miền khác.

Các nguyên nhân phổ biến gồm:

1. **Tài khoản dùng chung:** một tài khoản quản trị hoặc tài khoản dịch vụ được sử dụng trên nhiều máy chủ, làm tăng số đích có thể bị tiếp cận khi thông tin xác thực bị lộ.
2. **Quyền quá rộng:** service account, workload identity hoặc nhóm quản trị có quyền vượt quá nhiệm vụ thực tế.
3. **Mạng phẳng:** nhiều hệ thống có thể kết nối trực tiếp với nhau dù không có nhu cầu nghiệp vụ.
4. **Thông tin xác thực tồn tại trên máy chủ:** mật khẩu, khóa SSH, token hoặc secret được lưu trong tệp cấu hình, biến môi trường, cache hay bộ nhớ tiến trình.
5. **Quan hệ tin cậy không được rà soát:** domain trust, federation, role assumption, peering hoặc kết nối đối tác được duy trì lâu sau khi mục đích ban đầu kết thúc.
6. **Công cụ quản trị có phạm vi lớn:** hệ thống remote management, CI/CD, hypervisor, backup hoặc quản trị endpoint có thể điều khiển nhiều tài sản.
7. **Thiếu quan sát xuyên miền:** log danh tính, mạng, endpoint và cloud nằm ở các nơi riêng biệt nên khó nối các sự kiện thành một đường tấn công.

Tác động không chỉ là số lượng máy bị ảnh hưởng. Di chuyển ngang có thể giúp truy cập hệ thống định danh, kho khóa, máy chủ sao lưu, hệ thống build hoặc control plane. Những tài sản này thường có quyền tác động tới nhiều thành phần khác.

## 4. Các quan hệ thường tạo ra đường di chuyển ngang

### 4.1. Danh tính và thông tin xác thực

Danh tính là một trong những cầu nối quan trọng nhất giữa các tài sản. Cần kiểm kê:

- Tài khoản người dùng có quyền đăng nhập từ xa vào máy chủ hoặc thiết bị khác.
- Tài khoản quản trị cục bộ, tài khoản domain và nhóm đặc quyền.
- Service account chạy ứng dụng, tác vụ nền hoặc dịch vụ tích hợp.
- Workload identity, managed identity, service principal và role có thể được giả lập.
- Khóa SSH, chứng thư máy, token API, refresh token và credential trong secret manager.
- Tài khoản khẩn cấp, tài khoản hỗ trợ nhà cung cấp và danh tính dùng trong CI/CD.

Đối với mỗi danh tính, xác định chủ sở hữu, mục đích, phạm vi tài sản, quyền thực tế, cách cấp phát, thời hạn, cách xoay vòng và cách thu hồi. Tài khoản không còn người chịu trách nhiệm hoặc không có lịch sử sử dụng rõ ràng cần được ưu tiên rà soát.

Một điểm dễ bị bỏ qua là **quyền chuyển tiếp**. Một danh tính có thể không trực tiếp quản trị máy chủ đích nhưng có quyền đọc secret, gọi dịch vụ quản lý hoặc giả lập một vai trò khác. Khi lập attack path, cần theo tiếp các quyền gián tiếp này.

### 4.2. Giao thức và dịch vụ quản trị từ xa

Các giao thức quản trị hợp lệ có thể trở thành đường di chuyển nếu phạm vi sử dụng quá rộng hoặc danh tính không được giới hạn:

| Công nghệ hoặc dịch vụ | Quan hệ cần kiểm tra |
|---|---|
| RDP | Ai được đăng nhập từ xa, từ vùng mạng nào và tới máy chủ nào? |
| SSH | Khóa nào được tin cậy, tài khoản nào có thể đăng nhập và quyền sau đăng nhập là gì? |
| SMB | Máy nào có thể truy cập share, quản trị từ xa hoặc dữ liệu cấu hình? |
| WinRM / PowerShell Remoting | Danh tính nào được phép thực hiện thao tác từ xa và trên nhóm máy nào? |
| WMI / công cụ quản trị endpoint | Ai có quyền truy vấn hoặc thực hiện hành động quản trị từ xa? |
| VPN và remote access gateway | Người dùng hoặc thiết bị sau khi kết nối có thể tới những vùng nào? |
| Kubernetes API | Service account hoặc người dùng có quyền trên namespace, cluster hay workload nào? |
| Cloud management API | Principal nào có thể đọc secret, thay đổi role, triển khai hoặc điều khiển tài nguyên? |

Không nên kết luận rằng một cổng đang mở đồng nghĩa với một đường tấn công khả thi. Cần xác minh thêm danh tính được chấp nhận, quyền thực tế, điều kiện thiết bị, chính sách truy cập và khả năng quan sát.

### 4.3. Mạng, phân đoạn và kết nối liên vùng

Đường di chuyển có thể hình thành qua:

- Mạng nội bộ phẳng hoặc subnet có quyền kết nối rộng.
- Kết nối giữa production, staging, development và môi trường thử nghiệm.
- VPN site-to-site, network peering, transit gateway hoặc kết nối đối tác.
- Bastion host, jump server, proxy quản trị và hệ thống hỗ trợ.
- Kết nối từ workload tới database, message broker, kho lưu trữ hoặc control plane.
- Đường quản trị từ thiết bị người dùng tới máy chủ và nền tảng cloud.

Bản đồ mạng nên thể hiện nguồn, đích, giao thức, cổng, hướng kết nối, chủ sở hữu và lý do nghiệp vụ. Quy tắc cho phép quá rộng như toàn bộ subnet được truy cập mọi dịch vụ thường tạo ra nhiều cạnh không cần thiết trong attack graph.

### 4.4. Quan hệ tin cậy giữa nền tảng và tổ chức

Trong môi trường hiện đại, đường di chuyển có thể vượt khỏi ranh giới một mạng hoặc một trung tâm dữ liệu:

- Domain trust và federation giữa các miền định danh.
- Cross-account hoặc cross-project role assumption trong cloud.
- Quyền chia sẻ tài nguyên giữa tenant.
- Quyền quản trị từ nền tảng SaaS hoặc công cụ hỗ trợ.
- Kết nối giữa hệ thống CI/CD, registry, artifact store và production.
- Quyền của nhà cung cấp hoặc đội vận hành bên ngoài.
- Quyền truy cập vào backup, hệ thống khôi phục và nền tảng quản lý endpoint.

Mỗi quan hệ cần có chủ sở hữu ở cả hai phía, mục đích, dữ liệu hoặc hành động được phép, điều kiện xác thực, thời hạn và cơ chế thu hồi. Nếu một quan hệ tin cậy không có chủ sở hữu hoặc không còn nhu cầu, cần đánh giá việc loại bỏ.

## 5. Xây dựng bản đồ lateral movement path

Mục tiêu của bản đồ là trả lời: nếu một điểm xuất phát bị kiểm soát, các tài sản nào có thể bị tiếp cận tiếp theo và điều kiện nào khiến đường đi khả thi?

### 5.1. Chọn phạm vi và điểm xuất phát

Chọn một phạm vi có ranh giới rõ, chẳng hạn:

- Một ứng dụng web và các dịch vụ phụ thuộc.
- Một nhóm máy chủ trong một vùng mạng.
- Một tenant cloud hoặc một nhóm account.
- Một cụm Kubernetes và các dịch vụ có quyền truy cập vào cụm.
- Một hệ thống danh tính cùng các nền tảng phụ thuộc.

Điểm xuất phát có thể là endpoint người dùng, máy trạm, máy chủ ứng dụng, tài khoản dịch vụ hoặc workload cloud. Ghi rõ giả định về mức quyền ban đầu. Không gộp mọi tình huống thành giả định rằng kẻ tấn công đã có quyền quản trị toàn bộ môi trường.

### 5.2. Lập danh mục nút và cạnh

Trong đồ thị:

- **Nút (node)** là tài sản, danh tính, nhóm quyền, dịch vụ, tenant hoặc vùng mạng.
- **Cạnh (edge)** là quan hệ kết nối, xác thực, ủy quyền, tin cậy hoặc triển khai.
- **Thuộc tính cạnh** mô tả giao thức, quyền, điều kiện, nguồn bằng chứng và mức độ chắc chắn.
- **Tài sản đích** là hệ thống hoặc dữ liệu cần bảo vệ, ví dụ identity provider, database chứa dữ liệu nhạy cảm, hệ thống backup hoặc control plane.

Mỗi cạnh cần trả lời được bốn câu hỏi:

1. Danh tính hoặc thành phần nào khởi tạo hành động?
2. Hành động hoặc quyền nào được chấp nhận ở đích?
3. Điều kiện nào cho phép hành động xảy ra, như mạng, MFA, thiết bị hoặc chính sách?
4. Bằng chứng nào chứng minh quan hệ này đang tồn tại?

### 5.3. Ví dụ đồ thị đơn giản

Một máy chủ ứng dụng bị xâm nhập có thể sử dụng danh tính workload để đọc một secret. Secret cho phép gọi một API triển khai. API triển khai có quyền cập nhật một workload trong môi trường quan trọng.

```mermaid
flowchart LR
    A[Application server] -->|Workload identity| S[Secret manager]
    S -->|Deployment credential| C[CI/CD control plane]
    C -->|Deploy permission| P[Production workload]
    P -->|Data access role| D[(Sensitive database)]
    A -.->|Network path| N[Egress / internal gateway]
    N -.-> S
    subgraph Lower[Workload zone]
      A
    end
    subgraph Control[Management zone]
      S
      C
    end
    subgraph Critical[Critical production zone]
      P
      D
    end
```

Sơ đồ này là ví dụ minh họa các quan hệ cần xác minh, không khẳng định mọi hệ thống đều có cùng đường đi. Khi điều tra thực tế, phải kiểm tra quyền của từng principal, phạm vi secret, chính sách API, khả năng triển khai và quyền truy cập dữ liệu ở bước cuối.

### 5.4. Mẫu ghi nhận một đường đi

| Trường | Ví dụ nội dung |
|---|---|
| Path ID | PATH-APP-TO-PROD-01 |
| Điểm xuất phát | Máy chủ ứng dụng trong vùng workload |
| Danh tính trung gian | Workload identity của ứng dụng |
| Quan hệ thứ nhất | Đọc một secret cụ thể trong secret manager |
| Quan hệ thứ hai | Secret được dùng bởi principal của pipeline |
| Đích quan trọng | Workload production và database |
| Điều kiện cần | Mạng được phép, quyền đọc secret, quyền triển khai và quyền dữ liệu |
| Bằng chứng | IAM policy, secret ACL, audit log, deployment permission và network flow |
| Kiểm soát hiện có | Workload identity, MFA cho thao tác quản trị, egress policy |
| Khoảng trống | Credential có thể được dùng ngoài pipeline; quyền triển khai quá rộng |
| Hành động ưu tiên | Giới hạn secret, tách danh tính, giới hạn phạm vi triển khai và giám sát sử dụng |

Đánh dấu mỗi quan hệ là **đã xác minh**, **suy luận cần kiểm tra** hoặc **không còn hiệu lực**. Phân biệt bằng chứng thực tế với giả thuyết giúp tránh tạo ra đồ thị có vẻ chính xác nhưng chứa cạnh không tồn tại.

### 5.5. Xác định đường đi quan trọng

Không phải mọi đường đi đều có cùng mức rủi ro. Ưu tiên các đường:

- Bắt đầu từ tài sản có khả năng bị xâm nhập cao hoặc có mức bảo vệ thấp.
- Đi qua danh tính có quyền rộng hoặc thông tin xác thực dùng chung.
- Có ít bước để tới tài sản quan trọng.
- Đi qua hệ thống quản trị, identity provider, CI/CD, backup hoặc kho bí mật.
- Vượt qua ranh giới production, tenant hoặc tổ chức.
- Không có MFA, xác minh thiết bị, phê duyệt hoặc giám sát phù hợp.
- Có thể dẫn tới nhiều tài sản khác từ một điểm trung gian.

Có thể xếp hạng bằng mức tác động của đích, khả năng khai thác của điểm xuất phát, số lượng điều kiện cần vượt qua, mức độ tin cậy của bằng chứng và hiệu quả của kiểm soát hiện có. Số bước ngắn là một tín hiệu hữu ích, nhưng không nên là tiêu chí duy nhất.

## 6. Giảm khả năng di chuyển ngang

Kiểm soát hiệu quả cần làm giảm số quan hệ không cần thiết và giới hạn hậu quả nếu một danh tính hoặc workload bị chiếm quyền.

### 6.1. Phân đoạn mạng theo nhu cầu

- Chia vùng theo chức năng và mức độ nhạy cảm: người dùng, ứng dụng, dữ liệu, quản trị, backup và môi trường phát triển.
- Áp dụng chính sách mặc định từ chối kết nối không cần thiết, sau đó chỉ mở luồng có mục đích và chủ sở hữu.
- Giới hạn đường quản trị qua bastion hoặc access gateway được giám sát.
- Tách luồng quản trị khỏi lưu lượng ứng dụng và người dùng.
- Kiểm soát kết nối giữa production và non-production; không để môi trường thử nghiệm có đường quản trị mặc định tới production.
- Giới hạn truy cập tới metadata service, control plane và giao diện quản trị.
- Rà soát IPv4, IPv6, VPN, peering, route table, security group, firewall và network policy.

Phân đoạn phải dựa trên danh tính và mục đích khi có thể. Chỉ chia subnet nhưng vẫn cho phép toàn bộ máy trong các subnet kết nối qua lại sẽ không làm giảm đáng kể đường di chuyển.

### 6.2. Giảm quyền và tách biệt danh tính

- Dùng tài khoản riêng cho quản trị, vận hành thường ngày và tác vụ ứng dụng.
- Tạo service account hoặc workload identity riêng cho từng ứng dụng hoặc chức năng.
- Tránh dùng một credential trên nhiều máy chủ hoặc nhiều môi trường.
- Cấp quyền theo đúng tài nguyên và hành động cần thiết; giới hạn thời gian khi phù hợp.
- Dùng quyền đặc quyền theo yêu cầu (just-in-time) và phê duyệt cho thao tác nhạy cảm.
- Bảo vệ tài khoản quản trị bằng MFA chống phishing, thiết bị được quản lý và chính sách truy cập có điều kiện.
- Rà soát quyền kế thừa, nhóm lồng nhau, quyền giả lập vai trò và quyền cross-account.
- Tắt hoặc thu hồi tài khoản không sử dụng; có chủ sở hữu và quy trình rà soát định kỳ.

Không nên chỉ kiểm tra role được gán trực tiếp. Hãy tính cả quyền kế thừa từ nhóm, policy, role assumption, token scope, quyền trên secret và khả năng sửa cấu hình của dịch vụ trung gian.

### 6.3. Bảo vệ thông tin xác thực

- Không lưu mật khẩu, private key, token dài hạn hoặc secret trong source code, image, log và tệp cấu hình không được bảo vệ.
- Sử dụng secret manager hoặc cơ chế cấp credential động khi nền tảng hỗ trợ.
- Giới hạn phạm vi và thời hạn của token; ưu tiên credential ngắn hạn và audience cụ thể.
- Xoay vòng khóa, chứng thư và secret theo chính sách; thu hồi ngay khi có dấu hiệu lộ.
- Bảo vệ bộ nhớ, cache, file system và pipeline khỏi việc lưu lại credential ngoài nhu cầu.
- Tách quyền đọc secret khỏi quyền triển khai và quyền quản trị hạ tầng.
- Theo dõi việc đọc secret bất thường, truy cập từ workload lạ hoặc sử dụng ngoài mục đích đã đăng ký.

Credential bị lộ không tự động đồng nghĩa với việc mọi hệ thống đều bị truy cập. Phạm vi tác động phụ thuộc vào audience, scope, thời hạn, điều kiện mạng, danh tính được chấp nhận và quyền ở phía đích. Đây là lý do phải ghi nhận đầy đủ thuộc tính của từng đường đi.

### 6.4. Bảo vệ hệ thống quản trị và nền tảng trung gian

Các hệ thống như identity provider, jump server, CI/CD, registry, backup, hypervisor, endpoint management và secret manager có thể điều khiển nhiều tài sản. Cần:

- Đặt chúng trong vùng quản trị riêng và giới hạn nguồn truy cập.
- Dùng danh tính quản trị riêng, MFA và phê duyệt cho thao tác thay đổi phạm vi lớn.
- Tách vai trò người viết pipeline, người phê duyệt và danh tính triển khai production.
- Ký và xác minh artifact; kiểm soát nguồn pipeline, runner và quyền ghi registry.
- Giới hạn quyền quản lý endpoint và backup theo nhóm tài sản.
- Ghi audit cho thay đổi role, policy, trust, pipeline, khóa và cấu hình mạng.
- Kiểm tra khả năng khôi phục độc lập nếu tài khoản quản trị chính bị xâm nhập.

Một nền tảng quản trị có quyền rộng cần được bảo vệ tương xứng với số tài sản mà nó có thể tác động. Nếu một công cụ có thể triển khai hoặc chạy lệnh trên hàng trăm máy, nó là một nút có độ ảnh hưởng cao trong attack graph.

### 6.5. Giới hạn truy cập từ xa

- Yêu cầu MFA và xác minh thiết bị cho truy cập quản trị.
- Dùng VPN hoặc zero-trust access gateway với chính sách theo danh tính, thiết bị và ngữ cảnh.
- Chỉ cho phép nhóm người dùng cụ thể truy cập đúng máy chủ và dịch vụ cần thiết.
- Giới hạn phiên quản trị, ghi nhận người thực hiện, thời gian, đích và hành động.
- Không để giao diện quản trị nhạy cảm phơi bày rộng trên mạng người dùng hoặc Internet.
- Thu hồi phiên và credential khi tài khoản, thiết bị hoặc nhân sự thay đổi trạng thái.

## 7. Phát hiện và điều tra lateral movement

Một hành động quản trị từ xa riêng lẻ có thể hoàn toàn hợp lệ. Phát hiện tốt cần kết hợp danh tính, thiết bị nguồn, tài sản đích, thời gian, hành động và bối cảnh thay đổi.

### 7.1. Nguồn telemetry cần thu thập

| Nguồn | Sự kiện có giá trị |
|---|---|
| Identity provider / directory | Đăng nhập, MFA, thay đổi nhóm, cấp token, role assumption, federation và thay đổi trust |
| Endpoint detection | Tiến trình quản trị từ xa, đăng nhập mới, sử dụng credential và thay đổi cấu hình bảo mật |
| Windows / Linux audit | Phiên đăng nhập, hoạt động SSH/RDP, sudo, PowerShell, thay đổi tài khoản và dịch vụ |
| Network / firewall | Kết nối giữa vùng, máy nguồn, máy đích, cổng, lưu lượng và kết nối mới |
| Cloud audit | Gọi API quản trị, đọc secret, thay đổi IAM, tạo phiên role và thay đổi security policy |
| Kubernetes audit | Truy cập API server, tạo workload, thay đổi RBAC, đọc secret và thao tác exec |
| CI/CD và registry | Thay đổi pipeline, runner, artifact, quyền triển khai và danh tính phát hành |
| Backup và storage | Thay đổi policy, truy cập bất thường, export và thao tác xóa hoặc khôi phục |

Đồng bộ thời gian giữa các nguồn là điều kiện quan trọng. Nếu endpoint, directory và cloud audit lệch giờ hoặc thiếu mã định danh chung, việc liên kết chuỗi sự kiện sẽ khó khăn.

### 7.2. Dấu hiệu cần điều tra

- Một tài khoản đăng nhập vào nhiều máy chủ hoặc vùng mạng mới trong thời gian ngắn.
- Một tài khoản dịch vụ được sử dụng từ máy chủ không nằm trong danh sách workload dự kiến.
- Đăng nhập quản trị xảy ra ngoài lịch vận hành hoặc từ thiết bị không quen thuộc.
- Một máy chủ ứng dụng truy cập hệ thống quản trị, backup hoặc identity provider mà trước đó không có nhu cầu.
- Thay đổi nhóm đặc quyền, role, trust, khóa SSH hoặc chính sách truy cập ngay trước khi có nhiều phiên đăng nhập mới.
- Tạo tài khoản, dịch vụ, scheduled task hoặc workload mới trên nhiều tài sản.
- Truy cập secret tăng đột biến hoặc xuất hiện từ principal chưa từng sử dụng secret đó.
- Kết nối từ vùng ít tin cậy tới cổng quản trị hoặc control plane.
- Pipeline hoặc runner mới thực hiện triển khai ngoài quy trình phát hành đã duyệt.

Một số dấu hiệu có thể xuất phát từ hoạt động bảo trì, triển khai hoặc xử lý sự cố hợp lệ. Cần đối chiếu với ticket, lịch thay đổi, danh tính người thực hiện và chủ sở hữu tài sản trước khi kết luận.

### 7.3. Tương quan sự kiện theo đường đi

Ví dụ chuỗi sự kiện cần điều tra:

1. Một máy chủ ứng dụng xuất hiện đăng nhập quản trị bất thường.
2. Danh tính được sử dụng trên máy chủ đó đọc secret ngoài mẫu hoạt động thông thường.
3. Principal liên quan gọi API quản trị của nền tảng triển khai.
4. Pipeline triển khai thay đổi workload trong môi trường production.
5. Workload mới truy cập database hoặc kho dữ liệu nhạy cảm.

Từng sự kiện có thể có lời giải thích riêng. Khi chúng nối tiếp nhau theo một đường quyền và kết nối có thể xác minh, mức độ ưu tiên điều tra tăng lên đáng kể.

Một truy vấn phân tích ở mức khái niệm có thể gom sự kiện theo principal, source asset, destination asset và khoảng thời gian:

```sql
SELECT
    principal_id,
    source_asset,
    destination_asset,
    action,
    event_time,
    correlation_id
FROM security_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND action IN (
      'remote_login',
      'secret_read',
      'role_assumption',
      'admin_api_call',
      'deployment_change'
  )
ORDER BY principal_id, event_time;
```

Đây là ví dụ truy vấn minh họa; tên bảng, trường và giá trị sự kiện cần được ánh xạ theo schema của nền tảng log thực tế. Truy vấn chỉ giúp gom dữ liệu để phân tích, không tự chứng minh có xâm nhập.

### 7.4. Điều tra có kiểm soát

Khi một đường di chuyển đáng ngờ được phát hiện:

1. Xác định điểm xuất phát, danh tính, thiết bị và tài sản đích.
2. Thu thập bằng chứng về kết nối, phiên đăng nhập, quyền hiệu lực và hành động thực tế.
3. Dựng lại các cạnh trong đường đi và đánh dấu cạnh nào đã được chứng minh.
4. Xác định tài sản tiếp theo có thể bị tiếp cận, đặc biệt là identity provider, secret manager, CI/CD, backup và dữ liệu quan trọng.
5. Đối chiếu với lịch thay đổi và hoạt động hợp lệ.
6. Ghi nhận thời gian phát hiện, phạm vi ảnh hưởng và các quyết định ngăn chặn.

Giữ lại log gốc, dấu thời gian, mã tương quan và nguồn thu thập để phục vụ điều tra. Không thực hiện thao tác thử nghiệm trên hệ thống production nếu chưa có phạm vi và phê duyệt phù hợp.

## 8. Ứng phó khi phát hiện đường di chuyển ngang

Mục tiêu ứng phó là ngăn đường đi tiếp tục mở rộng, bảo vệ tài sản quan trọng và giữ lại bằng chứng.

### 8.1. Ngăn chặn theo danh tính và tài sản

- Thu hồi hoặc tạm khóa credential có dấu hiệu bị lạm dụng.
- Vô hiệu hóa token, phiên, khóa hoặc quyền giả lập vai trò liên quan.
- Cô lập endpoint hoặc workload bị nghi ngờ theo quy trình ứng phó.
- Chặn kết nối giữa các vùng hoặc tới dịch vụ quản trị khi có đủ căn cứ.
- Tạm dừng pipeline, job hoặc integration có khả năng tiếp tục lan truyền thay đổi.
- Tăng cường giám sát trên các tài sản có cùng danh tính hoặc quan hệ tin cậy.

Ưu tiên ngăn chặn theo phạm vi quyền thực tế. Một credential dùng chung có thể ảnh hưởng nhiều hệ thống, do đó cần xác định đầy đủ nơi sử dụng trước khi khôi phục dịch vụ.

### 8.2. Bảo toàn và xác định phạm vi

- Bảo toàn audit log, network flow, endpoint telemetry, directory log và cloud control-plane event.
- Xác định các phiên đã mở, token đã phát hành, secret đã đọc và hành động đã thực hiện.
- Kiểm tra tài sản đích, bản sao dữ liệu, pipeline và cấu hình có thể đã bị thay đổi.
- Tìm các danh tính hoặc đường kết nối có quan hệ với điểm xuất phát.
- Xác định liệu quyền truy cập đã chạm tới backup, hệ thống định danh hoặc control plane hay chưa.

### 8.3. Khôi phục an toàn

- Xoay vòng credential và khóa theo phạm vi đã xác minh.
- Khôi phục cấu hình IAM, network policy và trust relationship từ trạng thái đáng tin cậy.
- Xây dựng lại workload bị ảnh hưởng từ artifact đã xác minh khi cần.
- Kiểm tra lại quyền và đường kết nối trước khi đưa tài sản trở lại hoạt động.
- Theo dõi tăng cường các danh tính và hệ thống từng nằm trên đường đi.
- Cập nhật attack graph, danh mục tài sản và quy trình ứng phó dựa trên phát hiện.

Không nên chỉ xóa một tài khoản hoặc chặn một IP rồi kết luận đường đi đã bị cắt. Kẻ tấn công có thể đã tạo danh tính khác, giữ phiên đang hoạt động hoặc chuyển sang một đường tin cậy khác.

## 9. Ví dụ thực tế: từ máy chủ ứng dụng tới hệ thống quản trị

Một doanh nghiệp vận hành ứng dụng nội bộ trên một nhóm máy chủ. Các máy chủ dùng một tài khoản dịch vụ để đọc cấu hình từ secret manager. Tài khoản này có quyền đọc nhiều secret hơn nhu cầu của ứng dụng. Một secret cũ được tái sử dụng bởi pipeline triển khai, và pipeline có quyền cập nhật nhiều workload production.

Khi lập bản đồ, đội bảo mật phát hiện đường quan hệ:

- Máy chủ ứng dụng có thể yêu cầu secret manager bằng workload identity.
- Workload identity có quyền đọc cả secret phục vụ triển khai.
- Secret triển khai được pipeline chấp nhận.
- Pipeline có quyền phát hành tới nhiều workload quan trọng.

Đường đi có thể tạo tác động lớn dù máy chủ ứng dụng không có quyền quản trị production trực tiếp.

Biện pháp xử lý được đề xuất:

1. Tách secret của ứng dụng khỏi credential của pipeline.
2. Cấp workload identity riêng và chỉ cho phép đọc secret thuộc ứng dụng.
3. Giới hạn principal triển khai theo môi trường và nhóm dịch vụ.
4. Yêu cầu phê duyệt độc lập cho thay đổi production có phạm vi lớn.
5. Bảo vệ runner, artifact và pipeline bằng danh tính riêng, quyền tối thiểu và audit.
6. Theo dõi việc đọc secret, role assumption và deployment API theo principal và nguồn gọi.
7. Rà soát các secret cũ, thu hồi credential không còn dùng và kiểm tra nơi chúng từng được cấp.

Sau khi điều chỉnh, đội bảo mật kiểm chứng bằng cách xem lại policy hiệu lực, xác nhận ứng dụng chỉ đọc được secret cần thiết, xác nhận pipeline chỉ triển khai trong phạm vi được giao và kiểm tra log cho thấy thao tác bị từ chối được ghi nhận. Kết quả cần được đưa trở lại attack graph để xác nhận cạnh rủi ro đã bị loại bỏ hoặc bị giới hạn.

## 10. Kiểm chứng và duy trì bản đồ

Lateral movement path thay đổi theo tài khoản, ứng dụng, cấu hình mạng và tích hợp mới. Bản đồ cần được duy trì như một phần của quản lý thay đổi và quản trị bề mặt tấn công.

### 10.1. Kiểm chứng bằng cấu hình và quyền hiệu lực

- Đối chiếu network policy với lưu lượng thực tế.
- Kiểm tra quyền hiệu lực sau khi tính role, group, policy và trust kế thừa.
- Xác minh secret ACL, token scope, service account và workload identity.
- Kiểm tra phạm vi quản trị của CI/CD, backup, endpoint management và cloud control plane.
- Đối chiếu danh mục đường đi với log đăng nhập, API, network flow và audit.
- Xác nhận các tài khoản, khóa và quan hệ tin cậy cũ đã được thu hồi.

### 10.2. Kiểm thử phòng thủ trong phạm vi cho phép

Có thể sử dụng các hoạt động kiểm chứng an toàn:

- Mô phỏng đăng nhập bằng tài khoản thử nghiệm vào đúng nhóm máy được phê duyệt để xác nhận giới hạn truy cập.
- Kiểm tra rằng workload không đọc được secret ngoài phạm vi.
- Kiểm tra policy từ chối kết nối giữa hai vùng không có nhu cầu nghiệp vụ.
- Xác minh MFA, thiết bị được quản lý và điều kiện truy cập áp dụng đúng cho thao tác quản trị.
- Dùng tài khoản giả lập để kiểm tra cảnh báo khi có đăng nhập từ nguồn hoặc đích bất thường.
- Diễn tập quy trình thu hồi token, cô lập workload và khôi phục quyền.

Mỗi bài kiểm thử cần xác định tài sản, tài khoản thử nghiệm, thời gian, hành động được phép, người giám sát và tiêu chí dừng. Ghi nhận kết quả kiểm thử để tránh nhầm lẫn với hoạt động xâm nhập thật.

### 10.3. Chỉ số theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Số đường tới tài sản trọng yếu | Cho biết có bao nhiêu đường đã xác định tới tài sản quan trọng |
| Số cạnh dựa trên quyền rộng | Đo quan hệ có quyền vượt nhu cầu |
| Tỷ lệ service account có chủ sở hữu | Đánh giá khả năng quản trị danh tính phi con người |
| Số credential dùng chung | Cho biết phạm vi có thể bị ảnh hưởng khi một credential lộ |
| Số kết nối liên vùng chưa có chủ sở hữu | Tìm các đường mạng không rõ mục đích |
| Thời gian thu hồi credential | Đo tốc độ cắt đứt một đường đi qua danh tính |
| Tỷ lệ đường đi đã được kiểm chứng | Phân biệt mô hình suy luận với quan hệ có bằng chứng |
| Số quyền hoặc trust cũ đã loại bỏ | Theo dõi việc giảm các quan hệ không còn cần thiết |

Không nên tối ưu chỉ số bằng cách xóa cạnh trên sơ đồ. Mỗi thay đổi phải được xác minh trong cấu hình, quyền hiệu lực và hành vi thực tế.

## 11. Checklist rà soát lateral movement path

- [ ] Đã xác định phạm vi, điểm xuất phát và giả định về quyền ban đầu.
- [ ] Đã kiểm kê danh tính người dùng, service account, workload identity và tài khoản quản trị.
- [ ] Đã rà soát quyền kế thừa, role assumption, federation và trust relationship.
- [ ] Đã lập bản đồ giao thức quản trị từ xa và tài sản đích.
- [ ] Đã xác định các kết nối giữa production, non-production, backup và vùng quản trị.
- [ ] Mỗi cạnh trong attack graph có chủ sở hữu, điều kiện và bằng chứng.
- [ ] Đã kiểm tra credential dùng chung, secret cũ và token dài hạn.
- [ ] Đã phân đoạn mạng và giới hạn quyền theo nhu cầu.
- [ ] Đã bảo vệ identity provider, secret manager, CI/CD và control plane.
- [ ] Đã thu thập telemetry từ danh tính, endpoint, mạng, cloud và nền tảng triển khai.
- [ ] Có quy trình điều tra, thu hồi phiên, xoay vòng credential và cô lập tài sản.
- [ ] Đã kiểm chứng kiểm soát bằng tài khoản và môi trường thử nghiệm được phê duyệt.
- [ ] Bản đồ được cập nhật khi có thay đổi về quyền, tài sản, kết nối hoặc nhà cung cấp.

## 12. Bài tập tự kiểm tra

**Bài tập 1 — Xác định cạnh tin cậy**

Một máy chủ ứng dụng có thể đọc secret từ secret manager và gọi API của một nền tảng triển khai. Hãy liệt kê các nút và cạnh cần đưa vào attack graph. Với mỗi cạnh, ghi điều kiện cần và bằng chứng cần thu thập.

**Gợi ý:** kiểm tra workload identity, quyền đọc secret, scope của credential, quyền API triển khai, phạm vi môi trường và log audit. Chưa đủ bằng chứng thì đánh dấu quan hệ là cần xác minh.

**Bài tập 2 — Phân tích tài khoản dùng chung**

Một tài khoản quản trị được sử dụng trên 40 máy chủ thuộc hai môi trường. Hãy phân tích vì sao đây là đường di chuyển có rủi ro và đề xuất cách tách quyền, danh tính, kết nối quản trị và giám sát.

**Gợi ý:** xem xét phạm vi ảnh hưởng khi credential bị lộ, quyền kế thừa, lịch sử đăng nhập, phân đoạn mạng, tài khoản quản trị riêng và cơ chế cấp quyền theo thời gian.

**Bài tập 3 — Cắt đường tới tài sản quan trọng**

Một đường giả định đi từ máy trạm người dùng qua máy chủ ứng dụng, secret manager và CI/CD tới workload production. Đề xuất ít nhất ba điểm có thể cắt hoặc giới hạn đường đi. Giải thích bằng chứng nào sẽ chứng minh mỗi biện pháp có hiệu lực.

**Gợi ý:** có thể giới hạn quyền máy trạm tới máy chủ, tách workload identity, thu hẹp secret ACL, giới hạn quyền pipeline theo môi trường và yêu cầu phê duyệt triển khai. Cần kiểm tra cả quyền hiệu lực và log từ chối.

## 13. Kết luận

Lateral movement path hình thành khi danh tính, quyền, kết nối và quan hệ tin cậy cho phép một điểm bị xâm nhập tiếp cận tài sản khác. Muốn giảm nguy cơ lan rộng, cần mô hình hóa các quan hệ đó thành attack graph có bằng chứng; ưu tiên đường dẫn tới hệ thống định danh, kho bí mật, CI/CD, backup và dữ liệu quan trọng; giới hạn quyền, phân đoạn mạng, bảo vệ credential và giám sát xuyên miền. Bản đồ được kiểm chứng và cập nhật theo thay đổi giúp đội bảo mật nhìn thấy phạm vi ảnh hưởng của một sự cố và xác định nơi cần cắt đường di chuyển ngang.
