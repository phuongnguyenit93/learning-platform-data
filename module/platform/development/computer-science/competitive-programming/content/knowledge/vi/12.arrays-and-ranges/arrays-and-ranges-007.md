# Chuyển đổi giữa cập nhật điểm, cập nhật đoạn và truy vấn

Một bài toán trên mảng không chỉ được xác định bởi tên “truy vấn đoạn”. Cần biết phép thay đổi là cộng hay gán, tác động một điểm hay cả đoạn, và câu hỏi cần một giá trị hay một tổng. Cùng một thao tác có thể trở nên đơn giản hơn khi đổi cách biểu diễn dữ liệu.

Tổng tiền tố biến tổng đoạn thành hiệu hai điểm. Mảng hiệu biến cộng đoạn thành thay đổi hai điểm. Kết hợp các biểu diễn và các tổng có trọng số còn cho phép dùng hai cây Fenwick để hỗ trợ cộng đoạn và hỏi tổng đoạn động.

Bài học đi từ các đẳng thức cơ bản tới một cài đặt đầy đủ, đồng thời giải thích ranh giới của phép chuyển đổi khi thao tác là gán hoặc phép truy vấn không phải tổng.

## 1. Ghi rõ bốn thành phần của bài toán

Trước khi chọn cấu trúc, hãy xác định:

1. **Dữ liệu:** mảng có những giá trị nào, có số âm không, giới hạn số học ra sao?
2. **Cập nhật:** cộng thêm hay gán mới, một vị trí hay một đoạn?
3. **Truy vấn:** đọc một điểm, tổng đoạn, min, max hay một đại lượng khác?
4. **Thời điểm:** cập nhật và truy vấn xen kẽ, hay chỉ cần kết quả sau tất cả cập nhật?

Trong bài dùng chỉ số từ `1`, đoạn đóng `[L,R]`, với `1 ≤ L ≤ R ≤ n`.

Bảng định hướng:

| Cập nhật | Truy vấn cần hỗ trợ | Cách thường phù hợp |
|---|---|---|
| Không có | Tổng đoạn | Tổng tiền tố tĩnh |
| Cộng một điểm | Tổng đoạn | Fenwick tổng hoặc cây đoạn |
| Cộng đoạn, chỉ cần mảng cuối | Giá trị sau mọi cập nhật | Mảng hiệu rồi cộng dồn một lần |
| Cộng đoạn xen kẽ | Giá trị một điểm | Fenwick trên mảng hiệu |
| Cộng đoạn xen kẽ | Tổng đoạn | Hai Fenwick hoặc cây đoạn có cập nhật phù hợp |
| Gán một điểm | Tổng đoạn | Giữ giá trị hiện tại, đổi gán thành cộng hiệu |
| Gán đoạn | Tổng hoặc cực trị động | Cần mô hình xử lý gán phù hợp, chẳng hạn cây đoạn có nhãn |

Bảng không thay thế phân tích giới hạn. Một cách duyệt trực tiếp vẫn có thể đủ khi dữ liệu nhỏ; một mảng hiệu tĩnh có thể đơn giản hơn cấu trúc logarithm nếu chỉ cần kết quả cuối.

## 2. Tổng tiền tố biến hỏi đoạn thành đọc hai điểm

Định nghĩa:

```text
P[0] = 0
P[i] = a[1] + ... + a[i]
```

Khi đó:

```text
sum(L,R) = P[R] - P[L - 1]
```

Đây là phép chuyển đổi về **truy vấn**. Nó không làm cập nhật trên mảng tự trở thành rẻ.

Nếu cộng `delta` vào `a[k]`, mọi tiền tố từ `k` trở đi đều chứa phần tử đó:

```text
P[k], P[k + 1], ..., P[n] đều tăng delta
```

Một cập nhật điểm trên `a` tương ứng một cập nhật đoạn hậu tố trên `P`.

Nếu lưu `P` bằng một mảng thông thường, sửa một điểm của `a` vẫn có thể phải thay `O(n)` ô tiền tố. Muốn dùng phép biến đổi cho dữ liệu động, cần một cấu trúc hỗ trợ các thao tác mới một cách phù hợp, không chỉ đổi tên mảng.

## 3. Mảng hiệu biến cộng đoạn thành hai cập nhật điểm

Định nghĩa mảng hiệu:

```text
D[1] = a[1]
D[i] = a[i] - a[i - 1], với i ≥ 2
```

Có thể coi `a[0] = 0`. Khi cộng dồn:

```text
a[i] = D[1] + ... + D[i]
```

Các phần liên tiếp triệt tiêu:

```text
a[1] + (a[2] - a[1]) + ... + (a[i] - a[i - 1]) = a[i]
```

### Cộng `delta` vào đoạn `[L,R]`

Giá trị trước `L` không đổi. Tại `L`, mức tăng bắt đầu; sau `R`, mức tăng kết thúc. Chỉ cần:

```text
D[L] += delta
D[R + 1] -= delta, nếu R < n
```

Nếu cấp một ô phụ thật tại `n + 1`, có thể ghi dấu kết thúc vào đó khi `R = n`; bước khôi phục chỉ lấy các vị trí `1..n`. Nếu không có ô phụ, bỏ cập nhật sau cuối mảng một cách tường minh.

Không được ghi `D[n + 1]` vào một mảng chỉ có các ô hợp lệ tới `n` rồi gọi đó là “sentinel” để coi truy cập hợp lệ.

### Ví dụ

```text
a = [2,1,3,0,4]
D = [2,-1,2,-3,4]
```

Cộng `5` vào `[2,4]`:

```text
D[2] += 5
D[5] -= 5
```

Mảng hiệu mới:

```text
[2,4,2,-3,-1]
```

Cộng dồn thu được:

```text
[2,6,8,5,4]
```

Chỉ hai ô hiệu thay đổi nhưng đúng ba phần tử mảng gốc tăng `5`.

## 4. Khi chỉ cần mảng sau mọi cập nhật

Nếu có `q` phép cộng đoạn rồi mới xuất mảng cuối, không cần khôi phục sau từng phép:

1. Xây mảng hiệu từ mảng đầu trong `O(n)`.
2. Mỗi cộng đoạn thay hai ô trong `O(1)`.
3. Cộng dồn một lần cuối để khôi phục trong `O(n)`.

Tổng thời gian `O(n + q)`, bộ nhớ `O(n)`.

Nếu sau mỗi cập nhật lại cộng dồn toàn bộ để trả một giá trị, tổng có thể trở thành `O(nq)`. Đẳng thức mảng hiệu vẫn đúng nhưng cách dùng không đáp ứng yêu cầu động.

Cần tách “các thao tác được cho trong một tệp” khỏi “chỉ cần kết quả cuối”. Nếu giữa các cập nhật có truy vấn cần trạng thái tại thời điểm đó, không được dời tất cả truy vấn về cuối mà vẫn mong giữ nguyên đáp án.

## 5. Cộng đoạn, hỏi một điểm bằng Fenwick trên mảng hiệu

Một cây Fenwick tổng hỗ trợ:

```text
add(position, delta): cộng tại một điểm
prefix_sum(x): tổng từ 1 đến x
```

Lưu `D` trong Fenwick. Khi đó:

```text
Cộng đoạn [L,R]:
    add(L, delta)
    add(R + 1, -delta), nếu R < n

Hỏi a[i]:
    prefix_sum(i)
```

Mỗi thao tác cần `O(log n)` thời gian.

Với mảng đầu khác không, phải xây cây từ hiệu ban đầu hoặc có một biểu diễn tách rõ phần ban đầu và phần cập nhật. Một cây toàn số `0` chỉ ghi các cập nhật trả về **mức tăng**, không tự trả giá trị gốc cộng mức tăng.

### Một điểm không phải tổng cả đoạn

Nếu Fenwick đang lưu `D`, lấy:

```text
prefix_sum(R) - prefix_sum(L - 1)
```

cho kết quả `a[R] - a[L - 1]`, không phải tổng `a[L] + ... + a[R]`.

Đây là lỗi nhầm biểu diễn: giao diện Fenwick luôn trả tổng các phần tử **mà nó đang lưu**, và lúc này các phần tử đó là hiệu.

Muốn hỏi tổng đoạn của `a`, cần thêm một lớp tổng hợp.

## 6. Suy ra công thức cho tổng tiền tố của mảng gốc

Gọi:

```text
S(x) = a[1] + ... + a[x]
```

Vì `a[i] = tổng D[j] với 1 ≤ j ≤ i`, một giá trị `D[j]` xuất hiện trong:

```text
a[j], a[j + 1], ..., a[x]
```

tổng cộng `x - j + 1` lần.

Do đó:

```text
S(x) = tổng (x - j + 1) · D[j], với j từ 1 đến x
```

Viết lại:

```text
x - j + 1 = x - (j - 1)
```

suy ra:

```text
S(x) = x · tổng D[j] - tổng (j - 1) · D[j]
        j = 1..x              j = 1..x
```

Chỉ cần hai loại tổng tiền tố:

```text
B1 lưu D[j]
B2 lưu (j - 1) · D[j]
```

Khi đó:

```text
S(x) = x · B1.prefix_sum(x) - B2.prefix_sum(x)
sum(L,R) = S(R) - S(L - 1)
```

Đây là nguồn gốc hai cây Fenwick. Không cần ghi nhớ bốn dòng cập nhật như một mẫu rời rạc; chúng được suy ra từ việc một thay đổi ở `D[j]` phải được phản ánh trong cả hai đại lượng đang lưu.

## 7. Cộng đoạn với hai Fenwick

Cộng `delta` vào `[L,R]` làm:

```text
D[L] += delta
D[R + 1] -= delta
```

Vì `B1` lưu `D` và `B2` lưu `(j - 1)D[j]`:

```text
Tại L:
    B1.add(L, delta)
    B2.add(L, delta · (L - 1))

Tại R + 1:
    B1.add(R + 1, -delta)
    B2.add(R + 1, -delta · R)
```

Nếu `R = n`, hai cập nhật ở `n + 1` không ảnh hưởng bất kỳ truy vấn `x ≤ n`. Có thể bỏ chúng hoặc dùng một lớp cập nhật mà vị trí lớn hơn `n` không thực hiện vòng ghi nào.

### Kiểm tra theo một cập nhật trên mảng ban đầu toàn không

Sau khi cộng `delta` vào `[L,R]`, tổng tiền tố tăng thêm:

```text
0,                          nếu x < L
(x - L + 1) · delta,        nếu L ≤ x ≤ R
(R - L + 1) · delta,        nếu x > R
```

Phần giữa tăng tuyến tính theo `x`, không phải một mức cộng hằng cho mọi tiền tố. Đây là lý do chỉ một mức tổng hiệu thường chưa đủ cho cả tổng đoạn động.

Thay các giá trị cập nhật của `B1`, `B2` vào công thức `S(x)` sẽ cho đúng ba trường hợp trên. Với nhiều cập nhật cộng, các đóng góp cộng lại tuyến tính.

## 8. Cài đặt C++17 hoàn chỉnh

### 8.1. Đặc tả minh họa

Đầu vào gồm `n`, `q`, mảng ban đầu, sau đó là `q` thao tác:

```text
1 L R delta: cộng delta vào mọi phần tử từ L đến R
2 L R:       in tổng đoạn L đến R
```

Dùng vị trí từ `1`, đóng hai đầu. Giới hạn:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
|Giá trị ban đầu| ≤ 10⁶
|delta| ≤ 10⁶
1 ≤ L ≤ R ≤ n
```

Các giới hạn giá trị được chọn để mọi tổng có trọng số và phép tính trung gian trong mẫu nằm trong `long long`. Không tự nâng lên miền lớn hơn mà giữ nguyên kết luận số học.

### 8.2. Mã nguồn

```cpp
#include <iostream>
#include <vector>
using namespace std;

class Fenwick {
private:
    int n;
    vector<long long> tree;

public:
    explicit Fenwick(int size) : n(size), tree(size + 1, 0) {}

    // position >= 1; position == n + 1 is an intentional no-op.
    void add(int position, long long delta) {
        for (int i = position; i <= n; i += i & -i) {
            tree[i] += delta;
        }
    }

    // 0 <= position <= n.
    long long prefix_sum(int position) const {
        long long result = 0;
        for (int i = position; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }
};

class RangeAddRangeSum {
private:
    Fenwick first;
    Fenwick weighted;

public:
    explicit RangeAddRangeSum(int n) : first(n), weighted(n) {}

    void add_range(int left, int right, long long delta) {
        first.add(left, delta);
        first.add(right + 1, -delta);

        weighted.add(left, delta * (left - 1));
        weighted.add(right + 1, -delta * right);
    }

    long long prefix_sum(int position) const {
        return first.prefix_sum(position) * position
             - weighted.prefix_sum(position);
    }

    long long range_sum(int left, int right) const {
        return prefix_sum(right) - prefix_sum(left - 1);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    RangeAddRangeSum structure(n);

    for (int position = 1; position <= n; ++position) {
        long long value;
        cin >> value;
        structure.add_range(position, position, value);
    }

    for (int query = 0; query < q; ++query) {
        int kind, left, right;
        cin >> kind >> left >> right;
        if (kind == 1) {
            long long delta;
            cin >> delta;
            structure.add_range(left, right, delta);
        } else {
            cout << structure.range_sum(left, right) << '\n';
        }
    }
}
```

Mã giả sử loại thao tác chỉ là `1` hoặc `2` theo đầu vào hợp lệ. Đối tượng ban đầu chứa mảng toàn không; mỗi giá trị đầu được đưa vào bằng cộng một đoạn một phần tử.

`add(0, ...)` không hợp lệ: bước tăng `i & -i` bằng `0` và vòng có thể không tiến triển. Giao diện công khai của lớp đoạn cùng miền đầu vào bảo đảm điểm cập nhật bắt đầu từ `1`.

Cập nhật `n + 1` là no-op có chủ đích trong phương thức `add`, vì điều kiện `i <= n` sai ngay. Không có thao tác đọc hoặc ghi `tree[n + 1]` trong trường hợp đó.

### 8.3. Ca tự đối chiếu

Đầu vào:

```text
5 7
2 1 3 0 4
2 1 5
1 2 4 5
2 2 4
1 1 5 -2
2 1 5
1 5 5 3
2 4 5
```

Các trạng thái sau cập nhật:

```text
[2,6,8,5,4]
[0,4,6,3,2]
[0,4,6,3,5]
```

Đầu ra:

```text
10
19
15
8
```

Đây là ca minh họa để tự chạy, không phải một báo cáo thực thi đã có.

## 9. Chứng minh cấu trúc giữ đúng ý nghĩa

Có thể chứng minh theo số thao tác.

**Ban đầu toàn không.** Hai cây đều không có đóng góp, tương ứng `D[j] = 0`, nên công thức trả tổng tiền tố bằng `0`.

**Khởi tạo mảng đầu.** Cộng giá trị vào đoạn một phần tử tạo đúng đóng góp của phần tử đó, nên sau `n` lần khởi tạo mảng trừu tượng bằng dữ liệu đầu.

**Bước cập nhật.** Mỗi phép cộng đoạn thay hai ô `D` theo đẳng thức đã chứng minh. Bốn cập nhật Fenwick phản ánh đúng thay đổi trong `D[j]` và `(j - 1)D[j]`. Vì thế ý nghĩa của hai cây được duy trì.

**Bước truy vấn.** Mỗi cây trả tổng tiền tố của đại lượng nó lưu. Công thức `x·sum(D) - sum((j - 1)D)` đúng tổng `a[1..x]`. Lấy hiệu hai tiền tố trả đúng tổng đoạn.

Truy vấn không thay đổi mảng trừu tượng. Do đó các thao tác có thể xen kẽ và mỗi kết quả được tính theo đúng trạng thái tại thời điểm hỏi.

Vòng Fenwick cập nhật tiến lên qua các chỉ số và vòng truy vấn bỏ dần các bit thấp, nên kết thúc trong số bước logarithm theo `n` trong miền đã nêu.

## 10. Thời gian, bộ nhớ và an toàn số học

Mỗi cộng đoạn thực hiện bốn cập nhật Fenwick, mỗi tổng đoạn thực hiện một số lượng hằng số tổng tiền tố Fenwick. Vì vậy mỗi thao tác là `O(log n)`.

Cách khởi tạo minh họa dùng `n` lần cộng một điểm, mất `O(n log n)`. Tổng thời gian là `O((n + q) log n)`, bộ nhớ `O(n)` cho hai cây. Có thể xây trực tiếp từ hiệu theo cách phù hợp hơn nếu cần, nhưng phải giữ đúng hai đại lượng đang lưu.

### 10.1. Tổng đầu ra không phải đại lượng lớn duy nhất

Với giới hạn minh họa, mỗi phần tử có trị tuyệt đối không vượt:

```text
(q + 1) · 10⁶
```

Tổng đoạn bị chặn bởi `n` nhân cận đó, cỡ `4 · 10¹⁶` ở các giới hạn lớn nhất.

Các ô cây có trọng số còn lưu đóng góp theo chỉ số. Một cận thô đủ dùng cho mẫu:

- Có tối đa `2(n + q)` sự kiện thay đổi hiệu do khởi tạo và cập nhật.
- Mỗi sự kiện có độ lớn không quá `10⁶`.
- Nhân trọng số theo chỉ số không quá `n` cho tổng trị tuyệt đối các đóng góp có cỡ tối đa `1.6 · 10¹⁷`.
- Hạng `position · first.prefix_sum(position)` cũng có cận thô cùng cỡ theo cách cộng trị tuyệt đối này.

Ngay cả lấy các cận thô của hiệu giữa những hạng đó, vẫn nằm trong miền của số nguyên có dấu 64 bit cho giới hạn đã chọn. Đây là lý do `long long` đủ trong mã minh họa.

Nếu cho `delta` lớn hơn nhiều, kết luận phải tính lại. Một tổng đáp án cuối nhỏ không tự bảo đảm các hạng trung gian có trọng số cũng nhỏ.

### 10.2. Kiểu biểu thức

Trong mã, `delta` là `long long`, nên `delta * (left - 1)` và `-delta * right` được thực hiện ở kiểu rộng phù hợp. Không tính tích bằng `int` rồi mới gán.

Tương tự, dùng kiểu rộng trong công thức `prefix_sum * position`. Không dựa vào kiểu giá trị trả về nếu phép tính bên phải đã tràn trước đó.

## 11. Gán một điểm có thể chuyển thành cộng hiệu

Nếu thao tác là:

```text
a[k] = new_value
```

có thể tính:

```text
delta = new_value - current_value
```

rồi dùng thao tác cộng tại điểm.

Với cấu trúc cộng đoạn–tổng đoạn, giá trị hiện tại có thể lấy bằng:

```text
current_value = range_sum(k,k)
add_range(k,k,delta)
```

Nếu chỉ có cập nhật gán điểm, có thể giữ một mảng giá trị hiện tại và dùng một Fenwick tổng thông thường, không cần hai cây chỉ vì thao tác được gọi là gán.

### Cẩn thận khi còn có cộng đoạn

Một mảng `current[k]` chỉ cập nhật theo những lần gán điểm sẽ bị cũ sau các phép cộng đoạn. Khi đó dùng nó để tính `delta` có thể sai.

Hoặc bảo đảm mảng hiện tại phản ánh mọi thay đổi, hoặc lấy giá trị từ cấu trúc đang là nguồn dữ liệu đúng. Không giữ hai bản trạng thái rồi chỉ cập nhật một trong hai.

Gán cùng một giá trị hai lần liên tiếp phải có hiệu `0` ở lần thứ hai, sau khi tính trên trạng thái thực tại lúc gán.

## 12. Vì sao gán đoạn không chỉ là hai cộng biên?

Phép gán:

```text
a[i] = value, với mọi L ≤ i ≤ R
```

không phải cộng cùng một `delta` nếu các giá trị cũ trong đoạn khác nhau.

Trong mảng hiệu:

- Hiệu tại `L` phụ thuộc giá trị trước đoạn.
- Mọi hiệu bên trong từ `L + 1` tới `R` phải thành `0` vì các giá trị mới bằng nhau.
- Hiệu tại `R + 1`, nếu có, phụ thuộc giá trị ngay sau đoạn và giá trị gán.

Vì vậy chỉ cộng hai dấu đầu–cuối như với range add không thực hiện được việc xóa các hiệu bên trong.

Ví dụ:

```text
Mảng cũ: [1,2,3]
Gán [2,3] thành 5
Mảng mới phải là [1,5,5]
```

Nếu dùng nhầm “cộng `5` vào `[2,3]`”, kết quả thành `[1,7,8]`.

Các cấu trúc hỗ trợ gán đoạn cần ghi nhận đúng tính chất ghi đè và tương tác với phép cộng nếu cả hai cùng xuất hiện. Không mở rộng hai Fenwick cộng đoạn bằng một nhãn tên “assign” mà giữ nguyên công thức cộng.

## 13. Phép chuyển đổi phải giữ cả cập nhật và truy vấn

Một cách kiểm tra mô hình là viết hai cột:

| Trên mảng gốc `a` | Trên biểu diễn khác |
|---|---|
| Tổng `[L,R]` | Hiệu hai điểm của tiền tố `P` |
| Cộng tại `k` | Cộng hậu tố `[k,n]` của `P` |
| Đọc `a[k]` | Tổng hiệu `D[1..k]` |
| Cộng đoạn `[L,R]` | Cộng tại `D[L]`, trừ tại `D[R + 1]` |
| Tổng tiền tố của `a` | Hai tổng có và không có trọng số của `D` |

Muốn chuyển toàn bộ bài toán, mọi loại thao tác cần được ánh xạ đúng, không chỉ thao tác tiện nhất.

Nếu phép truy vấn là min hoặc max, các đẳng thức tuyến tính của tổng không tự áp dụng. Hiệu hai cực trị tiền tố không loại được phần trước đoạn như hiệu hai tổng.

Nếu dữ liệu hai chiều, mô hình biên có thể mở rộng nhưng số biên và phép bao hàm–loại trừ khác. Phải suy ra lại từ ý nghĩa hình chữ nhật, không tự dùng đúng hai điểm như đoạn một chiều.

## 14. Đối chiếu bằng một mảng trực tiếp

Với `n` nhỏ, bản tham chiếu có thể:

```text
Cộng đoạn:
    duyệt i từ L đến R rồi cộng delta

Tổng đoạn:
    duyệt i từ L đến R rồi cộng các giá trị hiện tại
```

Mặc dù chậm, cách này có mô hình trực tiếp và dễ kiểm tra. Cho cùng chuỗi thao tác đi qua bản tham chiếu và cấu trúc tối ưu, so tại mỗi truy vấn.

Các nhóm cần có:

| Nhóm | Lỗi có thể phát hiện |
|---|---|
| `n = 1` | Biên đầu–cuối trùng nhau |
| Cộng toàn mảng `[1,n]` | Dấu kết thúc ở `n + 1` |
| Cộng đoạn một phần tử | Công thức hai biên ở hai vị trí kề |
| Cộng `0` | Trạng thái không được thay đổi về ý nghĩa |
| Cộng âm | Dấu của cập nhật và tổng có trọng số |
| Hai cập nhật chồng lấn | Cộng đóng góp tuyến tính |
| Cộng rồi cộng đối dấu | Khôi phục mảng ban đầu |
| Hỏi một điểm sau cộng đoạn | Quan hệ giữa giá trị điểm và tổng |
| Gán lặp nếu có lớp gán điểm | Tính hiệu từ giá trị hiện tại |
| Nhiều bộ liên tiếp | Dữ liệu cây và kích thước được tạo lại đúng |

Có thể kiểm tra thêm:

```text
sum(L,R) = sum(L,M) + sum(M + 1,R), với L ≤ M < R
```

Nhưng thuộc tính này chưa thay oracle: một cấu trúc luôn trả `0` cũng thỏa đẳng thức. Cần neo vào giá trị ban đầu, cập nhật đã biết và các truy vấn một điểm.

## 15. Khoanh vùng khi kết quả sai

Khi có một ca lệch, ghi:

- Mảng ban đầu.
- Các cập nhật trước truy vấn sai đầu tiên.
- Hai đầu đoạn và mức cộng.
- Kết quả mong đợi, thực nhận.
- Nếu cần, tổng riêng của `B1`, `B2` tại các đầu truy vấn.

Một số dấu hiệu:

| Dấu hiệu | Phần cần kiểm tra |
|---|---|
| Chỉ sai với `R = n` | Xử lý điểm kết thúc ngoài miền |
| Sai lệch tuyến tính theo đầu truy vấn | Hệ số `x`, `L - 1`, `R` trong cây có trọng số |
| Điểm đúng nhưng tổng đoạn sai | Chỉ đang giữ mảng hiệu bằng một tổng, chưa có công thức tích lũy đúng |
| Cập nhật đầu đúng, lần gán sau sai | Giá trị hiện tại để tạo `delta` bị cũ |
| Toàn số lớn làm sai | Kiểu phép nhân và tổng trung gian |
| Chạy một bộ đúng, nhiều bộ sai | Reset hoặc vòng đời đối tượng |

Đây là các hướng điều tra, không phải một bảng ánh xạ nguyên nhân tuyệt đối. Dùng ca nhỏ để thay công thức vào bằng tay và xác định đẳng thức nào không còn được cài đặt đúng.

Nếu bị quá thời gian, xem lại có khôi phục hoặc xây lại toàn mảng sau mỗi cập nhật không. Nếu bị Runtime Error hoặc không kết thúc, kiểm tra chỉ số `0` trong cập nhật Fenwick và đầu mút ngoài miền.

## 16. Bài tập tự luyện

### Bài 1 — Mảng hiệu

Với `[3,1,4,2]`, viết mảng hiệu một gốc. Sau khi cộng `5` vào `[2,3]`, hai ô hiệu nào đổi và mảng kết quả là gì?

### Bài 2 — Biểu diễn đang lưu

Một Fenwick lưu mảng hiệu. Vì sao `prefix_sum(4)` cho giá trị `a[4]`, còn `prefix_sum(4) - prefix_sum(1)` không phải tổng đoạn `[2,4]` của `a`?

### Bài 3 — Công thức hai cây

Từ việc `D[j]` xuất hiện `x - j + 1` lần trong tổng `a[1..x]`, hãy suy ra công thức `S(x)` và đại lượng mà cây thứ hai phải lưu.

### Bài 4 — Trọng số của dấu kết thúc

Khi cộng `delta` vào `[L,R]`, tại sao cập nhật cây có trọng số ở `R + 1` là `-delta·R`, không phải `-delta·(R + 1)` theo định nghĩa đang dùng?

### Bài 5 — Gán sau cộng đoạn

Mảng `[1,2,3]` được cộng `4` vào toàn bộ, rồi gán vị trí `2` thành `10`. Giá trị hiện tại của vị trí đó và hiệu cần cộng là bao nhiêu? Nếu mảng phụ vẫn giữ `2`, điều gì sai?

### Bài 6 — Chỉ cần kết quả cuối

Có nhiều phép cộng đoạn nhưng không có truy vấn xen kẽ, cuối cùng chỉ in mảng. Vì sao mảng hiệu thông thường có thể phù hợp hơn việc bắt buộc dùng hai Fenwick?

### Bài 7 — Gán đoạn

Tại sao phép gán `[L,R]` thành một giá trị buộc các hiệu bên trong đoạn thành `0`? Điều này cho thấy giới hạn nào của công thức hai cập nhật điểm cho range add?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Hiệu là `[3,-2,3,-2]`. Cộng vào `D[2]` và trừ tại `D[4]`, nhận hiệu `[3,3,3,-7]`; cộng dồn ra `[3,6,9,2]`.

**Bài 2.** Tổng hiệu tới `4` triệt tiêu thành `a[4]`. Lấy hiệu hai tổng hiệu cho `a[4] - a[1]`, chưa cộng các giá trị mảng gốc ở giữa. Cần lớp tổng có trọng số để lấy tổng tiền tố của `a`.

**Bài 3.** `S(x) = x·sum(D[j]) - sum((j - 1)D[j])` với `j = 1..x`. Cây thứ hai lưu `(j - 1)D[j]`.

**Bài 4.** Trọng số tại một chỉ số `j` là `j - 1`. Với `j = R + 1`, trọng số là `R`, nên thay đổi là `-delta·R`.

**Bài 5.** Giá trị hiện tại là `6`, cần cộng `4` để thành `10`. Dùng giá trị cũ `2` tạo hiệu `8`, làm kết quả thành `14` thay vì `10`.

**Bài 6.** Mảng hiệu xử lý mỗi cập nhật `O(1)` và khôi phục một lần `O(n)`, tổng `O(n + q)`, với cài đặt đơn giản. Hai Fenwick trả thêm chi phí logarithm để hỗ trợ truy vấn động mà bài này chưa cần.

**Bài 7.** Hai giá trị liên tiếp bên trong sau gán đều bằng nhau nên hiệu bằng `0`. Range add giữ các hiệu nội bộ vì cùng cộng một mức, còn gán ghi đè chúng; không thể giữ nguyên cơ chế hai dấu biên để thực hiện mọi phép gán.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Đã phân biệt cập nhật cộng và cập nhật gán chưa?
2. Mỗi cấu trúc đang lưu mảng gốc, hiệu hay tổng có trọng số nào?
3. Mọi loại cập nhật và truy vấn có công thức chuyển đổi đúng chưa?
4. Chỉ số một gốc, đoạn đóng và điểm kết thúc `R + 1` có nhất quán không?
5. Fenwick có tránh cập nhật tại chỉ số `0` không?
6. Mảng đầu khác không đã được đưa vào cấu trúc đúng cách chưa?
7. Phép gán điểm có dùng giá trị hiện tại thật sau mọi cập nhật khác không?
8. Kiểu số chứa được cả đáp án lẫn các hạng có trọng số không?
9. Thứ tự thao tác có được giữ khi cập nhật, truy vấn xen kẽ không?
10. Đã so với mảng trực tiếp trên ca nhỏ có âm, chồng lấn và biên cuối chưa?

Phép chuyển đổi tốt làm lộ cấu trúc đại số của bài toán. Khi mỗi mảng có một ý nghĩa rõ và mọi thao tác được suy ra từ ý nghĩa đó, bạn có thể lựa chọn từ tiền tố, mảng hiệu đến Fenwick một cách có căn cứ, thay vì ghép các công thức cập nhật thuộc những mô hình khác nhau.