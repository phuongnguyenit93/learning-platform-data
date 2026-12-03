# Đánh đổi thời gian–không gian qua tiền xử lý và lưu thông tin phụ

Một thuật toán có thể dùng thêm bộ nhớ để giảm thời gian xử lý. Thay vì tính lại cùng một thông tin ở mỗi lần truy vấn, ta có thể tính trước rồi lưu kết quả; thay vì tìm một phần tử bằng cách quét toàn bộ dữ liệu, ta có thể xây dựng chỉ mục để tra cứu nhanh; thay vì giải lại các bài toán con trùng lặp, ta có thể ghi nhớ kết quả đã tính. Những lựa chọn này là các ví dụ của **đánh đổi thời gian–không gian** (time–space tradeoff).

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá thuật toán theo tính đúng đắn, thời gian, bộ nhớ, chi phí I/O và quy mô đầu vào. Vì vậy, một giải pháp nhanh hơn chưa chắc là lựa chọn tốt hơn nếu nó cần quá nhiều bộ nhớ, làm tăng chi phí cập nhật hoặc khiến hệ thống phải cấp phát và giải phóng dữ liệu liên tục. Bài này trình bày cách dùng tiền xử lý và thông tin phụ để giảm thời gian, cách tính điểm hòa vốn, và cách chọn giải pháp theo dạng công việc thực tế.

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa chi phí tiền xử lý, bộ nhớ phụ và thời gian truy vấn.
- Phân biệt bộ nhớ đầu vào, đầu ra và bộ nhớ phụ của thuật toán.
- Tính điểm hòa vốn khi tiền xử lý giúp nhiều truy vấn chạy nhanh hơn.
- Chọn cấu trúc thông tin phụ như bảng tra, chỉ mục, prefix sums, hash table và cache.
- Đánh giá ảnh hưởng của cập nhật dữ liệu, tính hợp lệ của cache và giới hạn bộ nhớ.
- So sánh giải pháp theo tổng thời gian, bộ nhớ đỉnh và đặc điểm tải công việc.

## 1. Đánh đổi thời gian–không gian là gì?

Giả sử một chương trình phải trả lời nhiều truy vấn trên cùng một tập dữ liệu. Có hai cách tiếp cận:

- **Tính trực tiếp**: mỗi truy vấn tự tìm hoặc tính kết quả từ đầu. Cách này ít cần bộ nhớ phụ, nhưng có thể lặp lại nhiều công việc.
- **Tiền xử lý và lưu lại**: chương trình thực hiện một bước chuẩn bị, lưu thông tin phụ rồi dùng thông tin đó để trả lời các truy vấn sau nhanh hơn. Cách này tốn thêm thời gian ban đầu và bộ nhớ, nhưng giảm chi phí lặp lại.

Ví dụ, muốn tính tổng các phần tử trong đoạn \(A[l..r]\), ta có thể cộng từng phần tử trong mỗi truy vấn. Nếu có hàng triệu truy vấn trên cùng mảng, việc cộng đi cộng lại có thể rất tốn thời gian. Ta có thể tạo mảng tổng tiền tố một lần, sau đó mỗi truy vấn chỉ cần hai phép truy cập và một phép trừ.

Đánh đổi không có nghĩa là luôn đổi thêm bộ nhớ lấy tốc độ. Đôi khi lưu thông tin phụ làm tăng thời gian do cấp phát, sao chép, cache miss hoặc đồng bộ; đôi khi dữ liệu phụ quá lớn khiến hệ thống phải dùng bộ nhớ chậm hơn hoặc đọc từ đĩa. Mục tiêu là chọn cách biểu diễn và tính toán có tổng chi phí phù hợp với yêu cầu.

## 2. Mô hình chi phí cho nhiều truy vấn

Để so sánh hai cách tiếp cận, cần xác định:

- \(n\): kích thước dữ liệu đầu vào.
- \(q\): số truy vấn dự kiến trên cùng dữ liệu.
- \(P(n)\): thời gian tiền xử lý.
- \(T_d(n)\): thời gian trả lời một truy vấn bằng cách tính trực tiếp.
- \(T_f(n)\): thời gian trả lời một truy vấn sau khi đã tiền xử lý.
- \(S(n)\): bộ nhớ phụ cần giữ thông tin đã chuẩn bị.

Nếu các truy vấn được xử lý tuần tự và không có cập nhật làm mất hiệu lực dữ liệu phụ, tổng thời gian của cách trực tiếp là:

\[
T_{\text{direct}}(n,q)=q\,T_d(n).
\]

Tổng thời gian của cách tiền xử lý là:

\[
T_{\text{pre}}(n,q)=P(n)+q\,T_f(n).
\]

Tiền xử lý có lợi về thời gian khi:

\[
P(n)+qT_f(n)<qT_d(n).
\]

Nếu \(T_d(n)>T_f(n)\), ta có thể chuyển vế:

\[
q>\frac{P(n)}{T_d(n)-T_f(n)}.
\]

Giá trị ở vế phải là ngưỡng hòa vốn theo mô hình đơn giản. Khi số truy vấn lớn hơn ngưỡng này, tổng thời gian của phương án tiền xử lý nhỏ hơn phương án tính trực tiếp. Nếu số truy vấn ít hơn, chi phí chuẩn bị có thể chưa được bù lại.

Công thức trên giả định số truy vấn và kích thước dữ liệu đã biết hoặc ước lượng được, dữ liệu không thay đổi, và các chi phí được cộng tuần tự. Trong hệ thống thực tế, cần bổ sung chi phí cập nhật, lưu trữ, truyền dữ liệu, đồng bộ và cấp phát bộ nhớ nếu chúng đáng kể.

## 3. Ví dụ: mảng tổng tiền tố

Cho mảng số \(A[0..n-1]\). Ta cần trả lời nhiều truy vấn tổng đoạn:

\[
\operatorname{sum}(l,r)=\sum_{i=l}^{r}A[i],
\qquad 0\le l\le r<n.
\]

### Cách trực tiếp

Với mỗi truy vấn, duyệt từ \(l\) đến \(r\) và cộng các phần tử. Nếu đoạn có độ dài \(k=r-l+1\), thời gian truy vấn là \(O(k)\), và trường hợp xấu nhất là \(O(n)\). Bộ nhớ phụ chỉ cần một biến tổng, tức \(O(1)\).

### Cách tiền xử lý

Tạo mảng tổng tiền tố \(P\), trong đó:

\[
P[0]=0,\qquad
P[i+1]=P[i]+A[i].
\]

Khi đó:

\[
\operatorname{sum}(l,r)=P[r+1]-P[l].
\]

Ta cần \(O(n)\) thời gian để xây dựng \(P\), \(O(n)\) bộ nhớ phụ để lưu nó, và \(O(1)\) thời gian cho mỗi truy vấn.

| Tiêu chí | Cộng trực tiếp | Tổng tiền tố |
|---|---:|---:|
| Thời gian chuẩn bị | \(O(1)\) | \(O(n)\) |
| Thời gian một truy vấn | \(O(n)\) trong trường hợp xấu nhất | \(O(1)\) |
| Bộ nhớ phụ | \(O(1)\) | \(O(n)\) |
| Phù hợp khi | Ít truy vấn hoặc dữ liệu thường xuyên đổi | Nhiều truy vấn trên mảng ít thay đổi |

Nếu mỗi truy vấn đều có độ dài gần \(n\), tổng thời gian trực tiếp là \(O(qn)\), còn tiền xử lý và truy vấn là \(O(n+q)\). Khi \(q\) lớn, phần tiết kiệm có thể rất đáng kể.

### Điều gì xảy ra khi dữ liệu thay đổi?

Nếu một phần tử \(A[i]\) thay đổi, nhiều giá trị tổng tiền tố phía sau nó cũng phải thay đổi. Cập nhật toàn bộ mảng \(P\) có thể tốn \(O(n)\). Vì vậy, prefix sums phù hợp khi dữ liệu tương đối tĩnh và có nhiều truy vấn; nếu cần cập nhật thường xuyên, cấu trúc khác như Fenwick tree hoặc segment tree có thể phù hợp hơn. Chúng dùng thêm bộ nhớ \(O(n)\), nhưng hỗ trợ cập nhật và truy vấn trong \(O(\log n)\) theo mô hình chuẩn.

## 4. Chỉ mục và bảng tra cứu

Một chỉ mục lưu thông tin giúp tìm dữ liệu nhanh hơn. Thay vì quét mọi phần tử, ta xây dựng một cấu trúc phụ để định vị phần tử hoặc vùng dữ liệu cần đọc.

### Chỉ mục trên dữ liệu đã sắp xếp

Nếu dữ liệu chưa sắp xếp, tìm một giá trị có thể cần \(O(n)\) thời gian. Ta có thể sắp xếp dữ liệu một lần với chi phí \(O(n\log n)\), rồi dùng tìm kiếm nhị phân với \(O(\log n)\) cho mỗi truy vấn.

Nếu chỉ cần tìm kiếm một lần, chi phí sắp xếp có thể lớn hơn lợi ích thu được. Nếu có nhiều truy vấn trên cùng dữ liệu và dữ liệu không thay đổi, việc sắp xếp có thể được bù lại qua các lần tra cứu.

Cần nhớ rằng sắp xếp có thể thay đổi thứ tự ban đầu. Nếu phải giữ thứ tự gốc, ta có thể lưu cặp (khóa, vị trí ban đầu) hoặc tạo chỉ mục riêng, và phần lưu vị trí cũng tiêu tốn bộ nhớ.

### Hash table

Hash table lưu cặp khóa–giá trị trong một bảng băm. Trong điều kiện băm và hệ số tải phù hợp, tra cứu thường có thời gian kỳ vọng \(O(1)\), đổi lại cần bộ nhớ \(O(n)\) cho các mục và cấu trúc quản lý. Trường hợp xấu nhất có thể suy giảm nếu nhiều khóa va chạm hoặc hàm băm bị khai thác.

Hash table thích hợp khi cần kiểm tra thành viên, đếm tần suất hoặc ánh xạ khóa sang bản ghi nhiều lần. Nếu dữ liệu nhỏ hoặc chỉ truy vấn một lần, chi phí xây dựng bảng và bộ nhớ phụ có thể không đáng.

### Chỉ mục trong hệ quản trị cơ sở dữ liệu

Một chỉ mục B-tree hoặc cấu trúc tương tự giữ thêm các khóa và con trỏ đến bản ghi. Chỉ mục làm tăng dung lượng lưu trữ và chi phí khi chèn, xóa hoặc cập nhật, nhưng có thể giảm số trang dữ liệu cần đọc khi truy vấn. Khi đánh giá, cần tính cả I/O theo trang, không chỉ số phép so sánh trong bộ nhớ.

Chỉ mục không phải lúc nào cũng giúp mọi truy vấn. Nếu truy vấn đọc phần lớn bảng, quét tuần tự có thể nhanh hơn vì dữ liệu được đọc liên tục và ít phải truy cập ngẫu nhiên. Cấu trúc chỉ mục cần phù hợp với điều kiện lọc, thứ tự sắp xếp và tần suất truy vấn.

## 5. Ghi nhớ kết quả: memoization và cache

### Memoization

Memoization là kỹ thuật lưu kết quả của lời gọi hàm theo tham số, để khi gặp lại cùng bài toán con, chương trình dùng kết quả đã tính thay vì giải lại.

Ví dụ, công thức Fibonacci dạng đệ quy trực tiếp:

\[
F(n)=F(n-1)+F(n-2)
\]

gọi lặp lại nhiều bài toán con. Số lời gọi có thể tăng theo cấp số nhân. Nếu lưu mỗi giá trị \(F(k)\) sau lần tính đầu tiên, mỗi trạng thái \(k\) chỉ cần tính một lần. Với \(n\) trạng thái và số chuyển tiếp hằng số mỗi trạng thái, thời gian giảm xuống \(O(n)\), còn bộ nhớ lưu kết quả là \(O(n)\), chưa tính ngăn xếp đệ quy \(O(n)\).

Mã giả:

    memo = empty_map

    function fib(n):
        if n <= 1:
            return n
        if memo contains n:
            return memo[n]

        value = fib(n - 1) + fib(n - 2)
        memo[n] = value
        return value

Memoization có lợi khi các lời gọi con bị lặp lại và số trạng thái khác nhau nhỏ hơn đáng kể tổng số lần gọi. Nếu hầu như không có trạng thái lặp, lưu bảng có thể tăng bộ nhớ mà không giảm nhiều thời gian.

### Cache

Cache lưu bản sao dữ liệu hoặc kết quả thường được truy cập để giảm chi phí lấy lại từ nguồn chậm hơn. Nguồn có thể là đĩa, mạng, cơ sở dữ liệu hoặc phép tính tốn kém. Cache thường có giới hạn dung lượng, nên phải quyết định dữ liệu nào được giữ và dữ liệu nào bị loại bỏ.

Một cache hiệu quả cần cân nhắc:

- **Tỷ lệ cache hit**: phần trăm yêu cầu được đáp ứng từ cache.
- **Chi phí cache miss**: thời gian lấy dữ liệu từ nguồn gốc và có thể cập nhật cache.
- **Dung lượng**: số byte được phép dùng.
- **Chính sách thay thế**: chẳng hạn LRU loại mục ít được dùng gần đây.
- **Tính nhất quán**: cách bảo đảm dữ liệu cache không lỗi thời khi nguồn thay đổi.

Cache giúp giảm độ trễ trung bình khi mẫu truy cập có tính lặp lại hoặc có tính cục bộ. Nó không bảo đảm mọi truy vấn đều nhanh; một miss vẫn có thể phải truy cập nguồn chậm.

### Memoization và cache khác nhau thế nào?

Memoization thường gắn với việc lưu kết quả của hàm hoặc bài toán con trong một lần tính toán, trong khi cache thường là cơ chế lưu dữ liệu có thể tái sử dụng qua nhiều yêu cầu hoặc trong thời gian dài. Ranh giới có thể giao nhau: một memo table cũng là một dạng cache. Điểm cần phân tích vẫn là chi phí xây dựng, truy cập, lưu trữ, thay thế và làm mới dữ liệu.

## 6. Bảng tra cứu và tiền tính toán

Nếu miền giá trị đầu vào nhỏ và hữu hạn, có thể tính trước kết quả cho mọi trường hợp rồi tra cứu bằng chỉ số. Ví dụ, một bảng tra cứu có thể lưu giá trị hàm \(f(x)\) cho mọi \(x\) trong một miền giới hạn.

Nếu có \(N\) giá trị đầu vào, việc xây dựng bảng thường cần \(O(N)\) phép tính và \(O(N)\) bộ nhớ. Sau đó, mỗi lần tra cứu có thể là \(O(1)\). Cách này hữu ích khi:

- Miền đầu vào nhỏ, xác định và được sử dụng lặp lại.
- Hàm tốn kém để tính nhưng kết quả ổn định.
- Dung lượng bảng có thể được cấp phát trước.
- Có thể kiểm soát phạm vi đầu vào và trường hợp ngoài miền.

Không nên tạo bảng cho miền quá lớn chỉ vì thao tác tra cứu nhanh. Nếu miền có \(2^{32}\) giá trị, một bảng lưu kết quả cho mọi giá trị có thể không khả thi. Có thể dùng bảng thưa chỉ lưu những giá trị xuất hiện, tính theo nhu cầu, hoặc chia miền thành các phần.

Một dạng tiền xử lý khác là tạo bảng tần suất. Nếu dữ liệu gồm các giá trị trong miền nhỏ \(0..U-1\), ta có thể đếm số lần xuất hiện mỗi giá trị trong \(O(n+U)\) thời gian và \(O(U)\) bộ nhớ. Sau đó, truy vấn tần suất của một giá trị có thể là \(O(1)\). Nếu \(U\) rất lớn so với số giá trị thực sự xuất hiện, hash table hoặc cấu trúc thưa có thể tiết kiệm bộ nhớ hơn.

## 7. Tiền xử lý có điểm hòa vốn

Xét một ví dụ đơn giản. Một mảng có \(n=1.000.000\) phần tử. Mỗi truy vấn tính tổng một đoạn dài trung bình 10.000 phần tử bằng cách cộng trực tiếp. Giả sử mỗi lần cộng có chi phí tương đương một đơn vị.

- Cách trực tiếp cần khoảng 10.000 phép cộng cho mỗi truy vấn.
- Tổng tiền tố cần khoảng 1.000.000 phép cộng để xây dựng bảng.
- Mỗi truy vấn sau đó cần hai lần đọc và một phép trừ, tức một lượng công việc hằng số nhỏ.

Nếu có 10 truy vấn, việc xây dựng bảng có thể chưa đáng. Nếu có hàng nghìn hoặc hàng triệu truy vấn, phần chuẩn bị được chia sẻ cho nhiều lần sử dụng và có thể tiết kiệm rất nhiều công việc.

Với mô hình lý tưởng hóa \(T_d=10.000\), \(T_f=3\), \(P=1.000.000\), điểm hòa vốn là:

\[
q>\frac{1.000.000}{10.000-3}
\approx100{,}03.
\]

Vì số truy vấn là số nguyên, từ 101 truy vấn trở lên thì tổng số phép toán trong mô hình này bắt đầu thấp hơn phương án trực tiếp. Đây chỉ là ước lượng theo số phép toán; thời gian thực tế còn phụ thuộc cache, truy cập bộ nhớ, cấp phát và cách đo.

Nếu có cập nhật, công thức phải thêm chi phí duy trì thông tin phụ. Gọi \(u\) là số cập nhật, \(U(n)\) là chi phí một lần cập nhật ở phương án tiền xử lý, ta có thể mô hình hóa:

\[
T_{\text{pre}}
=P(n)+qT_f(n)+uU(n).
\]

Một cấu trúc có truy vấn rất nhanh nhưng cập nhật rất đắt chỉ phù hợp khi tỷ lệ truy vấn trên cập nhật đủ cao.

## 8. Đánh đổi trong cấu trúc biểu diễn đồ thị

Một đồ thị có \(V\) đỉnh và \(E\) cạnh có thể được lưu bằng ma trận kề hoặc danh sách kề.

| Tiêu chí | Ma trận kề | Danh sách kề |
|---|---|---|
| Bộ nhớ | \(O(V^2)\) | \(O(V+E)\) |
| Kiểm tra có cạnh giữa hai đỉnh | \(O(1)\) | Thường \(O(\deg(v))\) nếu tìm trong danh sách của đỉnh |
| Duyệt các láng giềng của một đỉnh | \(O(V)\) | \(O(\deg(v))\) |
| Phù hợp | Đồ thị dày hoặc cần kiểm tra cạnh liên tục | Đồ thị thưa và thường xuyên duyệt láng giềng |

Ma trận kề dành nhiều bộ nhớ hơn để đổi lấy thao tác kiểm tra cạnh trực tiếp. Danh sách kề tiết kiệm bộ nhớ trên đồ thị thưa, nhưng một phép kiểm tra cạnh có thể cần tìm trong danh sách. Không có cấu trúc nào tốt nhất cho mọi loại đồ thị; cần xem mật độ cạnh và loại truy vấn.

Đây là một ví dụ rõ ràng về đánh đổi giữa bộ nhớ và thời gian truy cập. Cùng một dữ liệu logic có thể được biểu diễn theo nhiều cách, mỗi cách làm cho một nhóm thao tác rẻ hơn và nhóm khác đắt hơn.

## 9. Bộ nhớ phụ, bộ nhớ đỉnh và cấp phát

Khi phân tích không gian, cần phân biệt các thành phần:

- **Bộ nhớ đầu vào**: dữ liệu mà thuật toán nhận được.
- **Bộ nhớ đầu ra**: vùng lưu kết quả cần trả về.
- **Bộ nhớ phụ (auxiliary space)**: bộ nhớ bổ sung thuật toán dùng ngoài đầu vào và đầu ra, theo quy ước phân tích đã chọn.
- **Bộ nhớ đỉnh (peak memory)**: lượng bộ nhớ đồng thời lớn nhất trong quá trình chạy.

Một thuật toán sắp xếp tại chỗ có thể chỉ dùng \(O(1)\) bộ nhớ phụ ngoài mảng đầu vào, nhưng một thuật toán sắp xếp khác có thể cần \(O(n)\) vùng tạm. Nếu dùng đệ quy, ngăn xếp lời gọi cũng tiêu tốn bộ nhớ; ví dụ đệ quy theo chiều sâu \(O(\log n)\) cần thêm \(O(\log n)\) khung ngăn xếp.

Đếm số đối tượng được cấp phát trong toàn bộ vòng đời không giống với đo bộ nhớ đỉnh. Một chương trình có thể cấp phát và giải phóng nhiều vùng nhỏ theo thời gian nhưng chỉ giữ một lượng nhỏ đồng thời. Ngược lại, chương trình có thể cấp phát một bảng lớn và giữ nó suốt thời gian chạy, làm bộ nhớ đỉnh tăng rõ rệt.

Khi đánh giá giải pháp, hãy nêu rõ có tính ngăn xếp đệ quy, bộ đệm, cấu trúc quản lý và vùng nhớ tạm hay không. Trong môi trường có garbage collector, cấp phát nhiều đối tượng ngắn hạn cũng có thể làm tăng công việc thu gom rác và ảnh hưởng thời gian.

## 10. Chi phí cập nhật và tính hợp lệ của thông tin phụ

Thông tin phụ chỉ có ích khi nó còn tương ứng với dữ liệu gốc. Nếu dữ liệu thay đổi mà chỉ mục, bảng tra hoặc cache không được cập nhật, thuật toán có thể trả kết quả sai hoặc cũ.

Có ba chiến lược thường gặp:

1. **Dữ liệu bất biến**: sau khi tiền xử lý, dữ liệu không đổi. Cách này đơn giản nhất vì thông tin phụ có thể được dùng lại mà không cần đồng bộ cập nhật.
2. **Cập nhật đồng bộ**: mỗi lần dữ liệu gốc thay đổi, cấu trúc phụ được cập nhật cùng lúc. Cách này giữ tính nhất quán nhưng làm thao tác ghi đắt hơn.
3. **Làm mới theo lô hoặc theo thời hạn**: thông tin phụ được xây dựng lại định kỳ hoặc hết hạn sau một khoảng thời gian. Cách này giảm chi phí cập nhật tức thời, nhưng chấp nhận dữ liệu có thể cũ trong một khoảng được kiểm soát.

Với cache phân tán, còn phải xem xét nhiều bản sao, thứ tự cập nhật và trường hợp một nút chưa nhận được thay đổi. Với chỉ mục cơ sở dữ liệu, hệ quản trị phải duy trì chỉ mục khi bản ghi được chèn, xóa hoặc sửa. Những chi phí này thuộc về tổng chi phí của giải pháp, không thể chỉ nhìn vào tốc độ truy vấn.

## 11. Bộ nhớ có giới hạn và tác động đến hiệu năng

Dùng thêm bộ nhớ có thể giảm số phép tính, nhưng không phải lúc nào thêm bộ nhớ cũng làm chương trình nhanh hơn.

- Bảng quá lớn có thể không nằm trong RAM và phải truy cập bộ nhớ ngoài.
- Dữ liệu phụ truy cập ngẫu nhiên có thể làm tăng cache miss.
- Cấp phát nhiều vùng nhỏ có thể tạo overhead quản lý và phân mảnh.
- Sao chép dữ liệu để tạo cấu trúc phụ có thể làm tăng băng thông bộ nhớ.
- Nhiều luồng cùng cập nhật cache có thể cần khóa hoặc cơ chế đồng bộ.

Vì vậy, cần đánh giá cả số byte và cách truy cập. Hai cấu trúc có cùng \(O(n)\) bộ nhớ có thể có hiệu năng khác nhau vì một cấu trúc lưu liên tục, còn cấu trúc kia dùng nhiều con trỏ và đối tượng rời rạc.

Nếu dữ liệu phụ lớn hơn bộ nhớ khả dụng, có thể dùng cấu trúc ngoài bộ nhớ, chia khối, lưu chỉ mục thưa hoặc tính lại một phần theo nhu cầu. Một thuật toán dùng ít RAM nhưng phải đọc dữ liệu từ đĩa quá nhiều lần có thể chậm hơn thuật toán giữ một bảng phụ vừa đủ trong RAM.

## 12. Quy trình chọn chiến lược thời gian–không gian

Khi cân nhắc tiền xử lý hoặc lưu thông tin phụ, hãy làm theo các bước:

1. **Xác định tải công việc.** Có bao nhiêu truy vấn, bao nhiêu cập nhật, truy vấn có lặp lại cùng khóa hoặc cùng vùng dữ liệu không?
2. **Đo phương án trực tiếp.** Xác định thời gian mỗi truy vấn, bộ nhớ phụ và chi phí I/O.
3. **Đề xuất thông tin phụ.** Chỉ mục, bảng tra, prefix sums, hash table, memo table, cache hoặc cấu trúc dữ liệu khác.
4. **Tính chi phí chuẩn bị.** Thời gian xây dựng, bộ nhớ cần giữ và chi phí cấp phát.
5. **Tính chi phí sử dụng.** Thời gian truy vấn, cập nhật, thay thế và làm mới thông tin phụ.
6. **Tính điểm hòa vốn.** Ước lượng số lần sử dụng cần thiết để bù chi phí tiền xử lý.
7. **Kiểm tra giới hạn bộ nhớ.** Dùng bộ nhớ đỉnh, không chỉ số phần tử logic; tính cả overhead và vùng tạm.
8. **Kiểm tra tính đúng đắn.** Đảm bảo thông tin phụ được cập nhật hoặc vô hiệu hóa khi dữ liệu gốc thay đổi.
9. **Đo trên tải đại diện.** So sánh tổng thời gian, độ trễ, throughput, bộ nhớ đỉnh và số lần truy cập I/O.

Một lựa chọn tốt phải đáp ứng cả yêu cầu đúng đắn và giới hạn tài nguyên. Nếu truy vấn ít, dữ liệu thay đổi thường xuyên hoặc bộ nhớ rất hạn chế, tính trực tiếp có thể tốt hơn. Nếu dữ liệu ổn định và được truy vấn lặp lại nhiều lần, tiền xử lý thường đáng cân nhắc.

## 13. Các lỗi thường gặp

**Chỉ so sánh thời gian truy vấn.** Phải cộng cả thời gian tiền xử lý và cập nhật. Một truy vấn nhanh không có nghĩa toàn bộ tác vụ nhanh hơn.

**Bỏ qua bộ nhớ của thông tin phụ.** Chỉ mục, bảng tra và cache đều cần dung lượng. Hãy tính số phần tử, kích thước mỗi phần tử và overhead của cấu trúc.

**Giả định dữ liệu không thay đổi.** Nếu dữ liệu thay đổi, thông tin phụ có thể lỗi thời. Cần có chiến lược cập nhật, vô hiệu hóa hoặc làm mới.

**Nhầm bộ nhớ phụ với tổng bộ nhớ.** Cần nêu quy ước có tính đầu vào, đầu ra và ngăn xếp đệ quy hay không.

**Cho rằng hash table luôn có \(O(1)\) trong mọi trường hợp.** \(O(1)\) thường là kỳ vọng dưới giả định băm phù hợp; trường hợp xấu nhất có thể lớn hơn.

**Tiền xử lý cả miền quá lớn.** Bảng tra cứu chỉ phù hợp khi miền hữu hạn và dung lượng khả thi. Với miền thưa, cấu trúc lưu theo nhu cầu có thể tốt hơn.

**Không đo bộ nhớ đỉnh và chi phí cấp phát.** Tổng số byte từng được cấp phát không giống lượng bộ nhớ sống đồng thời. Cả hai có thể ảnh hưởng hiệu năng theo cách khác nhau.

## 14. Tự kiểm tra cách hiểu

**Tình huống 1.** Một mảng có \(n\) phần tử và có rất nhiều truy vấn tổng đoạn. Vì sao tổng tiền tố có thể tốt hơn cộng trực tiếp? Vì ta trả \(O(n)\) thời gian và \(O(n)\) bộ nhớ một lần để giảm mỗi truy vấn từ \(O(n)\) xuống \(O(1)\), miễn là dữ liệu ít thay đổi.

**Tình huống 2.** Một bảng tra cần \(P=50.000\) đơn vị công việc để xây dựng. Mỗi truy vấn trực tiếp tốn 100 đơn vị, còn tra bảng tốn 2 đơn vị. Cần bao nhiêu truy vấn để phương án tiền xử lý có tổng công việc nhỏ hơn? Cần:

\[
q>\frac{50.000}{100-2}\approx510{,}21.
\]

Vì \(q\) nguyên, từ 511 truy vấn trở lên thì phương án tiền xử lý có lợi theo mô hình này.

**Tình huống 3.** Một cache có tỷ lệ hit cao nhưng đôi khi trả dữ liệu cũ. Có thể xem nó là tối ưu không? Không. Tốc độ phải được đánh giá cùng tính đúng đắn và chính sách nhất quán; cache cần cơ chế cập nhật hoặc hết hạn phù hợp.

**Tình huống 4.** Ma trận kề và danh sách kề có cùng độ phức tạp thời gian cho mọi thao tác không? Không. Ma trận dùng \(O(V^2)\) bộ nhớ và kiểm tra cạnh \(O(1)\); danh sách dùng \(O(V+E)\) bộ nhớ và duyệt láng giềng hiệu quả hơn trên đồ thị thưa.

**Tình huống 5.** Memoization có luôn giảm thời gian không? Không. Nó có lợi nhất khi nhiều lời gọi lặp lại cùng trạng thái. Nếu mỗi trạng thái chỉ xuất hiện một lần, chi phí lưu và tra bảng có thể không đem lại lợi ích tương xứng.

**Tình huống 6.** Một thuật toán đệ quy dùng \(O(1)\) biến cục bộ trong mỗi lời gọi và có độ sâu \(O(\log n)\). Bộ nhớ ngăn xếp có thể là bao nhiêu? Có thể là \(O(\log n)\), vì mỗi khung lời gọi cần một lượng bộ nhớ hằng số và có tối đa \(O(\log n)\) khung cùng tồn tại.

## Kết luận

Tiền xử lý và lưu thông tin phụ giúp giảm công việc lặp lại bằng cách chuyển một phần chi phí từ thời gian truy vấn sang thời gian chuẩn bị và bộ nhớ. Prefix sums, chỉ mục, hash table, memoization và cache là những ví dụ phổ biến, nhưng mỗi lựa chọn có điểm hòa vốn, chi phí cập nhật và giới hạn dung lượng riêng. Khi đánh giá, cần tính tổng thời gian của cả vòng đời dữ liệu, bộ nhớ đỉnh, chi phí I/O và tính nhất quán của thông tin phụ. Lựa chọn phù hợp phụ thuộc vào số truy vấn, tần suất cập nhật, mẫu truy cập và ngân sách tài nguyên của hệ thống.