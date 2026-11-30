# Phân biệt một node có khả năng phục hồi với cụm sẵn sàng cao

Trong chuỗi build và phát hành, Sonatype Nexus Repository là nơi lưu trữ, lưu đệm và phân phối artifact cho các công cụ như Maven, npm và Docker. Các repository kiểu hosted, proxy và group có thể phục vụ nhiều nhóm phát triển cùng lúc. Khi Nexus ngừng hoạt động, pipeline có thể không tải được dependency, không đẩy được package mới hoặc không lấy được image để triển khai. Vì vậy, thiết kế tính sẵn sàng cần trả lời hai câu hỏi: dịch vụ có tiếp tục phục vụ khi một thành phần hỏng hay không, và nếu phải khôi phục thì cần bao lâu, có thể mất dữ liệu đến mức nào?

Một node có khả năng phục hồi và một cụm sẵn sàng cao đều giúp giảm tác động của sự cố, nhưng giải quyết vấn đề theo cách khác nhau. Một node có khả năng phục hồi dựa vào backup, quy trình restore hoặc khởi động một node thay thế sau khi node chính hỏng. Cụm high availability (HA) chạy nhiều node Nexus đồng thời và chuyển yêu cầu sang node còn khỏe. Muốn chọn đúng mô hình, cần hiểu rõ phạm vi bảo vệ, các phụ thuộc dùng chung và mục tiêu RTO/RPO.

## 1. Tính sẵn sàng, khả năng phục hồi và mục tiêu RTO/RPO

**Tính sẵn sàng (availability)** mô tả khả năng hệ thống nhận và xử lý yêu cầu trong khoảng thời gian cần phục vụ. **Khả năng phục hồi (recoverability)** là khả năng đưa hệ thống và dữ liệu trở lại trạng thái có thể sử dụng sau sự cố. **Khả năng chịu lỗi (fault tolerance)** là khả năng tiếp tục cung cấp dịch vụ khi một lỗi đã xảy ra, thường nhờ có thành phần dự phòng.

Ba khái niệm này liên quan nhưng không thay thế nhau. Backup tốt giúp phục hồi dữ liệu sau khi ổ đĩa hỏng hoặc dữ liệu bị xóa nhầm, nhưng trong lúc dừng Nexus để restore thì người dùng vẫn không truy cập được. Cụm HA có thể tiếp tục phục vụ khi một node ứng dụng hỏng, nhưng không tự khôi phục được dữ liệu đã bị xóa khỏi blob store dùng chung.

Hai chỉ số thường dùng để xác định yêu cầu phục hồi là:

- **RTO (Recovery Time Objective)**: khoảng thời gian gián đoạn tối đa mà tổ chức chấp nhận. Ví dụ, RTO hai giờ nghĩa là cần đưa dịch vụ trở lại hoạt động trong vòng hai giờ kể từ khi xảy ra sự cố.
- **RPO (Recovery Point Objective)**: lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian tính từ thời điểm xảy ra sự cố đến bản sao lưu hoặc bản sao dữ liệu nhất quán gần nhất. RPO một giờ có nghĩa là tổ chức chấp nhận khả năng phải nhập lại các thay đổi trong tối đa một giờ gần nhất.

RTO và RPO là mục tiêu vận hành, không phải cam kết tự động có được khi cài thêm một máy chủ. Cần đo thời gian phát hiện lỗi, cấp phát hạ tầng, khôi phục database, gắn storage, khởi động Nexus và xác minh repository. RPO phụ thuộc vào cách sao lưu hoặc nhân bản database và blob store, cũng như độ bền của các giao dịch đang diễn ra.

## 2. Một node có khả năng phục hồi

### 2.1. Một node kèm backup và restore

Trong mô hình cơ bản, một instance Nexus đang hoạt động nhận toàn bộ lưu lượng. Instance đó sử dụng database để lưu metadata và cấu hình, đồng thời dùng blob store để lưu nội dung artifact. Khi máy chủ, hệ điều hành, tiến trình Nexus hoặc ổ đĩa gặp lỗi, dịch vụ có thể ngừng hoàn toàn.

Backup tạo ra một điểm khôi phục để quản trị viên dựng lại dịch vụ. Đây là mô hình **một node đang chạy với bản backup dự phòng (cold backup)**. Bản backup có thể được lưu ở storage hoặc vị trí khác để giảm nguy cơ mất cùng máy chủ chính. Mô hình này phù hợp với dịch vụ có mức độ quan trọng vừa phải, có thể chấp nhận thời gian dừng để khôi phục và có ngân sách hạ tầng hạn chế.

Một bản backup Nexus cần bảo vệ đồng bộ các phần dữ liệu có liên hệ với nhau:

1. **Database** chứa metadata và cấu hình repository.
2. **Blob store** chứa nội dung artifact thực tế.
3. **Dữ liệu và cấu hình của node**, bao gồm node ID cần thiết cho một số chức năng quản lý storage và báo cáo.
4. **Cấu hình triển khai và ứng dụng** cần để dựng lại đúng phiên bản, plugin, chứng thư, biến môi trường và thiết lập kết nối.

Database có thể chứa tham chiếu đến blob trong storage. Nếu database được backup lúc 10:00 nhưng blob store được backup từ hôm trước, khi restore metadata có thể trỏ đến blob không tồn tại hoặc storage có artifact mà database chưa ghi nhận. Vì vậy, Sonatype khuyến nghị lập lịch backup database và dữ liệu repository ở thời điểm gần nhau để giảm chênh lệch trạng thái. Với PostgreSQL, sử dụng công cụ backup phù hợp của PostgreSQL hoặc nhà cung cấp dịch vụ database. Với H2, cần tuân theo quy trình backup tương ứng; bản offline nên được tạo khi Nexus đã dừng, hoặc dùng tác vụ backup H2 được cung cấp.

Quy trình phục hồi điển hình gồm các bước:

1. Xác định sự cố và chọn bản backup đã được kiểm tra, phù hợp với RPO.
2. Cấp phát máy chủ hoặc môi trường thay thế với phiên bản Nexus và cấu hình tương thích.
3. Khôi phục database cùng bộ blob store tương ứng; khôi phục các file node ID và cấu hình cần thiết.
4. Khởi động Nexus, kiểm tra log, kết nối database, quyền truy cập storage và trạng thái repository.
5. Thử tải và xuất bản artifact mẫu qua các định dạng đang dùng, chẳng hạn Maven, npm hoặc Docker.
6. Kiểm tra tính nhất quán giữa database và blob store. Nếu hai phần không được backup cùng thời điểm, thực hiện quy trình repair/reconciliation phù hợp theo hướng dẫn của Sonatype.

Backup chỉ có giá trị vận hành khi quy trình restore đã được diễn tập. Một file backup tồn tại không chứng minh rằng database có thể mở, blob store còn đủ dữ liệu hay chứng thư và cấu hình có thể sử dụng trên máy chủ mới.

### 2.2. Một node với dynamic failover

Một biến thể khác vẫn chỉ có **một node Nexus hoạt động tại một thời điểm**, nhưng nền tảng điều phối có thể khởi động một instance thay thế khi node chính hoặc vùng sẵn sàng gặp lỗi. Ví dụ, Kubernetes có thể tạo pod thay thế hoặc kích hoạt node dự phòng, sau đó gắn lại dữ liệu bền vững và đưa endpoint trở lại phục vụ.

Dynamic failover giảm thao tác cấp máy chủ và khởi động thủ công. Tuy nhiên, đây vẫn là mô hình active-passive hoặc một node hoạt động với cơ chế thay thế. Hệ thống cần thời gian phát hiện lỗi, tạo hoặc khởi động instance mới, gắn storage, kết nối database và vượt qua kiểm tra sức khỏe. Trong khoảng thời gian đó, pipeline vẫn có thể gặp lỗi hoặc phải retry. Thời gian gián đoạn thường dài hơn mô hình active-active.

Mô hình này chỉ hiệu quả khi dữ liệu được lưu ở nơi instance thay thế có thể truy cập và trạng thái được bảo vệ phù hợp. Nếu database hoặc blob store chỉ nằm trên ổ đĩa cục bộ của node đã hỏng, việc khởi động một pod mới không tự làm dữ liệu xuất hiện trở lại. Cần có persistent storage, backup hoặc cơ chế nhân bản tương ứng.

Tài liệu resiliency của Sonatype mô tả cả mẫu một node với backup và mẫu một node với dynamic failover. Các mẫu dynamic failover có thể triển khai với Community Edition trong một số cấu hình, trong khi một số Helm chart được Sonatype cung cấp sẵn chỉ dành cho Pro. Cần kiểm tra yêu cầu của phiên bản, nền tảng và gói sử dụng trước khi triển khai.

## 3. Cụm Nexus Repository sẵn sàng cao

### 3.1. Kiến trúc active-active

Trong mô hình HA, tối thiểu hai instance Nexus hoạt động đồng thời trên các máy chủ riêng. Một application load balancer đứng trước cụm, theo dõi tình trạng các node và phân phối request đến node khỏe. Các node cùng sử dụng một PostgreSQL bên ngoài và một blob store dùng chung, nhờ đó request được xử lý ở node nào cũng truy cập được cùng metadata và nội dung artifact.

Luồng request có thể hình dung như sau:

~~~mermaid
flowchart TB
    CI["Maven / npm / Docker / CI pipelines"]
    LB["Application Load Balancer"]
    N1["Nexus node A"]
    N2["Nexus node B"]
    DB[("Shared external PostgreSQL")]
    BS[("Shared blob storage")]
    BK["Backup và DR storage"]

    CI --> LB
    LB --> N1
    LB --> N2
    N1 --> DB
    N2 --> DB
    N1 --> BS
    N2 --> BS
    DB -. "backup" .-> BK
    BS -. "backup / replication" .-> BK
~~~

Khi một node ứng dụng hỏng, load balancer phát hiện node không còn khỏe và ngừng gửi request mới đến node đó. Node còn lại tiếp tục phục vụ repository. Người dùng vẫn có thể thấy một số request đang thực hiện bị ngắt và client cần retry, nhưng toàn bộ dịch vụ không phải chờ dựng lại instance bị hỏng mới hoạt động.

Theo tài liệu Sonatype, kiến trúc HA yêu cầu tối thiểu hai node; mỗi node cần đáp ứng yêu cầu CPU và bộ nhớ độc lập, chạy cùng phiên bản Nexus và có cùng cấu hình trong nexus.properties. Các node phải được đặt trên những máy chủ riêng để một lỗi hạ tầng không làm mất nhiều node cùng lúc. Load balancer, PostgreSQL ngoài và blob store có thể truy cập từ các node là các thành phần bắt buộc của kiến trúc này.

HA của Nexus Repository chỉ khả dụng với giấy phép Nexus Repository Pro theo yêu cầu sản phẩm hiện hành. Cần có năng lực vận hành các thành phần hạ tầng liên quan như load balancer, PostgreSQL, Kubernetes hoặc nền tảng cloud. Chi phí không chỉ gồm số node Nexus mà còn có database, storage, mạng, giám sát, backup, diễn tập và nhân lực trực vận hành.

### 3.2. Cụm HA bảo vệ điều gì?

HA active-active chủ yếu giảm gián đoạn khi **node ứng dụng Nexus** hoặc máy chủ chứa node gặp lỗi. Các node còn lại có thể tiếp nhận request nếu chúng còn đủ năng lực và các phụ thuộc dùng chung vẫn hoạt động.

Ví dụ, nếu node A bị dừng đột ngột nhưng PostgreSQL và blob store vẫn khỏe, load balancer chuyển request sang node B. Vì cả hai node truy cập cùng metadata và artifact, không cần khôi phục toàn bộ repository từ backup chỉ để xử lý lỗi riêng của node A. Node hỏng có thể được sửa hoặc thay thế rồi gia nhập lại cụm theo quy trình vận hành.

Khả năng này không đồng nghĩa cụm không có điểm lỗi đơn. PostgreSQL là dịch vụ dùng chung; nếu database không truy cập được, các node Nexus đều có thể mất khả năng xử lý request cần metadata. Blob store dùng chung cũng là phụ thuộc quan trọng; khi storage mất kết nối hoặc hết dung lượng, mọi node có thể bị ảnh hưởng. Nếu load balancer ngừng hoạt động và không có phương án dự phòng, client không thể tiếp cận các node dù chúng vẫn khỏe.

Do đó, thiết kế HA cần xem xét riêng tính sẵn sàng của từng lớp:

- **Lớp truy cập:** load balancer, DNS, chứng thư TLS và đường mạng đến client.
- **Lớp ứng dụng:** nhiều node Nexus trên máy chủ hoặc failure domain riêng, có đủ công suất khi một node mất.
- **Lớp metadata:** PostgreSQL bên ngoài với cơ chế backup, giám sát và failover ở tầng database.
- **Lớp nội dung:** blob store dùng chung, có dung lượng, hiệu năng, độ bền và phương án phục hồi phù hợp.
- **Lớp vận hành:** cấu hình đồng nhất, quản lý secret, giám sát, cảnh báo, runbook và kiểm thử failover.

Khi tăng số node, năng lực cụm không tăng tuyến tính vô hạn. PostgreSQL, số kết nối database, băng thông mạng và hiệu năng blob store có thể trở thành giới hạn trước khi CPU của các node Nexus đạt ngưỡng. Cần kiểm tra tải thực tế và bảo đảm các node còn lại đủ sức xử lý lưu lượng đỉnh khi một node bị loại khỏi cụm.

### 3.3. Giới hạn theo vùng và trung tâm dữ liệu

HA của Nexus Repository được thiết kế cho các node trong cùng một trung tâm dữ liệu hoặc một region theo mô hình được Sonatype hỗ trợ. Việc kéo một cụm qua nhiều region có thể làm tăng độ trễ database và gây rủi ro nhất quán dữ liệu. Một cụm active-active trong một region cũng không tự bảo vệ trước sự cố làm mất toàn bộ region hoặc trung tâm dữ liệu.

Để chống thảm họa ở cấp site, cần thiết kế thêm disaster recovery (DR): sao lưu database và blob store sang vị trí độc lập, nhân bản dữ liệu theo chính sách phù hợp, chuẩn bị môi trường phục hồi ở site khác và có quy trình chuyển hướng/failback đã được diễn tập. Tùy nhu cầu, tổ chức có thể kết hợp HA tại site chính với DR site hoặc các mô hình federation được hỗ trợ. Không nên coi hai node trong cùng một cụm là hai bản sao độc lập để chống mất toàn bộ trung tâm dữ liệu.

## 4. So sánh các mô hình

| Tiêu chí | Một node với backup | Một node với dynamic failover | Cụm HA active-active |
|---|---|---|---|
| Số node hoạt động | Một | Một | Từ hai node trở lên |
| Khi node ứng dụng hỏng | Dừng dịch vụ đến khi restore | Phát hiện lỗi rồi khởi động node thay thế | Load balancer chuyển request sang node khỏe |
| Thời gian phục hồi | Phụ thuộc thời gian cấp máy, restore và kiểm tra | Phụ thuộc phát hiện lỗi, khởi động và gắn dữ liệu | Thường ngắn hơn với lỗi riêng của node ứng dụng |
| RPO | Phụ thuộc thời điểm backup nhất quán gần nhất | Phụ thuộc database/storage và cơ chế bảo vệ dữ liệu | Phụ thuộc database và blob store dùng chung |
| Phụ thuộc chính | Backup database, blob store và cấu hình | Persistent storage hoặc dịch vụ dữ liệu bên ngoài, nền tảng điều phối | Load balancer, PostgreSQL ngoài, shared blob store, mạng |
| Chi phí và vận hành | Thấp hơn, cần quy trình restore tốt | Trung bình, cần tự động hóa và kiểm thử failover | Cao hơn, cần vận hành nhiều lớp hạ tầng |
| Giới hạn chính | Không phục vụ trong lúc restore | Vẫn có khoảng gián đoạn khi thay thế node | Không tự bảo vệ trước lỗi database, storage, load balancer hoặc toàn site |

Không có một con số RTO hoặc RPO mặc định áp dụng cho mọi mô hình. Một cụm HA có thể phục hồi request nhanh khi node ứng dụng lỗi, nhưng RPO vẫn phụ thuộc vào cách database và storage xác nhận, lưu giữ và nhân bản dữ liệu. Ngược lại, một hệ thống một node có backup thường xuyên và quy trình restore được tự động hóa có thể đạt mục tiêu phục hồi phù hợp với một số workload ít quan trọng.

## 5. Ví dụ: node Nexus dừng giữa giờ build

Giả sử một nhóm phát triển dùng Nexus để tải dependency Maven và npm, đồng thời đẩy Docker image sau khi build. Node Nexus duy nhất bị lỗi lúc 10:00. Bản backup nhất quán gần nhất được tạo lúc 09:00. Nếu đội vận hành mất hai giờ để cấp máy thay thế, restore database và blob store, rồi xác minh repository, thì:

- RTO thực tế trong tình huống này là khoảng hai giờ.
- RPO xấp xỉ một giờ; các thay đổi được ghi sau thời điểm backup có thể phải tạo lại hoặc đồng bộ lại.
- Pipeline trong thời gian Nexus ngừng hoạt động có thể thất bại khi tải dependency, publish package hoặc pull image.

Nếu cùng workload chạy trên cụm HA có hai node, load balancer có thể ngừng gửi request đến node bị lỗi và chuyển request mới sang node còn lại. Các artifact đã được ghi bền vững trong database và blob store dùng chung vẫn có thể được phục vụ. Tuy nhiên, request đang truyền tại thời điểm node hỏng có thể thất bại; client cần retry có giới hạn. Nếu PostgreSQL hoặc blob store cũng hỏng, cụm ứng dụng không thể tự khắc phục sự cố đó.

Ví dụ này cho thấy cần đo riêng thời gian gián đoạn do node ứng dụng và thời gian phục hồi khi dữ liệu hoặc phụ thuộc dùng chung gặp lỗi. Chỉ tăng số node Nexus sẽ không giải quyết được mọi nguyên nhân gây gián đoạn.

## 6. Chọn mô hình theo yêu cầu dịch vụ

Trước khi chọn kiến trúc, hãy xác định Nexus đang phục vụ bao nhiêu nhóm, số pipeline đồng thời, tần suất publish artifact, dung lượng blob store, mức độ phụ thuộc của quy trình phát hành và thời gian gián đoạn tối đa có thể chấp nhận.

- **Dịch vụ nội bộ, ít pipeline và có thể dừng để phục hồi:** một node kèm backup có thể đủ. Cần lưu backup ở vị trí độc lập, xác định RPO và diễn tập restore.
- **Muốn tự động thay node nhưng chưa cần nhiều node cùng phục vụ:** cân nhắc dynamic failover. Phải xác minh dữ liệu có thể được instance thay thế truy cập và thời gian khởi động lại đáp ứng RTO.
- **Nexus là dịch vụ dùng chung cho nhiều nhóm và pipeline phát hành cần tiếp tục chạy khi một node hỏng:** cân nhắc HA active-active. Cần đầu tư đồng bộ cho load balancer, PostgreSQL, blob store, mạng, giám sát và vận hành.
- **Cần chống mất toàn bộ site hoặc region:** bổ sung DR ở vị trí độc lập. HA trong một site không thay thế được DR.

Một lựa chọn có trách nhiệm phải tính cả chi phí gián đoạn và chi phí vận hành. Cụm HA có nhiều thành phần hơn, tạo thêm yêu cầu nâng cấp đồng bộ, theo dõi sức khỏe, quản lý chứng thư và xử lý sự cố liên lớp. Nếu RTO cho phép phục hồi trong vài giờ, một node có backup đã được kiểm chứng có thể đem lại hiệu quả tốt hơn. Nếu một giờ ngừng Nexus làm dừng nhiều nhóm phát hành, chi phí của HA có thể hợp lý.

## 7. Kiểm thử và vận hành để duy trì tính sẵn sàng

Kiến trúc chỉ thể hiện ý định thiết kế. Khả năng phục hồi thực tế phải được chứng minh bằng kiểm thử định kỳ và số liệu vận hành.

### 7.1. Kiểm thử phục hồi và failover

Với mô hình một node, hãy diễn tập khôi phục trên môi trường tách biệt: dựng Nexus từ backup, khôi phục database và blob store đúng cặp, xác minh node ID, kiểm tra quyền truy cập, rồi chạy thử thao tác tải và publish artifact. Ghi lại thời gian từng bước để biết RTO thực tế và so sánh với mục tiêu.

Với cụm HA, hãy lần lượt kiểm thử việc dừng một node, làm node mất kết nối mạng và đưa node trở lại cụm. Xác nhận load balancer đánh dấu node không khỏe, request mới được chuyển đến node còn lại và các thao tác đọc/ghi vẫn hoạt động. Thử các client Maven, npm và Docker để phát hiện vấn đề về timeout, retry, TLS hoặc endpoint. Không thực hiện thử nghiệm gây gián đoạn trên production nếu chưa có kế hoạch, cửa sổ thay đổi và phương án khôi phục.

Ngoài lỗi node, cần kiểm thử các phụ thuộc: failover database, gián đoạn blob store, lỗi load balancer, hết dung lượng, chứng thư hết hạn và khôi phục sau khi dữ liệu bị xóa nhầm. Kiểm tra backup bằng cách restore thật, không chỉ kiểm tra tác vụ backup có trạng thái thành công.

### 7.2. Giám sát và cảnh báo

Theo dõi sức khỏe từng node và toàn bộ đường đi của request. Các tín hiệu nên có gồm:

- Tỷ lệ request thành công/thất bại, độ trễ đọc và ghi, số request timeout và lỗi xác thực.
- CPU, bộ nhớ JVM, garbage collection, disk I/O, dung lượng đĩa và network của từng node.
- Trạng thái backend của load balancer và thời gian phát hiện node không khỏe.
- Độ trễ, số kết nối và trạng thái failover của PostgreSQL.
- Độ trễ truy cập blob store, dung lượng còn lại, lỗi đọc/ghi và trạng thái replication nếu có.
- Thời điểm backup gần nhất, thời lượng backup, kết quả kiểm tra restore và độ trễ nhân bản sang DR site.

Đặt ngưỡng cảnh báo theo baseline và SLO của dịch vụ. Một node vẫn trả lời health check nhưng database có độ trễ cao hoặc blob store sắp hết dung lượng có thể khiến pipeline thất bại. Vì vậy, cần quan sát cả node, cụm và các dịch vụ phụ thuộc.

### 7.3. Client CI/CD và quy trình thay đổi

Các công cụ build nên có timeout hợp lý và retry có giới hạn với exponential backoff để xử lý lỗi kết nối ngắn khi load balancer loại node hỏng. Tránh retry liên tục không giới hạn vì có thể làm tăng tải lên node còn lại hoặc database. Cache dependency ở máy build giúp giảm một số lần tải lại, nhưng không thay thế repository dùng chung hay backup artifact.

Trong cụm HA, các node cần giữ cùng phiên bản và cấu hình tương thích theo hướng dẫn Sonatype. Lập kế hoạch nâng cấp, quản lý secret và chứng thư theo cách nhất quán. Sau thay đổi về database, storage, quyền truy cập hoặc chính sách cleanup, cần xác minh cả đường đọc và ghi. Một cấu hình sai được triển khai đồng thời lên mọi node vẫn có thể làm toàn cụm ngừng phục vụ.

Mỗi mô hình cần có runbook nêu rõ người chịu trách nhiệm, cách xác định phạm vi lỗi, thao tác failover hoặc restore, điều kiện đưa node trở lại, cách xác minh dữ liệu và cách thông báo cho nhóm sử dụng Nexus. Cập nhật runbook sau mỗi lần diễn tập hoặc sự cố thực tế.

## 8. Những ngộ nhận cần tránh

**Có hai máy chủ nghĩa là đã có HA.** Chỉ có hai máy chưa đủ. Nếu chỉ một node Nexus hoạt động và node còn lại chờ được bật sau sự cố, đó là mô hình một node với failover. HA active-active cần các node cùng hoạt động, load balancer và những phụ thuộc dữ liệu được thiết kế phù hợp.

**Backup đồng nghĩa dịch vụ không gián đoạn.** Backup giúp khôi phục dữ liệu sau sự cố nhưng không giữ endpoint hoạt động trong thời gian restore. Cần phân biệt mục tiêu bảo vệ dữ liệu với mục tiêu duy trì dịch vụ.

**Cụm Nexus tự bảo vệ database và blob store.** Các node cùng phụ thuộc vào PostgreSQL và blob store dùng chung. Hai thành phần này phải có phương án dự phòng, backup, giám sát và khôi phục riêng.

**HA trong một region bảo vệ được mọi thảm họa.** Một sự cố diện rộng có thể ảnh hưởng load balancer, mạng, database và storage của cả cụm. Cần DR ở failure domain độc lập.

**Có nhiều node thì có thể bỏ qua kiểm thử.** Lỗi cấu hình, chứng thư, quyền truy cập, nâng cấp hoặc thao tác cleanup có thể tác động đến mọi node. Diễn tập failover và restore là một phần của vận hành thường xuyên.

## Tài liệu tham khảo

- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — các mẫu backup/restore, dynamic failover, active-active và giới hạn khi xảy ra sự cố.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — kiến trúc cụm, load balancer, PostgreSQL ngoài và shared blob storage.
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — giấy phép, yêu cầu node, phiên bản, cấu hình và phạm vi triển khai.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — dữ liệu database, blob store, node ID và nguyên tắc đồng bộ thời điểm backup.
