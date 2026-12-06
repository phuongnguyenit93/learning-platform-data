# Ngưỡng tăng–giảm dung lượng và tránh dao động cấp phát

Mảng động (dynamic array) giữ các phần tử trong một vùng nhớ liên tục có dung lượng \(C\), trong khi số phần tử đang sử dụng là \(n\). Khi \(n=C\), thao tác thêm phần tử mới cần cấp phát vùng lớn hơn và sao chép các phần tử cũ. Khi số phần tử giảm, chương trình có thể muốn thu nhỏ vùng nhớ để tránh giữ quá nhiều chỗ trống. Nếu tăng và giảm dung lượng tại cùng một ngưỡng, một chuỗi thêm–xóa ngắn có thể làm mảng liên tục cấp phát và sao chép lại dữ liệu.

Một chính sách phổ biến là tăng gấp đôi dung lượng khi mảng đầy, nhưng chỉ giảm một nửa dung lượng khi số phần tử giảm xuống còn một phần tư dung lượng hiện tại. Khoảng cách giữa hai ngưỡng tạo ra vùng đệm (hysteresis): sau khi đổi dung lượng, cần nhiều thao tác thêm hoặc xóa mới có thể kích hoạt lần đổi tiếp theo. Phân tích khấu hao cho thấy dù một lần đổi dung lượng tốn thời gian tuyến tính, chuỗi \(m\) thao tác thêm và xóa vẫn có tổng chi phí \(O(m)\), với giả định chi phí sao chép mỗi phần tử là hằng số.

Bài học thuộc chương **Phân tích khấu hao** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô hình hóa kích thước logic \(n\) và dung lượng cấp phát \(C\) của mảng động.
- Giải thích vì sao tăng và giảm ở cùng một ngưỡng gây dao động cấp phát.
- Thiết kế ngưỡng giảm thấp hơn ngưỡng tăng để tạo khoảng cách an toàn.
- Phân tích chính sách tăng gấp đôi, giảm một nửa khi số phần tử không quá một phần tư dung lượng.
- Chứng minh chi phí khấu hao \(O(1)\) cho thao tác thêm và xóa bằng hàm thế năng.
- Phân biệt chi phí của một lần tái cấp phát với tổng chi phí của cả chuỗi.
- Đánh giá ảnh hưởng của kích thước phần tử, sao chép dữ liệu, bộ nhớ đỉnh và độ trễ.

## 1. Hai đại lượng của mảng động

Mảng động có hai đại lượng cần phân biệt:

- \(n\): số phần tử hiện đang lưu.
- \(C\): số ô có thể lưu mà không cần cấp phát lại.

Luôn có:

\[
0\leq n\leq C
\]

Hệ số sử dụng dung lượng (load factor) có thể viết:

\[
\lambda=\frac{n}{C}
\]

Khi \(\lambda\) gần 1, mảng gần đầy. Khi \(\lambda\) rất nhỏ, phần lớn vùng cấp phát chưa được sử dụng.

Hai thao tác cơ bản:

- **append(x):** thêm phần tử vào cuối mảng.
- **removeLast():** xóa phần tử cuối mảng.

Nếu còn chỗ, append chỉ ghi một phần tử và có chi phí \(O(1)\). Nếu mảng đầy, append cần cấp phát vùng mới, sao chép \(C\) phần tử cũ rồi ghi phần tử mới; chi phí lần đó là \(\Theta(C)\).

Tương tự, removeLast thông thường chỉ giảm kích thước logic \(n\), có chi phí \(O(1)\). Nếu chính sách thu nhỏ được kích hoạt, chương trình cấp phát vùng nhỏ hơn và sao chép các phần tử còn lại; lần xóa đó có thể tốn \(\Theta(n)\).

## 2. Vì sao cần hai ngưỡng khác nhau?

Giả sử mảng có dung lượng \(C\). Nếu chính sách vừa tăng dung lượng khi đầy, vừa giảm dung lượng ngay khi số phần tử còn không quá một nửa, có thể xảy ra chuỗi:

1. Mảng có dung lượng \(C\) và \(C/2\) phần tử.
2. Một lần xóa làm số phần tử còn \(C/2-1\), chính sách giảm dung lượng xuống \(C/2\).
3. Mảng mới gần hoặc đã đầy tùy quy ước ngưỡng.
4. Một lần thêm tiếp theo kích hoạt tăng dung lượng.
5. Một lần xóa nữa lại kích hoạt giảm dung lượng.

Nếu hai ngưỡng đặt quá gần nhau, các thao tác thêm và xóa xen kẽ có thể liên tục gây tái cấp phát. Mỗi lần tái cấp phát phải sao chép một số lượng phần tử tỷ lệ với dung lượng, nên một chuỗi chỉ gồm \(m\) thao tác có thể tốn \(\Theta(mC)\) trong trường hợp dao động này.

### 2.1. Ví dụ dao động với ngưỡng một nửa

Giả sử dung lượng hiện tại là 16 và chính sách giảm một nửa khi số phần tử sau xóa còn 8:

- Xóa một phần tử để còn 8, mảng giảm dung lượng từ 16 xuống 8.
- Mảng mới đầy. Thêm một phần tử buộc mảng tăng từ 8 lên 16.
- Xóa một phần tử để còn 8, mảng lại giảm từ 16 xuống 8.

Nếu tiếp tục xen kẽ thêm và xóa, gần như mỗi thao tác đều kích hoạt sao chép một mảng có kích thước tỷ lệ với 8 hoặc 16. Chi phí mỗi thao tác không còn hằng số.

### 2.2. Tạo vùng đệm giữa hai ngưỡng

Thay vì giảm ngay khi mảng còn một nửa dung lượng, ta chỉ giảm khi số phần tử còn không quá một phần tư dung lượng. Khi giảm một nửa dung lượng, mảng mới có mức sử dụng xấp xỉ một nửa:

\[
\frac{C/4}{C/2}=\frac12
\]

Sau khi giảm, mảng còn chỗ cho nhiều lần thêm trước khi đầy. Ngược lại, sau khi tăng gấp đôi, mảng cũng có khoảng trống đáng kể trước khi cần tăng tiếp.

Khoảng cách này được gọi là hysteresis, có thể hiểu là vùng trễ giữa ngưỡng kích hoạt tăng và ngưỡng kích hoạt giảm.

## 3. Chính sách tăng gấp đôi và giảm một nửa

Xét một mảng động có dung lượng là lũy thừa của 2, tối thiểu bằng 4. Dùng chính sách:

- **Tăng:** nếu append được gọi khi \(n=C\), cấp phát dung lượng mới \(C'=2C\), sao chép \(C\) phần tử cũ rồi thêm phần tử mới.
- **Giảm:** sau removeLast, nếu số phần tử mới \(n'\leq C/4\) và \(C\) lớn hơn dung lượng tối thiểu, cấp phát \(C'=C/2\) rồi sao chép \(n'\) phần tử còn lại.
- **Không đổi:** nếu không chạm ngưỡng, chỉ cập nhật phần tử hoặc kích thước logic.

Mã giả:

~~~text
APPEND(A, x):
    if A.size == A.capacity:
        newCapacity = 2 * A.capacity
        B = allocate(newCapacity)
        copy A[0 .. A.size) into B
        A.buffer = B
        A.capacity = newCapacity

    A.buffer[A.size] = x
    A.size = A.size + 1

REMOVE_LAST(A):
    if A.size == 0:
        report empty
        return

    A.size = A.size - 1

    if A.capacity > MIN_CAPACITY
       and A.size <= A.capacity / 4:
        newCapacity = A.capacity / 2
        B = allocate(newCapacity)
        copy A.buffer[0 .. A.size) into B
        A.buffer = B
        A.capacity = newCapacity
~~~

Trong chính sách này, dung lượng tối thiểu bằng 4 giúp các ngưỡng một phần tư là số nguyên ở các lần thu nhỏ. Trong cài đặt tổng quát, có thể dùng phép làm tròn và chặn dung lượng mới bởi dung lượng tối thiểu.

### 3.1. Trạng thái ngay sau khi tăng

Trước append, mảng đầy:

\[
n=C
\]

Sau khi cấp phát gấp đôi và thêm phần tử:

\[
C'=2C,\qquad n'=C+1
\]

Với \(C\) đủ lớn, hệ số sử dụng mới xấp xỉ:

\[
\lambda'=\frac{C+1}{2C}\approx\frac12
\]

Do đó, cần khoảng \(C-1\) lần thêm nữa mới đầy lại.

### 3.2. Trạng thái ngay sau khi giảm

Giả sử sau một lần xóa:

\[
n'=\frac C4
\]

Chính sách giảm dung lượng còn:

\[
C'=\frac C2
\]

Hệ số sử dụng mới là:

\[
\lambda'=\frac{C/4}{C/2}=\frac12
\]

Mảng có khoảng trống để nhận thêm \(C/4\) phần tử trước khi đầy. Muốn giảm tiếp, số phần tử phải giảm từ \(C/4\) xuống khoảng \(C/8\), tức cũng cần một số thao tác xóa tỷ lệ với \(C\).

## 4. Hysteresis ngăn tái cấp phát liên tiếp

Sau khi giảm dung lượng từ \(C\) xuống \(C/2\), kích thước logic còn \(C/4\):

- Để tăng trở lại, cần thêm khoảng \(C/4\) phần tử.
- Để giảm lần nữa, cần xóa thêm khoảng \(C/8\) phần tử.

Cả hai khoảng đều là \(\Omega(C)\) thao tác đối với các ngưỡng cố định.

Sau khi tăng dung lượng từ \(C\) lên \(2C\), kích thước logic xấp xỉ \(C\):

- Để mảng đầy lại, cần thêm khoảng \(C\) phần tử.
- Để giảm xuống ngưỡng \(2C/4=C/2\), cần xóa khoảng \(C/2\) phần tử.

Như vậy, giữa hai lần tái cấp phát liên tiếp có một số lượng thao tác thông thường tỷ lệ với dung lượng. Chi phí sao chép \(\Theta(C)\) được phân bổ trên \(\Omega(C)\) thao tác, tạo ra chi phí trung bình khấu hao hằng số.

### 4.1. Điều kiện tổng quát cho hai ngưỡng

Có thể mô tả một chính sách tổng quát bằng các hằng số:

- Tăng dung lượng từ \(C\) lên \(\gamma C\), với \(\gamma>1\).
- Giảm dung lượng từ \(C\) xuống \(\beta C\), với \(0<\beta<1\).
- Kích hoạt giảm khi \(n\leq\alpha C\).

Để sau khi giảm không rơi ngay vào trạng thái đầy, cần:

\[
\alpha<\beta
\]

Để sau khi tăng không lập tức chạm ngưỡng giảm mới, một điều kiện đủ là:

\[
\alpha\gamma<1
\]

Với các hằng số cố định thỏa điều kiện, khoảng cách đến lần tăng hoặc giảm tiếp theo vẫn tỷ lệ với \(C\). Một lựa chọn quen thuộc là:

\[
\gamma=2,\qquad\beta=\frac12,\qquad\alpha=\frac14
\]

Điều quan trọng không phải chính xác các phân số này, mà là phải có khoảng cách đủ lớn giữa ngưỡng tăng và ngưỡng giảm.

## 5. Chi phí thực tế của các thao tác

Ta dùng mô hình đơn giản:

- Append không đổi dung lượng: ghi một phần tử, chi phí 1.
- Append gây tăng: sao chép \(C\) phần tử và ghi phần tử mới, chi phí \(C+1\).
- RemoveLast không đổi dung lượng: giảm kích thước logic, chi phí 1.
- RemoveLast gây giảm: xóa phần tử logic và sao chép các phần tử còn lại, chi phí \(1+n'\), với \(n'\) là kích thước sau khi xóa.

Chi phí cấp phát vùng nhớ được xem là hằng số ngoài chi phí sao chép. Nếu môi trường phải khởi tạo toàn bộ vùng nhớ mới, chi phí đó tỷ lệ với dung lượng mới; phần chứng minh khấu hao vẫn giữ được bằng cách nhân hàm thế năng với một hằng số đủ lớn.

Một lần append hoặc removeLast riêng lẻ có thể có cận xấu nhất:

\[
T_{\text{single}}(n)=\Theta(n)
\]

vì phải sao chép nhiều phần tử. Mục tiêu của phân tích khấu hao là chứng minh tổng chi phí của chuỗi thao tác, không xóa bỏ chi phí lớn của lần tái cấp phát cụ thể.

## 6. Hàm thế năng cho chính sách tăng và giảm

Gọi trạng thái mảng là \((n,C)\), với \(0\leq n\leq C\). Chọn hàm thế năng:

\[
\Phi(n,C)=
\begin{cases}
2n-C,&n\geq C/2\\
C/2-n,&n<C/2
\end{cases}
\]

Hàm này có hai nhánh:

- Khi mảng sử dụng ít nhất một nửa dung lượng, thế năng tăng theo số phần tử. Các thao tác thêm tích lũy tín dụng cho lần tăng dung lượng.
- Khi mảng sử dụng dưới một nửa dung lượng, thế năng tăng khi số phần tử giảm. Các thao tác xóa tích lũy tín dụng cho lần giảm dung lượng.

Tại \(n=C/2\), cả hai biểu thức đều bằng 0. Vì vậy, hàm liên tục tại điểm chuyển nhánh. Với mọi trạng thái hợp lệ:

\[
\Phi(n,C)\geq0
\]

Ta dùng chi phí khấu hao:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

trong đó \(c_i\) là chi phí thực tế, \(\Phi_{i-1}\) là thế năng trước thao tác và \(\Phi_i\) là thế năng sau thao tác.

## 7. Phân tích append không làm tăng dung lượng

Chi phí thực tế của append thông thường là:

\[
c_i=1
\]

Nếu cả trạng thái trước và sau đều ở nhánh \(n<C/2\), append làm \(n\) tăng một, nên:

\[
\Delta\Phi=-1
\]

Do đó:

\[
\hat c_i=1-1=0
\]

Nếu trạng thái nằm ở nhánh \(n\geq C/2\), append làm thế năng tăng 2:

\[
\Delta\Phi=2
\]

và:

\[
\hat c_i=1+2=3
\]

Khi append đi qua ranh giới \(C/2\), độ thay đổi thế năng vẫn bị chặn bởi một hằng số. Vì vậy, mọi append không tái cấp phát có chi phí khấu hao \(O(1)\).

## 8. Phân tích append gây tăng dung lượng

Trước thao tác, mảng đầy:

\[
n=C
\]

Thế năng trước thao tác:

\[
\Phi_{\text{before}}=2C-C=C
\]

Thuật toán cấp phát dung lượng \(2C\), sao chép \(C\) phần tử và thêm phần tử mới. Trạng thái sau:

\[
n'=C+1,\qquad C'=2C
\]

Vì \(n'\geq C'/2=C\), thế năng sau:

\[
\Phi_{\text{after}}=2(C+1)-2C=2
\]

Do đó:

\[
\Delta\Phi=2-C
\]

Chi phí thực tế là:

\[
c_i=C+1
\]

Chi phí khấu hao:

\[
\hat c_i=(C+1)+(2-C)=3
\]

Mặc dù lần append này sao chép \(C\) phần tử, chi phí khấu hao chỉ là hằng số. Phần thế năng đã tích lũy từ các lần append trước được giải phóng để trả cho việc sao chép.

## 9. Phân tích removeLast không làm giảm dung lượng

Chi phí thực tế là 1. Nếu thao tác nằm hoàn toàn trong nhánh \(n\geq C/2\), số phần tử giảm một làm thế năng giảm 2:

\[
\Delta\Phi=-2
\]

Chi phí khấu hao:

\[
\hat c_i=1-2=-1
\]

Giá trị âm có nghĩa thao tác giải phóng nhiều thế năng hơn chi phí thực tế của nó.

Nếu trạng thái nằm ở nhánh \(n<C/2\), xóa một phần tử làm thế năng tăng 1:

\[
\Delta\Phi=1
\]

và:

\[
\hat c_i=1+1=2
\]

Khi đi qua ranh giới \(C/2\), độ tăng thế năng cũng không vượt một hằng số. Vì thế, mọi thao tác xóa không tái cấp phát có chi phí khấu hao \(O(1)\).

## 10. Phân tích removeLast gây giảm dung lượng

Giả sử trước thao tác, số phần tử là \(C/4+1\). Xóa một phần tử làm số phần tử còn:

\[
n'=\frac C4
\]

Chính sách giảm dung lượng từ \(C\) xuống \(C/2\). Trước khi xóa, thế năng là:

\[
\Phi_{\text{before}}=
\frac C2-\left(\frac C4+1\right)
=\frac C4-1
\]

Sau khi giảm, \(n'=C/4=C'/2\), nên:

\[
\Phi_{\text{after}}=0
\]

Độ thay đổi thế năng:

\[
\Delta\Phi=1-\frac C4
\]

Chi phí thực tế gồm xóa phần tử và sao chép \(C/4\) phần tử còn lại:

\[
c_i=1+\frac C4
\]

Do đó:

\[
\hat c_i=
\left(1+\frac C4\right)
+\left(1-\frac C4\right)
=2
\]

Một lần xóa gây sao chép tuyến tính vẫn có chi phí khấu hao hằng số. Các lần xóa trước đó đã làm thế năng tăng lên khi mảng trở nên thưa, và lần giảm dung lượng tiêu thụ phần thế năng này.

## 11. Tổng chi phí của chuỗi thao tác

Với \(m\) thao tác append và removeLast, mỗi thao tác có chi phí khấu hao bị chặn bởi một hằng số \(K\). Cộng các chi phí:

\[
\sum_{i=1}^{m}\hat c_i=O(m)
\]

Theo định nghĩa:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

Nên tổng chi phí thực tế:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Vì thế năng cuối không âm:

\[
\sum_{i=1}^{m}c_i
\leq O(m)+\Phi_0
\]

Nếu mảng bắt đầu với dung lượng tối thiểu cố định và kích thước ban đầu cố định, \(\Phi_0=O(1)\). Khi đó:

\[
\boxed{T(m)=O(m)}
\]

Chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\). Nếu mảng bắt đầu với trạng thái lớn hơn, cần cộng thế năng ban đầu; một cận đơn giản là \(O(m+C_0)\), với \(C_0\) là dung lượng ban đầu.

## 12. Bảng tổng hợp chi phí

| Thao tác | Điều kiện | Chi phí thực tế | Chi phí khấu hao |
|---|---|---:|---:|
| Append thường | \(n<C\), không đổi dung lượng | \(1\) | Không quá \(3\) |
| Append tăng dung lượng | \(n=C\), \(C'=2C\) | \(C+1\) | \(3\) |
| RemoveLast thường | Không chạm ngưỡng giảm | \(1\) | Không quá \(2\) |
| RemoveLast giảm dung lượng | \(n'=C/4\), \(C'=C/2\) | \(1+C/4\) | \(2\) |

Các con số trong bảng dùng mô hình chi phí sao chép mỗi phần tử bằng 1 và bỏ qua hằng số cấp phát. Nếu chi phí sao chép hoặc khởi tạo vùng nhớ là một hằng số khác, có thể nhân hàm thế năng với một hệ số cố định đủ lớn; các cận tiệm cận không thay đổi.

## 13. Dung lượng cấp phát và bộ nhớ phụ

Chính sách tăng gấp đôi, giảm một nửa tại ngưỡng một phần tư còn giúp giữ dung lượng cùng bậc với số phần tử.

Sau một lần giảm, dung lượng \(C\) mới bằng hai lần số phần tử:

\[
C=2n
\]

Trước lần giảm, nếu chưa chạm ngưỡng thì \(n>C/4\), do đó:

\[
C<4n
\]

Sau một lần tăng, dung lượng mới \(2C\), còn kích thước mới \(C+1\); vì vậy dung lượng vẫn nhỏ hơn một hằng số nhân với số phần tử. Ở dung lượng tối thiểu, bộ nhớ là hằng số ngay cả khi mảng rỗng.

Do đó:

\[
M_{\text{buffer}}=O(n+1)
\]

Đây là cận bộ nhớ vùng lưu trữ chính của mảng động. Nếu tính cả vùng cũ và vùng mới cùng tồn tại trong lúc tái cấp phát, đỉnh bộ nhớ tạm thời có thể gần \(C+2C=3C\), nhưng vẫn là \(O(n+1)\).

## 14. Chi phí sao chép phụ thuộc kích thước phần tử

Phân tích trên xem mỗi lần sao chép một phần tử có chi phí hằng số. Nếu mỗi phần tử có kích thước cố định \(s\) byte, sao chép \(C\) phần tử di chuyển khoảng \(Cs\) byte. Với \(s\) cố định, cận vẫn là \(\Theta(C)\).

Nếu phần tử là một đối tượng lớn:

- Mảng có thể chỉ sao chép tham chiếu, chi phí mỗi phần tử là hằng số.
- Nếu phải sao chép sâu toàn bộ đối tượng, chi phí phụ thuộc kích thước nội dung đối tượng.
- Nếu phần tử chứa tài nguyên ngoài bộ nhớ, việc di chuyển có thể cần thao tác bổ sung.

Khi đó, đơn vị phân tích nên là số byte hoặc tổng kích thước dữ liệu được sao chép, không chỉ số lượng phần tử. Chính sách ngưỡng vẫn giới hạn số lần tái cấp phát, nhưng cận thời gian cần nhân với chi phí di chuyển dữ liệu tương ứng.

## 15. So sánh một số chính sách

| Chính sách | Hành vi | Rủi ro hoặc lợi ích |
|---|---|---|
| Chỉ tăng, không giảm | Dung lượng không thu hồi sau khi xóa | Append đơn giản, nhưng có thể giữ nhiều bộ nhớ không dùng |
| Tăng gấp đôi, giảm ở một nửa | Hai ngưỡng quá gần | Có thể dao động cấp phát khi thêm–xóa xen kẽ |
| Tăng gấp đôi, giảm ở một phần tư | Có vùng trễ rõ ràng | Chi phí khấu hao \(O(1)\), dung lượng \(O(n+1)\) |
| Tăng theo hệ số cố định khác, giảm theo ngưỡng thấp hơn | Có thể điều chỉnh theo workload | Cần chứng minh khoảng cách giữa các lần resize |
| Thu nhỏ đúng bằng kích thước logic mỗi lần xóa | Cấp phát vừa khít liên tục | Có thể sao chép tuyến tính gần như mỗi lần xóa |

Không có một hệ số tăng hoặc ngưỡng giảm tối ưu cho mọi ứng dụng. Hệ số lớn giảm tần suất tăng nhưng để lại nhiều bộ nhớ trống; hệ số nhỏ tiết kiệm bộ nhớ hơn nhưng có thể tăng số lần cấp phát và sao chép.

## 16. Độ trễ từng thao tác và khấu hao

Phân tích khấu hao bảo đảm tổng chi phí của chuỗi, không bảo đảm mọi thao tác đều nhanh. Một append gây tăng dung lượng vẫn có thể sao chép hàng triệu phần tử và tạo độ trễ lớn.

Điều này quan trọng trong:

- Hệ thống thời gian thực cần giới hạn độ trễ tối đa.
- Ứng dụng tương tác cần phản hồi đều đặn.
- Dịch vụ có yêu cầu tail latency nghiêm ngặt.
- Luồng xử lý dữ liệu lớn cần tránh các đợt dừng dài.

Một kỹ thuật giảm độ trễ là di chuyển dữ liệu tăng dần (incremental migration): sau khi cấp phát vùng mới, mỗi thao tác tiếp theo chỉ chuyển một số phần tử cố định từ vùng cũ sang vùng mới. Trong thời gian chuyển, cấu trúc phải theo dõi phần tử nằm ở vùng nào và bảo đảm đọc/ghi nhất quán.

Kỹ thuật này có thể phân bổ công việc sao chép qua nhiều thao tác để giảm đỉnh thời gian mỗi lần gọi, nhưng làm phức tạp cấu trúc và cần một chứng minh riêng cho tính đúng đắn, thời gian và bộ nhớ.

## 17. Cài đặt và đo thực nghiệm

Khi đo một mảng động, nên ghi lại:

- Số lần append và removeLast.
- Dung lượng \(C\) trước và sau mỗi lần thay đổi.
- Số phần tử được sao chép trong mỗi lần tăng hoặc giảm.
- Tổng số byte đã di chuyển.
- Số lần cấp phát và giải phóng vùng nhớ.
- Thời gian của từng thao tác và phân vị độ trễ.
- Dung lượng đỉnh khi vùng cũ và vùng mới cùng tồn tại.

Nên thử các chuỗi thao tác khác nhau:

1. Chỉ append để quan sát các lần tăng gấp đôi.
2. Append đến kích thước lớn rồi xóa dần để quan sát các lần thu nhỏ.
3. Xen kẽ append và removeLast quanh ngưỡng một nửa.
4. Xen kẽ thao tác quanh ngưỡng một phần tư và ngưỡng đầy.
5. Lặp nhiều chu kỳ tăng và giảm để so sánh chính sách có hysteresis với chính sách không có vùng trễ.

Khi so sánh, cần tách thời gian cấp phát, thời gian sao chép và thời gian cập nhật kích thước logic. Một lần đo append thông thường không đại diện cho lần append gây resize; ngược lại, chỉ đo các lần resize sẽ phóng đại chi phí trung bình của cả chuỗi.

## 18. Quy trình thiết kế ngưỡng

Khi xây dựng cấu trúc có thể tăng và giảm dung lượng, hãy trả lời:

1. Điều kiện nào kích hoạt tăng dung lượng?
2. Dung lượng mới là bội số nào của dung lượng cũ?
3. Điều kiện nào kích hoạt giảm dung lượng?
4. Dung lượng mới sau khi giảm là bao nhiêu?
5. Sau resize, hệ số sử dụng mới có nằm đủ xa ngưỡng resize kế tiếp không?
6. Cần bao nhiêu thao tác thêm hoặc xóa để đạt lại ngưỡng?
7. Mỗi lần resize phải sao chép bao nhiêu phần tử hoặc byte?
8. Có thể chọn hàm thế năng phản ánh phần công việc tích lũy ở cả vùng đầy và vùng thưa không?
9. Thế năng có không âm trên mọi trạng thái hợp lệ không?
10. Bộ nhớ đỉnh và độ trễ một thao tác có đáp ứng yêu cầu ứng dụng không?

Với chính sách tăng gấp đôi và giảm một nửa khi số phần tử còn một phần tư, hàm:

\[
\Phi(n,C)=
\begin{cases}
2n-C,&n\geq C/2\\
C/2-n,&n<C/2
\end{cases}
\]

cho phép chứng minh chi phí khấu hao hằng số cho cả append và removeLast trong mô hình sao chép từng phần tử.

## 19. Những lỗi thường gặp

- **Tăng và giảm ở cùng ngưỡng.** Thao tác thêm–xóa xen kẽ có thể kích hoạt resize liên tục.
- **Chỉ nhìn chi phí append thông thường.** Một lần append khi đầy có thể sao chép toàn bộ mảng.
- **Cho rằng xóa phần tử luôn giải phóng bộ nhớ.** Giảm kích thước logic không đồng nghĩa dung lượng cấp phát đã giảm.
- **Thu nhỏ quá sớm.** Nếu mảng mới gần đầy, thao tác thêm tiếp theo có thể lập tức tăng dung lượng.
- **Bỏ qua trạng thái sau resize.** Phải tính hệ số sử dụng mới để xác định khoảng cách đến lần resize tiếp theo.
- **Nhầm cận khấu hao với cận xấu nhất.** Một thao tác resize vẫn có thể tốn \(\Theta(n)\).
- **Dùng hàm thế năng chỉ phù hợp cho tăng dung lượng.** Khi có cả shrink, cần tính thế năng ở vùng mảng thưa.
- **Không tính trạng thái ban đầu.** Nếu mảng bắt đầu với dung lượng lớn, cận tổng cần cộng thế năng ban đầu.
- **Bỏ qua chi phí khởi tạo vùng nhớ.** Một allocator có thể phải khởi tạo cả vùng mới, không chỉ sao chép phần tử đang dùng.
- **Chỉ đo thời gian trung bình.** Độ trễ của lần resize có thể quan trọng dù chi phí khấu hao là hằng số.

## 20. Bài tập tự luyện

**Bài 1.** Một mảng có dung lượng \(C=64\), số phần tử giảm xuống còn 16. Theo chính sách giảm một nửa khi \(n\leq C/4\), dung lượng mới là bao nhiêu và hệ số sử dụng sau khi giảm bằng bao nhiêu?

**Gợi ý đáp án:** Dung lượng mới là 32. Hệ số sử dụng là \(16/32=1/2\). Mảng có thể nhận thêm 16 phần tử trước khi đầy.

**Bài 2.** Vì sao chính sách giảm dung lượng ngay khi \(n=C/2\) và giảm dung lượng xuống \(C/2\) có thể gây dao động?

**Gợi ý đáp án:** Sau khi giảm, mảng mới đầy. Một append phải tăng dung lượng; một remove tiếp theo lại đưa kích thước về ngưỡng giảm. Chuỗi xen kẽ có thể gây resize và sao chép \(\Theta(C)\) phần tử gần như mỗi thao tác.

**Bài 3.** Với hàm thế năng đã cho, hãy tính chi phí khấu hao của một append làm mảng tăng từ dung lượng \(C\) lên \(2C\).

**Gợi ý đáp án:** Trước thao tác \(n=C\), nên \(\Phi_{\text{before}}=C\). Sau thao tác \(n'=C+1,C'=2C\), nên \(\Phi_{\text{after}}=2\). Chi phí thực tế \(C+1\), do đó chi phí khấu hao là \((C+1)+(2-C)=3\).

**Bài 4.** Nếu mỗi phần tử là một đối tượng có kích thước thay đổi, vì sao cận \(O(1)\) khấu hao theo số thao tác chưa chắc phản ánh đầy đủ thời gian di chuyển dữ liệu?

**Gợi ý đáp án:** Cận theo số phần tử giả định chi phí sao chép một phần tử là hằng số. Nếu phải sao chép sâu đối tượng có kích thước thay đổi, chi phí phụ thuộc tổng số byte hoặc kích thước nội dung được di chuyển. Cần phân tích theo byte hoặc dùng giả định kích thước phần tử cố định.

## Kết luận

Mảng động cần hai ngưỡng khác nhau để tránh việc thêm và xóa xen kẽ liên tục kích hoạt tái cấp phát. Chính sách tăng gấp đôi khi đầy và giảm một nửa khi số phần tử còn không quá một phần tư dung lượng tạo ra khoảng trễ đủ lớn giữa các lần resize. Hàm thế năng tăng khi mảng gần đầy hoặc trở nên thưa, nhờ đó các thao tác thông thường tích lũy tín dụng để thanh toán chi phí sao chép ở lần tăng hoặc giảm tiếp theo. Một thao tác resize vẫn có thể tốn thời gian tuyến tính, nhưng tổng chi phí của chuỗi \(m\) thao tác là \(O(m)\) với trạng thái ban đầu cố định và chi phí di chuyển mỗi phần tử bị chặn. Khi triển khai, cần xét thêm kích thước phần tử, chi phí allocator, bộ nhớ đỉnh và yêu cầu độ trễ của từng thao tác.
