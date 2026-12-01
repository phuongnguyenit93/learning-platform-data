# Ghi nhận môi trường, khu vực triển khai và nơi lưu dữ liệu

Trước khi đưa một dịch vụ vào production, đội ngũ cần trả lời được ba câu hỏi tưởng như đơn giản: dịch vụ đang chạy ở những môi trường nào, các thành phần được triển khai tại đâu và dữ liệu được lưu ở đâu? Nếu hồ sơ dịch vụ chỉ ghi tên ứng dụng và URL production, người trực có thể không biết cụm nào đang phục vụ lưu lượng thật, bản sao dữ liệu nằm ở khu vực nào, log có chứa thông tin nhạy cảm hay quy trình khôi phục sẽ đưa dữ liệu trở lại vị trí nào.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Hồ sơ môi trường, khu vực triển khai và nơi lưu dữ liệu cung cấp nền tảng để kiểm tra những năng lực đó. Thông tin này giúp nhóm hiểu phạm vi ảnh hưởng khi một môi trường hoặc khu vực gặp lỗi, xác định phụ thuộc, kiểm tra yêu cầu về dữ liệu và chuẩn bị phương án phục hồi trước khi bàn giao.

## 1. Vì sao hồ sơ vị trí triển khai và dữ liệu quan trọng?

Một dịch vụ thường không nằm trong một máy chủ duy nhất. Nó có thể gồm ứng dụng web, API, worker, cơ sở dữ liệu, hàng đợi, object storage, cache, hệ thống phân tích, log tập trung và nhiều dịch vụ bên ngoài. Các thành phần có thể chạy ở những môi trường, tài khoản, vùng địa lý và mạng khác nhau.

Khi thiếu bản ghi chính xác, đội vận hành có thể gặp các vấn đề sau:

- **Không xác định được phạm vi sự cố:** một region hoặc availability zone ngừng hoạt động nhưng nhóm không biết thành phần nào đang đặt tại đó và chức năng nào bị ảnh hưởng.
- **Khôi phục không đầy đủ:** ứng dụng được triển khai lại nhưng cơ sở dữ liệu, object storage hoặc hàng đợi vẫn ở trạng thái lỗi; bản sao dự phòng lại nằm trong cùng miền lỗi với bản chính.
- **Sai lệch cấu hình giữa các môi trường:** staging không phản ánh production, khiến kết quả kiểm thử không dự đoán được hành vi khi triển khai thật.
- **Rủi ro về dữ liệu:** bản sao lưu, log hoặc dữ liệu phân tích được chuyển đến một vị trí chưa được đánh giá hoặc không đáp ứng chính sách lưu trữ.
- **Bàn giao thiếu thông tin:** người trực không biết tài khoản cloud, cụm, kho dữ liệu, chủ sở hữu hoặc đầu mối hỗ trợ cần liên hệ.

Một hồ sơ tốt giúp trả lời được: thành phần nào chạy ở đâu, dữ liệu nào được tạo và lưu ở đâu, dữ liệu di chuyển qua những ranh giới nào, ai chịu trách nhiệm và bằng chứng nào xác nhận thông tin đó còn đúng.

## 2. Phân biệt môi trường, tài khoản, region, zone và nơi lưu dữ liệu

Các khái niệm này có liên quan nhưng không thể dùng thay thế cho nhau.

| Khái niệm | Ý nghĩa | Ví dụ thông tin cần ghi |
|---|---|---|
| Môi trường (environment) | Ngữ cảnh triển khai phục vụ một mục đích trong vòng đời dịch vụ | development, test, staging, production, disaster recovery |
| Tài khoản hoặc project cloud | Ranh giới quản trị tài nguyên, quyền truy cập, chi phí và chính sách | account ID hoặc project ID, subscription, owner |
| Region | Khu vực địa lý mà nhà cung cấp đặt một tập hợp hạ tầng | mã region, quốc gia hoặc khu vực theo tài liệu nhà cung cấp |
| Availability zone (AZ) hoặc zone | Miền hạ tầng cô lập tương đối bên trong một region | zone chứa workload hoặc bản sao dữ liệu |
| Cluster và runtime | Nơi điều phối hoặc thực thi workload | Kubernetes cluster, VM group, container platform, serverless project |
| Storage location | Vị trí lưu dữ liệu chính, bản sao, snapshot hoặc bản sao lưu | database instance, bucket, volume, backup vault và region tương ứng |
| Data residency | Yêu cầu hoặc cam kết về nơi dữ liệu được lưu trữ, xử lý hoặc truy cập | quốc gia/khu vực được phép, giới hạn chuyển dữ liệu |

**Môi trường** mô tả mục đích sử dụng. **Region và zone** mô tả vị trí hạ tầng. **Storage location** chỉ ra dữ liệu cụ thể được lưu ở đâu. Một môi trường production có thể dùng nhiều region; một region có thể chứa nhiều môi trường hoặc nhiều dịch vụ. Vì vậy, hồ sơ cần thể hiện quan hệ giữa các lớp này thay vì chỉ ghi một tên chung như “cloud production”.

Không nên mặc định rằng hai zone có tên khác nhau chắc chắn thuộc hai miền lỗi độc lập theo cách đội ngũ mong đợi. Cần xác minh ý nghĩa zone theo nhà cung cấp và kiến trúc thực tế. Tương tự, một dịch vụ có nhiều replica trong cùng region chưa chắc chịu được sự cố mất toàn bộ region.

## 3. Lập danh mục môi trường của dịch vụ

Hãy liệt kê mọi môi trường có liên quan đến việc phát triển, kiểm thử, triển khai, vận hành và phục hồi dịch vụ. Tùy kiến trúc, danh mục có thể bao gồm:

- **Development:** nơi phát triển và kiểm tra thay đổi ở phạm vi nhỏ.
- **Test/QA:** nơi chạy kiểm thử tích hợp, kiểm thử hồi quy hoặc kiểm thử chức năng.
- **Staging/Pre-production:** môi trường mô phỏng production để kiểm tra quy trình phát hành và cấu hình gần thực tế.
- **Production:** môi trường phục vụ người dùng hoặc workload thật.
- **Disaster recovery (DR):** hạ tầng hoặc môi trường dự phòng được dùng khi cần chuyển đổi hoặc phục hồi sau thảm họa.
- **Sandbox/ephemeral:** môi trường tạm thời, thử nghiệm hoặc được tạo tự động theo nhánh, pull request hay nhu cầu kiểm thử.

Không phải dịch vụ nào cũng có đủ các môi trường trên. Điều quan trọng là ghi nhận những môi trường thực sự tồn tại và giải thích rõ môi trường nào không áp dụng.

### Những trường cần ghi cho mỗi môi trường

| Trường | Nội dung cần ghi | Lý do vận hành |
|---|---|---|
| Tên và mục đích | Tên chuẩn, mục tiêu sử dụng, người dùng hoặc workload được phép | Tránh nhầm staging với production |
| Chủ sở hữu | Nhóm chịu trách nhiệm, người liên hệ và lịch trực nếu có | Biết ai xử lý khi môi trường gặp lỗi |
| Tài khoản/project | Định danh tài khoản, subscription hoặc project chứa tài nguyên | Xác định ranh giới quản trị và quyền truy cập |
| Region và zone | Region, các zone được sử dụng và cách phân bố workload | Đánh giá vùng lỗi và khả năng chịu sự cố |
| Runtime | Cluster, namespace, VM group, serverless service hoặc nền tảng tương ứng | Xác định nơi ứng dụng thực thi |
| Endpoint và mạng | DNS, ingress, private endpoint, network segment và đường truy cập quản trị | Hỗ trợ kết nối, bảo mật và xử lý sự cố |
| Dữ liệu | Cơ sở dữ liệu, bucket, queue, cache, log và các bản sao liên quan | Xác định dữ liệu đi cùng môi trường |
| Cấu hình và bí mật | Nguồn cấu hình, secret reference, key reference và cách cấp phát | Tránh phụ thuộc vào cấu hình thủ công |
| Triển khai | Pipeline, artifact, phương thức phát hành và cơ chế quay lui | Hiểu cách thay đổi đi vào môi trường |
| Khác biệt đã biết | Những khác biệt có chủ đích so với production | Đánh giá giới hạn của kết quả kiểm thử |

Các endpoint, ID tài khoản và tên tài nguyên có thể được ghi trong hệ thống quản lý nội bộ phù hợp. Không đưa mật khẩu, token, private key hoặc giá trị bí mật vào hồ sơ. Chỉ lưu tham chiếu đến secret manager hoặc quy trình yêu cầu quyền truy cập.

### Kiểm soát ranh giới giữa các môi trường

Tách môi trường giúp giảm nguy cơ thử nghiệm làm ảnh hưởng người dùng thật. Việc tách có thể được thực hiện bằng tài khoản riêng, project riêng, network riêng, cluster riêng, namespace hoặc cơ chế kiểm soát khác. Mức cô lập cần phù hợp với mức độ nhạy cảm của dữ liệu và rủi ro của workload.

Hãy kiểm tra:

- Tài khoản và danh tính từ development/test có thể truy cập tài nguyên production hay không.
- Dữ liệu production có được sao chép sang môi trường không-production không; nếu có, dữ liệu có được ẩn danh hoặc giảm thiểu phù hợp không.
- Secret, khóa mã hóa và cấu hình có được tách theo môi trường không.
- Pipeline có ngăn phát hành nhầm artifact hoặc cấu hình của môi trường này sang môi trường khác không.
- Môi trường tạm thời có thời hạn tồn tại, người sở hữu và quy trình thu hồi tài nguyên không.
- Các phụ thuộc dùng chung có thể tạo đường tác động chéo giữa môi trường hay không.

Một namespace riêng trong cùng cluster có thể hữu ích cho quản lý workload nhưng không nhất thiết tạo ra ranh giới bảo mật hoặc miền lỗi tương đương một cluster hay tài khoản riêng. Cần ghi rõ cơ chế cô lập thực tế và giới hạn của nó.

## 4. Ghi nhận khu vực và topology triển khai

Sau khi xác định môi trường, hãy lập bản đồ nơi các thành phần chạy. Bản đồ cần đủ chi tiết để người vận hành nhận ra đường đi của yêu cầu và vùng ảnh hưởng khi một thành phần bị lỗi.

### Thông tin về footprint triển khai

Với mỗi workload hoặc thành phần quan trọng, ghi:

- Tên thành phần và chức năng nghiệp vụ.
- Môi trường, tài khoản/project và chủ sở hữu.
- Nhà cung cấp hoặc nền tảng vận hành.
- Region, zone và cluster/runtime.
- Số instance/replica, cách phân bố và cơ chế autoscaling.
- Điểm vào lưu lượng, ingress, load balancer, DNS và network boundary.
- Các phụ thuộc nội bộ, dịch vụ bên ngoài và đường kết nối.
- Cơ chế health check, failover, traffic shifting và giới hạn đã biết.
- Nguồn cấu hình triển khai, phiên bản manifest/IaC và thời điểm xác minh gần nhất.

Ghi cả những thành phần có thể không xuất hiện trong sơ đồ ứng dụng chính: DNS, certificate, secrets manager, container registry, message broker, identity provider, monitoring backend và hệ thống quản lý khóa. Khi một phụ thuộc này gặp sự cố, ứng dụng vẫn có thể không hoạt động dù các pod hoặc VM còn khỏe.

### Region, zone và miền lỗi

Region thường đại diện cho một khu vực địa lý rộng; zone là miền hạ tầng riêng biệt bên trong region. Triển khai nhiều zone trong một region có thể giúp chịu được một số lỗi cục bộ, nhưng không tự bảo vệ dịch vụ trước sự cố diện rộng của region, lỗi cấu hình toàn cục hoặc phụ thuộc chung.

Khi đánh giá khả năng chịu lỗi, hãy hỏi:

1. Workload có được phân bố qua những zone nào?
2. Load balancer hoặc cơ chế định tuyến có tiếp tục phục vụ khi một zone mất kết nối không?
3. Cơ sở dữ liệu có replica đồng bộ hoặc bất đồng bộ ở đâu?
4. Nếu mất region, region khác có đủ dữ liệu, dung lượng và cấu hình để nhận tải không?
5. DNS, identity, key management, artifact registry và các phụ thuộc thiết yếu có còn truy cập được trong kịch bản đó không?
6. Việc chuyển vùng đã được diễn tập, có người quyết định và có cách xác nhận phục hồi chưa?

Phân biệt rõ **multi-zone** và **multi-region**. Multi-zone chủ yếu giảm rủi ro từ một zone; multi-region có thể giảm rủi ro mất region nhưng làm tăng độ phức tạp về dữ liệu, độ trễ, nhất quán, định tuyến, chi phí và vận hành. Không nên chọn mô hình đa vùng chỉ để có một sơ đồ đẹp nếu chưa xác định được yêu cầu phục hồi và cách kiểm thử.

### Sơ đồ topology cần thể hiện gì?

Một sơ đồ hữu ích thường thể hiện:

- Ranh giới môi trường và tài khoản/project.
- Region và zone chứa workload.
- Các thành phần phục vụ lưu lượng và đường đi của yêu cầu.
- Database, queue, object storage, cache và vị trí bản sao.
- Kết nối tới hệ thống bên ngoài hoặc nhà cung cấp.
- Ranh giới mạng, đường kết nối riêng/công khai và điểm kiểm soát truy cập.
- Đường chuyển vùng hoặc khôi phục trong kịch bản lỗi.

Ví dụ minh họa dưới đây chỉ thể hiện một kiến trúc giả định; tên region, số lượng zone và thành phần thực tế phải lấy từ hệ thống đang vận hành.

~~~mermaid
flowchart TB
    U[Người dùng] --> DNS[DNS và điểm vào]
    DNS --> LB[Load balancer]
    subgraph PROD[Production - Region chính]
        LB --> APP1[Ứng dụng - Zone A]
        LB --> APP2[Ứng dụng - Zone B]
        APP1 --> DB[(Cơ sở dữ liệu chính)]
        APP2 --> DB
        APP1 --> OBJ[(Object storage)]
        APP2 --> Q[Message queue]
    end
    DB -. sao chép dữ liệu .-> DRDB[(Replica - Region dự phòng)]
    OBJ -. sao chép hoặc backup .-> DROBJ[(Kho dự phòng)]
    subgraph DR[Disaster recovery - Region dự phòng]
        DRDB
        DROBJ
        DRAPP[Workload khôi phục]
    end
    DRAPP -. kích hoạt theo runbook .-> DRDB
~~~

Sơ đồ không thay thế danh mục tài nguyên chi tiết. Mỗi thành phần trên sơ đồ nên liên kết được với định danh tài nguyên, owner và bằng chứng cấu hình để người vận hành có thể kiểm tra.

## 5. Lập danh mục dữ liệu và vị trí lưu trữ

“Dữ liệu của dịch vụ” không chỉ là dữ liệu trong cơ sở dữ liệu chính. Dữ liệu có thể xuất hiện ở nhiều hệ thống trong vòng đời xử lý:

- Cơ sở dữ liệu giao dịch và read replica.
- Object storage chứa tệp tải lên, báo cáo hoặc tài liệu.
- Message queue, event stream và dead-letter queue.
- Cache, search index và bản sao dữ liệu phục vụ truy vấn.
- Backup, snapshot, archive và bản sao phục hồi.
- Log ứng dụng, audit log, trace, metric label và crash dump.
- Data warehouse, data lake, hệ thống phân tích và báo cáo.
- Công cụ hỗ trợ, hệ thống ticket hoặc nền tảng bên thứ ba nhận dữ liệu.
- Bản sao được tạo khi kiểm thử, xử lý hỗ trợ hoặc di chuyển dữ liệu.

Mỗi nơi lưu trữ cần được ghi nhận, kể cả nơi lưu tạm thời. Cache hoặc queue có thể giữ dữ liệu nhạy cảm trong một khoảng thời gian; log và trace có thể vô tình chứa thông tin định danh, nội dung yêu cầu hoặc token nếu ứng dụng ghi log không đúng cách.

### Trường thông tin cần ghi cho từng kho dữ liệu

| Trường | Câu hỏi cần trả lời |
|---|---|
| Tên và mục đích | Kho dữ liệu phục vụ chức năng nào? |
| Loại dữ liệu | Dữ liệu nghiệp vụ, định danh, tài chính, telemetry, tệp hay dữ liệu kỹ thuật? |
| Phân loại và chủ sở hữu | Mức nhạy cảm là gì, ai chịu trách nhiệm về dữ liệu? |
| Hệ thống lưu trữ | Database, bucket, volume, queue, cache, log platform hay dịch vụ bên thứ ba? |
| Vị trí chính | Account/project, region, zone hoặc vị trí vật lý/logical theo khả năng xác minh của nền tảng? |
| Bản sao và backup | Replica, snapshot, backup vault và archive nằm ở đâu? |
| Dòng dữ liệu | Ai tạo, ai đọc, dữ liệu được chuyển đến hệ thống nào? |
| Bảo vệ | Mã hóa khi truyền và khi lưu, key reference, quyền truy cập và audit ra sao? |
| Vòng đời | Thời hạn lưu, điều kiện xóa, archive và cách xử lý bản sao? |
| Phục hồi | RPO, RTO, quy trình restore và lần kiểm thử gần nhất? |
| Bên xử lý | Nhà cung cấp hoặc bên thứ ba nào có thể lưu trữ hay xử lý dữ liệu? |
| Bằng chứng | Tài liệu cấu hình, chính sách, báo cáo kiểm thử và thời điểm xác minh? |

Nên ghi riêng dữ liệu production và dữ liệu non-production. Nếu staging sử dụng bản sao từ production, cần mô tả nguồn, cách giảm thiểu/ẩn danh, người được phép truy cập và thời điểm xóa. Không nên mặc định dữ liệu đã được che một vài trường là không còn nhạy cảm; phải đánh giá khả năng liên kết hoặc tái nhận diện theo bối cảnh sử dụng.

### Phân biệt nơi lưu, nơi xử lý và nơi truy cập

Vị trí dữ liệu không chỉ là nơi đặt database. Cần xem xét ít nhất ba khía cạnh:

- **Nơi lưu trữ:** nơi dữ liệu được ghi bền vững, bao gồm bản chính, replica, backup và archive.
- **Nơi xử lý:** nơi workload đọc, biến đổi, lập chỉ mục, phân tích hoặc tạo dữ liệu dẫn xuất.
- **Nơi truy cập:** vị trí hoặc tổ chức có thể truy cập dữ liệu thông qua người dùng, nhân viên hỗ trợ, dịch vụ hoặc bên xử lý.

Một database có thể đặt tại một region nhưng log được gửi sang region khác; backup có thể được sao chép sang một quốc gia khác; nhóm hỗ trợ ở nơi khác có thể truy cập hệ thống qua công cụ quản trị. Những trường hợp này có ý nghĩa khác nhau đối với bảo mật, quyền riêng tư và yêu cầu lưu trú dữ liệu, nên cần ghi nhận riêng.

### Data residency và chuyển dữ liệu qua biên giới

Data residency mô tả yêu cầu hoặc cam kết về khu vực địa lý mà dữ liệu được lưu trữ hoặc xử lý. Phạm vi yêu cầu cụ thể phụ thuộc loại dữ liệu, hợp đồng, chính sách tổ chức và quy định áp dụng. Vì vậy, không thể kết luận chỉ từ tên region hoặc vị trí database chính.

Khi lập hồ sơ, hãy rà soát:

- Database chính, replica đọc, snapshot và backup.
- Log, trace, telemetry, crash dump và dữ liệu phân tích.
- Dữ liệu được gửi tới nhà cung cấp hỗ trợ, dịch vụ chống gian lận, email, thanh toán hoặc nền tảng quan sát.
- Kết nối quản trị và khả năng truy cập của nhân viên hoặc nhà cung cấp.
- Nơi lưu khóa mã hóa và các giới hạn sử dụng khóa.
- Luồng dữ liệu khi failover, restore, export, import hoặc chuyển nhà cung cấp.

Nếu chính sách yêu cầu dữ liệu phải ở trong một khu vực cụ thể, cần xác minh mọi bản sao và luồng xử lý liên quan. Không nên tự diễn giải nghĩa vụ pháp lý từ một trường cấu hình cloud; hãy ghi rõ yêu cầu đã được chủ sở hữu dữ liệu, bảo mật hoặc pháp chế xác nhận, cùng bằng chứng và phạm vi áp dụng.

## 6. Bảo vệ dữ liệu tại các vị trí đã ghi nhận

Khi biết dữ liệu nằm ở đâu, nhóm có thể kiểm tra cơ chế bảo vệ theo từng lớp.

### Mã hóa và quản lý khóa

Hồ sơ cần cho biết dữ liệu có được mã hóa khi truyền và khi lưu hay không, cơ chế mã hóa do nền tảng quản lý hay tổ chức tự quản lý, khóa nằm trong dịch vụ nào và ai có quyền sử dụng hoặc xoay vòng khóa. Chỉ ghi tham chiếu khóa hoặc key alias; không ghi material của khóa vào hồ sơ.

Đối với dữ liệu nhạy cảm, cần xác minh:

- Kết nối giữa client, service, database và dịch vụ bên ngoài có được bảo vệ phù hợp không.
- Snapshot, backup, archive và bản sao dữ liệu có dùng chính sách mã hóa tương ứng không.
- Quyền giải mã có được giới hạn và ghi audit không.
- Khóa có cơ chế xoay vòng, thu hồi và phục hồi khi cần không.
- Khôi phục dữ liệu có phụ thuộc vào khóa hoặc dịch vụ quản lý khóa ở một region khác không.

### Quyền truy cập và ranh giới mạng

Ghi lại cách workload và con người được cấp quyền truy cập từng kho dữ liệu. Ưu tiên danh tính dịch vụ riêng, quyền tối thiểu cần thiết, xác thực phù hợp, phân tách nhiệm vụ và audit. Xác định đường truy cập từ mạng ứng dụng, mạng quản trị, hệ thống backup và công cụ hỗ trợ.

Một kho dữ liệu không có endpoint công khai vẫn có thể bị truy cập thông qua workload có quyền quá rộng hoặc một đường kết nối riêng chưa được kiểm soát. Hồ sơ cần nêu các ranh giới và chủ thể có thể truy cập, không chỉ trạng thái public/private của endpoint.

### Lưu giữ, xóa và bản sao

Mỗi loại dữ liệu cần có thời hạn lưu và cơ chế xóa phù hợp. Khi xóa một bản ghi ở database chính, dữ liệu có thể vẫn tồn tại trong backup, archive, search index, cache hoặc hệ thống phân tích. Hồ sơ cần nêu cách chính sách lưu giữ được áp dụng cho từng bản sao và giới hạn của việc xóa ngay lập tức.

Đối với backup bất biến hoặc bản sao lưu theo chu kỳ, hãy ghi rõ thời hạn tồn tại và quy trình hết hạn. Khi một bản backup được restore, cần có cách áp dụng lại yêu cầu xóa hoặc chính sách dữ liệu phù hợp trước khi đưa hệ thống trở lại hoạt động.

## 7. Liên kết vị trí dữ liệu với khả năng phục hồi

Một bản đồ triển khai chỉ có giá trị khi nó giúp đội ngũ đưa ra quyết định trong sự cố. Với mỗi kho dữ liệu quan trọng, cần liên kết vị trí lưu trữ với RPO, RTO và cách khôi phục.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được diễn đạt bằng khoảng thời gian giữa thời điểm sự cố và điểm dữ liệu có thể khôi phục.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng về mức có thể sử dụng.

RPO/RTO cần được xác định theo yêu cầu nghiệp vụ và hành trình người dùng. Chúng không tự động bằng tần suất backup hoặc thời gian khởi động lại ứng dụng.

Ví dụ, database có backup mỗi 24 giờ nhưng nghiệp vụ chỉ chấp nhận mất tối đa 15 phút dữ liệu thì chiến lược backup đó chưa đáp ứng RPO. Tương tự, có replica ở region khác nhưng chưa có quy trình chuyển traffic, thông tin xác thực, khóa mã hóa và capacity dự phòng thì chưa chứng minh được RTO.

Với từng thành phần dữ liệu, hãy ghi:

1. Nguồn dữ liệu chính và vị trí của nó.
2. Cơ chế replication, tần suất và độ trễ sao chép.
3. Vị trí backup, thời hạn lưu và cách kiểm tra tính toàn vẹn.
4. RPO/RTO mục tiêu và người phê duyệt.
5. Runbook restore/failover, quyền cần thiết và phụ thuộc.
6. Ngày diễn tập gần nhất, thời gian thực tế và kết quả.
7. Cách xác nhận dữ liệu nhất quán và ứng dụng hoạt động đúng sau khôi phục.

Không dùng trạng thái “backup enabled” làm bằng chứng duy nhất. Chỉ một lần restore thành công trong môi trường phù hợp mới cho thấy đội ngũ có thể đọc bản sao lưu, giải mã, khởi tạo hạ tầng và đưa dữ liệu trở lại trạng thái sử dụng được.

## 8. Cách duy trì hồ sơ chính xác

Hồ sơ chỉ hữu ích khi nó phản ánh cấu hình đang chạy. Cloud resource, cluster, bucket, replica và đường dữ liệu có thể thay đổi thường xuyên; tài liệu cập nhật thủ công dễ trở nên lỗi thời.

### Kết hợp nguồn khai báo và nguồn thực tế

Sử dụng nhiều nguồn để xác minh chéo:

- Infrastructure as Code (IaC), deployment manifest và pipeline cho biết cấu hình mong muốn.
- Cloud inventory, API quản trị hoặc CMDB cho biết tài nguyên hiện có.
- Cấu hình runtime, cluster inventory và service discovery cho biết workload đang chạy.
- Cấu hình database, storage, backup và replication cho biết nơi dữ liệu được lưu.
- Network flow, log, trace và cấu hình tích hợp giúp phát hiện luồng dữ liệu hoặc phụ thuộc.
- Hợp đồng, tài liệu nhà cung cấp và xác nhận của chủ sở hữu giúp làm rõ ràng buộc về dữ liệu.

Không có một nguồn nào luôn phản ánh toàn bộ sự thật. IaC có thể chưa được áp dụng; inventory có thể chứa tài nguyên cũ; dashboard có thể thiếu thành phần mới. Khi có mâu thuẫn, ghi rõ điểm chưa xác minh và giao cho owner xử lý.

### Mẫu cấu trúc hồ sơ

Ví dụ YAML dưới đây minh họa cách tổ chức thông tin. Các giá trị trong ngoặc nhọn là chỗ cần điền từ hệ thống thật; đây không phải cấu hình để triển khai trực tiếp.

~~~yaml
service:
  name: "<service-name>"
  owner: "<owning-team>"
  last_verified_at: "<YYYY-MM-DD>"

environments:
  - name: production
    purpose: "Phục vụ lưu lượng người dùng thật"
    account_or_project: "<account-or-project-id>"
    regions:
      - id: "<region-id>"
        zones:
          - "<zone-id>"
    workloads:
      - name: "<workload-name>"
        runtime: "<cluster-or-runtime>"
        replicas: "<replica-policy>"
        owner: "<team>"

data_stores:
  - name: "<store-name>"
    purpose: "<business-or-technical-purpose>"
    data_classification: "<approved-classification>"
    primary_location: "<account/project/region/resource>"
    replicas:
      - "<replica-location>"
    backups:
      - location: "<backup-vault-and-region>"
        retention: "<approved-retention>"
    encryption:
      at_rest: "<mechanism-or-policy-reference>"
      in_transit: "<mechanism-or-policy-reference>"
      key_reference: "<secret-free-key-reference>"
    rpo: "<approved-target>"
    rto: "<approved-target>"
    owner: "<data-owner>"

data_flows:
  - source: "<source-system>"
    destination: "<destination-system>"
    data: "<data-category>"
    purpose: "<processing-purpose>"
    transfer_region: "<region-or-boundary>"
    protection: "<approved-control-reference>"

evidence:
  deployment_inventory: "<internal-reference>"
  data_flow_map: "<internal-reference>"
  restore_test: "<internal-reference>"
  verified_by: "<responsible-role-or-team>"
~~~

Trong hồ sơ thực tế, có thể tách inventory môi trường, bản đồ dữ liệu và bằng chứng kiểm thử thành các tài liệu liên kết để dễ cập nhật. Dù lưu ở một hay nhiều nơi, mỗi mục cần có owner, thời điểm xác minh và nguồn tham chiếu.

### Quản lý thay đổi

Khi thêm region, chuyển database, tạo replica, thay nhà cung cấp, đổi chính sách backup hoặc đưa một công cụ quan sát mới vào sử dụng, hãy cập nhật hồ sơ cùng thay đổi đó. Nên đưa kiểm tra cập nhật hồ sơ vào quy trình change/release và yêu cầu người thực hiện xác nhận các mục liên quan.

Đặt chu kỳ rà soát định kỳ phù hợp với tốc độ thay đổi và mức độ quan trọng của dịch vụ. Ngoài rà soát định kỳ, cần cập nhật ngay sau các thay đổi làm thay đổi vị trí dữ liệu, ranh giới truy cập, vùng lỗi hoặc phương án khôi phục.

## 9. Ví dụ: hồ sơ triển khai của một dịch vụ đặt hàng

Giả sử một dịch vụ đặt hàng có API, worker xử lý thanh toán, database giao dịch, queue và object storage lưu hóa đơn. Đây là ví dụ giả định để minh họa cách ghi nhận; không đại diện cho một nhà cung cấp hoặc hệ thống cụ thể.

### Danh mục môi trường

| Môi trường | Mục đích | Footprint cần ghi | Dữ liệu |
|---|---|---|---|
| Development | Phát triển API và worker | Project riêng, cluster phát triển, endpoint nội bộ | Dữ liệu tổng hợp hoặc dữ liệu thử nghiệm |
| Staging | Kiểm thử tích hợp và phát hành | Project riêng, runtime gần với production, pipeline release | Dữ liệu giả lập hoặc đã được xử lý phù hợp |
| Production | Xử lý đơn hàng thật | Tài khoản production, workload phân bố nhiều zone, endpoint người dùng | Database giao dịch, queue, hóa đơn và log |
| DR | Phục hồi khi production gặp sự cố diện rộng | Region dự phòng, capacity và quyền truy cập đã chuẩn bị | Replica/backup và object storage dự phòng |

### Danh mục dữ liệu

| Kho | Dữ liệu | Vị trí cần ghi | Câu hỏi readiness |
|---|---|---|---|
| Database giao dịch | Đơn hàng, trạng thái thanh toán | Region chính, zone/cluster, replica và backup | Replica có đủ mới? Restore có đáp ứng RPO/RTO? |
| Queue | Sự kiện tạo đơn và cập nhật thanh toán | Broker/cluster, region và dead-letter queue | Thông điệp có được giữ khi worker dừng? Có thể phát lại an toàn? |
| Object storage | Hóa đơn và tệp đính kèm | Bucket, region, versioning và backup | Bản sao ở đâu? Quyền truy cập và retention thế nào? |
| Log/audit | Sự kiện ứng dụng và thao tác quản trị | Nền tảng log, workspace và region | Có lọt dữ liệu nhạy cảm? Thời hạn lưu bao lâu? |
| Cache | Dữ liệu truy vấn tạm thời | Cluster/region và chính sách TTL | Có thể tái tạo cache? Cache có chứa dữ liệu cần bảo vệ? |

### Những điều ORR có thể phát hiện

Trong buổi Operational Readiness Review, nhóm phát hiện database có replica nhưng backup được lưu cùng miền lỗi với region chính; log ứng dụng được gửi đến một workspace khác mà hồ sơ chưa ghi nhận; staging đang dùng bản sao dữ liệu production chưa có bằng chứng xử lý phù hợp; và runbook DR chưa mô tả cách kiểm tra queue sau khi chuyển vùng.

Các phát hiện này cần được xử lý theo mức độ ảnh hưởng:

1. Xác minh chính sách lưu trữ và chuyển dữ liệu của log workspace, bổ sung owner và region vào hồ sơ.
2. Đánh giá lại vị trí backup, bổ sung bản sao phù hợp với kịch bản mất region và diễn tập restore.
3. Xác nhận dữ liệu dùng ở staging đã được giảm thiểu/ẩn danh theo chính sách và có quy trình xóa.
4. Bổ sung các bước kiểm tra, phát lại hoặc loại bỏ thông điệp trùng trong runbook DR.
5. Chạy lại diễn tập, lưu bằng chứng và cập nhật quyết định readiness.

Khi hoàn thành, người trực có thể lần từ một chức năng nghiệp vụ đến workload, region, kho dữ liệu, bản sao và quy trình khôi phục liên quan. Đó là giá trị vận hành của một hồ sơ có thể kiểm chứng.

## 10. Dùng hồ sơ trong Operational Readiness Review

Hồ sơ môi trường và dữ liệu nên được xem như bằng chứng đầu vào cho ORR. Người đánh giá có thể sử dụng các câu hỏi sau:

### Môi trường và footprint

- Mọi môi trường đang hoạt động đã được liệt kê và có owner chưa?
- Production có được nhận diện rõ trong tài khoản, project, cluster và endpoint không?
- Region, zone và miền lỗi của từng workload quan trọng đã được xác minh chưa?
- Những phụ thuộc dùng chung nào có thể làm nhiều môi trường hoặc nhiều region cùng bị ảnh hưởng?
- Có tài nguyên tạm thời hoặc tài nguyên cũ chưa được quản lý không?

### Dữ liệu và luồng dữ liệu

- Các kho dữ liệu chính, replica, backup, log, cache, queue và analytics đã được liệt kê chưa?
- Phân loại dữ liệu, owner, mục đích xử lý và thời hạn lưu đã rõ chưa?
- Vị trí lưu trữ, xử lý và truy cập có phù hợp với yêu cầu đã được phê duyệt không?
- Các luồng dữ liệu tới bên thứ ba và qua ranh giới địa lý có được ghi nhận không?
- Dữ liệu non-production có nguồn gốc và biện pháp bảo vệ rõ ràng không?

### Phục hồi và vận hành

- RPO/RTO có được phê duyệt cho từng dữ liệu hoặc chức năng quan trọng không?
- Backup và replica có nằm trong miền lỗi phù hợp với kịch bản cần bảo vệ không?
- Đã có bằng chứng restore hoặc failover thành công chưa?
- Người trực có quyền truy cập cần thiết nhưng vẫn theo nguyên tắc tối thiểu không?
- Runbook có mô tả các phụ thuộc về DNS, identity, network, key management và dữ liệu không?
- Hồ sơ có ngày xác minh, người xác minh và nguồn bằng chứng không?

Kết quả ORR cần chỉ rõ phát hiện nào ngăn cản go-live, phát hiện nào có thể chấp nhận có điều kiện và ai có thẩm quyền chấp nhận rủi ro. Những thiếu sót liên quan đến vị trí dữ liệu, chuyển dữ liệu chưa được đánh giá, quyền truy cập không kiểm soát hoặc không thể khôi phục dữ liệu quan trọng cần được xử lý trước khi quyết định triển khai.

## 11. Các lỗi thường gặp khi lập hồ sơ

- **Chỉ ghi region của ứng dụng:** bỏ sót database, backup, log, queue, cache và dịch vụ bên thứ ba.
- **Gộp region với zone:** kết luận sai về khả năng chịu lỗi hoặc mức độ độc lập của hạ tầng.
- **Ghi tên chung thay cho định danh:** ví dụ chỉ ghi “production cluster” mà không có account/project, cluster ID hoặc tham chiếu inventory.
- **Coi staging giống production:** không ghi những khác biệt về dữ liệu, network, capacity, quyền và phụ thuộc.
- **Bỏ qua dữ liệu dẫn xuất:** quên search index, báo cáo, trace, crash dump và bản sao tạm thời.
- **Chỉ ghi vị trí lưu mà bỏ qua nơi xử lý/truy cập:** bỏ sót luồng chuyển dữ liệu và bên xử lý.
- **Đưa bí mật vào tài liệu:** lưu token, password hoặc key material thay vì tham chiếu tới nơi quản lý bí mật.
- **Coi backup là đã có DR:** chưa kiểm thử restore, chưa chuẩn bị quyền, capacity, DNS, khóa và quy trình chuyển vùng.
- **Không ghi thời điểm xác minh:** không biết thông tin còn phản ánh trạng thái hiện tại hay không.
- **Không gắn owner:** phát hiện sai lệch nhưng không có ai chịu trách nhiệm cập nhật.

Hãy ưu tiên độ chính xác, khả năng truy vết và tính cập nhật. Một hồ sơ ngắn nhưng có định danh và bằng chứng rõ ràng hữu ích hơn một sơ đồ lớn không thể đối chiếu với hệ thống thật.

## 12. Checklist trước khi bàn giao

Trước khi chuyển dịch vụ cho đội vận hành, hãy xác nhận:

- [ ] Mọi môi trường hiện có được liệt kê cùng mục đích, owner và ranh giới truy cập.
- [ ] Tài khoản/project, region, zone, cluster và endpoint quan trọng có định danh hoặc tham chiếu kiểm chứng.
- [ ] Topology thể hiện workload, phụ thuộc, network boundary và phương án chuyển vùng.
- [ ] Các kho dữ liệu gồm database, replica, queue, cache, object storage, log, backup và analytics đã được ghi nhận.
- [ ] Vị trí lưu trữ, xử lý, truy cập và các luồng chuyển dữ liệu đã được xác minh.
- [ ] Phân loại dữ liệu, owner, retention, encryption và key reference đã rõ.
- [ ] Dữ liệu non-production có nguồn gốc và biện pháp bảo vệ phù hợp.
- [ ] RPO/RTO có cơ sở, owner phê duyệt và bằng chứng restore/failover.
- [ ] Runbook chỉ ra các phụ thuộc về dữ liệu, network, DNS, identity và key management.
- [ ] Hồ sơ có nguồn tham chiếu, người xác minh và ngày cập nhật gần nhất.

## Kết luận

Ghi nhận môi trường, khu vực triển khai và nơi lưu dữ liệu giúp đội ngũ hiểu dịch vụ thực sự được tạo thành từ những thành phần nào, chạy ở đâu và dữ liệu di chuyển qua những ranh giới nào. Hồ sơ cần bao phủ cả môi trường phát triển và production, footprint theo region/zone, kho dữ liệu chính và phụ, bản sao, backup, log, luồng tích hợp và yêu cầu phục hồi.

Khi thông tin có owner, định danh, nguồn bằng chứng và thời điểm xác minh, nó trở thành công cụ vận hành hữu ích. Đội ngũ có thể đánh giá vùng ảnh hưởng, kiểm tra yêu cầu dữ liệu, chuẩn bị failover và tổ chức Operational Readiness Review dựa trên trạng thái hệ thống có thể kiểm chứng trước khi bàn giao an toàn.
