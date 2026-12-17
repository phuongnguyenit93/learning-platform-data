# Thực hành phỏng vấn với một đề truy vấn từ làm rõ giới hạn đến giải thích bất biến

Trong thi lập trình, một chương trình đúng phải chạy trong giới hạn thời gian và bộ nhớ. Trong phỏng vấn, người giải còn phải làm rõ đề, giải thích vì sao lựa chọn đó phù hợp, rồi điều chỉnh khi ràng buộc thay đổi. Nói tên một cấu trúc dữ liệu chưa đủ: cần nối được **giới hạn → phương án → bất biến → độ phức tạp → kiểm thử**.

Bài học này dùng một đề tổng đoạn để luyện đúng chuỗi lập luận ấy. Bối cảnh thực hành là phần phỏng vấn theo cặp của buổi `thi-thu-90-phut`: người phản biện lần lượt giảm ngân sách bộ nhớ một nửa, rồi yêu cầu cập nhật trực tuyến. Đây không phải lời giải ba bài thi thử và cũng không yêu cầu nộp lên hệ thống chấm.

## 1. Đề mô phỏng và các thông tin cần chốt

Bối cảnh buổi luyện chỉ nêu “bài tổng đoạn”, không ấn định dữ liệu cụ thể. Để buổi phỏng vấn tự chứa, bài này dùng **đề mô phỏng sau**, với các giới hạn được quy định riêng cho bài học, không coi chúng là giới hạn của một đề đã có trên hệ thống chấm.

### Vòng 1: chỉ truy vấn trên mảng không đổi

Cho mảng số nguyên `a[1..n]`. Mỗi truy vấn `SUM l r` yêu cầu in:

```text
a[l] + a[l+1] + ... + a[r]
```

Quy ước:

- `1 ≤ n ≤ 200000`, `1 ≤ q ≤ 20000`.
- `-10^9 ≤ a[i] ≤ 10^9`.
- Chỉ số bắt đầu từ 1; đoạn `[l, r]` gồm cả hai đầu.
- `1 ≤ l ≤ r ≤ n`; không có đoạn rỗng và không có chỉ số ngoài mảng.
- Các phần tử ban đầu được đọc trước các truy vấn.
- Mảng chưa có cập nhật. Các truy vấn được đọc, xử lý và xuất kết quả theo thứ tự, không cần lưu cả danh sách.
- Ngân sách mô phỏng ban đầu cho phần dữ liệu lưu trữ là **2 MiB**.

Trong bài này, `1 MiB = 1048576 byte`. Ngân sách mô phỏng tính phần tải dữ liệu số của mảng và cấu trúc phụ thuộc `n`, không tính mã chương trình, thư viện, bộ đệm I/O hay chi phí bộ cấp phát. Đây là cách so sánh phương án trong buổi học, **không phải cam kết mức bộ nhớ đỉnh của chương trình trên máy chấm**. Với giới hạn bộ nhớ thật, phải kiểm tra thêm toàn bộ chi phí đó.

### Vòng 2: giảm bộ nhớ

Người phản biện giảm ngân sách trên từ **2 MiB xuống 1 MiB**. Các yêu cầu còn lại của vòng 1 giữ nguyên.

Cần chọn lại cách lưu dữ liệu và nêu rõ đánh đổi thời gian. Không được mặc nhiên giữ một bản mảng mà quên tính bộ nhớ của nó.

### Vòng 3: cập nhật trực tuyến

Giữ ngân sách **1 MiB**, nhưng mỗi thao tác giờ thuộc một trong hai loại:

- `SUM l r`: in tổng đoạn hiện tại.
- `SET p x`: gán `a[p] = x`, với `1 ≤ p ≤ n` và `-10^9 ≤ x ≤ 10^9`.

`q` là tổng số thao tác của cả hai loại. **Trực tuyến** nghĩa là phải trả lời dựa trên các thao tác đã đọc; không được biết trước hay sắp xếp lại các thao tác tương lai. `SET` là phép gán, không phải cộng thêm `x`.

Không có một mốc số giây chung cho mọi máy trong đề mô phỏng. Người giải phải đưa ra số phép xử lý ước lượng, rồi đo trên môi trường cụ thể nếu cần kết luận có đáp ứng giới hạn thời gian hay không.

### Ca dùng chung để trao đổi

Mảng ban đầu:

```text
4 -2 7 1 0 5 -3 6
```

Ở hai vòng đầu chỉ dùng các thao tác `SUM`. Ở vòng 3 có thể dùng cả `SET`. Không dùng các số dương liên tục làm ví dụ duy nhất: số âm, số 0 và các đoạn sát biên dễ làm lộ lỗi hơn.

## 2. Tiến hành buổi phỏng vấn theo cặp

Một người đóng vai người giải, một người phản biện. Người phản biện chỉ công bố điều kiện của vòng tiếp theo sau khi người giải đã trình bày phương án hiện tại.

### Trước khi cài đặt

Người giải tự nói lại yêu cầu bằng lời của mình, rồi làm rõ những câu hỏi sau:

1. Truy vấn lấy tổng, giá trị nhỏ nhất hay một đại lượng khác?
2. Hai đầu đoạn có được tính không? Chỉ số bắt đầu từ 0 hay 1?
3. Có cập nhật không? Nếu có thì là gán, cộng một điểm hay cập nhật cả đoạn?
4. `n`, `q` lớn nhất bao nhiêu? Phần tử có âm không?
5. Kết quả lớn nhất có vượt số nguyên 32 bit không?
6. Có thể đọc trước toàn bộ thao tác không? Có phải giữ nguyên thứ tự trả lời không?
7. Ngân sách bộ nhớ tính những phần nào? Có tính mảng đầu vào không?

Với đề trên, câu trả lời đã được cho đủ. Trong một buổi phỏng vấn khác, không tự thay một thông tin còn thiếu bằng giả định ngầm. Có thể nói: “Tôi đang giả sử cập nhật là gán một điểm; nếu là cộng cả đoạn thì phương án cần xét lại.”

### Khi trình bày một phương án

Trình bày theo thứ tự:

1. Nêu cách làm đơn giản để có mốc so sánh.
2. Chỉ ra phần khiến cách làm đó quá chậm hoặc quá tốn bộ nhớ.
3. Mô tả dữ liệu sẽ lưu và ý nghĩa chính xác của từng phần.
4. Giải thích cách trả lời một thao tác trên một ví dụ nhỏ.
5. Nêu bất biến và vì sao thao tác duy trì nó.
6. Tính thời gian, bộ nhớ; sau đó mới cài đặt.

Người phản biện nên hỏi “vì sao?” ở đúng một điểm còn mơ hồ, thay vì liên tục gợi tên thuật toán. Ví dụ: “Tổng của khối có còn đúng sau khi gán không?” giúp kiểm tra hiểu biết tốt hơn câu “Dùng chia khối đi”.

**Dừng ở đây và tự đề xuất phương án cho ba vòng trước khi đọc phần đối chiếu.**

## 3. Đối chiếu vòng 1: từ vét cạn đến tổng tiền tố

### Mốc cơ sở

Với mỗi truy vấn, duyệt từ `l` đến `r` và cộng trực tiếp.

- Một truy vấn: `O(r-l+1)`, xấu nhất `O(n)`.
- Tất cả truy vấn: `O(nq)`.
- Với giới hạn lớn nhất, có thể phải xử lý đến `200000 × 20000 = 4 × 10^9` phần tử.

Cách này đơn giản và rất hữu ích làm chương trình đối chiếu trên dữ liệu nhỏ, nhưng không nên chọn làm phương án chính khi có nhiều truy vấn dài.

### Tổng tiền tố

Đặt:

```text
P[0] = 0
P[i] = P[i-1] + a[i]     với 1 ≤ i ≤ n
SUM(l, r) = P[r] - P[l-1]
```

Với mảng ví dụ:

| i | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P[i] | 0 | 4 | 2 | 9 | 10 | 10 | 15 | 12 | 18 |

Do đó `SUM(2,6) = 15 - 4 = 11`.

**Bất biến xây dựng:** sau khi đọc xong phần tử thứ `i`, `P[i]` bằng tổng chính xác của các phần tử từ 1 đến `i`.

- Ban đầu, `P[0]=0` là tổng của không phần tử.
- Nếu `P[i-1]` đúng, cộng `a[i]` tạo đúng tổng của `1..i`.
- Khi xây dựng xong, lấy tổng `1..r` trừ tổng `1..l-1` sẽ bỏ đúng phần trước đoạn cần hỏi.

Thời gian là `O(n)` tiền xử lý và `O(1)` mỗi truy vấn, tổng `O(n+q)`.

### Kiểu dữ liệu và bộ nhớ

Giá trị tuyệt đối của một tổng không vượt:

```text
200000 × 10^9 = 2 × 10^14
```

Số nguyên có dấu 32 bit không đủ. Phải dùng kiểu 64 bit cho tiền tố và kết quả, kể cả khi từng phần tử đầu vào vừa trong 32 bit.

Nếu mỗi tổng chiếm 8 byte, `P` cần:

```text
8 × (n+1) byte
tại n=200000: 1600008 byte
```

Phần tải dữ liệu này nằm trong 2 MiB. Có thể xây dựng `P` ngay khi đọc đầu vào và **không lưu thêm mảng gốc**. Nếu giữ cả hai mảng, phải cộng cả hai vào phép tính bộ nhớ; không được chỉ báo kích thước của `P`.

## 4. Đối chiếu vòng 2: giảm bộ nhớ nhưng giữ được thông tin

Khi ngân sách còn 1 MiB, `1600008 > 1048576`, nên mảng tiền tố 64 bit đầy đủ không còn phù hợp. Đổi tiền tố thành 32 bit để tiết kiệm là sai: giới hạn tổng không thay đổi.

Một lựa chọn rõ ràng là **chia khối**:

- Giữ từng phần tử bằng số nguyên 32 bit.
- Chia mảng thành các khối liên tiếp dài `B`, khối cuối có thể ngắn hơn.
- Giữ tổng 64 bit của mỗi khối.
- Khi truy vấn, duyệt lẻ ở hai đầu và dùng tổng có sẵn cho những khối nằm hoàn toàn trong đoạn.

Chọn `B = ceil(sqrt(n))`, số khối `K = ceil(n/B)`. Với `n=200000`:

```text
B = 448
K = 447
Mảng phần tử: 4 × 200000 = 800000 byte
Tổng khối:    8 × 447    =   3576 byte
Tổng tải dữ liệu:          803576 byte < 1 MiB
```

Phải giữ cả mảng phần tử vì một truy vấn có thể cắt giữa khối. Chỉ giữ tổng khối sẽ mất thông tin để tính phần lẻ ở hai đầu.

### Ví dụ tách truy vấn

Để nhìn rõ trên mảng 8 phần tử, chọn `B=3`:

```text
Khối 0: [4, -2, 7]   tổng 9
Khối 1: [1,  0, 5]   tổng 6
Khối 2: [-3, 6]      tổng 3
```

Với `SUM(2,7)`:

- Đầu trái chưa đủ khối: cộng `-2` và `7`.
- Khối giữa nằm trọn trong đoạn: cộng `6`.
- Đuôi phải: cộng `-3`.

Kết quả là `-2 + 7 + 6 - 3 = 8`. Không cộng cả tổng khối 0 hay khối 2, vì làm vậy sẽ lấy thêm phần tử ngoài đoạn.

### Vì sao cách tách đúng?

Dùng chỉ số nội bộ bắt đầu từ 0. Gọi đoạn ban đầu là `[L,R]`, con trỏ hiện tại là `l`, tổng đã cộng là `ans`.

**Bất biến truy vấn:** `ans` bằng tổng chính xác của phần đã xử lý `[L,l-1]`; phần còn phải xử lý là `[l,R]`. Hai phần không giao nhau và hợp lại thành đoạn ban đầu.

Mỗi bước làm một trong hai việc:

- Cộng một phần tử rồi tăng `l` thêm 1.
- Khi `l` ở đầu khối và cả khối nằm trong đoạn, cộng tổng khối rồi tăng `l` thêm `B`.

Không bước nào lấy phần tử ngoài đoạn hay cộng lặp phần đã xử lý. Khi `l > R`, phần còn lại rỗng, nên `ans` là câu trả lời cần tìm.

Cần kiểm tra **hai điều kiện** trước khi dùng tổng khối: con trỏ ở đầu khối và khối nằm hoàn toàn trong đoạn. Khối cuối thiếu phần tử có thể được duyệt lẻ; tính đúng quan trọng hơn cố dùng tổng khối trong mọi trường hợp.

### Đánh đổi thời gian

Một truy vấn xử lý không quá khoảng `2(B-1)` phần tử lẻ và `ceil(n/B)` tổng khối. Vì vậy:

```text
Thời gian truy vấn: O(B + n/B)
Với B gần sqrt(n): O(sqrt(n))
Tiền xử lý: O(n)
Tổng thời gian: O(n + q sqrt(n))
Bộ nhớ: O(n + n/B), với hệ số byte như trên
```

Tại giới hạn lớn nhất, chặn trên đơn giản cho số lần cộng mỗi truy vấn là `2×447 + 447 = 1341`; với 20000 truy vấn là không quá `26820000` lần cộng theo chặn này. Đây là **ước lượng thao tác**, chưa phải kết quả đo thời gian. Cần tính cả đọc/ghi, phép chia lấy dư và chi phí vòng lặp khi đánh giá trên máy cụ thể.

Thông điệp cần nói trong phỏng vấn: “Tôi đổi truy vấn từ hằng số thành khoảng căn bậc hai để giảm kích thước mỗi phần tử lưu từ 64 xuống 32 bit; các tổng vẫn giữ 64 bit để không tràn.”

## 5. Đối chiếu vòng 3: cập nhật trực tuyến và bất biến khối

Với phép gán `SET p x`, tổng tiền tố có thể phải sửa tất cả vị trí từ `p` đến `n`, tốn `O(n)` cho một cập nhật. Đây không còn là lựa chọn tự nhiên khi cập nhật xuất hiện nhiều.

Chia khối ở vòng 2 không cần thay cấu trúc:

```text
old = a[p]
delta = x - old
sumBlock[block(p)] += delta
a[p] = x
```

Phép gán chỉ thay đổi đúng một phần tử thuộc đúng một khối, nên cập nhật là `O(1)`. Truy vấn vẫn là `O(sqrt(n))`.

### Bất biến cấu trúc dữ liệu

Tại mọi thời điểm:

1. `a[i]` là giá trị hiện tại sau tất cả phép gán đã xử lý.
2. `sumBlock[k]` bằng tổng các `a[i]` đang thuộc khối `k`.

Chứng minh theo số thao tác đã xử lý:

- **Khởi tạo:** đọc mỗi phần tử rồi cộng vào đúng khối của nó, nên cả hai mệnh đề đúng.
- **Truy vấn:** không đổi dữ liệu. Bất biến truy vấn ở phần trước kết hợp với tổng khối đang đúng cho kết quả chính xác.
- **Gán:** khối chứa `p` mất `old` và nhận `x`, nên tổng mới bằng tổng cũ cộng `x-old`. Những khối khác không đổi. Sau khi thay `a[p]`, cả hai mệnh đề tiếp tục đúng.

Ví dụ `SET 3 -1` thay `7` bằng `-1`, nên `delta=-8`. Tổng khối đầu chuyển từ 9 xuống 1. Sau đó `SUM(2,6)=3`, không còn là 11.

Một giải thích chưa đủ là “cập nhật lại tổng khối”. Một giải thích kiểm chứng được phải chỉ rõ **khối nào**, **lượng thay đổi bao nhiêu**, và **vì sao các khối khác vẫn đúng**.

### Có nên chuyển sang Fenwick tree?

Fenwick tree hỗ trợ tổng tiền tố và cập nhật điểm trong `O(log n)`. Tuy nhiên, một mảng Fenwick 64 bit gồm `n+1` phần tử đã cần `1600008` byte tại giới hạn lớn nhất, vượt ngân sách 1 MiB đang xét. Không nên chọn nó chỉ vì nghe từ “trực tuyến”.

Nếu ngân sách lại là 2 MiB, Fenwick có thể là ứng viên tốt. Với phép gán mà không giữ riêng mảng gốc, có thể lấy giá trị cũ bằng hiệu hai tổng tiền tố rồi cập nhật theo `delta`; tổng thời gian mỗi phép gán vẫn là `O(log n)`. Điều đó cho thấy lựa chọn phụ thuộc cả loại thao tác **và** bộ nhớ, không chỉ tên bài.

Bài này chỉ hỗ trợ gán một điểm. Nếu người phản biện đổi thành cộng cả đoạn, không được khẳng định đoạn mã dưới đây vẫn cập nhật `O(1)`.

## 6. Cài đặt tham khảo cho vòng 3

Định dạng đầu vào:

```text
n q
a[1] a[2] ... a[n]
q dòng, mỗi dòng là SUM l r hoặc SET p x
```

Mỗi thao tác `SUM` in một dòng kết quả; `SET` không in gì. Đầu vào được giả sử hợp lệ theo đề. Mã dùng C++17, chỉ chuyển từ chỉ số 1-based sang 0-based tại nơi đọc thao tác.

```cpp
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    static_assert(sizeof(int32_t) == 4);
    static_assert(sizeof(long long) == 8);

    int n, q;
    if (!(cin >> n >> q)) return 0;

    int B = 1;
    while (1LL * B * B < n) ++B;
    int K = (n + B - 1) / B;

    vector<int32_t> a(n);
    vector<long long> blockSum(K, 0);

    for (int i = 0; i < n; ++i) {
        cin >> a[i];
        blockSum[i / B] += static_cast<long long>(a[i]);
    }

    auto rangeSum = [&](int l, int r) -> long long {
        long long ans = 0;

        // Dua l den dau khoi, hoac xu ly het doan.
        while (l <= r && l % B != 0) {
            ans += static_cast<long long>(a[l]);
            ++l;
        }

        // l da o dau khoi; chi lay khoi nam tron trong doan.
        while (l + B - 1 <= r) {
            ans += blockSum[l / B];
            l += B;
        }

        // Phan duoi, bao gom khoi cuoi ngan neu co.
        while (l <= r) {
            ans += static_cast<long long>(a[l]);
            ++l;
        }
        return ans;
    };

    for (int t = 0; t < q; ++t) {
        string op;
        cin >> op;

        if (op == "SUM") {
            int l, r;
            cin >> l >> r;
            --l;
            --r;
            cout << rangeSum(l, r) << '\n';
        } else if (op == "SET") {
            int p;
            int32_t x;
            cin >> p >> x;
            --p;

            long long delta = static_cast<long long>(x)
                            - static_cast<long long>(a[p]);
            blockSum[p / B] += delta;
            a[p] = x;
        }
    }
}
```

Lưu ý khi đọc mã:

- `blockSum`, `ans` và `delta` dùng 64 bit. Ép kiểu trước phép trừ giúp phép tính diễn ra trong kiểu dùng cho tổng, thay vì trông chờ phép gán sau đó sửa tràn số.
- Kiểm tra `l <= r` trước khi truy cập phần tử lẻ. Đoạn ngắn hơn một khối vẫn được xử lý đúng.
- Mỗi thao tác được giải quyết ngay sau khi đọc; mã không giữ danh sách truy vấn.
- Kích thước tải dữ liệu đã tính không phải số đo bộ nhớ đỉnh của `vector` và cả tiến trình. Nếu dùng trong một bài thi thật, cần đo hoặc kiểm tra thêm chi phí thư viện và bộ cấp phát.

## 7. Kiểm thử có mục tiêu thay vì chỉ chạy ví dụ

### Ví dụ vào/ra để tự đối chiếu

```text
Input
8 7
4 -2 7 1 0 5 -3 6
SUM 2 6
SUM 1 8
SET 3 -1
SUM 2 6
SUM 3 3
SET 8 -4
SUM 7 8

Output
11
18
3
-1
-7
```

Các kết quả trên được suy ra từ định nghĩa thao tác, không phải thông báo đã được hệ thống chấm chấp nhận.

### Những ca cần tự tạo

| Nhóm | Ca nhỏ nên thử | Sai sót có thể phát hiện |
|---|---|---|
| Mảng tối thiểu | `n=1`, hỏi, gán, hỏi lại | Sai xử lý khối hoặc điều kiện vòng lặp |
| Đầu và cuối | `SUM 1 n`, `SUM 1 1`, `SUM n n` | Lệch chỉ số, bỏ sót đầu mút |
| Biên khối | Đoạn nằm trọn một khối; đoạn đi qua hai khối | Cộng thừa cả khối hoặc cộng lặp |
| Khối cuối ngắn | `n=8, B=3`, hỏi `SUM 7 8` | Giả sử khối nào cũng đủ `B` phần tử |
| Gán không đổi | Gán một vị trí bằng chính giá trị cũ | Nhầm `SET` thành cộng thêm |
| Gán lặp | Gán cùng vị trí hai lần rồi hỏi | Dùng giá trị cũ đã lỗi thời |
| Số âm và 0 | Mảng có cả ba loại âm, dương, 0 | Giả định không được đề cho |
| Tổng lớn | Nhiều phần tử bằng `10^9` | Tràn biến tổng 32 bit |

**Phản ví dụ cho lỗi coi phép gán là phép cộng:** mảng `[5]`, thao tác `SET 1 2`, rồi `SUM 1 1`. Kết quả phải là 2; cách làm `a[p] += x` trả 7.

**Phản ví dụ cho lỗi quên sửa tổng khối:** mảng `[1,2,3,4]`, `B=2`, thực hiện `SET 1 10` rồi `SUM 1 2`. Tổng đúng là 12, còn tổng khối cũ trả 3. Hỏi đúng một khối đầy đủ giúp buộc chương trình đi qua nhánh dùng tổng khối, thay vì vô tình được cứu bởi nhánh duyệt lẻ.

### Đối chiếu ngẫu nhiên và rút gọn lỗi

Nếu tự viết bộ sinh, dùng `n` nhỏ và một mảng đối chiếu cập nhật trực tiếp. Với mỗi `SUM`, tính tổng bằng vòng lặp rồi so với lời giải chia khối. Lưu hạt giống, đầu vào và kết quả khác nhau khi có lỗi.

Khi rút gọn:

1. Bỏ thao tác không cần thiết nhưng vẫn giữ được sự khác nhau.
2. Giảm `n` và điều chỉnh chỉ số để đầu vào còn hợp lệ.
3. Thử thay giá trị bằng các số nhỏ hơn như 0, 1, -1.
4. Kiểm tra lại sau từng lần rút gọn; không giả sử lỗi vẫn còn.

Không chỉ ghi “random test pass”. Ghi phạm vi sinh, số ca, hạt giống và cách tính đáp án đối chiếu. Kiểm tra ngẫu nhiên tăng độ tin cậy nhưng không thay thế chứng minh bất biến.

## 8. Đo và tự đánh giá sau buổi phỏng vấn

### So sánh đúng cùng điều kiện

Với tập **chỉ có truy vấn**, có thể đo tổng tiền tố và chia khối trên cùng đầu vào. Với tập có `SET`, không so chia khối với một bản tiền tố bỏ qua cập nhật; hai chương trình phải cùng thực hiện đúng một yêu cầu.

Bảng ghi kết quả nên để trống cho đến khi đo:

| Phương án | Tập thao tác | n, q | Thời gian đo | Bộ nhớ đo | Điều kiện đo |
|---|---|---|---|---|---|
| Tổng tiền tố | Chỉ SUM | Ghi giá trị thật | Chưa đo | Chưa đo | Máy, trình biên dịch, tùy chọn |
| Chia khối | Cùng tập SUM | Như hàng trên | Chưa đo | Chưa đo | Cùng môi trường |
| Chia khối có gán | SUM và SET | Ghi riêng | Chưa đo | Chưa đo | Không gộp với tập chỉ SUM |

Phân biệt ba loại thông tin:

- **Phân tích:** công thức thời gian và tải dữ liệu theo số byte.
- **Tự kiểm tra:** ví dụ, đối chiếu ngẫu nhiên, đo tại máy của mình.
- **Kết quả hệ thống chấm:** chỉ ghi khi thực sự có lần nộp và kết quả tương ứng.

### Tiêu chí đổi vai

Người phản biện kiểm tra xem người giải có thể:

- Nhắc lại chính xác phép gán, quy ước chỉ số và hai đầu đoạn.
- Chứng minh cần kiểu tổng 64 bit bằng cận giá trị.
- Tính bộ nhớ cho tất cả dữ liệu đang giữ, không chỉ cấu trúc vừa đề xuất.
- Nêu được vì sao giảm từ 2 MiB xuống 1 MiB làm phương án ban đầu không còn phù hợp.
- Giải thích bất biến khối trước và sau một lần gán.
- Tạo được ca nhỏ bác bỏ một cài đặt sai.
- Nói rõ điều gì được chứng minh, điều gì mới ước lượng, điều gì đã đo.

Sau đó đổi vai. Người vừa phản biện phải trình bày lại một phương án từ đầu, không chỉ nhận xét lời giải của bạn.

Trong nhật ký buổi `thi-thu-90-phut`, lưu phần phỏng vấn này cùng mã nguồn, bộ sinh nếu có, một phản ví dụ đã rút gọn và bảng đo hai phương án trên cùng đầu vào. Ghi rõ phần nào đã xem gợi ý. Sau bảy ngày, thử viết lại từ tệp trống; làm lại một đề đã biết là kiểm tra khả năng nhớ và tái lập lập luận, không được tính như giải thành công một đề mới.

Điểm kết thúc tốt của buổi luyện là một câu giải thích ngắn nhưng đầy đủ: **“Với mảng tĩnh tôi dùng tiền tố; khi bộ nhớ giảm tôi giữ phần tử 32 bit và tổng khối 64 bit; khi có phép gán trực tuyến tôi sửa đúng một tổng khối bằng chênh lệch. Mọi truy vấn cộng các phần rời nhau phủ đúng đoạn yêu cầu.”**
