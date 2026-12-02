# Page cache, dentry cache, inode cache và tính nhất quán quan sát được

Khi một tiến trình mở đường dẫn như /var/log/app.log, đọc nội dung tệp rồi gọi stat() để lấy kích thước và thời gian sửa đổi, hệ điều hành không nhất thiết phải truy cập thiết bị lưu trữ cho mọi thao tác. Linux và nhiều hệ điều hành duy trì các cấu trúc trong RAM để tăng tốc truy cập dữ liệu và metadata của hệ thống tệp.

Ba nhóm cache quan trọng trong Linux là:

- **Page cache:** giữ dữ liệu nội dung tệp theo các trang hoặc folio để read(), write() và file-backed mmap có thể dùng lại dữ liệu trong RAM.
- **Dentry cache (directory-entry cache):** giữ kết quả phân giải từng thành phần đường dẫn, liên kết tên trong thư mục với đối tượng inode tương ứng; nó cũng có thể giữ negative dentry để ghi nhớ tên không tồn tại.
- **Inode cache:** giữ các đối tượng inode đang được dùng trong bộ nhớ, gồm metadata như loại tệp, quyền, owner, kích thước, timestamp và các tham chiếu đến dữ liệu tệp.

Các cache này có mục đích khác nhau nhưng phối hợp qua Virtual Filesystem (VFS). Chúng làm tăng tốc độ truy cập, giảm I/O và giúp nhiều tiến trình dùng chung dữ liệu đã có trong RAM. Tuy nhiên, cache cũng đặt ra câu hỏi: khi một tiến trình ghi tệp, tiến trình khác nhìn thấy thay đổi khi nào; metadata nào được cập nhật; dữ liệu đã nhìn thấy có đồng nghĩa đã bền vững sau mất điện hay chưa?

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối hệ thống tệp với bộ nhớ ảo, I/O, tiến trình và độ tin cậy. Ta sẽ theo dõi một đường dẫn từ VFS đến inode, phân biệt page/dentry/inode cache, hiểu buffered I/O, writeback, mmap, direct I/O, namespace và open-file semantics, rồi phân tích tính nhất quán quan sát được trong một máy và qua mạng.

## 1. Vì sao hệ điều hành cần cache cho hệ thống tệp?

Thiết bị lưu trữ có độ trễ cao hơn RAM. Nếu mỗi lần mở đường dẫn, đọc một block hoặc lấy metadata đều phải chờ thiết bị, chương trình sẽ mất nhiều thời gian cho I/O.

Cache trong kernel giúp:

- Tái sử dụng dữ liệu tệp vừa được đọc.
- Gom nhiều lần ghi nhỏ thành các lần ghi lớn hơn.
- Giảm số lần tra cứu thư mục và metadata.
- Chia sẻ dữ liệu đã cache giữa nhiều tiến trình.
- Che giấu một phần độ trễ thiết bị lưu trữ.
- Tạo cơ chế trung gian để điều phối đọc/ghi giữa ứng dụng và filesystem.

Ví dụ, một web server phục vụ cùng một file cấu hình cho hàng nghìn request. Sau lần đọc đầu tiên, nội dung có thể đã nằm trong page cache. Các request sau có thể lấy dữ liệu từ RAM mà không cần đọc lại SSD.

Cache cải thiện hiệu năng, nhưng dữ liệu trong cache có vòng đời và quy tắc đồng bộ riêng. Một byte đang nằm trong RAM có thể mới hơn dữ liệu trên thiết bị; một đường dẫn có thể được cache dù tên đã bị đổi; một inode có thể vẫn tồn tại sau khi tên tệp bị xóa.

## 2. VFS: lớp giao diện chung cho nhiều filesystem

Linux dùng **Virtual Filesystem Switch (VFS)** để cung cấp giao diện thống nhất cho các loại filesystem khác nhau như ext4, XFS, Btrfs, tmpfs, NFS và nhiều filesystem khác.

Ứng dụng thường gọi các system call như:

- open(), close()
- read(), write()
- stat(), fstat()
- mkdir(), unlink(), rename()
- mmap(), fsync(), fdatasync()

VFS điều phối các thao tác này đến filesystem phù hợp. Các đối tượng trung tâm thường được nhắc đến gồm:

| Đối tượng VFS | Vai trò |
|---|---|
| Superblock | Mô tả một filesystem đang được mount |
| Inode | Đại diện cho một đối tượng tệp/thư mục và metadata của nó |
| Dentry | Đại diện cho một thành phần tên trong namespace thư mục và liên kết đến inode nếu có |
| File object | Đại diện cho một lần mở tệp, giữ trạng thái như file offset và mode |
| Address space mapping | Liên kết nội dung tệp với page cache |

Tên cấu trúc nội bộ và chi tiết triển khai có thể thay đổi theo kernel. Các khái niệm này giúp hiểu cách VFS kết nối tên, đối tượng tệp, lần mở và dữ liệu được cache.

## 3. Đường đi khi mở một đường dẫn

Khi ứng dụng gọi open("/home/user/report.txt"), kernel phải phân giải từng thành phần đường dẫn:

1. Xác định root hoặc current working directory làm điểm bắt đầu.
2. Tra cứu thành phần thư mục đầu tiên.
3. Tìm dentry tương ứng trong dentry cache.
4. Nếu cần, filesystem đọc directory data hoặc tra cứu metadata trên storage.
5. Lấy inode của thành phần đã tìm thấy.
6. Tiếp tục phân giải thành phần tiếp theo.
7. Khi đến tệp cuối, kiểm tra quyền truy cập và tạo file object cho lần mở.

~~~mermaid
flowchart TD
    A["open(path)"] --> B["VFS path lookup"]
    B --> C{"Dentry cache hit?"}
    C -->|Có| D["Dùng dentry đã cache"]
    C -->|Không| E["Filesystem tra cứu thư mục"]
    E --> F["Tạo/cập nhật dentry"]
    D --> G["Lấy inode"]
    F --> G
    G --> H["Kiểm tra quyền và trạng thái"]
    H --> I["Tạo file object / file descriptor"]
~~~

Nếu dentry cache có kết quả hợp lệ, kernel có thể tránh một phần công việc tra cứu. Với filesystem mạng hoặc filesystem có quy tắc revalidation riêng, kernel có thể cần hỏi server để xác minh cache vẫn còn đúng.

## 4. Dentry là gì?

**Dentry** đại diện cho một tên trong một thư mục. Nó giúp VFS phân giải đường dẫn nhanh hơn bằng cách lưu quan hệ giữa:

- Thư mục cha.
- Tên thành phần.
- Inode tương ứng nếu tên tồn tại.

Ví dụ đường dẫn /home/linh/docs/a.txt gồm các thành phần tên được tra cứu theo quan hệ thư mục cha-con. Dentry cache có thể giữ các quan hệ đó để lần truy cập tiếp theo không phải đọc lại directory metadata từ storage.

Dentry không phải nội dung tệp. Nó chủ yếu giúp trả lời câu hỏi: tên này trong thư mục này trỏ đến đối tượng filesystem nào?

### Positive dentry

Positive dentry là dentry gắn với một inode đã tìm thấy. Ví dụ, tên report.txt tồn tại trong thư mục và trỏ đến inode của tệp.

### Negative dentry

Negative dentry ghi nhớ kết quả tra cứu tên không tồn tại. Nếu ứng dụng liên tục kiểm tra một file cấu hình tùy chọn chưa được tạo, kernel có thể lưu kết quả “không có tên này” để tránh lặp lại việc tra cứu filesystem.

Negative dentry cũng cần được cập nhật hoặc vô hiệu hóa khi tên mới được tạo. Nếu không, một lần tra cứu mới có thể tiếp tục thấy kết quả cũ. VFS và filesystem chịu trách nhiệm duy trì tính hợp lệ theo quy tắc của filesystem.

## 5. Inode và inode cache

**Inode** đại diện cho một đối tượng filesystem như file thường, thư mục, symbolic link, device node hoặc loại đối tượng khác. Inode chứa metadata, thường gồm:

- File type và mode/permission bits.
- Owner UID và group GID.
- Kích thước tệp.
- Timestamp như atime, mtime và ctime theo filesystem.
- Số hard link.
- Thông tin ánh xạ đến block/extent hoặc cấu trúc lưu trữ.
- Các cờ và thuộc tính filesystem khác.

**Inode cache** giữ các đối tượng inode trong RAM khi chúng đang được sử dụng hoặc có thể tái sử dụng. Việc giữ inode giúp kernel không phải liên tục đọc metadata từ thiết bị khi nhiều tiến trình truy cập cùng một tệp.

Inode không chứa tên tệp theo cách một path string chứa tên. Một inode có thể được tham chiếu bởi nhiều tên thông qua hard link. Tên nằm trong directory entry/dentry; inode đại diện cho đối tượng.

### Inode number

Trên nhiều filesystem Unix-like, inode có số định danh trong phạm vi filesystem. Cặp filesystem/device và inode number thường được dùng để nhận diện đối tượng. Số inode không phải tên đường dẫn và có thể được tái sử dụng sau khi đối tượng không còn được tham chiếu.

## 6. Page cache là gì?

**Page cache** giữ nội dung dữ liệu của file trong RAM. Kernel ánh xạ dữ liệu file theo offset vào các page/folio trong address_space mapping gắn với inode.

Ví dụ tệp có kích thước 12 KiB và hệ thống dùng page 4 KiB:

~~~text
File offsets:
0          4096        8192       12288
|-----------|-----------|-----------|
   Page 0      Page 1      Page 2

Page cache:
index 0 -> bytes 0..4095
index 1 -> bytes 4096..8191
index 2 -> bytes 8192..12287
~~~

Kích thước page và cách kernel tổ chức folio phụ thuộc kiến trúc và phiên bản kernel. Mô hình trên dùng page 4 KiB để minh họa.

Page cache giúp:

- Phục vụ buffered read từ RAM khi dữ liệu đã có.
- Giữ dữ liệu ghi mới trước khi writeback.
- Dùng chung các trang file-backed giữa nhiều tiến trình.
- Hỗ trợ file-backed mmap.
- Tối ưu read-ahead và writeback.

Page cache là cache dữ liệu file, khác với dentry cache và inode cache vốn chủ yếu phục vụ tên và metadata.

## 7. Buffered I/O: read() và write() đi qua page cache

Với buffered I/O thông thường trên Linux:

### Đọc

1. Ứng dụng gọi read().
2. Kernel kiểm tra page cache của file tại offset cần đọc.
3. Nếu cache hit, dữ liệu được copy từ page cache vào buffer user space.
4. Nếu cache miss, filesystem yêu cầu đọc từ storage, dữ liệu được đưa vào page cache.
5. read() trả số byte đã đọc.

### Ghi

1. Ứng dụng gọi write().
2. Kernel copy dữ liệu từ user buffer vào page cache.
3. Các trang liên quan được đánh dấu dirty.
4. write() có thể trả về trước khi dữ liệu được ghi xuống thiết bị.
5. Kernel writeback các trang dirty xuống filesystem/storage sau đó hoặc khi có yêu cầu đồng bộ.

~~~mermaid
flowchart TD
    A["Ứng dụng gọi read/write"] --> B["VFS và filesystem"]
    B --> C["Page cache"]
    C --> D{"Read cache hit?"}
    D -->|Có| E["Copy dữ liệu đến user space"]
    D -->|Không| F["Đọc từ storage vào page cache"]
    F --> E
    C --> G["Với write: đánh dấu dirty"]
    G --> H["Writeback về filesystem/storage"]
~~~

Buffered I/O giúp giảm số lần I/O vật lý và gom ghi. Nhưng write() thành công thường chỉ xác nhận kernel đã nhận dữ liệu, không đồng nghĩa dữ liệu đã bền vững trên thiết bị.

## 8. Dirty page và writeback

Một page cache page/folio được đánh dấu **dirty** khi nội dung trong RAM đã thay đổi so với phiên bản cần ghi xuống filesystem/storage.

Kernel có thể writeback dirty data theo nhiều lý do:

- Bộ nhớ chịu áp lực và cần thu hồi page.
- Hết thời gian trì hoãn writeback.
- Dirty-page threshold đạt ngưỡng.
- Tiến trình gọi fsync() hoặc fdatasync().
- Filesystem thực hiện checkpoint hoặc commit theo cơ chế riêng.
- Unmount hoặc shutdown cần hoàn tất các thao tác đồng bộ.

Writeback là quá trình ghi dữ liệu dirty từ cache xuống tầng lưu trữ. Nó có thể diễn ra bất đồng bộ, theo batch và không nhất thiết ngay sau write().

### Writeback không giống eviction

- **Writeback:** ghi dữ liệu dirty xuống tầng lưu trữ.
- **Eviction:** loại bỏ một trang khỏi cache để giải phóng RAM.

Một trang dirty thường cần được writeback trước khi có thể loại bỏ an toàn. Trang clean có thể được loại bỏ và đọc lại sau nếu cần.

## 9. Page cache hit và cache miss

**Cache hit** xảy ra khi dữ liệu cần đọc đã có trong page cache và hợp lệ. **Cache miss** xảy ra khi kernel cần lấy dữ liệu từ storage hoặc tầng khác.

Hit rate cao có thể giảm I/O và latency, nhưng không phải mục tiêu duy nhất:

- Working set lớn hơn RAM có thể làm hit rate giảm.
- Sequential scan có thể dùng read-ahead.
- Random I/O có thể có pattern khác.
- Một workload có thể cache metadata tốt nhưng dữ liệu file vẫn miss.
- Direct I/O có thể bỏ qua page cache nên hit rate page cache không phản ánh toàn bộ hoạt động.

Một lần đọc đầu tiên thường tốn I/O hơn; lần đọc sau có thể nhanh hơn do dữ liệu còn trong cache. Tuy nhiên, cache có thể bị thu hồi, bị invalidated hoặc thay đổi do hoạt động của tiến trình khác.

## 10. Read-ahead và cache pollution

Kernel có thể dự đoán ứng dụng sẽ đọc tiếp các vùng liền kề và chủ động nạp trước dữ liệu. Cơ chế này gọi là **read-ahead**.

Read-ahead có ích với:

- Đọc tuần tự file lớn.
- Streaming media.
- Quét dữ liệu theo block liên tiếp.

Nhưng nếu dự đoán sai hoặc workload truy cập ngẫu nhiên, read-ahead có thể nạp dữ liệu không được dùng, chiếm cache và đẩy dữ liệu hữu ích ra ngoài. Đây là một dạng cache pollution.

Ứng dụng có thể cung cấp gợi ý truy cập qua các API như posix_fadvise() trên hệ thống hỗ trợ. Các gợi ý là advisory; kernel có quyền bỏ qua hoặc diễn giải theo chính sách riêng.

## 11. Dentry cache, inode cache và page cache khác nhau thế nào?

| Cache | Cache cái gì? | Giúp tăng tốc thao tác nào? | Ví dụ |
|---|---|---|---|
| Dentry cache | Quan hệ tên trong thư mục và inode | Path lookup, kiểm tra tồn tại | Tìm /etc/hosts |
| Inode cache | Đối tượng inode và metadata | stat, permission check, thao tác metadata | Lấy mode, owner, size |
| Page cache | Nội dung dữ liệu file | read, buffered write, file-backed mmap | Đọc bytes trong log file |

Một lần open(path) có thể hưởng lợi từ dentry và inode cache. Một lần read() sau đó có thể hưởng lợi từ page cache. Ba cache thường phối hợp nhưng có thể có trạng thái hit/miss khác nhau.

Ví dụ:

- Dentry hit nhưng inode hoặc metadata cần được revalidate theo quy tắc filesystem mạng.
- Inode đã có trong cache nhưng trang dữ liệu tương ứng chưa có trong page cache.
- Page cache có dữ liệu nhưng ứng dụng vẫn cần tra đường dẫn hoặc dùng file descriptor hợp lệ để truy cập.

## 12. Dentry và inode không phải cùng một thứ

Một directory có các tên khác nhau có thể trỏ đến cùng inode thông qua hard link:

~~~text
/home/linh/report.txt ----+
                         +----> inode 81234
/home/linh/archive.txt ---+
~~~

Hai dentry có thể có tên khác nhau nhưng cùng trỏ đến một inode. Số hard link trong inode phản ánh số directory entry liên kết đến đối tượng theo semantics của filesystem.

Ngược lại, một tên có thể bị xóa khỏi directory namespace trong khi inode vẫn còn được giữ bởi file descriptor đang mở. Vì thế, tên, inode và file descriptor có vòng đời khác nhau.

## 13. File descriptor, file object và inode

Khi open() thành công, kernel tạo hoặc tham chiếu một file object cho lần mở và trả file descriptor cho tiến trình. File object giữ trạng thái của lần mở như:

- File offset hiện tại.
- Access mode và file status flags.
- Tham chiếu đến dentry và inode.
- Các trạng thái/operations phụ thuộc filesystem.

Hai lần open() cùng một path thường tạo hai open file description độc lập với file offset riêng. Hai descriptor được tạo bằng dup() hoặc kế thừa qua fork() có thể tham chiếu cùng open file description nên chia sẻ file offset.

Inode đại diện đối tượng filesystem; file object đại diện trạng thái của một lần mở; file descriptor là số nguyên trong bảng descriptor của tiến trình. Không nên đồng nhất ba khái niệm này.

## 14. unlink() và tệp vẫn còn tồn tại khi đang mở

Trên Unix-like systems, unlink() xóa một tên khỏi directory namespace. Nếu một tiến trình vẫn giữ file descriptor mở, dữ liệu và inode có thể tiếp tục tồn tại cho đến khi không còn hard link và không còn tham chiếu mở phù hợp.

Ví dụ:

1. Process A mở /tmp/data.bin.
2. Process B gọi unlink("/tmp/data.bin").
3. Tra cứu path mới không còn thấy tên data.bin.
4. Process A vẫn có thể đọc/ghi qua file descriptor đang mở.
5. Khi file descriptor cuối cùng được đóng và link count bằng 0, filesystem có thể thu hồi inode và block.

Điều này giải thích vì sao một file bị xóa khỏi thư mục nhưng dung lượng đĩa chưa được giải phóng ngay. Lệnh lsof hoặc công cụ tương đương có thể giúp tìm process đang giữ file đã unlink.

## 15. rename() và tính nguyên tử của namespace

Trên cùng một filesystem, rename() thường cung cấp thay đổi namespace nguyên tử theo semantics của hệ thống: tiến trình quan sát tên đích sẽ thấy trạng thái trước hoặc sau thao tác, không thấy một nửa tên được đổi. Các điều kiện và giới hạn cụ thể phụ thuộc loại filesystem và trường hợp rename.

Mẫu ghi file an toàn thường dùng:

1. Tạo file tạm trong cùng filesystem.
2. Ghi toàn bộ nội dung.
3. fsync() file tạm nếu cần bảo đảm nội dung bền vững.
4. rename() file tạm sang tên đích.
5. fsync() thư mục cha nếu cần bảo đảm thay đổi directory entry bền vững qua crash.

Atomic visibility và crash durability là hai bảo đảm khác nhau. rename() có thể làm tên mới xuất hiện nguyên tử với các tiến trình đang chạy, nhưng điều đó không tự chứng minh directory update đã bền vững sau mất điện.

## 16. Tính nhất quán quan sát được giữa các tiến trình

Trên một máy và cùng một filesystem, nhiều tiến trình có thể quan sát dữ liệu thông qua page cache dùng chung. Khi một tiến trình ghi bằng buffered I/O, dữ liệu được cập nhật trong page cache; các lần đọc sau qua cache có thể thấy dữ liệu mới theo semantics của filesystem và hệ điều hành.

Tuy nhiên, không nên suy ra rằng mọi thao tác đồng thời đều tự động tạo thành một giao dịch nguyên tử:

- Hai tiến trình ghi chồng lấn cùng vùng byte có thể tạo kết quả phụ thuộc thứ tự.
- Một lần write lớn có thể không được thực hiện toàn bộ trong một system call; partial write có thể xảy ra.
- Một tiến trình đọc trong lúc tiến trình khác đang cập nhật file có thể quan sát trạng thái theo ranh giới và semantics cụ thể, không phải snapshot giao dịch tự động.
- Metadata như size và timestamp có thể được cập nhật riêng với nội dung và được cache ở các lớp khác nhau.

Nếu nhiều tiến trình cùng cập nhật một file cấu trúc, ứng dụng cần lock, record format, atomic rename, append semantics hoặc protocol riêng. Page cache không thay thế synchronization.

## 17. Cache visibility không đồng nghĩa durability

Đây là một phân biệt quan trọng:

- **Visibility:** tiến trình khác có thể quan sát thay đổi qua các đường đọc của hệ thống.
- **Durability:** thay đổi vẫn tồn tại sau crash hoặc mất điện theo hợp đồng của filesystem và thiết bị.

Một write() có thể cập nhật page cache và làm dữ liệu mới được đọc thấy ngay, trong khi dirty page chưa được ghi xuống thiết bị. Nếu mất điện trước writeback, thay đổi có thể mất.

Các API đồng bộ:

- fsync(fd): yêu cầu đồng bộ dữ liệu và metadata cần thiết của file theo semantics hệ thống.
- fdatasync(fd): ưu tiên đồng bộ dữ liệu và metadata cần thiết để đọc lại dữ liệu, có thể bỏ qua metadata không cần thiết như một số timestamp.
- sync()/syncfs(): yêu cầu đồng bộ rộng hơn ở phạm vi hệ thống hoặc filesystem.

Semantics chi tiết phụ thuộc filesystem, kernel, mount options và thiết bị. Thiết bị lưu trữ cũng cần thực thi đúng flush/barrier và write-cache contract.

## 18. Vì sao fsync() không phải cache invalidation?

fsync() chủ yếu yêu cầu ghi dữ liệu và metadata cần thiết xuống tầng lưu trữ bền vững. Nó không có nghĩa xóa mọi page cache, dentry cache hoặc inode cache.

Sau fsync():

- Page cache vẫn có thể giữ bản sao clean để đọc nhanh.
- Inode và dentry vẫn có thể nằm trong cache.
- Tiến trình khác có thể tiếp tục dùng các đối tượng đã cache.
- Dữ liệu đã được đồng bộ theo semantics của filesystem nhưng vẫn có thể được phục vụ từ RAM.

**Writeback** và **cache invalidation** là hai hành động khác nhau. Writeback đẩy dữ liệu dirty xuống storage; invalidation làm một bản cache không còn được dùng và buộc lần truy cập sau phải lấy lại hoặc xác minh.

## 19. File-backed mmap và page cache

Với file-backed mmap, vùng địa chỉ ảo của tiến trình được ánh xạ đến nội dung file. Trên Linux, các mapping file thông thường phối hợp với page cache; nhiều tiến trình có thể ánh xạ cùng file và chia sẻ các trang vật lý tương ứng.

### MAP_SHARED

Mapping dùng MAP_SHARED cho phép thay đổi trong mapping được chia sẻ với các mapping khác và được ghi lại vào file theo cơ chế writeback. Thời điểm ghi xuống storage không nhất thiết ngay lúc store vào memory.

### MAP_PRIVATE

Mapping dùng MAP_PRIVATE có semantics copy-on-write. Thay đổi của tiến trình không được xem là cập nhật file gốc và không được chia sẻ như thay đổi MAP_SHARED.

### msync()

msync() yêu cầu đồng bộ các thay đổi của mapping xuống file theo flags và semantics hệ thống. MS_SYNC chờ hoàn tất theo yêu cầu; MS_ASYNC yêu cầu đồng bộ bất đồng bộ theo định nghĩa nền tảng. Cần xem tài liệu hệ điều hành để hiểu chính xác.

Mmap giúp truy cập file như memory, nhưng không loại bỏ nhu cầu đồng bộ giữa các tiến trình. Nếu nhiều tiến trình cập nhật cấu trúc dùng chung, cần atomic operation, process-shared synchronization hoặc protocol dữ liệu phù hợp.

## 20. Buffered I/O và mmap có thể cùng dùng page cache

Trên Linux, buffered read/write và file-backed mmap thường chia sẻ page cache của cùng file. Điều này giúp thay đổi qua một đường truy cập có thể được quan sát qua đường khác theo semantics của kernel.

Nhưng ứng dụng vẫn cần chú ý:

- Đồng bộ giữa các thread/process khi cập nhật dữ liệu có cấu trúc.
- Tranh chấp khi truncate file trong lúc mapping còn tồn tại.
- Lỗi SIGBUS có thể xảy ra khi tiến trình truy cập vùng mapping không còn được hỗ trợ bởi file sau khi file bị truncate theo tình huống cụ thể.
- msync() và fsync() có vai trò đồng bộ khác nhau.
- Không được coi một mapping là snapshot bất biến nếu file có thể bị tiến trình khác sửa.

## 21. Direct I/O và quan hệ với page cache

Direct I/O, thường được yêu cầu bằng O_DIRECT trên Linux, cho phép I/O đi theo đường giảm hoặc bỏ qua page cache dữ liệu thông thường. Nó có thể hữu ích với database hoặc ứng dụng tự quản lý cache.

Các yêu cầu thường gặp:

- Buffer user-space cần alignment phù hợp.
- Offset và độ dài I/O có thể phải thỏa alignment của filesystem/thiết bị.
- Kích thước alignment phụ thuộc nền tảng và filesystem.
- I/O có thể trả lỗi nếu không đáp ứng điều kiện.

Direct I/O không có nghĩa bỏ qua mọi cache trong hệ thống. Metadata vẫn có thể được cache; thiết bị hoặc controller có thể có cache riêng.

### Trộn buffered I/O và direct I/O

Đọc/ghi cùng vùng file bằng buffered I/O và direct I/O có thể gây vấn đề nếu không phối hợp đúng. Kernel và filesystem có thể thực hiện một số bước đồng bộ hoặc invalidation, nhưng ứng dụng không nên dựa vào hành vi không được bảo đảm trên mọi filesystem.

Nếu cần trộn hai chế độ, hãy tuân theo tài liệu filesystem/kernel, tránh I/O chồng lấn không được đồng bộ và kiểm tra semantics trên nền tảng triển khai.

## 22. Invalidate và revalidate cache

Cache chỉ hữu ích khi kernel có thể xác định bản sao còn hợp lệ. Khi namespace hoặc nội dung thay đổi, cache cần được cập nhật, invalidated hoặc revalidated.

Các tình huống:

- Tạo file mới: negative dentry trước đó cần được thay thế bằng kết quả tồn tại.
- Xóa file: dentry/name mapping cần phản ánh namespace mới.
- Rename: quan hệ tên cha-con thay đổi.
- Truncate: kích thước và các page cache page vượt EOF cần được xử lý.
- Ghi file: page cache data và inode metadata như size/mtime có thể thay đổi.
- Thay đổi từ bên ngoài hoặc qua filesystem mạng: client cần revalidate theo giao thức.

Trong một filesystem cục bộ, kernel có thể điều phối các thay đổi thông qua VFS và filesystem implementation. Với filesystem mạng, cache consistency có thể cần lease, timeout, callback invalidation hoặc close-to-open semantics.

## 23. Truncate và cache của nội dung file

Khi một file bị truncate nhỏ hơn:

1. Metadata inode cập nhật kích thước mới.
2. Các vùng dữ liệu sau EOF không còn thuộc nội dung file hợp lệ.
3. Page cache cần xử lý các trang hoặc phần trang nằm ngoài kích thước mới.
4. Các mapping đang tồn tại có thể gặp hành vi đặc biệt khi truy cập vùng đã bị truncate.

Một tiến trình khác đang giữ file descriptor không có nghĩa nó giữ snapshot cũ của toàn bộ file. File descriptor tham chiếu đối tượng đang tồn tại; nội dung và kích thước vẫn có thể thay đổi bởi tiến trình khác.

Nếu ứng dụng cần phiên bản file bất biến, có thể dùng file mới rồi atomic rename, immutable object/versioning hoặc cơ chế snapshot của filesystem.

## 24. Timestamp và metadata cache

Các metadata như size, mtime, ctime và atime có thể được cập nhật hoặc cache theo quy tắc filesystem:

- mtime thường phản ánh thời điểm nội dung file thay đổi.
- ctime thường phản ánh thời điểm metadata inode thay đổi, không phải creation time.
- atime liên quan thời điểm truy cập; mount options như relatime/noatime có thể thay đổi tần suất cập nhật.
- birth time/creation time có thể được hỗ trợ tùy filesystem nhưng không phải trường POSIX phổ quát.

Metadata được quan sát qua stat() có thể có độ trễ hoặc semantics khác trên filesystem mạng. Timestamp có độ phân giải phụ thuộc filesystem. Không nên dùng mtime đơn độc làm cơ chế đồng bộ chính xác giữa nhiều tiến trình hoặc nhiều máy.

## 25. Filesystem mạng: cache không còn chỉ nằm trong một kernel

Với NFS hoặc SMB, client có thể cache dữ liệu và metadata cục bộ để giảm round trip đến server. Khi nhiều client cùng truy cập một file, hệ thống cần quy tắc xác định cache nào còn hợp lệ.

Các cơ chế có thể gồm:

- Attribute cache timeout.
- Close-to-open consistency.
- Lease hoặc oplock.
- Server callback/invalidation.
- File locking.
- Revalidation khi open/stat/read.

Mức bảo đảm khác nhau theo protocol, version, mount option, server và client implementation. Không nên mặc định một thao tác write trên client A lập tức được client B thấy trong mọi cấu hình.

## 26. NFS và close-to-open consistency

Một cách mô tả thường gặp cho NFS là **close-to-open consistency**: khi một client đóng file sau khi ghi, client khác mở file sau đó có cơ hội kiểm tra và lấy phiên bản mới theo quy tắc protocol/cache.

Điều này không đồng nghĩa mọi read đang mở trên client khác lập tức thấy mọi write. Client có thể đang giữ cache hoặc file handle đã mở; thời điểm revalidation phụ thuộc phiên bản NFS và cache policy.

Với ứng dụng cần đồng bộ chặt chẽ giữa client, cần xác định protocol semantics, dùng locking hoặc coordination phù hợp và kiểm thử trên cấu hình thực tế.

## 27. SMB lease và oplock

SMB có các cơ chế lease/opportunistic lock cho phép client cache dữ liệu hoặc metadata trong một khoảng quyền được server cấp. Khi client khác yêu cầu truy cập xung đột, server có thể yêu cầu client đang giữ lease/oplock break hoặc flush/invalidate cache theo protocol.

Mục tiêu là cân bằng hiệu năng cache phía client với khả năng nhiều client cùng truy cập file. Đây là một giao thức phối hợp giữa server và client, khác với page cache cục bộ trong một kernel.

## 28. Dentry/inode cache và namespace

Namespace filesystem là tập hợp các tên và quan hệ thư mục có thể được tiến trình quan sát. Dentry cache tăng tốc tra cứu namespace nhưng không phải nguồn chân lý độc lập; trạng thái thật được quản lý bởi filesystem và các quy tắc VFS.

Một số thao tác làm thay đổi namespace:

- mkdir() tạo directory entry.
- link() tạo hard link.
- symlink() tạo symbolic link.
- unlink() xóa tên.
- rename() di chuyển hoặc thay thế tên.
- mount() gắn filesystem vào một điểm trong namespace.

Mount namespace có thể khiến hai tiến trình nhìn thấy các cây thư mục khác nhau dù dùng cùng kernel. Do đó, path lookup phụ thuộc namespace và root/cwd của tiến trình, không chỉ phụ thuộc tên chuỗi.

## 29. Permission check và cache

Kernel có thể dùng inode metadata và dentry đã cache khi kiểm tra quyền truy cập. Nhưng quyền truy cập còn phụ thuộc:

- UID/GID và supplementary groups của tiến trình.
- Mode bits.
- POSIX ACL hoặc ACL mở rộng.
- Capabilities.
- Mount flags.
- LSM policy như SELinux/AppArmor.
- Namespace và quyền đối với các thành phần đường dẫn.

Không nên suy luận “dentry cache hit” đồng nghĩa bỏ qua kiểm tra quyền. Cache tăng tốc tra cứu; kernel vẫn phải áp dụng authorization rules phù hợp.

## 30. Page cache và bộ nhớ khả dụng

Page cache dùng RAM không đồng nghĩa bộ nhớ bị lãng phí. Kernel có thể thu hồi nhiều trang clean khi ứng dụng cần RAM. Trang dirty cần writeback trước khi thu hồi an toàn.

Trên Linux, một phần RAM dùng cho file cache thường được tính trong các trường như Cached hoặc Buffers trong /proc/meminfo; cách phân loại thay đổi theo kernel. Trong container/cgroup, memory accounting có thể tính page cache vào giới hạn memory của cgroup.

Một tiến trình có thể bị memory pressure dù hệ thống còn nhiều RAM nhìn từ host, vì cgroup của nó đã chạm giới hạn. Do đó, cần phân biệt host memory và cgroup memory.

## 31. Reclaim và áp lực bộ nhớ

Khi thiếu RAM, kernel có thể reclaim page cache:

- Loại bỏ clean page có thể đọc lại từ file.
- Writeback dirty page rồi mới thu hồi.
- Dùng LRU-like policy hoặc các cơ chế reclaim hiện đại để ước lượng trang ít được dùng.
- Thu hồi cache metadata nếu phù hợp.

Nếu workload liên tục quét file lớn, page cache có thể bị thay thế nhanh. Nếu ứng dụng giữ working set lớn và truy cập lặp lại, cache pressure có thể làm hit rate giảm.

Memory pressure có thể gây writeback nhiều, tăng I/O latency và làm ứng dụng chậm dù CPU utilization thấp.

## 32. Observability: xem cache và I/O từ đâu?

Trên Linux, một số nguồn quan sát:

- /proc/meminfo: MemAvailable, Cached, Dirty, Writeback và các trường memory tổng quan.
- /proc/vmstat: page faults, reclaim, workingset và các counter VM.
- /proc/<pid>/io: số byte đọc/ghi được kernel ghi nhận theo tiến trình.
- iostat: throughput, IOPS, utilization và latency thiết bị qua sysstat.
- vmstat: hoạt động memory, paging, process và I/O tổng quan.
- mount: tùy chọn mount filesystem.
- stat, statx, findmnt: metadata tệp và mount.
- strace: quan sát system call như openat, read, write, fsync, mmap.

Ví dụ:

~~~bash
grep -E 'MemAvailable|Cached|Dirty|Writeback' /proc/meminfo
grep -E 'pgfault|pgmajfault|pgscan|pgsteal' /proc/vmstat
cat /proc/$$/io
iostat -xz 1
vmstat 1
findmnt -T /var/log/app.log
strace -e trace=openat,read,write,fsync -p PID
~~~

Các trường và counter phụ thuộc kernel, quyền truy cập và công cụ đã cài. Major page fault có thể cần I/O để nạp dữ liệu; minor fault thường được xử lý mà không cần đọc dữ liệu từ storage, nhưng diễn giải chi tiết phụ thuộc loại mapping.

## 33. Quan sát dentry và inode cache

Kernel không cung cấp một giao diện ổn định, phổ quát cho mọi chi tiết nội bộ dentry/inode cache. Trên Linux có thể xem một số thống kê tổng quan qua /proc/slabinfo hoặc công cụ slabtop:

~~~bash
sudo slabtop
grep -E 'dentry|inode' /proc/slabinfo
~~~

Các slab cache name có thể khác nhau theo kernel và filesystem. Thống kê slab cho biết mức cấp phát đối tượng kernel, không cho biết chính xác một path cụ thể sẽ hit hay miss.

Để điều tra path lookup chậm, có thể kết hợp strace, perf, tracepoint hoặc eBPF tool phù hợp với kernel. Tránh kết luận từ một con số tổng dentry/inode đang dùng mà không xem workload và tỷ lệ reclaim.

## 34. Thí nghiệm: đọc file lần đầu và lần thứ hai

Một thí nghiệm đơn giản:

1. Chọn một file lớn hơn cache làm việc của ứng dụng nhưng không quá lớn với môi trường thử.
2. Đọc tuần tự file và đo thời gian, throughput.
3. Đọc lại ngay khi dữ liệu có thể vẫn còn trong page cache.
4. So sánh thời gian và thiết bị I/O.
5. Lặp lại với file khác hoặc sau memory pressure.

Lần đọc thứ hai có thể nhanh hơn do page cache hit. Tuy nhiên, kết quả chịu ảnh hưởng của read-ahead, storage cache, CPU cache, filesystem, compression, background I/O và memory pressure.

Không dùng thao tác drop_caches trên máy production. Nếu cần kiểm tra cold-cache, chỉ thực hiện trong môi trường lab có kiểm soát và hiểu rằng lệnh đó ảnh hưởng toàn hệ thống.

## 35. Thí nghiệm: buffered write và fsync

So sánh hai chương trình:

- Chương trình A ghi dữ liệu bằng write() rồi đo thời gian write() trả về.
- Chương trình B ghi cùng lượng dữ liệu rồi gọi fsync() và đo cả thời gian đồng bộ.

Chương trình A có thể báo thời gian ngắn vì dữ liệu được copy vào page cache. Chương trình B tính cả thời gian chờ dữ liệu được đồng bộ theo semantics filesystem/storage.

Kết quả fsync phụ thuộc thiết bị, write cache, filesystem, mount option và batching. Cần lặp lại với nhiều kích thước batch để thấy trade-off giữa throughput và durability.

## 36. Tình huống: hai tiến trình cùng sửa một file

Giả sử Process A và Process B cùng mở config.json:

1. A đọc nội dung hiện tại.
2. B đọc cùng nội dung.
3. A ghi một phiên bản mới.
4. B ghi phiên bản được tạo từ bản cũ.

Nếu B ghi sau A, dữ liệu của A có thể bị ghi đè. Page cache có thể giúp cả hai truy cập cùng file data nhưng không tự phát hiện xung đột logic.

Các cách thiết kế:

- Dùng file lock hoặc lock ở tầng ứng dụng.
- Ghi file tạm rồi atomic rename.
- Dùng version number/compare-and-swap logic.
- Lưu dữ liệu trong database nếu cần transaction.
- Thiết kế append-only log nếu phù hợp.

Atomic rename giúp thay thế một phiên bản file theo namespace; nó không tự hợp nhất các cập nhật đồng thời dựa trên cùng phiên bản cũ.

## 37. Tình huống: file bị xóa nhưng dung lượng không giảm

Một tiến trình mở file log lớn. Quản trị viên xóa tên file để giải phóng dung lượng, nhưng dung lượng filesystem không giảm.

Giải thích:

- unlink() xóa directory entry.
- File descriptor của tiến trình vẫn tham chiếu file object/inode.
- Dữ liệu chỉ được thu hồi khi link count bằng 0 và không còn tham chiếu đang mở.

Kiểm tra bằng lsof hoặc công cụ tương đương để tìm file deleted còn được process giữ. Khi process đóng descriptor hoặc kết thúc, filesystem có thể thu hồi block.

## 38. Tình huống: dữ liệu đã đọc từ file nhưng mất sau crash

Một tiến trình gọi write(), sau đó tiến trình khác đọc thấy dữ liệu mới. Máy bị mất điện trước khi writeback hoàn tất.

Điều này có thể xảy ra vì:

- write() cập nhật page cache.
- Reader quan sát dữ liệu mới trong RAM.
- Dirty page chưa được flush bền vững.
- Mất điện làm mất nội dung dirty chưa được ghi xuống thiết bị.

Nếu ứng dụng cần durability, cần dùng fsync()/fdatasync() và thiết kế thứ tự đồng bộ phù hợp. Với file mới hoặc rename, có thể cần fsync cả file và thư mục cha. Thiết bị phải thực thi đúng flush semantics.

## 39. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Dentry cache chứa nội dung file | Dentry cache hỗ trợ phân giải tên; page cache giữ nội dung |
| Inode chứa tên file | Inode đại diện đối tượng; tên nằm trong directory entry/dentry |
| write() trả về nghĩa là dữ liệu đã xuống SSD | Buffered write thường có thể chỉ cập nhật page cache |
| fsync() xóa page cache | fsync yêu cầu đồng bộ; cache clean vẫn có thể được giữ |
| unlink() luôn giải phóng block ngay | File đang mở vẫn có thể giữ inode và dữ liệu |
| mmap bỏ qua page cache | File-backed mmap trên Linux thường phối hợp với page cache |
| MAP_PRIVATE ghi thay đổi về file gốc | MAP_PRIVATE dùng copy-on-write; thay đổi không được ghi về file gốc |
| Page cache dùng RAM là RAM bị lãng phí | Clean page có thể được reclaim khi ứng dụng cần RAM |
| Cache hit đồng nghĩa không cần kiểm tra quyền | Authorization vẫn phải tuân theo security rules |
| NFS write lập tức hiển thị trên mọi client | Cache và consistency semantics phụ thuộc protocol/version/configuration |
| Atomic rename đồng nghĩa crash durable | Atomic visibility và durability là hai bảo đảm khác nhau |

## 40. Checklist thiết kế và chẩn đoán

- [ ] Đã phân biệt dentry, inode, file object và file descriptor chưa?
- [ ] Đã xác định dữ liệu nào nằm trong page cache và metadata nào được cache chưa?
- [ ] Có hiểu đường đi VFS/path lookup cho workload đang điều tra không?
- [ ] Buffered write có được phân biệt với writeback và fsync không?
- [ ] Yêu cầu visibility và durability của ứng dụng đã được định nghĩa riêng chưa?
- [ ] Ứng dụng có cần fsync file và thư mục sau create/rename không?
- [ ] Nhiều process có cập nhật file đồng thời không, và protocol lock/version là gì?
- [ ] Có dùng mmap, MAP_SHARED hoặc MAP_PRIVATE đúng semantics không?
- [ ] Có trộn O_DIRECT với buffered I/O trên cùng vùng file không?
- [ ] Có kiểm tra truncate và file descriptor đang mở không?
- [ ] Filesystem mạng có cache timeout, lease hoặc close-to-open behavior nào?
- [ ] Đã theo dõi Dirty, Writeback, page fault, reclaim và I/O latency chưa?
- [ ] Đã phân biệt host memory với cgroup memory accounting chưa?
- [ ] Có kiểm tra dentry/inode slab và path lookup khi metadata lookup chậm không?
- [ ] Có kiểm thử crash/recovery nếu ứng dụng phụ thuộc durability không?

## 41. Kết nối với bộ nhớ, I/O và độ tin cậy

Page cache, dentry cache và inode cache tối ưu ba loại công việc khác nhau. Dentry cache giúp phân giải tên trong namespace; inode cache giữ đối tượng và metadata; page cache giữ nội dung file. VFS kết nối các đối tượng này với system call và filesystem implementation. Buffered I/O và file-backed mmap thường dùng page cache; writeback đưa dirty data xuống storage; fsync/fdatasync thể hiện yêu cầu durability; direct I/O có thể giảm hoặc bỏ qua page cache dữ liệu theo điều kiện nền tảng.

Tính nhất quán quan sát được cần được phân tích theo đường truy cập và phạm vi: các tiến trình trên cùng kernel, các mapping của cùng file, các file descriptor còn mở, hay các client của filesystem mạng. Dữ liệu có thể visible trong page cache nhưng chưa durable; một tên có thể bị unlink trong khi inode vẫn được giữ; một replica NFS/SMB có thể cần revalidate trước khi thấy thay đổi từ client khác.

Khi thiết kế ứng dụng dùng file, hãy xác định rõ **đối tượng nào được chia sẻ, cập nhật nào cần atomic, tiến trình khác phải thấy thay đổi khi nào và dữ liệu phải bền vững ở thời điểm nào**. Sau đó chọn lock/versioning, rename, mmap synchronization, fsync và chính sách filesystem phù hợp. Điều này giúp khai thác cache để tăng hiệu năng mà vẫn giữ được semantics quan sát và độ tin cậy dữ liệu.
