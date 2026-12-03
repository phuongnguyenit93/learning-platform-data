# Phương pháp kế toán và nơi lưu khoản trả trước

Phân tích khấu hao (amortized analysis) đánh giá tổng chi phí của một chuỗi thao tác trên cấu trúc dữ liệu. Một thao tác riêng lẻ có thể rất tốn kém, nhưng nếu nó chỉ xảy ra sau nhiều thao tác rẻ, chi phí trung bình trên mỗi thao tác trong mọi chuỗi hợp lệ vẫn có thể nhỏ.

**Phương pháp kế toán (accounting method)** chứng minh điều đó bằng cách gán cho mỗi thao tác một khoản phí khấu hao. Khi phí khấu hao lớn hơn chi phí thực tế, phần dư được giữ lại thành **tín dụng trả trước** (credit). Khi một thao tác sau này tốn nhiều hơn phí được gán, nó sử dụng tín dụng đã tích lũy. Điều kiện quan trọng là số dư tín dụng không bao giờ âm ở bất kỳ thời điểm nào.

Tín dụng là công cụ ghi sổ trong chứng minh toán học, không phải tiền hay bộ nhớ vật lý mà chương trình phải cấp phát. Ta có thể ghi nhận nó trong một tài khoản chung của cấu trúc dữ liệu, hoặc gắn vào những đối tượng sẽ phát sinh chi phí trong tương lai. Bài học này giải thích cách chọn nơi lưu tín dụng và áp dụng phương pháp kế toán cho ngăn xếp, mảng động và bộ đếm nhị phân.

## 1. Chi phí thực tế và phí khấu hao

Xét một chuỗi gồm \(n\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_n).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\), đo theo mô hình đã chọn, chẳng hạn số phép ghi, số phần tử được sao chép hoặc số phép toán cơ bản.

Phương pháp kế toán gán cho thao tác thứ \(i\) một khoản phí khấu hao \(\hat c_i\). Khoản phí này có thể lớn hơn, bằng hoặc nhỏ hơn chi phí thực tế:

- Nếu \(\hat c_i>c_i\), thao tác nộp phần dư vào quỹ tín dụng.
- Nếu \(\hat c_i=c_i\), thao tác không làm thay đổi số dư.
- Nếu \(\hat c_i<c_i\), thao tác rút tín dụng để bù phần chi phí còn thiếu.

Gọi \(B_i\) là số dư tín dụng sau \(i\) thao tác. Khi đó:

\[
B_i=B_{i-1}+\hat c_i-c_i.
\]

Nếu bắt đầu với số dư \(B_0=0\), ta có:

\[
B_i=\sum_{j=1}^{i}(\hat c_j-c_j).
\]

Để cách phân bổ phí hợp lệ, cần bảo đảm:

\[
\boxed{B_i\ge0\quad\text{với mọi }i.}
\]

Điều kiện này phải đúng sau từng tiền tố của chuỗi thao tác, không chỉ đúng ở thời điểm kết thúc. Một khoản chi phí đắt ở giữa chuỗi chỉ được thanh toán bằng tín dụng đã có trước đó.

## 2. Vì sao số dư không âm chứng minh được cận khấu hao?

Từ công thức số dư:

\[
B_n=\sum_{i=1}^{n}\hat c_i-\sum_{i=1}^{n}c_i.
\]

Vì \(B_n\ge0\), suy ra:

\[
\boxed{
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\hat c_i.
}
\]

Nghĩa là tổng chi phí thực tế của mọi tiền tố không vượt tổng phí khấu hao đã thu. Nếu mỗi thao tác có phí khấu hao không quá \(K\), tức:

\[
\hat c_i\le K,
\]

thì:

\[
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\hat c_i
\le Kn.
\]

Vì vậy, tổng chi phí của \(n\) thao tác là \(O(n)\), và chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\).

Đây là bảo đảm cho toàn bộ chuỗi thao tác hợp lệ. Nó không khẳng định mọi thao tác riêng lẻ đều tốn \(O(1)\). Một thao tác có thể tốn \(\Theta(n)\), miễn là quỹ tín dụng tích lũy từ các thao tác trước đủ để thanh toán.

## 3. Tín dụng được lưu ở đâu?

Có hai cách ghi sổ phổ biến:

- **Tài khoản chung:** xem cấu trúc dữ liệu như có một quỹ tín dụng. Mỗi thao tác rẻ nộp tiền vào quỹ; thao tác đắt rút tiền từ quỹ.
- **Tín dụng gắn với đối tượng:** đặt khoản tín dụng lên phần tử, nút, bit hoặc thành phần sẽ phải chịu một chi phí cụ thể trong tương lai.

Không có quy tắc bắt buộc mọi tín dụng phải gắn vào một đối tượng riêng. Vị trí lưu nên phản ánh nguyên nhân của chi phí tương lai.

| Nơi ghi tín dụng | Khi nào phù hợp? | Ví dụ |
|---|---|---|
| Tài khoản chung của cấu trúc | Chi phí tương lai là công việc tổng thể, không gắn với một phần tử cụ thể | Sao chép toàn bộ mảng khi tăng dung lượng |
| Trên từng phần tử | Mỗi phần tử có thể gây ra một chi phí tương lai riêng | Phần tử trong ngăn xếp sẽ phải bị lấy ra |
| Trên từng bit hoặc nút | Một trạng thái cụ thể sẽ cần một thao tác trả phí khi thay đổi | Bit đang bằng 1 trong bộ đếm nhị phân |
| Trên một nhóm đối tượng | Một nhóm sẽ cùng chịu chi phí khi tái cấu trúc | Một nhóm nút được gom hoặc chia lại |

Một khoản tín dụng phải được đặt ở nơi có thể dùng để thanh toán đúng chi phí đã dự kiến. Nếu tín dụng gắn với một đối tượng bị xóa trước khi chi phí tương lai xảy ra, không thể tiếp tục tính khoản đó là quỹ sẵn có. Khi cần, phải tiêu khoản tín dụng trước khi xóa đối tượng hoặc chuyển nó về tài khoản chung.

## 4. Quy trình áp dụng phương pháp kế toán

Để xây dựng một chứng minh bằng kế toán, hãy thực hiện các bước:

1. **Chọn mô hình chi phí:** xác định thao tác cơ bản nào được tính là một đơn vị.
2. **Tìm thao tác đắt:** xác định lúc nào cấu trúc phải sao chép, dịch chuyển, mở rộng hoặc tái tổ chức.
3. **Gán phí khấu hao:** chọn một khoản phí cố định hoặc phụ thuộc loại thao tác.
4. **Xác định nơi lưu tín dụng:** dùng quỹ chung hay gắn tín dụng vào đối tượng chịu chi phí tương lai.
5. **Nêu bất biến số dư:** giải thích vì sao mỗi thao tác không thể tiêu nhiều tín dụng hơn số đang có.
6. **Kiểm tra từng tiền tố:** số dư phải không âm sau mọi thao tác.
7. **Cộng phí:** nếu mỗi thao tác nộp không quá \(K\), tổng chi phí thực tế không vượt \(Kn\).

Phần khó nhất thường là bước 4 và 5. Chỉ nói “các thao tác rẻ tích lũy đủ tiền cho thao tác đắt” là chưa phải chứng minh; cần chỉ ra khoản tín dụng nằm ở đâu và vì sao nó chưa bị dùng cho việc khác.

## 5. Ví dụ: ngăn xếp với thao tác MultiPop

Xét ngăn xếp hỗ trợ ba thao tác:

- **Push(x):** thêm phần tử \(x\) lên đỉnh.
- **Pop():** lấy một phần tử khỏi đỉnh nếu ngăn xếp không rỗng.
- **MultiPop(k):** lấy tối đa \(k\) phần tử khỏi đỉnh, dừng khi đủ \(k\) phần tử hoặc ngăn xếp rỗng.

Giả sử mỗi lần thêm hoặc lấy một phần tử tốn một đơn vị. Khi đó:

- Push có chi phí thực tế 1.
- Pop có chi phí thực tế 1 nếu ngăn xếp không rỗng.
- MultiPop(k) có chi phí thực tế bằng số phần tử thực sự bị lấy ra, tối đa \(k\).

Một lần MultiPop(n) có thể tốn \(\Theta(n)\). Tuy nhiên, mỗi phần tử chỉ có thể được đẩy vào một lần và lấy ra tối đa một lần trước khi được đẩy lại.

### Đặt tín dụng trên từng phần tử

Gán phí khấu hao:

| Thao tác | Chi phí thực tế có thể xảy ra | Phí khấu hao |
|---|---:|---:|
| Push | 1 | 2 |
| Pop | 1 hoặc 0 | 0 |
| MultiPop(k) | Tối đa \(k\) | 0 |

Khi thực hiện Push, dùng một đơn vị trả chi phí thêm phần tử và giữ lại một đơn vị tín dụng trên chính phần tử mới. Phần tử đó mang tín dụng trong thời gian nằm trong ngăn xếp.

Khi Pop hoặc MultiPop lấy phần tử ra, dùng tín dụng gắn trên phần tử đó để trả chi phí lấy nó ra. Trước khi phần tử rời khỏi cấu trúc, khoản tín dụng của nó được tiêu đúng cho thao tác này.

### Vì sao số dư không âm?

Mỗi phần tử hiện có trong ngăn xếp đều được thêm vào bằng một thao tác Push đã nộp một tín dụng. Phần tử chưa bị lấy ra vẫn giữ khoản tín dụng đó. Khi phần tử bị lấy ra, chi phí thực tế của thao tác lấy được thanh toán bằng tín dụng của chính nó.

Do đó, không có thao tác Pop hoặc MultiPop nào cần dùng tín dụng của một phần tử đã bị xóa trước đó. Quỹ không âm sau mọi tiền tố.

Nếu có \(P\) thao tác Push, tổng phí khấu hao là \(2P\), nên:

\[
\sum_i c_i\le2P\le2n
\]

với \(n\) là tổng số thao tác. Tổng chi phí của chuỗi là \(O(n)\), tức chi phí khấu hao \(O(1)\) trên mỗi thao tác.

Ví dụ này cho thấy vì sao lưu tín dụng trên đối tượng phù hợp: chính phần tử được đẩy vào sẽ phát sinh một lần chi phí khi bị lấy ra.

## 6. Ví dụ: mảng động tăng gấp đôi dung lượng

Một mảng động có dung lượng \(m\) chứa tối đa \(m\) phần tử. Khi mảng đầy và cần thêm phần tử, cấu trúc cấp phát vùng mới có dung lượng \(2m\), sao chép \(m\) phần tử cũ rồi ghi phần tử mới.

Giả sử:

- Ghi một phần tử mới tốn 1 đơn vị.
- Sao chép một phần tử cũ tốn 1 đơn vị.
- Dung lượng tăng gấp đôi mỗi khi đầy.
- Bắt đầu với dung lượng 1; trường hợp khởi tạo dung lượng 0 chỉ thêm một chi phí hằng số.

Một lần nối cuối thông thường chỉ tốn 1. Nhưng lần làm đầy mảng có thể tốn:

\[
m+1=\Theta(m)
\]

vì phải sao chép \(m\) phần tử rồi ghi phần tử mới.

Ta sẽ chứng minh mọi thao tác append có phí khấu hao 3.

### Gán phí và lưu tín dụng

Với mỗi thao tác append, thu 3 đơn vị tín dụng:

- Dùng 1 đơn vị để ghi phần tử mới.
- Giữ 2 đơn vị còn lại trong tài khoản chung của mảng.

Tín dụng ở đây được lưu trong quỹ của toàn bộ mảng, không gắn vào một phần tử cụ thể. Lý do là một phần tử cũ có thể bị sao chép qua nhiều lần tăng dung lượng; khoản tín dụng dành cho các lần sao chép cần được tích lũy chung.

Nếu append không làm mảng đầy, chi phí thực tế là 1. Sau thao tác, quỹ tăng thêm 2.

Nếu mảng đang đầy với dung lượng \(m\), trước lần append kế tiếp quỹ có ít nhất \(m\) đơn vị. Ta dùng \(m\) đơn vị này để sao chép \(m\) phần tử cũ. Phí 3 của thao tác hiện tại trả chi phí ghi phần tử mới bằng 1 và để lại 2 đơn vị trong quỹ.

### Chứng minh quỹ luôn đủ trước khi mở rộng

Ta có thể kiểm tra theo từng chu kỳ dung lượng:

- Sau khi một lần mở rộng hoàn tất, quỹ còn ít nhất 2 đơn vị.
- Để lấp đầy nửa dung lượng mới còn trống, cần thêm \(m-1\) lần append không mở rộng, mỗi lần nộp 2 đơn vị.
- Khi dung lượng \(2m\) đầy, quỹ có ít nhất \(2+2(m-1)=2m\) đơn vị.
- Vì vậy, lần mở rộng tiếp theo có đủ \(2m\) đơn vị để sao chép \(2m\) phần tử.

Ở lần mở rộng đầu tiên, dung lượng ban đầu là 1 và lần append đầu tiên đã để lại 2 đơn vị, đủ để sao chép phần tử duy nhất khi mảng đầy.

Do đó, quỹ không âm ở mọi thời điểm và luôn có đủ tín dụng để trả chi phí sao chép khi mở rộng.

### Kết luận

Mỗi lần append chỉ bị thu phí khấu hao 3, nên với \(n\) lần nối cuối:

\[
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\hat c_i
\le3n.
\]

Vì vậy, chi phí khấu hao của append là:

\[
\boxed{\hat c_{\mathrm{append}}=O(1).}
\]

Điều này không có nghĩa mọi lần append đều tốn \(O(1)\) trong trường hợp xấu nhất. Một lần mở rộng vẫn tốn \(\Theta(m)\); các lần append trước đã nộp tín dụng để thanh toán khoản sao chép đó.

## 7. Ví dụ: bộ đếm nhị phân và tín dụng trên bit 1

Xét bộ đếm nhị phân bắt đầu từ 0. Mỗi thao tác tăng giá trị bộ đếm thêm 1. Khi tăng, các bit 1 liên tiếp ở cuối được đổi thành 0, rồi bit 0 đầu tiên bên trái được đổi thành 1.

Ví dụ:

~~~text
0111  ->  1000
       4 bit thay đổi
~~~

Chi phí thực tế của một lần tăng là số bit bị lật. Một lần tăng có thể lật nhiều bit; chẳng hạn từ 0111 sang 1000 cần 4 lần đổi bit.

### Gán phí và nơi lưu tín dụng

Gán phí khấu hao bằng 2 cho mỗi thao tác tăng:

- Một đơn vị trả cho bit được đổi từ 0 thành 1.
- Một đơn vị còn lại được đặt làm tín dụng trên bit vừa trở thành 1.

Khi một bit đang bằng 1 được đổi về 0 ở lần tăng sau, dùng tín dụng của bit đó để trả chi phí lật bit. Sau khi bit về 0, tín dụng trên nó được tiêu hết.

Mỗi bit có thể được đặt thành 1 rồi được đặt lại thành 0 nhiều lần, nhưng mỗi lần chuyển 0 thành 1 đều tạo một tín dụng mới. Vì thế mỗi lần chuyển 1 thành 0 luôn có một tín dụng tương ứng để thanh toán.

### Cận tổng số lần lật

Với \(n\) thao tác tăng, mỗi thao tác nộp 2 đơn vị. Quỹ đủ trả mọi lần lật bit, nên:

\[
\text{Tổng số lần lật bit}\le2n.
\]

Do đó, chi phí khấu hao của một lần tăng bộ đếm là:

\[
\boxed{O(1).}
\]

Phân tích giả sử bộ đếm có đủ số bit để biểu diễn các giá trị trong chuỗi đang xét, không tính thao tác tràn khỏi độ rộng cố định. Nếu phải mở rộng số bit, chi phí mở rộng cần được đưa vào mô hình riêng; cách tăng dung lượng có thể được phân tích bằng chính phương pháp kế toán của mảng động.

## 8. So sánh ba cách lưu tín dụng

Ba ví dụ cho thấy vị trí lưu khoản trả trước cần gắn với cách chi phí tương lai phát sinh.

| Cấu trúc | Thao tác rẻ nộp tín dụng | Nơi lưu | Thao tác đắt dùng tín dụng |
|---|---|---|---|
| Ngăn xếp | Push | Trên phần tử mới | Pop hoặc MultiPop |
| Mảng động | Append không mở rộng hoặc append bất kỳ theo phí 3 | Tài khoản chung của mảng | Sao chép phần tử khi tăng dung lượng |
| Bộ đếm nhị phân | Đổi bit 0 thành 1 | Trên bit đang bằng 1 | Đổi bit 1 thành 0 |

Trong ngăn xếp, một phần tử chỉ cần tín dụng cho một lần lấy ra nên gắn tiền vào phần tử là tự nhiên. Trong bộ đếm nhị phân, mỗi bit 1 có thể cần trả một lần khi nó trở về 0; tín dụng đi theo trạng thái của bit. Với mảng động, các phần tử cũ có thể bị sao chép qua nhiều lần mở rộng, nên quỹ chung của cả mảng giúp phân bổ khoản trả trước linh hoạt hơn.

## 9. Chọn phí khấu hao như thế nào?

Phí khấu hao không nhất thiết phải bằng nhau cho mọi loại thao tác. Có thể gán mức phí riêng để bảo đảm các thao tác đắt có đủ tín dụng.

Một cách tìm phí:

1. Liệt kê các thao tác và chi phí thực tế của chúng.
2. Xác định thao tác nào tạo ra tín dụng và thao tác nào tiêu tín dụng.
3. Chọn mức phí sao cho mỗi lần tiêu tín dụng đều có số dư đủ lớn.
4. Kiểm tra trạng thái xấu nhất của quỹ, thường là ngay trước thao tác đắt.
5. Nếu số dư có thể âm, tăng phí của thao tác nộp tiền hoặc thay đổi nơi ghi tín dụng.
6. Chứng minh bất biến bằng quy nạp theo số thao tác.

Phí khấu hao không cần là ước lượng sát nhất cho từng thao tác. Mục tiêu là tìm một cận đủ tốt cho tổng chi phí và có chứng minh số dư không âm.

Ví dụ ngăn xếp có phí Push bằng 2, Pop và MultiPop bằng 0. Mảng động tăng gấp đôi có thể thu 3 cho mỗi append. Hai con số khác nhau vì cấu trúc và chi phí tương lai khác nhau.

## 10. Phương pháp kế toán khác gì phương pháp tổng hợp?

Phương pháp tổng hợp (aggregate method) phân tích trực tiếp tổng chi phí của \(n\) thao tác:

\[
T(n)=\sum_{i=1}^{n}c_i.
\]

Nếu chứng minh được \(T(n)\le Kn\), chi phí khấu hao trung bình là \(O(1)\). Phương pháp này không cần gán tín dụng cụ thể cho từng thao tác hoặc đối tượng.

Phương pháp kế toán thay tổng chi phí bằng tổng phí đã thu, rồi chứng minh quỹ không âm:

\[
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\hat c_i.
\]

Nó hữu ích khi ta muốn chỉ rõ thao tác nào trả trước cho thao tác nào và khoản trả trước được giữ ở đâu.

Với ngăn xếp, phương pháp tổng hợp có thể đếm rằng mỗi phần tử được Push một lần và Pop tối đa một lần. Phương pháp kế toán diễn đạt cùng ý tưởng bằng cách gắn một tín dụng lên từng phần tử khi Push.

## 11. Phương pháp kế toán và phương pháp thế năng

Phương pháp thế năng (potential method) dùng một hàm \(\Phi(D)\) mô tả trạng thái cấu trúc dữ liệu \(D\). Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa:

\[
\hat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Trong đó:

- \(c_i\) là chi phí thực tế.
- \(D_{i-1}\) là trạng thái trước thao tác.
- \(D_i\) là trạng thái sau thao tác.
- \(\Phi(D_i)\) là thế năng sau thao tác.

Cộng qua \(n\) thao tác:

\[
\sum_{i=1}^{n}\hat c_i
=
\sum_{i=1}^{n}c_i+\Phi(D_n)-\Phi(D_0).
\]

Nếu:

\[
\Phi(D_i)\ge0
\quad\text{và}\quad
\Phi(D_0)=0,
\]

thì:

\[
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\hat c_i.
\]

Có thể xem thế năng như tổng số tín dụng trong tài khoản chung. Khác biệt chủ yếu nằm ở cách trình bày:

- Kế toán thường nói rõ tín dụng được gắn vào đối tượng hoặc quỹ nào.
- Thế năng mô tả số tín dụng bằng một hàm toán học của trạng thái cấu trúc.
- Tổng hợp chỉ cần chặn tổng chi phí, không cần mô hình hóa quỹ tín dụng.

Ba phương pháp đều nhằm chứng minh cận cho chuỗi thao tác. Việc chọn cách nào phụ thuộc cấu trúc của bài toán và cách giải thích thuận tiện nhất.

## 12. Phân biệt khấu hao với trung bình và kỳ vọng

Chi phí khấu hao \(O(1)\) không có nghĩa mỗi thao tác đều có thời gian thực thi \(O(1)\), và cũng không phải là kết quả lấy trung bình trên một phân phối xác suất.

**Trung bình thực nghiệm** có thể là thời gian đo được trên một tập dữ liệu hoặc một phân phối đầu vào cụ thể.

**Kỳ vọng** là giá trị trung bình theo một mô hình xác suất đã xác định.

**Khấu hao** là cận tổng chi phí trên mọi chuỗi thao tác hợp lệ theo mô hình cấu trúc dữ liệu, không cần giả định thứ tự thao tác được chọn ngẫu nhiên.

Ví dụ mảng động tăng gấp đôi: một lần append làm đầy mảng có thể tốn \(\Theta(n)\), nhưng mọi chuỗi \(n\) lần nối cuối bắt đầu từ trạng thái rỗng chỉ có tổng chi phí \(O(n)\). Kết luận này đúng với mọi chuỗi append, kể cả chuỗi hoàn toàn xác định.

## 13. Những lỗi thường gặp khi ghi sổ tín dụng

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ nói thao tác rẻ sẽ trả cho thao tác đắt | Không chứng minh có đủ tín dụng tại thời điểm cần | Nêu số dư và bất biến không âm |
| Chỉ kiểm tra số dư cuối chuỗi | Quỹ có thể âm ở giữa chuỗi rồi được bù về sau | Kiểm tra mọi tiền tố |
| Gắn tín dụng lên đối tượng rồi xóa đối tượng | Khoản tín dụng biến mất trước khi thanh toán chi phí dự kiến | Tiêu hoặc chuyển tín dụng trước khi xóa |
| Dùng cùng một tín dụng để trả hai lần | Tổng chi phí bị tính thiếu | Mỗi khoản tín dụng chỉ được tiêu một lần |
| Bỏ qua chi phí thực tế của thao tác rẻ | Quỹ được tính dư so với thực tế | Trừ chi phí thực tế trước khi ghi phần dư |
| Cho rằng phí khấu hao phải bằng chi phí thực tế | Không tận dụng được việc trả trước hoặc trả sau | Cho phép phí lớn hơn hoặc nhỏ hơn chi phí thực tế |
| Nhầm khấu hao với kỳ vọng | Khấu hao không cần phân phối xác suất | Nêu rõ cận áp dụng cho mọi chuỗi hợp lệ |
| Không nói rõ mô hình chi phí | Một phép sao chép có thể bị tính khác nhau giữa các mô hình | Định nghĩa đơn vị chi phí trước khi chứng minh |

## 14. Quy trình tự kiểm tra một chứng minh kế toán

Trước khi kết luận một thao tác có chi phí khấu hao \(O(1)\), hãy kiểm tra:

- Phí khấu hao của từng loại thao tác đã được định nghĩa chưa?
- Chi phí thực tế của từng thao tác đã được trừ khỏi quỹ chưa?
- Khoản tín dụng dư được đặt ở tài khoản chung hay trên đối tượng nào?
- Đối tượng mang tín dụng có còn tồn tại đến lúc phát sinh chi phí không?
- Mỗi chi phí tương lai có nguồn tín dụng cụ thể để thanh toán không?
- Một khoản tín dụng có bị dùng lặp lại trong lập luận không?
- Số dư có không âm sau mọi tiền tố không?
- Tổng phí khấu hao có bị chặn bởi \(Kn\) không?

Nếu tất cả điều kiện được thỏa mãn và mỗi thao tác nộp không quá một hằng số, tổng chi phí của \(n\) thao tác được chặn bởi \(O(n)\).

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Tín dụng trả trước là bộ nhớ mà chương trình phải cấp phát. | Đây là cách ghi sổ trong chứng minh; không nhất thiết tương ứng với một vùng nhớ thực. |
| Tín dụng luôn phải lưu trên từng phần tử. | Có thể dùng tài khoản chung, trên đối tượng, bit hoặc nhóm đối tượng tùy chi phí tương lai. |
| Một thao tác có phí khấu hao nhỏ thì chi phí thực tế cũng nhỏ. | Phí khấu hao có thể thấp hơn chi phí thực tế và dùng tín dụng đã tích lũy. |
| Chỉ cần số dư không âm khi kết thúc. | Số dư phải không âm sau mọi tiền tố của chuỗi thao tác. |
| Tín dụng gắn với đối tượng vẫn dùng được sau khi đối tượng bị xóa. | Phải tiêu hoặc chuyển khoản tín dụng trước khi đối tượng biến mất. |
| Chi phí khấu hao là thời gian trung bình của một lần chạy ngẫu nhiên. | Đây là cận tổng cho chuỗi thao tác, không phải kỳ vọng xác suất. |
| Phương pháp kế toán và phương pháp thế năng hoàn toàn khác nhau. | Thế năng có thể được hiểu như tổng tín dụng trong tài khoản chung; hai cách diễn đạt liên hệ trực tiếp. |

Phương pháp kế toán biến việc phân tích một chuỗi thao tác thành bài toán quản lý tín dụng. Mỗi thao tác nộp một khoản phí khấu hao; phần dư được giữ ở nơi sẽ cần dùng cho chi phí tương lai. Nếu số dư luôn không âm, tổng chi phí thực tế không vượt tổng phí đã thu. Khi xây dựng chứng minh, hãy xác định rõ chi phí, mức phí, nơi lưu tín dụng và bất biến số dư; đó là cơ sở để kết luận cận khấu hao cho toàn bộ chuỗi thao tác.
