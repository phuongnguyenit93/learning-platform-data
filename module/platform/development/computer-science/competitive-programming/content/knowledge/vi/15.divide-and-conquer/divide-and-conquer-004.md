# Phân biệt chia để trị độc lập với quy hoạch động có trạng thái lặp

Một hàm gọi lại chính nó chưa cho biết lời giải thuộc kiểu nào. Merge sort gọi hai nửa mảng bằng đệ quy; Fibonacci cũng gọi hai nhánh bằng đệ quy. Tuy nhiên, merge sort xử lý những đoạn khác nhau, còn Fibonacci liên tục tính lại cùng một giá trị. Khác biệt này quyết định cách phân tích thời gian và việc có nên lưu kết quả bài toán con hay không.

Trong lập trình thi đấu, nhận ra cấu trúc ấy giúp tránh hai lỗi phổ biến: thêm bảng nhớ vào một lời giải không có tính toán lặp đáng kể, hoặc để một đệ quy có rất ít trạng thái chạy theo số lượng lời gọi tăng theo hàm mũ.

Bài này dùng “bài toán con độc lập” theo nghĩa các nhánh có thể được giải từ dữ liệu đầu vào của chúng, không cần kết quả của nhau trước bước kết hợp, và trong cách phân rã đang xét không liên tục yêu cầu lại cùng một trạng thái. Đây là cách phân biệt thực hành; tên gọi chia để trị và quy hoạch động không tạo thành hai tập hoàn toàn loại trừ nhau.

## 1. Nhìn vào bài toán con, không chỉ nhìn vào cú pháp

Một lời giải đệ quy thường có ba phần:

1. Xác định trường hợp cơ sở.
2. Gọi lời giải cho những bài toán con nhỏ hơn.
3. Kết hợp các kết quả để trả lời bài toán hiện tại.

Cả chia để trị lẫn quy hoạch động từ trên xuống đều có thể có cấu trúc ấy. Câu hỏi phân biệt hữu ích hơn là:

> Trong toàn bộ quá trình, có bao nhiêu bài toán con khác nhau, và mỗi bài toán con bị yêu cầu tính lại bao nhiêu lần?

| Đặc điểm | Chia để trị với các bài toán con riêng biệt | Quy hoạch động có trạng thái lặp |
|---|---|---|
| Cách tách quen thuộc | Chia dữ liệu thành các phần rồi giải từng phần | Xét các lựa chọn và đưa về các trạng thái nhỏ hơn |
| Quan hệ giữa các lời gọi | Các nhánh thường xử lý những đối tượng hoặc miền chỉ số khác nhau | Nhiều nhánh có thể yêu cầu cùng một trạng thái |
| Cấu trúc khi chưa lưu nhớ | Cây lời gọi, thường mỗi bài toán con chỉ xuất hiện một lần | Cây lời gọi chứa nhiều bản sao của cùng trạng thái |
| Cách tiết kiệm công việc | Giới hạn chi phí chia, giải và kết hợp | Tính mỗi trạng thái một lần rồi dùng lại kết quả |
| Công thức chi phí hay dùng | Tổng chi phí trên cây, hoặc truy hồi thời gian | Số trạng thái đạt được và tổng số chuyển phụ thuộc |
| Ví dụ | Merge sort trên các đoạn con | Fibonacci, dãy con chung dài nhất, nhiều bài DP đoạn |

Các từ “thường” trong bảng có ý nghĩa. Một bài toán có thể dùng chia để trị ở một lớp và quy hoạch động ở lớp khác. Muốn đánh giá một lời giải cụ thể, phải xem đúng trạng thái và đúng các phụ thuộc của nó.

## 2. Bài toán con là một yêu cầu đầy đủ

### 2.1. Trạng thái phải xác định được kết quả

Một **trạng thái** là tập thông tin đủ để mô tả một bài toán con. Khi dữ liệu gốc cố định, cùng một trạng thái phải luôn có cùng câu trả lời.

Ví dụ:

- `sort(l, r)`: sắp xếp đoạn nửa mở `a[l..r)`, với mảng và giai đoạn xử lý đã được xác định.
- `fib(n)`: tính số Fibonacci thứ `n` theo một định nghĩa cố định.
- `lcs(i, j)`: độ dài dãy con chung dài nhất của hai hậu tố bắt đầu tại `i` và `j`, khi hai chuỗi gốc cố định.
- `knapsack(i, capacity)`: giá trị tốt nhất khi xét các đồ vật từ vị trí `i` với sức chứa còn lại `capacity`, nếu trọng lượng và giá trị các đồ vật đã cố định.

Nếu kết quả còn phụ thuộc vào một thông tin bị bỏ khỏi trạng thái, lưu nhớ theo trạng thái đó có thể trả về kết quả sai.

Chẳng hạn, một hàm chọn đồ vật chỉ dùng khóa `i`, nhưng các lời gọi đến cùng `i` có sức chứa còn lại khác nhau. Hai bài toán con ấy không giống nhau. Gộp chúng vào một ô nhớ là gộp sai bài toán, dù chương trình có chạy nhanh hơn.

### 2.2. Cùng kích thước không có nghĩa là cùng trạng thái

Hai đoạn `a[0..4)` và `a[4..8)` có cùng độ dài nhưng có thể chứa các giá trị hoàn toàn khác nhau. Kết quả sắp xếp đoạn thứ nhất không trả lời được yêu cầu sắp xếp đoạn thứ hai.

Tương tự, `lcs(2, 5)` và `lcs(5, 2)` không thể được coi là một trạng thái chỉ vì hai chỉ số có cùng tổng. Các hậu tố liên quan khác nhau.

Khi phân tích thời gian, ta có thể viết cùng một ký hiệu `T(4)` cho chi phí xử lý một đoạn dài 4. Ký hiệu ấy chỉ gom **chi phí theo kích thước**, không khẳng định mọi đoạn dài 4 có chung **kết quả**.

### 2.3. Giao nhau về dữ liệu chưa đủ để kết luận có trạng thái lặp

Hai bài toán con có thể cùng đọc một phần dữ liệu nhưng trả lời các yêu cầu khác nhau. Ngược lại, nhiều lịch sử lựa chọn có thể dẫn tới cùng một trạng thái dù chuỗi lựa chọn trước đó khác nhau.

Vì vậy, hãy so sánh khóa mô tả bài toán con và ý nghĩa của kết quả, thay vì chỉ so sánh các phần tử được đọc.

## 3. Ví dụ chia để trị: merge sort

### 3.1. Cách phân rã

Với đoạn nửa mở `[l, r)`, đặt:

```text
m = l + (r - l) / 2
```

Sau đó:

1. Sắp xếp `[l, m)`.
2. Sắp xếp `[m, r)`.
3. Trộn hai đoạn đã sắp thành đoạn `[l, r)` đã sắp.

Hai đoạn con không chứa chung vị trí phần tử. Việc sắp xếp đoạn trái không cần kết quả sắp xếp đoạn phải; việc trộn mới cần cả hai kết quả.

Với 8 phần tử, các miền chỉ số có dạng:

```text
                         [0, 8)
                  /                  \
              [0, 4)                [4, 8)
             /      \              /      \
         [0, 2)   [2, 4)       [4, 6)   [6, 8)
          /  \     /  \         /  \     /  \
        [0,1) ...               ...       [7,8)
```

Mỗi đoạn xuất hiện tại một nút trong cách chia này. Không có nhánh nào yêu cầu sắp lại đúng đoạn `[0, 4)` sau khi đoạn ấy đã được xử lý ở một nhánh khác.

### 3.2. Vì sao lưu nhớ theo đoạn không giúp ở đây?

Nếu thêm một bảng nhớ theo cặp `(l, r)`, mỗi khóa vẫn chỉ được yêu cầu một lần trong quá trình merge sort chuẩn. Không có lần gọi sau để tận dụng kết quả đã lưu.

Chi phí chính vẫn là việc trộn ở mỗi mức. Bảng nhớ có thể còn làm tăng thời gian tra cứu và bộ nhớ quản lý. Nếu lưu bản sao mảng đã sắp cho mọi đoạn, còn phải trả thêm chi phí sao chép dữ liệu.

Điều này không phủ nhận việc lưu kết quả trung gian của thuật toán. Hai nửa đã sắp vẫn được lưu trong mảng để phục vụ bước trộn. Tuy nhiên, lưu kết quả phục vụ bước kết hợp không đồng nghĩa với ghi nhớ một trạng thái để tránh tính lại nó ở nhiều nhánh.

### 3.3. Phân tích thời gian theo tầng

Khi các phần được chia tương đối cân bằng:

```text
T(n) = T(floor(n / 2)) + T(ceil(n / 2)) + O(n)
T(1) = O(1)
```

Nếu `n` là lũy thừa của 2, có thể viết gọn:

```text
T(n) = 2T(n / 2) + O(n)
```

Ở mỗi tầng, tổng độ dài các đoạn đang được trộn không vượt `n`, nên tổng công việc của tầng là `O(n)`. Có `O(log n)` tầng, dẫn đến thời gian `O(n log n)`.

Số nút của cây lời gọi chỉ là `O(n)`, nhưng thời gian không phải `O(n)`: một nút xử lý đoạn dài `s` phải trả chi phí trộn `O(s)`. Đây là ví dụ cho thấy chỉ đếm số lời gọi mà bỏ qua công việc trong từng lời gọi sẽ cho phân tích thiếu.

### 3.4. Cài đặt C++17 với một mảng phụ dùng chung

Giả sử `1 <= n <= 200000`, mỗi giá trị có trị tuyệt đối không quá `10^12`. Đầu vào gồm `n` và `n` giá trị. Đầu ra là dãy đã sắp tăng dần.

```cpp
#include <iostream>
#include <vector>
using namespace std;

void mergeSort(vector<long long> &a,
               vector<long long> &buffer,
               int left, int right) {
    if (right - left <= 1) return;

    int middle = left + (right - left) / 2;
    mergeSort(a, buffer, left, middle);
    mergeSort(a, buffer, middle, right);

    int i = left;
    int j = middle;
    int out = left;

    while (i < middle && j < right) {
        if (a[i] <= a[j]) {
            buffer[out++] = a[i++];
        } else {
            buffer[out++] = a[j++];
        }
    }
    while (i < middle) buffer[out++] = a[i++];
    while (j < right) buffer[out++] = a[j++];

    for (int p = left; p < right; ++p) {
        a[p] = buffer[p];
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> a(n), buffer(n);
    for (auto &value : a) cin >> value;

    mergeSort(a, buffer, 0, n);

    for (int i = 0; i < n; ++i) {
        if (i > 0) cout << ' ';
        cout << a[i];
    }
    cout << '\n';
}
```

Hai lời gọi con dùng chung `buffer`, nhưng chúng ghi trên hai đoạn chỉ số không giao nhau và được thực thi tuần tự trong chương trình này. Việc cùng truy cập một mảng phụ không làm chúng trở thành các trạng thái lặp.

Mảng phụ dùng `O(n)` bộ nhớ. Độ sâu ngăn xếp là `O(log n)`. Tổng bộ nhớ bổ sung là `O(n)`; không phải `O(n log n)` vì chương trình không giữ một bản sao đầy đủ của các đoạn tại mọi tầng.
## 4. Ví dụ trạng thái lặp: Fibonacci đệ quy trực tiếp

Định nghĩa:

```text
F(0) = 0
F(1) = 1
F(n) = F(n - 1) + F(n - 2), với n >= 2
```

Một cài đặt bám sát công thức là:

```cpp
long long fibNaive(int n) {
    if (n <= 1) return n;
    return fibNaive(n - 1) + fibNaive(n - 2);
}
```

Đây chỉ là đoạn minh họa cấu trúc lời gọi. Dù kiểu `long long` có thể chứa một số giá trị Fibonacci khá lớn, số lời gọi khiến cách này không phù hợp với `n` lớn.

### 4.1. Những yêu cầu bị tính lại

Xét `F(5)`:

```text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   │   ├── F(1)
│   │   │   └── F(0)
│   │   └── F(1)
│   └── F(2)
│       ├── F(1)
│       └── F(0)
└── F(3)
    ├── F(2)
    │   ├── F(1)
    │   └── F(0)
    └── F(1)
```

`F(3)` xuất hiện hai lần, `F(2)` xuất hiện ba lần. Các bản sao trả lời đúng cùng một yêu cầu, không chỉ các yêu cầu có cùng kích thước.

Toàn bộ quá trình tính `F(n)` chỉ có các trạng thái `0, 1, ..., n`. Vấn đề là cây lời gọi tạo ra quá nhiều bản sao của chúng.

### 4.2. Không được dùng truy hồi của merge sort

Chi phí Fibonacci trực tiếp có dạng:

```text
T(n) = T(n - 1) + T(n - 2) + O(1)
```

Hai đối số giảm đi 1 và 2, không phải giảm còn khoảng một nửa. Vì vậy không thể áp dụng nguyên lập luận “có log n tầng, mỗi tầng O(n)” từ merge sort.

Nếu đếm mọi lời gọi, kể cả cơ sở, đặt `C(n)` là số lời gọi phát sinh khi tính `F(n)`:

```text
C(0) = C(1) = 1
C(n) = 1 + C(n - 1) + C(n - 2)
```

Từ đó có thể chứng minh bằng quy nạp:

```text
C(n) = 2 * F(n + 1) - 1
```

Ví dụ `C(5) = 15`, khớp cây trên. Số lời gọi tăng theo hàm mũ; có thể dùng cận trên `O(2^n)` khi cần một đánh giá đơn giản. Cận chặt hơn là `Theta(phi^n)`, với `phi = (1 + sqrt(5)) / 2`.

Trong khi đó, độ sâu ngăn xếp chỉ là `O(n)`. Số nút của toàn cây và số lời gọi cùng tồn tại trên ngăn xếp là hai đại lượng khác nhau. Thời gian hàm mũ không có nghĩa chương trình phải giữ toàn bộ cây hàm mũ trong bộ nhớ.

## 5. Ghi nhớ biến các bản sao thành kết quả dùng chung

### 5.1. Quy hoạch động từ trên xuống

Ta vẫn bắt đầu từ `F(n)` và đi theo các phụ thuộc, nhưng trước khi tính một trạng thái, kiểm tra xem nó đã có kết quả chưa.

```text
solve(n):
    nếu n đã tính:
        trả kết quả đã lưu
    tính solve(n - 1) và solve(n - 2)
    lưu tổng vào ô của n
    trả kết quả
```

Khi một nhánh khác cần lại `F(3)`, nó đọc giá trị đã lưu thay vì mở lại cả cây con của `F(3)`.

Nếu gộp mọi bản sao có cùng chỉ số, ta có một đồ thị phụ thuộc:

```text
F(5) phụ thuộc F(4), F(3)
F(4) phụ thuộc F(3), F(2)
F(3) phụ thuộc F(2), F(1)
F(2) phụ thuộc F(1), F(0)
```

`F(3)` là một nút có thể được nhiều nút khác sử dụng. Đây là sự khác nhau giữa **cây lời gọi được triển khai khi chưa nhớ** và **đồ thị các trạng thái khác nhau**.

### 5.2. Cài đặt C++17

Đầu vào là một số nguyên `n` với `0 <= n <= 92`. Đầu ra là `F(n)` chính xác. Giới hạn này bảo đảm đáp án nằm trong số nguyên 64 bit có dấu.

```cpp
#include <iostream>
#include <vector>
using namespace std;

long long fib(int n, vector<long long> &memo) {
    if (memo[n] != -1) return memo[n];
    memo[n] = fib(n - 1, memo) + fib(n - 2, memo);
    return memo[n];
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> memo(n + 1, -1);
    memo[0] = 0;
    if (n >= 1) memo[1] = 1;

    cout << fib(n, memo) << '\n';
}
```

Giá trị `-1` hợp lệ để biểu diễn “chưa tính” ở đây vì mọi số Fibonacci đang xét đều không âm. Hai trường hợp cơ sở được điền sẵn, nên hàm không truy cập chỉ số âm.

Có `n + 1` trạng thái. Mỗi trạng thái chưa có kết quả chỉ thực hiện một phép cộng và tối đa hai lần gọi đến các trạng thái phụ thuộc. Tính cả các lần tra cứu kết quả đã có, tổng thời gian là `O(n)`, bộ nhớ bảng là `O(n)`, độ sâu đệ quy là `O(n)`.

Phân tích trên coi phép cộng số nguyên 64 bit là thao tác hằng số và dùng đúng miền `n <= 92`. Nếu muốn tính Fibonacci chính xác với `n` lớn bằng số nguyên nhiều chữ số, chi phí số học cũng tăng; không được tiếp tục xem mọi phép cộng là `O(1)` mà không nêu mô hình tính toán.

### 5.3. Quy hoạch động từ dưới lên

Cùng đồ thị phụ thuộc có thể được tính theo thứ tự `0, 1, 2, ..., n`, vì mỗi trạng thái chỉ cần những chỉ số nhỏ hơn.

Nếu chỉ cần `F(n)`, hai giá trị gần nhất là đủ:

```cpp
long long fibBottomUp(int n) {
    if (n == 0) return 0;
    long long previous = 0; // F(0)
    long long current = 1;  // F(1)

    for (int i = 2; i <= n; ++i) {
        long long next = previous + current;
        previous = current;
        current = next;
    }
    return current;
}
```

Đoạn hàm này vẫn dùng giả thiết `0 <= n <= 92`. Nó có thời gian `O(n)`, bộ nhớ bổ sung `O(1)`, không tạo ngăn xếp đệ quy theo `n`.

Vì chỉ giữ hai giá trị gần nhất, hàm không còn cung cấp tức thì mọi `F(i)` đã đi qua. Nếu nhiệm vụ yêu cầu in cả dãy hoặc trả lời nhiều truy vấn ngẫu nhiên, việc giữ một bảng đầy đủ có thể phù hợp hơn.

### 5.4. Ghi nhớ không phải luôn là lời giải nhanh nhất có thể

Đổi từ đệ quy trực tiếp sang ghi nhớ giảm thời gian từ hàm mũ xuống tuyến tính cho cách khai triển này. Điều đó không chứng minh `O(n)` là tốt nhất trong mọi mô hình.

Với các yêu cầu khác, chẳng hạn `n` rất lớn và chỉ cần kết quả theo một mô-đun, có thể khai thác công thức nhân đôi nhanh hoặc lũy thừa ma trận. Bài học ở đây là ghi nhớ loại bỏ việc tính lại trạng thái; nó không tự khám phá một công thức toán học mới.

## 6. Công thức chi phí đúng cho quy hoạch động

Một quy tắc thực hành là:

```text
Thời gian ≈ số trạng thái được tính × chi phí xử lý một trạng thái
```

Cần dùng quy tắc này cẩn thận. Nếu các trạng thái có số chuyển khác nhau, cách phát biểu chính xác hơn là cộng chi phí xử lý và duyệt phụ thuộc trên mọi trạng thái được đạt tới.

Nếu đồ thị trạng thái có `V` nút và `E` cạnh phụ thuộc, mỗi nút chỉ tính một lần, mỗi cạnh chỉ được xét số lần hằng số, và các thao tác trên trạng thái đều `O(1)`, thì thời gian là `O(V + E)`.

Nhưng còn những chi phí khác cần cộng vào:

- Sao chép chuỗi hoặc vector khi truyền tham số.
- Tạo khóa lưu nhớ, chẳng hạn xây cả một chuỗi dài làm khóa.
- Tra cứu bảng băm hoặc cây có thứ tự.
- Một chuyển trạng thái phải giải thêm một bài toán không có chi phí hằng số.
- Số học trên số nguyên nhiều chữ số.

Với bảng mảng có chỉ số nguyên nhỏ, truy cập thường được phân tích là `O(1)`. Với `map`, một lần tra cứu có chi phí `O(log V)`. Bảng băm thường cho thời gian kỳ vọng hằng số trong điều kiện thích hợp, không phải một bảo đảm giống hệt truy cập mảng.

Trong Fibonacci, mỗi trạng thái có tối đa hai cạnh phụ thuộc, nên cả số trạng thái lẫn số cạnh đều là `O(n)`. Đó là lý do tổng thời gian tuyến tính; không phải chỉ vì chương trình có thêm một mảng `memo`.
## 7. Trạng thái lặp không chỉ có một chỉ số: dãy con chung dài nhất

### 7.1. Bài toán và trạng thái

Cho hai chuỗi `A`, `B`. Một dãy con được tạo bằng cách bỏ đi một số ký tự, giữ nguyên thứ tự của các ký tự còn lại; các ký tự không cần liên tiếp. Cần tìm độ dài dãy con chung dài nhất, thường gọi là LCS.

Đặt:

```text
L(i, j) = độ dài LCS của hai hậu tố A[i..m) và B[j..n)
m = độ dài A
n = độ dài B
```

Hai chuỗi gốc cố định, nên cặp `(i, j)` đủ xác định hai hậu tố. Không cần lưu chính các hậu tố thành những chuỗi sao chép riêng.

Trường hợp cơ sở:

```text
L(m, j) = 0
L(i, n) = 0
```

Nếu một chuỗi đã hết thì không còn ký tự chung để chọn.

Công thức:

```text
Nếu A[i] == B[j]:
    L(i, j) = 1 + L(i + 1, j + 1)

Nếu A[i] != B[j]:
    L(i, j) = max(L(i + 1, j), L(i, j + 1))
```

Khi hai ký tự đầu khác nhau, chúng không thể được ghép thành cùng một ký tự chung. Một lời giải phải bỏ qua ít nhất một phía, nên thử hai trường hợp bao phủ lời giải tối ưu.

Khi hai ký tự đầu giống nhau, tồn tại một LCS ghép cặp hai ký tự ấy. Có thể đưa lần ghép đầu tiên của ký tự chung này về hai vị trí đầu mà không ảnh hưởng phần phía sau. Sau khi ghép, bài toán còn lại là hai hậu tố bắt đầu tại `i + 1`, `j + 1`.

### 7.2. Cùng một cặp chỉ số xuất hiện từ nhiều hướng

Ở một vùng mà các ký tự đang xét khác nhau, ta có:

```text
L(i, j)
├── L(i + 1, j)
│   └── có thể cần L(i + 1, j + 1)
└── L(i, j + 1)
    └── có thể cần L(i + 1, j + 1)
```

Cả hai nhánh cùng yêu cầu `L(i + 1, j + 1)`. Khi sự phân nhánh tiếp tục trên nhiều vị trí, đệ quy trực tiếp có thể lặp lại rất nhiều bài toán con.

Có nhiều cách đi đến một cặp chỉ số nhưng chỉ có tối đa `(m + 1)(n + 1)` cặp. Ghi nhớ theo `(i, j)` biến việc xét rất nhiều đường đi thành việc tính một bảng có kích thước đa thức.

Một cận trên thô cho đệ quy không nhớ là `O(2^(m+n))`: trên mỗi đường đi, tổng hai chỉ số tăng dần và có không quá `m + n` bước. Đây là cận theo cấu trúc phân nhánh, không khẳng định mọi đầu vào đều tạo đủ một cây nhị phân. Chẳng hạn, khi hai chuỗi giống hệt nhau, công thức chỉ đi theo đường chéo.

### 7.3. Phiên bản từ trên xuống

Đoạn hàm dưới đây minh họa cách nhớ. `memo` được khởi tạo bằng `-1` và hai chuỗi không đổi trong suốt quá trình.

```cpp
int lcsMemo(int i, int j,
            const string &a, const string &b,
            vector<vector<int>> &memo) {
    if (i == int(a.size()) || j == int(b.size())) return 0;

    int &answer = memo[i][j];
    if (answer != -1) return answer;

    if (a[i] == b[j]) {
        answer = 1 + lcsMemo(i + 1, j + 1, a, b, memo);
    } else {
        answer = max(
            lcsMemo(i + 1, j, a, b, memo),
            lcsMemo(i, j + 1, a, b, memo)
        );
    }
    return answer;
}
```

Mỗi trạng thái có tối đa hai phụ thuộc, nên thời gian là `O(mn)` trong trường hợp xấu nhất. Bảng nhớ cần `O(mn)` bộ nhớ. Độ sâu lời gọi có thể là `O(m + n)`; giới hạn ngăn xếp của môi trường chấm vẫn cần được xem xét.

Giá trị LCS có thể bằng `0`. Do đó không nên dùng điều kiện “ô nhớ khác 0 thì đã tính” nếu `0` cũng là giá trị mặc định biểu diễn chưa tính. Cách ấy có thể khiến các trạng thái kết quả 0 bị tính lại liên tục. Dùng `-1` như trên, hoặc một mảng đánh dấu riêng, sẽ phân biệt được hai tình trạng.

### 7.4. Phiên bản từ dưới lên hoàn chỉnh bằng C++17

Ta tính các chỉ số từ lớn về nhỏ để `L(i + 1, j)`, `L(i, j + 1)` và `L(i + 1, j + 1)` đều đã sẵn sàng.

Chương trình dưới đây nhận hai chuỗi không rỗng, không có khoảng trắng, mỗi chuỗi dài không quá `2000`; in độ dài LCS.

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string a, b;
    cin >> a >> b;
    int m = int(a.size());
    int n = int(b.size());

    vector<vector<int>> dp(m + 1, vector<int>(n + 1, 0));

    for (int i = m - 1; i >= 0; --i) {
        for (int j = n - 1; j >= 0; --j) {
            if (a[i] == b[j]) {
                dp[i][j] = 1 + dp[i + 1][j + 1];
            } else {
                dp[i][j] = max(dp[i + 1][j], dp[i][j + 1]);
            }
        }
    }

    cout << dp[0][0] << '\n';
}
```

Thời gian là `O(mn)`, bộ nhớ bảng là `O(mn)`. Với hai độ dài cùng bằng `2000`, bảng có `2001 * 2001` ô kiểu `int`; cần đối chiếu dung lượng này và phần quản lý container với giới hạn bộ nhớ thực tế của đề.

Nếu chỉ cần độ dài, có thể giữ hai hàng vì hàng `i` chỉ cần hàng `i + 1` và các ô bên phải của chính hàng `i`. Nếu cần dựng lại một dãy con cụ thể, việc bỏ bảng đầy đủ sẽ làm thay đổi cách truy vết; phải thiết kế bước dựng lại cùng với phương án tiết kiệm bộ nhớ.

### 7.5. Vì sao không lưu theo i hoặc theo tổng i + j?

`L(i, j)` phụ thuộc vào cả hai hậu tố. Cùng `i` nhưng khác `j` thì phần còn lại của `B` khác nhau. Cùng `i + j` cũng không xác định được hai hậu tố.

Với `A = "ab"`, `B = "ab"`:

```text
L(0, 1) = LCS("ab", "b") = 1
L(1, 0) = LCS("b", "ab") = 1
```

Hai giá trị tình cờ bằng nhau trong ví dụ này không chứng minh có thể gộp trạng thái. Đổi thành `A = "ab"`, `B = "aa"`:

```text
L(0, 1) = LCS("ab", "a") = 1
L(1, 0) = LCS("b", "aa") = 0
```

Hai trạng thái có cùng tổng chỉ số nhưng cho kết quả khác nhau. Chỉ cần phản ví dụ ấy để bác bỏ cách lưu theo tổng `i + j`.

## 8. Hai nhánh rời nhau chưa đủ: bài nhân chuỗi ma trận

Một điểm dễ nhầm là nhìn vào **một lần chia** rồi kết luận toàn bộ lời giải không có trạng thái lặp.

Cho các ma trận `A_1, A_2, ..., A_n`, trong đó `A_i` có kích thước `d_(i-1) × d_i`. Cần đặt ngoặc để nhân toàn bộ chuỗi với ít phép nhân vô hướng nhất, giữ nguyên thứ tự ma trận.

Đặt:

```text
M(l, r) = chi phí nhỏ nhất để nhân chuỗi A_l ... A_r
M(i, i) = 0
```

Nếu phép nhân cuối ghép hai tích ở vị trí cắt `k`, ta có:

```text
M(l, r) = min theo l <= k < r của
          M(l, k) + M(k + 1, r) + d_(l-1) * d_k * d_r
```

Với một `k` cố định, hai đoạn `[l, k]` và `[k + 1, r]` rời nhau. Nhưng ta thử **nhiều** giá trị `k`. Cùng một đoạn có thể được yêu cầu lại trong các nhánh tương ứng với những cách đặt ngoặc khác nhau.

Chẳng hạn, khi tính `M(1, 4)`:

- Cắt sau ma trận 1 dẫn đến `M(2, 4)`, rồi có thể cần `M(2, 3)`.
- Cắt sau ma trận 3 dẫn đến `M(1, 3)`, rồi cũng có thể cần `M(2, 3)`.

Hai lần này đều cần cùng chi phí tối ưu của đúng đoạn từ 2 đến 3. Khác với merge sort, các đoạn sinh ra từ nhiều cách phân hoạch không tạo thành một cây phân chia duy nhất với mỗi đoạn chỉ xuất hiện một lần.

Có `O(n^2)` trạng thái đoạn. Mỗi trạng thái thử `O(n)` điểm cắt, nên DP trực tiếp có thời gian `O(n^3)`, bộ nhớ `O(n^2)`.

Ví dụ ba ma trận có kích thước lần lượt `10 × 30`, `30 × 5`, `5 × 60`:

```text
(A_1 A_2) A_3:
10 * 30 * 5 + 10 * 5 * 60 = 1500 + 3000 = 4500

A_1 (A_2 A_3):
30 * 5 * 60 + 10 * 30 * 60 = 9000 + 18000 = 27000
```

Bài toán con không phải chỉ “nhân một đoạn” mà là tìm cách đặt ngoặc tốt nhất cho đoạn đó. Có thể dùng cách chia để mô tả công thức, rồi dùng quy hoạch động để chia sẻ kết quả giữa các cách chia. Hai ý tưởng cùng phục vụ một lời giải.

## 9. Thứ tự phụ thuộc quyết định cách tính bảng

Để tính một trạng thái một lần, cần bảo đảm các trạng thái mà nó phụ thuộc đã có kết quả.

| Bài toán | Trạng thái | Đại lượng giảm khi đi tới phụ thuộc | Thứ tự tính từ dưới lên |
|---|---|---|---|
| Fibonacci | `F(n)` | `n` | Chỉ số tăng dần |
| LCS hai hậu tố | `L(i, j)` | Tổng độ dài hai hậu tố còn lại | `i`, `j` giảm dần |
| Nhân chuỗi ma trận | `M(l, r)` | Độ dài đoạn | Độ dài đoạn tăng dần |
| Merge sort | Đoạn `[l, r)` | Độ dài đoạn | Các đoạn con được xử lý trước bước trộn |

Ở các ví dụ này, phụ thuộc đi theo một đại lượng giảm nghiêm ngặt, nên không thể quay lại trạng thái ban đầu. Đồ thị phụ thuộc là đồ thị có hướng không chu trình, thường viết là DAG.

Từ trên xuống dùng đệ quy để đi theo các phụ thuộc. Từ dưới lên chọn sẵn một thứ tự hợp lệ để điền bảng. Chúng là hai cách tổ chức tính toán trên cùng cấu trúc trạng thái, khi trạng thái và công thức chuyển không thay đổi.

### 9.1. Ghi nhớ đơn giản không giải quyết chu trình phụ thuộc

Nếu một trạng thái `A` đang tính lại cần `B`, và `B` lại cần `A`, thì việc chỉ kiểm tra “đã có đáp án chưa” không làm đệ quy kết thúc. `A` chưa có đáp án để trả về vì nó vẫn đang chờ `B`.

Một mảng đánh dấu “đang thăm” có thể phát hiện chu trình, nhưng không tự cho ra giá trị đúng của hệ phụ thuộc. Bài toán có chu trình có thể cần thuật toán đồ thị, phép lặp tìm điểm cố định, thêm chiều trạng thái để tạo thứ tự hợp lệ hoặc một phương pháp khác tùy định nghĩa.

Đừng đồng nhất việc dùng DFS và một bảng giá trị với việc đã có một DP đúng.
## 10. Khi nào nên thêm ghi nhớ?

Trước khi thêm `memo`, hãy trả lời các câu hỏi theo thứ tự.

### 10.1. Có trạng thái hoàn chỉnh không?

Liệt kê mọi thông tin có thể làm thay đổi câu trả lời. Phần nào cố định cho toàn bộ bài toán có thể được giữ ngoài khóa; phần nào thay đổi giữa các lời gọi phải được phản ánh trong trạng thái hoặc được chứng minh không ảnh hưởng.

Ví dụ, trong LCS, hai chuỗi gốc được giữ cố định nên chỉ cần `(i, j)`. Nếu thay hai chuỗi sang bộ dữ liệu khác mà giữ nguyên bảng nhớ, cùng `(i, j)` không còn cùng ý nghĩa. Phải khởi tạo lại bảng hoặc thiết kế khóa chứa đúng danh tính dữ liệu cần thiết.

### 10.2. Cùng trạng thái có thật sự được yêu cầu lại không?

Vẽ cây lời gọi cho một đầu vào nhỏ, ghi đầy đủ khóa của từng nút. Những nút có khóa giống nhau là ứng viên dùng chung kết quả.

- Merge sort chuẩn: cùng độ dài xuất hiện nhiều lần, nhưng cùng cặp đoạn không xuất hiện nhiều lần.
- Fibonacci: cùng chỉ số xuất hiện qua nhiều nhánh.
- LCS: cùng cặp chỉ số có thể xuất hiện qua nhiều chuỗi quyết định bỏ ký tự.
- Nhân chuỗi ma trận: cùng đoạn xuất hiện dưới nhiều cách chọn điểm cắt ở phía trên.

Nếu chỉ có một lần dùng kết quả mỗi trạng thái, ghi nhớ không giảm số lần tính trạng thái đó.

### 10.3. Có bao nhiêu trạng thái?

Một bảng nhớ không làm nhỏ miền trạng thái. Nếu trạng thái là một tập con của `n` phần tử, có thể có `2^n` tập con khác nhau. Ghi nhớ có thể loại bỏ các đường tính lặp, nhưng thời gian và bộ nhớ vẫn có thể tăng theo hàm mũ vì bản thân số trạng thái đã quá lớn.

Ví dụ, một trạng thái gồm `(mask, last)` trong một bài tìm đường qua các đỉnh có thể có bậc `n * 2^n` cặp. Cần dựa trên giới hạn `n`, số trạng thái thực sự đạt tới và chi phí chuyển để đánh giá, không thể kết luận “đã dùng DP nên đủ nhanh”.

### 10.4. Chi phí lưu và tra cứu có hợp lý không?

Với số trạng thái lớn, bảng dày có thể vượt bộ nhớ dù chỉ một phần nhỏ được dùng. Ghi nhớ bằng cấu trúc thưa có thể tránh cấp phát các ô không đạt tới, nhưng mỗi phần tử thường có chi phí quản lý cao hơn một ô mảng.

Ngược lại, khi gần như mọi trạng thái trong một bảng chữ nhật đều cần dùng, mảng liên tục hoặc các hàng vector thường đơn giản và hiệu quả hơn một bảng băm theo cặp chỉ số.

### 10.5. Lời giải có cần đường đi hoặc cấu trúc kết quả không?

Lưu giá trị tối ưu chưa chắc đủ để dựng lại lời giải. Có thể cần lưu quyết định đã chọn hoặc lần theo các giá trị bảng sau khi tính xong.

Nếu mỗi trạng thái lưu cả một chuỗi lời giải thay vì một giá trị và dấu vết ngắn, thao tác sao chép có thể làm chi phí tăng đáng kể. Với LCS, lưu nguyên chuỗi ở mọi ô không có cùng chi phí bộ nhớ với lưu một số nguyên ở mọi ô.

## 11. Từ trên xuống và từ dưới lên: chọn theo nhu cầu thực tế

| Tiêu chí | Ghi nhớ từ trên xuống | Điền bảng từ dưới lên |
|---|---|---|
| Cách bắt đầu | Gọi trạng thái đích rồi mở các phụ thuộc cần thiết | Chọn thứ tự hợp lệ rồi tính các trạng thái |
| Trạng thái không cần dùng | Có thể không được thăm | Có thể vẫn bị tính nếu quét cả bảng |
| Ngăn xếp đệ quy | Có; phải tính độ sâu | Thường không có phần ngăn xếp tăng theo trạng thái |
| Khả năng nén bộ nhớ | Phải giữ đúng các kết quả còn có thể được dùng lại | Dễ thấy các lớp nào không còn cần dùng nếu có thứ tự đều đặn |
| Lỗi thường gặp | Thiếu khóa, quên lưu kết quả, trạng thái có chu trình | Duyệt sai chiều, ghi đè giá trị vẫn còn cần |

Đệ quy từ trên xuống thường bám sát công thức, hữu ích khi chỉ một phần miền trạng thái đạt được. Từ dưới lên thường giúp kiểm soát thứ tự và bộ nhớ, nhất là khi độ sâu đệ quy có thể lớn.

Đổi một đệ quy Fibonacci có ghi nhớ thành vòng lặp không làm thay đổi số trạng thái cần tính theo công thức đó. Nó thay đổi chi phí ngăn xếp và cách giữ các giá trị trung gian. Cũng không phải mọi đệ quy đều có thể được đổi thành hai biến như Fibonacci; khả năng ấy xuất phát từ tập phụ thuộc rất hẹp của từng trạng thái.

## 12. “Độc lập” không tự có nghĩa là chạy song song

Trong merge sort, hai nửa có thể được giải mà không cần kết quả của nhau. Điều đó cho thấy một khả năng tổ chức công việc, nhưng chương trình C++ ở trên vẫn gọi hai nhánh tuần tự.

Việc triển khai song song còn phải xét:

- Các nhánh có ghi vào cùng vùng nhớ hay không.
- Mảng phụ dùng chung được chia vùng như thế nào.
- Chi phí tạo và điều phối công việc.
- Giới hạn luồng, thư viện và tài nguyên của môi trường chấm.

Trong phạm vi giải bài thi thông thường, “độc lập” trước hết giúp thiết kế và chứng minh thuật toán. Độ phức tạp thời gian trong bài này được phân tích cho thực thi tuần tự.

Tương tự, có trạng thái lặp không đồng nghĩa hai lời gọi có thể tùy ý thay thế cho nhau khi chúng còn tạo tác dụng phụ. Một hàm thuần trả về giá trị theo khóa rất phù hợp cho lưu nhớ. Nếu hàm vừa tính giá trị vừa sửa một đối tượng dùng chung, bỏ qua lần gọi sau có thể làm mất tác dụng phụ cần thiết.

Ví dụ, không nên dùng riêng cặp `(l, r)` làm một bộ nhớ lâu dài cho một hàm sắp xếp tại chỗ nếu mảng có thể bị thay đổi tùy ý giữa các lần gọi. Cùng đoạn chỉ số sau khi dữ liệu đổi là một bài toán khác. Khi giải một bài cụ thể, phải xác định rõ dữ liệu nào cố định và điều gì là kết quả cần tái sử dụng.

## 13. Phân tích thời gian và bộ nhớ mà không nhầm cây với đồ thị

Có thể dùng quy trình sau cho một lời giải đệ quy.

### Bước 1: Ghi rõ khóa của bài toán con

Không viết chung chung “giải phần còn lại”. Hãy dùng một mô tả như `(l, r)`, `(i, capacity)` hoặc `(i, j)` và giải thích từng thành phần.

### Bước 2: Liệt kê các phụ thuộc

Với một trạng thái, nó gọi những trạng thái nào? Có vòng lặp thử mọi điểm cắt hay chỉ một cách chia cố định? Đối số giảm bao nhiêu?

Điều này phân biệt merge sort có đúng một điểm giữa với nhân chuỗi ma trận thử mọi điểm cắt.

### Bước 3: Xác định có lặp trạng thái hay không

Nếu có, đếm số trạng thái khác nhau và số phụ thuộc cần xét khi mỗi trạng thái chỉ tính một lần. Nếu chưa có ghi nhớ, vẫn phải đánh giá số lần trạng thái bị tính lại.

### Bước 4: Cộng chi phí trong từng trạng thái

Một nút merge sort phải trộn cả đoạn. Một trạng thái LCS chỉ so sánh ký tự và lấy vài giá trị bảng. Một trạng thái nhân chuỗi ma trận thử nhiều điểm cắt.

Cùng `O(n^2)` trạng thái không bảo đảm cùng thời gian nếu một bài có `O(1)` chuyển mỗi trạng thái, bài kia có `O(n)` chuyển.

### Bước 5: Tách các nguồn bộ nhớ

Ít nhất cần xét:

- Dữ liệu đầu vào và cấu trúc kết quả.
- Bảng nhớ hoặc bảng DP.
- Mảng phụ để kết hợp.
- Ngăn xếp đệ quy ở thời điểm sâu nhất.
- Những bản sao dữ liệu đang cùng tồn tại.

Bộ nhớ đỉnh là lượng cùng tồn tại tại một thời điểm. Không cộng mọi lần cấp phát trong toàn bộ quá trình như thể chúng đều được giữ đến cuối, nhưng cũng không bỏ qua những đối tượng còn sống trong các khung gọi cha.

## 14. Những lỗi nhận diện và cài đặt thường gặp

| Cách suy luận hoặc hiện tượng | Vấn đề | Cách sửa |
|---|---|---|
| “Có hai lời gọi đệ quy nên là chia để trị O(n log n)” | Chưa xét đối số giảm thế nào và có tính lại không | Viết truy hồi đúng hoặc đếm trạng thái và phụ thuộc |
| “Hai đoạn dài bằng nhau nên dùng chung kết quả” | Cùng kích thước nhưng khác dữ liệu | Mô tả khóa đầy đủ của bài toán con |
| “Mỗi lần chia được hai đoạn rời nhau nên không lặp” | Các cách chia khác nhau có thể yêu cầu cùng đoạn | Xem toàn bộ cây phân nhánh, không chỉ một điểm cắt |
| Thêm `memo` nhưng thời gian vẫn rất lớn | Có thể chưa lưu kết quả, khóa sai hoặc chi phí tạo khóa lớn | Đếm số lần tính mới, kiểm tra mọi nhánh trả về và chi phí mỗi trạng thái |
| Các trạng thái kết quả 0 bị tính lại | Dùng 0 cho cả chưa tính và đã tính bằng 0 | Chọn giá trị đánh dấu không thể là đáp án, hoặc dùng mảng đánh dấu riêng |
| Kết quả ở bộ dữ liệu sau bị ảnh hưởng bộ trước | Bảng nhớ còn giữ giá trị cho dữ liệu cũ | Xóa hoặc khởi tạo lại đúng phạm vi; dữ liệu gốc phải khớp với khóa |
| Đã nhớ nhưng vẫn tràn ngăn xếp | Ghi nhớ giảm số lần tính, không nhất thiết giảm độ sâu | Dùng thứ tự từ dưới lên hoặc tổ chức ngăn xếp tường minh phù hợp |
| Ghi nhớ trả đáp án sai sau khi thay dữ liệu | Kết quả phụ thuộc trạng thái toàn cục không nằm trong khóa | Giữ dữ liệu cố định hoặc bổ sung thông tin xác định kết quả |
| Bảng đúng nhưng vượt thời gian | Số trạng thái ít hơn cây gọi, nhưng số chuyển vẫn lớn | Tính cả số chuyển và công việc trong mỗi chuyển |

Một lỗi đặc biệt dễ bỏ sót là tính giá trị đúng rồi `return` ngay mà không gán vào `memo`. Chương trình vẫn đúng trên dữ liệu nhỏ nhưng không loại được tính toán lặp. Ngược lại, gán một ô nhớ quá sớm trước khi các phụ thuộc hoàn tất có thể khiến lời gọi khác đọc một giá trị chưa hoàn chỉnh nếu cấu trúc xử lý không được thiết kế đúng.

## 15. Tạo ca kiểm thử để nhìn thấy cấu trúc

Các kết quả sau là giá trị đối chiếu từ định nghĩa và lập luận, không phải báo cáo chạy mã hoặc kết quả nộp lên hệ thống chấm.

### 15.1. Merge sort

| Đầu vào | Đầu ra cần có | Điều cần kiểm tra |
|---|---|---|
| `[7]` | `[7]` | Trường hợp cơ sở không trộn |
| `[2, 1]` | `[1, 2]` | Chia hai phần tử và trộn |
| `[3, 1, 3, -2, 1]` | `[-2, 1, 1, 3, 3]` | Độ dài lẻ, số âm, phần tử bằng nhau |
| `[1, 2, 3, 4]` | `[1, 2, 3, 4]` | Dãy đã có thứ tự |
| `[4, 3, 2, 1]` | `[1, 2, 3, 4]` | Hai nửa cần trộn lại đầy đủ |

Ngoài kiểm tra thứ tự, cần kiểm tra đầu ra giữ đúng số lần xuất hiện của mỗi giá trị. Chỉ kiểm tra “không giảm” có thể bỏ sót lỗi làm mất hoặc nhân đôi phần tử khi trộn.

### 15.2. Fibonacci

| `n` | `F(n)` | Số lời gọi của phiên bản trực tiếp |
|---:|---:|---:|
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 2 | 1 | 3 |
| 5 | 5 | 15 |
| 10 | 55 | 177 |

Cột số lời gọi dùng công thức `2F(n + 1) - 1`. Có thể thêm bộ đếm khi tự thử trên `n` nhỏ để đối chiếu với cây gọi.

Ở phiên bản nhớ, phân biệt hai bộ đếm:

- Số lần hàm được gọi, kể cả những lần trả ngay từ bảng.
- Số lần một trạng thái chưa tính được mở ra để thực hiện công thức.

Bộ đếm thứ hai mới phản ánh trực tiếp việc mỗi trạng thái chỉ được tính mới một lần. Không nên kỳ vọng số lần gọi hàm đúng bằng số trạng thái vì các cạnh phụ thuộc vẫn có thể gọi đến một trạng thái đã có kết quả.

### 15.3. LCS

| `A` | `B` | Độ dài LCS | Ví dụ dãy con chung tối ưu |
|---|---|---:|---|
| `abc` | `abc` | 3 | `abc` |
| `abc` | `def` | 0 | Dãy rỗng |
| `aaaa` | `aa` | 2 | `aa` |
| `abcde` | `ace` | 3 | `ace` |
| `ab` | `ba` | 1 | `a` hoặc `b` |

Ca không có ký tự chung đặc biệt hữu ích khi kiểm tra cách biểu diễn “chưa tính”: nhiều trạng thái hợp lệ có kết quả 0, nên lỗi dùng 0 làm dấu chưa tính dễ bộc lộ về thời gian.

Với hai chuỗi rất ngắn, một bộ đối chiếu độc lập có thể liệt kê mọi dãy con của chuỗi ngắn hơn, kiểm tra mỗi dãy có là dãy con của chuỗi kia không, rồi lấy độ dài lớn nhất. Cách này không phù hợp cho dữ liệu lớn nhưng bám sát định nghĩa.

Các quan hệ để tự đối chiếu gồm:

```text
LCS(A, B) = LCS(B, A)
0 <= LCS(A, B) <= min(|A|, |B|)
LCS(A, A) = |A|
```

Đổi thứ tự hai chuỗi không được đổi độ dài đáp án, nhưng điều đó không cho phép gộp hai chỉ số trong bảng của hai chuỗi đã cố định. Tính đối xứng của toàn bài và tính đồng nhất của trạng thái nội bộ là hai khẳng định khác nhau.

## 16. Dùng phản hồi từ hệ thống chấm để sửa đúng chỗ

**Time Limit Exceeded với đệ quy ngắn:** kiểm tra số lần cùng trạng thái được mở lại. Một hàm chỉ vài dòng có thể tạo số lời gọi hàm mũ. Nếu ghi nhớ rồi vẫn chậm, kiểm tra khóa có đúng, mọi nhánh có lưu kết quả không, và chi phí sao chép tham số.

**Wrong Answer sau khi thêm ghi nhớ:** ưu tiên kiểm tra khóa có thiếu biến, dữ liệu toàn cục có thay đổi hay không, bảng có được xóa giữa các bộ dữ liệu không, và giá trị chưa tính có trùng với đáp án hợp lệ không.

**Runtime Error hoặc lỗi ngăn xếp:** xác định độ sâu đệ quy. Ghi nhớ LCS làm số trạng thái từ rất nhiều bản sao xuống `O(mn)`, nhưng một đường gọi vẫn có thể dài `O(m + n)`. Ghi nhớ không tự biến mọi cây gọi thành cây cân bằng.

**Memory Limit Exceeded:** tính kích thước thật của bảng và các bản sao. Với chỉ số nhỏ, lưu cả chuỗi làm khóa hoặc giữ nguyên lời giải ở mỗi ô có thể tốn hơn nhiều so với khóa số nguyên và một giá trị. Với DP từ dưới lên, xem các hàng hoặc độ dài nào còn được dùng trước khi nén bộ nhớ.

Khi sửa, giữ một ca nhỏ có thể giải tay để xác nhận giá trị, và một ca nhấn mạnh số trạng thái lặp để kiểm tra chi phí. Hai loại kiểm tra phục vụ hai câu hỏi khác nhau: chương trình có trả đúng không và có tránh được công việc lặp như dự kiến không.

## 17. Bài tập tự kiểm tra

### Câu 1

Merge sort trên mảng dài 8 xử lý hai đoạn `[0, 4)` và `[4, 8)`. Có thể dùng độ dài 4 làm khóa nhớ chung cho hai đoạn không? Vì sao?

### Câu 2

Một hàm tính Fibonacci trực tiếp có hai lời gọi `F(n - 1)` và `F(n - 2)`. Hãy giải thích vì sao không thể kết luận thời gian là `O(n log n)` từ việc có hai nhánh.

### Câu 3

Sau khi thêm ghi nhớ vào Fibonacci, vì sao tổng số lời gọi hàm có thể lớn hơn `n + 1`, dù chỉ có `n + 1` trạng thái?

### Câu 4

Trong bài LCS, lưu nhớ theo `i + j` có đúng không? Tìm một cặp trạng thái có cùng tổng chỉ số nhưng khác kết quả.

### Câu 5

Mỗi lần cắt chuỗi ma trận tạo hai đoạn rời nhau. Vì sao lời giải vẫn có trạng thái lặp khi thử mọi vị trí cắt?

### Câu 6

Một DP có `O(n^2)` trạng thái và mỗi trạng thái thử `O(n)` lựa chọn. Nếu mọi trạng thái chỉ được tính một lần, thời gian là bao nhiêu? Thêm bảng nhớ có tự giảm nó xuống `O(n^2)` không?

### Câu 7

Một hàm có bảng nhớ nhưng lời gọi `A` cần `B`, còn `B` lại cần `A`. Việc thêm cờ “đã tính” sau khi trả kết quả có đủ làm đệ quy dừng không?

## 18. Đáp án tự đối chiếu

### Câu 1

Không. Hai đoạn có thể có dữ liệu khác nhau nên kết quả sắp xếp khác nhau. Độ dài có thể được dùng trong một công thức ước lượng thời gian, nhưng không xác định kết quả của bài toán con sắp xếp. Trong cách chia merge sort chuẩn, mỗi cặp `(l, r)` chỉ được xử lý một lần nên ghi nhớ theo đoạn cũng không loại được tính toán lặp.

### Câu 2

Các đối số giảm còn `n - 1` và `n - 2`, không phải hai nửa có kích thước `n/2`. Nhiều nhánh tính lại cùng `F(k)`. Truy hồi chi phí là `T(n) = T(n - 1) + T(n - 2) + O(1)`, dẫn đến số lời gọi tăng theo hàm mũ cho phiên bản trực tiếp.

### Câu 3

Một trạng thái có thể được nhiều trạng thái khác gọi đến. Sau lần tính đầu, các lần gọi sau chỉ tra bảng rồi trả về, nhưng vẫn là lời gọi hàm. Điều được bảo đảm là mỗi trạng thái chỉ thực hiện phần tính mới một lần, không phải mỗi trạng thái chỉ được gọi một lần.

### Câu 4

Không. Với `A = "ab"`, `B = "aa"`, ta có `L(0, 1) = 1` và `L(1, 0) = 0`. Cùng tổng chỉ số 1 không xác định được hai hậu tố, nên phải giữ cả hai chỉ số.

### Câu 5

Tính rời nhau chỉ đúng cho hai nhánh của một điểm cắt cố định. Khi thử nhiều điểm cắt, các nhánh ở những cách chia khác nhau có thể yêu cầu cùng một đoạn. Ví dụ `M(2, 3)` xuất hiện qua cả `M(2, 4)` lẫn `M(1, 3)` khi khai triển `M(1, 4)`.

### Câu 6

Thời gian là `O(n^3)` theo cách chuyển đã cho. Bảng nhớ loại bỏ các lần tính lại cùng trạng thái, nhưng lần tính đầu vẫn phải xét `O(n)` lựa chọn. Muốn giảm thêm thời gian cần thay đổi cách tính chuyển hoặc chứng minh một cấu trúc giúp giảm số lựa chọn phải xét.

### Câu 7

Không. Khi `A` còn đang chờ `B`, nó chưa có kết quả hoàn chỉnh để đánh dấu đã tính; khi `B` lại gọi `A`, chu trình tiếp tục. Cần phát hiện và xử lý cấu trúc phụ thuộc phù hợp với bài toán. Một cờ phát hiện “đang tính” giúp nhận ra chu trình nhưng không tự xác định đáp án của nó.