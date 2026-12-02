# Bất biến vòng lặp và chứng minh tính đúng

Một vòng lặp có thể chạy qua hàng triệu trạng thái. Để chứng minh nó đúng, ta không cần kiểm tra từng trạng thái riêng lẻ. Thay vào đó, ta tìm một mệnh đề mô tả điều luôn được bảo đảm tại một vị trí cố định của vòng lặp. Mệnh đề đó được gọi là **bất biến vòng lặp**.

Bài học thuộc chương **Quy nạp và bất biến**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ dùng logic, lượng từ và quy nạp để chứng minh ba ví dụ: cộng các phần tử của mảng, tìm phần tử lớn nhất và tìm kiếm nhị phân. Đồng thời, ta phân biệt việc chứng minh kết quả đúng khi chương trình kết thúc với việc chứng minh chương trình thực sự kết thúc.

## 1. Bất biến là một khẳng định về trạng thái

Trạng thái chương trình gồm giá trị hiện tại của các biến và dữ liệu đang xét. Một bất biến vòng lặp là mệnh đề \(I\) đúng tại **điểm kiểm tra điều kiện lặp**, trước lần lặp đầu tiên và trước mỗi lần lặp tiếp theo nếu chương trình đi đến điểm đó.

Xét dạng chương trình:

```text
khởi tạo
while điều_kiện:
    thân_vòng_lặp
```

Một vị trí thường dùng để đặt bất biến là ngay trước khi đánh giá `điều_kiện`. Khi đó, ta phải chứng minh:

1. Sau khởi tạo, \(I\) đúng.
2. Nếu \(I\) và điều kiện lặp đúng, thực hiện thân vòng lặp sẽ đưa chương trình trở lại trạng thái thỏa \(I\).
3. Nếu \(I\) đúng và điều kiện lặp sai, kết quả cần chứng minh được suy ra.

Bất biến không nhất thiết đúng sau mọi câu lệnh riêng lẻ bên trong thân vòng lặp. Nó gắn với một vị trí chương trình đã chọn.

### 1.1. Giá trị biến có thể đổi nhưng quan hệ vẫn giữ

Nếu biến `i` tăng dần còn `sum` thay đổi theo dữ liệu, hai giá trị đó không bất biến. Nhưng quan hệ:

> `sum` bằng tổng của `i` phần tử đầu tiên

có thể đúng sau mỗi vòng. Chính quan hệ này là bất biến.

## 2. Tiền điều kiện, bất biến và hậu điều kiện

Ta dùng ký hiệu:

- \(P\): tiền điều kiện, phải đúng trước khi chương trình bắt đầu.
- \(I\): bất biến ở đầu vòng lặp.
- \(B\): điều kiện tiếp tục lặp.
- \(C\): thân vòng lặp.
- \(Q\): hậu điều kiện cần đúng khi chương trình kết thúc bình thường.

Ký hiệu Hoare:

\[
\{P\}\;S\;\{Q\}
\]

được đọc theo nghĩa tính đúng từng phần: nếu \(P\) đúng và đoạn chương trình \(S\) kết thúc bình thường, thì \(Q\) đúng sau đó.

Với chương trình gồm khởi tạo rồi lặp, các nghĩa vụ cơ bản là:

| Nghĩa vụ | Điều cần chứng minh |
|---|---|
| Khởi tạo | \(\{P\}\;Init\;\{I\}\) |
| Duy trì | \(\{I\land B\}\;C\;\{I\}\) |
| Suy ra hậu điều kiện | \(I\land\neg B\Rightarrow Q\) |

Nếu có lệnh `return` hoặc `break` bên trong thân, các nhánh thoát ấy phải được phân tích riêng. Không thể chỉ dùng \(I\land\neg B\) cho một đường đi không kết thúc bằng việc điều kiện `while` trở thành sai.

Trong các ví dụ, ta dùng mảng hữu hạn, chỉ số nguyên và số học chính xác theo mô hình toán học. Mảng đầu vào không bị thay đổi trong quá trình chứng minh.

## 3. Vì sao bất biến liên quan đến quy nạp?

Gọi \(S_k\) là trạng thái tại đầu vòng lặp sau \(k\) lần thực hiện thân, nếu trạng thái đó xuất hiện.

- Khởi tạo chứng minh \(I(S_0)\).
- Duy trì chứng minh rằng từ \(I(S_k)\), nếu còn lặp và thân kết thúc, ta có \(I(S_{k+1})\).

Đó là một lập luận quy nạp theo số lần lặp. Nó cho biết mọi trạng thái đạt được tại điểm đang xét đều thỏa \(I\).

Bước kết thúc dùng thêm điều kiện thoát để chuyển một tính chất về “phần đã xử lý” thành tính chất của toàn bộ bài toán.

Vì vậy, chỉ khẳng định “bất biến được duy trì” chưa hoàn thành chứng minh: còn phải kiểm tra nó được thiết lập lúc đầu và đủ mạnh để cho hậu điều kiện lúc cuối.

## 4. Ví dụ 1: tính tổng mảng

Cho mảng \(A\) có độ dài \(n\ge0\). Cần trả:

\[
\sum_{j=0}^{n-1}A[j].
\]

Quy ước tổng trên đoạn chỉ số rỗng bằng \(0\).

```text
function sum_array(A):
    n = length(A)
    i = 0
    s = 0

    while i < n:
        s = s + A[i]
        i = i + 1

    return s
```

### 4.1. Chọn bất biến

Ở đầu vòng lặp:

\[
I:\quad
0\le i\le n
\quad\land\quad
s=\sum_{j=0}^{i-1}A[j].
\]

Nội dung: `i` là số phần tử đã xử lý, còn `s` là tổng đúng của tiền tố đã xử lý.

Phần cận \(0\le i\le n\) không chỉ là trang trí. Nó giúp bảo đảm truy cập mảng hợp lệ và suy ra \(i=n\) khi thoát.

### 4.2. Khởi tạo

Sau khởi tạo, \(i=0\), \(s=0\). Vì \(n\ge0\):

\[
0\le i\le n.
\]

Tổng của \(0\) phần tử đầu bằng \(0\), nên:

\[
s=0=\sum_{j=0}^{-1}A[j].
\]

Ở đây ký hiệu tổng có cận trên nhỏ hơn cận dưới được hiểu là tổng rỗng, không phải truy cập phần tử chỉ số \(-1\). Vậy bất biến đúng.

### 4.3. Duy trì

Giả sử bất biến đúng và \(i<n\). Từ \(0\le i<n\), truy cập \(A[i]\) hợp lệ.

Để tránh lẫn giá trị trước và sau, gọi \(i,s\) là giá trị cũ và \(i',s'\) là giá trị sau thân vòng lặp:

\[
s'=s+A[i],
\qquad i'=i+1.
\]

Dùng bất biến cũ:

\[
\begin{aligned}
s'
&=\sum_{j=0}^{i-1}A[j]+A[i]\\
&=\sum_{j=0}^{i}A[j]\\
&=\sum_{j=0}^{i'-1}A[j].
\end{aligned}
\]

Vì \(i\) nguyên và \(i<n\), suy ra \(i+1\le n\). Do đó \(0\le i'\le n\). Cả hai thành phần của bất biến được bảo toàn.

### 4.4. Kết thúc

Khi thoát bằng điều kiện `while`, ta có \(i\ge n\). Kết hợp với \(i\le n\) trong bất biến:

\[
i=n.
\]

Vậy:

\[
s=\sum_{j=0}^{n-1}A[j],
\]

đúng hậu điều kiện.

### 4.5. Một lần chạy minh họa

Với \(A=[4,-1,6]\):

| Số vòng đã chạy | \(i\) | \(s\) | Tiền tố đã xử lý |
|---|---|---|---|
| 0 | 0 | 0 | Rỗng |
| 1 | 1 | 4 | `[4]` |
| 2 | 2 | 3 | `[4, -1]` |
| 3 | 3 | 9 | `[4, -1, 6]` |

Bảng giúp hình dung bất biến. Chứng minh tổng quát nằm ở các bước khởi tạo, duy trì và kết thúc, không chỉ ở một lần chạy này.

## 5. Tính đúng từng phần và tính đúng toàn phần

Các nghĩa vụ bất biến cho kết quả **đúng từng phần**:

> Nếu vòng lặp kết thúc, kết quả thỏa hậu điều kiện.

Để có **đúng toàn phần**, cần thêm:

> Vòng lặp thực sự kết thúc với mọi đầu vào thỏa tiền điều kiện.

Một bất biến có thể đúng ở một vòng lặp vô hạn. Ví dụ:

```text
while true:
    không thay đổi trạng thái
```

Mệnh đề Đúng được duy trì sau mọi vòng, nhưng không cho tính kết thúc.

### 5.1. Đại lượng giảm để chứng minh kết thúc

Một cách thường dùng là tìm biến thể \(V\) sao cho:

1. \(V\) là số nguyên không âm tại đầu vòng lặp.
2. Mỗi lần thực hiện thân khi còn lặp làm \(V\) giảm nghiêm ngặt.
3. Thân vòng lặp và phép kiểm tra điều kiện đều kết thúc.

Không có dãy số nguyên không âm giảm nghiêm ngặt vô hạn, nên vòng lặp phải dừng.

Trong thuật toán tính tổng, chọn:

\[
V=n-i.
\]

Bất biến cho \(V\ge0\). Khi còn lặp, \(i<n\), nên \(V\ge1\). Sau thân:

\[
V'=n-(i+1)=V-1.
\]

Thân gồm một số hữu hạn phép toán hợp lệ, nên kết thúc. Vòng lặp do đó kết thúc và kết quả đúng: thuật toán đúng toàn phần trong mô hình đã nêu.

### 5.2. Giảm nhưng không có cận dưới phù hợp chưa đủ

Chỉ biết một đại lượng thực giảm không bảo đảm kết thúc. Dãy \(1,1/2,1/4,\ldots\) giảm mãi mà vẫn dương.

Điều kiện số nguyên không âm là một cách cụ thể để dùng một thứ tự không có chuỗi giảm vô hạn. Có thể dùng các thứ tự khác, nhưng phải chứng minh tính chất tương ứng.

## 6. Vị trí bất biến và thứ tự cập nhật

Trong ví dụ tổng, sau lệnh:

```text
s = s + A[i]
```

mà trước lệnh:

```text
i = i + 1
```

thì `s` đã tính thêm một phần tử, còn `i` chưa tăng. Công thức:

\[
s=\sum_{j=0}^{i-1}A[j]
\]

không nhất thiết còn đúng ở vị trí giữa hai lệnh.

Điều này không làm bất biến sai, vì nó được đặt ở đầu vòng lặp, sau khi toàn bộ thân đã hoàn tất ở vòng trước.

Nếu đổi thứ tự thành:

```text
i = i + 1
s = s + A[i]
```

thì thuật toán đã thay đổi: nó có thể bỏ qua phần tử đầu và truy cập ngoài mảng ở cuối. Không thể giữ nguyên chứng minh cho một thứ tự cập nhật khác.

Khi chứng minh thân vòng lặp, hãy dùng ký hiệu giá trị cũ và mới hoặc viết các khẳng định trung gian rõ ràng.

## 7. Ví dụ 2: tìm phần tử lớn nhất

Tiền điều kiện: mảng \(A\) có độ dài \(n\ge1\), các phần tử thuộc một miền có thứ tự toàn phần.

```text
function maximum(A):
    require length(A) >= 1
    n = length(A)
    best = A[0]
    i = 1

    while i < n:
        if A[i] > best:
            best = A[i]
        i = i + 1

    return best
```

### 7.1. Bất biến phải mô tả đúng “lớn nhất”

Một bất biến phù hợp là:

\[
1\le i\le n,
\]

\[
\forall j,\ 0\le j<i\to A[j]\le best,
\]

\[
\exists j,\ 0\le j<i\land A[j]=best.
\]

Hai dòng cuối nói `best` vừa là cận trên của tiền tố vừa là một phần tử của tiền tố. Chỉ có điều kiện cận trên chưa bảo đảm đó là giá trị lớn nhất thực sự nằm trong mảng.

Có thể viết gọn:

\[
best=\max(A[0],\ldots,A[i-1]),
\]

nhưng khi đó phải hiểu đầy đủ nội dung của phép \(\max\).

### 7.2. Khởi tạo

Với \(i=1\), tiền tố chỉ có \(A[0]\). Giá trị `best = A[0]` là cận trên của tiền tố và có nhân chứng chỉ số \(0\). Vì \(n\ge1\), cận \(1\le i\le n\) đúng.

### 7.3. Duy trì

Giả sử bất biến và \(i<n\).

- Nếu \(A[i]>best\), giá trị mới là \(A[i]\). Nó không nhỏ hơn mọi phần tử cũ của tiền tố và bằng phần tử mới được thêm.
- Nếu \(A[i]\le best\), giữ `best`. Nó tiếp tục là cận trên cho các phần tử cũ và phần tử mới; nhân chứng cũ vẫn nằm trong tiền tố mở rộng.

Sau khi tăng \(i\), bất biến đúng với tiền tố có thêm một phần tử.

### 7.4. Kết thúc và biến thể

Khi thoát, từ \(i\le n\) và \(i\ge n\), có \(i=n\). Bất biến trở thành:

\[
\forall j\in\{0,\ldots,n-1\},\quad A[j]\le best,
\]

và `best` bằng một phần tử của toàn bộ mảng. Đó chính là hậu điều kiện giá trị lớn nhất.

Biến thể \(n-i\) không âm và giảm một sau mỗi vòng, nên thuật toán kết thúc.

Điều kiện \(n\ge1\) cần cho phép khởi tạo \(A[0]\) và cho sự tồn tại của phần tử lớn nhất. Với mảng rỗng, cần một hợp đồng đầu ra khác hoặc tiền điều kiện loại trường hợp ấy.

## 8. Ví dụ 3: tìm kiếm nhị phân với đoạn nửa mở

Cho mảng \(A\) đã sắp xếp không giảm, độ dài \(n\ge0\), và giá trị cần tìm \(x\). Cần trả Đúng khi và chỉ khi \(x\) xuất hiện trong mảng.

Ta dùng đoạn chỉ số nửa mở:

\[
[left,right)=\{i\in\mathbb Z\mid left\le i<right\}.
\]

```text
function contains(A, x):
    require A is sorted in nondecreasing order
    n = length(A)
    left = 0
    right = n

    while left < right:
        mid = left + floor((right - left) / 2)

        if A[mid] == x:
            return true
        else if A[mid] < x:
            left = mid + 1
        else:
            right = mid

    return false
```

### 8.1. Bất biến về phạm vi ứng viên

Đặt \(Exists_A(x)\) là “có chỉ số \(j\) với \(0\le j<n\) và \(A[j]=x\)”.

Bất biến:

\[
0\le left\le right\le n,
\]

\[
Exists_A(x)
\iff
\exists j,\ left\le j<right\land A[j]=x.
\]

Nội dung: nếu giá trị cần tìm có trong mảng thì vẫn còn ít nhất một vị trí của nó trong đoạn ứng viên hiện tại. Chiều ngược lại đúng vì đoạn ứng viên nằm trong mảng.

Bất biến này cho phép có phần tử lặp; thuật toán chỉ cần tìm một lần xuất hiện bất kỳ.

### 8.2. Khởi tạo

Ban đầu \([left,right)=[0,n)\), là toàn bộ mảng. Cận chỉ số đúng và hai vế của tương đương cùng nói về cùng miền tìm kiếm.

### 8.3. Chỉ số giữa hợp lệ

Khi \(left<right\):

\[
left\le mid<right.
\]

Kết hợp với bất biến:

\[
0\le mid<n.
\]

Do đó truy cập \(A[mid]\) hợp lệ.

### 8.4. Duy trì khi bỏ một nửa đoạn

**Nếu \(A[mid]<x\):** với mọi chỉ số \(j\le mid\) trong đoạn cũ, tính sắp xếp cho:

\[
A[j]\le A[mid]<x.
\]

Không vị trí nào từ `left` đến `mid` chứa \(x\). Đổi `left = mid + 1` chỉ loại bỏ những vị trí chắc chắn không phải nghiệm, nên giữ tương đương trong bất biến.

**Nếu \(A[mid]>x\):** với mọi \(j\ge mid\) trong đoạn cũ:

\[
A[j]\ge A[mid]>x.
\]

Không vị trí nào từ `mid` đến trước `right` chứa \(x\). Đổi `right = mid` giữ nguyên mọi ứng viên có thể chứa \(x\).

Trong cả hai nhánh, cận \(0\le left\le right\le n\) tiếp tục đúng.

### 8.5. Hai đường trả kết quả

**Trả Đúng bên trong vòng:** đã có chỉ số hợp lệ `mid` với \(A[mid]=x\), nên \(Exists_A(x)\) đúng. Nhánh này được chứng minh trực tiếp, không cần chờ điều kiện `while` sai.

**Trả Sai sau vòng:** điều kiện thoát là \(left\ge right\). Kết hợp với \(left\le right\), suy ra \(left=right\). Đoạn ứng viên rỗng, nên vế tồn tại trong bất biến sai. Do đó \(Exists_A(x)\) sai, phù hợp kết quả trả về.

### 8.6. Chứng minh kết thúc

Chọn:

\[
V=right-left.
\]

Đây là số nguyên không âm. Khi còn lặp, \(V>0\).

- Nhánh tăng `left` có \(left'=mid+1>left\), giữ `right`, nên \(V'<V\).
- Nhánh giảm `right` có \(right'=mid<right\), giữ `left`, nên \(V'<V\).
- Nhánh tìm thấy trả ngay.

Thân và các phép so sánh kết thúc trong mô hình đang xét. Vậy hàm kết thúc và trả đúng kết quả.

Với \(n=0\), đoạn ban đầu rỗng, vòng lặp không chạy và hàm trả Sai. Đây là đúng đặc tả vì mảng không có phần tử nào.

## 9. Cách tìm một bất biến hữu ích

### 9.1. Bắt đầu từ hậu điều kiện

Nếu cần tổng toàn bộ mảng, thử thay “toàn bộ” bằng “phần đã duyệt”. Nếu cần phần tử lớn nhất, thử dùng “lớn nhất trong tiền tố đã xử lý”. Nếu cần tìm kiếm, thử mô tả nơi còn có thể chứa nghiệm.

| Mục tiêu cuối | Ý tưởng bất biến |
|---|---|
| Tổng toàn mảng | Tổng của tiền tố đã xử lý |
| Giá trị lớn nhất | Lớn nhất trong tiền tố không rỗng |
| Quyết định có phần tử hay không | Giữ mọi khả năng tìm thấy trong đoạn ứng viên |

### 9.2. Bổ sung cận và điều kiện an toàn

Một đẳng thức về kết quả thường chưa đủ. Cần thêm cận chỉ số, quan hệ giữa các biến và điều kiện thuộc miền để chứng minh các thao tác trong thân hợp lệ.

Trong bài tính tổng, \(s=\sum_{j<i}A[j]\) cần đi kèm \(0\le i\le n\). Trong bài tìm kiếm, quan hệ ứng viên cần đi kèm \(0\le left\le right\le n\).

### 9.3. Thử ba nghĩa vụ ngay sau khi đề xuất

Một bất biến có thể:

- Đủ mạnh cho kết luận nhưng sai lúc khởi tạo.
- Đúng lúc khởi tạo nhưng không được duy trì.
- Được duy trì nhưng quá yếu để cho hậu điều kiện.

Ví dụ, mệnh đề Đúng luôn được khởi tạo và duy trì, nhưng thường không cho thông tin nào về kết quả. Ngược lại, đặt ngay “`s` bằng tổng toàn mảng” làm bất biến sẽ sai ở đầu thuật toán tính tổng khi `s = 0` và tổng thực tế khác \(0\).

## 10. Những lỗi thường gặp

### 10.1. Chỉ kiểm tra một lần chạy

Một bảng trạng thái minh họa cách hoạt động nhưng không thay cho chứng minh với dữ liệu tùy ý.

### 10.2. Kết luận i = n chỉ từ điều kiện thoát

Phủ định của \(i<n\) là \(i\ge n\), không phải \(i=n\). Cần cận \(i\le n\) trong bất biến để có đẳng thức.

### 10.3. Không chứng minh thân vòng lặp an toàn

Bất biến và điều kiện lặp phải đủ để bảo đảm các chỉ số hợp lệ, phép chia có mẫu khác \(0\) và các thao tác đáp ứng tiền điều kiện tương ứng.

### 10.4. Nhầm bất biến với biến thể

Bất biến \(I\) là mệnh đề được giữ đúng. Biến thể \(V\) là một đại lượng giảm để chứng minh kết thúc. Chúng phục vụ hai vai trò khác nhau và thường được dùng cùng nhau.

### 10.5. Bỏ qua nhánh thoát sớm

Một lệnh `return` trong thân cần được chứng minh thỏa hậu điều kiện tại chính vị trí đó. Không thể áp dụng điều kiện thoát bình thường cho mọi đường đi.

### 10.6. Dùng chứng minh trên số nguyên toán học cho phép tính tràn

Trong một triển khai dùng kiểu số hữu hạn, cần bảo đảm các phép toán và chỉ số thực hiện đúng mô hình đang chứng minh, hoặc đưa điều kiện phạm vi vào hợp đồng. Nếu hành vi số học khác đi, bước biến đổi toán học có thể không còn mô tả trạng thái thực tế.

## 11. Bài tập có lời giải

### Bài 1: Tổng của mảng rỗng

Trong thuật toán tính tổng, nếu \(n=0\), bất biến có được thiết lập không và hàm trả gì?

**Lời giải:** có. Ban đầu \(i=0=n\), \(s=0\), bằng tổng rỗng. Vòng lặp không chạy; hàm trả \(0\), đúng đặc tả.

### Bài 2: Một bất biến quá yếu

Một người chọn bất biến “\(i\ge0\)” cho vòng tính tổng. Nó có đủ để kết luận kết quả đúng không?

**Lời giải:** không. Nó không liên hệ `s` với dữ liệu, không cho cận trên \(i\le n\) và không đủ suy ra tổng cần trả. Cần thông tin về tiền tố đã xử lý và cận chỉ số.

### Bài 3: Tính đúng từng phần có bảo đảm kết thúc không?

Nếu đã chứng minh \(I\land\neg B\Rightarrow Q\), có thể kết luận vòng lặp chắc chắn kết thúc không?

**Lời giải:** không. Điều đó chỉ cho kết quả đúng khi đến trạng thái thoát bình thường. Cần thêm lập luận kết thúc, chẳng hạn một biến thể nguyên không âm giảm nghiêm ngặt và thân vòng lặp kết thúc.

### Bài 4: Vì sao giá trị lớn nhất cần nhân chứng?

Trong bài tìm lớn nhất, tại sao chỉ có \(\forall j<i, A[j]\le best\) chưa đủ?

**Lời giải:** một giá trị lớn hơn mọi phần tử nhưng không xuất hiện trong mảng cũng thỏa điều kiện này. Muốn là phần tử lớn nhất, `best` còn phải bằng một phần tử của tiền tố. Điều kiện tồn tại chỉ số cung cấp nhân chứng ấy.

### Bài 5: Tìm kiếm nhị phân và mảng chưa sắp xếp

Bước loại bỏ nửa trái khi \(A[mid]<x\) có còn được bảo đảm trên mảng bất kỳ không?

**Lời giải:** không. Nó dùng giả thiết sắp xếp để suy ra \(A[j]\le A[mid]\) cho mọi \(j\le mid\). Nếu thiếu tiền điều kiện đó, nửa bị loại có thể vẫn chứa \(x\), nên bất biến ứng viên có thể bị phá vỡ.

### Bài 6: Biến thể thực giảm

Một vòng lặp giữ \(v>0\) và mỗi lần thay \(v\) bằng \(v/2\) trên số thực chính xác. Chỉ dựa vào việc \(v\) giảm có đủ chứng minh nó đến \(0\) sau hữu hạn bước không?

**Lời giải:** không. Với \(v=1\), các giá trị \(1/2,1/4,1/8,\ldots\) luôn dương. Cần một điều kiện dừng hoặc một thứ tự giảm phù hợp; không được dùng nguyên lý giảm của số nguyên không âm cho một dãy số thực như vậy.

### Bài 7: Bất biến có phải đúng giữa mọi câu lệnh không?

Trong vòng tính tổng, sau khi cộng \(A[i]\) nhưng trước khi tăng `i`, công thức tổng của tiền tố độ dài `i` có thể sai. Điều đó có bác bỏ chứng minh không?

**Lời giải:** không, vì bất biến được đặt tại đầu vòng lặp. Cần chứng minh toàn bộ thân đưa trạng thái về bất biến. Nếu muốn khẳng định ở vị trí giữa hai câu lệnh, phải dùng một công thức trung gian phù hợp với thứ tự cập nhật.

## 12. Điều cần giữ khi chứng minh một vòng lặp

Bất biến nối trạng thái hiện tại với phần công việc đã hoàn thành hoặc còn có thể chứa nghiệm. Một chứng minh đầy đủ phải thiết lập bất biến, duy trì nó và kết hợp nó với điều kiện thoát để suy ra hậu điều kiện.

Để có tính đúng toàn phần, hãy chứng minh thêm kết thúc bằng một đại lượng giảm trong một thứ tự phù hợp. Luôn nêu rõ vị trí đặt bất biến, miền của dữ liệu và mọi đường thoát khỏi vòng lặp. Khi các phần này rõ ràng, vòng lặp trở thành một lập luận quy nạp có thể kiểm tra từng bước.