# Phân biệt sparse file, hard link và copy-on-write

Một tệp hiển thị kích thước 10 GiB có thể chỉ được cấp phát một phần nhỏ dung lượng. Hai tên tệp có thể cùng trỏ tới một đối tượng duy nhất. Hai tệp độc lập cũng có thể tạm thời dùng chung các khối dữ liệu rồi tách ra khi ghi.

Ba hiện tượng đó lần lượt gắn với **sparse file**, **hard link** và **copy-on-write**. Chúng có thể cùng xuất hiện, nhưng giải quyết những bài toán khác nhau. Hiểu rõ sự khác biệt giúp quản trị Linux tránh đánh giá sai dung lượng, sao chép tệp ảnh quá tốn chỗ hoặc sửa nhầm dữ liệu tưởng là bản sao độc lập.

Bài học lấy Ubuntu làm môi trường thực hành. Các ví dụ dùng Bash và các công cụ GNU thường gặp. Phần thực hành chỉ tạo tệp nhỏ trong thư mục lab mới, không yêu cầu quyền root, định dạng ổ hoặc thay đổi hệ thống tệp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tên đường dẫn, đối tượng tệp, kích thước logic và dung lượng được cấp phát.
- Giải thích vì sao vùng hole của sparse file đọc ra byte 0.
- Nhận diện hard link bằng thông tin hệ thống tệp, inode và số liên kết.
- Giải thích reflink như một ứng dụng của copy-on-write đối với dữ liệu tệp.
- Dự đoán tác động của ghi nội dung, đổi metadata, đổi tên và xóa một tên.
- Chọn tùy chọn sao chép phù hợp khi muốn giữ sparse, giữ quan hệ hard link hoặc yêu cầu reflink thật sự.
- Hiểu giới hạn của `ls`, `du`, `stat`, mã băm và các công cụ đo extent.
- Không nhầm tiết kiệm dung lượng với có bản sao lưu độc lập.

## 2. Mô hình chung: tên, tệp và dữ liệu lưu trữ

### 2.1. Một đường dẫn chưa nói hết quan hệ dữ liệu

Xét đường dẫn:

```text
/home/lan/data/report.txt
```

Ở mức đơn giản, thư mục chứa một tên trỏ tới đối tượng tệp. Đối tượng tệp có metadata như kiểu, quyền, chủ sở hữu, kích thước và quan hệ tới dữ liệu. Cách dữ liệu được đặt trên lưu trữ còn do hệ thống tệp quản lý.

Có thể tách ba lớp để suy nghĩ:

```text
Tên trong thư mục
        ↓
Đối tượng tệp và metadata
        ↓
Ánh xạ vùng dữ liệu logic tới lưu trữ
```

Ba chủ đề trong bài tác động ở những vị trí khác nhau:

- **Hard link:** thêm tên tới cùng đối tượng tệp.
- **Sparse file:** một số vùng trong không gian dữ liệu logic không cần được cấp phát như dữ liệu thông thường.
- **Reflink/CoW:** các đối tượng tệp riêng có thể cùng tham chiếu vùng dữ liệu, và hệ thống bảo đảm ghi vào một tệp không làm thay đổi nội dung tệp kia.

Đây là mô hình để phân biệt ngữ nghĩa, không phải sơ đồ đầy đủ cấu trúc nội bộ của mọi hệ thống tệp.

### 2.2. Inode cần được đọc cùng hệ thống tệp

Trong nhiều hệ thống tệp Linux, inode chứa hoặc gắn với metadata của tệp. Số inode chỉ có ý nghĩa duy nhất trong phạm vi hệ thống tệp tại thời điểm quan sát. Hai tệp trên hai hệ thống tệp khác nhau có thể tình cờ có cùng số inode. [Tài liệu inode](https://man7.org/linux/man-pages/man7/inode.7.html)

Khi so sánh các tệp thường trong lab, đọc cả số thiết bị hệ thống tệp và inode:

```bash
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- file-a file-b
```

Đừng chỉ nhìn `ls -i` rồi kết luận hai đường dẫn bất kỳ trên toàn máy là hard link. Inode cũng có thể được tái sử dụng sau khi đối tượng cũ bị xóa; nó không phải mã nhận diện vĩnh viễn cho một tài liệu.

Các lớp như overlay, hệ thống tệp mạng hoặc môi trường ảo có thể làm việc diễn giải phức tạp hơn. Trong lab, ta dùng các tệp thường nằm trong cùng một thư mục để giảm yếu tố gây nhiễu.

### 2.3. Kích thước logic và dung lượng cấp phát

**Kích thước logic** là chiều dài nội dung tệp mà ứng dụng nhìn thấy, tính từ byte đầu tới điểm kết thúc tệp. **Dung lượng cấp phát** mô tả lượng lưu trữ được hệ thống tệp báo đã gắn với tệp, theo cách hạch toán của nó.

Hai giá trị không bắt buộc bằng nhau:

| Trường hợp | Vì sao có thể chênh lệch? |
|---|---|
| Tệp rất nhỏ | Đơn vị cấp phát và metadata có thể lớn hơn nội dung |
| Sparse file | Có vùng logic không cần cấp phát dữ liệu thông thường |
| Tệp được nén | Dữ liệu lưu trữ có thể nhỏ hơn dữ liệu logic |
| Tệp chia sẻ extent | Một vùng lưu trữ có thể được tham chiếu từ nhiều tệp |
| Cấp phát trì hoãn hoặc dự trữ | Số liệu còn phụ thuộc trạng thái và cách báo cáo |

Do đó, câu “tệp này chiếm bao nhiêu chỗ?” phải được làm rõ: chiều dài logic, lượng được hạch toán cho tệp, lượng riêng có thể thu hồi khi xóa hay tác động đến dung lượng trống của cả hệ thống tệp?

## 3. Sparse file: có vùng logic nhưng không lưu đầy đủ các byte 0

### 3.1. Hole là gì?

Một sparse file có các vùng trống, thường gọi là **hole**, nằm trong phạm vi kích thước logic của tệp. Khi đọc vùng này qua giao diện tệp bình thường, ứng dụng nhận byte 0, không nhận dữ liệu cũ ngẫu nhiên trên ổ.

Ví dụ khái niệm:

```text
Không gian logic của một tệp 16 MiB

0                                                        16 MiB
|--- dữ liệu A ---|........ vùng hole ........|-- dữ liệu B --|

Dữ liệu được cấp phát:
A và B cùng cấu trúc quản lý cần thiết

Ứng dụng đọc:
A, một chuỗi byte 0, rồi B
```

Một cách hình thành hole là ứng dụng đặt vị trí ghi ra xa cuối tệp rồi ghi dữ liệu; khoảng giữa đọc ra byte 0. Riêng việc di chuyển vị trí bằng seek không tự làm tăng kích thước tệp nếu chưa có hành động thay đổi kích thước hoặc ghi phù hợp. [Tài liệu lseek](https://man7.org/linux/man-pages/man2/lseek.2.html)

### 3.2. Byte 0 không đồng nghĩa hole

Hai tệp có thể đọc ra đúng cùng chuỗi byte nhưng có cách cấp phát khác nhau:

```text
Tệp A: một dãy byte 0 được lưu trong vùng đã cấp phát
Tệp B: một vùng hole đọc ra đúng dãy byte 0 đó
```

Ứng dụng so sánh nội dung có thể thấy chúng bằng nhau. Mã băm có thể giống nhau. Tuy nhiên, dung lượng cấp phát hoặc cách extent được tổ chức có thể khác.

Vì vậy:

- Đọc ra nhiều byte 0 không chứng minh tệp là sparse.
- Mã băm không mô tả bản đồ hole.
- Bản sao có nội dung đúng chưa chắc giữ được cách cấp phát tiết kiệm.
- Một công cụ có thể tái tạo hole từ dãy byte 0 đủ dài, nhưng phải theo khả năng và tùy chọn của công cụ.

Hole cũng không phải dữ liệu “không xác định”. Trong phạm vi tệp, nó có giá trị đọc được là byte 0 theo ngữ nghĩa liên quan.

### 3.3. Tạo sparse khác với dự trữ dung lượng

`truncate` có thể kéo dài tệp; phần tăng thêm có thể là vùng sparse đọc ra 0. Nếu dùng nó để thu nhỏ một tệp đã có, phần dữ liệu nằm ngoài kích thước mới bị mất. [Tài liệu truncate](https://man7.org/linux/man-pages/man1/truncate.1.html)

Ngược lại, một thao tác cấp phát trước có mục tiêu dự trữ không gian cho việc ghi về sau. Linux có các giao diện `fallocate` với nhiều chế độ, bao gồm cấp phát, bỏ cấp phát vùng hoặc tách chia sẻ, tùy hỗ trợ. [Tài liệu fallocate](https://man7.org/linux/man-pages/man2/fallocate.2.html)

Không đánh đồng hai mục tiêu:

| Mục tiêu | Điều cần đạt |
|---|---|
| Tạo tệp logic lớn nhưng ban đầu ít dữ liệu | Có thể tận dụng sparse |
| Bảo đảm đã dự trữ không gian cho phần ghi sau | Cần cơ chế cấp phát/dự trữ phù hợp |
| Xóa dữ liệu ở một vùng và biến thành hole | Là thao tác làm thay đổi dữ liệu, cần được cho phép |
| Chỉ phát hiện tệp có hole | Dùng quan sát, không sửa tệp |

Bài này chỉ dùng `truncate` trên một tên mới trong lab. Không chạy lệnh truncate hoặc punch-hole trên ảnh máy ảo, cơ sở dữ liệu, log hoặc tệp đang sử dụng để “tối ưu” nếu chưa có quy trình ứng dụng tương ứng.

### 3.4. Sparse không làm dung lượng tương lai miễn phí

Một tệp logic 100 GiB có thể ban đầu chỉ cấp phát vài MiB. Nếu ứng dụng ghi dữ liệu vào các vùng hole, nhu cầu dung lượng sẽ tăng.

Tạo tệp sparse lớn không có nghĩa đã giữ sẵn đủ chỗ để ghi toàn bộ về sau. Một tác vụ vẫn có thể hết dung lượng hoặc chạm quota trong lúc điền dữ liệu.

Điều này quan trọng với tệp ảnh đĩa, tệp thử nghiệm và vùng lưu trữ được cấp phát mỏng. Người quản trị phải theo dõi cả nhu cầu tiềm năng, dung lượng đang dùng và khoảng trống phục vụ tăng trưởng.

### 3.5. Cách nhận diện ban đầu

Với tệp đã được phép quan sát:

```bash
ls -lh -- ten-tep
du -B1 -- ten-tep
du -B1 --apparent-size -- ten-tep
stat -c 'size=%s blocks=%b block_unit=%B name=%n' -- ten-tep
```

`du` mặc định ước lượng dung lượng sử dụng; `--apparent-size` chuyển sang kích thước biểu kiến. Với GNU `stat`, `%s` là kích thước byte, `%b` là số khối được báo cấp phát và `%B` là số byte ứng với mỗi khối trong trường `%b`. [Tài liệu du](https://man7.org/linux/man-pages/man1/du.1.html), [tài liệu stat](https://man7.org/linux/man-pages/man1/stat.1.html)

Nếu lượng được cấp phát nhỏ hơn nhiều so với kích thước logic trong một hệ thống tệp thông thường hỗ trợ sparse, đây là dấu hiệu đáng xem xét. Nó chưa phải bằng chứng duy nhất phân biệt sparse với nén hoặc cách hạch toán đặc biệt.

Dùng đơn vị rõ ràng khi so số. `ls -h` và `du -h` làm tròn để dễ đọc, không thích hợp cho phép tính byte chính xác.

## 4. Hard link: nhiều tên, cùng một đối tượng tệp

### 4.1. Không có “bản gốc” và “bản sao” ở mức liên kết

Giả sử hai tên cùng trỏ tới một tệp:

```text
alpha.txt ──┐
            ├── cùng đối tượng tệp ── dữ liệu
beta.txt  ──┘
```

Hard link mới chỉ thêm một tên. Hai tên có thể được dùng để thao tác với cùng tệp, cùng quyền và chủ sở hữu. Không có dấu hiệu bên trong quan hệ hard link nói tên nào là tên gốc ưu tiên hơn. [Tài liệu link](https://man7.org/linux/man-pages/man2/link.2.html)

Ví dụ trên tệp mới trong lab:

```bash
ln -- alpha.txt beta.txt
```

Đích phải chưa tồn tại và hệ thống phải cho phép thao tác. Không thêm tùy chọn ép thay thế chỉ để làm ví dụ chạy được.

### 4.2. Ghi vào một tên có thể thay đổi nội dung thấy qua tên kia

Nếu ứng dụng mở chính đối tượng hiện có và sửa nội dung tại chỗ qua `alpha.txt`, đọc `beta.txt` sẽ thấy thay đổi. Đây không phải cơ chế copy-on-write: không có hai phiên bản nội dung độc lập để hệ thống phải giữ riêng.

Tương tự, thay mode qua một tên thay đổi mode của cùng đối tượng mà tên kia tham chiếu. Không dùng hard link khi yêu cầu là hai tài liệu có thể được chỉnh sửa và phân quyền độc lập.

Tên nằm trong các thư mục khác nhau vẫn có thể dẫn tới cùng tệp. Quyền đi qua từng chuỗi đường dẫn và quyền sửa/xóa tên trong thư mục cần được kiểm tra riêng với quyền truy cập đối tượng tệp.

### 4.3. Số liên kết đếm tên, không đếm bản sao dữ liệu

Với một tệp thường đơn giản ban đầu có một tên, tạo thêm hard link làm số liên kết tăng. Quan sát bằng:

```bash
stat -c 'dev=%d inode=%i links=%h name=%n' -- alpha.txt beta.txt
```

Trong ví dụ hai tên, kết quả mong đợi là cùng hệ thống tệp và inode, số liên kết cùng là `2`. Số inode cụ thể tùy máy.

Không dùng số liên kết của thư mục để áp dụng máy móc cách diễn giải tệp thường. Bài này không tạo hard link tới thư mục.

### 4.4. Xóa một tên chưa chắc xóa dữ liệu

Nếu `alpha.txt` và `beta.txt` là hai hard link, xóa `alpha.txt` chỉ bỏ tên đó. `beta.txt` vẫn truy cập được cùng tệp. Không cần tên đã xóa làm “đường gốc” để tên còn lại tồn tại.

Khi tên cuối cùng bị xóa, các tiến trình còn giữ tệp mở vẫn có thể giữ đối tượng sống tới khi tham chiếu mở tương ứng được giải phóng. Vì vậy, xóa tên chưa chắc lập tức làm dung lượng trống tăng. [Tài liệu unlink](https://man7.org/linux/man-pages/man2/unlink.2.html)

Điều này không có nghĩa mọi trường hợp xóa không giảm dung lượng đều là hard link. Snapshot, reflink, tệp đang mở và các cơ chế hạch toán khác cũng có thể liên quan.

### 4.5. Giới hạn về nơi tạo hard link

Hard link không đi qua ranh giới hệ thống tệp. Trên Linux, đi qua các mount khác nhau cũng có thể bị từ chối ngay cả khi bên dưới là cùng hệ thống tệp. Cùng một giá trị thiết bị quan sát được chưa đủ để bảo đảm một lệnh liên kết qua hai đường mount sẽ thành công.

Ngoài ra còn có quyền thư mục, quyền bảo vệ hard link, hệ thống tệp chỉ đọc và khả năng hỗ trợ của hệ thống tệp. Không tắt cơ chế bảo vệ chỉ vì liên kết tới một tệp của tài khoản khác bị từ chối.

Trong lab, nguồn và đích là tệp do chính người học tạo, trong cùng một thư mục, giúp tập trung vào ngữ nghĩa thay vì thay đổi chính sách hệ thống.

### 4.6. Hard link khác symlink

| Đặc điểm | Hard link tới tệp thường | Symlink |
|---|---|---|
| Nội dung quan hệ | Một tên khác của cùng đối tượng | Một đối tượng lưu đường dẫn để phân giải |
| Khi một tên hard link bị xóa | Tên còn lại vẫn chỉ cùng tệp | Symlink phụ thuộc đường dẫn mà nó lưu |
| Quyền/metadata tệp dữ liệu | Dùng chung đối tượng | Symlink và tệp đích là đối tượng khác nhau |
| Vượt hệ thống tệp | Không tạo được theo cách hard link thông thường | Có thể lưu đường dẫn sang nơi khác |
| Đường dẫn đích không tồn tại | Không tạo hard link thường tới một đối tượng không tồn tại | Có thể tạo symlink treo |

Bài thực hành không dùng symlink làm nguồn để tránh thêm câu hỏi công cụ có theo symlink hay không. Khi chẩn đoán ngoài thực tế, phải xác định kiểu đối tượng trước khi diễn giải inode và link count.

## 5. Copy-on-write: chia sẻ trước, giữ riêng thay đổi khi ghi

### 5.1. CoW là một nguyên lý, reflink là một ứng dụng

**Copy-on-write**, viết tắt CoW, là cách cho phép các đối tượng chia sẻ một phần tài nguyên ban đầu, rồi tạo vùng riêng khi cần thay đổi để bảo toàn nội dung của bên còn lại.

Trong phạm vi bài này, ta tập trung vào **reflink của tệp**: hai tệp có metadata và danh tính riêng, nhưng một số dữ liệu có thể được hệ thống tệp cho dùng chung.

```text
Tên A → tệp A ──┐
                ├── vùng dữ liệu đang chia sẻ
Tên B → tệp B ──┘

Ghi vào một vùng của B:

Tên A → tệp A ───── vùng dữ liệu cũ
Tên B → tệp B ───── vùng mới cho phần thay đổi
                 └─ các vùng chưa đổi vẫn có thể chia sẻ
```

Khác biệt cốt lõi với hard link là **hai đối tượng tệp độc lập**. Hệ thống tệp phải giữ thay đổi nội dung riêng cho tệp được ghi, không để việc ghi thông thường vào một tệp đổi nội dung của tệp kia qua quan hệ reflink. [Tài liệu reflink của Btrfs](https://btrfs.readthedocs.io/en/latest/Reflink.html)

### 5.2. Reflink không phải sao chép mọi byte ngay lập tức

Một reflink có thể được tạo nhanh vì không phải đọc và ghi lại toàn bộ dữ liệu như một bản sao đầy đủ. Nhưng nó vẫn cần metadata, các kiểm tra và khả năng hỗ trợ của hệ thống tệp.

“Copy nhanh” không tự chứng minh đã dùng reflink. Tệp nhỏ, dữ liệu trong cache, lưu trữ nhanh hoặc sparse đều có thể làm thời gian sao chép ngắn.

Muốn yêu cầu reflink, dùng tùy chọn rõ ràng và kiểm tra kết quả. Không dựa vào thời gian chạy hoặc việc hai tệp có cùng mã băm.

### 5.3. Ghi nhỏ vẫn có thể cần cấp phát thêm

Sau khi reflink, ghi đè một vùng đã tồn tại trong tệp có thể cần dung lượng mới dù kích thước logic không tăng. Hệ thống cần giữ phiên bản dữ liệu trước cho tệp còn lại.

Lượng cấp phát không nhất thiết bằng đúng số byte ứng dụng đã đổi. Nó chịu ảnh hưởng đơn vị cấp phát, extent, nén, metadata và cách hệ thống tệp triển khai.

Do đó, không thể lập kế hoạch dung lượng bằng giả định “mỗi clone không tốn thêm chỗ mãi mãi”. Cần dự phòng cho dữ liệu tách dần khi các bản được chỉnh sửa.

Giao diện clone của Linux mô tả việc chia sẻ dữ liệu giữa các tệp và nghĩa vụ giữ thay đổi riêng khi ghi. Các tệp phải thỏa điều kiện của hệ thống tệp và giao diện được dùng. [Tài liệu FICLONE/FICLONERANGE](https://man7.org/linux/man-pages/man2/ioctl_ficlone.2.html)

### 5.4. Metadata riêng không có nghĩa được sao chép giống hệt

Hai tệp reflink có danh tính riêng, nhưng nội dung mode, thời gian hoặc thuộc tính ban đầu ở đích còn phụ thuộc công cụ và tùy chọn sao chép. `cp --reflink` không tự thay thế mọi tùy chọn bảo toàn metadata.

Ví dụ, hai tệp mới có mode giống nhau có thể chỉ vì công cụ sao chép áp dụng cùng chính sách. Điều quan trọng là thay metadata của một tệp không phải thao tác thay metadata của cùng inode như hard link.

Khi sao chép phục vụ khôi phục hệ thống, cần xét riêng ACL, xattr, chủ sở hữu, thời gian, liên kết và quyền của tài khoản thực hiện. Không đánh giá việc bảo toàn chỉ bằng nội dung byte.

### 5.5. Khả năng hỗ trợ phụ thuộc môi trường

Không có bảo đảm reflink thành công chỉ vì đang dùng Linux hoặc Ubuntu. Cần xét:

- Loại và tính năng của hệ thống tệp.
- Cấu hình đã dùng khi tạo hệ thống tệp.
- Kernel và công cụ.
- Quan hệ giữa nguồn và đích.
- Thuộc tính hoặc điều kiện đặc biệt của hai tệp.
- Lớp mạng, lớp ảo hoặc mount có liên quan.

Btrfs và XFS có cơ chế reflink trong các cấu hình phù hợp, nhưng một tên loại hệ thống tệp không thay thế phép kiểm tra khả năng thực tế. Với XFS, `xfs_info` có thể hiển thị thông tin như `reflink=1` của hệ thống tệp đang xem; đây là dữ kiện cấu hình, vẫn cần đối chiếu thao tác cụ thể. [Tài liệu xfs_info](https://man7.org/linux/man-pages/man8/xfs_info.8.html)

Không format hoặc chuyển đổi hệ thống tệp chỉ để làm phần reflink của bài lab thành công. Nếu môi trường không hỗ trợ, ghi nhận đúng giới hạn là một kết quả học tập hợp lệ.

### 5.6. CoW, snapshot và dedup không đồng nghĩa

| Khái niệm | Câu hỏi nó trả lời |
|---|---|
| CoW | Làm thế nào giữ thay đổi riêng khi tài nguyên trước đó được chia sẻ? |
| Reflink | Có thể tạo tệp khác dùng chung dữ liệu theo ngữ nghĩa clone không? |
| Snapshot | Có một ảnh trạng thái của đối tượng/cây/volume ở phạm vi và thời điểm nào? |
| Deduplication | Có thể gom các vùng dữ liệu trùng để chia sẻ lưu trữ không? |
| Sparse | Có thể không cấp phát dữ liệu cho một số vùng logic đọc ra 0 không? |

Một snapshot có thể dùng CoW, nhưng `cp --reflink` một tệp không tự tạo snapshot nhất quán của cả ứng dụng có nhiều tệp.

Dedup có thể tạo chia sẻ sau khi phát hiện dữ liệu trùng, còn reflink tạo quan hệ chia sẻ trong thao tác clone. Có thể có kết quả chia sẻ ở tầng dữ liệu mà hai chương trình người dùng được gọi rất khác nhau.

Sparse cũng không phải CoW: hole không cần một bản dữ liệu bên khác để duy trì giá trị đọc ra 0.

### 5.7. Reflink không phải bản sao lưu độc lập

Hai tệp reflink độc lập về thao tác nội dung thông thường, nhưng vẫn có thể dùng chung lưu trữ bên dưới và cùng nằm trên một thiết bị hoặc hệ thống tệp. Sự cố lưu trữ hoặc lỗi ngoài ngữ nghĩa ghi tệp có thể tác động cả hai.

Một clone trong cùng hệ thống tệp không bảo vệ trước mất thiết bị, xóa cả cây, lỗi quản trị có quyền rộng hoặc những sự cố cùng phạm vi. Cần bản sao lưu với mức độc lập và quy trình phục hồi phù hợp.

Tương tự, một hard link thêm tên không tạo thêm bản dữ liệu. Sparse tiết kiệm cấp phát cũng không có mục tiêu sao lưu.

## 6. Bảng phân biệt ba cơ chế

| Câu hỏi | Sparse file | Hard link | Reflink dùng CoW |
|---|---|---|---|
| Đặc điểm chính | Có vùng hole trong không gian logic | Nhiều tên cho cùng tệp | Tệp riêng dùng chung một phần dữ liệu |
| Có bắt buộc thêm tên hoặc thêm tệp không? | Không | Thêm tên | Tạo hoặc áp dụng chia sẻ cho tệp đích |
| Danh tính inode trong ví dụ đơn giản | Một tệp bình thường | Hai tên cùng inode trong cùng hệ thống tệp | Hai tệp có inode khác nhau |
| Ghi vào một tên tác động ra sao? | Có thể cấp phát vùng từng là hole | Sửa cùng tệp mà tên khác cũng thấy | Nội dung thay đổi được giữ riêng cho tệp được ghi |
| Metadata quyền sở hữu | Không có quy tắc nhân bản riêng | Chung đối tượng | Riêng từng tệp, cách khởi tạo tùy công cụ |
| Giá trị đọc trong vùng tiết kiệm | Hole đọc ra 0 | Là nội dung của cùng tệp | Là dữ liệu được chia sẻ cho tới khi tách |
| Dung lượng có thể tăng khi ghi không tăng size? | Có, khi điền hole | Có tùy tệp, nhưng không vì tách bản | Có, khi cần giữ dữ liệu cũ cho tệp còn lại |
| Có phải bản sao lưu độc lập không? | Không | Không | Không |
| Có thể kết hợp với cơ chế khác không? | Có | Có | Có |

Ví dụ kết hợp: một sparse file có hai hard link và còn được reflink thành một tệp độc lập. Khi ấy:

- Hai hard link vẫn trỏ tới cùng tệp sparse nguồn.
- Tệp reflink có danh tính riêng.
- Các vùng có dữ liệu có thể chia sẻ theo khả năng hệ thống tệp.
- Hole vẫn cần được phân biệt với vùng dữ liệu chung.
- Ghi tại chỗ qua một hard link sửa nguồn; nội dung tệp reflink vẫn được giữ riêng theo ngữ nghĩa clone.

Vì vậy, không nên gắn nhãn một đường dẫn duy nhất là “loại hard link” rồi bỏ qua các đặc tính cấp phát của chính tệp đó.

## 7. Sao chép đúng mục tiêu

### 7.1. Tách yêu cầu nội dung, metadata và cách cấp phát

Một yêu cầu sao chép có thể gồm ba lớp:

1. **Nội dung:** chuỗi byte tại đích đúng với nguồn.
2. **Metadata và quan hệ tên:** quyền, thời gian, chủ sở hữu, ACL, xattr hoặc quan hệ hard link được giữ theo yêu cầu.
3. **Cách sử dụng lưu trữ:** sparse, reflink hoặc bản sao đầy đủ theo chính sách.

Kiểm tra mã băm chỉ hỗ trợ lớp nội dung. `stat` có thể giúp xem danh tính và metadata, nhưng không chứng minh mọi vùng dữ liệu có chia sẻ hay không.

Không dùng một từ “copy giống hệt” mà không xác định cần giống ở lớp nào.

### 7.2. Điều khiển sparse bằng cp

GNU `cp` có các chế độ `--sparse=auto`, `always` và `never`. Chúng điều khiển việc tạo sparse ở đích theo cách công cụ hỗ trợ. `always` có thể tìm các chuỗi 0 phù hợp để tạo vùng thưa; `never` không yêu cầu tạo vùng thưa bằng cơ chế đó. [Tài liệu cp](https://man7.org/linux/man-pages/man1/cp.1.html)

Nếu muốn tránh việc reflink làm lẫn mục tiêu thử nghiệm, ghi rõ cả hai nhóm tùy chọn:

```bash
cp --reflink=never --sparse=always -- source.img sparse-copy.img
cp --reflink=never --sparse=never -- source.img regular-copy.img
```

Chỉ dùng với tệp lab và các tên đích mới đã xác minh. Cách bố trí lưu trữ cuối cùng vẫn chịu ảnh hưởng hệ thống tệp như nén, dedup hoặc cấp phát trì hoãn; không coi tùy chọn cp là lệnh điều khiển trực tiếp mọi tầng thiết bị.

Các bản GNU cp cài trên các Ubuntu khác nhau có thể khác mặc định và tính năng. Xem `cp --help` và `cp --version` tại máy; khi mục tiêu cần rõ, viết rõ tùy chọn thay vì suy từ hành vi mặc định nhớ được.

### 7.3. Yêu cầu reflink thật sự

Ba chế độ cần phân biệt:

| Tùy chọn | Mục đích |
|---|---|
| `--reflink=always` | Yêu cầu clone/CoW; không thực hiện được thì báo thất bại |
| `--reflink=auto` | Thử clone/CoW và có thể dùng cách sao chép thông thường khi không thực hiện được |
| `--reflink=never` | Không yêu cầu clone/CoW bằng cơ chế reflink của cp |

Một lệnh `--reflink=auto` thành công chưa chứng minh đã có chia sẻ dữ liệu. Trong lab, dùng `always` khi câu hỏi là “môi trường có thực hiện được reflink này không?”.

`--reflink=never` không phải cam kết loại bỏ mọi dạng chia sẻ ở tầng bên dưới: hệ thống lưu trữ có thể có dedup, snapshot hoặc cơ chế riêng. Nó xác định lựa chọn của công cụ trong thao tác sao chép.

Nếu lệnh `always` thất bại, có thể có đích rỗng hoặc một đối tượng chưa đạt mục tiêu còn lại tùy tình huống. Kiểm tra trạng thái thực tế, không tiếp tục coi đích là clone thành công.

### 7.4. Giữ quan hệ hard link không giống tạo hard link tới nguồn

GNU `cp -a` bao gồm bảo toàn các quan hệ liên kết trong phạm vi nguồn được sao chép theo khả năng công cụ. Mục tiêu thường là tái tạo quan hệ các tên ở đích, không biến chúng thành hard link tới chính dữ liệu nguồn.

Ngược lại, `cp -l` dùng hard link thay cho sao chép nội dung đối với các tệp phù hợp. Dùng nhầm tùy chọn này có thể làm người quản trị tưởng có bản sao độc lập trong khi đang thao tác cùng đối tượng.

Phải đọc chính xác tùy chọn và phạm vi nguồn. Nếu hai tên hard link nằm ở hai phần không được xử lý cùng nhau, khả năng bảo toàn quan hệ khi sao chép hoặc phục hồi phải được kiểm chứng.

### 7.5. Sao lưu và truyền qua máy khác

Công cụ sao lưu có thể cần tùy chọn riêng để giữ sparse hoặc hard link. Ví dụ, rsync phân biệt `--sparse` với `--hard-links`; chế độ archive không tự bao gồm mọi tùy chọn bảo toàn quan hệ. [Tài liệu rsync](https://man7.org/linux/man-pages/man1/rsync.1.html)

Không suy ra truyền ít byte trên mạng đồng nghĩa đích dùng ít dung lượng. Nén luồng truyền, phát hiện delta, tạo hole và chia sẻ khối ở hệ thống tệp đích là các cơ chế khác nhau.

Reflink cục bộ không tự đi theo tệp qua SSH hoặc tệp nén. Muốn giữ cách sử dụng lưu trữ hoặc tái tạo nó sau khôi phục, cần quy trình được công cụ và đích hỗ trợ.

Đối với ứng dụng đang ghi, còn cần một bản dữ liệu nhất quán. Một phép clone một tệp không tự hoàn tất giao dịch của cơ sở dữ liệu, đồng bộ nhiều tệp hoặc chốt trạng thái của cả máy ảo.

## 8. Đo dung lượng mà không kết luận quá mức

### 8.1. ls, stat, du và df trả lời khác nhau

| Công cụ hoặc trường | Dữ kiện chính | Giới hạn cần nhớ |
|---|---|---|
| `ls -l` hoặc `stat %s` | Kích thước logic của tệp | Không phải lượng riêng chiếm trên thiết bị |
| `stat %b` và `%B` | Khối được báo cấp phát cho tệp | Không tự phân biệt riêng/chung trong mọi hệ thống |
| `du` | Ước lượng dung lượng theo các đối tượng được duyệt | Có quy tắc xử lý hard link; không là bộ đếm unique extent phổ quát |
| `du --apparent-size` | Kích thước biểu kiến theo phạm vi được duyệt | Có thể lớn hơn nhiều so với dung lượng đã cấp phát |
| `df` | Dung lượng hệ thống tệp | Chịu metadata, đối tượng ngoài phạm vi, tệp mở, snapshot và cơ chế hệ thống |

Không lấy tổng kích thước logic của hàng nghìn clone làm lượng dữ liệu vật lý duy nhất. Cũng không lấy dung lượng trống vừa giảm để chia đều cho số tệp và kết luận mỗi tệp có đúng từng đó byte riêng.

### 8.2. Hard link và phạm vi một lần chạy du

`du` có cơ chế tránh đếm lại một tệp có nhiều hard link trong một lượt duyệt thông thường. Tùy chọn `--count-links` yêu cầu đếm các lần liên kết theo cách công cụ mô tả.

Nếu chạy hai lệnh `du` riêng cho hai thư mục, mỗi lệnh có phạm vi quan sát riêng. Cộng hai kết quả không luôn có nghĩa đã loại bỏ phần trùng hard link giữa hai cây.

Ngay cả khi xử lý hard link đúng, điều đó chưa giải quyết chia sẻ extent giữa các inode khác nhau. Hard link và reflink cần hai cách diễn giải khác nhau.

### 8.3. Chia sẻ khối cần công cụ hiểu hệ thống tệp

Trên Btrfs, `btrfs filesystem du` có thể báo tổng dữ liệu, phần riêng và phần chia sẻ theo tập được xét. Không được cộng đơn giản mọi số “shared” của từng tệp rồi xem là tổng vật lý duy nhất. [Tài liệu btrfs filesystem du](https://btrfs.readthedocs.io/en/latest/btrfs-filesystem.html)

Công cụ dựa trên extent hoặc FIEMAP có thể cung cấp dữ kiện như shared, delayed allocation hoặc dữ liệu encoded. Những cờ này có giới hạn; không dùng địa chỉ extent để đọc/ghi trực tiếp vào thiết bị đang mount. [Tài liệu FIEMAP](https://docs.kernel.org/filesystems/fiemap.html)

Nếu không có công cụ chuyên biệt, vẫn có thể giải thích đúng ngữ nghĩa từ thao tác đã yêu cầu và kết quả. Chỉ cần giới hạn kết luận: “clone được hệ thống chấp nhận” khác với “đã tính chính xác số byte vật lý tiết kiệm”.

### 8.4. Xóa một tên không cam kết thu hồi một lượng cố định

Dung lượng sau xóa còn phụ thuộc:

- Còn hard link nào không.
- Có tiến trình giữ tệp mở không.
- Vùng dữ liệu có được tệp reflink hoặc snapshot khác tham chiếu không.
- Có thay đổi metadata hoặc dọn dẹp trì hoãn không.
- Công cụ đang đo dung lượng nào.

Do đó, phép đo “xóa tệp 20 GiB mà df không tăng đúng 20 GiB” chưa đủ để kết luận hệ thống tệp bị hỏng. Bắt đầu bằng quan hệ đối tượng và phạm vi đo trước khi sửa chữa.

## 9. Thực hành có kiểm soát trên Ubuntu

### 9.1. Thiết kế và điều kiện

Lab dùng một thư mục mới trong thư mục cá nhân. Tất cả tên nguồn và đích là tệp mới của bài thực hành, không dùng ảnh đĩa hoặc dữ liệu thật.

Cần:

- Tài khoản thường có quyền tạo tệp trong thư mục cá nhân.
- Các công cụ `mktemp`, `stat`, `du`, `truncate`, `ln`, `cp` và `dd`.
- Một ít dung lượng trống, tối thiểu đủ cho các tệp lab vài chục MiB cùng metadata.
- Cùng một phiên Bash để giữ các biến.
- Nếu muốn làm phần reflink, hệ thống tệp hiện tại phải hỗ trợ thao tác tương ứng.

Không dùng sudo. Không chạy bất kỳ lệnh `dd` nào trong bài với `of=/dev/...`. Mọi đối số `of=` đều chỉ tới một tệp mới hoặc tệp lab đã được chỉ rõ.

Làm từng nhóm lệnh, đọc kết quả rồi mới chuyển bước. Nếu lệnh báo lỗi, dừng nhánh đó, không bỏ qua lỗi và không lặp bằng quyền cao hơn.

### 9.2. Tạo một vùng lab mới

```bash
lab=$(mktemp -d "$HOME/sparse-link-cow.XXXXXX")
printf 'Thu muc lab: %s\n' "$lab"
ls -ld -- "$lab"
```

Chỉ tiếp tục nếu lệnh thành công và đường trả về là thư mục mới đúng mẫu dưới thư mục cá nhân. Không gán lại `lab` thành một thư mục đã có dữ liệu để thử nhanh.

Xem môi trường:

```bash
findmnt --target "$lab" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -h -- "$lab"
cp --version
stat --version
```

Ghi lại loại hệ thống tệp và phiên bản công cụ. Không suy rằng reflink chắc chắn được hỗ trợ chỉ từ tên hệ thống tệp. Nếu `findmnt` không hoạt động trong môi trường hiện tại, cần xác định giới hạn quan sát trước khi kết luận.

Tạo ba thư mục con mới:

```bash
mkdir -- "$lab/sparse" "$lab/links" "$lab/cow"
```

Dùng `mkdir` không có `-p` để việc một tên con bất ngờ đã tồn tại trở thành dấu hiệu cần xem lại.

## 10. Lab A — Kích thước logic khác dung lượng cấp phát

### 10.1. Tạo tệp logic 32 MiB

Đặt một tên chưa tồn tại:

```bash
sparse_file="$lab/sparse/hole-demo.img"
truncate -s 32M -- "$sparse_file"
```

Trong GNU truncate, `32M` ở ví dụ tương ứng 32 MiB, tức 33.554.432 byte. Không dùng kích thước quá lớn: mục tiêu là quan sát, không thử giới hạn dung lượng máy.

Xem ba nhóm số liệu:

```bash
stat -c 'size=%s blocks=%b block_unit=%B name=%n' -- "$sparse_file"
du -B1 -- "$sparse_file"
du -B1 --apparent-size -- "$sparse_file"
```

Kỳ vọng trên hệ thống tệp hỗ trợ sparse là kích thước logic đúng 33.554.432 byte, trong khi số liệu cấp phát ban đầu nhỏ hơn nhiều. Không yêu cầu một giá trị `blocks` cụ thể giống nhau trên mọi máy.

Nếu cấp phát không nhỏ như dự kiến, ghi lại loại hệ thống tệp, công cụ và đầu ra. Đừng xóa tệp hệ thống hoặc đổi cấu hình lưu trữ để ép đạt một con số.

### 10.2. Đọc một đoạn trong vùng hole

```bash
od -An -tx1 -j 1048576 -N 16 -- "$sparse_file"
```

Đoạn 16 byte ở offset 1 MiB dự kiến đọc ra `00`. Đây là kiểm tra nhỏ, không in toàn bộ 32 MiB lên terminal.

Đầu ra byte 0 phù hợp với ngữ nghĩa hole, nhưng riêng phép đọc này không chứng minh vùng đó không được cấp phát. Cần phối hợp với cách tệp được tạo và số liệu dung lượng.

### 10.3. Ghi một ít dữ liệu mà không truncate toàn tệp

Ghi dấu nhận biết ở đầu tệp:

```bash
printf 'LAB' | dd of="$sparse_file" bs=1 seek=0 conv=notrunc status=none
```

Lệnh chỉ nhắm vào tệp lab đã tạo. `conv=notrunc` giữ nguyên phần còn lại thay vì cắt tệp về phần ghi mới. Đối số seek được tính theo đơn vị khối đầu ra; ở đây `bs=1` làm nó tương ứng byte. [Tài liệu dd](https://man7.org/linux/man-pages/man1/dd.1.html)

Xem lại:

```bash
od -An -tc -N 3 -- "$sparse_file"
stat -c 'size=%s blocks=%b block_unit=%B name=%n' -- "$sparse_file"
du -B1 -- "$sparse_file"
```

Kích thước logic vẫn là 32 MiB. Cấp phát có thể tăng theo đơn vị hệ thống tệp dù chỉ ghi ba byte. Không lấy số byte ghi làm số byte thiết bị phải cấp phát chính xác.

### 10.4. Sao chép theo hai mục tiêu cấp phát

Tạo hai đích mới:

```bash
cp --reflink=never --sparse=always -- \
  "$sparse_file" "$lab/sparse/sparse-copy.img"
```

Sau khi lệnh thành công:

```bash
cp --reflink=never --sparse=never -- \
  "$sparse_file" "$lab/sparse/regular-copy.img"
```

So nội dung từng bản:

```bash
cmp -- "$sparse_file" "$lab/sparse/sparse-copy.img"
cmp -- "$sparse_file" "$lab/sparse/regular-copy.img"
```

`cmp` không in khác biệt khi nội dung bằng nhau và thành công. Nếu có lỗi đọc hoặc nội dung khác, ghi nhận; đừng chỉ nhìn terminal ít chữ để coi là đạt.

Đọc kích thước và cấp phát:

```bash
stat -c 'size=%s blocks=%b block_unit=%B name=%n' -- \
  "$sparse_file" \
  "$lab/sparse/sparse-copy.img" \
  "$lab/sparse/regular-copy.img"

du -B1 -- \
  "$sparse_file" \
  "$lab/sparse/sparse-copy.img" \
  "$lab/sparse/regular-copy.img"
```

Kỳ vọng trên một hệ thống tệp thông thường không có nén/dedup gây nhiễu là bản yêu cầu sparse cấp phát ít hơn bản sao không yêu cầu sparse. Cả hai vẫn có cùng nội dung logic.

Nếu môi trường không cho thấy chênh lệch rõ, kết luận đúng là phép đo chịu ảnh hưởng cấu hình và cách báo cáo. Không được thay dữ liệu thực nghiệm bằng số dự đoán.

### 10.5. Điều đã chứng minh và điều chưa chứng minh

Sau lab A, cần giải thích được:

- Tệp logic lớn chưa chắc đã dùng tương ứng từng đó lưu trữ.
- Hole đọc ra byte 0.
- Ghi vào hole có thể tăng cấp phát mà không tăng kích thước.
- Bản sao có nội dung đúng có thể có cách cấp phát khác.
- Mã băm hoặc cmp không phải công cụ chứng minh bản đồ hole.

Lab chưa đánh giá dung lượng thực của cả thiết bị, độ bền dữ liệu, hiệu năng máy ảo hoặc tính phù hợp của một tệp để làm swap. Không dùng tệp vừa tạo cho các vai trò đó.

## 11. Lab B — Hai tên cùng một tệp

### 11.1. Tạo tệp và hard link

```bash
a="$lab/links/name-a.txt"
b="$lab/links/name-b.txt"

printf 'Noi dung ban dau\n' > "$a"
ln -- "$a" "$b"
```

Lệnh `ln` thông thường tạo hard link; `-s` mới chọn symlink. Trong lab không dùng tùy chọn ép xóa đích. [Tài liệu ln](https://man7.org/linux/man-pages/man1/ln.1.html)

Xem:

```bash
stat -c 'dev=%d inode=%i links=%h mode=%a name=%n' -- "$a" "$b"
```

Kỳ vọng:

- Cùng giá trị thiết bị hệ thống tệp.
- Cùng inode.
- Link count là `2` trong cấu trúc lab này.
- Cùng mode của chính đối tượng tệp.

Không yêu cầu số inode bằng một con số mẫu; số cụ thể không có ý nghĩa học tập.

### 11.2. Ghi tại chỗ qua một tên

```bash
printf 'Dong them qua A\n' >> "$a"
cat -- "$b"
```

Tên B nhìn thấy dòng mới vì thao tác append tác động vào cùng tệp. Đây là phép thử ghi vào đối tượng hiện có, không thay một tên bằng một tệp mới.

Có thể xem kích thước và inode lại để giữ chuỗi bằng chứng:

```bash
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$a" "$b"
```

### 11.3. Thay mode cũng tác động cùng đối tượng

Chỉ với hai tệp lab này:

```bash
chmod 0640 -- "$a"
stat -c 'mode=%a inode=%i name=%n' -- "$a" "$b"
```

Cả hai tên thể hiện cùng mode. Phép thử giúp tránh nhầm rằng hard link tạo một bộ quyền riêng cho mỗi tên.

Quyền truy cập qua từng thư mục cha vẫn có thể khác trong một cấu trúc phức tạp hơn. Trong lab, chúng cùng nằm trong một thư mục riêng để tập trung vào metadata của tệp.

### 11.4. Xóa một tên

Xác nhận biến `a` vẫn là `name-a.txt` trong thư mục lab, rồi:

```bash
rm -- "$a"
cat -- "$b"
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$b"
```

B vẫn đọc được và link count dự kiến trở về `1`. Xóa A không làm B thành một symlink treo.

Không cần lập tức xóa B. Giữ nó để quan sát bài tiếp theo hoặc dọn cuối lab bằng tên cụ thể.

### 11.5. Tạo cặp khác để thử thay tên bằng tệp mới

Tạo các tên mới, tách khỏi ví dụ vừa xóa:

```bash
old="$lab/links/original-name.txt"
alias="$lab/links/second-name.txt"
replacement="$lab/links/replacement.txt"

printf 'Du lieu cu\n' > "$old"
ln -- "$old" "$alias"
printf 'Du lieu moi\n' > "$replacement"

stat -c 'dev=%d inode=%i links=%h name=%n' -- \
  "$old" "$alias" "$replacement"
```

Xác nhận tệp replacement là đối tượng khác. Trong lab này, thay đường tên cũ bằng tệp mới bằng thao tác rename trong cùng thư mục:

```bash
mv -T -- "$replacement" "$old"
```

Đây là bước có chủ đích thay thế **tên lab đã chỉ định**. Không dùng với đường dẫn dữ liệu thật.

Xem lại:

```bash
cat -- "$old"
cat -- "$alias"
stat -c 'dev=%d inode=%i links=%h name=%n' -- "$old" "$alias"
```

Kỳ vọng hai tên giờ chỉ hai đối tượng khác nhau: `old` có dữ liệu mới, `alias` vẫn chỉ tệp dữ liệu cũ. Quan hệ hard link ban đầu không buộc một thao tác thay tên phải sửa nội dung của tệp cũ. Giao diện rename thay một tên không làm các hard link khác của đối tượng cũ tự chuyển sang đối tượng mới. [Tài liệu rename](https://man7.org/linux/man-pages/man2/rename.2.html)

Đây là lý do một số trình soạn thảo hoặc ứng dụng “lưu an toàn” có thể cho kết quả khác append tại chỗ: chúng có thể ghi một tệp mới rồi thay thế tên. Muốn biết hành vi thật, kiểm tra ứng dụng và inode trước/sau, không suy từ từ “Save”.

## 12. Lab C — Reflink nếu môi trường hỗ trợ

### 12.1. Chuẩn bị dữ liệu nhỏ khó nhầm với tệp toàn 0

Tạo tệp 4 MiB từ nguồn ngẫu nhiên của hệ thống, chỉ trong lab:

```bash
cow_src="$lab/cow/source.bin"
cow_dst="$lab/cow/clone.bin"

dd if=/dev/urandom of="$cow_src" bs=1M count=4 status=none
```

`if=/dev/urandom` là nguồn đọc; `of` phải là đường tệp trong lab đã xác minh. Không đảo hai đối số.

Dữ liệu ngẫu nhiên giúp giảm nhầm lẫn với một tệp toàn 0 dễ trở thành sparse hoặc nén rất mạnh. Nó không phải yêu cầu tạo khóa mật mã và cũng không kiểm thử độ ngẫu nhiên của hệ thống.

### 12.2. Yêu cầu clone rõ ràng

```bash
cp --reflink=always -- "$cow_src" "$cow_dst"
```

Có hai nhánh:

- **Thành công:** tiếp tục các phép quan sát bên dưới.
- **Thất bại:** ghi thông báo, loại hệ thống tệp và phiên bản công cụ; dừng lab C. Không đổi sang `auto` rồi vẫn báo “đã tạo reflink”.

Một lỗi không hỗ trợ không phải lỗi học tập. Nó cho thấy môi trường hoặc cặp đối tượng này chưa thỏa điều kiện.

Nếu có tệp `clone.bin` còn lại sau lỗi, không coi nó là clone đạt yêu cầu. Chỉ xử lý nó như một đối tượng lab cần kiểm tra và dọn bằng tên cụ thể khi không còn dùng.

### 12.3. Xem danh tính và nội dung

Chỉ khi lệnh clone thành công:

```bash
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$cow_src" "$cow_dst"
cmp -- "$cow_src" "$cow_dst"
sha256sum -- "$cow_src" "$cow_dst"
```

Kỳ vọng hai tệp thường có inode khác nhau, link count mỗi tệp là `1` trong lab và nội dung ban đầu bằng nhau.

Inode khác nhau phân biệt với cặp hard link trong lab, nhưng không tự chứng minh chia sẻ extent: một bản sao thông thường cũng có inode khác. Dữ kiện về yêu cầu reflink còn đến từ việc `--reflink=always` đã thành công và môi trường đáp ứng cơ chế đó.

Ghi lại mã băm nguồn trước khi sửa clone:

```bash
source_hash_before=$(sha256sum -- "$cow_src")
printf '%s\n' "$source_hash_before"
```

Biến này là ghi chép trong phiên, không phải bản sao lưu nguồn. Tệp nguồn không được tiến trình khác chỉnh sửa trong lúc thử.

### 12.4. Ghi đè nội dung clone mà không thay tệp

Dùng lệnh ghi tại chỗ vào đúng clone:

```bash
printf 'COW' | dd of="$cow_dst" bs=1 seek=0 conv=notrunc status=none
```

Không dùng trình soạn thảo có thể thay tệp bằng rename cho phép thử này; mục tiêu là quan sát nội dung được tách theo ngữ nghĩa CoW của tệp hiện có.

Kiểm tra:

```bash
source_hash_after=$(sha256sum -- "$cow_src")

if [ "$source_hash_before" = "$source_hash_after" ]; then
  printf 'Noi dung nguon giu nguyen trong phep thu.\n'
else
  printf 'Nguon da thay doi: can dieu tra.\n'
fi

sha256sum -- "$cow_src" "$cow_dst"
stat -c 'dev=%d inode=%i links=%h size=%s name=%n' -- "$cow_src" "$cow_dst"
```

Nguồn phải giữ nguyên trong phép thử được kiểm soát. Clone được ghi dấu ở đầu, có thể có mã băm khác; kích thước vẫn giữ 4 MiB.

Về lý thuyết dữ liệu ngẫu nhiên ban đầu có thể đã chứa đúng dấu đang ghi. Nếu mã băm clone không đổi, không suy từ đó rằng cơ chế CoW thất bại. Phép thử cần tạo ra một thay đổi thực tế trước khi dùng khác biệt nội dung làm bằng chứng. Có thể xem vài byte đầu của hai tệp để xác định, rồi chọn một dấu khác trên tệp lab nếu cần.

### 12.5. Quan sát dung lượng với kết luận có giới hạn

```bash
du -B1 -- "$cow_src" "$cow_dst"
stat -c 'size=%s blocks=%b block_unit=%B name=%n' -- "$cow_src" "$cow_dst"
```

Các số này không nhất thiết cho biết lượng dữ liệu riêng của từng clone. Không đòi hỏi tổng `du` phải bằng kích thước nguồn cộng đúng ba byte vừa sửa.

Nếu máy đã có công cụ Btrfs và lab nằm trên Btrfs, có thể xem:

```bash
btrfs filesystem du --raw -- "$cow_src" "$cow_dst"
```

Chỉ dùng khi phiên bản công cụ hỗ trợ cú pháp và người học hiểu các cột được báo. Nếu thiếu công cụ hoặc bị hạn chế quyền, ghi nhận; không cài đặt hoặc thay hệ thống tệp chỉ vì phép đo tùy chọn này.

Không chạy defragment, dedup hoặc unshare để cố làm số liệu giống hình minh họa. Các thao tác đó có thể thay đổi cách cấp phát và không cần cho mục tiêu phân biệt ngữ nghĩa.

## 13. Dọn tệp lab bằng tên cụ thể

Chỉ dọn khi đã ghi lại kết quả cần giữ, không còn ứng dụng sử dụng các tệp lab và biến `lab` vẫn trỏ đúng thư mục mới đã tạo.

Xem lại:

```bash
printf 'Se don thu muc lab: %s\n' "$lab"
find "$lab" -maxdepth 2 -type f -print
```

Không dùng kết quả liệt kê này để tạo một lệnh xóa hàng loạt ngoài phạm vi đã biết. Các tệp lab không phải dữ liệu sao lưu cần giữ.

Nếu đã làm đầy đủ Lab A:

```bash
rm -- \
  "$lab/sparse/hole-demo.img" \
  "$lab/sparse/sparse-copy.img" \
  "$lab/sparse/regular-copy.img"
```

Nếu một bước trước chưa tạo được một đích, chỉ xóa các tên thực sự có và đã xác minh. Không thêm wildcard rộng để bỏ qua khác biệt trạng thái.

Sau Lab B, các tên dự kiến còn lại là:

```bash
rm -- \
  "$lab/links/name-b.txt" \
  "$lab/links/original-name.txt" \
  "$lab/links/second-name.txt"
```

`name-a.txt` đã bị xóa trong bài; `replacement.txt` đã được đổi tên nếu bước đó thành công. Nếu thấy trạng thái khác, đối chiếu những bước đã thực hiện, không đoán.

Với Lab C, chỉ xóa các tệp đã tạo và xác minh trong `cow`:

```bash
rm -- "$lab/cow/source.bin" "$lab/cow/clone.bin"
```

Nếu lab C dừng trước khi tạo clone, không cần cố tạo một clone để làm lệnh dọn đúng mẫu. Điều chỉnh danh sách bằng các tên đã biết thuộc bài.

Cuối cùng:

```bash
rmdir -- "$lab/sparse"
rmdir -- "$lab/links"
rmdir -- "$lab/cow"
rmdir -- "$lab"
```

`rmdir` từ chối thư mục chưa rỗng. Nếu còn nội dung ngoài dự kiến, dừng và kiểm tra; không chuyển sang xóa đệ quy để ép hoàn thành.

Dọn tệp không phải phép kiểm tra thu hồi dung lượng chính xác. Lab này không giữ tiến trình mở tệp và không tạo snapshot, nhưng hệ thống tệp vẫn có cách hạch toán và thời điểm cập nhật riêng.

## 14. Tình huống thực tế và cách chọn cơ chế

### 14.1. Tệp ảnh đĩa lớn nhưng ban đầu ít dữ liệu

Một ứng dụng cần một tệp có không gian logic lớn và tự điền dữ liệu theo nhu cầu. Sparse có thể phù hợp nếu ứng dụng và công cụ xử lý hỗ trợ.

Cần làm rõ:

- Tệp lớn về logic đến đâu?
- Dữ liệu thực tế có thể tăng đến mức nào?
- Có yêu cầu dự trữ không gian từ trước không?
- Công cụ sao lưu, chuyển tệp và khôi phục có giữ sparse không?
- Hệ thống tệp đích có hỗ trợ và còn đủ chỗ nếu sparse bị mở rộng không?

Không dùng sparse như cam kết dung lượng. Nếu tệp là định dạng ảnh máy ảo, cần đọc quy tắc của ứng dụng quản lý ảnh; không suy từ “raw file có hole” rằng mọi định dạng và thao tác đều giống nhau.

### 14.2. Nhiều tên cho cùng nội dung cố ý dùng chung

Hard link phù hợp khi muốn nhiều tên tham chiếu cùng tệp và chấp nhận rằng ghi tại chỗ qua một tên là sửa cùng đối tượng.

Ví dụ có thể là một cây dữ liệu được quản lý chặt, nơi các phiên bản lưu trữ dùng hard link cho những tệp không được sửa tại chỗ. Nhưng tính an toàn phụ thuộc vào quy trình cập nhật: nếu sửa trực tiếp dữ liệu chung, nhiều tên hoặc phiên bản đều có thể thay đổi.

Không giới thiệu hard link như một “bản backup miễn phí có thể sửa độc lập”. Nếu người dùng muốn sửa một bản riêng, tạo đối tượng độc lập theo cách sao chép phù hợp trước.

### 14.3. Tạo nhanh các bản có thể chỉnh sửa riêng

Reflink có thể phù hợp để tạo các bản tệp thử nghiệm riêng, bản làm việc hoặc clone cục bộ khi hệ thống tệp hỗ trợ.

Cần theo dõi mức thay đổi về sau, vì lợi ích dung lượng ban đầu giảm khi các bản tách dần. Đồng thời phải bảo vệ dung lượng metadata và dung lượng trống cần cho CoW.

Không đánh giá hiệu năng chỉ bằng thời gian clone ban đầu. Workload còn có lần ghi sau, mức phân mảnh, nén, kiểu truy cập và số lượng bản cần duy trì.

### 14.4. Phát hành nội dung không được thay đổi

Nếu yêu cầu là người đọc thấy một bản phát hành cố định, trước hết cần quy trình chốt phiên bản và kiểm soát bên có quyền ghi.

Hard link tới tệp vẫn đang sửa tại chỗ không đáp ứng yêu cầu đó. Reflink có thể tạo tệp độc lập về ghi thông thường, nhưng bản clone vẫn có thể bị sửa bởi người có quyền. Sparse không có vai trò ngăn thay đổi.

Không dùng một thuộc tính tiết kiệm dung lượng để thay thế mô hình quyền và quy trình phát hành.

### 14.5. Sao lưu dữ liệu có quan hệ phức tạp

Một bộ sao lưu có thể phải giữ nội dung, metadata, hard link và sparse cùng lúc. Khả năng khôi phục cần được kiểm tra trên đích thật.

Quy trình nên nêu rõ:

1. Dữ liệu có đang thay đổi không và cách lấy bản nhất quán.
2. Quan hệ nào cần giữ, quan hệ nào không cần.
3. Công cụ và tùy chọn được hỗ trợ ở nguồn/đích.
4. Dung lượng cần khi lưu và khi khôi phục.
5. Cách kiểm tra nội dung và metadata sau phục hồi.
6. Mức độc lập của bản sao trước sự cố thiết bị hoặc lỗi quản trị.

Nếu chỉ giữ nội dung byte mà mất sparse, dữ liệu vẫn có thể đúng nhưng tác vụ khôi phục hết dung lượng. Nếu mất quan hệ hard link, dữ liệu có thể bị nhân bản và hành vi cập nhật thay đổi. Nếu dựa vào reflink cục bộ làm bản sao duy nhất, chưa đạt mức độc lập trước mất hệ thống tệp.

## 15. Các nhầm lẫn thường gặp

| Nhận định | Vì sao cần sửa |
|---|---|
| “ls báo 50 GiB nên tệp chắc chắn dùng đúng 50 GiB trên ổ.” | Đó thường là kích thước logic, chưa xét sparse, nén và chia sẻ. |
| “Hai mã băm giống nhau nghĩa là hard link.” | Các bản sao và reflink cũng có thể có cùng nội dung. |
| “Inode giống nhau nghĩa là cùng tệp trên toàn máy.” | Phải xét hệ thống tệp và bối cảnh; số inode không duy nhất toàn cục. |
| “Hard link là một bản copy có quyền riêng.” | Các tên tham chiếu cùng đối tượng và metadata. |
| “Xóa tên gốc làm mọi hard link hỏng.” | Quan hệ không có một tên gốc đặc biệt. |
| “Ghi vào một hard link luôn giữ các tên cùng inode mãi mãi.” | Ứng dụng có thể thay một tên bằng tệp mới thay vì sửa tại chỗ. |
| “CoW làm thay đổi phản chiếu sang clone.” | Ngữ nghĩa CoW của clone giữ thay đổi riêng cho tệp được ghi. |
| “Clone không tăng size nên không cần thêm chỗ.” | Ghi đè vùng chia sẻ có thể phải cấp phát dữ liệu mới. |
| “cp thành công chứng minh có reflink.” | Chế độ có fallback có thể dùng sao chép thường. |
| “--reflink=never loại bỏ mọi chia sẻ tầng lưu trữ.” | Công cụ không điều khiển mọi cơ chế dedup/snapshot bên dưới. |
| “Hole là vùng đọc ra dữ liệu cũ của ổ.” | Qua giao diện tệp, hole trong phạm vi logic đọc ra byte 0. |
| “truncate lớn nghĩa là đã dự trữ đủ dung lượng.” | Tăng size sparse không đồng nghĩa dự trữ toàn bộ không gian. |
| “Tổng du của các clone là số byte vật lý duy nhất.” | Các inode có thể dùng chung extent; cần cách đo phù hợp. |
| “Sparse, hard link và CoW loại trừ nhau.” | Chúng có thể cùng xuất hiện trên tập dữ liệu. |

Một nhận định thiếu chính xác không nhất thiết làm dữ liệu sai ngay lập tức. Nó thường gây lỗi khi dung lượng tăng, công cụ thay đổi cách lưu hoặc quy trình cần khôi phục.

## 16. Bài tập tự phân tích

Các tình huống độc lập. Hãy viết kết luận có giới hạn và đề xuất phép kiểm tra tiếp theo trước khi đọc phần đáp án.

### Bài 1 — Kích thước 64 GiB, du chỉ vài MiB

Một tệp có `stat %s` bằng 64 GiB, dung lượng cấp phát được báo chỉ vài MiB. Ứng dụng nói sau này sẽ ghi gần như toàn bộ tệp.

**Câu hỏi:** Có thể kết luận đã dự trữ đủ 64 GiB không? Cần theo dõi những gì? Một khả năng giải thích chênh lệch là gì?

### Bài 2 — Hai tên có cùng nội dung

Hai tệp có mã SHA-256 bằng nhau. Người quản trị kết luận chúng là hard link và định sửa một tên để cập nhật cả hai.

**Câu hỏi:** Bằng chứng nào còn thiếu? Cần quan sát gì trước khi sửa?

### Bài 3 — Cùng inode, khác hệ thống tệp

Hai đường dẫn có cùng số inode là `12345` nhưng `stat %d` khác nhau. Người học cho rằng đã tìm thấy hard link vượt hệ thống tệp.

**Câu hỏi:** Vì sao kết luận chưa đúng? Vai trò của phạm vi inode là gì?

### Bài 4 — Lưu bằng trình soạn thảo

Hai tên ban đầu có cùng hệ thống tệp và inode. Sau khi người dùng bấm Save ở tên thứ nhất, hai tên có nội dung khác và inode khác.

**Câu hỏi:** Có nhất thiết là hệ thống tệp làm hỏng hard link không? Hành vi lưu nào có thể giải thích?

### Bài 5 — Reflink auto chạy thành công

Lệnh `cp --reflink=auto` thành công trên một máy. Người quản trị ghi báo cáo “đã kiểm chứng chia sẻ block”.

**Câu hỏi:** Vì sao báo cáo vượt quá bằng chứng? Khi cần xác định khả năng clone, dùng cách yêu cầu nào rõ hơn?

### Bài 6 — Đĩa đầy khi sửa clone

Tệp clone có kích thước 8 GiB. Ứng dụng chỉ ghi đè vùng đã có, không append, nhưng báo hết dung lượng trên hệ thống tệp.

**Câu hỏi:** Vì sao kích thước không tăng vẫn có thể cần thêm dung lượng? Cần giữ dự phòng cho điều gì?

### Bài 7 — Xóa một trong hai hard link

Một tệp có hai tên hard link. Người dùng xóa một tên, tên còn lại vẫn đọc được và dung lượng trống không tăng như dự đoán.

**Câu hỏi:** Đây có phải lỗi không? Số liên kết và vòng đời dữ liệu cần được hiểu thế nào?

### Bài 8 — Bản sao nội dung đúng nhưng nặng hơn

Một sparse file được truyền sang máy khác. Mã băm đúng, nhưng dung lượng đích tăng gần bằng kích thước logic.

**Câu hỏi:** Điều gì có thể đã không được giữ? Nội dung đúng và cách cấp phát giống nhau khác nhau ra sao?

### Bài 9 — Tổng du lớn hơn lượng tăng của df

Một tập có nhiều tệp reflink. Cộng kết quả `du` của từng tệp lớn hơn nhiều so với mức tăng dung lượng đã dùng của hệ thống tệp khi tạo chúng.

**Câu hỏi:** Vì sao không nhất thiết mâu thuẫn? Cần dùng loại công cụ nào nếu muốn phân tích phần riêng và phần chia sẻ?

### Bài 10 — Một sparse file còn có hard link

Một tệp ảnh sparse có hai hard link. Người dùng ghi dữ liệu vào một vùng hole qua tên thứ nhất.

**Câu hỏi:** Tên thứ hai nhìn thấy gì? Kích thước logic và cấp phát có thể thay đổi như thế nào? Có cơ chế giữ phiên bản cũ như reflink không?

## 17. Tự đối chiếu bài tập

### Bài 1

Chưa thể kết luận đã dự trữ đủ 64 GiB. Một khả năng là tệp sparse có nhiều hole; nén và cách hạch toán khác cũng cần được xét theo môi trường.

Phải theo dõi nhu cầu tăng trưởng, dung lượng trống, quota, metadata và cách ứng dụng ghi. Nếu công việc yêu cầu dự trữ, cần cơ chế phù hợp thay vì lấy size của tệp làm bằng chứng.

### Bài 2

Mã băm giống chỉ hỗ trợ nội dung đọc được giống nhau, không nói có chung đối tượng tệp hay không. Xem kiểu đối tượng, hệ thống tệp/thiết bị, inode và link count trong bối cảnh phù hợp.

Ngay cả khi là hard link, còn phải biết công cụ sửa tại chỗ hay thay tên bằng tệp mới. Không dùng dữ liệu thật làm phép thử đầu tiên.

### Bài 3

Số inode chỉ duy nhất trong phạm vi hệ thống tệp. Hai giá trị bằng nhau trên hai hệ thống tệp không xác lập cùng đối tượng.

Hard link thông thường không vượt ranh giới hệ thống tệp. Không cần thử bằng quyền root để “mở khóa” giới hạn này.

### Bài 4

Không nhất thiết có lỗi. Trình soạn thảo có thể tạo tệp mới rồi thay tên thứ nhất bằng rename. Tên thứ hai vẫn tham chiếu đối tượng cũ, trong khi tên thứ nhất giờ tham chiếu tệp mới.

Cần kiểm tra hành vi lưu và metadata trước/sau. Không mặc định mọi thao tác có tên Save đều ghi vào cùng inode hiện có.

### Bài 5

Chế độ auto có thể fallback sang sao chép thường khi clone không thực hiện được. Thành công của lệnh chưa chứng minh sharing.

Dùng `--reflink=always` với cặp tệp thử mới khi câu hỏi là khả năng clone. Sau đó xem danh tính, nội dung và công cụ hiểu hệ thống tệp nếu cần phân tích extent; không chỉ dựa vào tốc độ.

### Bài 6

CoW cần lưu riêng vùng dữ liệu mới trong khi giữ vùng cũ cho tệp khác. Ghi đè vì vậy có thể tiêu thụ thêm dung lượng dù chiều dài logic không đổi.

Cần khoảng trống cho dữ liệu tách, metadata và hoạt động hệ thống tệp. Lợi ích clone ban đầu không loại bỏ nhu cầu quản trị dung lượng theo thời gian.

### Bài 7

Đây là hành vi bình thường của hard link. Xóa một tên chưa xóa đối tượng khi còn tên khác tham chiếu. Link count giảm, tệp còn sống qua tên còn lại.

Khi tên cuối cùng mất, còn phải xét tiến trình đang giữ mở và các cơ chế hệ thống khác trước khi dự đoán lượng dung lượng thu hồi.

### Bài 8

Công cụ hoặc hệ thống tệp đích có thể không giữ hay tái tạo hole. Chuỗi byte vẫn đúng vì vùng hole ở nguồn đọc ra 0 và đã được ghi như dữ liệu ở đích.

Cần chọn tùy chọn sparse phù hợp, kiểm tra hỗ trợ và dự trù dung lượng phục hồi. Mã băm không đo hiệu quả cấp phát.

### Bài 9

Các tệp độc lập có thể cùng tham chiếu extent. Cộng các số hạch toán cho từng tệp không luôn khử phần chia sẻ giữa chúng; `df` lại mô tả cả hệ thống tệp với phạm vi khác.

Nếu cần số liệu riêng/chung, dùng công cụ phù hợp loại hệ thống tệp và hiểu định nghĩa từng cột, chẳng hạn công cụ phân tích extent của Btrfs trong môi trường tương ứng. Không ép các số phải khớp bằng phép cộng chưa đúng mô hình.

### Bài 10

Hai tên vẫn chỉ cùng tệp, nên tên thứ hai nhìn thấy dữ liệu vừa ghi. Nếu ghi trong phạm vi size hiện có, kích thước logic có thể giữ nguyên, còn cấp phát tăng vì một phần hole nay chứa dữ liệu.

Quan hệ hard link không tạo hai nội dung độc lập và không tự giữ phiên bản cũ như một clone CoW riêng.

## 18. Phiếu lựa chọn trước khi thao tác

| Yêu cầu | Hướng cần xem xét | Điều phải xác minh |
|---|---|---|
| Tệp logic lớn, nhiều vùng chưa ghi | Sparse | Hỗ trợ, tăng trưởng tương lai, công cụ sao chép/khôi phục |
| Hai tên cố ý dùng chung một tệp | Hard link | Cùng phạm vi được hỗ trợ, quyền, tác động sửa tại chỗ |
| Bản làm việc riêng tạo nhanh | Reflink/CoW nếu hỗ trợ | Yêu cầu clone thật, dung lượng về sau, danh tính riêng |
| Bản sao không dùng reflink của cp | Sao chép rõ `--reflink=never` | Sparse theo yêu cầu, metadata, các cơ chế tầng dưới |
| Giữ quan hệ hard link khi sao lưu | Công cụ bảo toàn quan hệ | Phạm vi nguồn, tùy chọn và kết quả phục hồi |
| Dữ liệu bất biến sau phát hành | Quy trình chốt và bảo vệ phiên bản | Mọi bên có quyền ghi, không chỉ thuộc tính tiết kiệm |
| Bản sao lưu chịu được mất thiết bị | Bản sao có mức độc lập phù hợp | Khả năng phục hồi và phạm vi sự cố |

Trước khi báo cáo kết quả, nêu rõ đã chứng minh điều gì: nội dung đúng, danh tính tệp, quan hệ tên, khả năng clone hay dung lượng được hạch toán. Một phép đo hữu ích nhất khi kết luận của nó vừa đủ với dữ kiện.

Sparse mô tả vùng chưa cần lưu như dữ liệu thông thường; hard link mô tả nhiều tên của cùng tệp; reflink dùng CoW cho phép tệp riêng chia sẻ dữ liệu rồi giữ riêng thay đổi. Khi giữ ba lớp này tách bạch, việc đọc số liệu dung lượng, chọn công cụ sao chép và xử lý cập nhật trên Linux trở nên dễ dự đoán hơn.
