# Ngăn xếp lời gọi và độ sâu đệ quy cực đại

Khi một hàm gọi chính nó hoặc gọi hàm khác, chương trình phải lưu thông tin để tiếp tục thực hiện sau khi lời gọi kết thúc. Môi trường thực thi thường quản lý thông tin đó bằng **ngăn xếp lời gọi** (*call stack*). Mỗi lời gọi đang hoạt động chiếm một khung ngăn xếp (*stack frame*). Vì vậy, độ sâu đệ quy cực đại là một yếu tố quan trọng khi phân tích bộ nhớ của thuật toán đệ quy.

Độ sâu đệ quy cho biết có bao nhiêu lời gọi đang chờ hoàn tất cùng lúc. Nó quyết định số khung lời gọi có thể đồng thời nằm trên ngăn xếp. Đại lượng này khác với tổng số lần hàm được gọi trong toàn bộ quá trình chạy: một thuật toán có thể tạo ra rất nhiều lời gọi nối tiếp nhau nhưng chỉ giữ một số lượng nhỏ lời gọi đang hoạt động tại một thời điểm.

## 1. Ngăn xếp lời gọi hoạt động như thế nào?

Ngăn xếp lời gọi là vùng lưu trữ quản lý các lời gọi hàm đang hoạt động theo nguyên tắc vào sau, ra trước (*last in, first out* – LIFO). Khi một hàm được gọi, môi trường thực thi tạo hoặc thiết lập một khung ngăn xếp cho lời gọi đó. Khi hàm trả về, khung tương ứng được thu hồi và luồng điều khiển quay lại vị trí gọi hàm.

Một khung ngăn xếp có thể chứa:

- Địa chỉ hoặc thông tin để tiếp tục thực hiện sau khi hàm trả về.
- Tham số và biến cục bộ của lời gọi.
- Các giá trị thanh ghi hoặc trạng thái cần bảo toàn theo quy ước gọi hàm.
- Thông tin quản lý ngoại lệ, phạm vi và dữ liệu thực thi khác tùy ngôn ngữ, trình biên dịch và môi trường chạy.

Chi tiết bố trí khung không giống nhau trên mọi nền tảng. Trong phân tích thuật toán, ta thường mô hình hóa mỗi khung bằng một lượng bộ nhớ và xem xét có bao nhiêu khung cùng tồn tại ở thời điểm sử dụng bộ nhớ đạt cực đại.

Ví dụ, xét lời gọi lồng nhau:

    def first():
        second()
        finish_first()

    def second():
        third()
        finish_second()

    def third():
        finish_third()

Khi third đang chạy, các lời gọi first và second vẫn chưa hoàn tất. Ngăn xếp có ba khung hoạt động theo thứ tự first, second, third. Sau khi third trả về, khung third được lấy ra; second tiếp tục rồi trả về, cuối cùng first tiếp tục.

## 2. Độ sâu đệ quy và số lời gọi đang hoạt động

**Độ sâu đệ quy** (*recursion depth*) tại một thời điểm là số lời gọi đệ quy của cùng thủ tục đang hoạt động trên một nhánh gọi hiện tại. Độ sâu cực đại của một lần chạy là giá trị lớn nhất của đại lượng này trong suốt lần chạy.

Ký hiệu \(D_A(x)\) là độ sâu đệ quy cực đại khi thuật toán \(A\) xử lý đầu vào cụ thể \(x\). Nếu xét mọi đầu vào hợp lệ có kích thước \(n\), độ sâu xấu nhất là:

\[
D_A(n)=\max_{x\in X_n}D_A(x)
\]

Trong đó \(X_n\) là tập các đầu vào hợp lệ có kích thước \(n\). Nếu không gian đầu vào không hữu hạn hoặc giá trị cực đại không đạt được, có thể dùng supremum thay cho maximum.

Độ sâu đo số lời gọi cùng tồn tại, không đo tổng số lời gọi được tạo ra. Khi một lời gọi con trả về, khung của nó được thu hồi trước khi chương trình tiếp tục ở lời gọi cha. Do đó, các lời gọi được thực hiện lần lượt có thể làm tổng số lời gọi rất lớn mà không làm ngăn xếp tăng tương ứng.

## 3. Từ độ sâu đến bộ nhớ ngăn xếp

Gọi \(F(t)\) là tập các khung đang hoạt động tại thời điểm \(t\), và \(s(f)\) là dung lượng của khung \(f\). Bộ nhớ ngăn xếp cực đại trong một lần chạy có thể được mô hình hóa bằng:

\[
S_{\mathrm{stack}}(x)=\max_t\sum_{f\in F(t)}s(f)
\]

Nếu mỗi mức đệ quy tạo ra nhiều nhất một số hằng khung lời gọi (kể cả các hàm phụ được gọi ở mức đó) và mỗi khung chiếm nhiều nhất một lượng hằng số \(s\), ta có:

\[
S_{\mathrm{stack}}(x)=O(D_A(x))
\]

Nếu mỗi mức đệ quy luôn có ít nhất một khung với kích thước được chặn dưới bởi một hằng số dương, bộ nhớ ngăn xếp cực đại là \(\Theta(D_A(x))\). Đây là giả thiết thường dùng khi mỗi lời gọi chỉ giữ một số lượng cố định tham số và biến cục bộ có kích thước cố định.

Trong trường hợp mỗi khung chứa dữ liệu cục bộ có kích thước phụ thuộc vào đầu vào, chỉ đếm độ sâu là chưa đủ. Phải cộng dung lượng của các khung đang hoạt động. Ví dụ, nếu mỗi lời gọi ở độ sâu \(i\) cấp phát một mảng cục bộ dài \(n/2^i\), tổng bộ nhớ của các mảng đó có thể lớn hơn nhiều so với số khung.

Khi phân tích bộ nhớ phụ, nên tách riêng:

- **Bộ nhớ ngăn xếp:** khung của các lời gọi đang hoạt động.
- **Bộ nhớ heap hoặc vùng cấp phát động:** đối tượng, mảng và cấu trúc được cấp phát trong quá trình chạy.
- **Dữ liệu đầu vào và đầu ra:** bộ nhớ dùng để lưu dữ liệu bài toán, tùy quy ước có được tính vào không gian phụ hay không.

Vì vậy, phát biểu “đệ quy dùng \(O(D)\) bộ nhớ” thường nói về ngăn xếp lời gọi khi mỗi khung có kích thước hằng số. Nó không tự động mô tả toàn bộ bộ nhớ phụ của thuật toán.

## 4. Ví dụ: đệ quy tuyến tính

Xét hàm tính giai thừa:

    def factorial(n):
        if n <= 1:
            return 1
        return n * factorial(n - 1)

Với đầu vào \(n\ge1\), lời gọi factorial(n) tạo chuỗi lời gọi:

\[
factorial(n),\ factorial(n-1),\ \ldots,\ factorial(1)
\]

Các lời gọi chưa thể trả về cho đến khi đạt trường hợp cơ sở. Tại thời điểm sâu nhất, có \(n\) lời gọi đang hoạt động, nếu tính cả lời gọi factorial(1). Do đó:

\[
D(n)=n\in\Theta(n)
\]

Mỗi khung chỉ giữ một số lượng cố định thông tin như tham số và giá trị cần nhân sau khi lời gọi con trả về. Vì vậy, bộ nhớ ngăn xếp là:

\[
S_{\mathrm{stack}}(n)\in\Theta(n)
\]

Hàm thực hiện \(n\) lời gọi và có thời gian \(\Theta(n)\) trong mô hình mỗi phép toán số học có chi phí hằng số. Nếu dùng số nguyên độ dài tùy ý, chi phí phép nhân và lưu kết quả còn phụ thuộc số bit của các giá trị; phân tích thời gian đó cần mô hình chi phí số học riêng.

## 5. Ví dụ: đệ quy chia đôi

Tìm kiếm nhị phân có thể được cài đặt đệ quy. Mỗi lần gọi chỉ tiếp tục trên một nửa khoảng đang xét:

    def binary_search(A, target, left, right):
        if left > right:
            return -1

        mid = (left + right) // 2
        if A[mid] == target:
            return mid
        if target < A[mid]:
            return binary_search(A, target, left, mid - 1)
        return binary_search(A, target, mid + 1, right)

Giả sử mảng có \(n\) phần tử và đã được sắp xếp. Sau mỗi lời gọi, kích thước khoảng tìm kiếm giảm xấp xỉ một nửa. Sau \(k\) lần chia, kích thước còn không quá khoảng \(n/2^k\). Quá trình dừng khi khoảng rỗng hoặc tìm thấy phần tử, nên số lời gọi trên một nhánh là \(O(\log n)\).

Trong trường hợp xấu nhất, độ sâu là:

\[
D(n)\in\Theta(\log n)
\]

Với khung lời gọi có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(\log n)\). Điều này cho thấy một thuật toán có thể dùng thời gian \(\Theta(\log n)\) và đồng thời dùng bộ nhớ ngăn xếp \(\Theta(\log n)\) trong phiên bản đệ quy. Phiên bản lặp có thể giữ các chỉ số trong một số biến cố định và dùng \(O(1)\) bộ nhớ phụ.

## 6. Đệ quy trên cây: độ sâu phụ thuộc chiều cao

Trong duyệt cây, một nút có thể gọi đệ quy để xử lý các nút con. Độ sâu ngăn xếp phụ thuộc vào đường đi dài nhất từ nút gốc đến một nút lá, tức chiều cao \(h\) của cây theo quy ước đo đang dùng.

Với duyệt sâu (*depth-first search*) trên cây:

\[
S_{\mathrm{stack}}=O(h)
\]

đối với các khung có kích thước hằng số.

Hai cây có cùng \(n\) nút nhưng hình dạng khác nhau có thể có độ sâu rất khác:

- Cây cân bằng có chiều cao \(\Theta(\log n)\), nên ngăn xếp đệ quy dùng \(O(\log n)\) bộ nhớ.
- Cây suy biến thành một chuỗi có chiều cao \(\Theta(n)\), nên ngăn xếp đệ quy có thể dùng \(O(n)\) bộ nhớ.

**Cây cân bằng** (chiều cao tăng theo logarit):

        o
       / \
      o   o
     / \ / \
    o  o o  o

**Cây suy biến** (chiều cao tăng tuyến tính):

    o
    |
    o
    |
    o
    |
    o

Với cùng số nút, cây cân bằng có đường đi từ gốc đến lá ngắn hơn cây suy biến.

Nếu thuật toán duyệt đồ thị bằng DFS, bộ nhớ ngăn xếp đệ quy thường được chặn bởi \(O(V)\), với \(V\) là số đỉnh, vì một đường đi đơn không thể chứa quá \(V\) đỉnh. Cận chính xác hơn phụ thuộc độ sâu của đường đi DFS trên đồ thị cụ thể.

## 7. Tổng số lời gọi khác với độ sâu cực đại

Đệ quy phân nhánh có thể tạo ra nhiều lời gọi ở các nhánh khác nhau. Tuy nhiên, nếu các lời gọi con được thực hiện tuần tự, tại một thời điểm chỉ có một nhánh đang được mở rộng; các nhánh khác chưa bắt đầu hoặc đã trả về.

Ví dụ, Fibonacci đệ quy trực tiếp:

    def fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Số lời gọi tổng cộng tăng theo hàm mũ, có bậc \(\Theta(\varphi^n)\) với \(\varphi=(1+\sqrt5)/2\). Nhưng nhánh sâu nhất đi qua fib(n), fib(n-1), ..., fib(1), nên độ sâu ngăn xếp chỉ là \(\Theta(n)\). Vì mỗi khung có kích thước hằng số, bộ nhớ ngăn xếp là \(\Theta(n)\), dù thời gian chạy là hàm mũ.

Đây là khác biệt quan trọng:

- Tổng số lời gọi phản ánh khối lượng công việc trong toàn bộ cây đệ quy.
- Độ sâu cực đại phản ánh số khung cùng tồn tại trên đường gọi sâu nhất.

Không thể lấy tổng số nút của cây lời gọi làm bộ nhớ ngăn xếp nếu các nhánh được xử lý lần lượt và khung của nhánh trước được thu hồi trước khi sang nhánh sau.

## 8. Cách xác định độ sâu đệ quy cực đại

Có thể phân tích độ sâu bằng một truy hồi riêng. Gọi \(D(n)\) là độ sâu cực đại của lời gọi với đầu vào kích thước \(n\). Một số dạng thường gặp:

### Mỗi lời gọi giảm kích thước một đơn vị

Nếu mỗi lời gọi tạo đúng một lời gọi con với kích thước \(n-1\), đến trường hợp cơ sở có kích thước 0 hoặc 1:

\[
D(n)=D(n-1)+1,\qquad D(1)=1
\]

Suy ra:

\[
D(n)=n\in\Theta(n)
\]

### Mỗi lời gọi giảm kích thước theo một tỉ lệ

Nếu mỗi lời gọi chỉ tạo một lời gọi con với kích thước xấp xỉ \(n/b\), trong đó \(b>1\) là hằng số:

\[
D(n)=D(n/b)+1,\qquad D(1)=1
\]

Suy ra:

\[
D(n)\in\Theta(\log_b n)=\Theta(\log n)
\]

### Nhiều lời gọi con được thực hiện tuần tự

Nếu một hàm gọi hai hàm con lần lượt, độ sâu cực đại không nhất thiết là tổng độ sâu của hai nhánh. Khi nhánh thứ nhất trả về trước khi nhánh thứ hai bắt đầu, độ sâu cực đại có dạng:

\[
D(n)=1+\max(D_1(n),D_2(n))
\]

với \(D_1,D_2\) là độ sâu của các nhánh con. Nếu hai nhánh chạy đồng thời hoặc giữ đồng thời nhiều tác vụ chưa kết thúc, cần mô hình hóa trạng thái hoạt động thực tế thay vì áp dụng công thức tuần tự này.

Khi nhiều kiểu đầu vào cùng kích thước có thể dẫn đến đường gọi khác nhau, cần lấy độ sâu lớn nhất trên toàn bộ tập đầu vào hợp lệ để có bảo đảm xấu nhất.

## 9. Những yếu tố làm thay đổi kích thước ngăn xếp

Độ sâu chỉ là một phần của bộ nhớ ngăn xếp. Kích thước thực tế còn phụ thuộc:

- **Biến cục bộ:** một mảng cục bộ lớn trong mỗi khung có thể làm tổng bộ nhớ tăng nhanh.
- **Tham số truyền theo giá trị:** sao chép một cấu trúc lớn vào mỗi lời gọi có thể làm khung lớn hơn; truyền tham chiếu thường chỉ giữ một tham chiếu, tùy ngôn ngữ.
- **Trạng thái cần giữ sau lời gọi con:** các biến và thông tin trung gian còn sống có thể cần được lưu cho đến khi lời gọi con trả về.
- **Quy ước gọi hàm và môi trường chạy:** trình biên dịch, kiến trúc, runtime và chế độ tối ưu ảnh hưởng kích thước khung.
- **Tối ưu hóa lời gọi đuôi:** một số ngôn ngữ hoặc trình biên dịch có thể biến lời gọi đuôi thành vòng lặp và tái sử dụng khung. Không nên giả định tối ưu này luôn xảy ra nếu nền tảng không cam kết.

Lời gọi đuôi (*tail call*) là lời gọi được thực hiện ở vị trí cuối cùng của hàm, khi hàm hiện tại không còn công việc cần làm sau khi lời gọi con trả về. Nếu được tối ưu thành công, một số dạng đệ quy có thể dùng bộ nhớ ngăn xếp \(O(1)\). Nếu không có tối ưu, độ sâu vẫn có thể là \(O(n)\).

## 10. Giới hạn ngăn xếp và nguy cơ tràn ngăn xếp

Môi trường chạy thường có giới hạn về dung lượng ngăn xếp hoặc độ sâu lời gọi. Nếu thuật toán tạo quá nhiều khung hoặc mỗi khung quá lớn, chương trình có thể gặp lỗi tràn ngăn xếp (*stack overflow*) trước khi hoàn thành.

Một thuật toán có độ sâu \(O(n)\) không nhất thiết luôn bị tràn ngăn xếp: kết quả còn phụ thuộc kích thước \(n\), dung lượng khung, giới hạn runtime và cấu hình hệ thống. Tuy nhiên, độ sâu tuyến tính là dấu hiệu cần xem xét khi đầu vào có thể rất lớn hoặc không được kiểm soát.

Các cách xử lý thường dùng:

1. Chứng minh độ sâu tối đa nằm trong giới hạn vận hành.
2. Chuyển đệ quy thành vòng lặp nếu có thể giữ trạng thái bằng một số biến cố định.
3. Dùng một ngăn xếp tường minh để quản lý trạng thái trong vùng cấp phát động khi cần kiểm soát dung lượng và xử lý lỗi.
4. Giảm độ sâu bằng cách chia bài toán cân bằng hơn hoặc thay đổi chiến lược duyệt.
5. Với thuật toán trên cây hoặc đồ thị, kiểm tra chiều cao hoặc độ dài đường đi xấu nhất, không chỉ dựa vào hình dạng dữ liệu thường gặp.

Chuyển sang ngăn xếp tường minh không tự động làm giảm tổng bộ nhớ cần thiết. Nếu thuật toán vẫn phải lưu \(D\) trạng thái, ngăn xếp do chương trình quản lý cũng có thể cần \(O(D)\) bộ nhớ; lợi ích là khả năng kiểm soát, kiểm tra giới hạn và tránh phụ thuộc vào giới hạn call stack của runtime.

## 11. Quy trình phân tích bộ nhớ đệ quy

Khi đánh giá một thuật toán đệ quy, có thể làm theo trình tự:

1. Xác định trường hợp cơ sở và chứng minh mỗi nhánh đệ quy cuối cùng tiến tới trường hợp đó.
2. Mô tả các lời gọi con và xác định những lời gọi nào đang hoạt động đồng thời.
3. Tìm đường gọi sâu nhất trên một đầu vào cụ thể, sau đó lấy cực đại trên mọi đầu vào hợp lệ có kích thước \(n\).
4. Ước lượng kích thước một khung, gồm tham số, biến cục bộ và trạng thái cần giữ.
5. Cộng dung lượng của các khung đang hoạt động để có bộ nhớ ngăn xếp cực đại.
6. Cộng riêng bộ nhớ heap, cấu trúc dữ liệu phụ và vùng lưu đầu ra theo quy ước phân tích.
7. Nêu rõ giả định về tối ưu lời gọi đuôi, kích thước kiểu dữ liệu và giới hạn runtime nếu các yếu tố này ảnh hưởng kết quả.

Ví dụ tổng hợp:

| Thuật toán | Độ sâu cực đại | Bộ nhớ ngăn xếp với khung hằng số |
|---|---:|---:|
| Giai thừa đệ quy | \(\Theta(n)\) | \(\Theta(n)\) |
| Tìm kiếm nhị phân đệ quy | \(\Theta(\log n)\) | \(\Theta(\log n)\) |
| DFS trên cây cao \(h\) | \(O(h)\) | \(O(h)\) |
| Fibonacci đệ quy trực tiếp | \(\Theta(n)\) | \(\Theta(n)\) |

Các kết quả trong bảng chỉ xét bộ nhớ ngăn xếp. Chúng không bao gồm dữ liệu đầu vào, bộ nhớ lưu kết quả hoặc các cấu trúc phụ được cấp phát trong từng lời gọi.

## 12. Những lỗi thường gặp

- **Đếm tổng số lời gọi thay cho độ sâu:** số lời gọi của Fibonacci đệ quy tăng theo hàm mũ, nhưng độ sâu ngăn xếp chỉ tăng tuyến tính.
- **Cho rằng mỗi lời gọi con đều làm tăng độ sâu tích lũy:** lời gọi con đã trả về sẽ giải phóng khung trước khi chương trình xử lý nhánh kế tiếp theo cách tuần tự.
- **Chỉ đếm số khung mà bỏ qua kích thước khung:** biến cục bộ lớn hoặc dữ liệu được sao chép có thể làm bộ nhớ ngăn xếp tăng thêm.
- **Đồng nhất bộ nhớ ngăn xếp với toàn bộ bộ nhớ phụ:** heap, mảng tạm và cấu trúc dữ liệu khác cần được tính riêng.
- **Dựa vào cây cân bằng trong khi đầu vào có thể suy biến:** độ sâu DFS trên cây phụ thuộc chiều cao thực tế.
- **Giả định lời gọi đuôi luôn được tối ưu:** hành vi này phụ thuộc ngôn ngữ, trình biên dịch và runtime.
- **Chỉ thử nghiệm với đầu vào nhỏ:** kiểm thử không thay thế việc chứng minh cận độ sâu cho mọi đầu vào hợp lệ.

Ngăn xếp lời gọi biến cấu trúc đệ quy thành chi phí bộ nhớ có thể đo lường. Khi xác định đúng đường gọi sâu nhất, số khung đồng thời và dung lượng từng khung, ta có thể đánh giá bộ nhớ ngăn xếp cực đại và dự đoán nguy cơ tràn ngăn xếp khi quy mô đầu vào tăng.
