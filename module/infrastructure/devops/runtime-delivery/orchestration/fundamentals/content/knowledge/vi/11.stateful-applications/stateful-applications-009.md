# Nhận diện trường hợp nên dùng dịch vụ dữ liệu được quản lý bên ngoài

## Ứng dụng chạy trong cluster không bắt buộc phải tự vận hành cơ sở dữ liệu

Một ứng dụng Kubernetes thường gồm phần xử lý request và phần lưu giữ trạng thái. API, worker hoặc frontend có thể chạy trong Pod và được mở rộng bằng Deployment. Cơ sở dữ liệu, cache, message broker hoặc kho đối tượng lại có yêu cầu vận hành riêng: lưu trữ bền vững, sao lưu, phục hồi, nâng cấp, bảo mật, replication và quản lý dung lượng.

Kubernetes có thể chạy các thành phần dữ liệu dưới dạng StatefulSet, PersistentVolumeClaim và Operator. Tuy nhiên, việc một database chạy được trong Pod không có nghĩa nhóm ứng dụng đã có đủ năng lực vận hành database ở production. Một lựa chọn khác là dùng **dịch vụ dữ liệu được quản lý bên ngoài (managed data service)**: nhà cung cấp vận hành hạ tầng và nhiều công việc quản trị của database hoặc dịch vụ dữ liệu, còn ứng dụng trong cluster kết nối qua endpoint mạng.

Ví dụ thường gặp gồm database quan hệ được quản lý, dịch vụ database tương thích PostgreSQL/MySQL, cache Redis được quản lý, message streaming, document database và object storage. “Bên ngoài” ở đây có nghĩa vòng đời dữ liệu được quản lý ngoài workload Kubernetes; dịch vụ vẫn có thể nằm trong cùng cloud, cùng VPC hoặc kết nối riêng với cluster.

Quyết định nên dùng dịch vụ được quản lý cần dựa trên yêu cầu ứng dụng, năng lực đội ngũ, mục tiêu độ tin cậy, bảo mật, mạng và tổng chi phí. Không có một lựa chọn phù hợp cho mọi hệ thống: có workload nên dùng managed database, có workload cần tự vận hành vì yêu cầu kỹ thuật hoặc môi trường đặc thù, và có kiến trúc kết hợp cả hai.

## Phân biệt trách nhiệm giữa Kubernetes và dịch vụ dữ liệu

Khi ứng dụng chạy trong Kubernetes nhưng database nằm ở dịch vụ managed bên ngoài, hai phía có ranh giới trách nhiệm riêng:

| Thành phần | Trách nhiệm chính |
|---|---|
| Kubernetes cluster | Chạy API/worker, scheduling, autoscaling, rollout, quản lý cấu hình kết nối và chính sách mạng của workload |
| Nhà cung cấp dịch vụ dữ liệu | Vận hành hạ tầng database, lưu trữ, replication, failover, patching và các tính năng managed theo gói dịch vụ |
| Đội ứng dụng | Thiết kế schema, migration, query, transaction, connection pool, xử lý lỗi, phân quyền dữ liệu và kiểm tra tính đúng đắn của ứng dụng |
| Đội nền tảng/SRE | Thiết kế kết nối mạng, identity, secret, quan sát hệ thống, cảnh báo, quy trình triển khai và phối hợp sự cố giữa hai môi trường |

Phạm vi nhà cung cấp thực hiện khác nhau theo sản phẩm và gói dịch vụ. Một dịch vụ có thể tự động sao lưu và vá hạ tầng nhưng vẫn yêu cầu khách hàng cấu hình lịch retention, vùng dự phòng, cửa sổ bảo trì hoặc kiểm tra phục hồi. “Managed” không đồng nghĩa nhà cung cấp chịu trách nhiệm mọi vấn đề về dữ liệu và ứng dụng.

Kubernetes vẫn quản lý vòng đời của Pod và cấu hình kết nối. Nó không tự quản lý schema, transaction, backup hay failover của một database nằm ngoài cluster. Nếu database ngừng hoạt động, Deployment có thể tiếp tục chạy nhưng request cần dữ liệu sẽ thất bại hoặc bị chậm; ứng dụng phải có timeout, retry và trạng thái readiness phù hợp.

## Khi nào nên ưu tiên dịch vụ dữ liệu được quản lý?

### Database là thành phần quan trọng và cần độ sẵn sàng cao

Với hệ thống production có giao dịch quan trọng, downtime hoặc mất dữ liệu gây ảnh hưởng lớn, dịch vụ managed có thể cung cấp các năng lực như multi-zone, replica, failover, backup tự động, point-in-time recovery, giám sát và quy trình bảo trì đã được chuẩn hóa. Đây là lợi thế khi đội ngũ chưa muốn tự xây dựng và vận hành toàn bộ các cơ chế đó trong cluster.

Ví dụ, một dịch vụ đặt hàng chạy nhiều replica trên Kubernetes có thể kết nối đến database quan hệ managed với cấu hình high availability. Khi một Pod API bị thay thế, dữ liệu đơn hàng vẫn nằm trong dịch vụ database độc lập với vòng đời Pod. Khi node Kubernetes gặp sự cố, workload có thể được lập lịch sang node khác mà không phải mang theo volume database cục bộ.

Tuy vậy, cần kiểm tra chính xác mục tiêu RPO/RTO, vùng dự phòng, loại failover, khả năng phục hồi và giới hạn của gói dịch vụ. Một endpoint có tên “high availability” không tự chứng minh rằng mọi lỗi đều không gây gián đoạn hoặc không mất dữ liệu.

### Đội ngũ chưa có năng lực vận hành database chuyên sâu

Vận hành database production cần kỹ năng về backup/restore, replication, nâng cấp phiên bản, tối ưu query, dung lượng, storage, bảo mật, failover và xử lý sự cố. Nếu nhóm chỉ có năng lực quản lý ứng dụng Kubernetes, tự chạy database có thể tạo ra một hệ thống mà không ai chịu trách nhiệm đầy đủ cho dữ liệu.

Managed service giúp giảm khối lượng công việc hạ tầng và công việc lặp lại. Đội ngũ có thể tập trung vào schema, mô hình dữ liệu, transaction và hiệu năng truy vấn. Đây thường là lý do thực tế để chọn dịch vụ managed, nhất là khi database không phải năng lực khác biệt cốt lõi của sản phẩm.

### Cần backup, phục hồi và bảo trì có quy trình

Database quan trọng cần chính sách backup, retention, mã hóa bản sao, kiểm soát quyền xóa, khả năng phục hồi theo thời điểm và kiểm tra restore định kỳ. Dịch vụ managed có thể tích hợp các khả năng này và giảm công sức vận hành backup infrastructure.

Managed backup chỉ có giá trị khi đáp ứng yêu cầu phục hồi thực tế. Cần biết bản sao được lưu ở đâu, retention bao lâu, có thể khôi phục sang vùng khác không, ai được phép xóa backup, thời gian restore dự kiến và dữ liệu nào được bao gồm. Nhóm vẫn phải thực hiện restore drill để xác minh dữ liệu có thể sử dụng sau khi phục hồi.

### Cần mở rộng theo tải mà không tự quản lý cụm dữ liệu

Managed database hoặc cache có thể cung cấp khả năng tăng CPU, bộ nhớ, dung lượng, read replica hoặc throughput theo các mức dịch vụ. Một số sản phẩm hỗ trợ tự động điều chỉnh tài nguyên; một số yêu cầu đổi cấu hình hoặc chuyển sang tier khác. Cần đọc giới hạn thực tế về connection, IOPS, dung lượng, replica và tốc độ scale.

Nếu tải ứng dụng biến động theo thời gian, việc tách database ra khỏi cluster giúp API Pod scale độc lập với database. Nhưng autoscaling Pod không đồng nghĩa database có thể chịu số kết nối tăng không giới hạn. Connection pool ở mỗi Pod phải được tính theo tổng số replica và giới hạn kết nối của dịch vụ dữ liệu.

### Có yêu cầu bảo mật hoặc tuân thủ cần năng lực chuyên biệt

Một số managed service cung cấp mã hóa at-rest, TLS, private endpoint, tích hợp IAM, audit log, quản lý khóa và kiểm soát truy cập theo mạng. Những tính năng này có thể giúp đáp ứng yêu cầu bảo mật nếu được cấu hình và vận hành đúng.

Không nên mặc định managed service tự động đáp ứng mọi quy định. Cần xác minh vị trí lưu trữ dữ liệu, phạm vi xử lý của nhà cung cấp, quyền truy cập của nhân viên vận hành, thời hạn lưu log, cơ chế xóa dữ liệu và các điều khoản hợp đồng. Trách nhiệm tuân thủ thường được chia sẻ giữa nhà cung cấp và khách hàng.

### Cần tách vòng đời ứng dụng khỏi vòng đời dữ liệu

Deployment thường được rollout nhiều lần trong ngày; database có thể cần nâng cấp thận trọng hơn, migration theo giai đoạn và chính sách backup riêng. Đưa database ra managed service giúp Pod API được tạo mới, scale hoặc rollback mà không vô tình xóa database cùng workload.

Sự tách biệt này đặc biệt hữu ích khi nhiều ứng dụng cùng sử dụng một nguồn dữ liệu, hoặc khi database tồn tại lâu hơn một phiên bản ứng dụng. Tuy nhiên, nó cũng đòi hỏi quản lý tương thích schema và migration giữa các phiên bản ứng dụng.

## Khi nào nên tự vận hành stateful workload trong Kubernetes?

Managed service không phải lúc nào cũng là lựa chọn tốt hơn. Tự vận hành database hoặc hệ thống dữ liệu trong cluster có thể phù hợp khi:

- **Môi trường không có kết nối ra dịch vụ bên ngoài:** hệ thống ở edge, nhà máy, mạng cô lập hoặc môi trường on-premises không thể phụ thuộc vào dịch vụ cloud bên ngoài.
- **Cần độ trễ rất thấp hoặc dữ liệu phải nằm sát workload:** workload có thể cần local NVMe, thiết bị chuyên dụng hoặc đường truyền nội bộ được kiểm soát.
- **Cần cấu hình đặc thù:** database dùng extension, plugin, phiên bản hoặc tham số mà managed service không hỗ trợ.
- **Có yêu cầu kiểm soát toàn bộ hạ tầng:** tổ chức cần tự quản lý khóa, vị trí dữ liệu, quy trình nâng cấp hoặc chính sách lưu trữ theo tiêu chuẩn nội bộ.
- **Đã có đội ngũ và nền tảng vận hành trưởng thành:** nhóm có kinh nghiệm database, quy trình backup/restore, giám sát, trực sự cố, kiểm thử failover và kế hoạch nâng cấp.
- **Tổng chi phí managed service không hợp lý:** tải ổn định, quy mô lớn hoặc mô hình cấp phép khiến tự vận hành có lợi hơn sau khi tính đầy đủ nhân lực và hạ tầng.

Nếu tự vận hành, cần thiết kế StatefulSet hoặc Operator, PV/PVC, topology, replication, backup, nâng cấp, bảo mật, failover và quy trình phục hồi. StatefulSet chỉ quản lý danh tính và vòng đời Pod; nó không tự cung cấp replication database hoặc bảo đảm dữ liệu không mất khi node/zone gặp sự cố.

## So sánh managed data service và tự vận hành trong cluster

| Tiêu chí | Managed data service bên ngoài | Tự vận hành trong Kubernetes |
|---|---|---|
| Vận hành hạ tầng | Nhà cung cấp xử lý phần lớn công việc nền tảng theo gói dịch vụ | Đội ngũ chịu trách nhiệm cluster, storage và database |
| Backup và phục hồi | Có thể có backup/PITR tích hợp; cần kiểm tra cấu hình và giới hạn | Tự triển khai, lưu giữ, bảo vệ và thử phục hồi |
| HA và failover | Có thể có replica/failover managed; phụ thuộc tier và vùng | Tự thiết kế replication, quorum, failover và topology |
| Tùy biến | Bị giới hạn bởi engine, phiên bản và tính năng được cung cấp | Kiểm soát cấu hình sâu hơn, nhưng phải tự kiểm thử và bảo trì |
| Kết nối | Phụ thuộc DNS, mạng riêng, firewall và endpoint bên ngoài | Có thể dùng mạng nội bộ cluster, nhưng vẫn phụ thuộc storage/network |
| Mở rộng | Theo tier, giới hạn và API của nhà cung cấp | Theo tài nguyên cluster, storage và khả năng database/operator |
| Chi phí | Phí dịch vụ, storage, I/O, backup, network và egress | Hạ tầng, license, nhân lực vận hành, trực sự cố và chi phí cơ hội |
| Tính di động | Có thể phụ thuộc API, tính năng và định dạng backup của nhà cung cấp | Có thể chủ động hơn nhưng vẫn phụ thuộc engine, operator và storage |
| Trách nhiệm dữ liệu | Chia sẻ giữa nhà cung cấp và khách hàng | Chủ yếu do tổ chức tự chịu trách nhiệm |

Điểm khác biệt không chỉ nằm ở giá máy chủ. Cần so sánh tổng chi phí sở hữu (TCO), bao gồm thời gian kỹ sư, thời gian gián đoạn, backup, kiểm thử phục hồi, nâng cấp và chi phí chuyển dữ liệu.

## Ma trận nhận diện nhanh theo loại workload

| Workload | Lựa chọn thường đáng cân nhắc | Lý do cần đánh giá |
|---|---|---|
| Database giao dịch chính của sản phẩm | Managed relational database | Cần backup, HA, bảo trì và khả năng phục hồi có kiểm soát |
| Cache dùng chung giữa nhiều replica | Managed cache hoặc cache cluster có Operator | Cần xác định dữ liệu có thể tái tạo hay không, persistence và failover |
| Message broker/event streaming quan trọng | Managed messaging/streaming nếu phù hợp | Cần durability, retention, replication, partition và vận hành consumer lag |
| Database phục vụ edge/air-gapped | Tự vận hành tại chỗ | Không thể phụ thuộc kết nối đến nhà cung cấp bên ngoài |
| Database cần extension hoặc cấu hình riêng | Tự vận hành hoặc managed service có hỗ trợ đầy đủ | Phải xác minh tương thích engine và quyền tùy biến |
| Kho file/object lớn | Managed object storage thường đáng cân nhắc | Cần durability, lifecycle, replication và truy cập qua API |
| Database dùng trong môi trường dev/test ngắn hạn | Container tạm thời hoặc dịch vụ managed chi phí thấp | Có thể ưu tiên tốc độ tạo môi trường và khả năng xóa dữ liệu |

Đây là điểm khởi đầu để đánh giá, không phải quy tắc cố định. Ví dụ, cache không phải lúc nào cũng có thể xem là dữ liệu tạm: nếu hệ thống dùng Redis cho queue, session hoặc dữ liệu cần phục hồi, yêu cầu durability và backup có thể rất khác cache có thể tái tạo.

## Đánh giá mạng và vị trí dữ liệu

Khi database ở ngoài cluster, kết nối mạng trở thành một phần của đường xử lý request. Cần đánh giá:

- **Độ trễ:** database có nằm cùng region hoặc gần cluster không? Một request thực hiện nhiều query tuần tự có thể cộng dồn độ trễ mạng.
- **Băng thông và throughput:** tải batch, replication hoặc truy vấn lớn có thể tiêu thụ nhiều băng thông.
- **Độ sẵn sàng đường truyền:** private endpoint, VPC/VNet peering, VPN hoặc kết nối chuyên dụng có phụ thuộc gateway hay tuyến mạng đơn lẻ không?
- **DNS và failover:** hostname của dịch vụ có thể trỏ sang địa chỉ mới sau failover; client và connection pool cần xử lý DNS TTL và kết nối cũ.
- **Chi phí truyền dữ liệu:** traffic liên vùng hoặc egress có thể tạo chi phí đáng kể.
- **Firewall và NetworkPolicy:** cần cho phép đúng đích, cổng và giao thức; không mở egress rộng hơn nhu cầu.

Với database production, thường nên ưu tiên private connectivity khi nền tảng hỗ trợ. Kết nối riêng giảm việc phơi bày endpoint trên Internet, nhưng vẫn cần TLS, xác thực và kiểm soát quyền. Private endpoint không thay thế bảo vệ ở tầng ứng dụng.

Một request có thể đi theo luồng:

```mermaid
flowchart TD
    A[Client request] --> B[API Pod trong Kubernetes]
    B --> C[Connection pool và TLS]
    C --> D[Private DNS / Private endpoint]
    D --> E[Managed database service]
    E --> F[Storage, replication và backup do provider quản lý]
    B --> G[Metrics, logs và traces]
    E --> H[Metrics, audit và service events]
```

Nếu cluster và database nằm ở các vùng địa lý khác nhau, cần kiểm tra cả độ trễ bình thường lẫn đường failover. Chuyển database sang region khác có thể thay đổi endpoint và thời gian phản hồi; ứng dụng cần xử lý kết nối bị ngắt trong quá trình chuyển đổi.

## Kết nối từ Kubernetes đến dịch vụ dữ liệu managed

Ứng dụng nên nhận hostname, port và tên database qua cấu hình. Credential hoặc token phải được lấy từ cơ chế quản lý bí mật phù hợp. Ví dụ Deployment đọc endpoint từ ConfigMap và mật khẩu từ Secret:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-db-config
  namespace: production
data:
  DB_HOST: db-prod.example.net
  DB_PORT: "5432"
  DB_NAME: orders
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          envFrom:
            - configMapRef:
                name: orders-db-config
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-credentials
                  key: password
```

Tên miền và port trong ví dụ là giá trị minh họa. Trong production, endpoint phải lấy từ cấu hình thực của nhà cung cấp và Secret phải được tạo, xoay vòng và phân quyền qua quy trình an toàn. Không ghi mật khẩu trực tiếp trong manifest, Docker image, command line hoặc log.

Nếu nền tảng hỗ trợ workload identity hoặc IAM authentication, có thể liên kết danh tính của ServiceAccount trong Pod với danh tính cloud để lấy token truy cập thay cho mật khẩu tĩnh. Cách triển khai phụ thuộc cơ chế liên kết danh tính/OIDC của nền tảng và database engine. Dù dùng token hay Secret, cần giới hạn quyền theo ứng dụng, database và vai trò cần thiết.

Một Service `ExternalName` có thể tạo bí danh DNS cho hostname bên ngoài:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-db
  namespace: production
spec:
  type: ExternalName
  externalName: db-prod.example.net
```

Client có thể tra cứu `orders-db.production.svc.cluster.local` và nhận CNAME đến hostname ngoài. Cơ chế này chỉ tạo bí danh DNS: nó không proxy lưu lượng, không cung cấp health check, không tạo ClusterIP và không áp đặt chính sách firewall. Với TLS xác minh hostname, client cần dùng server name phù hợp với chứng thư của database; bí danh DNS không tự làm chứng thư của hostname gốc hợp lệ cho tên bí danh. Trong nhiều trường hợp, cấu hình trực tiếp endpoint chính thức của nhà cung cấp sẽ rõ ràng hơn.

## Bảo vệ kết nối và dữ liệu

Kết nối đến managed service vẫn cần được bảo vệ ở nhiều lớp:

1. **Mạng:** ưu tiên private endpoint khi phù hợp; giới hạn nguồn kết nối theo subnet, security group, firewall hoặc NetworkPolicy.
2. **Mã hóa:** bật TLS và xác minh chứng thư máy chủ; không tắt xác minh chỉ để xử lý lỗi chứng thư.
3. **Danh tính:** dùng IAM/workload identity hoặc credential riêng cho từng ứng dụng; tránh dùng chung tài khoản quản trị.
4. **Quyền dữ liệu:** cấp quyền tối thiểu cho schema, bảng, collection hoặc topic mà ứng dụng cần.
5. **Bí mật:** lưu credential trong Secret hoặc secret manager; giới hạn RBAC, mã hóa at rest và xoay vòng.
6. **Kiểm toán:** bật audit log phù hợp và theo dõi thao tác quản trị, truy cập dữ liệu quan trọng.

NetworkPolicy có thể giới hạn Pod chỉ được gửi egress đến các đích được phép nếu CNI hỗ trợ chính sách egress. Khi dùng FQDN endpoint, NetworkPolicy chuẩn không phải lúc nào cũng hỗ trợ lọc theo tên miền; có thể cần policy theo IP/CIDR, firewall của cloud hoặc giải pháp CNI có tính năng FQDN-aware. Cần tính đến IP thay đổi sau failover để tránh cấu hình quá cứng.

## Xử lý lỗi kết nối và failover

Database managed vẫn có thể bảo trì, failover, giới hạn kết nối hoặc gặp sự cố mạng. Ứng dụng phải coi kết nối database là tài nguyên có thể mất và được khôi phục.

- **Timeout:** đặt timeout cho kết nối và query; tránh để request chờ vô hạn.
- **Retry có giới hạn:** dùng exponential backoff và jitter cho lỗi tạm thời; chỉ retry thao tác an toàn hoặc có cơ chế idempotency.
- **Connection pool:** giới hạn số kết nối trên mỗi Pod. Tổng kết nối xấp xỉ số replica nhân số connection tối đa mỗi Pod; cần cộng cả worker, migration job và công cụ quản trị.
- **DNS refresh:** xử lý hostname có thể đổi địa chỉ sau failover; kiểm tra cách driver và connection pool phân giải DNS.
- **Graceful degradation:** quyết định request nào có thể trả lỗi tạm thời, đưa vào hàng đợi hoặc phục vụ dữ liệu cache khi database không sẵn sàng.
- **Readiness:** có thể đánh dấu Pod chưa sẵn sàng nếu không thể phục vụ chức năng cốt lõi, nhưng cần tránh làm toàn bộ replica mất khỏi Service chỉ vì một dependency phụ trợ tạm thời.
- **Liveness:** không nên dùng liveness probe để restart liên tục chỉ vì database bên ngoài đang gián đoạn; điều đó có thể tạo thêm tải và làm chậm phục hồi.

Khi provider thực hiện failover, một số kết nối đang mở có thể bị ngắt. Client thường cần mở kết nối mới và xử lý transaction chưa rõ kết quả. Với thao tác ghi, không nên retry mù quáng nếu không biết transaction trước đã commit hay chưa; dùng idempotency key, transaction ID hoặc cơ chế đối soát nghiệp vụ khi cần.

## Backup, phục hồi và mục tiêu dữ liệu

Khi chọn managed service, hãy xác định rõ các chỉ số và cơ chế sau:

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| RPO (Recovery Point Objective) | Có thể chấp nhận mất tối đa bao nhiêu dữ liệu khi khôi phục? |
| RTO (Recovery Time Objective) | Dịch vụ phải phục hồi trong bao lâu sau sự cố? |
| Backup retention | Bản backup được giữ bao lâu và có đáp ứng yêu cầu pháp lý/nghiệp vụ không? |
| Point-in-time recovery | Có thể phục hồi đến thời điểm nào và trong cửa sổ bao lâu? |
| Cross-region recovery | Có bản sao ở region khác không, replication bất đồng bộ có độ trễ bao nhiêu? |
| Restore permissions | Ai có quyền xóa backup hoặc khởi tạo restore? |
| Restore testing | Lần gần nhất đã khôi phục thử và xác minh dữ liệu là khi nào? |

Replication và backup giải quyết các mục tiêu khác nhau. Replication giúp duy trì bản sao phục vụ failover nhưng có thể sao chép cả thao tác xóa hoặc dữ liệu hỏng. Backup cung cấp điểm khôi phục lịch sử, nhưng cần thời gian để restore. Một thiết kế có thể cần cả hai.

Nhà cung cấp có thể quản lý backup infrastructure, nhưng đội ứng dụng vẫn cần xác minh tính nhất quán nghiệp vụ, dữ liệu liên quan và khả năng chạy ứng dụng sau restore. Nên có bài diễn tập phục hồi theo kịch bản mất credential, xóa nhầm dữ liệu, lỗi vùng hoặc hỏng dữ liệu logic.

## Tính tổng chi phí và nguy cơ phụ thuộc nhà cung cấp

Managed service thường có phí theo compute tier, dung lượng, IOPS, số request, backup, replica, network và mức hỗ trợ. Cần cộng cả chi phí kết nối liên vùng hoặc egress nếu ứng dụng và database nằm khác region. So sánh với tự vận hành phải tính cả nhân lực trực ca, nâng cấp, backup, giám sát, thời gian xử lý sự cố và phần hạ tầng dự phòng.

Ngoài chi phí trực tiếp, cần đánh giá **vendor lock-in**:

- Dịch vụ có dùng engine chuẩn và giao thức tương thích hay API độc quyền?
- Có thể export dữ liệu ở định dạng phổ biến không?
- Backup có thể restore sang một nền tảng khác hay chỉ dùng được trong cùng nhà cung cấp?
- Có phụ thuộc tính năng như stored procedure, extension, IAM hoặc replication độc quyền không?
- Thời gian và chi phí chuyển dữ liệu ra ngoài là bao nhiêu?
- Có kế hoạch kiểm thử chuyển đổi và quay lui không?

Không cần tránh mọi tính năng riêng của nhà cung cấp. Nếu tính năng đó tạo giá trị lớn, tổ chức có thể chấp nhận phụ thuộc. Điều quan trọng là phải hiểu chi phí thoát và lưu trữ dữ liệu có thể di chuyển trước khi hệ thống trở nên khó thay đổi.

## Quy trình đánh giá trước khi chọn managed service

Một quy trình đánh giá có thể triển khai theo các bước:

1. **Phân loại dữ liệu:** xác định dữ liệu giao dịch, cache, sự kiện, file hay dữ liệu phân tích; phân loại độ nhạy và vòng đời lưu trữ.
2. **Xác định SLO dữ liệu:** đặt yêu cầu latency, throughput, availability, RPO, RTO, retention và dung lượng.
3. **Đánh giá năng lực đội ngũ:** xác định ai trực sự cố, ai vá phiên bản, ai kiểm tra backup và ai chịu trách nhiệm database.
4. **So sánh mô hình:** managed, tự vận hành trong Kubernetes hoặc hybrid; lập bảng trách nhiệm và rủi ro cho từng mô hình.
5. **Kiểm tra mạng:** đo latency từ Pod đến endpoint, thử failover DNS, xác minh private connectivity và chi phí truyền dữ liệu.
6. **Thử tải:** kiểm tra query latency, connection limits, throughput, connection pool và hành vi khi đạt quota.
7. **Thử phục hồi:** tạo backup, restore sang môi trường kiểm thử, đo thời gian và xác minh tính toàn vẹn dữ liệu.
8. **Rà soát bảo mật:** xác minh IAM, TLS, private access, Secret rotation, audit log và phân quyền.
9. **Lập kế hoạch thoát:** xác định cách export dữ liệu, chuyển schema, đồng bộ thay đổi và chuyển traffic sang đích mới.

## Ví dụ kiến trúc: API trong Kubernetes, database managed

Một ứng dụng đơn hàng có thể triển khai API và worker dưới dạng Deployment, trong khi database quan hệ được vận hành bởi dịch vụ managed. Cache hoặc message broker có thể dùng managed service nếu yêu cầu durability và khả năng vận hành phù hợp.

```mermaid
flowchart LR
    U[Client] --> I[Ingress / Gateway]
    I --> A[Orders API Deployment]
    A --> D[(Managed relational database)]
    A --> C[(Managed cache)]
    A --> Q[Managed message broker]
    Q --> W[Orders worker Deployment]
    W --> D
    D --> B[Provider backup / replicas]
```

Trong mô hình này, API và worker có thể scale độc lập. Database có vòng đời, backup và failover riêng. Nhóm vận hành cần giám sát cả hai phía: số replica và lỗi Pod trong cluster; connection count, query latency, storage, replication lag và sự kiện bảo trì của database. Autoscaling API phải tính đến khả năng xử lý của database để không đẩy quá nhiều kết nối hoặc query vào một dịch vụ có giới hạn.

Nếu database là nguồn dữ liệu chính, cache phải được xem là lớp tăng tốc và có chính sách invalidation rõ ràng. Không nên để cache trở thành nguồn dữ liệu duy nhất nếu hệ thống không có cơ chế durability phù hợp. Message broker cũng cần retention, acknowledgment, retry và dead-letter policy; dùng managed broker không thay thế việc thiết kế xử lý message lặp hoặc không theo thứ tự.

## Những dấu hiệu cho thấy lựa chọn managed chưa phù hợp

Sau khi triển khai, cần xem lại quyết định nếu xuất hiện các dấu hiệu:

- Độ trễ mạng đến database chiếm phần lớn thời gian request và không thể giảm bằng placement hoặc private connectivity.
- Chi phí tăng nhanh theo I/O, connection, backup hoặc egress vượt dự toán.
- Dịch vụ không hỗ trợ extension, phiên bản, giao thức hoặc tính năng nhất quán mà ứng dụng cần.
- Hạn mức connection, storage, throughput hoặc quota thường xuyên cản trở tải thực tế.
- Yêu cầu lưu trú dữ liệu, quyền kiểm soát khóa hoặc chính sách nội bộ không được đáp ứng.
- Quy trình restore hoặc chuyển vùng không đạt RPO/RTO đã đặt ra.
- Đội ngũ không có quyền quan sát hoặc khả năng phối hợp với nhà cung cấp khi xảy ra sự cố.

Các dấu hiệu này không nhất thiết buộc phải chuyển sang tự vận hành. Có thể đổi tier, đặt database gần cluster hơn, điều chỉnh connection pool, dùng read replica, thay đổi query hoặc bổ sung cache. Chỉ nên thay đổi mô hình sau khi đo được nguyên nhân và so sánh chi phí, rủi ro của phương án thay thế.

## Câu hỏi tự kiểm tra trước khi ra quyết định

- Dữ liệu có cần tồn tại độc lập với vòng đời Pod và cluster không?
- Đội ngũ có người chịu trách nhiệm backup, restore, nâng cấp và failover database không?
- Managed service có đáp ứng RPO, RTO, latency và yêu cầu vị trí dữ liệu không?
- Kết nối từ Kubernetes đến endpoint có an toàn, ổn định và đủ nhanh không?
- Tổng số connection từ mọi replica có nằm trong giới hạn dịch vụ không?
- Khi database failover hoặc DNS đổi địa chỉ, ứng dụng có khôi phục kết nối an toàn không?
- Ai chịu trách nhiệm schema migration, quyền dữ liệu, audit và kiểm thử restore?
- Chi phí ước tính đã tính cả storage, I/O, backup, network, hỗ trợ và chi phí nhân lực chưa?
- Có thể export và phục hồi dữ liệu sang môi trường khác nếu cần không?

Nên chọn dịch vụ dữ liệu được quản lý bên ngoài khi nó giúp đáp ứng tốt hơn yêu cầu độ tin cậy, backup, bảo mật và năng lực vận hành so với việc tự quản lý trong cluster, đồng thời mạng, chi phí và giới hạn dịch vụ vẫn phù hợp. Khi tự vận hành, tổ chức cần có năng lực và quy trình chịu trách nhiệm cho toàn bộ vòng đời dữ liệu. Trong cả hai trường hợp, workload Kubernetes phải xử lý kết nối có thể gián đoạn, bảo vệ credential và phối hợp scale ứng dụng với khả năng phục vụ của hệ thống dữ liệu.
