# Phân biệt nhân bản workload với nhân bản dữ liệu

Khi một ứng dụng cần phục vụ nhiều yêu cầu hoặc chịu lỗi tốt hơn, đội ngũ thường tăng số replica trong Kubernetes. Tuy nhiên, tăng số Pod chỉ nhân bản các tiến trình ứng dụng. Nó không tự tạo thêm bản sao của dữ liệu nghiệp vụ mà các tiến trình đó đọc và ghi.

Một Deployment có năm replica có thể chạy năm Pod cùng image, nhưng mỗi Pod vẫn có bộ nhớ và filesystem riêng. Nếu cả năm Pod kết nối đến cùng một database, dữ liệu được chia sẻ thông qua database đó; Kubernetes không tự sao chép các bản ghi giữa năm Pod. Ngược lại, một StatefulSet có thể tạo PVC riêng cho từng Pod, nhưng mỗi PVC là một vùng lưu trữ riêng và nội dung của chúng cũng không tự đồng bộ với nhau.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, phân biệt hai loại nhân bản giúp người học thiết kế ứng dụng stateful, chọn đúng controller và storage, tránh hiểu nhầm rằng nhiều replica đồng nghĩa với dữ liệu có nhiều bản sao, đồng thời xác định rõ cơ chế bảo vệ dữ liệu và failover.

## 1. Hai câu hỏi khác nhau: có bao nhiêu tiến trình và có bao nhiêu bản sao dữ liệu?

**Nhân bản workload** là tạo thêm các instance của ứng dụng để xử lý công việc song song, phân tán tải hoặc duy trì số lượng tiến trình mong muốn. Trong Kubernetes, Deployment, ReplicaSet, StatefulSet và DaemonSet quản lý số Pod theo các quy tắc khác nhau.

**Nhân bản dữ liệu** là tạo và duy trì nhiều bản sao của cùng một tập dữ liệu ở các vị trí hoặc node khác nhau. Việc này thường do database engine, distributed storage, ứng dụng hoặc hệ thống replication chuyên dụng thực hiện.

Hai mục tiêu có thể phối hợp nhưng không thay thế nhau:

- Nhiều Pod có thể cùng truy cập một database duy nhất.
- Một database có thể có nhiều bản sao dữ liệu dù chỉ có một Pod ứng dụng truy cập.
- Nhiều Pod có thể dùng các PVC riêng, mỗi PVC chứa dữ liệu khác nhau.
- Một workload có thể vừa được nhân bản để phục vụ tải, vừa kết nối đến một database có replication riêng.

~~~mermaid
flowchart TD
    U["Client requests"] --> S["Kubernetes Service"]
    S --> A1["Application Pod 1"]
    S --> A2["Application Pod 2"]
    S --> A3["Application Pod 3"]
    A1 --> DB["Database primary"]
    A2 --> DB
    A3 --> DB
    DB --> R1["Data replica 1"]
    DB --> R2["Data replica 2"]
~~~

Sơ đồ trên có ba Pod ứng dụng nhưng chỉ một điểm ghi dữ liệu chính. Hai bản sao dữ liệu được database quản lý riêng. Kubernetes Service phân phối kết nối đến Pod ứng dụng; database replication đồng bộ dữ liệu giữa các database member. Mỗi lớp có trách nhiệm và cơ chế phục hồi khác nhau.

## 2. Kubernetes replica quản lý số Pod, không sao chép trạng thái nghiệp vụ

### 2.1. Deployment và ReplicaSet

Deployment mô tả Pod template và số replica mong muốn. Deployment controller quản lý ReplicaSet; ReplicaSet tạo hoặc xóa Pod để đưa số lượng thực tế về gần trạng thái mong muốn.

Ví dụ Deployment có ba replica:

~~~yaml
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
          image: example/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
~~~

Kubernetes cố gắng duy trì ba Pod từ cùng Pod template. Khi một Pod bị xóa, ReplicaSet có thể tạo Pod mới. Khi số replica tăng từ ba lên năm, hai Pod mới được tạo để xử lý thêm yêu cầu.

Những điều được nhân bản:

- Container image và cấu hình trong Pod template.
- Tiến trình ứng dụng được khởi chạy trong từng Pod.
- Tài nguyên runtime riêng như bộ nhớ tiến trình và writable layer của container.
- Các kết nối mà từng instance ứng dụng tự thiết lập.

Những điều không tự được nhân bản:

- Nội dung database mà Pod truy cập.
- File upload chỉ được ghi trong filesystem cục bộ của một Pod.
- Session nằm trong bộ nhớ của một instance.
- Hàng đợi hoặc checkpoint nếu không có hệ thống chia sẻ.
- Các giao dịch đang xử lý hoặc trạng thái nghiệp vụ chưa được ghi vào hệ thống dữ liệu chung.

Nếu Pod 1 xử lý một đơn hàng và lưu trạng thái vào database dùng chung, Pod 2 có thể đọc trạng thái đó vì cả hai cùng truy cập database. Sự chia sẻ đến từ database, không phải do Deployment sao chép dữ liệu từ Pod 1 sang Pod 2.

### 2.2. Service phân phối traffic, không sao chép dữ liệu

Service cung cấp điểm truy cập ổn định cho một nhóm Pod. Khi số replica thay đổi, EndpointSlice được cập nhật để phản ánh các endpoint phù hợp. Dataplane phân phối kết nối đến backend theo cơ chế của cluster.

Service không:

- Đồng bộ file giữa các Pod.
- Sao chép session hoặc cache.
- Chuyển transaction chưa hoàn tất từ Pod này sang Pod khác.
- Bảo đảm mọi Pod có cùng trạng thái bộ nhớ.
- Tạo bản sao database khi số endpoint tăng.

Nếu ứng dụng lưu session trong RAM cục bộ, client có thể được chuyển sang Pod khác và không tìm thấy session. Thiết kế phổ biến là đưa session vào Redis, database hoặc một kho trạng thái dùng chung; hoặc dùng token stateless nếu phù hợp với yêu cầu bảo mật và nghiệp vụ.

## 3. Nhân bản dữ liệu cần một cơ chế riêng

Có nhiều cách nhân bản dữ liệu, mỗi cách có mục tiêu và trade-off khác nhau.

### 3.1. Database replication

Database engine có thể sao chép log hoặc thay đổi dữ liệu từ primary sang một hay nhiều replica. Cơ chế cụ thể tùy database:

- **Primary-replica:** primary nhận ghi và truyền thay đổi đến replica; replica thường phục vụ đọc hoặc sẵn sàng được promote khi failover.
- **Synchronous replication:** thao tác ghi chỉ được xác nhận sau khi đạt điều kiện đồng bộ đã cấu hình. Cách này có thể giảm lượng dữ liệu mất khi failover nhưng tăng latency và phụ thuộc khả năng phản hồi của replica.
- **Asynchronous replication:** primary xác nhận ghi trước khi replica nhận đủ thay đổi. Latency ghi thấp hơn trong nhiều trường hợp, nhưng replica có thể bị lag và mất một phần dữ liệu mới nhất khi primary hỏng.
- **Quorum hoặc consensus-based replication:** một nhóm member cần đạt quorum để xác nhận thay đổi hoặc bầu leader. Cơ chế này hỗ trợ nhất quán và failover theo thuật toán của hệ thống, nhưng vẫn có đánh đổi về availability và latency.

Kubernetes không tự hiểu giao thức replication của database. Nó có thể chạy các Pod database và cung cấp network/storage primitives; database operator hoặc database engine phải quản lý membership, replication, election, recovery và consistency.

### 3.2. Replication ở tầng storage

Một số storage backend có thể nhân bản block hoặc file giữa nhiều node, zone hoặc thiết bị. CSI driver giúp Kubernetes kết nối với backend, nhưng khả năng replication và consistency do storage system quyết định.

Ví dụ một volume có thể có nhiều bản sao block bên dưới. Pod vẫn chỉ nhìn thấy một volume logic. Khi một node hoặc ổ đĩa hỏng, storage backend có thể phục vụ dữ liệu từ bản sao khác nếu hệ thống được cấu hình và còn đủ member.

Điều này khác với việc tạo hai PVC riêng. Hai PVC độc lập không tự chứa cùng nội dung chỉ vì cùng StorageClass hoặc cùng dung lượng.

### 3.3. Replication ở tầng ứng dụng

Ứng dụng có thể sao chép dữ liệu hoặc sự kiện đến các dịch vụ khác. Ví dụ:

- Service ghi sự kiện vào message broker và consumer cập nhật read model.
- Một ứng dụng đồng bộ file lên object storage ở nhiều vùng.
- Các node lưu bản sao dữ liệu theo giao thức phân tán do ứng dụng triển khai.
- Một hệ thống event sourcing lưu log sự kiện và tái dựng trạng thái từ log.

Khi ứng dụng tự quản lý replication, cần thiết kế idempotency, ordering, retry, conflict resolution và recovery. Việc tăng Pod consumer cũng có thể thay đổi tốc độ xử lý sự kiện, nhưng không tự bảo đảm sự kiện được xử lý đúng một lần.

## 4. Shared storage khác data replication

Một hiểu lầm phổ biến là nhiều Pod mount cùng PVC thì dữ liệu đã được nhân bản. Thực tế, đây thường là **chia sẻ cùng một vùng dữ liệu**.

~~~mermaid
flowchart TD
    P1["Application Pod 1"] --> V["Shared filesystem / volume"]
    P2["Application Pod 2"] --> V
    P3["Application Pod 3"] --> V
    V --> B["Storage backend"]
~~~

Trong mô hình này, cả ba Pod nhìn thấy cùng một dữ liệu trên volume. Backend có thể tự replication ở tầng storage, nhưng điều đó phải được xác nhận trong thiết kế của backend. Việc mount cùng volume không tự tạo ba bản sao độc lập.

### 4.1. Khi nào shared storage phù hợp?

- Nhiều replica cần đọc cùng bộ file tĩnh.
- Nhiều worker cần truy cập thư mục dùng chung.
- Một ứng dụng hỗ trợ nhiều writer và backend cung cấp filesystem semantics phù hợp.
- Dữ liệu cần tồn tại qua Pod replacement và được truy cập từ nhiều node.

### 4.2. Rủi ro khi nhiều Pod cùng ghi

Nếu nhiều Pod cùng ghi một file, có thể xuất hiện:

- Ghi đè dữ liệu của nhau.
- File chỉ được ghi một phần khi tiến trình bị dừng.
- Hai tiến trình cập nhật cùng metadata và tạo race condition.
- Lock không hoạt động như mong đợi trên filesystem hoặc mount option.
- Cache phía client và server nhìn thấy nội dung khác nhau trong một khoảng thời gian.
- Database file bị hỏng nếu engine không hỗ trợ multi-writer trên loại filesystem đó.

Access mode RWX cho phép volume được mount read-write từ nhiều node khi backend hỗ trợ. Nó không đảm bảo ứng dụng có thể ghi đồng thời an toàn. Cần thiết kế lock, transaction, atomic rename hoặc giao thức phối hợp phù hợp.

Với database cần một writer chính, không nên mount cùng một file database cho nhiều Pod rồi kỳ vọng Kubernetes tự điều phối quyền ghi. Hãy dùng database replication hoặc kiến trúc storage được database hỗ trợ.

## 5. StatefulSet và PVC riêng không tự nhân bản dữ liệu

StatefulSet phù hợp với workload cần danh tính Pod ổn định và storage riêng cho từng ordinal. Khi dùng volumeClaimTemplates, Kubernetes có thể tạo PVC riêng cho mỗi Pod.

~~~mermaid
flowchart TD
    STS["StatefulSet: database"] --> P0["Pod database-0"]
    STS --> P1["Pod database-1"]
    STS --> P2["Pod database-2"]
    P0 --> V0["PVC data-database-0"]
    P1 --> V1["PVC data-database-1"]
    P2 --> V2["PVC data-database-2"]
~~~

Mỗi Pod có claim riêng. Cách tổ chức này tạo ra danh tính và storage tách biệt cho từng member, phù hợp với nhiều database cluster. Nhưng ngay sau khi tạo, ba PVC có thể rỗng hoặc chứa nội dung khác nhau. StatefulSet không tự sao chép dữ liệu từ PVC của Pod 0 sang PVC của Pod 1 và Pod 2.

Ví dụ cấu hình StatefulSet:

Headless Service cung cấp DNS identity cho các Pod theo ordinal. Trường serviceName trong StatefulSet tham chiếu đến Service này:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger
  namespace: production
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: db
      port: 5432
      targetPort: db
~~~

~~~yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: database
          image: example/ledger-db:1.0
          ports:
            - name: db
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 50Gi
~~~

StatefulSet tạo Pod có ordinal ổn định và claim tương ứng. Để ba database member thực sự có cùng dữ liệu theo giao thức replication, image database phải được cấu hình thành cluster, biết member nào là primary/replica, cách bootstrap member mới và cách bắt kịp log.

Nếu chỉ chạy ba instance database độc lập với ba PVC riêng, ta có ba database riêng biệt, không phải một database được nhân bản. Nếu cả ba cùng được cấu hình nhận ghi độc lập mà không có replication hoặc conflict resolution, dữ liệu có thể phân kỳ.

## 6. So sánh các mô hình triển khai

| Mô hình | Nhân bản workload | Nhân bản dữ liệu | Trạng thái dùng chung |
|---|---|---|---|
| Deployment nhiều replica + database dùng chung | Có, nhiều Pod ứng dụng. | Do database quyết định. | Các Pod truy cập cùng database. |
| Deployment nhiều replica + mỗi Pod dùng emptyDir | Có. | Không. | Mỗi Pod có vùng tạm riêng. |
| Deployment nhiều replica + cùng RWX PVC | Có. | Không tự động; thường là một volume dùng chung. | Các Pod nhìn cùng dữ liệu trên volume. |
| StatefulSet + PVC riêng từng Pod | Có, theo ordinal. | Không tự động; cần database/app/storage replication. | Mỗi Pod có storage riêng. |
| Database cluster có replication | Có thể có nhiều database member. | Có, do database engine quản lý. | Member phối hợp theo giao thức database. |
| Storage backend có replica block/file | Không nhất thiết tăng số Pod ứng dụng. | Có ở tầng storage. | Pod có thể nhìn một volume logic. |
| Object storage có versioning/replication | Không cần tăng Pod. | Có thể có, theo policy backend. | Client truy cập object qua API/storage service. |

Khi thiết kế, cần mô tả rõ đang muốn tăng khả năng xử lý, tăng khả năng sẵn sàng của dữ liệu, hay cả hai. Mỗi mục tiêu cần một cơ chế và phép kiểm chứng khác nhau.

## 7. Primary-replica: sao chép dữ liệu và độ trễ đồng bộ

Trong mô hình primary-replica, primary thường nhận thao tác ghi rồi gửi log hoặc thay đổi đến replica. Replica áp dụng thay đổi để duy trì bản sao dữ liệu.

~~~mermaid
flowchart LR
    W["Application writes"] --> P["Primary database"]
    P --> L["Replication log / stream"]
    L --> R1["Replica A"]
    L --> R2["Replica B"]
    Q["Read traffic"] --> R1
    Q --> R2
~~~

### 7.1. Synchronous replication

Trong synchronous replication, primary đợi một hoặc nhiều replica xác nhận đã nhận hoặc áp dụng thay đổi theo semantics của database trước khi xác nhận giao dịch. Ưu điểm là giảm cửa sổ mất dữ liệu khi failover nếu điều kiện xác nhận được đáp ứng.

Đánh đổi:

- Latency ghi tăng vì phải chờ replica hoặc quorum.
- Nếu replica không sẵn sàng, ghi có thể bị chậm hoặc dừng tùy cấu hình.
- Phụ thuộc mạng và vị trí địa lý của replica.
- Cần hiểu chính xác mức xác nhận: nhận log, flush log hay apply transaction không phải lúc nào cũng đồng nghĩa.

### 7.2. Asynchronous replication

Trong asynchronous replication, primary có thể xác nhận giao dịch trước khi replica áp dụng thay đổi. Điều này thường giảm latency ghi và cho phép primary tiếp tục hoạt động khi replica chậm, nhưng có replication lag.

Nếu primary hỏng trước khi log mới được replica nhận, failover sang replica có thể làm mất các giao dịch đã được primary xác nhận nhưng chưa sao chép. Mức mất dữ liệu phụ thuộc replication lag và chính sách promote.

### 7.3. Đọc từ replica

Read replica có thể phân phối tải đọc, nhưng kết quả có thể cũ hơn primary. Ứng dụng cần xác định truy vấn nào chấp nhận eventual consistency và truy vấn nào cần read-after-write consistency.

Ví dụ, sau khi người dùng cập nhật địa chỉ giao hàng, màn hình xác nhận có thể cần đọc từ primary hoặc dùng cơ chế đảm bảo đọc được transaction vừa ghi. Nếu đọc ngay từ replica đang lag, người dùng có thể thấy dữ liệu cũ và tưởng thao tác cập nhật thất bại.

Không nên coi mọi replica là endpoint đọc tương đương. Cần quan sát lag, trạng thái replication và routing policy của database.

## 8. Quorum, failover và nguy cơ split-brain

Một database cluster hoặc hệ thống phân tán có thể dùng quorum để xác định member nào được phép tiếp tục ghi hoặc bầu leader mới. Quorum giúp tránh hai nhóm member độc lập cùng tin rằng mình có quyền ghi.

Ví dụ một nhóm consensus có ba member thường cần đa số, tức hai member, để đạt quorum. Nếu chỉ còn một member kết nối được, cluster có thể dừng ghi để tránh split-brain. Đây là hành vi có chủ đích nhằm bảo vệ tính nhất quán.

Kubernetes có thể restart Pod hoặc tạo Pod thay thế, nhưng không tự quyết định an toàn member nào được promote. Việc failover phải do database engine, operator hoặc hệ thống điều khiển chuyên dụng thực hiện theo trạng thái replication và quorum.

Các rủi ro cần quản lý:

- **Split-brain:** hai node cùng nhận mình là primary và nhận ghi độc lập.
- **Stale replica:** replica chưa áp dụng các giao dịch mới nhất.
- **Promotion sai:** promote replica thiếu dữ liệu mà không có quy trình đối soát.
- **Fencing chưa hoàn tất:** primary cũ vẫn có thể ghi sau khi hệ thống đã chuyển quyền sang primary mới.
- **Quorum mất:** không đủ member để xác nhận thay đổi an toàn.

Fencing, leader lease, quorum và recovery cần được triển khai theo database hoặc consensus system. Không thể giải quyết chỉ bằng cách tăng replicas trong StatefulSet.

## 9. Nhân bản dữ liệu không thay thế backup

Replication và backup phục vụ các mục tiêu khác nhau.

| Cơ chế | Mục tiêu | Có bảo vệ trước xóa nhầm hoặc ghi dữ liệu sai không? |
|---|---|---|
| Workload replicas | Tăng số tiến trình xử lý và availability của ứng dụng. | Không. |
| Database replication | Giữ nhiều member có dữ liệu gần giống nhau để phục vụ failover hoặc đọc. | Thường không; thao tác xóa/sai có thể lan sang replica. |
| Storage replication | Giữ bản sao block/file để chống hỏng thiết bị hoặc node theo khả năng backend. | Không nhất thiết; xóa hoặc ghi sai có thể được nhân bản. |
| Snapshot | Chụp trạng thái volume tại một thời điểm. | Có thể giúp quay lại trạng thái trước đó nếu snapshot còn nguyên và nhất quán. |
| Backup độc lập | Khôi phục dữ liệu sau sự cố, xóa nhầm, hỏng logic hoặc tấn công. | Có, nếu bản backup không bị ảnh hưởng và restore được. |

Một hệ thống có ba database replica vẫn cần backup độc lập. Nếu người dùng chạy câu lệnh xóa nhầm, replication có thể truyền thao tác đó sang mọi replica. Backup hoặc point-in-time recovery mới giúp quay về mốc trước khi thao tác xảy ra.

Cần xác định RPO (mức mất dữ liệu tối đa chấp nhận) và RTO (thời gian khôi phục mục tiêu), sau đó kiểm thử restore định kỳ. Có snapshot nhưng chưa từng restore không đủ chứng minh khả năng khôi phục.

## 10. Ví dụ tổng thể: orders API và database có ba member

Một hệ thống thương mại điện tử có:

- Ba replica của orders API để xử lý yêu cầu.
- Một database primary nhận ghi.
- Hai database replica nhận log từ primary.
- Một Service để client truy cập API.
- Một cơ chế database failover quản lý việc promote replica khi primary gặp sự cố.
- Backup định kỳ được lưu ngoài cluster hoặc ở miền lỗi độc lập.

~~~mermaid
flowchart TD
    C["Clients"] --> S["Service orders-api"]
    S --> A1["Orders API Pod 1"]
    S --> A2["Orders API Pod 2"]
    S --> A3["Orders API Pod 3"]
    A1 --> P["Database primary"]
    A2 --> P
    A3 --> P
    P --> R1["Database replica 1"]
    P --> R2["Database replica 2"]
    P --> BK["Backup / PITR archive"]
~~~

Ba API Pod là ba tiến trình ứng dụng. Chúng không giữ ba bản sao độc lập của đơn hàng. Cả ba gửi lệnh ghi đến primary database. Primary truyền thay đổi đến hai replica theo chính sách replication. Backup được tạo theo lịch hoặc cơ chế liên tục riêng.

Khi một API Pod bị xóa, Deployment tạo Pod thay thế. Database không cần sao chép dữ liệu chỉ vì API Pod thay đổi; Pod mới kết nối lại tới Service/database endpoint và tiếp tục xử lý.

Khi database primary hỏng, database cluster cần đánh giá replica nào đủ điều kiện promote, fencing primary cũ và cập nhật endpoint/connection routing. Kubernetes có thể giúp khởi động Pod hoặc quản lý StatefulSet, nhưng logic chọn primary và bảo đảm consistency thuộc database/operator.

Khi một giao dịch vừa được xác nhận nhưng primary hỏng, kết quả khôi phục phụ thuộc synchronous/asynchronous replication, log đã được flush ở đâu và chính sách failover. Không thể kết luận “có ba replica nên không mất dữ liệu” nếu chưa biết semantics replication.

## 11. Thiết kế ứng dụng để scale ngang mà vẫn giữ trạng thái đúng

Khi tăng số Pod ứng dụng, trạng thái cần thiết cho request nên được đặt ở nơi các replica có thể truy cập theo một hợp đồng rõ ràng.

Các lựa chọn thường gặp:

- **Stateless API:** không giữ session lâu dài trong RAM; dùng token hoặc kho session dùng chung.
- **Shared database:** tất cả replica đọc/ghi cùng nguồn dữ liệu, với transaction và isolation phù hợp.
- **Cache dùng chung:** Redis hoặc hệ thống cache chuyên dụng; cần xác định cache có phải nguồn dữ liệu chính hay chỉ là bản sao có thể tạo lại.
- **Object storage:** file upload hoặc artifact được lưu ngoài filesystem Pod.
- **Message broker:** công việc được đưa vào queue; consumer group phân phối việc cho nhiều worker.
- **Externalized configuration:** ConfigMap/Secret hoặc hệ thống cấu hình để replica nhận cùng cấu hình, có version và quy trình reload rõ ràng.

Nếu nhiều replica cùng xử lý một loại job, cần bảo đảm mỗi job được claim/ack đúng cách. Queue thường cung cấp semantics at-least-once hoặc các biến thể khác; consumer cần idempotency để xử lý lại an toàn khi Pod bị restart giữa chừng.

Không nên dựa vào sticky session như giải pháp duy nhất để giữ trạng thái. Khi Pod bị thay thế, session trong RAM mất dù client có affinity trước đó. Nếu cần trạng thái bền vững, hãy lưu ở database hoặc session store.

## 12. Đánh giá sự cố theo từng lớp nhân bản

Khi xảy ra sự cố, cần xác định lớp nào đã mất khả năng phục vụ:

| Sự cố | Nhân bản workload có giúp không? | Nhân bản dữ liệu có giúp không? | Cần kiểm tra |
|---|---|---|---|
| Một API Pod crash | Có thể; controller tạo Pod thay thế nếu còn capacity. | Không liên quan trực tiếp nếu database vẫn khỏe. | Deployment replicas, readiness, restart count, logs. |
| Một node chạy API bị hỏng | Có thể; Pod được lập lịch lại nếu cluster còn tài nguyên. | Không liên quan trực tiếp đến dữ liệu nếu dữ liệu nằm ngoài node. | Node conditions, Pending, topology và capacity. |
| Một database replica bị hỏng | API replicas không sửa được database member. | Có thể còn member khác phục vụ theo quorum/policy. | Replication status, lag, quorum và recovery. |
| Database primary bị hỏng | API Pod vẫn chạy nhưng có thể không ghi được. | Có thể promote replica nếu đủ điều kiện và an toàn. | Leader state, fencing, replication lag, endpoint. |
| PVC của một member không mount được | Tăng API Pod không giải quyết. | Storage replica hoặc backup có thể giúp tùy thiết kế. | PVC/PV, CSI events, topology, attach/detach. |
| Người dùng xóa nhầm dữ liệu | Workload replicas không giúp. | Replication thường sao chép cả thao tác xóa. | Backup, PITR, audit log và restore plan. |
| Dữ liệu giữa các replica phân kỳ | Tăng Pod có thể làm nhiều client nhìn thấy trạng thái khác nhau hơn. | Cần repair/reconciliation theo database protocol. | Replication health, conflict, consistency check. |

### 12.1. Kiểm tra phía workload

~~~bash
kubectl get deployment orders-api -n production
kubectl get replicasets -n production -l app=orders-api
kubectl get pods -n production -l app=orders-api -o wide
kubectl rollout status deployment/orders-api -n production
~~~

Các lệnh này cho biết số Pod mong muốn, Pod hiện có, trạng thái rollout và vị trí node. Chúng không chứng minh dữ liệu đã được nhân bản.

### 12.2. Kiểm tra phía storage

~~~bash
kubectl get statefulset -n production
kubectl get pvc -n production -o wide
kubectl get pv
kubectl get storageclass
~~~

Đối chiếu mỗi Pod với PVC tương ứng, trạng thái Bound, access mode, storage topology và sự kiện mount. Các thông tin này xác nhận storage object được cấp và gắn theo cấu hình; chúng không thay thế kiểm tra replication bên trong database.

### 12.3. Kiểm tra phía database

Công cụ và câu lệnh phụ thuộc loại database. Các tín hiệu cần có gồm:

- Member nào là primary/leader.
- Replica nào đang streaming hoặc đồng bộ.
- Replication lag theo thời gian và dung lượng log.
- Quorum có đạt không.
- Lần backup gần nhất và khả năng point-in-time recovery.
- Kết quả consistency check hoặc checksum.
- Số connection, write latency và read latency trên từng member.

Nếu database được quản lý bởi operator, xem custom resource, conditions và events của operator. Không chỉnh tay Pod hoặc PVC database khi chưa hiểu operator sẽ reconcile trạng thái đó như thế nào.

## 13. Những hiểu lầm thường gặp

- **“Deployment có năm replica nghĩa là dữ liệu có năm bản sao.”** Deployment chỉ duy trì năm Pod từ cùng template; data replication là cơ chế riêng.
- **“Pod mới có cùng image nên có cùng trạng thái.”** Image giống nhau không đồng nghĩa RAM, filesystem tạm, session hoặc dữ liệu của Pod giống nhau.
- **“Service đồng bộ dữ liệu giữa các backend.”** Service phân phối kết nối đến endpoint; nó không sao chép database hoặc file.
- **“StatefulSet có ba PVC nghĩa là database đã có ba replica.”** PVC riêng chỉ tạo storage riêng; database cần replication protocol để sao chép dữ liệu.
- **“Nhiều Pod mount cùng RWX volume là có nhiều bản sao dữ liệu.”** Đây thường là nhiều client dùng cùng một vùng dữ liệu.
- **“Database replication thay thế backup.”** Xóa nhầm hoặc ghi sai có thể được truyền sang mọi replica.
- **“Scale API lên nhiều Pod sẽ tăng năng lực ghi database tương ứng.”** Database có thể trở thành bottleneck; connection pool và write throughput cần được tính riêng.
- **“Replica luôn có dữ liệu mới nhất.”** Asynchronous replication có thể lag; read từ replica có thể trả dữ liệu cũ.
- **“Kubernetes tự chọn database primary khi Pod primary bị xóa.”** Việc bầu leader hoặc promote cần cơ chế database/operator chuyên dụng.
- **“Pod Ready chứng minh database cluster khỏe.”** Readiness chỉ phản ánh điều kiện mà probe ứng dụng kiểm tra; cần metrics và health check ở tầng database.

## 14. Câu hỏi tự kiểm tra

1. Deployment tăng từ ba lên sáu replica đã tạo thêm loại tài nguyên nào, và loại dữ liệu nào không tự được tạo thêm?
2. Vì sao ba Pod cùng mount một RWX PVC không có nghĩa có ba bản sao dữ liệu?
3. StatefulSet với volumeClaimTemplates giải quyết vấn đề gì và không giải quyết vấn đề gì?
4. Synchronous replication khác asynchronous replication ở thời điểm xác nhận giao dịch như thế nào?
5. Replication lag có thể ảnh hưởng kết quả đọc từ replica ra sao?
6. Vì sao database replication không bảo vệ được dữ liệu trước một lệnh xóa nhầm?
7. Quorum và fencing giúp ngăn split-brain như thế nào?
8. Khi HPA tăng số API Pod, tổng số kết nối đến database có thể thay đổi ra sao?
9. Một API Pod bị xóa và một database primary bị hỏng cần hai quy trình phục hồi khác nhau như thế nào?
10. Cần những bằng chứng nào để xác nhận dữ liệu thực sự được nhân bản và có thể khôi phục?

Nhân bản workload giúp tăng số tiến trình có thể nhận việc và cho phép controller thay thế Pod khi cần. Nhân bản dữ liệu giữ nhiều bản sao của trạng thái nghiệp vụ theo giao thức do database, storage hoặc ứng dụng quản lý. Shared storage chỉ chia sẻ một vùng dữ liệu; StatefulSet và PVC tạo danh tính cùng storage riêng nhưng không tự đồng bộ nội dung; backup cung cấp khả năng quay lại trạng thái trước sự cố. Thiết kế đáng tin cậy cần xác định rõ mỗi lớp đang nhân bản điều gì, cơ chế nhất quán nào được dùng và cách kiểm chứng khi xảy ra failover.

