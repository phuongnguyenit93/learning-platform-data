# Phân tích độ phức tạp bằng truy hồi

Một hàm chia để trị thường chỉ có vài lời gọi đệ quy, nhưng mỗi lời gọi lại sinh ra một cây công việc. Đếm số dòng trong hàm hoặc chỉ nhìn độ sâu ngăn xếp không đủ để xác định thời gian chạy.

**Truy hồi độ phức tạp** mô tả chi phí của một bài toán theo chi phí các bài toán con và phần việc làm ngay trong lời gọi hiện tại. Từ đó, ta có thể dự đoán lời giải có phù hợp với giới hạn đề thi hay không và tìm chỗ làm tăng thời gian hoặc bộ nhớ trong cách cài đặt.

Bài học đi từ việc lập truy hồi đến ba cách phân tích: cây đệ quy, định lý Master ở dạng lũy thừa và phép thế để kiểm chứng một cận đã đoán. Merge sort được dùng làm ví dụ xuyên suốt, kèm các truy hồi dễ nhầm lẫn trong bài thi.

## 1. T(n) đang đo điều gì?

Gọi `T(n)` là chi phí xử lý một đầu vào có kích thước `n`, theo một mô hình đếm thao tác đã chọn.

Trước khi viết truy hồi, cần xác định:

- `n` là độ dài đoạn hiện tại, số phần tử hiện tại hay một đại lượng khác?
- Đang xét thời gian xấu nhất, tốt nhất hay kỳ vọng?
- Phần việc trong một lời gọi có phụ thuộc dữ liệu cụ thể không?
- Điều kiện dừng là gì và xử lý tại đó tốn bao nhiêu?

Trong phần lớn ví dụ của bài, `T(n)` là thời gian của thuật toán có cấu trúc cố định theo `n`. Những thao tác đọc, ghi, so sánh và tính toán trên kiểu số có kích thước cố định được xem là `O(1)`.

Nếu thao tác xử lý số nguyên dài hàng nghìn chữ số, hoặc một phép so sánh phải duyệt cả chuỗi, giả thiết thao tác hằng số phải được xem lại.

### O và Θ có vai trò khác nhau

- `O(g(n))` là một cận trên tiệm cận.
- `Θ(g(n))` là cận chặt: có cả cận trên và cận dưới cùng bậc.

Nếu chỉ biết phần việc ngoài đệ quy không vượt `O(n)`, chưa chắc nó thật sự tốn `Θ(n)`. Muốn kết luận một cận `Θ` từ truy hồi, phải có các giả thiết tương ứng về chi phí thực hiện.

Ví dụ, “mỗi lời gọi làm nhiều nhất một lượt duyệt” cho một cận trên. Nếu có một nhánh thoát sớm trước lượt duyệt, thời gian tốt nhất có thể khác thời gian xấu nhất.

## 2. Lập truy hồi từ một lời gọi

Một truy hồi thời gian thường có dạng:

\[
T(n)=\sum_{i=1}^{a}T(n_i)+f(n),
\]

trong đó:

- Có `a` lời gọi con.
- Lời gọi thứ `i` xử lý kích thước `n_i`.
- `f(n)` là tổng chi phí ngay tại lời gọi hiện tại, **không bao gồm** thời gian bên trong các lời gọi con.

`f(n)` có thể gồm:

- Tìm điểm chia.
- Tạo hoặc sao chép dữ liệu cho bài toán con.
- Phân hoạch các phần tử.
- Kết hợp các kết quả.
- Duyệt hoặc sắp xếp dữ liệu bổ sung.
- Khởi tạo bộ đệm nếu cách cài đặt thực hiện việc đó trong lời gọi.

Một quy trình đáng tin cậy là:

1. Xác định trường hợp cơ sở.
2. Đếm các lời gọi thật sự được thực hiện.
3. Ghi kích thước của từng lời gọi.
4. Cộng chi phí còn lại trong hàm.
5. Kiểm tra có chi phí ẩn do truyền tham trị, cắt mảng hoặc sao chép không.

Không cộng chi phí của lời gọi con hai lần: nó đã được đại diện bằng `T(n_i)`.

## 3. Ba đoạn mã gần giống nhưng có ba truy hồi khác nhau

### 3.1. Chỉ giải một nửa

```text
solve(n):
    nếu n <= 1: trả về
    solve(n / 2)
    làm O(1) công việc
```

Nếu phần việc ngoài đệ quy là `Θ(1)`:

\[
T(n)=T(n/2)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Mỗi mức chỉ có một lời gọi. Sau khoảng `log_2 n` lần chia đôi thì dừng, nên:

\[
T(n)=\Theta(\log n).
\]

Đây là cấu trúc quen thuộc của tìm kiếm nhị phân khi mỗi lần chỉ đi theo một nhánh và không sao chép cả đoạn dữ liệu.

### 3.2. Giải cả hai nửa, kết hợp hằng số

```text
solve(n):
    nếu n <= 1: trả về
    solve(n / 2)
    solve(n / 2)
    làm Θ(1) công việc
```

Truy hồi là:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Độ sâu vẫn chỉ là `Θ(log n)`, nhưng có nhiều lời gọi trên mỗi mức. Tổng thời gian là `Θ(n)`, không phải `Θ(log n)`.

### 3.3. Giải cả hai nửa, kết hợp tuyến tính

```text
solve(n):
    nếu n <= 1: trả về
    solve(n / 2)
    solve(n / 2)
    duyệt toàn bộ n phần tử để kết hợp
```

Truy hồi là:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Tổng thời gian là `Θ(n log n)`, như cấu trúc của merge sort.

Ba thuật toán có thể có cùng độ sâu đệ quy, nhưng thời gian khác nhau vì **số lời gọi ở mỗi mức** và **chi phí mỗi lời gọi** khác nhau.

## 4. Cây đệ quy: cộng chi phí theo từng mức

Để thấy cấu trúc rõ nhất, trước hết giả sử `n = 2^h` và xét mô hình chi phí đơn giản:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1.
\]

Đặt gốc ở mức `0`. Tại mức `i`:

- Có `2^i` bài toán con.
- Mỗi bài toán con có kích thước `n/2^i`.
- Mỗi nút chưa phải lá có chi phí cục bộ bằng kích thước của nó.

Tổng chi phí cục bộ của một mức chưa tới lá là:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Độ sâu tới lá thỏa:

\[
\frac{n}{2^h}=1
\quad\Rightarrow\quad h=\log_2 n.
\]

Có `h` mức trong và một mức lá. Các lá có tổng chi phí `n`, nên:

\[
T(n)=n\log_2 n+n=\Theta(n\log n).
\]

### Ví dụ với n = 8

| Mức | Số nút | Kích thước mỗi nút | Chi phí một nút trong mô hình | Tổng chi phí mức |
|---:|---:|---:|---:|---:|
| 0 | 1 | 8 | 8 | 8 |
| 1 | 2 | 4 | 4 | 8 |
| 2 | 4 | 2 | 2 | 8 |
| 3 | 8 | 1 | 1 tại trường hợp cơ sở | 8 |

Tổng bằng `32` trong mô hình `T(1)=1`, chi phí nội bộ đúng bằng `n`. Đây không phải lời khẳng định mã merge sort thực hiện chính xác `32` lệnh máy khi `n = 8`. Phân tích tiệm cận giữ lại bậc tăng trưởng và bỏ các hệ số phụ thuộc cách cài đặt.

### Đừng bỏ quên lá

Xét:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1.
\]

Chi phí các mức trong là:

\[
1+2+4+\cdots+2^{h-1}=n-1.
\]

Còn có `n` lá, nên tổng bằng `2n-1`, tức `Θ(n)`.

Chỉ cộng các lời gọi nằm trên một đường từ gốc tới lá sẽ bỏ sót phần lớn công việc của cây.

## 5. Một công thức tổng quát cho các nhánh bằng nhau

Xét dạng:

\[
T(n)=aT(n/b)+\Theta(n^k),
\]

với:

- `a ≥ 1` là số nhánh, một hằng số nguyên.
- `b > 1` là hệ số giảm kích thước, một hằng số.
- `k ≥ 0` là một hằng số.
- Trường hợp cơ sở có chi phí `Θ(1)`.

Tạm coi các kích thước chia hết để tập trung vào bậc tăng trưởng.

Tại mức `i`, có `a^i` nút, mỗi nút có kích thước `n/b^i`. Tổng chi phí ngoài đệ quy ở mức đó là:

\[
\Theta\left(a^i\left(\frac{n}{b^i}\right)^k\right)
=\Theta\left(n^k\left(\frac{a}{b^k}\right)^i\right).
\]

Đặt:

\[
q=\frac{a}{b^k}.
\]

Ta cần cộng một cấp số nhân theo các mức. Đồng thời, số lá có bậc:

\[
a^{\log_b n}=n^{\log_b a}.
\]

Ba quan hệ giữa `q` và `1` tạo ra ba trường hợp cơ bản của định lý Master ở dạng chi phí lũy thừa.

## 6. Định lý Master ở dạng lũy thừa

Với các điều kiện của mục trước:

| Quan hệ | Mức chi phí chi phối | Kết quả |
|---|---|---|
| `a < b^k` | Các mức gần gốc | `Θ(n^k)` |
| `a = b^k` | Các mức có tổng cùng bậc | `Θ(n^k log n)` |
| `a > b^k` | Các mức gần lá | `Θ(n^{log_b a})` |

Cách dùng nên theo đúng thứ tự:

1. Xác định `a`, `b` và phần việc ngoài đệ quy.
2. Kiểm tra phần việc có đúng dạng `Θ(n^k)` không.
3. So sánh `a` với `b^k`, hoặc so sánh `k` với `log_b a`.
4. Ghi kết luận cùng giả thiết áp dụng.

### Ví dụ 1: T(n) = T(n/2) + Θ(n)

Có `a=1`, `b=2`, `k=1`. Vì `1 < 2`, kết quả là `Θ(n)`.

Cây chỉ có một nhánh, nhưng gốc đã làm công việc tuyến tính:

\[
n+n/2+n/4+\cdots=\Theta(n).
\]

Một lời gọi đệ quy trên nửa dữ liệu không tự làm tổng thời gian thành `O(log n)`.

### Ví dụ 2: T(n) = 2T(n/2) + Θ(n)

Có `a=2`, `b=2`, `k=1`, nên `a=b^k`. Kết quả:

\[
\Theta(n\log n).
\]

### Ví dụ 3: T(n) = 4T(n/2) + Θ(n)

Có `a=4`, `b=2`, `k=1`, nên `a>b^k`. Kết quả:

\[
\Theta(n^{\log_2 4})=\Theta(n^2).
\]

Tổng chi phí mức `i` là `Θ(n·2^i)`, tăng dần về phía lá.

### Ví dụ 4: T(n) = 2T(n/2) + Θ(n²)

Có `a=2`, `b=2`, `k=2`, nên `2 < 4`. Kết quả là `Θ(n²)`.

Mặc dù có `Θ(log n)` mức, không nhân máy móc chi phí gốc `n²` với số mức. Tổng chi phí các mức giảm theo tỉ lệ `1/2`:

\[
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots=\Theta(n^2).
\]

### Ví dụ 5: T(n) = T(n/2) + Θ(1)

Có `a=1`, `b=2`, `k=0`, nên `a=b^k=1`. Kết quả là `Θ(log n)`.

### Phạm vi của bảng này

Bảng trên là dạng đủ dùng khi chi phí ngoài đệ quy là một lũy thừa của `n`. Nó không phải quy tắc áp dụng cho mọi hàm `f(n)` hay mọi kiểu chia bài toán.

Nếu các bài toán con có kích thước khác nhau, kích thước giảm kiểu `n-1`, số nhánh phụ thuộc `n`, hoặc phần việc là `n log n`, hãy kiểm tra lại phương pháp thay vì ép vào một hàng không đúng.

## 7. Khi ngoài đệ quy còn có log n

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Không được bỏ thừa số `log n` để thay bằng truy hồi của merge sort.

Với `n=2^h`, tại mức `i` chi phí là:

\[
\Theta\left(2^i\cdot\frac{n}{2^i}\log_2\frac{n}{2^i}\right)
=\Theta\bigl(n(h-i)\bigr).
\]

Cộng các mức trong:

\[
n\bigl(h+(h-1)+\cdots+1\bigr)
=\Theta(nh^2).
\]

Tính cả lá vẫn thu được:

\[
T(n)=\Theta(n\log^2 n).
\]

Một tình huống có thể tạo truy hồi này là: ở mỗi nút, giải hai nửa rồi lại thực hiện một thủ tục chi phí `Θ(m log m)` trên đoạn kích thước `m`, thay vì kết hợp tuyến tính.

Tương tự:

\[
T(n)=T(n/2)+\Theta(\log n)
\]

có tổng chi phí:

\[
h+(h-1)+\cdots+1=\Theta(h^2),
\]

nên thời gian là `Θ(log² n)`.

Hai ví dụ cho thấy cây đệ quy vẫn hữu ích khi bảng Master dạng lũy thừa chưa áp dụng trực tiếp.

## 8. Kích thước không phải lũy thừa của 2

Trong mã thực tế, một đoạn dài `n` thường được chia thành:

\[
\left\lfloor\frac n2\right\rfloor
\quad\text{và}\quad
\left\lceil\frac n2\right\rceil.
\]

Truy hồi chính xác hơn của merge sort là:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n),
\]

với `T(0),T(1)=Θ(1)`.

Việc làm tròn không đổi bậc `Θ(n log n)` trong cách chia cân bằng này:

- Hai kích thước con cộng lại bằng `n`.
- Chúng chỉ lệch nhau nhiều nhất `1`.
- Độ sâu lớn nhất là `⌈log_2 n⌉` với `n ≥ 1`.
- Tổng kích thước các nút còn hoạt động ở mỗi mức không vượt `n`.

Do đó có cận trên `O(n log n)`. Trong các mức đầy đủ đầu tiên, tổng kích thước vẫn bằng `n`; có số mức tỉ lệ với `log n`, nên có cả cận dưới `Ω(n log n)`.

Tuy nhiên, không được bỏ mọi chi tiết chia nguyên một cách vô điều kiện. Cần kiểm tra kích thước giảm thật sự. Một lời gọi dùng lại đoạn có cùng độ dài do tính sai điểm chia có thể không bao giờ chạm điều kiện dừng.

## 9. Dùng phép thế để kiểm chứng một cận

Cây đệ quy giúp đoán kết quả. Phép thế, thường kết hợp quy nạp, giúp kiểm chứng cận đó.

Xét với `n` là lũy thừa của `2`:

\[
T(n)\le2T(n/2)+\alpha n
\]

cho một hằng số `α > 0`.

Ta đoán:

\[
T(n)\le c n\log_2 n+d n.
\]

Giả sử cận đúng cho `n/2`. Thế vào truy hồi:

\[
\begin{aligned}
T(n)
&\le2\left(c\frac n2\log_2\frac n2+d\frac n2\right)+\alpha n\\
&=cn(\log_2 n-1)+dn+\alpha n\\
&=cn\log_2 n+dn+(\alpha-c)n.
\end{aligned}
\]

Chọn `c ≥ α` thì hạng cuối không dương. Chọn `d` đủ lớn để bao phủ trường hợp cơ sở, ta có cận trên mong muốn.

Hạng `dn` có vai trò thực tế trong chứng minh: tại `n=1`, biểu thức `n log_2 n` bằng `0`, nên chỉ dùng `cn log_2 n` sẽ không bao phủ một chi phí cơ sở dương.

Để kết luận `Θ(n log n)`, còn cần cận dưới. Nếu mỗi mức đầy đủ làm ít nhất một lượng công việc tỉ lệ với `n`, lập luận cây đệ quy cho `Ω(n log n)`.

### Một phỏng đoán không khép được

Nếu đoán `T(n) ≤ cn`, thế vào cho:

\[
T(n)\le cn+\alpha n.
\]

Biểu thức này chưa chứng minh được `T(n) ≤ cn` với cùng hằng số `c`. Phần dư tuyến tính xuất hiện ở mọi mức. Không được đổi hằng số tùy theo độ sâu để che phần dư; một cận tiệm cận cần hằng số cố định, độc lập với `n`.

## 10. Những truy hồi không được ép vào dạng nhánh bằng nhau

### 10.1. Giảm đi một đơn vị

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
T(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)=\Theta(n^2).
\]

Độ sâu là `Θ(n)`, không phải `Θ(log n)`. Không thể coi `n-1` như `n/2` chỉ vì cả hai đều là bài toán nhỏ hơn.

### 10.2. Hai nhánh không bằng nhau

Xét:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lfloor n/3\rfloor)+\Theta(n)
\]

với trường hợp cơ sở `n ≤ 2` có chi phí hằng số, và chỉ xét `n ≥ 1`.

Tổng kích thước các bài toán con không vượt `5n/6`. Ở mức `i`, tổng kích thước không vượt:

\[
n(5/6)^i.
\]

Chi phí mỗi nút, kể cả cơ sở kích thước `1` hoặc `2`, có thể bị chặn trên bởi một hằng số nhân kích thước của nó. Vì vậy tổng chi phí không vượt một hằng số nhân:

\[
n\sum_{i\ge0}(5/6)^i=6n.
\]

Gốc đã tốn `Θ(n)`, nên kết quả là `Θ(n)`.

Đây không phải phép áp dụng trực tiếp bảng Master có các nhánh bằng nhau. Ta dùng tổng kích thước theo mức để có cận.

### 10.3. Phân hoạch phụ thuộc dữ liệu

Một thuật toán kiểu quicksort có thể tạo hai phần dài `k` và `n-k-1`. Phần phân hoạch tốn tuyến tính, nên hình dạng cần phân tích là:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n).
\]

Nếu các phần luôn gần cân bằng, ta có dạng `Θ(n log n)`. Nhưng nếu một phần luôn rỗng và phần kia dài `n-1`, truy hồi trở thành:

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2).
\]

Không được viết `2T(n/2)` chỉ vì mã có hai lời gọi đệ quy. Phải biết kích thước thật của các lời gọi đó.

Nếu phân tích kỳ vọng cho cách chọn chốt ngẫu nhiên, cần nêu mô hình ngẫu nhiên và phân tích theo mô hình ấy. Kết quả kỳ vọng không phải một cận xấu nhất cho mọi lần chạy.

## 11. Ví dụ mã đầy đủ: merge sort với một bộ đệm dùng chung

### Bài toán

Đọc `n` số nguyên và in chúng theo thứ tự không giảm.

- `0 ≤ n ≤ 200000`.
- `-10^9 ≤ a_i ≤ 10^9`.
- Nếu `n = 0`, in một dòng trống.

Ví dụ:

```text
Input
5
4 1 3 1 2

Output
1 1 2 3 4
```

Chương trình C++17:

```cpp
#include <iostream>
#include <vector>
using namespace std;

void mergeSort(vector<long long>& a,
               vector<long long>& buffer,
               int left,
               int right) {
    if (right - left <= 1) {
        return;
    }

    int mid = left + (right - left) / 2;
    mergeSort(a, buffer, left, mid);
    mergeSort(a, buffer, mid, right);

    int i = left;
    int j = mid;
    int k = left;

    while (i < mid && j < right) {
        if (a[i] <= a[j]) {
            buffer[k++] = a[i++];
        } else {
            buffer[k++] = a[j++];
        }
    }

    while (i < mid) {
        buffer[k++] = a[i++];
    }
    while (j < right) {
        buffer[k++] = a[j++];
    }

    for (int pos = left; pos < right; ++pos) {
        a[pos] = buffer[pos];
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> a(n);
    vector<long long> buffer(n);

    for (long long& value : a) {
        cin >> value;
    }

    mergeSort(a, buffer, 0, n);

    for (int i = 0; i < n; ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << a[i];
    }
    cout << '\n';
    return 0;
}
```

### Đọc truy hồi từ mã

Đặt `m = right - left` là kích thước một lời gọi.

| Phần việc | Chi phí trong lời gọi |
|---|---|
| Kiểm tra cơ sở, tính `mid` | `Θ(1)` |
| Giải đoạn trái | `T(⌊m/2⌋)` |
| Giải đoạn phải | `T(⌈m/2⌉)` |
| Ghi mọi phần tử vào `buffer` | `Θ(m)` |
| Sao chép từ `buffer` về `a` | `Θ(m)` |

Các vòng `while` trộn ghi tổng cộng đúng `m` phần tử vào bộ đệm, không phải `m` phần tử cho từng vòng độc lập. Vòng `for` ghi lại `m` phần tử vào mảng gốc. Tổng phần việc tại nút vẫn là `Θ(m)`.

Vì thế:

\[
T(m)=T(\lfloor m/2\rfloor)+T(\lceil m/2\rceil)+\Theta(m).
\]

Thời gian sắp xếp là `Θ(n log n)` với `n ≥ 2`. Đọc, khởi tạo các mảng và in kết quả tốn thêm `Θ(n)`, không thay đổi bậc tổng. Với `n` bằng `0` hoặc `1`, phần sắp xếp có chi phí hằng số.

Mã không bỏ qua bước trộn khi dữ liệu vốn đã có thứ tự. Vì vậy các đầu vào đã tăng dần, giảm dần hay toàn phần tử bằng nhau vẫn có cùng bậc thời gian cho cách cài đặt này.

## 12. Chi phí ẩn có thể làm truy hồi khác đi

### 12.1. Sao chép đoạn con

Nếu mỗi lời gọi tạo hai mảng con bằng cách sao chép các phần tử của đoạn hiện tại, riêng việc tách có thể tốn `Θ(m)`. Với một thuật toán vốn chỉ có phần việc hằng số, điều này có thể làm đổi bậc tổng.

Ví dụ một phép tìm kiếm chỉ đi theo một nửa nhưng mỗi lần sao chép nửa đó có thể có truy hồi:

\[
T(n)=T(n/2)+\Theta(n)=\Theta(n),
\]

thay vì `Θ(log n)` như cách chỉ truyền chỉ số biên.

### 12.2. Truyền toàn bộ vector bằng giá trị

Giả sử hàm có dạng:

```cpp
void solve(vector<int> values, int left, int right);
```

và trong các lời gọi con tiếp tục truyền `values` như một lvalue. Mỗi lời gọi nhận một bản sao của **toàn bộ vector**, dù đoạn `[left,right)` đang nhỏ đi.

Gọi `N` là chiều dài vector gốc, `m` là chiều dài đoạn hiện tại. Chi phí sao chép không phải `Θ(m)`, mà là `Θ(N)`.

Nếu hàm chia hai nhánh cho tới các đoạn một phần tử, có `Θ(N)` lời gọi. Chỉ riêng các bản sao toàn vector đã có tổng chi phí `Θ(N²)`.

Một mô tả chính xác hơn phải giữ cả hai đại lượng:

\[
T(m;N)=T(\lfloor m/2\rfloor;N)+T(\lceil m/2\rceil;N)+\Theta(N),
\]

và ngay các lời gọi cơ sở cũng phải trả chi phí sao chép `Θ(N)` trước khi vào thân hàm.

Do đó, không được nhìn thấy hai chỉ số biên thu hẹp rồi tự kết luận mọi chi phí đều giảm theo độ dài đoạn. Cách truyền tham chiếu trong mã merge sort tránh bản sao này.

### 12.3. Làm lại một công việc đã có thể kết hợp rẻ hơn

Nếu mỗi lời gọi giải hai nửa rồi chạy thêm một thủ tục `Θ(m log m)` trên cả đoạn, truy hồi có thể thành:

\[
T(n)=2T(n/2)+\Theta(n\log n)=\Theta(n\log^2 n).
\]

Muốn giảm xuống `Θ(n log n)`, cần thay đổi cách kết hợp để đạt tuyến tính, nếu cấu trúc bài cho phép. Chỉ đổi cú pháp vòng lặp không loại được thừa số log xuất phát từ một công việc làm lại ở mọi nút.

## 13. Thời gian và bộ nhớ dùng hai cách cộng khác nhau

Thời gian của hai lời gọi tuần tự được cộng lại, vì cả hai đều phải chạy. Nhưng bộ nhớ cần quan tâm **lượng đang tồn tại đồng thời**, không phải tổng mọi byte từng được cấp trong cả quá trình.

### 13.1. Ngăn xếp của chia đôi cân bằng

Trong mã merge sort, hàm gọi đoạn trái xong mới xử lý đoạn phải. Tại một thời điểm, ngăn xếp chỉ chứa một đường từ gốc xuống lời gọi hiện tại.

Mỗi khung lưu một số biến chỉ số hằng số, độ sâu `Θ(log n)`, nên phần ngăn xếp là `O(log n)`.

Không lấy truy hồi thời gian `2T(n/2)+Θ(n)` rồi thay tên `T` thành `S` để kết luận bộ nhớ cũng là `O(n log n)`.

### 13.2. Bộ đệm dùng chung

Hai vector `a` và `buffer` có tổng dung lượng `O(n)`. Chúng được tạo một lần và truyền tham chiếu vào các lời gọi.

Bộ nhớ phụ ngoài mảng đầu vào gồm:

- Bộ đệm: `O(n)`.
- Ngăn xếp: `O(log n)`.

Tổng bộ nhớ phụ là `O(n)`.

### 13.3. Cấp bộ đệm cục bộ không tự làm đỉnh bộ nhớ thành n log n

Giả sử mỗi lời gọi cân bằng giữ một bộ đệm kích thước bằng đoạn hiện tại, các lời gọi chạy tuần tự và bộ đệm được giải phóng khi lời gọi kết thúc.

Trên một đường đang hoạt động, tổng kích thước có dạng:

\[
n+n/2+n/4+\cdots=O(n).
\]

Tổng lượng dữ liệu được cấp phát trong toàn bộ lần chạy có thể là `O(n log n)`, nhưng đỉnh bộ nhớ đồng thời vẫn có thể chỉ là `O(n)`.

Nếu lưu lại bộ đệm của mọi nút, hoặc giữ kết quả của cả cây không giải phóng, cách tính khác đi. Phải xét vòng đời dữ liệu cụ thể, không chỉ đếm số lần cấp phát.

### 13.4. Chia lệch còn ảnh hưởng độ sâu

Truy hồi kiểu `T(n)=T(n-1)+Θ(n)` tạo độ sâu tuyến tính. Ngoài thời gian `Θ(n²)`, cài đặt đệ quy còn có thể cần `Θ(n)` khung ngăn xếp.

Đây là lý do cần kiểm tra cả cấu trúc chia và giới hạn đầu vào trước khi chọn đệ quy trực tiếp.

## 14. Dùng kết quả phân tích để đánh giá giới hạn đề

Với `n = 200000`:

- Độ sâu chia đôi lớn nhất là `18` vì `2^17 < 200000 < 2^18`.
- Một thuật toán có công việc tuyến tính trên mỗi mức cân bằng có khoảng `n·⌈log_2 n⌉ = 3600000` đơn vị kích thước theo mức để dùng làm thước đo bậc tăng trưởng.
- Một thuật toán bậc hai có thước đo `n² = 40000000000`.

Các con số này giúp phân biệt hướng thuật toán. Chúng không phải số lệnh máy chính xác hoặc kết quả đo thời gian. Hệ số do so sánh, sao chép, cấp phát, truy cập bộ nhớ và nhập xuất vẫn ảnh hưởng thời gian thực tế.

Trước khi tối ưu chi tiết, hãy xác nhận truy hồi khớp mã. Nếu đang vô tình sao chép toàn mảng ở mỗi nút, thay đổi nhập xuất sẽ không sửa được việc bậc thời gian đã tăng từ `n log n` lên `n²`.

Một quy trình thực hành phù hợp là:

1. Lập truy hồi từ phiên bản mã dự định viết.
2. Giải hoặc chặn truy hồi.
3. Tính bộ nhớ đỉnh riêng.
4. Đối chiếu với giới hạn `n`, thời gian và bộ nhớ của đề.
5. Khi tự chạy, dùng dữ liệu lớn để kiểm tra hành vi và dữ liệu nhỏ để tìm sai khác về tính đúng đắn.

Nếu nhận TLE, kiểm tra cả chi phí cục bộ `f(n)` và hình dạng chia. Nếu nhận RE ở dữ liệu lớn, kiểm tra điều kiện dừng, chỉ số biên và độ sâu ngăn xếp. Một lỗi phân tích có thể đi cùng một lỗi cài đặt, nên không suy nguyên nhân chỉ từ tên verdict.

## 15. Bảng đối chiếu các truy hồi thường gặp

Giả sử cơ sở có chi phí `Θ(1)` và các chi phí cộng thêm được ghi đúng theo mô hình đang xét.

| Truy hồi | Bậc thời gian | Lý do chính |
|---|---|---|
| `T(n)=T(n/2)+Θ(1)` | `Θ(log n)` | Một nút mỗi mức, số mức logarit |
| `T(n)=T(n/2)+Θ(n)` | `Θ(n)` | Tổng hình học giảm dần |
| `T(n)=2T(n/2)+Θ(1)` | `Θ(n)` | Số nút và số lá tuyến tính |
| `T(n)=2T(n/2)+Θ(n)` | `Θ(n log n)` | Chi phí mỗi mức tuyến tính |
| `T(n)=2T(n/2)+Θ(n log n)` | `Θ(n log² n)` | Tổng chi phí mức tạo tổng số học theo log |
| `T(n)=4T(n/2)+Θ(n)` | `Θ(n²)` | Các mức gần lá chi phối |
| `T(n)=2T(n/2)+Θ(n²)` | `Θ(n²)` | Các mức gần gốc chi phối |
| `T(n)=T(n-1)+Θ(1)` | `Θ(n)` | Có tuyến tính số bước giảm một |
| `T(n)=T(n-1)+Θ(n)` | `Θ(n²)` | Tổng `1+2+...+n` |

Không học bảng như phép nhận diện theo số lời gọi riêng lẻ. Hãy dùng nó để đối chiếu sau khi đã xác định đúng kích thước con và chi phí ngoài đệ quy.

## 16. Bài tập tự kiểm tra

### Câu 1

Một hàm chia đôi, gọi cả hai nửa và làm `Θ(1)` công việc trong mỗi lời gọi. Một bạn kết luận `O(log n)` vì độ sâu là logarit. Sai ở đâu?

**Gợi ý giải:** Độ sâu chỉ đếm lời gọi trên một đường. Có nhiều nhánh được thực hiện. Truy hồi là `2T(n/2)+Θ(1)`, số nút của cây là `Θ(n)`, nên thời gian là `Θ(n)`.

### Câu 2

Giải truy hồi `T(n)=3T(n/3)+Θ(n)` bằng cách tính chi phí mỗi mức.

**Gợi ý giải:** Mức `i` có `3^i` nút, mỗi nút tốn `Θ(n/3^i)`, nên tổng mức là `Θ(n)`. Có `Θ(log_3 n)` mức và `Θ(n)` chi phí lá, kết quả `Θ(n log n)`.

### Câu 3

Giải `T(n)=3T(n/2)+Θ(n)` bằng dạng Master lũy thừa.

**Gợi ý giải:** `a=3`, `b=2`, `k=1`, có `a>b^k`. Kết quả `Θ(n^{log_2 3})`. Không được thay `3T(n/2)` bằng `2T(n/2)` chỉ vì mỗi nhánh đều nhỏ đi một nửa.

### Câu 4

Một thuật toán chỉ gọi một nửa nhưng duyệt cả đoạn trước khi gọi. Độ phức tạp là gì?

**Gợi ý giải:** `T(n)=T(n/2)+Θ(n)`. Tổng `n+n/2+n/4+...` là `Θ(n)`. Thứ tự duyệt trước hay sau lời gọi không thay đổi tổng thời gian trong mô hình này.

### Câu 5

Tại sao có thể đơn giản hóa kích thước hai nửa của merge sort khi phân tích, nhưng không được coi mọi phân hoạch của quicksort là cân bằng?

**Gợi ý giải:** Hai đoạn merge sort có kích thước lệch nhiều nhất `1` theo cách chia bắt buộc trong mã. Phân hoạch quicksort phụ thuộc dữ liệu và cách chọn chốt, có thể tạo kích thước `0` và `n-1`. Đây là khác biệt về cấu trúc, không phải sai số làm tròn nhỏ.

### Câu 6

Nếu chỉ biết `T(n) ≤ 2T(n/2)+O(n)`, có luôn kết luận `T(n)=Θ(n log n)` không?

**Gợi ý giải:** Chưa đủ. Có thể suy ra cận trên `O(n log n)` với giả thiết cơ sở phù hợp, nhưng cận dưới cần lập luận riêng. Một thuật toán thật sự có phần việc hằng số mỗi nút có thể chỉ tốn `Θ(n)` và vẫn thỏa một bất đẳng thức trên như vậy.

### Câu 7

Hàm nhận toàn bộ vector dài `N` bằng giá trị và chỉ chia hai chỉ số biên cho tới đoạn đơn. Vì sao việc viết `f(m)=Θ(m)` có thể sai?

**Gợi ý giải:** Mỗi lời gọi vẫn sao chép vector dài `N`, không phải chỉ đoạn dài `m`. Với `Θ(N)` lời gọi, riêng sao chép đã tốn `Θ(N²)`. Cần mô tả chi phí bằng cả `m` và `N` hoặc sửa cách truyền dữ liệu.

### Câu 8

Một chương trình thực hiện tổng cộng `Θ(n log n)` thao tác ghi vào bộ đệm dùng chung. Có suy ra nó cần `Θ(n log n)` ô bộ nhớ không?

**Gợi ý giải:** Không. Một ô có thể được ghi lại nhiều lần. Mã merge sort dùng bộ đệm `n` phần tử, nên dung lượng là `Θ(n)` dù tổng số lần ghi qua mọi mức là `Θ(n log n)`.

## 17. Ca dữ liệu để tự kiểm tra ví dụ merge sort

| Mảng đầu vào | Kết quả cần có | Điều cần kiểm tra |
|---|---|---|
| Rỗng, `n=0` | Một dòng trống | Cơ sở đoạn rỗng |
| `[5]` | `[5]` | Cơ sở một phần tử |
| `[2,1]` | `[1,2]` | Trộn hai đoạn đơn |
| `[4,1,3,1,2]` | `[1,1,2,3,4]` | Kích thước lẻ và phần tử trùng |
| `[7,7,7,7]` | `[7,7,7,7]` | Nhiều giá trị bằng nhau |
| `[-3,0,-1,2]` | `[-3,-1,0,2]` | Số âm và số 0 |
| `[5,4,3,2,1]` | `[1,2,3,4,5]` | Thứ tự giảm dần |

Khi tự luyện, có thể thêm bộ đếm số lời gọi và tổng độ dài các đoạn được trộn để đối chiếu với cây đệ quy. Với `n` là lũy thừa của `2`, số lời gọi là `2n-1`, còn tổng độ dài qua các lần trộn là `n log_2 n` cho mã luôn chia tới đoạn đơn.

Các phép đếm này kiểm tra mô hình phân tích, không thay cho việc kiểm tra kết quả sắp xếp. Bài trình bày các kết quả để đối chiếu bằng lập luận; chưa có lần chạy chương trình, benchmark hay kết quả chấm tự động được khẳng định ở đây.