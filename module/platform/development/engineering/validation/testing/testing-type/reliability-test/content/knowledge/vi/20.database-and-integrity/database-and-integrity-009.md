# Kiểm tra thiếu dung lượng hoặc lỗi lưu trữ trong lúc ghi

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), thao tác ghi chỉ đáng tin cậy khi hệ thống xử lý đúng cả lúc tài nguyên lưu trữ bình thường lẫn khi dung lượng cạn, I/O bị lỗi hoặc thiết bị lưu trữ mất khả năng ghi. Những sự cố này có thể xảy ra giữa một giao dịch, khi database đang ghi data page, transaction log, WAL, index hoặc metadata. Nếu ứng dụng xác nhận thành công quá sớm, bỏ qua lỗi ghi hoặc tiếp tục sử dụng trạng thái không rõ, dữ liệu có thể mất, bị ghi một phần, lệch giữa các bảng hoặc không thể khôi phục sau khi khởi động lại.

Bài học này hướng dẫn cách thiết kế và thực hiện kiểm thử thiếu dung lượng và lỗi lưu trữ trong lúc ghi. Trọng tâm là xác định các lớp lưu trữ có thể cạn hoặc lỗi, hiểu ảnh hưởng đến transaction và durability, tạo fault có kiểm soát, xác minh hành vi commit/rollback, kiểm tra khả năng phục hồi và thu thập bằng chứng về tính toàn vẹn dữ liệu theo yêu cầu RPO/RTO.

Sau bài học, bạn có thể:

- Phân biệt hết dung lượng filesystem, hết inode, hết quota và lỗi thiết bị hoặc volume.
- Nhận diện lỗi ghi ở data file, transaction log/WAL, index, temporary file và metadata.
- Giải thích ảnh hưởng của ENOSPC, I/O error, read-only remount, fsync failure và storage timeout.
- Thiết kế kịch bản fault injection an toàn để tạo thiếu dung lượng hoặc lỗi ghi giữa giao dịch.
- Xác minh ứng dụng không báo thành công khi dữ liệu chưa được ghi bền vững.
- Kiểm tra transaction atomicity, rollback, WAL recovery, idempotency và tính nhất quán sau khởi động lại.
- Đánh giá hành vi khi storage chỉ lỗi một phần hoặc latency tăng cao.
- Thu thập bằng chứng về dữ liệu mất, dữ liệu trùng, record mồ côi, lỗi kiểm tra toàn vẹn và thời gian phục hồi.

## 1. Vì sao cần kiểm thử lỗi lưu trữ trong lúc ghi?

Database và ứng dụng thường dựa vào storage để lưu nhiều loại dữ liệu khác nhau: data page, index, transaction log, WAL, temporary file, journal, checkpoint, metadata và file cấu hình. Một thao tác nghiệp vụ có thể cần ghi nhiều thành phần trước khi được xác nhận hoàn tất.

Ví dụ, khi tạo đơn hàng, hệ thống có thể:

1. Ghi bản ghi đơn hàng.
2. Ghi các dòng chi tiết đơn hàng.
3. Cập nhật số lượng tồn kho.
4. Ghi transaction log hoặc WAL.
5. Cập nhật index.
6. Commit giao dịch.
7. Phát sự kiện qua outbox hoặc message broker.

Nếu storage hết dung lượng sau bước ghi một số data page nhưng trước khi giao dịch hoàn tất, database phải bảo đảm giao dịch được rollback hoặc phục hồi theo cơ chế của engine. Nếu transaction log không thể ghi, database có thể từ chối commit dù data file còn chỗ. Nếu ứng dụng ghi tệp trước rồi mới ghi metadata, lỗi ở bước sau có thể để lại tệp mồ côi. Nếu metadata đã commit nhưng tệp chưa được flush bền vững, bản ghi có thể trỏ đến nội dung không tồn tại sau sự cố.

Các lỗi lưu trữ cũng có thể tạo ra biểu hiện khó nhận biết:

- API trả lỗi nhưng giao dịch đã commit, khiến client thử lại và tạo dữ liệu trùng.
- API trả thành công nhưng dữ liệu chỉ nằm trong cache hoặc page cache, chưa bền vững theo cấu hình durability.
- Database tự chuyển sang read-only hoặc dừng nhận ghi.
- Transaction bị treo do I/O chậm, khiến connection và lock tích tụ.
- Một node ghi được dữ liệu nhưng replica hoặc node dự phòng không nhận đủ log.
- Backup hoặc checkpoint không hoàn tất, làm giảm khả năng phục hồi.

Kiểm thử cần xác minh cả ba lớp: phản hồi của ứng dụng, trạng thái giao dịch trong database và dữ liệu thực tế sau khi hệ thống phục hồi.

## 2. Phân loại giới hạn và lỗi lưu trữ

“Disk full” là cách gọi chung cho nhiều điều kiện khác nhau. Mỗi điều kiện có nguyên nhân và biểu hiện riêng, vì vậy cần tạo kịch bản cụ thể thay vì chỉ giảm dung lượng trống một cách ngẫu nhiên.

### 2.1 Hết dung lượng block

Filesystem không còn block trống để cấp phát cho file. Một thao tác ghi có thể nhận lỗi ENOSPC (No space left on device). Tình trạng này có thể ảnh hưởng data file, WAL, log, temporary file hoặc file upload.

Cần kiểm tra:

- dung lượng đã dùng và còn trống;
- tốc độ tăng dung lượng theo thời gian;
- kích thước file tạm và log;
- vùng lưu trữ của database và vùng lưu transaction log;
- reserved blocks hoặc dung lượng chỉ dành cho tài khoản quản trị;
- dung lượng thực tế của volume so với quota ở tầng container hoặc cloud.

Filesystem còn một ít dung lượng không có nghĩa database chắc chắn ghi được. Một volume có thể có quota thấp hơn filesystem, hoặc database cần cấp phát một file mới lớn hơn phần dung lượng còn lại.

### 2.2 Hết inode

Filesystem có thể còn block nhưng không còn inode để tạo file hoặc thư mục mới. Khi đó, thao tác tạo file log, temporary file, segment hoặc file dữ liệu mới có thể thất bại.

Đây là lý do phải theo dõi cả dung lượng byte và inode. Một hệ thống tạo nhiều file nhỏ hoặc segment thường xuyên có thể hết inode trước khi hết block. Chỉ xem kết quả df hoặc df -h là chưa đủ; cần kiểm tra inode usage và thử tạo file trong môi trường được phép.

### 2.3 Hết quota hoặc giới hạn của container

Quota có thể được áp dụng theo user, project, thư mục, container hoặc volume. Lệnh ghi có thể thất bại dù df vẫn cho thấy filesystem còn chỗ.

Trong môi trường container, cần phân biệt:

- quota của filesystem;
- giới hạn ephemeral storage của container hoặc pod;
- giới hạn dung lượng persistent volume;
- giới hạn của storage class hoặc dịch vụ lưu trữ;
- quota của tài khoản hoặc project ở cloud;
- giới hạn dung lượng log và temporary storage.

Test phải xác định đúng lớp quota đang được áp dụng. Chỉ nhìn dung lượng của host có thể bỏ sót giới hạn của workload.

### 2.4 Lỗi thiết bị hoặc volume

Storage có thể trả I/O error, timeout, reset hoặc mất kết nối. Những lỗi này khác với hết dung lượng: hệ thống có thể còn chỗ nhưng không thể ghi hoặc đọc ổn định.

Ví dụ:

- thiết bị trả lỗi khi ghi block;
- volume bị detach hoặc mất kết nối;
- đường mạng đến storage backend bị gián đoạn;
- controller hoặc filesystem báo lỗi metadata;
- thiết bị chuyển sang read-only;
- thao tác flush hoặc sync thất bại;
- latency tăng mạnh do storage backend quá tải.

Lỗi I/O có thể ảnh hưởng đồng thời nhiều file và nhiều dịch vụ dùng chung volume. Phải giới hạn phạm vi thử nghiệm để không gây tác động ngoài dự kiến.

### 2.5 Storage latency và queue saturation

Storage không nhất thiết phải trả lỗi ngay. Latency ghi có thể tăng dần, queue I/O đầy hoặc flush mất nhiều thời gian. Database vẫn nhận request nhưng commit chậm, lock bị giữ lâu và connection pool cạn.

Cần theo dõi latency ở các percentile, queue depth, IOPS, throughput, await time và số thao tác đang chờ. Nếu chỉ theo dõi phần trăm dung lượng sử dụng, có thể bỏ qua sự cố hiệu năng lưu trữ.

### 2.6 Bảng phân loại

| Điều kiện | Dấu hiệu điển hình | Phép kiểm tra cần có |
|---|---|---|
| Hết block | ENOSPC, file không tăng được | Dung lượng filesystem, file growth, lỗi ghi |
| Hết inode | Không tạo được file mới dù còn byte | Inode usage, tạo file/segment |
| Hết quota | Ghi bị từ chối dù filesystem còn chỗ | Quota theo user/project/container |
| I/O error | EIO, lỗi đọc/ghi, thiết bị reset | Kernel/storage log, lỗi thao tác, checksum |
| Read-only remount | File system không cho ghi | Mount state, database write failure |
| Storage timeout | Ghi/flush chờ quá lâu | I/O latency, queue depth, timeout |
| Volume unavailable | Mất thiết bị hoặc mount | Volume health, mount, recovery behavior |
| Log/WAL full | Không ghi tiếp transaction log | Log usage, checkpoint, commit failure |

## 3. Các lớp ghi của database

Để kiểm thử đúng, cần hiểu thao tác ghi đi qua những thành phần nào. Tên gọi và chi tiết triển khai tùy database engine, nhưng các khái niệm phổ biến tương tự nhau.

### 3.1 Data file và page

Database thường quản lý dữ liệu theo page hoặc block. Khi một transaction thay đổi bản ghi, database có thể cập nhật page trong bộ nhớ trước rồi ghi xuống data file theo lịch flush hoặc checkpoint.

Nếu data file không thể mở rộng hoặc ghi page, database có thể báo lỗi transaction, đánh dấu lỗi I/O hoặc chuyển sang trạng thái cần phục hồi. Không nên giả định mọi engine đều xử lý lỗi giống nhau.

### 3.2 Transaction log và WAL

Write-ahead logging yêu cầu thông tin log cần thiết được ghi theo thứ tự trước khi data page tương ứng được coi là bền vững. Khi khởi động sau sự cố, database có thể dùng log để redo hoặc undo thay đổi theo quy tắc của engine.

Nếu WAL hoặc transaction log hết dung lượng, database có thể không tiếp tục commit giao dịch mới dù data file vẫn còn chỗ. Một số engine có thể giữ log segment vì replication slot, archive hoặc checkpoint chưa tiến triển. Do đó, cần kiểm tra riêng dung lượng và khả năng ghi của vùng log.

### 3.3 Journal và temporary file

Một số engine hoặc chế độ lưu trữ tạo journal, temporary file hoặc file trung gian trong quá trình ghi, sort, index rebuild và transaction. Nếu vùng temporary storage cạn, truy vấn đọc có sort lớn hoặc thao tác DDL có thể thất bại dù data directory còn dung lượng.

Kịch bản cần xác định thao tác đang dùng vùng nào: data directory, log directory, temporary directory hay filesystem chung. Lỗi ở vùng tạm có thể gây lỗi request mà không làm database mất dữ liệu, nhưng cũng có thể làm một quy trình nhiều bước chỉ hoàn tất một phần.

### 3.4 Index và metadata

Index có thể được cập nhật trong transaction hoặc được xây dựng lại sau. Nếu ghi index thất bại, engine cần bảo đảm trạng thái database vẫn nhất quán hoặc transaction không được commit theo cách làm index sai lệch.

Kiểm thử cần bao gồm:

- insert/update/delete có index;
- unique constraint;
- tạo hoặc rebuild index;
- cập nhật metadata và catalog;
- thao tác DDL cần file tạm hoặc dung lượng lớn.

Không chỉ kiểm tra bảng dữ liệu. Truy vấn có thể đọc được bản ghi nhưng index hoặc constraint đã gặp vấn đề.

## 4. Transaction atomicity và durability khi storage lỗi

Hai thuộc tính cần quan tâm là atomicity và durability.

- **Atomicity:** một transaction được áp dụng đầy đủ hoặc không được áp dụng như một transaction đã commit.
- **Durability:** khi database xác nhận commit theo mức bảo đảm đã cấu hình, thay đổi phải tồn tại sau sự cố trong phạm vi bảo đảm đó.

Storage fault có thể xuất hiện ở nhiều thời điểm trong vòng đời transaction. Cần kiểm tra kết quả từng thời điểm, không chỉ kiểm tra lỗi trả về.

### 4.1 Các điểm gián đoạn trong một transaction

| Thời điểm fault | Kết quả mong đợi cần kiểm tra |
|---|---|
| Trước khi ghi log | Transaction chưa được commit; không để lại trạng thái nghiệp vụ dở dang |
| Trong lúc ghi log/WAL | Commit không được xác nhận nếu log cần thiết chưa được ghi theo chính sách |
| Sau log nhưng trước data page flush | Recovery dùng log để khôi phục đúng trạng thái |
| Trong lúc ghi data page | Engine phục hồi hoặc rollback, không để dữ liệu hỏng được xem là hợp lệ |
| Trong lúc cập nhật index | Bảng, index và constraint nhất quán sau recovery |
| Trong lúc commit response được gửi | Nếu commit đã xảy ra nhưng response mất, client không tạo tác động trùng |
| Sau commit được xác nhận | Dữ liệu phải tồn tại sau restart theo durability configuration |

### 4.2 Commit response và kết quả không xác định

Nếu database commit thành công nhưng kết nối từ database đến ứng dụng bị mất trước khi response đến, ứng dụng có thể không biết giao dịch đã commit hay chưa. Đây là tình huống tương tự timeout của dependency.

Không nên tự động retry như một transaction mới. Cần có transaction ID, idempotency key hoặc business key để tra cứu kết quả đã commit.

Ví dụ:

1. Client gửi yêu cầu tạo đơn với idempotency key K.
2. Ứng dụng ghi đơn và commit.
3. Kết nối bị reset trước khi response về client.
4. Client gửi lại cùng key K.
5. Server tra cứu kết quả của K và trả cùng order ID, không tạo đơn thứ hai.

Test phải mô phỏng mất response sau commit, rồi xác minh số lượng bản ghi và side effect.

### 4.3 Durability phụ thuộc cấu hình

Một số database cho phép cấu hình mức đồng bộ log hoặc commit. Nếu hệ thống dùng chế độ bất đồng bộ, response commit có thể được trả trước khi dữ liệu được flush đến thiết bị bền vững. Mức bảo đảm thực tế cần được ghi rõ trong yêu cầu và kiểm thử.

Không suy luận durability chỉ từ việc câu lệnh SQL trả thành công. Xác minh cấu hình engine, chính sách flush, replication acknowledgment và yêu cầu lưu trữ của môi trường.

## 5. Thiết kế môi trường kiểm thử an toàn

Lỗi storage có thể làm hỏng dữ liệu hoặc khiến database không khởi động được. Vì vậy, kịch bản cần chạy trên môi trường thử nghiệm cô lập, có thể tái tạo và có đường phục hồi.

Trước khi thử, chuẩn bị:

- database instance và dataset thử nghiệm riêng;
- volume hoặc filesystem chỉ dành cho bài test;
- snapshot/backup có thể khôi phục đã được kiểm tra;
- dữ liệu có ID và checksum để đối soát;
- tải nền có giới hạn;
- metric và log ở ngoài volume đang bị thử;
- cơ chế dừng fault và cleanup;
- người phụ trách môi trường và điều kiện dừng;
- giới hạn dung lượng và thời lượng fault;
- kế hoạch restart hoặc restore sau thử nghiệm.

Không dùng volume chứa dữ liệu production hoặc dữ liệu duy nhất chưa có backup được xác minh. Không cố tình làm đầy filesystem dùng chung của máy hoặc cluster. Tạo giới hạn dung lượng riêng hoặc volume thử nghiệm để kiểm soát phạm vi.

### 5.1 Tạo baseline trước fault

Ghi lại trạng thái ban đầu:

- filesystem usage và inode usage;
- quota và dung lượng volume;
- data/log/temp directory mapping;
- database health và replication state;
- transaction rate và commit latency;
- WAL/log generation rate;
- checkpoint hoặc flush activity;
- số bản ghi, checksum và bất biến nghiệp vụ;
- connection pool, thread và queue;
- backup gần nhất và khả năng restore.

Baseline giúp phân biệt lỗi do fault với lỗi đã tồn tại trước test.

### 5.2 Xác định điều kiện dừng

Dừng thử nghiệm khi:

- database không thể phục hồi theo runbook;
- lỗi vượt khỏi volume hoặc instance được chỉ định;
- dữ liệu ngoài phạm vi test có nguy cơ bị ảnh hưởng;
- công cụ tiêm lỗi mất khả năng xác minh trạng thái;
- log hoặc kênh quan sát độc lập bị mất;
- thời lượng hoặc ngưỡng tài nguyên đã chạm giới hạn;
- lỗi có thể gây mất dữ liệu không thể tái tạo.

Ghi lại trạng thái cuối của fault và xác nhận cleanup. Nếu không biết chắc thiết bị hoặc filesystem đã trở lại bình thường, không tiếp tục test trên cùng môi trường.

## 6. Kịch bản kiểm thử hết dung lượng khi ghi

Hết dung lượng block là kịch bản cơ bản nhưng cần kiểm tra đúng vị trí storage. Có thể giới hạn một volume thử nghiệm hoặc dùng quota dành riêng cho tiến trình database để tạo điều kiện cạn dung lượng có kiểm soát.

### 6.1 Ghi vào data file

Giả thuyết: khi data volume không thể mở rộng hoặc ghi page, database không xác nhận transaction chưa được lưu đúng và vẫn giữ được tính toàn vẹn sau phục hồi.

Các bước:

1. Chuẩn bị dataset và transaction có thể nhận diện.
2. Ghi baseline về dung lượng, transaction và checksum.
3. Tạo tải ghi tăng dần trong môi trường thử.
4. Giảm dung lượng khả dụng của volume thử đến ngưỡng đã định bằng cơ chế giới hạn an toàn.
5. Thực hiện insert/update có kích thước và số lượng đã kiểm soát.
6. Ghi nhận lỗi từ ứng dụng, database và hệ điều hành.
7. Kiểm tra transaction bị lỗi có rollback đầy đủ không.
8. Khôi phục dung lượng theo runbook.
9. Restart hoặc chạy recovery theo hướng dẫn của database engine nếu cần.
10. Đối soát bản ghi, index, constraint và checksum sau phục hồi.

Tiêu chí đạt không phải database tiếp tục ghi bằng mọi giá. Nếu storage không đủ chỗ, từ chối transaction rõ ràng và bảo toàn dữ liệu có thể là hành vi đúng.

### 6.2 Ghi vào WAL hoặc transaction log

Giả thuyết: nếu vùng transaction log không thể ghi, database không xác nhận commit cần log chưa được ghi bền vững; hệ thống phát hiện nguyên nhân và phục hồi log an toàn.

Các bước:

1. Xác định vị trí log/WAL và các giới hạn dung lượng.
2. Ghi baseline về log usage, tốc độ sinh log, checkpoint và replication/archive state.
3. Tạo tải transaction ghi đều.
4. Làm vùng log thử đạt giới hạn hoặc dùng quota có kiểm soát.
5. Tiếp tục tạo transaction và ghi nhận thời điểm commit bị từ chối hoặc chậm.
6. Quan sát database có giữ transaction mở, dừng nhận ghi hoặc báo lỗi phù hợp không.
7. Khôi phục dung lượng và xử lý nguyên nhân giữ log theo runbook.
8. Xác minh checkpoint/archive/replication tiếp tục.
9. Kiểm tra transaction đã xác nhận trước fault vẫn tồn tại sau restart.
10. Đối soát transaction chưa rõ bằng business ID.

Đặc biệt chú ý log bị giữ lại do replica hoặc archive chưa tiến triển. Chỉ tăng dung lượng có thể trì hoãn vấn đề; cần hiểu nguyên nhân log không được giải phóng.

### 6.3 Ghi vào temporary storage

Giả thuyết: khi temporary storage cạn trong truy vấn hoặc thao tác cần file tạm, database trả lỗi có kiểm soát và không làm sai dữ liệu đã commit.

Có thể thử:

- truy vấn sort hoặc hash join lớn;
- tạo index cần không gian tạm;
- export hoặc import dữ liệu;
- batch operation tạo file trung gian.

Kiểm tra query thất bại có để lại lock hoặc transaction mở không, tác vụ khác có bị ảnh hưởng không và dữ liệu đã commit trước đó có còn nguyên vẹn không.

## 7. Kịch bản hết inode và quota

### 7.1 Hết inode

Giả thuyết: khi không thể tạo file mới do inode cạn, ứng dụng phát hiện lỗi và không báo thành công cho thao tác cần tạo file hoặc segment.

Kịch bản cần bao gồm:

- tạo nhiều file nhỏ trong volume thử;
- thử tạo log segment hoặc temporary file;
- kiểm tra database và agent có ghi được file hiện hữu nhưng không tạo file mới không;
- xác minh lỗi được phân loại đúng;
- phục hồi inode bằng cleanup theo quy trình;
- kiểm tra service tiếp tục tạo file và ghi giao dịch.

### 7.2 Quota theo user hoặc project

Một tiến trình có thể chạm quota dù filesystem còn dung lượng. Hãy xác định quota được áp dụng ở user, group, project, container hay volume.

Kịch bản:

1. Tạo user hoặc workload test có quota riêng.
2. Xác minh quota và dung lượng hiện tại.
3. Ghi dữ liệu đến gần giới hạn.
4. Thực hiện thao tác ghi vượt quota.
5. Xác minh lỗi và trạng thái transaction.
6. Kiểm tra workload khác trên cùng filesystem không bị ảnh hưởng ngoài dự kiến.
7. Nới quota hoặc giải phóng dung lượng theo kế hoạch.
8. Xác minh ghi tiếp được và dữ liệu trước đó còn nguyên.

## 8. Kịch bản I/O error, read-only và volume interruption

Các lỗi thiết bị hoặc filesystem có thể nghiêm trọng hơn hết dung lượng vì chúng ảnh hưởng khả năng đọc/ghi và tính toàn vẹn ở cấp thấp hơn.

### 8.1 I/O error có kiểm soát

Giả thuyết: khi một thao tác ghi nhận I/O error, database không xác nhận dữ liệu chưa được ghi đúng; lỗi được ghi nhận và recovery theo cơ chế của engine.

Dùng storage simulator, test device hoặc fault injection ở lớp block/network phù hợp trong môi trường riêng. Tránh tạo lỗi trực tiếp trên thiết bị dùng chung.

Kiểm tra:

- database có phát hiện lỗi ghi không;
- transaction liên quan có rollback hoặc chuyển trạng thái lỗi không;
- các transaction không liên quan có tiếp tục được không;
- engine có chuyển sang trạng thái cần restart/recovery không;
- kernel hoặc storage log có ghi lỗi tương ứng không;
- dữ liệu sau phục hồi có checksum và constraint hợp lệ không.

### 8.2 Filesystem chuyển read-only

Filesystem có thể được remount read-only sau lỗi metadata hoặc lỗi thiết bị. Khi đó, thao tác đọc có thể vẫn hoạt động nhưng mọi thao tác ghi mới thất bại.

Kiểm tra:

- health check có phân biệt read-only với healthy không;
- ứng dụng có dừng nhận ghi hoặc trả lỗi rõ không;
- readiness/liveness có phản ánh đúng trạng thái không;
- hệ thống có tránh retry liên tục vào filesystem read-only không;
- quy trình phục hồi có xác minh mount state và database recovery trước khi mở lại traffic không.

### 8.3 Volume detach hoặc mất kết nối

Với persistent volume hoặc network storage, volume có thể bị detach, mất route hoặc timeout. Kiểm tra ứng dụng và database không tiếp tục ghi vào một mountpoint không còn đại diện cho volume dự kiến.

Một rủi ro là thư mục mount biến mất và ứng dụng vô tình ghi vào filesystem gốc bên dưới mountpoint. Thiết kế vận hành cần kiểm tra mount identity và readiness trước khi nhận ghi. Test cần xác minh service phát hiện volume không đúng hoặc không sẵn sàng.

## 9. Storage latency và backpressure

Storage chậm có thể gây lỗi lan truyền ngay cả khi không có thao tác ghi nào trả lỗi. Commit latency tăng khiến transaction mở lâu hơn, lock giữ lâu hơn và connection pool bị chiếm.

Theo dõi:

- write latency và fsync latency;
- IOPS, throughput và queue depth;
- I/O await time;
- WAL flush hoặc log sync latency;
- checkpoint duration;
- số transaction đang mở;
- lock wait và deadlock;
- connection pool utilization;
- request queue và p95/p99 của API.

Kịch bản kiểm thử:

1. Đo baseline ở tải đại diện.
2. Tăng latency ghi theo nhiều mức.
3. Duy trì tải đọc và ghi song song.
4. Xác minh commit latency và request latency tăng theo giới hạn dự kiến.
5. Kiểm tra pool/queue không tăng vô hạn.
6. Xác minh timeout không tạo giao dịch trùng.
7. Giảm latency và theo dõi backlog, checkpoint, replication lag.
8. Đối soát dữ liệu sau khi hệ thống ổn định.

Nếu database vẫn trả thành công nhưng commit latency vượt SLO, đó vẫn là một lần kiểm thử không đạt theo tiêu chí hiệu năng/độ tin cậy.

## 10. Tính toàn vẹn dữ liệu sau lỗi ghi

Sau mỗi fault, không nên chỉ kiểm tra tiến trình database đã chạy lại. Cần xác minh dữ liệu và quan hệ nghiệp vụ.

### 10.1 Kiểm tra transaction atomicity

Tạo các transaction có nhiều thao tác liên quan. Sau fault, mỗi transaction cần ở trạng thái được xác định:

- toàn bộ thay đổi đã commit;
- toàn bộ thay đổi chưa commit và được rollback;
- kết quả commit chưa rõ và cần đối soát bằng transaction/business ID.

Không chấp nhận trạng thái chỉ ghi một phần nhưng ứng dụng coi là transaction hoàn tất.

### 10.2 Kiểm tra constraint và index

Sau recovery, chạy kiểm tra phù hợp với database engine:

- primary key và unique constraint;
- foreign key;
- check constraint;
- index consistency hoặc kiểm tra/rebuild index theo hướng dẫn engine;
- số lượng và phân bố bản ghi;
- truy vấn đối chiếu giữa bảng nguồn và bảng phụ.

Không tự ý chạy lệnh sửa chữa phá hủy trên dữ liệu thử trước khi lưu bằng chứng. Dùng bản sao có thể khôi phục và quy trình kiểm tra được hỗ trợ bởi engine.

### 10.3 Kiểm tra checksum và bất biến nghiệp vụ

Có thể tạo tập dữ liệu thử với ID, version và checksum để so sánh trước và sau fault. Với dữ liệu nghiệp vụ, kiểm tra thêm bất biến:

- tổng số tiền của các giao dịch đã xác nhận;
- mỗi business transaction ID chỉ tạo một kết quả;
- số lượng tồn kho không âm nếu quy tắc không cho phép;
- tổng số dòng chi tiết khớp với đơn;
- mọi tham chiếu đến object hoặc event đều hợp lệ;
- các bản ghi commit trước fault còn tồn tại;
- transaction chưa commit không để lại side effect ngoài database.

Checksum phát hiện thay đổi nội dung nhưng không chứng minh logic nghiệp vụ đúng. Cần kết hợp cả kiểm tra cấu trúc và kiểm tra nghiệp vụ.

### 10.4 Kiểm tra replica và log shipping

Nếu database có replica, kiểm tra:

- log đã được gửi và nhận đến vị trí nào;
- replica replay đến đâu;
- replication lag trước, trong và sau fault;
- commit acknowledgment có yêu cầu replica xác nhận không;
- failover có chọn node chứa đủ log đã xác nhận không;
- dữ liệu sau failover có thiếu transaction đã được xác nhận hay không.

RPO thực tế phụ thuộc chính sách commit và replication. Không được kết luận RPO bằng không chỉ vì có replica; cần kiểm tra mức xác nhận log và hành vi failover cụ thể.

## 11. Khôi phục sau khi storage fault

Quy trình phục hồi phải bắt đầu từ trạng thái thực tế của storage và database. Không mở lại traffic chỉ vì dung lượng đã tăng hoặc volume đã xuất hiện.

Một trình tự tham khảo:

1. Dừng hoặc giới hạn ghi mới theo runbook.
2. Xác minh fault đã được loại bỏ: dung lượng, inode, quota, mount state và thiết bị.
3. Kiểm tra lỗi kernel/storage và xác nhận volume đúng identity.
4. Kiểm tra trạng thái database và log/WAL.
5. Thực hiện crash recovery hoặc restart theo hướng dẫn engine.
6. Xác minh database consistency và trạng thái replication.
7. Kiểm tra transaction chưa rõ bằng business ID hoặc idempotency key.
8. Chạy kiểm tra constraint, index, checksum và bất biến nghiệp vụ.
9. Xác minh backup và log archive vẫn khả dụng.
10. Chạy smoke test đọc/ghi nhỏ trong môi trường kiểm soát.
11. Mở lại traffic từng phần và theo dõi commit latency, error rate, queue và SLI.
12. Ghi lại thời điểm hệ thống đạt trạng thái phục vụ bình thường.

Nếu database báo lỗi corruption hoặc yêu cầu restore, tuân theo runbook và công cụ được hỗ trợ bởi engine. Không tự xóa WAL, transaction log hoặc file dữ liệu để giải phóng chỗ; hành động đó có thể khiến database không thể phục hồi.

### 11.1 Đối soát giao dịch chưa rõ

Một transaction có thể đã commit nhưng response bị mất. Tạo một danh sách operation có kết quả chưa xác định và tra cứu theo khóa nghiệp vụ.

Đối với mỗi operation:

- xác định request ID và idempotency key;
- kiểm tra bản ghi đã tồn tại hay chưa;
- kiểm tra side effect liên quan;
- xác định commit sequence hoặc transaction reference nếu có;
- quyết định hoàn tất, retry an toàn hoặc đưa vào xử lý thủ công.

Không retry mù các thao tác thanh toán, chuyển tiền, giữ hàng hoặc tạo tài nguyên có tính duy nhất.

### 11.2 RPO và RTO

RPO xác định lượng dữ liệu tối đa có thể mất. RTO xác định thời gian tối đa để dịch vụ trở lại trạng thái phục vụ theo tiêu chí đã thống nhất.

Trong bài test storage fault, đo:

- thời điểm fault bắt đầu;
- thời điểm database dừng nhận ghi hoặc phát hiện lỗi;
- transaction cuối cùng được xác nhận;
- recovery point thực tế;
- thời gian phát hiện và khắc phục storage;
- thời gian database recovery hoặc restore;
- thời điểm đối soát hoàn tất;
- thời điểm hành trình nghiệp vụ đạt SLO trở lại.

RTO không chỉ là thời gian process khởi động. Cần tính cả kiểm tra dữ liệu và thời gian mở lại traffic an toàn. RPO không chỉ là timestamp backup; cần xác định transaction cuối cùng được khôi phục đầy đủ.

## 12. Kịch bản kiểm thử tổng hợp

Ma trận dưới đây giúp chọn các trường hợp đại diện cho các lớp storage khác nhau.

| Kịch bản | Fault | Kết quả cần xác minh |
|---|---|---|
| Data volume hết block | Giới hạn dung lượng ghi data file | Transaction lỗi/rollback đúng; dữ liệu đã commit còn nguyên |
| WAL volume hết block | Giới hạn dung lượng vùng log | Commit không được xác nhận khi log không bảo đảm; recovery đúng |
| Hết inode | Không tạo được file segment hoặc temp | Lỗi được phát hiện, không báo thành công |
| Hết quota | Workload chạm quota riêng | Caller nhận lỗi rõ; workload khác không bị ảnh hưởng ngoài phạm vi |
| Temp storage hết chỗ | Truy vấn sort/index cần file tạm | Query lỗi có kiểm soát; transaction khác không hỏng |
| I/O error | Ghi block trả lỗi | Engine phát hiện và phục hồi theo chính sách |
| Read-only remount | Filesystem chuyển read-only | Readiness/write path phản ánh đúng |
| Volume detach | Mất kết nối volume thử | Service dừng ghi an toàn, không ghi nhầm filesystem |
| Storage latency | Tăng fsync/write latency | Timeout, pool và backpressure được kiểm soát |
| Mất response sau commit | Ngắt response sau khi commit | Retry không tạo transaction trùng |
| Restart sau fault | Khởi động lại database | WAL recovery, index và constraint nhất quán |
| Replica failover | Storage lỗi ở primary | Node được chọn có đủ log theo RPO |

Mỗi kịch bản cần ghi rõ target, phạm vi, thời lượng, tải nền, điều kiện dừng, cách cleanup và bằng chứng. Không gộp nhiều fault vào cùng một lần chạy nếu chưa thể phân biệt nguyên nhân.

## 13. Ví dụ thực tế: ghi đơn hàng khi WAL hết dung lượng

Giả sử Order service ghi đơn hàng và các dòng chi tiết trong một transaction. Database lưu data file và WAL ở hai volume riêng.

**Giả thuyết:** khi WAL volume hết dung lượng, database từ chối commit chưa thể bảo đảm; ứng dụng không báo đơn hàng thành công; các giao dịch đã commit trước fault vẫn còn sau phục hồi.

**Chuẩn bị:**

- Tạo database thử nghiệm và dataset riêng.
- Ghi lại transaction ID, số lượng đơn, checksum và baseline WAL usage.
- Xác nhận backup/restore đã được thử.
- Bật metric cho commit latency, WAL usage, checkpoint và replication lag.
- Tạo tải đơn hàng có tốc độ giới hạn.
- Chuẩn bị cách giải phóng dung lượng theo runbook.

**Thực hiện:**

1. Gửi một nhóm giao dịch bình thường và xác minh đã commit.
2. Tạo điều kiện WAL volume tiến đến giới hạn có kiểm soát.
3. Tiếp tục gửi giao dịch với business ID duy nhất.
4. Ghi nhận thời điểm database không thể tiếp tục ghi log.
5. Xác minh API không trả trạng thái thành công cho transaction chưa commit.
6. Kiểm tra transaction đang mở được xử lý và tài nguyên được giải phóng.
7. Xác minh chức năng đọc và các thành phần không bị ảnh hưởng theo thiết kế.
8. Khôi phục dung lượng và xử lý nguyên nhân log chưa được giải phóng.
9. Chạy recovery hoặc restart theo hướng dẫn engine.
10. Đối soát các business ID trước, trong và sau fault.

**Tiêu chí đạt:**

- Mọi transaction đã được xác nhận commit trước fault vẫn tồn tại.
- Transaction chưa commit không để lại thay đổi một phần được coi là hoàn tất.
- Kết quả chưa rõ được tra cứu bằng business ID, không tạo giao dịch trùng.
- Database có thể ghi tiếp sau khi storage được phục hồi.
- WAL/checkpoint/replication tiếp tục tiến triển.
- Index, constraint và bất biến nghiệp vụ hợp lệ.
- RPO/RTO thực tế nằm trong giới hạn đã thống nhất.

Nếu database vẫn báo lỗi sau khi volume có chỗ trống trở lại, không kết luận test thất bại ngay. Có thể cần checkpoint, archive, restart hoặc xử lý trạng thái storage theo runbook. Ghi lại chính xác bước phục hồi và thời gian của từng bước.

## 14. Quan sát và bằng chứng

Một báo cáo kiểm thử storage fault cần giúp người đọc tái dựng trạng thái trước, trong và sau sự cố.

### 14.1 Bằng chứng ở tầng storage

- volume ID, filesystem và mount point;
- dung lượng block, inode và quota;
- thời điểm đạt ngưỡng;
- IOPS, throughput, latency và queue depth;
- trạng thái read-only hoặc volume health;
- lỗi I/O ở hệ điều hành hoặc storage backend;
- thời điểm fault bắt đầu, kết thúc và cleanup.

### 14.2 Bằng chứng ở tầng database

- engine/version và cấu hình durability liên quan;
- data/log/temp directory;
- transaction log/WAL position;
- commit success/failure và error code;
- checkpoint, flush và recovery log;
- trạng thái connection, lock và transaction;
- replication position và lag;
- kiểm tra constraint/index sau phục hồi.

### 14.3 Bằng chứng ở tầng ứng dụng

- request ID, business transaction ID và idempotency key reference;
- response status và business status;
- thời điểm gửi, commit, timeout và nhận response;
- số lần retry;
- operation UNKNOWN hoặc cần đối soát;
- side effect liên quan;
- SLI/SLO và thời gian phục hồi.

Không lưu secret hoặc payload nhạy cảm trong báo cáo. Dùng mã tham chiếu và dữ liệu đã lọc.

### 14.4 Mẫu timeline

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Baseline | Storage capacity, inode, DB health, transaction count |
| T1 | Bắt đầu fault | Fault ID, volume, quota và phạm vi |
| T2 | Storage chạm giới hạn | ENOSPC/quota/I/O metric và system log |
| T3 | Transaction ghi thất bại | DB error, application response, transaction ID |
| T4 | Dừng hoặc giới hạn ghi | Readiness, queue và connection state |
| T5 | Cleanup storage | Capacity/mount/health được xác minh |
| T6 | Database recovery | WAL replay, checkpoint và recovery log |
| T7 | Đối soát | Record count, checksum, constraints và business invariant |
| T8 | Phục vụ trở lại | Smoke test, SLI/SLO và RTO/RPO |

## 15. Sai lầm thường gặp

- **Chỉ theo dõi dung lượng byte:** bỏ qua inode, quota hoặc giới hạn ephemeral storage. Theo dõi đúng lớp giới hạn.
- **Chỉ thử data volume:** WAL, temp, index hoặc log có thể là nơi cạn trước. Lập bản đồ các đường ghi.
- **Coi lỗi API là transaction rollback:** commit có thể đã xảy ra trước khi response bị mất. Tra cứu bằng transaction ID.
- **Cho rằng HTTP 2xx chứng minh durability:** cần xem commit semantics và cấu hình flush thực tế.
- **Giải phóng dung lượng bằng cách xóa WAL/log:** có thể phá hủy khả năng recovery. Dùng runbook của database engine.
- **Tiếp tục retry khi storage đã lỗi:** có thể làm tăng queue và giữ connection. Dừng hoặc backpressure theo chính sách.
- **Chỉ kiểm tra database process khởi động:** dữ liệu, index hoặc replica có thể chưa nhất quán. Chạy kiểm tra toàn vẹn.
- **Bỏ qua temporary storage:** query hoặc index build có thể thất bại dù data directory còn chỗ. Theo dõi vùng tạm riêng.
- **Không kiểm tra mount identity:** ứng dụng có thể ghi vào filesystem khác khi volume bị detach. Xác minh volume trước khi nhận ghi.
- **Không kiểm tra side effect ngoài database:** transaction có thể đã gửi event hoặc gọi dịch vụ ngoài trước khi lỗi lưu trữ xảy ra. Đối soát outbox và external reference.
- **Mở traffic ngay khi dung lượng được giải phóng:** database có thể còn recovery hoặc log backlog. Chờ kiểm tra consistency và readiness.
- **Chỉ đo RTO đến lúc process chạy:** cần tính cả đối soát và phục vụ nghiệp vụ. Đo đến khi SLI trở lại.

## 16. Checklist hoàn tất

Trước khi kết luận hệ thống xử lý thiếu dung lượng hoặc lỗi lưu trữ đúng cách, hãy xác nhận:

- [ ] Đã lập bản đồ data, WAL/transaction log, index, temp, journal và metadata.
- [ ] Đã phân biệt hết block, hết inode, quota, I/O error, read-only và storage latency.
- [ ] Fault chỉ được tạo trên volume hoặc môi trường thử nghiệm cô lập.
- [ ] Có baseline dung lượng, inode, quota, transaction và checksum.
- [ ] Đã thử lỗi tại các thời điểm khác nhau trong vòng đời transaction.
- [ ] Ứng dụng không báo thành công khi commit chưa được xác minh.
- [ ] Transaction đã commit tồn tại sau restart theo durability configuration.
- [ ] Transaction chưa commit được rollback hoặc có trạng thái đối soát rõ.
- [ ] Retry không tạo dữ liệu hoặc side effect trùng.
- [ ] Constraint, index, checksum và bất biến nghiệp vụ hợp lệ sau recovery.
- [ ] Replica, WAL/archive và checkpoint tiếp tục tiến triển.
- [ ] Storage identity, mount state và quyền ghi được xác minh trước khi mở lại traffic.
- [ ] SLI/SLO, RPO và RTO được đo đến khi hành trình phục vụ bình thường.
- [ ] Báo cáo lưu fault ID, timeline, lỗi, kết quả kiểm tra và giới hạn còn lại.

## Kết luận

Thiếu dung lượng hoặc lỗi lưu trữ trong lúc ghi có thể ảnh hưởng data file, transaction log, temporary file và metadata theo những cách khác nhau. Kiểm thử cần tạo fault có kiểm soát tại đúng lớp lưu trữ, xác minh transaction atomicity và durability, phân biệt lỗi trước commit với mất response sau commit, rồi kiểm tra dữ liệu sau recovery. Khi kết hợp quan sát storage, database và ứng dụng với đối soát nghiệp vụ, nhóm có thể chứng minh hệ thống từ chối ghi an toàn, bảo toàn dữ liệu đã xác nhận và phục hồi trong giới hạn RPO/RTO.

