# Thứ tự phụ thuộc và ý nghĩa của một thứ tự tuyến tính mở rộng

Trong chương **Thứ tự và dàn**, bài học này trình bày cách mô hình hóa các ràng buộc “phải xảy ra trước” bằng quan hệ thứ tự bộ phận, rồi xây dựng một thứ tự tuyến tính mở rộng để liệt kê các đối tượng theo một trình tự cụ thể. Một quan hệ phụ thuộc thường chỉ xác định một số cặp phải có thứ tự; các cặp còn lại có thể độc lập và được sắp xếp theo nhiều cách khác nhau.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Thứ tự phụ thuộc và thứ tự tuyến tính mở rộng được dùng trong lập lịch công việc, sắp xếp topo đồ thị, quản lý phụ thuộc phần mềm, xây dựng kế hoạch thực thi và phân tích các bước có thể thực hiện độc lập.

Sau bài học, người học có thể:

- Mô hình hóa quan hệ “phải trước” bằng một thứ tự bộ phận.
- Phân biệt thứ tự bộ phận, thứ tự toàn phần và các cặp phần tử không so sánh được.
- Định nghĩa thứ tự tuyến tính mở rộng và giải thích ý nghĩa của nó.
- Chứng minh mọi thứ tự bộ phận hữu hạn đều có ít nhất một thứ tự tuyến tính mở rộng.
- Nhận diện khi nào thứ tự tuyến tính mở rộng là duy nhất hoặc có nhiều lựa chọn.
- Liên hệ thứ tự tuyến tính mở rộng với thứ tự topo của đồ thị có hướng không chu trình.
- Dùng thuật toán sắp xếp topo để tạo một thứ tự hợp lệ và phát hiện chu trình phụ thuộc.
- Phân biệt một thứ tự hợp lệ với lịch thực thi có xét thời lượng, tài nguyên và khả năng chạy song song.

## 1. Quan hệ thứ tự bộ phận

Một quan hệ `≤` trên tập `P` là **thứ tự bộ phận** nếu có ba tính chất:

1. **Phản xạ:** `x ≤ x` với mọi `x ∈ P`.
2. **Phản đối xứng:** nếu `x ≤ y` và `y ≤ x` thì `x=y`.
3. **Bắc cầu:** nếu `x ≤ y` và `y ≤ z` thì `x ≤ z`.

Tập `P` cùng quan hệ thứ tự bộ phận được gọi là **tập có thứ tự bộ phận** (*partially ordered set*, hay *poset*).

Trong bài toán phụ thuộc, ta thường dùng ký hiệu thứ tự nghiêm ngặt `≺`, với ý nghĩa “x phải đứng trước y”. Quan hệ nghiêm ngặt tương ứng là **thứ tự bộ phận nghiêm ngặt**, có các tính chất:

- **Phi phản xạ:** không có `x ≺ x`.
- **Bắc cầu:** nếu `x ≺ y` và `y ≺ z` thì `x ≺ z`.

Một quan hệ phi phản xạ và bắc cầu cũng không thể có đồng thời `x≺y` và `y≺x`, vì khi đó tính bắc cầu dẫn đến `x≺x`, mâu thuẫn với phi phản xạ.

Hai cách ký hiệu có thể chuyển đổi qua lại:

\[
x\prec y\quad\Longleftrightarrow\quad x\le y\land x\ne y.
\]

Khi diễn giải phụ thuộc, `x≺y` thường có nghĩa công việc `x` phải hoàn thành trước khi `y` bắt đầu. Quan hệ này không nhất thiết so sánh được mọi cặp công việc.

## 2. Thứ tự toàn phần và các phần tử không so sánh được

Một thứ tự bộ phận là **thứ tự toàn phần** (hay thứ tự tuyến tính) nếu mọi cặp phần tử đều so sánh được:

\[
\forall x,y\in P,\quad x\le y\;\lor\;y\le x.
\]

Trong thứ tự nghiêm ngặt, với mọi hai phần tử khác nhau `x,y`, phải có `x≺y` hoặc `y≺x`.

Nếu không có quan hệ nào giữa hai phần tử theo cả hai chiều, chúng được gọi là **không so sánh được** (*incomparable*):

\[
x\parallel y
\quad\Longleftrightarrow\quad
\neg(x\le y)\land\neg(y\le x).
\]

Không so sánh được không có nghĩa là hai phần tử bằng nhau, cũng không có nghĩa là ta chưa tìm ra thứ tự đúng. Nó biểu thị rằng các ràng buộc của quan hệ hiện tại không yêu cầu phần tử nào phải đứng trước phần tử kia.

Ví dụ, nếu hai công việc `A` và `B` không phụ thuộc nhau, quan hệ phụ thuộc không xác định `A≺B` hay `B≺A`. Một kế hoạch cụ thể vẫn có thể xếp `A` trước `B` hoặc `B` trước `A`, nhưng lựa chọn đó đến từ việc tạo thứ tự tuyến tính mở rộng, không phải từ phụ thuộc ban đầu.

## 3. Mô hình hóa quan hệ phụ thuộc

Cho `P` là tập các công việc. Định nghĩa:

\[
x\prec y
\]

 nếu công việc `x` phải hoàn thành trước khi công việc `y` được thực hiện. Nếu `x≺y` và `y≺z`, thì `x` cũng phải hoàn thành trước `z`; vì vậy quan hệ phụ thuộc có tính bắc cầu.

Trong dữ liệu đầu vào, ta thường chỉ liệt kê các phụ thuộc trực tiếp. Khi đó một cạnh `x→y` biểu diễn ràng buộc trực tiếp; các phụ thuộc gián tiếp được suy ra từ đường đi có hướng. Quan hệ thứ tự bộ phận `≺` bao gồm cả các cặp trực tiếp và gián tiếp này, tức là quan hệ đạt được (bao đóng bắc cầu) của đồ thị phụ thuộc.

Một mô hình phụ thuộc hợp lệ không được yêu cầu một công việc phải hoàn thành trước chính nó, trực tiếp hoặc gián tiếp. Do đó quan hệ “phải trước” cần là thứ tự bộ phận nghiêm ngặt. Trong biểu diễn đồ thị, điều này tương ứng với một đồ thị có hướng không chu trình.

### Ví dụ: các bước xây dựng phần mềm

Giả sử có bốn công việc:

- `A`: tải mã nguồn.
- `B`: tải các thư viện cần thiết.
- `C`: biên dịch chương trình.
- `D`: đóng gói sản phẩm.

Các ràng buộc là:

\[
A\prec C,\qquad B\prec C,\qquad C\prec D.
\]

Từ tính bắc cầu, ta còn có `A≺D` và `B≺D`. Không có ràng buộc nào giữa `A` và `B`; hai công việc này không so sánh được trong quan hệ phụ thuộc.

Sơ đồ phụ thuộc:

```mermaid
flowchart LR
    A[Tải mã nguồn] --> C[Biên dịch]
    B[Tải thư viện] --> C
    C --> D[Đóng gói]
```

Sơ đồ cho thấy `A` và `B` đều phải hoàn tất trước `C`, còn `D` chỉ được thực hiện sau `C`. Sơ đồ không quy định `A` phải xảy ra trước `B`.

## 4. Thứ tự tuyến tính mở rộng là gì?

Cho một tập có thứ tự bộ phận `(P,≤)`. Một quan hệ thứ tự toàn phần `≤_L` trên `P` được gọi là **thứ tự tuyến tính mở rộng** (*linear extension*) của `≤` nếu nó bảo toàn mọi quan hệ đã có:

\[
\forall x,y\in P,\quad
x\le y\Rightarrow x\le_L y.
\]

Với ký hiệu nghiêm ngặt, điều kiện tương ứng là:

\[
x\prec y\Rightarrow x\prec_L y.
\]

Như vậy, thứ tự tuyến tính mở rộng bổ sung thứ tự cho các cặp chưa so sánh được, nhưng không được đảo ngược bất kỳ ràng buộc nào của thứ tự bộ phận ban đầu.

Một thứ tự tuyến tính mở rộng có thể được viết thành dãy:

\[
x_1,x_2,\ldots,x_n,
\]

trong đó mỗi phần tử của `P` xuất hiện đúng một lần và nếu `x≺y` trong quan hệ ban đầu thì `x` xuất hiện trước `y` trong dãy.

Trong ví dụ xây dựng phần mềm, cả hai dãy sau đều là thứ tự tuyến tính mở rộng:

\[
A,B,C,D
\]

và

\[
B,A,C,D.
\]

Chúng khác nhau ở thứ tự của `A` và `B`, nhưng đều giữ nguyên các phụ thuộc cần thiết.

## 5. Vì sao thứ tự tuyến tính mở rộng hữu ích?

Quan hệ bộ phận thường mô tả chính xác những gì bắt buộc, nhưng một quy trình thực thi hoặc một danh sách sắp xếp cần một thứ tự cụ thể. Thứ tự tuyến tính mở rộng cung cấp một cách chuyển từ ràng buộc bộ phận sang một trình tự đầy đủ.

Ứng dụng tiêu biểu:

- **Lập lịch công việc:** sắp xếp các công việc sao cho mọi công việc tiên quyết hoàn tất trước công việc phụ thuộc.
- **Biên dịch và xây dựng phần mềm:** biên dịch mô-đun sau khi các mô-đun cần thiết đã sẵn sàng.
- **Quản lý gói:** cài đặt thư viện phụ thuộc trước gói sử dụng chúng.
- **Phân tích khóa học:** học môn tiên quyết trước môn nâng cao.
- **Quy trình dữ liệu:** tạo dữ liệu đầu vào trước khi chạy bước xử lý phụ thuộc vào dữ liệu đó.
- **Sắp xếp biểu thức:** thực hiện các phép tính theo quan hệ phụ thuộc giữa các giá trị trung gian.

Thứ tự tuyến tính mở rộng cho biết một trình tự hợp lệ. Nó không nhất thiết là trình tự tối ưu về thời gian, chi phí hay mức sử dụng tài nguyên.

## 6. Mọi thứ tự bộ phận hữu hạn đều có thứ tự tuyến tính mở rộng

Một kết quả nền tảng cho biết: **mọi tập có thứ tự bộ phận hữu hạn đều có ít nhất một thứ tự tuyến tính mở rộng**.

Ta chứng minh bằng quy nạp theo số phần tử của tập `P`.

**Cơ sở:** nếu `P` rỗng, dãy rỗng là thứ tự tuyến tính mở rộng. Nếu `P` chỉ có một phần tử, dãy gồm phần tử đó là thứ tự tuyến tính mở rộng.

**Bước quy nạp:** giả sử mọi poset có ít hơn `n` phần tử đều có thứ tự tuyến tính mở rộng. Xét poset hữu hạn `P` có `n` phần tử.

Trước hết, `P` có ít nhất một phần tử tối tiểu `m`. Phần tử tối tiểu là phần tử không có phần tử nào đứng trước nó theo thứ tự nghiêm ngặt. Sự tồn tại của `m` có thể thấy bằng cách bắt đầu từ một phần tử bất kỳ và liên tục đi xuống phần tử nhỏ hơn nếu có; vì `P` hữu hạn và không có chu trình, quá trình phải dừng tại một phần tử tối tiểu.

Loại `m` khỏi tập `P`. Quan hệ thứ tự hạn chế trên `P\{m}` vẫn là thứ tự bộ phận. Theo giả thiết quy nạp, tập còn lại có một thứ tự tuyến tính mở rộng:

\[
x_1,x_2,\ldots,x_{n-1}.
\]

Đặt `m` ở đầu dãy:

\[
m,x_1,x_2,\ldots,x_{n-1}.
\]

Vì `m` là tối tiểu nên không có phần tử nào trong tập còn lại bắt buộc phải đứng trước `m`. Mọi quan hệ giữa các phần tử còn lại đã được bảo toàn bởi dãy theo giả thiết quy nạp. Do đó dãy mới bảo toàn toàn bộ thứ tự ban đầu và là một thứ tự tuyến tính mở rộng của `P`.

Theo quy nạp, mọi poset hữu hạn đều có ít nhất một thứ tự tuyến tính mở rộng.

**Ý nghĩa:** nếu các ràng buộc phụ thuộc tạo thành một quan hệ thứ tự bộ phận hữu hạn, luôn có ít nhất một cách sắp xếp tuần tự thỏa mãn tất cả ràng buộc. Kết quả này không khẳng định thứ tự đó là duy nhất.

## 7. Khi nào thứ tự tuyến tính mở rộng là duy nhất?

Với một poset hữu hạn, thứ tự tuyến tính mở rộng là duy nhất khi và chỉ khi thứ tự bộ phận ban đầu đã là thứ tự toàn phần.

**Nếu thứ tự ban đầu là toàn phần:** mọi cặp phần tử đã được so sánh. Thứ tự tuyến tính mở rộng phải giữ nguyên tất cả quan hệ đó, nên không có cặp nào có thể đổi chỗ. Vì thế chỉ có một thứ tự tuyến tính mở rộng.

**Nếu thứ tự ban đầu không toàn phần:** tồn tại hai phần tử `x,y` không so sánh được. Ta có thể thêm ràng buộc `x≺y` mà không tạo chu trình, vì nếu đã có đường đi `y≺...≺x` thì tính bắc cầu sẽ làm `y≺x`, trái với việc hai phần tử không so sánh được. Quan hệ mở rộng vẫn là một thứ tự bộ phận hữu hạn, nên có thứ tự tuyến tính mở rộng đặt `x` trước `y`.

Tương tự, thêm ràng buộc `y≺x` cũng không tạo chu trình và cho một thứ tự tuyến tính mở rộng đặt `y` trước `x`. Vì vậy có ít nhất hai thứ tự tuyến tính mở rộng khác nhau.

Kết luận:

\[
\boxed{\text{Thứ tự tuyến tính mở rộng duy nhất}
\Longleftrightarrow\text{thứ tự bộ phận là toàn phần}}
\]

Đối với bài toán phụ thuộc, nếu có ít nhất một cặp công việc độc lập, thường sẽ có nhiều cách sắp xếp hợp lệ. Việc chọn một thứ tự cụ thể có thể dựa trên ưu tiên, thời điểm sẵn sàng hoặc chính sách vận hành, nhưng đó là tiêu chí bổ sung.

## 8. Thứ tự topo của đồ thị có hướng không chu trình

Một **đồ thị có hướng không chu trình** (*directed acyclic graph*, DAG) là đồ thị có hướng không chứa chu trình có hướng.

Trong đồ thị phụ thuộc:

- Mỗi đỉnh biểu diễn một công việc hoặc một sự kiện.
- Cạnh `u→v` biểu diễn ràng buộc `u` phải xảy ra trước `v`.
- Một đường đi có hướng từ `u` đến `v` biểu thị phụ thuộc gián tiếp; do đó `u` cũng phải đứng trước `v`.

Một **thứ tự topo** (*topological ordering*) là một dãy liệt kê mọi đỉnh đúng một lần sao cho với mọi cạnh `u→v`, đỉnh `u` xuất hiện trước `v`.

Quan hệ đạt được từ khả năng đi đến trong DAG tạo thành một thứ tự bộ phận nghiêm ngặt. Một thứ tự topo chính là thứ tự tuyến tính mở rộng của quan hệ đó. Ta chỉ cần kiểm tra các cạnh trực tiếp để xác nhận thứ tự topo; tính bắc cầu bảo đảm các phụ thuộc gián tiếp cũng được giữ.

Với đồ thị ví dụ:

```mermaid
flowchart LR
    A[A] --> C[C]
    B[B] --> C
    C --> D[D]
```

các thứ tự topo là `A,B,C,D` và `B,A,C,D`. Mỗi thứ tự topo là một cách tuyến tính hóa các phụ thuộc.

## 9. Thuật toán Kahn để tạo thứ tự tuyến tính mở rộng

Thuật toán Kahn xây dựng thứ tự topo bằng cách liên tục chọn một đỉnh hiện không có cạnh đi vào, đưa đỉnh đó vào kết quả và loại bỏ các cạnh đi ra của nó.

```text
topologicalSort(G = (V, E)):
    indegree[v] = số cạnh đi vào v
    ready = tất cả đỉnh có indegree bằng 0
    result = danh sách rỗng

    while ready không rỗng:
        lấy một đỉnh u từ ready
        thêm u vào result

        for mỗi cạnh u -> v:
            indegree[v] = indegree[v] - 1
            if indegree[v] == 0:
                thêm v vào ready

    if số đỉnh trong result < |V|:
        báo đồ thị có chu trình
    else:
        trả về result
```

Một đỉnh có bậc vào bằng 0 là công việc hiện không còn công việc tiên quyết nào chưa được xử lý. Vì thế có thể đưa nó vào đầu phần thứ tự còn lại.

### Vì sao thuật toán đúng?

Khi chọn đỉnh `u` có bậc vào bằng 0, không có cạnh từ một đỉnh chưa được đưa vào kết quả đi đến `u`. Vì vậy, không có công việc chưa được xử lý nào bắt buộc phải đứng trước `u`.

Sau khi đưa `u` vào kết quả, ta xóa các cạnh `u→v`, tương đương với việc đánh dấu `u` đã hoàn thành và cập nhật số tiên quyết còn lại của `v`. Bất biến của thuật toán là mọi đỉnh đã được đưa vào kết quả đều đứng sau các tiên quyết của chúng và thứ tự đã tạo không vi phạm cạnh nào.

Nếu thuật toán xử lý được tất cả đỉnh, kết quả là thứ tự topo. Nếu còn đỉnh nhưng không còn đỉnh nào có bậc vào bằng 0, phần đồ thị còn lại có chu trình: nếu cứ lần theo một cạnh đi vào từ mỗi đỉnh, vì số đỉnh hữu hạn nên cuối cùng phải lặp lại một đỉnh. Khi có chu trình, không thể xếp tất cả đỉnh theo cách mỗi cạnh đều đi từ vị trí trước đến vị trí sau.

### Độ phức tạp

Nếu dùng danh sách kề và hàng đợi thông thường, mỗi đỉnh được đưa vào và lấy ra tối đa một lần, mỗi cạnh được xử lý một lần. Vì vậy thời gian chạy là:

\[
O(|V|+|E|).
\]

Không gian phụ trợ cho bậc vào, hàng đợi và kết quả là `O(|V|)`; biểu diễn danh sách kề của đồ thị cần `O(|V|+|E|)`.

Nếu chọn đỉnh sẵn sàng theo một ưu tiên cụ thể bằng hàng đợi ưu tiên, thời gian có thể tăng do chi phí thao tác trên cấu trúc ưu tiên. Đổi lại, thuật toán có thể tạo ra thứ tự topo theo tiêu chí phụ như mã định danh hoặc độ ưu tiên.

## 10. Nhiều thứ tự hợp lệ và cách chọn giữa chúng

Khi có nhiều đỉnh bậc vào bằng 0, thuật toán Kahn có thể chọn bất kỳ đỉnh nào trong số đó. Mỗi lựa chọn hợp lệ có thể dẫn đến một thứ tự topo khác.

Trong ví dụ `A→C`, `B→C`, `C→D`, ban đầu cả `A` và `B` đều có bậc vào bằng 0. Nếu chọn `A` trước, kết quả có thể là `A,B,C,D`; nếu chọn `B` trước, kết quả có thể là `B,A,C,D`.

Nếu cần kết quả ổn định giữa nhiều lần chạy, có thể quy định tiêu chí phá hòa, chẳng hạn:

- Ưu tiên mã công việc theo thứ tự từ điển.
- Ưu tiên công việc có độ ưu tiên cao hơn.
- Ưu tiên thời điểm sẵn sàng sớm hơn.

Tiêu chí phá hòa chọn một thứ tự tuyến tính mở rộng cụ thể trong số nhiều thứ tự hợp lệ. Nó không thay đổi quan hệ phụ thuộc ban đầu và không biến các công việc độc lập thành có quan hệ phụ thuộc về mặt nghiệp vụ.

## 11. Chu trình phụ thuộc và tính bất khả thi

Giả sử có các ràng buộc:

\[
A\prec B,\qquad B\prec C,\qquad C\prec A.
\]

Theo tính bắc cầu, ta suy ra `A≺A`, trái với tính phi phản xạ. Không tồn tại thứ tự tuyến tính nào có thể đặt `A` trước `B`, `B` trước `C` và `C` trước `A` cùng lúc.

Trong đồ thị, các ràng buộc tạo thành chu trình có hướng. Một đồ thị có chu trình không có thứ tự topo. Thuật toán Kahn sẽ dừng khi vẫn còn đỉnh chưa xử lý nhưng hàng đợi đỉnh bậc vào bằng 0 đã rỗng.

Chu trình phụ thuộc thường biểu thị lỗi mô hình hóa hoặc một quy trình cần thay đổi:

- Công việc A chờ B, trong khi B lại chờ A.
- Hai mô-đun phần mềm phụ thuộc vòng lẫn nhau.
- Hai trạng thái quy trình yêu cầu hoàn thành trước nhau.

Muốn khắc phục, cần xác định cạnh nào không đúng, tách một công việc thành các bước nhỏ hơn, hoặc thay đổi điều kiện để phá vòng phụ thuộc. Không thể giải quyết chu trình chỉ bằng cách chọn một thứ tự tuyến tính khác.

## 12. Thứ tự tuyến tính mở rộng không phải lịch thực thi tối ưu

Một thứ tự tuyến tính mở rộng chỉ xác định vị trí tương đối của các công việc. Nó không tự mô tả:

- Thời lượng mỗi công việc.
- Số bộ xử lý hoặc tài nguyên sẵn có.
- Hai công việc có thể chạy đồng thời hay không.
- Hạn chót, chi phí hoặc mức ưu tiên.
- Thời điểm bắt đầu và kết thúc thực tế.

Nếu `A` và `B` không so sánh được, quan hệ phụ thuộc cho phép cả hai thứ tự `A,B` và `B,A`. Nếu hệ thống có đủ tài nguyên, hai công việc còn có thể chạy song song. Một thứ tự tuyến tính mở rộng là cách tuyến tính hóa các ràng buộc, không phải bằng chứng rằng các công việc phải chạy tuần tự.

Để tìm lịch tối ưu về thời gian, cần thêm dữ liệu thời lượng, tài nguyên và mô hình tối ưu hóa. Chẳng hạn, bài toán đường găng (critical path) phân tích các đường phụ thuộc có tổng thời lượng lớn nhất; nó trả lời câu hỏi khác với việc chỉ tìm một thứ tự topo.

## 13. Thứ tự phụ thuộc và thứ tự ưu tiên

Không nên nhầm quan hệ phụ thuộc với quan hệ ưu tiên. Nếu `A≺B`, điều đó có nghĩa `A` là điều kiện tiên quyết của `B`; nó không có nghĩa `A` quan trọng hơn `B` hoặc phải được ưu tiên về tài nguyên trong mọi hoàn cảnh.

Một công việc có thể được ưu tiên cao nhưng vẫn phải chờ công việc tiên quyết. Ngược lại, một công việc có thể không quan trọng nhưng phải hoàn tất trước vì nó cung cấp dữ liệu đầu vào.

Trong một poset, phần tử tối tiểu là phần tử không có phần tử nào đứng trước nó. Phần tử nhỏ nhất (least element) là phần tử đứng trước hoặc bằng mọi phần tử khác. Một poset có thể có nhiều phần tử tối tiểu nhưng nhiều nhất một phần tử nhỏ nhất. Khi lập lịch, các đỉnh bậc vào bằng 0 tương ứng với các phần tử tối tiểu trong phần đồ thị còn lại; không nhất thiết chỉ có một đỉnh sẵn sàng.

Sự phân biệt này giải thích vì sao thuật toán Kahn có thể có nhiều lựa chọn ở mỗi bước: nhiều công việc có thể cùng không còn tiên quyết chưa xử lý.

## 14. Các lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Coi quan hệ phụ thuộc là thứ tự toàn phần | Các công việc độc lập không cần có thứ tự bắt buộc | Dùng thứ tự bộ phận để mô tả đúng các ràng buộc |
| Nghĩ hai phần tử không so sánh được là không có liên hệ nghiệp vụ | Chúng chỉ không bị ràng buộc thứ tự trước-sau | Phân biệt độc lập về thứ tự với các loại liên hệ khác |
| Xem mọi thứ tự topo là duy nhất | Một DAG có thể có nhiều đỉnh sẵn sàng cùng lúc | Kiểm tra các cặp không so sánh được và các lựa chọn phá hòa |
| Thêm thứ tự tùy ý rồi xem đó là phụ thuộc gốc | Lựa chọn tuyến tính hóa không phải ràng buộc ban đầu | Ghi rõ thứ tự nào là bắt buộc và thứ tự nào là quy ước |
| Bỏ qua phụ thuộc gián tiếp | Có thể xếp công việc trước một tiên quyết bắc cầu | Dùng quan hệ đạt được hoặc bảo đảm mọi cạnh trực tiếp được giữ |
| Chấp nhận chu trình trong quan hệ “phải trước” | Không có thứ tự tuyến tính thỏa tất cả cạnh | Phát hiện chu trình và sửa mô hình phụ thuộc |
| Nhầm thứ tự topo với lịch tối ưu | Thứ tự topo không xét thời lượng và tài nguyên | Bổ sung mô hình lập lịch khi cần tối ưu |
| Chỉ chọn đỉnh bất kỳ mà không cập nhật bậc vào | Có thể đưa công việc vào trước khi tiên quyết hoàn tất | Giảm bậc vào của các đỉnh kề sau mỗi lần loại đỉnh |

## 15. Quy trình xây dựng và kiểm tra thứ tự tuyến tính mở rộng

Khi cần tạo một trình tự từ các ràng buộc phụ thuộc, hãy thực hiện:

1. **Xác định tập phần tử:** liệt kê các công việc, sự kiện hoặc đối tượng cần sắp xếp.
2. **Xác định chiều quan hệ:** quy ước rõ `x≺y` có nghĩa `x` phải xảy ra trước `y`.
3. **Liệt kê các phụ thuộc trực tiếp:** ghi các cặp bắt buộc theo yêu cầu nghiệp vụ.
4. **Kiểm tra tính nhất quán:** tìm chu trình; nếu có, các ràng buộc không thể được thỏa mãn đồng thời.
5. **Tạo thứ tự topo:** dùng thuật toán Kahn hoặc DFS để xây dựng một thứ tự tuyến tính mở rộng.
6. **Kiểm tra kết quả:** xác nhận mọi đỉnh xuất hiện đúng một lần và mọi cạnh `u→v` đều có `u` đứng trước `v`.
7. **Xử lý nhiều lựa chọn:** nếu cần kết quả xác định, nêu rõ quy tắc phá hòa.
8. **Phân biệt với lập lịch:** nếu cần tối ưu thời gian hoặc tài nguyên, bổ sung mô hình và tiêu chí tối ưu tương ứng.

Trước khi kết luận, hãy tự hỏi:

- Quan hệ đã phản xạ/phi phản xạ, bắc cầu và phản đối xứng đúng theo loại ký hiệu đang dùng chưa?
- Mọi phụ thuộc gián tiếp có được bảo toàn không?
- Các cặp không so sánh được có đang bị gán thứ tự tùy ý mà không ghi rõ không?
- Có chu trình làm cho bài toán không thể sắp xếp không?
- Thứ tự tìm được là một thứ tự hợp lệ hay đang được tuyên bố nhầm là tối ưu?

## 16. Ghi nhớ

- Thứ tự bộ phận chỉ so sánh những cặp được ràng buộc; các phần tử không so sánh được không có thứ tự bắt buộc giữa chúng.
- Thứ tự toàn phần so sánh được mọi cặp phần tử khác nhau.
- Thứ tự tuyến tính mở rộng là một thứ tự toàn phần bảo toàn mọi quan hệ của thứ tự bộ phận ban đầu.
- Mọi poset hữu hạn đều có ít nhất một thứ tự tuyến tính mở rộng; nếu poset không toàn phần thì có nhiều hơn một thứ tự tuyến tính mở rộng.
- Thứ tự topo của DAG chính là cách tuyến tính hóa các phụ thuộc.
- Thuật toán Kahn tạo thứ tự topo trong thời gian `O(|V|+|E|)` với danh sách kề và hàng đợi thông thường.
- Chu trình phụ thuộc khiến không tồn tại thứ tự topo và cần được xử lý ở mô hình ràng buộc.
- Một thứ tự tuyến tính mở rộng là một trình tự hợp lệ, không tự động là lịch thực thi tối ưu hoặc yêu cầu các công việc độc lập phải chạy tuần tự.
