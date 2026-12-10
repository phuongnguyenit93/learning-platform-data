# Full backup, incremental backup và chuỗi phụ thuộc

Full backup và incremental backup là hai cách tạo bản sao dữ liệu có chi phí lưu trữ, thời gian chạy và yêu cầu khôi phục khác nhau. Full backup ghi lại toàn bộ phạm vi dữ liệu được chọn tại một thời điểm nhất định. Incremental backup chỉ ghi lại phần thay đổi kể từ mốc backup trước đó theo quy tắc của công cụ. Vì incremental thường dựa vào một bản backup nền và các phần thay đổi tiếp theo, những bản này tạo thành một **chuỗi phụ thuộc**. Thiếu hoặc hỏng một mắt xích có thể khiến toàn bộ điểm khôi phục phía sau không thể dựng lại.

Trong kiểm thử độ tin cậy, không thể đánh giá chiến lược backup chỉ bằng việc job kết thúc thành công hoặc dung lượng lưu trữ giảm. Cần xác minh chuỗi phụ thuộc đầy đủ, dữ liệu nhất quán, khóa giải mã và catalog còn sử dụng được, đồng thời thực hiện restore thật để đo thời gian khôi phục và điểm dữ liệu có thể phục hồi theo RTO/RPO.

## 1. Full backup và incremental backup

**Full backup** tạo bản sao của toàn bộ tập dữ liệu thuộc phạm vi đã chọn. Đây là một điểm nền độc lập về mặt logic để bắt đầu một lần khôi phục. Full backup thường tiêu tốn nhiều thời gian đọc dữ liệu, băng thông và dung lượng hơn một lần incremental, nhưng cấu trúc khôi phục đơn giản hơn vì không cần ghép nhiều phần thay đổi trước đó.

**Incremental backup** lưu các thay đổi phát sinh sau một mốc backup tham chiếu. Trong mô hình incremental phổ biến, mỗi lần chạy lấy thay đổi kể từ lần backup gần nhất, có thể là full hoặc incremental. Vì vậy, để khôi phục đến một thời điểm mới hơn, cần bản full nền và toàn bộ incremental liên quan theo đúng thứ tự.

| Đặc điểm | Full backup | Incremental backup |
| --- | --- | --- |
| Phạm vi dữ liệu | Toàn bộ dữ liệu được chọn | Phần thay đổi theo mốc tham chiếu |
| Thời gian tạo | Thường dài hơn khi dữ liệu lớn | Thường ngắn hơn nếu lượng thay đổi nhỏ |
| Dung lượng mỗi lần | Thường lớn hơn | Thường nhỏ hơn |
| Phụ thuộc khi restore | Cần bản full hợp lệ và metadata liên quan | Cần bản nền và mọi incremental bắt buộc trong chuỗi |
| Độ phức tạp khôi phục | Thường đơn giản hơn | Cao hơn do phải tìm, xác minh và áp dụng nhiều phần theo thứ tự |
| Rủi ro điển hình | Job không nhất quán, bản full hỏng hoặc không thể truy cập | Thiếu, hỏng, sai thứ tự hoặc không tương thích một mắt xích |

Các từ “full” và “incremental” có thể được triển khai khác nhau giữa sản phẩm. Một số công cụ theo dõi thay đổi ở cấp file, block, page hoặc transaction log; một số tạo full tổng hợp (synthetic full) bằng cách hợp nhất dữ liệu đã có. Khi lập kế hoạch, phải dựa vào ngữ nghĩa của công cụ và metadata thực tế, không giả định mọi incremental đều được tạo hoặc áp dụng theo cùng một cách.

### Phân biệt incremental và differential

Differential backup lưu thay đổi kể từ lần full gần nhất, còn incremental phổ biến lưu thay đổi kể từ lần backup ngay trước đó. Với một chuỗi có full vào Chủ nhật và backup mỗi ngày:

- Incremental: bản thứ Hai chứa thay đổi sau full; bản thứ Ba chứa thay đổi sau incremental thứ Hai; bản thứ Tư chứa thay đổi sau incremental thứ Ba.
- Differential: bản thứ Hai, thứ Ba và thứ Tư đều chứa thay đổi kể từ full Chủ nhật.

Do đó, khôi phục từ incremental thường cần áp dụng mọi mắt xích theo thứ tự; khôi phục từ differential thường cần full và bản differential gần nhất. Differential có thể lớn dần theo thời gian, trong khi incremental có thể tạo chuỗi dài hơn. Cần xác nhận chính xác định nghĩa của sản phẩm trước khi viết quy trình restore.

## 2. Chuỗi phụ thuộc của một điểm khôi phục

Một điểm khôi phục từ incremental không phải là một file đơn lẻ. Nó là tập hợp các thành phần cần thiết để tái tạo trạng thái dữ liệu tại một mốc. Một chuỗi đơn giản có thể biểu diễn như sau:

    Full F0
      |
      +--> Incremental I1
              |
              +--> Incremental I2
                      |
                      +--> Incremental I3
                              |
                              +--> Incremental I4

Trong ví dụ này, điểm khôi phục dựa trên I4 cần F0 và toàn bộ incremental bắt buộc từ I1 đến I4. Nếu I2 bị xóa, hỏng hoặc không giải mã được, I3 và I4 có thể vẫn tồn tại nhưng không đủ để dựng lại trạng thái theo chuỗi đó.

Một số hệ thống có thể tạo nhiều nhánh backup từ cùng một full nền, tạo full mới hoặc hợp nhất các incremental. Vì vậy, quan hệ phụ thuộc thực tế cần được đọc từ catalog hoặc manifest của công cụ. Không suy ra thứ tự chỉ từ tên file hay timestamp.

### Thông tin cần có cho mỗi mắt xích

Catalog hoặc manifest nên lưu tối thiểu:

- Backup ID duy nhất và loại backup (full, incremental, differential hoặc log).
- ID của bản nền và ID của backup cha mà bản incremental tham chiếu.
- Số thứ tự hoặc sequence, thời điểm bắt đầu/kết thúc và mốc dữ liệu được bao phủ.
- Phạm vi dữ liệu, database/schema/volume hoặc tập đối tượng được sao lưu.
- Định dạng, phiên bản công cụ, phiên bản schema hoặc thông tin tương thích khi restore.
- Kích thước, checksum hoặc hash và trạng thái xác minh.
- Thông tin mã hóa, phiên bản khóa hoặc định danh key cần để giải mã.
- Vị trí lưu trữ, bản sao dự phòng, trạng thái retention và quan hệ với các điểm khôi phục khác.

Metadata phải được bảo vệ cùng mức với dữ liệu backup. Có file dữ liệu mà thiếu catalog, manifest hoặc khóa giải mã vẫn có thể khiến bản backup không dùng được.

## 3. Xác định điểm khôi phục và thứ tự áp dụng

Để khôi phục một điểm từ chuỗi incremental, quy trình tổng quát gồm:

1. Chọn điểm khôi phục và xác định backup nền hợp lệ.
2. Đọc catalog để lấy danh sách đầy đủ các incremental và thành phần log bắt buộc.
3. Kiểm tra từng mắt xích tồn tại, đúng quan hệ cha/con, đúng phạm vi và đúng thứ tự.
4. Kiểm tra checksum, khả năng đọc, quyền truy cập và khóa giải mã trước khi bắt đầu restore.
5. Khôi phục full nền vào môi trường đích sạch hoặc vùng phục hồi được kiểm soát.
6. Áp dụng từng incremental theo thứ tự mà công cụ yêu cầu; xác minh kết quả sau từng giai đoạn nếu công cụ hỗ trợ.
7. Áp dụng transaction log hoặc journal nếu mục tiêu là khôi phục đến thời điểm chi tiết hơn.
8. Hoàn tất recovery, mở dịch vụ theo trình tự và xác minh dữ liệu cùng bất biến nghiệp vụ.

Thứ tự áp dụng là bắt buộc. Không được bỏ qua một incremental chỉ vì kích thước nhỏ hoặc timestamp gần nhau. Nếu một backup có trạng thái không rõ, phải điều tra và xác định lại chuỗi trước khi dùng nó làm điểm khôi phục.

Với cơ sở dữ liệu hỗ trợ point-in-time recovery (PITR), full và incremental có thể chỉ là một phần của chuỗi. Cần có transaction log, write-ahead log, archive log hoặc journal liên tục từ mốc nền đến thời điểm mục tiêu. Một log segment bị thiếu có thể giới hạn điểm khôi phục dù full và incremental đều đọc được. Phải kiểm tra quy tắc log sequence, checkpoint và tính liên tục theo tài liệu của hệ quản trị dữ liệu.

## 4. Tính nhất quán của backup

Backup đọc dữ liệu trong khi ứng dụng vẫn ghi có thể thu được các phần dữ liệu ở những thời điểm khác nhau. Vì vậy, backup thành công về mặt kỹ thuật chưa chắc tạo ra một điểm dữ liệu nhất quán về nghiệp vụ.

Các mức nhất quán thường gặp:

- **Crash-consistent:** dữ liệu tương đương trạng thái sau một sự cố mất điện hoặc dừng đột ngột; hệ thống đích có thể cần chạy recovery log khi khởi động.
- **Application-consistent:** ứng dụng hoặc dịch vụ liên quan được đưa vào trạng thái có thể sao lưu, chẳng hạn flush buffer, tạm dừng ghi hoặc gọi cơ chế freeze/thaw.
- **Transactionally consistent:** dữ liệu được ghi nhận tại một ranh giới giao dịch hoặc snapshot nhất quán, bảo đảm các giao dịch được phản ánh đầy đủ theo quy tắc của hệ thống.

Không phải mọi workload đều cần dừng ghi trong lúc backup. Cơ sở dữ liệu có thể cung cấp snapshot hoặc cơ chế backup trực tuyến riêng. Điều quan trọng là hiểu bảo đảm nhất quán của phương pháp đang dùng và kiểm tra được dữ liệu sau restore.

Với hệ thống phân tán, các thành phần có thể được backup ở những thời điểm khác nhau. Cần xác định ranh giới nhất quán giữa database, object storage, queue và các dịch vụ khác. Nếu một đơn hàng được lưu trong database nhưng tệp đính kèm hoặc thông điệp sự kiện chưa được sao lưu cùng điểm, restore có thể tạo trạng thái không đồng bộ. Có thể cần snapshot phối hợp, ghi nhận checkpoint chung hoặc quy trình đối soát sau phục hồi.

## 5. Tổ chức lịch full và incremental

Lịch backup là một đánh đổi giữa thời gian tạo backup, dung lượng lưu trữ, độ dài chuỗi và thời gian restore. Một ví dụ đơn giản là tạo full định kỳ và incremental giữa các lần full:

| Mốc | Backup | Phần phụ thuộc |
| --- | --- | --- |
| Chủ nhật 00:00 | Full F0 | Không phụ thuộc backup trước |
| Thứ Hai 00:00 | Incremental I1 | F0 |
| Thứ Ba 00:00 | Incremental I2 | F0 và I1 |
| Thứ Tư 00:00 | Incremental I3 | F0, I1 và I2 |
| Thứ Năm 00:00 | Incremental I4 | F0, I1, I2 và I3 |
| Chủ nhật kế tiếp 00:00 | Full F1 | Tạo nền mới cho chuỗi kế tiếp |

Đây là ví dụ minh họa theo mô hình incremental phụ thuộc lần chạy trước. Lịch thực tế cần xét tốc độ thay đổi dữ liệu, cửa sổ backup, tải nguồn, giới hạn mạng và mục tiêu phục hồi. Full quá thường xuyên có thể gây tải đọc lớn; full quá thưa có thể làm chuỗi incremental dài và tăng thời gian restore.

Khi chọn lịch, cân nhắc:

- Mức thay đổi dữ liệu mỗi giờ/ngày và dung lượng tăng trưởng.
- Thời gian full và incremental có thể hoàn thành trong cửa sổ cho phép.
- RTO cho phép khôi phục và áp dụng chuỗi trong thời gian nào.
- RPO yêu cầu và khoảng cách giữa các lần backup cùng log backup.
- Thời gian kiểm tra tính toàn vẹn, catalog và khóa mã hóa.
- Thời gian retention và cách xóa an toàn các chuỗi hết hạn.

## 6. Retention phải bảo toàn chuỗi phụ thuộc

Chính sách retention không thể xóa từng file backup một cách độc lập nếu các file còn lại phụ thuộc vào nó. Ví dụ, nếu I1, I2 và I3 đều cần F0, xóa F0 trong khi giữ các incremental đó sẽ tạo ra các điểm khôi phục không thể dựng lại.

Trước khi xóa một backup, hệ thống cần xác định:

1. Backup đó là nền của những điểm khôi phục nào còn trong thời hạn retention.
2. Có full mới hoặc full tổng hợp nào thay thế được các phụ thuộc hay không.
3. Catalog và metadata của chuỗi mới đã được xác minh trước khi xóa chuỗi cũ chưa.
4. Các bản sao ở vùng lưu trữ khác có cùng quan hệ phụ thuộc và chính sách xóa không.
5. Khóa mã hóa còn cần cho backup được giữ lại hay không.

Một quy trình retention an toàn có thể đánh dấu các điểm khôi phục còn hiệu lực, duyệt đồ thị phụ thuộc ngược từ các điểm đó để tìm mọi thành phần cần giữ, rồi chỉ xóa các đối tượng không còn được tham chiếu. Việc dọn dẹp cần có thể chạy lại an toàn và ghi log những đối tượng bị xóa. Nếu metadata quan hệ bị thiếu hoặc không nhất quán, nên dừng xóa tự động và yêu cầu đối soát.

## 7. Các lỗi làm đứt chuỗi backup

Một chuỗi có thể bị hỏng dù dashboard hiển thị job cuối cùng thành công. Các tình huống cần kiểm tra gồm:

- Một incremental bị thiếu, bị xóa nhầm hoặc upload chưa hoàn tất.
- Checksum không khớp do lỗi lưu trữ, truyền tải hoặc hỏng dữ liệu.
- Manifest trỏ đến sai backup cha hoặc sai phạm vi dữ liệu.
- Backup được tạo bởi phiên bản công cụ hoặc schema không tương thích với môi trường restore.
- Khóa mã hóa bị mất, hết quyền truy cập hoặc bị xoay vòng nhưng không giữ phiên bản cũ.
- Catalog bị hỏng hoặc bản sao catalog không được đồng bộ với dữ liệu backup.
- Transaction log có khoảng trống, thứ tự sai hoặc không còn đủ log để tới thời điểm cần khôi phục.
- Retention xóa bản full nền hoặc log vẫn còn được các điểm khôi phục phụ thuộc.
- Bản backup chỉ tồn tại ở cùng vùng lỗi với hệ thống nguồn hoặc tài khoản quản trị bị xâm phạm.

Nên kiểm tra tính toàn vẹn bằng checksum, xác minh manifest, kiểm tra khả năng đọc và restore thử. Một checksum đúng chỉ chứng minh dữ liệu khớp với checksum đã ghi; nó không chứng minh nội dung backup nhất quán hoặc ứng dụng có thể sử dụng dữ liệu sau restore.

## 8. Kiểm thử backup và restore theo chuỗi

Một bài kiểm thử đầy đủ cần xác minh cả quá trình tạo backup lẫn quá trình dựng lại dữ liệu.

### Kiểm thử tạo backup

1. Ghi lại phạm vi dữ liệu, phiên bản ứng dụng, trạng thái nguồn và thời điểm bắt đầu.
2. Tạo full backup; xác nhận job hoàn tất, catalog có ID nền và checksum được ghi.
3. Tạo các thay đổi dữ liệu có thể nhận diện, bao gồm thêm, sửa và xóa bản ghi.
4. Tạo incremental theo lịch; xác minh mỗi incremental tham chiếu đúng mốc trước đó theo quy tắc của công cụ.
5. Tạo thêm thay đổi ở các nhóm dữ liệu liên quan và tiếp tục backup.
6. Kiểm tra catalog, kích thước, checksum, log, quyền truy cập và khả năng giải mã.
7. Mô phỏng lỗi job hoặc gián đoạn upload trong môi trường thử; xác minh bản backup chưa hoàn tất không được đánh dấu là điểm khôi phục hợp lệ.

### Kiểm thử restore

1. Chọn một điểm khôi phục cụ thể và dựng danh sách phụ thuộc từ catalog.
2. Xác minh tất cả thành phần và khóa cần thiết có thể truy cập.
3. Restore full vào môi trường độc lập, không ghi đè dữ liệu sản xuất.
4. Áp dụng incremental theo đúng thứ tự; ghi lại thời gian và kết quả từng bước.
5. Áp dụng log nếu cần khôi phục đến một thời điểm cụ thể.
6. Chạy kiểm tra cấu trúc, số lượng bản ghi, checksum và bất biến nghiệp vụ.
7. Mở ứng dụng ở chế độ kiểm tra, chạy truy vấn hoặc giao dịch thử và xác minh các chức năng cần thiết.
8. Ghi lại thời điểm dịch vụ đạt trạng thái có thể phục vụ và dữ liệu mới nhất được khôi phục nhất quán.

Không dùng một lần kiểm tra backup thành công để thay cho restore test. Chỉ restore thật mới phát hiện được nhiều vấn đề về chuỗi phụ thuộc, quyền, khóa, định dạng, catalog và khả năng sử dụng dữ liệu.

## 9. Ví dụ khôi phục từ full và incremental

Giả sử một hệ thống có full F0 vào Chủ nhật 00:00 và các incremental I1, I2, I3, I4 lần lượt được tạo vào đầu mỗi ngày từ thứ Hai đến thứ Năm. Mục tiêu là khôi phục dữ liệu đến thứ Năm 15:00.

Quy trình có thể là:

1. Kiểm tra F0 và xác nhận phạm vi backup đúng.
2. Kiểm tra I1 đến I4 có mặt, checksum hợp lệ và liên kết đúng chuỗi.
3. Restore F0.
4. Áp dụng I1, I2, I3 và I4 theo thứ tự.
5. Nếu hệ thống có log backup liên tục, áp dụng log từ mốc sau I4 đến 15:00 theo quy tắc của hệ quản trị dữ liệu.
6. Hoàn tất recovery và đối chiếu dữ liệu ở thời điểm mục tiêu.

Nếu I2 thiếu hoặc hỏng trong mô hình incremental tuần tự, không thể đơn giản bỏ qua I2 rồi áp dụng I3 và I4. Cần tìm một chuỗi thay thế còn đầy đủ, chẳng hạn full khác, bản sao hợp lệ hoặc quy trình phục hồi khác đã được xác minh. Nếu không có, điểm khôi phục thứ Năm không khả dụng và phải chọn điểm gần hơn có chuỗi hoàn chỉnh.

Ví dụ cũng cho thấy điểm khôi phục gần nhất về thời gian không nhất thiết là điểm có thể phục hồi. RPO phải được tính từ điểm dữ liệu nhất quán mới nhất có thể restore thành công, không chỉ từ timestamp của file backup mới nhất.

## 10. Đo RTO và RPO từ kết quả restore

**RTO (Recovery Time Objective)** là thời gian gián đoạn tối đa mà tổ chức đặt mục tiêu để khôi phục dịch vụ về mức hoạt động chấp nhận được. **RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể mất, biểu diễn bằng khoảng thời gian từ thời điểm sự cố đến điểm dữ liệu nhất quán mới nhất có thể phục hồi.

Trong diễn tập, ghi các mốc:

- Thời điểm giả lập sự cố hoặc thời điểm phục hồi được yêu cầu.
- Thời điểm bắt đầu restore.
- Thời điểm full và incremental cuối cùng được áp dụng.
- Thời điểm log recovery hoàn tất.
- Thời điểm kiểm tra dữ liệu và bất biến nghiệp vụ hoàn tất.
- Thời điểm dịch vụ đạt tiêu chí sẵn sàng phục vụ.

Ví dụ: sự cố được giả lập lúc 14:00. Điểm dữ liệu nhất quán mới nhất có thể khôi phục là 13:52; dịch vụ vượt qua kiểm tra và sẵn sàng phục vụ lúc 14:35. RPO đo được là 8 phút, RTO đo được là 35 phút. Nếu mục tiêu lần lượt là RPO không quá 10 phút và RTO không quá 45 phút, lần diễn tập đạt hai mục tiêu đó khi các kiểm tra dữ liệu và chức năng đều thành công.

Không dừng đồng hồ RTO ngay khi lệnh restore kết thúc nếu dịch vụ chưa thể phục vụ. Thời gian kiểm tra dữ liệu, khởi động phụ thuộc, đồng bộ bản sao và xác minh nghiệp vụ đều có thể nằm trong thời gian phục hồi theo định nghĩa của tổ chức. Cần thống nhất mốc bắt đầu và kết thúc trước khi diễn tập.

## 11. Bảo vệ backup và khả năng khôi phục độc lập

Backup cần còn dùng được khi môi trường nguồn gặp sự cố hoặc bị xâm phạm. Vì vậy, cần đánh giá:

- Có bản sao ở failure domain khác, tài khoản hoặc vùng quản trị tách biệt hay không.
- Quyền xóa và sửa backup có được giới hạn; có cơ chế immutable hoặc object lock nếu yêu cầu bảo vệ chống sửa/xóa không.
- Dữ liệu và catalog có được mã hóa; khóa và quy trình khôi phục khóa có được bảo vệ, sao lưu và kiểm thử riêng không.
- Thông tin truy cập repository có còn dùng được trong kịch bản mất hệ thống định danh hoặc tài khoản nguồn không.
- Có đủ băng thông và dung lượng đích để restore trong RTO không.
- Phiên bản công cụ và tài liệu quy trình có sẵn trong môi trường khôi phục không phụ thuộc nguồn.

Snapshot của storage hoặc cloud có thể hữu ích, nhưng không tự động tương đương một backup độc lập. Nếu snapshot chia sẻ cùng tài khoản, vùng lỗi hoặc quyền xóa với nguồn, một sự cố quản trị có thể ảnh hưởng cả hai. Cần hiểu rõ tính độc lập và bảo đảm nhất quán của phương pháp snapshot đang dùng.

## 12. Bằng chứng cần lưu

Một báo cáo backup/restore có thể đánh giá được nên gồm:

- Phạm vi, nguồn dữ liệu, phiên bản ứng dụng và công cụ backup.
- Backup ID, loại backup, quan hệ cha/con và điểm dữ liệu được bao phủ.
- Timestamp, thời lượng, dung lượng, checksum và kết quả kiểm tra từng mắt xích.
- Catalog/manifest, trạng thái khóa mã hóa và quyền truy cập.
- Trình tự restore, thời gian từng bước, log lỗi và các lần retry.
- Kết quả kiểm tra cấu trúc, số lượng bản ghi, checksum và bất biến nghiệp vụ.
- Điểm dữ liệu nhất quán mới nhất được khôi phục, RPO và RTO đo được.
- Các chuỗi bị thiếu/hỏng, giới hạn của điểm khôi phục và hành động khắc phục.

Nên lưu bằng chứng theo Experiment ID hoặc mã diễn tập để liên kết backup job, restore job, log và kết quả đối soát. Tránh chỉ lưu ảnh dashboard hoặc trạng thái “Success”; cần giữ metadata và kết quả kiểm tra có thể tái lập.

## 13. Checklist kiểm thử chuỗi full và incremental

- [ ] Full backup có phạm vi rõ ràng, nhất quán và có catalog/manifest.
- [ ] Mỗi incremental tham chiếu đúng backup cha hoặc mốc nền theo quy tắc của công cụ.
- [ ] Chuỗi có đủ mắt xích và đúng thứ tự cho điểm khôi phục được chọn.
- [ ] Checksum, khả năng đọc, quyền truy cập và khóa giải mã đã được xác minh.
- [ ] Transaction log hoặc journal liên quan không có khoảng trống nếu cần PITR.
- [ ] Retention giữ lại mọi thành phần còn được điểm khôi phục hợp lệ phụ thuộc.
- [ ] Đã restore thật vào môi trường độc lập từ full và toàn bộ incremental cần thiết.
- [ ] Dữ liệu, giao dịch và bất biến nghiệp vụ sau restore đã được đối soát.
- [ ] RTO/RPO được đo theo mốc bắt đầu/kết thúc và điểm dữ liệu nhất quán đã thống nhất.
- [ ] Bằng chứng đủ để người khác lặp lại quy trình và hiểu các giới hạn.

Full backup cung cấp nền để khôi phục; incremental giảm lượng dữ liệu phải sao lưu mỗi lần nhưng tạo ra chuỗi phụ thuộc cần bảo toàn. Một chiến lược đáng tin cậy phải quản lý đúng quan hệ giữa các bản backup, bảo vệ dữ liệu và metadata, kiểm tra retention theo chuỗi, rồi thường xuyên restore thật để chứng minh điểm khôi phục có thể sử dụng và đáp ứng mục tiêu RTO/RPO.
