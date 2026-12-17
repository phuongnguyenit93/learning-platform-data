# Kiểm thử các trường hợp kích thước lẻ và khoảng rỗng

Một thuật toán chia để trị có thể chạy đúng trên mảng dài `8`, `16` hoặc `32` nhưng sai ngay khi độ dài là `3` hay `5`. Nó cũng có thể xử lý mọi đầu vào không rỗng nhưng lặp đệ quy vô hạn khi nhận đoạn `[0,0)`.

Các lỗi này thường nằm ở hợp đồng chỉ số, điều kiện dừng, cách chia hoặc phần xử lý còn dư khi kết hợp. Muốn tìm chúng có hệ thống, cần kiểm tra **cấu trúc của phép chia**, không chỉ thử vài giá trị ngẫu nhiên.

Bài học dùng thuật toán đếm nghịch thế bằng merge sort làm ví dụ xuyên suốt. Mục tiêu là xây dựng các ca nhỏ có lý do rõ ràng, biết kết quả mong đợi và phân biệt lỗi điều kiện biên với lỗi công thức đếm.

Các đoạn mã và đáp án dưới đây là tài liệu để tự triển khai, chạy và đối chiếu khi luyện tập; bài không khẳng định đã thực hiện các lần chạy đó.

## 1. Chốt hợp đồng của đoạn trước khi tạo ca kiểm thử

Một hàm nhận hai chỉ số `left`, `right` cần có ý nghĩa thống nhất. Hai quy ước thường gặp là:

| Nội dung | Đoạn nửa mở `[left,right)` | Đoạn đóng `[left,right]` |
|---|---|---|
| Phần tử thuộc đoạn | `left,...,right-1` | `left,...,right` |
| Độ dài khi không rỗng | `right-left` | `right-left+1` |
| Biểu diễn rỗng thường dùng | `left == right` | `left > right` |
| Một phần tử | `right-left == 1` | `left == right` |
| Hai nửa khi chia tại `mid` | `[left,mid)`, `[mid,right)` | `[left,mid]`, `[mid+1,right]` |

Trong bài này dùng đoạn nửa mở và hợp đồng:

\[
0\le left\le right\le n.
\]

Điểm `right` được phép bằng `n`, nhưng không được truy cập `a[right]`. Phần tử cuối của một đoạn không rỗng là `a[right-1]`.

Nếu hàm xử lý cả đoạn rỗng và đoạn một phần tử, điều kiện dừng phù hợp là:

```cpp
if (right - left <= 1) {
    return;
}
```

Hợp đồng vẫn yêu cầu `left ≤ right`. Việc biểu thức trên cũng đúng khi `right < left` không có nghĩa những chỉ số sai đó trở thành một đầu vào hợp lệ.

Không kết hợp điều kiện dừng của đoạn đóng với cách chia của đoạn nửa mở. Một thay đổi nhỏ về dấu hoặc đầu mút có thể làm một nhánh giữ nguyên kích thước.

## 2. Ba tính chất cấu trúc phải kiểm tra khi chia

Với đoạn có độ dài `m = right-left ≥ 2`, đặt:

```cpp
int mid = left + (right - left) / 2;
```

Hai đoạn con là `[left,mid)` và `[mid,right)`.

### 2.1. Phủ đủ đoạn cha

Hai đoạn con phải chứa mọi chỉ số của đoạn cha, không bỏ sót phần tử giữa hoặc phần tử cuối.

Độ dài phải thỏa:

\[
(mid-left)+(right-mid)=right-left.
\]

### 2.2. Không giao nhau

Chỉ số `mid` thuộc nửa phải, không thuộc nửa trái. Không phần tử nào được xử lý như một lá ở cả hai nhánh.

### 2.3. Cả hai đoạn con nhỏ hơn đoạn cha

Vì chỉ chia khi `m ≥ 2`:

\[
left<mid<right.
\]

Do đó cả hai lời gọi đều tiến gần tới trường hợp cơ sở. Đây là điều cần kiểm tra trước khi tìm lỗi ở công thức kết hợp.

Nếu nửa phải vẫn là `[left,right)` hoặc điểm giữa nằm ngoài đoạn, đệ quy có thể không dừng dù công thức đếm ở phần sau hoàn toàn đúng.

## 3. Kích thước lẻ khác kích thước chẵn ở đâu?

Với cách tính điểm giữa trên:

\[
\text{độ dài trái}=\lfloor m/2\rfloor,
\qquad
\text{độ dài phải}=\lceil m/2\rceil.
\]

Ví dụ:

| Độ dài cha | Độ dài trái | Độ dài phải |
|---:|---:|---:|
| 0 | Không chia | Không chia |
| 1 | Không chia | Không chia |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 4 | 2 | 2 |
| 5 | 2 | 3 |
| 7 | 3 | 4 |
| 9 | 4 | 5 |

Một lỗi điển hình là dành `m/2` phần tử cho cả hai nửa. Khi `m` lẻ, tổng hai nửa chỉ có `m-1` phần tử và làm mất một phần tử của đoạn cha.

### Cây chia của độ dài 5

```text
[0,5)
├── [0,2)
│   ├── [0,1)
│   └── [1,2)
└── [2,5)
    ├── [2,3)
    └── [3,5)
        ├── [3,4)
        └── [4,5)
```

Có đúng `5` lá một phần tử, mỗi chỉ số `0,1,2,3,4` xuất hiện một lần. Các nhánh không nhất thiết có cùng độ sâu.

Chỉ thử độ dài là lũy thừa của `2` làm nhiều lỗi mất phần tử dư không xuất hiện. Các kích thước ngay trước và sau lũy thừa của `2` thường tạo ra những đường chia khác đáng kiểm tra.

## 4. Khoảng rỗng có thể xuất hiện từ đâu?

### Đầu vào cho phép n = 0

Nếu đề cho mảng rỗng, lời gọi gốc có thể là `[0,0)`. Hàm phải dừng trước khi đọc phần tử hoặc tiếp tục chia.

Nếu đề quy định `n ≥ 1`, mảng rỗng không phải một ca đầu vào hợp lệ của đề. Tuy nhiên, vẫn cần xem hàm hỗ trợ có thể nhận đoạn rỗng trong quá trình xử lý hay không.

### Một tập con không nhận đối tượng nào

Trong chia theo miền giá trị, có thể mọi truy vấn đi sang nửa nhỏ, còn nửa lớn có tập truy vấn rỗng. Hàm xử lý tập rỗng phải kết thúc theo hợp đồng của nó.

### Kết quả lọc hoặc phần giao rỗng

Một bước lọc, lấy giao hai đoạn hay tìm phần tử thỏa điều kiện có thể không giữ lại đối tượng nào. Trường hợp này khác với dữ liệu hỏng.

### Cách chia chuẩn không nhất thiết tự sinh đoạn rỗng

Với phép chia cân bằng `[left,mid)`, `[mid,right)` và điều kiện dừng `right-left ≤ 1`, một đoạn cha không rỗng sẽ không sinh con rỗng.

Vì vậy, nên kiểm tra riêng hai vấn đề:

- Có xử lý đúng các nhánh không đều khi độ dài lẻ không?
- Có xử lý đúng một lời gọi rỗng khi hợp đồng cho phép không?

Không suy rằng đã thử nhiều kích thước lẻ thì chắc chắn đã kiểm tra đoạn rỗng.

## 5. Ví dụ xuyên suốt: đếm nghịch thế

Cho mảng `a` có `n` phần tử. Một nghịch thế là một cặp chỉ số:

\[
i<j\quad\text{và}\quad a_i>a_j.
\]

Hãy đếm số nghịch thế.

Giới hạn:

- `0 ≤ n ≤ 200000`.
- `-10^9 ≤ a_i ≤ 10^9`.
- Các phần tử bằng nhau không tạo nghịch thế.
- Với mảng rỗng hoặc một phần tử, đáp án bằng `0`.

### Đầu vào và đầu ra

Dòng đầu chứa `n`; tiếp theo là `n` giá trị. In số nghịch thế trên một dòng.

```text
Input
5
3 1 2 5 4

Output
3
```

Ba cặp giá trị tạo nghịch thế là `3 > 1`, `3 > 2` và `5 > 4`, với thứ tự vị trí như trong đầu vào.

Đầu vào rỗng theo nghĩa của đề này được ghi bằng:

```text
Input
0

Output
0
```

Chương trình không cần đọc một giá trị mảng nào sau số `0`.

## 6. Hợp đồng của hàm đệ quy trong ví dụ

Hàm `countInversions(a, buffer, left, right)` nhận một đoạn nửa mở hợp lệ và phải làm đồng thời hai việc:

1. Trả số nghịch thế của đoạn **trước khi hàm thay đổi nó**.
2. Sắp xếp không giảm đoạn đó để chuẩn bị cho bước trộn ở cha.

Ngoài ra:

- Không thay đổi các phần tử ngoài `[left,right)`.
- Không thêm hoặc làm mất phần tử trong đoạn.
- Không thay đổi kích thước mảng.
- Chỉ dùng các vị trí hợp lệ của mảng đệm.

Với đoạn rỗng, trả `0` và không truy cập phần tử. Với đoạn một phần tử, cũng trả `0` vì không có cặp chỉ số `i<j`.

Chỉ kiểm tra giá trị trả về là chưa đủ. Một hàm có thể trả đúng ở một ca nhỏ nhưng làm hỏng thứ tự hoặc mất phần tử, khiến lời gọi cha đếm sai ở ca lớn hơn.

### Công thức đếm khi trộn

Sau khi hai nửa đã tăng dần, dùng chỉ số `i` ở nửa trái và `j` ở nửa phải.

- Nếu `a[i] ≤ a[j]`, lấy phần tử trái; không phát sinh nghịch thế chéo từ phần tử phải đang xét với `a[i]`.
- Nếu `a[i] > a[j]`, mọi phần tử trái từ `i` đến `mid-1` đều lớn hơn `a[j]`. Cộng `mid-i` nghịch thế rồi lấy phần tử phải.

Không dùng `mid-i-1`. Khoảng `[i,mid)` có đúng `mid-i` phần tử.

Sau vòng còn đủ hai nửa, phải sao chép hết phần còn lại của **cả hai** nửa. Kích thước lẻ và các thứ tự giá trị khác nhau giúp hai trường hợp còn dư lần lượt xuất hiện.

## 7. Mã C++17 dùng làm đối tượng kiểm thử

```cpp
#include <iostream>
#include <vector>
using namespace std;

long long countInversions(vector<long long>& a,
                          vector<long long>& buffer,
                          int left,
                          int right) {
    if (right - left <= 1) {
        return 0;
    }

    int mid = left + (right - left) / 2;

    long long answer = countInversions(a, buffer, left, mid);
    answer += countInversions(a, buffer, mid, right);

    int i = left;
    int j = mid;
    int k = left;

    while (i < mid && j < right) {
        if (a[i] <= a[j]) {
            buffer[k++] = a[i++];
        } else {
            answer += mid - i;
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

    return answer;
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

    cout << countInversions(a, buffer, 0, n) << '\n';
    return 0;
}
```

Trong mã này, mảng đệm được tạo với **kích thước** `n`, không chỉ dự trữ sức chứa. Nếu chỉ gọi `reserve(n)` trên một vector rỗng rồi ghi `buffer[k]`, các chỉ số vẫn nằm ngoài kích thước hợp lệ của vector.

Số nghịch thế lớn nhất là:

\[
\frac{n(n-1)}2.
\]

Với `n=200000`, giá trị này bằng `19999900000`, cần `long long`. Khi tự tính công thức trong mã kiểm tra, dùng phép nhân kiểu đủ lớn, chẳng hạn `1LL * n * (n - 1) / 2`.

Thời gian là `O(n log n)` với `n ≥ 2`, bộ nhớ phụ là `O(n)` cho bộ đệm cùng `O(log n)` ngăn xếp. Với `n=0` hoặc `n=1`, hàm đệ quy dừng ngay.

## 8. Lần theo một ca lẻ nhỏ nhất có ý nghĩa

Xét `[2,3,1]`, độ dài `3`. Kết quả mong đợi là `2` vì có hai nghịch thế: `2 > 1` và `3 > 1`.

### Bước chia

```text
[0,3), chứa 2 3 1
├── [0,1), chứa 2
└── [1,3), chứa 3 1
    ├── [1,2), chứa 3
    └── [2,3), chứa 1
```

### Bước ghép nửa phải

Nửa phải trộn `[3]` và `[1]`:

- `3 > 1`, cộng `1` nghịch thế.
- Lấy `1`, rồi sao chép phần tử trái còn lại là `3`.
- Nửa phải trở thành `[1,3]`.

### Bước ghép ở gốc

Trộn `[2]` và `[1,3]`:

- `2 > 1`, cộng `mid-i = 1` nghịch thế chéo.
- Sau đó lấy `2`.
- Nửa trái đã hết, cần sao chép `3` còn lại của nửa phải.

Tổng là `0 + 1 + 1 = 2`, mảng cuối thành `[1,2,3]`.

Ca này đồng thời kiểm tra:

- Hai nửa có độ dài khác nhau.
- Lời gọi con có `left` khác `0`.
- Có phần dư nửa trái ở một bước trộn.
- Có phần dư nửa phải ở bước trộn khác.
- Có nghịch thế nội bộ và nghịch thế chéo.

Một ca được chọn có chủ đích có thể kiểm tra nhiều ranh giới hơn nhiều ca ngẫu nhiên cùng một cấu trúc đơn giản.

## 9. Bộ ca nền theo kích thước

Trước hết, dùng các mảng giảm nghiêm ngặt để có đáp án đóng dạng `n(n-1)/2`.

| n | Một mảng đại diện | Số nghịch thế |
|---:|---|---:|
| 0 | `[]` | 0 |
| 1 | `[1]` | 0 |
| 2 | `[2,1]` | 1 |
| 3 | `[3,2,1]` | 3 |
| 4 | `[4,3,2,1]` | 6 |
| 5 | `[5,4,3,2,1]` | 10 |
| 7 | `[7,6,5,4,3,2,1]` | 21 |
| 8 | `[8,7,6,5,4,3,2,1]` | 28 |
| 9 | `[9,8,7,6,5,4,3,2,1]` | 36 |

Các nhóm kích thước đáng kiểm tra gồm:

- `0,1,2,3` để kiểm tra dừng và lần chia đầu tiên.
- `4,5` để so sánh chia đều với chia lẻ ở nhiều mức.
- `2^t-1`, `2^t`, `2^t+1` với các giá trị vẫn nằm trong giới hạn đề.
- Kích thước lớn nhất hợp lệ và một kích thước lẻ gần đó.

Với giới hạn `200000`, có thể dùng `199999` và `200000`. Các bộ ba quanh `131072` cũng nằm trong miền hợp lệ. Không cần dùng một kích thước vượt giới hạn rồi xem đó là bằng chứng lời giải sai trên đề gốc.

Kích thước quyết định hình dạng cây; thứ tự giá trị quyết định đường đi trong bước trộn. Cần thay đổi cả hai, không chỉ tăng `n`.

## 10. Bộ ca theo nội dung và phần dư

Mỗi hàng sau là một trường hợp độc lập.

| Mảng | Số nghịch thế | Mục đích |
|---|---:|---|
| `[1,2,3]` | 0 | Nửa trái có thể hết trước, phải chép nửa phải |
| `[3,2,1]` | 3 | Nửa phải có thể hết trước, phải chép nửa trái |
| `[2,3,1]` | 2 | Hai kiểu dư ở các mức khác nhau |
| `[2,2]` | 0 | Phần tử bằng nhau không tạo nghịch thế |
| `[7,7,7,7,7]` | 0 | Độ dài lẻ và toàn giá trị bằng nhau |
| `[1,2,3,4,0]` | 4 | Phần tử cuối lẻ tạo mọi nghịch thế |
| `[5,1,2,3,4]` | 4 | Phần tử đầu lớn hơn mọi phần tử sau |
| `[1,2,0,3,4]` | 2 | Giá trị nhỏ nằm ở ranh giới chia của n=5 |
| `[-1,-3,-2]` | 2 | Số âm, thứ tự không trùng giá trị tuyệt đối |
| `[3,1,2,5,4]` | 3 | Ví dụ đầy đủ |

Ca `[1,2,3,4,0]` hữu ích cho lỗi bỏ phần tử cuối khi chia lẻ. Nếu chỉ thử mảng tăng dần, bỏ mất phần tử cuối vẫn có thể để đáp án nghịch thế bằng `0`, dù mảng kết quả đã sai.

Tương tự, toàn phần tử bằng nhau dễ làm một lỗi sao chép bị che khuất. Cần kiểm tra cả mảng không giảm với nhiều giá trị khác nhau và mảng có phần tử nhỏ hoặc lớn nằm riêng ở đầu, giữa, cuối.

## 11. Kiểm tra khoảng con và phần bên ngoài

Chỉ gọi hàm với `[0,n)` có thể bỏ sót lỗi tính điểm giữa mà quên cộng `left`.

Ví dụ sai:

```cpp
int mid = (right - left) / 2;
```

Công thức này tình cờ cho điểm giữa đúng khi `left=0`. Nhưng với `[2,5)`, nó cho `mid=1`, nằm ngoài đoạn.

Một ca kiểm tra hàm hỗ trợ có thể dùng:

```text
Mảng ban đầu: [99, 4, 1, 3, 88]
Đoạn xử lý:  [1,4)
```

Đoạn cần xử lý chứa `[4,1,3]`, có `2` nghịch thế. Sau lời gọi:

```text
Giá trị trả về: 2
Mảng:           [99, 1, 3, 4, 88]
```

Hai phần tử ngoài đoạn là `99` và `88` phải giữ nguyên. Bộ đệm có thể dùng chỉ số gốc, nhưng không được chép dữ liệu sang các vị trí ngoài phạm vi.

### Các đoạn rỗng cần thử trực tiếp

Với một mảng độ dài `n`, các đoạn sau đều rỗng và hợp lệ theo hợp đồng nửa mở:

- `[0,0)`.
- `[t,t)` với `0 < t < n`.
- `[n,n)`.

Mọi trường hợp phải trả `0` và giữ nguyên mảng. Đoạn `[n,n)` đặc biệt hữu ích để phát hiện việc đọc `a[left]` trước khi kiểm tra rỗng.

Nếu mảng rỗng, chỉ có `[0,0)` là đoạn hợp lệ. Không tạo các chỉ số bên trong một mảng không có phần tử.

## 12. Các lỗi cụ thể và ca nhỏ làm lộ lỗi

### 12.1. Điều kiện dừng chỉ nhận độ dài 1

```cpp
if (right - left == 1) {
    return 0;
}
```

Đoạn `[0,0)` không dừng. Điểm giữa vẫn là `0`, lời gọi con có thể tiếp tục nhận chính đoạn rỗng đó.

**Ca đánh vào lỗi:** `n=0` khi đề cho phép, hoặc một lời gọi hỗ trợ rỗng hợp lệ.

### 12.2. Dùng điều kiện dừng của đoạn đóng cho đoạn nửa mở

```cpp
if (left >= right) {
    return 0;
}
```

Với đoạn nửa mở một phần tử `[0,1)`, điều kiện chưa đúng. Điểm giữa bằng `0`, nửa phải `[0,1)` giữ nguyên, dẫn tới đệ quy không giảm.

**Ca đánh vào lỗi:** `n=1`.

### 12.3. Bỏ chỉ số mid

Chia thành `[left,mid)` và `[mid+1,right)` làm mất phần tử tại `mid`.

**Ca đánh vào lỗi:** độ dài `2` hoặc `3`, kết hợp kiểm tra số lá và kiểm tra đa tập phần tử sau xử lý. Không chỉ nhìn đáp án cuối.

### 12.4. Cho cả hai nửa cùng độ dài m/2

Một phần tử bị bỏ khi `m` lẻ.

**Ca đánh vào lỗi:** `[1,2,0]` hoặc `[1,2,3,4,0]`. Phần tử dư phải có ảnh hưởng rõ tới đáp án.

### 12.5. Quên chép một nửa còn dư

Nếu chỉ có vòng chép dư bên trái, một lần trộn mà bên trái hết trước có thể để lại dữ liệu cũ hoặc chưa được ghi trong bộ đệm.

**Ca đánh vào lỗi:** thử riêng mảng tăng và mảng giảm, rồi kiểm tra cả mảng đã sắp xếp. Một đáp án nhỏ tình cờ đúng không đủ chứng minh kết hợp đúng.

### 12.6. Đếm cả phần tử bằng nhau

Nếu nhánh lấy bên trái dùng `<` thay vì `<=` nhưng nhánh còn lại vẫn cộng `mid-i`, các giá trị bằng nhau có thể bị tính thành nghịch thế.

**Ca đánh vào lỗi:** `[2,2]`, đáp án phải là `0`.

### 12.7. Thiếu một phần tử trong công thức đếm chéo

Dùng `mid-i-1` thay cho `mid-i` sẽ bỏ sót ngay trường hợp chỉ còn một phần tử bên trái.

**Ca đánh vào lỗi:** `[2,1]`, đáp án phải là `1`.

### 12.8. Trừ 1 khỏi kích thước không dấu của vector rỗng

`vector::size()` dùng kiểu không dấu. Biểu thức `a.size()-1` khi vector rỗng bị tràn theo số học không dấu, không tự tạo ra một chỉ số âm hợp lý.

Lời gọi theo đoạn nửa mở `(0,n)` tránh phải biểu diễn “phần tử cuối” của mảng rỗng. Nếu dùng đoạn đóng, phải thiết kế rõ kiểu chỉ số và cách biểu diễn khoảng rỗng, không chỉ đổi một dấu ngoặc.

### 12.9. Truy cập trước khi kiểm tra cơ sở

Đọc `a[left]`, `a[right-1]`, `front()` hoặc `back()` trước khi kiểm tra rỗng có thể gây truy cập không hợp lệ.

**Ca đánh vào lỗi:** một lời gọi rỗng và các đoạn một phần tử ở cuối mảng. Điều kiện dừng phải đứng trước mọi thao tác cần phần tử tồn tại.

## 13. Bộ đối chiếu nhỏ độc lập

Một cách tính nghịch thế dễ kiểm tra là duyệt mọi cặp chỉ số:

```cpp
long long bruteForce(const vector<long long>& a) {
    long long answer = 0;
    int n = static_cast<int>(a.size());
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            if (a[i] > a[j]) {
                ++answer;
            }
        }
    }
    return answer;
}
```

Hàm này tốn `O(n²)`, chỉ phù hợp làm đối chiếu trên dữ liệu nhỏ. Với mảng rỗng hoặc một phần tử, các vòng lặp không tạo cặp nào và trả `0`.

Một quy trình kiểm thử dự kiến:

```text
giữ bản gốc original
expected = bruteForce(original)
working = bản sao của original
actual = countInversions(working, buffer, 0, n)

kiểm tra actual == expected
kiểm tra working có độ dài n
kiểm tra working không giảm
kiểm tra working có cùng đa tập phần tử với original
```

**Tính đáp án đối chiếu trước khi mảng bị sắp xếp hoặc giữ một bản gốc riêng.** Nếu gọi vét cạn trên mảng đã bị thuật toán sắp xếp, kết quả đối chiếu luôn bằng `0` và không còn phản ánh dữ liệu ban đầu.

Với kiểm thử toàn diện nhỏ, có thể liệt kê các mảng độ dài từ `0` tới `7` trên một tập giá trị nhỏ như `{-1,0,1}`. Cách này tạo cả độ dài lẻ, khoảng rỗng, giá trị bằng nhau và nhiều thứ tự khác nhau.

Sau đó mới bổ sung dữ liệu ngẫu nhiên nhỏ. Dữ liệu ngẫu nhiên không thay thế các ca có chủ đích: nếu giá trị sinh ra quá rộng, xác suất gặp nhiều phần tử bằng nhau có thể thấp.

Các bước trên là một thiết kế bộ đối chiếu để người học tự thực hiện, không phải báo cáo đã chạy kiểm thử trong bài.

## 14. Kiểm tra bằng tính chất khi chưa có đáp án sẵn

Ngoài đối chiếu vét cạn, có thể dùng những quan hệ chắc chắn của bài toán.

### 14.1. Giới hạn đáp án

Với đoạn dài `m`:

\[
0\le answer\le\frac{m(m-1)}2.
\]

Đây là điều kiện cần, không phải đủ. Một kết quả sai vẫn có thể nằm trong khoảng này.

### 14.2. Sắp xếp không làm thay đổi đa tập

Mảng sau xử lý phải có đúng số lần xuất hiện của từng giá trị ban đầu. Kiểm tra tổng các phần tử thôi chưa đủ: hai đa tập khác nhau có thể có cùng tổng.

Với bộ đối chiếu nhỏ, có thể sắp một bản sao bằng cách độc lập rồi so toàn bộ dãy, hoặc đếm tần suất.

### 14.3. Chạy lại trên mảng đã sắp xếp phải cho 0

Sau lời gọi đúng, mảng không giảm. Đếm nghịch thế trên mảng đó phải trả `0` và giữ nguyên thứ tự không giảm.

Tính chất này giúp phát hiện một số lỗi đếm dấu bằng, nhưng không kiểm tra được mọi lỗi của lần chạy đầu.

### 14.4. Thêm cùng một hằng số bảo toàn số nghịch thế

Nếu cộng cùng một hằng số vào mọi phần tử mà vẫn giữ chúng trong miền số hợp lệ, các quan hệ `>` không đổi. Đáp án phải giữ nguyên.

Một ánh xạ tăng nghiêm ngặt cũng bảo toàn thứ tự và dấu bằng theo các giá trị được dùng, nên có thể tạo các ca tương đương về nghịch thế.

### 14.5. Thêm phần tử lớn nhất ở cuối không tạo cặp mới

Nếu thêm một giá trị không nhỏ hơn mọi phần tử đang có vào cuối mảng, không xuất hiện nghịch thế mới. Đáp án phải giữ nguyên.

Cách biến đổi này đặc biệt hữu ích khi chuyển độ dài chẵn thành lẻ mà vẫn biết ngay đáp án.

### 14.6. Đảo ngược mảng có các phần tử phân biệt

Nếu mọi phần tử khác nhau:

\[
inv(a)+inv(reverse(a))=\frac{n(n-1)}2.
\]

Mỗi cặp vị trí với hai giá trị khác nhau tạo nghịch thế ở đúng một trong hai thứ tự ngược nhau. Điều kiện phân biệt là cần thiết cho công thức này; các cặp bằng nhau không tạo nghịch thế ở cả hai chiều.

Không dùng một tính chất ngoài giả thiết của nó làm chuẩn kiểm tra rồi kết luận thuật toán sai.

## 15. Theo dõi cấu trúc đệ quy khi gỡ lỗi

Trên các ca rất nhỏ, có thể ghi lại:

```text
left, right, mid
độ dài đoạn trái, độ dài đoạn phải
đáp án trái, đáp án phải, nghịch thế chéo
đoạn sau khi trộn
```

Một số điều kiện có thể đặt trong bản kiểm tra:

```cpp
assert(0 <= left && left <= right);
assert(right <= static_cast<int>(a.size()));
```

Sau khi đã loại cơ sở và tính `mid`:

```cpp
assert(left < mid && mid < right);
```

Các lệnh này cần header `<cassert>` nếu tự thêm vào chương trình. Chúng giúp phát hiện vi phạm hợp đồng, không thay thế ca kiểm tra và chứng minh thuật toán.

### Đếm số lời gọi

Với mã chia hai nửa cho tới đoạn một phần tử, nếu bộ đếm tăng ngay khi vào hàm:

- `n=0`: có đúng một lời gọi gốc rỗng.
- `n≥1`: có `n` lá, `n-1` nút trong, tổng `2n-1` lời gọi.

Công thức đúng cả khi `n` lẻ vì mỗi nút trong vẫn có đúng hai con không rỗng. Nếu ghi nhận quá nhiều lời gọi hoặc cùng một đoạn xuất hiện lặp vô hạn trên một đường, hãy kiểm tra điều kiện dừng và kích thước con.

### Đếm độ phủ của lá

Trên dữ liệu nhỏ, có thể đánh dấu chỉ số mỗi khi tới lá một phần tử. Mỗi chỉ số trong đoạn gốc phải được đánh dấu đúng một lần.

Cách này phát hiện trực tiếp việc bỏ `mid`, chồng lấn hai nửa hoặc làm mất phần tử dư. Với đoạn gốc rỗng, không có lá một phần tử nào.

Chỉ bật ghi vết chi tiết cho dữ liệu nhỏ. In thông tin ở mọi nút trên dữ liệu lớn có thể làm phép đo thời gian bị chi phối bởi ghi log và thay đổi biểu hiện của chương trình khi nộp.

## 16. Thu nhỏ một ca sai như thế nào?

Khi bộ đối chiếu tìm thấy một mảng sai, giữ cả đầu vào, đáp án mong đợi, đáp án thực tế và mảng sau xử lý. Sau đó thử giảm ca trong khi vẫn giữ được sai khác.

Một thứ tự giảm hữu ích:

1. Bỏ bớt phần tử để đưa độ dài về gần `3`, `2`, `1` hoặc `0` nếu hợp đồng cho phép.
2. Giảm số giá trị phân biệt nhưng giữ quan hệ lớn, nhỏ và bằng gây lỗi.
3. Di chuyển phần tử có vai trò quyết định về đầu, điểm giữa hoặc cuối để xem lỗi phụ thuộc vị trí nào.
4. Nếu lỗi ở hàm đoạn con, giữ một vài phần tử bên ngoài làm mốc phát hiện ghi vượt phạm vi.
5. Ghi lại các đoạn được gọi cho tới lần đầu bất biến bị phá.

Ví dụ, một ca sai dài `101` có thể thu thành `[1,2,0]` nếu nguyên nhân là bỏ phần tử cuối ở độ dài lẻ. Một ca có nhiều giá trị lớn có thể thu thành `[2,2]` nếu nguyên nhân là đếm cả dấu bằng.

Không bắt buộc mọi ca sai đều giảm được về độ dài nhỏ nhất. Mục đích là tìm cấu trúc gây lỗi, không chỉ tìm một mảng ngắn bất kỳ.

Khi nhận kết quả từ hệ thống chấm, hãy dùng ca nhỏ để xác định hành vi:

| Biểu hiện | Hướng kiểm tra trước |
|---|---|
| RE hoặc không dừng ngay ở `n=0` | Cơ sở đoạn rỗng, truy cập trước kiểm tra |
| RE hoặc lặp ở `n=1` | Trộn quy ước đoạn đóng với nửa mở |
| Chỉ sai ở độ dài lẻ | Phần tử dư, biên nửa phải, độ phủ hai nửa |
| Sai khi đoạn bắt đầu khác 0 | Tính `mid`, chỉ số bộ đệm, phạm vi sao chép |
| Sai trên giá trị bằng nhau | Dấu so sánh trong đếm chéo |
| Đáp án nhỏ đúng nhưng ca lớn sai | Mảng sau lời gọi con bị hỏng, kiểu số hoặc lỗi chỉ lộ sâu |

Bảng chỉ gợi hướng điều tra. Một verdict không xác định duy nhất nguyên nhân; cần lần theo hợp đồng và trạng thái để kết luận.

## 17. Câu hỏi tự kiểm tra

### Câu 1: Vì sao thử n = 8 và n = 16 chưa đủ cho cách chia đôi?

**Trả lời:** Mọi mức trước lá đều chia đều, nên không kiểm tra việc một nửa có thêm một phần tử. Các ca `3`, `5`, `7`, `9` và quanh lũy thừa của `2` tạo những nhánh không đều có thể làm lộ lỗi.

### Câu 2: Đoạn [n,n) có hợp lệ không và có được đọc a[n] không?

**Trả lời:** Đoạn đó rỗng và hợp lệ theo hợp đồng `0 ≤ left ≤ right ≤ n`. Nó không chứa phần tử nào, nên không được đọc `a[n]`. Hàm phải dừng trước mọi truy cập cần phần tử tồn tại.

### Câu 3: Vì sao base case right-left == 1 chưa đủ?

**Trả lời:** Nó không nhận đoạn độ dài `0`. Nếu đoạn rỗng là đầu vào hợp lệ của hàm, việc tiếp tục chia có thể sinh lại chính đoạn đó và không dừng.

### Câu 4: Có cần kiểm tra mảng sau khi hàm đã trả đúng số nghịch thế không?

**Trả lời:** Có. Hàm còn có hợp đồng sắp xếp đoạn và giữ nguyên đa tập phần tử. Lời gọi cha dựa vào hai nửa đã sắp xếp để đếm chéo. Một ca nhỏ có đáp án đúng tình cờ vẫn có thể để lại dữ liệu sai cho cha.

### Câu 5: Vì sao ca [1,2,3,4,0] hữu ích hơn chỉ dùng mảng tăng khi kiểm tra phần tử dư?

**Trả lời:** Phần tử cuối tạo bốn nghịch thế. Nếu nó bị bỏ khỏi quá trình xử lý, ảnh hưởng tới đáp án rất rõ. Với mảng tăng, bỏ một phần tử vẫn có thể để số nghịch thế bằng `0`, nên phải kiểm tra thêm đa tập và thứ tự kết quả.

### Câu 6: Có thể dùng a.size()-1 làm đầu mút cuối cho mọi mảng không?

**Trả lời:** Không nếu chưa xử lý mảng rỗng và kiểu không dấu. Với vector rỗng, phép trừ không tạo ra một chỉ số `-1` an toàn. Cách dùng đoạn nửa mở `[0,n)` giữ được biểu diễn rỗng `[0,0)` mà không cần trừ `1`.

### Câu 7: Trước khi chạy vét cạn để so sánh, cần giữ lại gì?

**Trả lời:** Cần giữ mảng gốc. Thuật toán đếm bằng merge sort thay đổi mảng thành dãy không giảm; nếu lấy mảng đã thay đổi làm đầu vào cho vét cạn, bạn không còn tính đáp án của bài toán ban đầu.

### Câu 8: Đoạn rỗng có luôn trả 0 trong mọi bài chia để trị không?

**Trả lời:** Không. Giá trị cho đoạn rỗng phụ thuộc bài toán và phép kết hợp. Tổng và số nghịch thế dùng `0`; một bài tìm phần tử nhỏ nhất trên đoạn rỗng có thể không có đáp án hợp lệ và cần một cách biểu diễn riêng. Không chọn `0` chỉ vì muốn hàm có giá trị trả về.