# Chính sách thay thế trang, working set và hiện tượng thrashing

Bộ nhớ ảo cho phép mỗi tiến trình làm việc với không gian địa chỉ lớn và độc lập, trong khi hệ điều hành chỉ giữ một phần các trang của tiến trình trong RAM tại mỗi thời điểm. Khi tiến trình truy cập một trang chưa có trong RAM, CPU phát sinh page fault để hệ điều hành xử lý. Nếu RAM còn khung trang trống, hệ điều hành có thể nạp trang cần thiết vào khung đó. Khi không còn khung trống, hệ điều hành phải chọn một trang đang ở RAM để thu hồi. Quyết định chọn trang nào được gọi là **thay thế trang (page replacement)**.

Chính sách thay thế trang ảnh hưởng trực tiếp đến số page fault, lượng I/O trao đổi với thiết bị lưu trữ và thời gian tiến trình phải chờ. Nếu hệ điều hành phân phối quá ít khung trang cho các tiến trình đang hoạt động, những trang vừa bị thu hồi có thể nhanh chóng được truy cập lại. Hệ thống khi đó liên tục nạp và đẩy trang ra, dành phần lớn thời gian cho paging thay vì thực hiện công việc hữu ích. Hiện tượng này được gọi là **thrashing**.

Để hiểu và kiểm soát vấn đề, cần kết nối ba ý tưởng: thuật toán chọn trang bị thay thế, working set mô tả tập trang đang được sử dụng tích cực, và cơ chế điều chỉnh số khung trang để tránh thrashing.

## 1. Khi nào cần thay thế trang?

Trong hệ thống phân trang theo nhu cầu (demand paging), trang chỉ được nạp vào RAM khi có yêu cầu truy cập hoặc khi hệ điều hành chủ động chuẩn bị trước. Khi một tham chiếu đến trang chưa có trong RAM, CPU phát sinh page fault. Trình xử lý page fault xác định nguyên nhân, kiểm tra tính hợp lệ của địa chỉ, tìm nội dung trang trên thiết bị lưu trữ hoặc tạo trang mới, rồi cập nhật ánh xạ bộ nhớ để tiếp tục lệnh gây lỗi.

Nếu không có khung trang trống, hệ điều hành phải chọn một khung đang được sử dụng làm nạn nhân (victim frame). Quá trình tổng quát như sau:

1. Xác định trang cần truy cập và kiểm tra tính hợp lệ của tham chiếu.
2. Chọn một khung trang có thể thu hồi theo chính sách thay thế.
3. Nếu trang nạn nhân đã bị sửa đổi, ghi nội dung cần giữ lại về nơi lưu trữ thích hợp.
4. Cập nhật bảng trang và các cấu trúc liên quan để loại bỏ ánh xạ cũ.
5. Nạp hoặc tạo trang được yêu cầu vào khung vừa giải phóng.
6. Cập nhật ánh xạ, quyền truy cập và trạng thái cần thiết, sau đó tiếp tục thực thi lệnh.

Một trang sạch (clean page) chưa bị sửa đổi kể từ khi được nạp có thể được loại khỏi RAM mà không cần ghi lại nội dung. Trang bẩn (dirty page) có thay đổi cần được lưu trước khi khung được tái sử dụng. Vì vậy, chi phí thay thế còn phụ thuộc vào trạng thái trang và nguồn của trang, chứ không chỉ phụ thuộc vào thuật toán chọn nạn nhân.

Không phải mọi page fault đều cần đọc từ swap. Một lỗi có thể được xử lý bằng cách ánh xạ lại trang đã có trong page cache, tạo trang zero-fill, xử lý copy-on-write hoặc nạp dữ liệu từ tệp. Những page fault phải chờ I/O lưu trữ thường có chi phí cao hơn. Thrashing xảy ra khi hệ thống liên tục gặp các lỗi trang tốn kém và trao đổi trang đến mức tiến trình không còn tiến triển hiệu quả.

## 2. Các chính sách thay thế trang phổ biến

Một thuật toán thay thế trang thường được đánh giá bằng số page fault phát sinh trên một chuỗi tham chiếu và chi phí để theo dõi thông tin sử dụng trang. Thuật toán không thể được đánh giá tách rời workload: một chính sách phù hợp với chuỗi truy cập có tính cục bộ cao có thể hoạt động kém với chuỗi truy cập tuần tự qua một tập dữ liệu lớn.

### 2.1. FIFO — First In, First Out

FIFO chọn trang được nạp vào RAM sớm nhất làm nạn nhân. Hệ điều hành có thể triển khai bằng một hàng đợi: trang mới được đưa vào cuối hàng, trang ở đầu hàng được chọn khi cần thay thế.

Ví dụ, nếu các trang được nạp theo thứ tự A, B, C và hệ thống cần một khung mới, FIFO chọn A dù tiến trình vừa truy cập A hay chưa. Thuật toán đơn giản, ít thông tin phải theo dõi, nhưng thời điểm nạp trang không phản ánh mức độ hữu ích hiện tại. Một trang được nạp từ lâu nhưng vẫn được truy cập thường xuyên có thể bị loại.

FIFO còn có thể gặp **dị thường Belady (Belady's anomaly)**: trong một số chuỗi tham chiếu, tăng số khung trang lại làm số page fault tăng. Điều này cho thấy nhiều khung hơn không bảo đảm FIFO luôn hoạt động tốt hơn.

### 2.2. OPT — Optimal Page Replacement

OPT thay thế trang có lần truy cập tiếp theo xa nhất trong tương lai. Nếu một trang sẽ không được truy cập lại, trang đó có thể được chọn ngay.

OPT tạo ra số page fault thấp nhất có thể đối với một chuỗi tham chiếu đã biết và số khung trang cố định. Tuy nhiên, hệ điều hành không thể biết chính xác mọi tham chiếu tương lai của tiến trình, nên OPT chủ yếu được dùng làm chuẩn lý thuyết để so sánh các thuật toán khác. Trong mô phỏng, ta có thể nhìn trước chuỗi tham chiếu để xác định kết quả OPT.

### 2.3. LRU — Least Recently Used

LRU thay thế trang đã lâu nhất chưa được truy cập. Ý tưởng dựa trên tính cục bộ theo thời gian (temporal locality): một trang vừa được sử dụng có xu hướng tiếp tục được sử dụng trong tương lai gần.

Để triển khai LRU chính xác, hệ thống cần theo dõi thời điểm truy cập hoặc duy trì thứ tự gần đây của các trang. Việc cập nhật thông tin ở mỗi lần truy cập có thể tốn chi phí, đặc biệt khi nhiều lõi cùng truy cập bộ nhớ. Vì thế, hệ điều hành và phần cứng thường dùng các cơ chế xấp xỉ LRU thay vì theo dõi chính xác mọi tham chiếu.

LRU có tính chất tập hợp ngăn xếp (stack property), nên không gặp dị thường Belady. Khi tăng số khung, tập trang LRU giữ lại với số khung lớn hơn bao hàm tập trang của cấu hình ít khung hơn tại cùng điểm tham chiếu.

### 2.4. Clock và Second Chance

Clock là cách xấp xỉ LRU phổ biến. Các khung trang được xem như một vòng tròn và có một kim chỉ vào khung ứng viên. Mỗi trang có bit tham chiếu (reference bit, thường ký hiệu R):

- Khi trang được truy cập, phần cứng hoặc hệ điều hành đặt R = 1.
- Khi cần thay thế, kim kiểm tra trang hiện tại.
- Nếu R = 0, trang là ứng viên bị thay thế.
- Nếu R = 1, thuật toán đặt R = 0, bỏ qua trang đó và chuyển kim sang khung kế tiếp để cho trang thêm một cơ hội.

Kim tiếp tục quét cho đến khi tìm được trang có R = 0. Cách làm này không cần sắp xếp chính xác toàn bộ trang theo thời điểm truy cập, nhưng vẫn ưu tiên giữ những trang vừa được dùng.

Một biến thể có thể xét thêm bit bẩn (dirty bit, M). Thuật toán có thể ưu tiên trang không được tham chiếu gần đây và sạch, vì loại trang đó thường ít tốn chi phí thu hồi hơn trang bẩn. Tuy nhiên, chính sách thực tế còn phải cân nhắc khả năng truy cập lại và chi phí ghi dữ liệu.

### 2.5. So sánh nhanh

| Chính sách | Cách chọn nạn nhân | Ưu điểm | Hạn chế |
|---|---|---|---|
| FIFO | Trang được nạp sớm nhất | Đơn giản, ít thông tin theo dõi | Có thể loại trang vẫn đang được dùng; có dị thường Belady |
| OPT | Trang có lần dùng tiếp theo xa nhất | Chuẩn lý thuyết có số lỗi trang tối thiểu | Không biết được tương lai trong hệ thống thực |
| LRU | Trang lâu nhất chưa được truy cập | Khai thác tính cục bộ theo thời gian; không có dị thường Belady | Theo dõi chính xác có thể tốn chi phí |
| Clock / Second Chance | Quét vòng, ưu tiên trang có bit R bằng 0 | Hiệu quả thực tế, dễ xấp xỉ LRU | Không phản ánh chính xác thứ tự truy cập; kết quả phụ thuộc cách quét |

Không có một chính sách luôn tốt nhất cho mọi workload. Hệ thống cần xem xét số page fault, chi phí đọc/ghi trang, bộ nhớ dành cho cấu trúc theo dõi, tính công bằng giữa tiến trình và mức độ ổn định khi tải thay đổi.

## 3. Cấp phát khung trang và phạm vi thay thế

Thuật toán thay thế quyết định trang nào bị thu hồi khi cần một khung. Một câu hỏi khác là mỗi tiến trình được giữ bao nhiêu khung trang và có thể lấy khung từ đâu. Đây là bài toán **cấp phát khung trang (frame allocation)**.

Có hai cách tổ chức thay thế thường gặp:

- **Thay thế cục bộ (local replacement):** tiến trình chỉ chọn nạn nhân trong các khung được cấp cho chính nó. Cách này giới hạn ảnh hưởng trực tiếp giữa các tiến trình, nhưng một tiến trình có thể thiếu khung dù tiến trình khác đang giữ nhiều khung ít được dùng.
- **Thay thế toàn cục (global replacement):** tiến trình có thể chọn nạn nhân từ tập khung rộng hơn, kể cả khung hiện được cấp cho tiến trình khác. Cách này linh hoạt khi tải thay đổi, nhưng một tiến trình có thể làm giảm số khung của tiến trình khác và khiến hành vi khó dự đoán hơn.

Hệ điều hành có thể cấp khung theo nhiều nguyên tắc:

- **Cấp phát đồng đều:** chia số khung gần bằng nhau giữa các tiến trình.
- **Cấp phát theo tỷ lệ:** tiến trình có không gian địa chỉ hoặc nhu cầu lớn hơn có thể được cấp nhiều khung hơn.
- **Cấp phát theo ưu tiên:** tiến trình quan trọng hoặc có yêu cầu thời gian đáp ứng chặt hơn có thể được ưu tiên.
- **Cấp phát thích nghi:** điều chỉnh số khung dựa trên tần suất page fault hoặc working set quan sát được.

Số khung tối thiểu cũng bị giới hạn bởi kiến trúc tập lệnh và nhu cầu thực thi của tiến trình. Nếu cấp quá ít khung, tiến trình có thể không giữ được tập trang cần thiết và liên tục lỗi trang. Nếu cấp quá nhiều, các tiến trình khác bị thu hẹp phần RAM, hoặc bộ nhớ bị giữ cho các trang ít được sử dụng.

## 4. Working set và tính cục bộ của chương trình

Chương trình thường không truy cập đều mọi trang trong toàn bộ không gian địa chỉ. Trong một khoảng thời gian, nó tập trung vào một nhóm trang liên quan đến đoạn mã và dữ liệu đang xử lý. Khi chuyển sang giai đoạn khác, nhóm trang hoạt động có thể thay đổi. Đây là biểu hiện của **tính cục bộ (locality)**.

Hai dạng tính cục bộ thường được nhắc đến:

- **Cục bộ theo thời gian:** một địa chỉ hoặc trang vừa được truy cập có khả năng được truy cập lại trong thời gian gần.
- **Cục bộ theo không gian:** các địa chỉ gần nhau có khả năng được truy cập trong cùng giai đoạn, ví dụ khi duyệt các phần tử liên tiếp của mảng.

Mô hình working set mô tả tập các trang mà tiến trình đã tham chiếu trong một cửa sổ gần đây. Ký hiệu:

\[
W(t,\Delta)=\{p \mid p \text{ được tham chiếu trong } (t-\Delta,t]\}
\]

Trong đó:

- \(t\) là vị trí hiện tại trong chuỗi tham chiếu bộ nhớ.
- \(\Delta\) là độ rộng cửa sổ gồm các tham chiếu gần đây.
- \(W(t,\Delta)\) là tập trang được dùng trong cửa sổ đó.
- \(|W(t,\Delta)|\) là kích thước working set tại thời điểm \(t\).

Working set thay đổi theo giai đoạn thực thi. Khi chương trình chuyển từ xử lý một cấu trúc dữ liệu sang cấu trúc khác, một số trang rời khỏi working set và những trang mới xuất hiện. Nếu hệ điều hành giữ đủ khung cho working set hiện tại, khả năng các trang cần dùng đã nằm trong RAM sẽ cao hơn.

Cần phân biệt working set với toàn bộ không gian địa chỉ của tiến trình. Một ứng dụng có thể có hàng gigabyte không gian địa chỉ nhưng tại một thời điểm chỉ thường xuyên truy cập một tập trang nhỏ hơn nhiều. Working set cũng khác tập trang đang resident trong RAM: working set là tập được xác định từ hành vi tham chiếu trong cửa sổ đã chọn, còn resident set là các trang hiện đang có mặt trong bộ nhớ vật lý.

### 4.1. Chọn độ rộng cửa sổ

Nếu \(\Delta\) quá nhỏ, working set có thể bỏ sót các trang được dùng theo chu kỳ dài hơn. Nếu \(\Delta\) quá lớn, tập trang có thể chứa cả những trang thuộc giai đoạn đã kết thúc và không còn cần thiết. Do đó, việc chọn \(\Delta\) là một thỏa hiệp giữa phản ứng nhanh với thay đổi giai đoạn và độ ổn định của ước lượng.

Trong hệ thống thực, việc theo dõi chính xác mọi tham chiếu có thể tốn kém. Hệ điều hành có thể dùng bit tham chiếu, bộ đếm thời gian, lấy mẫu hoặc các cấu trúc xấp xỉ để ước lượng mức độ hoạt động của trang. Working set vì vậy là một mô hình quản lý và phân tích, không nhất thiết là một danh sách được tính lại chính xác sau từng lệnh tải hoặc lưu.

### 4.2. Working set của nhiều tiến trình

Giả sử hệ thống có \(n\) tiến trình đang hoạt động. Gọi \(W_i\) là working set của tiến trình thứ \(i\). Tổng nhu cầu khung trang ước lượng là:

\[
D=\sum_{i=1}^{n}|W_i|
\]

Nếu tổng nhu cầu \(D\) nhỏ hơn hoặc bằng số khung trang có thể dành cho các tiến trình, hệ thống có khả năng giữ được các working set trong RAM. Nếu \(D\) vượt quá số khung khả dụng \(m\), hệ thống không thể đồng thời giữ toàn bộ working set của tất cả tiến trình. Một số trang hoạt động sẽ bị thu hồi và có thể nhanh chóng phải nạp lại.

Ví dụ, máy có 100 khung trang khả dụng. Ba tiến trình đang có working set lần lượt là 30, 25 và 20 trang, tổng nhu cầu là 75. Hệ thống còn dư địa cho bộ nhớ hệ thống và biến động. Nếu thêm một tiến trình có working set 40 trang, tổng nhu cầu thành 115. Hệ điều hành phải giảm số tiến trình hoạt động, chấp nhận một số working set không được giữ đầy đủ hoặc thay đổi cách phân bổ tài nguyên. Nếu vẫn cố chạy tất cả với số khung hiện có, nguy cơ thrashing tăng lên.

## 5. Thrashing — khi hệ thống dành quá nhiều thời gian cho paging

**Thrashing** là trạng thái hệ thống dành phần lớn thời gian xử lý page fault và trao đổi trang, trong khi tiến trình hoàn thành rất ít công việc hữu ích. Nguyên nhân phổ biến là tổng working set của các tiến trình đang chạy lớn hơn số khung trang khả dụng.

Một vòng phản hồi bất lợi có thể diễn ra như sau:

1. Có quá nhiều tiến trình cùng được giữ ở trạng thái hoạt động.
2. Mỗi tiến trình chỉ được cấp một số khung nhỏ hơn nhu cầu của working set.
3. Các trang bị thu hồi lại được truy cập sau đó, gây page fault liên tiếp.
4. Luồng gây page fault bị chặn chờ I/O nạp trang; thiết bị lưu trữ bận với các yêu cầu paging.
5. Mức sử dụng CPU giảm vì các tiến trình thường xuyên bị chặn chờ I/O.
6. Nếu hệ điều hành chỉ nhìn mức sử dụng CPU thấp và tăng mức đa chương trình, nhiều tiến trình hơn lại tranh giành RAM, khiến thrashing nặng thêm.

~~~mermaid
flowchart TD
    A["Nhiều tiến trình cùng hoạt động"] --> B["Mỗi tiến trình thiếu khung trang"]
    B --> C["Working set không được giữ trong RAM"]
    C --> D["Page fault và paging I/O tăng"]
    D --> E["Tiến trình chờ I/O, CPU ít việc hữu ích"]
    E --> F["Có thể tăng thêm mức đa chương trình"]
    F --> A
~~~

Sơ đồ thể hiện vòng lặp có thể làm tình trạng xấu đi. Việc tăng mức đa chương trình không phải lúc nào cũng là phản ứng đúng khi CPU đang nhàn rỗi: nếu nguyên nhân là thiếu RAM, thêm tiến trình sẽ làm áp lực bộ nhớ tăng.

### 5.1. Ví dụ về working set quá lớn so với số khung

Giả sử một tiến trình lặp qua tám trang theo thứ tự:

~~~text
P1, P2, P3, P4, P5, P6, P7, P8,
P1, P2, P3, P4, P5, P6, P7, P8, ...
~~~

Nếu tiến trình chỉ được cấp ba khung trang và sử dụng LRU, khi truy cập P4, trang P1 đã bị loại. Khi truy cập P5, P2 bị loại; quá trình tiếp tục tương tự. Khi chuỗi quay lại P1, trang này đã rời RAM. Với chuỗi tuần hoàn tám trang và ba khung, gần như mỗi lần tham chiếu đều có thể gây page fault.

Trong ví dụ này, working set của cửa sổ bao phủ đủ tám trang có kích thước tám, nhưng tiến trình chỉ có ba khung. Vấn đề không nằm ở việc chọn nạn nhân giữa ba trang: không có thuật toán thay thế nào có thể giữ đồng thời cả tám trang trong ba khung. Hệ điều hành cần cấp thêm khung, giảm cạnh tranh bằng cách tạm dừng tiến trình khác hoặc thay đổi cách tổ chức truy cập dữ liệu.

Ví dụ cũng cho thấy tăng số khung có thể cải thiện đáng kể hiệu quả khi nó giúp giữ được tập trang đang hoạt động. Tuy nhiên, nếu tổng nhu cầu của mọi tiến trình vẫn vượt RAM, chỉ chuyển khung từ tiến trình này sang tiến trình khác có thể khiến vấn đề dịch chuyển thay vì biến mất.

### 5.2. Dấu hiệu nhận biết

Không nên kết luận có thrashing chỉ từ một lần page fault hoặc một mức sử dụng CPU thấp. Cần xem nhiều chỉ số cùng lúc và theo dõi chúng qua thời gian:

- Tần suất page fault tăng cao, đặc biệt là các lỗi phải chờ đọc trang từ thiết bị lưu trữ.
- Lưu lượng đọc/ghi paging hoặc swap tăng kéo dài.
- Độ trễ I/O lưu trữ và hàng đợi thiết bị tăng.
- CPU utilization giảm hoặc dao động mạnh dù hệ thống có nhiều công việc đang chờ.
- Throughput giảm: số công việc hoàn thành trong một đơn vị thời gian thấp đi.
- Tiến trình thường xuyên bị chặn chờ bộ nhớ thay vì tiến triển trong tính toán.

Các hệ điều hành có thể phân loại page fault và thống kê bộ nhớ theo cách khác nhau. Vì thế, khi chẩn đoán cần đọc đúng định nghĩa chỉ số của nền tảng, phân biệt lỗi trang được xử lý trong RAM với lỗi cần I/O lưu trữ và quan sát xu hướng thay vì dựa vào một con số đơn lẻ.

## 6. Điều khiển thrashing bằng working set và Page Fault Frequency

Hệ điều hành cần cân bằng số tiến trình hoạt động với số khung trang thực tế. Hai cách tiếp cận thường dùng trong lý thuyết quản lý bộ nhớ là mô hình working set và điều khiển theo tần suất page fault (Page Fault Frequency, PFF).

### 6.1. Chính sách working set

Theo chính sách working set, hệ điều hành cố gắng cấp cho mỗi tiến trình đủ khung để giữ các trang thuộc working set gần đây. Nếu tổng nhu cầu:

\[
D=\sum_i |W_i|
\]

vượt số khung khả dụng \(m\), hệ điều hành có thể tạm dừng hoặc hoán đổi ra ngoài một tiến trình để giải phóng khung cho những tiến trình còn lại. Khi tải giảm, tiến trình có thể được đưa trở lại.

Cách tiếp cận này hướng tới giữ working set của các tiến trình đang chạy trong RAM, nhờ đó giảm khả năng một trang vừa bị thu hồi lại phải nạp ngay. Thách thức là ước lượng working set chính xác và cập nhật đủ nhanh khi chương trình đổi giai đoạn.

### 6.2. Điều khiển theo tần suất page fault (PFF)

PFF dùng tần suất hoặc khoảng thời gian giữa các page fault để điều chỉnh số khung của tiến trình. Hệ điều hành đặt một ngưỡng trên và ngưỡng dưới:

- Nếu tần suất page fault vượt ngưỡng trên, tiến trình có thể đang thiếu khung; hệ điều hành thử cấp thêm khung.
- Nếu tần suất thấp hơn ngưỡng dưới trong một khoảng đủ dài, tiến trình có thể đang giữ nhiều khung hơn nhu cầu; hệ điều hành có thể thu hồi một phần khung.
- Nếu không còn khung để cấp khi tần suất quá cao, hệ điều hành có thể giảm mức đa chương trình bằng cách tạm dừng một tiến trình.

Khoảng cách giữa hai ngưỡng giúp tránh thay đổi số khung liên tục khi tần suất page fault dao động quanh một giá trị. Chính sách cũng cần xét mức độ ưu tiên, giới hạn bộ nhớ và công bằng giữa tiến trình.

### 6.3. So sánh hai cách tiếp cận

| Tiêu chí | Working set | Page Fault Frequency |
|---|---|---|
| Thông tin chính | Tập trang được tham chiếu trong cửa sổ gần đây | Tần suất hoặc khoảng cách giữa các page fault |
| Quyết định | Ước lượng số khung cần giữ cho working set | Tăng hoặc giảm số khung theo ngưỡng lỗi trang |
| Điểm mạnh | Gắn trực tiếp với tính cục bộ và nhu cầu trang đang hoạt động | Có thể điều chỉnh theo tín hiệu lỗi trang quan sát được |
| Khó khăn | Ước lượng cửa sổ và working set có chi phí | Ngưỡng cần được chọn hợp lý; lỗi trang có thể tăng vì nguyên nhân khác |

Hai cách tiếp cận có thể bổ sung cho nhau. Working set giúp ước lượng nhu cầu bộ nhớ theo giai đoạn, còn PFF cung cấp tín hiệu phản hồi về việc phân bổ hiện tại có gây quá nhiều lỗi trang hay không.

## 7. Cách giảm và phòng tránh thrashing

Khi đã xác định hệ thống bị thrashing do thiếu khung trang, cần điều chỉnh áp lực bộ nhớ và mức đa chương trình. Một số biện pháp thường dùng:

1. **Giảm số tiến trình hoạt động đồng thời.** Tạm dừng, trì hoãn hoặc hoán đổi ra ngoài một số tiến trình để các tiến trình còn lại có đủ khung giữ working set.
2. **Tăng bộ nhớ vật lý khi nhu cầu dài hạn vượt khả năng hiện tại.** Đây là giải pháp phần cứng hữu ích khi workload thực sự cần nhiều working set đồng thời.
3. **Điều chỉnh cấp phát khung.** Dùng working set hoặc PFF để phân phối khung theo nhu cầu quan sát được, đồng thời tránh một tiến trình chiếm dụng quá mức.
4. **Chọn phạm vi thay thế phù hợp.** Thay thế cục bộ có thể hạn chế một tiến trình lấy khung của tiến trình khác; thay thế toàn cục có thể tận dụng khung nhàn rỗi linh hoạt hơn. Cần đánh giá tác động theo tải.
5. **Cải thiện tính cục bộ của chương trình.** Chia dữ liệu thành khối vừa bộ nhớ, xử lý tuần tự theo vùng, tái sử dụng dữ liệu gần nhau và tránh truy cập luân phiên quá rộng giữa nhiều vùng nhớ.
6. **Giảm bộ nhớ không cần thiết.** Giải phóng đối tượng không còn dùng, giới hạn cache, tránh tạo bản sao dữ liệu lớn và điều chỉnh số luồng hoặc tác vụ đồng thời khi chúng làm tăng working set.
7. **Theo dõi cả hiệu năng và I/O.** Kiểm tra page fault, swap, độ trễ lưu trữ, throughput và mức sử dụng CPU để xác định nguyên nhân trước khi thay đổi tham số.

Tăng RAM có thể giúp khi working set tổng thể thực sự lớn hơn bộ nhớ khả dụng. Tuy nhiên, nếu nguyên nhân là rò rỉ bộ nhớ, truy cập dữ liệu kém cục bộ, cấu hình giới hạn bộ nhớ sai hoặc workload tạo ra lượng dữ liệu không cần thiết, cần xử lý cả nguyên nhân phần mềm và cách sử dụng tài nguyên.

## 8. Chi phí của page fault và đánh đổi hiệu năng

Một truy cập bộ nhớ bình thường thường nhanh hơn rất nhiều so với một page fault cần I/O lưu trữ. Có thể mô hình hóa thời gian truy cập hiệu dụng gần đúng bằng:

\[
EAT \approx (1-p)\,T_m+p\,(T_f+T_r)
\]

Trong đó:

- \(p\) là xác suất một tham chiếu gây page fault.
- \(T_m\) là thời gian truy cập bộ nhớ khi trang đã resident.
- \(T_f\) là thời gian xử lý page fault, bao gồm phần công việc cần thiết và I/O nếu có.
- \(T_r\) là chi phí tiếp tục hoặc khởi động lại thao tác sau khi xử lý lỗi, nếu chưa được tính trong \(T_f\).

Giả sử truy cập RAM mất khoảng 100 ns, một page fault cần đọc từ lưu trữ mất khoảng 8 ms và xác suất lỗi loại này là \(10^{-5}\). Phần chi phí kỳ vọng do lỗi trang xấp xỉ:

\[
10^{-5}\times 8\,ms=80\,ns
\]

Thời gian hiệu dụng gần đúng tăng từ 100 ns lên khoảng 180 ns. Nếu xác suất lỗi trang tăng thêm một bậc độ lớn, phần chi phí này có thể vượt xa thời gian truy cập RAM. Đây là lý do chỉ một tỷ lệ page fault nhỏ cũng có thể ảnh hưởng đáng kể đến hiệu năng nếu mỗi lỗi cần I/O chậm.

Đây là mô hình đơn giản: thời gian lỗi trang phụ thuộc vào trang có sẵn trong page cache hay phải đọc từ thiết bị lưu trữ, trang có bẩn cần ghi ra hay không, độ sâu hàng đợi I/O và mức độ song song của hệ thống. Dù vậy, mô hình cho thấy mục tiêu của chính sách thay thế không chỉ là giảm số lỗi trang, mà còn phải giảm chi phí tổng thể và tránh làm các tiến trình can thiệp lẫn nhau.

## 9. Quy trình phân tích một tình huống bộ nhớ

Khi điều tra một hệ thống có dấu hiệu paging quá mức, có thể tiến hành theo trình tự:

1. **Xác định workload và giai đoạn hoạt động.** Tiến trình đang xử lý dữ liệu gì? Truy cập tuần tự, lặp lại một tập nhỏ hay nhảy giữa nhiều vùng?
2. **Đo áp lực bộ nhớ.** Kiểm tra RAM khả dụng, resident set, bộ nhớ được cấp cho tiến trình và hoạt động swap/page-in/page-out.
3. **Đo lỗi trang.** Phân biệt lỗi được xử lý nhanh trong RAM với lỗi phải đọc từ thiết bị lưu trữ; xem tần suất theo tiến trình và theo thời gian.
4. **Ước lượng working set.** Xác định các trang đang được truy cập thường xuyên và so sánh tổng nhu cầu với số khung khả dụng.
5. **Kiểm tra chính sách thay thế và cấp phát.** Xem hệ thống dùng thay thế cục bộ hay toàn cục, có cơ chế điều chỉnh số khung hay không và một tiến trình có đang làm ảnh hưởng tiến trình khác không.
6. **Thử biện pháp có kiểm soát.** Giảm số tác vụ đồng thời, điều chỉnh giới hạn bộ nhớ hoặc cải thiện locality; sau đó so sánh page fault, I/O và throughput.
7. **Xác nhận kết quả qua tải đại diện.** Một thay đổi làm giảm page fault trong một thử nghiệm ngắn chưa chắc tốt cho workload thực tế; cần kiểm tra cả độ trễ và số công việc hoàn thành.

Ví dụ, nếu một máy chủ có CPU utilization thấp nhưng thiết bị lưu trữ liên tục xử lý I/O paging, hãy kiểm tra số tiến trình đang hoạt động và working set của chúng trước khi tăng mức đồng thời. Nếu một tiến trình riêng lẻ liên tục lỗi trang trong khi RAM toàn hệ thống còn nhiều, hãy kiểm tra giới hạn bộ nhớ, chính sách thay thế cục bộ và mẫu truy cập của tiến trình đó. Hai trường hợp có thể có cùng biểu hiện page fault cao nhưng cần cách xử lý khác nhau.

## Kết luận

Chính sách thay thế trang quyết định trang nào được thu hồi khi cần khung trống. FIFO, OPT, LRU và Clock thể hiện những cách cân bằng khác nhau giữa số lỗi trang, thông tin cần theo dõi và chi phí triển khai. Hiệu quả của chúng phụ thuộc vào tính cục bộ của workload và cách hệ điều hành cấp phát khung cho từng tiến trình.

Working set mô tả tập trang được sử dụng trong một cửa sổ tham chiếu gần đây. Khi tổng working set vượt số khung khả dụng, các tiến trình có thể liên tục mất trang đang cần và gây ra thrashing. Hệ điều hành có thể kiểm soát tình trạng này bằng cách điều chỉnh số khung theo working set hoặc tần suất page fault, giảm mức đa chương trình và bảo đảm các tiến trình đang chạy có đủ bộ nhớ cho giai đoạn hoạt động hiện tại.

Khi phân tích hiệu năng bộ nhớ ảo, hãy xem xét đồng thời thuật toán thay thế, cách cấp phát khung, working set, page fault và I/O lưu trữ. Chỉ khi kết nối được các yếu tố này, ta mới xác định đúng vì sao hệ thống bị thrashing và chọn được biện pháp cải thiện phù hợp.
