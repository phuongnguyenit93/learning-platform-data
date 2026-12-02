# Kết nối cơ sở dữ liệu cùng mạng nội bộ cụm

Keycloak cần một đường kết nối database ổn định, được xác thực và có giới hạn truy cập. Trong Kubernetes, đường đó đi qua DNS, Service hoặc endpoint ngoài, CNI, NetworkPolicy, TLS và cơ chế xác thực database. Lỗi ở bất kỳ lớp nào cũng có thể xuất hiện dưới dạng Keycloak không khởi động hoặc không xử lý được token.

Mạng nội bộ không tự là mạng đáng tin cậy. Service `ClusterIP` không thay thế firewall, TLS hoặc quyền database. Đồng thời, một policy quá hẹp có thể chặn DNS, cluster transport hoặc tác vụ vận hành hợp lệ và làm hệ thống lỗi theo cách khó nhận ra.

Bài học thuộc chương **Triển khai Kubernetes**, tập trung vào cấu hình và kiểm chứng kết nối database, mạng giữa các thành viên Keycloak và các phụ thuộc cần thiết. Nội dung áp dụng cho nền tảng danh tính chung, không phụ thuộc ngôn ngữ hay framework của các ứng dụng tích hợp.

## 1. Vẽ đúng đường kết nối

Hai mô hình phổ biến:

```mermaid
flowchart TB
    KC[Keycloak pod] --> DNS[DNS của workload]
    DNS --> INTERNAL[Service database nội bộ]
    INTERNAL --> DBIN[(Database trong Kubernetes)]
    DNS --> PRIVATE[Endpoint database ngoài cụm]
    PRIVATE --> DBOUT[(Database được quản lý / hạ tầng riêng)]
    KC <--> PEER[Keycloak peer qua mạng cluster riêng]
```

Mỗi mô hình cần trả lời:

- Tên DNS nào được dùng làm endpoint ổn định?
- Ai chọn database primary hợp lệ khi failover?
- Pod được phép đi tới địa chỉ/port nào?
- Database xác thực server/client bằng cách nào?
- Credential được cấp và rotation ra sao?
- Pool xử lý kết nối chết và địa chỉ thay đổi thế nào?

Không dùng IP pod database làm endpoint cố định trong cấu hình ứng dụng. Pod có thể được thay và IP cũ không còn thuộc đúng đích.

## 2. Service không tự cung cấp database HA

Một Service có thể giữ tên/địa chỉ ổn định và chuyển tới endpoint được chọn. Nó không tự bầu primary, replicate dữ liệu hoặc bảo đảm mọi database pod đều có thể nhận ghi.

Nếu Service chọn cả primary và read replica không theo topology được hỗ trợ, request có thể tới đích không chấp nhận ghi hoặc có dữ liệu trễ. Cần hệ quản trị database/operator/cơ chế failover xác định đúng endpoint phục vụ.

Tương tự, một StatefulSet database không tự tạo backup, replication và khôi phục đúng chỉ vì pod có tên ổn định.

Với Keycloak, dùng topology database được phiên bản và hệ database hỗ trợ. Không tùy ý chia request giữa các replica hoặc nhiều database độc lập.

### Database ngoài cụm

Một endpoint managed database có thể được truy cập qua mạng riêng, peering, private endpoint hoặc tuyến được tổ chức lựa chọn. Cần kiểm tra route, firewall/security group, DNS và chính sách nguồn ngoài NetworkPolicy trong cụm.

Đường tới được từ node không chứng minh pod đi tới được. Pod có thể dùng IP nguồn khác hoặc chịu policy/NAT riêng.

## 3. DNS và namespace

Ví dụ tên Service đầy đủ theo một cluster domain thông dụng:

```text
postgres.database.svc.cluster.local
```

Trong đó `database` là namespace. Cluster domain thực tế có thể khác; cần dùng cấu hình đúng của môi trường.

Một tên ngắn như `postgres` được giải quyết theo ngữ cảnh namespace/search domain của pod. Nó có thể trỏ sai hoặc không tồn tại khi workload chuyển namespace.

Cần kiểm tra:

- Pod đang dùng resolver nào trong cấu hình thực tế.
- Service và namespace có đúng không.
- Service có EndpointSlice/backend hợp lệ không.
- DNS có được NetworkPolicy cho phép không.
- Đường NodeLocal DNS, nếu có, khác gì với đường DNS qua Service.
- IPv4/IPv6 mà endpoint trả về có route/policy tương ứng không.

### ExternalName không phải proxy database

Một Service `ExternalName` chủ yếu cung cấp quan hệ DNS tương ứng. Nó không tự tạo đường proxy, mở firewall hoặc sửa chứng thư TLS của endpoint ngoài.

Nếu ứng dụng dùng tên alias nội bộ nhưng chứng thư chỉ bao phủ hostname managed database, kiểm tra TLS có thể thất bại. Chọn tên kết nối và chứng thư/trust phù hợp, không tắt hostname verification để che khác biệt.

## 4. Ví dụ cấu hình runtime với PostgreSQL

Giả sử môi trường đã có endpoint writer hợp lệ tại `postgres.database.svc.cluster.local`, database `keycloak` và chứng thư bao phủ tên được dùng. Một ví dụ URL theo driver tương ứng:

```text
jdbc:postgresql://postgres.database.svc.cluster.local:5432/keycloak?sslmode=verify-full&sslrootcert=/etc/db-tls/ca.crt
```

Ví dụ này cần được kiểm tra theo phiên bản driver/database của triển khai. Nó thể hiện ý định mã hóa và xác thực đầy đủ endpoint, không phải cấu hình dùng nguyên cho mọi hệ database.

Đoạn cấu hình workload minh họa:

```yaml
env:
  - name: KC_DB_URL
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: url
  - name: KC_DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: username
  - name: KC_DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: keycloak-database
        key: password

volumeMounts:
  - name: database-ca
    mountPath: /etc/db-tls
    readOnly: true
```

Volume có thể cấp CA công khai từ nguồn cấu hình được kiểm soát. Nếu dùng private key/chứng thư client, vật liệu bí mật cần nguồn và quyền riêng phù hợp.

Database vendor/build options, schema, pool và startup/migration phải được chuẩn bị theo phiên bản. Không coi ba biến runtime trên là toàn bộ cấu hình database.

### CA không bí mật nhưng tính toàn vẹn vẫn quan trọng

Người sửa được trust material có thể thay đổi server mà workload tin. Vì vậy, quyền sửa ConfigMap/Secret chứa CA cần được kiểm soát dù chứng thư CA công khai không phải private key.

Không đưa password vào URL rồi in URL đầy đủ trong log chẩn đoán. Công cụ che bí mật cần xem cả chuỗi kết nối, không chỉ trường có tên `password`.

## 5. TLS và xác thực database là các lớp riêng

Một kết nối có TLS có thể vẫn thiếu kiểm tra đúng server nếu cấu hình chỉ mã hóa mà không xác thực danh tính endpoint theo yêu cầu.

Cần xác định:

- CA nào được tin.
- Hostname nào phải khớp chứng thư.
- Có dùng chứng thư client hay phương thức xác thực khác không.
- Tài khoản database có quyền gì.
- Chứng thư/credential hết hạn và rotation như thế nào.

NetworkPolicy cho phép pod đi tới port database không chứng minh server ở đó đúng. Database authentication cũng không tự bảo vệ dữ liệu trên đường nếu kênh truyền không được bảo vệ phù hợp.

Tài khoản Keycloak cần quyền theo mô hình runtime/migration đã kiểm chứng, tránh dùng superuser để xử lý mọi lỗi khởi động.

## 6. NetworkPolicy giới hạn đường nào?

NetworkPolicy chuẩn làm việc với pod/namespace selector, địa chỉ và port theo khả năng thực thi của CNI. Nó không thay thế xác thực ở tầng database hoặc ứng dụng.

Những điểm cần nhớ:

- Policy chỉ có tác dụng khi nền tảng/CNI thực thi cơ chế tương ứng.
- Policy áp dụng theo pod được chọn và loại ingress/egress đã khai báo.
- Nhiều policy cho phép có thể kết hợp mở phạm vi; một policy hẹp không tự phủ định quyền cho phép từ policy khác.
- Cách xử lý Service/NAT hoặc endpoint ngoài cần kiểm tra trên CNI thực tế.
- NetworkPolicy chuẩn không phải một danh sách hostname ngoài tổng quát; giới hạn FQDN cần khả năng bổ sung nếu nền tảng cung cấp.

Quyền tạo/sửa pod và label trong namespace cũng ảnh hưởng ranh giới. Nếu một người có thể tạo workload mang label được tin, selector không tự phân biệt đó là workload hợp lệ hay không.

## 7. Ví dụ egress policy có giả định rõ

Ví dụ sau giả định:

- Keycloak ở namespace `iam`, label `app: keycloak`.
- PostgreSQL nội bộ ở namespace `database`, label `app: postgres` và port `5432`.
- DNS đi tới pod có label `k8s-app: kube-dns` ở `kube-system`.
- Cluster transport đã được xác nhận dùng TCP `7800` giữa các Keycloak pod cùng namespace.
- Môi trường thử này chưa cần LDAP, IdP ngoài, SMTP hoặc kho khóa qua mạng.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: keycloak-required-egress
  namespace: iam
spec:
  podSelector:
    matchLabels:
      app: keycloak
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: database
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432

    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53

    - to:
        - podSelector:
            matchLabels:
              app: keycloak
      ports:
        - protocol: TCP
          port: 7800
```

Các selector namespace và pod trong cùng một mục `to` được kết hợp để chọn pod thỏa cả hai. Đừng tách chúng thành hai mục nếu ý định là giới hạn pod database trong đúng namespace, vì phạm vi có thể rộng hơn dự kiến.

Ví dụ chỉ đặt chính sách egress của Keycloak. Nó không tự giới hạn inbound tới Keycloak hoặc inbound tới database. Phải kiểm tra các policy ở cả hai đầu và các firewall khác.

### Không dùng port/label ví dụ như mặc định bất biến

Port cluster, label DNS và đường resolver có thể khác. Với NodeLocal DNS, pod có thể gửi tới một địa chỉ mà selector DNS mẫu không bao phủ. Đọc cấu hình thực tế và chỉnh theo CNI/nền tảng được dùng.

LDAP/IdP/SMTP hoặc key provider cần thêm egress hợp lệ nếu tính năng sử dụng chúng. Không mở toàn Internet như cách sửa chung sau khi một flow lỗi.

## 8. Policy tại database và endpoint ngoài

Database nội bộ cũng cần giới hạn nguồn kết nối theo thiết kế. Các nguồn hợp lệ có thể gồm Keycloak runtime, migration, backup, restore hoặc monitoring, với port và danh tính riêng theo nhu cầu.

Không chỉ cho Keycloak rồi vô tình chặn job backup hoặc quy trình failover; cũng không mở mọi namespace vì muốn job bất kỳ đều hoạt động.

Với database ngoài cụm, pod selector không chọn được server ngoài như một pod nội bộ. Cần dùng khả năng IP/routing/firewall hoặc policy FQDN của nền tảng nếu có.

Nếu endpoint có thể thay IP khi failover, một allowlist IP tĩnh cần kế hoạch cập nhật hoặc một đường ổn định được thiết kế phù hợp. Đừng hardcode IP hiện tại rồi tuyên bố đã có failover vì hostname database hỗ trợ nó.

## 9. Mạng cluster không đi qua public ingress

Các Keycloak instance có thể cần liên lạc node-to-node theo cache/transport được phiên bản hỗ trợ. Discovery và transport là hai việc khác nhau:

- Discovery tìm địa chỉ ứng viên thành viên.
- Transport trao đổi giữa các thành viên qua địa chỉ/port thực tế.

Discovery qua database không có nghĩa transport cũng đi qua database. Cho phép `5432` nhưng chặn mọi đường peer có thể làm các node tìm thấy nhau mà không tham gia cụm đúng.

Cần kiểm tra bind/advertised address, địa chỉ pod có route được từ peer và policy các chiều cần thiết. Không dùng public ingress hoặc một load balancer ngẫu nhiên làm advertised address chung cho mọi peer.

### Headless Service và bootstrap

Một topology có thể dùng headless Service/DNS để hỗ trợ tìm địa chỉ node theo stack được hỗ trợ. Hành vi publish endpoint chưa ready và thứ tự bootstrap cần được hiểu rõ.

Nếu discovery chỉ nhìn node ready nhưng readiness lại chờ điều kiện hình thành cụm, có thể phát sinh vòng phụ thuộc. Không đổi các tùy chọn Service theo thói quen; kiểm chứng theo hướng dẫn phiên bản và cơ chế discovery thật.

## 10. Failover database và connection pool

Một endpoint có thể đổi backend/IP trong khi Keycloak đang giữ kết nối tới primary cũ. Cần hiểu:

- Pool phát hiện và loại kết nối lỗi ra sao.
- Kết nối mới dùng tên/địa chỉ nào và DNS được cập nhật khi nào.
- NetworkPolicy/firewall cho phép endpoint mới chưa.
- TLS của đích mới còn khớp danh tính mong đợi không.
- Giao dịch hoặc request đang dở có thể đã được xử lý một phần không.

Không cấu hình retry mọi thao tác tùy ý chỉ vì có database failover. Token code/refresh và thao tác ghi có ngữ nghĩa cần được giữ.

Tính tổng pool theo mọi replica, node tăng tạm khi rollout và tác vụ vận hành. Scale-out có thể làm database mất khả năng phục hồi nhanh nếu các node cùng mở lại quá nhiều kết nối.

## 11. Rotation credential trong Kubernetes

Cập nhật Secret không tự bảo đảm process đã dùng credential mới. Với biến môi trường, workload thường cần cơ chế rollout/restart phù hợp. Với file mount, phải xác nhận server có đọc lại tùy chọn đó hay không.

Một kết nối cũ trong pool có thể tiếp tục hoạt động sau khi credential đã thay. Cần buộc kiểm chứng mở kết nối mới bằng giá trị mới, không chỉ xem health của pod cũ.

Quy trình nên bao gồm:

1. Chuẩn bị cơ chế chuyển credential theo database/nền tảng.
2. Phân phối secret mới tới đúng workload và job.
3. Thực hiện reload/rollout có kiểm soát.
4. Kiểm tra kết nối mới thành công và tổng pool không tăng quá ngân sách.
5. Kết thúc khả năng dùng credential cũ theo mục tiêu.
6. Xử lý session database cũ nếu cần, đặc biệt khi có sự cố lộ credential.

Vô hiệu login không luôn tự đóng mọi session đã xác thực. Hành vi phải được xác minh theo hệ database.

## 12. Chẩn đoán theo từng lớp

Thứ tự điều tra giúp tránh cấp thêm quyền không liên quan:

| Lớp | Câu hỏi |
|---|---|
| Cấu hình đích | Đúng môi trường, hostname, port, database/schema chưa? |
| DNS | Pod có phân giải được tên đúng không? |
| Endpoint/route | Có backend hợp lệ và đường đi từ pod không? |
| Policy/firewall | Egress, ingress và nguồn sau NAT có được cho phép không? |
| TCP | Kết nối tới listener có thiết lập được không? |
| TLS | CA, hostname, thời gian và handshake có đúng không? |
| Authentication | Credential/phương thức có được chấp nhận không? |
| Authorization/schema | Role có quyền cần và schema có đúng phiên bản không? |
| Runtime | Pool, timeout, lock và tài nguyên có bị nghẽn không? |

Kết nối TCP thành công chưa chứng minh TLS/authentication đúng. Lỗi password không nên được sửa bằng cách mở policy mạng, và lỗi DNS không nên được sửa bằng cách cấp superuser.

### Quan sát tài nguyên Kubernetes

Ví dụ lệnh đọc cấu hình ở phạm vi được phép:

```bash
kubectl get service postgres -n database

kubectl get endpointslice -n database \
  -l kubernetes.io/service-name=postgres

kubectl get networkpolicy -n iam

kubectl get networkpolicy -n database
```

Các lệnh này chưa mô phỏng đường đi thực tế của process. Cần kết hợp bằng chứng từ cùng ngữ cảnh mạng và cấu hình database.

Không đưa output chứa secret vào ticket. Tránh in toàn bộ environment hoặc đọc file password chỉ để xác nhận nó tồn tại.

## 13. Công cụ chẩn đoán không nên làm thay đổi image production

Image tối giản có thể không chứa shell, DNS client hoặc database client mà người vận hành quen dùng. Không cài thêm công cụ tùy ý vào container đang chạy để sửa một sự cố mạng.

Dùng workload/container chẩn đoán được phê duyệt với phạm vi phù hợp. Nếu cần quan sát cùng network namespace hoặc policy, xác định rõ ngữ cảnh; một pod debug ở namespace khác có thể được cho phép đường mạng khác.

Không cấp privileged, mount host hoặc sao chép database credential vào một công cụ không được quản lý chỉ vì thuận tiện. Nếu cấp quyền tạm, cần audit, giới hạn thời gian và dọn sau khi dùng.

Một phép thử truy vấn nên dùng tài khoản/phạm vi đủ để kiểm tra kết nối, không cần đọc bảng credential của Keycloak.

## 14. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Pod mới khởi động | Phân giải đúng tên, TLS/authentication và schema startup thành công |
| Keycloak gọi database đích | Được phép từ đúng workload |
| Workload ngoài phạm vi gọi database | Bị chặn theo các lớp được thiết kế |
| Sai CA/hostname chứng thư | Không được bỏ qua lỗi để tiếp tục |
| Database chuyển primary | Kết nối mới phục hồi trong mục tiêu, policy và TLS vẫn đúng |
| Pod/database endpoint đổi IP | Không phụ thuộc IP cũ ngoài kế hoạch |
| DNS tạm lỗi | Timeout/phục hồi có giới hạn, không retry vô hạn |
| Node Keycloak tham gia/rời cụm | Discovery và transport hoạt động theo topology |
| Secret database đổi | Mọi workload/job nhận credential mới, kết nối mới được kiểm chứng |
| Policy thay đổi | Login/token cùng LDAP/IdP/SMTP đang dùng không bị chặn ngoài ý định |
| Rollout tăng replica tạm | Tổng pool/quota không vượt năng lực |
| Monitoring/backup | Đường vận hành đúng phạm vi, không mở rộng cho mọi nguồn |

Kiểm thử cả chiều bị cấm và chiều được phép. “Keycloak chạy được” không chứng minh database không bị tiếp cận từ namespace khác.

## 15. Những lỗi cấu hình thường gặp

### Chỉ cho database, quên DNS

Pod không resolve được hostname dù port database đã mở. Kiểm tra resolver thật và policy DNS, gồm NodeLocal DNS nếu có.

### Selector namespace và pod bị tách thành hai lựa chọn

Policy có thể cho mọi pod trong một namespace hoặc mọi pod có label ở phạm vi khác rộng hơn ý định. Review cấu trúc selector và kiểm thử nguồn không được phép.

### Service chọn nhầm read replica

Kết nối thành công nhưng ghi hoặc startup lỗi. Service phải trỏ tới endpoint theo topology database, không chỉ mọi pod có cùng nhãn ứng dụng.

### Chứng thư không khớp tên Service alias

Đường mạng vẫn thông nhưng TLS verification thất bại. Sửa tên/certificate/trust phù hợp, không bỏ xác thực server.

### Policy chặn cluster transport

Các pod cùng đọc database nhưng membership/cache không hoạt động đúng. Cho phép đường peer theo topology thực tế, không công khai listener cluster.

### Database failover đổi IP ngoài allowlist

DNS đúng nhưng firewall/policy vẫn chặn đích mới. Thiết kế đường ổn định hoặc quy trình cập nhật dựa trên cơ chế được hỗ trợ.

### Health tốt nhưng pod mới không kết nối được

Pod cũ có thể còn pool đã xác thực. Kiểm tra kết nối mới, secret version, DNS và policy của pod mới.

## 16. Ví dụ nền tảng học tập

Một cụm có Keycloak tại namespace `iam`, PostgreSQL tại namespace `database` và DNS của nền tảng. Đội dùng Service writer ổn định, TLS xác thực đúng tên và runtime credential riêng.

Ban đầu, egress policy chỉ cho database. Pod mới không khởi động vì không phân giải được tên. Nhóm bổ sung đúng đường resolver sau khi kiểm tra cấu hình pod, thay vì thay URL bằng IP pod database.

Sau đó, kiểm thử nhiều instance phát hiện transport giữa peer bị chặn. Discovery qua database vẫn trả địa chỉ nên log ban đầu dễ gây nhầm. Nhóm bổ sung đúng đường cluster và kiểm thử các chiều kết nối.

Trong diễn tập database failover, endpoint mới có chứng thư hợp lệ nhưng một rule ngoài cluster chỉ cho IP cũ. Bài kiểm thử toàn đường giúp phát hiện dependency này trước khi công bố mục tiêu phục hồi.

## 17. Tiêu chí hoàn thành

Một kết nối database và mạng nội bộ đủ cơ sở vận hành cần có bằng chứng rằng:

- Endpoint ổn định trỏ tới database role đúng theo topology.
- DNS, Service/EndpointSlice, route và policy được kiểm chứng từ workload.
- TLS xác thực server và credential có quyền phù hợp.
- Secret rotation bao phủ process, pool và các job phụ thuộc.
- Database, DNS, cluster transport và phụ thuộc ngoài có đường riêng rõ ràng.
- Nguồn không được phép bị chặn, không chỉ nguồn hợp lệ đi được.
- Failover/đổi IP/rollout không làm policy hoặc trust trở nên sai.
- Công cụ chẩn đoán và quyền vận hành không tạo thêm đường đọc bí mật.

Một đường mạng đúng cần vừa đi tới được đúng đích, vừa chứng minh đích đó đáng tin và chỉ những nguồn phù hợp được sử dụng. Database và truyền thông cluster phải được kiểm thử như các phần liên kết của cùng đường danh tính.