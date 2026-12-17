# Bảo vệ lựa chọn thuật toán khi giới hạn bộ nhớ giảm một nửa hoặc dữ liệu chuyển sang cập nhật trực tuyến

Trong lập trình thi đấu, một phương án không chỉ cần cho ra đáp án đúng. Bạn còn phải giải thích được vì sao nó phù hợp với dữ liệu, giới hạn thời gian và bộ nhớ hiện tại, rồi thay đổi có kiểm soát khi một giả định không còn đúng.

Bài này thuộc phần thực hành tổng hợp. Tình huống nối với phần phỏng vấn theo cặp của buổi **thi-thu-90-phut**: một người giải bài tổng đoạn, người kia lần lượt giảm ngân sách bộ nhớ một nửa rồi yêu cầu cập nhật trực tuyến. Hai thay đổi được áp dụng **nối tiếp**; ngân sách thấp hơn vẫn giữ nguyên khi xuất hiện cập nhật. Không cần làm lại ba đề thi thử để thực hiện cuộc phỏng vấn này.

Sau bài học, bạn cần:
- Phân biệt thay đổi ràng buộc với thay đổi bản chất bài toán.
- Tính bộ nhớ theo các vùng dữ liệu cùng tồn tại, không chỉ ghi ký hiệu O(n).
- Nêu bất biến, chứng minh truy vấn và cập nhật đúng.
- So sánh hai phương án trên cùng dữ liệu và trình bày rõ phần nào là dự đoán, phần nào đã đo.

Kiến thức nền cần có: mảng, chỉ số từ 1, tổng tiền tố, độ phức tạp và phép toán bit cơ bản. Những quy tắc Fenwick cần dùng sẽ được giải thích ngay trong bài.

## 1. Đề phỏng vấn và hợp đồng dữ liệu

### Bài toán gốc

Có dãy số nguyên a[1..n]. Mỗi truy vấn `SUM l r` yêu cầu tổng các phần tử từ l đến r, gồm cả hai đầu. Ban đầu, dãy không thay đổi.

Các quy ước dùng xuyên suốt:
- 1 ≤ n ≤ 800.000; số thao tác q không quá 200.000.
- Chỉ số bắt đầu từ 1; 1 ≤ l ≤ r ≤ n.
- Giá trị ban đầu có trị tuyệt đối không quá 10^9.
- Các tổng và thay đổi giá trị được lưu bằng số nguyên có dấu 64 bit.
- Ngân sách ban đầu dành riêng cho **các cấu trúc lưu dãy và phục vụ truy vấn** là 16 MiB. Phần dành cho chương trình, ngăn xếp, thư viện và bộ đệm vào/ra đã được dự trù riêng.
- 1 MiB = 1.048.576 byte; trong các phép tính bên dưới, một số nguyên 64 bit chiếm 8 byte.

Tách ngân sách cấu trúc khỏi tổng bộ nhớ tiến trình là giả định của bài phỏng vấn, không phải cách mọi hệ thống chấm tính bộ nhớ. Khi thi thật, phải kiểm tra giới hạn tổng, phần phát sinh và mức sử dụng cực đại của chương trình.

### Hai lượt phản biện

**Lượt 1: giảm ngân sách cấu trúc còn 8 MiB.** Dữ liệu vẫn tĩnh. Giữ nguyên quy ước và giới hạn n, q. Bạn phải giải thích giữ gì, bỏ gì và truy vấn còn nhanh đến đâu.

**Lượt 2: giữ mức 8 MiB và thêm cập nhật trực tuyến.** Từ đây, mỗi thao tác là một trong ba loại:

| Thao tác | Ý nghĩa |
|---|---|
| `SUM l r` | In tổng hiện tại trên đoạn [l, r] |
| `ADD i delta` | Cộng delta vào a[i] |
| `SET i value` | Gán a[i] bằng value |

Ở lượt 2:
- q là tổng số thao tác của cả ba loại, không phải số thao tác mỗi loại.
- 1 ≤ i ≤ n; trị tuyệt đối của delta và value không quá 10^9.
- Không được sắp xếp lại thao tác hoặc dùng thao tác tương lai để trả lời hiện tại.
- Không cần lưu toàn bộ lịch sử hay trả lời truy vấn trên phiên bản cũ.

“Trực tuyến” ở đây mô tả cách xử lý theo thứ tự đến. Nó không tự động biến bài thành bài tương tác với hệ thống chấm.

### Những câu cần hỏi trước khi chọn cấu trúc

Nếu người phản biện chỉ nói “cập nhật trực tuyến”, chưa đủ để kết luận dùng Fenwick hay cây phân đoạn. Hãy hỏi:

1. Cập nhật một phần tử hay cả một đoạn?
2. Cộng thêm hay gán lại? Có cần cả hai không?
3. Truy vấn tổng, cực trị hay một phép khác?
4. Có cần dữ liệu gốc hoặc các phiên bản trước không?
5. Giới hạn bộ nhớ là bộ nhớ tổng hay phần dành cho dữ liệu? Các thay đổi có cộng dồn không?

Trong bài này, các câu trả lời đã được quy định ở trên. Đổi sang cập nhật đoạn hoặc truy vấn khác là đổi đề; không được âm thầm coi như đã xử lý được.

## 2. Bài tập trước khi xem phần tự đối chiếu

Hãy chuẩn bị một lời giải cho mỗi lượt. Với từng phương án, ghi:

- Dữ liệu được lưu và dữ liệu không còn cần lưu.
- Bất biến sau khi xây dựng và sau mỗi cập nhật.
- Thời gian xây dựng, một truy vấn và một cập nhật.
- Số byte tại n lớn nhất, kể cả lúc chuyển đổi hoặc dựng cấu trúc.
- Một phản ví dụ bác bỏ phương án cũ khi yêu cầu thay đổi.

Với lượt 2, dùng định dạng vào/ra sau để tự cài đặt:

```text
n q
a1 a2 ... an
q dòng thao tác
```

Mỗi `SUM` tạo một dòng kết quả; `ADD` và `SET` không in gì.

Dữ liệu tự kiểm tra:

```text
5 8
2 1 3 4 6
SUM 2 4
ADD 2 5
SUM 2 3
SET 4 -2
SUM 1 5
ADD 1 -2
SUM 1 1
SUM 4 5
```

Trước khi đọc tiếp, hãy tính tay kết quả và chỉ ra vùng lưu trữ nào là thừa nếu giữ cả mảng gốc lẫn cấu trúc truy vấn.

---

## 3. Tự đối chiếu: khi chỉ giảm bộ nhớ

### Phương án ban đầu: mảng gốc và tổng tiền tố

Đặt p[0] = 0, p[i] = a[1] + ... + a[i]. Khi đó:

```text
sum(l, r) = p[r] - p[l - 1]
```

Bất biến là p[i] chứa đúng tổng i phần tử đầu. Truy vấn đúng vì hai tổng có chung phần a[1..l-1], nên phép trừ chỉ còn a[l..r].

Nếu lưu cả a[0..n] và p[0..n], bộ nhớ phần tử là:

```text
2 × (n + 1) × 8 byte
n = 800.000: 12.800.016 byte
```

Con số này nằm trong 16 MiB nhưng vượt 8 MiB. Cách nói “vẫn là O(n), nên vẫn ổn” không trả lời được phản biện về một giới hạn cụ thể.

### Phương án sau khi giảm một nửa: chỉ giữ tổng tiền tố

Truy vấn tổng đoạn tĩnh không cần truy cập lại mảng gốc. Có thể đọc lần lượt và xây p trực tiếp:

```cpp
vector<long long> p(n + 1, 0);
for (int i = 1; i <= n; ++i) {
    long long x;
    cin >> x;
    p[i] = p[i - 1] + x;
}
```

Biến x chỉ tồn tại như một giá trị tạm; không có mảng a thứ hai. Thời gian xây dựng vẫn O(n), mỗi truy vấn vẫn O(1).

Tại n = 800.000:

```text
Dung lượng phần tử p = (800.000 + 1) × 8 = 6.400.008 byte
Ngân sách mới       = 8 × 1.048.576     = 8.388.608 byte
Phần còn lại        = 1.988.600 byte
```

Phần còn lại chưa được coi là hoàn toàn tự do: vẫn có đối tượng vector, chi phí bộ cấp phát và các vùng phụ khác thuộc ngân sách đang xét. Tuy nhiên, việc bỏ mảng trùng lặp đã giảm phần lưu trữ chính gần một nửa mà không làm truy vấn chậm hơn.

Không nên đổi tổng sang 32 bit chỉ để tiết kiệm. Ngay dãy gồm 800.000 số 10^9 đã có tổng 8 × 10^14, vượt xa miền số nguyên có dấu 32 bit.

**Lời bảo vệ ngắn:** “Với dữ liệu tĩnh và truy vấn tổng, mảng gốc không còn cần thiết sau khi xây tổng tiền tố. Tôi chỉ giữ n + 1 tổng 64 bit, dùng khoảng 6,10 MiB phần tử, xây O(n) và trả lời O(1).”

## 4. Vì sao phương án tĩnh không còn đủ khi có cập nhật?

Lấy dãy ban đầu:

```text
a = [2, 1, 3, 4, 6]
p = [0, 2, 3, 6, 10, 16]
```

Sau `ADD 2 5`, dãy trở thành [2, 6, 3, 4, 6]. Tổng [2, 3] phải là 9. Dùng p cũ cho kết quả p[3] - p[1] = 4.

Nếu chỉ sửa p[2], kết quả vẫn sai. Một thay đổi tại i tác động đến **mọi** tổng tiền tố p[j] có j ≥ i.

Có hai cách phản ứng khác nhau:
- Giữ p và cộng delta vào toàn bộ hậu tố p[i..n]: đúng, nhưng một cập nhật tốn O(n).
- Thay cách biểu diễn tổng để cập nhật và truy vấn đều chỉ chạm O(log n) ô.

Cách thứ nhất không bị loại vì sai đáp án. Nó bị nghi ngờ vì giới hạn thời gian: với nhiều cập nhật tại i = 1, số lần sửa ô có thể lên tới n × q = 1,6 × 10^11. Đây là ước lượng công việc trong trường hợp xấu, **không phải thời gian chạy đã đo**.

Nếu đề chỉ có vài cập nhật, tổng tiền tố sửa hậu tố có thể vẫn hợp lý. Phải dựa vào số lượng thao tác thực tế mà đề bảo đảm, không dựa vào hy vọng dữ liệu chấm “chủ yếu là truy vấn”.

## 5. Chọn Fenwick cho tổng đoạn và cập nhật điểm

Fenwick, còn gọi là Binary Indexed Tree, lưu một mảng các tổng khối. Nó phù hợp vì:
- Truy vấn đoạn được tách thành hiệu của hai tổng tiền tố.
- Cập nhật là thay đổi tại một vị trí.
- Phép cộng cho phép kết hợp các khối và lấy hiệu hai tổng.

### Bất biến của cấu trúc

Với i > 0, đặt:

```text
lowbit(i) = i & (-i)
bit[i] = tổng a[j], với i - lowbit(i) + 1 ≤ j ≤ i
```

Chẳng hạn, bit[4] chứa tổng [1, 4]; bit[6] chứa tổng [5, 6]. Một ô không nhất thiết chỉ chứa a[i].

Với dãy [2, 1, 3, 4, 6]:

| i | lowbit(i) | Đoạn được bit[i] đại diện | bit[i] |
|---:|---:|---|---:|
| 1 | 1 | [1, 1] | 2 |
| 2 | 2 | [1, 2] | 3 |
| 3 | 1 | [3, 3] | 3 |
| 4 | 4 | [1, 4] | 10 |
| 5 | 1 | [5, 5] | 6 |

### Truy vấn tổng tiền tố

Bắt đầu tại r, cộng bit[r], rồi chuyển r thành r - lowbit(r), lặp đến 0.

Mỗi bước lấy khối cuối của phần tiền tố chưa tính. Các khối lấy ra không giao nhau và ghép lại thành [1, r ban đầu]. Do đó không bỏ sót hay đếm lặp phần tử.

Ví dụ prefix(3) lấy bit[3] cho [3, 3], rồi bit[2] cho [1, 2].

Tổng đoạn vẫn là:

```text
sum(l, r) = prefix(r) - prefix(l - 1)
```

Mỗi bước bỏ đi một bit 1 trong biểu diễn nhị phân của chỉ số, nên prefix chạy O(log n).

### Cộng thêm tại một vị trí

Để thực hiện `ADD pos delta`, bắt đầu ở pos và lặp:

```text
bit[i] += delta
i += lowbit(i)
```

Dãy chỉ số này đi qua đúng các ô Fenwick có khối chứa pos. Mỗi khối ấy phải tăng delta; các khối không chứa pos giữ nguyên. Vì vậy bất biến được duy trì.

Sau `ADD 2 5` trong ví dụ, bit[2] tăng từ 3 lên 8 và bit[4] tăng từ 10 lên 15. Khi đó:

```text
prefix(3) = bit[3] + bit[2] = 3 + 8 = 11
prefix(1) = bit[1] = 2
sum(2, 3) = 11 - 2 = 9
```

Chuỗi cập nhật có O(log n) bước.

### Gán lại mà không lưu thêm mảng gốc

`SET i value` không phải là cộng value. Cần biết giá trị hiện tại:

```text
old = sum(i, i)
delta = value - old
ADD i delta
```

Việc lấy old bằng hai tổng tiền tố làm tăng hằng số thời gian nhưng không đổi bậc O(log n). Đổi lại, không phải giữ thêm mảng a gồm n số 64 bit. Đây là đánh đổi cụ thể khi ngân sách đã giảm.

Nếu chỉ có phép cộng tại điểm thì không cần lấy old. Nếu ngân sách rộng hơn và có rất nhiều phép gán, có thể cân nhắc giữ a để lấy old trong O(1); trong bài hiện tại, lựa chọn ấy vượt 8 MiB phần tử.

### Xây dựng trong O(n)

Đọc dữ liệu ban đầu thẳng vào bit[1..n]. Sau khi đã đọc hết, duyệt i tăng dần, đặt j = i + lowbit(i); nếu j ≤ n thì cộng bit[i] vào bit[j].

Trước khi một ô i được chuyển lên cha j, nó đã nhận đủ đóng góp của các khối con có chỉ số nhỏ hơn. Các khối con cùng phần tử tại i ghép thành đúng đoạn mà i đại diện. Chuyển tổng này lên cha tiếp tục duy trì quy tắc đó. Mỗi i chỉ chuyển tối đa một lần, nên xây dựng O(n).

Không gọi phép cập nhật O(log n) cho từng phần tử nếu đã chọn cách dựng tuyến tính này.

## 6. Bảng bảo vệ thời gian và bộ nhớ

Bảng dưới tính vùng lưu phần tử chính tại n = 800.000. Đối tượng quản lý, căn chỉnh và bộ cấp phát còn có chi phí riêng.

| Phương án | Xây dựng | SUM | ADD điểm | Phần tử chính | Phù hợp 8 MiB? |
|---|---|---|---|---:|---|
| Mảng a và tổng tiền tố p, mỗi mảng n + 1 ô | O(n) | O(1) | O(n) nếu sửa p | 12.800.016 byte | Không |
| Chỉ p, dữ liệu tĩnh | O(n) | O(1) | Không hỗ trợ nếu giữ nguyên p | 6.400.008 byte | Có |
| Chỉ p, sửa cả hậu tố khi ADD | O(n) | O(1) | O(n) | 6.400.008 byte | Có, nhưng cần xét thời gian |
| Một Fenwick n + 1 ô | O(n) | O(log n) | O(log n) | 6.400.008 byte | Có |
| Cây phân đoạn lặp dùng 2n ô 64 bit | O(n) | O(log n) | O(log n) | 12.800.000 byte | Không |
| Cây phân đoạn đệ quy cấp 4n ô 64 bit | O(n) | O(log n) | O(log n) | 25.600.000 byte | Không |

Bảng cây phân đoạn nói về các cách cấp phát cụ thể trên, không khẳng định mọi cách biểu diễn cây phân đoạn đều có cùng bộ nhớ. Cây phân đoạn linh hoạt hơn cho nhiều dạng truy vấn, nhưng không cần trả giá lưu trữ đó cho đúng bài tổng đoạn và cập nhật điểm này.

Với n < 2^20, có thể dùng mức chặn thô khoảng 20 bước cho một đường đi Fenwick. Một SUM gọi hai prefix; một SET gọi hai prefix rồi một cập nhật. Số lần truy cập ô là thước đo để dự đoán, không thay thế phép đo thời gian dưới giới hạn chấm thật.

### Đừng quên bộ nhớ cực đại

Một phương án chỉ giữ một mảng khi ổn định vẫn có thể vượt giới hạn trong lúc khởi tạo:
- Tạo Fenwick mới trong khi p cũ còn tồn tại sẽ có gần hai mảng cùng lúc.
- Lưu tất cả thao tác để “xử lý sau” vừa tốn bộ nhớ, vừa không cần thiết.
- Đọc toàn bộ đầu vào thành một chuỗi lớn tạo thêm bản sao dữ liệu.
- Truyền vector theo giá trị có thể vô tình sao chép cả vùng lưu trữ.

Trong bài phỏng vấn, lượt 2 là yêu cầu mới để thiết kế chương trình; hãy cấp ngay một Fenwick từ lúc bắt đầu. Nếu thật sự phải đổi một tổng tiền tố đang có sang Fenwick mà không được cấp mảng thứ hai, có thể tái sử dụng vùng nhớ:

1. Duyệt i từ n xuống 1, thay p[i] bằng p[i] - p[i - 1], thu lại a[i].
2. Giữ ô 0 bằng 0, rồi dựng Fenwick tuyến tính ngay trên các ô đó.

Phải duyệt ngược ở bước 1 để p[i - 1] còn là tổng tiền tố cũ. Đây là chuyển đổi O(n), cần hoàn tất trước khi xử lý thao tác tiếp theo, không phải cập nhật O(log n).

## 7. Cài đặt tham khảo C++17 cho lượt 2

Chương trình dưới xử lý đúng hợp đồng đã nêu. Nó chỉ có một vector theo n, đọc và xử lý từng thao tác, không lưu lịch sử.

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

static_assert(sizeof(long long) == 8,
              "Phan tich bo nho gia dinh long long chiem 8 byte.");

struct Fenwick {
    int n;
    vector<long long> bit;

    explicit Fenwick(int size) : n(size), bit(size + 1, 0) {}

    // Chi goi mot lan, khi bit[1..n] dang chua day ban dau.
    void build() {
        for (int i = 1; i <= n; ++i) {
            int j = i + (i & -i);
            if (j <= n) bit[j] += bit[i];
        }
    }

    void add(int pos, long long delta) {
        for (int i = pos; i <= n; i += i & -i) {
            bit[i] += delta;
        }
    }

    long long prefix(int pos) const {
        long long result = 0;
        for (int i = pos; i > 0; i -= i & -i) {
            result += bit[i];
        }
        return result;
    }

    long long rangeSum(int left, int right) const {
        return prefix(right) - prefix(left - 1);
    }

    void assignValue(int pos, long long value) {
        long long old = rangeSum(pos, pos);
        add(pos, value - old);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) return 0;

    Fenwick fw(n);
    for (int i = 1; i <= n; ++i) cin >> fw.bit[i];
    fw.build();

    for (int k = 0; k < q; ++k) {
        string op;
        cin >> op;
        if (op == "SUM") {
            int left, right;
            cin >> left >> right;
            cout << fw.rangeSum(left, right) << '\n';
        } else if (op == "ADD") {
            int pos;
            long long delta;
            cin >> pos >> delta;
            fw.add(pos, delta);
        } else if (op == "SET") {
            int pos;
            long long value;
            cin >> pos >> value;
            fw.assignValue(pos, value);
        }
    }
}
```

Vì đầu vào bảo đảm chỉ số từ 1, vòng cập nhật không nhận pos = 0. Nếu nhận 0, lowbit(0) = 0 sẽ khiến vòng lặp không tiến lên; đây là lý do không trộn công thức chỉ số 1 với mảng chỉ số 0.

### An toàn số học

Tổng trị tuyệt đối ban đầu không vượt n × 10^9. Mỗi ADD làm tổng trị tuyệt đối tăng nhiều nhất 10^9; mỗi SET với |value| ≤ 10^9 cũng làm tổng ấy tăng nhiều nhất 10^9. Bởi vậy, sau không quá q thao tác:

```text
Tổng trị tuyệt đối ≤ (n + q) × 10^9 ≤ 10^15
```

Mọi tổng khối và tổng đoạn đều nằm trong miền 64 bit có dấu. Hiệu value - old cũng an toàn dưới các giới hạn này. Cần đọc giá trị, delta và tính hiệu bằng kiểu 64 bit ngay từ đầu, không để một phép tính trung gian diễn ra trong kiểu 32 bit.

## 8. Tự kiểm tra và tìm phản ví dụ

### Đối chiếu ví dụ

Đầu ra của dữ liệu ở phần bài tập là:

```text
8
9
15
0
4
```

Sau SET, dãy là [2, 6, 3, -2, 6], tổng toàn dãy bằng 15. Sau ADD cuối, dãy là [0, 6, 3, -2, 6]; tổng [4, 5] bằng 4.

### Bộ ca có chủ đích

| Nhóm | Cách tạo | Lỗi muốn phát hiện |
|---|---|---|
| Một phần tử | n = 1; SUM, ADD, SET nhiều lần | Sai biên và prefix(0) |
| Gán lặp | SET i x hai lần, SUM i i | Nhầm SET thành ADD |
| Hai đầu dãy | Cập nhật i = 1 và i = n | Bỏ sót khối, vượt biên |
| Độ dài không là lũy thừa hai | n = 3, 5, 7 | Giả định sai về kích thước cây |
| Số âm và tổng bằng 0 | Cộng số đối nhau, gán âm | Dùng kiểu không dấu hoặc giả định tổng tăng |
| Giá trị lớn | Nhiều số 10^9 và cập nhật lớn | Tràn 32 bit |
| Cập nhật lặp một điểm | ADD tại cùng i, xen SUM | Cấu trúc không duy trì trạng thái hiện tại |
| Ngưỡng lớn nhất | n = 800.000, q = 200.000 | Bộ nhớ và thời gian cực đại |

### Kiểm thử đối chiếu với lời giải chậm

Trên dữ liệu nhỏ, dùng mảng trực tiếp làm chuẩn:
- ADD và SET sửa một phần tử.
- SUM duyệt từ l đến r.
- Cùng một chuỗi thao tác phải cho cùng danh sách kết quả với Fenwick.

Mô tả bộ sinh có thể tái hiện:

```text
Chọn và ghi một seed cố định cho bộ sinh số giả ngẫu nhiên.
Lặp nhiều ca:
    Sinh n trong [1, 30], q trong [1, 200].
    Sinh a[i] trong [-10, 10].
    Mỗi bước chọn SUM, ADD hoặc SET.
    Với SUM: sinh hai chỉ số rồi lấy min làm l, max làm r.
    Với ADD/SET: sinh vị trí hợp lệ và giá trị trong [-10, 10].
    Chạy cả mảng chuẩn và Fenwick từ cùng dãy ban đầu.
    So sánh từng câu trả lời SUM, dừng ở khác biệt đầu tiên.
Lưu seed và toàn bộ ca gây khác biệt.
```

Ca nhỏ giúp kiểm tra logic, nhưng không đủ kiểm tra tràn số hay mức sử dụng bộ nhớ. Vẫn cần những ca lớn có chủ đích ở bảng trên.

Khi tìm được lỗi, rút gọn ca bằng cách xóa các thao tác không cần thiết rồi chạy lại từ đầu. Chỉ giữ phép xóa nếu lỗi vẫn xảy ra và dữ liệu còn hợp lệ. Sau đó thử giảm n, thu nhỏ giá trị và đoạn truy vấn. Không giữ lại kết quả trung gian cũ sau khi đã xóa thao tác.

Ví dụ một phản ví dụ nhỏ cho lỗi “SET được cài như ADD”:

```text
1 2
5
SET 1 3
SUM 1 1
```

Kết quả đúng là 3; cách cộng trực tiếp value sẽ trả 8.

## 9. Đo hai phương án mà không làm sai phép so sánh

Cặp so sánh thích hợp cho lượt 2 là:
1. Tổng tiền tố với sửa toàn bộ hậu tố khi cập nhật.
2. Một Fenwick, không giữ a.

Cả hai phải hỗ trợ ADD lẫn SET. Với phương án tiền tố, lấy giá trị cũ bằng p[i] - p[i - 1], rồi cộng delta vào p[i..n]. Không được đem một lời giải tĩnh không hỗ trợ cập nhật ra đo như thể nó giải cùng bài.

Quy trình:
1. Tạo một tệp đầu vào dùng chung và lưu seed cùng cấu hình sinh.
2. Biên dịch cùng chế độ tối ưu, chạy cùng môi trường.
3. Kiểm tra hai đầu ra bằng nhau trước khi so tốc độ.
4. Đo mỗi phương án trong tiến trình riêng để bộ nhớ của chúng không cộng dồn.
5. Chạy lặp vài lần, ghi trung vị thời gian và cách đo bộ nhớ cực đại.
6. Tách thời gian xây dựng khỏi xử lý thao tác nếu công cụ đo cho phép; nếu không, ghi rõ số liệu là toàn chương trình.

Nên có các nhóm: chỉ SUM; nhiều ADD; nhiều SET; và cập nhật tại vị trí 1 để gây trường hợp xấu cho sửa hậu tố. Chỉ-SUM là một nhóm độc lập, không được dùng để kết luận chung về nhóm nhiều cập nhật.

Mẫu nhật ký, điền bằng kết quả thực:

| Nhóm dữ liệu | n, q, seed | Tỷ lệ SUM/ADD/SET | Phương án | Thời gian, đơn vị | Bộ nhớ cực đại, đơn vị | Đầu ra khớp? |
|---|---|---|---|---|---|---|
| Nhiều cập nhật đầu dãy | … | … | Tiền tố sửa hậu tố | Chưa đo | Chưa đo | Chưa kiểm |
| Cùng tệp trên | Như trên | Như trên | Fenwick | Chưa đo | Chưa đo | Chưa kiểm |

Không ghi số byte của vector dưới nhãn “bộ nhớ tiến trình đã đo”. Không kết luận chấp nhận chỉ vì ví dụ đúng. Kết quả tự chạy, kết quả đối chiếu và kết quả từ hệ thống chấm là ba nguồn bằng chứng khác nhau.

## 10. Trình bày bảo vệ trong cuộc phỏng vấn

Một lời bảo vệ tốt có bốn phần: giả định, biểu diễn dữ liệu, chứng minh và chi phí.

**Khi bộ nhớ bị giảm:**

> Dữ liệu vẫn tĩnh và chỉ hỏi tổng đoạn, nên tôi bỏ mảng gốc, xây trực tiếp một mảng tiền tố. Bất biến p[i] là tổng i phần tử đầu. Hai tổng tiền tố cho đáp án bằng phép trừ. Phần tử mảng chiếm 6.400.008 byte ở n lớn nhất, thấp hơn 8 MiB; xây O(n), truy vấn O(1).

**Khi thêm cập nhật điểm, giữ ngân sách 8 MiB:**

> Tổng tiền tố cũ bị vô hiệu sau cập nhật; sửa hậu tố đúng nhưng có thể tốn O(n) mỗi lần. Tôi chuyển sang một Fenwick 64 bit, vẫn n + 1 ô. Mỗi ô giữ tổng một khối kết thúc tại chỉ số đó. Truy vấn ghép các khối rời nhau; cập nhật sửa các khối chứa điểm đổi. ADD và SUM đều O(log n). SET lấy giá trị cũ bằng truy vấn một điểm nên cũng O(log n), không cần mảng gốc thứ hai.

Nếu người phản biện tiếp tục yêu cầu cập nhật cả đoạn, câu trả lời đúng không phải “Fenwick cũng làm được” mà không đổi gì. Hãy làm rõ phép cập nhật. Chẳng hạn, kỹ thuật hai Fenwick thường dùng cho cộng đoạn và hỏi tổng đoạn sẽ cần gần hai lần vùng lưu trữ, vượt ngân sách hiện tại với cách cấp phát như trên. Khi đó phải tính lại biểu diễn, giới hạn hoặc đánh đổi thời gian.

### Hồ sơ kết thúc lượt thực hành

Trong buổi thi-thu-90-phut, phần phỏng vấn này nằm sau lượt thi. Giữ riêng kết quả thi và kết quả luyện có trợ giúp. Với bài tổng đoạn, lưu:
- Bản yêu cầu cuối cùng, gồm ngân sách và loại thao tác.
- Mã nguồn, bộ sinh có seed và một phản ví dụ đã rút gọn.
- Bảng đo hai phương án trên cùng đầu vào.
- Bất biến và lời giải thích vì sao phương án cũ không còn phù hợp.
- Nhãn rõ ràng cho tự kiểm tra, có trợ giúp và kết quả từ hệ thống chấm, nếu có.

Sau bảy ngày, thử cài lại từ tệp trống trước khi xem mã cũ. Ghi riêng thời gian nghĩ ra cấu trúc và thời gian hoàn thiện cài đặt. Làm lại đề đã biết đo khả năng nhớ và triển khai, không được đánh đồng với giải một đề mới.

**Tiêu chuẩn cuối:** bạn không chỉ nêu tên một cấu trúc dữ liệu. Bạn phải chỉ ra dữ liệu nào được giữ, bất biến nào bảo đảm đúng, giới hạn nào đã kiểm tra và điều gì buộc phương án phải thay đổi.

