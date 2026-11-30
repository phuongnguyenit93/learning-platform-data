# Journaling, copy-on-write và cơ chế khôi phục hệ thống tệp

Khi máy tính mất điện, kernel crash hoặc thiết bị lưu trữ gặp lỗi giữa lúc đang ghi dữ liệu, một hệ thống tệp có thể chỉ hoàn thành một phần thao tác. Ví dụ, ứng dụng tạo một tệp mới nhưng metadata của thư mục đã được cập nhật trong khi inode hoặc block dữ liệu chưa được ghi đầy đủ. Sau khi khởi động lại, hệ thống có thể thấy cấu trúc không nhất quán, tệp bị mất, hoặc dữ liệu cũ và mới bị trộn lẫn.

**Journaling** và **copy-on-write (COW)** là hai kỹ thuật phổ biến giúp hệ thống tệp quản lý cập nhật và phục hồi sau sự cố:

- Journaling ghi lại các thay đổi cần thiết vào một vùng log theo quy tắc có thứ tự. Sau crash, hệ thống có thể phát lại những giao dịch đã commit để đưa metadata về trạng thái nhất quán.
- Copy-on-write tạo các block hoặc node mới thay vì ghi đè trực tiếp dữ liệu đang được tham chiếu. Khi phiên bản mới đã sẵn sàng, hệ thống chuyển tham chiếu gốc sang cấu trúc mới bằng một bước commit.

Hai kỹ thuật đều nhằm giảm rủi ro trạng thái dở dang, nhưng có mô hình cập nhật, chi phí và giới hạn khác nhau. Journaling thường tập trung vào việc bảo đảm cấu trúc filesystem có thể phục hồi; COW thường xây dựng phiên bản dữ liệu mới rồi chuyển sang phiên bản đó. Cả hai không tự động bảo đảm mọi giao dịch nghiệp vụ của ứng dụng đã được lưu bền vững.

## 1. Vấn đề crash consistency

Một thao tác cập nhật tệp có thể cần nhiều lần ghi xuống thiết bị:

1. Cấp phát block dữ liệu.
2. Ghi nội dung block.
3. Cập nhật inode hoặc metadata tương ứng.
4. Thêm tên tệp vào thư mục.
5. Cập nhật bitmap hoặc cấu trúc theo dõi block trống.
6. Cập nhật bộ đếm, thời gian hoặc metadata khác.

Những lần ghi này không nhất thiết được thiết bị lưu trữ thực hiện đúng theo thứ tự chương trình gửi. Kernel, filesystem, bộ điều khiển và thiết bị có thể dùng cache, hàng đợi và cơ chế gom lệnh để tối ưu hiệu năng.

Nếu mất điện giữa các bước, chỉ một phần thay đổi có thể đã đến vùng lưu trữ bền vững. Kết quả có thể là:

- Metadata trỏ đến block chưa được ghi dữ liệu.
- Block đã được cấp phát nhưng không còn được tham chiếu.
- Thư mục trỏ đến inode không hợp lệ.
- Bitmap cấp phát và cấu trúc inode không thống nhất.
- Một thao tác đổi tên hoặc cập nhật nhiều metadata chỉ hoàn thành một nửa.

**Crash consistency** là khả năng hệ thống tệp giữ được trạng thái cấu trúc hợp lệ hoặc phục hồi về một trạng thái hợp lệ sau khi hoạt động bị gián đoạn đột ngột.

Crash consistency không đồng nghĩa dữ liệu mới nhất luôn được giữ lại. Một hệ thống có thể phục hồi cấu trúc filesystem thành công nhưng vẫn mất những ghi dữ liệu chưa được flush hoặc chưa được ứng dụng yêu cầu đồng bộ.

### 1.1. Một ví dụ về cập nhật không nguyên tử

Giả sử ứng dụng tạo tệp report.txt. Về mặt logic, người dùng mong đợi thao tác tạo tệp hoàn tất hoặc chưa xảy ra. Nhưng filesystem có thể phải ghi nhiều cấu trúc:

    Cấp phát inode
         |
         v
    Cấp phát block dữ liệu
         |
         v
    Ghi nội dung
         |
         v
    Cập nhật thư mục để trỏ đến inode

Nếu mất điện sau khi thư mục được cập nhật nhưng trước khi các block cần thiết được ghi bền vững, cấu trúc trên đĩa có thể không phản ánh một trạng thái hoàn chỉnh.

Đây là lý do filesystem cần một giao thức cập nhật và phục hồi, thay vì chỉ ghi từng cấu trúc tại chỗ theo thứ tự tùy ý.

## 2. Write ordering và cache của thiết bị

Để phục hồi đúng, filesystem cần kiểm soát thứ tự ghi và biết khi nào dữ liệu đã đến vùng lưu trữ bền vững.

Các lớp có thể giữ dữ liệu tạm:

- Page cache của kernel.
- Bộ đệm ghi của filesystem.
- Hàng đợi I/O của block layer.
- Cache trong bộ điều khiển lưu trữ.
- Cache bên trong SSD/HDD.

Một lời gọi ghi trả về thành công có thể chỉ có nghĩa dữ liệu đã được chấp nhận vào cache của hệ điều hành. Nó chưa nhất thiết đã được ghi bền vững xuống thiết bị.

### 2.1. Flush, barrier và thứ tự ghi

Filesystem có thể yêu cầu thiết bị hoàn tất các ghi trước đó hoặc không được sắp xếp lại một số thao tác vượt qua ranh giới commit. Tùy nền tảng, cơ chế có thể dùng flush, force unit access (FUA), write barrier hoặc các lệnh tương đương.

Mục tiêu là bảo đảm thứ tự cần thiết, chẳng hạn:

1. Ghi nội dung journal.
2. Đảm bảo phần nội dung cần thiết đã bền vững.
3. Ghi commit record.
4. Chỉ sau khi commit record bền vững mới xem giao dịch là đã commit.

Nếu thiết bị báo hoàn tất flush không đúng thực tế, hoặc mất nguồn làm cache thiết bị mất dữ liệu, filesystem có thể không đạt bảo đảm dự kiến. Thiết bị có power-loss protection giúp giảm rủi ro này.

### 2.2. fsync và fdatasync

Trên hệ Unix-like, ứng dụng có thể dùng:

- fsync(fd): yêu cầu đồng bộ dữ liệu và metadata cần thiết của tệp xuống thiết bị lưu trữ theo hợp đồng hệ điều hành.
- fdatasync(fd): yêu cầu đồng bộ dữ liệu và metadata cần thiết để đọc lại dữ liệu đó, có thể bỏ qua một số metadata không cần thiết cho nội dung.

Để bảo đảm tên tệp mới hoặc thao tác đổi tên được lưu bền vững, chỉ fsync tệp có thể chưa đủ. Ứng dụng thường cần fsync cả thư mục cha sau khi tạo hoặc đổi tên, theo ngữ nghĩa nền tảng.

Ví dụ mô hình cập nhật an toàn:

~~~c
int fd = open("report.tmp", O_WRONLY | O_CREAT | O_TRUNC, 0644);
write_all(fd, data, length);
fsync(fd);
close(fd);

rename("report.tmp", "report.txt");

int dirfd = open(".", O_RDONLY | O_DIRECTORY);
fsync(dirfd);
close(dirfd);
~~~

Đây là mã giả minh họa trình tự, đã lược bỏ kiểm tra lỗi và chi tiết xử lý đường dẫn. write_all phải xử lý ghi một phần và lỗi; ứng dụng thực tế cần kiểm tra mọi kết quả. Cách bảo đảm cụ thể phụ thuộc filesystem và hệ điều hành.

## 3. Journaling là gì?

**Journaling filesystem** duy trì một vùng log, thường gọi là journal, để ghi lại các thay đổi thuộc một giao dịch trước hoặc trong khi cập nhật vị trí chính thức trên filesystem.

Ý tưởng cơ bản gần với write-ahead logging:

1. Ghi thông tin mô tả giao dịch và các metadata cần cập nhật vào journal.
2. Đảm bảo nội dung log cần thiết đã được ghi bền vững.
3. Ghi commit record để đánh dấu giao dịch hoàn tất.
4. Ghi các thay đổi từ journal về vị trí chính thức trên filesystem (checkpoint).
5. Khi checkpoint hoàn tất, vùng journal của giao dịch có thể được tái sử dụng.

Nếu crash xảy ra trước khi commit record bền vững, giao dịch được xem là chưa commit và không được phát lại như một giao dịch hoàn chỉnh. Nếu commit record đã bền vững nhưng checkpoint chưa hoàn tất, quá trình mount có thể replay giao dịch để hoàn tất các cập nhật.

### 3.1. Journal không nhất thiết chứa mọi dữ liệu tệp

Nhiều filesystem journaling chủ yếu ghi metadata vào journal. Nội dung tệp có thể được ghi trực tiếp đến vị trí dữ liệu cuối cùng, theo quy tắc thứ tự được chọn.

Một số chế độ có thể ghi cả dữ liệu tệp vào journal. Điều này tăng mức bảo vệ đối với thứ tự dữ liệu nhưng làm tăng lượng I/O và chi phí ghi.

Do đó, khi nói một filesystem có journaling, cần hỏi rõ:

- Journal ghi metadata hay cả dữ liệu?
- Dữ liệu được ghi trước hay sau commit metadata?
- Cơ chế nào bảo đảm thứ tự ghi?
- Recovery replay những loại giao dịch nào?
- Bảo đảm nào dành cho filesystem, và bảo đảm nào dành cho ứng dụng?

## 4. Vòng đời một giao dịch journal

Một giao dịch journal có thể được mô hình hóa qua các bước:

    Thay đổi metadata trong bộ nhớ
                 |
                 v
        Ghi mô tả và nội dung log
                 |
                 v
          Flush phần journal
                 |
                 v
          Ghi commit record
                 |
                 v
       Ghi metadata về vị trí chính
                 |
                 v
             Checkpoint
                 |
                 v
       Thu hồi vùng journal cũ

Các chi tiết thực tế thay đổi theo filesystem. Một số filesystem gom nhiều thay đổi thành một transaction; một số dùng checksum hoặc sequence number để phát hiện log không đầy đủ.

### 4.1. Descriptor và log record

Journal có thể chứa:

- Header hoặc descriptor mô tả transaction.
- Metadata block mới hoặc bản ghi thay đổi.
- Sequence number hoặc transaction ID.
- Checksum để phát hiện dữ liệu log bị hỏng.
- Commit record để xác nhận giao dịch hoàn tất.

Khi khởi động lại, filesystem kiểm tra tính hợp lệ của các bản ghi và chỉ replay giao dịch có trạng thái commit hợp lệ.

### 4.2. Replay

**Journal replay** là quá trình đọc lại những giao dịch đã commit nhưng chưa được checkpoint hoàn toàn, rồi áp dụng thay đổi vào vị trí chính thức.

Ví dụ:

- Giao dịch T1 đã commit và metadata đã được checkpoint xong.
- Giao dịch T2 đã commit nhưng chỉ ghi được một phần metadata về vị trí chính.
- Giao dịch T3 chưa có commit record hợp lệ.

Sau crash, filesystem có thể bỏ qua T1 vì đã hoàn tất, replay T2 và bỏ T3 vì chưa commit. Kết quả là metadata trở lại trạng thái nhất quán theo các giao dịch được xác nhận.

Journal replay khác với chạy công cụ kiểm tra toàn bộ filesystem. Replay dùng log đã ghi để hoàn tất giao dịch; filesystem check phải quét cấu trúc để tìm và sửa những bất nhất còn lại.

## 5. Các chế độ journaling trên ext4

ext4 hỗ trợ các chế độ journaling khác nhau. Tên chế độ phản ánh cách dữ liệu tệp và metadata được xử lý.

| Chế độ | Metadata | Dữ liệu tệp | Đặc điểm |
|---|---|---|---|
| data=journal | Ghi journal | Ghi journal trước khi đưa về vị trí cuối | Mức bảo vệ thứ tự dữ liệu cao hơn, nhiều I/O hơn |
| data=ordered | Ghi journal | Ghi trực tiếp, nhưng dữ liệu liên quan được ghi trước metadata commit | Cân bằng hiệu năng và crash consistency; thường là mặc định phổ biến |
| data=writeback | Ghi journal | Ghi trực tiếp, không bảo đảm dữ liệu được ghi trước metadata commit theo cùng mức ordered | Có thể nhanh hơn nhưng sau crash nội dung tệp mới có thể chứa dữ liệu cũ hoặc chưa khởi tạo |

### 5.1. data=journal

Ở chế độ này, dữ liệu tệp và metadata được ghi qua journal. Sau khi transaction được commit, dữ liệu được checkpoint đến vị trí cuối cùng.

Ưu điểm là thứ tự ghi dữ liệu và metadata được kiểm soát chặt hơn. Nhược điểm là dữ liệu có thể phải được ghi nhiều lần, làm tăng I/O và giảm hiệu năng.

### 5.2. data=ordered

Ở chế độ ordered, metadata được journal, còn dữ liệu tệp được ghi trực tiếp. Filesystem bảo đảm các block dữ liệu mới liên quan được ghi trước khi commit metadata tham chiếu đến chúng.

Điều này giúp tránh một số trường hợp metadata đã trỏ đến block mới nhưng block đó vẫn chứa dữ liệu cũ của tệp khác. Tuy nhiên, ordered mode không phải giao dịch ứng dụng: nó không bảo đảm toàn bộ nội dung mà ứng dụng vừa ghi sẽ tồn tại sau mọi loại crash nếu ứng dụng chưa đồng bộ dữ liệu theo yêu cầu.

### 5.3. data=writeback

Ở chế độ writeback, metadata vẫn được journal nhưng không có cùng ràng buộc ghi dữ liệu trước metadata như ordered mode. Sau crash, cấu trúc filesystem có thể được phục hồi, nhưng nội dung của một tệp vừa được mở rộng hoặc cập nhật có thể không tương ứng với dữ liệu mới mà ứng dụng mong đợi.

Không nên hiểu writeback là không có journaling. Metadata vẫn được journal; khác biệt nằm ở thứ tự và cách ghi dữ liệu tệp.

## 6. Journaling bảo vệ điều gì và không bảo vệ điều gì?

Journaling chủ yếu giảm nguy cơ filesystem metadata bị hỏng do cập nhật dở dang. Nó không tự động bảo đảm:

- Mọi byte ứng dụng vừa ghi đều đã xuống thiết bị.
- Một chuỗi cập nhật nhiều tệp của ứng dụng là nguyên tử.
- Database có thể phục hồi giao dịch nghiệp vụ mà không cần log riêng.
- Thiết bị lưu trữ không có lỗi vật lý hoặc firmware.
- Dữ liệu đã được backup ở nơi khác.

Ví dụ, ứng dụng ghi 100 byte vào tệp rồi nhận kết quả thành công từ write. Nếu chưa gọi fsync và mất điện, dữ liệu có thể vẫn chỉ nằm trong cache. Filesystem journal có thể bảo đảm metadata hợp lệ nhưng không nhất thiết giữ đủ 100 byte mới.

### 6.1. Journaling và database transaction

Database thường có write-ahead log riêng để bảo đảm transaction nghiệp vụ. Filesystem journal và database WAL hoạt động ở các lớp khác nhau:

- Filesystem journal bảo vệ tính nhất quán của cấu trúc filesystem.
- Database WAL bảo vệ thứ tự và khả năng phục hồi các thay đổi dữ liệu database.
- Ứng dụng vẫn phải dùng API commit, flush hoặc cấu hình durability phù hợp.

Hai lớp có thể phối hợp nhưng không thay thế nhau. Nếu filesystem bảo đảm metadata nhất quán, điều đó không có nghĩa một transaction chuyển tiền đã commit ở tầng database.

## 7. Copy-on-write (COW) là gì?

**Copy-on-write** là kỹ thuật không ghi đè trực tiếp block hoặc node đang được tham chiếu. Khi cần thay đổi, filesystem cấp phát vị trí mới, ghi phiên bản mới và sau đó cập nhật tham chiếu để phiên bản mới trở thành trạng thái hiện hành.

Mô hình đơn giản:

1. Dữ liệu cũ nằm ở block A và đang được cây metadata tham chiếu.
2. Ứng dụng sửa dữ liệu.
3. Filesystem cấp block B và ghi nội dung mới vào B.
4. Filesystem tạo các node metadata mới trỏ đến B.
5. Sau khi dữ liệu và node mới được ghi an toàn, filesystem commit root mới.
6. Block A chỉ được thu hồi khi không còn snapshot hoặc tham chiếu nào cần nó.

Sơ đồ:

    Trước cập nhật:
       Root cũ
          |
          v
       Node cũ ----> Block A (dữ liệu cũ)

    Trong khi cập nhật:
       Root cũ                 Node mới
          |                       |
          v                       v
       Node cũ                Block B (dữ liệu mới)
          |
          v
       Block A

    Sau commit:
       Root mới
          |
          v
       Node mới ----> Block B

Root cũ và các block cũ có thể tiếp tục tồn tại nếu snapshot hoặc giao dịch đang hoạt động còn tham chiếu đến chúng.

### 7.1. Vì sao COW giúp phục hồi?

Nếu crash trước khi root mới được commit, hệ thống vẫn có thể dùng root cũ, vì các block cũ chưa bị ghi đè. Các block mới chưa được tham chiếu có thể được thu hồi hoặc xử lý trong quá trình kiểm tra.

Nếu root mới đã được commit hợp lệ, filesystem có thể mở phiên bản mới. Cơ chế generation number, checksum, transaction commit hoặc nhiều bản superblock có thể giúp xác định trạng thái hợp lệ; chi tiết phụ thuộc filesystem.

COW tạo ra một điểm chuyển phiên bản rõ ràng hơn so với việc ghi đè nhiều cấu trúc đang được dùng. Tuy nhiên, bản thân thao tác chuyển root vẫn cần được bảo vệ trước crash bằng quy tắc ghi và commit phù hợp.

## 8. Cây metadata và cập nhật COW

Nhiều filesystem COW tổ chức metadata dưới dạng cây, thường là cây B-tree hoặc cấu trúc tương tự. Node trong cây chứa khóa, con trỏ đến node con hoặc tham chiếu đến extent dữ liệu.

Khi sửa một mục:

1. Các leaf node liên quan được sao chép hoặc tạo phiên bản mới.
2. Node cha được cập nhật để trỏ đến leaf mới.
3. Các node cha phía trên cũng có thể được tạo lại để đường dẫn từ root đến leaf mới nhất hợp lệ.
4. Root mới được commit sau khi các node cần thiết đã được ghi.

Đây thường được gọi là **path copying**: chỉ các node trên đường đi cần thay đổi được tạo phiên bản mới, không nhất thiết sao chép toàn bộ cây.

### 8.1. Snapshot và chia sẻ block

Snapshot là ảnh chụp logic của filesystem hoặc subvolume tại một thời điểm. Với COW, snapshot có thể chia sẻ phần lớn block với trạng thái hiện tại:

- Trước khi có thay đổi, snapshot và filesystem hiện tại cùng tham chiếu đến block cũ.
- Khi dữ liệu được sửa, phiên bản mới ghi vào block mới.
- Snapshot tiếp tục tham chiếu block cũ.
- Filesystem hiện tại tham chiếu block mới.

Vì vậy, tạo snapshot COW ban đầu có thể nhanh và ít tốn dung lượng. Dung lượng tăng dần khi dữ liệu thay đổi và các phiên bản cũ phải được giữ lại.

Snapshot không phải backup độc lập. Nếu cùng thiết bị hoặc pool bị hỏng, snapshot có thể mất cùng dữ liệu gốc. Nếu kẻ tấn công có quyền xóa cả snapshot, nó cũng không bảo vệ được trước hành vi đó.

## 9. Một số filesystem và cơ chế COW

Các hệ thống tệp có mức sử dụng COW và journaling khác nhau:

| Filesystem | Cơ chế nổi bật | Ghi chú |
|---|---|---|
| ext4 | Journaling metadata; nhiều chế độ data | Không phải filesystem COW toàn diện |
| XFS | Journaling metadata (log) | Phục hồi log giúp metadata nhất quán; không phải COW filesystem |
| Btrfs | COW metadata và dữ liệu theo thiết kế, snapshot, checksum | Hỗ trợ subvolume và tính năng quản lý dữ liệu nâng cao |
| ZFS | COW transaction groups, checksum, snapshot | Quản lý pool và filesystem tích hợp |
| APFS | COW metadata và snapshot trên nền tảng Apple | Tối ưu cho hệ sinh thái và thiết bị Apple |

Không nên suy luận chỉ từ tên tính năng snapshot rằng mọi filesystem đều dùng cùng một cơ chế COW hoặc có cùng bảo đảm durability.

## 10. Journaling và COW: so sánh

| Tiêu chí | Journaling | Copy-on-write |
|---|---|---|
| Cách cập nhật | Ghi log các thay đổi rồi cập nhật vị trí chính | Ghi phiên bản block/node mới rồi chuyển tham chiếu |
| Trạng thái cũ | Có thể bị ghi đè sau checkpoint | Thường giữ nguyên đến khi không còn tham chiếu |
| Phục hồi | Replay giao dịch đã commit trong journal | Chọn root/generation hợp lệ và thu hồi block không còn dùng |
| Snapshot | Không phải thuộc tính bắt buộc | Thường thuận lợi nhờ chia sẻ block cũ |
| Chi phí ghi | Có thể ghi metadata thêm một lần vào journal | Có thể ghi nhiều node mới và tạo write amplification |
| Phân mảnh | Phụ thuộc allocator và workload | COW cập nhật thường có thể làm dữ liệu phân tán hơn |
| Bảo vệ dữ liệu | Phụ thuộc journal mode và flush ordering | Phụ thuộc checksum, transaction commit và cách cập nhật root |
| Ví dụ | ext4, XFS | Btrfs, ZFS, APFS |

Đây là so sánh mô hình tổng quát. Một filesystem có thể kết hợp journaling, COW hoặc log-structured techniques ở những lớp khác nhau.

## 11. Checksum, scrub và phát hiện hỏng dữ liệu

Một filesystem có thể lưu checksum cho metadata hoặc cả block dữ liệu. Khi đọc, hệ thống tính lại checksum và so sánh với giá trị đã lưu.

Checksum giúp phát hiện:

- Bit bị thay đổi do lỗi thiết bị hoặc đường truyền.
- Block bị đọc sai hoặc hỏng âm thầm.
- Một số lỗi ghi không hoàn chỉnh hoặc metadata không nhất quán.

Nhưng checksum chỉ phát hiện sai khác; nó không tự tạo lại dữ liệu đúng. Để sửa được, hệ thống cần một bản sao khác hợp lệ, chẳng hạn mirror, RAID phù hợp, replica hoặc backup.

### 11.1. Scrub

Scrub là quá trình đọc và kiểm tra dữ liệu/metadata để phát hiện lỗi latent, tức lỗi đã tồn tại trên thiết bị nhưng chưa được ứng dụng đọc đến.

Trên một số hệ thống như ZFS hoặc Btrfs, scrub có thể kiểm tra checksum và, khi có bản sao hợp lệ cùng cấu hình hỗ trợ, sửa block bị lỗi bằng cách đọc bản sao tốt.

Scrub không thay thế backup. Nếu mọi bản sao đều hỏng hoặc người dùng đã xóa nhầm dữ liệu một cách hợp lệ, checksum không thể khôi phục nội dung ban đầu.

## 12. Khôi phục sau crash: journal replay và filesystem check

Sau khi khởi động lại, filesystem có thể thực hiện recovery trước khi cho ứng dụng truy cập.

### 12.1. Journal replay

Với filesystem journaling, quá trình mount có thể:

1. Đọc journal và xác định các transaction.
2. Kiểm tra descriptor, sequence và commit record.
3. Bỏ các giao dịch chưa commit hoặc log không hợp lệ.
4. Replay những giao dịch đã commit nhưng chưa checkpoint xong.
5. Cập nhật trạng thái journal để có thể tiếp tục sử dụng.

Replay thường nhanh hơn quét toàn bộ filesystem vì nó xử lý log của các giao dịch gần thời điểm crash.

### 12.2. Filesystem check

Nếu metadata hỏng ngoài khả năng journal replay, filesystem có thể cần công cụ kiểm tra và sửa:

- e2fsck cho họ ext2/ext3/ext4.
- xfs_repair cho XFS.
- btrfs check cho Btrfs, với các giới hạn và cảnh báo riêng.

Các công cụ này kiểm tra cấu trúc như inode, directory entry, block allocation, extent, cây metadata hoặc các quan hệ tham chiếu. Chúng có thể sửa một số lỗi bằng cách thay đổi cấu trúc filesystem.

Không nên chạy công cụ repair một cách tùy tiện trên filesystem đang được mount ở chế độ ghi. Hãy làm theo hướng dẫn của filesystem, bảo đảm có backup hoặc bản sao thiết bị nếu dữ liệu quan trọng và ưu tiên quy trình offline phù hợp.

### 12.3. Repair có thể làm mất một phần dữ liệu

Một công cụ repair đôi khi phải chọn giữa các cấu trúc mâu thuẫn. Nó có thể chuyển inode mồ côi vào thư mục lost+found, bỏ tham chiếu không hợp lệ hoặc loại bỏ metadata không thể xác minh.

Vì vậy, repair nhằm khôi phục cấu trúc có thể sử dụng; nó không bảo đảm tái tạo chính xác mọi tên tệp, nội dung hoặc trạng thái ứng dụng trước sự cố.

## 13. Recovery trong filesystem COW

Filesystem COW thường dùng transaction hoặc generation để xác định phiên bản metadata hợp lệ.

Một quy trình khái quát:

1. Ghi block dữ liệu mới.
2. Ghi các node metadata mới.
3. Đảm bảo các block/node cần thiết đã bền vững.
4. Commit root hoặc transaction mới.
5. Khi mount, kiểm tra generation/checksum và chọn trạng thái đã commit hợp lệ.
6. Thu hồi hoặc xử lý các block mới không được root hợp lệ tham chiếu.

Nếu crash xảy ra trước bước commit, root cũ vẫn là điểm tham chiếu đáng tin cậy theo thiết kế. Nếu crash xảy ra sau commit, root mới có thể được dùng để tiếp tục.

Một số filesystem duy trì nhiều bản sao metadata quan trọng hoặc superblock ở vị trí khác nhau để tăng khả năng tìm trạng thái hợp lệ. Cách phục hồi chính xác phụ thuộc triển khai và phiên bản filesystem.

## 14. Các tình huống thực tế

### Tình huống A: mất điện khi tạo tệp trên filesystem journaling

Ứng dụng tạo tệp và filesystem cập nhật inode cùng directory entry. Nếu crash xảy ra giữa giao dịch, journal replay có thể hoàn tất transaction đã commit. Nếu transaction chưa commit, thay đổi dở dang có thể bị bỏ.

Kết quả cấu trúc filesystem có thể nhất quán, nhưng nội dung ứng dụng vừa ghi chưa chắc được bảo đảm nếu chưa được đồng bộ theo hợp đồng API.

### Tình huống B: mất điện khi cập nhật metadata trên COW filesystem

Filesystem tạo node mới và block dữ liệu mới nhưng chưa commit root. Sau crash, root cũ vẫn tham chiếu đến phiên bản cũ; các block mới chưa được tham chiếu có thể được thu hồi.

Nếu root mới đã commit hợp lệ, filesystem có thể mở phiên bản mới. Snapshot cũ vẫn giữ các block cũ nếu còn tham chiếu.

### Tình huống C: block dữ liệu hỏng sau nhiều tháng

Journal có thể không phát hiện lỗi nếu transaction đã hoàn tất từ lâu. Filesystem có checksum và scrub có thể phát hiện block bị hỏng khi kiểm tra. Nếu có mirror hoặc bản sao tốt, một số filesystem có thể tự sửa; nếu không, cần backup.

### Tình huống D: ứng dụng cập nhật nhiều tệp nhưng chỉ đồng bộ một tệp

Filesystem journal có thể giữ metadata hợp lệ, nhưng ứng dụng vẫn có thể thấy một tệp mới và một tệp cũ sau crash. Nếu hai tệp cần thay đổi như một giao dịch logic, ứng dụng phải dùng giao thức commit, manifest, rename nguyên tử trong phạm vi phù hợp, database transaction hoặc cơ chế tương đương.

## 15. Chi phí và giới hạn vận hành

### 15.1. Chi phí của journaling

- Ghi thêm log trước khi checkpoint.
- Cần flush hoặc bảo đảm thứ tự ở các điểm commit.
- Journal có dung lượng hữu hạn; workload ghi dày có thể tạo áp lực lên journal.
- Sau crash, mount có thể mất thời gian replay log.

Journaling thường giúp giảm thời gian và độ phức tạp phục hồi so với quét toàn bộ filesystem, nhưng không miễn phí.

### 15.2. Chi phí của COW

- Cập nhật nhỏ có thể phải tạo nhiều node metadata mới trên đường từ leaf đến root.
- Dữ liệu cũ cần được giữ nếu snapshot hoặc clone còn tham chiếu.
- Snapshot lâu ngày có thể giữ lại nhiều block đã bị thay đổi, làm dung lượng tăng.
- COW có thể tạo phân mảnh và write amplification tùy workload.
- Hết dung lượng trong pool có thể làm thao tác ghi thất bại hoặc gây khó khăn cho việc xóa snapshot/khôi phục.

### 15.3. Độ trễ và workload

Workload ghi ngẫu nhiên nhỏ, ghi tuần tự lớn, database và máy ảo có đặc điểm khác nhau. Một filesystem có thể phù hợp với workload này nhưng không tối ưu với workload khác.

Khi chọn filesystem, cần đo:

- Throughput đọc/ghi.
- p95/p99 latency của thao tác sync.
- Mức write amplification.
- Mức sử dụng dung lượng khi có snapshot.
- Thời gian phục hồi sau crash.
- Hiệu quả scrub và repair.

Không nên chọn chỉ dựa trên một phép benchmark tuần tự hoặc một thông số lý thuyết.

## 16. Thực hành quan sát journaling và recovery

### 16.1. Xác định filesystem và mount options

Trên Linux, có thể quan sát:

~~~sh
findmnt -T /
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -f
~~~

Với ext4, tùy hệ thống có thể xem thông tin superblock hoặc cấu hình mount qua công cụ phù hợp. Không tự thay đổi mount option trên filesystem production khi chưa đánh giá tác động.

### 16.2. Quan sát journal của ext4

Một số lệnh đọc thông tin:

~~~sh
sudo tune2fs -l /dev/DEVICE
sudo dumpe2fs -h /dev/DEVICE
~~~

Các lệnh này cần thay /dev/DEVICE bằng thiết bị đúng và thường yêu cầu quyền quản trị. Chúng dùng để xem metadata filesystem; không phải lệnh sửa chữa.

Không cố tình rút nguồn hoặc gây kernel crash trên máy có dữ liệu quan trọng để thử recovery. Có thể thực hành trong máy ảo dùng đĩa thử nghiệm và snapshot có thể bỏ.

### 16.3. Thực hành trong máy ảo

Một bài thực hành an toàn có thể:

1. Tạo máy ảo dùng đĩa ảo riêng, không chứa dữ liệu thật.
2. Tạo filesystem thử nghiệm và mount vào thư mục riêng.
3. Tạo nhiều tệp nhỏ, ghi dữ liệu rồi gọi fsync.
4. Ghi lại nội dung và metadata trước khi thử nghiệm.
5. Dùng cơ chế snapshot của hypervisor để có thể quay lại trạng thái ban đầu.
6. Thử mô phỏng crash bằng công cụ hoặc quy trình được thiết kế cho môi trường thử nghiệm.
7. Khởi động lại và quan sát log mount, journal replay hoặc filesystem check.
8. So sánh dữ liệu thực tế với dữ liệu đã được fsync và dữ liệu chưa được đồng bộ.

Mục tiêu là hiểu ranh giới durability và recovery, không phải tạo lỗi trên hệ thống đang phục vụ người dùng.

## 17. Chọn journaling hay COW?

Việc lựa chọn phụ thuộc yêu cầu dữ liệu và hệ sinh thái vận hành:

| Nhu cầu | Hướng cân nhắc |
|---|---|
| Filesystem phổ biến, đơn giản, phục hồi metadata nhanh | Journaling filesystem như ext4 hoặc XFS |
| Snapshot thường xuyên và rollback nhanh | COW filesystem như Btrfs, ZFS hoặc APFS |
| Kiểm tra lỗi dữ liệu bằng checksum end-to-end | Filesystem có checksum dữ liệu và công cụ scrub phù hợp |
| Database có workload ghi đồng bộ dày | Đánh giá latency sync, cache thiết bị, WAL và khuyến nghị của database |
| Cần bảo vệ dữ liệu trước lỗi thiết bị | RAID/mirror, replication và backup độc lập; không chỉ dựa vào journaling/COW |

Journaling và COW không loại trừ nhau ở mọi tầng. Thiết kế cụ thể có thể dùng log cho một số metadata, COW cho cấu trúc khác hoặc kết hợp nhiều kỹ thuật.

## 18. Những nhầm lẫn thường gặp

- **Journaling không đồng nghĩa ghi mọi dữ liệu ứng dụng vào journal.** Nhiều filesystem chủ yếu journal metadata.
- **Filesystem nhất quán không có nghĩa dữ liệu mới nhất đã bền vững.** Ứng dụng cần dùng fsync/fdatasync hoặc giao thức durability phù hợp.
- **Commit journal và checkpoint là hai bước khác nhau.** Giao dịch có thể đã commit nhưng chưa được ghi hết về vị trí chính.
- **Journal replay không giống filesystem check.** Replay hoàn tất log đã commit; check quét và xử lý bất nhất trong cấu trúc.
- **data=writeback vẫn là một chế độ journaling metadata trên ext4.** Nó khác ordered ở quy tắc thứ tự ghi dữ liệu.
- **COW không sao chép toàn bộ filesystem mỗi lần cập nhật.** Thường chỉ tạo phiên bản mới cho block và node bị ảnh hưởng.
- **Snapshot không phải backup độc lập.** Snapshot có thể mất cùng pool hoặc bị xóa cùng dữ liệu gốc.
- **Checksum phát hiện hỏng nhưng không tự sửa nếu không có bản sao tốt.**
- **Repair có thể thay đổi hoặc loại bỏ cấu trúc hỏng.** Nên bảo vệ bản sao dữ liệu trước khi sửa.
- **Journaling và COW không thay thế database transaction.** Mỗi lớp có ranh giới nhất quán riêng.

## 19. Tự kiểm tra

1. Crash consistency là gì? Vì sao một thao tác tạo tệp có thể cần nhiều lần ghi?
2. Write ordering và flush/barrier giúp gì cho filesystem?
3. Vì sao write() trả về thành công chưa chắc dữ liệu đã bền vững?
4. Journal transaction thường gồm những giai đoạn nào?
5. Commit record khác checkpoint như thế nào?
6. Journal replay xử lý giao dịch đã commit và chưa commit ra sao?
7. Ba chế độ data=journal, data=ordered và data=writeback của ext4 khác nhau ở điểm nào?
8. Vì sao journaling metadata không bảo đảm mọi byte ứng dụng vừa ghi?
9. Copy-on-write tạo phiên bản dữ liệu mới như thế nào?
10. Root mới được commit có vai trò gì trong recovery của filesystem COW?
11. Vì sao snapshot COW ban đầu có thể ít tốn dung lượng nhưng tăng dần theo thời gian?
12. Checksum và scrub khác backup như thế nào?
13. Journal replay khác e2fsck hoặc xfs_repair ra sao?
14. Vì sao cần kiểm tra tính nhất quán ở tầng database hoặc ứng dụng?
15. Khi nào journaling filesystem hoặc COW filesystem phù hợp với workload?

Khi trả lời được các câu hỏi này, người học có thể giải thích cách filesystem giữ tính nhất quán qua crash, mô tả vòng đời journal transaction, phân tích cập nhật copy-on-write, phân biệt replay với repair và lựa chọn cơ chế lưu trữ phù hợp với yêu cầu durability, snapshot, hiệu năng và phục hồi.
