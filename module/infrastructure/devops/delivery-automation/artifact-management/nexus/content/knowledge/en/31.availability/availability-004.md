# Hiểu vì sao không thể tùy ý tăng số container dùng chung thư mục dữ liệu

## Bài toán: thêm replica có làm Nexus sẵn sàng hơn không?

Giả sử một nhóm đang chạy Sonatype Nexus Repository trong Kubernetes. Khi số lượt tải và đẩy artifact tăng, nhóm tăng `replicas` từ `1` lên `3`, đồng thời gắn cùng một Persistent Volume Claim vào đường dẫn `/nexus-data` của cả ba pod. Cách làm này có vẻ hợp lý: nhiều container hơn sẽ nhận được nhiều request hơn, còn volume chung giúp tất cả nhìn thấy cùng một kho artifact.

Với Nexus Repository, suy luận đó bỏ qua cách ứng dụng quản lý trạng thái. Mỗi container chạy một tiến trình Nexus riêng. Thư mục dữ liệu của Nexus chứa nhiều loại trạng thái khác nhau, trong đó có cơ sở dữ liệu metadata, cấu hình, cache, file tạm, log và có thể cả blob store mặc định. Cho nhiều tiến trình cùng sử dụng nguyên thư mục này không tự biến chúng thành một cụm có khả năng phối hợp ghi dữ liệu. Các tiến trình có thể tranh chấp file, khóa và thao tác nền; hậu quả có thể là lỗi khởi động, hiệu năng suy giảm, metadata không nhất quán hoặc mất dữ liệu.

Điểm cần nhớ là **khả năng mount chung của hệ thống lưu trữ không đồng nghĩa với khả năng nhiều tiến trình ứng dụng cùng ghi an toàn**. Muốn chạy nhiều node Nexus, phải dùng kiến trúc HA mà Nexus hỗ trợ, với ranh giới rõ ràng giữa dữ liệu cục bộ của từng node và những dịch vụ dữ liệu được chia sẻ.

## Thư mục dữ liệu Nexus chứa những gì?

`$data-dir` là nơi Nexus lưu trạng thái cần tồn tại qua các lần khởi động và nâng cấp. Trong cài đặt thông thường, thư mục này có thể gồm:

| Thành phần | Vai trò | Lý do cần chú ý khi chạy nhiều node |
|---|---|---|
| `db/` | Cơ sở dữ liệu H2 nhúng lưu metadata như cấu hình repository, người dùng, vai trò và thông tin nội bộ. Thư mục này không được dùng khi cấu hình PostgreSQL bên ngoài. | Cơ sở dữ liệu nhúng gắn với tiến trình Nexus; không thể coi file DB là một cơ sở dữ liệu cluster để nhiều JVM tùy ý cùng ghi. |
| `blobs/` | Blob store dạng filesystem mặc định khi repository được cấu hình dùng đường dẫn tương đối. Nơi này chứa nội dung artifact và dữ liệu liên quan. | Artifact có thể được đặt ở storage dùng chung trong kiến trúc HA, nhưng cần cấu hình blob store theo cách được hỗ trợ; điều đó không có nghĩa toàn bộ `$data-dir` được chia sẻ. |
| `etc/` | Cấu hình runtime và tùy chỉnh của instance. | Mỗi node cần cấu hình nhất quán, nhưng file cấu hình và trạng thái cục bộ vẫn thuộc vòng đời của node. |
| `cache/`, `tmp/`, `log/` | Cache, file tạm và log của ứng dụng. | Đây là dữ liệu hoạt động theo từng instance; chia sẻ cùng một thư mục có thể làm lẫn trạng thái và log giữa các tiến trình. |

Trong container, `/nexus-data` thường được dùng làm điểm mount cho data directory. Tên đường dẫn không làm thay đổi bản chất của dữ liệu bên trong. Nếu nhiều container mount cùng một volume tại `/nexus-data`, chúng đang cùng truy cập cả cấu trúc trạng thái đó, chứ không chỉ cùng nhìn thấy các file artifact.

## Vì sao tăng container bằng cách chia sẻ nguyên thư mục là rủi ro?

### 1. Metadata cần một cơ chế ghi có điều phối

Nexus không chỉ lưu file JAR, npm package hay Docker layer. Ứng dụng còn quản lý metadata để biết artifact thuộc repository nào, phiên bản nào, asset nào, checksum nào và quyền truy cập ra sao. Khi client upload, Nexus phải cập nhật nội dung blob và metadata tương ứng. Khi client tìm kiếm hoặc tải xuống, Nexus dựa vào quan hệ giữa hai phần này.

Với cấu hình mặc định hiện hành, Nexus có thể dùng H2 ở chế độ embedded. H2 chạy trong cùng tiến trình Java với Nexus và phù hợp với workload nhỏ, độc lập. Sonatype nêu rõ H2 không cung cấp HA; mô hình này cũng không được thiết kế cho workload lớn hoặc mức đồng thời cao. Vì vậy, khởi chạy thêm JVM rồi cho chúng cùng truy cập một data directory không tạo ra cơ chế điều phối giao dịch giữa các node.

Một filesystem hỗ trợ nhiều client mở file chỉ giải quyết quyền truy cập ở tầng filesystem. Nó không cung cấp cho Nexus cơ chế phân chia quyền ghi metadata, điều phối tác vụ nền hay đảm bảo một cập nhật blob và một cập nhật metadata luôn được nhìn nhận nhất quán giữa các node.

### 2. Blob store và database là hai phần trạng thái liên quan

Blob store chứa nội dung artifact; database lưu metadata và cấu hình để Nexus quản lý nội dung đó. Hai phần phải mô tả cùng một trạng thái logic. Nếu một lần ghi bị gián đoạn hoặc hai tiến trình thao tác không được điều phối, hệ thống có thể gặp tình huống metadata tham chiếu đến blob chưa được ghi hoàn chỉnh, hoặc blob tồn tại nhưng metadata không còn khớp.

Không nên tự sửa, di chuyển hay xóa file bên trong blob store bằng công cụ filesystem. Nexus đổi tên và tổ chức các file blob theo cơ chế nội bộ; hãy dùng chức năng quản trị và tác vụ được cung cấp bởi Nexus để quản lý nội dung.

### 3. Tác vụ nền cũng cần được kiểm soát

Nexus thực hiện các công việc như lập chỉ mục, dọn dẹp component, compact blob store và các tác vụ bảo trì khác. Nếu nhiều instance độc lập cùng chạy trên một tập file nhưng không tham gia cùng một cơ chế cluster được hỗ trợ, chúng có thể tranh chấp tài nguyên hoặc xử lý cùng trạng thái theo cách không mong muốn. Tăng số container trong trường hợp này có thể làm tăng điểm tranh chấp thay vì tăng thông lượng.

### 4. Volume dùng chung không tự tạo HA

High Availability (HA) có nghĩa là các node được thiết kế để phối hợp, phân phối request và tiếp tục phục vụ khi một node gặp sự cố. Một volume dùng chung chỉ là một thành phần lưu trữ. Nó không cung cấp load balancing, cơ sở dữ liệu dùng chung, cơ chế phối hợp giữa node, kiểm tra sức khỏe hay failover.

## Phân biệt ba cách triển khai

| Cách triển khai | Trạng thái dữ liệu | Kết quả |
|---|---|---|
| Một Nexus node, một data directory bền vững | Một tiến trình quản lý database, cấu hình và blob store của instance. | Mô hình đơn giản, phù hợp khi chưa cần HA. Có thể tăng CPU, RAM, IOPS hoặc dung lượng lưu trữ theo nhu cầu. |
| Nhiều Nexus node cùng mount nguyên một data directory | Nhiều tiến trình độc lập cùng truy cập database nhúng, cấu hình, cache, log, file tạm và blob store trong cùng cây thư mục. | Không phải topology HA được hỗ trợ. Có rủi ro tranh chấp, lỗi và hỏng dữ liệu. Không triển khai theo cách này. |
| Cụm Nexus HA được cấu hình đúng | Mỗi node có vùng lưu trữ cục bộ riêng; các node kết nối tới PostgreSQL bên ngoài và blob store dùng chung đã cấu hình cho HA. | Các node có thể nhận request qua load balancer và phối hợp theo kiến trúc HA của Nexus. |

### Anti-pattern trong Kubernetes

Ví dụ rút gọn dưới đây minh họa cấu hình nguy hiểm: mọi replica của một Deployment đều mount cùng một claim vào `/nexus-data`.

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: nexus
          volumeMounts:
            - name: nexus-data
              mountPath: /nexus-data
      volumes:
        - name: nexus-data
          persistentVolumeClaim:
            claimName: nexus-data
~~~

Kể cả khi storage class cho phép nhiều pod mount volume cùng lúc, điều đó chỉ nói lên khả năng truy cập của storage. Nó không chứng minh Nexus hỗ trợ nhiều instance cùng ghi vào một data directory. Đặc biệt, `ReadWriteMany` không phải là cơ chế khóa giao dịch hay điều phối cluster ở tầng ứng dụng.

## Kiến trúc HA được hỗ trợ hoạt động như thế nào?

Trong kiến trúc HA của Nexus Repository, các node cùng tham gia một cluster trong một trung tâm dữ liệu. Mỗi node chạy một instance Nexus riêng, còn những thành phần cần chia sẻ được đặt ở dịch vụ lưu trữ bên ngoài:

~~~mermaid
flowchart TB
    CI[Build agents và người dùng] --> LB[Load balancer]
    LB --> N1[Nexus node A - sonatype-work riêng]
    LB --> N2[Nexus node B - sonatype-work riêng]
    N1 --> DB[(PostgreSQL dùng chung)]
    N2 --> DB
    N1 --> BS[(Blob store dùng chung)]
    N2 --> BS
~~~

Các thành phần chính có trách nhiệm khác nhau:

- **Load balancer:** kiểm tra node có thể phục vụ hay không và phân phối request tới các node khả dụng.
- **PostgreSQL bên ngoài:** lưu metadata và trạng thái dùng chung của cluster. Database phải có hiệu năng cao và độ trễ thấp vì các node cùng phụ thuộc vào nó.
- **Blob store dùng chung:** lưu artifact để mọi node đang hoạt động có thể truy cập. Sonatype hỗ trợ các backend lưu trữ mạng hoặc object storage theo yêu cầu của từng môi trường; cần chọn cấu hình có độ trễ thấp.
- **Storage cục bộ của từng node:** mỗi instance có vùng `sonatype-work` riêng cho dữ liệu theo node như log, cache và file tạm. Trong triển khai HA trên Kubernetes, mỗi pod nhận vị trí lưu trữ riêng.
- **Các Nexus node:** chạy cùng phiên bản và cùng cấu hình `nexus.properties`; mỗi node cần đủ CPU, RAM và tài nguyên theo yêu cầu hệ thống.

HA yêu cầu entitlement Nexus Repository Pro. Tài liệu Sonatype hiện hành mô tả tối thiểu hai node, load balancer, PostgreSQL bên ngoài và blob store mà các node đang hoạt động đều truy cập được. Các node nên đặt trên phần cứng riêng và trong cùng một vùng hoặc trung tâm dữ liệu để tránh độ trễ database quá cao.

Lưu ý: trong HA, **database được chia sẻ là PostgreSQL; artifact được chia sẻ qua blob store; data directory đầy đủ không được mount chung cho tất cả node**. Đây là ranh giới quan trọng nhất khi thiết kế volume cho Nexus.

## Vì sao thêm node vẫn có giới hạn?

Ngay cả khi đã triển khai HA đúng cách, tăng số node không làm thông lượng tăng tuyến tính. Các node cùng sử dụng một số tài nguyên bên ngoài:

- **Database:** mọi node đều gửi truy vấn và cập nhật tới PostgreSQL. CPU, RAM, IOPS, số kết nối và độ trễ của database có thể trở thành nút thắt.
- **Mạng:** request từ node tới database và blob store đi qua mạng. Băng thông hoặc độ trễ không đủ sẽ làm các node chờ nhau.
- **Blob storage:** upload và download phụ thuộc vào thông lượng, IOPS, độ trễ và giới hạn của backend lưu trữ.
- **Load balancer:** cần cấu hình health check, timeout và phân phối tải phù hợp; nếu cấu hình sai, request có thể dồn vào một node hoặc chuyển tới node không sẵn sàng.
- **Tác vụ nền:** indexing, cleanup và compact vẫn tiêu thụ tài nguyên database, storage và CPU. Cần quan sát tác động của chúng khi tải tăng.

Sonatype cũng lưu ý băng thông mạng và phần cứng database là các yếu tố giới hạn khi tăng số node trong cluster. Vì vậy, trước khi thêm node, hãy đo nơi đang nghẽn: CPU/RAM của Nexus, độ trễ và số kết nối PostgreSQL, thời gian truy cập blob store, băng thông mạng và thời gian phản hồi của client.

HA cũng không thay thế backup. Cụm nhiều node vẫn có thể chịu ảnh hưởng bởi lỗi database, lỗi blob storage, cấu hình sai hoặc thao tác xóa nhầm. Kế hoạch khôi phục phải bảo vệ cả PostgreSQL lẫn blob store và phải kiểm tra tính nhất quán của chúng sau khi restore.

## Cách chọn hướng mở rộng

1. **Xác định database đang dùng.** Kiểm tra phiên bản Nexus và cấu hình data store. Nếu instance đang dùng H2 embedded, xem đây là mô hình đơn node; không tăng replica bằng cách chia sẻ file database.
2. **Xác định nút thắt thực tế.** Theo dõi CPU, heap, bộ nhớ, disk I/O, độ trễ database, dung lượng và độ trễ blob store, network throughput và request latency.
3. **Nếu chỉ cần thêm tài nguyên cho một instance,** giữ một Nexus node và mở rộng CPU, RAM, IOPS hoặc dung lượng storage trong giới hạn được khuyến nghị cho phiên bản đang chạy.
4. **Nếu cần scale-out và HA,** xác nhận entitlement và phiên bản hỗ trợ; chuẩn bị PostgreSQL bên ngoài, blob store dùng chung, storage cục bộ riêng cho từng node và load balancer theo hướng dẫn Sonatype.
5. **Kiểm thử trước production.** Thử upload, download, tìm kiếm, cleanup, restart một node, failover và phục hồi backup trong môi trường kiểm thử. Kiểm tra log và tính nhất quán của metadata với blob store.

Khi chạy một instance đơn lẻ trong Kubernetes, thường đặt `replicas: 1` và gắn một persistent volume bền vững cho data directory. Khi cần HA, hãy triển khai chart hoặc quy trình HA được Sonatype hỗ trợ và cấp storage theo từng node; không chỉ tăng số replica của một Deployment đang mount chung `/nexus-data`.

## Tự kiểm tra

1. Vì sao `ReadWriteMany` của một Persistent Volume không đủ để chứng minh nhiều Nexus container có thể dùng chung `/nexus-data` an toàn?
2. Trong data directory, thành phần nào lưu metadata và thành phần nào lưu nội dung artifact?
3. Trong kiến trúc HA, những thành phần nào được chia sẻ giữa các node và vùng dữ liệu nào phải riêng cho từng node?
4. Vì sao tăng số node HA có thể không cải thiện thời gian phản hồi nếu PostgreSQL hoặc blob storage đã quá tải?

Nếu trả lời được bốn câu hỏi này, bạn đã phân biệt được việc nhân bản container ở tầng điều phối với việc mở rộng một ứng dụng stateful có cơ chế cluster thực sự.

## Tài liệu tham khảo

- [Sonatype: Directories](https://help.sonatype.com/en/directories.html) — cấu trúc installation directory và data directory.
- [Sonatype: Nexus Repository Database](https://help.sonatype.com/en/database-options.html) — lựa chọn H2 embedded và PostgreSQL, giới hạn của H2 và yêu cầu HA.
- [Sonatype: Storage Guide](https://help.sonatype.com/en/storage-guide.html) — quan hệ giữa repository, blob store và group blob store.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — topology cluster, PostgreSQL dùng chung, blob store dùng chung và giới hạn scale.
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — yêu cầu về phiên bản, cấu hình, hạ tầng và lưu trữ theo node.
