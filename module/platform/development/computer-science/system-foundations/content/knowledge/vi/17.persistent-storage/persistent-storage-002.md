# Sector, block, căn chỉnh và các lớp đệm trong đường ghi

Khi một chương trình ghi dữ liệu vào tệp, dữ liệu không đi thẳng từ lệnh `write()` tới bề mặt đĩa hoặc chip nhớ. Hệ điều hành và thiết bị lưu trữ xử lý yêu cầu qua nhiều lớp: bộ đệm của ứng dụng, page cache, hệ thống tệp, lớp block I/O, driver, bộ điều khiển và cache bên trong thiết bị. Mỗi lớp có đơn vị dữ liệu và quy tắc riêng.

Muốn hiểu hiệu năng và độ bền của thao tác ghi, cần phân biệt **sector** của thiết bị, **block** của hệ thống tệp và kích thước yêu cầu I/O; hiểu vì sao căn chỉnh theo ranh giới sector vật lý quan trọng; đồng thời biết dữ liệu đang nằm ở lớp đệm nào khi một lời gọi ghi trả về.

## 1. Sector là đơn vị địa chỉ hóa của thiết bị lưu trữ

Với thiết bị lưu trữ dạng block như HDD, SSD hoặc thiết bị NVMe, hệ điều hành thường đọc và ghi dữ liệu theo các địa chỉ logic gọi là **LBA (Logical Block Address)**. Sector là đơn vị dữ liệu gắn với cách thiết bị công bố khả năng địa chỉ hóa này.

Hai kích thước sector cần phân biệt:

- **Logical sector size:** kích thước đơn vị logic mà thiết bị trình bày cho hệ điều hành khi đọc/ghi theo LBA.
- **Physical sector size:** kích thước sector vật lý mà thiết bị thực sự tổ chức hoặc ghi trên môi trường lưu trữ.

Các cấu hình thường gặp:

| Kiểu thiết bị | Sector logic | Sector vật lý | Ý nghĩa |
| --- | ---: | ---: | --- |
| 512n (512-byte native) | 512 byte | 512 byte | Sector logic và vật lý đều 512 byte. |
| 512e (512-byte emulation) | 512 byte | 4.096 byte | Thiết bị mô phỏng sector logic 512 byte trên sector vật lý 4 KiB. |
| 4Kn (4K native) | 4.096 byte | 4.096 byte | Cả sector logic và vật lý đều 4 KiB. |

Trong các hệ thống mới, sector vật lý 4 KiB khá phổ biến. Một thiết bị 512e vẫn cho phép hệ điều hành gửi yêu cầu theo đơn vị logic 512 byte, nhưng thiết bị phải xử lý sự khác biệt giữa sector logic và sector vật lý bên trong.

### LBA và địa chỉ byte

Nếu sector logic có kích thước `S` byte, LBA `n` bắt đầu tại vị trí byte `n × S` tính từ đầu thiết bị. Ví dụ, với sector logic 512 byte, LBA 8 bắt đầu tại byte `8 × 512 = 4.096`.

Hệ điều hành và driver có thể biểu diễn yêu cầu theo byte hoặc theo sector tùy lớp; khi xuống thiết bị block, yêu cầu được quy đổi thành địa chỉ và số lượng sector logic. Cần dùng đúng kích thước sector mà thiết bị công bố, không tự giả định mọi thiết bị đều dùng 512 byte.

## 2. Block của hệ thống tệp khác sector của thiết bị

**Block hệ thống tệp (filesystem block)** là đơn vị hệ thống tệp dùng để cấp phát và quản lý dữ liệu tệp. Kích thước block thường là lũy thừa của 2, ví dụ 4 KiB, nhưng còn phụ thuộc hệ thống tệp và cấu hình định dạng.

Một block hệ thống tệp có thể bao gồm nhiều sector logic. Ví dụ, nếu sector logic là 512 byte và block hệ thống tệp là 4.096 byte thì một block tương ứng 8 sector logic. Trên thiết bị 4Kn, block 4 KiB có thể tương ứng một sector logic.

| Khái niệm | Được quản lý bởi | Mục đích |
| --- | --- | --- |
| Sector logic | Giao diện block của thiết bị | Đơn vị địa chỉ hóa mà hệ điều hành gửi tới thiết bị. |
| Sector vật lý | Cấu trúc lưu trữ bên trong thiết bị | Đơn vị vật lý mà thiết bị tổ chức hoặc cập nhật trên môi trường lưu trữ. |
| Filesystem block | Hệ thống tệp | Đơn vị cấp phát và ánh xạ dữ liệu tệp. |
| I/O request | Hệ điều hành và block layer | Mô tả một thao tác đọc/ghi với vị trí, độ dài và thuộc tính liên quan; có thể bao phủ nhiều sector. |

Từ “block” cũng có thể được dùng trong những ngữ cảnh khác, chẳng hạn block I/O hoặc block của thiết bị. Khi đọc tài liệu, cần xem lớp nào đang nói tới để không nhầm đơn vị cấp phát của hệ thống tệp với sector của thiết bị.

Một tệp có kích thước 5.000 byte không nhất thiết chiếm đúng 5.000 byte trên thiết bị. Nếu hệ thống tệp cấp phát theo block 4 KiB, tệp cần hai block dữ liệu, tức 8.192 byte dung lượng cấp phát (chưa tính metadata và các chi phí khác). Phần dung lượng cuối block chưa dùng được gọi là slack space.

## 3. Căn chỉnh (alignment) là gì?

Một vùng dữ liệu hoặc yêu cầu I/O được gọi là **căn chỉnh** theo một ranh giới khi địa chỉ bắt đầu là bội số của ranh giới đó; tùy yêu cầu, độ dài cũng có thể cần là bội số tương ứng.

Ví dụ, căn chỉnh 4 KiB nghĩa là địa chỉ bắt đầu chia hết cho 4.096. Các địa chỉ như 0, 4.096, 8.192 và 12.288 được căn chỉnh theo ranh giới 4 KiB. Địa chỉ 512 hoặc 6.144 không căn chỉnh 4 KiB.

Căn chỉnh có thể được xét ở nhiều lớp:

- **Căn chỉnh phân vùng:** điểm bắt đầu phân vùng được đặt trên ranh giới phù hợp với sector vật lý và cấu trúc thiết bị.
- **Căn chỉnh block hệ thống tệp:** các block hoặc vùng cấp phát của hệ thống tệp được ánh xạ phù hợp với ranh giới I/O bên dưới.
- **Căn chỉnh bộ đệm và yêu cầu I/O:** địa chỉ bộ đệm, offset và độ dài đáp ứng các yêu cầu của API hoặc thiết bị, đặc biệt khi dùng direct I/O.

Các lớp căn chỉnh có liên quan nhưng không đồng nhất. Một phân vùng căn chỉnh tốt không tự bảo đảm mọi bộ đệm của ứng dụng đều căn chỉnh; một bộ đệm căn chỉnh trong bộ nhớ cũng không sửa được phân vùng đã bắt đầu lệch so với ranh giới vật lý.

## 4. Vì sao lệch căn chỉnh có thể làm chậm ghi?

Xét ổ 512e có sector logic 512 byte và sector vật lý 4 KiB. Một sector vật lý chứa 8 sector logic. Nếu hệ điều hành ghi một sector logic 512 byte nằm riêng trong sector vật lý 4 KiB, thiết bị có thể cần đọc sector vật lý, thay đổi 512 byte tương ứng rồi ghi lại cả sector vật lý. Quá trình này thường được gọi là **read-modify-write (RMW)**.

RMW làm tăng công việc của thiết bị, có thể tạo thêm độ trễ và giảm thông lượng khi ghi nhiều yêu cầu nhỏ, đặc biệt khi chúng không được căn chỉnh hoặc không bao phủ trọn sector vật lý.

Ví dụ minh họa: một yêu cầu ghi 4 KiB bắt đầu tại byte 512. Nó kéo dài từ byte 512 đến byte 4.607, nên chạm vào hai vùng sector vật lý 4 KiB: vùng byte 0–4.095 và vùng byte 4.096–8.191. Thiết bị có thể phải cập nhật cả hai vùng vật lý dù ứng dụng chỉ gửi 4 KiB dữ liệu.

```text
Ranh giới sector vật lý 4 KiB:
|---------------- 0 .. 4095 ----------------|---------------- 4096 .. 8191 ---------------|
| 512 byte đầu |<------ phần ghi bắt đầu 512, dài 4096 byte ------->| phần còn lại      |
                 ^                                                ^
                 byte 512                                         byte 4607

Yêu cầu ghi chạm vào hai sector vật lý.
```

Nếu yêu cầu bắt đầu tại byte 4.096 và dài 4.096 byte, nó khớp đúng một sector vật lý 4 KiB. Thiết bị có thể xử lý trực tiếp hơn, dù chi tiết còn phụ thuộc cache, firmware và công nghệ lưu trữ.

RMW là một hệ quả có thể xảy ra, không phải mọi lần ghi lệch căn chỉnh đều chắc chắn tạo ra cùng một chuỗi thao tác vật lý. Bộ điều khiển có thể gộp yêu cầu, giữ dữ liệu trong cache hoặc tối ưu theo cách riêng. Tuy vậy, căn chỉnh đúng vẫn giúp tránh nhiều trường hợp cập nhật không hiệu quả.

## 5. Căn chỉnh phân vùng và block hệ thống tệp

Trên thiết bị 512e, nếu phân vùng bắt đầu tại vị trí byte là bội số của 4.096, block 4 KiB đầu tiên của hệ thống tệp có thể khớp với ranh giới sector vật lý. Nếu phân vùng bắt đầu lệch 512 byte, nhiều block 4 KiB của hệ thống tệp có thể cắt ngang hai sector vật lý.

Các công cụ phân vùng hiện đại thường căn chỉnh phân vùng theo ranh giới 1 MiB. Giá trị này chia hết cho 4 KiB và nhiều kích thước sector phổ biến, đồng thời tạo khoảng dư phù hợp cho các cấu trúc lưu trữ. Đây là quy ước phổ biến chứ không phải yêu cầu cố định cho mọi thiết bị.

Ví dụ với sector logic 512 byte:

- Phân vùng bắt đầu tại LBA 2.048 có offset `2.048 × 512 = 1.048.576` byte, tức 1 MiB, căn chỉnh theo 4 KiB.
- Phân vùng bắt đầu tại LBA 2.049 có offset `1.049.088` byte, lệch 512 byte so với ranh giới 4 KiB.

Khi tạo hệ thống tệp, cần xét kích thước block, kích thước sector logic/vật lý mà thiết bị công bố và các tham số của hệ thống tệp. Việc chọn block lớn hơn có thể giảm metadata hoặc tăng hiệu quả truy cập tuần tự trong một số workload, nhưng cũng có thể làm tăng slack space đối với nhiều tệp nhỏ.

## 6. Các lớp đệm và cache trong đường ghi

Một thao tác ghi có thể đi qua nhiều lớp lưu tạm. Mỗi lớp giúp giảm số lần truy cập chậm, gom các thao tác nhỏ hoặc tách tốc độ của bên sản xuất dữ liệu khỏi tốc độ của thiết bị.

### Bộ đệm ở không gian người dùng

Chương trình có thể tạo dữ liệu trong một vùng nhớ rồi gọi `write()` hoặc API tương đương. Thư viện I/O như `stdio` còn có thể có bộ đệm riêng: nhiều lần `fwrite()` nhỏ được gom lại trước khi thư viện gọi xuống kernel. Vì vậy, một lệnh ghi ở mức ứng dụng chưa chắc tương ứng ngay với một system call.

### Page cache của kernel

Với buffered I/O, kernel thường sao chép dữ liệu từ bộ đệm người dùng vào **page cache**. Các trang nhớ chứa dữ liệu mới được đánh dấu dirty. System call có thể trả về sau khi kernel đã nhận dữ liệu, trong khi dữ liệu vẫn còn trong RAM và chưa được ghi xuống thiết bị.

Kernel thực hiện writeback để đẩy các trang dirty xuống hệ thống tệp và thiết bị theo chính sách thời gian, áp lực bộ nhớ hoặc yêu cầu đồng bộ. Page cache cũng giúp các lần đọc sau lấy dữ liệu từ RAM thay vì truy cập thiết bị.

### Bộ đệm và cấu trúc của hệ thống tệp

Hệ thống tệp ánh xạ offset của tệp tới các block lưu trữ, quản lý metadata và có thể ghi log/journal hoặc dùng copy-on-write. Một thao tác ghi dữ liệu có thể làm thay đổi cả block dữ liệu lẫn metadata như kích thước tệp, thời gian sửa đổi hoặc cây ánh xạ block.

Journal thường giúp hệ thống tệp phục hồi cấu trúc metadata sau sự cố theo chế độ journaling được cấu hình. Điều đó không tự động có nghĩa mọi dữ liệu ứng dụng đã được ghi bền vững, cũng không bảo đảm một giao dịch ứng dụng nhiều tệp là nguyên tử.

### Block layer và hàng đợi I/O

Sau khi hệ thống tệp tạo yêu cầu block I/O, block layer của kernel có thể sắp xếp, gộp các yêu cầu liền kề hoặc chia yêu cầu lớn thành phần phù hợp với thiết bị. Driver chuyển yêu cầu tới bộ điều khiển. Với thiết bị hiện đại, nhiều yêu cầu có thể được xếp hàng và xử lý đồng thời; thứ tự hoàn thành có thể khác thứ tự gửi nếu giao thức và yêu cầu đồng bộ cho phép.

### Cache bên trong thiết bị

HDD và SSD có thể có cache ghi bên trong. SSD còn có bộ điều khiển flash translation layer (FTL) để ánh xạ địa chỉ logic sang vị trí vật lý trên NAND. NAND thường ghi theo page và xóa theo erase block lớn hơn; vì vậy, một lần ghi sector logic có thể được thiết bị chuyển thành các thao tác nội bộ phức tạp. Hệ điều hành thường không nhìn thấy trực tiếp vị trí NAND vật lý.

```mermaid
flowchart TD
    A[Ứng dụng tạo dữ liệu] --> B[Bộ đệm ứng dụng / stdio]
    B --> C[write hoặc API ghi]
    C --> D[Page cache của kernel<br/>trang dirty]
    D --> E[Hệ thống tệp<br/>ánh xạ block và metadata]
    E --> F[Block layer<br/>gộp, chia và xếp hàng I/O]
    F --> G[Driver và bộ điều khiển]
    G --> H[Cache của thiết bị]
    H --> I[Môi trường lưu trữ<br/>đĩa từ hoặc flash]
```

Sơ đồ là mô hình khái quát. Tùy API, hệ thống tệp, hệ điều hành và thiết bị, một số lớp có thể được bỏ qua, kết hợp hoặc triển khai khác nhau.

## 7. Buffered I/O và Direct I/O

**Buffered I/O** là đường I/O thông thường trong đó kernel sử dụng page cache. Ứng dụng đọc/ghi dữ liệu qua system call; kernel có thể lưu dữ liệu trong RAM, gom nhiều lần ghi và thực hiện writeback sau đó.

Ưu điểm của buffered I/O là đơn giản và tận dụng cache. Một ứng dụng ghi cùng dữ liệu nhiều lần có thể tránh một số lần truy cập thiết bị. Nhược điểm là dữ liệu có thể chưa bền vững khi system call trả về; ứng dụng cần cơ chế đồng bộ nếu phải bảo đảm dữ liệu tồn tại sau mất điện hoặc crash.

**Direct I/O** (ví dụ `O_DIRECT` trên một số hệ điều hành) cho phép ứng dụng yêu cầu I/O đi qua đường tránh page cache của kernel đối với dữ liệu tệp. Cách này có thể hữu ích cho ứng dụng tự quản lý cache hoặc workload cần kiểm soát I/O, nhưng thường có yêu cầu căn chỉnh đối với địa chỉ bộ đệm, offset và độ dài. Các yêu cầu chính xác phụ thuộc hệ điều hành, hệ thống tệp và thiết bị.

Direct I/O không có nghĩa dữ liệu đi thẳng tới môi trường vật lý mà bỏ qua mọi cache. Thiết bị, bộ điều khiển hoặc firmware vẫn có thể dùng cache riêng. Direct I/O cũng không tự bảo đảm dữ liệu bền vững sau mất điện; ứng dụng vẫn cần dùng đúng cơ chế đồng bộ và flush theo nền tảng.

## 8. Khi nào một lần ghi được xem là bền vững?

Một điểm quan trọng là **lời gọi ghi trả về thành công không đồng nghĩa dữ liệu đã nằm an toàn trên môi trường lưu trữ**.

Với buffered I/O, `write()` thường báo số byte kernel đã nhận từ ứng dụng. Dữ liệu có thể vẫn nằm trong page cache. Ngay cả khi dữ liệu đã được gửi tới thiết bị, nó có thể còn trong cache ghi của bộ điều khiển hoặc thiết bị.

Một số cơ chế liên quan:

- **`fsync(fd)`:** yêu cầu đồng bộ dữ liệu của tệp và metadata cần thiết xuống thiết bị theo hợp đồng của hệ điều hành và hệ thống tệp.
- **`fdatasync(fd)`:** tập trung đồng bộ dữ liệu và metadata cần thiết để đọc lại dữ liệu đó, có thể bỏ qua metadata không ảnh hưởng đến khả năng truy xuất nội dung.
- **`O_SYNC` và `O_DSYNC`:** các cờ mở tệp có thể yêu cầu thao tác ghi tuân theo ngữ nghĩa đồng bộ tương ứng.
- **Flush và FUA:** ở lớp thiết bị/block, lệnh flush hoặc Force Unit Access có thể được dùng để yêu cầu dữ liệu vượt qua cache ghi dễ mất điện hoặc được ghi theo ngữ nghĩa bền vững của thiết bị.

Chi tiết bảo đảm phụ thuộc hệ điều hành, hệ thống tệp, driver, giao thức và việc thiết bị thực hiện đúng lệnh flush/FUA. Nếu thiết bị báo hoàn tất khi dữ liệu vẫn nằm trong cache dễ mất điện mà không có bảo vệ phù hợp, ứng dụng không thể chỉ dựa vào việc system call đã trả về để suy ra độ bền vật lý.

Nếu chương trình tạo một tệp mới hoặc đổi tên tệp rồi cần bảo đảm thay đổi thư mục cũng bền vững sau sự cố, trên một số hệ thống POSIX cần đồng bộ cả thư mục chứa tệp sau thao tác tạo hoặc rename. Bảo đảm chính xác cần theo tài liệu của hệ điều hành và hệ thống tệp đang dùng.

Đồng bộ dữ liệu cũng không đồng nghĩa mọi thao tác nhiều block đều nguyên tử. Mất điện giữa một lần ghi lớn có thể để lại trạng thái cập nhật một phần nếu ứng dụng hoặc hệ thống lưu trữ không có cơ chế giao dịch/atomic write phù hợp.

## 9. Ghi nhỏ, ghi lớn và hiệu năng

Kích thước và cách sắp xếp yêu cầu ghi ảnh hưởng tới hiệu năng:

- **Ghi tuần tự, liên tục:** các block liền kề có thể được gộp thành yêu cầu lớn, giảm số lần gửi lệnh và tận dụng tốt băng thông.
- **Ghi ngẫu nhiên, nhỏ:** nhiều yêu cầu nhỏ tới các vị trí khác nhau làm tăng chi phí lập lịch, xử lý metadata và quản lý hàng đợi; trên thiết bị có sector vật lý lớn, ghi lệch căn chỉnh còn có thể gây RMW.
- **Ghi đồng bộ từng lần:** nếu mỗi lần ghi phải chờ thiết bị xác nhận bền vững, độ trễ của từng thao tác có thể chi phối thông lượng.
- **Ghi gom nhóm:** gom nhiều cập nhật rồi đồng bộ một lần có thể tăng thông lượng, nhưng kéo dài thời gian dữ liệu chưa bền vững và tăng lượng dữ liệu có nguy cơ mất khi sự cố xảy ra.

Không có một kích thước I/O tối ưu cho mọi workload. Cơ sở dữ liệu, hệ thống log, máy chủ tệp và ứng dụng streaming có mẫu truy cập khác nhau. Khi tối ưu, cần đo độ trễ, thông lượng, độ sâu hàng đợi, tỷ lệ cache hit, kích thước yêu cầu và tỷ lệ ghi đồng bộ trên đúng loại thiết bị.

## 10. Ví dụ: theo dõi một lần ghi 4 KiB

Giả sử một ứng dụng cập nhật 4 KiB dữ liệu trong tệp bằng buffered I/O:

1. Ứng dụng tạo 4 KiB dữ liệu trong bộ nhớ và gọi `write()`.
2. Kernel nhận dữ liệu, cập nhật page cache và đánh dấu các trang tương ứng là dirty. System call có thể trả về tại thời điểm này.
3. Hệ thống tệp xác định block dữ liệu của tệp nằm ở đâu trên thiết bị và cập nhật metadata cần thiết.
4. Khi writeback chạy, hệ thống tệp gửi các yêu cầu block I/O xuống block layer.
5. Block layer có thể gộp hoặc chia yêu cầu; driver chuyển lệnh tới bộ điều khiển lưu trữ.
6. Thiết bị tiếp nhận dữ liệu, có thể lưu tạm trong cache và thực hiện ánh xạ nội bộ tới môi trường vật lý.
7. Nếu ứng dụng cần xác nhận đồng bộ, nó gọi `fsync()` hoặc cơ chế phù hợp. Kernel và thiết bị thực hiện các bước flush cần thiết theo hợp đồng của nền tảng trước khi báo hoàn tất.

Nếu ứng dụng ghi vào offset 512 byte trên thiết bị 512e, yêu cầu 4 KiB có thể cắt ngang hai sector vật lý 4 KiB. Nếu ghi ở offset 4.096 byte và độ dài 4.096 byte, yêu cầu khớp ranh giới vật lý. Cả hai trường hợp vẫn đi qua các lớp cache và writeback; căn chỉnh chỉ giải quyết một khía cạnh của đường ghi.

## 11. Các lỗi thường gặp khi đọc thông tin lưu trữ

- **Đồng nhất sector với block hệ thống tệp:** sector thuộc giao diện block của thiết bị; block hệ thống tệp là đơn vị cấp phát của filesystem.
- **Cho rằng sector logic luôn bằng sector vật lý:** thiết bị 512e công bố sector logic 512 byte nhưng dùng sector vật lý 4 KiB.
- **Cho rằng block 4 KiB luôn khớp sector vật lý:** điều này còn phụ thuộc offset phân vùng và cách hệ thống tệp ánh xạ block.
- **Cho rằng `write()` thành công nghĩa là dữ liệu đã bền vững:** buffered I/O có thể chỉ mới cập nhật page cache.
- **Cho rằng Direct I/O bỏ qua tất cả cache:** nó thường tránh page cache của kernel cho dữ liệu, nhưng thiết bị vẫn có thể dùng cache riêng.
- **Cho rằng journaling bảo vệ mọi dữ liệu ứng dụng:** journaling chủ yếu bảo vệ tính nhất quán cấu trúc hệ thống tệp theo chế độ được cấu hình; nó không tự tạo giao dịch nguyên tử cho mọi thao tác ứng dụng.
- **Cho rằng một lần ghi lớn luôn nguyên tử:** độ bền và tính nguyên tử là các thuộc tính khác nhau; cần biết giới hạn bảo đảm của filesystem và thiết bị.

## Ghi nhớ

- Sector logic là đơn vị địa chỉ hóa mà thiết bị trình bày; sector vật lý mô tả đơn vị lưu trữ vật lý bên trong thiết bị.
- Block hệ thống tệp là đơn vị cấp phát dữ liệu của filesystem và có thể gồm nhiều sector logic.
- Căn chỉnh phân vùng, block, bộ đệm và yêu cầu I/O giúp các lớp dưới xử lý dữ liệu hiệu quả; ghi lệch trên thiết bị 512e có thể gây read-modify-write.
- Đường ghi thường đi qua bộ đệm ứng dụng, page cache, hệ thống tệp, block layer, driver, cache thiết bị và môi trường lưu trữ.
- Buffered I/O tận dụng page cache; Direct I/O có thể tránh page cache nhưng có yêu cầu căn chỉnh và không tự bảo đảm độ bền.
- `write()` trả về thành công chưa chắc dữ liệu đã bền vững. Cần dùng `fsync`, `fdatasync`, flush hoặc cơ chế tương ứng khi yêu cầu độ bền.
- Độ bền, tính nguyên tử và hiệu năng là những thuộc tính khác nhau; cần đánh giá theo toàn bộ đường ghi và hợp đồng của nền tảng.
