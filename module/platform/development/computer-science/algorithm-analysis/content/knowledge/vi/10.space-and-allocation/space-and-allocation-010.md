# Đệ quy đuôi và điều kiện để thực sự giảm bộ nhớ

Đệ quy đuôi thường được giới thiệu như một cách viết hàm đệ quy có thể dùng bộ nhớ ngăn xếp hằng số. Tuy nhiên, chỉ viết lời gọi đệ quy ở cuối hàm chưa đủ để bảo đảm bộ nhớ giảm. Cần phân biệt hai điều: lời gọi có thật sự nằm ở vị trí đuôi hay không, và ngôn ngữ, trình biên dịch hoặc môi trường chạy có thực hiện tối ưu lời gọi đuôi hay không.

Một hàm đệ quy có thể có cấu trúc đuôi hoàn toàn nhưng vẫn tạo một khung ngăn xếp mới ở mỗi lần gọi nếu runtime không loại bỏ lời gọi cũ. Ngược lại, khi môi trường hỗ trợ tối ưu lời gọi đuôi đúng cách, các lần gọi tiếp theo có thể tái sử dụng khung hiện tại thay vì tích lũy nhiều khung. Khi đó, độ sâu đệ quy có thể tăng theo đầu vào mà bộ nhớ ngăn xếp vẫn được giữ ở mức hằng số.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích thời gian, bộ nhớ và cách cấp phát tài nguyên theo quy mô đầu vào. Bài học này thuộc chương **Không gian và cấp phát** và tập trung vào đệ quy đuôi, vị trí đuôi, tối ưu lời gọi đuôi, cách chuyển phép tính sang dạng tích lũy và những điều kiện cần để thực sự giảm bộ nhớ. Ta cũng phân biệt bộ nhớ ngăn xếp với bộ nhớ heap, dữ liệu đầu ra và kích thước biểu diễn của giá trị tích lũy.

Sau bài học, bạn có thể:

- Nhận diện lời gọi đệ quy ở vị trí đuôi và phân biệt với lời gọi còn thao tác phải thực hiện sau khi quay về.
- Chuyển một số hàm đệ quy không đuôi sang dạng đệ quy đuôi bằng biến tích lũy.
- Giải thích vì sao đệ quy đuôi chỉ giảm bộ nhớ ngăn xếp khi runtime hoặc trình biên dịch loại bỏ khung lời gọi cũ.
- Phân tích độ sâu đệ quy và bộ nhớ ngăn xếp khi không có tối ưu lời gọi đuôi.
- Phân biệt bộ nhớ ngăn xếp, bộ nhớ heap, dữ liệu đầu vào, đầu ra và trạng thái tích lũy.
- Nhận biết các ràng buộc có thể ngăn tối ưu lời gọi đuôi.
- Đánh giá chính xác tuyên bố về bộ nhớ của một thuật toán đệ quy theo mô hình ngôn ngữ và mô hình chi phí đã chọn.

## 1. Đệ quy đuôi là gì?

Một lời gọi hàm nằm ở **vị trí đuôi** (*tail position*) nếu sau khi lời gọi đó trả về, hàm gọi không còn phép tính nào cần thực hiện trước khi trả kết quả về cho nơi gọi nó.

Với hàm đệ quy, nếu lời gọi đệ quy là thao tác cuối cùng trên mọi đường thực thi tiếp tục đệ quy, ta gọi đó là **đệ quy đuôi** (*tail recursion*).

Ví dụ:

    function countdown(n):
        if n == 0:
            return
        print(n)
        return countdown(n - 1)

Sau khi countdown(n - 1) hoàn thành, hàm hiện tại chỉ chuyển kết quả trả về lên trên. Không có phép nhân, phép cộng, nối chuỗi hoặc xử lý nào còn chờ thực hiện. Lời gọi countdown(n - 1) nằm ở vị trí đuôi.

Ngược lại:

    function factorial(n):
        if n == 0:
            return 1
        return n * factorial(n - 1)

Lời gọi factorial(n - 1) không nằm ở vị trí đuôi. Sau khi lời gọi con trả về, hàm hiện tại còn phải nhân kết quả với n. Phép nhân là công việc đang chờ ở mỗi khung đệ quy.

### 1.1. Vị trí đuôi là thuộc tính của luồng điều khiển

Không chỉ câu lệnh cuối cùng trong văn bản mã nguồn mới có thể là vị trí đuôi. Điều cần xét là mọi thao tác trên đường thực thi sau lời gọi.

Ví dụ:

    function sign_process(n):
        if n == 0:
            return 0
        if n > 0:
            return sign_process(n - 1)
        else:
            return sign_process(n + 1)

Hai lời gọi đệ quy đều nằm ở vị trí đuôi vì mỗi nhánh trả trực tiếp kết quả của lời gọi.

Một hàm có nhiều nhánh vẫn có thể là đệ quy đuôi nếu tất cả các nhánh đệ quy đều ở vị trí đuôi. Ngược lại, chỉ một nhánh còn thao tác sau lời gọi cũng đủ khiến hàm không phải đệ quy đuôi trên toàn bộ các đường thực thi.

### 1.2. Trả về trực tiếp và bọc kết quả

Hai dạng sau khác nhau:

    return recurse(next_state)

    return transform(recurse(next_state))

Dạng đầu trả trực tiếp kết quả của lời gọi. Dạng thứ hai phải đợi recurse hoàn thành rồi mới gọi transform, nên lời gọi recurse không ở vị trí đuôi.

Tương tự, các biểu thức sau thường không phải lời gọi đuôi:

    return 1 + recurse(n - 1)
    return n * recurse(n - 1)
    return [head] + recurse(tail)
    result = recurse(next_state)
    return result + extra

Trong mỗi trường hợp, hàm hiện tại còn phải cộng, nhân, tạo danh sách hoặc xử lý giá trị sau khi lời gọi con kết thúc.

## 2. Vì sao đệ quy thông thường dùng bộ nhớ ngăn xếp?

Khi một hàm gọi hàm khác, chương trình thường cần lưu trạng thái để tiếp tục sau khi lời gọi hoàn tất. Trạng thái này được tổ chức trong một **khung ngăn xếp** (*stack frame*), có thể chứa:

- Địa chỉ quay về.
- Tham số và biến cục bộ.
- Giá trị tạm thời.
- Thông tin quản lý lời gọi và dữ liệu cần thiết để tiếp tục thực thi.

Với đệ quy, nhiều lời gọi của cùng một hàm có thể cùng tồn tại. Nếu mỗi lời gọi cần một khung có kích thước hằng số và độ sâu đệ quy là \(D(n)\), bộ nhớ ngăn xếp thường là:

\[
S_{\text{stack}}(n)=\Theta(D(n))
\]

Ví dụ, hàm đếm ngược từ n về 0 tạo khoảng n lời gọi đang chờ nhau nếu runtime không tối ưu lời gọi đuôi. Độ sâu là \(\Theta(n)\), nên bộ nhớ ngăn xếp là \(\Theta(n)\) khung.

Với một thuật toán đệ quy chia đôi kích thước ở mỗi lần gọi, độ sâu có thể là \(\Theta(\log n)\). Khi đó, nếu mỗi khung có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(\log n)\).

### 2.1. Các khung đang chờ có thể giữ dữ liệu

Trong hàm giai thừa không đuôi:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Khi gọi factorial(n - 1), khung hiện tại phải giữ lại n để nhân sau. Lời gọi con lại giữ n - 1, rồi n - 2, tiếp tục cho đến trường hợp cơ sở.

Khi lời gọi sâu nhất trả về, các khung được tháo theo thứ tự ngược lại và lần lượt thực hiện phép nhân đang chờ. Đây là lý do độ sâu ngăn xếp tỷ lệ với n.

Nếu không có tối ưu lời gọi đuôi, việc viết lời gọi đệ quy ở cuối một biểu thức vẫn có thể tạo các khung mới. Vị trí đuôi mô tả cấu trúc có thể tối ưu; nó không tự thay đổi cách runtime quản lý ngăn xếp.

## 3. Chuyển phép tính sang dạng đệ quy đuôi

Để chuyển một hàm đệ quy không đuôi thành dạng đuôi, ta thường đưa phần công việc đang chờ vào một tham số tích lũy (*accumulator*). Thay vì giữ phép tính trong các khung cũ, hàm cập nhật trạng thái rồi truyền trạng thái đó sang lời gọi tiếp theo.

### 3.1. Ví dụ giai thừa

Dạng không đuôi:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Dạng đệ quy đuôi:

    function factorial_tail(n, acc):
        if n <= 1:
            return acc
        return factorial_tail(n - 1, acc * n)

Hàm bao ngoài khởi tạo tích lũy:

    function factorial(n):
        return factorial_tail(n, 1)

Giả sử đầu vào n là số nguyên không âm. Ở mỗi bước, acc chứa tích của các thừa số đã xử lý. Khi n đạt 1 hoặc 0, acc chính là kết quả; trường hợp n = 0 trả về acc = 1, đúng với quy ước 0! = 1.

Bất biến của trạng thái có thể viết:

\[
acc\cdot n! = N!
\]

trong đó \(N\) là giá trị đầu vào ban đầu và n là phần còn lại cần xử lý. Khi cập nhật:

\[
(n,acc)\longrightarrow(n-1,acc\cdot n)
\]

ta có:

\[
(acc\cdot n)\cdot(n-1)!
=acc\cdot n!
\]

Vì vậy bất biến được duy trì. Khi n = 1, acc bằng \(N!\). Đây là cách chứng minh tính đúng của phép chuyển đổi; tính đuôi và tối ưu ngăn xếp là một vấn đề riêng.

### 3.2. So sánh hai dạng

| Thuộc tính | Giai thừa không đuôi | Giai thừa đuôi |
|---|---|---|
| Công việc sau lời gọi con | Nhân với n | Không còn |
| Trạng thái tích lũy | Nằm trong các khung đang chờ | Truyền qua tham số acc |
| Độ sâu lời gọi nếu không tối ưu | \(\Theta(n)\) | \(\Theta(n)\) |
| Độ sâu ngăn xếp nếu có tối ưu đuôi | Không áp dụng cho dạng này | Có thể là \(\Theta(1)\) |
| Thời gian số phép toán | \(\Theta(n)\) | \(\Theta(n)\) |

Chuyển sang đệ quy đuôi không làm giảm số bước tính toán một cách tự động. Lợi ích chính là tạo điều kiện để runtime loại bỏ các khung lời gọi không còn cần thiết.

### 3.3. Ví dụ tổng từ 1 đến n

Dạng không đuôi:

    function sum(n):
        if n == 0:
            return 0
        return n + sum(n - 1)

Dạng đuôi:

    function sum_tail(n, acc):
        if n == 0:
            return acc
        return sum_tail(n - 1, acc + n)

Hàm bao ngoài:

    function sum(n):
        return sum_tail(n, 0)

Bất biến là:

\[
acc+\frac{n(n+1)}2=\frac{N(N+1)}2
\]

với N là đầu vào ban đầu. Khi n giảm một đơn vị và acc tăng thêm n, tổng bên trái được giữ nguyên. Khi n = 0, acc bằng tổng cần tìm.

Cả hai phiên bản thực hiện \(\Theta(n)\) phép cộng trong mô hình chi phí đơn vị. Nếu acc là số nguyên độ chính xác tùy ý, chi phí bit của từng phép cộng còn phụ thuộc số bit của giá trị tích lũy. Phiên bản đuôi chỉ có bộ nhớ ngăn xếp hằng số nếu môi trường thực hiện tối ưu lời gọi đuôi.

## 4. Điều kiện để đệ quy đuôi thực sự giảm bộ nhớ

Có hai tầng điều kiện cần phân biệt.

**Điều kiện ở cấp chương trình:** lời gọi đệ quy phải nằm ở vị trí đuôi. Hàm hiện tại không còn công việc phải làm sau khi lời gọi trả về.

**Điều kiện ở cấp thực thi:** trình biên dịch hoặc runtime phải loại bỏ lời gọi đuôi (*tail-call elimination*) hoặc bảo đảm đệ quy đuôi đúng chuẩn (*proper tail recursion*). Nếu không, mỗi lần gọi vẫn có thể tạo một khung mới.

Chỉ khi cả hai điều kiện phù hợp, ta mới có thể kết luận độ sâu ngăn xếp không tăng theo số lần gọi đuôi.

### 4.1. Tối ưu lời gọi đuôi hoạt động như thế nào?

Nếu lời gọi hiện tại ở vị trí đuôi, khung hiện tại không còn cần thiết sau khi chuyển quyền điều khiển sang hàm được gọi. Runtime có thể:

1. Đánh giá các đối số của lời gọi tiếp theo.
2. Giải phóng hoặc tái sử dụng khung hiện tại.
3. Chuyển quyền điều khiển đến hàm đích mà không giữ một khung quay về mới cho lời gọi cũ.

Với đệ quy đuôi tự gọi chính nó, trình biên dịch có thể biến cấu trúc thành một vòng lặp. Với lời gọi đuôi sang hàm khác, runtime có thể chuyển tiếp điều khiển theo cơ chế gọi đuôi.

Kết quả là các lời gọi đuôi không cần tích lũy khung ngăn xếp. Trong mô hình mỗi khung có kích thước hằng số, phần ngăn xếp dùng cho chuỗi lời gọi đó có thể giảm từ \(\Theta(D(n))\) xuống \(\Theta(1)\).

### 4.2. Đệ quy đuôi không đồng nghĩa với tối ưu đuôi

Xét lại:

    function countdown(n):
        if n == 0:
            return
        return countdown(n - 1)

Đây là đệ quy đuôi về cấu trúc. Nhưng nếu môi trường không loại bỏ khung cũ, chương trình vẫn dùng \(\Theta(n)\) bộ nhớ ngăn xếp và có thể tràn ngăn xếp với n lớn.

Do đó, phát biểu chính xác phải là:

- Hàm có cấu trúc đệ quy đuôi.
- Runtime hoặc trình biên dịch có hỗ trợ và thực sự áp dụng tối ưu lời gọi đuôi.
- Theo mô hình đó, chuỗi lời gọi đuôi dùng bộ nhớ ngăn xếp hằng số.

Không nên chỉ nhìn mã nguồn rồi khẳng định chắc chắn bộ nhớ ngăn xếp là \(O(1)\).

### 4.3. Bảo đảm của ngôn ngữ và tối ưu tùy chọn

Một số ngôn ngữ hoặc đặc tả runtime bảo đảm proper tail recursion; khi đó chương trình có thể thực hiện chuỗi lời gọi đuôi dài mà không tích lũy khung ngăn xếp tương ứng.

Ở các môi trường khác, trình biên dịch có thể tối ưu một số trường hợp nếu điều kiện gọi, quy ước gọi hàm và các thao tác dọn dẹp cho phép. Đây có thể là tối ưu tùy chọn, phụ thuộc phiên bản, mức tối ưu hoặc kiến trúc.

Có môi trường không cam kết tối ưu lời gọi đuôi nói chung. Trong trường hợp đó, phải phân tích theo hành vi được bảo đảm của runtime thay vì dựa vào việc mã có vẻ là đệ quy đuôi.

Nếu giới hạn bộ nhớ là yêu cầu quan trọng, hãy kiểm tra tài liệu ngôn ngữ, tài liệu trình biên dịch và mã máy hoặc dấu vết thực thi khi cần. Không được suy ra bảo đảm từ một lần chạy nhỏ vì độ sâu chưa đủ lớn để làm lộ việc khung ngăn xếp đang tích lũy.

## 5. Điều kiện cấu trúc và những thứ có thể cản tối ưu

Một lời gọi có vẻ ở cuối hàm vẫn có thể không được tối ưu nếu ngữ nghĩa của chương trình yêu cầu giữ lại trạng thái hoặc thực hiện công việc dọn dẹp sau lời gọi.

### 5.1. Phép toán sau lời gọi

Ví dụ:

    function f(n):
        if n == 0:
            return 0
        value = f(n - 1)
        return value + 1

Lời gọi f(n - 1) không ở vị trí đuôi vì sau khi quay về còn phải cộng 1.

Có thể chuyển sang dạng tích lũy:

    function f_tail(n, acc):
        if n == 0:
            return acc
        return f_tail(n - 1, acc + 1)

Phép cộng được thực hiện trước lời gọi tiếp theo, nên lời gọi nằm ở vị trí đuôi.

### 5.2. Dọn dẹp sau lời gọi

Một cấu trúc có finally, destructor, khóa cần mở hoặc thao tác dọn dẹp sau lời gọi có thể cần giữ trạng thái của khung hiện tại.

Ví dụ khái niệm:

    function process(n):
        acquire_resource()
        try:
            return process(n - 1)
        finally:
            release_resource()

Dù câu lệnh return chứa lời gọi đệ quy, khối finally vẫn phải chạy sau khi lời gọi con kết thúc. Vì vậy, khung hiện tại hoặc thông tin dọn dẹp tương đương phải được giữ lại. Không thể giả định lời gọi này được tối ưu như một lời gọi đuôi đơn giản.

Tương tự, nếu hàm phải đóng tệp, giải phóng tài nguyên, nhả khóa hoặc cập nhật bộ đếm sau lời gọi, phần công việc đó làm cho lời gọi không còn là đuôi theo nghĩa cần thiết.

### 5.3. Ngoại lệ và xử lý kết quả

Nếu hàm bọc lời gọi trong một cơ chế xử lý ngoại lệ, ghi log sau khi lời gọi trả về hoặc chuyển đổi lỗi thành kết quả khác, runtime có thể phải giữ ngữ cảnh xử lý. Khả năng tối ưu phụ thuộc ngữ nghĩa và quy tắc của ngôn ngữ.

Không nên kết luận rằng mọi cấu trúc try/catch đều ngăn tối ưu; cần xét vị trí và cách xử lý thực tế. Nguyên tắc là: nếu còn hành vi phải thực hiện trong khung hiện tại sau khi lời gọi kết thúc, việc loại bỏ khung có thể không hợp lệ.

### 5.4. Phép đóng gói kết quả

Các dạng sau không phải lời gọi đuôi trực tiếp:

    return wrap(recurse(state))
    return [item] + recurse(rest)
    return compare(recurse(left), other)

Hàm hiện tại cần xử lý kết quả của lời gọi con để tạo kết quả cuối. Có thể đôi khi biến đổi thuật toán để đưa công việc đó vào tham số tích lũy, nhưng không phải mọi phép tính đều chuyển được một cách đơn giản hoặc không làm tăng chi phí dữ liệu.

## 6. Đệ quy đuôi tự gọi và đệ quy đuôi tương hỗ

Đệ quy đuôi không chỉ giới hạn ở hàm gọi chính nó.

### 6.1. Đệ quy đuôi tự gọi

Ví dụ countdown hoặc sum_tail gọi lại chính hàm đang chạy. Đây là trường hợp thường dễ nhận diện và có thể được trình biên dịch chuyển thành vòng lặp.

### 6.2. Đệ quy đuôi tương hỗ

Hai hàm có thể gọi nhau ở vị trí đuôi:

    function is_even(n):
        if n == 0:
            return true
        return is_odd(n - 1)

    function is_odd(n):
        if n == 0:
            return false
        return is_even(n - 1)

Mỗi lời gọi chuyển trực tiếp kết quả của hàm kia. Nếu runtime hỗ trợ tối ưu lời gọi đuôi tổng quát, chuỗi lời gọi tương hỗ cũng có thể dùng bộ nhớ ngăn xếp hằng số.

Nếu chỉ có tối ưu đệ quy đuôi tự gọi mà không có tối ưu lời gọi đuôi sang hàm khác, kết luận này không tự động áp dụng. Cần kiểm tra phạm vi bảo đảm của runtime.

### 6.3. Đệ quy nhiều nhánh không nhất thiết là đuôi

Xét Fibonacci:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Có hai lời gọi đệ quy, nhưng sau khi tính fib(n - 1), hàm còn phải tính fib(n - 2) và cộng hai kết quả. Các lời gọi không tạo thành một chuỗi đuôi đơn giản.

Dù có thể thay Fibonacci bằng một thuật toán lặp hoặc một dạng trạng thái tích lũy, chỉ đổi cú pháp từng lời gọi không đủ. Cần thiết kế lại luồng tính toán và phân tích cả số phép toán lẫn bộ nhớ.

## 7. Chuyển đệ quy đuôi thành vòng lặp

Một cách thực hiện chắc chắn hơn trong môi trường không bảo đảm tối ưu đuôi là viết trạng thái tích lũy thành vòng lặp tường minh.

Ví dụ:

    function factorial_iterative(n):
        acc = 1
        while n > 1:
            acc = acc * n
            n = n - 1
        return acc

Vòng lặp giữ hai biến trạng thái n và acc. Mỗi lượt thực hiện cùng phép cập nhật như phiên bản đệ quy đuôi. Bộ nhớ điều khiển không tăng theo số lượt lặp.

### 7.1. Tương ứng giữa đệ quy đuôi và vòng lặp

| Đệ quy đuôi | Vòng lặp |
|---|---|
| Tham số n | Biến trạng thái n |
| Tham số acc | Biến tích lũy acc |
| Lời gọi với n-1 | Cập nhật n = n-1 |
| Truyền acc*n | Cập nhật acc = acc*n |
| Trường hợp cơ sở | Điều kiện thoát |
| Trả về acc | Trả về biến acc |

Việc chuyển đổi đúng cần bảo toàn thứ tự cập nhật và điều kiện dừng. Nếu có nhiều nhánh, mỗi nhánh cần được chuyển thành cập nhật trạng thái tương ứng.

### 7.2. Chứng minh hai phiên bản tương đương

Có thể dùng bất biến vòng lặp. Với giai thừa, bất biến:

\[
acc\cdot n! = N!
\]

đúng lúc bắt đầu. Sau mỗi lượt, trạng thái cập nhật giữ nguyên vế trái. Khi điều kiện dừng n ≤ 1, acc bằng kết quả cần trả về.

Với phiên bản đệ quy đuôi, cùng bất biến được truyền qua tham số. Vì vậy, hai cách thực hiện tính cùng kết quả nếu miền đầu vào và xử lý trường hợp biên giống nhau.

Việc chuyển sang vòng lặp loại bỏ phụ thuộc vào tối ưu đệ quy của runtime, nhưng không làm thay đổi số phép nhân trong mô hình đếm phép toán: vẫn có \(\Theta(n)\) phép nhân. Với số nguyên độ chính xác tùy ý, chi phí bit của mỗi phép nhân còn phụ thuộc độ dài toán hạng.

## 8. Đệ quy đuôi có thể giảm bộ nhớ nào?

Khi nói đệ quy đuôi giảm bộ nhớ, cần nêu rõ loại bộ nhớ.

### 8.1. Bộ nhớ ngăn xếp

Đây là lợi ích trực tiếp. Nếu mỗi lần gọi đuôi được tối ưu và không cần giữ khung cũ, chuỗi gọi có độ sâu \(D(n)\) có thể chỉ dùng \(O(1)\) khung ngăn xếp.

Nếu không có tối ưu, số khung vẫn tỷ lệ với độ sâu:

\[
S_{\text{stack}}(n)=\Theta(D(n))
\]

### 8.2. Bộ nhớ heap

Biến tích lũy có thể chứa một cấu trúc dữ liệu được cấp phát trên heap. Tối ưu lời gọi đuôi không tự giải phóng những đối tượng còn được tham chiếu.

Ví dụ, nếu mỗi bước tạo một nút mới trong danh sách liên kết bất biến và truyền danh sách đó qua tham số tích lũy, ngăn xếp có thể hằng số nhưng heap vẫn tăng tuyến tính theo số nút được tạo.

### 8.3. Bộ nhớ đầu vào và đầu ra

Một thuật toán có thể dùng \(O(1)\) bộ nhớ ngăn xếp nhưng vẫn cần \(O(n)\) bộ nhớ để lưu đầu vào hoặc kết quả.

Nếu bài toán yêu cầu tạo ra một danh sách gồm n phần tử, riêng đầu ra đã cần \(\Omega(n)\) ô lưu trữ theo mô hình mỗi phần tử chiếm một ô. Không thể tuyên bố toàn bộ bộ nhớ là \(O(1)\) chỉ vì lời gọi đệ quy được tối ưu.

### 8.4. Bộ nhớ trạng thái tích lũy

Kích thước tham số acc cũng có thể tăng theo đầu vào. Với số nguyên độ chính xác tùy ý, giá trị giai thừa có số bit tăng theo \(\Theta(n\log n)\). Trong mô hình từ máy cố định, có thể xem acc là một số nguyên có số từ tăng theo kích thước; trong mô hình bit, phải tính số bit thực tế.

Vì vậy, câu nói “đệ quy đuôi dùng \(O(1)\) bộ nhớ” thường chỉ đúng đối với số khung ngăn xếp trong mô hình chi phí đơn vị và khi trạng thái tích lũy có kích thước cố định. Cần nêu rõ phạm vi bộ nhớ đang đo.

## 9. Phân tích độ phức tạp thời gian và không gian

Xét hàm countdown(n) giảm n một đơn vị cho đến 0.

- Số lần gọi hoặc số lượt lặp là \(\Theta(n)\).
- Thời gian là \(\Theta(n)\), nếu mỗi bước có chi phí hằng số.
- Nếu không tối ưu lời gọi đuôi, bộ nhớ ngăn xếp là \(\Theta(n)\).
- Nếu có tối ưu lời gọi đuôi, bộ nhớ ngăn xếp là \(\Theta(1)\).
- Nếu chuyển thành vòng lặp tường minh, bộ nhớ điều khiển cũng là \(\Theta(1)\).

Tối ưu lời gọi đuôi không làm số bước giảm từ n xuống log n. Nó thay đổi cách lưu trạng thái thực thi, không thay đổi số lần cập nhật của thuật toán.

### 9.1. So sánh với đệ quy chia đôi

Xét tìm kiếm nhị phân đệ quy:

    function binary_search(A, left, right, target):
        if left > right:
            return NOT_FOUND
        mid = floor((left + right) / 2)
        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, left, mid - 1, target)
        return binary_search(A, mid + 1, right, target)

Các lời gọi đệ quy nằm ở vị trí đuôi vì kết quả được trả trực tiếp. Độ sâu là \(O(\log n)\) do đoạn tìm kiếm giảm một nửa.

- Không có tối ưu lời gọi đuôi: ngăn xếp \(O(\log n)\).
- Có tối ưu lời gọi đuôi: phần ngăn xếp cho chuỗi gọi có thể \(O(1)\).
- Thời gian vẫn \(O(\log n)\).

Trong ví dụ này, ngay cả khi không tối ưu, bộ nhớ ngăn xếp đã là logarit chứ không phải tuyến tính. Việc có tối ưu đuôi giảm thêm số khung ngăn xếp, nhưng không làm thay đổi thời gian tìm kiếm.

### 9.2. Khi độ sâu không phải n

Không được suy ra độ sâu đệ quy bằng kích thước đầu vào nếu mỗi lần gọi làm giảm kích thước theo cách khác.

- Giảm một đơn vị: độ sâu có thể là \(\Theta(n)\).
- Chia đôi: độ sâu thường là \(\Theta(\log n)\).
- Giảm theo một bước nhảy cố định khác: thường vẫn là \(\Theta(n)\).
- Có nhiều nhánh đệ quy: độ sâu và tổng số lời gọi là hai đại lượng khác nhau.

Bộ nhớ ngăn xếp thường phụ thuộc độ sâu tối đa của chuỗi lời gọi đang hoạt động, không phải tổng số lời gọi đã từng được thực hiện. Một thuật toán có thể thực hiện nhiều lời gọi tuần tự nhưng độ sâu tối đa nhỏ.

## 10. Điều kiện dừng và tính đúng của đệ quy đuôi

Tối ưu lời gọi đuôi không chứng minh hàm kết thúc. Một hàm có thể gọi đệ quy đuôi vô hạn mà không tràn ngăn xếp nếu runtime tái sử dụng khung, nhưng vẫn không hoàn thành công việc.

Ví dụ:

    function loop_forever(n):
        return loop_forever(n + 1)

Đây là lời gọi đuôi, nhưng không có trường hợp cơ sở đạt được. Nếu runtime hỗ trợ proper tail recursion, chương trình có thể chạy vô hạn mà không tăng số khung ngăn xếp; điều đó không biến thuật toán thành thuật toán kết thúc.

Để chứng minh một hàm đệ quy đuôi đúng và kết thúc, cần hai lập luận riêng:

1. **Tính đúng:** xác định bất biến của các tham số hoặc chứng minh quy nạp rằng kết quả trả về đúng đặc tả.
2. **Tính kết thúc:** chọn một hàm biến thiên trên tập có thứ tự tốt, chẳng hạn số tự nhiên, và chứng minh nó giảm nghiêm ngặt ở mỗi lời gọi tiếp tục.

Với factorial_tail(n, acc), có thể chọn hàm biến thiên V(n)=n khi n là số nguyên không âm. Mỗi lời gọi tiếp theo giảm n một đơn vị. Khi n đạt trường hợp cơ sở, quá trình dừng.

## 11. Đệ quy đuôi và cấp phát dữ liệu trung gian

Một số chuyển đổi sang dạng đuôi có thể làm thay đổi cách cấp phát dữ liệu. Cần xem xét liệu trạng thái tích lũy được cập nhật tại chỗ hay tạo đối tượng mới.

### 11.1. Tạo danh sách mới ở mỗi bước

Giả sử thuật toán xây dựng danh sách kết quả bằng cách thêm phần tử vào đầu một danh sách bất biến:

    function reverse_tail(items, acc):
        if items is empty:
            return acc
        return reverse_tail(items.tail, cons(items.head, acc))

Lời gọi là đuôi. Nếu runtime tối ưu lời gọi, bộ nhớ ngăn xếp có thể là \(O(1)\). Nhưng mỗi bước tạo một nút cons mới, nên heap cần \(O(n)\) nút cho danh sách kết quả.

Nếu danh sách đầu vào được giữ nguyên và kết quả phải là một danh sách mới, mức cấp phát tuyến tính là hợp lý. Tối ưu đuôi không loại bỏ nhu cầu lưu kết quả.

### 11.2. Cập nhật cấu trúc tại chỗ

Nếu cấu trúc dữ liệu cho phép cập nhật tại chỗ an toàn, thuật toán có thể giảm cấp phát trung gian. Tuy nhiên, việc cập nhật tại chỗ có thể làm thay đổi dữ liệu đầu vào hoặc ảnh hưởng đến các tham chiếu khác. Cần xét yêu cầu về tính bất biến, quyền sở hữu và bí danh dữ liệu trước khi kết luận bộ nhớ giảm.

### 11.3. Tích lũy có thể lớn dần

Một tham số acc không nhất thiết chiếm kích thước cố định. Ví dụ, nếu acc là chuỗi được nối thêm ký tự ở mỗi bước, một số ngôn ngữ có thể tạo chuỗi mới và sao chép nội dung cũ. Khi đó:

- Số khung ngăn xếp có thể là \(O(1)\) nếu có tối ưu đuôi.
- Tổng lượng dữ liệu cấp phát có thể lớn hơn \(O(n)\), tùy cách nối chuỗi.
- Bộ nhớ sống đồng thời có thể khác tổng số byte đã cấp phát trong toàn bộ quá trình.

Cần phân biệt bộ nhớ đỉnh (*peak live memory*) với tổng lượng cấp phát tích lũy (*total allocated bytes*). Hai đại lượng này không giống nhau.

## 12. Ngôn ngữ, trình biên dịch và runtime

Khả năng tối ưu lời gọi đuôi phụ thuộc vào môi trường thực thi.

### 12.1. Bảo đảm ở cấp ngôn ngữ

Một ngôn ngữ có thể quy định proper tail recursion như một phần ngữ nghĩa. Khi đó, việc thực hiện chuỗi lời gọi ở vị trí đuôi phải không làm tăng không gian ngăn xếp theo số lời gọi.

Đây là bảo đảm mạnh hơn một tối ưu mà trình biên dịch chỉ thực hiện trong một số trường hợp. Khi thiết kế thuật toán dựa vào bộ nhớ ngăn xếp hằng số, bảo đảm ngôn ngữ là căn cứ đáng tin cậy.

### 12.2. Tối ưu tùy chọn của trình biên dịch

Một trình biên dịch có thể nhận diện lời gọi đuôi và biến nó thành nhảy hoặc vòng lặp. Khả năng này có thể phụ thuộc:

- Mức tối ưu khi biên dịch.
- Quy ước gọi hàm và kiến trúc đích.
- Kiểu trả về và cách truyền tham số.
- Có cần chạy mã dọn dẹp sau lời gọi hay không.
- Có cần giữ thông tin ngăn xếp cho gỡ lỗi hoặc kiểm tra trạng thái hay không.
- Lời gọi là tự gọi hay gọi sang hàm khác.

Nếu tối ưu không được bảo đảm, một bản dựng khác hoặc một thay đổi nhỏ trong mã có thể làm kết quả khác đi.

### 12.3. Kiểm chứng trong môi trường thực tế

Khi bộ nhớ ngăn xếp là một yêu cầu, hãy:

1. Đọc tài liệu chính thức về proper tail recursion hoặc tail-call optimization.
2. Kiểm tra tùy chọn biên dịch và điều kiện tối ưu.
3. Xem mã máy hoặc biểu diễn trung gian nếu cần xác minh trình biên dịch đã loại bỏ khung.
4. Đo mức sử dụng ngăn xếp với kích thước đầu vào tăng dần.
5. So sánh với phiên bản vòng lặp tường minh.
6. Ghi lại phiên bản runtime, trình biên dịch và cấu hình đo.

Đo thực nghiệm có thể xác nhận hành vi của một bản dựng cụ thể, nhưng không thay thế bảo đảm ngữ nghĩa cho mọi phiên bản hoặc mọi nền tảng.

## 13. Những lỗi thường gặp

**Cho rằng lời gọi cuối cùng trong văn bản luôn là lời gọi đuôi.** Phải xét công việc còn lại trên đường thực thi, không chỉ vị trí dòng mã.

**Cho rằng đệ quy đuôi tự động dùng ngăn xếp hằng số.** Điều đó chỉ đúng khi runtime hoặc trình biên dịch thực hiện tối ưu thích hợp hoặc ngôn ngữ bảo đảm proper tail recursion.

**Nhầm tối ưu đuôi với giảm thời gian.** Số bước tính toán có thể giữ nguyên. Lợi ích chính là giảm khung ngăn xếp.

**Không chuyển công việc đang chờ vào trạng thái.** Phép nhân, phép cộng hoặc xử lý kết quả sau lời gọi làm lời gọi không còn ở vị trí đuôi.

**Quên điều kiện dừng.** Một lời gọi đuôi vô hạn có thể không tăng ngăn xếp nhưng vẫn không kết thúc.

**Chỉ tính ngăn xếp mà bỏ qua heap.** Tham số tích lũy, danh sách, chuỗi và kết quả trung gian vẫn có thể chiếm bộ nhớ tăng theo n.

**Gọi bộ nhớ là O(1) mà không nêu mô hình.** Một số nguyên lớn có thể chiếm nhiều bit hơn khi giá trị tăng. Cần nói rõ đang đo số từ máy, số bit, số khung ngăn xếp hay tổng bộ nhớ.

**Dựa vào một lần đo nhỏ.** Độ sâu nhỏ có thể không bộc lộ giới hạn ngăn xếp hoặc việc runtime không tối ưu lời gọi đuôi.

## 14. Quy trình đánh giá một hàm đệ quy đuôi

Khi đọc hoặc thiết kế hàm đệ quy, hãy làm theo quy trình:

1. **Xác định trường hợp cơ sở.** Nêu điều kiện dừng và kết quả trả về.
2. **Theo dõi mọi nhánh đệ quy.** Kiểm tra lời gọi có trả kết quả trực tiếp hay còn thao tác sau khi quay về.
3. **Xác định trạng thái tích lũy.** Nếu chuyển đổi sang đệ quy đuôi, mô tả ý nghĩa của từng tham số mới.
4. **Viết bất biến.** Chứng minh cập nhật tham số giữ nguyên mối liên hệ với kết quả cần tính.
5. **Chứng minh kết thúc.** Chọn hàm biến thiên giảm nghiêm ngặt trên các số tự nhiên hoặc một tập có thứ tự tốt.
6. **Tính độ sâu.** Xác định số lời gọi đang hoạt động tối đa theo kích thước đầu vào.
7. **Kiểm tra bảo đảm runtime.** Xác nhận có tối ưu lời gọi đuôi hay proper tail recursion.
8. **Tính riêng các loại bộ nhớ.** Phân tích ngăn xếp, heap, đầu vào, đầu ra và trạng thái tích lũy.
9. **Đánh giá chi phí thời gian.** Đếm số bước và chi phí phép toán, kể cả khi trạng thái tích lũy có kích thước thay đổi.
10. **So sánh với vòng lặp.** Nếu không có bảo đảm tối ưu đuôi, cân nhắc chuyển trạng thái sang vòng lặp tường minh.

Quy trình này giúp phân biệt tính chất của thuật toán với hành vi cụ thể của trình biên dịch và runtime.

## 15. Bài tập tự kiểm tra

### Bài 1: Nhận diện vị trí đuôi

Hàm sau có phải đệ quy đuôi không?

    function f(n):
        if n == 0:
            return 0
        return f(n - 1) + 1

**Đáp án tham khảo:** Không. Sau khi f(n-1) trả về, hàm hiện tại còn cộng 1. Có thể chuyển sang dạng đuôi bằng tham số acc và cập nhật acc+1 trước lời gọi tiếp theo.

### Bài 2: Chuyển giai thừa

Viết dạng đệ quy đuôi cho giai thừa và nêu ý nghĩa của tham số tích lũy.

**Đáp án tham khảo:**

    function fact_tail(n, acc):
        if n <= 1:
            return acc
        return fact_tail(n - 1, acc * n)

Tham số acc lưu tích các thừa số đã xử lý. Bất biến là acc nhân n giai thừa bằng giai thừa của đầu vào ban đầu.

### Bài 3: Độ phức tạp ngăn xếp

Một hàm đếm ngược từ n về 0 là đệ quy đuôi. Nếu runtime không tối ưu lời gọi đuôi, bộ nhớ ngăn xếp có bậc nào?

**Đáp án tham khảo:** Có \(\Theta(n)\) lời gọi đang hoạt động, mỗi khung có kích thước hằng số, nên bộ nhớ ngăn xếp là \(\Theta(n)\).

### Bài 4: Điều kiện giảm bộ nhớ

Một hàm có lời gọi đệ quy ở vị trí đuôi. Có thể kết luận ngăn xếp dùng \(O(1)\) không?

**Đáp án tham khảo:** Chưa thể. Cần biết runtime hoặc trình biên dịch có thực hiện tối ưu lời gọi đuôi hoặc ngôn ngữ có bảo đảm proper tail recursion hay không. Nếu không có tối ưu, khung lời gọi vẫn có thể tích lũy.

### Bài 5: Phân biệt stack và heap

Một hàm đệ quy đuôi tạo một nút danh sách mới ở mỗi bước và truyền danh sách tích lũy sang lời gọi tiếp theo. Nếu lời gọi đuôi được tối ưu, bộ nhớ nào vẫn có thể tăng theo n?

**Đáp án tham khảo:** Bộ nhớ heap dùng cho các nút danh sách vẫn có thể là \(\Theta(n)\). Tối ưu lời gọi đuôi chỉ loại bỏ việc tích lũy khung ngăn xếp; nó không xóa các đối tượng còn được tham chiếu.

### Bài 6: Kiểm tra tính đúng và kết thúc

Với hàm giai thừa đuôi, hãy nêu một bất biến và một hàm biến thiên.

**Đáp án tham khảo:** Bất biến là \(acc\cdot n!=N!\), với N là đầu vào ban đầu. Hàm biến thiên có thể chọn \(V(n)=n\) trên số nguyên không âm; mỗi lời gọi tiếp theo giảm n một đơn vị cho đến trường hợp cơ sở.

### Bài 7: Đệ quy đuôi tương hỗ

Hai hàm is_even và is_odd gọi nhau ở vị trí đuôi. Điều gì cần có để chuỗi lời gọi dùng bộ nhớ ngăn xếp hằng số?

**Đáp án tham khảo:** Runtime phải hỗ trợ tối ưu lời gọi đuôi tổng quát hoặc ngôn ngữ phải bảo đảm proper tail recursion cho cả lời gọi sang hàm khác. Chỉ tối ưu tự gọi đệ quy không đủ để suy ra điều đó.

## 16. Ghi nhớ

Đệ quy đuôi là cấu trúc trong đó lời gọi đệ quy là công việc cuối cùng của hàm trên đường thực thi tương ứng. Để giảm bộ nhớ ngăn xếp, cần thêm một điều kiện ở cấp thực thi: runtime hoặc trình biên dịch phải loại bỏ khung lời gọi cũ, hoặc ngôn ngữ phải bảo đảm proper tail recursion.

Biến tích lũy có thể đưa phép tính đang chờ vào trạng thái truyền giữa các lời gọi, như giai thừa và tổng từ 1 đến n. Tuy nhiên, tối ưu đuôi không tự làm giảm số bước, không chứng minh thuật toán kết thúc và không loại bỏ bộ nhớ heap hay dữ liệu đầu ra. Khi phân tích, hãy tách riêng độ sâu lời gọi, bộ nhớ ngăn xếp, bộ nhớ heap, kích thước trạng thái tích lũy và chi phí thời gian; chỉ kết luận \(O(1)\) cho phần bộ nhớ thực sự được runtime tái sử dụng.
