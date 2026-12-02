# Thay đổi quyền mạng hoặc danh tính cùng với phiên bản ứng dụng

Một phiên bản ứng dụng mới có thể cần gọi thêm một dịch vụ, chuyển sang một API khác hoặc dùng danh tính workload mới. Những thay đổi này thường kéo theo cập nhật NetworkPolicy, service account, quyền RBAC, cloud IAM hoặc chính sách xác thực giữa các dịch vụ. Nếu chỉ triển khai code mà chưa chuẩn bị quyền mạng và danh tính, phiên bản mới có thể không kết nối được dependency. Nếu mở quyền quá sớm hoặc quá rộng, môi trường có thể tạo ra một khoảng thời gian mà nhiều workload có quyền vượt nhu cầu.

Vì vậy, thay đổi ứng dụng và thay đổi quyền cần được thiết kế như một lần phát hành phối hợp. Nhóm phải biết phiên bản cũ và mới cần những quyền nào, khi nào mỗi quyền bắt đầu có hiệu lực, cách kiểm tra trước khi chuyển traffic và thời điểm có thể thu hồi quyền cũ.

Nguyên tắc quan trọng là **mở rộng có kiểm soát, chuyển phiên bản, xác minh rồi thu hẹp**. Có thể tạo identity mới và cấp quyền tối thiểu trước khi phiên bản mới sử dụng nó; có thể cho phép luồng mạng mới trước khi code bắt đầu gọi dependency mới. Sau khi mọi instance và job đã chuyển đổi, nhóm mới loại bỏ quyền hoặc đường kết nối cũ. Nếu đang xử lý sự cố bảo mật, thứ tự có thể phải thay đổi để thu hồi quyền bị xâm phạm ngay lập tức; khi đó cần chấp nhận tác động dịch vụ và có phương án phục hồi được phê duyệt.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối bảo mật với rolling deployment, canary, readiness, rollback và xác minh sau phát hành. Một lần triển khai chỉ hoàn tất khi code, identity, network policy và quyền truy cập cùng đạt trạng thái mong muốn.

## 1. Ba lớp cần phối hợp: phiên bản, danh tính và đường mạng

Khi một ứng dụng gọi dịch vụ khác, có ít nhất ba câu hỏi độc lập:

1. **Phiên bản nào đang chạy?** Phiên bản đó gọi endpoint nào, dùng giao thức nào và cần những thao tác nghiệp vụ nào?
2. **Ứng dụng đại diện cho principal nào?** Hệ thống đích nhận diện workload bằng service account, workload identity, certificate hoặc credential nào?
3. **Đường mạng có cho phép kết nối không?** Ingress, egress, firewall, security group, NetworkPolicy hoặc service mesh có cho phép luồng đó không?

Một kết nối chỉ thành công khi các lớp liên quan đều cho phép. Network policy có thể cho TCP đi qua nhưng ứng dụng vẫn bị từ chối vì thiếu quyền gọi API. Ngược lại, IAM có thể cấp quyền đúng nhưng kết nối không tới được endpoint do egress policy chặn.

Cần phân biệt thêm:

- **Authentication (xác thực):** xác định caller là ai.
- **Authorization (phân quyền):** quyết định caller được phép làm gì.
- **Network access control:** giới hạn workload nào có thể kết nối tới workload hoặc endpoint nào.
- **Application behavior:** code thực tế có gọi dependency, route và thao tác phù hợp hay không.

Các lớp bổ trợ nhau. Network access không thay thế authorization; một service có thể truy cập được qua mạng nhưng vẫn phải xác minh principal và quyền trên từng API.

## 2. Danh tính workload và nguyên tắc đặc quyền tối thiểu

Danh tính workload (workload identity) là danh tính được cấp cho ứng dụng hoặc process đang chạy để nó có thể chứng minh mình với dịch vụ khác. Trong môi trường Kubernetes, ứng dụng có thể dùng Kubernetes ServiceAccount kết hợp với cơ chế liên kết tới danh tính cloud. Trong nền tảng khác, workload có thể dùng managed identity, service principal, certificate hoặc danh tính SPIFFE.

Một identity nên đại diện cho một workload hoặc một ranh giới tin cậy cụ thể. Dùng chung một credential có quyền rộng cho nhiều ứng dụng làm giảm khả năng phân biệt caller và tăng phạm vi ảnh hưởng nếu một workload bị xâm nhập.

Khi thiết kế identity, cần xác định:

- Tên principal và workload sở hữu nó.
- Namespace, cluster, environment hoặc account được phép sử dụng.
- Issuer và audience của token nếu dùng token.
- Subject hoặc claim dùng để ánh xạ principal.
- Thời hạn token và cơ chế cấp mới.
- Quyền được cấp trên từng resource.
- Quy trình rotate, revoke và xử lý khi credential bị lộ.
- Ai chịu trách nhiệm phê duyệt và vận hành identity.

**Least privilege** yêu cầu chỉ cấp những quyền cần thiết cho hành vi của phiên bản ứng dụng. Nếu code mới chỉ cần đọc một nhóm object trong một bucket, không nên cấp quyền quản trị toàn bộ storage account. Nếu service chỉ cần gọi một API cụ thể, không nên cấp quyền quản trị toàn bộ service đích.

Quyền cần được mô tả theo hành động và tài nguyên, ví dụ: đọc secret có tên cụ thể, ghi vào một queue cụ thể hoặc gọi một API method cụ thể. Tránh các wildcard rộng nếu nền tảng hỗ trợ giới hạn chi tiết hơn.

## 3. Network policy kiểm soát điều gì?

Network policy kiểm soát luồng kết nối giữa các workload hoặc giữa workload với các đích mạng. Tùy nền tảng, quy tắc có thể dựa trên label, namespace, IP range, port, protocol hoặc security group.

Một policy thường cần xác định:

- Nguồn kết nối (source).
- Đích kết nối (destination).
- Hướng ingress hay egress.
- Protocol và port.
- Namespace, label hoặc network identity.
- DNS và các endpoint phụ trợ cần thiết.
- Cách xử lý kết nối ngoài cluster.
- Chủ sở hữu và lý do của từng rule.

Trong Kubernetes, NetworkPolicy chuẩn điều khiển ingress và egress cho Pod được chọn. Với một hướng đã bị cô lập bởi policy, các rule cho phép từ những NetworkPolicy áp dụng được kết hợp theo nguyên tắc cộng; một policy allow khác không nhất thiết ghi đè thành deny. Việc thực thi còn phụ thuộc CNI/plugin có hỗ trợ NetworkPolicy hay không. Cần kiểm tra hành vi cụ thể của nền tảng trước khi dựa vào policy như một ranh giới bảo mật.

NetworkPolicy thường kiểm soát L3/L4. Service mesh hoặc application gateway có thể bổ sung kiểm soát L7 như HTTP method, path hoặc service identity. Không nên mặc định một rule mở TCP đồng nghĩa mọi request ở tầng ứng dụng đều được phép.

## 4. Vì sao quyền mạng và identity phải đi cùng phiên bản ứng dụng?

Giả sử phiên bản 4.2 của orders-api chỉ gọi inventory-service. Phiên bản 4.3 chuyển một phần nghiệp vụ sang pricing-service và dùng workload identity mới để gọi API định giá.

Phiên bản mới cần:

- Một principal mới hoặc một identity binding mới.
- Quyền gọi API định giá ở phía dịch vụ đích.
- Egress từ orders-api tới pricing-service.
- Ingress ở pricing-service cho principal hoặc workload tương ứng.
- Cấu hình DNS, TLS trust và service discovery nếu có thay đổi.
- Code có khả năng xử lý lỗi khi policy hoặc token chưa sẵn sàng.

Nếu code 4.3 được triển khai trước các quyền cần thiết, canary có thể thất bại ngay khi gọi pricing-service. Nếu quyền mới được cấp rộng cho toàn bộ namespace hoặc account, các workload không liên quan cũng có thể sử dụng đường truy cập mới.

Nếu quyền cũ bị thu hồi trước khi mọi instance rời phiên bản 4.2, các instance cũ có thể mất khả năng gọi inventory-service. Trong rolling deployment, hai phiên bản có thể cùng chạy nên policy phải hỗ trợ giai đoạn coexistence.

## 5. Ma trận tương thích giữa phiên bản và quyền

Trước rollout, lập ma trận cho biết từng phiên bản cần identity và luồng mạng nào.

| Phiên bản | Identity | Luồng mạng | Trạng thái cần hỗ trợ |
|---|---|---|---|
| 4.2 | orders-api-old | orders-api → inventory-service | Duy trì trong giai đoạn chuyển tiếp |
| 4.3 | orders-api-new | orders-api → pricing-service | Chuẩn bị trước khi canary |
| 4.2 và 4.3 cùng chạy | old và new | Hai luồng cần thiết cùng tồn tại | Không thu hồi quyền cũ quá sớm |
| Chỉ còn 4.3 | orders-api-new | pricing-service | Có thể xem xét thu hẹp quyền cũ |

Ma trận cần tính cả worker, cron job, consumer, migration job và công cụ quản trị. Một API Deployment có thể đã chuyển hết sang identity mới trong khi batch worker vẫn dùng identity cũ.

Cũng cần kiểm tra rollback: nếu phải quay lại 4.2, identity và network rule của phiên bản cũ có còn hiệu lực hay không? Thời điểm thu hồi quyền cũ phải tính tới rollback window và thời gian xử lý các job đang chạy.

## 6. Thứ tự rollout an toàn: mở rộng, chuyển đổi, thu hẹp

Một trình tự thường phù hợp cho thay đổi tương thích là:

1. **Chuẩn bị policy:** xác định identity, quyền và network flow cần cho phiên bản mới.
2. **Tạo identity mới:** cấp principal hoặc binding trong phạm vi tối thiểu.
3. **Cấp quyền đích:** cho phép principal mới thực hiện đúng các thao tác cần thiết.
4. **Mở đường mạng:** cho phép kết nối mới từ đúng workload tới đúng đích và port.
5. **Kiểm tra trước rollout:** xác minh token, DNS, TLS, network path và authorization.
6. **Triển khai code tương thích:** rollout canary hoặc từng nhóm instance.
7. **Xác minh hành vi:** theo dõi kết nối, access denied, policy deny và kết quả nghiệp vụ.
8. **Chuyển toàn bộ workload:** bảo đảm không còn instance hoặc job dùng identity/flow cũ.
9. **Thu hồi quyền cũ:** xóa rule, role binding hoặc credential không còn cần.
10. **Xác minh trạng thái cuối:** kiểm tra quyền mới đủ dùng và quyền cũ thực sự không còn hiệu lực.

~~~mermaid
flowchart TD
    A["Lập ma trận phiên bản, identity và network flow"] --> B["Tạo identity mới với scope tối thiểu"]
    B --> C["Cấp quyền tại dịch vụ đích"]
    C --> D["Mở network flow mới có giới hạn"]
    D --> E["Kiểm tra token, DNS, TLS và authorization"]
    E --> F["Canary phiên bản ứng dụng mới"]
    F --> G{"Metric và nghiệp vụ đạt?"}
    G -->|Không| H["Dừng rollout, giữ khả năng rollback"]
    H --> I["Điều tra hoặc quay lại phiên bản ổn định"]
    G -->|Có| J["Mở rộng rollout"]
    J --> K["Xác nhận mọi workload đã chuyển"]
    K --> L["Thu hồi identity và flow cũ"]
    L --> M["Xác minh quyền cuối và audit"]
~~~

Đây là thứ tự tham khảo cho thay đổi thông thường. Nếu phát hiện credential cũ bị xâm phạm, không nên giữ nó chỉ để bảo đảm rollback. Khi đó cần thu hồi khẩn cấp, triển khai identity mới và chấp nhận rằng phiên bản cũ có thể không còn hoạt động.

## 7. Tạo identity mới trước khi code sử dụng

Việc tạo identity và cấp quyền trước có thể giúp tránh khoảng thời gian phiên bản mới chạy nhưng chưa có principal hợp lệ. Tuy nhiên, identity chưa sử dụng vẫn là một đối tượng bảo mật cần quản lý.

Khi tạo identity mới:

- Gắn identity với workload cụ thể.
- Hạn chế subject, namespace, cluster hoặc environment được phép sử dụng.
- Chỉ cấp các role cần cho phiên bản mới.
- Đặt thời hạn hoặc quy trình thu hồi nếu identity được tạo cho một lần migration.
- Không phân phối credential tĩnh qua manifest hoặc image.
- Ghi nhận người tạo, mục đích, ticket và thời điểm.
- Kiểm tra identity không bị workload khác tái sử dụng ngoài dự kiến.

Nếu dùng federated workload identity, cần kiểm tra issuer, subject và audience khớp chính xác với cấu hình trust ở cloud provider. Một wildcard subject quá rộng có thể cho phép nhiều workload trong namespace hoặc cluster dùng cùng một quyền.

### Ví dụ Kubernetes ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api-v2
  namespace: commerce
~~~

Đây chỉ là phần khai báo ServiceAccount. Để workload dùng được cloud identity, còn cần cấu hình federation hoặc annotation theo nền tảng cụ thể, cũng như role assignment ở cloud provider. Không nên giả định tạo ServiceAccount tự động cấp quyền truy cập cloud.

## 8. Cấp quyền đích theo đúng hành vi của code

Identity chỉ xác định caller. Dịch vụ đích vẫn cần policy cho biết caller được phép thực hiện thao tác nào.

Ví dụ, pricing-service có thể cấp quyền cho orders-api-new:

- Gọi endpoint lấy báo giá.
- Đọc bảng giá của tenant được phép.
- Không được sửa chính sách giá.
- Không được truy cập dữ liệu quản trị.
- Không được gọi API nội bộ khác nếu không có nhu cầu.

Quyền cần được gắn với principal mới, đúng resource và đúng action. Nếu dịch vụ đích dùng RBAC, policy có thể cần Role/RoleBinding hoặc quyền tương đương. Nếu dùng cloud IAM, cần role assignment trên resource scope phù hợp.

Cần phân biệt quyền runtime với quyền triển khai. CI/CD deployer có thể cần quyền cập nhật workload hoặc policy; ứng dụng runtime chỉ nên có quyền nghiệp vụ cần thiết. Không nên chạy ứng dụng bằng identity của pipeline hoặc cấp cho pipeline toàn bộ quyền runtime.

### Quyền bổ sung và quyền thay thế

Trong giai đoạn chuyển đổi, có thể cần đồng thời quyền cũ và mới. Nên giới hạn thời gian overlap, ghi nhận ngày hết hạn và có cảnh báo nếu quyền cũ chưa được thu hồi sau rollout.

Nếu phiên bản mới vẫn dùng principal cũ nhưng chỉ gọi API mới, thay đổi role có thể đủ. Nếu chuyển sang identity mới, cần quản lý cả hai principal trong giai đoạn chuyển tiếp và xác định rõ phiên bản nào dùng principal nào.

## 9. Mở network flow mới với phạm vi tối thiểu

Trước khi code gọi dependency mới, cần xác nhận đường mạng cần thiết đã mở đúng phạm vi.

Một rule nên giới hạn:

- Source workload bằng label hoặc security identity ổn định.
- Destination workload hoặc endpoint cụ thể.
- Namespace hoặc network segment phù hợp.
- Protocol và port cần thiết.
- DNS resolver hoặc dịch vụ discovery cần thiết.
- Egress qua proxy hoặc gateway nếu môi trường yêu cầu.

Không nên mở toàn bộ egress tới 0.0.0.0/0 hoặc toàn bộ namespace chỉ để làm canary chạy được. Nếu cần gọi một dịch vụ ngoài cluster, hãy dùng egress gateway, firewall rule hoặc FQDN policy theo khả năng nền tảng.

### Ví dụ NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-pricing
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: pricing
          podSelector:
            matchLabels:
              app: pricing-api
      ports:
        - protocol: TCP
          port: 8443
~~~

Ví dụ này minh họa một egress rule giới hạn tới Pod có label trong namespace được chọn và port TCP 8443. Cấu hình selector thực tế phải khớp label đang được quản lý; cần kiểm tra CNI thực thi NetworkPolicy và không được hiểu đây là rule ingress hoặc authorization ở tầng HTTP.

Nếu Pod bị cô lập egress, cần cho phép thêm DNS tới resolver phù hợp. Không có DNS, workload có thể không phân giải được service name dù rule tới Pod đích đã đúng. Tùy môi trường, DNS có thể chạy trong kube-system, node-local cache hoặc một resolver riêng.

## 10. Network policy và identity policy bảo vệ các ranh giới khác nhau

Network policy thường trả lời “workload nào có thể mở kết nối tới đâu?”. Identity policy trả lời “caller đã xác thực được phép thực hiện thao tác nào?”.

Ví dụ:

- NetworkPolicy cho phép orders-api kết nối TCP tới pricing-service.
- TLS xác thực server và có thể xác thực client bằng mTLS.
- Pricing-service ánh xạ certificate hoặc token tới principal orders-api-new.
- Authorization policy cho phép principal đó gọi GET /quotes.
- Application kiểm tra tenant và dữ liệu nghiệp vụ theo request.

Nếu chỉ có network allow, một workload khác có thể thử gọi API nếu nó tìm được đường mạng. Nếu chỉ có IAM, một caller có thể không tới được endpoint hoặc một network path ngoài dự kiến vẫn tồn tại. Cần kiểm tra cả hai lớp.

Với service mesh, cần phân biệt mTLS authentication, authorization policy và network policy. mTLS xác minh danh tính kết nối; authorization policy quyết định quyền ở tầng mesh; NetworkPolicy có thể giới hạn luồng L3/L4. Không nên coi bật mTLS là đã hoàn tất mọi yêu cầu phân quyền.

## 11. Tương thích khi phiên bản cũ và mới cùng chạy

Rolling deployment tạo ra giai đoạn hai phiên bản cùng tồn tại. Chính sách quyền phải hỗ trợ những request hợp lệ từ cả hai phiên bản trong giai đoạn này.

Một số điểm cần kiểm tra:

- Pod cũ còn gọi dependency cũ hay không.
- Pod mới có gọi dependency mới ngay khi startup hay chỉ sau khi nhận traffic.
- Worker cũ còn xử lý message đã nằm trong queue không.
- Job chạy dài có giữ token hoặc connection cũ không.
- Phiên bản cũ và mới có cùng dùng một service account không.
- Network policy selector có phân biệt được nhóm workload không.
- Readiness có phản ánh dependency bắt buộc của từng phiên bản không.
- Traffic có thể được chuyển về phiên bản cũ trong rollback không.

Nếu cả hai phiên bản dùng cùng label, một NetworkPolicy có thể áp dụng cho cả hai. Khi cần giới hạn quyền khác nhau, nên dùng label hoặc identity selector ổn định, được quản lý trong manifest và không phụ thuộc tên Pod ngẫu nhiên.

Không nên đổi selector đồng thời theo cách làm Pod cũ mất quyền trước khi Pod mới sẵn sàng. Hãy mở rule mới, chuyển workload và chỉ sau đó mới thu hẹp rule cũ.

## 12. Canary cần xác minh quyền trước khi mở traffic

Canary không chỉ kiểm tra code có khởi động hay không. Nó phải chứng minh phiên bản mới có thể sử dụng đúng identity, đúng network path và đúng quyền.

Trước khi chuyển traffic, kiểm tra:

- Pod được gắn đúng ServiceAccount hoặc workload identity.
- Token có issuer, audience và subject đúng.
- Token được cấp mới khi hết hạn.
- TLS handshake thành công và certificate được xác minh.
- DNS phân giải đúng endpoint.
- Network policy cho phép đúng luồng.
- Dịch vụ đích nhận diện đúng principal.
- Authorization policy cho phép đúng action.
- Request bị từ chối khi dùng principal hoặc action không được phép.
- Không có quyền thừa do role binding rộng.

Trong canary, theo dõi tỷ lệ 401, 403, connection timeout, TLS error, DNS error và policy deny. Cần phân biệt:

- 401 thường liên quan xác thực hoặc credential.
- 403 thường liên quan authorization hoặc policy từ chối.
- Timeout có thể do network path, endpoint hoặc dependency chậm.
- TLS error có thể do trust chain, hostname hoặc mTLS identity.
- DNS error có thể do resolver hoặc policy chặn DNS.

Mã lỗi là tín hiệu điều tra, không phải kết luận duy nhất về nguyên nhân.

## 13. Readiness và startup khi quyền chưa sẵn sàng

Một workload có thể khởi động thành công nhưng chưa thể xử lý request vì identity chưa được cấp hoặc dependency chưa reachable.

Cần xác định dependency nào bắt buộc trước khi nhận traffic. Readiness probe có thể phản ánh khả năng phục vụ của ứng dụng, nhưng không nên gọi quá nhiều dịch vụ bên ngoài hoặc biến một dependency tùy chọn thành điều kiện làm toàn bộ service unavailable.

Ví dụ:

- Nếu orders-api không thể xác thực với pricing-service và mọi request checkout đều cần giá, readiness có thể chưa đạt cho phiên bản mới.
- Nếu pricing chỉ dùng cho gợi ý tùy chọn, ứng dụng có thể phục vụ luồng chính và tạm bỏ phần gợi ý.
- Nếu token được cấp bất đồng bộ, startup cần chờ trong giới hạn rõ ràng hoặc báo trạng thái chưa sẵn sàng.
- Lỗi IAM không nên khiến liveness liên tục thất bại và tạo restart loop.

Readiness cần có timeout và trạng thái dễ quan sát. Trước rollout, xác minh identity binding đã có hiệu lực trên đúng environment; không chỉ kiểm tra resource manifest đã được tạo.

## 14. Xoay vòng credential và certificate trong cùng đợt phát hành

Thay đổi identity có thể bao gồm rotate certificate hoặc chuyển từ static secret sang workload identity. Đây là một thay đổi có rủi ro nếu phiên bản cũ và mới không cùng tin cậy hoặc không thể cùng xác thực.

Một quy trình chuyển certificate có thể gồm:

1. Phát hành certificate mới và thêm trust chain mới vào phía server.
2. Giữ certificate cũ trong khoảng overlap được kiểm soát.
3. Cập nhật workload để dùng certificate mới.
4. Xác minh mTLS từ mọi instance mới.
5. Theo dõi handshake, principal mapping và lỗi xác thực.
6. Xác nhận không còn client dùng certificate cũ.
7. Thu hồi certificate cũ và xóa trust không còn cần.

Nếu credential cũ bị lộ, overlap phải được rút ngắn và revoke ngay theo quy trình incident response. Không nên duy trì credential bị xâm phạm chỉ để hỗ trợ rollback; cần chuyển nhanh workload sang identity an toàn.

Không ghi private key, token hoặc secret vào Git, image, log hay diff. Manifest nên tham chiếu secret manager hoặc cơ chế cấp credential động.

## 15. Quyền RBAC cho Kubernetes và cloud resource

Ứng dụng có thể cần quyền truy cập Kubernetes API hoặc cloud API. Những quyền này cần được tách khỏi quyền triển khai của CI/CD.

Trong Kubernetes:

- Dùng Role trong namespace khi quyền chỉ cần ở namespace đó.
- Dùng ClusterRole khi thật sự cần phạm vi cluster.
- Bind đúng ServiceAccount.
- Chỉ cấp verbs và resources cần thiết.
- Tránh wildcard resources hoặc verbs nếu không có lý do.
- Không cấp cluster-admin cho runtime workload.
- Tắt automount service account token nếu workload không cần Kubernetes API và nền tảng cho phép.

Trong cloud:

- Dùng workload federation hoặc managed identity khi có thể.
- Giới hạn scope tới resource hoặc project cần thiết.
- Tách role của deployer khỏi role của ứng dụng.
- Dùng token ngắn hạn thay cho key tĩnh lâu dài.
- Theo dõi quyền được kế thừa từ group hoặc parent scope.
- Xác minh policy effective, không chỉ policy vừa tạo.

### Ví dụ Role tối thiểu

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-config
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["pricing-settings"]
    verbs: ["get"]
~~~

Ví dụ chỉ cho phép đọc ConfigMap có tên pricing-settings trong namespace commerce. Cần xác minh ứng dụng có thực sự cần đọc Kubernetes API hay cấu hình nên được mount qua cơ chế khác. Quyền get trên resource cụ thể không đồng nghĩa quyền đọc mọi ConfigMap trong namespace.

## 16. Quy trình thu hẹp và thu hồi quyền cũ

Sau khi phiên bản mới đã chạy ổn định, nhóm cần chứng minh không còn workload hợp lệ nào dùng identity hoặc network path cũ.

Các bằng chứng có thể gồm:

- Không còn Pod hoặc worker ở phiên bản cũ.
- Không còn cron job hoặc batch job dùng service account cũ.
- Không còn message consumer xử lý theo code cũ.
- Audit log không còn request từ principal cũ trong khoảng quan sát phù hợp.
- Không còn connection pool hoặc session dài dùng credential cũ.
- Canary và production metrics ổn định với identity mới.
- Rollback window đã kết thúc hoặc đã có phương án rollback dùng identity mới.
- Các client bên ngoài đã chuyển endpoint hoặc certificate nếu có.

Sau đó:

1. Gỡ role binding hoặc role assignment cũ.
2. Xóa network allow rule cũ.
3. Thu hồi certificate hoặc credential cũ.
4. Xóa identity cũ nếu không còn workload nào dùng.
5. Kiểm tra quyền effective và network path thực tế.
6. Lưu audit record và liên kết với release.

Không nên xóa identity cũ chỉ dựa vào số Pod đang chạy. Job có thể chạy dài, message có thể nằm trong queue hoặc một hệ thống ngoài có thể vẫn gọi principal đó. Cần kiểm tra inventory đầy đủ và thời gian sống của workload.

## 17. Rollback khi phiên bản mới cần quyền mới

Nếu canary thất bại, rollback code có thể đưa traffic về phiên bản cũ. Khi đó, quyền cũ phải còn sẵn sàng nếu chưa có sự cố bảo mật yêu cầu thu hồi.

Một quy trình rollback có thể:

- Dừng rollout và không mở rộng traffic mới.
- Chuyển traffic về phiên bản cũ theo chiến lược đã định.
- Xác nhận phiên bản cũ còn identity và network flow cần thiết.
- Giữ quyền mới ở trạng thái giới hạn trong thời gian điều tra hoặc gỡ nếu không cần.
- Kiểm tra các request hoặc job đã chạy bằng identity mới.
- Xác minh không có thay đổi dữ liệu hoặc side effect chưa được đối soát.
- Chỉ thu hồi quyền cũ sau khi rollback window kết thúc và mọi consumer đã chuyển.

Nếu lỗi xuất phát từ credential cũ bị xâm phạm, rollback về code cũ không có nghĩa khôi phục credential cũ. Có thể cần phát hành lại phiên bản cũ đã hỗ trợ identity mới, hoặc giữ dịch vụ ở trạng thái hạn chế cho tới khi có bản vá.

Rollback ứng dụng và rollback policy phải được điều phối. Không nên tự động đảo ngược mọi IAM hoặc NetworkPolicy chỉ vì deployment controller báo rollout failed; một số policy mới có thể là lớp bảo vệ cần giữ lại.

## 18. Xử lý thay đổi quyền khẩn cấp

Khi sự cố bảo mật hoặc vận hành đòi hỏi thay đổi quyền trực tiếp, cần có break-glass process.

Một quy trình tối thiểu:

1. Xác định incident, người chịu trách nhiệm và mục tiêu khẩn cấp.
2. Chọn principal, resource, action, source và destination tối thiểu.
3. Cấp quyền có thời hạn hoặc rule tạm nếu nền tảng hỗ trợ.
4. Ghi lại giá trị trước/sau, actor và thời điểm.
5. Xác minh kết nối và quyền bằng kiểm tra có kiểm soát.
6. Theo dõi audit, traffic và lỗi.
7. Chuyển thay đổi hợp lệ vào Git hoặc hoàn nguyên sau khi sự cố kết thúc.
8. Thu hồi quyền tạm và xác minh không còn hiệu lực.
9. Review nguyên nhân và cập nhật policy chuẩn.

Trong sự cố credential bị xâm phạm, ưu tiên là ngăn truy cập trái phép. Có thể cần revoke ngay và chấp nhận gián đoạn. Trong sự cố chỉ thiếu một egress rule, có thể mở rule hẹp theo thời hạn để khôi phục dịch vụ. Hai tình huống cần mức độ phê duyệt và hành động khác nhau.

## 19. Policy as code và kiểm tra trước khi triển khai

Network policy, RBAC và IAM nên được quản lý như code để có version, review và kiểm tra tự động.

Pipeline có thể kiểm tra:

- Manifest hợp lệ và render đúng môi trường.
- ServiceAccount và identity binding tồn tại.
- Role chỉ cấp actions/resources cần thiết.
- Không có wildcard rộng ngoài policy cho phép.
- Network flow có source, destination, protocol và port cụ thể.
- Không có rule mở toàn bộ egress hoặc ingress ngoài ngoại lệ đã duyệt.
- Selector khớp workload labels.
- Không có hai controller cùng sở hữu field.
- Thay đổi policy không làm mất đường health check, DNS, telemetry hoặc control plane.
- Phiên bản cũ và mới cùng có đường hoạt động trong giai đoạn overlap.
- Rollback path vẫn có đủ quyền cần thiết.

Static policy check không chứng minh kết nối thực tế hoạt động. Cần thêm integration test hoặc smoke test trong môi trường tương đương để kiểm tra network, token exchange, TLS và authorization.

## 20. Connectivity test và negative test

Một kiểm tra tốt phải chứng minh cả điều được phép và điều bị cấm.

Positive tests:

- Workload mới phân giải đúng hostname.
- Kết nối TCP tới port cần thiết thành công.
- TLS certificate và hostname được xác minh.
- Workload lấy được token đúng audience.
- Dịch vụ đích nhận đúng principal.
- API action cần thiết trả kết quả thành công.

Negative tests:

- Workload khác không thể dùng identity mới.
- Principal mới không thể gọi API quản trị.
- Kết nối tới port hoặc destination ngoài danh sách bị chặn.
- Token sai audience hoặc hết hạn bị từ chối.
- Principal cũ không còn truy cập sau khi thu hồi.
- Request tới tenant hoặc resource ngoài phạm vi bị từ chối.

Negative test giúp phát hiện quyền thừa. Nếu chỉ kiểm tra “request thành công”, nhóm có thể vô tình triển khai policy quá rộng mà không nhận ra.

Các test cần dùng principal và môi trường kiểm thử phù hợp, tránh tạo request có side effect trên dữ liệu production chỉ để xác minh quyền.

## 21. Quan sát sau phát hành

Sau khi rollout, cần đo cả tình trạng ứng dụng và hiệu lực của policy.

Các tín hiệu quan trọng:

- Tỷ lệ 401 và 403 theo dependency, principal và phiên bản.
- Lỗi token exchange, token refresh hoặc certificate rotation.
- TLS handshake failure và mTLS identity mismatch.
- DNS lookup failure.
- NetworkPolicy hoặc firewall deny log.
- Connection timeout và reset.
- Số request từ identity cũ và mới.
- Số lần sử dụng quyền nhạy cảm.
- Tỷ lệ request thành công của luồng nghiệp vụ.
- Phiên bản workload và policy revision đang áp dụng.

Log cần ghi principal ID, service name, destination, action và correlation ID khi phù hợp; không ghi token, private key hoặc secret. Tránh đưa user ID hoặc giá trị có cardinality cao vào metric label.

Dashboard nên cho phép lọc theo release version và identity. Khi lỗi 403 tăng, nhóm cần biết phiên bản nào đang gọi, principal nào được gửi và policy revision nào có hiệu lực.

## 22. Ví dụ: chuyển orders-api sang workload identity mới

Giả sử phiên bản 4.2 dùng một credential tĩnh để gọi inventory-service. Phiên bản 4.3 chuyển sang workload identity và gọi pricing-service cho một bước mới trong checkout.

Quy trình phối hợp:

**Chuẩn bị**

- Tạo identity orders-api-v2 gắn với workload đúng namespace.
- Cấu hình trust giữa issuer, subject và audience.
- Cấp quyền gọi API báo giá trên resource scope tối thiểu.
- Mở egress từ orders-api tới pricing-service qua TCP 8443.
- Cho phép ingress tương ứng ở pricing-service.
- Giữ identity và flow cũ cho phiên bản 4.2 trong thời gian overlap.

**Canary**

- Triển khai một nhóm nhỏ phiên bản 4.3.
- Xác minh token exchange và principal ở phía pricing-service.
- Kiểm tra DNS, TLS và network flow.
- Gửi positive và negative test.
- Theo dõi 401, 403, timeout, policy deny và checkout success.

**Mở rộng**

- Tăng dần số instance phiên bản 4.3.
- Xác minh worker, cron job và consumer cũng đã chuyển.
- Kiểm tra không còn request mới từ identity cũ.
- Chờ hết rollback window theo policy.

**Thu hẹp**

- Gỡ quyền cũ ở inventory-service nếu không còn caller.
- Xóa egress/ingress rule cũ.
- Thu hồi credential tĩnh.
- Kiểm tra effective permission và audit log.
- Ghi nhận release và policy revision cuối cùng.

Nếu canary thất bại do identity mới chưa được cấp quyền, dừng rollout và sửa policy hoặc rollback code. Không nên mở quyền quản trị rộng để làm lỗi biến mất.

~~~mermaid
sequenceDiagram
    participant Git as Git / CI pipeline
    participant IAM as Identity và IAM
    participant Net as Network policy
    participant App as orders-api
    participant Price as pricing-service
    Git->>IAM: Tạo workload identity và quyền tối thiểu
    Git->>Net: Mở flow mới có giới hạn
    Git->>App: Deploy canary phiên bản 4.3
    App->>IAM: Lấy token theo workload identity
    IAM-->>App: Token đúng subject/audience
    App->>Price: Gọi API báo giá qua TLS
    Price-->>App: Xác thực principal và authorization
    App-->>Git: Canary metrics và kết quả nghiệp vụ
    Git->>App: Mở rộng rollout sau khi đạt ngưỡng
    Git->>IAM: Thu hồi quyền cũ sau khi xác minh
    Git->>Net: Xóa flow cũ sau khi hết nhu cầu
~~~

## 23. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pod mới chạy nhưng API trả 403 | Identity đã xác thực nhưng thiếu action/resource permission | Kiểm tra principal và authorization policy ở dịch vụ đích |
| Pod không lấy được token | Sai issuer, subject, audience hoặc trust binding | Đối chiếu identity binding với claim thực tế |
| Kết nối timeout dù quyền IAM đúng | Egress/ingress policy, firewall hoặc route chặn | Kiểm tra flow log, DNS và network path |
| Phiên bản cũ lỗi sau khi policy đổi | Thu hồi flow hoặc identity trước khi rollout hoàn tất | Khôi phục policy tương thích hoặc hoàn tất chuyển phiên bản có kiểm soát |
| Canary thành công nhưng worker lỗi | Worker/cron job vẫn dùng identity hoặc label khác | Lập inventory mọi workload, không chỉ Deployment |
| HPA hoặc controller làm policy selector sai | Label/ownership thay đổi ngoài dự kiến | Dùng label ổn định và quản lý selector trong Git |
| Rollback code nhưng service vẫn lỗi | Policy mới đã thu hồi quyền cần cho code cũ | Điều phối rollback code và policy, giữ quyền cũ trong rollback window |
| Quyền cũ vẫn được dùng sau release | Job dài, connection hoặc consumer chưa kết thúc | Kiểm tra audit, job inventory và session lifetime trước revoke |
| Network rule mở quá rộng | Dùng CIDR hoặc selector quá lớn để sửa nhanh | Thu hẹp source/destination/port và kiểm tra negative cases |
| Rotation gây lỗi TLS | Trust bundle hoặc certificate overlap không đủ | Triển khai trust mới trước, chuyển client, rồi revoke cert cũ |

Không nên xử lý lỗi quyền bằng cách cấp thêm quyền tổng quát hoặc mở toàn bộ network. Cần xác định lớp nào từ chối và cấp đúng quyền cho đúng principal.

## 24. Runbook khi rollout gặp lỗi quyền mạng hoặc danh tính

Khi phiên bản mới không thể gọi dependency, người trực có thể thực hiện theo thứ tự:

1. Xác định release version, Pod/worker và thời điểm lỗi bắt đầu.
2. Kiểm tra readiness, log ứng dụng và destination đang được gọi.
3. Xác định principal thực tế từ token/certificate metadata an toàn.
4. Kiểm tra issuer, subject, audience và thời hạn credential.
5. Kiểm tra policy ở dịch vụ đích: principal có đúng action/resource không?
6. Kiểm tra DNS, route, firewall, NetworkPolicy và service mesh policy.
7. So sánh policy revision với application revision.
8. Xác định lỗi chỉ ảnh hưởng canary hay cả phiên bản cũ.
9. Dừng mở rộng rollout nếu lỗi ảnh hưởng chức năng quan trọng.
10. Chọn sửa policy hẹp, rollback code hoặc chuyển traffic theo runbook.
11. Xác minh positive và negative test.
12. Sau khi ổn định, thu hồi quyền tạm và cập nhật nguồn Git.

Nếu có dấu hiệu credential bị lộ, ưu tiên revoke và chuyển sang identity mới theo incident response. Không khôi phục credential cũ chỉ để làm rollback dễ hơn.

## 25. Những nhầm lẫn thường gặp

**“Network allow đồng nghĩa API được phép.”** Network policy chỉ cho phép đường kết nối ở lớp mà nó kiểm soát. Authentication và authorization vẫn phải được thực hiện.

**“Identity mới đã tạo nghĩa là ứng dụng dùng được.”** Cần trust binding, token đúng claim, role assignment và policy tại dịch vụ đích.

**“Chỉ cần cập nhật Deployment.”** Worker, cron job, consumer và migration job cũng có thể dùng identity hoặc network flow cũ.

**“Có thể thu hồi quyền cũ ngay khi canary thành công.”** Canary chỉ chứng minh một nhóm nhỏ hoạt động. Cần chuyển hết workload, kiểm tra job dài và giữ rollback window.

**“Mở toàn bộ egress là cách nhanh nhất để xử lý timeout.”** Nó che giấu nguyên nhân và mở rộng phạm vi truy cập. Cần xác định destination, port và protocol cụ thể.

**“mTLS thay thế authorization.”** mTLS xác minh danh tính kết nối; authorization vẫn quyết định principal được phép làm gì.

**“Rollback code sẽ tự phục hồi policy.”** Policy là một thay đổi độc lập. Cần điều phối trạng thái identity, network và code khi rollback.

**“Quyền không còn được thấy trong Deployment thì không còn được sử dụng.”** Job chạy dài, consumer và connection có thể tiếp tục dùng identity cũ. Cần kiểm tra audit và inventory.

**“Quyền cũ phải được giữ mãi để rollback.”** Quyền cũ chỉ nên được giữ trong thời gian rollback hợp lý. Nếu credential bị xâm phạm, phải revoke theo incident response.

## 26. Checklist trước khi phát hành thay đổi identity và network

Trước rollout, nhóm nên xác nhận:

- Có ma trận phiên bản, principal, action, resource và network flow chưa?
- Identity mới có gắn với đúng workload và environment không?
- Issuer, subject và audience có khớp không?
- Token hoặc certificate có thời hạn và rotation phù hợp không?
- Quyền runtime đã tách khỏi quyền CI/CD deployer chưa?
- IAM/RBAC chỉ cấp action và resource cần thiết chưa?
- Network rule có giới hạn source, destination, protocol và port không?
- DNS, TLS, health check, telemetry và control-plane flow có được tính đến không?
- CNI hoặc network platform có thực thi policy theo giả định không?
- Service mesh authentication và authorization đã được phân biệt chưa?
- Phiên bản cũ và mới có thể cùng chạy trong rolling deployment không?
- Worker, cron job, consumer và job dài đã được kiểm kê chưa?
- Canary có positive test và negative test không?
- Readiness phản ánh đúng dependency bắt buộc không?
- Dashboard có lọc theo application version và principal không?
- Rollback code có identity và network path cần thiết không?
- Có điều kiện và thời hạn thu hồi quyền cũ không?
- Có audit và runbook cho break-glass hoặc credential compromise không?

## 27. Kết nối thay đổi quyền với vòng đời triển khai

Thay đổi network policy và identity thường có vòng đời riêng nhưng tác động trực tiếp tới phiên bản ứng dụng. Vì vậy, pipeline cần quản lý chúng như các thành phần của cùng một release: chuẩn bị identity và quyền tối thiểu, mở đường mạng cần thiết, xác minh kết nối và authorization, sau đó mới rollout code theo canary hoặc từng nhóm.

Trong thời gian phiên bản cũ và mới cùng chạy, policy cần hỗ trợ cả hai luồng hợp lệ. Sau khi xác nhận mọi workload đã chuyển và rollback window đã kết thúc, nhóm mới thu hẹp hoặc thu hồi quyền cũ. Nếu xảy ra sự cố bảo mật, việc revoke khẩn cấp có thể được ưu tiên hơn tính tương thích, nhưng phải có quy trình incident response và cách chuyển workload sang identity an toàn.

Một lần phát hành được kiểm soát không chỉ chứng minh ứng dụng khởi động thành công. Nó phải chứng minh đúng workload có đúng danh tính, đúng đường mạng, đúng quyền cần thiết và không có quyền thừa còn tồn tại sau khi chuyển đổi.

