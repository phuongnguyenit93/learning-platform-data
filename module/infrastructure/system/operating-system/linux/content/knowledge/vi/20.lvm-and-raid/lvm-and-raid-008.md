# So sánh RAID 0, RAID 1, RAID 5, RAID 6 và RAID 10

## 1. So sánh theo nhu cầu dữ liệu, không chỉ theo số RAID

RAID tổ chức nhiều thiết bị thành một không gian lưu trữ logic, với cách phân bố dữ liệu và thông tin dự phòng khác nhau. Các cấp RAID không phải một thang điểm từ thấp đến cao: RAID 10 không tự “tốt gấp đôi” RAID 5, và RAID 0 không có dự phòng dù mang tên RAID.

Một lựa chọn cần trả lời ít nhất bốn câu hỏi:

~~~text
Cần bao nhiêu dung lượng dùng được?
Dữ liệu cần sống sót qua kiểu hỏng thiết bị nào?
Tác vụ đọc/ghi có đặc điểm gì?
Khi suy giảm và rebuild, hệ thống còn đáp ứng được điều gì?
~~~

Sau bài này, bạn có thể:

- Giải thích striping, mirroring và parity bằng ví dụ nhỏ.
- Tính dung lượng RAID 0/1/5/6/10 theo giả định rõ ràng.
- Phân biệt số lỗi đĩa được bảo đảm chịu với các tổ hợp lỗi có điều kiện.
- Phân tích ghi nhỏ, ghi cả stripe, đọc tuần tự và I/O ngẫu nhiên.
- Hiểu degraded, resync, rebuild, spare và giới hạn của kiểm tra tính nhất quán.
- Đọc thông tin Linux md/LVM RAID theo đúng công cụ mà không tự thay đổi array.
- Đề xuất phương án dựa trên yêu cầu, cùng giới hạn và bằng chứng cần kiểm thử.

Bài lấy Linux/Ubuntu làm môi trường quan sát. Phần thực hành chính là tính toán, phân tích layout và đọc trạng thái của array thử đã được cấp nếu có. Không tạo array, fail đĩa, xóa metadata, ép assemble hoặc rút đĩa thật trong bài so sánh này.

Các phép tính dung lượng chưa tính filesystem, metadata, vùng dự trữ, spare hoặc biên vận hành trừ khi đề nêu. Không lấy chúng làm con số dung lượng tệp được cam kết trên một sản phẩm cụ thể.

## 2. Ba kỹ thuật nền tảng

### 2.1. Striping: phân bố các phần dữ liệu

Striping chia dữ liệu thành các phần để phân bố trên nhiều thành viên. Với sơ đồ hai đĩa đơn giản:

~~~text
Luồng dữ liệu logic: A B C D E F

Đĩa 1: A C E
Đĩa 2: B D F
~~~

Các ký tự biểu diễn các phần dữ liệu có cùng kích thước trong mô hình. Striping tạo cơ hội xử lý song song, nhưng tự nó không tạo bản sao. Nếu đĩa 1 mất, các phần A/C/E không còn chỉ vì đĩa 2 còn hoạt động.

Chunk là một đơn vị phân bố của array. Stripe là tập phần tương ứng trải trên các thành viên theo layout. Tài liệu hoặc sản phẩm có thể dùng từ stripe size khác nhau; cần biết đang nói chunk mỗi đĩa, toàn stripe vật lý hay phần dữ liệu của một stripe.

Chunk RAID không phải block filesystem, sector thiết bị hay kích thước I/O của ứng dụng. Cấu hình các lớp phải được đối chiếu, không dùng một số chung cho mọi thứ.

### 2.2. Mirroring: giữ nhiều bản của cùng dữ liệu

~~~text
Đĩa 1: A B C D
Đĩa 2: A B C D
~~~

Khi một thành viên mất, bản còn lại có thể cung cấp nội dung. Đổi lại, hai đĩa không cung cấp gấp đôi dung lượng dữ liệu độc lập.

Ghi một thay đổi cần duy trì các bản sao theo ngữ nghĩa của implementation. Đọc có thể được phân phối giữa các thành viên, nhưng mức tăng tốc phụ thuộc request, scheduler, cache và workload. Một luồng đọc đơn lẻ không tự được nhân tốc độ theo số bản sao.

Mirror sao chép trạng thái hiện tại ở lớp block. Xóa nhầm, ghi sai hoặc mã hóa dữ liệu bởi một tiến trình có quyền có thể được phản ánh lên mọi bản mirror. Nó không tạo lịch sử phục hồi độc lập.

### 2.3. Parity: thông tin để dựng lại phần bị thiếu

Parity không phải bản sao đầy đủ của từng đĩa. Nó là thông tin dư được tính từ một tập dữ liệu, cho phép giải một số tình huống mất phần đã biết.

Ví dụ XOR trên các nhóm bit:

~~~text
A = 1010
B = 1100
C = 0110
P = A XOR B XOR C = 0000

Nếu biết B bị mất:
B = A XOR C XOR P = 1100
~~~

Ví dụ chỉ minh họa khả năng dựng lại một phần khi biết vị trí bị thiếu và các phần còn lại đáng tin. Không phải mô tả đầy đủ cách controller lưu stripe, bảo vệ metadata hoặc xử lý mọi lỗi.

Có một phương trình parity không đủ giải hai phần dữ liệu chưa biết độc lập. RAID 6 dùng hai dạng thông tin dư độc lập để chịu hai lỗi thành viên theo mô hình của cấp RAID; parity thứ hai không chỉ là sao chép parity thứ nhất.

### 2.4. Dự phòng không tự biết bản nào đúng khi có dữ liệu sai âm thầm

Nếu hai bản mirror đều đọc được nhưng khác nhau, chỉ biết “có hai bản” chưa cho biết bản nào đúng. Một parity mismatch cũng không tự định danh chắc chắn tệp nào sai hoặc block nào là nguồn chân lý.

Checksum ở các lớp phù hợp, thông tin lỗi từ thiết bị, hệ thống tệp và backup giúp xử lý các loại lỗi khác nhau. RAID có thể tái dựng một phần bị đánh dấu mất, nhưng không thay một thiết kế bảo toàn dữ liệu đầu cuối.

## 3. RAID 0 — striping, không có dự phòng

### 3.1. Cấu trúc và dung lượng

Ví dụ bốn đĩa bằng nhau:

~~~text
           Đĩa 1   Đĩa 2   Đĩa 3   Đĩa 4
Stripe 1      A       B       C       D
Stripe 2      E       F       G       H
Stripe 3      I       J       K       L
~~~

Không có mirror hay parity. Với N đĩa có cùng dung lượng thành viên S:

~~~text
Dung lượng dữ liệu lý thuyết = N × S
Hiệu suất dung lượng = 100%
~~~

Đây là tỷ lệ dữ liệu so với tổng dung lượng thành viên, chưa tính metadata và filesystem. RAID 0 không bảo đảm chịu được bất kỳ một thành viên nào mất.

Đĩa khác kích thước cần xem implementation. Chẳng hạn Linux md RAID0 có thể dùng các vùng stripe khác nhau khi thành viên nhỏ hơn đã hết phần khả dụng; không áp công thức N × đĩa nhỏ nhất như một quy luật cho mọi RAID0. Cách phân bố này được mô tả trong [md(4)](https://man7.org/linux/man-pages/man4/md.4.html).

### 3.2. Hiệu năng và rủi ro

RAID 0 tránh chi phí mirror/parity và có thể tăng throughput hoặc IOPS khi workload tận dụng được nhiều đĩa. Tuy nhiên, ứng dụng vẫn bị giới hạn bởi CPU, bus/controller, mạng, cache, kiểu I/O và độ trễ từng thiết bị.

Mất một thành viên làm thiếu các vùng dữ liệu. Một số byte có thể vẫn còn trên đĩa tốt, nhưng không coi đó là khả năng tiếp tục dùng filesystem hoặc phục hồi tệp có bảo đảm. RAID 0 không có rebuild nội dung của đĩa mất từ các thành viên còn lại.

Nó có thể được cân nhắc cho vùng scratch/cache tái tạo được khi rủi ro và thời gian dựng lại được chấp nhận. Từ “cache” không tự nghĩa dữ liệu bỏ được: phải biết nguồn gốc, khả năng tái tạo và tác động khi mất.

## 4. RAID 1 — một tập mirror

### 4.1. Hai bản hoặc nhiều bản của cùng không gian dữ liệu

~~~text
           Đĩa 1   Đĩa 2
Vùng 1        A       A
Vùng 2        B       B
Vùng 3        C       C
~~~

Với hai đĩa dung lượng S, dữ liệu lý thuyết là S, hiệu suất 50%. Trong một mirror N thành viên chứa cùng dữ liệu, dung lượng vẫn xấp xỉ một thành viên chung S, hiệu suất 1/N.

Ví dụ bốn đĩa 2 TB làm **một mirror bốn bản** có khoảng 2 TB dữ liệu lý thuyết, không phải 4 TB. Nếu tạo hai mirror rồi stripe trên hai nhóm, đó là mô hình RAID 10 được bàn sau.

Trong giả định mọi bản đã đồng bộ, không có lỗi khác và hệ thống còn truy cập thành viên tốt, mirror N bản có thể còn dữ liệu khi chỉ một bản sống. Đó là tính chất của một tập mirror cụ thể, không được mang sang mọi cấu hình mang nhãn RAID 10.

### 4.2. Hành vi khi hỏng và dựng lại

Một mirror hai đĩa mất một thành viên có thể tiếp tục từ bản còn lại. Lúc đó, không còn bản dư trong tập ấy; cần theo dõi và khôi phục dự phòng theo quy trình.

Dựng lại thường lấy nội dung từ bản còn tốt và ghi sang thành viên thay thế. Một lỗi đọc ở nguồn còn lại có thể ảnh hưởng vùng đang tái dựng; tên RAID 1 không bảo đảm bản còn lại không có lỗi.

RAID 1 thường phù hợp khi cần một cấu trúc đơn giản với ít đĩa. Nếu dùng cho boot, còn phải thiết kế bootloader/firmware và khả năng khởi động từ thành viên còn lại; mirror dữ liệu không tự hoàn thành điều đó.

## 5. RAID 5 — striping với một phần parity phân bố

### 5.1. Parity không nằm cố định trên một đĩa duy nhất

Sơ đồ khái niệm bốn đĩa:

~~~text
           Đĩa 1   Đĩa 2   Đĩa 3   Đĩa 4
Stripe 1      A       B       C      P1
Stripe 2      D       E      P2       F
Stripe 3      G      P3       H       I
Stripe 4     P4       J       K       L
~~~

Mỗi stripe có lượng thông tin parity tương đương một phần thành viên trong mô hình này; vị trí parity được phân bố theo layout. Các nhãn P không phải tệp riêng mà user nhìn thấy.

Với N đĩa bằng nhau, N thông thường ít nhất 3:

~~~text
Dung lượng lý thuyết = (N - 1) × S
Hiệu suất = (N - 1) / N
~~~

Một RAID5 tám đĩa không có “bảy đĩa dữ liệu cố định và một đĩa parity cố định”. Tổng dung lượng parity tương đương một đĩa, còn vị trí được phân bố.

### 5.2. Chịu một thành viên mất theo mô hình lỗi

Một thành viên mất có thể được dựng lại từ các phần còn lại và parity. Mất thêm thành viên thứ hai trước khi khôi phục đủ dự phòng vượt giới hạn của RAID5 thông thường.

“Chịu một đĩa hỏng” cần các giả định: array trước đó nhất quán, các phần cần đọc còn tốt và không có lỗi chung làm mất nhiều thành viên. Nó không phải cam kết phục hồi mọi tình huống mất điện, corrupt data hoặc hai thiết bị cùng mất kết nối.

Khi degraded, một số lần đọc phải dựng lại dữ liệu từ các thành viên khác, làm tăng công việc. Ghi nhỏ còn cần cập nhật parity; do đó phải đánh giá cả hiệu năng bình thường và hiệu năng suy giảm.

## 6. RAID 6 — hai phần thông tin dư độc lập

### 6.1. Dung lượng và cơ chế

Sơ đồ khái niệm năm đĩa:

~~~text
           Đĩa 1   Đĩa 2   Đĩa 3   Đĩa 4   Đĩa 5
Stripe 1      A       B       C      P1      Q1
Stripe 2      D       E      P2      Q2       F
Stripe 3      G      P3      Q3       H       I
~~~

P và Q thể hiện hai dạng thông tin dư độc lập, không chỉ là hai bản của cùng một parity. Với N đĩa bằng nhau, mô hình thông thường có N ≥ 4:

~~~text
Dung lượng lý thuyết = (N - 2) × S
Hiệu suất = (N - 2) / N
~~~

RAID 6 có thể chịu bất kỳ hai thành viên mất trong phạm vi giả định của một array nhất quán, còn đọc được phần cần thiết. Khả năng đó khác RAID10 hai bản, nơi hai lỗi có thể sống hoặc mất tùy vị trí bản sao.

### 6.2. Đổi thêm dung lượng và công việc ghi để có dư địa lỗi

So với RAID5 cùng số đĩa và kích thước, RAID6 dành thêm một đơn vị S cho redundancy. Nó còn dư một mức lỗi thành viên khi đang rebuild sau một đĩa mất, nếu không có lỗi khác.

Ghi cần duy trì hai thông tin parity nên chi phí có thể cao hơn, đặc biệt với ghi nhỏ ngẫu nhiên. Mức chênh thực tế phụ thuộc full-stripe writes, cache, CPU/controller và thiết bị; không suy ra một tỷ lệ MB/s cố định chỉ từ số “6”.

Một bảng tổng hợp của IBM cũng đặt capacity, redundancy và performance cạnh nhau, cho thấy lựa chọn là đánh đổi chứ không phải thứ hạng số RAID. Xem [RAID level summary](https://www.ibm.com/docs/en/power10/9080-HEX?topic=arrays-raid-level-summary).

## 7. RAID 10 — stripe trên các nhóm mirror trong mô hình truyền thống

### 7.1. Mô hình hai bản với các cặp cố định

Bốn đĩa, hai cặp:

~~~text
Cặp A: A1 và A2 giữ cùng các phần A/C/E...
Cặp B: B1 và B2 giữ cùng các phần B/D/F...

            A1      A2      B1      B2
Vùng 1       A       A       B       B
Vùng 2       C       C       D       D
Vùng 3       E       E       F       F
~~~

Với N chẵn, N ≥ 4 và mỗi phần có hai bản:

~~~text
Dung lượng lý thuyết = (N / 2) × S
Hiệu suất = 50%
~~~

Đây là mô hình RAID 1+0 truyền thống của các bài tính chính. Nó không phải một mirror duy nhất N bản và không giống RAID 0+1.

### 7.2. Hai lỗi không có cùng kết quả

~~~text
Mất A1 và B1:
  A2 còn bản của cặp A
  B2 còn bản của cặp B
  → dữ liệu còn đủ theo mô hình

Mất A1 và A2:
  cặp A không còn bản
  → thiếu các phần của cặp A, toàn array không còn bảo đảm
~~~

Với hai bản, mô hình này chịu được **bất kỳ một lỗi thành viên**. Nó có thể chịu nhiều lỗi nếu mỗi nhóm vẫn còn bản, nhưng không bảo đảm chịu bất kỳ N/2 lỗi.

Vì vậy, không viết “RAID10 chịu hỏng một nửa số đĩa” mà thiếu điều kiện phân bố lỗi. Câu đó có thể làm người quản trị đánh giá sai một array đang degraded.

### 7.3. Linux md RAID10 có layout tổng quát hơn

Linux md RAID10 có layout near, far, offset và số bản sao được cấu hình. Một số cấu hình có số thành viên lẻ hoặc chỉ hai thành viên; không được kết luận mọi implementation RAID10 bắt buộc chẵn và ít nhất bốn.

Với layout khác, cách các bản sao của từng vùng dữ liệu nằm trên thành viên có thể khác mô hình cặp cố định. Muốn phân tích lỗi phải biết layout/copy count và vị trí các bản, không chỉ biết nhãn RAID10. Tài liệu [mdadm(8)](https://man7.org/linux/man-pages/man8/mdadm.8.html) mô tả các lựa chọn đó.

Trong bài tập ghi rõ “RAID10 theo các cặp hai bản” thì dùng mô hình cặp. Nếu chỉ được cung cấp một output Linux md ghi RAID10 mà thiếu layout, kết luận về nhiều lỗi phải được ghi là chưa đủ dữ kiện.

## 8. Bảng so sánh với giả định tường minh

### 8.1. Công thức dung lượng và lỗi thành viên

Trong bảng:

~~~text
N = số thành viên hoạt động chứa dữ liệu/redundancy
S = dung lượng thành viên dùng trong phép tính, các thành viên bằng nhau
Spare không nằm trong N
Chưa tính metadata, filesystem và biên vận hành
RAID10 = mô hình cặp hai bản truyền thống
RAID1 = một tập mirror chứa cùng toàn bộ dữ liệu
~~~

| Cấp | Số thành viên trong mô hình thông thường | Dung lượng lý thuyết | Khả năng chịu lỗi theo mô hình |
|---|---|---:|---|
| RAID 0 | Thường từ 2 để có striping nhiều đĩa | N × S | Không bảo đảm chịu mất một thành viên |
| RAID 1 | Từ 2, một tập mirror | S | N−1 thành viên nếu còn một bản đầy đủ, nhất quán |
| RAID 5 | Từ 3 | (N−1) × S | Bất kỳ 1 thành viên |
| RAID 6 | Từ 4 | (N−2) × S | Bất kỳ 2 thành viên |
| RAID 10 | N chẵn, từ 4, hai bản theo cặp | N × S / 2 | Bất kỳ 1; nhiều lỗi chỉ khi mọi nhóm còn bản |

Giới hạn tối thiểu/tối đa của controller hay implementation có thể khác mô hình dạy học. Ví dụ Linux md có RAID10 tổng quát; một số controller gọi một mirror hai đĩa là RAID10. Đọc cấu hình thật trước khi dùng công thức hoặc quy tắc lỗi.

“Bất kỳ” trong cột cuối nói về mất toàn bộ thành viên với những giả định đã nêu, không bao gồm mọi dạng corrupt data, lỗi controller chung hay sự cố địa điểm.

### 8.2. Cùng bốn đĩa 2 TB

Mỗi TB trong ví dụ là 10^12 byte.

| Phương án với bốn đĩa | Dữ liệu lý thuyết | Dung lượng dành cho bản sao/parity | Hiệu suất |
|---|---:|---:|---:|
| RAID0 bốn thành viên | 8 TB | 0 TB | 100% |
| RAID1 một mirror bốn bản | 2 TB | 6 TB | 25% |
| RAID5 bốn thành viên | 6 TB | 2 TB | 75% |
| RAID6 bốn thành viên | 4 TB | 4 TB | 50% |
| RAID10 hai cặp mirror | 4 TB | 4 TB | 50% |

Nếu chỉ dùng hai đĩa trong RAID1 và để hai đĩa còn lại ngoài array, array ấy có 2 TB nhưng không phải cấu hình RAID1 bốn bản. Cần nêu vai trò từng đĩa: active member, spare, thiết bị độc lập hay chưa dùng.

RAID6 và RAID10 cùng 4 TB không có cùng quy tắc lỗi hoặc chi phí ghi. Dung lượng bằng nhau chỉ là một tiêu chí trùng nhau trong bộ dữ kiện này.

### 8.3. Cùng sáu đĩa 4 TB

| Cấp | Phép tính | Dữ liệu lý thuyết |
|---|---|---:|
| RAID0 | 6 × 4 | 24 TB |
| RAID1 sáu bản | 1 × 4 | 4 TB |
| RAID5 | (6−1) × 4 | 20 TB |
| RAID6 | (6−2) × 4 | 16 TB |
| RAID10 ba cặp | 6 × 4 / 2 | 12 TB |

Trong mô hình sáu đĩa này, RAID6 có thêm 4 TB so với RAID10 và bảo đảm kiểu hai lỗi bất kỳ. RAID10 có mô hình ghi mirror, không phải ghi hai parity. Muốn chọn cần thêm workload và yêu cầu suy giảm, không kết luận từ 16 so với 12.

### 8.4. Hot spare không cộng vào dung lượng dữ liệu đang dùng

Ví dụ có bảy đĩa vật lý 4 TB:

~~~text
6 đĩa active ở RAID6
1 đĩa hot spare
~~~

Dung lượng dữ liệu lý thuyết là:

~~~text
(6−2) × 4 = 16 TB
~~~

Không phải (7−2) × 4. Spare có thể được dùng làm đích dựng lại sau lỗi, nếu chính sách và tình trạng array cho phép. Nó không làm RAID6 đang hoạt động có khả năng bảo đảm chịu ba lỗi thành viên ngay lập tức.

Spare giúp rút ngắn thời gian đợi thiết bị thay thế, nhưng dữ liệu mất trên thành viên cũ vẫn cần được tái dựng lên spare. Trong khoảng đó, array chưa tự trở lại đủ dự phòng chỉ vì đĩa spare đã có mặt.

Cold spare là thiết bị dự phòng chưa tham gia tự động. Distributed spare hoặc các hệ thống erasure coding phân tán có cách tính khác; không đưa các tên đó vào công thức hot spare truyền thống nếu chưa biết implementation.

### 8.5. Đĩa khác dung lượng và kích thước thành viên

Ở các mô hình parity/mirror truyền thống dùng chung kích thước thành viên, phần có thể dùng thường bị giới hạn bởi một component size mà mọi active member cung cấp được.

Ví dụ RAID5 với các đĩa 2, 2, 4 và 4 TB, nếu mỗi thành viên chỉ dùng 2 TB:

~~~text
N = 4, S = 2 TB
Dung lượng RAID5 = (4−1) × 2 = 6 TB
~~~

Phần thừa trên hai đĩa lớn không tự thành dung lượng của array. Nó có thể được quản lý cách khác nếu thiết kế cho phép, nhưng sẽ làm topology phức tạp hơn.

Riêng RAID0 không áp một công thức đĩa nhỏ nhất cho mọi implementation như đã lưu ý. Cũng không giả định mọi NAS tự tối ưu dung lượng lẻ theo cùng cách.

Thiết bị thay thế “cùng 4 TB” cần đủ số sector/dung lượng component mà array yêu cầu. Nhãn dung lượng thương mại không thay kiểm tra kích thước thực.

### 8.6. TB lý thuyết khác TiB và dung lượng tệp khả dụng

~~~text
1 TB  = 1.000.000.000.000 byte
1 TiB = 1.099.511.627.776 byte
~~~

Một RAID5 lý thuyết 6 TB tương đương khoảng 5,46 TiB trước các overhead khác. Đây là đổi đơn vị, chưa phải mất dữ liệu.

Sau đó còn metadata RAID, phân vùng/LVM nếu có, filesystem, reserved space, snapshot và biên quản trị. Khi yêu cầu “cần 6 TiB dữ liệu”, một phương án có 6 TB lý thuyết chưa đáp ứng ngay cả trước khi xét overhead.

Cần ghi yêu cầu theo đơn vị rõ ràng và định nghĩa đó là array capacity, filesystem size hay dung lượng dữ liệu được phép chiếm sau khi chừa dự phòng.

## 9. Phân tích tổ hợp lỗi

### 9.1. RAID0, RAID1, RAID5 và RAID6

Theo giả định array nhất quán và không có lỗi khác:

| Tình huống | RAID0 | RAID1 một mirror N bản | RAID5 | RAID6 |
|---|---|---|---|---|
| Một thành viên mất | Không có redundancy để dựng lại | Còn ít nhất một bản thì dữ liệu có thể còn | Trong giới hạn | Trong giới hạn |
| Hai thành viên mất | Không bảo đảm | N≥3 và còn bản đầy đủ thì có thể còn | Vượt giới hạn | Trong giới hạn |
| Ba thành viên mất | Không bảo đảm | N≥4 và còn bản đầy đủ thì có thể còn | Vượt giới hạn | Vượt giới hạn |

Bảng không có nghĩa “RAID1 luôn an toàn hơn RAID6”: mirror nhiều bản dùng dung lượng rất khác, còn controller/network/power có thể tạo lỗi chung. Cần so các phương án có cùng nguồn lực và yêu cầu.

### 9.2. RAID10 bốn đĩa: liệt kê thay vì đoán

Cặp A gồm A1/A2; cặp B gồm B1/B2.

| Đĩa mất | Cặp A còn bản? | Cặp B còn bản? | Kết luận theo mô hình |
|---|---|---|---|
| A1 | Có A2 | Có B1/B2 | Còn đủ dữ liệu |
| A1 và B1 | Có A2 | Có B2 | Còn đủ dữ liệu, mất dự phòng ở hai cặp |
| A1 và B2 | Có A2 | Có B1 | Còn đủ dữ liệu, mất dự phòng ở hai cặp |
| A1 và A2 | Không | Có | Thiếu các vùng của cặp A |
| B1 và B2 | Có | Không | Thiếu các vùng của cặp B |
| A1, B1 và B2 | Có A2 | Không | Thiếu các vùng của cặp B |

Không thể quyết định chỉ từ số lỗi bằng 2. Điều kiện là các bản của **mọi vùng dữ liệu** còn tồn tại.

### 9.3. RAID10 tám đĩa theo bốn cặp

Với cặp A/B/C/D:

~~~text
Có thể sống với 4 lỗi:
  A1, B1, C1, D1 mất
  → còn A2, B2, C2, D2

Có thể mất khả năng phục hồi chỉ với 2 lỗi:
  A1, A2 mất
  → cặp A không còn bản
~~~

Do đó:

~~~text
Bảo đảm chịu: bất kỳ 1 lỗi thành viên
Có thể chịu: tới 4 lỗi nếu mỗi cặp chỉ mất một thành viên
Không bảo đảm: bất kỳ 2, 3 hay 4 lỗi
~~~

Câu “từ một tới một nửa số đĩa” chỉ hữu ích khi nói rõ sự khác nhau giữa worst-case guarantee và một số tổ hợp sống được. Nó không phải một xác suất mất dữ liệu.

Nếu có layout Linux md far/offset hoặc nhiều hơn hai bản, thay mô hình bằng bản đồ các replica thực tế trước khi phân tích.

### 9.4. Lỗi tương quan và miền lỗi

Hai thành viên là hai thiết bị logic chưa chắc là hai miền lỗi độc lập.

Ví dụ:

- Hai partition trên cùng một đĩa vật lý.
- Hai virtual disk cùng nằm trên một datastore/ổ vật lý.
- Nhiều đĩa cùng controller, nguồn, backplane hoặc enclosure.
- Thành viên cùng đợt lỗi firmware hay cùng bị thao tác quản trị nhầm.
- Tất cả bản nằm cùng địa điểm bị mất điện kéo dài, cháy hoặc mất cắp.

RAID không loại bỏ lỗi chung. Một mirror trên hai partition cùng đĩa không chịu được việc đĩa vật lý ấy chết. Thiết kế cần biết topology vật lý và giới hạn của nền tảng, không chỉ số đường dẫn trong lsblk.

## 10. Hiệu năng: hỏi đúng kiểu I/O

### 10.1. Throughput, IOPS và latency không thay nhau

| Đại lượng | Câu hỏi |
|---|---|
| Throughput | Mỗi giây truyền được bao nhiêu byte? |
| IOPS | Mỗi giây hoàn thành bao nhiêu thao tác theo kích thước/mẫu đã định? |
| Latency | Một thao tác chờ bao lâu, đặc biệt phần đuôi phân bố? |
| Durability của acknowledge | Khi ứng dụng được báo hoàn tất, dữ liệu đã an toàn ở tầng nào? |

Một cấu hình ghi tuần tự lớn rất nhanh chưa chắc có độ trễ tốt cho các ghi nhỏ đồng bộ. Nhiều request song song khác một luồng sync ghi từng block.

Đọc/ghi ngẫu nhiên, sequential, kích thước request, queue depth, cache hit/miss, fsync, full-stripe và khả năng thiết bị đều ảnh hưởng kết quả. Không lấy benchmark một file nhỏ vừa RAM làm tốc độ đĩa.

### 10.2. Kỳ vọng định tính

| Cấp | Đọc khi khỏe | Ghi khi khỏe | Điểm cần kiểm tra thực |
|---|---|---|---|
| RAID0 | Có thể song song tốt | Không chi phí redundancy | Mất thành viên không có rebuild |
| RAID1 | Có thể phân phối đọc giữa bản sao | Phải duy trì các bản | Luồng đọc/ghi đơn và sync latency |
| RAID5 | Đọc dữ liệu có thể dùng nhiều đĩa | Ghi nhỏ cần cập nhật parity | Full-stripe, cache và degraded I/O |
| RAID6 | Đọc có thể song song | Cần hai thông tin parity | Chi phí small-write và rebuild |
| RAID10 | Đọc từ các replica, có striping | Ghi các bản, không tính parity | Phân bố request và nhóm mirror |

Đây là hướng để đặt câu hỏi kiểm thử, không là cam kết RAID10 luôn thắng RAID6 trong mọi tác vụ hoặc RAID0 luôn đạt N lần tốc độ một đĩa.

Một controller có cache bảo vệ có thể gom ghi và thay đổi đường dữ liệu nhìn từ ứng dụng. Software RAID có thể dùng CPU hiện đại để xử lý parity nhanh. SSD, HDD và mạng có thể làm nút thắt khác nhau.

### 10.3. Ghi nhỏ kiểu read-modify-write

Mô hình giảng dạy cho một thay đổi nhỏ trong một stripe, không có dữ liệu/parity cũ trong cache:

~~~text
RAID5:
  đọc dữ liệu cũ
  đọc parity cũ
  tính parity mới
  ghi dữ liệu mới
  ghi parity mới
  → 2 đọc + 2 ghi = 4 I/O thành viên trong mô hình

RAID6:
  đọc dữ liệu cũ và 2 parity cũ
  tính thông tin mới
  ghi dữ liệu mới và 2 parity mới
  → 3 đọc + 3 ghi = 6 I/O thành viên trong mô hình

Mirror hai bản:
  ghi dữ liệu mới vào 2 bản
  → 2 I/O ghi thành viên trong mô hình
~~~

Đây là số **I/O**, không phải “RAID5 thực hiện bốn lần ghi”. Tính parity là công việc tính toán, không được đếm thành một disk I/O mới trong phép đếm trên.

Các mô hình write penalty giúp giải thích đánh đổi, nhưng cache, request coalescing, reconstruct-write, journaling và full-stripe writes có thể đổi đường thực hiện. Không chia IOPS quảng cáo của ổ cho 4 hoặc 6 rồi coi đó là số production đã đo.

### 10.4. Full-stripe writes

Nếu client cung cấp đủ dữ liệu mới cho toàn phần data của một stripe, parity có thể được tính từ tập mới mà không cần đọc lại các phần cũ theo mô hình small-write. Điều này giúp giải thích vì sao ghi tuần tự lớn trên parity RAID có thể khác xa ghi ngẫu nhiên nhỏ.

Ví dụ giả định chunk mỗi thành viên 256 KiB:

~~~text
RAID5 6 đĩa:
  5 chunk data + 1 parity
  data full stripe = 5 × 256 KiB = 1280 KiB

RAID6 6 đĩa:
  4 chunk data + 2 parity
  data full stripe = 4 × 256 KiB = 1024 KiB
~~~

Không tự đặt block size filesystem bằng full-stripe size. Các thông số có đơn vị và mục đích khác nhau. Alignment/tuning cần công cụ và tiêu chí đúng workload, không chỉ một sơ đồ.

### 10.5. Degraded và rebuild cũng là trạng thái hiệu năng

Khi thiếu thành viên, array phải dùng redundancy để phục vụ một số request. Khi rebuild, nó còn đọc và ghi để tái dựng dữ liệu, cạnh tranh tài nguyên với ứng dụng.

Một lựa chọn có thể đạt throughput yêu cầu khi khỏe nhưng không đạt latency trong thời gian rebuild. Nếu dịch vụ cần tiếp tục hoạt động qua lỗi, test và capacity planning phải bao gồm trạng thái suy giảm, không chỉ điểm benchmark cao nhất.

Không thực hiện fault injection hoặc benchmark ghi lên array đang phục vụ để tự đo. Dùng môi trường thử được phép với dữ liệu bỏ được, mô hình tương đương và tiêu chí dừng riêng.

## 11. Rebuild và thời gian ở trạng thái rủi ro

### 11.1. Degraded không đồng nghĩa dữ liệu đã mất, cũng không có nghĩa an toàn

Một array degraded vẫn có thể cung cấp dữ liệu nhờ redundancy. Tuy nhiên, số bản/phương trình dự phòng đã giảm và việc phục vụ I/O có thể cần thêm công việc.

Ví dụ:

~~~text
RAID5 mất 1 thành viên:
  vẫn trong giới hạn một lỗi
  nhưng không còn dư địa cho thành viên thứ hai mất

RAID6 mất 1 thành viên:
  còn khả năng chịu thêm một thành viên mất theo mô hình

RAID10 hai bản:
  nhóm vừa mất một bản còn dữ liệu
  nhưng mất nốt bản còn lại của nhóm đó làm thiếu dữ liệu
~~~

Không chờ đến khi filesystem không mount được mới điều tra. Cần cảnh báo tới người phụ trách, xác minh thành viên bằng định danh vật lý và bảo vệ dữ liệu theo quy trình.

### 11.2. Resync, recovery/rebuild và reshape khác nhau

| Hoạt động | Mục đích khái niệm |
|---|---|
| Resync | Đưa các bản sao/parity về trạng thái nhất quán theo cơ chế array |
| Recovery/rebuild | Dựng nội dung cần có lên thành viên thay thế hoặc spare |
| Check/scrub | Đọc/đối chiếu để phát hiện lỗi theo khả năng của lớp |
| Repair | Ghi thay đổi để xử lý các chênh lệch theo quy tắc |
| Reshape | Đổi cấu trúc như level, số thành viên hoặc layout |

Chúng không phải các tên khác của một việc. Reshape có thể có ràng buộc và nhu cầu bảo vệ riêng; không thực hiện chuyển RAID5 sang RAID6 chỉ từ một bảng capacity.

Rebuild thành công về trạng thái array chưa thay thế kiểm tra dữ liệu ứng dụng. Nếu đầu vào đã có sai dữ liệu không được phát hiện, array có thể nhân hoặc tái dựng theo thông tin sai.

### 11.3. Mỗi cấp dựng lại theo cách nào?

- Mirror lấy bản còn lại để tạo lại bản sao cần thiết.
- RAID5 dùng phần còn đọc được của stripe và parity để dựng lại phần thiếu.
- RAID6 dùng thông tin dư cùng dữ liệu còn lại để xử lý tới hai thành viên thiếu trong mô hình.
- RAID10 tìm bản sao còn lại của từng vùng theo layout.
- RAID0 không có redundancy nội bộ để dựng lại thành viên mất.

Khối lượng phải đọc/ghi không nhất thiết bằng số GiB của tệp mà người dùng thấy. Nhiều thiết kế rebuild ở lớp block/component, có cơ chế tối ưu riêng nếu được hỗ trợ. Không ước lượng chỉ từ `du` của một thư mục.

### 11.4. Thời gian rebuild không chỉ do dung lượng

Ví dụ số học độc lập, giả sử cần ghi lại 4 TB ở tốc độ hữu hiệu cố định 100 MB/s:

~~~text
4 × 10^12 byte / (100 × 10^6 byte/giây)
  = 40.000 giây
  ≈ 11,11 giờ
~~~

Đây là phép tính lý tưởng theo tốc độ đã giả định, chưa tính thời gian phát hiện lỗi, tìm/thay đĩa, overhead, các lần retry, lượng đọc từ thành viên khác và tranh chấp I/O.

Tốc độ thiết bị giảm theo vùng, lỗi đọc, workload ứng dụng, giới hạn controller và chính sách recovery có thể kéo dài thời gian. Một ETA đang hiển thị cũng có thể đổi khi tải đổi.

Không tăng tốc rebuild bằng một con số sysfs chung trên hệ thống đang phục vụ. Đánh đổi giữa thời gian khôi phục dự phòng và latency ứng dụng cần được xem theo yêu cầu cụ thể.

### 11.5. Lỗi đọc trong lúc rebuild

Rebuild buộc đọc nhiều vùng có thể lâu chưa được ứng dụng chạm tới. Một lỗi đọc không sửa được ở vùng cần thiết có thể làm một phần tái dựng thất bại hoặc đe dọa dữ liệu, tùy redundancy còn và cách implementation xử lý.

Không dùng một phép tính xác suất đơn giản từ nhãn thông số ổ để kết luận mọi rebuild RAID5 chắc chắn thất bại hoặc mọi RAID6 chắc chắn thành công. Lỗi có thể tương quan; error handling, phân bố dữ liệu, số lỗi thực và khả năng đọc còn lại đều quan trọng.

Cần giám sát thiết bị, kiểm tra phù hợp theo kế hoạch và backup được kiểm chứng. Việc scrub giúp phát hiện một số lỗi sớm, nhưng cũng sử dụng I/O và không phải bảo đảm phát hiện mọi sai dữ liệu.

### 11.6. Không nhầm spare đã tham gia với redundancy đã phục hồi

Khi spare được đưa vào recovery, nó chưa có đầy đủ nội dung cần thiết ngay lập tức. Trạng thái phải theo dõi tới khi recovery đạt yêu cầu và thành viên active/in-sync theo mô hình.

Nếu mất thêm một thành viên trong lúc spare mới dựng một phần, không đếm spare ấy như một bản đầy đủ đã có từ đầu. Sơ đồ số lỗi phải xét trạng thái thực, không chỉ số thiết bị vật lý còn cắm.

## 12. Mất điện, tính nhất quán và giới hạn bảo vệ

### 12.1. Một ghi logic có thể cần nhiều ghi thiết bị

Parity RAID cần cập nhật dữ liệu và thông tin parity tương ứng. Nếu mất điện giữa các ghi, các phần có thể không cùng phản ánh một trạng thái. Đây là nền của vấn đề write hole trong các ngữ cảnh parity RAID.

Mirror cũng có thể có các bản chưa đồng bộ sau một gián đoạn. Cơ chế quản lý trạng thái, journal/log/cache và resync cần được hiểu theo implementation.

Linux md có các lựa chọn consistency policy khác nhau. PPL là một cơ chế cụ thể cho RAID5 để xử lý partial parity trong tình huống được thiết kế, không phải tính năng chung tự có trên mọi array. Xem [Partial Parity Log](https://docs.kernel.org/driver-api/md/raid5-ppl.html).

### 12.2. Bitmap, parity journal và filesystem journal không giống nhau

| Cơ chế | Vai trò cần phân biệt |
|---|---|
| Write-intent bitmap | Ghi nhận vùng có thể cần đồng bộ, hỗ trợ thu hẹp phạm vi resync |
| Journal/log của RAID | Duy trì thông tin phục vụ tính nhất quán ở lớp array theo cơ chế hỗ trợ |
| Filesystem journal | Bảo vệ quá trình cập nhật của filesystem theo chế độ của nó |
| Backup | Giữ dữ liệu để phục hồi theo thời điểm/phạm vi đã thiết kế |

Có bitmap không tự chứng minh đã đóng mọi write hole. Có ext4 journal không thay thế parity consistency của lớp dưới. Có journal không tự bảo đảm ứng dụng đã gọi đồng bộ đúng cho dữ liệu nghiệp vụ.

Linux md RAID4/5/6 có cơ chế cache/journal với các yêu cầu riêng về thiết bị và chế độ; xem [RAID 4/5/6 cache](https://docs.kernel.org/driver-api/md/raid5-cache.html). Đừng thêm một ổ SSD bất kỳ rồi coi mọi ghi đã được bảo vệ.

### 12.3. Cache được bảo vệ khác cache chỉ để tăng điểm benchmark

Một controller có write-back cache cần cơ chế giữ hoặc phục hồi dữ liệu khi mất nguồn phù hợp với thiết kế. Tình trạng pin/flash bảo vệ và chính sách firmware có thể ảnh hưởng chế độ ghi thực.

UPS giảm một số rủi ro nguồn điện nhưng không ngăn mọi kernel panic, lỗi cable/controller, mất thiết bị hoặc lỗi nguồn riêng của thành phần. Device write cache và flush/FUA cũng cần được xử lý đúng theo cả stack.

Không vô hiệu hóa cơ chế đồng bộ chỉ để benchmark nhanh hơn. Khi so sánh RAID, phải ghi rõ acknowledge semantics và các lớp cache; số MB/s không có ngữ cảnh độ bền không đủ để chọn thiết kế.

### 12.4. Dirty cộng degraded là một tình huống riêng

Parity không nhất quán sau gián đoạn và đồng thời thiếu thành viên có thể khiến array không còn thông tin đáng tin để tái dựng. Linux md có bảo vệ khi khởi động một số trạng thái dirty/degraded vì nguy cơ corrupt data; xem [RAID arrays của nhân Linux](https://docs.kernel.org/admin-guide/md.html).

Không coi `--force` assemble là bước khắc phục mặc định khi array không lên. Ép vượt kiểm tra có thể chuyển một sự cố còn phân tích được thành dữ liệu bị ghi sai thêm.

Bài chỉ đọc trạng thái, không hướng dẫn ép khởi động hoặc repair một array có sự cố. Khi gặp trạng thái đó, giữ bằng chứng, giảm các thao tác ghi và theo quy trình phục hồi đúng phạm vi.

### 12.5. RAID không thay backup hoặc mã hóa

RAID không tự bảo vệ khỏi:

- User hoặc ứng dụng xóa/ghi đè dữ liệu đúng quyền.
- Malware sửa nội dung qua filesystem.
- Mất cả máy, enclosure hoặc địa điểm.
- Lỗi phần mềm lan sang mọi bản hiện hành.
- Nhu cầu quay lại một phiên bản tệp của ngày trước.
- Người có khả năng đọc đĩa khi thiết kế không có mã hóa.

RAID tăng khả năng duy trì dịch vụ trước một số lỗi thành viên. Backup cần khả năng giữ phiên bản, tách miền lỗi và phục hồi được. Mã hóa giải quyết phạm vi bí mật dữ liệu riêng. Không thay tên một cơ chế bằng cơ chế khác khi viết yêu cầu.

## 13. RAID nằm ở đâu trong stack Ubuntu?

### 13.1. Linux md và mdadm

Một mô hình thường gặp:

~~~text
Các đĩa/partition thành viên
  → Linux md array /dev/md/...
    → có thể là filesystem trực tiếp
    → hoặc PV/VG/LV
      → filesystem
        → mount
~~~

`mdadm` quản lý md array; không dùng lệnh tạo/assemble như một lệnh xem thông tin. `--detail` xem array đang hoạt động, `--examine` xem metadata của thành viên theo chế độ đọc tương ứng.

Số `md0` hay `md127` không tự thể hiện cấp RAID hoặc vai trò dữ liệu. Array UUID, thành viên, level và layout mới là thông tin cần đối chiếu.

### 13.2. LVM RAID

Một mô hình khác:

~~~text
Các PV trong VG
  → LV kiểu raid1/raid5/raid6/raid10...
    → filesystem
      → mount
~~~

LVM RAID dùng các loại segment và thành phần nội bộ để thực hiện layout. Có nhiều PV trong VG không tự biến một LV linear thành RAID. Cần xem segtype và ánh xạ cụ thể.

Tài liệu [lvmraid(7)](https://man7.org/linux/man-pages/man7/lvmraid.7.html) mô tả RAID LV và cách dữ liệu được đặt trên PV. Không dùng mdadm để thay thành viên của một LV chỉ vì bên trong cũng có cơ chế RAID.

### 13.3. Hardware RAID và filesystem có redundancy riêng

Hardware RAID có thể trình một virtual disk cho Linux. `lsblk` nhìn thấy một thiết bị không chứng minh chỉ có một ổ vật lý, và `/proc/mdstat` không có md array không chứng minh máy không có RAID.

Cần công cụ quản trị controller phù hợp để biết level, thành viên, cache, battery và rebuild. Không tạo software RAID chồng lên virtual disk như cách “bật dự phòng” mà không biết topology.

Btrfs/ZFS và hệ thống lưu trữ phân tán có các profile/thuật ngữ riêng. Một nhãn giống RAID không bảo đảm mọi quy tắc vận hành, integrity hoặc capacity giống Linux md truyền thống. Bài không mở rộng các công thức sang chúng nếu chưa có điều kiện cụ thể.

## 14. Thực hành quan sát và phân tích, không thay đổi array

### 14.1. Nhánh không có array thử

Nếu không được cấp một array để quan sát, dùng các layout và số liệu của bài để:

1. Vẽ data/mirror/parity trên các thành viên.
2. Tính capacity với cùng số active disk và cùng S.
3. Liệt kê các tổ hợp lỗi theo điều kiện đề.
4. Ghi hành vi dự kiến khi rebuild.
5. Chỉ ra dữ kiện thiếu trước khi chọn level.

Không tạo một RAID0/5/6 trên đĩa đang có để “có thứ cho lệnh đọc”. Đây là bài so sánh; không cần thay đổi lưu trữ để đạt mục tiêu.

### 14.2. Nhánh được cấp Linux md array thử

Người chuẩn bị VM phải cung cấp đường dẫn array, UUID, level/layout dự kiến và danh sách thành viên thử. Không tự chọn array của root hoặc một md device lạ.

Các lệnh đọc có phạm vi:

~~~bash
cat /proc/mdstat
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
~~~

Hai lệnh trên có thể liệt kê hệ thống; dùng để định vị và đối chiếu, không sửa các đối tượng nhìn thấy.

Điền đúng đường dẫn đã cấp, không chạy nguyên văn placeholder:

~~~bash
raid_dev='/dev/md/ARRAY_THU_DA_XAC_MINH'
sudo mdadm --detail "$raid_dev"
sudo blockdev --getsize64 "$raid_dev"
~~~

Trong detail, ghi:

~~~text
Array UUID và level
Raid Devices, Active Devices, Working Devices
Failed Devices và Spare Devices
State, Layout, Chunk Size nếu có
Array Size và component size được báo
Danh sách vai trò/thành viên
Trạng thái recovery/resync/reshape nếu đang có
~~~

Một thiết bị spare không phải thành viên active đã đồng bộ. Working count có thể bao gồm spare theo cách báo cáo; không dùng một cột count thay toàn bộ bảng thành viên.

Nếu đầu ra khác hồ sơ được cấp, dừng ở quan sát và ghi nhận. Không assemble, fail, remove, add, grow, zero-superblock hoặc tạo lại array để ép giống mô hình.

### 14.3. Đọc /proc/mdstat không suy diễn quá mức

Một dòng minh họa đã rút gọn:

~~~text
md127 : active raid5 lab3[3] lab2[2] lab1[1] lab0[0]
        ... super 1.2 level 5, ... chunk, ...
        [4/3] [UU_U]
~~~

Đây là dữ liệu minh họa, không phải thiết bị để chạy lệnh. `[4/3]` cùng `[UU_U]` trong ngữ cảnh này cho biết array dự kiến bốn thành viên và hiện có ba vị trí hoạt động/in-sync tương ứng theo báo cáo. Cần xem detail để xác định thành viên/vai trò và trạng thái chính xác.

Một dấu gạch dưới không tự cho biết serial vật lý hoặc ổ nào được phép rút. Một dòng recovery phần trăm cũng không phải dữ liệu checksum của ứng dụng.

### 14.4. Quan sát LVM RAID bằng công cụ LVM

Chỉ nếu môi trường được cấp dùng LVM RAID:

~~~bash
sudo lvs -a -o vg_name,lv_name,lv_size,segtype,lv_attr,devices
sudo pvs -o pv_name,pv_uuid,vg_name,pv_size,pv_free
~~~

`-a` có thể hiện các LV nội bộ. Không xóa chúng vì trông “không được mount”; chúng có thể là thành phần cần thiết của RAID LV.

Đối chiếu đúng VG/LV và segtype. LV linear trên hai PV chưa có redundancy từ việc có hai thiết bị nền. Giữ thao tác ở chế độ đọc và không chuyển đổi cấp RAID trong bài.

### 14.5. Không khởi chạy check/repair như lệnh quan sát thụ động

Đọc trạng thái khác với yêu cầu array bắt đầu scrub hoặc repair. Một hoạt động check tiêu thụ I/O, có thể gặp xử lý lỗi thiết bị; repair có thể ghi thay đổi.

Mismatches không được hiểu là số tệp bị hỏng. Bộ đếm thường theo đơn vị/vùng kiểm tra và có ngữ nghĩa riêng theo cấp/implementation. Nó không tự xác định bên mirror nào là bản đúng để chép qua bên kia.

Không viết vào sysfs `sync_action`, không đổi policy và không chạy repair để làm counter về 0 trong bài. Nếu quan sát thấy mismatch, ghi trạng thái và chuyển tới quy trình điều tra; đừng che một dữ kiện chưa được giải thích.

### 14.6. Sản phẩm quan sát

| Phần báo cáo | Điều cần thể hiện |
|---|---|
| Phạm vi | Array thử được cấp hoặc bài tính trên giấy |
| Layout | Level, số bản/parity, vị trí liên quan tới lỗi |
| Capacity | N active, S, spare, đơn vị và overhead chưa tính |
| Lỗi | Bảo đảm chịu gì, tổ hợp nào có điều kiện |
| Hiệu năng | Workload nào đang được bàn, dữ kiện chưa đo |
| Recovery | Trạng thái hiện tại và giới hạn kết luận |
| Stack | md/LVM/controller nào quản lý |
| Giới hạn | Không fault injection, không benchmark hoặc sửa array |

Không có cleanup thay đổi array vì bài không tạo hoặc chỉnh array. Giữ nguyên dữ liệu/trạng thái môi trường đã được cấp.

## 15. Chọn phương án theo yêu cầu cụ thể

### 15.1. Bắt đầu từ điều kiện bắt buộc

Một phiếu thiết kế nên ghi:

~~~text
Dung lượng dữ liệu hiện tại, tăng trưởng và biên cần giữ
Đơn vị: TB hay TiB
Số thiết bị vật lý và vai trò từng thiết bị
Yêu cầu lỗi: bất kỳ một, bất kỳ hai, hay theo miền lỗi nào
Thời gian được phép ngừng và mức suy giảm chấp nhận được
Workload: kích thước I/O, random/sequential, tỷ lệ đọc/ghi, sync
Kết quả cần đạt khi khỏe và khi rebuild
Stack quản lý: md, LVM RAID hay hardware controller
Backup, kiểm chứng khôi phục, monitoring và người xử lý cảnh báo
Giới hạn/chưa có bằng chứng
~~~

Các yêu cầu có thể mâu thuẫn. Khi đó, câu trả lời đúng là thay nguồn lực hoặc yêu cầu, không chọn một cấp có vẻ gần nhất rồi giấu điều kiện không đạt.

Một bảng thông số nhà cung cấp giúp xem các cấp được hỗ trợ và mô tả tính chất, nhưng giới hạn sản phẩm cụ thể không tự trở thành định nghĩa chung cho Linux md. Ví dụ [bảng RAID của Dell](https://www.dell.com/support/kbdoc/en-us/000128635/dell-servers-what-are-the-raid-levels-and-their-specifications) cần được đọc trong ngữ cảnh controller/server mà nó mô tả.

### 15.2. Ca A — hai đĩa cho hệ điều hành

Dữ kiện:

~~~text
2 đĩa 2 TB
Muốn tiếp tục truy cập dữ liệu khi một đĩa mất
Không cần cộng dung lượng thành 4 TB
Có backup riêng
~~~

RAID1 là ứng viên đơn giản cho dữ liệu theo mô hình hai bản. RAID0 không đáp ứng yêu cầu một thành viên mất; RAID5/6 không thuộc mô hình đủ số active disk thông thường của ca.

Với boot, phải thêm tiêu chí firmware/bootloader và môi trường phục hồi từ đĩa còn lại. Chỉ mirror filesystem không chứng minh máy có thể boot khi một thành viên vật lý bị tháo.

Một implementation có thể gọi cấu hình hai bản hai đĩa là RAID10; cần đọc layout thật. Trong báo cáo so sánh, mô tả rõ “mirror hai bản” giúp tránh tranh luận chỉ dựa vào tên.

### 15.3. Ca B — workload ghi nhỏ với sáu đĩa

Dữ kiện:

~~~text
6 đĩa bằng nhau, mỗi đĩa 4 TB
Yêu cầu array capacity lý thuyết ít nhất 12 TB
Dữ liệu nghiệp vụ hiện tại 8 TB, còn phải kiểm tra filesystem/biên tăng trưởng
Nhiều ghi nhỏ đồng bộ
Yêu cầu chịu bất kỳ một lỗi thành viên
Có thể cấp ngân sách dung lượng cho mirror
~~~

RAID10 ba cặp là ứng viên để kiểm thử vì đạt 12 TB và dùng đường ghi các bản sao thay vì cập nhật parity. RAID6 đạt 16 TB và có dư địa hai lỗi; nó cũng là phương án cần xem nếu yêu cầu capacity/growth quan trọng.

Không thể kết luận latency chỉ từ level. Cần benchmark phù hợp trên môi trường thử, có sync semantics và cả trạng thái rebuild. Nếu 12 TB lý thuyết không đủ biên filesystem/tăng trưởng thực tế, phương án RAID10 chưa đạt dù phép chia N/2 đúng.

### 15.4. Ca C — yêu cầu không tương thích với sáu đĩa

Dữ kiện:

~~~text
6 đĩa 4 TB
Cần ít nhất 18 TB array capacity lý thuyết
Cần chịu bất kỳ hai thành viên mất
Không tính spare vào sáu active disk
~~~

So sánh:

| Cấp | Capacity | Kiểu hai lỗi | Đạt đồng thời? |
|---|---:|---|---|
| RAID0 | 24 TB | Không | Không |
| RAID1 sáu bản | 4 TB | Có theo mirror còn bản | Không đủ capacity |
| RAID5 | 20 TB | Không bảo đảm hai lỗi | Không |
| RAID6 | 16 TB | Có theo mô hình | Không đủ capacity |
| RAID10 ba cặp | 12 TB | Chỉ một số tổ hợp | Không |

Không có cấp nào trong năm mô hình đáp ứng đồng thời. Có thể cần thêm dung lượng/thành viên, đổi thiết bị hoặc thay yêu cầu. Theo mô hình bằng nhau, bảy active disk 4 TB ở RAID6 cho 20 TB lý thuyết; nếu muốn thêm một hot spare thì cần thiết bị ngoài bảy active disk đó.

Con số 20 TB vẫn phải đối chiếu overhead và biên nếu 18 TB là yêu cầu dữ liệu dùng được thực, thay vì chỉ array capacity. Không gọi một phép tính đáp ứng lý thuyết là thiết kế đã triển khai và kiểm thử.

### 15.5. Ca D — vùng scratch tái tạo được

Dữ kiện:

~~~text
4 thiết bị thử
Nội dung chỉ là sản phẩm tạm từ nguồn đã có backup
Tự động tái tạo được và chấp nhận ngừng để dựng lại
Mục tiêu cần kiểm tra là throughput của pipeline
~~~

RAID0 có thể là ứng viên vì ưu tiên capacity/parallelism và rủi ro mất array đã được chấp nhận. Cũng cần so với thiết kế nhiều vùng độc lập: một pipeline có thể phân chia tác vụ giữa thiết bị mà không cần một array chung.

Cần đo thời gian tái tạo và tác động khi mất scratch. Không dùng nhãn “tạm” cho dữ liệu duy nhất chưa upload hoặc chưa có bản gốc an toàn.

### 15.6. Ca E — dữ liệu quan trọng, đọc nhiều không xóa nhu cầu phục hồi

Một kho tài liệu đọc nhiều có thể tận dụng parity RAID để đạt tỷ lệ capacity tốt, nhưng việc đọc nhiều không tự làm RAID5 phù hợp với mọi kích thước/nhóm đĩa.

Cần xem thời gian phát hiện/thay thiết bị, lỗi đọc, số thành viên, yêu cầu hai lỗi và ảnh hưởng rebuild. Nếu yêu cầu bắt buộc là bất kỳ hai thành viên mất, loại RAID5 ở bước điều kiện thay vì cố dùng backup làm lý do gọi nó là hai lỗi.

Backup vẫn cần cho cả RAID6 lẫn RAID10. Khả năng tiếp tục phục vụ qua lỗi đĩa và khả năng khôi phục tệp bị xóa là hai mục tiêu riêng.

## 16. Bài tập tự luyện

Mỗi bài là một tình huống độc lập. Dùng giả định đĩa bằng nhau, array trước đó nhất quán, không có lỗi khác và bỏ metadata/filesystem trừ khi đề nêu. RAID10 trong các bài ghi “theo cặp” có hai bản trong mỗi cặp cố định.

### Bài 1 — Tính capacity cùng nguồn lực

Có sáu active disk, mỗi đĩa 4 TB. Tính dung lượng lý thuyết và hiệu suất capacity của RAID0, một RAID1 sáu bản, RAID5, RAID6 và RAID10 ba cặp.

Vì sao kết quả RAID1 không bằng RAID10?

### Bài 2 — Spare và số active disk

Có bảy đĩa vật lý 4 TB; sáu đĩa active ở RAID6 và một hot spare.

1. Capacity lý thuyết là bao nhiêu?
2. Spare có làm array bảo đảm chịu ba active member mất ngay lập tức không?
3. Khi spare bắt đầu rebuild, đã được coi là một bản đầy đủ chưa?

### Bài 3 — RAID10 hai lỗi

RAID10 có cặp A1/A2 và B1/B2. Phân loại các tổ hợp:

~~~text
A1 mất
A1 và B2 mất
A1 và A2 mất
A1, B1 và B2 mất
~~~

Cho biết trường hợp nào còn đủ bản sao theo mô hình và vì sao. Không chỉ đếm số lỗi.

### Bài 4 — RAID10 nhiều cặp

RAID10 tám đĩa gồm A1/A2, B1/B2, C1/C2 và D1/D2.

Nêu một tổ hợp bốn lỗi vẫn còn đủ dữ liệu và một tổ hợp hai lỗi làm thiếu dữ liệu. Viết lại câu “RAID10 chịu hỏng một nửa số đĩa” cho chính xác.

### Bài 5 — Parity XOR

Cho:

~~~text
A = 1010
B = 1100
C = 0110
P = A XOR B XOR C
~~~

Tính P. Nếu biết B mất và A/C/P còn đọc đúng, dựng lại B. Nếu cả A và B cùng mất, một phương trình parity có đủ để giải riêng cả hai không?

### Bài 6 — RAID5 so với RAID6 cùng bốn đĩa

Có bốn đĩa 2 TB. So sánh capacity RAID5/RAID6 và kết quả khi bất kỳ hai thành viên mất.

Một người muốn RAID5 vì “dung lượng hơn 50%”. Con số đó đúng theo mẫu này không? Capacity có đủ quyết định khi yêu cầu bắt buộc là hai lỗi không?

### Bài 7 — TB và TiB

Một phương án có capacity lý thuyết 6 TB. Yêu cầu của ứng dụng là 6 TiB dữ liệu khả dụng, chưa kể dự phòng.

Chỉ riêng đổi đơn vị đã đủ loại phương án đó chưa? Tính xấp xỉ 6 TB theo TiB và nêu các overhead còn phải xét.

### Bài 8 — Write penalty có giả định

Giả sử có 100 cập nhật nhỏ độc lập, đều theo đường read-modify-write và không dùng cache/full-stripe/coalescing. Mỗi cập nhật chỉ thay một phần data.

Tính số I/O đọc/ghi thành viên theo mô hình cho RAID5 và RAID6. Với mirror hai bản, đếm số ghi dữ liệu. Vì sao không gọi RAID5 là “400 lần ghi”?

### Bài 9 — Full-stripe data

Một array có sáu active disk, chunk mỗi thành viên 256 KiB. Tính kích thước phần data của một full stripe ở RAID5 và RAID6.

Có nên đặt block size filesystem bằng con số full-stripe data vừa tính chỉ vì chúng đều là đơn vị lưu trữ không?

### Bài 10 — Bất kỳ hai lỗi và capacity

Có sáu đĩa 4 TB, cần ít nhất 18 TB array capacity lý thuyết và chịu bất kỳ hai active member mất.

Cấp RAID nào trong năm mô hình của bài đáp ứng đồng thời? Nếu không có, đề xuất thay đổi ở mức nguồn lực/yêu cầu, không cần chọn sản phẩm hoặc viết lệnh.

### Bài 11 — Rebuild và dự báo thời gian

Giả sử phải dựng lại 4 TB ở tốc độ hữu hiệu cố định 100 MB/s, dùng đơn vị thập phân. Tính thời gian lý tưởng theo giây và giờ.

Nêu ít nhất bốn yếu tố làm thời gian thực khác kết quả. Vì sao không lấy số GiB của thư mục ứng dụng làm lượng rebuild mặc định?

### Bài 12 — Hai virtual disk có thật sự độc lập?

VM có hai virtual disk trên cùng một physical disk của host. Bên trong guest tạo mirror.

Guest chịu được trường hợp mất cả physical disk đó không? Nêu hai miền lỗi khác cần đánh giá khi thiết kế nhiều thành viên.

### Bài 13 — Stack và công cụ

Máy A có LV `linear` dùng hai PV. Máy B có LV `raid1`. Máy C chỉ có một virtual disk mà hardware controller cung cấp; `/proc/mdstat` trống.

1. Máy A có tự là RAID vì dùng hai PV không?
2. Nên quan sát máy B bằng họ công cụ nào?
3. Có thể kết luận máy C không có RAID không?

### Bài 14 — Đọc trạng thái md

Một output mẫu RAID5 có `[4/3] [UU_U]` và một spare đang recovery 35%.

1. Có đang đủ bốn thành viên in-sync theo mẫu không?
2. Spare đã là dữ liệu đầy đủ để cộng thêm một mức chịu lỗi chưa?
3. Output có cho biết serial ổ cần rút không?
4. Có được đánh fail thêm một thành viên để kiểm chứng lý thuyết trên array thật không?

### Bài 15 — Mismatch và bảo vệ ghi

Một array báo mismatch sau check. Người học định chạy repair ngay để counter về 0. Người khác nói đã có ext4 journal và bitmap nên mọi write hole chắc chắn được xử lý.

Nêu giới hạn của cả hai kết luận. Cần phân biệt những lớp/cơ chế nào trước khi thay đổi?

### Bài 16 — RAID và backup

Một máy dùng RAID6. User xóa nhầm thư mục; array vẫn healthy. Có người nói RAID6 phải dựng lại thư mục vì không có đĩa hỏng.

Giải thích vì sao không đúng. Đề xuất loại bằng chứng và cơ chế cần có để phục hồi dữ liệu theo thời điểm, không đưa lệnh khôi phục vào máy thật.

## 17. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Tổng dung lượng thành viên là 24 TB.

| Cấp | Capacity | Hiệu suất |
|---|---:|---:|
| RAID0 | 24 TB | 100% |
| RAID1 sáu bản | 4 TB | 16,67% |
| RAID5 | 20 TB | 83,33% |
| RAID6 | 16 TB | 66,67% |
| RAID10 ba cặp | 12 TB | 50% |

RAID1 ở đề là sáu bản cùng toàn bộ không gian dữ liệu. RAID10 chia dữ liệu giữa ba nhóm mirror hai bản. Chúng không có cùng số bản của từng vùng hoặc cùng cơ chế phân bố.

### Bài 2

Capacity bằng (6−2) × 4 = 16 TB. Spare không nằm trong sáu active disk tính công thức.

Spare không tăng mức bảo đảm từ hai lên ba lỗi ngay lập tức. Khi recovery mới bắt đầu hoặc chưa đủ, nó chưa chứa đầy đủ phần cần có. Theo dõi đến trạng thái hoàn tất/in-sync phù hợp, không đếm chỉ từ việc thiết bị đang cắm.

### Bài 3

- A1 mất: còn A2 cho cặp A, cặp B còn đủ; sống theo mô hình.
- A1 và B2 mất: còn A2/B1; sống nhưng mỗi cặp mất bản dư.
- A1 và A2 mất: cặp A hết bản; thiếu dữ liệu.
- A1, B1 và B2 mất: cặp B hết bản; thiếu dữ liệu.

Điều kiện quyết định là còn bản cho từng vùng, không chỉ số thiết bị còn lại.

### Bài 4

Một tổ hợp sống: A1, B1, C1, D1 mất; mọi cặp còn thành viên số 2.

Một tổ hợp không sống theo mô hình: A1 và A2 mất. Dù còn sáu đĩa, vùng dữ liệu của cặp A không còn bản.

Câu phù hợp: “RAID10 hai bản theo cặp bảo đảm chịu bất kỳ một lỗi thành viên; có thể chịu tới một nửa thành viên mất nếu mỗi cặp vẫn còn một bản.” Không dùng câu này cho layout tổng quát chưa biết mapping.

### Bài 5

~~~text
1010 XOR 1100 = 0110
0110 XOR 0110 = 0000
P = 0000

B = A XOR C XOR P
  = 1010 XOR 0110 XOR 0000
  = 1100
~~~

Nếu A và B đều chưa biết, một phương trình P cùng C chỉ cho thông tin về kết hợp của A/B, không xác định duy nhất từng giá trị. Cần thông tin dư độc lập bổ sung hoặc các bản dữ liệu khác.

### Bài 6

RAID5 cho 6 TB; RAID6 cho 4 TB. 6 TB lớn hơn 4 TB một lượng 2 TB, tức 50% so với 4 TB.

Nếu yêu cầu bắt buộc là bất kỳ hai lỗi, RAID5 không đạt mô hình chịu lỗi dù capacity tốt hơn. RAID6 đạt điều kiện ấy trong giả định của bài. Vẫn cần kiểm tra overhead, workload và phục hồi.

### Bài 7

~~~text
6 × 10^12 / 2^40 ≈ 5,46 TiB
~~~

Chưa tới 6 TiB ngay cả trước overhead. Còn metadata RAID, filesystem, dự trữ, snapshot nếu có và biên tăng trưởng. Phải thống nhất yêu cầu là capacity logic của array hay dung lượng dữ liệu có thể sử dụng.

### Bài 8

RAID5: 100 × (2 đọc + 2 ghi) = 200 đọc + 200 ghi = 400 I/O.

RAID6: 100 × (3 đọc + 3 ghi) = 300 đọc + 300 ghi = 600 I/O.

Mirror hai bản: 100 × 2 = 200 ghi thành viên trong mô hình.

Không gọi RAID5 là 400 ghi vì một nửa số thao tác ở mô hình đó là đọc. Những con số này không phải benchmark hoặc cam kết mỗi request thật đều đi qua đúng đường như giả định.

### Bài 9

RAID5: 5 chunk data × 256 KiB = 1280 KiB.

RAID6: 4 chunk data × 256 KiB = 1024 KiB.

Không đặt filesystem block bằng full-stripe data chỉ vì đều có đơn vị byte. Chúng phục vụ các lớp khác nhau; alignment và tuning phải được triển khai theo khả năng công cụ/filesystem và workload được kiểm thử.

### Bài 10

Không có cấp nào đạt đồng thời. RAID5 đạt 20 TB nhưng không bảo đảm hai lỗi; RAID6 chịu hai lỗi nhưng chỉ 16 TB; RAID10 vừa thiếu capacity vừa chỉ có một số tổ hợp hai lỗi sống; RAID0/RAID1 không đáp ứng cả hai.

Có thể tăng số active disk hoặc dung lượng thành viên, hoặc điều chỉnh yêu cầu theo quyết định thiết kế. Theo mô hình, bảy active disk 4 TB ở RAID6 cho 20 TB lý thuyết; spare và biên dữ liệu thực vẫn cần tính riêng.

### Bài 11

~~~text
4 × 10^12 / (100 × 10^6) = 40.000 giây
40.000 / 3600 ≈ 11,11 giờ
~~~

Thời gian thực chịu ảnh hưởng tải ứng dụng, tốc độ vùng thiết bị, controller/bus, khối lượng đọc từ thành viên, retry/error, giới hạn recovery và thời gian phát hiện/thay đĩa.

Rebuild làm việc ở lớp block/component theo cơ chế array, không mặc nhiên chỉ sao chép các tệp hiện có trong một thư mục. `du` không phải lượng công việc rebuild được bảo đảm.

### Bài 12

Không. Cả hai virtual disk có cùng physical disk là miền lỗi chung; đĩa đó mất có thể làm cả hai thành viên guest mất.

Cần xem controller, nguồn, backplane, enclosure, datastore, firmware và vị trí vật lý. Hai đường dẫn thiết bị logic không tự là hai miền lỗi độc lập.

### Bài 13

Máy A không tự có RAID; LV linear chỉ ánh xạ các vùng trên PV và không tạo bản sao/parity.

Máy B cần họ công cụ LVM để xem LV RAID và thành phần nội bộ. Không dùng mdadm như công cụ thay PV của LV đó.

Máy C có thể dùng hardware RAID ẩn phía dưới virtual disk. Cần công cụ/controller inventory để kết luận; mdstat trống chỉ cho biết không thấy Linux md array trong góc nhìn ấy.

### Bài 14

Mẫu biểu thị hiện chưa đủ bốn vị trí active/in-sync. Spare recovery 35% chưa phải toàn bộ nội dung được tái dựng và không tăng mức chịu lỗi như một bản đầy đủ ngay lập tức.

Output rút gọn không đủ chọn serial/slot vật lý. Cần detail, inventory và mapping đã xác minh. Không fail thêm đĩa trên array thật để kiểm tra bài lý thuyết; đó là thay đổi có rủi ro ngoài phạm vi quan sát.

### Bài 15

Mismatch là một dữ kiện về sự không khớp trong phạm vi kiểm tra; nó không tự cho biết số tệp hỏng hoặc bên nào là bản đúng. Repair có thể ghi thay đổi nên không phải bước làm đẹp counter.

Filesystem journal, write-intent bitmap, parity journal/PPL và cache protection là các cơ chế khác lớp. Cần biết level, consistency policy, trạng thái trước/sau, lỗi thiết bị và khả năng của implementation. Không suy ra mọi write hole đã được xử lý chỉ từ hai nhãn ext4 và bitmap.

### Bài 16

Xóa đúng quyền là một thay đổi dữ liệu hợp lệ ở góc nhìn block; RAID có thể phản ánh thay đổi đó đồng bộ lên dữ liệu và parity. Healthy không có nghĩa giữ lịch sử thư mục trước khi xóa.

Cần backup/version/snapshot phù hợp và đã kiểm chứng khả năng phục hồi, cùng thời điểm mong muốn, phạm vi dữ liệu và metadata. Snapshot cùng miền lỗi cũng cần được đánh giá riêng; không gọi nó là bản sao độc lập chỉ từ tên.

## 18. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi tính được capacity với N/S và spare rõ ràng, giải thích được bản sao/parity nằm ở đâu và xác định lỗi có điều kiện thay vì chỉ ghi một số đĩa chịu hỏng.

Một đề xuất cần nêu yêu cầu bắt buộc, phương án nào đạt, điều gì chưa được đo và trạng thái suy giảm/rebuild phải đáp ứng ra sao. Không dùng số cấp RAID, một bảng tốc độ chung hoặc từ “healthy” thay thế kiểm chứng dữ liệu.

Với thực hành, hoàn thành sơ đồ, phép tính, phân tích lỗi và báo cáo quan sát đúng phạm vi. Array được cấp vẫn giữ nguyên; các bước tạo, thay đĩa, rebuild có chủ đích hoặc chuyển cấp cần một bài thực hành và kế hoạch riêng.

