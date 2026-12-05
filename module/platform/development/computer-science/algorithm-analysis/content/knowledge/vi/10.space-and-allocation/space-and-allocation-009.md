# Không gian và cấp phát

## Thuật toán tại chỗ và quy ước cho bộ nhớ ngăn xếp

Một thuật toán có thể chạy nhanh nhưng vẫn cần quá nhiều bộ nhớ phụ để xử lý đầu vào lớn. Khi phân tích bộ nhớ, ta cần phân biệt dữ liệu đầu vào, kết quả đầu ra và vùng nhớ mà thuật toán dùng tạm trong quá trình thực hiện. Một thuật toán **tại chỗ** (in-place) thường xử lý trực tiếp trên vùng dữ liệu đầu vào và chỉ dùng một lượng bộ nhớ phụ rất nhỏ.

Tuy nhiên, việc một thuật toán chỉ khai báo vài biến tạm không đủ để kết luận nó dùng O(1) bộ nhớ phụ. Nếu thuật toán gọi đệ quy, mỗi lời gọi đang hoạt động có thể cần một khung ngăn xếp riêng. Độ sâu đệ quy có thể làm tổng bộ nhớ ngăn xếp tăng theo kích thước đầu vào. Vì vậy, khi đánh giá thuật toán tại chỗ, phải nói rõ quy ước có tính bộ nhớ ngăn xếp vào bộ nhớ phụ hay không.

Bài học thuộc chương **Không gian và cấp phát** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Phân biệt bộ nhớ đầu vào, đầu ra và bộ nhớ phụ.
- Giải thích các cách dùng thuật ngữ thuật toán tại chỗ và điều kiện để một thuật toán được xem là in-place.
- Phân tích bộ nhớ phụ theo số biến tạm, vùng cấp phát và dữ liệu còn sống đồng thời.
- Mô tả vai trò của ngăn xếp lời gọi và khung ngăn xếp trong mô hình trừu tượng.
- Tính bộ nhớ ngăn xếp theo độ sâu đệ quy và kích thước khung của từng lời gọi.
- So sánh cách cài đặt đệ quy với cách cài đặt lặp hoặc dùng ngăn xếp tường minh.
- Nhận diện trường hợp đệ quy làm tăng bộ nhớ dù mỗi lời gọi chỉ dùng ít biến cục bộ.
- Trình bày rõ quy ước bộ nhớ khi công bố độ phức tạp không gian.

## 1. Các loại bộ nhớ trong phân tích thuật toán

Khi một thuật toán nhận đầu vào kích thước n, tổng bộ nhớ được sử dụng có thể gồm nhiều thành phần. Một cách phân loại hữu ích là:

1. **Bộ nhớ đầu vào:** nơi lưu dữ liệu mà thuật toán cần xử lý, chẳng hạn mảng n phần tử.
2. **Bộ nhớ đầu ra:** nơi lưu kết quả được tạo ra, chẳng hạn một mảng mới hoặc danh sách các đáp án.
3. **Bộ nhớ phụ:** vùng nhớ bổ sung mà thuật toán sử dụng trong khi xử lý, không tính phần lưu trữ đầu vào theo quy ước thông dụng.
4. **Bộ nhớ ngăn xếp:** vùng phục vụ lời gọi hàm, biến cục bộ, thông tin trở về và trạng thái thực thi; đây thường là một thành phần của bộ nhớ phụ.
5. **Bộ nhớ cấp phát động:** vùng được yêu cầu trong lúc chạy, thường được quản lý qua heap hoặc cơ chế cấp phát của môi trường thực thi.

Các nhóm này là cách phân tích khái niệm. Trên một hệ thống cụ thể, trình biên dịch, máy ảo và hệ điều hành có thể tổ chức bộ nhớ khác nhau. Mục tiêu của phân tích thuật toán là đếm lượng bộ nhớ cần thiết theo kích thước đầu vào, không phụ thuộc vào một địa chỉ hay bố trí vật lý cụ thể.

### 1.1. Tổng bộ nhớ và bộ nhớ phụ

Giả sử thuật toán nhận một mảng A có n phần tử và tạo ra mảng kết quả B cũng có n phần tử.

- A chiếm Θ(n) bộ nhớ đầu vào.
- B chiếm Θ(n) bộ nhớ đầu ra.
- Các biến chỉ số và biến tạm có thể chỉ chiếm Θ(1) bộ nhớ phụ.

Nếu chỉ báo bộ nhớ phụ, ta có thể nói thuật toán dùng Θ(1) bộ nhớ phụ, dù tổng lượng bộ nhớ mà chương trình đang giữ có thể là Θ(n) do A và B.

Vì vậy, phát biểu “thuật toán dùng O(1) bộ nhớ” cần nêu quy ước. Nó có thể có nghĩa:

- O(1) bộ nhớ phụ, không tính vùng lưu đầu vào và có thể không tính đầu ra; hoặc
- O(1) tổng bộ nhớ, một yêu cầu mạnh hơn và hiếm khi đúng với thuật toán phải lưu đầu vào kích thước n.

Trong phân tích thuật toán, thuật ngữ auxiliary space thường chỉ bộ nhớ phụ ngoài dữ liệu đầu vào. Một số bài toán còn tách riêng bộ nhớ đầu ra. Hãy nêu rõ cách tính trước khi so sánh hai thuật toán.

### 1.2. Bộ nhớ phụ không chỉ là số biến khai báo

Một biến nguyên thường chiếm một lượng từ cố định trong mô hình máy tính thông dụng. Nhưng một biến tham chiếu có thể trỏ đến một mảng hoặc cấu trúc dữ liệu lớn được cấp phát ở nơi khác.

Ví dụ:

    temp = new Array(n)

Mã nguồn chỉ khai báo một biến temp, nhưng vùng mảng được cấp phát có n phần tử và chiếm Θ(n) bộ nhớ.

Ngược lại:

    temp = A

có thể chỉ tạo một tham chiếu đến cùng vùng dữ liệu A, không sao chép toàn bộ mảng. Tuy nhiên, nếu sau đó thao tác tạo bản sao, lát cắt hoặc cấu trúc mới, bộ nhớ có thể tăng.

Khi phân tích, hãy đếm vùng dữ liệu thực sự được tạo hoặc giữ, không đếm đơn thuần số tên biến trong mã nguồn.

## 2. Thuật toán tại chỗ là gì?

Thuật toán tại chỗ xử lý dữ liệu trực tiếp trên vùng lưu trữ đầu vào và chỉ dùng một lượng bộ nhớ phụ nhỏ so với kích thước dữ liệu.

Một định nghĩa thường dùng trong phân tích cơ bản là:

\[
S_{\mathrm{aux}}(n)=O(1)
\]

trong đó S_aux là bộ nhớ phụ, không tính vùng lưu đầu vào. Theo quy ước chặt này, một thuật toán tại chỗ dùng số lượng từ cố định các biến tạm, chỉ số và tham chiếu, không tạo thêm cấu trúc tăng theo n.

Tuy nhiên, có tài liệu dùng thuật ngữ in-place theo nghĩa rộng hơn, cho phép một lượng bộ nhớ phụ nhỏ như O(log n), đặc biệt khi bỏ qua ngăn xếp đệ quy hoặc xem nó là chi phí riêng. Vì cách dùng không hoàn toàn thống nhất, nên báo cáo tốt cần ghi cụ thể:

- Bộ nhớ đầu vào có được tính hay không.
- Bộ nhớ đầu ra có được tính hay không.
- Ngăn xếp lời gọi có được tính vào bộ nhớ phụ hay không.
- Mức bộ nhớ phụ là O(1), O(log n), hay một hàm khác.

### 2.1. Ví dụ đảo ngược mảng tại chỗ

Có thể đảo ngược mảng bằng cách đổi chỗ phần tử ở hai đầu, sau đó tiến dần vào giữa.

    reverse(A):
        left = 0
        right = length(A) - 1

        while left < right:
            temp = A[left]
            A[left] = A[right]
            A[right] = temp

            left = left + 1
            right = right - 1

Thuật toán chỉ dùng ba biến phụ có kích thước cố định: left, right và temp. Mỗi lượt đổi chỗ hai phần tử ngay trong A. Không tạo mảng thứ hai.

- Thời gian: Θ(n), vì có khoảng n/2 lần đổi chỗ.
- Bộ nhớ phụ: Θ(1).
- Bộ nhớ đầu vào: Θ(n), được giữ nguyên kích thước nhưng nội dung thay đổi.

Theo quy ước không tính đầu vào, đây là thuật toán tại chỗ với bộ nhớ phụ hằng số.

### 2.2. Ví dụ đổi chỗ hai phần tử

Một phép đổi chỗ có thể dùng biến tạm:

    temp = A[i]
    A[i] = A[j]
    A[j] = temp

Ba biến hoặc giá trị được dùng trong một lượng cố định bộ nhớ. Nếu phần tử có kích thước cố định trong mô hình đang xét, phép đổi chỗ cần O(1) bộ nhớ phụ.

Một số ngôn ngữ có phép đổi chỗ trực tiếp hoặc hỗ trợ hoán đổi qua tham chiếu. Dù cú pháp khác nhau, câu hỏi phân tích vẫn là có tạo thêm bản sao kích thước phụ thuộc n hay không.

### 2.3. Thuật toán tại chỗ có thể thay đổi đầu vào

Tính tại chỗ thường đi kèm việc sửa đổi dữ liệu đầu vào. Điều này có thể tiết kiệm bộ nhớ, nhưng cũng thay đổi hợp đồng của hàm.

Nếu người gọi cần giữ nguyên mảng ban đầu, họ có thể phải sao chép mảng trước khi gọi thuật toán:

    copy = clone(A)
    reverse(copy)

Khi đó, bản thân reverse vẫn có thể dùng O(1) bộ nhớ phụ trên mảng copy, nhưng toàn bộ quy trình có thêm Θ(n) bộ nhớ cho bản sao.

Cần phân biệt độ phức tạp của hàm được phân tích với độ phức tạp của quy trình bao quanh nó.

## 3. Những điều không đồng nghĩa với tại chỗ

### 3.1. Không tạo mảng mới chưa chắc là O(1) bộ nhớ phụ

Một thuật toán có thể không tạo mảng phụ nhưng vẫn dùng ngăn xếp đệ quy sâu hoặc một cấu trúc dữ liệu khác tăng theo n.

Ví dụ:

    function visit(i):
        if i == n:
            return
        visit(i + 1)

Hàm không tạo mảng mới và mỗi lời gọi chỉ dùng một biến chỉ số. Nhưng có n + 1 lời gọi đang hoạt động trước khi chạm điều kiện dừng. Nếu mỗi khung ngăn xếp chiếm O(1) bộ nhớ, tổng bộ nhớ ngăn xếp là Θ(n).

Vì vậy, nếu tính stack space vào bộ nhớ phụ, thuật toán này không dùng O(1) bộ nhớ phụ.

### 3.2. Sửa dữ liệu đầu vào không tự động chứng minh thuật toán tại chỗ

Một thuật toán có thể sửa A nhưng đồng thời tạo một bảng băm kích thước n. Nó vẫn thay đổi dữ liệu tại chỗ, nhưng bộ nhớ phụ của bảng băm là Θ(n).

Tính tại chỗ không chỉ nói rằng đầu vào bị thay đổi. Nó nói về lượng bộ nhớ bổ sung cần thiết.

### 3.3. Đầu ra có thể chiếm nhiều bộ nhớ

Một thuật toán có thể dùng O(1) bộ nhớ làm việc nhưng phải trả về n kết quả. Nếu đầu ra được tính vào tổng bộ nhớ, thuật toán vẫn cần Θ(n) bộ nhớ cho kết quả.

Ví dụ, tạo một danh sách chứa mọi số từ 1 đến n cần Θ(n) bộ nhớ đầu ra, ngay cả khi mỗi số được tính bằng một lượng biến tạm hằng số.

Khi nói “O(1) bộ nhớ phụ”, cần nói rõ đầu ra được loại khỏi phép đếm hay không.

## 4. Bộ nhớ ngăn xếp và khung ngăn xếp

Khi một hàm được gọi, chương trình phải lưu đủ trạng thái để tiếp tục thực hiện sau khi hàm kết thúc. Mô hình gọi hàm phổ biến sử dụng một vùng nhớ có tổ chức theo nguyên tắc ngăn xếp: lời gọi mới được đưa lên đỉnh, lời gọi kết thúc được lấy khỏi đỉnh.

Mỗi lời gọi đang hoạt động thường được mô hình hóa bằng một **khung ngăn xếp** (stack frame). Một khung có thể chứa:

- Tham số hoặc thông tin cần để truy cập tham số.
- Biến cục bộ cần lưu trong bộ nhớ.
- Địa chỉ hoặc thông tin quay về nơi gọi.
- Các thanh ghi cần lưu và khôi phục.
- Giá trị tạm hoặc vùng spill khi không đủ thanh ghi.
- Thông tin quản lý môi trường thực thi.

Đây là mô hình trừu tượng để phân tích. Trình biên dịch có thể giữ một số giá trị trong thanh ghi, loại bỏ biến không cần thiết, gộp khung hoặc tối ưu lời gọi. Ngôn ngữ và nền tảng cũng có quy ước gọi hàm khác nhau. Không nên giả định một khung luôn có đúng một bố cục hoặc kích thước cố định trên mọi hệ thống.

### 4.1. Độ sâu ngăn xếp

Độ sâu ngăn xếp là số lời gọi đang hoạt động cùng lúc.

Nếu một hàm gọi đệ quy chính nó trước khi lời gọi hiện tại kết thúc, lời gọi mới được thêm vào trạng thái đang hoạt động. Khi lời gọi sâu nhất kết thúc, các lời gọi trước đó mới tiếp tục và lần lượt kết thúc.

Ví dụ:

    function countdown(n):
        if n == 0:
            return
        countdown(n - 1)

Khi gọi countdown(n), có các lời gọi với đối số n, n - 1, ..., 0. Số lời gọi đồng thời là n + 1, nên độ sâu là Θ(n).

Nếu mỗi khung chiếm O(1) bộ nhớ, tổng bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

### 4.2. Kích thước mỗi khung

Nếu mỗi lời gọi có kích thước khung bị chặn bởi một hằng số C, và độ sâu tối đa là d(n), thì:

\[
S_{\mathrm{stack}}(n)=O(d(n))
\]

Nếu kích thước khung thay đổi theo mức đệ quy i, cần cộng kích thước của tất cả khung đang hoạt động:

\[
S_{\mathrm{stack}}(n)
=
\sum_{i\in\text{các lời gọi đang hoạt động}}s_i
\]

Ví dụ, nếu khung ở mức i chứa một vùng cục bộ kích thước Θ(i), tổng trên d mức có thể là:

\[
\sum_{i=1}^{d}\Theta(i)=\Theta(d^2)
\]

Vì vậy, công thức O(d) chỉ áp dụng khi kích thước mỗi khung là O(1). Không được suy ra bộ nhớ ngăn xếp chỉ từ độ sâu mà bỏ qua dữ liệu cục bộ của mỗi lời gọi.

### 4.3. Bộ nhớ ngăn xếp là bộ nhớ đồng thời

Khi một lời gọi trả về, khung của nó có thể được thu hồi hoặc tái sử dụng. Vì vậy, bộ nhớ ngăn xếp thường được phân tích theo lượng trạng thái còn sống đồng thời ở thời điểm đỉnh, không cộng mọi khung từng được tạo trong suốt quá trình chạy.

Ví dụ, một hàm gọi một hàm phụ rồi chờ hàm phụ trả về. Trong lúc hàm phụ chạy, khung của hàm gọi vẫn còn hoạt động. Sau khi hàm phụ kết thúc, khung của nó không còn cần thiết.

Ngược lại, nếu một hàm gọi đệ quy trước khi kết thúc, khung của lời gọi trước vẫn còn sống trong khi lời gọi sau hoạt động. Độ sâu đệ quy quyết định số khung đồng thời.

## 5. Tính bộ nhớ cho đệ quy tuyến tính

Xét giai thừa đệ quy:

    function factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Mỗi lời gọi chờ kết quả từ lời gọi factorial(n - 1). Vì vậy, các khung chưa thể giải phóng cho đến khi lời gọi sâu nhất trả về.

Độ sâu đệ quy là Θ(n). Mỗi khung chứa một lượng thông tin hằng số trong mô hình đơn giản. Do đó:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

Thời gian chạy cũng là Θ(n), nhưng hai kết quả xuất phát từ hai phép đếm khác nhau:

- Thời gian: có n lời gọi và mỗi lời gọi thực hiện O(1) công việc ngoài lời gọi con.
- Bộ nhớ: có Θ(n) khung đang hoạt động đồng thời ở độ sâu lớn nhất.

Nếu viết phiên bản lặp:

    function factorial_iterative(n):
        result = 1
        for i = 2 to n:
            result = result * i
        return result

Phiên bản lặp dùng một biến result và chỉ số i. Theo mô hình số nguyên có kích thước từ cố định, bộ nhớ phụ là Θ(1). Nếu kết quả là số nguyên lớn có số bit tăng theo n, phải tính thêm bộ nhớ biểu diễn kết quả; mô hình từ cố định không còn đủ.

### 5.1. Đệ quy nhánh đôi và số lời gọi đồng thời

Một cây đệ quy có thể tạo ra rất nhiều lời gọi tổng cộng nhưng không nhất thiết giữ tất cả lời gọi đó trên ngăn xếp cùng lúc.

Ví dụ:

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Số lời gọi tổng cộng tăng theo hàm mũ, nhưng độ sâu đường gọi dài nhất chỉ là Θ(n). Khi thực hiện đệ quy theo cách tuần tự như mã trên, các lời gọi của nhánh thứ nhất hoàn tất trước khi nhánh thứ hai của lời gọi cha được thực hiện. Vì vậy, bộ nhớ ngăn xếp là Θ(n), không phải bằng tổng số nút của cây đệ quy.

Điều này minh họa sự khác biệt giữa:

- Tổng số lời gọi được tạo trong toàn bộ quá trình.
- Số lời gọi đang hoạt động đồng thời ở thời điểm cao nhất.

Thời gian thường phụ thuộc tổng công việc; bộ nhớ ngăn xếp phụ thuộc độ sâu và kích thước các khung đang sống.

## 6. Đệ quy đuôi và tối ưu hóa lời gọi đuôi

Một lời gọi đệ quy là đệ quy đuôi nếu kết quả của lời gọi đó được trả về trực tiếp, không còn phép tính nào cần thực hiện trong lời gọi hiện tại sau khi lời gọi con kết thúc.

Ví dụ:

    function factorial_tail(n, acc):
        if n <= 1:
            return acc
        return factorial_tail(n - 1, n * acc)

Lời gọi đệ quy là thao tác cuối cùng của nhánh. Một số ngôn ngữ hoặc trình biên dịch có thể tối ưu lời gọi đuôi bằng cách tái sử dụng khung hiện tại, biến quá trình thành dạng lặp về mặt sử dụng ngăn xếp.

Tuy nhiên, tối ưu hóa lời gọi đuôi không được bảo đảm trong mọi ngôn ngữ và mọi chế độ biên dịch. Nếu môi trường không cam kết tối ưu này, ta vẫn phải tính độ sâu ngăn xếp Θ(n) cho cách cài đặt đệ quy trên.

Không nên kết luận một hàm dùng O(1) bộ nhớ chỉ vì lời gọi đệ quy nằm ở vị trí cuối cùng. Hãy dựa vào bảo đảm của ngôn ngữ hoặc môi trường thực thi, hoặc chuyển sang vòng lặp nếu cần bảo đảm rõ ràng.

### 6.1. Chuyển đệ quy đuôi thành vòng lặp

Có thể viết factorial_tail thành:

    function factorial_loop(n):
        acc = 1
        while n > 1:
            acc = acc * n
            n = n - 1
        return acc

Phiên bản lặp giữ trạng thái trong một số biến cố định. Nếu mỗi biến chiếm lượng bộ nhớ cố định, bộ nhớ phụ điều khiển là Θ(1).

Phép chuyển này không chỉ giảm nguy cơ tràn ngăn xếp mà còn làm quy ước bộ nhớ rõ hơn. Tuy nhiên, với các thuật toán mà mỗi lời gọi cần quay lại để xử lý nhiều công việc sau lời gọi con, chuyển sang vòng lặp có thể cần một ngăn xếp tường minh để lưu trạng thái.

## 7. Đệ quy chia để trị và bộ nhớ ngăn xếp

Độ sâu đệ quy phụ thuộc vào cách chia bài toán, không chỉ phụ thuộc số lời gọi tổng cộng.

### 7.1. Chia đôi bài toán

Một thuật toán chia bài toán kích thước n thành các bài toán kích thước khoảng n/2 thường có độ sâu đệ quy Θ(log n), nếu mỗi nhánh đi sâu theo một chuỗi kích thước giảm một nửa.

Nếu tại mỗi mức chỉ có một lời gọi con đang hoạt động theo một nhánh, mỗi khung O(1), thì:

\[
S_{\mathrm{stack}}(n)=\Theta(\log n)
\]

Ví dụ, tìm kiếm nhị phân đệ quy có thể gọi tiếp trên nửa mảng. Độ sâu là Θ(log n), và bộ nhớ ngăn xếp cũng là Θ(log n) theo mô hình khung hằng số.

### 7.2. Tìm kiếm nhị phân đệ quy và lặp

Phiên bản đệ quy:

    function binary_search(A, low, high, target):
        if low > high:
            return -1

        mid = floor((low + high) / 2)

        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, low, mid - 1, target)
        return binary_search(A, mid + 1, high, target)

Mỗi lần gọi giảm kích thước đoạn tìm kiếm gần một nửa. Độ sâu O(log n), do đó bộ nhớ ngăn xếp O(log n).

Phiên bản lặp:

    function binary_search_iterative(A, target):
        low = 0
        high = length(A) - 1

        while low <= high:
            mid = floor((low + high) / 2)

            if A[mid] == target:
                return mid
            if target < A[mid]:
                high = mid - 1
            else:
                low = mid + 1

        return -1

Phiên bản lặp chỉ giữ low, high và mid, nên dùng O(1) bộ nhớ phụ. Cả hai có thời gian O(log n), nhưng khác nhau về bộ nhớ ngăn xếp.

### 7.3. Nhiều lời gọi con nhưng chỉ một nhánh đang chạy

Một hàm có thể gọi hai lời gọi con theo thứ tự:

    left_result = solve(left_part)
    right_result = solve(right_part)
    return combine(left_result, right_result)

Khi solve(left_part) đang chạy, khung hiện tại và các khung bên trái còn sống. Sau khi nhánh trái hoàn tất, nó trả về; lúc solve(right_part) chạy, các khung của nhánh trái thường đã được thu hồi. Độ sâu tối đa được xác định bởi đường đi sâu nhất, cộng các khung cha còn chờ.

Nếu hai nhánh được thực hiện tuần tự, không cộng bộ nhớ của hai cây con như thể chúng cùng tồn tại. Nếu hai nhánh được thực hiện song song, bộ nhớ đỉnh có thể tăng vì nhiều nhánh hoạt động đồng thời.

## 8. Ngăn xếp tường minh thay cho đệ quy

Một thuật toán đệ quy có thể được mô phỏng bằng cấu trúc ngăn xếp do chương trình quản lý. Thay vì để cơ chế gọi hàm lưu trạng thái, ta lưu trạng thái trong một cấu trúc dữ liệu.

Ví dụ, duyệt cây theo chiều sâu có thể viết đệ quy:

    function preorder(node):
        if node == null:
            return
        visit(node)
        preorder(node.left)
        preorder(node.right)

Hoặc dùng ngăn xếp tường minh:

    function preorder_iterative(root):
        if root == null:
            return

        stack = [root]

        while stack is not empty:
            node = stack.pop()
            visit(node)

            if node.right != null:
                stack.push(node.right)
            if node.left != null:
                stack.push(node.left)

Hai cách đều cần lưu trạng thái các nút đang chờ xử lý. Phiên bản đệ quy dùng call stack; phiên bản lặp dùng cấu trúc stack rõ ràng trong bộ nhớ phụ.

Nếu cây có chiều cao h, ngăn xếp của duyệt DFS có thể cần O(h) phần tử trong một cách cài đặt phù hợp. Với cây lệch, h có thể là Θ(n); với cây cân bằng, h là Θ(log n).

Chuyển đệ quy sang ngăn xếp tường minh không tự động làm giảm bộ nhớ. Nó giúp kiểm soát cấu trúc lưu trạng thái, giới hạn kích thước, thứ tự xử lý và cách xử lý tràn bộ nhớ.

## 9. Quicksort: thời gian và stack space là hai phép phân tích khác nhau

Quicksort phân hoạch mảng quanh pivot rồi sắp xếp các đoạn con. Bước phân hoạch có thể được thực hiện tại chỗ bằng hai chỉ số và các phép đổi chỗ, không cần mảng phụ kích thước n.

Tuy nhiên, phiên bản đệ quy còn cần lưu các lời gọi xử lý đoạn con. Vì thế, cần tách:

- Bộ nhớ của bước partition.
- Bộ nhớ ngăn xếp của các lời gọi quicksort.
- Tổng bộ nhớ phụ đỉnh.

### 9.1. Phân hoạch tại chỗ

Một bước partition thường dùng các chỉ số trái, phải, pivot và biến tạm để đưa phần tử nhỏ hơn pivot về một phía, phần tử lớn hơn về phía còn lại.

Nếu chỉ dùng số biến cố định và đổi chỗ trực tiếp trong mảng, partition có O(1) bộ nhớ phụ.

### 9.2. Độ sâu đệ quy phụ thuộc cách chia

Nếu pivot chia mảng thành hai phần gần bằng nhau, độ sâu đệ quy là O(log n). Nếu pivot liên tục tạo ra một phần có kích thước n - 1 và phần kia rỗng, độ sâu có thể là Θ(n).

Do đó, phiên bản đệ quy chuẩn có thể có:

- Bộ nhớ ngăn xếp O(log n) trong trường hợp chia cân bằng.
- Bộ nhớ ngăn xếp O(n) trong trường hợp chia lệch liên tục.

Thời gian cũng phụ thuộc chất lượng phân hoạch, nhưng không được đồng nhất thời gian với stack space. Một phân tích thời gian O(n log n) kỳ vọng không tự động chứng minh mọi lần chạy chỉ dùng O(log n) ngăn xếp.

### 9.3. Giới hạn độ sâu bằng cách đệ quy nhánh nhỏ hơn

Một kỹ thuật là luôn đệ quy trên phân đoạn nhỏ hơn và dùng vòng lặp để tiếp tục xử lý phân đoạn lớn hơn.

    quicksort(A, low, high):
        while low < high:
            pivot_index = partition(A, low, high)

            left_size = pivot_index - low
            right_size = high - pivot_index

            if left_size < right_size:
                quicksort(A, low, pivot_index - 1)
                low = pivot_index + 1
            else:
                quicksort(A, pivot_index + 1, high)
                high = pivot_index - 1

Mỗi lời gọi đệ quy xử lý một phân đoạn không lớn hơn khoảng một nửa phân đoạn hiện tại. Vì vậy, độ sâu ngăn xếp được giới hạn bởi O(log n), ngay cả khi phân hoạch rất lệch. Vòng lặp tiếp tục xử lý phía lớn hơn mà không tạo thêm khung đệ quy cho phía đó.

Kỹ thuật này kiểm soát bộ nhớ ngăn xếp. Nó không thay đổi bản chất của partition và không bảo đảm thời gian quicksort luôn O(n log n); nếu pivot liên tục lệch, thời gian xấu nhất vẫn có thể là Θ(n²).

## 10. Quy ước tính bộ nhớ ngăn xếp

Có nhiều cách báo cáo độ phức tạp không gian. Để tránh hiểu nhầm, cần nói rõ quy ước.

### 10.1. Quy ước tính stack space vào bộ nhớ phụ

Theo quy ước đầy đủ thường dùng trong phân tích tài nguyên, mọi khung lời gọi còn hoạt động đều là bộ nhớ phụ. Khi đó:

- Hàm lặp với một số biến cố định: O(1).
- Đệ quy tuyến tính có độ sâu n và khung O(1): O(n).
- Đệ quy chia đôi với độ sâu log n và khung O(1): O(log n).
- Đệ quy có mảng cục bộ kích thước n ở mỗi khung: cần cộng vùng cục bộ của tất cả khung đang hoạt động.

Đây là cách phù hợp khi muốn ước lượng lượng bộ nhớ chương trình cần giữ trong lúc thực thi.

### 10.2. Quy ước tách stack space thành mục riêng

Một số tài liệu ghi “bộ nhớ phụ O(1)” cho phần dữ liệu làm việc tường minh và báo “ngăn xếp đệ quy O(log n)” ở dòng riêng.

Cách trình bày này có thể hữu ích để so sánh cấu trúc dữ liệu phụ với chi phí điều khiển của đệ quy. Tuy nhiên, không được bỏ qua stack space khi đánh giá tổng bộ nhớ đỉnh.

Ví dụ, thuật toán tìm kiếm nhị phân đệ quy có thể được mô tả:

- Bộ nhớ làm việc ngoài ngăn xếp: O(1).
- Ngăn xếp đệ quy: O(log n).
- Tổng bộ nhớ phụ nếu tính cả ngăn xếp: O(log n).

### 10.3. Không được mặc định trình biên dịch sẽ loại bỏ khung

Một trình biên dịch có thể tối ưu:

- Loại bỏ biến cục bộ không cần thiết.
- Giữ giá trị trong thanh ghi.
- Nội tuyến một hàm nhỏ.
- Tối ưu lời gọi đuôi nếu môi trường cho phép.
- Tái sử dụng vùng nhớ sau khi giá trị hết thời gian sống.

Những tối ưu này ảnh hưởng đến kích thước thực tế của khung. Nhưng phân tích thuật toán nên dựa trên bảo đảm của mô hình hoặc nền tảng đã chọn. Nếu không có cam kết tối ưu đệ quy đuôi, hãy tính độ sâu đệ quy như bình thường.

## 11. Độ sâu đệ quy, kích thước khung và bộ nhớ đỉnh

Một công thức tổng quát cho bộ nhớ ngăn xếp tại thời điểm t là:

\[
S_{\mathrm{stack}}(t)
=
\sum_{f\in A(t)}s(f)
\]

Trong đó A(t) là tập các lời gọi đang hoạt động tại thời điểm t và s(f) là kích thước khung của lời gọi f.

Bộ nhớ ngăn xếp đỉnh là:

\[
S_{\mathrm{stack}}^{\max}
=
\max_t S_{\mathrm{stack}}(t)
\]

Nếu mọi khung đều có kích thước không quá C và độ sâu tối đa là d(n), ta có:

\[
S_{\mathrm{stack}}^{\max}\le C\,d(n)=O(d(n))
\]

Nếu mỗi khung có kích thước ít nhất một hằng số dương và độ sâu đạt d(n), ta cũng có cận dưới Ω(d(n)); khi đó bộ nhớ là Θ(d(n)).

### 11.1. Ví dụ khung có dữ liệu cục bộ tăng theo n

Giả sử mỗi lời gọi tạo một mảng cục bộ kích thước n:

    function recurse(k):
        local = new Array(n)
        if k == 0:
            return
        recurse(k - 1)

Nếu độ sâu là d, mỗi khung giữ một mảng Θ(n) cho đến khi lời gọi con kết thúc. Bộ nhớ ngăn xếp cộng với các mảng cục bộ có thể là:

\[
S(n,d)=\Theta(nd)
\]

Nếu d = Θ(n), tổng có thể là Θ(n²). Đây là lý do phải xem xét dữ liệu còn sống ở từng khung, không chỉ đếm số khung.

Trong một ngôn ngữ cụ thể, mảng cục bộ có thể được cấp phát trên heap thay vì stack. Dù vị trí vật lý khác nhau, nếu mỗi lời gọi giữ một mảng riêng còn sống đồng thời, tổng bộ nhớ vẫn phải được tính.

### 11.2. Dữ liệu dùng chung qua tham chiếu

Nếu các lời gọi cùng nhận một tham chiếu đến mảng A thay vì sao chép mảng, mỗi khung có thể chỉ lưu tham chiếu O(1). Mảng A chỉ được tính một lần.

Ví dụ:

    function search_range(A, low, high):
        ...
        search_range(A, new_low, new_high)

Việc truyền A theo tham chiếu hoặc theo cơ chế không sao chép giúp tránh tạo một bản sao n phần tử ở mỗi lời gọi. Tuy nhiên, ngôn ngữ có thể có quy tắc truyền tham số khác nhau; cần kiểm tra liệu dữ liệu lớn có bị sao chép hay không.

## 12. Ngăn xếp có giới hạn và nguy cơ tràn

Ngăn xếp thường có giới hạn dung lượng do môi trường thực thi, hệ điều hành, luồng hoặc cấu hình runtime. Nếu đệ quy quá sâu hoặc khung quá lớn, chương trình có thể vượt giới hạn và gặp lỗi tràn ngăn xếp.

Các nguyên nhân thường gặp:

- Đệ quy không có điều kiện dừng đúng.
- Độ sâu đệ quy tuyến tính trên đầu vào rất lớn.
- Mỗi khung chứa nhiều biến hoặc vùng dữ liệu lớn.
- Đệ quy phân nhánh tạo ra đường gọi sâu.
- Kích thước stack của luồng nhỏ hơn giả định.

### 12.1. Ước lượng thô

Nếu mỗi khung chiếm trung bình s byte và độ sâu tối đa là d, bộ nhớ ngăn xếp xấp xỉ:

\[
M_{\mathrm{stack}}\approx s\,d
\]

Đây chỉ là ước lượng. Kích thước khung thực tế phụ thuộc trình biên dịch, ABI, tối ưu hóa, kiểu dữ liệu, thanh ghi và runtime.

Phân tích tiệm cận cho biết xu hướng theo n; để đánh giá giới hạn thực tế, cần xem cấu hình môi trường và đo hoặc kiểm tra mã máy khi thật sự cần.

### 12.2. Cách giảm nguy cơ

- Chuyển đệ quy tuyến tính thành vòng lặp khi trạng thái có thể biểu diễn bằng một số biến cố định.
- Dùng ngăn xếp tường minh khi cần kiểm soát số phần tử và xử lý lỗi cấp phát.
- Giới hạn độ sâu đầu vào nếu hợp đồng bài toán cho phép.
- Với chia để trị, chọn thứ tự gọi đệ quy để kiểm soát nhánh đang được giữ trên stack.
- Kiểm tra điều kiện dừng và tiến triển của tham số đệ quy.

Không nên loại bỏ đệ quy chỉ vì nó tồn tại. Đệ quy có thể làm thuật toán rõ ràng và dễ chứng minh hơn. Quyết định cần dựa trên độ sâu, kích thước khung, giới hạn môi trường và yêu cầu bộ nhớ.

## 13. So sánh thuật toán tại chỗ và thuật toán dùng bộ nhớ phụ

| Thuật toán hoặc cách cài đặt | Bộ nhớ phụ thường gặp | Ghi chú |
|---|---:|---|
| Đảo mảng bằng hai đầu | O(1) | Đổi chỗ trực tiếp trên đầu vào |
| Selection sort lặp | O(1) | Chỉ dùng chỉ số và biến tạm |
| Heapsort lặp | O(1) | Heap được biểu diễn ngay trong mảng |
| Merge sort mảng thông thường | O(n) | Cần vùng phụ để trộn |
| Binary search lặp | O(1) | Giữ các chỉ số biên |
| Binary search đệ quy | O(log n) | Ngăn xếp theo độ sâu |
| DFS đệ quy trên cây | O(h) stack | h là chiều cao cây |
| DFS dùng stack tường minh | O(h) đến O(n) | Phụ thuộc cấu trúc và thứ tự đẩy nút |
| Quicksort partition tại chỗ | O(1) cho partition | Chưa tính ngăn xếp của quicksort |
| Quicksort đệ quy chuẩn | O(log n) kỳ vọng, O(n) xấu nhất cho stack | Phụ thuộc độ lệch phân hoạch |

Các giá trị trong bảng là mô hình phổ biến, không phải quy tắc cho mọi biến thể. Ví dụ, merge sort có thể được cài đặt theo cách khác với yêu cầu bộ nhớ khác; DFS có thể giữ nhiều đỉnh chờ hơn chiều cao trong một biến thể cụ thể.

### 13.1. Heapsort tại chỗ

Heapsort xây dựng heap ngay trong mảng đầu vào, sau đó liên tục đưa phần tử lớn nhất về cuối mảng và khôi phục heap trên phần còn lại.

Nếu cài đặt các thao tác sift-down bằng vòng lặp, thuật toán chỉ cần một số biến chỉ số và biến tạm:

- Thời gian: O(n log n).
- Bộ nhớ phụ: O(1).
- Dữ liệu đầu vào: được sắp xếp trực tiếp.

Nếu dùng một hàm sift-down đệ quy, cần cộng thêm ngăn xếp theo độ sâu heap, thường O(log n). Khi muốn bảo đảm O(1) bộ nhớ phụ nghiêm ngặt, dùng phiên bản lặp hoặc ghi rõ stack space riêng.

### 13.2. Merge sort và vùng đệm

Merge sort chia mảng thành các phần nhỏ rồi trộn các phần đã sắp xếp. Với cách cài đặt mảng phổ biến, bước trộn dùng vùng đệm phụ có kích thước Θ(n). Ngoài ra còn có ngăn xếp đệ quy O(log n).

Tổng bộ nhớ phụ vẫn là Θ(n), vì vùng đệm chi phối. Việc giảm stack từ O(log n) xuống O(1) không thay đổi bậc bộ nhớ tổng thể nếu vùng trộn vẫn cần Θ(n).

Đây là ví dụ cho thấy cần xác định thành phần chi phối thay vì chỉ nhìn vào đệ quy.

## 14. Tại chỗ, ổn định và bảo toàn dữ liệu là các thuộc tính khác nhau

Thuật toán tại chỗ không nhất thiết ổn định. Tính ổn định của thuật toán sắp xếp nói rằng các phần tử có khóa bằng nhau giữ nguyên thứ tự tương đối sau khi sắp xếp.

Ví dụ, selection sort tại chỗ thường có thể đổi chỗ một phần tử xa với phần tử nhỏ nhất, làm đảo thứ tự tương đối của các phần tử bằng khóa. Nó dùng O(1) bộ nhớ phụ nhưng không ổn định theo cách cài đặt thông dụng.

Ngược lại, một thuật toán có thể ổn định nhưng cần bộ nhớ phụ Θ(n), như merge sort mảng thông thường.

Cũng cần phân biệt tại chỗ với bảo toàn dữ liệu đầu vào:

- In-place thường cho phép thay đổi đầu vào.
- Không sửa đầu vào thường đòi hỏi tạo bản sao hoặc lưu trạng thái khác.
- Ổn định là thuộc tính về thứ tự tương đối của phần tử có khóa bằng nhau.

Khi chọn thuật toán, hãy xem đồng thời bộ nhớ, tính ổn định, khả năng sửa dữ liệu đầu vào và thời gian chạy.

## 15. Quy trình phân tích bộ nhớ cho thuật toán tại chỗ

Khi đánh giá một thuật toán, hãy làm theo các bước:

1. Xác định kích thước đầu vào và vùng lưu trữ đầu vào.
2. Xác định có tạo đầu ra mới hay không; ghi rõ đầu ra có được tính vào bộ nhớ phụ hay không.
3. Liệt kê các biến tạm, mảng phụ, danh sách, bảng băm và cấu trúc được cấp phát.
4. Kiểm tra dữ liệu nào còn sống đồng thời; không cộng các vùng đã được giải phóng hoặc tái sử dụng.
5. Nếu có đệ quy, xác định độ sâu tối đa và kích thước mỗi khung đang hoạt động.
6. Nếu có lời gọi hàm lồng nhau, tính các khung cha vẫn còn sống trong lúc hàm con chạy.
7. Nếu có ngăn xếp tường minh, đếm số phần tử tối đa mà cấu trúc đó giữ.
8. Cộng các thành phần bộ nhớ phụ đồng thời và lấy bậc chi phối.
9. Nêu rõ quy ước có tính stack space và output space hay không.
10. Nếu cần đánh giá triển khai, kiểm tra giới hạn ngăn xếp, cơ chế cấp phát và tối ưu hóa được môi trường bảo đảm.

Ví dụ, một thuật toán đảo mảng lặp có hai chỉ số và một biến tạm nên dùng Θ(1) bộ nhớ phụ. Nếu thay bằng một hàm đệ quy xử lý hai đầu rồi gọi lại trên đoạn nhỏ hơn, độ sâu có thể Θ(n) nếu mỗi lần chỉ bỏ một phần tử ở hai đầu nhưng độ dài đoạn giảm 2; khi đó stack space là Θ(n). Nếu mỗi lời gọi chia đôi đoạn, độ sâu có thể Θ(log n). Cùng thao tác trên dữ liệu, cách tổ chức điều khiển có thể làm thay đổi đáng kể bộ nhớ đỉnh.

## 16. Những lỗi thường gặp

1. **Chỉ đếm biến khai báo.** Một biến có thể tham chiếu đến mảng lớn được cấp phát động.
2. **Bỏ qua ngăn xếp đệ quy.** Mỗi lời gọi đang hoạt động có thể giữ một khung riêng.
3. **Đồng nhất tổng số lời gọi với số khung đồng thời.** Bộ nhớ stack phụ thuộc độ sâu tối đa, không phải luôn bằng tổng số lời gọi.
4. **Mặc định đệ quy đuôi luôn dùng O(1) stack.** Tối ưu lời gọi đuôi phụ thuộc ngôn ngữ và runtime.
5. **Cho rằng sửa đầu vào là đủ để gọi thuật toán tại chỗ.** Thuật toán vẫn có thể tạo bảng băm hoặc vùng đệm lớn.
6. **Không nêu quy ước về đầu vào và đầu ra.** O(1) bộ nhớ phụ không có nghĩa tổng bộ nhớ chương trình là O(1).
7. **Cộng bộ nhớ của các lời gọi đã kết thúc.** Cần tính dữ liệu còn sống đồng thời tại thời điểm đỉnh.
8. **Bỏ qua kích thước biến cục bộ trong mỗi khung.** Khung chứa mảng lớn có thể làm tổng stack space tăng nhanh hơn độ sâu.
9. **Nghĩ rằng chuyển sang stack tường minh làm giảm bộ nhớ.** Nó thường chỉ chuyển nơi lưu trạng thái từ call stack sang cấu trúc dữ liệu do chương trình quản lý.
10. **Nhầm tại chỗ với ổn định.** Hai thuộc tính mô tả những khía cạnh khác nhau.
11. **Không xét giới hạn stack của môi trường.** Đệ quy sâu có thể tràn stack dù độ phức tạp tiệm cận đã được tính đúng.
12. **Dùng mô hình từ cố định cho dữ liệu lớn mà không nêu giả định.** Số nguyên lớn, chuỗi và đối tượng có kích thước phụ thuộc đầu vào cần được tính theo số byte hoặc số từ phù hợp.

## 17. Bài tập tự kiểm tra

### Bài 1: Đảo mảng tại chỗ

Một thuật toán đảo mảng bằng hai chỉ số trái, phải và một biến tạm. Bộ nhớ phụ là bao nhiêu nếu mỗi phần tử có kích thước cố định?

**Đáp án:**

Thuật toán dùng một số biến cố định và không tạo mảng phụ. Bộ nhớ phụ là Θ(1). Mảng đầu vào vẫn chiếm Θ(n) bộ nhớ và bị thay đổi nội dung.

### Bài 2: Đệ quy tuyến tính

Một hàm gọi chính nó với n - 1 cho đến khi n bằng 0. Mỗi lời gọi dùng một khung O(1). Bộ nhớ ngăn xếp là bao nhiêu?

**Đáp án:**

Có Θ(n) lời gọi đang hoạt động ở độ sâu lớn nhất. Mỗi khung O(1), nên:

\[
S_{\mathrm{stack}}(n)=\Theta(n)
\]

### Bài 3: Tìm kiếm nhị phân đệ quy

Mỗi lời gọi tìm kiếm nhị phân tiếp tục trên nửa đoạn hiện tại. Nếu khung mỗi lời gọi O(1), bộ nhớ ngăn xếp là bao nhiêu?

**Đáp án:**

Kích thước đoạn giảm một nửa mỗi lần, nên độ sâu là Θ(log n). Vì mỗi khung O(1):

\[
S_{\mathrm{stack}}(n)=\Theta(\log n)
\]

### Bài 4: Đầu vào và đầu ra

Một hàm nhận mảng n phần tử và tạo mảng kết quả n phần tử. Ngoài mảng kết quả, hàm chỉ dùng O(1) biến tạm. Hãy nêu bộ nhớ phụ và tổng bộ nhớ theo quy ước thông dụng.

**Đáp án:**

Nếu không tính đầu vào và đầu ra vào bộ nhớ phụ, phần bộ nhớ phụ là O(1). Mảng đầu vào và đầu ra mỗi mảng Θ(n), nên tổng bộ nhớ liên quan đến hai mảng là Θ(n).

### Bài 5: Nhiều lời gọi nhưng stack nông

Một thuật toán tạo cây đệ quy có số lời gọi tổng cộng Θ(2ⁿ), nhưng mỗi lời gọi chỉ đi sâu thêm một mức và hai nhánh được thực hiện tuần tự. Nếu độ sâu tối đa Θ(n) và mỗi khung O(1), bộ nhớ ngăn xếp là bao nhiêu?

**Đáp án:**

Bộ nhớ ngăn xếp phụ thuộc số khung đồng thời ở đường sâu nhất, không phụ thuộc tổng số lời gọi. Vì độ sâu Θ(n), stack space là Θ(n).

### Bài 6: Quicksort

Một phiên bản quicksort partition tại chỗ, nhưng dùng đệ quy chuẩn. Phân tích stack space khi phân hoạch cân bằng và khi phân hoạch liên tục lệch tối đa.

**Đáp án:**

- Cân bằng: độ sâu Θ(log n), stack space Θ(log n).
- Lệch tối đa: độ sâu Θ(n), stack space Θ(n).

Partition có thể dùng O(1) bộ nhớ phụ trong cả hai trường hợp; stack space là thành phần riêng cần cộng vào.

### Bài 7: Đệ quy đuôi

Một hàm đệ quy đuôi có n lời gọi. Có thể luôn kết luận stack space là O(1) không?

**Đáp án:**

Không. Chỉ khi ngôn ngữ hoặc môi trường thực thi bảo đảm tối ưu lời gọi đuôi thì khung có thể được tái sử dụng. Nếu không có bảo đảm đó, phải tính stack space theo độ sâu, có thể là Θ(n).

### Bài 8: Khung chứa mảng

Có d lời gọi đệ quy đang hoạt động. Mỗi lời gọi giữ một mảng riêng có n phần tử còn sống cho đến khi lời gọi con kết thúc. Bộ nhớ cho các mảng cục bộ là bao nhiêu?

**Đáp án:**

Mỗi lời gọi giữ Θ(n) phần tử và có d lời gọi đồng thời. Tổng là:

\[
S(n,d)=\Theta(nd)
\]

Nếu d = Θ(n), bộ nhớ có thể là Θ(n²).

### Bài 9: DFS trên cây

Một cây có chiều cao h. Duyệt DFS đệ quy, mỗi khung O(1). Stack space là bao nhiêu? Nếu cây lệch có h = Θ(n), kết quả thay đổi thế nào?

**Đáp án:**

Stack space là O(h). Với cây cân bằng h = Θ(log n), bộ nhớ ngăn xếp O(log n). Với cây lệch h = Θ(n), bộ nhớ ngăn xếp O(n).

## 18. Kết luận về thuật toán tại chỗ và ngăn xếp

Thuật toán tại chỗ thường được hiểu là thuật toán chỉ cần một lượng bộ nhớ phụ hằng số ngoài dữ liệu đầu vào, nhưng cách dùng thuật ngữ có thể khác giữa các tài liệu. Vì vậy, cần ghi rõ có tính bộ nhớ đầu ra và ngăn xếp đệ quy vào bộ nhớ phụ hay không.

Ngăn xếp lời gọi lưu trạng thái của các hàm đang hoạt động. Nếu mỗi khung có kích thước hằng số, bộ nhớ ngăn xếp tỷ lệ với độ sâu đệ quy. Nếu khung chứa dữ liệu cục bộ lớn, phải cộng kích thước của tất cả khung còn sống đồng thời. Tổng số lời gọi trong toàn bộ quá trình không nhất thiết bằng bộ nhớ ngăn xếp đỉnh.

Khi đánh giá một thuật toán, hãy xem cả cách nó xử lý dữ liệu lẫn cách nó quản lý trạng thái thực thi. Một thuật toán có thể phân hoạch dữ liệu tại chỗ nhưng vẫn dùng nhiều stack space; một phiên bản lặp có thể giữ bộ nhớ phụ hằng số trong khi phiên bản đệ quy cần O(log n) hoặc O(n). Nêu rõ quy ước và tính bộ nhớ đỉnh giúp so sánh các cách cài đặt chính xác hơn.

