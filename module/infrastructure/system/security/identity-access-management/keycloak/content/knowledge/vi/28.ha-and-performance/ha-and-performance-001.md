# Kiến trúc nhiều instance và cân bằng tải

Chạy nhiều instance Keycloak giúp giảm phụ thuộc vào một process hoặc một máy chủ, nhưng không tự tạo ra một hệ thống có tính sẵn sàng cao. Các instance cần phục vụ cùng một danh tính phát hành, phối hợp trạng thái theo mô hình được hỗ trợ và có database, mạng cùng những phụ thuộc đủ tin cậy.

Load balancer quyết định request được gửi tới đâu. Cluster và tầng dữ liệu quyết định instance đó có đủ thông tin để xử lý đúng hay không. Hai nhóm chức năng phải được thiết kế cùng nhau.

Bài học mở đầu chương **HA và hiệu năng**, tập trung vào kiến trúc nhiều instance, phân phối lưu lượng, giới hạn dung lượng và kiểm chứng hành vi khi có lỗi. Nội dung áp dụng cho Keycloak làm nền tảng danh tính tập trung cho các ứng dụng OIDC/SAML, không phụ thuộc ngôn ngữ hoặc framework của bên tích hợp.

## 1. Cần sẵn sàng cho hành vi nào?

Một hệ thống danh tính có nhiều loại lưu lượng:

- Đăng nhập mới và các bước MFA/required action.
- Đổi authorization code lấy token.
- Refresh token hoặc client credentials.
- Discovery, JWKS, userinfo và introspection theo tích hợp.
- Logout và các cơ chế thông báo phiên.
- Quản trị, đồng bộ tài khoản và tác vụ nền.

Khi Keycloak tạm không truy cập được, API xác thực access token JWT cục bộ có thể vẫn phục vụ những token còn được chấp nhận. Trong khi đó, người dùng mới không đăng nhập được hoặc workload không xin token mới được.

Vì vậy, “website vẫn mở được” không đủ để đánh giá HA của hệ thống danh tính. Cần xác định SLO và phép thử cho từng nhóm hành vi quan trọng.

| Hành vi | Điều cần đo |
|---|---|
| Login mới | Tỷ lệ thành công, thời gian hoàn tất và lỗi ở từng bước |
| Token request | Tỷ lệ thành công và độ trễ tại tải mục tiêu |
| Refresh | Thành công khi chuyển node, sau failover và theo chính sách token |
| Luồng đang dở | Mức mất tiến trình khi một node dừng |
| Quản trị/automation | Khả năng thực hiện thay đổi và audit đúng |
| Failover | Thời gian phát hiện lỗi, chuyển tải và phục hồi |

## 2. Kiến trúc tham chiếu trong một vùng

```mermaid
flowchart TB
    CLIENT[Trình duyệt, ứng dụng, API] --> DNS[Hostname công khai cố định]
    DNS --> LB[Load balancer / Reverse proxy có dự phòng]
    LB --> KC1[Keycloak instance 1]
    LB --> KC2[Keycloak instance 2]
    LB --> KC3[Keycloak instance 3]
    KC1 <--> CLUSTER[Truyền thông cluster / Cache theo mô hình hỗ trợ]
    KC2 <--> CLUSTER
    KC3 <--> CLUSTER
    KC1 --> DB[(Database có kế hoạch HA)]
    KC2 --> DB
    KC3 --> DB
    KC1 --> EXT[LDAP / IdP / SMTP / Kho khóa nếu có]
    KC2 --> EXT
    KC3 --> EXT
    MON[Monitoring và probe được bảo vệ] --> KC1
    MON --> KC2
    MON --> KC3
```

Mô hình thể hiện các trách nhiệm:

- Hostname chuẩn giữ địa chỉ và issuer ổn định.
- Load balancer chỉ đưa lưu lượng tới instance đủ điều kiện.
- Instance chạy cùng artifact và cấu hình chung phù hợp.
- Database và cluster cung cấp trạng thái theo kiến trúc được hỗ trợ.
- Phụ thuộc ngoài và đường giám sát có kế hoạch riêng.

Database hoặc load balancer đơn lẻ vẫn có thể là điểm lỗi đơn dù Keycloak có nhiều replica.

## 3. Các instance phải cùng phục vụ một authority

Trong một cụm phục vụ cùng realm, các node cần thống nhất:

- Phiên bản/artifact và provider theo kế hoạch triển khai được hỗ trợ.
- Public hostname, scheme, port và path prefix.
- Cấu hình database/schema tương ứng.
- Những lựa chọn cluster/cache và cơ chế discovery.
- Khả năng truy cập key provider/secret provider nếu nằm ngoài database.
- Chính sách proxy header và đường mạng.

Issuer không được đổi thành hostname riêng của node chỉ vì request được chuyển sang node khác.

Ví dụ issuer chuẩn:

```text
https://sso.example.com/realms/learning
```

Các địa chỉ như `kc-1.internal` và `kc-2.internal` phục vụ vận chuyển/hạ tầng, không tự trở thành issuer khác cho cùng realm.

### Không đặt hai hệ độc lập sau cùng hostname rồi coi là cluster

Nếu hai instance dùng database riêng không được đồng bộ theo mô hình phù hợp, người dùng tạo ở node này có thể không tồn tại ở node kia; khóa và cấu hình cũng có thể khác nhau.

Round-robin DNS hoặc load balancer không tự đồng bộ dữ liệu. Hai server trả cùng tên realm vẫn có thể là hai hệ thống khác trạng thái.

## 4. Keycloak nhiều instance không hoàn toàn không trạng thái

Một số request có thể được xử lý mà không cần thông tin chỉ nằm trên một node, nhưng toàn bộ hệ thống đăng nhập vẫn có trạng thái.

| Nhóm trạng thái | Ví dụ | Ý nghĩa khi nhiều instance |
|---|---|---|
| Dữ liệu lưu bền | Realm, client, người dùng, role, credential | Các node phải thấy dữ liệu đúng và tương thích |
| Cache cấu hình/người dùng | Bản sao giúp giảm truy cập database | Cần cơ chế cập nhật/vô hiệu cache phù hợp |
| Trạng thái authentication flow | Tiến trình đăng nhập nhiều bước | Chuyển node hoặc mất node có thể tác động nếu trạng thái chưa khả dụng |
| Online/offline session | Trạng thái phục vụ SSO và refresh theo cấu hình | Cách lưu bền/cache phụ thuộc phiên bản và chế độ vận hành |
| Trạng thái tạm khác | Dữ liệu ngắn hạn và tác vụ phối hợp | Cần hiểu giới hạn khi restart hoặc network partition |

Không áp dụng nguyên xi một mô hình session của phiên bản cũ cho mọi phiên bản mới. Việc session được lưu bền hay phân phối ra sao phụ thuộc cấu hình và khả năng được hỗ trợ.

Đồng thời, không suy rằng mọi trạng thái đều nằm trong database nên có thể chạy các instance với cache local độc lập mà không cần đánh giá cluster. Tính nhất quán và cập nhật cache vẫn có vai trò.

## 5. Database là phần của đường phục vụ

Các node của cùng triển khai cần dùng nguồn dữ liệu theo topology được Keycloak và hệ database hỗ trợ. Không tùy ý phân một node vào database chính và node khác vào một read replica có độ trễ rồi mong mọi thao tác xác thực/ghi hoạt động giống nhau.

Database HA cần xem xét:

- Điểm kết nối sau failover và cách client tìm primary hợp lệ.
- Mức mất dữ liệu có thể chấp nhận và độ trễ replication.
- Hành vi giao dịch đang dở khi primary thay đổi.
- Connection pool và việc loại bỏ kết nối lỗi.
- Thời gian phục hồi, timeout và tránh retry dồn dập.
- Backup/PITR, vì replication không thay thế backup.

Một thao tác xóa nhầm hoặc dữ liệu lỗi có thể được replicate sang node dự phòng. Khả năng tiếp tục chạy và khả năng quay về một mốc dữ liệu là hai mục tiêu khác nhau.

### Tổng pool tăng theo số instance

Nếu mỗi node có pool tối đa `P`, cần tính tổng cho số node lớn nhất trong triển khai, kể cả node tăng tạm khi rollout:

```text
Tổng kết nối dự kiến = N_node_tối_đa × P + kết nối vận hành và phần dự phòng
```

Thêm replica có thể làm database quá tải nếu pool được giữ nguyên và tổng không còn phù hợp. Khi đó, scale-out Keycloak có thể làm chất lượng dịch vụ giảm thay vì tăng.

## 6. Cluster discovery và truyền thông nội bộ

Các node cần tìm thấy nhau theo cơ chế cluster/discovery được phiên bản và nền tảng hỗ trợ. Tên stack, mặc định và phương thức discovery có thể thay đổi; không sao chép cấu hình cũ chỉ vì từng hoạt động trên một nền tảng khác.

Cần kiểm chứng:

- Node được nhận diện đúng và tham gia đúng cụm.
- Không vô tình gộp staging với production.
- Cổng và đường mạng cluster chỉ mở cho thành viên cần thiết.
- Cơ chế bảo vệ truyền thông nội bộ phù hợp với phiên bản/topology.
- Mất một đường mạng hoặc một node không tạo hành vi ngoài giới hạn đã thiết kế.
- Startup đồng thời không làm một nhóm node hoạt động như cụm riêng ngoài ý muốn.

Không công bố cổng cluster qua public load balancer. Truyền thông cluster, traffic HTTP của người dùng và management interface là các nhóm đường khác nhau.

### Network partition cần được kiểm thử riêng

Một process còn sống không chứng minh nó còn thấy database hoặc thành viên cluster đúng cách. Chia cắt mạng có thể gây timeout, trạng thái không khả dụng hoặc những vấn đề nhất quán tùy kiến trúc.

Không mô tả mọi tình huống partition bằng một quy tắc chung như “load balancer sẽ tự sửa”. Cần hiểu topology/cache/database được hỗ trợ và phản ứng của probe/đường phục vụ khi mất liên lạc.

## 7. Chọn chính sách cân bằng tải

Các thuật toán như round robin hoặc least connections phân phối request theo thông tin mà load balancer biết. Không có một thuật toán tối ưu cho mọi tải.

| Chính sách | Ưu điểm tiềm năng | Điều cần chú ý |
|---|---|---|
| Round robin | Đơn giản, phân đều theo lượt request | Request có chi phí khác nhau; node có thể không cùng khả năng |
| Least connections | Phản ánh phần nào số kết nối đang mở | Kết nối không luôn tương đương số tác vụ/chi phí thực |
| Chính sách có trọng số | Phù hợp node có dung lượng khác nhau trong mô hình được chọn | Trọng số phải dựa trên bằng chứng và cập nhật khi điều kiện đổi |
| Affinity/sticky session | Giảm chuyển node cho một chuỗi tương tác | Không thay thế sao chép/truy cập trạng thái và xử lý failover |

Không chỉ đo số request tới từng node. Cần quan sát CPU, bộ nhớ, độ trễ, pool database và loại request mà node xử lý.

### HTTP keep-alive và connection reuse

Proxy giữ kết nối backend có thể cải thiện hiệu quả, nhưng cấu hình timeout và số kết nối cần phù hợp với server. Kết nối cũ tới node đang draining không nên tiếp tục giữ lưu lượng ngoài kế hoạch.

Nếu có nhiều tầng load balancer/proxy, cần xem tổng hành vi chứ không chỉ cấu hình của tầng ngoài cùng.

## 8. Affinity hữu ích nhưng không phải cơ chế HA

Trong một login flow nhiều bước, đưa các request liên quan về cùng node có thể giảm trao đổi trạng thái hoặc giảm chi phí xử lý tùy kiến trúc/cache. Keycloak và load balancer có thể hỗ trợ affinity theo cookie hoặc cơ chế tương ứng của phiên bản.

Không hardcode tên/định dạng cookie từ một ví dụ cũ mà chưa kiểm tra triển khai thật. Cần xác định load balancer đang dùng cookie do nó tạo hay thông tin routing do Keycloak cung cấp.

### Affinity cần đạt những điều kiện gì?

- Không cho dữ liệu cookie tùy ý chỉ định một đích ngoài tập backend được phép.
- Khi node không còn khả dụng, request được chuyển theo chính sách thay thế.
- Không để affinity giữ tải trên một node đã bị loại khỏi phục vụ.
- Không dùng một ánh xạ lâu dài làm tải bị lệch quá mức.
- Thuộc tính cookie và chính sách trình duyệt phù hợp với flow.

Sticky session không sao chép dữ liệu. Nếu node giữ thông tin chưa khả dụng ở nơi khác rồi bị mất, load balancer không tự tạo lại thông tin đó.

Cần phân biệt khả năng tiếp tục phục vụ người dùng với việc bảo đảm mọi bước đăng nhập đang dở không bao giờ phải làm lại. Mức bảo đảm phụ thuộc loại trạng thái, cấu hình và tình huống lỗi đã kiểm chứng.

## 9. TLS, hostname và proxy header phải nhất quán

Các node cần hiểu đúng URL công khai dù backend dùng một địa chỉ khác. Một thiết kế thường là HTTPS ở edge, sau đó kết nối tới backend theo chính sách mạng/TLS đã chọn.

Cần giữ:

- Hostname/issuer cố định cho cùng authority.
- Proxy ghi đè header forwarded theo dữ liệu được kiểm soát.
- Backend không nhận request trực tiếp từ nguồn ngoài thiết kế.
- TLS tới edge và, khi cần, tới backend được xác thực đúng.
- Scheme/port/prefix trong discovery, redirect và token không phụ thuộc node.

Không dùng một hostname riêng cho từng backend trong cấu hình public hostname để “phục vụ sticky”. Routing nội bộ và danh tính công khai là hai trách nhiệm khác nhau.

Đường quản trị nên có chính sách truy cập riêng. Nhiều node phía sau public edge không phải lý do đưa Admin Console, Admin REST API hoặc health/metrics ra Internet.

## 10. Health, readiness và liveness

### Readiness

Readiness cho biết instance có sẵn sàng nhận loại lưu lượng mà hệ thống dự kiến gửi tới hay không. Load balancer/orchestrator dùng nó để quyết định phục vụ.

Cần kiểm tra endpoint và điều kiện thật sự được phiên bản cung cấp. Một phép kiểm tra chỉ thấy process nhận TCP có thể quá yếu so với khả năng xử lý đăng nhập/token.

### Liveness

Liveness hỗ trợ xác định process cần được khởi động lại trong tình huống phù hợp. Nếu mọi lỗi phụ thuộc database đều lập tức làm liveness thất bại, một sự cố database có thể gây restart hàng loạt và làm phục hồi chậm hơn.

### Startup

Build/runtime, kết nối phụ thuộc và khởi tạo server cần thời gian. Startup probe hoặc thời gian khởi động cho phép phải đủ theo bằng chứng, không chỉ lấy một con số từ môi trường phát triển.

| Kiểm tra | Quyết định chính | Sai cấu hình thường gây gì? |
|---|---|---|
| Startup | Có cho instance thêm thời gian khởi động không? | Server bị giết trước khi sẵn sàng |
| Readiness | Có đưa lưu lượng vào không? | Gửi request tới node chưa phục vụ được hoặc loại node quá sớm |
| Liveness | Có cần restart process không? | Restart storm khi phụ thuộc chung lỗi |

Nếu health được phục vụ trên management interface riêng, cấu hình mạng/probe phải đi tới đúng interface. Không route cổng quản lý ra Internet chỉ để load balancer kiểm tra dễ hơn.

## 11. Draining và dừng có kiểm soát

Dừng một instance là chuỗi hành động, không chỉ xóa process:

1. Đánh dấu node không nhận lưu lượng mới theo cơ chế triển khai.
2. Cho load balancer cập nhật trạng thái backend.
3. Cho request đang xử lý hoàn tất trong giới hạn phù hợp.
4. Dừng process bằng cơ chế graceful shutdown được hỗ trợ.
5. Xác nhận node rời cụm và tài nguyên được giải phóng.

Cần điều chỉnh thời gian drain, termination grace và timeout theo flow/tải thật. Một login flow có nhiều request qua thời gian không có nghĩa giữ mọi connection mãi; affinity và trạng thái cần có cách chuyển khi node bị dừng.

### Retry có thể làm sai ngữ nghĩa

Không cấu hình retry tự động mọi request token ở proxy. Authorization code thường có tính dùng một lần; refresh token có thể chịu rotation và các điều kiện sử dụng. Nếu response bị mất sau khi server đã xử lý, việc gửi lại không luôn tương đương lần đầu.

Phân biệt lỗi kết nối trước khi xử lý với trường hợp không biết thao tác đã hoàn tất hay chưa. Dùng chính sách retry phù hợp phương thức/giao thức và hành vi client, tránh biến một lỗi node thành nhiều yêu cầu lặp.

## 12. Dự phòng dung lượng khi mất một node

Có ba replica không có nghĩa hệ thống chịu được mất một replica tại mọi mức tải. Phần còn lại phải đủ dung lượng ở điều kiện độ trễ/tỷ lệ lỗi mục tiêu.

Một mô hình kế hoạch:

```text
(N - F) × C_node × U >= L_peak
```

Trong đó:

- `N`: số node sẵn sàng trước sự cố.
- `F`: số node muốn chịu mất đồng thời.
- `C_node`: năng lực đo được của một node trong kịch bản đại diện.
- `U`: hệ số sử dụng mục tiêu để giữ phần dư.
- `L_peak`: tải đỉnh cần phục vụ trong cùng đơn vị đo.

Ví dụ, một phép đo đại diện cho thấy mỗi node xử lý được 200 đơn vị request/giây theo giới hạn chất lượng đã chọn. Nếu dùng hệ số 0,6, ba node và muốn chịu mất một node:

```text
(3 - 1) × 200 × 0,6 = 240 đơn vị request/giây
```

Nếu tải đỉnh mục tiêu là 220 trong cùng profile, phép tính có phần dư. Đây chỉ là ước lượng ban đầu: database, cache, network và provider ngoài có thể khiến cụm không scale tuyến tính như giả định.

Không dùng một phép đo chỉ tải JWKS để suy năng lực đăng nhập với password/MFA. Loại request, chi phí băm credential và phụ thuộc ngoài khác nhau rất nhiều.

### Bảo vệ các miền lỗi

Đặt mọi replica trên cùng máy chủ hoặc cùng miền lỗi làm giảm giá trị dự phòng. Thiết kế placement/anti-affinity và phân bố vùng theo khả năng nền tảng, đồng thời kiểm tra dependency chung.

Phân bố nhiều zone không tự loại mọi vấn đề. Độ trễ, topology database/cache và hành vi khi mất zone phải nằm trong mô hình được hỗ trợ.

## 13. Nhiều vùng địa lý cần kiến trúc riêng

Không kéo một cluster có giả định mạng nội vùng qua các khu vực xa chỉ bằng cách mở thêm cổng và thêm backend vào load balancer.

Độ trễ WAN và network partition có thể tác động tới:

- Trao đổi cache/cluster.
- Giao dịch database và replication.
- Tính nhất quán phiên và cấu hình.
- Phát hiện lỗi và quyết định failover.
- Mức mất dữ liệu và thời gian phục hồi.

Mô hình multi-site, active/passive hoặc active/active cần được thiết kế theo khả năng hỗ trợ của phiên bản, hệ database/cache và yêu cầu RPO/RTO. Một hostname duy nhất không chứng minh hai vùng có trạng thái phù hợp để đồng thời phục vụ.

Trước khi mở rộng nhiều vùng, thường cần chứng minh kiến trúc trong một vùng hoạt động tốt, có backup/restore và hiểu giới hạn lỗi của từng thành phần.

## 14. Phụ thuộc ngoài có thể quyết định độ sẵn sàng

Một login liên kết có thể cần identity provider ngoài; một tài khoản federation có thể cần LDAP; đăng ký/xác minh có thể cần email; ký token có thể phụ thuộc kho khóa ngoài theo thiết kế.

Thêm Keycloak replica không làm những phụ thuộc đó tự tăng dung lượng hoặc sẵn sàng hơn.

Cần lập bản đồ theo flow:

| Flow | Phụ thuộc nổi bật cần kiểm chứng |
|---|---|
| Login local | Database, credential provider, cluster theo cấu hình |
| Login LDAP | LDAP, DNS, mạng và cách provider xử lý lỗi |
| Login qua IdP | Endpoint/khóa của IdP, callback, mạng ngoài |
| Gửi liên kết thao tác tài khoản | SMTP/dịch vụ email và thời gian xử lý |
| Ký bằng provider ngoài | Khả năng dùng khóa, quota, latency và quyền |
| Đồng bộ nền | Database, provider nguồn và lịch/job |

Thiết kế timeout, giới hạn đồng thời và xử lý lỗi để một phụ thuộc chậm không làm cạn tài nguyên của mọi node. Không mở quyền truy cập hoặc bỏ bước xác thực để duy trì một con số availability.

## 15. Ma trận kiểm thử lỗi

| Tình huống | Bằng chứng cần có |
|---|---|
| Dừng một node khi không có tải | Node bị loại khỏi LB, cụm còn lại hoạt động |
| Dừng một node khi đang có login/token request | Tỷ lệ lỗi và thời gian phục hồi trong mục tiêu đã chọn |
| Drain trước rollout | Không còn lưu lượng mới ngoài thời gian dự kiến; request đang xử lý được xử lý phù hợp |
| Mất đường cluster | Hành vi rõ ràng theo topology, probe và giới hạn hỗ trợ |
| Database failover | Kết nối mới phục hồi, pool không giữ lỗi kéo dài, dữ liệu đúng theo mục tiêu |
| LDAP/IdP chậm | Không gây cạn tài nguyên ngoài giới hạn đã thiết kế |
| Mất một zone | Dung lượng còn lại, database/cache và đường mạng vẫn đáp ứng mục tiêu |
| Tăng replica | Không vượt pool/quota và node mới có đúng issuer/configuration |
| Rollout artifact mới | Các phiên bản được phối hợp theo đường nâng cấp được hỗ trợ |
| Chuyển vùng dự phòng | Issuer, khóa, dữ liệu và chính sách thu hồi đúng kế hoạch |

Thực hiện trong phạm vi kiểm thử được phép, có dữ liệu/credential phù hợp. Không chỉ gửi request tới trang gốc; bao phủ login mới, flow đang dở, refresh, machine-to-machine và quản trị cần thiết.

## 16. Ví dụ cho nền tảng học tập

Một nền tảng có giờ cao điểm lúc bắt đầu ca học. Kiến trúc gồm ba Keycloak instance, public hostname cố định, load balancer có dự phòng và database có cơ chế failover đã kiểm thử.

Thiết kế vận hành:

- Mọi node dùng cùng image digest và public issuer.
- Cluster/discovery và mạng nội bộ được cấu hình cho nền tảng đã chọn.
- Affinity được dùng theo cơ chế đã kiểm chứng để giảm chuyển node, nhưng failover không phụ thuộc vào việc node cũ luôn tồn tại.
- Pool được tính cho cả replica tăng tạm khi rollout.
- Readiness điều khiển nhận lưu lượng; liveness không tạo restart storm khi database ngắn hạn lỗi.
- Quản trị và management interface có đường được bảo vệ riêng.

Trong kiểm thử dừng node, token request còn hoạt động nhưng một số login đang dở phải thực hiện lại bước phù hợp. Nhóm ghi nhận mức tác động theo loại flow thay vì báo “không mất session” cho mọi tình huống.

Trong kiểm thử database failover, phát hiện các node cùng retry dồn dập và phục hồi chậm. Nhóm điều chỉnh timeout/retry/pool theo bằng chứng. Việc thêm node trước đó không giải quyết nút thắt này.

## 17. Tiêu chí hoàn thành kiến trúc

Một kiến trúc nhiều instance và cân bằng tải đủ cơ sở vận hành cần có bằng chứng rằng:

- Các node phục vụ cùng issuer và trạng thái theo topology được hỗ trợ.
- Database, edge và phụ thuộc quan trọng có kế hoạch sẵn sàng/phục hồi riêng.
- Cluster/discovery được bảo vệ và hoạt động đúng giữa các thành viên.
- Chính sách cân bằng tải/affinity có cơ chế khi backend không còn sẵn sàng.
- Probe, draining và shutdown đã được kiểm thử trong rollout.
- Dung lượng còn lại đáp ứng profile tải mục tiêu khi mất miền lỗi đã chọn.
- Token flow, login đang dở và các loại session được đánh giá riêng.
- Multi-zone/multi-region không vượt ngoài những giả định đã kiểm chứng.

Nhiều instance tạo thêm khả năng dự phòng. Tính sẵn sàng thực tế đến từ việc phối hợp routing, trạng thái, dữ liệu, dung lượng và quy trình xử lý lỗi của toàn bộ đường danh tính.