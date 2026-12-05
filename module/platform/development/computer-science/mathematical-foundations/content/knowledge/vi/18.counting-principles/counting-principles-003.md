# Quy tắc nhân và quá trình lựa chọn theo bước

Nhiều bài toán đếm không yêu cầu liệt kê từng kết quả. Thay vào đó, ta mô tả cách một kết quả được tạo thành qua nhiều bước: chọn một món trong thực đơn, chọn một cỡ, rồi chọn cách giao hàng; hoặc chọn ký tự đầu, ký tự tiếp theo và các ký tự còn lại để tạo một mã. Khi số lựa chọn ở mỗi bước đã được xác định, ta có thể tính tổng số kết quả bằng **quy tắc nhân**.

Quy tắc nhân là một nguyên lý nền tảng của toán rời rạc. Nó giúp đếm số chuỗi lựa chọn, cấu hình, đường đi và trường hợp có thể xảy ra mà không cần tạo danh sách đầy đủ. Trong khoa học máy tính, nguyên lý này hỗ trợ phân tích không gian trạng thái, số cấu hình đầu vào, tổ hợp tham số và số lần thực hiện của các vòng lặp lồng nhau.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS. Ta sẽ mô hình hóa một kết quả bằng chuỗi quyết định có thứ tự, xác định số phương án còn lại sau từng bước và lựa chọn cách nhân hoặc chia thành trường hợp khi các bước phụ thuộc lẫn nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phát biểu quy tắc nhân cho một quá trình gồm nhiều bước lựa chọn.
- Biểu diễn kết quả bằng một bộ có thứ tự hoặc một đường đi trong cây lựa chọn.
- Giải thích vì sao số kết quả bằng tích số phương án ở từng bước khi các điều kiện đếm phù hợp.
- Phân biệt số lựa chọn cố định ở mỗi bước với số lựa chọn phụ thuộc vào các bước trước.
- Tính số chuỗi khi được phép lặp và khi không được phép lặp.
- Kết hợp quy tắc nhân với việc chia thành các trường hợp rời nhau.
- Nhận diện khi nào cần dùng phép cộng thay vì phép nhân.
- Áp dụng nguyên lý nhân vào mật khẩu, mã, lộ trình, cấu hình và phân tích thuật toán.

## 1. Mô hình một quá trình lựa chọn theo bước

Một kết quả có thể được tạo bằng cách thực hiện một số quyết định theo thứ tự. Ví dụ, để tạo một đơn hàng, khách hàng lần lượt chọn:

1. Một loại bánh.
2. Một kích cỡ.
3. Một loại đồ uống.

Mỗi đơn hàng hoàn chỉnh tương ứng với một bộ lựa chọn:

\[
(\text{bánh},\text{kích cỡ},\text{đồ uống})
\]

Thứ tự các thành phần có ý nghĩa vì mỗi vị trí mô tả một quyết định khác nhau. Một bộ có thứ tự như vậy là cách mô hình hóa tự nhiên cho quá trình lựa chọn theo bước.

### 1.1. Tập lựa chọn ở từng bước

Giả sử:

- Bước 1 có tập lựa chọn \(A_1\).
- Bước 2 có tập lựa chọn \(A_2\).
- Tiếp tục đến bước k có tập lựa chọn \(A_k\).

Nếu mọi lựa chọn ở các bước đều có thể kết hợp tự do, một kết quả hoàn chỉnh là một phần tử của tích Descartes:

\[
A_1\times A_2\times\cdots\times A_k
\]

Mỗi phần tử có dạng:

\[
(a_1,a_2,\ldots,a_k),\qquad a_i\in A_i
\]

Ký hiệu \(|A_i|\) là số phần tử của tập lựa chọn ở bước i. Khi các bước có thể kết hợp tự do, số kết quả là:

\[
|A_1\times A_2\times\cdots\times A_k|
=|A_1|\cdot|A_2|\cdots|A_k|
\]

Đây là dạng tổng quát của quy tắc nhân.

### 1.2. Quy tắc nhân cho hai bước

**Quy tắc nhân:** Nếu một công việc được thực hiện qua hai bước, bước thứ nhất có m cách lựa chọn và với mỗi cách ở bước thứ nhất, bước thứ hai có n cách lựa chọn, thì công việc có:

\[
\boxed{m\cdot n}
\]

cách hoàn thành.

Điểm cần chú ý là bước thứ hai có n lựa chọn **cho mỗi lựa chọn đã thực hiện ở bước thứ nhất**. Không nhất thiết hai bước phải độc lập theo nghĩa xác suất; điều quan trọng là số cách hoàn thành phần còn lại đã được đếm đúng cho từng tiền tố.

### 1.3. Quy tắc nhân cho nhiều bước

Nếu một quá trình gồm k bước và tại bước i có \(m_i\) lựa chọn cho mỗi tiền tố hợp lệ, thì số kết quả hoàn chỉnh là:

\[
\boxed{m_1m_2\cdots m_k}
\]

Ví dụ, nếu có 3 cách chọn phần đầu, 4 cách chọn phần giữa và 2 cách chọn phần cuối, số kết quả hoàn chỉnh là:

\[
3\cdot4\cdot2=24
\]

Không cần liệt kê cả 24 kết quả.

### 1.4. Vì sao phải xác định thứ tự?

Một chuỗi lựa chọn thường phân biệt vị trí của từng quyết định. Ví dụ, mã gồm hai chữ số 2 và 7 có thể là 27 hoặc 72. Nếu hai vị trí có vai trò khác nhau, hai chuỗi là hai kết quả khác nhau.

Khi bài toán chỉ quan tâm một tập lựa chọn mà không quan tâm thứ tự, mô hình bộ có thứ tự có thể đếm thừa. Trước khi nhân, hãy xác định chính xác điều gì được xem là một kết quả riêng biệt.

## 2. Minh họa bằng cây lựa chọn

Cây lựa chọn biểu diễn các quyết định theo từng tầng:

- Gốc là trạng thái ban đầu.
- Mỗi cạnh biểu diễn một lựa chọn ở bước tiếp theo.
- Mỗi đường đi từ gốc đến lá biểu diễn một kết quả hoàn chỉnh.

Ví dụ, chọn một loại bánh trong 2 loại A, B rồi chọn một đồ uống trong 3 loại X, Y, Z:

~~~mermaid
flowchart TD
    S["Bắt đầu"] --> A["Bánh A"]
    S --> B["Bánh B"]
    A --> AX["Đồ uống X"]
    A --> AY["Đồ uống Y"]
    A --> AZ["Đồ uống Z"]
    B --> BX["Đồ uống X"]
    B --> BY["Đồ uống Y"]
    B --> BZ["Đồ uống Z"]
~~~

Mỗi nhánh ở bước đầu có 3 lựa chọn tiếp theo. Có 2 nhánh đầu, mỗi nhánh dẫn đến 3 kết quả:

\[
2\cdot3=6
\]

Các kết quả là:

\[
(A,X),(A,Y),(A,Z),(B,X),(B,Y),(B,Z)
\]

### 2.1. Đếm số lá theo số nhánh

Nếu mỗi nút ở tầng đầu có m nhánh và mỗi nút ở tầng tiếp theo có n nhánh, số lá là \(mn\). Với k tầng, nếu mỗi nút ở tầng i có \(m_i\) nhánh, số lá là tích các số nhánh:

\[
m_1m_2\cdots m_k
\]

Đây chính là quy tắc nhân được nhìn dưới dạng cấu trúc cây.

### 2.2. Khi cây không đều

Không phải cây lựa chọn nào cũng có cùng số nhánh ở mỗi nút. Nếu một lựa chọn ở bước đầu dẫn đến 2 phương án tiếp theo, còn lựa chọn khác dẫn đến 5 phương án, tổng số kết quả là:

\[
2+5=7
\]

Trong trường hợp này, ta cộng số lá của các nhánh đầu tiên vì các nhánh đó là những trường hợp loại trừ nhau. Quy tắc nhân được áp dụng bên trong từng nhánh; quy tắc cộng kết hợp các nhánh.

Ví dụ tổng quát, nếu bước đầu có các lựa chọn \(a_1,\ldots,a_m\), và sau lựa chọn \(a_i\) có \(r_i\) cách hoàn thành, thì:

\[
N=r_1+r_2+\cdots+r_m
\]

Nếu mỗi nhánh có cùng r cách hoàn thành, công thức rút gọn thành \(mr\).

## 3. Ví dụ cơ bản về quy tắc nhân

### 3.1. Chọn một bộ sản phẩm

Một cửa hàng cho phép khách hàng chọn:

- 3 kiểu áo.
- 4 màu.
- 2 kiểu in.

Giả sử mọi kiểu áo đều có đủ 4 màu và 2 kiểu in. Một sản phẩm tùy chỉnh được xác định bởi bộ ba (kiểu áo, màu, kiểu in). Số sản phẩm có thể tạo là:

\[
3\cdot4\cdot2=24
\]

Điều kiện “mọi kiểu đều có đủ lựa chọn” quan trọng: nếu một kiểu áo không có một màu nhất định, không thể dùng trực tiếp tích 3 × 4 × 2.

### 3.2. Lựa chọn thực đơn

Một bữa ăn gồm một món khai vị, một món chính và một món tráng miệng. Thực đơn có 5 món khai vị, 6 món chính và 3 món tráng miệng. Nếu mọi tổ hợp đều được phục vụ, số bữa ăn khác nhau là:

\[
5\cdot6\cdot3=90
\]

Nếu có một số món chính không đi kèm được với một món khai vị cụ thể, cần đếm các cặp hợp lệ trước hoặc chia trường hợp.

### 3.3. Tạo mã gồm các chữ số

Một mã có 4 vị trí, mỗi vị trí được phép là một chữ số từ 0 đến 9 và chữ số có thể lặp lại. Mỗi vị trí có 10 lựa chọn, nên số mã là:

\[
10\cdot10\cdot10\cdot10=10^4=10000
\]

Mã có thể bắt đầu bằng 0 vì đây là mã định danh, không phải số nguyên cần biểu diễn theo dạng thập phân chuẩn.

Nếu quy định chữ số đầu tiên không được bằng 0, số cách ở vị trí đầu là 9, còn ba vị trí sau vẫn có 10 lựa chọn:

\[
9\cdot10^3=9000
\]

### 3.4. Tạo chuỗi ký tự

Một chuỗi độ dài k dùng bảng chữ cái gồm q ký tự. Nếu mỗi vị trí có thể dùng bất kỳ ký tự nào và được phép lặp, số chuỗi là:

\[
\boxed{q^k}
\]

Ví dụ, chuỗi nhị phân độ dài 8 có:

\[
2^8=256
\]

khả năng. Mỗi vị trí chọn 0 hoặc 1.

### 3.5. Chọn lộ trình qua các chặng

Một hành trình có ba chặng nối tiếp:

- Chặng đầu có 2 tuyến.
- Chặng thứ hai có 4 tuyến cho mỗi tuyến đã chọn ở chặng đầu.
- Chặng cuối có 3 tuyến cho mỗi cặp tuyến trước đó.

Nếu mọi kết hợp đều hợp lệ, số hành trình là:

\[
2\cdot4\cdot3=24
\]

Mỗi hành trình là một chuỗi ba tuyến theo thứ tự. Nếu chặng sau phụ thuộc vào điểm đến của chặng trước và số tuyến thay đổi, cần xét số tuyến còn lại ở từng nhánh.

## 4. Lựa chọn có lặp và không lặp

Một yếu tố quan trọng là lựa chọn đã dùng có được phép xuất hiện lại ở bước sau hay không.

### 4.1. Được phép lặp

Giả sử tạo một chuỗi gồm k vị trí từ một tập có q ký hiệu. Nếu mỗi ký hiệu có thể dùng lại ở mọi vị trí, mỗi bước đều có q lựa chọn:

\[
N=\underbrace{q\cdot q\cdots q}_{k\text{ thừa số}}=q^k
\]

Ví dụ, mã PIN 6 chữ số cho phép lặp có:

\[
10^6=1000000
\]

khả năng.

### 4.2. Không được phép lặp

Nếu không được dùng lại ký hiệu đã chọn, số lựa chọn giảm sau mỗi bước. Với q ký hiệu khác nhau và chuỗi có k vị trí, trong đó \(k\leq q\):

\[
N=q(q-1)(q-2)\cdots(q-k+1)
\]

Ví dụ, chọn và sắp thứ tự 3 chữ số khác nhau từ 10 chữ số:

\[
10\cdot9\cdot8=720
\]

Ở vị trí đầu có 10 lựa chọn; sau khi chọn một chữ số, vị trí thứ hai còn 9; vị trí thứ ba còn 8.

### 4.3. Ví dụ mã không lặp và có chữ số đầu khác 0

Tạo mã gồm 4 chữ số khác nhau, chữ số đầu không được là 0:

- Vị trí đầu có 9 lựa chọn (1 đến 9).
- Vị trí thứ hai còn 9 lựa chọn, vì có thể dùng 0 nhưng không được dùng lại chữ số đầu.
- Vị trí thứ ba còn 8 lựa chọn.
- Vị trí thứ tư còn 7 lựa chọn.

Số mã là:

\[
9\cdot9\cdot8\cdot7=4536
\]

Không nên lấy \(9\cdot8\cdot7\cdot6\), vì chữ số 0 vẫn có thể xuất hiện ở ba vị trí sau.

### 4.4. Số lượng lựa chọn không nhất thiết giảm đều

Khi có ràng buộc khác nhau ở từng bước, số lựa chọn có thể thay đổi theo vị trí và tiền tố đã chọn. Ví dụ:

- Vị trí đầu chỉ cho phép chữ số 1 đến 9.
- Vị trí thứ hai có thể dùng 0 đến 9 nhưng khác vị trí đầu.
- Vị trí thứ ba phải là số chẵn và chưa xuất hiện.

Không thể lấy một số cố định cho mọi vị trí nếu tập lựa chọn thay đổi. Hãy đếm đúng số lựa chọn ở từng bước, hoặc chia theo các trường hợp của tiền tố đã chọn.

### 4.5. Khi k lớn hơn q

Nếu không được phép lặp và cần chọn k vị trí từ q ký hiệu, nhưng \(k>q\), không tồn tại chuỗi hợp lệ:

\[
N=0
\]

Đây là trường hợp cần kiểm tra trước khi áp dụng công thức tích. Một bước không còn lựa chọn làm mọi tiền tố dẫn đến bước đó không thể tạo kết quả hoàn chỉnh.

## 5. Khi số lựa chọn phụ thuộc vào quyết định trước

Quy tắc nhân không yêu cầu các bước độc lập. Ta có thể nhân số cách hoàn thành còn lại cho từng tiền tố, miễn là đếm đúng số nhánh ở mỗi bước.

### 5.1. Số nhánh bằng nhau cho mọi tiền tố

Giả sử bước đầu có 4 lựa chọn. Sau mỗi lựa chọn, bước thứ hai luôn có 3 lựa chọn hợp lệ; sau mỗi cặp lựa chọn, bước cuối luôn có 2 lựa chọn. Khi đó:

\[
N=4\cdot3\cdot2=24
\]

Việc tập lựa chọn cụ thể ở bước sau thay đổi theo lựa chọn trước không làm hỏng quy tắc nhân, miễn là số lượng luôn là 3 rồi 2.

### 5.2. Số nhánh khác nhau theo lựa chọn trước

Một người chọn điểm xuất phát:

- Chọn A có 2 tuyến hợp lệ tiếp theo.
- Chọn B có 5 tuyến hợp lệ tiếp theo.
- Chọn C có 3 tuyến hợp lệ tiếp theo.

Mỗi tuyến tiếp theo đã xác định một hành trình hoàn chỉnh. Các trường hợp A, B, C loại trừ nhau, nên tổng số hành trình là:

\[
2+5+3=10
\]

Ở đây, không có một số nhánh giống nhau để nhân với số lựa chọn ban đầu. Ta cộng số kết quả ở các nhánh rời nhau.

### 5.3. Kết hợp cộng và nhân

Giả sử một mã bắt đầu bằng:

- Chữ A hoặc B: có 2 lựa chọn đầu, mỗi lựa chọn cho phép 3 ký tự thứ hai và 4 ký tự thứ ba.
- Chữ C: có 1 lựa chọn đầu, cho phép 5 ký tự thứ hai và 2 ký tự thứ ba.

Nhánh A/B có:

\[
2\cdot3\cdot4=24
\]

kết quả. Nhánh C có:

\[
1\cdot5\cdot2=10
\]

kết quả. Vì ký tự đầu không thể vừa thuộc nhánh A/B vừa là C, hai nhánh rời nhau. Tổng số mã là:

\[
24+10=34
\]

Quy tắc nhân đếm các bước bên trong mỗi nhánh; quy tắc cộng ghép các nhánh không giao nhau.

### 5.4. Công thức tổng quát theo tiền tố

Gọi P là tập các tiền tố hợp lệ sau một số bước đầu. Với mỗi tiền tố p, gọi \(C(p)\) là số cách hoàn thành các bước còn lại sau p. Khi đó:

\[
\boxed{N=\sum_{p\in P}C(p)}
\]

Nếu mọi tiền tố có cùng số cách hoàn thành c, ta có:

\[
N=|P|\cdot c
\]

Đây là cách phát biểu tổng quát giúp nhận ra khi nào được nhân trực tiếp và khi nào phải cộng các số lượng khác nhau.

## 6. Vì sao quy tắc nhân đúng?

Ta có thể chứng minh quy tắc nhân bằng cách chia tập kết quả thành các nhóm rời nhau.

Giả sử bước đầu có m lựa chọn:

\[
a_1,a_2,\ldots,a_m
\]

Với mỗi lựa chọn \(a_i\), bước thứ hai có đúng n cách hoàn thành:

\[
b_{i,1},b_{i,2},\ldots,b_{i,n}
\]

Các kết quả hoàn chỉnh bắt đầu bằng \(a_i\) tạo thành nhóm thứ i. Mỗi nhóm có n kết quả. Hai nhóm khác nhau không giao nhau vì kết quả của chúng có lựa chọn đầu tiên khác nhau.

Do có m nhóm rời nhau, mỗi nhóm chứa n kết quả, tổng số kết quả là:

\[
\underbrace{n+n+\cdots+n}_{m\text{ nhóm}}=mn
\]

Vậy quy tắc nhân được suy ra từ quy tắc cộng cho các tập rời nhau.

### 6.1. Chứng minh cho nhiều bước bằng quy nạp

Với một bước, số kết quả là \(m_1\), đúng bằng tích có một thừa số.

Giả sử với k bước, số chuỗi lựa chọn là:

\[
N_k=m_1m_2\cdots m_k
\]

Nếu ở mỗi chuỗi k bước có đúng \(m_{k+1}\) cách chọn bước tiếp theo, mỗi chuỗi cũ tạo ra \(m_{k+1}\) chuỗi mới. Do đó:

\[
N_{k+1}=N_km_{k+1}
\]

Thay giả thiết quy nạp:

\[
N_{k+1}=m_1m_2\cdots m_km_{k+1}
\]

Vậy công thức đúng cho k+1 bước. Theo nguyên lý quy nạp, công thức tích đúng cho mọi số bước hữu hạn khi số nhánh ở từng bước được xác định như giả thiết.

### 6.2. Điều kiện để phép nhân không đếm sai

Trước khi dùng \(m_1m_2\cdots m_k\), hãy xác minh:

- Mỗi kết quả hoàn chỉnh xác định duy nhất một chuỗi lựa chọn theo thứ tự đã chọn.
- Mỗi chuỗi lựa chọn hợp lệ tạo ra đúng một kết quả được đếm.
- Số lựa chọn ở bước tiếp theo được tính cho mỗi tiền tố hợp lệ.
- Không bỏ sót ràng buộc làm thay đổi số nhánh.

Nếu một kết quả có thể được tạo bởi nhiều chuỗi khác nhau, hoặc một chuỗi bị tính nhiều lần, tích số nhánh có thể không bằng số kết quả cần đếm.

## 7. Ứng dụng trong khoa học máy tính

### 7.1. Không gian cấu hình

Một chương trình có ba tham số cấu hình:

- Chế độ chạy có 3 lựa chọn.
- Mức ghi log có 4 lựa chọn.
- Giao diện có 2 lựa chọn.

Nếu mọi tổ hợp đều hợp lệ, số cấu hình là:

\[
3\cdot4\cdot2=24
\]

Nếu cần kiểm thử tất cả cấu hình, con số 24 là kích thước không gian kiểm thử. Nếu thêm một tham số có 5 lựa chọn, số cấu hình tăng thành:

\[
3\cdot4\cdot2\cdot5=120
\]

Số lượng tổ hợp tăng theo tích các số lựa chọn; vì vậy cấu hình có nhiều tham số có thể nhanh chóng tạo ra không gian kiểm thử lớn.

### 7.2. Đếm chuỗi bit

Một chuỗi bit độ dài n có n vị trí, mỗi vị trí có hai lựa chọn 0 hoặc 1. Vì các vị trí được chọn độc lập về mặt tổ hợp và được phép lặp:

\[
2\cdot2\cdots2=2^n
\]

Ví dụ, có \(2^{10}=1024\) chuỗi bit độ dài 10.

Nếu cố định chính xác một số vị trí, các vị trí còn lại vẫn có hai lựa chọn. Ví dụ, chuỗi 8 bit có bit đầu bằng 1 và bit cuối bằng 0 có:

\[
1\cdot2^6\cdot1=64
\]

chuỗi.

### 7.3. Không gian đầu vào của kiểm thử

Giả sử một hàm nhận:

- Một giá trị trạng thái có 4 khả năng.
- Một cờ Boolean có 2 khả năng.
- Một mức ưu tiên có 3 khả năng.

Số bộ đầu vào rời rạc là:

\[
4\cdot2\cdot3=24
\]

Nếu muốn kiểm thử vét cạn, có thể cần chạy hàm trên 24 bộ đầu vào. Trong thực tế, dữ liệu có thể có thêm miền giá trị lớn hoặc ràng buộc giữa trường; khi đó phải mô hình hóa chính xác các bộ hợp lệ.

### 7.4. Phân tích vòng lặp lồng nhau

Quy tắc nhân cũng giải thích số lần thực hiện của các vòng lặp lồng nhau. Nếu vòng ngoài có n giá trị và với mỗi giá trị, vòng trong có m giá trị, thân trong chạy:

\[
n\cdot m
\]

lần.

Ví dụ:

~~~text
for row = 0 to rows - 1:
    for col = 0 to cols - 1:
        visit(row, col)
~~~

Nếu có R hàng và C cột, hàm visit được gọi \(R\cdot C\) lần. Khi R = C = n, số lần gọi là \(n^2\).

Nếu số lần lặp bên trong phụ thuộc vào giá trị của row, cần cộng số lượt theo từng hàng thay vì lấy một tích cố định.

### 7.5. Tổ hợp lựa chọn trong giao thức

Một gói tin có thể được mô tả bởi các trường:

- Phiên bản giao thức: 2 giá trị.
- Loại thông điệp: 5 giá trị.
- Cờ trạng thái: 4 tổ hợp.

Nếu mọi bộ trường đều hợp lệ, số cấu hình tiêu đề là:

\[
2\cdot5\cdot4=40
\]

Nếu một loại thông điệp chỉ cho phép một số cờ nhất định, phải đếm số bộ hợp lệ theo từng loại rồi cộng các trường hợp. Không nên nhân số miền trường khi có ràng buộc chéo.

### 7.6. Ước lượng số nhánh trong quy trình

Một quy trình có 3 quyết định liên tiếp, lần lượt có 2, 3 và 4 lựa chọn. Nếu mọi nhánh đều đi đến bước tiếp theo:

\[
2\cdot3\cdot4=24
\]

đường đi hoàn chỉnh. Đây là số trường hợp có thể cần xem xét khi kiểm tra mọi đường đi trong một mô hình đơn giản. Nếu một số lựa chọn kết thúc sớm hoặc có nhánh không hợp lệ, cần đếm số lá thực tế trong cây.

## 8. Phân biệt quy tắc nhân với quy tắc cộng

Hai nguyên lý thường được sử dụng cùng nhau nhưng giải quyết hai cấu trúc khác nhau:

- **Quy tắc nhân:** thực hiện lần lượt nhiều bước để tạo một kết quả hoàn chỉnh.
- **Quy tắc cộng:** chọn một trong các trường hợp rời nhau để tạo kết quả.

### 8.1. Chọn một trong hai loại hoạt động

Một người có thể chọn một hoạt động:

- 4 buổi chiếu phim; hoặc
- 3 buổi hòa nhạc.

Nếu không có buổi nào thuộc cả hai nhóm, số lựa chọn là:

\[
4+3=7
\]

Đây là quy tắc cộng vì người đó chọn một hoạt động thuộc nhóm phim hoặc nhóm hòa nhạc.

### 8.2. Chọn một bộ gồm hai thành phần

Một người chọn một buổi chiếu phim trong 4 buổi và một chỗ ngồi trong 5 khu vực. Nếu mọi khu vực đều dùng được cho mọi buổi, số cặp (buổi, khu vực) là:

\[
4\cdot5=20
\]

Đây là quy tắc nhân vì một kết quả cần hoàn thành cả hai quyết định.

### 8.3. Dấu hiệu nhận biết

Hãy tự hỏi:

- “Chọn A **hoặc** chọn B” và hai nhóm rời nhau: thường dùng phép cộng.
- “Chọn A **rồi** chọn B” để tạo một bộ hoàn chỉnh: thường dùng phép nhân.

Từ “và” hoặc “hoặc” trong câu chữ chỉ là gợi ý. Cần xác định cấu trúc kết quả và tính rời nhau của các trường hợp trước khi chọn phép toán.

### 8.4. Khi các trường hợp không rời nhau

Nếu hai nhóm trường hợp có phần giao, cộng số lượng của chúng sẽ đếm phần giao hai lần. Khi đó cần loại phần giao:

\[
|A\cup B|=|A|+|B|-|A\cap B|
\]

Đây là nguyên lý bao hàm – loại trừ cho hai tập. Với nhiều nhóm, cần mở rộng công thức hoặc phân hoạch thành các trường hợp rời nhau trước khi cộng.

## 9. Những lỗi thường gặp

**Nhân các số lượng mà không kiểm tra ràng buộc.** Nếu không phải mọi lựa chọn ở bước sau đều hợp lệ với lựa chọn trước, tích đơn giản có thể đếm thừa.

**Coi số lựa chọn ở bước sau luôn cố định.** Khi số nhánh thay đổi theo tiền tố, phải cộng số cách hoàn thành của từng nhánh hoặc phân nhóm các tiền tố có cùng số nhánh.

**Nhầm quy tắc nhân với quy tắc cộng.** Nhiều bước cùng tạo một kết quả thường dẫn đến tích; các trường hợp thay thế và rời nhau thường dẫn đến tổng.

**Đếm thứ tự không đúng yêu cầu.** Mã 27 và 72 là hai chuỗi khác nhau nếu vị trí có ý nghĩa. Nhưng nếu bài toán chỉ yêu cầu chọn tập {2, 7}, hai thứ tự không tạo hai kết quả khác nhau.

**Quên điều kiện có lặp hay không.** Nếu được lặp, số lựa chọn có thể giữ nguyên qua các vị trí. Nếu không được lặp, số lựa chọn thường giảm sau mỗi bước.

**Cấm chữ số 0 ở mọi vị trí.** Với mã hoặc chuỗi, số 0 có thể hợp lệ ở vị trí đầu. Chỉ loại 0 nếu đề bài yêu cầu một số nguyên thập phân hoặc có ràng buộc cụ thể.

**Nhầm mã với số nguyên.** Mã định danh thường giữ cả số 0 ở đầu; số nguyên viết ở dạng chuẩn thì không có chữ số 0 đứng đầu.

**Nhân số cách chọn các thuộc tính không tương thích.** Ví dụ, một màu không có cho một kiểu sản phẩm; cần xét các tổ hợp hợp lệ.

**Đếm một kết quả nhiều lần.** Nếu một kết quả có nhiều cách mô tả hoặc thuộc nhiều trường hợp, phải xác định quy tắc phân loại duy nhất hoặc loại trừ phần giao.

**Dùng tích khi một nhánh có thể kết thúc sớm.** Cây lựa chọn không đều cần đếm số lá từng nhánh và cộng lại.

**Bỏ qua trường hợp không có lựa chọn.** Nếu một bước không có phương án hợp lệ, nhánh đó đóng góp 0 kết quả; nếu mọi nhánh đều như vậy, tổng số kết quả là 0.

## 10. Quy trình giải bài toán lựa chọn theo bước

Khi giải một bài toán đếm, hãy thực hiện:

1. **Xác định một kết quả hoàn chỉnh.** Ghi rõ kết quả gồm những thành phần nào và thứ tự có ý nghĩa hay không.
2. **Chia quá trình thành các bước.** Mỗi bước tương ứng với một quyết định cần hoàn thành.
3. **Liệt kê ràng buộc.** Xác định lựa chọn có lặp được không, vị trí đầu có giới hạn gì và các bước có phụ thuộc nhau không.
4. **Đếm số lựa chọn theo từng tiền tố.** Đừng chỉ đếm số phương án tổng quát; hãy hỏi sau mỗi lựa chọn trước còn bao nhiêu cách.
5. **Chọn phép toán.** Nhân khi mỗi tiền tố có cùng số cách hoàn thành; cộng khi ghép các trường hợp rời nhau có số kết quả đã đếm.
6. **Kiểm tra trùng lặp và bỏ sót.** Mỗi kết quả phải được tính đúng một lần.
7. **Tính và kiểm tra kết quả.** Với bài nhỏ, lập cây hoặc liệt kê để đối chiếu.
8. **Nêu giả thiết.** Ghi rõ mọi tổ hợp đều hợp lệ, được phép lặp hay không, và thứ tự có được phân biệt.

## 11. Bài tập tự kiểm tra

### Bài 1: Ba bước lựa chọn

Một đơn hàng gồm một món chính trong 4 món, một món phụ trong 3 món và một đồ uống trong 5 món. Mọi tổ hợp đều hợp lệ. Có bao nhiêu đơn hàng khác nhau?

**Đáp án:**

\[
4\cdot3\cdot5=60
\]

### Bài 2: Mã có thể lặp

Một mã gồm 5 chữ số, mỗi vị trí có thể là 0 đến 9 và được phép lặp. Có bao nhiêu mã?

**Đáp án:**

\[
10^5=100000
\]

### Bài 3: Mã không lặp

Tạo chuỗi gồm 3 chữ số khác nhau từ 10 chữ số. Chữ số đầu có thể là 0. Có bao nhiêu chuỗi?

**Đáp án:**

\[
10\cdot9\cdot8=720
\]

### Bài 4: Chữ số đầu không được là 0

Tạo số có 3 chữ số khác nhau từ các chữ số 0 đến 9. Có bao nhiêu số?

**Đáp án:** Chữ số đầu có 9 lựa chọn; chữ số thứ hai còn 9 lựa chọn (có thể là 0); chữ số thứ ba còn 8:

\[
9\cdot9\cdot8=648
\]

### Bài 5: Chuỗi bit có vị trí cố định

Có bao nhiêu chuỗi bit độ dài 6 bắt đầu bằng 1 và kết thúc bằng 0?

**Đáp án:** Hai vị trí đã cố định, bốn vị trí giữa có 2 lựa chọn:

\[
1\cdot2^4\cdot1=16
\]

### Bài 6: Số nhánh không đều

Một lựa chọn đầu tiên có ba phương án A, B, C. Sau A có 2 cách hoàn thành; sau B có 4 cách; sau C có 3 cách. Có bao nhiêu kết quả?

**Đáp án:** Các nhánh đầu rời nhau, nên:

\[
2+4+3=9
\]

### Bài 7: Kết hợp cộng và nhân

Một mã có thể bắt đầu bằng A hoặc B; mỗi lựa chọn đầu có 2 ký tự thứ hai và 3 ký tự thứ ba. Hoặc mã có thể bắt đầu bằng C; nhánh này có 4 ký tự thứ hai và 2 ký tự thứ ba. Các nhánh rời nhau. Có bao nhiêu mã?

**Đáp án:**

\[
(2\cdot2\cdot3)+(1\cdot4\cdot2)=12+8=20
\]

### Bài 8: Vòng lặp lồng nhau

Một đoạn chương trình có vòng ngoài chạy 12 lần; với mỗi lượt, vòng trong chạy 7 lần. Thân trong được thực hiện bao nhiêu lần?

**Đáp án:**

\[
12\cdot7=84
\]

### Bài 9: Không đủ ký hiệu

Tạo chuỗi độ dài 5 từ 4 ký hiệu khác nhau, không cho phép lặp. Có bao nhiêu chuỗi?

**Đáp án:** Không thể tạo chuỗi vì cần 5 vị trí nhưng chỉ có 4 ký hiệu khác nhau và không được lặp. Số chuỗi là 0.

### Bài 10: Chọn phép toán

Một câu lạc bộ có 8 hoạt động thể thao và 5 hoạt động nghệ thuật. Một thành viên chỉ đăng ký một hoạt động. Nếu các hoạt động thuộc hai nhóm không trùng nhau, có bao nhiêu lựa chọn?

**Đáp án:** Chọn một hoạt động thuộc nhóm này hoặc nhóm kia:

\[
8+5=13
\]

## Kết luận

Quy tắc nhân đếm số kết quả của một quá trình gồm nhiều bước lựa chọn: nếu mỗi tiền tố hợp lệ có cùng số cách hoàn thành ở bước tiếp theo, số kết quả là tích số lựa chọn qua các bước. Cây lựa chọn giúp nhìn thấy các nhánh và đường đi; khi số nhánh không đều, ta cộng số kết quả của các nhánh rời nhau và có thể dùng quy tắc nhân bên trong từng nhánh. Muốn áp dụng chính xác, cần xác định thứ tự, điều kiện lặp, ràng buộc giữa các bước và bảo đảm mỗi kết quả được đếm đúng một lần. Nguyên lý này hỗ trợ đếm mã, chuỗi bit, cấu hình, đầu vào kiểm thử, đường đi và số lần thực hiện của vòng lặp lồng nhau.

