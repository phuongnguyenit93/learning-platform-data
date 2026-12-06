# Khử khấu hao bằng chia nhỏ công việc giữa các thao tác

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt cận khấu hao của một chuỗi thao tác với cận worst-case của từng thao tác.
- Giải thích ý tưởng khử khấu hao (deamortization): chia một công việc lớn thành các phần nhỏ và thực hiện dần qua những thao tác tiếp theo.
- Xác định lượng công việc cần hoàn tất, số thao tác có sẵn trước hạn và ngân sách xử lý mỗi thao tác.
- Thiết lập bất biến để cấu trúc dữ liệu vẫn trả lời truy vấn đúng trong khi quá trình chuyển đổi chưa hoàn tất.
- Thiết kế tăng dung lượng mảng động bằng cách sao chép từng phần.
- Phân tích thời gian, bộ nhớ phụ và điều kiện để bảo đảm worst-case.
- Nhận diện trường hợp việc chia nhỏ không đủ vì có bước nguyên tử lớn, công việc mới đến quá nhanh hoặc thiếu không gian chuyển tiếp.
- Đánh giá kỹ thuật khử khấu hao trong cấu trúc dữ liệu, I/O và hệ thống có giới hạn độ trễ.

## 1. Từ cận khấu hao đến giới hạn cho từng thao tác

Phân tích khấu hao nghiên cứu tổng chi phí của một chuỗi thao tác. Một thao tác riêng lẻ có thể tốn \(O(n)\), nhưng nếu thao tác đắt chỉ xuất hiện thưa thớt thì chi phí trung bình khấu hao trên mỗi thao tác có thể là \(O(1)\).

Ví dụ, khi mảng động đầy, thao tác append có thể phải cấp phát mảng mới và sao chép \(n\) phần tử. Nếu dung lượng tăng gấp đôi, thao tác đó có chi phí \(O(n)\). Tuy nhiên, sau lần mở rộng, cần thêm khoảng \(n\) phần tử nữa mới phải mở rộng lần tiếp theo. Tổng chi phí của một chuỗi append dài vẫn là \(O(n)\), nên chi phí khấu hao mỗi append là \(O(1)\).

Cận khấu hao không có nghĩa mọi append đều chạy trong thời gian \(O(1)\) worst-case. Một lần mở rộng vẫn có thể tạo ra độ trễ tuyến tính.

**Khử khấu hao** là bước thiết kế bổ sung: thay đổi cách thực hiện thao tác đắt để phần công việc lớn được xử lý dần qua nhiều thao tác. Mục tiêu là biến một bảo đảm trung bình trên cả chuỗi thành giới hạn thời gian cho từng thao tác, thường là worst-case \(O(1)\) hoặc \(O(\log n)\), tùy bài toán.

Có thể hình dung:

- Phân tích khấu hao trả lời: tổng công việc của nhiều thao tác bị chặn như thế nào?
- Khử khấu hao trả lời: làm sao bố trí công việc để không thao tác đơn lẻ nào phải gánh toàn bộ phần việc lớn?

Khử khấu hao thường cần thêm trạng thái, bộ nhớ tạm, quy tắc định tuyến truy cập và một chứng minh rằng công việc nền hoàn tất trước khi cần kết quả mới.

## 2. Mô hình công việc nền

Giả sử một thao tác công khai có thể kích hoạt một công việc nền gồm \(W\) đơn vị nhỏ. Mỗi thao tác tiếp theo dành ngân sách \(r\) đơn vị để xử lý công việc nền.

Nếu có ít nhất \(D\) thao tác trước thời điểm kết quả mới bắt buộc phải được dùng, điều kiện cơ bản để hoàn tất là:

\[
rD\geq W.
\]

Vì số đơn vị công việc thường là số nguyên, có thể chọn:

\[
r=\left\lceil\frac{W}{D}\right\rceil.
\]

Khi \(W=\Theta(n)\) và \(D=\Theta(n)\), ngân sách \(r\) có thể là hằng số. Khi đó, mỗi thao tác chỉ xử lý một lượng công việc nền cố định.

Ví dụ, một lần mở rộng mảng dung lượng \(C\) cần sao chép \(C\) phần tử. Sau khi mở rộng từ \(C\) lên \(2C\), mảng có thêm \(C\) vị trí trống. Nếu mỗi thao tác append xử lý một phần tử cũ, thì \(C\) lần append tiếp theo đủ để hoàn thành việc sao chép.

Điều kiện \(rD\geq W\) là điều kiện lập lịch cho một công việc có hạn hoàn thành rõ ràng. Nếu nhiều công việc có thể chồng lấn, cần kiểm soát tổng lượng công việc đang chờ và các hạn hoàn thành của chúng; chỉ biết tốc độ xử lý trung bình không đủ để bảo đảm mọi deadline.

## 3. Đơn vị công việc phải có chi phí bị chặn

Chia một thao tác lớn thành các phần nhỏ chỉ hữu ích khi mỗi phần có chi phí được giới hạn.

Ví dụ:

- Sao chép một phần tử có kích thước cố định thường là một đơn vị công việc \(O(1)\).
- Đọc một khối cố định gồm \(B\) byte có thể được xem là một đơn vị I/O nếu hệ thống bảo đảm chi phí của một lần đọc khối.
- Di chuyển một bản ghi có kích thước thay đổi không giới hạn không phải đơn vị \(O(1)\) nếu không có giới hạn kích thước.
- Chuyển toàn bộ một bucket hash có thể vẫn tốn \(O(n)\) nếu bucket chứa \(n\) phần tử.

Do đó, cần chia nhỏ đến mức mỗi đơn vị không có một trường hợp xấu nhất ẩn. Nếu một bước nền có thể xử lý lượng dữ liệu không giới hạn, ngân sách cố định cho mỗi thao tác không còn bảo đảm thời gian worst-case.

Một thiết kế thường cần xác định:

1. Công việc nền gồm những đơn vị nào.
2. Mỗi đơn vị tốn tối đa bao nhiêu thời gian.
3. Có thể tạm dừng giữa hai đơn vị ở đâu.
4. Cần bao nhiêu đơn vị để hoàn tất.
5. Kết quả trung gian được lưu và truy cập như thế nào.

## 4. Lập lịch và kiểm soát phần việc còn lại

Gọi \(Q_t\) là số đơn vị công việc còn chờ sau thao tác thứ \(t\). Gọi \(a_t\) là lượng công việc mới được tạo ra ở thao tác đó và \(r\) là ngân sách xử lý.

Một mô hình hàng đợi đơn giản là:

\[
Q_{t+1}=\max(0,Q_t+a_t-r).
\]

Nếu lượng việc đến luôn không vượt ngân sách xử lý, hàng đợi không tăng. Trong các bài toán có công việc lớn được tạo ra theo đợt, \(a_t\) có thể rất lớn ở thời điểm kích hoạt; khi đó, phải chứng minh rằng có đủ thao tác phục vụ trước hạn hoàn thành.

Với một lần xây dựng lại có \(W\) đơn vị và hạn \(D\) thao tác, ta có thể bắt đầu với \(Q_0=W\), xử lý tối đa \(r\) đơn vị sau mỗi thao tác. Sau \(j\) thao tác:

\[
Q_j=\max(0,W-jr).
\]

Nếu \(rD\geq W\), công việc hoàn tất không muộn hơn thao tác thứ \(D\).

Với nhiều công việc có deadline khác nhau, phải xét lịch đến và hạn của từng công việc. Một điều kiện đủ trực quan là trong mọi khoảng thời gian cần xét, tổng công việc phải hoàn thành trong khoảng đó không vượt quá tổng ngân sách phục vụ có sẵn. Nếu công việc mới đến theo những đợt lớn, một tốc độ trung bình dài hạn có thể che giấu backlog vượt hạn trong một khoảng ngắn.

## 5. Duy trì tính đúng đắn khi công việc chưa hoàn tất

Khó khăn chính của khử khấu hao không chỉ là chia thời gian. Cấu trúc dữ liệu phải tiếp tục trả lời truy vấn đúng trong suốt giai đoạn chuyển tiếp.

Một thiết kế thường dùng hai phiên bản:

- Phiên bản cũ vẫn giữ phần dữ liệu chưa chuyển.
- Phiên bản mới nhận phần dữ liệu đã chuyển và các phần tử mới.
- Một con trỏ hoặc trạng thái tiến độ xác định phần nào đang ở phiên bản nào.
- Mỗi thao tác công khai định tuyến truy cập đến đúng nơi chứa dữ liệu hiện tại.
- Khi toàn bộ dữ liệu cũ đã chuyển, phiên bản mới trở thành phiên bản chính và phiên bản cũ được giải phóng.

Cần chứng minh một bất biến về quyền sở hữu dữ liệu: tại mọi thời điểm, mỗi phần tử logic có đúng một bản có thẩm quyền, hoặc nếu tạm thời có hai bản thì quy tắc đọc/ghi xác định bản nào là bản mới nhất.

Nếu một truy vấn đọc nhầm bản cũ sau khi phần tử đã được cập nhật ở bản mới, kết quả sẽ sai. Nếu một thao tác ghi không được chuyển đến đúng vùng, bước sao chép nền có thể ghi đè dữ liệu mới bằng bản cũ.

## 6. Ví dụ: mở rộng mảng động bằng sao chép từng phần

### 6.1. Vấn đề của cách mở rộng thông thường

Giả sử mảng có dung lượng \(C\) và đang chứa đủ \(C\) phần tử. Khi append thêm phần tử:

1. Cấp phát vùng nhớ mới có dung lượng \(2C\).
2. Sao chép \(C\) phần tử từ mảng cũ sang mảng mới.
3. Ghi phần tử mới.
4. Giải phóng mảng cũ.

Chi phí sao chép là \(O(C)\). Vì \(C\) tỷ lệ với kích thước hiện tại \(n\), một thao tác append có thể tốn \(O(n)\) worst-case.

Phân tích khấu hao cho thấy việc mở rộng xảy ra thưa và tổng chi phí append là tuyến tính theo số phần tử được thêm. Nhưng nếu một yêu cầu tương tác phải hoàn thành trong thời gian ngắn, độ trễ của lần append mở rộng vẫn có thể không chấp nhận được.

### 6.2. Ý tưởng mở rộng từng phần

Khi mảng cũ dung lượng \(C\) đầy, tạo mảng mới dung lượng \(2C\), nhưng không sao chép tất cả phần tử ngay lập tức.

Duy trì các trạng thái:

- **old**: mảng cũ, dung lượng \(C\).
- **new**: mảng mới, dung lượng \(2C\).
- **cursor**: chỉ số phần tử cũ tiếp theo cần sao chép.
- **size**: số phần tử logic hiện có.
- **migrating**: cho biết đang trong giai đoạn chuyển dữ liệu hay không.

Trong mỗi thao tác công khai, sao chép tối đa một phần tử cũ từ vị trí cursor sang vị trí tương ứng trong mảng mới, rồi tăng cursor. Sau đó thực hiện thao tác đọc, ghi hoặc append của người dùng theo quy tắc định tuyến.

Với hệ số tăng gấp đôi, có \(C\) phần tử cũ cần chuyển và có \(C\) vị trí mới để append trước lần mở rộng tiếp theo. Một phần tử sao chép mỗi thao tác là đủ.

### 6.3. Bất biến định tuyến truy cập

Khi đang chuyển dữ liệu, gọi \(p\) là giá trị cursor. Bất biến là:

- Các chỉ số \(0\leq i<p\) đã được sao chép; bản có thẩm quyền nằm trong mảng mới.
- Các chỉ số \(p\leq i<C\) chưa được sao chép; bản có thẩm quyền nằm trong mảng cũ.
- Các phần tử được append sau khi bắt đầu mở rộng có chỉ số \(i\geq C\); chúng nằm trong mảng mới.

Vì vậy, thao tác đọc tại chỉ số \(i\) định tuyến như sau:

\[
read(i)=
\begin{cases}
new[i], & i<p,\\
old[i], & p\leq i<C,\\
new[i], & i\geq C.
\end{cases}
\]

Điều kiện cuối chỉ áp dụng cho chỉ số hợp lệ của phần tử đã append vào mảng mới. Trước khi truy cập, vẫn phải kiểm tra \(0\leq i<size\).

Thao tác ghi dùng cùng quy tắc định tuyến. Nếu chỉ số đã chuyển, ghi vào mảng mới; nếu chưa chuyển, ghi vào mảng cũ; nếu là phần tử mới có chỉ số từ \(C\) trở lên, ghi vào mảng mới.

Điểm quan trọng là một lần ghi vào phần chưa chuyển phải cập nhật mảng cũ. Khi bộ chuyển nền đến phần tử đó, nó sẽ sao chép giá trị mới nhất sang mảng mới. Nếu phần tử đã chuyển, ghi trực tiếp vào mảng mới để không bị ghi đè bởi một bản cũ.

### 6.4. Pseudocode

~~~text
startMigration():
    old = data
    oldCapacity = capacity
    new = allocate(2 * capacity)
    cursor = 0
    migrating = true

advanceMigration():
    if not migrating:
        return

    if cursor < oldCapacity:
        new[cursor] = old[cursor]
        cursor += 1

    if cursor == oldCapacity:
        data = new
        capacity = 2 * oldCapacity
        release old
        migrating = false

append(x):
    if not migrating and size == capacity:
        startMigration()

    advanceMigration()

    if migrating:
        new[size] = x
    else:
        data[size] = x

    size += 1

read(i):
    require 0 <= i < size
    advanceMigration()

    if migrating and i < oldCapacity and i >= cursor:
        return old[i]

    if migrating:
        return new[i]

    return data[i]

write(i, x):
    require 0 <= i < size
    advanceMigration()

    if migrating and i < oldCapacity and i >= cursor:
        old[i] = x
    else if migrating:
        new[i] = x
    else:
        data[i] = x
~~~

Pseudocode mô tả mảng động hỗ trợ append, đọc và ghi theo chỉ số trong giai đoạn chuyển. Các thao tác chèn hoặc xóa ở giữa mảng cần dịch chuyển phần tử và có thể có chi phí riêng; chúng không tự động được khử khấu hao bởi cơ chế sao chép này.

### 6.5. Vì sao hoàn tất đúng hạn?

Khi bắt đầu chuyển:

- Mảng cũ có \(C\) phần tử.
- Cursor bằng 0.
- Mỗi thao tác công khai sao chép một phần tử cũ.
- Một append mới thêm đúng một phần tử vào mảng mới.
- Mảng mới có \(C\) vị trí bổ sung trước khi đạt dung lượng \(2C\).

Sau \(j\) thao tác append kể từ lúc bắt đầu chuyển, nếu mỗi thao tác đều thực hiện một bước sao chép, số phần tử cũ đã chuyển ít nhất là:

\[
\min(C,j).
\]

Sau \(C\) lần append, cursor đạt \(C\), toàn bộ phần tử cũ đã chuyển. Cùng lúc đó, số phần tử logic đạt tối đa \(2C\). Vì vậy, mảng mới sẵn sàng trước khi cần một lần mở rộng tiếp theo.

Trong thực tế, các thao tác đọc hoặc ghi cũng có thể tiến hành một bước chuyển, nên quá trình có thể hoàn tất sớm hơn. Điều kiện deadline vẫn dựa trên số thao tác tối thiểu bảo đảm xảy ra, ở đây là số append.

## 7. Bảng minh họa tiến độ chuyển mảng

Giả sử mảng cũ có dung lượng \(C=4\) và đang chứa bốn phần tử:

\[
old=[a,b,c,d].
\]

Mảng mới có dung lượng 8. Mỗi thao tác sao chép một phần tử trước khi thực hiện append.

| Thời điểm | Cursor sau sao chép | Phần tử mới được append | Vị trí dữ liệu cũ |
|---|---:|---|---|
| Bắt đầu | 0 | — | Cả 4 phần tử ở old |
| Append 1 | 1 | \(e\) | \(a\) ở new; \(b,c,d\) ở old |
| Append 2 | 2 | \(f\) | \(a,b\) ở new; \(c,d\) ở old |
| Append 3 | 3 | \(g\) | \(a,b,c\) ở new; \(d\) ở old |
| Append 4 | 4 | \(h\) | Cả 4 phần tử cũ ở new |

Sau thao tác thứ tư, mảng mới chứa đầy đủ tám phần tử logic và có thể trở thành mảng chính. Không có thao tác append nào phải sao chép cả bốn phần tử trong cùng một lần.

Ví dụ này thể hiện đồng thời hai điều:

- Công việc sao chép được phân bổ thành một đơn vị cho mỗi thao tác.
- Dữ liệu vẫn được truy cập đúng vì cursor xác định phần nào ở mảng cũ và phần nào ở mảng mới.

## 8. Phân tích chi phí worst-case của mảng tăng từng phần

Giả sử các điều kiện sau được đáp ứng:

1. Sao chép một phần tử có chi phí \(O(1)\).
2. Mỗi thao tác công khai xử lý tối đa một phần tử nền.
3. Đọc, ghi và append có chi phí định tuyến \(O(1)\).
4. Mảng mới được cấp phát mà không phải đồng bộ khởi tạo \(O(C)\) ô trong cùng thao tác.
5. Giải phóng vùng cũ không tạo một bước đồng bộ có chi phí \(O(C)\).

Khi đó, mỗi thao tác công khai thực hiện:

- Tối đa một lần sao chép nền.
- Một thao tác người dùng với số phép truy cập cố định.
- Một số phép kiểm tra trạng thái và cập nhật cursor cố định.

Do đó, thời gian worst-case của mỗi thao tác là:

\[
T_{\text{operation}}=O(1).
\]

Trong giai đoạn chuyển, bộ nhớ đồng thời gồm:

- Mảng cũ dung lượng \(C\).
- Mảng mới dung lượng \(2C\).

Tổng dung lượng là \(3C\), nên bộ nhớ vẫn là:

\[
O(C)=O(n)
\]

theo kích thước dữ liệu ở giai đoạn chuyển.

So với mở rộng đồng bộ, kỹ thuật này dùng thêm trạng thái và duy trì hai vùng lưu trữ cùng lúc. Đổi lại, phần sao chép được chia nhỏ và độ trễ từng thao tác được giới hạn.

## 9. Chi phí cấp phát và giải phóng không được bỏ qua

Pseudocode thường viết cấp phát mảng mới như một lệnh đơn. Nhưng trong một môi trường thực thi cụ thể, cấp phát có thể:

- Chỉ đặt trước vùng địa chỉ ảo với chi phí gần hằng số.
- Khởi tạo hoặc xóa toàn bộ vùng nhớ mới, tốn \(O(C)\).
- Gây lỗi do thiếu bộ nhớ.
- Kích hoạt thu gom rác hoặc đồng bộ bộ cấp phát.
- Tốn thời gian khi giải phóng vùng lớn.

Nếu cấp phát mới phải ghi số 0 vào \(2C\) ô ngay lập tức, thao tác bắt đầu chuyển vẫn có chi phí tuyến tính. Khi đó, chỉ chia nhỏ việc sao chép là chưa đủ.

Một cách xử lý là cấp phát theo các trang hoặc khối nhỏ, chỉ tạo thêm một số khối cố định mỗi thao tác. Một cách khác là dùng vùng nhớ đã được đặt trước hoặc cơ chế cấp phát lười, nếu môi trường bảo đảm chi phí tương ứng.

Tương tự, nếu giải phóng mảng cũ có chi phí tuyến tính, có thể trì hoãn giải phóng và đưa việc thu hồi bộ nhớ vào hàng đợi nền. Nhưng hàng đợi thu hồi cũng phải có ngân sách và giới hạn backlog.

Một tuyên bố worst-case chỉ đúng khi mọi thành phần chi phí của thao tác đều được tính, bao gồm cấp phát, khởi tạo, sao chép, đồng bộ và giải phóng.

## 10. Tổng quát hóa hệ số tăng dung lượng

Không nhất thiết phải tăng dung lượng gấp đôi. Giả sử dung lượng mới là:

\[
C_{\text{new}}=\alpha C,\qquad \alpha>1.
\]

Có \(C\) phần tử cũ cần sao chép. Sau khi bắt đầu chuyển, số vị trí append mới trước lần mở rộng tiếp theo là:

\[
D=(\alpha-1)C.
\]

Để hoàn tất \(C\) đơn vị sao chép trong \(D\) thao tác append, số phần tử cần chuyển mỗi thao tác ít nhất là:

\[
r\geq
\left\lceil\frac{C}{(\alpha-1)C}\right\rceil
=
\left\lceil\frac{1}{\alpha-1}\right\rceil.
\]

Ví dụ:

| Hệ số tăng \(\alpha\) | Số vị trí mới | Ngân sách sao chép tối thiểu mỗi append |
|---:|---:|---:|
| 2 | \(C\) | 1 |
| 1,5 | \(0,5C\) | 2 |
| 1,25 | \(0,25C\) | 4 |
| 3 | \(2C\) | 1 |

Hệ số tăng lớn tạo nhiều thời gian hơn để chuyển dữ liệu, nhưng dùng nhiều bộ nhớ hơn. Hệ số tăng gần 1 giảm phần dung lượng dư nhưng đòi hỏi sao chép nhiều phần tử hơn trong mỗi thao tác.

Bảng này giả định mỗi thao tác thêm đúng một phần tử và ngân sách sao chép được thực hiện trong mỗi thao tác append. Nếu API hỗ trợ append theo lô, phải tính kích thước lô vào lượng công việc và deadline.

## 11. Khử khấu hao một bảng băm khi rehash

Bảng băm thường phải xây dựng lại khi hệ số tải vượt ngưỡng. Một lần rehash có thể cần tính lại bucket cho mọi phần tử, tốn \(O(n)\).

Có thể chia việc chuyển từng phần tử sang bảng mới:

- Giữ bảng cũ và bảng mới trong thời gian chuyển.
- Mỗi thao tác công khai chuyển tối đa \(r\) phần tử từ bảng cũ.
- Tra cứu kiểm tra bảng mới trước, sau đó kiểm tra vùng chưa chuyển của bảng cũ.
- Phần tử mới có thể được thêm vào bảng mới.
- Cập nhật và xóa phải áp dụng đúng nơi chứa bản có thẩm quyền.
- Khi mọi phần tử cũ đã được chuyển, bỏ bảng cũ.

Nếu chỉ chuyển cả bucket trong một bước, bucket quá lớn vẫn có thể làm một thao tác tốn \(O(n)\). Cần chia nhỏ theo từng phần tử hoặc theo một lượng công việc có cận.

Bảo đảm thời gian còn phụ thuộc chi phí băm và xử lý va chạm. Nếu một lần chèn vào bảng mới có worst-case \(O(n)\), giới hạn số phần tử chuyển mỗi thao tác không tự động tạo ra worst-case \(O(1)\). Có thể cần giả định phân bố hash phù hợp, cấu trúc xử lý va chạm có cận thích hợp hoặc một fallback có bảo đảm.

Vì vậy, khi nói bảng băm đã được khử khấu hao, phải nêu rõ đang bảo đảm expected time hay worst-case time.

## 12. Khử khấu hao bằng xây dựng lại từng phần

Một cấu trúc dữ liệu có thể cần xây dựng lại toàn bộ để duy trì chiều cao, thứ tự hoặc chỉ số. Ví dụ, một cây tìm kiếm có thể được cân bằng lại sau một loạt cập nhật.

Một chiến lược tổng quát là:

1. Tiếp tục phục vụ truy vấn từ cấu trúc hiện tại.
2. Khởi tạo cấu trúc mới và một tiến trình xây dựng nền.
3. Chia dữ liệu đầu vào cho việc xây dựng thành các phần nhỏ.
4. Mỗi thao tác cập nhật dành một ngân sách cố định cho tiến trình nền.
5. Ghi nhận các thay đổi phát sinh trong lúc xây dựng.
6. Trước khi chuyển sang cấu trúc mới, áp dụng mọi thay đổi còn thiếu.
7. Chuyển con trỏ chính sang cấu trúc mới khi bất biến đã được bảo đảm.

Bước ghi nhận và áp dụng thay đổi là nơi dễ phát sinh lỗi. Nếu cấu trúc mới được xây từ ảnh chụp cũ, những cập nhật xảy ra trong lúc xây dựng có thể bị mất. Có thể dùng nhật ký thay đổi, cập nhật đồng thời cả hai cấu trúc hoặc cơ chế đồng bộ khác. Phần nhật ký cũng phải được xử lý với tốc độ đủ nhanh để không tăng vô hạn.

Nếu một thao tác có thể tạo ra nhiều thay đổi hơn ngân sách nền xử lý, nhật ký sẽ tăng. Do đó, cần chứng minh tốc độ xử lý nhật ký lớn hơn hoặc bằng tốc độ phát sinh trong mô hình đầu vào được cam kết.

## 13. Khi nào có thể chia nhỏ một công việc?

Một công việc có thể khử khấu hao thuận lợi khi:

- Có thể tách thành các đơn vị nhỏ độc lập hoặc có thứ tự phụ thuộc rõ ràng.
- Mỗi đơn vị có chi phí bị chặn.
- Kết quả cũ vẫn đủ dùng trong thời gian chuyển tiếp.
- Có thể định tuyến truy cập giữa dữ liệu cũ và mới.
- Có đủ thao tác hoặc thời gian trước deadline.
- Bộ nhớ tạm đủ để giữ hai phiên bản hoặc trạng thái chuyển đổi.
- Có cách xử lý cập nhật mới phát sinh trong lúc chuyển.

Một công việc khó chia nhỏ khi kết quả chỉ có ý nghĩa sau một phép biến đổi nguyên tử lớn, khi mỗi phần phụ thuộc vào toàn bộ phần còn lại, hoặc khi hệ thống không thể duy trì hai trạng thái hợp lệ trong giai đoạn chuyển.

Không phải mọi thuật toán có cận khấu hao tốt đều có thể khử khấu hao với cùng cận worst-case và cùng bộ nhớ. Có thể cần thay đổi giao diện, biểu diễn dữ liệu hoặc mô hình đồng bộ.

## 14. Phân biệt khử khấu hao với thực thi song song

Khử khấu hao và song song hóa đều có thể giảm thời gian một thao tác phải chờ, nhưng chúng giải quyết hai vấn đề khác nhau.

**Khử khấu hao** phân phối công việc qua nhiều thao tác theo thời gian. Công việc nền có thể chạy trên cùng luồng thực thi, mỗi thao tác làm một phần nhỏ.

**Song song hóa** thực hiện nhiều phần việc đồng thời bằng nhiều luồng, lõi xử lý hoặc máy tính. Nó cần phân tích đồng bộ, tranh chấp tài nguyên và chi phí giao tiếp.

Một tiến trình nền chạy trên luồng riêng có thể kết hợp cả hai kỹ thuật, nhưng vẫn phải bảo đảm:

- Công việc hoàn tất trước deadline.
- Truy vấn không đọc trạng thái chưa nhất quán.
- Các cập nhật đồng thời không bị mất.
- Tài nguyên CPU và I/O được cấp đủ.
- Chi phí đồng bộ không vượt ngân sách độ trễ.

Chạy công việc nền ở luồng khác không tự động khử được chi phí. Nếu luồng chính phải chờ kết quả hoàn tất, thao tác công khai vẫn có thể chịu độ trễ lớn.

## 15. Chọn ngân sách xử lý mỗi thao tác

Giả sử công việc có \(W(n)\) đơn vị và có ít nhất \(D(n)\) thao tác trước deadline. Một lựa chọn cơ bản là:

\[
r(n)=\left\lceil\frac{W(n)}{D(n)}\right\rceil.
\]

Để đạt giới hạn worst-case cho mỗi thao tác, cần thêm các điều kiện:

- \(r(n)\) phải bị chặn bởi một hằng số hoặc cận mong muốn.
- Chi phí mỗi đơn vị phải bị chặn.
- Phần điều khiển, định tuyến và cập nhật trạng thái phải có cận tương ứng.
- Các công việc nền đồng thời không được vượt tổng ngân sách.
- Không có bước cấp phát hoặc giải phóng lớn bị bỏ ngoài lịch.

Ví dụ, nếu \(W(n)=3n\) đơn vị và có \(D(n)=n\) thao tác, chọn \(r=3\) đơn vị mỗi thao tác. Nếu mỗi đơn vị tốn \(O(1)\), phần nền có chi phí \(O(1)\) trên mỗi thao tác.

Nếu \(W(n)=n\) nhưng chỉ có \(D(n)=\sqrt n\) thao tác, ngân sách cần thiết là \(\Theta(\sqrt n)\) đơn vị mỗi thao tác. Khi đó, kỹ thuật vẫn giảm đỉnh chi phí nhưng không đạt worst-case \(O(1)\).

## 16. Dùng potential để theo dõi tiến độ

Trong phân tích khấu hao, hàm thế năng \(\Phi\) biểu diễn phần công việc hoặc tín dụng đã tích lũy. Trong thiết kế khử khấu hao, có thể dùng một biến tương tự để biểu diễn lượng công việc nền còn lại.

Ví dụ, đặt:

\[
\Phi_t=Q_t
\]

với \(Q_t\) là số đơn vị chưa hoàn thành. Mỗi thao tác tạo thêm \(a_t\) đơn vị và xử lý tối đa \(r\) đơn vị:

\[
\Phi_{t+1}
=
\max(0,\Phi_t+a_t-r).
\]

Một bất biến hữu ích có thể là:

\[
\Phi_t\leq B_t
\]

trong đó \(B_t\) là lượng công việc tối đa còn có thể chờ mà vẫn hoàn thành trước các deadline đã biết.

Khác với việc chỉ chứng minh tổng chi phí amortized là nhỏ, thiết kế khử khấu hao phải chứng minh công việc không bị dồn lại đến một thao tác cuối cùng. Nếu \(\Phi_t\) tăng qua nhiều thao tác hoặc vượt ngân sách deadline, hệ thống có thể vẫn có cận khấu hao tốt nhưng chưa có giới hạn worst-case cho từng thao tác.

Có thể dùng token để diễn giải: mỗi thao tác dành một số token cố định cho việc nền; mỗi đơn vị nền tiêu thụ một số token cố định. Nhưng token chỉ là cách ghi sổ. Cài đặt phải thật sự thực hiện công việc theo lịch đó.

## 17. Ví dụ số về ngân sách và deadline

Một cấu trúc cần xây dựng lại \(W=1200\) bản ghi. Hệ thống bảo đảm có ít nhất \(D=300\) thao tác cập nhật trước khi cấu trúc mới phải sẵn sàng.

Ngân sách tối thiểu theo mô hình đều là:

\[
r=\left\lceil\frac{1200}{300}\right\rceil=4
\]

bản ghi mỗi thao tác.

Nếu mỗi lần chuyển một bản ghi tốn tối đa \(c\) đơn vị thời gian, chi phí nền mỗi thao tác không vượt \(4c\), cộng phần xử lý thao tác công khai và điều khiển.

Nếu chỉ chuyển 3 bản ghi mỗi thao tác, sau 300 thao tác mới chuyển được 900 bản ghi; còn 300 bản ghi chưa hoàn tất. Hệ thống sẽ phải thực hiện một đợt lớn ở deadline hoặc không thể dùng cấu trúc mới đúng hạn.

Nếu một số thao tác có thể bỏ qua phần nền, phải bù ngân sách ở các thao tác khác. Tổng ngân sách phục vụ trước deadline vẫn phải ít nhất bằng 1200 đơn vị, và mọi hạn trung gian cũng phải được tôn trọng.

## 18. Chi phí bộ nhớ và không gian chuyển tiếp

Khử khấu hao thường cần giữ đồng thời dữ liệu cũ và dữ liệu mới. Với một cấu trúc kích thước \(n\), bộ nhớ trong giai đoạn chuyển có thể tăng từ \(O(n)\) lên một hằng số lớn hơn của \(n\).

Ví dụ mảng tăng gấp đôi giữ:

- Mảng cũ kích thước \(C\).
- Mảng mới kích thước \(2C\).

Tổng dung lượng là \(3C\). Khi chuyển xong, mảng cũ được giải phóng và chỉ còn mảng mới.

Với dữ liệu lớn, hằng số bộ nhớ này có thể quan trọng hơn chi phí CPU. Nếu không đủ RAM cho hai phiên bản, có thể cần:

- Chuyển theo từng phân vùng nhỏ hơn.
- Dùng tệp tạm hoặc bộ nhớ ngoài.
- Duy trì chỉ mục gián đoạn giữa dữ liệu cũ và mới.
- Tạm giới hạn tốc độ cập nhật.
- Chọn một cấu trúc dữ liệu khác có thể cập nhật tại chỗ.

Dùng I/O ngoài có thể giảm áp lực RAM nhưng làm phát sinh chi phí đọc/ghi khối, đồng bộ và truy cập ngẫu nhiên. Các chi phí đó phải được đưa vào ngân sách nền.

## 19. Khử khấu hao trong hệ thống có giới hạn độ trễ

Trong hệ thống tương tác hoặc xử lý thời gian thực, mục tiêu thường là giới hạn thời gian đáp ứng của từng yêu cầu. Một thao tác có thời gian trung bình thấp nhưng thỉnh thoảng mất vài giây có thể không đáp ứng SLA.

Khử khấu hao giúp biến một công việc lớn thành các bước nhỏ để giới hạn độ trễ đỉnh. Tuy nhiên, cần phân biệt:

- **Thời gian CPU:** lượng xử lý cần thực hiện.
- **Độ trễ wall-clock:** thời gian từ lúc yêu cầu đến lúc có kết quả.
- **Thời gian chờ tài nguyên:** chờ khóa, I/O, bộ cấp phát hoặc tiến trình nền.
- **Deadline:** thời điểm kết quả phải sẵn sàng.

Một ngân sách 4 bản ghi mỗi thao tác chỉ giới hạn CPU nếu mỗi bản ghi có chi phí bị chặn. Nó chưa bảo đảm độ trễ wall-clock nếu mỗi thao tác phải chờ khóa hoặc I/O không có cận.

Nếu có deadline cứng, cần tính thời gian lập lịch, ưu tiên, tranh chấp tài nguyên và hành vi khi công việc nền bị chậm.

## 20. Các tình huống làm mất bảo đảm

Một thiết kế khử khấu hao có thể thất bại nếu:

- Công việc nền không thể tạm dừng ở ranh giới an toàn.
- Một đơn vị công việc riêng lẻ vẫn có chi phí lớn.
- Công việc mới đến nhanh hơn tốc độ xử lý.
- Deadline ngắn hơn số thao tác cần thiết.
- Một lần cấp phát hoặc giải phóng vẫn đồng bộ hóa toàn bộ dữ liệu.
- Truy vấn không thể xác định dữ liệu nằm ở phiên bản cũ hay mới.
- Ghi đồng thời vào hai phiên bản không được đồng bộ.
- Nhật ký cập nhật trong lúc xây dựng lại tăng nhanh hơn tốc độ phát lại.
- Bộ nhớ tạm không đủ.
- Một bước cuối cùng phải hợp nhất toàn bộ kết quả trong một lần.

Khi gặp các trường hợp này, có thể tăng ngân sách mỗi thao tác, cấp thêm bộ nhớ, kéo dài thời gian chuyển đổi, hạn chế tốc độ đầu vào hoặc chọn cấu trúc khác. Mỗi thay đổi làm thay đổi cận thời gian, bộ nhớ hoặc hợp đồng API và cần được phân tích lại.

## 21. Phân tích worst-case, amortized và expected

Ba loại cận trả lời ba câu hỏi khác nhau:

| Loại phân tích | Câu hỏi | Ý nghĩa |
|---|---|---|
| Worst-case | Một thao tác riêng lẻ có thể tốn tối đa bao nhiêu? | Bảo đảm cho mọi trạng thái đầu vào hợp lệ |
| Amortized | Tổng chi phí của mọi chuỗi thao tác dài \(m\) bị chặn ra sao? | Một thao tác đắt được bù bởi nhiều thao tác rẻ |
| Expected | Chi phí trung bình theo mô hình xác suất là bao nhiêu? | Phụ thuộc phân bố ngẫu nhiên đã nêu |

Khử khấu hao nhắm đến việc cải thiện cận worst-case của thao tác bằng cách lập lịch phần việc. Nó không tự động biến một thuật toán expected \(O(1)\) thành worst-case \(O(1)\), và cũng không loại bỏ chi phí bộ nhớ hoặc I/O.

Một cấu trúc có thể vừa có phân tích khấu hao, vừa có expected time do hashing, vừa dùng khử khấu hao cho việc rehash. Khi báo cáo, cần tách các giả định này thay vì gộp tất cả thành một cận duy nhất.

## 22. Quy trình thiết kế một cơ chế khử khấu hao

Khi gặp thao tác có chi phí đột biến, hãy làm theo các bước:

1. **Xác định thao tác đắt:** cấp phát, sao chép, rehash, cân bằng lại, thu gom hoặc ghi dữ liệu.
2. **Đo tổng công việc:** biểu diễn bằng số đơn vị nhỏ \(W(n)\).
3. **Tìm deadline:** xác định bao nhiêu thao tác hoặc bao nhiêu thời gian có sẵn trước khi kết quả mới bắt buộc được dùng.
4. **Chọn ngân sách:** tính \(r\geq\lceil W(n)/D(n)\rceil\).
5. **Chia nhỏ đơn vị:** bảo đảm chi phí mỗi đơn vị bị chặn.
6. **Thiết kế trạng thái chuyển tiếp:** con trỏ, hàng đợi, nhật ký hoặc hai phiên bản.
7. **Viết bất biến:** xác định nơi chứa bản có thẩm quyền và cách truy cập trong mọi giai đoạn.
8. **Định tuyến đọc/ghi:** bảo đảm thao tác mới không bị bản sao nền ghi đè.
9. **Chứng minh deadline:** lượng việc hoàn tất đủ trước khi cấu trúc mới cần hoạt động.
10. **Tính chi phí mọi thành phần:** cấp phát, khởi tạo, sao chép, đồng bộ, giải phóng và I/O.
11. **Tính bộ nhớ đỉnh:** bao gồm dữ liệu cũ, mới, nhật ký và hàng đợi.
12. **Phân tích trường hợp xấu:** công việc đến theo đợt, dữ liệu lệch, thao tác hủy và lỗi cấp phát.
13. **Đo thực nghiệm:** ghi độ trễ lớn nhất, backlog, số đơn vị nền và bộ nhớ trong giai đoạn chuyển.
14. **Nêu rõ hợp đồng:** xác định thao tác nào có worst-case được bảo đảm và các giả định môi trường.

## 23. Đo thực nghiệm tiến trình nền

Đo thời gian trung bình là chưa đủ. Nên thu thập:

- Số đơn vị công việc nền được xử lý mỗi thao tác.
- Số đơn vị còn chờ sau mỗi thao tác.
- Số thao tác từ lúc bắt đầu đến lúc hoàn tất chuyển đổi.
- Thời gian lớn nhất của thao tác công khai.
- Thời gian CPU riêng cho phần nền.
- Bộ nhớ đỉnh khi giữ hai phiên bản.
- Số lần đọc/ghi dữ liệu cũ và mới.
- Số lần phải chờ khóa hoặc I/O.
- Số lần tiến trình nền trễ deadline.
- Chi phí cấp phát và giải phóng.

Nên thử:

- Chuỗi thao tác chỉ có append.
- Chuỗi xen kẽ đọc, ghi và append.
- Nhiều thao tác đọc trong lúc chuyển.
- Các thao tác cập nhật vào phần đã chuyển và chưa chuyển.
- Kích thước đầu vào lớn dần.
- Môi trường thiếu bộ nhớ hoặc cấp phát chậm.
- Đầu vào theo lô nếu API cho phép.

Báo cáo p95 hoặc p99 có thể hữu ích cho SLA, nhưng không thay thế cận worst-case nếu hệ thống yêu cầu bảo đảm cứng.

## 24. Ví dụ phân tích một thiết kế không đủ ngân sách

Một bảng cần chuyển 10.000 bản ghi. Thiết kế dự định chuyển 10 bản ghi mỗi thao tác, nhưng chỉ có 500 thao tác trước khi bảng mới bắt buộc hoạt động.

Tổng năng lực xử lý là:

\[
10\cdot500=5000
\]

bản ghi, chỉ bằng một nửa công việc cần thiết. Thiết kế không thể hoàn tất đúng hạn.

Có ba hướng điều chỉnh:

- Tăng ngân sách lên ít nhất 20 bản ghi mỗi thao tác.
- Tăng số thao tác hoặc thời gian chuyển đổi trước khi cần cấu trúc mới.
- Chia công việc thành nhiều giai đoạn với cấu trúc trung gian có thể phục vụ truy vấn.

Nếu tăng ngân sách lên 20 bản ghi, chi phí nền mỗi thao tác tăng gấp đôi. Cần kiểm tra 20 bản ghi vẫn là hằng số độc lập với \(n\) hay không. Nếu số bản ghi cần chuyển mỗi thao tác tăng theo kích thước đầu vào, thiết kế không đạt worst-case \(O(1)\).

## 25. Tự kiểm tra

### Câu 1

Một thao tác có cận khấu hao \(O(1)\) có chắc chắn có worst-case \(O(1)\) không?

**Đáp án:** Không. Một thao tác riêng lẻ vẫn có thể thực hiện công việc lớn \(O(n)\), miễn tổng chi phí của cả chuỗi được phân bổ thành cận khấu hao nhỏ. Muốn có worst-case \(O(1)\), cần thay đổi lịch thực hiện hoặc cấu trúc dữ liệu để chia phần việc đắt.

### Câu 2

Một công việc nền có 900 đơn vị và có 300 thao tác trước deadline. Cần xử lý tối thiểu bao nhiêu đơn vị mỗi thao tác?

**Đáp án:** \(r=\lceil900/300\rceil=3\) đơn vị mỗi thao tác, nếu mỗi đơn vị có chi phí bị chặn và mọi thao tác đều dành đủ ngân sách.

### Câu 3

Trong mảng động đang chuyển từ dung lượng \(C\) sang \(2C\), vì sao cần cursor?

**Đáp án:** Cursor xác định ranh giới giữa phần đã sao chép sang mảng mới và phần còn nằm ở mảng cũ. Nhờ đó, đọc và ghi định tuyến đến đúng bản có thẩm quyền trong suốt quá trình chuyển.

### Câu 4

Với hệ số tăng dung lượng \(\alpha=1{,}5\), cần chuyển tối thiểu bao nhiêu phần tử cũ mỗi append?

**Đáp án:** Có \(C\) phần tử cũ cần chuyển và \(0{,}5C\) lần append trước lần mở rộng kế tiếp. Ngân sách tối thiểu là \(\lceil C/(0{,}5C)\rceil=2\) phần tử mỗi append.

### Câu 5

Vì sao chuyển mỗi bucket hash trong một bước chưa bảo đảm worst-case \(O(1)\)?

**Đáp án:** Một bucket có thể chứa số lượng phần tử lớn. Chi phí chuyển cả bucket có thể là \(O(n)\). Cần chia nhỏ theo từng phần tử hoặc theo lượng công việc có cận, đồng thời tính chi phí xử lý va chạm.

### Câu 6

Nếu mảng mới được cấp phát bằng cách khởi tạo đồng bộ toàn bộ \(2C\) ô, cơ chế sao chép từng phần có đạt worst-case \(O(1)\) cho thao tác kích hoạt không?

**Đáp án:** Không. Phần khởi tạo vẫn có chi phí \(O(C)\). Cần tính và chia nhỏ cả việc khởi tạo hoặc dùng cơ chế cấp phát có chi phí được bảo đảm phù hợp.

## Kết luận

Khử khấu hao chia một công việc lớn thành các đơn vị nhỏ, lập lịch thực hiện chúng qua nhiều thao tác và duy trì một biểu diễn hợp lệ trong suốt quá trình chuyển. Để bảo đảm worst-case cho từng thao tác, cần có đủ ngân sách trước deadline, mỗi đơn vị công việc phải có chi phí bị chặn, và các thao tác đọc/ghi phải định tuyến đúng giữa trạng thái cũ và mới. Ví dụ mảng động tăng gấp đôi cho thấy có thể chuyển một phần tử cũ trong mỗi append, hoàn tất việc sao chép trước lần mở rộng tiếp theo và giới hạn phần công việc nền ở \(O(1)\) mỗi thao tác. Bảo đảm này còn phụ thuộc chi phí cấp phát, khởi tạo, giải phóng, bộ nhớ tạm và các thao tác API được hỗ trợ.
