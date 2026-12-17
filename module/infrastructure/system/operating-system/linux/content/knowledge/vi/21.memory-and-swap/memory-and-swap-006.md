# Zram, swap trên đĩa và các lựa chọn cho máy ít RAM

Một máy Linux ít RAM có thể chậm vì liên tục đọc ghi swap, vì CPU đã quá tải, hoặc vì tập dữ liệu đang dùng lớn hơn khả năng của máy. Ba trường hợp này có thể cùng biểu hiện bằng việc ứng dụng phản hồi chậm, nhưng không có một cấu hình swap duy nhất xử lý tốt tất cả.

Zram là một lựa chọn hữu ích khi một phần dữ liệu bộ nhớ có thể nén và CPU còn khả năng xử lý. Nó cũng tiêu thụ chính RAM của máy. Vì vậy, trước khi bật zram, cần hiểu dữ liệu nằm ở đâu, dung lượng hiển thị có nghĩa gì và bằng chứng nào cho thấy trải nghiệm thực sự tốt hơn.

Bài học thuộc chương **Bộ nhớ và swap**, hướng đến quản trị Linux trên máy trạm và máy chủ Ubuntu. Bạn sẽ so sánh các phương án cho máy ít RAM, đọc số liệu zram, thực hiện một thử nghiệm nhỏ có thể hoàn tác và thiết kế cách đánh giá trước khi dùng lâu dài.

## Mục tiêu và phạm vi

Sau bài này, bạn có thể:

- Phân biệt swap trên đĩa, zram dùng làm swap và zswap.
- Giải thích vì sao dung lượng logic của zram không phải RAM được bổ sung.
- Nhận biết lợi ích, chi phí CPU và giới hạn của nén bộ nhớ.
- Đọc kết hợp trạng thái swap, số liệu nén, áp lực bộ nhớ và độ trễ ứng dụng.
- Chọn một hướng xử lý theo dạng tải, thay vì áp dụng cùng công thức cho mọi máy ít RAM.
- Thử zram trong máy ảo riêng và gỡ đúng nguồn sau khi tắt thành công.
- Hiểu vai trò của công cụ quản lý zram khi cần duy trì qua boot.

Các lệnh là ví dụ để người học thực hiện trên Ubuntu phù hợp. Bài không yêu cầu chạy thử hết bộ nhớ, thay đổi swap gốc của máy chủ đang phục vụ hoặc đặt lại thiết bị zram do dịch vụ khác quản lý.

Đối với thực hành có thay đổi trạng thái, dùng **máy ảo riêng có console khôi phục**, không dùng container và không dùng máy đang chịu áp lực bộ nhớ. Giữ nguyên swap có sẵn. Nếu máy đã có zram được quản lý, phần quan sát vẫn áp dụng được; nhánh tạo thiết bị mới trong bài sẽ không áp dụng nguyên xi.

## 1. Máy ít RAM cần đạt điều gì?

“Có nhiều swap hơn” là một thay đổi cấu hình, chưa phải kết quả cuối cùng. Với máy trạm, kết quả có thể là chuyển cửa sổ vẫn mượt khi mở thêm vài ứng dụng. Với máy chủ nhỏ, kết quả có thể là giữ được thời gian phản hồi và không làm dịch vụ quan trọng bị kết thúc do thiếu bộ nhớ.

Trước khi chọn công nghệ, mô tả mục tiêu:

| Câu hỏi | Ví dụ câu trả lời hữu ích |
|---|---|
| Điều gì đang chậm? | Chuyển lại tab trình duyệt mất vài giây |
| Khi nào xảy ra? | Trong lúc build dự án và mở họp trực tuyến |
| Tài nguyên nào bị áp lực? | RAM thấp, swap I/O tăng, CPU còn dư |
| Mức chấp nhận là gì? | Thao tác tương tác phản hồi dưới ngưỡng đã chọn |
| Điều gì phải giữ? | Swap gốc, khả năng khôi phục và dữ liệu công việc |
| Khi nào dừng thử? | Độ trễ vượt ngưỡng hoặc CPU bị chiếm liên tục |

Một máy có 2 GiB RAM không tự động cần cùng cấu hình với mọi máy 2 GiB khác. Máy chỉ chạy một dịch vụ nhẹ, máy mở nhiều tab trình duyệt và máy xử lý ảnh có kiểu dữ liệu, mức dùng CPU và yêu cầu độ trễ khác nhau.

Nên xem giảm tải và tối ưu ứng dụng là một phần của quyết định. Giảm số tác vụ build chạy đồng thời có thể phù hợp hơn việc tiếp tục tăng swap trong lúc cả CPU lẫn bộ nhớ đều thiếu.

## 2. Ba cơ chế thường bị nhầm tên

### Swap trên thiết bị lưu trữ

Swapfile hoặc phân vùng swap trên SSD/HDD cung cấp một nguồn swap ở ngoài RAM. Khi kernel chọn đưa một trang sang nguồn đó, dữ liệu có thể phải đi qua thiết bị lưu trữ. Dung lượng lưu trữ có thể lớn, nhưng độ trễ truy cập và khả năng chịu I/O khác RAM.

Một nguồn swap trên đĩa đang hoạt động không có nghĩa hệ thống đang liên tục đọc ghi nó. Dữ liệu ít dùng có thể còn nằm trong swap trong khi máy vẫn phản hồi tốt. Vì vậy, chỉ thấy `Swap used` khác 0 không đủ để kết luận máy đang “thrashing”.

### Zram dùng làm swap

Zram cung cấp thiết bị block có dữ liệu nén nằm trong RAM. Khi thiết bị đó được dùng làm swap, kernel vẫn thấy một nguồn swap, nhưng nơi chứa dữ liệu của cấu hình cơ bản là bộ nhớ của chính máy. [Giới thiệu zram của Linux kernel](https://docs.kernel.org/admin-guide/blockdev/zram.html).

Luồng khái niệm:

```text
Trang bộ nhớ được chọn đưa sang swap
                  |
                  v
         Thiết bị swap /dev/zramN
                  |
                  v
       Nén và lưu trong RAM của máy
```

Khi cần đọc lại, dữ liệu được giải nén. Nếu một trang nén được tốt, phần RAM dùng để giữ nó có thể nhỏ hơn kích thước ban đầu; chênh lệch đó tạo lợi ích. Đồng thời, bộ nén, bộ cấp phát và thao tác giải nén có chi phí.

Zram cũng có thể được dùng cho mục đích block khác. Trong bài này, “zram” được xét ở vai trò **nguồn swap**, không phải một filesystem tạm để chứa tệp người dùng.

### Zswap

Zswap là bộ đệm nén cho các trang đi vào hệ thống swap. Nó giữ một phần dữ liệu trong pool RAM nén và có đường đi đến nguồn swap phía dưới khi cần. Nó không xuất hiện như một thiết bị `/dev/zswap0` độc lập trong danh sách swap. [Tài liệu zswap](https://docs.kernel.org/admin-guide/mm/zswap.html).

Mô hình đơn giản khi nguồn swap phía dưới nằm trên đĩa:

```text
Trang đi vào hệ thống swap
             |
             v
       Bộ đệm nén zswap
             |
     khi cần ra nguồn swap
             |
             v
      Swapfile/phân vùng trên đĩa
```

Đây là hai mô hình khác nhau: zram là thiết bị block có thể được chọn làm swap; zswap là lớp bộ đệm trong đường đi của swap. Không đổi tên chúng cho nhau khi ghi biên bản hoặc tìm tài liệu.

### Bảng so sánh để chọn đúng câu hỏi

| Tiêu chí | Swap trên đĩa | Zram làm swap, cấu hình cơ bản | Zswap trước swap trên đĩa |
|---|---|---|---|
| Nơi giữ dữ liệu chính trong mô hình | Thiết bị lưu trữ | RAM nén | Pool RAM nén và nguồn swap phía dưới |
| Thiết bị riêng xuất hiện trong `swapon` | Nguồn tệp hoặc block | `/dev/zramN` | Nguồn swap phía dưới, không phải một thiết bị zswap riêng |
| Tiêu thụ RAM để giữ dữ liệu nén | Không có lớp nén này trong mô hình đơn giản | Có | Có |
| Chi phí nén/giải nén | Không có nếu không ghép lớp nén | Có | Có |
| Dung lượng vượt RAM bằng lưu trữ | Có thể có | Không tự có trong cấu hình RAM thuần | Có đường đi tới nguồn swap phía dưới |
| Hỗ trợ máy ít RAM | Có thể giảm nguy cơ hết chỗ backing, đổi lại I/O | Có thể giữ thêm dữ liệu nén trong RAM | Có thể giảm một phần I/O swap |
| Điều phải đo | Độ trễ, I/O và tải bộ nhớ | Độ nén, RAM thực dùng, CPU và độ trễ | Tác động của pool nén, I/O và độ trễ |

Không có hàng nào mang nghĩa “luôn nhanh nhất”. Bảng chỉ giúp nhận diện loại đánh đổi trước khi thử.

## 3. Dung lượng zram không phải RAM mới

Có ba số thường cần tách:

1. **Dung lượng logic của thiết bị**: mức dữ liệu chưa nén mà thiết bị được cấu hình để biểu diễn.
2. **Lượng dữ liệu hiện đang chứa**: lượng dữ liệu thực tế được đưa vào thiết bị.
3. **RAM thực dùng để lưu và quản lý dữ liệu đó**: gồm cả phần cấp phát và chi phí quản lý tương ứng.

`disksize` là dung lượng logic; đặt zram 1 GiB không đồng nghĩa đã tạo thêm 1 GiB RAM vật lý. Nó cũng không đồng nghĩa mọi byte của dung lượng logic đó được đặt trước thành RAM dữ liệu ngay lúc tạo. [Mô tả giao diện sysfs của zram](https://www.kernel.org/doc/Documentation/ABI/testing/sysfs-block-zram).

### Một ví dụ số học

Giả sử một lần đo cho thiết bị đang dùng làm swap có các số liệu minh họa:

| Đại lượng | Giá trị giả định |
|---|---:|
| Dung lượng logic zram | 1.024 MiB |
| Dữ liệu gốc đang chứa | 600 MiB |
| Dữ liệu sau nén | 200 MiB |
| Tổng bộ nhớ được cấp cho lưu trữ/quản lý trên thiết bị | 230 MiB |

Ta có hai tỷ lệ khác nhau:

```text
Tỷ lệ nén nội dung = 600 / 200 = 3,00

Tỷ lệ so với bộ nhớ được cấp = 600 / 230 ≈ 2,61
```

Chênh lệch 600 − 230 = 370 MiB là cách ước lượng lợi ích lưu trữ đối với phần dữ liệu đó trong ví dụ. Nó không phải một lời khẳng định `MemAvailable` sẽ tăng đúng 370 MiB: trong cùng thời gian, hệ thống còn nhiều cấp phát và hoạt động khác.

Cũng không được cộng “RAM 2 GiB + zram 1 GiB = máy có 3 GiB RAM”. Trong cấu hình zram RAM thuần, vùng chứa dữ liệu nén được lấy từ chính 2 GiB ban đầu.

### Khi dữ liệu nén kém

Đổi sang một lần đo khác:

```text
Dữ liệu gốc đang chứa:       600 MiB
Tổng bộ nhớ cấp cho thiết bị: 580 MiB
Chênh lệch minh họa:          20 MiB
```

Lợi ích dung lượng trong tình huống này nhỏ hơn nhiều, dù dung lượng logic vẫn là 1 GiB. CPU vẫn có thể đã làm việc để thử nén và xử lý các trang.

Dữ liệu có tính ngẫu nhiên hoặc đã nén có thể khó nén thêm. Tuy nhiên, đừng đoán toàn bộ bộ nhớ một ứng dụng có cùng tính chất với tệp đầu vào của nó: ứng dụng giải mã video vẫn có nhiều loại vùng nhớ khác nhau. Đo số liệu thật của tải đại diện thay vì suy ra một tỷ lệ cố định từ tên ứng dụng.

### Đặt thiết bị thật lớn có giải quyết được không?

Một thiết bị logic lớn không tạo ngân sách RAM vô hạn. Khi dữ liệu nén được kém hoặc có quá nhiều dữ liệu được đưa vào, tổng RAM thực dùng và chi phí xử lý vẫn có thể trở thành vấn đề.

Nếu đặt thêm giới hạn bộ nhớ cho zram, đó không tự biến giới hạn ấy thành cơ chế chuyển phần còn lại sang một swapfile bất kỳ. Giới hạn dung lượng lưu trữ, khả năng cấp phát và đường đi khi ghi không thành công là các phần riêng cần được xét trong thiết kế.

## 4. Quan sát cấu hình có thật trên Ubuntu

Không giả định mọi bản Ubuntu hoặc mọi image máy ảo đều bật cùng cơ chế. Máy có thể đã dùng swapfile, zram, zswap hoặc cấu hình do người quản trị trước tạo.

Bắt đầu bằng nhóm lệnh chỉ đọc:

```bash
uname -r
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO
zramctl
systemctl list-units --type=swap --all --no-pager
```

Nếu `zramctl` không có, ghi nhận công cụ chưa được cài; điều đó chưa chứng minh kernel không hỗ trợ zram. Nếu `zramctl` không có dòng thiết bị, chưa đủ để kết luận không tồn tại thiết bị chưa khởi tạo.

Để xem những thiết bị zram có mặt trong sysfs, có thể dùng:

```bash
ls -d /sys/block/zram*
```

Nếu không có đường dẫn khớp, shell/lệnh có thể báo không tìm thấy mẫu; đọc theo bối cảnh đó. Không gọi `zramctl --find` chỉ để “xem đang có gì”: tùy chế độ và trạng thái, nhóm tùy chọn tìm/tạo phục vụ thiết lập thiết bị, không thay thế việc kiểm kê chỉ đọc.

### Đọc bảng zramctl

Xem các cột công cụ hỗ trợ:

```bash
zramctl --help
```

Nếu phiên bản đã cài có các cột sau:

```bash
zramctl --output NAME,DISKSIZE,DATA,COMPR,TOTAL
```

Một bảng giả định:

```text
NAME       DISKSIZE DATA COMPR TOTAL
/dev/zram0       1G 600M  200M  230M
```

Ý nghĩa cần đối chiếu với `--help` và trang man trên máy:

| Cột | Cách đọc trong ví dụ |
|---|---|
| `NAME` | Thiết bị đang quan sát |
| `DISKSIZE` | Dung lượng logic thiết bị |
| `DATA` | Lượng dữ liệu theo kích thước chưa nén |
| `COMPR` | Kích thước dữ liệu sau nén |
| `TOTAL` | Bộ nhớ được cấp để chứa/quản lý dữ liệu của thiết bị |

`zramctl` cũng được dùng để thiết lập và reset thiết bị. Vì vậy, giữ rõ ranh giới giữa lệnh quan sát và lệnh sửa trạng thái. [Tài liệu zramctl](https://man7.org/linux/man-pages/man8/zramctl.8.html).

Số liệu nén không nhất thiết khớp từng byte với cột `USED` trong bảng swap. Một bên mô tả thiết bị và lưu trữ dữ liệu, một bên mô tả việc dùng nguồn swap; chúng còn được lấy ở những thời điểm đọc khác nhau. Không chẩn đoán lỗi chỉ từ một chênh lệch nhỏ giữa hai ảnh chụp.

### Kiểm tra zswap riêng

Nếu giao diện này có trên máy:

```bash
cat /sys/module/zswap/parameters/enabled
```

Ghi lại giá trị có thật. Không ghi vào nó trong bước kiểm kê.

Nếu đường dẫn không tồn tại, cần đối chiếu kernel, cấu hình và môi trường; không suy ra một kết luận toàn diện từ một lỗi đọc. Nếu zswap đang bật, ghi nhận điều đó khi phân tích kết quả nén và I/O, vì đây là một lớp khác trong đường đi của swap.

Tắt zswap ở runtime cũng không có nghĩa mọi dữ liệu đã nén trong pool lập tức được đưa ra hết. Đừng dùng việc đổi một tham số làm thao tác “xóa sạch trạng thái” cho một phép so sánh. [Trạng thái runtime của zswap](https://docs.kernel.org/admin-guide/mm/zswap.html).

### Tìm ai đang quản lý zram

Các công cụ quản lý có thể tạo thiết bị và kích hoạt chúng vào lúc boot. Trước khi thử thủ công, cần biết có công cụ nào đang làm việc đó.

Có thể kiểm tra:

```bash
systemctl list-unit-files '*zram*' '*zramswap*' --no-pager
systemctl list-units --all '*zram*' '*zramswap*' --no-pager
dpkg-query -W zram-tools systemd-zram-generator
```

Nếu một package không được cài, `dpkg-query` có thể báo lỗi cho tên đó; đây là kết quả kiểm tra cần đọc, không phải lý do để cài cả hai.

Tên unit, tên package và vị trí cấu hình phụ thuộc công cụ đang dùng. Với một unit đã được xác định, `systemctl cat tên-unit` giúp đọc cấu hình unit đó. Với zram-generator, cần xét cả cấu hình chính và các drop-in, thay vì chỉ xem một file trong `/etc` rồi bỏ qua cấu hình của vendor.

Nguyên tắc vận hành: **mỗi thiết bị có một cơ chế quản lý rõ ràng**. Không để một dịch vụ, một generator và một script tự viết cùng cố cấu hình `/dev/zram0`.

## 5. Đo áp lực thay vì chỉ nhìn RAM trống

### Chụp trạng thái bộ nhớ

```bash
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO
```

Cột `available` của RAM là một ước lượng cho khả năng khởi chạy thêm ứng dụng mà chưa cần swapping; `free` và `available` không có cùng ý nghĩa. Cache đang dùng RAM cũng không tự chứng minh thiếu RAM. [Tài liệu free](https://man7.org/linux/man-pages/man1/free.1.html).

Nếu chỉ có zram, dòng Swap trong `free` vẫn không nói rằng máy đã có thêm ổ đĩa backing. Đọc nguồn cụ thể trong `swapon` để biết dung lượng đó đến từ đâu.

### Lấy một chuỗi mẫu ngắn

```bash
vmstat 1 6
```

Đọc các mẫu sau dòng đầu để quan sát khoảng lấy mẫu gần hiện tại. Dòng đầu có phần thống kê trung bình từ lúc boot; đừng xem nó như một giây vừa qua. Các cột như `r`, `si`, `so`, `us`, `sy`, `id` và `wa` cung cấp các góc nhìn khác nhau về tải. [Tài liệu vmstat](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Cần phân biệt:

- `swpd` là lượng swap đang dùng tại thời điểm báo cáo.
- `si/so` là hoạt động swap theo khoảng thời gian tương ứng.
- CPU bận có thể đến từ công việc hữu ích, nén/giải nén hoặc nhiều nguồn khác.
- I/O wait thấp không chứng minh không có áp lực bộ nhớ, nhất là khi nguồn swap ở RAM.

Trong cấu hình có zram, không lấy một con số `si/so` làm số byte SSD đã ghi. Muốn kết luận về thiết bị lưu trữ vật lý, cần xem thêm số liệu I/O của đúng thiết bị và các nguồn lưu lượng khác trên nó.

### Đọc PSI nếu kernel cung cấp

```bash
cat /proc/pressure/memory
cat /proc/pressure/cpu
cat /proc/pressure/io
```

PSI phản ánh thời gian tác vụ bị đình trệ do tài nguyên. Với memory, `some` và `full` giúp phân biệt mức ảnh hưởng; `avg10`, `avg60`, `avg300` là các cửa sổ thời gian khác nhau. Chúng không phải phần trăm dung lượng RAM đã dùng. [Tài liệu Pressure Stall Information](https://docs.kernel.org/accounting/psi.html).

Không đặt một con số PSI duy nhất thành chuẩn cho mọi dịch vụ. So sánh với đường cơ sở của máy và mục tiêu độ trễ. Một spike ngắn trong tác vụ nền có ý nghĩa khác một giai đoạn kéo dài khiến toàn bộ ứng dụng tương tác bị treo.

Nếu các file PSI không tồn tại hoặc không đọc được, ghi rõ hạn chế quan sát. Không thay đổi kernel hoặc quyền hệ thống chỉ để bắt đầu bài thực hành cơ bản.

### Độ trễ ứng dụng vẫn là chỉ tiêu chính

Một phép thử có thể có tỷ lệ nén tốt hơn nhưng trải nghiệm kém hơn nếu CPU phải xử lý quá nhiều. Với tải tương tác, ghi lại thời gian hoàn thành thao tác người dùng. Với dịch vụ, theo dõi thời gian phản hồi và tỷ lệ lỗi theo cách hệ thống đã có.

Không kết luận “zram hiệu quả” chỉ vì:

- `SwapTotal` tăng.
- Tỷ lệ nén cao ở một thời điểm.
- `free` hiển thị nhiều RAM trống hơn sau khi đã đóng bớt ứng dụng.
- Không có OOM trong một lần thử rất ngắn.
- SSD có ít ghi hơn trong khi tác vụ cần làm cũng đã hoàn thành ít hơn.

Các kết quả cần được đặt trong cùng tải và mục tiêu.

## 6. Chọn phương án theo dấu hiệu của tải

| Dấu hiệu đã quan sát | Hướng ưu tiên xem xét | Điều cần tránh suy diễn |
|---|---|---|
| Một ít dữ liệu ít dùng đẩy ra swap, CPU còn dư, ổ chậm | Thử zram hoặc zswap trong môi trường kiểm soát | Mọi byte RAM sẽ nén theo cùng tỷ lệ |
| CPU đã bận liên tục, workload thiếu thời gian xử lý | Giảm tải/đồng thời, tối ưu ứng dụng; đánh giá thêm trước khi nén | Nén luôn rẻ hơn mọi I/O của máy |
| Dữ liệu nén kém, tập làm việc lớn liên tục | Tăng RAM phù hợp, giảm dữ liệu/tải, bố trí swap đĩa nếu chấp nhận độ trễ | Tăng disksize zram sẽ tạo đủ dung lượng vật lý |
| Chỉ có các đợt tăng bộ nhớ ngắn | Cân nhắc nguồn swap đĩa hoặc cấu hình nén có dự phòng | Swap sẽ đáp ứng một đợt tăng vô hạn |
| Máy trạm mở nhiều ứng dụng ít tương tác đồng thời | Thử nén và đo thời gian chuyển lại ứng dụng | Nguồn dùng nhiều swap hơn là nguồn chậm hơn |
| Dịch vụ trong container bị giới hạn riêng | Xem cấu hình tài nguyên của dịch vụ/host | Thêm swap ở host tự bỏ giới hạn của container |
| Cần hibernation | Lập kế hoạch swap lưu trữ và resume riêng | Zram RAM thuần lưu được ảnh sau khi tắt điện |

Đây là hướng điều tra, không phải một bộ preset. Một máy có thể cần kết hợp giảm tải, thêm RAM và một nguồn swap được quản lý tốt.

### Các lựa chọn giảm nhu cầu bộ nhớ

Trước khi điều chỉnh mức nén, xác định có thể:

- Giảm số công việc chạy đồng thời hoặc kích thước batch.
- Giới hạn cache ứng dụng bằng cấu hình mà ứng dụng hỗ trợ.
- Tắt các dịch vụ không còn dùng sau khi xác định ảnh hưởng.
- Chọn môi trường desktop hoặc ứng dụng phù hợp với khả năng phần cứng.
- Sửa nguyên nhân tăng bộ nhớ bất thường thay vì kéo dài thời gian trước lỗi.
- Chuyển tác vụ lớn sang máy khác hoặc nâng cấp RAM khi phù hợp.

Không đóng dịch vụ quan trọng chỉ vì nó đứng đầu danh sách bộ nhớ. Cần hiểu vai trò dịch vụ và mục tiêu của máy trước khi giảm tải.

## 7. Kết hợp zram với swap trên đĩa

Một thiết kế thường được xem xét là giữ zram ưu tiên cao hơn và swap trên đĩa ưu tiên thấp hơn. Thiết kế này có thể cung cấp một nguồn nén ở RAM cùng một nguồn backing trên lưu trữ, nhưng cần hiểu giới hạn của ý nghĩa “ưu tiên”.

Ví dụ trạng thái **giả định**, không phải lệnh thay cấu hình:

```text
NAME        TYPE      SIZE USED PRIO
/dev/zram0  partition   1G 400M  100
/swapfile   file        2G 100M   10
```

Trong bảng này, zram có ưu tiên cao hơn. Quy tắc ưu tiên ảnh hưởng việc chọn nguồn cho các trang được cấp swap; nó không phải lệnh di chuyển ngay toàn bộ dữ liệu đã có ở nguồn khác. [Ưu tiên swap trong kernel](https://man7.org/linux/man-pages/man2/swapon.2.html).

### Swap đĩa thứ hai không tự trở thành backing_dev của zram

Có hai bố trí cần tách:

```text
Bố trí A: hai nguồn swap độc lập
  - /dev/zramN
  - swapfile hoặc phân vùng trên đĩa

Bố trí B: một thiết bị zram có writeback được thiết kế riêng
  - /dev/zramN
  - backing device gắn với thiết bị đó
```

Trong bố trí A, không được nói rằng “trang đang nằm trong zram tự chảy xuống swapfile khi zram đầy”. Hệ thống có nhiều nguồn swap, còn dữ liệu ở mỗi nguồn và cách thu hồi vẫn theo cơ chế bộ nhớ của kernel.

Bố trí B là tính năng riêng, phụ thuộc hỗ trợ của kernel và cấu hình writeback. Nó liên quan tài nguyên block, chính sách ghi và vòng đời dữ liệu. Đây không phải việc thêm một dòng swapfile vào fstab, và nằm ngoài phần thiết lập cơ bản của bài.

Trong bài thực hành, thiết bị zram không có cấu hình writeback. Khi mô tả kết quả, dùng đúng phạm vi “zram RAM thuần bổ sung cùng swap gốc”.

### Priority không bảo đảm tránh mọi lỗi ghi hoặc hết bộ nhớ

Nếu đã đặt giới hạn RAM của zram và thiết bị không thể nhận thêm dữ liệu, không lấy một nguồn swap ưu tiên thấp hơn làm bảo đảm rằng mọi lỗi ghi đều được chuyển hướng êm đẹp. Cần đánh giá hành vi trên kernel và tải cụ thể, cùng độ trễ và áp lực bộ nhớ của cả máy.

Cũng không nên tăng priority khi chưa đọc các nguồn có sẵn. Một số máy có zram, nguồn mã hóa hoặc thiết bị lưu trữ khác đã được đặt thứ tự có chủ đích. Một giá trị `100` trong ví dụ không phải mặc định nên áp lên mọi hệ thống.

### Có nên cùng bật zswap và zram?

Đây là quyết định về nhiều lớp nén, không phải một thao tác “bật thêm tính năng luôn có lợi”. Cần kiểm tra kernel, nguồn swap phía dưới và hành vi thực tế của đường đi dữ liệu trước khi kết luận.

Để học và so sánh, chọn một bố trí rõ ràng ở mỗi phép thử. Ghi nhận trạng thái zswap trước khi thêm zram. Nếu zswap đang bật và bạn chưa có kế hoạch đánh giá lớp này, dừng ở nhánh quan sát hoặc dùng một máy ảo đã được chuẩn bị cho thử nghiệm riêng.

Bài không yêu cầu tắt zswap trên máy thật. Cũng không khẳng định mọi cấu hình kết hợp đều sai; chỉ không dùng một cấu hình chưa hiểu để suy ra riêng tác động của zram.

## 8. Thực hành nhỏ: zram tạm thời trên máy ảo

Mục tiêu ở đây là học vòng đời **tạo thiết bị → cấu hình → khởi tạo swap → kích hoạt → quan sát → tắt → reset**. Một thử nghiệm thiết lập thành công chưa phải benchmark hiệu năng.

### Điều kiện bắt buộc của nhánh này

Chỉ áp dụng khi đã xác nhận:

- Là máy ảo Ubuntu riêng, có `sudo` và console khôi phục.
- Máy không đang thiếu bộ nhớ, không có tải quan trọng.
- Có sẵn `zramctl`, `mkswap`, `swapon` và `swapoff`.
- Chưa có thiết bị zram trong sysfs và chưa có nguồn zram hoạt động.
- Không có generator, dịch vụ, script hoặc hệ thống quản lý cấu hình đang tạo zram.
- Kernel có hỗ trợ zram và bạn được phép nạp module tương ứng.
- Trạng thái zswap đã được xác định; phép thử này dùng máy ảo được chuẩn bị không bật lớp zswap.
- Các nguồn swap đang có được ghi nhận và sẽ giữ nguyên.

Nếu một điều kiện không đạt, thực hiện phần quan sát và bài phân tích số liệu thay vì cố dọn môi trường bằng cách reset mọi thiết bị zram.

Không cài đồng thời nhiều trình quản lý để “bảo đảm có zram”. Nếu thiếu công cụ, chuẩn bị máy ảo bằng quy trình quản lý gói của môi trường trước rồi kiểm kê lại toàn bộ trạng thái.

### Bước 1: Ghi đường cơ sở

```bash
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO
zramctl
ls -d /sys/block/zram*
systemctl list-units --all '*zram*' '*zramswap*' --no-pager
```

Giữ kết quả để so sánh sau khi gỡ. Chọn trước một priority cho nguồn thử nghiệm dựa trên các nguồn có sẵn. Trong ví dụ, `100` chỉ áp dụng khi đã rà soát và chấp nhận thứ tự này.

### Bước 2: Nạp module

```bash
sudo modprobe zram
```

Đọc kết quả. Nếu kernel không có module phù hợp hoặc môi trường không cho nạp, dừng nhánh này. Không tải module không rõ nguồn gốc hoặc đổi chính sách bảo vệ máy để hoàn thành bài.

Sau khi lệnh thành công, kiểm tra lại:

```bash
ls -d /sys/block/zram*
zramctl
```

Thiết bị mới có thể tồn tại nhưng chưa có dung lượng logic. Không tự suy ra rằng `/dev/zram0` luôn là tên cần dùng trong mọi máy.

### Bước 3: Tạo cấu hình 256 MiB và giữ đúng tên thiết bị

Các bước sau dùng **cùng một phiên shell** để giữ biến chỉ đến thiết bị mới. Gán tên biến có phạm vi riêng cho bài:

```bash
if zram_lab_device=$(sudo zramctl --find --size 256M); then
    printf 'Thiết bị zram thực hành: %s\n' "$zram_lab_device"
else
    printf 'Tạo zram thất bại; dừng bài thực hành.\n' >&2
fi
```

Nếu nhánh lỗi xảy ra, dừng; không chạy các bước dưới. Nếu thành công, đối chiếu giá trị vừa in với sysfs, thông tin block và danh sách swap:

```bash
printf '%s\n' "$zram_lab_device"
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS "$zram_lab_device"
zramctl --output NAME,DISKSIZE,DATA,COMPR,TOTAL
swapon --show=NAME,TYPE,SIZE,USED,PRIO
```

Biến phải chứa chính đường dẫn `/dev/zramN` mới do thao tác vừa thành công trả về, không phải tên ổ đĩa khác, giá trị rỗng hoặc tên lấy từ ví dụ. Đọc kỹ trước lệnh khởi tạo.

256 MiB là dung lượng logic để học thao tác, không phải yêu cầu dành ngay 256 MiB RAM cho dữ liệu. Bài giữ bộ nén mặc định của kernel; không cần chọn thuật toán khi mới học vòng đời thiết bị.

Lệnh `--find --size` đã thay đổi trạng thái. Không chạy lại nó mỗi lần muốn xem kết quả: có thể nhận một thiết bị khác và làm mất mối liên hệ với nguồn đang thử.

### Bước 4: Khởi tạo swap trên đúng thiết bị vừa tạo

Chỉ khi đã xác nhận biến và thiết bị mới:

```bash
sudo mkswap "$zram_lab_device"
```

Lệnh này ghi cấu trúc swap. Đừng dùng nó trên nguồn zram đã hoạt động của một công cụ khác. Nếu xuất hiện cảnh báo bất ngờ hoặc lệnh thất bại, dừng để kiểm tra.

Sau khi khởi tạo thành công, kích hoạt theo priority đã được chấp nhận ở bước chuẩn bị:

```bash
sudo swapon --priority 100 "$zram_lab_device"
```

Đọc kết quả rồi kiểm tra:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
zramctl --output NAME,DISKSIZE,DATA,COMPR,TOTAL
free -h
```

Cần thấy nguồn zram mới với dung lượng khoảng 256 MiB và thứ tự ưu tiên dự kiến. Dung lượng swap sử dụng được có thể nhỏ hơn dung lượng logic một chút do phần quản lý swap.

Giữ nguyên các nguồn ban đầu. `USED` bằng 0 vẫn là kết quả hợp lệ của bài học kích hoạt: chưa có lý do để ép kernel đưa trang vào nguồn mới.

### Bước 5: Quan sát dưới tải thông thường

Nếu máy ảo có một tác vụ nhỏ đại diện đã được cho phép, chạy tác vụ trong giới hạn đã chuẩn bị và quan sát:

```bash
vmstat 1 6
zramctl --output NAME,DISKSIZE,DATA,COMPR,TOTAL
swapon --show=NAME,TYPE,SIZE,USED,PRIO
```

Không dùng công cụ cấp phát hết RAM, không ghi dữ liệu tùy ý trực tiếp lên thiết bị đang dùng làm swap và không làm bài kiểm tra OOM. Việc zram chưa nhận nhiều dữ liệu chỉ nói rằng phép quan sát này chưa đủ để đánh giá nén ở tải đáng kể.

### Bước 6: Tắt đúng nguồn trước khi reset

Đọc lại bộ nhớ và danh sách swap. Khi tải và bộ nhớ cho phép, dùng đúng biến của phiên shell đã xác minh:

```bash
sudo swapoff "$zram_lab_device"
```

Sau đó:

```bash
swapon --show=NAME,TYPE,SIZE,USED,PRIO
free -h
```

Nếu tắt thất bại, giữ nguyên thiết bị. Không tiếp tục reset, không tháo module và không dùng `swapoff -a`. Việc tắt swap có thể thất bại khi thiếu bộ nhớ; không coi một lần đọc `USED = 0` trước đó là bảo đảm. [Tài liệu swapoff](https://man7.org/linux/man-pages/man8/swapon.8.html).

Chỉ khi lệnh tắt thành công và nguồn đã vắng khỏi danh sách runtime, reset đúng thiết bị thực hành:

```bash
sudo zramctl --reset "$zram_lab_device"
```

Xem lại:

```bash
zramctl
swapon --show=NAME,TYPE,SIZE,USED,PRIO
```

Reset đưa thiết bị về trạng thái chưa có dung lượng cấu hình và giải phóng vùng nhớ được nó giữ. Thiết bị block/sysfs vẫn có thể còn hiện diện; điều đó không đồng nghĩa swap còn hoạt động. Không cần tháo module toàn hệ thống để hoàn thành bước gỡ thử nghiệm.

Nếu phiên shell đã mất, biến có thể không còn. Phải nhận diện lại đúng nguồn từ hồ sơ và trạng thái trước khi có lệnh ghi; không gán bừa `/dev/zram0` rồi reset.

### Mức kết luận sau bài thử

Khi hoàn tất, có thể ghi:

> Đã tạo và kích hoạt một nguồn zram 256 MiB ở runtime trên máy ảo; đã giữ các nguồn swap gốc. Đã tắt nguồn mới thành công và reset đúng thiết bị. Chưa đánh giá hiệu năng ở tải đại diện và chưa cấu hình duy trì qua boot.

Đây là kết luận phù hợp với phạm vi của phép thử.

## 9. Duy trì zram qua boot bằng một công cụ quản lý

Thiết bị zram RAM thuần không giữ dữ liệu sau khi máy tắt. Muốn nó trở lại làm swap ở lần boot sau, hệ thống cần tạo lại thiết bị, đặt tham số, khởi tạo swap và kích hoạt theo đúng thứ tự.

Chỉ thêm một dòng `/dev/zram0` vào fstab chưa cung cấp đầy đủ vòng đời ấy. Cũng không dùng UUID tạm được tạo bên trong thiết bị như một định danh ổ đĩa bền vững qua các lần tái tạo.

### Chọn cơ chế đã được môi trường sử dụng

Nếu Ubuntu đã có một dịch vụ quản lý zram phù hợp, đọc cấu hình của chính dịch vụ đó. Không chuyển công cụ quản lý trong lúc còn nguồn hoạt động mà chưa lập kế hoạch tắt và chuyển giao.

Một lựa chọn trên một số bản Ubuntu là package `systemd-zram-generator`. Ví dụ, kho Ubuntu 24.04 có package này; điều đó không chứng minh mọi image Ubuntu đều đã cài hay bật nó. [Thông tin package của Ubuntu](https://packages.ubuntu.com/en/noble/systemd-zram-generator).

Kiểm tra tại máy:

```bash
apt-cache policy systemd-zram-generator
dpkg-query -W systemd-zram-generator
```

Nếu chọn phương án này trong máy ảo và có candidate từ nguồn gói tin cậy đã cấu hình, bước cài đặt là:

```bash
sudo apt install systemd-zram-generator
```

Đọc kế hoạch cài đặt trước khi chấp nhận. Nếu máy đã có cơ chế zram khác, không dùng lệnh này để tạo thêm cơ chế thứ hai. Sau khi cài, kiểm kê lại trạng thái: package hoặc cấu hình vendor có thể đã tạo hành vi khác với giả định trước cài đặt.

### Ví dụ cấu hình có phạm vi rõ

Phần sau chỉ dành cho máy ảo mà bạn đã:

- Kết thúc bài thử thủ công và xác nhận nguồn thử đã tắt, reset.
- Chọn zram-generator làm cơ chế duy nhất quản lý thiết bị.
- Đọc cấu hình chính và drop-in có hiệu lực; không có mục khác sở hữu `zram0`.
- Lưu bản sao nếu sẽ sửa cấu hình hiện có.
- Chọn kích thước và thứ tự ưu tiên phù hợp với phép thử.

Ví dụ một cấu hình đơn giản trong `/etc/systemd/zram-generator.conf`:

```ini
[zram0]
zram-size = ram / 4
swap-priority = 100
```

`ram / 4` ở đây là dung lượng logic bằng một phần tư biến RAM mà generator dùng trong biểu thức, không phải quy tắc khuyến nghị cho mọi máy. Nó cũng không phải giới hạn RAM thực dùng của thiết bị. Ví dụ không chỉ định bộ nén để giữ mặc định của kernel và không cấu hình writeback.

Nếu file đã tồn tại, chỉnh đúng section sau khi đã sao lưu; không ghi đè toàn bộ các section khác. Nếu có drop-in, cần xét thứ tự ưu tiên cấu hình thay vì giả định file chính luôn thắng. [Cấu hình zram-generator](https://manpages.debian.org/bookworm/systemd-zram-generator/zram-generator.conf.5.en.html).

### Nạp lại và kích hoạt có đích

Sau khi lưu cấu hình phù hợp:

```bash
sudo systemctl daemon-reload
systemctl cat dev-zram0.swap
systemctl cat systemd-zram-setup@zram0.service
```

Đọc unit vừa được tạo và quan hệ với dịch vụ setup. Nếu không có unit như dự kiến, xem lỗi generator/cấu hình trước khi tiếp tục; không tự chạy `mkswap` để che lỗi quản lý.

Khi trạng thái cho phép, kích hoạt unit swap đã xác minh:

```bash
sudo systemctl start dev-zram0.swap
```

Kiểm tra:

```bash
systemctl status dev-zram0.swap --no-pager
systemctl status systemd-zram-setup@zram0.service --no-pager
swapon --show=NAME,TYPE,SIZE,USED,PRIO
zramctl --output NAME,DISKSIZE,DATA,COMPR,TOTAL
```

Generator tạo unit và quan hệ để hệ thống thiết lập thiết bị khi boot; không cần tự tạo thêm script `mkswap` hay một dòng fstab cho cùng thiết bị. [Cơ chế hoạt động của zram-generator](https://manpages.debian.org/bookworm/systemd-zram-generator/zram-generator.8.en.html).

Không chạy `systemctl enable` theo thói quen trên unit được generator tạo nếu công cụ không yêu cầu. Cấu hình của generator là nơi mô tả thiết bị cần có; trạng thái enabled của một dịch vụ thông thường không thay thế việc đọc cấu hình đó.

### Kiểm chứng boot và hoàn tác cấu hình quản lý

Trong một lần reboot đã được cho phép, kiểm tra lại trạng thái của unit, thiết bị và nguồn swap. Ghi nhận `boot_id` hoặc thời điểm boot để chứng minh đang quan sát phiên mới:

```bash
cat /proc/sys/kernel/random/boot_id
uptime -s
swapon --show=NAME,TYPE,SIZE,USED,PRIO
zramctl
```

Khi chưa reboot, chỉ ghi rằng cấu hình đã lưu và nguồn hoạt động ở runtime. Không gọi đó là kết quả đã kiểm chứng qua boot.

Khi muốn gỡ cấu hình generator:

1. Xác định đúng section hoặc file cấu hình do phép thử tạo, cùng bản sao trước sửa.
2. Đánh giá đủ bộ nhớ và tải trước khi yêu cầu dừng nguồn.
3. Dừng unit swap và dịch vụ setup đúng thiết bị theo công cụ quản lý.
4. Đọc kết quả và xác nhận nguồn đã tắt; không tiếp tục thao tác phá trạng thái nếu việc dừng thất bại.
5. Khôi phục cấu hình trước thử hoặc bỏ đúng section được thêm.
6. Nạp lại systemd và kiểm tra không có cấu hình khác tiếp tục tạo thiết bị.
7. Nếu có lịch boot kiểm chứng, xác nhận trạng thái mong muốn ở phiên sau.

Với generator này, dừng dịch vụ setup liên quan đến reset thiết bị; vì vậy không thực hiện trên một nguồn còn đang cần cho bộ nhớ của máy. Trên hệ thống đã có nhiều thiết bị, gỡ một phép thử không đồng nghĩa gỡ package hoặc tắt mọi thiết bị.

## 10. Chọn kích thước và thuật toán thế nào?

### Bắt đầu bằng ngân sách và tải

Khi có dữ liệu đo, hỏi:

- Tập làm việc thường xuyên có vừa RAM vật lý không?
- Bao nhiêu dữ liệu ít dùng có thể hưởng lợi từ nén?
- CPU có thời gian rảnh trong đúng giai đoạn máy thiếu bộ nhớ không?
- Tỷ lệ nén và `TOTAL` thay đổi thế nào dưới tải đại diện?
- Có nguồn swap lưu trữ dự phòng không và độ trễ của nguồn đó có chấp nhận được không?
- Máy có yêu cầu hibernation hoặc giới hạn tài nguyên riêng của dịch vụ không?

Một kích thước logic nhỏ để thử là lựa chọn học tập. Để vận hành, tăng dần có kiểm soát và đo sau mỗi thay đổi; không lấy dung lượng logic lớn nhất công cụ cho phép làm mục tiêu.

Đừng dùng “gấp đôi RAM” như một định luật. Một tỷ lệ nén giả định không thể bảo đảm kiểu dữ liệu của máy luôn đáp ứng tỷ lệ đó.

### Thuật toán là một đánh đổi khác

Tùy kernel và module có sẵn, bạn có thể có các thuật toán với đánh đổi tốc độ và mức nén khác nhau. Thuật toán tốt hơn theo dung lượng có thể dùng nhiều CPU hơn; thuật toán phù hợp trên một CPU mạnh có thể không phù hợp trên máy cũ.

Quan sát thuật toán được chọn cho một thiết bị **đã nhận diện đúng** qua cột của `zramctl` hoặc thuộc tính tương ứng trong sysfs. Dấu ngoặc vuông trong danh sách `comp_algorithm` cho biết lựa chọn hiện tại theo giao diện kernel.

Không thay thuật toán ngay trên thiết bị swap đang hoạt động bằng cách reset nó. Với nhiều cấu hình, cần dừng và reset thiết bị trước khi đổi tham số; đây là một thay đổi có thể tác động bộ nhớ. Lập kế hoạch cho vòng đời thiết bị thay vì xem đổi thuật toán là chỉnh một nhãn hiển thị.

Bài không cung cấp một tên thuật toán “tốt nhất”. Giữ mặc định là cách tách bớt biến số trong lần đầu thử.

### Swappiness không phải ngưỡng phần trăm RAM

`vm.swappiness` mô tả đánh đổi tương đối giữa chi phí swapping và paging filesystem theo cách kernel sử dụng. Nó không có nghĩa “RAM dùng đến X% thì bật swap”. Tài liệu kernel hiện mô tả khoảng 0–200 và lưu ý giá trị phù hợp phụ thuộc tải; swap ở RAM có thể làm thay đổi đánh đổi này. [Tài liệu swappiness](https://docs.kernel.org/admin-guide/sysctl/vm.html#swappiness).

Bạn có thể đọc giá trị hiện tại:

```bash
sysctl vm.swappiness
```

Bài thực hành giữ giá trị đó. Không đồng thời đổi kích thước zram, bộ nén, priority và swappiness rồi gán mọi cải thiện cho một thay đổi duy nhất.

Đặt swappiness về 0 cũng không tương đương với tắt mọi nguồn swap. Nếu mục tiêu là tắt một nguồn, phải quản lý đúng trạng thái của nguồn đó; nếu mục tiêu là điều chỉnh hành vi thu hồi, cần một phép thử riêng.

## 11. Thiết kế phép so sánh trước và sau

### Chọn tải đại diện và mục tiêu trước khi thử

Ví dụ một máy trạm nhỏ có công việc lặp được:

1. Mở cùng tập tài liệu và ứng dụng.
2. Chạy một tác vụ nền có quy mô đã giới hạn.
3. Thực hiện cùng một chuỗi chuyển ứng dụng.
4. Ghi thời gian thao tác và trạng thái tài nguyên.
5. Dừng nếu vượt ngưỡng độ trễ hoặc áp lực đã định.

Không đổi tập dữ liệu giữa hai cấu hình. Không tăng độ khó chỉ ở một bên rồi kết luận về công nghệ. Ghi nhận ảnh hưởng cache nóng/lạnh và các tải nền; nếu không kiểm soát được, nêu giới hạn của kết quả.

### Giữ một bảng nhỏ đủ để quyết định

| Nhóm số liệu | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Kernel và công cụ quản lý | Phiên bản/trạng thái | Phiên bản/trạng thái |
| Cấu hình nguồn swap | Tên, kích thước, priority | Tên, kích thước, priority |
| zswap | Trạng thái có thật | Trạng thái có thật |
| Tải thực hiện | Tập dữ liệu, số tác vụ | Cùng quy mô |
| Độ trễ thao tác/dịch vụ | Giá trị quan sát | Giá trị quan sát |
| Zram nếu có | DATA, COMPR, TOTAL | DATA, COMPR, TOTAL |
| Bộ nhớ và PSI | Mẫu theo cùng giai đoạn | Mẫu theo cùng giai đoạn |
| CPU và I/O | Mẫu theo cùng giai đoạn | Mẫu theo cùng giai đoạn |
| Lỗi/OOM/đứng máy | Thông báo và thời điểm | Thông báo và thời điểm |

Với zram chưa có dữ liệu hoặc mẫu quá ngắn, các ô đo nén có thể không đủ ý nghĩa. Ghi “chưa đủ dữ liệu” thay vì chia cho 0 hoặc đưa ra tỷ lệ vô hạn.

### Đưa ra kết luận trong phạm vi đã đo

Một kết luận tốt có dạng:

> Với tải đã mô tả, cấu hình mới giảm thời gian chuyển ứng dụng theo số liệu quan sát, CPU vẫn trong giới hạn chấp nhận và không có dấu hiệu áp lực kéo dài. Chưa đánh giá tải dữ liệu lớn hơn và chưa xác minh qua boot.

Hoặc:

> Tỷ lệ nén có lợi về dung lượng, nhưng độ trễ tác vụ tăng khi CPU bận. Giữ cấu hình cũ và giảm số tác vụ đồng thời để đánh giá tiếp.

Cả hai đều là kết quả hữu ích. Mục tiêu là chọn cấu hình phục vụ công việc, không phải chứng minh zram luôn thắng.

## 12. Giới hạn và các hiểu lầm cần tránh

### Zram không thay thế khả năng lưu trữ sau mất điện

Zram RAM thuần mất dữ liệu khi mất trạng thái RAM. Nó không thể là nơi duy nhất giữ ảnh hibernation để đọc lại sau khi tắt điện.

Nếu máy cần hibernation, phải có phương án lưu ảnh và resume phù hợp trên lưu trữ, cùng đủ dung lượng khả dụng và cơ chế mã hóa tương thích. Việc zram đã xuất hiện trong danh sách swap không xác minh các điều kiện đó. [Tài liệu kernel về swap suspend](https://docs.kernel.org/power/swsusp.html).

Không thử ngủ đông trên máy công việc chỉ để xem cấu hình swap mới có “hoạt động” không. Đây là một tính năng có quy trình kiểm chứng riêng.

### Nén không phải mã hóa

Zram giữ dữ liệu ở RAM trong mô hình cơ bản, nhưng nén dữ liệu không tạo bảo đảm bí mật của mật mã. Đừng coi việc dùng một thuật toán nén là thay thế quyền truy cập, mã hóa lưu trữ hoặc bảo vệ hệ thống.

Nếu vẫn có swap đĩa, đánh giá bảo vệ dữ liệu của nguồn đĩa đó. Nếu sử dụng writeback, dữ liệu có thể đi ra thiết bị backing theo thiết kế. Không mô tả một cấu hình như “không ghi ra đĩa” chỉ vì nó có thêm zram.

### Thêm swap ở host chưa bỏ giới hạn của dịch vụ

Một dịch vụ hoặc container có thể có giới hạn bộ nhớ/swap riêng. Trong cgroup v2, `memory.swap.max` là một giới hạn riêng cho việc sử dụng swap; khả năng còn swap toàn hệ thống không tự gỡ giới hạn đó. [Bộ điều khiển bộ nhớ cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Khi một dịch vụ bị kết thúc, cần xác định đó là OOM toàn máy, sự kiện trong cgroup hay hành động của một cơ chế quản lý khác. Không bật thêm zram rồi xem mọi loại kết thúc tiến trình đều đã được xử lý.

### “Swap đã dùng” khác “máy đang thrashing”

Dữ liệu lạnh còn ở swap không tự chứng minh máy đang phải chuyển trang qua lại liên tục. Cần xem hoạt động theo thời gian, PSI, CPU, I/O và độ trễ công việc.

Ngược lại, máy có ít swap dùng nhưng áp lực bộ nhớ nghiêm trọng vẫn có thể xảy ra do kiểu cấp phát, giới hạn riêng hoặc những vùng nhớ không phù hợp để swap. Một con số không thay thế toàn bộ chẩn đoán.

### Đừng xóa/reset nguồn vì nó “còn trống”

Reset thiết bị có nghĩa phá bỏ trạng thái dữ liệu của thiết bị đó. Khi đang dùng làm swap hoặc filesystem, việc dùng `zramctl --reset` không phải một thao tác dọn cache vô hại.

Trong bài thử có sở hữu rõ, phải tắt đúng nguồn và kiểm tra thành công trước. Trên máy đang được quản lý, thao tác qua công cụ sở hữu vòng đời và đọc kết quả dừng.

### Những dấu hiệu cần dừng thay đổi

| Dấu hiệu | Cách phản ứng phù hợp |
|---|---|
| Phát hiện có nguồn zram không nằm trong hồ sơ | Xác định chủ sở hữu trước khi sửa |
| CPU tăng và tác vụ chậm rõ dưới cùng tải | Dừng tăng mức nén, đánh giá lại phương án |
| Tăng lỗi đọc/ghi hoặc thông báo cấp phát | Giữ log và trạng thái; xử lý nguyên nhân |
| Bộ nhớ/PSI xấu đi kéo dài | Giảm tải hoặc hoàn tác theo kế hoạch |
| Tắt swap thất bại | Giữ nguồn nguyên vẹn và hoãn reset |
| Unit của nhiều cơ chế cùng dùng một thiết bị | Lập kế hoạch chuyển giao về một cơ chế quản lý |
| Kết quả đo không lặp được | Ghi hạn chế, chưa đưa cấu hình thành chuẩn |

Hoàn tác cũng là một thao tác có điều kiện. Không tắt hết swap khi máy đang thiếu bộ nhớ chỉ để đưa nó “về như cũ” ngay lập tức.

## 13. Bài tập tình huống

Các số liệu sau là dữ liệu học tập giả định. Không cần tạo áp lực tương ứng trên máy để trả lời.

### Tình huống A: Đọc số liệu dung lượng

Máy trạm có 2 GiB RAM vật lý. Một nguồn zram có:

| Thông số | Giá trị |
|---|---:|
| DISKSIZE | 1.024 MiB |
| DATA | 768 MiB |
| COMPR | 256 MiB |
| TOTAL | 300 MiB |

Yêu cầu:

1. Tính tỷ lệ `DATA/COMPR`.
2. Tính tỷ lệ `DATA/TOTAL`.
3. Tính chênh lệch lưu trữ minh họa giữa dữ liệu gốc và TOTAL.
4. Đánh giá câu “máy đã có 3 GiB RAM”.
5. Nêu hai số liệu ngoài tỷ lệ nén cần có trước khi kết luận cấu hình tốt.

### Tình huống B: Nén tốt nhưng ứng dụng chậm hơn

Hai phép quan sát cùng tải có kết quả:

| Hạng mục | Cấu hình cũ | Cấu hình thử zram |
|---|---:|---:|
| Trung vị thời gian thao tác tương tác | 0,8 giây | 1,5 giây |
| DATA/TOTAL của zram | Không có | 2,8 |
| CPU bận trong giai đoạn quan sát | 55% | 94% |
| Lỗi ứng dụng quan sát được | 0 | 0 |

Mục tiêu đã đặt là thao tác thường dùng phản hồi trong khoảng dưới 1 giây.

Yêu cầu:

1. Có đạt mục tiêu theo dữ liệu này không?
2. Vì sao tỷ lệ 2,8 chưa đủ để chấp nhận cấu hình?
3. Có được kết luận mọi tải đều chậm hơn khi dùng zram không?
4. Nêu hướng điều tra tiếp theo mà không tăng thêm nhiều biến số.

### Tình huống C: Hai nguồn swap và lời giải thích sai

Trạng thái đang có:

```text
NAME        TYPE      SIZE USED PRIO
/dev/zram0  partition   1G 700M  100
/swapfile   file        2G 300M   10
```

Người vận hành nói:

> Swapfile chính là backing device của zram, nên 700 MiB trong zram sẽ tự động được chép sang swapfile khi chạm ngưỡng.

Yêu cầu:

1. Từ bảng trên, có đủ bằng chứng cho lời giải thích đó không?
2. Phân biệt hai nguồn swap độc lập với writeback của zram.
3. Nêu ý nghĩa đúng của priority trong bảng.
4. Nêu vì sao không cần tắt swapfile để làm cho bảng “chỉ còn zram”.

### Tình huống D: Xung đột trình quản lý

Một máy đã có `systemd-zram-generator` cấu hình `zram0`. Sau đó người học thêm một script boot thủ công cũng dùng `/dev/zram0`, rồi chạy `mkswap` mỗi lần đăng nhập để “chắc chắn swap hoạt động”.

Yêu cầu:

1. Chỉ ra vấn đề về vòng đời và quyền sở hữu thiết bị.
2. Vì sao chạy lại `mkswap` không phải lệnh kiểm tra trạng thái?
3. Nêu các thông tin cần đọc trước khi sửa cấu hình.
4. Đề xuất trạng thái đích về số cơ chế quản lý một thiết bị.

### Tình huống E: Muốn gỡ nhưng swapoff thất bại

Nguồn zram được tạo trong bài thử. Máy sau đó có thêm tải chưa dự kiến. `swapoff` trả lỗi bộ nhớ và `swapon --show` vẫn liệt kê nguồn zram.

Yêu cầu:

1. Có được chạy `zramctl --reset` không?
2. Có nên dùng `swapoff -a` để thử lại mạnh hơn không?
3. Nêu trạng thái cần ghi trong báo cáo.
4. Nêu cách đi tiếp để vẫn giữ khả năng khôi phục.

### Tình huống F: Chọn phương án cho hai máy khác nhau

Máy thứ nhất có 2 GiB RAM, ổ lưu trữ chậm, CPU còn dư trong lúc chuyển lại các ứng dụng ít dùng. Máy thứ hai có 2 GiB RAM, CPU gần bão hòa trong một tác vụ xử lý dữ liệu khó nén và tác vụ đó cần giữ tập dữ liệu lớn trong thời gian dài.

Yêu cầu:

1. Nêu hướng thử phù hợp hơn cho máy thứ nhất.
2. Nêu những phương án cần ưu tiên điều tra trên máy thứ hai.
3. Giải thích vì sao không cấp cùng một preset zram cho cả hai chỉ dựa vào RAM.
4. Nêu bằng chứng cần thu trước khi đưa lựa chọn thành cấu hình lâu dài.

## 14. Hướng dẫn tự đối chiếu

### Tình huống A

Các phép tính:

```text
DATA/COMPR = 768 / 256 = 3,00

DATA/TOTAL = 768 / 300 = 2,56

Chênh lệch minh họa = 768 - 300 = 468 MiB
```

Máy vẫn có 2 GiB RAM vật lý. Dung lượng logic zram 1 GiB không cộng thành RAM vật lý mới. Con số 468 MiB chỉ diễn giải phần dữ liệu của ví dụ, không hứa hẹn `MemAvailable` tăng đúng từng ấy.

Cần đo thêm ít nhất CPU và độ trễ công việc; PSI, hoạt động swap/I/O, lỗi và mức biến động của TOTAL cũng hữu ích.

### Tình huống B

Theo số liệu quan sát, cấu hình thử chưa đạt mục tiêu thao tác dưới 1 giây. Tỷ lệ nén tốt về dung lượng không bù được việc chỉ tiêu cần phục vụ đã xấu đi.

Dữ liệu chưa chứng minh mọi workload đều chậm hơn. Cần đánh giá mức lặp lại, cùng điều kiện cache/tải nền và mức bận CPU. Có thể giữ cấu hình cũ, giảm số tác vụ đồng thời hoặc thử riêng một thay đổi về kích thước/thuật toán với kế hoạch rõ; không đổi tất cả cùng lúc.

### Tình huống C

Bảng chỉ cho thấy hai nguồn swap hoạt động với priority khác nhau. Nó không chứng minh swapfile là backing device được gắn với zram.

Writeback là cấu hình riêng của zram. Hai nguồn swap độc lập không tạo lời hứa tự chép trực tiếp mọi dữ liệu giữa chúng. Priority 100 cao hơn 10 trong lựa chọn nguồn theo cơ chế swap; không phải một lịch di chuyển dữ liệu đã có.

Swapfile có thể đang phục vụ mục tiêu dự phòng hoặc chứa dữ liệu lạnh. Tắt nó cần đánh giá bộ nhớ và mục đích vận hành, không thực hiện chỉ để đầu ra gọn hơn.

### Tình huống D

Có nhiều cơ chế cùng cấu hình một thiết bị, làm thứ tự boot/đăng nhập và trạng thái dữ liệu trở nên khó dự đoán. `mkswap` ghi cấu trúc, không đọc trạng thái để xác minh.

Cần đọc cấu hình generator và drop-in, script/unit thủ công, trạng thái thiết bị, các nguồn swap và log liên quan. Trạng thái đích là một cơ chế quản lý rõ ràng cho thiết bị, có cách tạo, kích hoạt, thay đổi và tháo được kiểm soát. Việc chuyển về trạng thái ấy phải được lập kế hoạch theo khả năng tắt nguồn an toàn.

### Tình huống E

Chưa được reset. Nguồn vẫn hoạt động theo bằng chứng runtime. `swapoff -a` có phạm vi rộng hơn, có thể tác động các nguồn cần giữ và không xử lý nguyên nhân thiếu bộ nhớ.

Báo cáo cần ghi rằng việc gỡ chưa hoàn tất, có lỗi tắt nguồn và thiết bị còn dùng. Giảm hoặc dời tải theo quyền quản trị, đánh giá lại bộ nhớ rồi thực hiện vào thời điểm phù hợp. Chỉ reset sau khi tắt thành công và xác nhận đúng nguồn đã vắng khỏi runtime.

### Tình huống F

Máy thứ nhất là ứng viên để thử nén bộ nhớ trong môi trường kiểm soát: có khả năng đổi một phần I/O chậm lấy CPU còn dư. Cần đo để xác nhận.

Máy thứ hai cần ưu tiên xem xét giảm quy mô/đồng thời, tối ưu dữ liệu, thêm RAM hoặc chuyển tác vụ. Zram chưa chắc mang lại lợi ích đáng kể khi dữ liệu khó nén và CPU đang bão hòa.

Cùng 2 GiB RAM không có nghĩa cùng chi phí I/O, độ nén, CPU và độ trễ mục tiêu. Cần số liệu tải, độ trễ, tỷ lệ nén, TOTAL, CPU/PSI/I/O và một kế hoạch hoàn tác trước khi duy trì cấu hình.

## 15. Câu hỏi củng cố

1. Dữ liệu của zram RAM thuần nằm ở đâu?
2. Vì sao zswap không được xem như một thiết bị swap độc lập?
3. `DISKSIZE` khác `TOTAL` ở điểm nào?
4. Một tỷ lệ nén rất cao có chứng minh ứng dụng phản hồi nhanh hơn không?
5. Vì sao không lấy `si/so` trong cấu hình zram làm số byte SSD ghi?
6. Hai nguồn swap có priority khác nhau có đồng nghĩa đã cấu hình writeback không?
7. Tại sao không chỉ thêm một dòng fstab để thay thế toàn bộ vòng đời zram?
8. Khi nào cần dừng bài thử thủ công và chuyển sang nhánh quan sát?
9. Swappiness có phải ngưỡng phần trăm RAM dùng để bắt đầu swap không?
10. Điều kiện nào phải đạt trước khi reset nguồn zram của bài thử?

### Đáp án ngắn

1. Trong RAM của chính máy, dưới dạng được zram quản lý/nén.
2. Nó là lớp bộ đệm nén trong đường đi của swap và gắn với các nguồn swap phía dưới.
3. DISKSIZE là dung lượng logic; TOTAL phản ánh bộ nhớ được cấp cho dữ liệu và quản lý của thiết bị.
4. Không; cần đo CPU, độ trễ và áp lực của tải thật.
5. Hoạt động swap không đồng nhất với I/O lên đúng thiết bị lưu trữ vật lý trong bố trí này.
6. Không; writeback cần cấu hình riêng.
7. Vì còn cần tạo, đặt kích thước, khởi tạo và kích hoạt thiết bị đúng thứ tự ở boot.
8. Khi máy đã có thiết bị/cơ chế quản lý chưa được xác định, đang chịu tải hoặc thiếu điều kiện thực hành.
9. Không; đó là tham số về đánh đổi tương đối trong cơ chế thu hồi bộ nhớ.
10. Đúng nguồn được nhận diện, swapoff thành công và nguồn không còn hoạt động; chỉ sau đó mới reset.

## 16. Ghi nhận một quyết định có thể vận hành

Một quyết định về máy ít RAM nên nêu rõ: tải nào được phục vụ, cấu hình nào được chọn, nguồn nào do công cụ nào quản lý, lợi ích đo được là gì và phần nào chưa kiểm chứng.

Bạn không cần bật mọi cơ chế nén để có một cấu hình tốt. Có trường hợp swap đĩa được quản lý rõ cùng việc giảm tải là đủ; có trường hợp zram giúp ích; có trường hợp cần thêm RAM để đạt mục tiêu.

Khi làm việc trên Ubuntu, đối chiếu trang man cục bộ với phiên bản đã cài:

```bash
man zramctl
man swapon
man zram-generator
man zram-generator.conf
```

Hai trang cuối chỉ có khi công cụ tương ứng đã được cài. Luôn giữ báo cáo đúng bằng chứng: thiết lập thành công, vận hành tốt dưới tải đại diện và tự trở lại sau boot là ba mức kết quả cần xác minh riêng.
