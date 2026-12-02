# Tệp thưa, cấp phát khối, extent và phân mảnh

## 1. Vì sao cần hiểu cách tệp chiếm chỗ trên đĩa?

Một tệp có thể có kích thước logic rất lớn nhưng chỉ chiếm một phần nhỏ dung lượng lưu trữ. Ngược lại, hai tệp có cùng kích thước logic có thể cần số khối vật lý khác nhau tùy cách ghi, hệ thống tệp và mức phân mảnh.

Để giải thích hiện tượng đó, cần phân biệt ba khái niệm:

- **Kích thước logic (logical size):** số byte mà tệp biểu diễn cho ứng dụng, thường được báo bởi thuộc tính kích thước tệp.
- **Dung lượng dữ liệu đã cấp phát (allocated data space):** lượng khối lưu trữ mà hệ thống tệp đã dành cho nội dung tệp. Metadata như inode, bitmap hoặc extent tree cũng chiếm chỗ trên filesystem, nhưng thường không được tính vào số block dữ liệu của riêng tệp.
- **Bố trí vật lý (physical layout):** vị trí và các đoạn khối mà hệ thống tệp dùng để ánh xạ byte hoặc khối logic của tệp lên thiết bị.

Một **tệp thưa (sparse file)** có những vùng địa chỉ logic chưa được cấp phát khối dữ liệu. Khi ứng dụng đọc các vùng đó, hệ thống tệp trả về byte 0 như thể vùng dữ liệu chứa số 0, dù không cần lưu các byte 0 ấy trên thiết bị.

Hệ thống tệp thường cấp phát không gian theo khối (block) hoặc nhóm khối liên tiếp gọi là **extent**. Khi các khối của tệp nằm rải rác, tệp bị phân mảnh. Extent giúp biểu diễn nhiều khối liên tiếp bằng một mô tả ngắn, nhưng không bảo đảm mọi tệp luôn nằm trong một đoạn vật lý duy nhất.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối cấu trúc hệ thống tệp, inode, metadata, thiết bị lưu trữ, cache, hiệu năng I/O và độ tin cậy dữ liệu.

## 2. Kích thước logic và dung lượng đã cấp phát

Giả sử một tệp có kích thước logic 1 GiB. Nếu chỉ ghi một khối 4 KiB ở giữa tệp, hệ thống tệp có thể chỉ cấp phát một vài khối dữ liệu cùng metadata cần thiết. Phần còn lại là các lỗ (hole).

Vì vậy, hai con số có thể rất khác nhau:

| Thuộc tính | Ý nghĩa |
|---|---|
| Logical size | Độ dài tệp mà ứng dụng nhìn thấy |
| Allocated blocks | Các khối đã được cấp phát cho tệp |
| Physical placement | Vị trí các khối trên thiết bị |
| Metadata overhead | Không gian cho inode, extent tree, bitmap và metadata khác |

Trên Linux, lệnh **ls -l** thường hiển thị kích thước logic. Lệnh **du** thường báo dung lượng được cấp phát theo cách tính của công cụ và hệ thống tệp. Lệnh **du --apparent-size** báo kích thước logic. Vì thế, một sparse file có thể hiển thị 1 GiB trong ls nhưng chỉ chiếm vài KiB hoặc vài MiB theo du.

Không nên coi allocated space là con số tuyệt đối giống nhau trên mọi hệ thống. Metadata, block size, compression, copy-on-write, snapshots và cách filesystem báo số block có thể làm số liệu khác nhau.

### 2.1. Quan sát bằng stat

Trên Linux, trường st_size trong stat biểu thị kích thước logic. Trường st_blocks thường đếm số đơn vị 512 byte đã được cấp phát cho nội dung tệp. Đây là cách diễn giải trên Linux; chương trình đa nền tảng không nên giả định mọi hệ thống dùng cùng đơn vị hoặc cách tính.

Có thể kiểm tra bằng:

~~~sh
stat sparse.img
ls -lh sparse.img
du -h sparse.img
du --apparent-size -h sparse.img
~~~

Nếu tệp có lỗ lớn, kích thước do ls và du báo có thể chênh lệch đáng kể. Kết quả còn phụ thuộc filesystem và công cụ.

## 3. Hole trong sparse file là gì?

Một **hole** là khoảng địa chỉ logic trong tệp không có khối dữ liệu được cấp phát tương ứng. Khi đọc khoảng này, ứng dụng nhận các byte 0.

Ví dụ, tệp có kích thước logic 16 KiB và chỉ có dữ liệu ở hai vùng:

~~~text
Offset logic:
0 KiB       4 KiB       8 KiB       12 KiB      16 KiB
|-----------|-----------|-----------|-----------|
|   DATA    |   HOLE    |   DATA    |   HOLE    |
|-----------|-----------|-----------|-----------|

Đọc vùng HOLE trả về byte 0.
~~~

Hole không phải một vùng chứa các byte 0 đã được ghi thật. Nó là một khoảng không gian logic mà filesystem không cần giữ các khối dữ liệu. Sự khác nhau có thể quan sát qua số block được cấp phát và cách công cụ truy vấn extent.

Từ góc nhìn ứng dụng, việc đọc hole phải cho kết quả giống như đọc dữ liệu gồm các byte 0. Điều này giúp sparse file hoạt động như một tệp bình thường với kích thước logic đã khai báo.

## 4. Hole khác với dữ liệu zero đã ghi

Có hai cách để một vùng tệp đọc ra toàn byte 0:

1. **Hole:** không có khối dữ liệu được cấp phát cho vùng đó; filesystem tổng hợp byte 0 khi đọc.
2. **Allocated zero data:** các khối đã được cấp phát và chứa byte 0 thực sự, hoặc filesystem giữ một dạng extent tương đương có bảo đảm trả về zero.

Hai trường hợp có cùng nội dung logic nhưng khác chi phí lưu trữ và metadata.

~~~text
Cùng nội dung khi ứng dụng đọc:

Trường hợp A: HOLE
  logical range -> không có data extent -> đọc trả 0

Trường hợp B: ZERO DATA
  logical range -> physical blocks chứa 0 -> đọc trả 0
~~~

Ghi một buffer toàn số 0 bằng write không nhất thiết tạo hole. Thông thường, thao tác đó ghi dữ liệu vào các khối đã cấp phát. Một số filesystem có thể nhận diện zero range, nén hoặc tối ưu bằng cơ chế riêng, nhưng ứng dụng không nên giả định mọi vùng zero tự động trở thành sparse.

## 5. Tạo và mở rộng sparse file

Có nhiều cách tạo hole:

- Tăng kích thước tệp bằng truncate hoặc ftruncate mà không ghi toàn bộ vùng mới.
- Dùng lseek để nhảy qua một khoảng rồi ghi dữ liệu ở offset xa hơn.
- Dùng API chuyên dụng để punch hole hoặc quản lý extent.
- Tạo ảnh đĩa ảo có dung lượng logic lớn nhưng chỉ ghi các block đã sử dụng.

Khi mở rộng tệp bằng ftruncate, kích thước logic tăng. Phần mở rộng đọc ra zero; filesystem có thể biểu diễn nó bằng hole thay vì cấp phát toàn bộ khối dữ liệu. Hành vi cấp phát cụ thể còn phụ thuộc filesystem.

Khi dùng lseek để di chuyển offset vượt qua EOF rồi ghi, khoảng giữa EOF cũ và vị trí ghi mới trở thành vùng zero khi đọc. Nếu sau đó cần một kích thước logic cụ thể, có thể dùng ftruncate để đặt độ dài tệp.

Ví dụ shell:

~~~sh
truncate -s 1G sparse.img
~~~

Lệnh trên đặt kích thước logic của tệp thành 1 GiB. Nó không yêu cầu ghi 1 GiB số 0 vào thiết bị. Hệ thống tệp có thể giữ phần lớn vùng đó dưới dạng hole.

## 6. Ví dụ C tạo sparse file

Chương trình sau tạo tệp logic 1 GiB, ghi một byte tại offset 512 MiB rồi in kích thước logic và số block đã cấp phát.

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const char *path = "sparse-demo.bin";
    int fd = open(path, O_CREAT | O_TRUNC | O_RDWR, 0644);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    off_t logical_size = (off_t)1 << 30;  /* 1 GiB */
    off_t write_offset = (off_t)512 << 20; /* 512 MiB */

    if (ftruncate(fd, logical_size) < 0) {
        perror("ftruncate");
        close(fd);
        return 1;
    }

    char marker = 'X';
    if (pwrite(fd, &marker, 1, write_offset) != 1) {
        perror("pwrite");
        close(fd);
        return 1;
    }

    struct stat st;
    if (fstat(fd, &st) < 0) {
        perror("fstat");
        close(fd);
        return 1;
    }

    printf("logical bytes: %lld\n", (long long)st.st_size);
    printf("allocated bytes (Linux estimate): %lld\n",
           (long long)st.st_blocks * 512);

    close(fd);
    return 0;
}
~~~

Trên filesystem hỗ trợ sparse file, vùng trước và sau byte X có thể là hole. Số byte cấp phát thực tế không nhất thiết bằng đúng một block: filesystem có thể cấp phát theo block, cluster, extent hoặc thêm metadata. Chạy chương trình trên filesystem khác nhau có thể cho kết quả khác nhau.

## 7. Khối lưu trữ và ánh xạ offset của tệp

Filesystem thường không quản lý từng byte riêng lẻ trên thiết bị. Nó cấp phát theo đơn vị khối (block) hoặc cluster. Kích thước block phổ biến trên filesystem Unix-like có thể là 4 KiB, nhưng giá trị cụ thể tùy filesystem và cấu hình.

Ứng dụng nhìn thấy byte offset. Filesystem cần ánh xạ:

~~~text
Byte offset của ứng dụng
          |
          v
Logical file block
          |
          v
Metadata ánh xạ của inode
          |
          v
Physical block hoặc extent trên thiết bị
~~~

Ví dụ với block logic 4 KiB:

- Offset 0 đến 4095 thuộc logical block 0.
- Offset 4096 đến 8191 thuộc logical block 1.
- Offset 8192 đến 12287 thuộc logical block 2.

Nếu block logic 1 không được cấp phát, nó có thể là hole. Logical block 0 và 2 vẫn có thể được ánh xạ tới các vị trí vật lý khác nhau.

Filesystem còn phải quản lý metadata, quyền truy cập, timestamp, liên kết thư mục, journal hoặc log cấu trúc dữ liệu tùy thiết kế.

## 8. Các chiến lược cấp phát khối

Lịch sử filesystem có nhiều cách biểu diễn vị trí dữ liệu. Ba kiểu cơ bản giúp hiểu lý do extent được dùng rộng rãi.

### 8.1. Cấp phát liên tục (contiguous allocation)

Tệp được lưu trong một dải block liên tiếp. Metadata chỉ cần vị trí bắt đầu và độ dài.

Ưu điểm:

- Truy cập tuần tự hiệu quả.
- Truy cập ngẫu nhiên đơn giản vì offset chuyển trực tiếp thành block.
- Metadata gọn.

Nhược điểm:

- Khó mở rộng nếu vùng kế tiếp đã được tệp khác sử dụng.
- Có thể tạo phân mảnh vùng trống bên ngoài (external fragmentation).
- Tệp tăng kích thước có thể phải di chuyển hoặc cấp phát thêm đoạn khác.

### 8.2. Cấp phát liên kết (linked allocation)

Mỗi block chứa dữ liệu cùng con trỏ đến block kế tiếp. Tệp được tạo thành chuỗi block có thể nằm rải rác.

Ưu điểm:

- Dễ mở rộng bằng cách nối block mới.
- Không cần một vùng trống liên tục lớn.

Nhược điểm:

- Truy cập ngẫu nhiên chậm vì phải lần theo con trỏ.
- Con trỏ chiếm một phần dung lượng block.
- Hỏng con trỏ có thể làm mất khả năng truy cập phần còn lại của chuỗi.

### 8.3. Cấp phát có chỉ mục (indexed allocation)

Filesystem lưu danh sách hoặc cấu trúc chỉ mục ánh xạ block logic tới block vật lý. Hệ thống inode cổ điển có thể dùng các con trỏ trực tiếp và các tầng con trỏ gián tiếp.

Ưu điểm:

- Truy cập ngẫu nhiên tốt hơn linked allocation.
- Block dữ liệu có thể nằm rải rác.

Nhược điểm:

- Cần metadata chỉ mục.
- Tệp lớn có thể cần nhiều tầng chỉ mục.
- Nhiều block liên tiếp vẫn có thể cần nhiều entry nếu không có cơ chế gộp đoạn.

Extent là một cách cải tiến phổ biến: thay vì ghi một entry cho từng block, filesystem ghi một đoạn gồm nhiều block liên tiếp.

## 9. Extent là gì?

**Extent** là mô tả một dải block liên tiếp trong tệp. Một extent thường được biểu diễn bằng:

- Logical start: block logic đầu tiên của tệp trong đoạn.
- Physical start: block vật lý đầu tiên trên thiết bị.
- Length: số block liên tiếp trong đoạn.
- Một số cờ trạng thái, ví dụ extent đã ghi dữ liệu hay đang được preallocate.

Ví dụ:

~~~text
Logical blocks       Physical blocks
0 - 7        ----->  1200 - 1207
8 - 11       ----->  9000 - 9003
12 - 19      ----->  1500 - 1507
~~~

Tệp có 20 block logic nhưng chỉ cần ba extent để mô tả. Nếu lưu từng block riêng lẻ, metadata cần nhiều entry hơn.

Extent giúp giảm chi phí metadata và cải thiện khả năng đọc/ghi tuần tự khi các block của một vùng logic nằm liên tiếp trên thiết bị. Tuy nhiên, một tệp có thể có nhiều extent nếu filesystem không tìm được một vùng vật lý đủ lớn hoặc tệp được mở rộng qua nhiều thời điểm.

## 10. Extent tree và metadata ánh xạ

Khi tệp có nhiều extent, filesystem cần cấu trúc để tìm extent tương ứng với logical block. Một số filesystem dùng cây extent (extent tree), thường là cấu trúc cây cân bằng hoặc cấu trúc chỉ mục tương tự.

~~~mermaid
flowchart TD
    INODE["Inode / metadata tệp"]
    ROOT["Root extent node"]
    LEAF1["Leaf: logical 0-7 -> physical 1200-1207"]
    LEAF2["Leaf: logical 8-11 -> physical 9000-9003"]
    LEAF3["Leaf: logical 12-19 -> physical 1500-1507"]
    INODE --> ROOT
    ROOT --> LEAF1
    ROOT --> LEAF2
    ROOT --> LEAF3
~~~

Filesystem tra cứu logical offset, tìm extent chứa block logic rồi tính vị trí vật lý tương ứng. Cấu trúc cây giúp tìm kiếm hiệu quả khi tệp có nhiều extent.

Trên Linux, ext4 dùng extent tree cho nhiều tệp thông thường. XFS cũng dùng cơ chế dựa trên extent. Cách mã hóa, giới hạn và quản lý metadata khác nhau giữa filesystem; không nên giả định mọi filesystem dùng cùng một cấu trúc nội bộ.

## 11. Unwritten extent và preallocation

Một extent có thể đã được cấp phát nhưng chưa chứa dữ liệu do ứng dụng ghi. Filesystem có thể đánh dấu nó là **unwritten extent**. Khi đọc vùng đó, ứng dụng vẫn nhận byte 0; khi ghi dữ liệu, filesystem chuyển trạng thái extent theo cơ chế riêng.

Cơ chế này hữu ích cho preallocation:

- Dành trước không gian cho tệp sẽ tăng trưởng.
- Giảm nguy cơ hết dung lượng giữa một chuỗi ghi quan trọng.
- Giảm phân mảnh do ghi nối tiếp trong tương lai.
- Giữ kích thước logic hoặc trạng thái tệp theo chế độ API.

Preallocation không có nghĩa mọi block đã chứa dữ liệu ứng dụng. Nó có thể là vùng đã dành chỗ và được bảo đảm đọc ra zero cho đến khi được ghi.

## 12. Bitmap, block group và lựa chọn vùng trống

Filesystem cần biết block nào đang được dùng và block nào còn trống. Một cách phổ biến là **bitmap**: mỗi bit hoặc nhóm bit biểu diễn trạng thái cấp phát của một block.

~~~text
Bitmap ví dụ:
Block:  0 1 2 3 4 5 6 7 8 9
Used:   1 1 0 0 0 1 1 0 0 1

1 = đã cấp phát
0 = còn trống
~~~

Bitmap giúp tìm vùng trống, nhưng thuật toán cấp phát còn phải cân nhắc locality và độ dài vùng liên tiếp.

Filesystem có thể chia thiết bị thành block group hoặc allocation group. Metadata của từng nhóm mô tả inode, block dữ liệu và vùng trống gần nhau. Khi tạo tệp hoặc mở rộng tệp, allocator cố gắng đặt dữ liệu gần metadata hoặc dữ liệu liên quan để giảm seek trên ổ đĩa cơ học và cải thiện locality.

Các thuật toán cấp phát có thể xét:

- Số block liên tiếp cần thiết.
- Vị trí dữ liệu hiện có của tệp.
- Vùng trống trong block group.
- Kích thước tệp và dự đoán tăng trưởng.
- Mức độ phân mảnh toàn filesystem.
- Chính sách delayed allocation và writeback.

Filesystem hiện đại thường dùng allocator nhiều khối (multi-block allocator) để tìm dải block phù hợp thay vì cấp từng block độc lập.

## 13. Phân mảnh là gì?

**Phân mảnh (fragmentation)** xảy ra khi dữ liệu hoặc không gian trống bị chia thành nhiều phần khiến việc cấp phát hay truy cập kém hiệu quả hơn.

Cần phân biệt:

- **File fragmentation:** các block logic liên tiếp của một tệp nằm ở nhiều đoạn vật lý không liên tiếp.
- **Free-space fragmentation:** dung lượng trống bị chia thành nhiều vùng nhỏ; khó tìm một vùng lớn liên tục.
- **Internal fragmentation:** phần dung lượng đã cấp phát nhưng không được dữ liệu sử dụng, ví dụ phần dư trong block cuối hoặc cluster lớn.
- **Metadata fragmentation:** metadata của tệp hoặc cấu trúc ánh xạ bị chia thành nhiều vùng, làm tăng chi phí truy cập.

Ví dụ, tệp logic có 100 block nhưng được ánh xạ bằng 50 extent nhỏ có thể cần nhiều thao tác quản lý và truy cập hơn tệp chỉ có một vài extent lớn.

Phân mảnh không đồng nghĩa dữ liệu bị hỏng. Nó chủ yếu ảnh hưởng đến chi phí truy cập, khả năng cấp phát và hiệu năng; tuy nhiên, các lỗi metadata hoặc thiết bị mới có thể gây hỏng dữ liệu.

## 14. Extent giảm metadata nhưng không loại bỏ phân mảnh

Nếu một tệp được ghi tuần tự khi có vùng trống lớn, allocator có thể cấp một extent dài. Nếu tệp được ghi từng phần qua thời gian, xen kẽ với việc tạo/xóa tệp khác, các block mới có thể nằm ở nhiều vị trí.

~~~text
Tệp ít phân mảnh:
Logical:  [0-----------------------63]
Physical: [1200-------------------1263]

Tệp phân mảnh:
Logical:  [0------7][8------15][16-----23]
Physical: [1200-1207][9000-9007][3100-3107]
~~~

Extent giúp gộp các block liền nhau thành một entry. Nhưng khi các đoạn vật lý không liền nhau, filesystem vẫn cần nhiều extent. Nếu vùng trống lớn bị chia nhỏ, allocator khó tìm extent dài.

Tệp có thể có nhiều extent do append, ghi ngẫu nhiên, truncate, copy-on-write, snapshot hoặc hoạt động đồng thời của nhiều tiến trình.

## 15. Vì sao phân mảnh ảnh hưởng hiệu năng?

Trên ổ đĩa cơ học (HDD), truy cập các đoạn vật lý rải rác có thể tăng thời gian seek và độ trễ quay đĩa. Đọc tuần tự một extent dài thường có lợi hơn đọc nhiều extent xa nhau.

Trên SSD và NVMe, không có đầu đọc cơ học để seek, nên chi phí phân mảnh thường khác HDD. Tuy vậy, phân mảnh vẫn có thể ảnh hưởng đến:

- Số lần tra cứu metadata.
- Số request I/O và kích thước request.
- Mức độ tuần tự của workload.
- Cache, read-ahead và writeback.
- Công việc quản lý mapping của filesystem.
- Khả năng duy trì hiệu năng khi thiết bị đầy hoặc workload ghi ngẫu nhiên.

Không nên kết luận SSD hoàn toàn miễn nhiễm với phân mảnh. Tác động thực tế phụ thuộc filesystem, firmware, workload, mức đầy và cách thiết bị xử lý ghi/xóa.

## 16. Delayed allocation và ghi dữ liệu theo đợt

Một số filesystem trì hoãn quyết định vị trí block cho đến khi dữ liệu được ghi xuống thiết bị. Cơ chế này thường gọi là **delayed allocation**.

Thay vì cấp block ngay ở mỗi write vào page cache, filesystem có thể đợi đến lúc writeback rồi gom nhiều dữ liệu để cấp phát một vùng lớn hơn. Điều này giúp:

- Tìm được extent dài hơn.
- Giảm phân mảnh khi ghi tuần tự.
- Gom nhiều thay đổi metadata.
- Tận dụng thông tin về kích thước ghi thực tế.

Nhưng delayed allocation cũng có hệ quả vận hành: một write có thể thành công khi dữ liệu mới chỉ nằm trong page cache, trong khi lỗi ENOSPC có thể xuất hiện muộn hơn lúc writeback hoặc đồng bộ. Ứng dụng cần hiểu khác biệt giữa write thành công, dữ liệu được flush và dữ liệu đã bền vững theo yêu cầu.

fsync yêu cầu đồng bộ dữ liệu cùng metadata cần thiết của tệp; fdatasync tập trung vào dữ liệu và metadata cần thiết để truy xuất dữ liệu đó, nên có thể bỏ qua một số metadata không ảnh hưởng nội dung. Ứng dụng phải kiểm tra lỗi trả về từ các lời gọi đồng bộ này; chúng không thay thế thiết kế xử lý lỗi lưu trữ.

## 17. Preallocation bằng fallocate và posix_fallocate

Trên Linux, **fallocate()** có thể yêu cầu filesystem cấp phát trước vùng không gian cho một tệp. Điều này hữu ích khi ứng dụng biết trước kích thước sẽ ghi, chẳng hạn tạo ảnh đĩa ảo hoặc tệp dữ liệu lớn.

Một số chế độ Linux thường gặp:

| Chế độ | Tác dụng khái quát |
|---|---|
| fallocate mặc định | Cấp phát vùng lưu trữ; có thể mở rộng kích thước tệp |
| FALLOC_FL_KEEP_SIZE | Cấp phát vùng nhưng giữ nguyên kích thước logic |
| FALLOC_FL_PUNCH_HOLE kết hợp KEEP_SIZE | Hủy cấp phát vùng khối, giữ nguyên kích thước logic; phần bị punch đọc ra zero |
| FALLOC_FL_ZERO_RANGE | Làm vùng thành zero; filesystem có thể dùng unwritten extent thay vì ghi zero vật lý |

Các chế độ phụ thuộc kernel và filesystem. Ứng dụng phải kiểm tra lỗi như EOPNOTSUPP hoặc EINVAL khi filesystem không hỗ trợ chế độ mong muốn.

**posix_fallocate()** là giao diện POSIX để bảo đảm không gian cho một vùng tệp, giúp các lần ghi tiếp theo trong vùng đó tránh lỗi chỉ vì thiếu dung lượng. Hàm không hứa vùng được cấp phát thành một extent vật lý liên tục. Hàm trả về mã lỗi trực tiếp theo hợp đồng của nó; không nên mặc định lỗi luôn được báo qua errno giống read().

Preallocation hữu ích khi ứng dụng muốn phát hiện thiếu dung lượng sớm. Tuy nhiên, nó có thể chiếm dung lượng trước khi dữ liệu thực sự được ghi, ảnh hưởng tới các tiến trình khác.

## 18. Punch hole và giải phóng vùng dữ liệu

Khi một tệp lớn không còn cần một vùng dữ liệu, ứng dụng có thể muốn giải phóng các block đó mà vẫn giữ nguyên offset của dữ liệu phía sau. Đây là mục tiêu của **hole punching**.

Ví dụ trên Linux, FALLOC_FL_PUNCH_HOLE thường được dùng cùng FALLOC_FL_KEEP_SIZE. Vùng được punch sẽ đọc ra zero; filesystem giải phóng các block hoàn chỉnh có thể thu hồi. Nếu vùng bắt đầu hoặc kết thúc giữa block, filesystem xử lý phần biên theo quy tắc API, thường bằng cách zero phần byte còn nằm trong block được giữ lại.

Ứng dụng cần lưu ý:

- Phải kiểm tra filesystem hỗ trợ hole punching.
- Offset và length cần tuân theo giới hạn API.
- Thao tác có thể thất bại vì quyền, filesystem hoặc trạng thái tệp.
- Các vùng đang được mmap hoặc được tiến trình khác truy cập cần được đồng bộ theo thiết kế ứng dụng.
- Punch hole không phải một cách bảo đảm xóa vật lý an toàn trên thiết bị.

Một ví dụ ứng dụng là ảnh đĩa máy ảo: khi một vùng block không còn dữ liệu, phần mềm quản lý ảnh có thể punch hole để giảm dung lượng đã cấp phát trong tệp backing.

## 19. Tìm vùng data và hole bằng SEEK_DATA / SEEK_HOLE

Trên Linux và một số hệ thống Unix-like, lseek hỗ trợ SEEK_DATA và SEEK_HOLE để tìm vùng dữ liệu và vùng hole tiếp theo.

- SEEK_DATA tìm offset tiếp theo được filesystem xem là có dữ liệu.
- SEEK_HOLE tìm offset tiếp theo được filesystem xem là hole.
- Nếu không còn vùng data phù hợp, lseek có thể trả ENXIO.
- Nếu filesystem không hỗ trợ cách truy vấn này, có thể nhận EINVAL.
- Filesystem được phép báo ánh xạ ở mức thô; không phải mọi byte zero đều được phân loại thành hole.

Pseudocode:

~~~c
off_t pos = 0;

while (pos < file_size) {
    off_t data = lseek(fd, pos, SEEK_DATA);
    if (data < 0) {
        /* Xử lý ENXIO, EINVAL hoặc lỗi khác. */
        break;
    }

    off_t hole = lseek(fd, data, SEEK_HOLE);
    if (hole < 0) {
        /* Xử lý lỗi. */
        break;
    }

    printf("data: [%lld, %lld)\n",
           (long long)data, (long long)hole);

    pos = hole;
}
~~~

Đây là cách quan sát vùng logic, không phải bản đồ vật lý chính xác. Một filesystem có thể báo toàn bộ tệp là data dù có các block zero, hoặc báo hole theo ranh giới block/extent thay vì từng byte.

## 20. Quan sát extent vật lý với FIEMAP và filefrag

SEEK_DATA/SEEK_HOLE giúp phát hiện vùng logic có data hoặc hole. Khi cần xem ánh xạ extent vật lý trên Linux, có thể dùng ioctl **FIEMAP**. Công cụ **filefrag -v** thường trình bày thông tin extent lấy từ filesystem.

~~~sh
filefrag -v sparse-demo.bin
~~~

Kết quả có thể cho biết logical offset, physical offset, độ dài và một số cờ trạng thái của extent. Cờ có thể chỉ ra extent chưa ghi (unwritten), được chia sẻ (shared), đang delayed allocation hoặc thông tin chưa xác định, tùy filesystem và kernel.

FIEMAP là giao diện quan sát mapping tại thời điểm truy vấn. Mapping có thể thay đổi sau đó do ghi dữ liệu, defragmentation, copy-on-write, snapshot hoặc hoạt động của filesystem. Physical offset ở đây là vị trí theo góc nhìn filesystem/block device; trên SSD, bộ điều khiển còn ánh xạ địa chỉ logic của thiết bị sang vị trí flash nội bộ. Không nên lưu physical block number rồi dùng như địa chỉ ổn định để truy cập thiết bị.

## 21. Sao chép sparse file và bảo toàn hole

Một công cụ sao chép có thể:

- Tạo lại hole bằng cách seek qua vùng trống.
- Ghi byte zero cho toàn bộ vùng.
- Dùng API clone/reflink để chia sẻ extent nếu filesystem hỗ trợ.

Nếu công cụ ghi zero thay cho hole, nội dung logic vẫn đúng nhưng tệp đích có thể chiếm nhiều dung lượng hơn. Khi sao lưu ảnh máy ảo, database image hoặc tệp lớn có sparse range, cần kiểm tra công cụ có bảo toàn sparse layout hay không.

Một số công cụ GNU hỗ trợ tùy chọn sparse, ví dụ:

~~~sh
cp --sparse=always source.img destination.img
rsync --sparse source.img destination.img
~~~

Tùy chọn và hành vi phụ thuộc phiên bản công cụ. Cần kiểm tra dung lượng đã cấp phát của bản sao, không chỉ so sánh kích thước logic hoặc nội dung byte.

## 22. Copy-on-write, reflink và snapshot

Một số filesystem hỗ trợ **copy-on-write (CoW)** cho dữ liệu tệp. Khi tạo bản sao reflink, hai tệp có thể cùng tham chiếu các extent dữ liệu ban đầu thay vì sao chép toàn bộ block ngay lập tức.

Khi một tệp được sửa:

1. Filesystem cấp phát block mới cho vùng thay đổi.
2. Ghi dữ liệu mới vào block đó.
3. Cập nhật mapping của tệp đã sửa.
4. Tệp còn lại tiếp tục tham chiếu dữ liệu cũ.

~~~mermaid
flowchart TD
    A["Tệp A và tệp B cùng tham chiếu extent X"]
    W["Tệp A được sửa một vùng"]
    N["Filesystem cấp extent Y mới"]
    UA["Mapping của A trỏ tới Y"]
    UB["Mapping của B vẫn trỏ tới X"]
    A --> W --> N --> UA
    N --> UB
~~~

CoW giúp tạo snapshot và bản sao nhanh, nhưng có thể làm mapping phân mảnh hơn khi nhiều vùng nhỏ được sửa qua thời gian. Một số filesystem còn hỗ trợ nén, deduplication hoặc snapshot theo cơ chế riêng.

Hard link và reflink khác nhau: hard link là nhiều tên thư mục cùng trỏ tới một inode; reflink tạo inode/tệp riêng nhưng có thể chia sẻ extent dữ liệu theo CoW. Hai khái niệm không nên bị nhầm lẫn.

## 23. Sparse file trong thực tế

Sparse file hữu ích khi kích thước logic lớn hơn nhiều so với lượng dữ liệu thực đang dùng.

Ví dụ:

- **Ảnh đĩa máy ảo:** dung lượng logic có thể là hàng trăm GiB nhưng guest mới ghi một phần.
- **Ảnh container và file backing:** chỉ một số vùng dữ liệu được sử dụng.
- **Cơ sở dữ liệu:** tệp dữ liệu hoặc tệp tạm có vùng được cấp phát theo nhu cầu.
- **Tệp log hoặc dữ liệu định vị theo offset:** ứng dụng ghi ở các vị trí xa nhau.
- **Core dump và file mô phỏng:** vùng địa chỉ không chứa dữ liệu có thể được biểu diễn bằng hole.
- **Checkpoint và snapshot:** cơ chế CoW có thể chia sẻ các extent không đổi.

Ứng dụng cần bảo đảm định dạng tệp và quy trình sao lưu hỗ trợ sparse. Nếu một hệ thống truyền tải hoặc lưu trữ không bảo toàn hole, dữ liệu vẫn có thể đúng nhưng chi phí lưu trữ tăng mạnh.

## 24. Fragmentation và lựa chọn lưu trữ: HDD, SSD, NVMe

HDD chịu chi phí cơ học khi đầu đọc phải di chuyển giữa các vùng vật lý. Extent dài và truy cập tuần tự thường có lợi rõ rệt.

SSD/NVMe không có seek cơ học, nhưng vẫn có các giới hạn và chi phí:

- Thiết bị ghi/xóa theo đơn vị nội bộ khác block logic của filesystem.
- Firmware quản lý Flash Translation Layer và garbage collection.
- I/O nhỏ, rời rạc có thể tăng số request và chi phí quản lý.
- Filesystem vẫn phải tra cứu extent, cập nhật metadata và quản lý CoW.
- Mức đầy cao có thể làm allocator khó tìm vùng phù hợp.

Defragmentation có thể giúp một số workload, nhưng cũng tạo thêm ghi và có thể gây chi phí đáng kể trên SSD. Không nên chạy công cụ defrag định kỳ một cách máy móc; hãy dựa trên số liệu và khuyến nghị của filesystem.

## 25. Hole, discard và xóa dữ liệu an toàn

Khi punch hole hoặc xóa tệp, filesystem có thể đánh dấu block là trống để tái sử dụng. Điều đó không đồng nghĩa các bit trên thiết bị đã bị xóa ngay lập tức.

Trên SSD, discard/TRIM thông báo cho thiết bị rằng một số logical block không còn được sử dụng. Thiết bị có thể xử lý chúng về sau. Do wear leveling, over-provisioning, cache và cơ chế nội bộ, ứng dụng không thể suy ra rằng dữ liệu cũ đã biến mất vật lý chỉ vì filesystem báo vùng đó là hole hoặc free.

Nếu cần xóa dữ liệu nhạy cảm, phải dùng cơ chế bảo vệ dữ liệu và quy trình sanitize phù hợp với thiết bị, filesystem và chính sách vận hành. Sparse file và hole punching là kỹ thuật quản lý dung lượng, không phải cam kết secure erase.

## 26. Các lỗi và rủi ro vận hành thường gặp

- **Nhìn kích thước logic rồi kết luận dung lượng đã dùng:** sparse file có thể có st_size lớn nhưng st_blocks nhỏ.
- **Nhầm hole với vùng zero đã ghi:** nội dung đọc giống nhau nhưng chi phí cấp phát khác.
- **Giả định mọi filesystem hỗ trợ sparse giống nhau:** cách báo hole, preallocation và extent mapping có thể khác.
- **Giả định một lần write ghi hết buffer:** ghi có thể một phần; ứng dụng phải xử lý kết quả và lỗi.
- **Bỏ qua ENOSPC do delayed allocation:** lỗi có thể xuất hiện khi writeback hoặc đồng bộ.
- **Sao chép mà làm đầy hole:** bản sao có thể chiếm nhiều dung lượng hơn bản gốc.
- **Cho rằng extent dài đồng nghĩa tệp không phân mảnh vĩnh viễn:** ghi/xóa và CoW có thể tạo thêm extent.
- **Dùng physical offset như địa chỉ ổn định:** mapping có thể thay đổi sau khi filesystem cập nhật.
- **Cho rằng punch hole xóa vật lý dữ liệu:** thao tác chỉ quản lý cấp phát ở tầng filesystem.
- **Không tính metadata và block size:** dung lượng thực tế không chỉ là tổng số byte ứng dụng ghi.

## 27. Quy trình thiết kế và kiểm tra tệp lớn

Khi ứng dụng tạo hoặc quản lý tệp lớn, có thể làm theo quy trình:

1. Xác định kích thước logic tối đa và lượng dữ liệu thực dự kiến.
2. Chọn sparse file nếu các vùng chưa dùng cần đọc ra zero và có thể để không cấp phát.
3. Dùng preallocation nếu cần bảo đảm dung lượng trước khi thực hiện chuỗi ghi quan trọng.
4. Thiết kế truy cập theo offset và xử lý partial read/write.
5. Dùng extent-friendly write pattern khi workload cho phép, chẳng hạn ghi tuần tự theo vùng lớn.
6. Kiểm tra dung lượng logic bằng stat hoặc ls.
7. Kiểm tra allocated blocks bằng stat và du.
8. Quan sát vùng data/hole bằng SEEK_DATA/SEEK_HOLE nếu filesystem hỗ trợ.
9. Quan sát extent bằng filefrag/FIEMAP khi cần chẩn đoán.
10. Kiểm tra công cụ sao lưu và khôi phục có bảo toàn sparse layout.
11. Theo dõi ENOSPC, latency, queue I/O và mức phân mảnh theo workload.
12. Thử khôi phục dữ liệu trên filesystem đích; không chỉ kiểm tra bản sao có cùng kích thước.

## 28. Ghi nhớ

- Kích thước logic mô tả byte mà ứng dụng nhìn thấy; allocated space mô tả khối filesystem đã cấp phát.
- Sparse file có hole: đọc hole trả về byte 0 dù không cần lưu các byte zero trên thiết bị.
- Vùng zero đã ghi và hole có nội dung đọc giống nhau nhưng khác về cấp phát.
- Filesystem ánh xạ logical block của tệp tới physical block hoặc extent.
- Extent mô tả một dải block liên tiếp và giúp giảm metadata so với ánh xạ từng block.
- Extent tree giúp tìm mapping khi tệp có nhiều extent.
- Bitmap, block group và allocator giúp tìm vùng trống và đặt dữ liệu có locality.
- File fragmentation, free-space fragmentation và internal fragmentation là các hiện tượng khác nhau.
- Extent giảm chi phí biểu diễn nhưng không loại bỏ phân mảnh.
- Delayed allocation có thể tạo extent dài hơn nhưng lỗi thiếu dung lượng có thể xuất hiện muộn.
- fallocate, posix_fallocate và hole punching hỗ trợ quản lý dung lượng theo hợp đồng API riêng.
- SEEK_DATA/SEEK_HOLE và FIEMAP/filefrag giúp quan sát mapping nhưng không tạo địa chỉ vật lý ổn định.
- CoW/reflink chia sẻ extent cho đến khi có thay đổi; hard link là cơ chế liên kết inode khác.
- Sparse layout cần được bảo toàn qua sao lưu/khôi phục nếu muốn giữ lợi ích dung lượng.
- Hole punching hoặc discard không bảo đảm xóa dữ liệu vật lý an toàn.

