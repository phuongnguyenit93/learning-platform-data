# Thiết kế nút theo trang và tận dụng quét liên tiếp

## Vì sao cấu trúc dữ liệu ngoài bộ nhớ cần cách thiết kế riêng?

Mảng, cây tìm kiếm và bảng băm thường được giới thiệu với giả định dữ liệu nằm trong RAM. Khi dữ liệu lớn hơn bộ nhớ chính, chương trình phải đọc và ghi dữ liệu qua thiết bị lưu trữ. Lúc này, chi phí truy cập phụ thuộc nhiều vào số lần chuyển dữ liệu giữa thiết bị lưu trữ và RAM, chứ không chỉ số phép so sánh hay phép tính của CPU.

Thiết bị lưu trữ chuyển dữ liệu theo đơn vị khối hoặc trang. Vì vậy, đọc một phần tử nhỏ thường kéo theo việc nạp cả trang chứa phần tử đó. Nếu chương trình liên tục truy cập các trang rời rạc, thời gian chờ I/O có thể lấn át thời gian xử lý. Ngược lại, nếu một lần đọc mang về nhiều dữ liệu hữu ích và chương trình xử lý chúng liên tiếp, chi phí I/O được chia đều cho nhiều bản ghi.

Trong module cấu trúc dữ liệu, ta học cách lựa chọn mảng, danh sách liên kết, cây, heap, bảng băm và đồ thị theo thao tác cùng độ phức tạp thời gian, bộ nhớ. Với dữ liệu ngoài bộ nhớ, cần thêm một câu hỏi: **mỗi thao tác phải đọc hoặc ghi bao nhiêu trang?** Thiết kế nút theo trang và tổ chức quét liên tiếp là hai cách quan trọng để giảm số lần I/O.

## Mô hình I/O ngoài bộ nhớ

Một mô hình đơn giản thường dùng có ba tham số:

- `N`: số phần tử hoặc bản ghi của dữ liệu.
- `B`: số phần tử có thể chứa trong một khối/trang I/O.
- `M`: số phần tử có thể giữ trong bộ nhớ chính để xử lý cùng lúc.

Một lần đọc hoặc ghi một trang được tính là một I/O. Phép tính trên dữ liệu đã ở trong RAM được xem là miễn phí trong phân tích I/O cơ bản. Mô hình này không mô tả đầy đủ mọi đặc tính của SSD, HDD hay hệ thống lưu trữ phân tán, nhưng giúp so sánh cách tổ chức dữ liệu.

Nếu đọc toàn bộ `N` phần tử theo từng trang, số I/O cần thiết xấp xỉ:

`ceil(N / B)`

Do đó, quét tuần tự toàn bộ dữ liệu có chi phí I/O là `O(N/B)`. Trong khi đó, nếu mỗi lần tìm kiếm phải đọc một trang mới ở vị trí khó dự đoán, một thao tác có thể tốn gần một I/O dù chỉ cần một bản ghi.

Cần phân biệt hai loại độ phức tạp:

| Đại lượng | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| CPU time | Cần bao nhiêu phép so sánh, tính toán? | Tìm nhị phân trong một trang có `O(log B)` phép so sánh |
| I/O complexity | Cần đọc/ghi bao nhiêu trang? | Tìm một trang trong cây B có `O(log_B N)` I/O |

Một thuật toán có ít phép so sánh vẫn có thể chậm nếu nó gây ra nhiều lần đọc trang ngẫu nhiên. Ngược lại, quét nhiều bản ghi có thể hiệu quả nếu chúng nằm trong các trang được đọc liên tiếp.

## Vì sao nút cây nên vừa một trang?

Trong RAM, nút cây nhị phân thường có hai nhánh. Với dữ liệu ngoài bộ nhớ, cây nhị phân có thể quá cao: mỗi mức có thể buộc chương trình đọc một trang khác. Cây B và cây B+ giải quyết vấn đề bằng cách lưu nhiều khóa và nhiều con trong một nút.

Một nút có kích thước gần bằng một trang cho phép một lần I/O nạp toàn bộ khóa và con trỏ cần thiết ở mức đó. Vì mỗi nút có nhiều nhánh, chiều cao cây giảm đáng kể. Nếu một nút có hệ số phân nhánh trung bình là `f`, chiều cao có quy mô `O(log_f N)` thay vì `O(log₂ N)`.

Đặt `f` xấp xỉ số nhánh tối đa của nút. Khi trang lớn hơn hoặc mỗi khóa và con trỏ nhỏ hơn, nút có thể chứa nhiều nhánh hơn. Tuy nhiên, không nên chỉ tối đa hóa số khóa bằng mọi giá: nút còn cần header, metadata, vùng trống cho cập nhật, thông tin kiểm tra lỗi và có thể cả dữ liệu có độ dài thay đổi.

### Ước lượng số nhánh của một nút

Giả sử một trang có kích thước `P` byte. Một nút nội bộ lưu:

- `p` con trỏ đến các nút con, mỗi con trỏ `c` byte.
- `p - 1` khóa phân cách, mỗi khóa có kích thước cố định `k` byte.
- Header và metadata có tổng kích thước `h` byte.

Điều kiện để nút vừa một trang là:

`p*c + (p - 1)*k + h <= P`

Suy ra:

`p <= floor((P - h + k) / (c + k))`

Ví dụ, trang có `P = 4096` byte, header chiếm `h = 64` byte, khóa và con trỏ đều dài `8` byte. Khi đó:

`p <= floor((4096 - 64 + 8) / 16) = 252`

Nút nội bộ có thể chứa tối đa khoảng `252` con trỏ và `251` khóa theo giả định đơn giản này. Số thực tế thường thấp hơn do căn chỉnh bộ nhớ, slot directory, checksum, vùng trống, khóa có độ dài biến đổi hoặc metadata của hệ thống.

Nếu cây có hệ số phân nhánh khoảng `200`, số mức cần thiết để định tuyến tới hàng tỷ khóa nhỏ hơn nhiều so với cây nhị phân. Mỗi mức vẫn có thể cần một I/O nếu trang chưa nằm trong cache, nên giảm chiều cao thường đem lại lợi ích trực tiếp.

### Ví dụ trực quan về một nút

Một nút nội bộ có các khóa phân cách theo thứ tự:

~~~
+------------------------------------------------+
| Header | K1 | K2 | K3 | ... | Kt               |
+------------------------------------------------+
|  P0  |  P1  |  P2  |  P3  | ... | Pt           |
+------------------------------------------------+
~~~

Nếu khóa cần tìm nhỏ hơn `K1`, đi theo `P0`; nếu nằm giữa `K1` và `K2`, đi theo `P1`; nếu lớn hơn mọi khóa, đi theo `Pt`. Các khóa trong nút thường được sắp xếp để có thể tìm nhánh bằng tìm kiếm nhị phân hoặc một chiến lược tìm kiếm phù hợp với kích thước trang.

Sơ đồ trên chỉ minh họa quan hệ giữa khóa và con trỏ. Cách bố trí byte thực tế có thể đặt khóa và con trỏ xen kẽ, dùng mảng riêng, hoặc dùng slot directory để hỗ trợ bản ghi biến độ dài.

## Tổ chức dữ liệu bên trong trang

Một trang là đơn vị I/O, nhưng cách sắp xếp dữ liệu bên trong trang ảnh hưởng đến tốc độ tìm kiếm, cập nhật và quét.

### Bản ghi có kích thước cố định

Nếu mỗi khóa và con trỏ có kích thước cố định, có thể lưu chúng trong các mảng liên tiếp. Vị trí của phần tử thứ `i` tính trực tiếp từ địa chỉ đầu và kích thước phần tử. Cách này giảm metadata và thuận tiện cho truy cập tuần tự hoặc tìm kiếm nhị phân.

Ví dụ, trang có vùng header `64` byte, mỗi mục chiếm `16` byte thì trang chứa được tối đa `floor((4096 - 64)/16) = 252` mục. Khi đọc trang, CPU có thể kiểm tra các khóa trong bộ nhớ mà không cần thêm I/O.

### Bản ghi có kích thước biến đổi

Tên, chuỗi, khóa ghép hoặc payload có thể dài ngắn khác nhau. Nếu nối các bản ghi trực tiếp mà không có chỉ mục vị trí, việc chèn/xóa có thể khiến phải dịch chuyển nhiều byte. Một cách phổ biến là dùng **slotted page**:

- Header lưu số slot và vị trí vùng dữ liệu còn trống.
- Slot directory lưu offset và độ dài của từng bản ghi.
- Các bản ghi được xếp trong vùng dữ liệu của trang.
- Slot trỏ tới bản ghi tương ứng, nên vị trí logic của bản ghi có thể giữ ổn định dù dữ liệu được dồn lại.

Minh họa:

~~~
Đầu trang
+----------------------------------------+
| Header | Slot 0 | Slot 1 | Slot 2 | ... |
+----------------------------------------+
|                                        |
|         Vùng trống có thể mở rộng      |
|                                        |
+----------------------------------------+
| Record 2 | Record 1 | Record 0          |
+----------------------------------------+
Cuối trang
~~~

Khi xóa bản ghi, hệ thống có thể đánh dấu slot là trống và tái sử dụng sau. Khi phân mảnh làm vùng trống bị chia nhỏ, trang có thể cần compact: di chuyển bản ghi để gom vùng trống liên tục rồi cập nhật offset trong slot directory. Việc compact tiêu tốn CPU và ghi lại trang, vì vậy thường được thực hiện khi cần cấp phát chỗ mới hoặc theo chính sách bảo trì.

### Giữ thứ tự khóa và dành vùng trống

Trong nút cây tìm kiếm, các khóa phải duy trì thứ tự. Với trang có khóa cố định, chèn khóa có thể cần dịch chuyển một đoạn các mục trong trang. Với khóa biến độ dài, slot directory giúp tách vị trí logic khỏi vị trí byte vật lý.

Trang thường không được lấp đầy tuyệt đối ngay sau khi xây dựng. Giữ lại một tỷ lệ vùng trống giúp các lần chèn sau ít phải tách trang hơn. Mức lấp đầy phù hợp phụ thuộc vào workload: dữ liệu chủ yếu đọc có thể xây dựng trang khá đầy; dữ liệu thường xuyên chèn ở giữa cần nhiều chỗ trống hơn.

## Cây B và cây B+: giảm I/O khi tìm kiếm

Cây B là cây tìm kiếm nhiều nhánh, trong đó các khóa trong mỗi nút được sắp xếp và các cây con tương ứng với các khoảng khóa. Cây duy trì cân bằng để mọi đường đi từ gốc đến lá có độ dài tương đương.

Cây B+ có cấu trúc thường gặp trong hệ quản trị cơ sở dữ liệu và chỉ mục trên đĩa:

- Nút nội bộ chủ yếu chứa khóa phân cách và con trỏ tới nút con.
- Nút lá chứa khóa cùng bản ghi hoặc tham chiếu tới bản ghi.
- Các nút lá thường được liên kết theo thứ tự khóa để hỗ trợ quét phạm vi.

Việc giữ phần lớn dữ liệu tra cứu ở lá giúp nút nội bộ chứa được nhiều nhánh hơn. Liên kết lá tạo đường đi tuần tự sau khi đã tìm được khóa đầu của một truy vấn phạm vi.

### Tìm một khóa

Quy trình tìm khóa trong cây B+:

1. Đọc trang gốc nếu chưa có trong bộ nhớ.
2. Tìm khoảng khóa phù hợp trong nút nội bộ.
3. Đọc trang con được chọn và lặp lại đến nút lá.
4. Tìm khóa trong trang lá và trả về bản ghi hoặc tham chiếu.

Nếu mỗi nút có hệ số phân nhánh trung bình `f`, số mức cây có quy mô `O(log_f N)`. Do đó, số I/O cho tìm kiếm một khóa có quy mô `O(log_f N)` khi các trang trên đường đi chưa được cache. Nếu gốc và một số mức trên thường xuyên nằm trong RAM, số I/O thực tế có thể thấp hơn.

### Truy vấn một khoảng khóa

Giả sử cần lấy tất cả khóa trong đoạn `[a, z]`:

1. Tìm bằng cây B+ trang lá chứa khóa đầu tiên không nhỏ hơn `a`.
2. Đọc các mục phù hợp trong trang lá đó.
3. Khi hết trang, theo con trỏ lá kế tiếp để đọc trang tiếp theo.
4. Dừng khi gặp khóa lớn hơn `z` hoặc hết dữ liệu.

Nếu kết quả gồm `k` bản ghi và các bản ghi được lưu theo thứ tự trong các trang lá, chi phí I/O có quy mô:

`O(log_f N + k/B)`

Thành phần đầu là chi phí định vị trang bắt đầu; thành phần sau là số trang cần đọc để đi qua kết quả. Nếu quét toàn bộ chỉ mục lá, chi phí là `O(N/B)`.

Công thức `O(log_f N + k/B)` giả định dữ liệu kết quả nằm trong các trang được quét tuần tự hoặc có thể lấy trực tiếp từ lá. Nếu lá chỉ chứa record ID trỏ đến các bản ghi nằm rải rác trên nhiều trang dữ liệu, việc tải từng bản ghi có thể phát sinh thêm nhiều I/O ngẫu nhiên. Khi đó, tổ chức dữ liệu theo cụm khóa hoặc dùng chỉ mục bao phủ (covering index) có thể giúp giảm chi phí.

## Vì sao quét liên tiếp nhanh?

Quét liên tiếp (sequential scan) là đọc các trang theo thứ tự vật lý hoặc theo chuỗi trang mà hệ thống lưu trữ có thể truy cập hiệu quả. Khi một trang được đọc, các trang kế tiếp có khả năng được đọc trước (read-ahead/prefetch), giúp giảm thời gian chờ giữa các lần xử lý.

Giả sử cần đọc `N` bản ghi, mỗi trang chứa `B` bản ghi:

- Quét tuần tự cần khoảng `ceil(N/B)` lần đọc trang.
- Đọc từng bản ghi qua các vị trí rời rạc có thể cần tới `N` lần đọc trang trong trường hợp xấu nhất.
- Nếu mỗi trang có thể phục vụ nhiều truy vấn hoặc nhiều bản ghi liên tiếp, chi phí trung bình trên mỗi bản ghi giảm mạnh.

Ví dụ, cần đọc `1.000.000` bản ghi và mỗi trang chứa `100` bản ghi. Quét tuần tự cần khoảng `10.000` lần đọc trang. Nếu mỗi bản ghi buộc phải đọc một trang khác nhau, số lần đọc có thể lên tới `1.000.000`. Hai cách đều trả về cùng số bản ghi nhưng lượng I/O khác nhau rất lớn.

Đây là lý do các cấu trúc ngoài bộ nhớ thường cố gắng gom các phần tử có liên quan vào cùng trang, đồng thời tạo đường đi tuần tự giữa các trang.

### Tận dụng quét tuần tự trong cây B+

Con trỏ liên kết giữa các lá cho phép bộ xử lý đi từ trang lá hiện tại sang trang lá kế tiếp mà không quay lại gốc ở mỗi bản ghi. Để quét nhanh hơn:

- Đọc trước một nhóm trang lá kế tiếp khi phát hiện truy vấn sẽ tiếp tục theo cùng thứ tự.
- Xử lý nhiều mục trong một trang trước khi chuyển sang trang khác.
- Tránh truy cập ngẫu nhiên tới payload nếu có thể lấy các cột cần thiết ngay từ lá.
- Khi cần tải bản ghi gốc, gom các record ID theo trang để đọc theo lô và giảm số lần chuyển trang.
- Dùng buffer để giữ các trang đang được quét, tránh đọc lại khi bộ xử lý cần truy cập chúng trong thời gian ngắn.

Prefetch cần dự đoán đúng hướng truy cập. Với truy vấn có thể dừng sớm hoặc nhảy giữa nhiều vùng, đọc trước quá xa sẽ tiêu tốn băng thông và bộ nhớ cho dữ liệu không được sử dụng.

## Xây dựng chỉ mục để quét hiệu quả

Khi tạo cây B+ từ một tập dữ liệu lớn đã có sẵn, có thể xây dựng theo kiểu bulk loading:

1. Sắp xếp các khóa theo thứ tự.
2. Gom các mục liên tiếp vào các trang lá theo mức lấp đầy đã chọn.
3. Liên kết các trang lá theo thứ tự khóa.
4. Tạo các nút nội bộ từ khóa phân cách và con trỏ tới các trang ở tầng dưới.
5. Lặp lại cho đến khi tạo được nút gốc.

Bulk loading tránh việc chèn từng khóa một rồi liên tục tách và cân bằng nút. Nó cũng giúp các trang lá được tạo theo thứ tự, thuận lợi cho quét phạm vi và giảm phân mảnh ban đầu.

Nếu dữ liệu tiếp tục được cập nhật, cây phải xử lý chèn, xóa và tách trang. Khi một trang đầy, hệ thống có thể chia trang thành hai trang và cập nhật khóa phân cách ở cha. Tách trang có thể làm thay đổi các liên kết lá; thao tác này phải duy trì thứ tự và tính nhất quán của cây.

Một chính sách fill factor thấp hơn `100%` dành lại chỗ cho cập nhật. Nếu chọn quá thấp, cây cần nhiều trang hơn và có thể tăng chiều cao; nếu chọn quá cao, cập nhật dễ gây split. Hãy chọn theo tỷ lệ đọc, chèn và cập nhật thực tế.

## So sánh tìm kiếm ngẫu nhiên và quét liên tiếp

| Tác vụ | Cách tổ chức | Chi phí I/O điển hình | Khi phù hợp |
|---|---|---:|---|
| Tìm một khóa | Cây B/B+ có nút theo trang | `O(log_f N)` | Truy vấn điểm, cần định vị nhanh |
| Lấy một khoảng khóa | Tìm lá đầu rồi quét các lá liên tiếp | `O(log_f N + k/B)` nếu dữ liệu được lưu theo cụm | Truy vấn phạm vi |
| Đọc toàn bộ dữ liệu | Quét trang tuần tự | `O(N/B)` | Báo cáo, tổng hợp, xử lý batch |
| Tra cứu nhiều khóa rời rạc | Nhiều lần định vị trang | Có thể gần `O(q)` với `q` trang khác nhau | Các truy vấn điểm không có tính cục bộ |
| Tra cứu theo lô đã sắp xếp | Sắp xếp khóa truy vấn rồi quét dữ liệu phù hợp | Có thể giảm số lần quay lại trang | Nhiều truy vấn độc lập trên cùng dữ liệu |

Các độ phức tạp là mô hình điển hình, không phải cam kết về thời gian thực tế. Cache, kích thước trang, độ dài khóa, tỷ lệ lấp đầy, phân mảnh, tốc độ thiết bị và mức độ phân tán của dữ liệu đều có thể ảnh hưởng kết quả.

## Các lỗi thiết kế thường gặp

**Nút nhỏ hơn nhiều so với trang.** Một trang có thể chứa nhiều nút nhưng mỗi nút lại được đọc riêng. Điều này làm lãng phí phần dữ liệu đã được nạp và tăng số lần I/O.

**Nút quá lớn.** Nút lớn giảm số mức cây nhưng làm tăng lượng byte phải xử lý cho mỗi lần đọc, tăng áp lực cache và có thể làm thao tác tìm khóa trong nút tốn CPU. Kích thước nút nên gắn với kích thước trang và đặc tính thiết bị.

**Chỉ mục lá trỏ đến dữ liệu rải rác.** Quét lá có vẻ tuần tự nhưng mỗi record ID lại dẫn đến một trang dữ liệu ngẫu nhiên. Hãy cân nhắc clustering, covering index hoặc đọc theo lô.

**Không duy trì liên kết lá.** Khi truy vấn phạm vi phải quay lại gốc để tìm trang tiếp theo, chi phí định vị bị lặp lại. Liên kết lá giúp tiếp tục quét theo thứ tự.

**Lấp đầy trang quá mức.** Không có vùng trống khiến các lần chèn thường xuyên gây split và ghi nhiều trang. Hãy dành không gian phù hợp với workload.

**Prefetch không phù hợp.** Đọc trước quá nhiều trang cho truy vấn dừng sớm gây lãng phí I/O. Độ sâu read-ahead nên phản ánh độ dài quét dự kiến và khả năng dừng.

## Chọn cách tổ chức theo workload

Trước khi thiết kế, hãy xác định thao tác nào chiếm phần lớn thời gian:

- Nếu phần lớn truy vấn tìm một khóa, ưu tiên chỉ mục nhiều nhánh với nút vừa trang để giảm số mức phải đọc.
- Nếu thường lấy một khoảng khóa, dùng cấu trúc giữ thứ tự và hỗ trợ đi tiếp giữa các trang lá.
- Nếu thường đọc toàn bộ dữ liệu, quét tuần tự có thể tốt hơn việc đi qua chỉ mục cho từng bản ghi.
- Nếu truy vấn nhiều khóa rời rạc, gom chúng thành lô, sắp xếp theo khóa hoặc theo trang để tái sử dụng mỗi trang đã nạp.
- Nếu dữ liệu thường xuyên cập nhật, cân bằng giữa fill factor, chi phí split, kích thước khóa và số lần ghi trang.

Khi đo hiệu năng, hãy ghi nhận số trang đọc/ghi, tỷ lệ cache hit, kích thước trang, số lần split và thời gian quét. Chỉ đo thời gian CPU có thể che khuất nguyên nhân thật sự của nút thắt I/O.

## Kết luận

Thiết kế nút theo trang giúp mỗi lần I/O mang về đủ khóa và con trỏ để xử lý một mức của cấu trúc tìm kiếm. Nhiều nhánh làm cây thấp hơn, giảm số trang phải đọc khi tìm kiếm. Liên kết các trang theo thứ tự và tổ chức dữ liệu gần nhau giúp truy vấn phạm vi chuyển từ nhiều lần đọc ngẫu nhiên sang quét liên tiếp.

Khi chọn cấu trúc dữ liệu ngoài bộ nhớ, hãy đồng thời xem xét số phép tính trong RAM, số trang I/O, mức độ liên tục của truy cập và chi phí cập nhật. Một thiết kế tốt tận dụng mỗi trang đã đọc để xử lý càng nhiều công việc hữu ích càng tốt.
