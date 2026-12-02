# Mảng và truy cập phần tử theo chỉ số

## 1. Mảng là gì và vì sao xuất hiện ở khắp nơi?

Giả sử một nền tảng học tập lưu điểm của 5 lần làm bài:

~~~text
Vị trí (index)     0    1    2    3    4
Điểm (value)      80   65   90   75   95
~~~

Nếu muốn lấy điểm lần thứ ba, ta không cần tìm lần lượt từ đầu. Chỉ cần biết vị trí của phần tử và truy cập theo **chỉ số**: `scores[2]` có giá trị 90 trong một ngôn ngữ đánh chỉ số từ 0.

**Mảng (array)** là cấu trúc dữ liệu lưu một dãy phần tử theo những vị trí có thứ tự. Mỗi vị trí có một **chỉ số (index)**; chỉ số giúp xác định phần tử cần đọc hoặc cập nhật. Với mô hình mảng thông thường trên bộ nhớ truy cập ngẫu nhiên, việc đọc/ghi một phần tử theo chỉ số hợp lệ có chi phí **O(1)** theo số phần tử, bởi không cần duyệt qua những phần tử đứng trước nó.

Đây là một trong những cấu trúc dữ liệu nền tảng nhất trong khoa học máy tính. Mảng xuất hiện trong:

- Danh sách điểm, thời lượng bài học và tiến độ học viên.
- Mảng các số để sắp xếp, tìm kiếm, tính tổng và thống kê.
- Bộ đệm nhận/gửi dữ liệu của hệ điều hành và mạng.
- Bộ nhớ ảnh, âm thanh, bảng số liệu và vector trong tính toán khoa học.
- Phần bên trong của các cấu trúc dữ liệu khác như **stack**, **heap**, **hash table** và **dynamic array**.

Bài học thuộc chương **Cấu trúc dữ liệu** của module nền tảng khoa học máy tính: ta kết nối cách biểu diễn thông tin, thuật toán, phân tích độ phức tạp và việc chương trình thật truy cập RAM, CPU cache cũng như dữ liệu trong ứng dụng.

**Sau bài này, người học có thể** xác định chỉ số hợp lệ, giải thích công thức địa chỉ, phân tích độ phức tạp đọc/ghi/chèn/xóa, phân biệt mảng cố định và động, xử lý mảng 2 chiều, tìm lỗi vượt chỉ số và chọn cách duyệt dữ liệu phù hợp.

### 1.1. “Mảng” có nhiều biểu diễn trong ngôn ngữ lập trình

Cần phân biệt **mô hình trừu tượng** với **cách cài đặt**:

- Trong C, mảng kiểu `int a[5]` có 5 phần tử `int` được lưu liên tiếp trong bộ nhớ theo biểu diễn của C.
- Trong Python, `list` là một **dãy động có thể thay đổi**, thường được cài bằng một mảng liên tiếp các **tham chiếu đến đối tượng**, không nhất thiết lưu trực tiếp các đối tượng số nguyên ở các ô liên tiếp.
- Trong Java, mảng kiểu `int[]` có độ dài cố định, các phần tử được truy cập theo chỉ số và JVM kiểm tra giới hạn.
- Một mảng số chuyên dụng, ví dụ dạng *typed array*, lưu phần tử với kiểu và kích thước cụ thể, gần với mô hình bộ nhớ liên tiếp.

Vì thế câu “mọi mảng đều chứa trực tiếp các giá trị có cùng kích thước nằm liền nhau” chỉ đúng với **một số cách biểu diễn**, không phải mọi cấu trúc có cú pháp `a[i]`.

## 2. Chỉ số: vị trí của phần tử, không phải giá trị của nó

Với mảng gồm `n` phần tử đánh số từ 0:

\[
a=[a_0,a_1,\ldots,a_{n-1}].
\]

**Miền chỉ số hợp lệ** là:

\[
0\le i<n.
\]

Trong ví dụ:

~~~text
a = [12, 7, 20, 7]
     |   |   |  |
i =  0   1   2  3
~~~

- `a[0]` là **12**, phần tử đầu tiên.
- `a[1]` là **7**, phần tử thứ hai.
- `a[3]` là **7**, phần tử cuối cùng.
- `a[4]` **không tồn tại** khi `n=4`.
- Giá trị 7 xuất hiện ở **hai chỉ số** khác nhau: 1 và 3.

**Chỉ số** là vị trí trong dãy, còn **giá trị** là dữ liệu được lưu tại vị trí đó. Hai khái niệm không được đánh đồng.

### 2.1. Vì sao nhiều ngôn ngữ dùng chỉ số 0?

Trong mô hình lưu liên tiếp, phần tử đầu có độ lệch (*offset*) bằng 0 so với địa chỉ đầu mảng. Phần tử thứ `i` cách đầu mảng đúng `i` phần tử, nên chỉ số bắt đầu từ 0 phù hợp trực tiếp với cách tính độ lệch.

Có ngôn ngữ và API cho phép chỉ số bắt đầu từ 1 hoặc từ một cận khác. Do đó **chỉ số 0 là quy ước rất phổ biến chứ không phải quy luật bắt buộc của mọi ngôn ngữ**.

### 2.2. Độ dài và chỉ số cuối cùng

Với `n>0`, chỉ số cuối cùng là `n−1`. Với mảng rỗng `n=0`, **không có chỉ số hợp lệ nào**.

| Độ dài n | Các chỉ số hợp lệ | Chỉ số cuối |
| ---: | --- | --- |
| 0 | Không có | Không tồn tại |
| 1 | 0 | 0 |
| 3 | 0, 1, 2 | 2 |
| 5 | 0, 1, 2, 3, 4 | 4 |

Lỗi *off-by-one* phổ biến là dùng `i≤n` trong vòng lặp cần truy cập `a[i]`, khiến lần cuối cố đọc `a[n]`, nằm ngoài mảng.

## 3. Vì sao truy cập theo chỉ số có thể là O(1)?

Hãy xét một mảng **đồng nhất** có các phần tử cùng độ rộng `w` byte, lưu liên tiếp, bắt đầu tại địa chỉ bộ nhớ `B`.

Địa chỉ phần tử thứ `i` được tính:

\[
\operatorname{addr}(a[i])=B+i\cdot w.
\]

Ví dụ minh họa, giả sử `B=1000`, mỗi phần tử rộng 4 byte:

| Chỉ số i | Địa chỉ giả định | Giá trị |
| ---: | ---: | ---: |
| 0 | 1000 | 12 |
| 1 | 1004 | 7 |
| 2 | 1008 | 20 |
| 3 | 1012 | 7 |

Để truy cập phần tử thứ 3 theo cách đếm thông thường, tức `i=2`, ta tính `1000+2×4=1008`. Không cần lần lượt đọc các ô 1000, 1004 trước khi tìm đến 1008.

### 3.1. “O(1)” chính xác đang nói gì?

Trong mô hình RAM cơ bản, việc:

1. Tính `B+i×w`.
2. Đọc hoặc ghi một ô nhớ chứa một phần tử có kích thước cố định.

được xem là số lượng thao tác hằng số, **không tăng theo n**. Vì vậy:

\[
T_{\text{access}}(n)=O(1).
\]

Cần giữ đúng phạm vi kết luận:

- Đây là **chi phí truy cập một vị trí hợp lệ**, không phải chi phí **tìm vị trí của một giá trị**.
- CPU thực có cache, bộ nhớ ảo, page fault và các khác biệt độ trễ, nên O(1) không có nghĩa **mọi lần đọc mất đúng số nanosecond như nhau**.
- Nếu phần tử là một đối tượng lớn hoặc một tham chiếu tới dữ liệu phức tạp, **đọc/ghi sâu vào đối tượng** có thể có chi phí khác.
- Một phép gán phần tử có thể kích hoạt thêm thao tác runtime trong ngôn ngữ quản lý bộ nhớ; phân tích O(1) thông thường nói về thao tác truy cập vị trí trong mô hình dãy.

### 3.2. Phân biệt truy cập và tìm kiếm

Cho:

~~~text
a = [12, 7, 20, 7]
~~~

- **Truy cập chỉ số 2:** biết sẵn vị trí, đọc ngay `a[2]` → 20, **O(1)**.
- **Tìm giá trị 20:** phải xác định giá trị ấy ở đâu; trên mảng chưa sắp xếp, duyệt tuyến tính có trường hợp xấu nhất **O(n)**.
- **Tìm giá trị 7:** có thể tìm thấy đầu tiên ở chỉ số 1, nhưng để biết **mọi** vị trí xuất hiện có thể vẫn cần duyệt toàn bộ.
- **Tìm kiếm nhị phân:** nếu mảng **đã sắp xếp** và thỏa điều kiện so sánh, có thể xác định vị trí trong **O(log n)** phép so sánh.

Cấu trúc mảng giúp truy cập ngẫu nhiên; nó **không tự động biến mọi dạng tìm kiếm thành O(1)**.

## 4. Thao tác đọc và ghi: giá trị, vị trí và tính biến đổi được

Với một mảng có thể thay đổi, ta có hai thao tác cơ bản:

\[
\operatorname{get}(a,i)\longrightarrow a[i],
\]

\[
\operatorname{set}(a,i,v):\ a[i]\leftarrow v.
\]

Giả sử mảng `a=[8,6,9]`. Lệnh gán `a[1]=10` biến mảng thành `[8,10,9]`. **Số phần tử không đổi**, chỉ giá trị tại vị trí 1 thay đổi.

Ngược lại, **chèn một phần tử mới** vào vị trí 1 làm độ dài tăng; các phần tử phía sau thường phải dịch vị trí. Hai thao tác này có **chi phí khác nhau**.

### 4.1. Ví dụ bằng Python

~~~python
scores = [80, 65, 90, 75, 95]

print(scores[0])    # 80
print(scores[2])    # 90
print(len(scores))  # 5

scores[1] = 70
print(scores)       # [80, 70, 90, 75, 95]
~~~

Nếu truy cập ngoài giới hạn dương:

~~~python
scores = [80, 65, 90]
# print(scores[3])  # IndexError
~~~

Python còn hỗ trợ **chỉ số âm**:

~~~python
scores = [80, 65, 90]
print(scores[-1])  # 90, phần tử cuối
print(scores[-2])  # 65
~~~

Đây là **ngữ nghĩa riêng của dãy trong Python**: chỉ số `−1` nói đến phần tử cuối. Không được đem quy tắc này áp dụng cho mảng C; chỉ số âm khi dùng phép truy cập mảng thô có thể dẫn tới hành vi không xác định.

### 4.2. Kiểm tra chỉ số hợp lệ trước khi truy cập

Một API Python có thể cố ý chỉ chấp nhận **chỉ số không âm**, ngay cả khi `list` mặc định cho phép chỉ số âm:

~~~python
def lay_theo_vi_tri(a: list[int], i: int) -> int:
    if not isinstance(i, int) or isinstance(i, bool):
        raise TypeError("Chi so phai la so nguyen")
    if not (0 <= i < len(a)):
        raise IndexError("Chi so nam ngoai [0, len(a))")
    return a[i]


print(lay_theo_vi_tri([5, 8, 13], 1))  # 8
~~~

Điều quan trọng là **hợp đồng của hàm**: nếu yêu cầu chỉ số theo thứ tự từ đầu, có thể loại chỉ số âm; nếu muốn giống Python, có thể hỗ trợ chúng nhưng phải đặc tả rõ.

### 4.3. Mảng trong C và kích thước phần tử

~~~c
#include <stdio.h>

int main(void) {
    int a[4] = {12, 7, 20, 7};

    printf("%d\n", a[0]);  /* 12 */
    printf("%d\n", a[2]);  /* 20 */

    a[1] = 10;
    printf("%d\n", a[1]);  /* 10 */

    size_t n = sizeof(a) / sizeof(a[0]);
    printf("%zu\n", n);    /* 4 */

    return 0;
}
~~~

Trong ngữ cảnh này, `sizeof(a)/sizeof(a[0])` cho số phần tử vì `a` là **mảng thực sự tại phạm vi khai báo**, không phải tham số con trỏ của hàm.

Trong C, biểu thức `a[i]` tương đương về ý nghĩa truy cập với `*(a+i)` khi chỉ số hợp lệ; nhưng **truy cập ngoài giới hạn** là **hành vi không xác định (undefined behavior)**. Máy có thể không báo lỗi, có thể đọc dữ liệu sai hoặc gặp sự cố; **không được dựa vào việc chương trình “vẫn chạy” để coi là đúng**.

### 4.4. Độ dài không tự đi cùng con trỏ trong C

~~~c
int sum_array(const int *a, size_t n) {
    int total = 0;
    for (size_t i = 0; i < n; ++i) {
        total += a[i];
    }
    return total;
}
~~~

Hàm cần nhận `n` riêng vì tham số `const int *a` không chứa số phần tử. Trong ví dụ này còn phải bảo đảm:

- `a` trỏ tới vùng chứa ít nhất `n` phần tử `int` hợp lệ.
- Tổng không vượt miền `int` nếu muốn tránh tràn số nguyên có dấu.
- Không có truy cập cạnh tranh bất hợp lệ làm dữ liệu thay đổi trong lúc duyệt.

Mảng không tự động bảo đảm những điều kiện ấy chỉ vì cú pháp `a[i]` ngắn gọn.

## 5. Duyệt mảng: cách đi từ một phần tử tới toàn bộ dãy

Mặc dù lấy `a[i]` là O(1), **xử lý mọi phần tử** thường cần O(n) thao tác.

### 5.1. Vòng lặp từ 0 tới n−1

~~~python
a = [12, 7, 20, 7]
n = len(a)

for i in range(n):
    print(i, a[i])
~~~

`range(n)` sinh các chỉ số `0,1,\ldots,n−1`, đúng với miền hợp lệ. Mỗi vòng thực hiện một thao tác đọc theo chỉ số nên tổng thời gian:

\[
T(n)=c\cdot n+O(1)=O(n).
\]

Một biến thể tự viết:

~~~python
i = 0
while i < len(a):
    print(a[i])
    i += 1
~~~

Điều kiện **`i<len(a)`** là thiết yếu. Nếu viết `i<=len(a)`, vòng cuối cố đọc `a[n]` và gây `IndexError`.

### 5.2. Duyệt trực tiếp giá trị và duyệt kèm chỉ số

Nếu không cần vị trí, vòng lặp trực tiếp thường rõ hơn:

~~~python
for value in a:
    print(value)
~~~

Nếu cần cả vị trí và giá trị:

~~~python
for i, value in enumerate(a):
    print(f"Vi tri {i}: {value}")
~~~

Không phải lúc nào cũng cần viết `range(len(a))`. Hãy chọn cách duyệt phản ánh đúng **đặc tả**: cần giá trị, cần chỉ số, hay cần cập nhật mảng tại chỗ.

### 5.3. Bất biến khi tính tổng

~~~python
def sum_ints(a: list[int]) -> int:
    total = 0
    i = 0
    while i < len(a):
        total += a[i]
        i += 1
    return total
~~~

Với mảng hữu hạn không bị sửa trong lúc chạy, bất biến ở đầu mỗi vòng:

\[
0\le i\le n
\quad\land\quad
total=\sum_{j=0}^{i-1}a[j].
\]

- Ban đầu `i=0`, tổng rỗng bằng 0.
- Mỗi vòng thêm `a[i]` rồi tăng `i` nên bất biến tiếp tục đúng.
- Khi vòng dừng, `i=n`, suy ra `total=\sum_{j=0}^{n-1}a[j]`.
- Đại lượng `n-i` là số nguyên không âm, giảm mỗi bước nên vòng lặp kết thúc.

Đây là cầu nối giữa **truy cập mảng**, **tư duy bất biến** và **chứng minh đúng đắn của chương trình**.

### 5.4. Truy cập nhiều lần không đồng nghĩa cùng một độ phức tạp

~~~python
a = [1, 2, 3, 4]
for i in range(len(a)):
    print(a[i])       # O(n) lần đọc tổng cộng
~~~

Còn:

~~~python
a = [1, 2, 3, 4]
for i in range(len(a)):
    for j in range(len(a)):
        print(a[i], a[j])  # O(n^2) cặp chỉ số
~~~

Mỗi lần `a[i]` hay `a[j]` là O(1), nhưng **số lần** truy cập có thể là `n` hoặc `n^2`. Phân tích độ phức tạp phải đếm toàn bộ các thao tác thực hiện, không chỉ chi phí của từng dòng.

## 6. Mảng liên tiếp và tính cục bộ của bộ nhớ

Một lợi thế lớn của mảng phần tử cố định lưu liên tiếp là **tính cục bộ theo không gian (spatial locality)**.

CPU thường tải dữ liệu theo **cache line**, không lấy từng byte độc lập. Khi truy cập các phần tử liên tiếp, nhiều phần tử nằm gần nhau có thể được tải sẵn hoặc dùng chung dữ liệu đã có trong cache.

### 6.1. Vì sao duyệt tuần tự thường nhanh?

Giả sử mỗi phần tử 4 byte và một cache line chứa 64 byte. Theo mô hình lý tưởng, một dòng cache có thể chứa khoảng:

\[
64/4=16
\]

phần tử liên tiếp, nếu chúng được căn chỉnh phù hợp. Duyệt `a[0],a[1],\ldots` có thể tận dụng dữ liệu đã được đưa vào cache và cơ chế **prefetch**.

Ngược lại, duyệt theo các chỉ số rải rác trên một mảng rất lớn có thể gây nhiều lần cache miss hơn.

Đây là lý do mảng và vector thường phù hợp với xử lý số lượng lớn dữ liệu, ngay cả khi một cấu trúc khác cũng có độ phức tạp lý thuyết tuyến tính.

### 6.2. Những giới hạn của nhận xét về cache

- Cache line có kích thước tùy kiến trúc.
- Python `list` thường liên tiếp các **tham chiếu**, nhưng đối tượng mà tham chiếu trỏ tới có thể nằm ở nhiều vị trí bộ nhớ khác nhau.
- Cấu trúc của đối tượng, branch prediction, bộ cấp phát, bộ nhớ ảo và nhiều yếu tố khác có thể ảnh hưởng hiệu năng.
- Nếu thao tác với mỗi phần tử là một phép tính rất tốn kém, lợi ích của truy cập liên tiếp có thể không chi phối tổng thời gian.

**Big-O** và **hiệu năng bộ nhớ thực** là hai góc nhìn bổ sung: cần cả hai khi thiết kế ứng dụng hiệu quả.

## 7. Mảng cố định và mảng động: độ dài khác dung lượng

### 7.1. Mảng độ dài cố định

Một **mảng cố định** thường có số phần tử được xác định khi tạo và không tự tăng thêm vị trí. Ví dụ, `int a[4]` trong C có đúng bốn phần tử trong phạm vi tồn tại của đối tượng. Nếu muốn lưu thêm, chương trình cần một vùng chứa lớn hơn hoặc cấu trúc khác.

### 7.2. Mảng động (dynamic array)

**Mảng động** có thể hỗ trợ thêm/xóa phần tử trong quá trình chạy. Hai đại lượng cần phân biệt:

- **length / size:** số phần tử đang có ý nghĩa trong dãy.
- **capacity:** số vị trí phần tử mà vùng lưu trữ đã cấp phát có thể chứa **trước khi phải cấp phát lại**.

Ví dụ minh họa:

~~~text
length = 3
capacity = 6

Đã dùng:      [A][B][C]
Chưa dùng:              [_][_][_]
               0  1  2  3  4  5
~~~

Vùng chưa dùng không phải là phần tử hợp lệ để truy cập như phần tử của dãy: `a[4]` vẫn **ngoài phạm vi length** dù capacity còn chỗ.

Python `list`, C++ `std::vector` và nhiều dạng danh sách động dùng chiến lược cấp thêm dung lượng để giảm số lần cấp phát khi `append`. Chiến lược tăng dung lượng cụ thể là **chi tiết cài đặt/runtime**, không được mặc định mọi ngôn ngữ luôn nhân đôi chính xác.

### 7.3. Khi dung lượng đã đầy

Giả sử vùng hiện tại có capacity 4 và đang chứa 4 phần tử. Khi thêm phần tử thứ 5, cài đặt mảng động có thể:

1. Cấp phát một vùng mới đủ lớn hơn.
2. Chép hoặc di chuyển các phần tử/tham chiếu cũ sang vùng mới.
3. Thêm phần tử mới.
4. Giải phóng vùng cũ khi phù hợp.

Vì vậy **một lần append riêng lẻ** có thể tốn `O(n)` khi phải sao chép `n` phần tử. Tuy nhiên nhiều lần append liên tục có thể có **chi phí khấu hao O(1) mỗi lần**, nếu chiến lược tăng dung lượng tuân các giả định phù hợp.

### 7.4. Chi phí khấu hao (amortized) với tăng dung lượng hình học

Xét mô hình đơn giản: capacity ban đầu 1, và mỗi khi đầy thì **nhân đôi capacity**.

Trong quá trình thêm `n` phần tử, các lần tăng dung lượng có thể sao chép:

\[
1+2+4+\cdots+2^k<2n
\]

phần tử cũ, nếu `2^k` là dung lượng cũ lớn nhất trước thời điểm có `n` phần tử.

Ngoài các thao tác sao chép, có `n` thao tác ghi phần tử mới. Tổng công việc trong mô hình:

\[
O(n)+O(n)=O(n).
\]

Vì vậy `n` lần append có **tổng O(n)**, tương ứng **O(1) khấu hao trên mỗi append**.

**“Khấu hao O(1)” không có nghĩa mỗi append đều O(1) trường hợp xấu nhất.** Một append kích hoạt mở rộng vẫn có thể phải di chuyển nhiều dữ liệu. Khấu hao là bảo đảm về **tổng chi phí trên một chuỗi thao tác**, không phải phân phối xác suất của thời gian chạy từng thao tác.

### 7.5. Mảng động không miễn phí

Mảng động có thể dùng dung lượng dự phòng chưa sử dụng, làm tăng mức chiếm RAM. Khi vùng lưu trữ phải cấp phát lại, địa chỉ các ô có thể thay đổi; con trỏ/iterator/tham chiếu tới vị trí lưu trữ cần tuân thủ quy tắc hiệu lực của ngôn ngữ và container.

Ví dụ, trong C++ `std::vector`, việc cấp phát lại có thể làm **mất hiệu lực iterator và tham chiếu** đến phần tử trước đó. Trong Python, `list` chứa tham chiếu đến các đối tượng, nên một tham chiếu Python tới **chính đối tượng** không có cùng ý nghĩa với một con trỏ C++ tới ô bên trong vector.

## 8. Đọc, tìm, chèn, xóa: bảng độ phức tạp thao tác

Đối với mảng phần tử có kích thước cố định, lưu liên tiếp, hoặc mảng động có khả năng truy cập ngẫu nhiên, những chi phí thường gặp là:

| Thao tác | Chi phí điển hình | Lý do |
| --- | --- | --- |
| Đọc phần tử `a[i]` khi `i` hợp lệ | **O(1)** | Tính độ lệch hoặc lấy ô tham chiếu trực tiếp |
| Gán `a[i]=x` | **O(1)** ở mức vị trí | Không cần dịch các phần tử khác |
| Lấy độ dài đã được lưu | **O(1)** | Container thường duy trì trường `length` |
| Duyệt toàn bộ `n` phần tử | **O(n)** | Phải xem từng phần tử |
| Tìm giá trị trong mảng chưa sắp xếp | **O(n)** trường hợp xấu | Có thể phải xem hết |
| Tìm kiếm nhị phân trong mảng đã sắp xếp | **O(log n)** | Mỗi bước loại khoảng một nửa |
| Thêm cuối mảng động còn capacity | **O(1)** ở mức lưu trữ | Ghi thêm vào vị trí cuối |
| Thêm cuối mảng động cần cấp phát lại | **O(n)** cho lần đó | Di chuyển/sao chép vùng chứa |
| Thêm cuối mảng động tăng dung lượng hình học | **O(1) khấu hao** | Tổng chi phí mở rộng trải trên nhiều lần thêm |
| Chèn ở đầu hoặc giữa mảng có thứ tự | **O(n)** trường hợp xấu | Dịch các phần tử về sau |
| Xóa ở đầu hoặc giữa và giữ thứ tự | **O(n)** trường hợp xấu | Dồn các phần tử còn lại |
| Xóa phần tử cuối mảng động | **O(1)** theo thao tác thông thường | Thường giảm độ dài; chính sách giảm capacity tùy container |
| Sao chép `n` phần tử sang mảng mới | **O(n)** | Cần ghi lại từng phần tử/tham chiếu |

Bảng áp dụng trong mô hình thông thường và các giả định về lưu trữ, dữ liệu và phép toán cơ bản. Có cấu trúc cung cấp thao tác khác, ví dụ **bộ đệm vòng (circular buffer)** hỗ trợ thao tác đầu/cuối hiệu quả hơn hoặc **mảng không giữ thứ tự** cho phép xóa bằng cách thay phần tử cuối.

### 8.1. Vì sao chèn vào giữa tốn O(n)?

~~~text
Trước chèn: [A][B][C][D]    length = 4
Chèn X ở vị trí 1

Dịch D từ 3 -> 4
Dịch C từ 2 -> 3
Dịch B từ 1 -> 2
Ghi X vào vị trí 1

Sau chèn: [A][X][B][C][D]  length = 5
~~~

Cần dịch 3 phần tử. Tổng quát chèn ở chỉ số `i` của mảng độ dài `n` cần dịch `n−i` phần tử nếu giữ nguyên thứ tự.

Trường hợp xấu nhất `i=0` phải dịch `n` phần tử, do đó:

\[
T(n)=\Theta(n).
\]

Chèn **không chỉ là một lần gán**: lệnh `a[i]=x` thay một phần tử, còn `insert(i,x)` tạo thêm vị trí.

### 8.2. Vì sao xóa ở giữa cũng tốn O(n)?

~~~text
[A][B][C][D][E]
      ^
     xóa C

[A][B][D][E]
~~~

Nếu giữ thứ tự, D và E phải được dời trái một vị trí. Xóa tại `i` cần dời `n−i−1` phần tử.

Nếu không cần giữ thứ tự, có thể đưa phần tử cuối tới vị trí cần xóa rồi bỏ phần tử cuối. Cách này có thể đạt O(1) ở mức thao tác nhưng **thay đổi thứ tự**, nên chỉ phù hợp khi thứ tự không thuộc đặc tả.

### 8.3. Code Python minh họa

~~~python
a = [10, 20, 30, 40]

a.insert(1, 15)
print(a)           # [10, 15, 20, 30, 40]

del a[2]
print(a)           # [10, 15, 30, 40]

a.append(50)
print(a)           # [10, 15, 30, 40, 50]

last = a.pop()
print(last)        # 50
~~~

`append` là thao tác của **Python list dạng mảng động**, không phải thuộc tính tự động của mảng cố định trong C.

## 9. Xóa không giữ thứ tự: một tối ưu có điều kiện

Giả sử quản lý một tập công việc đang hoạt động. Không cần lưu thứ tự xuất hiện, chỉ cần danh sách để duyệt. Muốn xóa phần tử tại chỉ số `i`, ta có thể ghi đè bằng phần tử cuối rồi bỏ phần tử cuối:

~~~python
def xoa_khong_giu_thu_tu(a: list[int], i: int) -> int:
    if not (0 <= i < len(a)):
        raise IndexError("Chi so khong hop le")
    removed = a[i]
    a[i] = a[-1]
    a.pop()
    return removed


jobs = [10, 20, 30, 40, 50]
print(xoa_khong_giu_thu_tu(jobs, 1))  # 20
print(jobs)                         # [10, 50, 30, 40]
~~~

Trong mô hình `list` thông thường, thao tác này gồm một số hằng phép truy cập và một lần `pop` ở cuối, nên có chi phí **O(1) khấu hao** nếu bỏ qua chi phí xử lý đối tượng đặc biệt.

Nhưng nó **không hợp lệ** nếu chỉ số đại diện vị trí ổn định của một người dùng, dữ liệu phải giữ thứ tự thời gian, hoặc cấu trúc khác đang lưu chỉ số từng phần tử mà không cập nhật khi hoán đổi.

**Tối ưu thuật toán luôn phụ thuộc vào điều kiện nghiệp vụ.**

## 10. Truy cập theo lát cắt (slice): không phải truy cập một phần tử

Trong Python:

~~~python
a = [2, 4, 6, 8, 10]

print(a[2])      # 6
print(a[1:4])    # [4, 6, 8]
print(a[:3])     # [2, 4, 6]
print(a[::2])    # [2, 6, 10]
print(a[::-1])   # [10, 8, 6, 4, 2]
~~~

Với `start:stop`, lát cắt lấy từ `start` tới **trước** `stop`. Cú pháp `[lo:hi]` tương ứng ký hiệu khoảng nửa mở `[lo,hi)`.

**Độ phức tạp:** trong Python `list`, `a[lo:hi]` tạo **list mới** chứa các tham chiếu được sao chép; nếu có `k` phần tử được lấy thì tốn **O(k)** thời gian và O(k) vùng lưu tham chiếu. Nó không chỉ tính một địa chỉ rồi trả về “một mảng con miễn phí”.

Một số thư viện cung cấp **view**: lát cắt có thể tham chiếu cùng vùng dữ liệu gốc, không sao chép lúc tạo. Khi sửa view hoặc đổi kích thước dữ liệu nền, phải tuân hợp đồng của thư viện.

### 10.1. Sao chép nông và chia sẻ đối tượng

~~~python
a = [[1], [2]]
b = a[:]       # list mới, nhưng phần tử bên trong được chia sẻ

b[0].append(9)
print(a)       # [[1, 9], [2]]
print(b)       # [[1, 9], [2]]
~~~

`a` và `b` là hai list khác nhau, nhưng `a[0]` và `b[0]` tham chiếu **cùng một list con**. “Sao chép mảng” không nhất thiết là **sao chép sâu** toàn bộ đối tượng.

## 11. Mảng nhiều chiều: chỉ số kép và cách trải phẳng bộ nhớ

Mảng không nhất thiết chỉ có một chiều. Một bảng `R` hàng và `C` cột có thể biểu diễn:

\[
A[i][j],\quad 0\le i<R,\quad 0\le j<C.
\]

Ví dụ bảng điểm ba người học cho bốn bài:

~~~text
        Bài 0  Bài 1  Bài 2  Bài 3
Học 0      8      7      9      6
Học 1      5      8      8      7
Học 2      9      9     10      8
~~~

`A[1][2]` là 8.

### 11.1. Lưu theo hàng (row-major)

Với mảng 2 chiều **hình chữ nhật**, lưu liên tiếp theo từng hàng, mỗi phần tử rộng `w` byte và địa chỉ đầu `B`:

\[
\operatorname{addr}(A[i][j])
=B+(i\cdot C+j)\cdot w.
\]

Trong bảng 3×4, phần tử `A[1][2]` có độ lệch phần tử `1×4+2=6`, tương ứng phần tử thứ 6 từ 0 trong vùng phẳng.

### 11.2. Lưu theo cột (column-major)

Một số ngôn ngữ/thư viện lưu theo cột:

\[
\operatorname{offset}(A[i][j])=j\cdot R+i.
\]

Không được dùng công thức row-major cho vùng lưu column-major. Thư viện mảng số còn có thể cung cấp **stride**, view, vùng không liên tiếp hoặc transpose không sao chép.

### 11.3. Python list-of-lists

~~~python
grades = [
    [8, 7, 9, 6],
    [5, 8, 8, 7],
    [9, 9, 10, 8],
]
print(grades[1][2])  # 8

for row in grades:
    for score in row:
        print(score)
~~~

Đây là **list chứa các list con**; các hàng không bắt buộc cùng độ dài hay nằm liên tiếp trong RAM. Vì vậy công thức địa chỉ row-major **không trực tiếp mô tả bộ nhớ vật lý** của Python list-of-lists.

### 11.4. Lỗi nhân bản hàng bằng tham chiếu

~~~python
rows, cols = 3, 4
bad = [[0] * cols] * rows

bad[0][0] = 9
print(bad)
# [[9, 0, 0, 0], [9, 0, 0, 0], [9, 0, 0, 0]]
~~~

Nguyên nhân: phép nhân list ngoài lặp lại **tham chiếu tới cùng list con**, không tạo các hàng độc lập.

Cách đúng:

~~~python
rows, cols = 3, 4
good = [[0] * cols for _ in range(rows)]
good[0][0] = 9
print(good)
# [[9, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
~~~

### 11.5. Mảng phẳng cho bảng 2 chiều

~~~python
rows, cols = 3, 4
flat = [0] * (rows * cols)

def index(i: int, j: int) -> int:
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Vi tri ngoai bang")
    return i * cols + j

flat[index(1, 2)] = 8
print(flat[index(1, 2)])  # 8
~~~

Với dữ liệu số chuyên dụng, mảng phẳng hoặc typed array có thể giảm chi phí đối tượng và cải thiện tính cục bộ, tùy kiểu dữ liệu và runtime.

### 11.6. Duyệt theo thứ tự bộ nhớ

Nếu mảng lưu row-major, duyệt từng cột **trong một hàng** thường tận dụng cache tốt hơn duyệt theo cột trên ma trận lớn.

~~~text
Row-major:
  (0,0), (0,1), ..., (0,C-1),
  (1,0), (1,1), ...

Column scan:
  (0,0), (1,0), ..., (R-1,0),
  (0,1), (1,1), ...
~~~

Cả hai đều có thời gian tiệm cận **O(RC)**, nhưng số lần cache miss có thể khác.

## 12. Mảng C: layout, con trỏ và giới hạn

C giúp hình dung truy cập theo địa chỉ, nhưng cũng cho thấy nguy cơ khi không kiểm soát chỉ số.

~~~c
#include <stdio.h>

int main(void) {
    int a[3] = {4, 8, 12};

    for (size_t i = 0; i < 3; ++i) {
        printf("%d\n", a[i]);
    }

    return 0;
}
~~~

Ba phần tử `int` được lưu liên tiếp trong đối tượng mảng. Cú pháp `a[i]` có ngữ nghĩa truy cập như `*(a+i)` khi i hợp lệ.

### 12.1. One-past-the-end không phải phần tử hợp lệ

Với `int a[3]`:

- `&a[0]`, `&a[1]`, `&a[2]` là các vị trí phần tử.
- `a+3` là con trỏ **one-past-the-end** hợp lệ trong ngữ cảnh thích hợp.
- `*(a+3)` hay `a[3]` là truy cập ngoài mảng, **undefined behavior**.

`a[-1]` cũng không mang ngữ nghĩa “lấy phần tử cuối” như Python.

### 12.2. Kích thước phần tử và tràn số

Trong C, `sizeof(int)` phụ thuộc nền tảng, không bắt buộc bằng 4 byte. Công thức địa chỉ dùng `sizeof(T)` cho phần tử kiểu `T`.

Với một hàm nhận `pointer` và `length` từ dữ liệu không tin cậy, cần kiểm tra cả độ dài vùng đệm và phép tính kích thước cấp phát như `count*sizeof(T)` có nguy cơ **tràn số nguyên** hay không. Một phép tính tràn có thể dẫn đến cấp phát vùng thiếu dung lượng rồi truy cập ngoài giới hạn.

## 13. Chuỗi, byte và mảng ký tự: một chỉ số có thể mang nhiều ý nghĩa

Trong ứng dụng thực tế, dữ liệu không phải lúc nào cũng là số nguyên kích thước cố định. Cần phân biệt:

- **Byte:** đơn vị dữ liệu thô trong bộ đệm.
- **Phần tử mảng:** giá trị mà API dùng làm đơn vị chỉ số.
- **Code point Unicode và grapheme cluster:** các cách nhìn khác nhau về văn bản.

Một chuỗi Unicode mã hóa UTF-8 có thể dùng số byte **khác nhau cho mỗi code point**. Vì vậy không thể dùng công thức `B+i×w` với một `w` cố định để truy cập code point thứ `i` trong chuỗi UTF-8 thuần.

~~~python
s = "Aé😊"
print(len(s))              # 3 code point
b = s.encode("utf-8")
print(len(b))              # 7 byte
print(b[0])                # 65, giá trị byte đầu
~~~

`len(s)` trong Python đếm số code point, **không nhất thiết** bằng số ký tự hiển thị mà người dùng nhận thấy. `len(b)` đếm byte và `b[i]` lấy giá trị byte tại vị trí thứ `i`.

**Lỗi thường gặp:** nhầm vị trí byte trong dữ liệu truyền mạng với vị trí ký tự trong văn bản. Nếu một giao thức gửi độ dài tính bằng byte, không thể tùy tiện dùng số code point làm số byte của bộ đệm.

## 14. Khi nào mảng phù hợp hơn cấu trúc dữ liệu khác?

| Nhu cầu | Mảng / mảng động | Lựa chọn thay thế |
| --- | --- | --- |
| Đọc phần tử thứ `i` nhiều lần | **O(1)** theo vị trí | Linked list thường cần đi theo liên kết, O(n) |
| Duyệt khối dữ liệu lớn | Tính cục bộ thường tốt | Linked list có overhead con trỏ và locality khác |
| Chèn nhiều lần ở đầu | Dịch phần tử, thường O(n) | Deque hoặc linked list có thao tác đầu phù hợp |
| Thêm cuối lặp lại | O(1) khấu hao với mảng động | Linked list thêm cuối O(1) nếu giữ tail |
| Tìm theo khóa bất kỳ | Duyệt O(n) nếu chưa sắp | Hash table tìm kiếm trung bình O(1) trong giả định phù hợp |
| Dữ liệu cần giữ thứ tự sắp | Tìm nhị phân O(log n), cập nhật giữa O(n) | Cây tìm kiếm cân bằng có thể cập nhật O(log n) |
| Lấy phần tử ưu tiên liên tục | Nếu không có cấu trúc bổ sung, tìm min O(n) | Heap lấy min O(1), cập nhật O(log n) |
| Hàng đợi FIFO dài | `pop(0)` của Python list thường O(n) | Deque hoặc circular buffer |
| Lưu đồ thị thưa | Mảng chứa danh sách kề rất phù hợp | Ma trận kề có thể tốn `O(V^2)` bộ nhớ |

Thứ tự phần tử, vị trí ổn định, tốc độ chèn/xóa, chi phí bộ nhớ và kiểu truy vấn đều ảnh hưởng lựa chọn. Không nên tối ưu riêng một thao tác mà bỏ qua các thao tác quan trọng khác.

### 14.1. Stack trên mảng động

Stack tuân theo **LIFO (Last In, First Out)**: phần tử thêm sau lấy ra trước.

~~~python
stack = []
stack.append("A")
stack.append("B")
print(stack[-1])    # B
print(stack.pop())  # B
print(stack.pop())  # A
~~~

### 14.2. Queue không nên dùng xóa đầu Python list liên tục

Queue tuân theo **FIFO (First In, First Out)**:

~~~python
queue = [1, 2, 3, 4]
first = queue.pop(0)
~~~

`pop(0)` thường phải dồn các phần tử còn lại, tốn O(n). Dùng `collections.deque` cho thao tác đầu/cuối:

~~~python
from collections import deque

queue = deque([1, 2, 3])
queue.append(4)
print(queue.popleft())  # 1
~~~

**Circular buffer** cũng có thể dùng mảng cố định và chỉ số `head`, `tail` di chuyển theo modulo capacity để tránh dồn toàn bộ phần tử. Phải xác định rõ điều kiện **đầy/rỗng** và cách xử lý ghi đè.

## 15. Kiểu dữ liệu, khả năng thay đổi và tham chiếu phần tử

### 15.1. List thay đổi được, tuple không cho gán lại vị trí

~~~python
a = [1, 2, 3]
a[0] = 9             # hợp lệ: list mutable

b = (1, 2, 3)
# b[0] = 9           # TypeError: tuple immutable
~~~

Cả `list` và `tuple` trong Python hỗ trợ truy cập chỉ số O(1) trong mô hình thông dụng, nhưng `tuple` không cho gán lại phần tử. Nếu một tuple chứa một đối tượng có thể thay đổi như list con, **đối tượng con** vẫn có thể thay đổi.

### 15.2. Gán phần tử không nhất thiết sao chép đối tượng

~~~python
item = {"name": "An", "score": 8}
a = [item]
b = [item]

a[0]["score"] = 10
print(b[0]["score"])  # 10
~~~

Hai mảng chứa **tham chiếu tới cùng một đối tượng**. Một thao tác sửa đối tượng thông qua mảng thứ nhất có thể được quan sát qua mảng thứ hai.

Khi hệ thống cần bản chụp dữ liệu độc lập, phải thiết kế **sao chép nông/sâu hoặc bất biến dữ liệu** cho phù hợp; chỉ tạo list mới chưa đủ bảo đảm độc lập hoàn toàn.

## 16. Tìm kiếm nhị phân: tận dụng mảng truy cập ngẫu nhiên

Truy cập phần tử `a[mid]` trong O(1) là một thành phần quan trọng của **tìm kiếm nhị phân (binary search)** trên mảng **đã sắp xếp**.

### 16.1. Đề bài lower bound

Cho mảng `a` gồm `n` số nguyên đã sắp xếp **không giảm**. Tìm **chỉ số nhỏ nhất `p`** sao cho `a[p]≥x`. Nếu không có, trả `p=n`.

Ví dụ:

~~~text
a     = [1, 3, 3, 3, 7, 9]
index =  0  1  2  3  4  5

lower_bound(a, 3) = 1
lower_bound(a, 4) = 4
lower_bound(a, 10) = 6
~~~

Đây là bài toán về **vị trí chèn** để duy trì thứ tự, chưa chắc đầu ra là chỉ số một phần tử bằng `x`.

### 16.2. Cài đặt

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


print(lower_bound([1, 3, 3, 3, 7, 9], 3))   # 1
print(lower_bound([1, 3, 3, 3, 7, 9], 4))   # 4
print(lower_bound([1, 3, 3, 3, 7, 9], 10))  # 6
~~~

### 16.3. Bất biến để chứng minh đúng

Ở đầu mỗi vòng:

\[
0\le lo\le hi\le n,
\]

\[
\forall i<lo:\ a[i]<x,
\]

\[
\forall i\ge hi,\ i<n:\ a[i]\ge x.
\]

Nghĩa là mọi phần tử **trước lo** đã biết nhỏ hơn `x`, mọi phần tử **từ hi trở đi** đã biết lớn hơn hoặc bằng `x`.

- **Khởi tạo:** `lo=0, hi=n`; hai vùng được phân loại rỗng.
- **Nhánh `a[mid]<x`:** vì mảng không giảm, mọi phần tử tới `mid` đều nhỏ hơn `x`, nên `lo=mid+1` giữ bất biến.
- **Nhánh `a[mid]≥x`:** vì mảng không giảm, mọi phần tử từ `mid` trở đi đều không nhỏ hơn `x`, nên `hi=mid` giữ bất biến.
- **Kết thúc:** `lo=hi`; từ bất biến, đó là chỉ số đầu tiên có `a[i]≥x` hoặc `n` nếu không có.
- **Tiến triển:** độ dài `hi−lo` là số nguyên không âm và giảm nghiêm ngặt qua mỗi vòng.

Vì khoảng ứng viên gần như chia đôi sau mỗi lần, số lần lặp là **O(log n)**, mỗi lần dùng truy cập chỉ số O(1). Bộ nhớ phụ của đoạn code chỉ O(1).

### 16.4. Nếu mảng chưa sắp xếp

Tìm kiếm nhị phân **không hợp lệ** khi dữ liệu chưa sắp, vì không thể suy ra từ `a[mid]<x` rằng mọi phần tử bên trái cũng nhỏ hơn `x`. Khi ấy phải:

- Duyệt tuyến tính, hoặc
- Sắp xếp trước `O(n log n)` rồi thực hiện nhiều truy vấn nhị phân, hoặc
- Dùng cấu trúc dữ liệu khác phù hợp với kiểu truy vấn.

Việc trả lời **một truy vấn** và **hàng triệu truy vấn** có thể dẫn tới quyết định thiết kế khác nhau do chi phí tiền xử lý.

## 17. Prefix sum: biến nhiều truy vấn tổng đoạn thành truy cập O(1)

Giả sử có dãy số nguyên `a` và cần trả lời nhiều câu hỏi: “Tổng các phần tử từ chỉ số `l` đến `r−1` là bao nhiêu?”

Nếu mỗi lần duyệt từ `l` đến `r−1`, một truy vấn có thể cần `O(n)` thời gian. Ta có thể **tiền xử lý mảng tổng tiền tố (prefix sum)**:

\[
pref[0]=0,
\]

\[
pref[i+1]=pref[i]+a[i],\qquad 0\le i<n.
\]

Khi đó:

\[
\sum_{i=l}^{r-1}a[i]=pref[r]-pref[l],
\quad 0\le l\le r\le n.
\]

### 17.1. Ví dụ cụ thể

~~~text
a index:     0   1   2   3
a value:     2   5  -1   4

pref index:  0   1   2   3   4
pref value:  0   2   7   6  10
~~~

Tổng đoạn `[1,4)` là:

\[
pref[4]-pref[1]=10-2=8.
\]

Kiểm tra trực tiếp: `5+(-1)+4=8`.

~~~python
def tao_prefix_sum(a: list[int]) -> list[int]:
    pref = [0] * (len(a) + 1)
    for i in range(len(a)):
        pref[i + 1] = pref[i] + a[i]
    return pref


def tong_doan(pref: list[int], left: int, right: int) -> int:
    n = len(pref) - 1
    if not (0 <= left <= right <= n):
        raise IndexError("Doan ngoai mien hop le")
    return pref[right] - pref[left]


a = [2, 5, -1, 4]
pref = tao_prefix_sum(a)
print(pref)                     # [0, 2, 7, 6, 10]
print(tong_doan(pref, 1, 4))    # 8
~~~

### 17.2. Độ phức tạp và đánh đổi

- Xây `pref`: **O(n)** thời gian, **O(n)** bộ nhớ.
- Mỗi truy vấn tổng đoạn sau tiền xử lý: **O(1)** thao tác số học.
- Nếu cập nhật `a[i]`, nhiều giá trị `pref` phía sau có thể thay đổi, nên xây lại hoặc cập nhật trực tiếp có thể cần **O(n)**.

Prefix sum phù hợp với **mảng ít thay đổi nhưng truy vấn tổng đoạn nhiều lần**. Nếu vừa cập nhật nhiều vừa hỏi tổng đoạn, có thể cân nhắc **Fenwick tree (Binary Indexed Tree)** hoặc **segment tree** để hỗ trợ cập nhật và truy vấn trong `O(log n)` dưới những giả định tương ứng.

### 17.3. Chứng minh công thức

Từ định nghĩa:

\[
pref[r]=a[0]+\cdots+a[r-1],
\]

\[
pref[l]=a[0]+\cdots+a[l-1].
\]

Lấy hiệu, toàn bộ phần tử trước `l` bị triệt tiêu, còn đúng:

\[
a[l]+\cdots+a[r-1].
\]

Công thức là một ví dụ của **tận dụng cấu trúc mảng để đổi chi phí tiền xử lý lấy tốc độ truy vấn**.

## 18. Hai con trỏ và cửa sổ trượt trên mảng

Mảng hỗ trợ truy cập hiệu quả tại hai vị trí `left` và `right`. Nhiều thuật toán khai thác điều này để tránh tính lại những đoạn đã xử lý.

### 18.1. Hai con trỏ trên mảng đã sắp xếp

Bài toán: cho mảng số nguyên **đã sắp xếp tăng không giảm**, tìm hai phần tử tại **hai chỉ số khác nhau** có tổng bằng `target` hay không.

~~~python
def co_hai_phan_tu_tong(a: list[int], target: int) -> bool:
    left, right = 0, len(a) - 1

    while left < right:
        current = a[left] + a[right]
        if current == target:
            return True
        if current < target:
            left += 1
        else:
            right -= 1

    return False


print(co_hai_phan_tu_tong([1, 2, 4, 7, 11], 9))  # True: 2 + 7
~~~

**Vì sao di chuyển được một đầu?**

- Nếu `a[left]+a[right]<target`, vì mảng đã sắp, ghép `a[left]` với bất kỳ phần tử ở giữa cũng **không thể lớn hơn** tổng với `a[right]`. Do đó có thể bỏ vị trí `left`.
- Nếu tổng quá lớn, ghép `a[right]` với bất kỳ phần tử từ `left` trở đi cũng **không thể nhỏ hơn** tổng với `a[left]`; có thể bỏ vị trí `right`.

Mỗi bước tăng `left` hoặc giảm `right` nên có tối đa O(n) bước. Không có giả định sắp xếp thì lập luận loại bỏ này không hợp lệ.

### 18.2. Cửa sổ trượt cho tổng không âm

Giả sử `a` gồm **số nguyên không âm** và muốn tìm **độ dài nhỏ nhất của đoạn liên tiếp có tổng ít nhất `K>0`**.

~~~python
def min_len_sum_at_least(a: list[int], k: int) -> int | None:
    if k <= 0 or any(x < 0 for x in a):
        raise ValueError("Yeu cau k > 0 va phan tu khong am")

    left = 0
    total = 0
    best = len(a) + 1

    for right, x in enumerate(a):
        total += x

        while total >= k:
            best = min(best, right - left + 1)
            total -= a[left]
            left += 1

    return None if best == len(a) + 1 else best


print(min_len_sum_at_least([2, 3, 1, 2, 4, 3], 7))
# 2: đoạn [4, 3]
~~~

Mỗi phần tử được thêm vào cửa sổ tối đa một lần và bị loại khỏi cửa sổ tối đa một lần. Tổng số bước di chuyển con trỏ là O(n), dù mã có vòng `while` nằm trong vòng `for`.

**Điều kiện không âm rất quan trọng:** khi loại một phần tử không âm, tổng cửa sổ không tăng. Với số âm, quy tắc thu nhỏ này có thể bỏ mất nghiệm tối ưu; cần một thuật toán khác phù hợp.

## 19. An toàn chỉ số: biên đúng quan trọng hơn cú pháp ngắn

Một lỗi chỉ số có thể khiến chương trình trả dữ liệu sai, ném ngoại lệ hoặc gây truy cập bộ nhớ không hợp lệ, tùy ngôn ngữ và môi trường.

### 19.1. Những lỗi thường gặp

| Lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Lệch một đơn vị | Lặp `i≤n` rồi đọc `a[i]` | Dùng `0≤i<n` khi duyệt phần tử |
| Mảng rỗng | Đọc `a[0]` khi `n=0` | Kiểm tra không rỗng trước |
| Nhầm chỉ số với số thứ tự | “Phần tử thứ 3” lại truy cập `a[3]` | Nếu đếm từ 1, chỉ số thường là 2 |
| Chỉ số âm | Nghĩ `a[-1]` giống nhau ở mọi ngôn ngữ | Xem hợp đồng ngôn ngữ: Python khác C |
| Chèn thay vì gán | Dùng `a[2]=x` khi cần tăng độ dài | Dùng API chèn đúng loại |
| Dùng capacity như length | Truy cập vùng chưa có phần tử | Kiểm tra theo **length/size** |
| Quên mảng đã sắp | Chạy tìm kiếm nhị phân trên dữ liệu bất kỳ | Kiểm tra điều kiện sắp xếp |
| Nhầm khoảng đóng/nửa mở | Cần `[l,r)` nhưng truy cập cả `r` | Đặc tả nhất quán biên |
| Chỉ số từ người dùng | Dùng trực tiếp mà không kiểm tra | Kiểm tra kiểu và miền |
| Không kiểm tra kích thước cấp phát | `count*width` bị tràn | Kiểm tra trước khi nhân/cấp phát |
| Sửa mảng trong lúc duyệt | Xóa phần tử khiến những phần tử còn lại dịch vị trí | Duyệt có chủ đích hoặc tạo kết quả riêng |

### 19.2. Khi danh sách rỗng

~~~python
a = []

# print(a[0])       # IndexError
# print(a[-1])      # IndexError

if a:
    print(a[0])
else:
    print("Khong co phan tu")
~~~

**Giới hạn:** kiểm tra rỗng không tự bảo đảm dữ liệu không đổi giữa bước kiểm tra và bước truy cập nếu cấu trúc có thể bị thay đổi đồng thời.

### 19.3. Kiểm tra `0≤i<n` trước khi chuyển thành byte offset

Trong các API nhận dữ liệu không tin cậy, nên xác thực chỉ số ở **mức logic** trước khi thực hiện phép tính địa chỉ hoặc vùng cắt. Nếu dùng số nguyên có giới hạn, cần kiểm tra khả năng tràn của `i×w` hoặc của phép tính `start+length`.

Một quy tắc phổ biến khi so sánh độ dài với các số nguyên không âm là tránh tính một tổng có thể tràn trước khi kiểm tra. Ví dụ, thay vì kiểm tra `start+count≤capacity`, có thể kiểm tra `start≤capacity` và `count≤capacity−start` sau khi xác nhận các giá trị không âm, cùng kiểu phù hợp.

Đây là vấn đề của **an toàn dữ liệu và bộ nhớ**, không chỉ của thuật toán.

## 20. Mảng trong chương trình đồng thời và API dữ liệu

### 20.1. Truy cập O(1) không nói lên tính an toàn khi nhiều luồng

Giả sử hai luồng cùng cập nhật phần tử `counter[0]`:

~~~text
counter[0] = 0

Luồng A đọc 0
Luồng B đọc 0
Luồng A ghi 1
Luồng B ghi 1

Kết quả cuối = 1, dù có 2 lần tăng.
~~~

Hai phép truy cập đơn lẻ có thể có độ phức tạp O(1) nhưng phép **đọc–sửa–ghi** `counter[0] += 1` không mặc nhiên là một thao tác nguyên tử. Cần cơ chế đồng bộ, thao tác nguyên tử hoặc thiết kế tránh dữ liệu chia sẻ tùy ngôn ngữ.

Trong C/C++, một **data race** trên đối tượng không nguyên tử có thể dẫn tới hành vi không xác định. Trong Python, mức độ an toàn phụ thuộc trình thông dịch, loại thao tác và mô hình đa luồng; không nên xem GIL như bảo đảm đúng đắn cho mọi thao tác ghép hay mọi runtime.

### 20.2. Một container có thể thay đổi độ dài trong lúc duyệt

Nếu mảng động bị thêm/xóa trong khi thuật toán đang dùng những chỉ số được tính trước, các chỉ số đó có thể:

- Trỏ tới **phần tử khác** sau khi dịch vị trí.
- Không còn hợp lệ sau khi độ dài giảm.
- Trở thành tham chiếu/iterator đã mất hiệu lực sau cấp phát lại, tùy container.

Thiết kế thuật toán phải xác định mảng là **bất biến trong suốt tác vụ**, chỉ một luồng ghi, hay có khóa/snapshot để bảo vệ quá trình đọc.

### 20.3. Cơ sở dữ liệu không phải một mảng chỉ số vật lý

Một bảng cơ sở dữ liệu quan hệ không có thứ tự hàng cố định chỉ vì lưu nhiều bản ghi. Nếu cần phần tử ở “vị trí thứ i”, truy vấn phải xác định **thứ tự** rõ ràng, thường bằng `ORDER BY` với các cột đủ phân biệt.

Kể cả sau khi sắp theo thứ tự, truy vấn `OFFSET i` không nhất thiết tương đương truy cập mảng `a[i]` với chi phí O(1); công cụ truy vấn có thể phải quét, sắp xếp hoặc bỏ qua các bản ghi trước đó.

Khi ứng dụng lấy nhiều bản ghi từ DB rồi đưa vào mảng, **mảng trong bộ nhớ** và **truy vấn dữ liệu lưu trữ** là hai tầng khác nhau. Không được lấy độ phức tạp O(1) của truy cập mảng để dự đoán chi phí truy vấn DB theo offset.

## 21. Ứng dụng thực tế: mảng là nền của nhiều cấu trúc phức tạp

### 21.1. Bộ đệm mạng và I/O

Dữ liệu nhận từ mạng thường đi vào một **buffer byte**. Giao thức có thể chỉ định rằng:

- Byte 0–1 là trường độ dài.
- Byte 2 là loại bản tin.
- Các byte tiếp theo là payload.

Một parser cần kiểm tra **độ dài buffer trước khi đọc từng trường**. Truy cập byte theo chỉ số giúp giải mã nhanh, nhưng đọc ngoài buffer hoặc nhầm endianness có thể tạo lỗi nghiêm trọng.

### 21.2. Ảnh số

Một ảnh RGB có `H` hàng, `W` cột và mỗi điểm ảnh có ba kênh màu. Với biểu diễn byte liên tiếp theo row-major và mỗi kênh một byte:

\[
offset(y,x,c)=(yW+x)\cdot3+c,
\]

với `0≤y<H`, `0≤x<W`, `0≤c<3`.

Đây là một dạng mở rộng của công thức chỉ số 2 chiều. Trong thư viện ảnh thật, có thể tồn tại **stride của mỗi hàng, padding, số kênh khác hoặc kiểu dữ liệu nhiều byte**, nên phải đọc đúng hợp đồng định dạng.

### 21.3. Heap nhị phân

Một **binary heap** có thể lưu trong mảng thay vì tạo các nút liên kết. Với chỉ số gốc từ 0:

- Nút cha của `i>0`: \(\lfloor(i-1)/2\rfloor\).
- Con trái của `i`: `2i+1`.
- Con phải của `i`: `2i+2`.

Khi chỉ số con không nhỏ hơn độ dài mảng, nút đó không có con tương ứng.

Nhờ truy cập theo chỉ số và cách ánh xạ này, heap hỗ trợ tìm phần tử ưu tiên ở gốc trong O(1), cùng các thao tác cập nhật cấu trúc thường O(log n). Sự liên hệ giữa **mảng**, **cây nhị phân** và **độ phức tạp** là một ví dụ quan trọng của tư duy biểu diễn.

### 21.4. Bảng tần suất và counting sort

Nếu dữ liệu chỉ gồm các số nguyên trong miền nhỏ `[0,K]`, một mảng độ dài `K+1` có thể lưu số lần xuất hiện của từng giá trị:

~~~python
def frequency(values: list[int], k: int) -> list[int]:
    if k < 0:
        raise ValueError("k phai khong am")

    counts = [0] * (k + 1)
    for value in values:
        if not (0 <= value <= k):
            raise ValueError("Gia tri ngoai mien")
        counts[value] += 1
    return counts


print(frequency([2, 0, 2, 1, 2], 2))  # [1, 1, 3]
~~~

Thời gian `O(n+K)`, bộ nhớ `O(K)`. Mặc dù thao tác đọc/ghi `counts[value]` là O(1), cách này chỉ hợp lý nếu miền khóa đủ nhỏ và liên tục; với khóa rất lớn nhưng thưa, hash map có thể tiết kiệm bộ nhớ hơn.

### 21.5. Dữ liệu số học và vector hóa

Một mảng số học lưu các phần tử kiểu cố định trong vùng liên tiếp tạo điều kiện cho:

- Thực hiện phép toán SIMD/vectorization trên nhiều phần tử.
- Truy cập tuần tự để tận dụng cache/prefetch.
- Chuyển khối dữ liệu giữa các tầng xử lý hiệu quả hơn khi layout phù hợp.

Nhưng lợi ích phụ thuộc **kiểu dữ liệu, căn chỉnh, stride, kích thước khối, vector hóa của thư viện và chi phí chuyển dữ liệu**. Chỉ thay Python `list` bằng một thư viện số không bảo đảm mọi thao tác đều nhanh hơn, đặc biệt với dữ liệu rất nhỏ hoặc thao tác không phù hợp.

## 22. Bài tập thực hành kèm lời giải

### Bài 1. Chỉ số và giá trị

**Đề:** Cho `a=[5,8,13,21,34]`. Giá trị của `a[3]` là bao nhiêu? Chỉ số của phần tử thứ ba là gì?

**Lời giải:** `a[3]=21`. Phần tử thứ ba theo cách đếm từ 1 có chỉ số **2**, giá trị 13.

### Bài 2. Vượt giới hạn

**Đề:** Mảng có `n=7` phần tử, đánh số từ 0. Chỉ số `7` có hợp lệ không?

**Lời giải:** Không. Miền hợp lệ là `0≤i<7`, tức từ 0 đến 6.

### Bài 3. Địa chỉ bộ nhớ

**Đề:** Mảng lưu liên tiếp, địa chỉ đầu `B=2000`, mỗi phần tử chiếm 8 byte. Địa chỉ của `a[5]` là gì?

**Lời giải:**

\[
2000+5\cdot8=2040.
\]

Đây là địa chỉ trong mô hình giả định, không phải địa chỉ cố định có thể dự đoán trên một chương trình thật.

### Bài 4. Đọc và tìm kiếm

**Đề:** Vì sao lấy `a[100]` là O(1) nhưng tìm giá trị 100 trong mảng chưa sắp xếp là O(n) trường hợp xấu nhất?

**Lời giải:** Truy cập theo chỉ số đã biết **vị trí** và tính địa chỉ trực tiếp. Tìm giá trị phải xác định vị trí của phần tử; không có thông tin thứ tự hoặc chỉ mục bổ sung, có thể phải thử tất cả phần tử.

### Bài 5. Lỗi vòng lặp

**Đề:** Đoạn code sau sai chỗ nào?

~~~python
a = [1, 2, 3]
for i in range(len(a) + 1):
    print(a[i])
~~~

**Lời giải:** `range(len(a)+1)` sinh cả chỉ số 3, nằm ngoài mảng có `n=3`. Thay bằng `range(len(a))`, sinh 0,1,2.

### Bài 6. Chi phí chèn

**Đề:** Với mảng độ dài `n=12`, chèn phần tử tại chỉ số 3 và giữ thứ tự. Cần dời bao nhiêu phần tử cũ?

**Lời giải:** `n−i=12−3=9` phần tử cũ, tại các chỉ số 3 đến 11. Tổng quát là O(n) trường hợp xấu.

### Bài 7. Xóa không giữ thứ tự

**Đề:** Mảng `[A,B,C,D,E]`. Xóa B bằng cách đưa phần tử cuối vào vị trí xóa. Mảng còn lại là gì?

**Lời giải:** `[A,E,C,D]`. Thao tác nhanh nhưng không giữ thứ tự cũ.

### Bài 8. Slicing Python

**Đề:** Cho `a=[10,20,30,40,50]`. `a[1:4]` là gì? Tại sao không coi thao tác đó là O(1) như `a[1]`?

**Lời giải:** Kết quả `[20,30,40]`. Python `list` tạo list mới chứa ba tham chiếu; tổng quát lát cắt lấy `k` phần tử tốn O(k) để sao chép các tham chiếu.

### Bài 9. Mảng 2 chiều

**Đề:** Mảng row-major có `R=5` hàng, `C=7` cột. Phần tử `A[2][3]` có chỉ số phẳng từ 0 bằng bao nhiêu?

**Lời giải:**

\[
2\cdot7+3=17.
\]

Nếu mỗi phần tử 4 byte, độ lệch byte so với đầu là `17×4=68` byte.

### Bài 10. Tham chiếu list con

**Đề:** Tại sao `[[0]*3]*2` gây lỗi khi cập nhật một hàng? Viết cách tạo đúng.

**Lời giải:** Hai hàng trỏ tới **cùng list con**. Tạo độc lập:

~~~python
a = [[0] * 3 for _ in range(2)]
~~~

### Bài 11. Chi phí thêm cuối

**Đề:** Vì sao một lần `append` của mảng động có thể O(n), trong khi nhiều lần append có O(1) khấu hao mỗi lần?

**Lời giải:** Lúc capacity đầy cần cấp vùng lớn và sao chép `n` phần tử. Nhưng nếu capacity tăng theo hệ số hình học, tổng số phần tử phải sao chép trong `n` lần append bị chặn bởi O(n). Chi phí trung bình khấu hao cho mỗi thao tác là O(1).

### Bài 12. Lower bound

**Đề:** Cho `a=[1,2,2,2,5,8]`. Tính `lower_bound(a,2)` và `lower_bound(a,3)`.

**Lời giải:** Kết quả lần lượt là **1** và **4**. Chỉ số 1 là vị trí đầu tiên có giá trị ≥2; chỉ số 4 là vị trí đầu tiên có giá trị ≥3.

### Bài 13. Prefix sum

**Đề:** Với `a=[3,−2,5,1]` và `pref[0]=0`, hãy lập mảng `pref` và tính tổng `[1,4)`.

**Lời giải:** `pref=[0,3,1,6,7]`. Tổng `[1,4)` bằng `pref[4]−pref[1]=7−3=4`, khớp `−2+5+1=4`.

### Bài 14. Chi phí hai vòng lặp

**Đề:** Hai vòng lặp lồng nhau đều duyệt `0..n−1`, mỗi lần đọc `a[i]` và `a[j]`. Tổng số cặp được xét là bao nhiêu?

**Lời giải:** `n×n=n^2` cặp, nên tổng thời gian là **O(n²)** nếu xử lý mỗi cặp có chi phí hằng số. Một lần truy cập O(1) không đồng nghĩa toàn bộ thuật toán O(1).

### Bài 15. Stack hay queue?

**Đề:** Cần hàng đợi nhận yêu cầu mạng FIFO, thường thêm cuối và lấy đầu. Có nên dùng Python list rồi `pop(0)` liên tục không?

**Lời giải:** Không nên khi hàng đợi lớn vì xóa đầu phải dời nhiều tham chiếu, thường O(n). Dùng `collections.deque` hoặc một circular buffer phù hợp cho thao tác đầu/cuối hiệu quả.

### Bài 16. Bài toán mảng rỗng

**Đề:** Hàm tìm giá trị lớn nhất của mảng rỗng nên trả giá trị nào?

**Lời giải:** Không có đáp án chung. Hợp đồng có thể yêu cầu **ném ngoại lệ**, trả `None` hay sử dụng một kiểu kết quả “không có giá trị”. Không được tự truy cập `a[0]` khi mảng rỗng.

### Bài 17. Độ phức tạp và kiểu dữ liệu

**Đề:** Một Python list lưu 1 triệu số nguyên. Vì sao nói các **tham chiếu** nằm liên tiếp không đồng nghĩa 1 triệu đối tượng số nguyên nằm liên tiếp?

**Lời giải:** List Python thường lưu một vùng **tham chiếu tới đối tượng**. Mỗi tham chiếu có thể trỏ tới đối tượng được cấp phát tại nơi khác. Chi phí và tính cục bộ của thao tác trên các đối tượng phụ thuộc layout thực, không chỉ layout của list.

### Bài 18. Đánh đổi tiền xử lý

**Đề:** Một mảng ít thay đổi nhưng phải trả hàng triệu truy vấn tổng đoạn `[l,r)`. Duyệt mỗi đoạn hay dùng prefix sum tốt hơn?

**Lời giải:** Dùng prefix sum: xây `O(n)` rồi mỗi truy vấn `O(1)`. Nếu mảng được cập nhật thường xuyên, cần xem lại chiến lược và cân nhắc Fenwick/segment tree.

## 23. Checklist sử dụng mảng trong chương trình

Trước khi áp dụng một thao tác theo chỉ số, hãy kiểm tra:

1. **Loại mảng là gì?** Mảng C cố định, Python list động, typed array, view hay list-of-lists?
2. **Các phần tử có kiểu/kích thước cố định không?** Có đang truy cập giá trị trực tiếp hay tham chiếu?
3. **Chỉ số bắt đầu từ đâu?** 0, 1 hay một cận khác?
4. **Miền hợp lệ đã rõ chưa?** Với `n` phần tử, thông thường `0≤i<n`.
5. **Mảng có thể rỗng không?** Nếu có, thao tác truy cập đầu/cuối xử lý thế nào?
6. **Có hỗ trợ chỉ số âm không?** Quy tắc của ngôn ngữ là gì?
7. **Chỉ cần đọc/ghi hay phải chèn/xóa?** Đừng nhầm `a[i]=x` và `insert`.
8. **Có cần giữ thứ tự không?** Nếu không, có thể dùng xóa không giữ thứ tự.
9. **Có phải sao chép không?** Slice tạo bản sao hay view? Sao chép sâu hay nông?
10. **Độ dài khác capacity thế nào?** Vùng dự phòng không đồng nghĩa phần tử đã tồn tại.
11. **Dữ liệu có bất biến trong lúc thuật toán chạy không?** Có luồng khác sửa hoặc đổi kích thước không?
12. **Thuật toán có đòi dữ liệu đã sắp xếp không?** Điều kiện này đã được bảo đảm chưa?
13. **Có nhiều truy vấn lặp không?** Prefix sum, chỉ mục hay tiền xử lý có đáng chi phí không?
14. **Bộ nhớ và cache có quan trọng không?** Layout liên tiếp, stride và kích thước đối tượng ra sao?
15. **Chỉ số/độ dài đến từ đầu vào không tin cậy không?** Cần kiểm tra cả giới hạn và tràn số.
16. **Đã test biên chưa?** `n=0`, `n=1`, chỉ số 0, `n−1`, `n`, dữ liệu trùng, dữ liệu rất lớn.
17. **Đang đo thao tác hay toàn thuật toán?** Một lần đọc O(1) không làm vòng lặp O(n²) thành O(1).

## 24. Tổng kết: sức mạnh của mảng đến từ cách biểu diễn

Mảng cung cấp một **ánh xạ ổn định từ chỉ số sang vị trí phần tử**. Với dữ liệu có bố trí phù hợp, địa chỉ của phần tử thứ `i` được tính trực tiếp từ địa chỉ đầu và kích thước phần tử, giúp **truy cập ngẫu nhiên O(1)** trong mô hình chuẩn.

Nhưng đặc tính ấy đi cùng các đánh đổi:

- **Chèn/xóa ở giữa** thường tốn O(n) khi cần giữ thứ tự.
- **Mảng động** hỗ trợ mở rộng với chi phí O(1) khấu hao cho thao tác thêm cuối dưới chiến lược tăng dung lượng phù hợp, nhưng vẫn có những lần cấp phát lại tốn kém.
- **Mảng nhiều chiều** cần hiểu layout, stride và sự khác nhau giữa mảng phẳng với list chứa list.
- **Kiểu phần tử và ngôn ngữ** quyết định khả năng sửa, ý nghĩa chỉ số âm, kiểu lỗi khi vượt giới hạn và việc dữ liệu nằm trực tiếp hay qua tham chiếu.
- **Tính cục bộ bộ nhớ** giúp mảng hiệu quả trong nhiều tác vụ số học và xử lý dữ liệu, nhưng không thay thế phân tích CPU/cache/I/O thực tế.

Từ một mảng điểm học viên đơn giản, người học có thể xây dựng **tìm kiếm nhị phân**, **tổng tiền tố**, **hai con trỏ**, **heap**, **stack**, **buffer mạng** và nhiều cấu trúc dữ liệu phức tạp hơn. Hiểu rõ **chỉ số, độ dài, địa chỉ, chi phí thao tác và bất biến** là nền tảng để viết chương trình đúng, an toàn và hiệu quả.



