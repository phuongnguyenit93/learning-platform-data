# Kiểm chứng khả năng khôi phục bằng diễn tập thực tế

Một bản sao lưu chỉ có giá trị khi tổ chức có thể tìm thấy, truy cập, giải mã và khôi phục dữ liệu trong thời gian phù hợp với nhu cầu nghiệp vụ. Job backup chạy thành công hoặc object xuất hiện trong bucket chưa chứng minh dịch vụ có thể hoạt động trở lại. Khả năng khôi phục phải được kiểm chứng bằng cách thực hiện restore, xác minh dữ liệu, khởi động các thành phần phụ thuộc và đo thời gian từ lúc bắt đầu đến khi dịch vụ đáp ứng được hành trình quan trọng.

Diễn tập khôi phục (recovery exercise) là hoạt động có kế hoạch nhằm kiểm tra con người, quy trình, công cụ và hạ tầng có thể phục hồi dữ liệu hoặc dịch vụ trong một tình huống lỗi xác định. Diễn tập có thể bắt đầu bằng tabletop để rà soát quyết định, tiếp tục bằng restore một bản backup trong môi trường cô lập, rồi mở rộng sang kiểm thử phục hồi nhiều thành phần hoặc diễn tập thảm họa. Phạm vi và mức độ tác động phải phù hợp với mức độ quan trọng của dịch vụ.

Trong Operational Readiness, nhóm cần chứng minh RTO/RPO có thể đạt được bằng bằng chứng thực tế, runbook có thể làm theo, quyền và khóa cần thiết có sẵn, thứ tự phục hồi đã được xác định và người chịu trách nhiệm biết vai trò của mình. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, nội dung này kết nối backup, restore, tính nhất quán dữ liệu, năng lực, bảo mật, ứng phó sự cố và quyết định bàn giao production.

## Vì sao phải diễn tập khôi phục?

Backup có thể thất bại theo những cách mà trạng thái job không phản ánh đầy đủ: file bị hỏng, snapshot không nhất quán, khóa mã hóa không còn truy cập được, catalog thiếu metadata, quyền restore đã thay đổi, phiên bản database không tương thích hoặc runbook phụ thuộc vào một người không còn trong đội ngũ. Một bản backup có thể tồn tại nhưng mất nhiều giờ để tìm đúng bản, tải dữ liệu, giải mã, phục hồi schema và xác minh nghiệp vụ.

Diễn tập thực tế giúp trả lời những câu hỏi mà báo cáo backup đơn thuần không thể trả lời:

- Có thể xác định đúng bản backup và thời điểm dữ liệu cần khôi phục không?
- Backup có đọc được, giải mã được và có tính toàn vẹn không?
- Có đủ quyền, secret, chứng thư, khóa mã hóa, network và công cụ để restore không?
- Có thể phục hồi dữ liệu trong RTO và giữ mức mất dữ liệu trong RPO không?
- Ứng dụng có hoạt động với dữ liệu sau restore, bao gồm schema, index, sequence, transaction và dependency không?
- Có thể khôi phục các thành phần theo đúng thứ tự để tránh ghi dữ liệu sai hoặc tạo split-brain không?
- Người trực có thể thực hiện runbook khi người viết tài liệu không có mặt không?
- Có thể khôi phục an toàn sau ransomware hoặc sự cố bảo mật mà không đưa mã độc hay dữ liệu bị xâm nhập trở lại môi trường sạch không?

Diễn tập còn giúp phát hiện thời gian bị tiêu tốn ở các bước ngoài thao tác restore, chẳng hạn phê duyệt quyền truy cập, cấp hạ tầng, lấy khóa, DNS, chứng thư, kiểm tra tính toàn vẹn và xác nhận từ chủ sở hữu nghiệp vụ. Các bước này thường quyết định thời gian phục hồi thực tế.

## Phân biệt backup thành công, restore thành công và dịch vụ phục hồi

Ba trạng thái này không tương đương nhau.

| Trạng thái | Điều đã được chứng minh | Điều chưa thể kết luận |
|---|---|---|
| Backup job thành công | Job đã hoàn tất theo trạng thái của công cụ; dữ liệu hoặc snapshot đã được ghi theo quy trình | Bản backup có thể giải mã, ứng dụng có thể dùng dữ liệu hay RTO/RPO đạt mục tiêu |
| Backup được kiểm tra tính toàn vẹn | Có thể đọc hoặc xác minh checksum/manifest theo khả năng công cụ | Toàn bộ ứng dụng và các dependency có thể hoạt động sau restore |
| Restore thành công | Dữ liệu đã được phục hồi vào mục tiêu và có thể truy cập theo bước kiểm tra đã thực hiện | Dịch vụ đã đáp ứng hành trình nghiệp vụ, phục hồi trong RTO hoặc đạt RPO |
| Dịch vụ phục hồi | Các thành phần cần thiết đã hoạt động, dữ liệu được xác minh và hành trình nghiệp vụ đạt tiêu chí chấp nhận | Không tự động chứng minh mọi tình huống thảm họa khác cũng đã được kiểm thử |

Một lần restore chỉ một bảng có thể chứng minh quy trình đọc backup và nạp dữ liệu cho bảng đó. Nó không chứng minh database có thể phục hồi toàn bộ, ứng dụng tương thích schema hay hệ thống có thể chuyển traffic an toàn. Mức kết luận phải tương ứng với phạm vi diễn tập.

## Xác định mục tiêu phục hồi trước khi diễn tập

Diễn tập cần có mục tiêu đo được. Nếu không xác định RTO, RPO và tiêu chí dịch vụ phục hồi trước khi bắt đầu, nhóm khó đánh giá kết quả một cách khách quan.

### Recovery Time Objective (RTO)

RTO là khoảng thời gian mục tiêu để khôi phục dịch vụ hoặc một chức năng đã xác định sau sự cố. RTO phải nói rõ điểm bắt đầu và điểm kết thúc. Ví dụ, RTO có thể bắt đầu từ lúc incident được tuyên bố hoặc từ thời điểm dịch vụ mất khả năng đáp ứng, và kết thúc khi một hành trình nghiệp vụ quan trọng đã hoạt động đạt tiêu chí.

Không nên tính RTO chỉ bằng thời gian chạy lệnh restore. Thời gian phục hồi thực tế có thể gồm phát hiện, quyết định, điều phối, cấp hạ tầng, truy xuất backup, giải mã, restore, replay log, kiểm tra dữ liệu, khởi động ứng dụng, chuyển traffic và xác nhận nghiệp vụ.

### Recovery Point Objective (RPO)

RPO là mức mất dữ liệu tối đa có thể chấp nhận được, thường biểu diễn bằng khoảng thời gian giữa điểm dữ liệu gần nhất có thể khôi phục và thời điểm xảy ra sự cố. Nếu RPO là 15 phút, phương án backup/replication phải cho phép khôi phục dữ liệu đến một điểm không cũ hơn giới hạn đó trong tình huống được xét.

RPO không đồng nghĩa với lịch chạy backup. Backup mỗi 15 phút chưa chắc đạt RPO 15 phút nếu job mất thời gian dài, bản sao chưa được ghi bền vững, transaction chưa nhất quán hoặc backup không thể restore. Với database hỗ trợ point-in-time recovery, cần tính cả base backup, transaction log/WAL/binlog và khoảng trống trong chuỗi log.

### Recovery Time Actual và Recovery Point Actual

Trong diễn tập, ghi thời gian phục hồi thực tế và điểm dữ liệu thực tế có thể khôi phục. So sánh chúng với mục tiêu:

| Chỉ số | Cách xác định trong diễn tập |
|---|---|
| RTO target | Mục tiêu thời gian đã được chủ sở hữu nghiệp vụ phê duyệt |
| Recovery time actual | Thời gian từ mốc bắt đầu đã thống nhất đến khi tiêu chí dịch vụ phục hồi đạt |
| RPO target | Mức mất dữ liệu tối đa được chấp nhận |
| Recovery point actual | Khoảng cách giữa thời điểm sự cố giả lập và điểm dữ liệu mới nhất đã xác minh |
| Data integrity result | Kết quả kiểm tra tính toàn vẹn và tính nhất quán nghiệp vụ sau restore |
| Exercise scope | Thành phần, dữ liệu, vùng, dependency và hành trình đã được kiểm thử |

RTO/RPO có thể khác nhau theo tier dịch vụ hoặc nhóm dữ liệu. Không áp dụng một con số chung cho toàn bộ hệ thống nếu hành trình thanh toán, báo cáo và dữ liệu phân tích có mức quan trọng khác nhau. Các mục tiêu phải xuất phát từ tác động nghiệp vụ, kiến trúc, nghĩa vụ áp dụng và chi phí thực hiện.

## Chọn loại diễn tập phù hợp

Không phải lần diễn tập nào cũng cần phục hồi toàn bộ production. Có thể tăng dần mức độ từ kiểm tra quy trình đến thực hiện kỹ thuật và chuyển đổi môi trường.

| Loại diễn tập | Cách thực hiện | Điều kiểm chứng chính | Giới hạn |
|---|---|---|---|
| Tabletop exercise | Nhóm đi qua kịch bản, vai trò, quyết định và escalation mà không thay đổi hệ thống | Mức rõ ràng của runbook, quyền quyết định, liên hệ và thứ tự hành động | Không chứng minh backup có thể restore hoặc hạ tầng có đủ năng lực |
| Backup integrity check | Kiểm tra manifest, checksum, catalog, trạng thái mã hóa và khả năng đọc mẫu | Backup có tồn tại và có thể đọc/xác minh ở mức công cụ hỗ trợ | Không chứng minh ứng dụng hoạt động sau restore |
| File/object restore | Phục hồi một tập file hoặc object vào vùng cô lập | Quyền truy cập, giải mã, metadata, version và tính toàn vẹn | Không đại diện cho phục hồi database hoặc dịch vụ nhiều thành phần |
| Database restore | Restore snapshot/base backup và log vào database mới | Chuỗi backup, transaction log, schema, consistency và khả năng truy vấn | Không tự chứng minh ứng dụng và các dịch vụ phụ thuộc phục hồi |
| Application recovery | Khôi phục database, cấu hình, secret, ứng dụng và dependency theo runbook | Hành trình nghiệp vụ, RTO/RPO và thứ tự phục hồi | Phạm vi có thể chỉ bao gồm một vùng hoặc một kịch bản lỗi |
| Failover exercise | Chuyển sang replica, node, zone hoặc site dự phòng | Cơ chế chuyển đổi, replication lag, routing và khả năng hoạt động tại đích | Failover không nhất thiết kiểm chứng restore từ backup |
| Disaster recovery simulation | Mô phỏng mất site hoặc vùng, phục hồi các thành phần thiết yếu trong phạm vi được phê duyệt | Phối hợp liên nhóm, năng lực dự phòng, dependency và mục tiêu phục hồi đầu cuối | Cần kiểm soát rủi ro và phạm vi tác động chặt chẽ |
| Cyber recovery exercise | Phục hồi trong môi trường sạch từ điểm backup được xác định an toàn | Khả năng phục hồi sau ransomware/xâm nhập, tính sạch của dữ liệu và quyền truy cập | Cần phối hợp Security/Incident Response và không được đưa dữ liệu nghi nhiễm vào production tùy tiện |

Một chương trình trưởng thành thường kết hợp nhiều loại diễn tập. Tabletop có thể thực hiện thường xuyên để kiểm tra phối hợp; restore kỹ thuật được thực hiện theo chu kỳ rủi ro; diễn tập failover hoặc disaster recovery có phạm vi lớn hơn theo mức quan trọng và khả năng của tổ chức.

## Chuẩn bị diễn tập có kiểm soát

Một diễn tập tốt bắt đầu bằng phạm vi và tiêu chí rõ ràng. Trước khi thay đổi bất kỳ môi trường nào, xác định người chịu trách nhiệm, hệ thống đích, nguồn backup, dữ liệu được dùng, giới hạn tác động và điều kiện dừng.

### 1. Xác định kịch bản và phạm vi

Kịch bản nên mô tả một tình huống có thể xảy ra và lý do cần kiểm chứng. Ví dụ:

- Database chính bị lỗi logic hoặc hỏng storage.
- Một vùng cloud không thể truy cập.
- Một bản release gây hỏng dữ liệu cần phục hồi về điểm trước thay đổi.
- Người vận hành xóa nhầm dữ liệu hoặc object.
- Ransomware mã hóa dữ liệu production và một số backup trực tuyến.
- Một dependency quan trọng mất khả năng phục vụ.
- Một bản backup gần nhất bị hỏng và nhóm phải chọn bản trước đó.

Nêu rõ những thành phần nằm trong phạm vi, thành phần giả định vẫn hoạt động, dữ liệu được phục hồi, vùng đích và hành trình dùng để xác nhận. Không dùng một kịch bản “mất toàn bộ hệ thống” nếu mục tiêu chỉ là kiểm tra restore một database; phạm vi cần phản ánh kết luận mong muốn.

### 2. Chọn backup và điểm phục hồi

Chọn bản backup theo thời điểm, loại backup, chuỗi log, trạng thái mã hóa, tính toàn vẹn và mục tiêu RPO. Xác định rõ bản backup có được tạo trước hay sau sự kiện giả lập, có cần point-in-time recovery hay không và có log liên tục đến thời điểm nào.

Với database, kiểm tra chuỗi base backup và transaction log liên tục. Với object storage, xác định version ID, manifest và cách khôi phục metadata. Với hệ thống phân tán, xác định cách chọn điểm phục hồi nhất quán giữa database, object, queue và các thành phần khác.

Không chọn trước một bản backup “đẹp” chỉ vì biết nó sẽ restore được. Nếu mục tiêu là kiểm tra quy trình thực tế, nên chọn theo quy tắc vận hành và lưu lại lý do chọn. Có thể thêm một kịch bản riêng khi backup gần nhất không sử dụng được.

### 3. Chuẩn bị môi trường đích an toàn

Ưu tiên restore vào tài khoản, project, subscription, cluster hoặc network cô lập. Môi trường đích cần đủ dung lượng, compute, I/O, network và phiên bản tương thích. Kiểm tra rằng ứng dụng sau restore không thể gửi email, thanh toán, webhook hoặc message đến hệ thống thật ngoài dự kiến.

Các kiểm soát quan trọng:

- Dùng danh tính và quyền riêng cho diễn tập, theo nguyên tắc least privilege.
- Cô lập network hoặc dùng endpoint sandbox cho dependency có side effect.
- Tắt hoặc giới hạn outbound traffic đến người dùng và hệ thống bên ngoài.
- Bảo vệ dữ liệu khôi phục bằng mã hóa và quyền truy cập phù hợp.
- Chuẩn bị secret, certificate và key management theo quy trình đã phê duyệt.
- Xác định cách xóa dữ liệu diễn tập sau khi hoàn tất.
- Đặt quota và giới hạn chi phí để tránh tạo tài nguyên không kiểm soát.

Không restore dữ liệu nhạy cảm vào môi trường ít bảo vệ hơn production chỉ vì thuận tiện. Nếu cần dữ liệu production để kiểm tra tính đại diện, phải có căn cứ, quyền, kiểm soát truy cập, mã hóa, retention và quy trình xóa được phê duyệt.

### 4. Xác định vai trò và quyền quyết định

Chỉ định exercise lead, người điều phối kỹ thuật, database/storage owner, application owner, SRE/operations, Security, người xác nhận nghiệp vụ và người ghi nhận timeline. Nêu ai có quyền bắt đầu, dừng, mở rộng hoặc rollback diễn tập. Các thao tác có thể ảnh hưởng production cần phê duyệt và change window theo quy trình tổ chức.

### 5. Xác định tiêu chí thành công và điều kiện dừng

Tiêu chí thành công nên đo được, ví dụ:

- Backup được xác định đúng, đọc được và giải mã thành công.
- Dữ liệu phục hồi đến đúng điểm đã chọn và đạt RPO.
- Kiểm tra tính toàn vẹn, quan hệ và ràng buộc nghiệp vụ đạt.
- Dịch vụ khởi động và hành trình quan trọng hoàn tất.
- Thời gian phục hồi không vượt RTO đã thống nhất.
- Không có outbound side effect ngoài phạm vi diễn tập.
- Log, metric, audit và bằng chứng được lưu đúng nơi.

Điều kiện dừng có thể gồm: môi trường đích ảnh hưởng production, nguy cơ ghi đè dữ liệu thật, chi phí vượt giới hạn, thiếu quyền/khóa, phát hiện dữ liệu không an toàn hoặc hệ thống nguồn suy giảm. Exercise lead phải biết cách dừng an toàn và ai quyết định có tiếp tục hay không.

## Quy trình diễn tập restore đầu cuối

```mermaid
flowchart TD
    A[Xác định kịch bản, RTO/RPO và phạm vi] --> B[Chọn backup và điểm phục hồi]
    B --> C[Chuẩn bị môi trường cô lập và quyền]
    C --> D[Thực hiện restore theo runbook]
    D --> E[Kiểm tra dữ liệu và dependency]
    E --> F[Khởi động ứng dụng và kiểm thử nghiệp vụ]
    F --> G{Tiêu chí đạt trong RTO/RPO?}
    G -- Có --> H[Lưu bằng chứng và kết thúc diễn tập]
    G -- Không --> I[Ghi nhận gap, bảo toàn trạng thái và escalation]
    I --> J[Action owner lập kế hoạch khắc phục]
    H --> K[Review, cập nhật runbook và lịch diễn tập]
    J --> K
```

### Bước 1: Ghi nhận trạng thái ban đầu

Ghi thời điểm bắt đầu, phiên bản ứng dụng, cấu hình, backup ID, điểm phục hồi, môi trường đích và trạng thái các dependency. Đồng bộ đồng hồ trong các hệ thống tham gia để timeline có thể so sánh. Ghi nhận dung lượng dữ liệu, số lượng bản ghi hoặc checksum/manifest có thể dùng làm baseline.

### Bước 2: Truy xuất và xác minh backup

Tìm backup trong catalog hoặc storage theo định danh, thời điểm và loại. Xác nhận quyền truy cập, trạng thái mã hóa, key version, checksum hoặc manifest. Nếu backup được mã hóa, xác minh quy trình lấy khóa mà không đưa secret vào log hoặc tài liệu diễn tập.

Kiểm tra chuỗi backup cần thiết. Với point-in-time recovery, xác định base backup và log liên tục đến điểm mục tiêu. Nếu thiếu một đoạn log, điểm phục hồi mới nhất có thể không đạt RPO dù base backup tồn tại.

### Bước 3: Cấp tài nguyên và restore

Provision môi trường đích theo runbook. Xác nhận dung lượng, phiên bản database, extension, storage, network, identity và quyền. Thực hiện restore theo công cụ và trình tự đã được kiểm thử. Ghi lại thời gian bắt đầu/kết thúc từng bước, throughput, lỗi, retry và thao tác thủ công.

Nếu restore thất bại, không lặp lại vô hạn hoặc xóa trạng thái đang có. Ghi lỗi, xác định có thể tiếp tục từ checkpoint hay phải tạo môi trường sạch, sau đó quyết định theo runbook. Một lần restore thất bại cũng là bằng chứng quan trọng để cải thiện khả năng phục hồi.

### Bước 4: Phục hồi transaction log hoặc điểm thời gian

Với database hỗ trợ point-in-time recovery, nạp log theo thứ tự đến điểm mục tiêu. Xác định timezone và mốc thời gian dùng cho lệnh phục hồi. Nếu dùng timestamp, phải biết đồng hồ và cách công cụ diễn giải thời điểm; với transaction log sequence hoặc LSN, ghi định danh chính xác hơn khi công cụ hỗ trợ.

Không chọn điểm phục hồi chỉ dựa vào timestamp của một máy nếu hệ thống có clock skew. Đối chiếu với transaction ID, sequence, checkpoint hoặc mốc nghiệp vụ có thể xác minh.

### Bước 5: Kiểm tra dữ liệu và tính nhất quán

Kiểm tra trước tiên ở tầng storage/database: database mở được, catalog hợp lệ, index có thể rebuild hoặc truy vấn, constraint không bị vi phạm và log không báo corruption. Sau đó kiểm tra logic nghiệp vụ: số lượng bản ghi, tổng tiền, quan hệ cha-con, trạng thái giao dịch, sequence, foreign key, idempotency record và các invariant quan trọng.

Không chỉ dựa vào số lượng row. Hai bảng có thể có đúng số lượng bản ghi nhưng quan hệ hoặc trạng thái giao dịch không nhất quán. Chọn các truy vấn kiểm tra đại diện và đối chiếu với baseline hoặc kết quả kỳ vọng được chủ sở hữu nghiệp vụ phê duyệt.

### Bước 6: Phục hồi dependency và ứng dụng

Khôi phục cấu hình, secret, certificate, service identity, schema, migration state, queue/topic, cache và các thành phần cần thiết theo thứ tự. Xác định những thành phần có thể tái tạo và những thành phần cần backup riêng. Không đưa cache hoặc search index cũ vào phục vụ nếu chúng có thể chứa trạng thái mâu thuẫn với database đã phục hồi; có thể cần rebuild hoặc invalidate.

Khởi động ứng dụng trong môi trường cô lập, kiểm tra startup/readiness, kết nối database, message broker và các dependency sandbox. Xác minh không có side effect đến production. Chạy smoke test và các hành trình nghiệp vụ trọng yếu.

### Bước 7: Đo RTO/RPO và xác nhận kết quả

Ghi thời gian thực tế của từng giai đoạn và điểm dữ liệu mới nhất đã khôi phục. Xác định mốc kết thúc RTO theo tiêu chí dịch vụ phục hồi, không chỉ theo thời điểm database mở cổng. Đối chiếu RPO bằng cách xác minh giao dịch hoặc sự kiện gần nhất có trong dữ liệu phục hồi so với mốc sự cố giả lập.

Nếu mục tiêu không đạt, ghi chênh lệch, nguyên nhân, điều kiện khiến kết quả khác production và hành động khắc phục. Không thay đổi cách đo sau diễn tập để biến kết quả không đạt thành đạt.

### Bước 8: Dọn dẹp và đóng diễn tập

Sau khi bằng chứng được lưu, xóa tài nguyên tạm, thu hồi quyền tạm thời, xử lý dữ liệu diễn tập theo retention policy và xác nhận outbound integration không còn hoạt động. Ghi lại những thay đổi cần giữ, ví dụ runbook hoặc script đã được cập nhật, cùng người phê duyệt.

## Kiểm tra tính nhất quán khi phục hồi nhiều thành phần

Một dịch vụ thường lưu dữ liệu ở nhiều hệ thống: database, object storage, message broker, cache, search index và data warehouse. Nếu mỗi thành phần được restore tại một thời điểm khác nhau, ứng dụng có thể nhìn thấy trạng thái không tương thích.

### Xác định recovery consistency point

Trước diễn tập, lập bản đồ quan hệ giữa dữ liệu và sự kiện. Ví dụ, database có thể ghi đơn hàng rồi phát event sang broker; object storage chứa file đính kèm; search index được cập nhật bất đồng bộ. Nếu database được restore về 10:00 nhưng object store về 10:30, có thể xuất hiện tham chiếu đến file chưa có hoặc file mồ côi.

Các cách phối hợp có thể gồm:

- Chọn snapshot hoặc checkpoint có timestamp/sequence tương thích giữa các thành phần.
- Dừng hoặc quiesce ghi mới trong một cửa sổ được kiểm soát trước khi tạo backup nhất quán.
- Dùng transaction log, event log hoặc outbox để replay các thay đổi sau điểm phục hồi.
- Rebuild dữ liệu dẫn xuất như cache và search index từ nguồn chuẩn.
- Đối soát các sự kiện chưa hoàn tất và xử lý idempotently sau restore.

Không giả định snapshot riêng lẻ của từng dịch vụ tạo thành một điểm nhất quán toàn hệ thống. Cần biết công cụ có hỗ trợ application-consistent snapshot, quiescing, transaction coordination hay chỉ crash-consistent snapshot.

### Crash-consistent và application-consistent backup

Crash-consistent snapshot tương tự trạng thái sau khi máy bị tắt đột ngột: filesystem hoặc storage có thể đảm bảo tính nhất quán ở mức block, nhưng ứng dụng có thể cần recovery log để hoàn tất transaction. Application-consistent backup phối hợp với ứng dụng hoặc database để flush dữ liệu, freeze I/O hoặc tạo checkpoint theo cơ chế hỗ trợ.

Mức nhất quán cần phù hợp workload. Với database có write-ahead log, crash recovery có thể là một phần bình thường của restore. Với nhiều volume hoặc nhiều database liên quan, cần xác minh snapshot được tạo đồng thời hoặc có quy trình phối hợp. Không gọi một snapshot là application-consistent nếu chưa có bằng chứng từ công cụ và ứng dụng.

### Queue, event và message replay

Khi restore database nhưng broker vẫn giữ message mới hơn điểm phục hồi, consumer có thể áp dụng lại sự kiện hoặc tạo trạng thái không tương thích. Ngược lại, nếu queue được restore về thời điểm cũ hơn database, có thể thiếu event đã được xử lý trước đó.

Diễn tập cần xác định:

- Điểm offset/sequence của consumer tại thời điểm backup.
- Message nào đã được commit, ack hoặc xử lý nhưng chưa ghi nhận ở hệ thống khác.
- Có thể replay event theo thứ tự và với idempotency key hay không.
- Có cần tạm dừng producer/consumer trong giai đoạn phục hồi không.
- Cách xử lý message trùng, message mất và poison message.
- Điều kiện mở lại consumer và tốc độ replay để không làm quá tải dịch vụ.

### Dữ liệu dẫn xuất và cache

Cache, search index, materialized view và warehouse có thể được tái tạo từ nguồn chuẩn. Nếu có thể rebuild an toàn, phương án này đôi khi đơn giản hơn restore một snapshot cũ. Tuy nhiên, thời gian rebuild và tải phát sinh phải được tính vào RTO, và dữ liệu không thể tái tạo cần backup riêng.

## Diễn tập phục hồi sau ransomware hoặc xâm nhập

Cyber recovery cần kiểm chứng rằng tổ chức có thể phục hồi dữ liệu và dịch vụ từ một điểm được xác định an toàn. Backup còn tồn tại không đồng nghĩa backup sạch: attacker có thể đã truy cập backup credentials, xóa snapshot, mã hóa repository hoặc tồn tại trong hệ thống trước thời điểm backup.

Một diễn tập cyber recovery cần phối hợp với Security và Incident Response, đồng thời xem xét:

- Backup có immutable/WORM hoặc cơ chế chống xóa/sửa trái phép không?
- Danh tính và credential backup có tách khỏi production không?
- Có bản sao offline, cross-account hoặc cross-region theo mô hình đe dọa không?
- Có thể xác định thời điểm xâm nhập và chọn recovery point trước khi dữ liệu bị ảnh hưởng không?
- Có quy trình quét và xác minh môi trường phục hồi sạch không?
- Image, IaC, secret và công cụ quản trị được lấy từ nguồn tin cậy nào?
- Khóa mã hóa và quyền truy cập có thể phục hồi mà không dùng credential đã bị xâm nhập không?
- Có thể giữ môi trường phục hồi cô lập trước khi cho phép kết nối production không?

Quy trình tham khảo là tạo clean room, dựng hạ tầng từ nguồn đã xác minh, khôi phục danh tính và key management theo thứ tự an toàn, restore dữ liệu từ điểm được phê duyệt, quét và kiểm tra tính toàn vẹn, rồi mới kết nối từng dependency. Không kết nối ngay môi trường restore với mạng production nếu chưa có xác nhận từ người chỉ huy sự cố.

RTO của cyber recovery có thể dài hơn phục hồi lỗi hạ tầng thông thường vì cần điều tra phạm vi xâm nhập, thay credential, làm sạch image và xác nhận điểm backup an toàn. Nên có mục tiêu và kịch bản riêng thay vì giả định một lần restore database bình thường đã chứng minh khả năng chống ransomware.

## Đo lường và ghi nhận bằng chứng diễn tập

Bằng chứng cần cho phép một người đánh giá khác hiểu điều gì đã được thử, kết quả có đạt hay không và giới hạn nào còn tồn tại. Một báo cáo chỉ ghi “restore thành công” không đủ để kiểm tra.

### Timeline và các mốc đo

Ghi timestamp cho các sự kiện chính:

- Exercise declared / start time.
- Quyết định chọn recovery point và backup ID.
- Thời điểm có quyền truy cập, khóa và môi trường đích.
- Restore bắt đầu, kết thúc và các bước replay log.
- Database/data integrity checks bắt đầu, kết thúc.
- Ứng dụng khởi động, readiness đạt và smoke test hoàn tất.
- Hành trình nghiệp vụ được xác nhận.
- Thời điểm service recovery criteria đạt.

Nếu diễn tập có nhiều team, đồng bộ thời gian và dùng một nguồn timeline chung. Ghi cả thời gian chờ phê duyệt hoặc chờ nhà cung cấp, vì đây là một phần của thời gian phục hồi thực tế.

### Nội dung báo cáo

| Trường | Nội dung cần ghi |
|---|---|
| Exercise ID | Mã định danh, ngày và loại diễn tập |
| Service/scope | Dịch vụ, thành phần, vùng, dataset và hành trình được kiểm thử |
| Scenario | Tình huống giả lập và giả định |
| RTO/RPO target | Mục tiêu đã được phê duyệt trước diễn tập |
| Backup/recovery point | Backup ID, loại, thời điểm, log range và nguồn |
| Environment | Môi trường đích, cấu hình, phiên bản và mức cô lập |
| Participants | Người tham gia, vai trò và người quyết định |
| Timeline | Mốc bắt đầu/kết thúc của từng bước và tổng thời gian |
| Integrity result | Kiểm tra kỹ thuật và nghiệp vụ, số lượng, checksum hoặc invariant |
| Service validation | Smoke test và hành trình nghiệp vụ đã chạy |
| Actual RTO/RPO | Kết quả đo thực tế và cách tính |
| Findings | Lỗi, bước thủ công, phụ thuộc hoặc giới hạn phát hiện được |
| Actions | Owner, thời hạn, ưu tiên và tiêu chí đóng |
| Decision | Đạt, đạt có điều kiện hoặc chưa đạt; phạm vi kết luận |

Không đưa secret, private key, token hoặc payload nhạy cảm vào báo cáo. Có thể dẫn liên kết đến kho bằng chứng có kiểm soát, checksum, log đã làm sạch và định danh backup.

### Phân loại kết quả

| Kết quả | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Pass | Phạm vi và tiêu chí đã xác định đều đạt, RTO/RPO nằm trong mục tiêu | Lưu bằng chứng, cập nhật ngày kiểm thử và duy trì lịch diễn tập |
| Pass with gaps | Dịch vụ phục hồi nhưng còn bước thủ công, giới hạn hoặc tiêu chí phụ chưa đạt | Ghi rủi ro, owner, hạn xử lý và điều kiện vận hành tạm thời |
| Fail | Không restore được, dữ liệu không nhất quán, hành trình không hoạt động hoặc RTO/RPO vượt mục tiêu | Escalation, phân tích nguyên nhân và kế hoạch khắc phục trước khi chấp nhận readiness |
| Inconclusive | Diễn tập không đủ điều kiện kết luận, ví dụ môi trường đích sai hoặc thiếu dữ liệu thử | Xác định nguyên nhân và lên lịch diễn tập lại với phạm vi phù hợp |

Một kết quả Pass chỉ áp dụng cho phạm vi đã thử. Restore một database trong một vùng không chứng minh khả năng phục hồi toàn bộ hệ thống sau mất region. Báo cáo cần nói rõ điều gì đã được chứng minh và điều gì vẫn là giả định.

## Tổ chức diễn tập định kỳ và quản lý phát hiện

Tần suất diễn tập phụ thuộc mức độ quan trọng, tốc độ thay đổi, độ phức tạp, mức độ nhạy cảm dữ liệu, yêu cầu phục hồi và kết quả lần thử trước. Không có lịch cố định phù hợp cho mọi dịch vụ. Dịch vụ có RTO ngắn, dữ liệu thay đổi liên tục hoặc kiến trúc nhiều dependency thường cần kiểm chứng sâu hơn.

Các sự kiện nên kích hoạt diễn tập hoặc đánh giá lại:

- Thay đổi database engine, storage, backup tool, encryption key hoặc kiến trúc lưu trữ.
- Thay đổi vùng, tài khoản cloud, network, identity hoặc nhà cung cấp backup.
- Thay đổi schema, migration, queue, event flow hoặc dependency quan trọng.
- Thay đổi RTO/RPO, SLO, mức độ quan trọng hoặc yêu cầu nghiệp vụ.
- Sau sự cố dữ liệu, restore thất bại, backup bị xóa hoặc phát hiện lỗ hổng bảo mật.
- Sau thay đổi lớn về nhóm trực, quyền truy cập, runbook hoặc quy trình escalation.
- Khi backup retention, catalog hoặc chính sách immutable thay đổi.

Mọi phát hiện từ diễn tập cần có owner, mức ưu tiên, thời hạn, biện pháp tạm thời và tiêu chí đóng. Ví dụ, nếu restore đạt nhưng mất quá nhiều thời gian ở bước cấp hạ tầng, action có thể là tự động hóa provisioning và đo lại. Nếu RPO không đạt do log backup bị gián đoạn, cần xử lý pipeline log và kiểm thử lại điểm phục hồi.

Không đóng finding chỉ vì runbook đã được cập nhật. Nếu phát hiện liên quan đến khả năng kỹ thuật, cần chạy lại bước bị ảnh hưởng để xác nhận thay đổi đã giải quyết vấn đề.

## Ví dụ: diễn tập khôi phục dịch vụ API giao dịch

Giả sử một dịch vụ API gồm database giao dịch, object storage chứa chứng từ, message broker phát sự kiện và một nhóm worker cập nhật hệ thống downstream. Chủ sở hữu đã xác định mục tiêu RTO và RPO cho hành trình tạo và tra cứu giao dịch. Các con số mục tiêu phải được lấy từ quyết định nghiệp vụ của hệ thống thực tế; phần này chỉ minh họa cách tổ chức diễn tập.

### Kịch bản

Diễn tập giả lập database chính bị hỏng sau một thời điểm xác định. Nhóm cần phục hồi database từ base backup và transaction log đến recovery point được chọn, kiểm tra object liên quan, khôi phục message flow và xác nhận API có thể tạo/tra cứu giao dịch trong môi trường cô lập.

### Thực hiện

1. Exercise lead công bố kịch bản, ghi thời điểm bắt đầu và xác nhận các thành viên cùng phạm vi.
2. Database owner chọn base backup, log range và điểm phục hồi; kiểm tra checksum và khả năng giải mã.
3. Platform team cấp database mới trong network cô lập, áp dụng quyền và secret dành cho diễn tập.
4. Database owner restore base backup, replay transaction log và ghi thời gian từng bước.
5. Application team kiểm tra schema, index, sequence, constraint và các invariant giao dịch.
6. Object storage owner khôi phục hoặc xác minh version của chứng từ theo recovery point tương thích.
7. Nhóm message xác định offset và message đã xử lý; consumer được giữ dừng cho đến khi trạng thái database và broker được đối soát.
8. Ứng dụng khởi động với endpoint sandbox, chạy smoke test và một số hành trình nghiệp vụ đại diện.
9. Người xác nhận nghiệp vụ so sánh số lượng, trạng thái giao dịch và quan hệ chứng từ với baseline đã chuẩn bị.
10. Exercise lead tính actual RTO/RPO, ghi finding và xác nhận môi trường diễn tập được dọn dẹp an toàn.

### Đánh giá

Nếu database restore hoàn tất trong mục tiêu nhưng object storage chưa có đủ chứng từ, dịch vụ chưa đạt tiêu chí đầu cuối nếu chứng từ là một phần thiết yếu của hành trình. Nếu API hoạt động nhưng message backlog chưa được đối soát, nhóm cần ghi rõ chức năng nào chưa sẵn sàng và điều kiện trước khi mở consumer. Không được kết luận toàn bộ dịch vụ phục hồi chỉ dựa vào việc database đã mở kết nối.

Sau diễn tập, nhóm có thể phát hiện RTO thực tế bị chi phối bởi cấp hạ tầng và xác minh khóa, không phải tốc độ restore. Hành động khắc phục cần chỉ định owner, tự động hóa hoặc cải thiện quyền/khóa theo quy trình, sau đó diễn tập lại để đo hiệu quả.

## Mẫu kế hoạch diễn tập và bản ghi kết quả

YAML sau minh họa một cấu trúc quản lý diễn tập. Đây không phải schema bắt buộc của một công cụ cụ thể; các trường cần được điều chỉnh theo quy trình tổ chức.

```yaml
exercise:
  id: DR-EX-001
  service: example-transaction-api
  type: application-recovery
  scenario: "Primary database failure"
  scope:
    components:
      - primary-database
      - object-storage
      - message-broker
      - transaction-api
    environment: isolated-recovery
  objectives:
    rto_target: "approved-target"
    rpo_target: "approved-target"
    success_criteria:
      - "Database restored and integrity checks pass"
      - "Critical user journey completes"
      - "No unintended production side effects"
  recovery_point:
    backup_id: "backup-reference"
    base_backup_time: "YYYY-MM-DDTHH:MM:SSZ"
    target_time: "YYYY-MM-DDTHH:MM:SSZ"
    log_range: "log-or-lsn-range"
  controls:
    isolated_network: true
    production_outbound_blocked: true
    temporary_access_expiry: "YYYY-MM-DDTHH:MM:SSZ"
  roles:
    exercise_lead: "person-or-role"
    data_owner: "person-or-role"
    technical_owners:
      - "database-owner"
      - "platform-owner"
      - "application-owner"
    business_validator: "person-or-role"
  result:
    status: planned
    actual_rto: null
    actual_rpo: null
    integrity_check: pending
    evidence: []
    findings: []
```

Các định danh, ngày và mục tiêu trong ví dụ là giá trị thay thế. Không dùng `approved-target` như mục tiêu thực; phải liên kết đến quyết định RTO/RPO đã được phê duyệt và điền kết quả sau diễn tập.

## Tích hợp diễn tập khôi phục vào Operational Readiness Review

ORR cần xem bằng chứng phục hồi tương ứng với mức độ quan trọng và kiến trúc của dịch vụ. Người đánh giá nên kiểm tra:

1. RTO/RPO có được chủ sở hữu nghiệp vụ phê duyệt và có định nghĩa mốc đo rõ ràng không?
2. Backup có catalog, checksum/manifest, mã hóa và quyền truy cập có thể kiểm chứng không?
3. Có thể truy cập key, secret, certificate và công cụ restore khi production identity hoặc control plane gặp sự cố không?
4. Runbook mô tả thứ tự phục hồi, dependency, điểm quyết định và điều kiện dừng không?
5. Diễn tập gần nhất có restore thật hay chỉ kiểm tra trạng thái backup?
6. Dữ liệu sau restore đã được kiểm tra kỹ thuật và nghiệp vụ chưa?
7. Các thành phần liên quan có recovery point nhất quán hoặc quy trình replay/rebuild không?
8. Actual RTO/RPO có đạt mục tiêu và có timeline bằng chứng không?
9. Kịch bản mất vùng, ransomware hoặc lỗi quyền truy cập có được xem xét theo mức rủi ro không?
10. Có người trực, owner và vai trò business validation được xác định không?
11. Các finding từ lần diễn tập trước đã được đóng bằng bằng chứng chưa?
12. Có kế hoạch diễn tập lại sau thay đổi kiến trúc hoặc công cụ backup không?

Bằng chứng có thể gồm backup catalog, checksum report, restore logs, database integrity check, smoke test, business validation, timeline, actual RTO/RPO, biên bản tabletop và action register. Bằng chứng phải gắn với môi trường, phiên bản, recovery point, công cụ và phạm vi được thử.

Nếu chưa từng restore dữ liệu quan trọng, chưa thể truy cập khóa khi cần hoặc chưa biết thứ tự phục hồi các dependency, đó là khoảng trống readiness. Một ngoại lệ chỉ được chấp nhận theo đúng thẩm quyền, với biện pháp giảm thiểu, phạm vi phát hành và thời hạn kiểm chứng rõ ràng.

## Checklist kiểm chứng khả năng khôi phục

- [ ] RTO/RPO được xác định theo dịch vụ và nhóm dữ liệu, có owner phê duyệt.
- [ ] Điểm bắt đầu/kết thúc RTO và cách đo RPO được mô tả rõ.
- [ ] Backup catalog, định danh, manifest/checksum và key access đã được kiểm tra.
- [ ] Có thể truy xuất backup và khôi phục trong môi trường đích cô lập.
- [ ] Phiên bản công cụ, database, extension, schema và cấu hình tương thích.
- [ ] Chuỗi base backup và transaction log/WAL/binlog liên tục đến recovery point.
- [ ] Dữ liệu sau restore được kiểm tra checksum, constraint, quan hệ và invariant nghiệp vụ.
- [ ] Object, queue, cache, search index và dependency được phục hồi/rebuild/đối soát theo thứ tự.
- [ ] Ứng dụng khởi động, readiness đạt và hành trình nghiệp vụ quan trọng được xác nhận.
- [ ] Actual RTO/RPO được đo từ timeline và so với mục tiêu đã phê duyệt.
- [ ] Outbound side effect và truy cập production được cô lập trong diễn tập.
- [ ] Runbook có owner, quyền, khóa, bước thao tác, điều kiện dừng và escalation.
- [ ] Backup/restore sau ransomware có xem xét clean room, immutable copy và credential độc lập khi phù hợp.
- [ ] Finding có owner, ưu tiên, hạn xử lý và tiêu chí xác minh.
- [ ] Có lịch diễn tập tiếp theo và điều kiện kích hoạt đánh giá lại.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng; không dùng trạng thái backup job thành công thay cho restore test. Kết luận chỉ bao phủ phạm vi đã diễn tập và không tự động chứng minh mọi kịch bản thảm họa đều được đáp ứng.

## Những sai lầm thường gặp

- **Chỉ theo dõi backup job:** job xanh không chứng minh bản sao có thể khôi phục. Thực hiện restore và kiểm tra dữ liệu.
- **Đo RTO bằng thời gian chạy lệnh restore:** bỏ qua phê duyệt, cấp hạ tầng, khóa, kiểm tra và xác nhận nghiệp vụ. Đo từ mốc bắt đầu đến khi dịch vụ đạt tiêu chí phục hồi.
- **Coi lịch backup là RPO:** backup định kỳ có thể lỗi, trễ hoặc không nhất quán. Xác minh recovery point thực tế và chuỗi log.
- **Chỉ kiểm tra số lượng bản ghi:** bỏ sót quan hệ, trạng thái giao dịch, sequence và invariant nghiệp vụ. Dùng kiểm tra nhiều lớp.
- **Restore vào môi trường không cô lập:** ứng dụng có thể gửi giao dịch hoặc webhook thật. Chặn outbound và dùng dependency sandbox.
- **Không kiểm tra khóa và quyền:** backup tồn tại nhưng không giải mã được khi production identity bị mất. Diễn tập truy cập khóa và quyền khôi phục độc lập.
- **Bỏ qua dependency và thứ tự phục hồi:** database hoạt động nhưng queue, object hoặc identity không tương thích. Lập recovery map và kiểm thử đầu cuối.
- **Không tính backup/restore vào chi phí và năng lực:** restore có thể thiếu I/O, dung lượng hoặc quota đúng lúc thảm họa. Kiểm thử trên hạ tầng đại diện.
- **Không diễn tập người khác ngoài tác giả runbook:** quy trình phụ thuộc kiến thức cá nhân. Để người trực phù hợp thực hiện và ghi lại điểm khó hiểu.
- **Không kiểm tra ransomware:** backup trực tuyến có thể bị xâm nhập cùng production. Xem xét immutable/offline copy, clean room và credential độc lập.
- **Đóng finding khi tài liệu đã sửa:** thay đổi chưa được chứng minh. Chạy lại bước kiểm thử có liên quan.
- **Khẳng định phục hồi toàn hệ thống từ một bài test hẹp:** kết luận vượt quá bằng chứng. Ghi rõ phạm vi và giới hạn.

Khả năng khôi phục chỉ được chứng minh khi dữ liệu thực sự được phục hồi, tính toàn vẹn được xác nhận, các dependency cần thiết hoạt động và hành trình nghiệp vụ đạt tiêu chí trong giới hạn thời gian đã thống nhất. Diễn tập có kiểm soát biến kế hoạch backup/restore thành năng lực vận hành có thể đo, giúp nhóm phát hiện khoảng trống trước khi sự cố production xảy ra và đưa ra quyết định readiness dựa trên bằng chứng.
