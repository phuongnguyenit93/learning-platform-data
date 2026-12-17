# Duy trì trung vị và các đại lượng theo thứ tự bằng nhiều cấu trúc

Khi một tập dữ liệu được thêm hoặc xóa liên tục, sắp xếp lại toàn bộ sau mỗi thao tác có thể quá chậm. Nhưng nếu chỉ cần trung vị và một vài tổng theo thứ tự, ta có thể chia dữ liệu thành hai nửa rồi dùng những cấu trúc riêng để quản lý mỗi phía.

Ý tưởng chính là:

- Nửa dưới giữ những phần tử nhỏ nhất và cho phép lấy phần tử lớn nhất của nó.
- Nửa trên giữ phần còn lại và cho phép lấy phần tử nhỏ nhất của nó.
- Quy tắc cân bằng kích thước đặt trung vị ở đúng biên giữa hai nửa.
- Tổng của mỗi nửa giúp tính nhanh các đại lượng như tổng khoảng cách tuyệt đối tới trung vị.

Bài học triển khai hai `multiset` trong C++17 để xử lý cửa sổ trượt có giá trị trùng và số âm. Sau đó, ta so sánh với hai heap và các cấu trúc đếm theo thứ hạng, làm rõ khả năng cũng như giới hạn của từng cách.

## 1. Trung vị nào khi số phần tử chẵn?

Sắp các lần xuất hiện hiện có thành:

\[
b_1\le b_2\le\cdots\le b_s.
\]

Đánh thứ hạng từ `1`, không phải từ `0`.

Trong bài dùng **trung vị dưới**:

\[
median=b_{\lfloor(s+1)/2\rfloor}.
\]

- `s=5`: lấy phần tử thứ `3`.
- `s=4`: lấy phần tử thứ `2`, không lấy trung bình của phần tử thứ `2` và `3`.
- `s=1`: lấy phần tử duy nhất.
- `s=0`: không có trung vị theo hợp đồng này.

Ví dụ `[1,2,9,10]` có trung vị dưới `2`, trung vị trên `9`. Một định nghĩa trung vị thống kê khác lấy trung bình `5,5`; đó là một quy ước đầu ra khác.

Phải đọc đúng định nghĩa của đề trước khi cân bằng cấu trúc. Nếu dùng trung vị dưới nhưng bộ đối chiếu tính trung bình hai số giữa, hai lời giải có thể khác nhau dù phần tổ chức dữ liệu không có lỗi.

Các giá trị trùng vẫn được tính theo số lần xuất hiện. `[2,2,8]` có ba phần tử và trung vị `2`, không phải trung vị của tập khóa phân biệt `{2,8}`.

## 2. Hai nửa cần giữ những bất biến nào?

Gọi hai đa tập là `lower` và `upper`. Chúng phải thỏa đồng thời:

1. Hợp của hai đa tập, tính cả số lần xuất hiện, bằng đúng dữ liệu hiện tại.
2. Mọi giá trị của `lower` không lớn hơn mọi giá trị của `upper`.
3. Với tổng kích thước `s`:

\[
|lower|=\lfloor(s+1)/2\rfloor,
\qquad |upper|=\lfloor s/2\rfloor.
\]

Nửa dưới có số phần tử bằng hoặc nhiều hơn nửa trên đúng một.

Khi dữ liệu không rỗng, trung vị dưới là:

\[
median=\max(lower).
\]

Đó là phần tử cuối của đúng số lượng phần tử nhỏ nhất cần giữ. Nếu chỉ cân bằng kích thước mà không giữ thứ tự giữa hai phía, kết luận này không đúng.

### Ví dụ

Dữ liệu `[1,3,-1]` có thể được giữ thành:

```text
lower = {-1, 1}
upper = {3}
```

Trung vị là `1`.

Dữ liệu `[1,2,9,10]` được giữ thành:

```text
lower = {1, 2}
upper = {9, 10}
```

Trung vị dưới là `2`. Khi cả hai phía không rỗng, điều kiện thứ tự có thể kiểm tra bằng:

\[
\max(lower)\le\min(upper).
\]

Dấu bằng là hợp lệ: cùng một giá trị có thể xuất hiện ở cả hai phía.

## 3. Chọn cấu trúc cho từng nửa

Nửa dưới cần lấy và xóa giá trị lớn nhất; nửa trên cần lấy và xóa giá trị nhỏ nhất. Cả hai còn phải hỗ trợ thêm và, trong cửa sổ trượt, xóa một bản sao của giá trị vừa rời cửa sổ.

Hai `multiset<long long>` đáp ứng các thao tác đó:

- Cho phép nhiều bản sao bằng nhau.
- Duy trì thứ tự.
- Tìm một giá trị để xóa trong thời gian logarit.
- Lấy biên bằng `begin()` hoặc `rbegin()`.

Một `set` đơn thuần sẽ làm mất số bản sao. Hai heap cũng lấy được hai biên, nhưng `priority_queue` không trực tiếp xóa một giá trị bất kỳ; phần so sánh phía sau sẽ phân tích sự khác biệt này.

Dữ liệu ở đây là đa tập các giá trị. Nếu đề còn phân biệt bản ghi theo mã, thời hạn riêng hoặc cần in chính xác chỉ số được chọn, có thể phải lưu cặp `(giá trị,mã)` thay vì chỉ giá trị.

## 4. Thêm phần tử và đưa hai nửa về đúng kích thước

Khi thêm giá trị `x`:

- Nếu `lower` rỗng hoặc `x<=max(lower)`, đưa x vào `lower`.
- Ngược lại, đưa vào `upper`.

Cách chọn phía giữ điều kiện thứ tự giữa hai nửa. Sau đó cân bằng kích thước:

- `lower` quá nhiều: chuyển phần tử lớn nhất của nó sang `upper`.
- `lower` quá ít: chuyển phần tử nhỏ nhất của `upper` sang `lower`.

Số lượng mục tiêu của `lower` là `(s+1)/2` theo phép chia nguyên.

### Vì sao chỉ chuyển phần tử ở biên?

Chuyển `max(lower)` sang `upper` không làm một phần tử lớn nằm dưới một phần tử nhỏ. Nó chính là phần tử thích hợp nhất để rời nhóm những phần tử nhỏ nhất.

Chuyển `min(upper)` sang `lower` là thao tác đối xứng. Nếu lấy một phần tử tùy ý ở giữa `upper`, có thể để một phần tử nhỏ hơn ở phía trên và phá bất biến thứ tự.

Một lần thêm làm tổng kích thước đổi đúng một, nên chỉ cần số lượng hằng số lần chuyển khi trước đó đã cân bằng. Mã có thể dùng vòng `while` để diễn đạt hợp đồng cân bằng rõ ràng.

## 5. Xóa đúng một bản sao

Để xóa giá trị x:

1. Tìm x trong `lower`; nếu có, xóa đúng iterator đó.
2. Nếu không, tìm trong `upper` rồi xóa một iterator nếu có.
3. Nếu x không có ở cả hai phía, báo không xóa hoặc xử lý theo hợp đồng.
4. Cân bằng lại kích thước.

Xóa một phần tử không làm thứ tự giữa hai phía bị đảo, nhưng có thể làm số lượng nửa dưới lệch mục tiêu. Các bước chuyển biên khôi phục kích thước mà vẫn giữ thứ tự.

### Phần tử bằng trung vị có thể nằm ở cả hai phía

Ví dụ:

```text
lower = {2, 2}
upper = {2}
```

Xóa một số `2` ở phía nào cũng tạo cùng đa tập giá trị còn lại. Tìm ở `lower` trước là một lựa chọn hợp lệ, rồi việc cân bằng sẽ đưa hai phía về đúng kích thước.

Điều này dựa vào việc các lần xuất hiện bằng nhau có thể thay thế nhau đối với trung vị và tổng trọng số đang xét. Nếu bản ghi còn có thuộc tính khác, phải giữ mã để xóa đúng đối tượng cần xóa.

### erase bằng khóa không phải xóa một bản sao

Trong `multiset`, `container.erase(x)` xóa mọi phần tử tương đương x. Muốn xóa một bản sao, dùng `find(x)` rồi `erase(iterator)`.

Lỗi này đặc biệt dễ bị che khi chỉ thử dữ liệu toàn giá trị khác nhau. Cần một ca có nhiều bản sao xuất hiện rồi lần lượt rời cửa sổ.

## 6. Giữ tổng của hai nửa để tính chi phí tuyệt đối

Đặt:

\[
S_L=\sum_{x\in lower}x,
\qquad S_U=\sum_{x\in upper}x.
\]

Mỗi lần thêm, xóa hoặc chuyển một phần tử, cập nhật cả tổng tương ứng.

Với trung vị dưới `m=max(lower)`, mọi phần tử của `lower` không vượt m, còn mọi phần tử của `upper` không nhỏ hơn m. Vì vậy:

\[
\begin{aligned}
\sum_x|x-m|
&=\sum_{x\in lower}(m-x)+\sum_{x\in upper}(x-m)\\
&=m|lower|-S_L+S_U-m|upper|.
\end{aligned}
\]

Sau khi đã giữ các tổng, chi phí được tính bằng số lượng hằng số phép toán. Không cần duyệt lại mọi phần tử của cửa sổ.

Ví dụ `lower={-1,1}`, `upper={3}`, m bằng `1`:

\[
1\cdot2-0+3-1\cdot1=4.
\]

Tổng này chính là `|-1-1|+|1-1|+|3-1|`.

### Vì sao trung vị tối thiểu hóa tổng khoảng cách tuyệt đối?

Ghép các phần tử trong dãy đã sắp thành các cặp ngoài–trong: nhỏ nhất với lớn nhất, nhỏ nhì với lớn nhì.

Với mỗi cặp `u<=v`, biểu thức `|u-t|+|v-t|` nhỏ nhất khi `t` nằm trong `[u,v]`. Các khoảng của những cặp này lồng nhau.

- Nếu s chẵn, giao của chúng là đoạn giữa hai phần tử trung tâm.
- Nếu s lẻ, còn một phần tử giữa; chọn t bằng nó đồng thời làm nhỏ nhất phần còn lại và mọi cặp.

Vì thế trung vị dưới luôn là một điểm đạt tổng khoảng cách nhỏ nhất. Khi s chẵn, không nhất thiết chỉ có một điểm tối ưu, nhưng chọn trung vị dưới khớp quy ước đầu ra.

## 7. Bài toán mẫu: trung vị và chi phí trong mỗi cửa sổ

Cho mảng `a[0..n-1]` và độ dài K. Với mỗi đoạn liên tiếp dài đúng K, in:

1. Trung vị dưới của các lần xuất hiện trong đoạn.
2. Tổng khoảng cách tuyệt đối từ các phần tử tới trung vị đó.

Giới hạn:

- `1<=n<=200000`.
- `1<=K<=n`.
- `-10^9<=a[i]<=10^9`.
- Giá trị trùng được tính đủ theo số lần xuất hiện.

Đầu vào gồm `n K`, tiếp theo là n giá trị. Đầu ra có `n-K+1` dòng, mỗi dòng `median cost`, theo thứ tự cửa sổ từ trái sang phải.

```text
Input
8 3
1 3 -1 -3 5 3 6 7

Output
1 4
-1 6
-1 8
3 8
5 3
6 4
```

Cửa sổ `[-3,5,3]` có trung vị 3, tổng khoảng cách `6+2+0=8`. Đây là chi phí để đưa mọi giá trị trong cửa sổ về một giá trị chung tối ưu theo tổng khoảng cách tuyệt đối.

Không sắp xếp toàn bộ mảng đầu vào rồi trượt, vì việc đó làm thay đổi những phần tử thuộc từng đoạn liên tiếp.
## 8. Cài đặt C++17 đầy đủ bằng hai multiset

```cpp
#include <cassert>
#include <iostream>
#include <iterator>
#include <set>
#include <vector>
using namespace std;

class MedianBag {
private:
    multiset<long long> lower;
    multiset<long long> upper;
    long long sumLower = 0;
    long long sumUpper = 0;

    void rebalance() {
        size_t total = lower.size() + upper.size();
        size_t wantedLower = (total + 1) / 2;

        while (lower.size() > wantedLower) {
            auto it = prev(lower.end());
            long long x = *it;
            lower.erase(it);
            sumLower -= x;
            upper.insert(x);
            sumUpper += x;
        }

        while (lower.size() < wantedLower) {
            auto it = upper.begin();
            long long x = *it;
            upper.erase(it);
            sumUpper -= x;
            lower.insert(x);
            sumLower += x;
        }
    }

public:
    void add(long long x) {
        if (lower.empty() || x <= *lower.rbegin()) {
            lower.insert(x);
            sumLower += x;
        } else {
            upper.insert(x);
            sumUpper += x;
        }
        rebalance();
    }

    bool eraseOne(long long x) {
        auto it = lower.find(x);
        if (it != lower.end()) {
            lower.erase(it);
            sumLower -= x;
        } else {
            auto other = upper.find(x);
            if (other == upper.end()) {
                return false;
            }
            upper.erase(other);
            sumUpper -= x;
        }
        rebalance();
        return true;
    }

    long long median() const {
        assert(!lower.empty());
        return *lower.rbegin();
    }

    long long absoluteCost() const {
        long long m = median();
        long long lowerCount = static_cast<long long>(lower.size());
        long long upperCount = static_cast<long long>(upper.size());
        return m * lowerCount - sumLower
             + sumUpper - m * upperCount;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    vector<long long> a(n);
    for (long long& value : a) {
        cin >> value;
    }

    MedianBag window;
    for (int i = 0; i < n; ++i) {
        window.add(a[i]);
        if (i >= k) {
            bool removed = window.eraseOne(a[i - k]);
            assert(removed);
        }

        if (i >= k - 1) {
            cout << window.median() << ' '
                 << window.absoluteCost() << '\n';
        }
    }
    return 0;
}
```

### Thứ tự cập nhật cửa sổ

Sau khi thêm a[i], nếu đã có nhiều hơn K phần tử thì xóa a[i-K]. Lúc xuất, cấu trúc chứa đúng các vị trí `i-K+1..i`.

Lượt trung gian có thể có K+1 phần tử, nhưng không được xuất kết quả trước bước xóa. Với `K=1`, mỗi kết quả phải là phần tử hiện tại và chi phí 0.

Giá trị cần xóa chắc chắn có một bản sao trong cấu trúc theo bất biến cửa sổ. Hàm `eraseOne` vẫn trả cờ để mô tả rõ tình huống một người dùng khác yêu cầu xóa giá trị chưa tồn tại.

Lời gọi xóa không được đặt riêng bên trong assert như:

```cpp
assert(window.eraseOne(x));
```

vì ở cấu hình bỏ assert, phép xóa bên trong có thể không được thực hiện. Mã chính gọi hàm trước, rồi mới kiểm tra cờ.

### Không gọi median trên túi rỗng

Một túi rỗng không có trung vị. `assert` trong hàm chỉ kiểm tra hợp đồng khi chế độ kiểm tra đó được bật; nó không định nghĩa một đáp án cho dữ liệu rỗng.

Bài mẫu có `K>=1`, và mỗi lần xuất đã có đúng K phần tử, nên mọi lời gọi median là hợp lệ. Nếu một bài thao tác động có thể hỏi lúc túi rỗng, phải in hoặc trả một trạng thái không có đáp án theo đề trước khi gọi hàm này.

### Kích thước container là kiểu không dấu

Với trung vị âm, viết `m * lower.size()` có thể kéo phép tính sang kiểu không dấu theo các quy tắc chuyển kiểu trên một môi trường cụ thể. Điều đó không đúng với ý nghĩa phép tính chi phí có các hạng trung gian âm.

Mã đổi số lượng sang `long long` trước khi nhân. Tất cả các tổng và tích trong công thức chi phí được thực hiện ở kiểu có dấu đủ rộng.

### Kiểu số của các tổng

Với nhiều nhất n phần tử có trị tuyệt đối không vượt `10^9`:

\[
|S_L|,|S_U|\le n\cdot10^9\le2\cdot10^{14}.
\]

Một cận đủ dùng cho tổng khoảng cách là:

\[
\sum_x|x-m|\le2n\cdot10^9\le4\cdot10^{14}.
\]

Các tích trung vị nhân số lượng cũng được chặn bởi cùng bậc. `long long` đáp ứng giới hạn; kiểu int 32 bit không đủ cho tổng dù từng a[i] nằm trong int.

Nếu đổi giới hạn, cần kiểm tra cả tổng nửa và tích trong công thức, không chỉ một khoảng cách riêng lẻ.

## 9. Lần theo các cửa sổ của ví dụ

Các đa tập trong bảng được viết theo thứ tự tăng. Mỗi dòng là trạng thái sau khi thêm phần tử mới, xóa phần tử cũ và cân bằng xong.

| Cửa sổ | lower | upper | Trung vị | Chi phí |
|---|---|---|---:|---:|
| `[1,3,-1]` | `{-1,1}` | `{3}` | 1 | 4 |
| `[3,-1,-3]` | `{-3,-1}` | `{3}` | -1 | 6 |
| `[-1,-3,5]` | `{-3,-1}` | `{5}` | -1 | 8 |
| `[-3,5,3]` | `{-3,3}` | `{5}` | 3 | 8 |
| `[5,3,6]` | `{3,5}` | `{6}` | 5 | 3 |
| `[3,6,7]` | `{3,6}` | `{7}` | 6 | 4 |

Ở bước chuyển từ `[-1,-3,5]` sang `[-3,5,3]`:

1. Thêm 3 vào upper, vì 3 lớn hơn trung vị hiện tại -1.
2. Xóa một bản sao -1 khỏi lower.
3. Lower còn thiếu một phần tử, nên chuyển min của upper là 3 xuống.
4. Cập nhật hai tổng theo cùng lần chuyển.

Chỉ sửa kích thước mà quên sửa tổng sẽ để trung vị đúng nhưng chi phí sai. Vì vậy khi kiểm tra cần so cả hai kết quả, không chỉ trung vị.

## 10. Chứng minh thuật toán cửa sổ và độ phức tạp

Ban đầu hai tập rỗng, các tổng bằng 0. Các bất biến đúng.

Thêm theo biên hiện tại không phá thứ tự. Xóa chỉ bỏ một phần tử, cũng không phá thứ tự. Cân bằng bằng các phần tử biên khôi phục đúng kích thước và giữ nguyên đa tập hợp nhất. Mọi lần sửa đều cập nhật tổng tương ứng.

Do đó sau mỗi thao tác, hai tập là hai nửa hợp lệ của dữ liệu hiện tại. Sau bước thêm và xóa của một lượt, hợp của chúng đúng bằng cửa sổ cần hỏi.

Theo kích thước nửa dưới, max(lower) là trung vị dưới. Theo thứ tự giữa hai nửa, công thức từ hai tổng cho đúng tổng khoảng cách tuyệt đối. Mỗi dòng đầu ra vì vậy đúng với một cửa sổ của đề.

### Chi phí mỗi thao tác

Một thêm hoặc xóa làm kích thước thay đổi đúng 1. Từ một trạng thái đã cân bằng, số phần tử cần chuyển qua biên là hằng số. Mỗi lần chèn hoặc tìm trên multiset có cận logarit theo số phần tử đang giữ.

Với cửa sổ K, thời gian mỗi lượt là:

\[
O(\log(K+1)).
\]

Đọc trung vị từ biên và tính chi phí từ tổng tốn O(1). Tổng thời gian là:

\[
O(n\log(K+1)).
\]

Cách viết K+1 bao gồm biên K=1. Không nhân thêm một K cho bước tính chi phí, vì mã không quét lại các phần tử.

### Bộ nhớ của cấu trúc và toàn chương trình

Hai đa tập chứa K phần tử sau mỗi lượt hoàn chỉnh, hoặc tạm K+1 trước khi xóa, nên dùng O(K) bộ nhớ cho các bản ghi. Các tổng và biến biên dùng hằng số ô.

Mã chính còn lưu mảng n phần tử để biết giá trị cũ cần xóa. Tổng bộ nhớ là O(n+K), tức O(n) theo `K<=n`.

Có thể thay mảng toàn bộ bằng một bộ đệm vòng K phần tử nếu dữ liệu được đọc tuần tự và không cần dùng lại. Khi đó dữ liệu cửa sổ cùng hai tập có thể dùng O(K) bộ nhớ. Cách tổ chức nhập xuất không thay đổi bất biến trung vị.

## 11. Hai heap phù hợp nhất khi nào?

Một cách khác giữ:

- Max-heap cho lower.
- Min-heap cho upper.

Nếu luồng chỉ thêm giá trị và hỏi trung vị, hai heap hỗ trợ trực tiếp việc lấy biên, thêm và chuyển phần tử. Cân bằng số phần tử như hai multiset, thời gian thêm có cận logarit và hỏi trung vị hằng số.

Nhưng `priority_queue` chuẩn không có thao tác tìm rồi xóa một giá trị bất kỳ. Trong cửa sổ trượt, phần tử rời cửa sổ có thể đang bị vùi sâu trong một heap.

### Xóa lười cần những thông tin nào?

Một thiết kế có thể đánh dấu những phần tử đã hết hiệu lực và chỉ thật sự pop khi chúng lên đỉnh. Khi dùng cách đó cần phân biệt:

- Kích thước vật lý: số bản ghi còn nằm trong heap.
- Kích thước hợp lệ: số bản ghi chưa bị xóa theo ý nghĩa bài toán.
- Đỉnh heap thật sự hợp lệ sau khi đã dọn các bản ghi hết hiệu lực.

Cân bằng dựa trên kích thước hợp lệ, không dựa đơn thuần vào `heap.size()`. Trước khi đọc trung vị hoặc chuyển biên, phải bảo đảm đỉnh đang dùng không phải phần tử đã bị đánh dấu xóa.

Nếu còn giữ tổng mỗi nửa, phải cập nhật tổng theo thời điểm phần tử bị loại khỏi dữ liệu hợp lệ. Không trừ lại lần thứ hai chỉ vì bản ghi vật lý sau đó mới được pop.

### Không mặc nhiên báo O(K) bộ nhớ cho mọi bản heap xóa lười

Các phần tử hết hạn nằm sâu có thể ở trong heap rất lâu. Một bản xóa lười không có tái tạo hoặc cơ chế chặn kích thước có thể tích lũy O(n) bản ghi vật lý qua toàn luồng, dù chỉ có K giá trị còn hợp lệ.

Khi đó logarit chi phí heap cũng phải đánh giá theo kích thước vật lý tương ứng, không tự thay bằng log K. Nếu cần bảo đảm theo K, phải có một cơ chế quản lý bổ sung cùng phân tích đúng của nó.

Hai multiset xóa ngay bản ghi cũ nên tránh sự nhập nhằng này trong bài mẫu. Hai heap vẫn là lựa chọn tốt cho luồng chỉ thêm hoặc khi một bản xóa lười đã được thiết kế, kiểm tra và phân tích đầy đủ.

## 12. Mở rộng hai nửa cho phần tử thứ r và tổng r phần tử nhỏ nhất

Trung vị chỉ là một thứ hạng đặc biệt. Nếu muốn phần tử nhỏ thứ r, với `1<=r<=s`, có thể giữ:

\[
|lower|=r,
\qquad \max(lower)\le\min(upper).
\]

Khi đó:

- Phần tử thứ r là max(lower).
- Tổng r phần tử nhỏ nhất là S_L.
- Tổng s-r phần tử còn lại là S_U.

Cách lưu hai nửa vẫn tính các bản sao như các phần tử riêng. Nếu giá trị tại biên xuất hiện nhiều lần, lower nhận đúng số bản sao cần cho r phần tử, không phải nhận mọi bản sao bằng biên.

### Thứ hạng thay đổi mạnh có thể làm việc cân bằng đắt

Nếu một truy vấn đổi r từ 1 lên s, phải chuyển nhiều phần tử từ upper xuống lower. Chi phí theo bản hai multiset đơn giản có thể là:

\[
O(|\Delta r|\log(s+1)).
\]

Khi r luân phiên giữa hai đầu, không có cận logarit cho mỗi truy vấn chỉ từ việc đang dùng hai cấu trúc có thứ tự.

Hai nửa phù hợp khi biên thứ hạng có quy luật đơn giản như trung vị sau mỗi thêm hoặc xóa. Nếu cần nhiều thứ hạng tùy ý, nên cân nhắc một cấu trúc đếm hoặc cây có hỗ trợ thứ hạng.
## 13. Đối chiếu một cửa sổ bằng vector sắp xếp

Với dữ liệu nhỏ, hàm đối chiếu có thể sao chép từng cửa sổ, sắp xếp và lấy phần tử trung tâm:

```cpp
#include <algorithm>
#include <cstdlib>
#include <utility>
#include <vector>
using namespace std;

pair<long long, long long>
bruteWindow(const vector<long long>& a,
           int left, int k) {
    vector<long long> values(a.begin() + left,
                             a.begin() + left + k);
    sort(values.begin(), values.end());

    long long median = values[(k - 1) / 2];
    long long cost = 0;
    for (long long x : values) {
        cost += llabs(x - median);
    }
    return {median, cost};
}
```

Hàm này dùng trung vị dưới vì chỉ số `(k-1)/2` đánh từ 0. Nó tốn `O(K log K)` cho một cửa sổ, chỉ dùng để đối chiếu trên mảng nhỏ.

Bản đối chiếu không dùng hai multiset hay tổng nửa, nên có thể phát hiện lỗi cân bằng, xóa một bản sao và cập nhật tổng. Với mỗi `left`, so cặp `(median,cost)` của hàm nhanh và hàm chậm.

### Các ca riêng cho giá trị trùng

- `[5,5,1]`, `K=2`: hai cửa sổ đều có trung vị `5` hoặc `5,1` theo đúng cửa sổ, cần xóa một lần xuất hiện mỗi lượt.
- `[2,2,2,2]`, `K=3`: lower có hai bản sao, upper một bản sao; mọi chi phí bằng 0.
- `[1,2,2,9]`, `K=3`: trung vị dưới là `2`, không phải 2.0 hay 9.
- `[0,-1,0]`, `K=2`: giá trị 0 xuất hiện hai lần ở các cửa sổ khác nhau, không được gộp thành một khóa không có tần suất.

Các ca chỉ có giá trị khác nhau thường không phát hiện nhầm `erase(x)` với `erase(iterator)`. Phải có ít nhất một ca trong đó xóa một bản sao vẫn để lại bản sao khác.

## 14. Tính chất kiểm tra kết quả

Với mỗi cửa sổ đang xét:

1. Trung vị phải là một giá trị thực sự xuất hiện trong cửa sổ.
2. Số phần tử không lớn hơn trung vị ít nhất bằng `ceil(K/2)` theo trung vị dưới.
3. Số phần tử lớn hơn trung vị không vượt `floor(K/2)`.
4. Chi phí bằng tổng khoảng cách tuyệt đối tới giá trị trung vị đã in.
5. Chi phí không âm.

Nếu có hai giá trị trung tâm khác nhau khi K chẵn, mọi điểm trong đoạn giữa chúng có thể cùng tối ưu tổng khoảng cách; bài chọn trung vị dưới để đầu ra xác định.

### Tính chất khi dịch cửa sổ

Không có quan hệ đơn điệu chung giữa các trung vị của hai cửa sổ kề nhau. Một phần tử lớn rời cửa sổ có thể làm trung vị giảm mạnh; một phần tử nhỏ rời đi có thể làm trung vị tăng.

Vì vậy không dùng con trỏ chỉ tiến trên mảng đã sắp để tìm trung vị của từng cửa sổ gốc. Cửa sổ thay đổi theo vị trí, không theo thứ tự giá trị của toàn mảng.

### Biến đổi dữ liệu

- Cộng cùng hằng số `C` vào mọi phần tử: trung vị tăng C, chi phí không đổi.
- Đổi dấu mọi phần tử: trung vị đổi dấu theo thứ tự đối xứng, chi phí không đổi.
- Nhân mọi phần tử với hệ số dương `q`: trung vị nhân q, chi phí nhân q.

Các tính chất này giúp tạo ca tương đương mới từ ca đã biết, nhưng không thay thế đối chiếu trực tiếp. Với hệ số âm, thứ tự đảo và trung vị dưới biến thành một quy ước khác; không áp dụng công thức dương một cách máy móc.

### Cận đơn giản

Trung vị nằm giữa min và max của cửa sổ. Chi phí không vượt:

\[
K\cdot(\max-min).
\]

Cận này dùng giá trị thật, không dùng số khóa phân biệt. Nó là điều kiện cần để phát hiện một phép cộng sai dấu hoặc một tổng bị cập nhật hai lần.

## 15. Các lỗi iterator và kiểu dữ liệu dễ gặp

### Lưu iterator từ multiset rồi xóa phần tử khác

Với container có thứ tự, iterator tới phần tử không bị xóa thường vẫn hợp lệ sau một thao tác xóa khác. Nhưng mã dễ trở nên khó đọc và dễ dùng nhầm iterator đã hết hiệu lực. Tìm lại theo khóa ở mỗi thao tác xóa là lựa chọn rõ ràng cho bài mẫu.

### Gọi erase(x) trong cửa sổ trùng

`erase(x)` xóa mọi bản sao, làm kích thước nửa giảm nhiều hơn một và phá cả hai tổng. Một ca toàn giá trị bằng nhau sẽ làm kết quả cửa sổ sau đó có túi rỗng hoặc sai kích thước.

### Chuyển phần tử nhưng quên cập nhật tổng

Khi chuyển `x` từ lower sang upper:

```text
sumLower -= x
sumUpper += x
```

và ngược lại theo chiều đối xứng. Trung vị lấy từ biên vẫn đúng nếu quên tổng, nên cần kiểm tra chi phí riêng.

### Dùng size_t cho số lượng rồi trừ trong công thức

Ép kích thước nửa sang kiểu có dấu trước các phép nhân và phép trừ. Đặc biệt không viết một biểu thức trộn `long long` âm với `size_t` không dấu rồi chờ kết quả là một số âm bình thường.

### Đọc `rbegin()` trên multiset rỗng

`rbegin()==rend()` khi rỗng. Chỉ gọi trung vị sau khi hợp đồng đảm bảo túi không rỗng; đối với cửa sổ K>=1 điều kiện đó đến từ số phần tử đã thêm và xóa đúng.

### Dùng `end()` như một giá trị

`lower_bound` hoặc `upper_bound` có thể trả `end()`. Không đọc `it->first` trước khi kiểm tra. Predecessor cần kiểm tra `it==begin()` trước khi `--it`.

### Dùng set khi cần mã bản ghi

Hai bản ghi có cùng giá trị nhưng mã khác nhau bị gộp nếu chỉ dùng set giá trị. Nếu xóa theo mã hoặc cần in bản ghi cụ thể, khóa nên là cặp hoặc một cấu trúc chứa mã; việc lấy trung vị theo giá trị có thể dùng comparator phù hợp nhưng phải giữ tần suất đúng.

## 16. So sánh với Fenwick hoặc segment tree theo thứ hạng

Nếu miền giá trị có thể nén và cần:

- Số phần tử nhỏ hơn hoặc bằng x.
- Phần tử thứ k.
- Tổng các phần tử trong một tiền tố giá trị.

có thể dùng Fenwick tree hoặc segment tree lưu tần suất và tổng theo hạng giá trị.

Với cửa sổ trượt, cần thêm/xóa một giá trị ở mỗi bước, rồi tìm hạng `ceil(K/2)`. Một Fenwick có thể tìm vị trí theo prefix count trong `O(log U)`, với `U` là số giá trị phân biệt đã nén. Một Fenwick khác hoặc tổng lưu trong nút giúp tính chi phí tuyệt đối bằng tổng bên trái và bên phải.

So sánh khái quát:

| Cách | Cần biết tọa độ trước? | Hỗ trợ giá trị trùng | Cận cập nhật/truy vấn | Có thể hỏi thứ hạng tùy ý |
|---|---|---|---|---|
| Hai multiset | Không | Có | `O(log K)` | Có nếu chuyển đủ phần tử |
| Hai heap xóa lười | Không | Có, nhưng cần quản lý xóa | Trung bình/cận phụ thuộc heap vật lý | Thường khó hơn |
| Fenwick sau nén | Có | Có qua tần suất | `O(log U)` | Có |
| Segment tree theo giá trị | Có | Có | `O(log U)` | Có, lưu thêm tổng |
| Sắp xếp lại từng cửa sổ | Không | Có | `O(K log K)` mỗi cửa sổ | Có, nhưng chậm |

Không có cấu trúc luôn thắng. Hai multiset thuận tiện khi giá trị lớn, có âm và không muốn nén; Fenwick thuận lợi khi cần nhiều truy vấn theo thứ hạng hoặc tổng trên miền giá trị đã biết.

Nếu chỉ cần trung vị và chi phí cho một cửa sổ cố định, hai multiset là cách trực tiếp. Nếu dữ liệu có nhiều truy vấn thêm/xóa tùy ý và nhiều thứ hạng khác nhau, cấu trúc theo tọa độ có thể biểu diễn yêu cầu tốt hơn.

### Nén tọa độ không được làm mất số lần xuất hiện

Sắp các giá trị phân biệt thành `xs`, ánh xạ mỗi phần tử tới hạng. Fenwick lưu tần suất theo hạng; hai bản sao cùng giá trị tăng cùng một ô tần suất.

Không thay mọi phần tử bằng một cờ 0/1. Khi có `[5,5]`, tần suất ở hạng của 5 phải bằng 2 nếu cần tìm phần tử thứ k hoặc tính tổng.

## 17. Ca kiểm tra và bộ đối chiếu hoàn chỉnh

Mỗi hàng là một trường hợp độc lập; kết quả ghi theo từng cửa sổ.

| Mảng | K | Các cặp `(median,cost)` |
|---|---:|---|
| `[7]` | 1 | `(7,0)` |
| `[1,2]` | 2 | `(1,1)` |
| `[1,2,9,10]` | 4 | `(2,16)` |
| `[1,2,9,10]` | 2 | `(1,1),(2,7),(9,1)` |
| `[5,5,1]` | 2 | `(5,0),(1,4)` |
| `[-5,-2,-7,-2]` | 2 | `(-5,3),(-7,5),(-7,5)` |
| `[0,0,0,0]` | 3 | `(0,0),(0,0)` |
| `[1,3,-1,-3,5,3,6,7]` | 3 | `(1,4),(-1,6),(-1,8),(3,8),(5,3),(6,4)` |

Với K chẵn, ca `[1,2,9,10]` cho thấy trung vị dưới là 2 trong cửa sổ toàn mảng, còn mọi giá trị từ 2 tới 9 đều có thể cho cùng tổng khoảng cách. Đầu ra cần khớp quy ước dưới đã chốt.

### Bộ sinh nhỏ

Sinh mọi mảng độ dài `0..7` trên miền `{-2,-1,0,1,2}` và thử mọi `K=1..n` khi n>0. Với mỗi cửa sổ, đối chiếu:

1. vector đã sắp xếp.
2. phần tử tại `(K-1)/2`.
3. tổng khoảng cách tính bằng một vòng.
4. kết quả của hai multiset sau từng lần thêm/xóa.

Đây là một miền hữu hạn có thể bao phủ toàn bộ ca nhỏ, gồm giá trị trùng, âm và cửa sổ biên. Thêm một nhóm ngẫu nhiên có seed cố định giúp thử các độ dài lớn hơn nhưng không thay thế liệt kê đầy đủ miền nhỏ.

### Ca kiểm tra tần suất và xóa

Đối với lớp `MedianBag` riêng, có thể kiểm tra chuỗi:

```text
add 5, add 5, add 1, erase one 5,
check lower + upper equals {1,5},
erase one 5,
check lower + upper equals {1}
```

So cả đa tập hợp nhất và hai tổng sau mỗi thao tác. Nếu chỉ so median, lỗi tổng bị bỏ quên sẽ không được phát hiện.

Các ca và đoạn mã đối chiếu là thiết kế thực hành. Bài không khẳng định đã chạy chương trình, benchmark hoặc nhận một verdict AC.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Với K=4, tại sao bài chọn trung vị dưới lấy phần tử thứ 2 sau khi sắp?

**Gợi ý giải:** Quy ước là `b_floor((K+1)/2)`, đánh số từ 1. Với K=4, chỉ số là 2. Không lấy trung bình hai phần tử giữa trong bài này.

### Câu 2: Vì sao các lần xuất hiện bằng nhau cần multiset hoặc tần suất?

**Gợi ý giải:** Hai bản sao là hai phần tử trong cửa sổ và ảnh hưởng kích thước, trung vị khi chia đôi, tổng và việc xóa theo vị trí. Gộp chúng thành một khóa làm mất thông tin.

### Câu 3: Muốn xóa một bản sao x khỏi multiset, dùng erase(x) có đúng không?

**Gợi ý giải:** Không. `erase(x)` xóa mọi bản sao tương đương. Tìm một iterator rồi xóa iterator đó để giảm đúng một lần xuất hiện.

### Câu 4: Vì sao cần lưu sumLower và sumUpper nếu đã có trung vị?

**Gợi ý giải:** Trung vị chỉ cho giá trị cực trị. Tổng khoảng cách tuyệt đối cần tổng các phần tử hai phía; dùng hai tổng cho công thức O(1), thay vì duyệt cả cửa sổ.

### Câu 5: Nếu lower và upper có cùng giá trị ở biên thì điều kiện thứ tự có sai không?

**Gợi ý giải:** Không. Điều kiện là mọi lower không lớn hơn mọi upper, cho phép bằng nhau. Đây là trường hợp thường gặp khi nhiều bản sao nằm quanh trung vị.

### Câu 6: Vì sao map tần suất cần xóa khóa khi count về 0?

**Gợi ý giải:** Các truy vấn kế cận phải chỉ nhìn những giá trị đang tồn tại. Khóa với tần suất 0 là phần tử ma và có thể được lower_bound hoặc upper_bound trả về.

### Câu 7: Hai heap có luôn thay thế được hai multiset trong cửa sổ trượt không?

**Gợi ý giải:** Không trực tiếp. Heap chuẩn không xóa một giá trị bất kỳ ở sâu; cần xóa lười, đếm hiệu lực và quản lý kích thước vật lý. Không thiết kế phần đó thì heap không đáp ứng thao tác xóa cửa sổ.

### Câu 8: Khi nào Fenwick theo hạng giá trị có thể phù hợp hơn hai multiset?

**Gợi ý giải:** Khi đã biết trước miền giá trị sau nén và cần truy vấn thứ hạng, tần suất hoặc tổng theo các đoạn giá trị. Fenwick tìm phần tử thứ k trong logarit, trong khi hai multiset cần chuyển đủ phần tử nếu thứ hạng thay đổi tùy ý.