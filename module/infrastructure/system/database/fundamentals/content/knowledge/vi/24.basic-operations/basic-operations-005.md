# Khôi phục dữ liệu và vì sao phải kiểm chứng khả năng khôi phục

Một hệ thống cơ sở dữ liệu có thể gặp sự cố dù ứng dụng và máy chủ vẫn hoạt động: người dùng xóa nhầm dữ liệu, một bản cập nhật ghi sai hàng loạt, ổ đĩa hỏng, máy chủ bị mã hóa bởi mã độc hoặc một thao tác triển khai làm hỏng schema. Khi đó, câu hỏi quan trọng không chỉ là “đã sao lưu chưa?” mà là **có thể khôi phục đúng dữ liệu, về đúng thời điểm và trong thời gian chấp nhận được hay không**.

**Backup (sao lưu)** tạo ra bản sao dữ liệu để sử dụng khi có sự cố. **Restore (phục hồi từ bản sao lưu)** đưa dữ liệu từ bản sao đó trở lại một môi trường có thể sử dụng. **Recovery (khôi phục hoạt động và trạng thái dữ liệu)** có thể bao gồm restore, phát lại log giao dịch, kiểm tra tính nhất quán và đưa ứng dụng trở lại phục vụ. Ba khái niệm liên quan nhưng không đồng nghĩa.

Bài thuộc chương **Vận hành cơ bản** của **DATABASE_FUNDAMENTALS**. Người học sẽ hiểu mục tiêu RPO/RTO, các loại bản sao lưu, tính nhất quán của backup, phục hồi theo thời điểm (point-in-time recovery), bảo vệ và lưu giữ bản sao, quy trình restore, cách kiểm chứng khả năng khôi phục và vai trò của diễn tập. Ví dụ dùng PostgreSQL để minh họa; lệnh, định dạng và cơ chế cụ thể thay đổi theo DBMS và dịch vụ lưu trữ.

## 1. Backup, restore và recovery khác nhau thế nào?

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Backup** | Tạo bản sao dữ liệu có thể dùng về sau | Xuất một database ra file hoặc tạo bản sao vật lý |
| **Restore** | Đọc bản sao và dựng lại dữ liệu trong môi trường đích | Nạp file backup vào một database mới |
| **Recovery** | Đưa database về trạng thái nhất quán và đúng mục tiêu khôi phục | Restore bản nền rồi phát lại WAL đến trước thời điểm xóa nhầm |

Một file backup tồn tại không chứng minh rằng dữ liệu có thể phục hồi. File có thể bị thiếu, hỏng, mã hóa sai khóa, không tương thích phiên bản, hoặc không bao gồm các thành phần cần thiết. Chỉ một lần restore thực tế mới chứng minh được nhiều bước quan trọng của quy trình.

### 1.1. Những tình huống cần khôi phục

- **Lỗi con người:** xóa nhầm bảng, chạy UPDATE thiếu điều kiện hoặc ghi đè dữ liệu.
- **Lỗi ứng dụng:** phiên bản mới ghi dữ liệu sai hoặc migration làm thay đổi cấu trúc ngoài dự kiến.
- **Lỗi phần cứng/lưu trữ:** mất ổ đĩa, hỏng filesystem hoặc lỗi vùng lưu trữ.
- **Sự cố hạ tầng:** máy chủ, vùng triển khai hoặc tài khoản cloud gặp sự cố.
- **Tấn công:** ransomware xóa hoặc mã hóa cả dữ liệu và bản backup có thể truy cập.
- **Sai lệch dữ liệu được phát hiện muộn:** cần quay lại một mốc trước khi dữ liệu hỏng xuất hiện.

Mỗi tình huống có thể cần một cách khôi phục khác nhau. Khôi phục một bảng bị xóa nhầm có thể chỉ cần trích xuất một phần dữ liệu từ bản sao sang môi trường hiện tại. Mất toàn bộ máy chủ có thể cần dựng lại máy, phục hồi database, cấu hình, khóa và các dịch vụ phụ thuộc.

### 1.2. Backup không thay thế kiểm soát thay đổi

Backup hỗ trợ phục hồi sau sự cố, nhưng không thay thế quyền truy cập tối thiểu, review SQL, migration có kiểm soát, kiểm thử ứng dụng, giám sát và quy trình phê duyệt thao tác nguy hiểm. Những biện pháp này giúp giảm xác suất phải restore và giảm phạm vi dữ liệu bị ảnh hưởng.

## 2. Hai mục tiêu quan trọng: RPO và RTO

Khi thiết kế phương án khôi phục, cần thống nhất mức mất dữ liệu và thời gian gián đoạn mà nghiệp vụ chấp nhận.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường được diễn đạt bằng khoảng thời gian dữ liệu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động đã xác định.

Ví dụ, một hệ thống đặt mục tiêu RPO 15 phút và RTO 2 giờ:

- Khi có sự cố, dữ liệu được khôi phục về một điểm không cũ hơn quá 15 phút so với thời điểm sự cố theo cách đo đã thống nhất.
- Dịch vụ cần hoạt động trở lại trong tối đa 2 giờ, bao gồm thời gian phát hiện, quyết định, dựng môi trường, restore, kiểm chứng và chuyển ứng dụng.

RPO/RTO là **mục tiêu cần kiểm chứng**, không phải cam kết tự động có được chỉ bằng việc bật backup.

### 2.1. Phân biệt RPO và lịch sao lưu

Nếu chỉ tạo full backup mỗi ngày, khoảng mất dữ liệu tiềm năng sau sự cố có thể gần một ngày, tùy thời điểm backup và cách sử dụng log. Nếu kết hợp bản backup nền với WAL/log được lưu liên tục, có thể phục hồi tới thời điểm gần sự cố hơn.

Lịch backup không tự quyết định RPO. Cần xem cả tần suất tạo backup, độ trễ lưu log giao dịch, khả năng khôi phục tới thời điểm cụ thể, thời điểm backup hoàn tất và khả năng truy cập bản sao khi hệ thống chính gặp sự cố.

### 2.2. RTO bao gồm nhiều công đoạn

RTO không chỉ là thời gian chạy lệnh restore. Nó còn có thể gồm thời gian phát hiện sự cố, xác định phạm vi, cấp phát hạ tầng, lấy credential/khóa, truyền file backup, phát lại log, kiểm tra dữ liệu, cập nhật cấu hình kết nối và xác nhận ứng dụng hoạt động.

Một backup lớn có thể mất nhiều giờ để tải và phục hồi. Nếu RTO ngắn, cần đo thời gian trên dung lượng gần thực tế, chuẩn bị hạ tầng và tự động hóa các bước có thể.

### 2.3. Ví dụ lựa chọn mục tiêu

| Loại hệ thống | RPO/RTO minh họa | Ý nghĩa vận hành |
| --- | --- | --- |
| Công cụ nội bộ ít quan trọng | RPO 24 giờ, RTO 1 ngày | Có thể chấp nhận backup hằng ngày và quy trình restore thủ công |
| Ứng dụng bán hàng | RPO 15 phút, RTO 2 giờ | Cần backup nền, log liên tục, giám sát và diễn tập |
| Hệ thống giao dịch quan trọng | RPO vài phút hoặc thấp hơn, RTO ngắn | Cần thiết kế HA/DR, lưu log liên tục, tự động hóa và kiểm thử nghiêm ngặt |

Đây chỉ là ví dụ. Mục tiêu thật phải do chủ hệ thống và bên nghiệp vụ xác định theo tổn thất có thể chấp nhận, yêu cầu pháp lý, chi phí và năng lực vận hành.

## 3. Các kiểu sao lưu phổ biến

Không có một kiểu backup tối ưu cho mọi database. Cần hiểu dữ liệu nào được sao lưu, cách khôi phục và giới hạn của từng kiểu.

### 3.1. Logical backup

Logical backup xuất các đối tượng database ở mức logic như schema, bảng, dữ liệu, view hoặc routine dưới dạng lệnh SQL hay định dạng dump riêng.

Ví dụ công cụ PostgreSQL:

- `pg_dump` sao lưu một database.
- `pg_dumpall` có thể xuất nhiều database và các đối tượng toàn cluster như role/global objects theo phạm vi hỗ trợ.
- `pg_restore` phục hồi archive do pg_dump tạo ở định dạng phù hợp.

Ưu điểm:

- Có thể chọn database, schema hoặc bảng theo nhu cầu.
- Dễ chuyển dữ liệu giữa một số phiên bản/kiến trúc tương thích hơn backup vật lý.
- Có thể trích xuất một phần dữ liệu để phục hồi có chọn lọc.
- File dump có thể được kiểm tra, lưu trữ và xử lý như một artifact.

Giới hạn:

- Restore database lớn có thể chậm vì phải tạo đối tượng và nạp dữ liệu.
- Cần chú ý role, quyền, extension, collation và các đối tượng phụ thuộc.
- Không phải mọi thành phần cấp cluster đều nằm trong dump một database.
- Logical dump không nhất thiết giữ nguyên mọi đặc tính vật lý hoặc cấu hình máy chủ.

### 3.2. Physical backup

Physical backup sao chép các file dữ liệu và thành phần vật lý mà DBMS cần để dựng lại database cluster hoặc instance theo phương pháp được hỗ trợ.

Ưu điểm:

- Phù hợp database lớn cần phục hồi toàn bộ.
- Có thể phục hồi nhanh hơn logical restore trong nhiều tình huống.
- Có thể kết hợp với transaction log để phục hồi tới một thời điểm.

Giới hạn:

- Thường gắn với DBMS, định dạng lưu trữ, kiến trúc và quy tắc tương thích phiên bản cụ thể.
- Không thuận tiện để trích riêng một bảng.
- Cần sao lưu đúng cách khi database đang chạy; không tùy tiện copy thư mục dữ liệu đang hoạt động.
- Cần quản lý log, manifest, tablespace và cấu hình phục hồi tương ứng.

### 3.3. Full, incremental và differential backup

| Kiểu | Nội dung | Khôi phục thường cần |
| --- | --- | --- |
| **Full backup** | Bản sao đầy đủ theo phạm vi đã chọn | Bản full |
| **Incremental backup** | Các thay đổi kể từ bản backup trước đó theo chuỗi incremental | Bản full và các incremental liên quan theo đúng thứ tự |
| **Differential backup** | Các thay đổi kể từ lần full gần nhất | Bản full và bản differential cần thiết |

Tên gọi và cách triển khai phụ thuộc công cụ. Một số DBMS có cơ chế incremental riêng; một số giải pháp backup bên ngoài xây dựng incremental dựa trên block hoặc snapshot.

Incremental tiết kiệm dung lượng và thời gian tạo bản sao, nhưng chuỗi phụ thuộc có thể làm restore phức tạp. Nếu thiếu một mắt xích, các bản sau đó có thể không đủ để dựng lại trạng thái mong muốn. Vì vậy, phải kiểm thử cả chuỗi backup chứ không chỉ kiểm tra file cuối cùng.

### 3.4. Snapshot lưu trữ

Snapshot là ảnh chụp trạng thái của volume, filesystem hoặc dịch vụ lưu trữ tại một thời điểm. Snapshot có thể được tạo nhanh và hỗ trợ sao chép volume hoặc khôi phục môi trường.

Tuy nhiên, snapshot của storage **không tự động đồng nghĩa với backup database nhất quán**. Cần biết snapshot là:

- **Crash-consistent:** tương đương trạng thái sau một lần máy bị dừng đột ngột; DBMS có thể cần recovery bằng log.
- **Application-consistent:** được phối hợp với DBMS để tạo mốc dữ liệu phù hợp, theo cơ chế của DBMS hoặc nhà cung cấp.
- **Multi-volume consistent:** nếu dữ liệu và WAL nằm trên nhiều volume, snapshot phải bảo đảm các volume được chụp ở mốc tương thích.

Không copy tùy tiện các file data đang thay đổi rồi coi đó là một physical backup hợp lệ. Hãy dùng công cụ backup được DBMS hỗ trợ hoặc cơ chế snapshot đã được xác nhận cho DBMS cụ thể.

### 3.5. Backup và transaction log

Nhiều DBMS ghi lại thay đổi vào transaction log. PostgreSQL dùng **WAL (Write-Ahead Log)**. Khi kết hợp một bản backup nền với các WAL segment cần thiết, hệ thống có thể phát lại thay đổi sau thời điểm backup để tiến tới một điểm khôi phục.

Đây là nền tảng của **point-in-time recovery (PITR)**. Backup nền cung cấp trạng thái ban đầu; log giao dịch đưa trạng thái tiến tới thời điểm mục tiêu.

```mermaid
flowchart LR
    B["Base backup"] --> W1["WAL segment 1"]
    W1 --> W2["WAL segment 2"]
    W2 --> W3["WAL segment 3"]
    W3 --> T["Recovery target"]
    T --> R["Database đã phục hồi"]
```

Nếu thiếu WAL cần thiết giữa bản backup và thời điểm mục tiêu, không thể phát lại liên tục đến điểm đó. Vì vậy, lưu trữ WAL là một phần của kế hoạch backup/PITR, không phải một tùy chọn phụ.

## 4. Backup phải nhất quán với database

Database có thể đang nhận INSERT, UPDATE và DELETE trong khi backup được tạo. Bản sao cần thể hiện một trạng thái có ý nghĩa theo quy tắc nhất quán của DBMS.

### 4.1. Snapshot logic nhất quán

Công cụ logical backup thường dùng cơ chế snapshot hoặc transaction phù hợp để đọc một trạng thái dữ liệu nhất quán trong suốt quá trình dump, theo khả năng của DBMS. Điều này giúp tránh dump một số bảng trước transaction và một số bảng sau transaction theo cách tạo ra trạng thái không đồng bộ.

Nếu backup nhiều database riêng rẽ, không mặc định các dump có cùng một mốc nhất quán toàn cluster. Các database có thể thay đổi giữa thời điểm tạo từng bản dump.

### 4.2. Physical online backup

Online physical backup phải tuân thủ giao thức backup của DBMS và thường cần WAL/log để xử lý thay đổi xảy ra trong lúc sao chép. Việc chỉ copy file dữ liệu đang mở có thể tạo ra một tập file không nhất quán.

Dùng công cụ native như pg_basebackup cho PostgreSQL hoặc cơ chế backup online chính thức của DBMS. Đọc tài liệu đúng phiên bản để hiểu điều kiện bắt buộc, log cần lưu và cách hoàn tất backup.

### 4.3. Dữ liệu và cấu hình đi kèm

Một database có thể phụ thuộc vào các thành phần ngoài file dữ liệu:

- Role, user, quyền và cấu hình xác thực.
- Extension, plugin và phiên bản tương thích.
- Tablespace, đường dẫn lưu trữ và quyền filesystem.
- Tham số cấu hình, encoding, locale/collation.
- Certificate, secret hoặc khóa mã hóa.
- Job, scheduler, replication slot hoặc cấu hình tích hợp bên ngoài.

Không phải mọi thành phần đều nằm trong một file backup. Hãy lập danh sách dependency và lưu cấu hình/secret theo quy trình riêng an toàn. Không ghi khóa giải mã hoặc mật khẩu dạng rõ vào cùng nơi với backup được mã hóa.

## 5. Thiết kế chính sách backup

Một chính sách backup phải trả lời được: sao lưu cái gì, khi nào, lưu ở đâu, giữ trong bao lâu, ai có quyền truy cập và làm sao biết bản sao có thể restore.

### 5.1. Xác định phạm vi

Phân loại dữ liệu theo mức độ quan trọng:

- Database production và các schema nghiệp vụ.
- Database cấu hình hoặc metadata của ứng dụng.
- Role, quyền và đối tượng cấp cluster.
- File đính kèm hoặc object storage có liên kết với hàng database.
- Cấu hình triển khai, migration và phiên bản ứng dụng.
- Log giao dịch cần thiết cho PITR.

Nếu một hàng database chứa đường dẫn tới file trên object storage, chỉ backup database có thể chưa đủ để khôi phục toàn bộ hồ sơ. Cần phối hợp mốc backup của database và hệ thống lưu file.

### 5.2. Chọn lịch và retention

Ví dụ một chính sách minh họa:

| Hoạt động | Lịch | Mục tiêu |
| --- | --- | --- |
| Logical dump cho database vừa | Hằng ngày | Khôi phục chọn lọc và chuyển môi trường |
| Physical base backup | Hằng tuần | Phục hồi toàn bộ cluster |
| Lưu WAL liên tục | Theo cấu hình archive | PITR giữa các base backup |
| Kiểm tra manifest/checksum | Sau mỗi lần backup | Phát hiện file thiếu hoặc hỏng sớm |
| Restore thử nghiệm | Hằng tháng | Chứng minh quy trình phục hồi |
| Diễn tập DR toàn hệ thống | Theo quý hoặc theo mức rủi ro | Kiểm tra RTO, phối hợp và runbook |

Lịch thực tế cần đáp ứng RPO/RTO và dung lượng. Retention quy định thời gian giữ backup, WAL và snapshot; cần tính dung lượng tăng theo thời gian và quy định lưu giữ dữ liệu.

### 5.3. Quy tắc 3-2-1

Một hướng dẫn phổ biến là quy tắc **3-2-1**:

- Có ít nhất 3 bản dữ liệu (tính cả bản đang sử dụng).
- Lưu trên 2 loại phương tiện hoặc miền lỗi độc lập.
- Có ít nhất 1 bản ở ngoài địa điểm/hệ thống chính.

Trong môi trường hiện đại, có thể mở rộng thành 3-2-1-1-0: thêm một bản offline/immutable và không có lỗi backup chưa được phát hiện sau kiểm tra. Đây là cách ghi nhớ, không phải tiêu chuẩn thay thế đánh giá rủi ro. Ba bản sao cùng nằm trong một tài khoản cloud với cùng quyền xóa vẫn có thể bị xóa cùng lúc.

### 5.4. Offsite và immutable backup

- **Offsite:** lưu một bản ở vùng hoặc tài khoản tách biệt để sự cố tại nơi chính không phá hủy mọi bản sao.
- **Offline:** bản sao không luôn kết nối với mạng hoặc tài khoản vận hành thường ngày.
- **Immutable:** chính sách lưu trữ ngăn sửa/xóa bản sao trong thời hạn được bảo vệ, kể cả khi credential vận hành bị xâm phạm, theo cơ chế và giới hạn của nhà cung cấp.

Cần kiểm tra quyền quản trị, retention lock, khả năng xóa tài khoản, và quy trình khôi phục khi mất quyền truy cập. Immutable không giúp ích nếu không có khóa giải mã hoặc nếu toàn bộ dữ liệu đã được backup sau khi bị mã hóa/hỏng.

## 6. Bảo vệ backup và quyền truy cập

Backup thường chứa toàn bộ dữ liệu nhạy cảm của hệ thống. File backup có thể còn nguy hiểm hơn một bản ghi đơn lẻ vì nó tập hợp dữ liệu của nhiều người dùng.

### 6.1. Mã hóa khi truyền và khi lưu

- Mã hóa đường truyền khi tải backup tới kho lưu trữ.
- Mã hóa backup khi lưu theo chính sách bảo mật.
- Quản lý khóa giải mã tách khỏi vị trí lưu backup.
- Kiểm soát rotation, version, quyền đọc và quy trình khôi phục khóa.
- Thử giải mã trong diễn tập; backup mã hóa nhưng không còn khóa là backup không dùng được.

### 6.2. Tài khoản và quyền riêng

Dùng danh tính dịch vụ riêng cho backup, restore và quản trị. Giới hạn quyền đọc/ghi/xóa theo nhiệm vụ. Không dùng chung tài khoản superuser database và tài khoản storage admin cho mọi tác vụ.

Một kẻ tấn công chiếm được ứng dụng không nên tự động có quyền xóa backup ngoài hệ thống. Tách tài khoản, MFA, approval cho thao tác phá hủy và audit log giúp giảm rủi ro.

### 6.3. Kiểm soát thông tin nhạy cảm trong file dump

Logical dump có thể chứa dữ liệu cá nhân, token hoặc thông tin bí mật. Không gửi file dump production qua email/chat hoặc đặt vào thư mục chia sẻ công khai. Khi cần dữ liệu để thử nghiệm, dùng dữ liệu giả lập hoặc quy trình masking có kiểm soát.

## 7. Khôi phục tới một thời điểm: Point-in-Time Recovery

PITR cho phép phục hồi database về một thời điểm nằm sau bản backup nền, miễn là có đầy đủ log cần thiết và cấu hình recovery phù hợp.

Ví dụ, một câu lệnh xóa nhầm chạy lúc 14:35. Nếu bản backup gần nhất được tạo trước đó và WAL đã được lưu liên tục, có thể dựng một bản database mới rồi phát lại log tới thời điểm ngay trước thao tác xóa.

### 7.1. Các thành phần của PITR

1. **Base backup:** bản sao vật lý nền.
2. **WAL archive:** chuỗi log liên tục bắt đầu từ mốc cần thiết.
3. **Recovery configuration:** hướng dẫn DBMS tìm WAL và dừng tại mục tiêu.
4. **Recovery target:** thời điểm, transaction ID, tên restore point hoặc mục tiêu khác mà DBMS hỗ trợ.

PITR không thể vượt qua một khoảng WAL bị mất. Hãy giám sát archive lag, lỗi upload và dung lượng lưu WAL; chỉ có file base backup là chưa đủ.

### 7.2. Ví dụ quy trình PostgreSQL ở mức khái niệm

Một quy trình PITR điển hình:

1. Chọn base backup hợp lệ trước thời điểm cần khôi phục.
2. Dựng một thư mục dữ liệu/instance mới tách biệt.
3. Phục hồi nội dung base backup bằng công cụ phù hợp.
4. Cấu hình nơi lấy WAL archive và lệnh restore WAL.
5. Đặt recovery target, chẳng hạn thời điểm ngay trước thao tác sai.
6. Tạo tín hiệu/cấu hình recovery theo phiên bản PostgreSQL đang dùng rồi khởi động instance.
7. Chờ recovery hoàn tất và xác minh trạng thái.
8. Kiểm tra dữ liệu nghiệp vụ trước khi chuyển ứng dụng sang instance mới.

Tên file cấu hình và cách khai báo recovery target đã thay đổi giữa các phiên bản PostgreSQL. Cần theo tài liệu đúng phiên bản thay vì sao chép một cấu hình cũ một cách máy móc.

### 7.3. Phục hồi vào thời điểm nào?

Không nên phục hồi đúng thời điểm phát hiện sự cố nếu dữ liệu đã hỏng từ trước đó. Hãy xác định khi nào thao tác sai được thực hiện, dữ liệu bắt đầu sai từ lúc nào, có transaction hợp lệ nào cần giữ sau mốc đó không, và có thể trích xuất dữ liệu đúng từ bản phục hồi rồi nhập lại production không.

Đối với thao tác xóa nhầm, thường an toàn hơn khi restore vào một instance tách biệt, kiểm tra và trích xuất phần dữ liệu cần thiết, thay vì lập tức thay thế production bằng toàn bộ database cũ. Cách này giảm nguy cơ làm mất các giao dịch hợp lệ phát sinh sau mốc khôi phục.

## 8. Ví dụ backup và restore PostgreSQL

Các ví dụ sau minh họa logical backup. Hãy chạy bằng tài khoản có quyền phù hợp, trong môi trường được phê duyệt và nơi lưu file đã được bảo vệ. Thay host, database, user và đường dẫn theo môi trường thật; không đặt mật khẩu trực tiếp trong command history.

### 8.1. Tạo logical backup dạng custom

```bash
pg_dump \
  --host=db-host \
  --username=backup_user \
  --format=custom \
  --file=shop_2026-12-15.dump \
  shop
```

Định dạng custom phù hợp với pg_restore và cho phép chọn đối tượng, thứ tự hoặc mức song song theo khả năng công cụ. File này là dump của database được chỉ định; nó không tự bao gồm mọi role và cấu hình cấp cluster.

### 8.2. Kiểm tra danh mục trong archive

```bash
pg_restore --list shop_2026-12-15.dump
```

Lệnh list giúp xác nhận archive có thể được đọc và xem các đối tượng được chứa. Đây là bước kiểm tra sơ bộ, không chứng minh restore hoàn chỉnh hoặc dữ liệu nghiệp vụ hợp lệ.

### 8.3. Restore vào database thử nghiệm mới

```bash
createdb --host=db-test --username=restore_user shop_restore_test

pg_restore \
  --host=db-test \
  --username=restore_user \
  --dbname=shop_restore_test \
  --no-owner \
  shop_2026-12-15.dump
```

Dùng database hoặc instance thử nghiệm riêng để không ghi đè production. Tùy môi trường, có thể cần tạo role, extension, schema và quyền trước khi restore. Tùy chọn `--no-owner` thay đổi cách áp dụng ownership; chỉ dùng khi chính sách môi trường đích yêu cầu và đã có kế hoạch gán quyền phù hợp.

### 8.4. Kiểm tra dữ liệu sau restore

Sau restore, kiểm tra các điều kiện cụ thể:

```sql
SELECT COUNT(*) FROM customers;
SELECT COUNT(*) FROM orders;
SELECT COUNT(*) FROM order_items;

SELECT COUNT(*)
FROM order_items oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL;
```

Các truy vấn trên chỉ là ví dụ. Số lượng hàng phải được so sánh với baseline hoặc báo cáo phù hợp; truy vấn kiểm tra orphan rows cần phản ánh đúng schema thực tế. Nên chạy thêm smoke test của ứng dụng, constraint checks, truy vấn quan trọng và kiểm tra quyền.

### 8.5. Dump role/global objects

Với PostgreSQL, các role và đối tượng toàn cluster không nằm đầy đủ trong một pg_dump database đơn lẻ. Có thể cần backup globals riêng bằng công cụ phù hợp, chẳng hạn pg_dumpall với tùy chọn chỉ xuất globals. Quản lý file này cẩn thận vì nó có thể chứa thông tin định nghĩa role và quyền.

## 9. Quy trình restore có kiểm soát

Khi có sự cố, thao tác khôi phục cần được thực hiện như một quy trình có người chịu trách nhiệm, mốc thời gian và kiểm tra rõ ràng.

### 9.1. Trước khi restore

1. **Xác nhận sự cố:** xác định database, bảng, tenant hoặc cluster bị ảnh hưởng.
2. **Ngăn thiệt hại tiếp diễn:** dừng job hoặc luồng ghi sai; cô lập tài khoản/host nếu nghi bị xâm nhập.
3. **Bảo toàn chứng cứ:** lưu log, thời điểm, query ID và thông tin sự cố theo quy trình.
4. **Chọn mục tiêu:** thống nhất RPO, RTO và recovery point với người chịu trách nhiệm nghiệp vụ.
5. **Chọn nguồn backup:** xác nhận base backup, WAL/log, manifest, checksum, khóa giải mã và quyền truy cập.
6. **Chuẩn bị môi trường đích:** dung lượng, phiên bản DBMS, extension, role, network và bảo mật.

### 9.2. Trong khi restore

- Dùng môi trường đích tách biệt và kiểm soát quyền truy cập.
- Ghi lại bản backup, log range và recovery target được dùng.
- Theo dõi tiến độ, dung lượng, lỗi đọc file, lỗi giải mã và lỗi DBMS.
- Không cho ứng dụng production ghi vào instance đang phục hồi.
- Nếu restore thất bại, giữ log và xác định nguyên nhân trước khi thử lại với phương án đã điều chỉnh.

### 9.3. Sau restore

- Xác minh DBMS khởi động ổn định và recovery đã hoàn tất.
- Kiểm tra schema, constraint, index, extension, role và quyền.
- Đối chiếu dữ liệu quan trọng với nguồn tin cậy hoặc baseline.
- Chạy truy vấn và luồng nghiệp vụ trọng yếu.
- Kiểm tra các thành phần liên quan như file/object storage, queue và dịch vụ phụ thuộc.
- Xác nhận nghiệp vụ chấp nhận mốc dữ liệu đã phục hồi.
- Chuyển traffic theo kế hoạch, giám sát tăng cường và ghi nhận mọi sai lệch.
- Tạo backup mới sau khi hệ thống ổn định theo chính sách.

```mermaid
flowchart TD
    A["Phát hiện sự cố"] --> B["Khoanh vùng và dừng ghi sai"]
    B --> C["Chọn RPO/RTO và recovery point"]
    C --> D["Kiểm tra backup, WAL, khóa và môi trường"]
    D --> E["Restore vào môi trường tách biệt"]
    E --> F["Phát lại log tới recovery target"]
    F --> G["Kiểm tra DBMS, schema và dữ liệu"]
    G --> H{"Nghiệp vụ xác nhận đúng?"}
    H -->|Chưa| I["Điều tra / chọn recovery point khác"]
    I --> C
    H -->|Rồi| J["Chuyển traffic có kiểm soát"]
    J --> K["Giám sát và ghi nhận hậu kiểm"]
```

## 10. Kiểm chứng backup và khả năng restore

Kiểm chứng cần diễn ra ở nhiều lớp. Một bản sao lưu thành công ở bước tạo file mới chỉ xác nhận một phần quy trình.

### 10.1. Kiểm tra sau khi tạo backup

- Lệnh backup trả mã thành công.
- File hoặc object tồn tại, có kích thước hợp lý.
- Manifest/checksum được tạo và kiểm tra.
- Tệp có thể đọc được bằng công cụ tương ứng.
- Bản sao đã được chuyển tới vị trí lưu trữ dự kiến.
- Archive WAL/log liên tục, không có khoảng thiếu ngoài dự kiến.
- Cảnh báo được gửi nếu backup thất bại hoặc quá hạn.

Checksum giúp phát hiện thay đổi ngoài ý muốn của nội dung file, nhưng không chứng minh DBMS có thể restore file đó thành database hoạt động.

### 10.2. Kiểm tra restore thực tế

Một bài kiểm tra restore cần ít nhất:

1. Lấy backup từ kho lưu trữ thực tế, không chỉ dùng file còn ở máy tạo backup.
2. Giải mã bằng quy trình lấy khóa đúng như khi có sự cố.
3. Restore vào môi trường sạch, tách biệt.
4. Khởi động DBMS và xác nhận recovery hoàn tất.
5. Kiểm tra schema, dữ liệu, constraint và quyền.
6. Chạy truy vấn/luồng nghiệp vụ đại diện.
7. Đo thời gian từng công đoạn và tổng thời gian.
8. Lưu kết quả, lỗi và hành động cần cải thiện.

Chỉ chạy lệnh xem danh mục archive hoặc kiểm tra checksum chưa phải là một lần restore thử nghiệm hoàn chỉnh.

### 10.3. Kiểm tra dữ liệu sau phục hồi

Không chỉ so sánh tổng số hàng. Hai database có cùng số hàng vẫn có thể chứa dữ liệu khác nhau. Chọn kiểm tra dựa trên nghiệp vụ:

- Số lượng hàng theo trạng thái và khoảng thời gian.
- Tổng tiền hoặc tổng số lượng theo các báo cáo đã xác nhận.
- Quan hệ khóa ngoại và dữ liệu mồ côi.
- Các khóa nghiệp vụ quan trọng và phạm vi ID.
- Một số bản ghi mẫu được đối chiếu từ nguồn đáng tin cậy.
- Tính nhất quán giữa database và file/object storage liên quan.

Nếu dữ liệu có thể được thay đổi hợp lệ sau backup, so sánh phải tính đến recovery point và giao dịch bị mất theo RPO.

### 10.4. Đo RTO và RPO thực tế

Trong mỗi lần diễn tập, ghi nhận thời điểm sự cố giả lập được tuyên bố, thời điểm có thể bắt đầu restore, thời gian tải/giải mã backup, thời gian restore và phát lại log, thời gian kiểm chứng và chuyển traffic, mốc dữ liệu cuối cùng được khôi phục, lượng giao dịch bị mất hoặc cần nhập lại.

Từ đó tính thời gian gián đoạn và khoảng mất dữ liệu thực tế. Nếu vượt mục tiêu, cần thay đổi kiến trúc hoặc quy trình rồi diễn tập lại.

## 11. Diễn tập khôi phục và runbook

**Runbook** là hướng dẫn thao tác có thể làm theo khi có sự cố. Runbook tốt nêu rõ người chịu trách nhiệm, điều kiện bắt đầu, lệnh hoặc thao tác, kết quả mong đợi, cách xử lý lỗi và tiêu chí kết thúc.

### 11.1. Nội dung cần có trong runbook

- Danh sách database, chủ sở hữu nghiệp vụ và mức độ quan trọng.
- RPO/RTO đã được phê duyệt.
- Nơi lưu backup, WAL/log và manifest.
- Quy trình lấy credential/khóa giải mã an toàn.
- Phiên bản DBMS, extension và cấu hình cần dựng.
- Các bước restore và recovery target.
- Cách xác minh dữ liệu và luồng nghiệp vụ.
- Người có quyền quyết định chuyển traffic.
- Liên hệ của đội ứng dụng, DBA, hạ tầng và bảo mật.
- Cách ghi nhận sự cố, thời gian và kết quả diễn tập.

Runbook cần có bản sao truy cập được khi hệ thống chính không hoạt động. Nếu hướng dẫn chỉ nằm trong database hoặc wiki ở cùng tài khoản bị mất quyền, lúc cần restore có thể không truy cập được.

### 11.2. Diễn tập theo cấp độ

- **Table-level recovery:** khôi phục chọn lọc một bảng hoặc nhóm bản ghi.
- **Database-level recovery:** dựng lại một database trong môi trường sạch.
- **Point-in-time recovery:** phục hồi tới thời điểm trước một thao tác sai.
- **Instance/cluster recovery:** khôi phục toàn bộ instance hoặc cluster.
- **Disaster recovery:** dựng lại dịch vụ ở vùng hoặc tài khoản khác khi môi trường chính không còn sử dụng được.

Mỗi cấp độ kiểm tra một tập phụ thuộc khác nhau. Restore một bảng thành công không chứng minh có thể dựng lại toàn bộ cluster; một lần PITR thành công trên máy thử không chứng minh có thể chuyển traffic và đạt RTO production.

### 11.3. Diễn tập an toàn

- Thực hiện trong môi trường tách biệt.
- Không ghi đè hoặc xóa backup production trong lúc thử.
- Không cho ứng dụng thật kết nối nhầm vào database thử nghiệm.
- Dùng dữ liệu đã được kiểm soát quyền truy cập.
- Xác nhận rõ thời điểm bắt đầu/kết thúc và người quan sát.
- Xóa môi trường thử nghiệm theo quy trình sau khi đã lưu bằng chứng.

## 12. Backup khác replication và high availability

Replication và high availability (HA) giúp duy trì dịch vụ khi một node gặp sự cố. Chúng không thay thế backup.

| Cơ chế | Mục tiêu chính | Hạn chế nếu dùng thay backup |
| --- | --- | --- |
| **Backup** | Có bản sao để phục hồi dữ liệu ở mốc đã lưu | Có thể mất thời gian restore và dữ liệu sau recovery point |
| **Replication** | Sao chép thay đổi sang node khác | Lệnh xóa/sửa sai có thể được sao chép sang node phụ |
| **HA/failover** | Chuyển dịch vụ sang node còn hoạt động | Không tự quay lại trạng thái trước khi dữ liệu hỏng |
| **Snapshot** | Ghi nhận trạng thái lưu trữ tại một thời điểm | Có thể không nhất quán hoặc không đủ log để recovery |

Ví dụ, một câu lệnh `DELETE` sai được commit ở primary rồi replicate sang standby. Failover sang standby vẫn thấy dữ liệu đã bị xóa. Backup/PITR mới có thể đưa dữ liệu về mốc trước câu lệnh đó.

Thiết kế tốt thường kết hợp backup, log archive, replication/HA và diễn tập. Mỗi cơ chế giải quyết một loại rủi ro khác nhau.

## 13. Các lỗi thường gặp trong backup và restore

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ backup vào cùng máy chủ | Mất máy chủ có thể mất cả bản sao | Có bản offsite hoặc tài khoản/vùng độc lập |
| Không lưu WAL/log | Không thể PITR tới mốc mong muốn | Thiết kế archive liên tục và giám sát khoảng thiếu |
| Chưa từng restore thử | Không biết bản sao có dùng được không | Lên lịch restore test có bằng chứng |
| Backup sau khi dữ liệu đã hỏng | Bản mới giữ nguyên dữ liệu sai | Giữ nhiều mốc backup và theo dõi thời điểm lỗi |
| Copy thư mục data khi DBMS đang chạy | Có thể tạo bản sao không nhất quán | Dùng công cụ backup native hoặc snapshot được hỗ trợ |
| Chỉ kiểm tra file tồn tại | Không phát hiện lỗi logic, thiếu dependency | Restore thật và kiểm tra nghiệp vụ |
| Backup mã hóa nhưng mất khóa | Không thể đọc bản sao | Backup quy trình quản lý/khôi phục khóa |
| Backup và production cùng quyền xóa | Tấn công có thể xóa cả hai | Tách quyền, immutable/offline, MFA |
| Không tính thời gian truyền/restore | Vượt RTO | Đo trên dung lượng thực và tự động hóa |
| Không lưu role/extension/config | Database restore nhưng ứng dụng không chạy | Lập dependency inventory và backup globals/config |
| Chuyển traffic trước khi kiểm chứng | Có thể phục vụ dữ liệu sai hoặc thiếu | Có tiêu chí xác nhận nghiệp vụ trước cutover |
| Chỉ diễn tập trên dữ liệu rất nhỏ | Không dự đoán được RTO thực tế | Dùng dữ liệu và hạ tầng gần production |

## 14. Ví dụ tình huống: xóa nhầm đơn hàng

Giả sử nhân viên vận hành chạy câu lệnh xóa đơn hàng mà thiếu điều kiện lọc. Hệ thống phát hiện sau vài phút.

Một cách xử lý có kiểm soát:

1. Dừng tác vụ hoặc quyền ghi gây ra lỗi để không tiếp tục xóa.
2. Ghi lại thời điểm và transaction liên quan từ log.
3. Chọn recovery point ngay trước thao tác sai.
4. Restore base backup và phát lại WAL tới mốc đó trong instance riêng.
5. Kiểm tra các đơn hàng bị ảnh hưởng và quan hệ với order_items, payments, shipment.
6. Trích xuất đúng các hàng cần phục hồi, đồng thời xác định khóa và quan hệ phụ thuộc.
7. Nhập dữ liệu đã xác minh vào production bằng transaction và quy trình được review.
8. Đối chiếu tổng tiền, trạng thái và các hệ thống liên quan.
9. Xác nhận với chủ nghiệp vụ rồi mở lại luồng ghi.
10. Phân tích nguyên nhân và bổ sung biện pháp phòng ngừa.

Nếu thay toàn bộ production bằng bản cũ, các đơn hàng hợp lệ được tạo sau recovery point có thể bị mất. Vì vậy, phục hồi chọn lọc từ một instance PITR riêng đôi khi an toàn hơn thay thế toàn bộ database.

## 15. Checklist thiết kế và vận hành backup

Trước khi xem một hệ thống đã có phương án khôi phục, hãy kiểm tra:

- [ ] Chủ hệ thống và nghiệp vụ đã xác định RPO/RTO.
- [ ] Phạm vi backup gồm database, globals/roles, cấu hình và dữ liệu phụ thuộc.
- [ ] Kiểu backup phù hợp kích thước dữ liệu và mục tiêu restore.
- [ ] Backup online tuân thủ cơ chế nhất quán của DBMS.
- [ ] WAL/transaction log được lưu liên tục nếu cần PITR.
- [ ] Có kiểm tra mã thoát, kích thước, manifest/checksum và archive lag.
- [ ] Có bản offsite hoặc vùng/tài khoản tách biệt.
- [ ] Có bản immutable/offline phù hợp mô hình đe dọa.
- [ ] Backup được mã hóa và khóa có quy trình phục hồi riêng.
- [ ] Quyền backup/restore/xóa được tách biệt và audit.
- [ ] Retention đáp ứng nhu cầu khôi phục và quy định lưu trữ.
- [ ] Restore test định kỳ chạy trên môi trường sạch.
- [ ] Kiểm tra schema, constraint, dữ liệu và luồng nghiệp vụ sau restore.
- [ ] Đo thời gian phục hồi và mốc dữ liệu đạt được.
- [ ] Runbook truy cập được khi production gặp sự cố.
- [ ] Có diễn tập table/database/PITR/DR theo mức độ quan trọng.
- [ ] Có người chịu trách nhiệm quyết định và xác nhận cutover.
- [ ] Backup mới được tạo và kiểm tra sau khi hệ thống phục hồi ổn định.

## 16. Bài tập thực hành kèm đáp án

### Bài 1 — Phân biệt backup và restore

Backup hoàn tất có nghĩa database đã được khôi phục thành công không?

**Đáp án:** Không. Backup chỉ tạo bản sao. Cần restore vào môi trường phù hợp, khởi động DBMS và kiểm tra dữ liệu để chứng minh khả năng khôi phục.

### Bài 2 — RPO và RTO

Một dịch vụ có RPO 30 phút và RTO 3 giờ. Hai mục tiêu này diễn đạt điều gì?

**Đáp án:** Mức mất dữ liệu chấp nhận được không vượt quá 30 phút theo cách đo đã thống nhất; dịch vụ cần hoạt động lại trong tối đa 3 giờ sau khi sự cố được xác định theo quy trình.

### Bài 3 — Chọn loại backup

Một database lớn cần phục hồi toàn bộ nhanh và cần quay lại mốc trước thao tác xóa nhầm. Nên xem xét kết hợp gì?

**Đáp án:** Physical base backup kết hợp WAL/log archive liên tục để hỗ trợ PITR, cùng restore test định kỳ.

### Bài 4 — Logical backup có bao gồm mọi role không?

Một pg_dump của database có chắc chứa toàn bộ role cấp cluster PostgreSQL không?

**Đáp án:** Không. Cần backup globals/roles riêng bằng công cụ và tùy chọn phù hợp, đồng thời kiểm tra quyền và dependency.

### Bài 5 — Vì sao không copy thư mục dữ liệu tùy tiện?

DBMS đang chạy và ghi dữ liệu. Có thể copy thư mục data đang hoạt động rồi coi đó là backup vật lý hợp lệ không?

**Đáp án:** Không. File có thể thay đổi trong lúc copy và tạo trạng thái không nhất quán. Dùng công cụ backup native hoặc snapshot được DBMS hỗ trợ, cùng log cần thiết.

### Bài 6 — WAL bị thiếu

Có base backup nhưng thiếu một đoạn WAL giữa thời điểm backup và recovery target. Có thể chắc chắn PITR tới target không?

**Đáp án:** Không. Cần chuỗi log liên tục cần thiết; khoảng thiếu có thể ngăn recovery tới target.

### Bài 7 — Snapshot và backup

Một snapshot volume được tạo nhanh. Điều gì cần xác minh trước khi coi nó là backup database hợp lệ?

**Đáp án:** Xác định snapshot crash-consistent hay application-consistent, các volume liên quan có cùng mốc hay không, DBMS cần WAL nào và quy trình restore đã được kiểm thử chưa.

### Bài 8 — Replication có thay backup không?

Một standby nhận đầy đủ mọi thay đổi từ primary. Nếu người dùng xóa nhầm bảng rồi commit, standby có thể cũng mất bảng không?

**Đáp án:** Có. Thay đổi sai có thể được replicate. Cần backup và PITR để quay lại mốc trước thao tác sai.

### Bài 9 — Kiểm tra checksum có đủ không?

Checksum của file backup khớp. Có thể kết luận ứng dụng sẽ chạy được sau restore không?

**Đáp án:** Không. Checksum xác nhận nội dung file không thay đổi so với checksum, nhưng không chứng minh DBMS restore được, dependency đầy đủ hay dữ liệu nghiệp vụ đúng. Cần restore thật và smoke test.

### Bài 10 — Backup mã hóa

Backup được mã hóa nhưng khóa giải mã chỉ lưu trên máy chủ production. Khi máy chủ mất hoàn toàn, vấn đề là gì?

**Đáp án:** Có thể mất luôn khóa và không đọc được backup. Khóa phải được quản lý riêng, bảo vệ và có quy trình truy cập khi thảm họa.

### Bài 11 — Restore database cũ lên production

Một bản PITR được phục hồi tới trước sự cố. Có nên ngay lập tức thay production bằng bản đó không?

**Đáp án:** Chưa. Cần kiểm tra các giao dịch hợp lệ phát sinh sau recovery point, đánh giá khả năng trích xuất phần dữ liệu bị mất và chỉ cutover sau khi có xác nhận.

### Bài 12 — Đo RTO

Một lần diễn tập restore mất 90 phút, nhưng chưa tính 45 phút tải backup và 30 phút kiểm tra ứng dụng. Tổng thời gian thực tế là bao nhiêu?

**Đáp án:** 90 + 45 + 30 = 165 phút, tức 2 giờ 45 phút. Phải tính toàn bộ công đoạn trong RTO đã định nghĩa.

### Bài 13 — Incremental backup

Một chuỗi incremental phụ thuộc vào bản full và các bản tăng dần trước đó. Nếu một mắt xích bị mất, rủi ro là gì?

**Đáp án:** Chuỗi có thể không đủ dữ liệu để dựng lại trạng thái cần thiết. Phải kiểm tra tính đầy đủ của chuỗi và thử restore theo đúng trình tự.

### Bài 14 — Phục hồi dữ liệu liên quan

Một hàng order bị xóa nhưng order_items và payments vẫn còn. Khi khôi phục, cần kiểm tra gì?

**Đáp án:** Xác định các khóa ngoại, quy tắc nghiệp vụ, trạng thái thanh toán/giao hàng và dữ liệu liên quan. Phục hồi cần bảo đảm quan hệ và trạng thái nghiệp vụ nhất quán, không chỉ thêm lại một hàng.

### Bài 15 — Diễn tập có ý nghĩa

Một nhóm chỉ chạy backup command thành công mỗi ngày nhưng chưa bao giờ restore. Có thể nói khả năng phục hồi đã được kiểm chứng không?

**Đáp án:** Không. Cần restore vào môi trường sạch, kiểm tra dữ liệu/ứng dụng, đo RPO/RTO và lưu bằng chứng diễn tập.

## 17. Tổng kết

Khôi phục dữ liệu là năng lực vận hành phải được thiết kế và kiểm chứng trước khi sự cố xảy ra.

1. **Backup, restore và recovery là các bước khác nhau.** File backup tồn tại chưa chứng minh database có thể hoạt động trở lại.
2. **RPO và RTO xác định mức mất dữ liệu và thời gian gián đoạn chấp nhận được.** Lịch backup, log archive và quy trình restore phải đáp ứng hai mục tiêu này.
3. **Logical, physical, full, incremental, differential và snapshot có đặc điểm khác nhau.** Chọn theo phạm vi dữ liệu, kích thước, thời gian restore và khả năng của DBMS.
4. **Transaction log như WAL hỗ trợ PITR.** Cần bản backup nền và chuỗi log liên tục tới recovery target.
5. **Backup cần được bảo vệ và lưu ở miền lỗi độc lập.** Mã hóa, quản lý khóa, retention, offsite, immutable/offline và least privilege giúp giảm nguy cơ mất bản sao.
6. **Restore test là bằng chứng quan trọng nhất về khả năng khôi phục.** Cần kiểm tra DBMS, schema, dữ liệu, dependency, ứng dụng và đo RPO/RTO.
7. **Replication/HA không thay thế backup.** Chúng hỗ trợ tính sẵn sàng nhưng có thể sao chép cả thao tác sai.

Một hệ thống chỉ thực sự có phương án khôi phục khi đội vận hành có thể lấy được bản sao, giải mã, dựng lại database, xác minh dữ liệu và đưa ứng dụng trở lại trong mục tiêu đã cam kết. Vì vậy, hãy xem restore test và diễn tập là một phần thường xuyên của vận hành cơ sở dữ liệu, không phải việc chỉ làm sau khi đã xảy ra sự cố.
