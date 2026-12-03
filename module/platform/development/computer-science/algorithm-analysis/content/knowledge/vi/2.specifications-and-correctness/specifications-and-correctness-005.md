# Hàm biến thiên và chứng minh vòng lặp dừng

Một vòng lặp có thể thực hiện đúng các bước xử lý nhưng vẫn không kết thúc. Chẳng hạn, nếu biến điều khiển không thay đổi hoặc điều kiện lặp luôn đúng, chương trình có thể chạy mãi. Khi chứng minh một thuật toán đúng, ta vì vậy cần trả lời hai câu hỏi riêng: nếu thuật toán kết thúc thì kết quả có đúng không, và thuật toán có chắc chắn kết thúc với mọi đầu vào hợp lệ không?

**Hàm biến thiên** (còn gọi là hàm giảm hoặc hàm xếp hạng, *loop variant* hay *ranking function*) là công cụ toán học để chứng minh câu hỏi thứ hai. Hàm này gán cho trạng thái hiện tại của vòng lặp một giá trị thuộc một tập có thứ tự tốt, thường là số nguyên không âm. Ta chứng minh rằng mỗi lần lặp làm giá trị đó giảm nghiêm ngặt. Vì không thể giảm mãi trong tập số nguyên không âm, vòng lặp phải dừng sau hữu hạn bước.

## 1. Phân biệt tính đúng đắn và tính dừng

Xét vòng lặp:

~~~python
while condition:
    update_state()
~~~

Mỗi lần kiểm tra, chương trình đánh giá điều kiện. Nếu điều kiện đúng, thân vòng lặp được thực hiện rồi điều kiện được kiểm tra lại. Vòng lặp dừng khi điều kiện sai hoặc khi chương trình chủ động thoát bằng một lệnh như break hay return.

Có ba tình huống cần phân biệt:

- Thân vòng lặp không làm điều kiện trở thành sai, nên vòng lặp có thể tiếp tục vô hạn.
- Thân vòng lặp có thể làm giảm một đại lượng nào đó, nhưng đại lượng ấy không bị chặn dưới trong miền giá trị đang xét.
- Thân vòng lặp kết thúc và trạng thái tiến gần đến điều kiện dừng theo một thước đo được kiểm soát; khi đó có thể chứng minh vòng lặp dừng.

Một **bất biến vòng lặp** (*loop invariant*) là mệnh đề phải đúng trước lần lặp đầu tiên và vẫn đúng sau mỗi lần thực hiện thân vòng lặp. Bất biến giúp lập luận về trạng thái và tính đúng của kết quả. Tuy nhiên, bất biến không tự chứng minh vòng lặp dừng. Ví dụ, mệnh đề **x >= 0** có thể luôn đúng trong vòng lặp **while x >= 0: pass**, nhưng nó không cho biết chương trình sẽ thoát.

Hàm biến thiên giải quyết phần còn thiếu: nó đo tiến triển đến lúc kết thúc. Hai công cụ thường được dùng cùng nhau:

| Công cụ | Câu hỏi chính | Điều cần chứng minh |
|---|---|---|
| Bất biến vòng lặp | Trạng thái có giữ được các tính chất cần thiết không? | Mệnh đề đúng ban đầu và được bảo toàn qua mỗi lần lặp |
| Hàm biến thiên | Vì sao vòng lặp không thể tiếp tục mãi? | Giá trị thuộc một miền có thứ tự tốt và giảm nghiêm ngặt qua mỗi lần lặp tiếp diễn |

Để chứng minh **tính đúng toàn phần** (*total correctness*), ta thường kết hợp chứng minh tính đúng từng phần với chứng minh tính dừng. Tính đúng từng phần cho biết nếu chương trình kết thúc thì kết quả thỏa mãn đặc tả; tính dừng bảo đảm chương trình thực sự kết thúc với mọi đầu vào thỏa tiền điều kiện.

## 2. Nguyên lý của hàm biến thiên

Gọi \(s\) là trạng thái của chương trình tại một lần kiểm tra điều kiện lặp, và \(V(s)\) là hàm biến thiên. Với vòng lặp **while B**, một lập luận dừng điển hình cần các điều kiện sau:

1. **Miền giá trị có thứ tự tốt:** \(V(s)\) thuộc một tập không có chuỗi giảm nghiêm ngặt vô hạn. Tập số nguyên không âm \(\mathbb{N}_0 = \{0,1,2,\ldots\}\) là lựa chọn phổ biến.
2. **Giá trị hợp lệ khi vòng lặp tiếp tục:** tại mọi trạng thái có thể đi đến đầu vòng lặp và thỏa điều kiện \(B\), giá trị \(V(s)\) nằm trong miền đã chọn.
3. **Có tiến triển:** nếu thân vòng lặp được thực hiện và chương trình quay lại kiểm tra điều kiện, giá trị mới nhỏ hơn giá trị trước đó:
   \[
   V(s_{\text{mới}}) < V(s_{\text{cũ}})
   \]
4. **Mỗi lần thực hiện thân vòng lặp tự kết thúc:** nếu thân vòng lặp hoặc một hàm được gọi bên trong nó có thể chạy vô hạn, chỉ chứng minh giá trị biến thiên giảm ở các điểm đầu vòng lặp là chưa đủ.

Với \(V\) thuộc \(\mathbb{N}_0\), mỗi lần giảm nghiêm ngặt phải giảm ít nhất một đơn vị. Không thể có chuỗi vô hạn:

\[
V_0 > V_1 > V_2 > \cdots \geq 0
\]

Do đó, không thể có vô hạn lần quay lại đầu vòng lặp. Vòng lặp phải kết thúc.

Điều quan trọng là **giảm nghiêm ngặt**. Nếu giá trị chỉ không tăng, chẳng hạn \(V_{\text{mới}} \leq V_{\text{cũ}}\), nó có thể giữ nguyên mãi. Nếu giá trị giảm nhưng miền không có thứ tự tốt, ta cũng chưa thể kết luận vòng lặp dừng.

Trong một chứng minh thực tế, ta thường nêu rõ bất biến \(I\), điều kiện lặp \(B\), hàm \(V\) và miền giá trị của nó. Sau đó chứng minh \(I\) được bảo toàn, \(I \land B\) bảo đảm \(V\) hợp lệ, và mỗi lần lặp tiếp diễn làm \(V\) giảm.

## 3. Ví dụ cơ bản: đếm ngược về không

Xét chương trình:

~~~python
def count_down(n):
    while n > 0:
        print(n)
        n -= 1
~~~

Giả sử tiền điều kiện là \(n \geq 0\). Chọn hàm biến thiên:

\[
V(n) = n
\]

Ta kiểm tra các điều kiện:

- Khi vòng lặp bắt đầu, \(n \geq 0\), nên \(V(n)\) là số nguyên không âm.
- Điều kiện lặp là \(n > 0\).
- Mỗi lần thân vòng lặp chạy, giá trị mới là \(n' = n - 1\).
- Vì \(n > 0\), ta có \(n' < n\), đồng thời \(n' \geq 0\).

Vậy \(V\) giảm ít nhất một đơn vị sau mỗi lần lặp và không thể giảm vô hạn trong \(\mathbb{N}_0\). Vòng lặp dừng khi \(n=0\).

| Thời điểm | Giá trị \(n\) | Hàm biến thiên \(V(n)\) |
|---|---:|---:|
| Ban đầu | 4 | 4 |
| Sau lần lặp 1 | 3 | 3 |
| Sau lần lặp 2 | 2 | 2 |
| Sau lần lặp 3 | 1 | 1 |
| Sau lần lặp 4 | 0 | 0 |

Trong ví dụ này, hàm biến thiên cũng cho một cận trên đơn giản: nếu giá trị ban đầu là \(n_0\), vòng lặp thực hiện đúng \(n_0\) lần. Nhưng không phải mọi hàm biến thiên đều trực tiếp cho cận thời gian chặt nhất; vai trò đầu tiên của nó là chứng minh tính dừng.

## 4. Chọn hàm biến thiên từ cấu trúc vòng lặp

Ta thường tìm hàm biến thiên bằng cách nhìn vào điều kiện lặp và biến được cập nhật trong thân vòng lặp.

**Đếm phần việc còn lại.** Nếu vòng lặp xử lý lần lượt \(n\) phần tử, có thể chọn số phần tử chưa xử lý. Ví dụ, với **i** bắt đầu từ 0 và tăng một đơn vị khi **i < n**, ta chọn \(V=n-i\). Khi điều kiện còn đúng, \(V>0\); sau mỗi lần lặp, \(V\) giảm một đơn vị.

**Đo khoảng cách đến biên.** Nếu vòng lặp di chuyển một chỉ số đến một giới hạn, khoảng cách giữa chỉ số và giới hạn thường là ứng viên tốt. Cần chứng minh khoảng cách không âm khi vòng lặp tiếp tục và giảm sau cập nhật.

**Đo kích thước miền tìm kiếm.** Trong tìm kiếm nhị phân, số vị trí còn có thể chứa đáp án giảm sau mỗi lần loại bỏ một nửa miền. Ta có thể dùng độ dài đoạn tìm kiếm làm hàm biến thiên.

**Đếm số phần tử hoặc trạng thái chưa xử lý.** Trong thuật toán duyệt hoặc loại bỏ phần tử, số phần tử còn lại có thể giảm sau mỗi bước. Nếu mỗi bước thật sự loại bỏ ít nhất một phần tử và không thêm lại phần tử vào tập đang đếm, đây là một thước đo tự nhiên.

**Kết hợp nhiều đại lượng.** Nếu một biến có thể tăng trở lại khi một biến khác giảm, một số đơn lẻ có thể không giảm ở mọi lần lặp. Khi đó có thể dùng bộ giá trị theo thứ tự từ điển, hoặc xây dựng một hàm số nguyên kết hợp các thành phần.

Không nên chọn một biến chỉ vì tên của nó gợi ý rằng nó đang tiến về đích. Hãy kiểm tra mọi nhánh của thân vòng lặp, các lệnh gán lại, điều kiện biên và miền đầu vào. Hàm biến thiên phải phản ánh toàn bộ hành vi có thể xảy ra.

## 5. Ví dụ: chứng minh tìm kiếm nhị phân dừng

Giả sử mảng **values** đã được sắp xếp tăng dần. Tìm kiếm nhị phân duy trì đoạn còn có thể chứa phần tử cần tìm:

~~~python
def binary_search(values, target):
    lo = 0
    hi = len(values) - 1

    while lo <= hi:
        mid = lo + (hi - lo) // 2

        if values[mid] == target:
            return mid
        elif values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1

    return -1
~~~

Ta chọn độ dài đoạn tìm kiếm làm hàm biến thiên:

\[
V(lo,hi) = \max(0, hi-lo+1)
\]

Khi điều kiện **lo <= hi** đúng, đoạn tìm kiếm có ít nhất một phần tử, nên:

\[
V = hi-lo+1 \geq 1
\]

Nếu phần tử giữa nhỏ hơn mục tiêu, ta đặt **lo = mid + 1**, loại bỏ nửa trái kể cả vị trí **mid**. Vì **mid >= lo** cũ, đoạn mới ngắn hơn đoạn cũ. Nếu phần tử giữa lớn hơn mục tiêu, ta đặt **hi = mid - 1**, loại bỏ nửa phải kể cả vị trí **mid**; đoạn mới cũng ngắn hơn. Nếu tìm thấy mục tiêu, hàm trả về ngay và vòng lặp kết thúc.

Sau mỗi cập nhật, nếu đoạn mới còn không rỗng thì độ dài của nó là số nguyên dương nhỏ hơn độ dài cũ. Nếu đoạn rỗng, **lo > hi** và điều kiện lặp sai. Vì độ dài đoạn không thể giảm mãi qua các số nguyên không âm, vòng lặp phải dừng.

Trong chứng minh tính đúng, ta còn cần bất biến: nếu mục tiêu có trong mảng thì nó vẫn nằm trong đoạn từ **lo** đến **hi** ở đầu mỗi lần lặp. Hàm biến thiên chứng minh đoạn tìm kiếm không thể bị thu nhỏ vô hạn; bất biến giải thích vì sao việc loại bỏ một nửa đoạn không làm mất đáp án. Hai lập luận đảm nhiệm hai vai trò khác nhau.

## 6. Ví dụ: thuật toán Euclid tìm ước chung lớn nhất

Thuật toán Euclid lặp phép chia có dư:

~~~python
def gcd(a, b):
    while b != 0:
        a, b = b, a % b
    return a
~~~

Giả sử \(a \geq 0\) và \(b \geq 0\). Chọn:

\[
V(a,b) = b
\]

Khi điều kiện lặp đúng, \(b>0\), do đó \(V\) là số nguyên dương. Theo phép chia có dư, tồn tại \(q,r\) sao cho:

\[
a = qb + r,\qquad 0 \leq r < b
\]

Sau cập nhật, giá trị mới của biến **b** là \(r=a\bmod b\). Vì \(0\leq r<b\), hàm biến thiên giảm nghiêm ngặt. Nếu \(r=0\), điều kiện lặp sai và thuật toán kết thúc; nếu \(r>0\), vòng lặp tiếp tục với một giá trị nhỏ hơn.

Vì \(b\) là số nguyên không âm và giảm qua mỗi lần lặp tiếp diễn, thuật toán dừng.

Để chứng minh kết quả trả về là ước chung lớn nhất, ta dùng một bất biến khác:

\[
\gcd(a,b) = \gcd(a_{\text{ban đầu}},b_{\text{ban đầu}})
\]

Phép biến đổi \((a,b)\mapsto(b,a\bmod b)\) bảo toàn ước chung lớn nhất. Khi vòng lặp dừng, \(b=0\), và \(\gcd(a,0)=a\) với \(a\geq0\). Như vậy, hàm biến thiên chứng minh thuật toán kết thúc, còn bất biến chứng minh kết quả cuối cùng đúng.

## 7. Khi một biến có thể tăng: thứ tự từ điển

Một hàm biến thiên đơn giản có thể không phù hợp nếu một phần của trạng thái tăng lên trong một số nhánh. Ví dụ:

~~~python
def process(x, y, M):
    while x > 0:
        if y > 0:
            y -= 1
        else:
            x -= 1
            y = M
~~~

Giả sử ban đầu \(x\geq0\), \(0\leq y\leq M\), và \(M\) là số nguyên không âm cố định. Biến **y** giảm cho đến 0, sau đó được đặt lại thành **M**. Vì vậy, chỉ dùng **y** làm hàm biến thiên sẽ không đúng: nó tăng trở lại sau khi **x** giảm.

Ta dùng cặp:

\[
V(x,y) = (x,y)
\]

và so sánh theo **thứ tự từ điển**. Theo thứ tự này, cặp mới nhỏ hơn cặp cũ nếu:

- Thành phần thứ nhất giảm; hoặc
- Thành phần thứ nhất giữ nguyên và thành phần thứ hai giảm.

Khi **y > 0**, chương trình giữ nguyên **x** và giảm **y**, nên cặp giảm. Khi **y == 0**, chương trình giảm **x** một đơn vị rồi đặt **y = M**; dù thành phần thứ hai tăng, thành phần thứ nhất đã giảm nên cặp vẫn nhỏ hơn theo thứ tự từ điển.

Cả hai thành phần luôn là số nguyên không âm. Thứ tự từ điển trên các cặp số nguyên không âm không có chuỗi giảm nghiêm ngặt vô hạn: **x** chỉ có thể giảm hữu hạn lần, và trong mỗi giai đoạn **x** giữ nguyên, **y** cũng chỉ có thể giảm hữu hạn lần. Vì vậy vòng lặp dừng.

Cách lập luận này hữu ích cho vòng lặp lồng nhau, thuật toán xử lý nhiều giai đoạn hoặc chương trình có một biến được đặt lại sau khi hoàn thành một phần công việc. Với nhiều thành phần, ta có thể dùng bộ \(k\) giá trị và so sánh từ trái sang phải theo cùng nguyên tắc.

## 8. Vì sao miền giá trị phải có thứ tự tốt?

Điều kiện “giảm” tự nó chưa đủ. Ta cần một miền không cho phép giảm vô hạn.

Chẳng hạn, dãy số thực dương:

\[
1,\ \frac12,\ \frac14,\ \frac18,\ \ldots
\]

giảm nghiêm ngặt mãi mà vẫn luôn lớn hơn 0. Vì vậy, nếu một vòng lặp chỉ làm giảm một biến thực dương bằng cách chia đôi, lập luận “biến luôn dương và luôn giảm” chưa chứng minh được vòng lặp dừng.

Ngược lại, không tồn tại dãy số nguyên không âm giảm nghiêm ngặt vô hạn. Nếu bắt đầu từ \(k\), sau nhiều nhất \(k\) lần giảm ít nhất một đơn vị, giá trị không thể tiếp tục giảm mà vẫn không âm.

Các miền thường dùng trong chứng minh dừng gồm:

- Số nguyên không âm \(\mathbb{N}_0\).
- Tập hữu hạn với một thứ tự phù hợp.
- Bộ hữu hạn các số nguyên không âm được so sánh theo thứ tự từ điển.
- Các cấu trúc toán học có thứ tự tốt khác, khi bài toán cần mô hình phức tạp hơn.

Trong các bài toán lập trình cơ bản, số nguyên không âm và cặp số nguyên không âm thường đã đủ.

## 9. Những lỗi thường gặp khi chứng minh tính dừng

**Chỉ chứng minh biến không tăng.** Nếu biến giữ nguyên ở một nhánh, vòng lặp vẫn có thể chạy mãi. Cần chứng minh giảm nghiêm ngặt ở mỗi lần lặp tiếp diễn.

**Không nêu miền giá trị.** Một đại lượng giảm trong số thực dương vẫn có thể tạo chuỗi vô hạn. Hãy nêu rõ hàm nhận giá trị trong \(\mathbb{N}_0\), tập hữu hạn hoặc một miền có thứ tự tốt khác.

**Không chứng minh giá trị bị chặn dưới.** Nếu biến có thể trở thành số âm mà vòng lặp vẫn tiếp tục, việc giảm không đảm bảo dừng. Cần dùng tiền điều kiện và bất biến để chứng minh miền giá trị hợp lệ.

**Bỏ sót một nhánh cập nhật.** Một nhánh có thể làm giảm biến, nhánh khác lại giữ nguyên hoặc tăng nó. Phải xét tất cả đường đi có thể xảy ra trong thân vòng lặp.

**Quên trường hợp biên.** Với **n = 0**, đoạn tìm kiếm rỗng hoặc biến đã ở giới hạn, điều kiện lặp có thể sai ngay từ đầu. Cần kiểm tra cả trường hợp vòng lặp không chạy lần nào.

**Nhầm hàm biến thiên với số lần lặp chính xác.** Hàm biến thiên thường chứng minh rằng số lần lặp hữu hạn. Muốn có cận thời gian chặt, ta còn phải phân tích mức giảm và quan hệ giữa giá trị ban đầu với số lần lặp.

**Không xét thân vòng lặp.** Nếu mỗi lần lặp gọi một hàm có thể không kết thúc, việc biến thiên giảm tại đầu vòng lặp không đủ chứng minh toàn bộ chương trình dừng. Cần chứng minh các thao tác trong thân vòng lặp cũng kết thúc.

## 10. Hàm biến thiên và phân tích độ phức tạp

Hàm biến thiên có thể cung cấp cận trên cho số lần lặp, nhưng mục tiêu chứng minh dừng và mục tiêu phân tích thời gian không hoàn toàn giống nhau.

Nếu \(V\) là số nguyên không âm và mỗi lần lặp làm nó giảm ít nhất một đơn vị, số lần lặp không vượt quá giá trị ban đầu \(V_0\). Đây là một cận trên hợp lệ. Tuy nhiên, cận này có thể chưa chặt.

Xét vòng lặp:

~~~python
while n > 0:
    n //= 2
~~~

Chọn \(V(n)=n\). Với \(n>0\), ta có:

\[
0 \leq \left\lfloor \frac n2 \right\rfloor < n
\]

Vì thế, hàm biến thiên giảm nghiêm ngặt và vòng lặp dừng. Cận đơn giản \(n_0\) lần lặp là đúng nhưng khá lỏng. Quan sát rằng mỗi lần chia đôi số nguyên dương làm giảm số bit biểu diễn đi khoảng một bit, ta suy ra số lần lặp là \(\Theta(\log n_0)\).

Điều này cho thấy cùng một vòng lặp có thể được phân tích theo hai mức:

- **Chứng minh dừng:** chỉ cần một hàm biến thiên phù hợp để loại trừ khả năng lặp vô hạn.
- **Phân tích thời gian:** cần định lượng số lần lặp và chi phí mỗi lần lặp để tìm cận như \(O(n)\), \(O(\log n)\) hoặc một dạng khác.

Khi viết lời giải, nên tách hai kết luận: vì sao vòng lặp chắc chắn dừng, và nó cần bao nhiêu công việc theo kích thước đầu vào.

## 11. Quy trình lập chứng minh dừng

Có thể dùng quy trình sau cho một vòng lặp mới:

1. Ghi rõ tiền điều kiện và miền đầu vào. Những giả định như \(n\geq0\), mảng hữu hạn hoặc mẫu số dương thường quyết định việc chọn hàm biến thiên.
2. Xác định trạng thái tại đầu mỗi lần lặp và điều kiện tiếp tục.
3. Tìm đại lượng phản ánh phần công việc còn lại, khoảng cách đến biên hoặc kích thước miền trạng thái.
4. Chọn miền có thứ tự tốt cho đại lượng đó, thường là số nguyên không âm.
5. Chứng minh giá trị hợp lệ ở mọi lần kiểm tra điều kiện mà vòng lặp còn tiếp tục.
6. Xét từng nhánh của thân vòng lặp và chứng minh giá trị giảm nghiêm ngặt nếu chương trình quay lại đầu vòng lặp.
7. Xác nhận thân vòng lặp và các lời gọi bên trong cũng kết thúc.
8. Kết luận không thể có vô hạn lần lặp vì điều đó đòi hỏi một chuỗi giảm nghiêm ngặt vô hạn trong miền có thứ tự tốt.

Một trình bày ngắn gọn nhưng đầy đủ thường có dạng: “Chọn \(V(s)=\ldots\). Theo bất biến \(I\) và điều kiện lặp \(B\), \(V(s)\) là số nguyên không âm. Với mỗi nhánh của thân vòng lặp, nếu vòng lặp tiếp tục thì \(V\) giảm nghiêm ngặt. Do \(\mathbb{N}_0\) không có chuỗi giảm nghiêm ngặt vô hạn và thân vòng lặp kết thúc, vòng lặp dừng.”

## 12. Tự kiểm tra

**Câu 1.** Với vòng lặp **while i < n: i += 1**, giả sử ban đầu \(0\leq i\leq n\). Hãy chọn một hàm biến thiên và chứng minh nó giảm.

**Gợi ý:** Chọn \(V=n-i\). Khi điều kiện đúng, \(V>0\); sau mỗi lần lặp, \(V'=n-(i+1)=V-1\geq0\).

**Câu 2.** Vì sao câu “biến **x** luôn dương và giảm sau mỗi lần lặp” chưa đủ để chứng minh vòng lặp dừng?

**Gợi ý:** Nếu **x** là số thực, nó có thể nhận dãy giá trị \(1, 1/2, 1/4,\ldots\) mà vẫn dương. Cần một miền có thứ tự tốt, chẳng hạn số nguyên không âm.

**Câu 3.** Trong thuật toán Euclid, vì sao có thể chọn **b** làm hàm biến thiên?

**Gợi ý:** Khi vòng lặp tiếp tục thì \(b>0\). Sau phép cập nhật, **b** mới là \(a\bmod b\), thỏa \(0\leq a\bmod b<b\).

**Câu 4.** Một vòng lặp có hai nhánh: nhánh thứ nhất giảm **y**, nhánh thứ hai giảm **x** rồi đặt lại **y** về một hằng số. Vì sao cặp \((x,y)\) theo thứ tự từ điển có thể là hàm biến thiên phù hợp?

**Gợi ý:** Ở nhánh thứ nhất, **x** giữ nguyên và **y** giảm. Ở nhánh thứ hai, **x** giảm nên cặp giảm theo thứ tự từ điển dù **y** tăng trở lại.

**Câu 5.** Hàm biến thiên \(V(n)=n\) chứng minh vòng lặp chia đôi **n** dừng. Vì sao nó chưa cho ngay cận thời gian chặt?

**Gợi ý:** Mỗi lần chia đôi giảm **n** theo tỷ lệ, nên số lần lặp tăng theo \(\log n\), không phải theo \(n\). Hàm biến thiên chứng minh dừng; cần phân tích mức giảm để suy ra cận chặt.

