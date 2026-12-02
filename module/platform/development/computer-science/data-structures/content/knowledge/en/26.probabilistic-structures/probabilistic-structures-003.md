# Dương tính giả và điều kiện bảo đảm không có âm tính giả của Bloom filter

**Bloom filter** là cấu trúc dữ liệu xác suất dùng để kiểm tra nhanh một phần tử có thể thuộc tập hợp hay chắc chắn không thuộc tập hợp. Nó dùng một mảng bit và nhiều hàm băm; khi thêm phần tử, các bit tại những vị trí băm được bật lên. Khi truy vấn, nếu có ít nhất một bit bằng 0 thì phần tử chắc chắn chưa được thêm; nếu tất cả bit đều bằng 1 thì phần tử có thể đã được thêm.

Vì nhiều phần tử có thể bật trùng các bit, một phần tử chưa từng được thêm đôi khi vẫn có tất cả bit cần thiết đã bật. Đây là **dương tính giả** (*false positive*). Bloom filter chuẩn được thiết kế để không tạo **âm tính giả** (*false negative*): nếu một phần tử đã được thêm và cấu trúc chưa bị xóa bit hoặc hỏng trạng thái, truy vấn phần tử đó phải trả lời “có thể có”.

Sự bất đối xứng này rất quan trọng. Bloom filter có thể báo “có thể có” cho một phần tử không tồn tại, nhưng không được báo “chắc chắn không có” cho một phần tử đã được thêm, miễn là các điều kiện vận hành được giữ nguyên. Bài học này giải thích cơ chế, chứng minh bất biến không âm tính giả, tính xác suất dương tính giả và các điều kiện khiến bảo đảm đó còn đúng.

Bài thuộc chương **Cấu trúc xác suất** của học phần cấu trúc dữ liệu. Ta sẽ phân tích bit array, hàm băm, cách thêm/truy vấn, xác suất lỗi, cách chọn kích thước, cài đặt Python và các tình huống làm mất bảo đảm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cách Bloom filter dùng m bit và k hàm băm để biểu diễn tập phần tử.
- Phân biệt câu trả lời “chắc chắn không có” với “có thể có”.
- Giải thích dương tính giả và vì sao nó xuất hiện.
- Chứng minh Bloom filter chuẩn không có âm tính giả khi các bit chỉ được bật và không bị mất.
- Liệt kê các điều kiện về hàm băm, dữ liệu đầu vào, cập nhật và lưu trữ để giữ bảo đảm.
- Tính xác suất dương tính giả gần đúng theo m, n và k.
- Chọn số bit và số hàm băm theo dung lượng và tỷ lệ dương tính giả mục tiêu.
- Cài đặt Bloom filter với mảng bit và hàm băm ổn định.
- Nhận biết tác động của vượt dung lượng, xóa phần tử, đồng thời và lỗi lưu trữ.
- Chọn Bloom filter khi một câu trả lời “có thể có” sai vẫn chấp nhận được.

## 1. Bloom filter giải quyết bài toán nào?

Giả sử một dịch vụ có tập hàng triệu URL đã được xử lý. Trước khi tra cứu URL trong cơ sở dữ liệu lớn, hệ thống muốn biết URL đó chắc chắn chưa từng xuất hiện hay có khả năng đã xuất hiện.

Nếu dùng một hash set thông thường, hệ thống lưu khóa hoặc dữ liệu đại diện cho từng phần tử, nên bộ nhớ tăng theo kích thước tập. Bloom filter chỉ lưu một mảng bit cố định theo cấu hình, không lưu lại từng phần tử gốc.

Một truy vấn Bloom filter có hai kết quả:

| Kết quả | Ý nghĩa |
|---|---|
| **Definitely not present** | Chắc chắn chưa được thêm vào filter |
| **Possibly present** | Có thể đã được thêm; cần kiểm tra nguồn dữ liệu chính xác nếu cần chắc chắn |

Bloom filter không thể xác nhận một phần tử thực sự tồn tại. Nó chỉ loại trừ phần tử chắc chắn không tồn tại.

### Ví dụ ứng dụng

- Bộ nhớ đệm: kiểm tra nhanh một khóa có khả năng tồn tại trước khi truy vấn tầng lưu trữ.
- Crawler: tránh truy vấn lặp URL đã biết, trong khi chấp nhận một tỷ lệ nhỏ URL mới bị coi nhầm là có thể đã thấy.
- Hệ thống lưu trữ phân tán: giảm số lần đọc đĩa hoặc truy vấn node khác cho khóa chắc chắn không có.
- Phát hiện dữ liệu trùng: dùng làm bộ lọc sơ bộ trước bước so sánh chính xác.

Bloom filter phù hợp khi tiết kiệm bộ nhớ và giảm truy vấn tốn kém quan trọng hơn việc loại bỏ hoàn toàn dương tính giả.

## 2. Cấu trúc bên trong: m bit và k hàm băm

Bloom filter chuẩn có:

- Mảng bit gồm m vị trí, ban đầu tất cả bằng 0.
- k hàm băm hoặc k vị trí băm được sinh từ phần tử.
- n là số phần tử đã thêm (thường xét số phần tử phân biệt khi phân tích xác suất).

Với phần tử x, các hàm băm cho ra chỉ số:

\[
h_1(x),h_2(x),\ldots,h_k(x)\in\{0,1,\ldots,m-1\}.
\]

Trong mô hình lý tưởng, mỗi chỉ số phân bố đều trên m vị trí và các lần băm đủ độc lập.

### Thêm phần tử

Để thêm x, bật bit ở tất cả vị trí băm:

\[
B[h_i(x)]\leftarrow 1,\quad i=1,\ldots,k.
\]

Nếu một bit đã là 1, phép gán vẫn giữ nó là 1. Nhiều phần tử có thể cùng bật một vị trí.

### Truy vấn phần tử

Để hỏi x có trong filter không:

- Nếu tồn tại i sao cho B[h_i(x)]=0, trả lời **chắc chắn không có**.
- Nếu mọi B[h_i(x)]=1, trả lời **có thể có**.

~~~text
Mảng bit B:
index:  0 1 2 3 4 5 6 7 8 9
bit:    0 1 1 0 1 0 0 1 1 0

Truy vấn x có các vị trí băm: 1, 4, 8
Cả ba bit đều là 1 -> có thể có.

Truy vấn y có các vị trí băm: 1, 3, 8
Bit ở vị trí 3 bằng 0 -> chắc chắn không có.
~~~

## 3. Vì sao có dương tính giả?

Giả sử x chưa từng được thêm vào. Tuy nhiên, những phần tử khác đã bật tất cả các bit tại vị trí h₁(x),...,hₖ(x). Khi truy vấn x, filter thấy toàn bit 1 và trả lời “có thể có”.

Điều này không chứng minh x đã được thêm. Các bit chỉ ghi nhận rằng có ít nhất một phần tử nào đó từng bật chúng; filter không lưu quan hệ giữa một bit và phần tử cụ thể.

### Ví dụ với mảng 10 bit

Giả sử:

- Thêm phần tử A, các vị trí băm là 1, 4, 7.
- Thêm phần tử B, các vị trí băm là 2, 4, 8.
- Phần tử C chưa được thêm, nhưng các vị trí băm của C là 1, 4, 8.

Sau khi thêm A và B:

~~~text
index:  0 1 2 3 4 5 6 7 8 9
bit:    0 1 1 0 1 0 0 1 1 0
~~~

C truy vấn các bit 1, 4, 8; tất cả đều bằng 1. Filter trả “có thể có”, dù C chưa từng được thêm. Đây là một false positive.

### Dương tính giả không phải lỗi của phép băm

Va chạm là đặc tính được chấp nhận của Bloom filter. Cấu trúc cố ý nén nhiều phần tử vào một số bit nhỏ, nên mất thông tin về phần tử nào đã bật bit nào. Dương tính giả là hệ quả của việc nén này, không phải bằng chứng hàm băm bị triển khai sai.

Điều cần kiểm soát là **xác suất** dương tính giả, thông qua số bit m, số hàm băm k và số phần tử n.
## 4. Bất biến bảo đảm không có âm tính giả

Bảo đảm quan trọng của Bloom filter chuẩn xuất phát từ một bất biến đơn giản:

> Với mọi phần tử x đã được thêm, tất cả các bit tại các vị trí băm của x đều bằng 1.

Ký hiệu S là tập các phần tử đã thêm. Sau mỗi thao tác insert, bất biến là:

\[
\forall x\in S,\ \forall i\in\{1,\ldots,k\}:\quad B[h_i(x)]=1.
\]

### Chứng minh bằng quy nạp theo số lần thêm

**Cơ sở:** Ban đầu S rỗng, nên mệnh đề đúng một cách hiển nhiên.

**Bước quy nạp:** Giả sử bất biến đúng trước khi thêm phần tử y. Thao tác insert(y) đặt B[h_i(y)]=1 với mọi i. Các bit khác không bị xóa hoặc đổi từ 1 về 0. Vì thế:

- Các phần tử cũ vẫn có tất cả bit băm bằng 1.
- Phần tử mới y cũng có tất cả bit băm bằng 1.

Bất biến tiếp tục đúng sau thao tác thêm.

Do đó, nếu x đã được thêm, truy vấn x sẽ kiểm tra đúng các vị trí h_i(x) mà thao tác insert(x) đã bật. Tất cả bit ở đó đều là 1, nên truy vấn không thể trả “chắc chắn không có”.

### Kết luận

Bloom filter chuẩn có thể trả lời sai theo hướng:

- Phần tử không có → “có thể có” (false positive).

Nhưng không thể trả lời sai theo hướng:

- Phần tử đã có → “chắc chắn không có” (false negative).

Kết luận này là một bảo đảm logic dựa trên cách cập nhật bit, không phụ thuộc vào việc tỷ lệ false positive cao hay thấp. Ngay cả khi tất cả bit đã bật và filter luôn trả “có thể có”, nó vẫn không tạo false negative.

Lưu ý: tính độc lập của các hàm băm không cần thiết cho chứng minh không false negative. Điều kiện cốt lõi là insert và query dùng cùng các vị trí, đồng thời không bit nào đã bật bị xóa. Giả định băm đều/độc lập được dùng ở phần tính xác suất false positive.

## 5. Những điều kiện cần để bảo đảm không có âm tính giả

Bất biến trên chỉ đúng khi quá trình thêm và truy vấn nhất quán, bit không bị mất và không có thao tác phá hủy thông tin. Cần giữ các điều kiện sau.

### 5.1. Thêm đủ tất cả k vị trí băm

Khi insert(x), phải bật tất cả vị trí h₁(x),...,hₖ(x). Nếu bỏ sót một vị trí, truy vấn x có thể gặp bit 0 và trả lời “chắc chắn không có”.

Lỗi thường gặp là vòng lặp insert chỉ chạy k−1 lần, dùng nhầm giới hạn, hoặc dừng sớm khi gặp một bit đã là 1. Dù bit đã bật thì vẫn có thể tiếp tục, nhưng phải chắc chắn mọi vị trí đều được xử lý.

### 5.2. Dùng cùng quy tắc băm khi insert và query

Các vị trí băm phải giống nhau ở cả hai thao tác:

- Cùng tập hàm băm và thứ tự hàm.
- Cùng seed hoặc khóa băm nếu hàm băm có tham số.
- Cùng kích thước m và phép modulo.
- Cùng cách chuẩn hóa/tuần tự hóa dữ liệu trước khi băm.
- Cùng phiên bản thuật toán và quy ước encoding.

Ví dụ, nếu lúc insert chuỗi được chuẩn hóa chữ thường nhưng lúc query lại phân biệt hoa thường, hai đầu vào có thể tạo vị trí khác nhau. Điều đó có thể gây false negative đối với cách ứng dụng định nghĩa “cùng một phần tử”.

### 5.3. Không xóa bit trong Bloom filter chuẩn

Bit có thể được nhiều phần tử dùng chung. Nếu xóa một phần tử bằng cách đặt các bit của nó về 0, ta có thể xóa luôn bit cần thiết cho phần tử khác đã được thêm.

Ví dụ A và B cùng dùng bit 4. Xóa A bằng cách đặt bit 4 về 0 sẽ làm truy vấn B thấy bit 4 bằng 0, dù B vẫn thuộc tập đã thêm.

Vì vậy, Bloom filter chuẩn chỉ hỗ trợ thêm và truy vấn. Không thể xóa an toàn bằng cách reset các bit của phần tử.

### 5.4. Không làm mất hoặc ghi đè trạng thái bit

Bit đã bật phải tiếp tục là 1 trong suốt vòng đời của filter. Các nguyên nhân làm mất bit có thể gồm:

- Ghi nhầm byte hoặc bit offset.
- Khôi phục snapshot cũ hơn thao tác insert.
- Ghi đồng thời bị mất cập nhật (lost update).
- Lỗi truyền/ghi đĩa hoặc hỏng dữ liệu.
- Khởi tạo lại mảng bit mà không nạp trạng thái đã lưu.

Nếu nhiều luồng cùng cập nhật một byte, thao tác đọc-sửa-ghi không nguyên tử có thể làm một bit vừa được bật bị ghi đè bởi bản sao cũ. Cần dùng phép OR nguyên tử, khóa hoặc cơ chế cập nhật an toàn.

### 5.5. Giữ đúng cấu hình cùng dữ liệu

Nếu filter được lưu để dùng lại, phải lưu cùng metadata như m, k, seed/phiên bản hàm băm và cách chuẩn hóa dữ liệu. Khi đọc lại, không được tạo filter mới rỗng rồi truy vấn dữ liệu cũ như thể đã khôi phục thành công.

Một filter đầy đủ bit nhưng dùng cấu hình hash khác lúc truy vấn cũng có thể báo sai “không có”. Bảo đảm không false negative phụ thuộc cả bit array lẫn quy tắc diễn giải nó.

### 5.6. Không nhầm phần tử logic với biểu diễn đầu vào

Ứng dụng cần xác định khi nào hai giá trị được coi là cùng một phần tử. Ví dụ:

- URL có thể cần chuẩn hóa scheme, host hoặc dấu slash cuối.
- Chuỗi Unicode có thể có nhiều dạng mã hóa tương đương.
- Khóa số có thể cần định dạng byte cố định thay vì chuyển chuỗi tùy ý.

Bloom filter bảo đảm cho chuỗi byte thực sự được insert. Nếu ứng dụng muốn bảo đảm cho khái niệm đã chuẩn hóa, insert và query phải cùng áp dụng một hàm canonicalization trước khi băm.

## 6. Những tình huống có thể tạo âm tính giả

Bloom filter chuẩn không tạo false negative khi dùng đúng, nhưng một hệ thống triển khai có thể phá vỡ các điều kiện trên.

| Tình huống | Vì sao có thể có false negative? | Cách phòng tránh |
|---|---|---|
| Insert thiếu một hash position | Có bit của phần tử chưa được bật | Dùng chung hàm sinh vị trí cho insert/query |
| Hash seed thay đổi sau khi lưu | Query kiểm tra các vị trí khác | Lưu seed và metadata cùng filter |
| Chuẩn hóa đầu vào khác nhau | Cùng đối tượng logic tạo byte khác | Dùng một canonicalization pipeline |
| Reset bit khi xóa | Có thể xóa bit dùng chung | Không xóa trong filter chuẩn; dùng counting Bloom filter nếu cần |
| Mất cập nhật đồng thời | Một thao tác ghi đè bit do luồng khác bật | Atomic OR hoặc đồng bộ |
| Khôi phục snapshot cũ | Các bit của insert mới không còn | Snapshot nhất quán và log/replay |
| Đọc sai phiên bản hoặc kích thước mảng | Ánh xạ chỉ số tới bit sai | Kiểm tra metadata và version |
| Hỏng bit do lưu trữ/truyền tải | Bit 1 có thể trở thành 0 | Checksum, replication, kiểm tra tính toàn vẹn |

Điều quan trọng là phân biệt **false negative do lý thuyết Bloom filter** với false negative do lỗi vận hành. Bloom filter chuẩn không có false negative trong mô hình của nó; lỗi triển khai, xóa không an toàn hoặc mất trạng thái có thể làm bảo đảm đó không còn đúng.

## 7. Xác suất dương tính giả

Giả sử:

- Mảng có m bit.
- Có k hàm băm.
- Đã thêm n phần tử.
- Mỗi lần băm chọn độc lập, đều một trong m vị trí.

Sau kn lần đặt bit, xác suất một bit cụ thể vẫn bằng 0 là:

\[
\left(1-\frac{1}{m}\right)^{kn}.
\]

Vì vậy, xác suất bit đó đã được bật là:

\[
q=1-\left(1-\frac{1}{m}\right)^{kn}
\approx 1-e^{-kn/m}.
\]

Một phần tử chưa được thêm sẽ bị false positive nếu cả k vị trí băm của nó đều đang bật. Theo mô hình độc lập, xác suất gần đúng là:

\[
p_{fp}\approx q^k
=\left(1-e^{-kn/m}\right)^k.
\]

Đây là **xác suất gần đúng** dưới giả định các lần băm phân bố đều và đủ độc lập. Nó biểu diễn xác suất một truy vấn phần tử không thuộc tập được báo “có thể có”, chứ không phải tỷ lệ phần trăm của mọi truy vấn. Các vị trí băm có thể trùng nhau; công thức là xấp xỉ chuẩn cho hiện tượng nhiều lần đặt bit đè lên cùng vị trí.

### Diễn giải

- Tăng m khi n và k giữ nguyên: nhiều bit hơn, ít va chạm hơn, false positive giảm.
- Tăng n trong khi m và k cố định: nhiều bit được bật hơn, false positive tăng.
- Tăng k ban đầu có thể giảm false positive vì kiểm tra nhiều vị trí hơn, nhưng nếu k quá lớn thì mỗi lần insert bật nhiều bit và làm mảng nhanh bão hòa.
- Có một giá trị k tối ưu cho m và n đã chọn.

## 8. Chọn số bit và số hàm băm

Với n phần tử dự kiến và tỷ lệ false positive mục tiêu p (0<p<1), kích thước bit tối ưu gần đúng là:

\[
m=-\frac{n\ln p}{(\ln 2)^2}.
\]

Số hàm băm tối ưu tương ứng:

\[
k=\frac{m}{n}\ln 2.
\]

Trong triển khai, k phải là số nguyên dương nên thường làm tròn về số nguyên gần nhất và kiểm tra lại tỷ lệ dự kiến. Có thể dùng trực tiếp công thức theo n và p:

\[
k\approx-\frac{\ln p}{\ln 2}.
\]

### Ý nghĩa của công thức

- p nhỏ hơn yêu cầu nhiều bit hơn trên mỗi phần tử.
- m/n càng lớn thì filter càng thưa, false positive càng thấp.
- k quá ít không tận dụng đủ bit; k quá nhiều làm nhiều bit bị bật và filter nhanh bão hòa.
- Công thức giả định n gần với số phần tử thực tế sẽ được thêm. Nếu số phần tử vượt dự kiến, tỷ lệ false positive tăng.

### Ví dụ tính dung lượng

Giả sử cần lưu khoảng n=10.000 phần tử và chấp nhận false positive mục tiêu p=1%=0,01.

\[
m\approx-\frac{10000\ln(0.01)}{(\ln2)^2}
\approx 95\,850\text{ bit}.
\]

Đổi sang byte:

\[
95\,850/8\approx 11\,982\text{ byte}\approx 11.7\text{ KiB}.
\]

Số hàm băm:

\[
k\approx\frac{95\,850}{10\,000}\ln2\approx 6.64,
\]

nên chọn k=7.

Đây là kích thước ước tính theo mô hình xác suất. Trong hệ thống thực tế cần cộng overhead metadata, cách lưu trữ và khoảng dự phòng nếu số phần tử có thể vượt n.

### Công thức không thay thế đo đạc

Các công thức cho tỷ lệ kỳ vọng khi giả định băm đều và độc lập. Nếu hàm băm kém, dữ liệu có cấu trúc bất thường hoặc các vị trí băm tương quan mạnh, tỷ lệ thực tế có thể khác. Hãy đo false positive trên workload đại diện và theo dõi số phần tử được thêm.

## 9. Dung lượng dự kiến và trạng thái bão hòa

Bloom filter không tự mở rộng khi số phần tử vượt dung lượng thiết kế. Mảng vẫn có m bit và thao tác insert vẫn bật k bit; không có lỗi logic, nhưng càng nhiều bit bị bật thì càng nhiều truy vấn phần tử mới nhận “có thể có”.

Tỷ lệ bit bằng 1 có thể ước lượng bằng:

\[
q\approx1-e^{-kn/m}.
\]

Khi q tiến gần 1, xác suất false positive q^k cũng tiến gần 1. Nếu mọi bit đều bằng 1, mọi truy vấn đều trả “có thể có”; bảo đảm không false negative vẫn giữ, nhưng filter gần như không còn khả năng loại trừ.

Nếu số phần tử dự kiến tăng đáng kể, có thể:

- Cấp phát filter mới lớn hơn và nạp lại các phần tử từ nguồn chính xác.
- Dùng scalable Bloom filter gồm nhiều lớp filter có dung lượng tăng dần và tỷ lệ lỗi được phân bổ.
- Chấp nhận tỷ lệ false positive cao hơn nếu chi phí kiểm tra phía sau vẫn phù hợp.

Không thể chỉ tăng kích thước mảng bit hiện có rồi giữ nguyên các bit cũ và kỳ vọng các vị trí băm cũ vẫn đúng: phép modulo m thay đổi khi m thay đổi. Muốn đổi m, phải xây lại hoặc có thiết kế phân tầng rõ ràng.

## 10. Cài đặt Bloom filter bằng Python

Ví dụ dưới đây nhận số phần tử dự kiến và tỷ lệ false positive mục tiêu. Mảng bit được lưu trong bytearray; mỗi byte chứa tám bit.

Để insert và query luôn tạo cùng vị trí, code dùng SHA-256 với tiền tố chỉ số hàm băm. Cách phân tách này tạo k luồng băm xác định khác nhau cho cùng một phần tử. Trong phân tích lý thuyết, công thức xác suất vẫn giả định các hàm băm phân bố đều và đủ độc lập; triển khai thực tế cần kiểm tra chất lượng hash trên dữ liệu thật.

~~~python
import hashlib
import math


class BloomFilter:
    def __init__(self, capacity, false_positive_rate):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        if (
            isinstance(false_positive_rate, bool)
            or not isinstance(false_positive_rate, (int, float))
            or not math.isfinite(false_positive_rate)
        ):
            raise ValueError("false_positive_rate must be finite")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate must be between 0 and 1")

        self.capacity = capacity
        self.target_rate = false_positive_rate

        ln2 = math.log(2)
        self.m = math.ceil(
            -capacity * math.log(false_positive_rate) / (ln2 ** 2)
        )
        self.k = max(1, round((self.m / capacity) * ln2))
        self.bits = bytearray((self.m + 7) // 8)

    def _positions(self, item):
        if not isinstance(item, bytes):
            raise TypeError("item must be bytes")

        for index in range(self.k):
            prefix = index.to_bytes(4, "big")
            digest = hashlib.sha256(prefix + b"\0" + item).digest()
            yield int.from_bytes(digest[:8], "big") % self.m

    def add(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            self.bits[byte_index] |= bit_mask

    def might_contain(self, item):
        for position in self._positions(item):
            byte_index = position // 8
            bit_mask = 1 << (position % 8)
            if not (self.bits[byte_index] & bit_mask):
                return False
        return True


bf = BloomFilter(capacity=10_000, false_positive_rate=0.01)
bf.add(b"apple")
bf.add(b"banana")

# Phần tử đã thêm phải luôn trả True (có thể có).
assert bf.might_contain(b"apple") is True
assert bf.might_contain(b"banana") is True

# Với phần tử chưa thêm:
# False nghĩa là chắc chắn không có.
# True nghĩa là có thể có; không thể kết luận chắc chắn.
answer = bf.might_contain(b"cherry")
if answer:
    print("Possibly present: verify in the source set")
else:
    print("Definitely not present")
~~~

### Vì sao API dùng tên might_contain?

Nếu đặt tên hàm là contains, người dùng dễ hiểu nhầm True là phần tử chắc chắn tồn tại. Tên might_contain nhấn mạnh True chỉ là kết quả có thể có. False mới là kết luận chắc chắn không có, trong điều kiện filter được dùng đúng.

### Vì sao code chỉ nhận bytes?

Hàm băm làm việc trên chuỗi byte. Lớp yêu cầu caller tự quyết định cách chuyển dữ liệu thành bytes, giúp canonicalization được thực hiện rõ ràng và giống nhau giữa insert/query.

Ví dụ với chuỗi UTF-8:

~~~python
bf.add("café".encode("utf-8"))
assert bf.might_contain("café".encode("utf-8"))
~~~

Nếu ứng dụng muốn coi chữ hoa và chữ thường là cùng một giá trị, cần chuẩn hóa trước khi encode ở cả hai nơi.

### Vì sao không có thao tác remove?

Lớp này là Bloom filter chuẩn: bit chỉ được bật, không có thao tác tắt. Thêm remove bằng cách đặt các bit về 0 sẽ phá bảo đảm không false negative đã chứng minh ở trên.

## 11. Các biến thể khi cần xóa hoặc mở rộng

### Counting Bloom filter

Counting Bloom filter thay mỗi bit bằng bộ đếm nhỏ. Khi thêm phần tử, tăng các bộ đếm ở vị trí băm; khi xóa, giảm chúng.

Cách này hỗ trợ xóa gần đúng, nhưng cần điều kiện:

- Bộ đếm không được tràn hoặc giảm xuống dưới 0.
- Chỉ xóa phần tử thực sự đã được thêm.
- Các lần thêm/xóa phải cân bằng chính xác.
- Phải giảm đúng các bộ đếm tương ứng với lần thêm đã ghi nhận; nếu nhiều hàm băm của cùng phần tử trỏ vào một vị trí, phải giữ đúng số lần đếm tại vị trí đó.

Nếu bộ đếm bị underflow hoặc xóa sai, một vị trí cần thiết có thể về 0 và tạo false negative. Counting Bloom filter có thể hỗ trợ deletion nhưng vẫn cần quản lý số đếm an toàn.

### Scalable Bloom filter

Scalable Bloom filter tạo thêm các lớp filter khi số phần tử vượt dung lượng dự kiến. Mỗi lớp có cấu hình và ngân sách false positive riêng. Khi query, kiểm tra tất cả lớp; nếu bất kỳ lớp nào trả “có thể có”, kết quả tổng là “có thể có”.

Nếu mọi lớp đều trả “chắc chắn không có”, phần tử chưa được thêm vào bất kỳ lớp nào, miễn là mỗi lớp giữ các điều kiện không false negative. Tổng false positive phụ thuộc cách phân bổ ngân sách lỗi giữa các lớp.

### Không nên tự mở rộng mảng bằng cách đổi modulo

Khi m thay đổi, vị trí hash mod m cũng thay đổi. Không thể chỉ tăng số bit rồi tiếp tục dùng các vị trí cũ như thể cấu trúc không đổi. Cần rehash toàn bộ phần tử từ nguồn chính xác hoặc dùng nhiều filter độc lập với metadata riêng.

## 12. Độ phức tạp thời gian và bộ nhớ

Gọi:

- m là số bit.
- k là số vị trí băm cho mỗi phần tử.
- n là số phần tử đã thêm.
- L là số byte của biểu diễn phần tử đầu vào.

| Thao tác | Thời gian | Ghi chú |
|---|---:|---|
| Khởi tạo | O(m) bit | Tạo mảng bit bằng 0 |
| Add | O(k·H(L)) | H(L) là chi phí một lần băm đầu vào |
| Might contain | O(k·H(L)) | Dừng sớm nếu gặp bit 0 |
| Bộ nhớ bit array | O(m) bit | Tương đương O(m/8) byte |
| Metadata | O(1) | Lưu m, k và cấu hình |

Với hash có chi phí tuyến tính theo độ dài đầu vào, H(L)=O(L); do đó add/query tốn O(kL). Nếu đầu vào có kích thước cố định, có thể xem chi phí là O(k).

Bloom filter dùng bộ nhớ O(m), không tăng theo tổng kích thước byte của các phần tử. Tuy nhiên, filter không lưu phần tử gốc và không thể liệt kê các phần tử đã thêm.

### Không nhầm dung lượng dự kiến với giới hạn cứng

capacity trong constructor dùng để tính m và k, không tự động chặn số lần add. Nếu thêm nhiều hơn capacity, filter vẫn hoạt động theo logic bit nhưng false positive tăng. Nếu cần giới hạn cứng, ứng dụng phải theo dõi số phần tử ở tầng bên ngoài và quyết định khi nào xây filter mới.

## 13. Khi nào nên dùng Bloom filter?

Bloom filter phù hợp khi:

- Tập dữ liệu lớn và bộ nhớ cho hash set chính xác quá tốn kém.
- Hệ thống có thể xử lý thêm một bước xác minh khi nhận kết quả “có thể có”.
- False positive ở mức p đã chọn có chi phí chấp nhận được.
- Tập chủ yếu được thêm; không cần xóa từng phần tử trong filter chuẩn.
- Ứng dụng cần câu trả lời phủ định đáng tin cậy để bỏ qua một lần đọc/tra cứu đắt tiền.

Không phù hợp nếu:

- Mọi câu trả lời “có” phải chính xác tuyệt đối mà không có nguồn xác minh phía sau.
- Bắt buộc liệt kê phần tử, lấy giá trị hoặc khôi phục phần tử gốc.
- Cần xóa tùy ý nhưng không thể dùng counting Bloom filter hoặc cấu trúc hỗ trợ deletion.
- Tỷ lệ false positive tăng đến mức gần như mọi truy vấn đều phải kiểm tra nguồn chính xác.
- Hệ thống không thể bảo đảm nhất quán hash configuration và bit state.

### Bloom filter và hash set

| Tiêu chí | Bloom filter | Hash set |
|---|---|---|
| Bộ nhớ | Nhỏ, cấu hình theo m và p | Lưu khóa/phần tử |
| Query phủ định | Chính xác: chắc chắn không có | Chính xác |
| Query khẳng định | Chỉ có thể có | Chắc chắn có |
| False positive | Có thể xảy ra | Không có do cấu trúc |
| False negative | Không có nếu giữ điều kiện chuẩn | Không có nếu dữ liệu và phép so sánh đúng |
| Liệt kê phần tử | Không | Có |
| Xóa | Không an toàn trong bản chuẩn | Có |
| Vai trò thường gặp | Bộ lọc trước bước tra cứu chính xác | Lưu trữ membership chính xác |

Một mẫu sử dụng phổ biến là Bloom filter đứng trước hash set hoặc cơ sở dữ liệu: nếu filter nói “chắc chắn không có”, bỏ qua lần tra cứu; nếu nói “có thể có”, kiểm tra nguồn chính xác.

## 14. Các lỗi thường gặp

1. **Hiểu “có thể có” thành “chắc chắn có”:** Bloom filter không xác nhận membership.
2. **Cho rằng false positive là false negative:** false positive là phần tử không có bị báo có thể có; false negative là phần tử đã thêm bị báo chắc chắn không có.
3. **Khẳng định không false negative mà bỏ qua điều kiện:** bảo đảm chỉ đúng nếu insert/query nhất quán và bit đã bật không bị mất.
4. **Không bật đủ k bit khi insert:** phần tử có thể bị query nhầm là chắc chắn không có.
5. **Dùng hash seed hoặc m khác giữa insert và query:** các vị trí kiểm tra không còn trùng với vị trí đã bật.
6. **Chuẩn hóa đầu vào khác nhau:** cùng một đối tượng logic có thể thành hai chuỗi byte khác nhau.
7. **Xóa bit trực tiếp để xóa phần tử:** có thể làm mất bit dùng chung với phần tử khác.
8. **Nghĩ rằng hash collision phá bảo đảm không false negative:** collision thường làm tăng false positive; bản thân collision không làm mất bit đã bật.
9. **Chọn m quá nhỏ:** filter nhanh bão hòa và tỷ lệ false positive cao.
10. **Chọn k quá lớn:** mỗi lần insert bật nhiều bit, làm filter bão hòa nhanh hơn.
11. **Không dự trù số phần tử thực tế:** vượt capacity làm false positive tăng dù filter vẫn không có false negative.
12. **Dùng công thức như bảo đảm chính xác:** công thức là xấp xỉ dựa trên mô hình băm đều và độc lập.
13. **Đổi m mà không xây lại:** phép modulo thay đổi, vị trí băm cũ không còn phù hợp.
14. **Cập nhật byte không an toàn khi nhiều luồng chạy:** lost update có thể làm bit 1 trở về 0.
15. **Khôi phục snapshot thiếu metadata:** bit array không thể diễn giải đúng nếu thiếu m, k, seed hoặc phiên bản hash.
16. **Dùng Bloom filter để lưu dữ liệu gốc:** cấu trúc chỉ lưu bit, không thể trả lại phần tử.
17. **Dùng filter khi cần xóa chính xác:** cân nhắc counting Bloom filter, Cuckoo filter hoặc một cấu trúc membership chính xác tùy yêu cầu.

## 15. Bài tập tự kiểm tra

**Câu 1.** Bloom filter chuẩn có thể trả về hai loại kết quả nào? Ý nghĩa của mỗi loại là gì?

**Câu 2.** Vì sao một phần tử chưa từng được thêm vẫn có thể nhận kết quả “có thể có”?

**Câu 3.** Phát biểu bất biến bit nào bảo đảm không có false negative?

**Câu 4.** Vì sao thêm một phần tử mới không phá bất biến của các phần tử đã thêm trước đó?

**Câu 5.** Nếu insert dùng seed A nhưng query dùng seed B, điều gì có thể xảy ra?

**Câu 6.** Vì sao không thể xóa phần tử khỏi Bloom filter chuẩn bằng cách đặt các bit của nó về 0?

**Câu 7.** Với m=1000, k=4, n tăng lên trong khi m và k không đổi, tỷ lệ false positive thay đổi theo hướng nào?

**Câu 8.** Viết công thức gần đúng của xác suất false positive theo m, n và k.

**Câu 9.** Với p=1%, công thức gần đúng cho số bit trên mỗi phần tử là bao nhiêu? Vì sao ví dụ chọn khoảng 7 hàm băm?

**Câu 10.** Nếu tất cả bit đều bằng 1, Bloom filter trả lời thế nào? Bảo đảm không false negative có còn đúng không?

**Câu 11.** Vì sao counting Bloom filter có thể hỗ trợ xóa, và điều kiện nào có thể làm việc xóa tạo false negative?

**Câu 12.** Vì sao Bloom filter thường được đặt trước một hash set hoặc cơ sở dữ liệu?

### Gợi ý đáp án

1. “Chắc chắn không có” nếu có ít nhất một bit băm bằng 0; “có thể có” nếu mọi bit băm đều bằng 1.
2. Các phần tử khác có thể đã bật trùng tất cả các bit mà phần tử đó kiểm tra.
3. Với mọi phần tử x đã thêm và mọi hàm băm i, B[h_i(x)]=1.
4. Insert chỉ đổi bit từ 0 sang 1, không reset bit cũ; các vị trí của phần tử cũ vẫn bật.
5. Query kiểm tra các vị trí khác với insert, có thể gặp bit 0 và báo sai “chắc chắn không có”.
6. Bit có thể được nhiều phần tử dùng chung; reset một bit có thể xóa bằng chứng của phần tử khác.
7. Tỷ lệ false positive tăng vì nhiều lần đặt bit làm mảng ngày càng đầy.
8. \(p_{fp}\approx(1-e^{-kn/m})^k\), theo giả định băm đều và đủ độc lập.
9. \(m/n\approx-\ln(0.01)/(\ln2)^2\approx9.6\) bit mỗi phần tử; \(k\approx(m/n)\ln2\approx6.64\), làm tròn thành 7.
10. Mọi truy vấn trả “có thể có”. Không false negative vẫn đúng, nhưng filter không còn lọc được phần tử vắng mặt.
11. Bộ đếm cho phép giảm số lần một vị trí được dùng; xóa nhầm, underflow hoặc tràn bộ đếm có thể đưa bộ đếm về 0 khi phần tử khác vẫn cần vị trí đó.
12. Filter loại bỏ nhanh phần lớn khóa chắc chắn không có; các trường hợp “có thể có” được xác minh bằng nguồn chính xác.

## Ghi nhớ

Bloom filter lưu m bit và dùng k hàm băm. Insert(x) bật tất cả bit tại các vị trí băm; query(x) trả “chắc chắn không có” nếu có ít nhất một bit bằng 0, còn nếu tất cả bit đều bằng 1 thì chỉ trả “có thể có”. Dương tính giả xảy ra khi phần tử chưa thêm tình cờ kiểm tra toàn bit đã được phần tử khác bật.

Bất biến cốt lõi là mọi phần tử đã thêm luôn có tất cả bit băm bằng 1. Vì insert chỉ bật bit và query dùng cùng hàm băm, Bloom filter chuẩn không có âm tính giả. Bảo đảm này yêu cầu không bỏ sót vị trí khi insert, giữ cùng m/k/seed/canonicalization, không xóa bit, không mất cập nhật đồng thời và không khôi phục trạng thái cũ hoặc hỏng.

Với n phần tử, tỷ lệ false positive gần đúng là \(p_{fp}\approx(1-e^{-kn/m})^k\). Kích thước và số hàm băm tối ưu gần đúng là \(m=-n\ln p/(\ln2)^2\) và \(k=(m/n)\ln2\). Vượt dung lượng làm false positive tăng nhưng không tự tạo false negative. Bloom filter phù hợp làm bộ lọc trước nguồn membership chính xác; khi cần xóa, cân nhắc counting Bloom filter và quản lý bộ đếm cẩn thận.
