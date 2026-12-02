# Vì sao bản sao lưu không đồng nghĩa có thể hoàn tác tức thời

Bản sao lưu (backup) là một bản dữ liệu được lưu để phục hồi khi dữ liệu gốc bị mất, hỏng hoặc không còn đáng tin cậy. Hoàn tác (rollback) là hành động đưa ứng dụng, cấu hình hoặc trạng thái dữ liệu trở về một trạng thái trước đó. Hai khái niệm có liên quan nhưng không tương đương. Có một bản backup tốt không có nghĩa nhóm vận hành có thể đưa hệ thống về trạng thái cũ ngay lập tức, cũng không bảo đảm mọi giao dịch phát sinh sau thời điểm backup đều có thể được giữ lại.

Khôi phục từ backup thường cần tạo lại database hoặc volume, nạp dữ liệu, áp dụng log giao dịch, kiểm tra tính nhất quán, điều chỉnh kết nối và chuyển lưu lượng. Quá trình này có thể mất nhiều phút hoặc nhiều giờ tùy kích thước dữ liệu, hạ tầng, tốc độ truyền và quy trình xác minh. Trong khi đó, rollback một bản phát hành ứng dụng có thể chỉ cần chuyển traffic về phiên bản trước, nhưng vẫn không an toàn nếu phiên bản mới đã thay đổi schema hoặc ghi dữ liệu theo định dạng mà phiên bản cũ không hiểu.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cần xem backup là một phần của khả năng phục hồi dữ liệu và disaster recovery. Quyết định rollback sau phát hành cần xét trạng thái ứng dụng, schema, dữ liệu đã được ghi, thời điểm phục hồi và tác động đến giao dịch của người dùng. Không nên giả định rằng thao tác triển khai phiên bản cũ sẽ tự động hoàn tác các thay đổi dữ liệu.

## 1. Backup và rollback giải quyết hai vấn đề khác nhau

**Backup** tạo ra một điểm hoặc tập điểm phục hồi. Nó giúp khôi phục dữ liệu sau sự cố như xóa nhầm, lỗi phần cứng, hỏng dữ liệu, mã độc hoặc migration gây hư hại.

**Rollback** thay đổi trạng thái đang hoạt động về một phiên bản hoặc trạng thái đã biết trước đó. Trong triển khai ứng dụng, rollback có thể bao gồm:

- Đưa traffic từ phiên bản mới về phiên bản trước.
- Khôi phục cấu hình hoặc feature flag.
- Triển khai lại artifact đã phát hành trước.
- Đảo ngược một migration nếu migration đó được thiết kế để đảo ngược an toàn.
- Khôi phục dữ liệu từ backup hoặc point-in-time recovery khi cần.

Một thao tác rollback có thể không cần restore backup nếu dữ liệu vẫn tương thích và lỗi chỉ nằm ở code hoặc cấu hình. Ngược lại, nếu dữ liệu đã bị xóa hoặc ghi sai, chuyển traffic về code cũ không khôi phục được dữ liệu đó. Khi ấy cần một quy trình phục hồi dữ liệu riêng.

| Khía cạnh | Backup | Rollback |
|---|---|---|
| Mục tiêu | Có nguồn dữ liệu để phục hồi | Quay lại phiên bản/trạng thái trước |
| Thời điểm | Được tạo trước hoặc trong quá trình vận hành | Được thực hiện sau khi cần quay lại |
| Đầu vào | Snapshot, bản dump, log giao dịch, metadata | Artifact cũ, cấu hình cũ, migration hoặc kế hoạch dữ liệu |
| Thời gian | Có thể lâu do restore và xác minh | Có thể nhanh nếu chỉ đổi traffic hoặc artifact |
| Tác động dữ liệu | Có thể thay thế dữ liệu hiện tại bằng dữ liệu ở điểm phục hồi | Có thể không thay đổi dữ liệu hoặc cần thao tác dữ liệu riêng |
| Rủi ro | Mất các thay đổi sau điểm phục hồi, thiếu backup hoặc không restore được | Phiên bản cũ không tương thích với schema/dữ liệu mới |

Backup là khả năng phục hồi; rollback là một quyết định và một chuỗi hành động. Backup có thể hỗ trợ rollback, nhưng bản thân file backup không thực hiện việc hoàn tác.

## 2. Vì sao restore không diễn ra tức thời?

Một bản backup thường được lưu ở nơi tách biệt với hệ thống đang phục vụ. Để sử dụng nó, nền tảng phải thực hiện nhiều bước:

1. Xác định đúng backup và thời điểm phục hồi.
2. Kiểm tra backup có đầy đủ, đọc được và thuộc đúng database/volume không.
3. Cấp phát hạ tầng hoặc dung lượng đích.
4. Tạo database, volume hoặc môi trường phục hồi.
5. Truyền hoặc giải nén dữ liệu.
6. Nạp snapshot hoặc bản dump.
7. Phát lại transaction log nếu cần để đạt thời điểm mong muốn.
8. Kiểm tra tính toàn vẹn, schema và các ràng buộc dữ liệu.
9. Kiểm tra quyền, encryption key, secret và kết nối phụ trợ.
10. Thực hiện cutover, chuyển ứng dụng sang dữ liệu đã phục hồi.
11. Theo dõi lỗi và xác minh nghiệp vụ sau khi chuyển.

Thời gian restore phụ thuộc dung lượng, định dạng backup, throughput lưu trữ, tốc độ mạng, số lượng transaction log, khả năng cấp phát máy và thời gian kiểm tra. Một database vài terabyte có thể cần nhiều giờ để nạp lại ngay cả khi file backup đã sẵn sàng.

Nếu backup nằm trong cùng tài khoản, cùng vùng lỗi hoặc cùng hệ thống lưu trữ với dữ liệu gốc, sự cố diện rộng có thể làm mất cả hai. Việc có bản sao không đồng nghĩa nó có thể truy cập trong lúc hệ thống chính gặp sự cố.

## 3. RPO và RTO: đo lượng dữ liệu có thể mất và thời gian phục hồi

Hai chỉ tiêu thường dùng trong kế hoạch backup và disaster recovery:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian từ điểm phục hồi đến thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận.

Ví dụ, RPO là 15 phút có nghĩa tổ chức chấp nhận mất tối đa khoảng 15 phút dữ liệu theo kịch bản đã xác định. RTO là 2 giờ có nghĩa mục tiêu là khôi phục dịch vụ trong vòng 2 giờ sau khi sự cố được xác nhận. Đây là mục tiêu cần kiểm chứng bằng diễn tập, không phải lời bảo đảm chỉ vì đã cấu hình lịch backup.

RPO và RTO khác nhau:

| Chỉ tiêu | Câu hỏi | Yếu tố ảnh hưởng |
|---|---|---|
| RPO | Có thể mất bao nhiêu dữ liệu? | Tần suất backup, transaction log shipping, replication và thời điểm phát hiện |
| RTO | Có thể ngừng dịch vụ bao lâu? | Tốc độ restore, năng lực hạ tầng, quy trình xác minh và cutover |

Backup hàng ngày có thể phù hợp với RPO 24 giờ nếu backup thành công và có thể phục hồi đến đúng điểm. Nó không đáp ứng RPO 15 phút nếu không có log giao dịch hoặc cơ chế phục hồi bổ sung.

Một quy trình restore kéo dài 5 giờ không đáp ứng RTO 1 giờ dù backup được tạo mỗi phút. Muốn giảm RTO, có thể cần standby environment, snapshot phục hồi nhanh, automation, dữ liệu đã được nạp sẵn hoặc kiến trúc chuyển đổi dự phòng.

## 4. Các loại backup và giới hạn của chúng

### Full backup

Sao lưu toàn bộ phạm vi dữ liệu được chọn tại thời điểm thực hiện. Restore thường dễ hiểu hơn vì có một bản đầy đủ, nhưng backup có thể tốn dung lượng và thời gian.

### Incremental backup

Chỉ lưu các thay đổi kể từ lần backup gần nhất theo quy tắc của công cụ. Tiết kiệm dung lượng và thời gian tạo, nhưng restore có thể cần full backup cùng chuỗi incremental liên quan. Nếu một phần trong chuỗi bị thiếu hoặc hỏng, quá trình phục hồi có thể thất bại.

### Differential backup

Lưu các thay đổi kể từ full backup gần nhất. Restore thường cần full backup và differential phù hợp. Kích thước differential có thể tăng dần cho đến lần full backup tiếp theo.

### Snapshot

Ghi lại trạng thái của volume, disk hoặc hệ thống lưu trữ tại một thời điểm theo cơ chế của nền tảng. Snapshot có thể tạo nhanh nhờ copy-on-write hoặc metadata, nhưng không phải snapshot nào cũng độc lập hoàn toàn với storage gốc. Một số snapshot chỉ là điểm tham chiếu đến block dữ liệu dùng chung.

### Transaction log backup / continuous archiving

Lưu log giao dịch hoặc WAL/binlog để có thể phát lại thay đổi sau một base backup. Cơ chế này hỗ trợ point-in-time recovery, nhưng cần chuỗi log liên tục và đúng thứ tự.

Mỗi loại có đặc điểm khác nhau. Cần đọc rõ backup bao gồm database, file, object, cấu hình, secret metadata hay chỉ một volume. Một bản backup database không tự bao gồm file người dùng trong object storage; một snapshot disk không tự bảo đảm database đang ở trạng thái nhất quán về nghiệp vụ.

## 5. Snapshot nhanh không đồng nghĩa restore nhanh

Snapshot có thể được tạo trong vài giây hoặc vài phút vì hệ thống chỉ lưu metadata và các block thay đổi. Nhưng thời gian tạo snapshot không cho biết thời gian phục hồi.

Khi restore, nền tảng có thể cần:

- Tạo volume mới từ snapshot.
- Khôi phục block dữ liệu theo cơ chế copy hoặc lazy loading.
- Đọc dữ liệu từ storage từ xa trong khi ứng dụng bắt đầu hoạt động.
- Chạy recovery log của filesystem hoặc database.
- Kiểm tra và sửa cấu trúc dữ liệu.
- Gắn volume vào workload mới và cập nhật quyền truy cập.

Một số hệ thống hỗ trợ clone hoặc instant recovery để khởi động nhanh trên snapshot, nhưng hiệu năng ban đầu có thể thấp do block được tải theo nhu cầu. Cần kiểm thử workload thực tế và xác định khi nào dữ liệu đã được nạp đầy đủ.

Ngoài ra, snapshot được tạo trong lúc database đang hoạt động có thể chỉ crash-consistent. Để đạt application-consistent snapshot, hệ thống cần phối hợp với database hoặc filesystem để flush dữ liệu và đảm bảo transaction ở trạng thái hợp lệ. Cần biết chính xác mức nhất quán mà nhà cung cấp cam kết.

## 6. Point-in-time recovery không phải nút undo

Point-in-time recovery (PITR) cho phép phục hồi database đến một thời điểm xác định trong khoảng thời gian mà base backup và transaction log còn đầy đủ.

Ví dụ, một migration chạy lúc 14:05 và vô tình xóa nhầm dữ liệu. Nếu hệ thống có base backup và log giao dịch liên tục, có thể tạo một database phục hồi đến 14:04:59 hoặc một thời điểm ngay trước thao tác lỗi.

Tuy nhiên, PITR thường tạo một bản database được phục hồi riêng. Nhóm cần:

1. Chọn thời điểm phục hồi chính xác.
2. Tạo database/instance mới từ base backup.
3. Phát lại log đến thời điểm đã chọn.
4. Xác minh dữ liệu và các ràng buộc.
5. So sánh với database hiện tại để hiểu phần dữ liệu sẽ mất.
6. Quyết định cutover, trích xuất dữ liệu cần thiết hoặc hợp nhất có chọn lọc.

PITR không tự biết giao dịch nào hợp lệ và giao dịch nào cần loại bỏ. Nếu phục hồi toàn bộ database về trước migration, các giao dịch hợp lệ phát sinh sau thời điểm đó cũng không còn trong bản phục hồi. Chúng có thể cần được tái tạo từ event log, đối soát hoặc quy trình nghiệp vụ.

Vì vậy, PITR là công cụ chọn điểm phục hồi; nó không tự động tạo một undo transaction an toàn cho mọi dữ liệu phát sinh sau đó.

## 7. Backup cần nhất quán về dữ liệu và thời điểm

Một ứng dụng có thể ghi dữ liệu vào nhiều hệ thống: database, object storage, message broker, search index và cache. Nếu chỉ backup database tại một thời điểm mà file hoặc message được ghi ở thời điểm khác, dữ liệu sau restore có thể không khớp.

Ví dụ:

- Database ghi bản ghi đơn hàng.
- Ứng dụng tải hóa đơn lên object storage.
- Một event được gửi vào broker để dịch vụ khác xử lý.

Nếu backup database xảy ra sau khi ghi đơn hàng nhưng backup object storage chưa chứa hóa đơn, bản phục hồi có thể có đơn hàng tham chiếu đến file không tồn tại. Nếu message đã được consumer xử lý nhưng database được restore về thời điểm trước đó, sự kiện có thể cần replay hoặc đối soát.

Cần xác định tính nhất quán cần thiết:

- **Crash-consistent:** dữ liệu tương đương trạng thái sau khi hệ thống dừng đột ngột; có thể cần database recovery.
- **Application-consistent:** ứng dụng hoặc database phối hợp để backup ở trạng thái nhất quán hơn.
- **Transaction-consistent:** các giao dịch được chốt theo ranh giới nhất quán.
- **Cross-system consistency:** nhiều hệ thống được chụp hoặc checkpoint theo một quy trình phối hợp.

Không phải mọi hệ thống đều hỗ trợ snapshot đồng thời xuyên nhiều dịch vụ. Có thể cần quiesce ghi, checkpoint, event log hoặc quy trình đối soát để khôi phục nhất quán nghiệp vụ.

## 8. Vì sao backup không thể tự đảo ngược migration?

Migration có thể thay đổi schema và dữ liệu:

- Xóa cột hoặc bảng.
- Gộp nhiều bản ghi.
- Chuẩn hóa hoặc biến đổi dữ liệu.
- Đổi kiểu, đơn vị hoặc encoding.
- Tạo giá trị suy ra từ dữ liệu cũ.
- Xóa dữ liệu trùng hoặc không còn hợp lệ.

Nếu migration đã chạy và ứng dụng tiếp tục ghi dữ liệu mới, restore backup trước migration sẽ đưa database về trạng thái cũ, đồng thời loại bỏ cả dữ liệu hợp lệ phát sinh sau backup. Đó không phải thao tác “chỉ hoàn tác migration”; nó là thay thế trạng thái dữ liệu hiện tại bằng một điểm cũ.

Ví dụ, backup được tạo lúc 10:00. Migration chạy lúc 10:05. Người dùng tạo 500 đơn hàng từ 10:00 đến 10:30. Nếu restore toàn bộ database về 10:00, 500 đơn hàng đó sẽ không còn trong bản phục hồi. Nhóm cần xác định có thể replay, trích xuất hoặc tái tạo chúng hay không trước khi cutover.

Đối với thay đổi schema, ưu tiên migration tương thích theo giai đoạn như expand-and-contract:

1. Thêm cấu trúc mới mà code cũ vẫn hoạt động được.
2. Triển khai code có thể đọc cả cấu trúc cũ và mới.
3. Chuyển dữ liệu hoặc ghi song song theo quy tắc rõ ràng.
4. Xác minh mọi consumer đã dùng cấu trúc mới.
5. Ngừng sử dụng cấu trúc cũ.
6. Xóa cấu trúc cũ trong một lần phát hành riêng sau khi hết thời gian rollback cần thiết.

Cách này giảm nhu cầu restore toàn bộ database chỉ để quay lại code cũ.

## 9. Rollback ứng dụng có thể làm dữ liệu mới không đọc được

Giả sử phiên bản 2 thay đổi cách ghi một trường từ chuỗi sang cấu trúc JSON. Sau khi phát hành, phiên bản 2 ghi hàng nghìn bản ghi theo định dạng mới. Nếu rollback binary về phiên bản 1, code cũ có thể không đọc được các bản ghi đó.

Rollback artifact thành công không có nghĩa service đã hoạt động đúng. Có thể xảy ra:

- Lỗi deserialize khi đọc dữ liệu mới.
- Consumer cũ không hiểu event mới.
- Migration đã xóa field mà code cũ cần.
- Phiên bản cũ ghi đè hoặc làm mất thông tin mới.
- Job nền chạy lại và xử lý dữ liệu theo giả định cũ.
- Cache chứa định dạng không tương thích.

Trước khi triển khai, cần xác định rollback compatibility: phiên bản cũ có thể chạy với schema và dữ liệu do phiên bản mới tạo ra không? Nếu không, cần kế hoạch forward-fix hoặc migration đảo ngược đã được kiểm thử trên bản sao dữ liệu.

Một rollback an toàn thường dựa vào việc duy trì tương thích trong cửa sổ rollout và rollback. Không nên coi việc còn lưu artifact cũ là bằng chứng rằng có thể chạy lại nó với dữ liệu hiện tại.

## 10. Replication không phải backup

Replication duy trì bản sao dữ liệu giữa các node hoặc vùng để tăng khả năng sẵn sàng và giảm thời gian failover. Nhưng thao tác sai có thể được sao chép sang bản replica.

Ví dụ:

- Một lệnh DELETE nhầm được replicate đến standby.
- Một migration làm hỏng dữ liệu được truyền đến replica.
- Ransomware mã hóa file được đồng bộ đến vùng dự phòng.
- Một lỗi logic ghi dữ liệu sai được replicate ngay lập tức.

Replication giúp tiếp tục phục vụ khi một node hỏng, nhưng không nhất thiết giữ được phiên bản dữ liệu trước lỗi. Backup cần có lịch sử, retention và khả năng khôi phục về thời điểm trước sự cố.

| Cơ chế | Mục tiêu chính | Hạn chế |
|---|---|---|
| Replication | Sẵn sàng và failover | Có thể sao chép cả thao tác xóa hoặc hỏng |
| Backup | Phục hồi dữ liệu ở điểm đã lưu | Restore có thể lâu và mất thay đổi sau điểm backup |
| Snapshot/versioning | Giữ trạng thái hoặc phiên bản storage | Phụ thuộc retention, consistency và cách restore |
| PITR | Phục hồi đến thời điểm trong log window | Cần chuỗi log liên tục và quy trình cutover |
| Export/archive | Lưu dữ liệu ở định dạng độc lập | Có thể cần thời gian import và chuyển đổi |

Một kiến trúc phục hồi tốt thường kết hợp replication để tăng availability và backup độc lập để phục hồi sau lỗi logic hoặc mất dữ liệu.

## 11. Bảo vệ backup khỏi cùng failure domain

Backup nên được bảo vệ khỏi những sự cố có thể ảnh hưởng hệ thống chính:

- Lưu bản sao ở tài khoản, subscription hoặc project riêng.
- Dùng vùng địa lý hoặc failure domain khác khi yêu cầu phục hồi cần điều đó.
- Bật immutability hoặc retention lock nếu phù hợp.
- Giới hạn quyền xóa và sửa backup.
- Dùng danh tính riêng cho job backup.
- Mã hóa dữ liệu và quản lý encryption key độc lập, có quy trình phục hồi key.
- Giám sát backup job, dung lượng, retention và lỗi đồng bộ.
- Kiểm tra khả năng truy cập backup trong kịch bản mất tài khoản hoặc mất vùng.
- Bảo vệ catalog, manifest và metadata cần để tìm đúng backup.

Mã hóa backup mà không có khả năng khôi phục encryption key có thể khiến dữ liệu không thể đọc. Cần lưu giữ key và quy trình truy cập khẩn cấp ở nơi an toàn, tách quyền khỏi hệ thống vận hành thường ngày.

Immutability cũng cần được kiểm tra theo đúng chính sách: thời hạn khóa, quyền bypass, phạm vi tài khoản và khả năng xóa khi hết retention. Không giả định rằng nhãn “immutable” bảo vệ mọi bản sao trước mọi loại quyền quản trị.

## 12. Backup chưa được restore thử thì chưa có bằng chứng phục hồi

Job backup báo thành công chỉ cho biết thao tác tạo backup đã hoàn tất theo tiêu chí của công cụ. Nó không chứng minh bản backup có thể được phục hồi thành công hoặc dữ liệu sau restore đáp ứng yêu cầu nghiệp vụ.

Một chương trình kiểm thử restore nên:

1. Chọn backup đại diện từ các ngày và loại backup khác nhau.
2. Tạo môi trường phục hồi cô lập.
3. Restore theo đúng runbook dự kiến.
4. Xác minh database mở được và recovery log hoàn tất.
5. Kiểm tra số lượng bản ghi, constraint, index và schema.
6. Chạy truy vấn hoặc smoke test nghiệp vụ.
7. Kiểm tra quyền, secret, encryption key và kết nối.
8. Đo thời gian từ lúc bắt đầu đến khi dữ liệu sẵn sàng.
9. Ghi nhận lỗi, bước thủ công và điểm nghẽn.
10. Cập nhật RTO/RPO thực tế và runbook.

Nên kiểm tra cả backup full, incremental/differential và PITR nếu các cơ chế đó được dùng. Với dữ liệu nhiều hệ thống, cần diễn tập quy trình phục hồi phối hợp và đối soát cross-system.

Restore test phải chạy ở môi trường cô lập để không vô tình thay thế database production hoặc gửi notification, thanh toán và message thật. Dữ liệu phục hồi cũng cần được bảo vệ như dữ liệu production.

## 13. Lựa chọn giữa restore toàn bộ, phục hồi chọn lọc và forward-fix

Không phải mọi lỗi dữ liệu đều cần restore toàn bộ database. Có ba hướng thường cân nhắc:

| Phương án | Khi phù hợp | Rủi ro/công việc |
|---|---|---|
| Full restore/PITR | Hỏng dữ liệu diện rộng, cần quay về điểm nhất quán | Mất thay đổi sau điểm phục hồi; cần cutover và đối soát |
| Selective recovery | Chỉ một bảng, nhóm bản ghi hoặc object bị ảnh hưởng | Cần hợp nhất dữ liệu cẩn thận, tránh ghi đè dữ liệu hợp lệ |
| Forward-fix/compensation | Có thể xác định và sửa trạng thái sai bằng logic mới | Cần hiểu đầy đủ tác động và kiểm thử thao tác bù |

**Full restore** có thể là lựa chọn đúng khi toàn bộ database bị hỏng hoặc không thể tin cậy. Nhưng nếu chỉ một tập bản ghi bị cập nhật sai, restore toàn bộ có thể gây mất nhiều giao dịch hợp lệ.

**Selective recovery** có thể restore backup vào một database tạm, sau đó trích xuất những bản ghi cần thiết và hợp nhất vào production. Cách này giảm mất dữ liệu nhưng cần xác định khóa, quan hệ, conflict và transaction.

**Forward-fix** sửa dữ liệu hiện tại bằng migration hoặc lệnh bù có kiểm soát. Nó phù hợp khi phạm vi sai lệch đã được xác định và dữ liệu hiện tại vẫn đáng tin cậy. Phải lưu audit log, chạy thử trên bản sao và bảo đảm thao tác có thể lặp an toàn hoặc có cơ chế đối soát.

## 14. Compensating transaction khác restore backup

Trong hệ thống nghiệp vụ, một thao tác có thể đã tạo side effect bên ngoài database: gửi thanh toán, gửi email, phát hành hóa đơn hoặc chuyển hàng. Restore database về trước thao tác không tự đảo ngược side effect đó.

Ví dụ, database được restore về trạng thái trước khi thanh toán, nhưng cổng thanh toán đã thực hiện charge. Hệ thống có thể hiển thị đơn hàng chưa thanh toán trong khi tiền đã bị trừ. Cần một thao tác nghiệp vụ bù như refund hoặc reconciliation với nhà cung cấp.

Compensating transaction là một hành động nghiệp vụ mới nhằm bù lại tác động của một hành động trước đó. Nó không phải lúc nào cũng là phép đảo ngược toán học chính xác và có thể cần phê duyệt, audit hoặc thông báo cho người dùng.

Một quy trình bù có kiểm soát cần:

- Xác định giao dịch gốc và trạng thái thực tế ở hệ thống ngoài.
- Dùng idempotency key hoặc mã tham chiếu để tránh bù trùng.
- Thực hiện hành động bù theo API/luồng nghiệp vụ chính thức.
- Ghi nhận mối liên hệ giữa giao dịch gốc và giao dịch bù.
- Đối soát kết quả với hệ thống bên ngoài.
- Không xóa lịch sử để giả vờ thao tác ban đầu chưa xảy ra.

Backup phục hồi dữ liệu lưu trữ; compensating transaction xử lý hậu quả nghiệp vụ đã phát sinh.

## 15. Quy trình quyết định khi deployment gây lỗi dữ liệu

Khi phát hiện lỗi sau phát hành, không nên lập tức restore backup. Trước tiên cần khoanh vùng và đánh giá:

1. Lỗi nằm ở code, cấu hình, schema hay dữ liệu đã ghi?
2. Phạm vi ảnh hưởng bắt đầu từ thời điểm nào?
3. Có thể dừng ghi sai bằng feature flag, traffic switch hoặc pause consumer không?
4. Phiên bản cũ có tương thích với schema và dữ liệu hiện tại không?
5. Có migration đảo ngược an toàn hay cần forward-fix?
6. Backup gần nhất là lúc nào và PITR log có bao phủ thời điểm cần thiết không?
7. Restore sẽ làm mất những giao dịch hợp lệ nào?
8. Có thể phục hồi chọn lọc hoặc replay event để giữ dữ liệu mới không?
9. Các side effect bên ngoài cần đối soát hoặc bù trừ là gì?
10. Ai phê duyệt cutover và tiêu chí xác minh sau phục hồi là gì?

Một runbook có thể đưa ra các nhánh:

- Nếu lỗi chỉ nằm ở giao diện hoặc logic không làm thay đổi dữ liệu, rollback artifact/flag có thể đủ.
- Nếu schema vẫn tương thích và chỉ một phần code lỗi, có thể rollback code rồi forward-fix.
- Nếu dữ liệu bị ghi sai nhưng có thể xác định chính xác, ưu tiên phục hồi chọn lọc hoặc migration sửa dữ liệu.
- Nếu dữ liệu bị hỏng diện rộng, dùng PITR/restore theo điểm đã xác định, rồi đối soát và cutover.
- Nếu side effect đã xảy ra ở hệ thống ngoài, thực hiện compensation hoặc reconciliation riêng.

## 16. Ví dụ: migration xóa nhầm dữ liệu

Giả sử một migration lúc 14:05 xóa các bản ghi được cho là đã hết hạn. Sau phát hành, nhóm phát hiện điều kiện lọc sai và đã xóa nhầm dữ liệu của khách hàng đang hoạt động. Database có backup lúc 13:00 và transaction log liên tục đến hiện tại.

Một quy trình phục hồi có thể là:

1. Dừng job hoặc code tiếp tục xóa dữ liệu.
2. Giữ nguyên database hiện tại để điều tra và lưu bằng chứng.
3. Tạo bản phục hồi riêng từ backup 13:00 và phát lại log đến 14:04:59.
4. Xác minh tập bản ghi đã bị xóa nhầm trong bản phục hồi.
5. Xác định các bản ghi đó có thay đổi hợp lệ sau 14:05 hay không.
6. Trích xuất bản ghi cần khôi phục và các quan hệ liên quan.
7. Hợp nhất có chọn lọc vào database hiện tại bằng script có transaction, audit và idempotency.
8. Đối soát số lượng bản ghi, khóa ngoại và các chỉ số nghiệp vụ.
9. Triển khai migration sửa điều kiện và bổ sung test regression.
10. Theo dõi sau sửa, ghi nhận nguyên nhân và cập nhật runbook.

Nếu không thể phục hồi chọn lọc an toàn, nhóm có thể phải cutover sang database PITR rồi tái tạo các giao dịch hợp lệ phát sinh sau thời điểm phục hồi từ event log, export hoặc đối soát nghiệp vụ. Đây là công việc phục hồi dữ liệu, không phải thao tác rollback đơn giản.

## 17. Thiết kế migration có khả năng phục hồi

Trước khi triển khai migration có tác động lớn, cần thiết kế cách phát hiện và phục hồi:

- Chạy migration trên dữ liệu đại diện và đo thời gian.
- Ước lượng lock, I/O, transaction log và dung lượng phát sinh.
- Chia migration lớn thành các batch có checkpoint.
- Dùng điều kiện idempotent để có thể tiếp tục sau khi gián đoạn.
- Lưu số lượng bản ghi trước/sau và checksum hoặc thống kê phù hợp.
- Giữ schema tương thích với phiên bản ứng dụng cũ trong cửa sổ rollback.
- Tạo backup/PITR checkpoint theo RPO/RTO và kiểm tra restore.
- Chuẩn bị forward-fix hoặc compensating action.
- Xác định tiêu chí dừng nếu số bản ghi thay đổi vượt dự kiến.
- Có kế hoạch khóa ghi hoặc maintenance window nếu migration yêu cầu.

Một migration có phương thức down không nhất thiết có thể khôi phục dữ liệu. Ví dụ, thêm cột có thể dễ rollback bằng cách xóa cột; nhưng nếu migration đã ghi dữ liệu mới vào cột đó rồi xóa cột, dữ liệu mới sẽ mất. Đối với migration phá hủy, phương thức down có thể không đảo ngược thông tin đã bị xóa hoặc biến đổi.

## 18. Checklist backup và phục hồi trước khi phát hành

Về backup:

- [ ] Xác định dữ liệu nào cần bảo vệ: database, file, object, queue, cấu hình và metadata.
- [ ] Có backup theo lịch và retention phù hợp.
- [ ] Có transaction log/PITR nếu RPO yêu cầu.
- [ ] Backup nằm ngoài failure domain chính theo yêu cầu.
- [ ] Có immutability hoặc hạn chế quyền xóa khi cần.
- [ ] Encryption key và catalog backup có thể truy cập trong sự cố.
- [ ] Job backup có cảnh báo và kiểm tra tính đầy đủ.

Về khả năng restore:

- [ ] Đã diễn tập restore vào môi trường cô lập.
- [ ] Đã đo RTO thực tế và xác nhận RPO.
- [ ] Kiểm tra được schema, constraint, index và dữ liệu nghiệp vụ.
- [ ] Có quy trình phục hồi log và chọn thời điểm PITR.
- [ ] Có kế hoạch cutover, rollback cutover và xác minh routing.
- [ ] Đã xác định các dữ liệu phát sinh sau điểm backup có thể bị mất.
- [ ] Có quy trình phục hồi chọn lọc hoặc tái tạo dữ liệu khi cần.

Về deployment và migration:

- [ ] Đánh giá tương thích giữa code cũ và schema/dữ liệu mới.
- [ ] Migration có test trên dữ liệu đại diện.
- [ ] Có ngưỡng dừng và giám sát số lượng bản ghi thay đổi.
- [ ] Có forward-fix hoặc compensating transaction khi rollback không an toàn.
- [ ] Xác định side effect bên ngoài cần đối soát.
- [ ] Có người chịu trách nhiệm phê duyệt restore/cutover.
- [ ] Runbook ghi rõ thao tác, thứ tự và tiêu chí thành công.

## Kết luận

Bản sao lưu cung cấp một điểm phục hồi dữ liệu; nó không tự động hoàn tác một deployment, một migration hoặc các giao dịch đã xảy ra sau thời điểm backup. Restore cần thời gian, hạ tầng, log giao dịch, kiểm tra tính nhất quán và quyết định cutover. RPO mô tả lượng dữ liệu có thể mất, còn RTO mô tả thời gian mục tiêu để phục hồi dịch vụ. Replication hỗ trợ availability nhưng có thể sao chép cả lỗi; PITR giúp chọn thời điểm phục hồi nhưng không tự hợp nhất giao dịch mới; compensating transaction xử lý side effect nghiệp vụ mà restore không thể đảo ngược.

Trước khi phát hành thay đổi dữ liệu, cần kiểm thử backup và restore, duy trì tương thích schema trong cửa sổ rollback, đo RPO/RTO và chuẩn bị phương án phục hồi chọn lọc hoặc forward-fix. Khi sự cố xảy ra, hãy xác định phạm vi dữ liệu bị ảnh hưởng và đánh giá các giao dịch hợp lệ sẽ mất trước khi quyết định restore.
