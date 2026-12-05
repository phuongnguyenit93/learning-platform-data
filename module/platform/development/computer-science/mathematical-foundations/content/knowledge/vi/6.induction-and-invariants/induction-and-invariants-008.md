# Bất biến và cách phát hiện đại lượng được bảo toàn

Khi một hệ thống thay đổi trạng thái qua nhiều bước, không phải mọi đặc điểm của trạng thái đều thay đổi. Có những tính chất luôn đúng sau mỗi chuyển trạng thái; ta gọi chúng là **bất biến**. Trong số đó, có những đại lượng giữ nguyên giá trị qua mọi bước, được gọi là **đại lượng được bảo toàn**. Nhận ra các tính chất này giúp ta chứng minh một quá trình không thể đi đến trạng thái nhất định, kiểm tra thuật toán và phát hiện lỗi trong mô hình.

Trong khoa học máy tính, bất biến xuất hiện trong vòng lặp, thuật toán trên đồ thị, cấu trúc dữ liệu, phép biến đổi dữ liệu và chứng minh bằng quy nạp. Kỹ năng quan trọng là xác định trạng thái, mô tả các thao tác được phép, đề xuất đại lượng ứng viên rồi chứng minh rằng thao tác không làm mất tính chất đó.

## 1. Trạng thái và chuyển trạng thái

Để tìm bất biến, trước hết cần mô tả hệ thống bằng trạng thái và quy tắc thay đổi.

- **Trạng thái** chứa thông tin cần thiết để mô tả hệ thống tại một thời điểm, chẳng hạn vị trí các phần tử trong mảng, số lượng vật ở mỗi ngăn hoặc các đỉnh đã được duyệt.
- **Chuyển trạng thái** là một thao tác biến trạng thái hiện tại thành trạng thái tiếp theo, chẳng hạn đổi chỗ hai phần tử, di chuyển một vật hoặc tăng biến đếm.
- **Trạng thái ban đầu** là trạng thái mà quá trình bắt đầu.
- **Trạng thái đạt được** là trạng thái có thể xuất hiện sau một số hữu hạn chuyển trạng thái hợp lệ từ trạng thái ban đầu.

Ký hiệu `S` là tập trạng thái và `T` là quan hệ chuyển trạng thái. Nếu từ trạng thái `s` có thể thực hiện một bước để đến `s'`, ta viết:

\[
s\;T\;s'.
\]

Một quá trình là một dãy:

\[
s_0\;T\;s_1\;T\;s_2\;T\;\cdots\;T\;s_k.
\]

Trong đó `s₀` là trạng thái ban đầu. Bất biến là tính chất được duy trì trên mọi trạng thái đạt được, chứ không chỉ đúng ở một vài thời điểm được quan sát.

## 2. Bất biến là gì?

Một vị từ `I(s)` là bất biến nếu:

1. **Khởi tạo:** `I(s₀)` đúng với mọi trạng thái ban đầu được phép.
2. **Bảo toàn:** với mọi chuyển trạng thái hợp lệ `s T s'`, nếu `I(s)` đúng thì `I(s')` cũng đúng.

Từ hai điều kiện này, bằng quy nạp theo số bước chuyển trạng thái, ta suy ra `I` đúng ở mọi trạng thái đạt được.

\[
I(s_0)\land
\forall s,s'\;(I(s)\land sTs'\Rightarrow I(s'))
\Rightarrow
\forall k\ge 0,\ I(s_k).
\]

Bất biến không nhất thiết là một con số. Nó có thể là một quan hệ, một giới hạn, một điều kiện logic hoặc một cấu trúc dữ liệu luôn được duy trì. Ví dụ:

- Mọi chỉ số trong một đoạn đã xử lý đều nằm trong giới hạn mảng.
- Tập phần tử hiện có luôn bằng một hoán vị của tập phần tử ban đầu.
- Tổng số token trong hai ngăn luôn bằng tổng ban đầu.
- Mỗi đỉnh trong đồ thị được đánh dấu đã thăm đều có thể đi tới từ đỉnh bắt đầu theo một đường đi hợp lệ.

Một tính chất đúng ở trạng thái ban đầu chưa chắc là bất biến. Ta còn phải chứng minh mọi thao tác được phép đều duy trì nó.

## 3. Đại lượng được bảo toàn là gì?

Đại lượng được bảo toàn là một hàm đo trạng thái có giá trị không đổi qua mọi chuyển trạng thái hợp lệ. Gọi:

\[
f:S\rightarrow A
\]

là hàm từ tập trạng thái sang một miền giá trị `A`. Đại lượng `f` được bảo toàn nếu:

\[
\forall s,s'\in S,\quad sTs'\Rightarrow f(s')=f(s).
\]

Nếu hệ thống bắt đầu ở `s₀`, ta có:

\[
f(s_k)=f(s_{k-1})=\cdots=f(s_0).
\]

Điều này cho biết giá trị của đại lượng không phụ thuộc số bước đã thực hiện.

**Đại lượng được bảo toàn là một dạng bất biến:** vị từ `I(s): f(s)=c`, với `c=f(s₀)`, luôn đúng. Nhưng không phải mọi bất biến đều là một đại lượng số không đổi. Ví dụ, giới hạn `0 ≤ i ≤ n` của chỉ số vòng lặp có thể vẫn đúng trong khi `i` tăng sau mỗi bước.

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| Bất biến | Một tính chất luôn đúng trên mọi trạng thái đạt được | `0 ≤ i ≤ n` |
| Đại lượng được bảo toàn | Giá trị của một hàm trạng thái luôn không đổi | Tổng số token ở hai ngăn |
| Đại lượng thay đổi có quy luật | Giá trị thay đổi nhưng có thể giúp xây dựng bất biến khác | Số phần tử đã xử lý tăng mỗi vòng |

Sự phân biệt này giúp chọn đúng mục tiêu chứng minh. Khi tìm một đại lượng bảo toàn, ta tìm hàm `f` không đổi. Khi tìm bất biến nói chung, ta có thể tìm bất kỳ vị từ nào được khởi tạo đúng và được bảo toàn.

## 4. Ví dụ cơ bản: di chuyển token giữa hai ngăn

Giả sử có hai ngăn `A` và `B` chứa lần lượt `a` và `b` token. Mỗi thao tác chuyển một token từ ngăn này sang ngăn kia. Trạng thái là cặp `(a,b)`, với `a,b` là số nguyên không âm.

Nếu chuyển một token từ `A` sang `B`, trạng thái thay đổi:

\[
(a,b)\rightarrow(a-1,b+1),\quad a>0.
\]

Nếu chuyển một token từ `B` sang `A`:

\[
(a,b)\rightarrow(a+1,b-1),\quad b>0.
\]

Xét đại lượng:

\[
f(a,b)=a+b.
\]

Với thao tác thứ nhất:

\[
f(a-1,b+1)=(a-1)+(b+1)=a+b=f(a,b).
\]

Với thao tác thứ hai:

\[
f(a+1,b-1)=(a+1)+(b-1)=a+b=f(a,b).
\]

Vậy tổng số token được bảo toàn. Nếu ban đầu có 12 token, mọi trạng thái đạt được đều thỏa `a+b=12`. Từ đó có thể kết luận trạng thái `(5,6)` không thể đạt được vì tổng của nó bằng 11.

Đây là cách sử dụng đại lượng bảo toàn để chứng minh một trạng thái không thể xảy ra: xác định một điều kiện cần mà mọi trạng thái đạt được phải thỏa, rồi chỉ ra trạng thái đích vi phạm điều kiện đó.

## 5. Ví dụ: tính chẵn lẻ khi lật hai bit

Một chuỗi bit có thể được xem là trạng thái. Giả sử thao tác được phép là chọn đúng hai vị trí khác nhau và đảo bit ở cả hai vị trí (`0` thành `1`, `1` thành `0`).

Xét số lượng bit `1` trong chuỗi. Mỗi thao tác có thể:

- Giảm số bit `1` đi 2 nếu cả hai bit được chọn đều là `1`.
- Tăng số bit `1` lên 2 nếu cả hai bit đều là `0`.
- Giữ nguyên số bit `1` nếu một bit là `0` và bit kia là `1`.

Vì số lượng bit `1` chỉ thay đổi thêm hoặc bớt 2, tính chẵn lẻ của số lượng bit `1` được bảo toàn. Nếu trạng thái đầu có số bit `1` chẵn, mọi trạng thái đạt được cũng có số bit `1` chẵn. Vì thế, chuỗi đích có đúng một bit `1` là không thể đạt được.

Đại lượng được bảo toàn ở đây không phải số lượng bit `1` chính xác, vì số lượng có thể thay đổi. Đại lượng được bảo toàn là phần dư modulo 2:

\[
f(s)=\#1(s)\bmod 2.
\]

Ví dụ này minh họa một kỹ thuật tìm bất biến rất hữu ích: khi giá trị thay đổi theo bội số của một số `m`, hãy thử xét phần dư modulo `m`.

## 6. Cách phát hiện đại lượng được bảo toàn

Không có một công thức duy nhất để tìm bất biến cho mọi bài toán. Tuy nhiên, có thể sử dụng một quy trình có hệ thống.

### Bước 1: Xác định trạng thái và thao tác

Liệt kê những thành phần nào có thể thay đổi và chính xác từng thao tác làm gì. Đừng chỉ mô tả chung chung rằng “hệ thống cập nhật dữ liệu”; hãy viết phép cập nhật cụ thể.

Ví dụ, nếu thao tác chuyển một phần tử từ danh sách `A` sang `B`, trạng thái phải bao gồm nội dung của cả hai danh sách. Nếu chỉ theo dõi `A`, ta có thể bỏ sót thông tin được chuyển sang `B`.

### Bước 2: Tìm những thứ không bị tạo thêm hoặc mất đi

Hỏi:

- Tổng số đối tượng có giữ nguyên không?
- Mỗi đối tượng có còn xuất hiện đúng một lần không?
- Tổng trọng lượng, tổng giá trị hoặc tổng số lượng có thay đổi không?
- Các thao tác chỉ di chuyển, hoán đổi hay phân phối lại đối tượng?
- Có thuộc tính nào chỉ thay đổi theo một lượng cố định hoặc theo bội số của `m` không?

Các câu hỏi này gợi ý những ứng viên như tổng, số lượng, đa tập, phần dư, số lượng phần tử theo loại hoặc một quan hệ thứ tự.

### Bước 3: Tính ảnh hưởng của một thao tác

Với đại lượng ứng viên `f`, hãy tính:

\[
\Delta f=f(s')-f(s).
\]

Nếu `Δf = 0` với mọi thao tác hợp lệ, `f` là ứng viên đại lượng được bảo toàn. Nếu `Δf` không luôn bằng 0 nhưng luôn là bội của `m`, hãy thử `f mod m`.

Ví dụ, nếu thao tác luôn tăng một số lượng thêm 2 hoặc giảm 2, số lượng chính xác không bảo toàn nhưng tính chẵn lẻ được bảo toàn.

### Bước 4: Kiểm tra trạng thái ban đầu

Tính giá trị của đại lượng ở trạng thái ban đầu. Đại lượng bảo toàn có giá trị hằng số bằng giá trị này. Với một bất biến dạng vị từ, kiểm tra vị từ đúng ở tất cả trạng thái ban đầu hợp lệ.

### Bước 5: Chứng minh cho mọi thao tác

Không chỉ kiểm tra một vài thao tác mẫu. Cần phân loại tất cả trường hợp chuyển trạng thái có thể xảy ra và chứng minh đại lượng hoặc vị từ được giữ nguyên trong từng trường hợp.

### Bước 6: Dùng bất biến để suy ra điều cần biết

Sau khi chứng minh bất biến, so sánh nó với điều kiện của trạng thái đích hoặc hậu điều kiện thuật toán. Nếu trạng thái đích vi phạm bất biến, trạng thái đó không thể đạt được. Nếu bất biến kết hợp với điều kiện dừng suy ra hậu điều kiện, ta có một phần chứng minh tính đúng đắn.

## 7. Những mẫu đại lượng bảo toàn thường gặp

| Mẫu thao tác | Ứng viên nên kiểm tra | Lý do |
|---|---|---|
| Hoán đổi vị trí phần tử | Đa tập phần tử, số lần xuất hiện từng giá trị, tổng | Hoán đổi thay đổi vị trí nhưng không tạo hoặc xóa phần tử |
| Chuyển đối tượng giữa các nhóm | Tổng số đối tượng trong tất cả nhóm | Một nhóm giảm đúng lượng nhóm kia tăng |
| Cộng hoặc trừ bội số của `m` | Phần dư modulo `m` | Thay đổi không làm đổi phần dư |
| Lật đồng thời hai bit | Tính chẵn lẻ số bit `1` | Số bit `1` thay đổi một lượng chẵn |
| Di chuyển trên lưới theo một số bước | Màu ô hoặc tọa độ modulo | Mỗi bước có thể đổi màu hoặc thay đổi phần dư theo quy luật |
| Biến đổi cấu trúc nhưng giữ liên kết | Tính chất về số thành phần hoặc quan hệ reachability | Cần phân tích xem thao tác có thêm/bớt liên kết hay không |

Đây là các gợi ý, không phải khẳng định rằng mọi thao tác cùng loại đều bảo toàn các đại lượng trên. Ví dụ, hoán đổi phần tử bảo toàn đa tập nhưng thao tác xóa phần tử thì không. Phải kiểm tra đúng quy tắc của bài toán.

## 8. Bất biến trong thuật toán sắp xếp

Thuật toán sắp xếp thay đổi vị trí phần tử nhưng phải bảo toàn nội dung đầu vào. Một cách mô hình hóa là xem mảng như một đa tập: với mỗi giá trị `v`, số lần xuất hiện của `v` trước và sau khi sắp xếp phải bằng nhau.

Gọi `count(A,v)` là số lần giá trị `v` xuất hiện trong mảng `A`. Bất biến cần giữ là:

\[
\forall v,\quad count(A_{current},v)=count(A_{initial},v).
\]

Đại lượng được bảo toàn là số lần xuất hiện của từng giá trị, hay toàn bộ đa tập phần tử. Tổng các phần tử cũng được bảo toàn khi chỉ hoán đổi, nhưng chỉ bảo toàn tổng là chưa đủ để chứng minh không mất hoặc thêm phần tử. Ví dụ, mảng `[1,4]` và `[2,3]` có cùng tổng nhưng khác đa tập.

Để chứng minh thuật toán sắp xếp đúng, ngoài bất biến bảo toàn phần tử, ta còn cần chứng minh kết quả có thứ tự không giảm:

\[
\forall i\;(0\le i<n-1\Rightarrow A[i]\le A[i+1]).
\]

Hai tính chất bổ sung cho nhau: một tính chất bảo đảm kết quả được sắp xếp; tính chất kia bảo đảm kết quả chứa đúng dữ liệu ban đầu.

## 9. Bất biến vòng lặp và quy nạp

Một bất biến vòng lặp là vị từ về các biến chương trình, đúng trước và sau mỗi lần lặp trong phạm vi thực thi. Nó được chứng minh bằng cấu trúc quy nạp:

- **Cơ sở:** bất biến đúng trước lần lặp đầu tiên.
- **Bước quy nạp:** giả sử bất biến đúng ở đầu một lần lặp; chứng minh thân vòng lặp và cập nhật giữ nó đúng ở đầu lần tiếp theo.
- **Kết thúc:** khi điều kiện vòng lặp sai, kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.

Ví dụ, thuật toán tính tổng `n` phần tử đầu mảng:

```java
static long sum(int[] values) {
    long total = 0;
    int i = 0;

    while (i < values.length) {
        total += values[i];
        i++;
    }

    return total;
}
```

Một bất biến phù hợp ở đầu mỗi vòng lặp là:

\[
0\le i\le n
\quad\land\quad
total=\sum_{j=0}^{i-1}values[j],
\]

trong đó `n = values.length`.

**Khởi tạo:** ban đầu `i = 0`, `total = 0`; tổng trên đoạn rỗng được quy ước bằng 0, nên bất biến đúng.

**Bảo toàn:** nếu bất biến đúng và `i < n`, thân vòng lặp cộng `values[i]` vào `total` rồi tăng `i` lên 1. Giá trị mới của `total` bằng tổng các phần tử từ `0` đến chỉ số mới trừ 1, nên bất biến tiếp tục đúng.

**Kết thúc:** vòng lặp dừng khi `i < n` sai. Kết hợp `i ≤ n` từ bất biến, ta có `i = n`. Khi đó `total` bằng tổng tất cả phần tử của mảng.

Ở đây `i` không phải đại lượng được bảo toàn vì nó tăng mỗi vòng. Bất biến là quan hệ giữa `i` và `total`: giá trị `total` luôn khớp với phần tiền tố đã xử lý. Đây là ví dụ cho thấy bất biến rộng hơn đại lượng không đổi.

## 10. Phân tích độ phức tạp khi kiểm tra bất biến

Một bất biến có thể rất hữu ích về mặt chứng minh nhưng việc kiểm tra trực tiếp nó trong chương trình có thể tốn kém. Ví dụ, kiểm tra đa tập của hai mảng bằng cách đếm mọi giá trị có thể tốn thời gian lớn nếu làm lại sau mỗi lần hoán đổi.

Khi phân tích thuật toán, cần phân biệt:

- **Bất biến dùng trong chứng minh:** tính chất toán học được lập luận là luôn đúng.
- **Kiểm tra bất biến lúc chạy:** phép tính bổ sung để phát hiện trạng thái sai trong debug hoặc kiểm thử.
- **Cách duy trì bất biến:** cấu trúc dữ liệu hoặc cập nhật cho phép bảo toàn tính chất mà không phải tính lại toàn bộ.

Nếu một lần cập nhật làm thay đổi một lượng nhỏ dữ liệu, có thể cập nhật đại lượng tổng hợp bằng phần chênh lệch thay vì tính lại từ đầu. Chẳng hạn, khi chuyển `k` đối tượng từ nhóm `A` sang nhóm `B`, tổng số đối tượng của hai nhóm không đổi; không cần duyệt tất cả đối tượng nếu chỉ cần theo dõi hai bộ đếm.

Độ phức tạp phải được phân tích theo cách biểu diễn và thao tác thực tế. Một bất biến không tự động làm thuật toán nhanh hơn; giá trị của nó là cung cấp một thuộc tính có thể dùng để chứng minh, kiểm tra hoặc thiết kế cập nhật.

## 11. Những lỗi thường gặp khi tìm bất biến

**Chỉ kiểm tra trạng thái ban đầu.** Một tính chất đúng ban đầu chưa chắc được duy trì sau thao tác. Cần chứng minh bước bảo toàn cho mọi chuyển trạng thái.

**Nhầm đại lượng không đổi với bất biến nói chung.** Một chỉ số có thể tăng liên tục nhưng vẫn thỏa `0 ≤ i ≤ n`. Tính chất này là bất biến dù giá trị `i` không được bảo toàn.

**Chọn đại lượng quá yếu.** Tổng phần tử được bảo toàn không chứng minh đa tập được bảo toàn. Hai mảng khác nhau vẫn có thể có cùng tổng. Hãy chọn đại lượng đủ mạnh để loại trừ trạng thái sai đang quan tâm.

**Bỏ qua một loại thao tác.** Nếu hệ thống có cả thao tác di chuyển và xóa, tổng số đối tượng chỉ được bảo toàn bởi thao tác di chuyển. Cần kiểm tra mọi thao tác được phép.

**Quên điều kiện biên.** Trạng thái rỗng, chỉ có một phần tử, chỉ số ở đầu hoặc cuối miền có thể làm bất biến sai nếu không được định nghĩa cẩn thận.

**Dùng quan sát hữu hạn thay cho chứng minh.** Thử nhiều lần thấy tổng không đổi không bảo đảm mọi chuỗi thao tác đều giữ tổng. Cần chứng minh công thức chuyển trạng thái.

**Bỏ qua tràn số hoặc kiểu dữ liệu.** Một tổng được bảo toàn trong số học nguyên không giới hạn có thể không được biểu diễn đúng bằng kiểu số nguyên hữu hạn nếu phép tính trung gian tràn.

## 12. Quy trình tìm và sử dụng bất biến

Khi giải một bài toán, có thể áp dụng trình tự sau:

1. **Mô tả trạng thái:** liệt kê những giá trị cần thiết để biết hệ thống đang ở đâu.
2. **Liệt kê chuyển trạng thái:** viết rõ mọi thao tác hợp lệ và điều kiện thực hiện.
3. **Đề xuất ứng viên:** thử tổng, số lượng, phần dư, đa tập, quan hệ thứ tự, giới hạn hoặc khả năng đạt tới.
4. **Tính thay đổi:** so sánh ứng viên trước và sau từng thao tác; tìm đại lượng có `Δf = 0` hoặc có phần dư không đổi.
5. **Kiểm tra cơ sở:** xác nhận tính chất đúng ở mọi trạng thái ban đầu.
6. **Chứng minh bảo toàn:** chứng minh mọi thao tác duy trì tính chất.
7. **Suy ra kết luận:** dùng bất biến để loại trừ trạng thái không thể đạt được, chứng minh hậu điều kiện hoặc giải thích giới hạn của thuật toán.
8. **Kiểm tra phạm vi cài đặt:** xét kiểu dữ liệu, tràn số, dữ liệu rỗng và chi phí duy trì bất biến.

Nếu một ứng viên không được bảo toàn, đừng cố giữ nó bằng mọi giá. Hãy xem phần thay đổi có quy luật nào: giá trị có thể đổi theo bội số, giữ nguyên phần dư, bị chặn trong một khoảng hoặc kết hợp với biến khác thành một bất biến.

## 13. Tự kiểm tra

1. Một thao tác chuyển một token từ ngăn `A` sang ngăn `B`. Đại lượng nào được bảo toàn nếu không có thao tác tạo hoặc xóa token?
2. Một chuỗi bit cho phép lật đồng thời hai bit. Vì sao tính chẵn lẻ của số bit `1` không đổi?
3. Trong thuật toán sắp xếp chỉ dùng phép hoán đổi, vì sao tổng các phần tử được bảo toàn nhưng chưa đủ để chứng minh kết quả là hoán vị của đầu vào?
4. Với vòng lặp tính tổng tiền tố, viết một bất biến liên hệ `i` và `total`.
5. Nêu ba điều kiện cần chứng minh để xác lập bất biến vòng lặp.
6. Nếu một đại lượng thay đổi mỗi bước nhưng luôn thay đổi thêm hoặc bớt bội số của 5, ta nên thử bất biến nào?
7. Vì sao thử một số trạng thái không đủ để chứng minh đại lượng được bảo toàn?

**Gợi ý trả lời:**

1. Tổng số token `a+b` trong hai ngăn.
2. Mỗi lần lật hai bit làm số bit `1` thay đổi `-2`, `0` hoặc `+2`, nên phần dư modulo 2 không đổi.
3. Hai mảng khác nhau có thể có cùng tổng; ví dụ `[1,4]` và `[2,3]`. Cần bảo toàn số lần xuất hiện của từng giá trị, tức đa tập phần tử.
4. `0 ≤ i ≤ n` và `total = Σ(j=0 đến i-1) a[j]` ở đầu mỗi vòng.
5. Khởi tạo, bảo toàn qua một bước lặp và kết hợp bất biến với điều kiện kết thúc để suy ra hậu điều kiện.
6. Phần dư của đại lượng đó modulo 5.
7. Vì còn những chuyển trạng thái khác chưa được thử; phải chứng minh quy tắc cập nhật cho mọi thao tác hợp lệ.

## Kết luận

Bất biến là tính chất đúng ở trạng thái ban đầu và được duy trì qua mọi chuyển trạng thái hợp lệ. Đại lượng được bảo toàn là trường hợp đặc biệt trong đó một hàm của trạng thái giữ nguyên giá trị. Để tìm chúng, hãy mô tả trạng thái và thao tác, thử các đại lượng như tổng, số lượng, đa tập hoặc phần dư, rồi chứng minh khởi tạo và bảo toàn. Trong thuật toán, bất biến vòng lặp nối trạng thái ban đầu với hậu điều kiện bằng lập luận quy nạp. Khi áp dụng vào chương trình, cần kiểm tra thêm miền dữ liệu, kiểu số và chi phí của cách duy trì tính chất.
