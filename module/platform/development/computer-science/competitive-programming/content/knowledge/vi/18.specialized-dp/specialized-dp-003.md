# Sử dụng SOS DP để tổng hợp thông tin trên các tập con

Khi mỗi trạng thái là một tập được biểu diễn bằng bitmask, ta thường cần tổng hợp thông tin của mọi tập con nằm trong nó. Nếu làm riêng cho từng mặt nạ, các phép cộng bị lặp rất nhiều: cùng một giá trị của tập nhỏ được đưa vào nhiều tập lớn qua những lần duyệt độc lập.

SOS DP, thường được gọi là Sum over Subsets DP, tổ chức lại công việc theo từng vị trí bit. Với một bảng có `2^n` mặt nạ, nó tính tổng trên các tập con cho mọi mặt nạ trong `O(n * 2^n)` thời gian. Điểm quan trọng là thứ tự theo bit tạo một cách ghép duy nhất cho mỗi đóng góp, tránh vừa tính thừa vừa đếm trùng.

Bài này xây dựng phép biến đổi từ định nghĩa, chứng minh bất biến, cài đặt C++17 và áp dụng vào truy vấn tập con, tập rời nhau. Những kết quả trong ví dụ là giá trị đối chiếu suy ra từ dữ liệu, không phải báo cáo chạy chương trình hoặc kết quả nộp trên hệ thống chấm.

## 1. Bài toán cần tính chính xác là gì?

Cho vũ trụ có n phần tử, đánh số từ 0 đến `n - 1`. Bit i bằng 1 nghĩa là phần tử i có mặt trong tập. Mọi mặt nạ hợp lệ nằm trong đoạn:

```text
0 <= mask < 2^n
```

Có một giá trị `f[mask]` cho mỗi tập. Ta muốn tính:

```text
F[mask] = tổng f[sub] trên mọi sub là tập con của mask.
```

Quan hệ tập con được kiểm tra bởi:

```cpp
(sub & mask) == sub
```

Công thức tính cả tập rỗng `sub = 0` và chính tập `sub = mask`. Nếu đề muốn bỏ một trong hai, phải điều chỉnh theo đúng yêu cầu sau khi xác định phép tổng hợp.

Ví dụ n bằng 3, `mask = 101₂` biểu diễn `{0, 2}`. Khi đó:

```text
F[101₂] = f[000₂] + f[001₂] + f[100₂] + f[101₂]
```

Các mặt nạ `010₂`, `011₂`, `110₂`, `111₂` không phải tập con của `101₂` vì chứa bit 1 mà mặt nạ gốc không có.

### 1.1. Một giá trị cho mỗi tập khác với một đối tượng cho mỗi tập

Bảng f có thể biểu diễn:

- Tần suất các đối tượng có đúng tập thuộc tính mask.
- Tổng trọng số của các đối tượng có cùng mask.
- Điểm tốt nhất đạt được tại đúng mask.
- Một cờ cho biết có xuất hiện đối tượng mang mask hay không.

Nếu nhiều đối tượng có cùng mặt nạ và cần đếm theo danh tính đối tượng, phải tăng tần suất, không chỉ đánh dấu 1. SOS DP tổng hợp những gì đã đặt vào f; nó không khôi phục số lần xuất hiện bị mất khi tạo bảng.

### 1.2. SOS DP tính mọi truy vấn cùng lúc

Nếu chỉ có một mặt nạ truy vấn với k bit 1, duyệt trực tiếp `2^k` mặt nạ con có thể đơn giản hơn. Lợi ích của SOS DP rõ khi cần trả lời cho rất nhiều mặt nạ hoặc cần toàn bộ bảng F.

Không phải cứ thấy một tập nhỏ là phải cấp phát bảng `2^n`. Cần so chi phí chuẩn bị toàn bộ bảng với số truy vấn và độ thưa của từng truy vấn.

## 2. Vì sao cách trực tiếp có thể tốn 3^n?

Với một mask cố định, có thể duyệt mọi tập con bằng:

```cpp
unsigned int sub = mask;
while (true) {
    answer += f[sub];
    if (sub == 0) break;
    sub = (sub - 1) & mask;
}
```

Trong đoạn minh họa, mask và sub là mặt nạ hợp lệ trong một kiểu đủ rộng; answer có kiểu chứa được tổng. Điểm dừng trước khi cập nhật từ 0 tránh vòng lặp quay lại mask do số học không dấu.

Nếu có k bit 1 trong mask, vòng lặp thực hiện `2^k` lượt. Khi làm cho mọi mask, tổng số cặp `(mask, sub)` với `sub` là tập con của mask là `3^n`.

Mỗi phần tử của vũ trụ có ba khả năng:

1. Không nằm trong mask.
2. Nằm trong mask nhưng không nằm trong sub.
3. Nằm trong cả mask và sub.

Ba lựa chọn độc lập cho mỗi phần tử dẫn đến `3^n` cặp. Do đó, cách tính mọi F riêng biệt có thời gian `O(3^n)` nếu công việc mỗi cặp hằng số.

Một cách còn thô hơn là thử mọi sub trong `0..2^n - 1` cho mỗi mask rồi lọc quan hệ tập con. Cách đó xét `4^n` cặp ứng viên, nhiều hơn số cặp thực sự hợp lệ.

### 2.1. So số lượng công việc

Với n bằng 20:

```text
2^20       = 1048576
20 * 2^20  = 20971520
3^20       = 3486784401
```

Đây là số lượng theo mô hình, không phải thời gian đo trên máy. Tuy vậy, khoảng cách cho thấy lý do cần chia sẻ công việc giữa các mặt nạ thay vì tính từng tổng độc lập.

SOS DP chuẩn chỉ thực hiện phép cộng ở một nửa số mặt nạ trong mỗi lượt bit, tức `n * 2^(n - 1)` phép cộng khi n lớn hơn 0. Vòng kiểm tra điều kiện vẫn có `n * 2^n` lượt trong cách viết cơ bản.

## 3. Chia công việc theo từng bit

Ban đầu:

```text
dp[mask] = f[mask]
```

Ở thời điểm này, mỗi mặt nạ chỉ nhận thông tin của chính nó. Chưa cho phép xóa bit nào để tạo tập con nhỏ hơn.

Xử lý lần lượt bit 0, bit 1, ..., bit `n - 1`. Khi xử lý bit b:

- Nếu mask không có bit b, không có lựa chọn xóa bit ấy; giữ nguyên.
- Nếu mask có bit b, những tập con cần tính được chia thành nhóm giữ bit b và nhóm bỏ bit b.

Nhóm giữ bit đã nằm trong giá trị cũ của `dp[mask]`. Nhóm bỏ bit được lấy từ mặt nạ giống mask nhưng tắt b:

```cpp
dp[mask] += dp[mask ^ bit];
```

Chỉ thực hiện khi `(mask & bit) != 0`.

Phép XOR tắt đúng bit b vì điều kiện đã bảo đảm bit đó bằng 1. Có thể viết `mask & ~bit` cho chỉ số nguồn; trong điều kiện này hai cách cho cùng mặt nạ.

### 3.1. Mã khung

```cpp
vector<long long> dp = f;

for (int b = 0; b < n; ++b) {
    unsigned int bit = 1u << b;
    for (unsigned int mask = 0; mask < total; ++mask) {
        if ((mask & bit) != 0) {
            dp[mask] += dp[mask ^ bit];
        }
    }
}
```

Đoạn mã dùng `total = 2^n` đã tạo đúng kiểu. Trong các chương trình hoàn chỉnh phía sau, n không quá 20, phép dịch được thực hiện trên kiểu không dấu đủ rộng và tổng dùng 64 bit khi cần.

Cần hiểu vì sao vòng bit ở ngoài và vì sao cập nhật tại chỗ không làm dùng lại đóng góp vừa được cộng trong cùng lượt. Hai vấn đề này được giải thích bằng bất biến tiếp theo.

## 4. Bất biến: những bit nào đã được phép bỏ?

Sau khi xử lý k bit đầu, tức các bit `0..k - 1`, giá trị `dp[mask]` bằng tổng f[sub] với các điều kiện:

1. sub là tập con của mask.
2. Ở các bit chưa xử lý `k..n - 1`, sub phải giống mask.
3. Ở các bit đã xử lý, sub được phép giữ hoặc bỏ các bit 1 của mask.

Nói cách khác, chỉ các bit đã xử lý mới được tự do xóa khỏi mask. Các bit 0 không thể tự bật lên.

### 4.1. Cơ sở k bằng 0

Chưa có bit nào được phép bỏ. sub phải giống mask ở mọi vị trí, nên chỉ có `sub = mask`. Giá trị `dp[mask] = f[mask]` đúng với bất biến.

### 4.2. Xử lý thêm bit b bằng k

Nếu mask không có bit b, mọi tập con cũng không có bit ấy. Không cần thêm nhóm nào, nên giá trị giữ nguyên.

Nếu mask có bit b, các tập con sau lượt này được chia thành hai nhóm rời nhau:

- Giữ bit b: được đếm bởi giá trị cũ của `dp[mask]`.
- Bỏ bit b: được đếm bởi giá trị cũ của `dp[mask ^ bit]`.

Ở các bit chưa xử lý khác, hai nguồn có cùng yêu cầu với mask. Ở các bit đã xử lý, cả hai cho cùng các lựa chọn xóa. Hai nhóm không giao nhau vì một nhóm có bit b, nhóm kia không có.

Cộng hai giá trị vì thế vừa đầy đủ vừa không đếm trùng.

### 4.3. Sau k bằng n

Không còn bit chưa xử lý, nên điều kiện duy nhất là sub là tập con của mask. Bất biến trở thành:

```text
dp[mask] = tổng f[sub] với sub là tập con của mask = F[mask].
```

Đó là kết quả cần tính cho mọi mask.

### 4.4. Vì sao cập nhật tại chỗ an toàn?

Ở lượt bit b, chỉ những mask có bit b bằng 1 được thay đổi. Mọi nguồn `mask ^ bit` có bit b bằng 0, nên không bị ghi trong cả lượt b.

Vì vậy khi đọc nguồn, ta luôn lấy đúng giá trị trước lượt hiện tại, dù cùng một mảng được dùng làm nguồn và đích. Đó là lý do vòng mask có thể tăng hoặc giảm trong một lượt bit mà vẫn đúng.

Không suy từ đây rằng hai vòng bit và mask có thể đổi chỗ. Tính an toàn chỉ áp dụng khi mỗi lượt hoàn tất cùng một bit cho toàn bảng trước khi sang bit tiếp theo.
## 5. Theo dõi đầy đủ một bảng ba bit

Cho n bằng 3 và bảng ban đầu:

```text
f = [1, 2, 0, 3, 1, 0, 4, 2]
```

Đây là một giá trị cho mỗi mask từ 0 đến 7, không phải một danh sách mặt nạ đầu vào. Bảng sau cho thấy giá trị qua từng lượt:

| mask | Nhị phân | Ban đầu | Sau bit 0 | Sau bit 1 | Sau bit 2 |
|---:|---|---:|---:|---:|---:|
| 0 | `000` | 1 | 1 | 1 | 1 |
| 1 | `001` | 2 | 3 | 3 | 3 |
| 2 | `010` | 0 | 0 | 1 | 1 |
| 3 | `011` | 3 | 3 | 6 | 6 |
| 4 | `100` | 1 | 1 | 1 | 2 |
| 5 | `101` | 0 | 1 | 1 | 4 |
| 6 | `110` | 4 | 4 | 5 | 6 |
| 7 | `111` | 2 | 6 | 7 | 13 |

Xét riêng mask `101₂ = 5`:

- Ban đầu chỉ có `f[101] = 0`.
- Sau bit 0, nhận thêm `f[100] = 1`, tổng bằng 1.
- Sau bit 1, giữ nguyên vì mask không có bit 1.
- Sau bit 2, nhận giá trị của `001`, lúc đó đã gồm `f[001] + f[000] = 3`.

Kết quả:

```text
F[101] = f[101] + f[100] + f[001] + f[000]
       = 0 + 1 + 2 + 1
       = 4.
```

Với mask đầy đủ `111`, mọi tập đều là tập con, nên kết quả bằng tổng cả bảng f, tức 13. Với mask 0, chỉ có một tập con là chính tập rỗng, nên F[0] giữ bằng f[0].

## 6. Đổi hai vòng lặp có thể làm đếm trùng

Một cài đặt sai thường gặp là:

```cpp
for (unsigned int mask = 0; mask < total; ++mask) {
    for (int b = 0; b < n; ++b) {
        unsigned int bit = 1u << b;
        if ((mask & bit) != 0) {
            dp[mask] += dp[mask ^ bit];
        }
    }
}
```

Các nguồn nhỏ hơn mask đã được tổng hợp qua nhiều bit. Khi cộng nhiều nguồn ấy, cùng một tập nhỏ có thể xuất hiện ở nhiều nguồn.

Phản ví dụ nhỏ nhất đủ thấy lỗi:

```text
n = 2
f[0] = 1
f[1] = f[2] = f[3] = 0
```

Đáp án đúng là F[mask] bằng 1 cho cả bốn mask, vì mọi mặt nạ đều chứa tập rỗng.

Trong mã sai:

```text
dp[1] nhận dp[0], thành 1
dp[2] nhận dp[0], thành 1
dp[3] nhận dp[2] và dp[1], thành 2
```

Cả hai nguồn đều đã chứa đóng góp của f[0], nên nó bị cộng hai lần vào dp[3].

Điểm sai không phải thứ tự mask tăng dần nói chung. Điểm sai là đánh mất các lớp theo bit đã xử lý. Công thức SOS cần phân biệt nhóm giữ hoặc bỏ **một bit mới**, dựa trên cùng một giai đoạn trước.

### 6.1. Có thể đổi thứ tự xử lý các bit không?

Có. Có thể xử lý bit từ cao xuống thấp hoặc theo bất kỳ hoán vị cố định nào, miễn mỗi bit được xử lý đúng một lượt trên toàn bảng và cùng quy tắc nguồn, đích.

Bất biến khi ấy dùng tập các bit đã xử lý thay cho cụm “k bit đầu”. Sau khi mọi bit đã được cho phép xóa, kết quả vẫn là tổng trên mọi tập con.

Không xử lý lặp lại một bit trên cùng bảng biến đổi. Với phép cộng, lượt lặp lại có thể cộng thêm đóng góp đã có và làm sai kết quả.

## 7. C++17: tính tổng tập con cho toàn bộ bảng

### 7.1. Đầu vào và miền số

Đầu vào gồm n, sau đó đúng `2^n` số `f[0], f[1], ..., f[2^n - 1]`.

```text
0 <= n <= 20
|f[mask]| <= 10^6
```

In `2^n` kết quả F theo thứ tự mặt nạ tăng dần. Giá trị có thể âm; phép biến đổi tổng vẫn đúng vì chứng minh dựa trên phân hoạch các chỉ số được cộng, không dựa trên dấu của f.

Mỗi F có không quá `2^20` số hạng. Trị tuyệt đối không vượt `1048576 * 10^6`, nên dùng `long long` để chứa tổng. Kiểu mặt nạ dùng `uint32_t`; n không quá 20 nên mọi phép dịch tạo cận hoặc bit đều nằm trong độ rộng.

### 7.2. Chương trình

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    uint32_t total = uint32_t{1} << n;

    vector<long long> sum(total);
    for (long long &value : sum) cin >> value;

    for (int b = 0; b < n; ++b) {
        uint32_t bit = uint32_t{1} << b;
        for (uint32_t mask = 0; mask < total; ++mask) {
            if ((mask & bit) != 0) {
                sum[mask] += sum[mask ^ bit];
            }
        }
    }

    for (uint32_t mask = 0; mask < total; ++mask) {
        if (mask != 0) cout << ' ';
        cout << sum[mask];
    }
    cout << '\n';
}
```

Với đầu vào:

```text
3
1 2 0 3 1 0 4 2
```

Đầu ra cần có:

```text
1 3 1 6 2 4 6 13
```

Khi n bằng 0, total bằng 1, không có lượt bit. Kết quả duy nhất là f[0], đúng vì tập rỗng chỉ có chính nó làm tập con.

### 7.3. Thời gian và bộ nhớ

Phần biến đổi tốn `O(n * 2^n)`, đọc và in tốn `O(2^n)`. Có thể viết cận chung `O((n + 1) * 2^n)` để bao gồm n bằng 0.

Chương trình dùng một bảng `2^n` số 64 bit, bộ nhớ `O(2^n)`. Với n bằng 20, riêng dữ liệu bảng chiếm 8 MiB nếu `long long` rộng 64 bit như môi trường đang xét.

Bảng ban đầu bị ghi đè thành bảng tổng. Nếu còn cần f để trả lời loại truy vấn khác hoặc tự đối chiếu, phải giữ một bản sao và cộng thêm bộ nhớ tương ứng. Bản sao không cần cho chính phép biến đổi tại chỗ.

## 8. Ứng dụng: đếm các đối tượng có tập thuộc tính nằm trong truy vấn

### 8.1. Mô hình

Có m đối tượng, mỗi đối tượng có một tập thuộc tính trong n thuộc tính khả dĩ. Đối tượng thứ i được cho bởi mặt nạ `a[i]`. Một truy vấn q hỏi:

> Có bao nhiêu đối tượng mà mọi thuộc tính của nó đều nằm trong q?

Điều kiện là:

```text
a[i] là tập con của q
```

Tạo bảng tần suất:

```cpp
freq[a[i]]++;
```

Sau SOS DP:

```text
inside[q] = tổng freq[sub] với sub là tập con của q
```

Mỗi đối tượng được đếm đúng một lần thông qua mặt nạ chính xác của nó. Các bản sao cùng mask vẫn là các đối tượng riêng nếu đề đếm theo lần xuất hiện, nên tần suất có thể lớn hơn 1.

### 8.2. Từ truy vấn tập con sang truy vấn rời nhau

Nếu muốn đếm đối tượng không có thuộc tính chung với q, điều kiện là:

```text
(a[i] & q) == 0
```

Gọi `full = 2^n - 1`. Trong vũ trụ n thuộc tính, phần bù của q là:

```text
complement = full ^ q
```

với q được bảo đảm không chứa bit ngoài full. Khi đó:

```text
a[i] rời q <=> a[i] là tập con của complement.
```

Vì vậy số đối tượng rời q bằng `inside[full ^ q]`. Một bảng tổng tập con trả lời được cả hai loại truy vấn.

Không dùng `inside[~q]` trực tiếp làm chỉ số. NOT của kiểu lưu còn bật các bit ngoài miền n thuộc tính, có thể dẫn đến truy cập ngoài bảng. Có thể dùng `(~q) & full` nếu muốn thể hiện phần bù tường minh.

### 8.3. Ví dụ có mặt nạ lặp và tập rỗng

Với n bằng 3, các mặt nạ đối tượng là:

```text
0, 1, 1, 2, 5
```

Có hai đối tượng khác nhau cùng mang mask 1. Với q bằng 1:

- Nằm trong q: mask 0 và hai bản sao mask 1, tổng 3 đối tượng.
- Rời q: mask 0 và mask 2, tổng 2 đối tượng.

Mặt nạ 0 biểu diễn một đối tượng không có thuộc tính. Nó nằm trong mọi q và rời mọi q. Nếu dữ liệu không cho phép đối tượng rỗng thì tần suất 0 phải bằng 0 theo đầu vào, không tự thêm một đối tượng rỗng khi khởi tạo.

Đây là một điểm khác với DP đếm cách chọn: f[0] trong bài tần suất không mặc định bằng 1. Nó bằng số đối tượng thực sự có mặt nạ 0.
## 9. C++17: tiền xử lý một lần, trả lời nhiều truy vấn

### 9.1. Quy định đầu vào

Đầu vào:

```text
n m q
a[0] a[1] ... a[m - 1]
x[0] x[1] ... x[q - 1]
```

Mỗi truy vấn x in hai số: số đối tượng có mask là tập con của x, rồi số đối tượng có mask rời x.

Giới hạn:

```text
0 <= n <= 20
0 <= m, q <= 200000
0 <= a[i], x[j] < 2^n
```

Không có cập nhật đối tượng giữa các truy vấn. Với n bằng 0, mask duy nhất hợp lệ là 0.

### 9.2. Chương trình

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, queries;
    cin >> n >> m >> queries;
    uint32_t total = uint32_t{1} << n;
    uint32_t full = total - 1;

    vector<long long> inside(total, 0);
    for (int i = 0; i < m; ++i) {
        uint32_t mask;
        cin >> mask;
        ++inside[mask];
    }

    for (int b = 0; b < n; ++b) {
        uint32_t bit = uint32_t{1} << b;
        for (uint32_t mask = 0; mask < total; ++mask) {
            if ((mask & bit) != 0) {
                inside[mask] += inside[mask ^ bit];
            }
        }
    }

    for (int i = 0; i < queries; ++i) {
        uint32_t x;
        cin >> x;
        cout << inside[x] << ' ' << inside[full ^ x] << '\n';
    }
}
```

Với đầu vào:

```text
3 5 4
0 1 1 2 5
0 1 3 7
```

Đầu ra cần có:

```text
1 5
3 2
4 1
5 1
```

Truy vấn x bằng 0 nhận mọi đối tượng ở phần rời nhau, vì giao với tập rỗng luôn rỗng. Truy vấn x bằng full nhận mọi đối tượng ở phần tập con, còn phần rời nhau chỉ nhận đối tượng mask 0.

### 9.3. Chứng minh và độ phức tạp

Trước biến đổi, mỗi đối tượng đóng góp 1 vào đúng ô mang mặt nạ của nó. Sau biến đổi, bất biến SOS cho thấy `inside[x]` là tổng tần suất trên mọi tập con của x, đúng bằng số đối tượng thỏa điều kiện thứ nhất.

Với điều kiện thứ hai, một mặt nạ không có bit chung với x khi và chỉ khi mọi bit 1 của nó nằm trong phần bù của x trong vũ trụ. Vì vậy chỉ số `full ^ x` cho đúng số đối tượng rời nhau.

Thời gian tổng cộng là `O(m + n * 2^n + q + 2^n)`, tính cả khởi tạo bảng. Bộ nhớ `O(2^n)`; chương trình không lưu danh sách toàn bộ đối tượng hoặc truy vấn.

Các số đếm không vượt m. Trong từng lượt SOS, mỗi ô chỉ chứa tổng tần suất của một nhóm mặt nạ phân biệt, nên giá trị trung gian cũng không vượt m. Kiểu 64 bit được dùng để dễ mở rộng giới hạn số lượng; nó không làm thay đổi ý nghĩa đếm.

## 10. Tổng trên các tập cha

Một bài đối xứng là:

```text
G[mask] = tổng f[sup] trên mọi sup chứa mask.
```

Lúc này các bit 1 của mask bắt buộc được giữ, còn các bit 0 được phép bật để tạo tập cha.

Khởi tạo `dp = f`, rồi với mỗi bit b, cập nhật những mask **không có** bit b:

```cpp
for (int b = 0; b < n; ++b) {
    uint32_t bit = uint32_t{1} << b;
    for (uint32_t mask = 0; mask < total; ++mask) {
        if ((mask & bit) == 0) {
            dp[mask] += dp[mask | bit];
        }
    }
}
```

Bất biến tương tự: các bit đã xử lý được phép bật ở những vị trí mask đang bằng 0; các bit chưa xử lý phải giống mask.

Trong một lượt, nguồn có bit b bằng 1 và không bị sửa, đích có bit b bằng 0. Vì vậy cập nhật tại chỗ an toàn.

### 10.1. Ví dụ hai bit

Với bảng f theo thứ tự mask 0 đến 3:

```text
f = [1, 2, 3, 4]
```

Tổng tập con là:

```text
F = [1, 3, 4, 10]
```

Tổng tập cha là:

```text
G = [10, 6, 7, 4]
```

Ở G[1], các tập cha của `01₂` là `01₂` và `11₂`, nên bằng `2 + 4 = 6`. G[full] chỉ bằng f[full], còn G[0] bằng tổng toàn bảng.

### 10.2. Chọn hướng theo câu hỏi

- “Đối tượng chỉ sử dụng những thuộc tính trong q”: mask đối tượng là tập con của q, dùng F[q].
- “Đối tượng có đủ mọi thuộc tính trong q, có thể có thêm”: mask đối tượng là tập cha của q, dùng G[q].
- “Đối tượng không chứa thuộc tính nào trong q”: mask đối tượng là tập con của phần bù q, dùng F[full ^ q].

Không chọn chiều biến đổi chỉ vì thấy toán tử AND trong điều kiện. Hãy viết quan hệ tập con hoặc tập cha trước, rồi mới chọn nguồn và đích.

Nếu cần cả F và G, giữ hai bảng được khởi tạo từ cùng bảng f gốc. Chạy biến đổi tập cha lên bảng F đã tổng hợp không cho G của f; khi đó đầu vào của phép biến đổi thứ hai đã là một bảng khác.

## 11. Bỏ tập rỗng hoặc bỏ chính mặt nạ

Nếu đã có tổng tập con F và còn bảng f gốc:

```text
Tổng trên các tập con không rỗng của mask:
    F[mask] - f[0]

Tổng trên các tập con thực sự nhỏ hơn mask:
    F[mask] - f[mask]
```

“Thực sự nhỏ hơn” ở đây nghĩa là tập con nhưng không bằng mask, không phải chỉ so sánh giá trị số.

Nếu muốn bỏ cả tập rỗng và chính mask:

- Với mask khác 0, trừ `f[0]` và `f[mask]` vì chúng là hai chỉ số khác nhau.
- Với mask bằng 0, không còn tập nào; kết quả bằng 0. Không trừ hai lần cùng f[0].

Các phép trừ đúng vì đây là tổng và ta biết chính xác đóng góp cần loại. Nếu tổng hợp bằng max hoặc OR, không thể dùng phép trừ tương tự để xóa một ứng viên.

Trong bài tần suất, `F[mask] - f[mask]` đếm đối tượng có tập thuộc tính là tập con thực sự của mask, không chỉ bỏ một đối tượng. Có thể có nhiều đối tượng nằm ở ô f[mask].

## 12. Phép biến đổi ngược cho tổng tập con

Phép cộng SOS là khả nghịch khi hệ số cho phép thực hiện phép trừ đúng nghĩa. Biến đổi này thường được gọi là phép biến đổi zeta trên tập con; phép ngược là một dạng đảo Möbius trên các tập con.

Ở một lượt bit, nguồn không bị thay đổi và phép thuận là:

```text
destination_new = destination_old + source
```

Ta khôi phục bằng:

```text
destination_old = destination_new - source
```

Để đảo cả quá trình một cách trực tiếp, hoàn tác các lượt theo thứ tự ngược lại.

### 12.1. Mã khôi phục bảng gốc

Đoạn này giả định dp đang là F của một bảng f, total và n như ở chương trình đầu:

```cpp
for (int b = n - 1; b >= 0; --b) {
    uint32_t bit = uint32_t{1} << b;
    for (uint32_t mask = 0; mask < total; ++mask) {
        if ((mask & bit) != 0) {
            dp[mask] -= dp[mask ^ bit];
        }
    }
}
```

Biến b có dấu để n bằng 0 làm vòng lặp không chạy. Trong từng lượt ngược, nguồn có bit b bằng 0 không bị thay đổi, nên phép trừ khôi phục đúng giá trị trước lượt thuận tương ứng.

Với ví dụ hai bit:

```text
F = [1, 3, 4, 10]
Hoàn tác bit 1: [1, 3, 3, 7]
Hoàn tác bit 0: [1, 2, 3, 4] = f
```

Độ phức tạp ngược cũng là `O(n * 2^n)`. Phải bảo đảm kiểu số chứa được các giá trị trung gian, không chỉ đáp án cuối.

### 12.2. Làm việc theo mô-đun

Phép cộng và phép trừ có thể thực hiện theo mô-đun M. Nếu các ô được giữ trong `0..M - 1`, cập nhật ngược có thể dùng:

```cpp
dp[mask] = (dp[mask] - dp[mask ^ bit] + MOD) % MOD;
```

Dùng kiểu trung gian đủ rộng cho phép cộng MOD. Phép biến đổi ngược này không chia và không cần nghịch đảo mô-đun, nên không yêu cầu MOD là số nguyên tố.

Bảng khôi phục khi ấy là f theo mô-đun, không phải các số nguyên thật nếu trước đó đã mất thông tin do lấy phần dư.

### 12.3. Không có phép ngược tương tự cho max

Nếu F[mask] là giá trị lớn nhất của các f[sub], ta không thể biết đầy đủ những giá trị nhỏ hơn đã bị che khuất. Đổi `+=` thành `max` giữ được một phép tổng hợp hữu ích, nhưng không giữ khả năng khôi phục toàn bộ bảng đầu vào.

Không viết một phép “trừ max” để đảo; tính khả nghịch phải được chứng minh cho đúng phép kết hợp đang dùng.
## 13. SOS DP với các phép tổng hợp khác

Bất biến theo bit không chỉ dùng được cho phép cộng. Nó chia các chỉ số ứng viên thành hai nhóm rời nhau rồi kết hợp kết quả của hai nhóm.

Với một phép kết hợp có tính kết hợp và giao hoán phù hợp, có thể thay phép cộng bằng phép ấy để tổng hợp mọi f[sub]. Các phép quen thuộc gồm min, max, OR theo bit, XOR theo bit và gcd.

| Mục tiêu | Cập nhật tại mask có bit b | Giá trị trung hòa khi không có ứng viên |
|---|---|---|
| Tổng | Cộng hai nguồn | 0 |
| Lớn nhất | Max hai nguồn | Âm vô cùng theo miền giá trị |
| Nhỏ nhất | Min hai nguồn | Dương vô cùng theo miền giá trị |
| Có tồn tại? | OR logic | false |
| OR các mẫu bit | OR theo bit | 0 |
| XOR các mẫu bit | XOR theo bit | 0 |
| Gcd các số không âm | Gcd hai nguồn | 0 |

Giá trị trung hòa ở đây dùng khi ô ban đầu không có ứng viên. Nếu mọi mask đều có một giá trị f thật, khởi tạo trực tiếp từ f, không thay các giá trị âm hoặc 0 hợp lệ bằng một dấu “không có”.

### 13.1. Tìm điểm cao nhất trong các tập con

Giả sử có một số đối tượng mang mask và một điểm số, có thể âm. Muốn tìm điểm lớn nhất của một đối tượng có mask là tập con của truy vấn.

Khởi tạo mỗi ô không có đối tượng bằng NEG, rồi với mỗi đối tượng:

```cpp
best[mask] = max(best[mask], score);
```

Chạy SOS với:

```cpp
best[mask] = max(best[mask], best[mask ^ bit]);
```

Chỉ số nguồn và điều kiện bit vẫn như phép tổng. Sau biến đổi, NEG nghĩa là không có đối tượng phù hợp, nếu NEG được chọn ngoài miền điểm thật.

Không khởi tạo mọi ô bằng 0 khi điểm có thể âm. Làm vậy tạo một ứng viên giả có điểm 0 ở các mặt nạ vốn không có đối tượng, khiến đáp án có thể quá lớn.

Nếu cần trả về cả danh tính đối tượng đạt điểm, có thể lưu một cặp điểm và chỉ số, với quy tắc so sánh và phá hòa nhất quán. Chỉ lưu điểm rồi mong dựng lại danh tính từ một bảng tần suất đã mất thông tin sẽ không đủ.

### 13.2. Đếm khác với kiểm tra tồn tại

Nếu chỉ hỏi có ít nhất một đối tượng phù hợp, có thể đặt `exists[mask]` theo việc xuất hiện và dùng OR logic. Các đối tượng trùng mask không cần giữ số lượng.

Nếu hỏi số đối tượng, phải dùng tần suất và tổng. Một bảng cờ chỉ trả lời 0 hoặc 1 cho mỗi mask trước biến đổi sẽ đếm số **mặt nạ phân biệt** phù hợp, không đếm đủ các đối tượng lặp.

Dù max hoặc OR không đổi khi gặp một ứng viên lặp, vẫn nên giữ đúng cấu trúc lượt bit. Một cách cài đặt tình cờ đúng cho max nhờ tính lũy đẳng không chứng minh nó đúng khi thay lại bằng tổng hoặc XOR.

## 14. Từ truy vấn rời nhau đến đếm cặp đối tượng

Vẫn có m đối tượng a[i], đếm theo vị trí. Muốn đếm các cặp chỉ số khác nhau `i < j` sao cho:

```text
(a[i] & a[j]) == 0
```

Sau khi có bảng tần suất và tổng tập con F, xét:

```text
ordered = tổng F[full ^ a[i]] với i từ 0 đến m - 1.
```

Mỗi số hạng đếm mọi j có mask rời a[i]. ordered vì thế đếm các cặp có thứ tự `(i, j)`, bao gồm cả trường hợp i bằng j nếu điều kiện cho phép.

Một mask rời chính nó khi và chỉ khi mask bằng 0. Do đó số cặp tự ghép trong ordered là số đối tượng mask 0, gọi là zeroCount.

Sau khi bỏ các cặp tự ghép, mỗi cặp hai chỉ số khác nhau xuất hiện hai lần, theo hai thứ tự. Kết quả:

```text
Số cặp i < j = (ordered - zeroCount) / 2.
```

Ở đây phép chia 2 có chứng minh rõ: sau khi bỏ tự ghép, phép đổi chỗ i và j ghép các phần tử thành từng cặp hai phần tử khác nhau. Không chia 2 trước khi xử lý tự ghép.

### 14.1. Ví dụ và kiểu số

Với các mặt nạ:

```text
0, 1, 1, 2, 5
```

Tổng các số đối tượng rời từng mask là:

```text
5 + 2 + 2 + 4 + 2 = 15.
```

Có một đối tượng mask 0, nên số cặp chỉ số khác nhau không xét thứ tự là `(15 - 1) / 2 = 7`.

Với m bằng 200000, ordered có thể tới `m^2 = 40000000000`, vượt kiểu int 32 bit có dấu. Từng truy vấn không vượt m nhưng tổng qua mọi đối tượng cần kiểu rộng hơn. Phải phân tích lại miền số khi chuyển từ đếm đối tượng sang đếm cặp.

Nếu đầu vào chỉ đếm mặt nạ phân biệt hoặc cho phép cặp có i bằng j, công thức kết quả cần thay đổi theo định nghĩa. Bảng SOS giải phần truy vấn tập con, còn quy tắc đếm cặp vẫn là một bước chứng minh riêng.

## 15. Những bài không được giải chỉ bằng thay một phép cộng

### 15.1. Tổng có phụ thuộc vào phần bù bên trong mask

SOS chuẩn tính:

```text
F[mask] = tổng f[sub] với sub là tập con của mask.
```

Một bài khác có thể yêu cầu:

```text
H[mask] = tổng f[sub] * g[mask bỏ sub]
          trên mọi sub là tập con của mask.
```

Ở H, trọng số của một lựa chọn sub phụ thuộc thêm vào phần còn lại trong mask. Không thể thay f[sub] bằng một bảng đơn cố định mà bỏ qua sự phụ thuộc ấy.

Đặc biệt, nhân hai bảng đã SOS theo từng ô không tự cho H. Tích hai tổng gồm các cặp tập con có thể giao nhau, trong khi hai phần sub và phần còn lại của mask phải rời nhau.

Ví dụ vũ trụ một phần tử, f[0], f[1], g[0], g[1] đều bằng 1. H[1] bằng 2, ứng với hai cách chia thành hai phần có nhãn: `(0, 1)` và `(1, 0)`.

Tổng tập con của f và g đều là `[1, 2]`, nhân từng ô cho `[1, 4]`, không phải H. Ngay cả nếu biến đổi ngược bảng tích, ô 1 cho 3 vì còn tính cặp `(1, 1)` có hai tập chồng lên nhau. Muốn xử lý các phép chập hoặc phân hoạch cần kỹ thuật và chứng minh riêng, không chỉ ghép các dòng SOS tùy ý.

### 15.2. Cập nhật động

Bảng F chuẩn được tiền xử lý cho một bảng f cố định. Nếu thay một f[t] thêm delta, mọi F[mask] với t là tập con của mask đều phải tăng delta.

Có `2^(n - popcount(t))` tập cha như vậy. Một thay đổi ở t bằng 0 có thể ảnh hưởng toàn bộ bảng. Vì thế cập nhật một ô của F sau khi đối tượng thay đổi không duy trì đúng mọi truy vấn.

Tùy số cập nhật và truy vấn, có thể xây lại theo đợt, xử lý trực tiếp một phần dữ liệu hoặc chọn cấu trúc khác. Chương trình truy vấn trong bài không có cập nhật giữa các câu hỏi.

### 15.3. Vũ trụ quá lớn hoặc quá thưa

Nếu n bằng 60 nhưng chỉ có một ít mask xuất hiện, bảng đầy đủ `2^60` ô không khả thi. Việc mask vừa trong uint64_t không giúp cấp phát bảng.

Nếu một số thuộc tính không bao giờ xuất hiện trong dữ liệu đối tượng, có thể xét bỏ các thuộc tính ấy khỏi mô hình khi chứng minh được chúng không làm đổi điều kiện truy vấn. Nhưng phải áp dụng cùng một ánh xạ cho mọi đối tượng và truy vấn, giữ rõ cách xử lý các bit ngoài dữ liệu.

Không phải cứ dữ liệu thưa là có thể đổi n thành số mask khác nhau: bit biểu diễn phần tử của vũ trụ, còn số mask là số tập. Gộp hai khái niệm này có thể làm sai quan hệ tập con.

## 16. Chọn lời giải theo thời gian và bộ nhớ

### 16.1. Một hoặc ít truy vấn

Duyệt tập con trực tiếp có thể tốt hơn. Với một truy vấn có k bit 1, chỉ cần `2^k` lượt thay vì tiền xử lý toàn bộ `n * 2^n`.

Nếu không có bảng f đầy đủ mà chỉ có m đối tượng, kiểm tra từng đối tượng với `(a[i] & q) == a[i]` tốn `O(m)` cho mỗi truy vấn. Khi cả m và số truy vấn đều nhỏ, đây có thể là lời giải đơn giản, không cần bảng hàm mũ.

### 16.2. Nhiều truy vấn, vũ trụ nhỏ

Tiền xử lý tần suất `O(m)`, SOS `O(n * 2^n)`, rồi trả lời mỗi truy vấn `O(1)` là một cách phù hợp nếu bảng nằm trong giới hạn bộ nhớ.

Không có một giá trị n tối đa đúng cho mọi đề. Phải tính số ô, số byte mỗi ô và số bảng cùng tồn tại.

| n | Số ô `2^n` | Dữ liệu một bảng số 64 bit |
|---:|---:|---:|
| 20 | 1048576 | 8 MiB |
| 22 | 4194304 | 32 MiB |
| 24 | 16777216 | 128 MiB |
| 25 | 33554432 | 256 MiB |

Bảng chỉ tính dữ liệu các ô, chưa cộng cấu trúc quản lý, đầu vào hoặc các bảng phụ. Nếu giữ f, F, G cùng lúc, lượng dữ liệu có thể gấp ba.

### 16.3. Cải thiện vòng lặp sau khi có công thức đúng

Mẫu kiểm tra bit đơn giản dễ đọc và có đúng độ phức tạp cần thiết. Cũng có thể chia các mask thành khối để duyệt trực tiếp các cặp có bit b bằng 0 và 1, bỏ nhánh kiểm tra.

Đó là một cách tổ chức truy cập bộ nhớ, không thay đổi phép biến đổi. Chỉ nên thực hiện khi có lý do về giới hạn hoặc đo đạc trong môi trường của bài; trước hết giữ một bản rõ nghĩa để đối chiếu.

Khi xử lý nhiều bộ dữ liệu, khởi tạo bảng theo đúng n và dữ liệu hiện tại. Các tần suất hoặc giá trị tổng còn sót từ bộ trước có thể khiến đáp án tăng giả, đặc biệt khi n của các bộ thay đổi.
## 17. Bộ kiểm thử nhỏ để tự đối chiếu

### 17.1. Những bảng có đáp án biết ngay

| Dữ liệu f | Tổng tập con F cần có | Lỗi có thể phát hiện |
|---|---|---|
| n bằng 0, chỉ có f[0] bằng 7 | F[0] bằng 7 | Không xử lý vũ trụ rỗng |
| Mọi f bằng 0 | Mọi F bằng 0 | Dữ liệu cũ hoặc cơ sở được thêm giả |
| f[0] bằng 1, các ô khác 0 | Mọi F bằng 1 | Cùng tập rỗng bị cộng nhiều lần |
| Chỉ f[full] bằng 1 | Chỉ F[full] bằng 1 | Sai hướng truyền từ tập nhỏ lên tập lớn |
| Mọi f bằng 1 | F[mask] bằng `2^popcount(mask)` | Số lượng tập con không đúng |
| n bằng 2, f là `[1, 2, 3, 4]` | `[1, 3, 4, 10]` | Sai cơ bản ở nguồn hoặc điều kiện bit |
| n bằng 2, f là `[1, -2, 3, -4]` | `[1, -1, 4, -2]` | Dùng sai kiểu hoặc giả định giá trị phải không âm |

Một kiểm tra tổng quát hơn là đặt duy nhất f[t] bằng c, các ô khác bằng 0. Khi đó:

```text
F[mask] = c nếu t là tập con của mask,
          0 nếu không.
```

Mỗi đóng góp phải xuất hiện đúng ở các tập cha của t. Lấy t có những bit không liên tiếp giúp phát hiện nhầm chỉ số bit hoặc ghép sai mặt nạ.

Với tổng tập cha G, các tính chất đảo hướng:

```text
G[full] = f[full]
G[0] = tổng mọi f
Nếu mọi f bằng 1: G[mask] = 2^(n - popcount(mask))
```

### 17.2. Bộ đối chiếu trực tiếp

Khi n rất nhỏ, chẳng hạn n không quá 8, có thể tính F bằng hai vòng thử mọi mask, sub và kiểm tra `(sub & mask) == sub`. Cách này chậm hơn nhưng bám sát định nghĩa, không dùng cùng công thức lượt bit.

Mã khung đối chiếu:

```cpp
vector<long long> slow(total, 0);
for (uint32_t mask = 0; mask < total; ++mask) {
    for (uint32_t sub = 0; sub < total; ++sub) {
        if ((sub & mask) == sub) {
            slow[mask] += f[sub];
        }
    }
}
```

Chỉ dùng kích thước nhỏ cho phép thử này. So sánh **mọi ô** của bảng, không chỉ ô full. Một số lỗi chỉ ảnh hưởng mặt nạ trung gian, trong khi tổng cuối có thể tình cờ khớp ở một đầu vào.

Nếu hai bảng khác nhau, chọn một mask sai rồi liệt kê trực tiếp các sub hợp lệ. Theo dõi giá trị của mask ấy sau từng bit để tìm giai đoạn đầu tiên bất biến bị vi phạm.

### 17.3. Kiểm tra phép ngược

Với một bảng f nhỏ và các giá trị nằm trong kiểu, thực hiện:

```text
f -> tổng tập con F -> biến đổi ngược -> bảng khôi phục
```

Bảng khôi phục phải bằng f ở từng ô. Đây là một kiểm tra hữu ích cho hai chiều biến đổi, nhưng không thay cho đối chiếu định nghĩa: hai chương trình có lỗi tương ứng với nhau vẫn có thể hoàn tác được mà không thực hiện phép tổng tập con mong muốn.

Nếu làm theo mô-đun, so phần dư chuẩn hóa của các ô. Nếu dùng số nguyên chính xác, chọn giá trị nhỏ để không có tràn trong lúc tự đối chiếu.

### 17.4. Kiểm tra ứng dụng truy vấn

Với mỗi truy vấn x trên dữ liệu nhỏ, quét trực tiếp từng đối tượng:

```text
Nằm trong x nếu (a[i] & x) == a[i]
Rời x nếu (a[i] & x) == 0
```

So số đếm với hai ô tra bảng tương ứng. Phương pháp này xác nhận không chỉ phép SOS mà còn cả cách tạo tần suất và chuyển điều kiện truy vấn.

Nên có những trường hợp:

- Không có đối tượng nào: mọi truy vấn trả 0.
- Mọi đối tượng có mask 0: mọi truy vấn đều nhận m ở cả hai cột.
- Có nhiều đối tượng trùng mask: số lượng phải giữ đủ lần xuất hiện.
- Truy vấn 0 và full: hai trường hợp cực trị có ý nghĩa dễ giải tay.
- Một mask chỉ có bit cao nhất của vũ trụ: kiểm tra việc đánh chỉ số và tạo mặt nạ.

## 18. Những tính chất giúp kiểm tra thêm

### 18.1. Tính tuyến tính của phép tổng

Nếu hai bảng f và g có tổng tập con lần lượt là F và G, bảng `f + g` có tổng tập con `F + G`, tính từng ô.

Lý do là phép cộng có thể phân phối qua từng số hạng của cùng một tập chỉ số. Có thể dùng quan hệ này để tự tạo dữ liệu kiểm tra, miễn các phép cộng không vượt miền kiểu.

Nếu nhân mọi f với một hằng số c, mọi F cũng được nhân với c. Tính chất này vẫn có nghĩa với giá trị âm hoặc theo mô-đun khi phép toán được thực hiện nhất quán.

### 18.2. Đơn điệu cần điều kiện không âm

Nếu f[sub] đều không âm và A là tập con của B:

```text
F[A] <= F[B]
```

Vì mọi tập con của A cũng là tập con của B, còn các số hạng thêm vào không âm.

Nếu f có thể âm, tính chất này không còn bắt buộc. Ví dụ một tập lớn nhận thêm một trọng số âm có thể có tổng nhỏ hơn. Không dùng kiểm tra đơn điệu để kết luận SOS sai trên dữ liệu có dấu.

Với bảng tần suất, f luôn không âm nên quan hệ này áp dụng được. Đồng thời F[full] phải bằng m và F[0] bằng số đối tượng mask 0.

### 18.3. Hoán vị các vị trí bit

Nếu đổi tên các phần tử của vũ trụ theo một hoán vị, quan hệ tập con không đổi về bản chất. Áp dụng cùng hoán vị bit cho dữ liệu và truy vấn phải giữ giá trị trả lời tương ứng.

Điều này khác với hoán vị tùy ý các ô f: một hoán vị vị trí ô không gắn với đổi tên bit có thể làm thay đổi quan hệ tập con, nên không giữ bảng kết quả theo một quy luật đơn giản.

## 19. Các lỗi thường gặp và hướng khoanh vùng

| Hiện tượng | Nguyên nhân nên kiểm tra | Cách sửa theo ý nghĩa |
|---|---|---|
| f[0] bị cộng nhiều lần vào một ô | Đặt vòng mask ngoài vòng bit hoặc xử lý lặp một bit | Giữ từng lớp theo bit và bất biến nhóm rời nhau |
| Nguồn chứa bit ngoài đích | Nhầm tập con với tập cha | Viết lại quan hệ cần tổng hợp trước khi chọn nguồn |
| Đáp án chỉ đếm số mask khác nhau | Khởi tạo cờ 1 thay vì tần suất | Tăng ô theo mỗi đối tượng nếu đếm lần xuất hiện |
| Mọi truy vấn thừa một đối tượng rỗng | Tự đặt f[0] bằng 1 không theo dữ liệu | Dùng đúng giá trị của tập rỗng trong bài đang giải |
| Truy vấn rời nhau truy cập ngoài mảng | Dùng ~x trực tiếp làm chỉ số | Lấy phần bù trong full của đúng n bit |
| Tổng sai ở dữ liệu lớn | Kiểu tổng không đủ rộng | Tính cận số hạng và độ lớn mỗi số hạng |
| Đếm cặp ra gấp đôi hoặc sai khi có mask 0 | Chưa bỏ tự ghép và phân biệt cặp có thứ tự | Phân tích số lần mỗi cặp được đếm trước khi chia |
| Max trả 0 dù mọi điểm đều âm | Ô không có đối tượng được khởi tạo bằng 0 | Dùng trạng thái không có ứng viên đúng miền |
| Sau cập nhật một đối tượng, truy vấn khác sai | Bảng đã tổng hợp không được duy trì cho mọi tập cha | Giữ đầu vào cố định hoặc thiết kế cách cập nhật riêng |
| Biến đổi tập cha cho kết quả lạ | Khởi tạo từ bảng đã SOS tập con | Khởi tạo từ f gốc cho từng phép tổng hợp độc lập |
| Bỏ rỗng và full khiến ô 0 bị trừ hai lần | Hai trường hợp bị loại là cùng một chỉ số khi mask 0 | Xử lý riêng mặt nạ rỗng |
| Khôi phục từ max không được | Phép tổng hợp đã làm mất các giá trị không tối ưu | Không áp dụng phép trừ của biến đổi tổng cho max |

### 19.1. Khi hệ thống chấm báo Wrong Answer

Bắt đầu bằng bảng chỉ có f[0] bằng 1. Nếu kết quả không phải toàn 1, ưu tiên kiểm tra cách chia lượt bit và số lần nhận cùng đóng góp.

Nếu phép biến đổi nhỏ đúng nhưng truy vấn sai, quét trực tiếp đối tượng để xác nhận điều kiện là tập con, tập cha hay rời nhau. Kiểm tra cả việc có nhiều đối tượng cùng mask và f[0] có bị thêm giả không.

Với bài có số âm, kiểm tra kiểu tổng và tránh dùng tính đơn điệu chỉ đúng khi không âm. Với bài tối đa, kiểm tra các ô không có ứng viên thay vì chỉ kiểm tra phép max.

### 19.2. Khi hệ thống chấm báo Time Limit Exceeded

Tính lại số lượt. Có đang duyệt sub bên trong mọi mask thay vì dùng SOS không? Có lặp toàn bộ phép biến đổi cho mỗi truy vấn không? Có quét tất cả đối tượng sau khi đã có bảng tra cứu không?

SOS cần tiền xử lý một lần cho một bảng f cố định, không phải một lần cho mỗi câu hỏi. Nếu n quá lớn, ngay `n * 2^n` vẫn không khả thi; cần thay đổi chiến lược theo ràng buộc.

### 19.3. Khi hệ thống chấm báo Memory Limit Exceeded hoặc Runtime Error

Tính số bảng cùng tồn tại và độ rộng mỗi ô. Tránh giữ cả nhiều bản f, F, G nếu bài chỉ cần một hướng truy vấn và không cần bảng gốc.

Với lỗi truy cập, kiểm tra mặt nạ đầu vào có nằm trong `0..2^n - 1` không, phần bù có bị bật bit ngoài miền không, và cận được tạo bằng phép dịch có đúng kiểu, đúng lượng dịch không.

Không giảm kiểu tổng từ 64 xuống 32 bit chỉ để vừa bộ nhớ khi cận đáp án không cho phép. Muốn đổi kiểu phải chứng minh lại miền giá trị, hoặc thay đổi cách tổ chức dữ liệu và thuật toán.

## 20. Bài tập tự kiểm tra

### Câu 1

Cho n bằng 2, f theo thứ tự mặt nạ 0 đến 3 là `[2, 1, 4, 3]`. Tính bảng tổng tập con F và bảng tổng tập cha G.

### Câu 2

Với n bằng 3, chỉ f[`010₂`] bằng 5, các ô khác 0. Những mask nào có F[mask] bằng 5? Vì sao những mask còn lại có kết quả 0?

### Câu 3

Một chương trình đặt vòng mask ở ngoài, vòng bit bên trong, rồi cộng `dp[mask ^ bit]` với mỗi bit bật. Dùng n bằng 2 và f chỉ có f[0] bằng 1 để chỉ ra giá trị sai.

### Câu 4

Có các đối tượng mang mặt nạ `0, 1, 1, 2, 5` trong vũ trụ ba bit. Với truy vấn `x = 3`, có bao nhiêu đối tượng là tập con của x và bao nhiêu đối tượng rời x?

### Câu 5

Với cùng dữ liệu, số cặp chỉ số khác nhau `i < j` có hai mask rời nhau là bao nhiêu? Vì sao phải bỏ một cặp tự ghép trước khi chia đôi tổng có thứ tự?

### Câu 6

Nếu mỗi f[mask] bằng 1, F[mask] bằng bao nhiêu theo số bit 1 của mask? Nếu muốn bỏ cả tập rỗng lẫn chính mask, cần làm gì riêng ở mask bằng 0?

### Câu 7

Có thể thay `+=` bằng max để tìm điểm cao nhất trong các tập con không? Nếu điểm có thể âm và một số mask không có đối tượng, nên khởi tạo các ô ấy thế nào? Có thể khôi phục toàn bộ điểm gốc bằng phép trừ ngược không?

### Câu 8

Giả sử cần tổng theo mô-đun 1000 rồi khôi phục bảng f theo mô-đun. Vì 1000 không nguyên tố, phép biến đổi ngược bằng trừ có bị mất hiệu lực không?

### Câu 9

Nếu chỉ có một truy vấn với bốn bit 1 trong một vũ trụ 20 bit, hãy so số lượt duyệt mặt nạ con trực tiếp với việc tiền xử lý toàn bảng. Có bắt buộc dùng SOS DP không?

## 21. Đáp án tự đối chiếu

### Câu 1

```text
F[0] = 2
F[1] = 2 + 1 = 3
F[2] = 2 + 4 = 6
F[3] = 2 + 1 + 4 + 3 = 10
=> F = [2, 3, 6, 10]

G[0] = 10
G[1] = 1 + 3 = 4
G[2] = 4 + 3 = 7
G[3] = 3
=> G = [10, 4, 7, 3]
```

### Câu 2

Các mặt nạ chứa bit 1 là `010`, `011`, `110`, `111`, tương ứng 2, 3, 6, 7. Chúng có tập con `010` nên nhận đóng góp 5. Những mặt nạ còn lại không chứa tập ấy, và mọi số hạng khác đều 0.

### Câu 3

Sau khi xử lý mask 1 và 2, cả dp[1], dp[2] bằng 1. Khi đến mask 3, chương trình cộng cả hai nên được 2. Cả hai nguồn đã chứa f[0], trong khi tổng đúng ở mask 3 chỉ được nhận f[0] một lần, bằng 1.

### Câu 4

Các mask nằm trong `011₂` là 0, hai bản sao 1 và 2, tổng 4 đối tượng. Các mask rời `011₂` chỉ được dùng bit 2; trong dữ liệu chỉ mask 0 phù hợp, nên có 1 đối tượng.

### Câu 5

Tổng số cặp có thứ tự, có thể tự ghép, là `5 + 2 + 2 + 4 + 2 = 15`. Đối tượng mask 0 là đối tượng duy nhất rời chính nó, tạo một cặp i bằng j cần bỏ. Còn 14 cặp có thứ tự giữa các chỉ số khác nhau, nên có 7 cặp i nhỏ hơn j.

### Câu 6

Nếu mask có k bit 1 thì có `2^k` tập con, nên F[mask] bằng `2^k`. Với mask khác 0, bỏ f[0] và f[mask] tương ứng bỏ hai tập khác nhau. Với mask bằng 0, hai tên gọi cùng chỉ tập rỗng, nên kết quả sau khi bỏ là 0, không trừ hai lần.

### Câu 7

Có thể dùng max trên cùng cấu trúc lượt bit. Các ô không có đối tượng cần một dấu không có ứng viên, chẳng hạn NEG nhỏ hơn mọi điểm thật, để không tạo điểm 0 giả. Không thể nói chung khôi phục mọi điểm gốc bằng phép trừ vì max đã che mất các giá trị nhỏ hơn.

### Câu 8

Không. Mỗi bước chỉ hoàn tác phép cộng bằng phép trừ theo cùng mô-đun, không chia và không cần nghịch đảo. Có thể khôi phục f theo mô-đun 1000 nếu mọi bước được thực hiện đúng. Không khôi phục được giá trị nguyên thật đã bị rút gọn về phần dư.

### Câu 9

Một mặt nạ có bốn bit 1 chỉ có 16 tập con, nên có thể xử lý trực tiếp trong 16 lượt nếu f có thể được truy cập theo mask. Tiền xử lý SOS toàn bảng có bậc `20 * 2^20` lượt kiểm tra và cần bảng lớn. Không bắt buộc dùng SOS; số truy vấn và cách lưu dữ liệu quyết định lựa chọn phù hợp.