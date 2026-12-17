# Xây dựng cơ sở tuyến tính XOR cho các bài toán tập giá trị

Cho nhiều số nguyên, ta có thể chọn một tập con rồi XOR các số được chọn. Nếu có `n` vị trí, cách liệt kê trực tiếp có tới `2^n` tập con. Tuy nhiên, số chiều thông tin của các giá trị XOR lại bị chặn bởi số bit của một giá trị.

**Cơ sở tuyến tính XOR** lưu một nhóm giá trị độc lập đủ để sinh ra mọi XOR tập con của dữ liệu. Với số không dấu 64 bit, chỉ cần nhiều nhất `64` giá trị cơ sở, dù đầu vào có hàng trăm nghìn phần tử.

Từ cấu trúc này, ta có thể:

- Thêm một giá trị và xác định nó có bổ sung thông tin độc lập hay không.
- Kiểm tra một giá trị có tạo được bằng XOR của một tập con không.
- Tìm giá trị XOR tập con lớn nhất.
- Suy ra số giá trị XOR khác nhau từ hạng của cơ sở.

Bài học xây dựng các thao tác theo bit trụ, chứng minh các bất biến và đưa ra chương trình C++17 đầy đủ. Tập con rỗng được phép chọn, có XOR bằng `0`.

## 1. Nhìn số nguyên như một vector bit

Một số không dấu có `W` bit có thể được xem là một vector gồm `W` tọa độ, mỗi tọa độ là `0` hoặc `1`.

Ví dụ với bốn bit:

```text
5 = 0101
3 = 0011
6 = 0110
```

Phép cộng vector thực hiện theo modulo `2` tại từng tọa độ:

- `0+0=0`.
- `0+1=1`.
- `1+0=1`.
- `1+1=0`.

Đây chính là XOR. Không có nhớ giữa hai vị trí bit.

Một tổ hợp tuyến tính trong mô hình này có dạng:

\[
c_1a_1\oplus c_2a_2\oplus\cdots\oplus c_na_n,
\qquad c_i\in\{0,1\}.
\]

Hệ số `0` nghĩa là không chọn phần tử, hệ số `1` nghĩa là chọn. Vì thế các tổ hợp tuyến tính tương ứng với XOR của các tập con vị trí.

Ta đang làm việc trên trường hai phần tử, thường ký hiệu `GF(2)` hoặc `F₂`. Không dùng phép cộng số nguyên thông thường để thay XOR trong các bước khử.

### Một quan hệ phụ thuộc

\[
5\oplus3=6.
\]

Do đó:

\[
5\oplus3\oplus6=0.
\]

Nếu đã giữ `5` và `3`, thêm `6` không làm xuất hiện giá trị XOR mới. Nó là một tổ hợp của các giá trị đã có.

## 2. Cơ sở, không gian sinh và hạng

Gọi tập mọi XOR tập con của dữ liệu là **không gian sinh**. Nó luôn chứa `0`, do chọn tập rỗng, và đóng với phép XOR.

Một nhóm giá trị là **độc lập tuyến tính** nếu không có cách XOR một tập con không rỗng của nhóm đó để được `0`.

Một **cơ sở XOR** là nhóm độc lập sinh ra đúng toàn bộ không gian của dữ liệu. Số phần tử cơ sở gọi là **hạng**, ký hiệu `r`.

Với `W` bit:

\[
0\le r\le \min(n,W).
\]

Ví dụ dữ liệu `[5,3,6]` có thể dùng cơ sở `{5,3}`. Các giá trị tạo được là:

\[
0,\ 3,\ 5,\ 6.
\]

Có ba vị trí đầu vào nhưng hạng chỉ bằng `2`.

Cơ sở không nhất thiết duy nhất. Hai nhóm giá trị khác nhau có thể sinh ra cùng một không gian. Điều cần giữ là khả năng biểu diễn, không phải một danh sách cố định giống nhau với mọi thứ tự chèn.

## 3. Tổ chức một hàng cơ sở cho mỗi bit trụ

Ta dùng mảng `basis[0..W-1]` với quy ước:

- `basis[i]=0`: chưa có hàng với bit trụ `i`.
- `basis[i]!=0`: bit 1 cao nhất của hàng đó nằm đúng tại vị trí `i`.

Ví dụ:

```text
basis[3] = 1001 = 9
basis[2] = 0101 = 5
basis[1] = 0011 = 3
basis[0] = 0000 = chua co hang
```

Mỗi hàng có một bit trụ riêng. Các bit thấp hơn trụ có thể bằng `0` hoặc `1`; chưa cần xóa chúng khỏi mọi hàng khác.

Đây là dạng bậc thang theo bit cao nhất, chưa nhất thiết là dạng khử rút gọn hoàn toàn.

### Vì sao các hàng khác 0 độc lập?

Lấy một tập con không rỗng của các hàng và xét hàng có bit trụ cao nhất trong tập đó, tại vị trí `i`.

- Hàng này có bit `i` bằng `1`.
- Mọi hàng được chọn còn lại có trụ thấp hơn `i`, nên bit `i` của chúng bằng `0`.

XOR của tập hàng vẫn có bit `i` bằng `1`, nên không thể bằng `0`. Vì vậy các hàng khác `0` độc lập.

Chính việc mỗi hàng có trụ khác nhau giúp phép loại bit từ cao xuống thấp có hướng tiến rõ ràng.

## 4. Chèn một giá trị bằng khử XOR

Muốn thêm số `x`, duyệt các bit từ cao xuống thấp:

1. Nếu bit `i` của `x` bằng `0`, bỏ qua vị trí này.
2. Nếu bit `i` bằng `1` và đã có `basis[i]`, thực hiện `x ^= basis[i]` để xóa bit `i`.
3. Nếu bit `i` bằng `1` nhưng chưa có hàng trụ, đặt `basis[i]=x` và kết thúc.
4. Nếu `x` bị khử về `0`, nó phụ thuộc vào cơ sở hiện có, không thêm hàng mới.

Với kiểu 64 bit:

```cpp
bool add(Mask x) {
    for (int bit = 63; bit >= 0; --bit) {
        if (((x >> bit) & Mask{1}) == 0) {
            continue;
        }
        if (basis[bit] == 0) {
            basis[bit] = x;
            ++rankValue;
            return true;
        }
        x ^= basis[bit];
    }
    return false;
}
```

Hàm trả `true` nếu hạng tăng, `false` nếu giá trị không bổ sung một chiều mới. Trả `false` không có nghĩa dữ liệu sai; nó có thể là số trùng hoặc một tổ hợp của nhiều số trước đó.

### Vì sao không tạo lại bit cao đã xử lý?

`basis[i]` không có bit 1 cao hơn `i`. Khi dùng nó xóa bit `i`, các bit phía trên vẫn giữ nguyên là `0`. Chỉ các bit thấp hơn có thể đổi.

Do đó vòng lặp từ cao xuống thấp xử lý mỗi vị trí một lần, không cần quay lại.

### Khi x bằng 0

Không bit nào được xử lý và hạng không tăng. Vector `0` luôn biểu diễn được bằng tập rỗng, nên không thể trở thành một hàng độc lập.

Giá trị `0` có thể xuất hiện nhiều lần trong đầu vào. Nó ảnh hưởng số tập con vị trí, nhưng không làm tăng số giá trị XOR khác nhau.

## 5. Bất biến không gian sinh khi chèn

Sau khi xử lý một số phần tử đầu vào, cần giữ hai điều:

1. Mỗi hàng cơ sở là XOR của một tập con các phần tử đã xử lý.
2. Mọi phần tử đã xử lý biểu diễn được bằng các hàng cơ sở.

Như vậy cơ sở và dữ liệu đã xử lý sinh ra đúng cùng một không gian.

Khi khử một `x` mới, mỗi phép `x ^= basis[i]` chỉ thêm một tổ hợp đã thuộc không gian cũ. Vì vậy `x` ban đầu và phần dư sau khử khác nhau bởi một tổ hợp của cơ sở cũ.

- Nếu phần dư là `0`, `x` ban đầu đã thuộc không gian cũ. Bỏ nó không làm mất khả năng biểu diễn.
- Nếu phần dư có trụ mới, lưu phần dư đó đủ để biểu diễn lại `x` ban đầu. Phần dư cũng là tổ hợp của `x` với các hàng cũ, nên không tạo ra giá trị nằm ngoài không gian dữ liệu mới.

Hàng mới độc lập vì có bit trụ chưa xuất hiện. Vì thế cả tính độc lập và sự bằng nhau của hai không gian đều được duy trì.

Đây là lý do ta được phép thay một giá trị đầu vào bằng phần dư sau khử, dù phần dư không nhất thiết trùng một giá trị có sẵn trong mảng.

## 6. Theo dõi quá trình xây dựng một cơ sở

Xét dữ liệu `[5,3,6,9]`, dùng bốn bit để minh họa.

### Chèn 5

`5=0101₂`, bit cao nhất là `2`. Chưa có trụ `2`, nên lưu:

```text
basis[2] = 0101
```

Hạng bằng `1`.

### Chèn 3

`3=0011₂`, bit cao nhất là `1`. Lưu:

```text
basis[1] = 0011
```

Hạng bằng `2`.

### Chèn 6

```text
x = 0110
XOR basis[2] = 0101
x = 0011
XOR basis[1] = 0011
x = 0000
```

Không thêm hàng, hạng vẫn là `2`. Quan hệ bị khử chính là `6=5^3`.

### Chèn 9

`9=1001₂` có bit cao nhất `3`, chưa có hàng trụ đó. Lưu:

```text
basis[3] = 1001
```

Hạng cuối bằng `3`. Không gian gồm tám giá trị:

\[
\{0,3,5,6,9,10,12,15\}.
\]

Giá trị lớn nhất đầu vào là `9`, nhưng XOR tập con lớn nhất là `15`, chẳng hạn từ `9^6`.

## 7. Kiểm tra một giá trị có biểu diễn được không

Để hỏi liệu `target` có nằm trong không gian sinh hay không, khử nó bằng các hàng đang có:

```text
x = target
với bit từ cao xuống thấp:
    nếu bit đang bằng 1:
        nếu chưa có hàng trụ tương ứng:
            trả lời không
        x ^= hàng trụ
trả lời có
```

Không thêm hàng mới trong thao tác này. Nếu gặp một bit 1 mà không có trụ để xóa, các hàng thấp hơn cũng không thể tác động vào bit đó, nên mục tiêu không thể biểu diễn.

Nếu khử hết về `0`, các hàng đã dùng XOR lại thành mục tiêu. Mỗi hàng lại là tổ hợp của dữ liệu đầu vào, nên mục tiêu có một cách biểu diễn bằng tập con đầu vào.

### Hai truy vấn trên ví dụ

Kiểm tra `10=1010₂`:

```text
1010 XOR 1001 = 0011
0011 XOR 0011 = 0000
```

Vậy `10` biểu diễn được.

Kiểm tra `7=0111₂`:

```text
0111 XOR 0101 = 0010
0010 XOR 0011 = 0001
```

Còn bit `0`, nhưng không có `basis[0]`. Vậy `7` không biểu diễn được.

Mục tiêu `0` luôn được trả lời có khi cho phép tập con rỗng. Điều này vẫn đúng nếu chưa chèn giá trị nào.

## 8. Tìm XOR tập con lớn nhất

Bắt đầu `result=0`. Duyệt các hàng từ trụ cao xuống thấp:

```cpp
Mask candidate = result ^ basis[bit];
if (candidate > result) {
    result = candidate;
}
```

Vì các giá trị là không dấu cùng độ rộng, thứ tự số học được quyết định bởi bit khác nhau cao nhất.

### Chứng minh tham lam theo bit trụ

Khi xét hàng trụ `i`:

- Các quyết định ở bit cao hơn `i` đã cố định.
- Hàng trụ `i` không đổi các bit cao hơn, chỉ bật hoặc tắt bit `i` và có thể đổi các bit thấp hơn.
- Mọi hàng xử lý sau đó có trụ nhỏ hơn `i`, nên không thể đổi bit `i`.

Giữa dùng và không dùng hàng trụ `i`, chọn phương án có giá trị lớn hơn sẽ tối ưu bit quyết định cao nhất còn thay đổi được. Không một thay đổi ở bit thấp hơn có thể bù cho việc để bit này nhỏ hơn.

Lặp từ cao xuống thấp tạo ra phần tử lớn nhất trong toàn bộ không gian.

Với cơ sở của `[5,3,6,9]`:

```text
result = 0
0 XOR 9  = 9  -> lay
9 XOR 5  = 12 -> lay
12 XOR 3 = 15 -> lay
```

### Không áp dụng cùng phép duyệt cho mảng thô một cách tùy ý

Giả sử dữ liệu là `[8,12,10]`. Nếu duyệt mảng gốc và chỉ nhận một số khi XOR ngay làm kết quả tăng:

- Lấy `8`.
- Bỏ `12` vì `8^12=4<8`.
- Bỏ `10` vì `8^10=2<8`.

Kết quả là `8`, nhưng XOR cả ba số bằng `14`. Ngay cả sắp mảng giảm thành `[12,10,8]` rồi làm như vậy cũng chỉ thu được `12`.

Sau khử, cơ sở có thể là `{8,4,2}` theo các trụ khác nhau. Khi đó các lựa chọn thấp hơn là những điều chỉnh không phá bit cao, đúng với chứng minh tham lam.

### Tối đa hóa sau một giá trị ban đầu

Nếu muốn tính:

\[
\max_{s\text{ thuộc không gian}}(x\oplus s),
\]

có thể bắt đầu `result=x` rồi dùng cùng cách duyệt. Lúc này kết quả thuộc tập `x XOR không gian`, không nhất thiết thuộc riêng không gian ban đầu nếu `x` không biểu diễn được.

## 9. Hạng cho biết có bao nhiêu giá trị XOR khác nhau

Nếu cơ sở có `r` hàng độc lập, mỗi hàng có hai lựa chọn: dùng hoặc không dùng. Có `2^r` cách chọn hệ số.

Các cách đó cho những kết quả khác nhau. Nếu hai tổ hợp khác nhau cho cùng kết quả, XOR hai tổ hợp sẽ tạo một tập con không rỗng các hàng có XOR bằng `0`, trái với tính độc lập.

Vì vậy:

\[
\text{số giá trị XOR khác nhau}=2^r.
\]

### Không phải số tập con đầu vào

Đầu vào có `n` vị trí thì có `2^n` tập con vị trí, kể cả khi các giá trị trùng nhau.

Ví dụ `[5,5]`:

- Bốn tập con vị trí: rỗng, chỉ vị trí thứ nhất, chỉ vị trí thứ hai, cả hai.
- Chỉ có hai giá trị XOR: `0` và `5`.
- Hạng là `1`, nên số giá trị khác nhau là `2^1=2`.

Mỗi giá trị biểu diễn được có đúng `2^{n-r}` tập con vị trí tạo ra nó. Có thể nhìn ánh xạ từ các lựa chọn `n` hệ số tới giá trị XOR: các lựa chọn tạo `0` là phần tự do có `n-r` chiều; XOR một cách biểu diễn cố định với các lựa chọn tạo `0` cho mọi cách biểu diễn của cùng mục tiêu.

Nếu chỉ cần kiểm tra tồn tại hoặc tìm cực đại, không phải tính số lượng lớn này.

### Cẩn thận khi r bằng 64

`2^64` không chứa được trong một số không dấu 64 bit. Phép `Mask{1} << 64` cũng không hợp lệ.

Nếu cần xuất số lượng chính xác, phải chọn cách biểu diễn số lớn phù hợp với đầu ra. Nếu đề yêu cầu theo modulo `M`, tính lũy thừa modulo thay vì dịch bit vượt độ rộng.

Ví dụ với modulo `1000000007`:

```cpp
long long ways = 1;
for (int i = 0; i < rankValue; ++i) {
    ways = ways * 2 % 1000000007;
}
```

Trường hợp hạng `0` có đúng một giá trị là `0`; không phải có không giá trị nào.

## 10. Bài toán mẫu hoàn chỉnh

Cho `n` số nguyên không dấu 64 bit. Được chọn một tập con bất kỳ, kể cả tập rỗng, rồi XOR các giá trị được chọn.

Hãy:

1. In hạng của cơ sở và giá trị XOR lớn nhất.
2. Với mỗi trong `q` mục tiêu, trả lời có tồn tại tập con tạo ra mục tiêu đó hay không.

Giới hạn:

- `0 ≤ n,q ≤ 200000`.
- Mọi giá trị và mục tiêu thuộc miền `0..2^64-1`.
- Mỗi vị trí đầu vào được chọn tối đa một lần.
- Các truy vấn không xóa hoặc thay đổi dữ liệu.

### Đầu vào

Dòng đầu chứa `n q`, tiếp theo là `n` giá trị, rồi `q` giá trị mục tiêu. Các giá trị được ghi dạng thập phân không âm.

### Đầu ra

Dòng đầu in `rank maximum`. Mỗi mục tiêu sau đó in `YES` hoặc `NO` theo thứ tự truy vấn.

```text
Input
4 5
5 3 6 9
0
6
10
7
15

Output
3 15
YES
YES
YES
NO
YES
```

`6` vẫn biểu diễn được dù nó đã bị khử về `0` lúc chèn. Khử về `0` nghĩa là thông tin của nó đã được lưu trong cơ sở, không phải giá trị đó bị loại khỏi không gian.

## 11. Cài đặt C++17

```cpp
#include <array>
#include <cstdint>
#include <iostream>
using namespace std;

using Mask = uint64_t;

class XorBasis {
private:
    array<Mask, 64> basis{};
    int rankValue = 0;

public:
    bool add(Mask x) {
        for (int bit = 63; bit >= 0; --bit) {
            if (((x >> bit) & Mask{1}) == 0) {
                continue;
            }

            if (basis[bit] == 0) {
                basis[bit] = x;
                ++rankValue;
                return true;
            }

            x ^= basis[bit];
        }
        return false;
    }

    bool contains(Mask x) const {
        for (int bit = 63; bit >= 0; --bit) {
            if (((x >> bit) & Mask{1}) == 0) {
                continue;
            }

            if (basis[bit] == 0) {
                return false;
            }
            x ^= basis[bit];
        }
        return true;
    }

    Mask maximumXor() const {
        Mask result = 0;
        for (int bit = 63; bit >= 0; --bit) {
            Mask candidate = result ^ basis[bit];
            if (candidate > result) {
                result = candidate;
            }
        }
        return result;
    }

    int rank() const {
        return rankValue;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    XorBasis basis;
    for (int i = 0; i < n; ++i) {
        Mask x;
        cin >> x;
        basis.add(x);
    }

    cout << basis.rank() << ' ' << basis.maximumXor() << '\n';

    for (int i = 0; i < q; ++i) {
        Mask target;
        cin >> target;
        cout << (basis.contains(target) ? "YES" : "NO") << '\n';
    }
    return 0;
}
```

`array<Mask,64> basis{}` được khởi tạo toàn số `0`, phù hợp với quy ước chưa có hàng trụ.

Biến vòng lặp `bit` có kiểu có dấu để điều kiện `bit>=0` kết thúc sau vị trí `0`. Nếu đổi thành kiểu không dấu mà giữ điều kiện đó, việc giảm từ `0` có thể làm vòng lặp không dừng như dự định.

Mọi phép dịch trong mã có số lần từ `0` tới `63`; không có phép dịch `64` vị trí. Kiểu `uint64_t` cũng bảo đảm so sánh cực đại theo miền không dấu, kể cả khi bit `63` bật.

### Độ phức tạp

Gọi `W` là độ rộng bit, ở đây bằng `64`:

- Chèn một số: `O(W)`.
- Kiểm tra một mục tiêu: `O(W)`.
- Tìm cực đại: `O(W)`.
- Toàn chương trình: `O((n+q+1)W)`.
- Bộ nhớ phụ: `O(W)`.

Chương trình đọc và xử lý từng giá trị, không cần giữ toàn bộ mảng hoặc mọi truy vấn. Với kiểu cố định, số hàng cơ sở không vượt `64`; không có bước liệt kê `2^n` tập con.

## 12. Vì sao không cần khử rút gọn cho các thao tác trên?

Phép chèn chỉ xóa các bit cao đang có trụ. Khi tạo một hàng mới, ta không quay lại xóa bit trụ mới khỏi mọi hàng cao hơn.

Điều đó vẫn đủ cho:

- **Độc lập:** mỗi hàng có bit cao nhất riêng.
- **Biểu diễn:** khử mục tiêu từ cao xuống thấp.
- **Cực đại:** các hàng thấp hơn không phá quyết định ở bit cao.

Không cần làm thêm một vòng khử hai chiều chỉ để chạy ba thao tác này.

Tuy nhiên, nếu bài hỏi các giá trị theo thứ tự tăng hoặc phần tử thứ `k`, không được tự xem các hệ số cơ sở như chỉ số tăng dần của đáp án.

Ví dụ một cơ sở có:

```text
basis[1] = 3 = 11₂
basis[0] = 1 = 01₂
```

Nếu liệt kê hệ số theo hai hàng có trụ tăng dần, các giá trị có thể là `0,1,3,2`, không phải thứ tự tăng dần `0,1,2,3`.

Các truy vấn thứ hạng cần một quy tắc chuẩn hóa hoặc cách ánh xạ có chứng minh riêng. Cấu trúc hiện tại chưa cung cấp thao tác đó.

## 13. Những giới hạn của bản cơ sở cơ bản

### Không trực tiếp in ra các vị trí được chọn

Mỗi hàng có thể là XOR của nhiều phần tử đầu vào. Mã chỉ lưu giá trị hàng, không lưu tập chỉ số tạo ra nó.

Nếu đề yêu cầu một tập con làm chứng, có thể theo dõi tổ hợp chỉ số song song với mỗi phép XOR. Cách biểu diễn phụ thuộc `n`: khi số vị trí vượt độ rộng một từ, không thể giả định mọi tổ hợp chỉ số đều nằm trong một mặt nạ 64 bit. Chi phí thời gian và bộ nhớ phải tính lại.

### Không hỗ trợ xóa tùy ý bằng cách xóa một hàng

Với dữ liệu `[1,2,3]`, `3` có thể bị coi là phụ thuộc khi chèn. Nếu xóa giá trị gốc `1`, hai giá trị còn lại `2,3` vẫn độc lập và vẫn sinh được `1=2^3`.

Chỉ xóa hàng đã từng gắn với `1` trong cơ sở cũ sẽ làm mất thông tin có thể tái tạo từ các giá trị còn lại. Bản chỉ chèn không giữ đủ lịch sử để xử lý việc này một cách trực tiếp.

Các bài có thêm, xóa hoặc khoảng thời gian hiệu lực cần một thiết kế bổ sung, chẳng hạn cách xử lý ngoại tuyến và hoàn tác phù hợp. Không coi thao tác xóa là ngược lại đơn giản của `add`.

### Không thay cho bài XOR đoạn liên tiếp

Cơ sở sinh ra XOR của các tập con vị trí bất kỳ. Nó không giữ điều kiện các vị trí phải liên tiếp.

Ví dụ `[1,2,4]` biểu diễn được `5=1^4`, nhưng không có đoạn liên tiếp nào XOR bằng `5`.

Nếu đề hỏi đoạn con, cần phân tích tiền tố XOR hoặc cấu trúc dành cho truy vấn đoạn. Không dùng `contains(5)` của cơ sở toàn mảng để trả lời về đoạn liên tiếp.

### Không xác định được số phần tử của một cách biểu diễn từ giá trị đơn thuần

Một mục tiêu có thể có nhiều cách tạo bằng các vị trí khác nhau. Cơ sở cơ bản trả lời tồn tại và cực đại, không tự tối thiểu số phần tử, đếm các cách có đúng `k` phần tử hoặc tối ưu trọng số của các vị trí được chọn.

Các ràng buộc đó mang thông tin mà phép giữ không gian sinh đã bỏ đi.

## 14. Tập con rỗng và số tập con tạo 0

Cơ sở luôn chứa khả năng tạo `0` bằng cách không chọn hàng nào. Vì vậy `contains(0)` luôn đúng trong hợp đồng hiện tại.

Nếu hỏi có một tập con **không rỗng** của đầu vào tạo `0` hay không:

- Khi `n=r`, các vector đầu vào độc lập, chỉ tập rỗng tạo `0`.
- Khi `n>r`, có phụ thuộc tuyến tính, nên tồn tại một tập con không rỗng tạo `0`.

Ví dụ:

| Đầu vào | n | r | Có tập con không rỗng XOR bằng 0? |
|---|---:|---:|---|
| `[]` | 0 | 0 | Không |
| `[0]` | 1 | 0 | Có, chọn phần tử 0 |
| `[5]` | 1 | 1 | Không |
| `[5,5]` | 2 | 1 | Có, chọn cả hai |
| `[5,3,6]` | 3 | 2 | Có, chọn cả ba |

Chỉ lưu hạng mà không biết số vị trí đầu vào sẽ không đủ cho câu hỏi này. Trong chương trình mẫu, `n` đã có sẵn nên có thể so sánh nếu đề yêu cầu.

Nếu loại tập rỗng khi đếm cách tạo mục tiêu `0`, phải trừ đúng một cách khỏi số tập con tạo `0`. Nếu mục tiêu khác `0`, tập rỗng vốn không tạo được nó nên không có cách nào cần trừ.

Bài tìm cực đại cũng phải chốt cho phép rỗng hay không. Khi đầu vào rỗng, giá trị `0` trong mã có nghĩa là XOR tập rỗng, không phải bằng chứng tồn tại một tập con không rỗng.

## 15. Các lỗi cài đặt và suy luận dễ gặp

### Giữ số lớn nhất thay cho cơ sở

Một số lớn về giá trị không đại diện được mọi điều chỉnh ở các bit thấp. Ví dụ `[5,3,6,9]` có cực đại tập con `15`, lớn hơn từng giá trị đầu vào.

### Duyệt bit theo một hướng nhưng dùng chứng minh của hướng khác

Cách cài trong bài lấy bit cao nhất làm trụ và khử từ cao xuống thấp. Nếu đổi thành trụ thấp nhất hoặc thay hướng duyệt, phải kiểm tra lại bất biến và thuật toán cực đại; không giữ nguyên kết luận theo thói quen.

### Lưu x = 0 thành một hàng độc lập

Số `0` không bổ sung chiều mới. Hạng không được tăng khi một giá trị bị khử hết.

### Nghĩ giá trị phụ thuộc bị mất khỏi tập biểu diễn

Chèn `6` sau `5,3` trả `false`, nhưng `contains(6)` vẫn phải đúng. Trả `false` chỉ cho biết không gian không mở rộng.

### Chỉ kiểm tra bit cao nhất của mục tiêu một lần

Sau một phép XOR, phần dư có thể còn nhiều bit khác. Phải tiếp tục khử cho tới hết hoặc gặp một trụ thiếu.

### Dùng so sánh có dấu cho mục tiêu không dấu

Khi bit cao nhất bật, giá trị có thể vượt miền số có dấu 64 bit. Bài tối đa theo miền không dấu phải dùng kiểu và phép so sánh không dấu nhất quán.

### Tính số giá trị bằng 1 << rank

Hằng `1` có thể là kiểu quá hẹp; ngay cả một toán hạng 64 bit cũng không được dịch `64` vị trí. Xử lý độ rộng và yêu cầu đầu ra trước khi chuyển công thức `2^r` thành mã.

### Kết luận hai cơ sở khác mảng hàng là hai không gian khác nhau

Thứ tự chèn có thể làm các hàng khác nhau. Hạng, giá trị cực đại và kết quả biểu diễn phải nhất quán, nhưng không bắt buộc mọi ô `basis[i]` giống nhau.

## 16. Ca đối chiếu cho cơ sở và truy vấn

Mỗi hàng là một bộ dữ liệu độc lập. Số giá trị khác nhau được ghi dưới dạng toán học, không yêu cầu dùng phép dịch để tính trong kiểu 64 bit.

| Dữ liệu | Hạng | XOR lớn nhất | Số giá trị khác nhau | Đối chiếu thêm |
|---|---:|---:|---:|---|
| `[]` | 0 | 0 | 1 | Chứa 0, không chứa 1 |
| `[0,0]` | 0 | 0 | 1 | Số 0 không tăng hạng |
| `[5,5]` | 1 | 5 | 2 | Chỉ có 0 và 5 |
| `[5,3,6]` | 2 | 6 | 4 | Chứa 6, không chứa 7 |
| `[5,3,6,9]` | 3 | 15 | 8 | Chứa 10, không chứa 7 |
| `[8,12,10]` | 3 | 14 | 8 | Bác bỏ tham lam trực tiếp trên mảng thô |
| `[1,2,4]` | 3 | 7 | 8 | Mọi giá trị 0..7 đều tạo được |
| `[3,1]` | 2 | 3 | 4 | Hệ số cơ sở chưa chắc là thứ tự tăng |
| `[9223372036854775808]` | 1 | 9223372036854775808 | 2 | Kiểm tra bit 63 và kiểu không dấu |
| Mọi `2^i`, với `i=0..63` | 64 | 18446744073709551615 | `2^64` | Mọi giá trị 64 bit đều tạo được |

Ca cuối có một hàng độc lập cho mỗi bit. Nó kiểm tra cả giới hạn hạng và việc không dịch vượt độ rộng khi suy ra số giá trị.

### Bộ đối chiếu nhỏ

Với `n` nhỏ, chẳng hạn `n≤18`, có thể liệt kê mọi tập con vị trí, tính XOR và lưu các giá trị khác nhau. Sau đó đối chiếu:

- Giá trị lớn nhất của tập kết quả với `maximumXor()`.
- Sự có mặt của từng mục tiêu với `contains()`.
- Số giá trị phân biệt với `2^rank` khi số này nằm trong miền tính toán nhỏ của bộ đối chiếu.

Cách liệt kê đơn giản tốn `O(n·2^n)` và chỉ dùng cho dữ liệu nhỏ. Không dùng cùng giới hạn nhỏ đó để kết luận chương trình chính chỉ xử lý được `18` phần tử; cơ sở chính không liệt kê các tập con.

Để kiểm tra đầy đủ các mục tiêu trên dữ liệu nhỏ, có thể sinh giá trị chỉ trong `8` bit và thử mọi mục tiêu `0..255`. Kiểm tra riêng các bit cao như `40` và `63` để phát hiện lỗi kiểu số mà miền nhỏ không thể làm lộ.

Các ca và cách đối chiếu trên là thiết kế thực hành. Bài không khẳng định đã chạy chương trình, benchmark hoặc có một verdict AC từ hệ thống chấm.

## 17. Những tính chất có thể dùng khi tự gỡ lỗi

### Hạng tăng nhiều nhất một sau một lần chèn

`add(x)` chỉ tạo tối đa một trụ mới. Hạng không giảm khi chỉ có chèn và không vượt độ rộng `W`.

### Chèn lại một giá trị không thay đổi không gian

Sau khi đã chèn `x`, chèn lại nó phải trả `false`. Tương tự, chèn một tổ hợp đã biểu diễn được không làm đổi hạng hoặc cực đại.

### Giá trị 0 không làm thay đổi cơ sở

Chèn thêm `0` không thay đổi mọi câu trả lời về tập giá trị XOR, dù nó làm tăng số tập con vị trí.

### Thứ tự đầu vào không đổi không gian sinh

Hoán vị các phần tử đầu vào phải giữ hạng, cực đại và mọi kết quả `contains`. Mảng hàng nội bộ có thể khác.

### Câu trả lời có không mất đi khi chỉ chèn

Nếu `contains(target)` đã đúng, chèn thêm dữ liệu không thể làm nó sai. Cực đại cũng không giảm, vì mọi tập con cũ vẫn là lựa chọn hợp lệ.

### Mỗi hàng có bit cao nhất đúng vị trí của nó

Nếu một bản kiểm tra cho truy cập hàng `basis[i]`, với hàng khác `0` phải có:

```cpp
(basis[i] >> i) == 1
```

Điều này kiểm tra không có bit 1 cao hơn trụ và bit trụ đang bật. Nó chưa tự chứng minh mọi hàng còn sinh đúng không gian dữ liệu, nên cần kết hợp với các đối chiếu khác.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Vì sao hạng không vượt 64 dù n rất lớn?

**Gợi ý giải:** Mỗi hàng độc lập được gắn với một bit trụ riêng trong vector 64 tọa độ. Có tối đa 64 vị trí trụ. Các giá trị thêm vào sau khi đủ chiều đều thuộc không gian đã có.

### Câu 2: add(6) trả false sau khi đã chèn 5 và 3. Có được kết luận không tạo được 6 không?

**Gợi ý giải:** Không. `6=5^3`, nên nó đã biểu diễn được. Trả `false` có nghĩa phần dư bị khử về 0 và hạng không tăng.

### Câu 3: Cơ sở có r hàng thì vì sao có đúng 2^r giá trị khác nhau?

**Gợi ý giải:** Có `2^r` cách chọn hàng. Nếu hai cách cho cùng XOR, XOR hai cách sẽ tạo một tổ hợp không rỗng bằng 0, trái với tính độc lập. Vì vậy mọi cách chọn cho một giá trị riêng.

### Câu 4: Tại sao thuật toán cực đại phải dựa vào dạng bit trụ?

**Gợi ý giải:** Khi quyết định ở bit `i`, mọi hàng xử lý sau có trụ thấp hơn và không đổi bit đó. Nhờ vậy tối ưu bit cao là quyết định không thể bị phá bởi phần còn lại. Mảng thô không bảo đảm tính chất này.

### Câu 5: contains(0) có chứng minh tồn tại tập con không rỗng tạo 0 không?

**Gợi ý giải:** Không. Tập rỗng luôn tạo 0. Với `n` vị trí ban đầu và hạng `r`, có tập con không rỗng tạo 0 khi và chỉ khi `n>r`.

### Câu 6: Có thể trả số giá trị khác nhau bằng Mask{1} << rank() cho mọi trường hợp không?

**Gợi ý giải:** Không. Khi hạng bằng 64, phép dịch không hợp lệ và `2^64` cũng không chứa được trong `Mask`. Cần số lớn hoặc tính theo modulo tùy yêu cầu.

### Câu 7: Cơ sở toàn mảng chứa 5 thì có chắc có đoạn liên tiếp XOR bằng 5 không?

**Gợi ý giải:** Không. Với `[1,2,4]`, tập con chọn `1` và `4` tạo `5`, nhưng không có đoạn liên tiếp nào có XOR đó. Cơ sở lưu không gian tập con tùy ý.

### Câu 8: Tại sao không được xóa giá trị gốc bằng cách xóa một hàng cơ sở tương ứng?

**Gợi ý giải:** Hàng có thể là tổ hợp của nhiều giá trị, và các giá trị từng bị bỏ vì phụ thuộc có thể cung cấp một cơ sở thay thế sau khi xóa. Bản chỉ chèn đã bỏ thông tin lịch sử cần cho việc cập nhật ngược như vậy.