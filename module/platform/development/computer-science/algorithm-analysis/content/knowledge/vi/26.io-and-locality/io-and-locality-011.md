# Giới hạn khi bỏ qua nén, tiền đọc và đặc điểm thiết bị

Một thuật toán có thể thực hiện ít phép toán nhưng vẫn chạy chậm vì phải đọc dữ liệu từ bộ nhớ ngoài, chờ thiết bị hoàn tất yêu cầu hoặc di chuyển nhiều byte giữa các tầng lưu trữ. Khi dữ liệu lớn hơn RAM, chi phí I/O thường quyết định thời gian thực tế. Vì vậy, phân tích chỉ đếm phép cộng, so sánh hay số lần duyệt phần tử có thể bỏ sót nút thắt chính.

Ba yếu tố làm thay đổi đáng kể chi phí I/O là **nén dữ liệu**, **tiền đọc (prefetching)** và **đặc điểm thiết bị**. Nén giảm số byte cần truyền nhưng tiêu tốn CPU để mã hóa hoặc giải mã. Tiền đọc gửi yêu cầu đọc trước khi dữ liệu thực sự cần, giúp che giấu độ trễ nhưng có thể đọc thừa và chiếm bộ nhớ đệm. Thiết bị lưu trữ có băng thông, độ trễ, mức song song, chi phí truy cập ngẫu nhiên và hành vi ghi khác nhau. Một chiến lược tốt phải cân bằng cả ba thay vì mặc định mỗi thao tác I/O có chi phí giống nhau.

Bài học này trình bày mô hình I/O và bộ nhớ ngoài, cách nén tác động đến tổng thời gian, nguyên lý buffering và prefetching, sự khác biệt giữa truy cập tuần tự và ngẫu nhiên trên HDD, SSD, NVMe và lưu trữ qua mạng, rồi xây dựng quy trình đo đạc và lựa chọn thuật toán. Trọng tâm là hiểu giới hạn của mô hình đơn giản và biết khi nào cần một mô hình chi phí phong phú hơn.

## 1. Vì sao đếm phép toán chưa đủ?

Trong phân tích RAM cơ bản, ta thường giả định:

- Truy cập một ô nhớ có chi phí gần như hằng số.
- Phép cộng, so sánh và gán có chi phí hằng số.
- Thời gian chạy được ước lượng bằng số thao tác cơ bản.

Giả định này hữu ích để so sánh cấu trúc thuật toán, nhưng không mô tả đầy đủ hệ thống có dữ liệu lớn. Truy cập một phần tử trong mảng đang nằm trong cache khác đáng kể với đọc một khối từ SSD hoặc lấy một đối tượng qua mạng.

Một thuật toán quét \(N\) bản ghi có thể chỉ dùng \(O(N)\) phép toán. Nhưng nếu mỗi bản ghi gây một lần đọc ngẫu nhiên riêng biệt, nó có thể tạo ra \(N\) yêu cầu I/O. Một thuật toán khác đọc cùng dữ liệu theo khối có thể dùng số yêu cầu gần \(N/B\), trong đó \(B\) là số bản ghi hoặc byte trong một khối I/O.

Vì vậy, cần phân biệt:

- **Work/CPU:** số phép toán và thời gian xử lý dữ liệu.
- **I/O count:** số lần yêu cầu đọc hoặc ghi khối.
- **Bytes transferred:** tổng số byte truyền qua một tầng bộ nhớ hoặc thiết bị.
- **Latency:** thời gian chờ một yêu cầu hoàn tất.
- **Bandwidth/throughput:** lượng dữ liệu có thể truyền trong một đơn vị thời gian.
- **Memory footprint:** lượng bộ nhớ cần cho bộ đệm, trạng thái và dữ liệu đã giải nén.

Không đại lượng nào thay thế hoàn toàn các đại lượng còn lại.

## 2. Phân cấp bộ nhớ và vị trí của dữ liệu

Máy tính hiện đại có nhiều tầng lưu trữ:

1. Thanh ghi và cache của CPU.
2. RAM.
3. SSD hoặc HDD cục bộ.
4. Thiết bị lưu trữ mạng, hệ thống tệp phân tán hoặc object storage.
5. Bản sao lưu và kho lưu trữ có độ trễ cao.

Các tầng này khác nhau về dung lượng, độ trễ, băng thông, chi phí và khả năng song song. Dữ liệu càng xa CPU thì thường càng tốn thời gian để truy cập, dù không phải mọi thiết bị trong cùng một tầng đều có đặc tính giống nhau.

Một chương trình có thể đọc tệp từ SSD, nhưng dữ liệu thực tế được phục vụ từ page cache trong RAM. Một yêu cầu đọc mạng có thể được phục vụ từ cache của máy chủ hoặc phải truy cập thiết bị phía sau. Nếu không biết dữ liệu đang nằm ở tầng nào, thời gian đo có thể bị diễn giải sai.

### 2.1. Locality

Tính cục bộ (locality) là xu hướng một chương trình truy cập các địa chỉ gần nhau hoặc lặp lại những dữ liệu đã truy cập:

- **Temporal locality:** dữ liệu vừa được dùng có khả năng được dùng lại sớm.
- **Spatial locality:** dữ liệu gần địa chỉ vừa truy cập có khả năng được dùng tiếp.

Quét một mảng liên tục có locality không gian tốt. Theo con trỏ qua các nút rải rác trong bộ nhớ có locality kém hơn. Tính cục bộ tốt giúp tận dụng cache, page cache, read-ahead và truyền dữ liệu theo khối.

### 2.2. Cache hit và cache miss

Nếu yêu cầu được đáp ứng ở cache, chương trình tránh được một lần truy cập tầng thấp hơn. Nếu cache miss, dữ liệu phải được lấy từ tầng tiếp theo. Vì vậy, số lần truy cập logic của chương trình không đồng nhất với số lần truy cập thiết bị vật lý.

Một phép đo chỉ ghi nhận thời gian gọi hàm đọc không nhất thiết phản ánh thời gian thiết bị đã thực sự đọc dữ liệu. Hệ điều hành có thể trả dữ liệu từ page cache hoặc trì hoãn ghi xuống thiết bị.

## 3. Mô hình I/O và bộ nhớ ngoài

Khi dữ liệu lớn hơn RAM, một mô hình phân tích thường dùng là mô hình bộ nhớ ngoài (external-memory model), còn gọi là mô hình I/O hoặc mô hình DAM.

Ta giả sử:

- Bộ nhớ trong có sức chứa \(M\) đơn vị dữ liệu.
- Một lần truyền giữa bộ nhớ trong và bộ nhớ ngoài chuyển được một khối \(B\) đơn vị liên tiếp.
- Dữ liệu có \(N\) đơn vị.
- Chi phí chính được đo bằng số lần truyền khối I/O.

Khi đó, một lần quét tuần tự toàn bộ dữ liệu cần xấp xỉ:

\[
\operatorname{Scan}(N)=\Theta\left(1+\frac NB\right)
\]

lần I/O, tùy cách căn chỉnh và xử lý khối cuối.

Nếu dữ liệu vừa trong RAM, \(N\le M\), ta có thể đọc một lần rồi xử lý trong bộ nhớ. Nếu dữ liệu lớn hơn RAM, cần đọc theo từng khối hoặc dùng thuật toán ngoài (external-memory algorithm).

### 3.1. Vì sao kích thước khối quan trọng?

Thiết bị và hệ điều hành thường truyền dữ liệu theo khối hoặc trang. Đọc một byte có thể kéo theo việc nạp cả một khối. Nếu chương trình dùng nhiều byte trong khối đó, chi phí truyền được tận dụng tốt. Nếu chỉ dùng một byte rồi chuyển sang khối xa, phần còn lại có thể bị lãng phí.

Với dữ liệu liên tục, số lần truyền gần \(N/B\). Với truy cập ngẫu nhiên, chương trình có thể cần gần một lần I/O cho mỗi phần tử nếu mỗi phần tử nằm ở một khối khác nhau.

### 3.2. Mô hình I/O không mô tả mọi chi tiết

Mô hình \(M,B\) thường giả định truyền khối đồng nhất và tập trung vào số lần I/O. Nó bỏ qua hoặc đơn giản hóa:

- Độ trễ cố định của từng yêu cầu.
- Khác biệt đọc và ghi.
- Mức song song và hàng đợi của thiết bị.
- Nén, giải nén và chi phí CPU.
- Cache của hệ điều hành và bộ điều khiển.
- Chi phí seek, page fault, metadata và hệ thống tệp.
- Tranh chấp với tiến trình khác.

Mô hình này hữu ích để thiết kế thuật toán quét, sắp xếp ngoài và nối dữ liệu, nhưng cần bổ sung các yếu tố trên khi dự đoán hiệu năng triển khai.

## 4. Chi phí tuần tự và ngẫu nhiên

Giả sử thiết bị có độ trễ phục vụ yêu cầu \(L\), băng thông truyền dữ liệu \(\beta\), và mỗi yêu cầu lấy một khối \(B\) byte. Một mô hình đơn giản cho một yêu cầu là:

\[
T_{\mathrm{request}}\approx L+\frac B\beta.
\]

Nếu đọc \(N\) byte tuần tự bằng các khối lớn, tổng thời gian gần:

\[
T_{\mathrm{seq}}\approx L_{\mathrm{startup}}+\frac N\beta,
\]

vì độ trễ có thể được trả một lần hoặc được che giấu nhờ đọc trước và pipeline.

Nếu mỗi khối được yêu cầu ngẫu nhiên, không có đủ yêu cầu đồng thời và mỗi yêu cầu phải chờ riêng, thời gian có thể gần:

\[
T_{\mathrm{rand}}\approx \frac NB L+\frac N\beta.
\]

Đây chỉ là mô hình minh họa. Thực tế phụ thuộc kích thước khối, hàng đợi, cache, thiết bị và mức độ song song.

### 4.1. Ví dụ định lượng

Giả sử cần đọc 1 GiB bằng khối 4 KiB. Số khối xấp xỉ:

\[
\frac{2^{30}}{2^{12}}=2^{18}=262\,144.
\]

Nếu mỗi lần đọc ngẫu nhiên phải chờ 0,1 ms và không có khả năng chồng lấp, phần chờ cộng dồn có thể lên tới khoảng:

\[
262\,144\times0.1\text{ ms}\approx26.2\text{ s}.
\]

Nếu đọc tuần tự, độ trễ khởi đầu không bị lặp lại cho từng khối; thời gian chủ yếu do băng thông truyền. Các con số chỉ minh họa tác động của độ trễ, không phải thông số cam kết của một thiết bị cụ thể.

### 4.2. Không phải mọi truy cập ngẫu nhiên đều chậm như nhau

SSD không có đầu đọc cơ học cần di chuyển như HDD, nên truy cập ngẫu nhiên nhỏ thường ít bị phạt hơn HDD. Tuy nhiên, truy cập ngẫu nhiên vẫn có thể tốn chi phí do:

- Độ trễ xử lý lệnh và firmware.
- Kích thước đơn vị đọc/ghi nội bộ.
- Queue depth và số yêu cầu đang chờ.
- Cache, mapping flash và garbage collection.
- Chi phí hệ thống tệp và page fault.

Trên SSD, đọc tuần tự vẫn thường tận dụng băng thông tốt hơn và giảm số lệnh, nhưng khoảng cách giữa tuần tự và ngẫu nhiên không giống HDD.

## 5. Giới hạn khi bỏ qua nén dữ liệu

Nén thay đổi số byte cần lưu trữ và truyền. Gọi:

- \(S\): kích thước dữ liệu chưa nén.
- \(r\): tỷ lệ kích thước sau nén, \(0<r\le1\).
- \(C\): tốc độ nén theo byte đầu vào mỗi giây.
- \(D\): tốc độ giải nén theo byte đầu ra mỗi giây.
- \(\beta\): băng thông I/O hiệu dụng.

Kích thước sau nén là:

\[
S_c=rS.
\]

Nếu đọc dữ liệu đã nén rồi giải nén tuần tự, chưa chồng lấp hai giai đoạn, thời gian gần đúng là:

\[
T_{\mathrm{compressed}}
\approx\frac{rS}{\beta}+\frac SD.
\]

Không nén, thời gian đọc gần:

\[
T_{\mathrm{plain}}\approx\frac S\beta.
\]

Nén có lợi khi:

\[
\frac{rS}{\beta}+\frac SD<\frac S\beta.
\]

Rút gọn:

\[
\frac1D<\frac{1-r}{\beta}.
\]

Điều này cho thấy nén có lợi khi lượng I/O tiết kiệm được lớn hơn chi phí giải nén. Nếu dữ liệu khó nén, \(r\) gần 1, lợi ích có thể nhỏ. Nếu CPU giải nén chậm hoặc thiết bị rất nhanh, giải nén có thể trở thành nút thắt.

Ở chiều ghi, nếu cần nén \(S\) byte rồi ghi dữ liệu đã nén, mô hình tuần tự tương ứng là:

\[
T_{\mathrm{write,compressed}}
\approx\frac SC+\frac{rS}{\beta}.
\]

So sánh biểu thức này với \(S/\beta\) giúp đánh giá liệu thời gian nén có được bù bởi số byte ghi giảm hay không. Nếu pipeline nén và ghi có thể chồng lấp, throughput lại phụ thuộc vào giai đoạn chậm nhất.

### 5.1. Nén có thể làm hệ thống nhanh hơn

Nén có thể giảm:

- Số byte đọc từ SSD hoặc mạng.
- Dung lượng page cache cần thiết.
- Số khối truyền qua bus hoặc mạng.
- Dung lượng lưu trữ và chi phí sao chép dữ liệu.

Nếu hệ thống bị giới hạn bởi băng thông I/O, một định dạng nén có tốc độ giải nén đủ cao có thể tăng throughput tổng thể.

Ví dụ, nếu dữ liệu giảm còn một nửa kích thước và giải nén nhanh hơn nhiều so với tốc độ đọc thiết bị, thời gian đọc có thể giảm gần một nửa, sau khi tính phần giải nén và các chi phí khác.

### 5.2. Nén có thể làm hệ thống chậm hơn

Nén không miễn phí. Nó có thể:

- Tăng thời gian CPU cho mã hóa/giải mã.
- Tăng độ trễ trước khi một bản ghi có thể được xử lý.
- Làm truy cập ngẫu nhiên khó hơn nếu chỉ giải mã được cả khối lớn.
- Tăng bộ nhớ tạm để chứa dữ liệu giải nén.
- Làm phức tạp việc cập nhật một phần dữ liệu.
- Giảm khả năng tận dụng SIMD hoặc xử lý song song nếu định dạng phụ thuộc tuần tự.

Nếu CPU là nút thắt còn I/O dư băng thông, nén có thể khiến thời gian tổng tăng.

### 5.3. Nén theo khối và khả năng truy cập ngẫu nhiên

Nén toàn bộ tệp thành một luồng duy nhất có thể yêu cầu giải mã từ đầu mới tới được một vị trí ở cuối. Để hỗ trợ truy cập ngẫu nhiên, hệ thống thường chia dữ liệu thành các khối nén độc lập và lưu chỉ mục hoặc offset.

Kích thước khối tạo ra một đánh đổi:

- Khối lớn thường nén hiệu quả hơn và giảm metadata.
- Khối nhỏ cho phép truy cập một vùng dữ liệu với ít giải nén thừa hơn.
- Quá nhiều khối nhỏ làm tăng metadata, số lần gọi và số yêu cầu I/O.

Vì vậy, không thể chỉ so sánh tỷ lệ nén. Cần đánh giá tỷ lệ nén, tốc độ giải nén, kích thước khối và kiểu truy cập thực tế.

## 6. Nén ảnh hưởng đến mô hình chi phí như thế nào?

Nếu thuật toán quét dữ liệu \(N\) byte không nén, số khối đọc gần \(N/B\). Với dữ liệu nén tỷ lệ \(r\), số khối đọc gần:

\[
\frac{rN}{B}.
\]

Nhưng CPU phải giải nén \(N\) byte đầu ra. Một mô hình thời gian tổng quát hơn là:

\[
T\approx T_{\mathrm{read}}(rN)
+T_{\mathrm{decompress}}(N)
+T_{\mathrm{compute}}(N).
\]

Nếu các giai đoạn chạy tuần tự, thời gian gần tổng các thành phần. Nếu pipeline cho phép chồng lấp đọc, giải nén và tính toán, throughput bị giới hạn bởi giai đoạn chậm nhất sau khi pipeline ổn định, còn latency của một khối vẫn chịu ảnh hưởng của nhiều giai đoạn.

### 6.1. Ví dụ so sánh throughput

Giả sử:

- I/O hiệu dụng: \(500\) MB/s.
- Dữ liệu nén còn \(40\%\), tức \(r=0.4\).
- Giải nén đạt \(1\,000\) MB/s tính theo dữ liệu đầu ra.

Đọc 1 GB dữ liệu gốc không nén mất xấp xỉ 2 giây. Khi nén, đọc 0,4 GB mất khoảng 0,8 giây và giải nén 1 GB mất khoảng 1 giây. Nếu chạy tuần tự, tổng khoảng 1,8 giây; nếu pipeline chồng lấp tốt, thời gian có thể tiến gần giai đoạn chậm nhất cộng phần khởi động và kết thúc.

Đây là ví dụ lý tưởng hóa; trong thực tế còn có chi phí giải mã metadata, cấp phát bộ nhớ, sao chép và tranh chấp CPU.

### 6.2. Đo đúng tỷ lệ nén

Tỷ lệ nén phải được định nghĩa nhất quán:

\[
r=\frac{\text{kích thước sau nén}}{\text{kích thước trước nén}}.
\]

Không nên nhầm \(r\) với tỷ lệ tiết kiệm. Phần trăm dung lượng tiết kiệm là:

\[
1-r.
\]

Ví dụ \(r=0.4\) nghĩa là dữ liệu sau nén còn 40% kích thước gốc, tương đương tiết kiệm 60%.

## 7. Tiền đọc (prefetching) là gì?

Tiền đọc là việc yêu cầu dữ liệu trước thời điểm chương trình cần nó. Mục tiêu là chuyển thời gian chờ I/O ra khỏi đường thực thi quan trọng.

Nếu chương trình biết sắp xử lý khối \(k+1\), nó có thể yêu cầu đọc khối đó trong lúc CPU đang xử lý khối \(k\). Khi xử lý xong khối hiện tại, dữ liệu kế tiếp có thể đã sẵn sàng trong buffer hoặc cache.

Tiền đọc có thể được thực hiện bởi:

- Hệ điều hành thông qua read-ahead của hệ thống tệp.
- Bộ điều khiển thiết bị.
- Runtime hoặc thư viện I/O.
- Chính ứng dụng thông qua các yêu cầu bất đồng bộ.

### 7.1. Che giấu độ trễ

Giả sử mỗi khối cần \(L\) giây để đọc và \(C\) giây để xử lý. Nếu đọc rồi xử lý tuần tự từng khối, thời gian cho \(K\) khối gần:

\[
T_{\mathrm{serial}}\approx K(L+C).
\]

Nếu đọc khối kế tiếp song song với xử lý khối hiện tại, thời gian sau giai đoạn khởi động gần:

\[
T_{\mathrm{pipeline}}\approx L+C+(K-1)\max(L,C).
\]

Pipeline có thể tăng throughput đáng kể khi hai giai đoạn chồng lấp được. Nếu \(L\) lớn hơn \(C\), hệ thống vẫn bị giới hạn bởi đọc; nếu \(C\) lớn hơn \(L\), CPU xử lý trở thành nút thắt.

### 7.2. Độ sâu tiền đọc

Nếu một yêu cầu đọc có độ trễ \(L\), tốc độ tiêu thụ dữ liệu của chương trình là \(R\) byte/s, thì lượng dữ liệu cần được đọc trước để che độ trễ xấp xỉ:

\[
Q\ge R L.
\]

Nếu mỗi buffer có kích thước \(B\), số buffer đang chờ hoặc sẵn sàng có thể cần xấp xỉ:

\[
k\ge\left\lceil\frac{RL}{B}\right\rceil.
\]

Đây là ước lượng ban đầu, không phải công thức tối ưu chung. Hệ thống còn bị giới hạn bởi số yêu cầu đồng thời, bộ nhớ, hàng đợi thiết bị và mức độ song song thực tế.

## 8. Buffering và double buffering

Buffer là vùng nhớ tạm giữ dữ liệu trong khi các giai đoạn đọc, xử lý và ghi diễn ra.

Với một buffer:

1. Đọc một khối vào buffer.
2. Xử lý khối.
3. Đọc khối tiếp theo.

Nếu đọc và xử lý không chồng lấp, CPU hoặc thiết bị có thể phải chờ nhau.

Với double buffering:

1. Đọc khối \(k\) vào buffer A.
2. Trong lúc CPU xử lý A, thiết bị đọc khối \(k+1\) vào buffer B.
3. Hai buffer đổi vai trò.
4. Lặp lại.

~~~text
Thời gian  ------>

Thiết bị:  [đọc A] [đọc B] [đọc A] [đọc B]
CPU:              [xử lý A] [xử lý B] [xử lý A]
~~~

Khi các giai đoạn chồng lấp được, throughput gần tốc độ của giai đoạn chậm nhất thay vì tổng thời gian đọc và xử lý.

### 8.1. Điều kiện để double buffering có ích

- Thiết bị hoặc API hỗ trợ I/O bất đồng bộ hay có thể thực hiện đọc trước.
- Buffer tiếp theo được chuẩn bị đủ sớm.
- CPU và thiết bị có thể hoạt động đồng thời.
- Có đủ bộ nhớ cho nhiều buffer.
- Các khối độc lập hoặc thứ tự xử lý được kiểm soát.

Nếu CPU xử lý quá nhanh so với tốc độ đọc, nó vẫn phải chờ. Nếu CPU chậm hơn nhiều, tăng số buffer không cải thiện throughput sau khi hàng đợi đã đủ sâu.

### 8.2. Buffer quá lớn hoặc quá nhiều

Buffer lớn có thể giảm số lần gọi I/O và tăng kích thước yêu cầu, nhưng cũng:

- Chiếm RAM và làm giảm bộ nhớ dành cho cache.
- Tăng độ trễ trước khi khối đầy được xử lý.
- Làm tăng lượng dữ liệu đọc thừa khi chương trình dừng sớm.
- Tăng áp lực bộ nhớ khi có nhiều luồng.

Thiết kế cần chọn kích thước và số buffer theo workload, không chỉ theo dung lượng RAM tối đa.

## 9. Khi tiền đọc gây hại

Tiền đọc dựa trên dự đoán về dữ liệu sắp được dùng. Nếu dự đoán sai, hệ thống đọc dữ liệu không cần thiết.

Các tình huống dễ gây hại:

- Truy vấn dừng sớm sau khi tìm thấy kết quả.
- Luồng truy cập nhảy sang vị trí khác.
- Nhiều luồng cùng tiền đọc và tranh chấp băng thông.
- Buffer đọc trước đẩy dữ liệu hữu ích khác khỏi cache.
- Đọc trước quá sâu làm tăng độ trễ và tiêu thụ bộ nhớ.
- Dữ liệu được nén theo khối lớn nhưng chỉ cần một phần nhỏ.

Tiền đọc thích hợp nhất khi mẫu truy cập có thể dự đoán, chẳng hạn quét tệp tuần tự. Với truy cập ngẫu nhiên không có quy luật, tiền đọc tuyến tính có thể lãng phí.

## 10. Đặc điểm thiết bị: HDD

Ổ đĩa cứng HDD dùng đĩa từ quay và đầu đọc/ghi cơ học. Truy cập ngẫu nhiên thường phải chịu:

- Thời gian seek để di chuyển đầu đọc.
- Độ trễ quay để chờ vùng dữ liệu đi tới đầu đọc.
- Thời gian truyền khối dữ liệu.

Vì chi phí định vị cơ học lớn, nhiều lần đọc nhỏ rải rác có thể chậm hơn rất nhiều so với một lần đọc tuần tự cùng tổng số byte.

Các chiến lược thường hữu ích trên HDD:

- Gom yêu cầu gần nhau để giảm seek.
- Sắp xếp thứ tự đọc theo vị trí khi ngữ nghĩa cho phép.
- Đọc theo khối lớn và tuần tự.
- Dùng buffering và read-ahead.
- Hạn chế cập nhật nhỏ rải rác; gom thành batch khi có thể.

Tuy nhiên, không phải mọi HDD hay hệ thống RAID đều có cùng độ trễ và băng thông. Cache thiết bị, số đĩa, bộ điều khiển và tải đồng thời làm thay đổi kết quả.

## 11. Đặc điểm thiết bị: SSD và NVMe

SSD dùng bộ nhớ flash, không có đầu đọc cơ học. NVMe là giao thức và giao diện cho thiết bị lưu trữ không bay hơi, thường kết nối qua PCIe; nó hỗ trợ nhiều hàng đợi và nhiều lệnh đang chờ.

So với HDD:

- Truy cập ngẫu nhiên thường có độ trễ thấp hơn.
- Có thể xử lý nhiều yêu cầu song song.
- Không có seek cơ học.
- Hiệu năng vẫn phụ thuộc queue depth, kích thước I/O, firmware, cache và trạng thái thiết bị.

### 11.1. Tại sao queue depth quan trọng?

Nếu chỉ gửi một yêu cầu rồi chờ hoàn tất, chương trình có thể không khai thác hết khả năng song song của thiết bị. Gửi nhiều yêu cầu độc lập đồng thời có thể tăng throughput bằng cách giữ hàng đợi luôn có việc.

Nhưng queue depth quá lớn có thể:

- Tăng thời gian chờ từng yêu cầu.
- Tăng độ trễ ở đuôi phân phối.
- Tăng tranh chấp giữa tiến trình.
- Làm hệ thống dễ bị quá tải.

Mục tiêu không phải luôn tối đa hóa queue depth, mà là chọn mức đủ để đạt throughput cần thiết trong giới hạn latency và tài nguyên.

### 11.2. Ghi flash và write amplification

Flash thường ghi theo trang nhưng xóa theo khối lớn hơn. Bộ điều khiển có thể phải di chuyển dữ liệu hợp lệ khi thu hồi khối, tạo ra **write amplification**: lượng dữ liệu thực sự ghi vào flash lớn hơn lượng dữ liệu ứng dụng yêu cầu ghi.

Điều này có nghĩa một thuật toán ghi nhiều lần các vùng nhỏ hoặc cập nhật ngẫu nhiên có thể gây chi phí nội bộ lớn hơn số byte mà chương trình báo cáo.

TRIM, garbage collection, over-provisioning, wear leveling và mức đầy của ổ đĩa đều có thể ảnh hưởng hiệu năng. Không nên coi mọi phép ghi SSD có chi phí cố định và đối xứng với phép đọc.

## 12. Đặc điểm lưu trữ qua mạng

Khi đọc từ mạng, thời gian không chỉ gồm thời gian thiết bị lưu trữ. Nó có thể gồm:

- Độ trễ mạng và định tuyến.
- Thiết lập kết nối hoặc phiên.
- Xác thực và xử lý giao thức.
- Độ trễ máy chủ và hàng đợi dịch vụ.
- Truy cập cache hoặc thiết bị phía máy chủ.
- Truyền dữ liệu và retry khi lỗi.

Một yêu cầu lấy đối tượng nhỏ có thể bị chi phối bởi latency hơn là byte truyền. Gom nhiều bản ghi vào một yêu cầu hoặc dùng đọc theo dải (range read) có thể giảm số lượt khứ hồi.

### 12.1. Băng thông cao không xóa bỏ độ trễ

Một đường truyền có băng thông lớn vẫn có thể chậm với hàng nghìn yêu cầu nhỏ nếu mỗi yêu cầu cần một lượt khứ hồi. Ví dụ, truyền 1 MB liên tục có thể nhanh, nhưng lấy 1.000 đối tượng 1 KB bằng 1.000 yêu cầu tuần tự có thể tốn nhiều thời gian chờ.

Kỹ thuật thường dùng:

- Batch nhiều yêu cầu độc lập.
- Giữ kết nối và tái sử dụng phiên.
- Đọc trước các đối tượng dự kiến dùng.
- Dùng cache gần ứng dụng.
- Nén payload nếu tiết kiệm byte nhiều hơn chi phí CPU.
- Giới hạn concurrency để tránh quá tải máy chủ hoặc mạng.

### 12.2. Throughput và latency là hai mục tiêu khác nhau

Batching và concurrency có thể tăng throughput nhưng làm một yêu cầu riêng lẻ phải chờ lâu hơn. Với ứng dụng tương tác, latency ở phân vị cao có thể quan trọng hơn thông lượng trung bình.

Một hệ thống cần báo cáo cả:

- Throughput: MB/s, bản ghi/s hoặc yêu cầu/s.
- Latency: trung vị, p95, p99 và các trường hợp chậm.
- Error/retry rate.
- Mức sử dụng CPU, mạng, bộ nhớ và thiết bị.

## 13. Đọc và ghi không đối xứng

Nhiều mô hình đơn giản gộp đọc và ghi vào cùng một loại I/O. Trên thiết bị thực tế, hai loại thao tác có thể có:

- Băng thông khác nhau.
- Độ trễ khác nhau.
- Chính sách cache khác nhau.
- Chi phí đồng bộ và độ bền khác nhau.
- Mức độ ảnh hưởng đến thiết bị và workload khác nhau.

Ghi dữ liệu có thể được cache trong RAM rồi hoàn tất về mặt ứng dụng trước khi dữ liệu bền vững trên thiết bị. Muốn bảo đảm dữ liệu đã được lưu bền vững, ứng dụng có thể cần flush, fsync hoặc cơ chế đồng bộ tương ứng. Những thao tác này có thể làm latency tăng đáng kể.

### 13.1. Ghi tuần tự và ghi ngẫu nhiên

Ghi tuần tự có thể được gom thành các khối lớn, dễ tận dụng băng thông. Ghi ngẫu nhiên nhỏ có thể tạo nhiều thao tác cập nhật metadata hoặc ghi nội bộ.

Một thuật toán log-structured có thể biến nhiều cập nhật nhỏ thành ghi tuần tự, nhưng đổi lại cần quản lý log, thu gom và xử lý không gian cũ.

### 13.2. Độ bền là một phần của đặc tả

Nếu thuật toán cần bảo đảm sau khi báo thành công thì dữ liệu vẫn tồn tại qua mất điện, không thể chỉ đo thời gian ghi vào page cache. Cần xác định điểm hoàn tất là:

- Dữ liệu đã được sao chép vào buffer ứng dụng.
- Dữ liệu đã được kernel chấp nhận.
- Dữ liệu đã được ghi xuống thiết bị.
- Metadata và dữ liệu đã được đồng bộ theo yêu cầu độ bền.

Mỗi mức có chi phí và bảo đảm khác nhau.

## 14. Thuật toán ngoài: quét, sắp xếp và nối

Khi dữ liệu lớn hơn RAM, thuật toán nên tổ chức truy cập theo khối.

### 14.1. Quét tuần tự

Một lượt quét \(N\) byte với khối \(B\) byte cần khoảng:

\[
\Theta\left(\frac NB\right)
\]

lần I/O. Đây thường là mẫu truy cập hiệu quả vì thiết bị có thể đọc trước và ứng dụng tận dụng phần lớn dữ liệu của mỗi khối.

### 14.2. Sắp xếp ngoài

Nếu \(N\) phần tử không vừa RAM:

1. Đọc từng đoạn vừa bộ nhớ.
2. Sắp xếp đoạn trong RAM.
3. Ghi mỗi đoạn thành một run đã sắp xếp.
4. Trộn nhiều run bằng buffer đầu vào và đầu ra.

Với \(M\) là số phần tử có thể giữ trong RAM và \(B\) là số phần tử mỗi khối, số lượt trộn nhiều mức có thể được ước lượng bởi:

\[
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

trong mô hình I/O chuẩn và khi các tham số thỏa điều kiện để trộn nhiều run. Công thức cho thấy tăng bộ nhớ \(M\) có thể giảm số lượt trộn, còn tăng kích thước khối \(B\) giảm số lần truyền khối.

### 14.3. Nối hai tệp đã sắp xếp

Nếu hai tệp đã sắp xếp, ta có thể đọc tuần tự mỗi tệp bằng buffer và ghi kết quả tuần tự. Mỗi bản ghi được xem xét một lần; số I/O tỷ lệ với tổng kích thước hai tệp chia cho kích thước khối.

Một cách nối bằng cách tìm kiếm ngẫu nhiên từng bản ghi ở tệp thứ hai có thể thực hiện ít phép so sánh hơn trong một số trường hợp nhưng tạo nhiều I/O nhỏ, làm thời gian thực tế tệ hơn.

## 15. Bỏ qua nén và tiền đọc có thể làm sai quyết định thuật toán

Giả sử hai phương án:

- Phương án A đọc ít byte hơn nhưng truy cập ngẫu nhiên và giải mã từng bản ghi riêng.
- Phương án B đọc nhiều byte hơn nhưng tuần tự, nén theo khối và có thể tiền đọc.

Nếu chỉ đếm số byte logic hoặc số phép toán, ta có thể chọn nhầm A. Phương án B có thể nhanh hơn vì:

- Ít yêu cầu I/O hơn.
- Có khả năng pipeline đọc và giải nén.
- Dùng băng thông thiết bị tốt hơn.
- Tận dụng page cache và read-ahead.

Ngược lại, nếu dữ liệu chỉ cần một phần rất nhỏ hoặc CPU đã bão hòa, giải nén và tiền đọc có thể khiến B chậm hơn.

Không có kết luận phổ quát rằng nén luôn tốt, hay tiền đọc luôn tốt. Cần xác định nút thắt và đo workload đại diện.

## 16. Một mô hình chi phí tổng hợp

Để so sánh các thiết kế, có thể dùng mô hình thời gian gần đúng:

\[
T_{\mathrm{total}}
=T_{\mathrm{CPU}}
+T_{\mathrm{I/O}}
+T_{\mathrm{wait}}
+T_{\mathrm{sync}}
+T_{\mathrm{overhead}}.
\]

Trong đó:

- \(T_{\mathrm{CPU}}\): xử lý, nén, giải nén, tính toán.
- \(T_{\mathrm{I/O}}\): thời gian truyền byte và phục vụ thiết bị.
- \(T_{\mathrm{wait}}\): thời gian chờ do latency hoặc hàng đợi.
- \(T_{\mathrm{sync}}\): flush, đồng bộ, đảm bảo độ bền.
- \(T_{\mathrm{overhead}}\): cấp phát, sao chép, system call, metadata và điều phối.

Nếu các giai đoạn chồng lấp, tổng thời gian thực tế không đơn giản là tổng các thành phần. Trong pipeline ổn định, throughput thường bị giới hạn bởi giai đoạn chậm nhất; nhưng latency của một đơn vị dữ liệu vẫn bao gồm thời gian đi qua các giai đoạn.

### 16.1. Phân biệt latency và throughput

Latency là thời gian một yêu cầu hoặc một đơn vị công việc hoàn tất. Throughput là số lượng yêu cầu hoặc byte xử lý trong một đơn vị thời gian.

Một hệ thống có thể tăng throughput bằng cách xử lý nhiều yêu cầu đồng thời mà không giảm latency của từng yêu cầu. Thậm chí latency có thể tăng khi hàng đợi dài hơn.

Vì vậy, phải xác định mục tiêu của ứng dụng trước khi tối ưu:

- Xử lý batch lớn: thường quan tâm throughput và tổng thời gian.
- Dịch vụ tương tác: thường quan tâm p95/p99 latency.
- Ghi dữ liệu bền vững: quan tâm latency của đồng bộ và bảo đảm durability.

## 17. Thiết kế benchmark I/O đáng tin cậy

Đo hiệu năng I/O dễ bị sai lệch bởi cache, trạng thái thiết bị và tải hệ thống. Một benchmark có ích cần mô tả rõ:

- Thiết bị, giao diện và hệ thống tệp.
- Kích thước tệp và tổng lượng dữ liệu.
- Kích thước khối đọc/ghi.
- Mẫu truy cập tuần tự hay ngẫu nhiên.
- Tỷ lệ đọc/ghi.
- Số luồng và queue depth.
- Dữ liệu có nén hay không, thuật toán nén và kích thước khối.
- Cache nóng hay cache lạnh theo phương pháp kiểm thử được phép.
- Thời gian warm-up và số lần lặp.
- CPU, RAM, băng thông mạng và mức tải đồng thời.

Không nên chỉ báo cáo một lần chạy. Nên chạy lặp lại trong điều kiện có thể tái lập, ghi nhận phân phối latency và giải thích những lần chạy ngoại lệ.

### 17.1. Cache nóng và cache lạnh

Nếu tệp vừa được đọc và còn trong page cache, lần đọc tiếp theo có thể chủ yếu lấy dữ liệu từ RAM. Đo lần đọc thứ hai rồi kết luận về tốc độ SSD sẽ gây hiểu nhầm.

Ngược lại, cố tình xóa cache hoặc dùng direct I/O có thể tạo ra một workload khác xa ứng dụng thực tế. Cần chọn cách đo phù hợp với hành vi triển khai, không chỉ chọn cách tạo ra con số mong muốn.

### 17.2. Đo CPU và I/O đồng thời

Khi benchmark nén, giải nén hoặc pipeline:

- Đo CPU utilization và thời gian CPU.
- Đo bytes read/written.
- Đo throughput thực tế.
- Đo độ sâu hàng đợi và thời gian chờ nếu có công cụ hỗ trợ.
- Theo dõi page fault và memory pressure.

Nếu throughput không tăng khi tăng concurrency, có thể thiết bị, CPU, mạng hoặc bộ nhớ đã bão hòa.

## 18. Đọc kết quả theo nút thắt

Một số dấu hiệu thường gặp:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| CPU gần bão hòa, thiết bị còn rảnh | Nén/giải nén hoặc tính toán là nút thắt |
| Thiết bị bão hòa, CPU còn rảnh | Băng thông I/O hoặc số yêu cầu là nút thắt |
| Throughput thấp, latency mỗi yêu cầu cao | Truy cập ngẫu nhiên, thiếu concurrency hoặc nhiều round trip |
| Throughput thấp, CPU và thiết bị đều không bão hòa | Lock, copy, syscall, chờ đồng bộ hoặc cấu hình |
| Tốc độ giảm sau một thời gian ghi | Cache ghi đầy, garbage collection, nhiệt hoặc write amplification |
| Lần chạy sau nhanh hơn rõ rệt | Cache nóng hoặc dữ liệu đã được tiền đọc |
| Nén làm giảm byte nhưng không giảm thời gian | CPU giải nén hoặc chi phí khác đang chi phối |

Đây là giả thuyết chẩn đoán, không phải kết luận chắc chắn. Cần đo thêm để xác định nguyên nhân.

## 19. Chọn kích thước khối

Kích thước khối \(B\) ảnh hưởng đến:

- Số yêu cầu I/O.
- Lượng dữ liệu đọc thừa.
- Kích thước buffer.
- Khả năng nén.
- Độ trễ của một đơn vị công việc.
- Mức độ song song.

Khối quá nhỏ có thể làm tăng số lần gọi và chi phí yêu cầu. Khối quá lớn có thể làm tăng lượng dữ liệu không cần thiết, tăng bộ nhớ và trì hoãn xử lý cho tới khi khối đầy.

Một quy trình thực tế là thử một số kích thước khối theo cấp số nhân, chẳng hạn 4 KiB, 16 KiB, 64 KiB, 256 KiB, rồi đo throughput, latency và bộ nhớ trên workload đại diện. Đây là cách tìm vùng hoạt động tốt, không phải quy tắc rằng một kích thước luôn tối ưu.

## 20. Nén và tiền đọc trong pipeline

Một pipeline có thể gồm:

1. Đọc khối nén từ thiết bị.
2. Giải nén vào buffer thứ hai.
3. Xử lý dữ liệu đã giải nén.
4. Có thể nén kết quả và ghi ra.

Nếu mỗi giai đoạn có worker riêng và buffer có giới hạn, các giai đoạn có thể chạy đồng thời. Throughput ổn định bị giới hạn bởi giai đoạn chậm nhất:

\[
R_{\mathrm{pipeline}}\le
\min(R_{\mathrm{read}},R_{\mathrm{decompress}},R_{\mathrm{compute}},R_{\mathrm{write}}).
\]

Nếu dữ liệu đầu vào được nén theo khối độc lập, nhiều khối có thể được giải nén song song. Nếu định dạng nén phụ thuộc trạng thái giữa các khối, mức song song có thể bị hạn chế.

### 20.1. Backpressure

Nếu giải nén nhanh hơn xử lý, buffer dữ liệu đã giải nén có thể đầy. Khi đó, tầng đọc/giải nén cần tạm dừng để tránh dùng hết RAM. Cơ chế backpressure điều tiết tốc độ giữa các giai đoạn.

Không giới hạn số buffer có thể khiến một pipeline đọc trước quá sâu, giữ quá nhiều dữ liệu trong RAM và làm giảm hiệu năng toàn hệ thống.

### 20.2. Lỗi và hủy yêu cầu

Pipeline cần xử lý trường hợp:

- Đọc lỗi hoặc đọc thiếu.
- Khối nén bị hỏng.
- Người dùng hủy tác vụ.
- Ghi thất bại sau khi một phần kết quả đã được tạo.
- Worker dừng bất thường.

Việc hủy cần truyền ngược để tránh tiếp tục tiền đọc hoặc giải nén dữ liệu không còn cần thiết.

## 21. Đặc điểm thiết bị thay đổi theo thời gian

Hiệu năng không phải hằng số cố định của một model thiết bị. Nó có thể thay đổi do:

- Tải của tiến trình khác.
- Cache và trạng thái hàng đợi.
- Dung lượng trống của SSD.
- Nhiệt độ và thermal throttling.
- Garbage collection và wear leveling.
- Mức độ phân mảnh của hệ thống tệp.
- Mạng, định tuyến và tải của máy chủ.
- Chế độ tiết kiệm điện hoặc giới hạn công suất.

Vì vậy, không nên dùng một con số throughput đo một lần làm hằng số bất biến trong mô hình phân tích. Nên dùng khoảng giá trị, phân vị hoặc các kịch bản tải.

## 22. Khi nào có thể bỏ qua nén, tiền đọc hoặc thiết bị?

Một mô hình đơn giản vẫn có ích khi:

- Dữ liệu vừa trong RAM và truy cập chủ yếu ở bộ nhớ trong.
- Thuật toán chỉ cần so sánh bậc tăng trưởng, không dự đoán thời gian tuyệt đối.
- Các phương án được so sánh có cùng mẫu I/O và cùng định dạng dữ liệu.
- Chi phí I/O nhỏ hơn rõ rệt so với CPU.
- Mục tiêu là chứng minh cận số lần truyền khối độc lập với một thiết bị cụ thể.

Ngay cả khi bỏ qua các yếu tố đó, cần nêu rõ phạm vi mô hình. Nếu hai thuật toán có mẫu truy cập khác nhau, hoặc một thuật toán dùng nén còn thuật toán kia không, việc bỏ qua có thể làm đảo thứ tự lựa chọn.

## 23. Quy trình lựa chọn và tối ưu

Khi một thuật toán xử lý dữ liệu lớn, có thể đi theo trình tự:

1. Xác định dữ liệu nằm ở tầng nào: RAM, SSD, HDD hay mạng.
2. Đo kích thước dữ liệu logic và kích thước vật lý.
3. Xác định mẫu truy cập: tuần tự, ngẫu nhiên, theo cụm hay lặp lại.
4. Đo số yêu cầu I/O, số byte, latency và throughput.
5. Kiểm tra cache nóng/lạnh và tác động của page cache.
6. Đánh giá nén: tỷ lệ nén, tốc độ giải nén và bộ nhớ tạm.
7. Đánh giá tiền đọc: độ chính xác dự đoán, lượng đọc thừa và độ sâu hàng đợi.
8. Chọn kích thước khối và số buffer phù hợp.
9. Tính riêng chi phí đọc, xử lý, ghi và đồng bộ.
10. Đo lại trong điều kiện gần với triển khai.
11. Giữ phương án an toàn khi bộ nhớ hoặc thiết bị bị quá tải.

Không tối ưu một tầng độc lập nếu thay đổi đó đẩy nút thắt sang tầng khác. Ví dụ, nén mạnh hơn có thể giảm I/O nhưng làm CPU bão hòa; tăng concurrency có thể tăng throughput nhưng làm p99 latency xấu đi.

## 24. Ví dụ phân tích một tác vụ quét dữ liệu lớn

Giả sử cần tính tổng một trường số trong tệp dữ liệu 100 GB. Có hai phương án:

**Phương án A:** đọc ngẫu nhiên từng bản ghi, giải mã riêng và cập nhật tổng.

**Phương án B:** đọc tuần tự các khối nén, tiền đọc khối tiếp theo trong khi giải nén và tính tổng khối hiện tại.

Phân tích:

- A có thể tạo rất nhiều yêu cầu nhỏ và lặp lại độ trễ.
- B giảm số yêu cầu bằng khối lớn, tận dụng read-ahead và giảm byte truyền nhờ nén.
- B cần CPU giải nén và RAM cho buffer.
- Nếu tệp chỉ chứa một trường cần dùng nhưng định dạng nén yêu cầu giải nén cả khối, B có thể xử lý thừa dữ liệu.
- Nếu CPU chậm hơn I/O, nén có thể không đem lại lợi ích.

Để quyết định, cần đo thời gian đọc, giải nén, xử lý và tổng thời gian; đồng thời kiểm tra liệu cache hoặc thiết bị có đang bị tiến trình khác sử dụng.

## 25. Các lỗi thường gặp

- **Chỉ đếm phép toán CPU.** Có thể bỏ sót hàng triệu yêu cầu I/O nhỏ.
- **Đồng nhất một lần đọc logic với một lần đọc thiết bị.** Page cache và read-ahead có thể thay đổi số lần truy cập vật lý.
- **Giả định mọi I/O có cùng chi phí.** Tuần tự, ngẫu nhiên, đọc, ghi và đồng bộ có đặc tính khác nhau.
- **Cho rằng nén luôn làm nhanh hơn.** Tiết kiệm byte có thể bị bù bởi CPU giải nén.
- **Chỉ nhìn tỷ lệ nén.** Phải xét tốc độ giải nén, kích thước khối và khả năng truy cập ngẫu nhiên.
- **Tiền đọc quá sâu.** Có thể đọc dữ liệu không dùng, chiếm RAM và đẩy cache hữu ích ra ngoài.
- **Không tính chi phí buffer.** Nhiều buffer có thể làm giảm bộ nhớ dành cho dữ liệu và cache.
- **Đánh giá SSD như HDD.** Không có seek cơ học nhưng latency, queue depth và write amplification vẫn quan trọng.
- **Đánh giá HDD như SSD.** Truy cập ngẫu nhiên nhỏ có thể bị phạt rất lớn do seek và độ trễ quay.
- **Dùng băng thông cực đại của thiết bị làm tốc độ ứng dụng.** Workload, concurrency, kích thước khối và tải khác làm throughput khác đi.
- **Đo cache nóng rồi kết luận về thiết bị.** Dữ liệu có thể được phục vụ từ RAM.
- **Bỏ qua durability.** Ghi vào page cache không đồng nghĩa dữ liệu đã bền vững trên thiết bị.
- **Chỉ báo cáo throughput.** Dịch vụ tương tác còn cần latency p95/p99.
- **Tối ưu nhiều luồng mà không đo hàng đợi.** Concurrency quá cao có thể làm latency tăng và hệ thống quá tải.
- **Không kiểm tra tính đúng đắn khi đổi thứ tự I/O.** Gom, sắp xếp hoặc xử lý bất đồng bộ phải giữ nguyên ngữ nghĩa và thứ tự cần thiết.

## 26. Bài tập tự kiểm tra

**Câu 1.** Trong mô hình I/O, \(N\) phần tử được quét tuần tự theo khối \(B\) cần khoảng bao nhiêu lần truyền khối?

**Đáp án:** \(\Theta(1+N/B)\) lần I/O.

**Câu 2.** Nén dữ liệu giúp giảm đại lượng nào và làm tăng chi phí nào?

**Đáp án:** Nén giảm số byte phải đọc, ghi hoặc truyền; đổi lại cần CPU và bộ nhớ tạm để nén/giải nén.

**Câu 3.** Khi nào nén thường có lợi?

**Đáp án:** Khi thời gian I/O tiết kiệm được lớn hơn chi phí nén/giải nén, đặc biệt khi hệ thống bị giới hạn bởi băng thông I/O.

**Câu 4.** Tiền đọc có mục tiêu chính là gì?

**Đáp án:** Yêu cầu dữ liệu trước khi cần để che giấu latency và chồng lấp I/O với xử lý.

**Câu 5.** Vì sao tiền đọc quá sâu có thể gây hại?

**Đáp án:** Nó có thể đọc dữ liệu không dùng, tiêu thụ RAM, tranh chấp băng thông và đẩy dữ liệu hữu ích khỏi cache.

**Câu 6.** Vì sao HDD thường nhạy với truy cập ngẫu nhiên hơn SSD?

**Đáp án:** HDD phải di chuyển đầu đọc và chờ vùng dữ liệu quay tới; SSD không có cơ cấu cơ học đó, dù truy cập ngẫu nhiên vẫn có chi phí lệnh và thiết bị.

**Câu 7.** Throughput khác latency như thế nào?

**Đáp án:** Throughput đo lượng công việc hoàn thành mỗi đơn vị thời gian; latency đo thời gian hoàn tất một yêu cầu hoặc đơn vị công việc.

**Câu 8.** Vì sao ghi thành công ở cấp ứng dụng chưa chắc đã bền vững?

**Đáp án:** Dữ liệu có thể mới nằm trong buffer hoặc page cache; cần cơ chế flush/sync thích hợp để đáp ứng yêu cầu durability.

---

Phân tích I/O cần xem xét số lần truyền khối, số byte, độ trễ và băng thông thay vì chỉ đếm phép toán CPU. Nén có thể giảm lượng dữ liệu phải truyền nhưng thêm chi phí giải nén; tiền đọc và buffering có thể che giấu latency nhưng cũng gây đọc thừa và áp lực bộ nhớ. HDD, SSD/NVMe và lưu trữ qua mạng có đặc điểm khác nhau về truy cập tuần tự, ngẫu nhiên, concurrency và ghi bền vững. Một thiết kế hiệu quả cần chọn kích thước khối, mức tiền đọc, định dạng nén và độ song song theo workload, sau đó đo cả throughput lẫn latency trong điều kiện đại diện. Mô hình I/O đơn giản vẫn hữu ích để chứng minh số lần truyền khối, nhưng không nên dùng nó như dự báo thời gian tuyệt đối nếu bỏ qua cache, nén, thiết bị và đồng bộ.
