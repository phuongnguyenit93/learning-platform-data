# Ứng dụng cơ sở tuyến tính trong quan hệ phụ thuộc

Khi một bài yêu cầu xét XOR của nhiều tập con, duyệt tất cả 2ⁿ tập con thường không thể đáp ứng giới hạn thời gian. Tuy nhiên, n số nguyên B bit chỉ có thể mang tối đa B hướng độc lập. **Cơ sở tuyến tính XOR** giữ lại lượng thông tin nhỏ đó để phát hiện phần tử dư thừa, kiểm tra một giá trị có biểu diễn được hay không và đếm các cách biểu diễn.

Bài này tập trung vào **quan hệ phụ thuộc trên trường nhị phân F₂**. Đây là mô hình thường gặp trong lập trình thi đấu khi phép kết hợp là XOR, không phải phép cộng số nguyên thông thường.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn có thể:

- Chuyển điều kiện XOR của tập con thành quan hệ tuyến tính.
- Xây dựng cơ sở theo bit trụ, xác định hạng và phần tử phụ thuộc.
- Kiểm tra một giá trị có thuộc không gian sinh hay không.
- Suy ra số tập con cho mỗi kết quả XOR từ số chiều tự do.
- Khôi phục một quan hệ phụ thuộc khi cần chỉ ra các chỉ số cụ thể.
- Chọn ca kiểm thử cho các lỗi bit, số 0, phần tử trùng và cách đếm.

Bạn cần biết biểu diễn nhị phân, các phép XOR, dịch bit và cách phân tích độ phức tạp. Trong các ví dụ, một tập con được xác định bởi **chỉ số**, nên hai phần tử bằng nhau ở hai vị trí vẫn là hai lựa chọn khác nhau.

## 2. Từ số nguyên đến vector trên F₂

### 2.1. Vì sao XOR là phép cộng vector?

Viết số nguyên không âm dưới dạng B bit:

```text
a = (a[B-1], ..., a[1], a[0]), với mỗi a[j] thuộc {0, 1}.
```

Trên trường F₂, phép cộng và phép nhân đều lấy modulo 2:

| Phép toán | Kết quả |
|---|---:|
| 0 + 0 | 0 |
| 0 + 1 | 1 |
| 1 + 0 | 1 |
| 1 + 1 | 0 |
| 1 × 1 | 1 |

Cộng từng tọa độ như vậy chính là XOR. Đặc biệt:

```text
a XOR a = 0
a XOR 0 = a
```

Mỗi hệ số chỉ có hai giá trị: 0 nghĩa là không chọn phần tử, 1 nghĩa là chọn phần tử.

Với dãy a₁, a₂, ..., aₙ, biểu thức

```text
c₁a₁ XOR c₂a₂ XOR ... XOR cₙaₙ, với cᵢ thuộc {0, 1}
```

chính là XOR của một tập con chỉ số. Ở đây cᵢaᵢ chỉ là 0 hoặc aᵢ.

### 2.2. Phụ thuộc tuyến tính nghĩa là gì?

Dãy vector phụ thuộc tuyến tính nếu tồn tại một bộ hệ số **không đồng thời bằng 0** sao cho:

```text
c₁a₁ XOR c₂a₂ XOR ... XOR cₙaₙ = 0.
```

Tương đương: tồn tại một tập con **không rỗng** có XOR bằng 0.

Ví dụ:

```text
3 = 0011
5 = 0101
6 = 0110

3 XOR 5 XOR 6 = 0000.
```

Ba số 3, 5, 6 phụ thuộc vì 6 = 3 XOR 5. Chỉ cần giữ 3 và 5 để sinh ra mọi XOR mà cả ba số tạo được.

Hai trường hợp cần nhớ:

- Một phần tử bằng 0 đã tự tạo thành quan hệ phụ thuộc.
- Hai phần tử bằng nhau tạo thành quan hệ phụ thuộc vì a XOR a = 0.

Không được nhầm với phụ thuộc tuyến tính trên số thực. Ở đây mỗi số được coi là một vector bit, không phải một vector một chiều trên số thực; các phép biến đổi cũng phải thực hiện trên F₂.

## 3. Không gian sinh, cơ sở và hạng

**Không gian sinh** của dãy là tập hợp mọi XOR tập con, có cả 0 do tập rỗng tạo ra.

Một **cơ sở** là một tập vector độc lập sinh ra đúng không gian đó. Số vector trong cơ sở gọi là **hạng**, ký hiệu r.

Các kết luận quan trọng:

| Đại lượng | Giá trị |
|---|---|
| Số phần tử đầu vào | n |
| Hạng | r, với 0 ≤ r ≤ min(n, B) |
| Số giá trị XOR phân biệt | 2ʳ |
| Số chiều của các quan hệ phụ thuộc | n − r |

Vì các vector cơ sở độc lập, hai tập con khác nhau của cơ sở không thể có cùng XOR. Nếu có, XOR hai tập con ấy sẽ tạo thành một quan hệ phụ thuộc không rỗng.

Một cơ sở không nhất thiết là tập con nguyên vẹn của các số ban đầu. Thuật toán có thể lưu các **tổ hợp XOR đã biến đổi**. Điều cần giữ là không gian sinh, không phải hình thức từng phần tử.

Ví dụ, với cùng ba số 3, 5, 6: thứ tự chèn [3, 5, 6] cho các vector lưu là 3 và 5; thứ tự [6, 5, 3] cho các vector lưu là 6 và 3 sau khi khử. Hai cấu trúc khác nhau nhưng sinh cùng một không gian.

## 4. Tổ chức cơ sở bằng bit trụ

Với B bit, tạo mảng **basis[0 ... B−1]**, ban đầu toàn 0.

Quy ước:

- basis[p] = 0: chưa có vector trụ tại bit p.
- basis[p] ≠ 0: bit 1 cao nhất của vector đó là p.
- Mỗi vị trí chỉ lưu một vector.

Nếu hai vector đều có bit 1 cao nhất tại p, XOR chúng sẽ xóa bit p. Bài toán được đưa xuống các bit thấp hơn. Đây là phép khử Gauss trên F₂, được tổ chức theo các bit.

### 4.1. Thuật toán chèn

Để chèn x, xét p từ B−1 xuống 0:

1. Nếu bit p của x bằng 0, bỏ qua.
2. Nếu basis[p] đã tồn tại, gán x = x XOR basis[p].
3. Nếu basis[p] chưa tồn tại, đặt basis[p] = x rồi kết thúc: hạng tăng 1.
4. Nếu xét hết các bit mà x trở thành 0, phần tử mới phụ thuộc vào các phần tử đã có: hạng không tăng.

```text
insert(x):
    for p = B-1 downto 0:
        if bit p của x bằng 0:
            continue
        if basis[p] khác 0:
            x = x XOR basis[p]
        else:
            basis[p] = x
            rank = rank + 1
            return INDEPENDENT
    return DEPENDENT
```

Cơ sở này chưa cần được khử hoàn toàn ở mọi cột. Một vector tại p có thể còn chứa các bit thấp hơn. Với thao tác chèn và kiểm tra thuộc không gian sinh, bất biến về **bit 1 cao nhất** là đủ.

### 4.2. Vì sao thuật toán đúng?

Trước mỗi bước, x hiện tại bằng giá trị đầu vào XOR với một tổ hợp các vector cơ sở. Vì vậy:

- Nếu x về 0, giá trị ban đầu là XOR của các vector đã có, nên không mở rộng không gian sinh.
- Nếu dừng ở một bit p chưa có trụ, x không thể thuộc không gian sinh hiện tại.

Để thấy ý thứ hai, xét một tổ hợp không rỗng của các vector cơ sở. Trong các vector được chọn, vector có bit trụ cao nhất quyết định bit 1 cao nhất của tổ hợp: không vector có trụ thấp hơn nào xóa được bit đó. Vì không có trụ p, không tổ hợp nào có bit 1 cao nhất đúng bằng p.

Khi thêm vector mới, không gian sinh tăng thêm đúng một chiều. Phép XOR khử không làm mất thông tin vì có thể đảo ngược bằng cùng phép XOR.

### 4.3. Thứ tự chèn thay đổi điều gì?

Hạng cuối cùng và không gian sinh không phụ thuộc thứ tự chèn. Tuy nhiên:

- Nội dung từng ô basis có thể thay đổi.
- Phần tử nào bị coi là dư thừa so với các phần tử trước đó có thể thay đổi.
- Quan hệ phụ thuộc được khôi phục có thể khác nhau.

Do đó, nếu bài yêu cầu “vị trí đầu tiên phụ thuộc vào tiền tố trước nó”, bạn phải xử lý theo đúng thứ tự đầu vào.

## 5. Ví dụ chạy tay: phát hiện một quan hệ dư thừa

Xét dãy:

```text
a₁ = 3 = 0011
a₂ = 5 = 0101
a₃ = 6 = 0110
a₄ = 9 = 1001
```

Dùng B = 4 chỉ để minh họa.

| Lần chèn | Phép khử | Kết quả |
|---|---|---|
| 3 | Bit cao nhất là 1, chưa có trụ | basis[1] = 0011 |
| 5 | Bit cao nhất là 2, chưa có trụ | basis[2] = 0101 |
| 6 | 0110 XOR 0101 = 0011; tiếp tục XOR 0011 = 0000 | Phụ thuộc |
| 9 | Bit cao nhất là 3, chưa có trụ | basis[3] = 1001 |

Cuối cùng n = 4, r = 3. Lần chèn thứ ba cho biết:

```text
a₃ XOR a₂ XOR a₁ = 0.
```

Không gian sinh có 2³ = 8 giá trị:

```text
{0, 3, 5, 6, 9, 10, 12, 15}.
```

Lưu ý: giữ lại phần tử phụ thuộc trong danh sách lựa chọn vẫn ảnh hưởng đến **số cách chọn tập con**, dù không làm tăng số kết quả XOR phân biệt.

## 6. Kiểm tra một giá trị có biểu diễn được hay không

Để kiểm tra x có thuộc không gian sinh, cũng khử từ bit cao xuống thấp:

- Nếu bit p của x bằng 1 nhưng không có basis[p], không thể tạo ra x.
- Nếu có trụ, XOR với trụ đó để xóa bit p.
- Nếu x về 0, x biểu diễn được.

```text
contains(x):
    for p = B-1 downto 0:
        if bit p của x bằng 0:
            continue
        if basis[p] bằng 0:
            return false
        x = x XOR basis[p]
    return true
```

Với cơ sở vừa xây dựng:

```text
x = 10 = 1010
1010 XOR basis[3] = 1010 XOR 1001 = 0011
0011 XOR basis[1] = 0011 XOR 0011 = 0000
```

Vậy 10 biểu diễn được, chẳng hạn a₁ XOR a₄ = 3 XOR 9 = 10.

Ngược lại, với x = 1 = 0001, không có trụ tại bit 0 nên x không biểu diễn được.

Đây là kiểm tra tồn tại tập con **bất kỳ**, không tự bảo đảm tập con có số phần tử cố định, liên tiếp hay thỏa một điều kiện phụ khác.

## 7. Từ hạng đến số quan hệ phụ thuộc và số cách biểu diễn

### 7.1. Vì sao có n − r chiều tự do?

Xét ánh xạ từ vector chọn chỉ số đến giá trị XOR:

```text
T: F₂ⁿ → F₂ᴮ
T(c₁, ..., cₙ) = c₁a₁ XOR ... XOR cₙaₙ.
```

- Ảnh của T là không gian sinh, có số chiều r.
- Hạt nhân của T, ký hiệu ker(T), gồm các vector chọn chỉ số có XOR bằng 0.
- Định lý hạng và số chiều hạt nhân cho dim ker(T) = n − r.

Vì thế có **2ⁿ⁻ʳ tập con XOR bằng 0**, tính cả tập rỗng. Nếu chỉ đếm các tập con không rỗng, kết quả là:

```text
2^(n-r) - 1.
```

Số n − r là số quan hệ độc lập cần để sinh mọi quan hệ, **không phải tổng số quan hệ không rỗng**.

Cũng có thể hiểu qua thuật toán: có r lần chèn tăng hạng và n − r lần chèn phụ thuộc. Nếu ghi lại quan hệ ở mỗi lần thất bại, quan hệ ấy chứa chỉ số vừa chèn nhưng không chứa chỉ số ở tương lai. Nhờ chỉ số mới đó, n − r quan hệ thu được độc lập với nhau.

### 7.2. Mỗi giá trị biểu diễn được có bao nhiêu cách?

Giả sử một tập con có vector chọn c₀ tạo ra x. Với mọi k trong ker(T):

```text
T(c₀ XOR k) = T(c₀) XOR T(k) = x XOR 0 = x.
```

Ngược lại, nếu T(c) = x thì T(c XOR c₀) = 0. Do đó mọi cách tạo x có dạng duy nhất c₀ XOR k.

Suy ra:

| Trạng thái của x | Số tập con có XOR bằng x |
|---|---:|
| Không thuộc không gian sinh | 0 |
| Thuộc không gian sinh | 2ⁿ⁻ʳ |

Tất cả các giá trị đạt được đều có cùng số cách biểu diễn.

Trong ví dụ n = 4, r = 3:

- XOR bằng 0 có 2 cách: tập rỗng và {1, 2, 3}.
- XOR bằng 10 có 2 cách: {1, 4} và {2, 3, 4}.
- XOR bằng 1 có 0 cách.

Kiểm tra tổng: 2ʳ kết quả, mỗi kết quả có 2ⁿ⁻ʳ cách, nên tổng cộng đúng 2ⁿ tập con.

Nếu loại tập rỗng, chỉ số cách tạo **x = 0** giảm đi 1. Với x khác 0, tập rỗng vốn không được tính.

## 8. Khôi phục các chỉ số tạo thành một quan hệ

Một cơ sở chỉ lưu giá trị và hạng không thể trực tiếp trả về các chỉ số của quan hệ. Muốn làm được điều đó, phải mang theo nguồn gốc trong lúc khử.

### 8.1. Bất biến nguồn gốc

Với mỗi vector cơ sở, lưu thêm một mặt nạ chỉ số **source[p]** sao cho:

```text
basis[p] = XOR của các aᵢ có bit i được bật trong source[p].
```

Khi xử lý aᵢ:

1. Đặt x = aᵢ và mask chỉ chứa chỉ số i.
2. Mỗi lần x = x XOR basis[p], đồng thời đặt mask = mask XOR source[p].
3. Nếu tạo trụ mới, lưu cả x và mask.
4. Nếu x về 0, các chỉ số trong mask là một quan hệ phụ thuộc.

Phải dùng XOR cho mặt nạ, không dùng OR. Một chỉ số xuất hiện hai lần cần bị loại đi vì aᵢ XOR aᵢ = 0.

Trong ví dụ a₃ = 6:

| Trạng thái | x | Tập chỉ số trong mask |
|---|---:|---|
| Bắt đầu | 6 | {3} |
| XOR trụ chứa 5 | 3 | {2, 3} |
| XOR trụ chứa 3 | 0 | {1, 2, 3} |

Khi x về 0, mask vẫn không rỗng: bit của chỉ số hiện tại i chưa từng xuất hiện trong các nguồn gốc được tạo từ tiền tố trước đó.

### 8.2. Mã minh họa khi số phần tử không quá 60

Đoạn mã sau dùng một số 64 bit làm mặt nạ chỉ số, nên chỉ áp dụng khi **n ≤ 60**, đánh số id từ 0 đến n−1. Giá trị đầu vào vẫn có thể dùng tối đa 60 bit.

```cpp
#include <array>
#include <cstdint>
#include <optional>

struct BasisWithRelation {
    static constexpr int B = 60;
    std::array<std::uint64_t, B> basis{};
    std::array<std::uint64_t, B> source{};

    // Mỗi id được chèn đúng một lần, theo thứ tự tăng dần.
    // nullopt: thêm được một vector độc lập.
    // Có giá trị: mặt nạ của một tập con không rỗng có XOR bằng 0.
    std::optional<std::uint64_t> insert(std::uint64_t x, int id) {
        std::uint64_t mask = 1ULL << id;

        for (int p = B - 1; p >= 0; --p) {
            if (((x >> p) & 1ULL) == 0) continue;

            if (basis[p] != 0) {
                x ^= basis[p];
                mask ^= source[p];
            } else {
                basis[p] = x;
                source[p] = mask;
                return std::nullopt;
            }
        }
        return mask;
    }
};
```

Để đọc kết quả, duyệt các bit bật trong mặt nạ và lấy các chỉ số tương ứng. Nếu n lớn hơn giới hạn của mặt nạ, cần biểu diễn nguồn gốc bằng bitset nhiều từ hoặc một cấu trúc truy vết phù hợp. Khi đó chi phí bộ nhớ và phép XOR tăng theo số từ dùng cho nguồn gốc; không còn được coi toàn bộ thao tác là O(B) như cơ sở chỉ lưu giá trị.

Đừng bật truy vết nếu đề chỉ hỏi hạng, tồn tại hoặc số cách. Thông tin dư thừa này có thể làm lời giải vượt giới hạn bộ nhớ.

## 9. Bài toán mẫu: đếm tập con cho nhiều truy vấn

### 9.1. Đề bài

Cho n số nguyên không âm a₁, ..., aₙ và q truy vấn. Với mỗi giá trị x, hãy in số tập con chỉ số có XOR bằng x, lấy modulo 1 000 000 007.

- 1 ≤ n, q ≤ 200 000.
- 0 ≤ aᵢ, x < 2⁶⁰.
- Tập rỗng được phép chọn và có XOR bằng 0.
- Mỗi chỉ số được chọn tối đa một lần.

Định dạng đầu vào:

```text
n q
a₁ a₂ ... aₙ
x₁
x₂
...
xq
```

Ví dụ:

```text
Input
4 4
3 5 6 9
10
0
1
15

Output
2
2
0
2
```

### 9.2. Phân tích ràng buộc và thuật toán

Duyệt tập con có độ phức tạp 2ⁿ, không khả thi. DP theo mọi giá trị XOR cũng không phù hợp vì không gian giá trị có thể có 2⁶⁰ phần tử.

Ta chỉ cần tối đa 60 vector cơ sở:

1. Chèn toàn bộ n số, lấy hạng r.
2. Tính ways = 2^(n−r) modulo M.
3. Với mỗi x, kiểm tra x có thuộc không gian sinh:
   - Có: in ways.
   - Không: in 0.

Modulo M chỉ áp dụng cho **số cách**. Không lấy các giá trị aᵢ hay các vector cơ sở modulo M vì việc đó làm thay đổi các bit và không gian XOR.

### 9.3. Cài đặt C++17 hoàn chỉnh

```cpp
#include <array>
#include <cstdint>
#include <iostream>

using namespace std;

constexpr long long MOD = 1000000007LL;

long long modPow(long long a, int e) {
    long long result = 1;
    while (e > 0) {
        if (e & 1) result = result * a % MOD;
        a = a * a % MOD;
        e >>= 1;
    }
    return result;
}

struct XorBasis {
    static constexpr int B = 60;
    array<uint64_t, B> basis{};
    int rank = 0;

    bool insert(uint64_t x) {
        for (int p = B - 1; p >= 0; --p) {
            if (((x >> p) & 1ULL) == 0) continue;

            if (basis[p] != 0) {
                x ^= basis[p];
            } else {
                basis[p] = x;
                ++rank;
                return true;
            }
        }
        return false;
    }

    bool contains(uint64_t x) const {
        for (int p = B - 1; p >= 0; --p) {
            if (((x >> p) & 1ULL) == 0) continue;
            if (basis[p] == 0) return false;
            x ^= basis[p];
        }
        return true;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    XorBasis lb;
    for (int i = 0; i < n; ++i) {
        uint64_t a;
        cin >> a;
        lb.insert(a);
    }

    const long long ways = modPow(2, n - lb.rank);

    while (q--) {
        uint64_t x;
        cin >> x;
        cout << (lb.contains(x) ? ways : 0) << '\n';
    }
    return 0;
}
```

### 9.4. Độ phức tạp và tính đúng đắn

Mỗi lần chèn hoặc kiểm tra duyệt B bit, với B = 60:

- Thời gian: O((n + q)B + log n).
- Bộ nhớ phụ: O(B), do đọc và xử lý đầu vào lần lượt.

Tính đúng đắn dựa vào ba mệnh đề:

1. Mỗi lần chèn giữ nguyên không gian sinh của tiền tố đã đọc và số vector cơ sở bằng hạng của tiền tố.
2. Khử truy vấn về 0 khi và chỉ khi truy vấn thuộc không gian sinh.
3. Với mỗi giá trị thuộc không gian sinh, các tập con tạo ra nó tương ứng một-một với các phần tử của hạt nhân, có số lượng 2ⁿ⁻ʳ.

Do đó thuật toán in đúng 0 cho giá trị không đạt được, và đúng số cách modulo M cho mọi giá trị đạt được.

## 10. Các lỗi dễ gặp và ca kiểm thử nên tự tạo

### 10.1. Bỏ qua số 0 khi đếm số phần tử

Số 0 không tăng hạng nhưng tăng số lựa chọn tập con. Với dãy [0, 0, 0], r = 0 và có 8 tập con XOR bằng 0, không phải 1.

### 10.2. Loại phần tử trùng trước khi tính số cách

Với [5, 5], r = 1:

- XOR 0: tập rỗng hoặc chọn cả hai chỉ số.
- XOR 5: chọn chỉ số thứ nhất hoặc chỉ số thứ hai.

Nếu chuyển dãy thành tập giá trị phân biệt trước khi tính n, số cách sẽ sai.

### 10.3. Nhầm 2ʳ với 2ⁿ⁻ʳ

- 2ʳ là số **kết quả XOR khác nhau**.
- 2ⁿ⁻ʳ là số **tập con cho một kết quả đạt được**.

Khi r = n, mỗi kết quả đạt được có đúng một cách biểu diễn và không có tập con không rỗng XOR bằng 0.

### 10.4. Chọn thiếu số bit hoặc dùng kiểu có dấu không phù hợp

Đề cho giá trị nhỏ hơn 2⁶⁰ nên phải duyệt đến bit 59. Nếu chỉ duyệt đến bit 30, các giá trị lớn có thể bị nhận sai thành phụ thuộc.

Dùng uint64_t cho các vector và 1ULL cho hằng dịch bit. Nếu thay đổi giới hạn, phải kiểm tra lại miền giá trị và số bit. Riêng mặt nạ nguồn gốc bị giới hạn bởi **số chỉ số**, không phải số bit của aᵢ.

### 10.5. Khử sai thứ tự hoặc cập nhật không đồng bộ

Luôn khử từ bit cao xuống thấp với quy ước trụ cao nhất. Nếu mang theo nguồn gốc, mỗi phép XOR giá trị phải đi cùng phép XOR nguồn gốc tương ứng.

### 10.6. Bộ kiểm thử nhỏ có chủ đích

| Dãy | Hạng | Nhận xét cần kiểm tra |
|---|---:|---|
| [0] | 0 | XOR 0 có 2 cách; XOR 1 có 0 cách |
| [5, 5] | 1 | XOR 0 và XOR 5 đều có 2 cách |
| [1, 2, 4] | 3 | Mọi giá trị 0 đến 7 đều có đúng 1 cách |
| [3, 5, 6] | 2 | XOR 0 có 2 cách; {1, 2, 3} là quan hệ |
| [2⁵⁹, 2⁵⁹] | 1 | Phải xử lý đúng bit cao nhất được phép |
| [3, 5, 6, 9] | 3 | XOR 1 không đạt được dù nhỏ hơn nhiều giá trị đầu vào |

Để đối chiếu chương trình trên dữ liệu tự sinh với n ≤ 20, có thể duyệt toàn bộ tập con và đếm tần suất từng XOR. Kiểm tra đồng thời:

- Số khóa có tần suất dương bằng 2ʳ.
- Mọi khóa ấy có tần suất bằng 2ⁿ⁻ʳ.
- Hàm contains trả lời đúng cả giá trị xuất hiện lẫn giá trị không xuất hiện.
- Nếu có truy vết, XOR các chỉ số được trả về thực sự bằng 0 và tập chỉ số không rỗng.

Đây là cách phân biệt lỗi ở cấu trúc cơ sở với lỗi ở công thức đếm trước khi nộp lên hệ thống chấm.

## 11. Khi nào cơ sở tuyến tính chưa đủ?

Cơ sở lưu **khả năng biểu diễn**, không giữ mọi đặc điểm của các tập con gốc.

| Yêu cầu thêm của đề | Điều cần chú ý |
|---|---|
| Chọn đúng k phần tử | Kiểm tra thuộc không gian sinh không theo dõi số lượng phần tử |
| Tìm số phần tử ít nhất | Cơ sở thông thường không tối ưu trọng số của cách biểu diễn |
| Chỉ chọn trong một đoạn | Cơ sở toàn dãy có thể dùng phần tử ngoài đoạn |
| Xóa một phần tử | Không thể tùy ý xóa một trụ rồi coi phần còn lại là cơ sở đúng |
| Phép cộng modulo p với p khác 2 | Cần đại số trên trường tương ứng; XOR không thay thế phép cộng đó |

Đừng áp dụng công thức 2ⁿ⁻ʳ khi các tập con bị ràng buộc thêm. Công thức dựa trên việc mọi vector chọn trong F₂ⁿ đều được phép.

## 12. Bài tập tự luyện

### Bài 1: Hai nguồn phụ thuộc khác nhau

Cho dãy [1, 2, 3, 0]:

1. Xác định hạng.
2. Chỉ ra hai quan hệ phụ thuộc độc lập.
3. Có bao nhiêu tập con không rỗng có XOR bằng 0?
4. Có bao nhiêu tập con có XOR bằng 2?

### Bài 2: Không nhầm giá trị với chỉ số

Cho dãy [7, 7, 7]. Hãy tính số tập con có XOR bằng 0 và số tập con có XOR bằng 7. Giải thích tại sao r = 1 không có nghĩa chỉ có một tập con tạo ra 7.

### Bài 3: Phát hiện phụ thuộc trực tuyến

Lần lượt nhận [1, 2, 4, 7, 8]:

1. Vị trí nào là lần đầu chèn không tăng hạng?
2. Viết một quan hệ phụ thuộc tại thời điểm đó.
3. Sau khi đọc hết dãy, giá trị 15 có biểu diễn được không? Có bao nhiêu cách?

### Tự đối chiếu

- **Bài 1:** r = 2. Có thể chọn hai quan hệ {1, 2, 3} và {4}. Số tập con không rỗng XOR bằng 0 là 2^(4−2)−1 = 3. XOR bằng 2 có 4 cách.
- **Bài 2:** r = 1, nên mỗi giá trị đạt được có 2^(3−1) = 4 cách. XOR bằng 0 ứng với chọn 0 hoặc 2 chỉ số; XOR bằng 7 ứng với chọn 1 hoặc 3 chỉ số.
- **Bài 3:** Vị trí 4 phụ thuộc vì 1 XOR 2 XOR 4 XOR 7 = 0. Hạng cuối là 4. Giá trị 15 = 7 XOR 8 đạt được và có 2^(5−4) = 2 cách: {4, 5} và {1, 2, 3, 5}.

## 13. Tóm tắt để áp dụng trong phòng thi

1. Xác nhận phép kết hợp là XOR và mỗi phần tử được chọn 0 hoặc 1 lần.
2. Xem mỗi số B bit như một vector trong F₂ᴮ.
3. Khử từ bit cao xuống thấp để giữ tối đa B trụ.
4. Chèn về 0 nghĩa là phần tử mới phụ thuộc; tạo trụ mới nghĩa là hạng tăng.
5. Với n phần tử và hạng r, có 2ʳ kết quả XOR và 2ⁿ⁻ʳ cách cho mỗi kết quả đạt được.
6. Muốn đưa ra chỉ số cụ thể thì lưu nguồn gốc trong lúc khử, không chỉ lưu các giá trị cơ sở.
