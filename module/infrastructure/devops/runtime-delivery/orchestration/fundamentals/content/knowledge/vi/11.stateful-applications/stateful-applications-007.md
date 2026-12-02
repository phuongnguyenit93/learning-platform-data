# Đánh giá mở rộng, cập nhật và khôi phục cụm dữ liệu

Cụm dữ liệu thường gồm nhiều tiến trình có danh tính riêng, lưu trữ bền vững và quan hệ phối hợp như leader/follower, primary/replica hoặc các thành viên cùng tham gia quorum. Khi mở rộng, cập nhật phiên bản hoặc khôi phục sau sự cố, người vận hành phải giữ được tính nhất quán dữ liệu và khả năng phục vụ trong suốt quá trình thay đổi.

Kubernetes cung cấp các cơ chế nền tảng như StatefulSet, PersistentVolumeClaim (PVC), Service, readiness probe và quy trình rollout. Những cơ chế này giúp duy trì danh tính Pod, gắn dữ liệu bền vững và điều khiển vòng đời workload. Tuy nhiên, chúng không tự hiểu giao thức replication của database, không tự cân bằng shard và không thể tự quyết định thời điểm an toàn để loại một thành viên khỏi cụm dữ liệu. Việc mở rộng và phục hồi vẫn cần phối hợp giữa Kubernetes với cơ chế quản trị của chính hệ quản trị dữ liệu.

## Vì sao cụm dữ liệu cần cách vận hành riêng?

Với ứng dụng stateless, có thể tạo thêm Pod mới từ cùng một image rồi đưa vào Service. Với database hoặc hệ thống lưu trữ phân tán, mỗi replica có thể giữ một phần dữ liệu, có ID thành viên, vị trí shard, log replication hoặc vai trò leader. Thay thế Pod không đồng nghĩa thay thế thành viên dữ liệu an toàn.

Một thay đổi tưởng như đơn giản có thể gây ra nhiều rủi ro:

- Thêm replica nhưng không đưa replica vào membership hoặc không đồng bộ dữ liệu ban đầu.
- Xóa Pod khi nó còn giữ vai trò leader hoặc đang phục vụ ghi.
- Cập nhật nhiều thành viên quá nhanh khiến cụm mất quorum.
- Khởi động Pod mới bằng dữ liệu cũ và khiến replication bị lệch.
- Xóa PVC khi scale down rồi không thể khôi phục dữ liệu của ordinal đó.
- Khôi phục tất cả replica từ các snapshot không cùng thời điểm, tạo ra trạng thái không nhất quán.

Vì vậy, cần tách ba lớp quyết định: Kubernetes quản lý Pod và volume; hệ quản trị dữ liệu quản lý membership, replication và consistency; quy trình vận hành quyết định thứ tự thay đổi, điểm kiểm tra và điều kiện quay lui.

## StatefulSet duy trì danh tính và lưu trữ cho từng thành viên

StatefulSet phù hợp với workload cần danh tính Pod ổn định, thứ tự ordinal và PVC riêng cho từng replica. Với StatefulSet tên `database` có ba replica, các Pod thường có tên `database-0`, `database-1` và `database-2`. Khi một Pod bị tạo lại, StatefulSet dùng lại danh tính ordinal đó và PVC tương ứng, miễn là tài nguyên lưu trữ còn được giữ.

Một StatefulSet thường phối hợp với headless Service để cung cấp DNS ổn định cho từng Pod. Ví dụ, Pod `database-0` có thể được khám phá qua tên dạng `database-0.database.production.svc.cluster.local`, nếu Service và cluster domain được cấu hình tương ứng.

Với headless Service thông thường, endpoint chưa Ready có thể chưa được công bố qua DNS. Nếu các thành viên cần khám phá nhau ngay trong giai đoạn bootstrap trước khi readiness thành công, có thể dùng một headless Service dành riêng cho peer discovery với `publishNotReadyAddresses: true`. Nên tách Service khám phá thành viên khỏi Service nhận truy vấn client để client không vô tình gửi traffic đến Pod chưa sẵn sàng.

```mermaid
flowchart TD
    A[StatefulSet database replicas=3] --> B[database-0]
    A --> C[database-1]
    A --> D[database-2]
    B --> E[PVC data-database-0]
    C --> F[PVC data-database-1]
    D --> G[PVC data-database-2]
    H[Headless Service database] --> B
    H --> C
    H --> D
```

Mẫu cấu hình rút gọn:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: production
spec:
  clusterIP: None
  publishNotReadyAddresses: true
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: database
  namespace: production
spec:
  serviceName: database
  replicas: 3
  selector:
    matchLabels:
      app: database
  template:
    metadata:
      labels:
        app: database
    spec:
      containers:
        - name: database
          image: registry.example.com/data/database:1.4.0
          ports:
            - name: client
              containerPort: 5432
          volumeMounts:
            - name: data
              mountPath: /var/lib/database
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 100Gi
```

Ví dụ Service bật `publishNotReadyAddresses` để minh họa peer discovery trong lúc bootstrap; trong production, cân nhắc dùng một Service riêng cho mục đích này. Image, port, đường dẫn dữ liệu và quy trình bootstrap phải thay theo database thực tế. Headless Service cung cấp khám phá mạng; nó không tự cấu hình replication hay bầu chọn leader.

Mỗi PVC do `volumeClaimTemplates` tạo ra gắn với ordinal tương ứng. Khi `database-1` được tạo lại, nó dùng lại claim `data-database-1` thay vì nhận một volume trống bất kỳ. Điều này giúp giữ dữ liệu qua vòng đời Pod, nhưng cũng có nghĩa dữ liệu cũ sẽ xuất hiện trở lại khi Pod khởi động. Ứng dụng phải có khả năng kiểm tra và hòa nhập dữ liệu đó vào cụm.

## Thứ tự tạo Pod và tác động đến bootstrap

StatefulSet mặc định dùng `podManagementPolicy: OrderedReady`. Khi scale up, controller tạo Pod theo thứ tự ordinal và chờ Pod trước đạt điều kiện Ready rồi mới tạo Pod tiếp theo. Khi scale down, Pod có ordinal cao hơn thường bị xóa trước.

Chính sách `Parallel` cho phép tạo hoặc xóa các Pod độc lập hơn, không chờ theo thứ tự Ready như `OrderedReady`. Chính sách này có thể hữu ích khi ứng dụng có cơ chế bootstrap song song, nhưng cần bảo đảm database chịu được việc nhiều thành viên khởi động cùng lúc.

Không nên chọn `Parallel` chỉ để scale nhanh hơn. Nếu mỗi thành viên cần bootstrap theo thứ tự, cần một leader trước, hoặc phải đồng bộ metadata trước khi thành viên tiếp theo tham gia, việc tạo đồng thời có thể làm ứng dụng tự cấu hình sai hoặc khởi động không ổn định.

Readiness probe cũng cần được thiết kế theo ý nghĩa của workload. Một tiến trình database có thể đang chạy nhưng chưa đồng bộ xong, chưa tham gia cluster hoặc chưa đủ điều kiện nhận truy vấn. Readiness nên phản ánh trạng thái có thể phục vụ theo chính sách ứng dụng; chỉ kiểm tra TCP port mở có thể chưa đủ.

## Đánh giá mở rộng cụm dữ liệu

Tăng `spec.replicas` của StatefulSet chỉ tạo thêm Pod và PVC tương ứng. Nó không tự thêm thành viên vào replication group, phân bố shard, tăng replication factor hoặc cân bằng dữ liệu. Những bước đó phụ thuộc database operator, công cụ quản trị database hoặc quy trình riêng của hệ quản trị dữ liệu.

Trước khi scale up, cần trả lời:

1. Thành viên mới là replica đọc, replica ghi, voter, data node hay coordinator?
2. Database có hỗ trợ thêm thành viên trực tuyến không? Có cần bootstrap từ snapshot hoặc streaming replication không?
3. Dữ liệu ban đầu được truyền từ đâu, mất bao lâu và tải phát sinh ảnh hưởng đến node đang phục vụ thế nào?
4. Thành viên mới có cần gia nhập quorum hoặc cập nhật membership không?
5. Có đủ CPU, memory, IOPS, network, dung lượng PVC và giới hạn attach để vận hành không?
6. Service có đưa Pod mới vào nhận traffic ngay khi Ready, hay cần bước kiểm tra và chuyển vai trò riêng?

### Ví dụ quy trình scale up an toàn

Giả sử cụm database đang có ba thành viên và muốn thêm thành viên thứ tư làm read replica. Một quy trình tổng quát có thể gồm:

1. Kiểm tra sức khỏe cụm, replication lag, dung lượng và backup gần nhất.
2. Xác nhận database hỗ trợ thêm read replica khi đang hoạt động và xác định nguồn bootstrap.
3. Tăng số replica hoặc yêu cầu operator tạo thành viên mới theo API của database.
4. Chờ PVC được cấp phát, Pod được lập lịch và volume mount thành công.
5. Theo dõi quá trình copy dữ liệu, đồng bộ log và trạng thái membership.
6. Chỉ đưa replica vào Service đọc hoặc load balancer của database sau khi nó đạt trạng thái đồng bộ và sẵn sàng.
7. Đo lại tải, replication lag và phân bố truy vấn để xác nhận việc mở rộng đem lại lợi ích.

Với một số database, replica mới phải được đăng ký vào membership trước khi khởi tạo dữ liệu; với hệ khác, quy trình bootstrap có thể đi theo hướng ngược lại. Thứ tự chính xác phải theo tài liệu và công cụ quản trị của database, không áp dụng một chuỗi lệnh Kubernetes chung cho mọi sản phẩm.

### Scale down cần decommission thành viên dữ liệu

Giảm replica count khiến StatefulSet xóa Pod có ordinal cao nhất trước. Kubernetes không tự hỏi database liệu thành viên đó đã được loại khỏi membership, shard đã di chuyển hay dữ liệu đã có đủ bản sao khác chưa.

Trước khi scale down, nên:

- Xác định ordinal nào sẽ bị loại và vai trò hiện tại của nó.
- Dùng công cụ database để chuyển leader nếu cần, drain truy vấn hoặc decommission thành viên.
- Chờ shard/partition được di chuyển và replication hoàn tất.
- Xác minh quorum, replication factor và số bản sao dữ liệu còn lại đáp ứng chính sách.
- Sau đó mới giảm replicas hoặc yêu cầu operator xóa member theo quy trình hỗ trợ.

Nếu xóa Pod trước khi decommission, database có thể liên tục tìm thành viên mất tích, giữ metadata cũ hoặc giảm khả năng chịu lỗi. Trong một số hệ thống, việc khởi động lại ordinal đó có thể khiến thành viên cũ tái gia nhập; trong hệ khác, cần xóa member ID hoặc khởi tạo lại dữ liệu. Không được xóa PVC chỉ vì Pod đã bị scale down.

## PVC retention và bảo vệ dữ liệu khi scale

StatefulSet quản lý vòng đời Pod; PVC có vòng đời riêng. Theo hành vi mặc định phổ biến, PVC được tạo từ `volumeClaimTemplates` được giữ lại khi StatefulSet scale down hoặc bị xóa. Kubernetes hỗ trợ `persistentVolumeClaimRetentionPolicy` để quy định hành vi khi StatefulSet bị xóa hoặc scale down trên các phiên bản có hỗ trợ.

Ví dụ khai báo giữ PVC trong cả hai trường hợp:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

`Retain` giúp tránh xóa dữ liệu tự động khi ordinal không còn chạy. Nếu đặt `Delete`, PVC tương ứng có thể bị xóa theo chính sách đó; sau đó việc PV và backend có bị xóa hay không còn phụ thuộc `persistentVolumeReclaimPolicy` của PV/StorageClass. Cần xác minh phiên bản Kubernetes đang chạy và hành vi của CSI/storage provider trước khi bật chính sách xóa.

Giữ PVC không đồng nghĩa dữ liệu đã được backup. Volume có thể bị lỗi vật lý, xóa nhầm, mã hóa bởi ransomware hoặc chứa dữ liệu logic đã hỏng. Cần có bản backup độc lập và quy trình khôi phục đã kiểm thử.

## Cập nhật phiên bản cho StatefulSet

StatefulSet hỗ trợ hai chiến lược cập nhật chính:

| Chiến lược | Hành vi | Khi phù hợp |
|---|---|---|
| `RollingUpdate` | Controller thay Pod theo revision mới, thường theo thứ tự ordinal giảm dần và chờ điều kiện Ready trước khi tiếp tục. | Workload tương thích với rolling restart và có thể cập nhật từng thành viên an toàn. |
| `OnDelete` | Controller cập nhật Pod template nhưng không tự thay Pod hiện tại; Pod được tạo lại sau khi bị xóa thủ công hoặc qua quy trình khác. | Cần kiểm soát chính xác thời điểm và thứ tự restart từng thành viên. |

Ví dụ cấu hình rolling update có partition:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
  minReadySeconds: 15
```

Với StatefulSet có ba replica từ ordinal 0 đến 2, `partition: 2` chỉ cho phép cập nhật Pod `database-2`. Các ordinal thấp hơn tiếp tục dùng revision trước cho đến khi partition được giảm. Đây là cách thử nghiệm phiên bản mới trên một thành viên trước khi triển khai rộng hơn.

Một quy trình canary có thể giảm partition từ 2 xuống 1, theo dõi `database-2` và `database-1`, rồi giảm về 0 để cập nhật toàn bộ thành viên. Tuy nhiên, thứ tự này chỉ an toàn nếu database cho phép cập nhật thành viên theo thứ tự đó và cụm vẫn giữ quorum, khả năng phục vụ cũng như tương thích giao thức.

### Tại sao cần cập nhật từng thành viên?

Giả sử cụm consensus có ba voter và cần đa số hai thành viên để duy trì quorum. Nếu hai voter đồng thời dừng trong quá trình cập nhật, cụm có thể mất quorum và không chấp nhận ghi. Với replication kiểu leader/follower, cập nhật leader có thể gây failover; cập nhật follower có thể làm giảm số bản sao khả dụng.

Một quy trình cập nhật an toàn thường là:

1. Kiểm tra phiên bản hiện tại, ma trận tương thích và hướng dẫn nâng cấp của database.
2. Tạo backup hoặc snapshot phù hợp; xác nhận khả năng restore.
3. Xác nhận quorum, leader, replication lag và sức khỏe mọi thành viên.
4. Thử cập nhật trên môi trường staging hoặc một replica canary.
5. Cập nhật từng thành viên theo thứ tự database khuyến nghị; chờ thành viên quay lại, đồng bộ và Ready trước khi tiếp tục.
6. Kiểm tra truy vấn đọc/ghi, replication và membership sau từng bước.
7. Chỉ kết thúc khi tất cả thành viên chạy phiên bản dự kiến và cluster đạt trạng thái khỏe.

Không nên chỉ dựa vào trạng thái Pod `Ready` để kết luận cập nhật database thành công. Pod có thể Ready ở mức HTTP/TCP nhưng chưa đồng bộ replication hoặc chưa tham gia quorum. Cần kết hợp readiness với trạng thái cluster do database cung cấp.

### Partition, OnDelete và rollback

`partition` giúp giới hạn ordinal được cập nhật trong chiến lược `RollingUpdate`. Nó hữu ích cho canary nhưng không tự tạo rollback cho dữ liệu hoặc schema. Nếu phiên bản mới đã thực hiện migration không tương thích, quay image về phiên bản cũ có thể khiến database không đọc được dữ liệu mới.

Với `OnDelete`, người vận hành kiểm soát từng lần xóa Pod. Sau khi sửa template, có thể xóa một Pod cụ thể để StatefulSet tạo lại Pod đó theo revision mới. Cách này phù hợp khi operator hoặc runbook cần thực hiện bước chuyển leader/decommission trước khi restart. Cần theo dõi revision của từng Pod để tránh bỏ sót thành viên.

StatefulSet không tự động khôi phục mọi rollout lỗi về phiên bản tốt trước đó. Nếu một Pod mới không đạt Ready, quá trình rolling update có thể dừng ở trạng thái lỗi. Cần sửa template hoặc thực hiện rollback có kiểm soát, đồng thời đánh giá xem database đã thay đổi format dữ liệu hoặc schema hay chưa.

## Database operator và giới hạn của controller Kubernetes chung

StatefulSet chỉ hiểu Pod, PVC, ordinal và trạng thái Kubernetes. Database operator có thể bổ sung hiểu biết về membership, replication, failover, backup và nâng cấp của một sản phẩm cụ thể.

Một operator tốt thường cung cấp API khai báo trạng thái cụm dữ liệu, sau đó thực hiện các bước nghiệp vụ như:

- Khởi tạo thành viên mới và thêm vào replication group.
- Chuyển leader hoặc drain node trước khi thay thế.
- Cập nhật tuần tự theo phiên bản được hỗ trợ.
- Phát hiện replication lag hoặc mất quorum.
- Tạo backup, restore và tái gia nhập cluster.
- Cập nhật Service/Endpoint hoặc trạng thái sẵn sàng theo membership thực tế.

Operator không loại bỏ trách nhiệm của người vận hành. Cần kiểm tra phiên bản operator, API được hỗ trợ, giới hạn nâng cấp, cách lưu credential, quy trình backup và điều kiện khôi phục. Tránh để người vận hành chỉnh trực tiếp Pod/PVC mà operator đang quản lý nếu thay đổi đó không được tài liệu hỗ trợ.

## Khôi phục cụm dữ liệu: phân biệt restart, replica rebuild và restore

Không phải mọi sự cố đều cần restore backup. Trước khi thao tác, xác định dữ liệu nào bị ảnh hưởng và chọn cách khôi phục phù hợp.

| Tình huống | Hướng xử lý thường gặp | Điều cần xác minh |
|---|---|---|
| Một Pod lỗi nhưng PVC còn tốt | Tạo lại Pod với cùng ordinal và PVC. | Dữ liệu trên volume nhất quán và member có thể tái gia nhập. |
| Một node mất nhưng volume có thể attach lại | Reschedule Pod sang node khác, attach/mount lại volume. | Node cũ đã được fence hoặc không còn ghi; topology và CSI cho phép attach. |
| Một replica bị hỏng dữ liệu | Rebuild replica từ leader hoặc bản sao khỏe theo cơ chế database. | Còn nguồn dữ liệu hợp lệ và replication group đủ khỏe. |
| Mất quorum hoặc hỏng nhiều thành viên | Thực hiện runbook khôi phục cluster theo database. | Xác định thành viên có dữ liệu mới nhất, tránh split-brain và bảo toàn bản sao cần thiết. |
| Xóa nhầm hoặc hỏng logic dữ liệu | Restore backup và/hoặc point-in-time recovery. | RPO/RTO, backup chain, log giao dịch và tính nhất quán. |
| Mất toàn bộ vùng lưu trữ/cluster | Khôi phục hạ tầng, volume và database theo kế hoạch DR. | Bản backup độc lập, credential, DNS, network và thứ tự đưa dịch vụ trở lại. |

Restart Pod chỉ khởi động lại tiến trình. Nó không sửa dữ liệu hỏng. Rebuild replica tạo lại một bản sao từ nguồn dữ liệu còn khỏe. Restore đưa dữ liệu từ backup hoặc snapshot về một thời điểm đã chọn. Ba hành động này có mục tiêu và rủi ro khác nhau.

## RPO, RTO và lựa chọn nguồn khôi phục

Hai mục tiêu cần xác định trước khi thiết kế backup/restore:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian từ điểm khôi phục đến sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ về mức hoạt động cần thiết.

Ví dụ, RPO 5 phút có nghĩa tổ chức chấp nhận mất tối đa khoảng 5 phút dữ liệu theo cách đo đã thống nhất. RTO 30 phút có nghĩa dịch vụ cần được khôi phục trong 30 phút. Đây là mục tiêu thiết kế và kiểm thử, không phải bảo đảm tự động do Kubernetes cung cấp.

Các loại backup phổ biến:

- **Logical backup:** xuất dữ liệu ở mức database/schema/table; linh hoạt khi cần khôi phục một phần nhưng có thể tốn thời gian với tập dữ liệu lớn.
- **Physical backup:** sao chép file dữ liệu hoặc định dạng backup vật lý của database; thường phù hợp với khối lượng lớn và cần tương thích phiên bản.
- **Snapshot volume:** chụp trạng thái block/file volume qua CSI hoặc storage provider; nhanh nhưng cần xem xét tính nhất quán ứng dụng và thời điểm chụp.
- **Continuous archive/PITR:** lưu WAL, binlog hoặc log giao dịch để khôi phục đến một thời điểm cụ thể sau full/base backup.

Snapshot volume có thể chỉ crash-consistent nếu database đang ghi dữ liệu. Để đạt application-consistent, cần cơ chế quiesce/freeze hoặc tích hợp backup của database. Nếu database dùng nhiều volume cho data, log và metadata, cần đảm bảo snapshot group hoặc quy trình backup giữ được quan hệ thời điểm giữa chúng.

Replication không thay thế backup. Lỗi logic, xóa nhầm bảng, mã hóa dữ liệu độc hại hoặc corruption có thể được replicate sang mọi replica. Backup cần được lưu tách biệt, có retention, kiểm soát quyền và kiểm thử restore.

## Quy trình backup và restore có kiểm soát

Một quy trình khôi phục dữ liệu production nên có các bước rõ ràng:

1. Xác định phạm vi sự cố: một Pod, một volume, một node, một vùng hay toàn cụm.
2. Dừng hoặc giới hạn ghi nếu cần để tránh dữ liệu tiếp tục thay đổi trong lúc khôi phục.
3. Xác định nguồn dữ liệu có thẩm quyền và thời điểm khôi phục mong muốn.
4. Kiểm tra backup, snapshot và log giao dịch cần thiết; xác minh checksum hoặc metadata.
5. Khôi phục vào PVC/volume riêng hoặc môi trường cách ly trước khi thay thế dữ liệu production.
6. Chạy kiểm tra database: consistency check, schema, số bản ghi, replication và ứng dụng.
7. Nếu phải tạo lại cụm, khôi phục thành viên seed/primary theo runbook, rồi thêm các replica từ nguồn đã xác thực.
8. Chuyển lưu lượng về cụm mới sau khi đạt tiêu chí sẵn sàng và xác minh dữ liệu.
9. Theo dõi replication lag, lỗi ứng dụng và hiệu năng sau khôi phục; lưu lại thời gian thực tế để đánh giá RPO/RTO.

Không nên khởi động tất cả replica từ cùng một bản snapshot rồi để chúng tự nhận nhau nếu database yêu cầu member ID, epoch hoặc quy trình bootstrap riêng. Cần dùng đúng cơ chế của hệ quản trị dữ liệu để tạo cluster mới hoặc tái gia nhập cluster cũ.

## Khôi phục volume và xử lý PVC

Khi cần restore vào Kubernetes, quy trình phổ biến là tạo PVC mới từ VolumeSnapshot hoặc tạo PVC rồi nạp dữ liệu từ backup. Việc restore vào PVC mới giúp giữ nguyên volume cũ để điều tra và quay lại nếu cần.

Ví dụ PVC được tạo từ VolumeSnapshot:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: database-restore
  namespace: recovery
spec:
  storageClassName: fast-block
  dataSource:
    name: database-snapshot
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
```

Ví dụ yêu cầu VolumeSnapshot đã tồn tại trong namespace `recovery`, CSI snapshot support đã được cài và StorageClass hỗ trợ restore. Dung lượng PVC phải phù hợp với snapshot và backend. Một volume snapshot không nhất thiết là backup application-consistent; phải xác minh cách snapshot được tạo và database có thể phục hồi từ trạng thái đó.

Nếu restore từ backup-native, có thể tạo PVC trống, mount vào Pod phục hồi chuyên dụng, tải backup và log giao dịch từ kho backup, sau đó chạy công cụ restore của database. Chỉ gắn volume đã phục hồi vào StatefulSet khi đã xác minh quyền sở hữu dữ liệu, cấu hình member ID và đường dẫn dữ liệu.

## Quorum, fencing và nguy cơ split-brain

Với cụm dùng consensus hoặc quorum, cần hiểu số thành viên có quyền biểu quyết và đa số tối thiểu để tiếp tục hoạt động. Ví dụ một cụm ba voter thường cần hai voter để duy trì quorum. Mất một thành viên có thể vẫn hoạt động; mất hai thành viên có thể khiến cụm không còn quorum.

Không phải mọi hệ thống database đều dùng quorum giống nhau. Một số hệ thống dùng primary/standby, một số dùng replication bất đồng bộ, một số phân shard độc lập. Hãy dùng định nghĩa quorum và failover của đúng sản phẩm.

Khi node cũ mất kết nối nhưng vẫn có thể truy cập storage hoặc client, việc khởi động member mới trên node khác có nguy cơ hai tiến trình cùng ghi. Cơ chế **fencing** nhằm ngăn node cũ tiếp tục truy cập tài nguyên ghi trước khi chuyển quyền sở hữu sang node mới. Fencing có thể dùng power fencing, storage reservation, lease hoặc cơ chế riêng của nền tảng. Không được giả định xóa Pod object là đủ để đảm bảo tiến trình cũ đã dừng.

Trước khi force-detach volume hoặc promote replica, phải xác minh writer cũ đã bị dừng/fence và database có quy trình bảo đảm không tạo split-brain. Đây là bước bảo vệ dữ liệu quan trọng hơn việc khôi phục Pod nhanh.

## Giám sát sức khỏe và khả năng khôi phục

Không chỉ theo dõi CPU, memory và trạng thái Pod. Cụm dữ liệu cần metric chuyên biệt:

| Tín hiệu | Ý nghĩa | Khi cần hành động |
|---|---|---|
| Quorum/member health | Số thành viên khỏe và khả năng tiếp tục ghi. | Số voter khỏe tiến gần ngưỡng quorum. |
| Replication lag | Độ trễ giữa nguồn và replica. | Lag vượt ngưỡng RPO hoặc replica không theo kịp. |
| Leader changes/failover | Tần suất chuyển leader hoặc bầu chọn lại. | Thay đổi liên tục, gây gián đoạn truy vấn. |
| PVC/PV capacity | Dung lượng còn lại và tốc độ tăng dữ liệu. | Gần đầy hoặc không đủ cho restore/rebuild. |
| IOPS/latency/throughput | Khả năng đáp ứng I/O của backend. | Latency tăng hoặc throttling ảnh hưởng commit. |
| Backup age/status | Tuổi và kết quả backup gần nhất. | Backup lỗi, quá hạn hoặc không đủ log cho PITR. |
| Restore drill duration | Thời gian khôi phục thực tế. | Thời gian vượt RTO hoặc dữ liệu không đạt kiểm tra. |
| Volume attach/mount events | Lỗi storage trong quá trình reschedule. | Multi-Attach, FailedMount hoặc attach kéo dài. |

Backup chỉ đáng tin khi restore được kiểm thử. Nên diễn tập khôi phục định kỳ trong môi trường tách biệt, xác minh dữ liệu sau restore và ghi lại thời gian từng bước. Cần kiểm tra cả credential, CA, image, cấu hình mạng và DNS vì những phụ thuộc này có thể khiến database không khởi động được dù volume đã phục hồi.

## Lệnh quan sát StatefulSet và storage

Các lệnh sau giúp kiểm tra trạng thái Kubernetes trước và sau scale/update/recovery:

```bash
# Xem StatefulSet và trạng thái rollout
kubectl get statefulset database -n production
kubectl rollout status statefulset/database -n production

# Xem Pod theo ordinal và node đang chạy
kubectl get pods -n production -l app=database -o wide

# Xem revision và cấu hình StatefulSet
kubectl describe statefulset database -n production

# Xem PVC theo ordinal và trạng thái volume
kubectl get pvc -n production
kubectl get pv

# Xem sự kiện liên quan scheduling, attach và mount
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Xem trạng thái claim/volume và điều kiện lỗi
kubectl describe pvc data-database-0 -n production
kubectl describe pod database-0 -n production
```

Scale một StatefulSet bằng lệnh:

```bash
kubectl scale statefulset/database \
  --namespace production \
  --replicas=4
```

Lệnh này thay đổi số Pod mong muốn. Trước khi chạy trong production, phải hoàn thành bước kiểm tra và quy trình thêm thành viên dữ liệu của database. Tương tự, giảm replicas chỉ nên thực hiện sau khi member đã được decommission an toàn.

Theo dõi Pod nào đang dùng revision nào:

```bash
kubectl get pods -n production \
  -l app=database \
  -L controller-revision-hash
```

Đối với lỗi ứng dụng, xem log và metric từ database hoặc operator. `kubectl logs` hữu ích để xem tiến trình container, nhưng trạng thái replication/quorum thường cần truy vấn bằng công cụ quản trị riêng của database.

## Checklist trước khi thay đổi cụm dữ liệu

Trước mỗi lần scale, update hoặc restore, cần xác nhận các điều kiện sau:

- Backup mới nhất thành công và đã xác minh khả năng restore.
- Quorum và membership hiện tại khỏe; không có member đang mất kết nối chưa rõ nguyên nhân.
- Replication lag nằm trong ngưỡng chấp nhận được.
- Có đủ dung lượng, IOPS, network và giới hạn attach cho thay đổi dự kiến.
- StorageClass, CSI driver, topology và PVC retention phù hợp.
- Phiên bản mới tương thích với phiên bản hiện tại và định dạng dữ liệu.
- Có thứ tự cập nhật, chuyển leader, drain hoặc decommission được database hỗ trợ.
- Readiness thể hiện đúng khả năng phục vụ và trạng thái tham gia cluster.
- Có tiêu chí dừng, quay lui và đầu mối chịu trách nhiệm nếu quorum hoặc consistency suy giảm.
- Sau thay đổi, đã kiểm tra truy vấn, dữ liệu, replication và khả năng khôi phục.

## Ghi nhớ

StatefulSet duy trì danh tính ordinal và PVC riêng cho từng Pod, nhưng không tự quản lý membership, replication hay shard của database. Scale up cần bootstrap và thêm thành viên theo giao thức dữ liệu; scale down cần decommission trước khi xóa Pod. RollingUpdate, partition và OnDelete giúp điều khiển thứ tự thay Pod, nhưng tính an toàn còn phụ thuộc quorum, tương thích phiên bản và trạng thái dữ liệu.

Khôi phục cần phân biệt restart Pod, rebuild replica và restore backup. Hãy xác định nguồn dữ liệu có thẩm quyền, bảo vệ writer cũ bằng fencing khi cần, đáp ứng RPO/RTO và diễn tập restore thường xuyên. Kubernetes cung cấp cơ chế điều phối workload và storage; database hoặc operator cung cấp các bước nghiệp vụ để giữ cụm dữ liệu nhất quán.
