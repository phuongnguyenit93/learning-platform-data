# Diễn tập lỗi node, cơ sở dữ liệu và hệ thống lưu trữ

Khả năng sẵn sàng của Sonatype Nexus Repository phụ thuộc vào ba thành phần cùng hoạt động: các node chạy ứng dụng, cơ sở dữ liệu lưu metadata và cấu hình, cùng blob store lưu nội dung artifact. Một node có thể vẫn chạy trong khi database hoặc storage đã mất kết nối; ngược lại, database và blob store vẫn nguyên vẹn nhưng người dùng không truy cập được nếu toàn bộ node ứng dụng ngừng hoạt động. Vì vậy, diễn tập lỗi cần kiểm tra từng thành phần, đường kết nối giữa chúng và khả năng phục hồi của pipeline build/phát hành.

Mục tiêu của bài thực hành là xây dựng và chạy được một cuộc diễn tập có kiểm soát cho ba loại sự cố: mất node, mất database và mất hệ thống lưu trữ. Sau mỗi tình huống, nhóm vận hành phải xác định được ảnh hưởng tới tải artifact, khôi phục dịch vụ theo runbook và chứng minh dữ liệu có thể sử dụng được.

## 1. Mô hình thành phần và phạm vi diễn tập

Nexus Repository quản lý thông tin component, asset, repository và cấu hình trong database; các tệp nhị phân được lưu trong blob store. Với triển khai PostgreSQL, database thường là dịch vụ ngoài Nexus. Blob store có thể là thư mục trên filesystem, network storage hoặc object storage được hỗ trợ. Các node ứng dụng xử lý yêu cầu từ người dùng và công cụ CI/CD.

```mermaid
flowchart LR
    CI[Pipeline CI/CD và người dùng] --> LB[Load balancer]
    LB --> N1[Nexus node A]
    LB --> N2[Nexus node B]
    N1 --> DB[(PostgreSQL)]
    N2 --> DB
    N1 --> BS[(Blob store dùng chung)]
    N2 --> BS
```

Trong mô hình một node, node ứng dụng, database nhúng và blob store có thể cùng nằm trên một máy hoặc cùng phụ thuộc vào một miền lỗi. Khi máy đó hỏng, toàn bộ dịch vụ có thể ngừng. Trong mô hình High Availability (HA), nhiều node Nexus chạy sau load balancer và cùng truy cập một PostgreSQL bên ngoài cùng blob store dùng chung. HA của Nexus Repository là tính năng phụ thuộc license/entitlement; triển khai HA cần tối thiểu hai node và phải đáp ứng yêu cầu phiên bản, database, storage và hạ tầng của Sonatype. Nexus Repository không hỗ trợ PostgreSQL active/active; phương án database dự phòng phải tuân theo mô hình failover được hỗ trợ.

Phạm vi của mỗi lần diễn tập cần ghi rõ:

- Môi trường và phiên bản Nexus Repository, loại license, topology node, database và blob store.
- Repository và luồng CI/CD được phép kiểm thử, ví dụ Maven hosted/group, npm proxy/group hoặc Docker hosted/proxy.
- Thành phần sẽ bị tác động, cách tạo lỗi, thời lượng tối đa và người có quyền dừng diễn tập.
- Mục tiêu RTO, RPO, tỷ lệ lỗi và độ trễ tối đa chấp nhận được.

Không giả định mọi triển khai Nexus đều có HA. Nếu hệ thống chỉ có một node, kết quả diễn tập phải phản ánh thời gian khôi phục từ backup hoặc từ máy dự phòng, thay vì kỳ vọng load balancer chuyển sang node khác.

## 2. Xác định RTO, RPO và tiêu chí thành công

**RTO (Recovery Time Objective)** là khoảng thời gian tối đa cho phép từ lúc dịch vụ gặp sự cố đến khi đạt lại mức phục vụ đã thống nhất. Nhóm cần định nghĩa rõ “phục vụ được” nghĩa là gì: chỉ đăng nhập được, tải artifact được, hay cả đọc và ghi artifact đều hoạt động.

**RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể mất, thường được biểu diễn bằng khoảng thời gian từ thời điểm khôi phục đến thời điểm dữ liệu cuối cùng có thể bảo đảm. Với Nexus, RPO không thể đánh giá chỉ dựa trên bản backup database. Database chứa tham chiếu và metadata của artifact, còn byte của artifact nằm trong blob store. Hai phần phải được backup hoặc replicate tại các recovery point tương ứng; nếu chúng lệch nhau, metadata có thể trỏ tới blob không tồn tại hoặc blob có thể không còn metadata tương ứng.

Trước diễn tập, thống nhất tiêu chí đo lường, chẳng hạn:

| Chỉ số | Cách đo | Ví dụ tiêu chí |
|---|---|---|
| RTO | Thời gian từ lúc kích hoạt lỗi đến khi các phép thử bắt buộc thành công | Không vượt mục tiêu dịch vụ đã phê duyệt |
| RPO | So sánh artifact và metadata còn lại với mốc dữ liệu trước sự cố | Không vượt khoảng mất dữ liệu cho phép |
| Tính sẵn sàng | Tỷ lệ request thành công, mã lỗi và thời gian gián đoạn | Không có lỗi kéo dài sau thời gian failover dự kiến |
| Tính toàn vẹn | Tải artifact mẫu và so sánh checksum | Checksum khớp với giá trị ghi nhận trước diễn tập |
| Khả năng build | Chạy pipeline thử với repository liên quan | Các bước resolve dependency, publish và pull hoàn tất |

Các con số trong bảng phải được thay bằng SLO/RTO/RPO thực tế của tổ chức. Không dùng một ngưỡng mẫu làm cam kết mặc định cho mọi hệ thống.

## 3. Chuẩn bị trước khi tạo lỗi

### 3.1. Dùng môi trường và dữ liệu kiểm thử phù hợp

Ưu tiên staging có topology, phiên bản, cấu hình load balancer, database và storage gần với production. Dùng artifact kiểm thử riêng, tài khoản riêng và pipeline canary. Nếu phải diễn tập trên production, cần có cửa sổ thay đổi được phê duyệt, phạm vi tác động nhỏ, người trực vận hành và điều kiện dừng rõ ràng.

Không tạo lỗi bằng cách xóa thư mục blob, sửa trực tiếp database, thay đổi quyền trên dữ liệu thật hoặc ngắt đồng thời nhiều thành phần. Những thao tác này có thể biến bài diễn tập thành sự cố mất dữ liệu.

### 3.2. Kiểm tra backup và khả năng restore

Trước khi bắt đầu, xác nhận backup bao gồm:

1. Database đang dùng, ví dụ PostgreSQL hoặc H2 theo cấu hình triển khai.
2. Blob store tương ứng với database tại cùng mốc phục hồi.
3. Dữ liệu filesystem cần thiết của Nexus, chẳng hạn cấu hình, node ID và các tệp dữ liệu được yêu cầu theo hướng dẫn backup của phiên bản.
4. Cấu hình hạ tầng cần để dựng lại dịch vụ: phiên bản ứng dụng, biến môi trường, chứng thư, thông tin kết nối và cấu hình load balancer. Bí mật phải được lưu trong kho secrets phù hợp, không đưa vào báo cáo diễn tập.

Với triển khai PostgreSQL, Sonatype khuyến nghị dùng công cụ backup của PostgreSQL hoặc dịch vụ database của nhà cung cấp hạ tầng. Lập lịch backup database và blob store gần cùng thời điểm. Nexus Repository không cung cấp global read-only mode cho triển khai PostgreSQL; nếu cần mức nhất quán cao nhất giữa database và blob store, cần dừng Nexus trong cửa sổ backup theo quy trình đã kiểm thử. Backup chỉ được xem là đáng tin cậy sau khi đã thử restore trên môi trường riêng.

### 3.3. Ghi nhận trạng thái nền

Tạo một artifact kiểm thử trong hosted repository, ghi lại tọa độ, kích thước và SHA-256; sau đó tải artifact qua đường truy cập mà pipeline thường dùng, chẳng hạn group repository. Với Docker, ghi lại image digest. Ghi nhận thêm:

- Số node đang healthy và trạng thái backend trên load balancer.
- Kết nối, vai trò primary/standby và độ trễ replication của database.
- Dung lượng trống, độ trễ đọc/ghi và trạng thái kết nối của từng blob store.
- Tỷ lệ HTTP 4xx/5xx, latency, log lỗi ứng dụng và kết quả pipeline canary.
- Thời điểm bắt đầu, người điều phối, người quan sát và điều kiện dừng.

Chuẩn bị sẵn cách khôi phục cấu hình, đưa node vào/ra load balancer và liên hệ nhóm quản trị database/storage. Mỗi lần chỉ tạo một loại lỗi để xác định được nguyên nhân và quan hệ phụ thuộc.

## 4. Diễn tập lỗi node ứng dụng

Lỗi node có thể xuất phát từ máy ảo hoặc máy vật lý hỏng, tiến trình Nexus dừng, lỗi hệ điều hành, cạn tài nguyên hoặc node mất kết nối tới database/blob store.

### Cách diễn tập

1. Xác nhận các node còn lại đủ năng lực xử lý tải dự kiến. Kiểm tra health check và chính sách loại backend lỗi khỏi load balancer.
2. Trong staging, drain một node khỏi load balancer để ngừng nhận request mới; sau đó dừng tiến trình hoặc máy ảo của node đó theo phương án fault injection đã thống nhất.
3. Theo dõi load balancer, log và metric. Xác nhận request mới được chuyển tới node khỏe, không có vòng lặp retry bất thường và không làm quá tải các node còn lại.
4. Từ máy kiểm thử, tải artifact đã ghi nhận checksum, resolve dependency qua repository group và chạy pipeline canary. Nếu phạm vi bao gồm publish, gửi một artifact thử vào hosted repository rồi tải lại để kiểm tra.
5. Khởi động hoặc dựng lại node lỗi. Xác minh đúng phiên bản, cấu hình, quyền truy cập, kết nối PostgreSQL và blob store; chỉ đưa node trở lại load balancer sau khi health check đạt yêu cầu.
6. Kiểm tra log sau khi node tái gia nhập, xác nhận không còn lỗi lặp lại và tải thử artifact qua node vừa phục hồi.

### Kết quả mong đợi

Trong cluster HA đúng cấu hình, mất một node không làm mất dữ liệu artifact vì các node còn lại cùng truy cập database và blob store dùng chung. Người dùng có thể thấy một khoảng gián đoạn ngắn hoặc latency tăng khi load balancer chuyển hướng. Diễn tập đạt khi dịch vụ còn lại đáp ứng RTO/SLO, node lỗi được loại khỏi luồng request và có thể tái gia nhập an toàn.

Với triển khai một node, dừng node thường làm Nexus không khả dụng. Khi đó, cần đo thời gian dựng máy thay thế và restore dữ liệu/cấu hình theo runbook. Không ghi nhận kết quả là “failover thành công” nếu thực tế nhóm chỉ khởi động lại cùng máy sau khi lỗi biến mất.

## 5. Diễn tập lỗi cơ sở dữ liệu

Database lưu metadata và cấu hình mà Nexus cần để tra cứu repository, component và asset. Vì vậy, node ứng dụng vẫn chạy không có nghĩa Nexus vẫn phục vụ được khi database mất kết nối. Lỗi database có thể làm toàn bộ dịch vụ ngừng hoặc làm các thao tác đọc/ghi thất bại.

### Cách diễn tập failover database

1. Xác định primary, standby/read replica, cơ chế failover của nhà cung cấp và cách ứng dụng lấy endpoint ghi. Xác nhận mô hình này nằm trong cấu hình được hỗ trợ; không thiết kế PostgreSQL active/active cho Nexus.
2. Trong staging, mô phỏng mất primary hoặc gián đoạn kết nối database theo cơ chế được cung cấp bởi nền tảng. Không xóa volume hay sửa dữ liệu database để tạo lỗi.
3. Ghi nhận thời điểm ứng dụng bắt đầu báo lỗi kết nối, ảnh hưởng lên request và trạng thái health check. Kiểm tra health check có phản ánh việc database không sẵn sàng hay chỉ kiểm tra tiến trình JVM.
4. Kích hoạt failover database theo runbook của dịch vụ PostgreSQL. Xác nhận endpoint đã trỏ tới primary có quyền ghi, database chấp nhận kết nối và các node Nexus thiết lập lại connection pool.
5. Thực hiện phép thử đọc artifact, ghi artifact thử và chạy pipeline canary. Kiểm tra metadata, checksum và log để chắc chắn ứng dụng không chỉ “xanh” ở mức tiến trình mà đã thao tác được với repository.

### Khi phải restore database từ backup

Nếu failover không khôi phục được database hoặc database bị hỏng, dùng quy trình phục hồi đã thử nghiệm. Trình tự tổng quát là:

1. Dừng các node Nexus để tránh ghi thêm trong khi phục hồi.
2. Chọn recovery point đã xác định và restore PostgreSQL bằng công cụ PostgreSQL hoặc dịch vụ của nhà cung cấp.
3. Restore blob store tương ứng với cùng recovery point và phục hồi các dữ liệu filesystem cần thiết.
4. Kiểm tra quyền truy cập, cấu hình và tính toàn vẹn của database/storage trước khi khởi động Nexus.
5. Khởi động dịch vụ theo runbook, kiểm tra log, tải artifact mẫu và xác nhận metadata khớp với dữ liệu thực tế.
6. Nếu database và blob store không đồng bộ, dừng các tác vụ có thể thay đổi dữ liệu và thực hiện quy trình reconciliation theo hướng dẫn Sonatype, có sự tham gia của Sonatype Support khi cần.

Không tự viết SQL để sửa metadata hoặc xóa blob “mồ côi”. Với bản self-hosted từ Nexus Repository 3.90.0, Recovery Mode hỗ trợ kiểm soát các tác vụ có thể xung đột trong quá trình đối soát; quy trình này yêu cầu quyền quản trị, backup database trước khi sửa và cần tham khảo Support. Các tác vụ sửa dữ liệu đã thay đổi tên qua các phiên bản; ở các bản cũ, phải kiểm tra release notes và hướng dẫn đúng phiên bản trước khi chạy. Sonatype đã ghi nhận vấn đề có thể xóa asset hợp lệ ở một số bản 3.83.0–3.89.1 và nêu bản 3.90.0 là bản sửa lỗi; không chạy lại tác vụ sửa dữ liệu trên bản bị ảnh hưởng khi chưa xác nhận hướng dẫn nâng cấp/khắc phục.

### Kết quả mong đợi

Diễn tập failover đạt khi database primary được chuyển đổi theo quy trình, Nexus kết nối lại trong RTO và các thao tác đọc/ghi thành công. Diễn tập restore đạt khi database và blob store được phục hồi về các mốc tương ứng, artifact mẫu tải được với checksum đúng và không còn sai lệch chưa được xử lý. Nếu không chứng minh được tính toàn vẹn, dịch vụ chưa được xem là phục hồi hoàn toàn dù giao diện quản trị đã truy cập được.

## 6. Diễn tập lỗi blob store hoặc storage nền

Blob store chứa nội dung nhị phân của artifact. Nếu blob store không truy cập được, Nexus có thể vẫn khởi động và database vẫn hoạt động nhưng thao tác tải hoặc publish artifact bị lỗi. Phạm vi ảnh hưởng phụ thuộc repository nào dùng blob store đó và storage là local filesystem, NFS hay object storage.

### Cách diễn tập

1. Lập bản đồ repository tới blob store tương ứng; xác định node nào truy cập storage, mount point/bucket, quyền IAM hoặc thông tin xác thực và cơ chế replica/failover đã cấu hình.
2. Trong staging, mô phỏng storage không truy cập được bằng cách chặn kết nối tới endpoint kiểm thử hoặc dùng cơ chế failover của nhà cung cấp. Với filesystem/NFS, dùng volume thử nghiệm riêng; không unmount volume đang chứa dữ liệu production.
3. Kiểm tra tải artifact đã tồn tại, publish artifact mới và các pipeline sử dụng repository bị ảnh hưởng. Ghi lại lỗi truy cập, latency và ảnh hưởng tới từng repository.
4. Nếu có replica hoặc object storage failover, xác nhận dữ liệu đã replicate tới đích, chuyển theo runbook và kiểm tra quyền, endpoint, region, bucket/container cùng cấu hình mã hóa.
5. Nếu không có replica sẵn sàng, phục hồi volume hoặc object data từ backup đã xác minh. Không tạo blob store rỗng rồi trỏ repository production sang đó.
6. Sau khi storage hoạt động, tải lại artifact mẫu, kiểm tra checksum và chạy pipeline canary. Kiểm tra log để xác nhận lỗi I/O, timeout và permission đã hết.

Giao diện Blob Stores có chỉ báo trạng thái và dung lượng, nhưng trạng thái hiển thị không cập nhật tức thời khi blob store mất kết nối sau lúc Nexus khởi động. Vì vậy, không dùng riêng biểu tượng xanh/đỏ trong giao diện làm bằng chứng storage đang khỏe. Kết hợp phép thử đọc/ghi thực tế, metric của storage, giám sát network và log của Nexus.

### Kết quả mong đợi

Diễn tập đạt khi Nexus truy cập được storage dự phòng hoặc storage đã phục hồi, artifact tải về có checksum đúng và thao tác publish hoạt động trở lại. Nếu metadata còn nhưng blob đã mất, hoặc blob còn nhưng metadata không còn, cần xử lý sai lệch bằng quy trình reconciliation được hỗ trợ. Việc object storage có bản sao không tự động chứng minh Nexus sẽ failover; phải kiểm tra cơ chế chuyển endpoint, replication lag và quyền truy cập trong một cuộc diễn tập riêng.

## 7. Ma trận tình huống và phản ứng

| Thành phần gặp lỗi | Ảnh hưởng thường gặp | Phản ứng chính | Bằng chứng phục hồi |
|---|---|---|---|
| Một node trong cluster HA | Giảm công suất; request có thể tăng latency trong lúc chuyển hướng | Load balancer loại node lỗi; sửa hoặc thay node rồi cho tái gia nhập | Node còn lại phục vụ được; node mới healthy; pipeline và checksum đạt |
| Node duy nhất | Nexus ngừng phục vụ | Dựng lại máy/tiến trình và restore theo runbook | Thời gian restore nằm trong RTO; artifact mẫu đọc được |
| PostgreSQL primary | Nexus thường mất khả năng phục vụ đầy đủ | Failover sang primary dự phòng; nếu cần thì restore database và dữ liệu liên quan | Kết nối ghi hoạt động; metadata và artifact nhất quán |
| Blob store dùng chung | Artifact thuộc storage đó có thể không tải hoặc publish được trên mọi node | Khôi phục storage hoặc chuyển sang replica đã đồng bộ | Đọc/ghi artifact và checksum đạt qua các node |
| Disk/volume của một node | Node có thể dừng hoặc không khởi động được | Thay volume/máy; xác minh dữ liệu node-local cần thiết | Node khởi động và gia nhập cluster an toàn |
| Mất cả vùng/hạ tầng | Nhiều node và dependency có thể cùng mất | Kích hoạt kế hoạch DR sang vùng dự phòng | Database, blob store, DNS/load balancer và pipeline hoạt động tại vùng DR |

## 8. Quy trình điều phối một buổi diễn tập

1. **Mở diễn tập:** công bố phạm vi, người điều phối, người quan sát, cửa sổ kiểm thử và điều kiện dừng. Chụp lại trạng thái nền và xác nhận backup có thể restore.
2. **Tạo đúng một lỗi:** ghi lại thời điểm bắt đầu, thao tác tạo lỗi và thành phần bị ảnh hưởng. Không mở rộng phạm vi khi chưa hiểu kết quả.
3. **Quan sát và đo:** theo dõi request, latency, log, metric node/database/storage và kết quả pipeline. Ghi nhận thời điểm phát hiện, thời điểm bắt đầu failover và thời điểm dịch vụ đạt lại tiêu chí.
4. **Khôi phục:** thực hiện runbook tương ứng; nếu phải chuyển vai trò database hoặc storage, xác nhận endpoint và quyền ghi trước khi cho Nexus hoạt động bình thường.
5. **Xác minh dữ liệu:** tải artifact kiểm thử, so sánh checksum, kiểm tra metadata và chạy lại pipeline đại diện cho luồng phát hành.
6. **Đóng diễn tập:** trả hạ tầng về trạng thái mục tiêu, bật lại các giám sát/tác vụ đã tạm dừng, kiểm tra không còn lỗi tồn dư và ghi lại thời gian thực tế.
7. **Cập nhật runbook:** ghi rõ bước thiếu, quyền truy cập còn thiếu, cảnh báo phát hiện chậm, thời gian chờ failover và hành động cải thiện có người phụ trách cùng hạn hoàn thành.

Nếu phát hiện sai lệch dữ liệu, lỗi không thể kiểm soát, vượt ngưỡng dừng hoặc ảnh hưởng ngoài phạm vi, dừng fault injection và chuyển sang quy trình xử lý sự cố. Không tiếp tục thử thêm tình huống để “xem chuyện gì xảy ra”.

## 9. Mẫu biên bản kết quả

| Trường | Nội dung cần ghi |
|---|---|
| Mã diễn tập / thời điểm | Mã sự kiện, ngày giờ bắt đầu và kết thúc |
| Phiên bản / topology | Phiên bản Nexus, loại license, số node, database, blob store |
| Tình huống | Node, database, storage hoặc mất vùng; cách tạo lỗi |
| RTO / RPO mục tiêu | Ngưỡng đã được phê duyệt trước buổi diễn tập |
| Kết quả đo | Thời gian phát hiện, thời gian failover/restore, lỗi và latency |
| Kiểm tra dữ liệu | Artifact, repository, checksum và kết quả pipeline |
| Kết luận | PASS / FAIL / PARTIAL cùng bằng chứng |
| Hành động tiếp theo | Vấn đề, người phụ trách, thời hạn và cách xác minh |

Một buổi diễn tập chỉ có giá trị khi nhóm có thể lặp lại quy trình và đưa ra bằng chứng. Việc node tự khởi động lại, database báo healthy hoặc dashboard chuyển sang màu xanh chưa đủ để kết luận Nexus Repository đã phục hồi; cần chứng minh các client CI/CD thực sự đọc, ghi và sử dụng được artifact.

## Tài liệu tham khảo

- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — mô hình triển khai và các tình huống lỗi node, database, disk.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — các thành phần và điều kiện của cluster HA.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — phạm vi backup theo loại database và storage.
- [Sonatype: Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — trình tự backup/restore và yêu cầu đồng bộ recovery point.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — dữ liệu database, blob store và filesystem cần bảo vệ.
- [Sonatype: Blob Stores](https://help.sonatype.com/en/blob-stores.html) — trạng thái, loại storage và lưu ý giám sát blob store.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) và [Recovery Mode](https://help.sonatype.com/en/recovery-mode.html) — quy trình đối soát dữ liệu theo phiên bản.
- [Sonatype: Nexus Repository 3.90.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) — thay đổi liên quan tới Recovery Mode và tác vụ sửa dữ liệu.
