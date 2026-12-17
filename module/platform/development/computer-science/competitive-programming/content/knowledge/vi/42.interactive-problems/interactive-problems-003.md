# Sử dụng tìm kiếm nhị phân và chia nhóm theo mô hình tương tác

Trong bài tương tác, chương trình không nhận toàn bộ dữ liệu ngay từ đầu. Nó gửi truy vấn tới bộ chấm, nhận phản hồi rồi quyết định truy vấn tiếp theo. Vì vậy, một lời giải phải đúng ở cả hai lớp: **thu hẹp được tập đáp án** và **giao tiếp đúng trong ngân sách cho phép**.

Bài này tập trung vào hai cách thu hẹp: hỏi một ngưỡng trên miền có thứ tự và hỏi một nhóm ứng viên. Hai cách đều có thể đạt số truy vấn logarithm, nhưng chỉ khi ý nghĩa phản hồi cho phép loại bỏ gần một nửa khả năng.

## 1. Bắt đầu từ tập ứng viên, không bắt đầu từ vòng lặp

Gọi `C` là tập các đáp án vẫn phù hợp với mọi phản hồi đã nhận. Một truy vấn tốt chia `C` thành các nhánh rõ nghĩa. Sau phản hồi, ta chỉ giữ nhánh chắc chắn chứa đáp án.

Ví dụ, một số bí mật `h` được chọn cố định trong `[1, N]`. Truy vấn “`h <= m` có đúng không?” tạo hai nhánh:

- Có: `h` thuộc `[1, m]`.
- Không: `h` thuộc `[m + 1, N]`.

Nếu khoảng hiện tại là `[L, R]`, phải giao hai nhánh này với khoảng hiện tại. Kết quả là `[L, m]` hoặc `[m + 1, R]`, không phải quay về toàn miền ban đầu.

Trước khi chọn thuật toán, hãy ghi rõ bốn điều:

| Câu hỏi | Điều cần xác định |
|---|---|
| Đáp án ẩn là gì? | Một số, một phần tử, hay cả tập nhiều phần tử? |
| Được hỏi gì? | Ngưỡng, đoạn liên tiếp, tập con bất kỳ, số lượng, hay phép so sánh? |
| Một phản hồi chứng minh điều gì? | Có thể loại toàn bộ nhánh nào mà không mất đáp án? |
| Ngân sách tính theo gì? | Số truy vấn, tổng số phần tử được gửi, hay cả hai? |

Không thể thay truy vấn mà đề cho bằng một truy vấn mạnh hơn. Nếu đề chỉ cho hỏi một vị trí, ta không được tự giả sử có thể hỏi một tập con.

### 1.1. Cận dưới của truy vấn nhị phân

Giả sử có `N` đáp án ban đầu, mỗi truy vấn chỉ trả lời một trong hai giá trị, phản hồi chính xác, và cần bảo đảm xác định đúng đáp án trong mọi trường hợp.

Một cây quyết định có độ sâu tối đa `Q` có nhiều nhất `2^Q` lá. Vì mỗi đáp án cần được phân biệt, điều kiện cần là:

```text
2^Q >= N
Q >= ceil(log2(N))
```

Đây mới là **điều kiện cần**. Để đạt được nó, các truy vấn hợp lệ còn phải chia tập ứng viên đủ cân bằng.

Chẳng hạn, nếu chỉ được hỏi “`h == x`?”, nhánh “không” thường chỉ loại một ứng viên. Dù phản hồi cũng có hai giá trị, ta không có ngay lời giải logarithm. Hỏi “`h <= m`?” khác vì mỗi phản hồi loại được cả một phía.

Với `N = 1`, đáp án đã biết và không cần truy vấn nào.

## 2. Tìm kiếm nhị phân bằng truy vấn ngưỡng

### 2.1. Mô hình minh họa

Ta tự quy ước một giao thức để phân tích và cài đặt:

- Có đúng một số bí mật cố định `h`, với `1 <= h <= N <= 10^9`.
- Chương trình đọc ban đầu hai số `N Q`.
- Được gửi tối đa `Q` truy vấn, mỗi truy vấn có dạng `? m`.
- Bộ chấm trả `1` nếu `h <= m`, ngược lại trả `0`.
- Phản hồi `-1` hoặc việc không đọc được dữ liệu yêu cầu chương trình dừng ngay.
- Khi xác định được `h`, in `! h`, flush rồi kết thúc. Trong mô hình này, dòng đáp án cuối không tính là truy vấn và không có phản hồi xác nhận sau đó.

Đây là giao thức minh họa, không phải cú pháp chung của mọi bài. Đề thật có thể dùng ký hiệu khác, nhiều test hoặc yêu cầu đọc kết quả sau đáp án cuối.

### 2.2. Bất biến và cách cập nhật

Duy trì bất biến:

> Trước mỗi truy vấn, `h` nằm trong đoạn đóng `[L, R]`.

Ban đầu đặt `L = 1, R = N`. Khi `L < R`, chọn:

```text
m = L + (R - L) / 2
```

Phép chia lấy phần nguyên. Khi đó `L <= m < R`, nên cả hai khoảng mới đều nhỏ hơn khoảng cũ:

- Nếu phản hồi bằng `1`, đặt `R = m`. Không bỏ `m`, vì `h = m` vẫn có thể xảy ra.
- Nếu phản hồi bằng `0`, đặt `L = m + 1`. Loại `m`, vì đã biết `h > m`.

Dừng tại `L == R`. Bất biến bảo đảm giá trị duy nhất còn lại chính là `h`.

Đừng ghép công thức trung điểm của một biến thể với điều kiện dừng và cách cập nhật của biến thể khác. Ví dụ, dùng trung điểm làm tròn xuống nhưng cập nhật `L = m` có thể làm vòng lặp đứng yên khi `R = L + 1`.

### 2.3. Lần theo một phiên tương tác

Với `N = 13` và số bí mật `h = 12`:

| Lần hỏi | Khoảng trước khi hỏi | Truy vấn | Phản hồi | Khoảng còn lại |
|---|---|---|---|---|
| 1 | `[1, 13]` | `? 7` | `0` | `[8, 13]` |
| 2 | `[8, 13]` | `? 10` | `0` | `[11, 13]` |
| 3 | `[11, 13]` | `? 12` | `1` | `[11, 12]` |
| 4 | `[11, 12]` | `? 11` | `0` | `[12, 12]` |

Sau đó gửi `! 12`. Không cần hỏi thêm “có đúng là 12 không?”: bất biến đã chứng minh đáp án.

### 2.4. Chứng minh và giới hạn truy vấn

**Tính đúng.** Đoạn ban đầu chứa `h`. Nếu `h <= m`, đoạn `[L, m]` chứa `h`; nếu `h > m`, đoạn `[m + 1, R]` chứa `h`. Vì vậy, cập nhật luôn giữ bất biến. Mỗi bước giảm số ứng viên và quá trình kết thúc ở một ứng viên đúng.

**Số truy vấn.** Một đoạn có `s > 1` phần tử được chia thành hai đoạn có kích thước không quá `ceil(s / 2)`. Sau tối đa `ceil(log2(N))` truy vấn, chỉ còn một ứng viên.

Một vài mốc kiểm tra:

| `N` | Số truy vấn tối đa |
|---|---|
| 1 | 0 |
| 2 | 1 |
| 8 | 3 |
| 9 | 4 |
| `10^9` | 30 |

Thời gian tính toán tại chương trình là `O(log N)`, bộ nhớ phụ `O(1)`. Thời gian chờ phản hồi còn phụ thuộc bộ chấm, nên số truy vấn thường là ràng buộc quan trọng hơn số phép tính.

### 2.5. Cài đặt C++17 cho đúng giao thức minh họa

```cpp
#include <bits/stdc++.h>
using namespace std;

int usedQueries = 0;
int queryLimit = 0;

int ask(long long m) {
    if (usedQueries >= queryLimit) {
        // Khong gui mot truy van vuot ngan sach.
        exit(0);
    }

    ++usedQueries;
    cout << "? " << m << endl;  // endl: xuong dong va flush.

    int answer;
    if (!(cin >> answer)) exit(0);
    if (answer == -1) exit(0);
    if (answer != 0 && answer != 1) exit(0);
    return answer;
}

int neededQueries(long long n) {
    int q = 0;
    // Sau mot truy van, truong hop xau nhat con ceil(n / 2).
    while (n > 1) {
        n = n / 2 + n % 2;
        ++q;
    }
    return q;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long n;
    if (!(cin >> n >> queryLimit)) return 0;
    if (n < 1 || n > 1000000000LL || queryLimit < 0) return 0;
    if (neededQueries(n) > queryLimit) return 0;

    long long left = 1, right = n;
    while (left < right) {
        long long mid = left + (right - left) / 2;
        int answer = ask(mid);

        if (answer == 1) {
            right = mid;
        } else {
            left = mid + 1;
        }
    }

    cout << "! " << left << endl;
    return 0;
}
```

Kiểm tra ngân sách đầu chương trình giúp phát hiện rằng chiến lược không đủ khả năng bảo đảm thành công với dữ liệu đang dùng. Dừng im lặng ở nhánh bảo vệ không phải một lời giải thay thế cho đề có ngân sách quá nhỏ. Trong một lời giải hợp lệ, ta phải chứng minh nhánh đó không xảy ra trên dữ liệu hợp lệ của đề.

Hàm `neededQueries` không dùng `log2` số thực, tránh lỗi làm tròn quanh lũy thừa của hai.

## 3. Chia nhóm khi ứng viên không có thứ tự số học

### 3.1. Mô hình “có đúng một phần tử đặc biệt”

Giả sử có `N` mã định danh phân biệt, trong đó đúng một mã là đặc biệt. Được hỏi một tập con `S` và nhận:

```text
1 neu phan tu dac biet nam trong S
0 neu phan tu dac biet khong nam trong S
```

Tập ứng viên `C` không cần được sắp xếp theo giá trị. Ta chia nó thành hai nhóm rời nhau:

```text
C = A hop B
A giao B = rong
|A| = floor(|C| / 2)
|B| = ceil(|C| / 2)
```

Hỏi nhóm `A`:

- Nếu nhận `1`, giữ `A`.
- Nếu nhận `0`, giữ `B`.

Lý do nhánh thứ hai đúng là phần tử đặc biệt chắc chắn còn nằm trong `C`. “Không thuộc `A`” được hiểu là “thuộc `C \ A`”, không phải toàn bộ vũ trụ ngoài `A`.

Một số điều kiện không được bỏ qua:

1. Có **đúng một** phần tử cần tìm trong tập hiện tại.
2. Các nhóm tạo thành một phân hoạch: không chồng lặp và không bỏ sót.
3. Truy vấn tập con như vậy được đề cho phép.
4. Phản hồi phản ánh chính xác việc phần tử đặc biệt có nằm trong nhóm hay không.

Đây là tìm kiếm nhị phân trên **không gian ứng viên**, không nhất thiết trên giá trị của phần tử.

### 3.2. Ví dụ với mã không có thứ tự

Danh sách ban đầu là:

```text
[42, 7, 90, 13, 65, 21, 8]
```

Giả sử mã đặc biệt là `21`:

| Lần hỏi | Nhóm được hỏi | Phản hồi | Ứng viên còn lại |
|---|---|---|---|
| 1 | `[42, 7, 90]` | `0` | `[13, 65, 21, 8]` |
| 2 | `[13, 65]` | `0` | `[21, 8]` |
| 3 | `[21]` | `1` | `[21]` |

Mã số không có tính đơn điệu nào ở đây. Điều làm chiến lược đúng là ý nghĩa truy vấn thành viên và việc chia gần đều số lượng ứng viên.

### 3.3. Biểu diễn bằng một lát cắt của mảng

Không cần sao chép vector sau mỗi phản hồi. Giữ nguyên mảng `ids`, dùng khoảng nửa mở `[lo, hi)` để biểu diễn các ứng viên còn lại.

Khi số ứng viên lớn hơn một:

```text
k = floor((hi - lo) / 2)
A = ids[lo .. lo + k)
B = ids[lo + k .. hi)
```

Hỏi `A`. Nhận `1` thì đặt `hi = lo + k`; nhận `0` thì đặt `lo = lo + k`. Khi `hi - lo == 1`, đáp án là `ids[lo]`.

Điểm cần phân biệt: `lo` và `hi` là vị trí trong danh sách, không phải giá trị nhỏ nhất và lớn nhất của mã.

### 3.4. Cài đặt C++17 cho truy vấn nhóm

Giao thức minh họa thứ hai:

- Đọc `N Q`, sau đó đọc `N` mã phân biệt trong khoảng `[1, 10^9]`; `1 <= N <= 200000`.
- Có đúng một mã đặc biệt cố định trong danh sách.
- Một truy vấn có dạng `? k id1 id2 ... idk`, với `k >= 1`.
- Phản hồi `0`, `1`, `-1` có ý nghĩa như mô hình nhóm ở trên.
- Chỉ giới hạn số truy vấn là `Q`; chưa đặt thêm giới hạn tổng độ dài các nhóm.
- Kết thúc bằng `! id`, không chờ xác nhận và dòng này không tính là truy vấn.

Chương trình dưới đây độc lập với chương trình ngưỡng ở phần trước:

```cpp
#include <bits/stdc++.h>
using namespace std;

int usedQueries = 0;
int queryLimit = 0;

int neededQueries(int n) {
    int q = 0;
    while (n > 1) {
        n = n / 2 + n % 2;
        ++q;
    }
    return q;
}

int askGroup(const vector<int>& ids, int begin, int end) {
    // Hoi lat cat nua mo [begin, end).
    if (begin >= end || usedQueries >= queryLimit) exit(0);
    ++usedQueries;

    cout << "? " << end - begin;
    for (int i = begin; i < end; ++i) {
        cout << ' ' << ids[i];
    }
    cout << endl;

    int answer;
    if (!(cin >> answer)) exit(0);
    if (answer == -1) exit(0);
    if (answer != 0 && answer != 1) exit(0);
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n >> queryLimit)) return 0;
    if (n < 1 || n > 200000 || queryLimit < 0) return 0;

    vector<int> ids(n);
    for (int& id : ids) {
        if (!(cin >> id)) return 0;
    }
    if (neededQueries(n) > queryLimit) return 0;

    int lo = 0, hi = n;
    while (hi - lo > 1) {
        int cut = lo + (hi - lo) / 2;
        int answer = askGroup(ids, lo, cut);

        if (answer == 1) {
            hi = cut;
        } else {
            lo = cut;
        }
    }

    cout << "! " << ids[lo] << endl;
    return 0;
}
```

### 3.5. Ít truy vấn không đồng nghĩa ít dữ liệu gửi

Số truy vấn của chiến lược nhóm vẫn tối đa `ceil(log2(N))`, nhưng mỗi truy vấn có thể in nhiều mã.

Với cách luôn hỏi nhóm nhỏ hơn hoặc bằng nửa trong code trên, tổng số mã được in không quá `N - 1`:

- Mỗi lần hỏi `k = floor(s / 2)` mã.
- Nếu giữ nhóm được hỏi, số ứng viên bị bỏ là `ceil(s / 2) >= k`.
- Nếu giữ nhóm còn lại, số ứng viên bị bỏ đúng bằng `k`.
- Tổng số ứng viên bị bỏ trong cả quá trình là `N - 1`.

Vì thế, tổng số mã gửi không vượt tổng số ứng viên bị bỏ. Với `N = 8`, có thể phải gửi lần lượt `4 + 2 + 1 = 7` mã dù chỉ dùng ba truy vấn.

Chi phí của chương trình nhóm:

- Số truy vấn: `O(log N)`.
- Đọc đầu vào và tổng số mã được in: `O(N)`.
- Bộ nhớ lưu danh sách: `O(N)`; bộ nhớ phụ ngoài danh sách: `O(1)`.

Nếu đề giới hạn tổng số phần tử được hỏi, số byte giao tiếp hoặc kích thước từng nhóm, phải kiểm tra riêng. Đạt giới hạn số truy vấn chưa đủ để kết luận lời giải hợp lệ.

## 4. Khi có nhiều phần tử đặc biệt: không được giữ một nhánh tùy ý

Giả sử phản hồi là “nhóm này có **ít nhất một** phần tử đặc biệt”, và có thể tồn tại nhiều phần tử đặc biệt.

Với `C = {1, 2, 3, 4}`, hai phần tử đặc biệt là `1` và `4`. Hỏi `A = {1, 2}` nhận `1`. Điều này chứng minh `A` có phần tử đặc biệt, nhưng **không chứng minh** `B = {3, 4}` không có.

Nếu mục tiêu là tìm tất cả phần tử đặc biệt, bỏ `B` sẽ mất đáp án `4`.

Cần phân biệt hai mục tiêu:

- **Tìm một phần tử đặc biệt bất kỳ:** nếu đã biết tập ban đầu không rỗng phần tử đặc biệt, có thể tiếp tục giữ một nhóm chắc chắn có ít nhất một phần tử. Khi hỏi nửa đầu được `1`, giữ nó; nếu được `0`, giữ nửa còn lại.
- **Tìm tất cả phần tử đặc biệt:** một nhóm dương tính không cho phép bỏ nhóm bên kia. Phải quản lý nhiều nhánh.

Như vậy, giả thiết “đúng một” đủ cho mô hình một đáp án ở phần 3; khi nới giả thiết, phải xem lại **mục tiêu** chứ không chỉ sửa vòng lặp.

### 4.1. Chia nhóm đệ quy để tìm tất cả

Với truy vấn `any(S)` cho biết nhóm `S` có phần tử đặc biệt hay không, một thuật toán cơ bản là:

```text
found = danh sach rong

collect(S):
    neu any(S) == 0:
        return

    neu |S| == 1:
        them phan tu duy nhat cua S vao found
        return

    chia S thanh hai nhom khong rong, gan bang nhau A va B
    collect(A)
    collect(B)

collect(toan bo tap)
tra found theo giao thuc dap an cuoi cua de
```

Đây là giả mã thuật toán, không quy định cú pháp giao tiếp. Hàm `any` vẫn phải kiểm tra ngân sách và dừng khi bộ chấm báo lỗi.

Tính đúng dựa trên hai điều:

- Nhóm âm tính không chứa phần tử cần tìm, nên bỏ cả nhóm là an toàn.
- Nhóm dương tính được tách thành hai phần phủ hết nhóm cũ; tiếp tục xét cả hai sẽ không bỏ sót.

Nếu có `K` phần tử đặc biệt và chiều cao cây chia cân bằng là `H = ceil(log2(N))`, có thể chặn số truy vấn của giả mã này như sau:

- Toàn cây chia tới từng phần tử có `2N - 1` nút; không thể hỏi nhiều hơn số nút đó.
- Mỗi nút trong dương tính có ít nhất một phần tử đặc biệt ở dưới nó.
- Mỗi phần tử đặc biệt có nhiều nhất `H` tổ tiên là nút trong. Vì vậy có không quá `KH` nút trong dương tính.
- Chỉ các nút trong dương tính mới sinh hai lời gọi con. Tính thêm truy vấn gốc, số truy vấn không quá `1 + 2KH`.

Do đó, với `K >= 1`, một cận trên là:

```text
min(2N - 1, 1 + 2K * ceil(log2(N)))
```

Với `K = 0`, thuật toán hỏi toàn tập một lần rồi dừng. Thuật toán không cần biết trước `K`; tham số này dùng để phân tích. Đây là một chiến lược cơ bản, không khẳng định tối ưu cho mọi ngân sách.

Nếu phản hồi cho biết **số lượng** phần tử đặc biệt thay vì chỉ có/không, đó là mô hình mạnh hơn. Biết tổng số trong `C` là `t`, hỏi `A` được `a`, ta suy ra `B` có `t - a` phần tử. Có thể bỏ nhóm có số lượng bằng không, nhưng chỉ được dùng phép suy ra này khi đề thực sự cung cấp dữ kiện về số lượng.

## 5. Chọn chiến lược theo đúng mô hình

| Mô hình được phép | Chiến lược phù hợp | Điều kiện quyết định |
|---|---|---|
| Hỏi `h <= m` | Tìm kiếm nhị phân trên khoảng giá trị | Phản hồi cho biết đúng phía chứa `h` |
| Hỏi một tập có chứa mã bí mật duy nhất | Chia đôi danh sách ứng viên | Được hỏi tập con hợp lệ và còn đúng một đáp án |
| Hỏi tập có phần tử đặc biệt, chỉ cần tìm một | Giữ một nhánh chắc chắn dương tính | Ban đầu biết có ít nhất một phần tử |
| Hỏi tập có phần tử đặc biệt, cần tìm tất cả | Chia nhóm, giữ đủ các nhánh có thể dương tính | Không suy ra bên kia âm tính từ một phản hồi dương tính |
| Chỉ hỏi `h == x` | Không tự áp dụng cận trên logarithm | Phản hồi “không” chỉ loại một giá trị |

Tính đơn điệu phải được chứng minh từ định nghĩa truy vấn. Với ngưỡng, hàm `f(m) = [h <= m]` có dạng một dãy `0` rồi một dãy `1`, nên có thể tìm vị trí `1` đầu tiên. Với truy vấn nhóm, tính đơn điệu theo giá trị mã không cần thiết; ta dùng quan hệ thành viên của tập.

Nếu đối tượng ẩn thay đổi giữa các truy vấn, phản hồi có thể sai, hoặc bộ chấm có quy tắc thích nghi riêng, các chứng minh trên không tự động áp dụng. Phải dùng đúng cam kết mà đề cung cấp.

## 6. Lỗi giao tiếp có thể phá một thuật toán đúng

### 6.1. Quên flush

Sau khi in truy vấn, chương trình phải đẩy dữ liệu ra cho bộ chấm trước khi chờ phản hồi. Nếu hai phía cùng chờ, chương trình có thể bị báo quá thời gian hoặc không hoạt động.

Với `cin.tie(nullptr)`, không nên dựa vào việc đọc `cin` để tự flush `cout`. Có thể dùng:

```cpp
cout << "? " << mid << '\n' << flush;
// Hoac:
cout << "? " << mid << endl;
```

Một ký tự xuống dòng đơn thuần không phải cam kết flush trong trường hợp này.

### 6.2. Đọc tiếp sau phản hồi lỗi

Trong hai giao thức minh họa, `-1` không phải “không”, cũng không phải một phần tử dữ liệu mới. Phải dừng toàn chương trình ngay. Tương tự, nếu việc đọc thất bại, không dùng một giá trị phản hồi cũ để cập nhật tập ứng viên.

Trong đề thật, hãy đọc chính xác quy định báo lỗi. Không tự áp đặt rằng mọi đề đều dùng `-1`.

### 6.3. In thông tin phụ vào stdout

Bộ chấm phân tích stdout như giao thức. Những dòng như `mid = 17` có thể bị hiểu là một truy vấn sai. Nhật ký phát triển nên đi vào stderr và vẫn cần kiểm tra quy định hệ thống chấm.

### 6.4. Hỏi thừa khi đã biết đáp án

Với một ứng viên còn lại, không cần truy vấn xác nhận nếu giao thức cho phép trả đáp án trực tiếp. Một truy vấn thừa có thể vượt ngân sách sát giới hạn.

### 6.5. Dùng sai quy ước khoảng

- Khoảng đóng `[L, R]` có `R - L + 1` phần tử.
- Khoảng nửa mở `[lo, hi)` có `hi - lo` phần tử.

Hai cài đặt trong bài cố ý dùng hai quy ước để phù hợp cách biểu diễn. Không sao chép điều kiện dừng giữa chúng mà bỏ qua sự khác biệt này.

## 7. Tự kiểm thử chiến lược trước khi gửi lên hệ thống chấm

Kiểm thử bài tương tác nên tách thành hai lớp.

### 7.1. Lớp thuật toán: thay bộ chấm bằng hàm mô phỏng

Với bài ngưỡng, hàm mô phỏng chỉ cần trả `h <= m`. Có thể thử mọi `h` với những `N` nhỏ để kiểm tra đồng thời bất biến, đáp án và ngân sách.

Đoạn C++ dưới đây dành cho kiểm thử offline, không ghép vào chương trình tương tác nộp bài:

```cpp
int need(int n) {
    int q = 0;
    while (n > 1) {
        n = n / 2 + n % 2;
        ++q;
    }
    return q;
}

void testSmallThresholds() {
    for (int n = 1; n <= 100; ++n) {
        for (int hidden = 1; hidden <= n; ++hidden) {
            int left = 1, right = n, used = 0;

            while (left < right) {
                assert(left <= hidden && hidden <= right);

                int mid = left + (right - left) / 2;
                assert(left <= mid && mid < right);

                bool answer = hidden <= mid;
                ++used;
                if (answer) right = mid;
                else left = mid + 1;
            }

            assert(left == hidden);
            assert(used <= need(n));
        }
    }
}
```

Khi dùng đoạn kiểm thử, cần có `#include <cassert>` hoặc header tương đương và gọi hàm từ chương trình kiểm thử riêng.

Với bài nhóm, làm tương tự: thử mỗi vị trí làm phần tử đặc biệt, phản hồi dựa trên việc phần tử đó nằm trong lát cắt được hỏi. Theo dõi cả số truy vấn lẫn tổng số mã gửi. Dùng thêm các danh sách có mã xáo trộn để phát hiện việc vô tình dựa vào thứ tự giá trị.

Các trường hợp quan trọng:

- `N = 1`: không hỏi, trả phần tử duy nhất.
- `N = 2`: một truy vấn phải đủ.
- `N` ngay trước, bằng và ngay sau lũy thừa của hai.
- Đáp án ở đầu, cuối và ngay tại trung điểm.
- Nhánh được giữ luôn là nhánh lớn hơn, để thử giới hạn xấu nhất.
- Với nhiều phần tử đặc biệt: không có phần tử nào, có một, có ở cả hai nửa và tất cả đều đặc biệt.

### 7.2. Lớp giao thức: mô phỏng hai tiến trình

Hàm mô phỏng không phát hiện được lỗi quên flush hoặc in sai cú pháp. Một interactor cục bộ cần:

1. Gửi đúng phần dữ liệu khởi tạo.
2. Đọc từng truy vấn sau khi chương trình giải gửi nó.
3. Kiểm tra cú pháp, miền giá trị, kích thước nhóm, mã lặp và ngân sách.
4. Chỉ gửi phản hồi sau truy vấn hợp lệ.
5. Kiểm tra đáp án cuối và từ chối truy vấn phát sinh sau khi kết thúc.

Thử riêng tình huống bộ chấm trả lỗi hoặc đóng luồng để kiểm tra chương trình có dừng ngay không. Không thử bằng một tệp chứa sẵn toàn bộ phản hồi rồi kết luận giao tiếp đã đúng: phản hồi thực phải phụ thuộc vào chính truy vấn mà chương trình gửi.

Khi đọc kết quả chấm, cần phân biệt:

- Sai đáp án: có thể do loại mất ứng viên hoặc đọc sai ý nghĩa phản hồi.
- Vượt giới hạn truy vấn: tính lại cận trên xấu nhất, kể cả truy vấn khởi tạo/xác nhận nếu đề tính chúng.
- Quá thời gian hoặc không hoạt động: kiểm tra flush, thứ tự đọc/ghi và việc chờ một phản hồi mà đề không hứa gửi.
- Truy vấn không hợp lệ: kiểm tra chỉ số, nhóm rỗng, mã lặp và đúng cú pháp đề.

Tên kết quả cụ thể tùy hệ thống; nhật ký tương tác cục bộ giúp tìm nguyên nhân thay vì chỉ sửa thuật toán theo phỏng đoán.

## 8. Bài tập tự luyện

### Đề bài

**Bài 1. Ngân sách sát giới hạn.** Có đúng một số bí mật trong `[1, 10^9]`. Chỉ được hỏi “`h <= m`?” và mỗi phản hồi là một bit. Với 29 truy vấn, có thể bảo đảm tìm đúng trong mọi trường hợp không? Nếu chưa, chiến lược chia đôi cần tối đa bao nhiêu?

**Bài 2. Không dựa vào giá trị mã.** Có đúng một mã đặc biệt trong danh sách `[42, 7, 90, 13, 65, 21, 8]`. Luôn hỏi nửa đầu có kích thước làm tròn xuống của tập ứng viên. Nếu mã đặc biệt là `21`, hãy viết các nhóm được hỏi, số truy vấn và tổng số mã đã gửi.

**Bài 3. Tìm tất cả.** Tập `{1, 2, ..., 16}` có hai phần tử đặc biệt là `3` và `14`. Một truy vấn cho biết một nhóm có ít nhất một phần tử đặc biệt không. Sau khi hỏi `{1, ..., 8}` và nhận `1`, vì sao chưa được bỏ `{9, ..., 16}`? Cần thay đổi cách quản lý các nhánh như thế nào?

**Bài 4. Hai loại ngân sách.** Có một mã đặc biệt trong tám mã. Chiến lược hỏi nửa nhỏ hơn được phép tối đa ba truy vấn, nhưng tổng số mã được gửi không được quá năm. Chiến lược này có thỏa cả hai ràng buộc trong trường hợp xấu nhất không? Chỉ đánh giá chiến lược đã nêu, không cần chứng minh có hay không một chiến lược khác.

### Tự đối chiếu

1. Không. `2^29 = 536870912 < 10^9`, nên cây quyết định nhị phân sâu 29 không đủ lá. Chia đôi cần tối đa 30 truy vấn vì `2^30 = 1073741824 >= 10^9`.
2. Hỏi `[42, 7, 90]` nhận `0`; hỏi `[13, 65]` nhận `0`; hỏi `[21]` nhận `1`. Cần ba truy vấn, gửi tổng `3 + 2 + 1 = 6` mã.
3. Phản hồi chỉ khẳng định nửa đầu có phần tử đặc biệt; nửa sau vẫn có thể chứa phần tử khác. Phải tiếp tục xét cả các nhánh chưa được chứng minh âm tính, chẳng hạn dùng thủ tục `collect`. Không giữ duy nhất một nhánh như bài một đáp án.
4. Không. Ba truy vấn đủ về số lượt, nhưng đường đi có độ dài nhóm `4, 2, 1` gửi tổng bảy mã, vượt giới hạn năm. Điều này chỉ bác bỏ việc dùng trực tiếp chiến lược này dưới cả hai ràng buộc.

## 9. Danh sách kiểm tra trước khi nộp

- [ ] Đã viết rõ tập ứng viên và bất biến “đáp án vẫn còn trong tập”.
- [ ] Đã chứng minh mỗi loại phản hồi cho phép bỏ đúng nhóm nào.
- [ ] Đã phân biệt tìm một phần tử với tìm tất cả.
- [ ] Đã kiểm tra nhóm được hỏi thuộc loại truy vấn mà đề cho phép.
- [ ] Đã tính số truy vấn xấu nhất bằng số nguyên, không chỉ dựa vào ca mẫu.
- [ ] Đã tính thêm độ dài nhóm hoặc chi phí dữ liệu nếu đề giới hạn.
- [ ] Đã xử lý đúng trường hợp chỉ còn một ứng viên.
- [ ] Đã flush truy vấn, đọc đúng một phản hồi và dừng khi có lỗi.
- [ ] Đã gửi đáp án cuối theo đúng giao thức, không hỏi hoặc đọc thêm tùy ý.
- [ ] Đã kiểm thử riêng logic thu hẹp và lớp giao tiếp.

Điểm cốt lõi không phải “cứ chia đôi là được”, mà là: **mỗi truy vấn phải tạo một phép chia hợp lệ, và mỗi lần bỏ ứng viên phải có bằng chứng từ phản hồi**.
