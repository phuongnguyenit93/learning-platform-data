# Phân tích đánh đổi giữa tiền xử lý, cập nhật, truy vấn và bộ nhớ

Một cấu trúc trả truy vấn O(1) chưa chắc cho lời giải nhanh nhất. Nó có thể cần một bảng rất lớn, phải xây lại sau mỗi cập nhật hoặc chỉ đúng khi dữ liệu không thay đổi. Ngược lại, một cấu trúc có truy vấn O(log n) nhưng cập nhật rẻ có thể phù hợp hơn nhiều cho một chuỗi thao tác động.

Khi chọn lời giải trong lập trình thi đấu, cần tính toàn bộ công việc: đọc dữ liệu, tiền xử lý, các lần cập nhật, các lần hỏi, dựng kết quả và bộ nhớ cùng tồn tại. Loại truy vấn và những phép biến đổi được cho phép cũng quan trọng như số lượng thao tác; một cấu trúc nhanh cho tổng chưa chắc áp dụng được cho min, số giá trị phân biệt hoặc phần tử thứ k.

Bài này xây dựng một mô hình so sánh, áp dụng vào tổng đoạn và min đoạn, rồi trình bày cách gom một số cập nhật thành một bộ đệm trước khi xây lại dữ liệu nền. Các chương trình dùng C++17. Các con số về thao tác và bộ nhớ là ước lượng từ mô hình đã nêu, không phải báo cáo đo thời gian hoặc kết quả nộp mã lên hệ thống chấm.

## 1. Tính chi phí của cả chuỗi thao tác

Gọi:

```text
n = kích thước dữ liệu ban đầu.
U = số lần cập nhật.
Q = số lần truy vấn.
P(n) = chi phí tiền xử lý.
C_update(n) = chi phí một cập nhật theo cận đang xét.
C_query(n) = chi phí một truy vấn theo cận đang xét.
M(n) = bộ nhớ cần giữ.
```

Một mô hình đầu tiên là:

```text
Tổng thời gian
= chi phí đọc và xuất
  + P(n)
  + U*C_update(n)
  + Q*C_query(n).
```

Nếu các thao tác có chi phí khác nhau, phải cộng theo từng loại hoặc từng lần. Một query điểm không nên luôn bị tính như quét toàn mảng, còn một cập nhật gây xây lại toàn bộ cần được tính khác những cập nhật chỉ ghi vào bộ đệm.

### 1.1. Không bỏ khởi tạo vì chỉ quan tâm các thao tác sau đó

Fenwick có thể trả tổng tiền tố trong O(log n), nhưng vẫn cần đọc n giá trị và chuẩn bị cây. Sparse table trả min đoạn bằng O(1) phép lấy bảng sau khi chuẩn bị, nhưng bước xây có O(n log n) ô cần tính.

Nếu Q rất nhỏ, tiền xử lý có thể lớn hơn phần công việc nó thay thế. Nếu Q rất lớn và dữ liệu cố định, cùng khoản chuẩn bị ấy có thể được chia sẻ qua đủ nhiều query để đáng dùng.

### 1.2. Cận trên và số thao tác ước lượng không phải số giây

Viết `Q*log2(n)` giúp ước lượng số mức của một cây. Nó không tự bằng số phép cộng, số lệnh CPU hoặc số nano giây. Một mức Fenwick, một lần so sánh chuỗi và một lần cấp phát node có chi phí khác nhau.

Phân tích tiệm cận giúp loại những phương án không phù hợp ở dữ liệu lớn. Khi nhiều phương án đều có cận chấp nhận được, bố trí bộ nhớ, độ đơn giản, chi phí hằng số và cách hiện thực có thể ảnh hưởng lựa chọn cuối.

### 1.3. Giới hạn cộng dồn giữa nhiều bộ dữ liệu

Nếu có nhiều test, cần tính tổng công việc qua mọi bộ. Giới hạn n tối đa mỗi bộ khác với giới hạn tổng n. Một bước khởi tạo một mảng theo cận lớn nhất ở mỗi test có thể tốn nhiều hơn cấp phát hoặc làm mới đúng miền đang dùng.

Không bỏ chi phí xóa một bảng lớn chỉ vì chưa có cập nhật nào. Khởi tạo dữ liệu về 0, cấp các node của cây và sắp các giá trị để nén đều là công việc thật.

## 2. Loại thao tác quyết định những phương án hợp lệ

Trước khi so tốc độ, cần loại những cấu trúc không trả đúng bài toán.

### 2.1. Dữ liệu tĩnh hay động?

- Tĩnh: sau khi chuẩn bị, các phần tử không đổi giữa những câu hỏi.
- Động: có cập nhật làm những giá trị hoặc quan hệ thay đổi.
- Có phiên bản: cần giữ hoặc truy cập nhiều trạng thái khác nhau của dữ liệu.

Một bài chỉ có cập nhật lúc đầu rồi hỏi toàn bộ về cuối có thể xây dữ liệu sau khi áp dụng xong các cập nhật. Một bài cập nhật xen truy vấn phải phản ánh đúng trạng thái ở từng thời điểm.

Không đưa mọi cập nhật lên đầu chỉ vì muốn dùng bảng tĩnh, trừ khi chứng minh việc đổi thứ tự không làm thay đổi câu trả lời. Tổng cuối giống nhau không có nghĩa các query giữa chừng cũng giống nhau.

### 2.2. Tổng đoạn và min đoạn có cấu trúc khác nhau

Với tổng, có thể dùng:

```text
sum(l,r) = prefix[r+1] - prefix[l]
```

khi prefix lưu tổng tiền tố của một mảng cố định. Phép trừ loại đúng phần trước l.

Với min, không có phép trừ hai min tiền tố để khôi phục min đoạn. Hai tiền tố cùng min bằng 1 không cho biết đoạn giữa có min bằng 5 hay 100.

Segment tree cần một phép gộp có tính kết hợp để chia đoạn rồi gộp lại. Sparse table truy vấn O(1) bằng hai đoạn có thể chồng lấn thường cần thêm tính lũy đẳng, như min, max hoặc gcd. Tổng không lũy đẳng: cộng hai đoạn chồng lấn sẽ tính phần giao hai lần.

Cùng có thao tác “hỏi một đoạn” chưa đủ để các phương án thay thế nhau.

### 2.3. Online và offline

Nếu được đọc trước toàn bộ query, có thể sắp theo ngưỡng, xử lý theo một lượt quét hoặc đổi thứ tự theo một thuật toán offline có chứng minh. Nếu phải trả lời trước khi biết thao tác tiếp theo, những khả năng ấy không tự có.

Dù xử lý offline, kết quả vẫn phải tương ứng dữ liệu ở thời điểm và đoạn của câu hỏi gốc. Lưu chỉ số query để trả đúng thứ tự là một phần công việc, không chỉ một chi tiết in kết quả.

### 2.4. Giá trị, số lượng và đáp án cần dựng

Một bảng khả thi bằng bit không giữ số cách hoặc giá trị tối ưu. Một cây tổng không tự giữ phần tử có id nhỏ nhất khi nhiều giá trị trùng. Một bảng chỉ lưu hai hàng DP có thể trả giá trị nhưng không còn đủ dấu vết để dựng lời giải theo cách dùng toàn bảng.

Trước khi tối ưu bộ nhớ, chốt đầu ra cần có. Nếu đề yêu cầu in một đối tượng cụ thể, phải tính cả thông tin dựng lại hoặc một thuật toán khôi phục phù hợp.

## 3. Bảng so sánh cho những bài cụ thể

Các cận dưới đây là cho các cách hiện thực tiêu biểu và thao tác đã ghi. Không coi một cận là hợp đồng cho mọi biến thể có cùng tên cấu trúc.

| Phương án | Bài toán đang xét | Tiền xử lý | Cập nhật | Truy vấn | Bộ nhớ |
|---|---|---|---|---|---|
| Mảng trực tiếp | Gán điểm, tổng đoạn | O(n) để đọc/lưu | O(1) | O(độ dài đoạn) | O(n) |
| Tổng tiền tố | Tổng đoạn tĩnh | O(n) | Không có; nếu xây lại sau gán thì O(n) theo cách đơn giản | O(1) | O(n) |
| Fenwick | Cộng điểm, tổng đoạn | O(n) nếu xây tuyến tính | O(log n) | O(log n) | O(n) |
| Segment tree | Gán điểm, tổng hoặc min đoạn | O(n) | O(log n) | O(log n) | O(n) |
| Chia khối lưu tổng | Gán điểm, tổng đoạn | O(n) | O(1) | O(B+n/B) | O(n) |
| Sparse table min | Min đoạn tĩnh | O(n log n) | Không có trong giao diện tĩnh; xây lại toàn bảng tốn O(n log n) | O(1) | O(n log n) |
| Lazy segment tree tổng | Gán/cộng đoạn, tổng đoạn với tag đúng | O(n) | O(log n) | O(log n) | O(n) |

B trong dòng chia khối là độ dài khối. Chọn B cỡ sqrt(n) cho query cỡ O(sqrt(n)) ở mô hình tổng đơn giản ấy.

### 3.1. Cách xây khác nhau có thể đổi phần tiền xử lý

Fenwick thường được giới thiệu bằng cách gọi add cho từng phần tử, tốn O(n log n). Nhưng có thể truyền tổng từng ô lên cha một lần để xây O(n). Khi báo cận, dùng đúng cách chương trình thực hiện.

Segment tree xây từ các lá rồi gộp có O(n) node thực. Nếu thay bằng n lần gọi pointUpdate trên một cây ban đầu rỗng, phần xây có thể thành O(n log n), dù truy vấn và cập nhật về sau vẫn O(log n).

Không chỉ ghi tên cấu trúc rồi lấy cận tốt nhất của một hiện thực khác mà mã đang dùng chưa đạt.

### 3.2. O(n) bộ nhớ có thể khác nhau nhiều về byte

Một mảng n số 64 bit dùng khoảng 8n byte cho dữ liệu. Fenwick kèm mảng giữ giá trị hiện hành có khoảng hai mảng như vậy. Segment tree đệ quy lưu tổng thường cấp khoảng 4n ô 64 bit, rồi có thể còn mảng đầu vào.

Lazy có thể thêm nhiều mảng tag và cờ. Persistent tree có thể có hàng triệu node, mỗi node nhiều trường và có căn chỉnh. Cùng một ký hiệu O(n) hoặc O(U log n) không thay thế ước lượng byte ở giới hạn cụ thể.

## 4. Ba khối lượng thao tác cho cùng bài tổng đoạn

Giữ n bằng 200000. So các phương án trả đúng tổng động với gán điểm. Những con số bên dưới chỉ biểu thị lượng công việc theo cận, không phải kết quả đo thời gian.

### 4.1. Không cập nhật, rất nhiều query

Nếu U bằng 0, Q bằng 200000:

```text
Mảng trực tiếp: có thể tới n*Q = 40000000000 lần đọc phần tử.
Tổng tiền tố: O(n+Q).
Fenwick: O(n+Q log n).
```

Tổng tiền tố là một lựa chọn đơn giản phù hợp cho đúng bài tĩnh. Cấp thêm một cây hỗ trợ cập nhật không dùng tới có thể làm mã, bộ nhớ và chi phí query lớn hơn mà chưa phục vụ yêu cầu nào.

Nếu query là min thay vì tổng, không thay prefix sum bằng prefix min rồi tiếp tục dùng hiệu. Cần xét sparse table, segment tree hoặc một hướng phù hợp khác.

### 4.2. Rất ít cập nhật, rất nhiều query

Nếu U bằng 1, Q bằng 2000000, một cách xây lại prefix sau SET có cận:

```text
O(n + U*n + Q).
```

Theo các giá trị này, có khoảng 400000 đơn vị duyệt dữ liệu cho hai lượt xây và hai triệu query hằng số, bỏ qua các hệ số khác. Fenwick trả mỗi query bằng các lượt đi qua cây, có thêm hệ số log n.

Không vì có một cập nhật mà tự kết luận prefix không còn là phương án đáng xét. Nó vẫn có thể phù hợp nếu chấp nhận xây lại sau lần sửa hiếm hoi và tổng tài nguyên đủ theo đề.

Ngược lại, nếu U bằng 100000 và Q cũng lớn, xây lại n phần tử sau mỗi SET là một phần việc khổng lồ. Tỉ lệ thao tác thay đổi làm lựa chọn thay đổi.

### 4.3. Nhiều cập nhật nhưng chỉ hỏi rất ít

Nếu U bằng 200000, Q bằng 1 và câu hỏi có thể xuất hiện ở bất kỳ thời điểm nào đã cho:

```text
Mảng trực tiếp: O(n + U + Q*n).
Fenwick: O(n + (U+Q) log n).
```

Mảng gán điểm O(1) rồi quét một query có thể đã đủ đơn giản và nhanh theo mô hình. Nếu một query cuối hỏi toàn mảng, còn có thể duy trì một biến tổng toàn cục trong mỗi SET, trả query ấy O(1).

Nhưng một biến tổng toàn cục không trả được tổng của một đoạn tùy ý. Tận dụng dạng query thật có thể giảm công việc, miễn không làm mất một khả năng mà đề vẫn yêu cầu.

### 4.4. Phân bố độ dài đoạn

Q truy vấn chưa chắc mỗi truy vấn dài n. Với mảng trực tiếp, thời gian thực theo:

```text
O(n + U + tổng độ dài các đoạn được hỏi).
```

Nếu đề bảo đảm tổng độ dài nhỏ, quét trực tiếp có thể có cận đủ tốt. Nếu không có bảo đảm và có thể hỏi toàn mảng Q lần, phải xét trường hợp xấu nhất O(nQ).

Không dựa vào việc vài ví dụ mẫu chỉ hỏi những đoạn rất ngắn để bỏ qua đầu vào dài mà đề cho phép.
## 5. Một lựa chọn cân bằng: Fenwick cho gán điểm và tổng đoạn

Khi cả cập nhật lẫn query đều nhiều, Fenwick là một lựa chọn gọn cho tổng với cập nhật cộng điểm. Gán điểm được chuyển thành cộng phần chênh lệch, nên cần giữ giá trị hiện hành của từng vị trí.

### 5.1. Quy định bài minh họa

Đầu vào:

```text
n q
n giá trị ban đầu
q thao tác SET p x hoặc SUM l r
```

Mảng dùng chỉ số 0, đoạn SUM đóng `[l,r]`. SET thay a[p] thành x, không phải cộng x. Các biên luôn hợp lệ.

```text
1 <= n <= 200000
0 <= q <= 200000
|a[i]|, |x| <= 10^9
0 <= p < n; 0 <= l <= r < n.
```

Mỗi SUM in một tổng chính xác. Không có thay đổi kích thước mảng hoặc lưu phiên bản cũ.

### 5.2. C++17 với xây Fenwick tuyến tính

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class Fenwick {
    int n;
    vector<long long> bit;

public:
    explicit Fenwick(const vector<long long> &a)
        : n(int(a.size())), bit(n + 1, 0) {
        for (int i = 1; i <= n; ++i) bit[i] = a[i - 1];
        for (int i = 1; i <= n; ++i) {
            int parent = i + (i & -i);
            if (parent <= n) bit[parent] += bit[i];
        }
    }

    void add(int position, long long delta) {
        // Vi tri cong khai tu 0; chi so Fenwick noi bo tu 1.
        for (int i = position + 1; i <= n; i += i & -i) {
            bit[i] += delta;
        }
    }

    long long prefix(int length) const {
        // Tong a[0..length), voi 0 <= length <= n.
        long long sum = 0;
        for (int i = length; i > 0; i -= i & -i) sum += bit[i];
        return sum;
    }

    long long rangeSum(int left, int right) const {
        return prefix(right + 1) - prefix(left);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;
    Fenwick tree(a);

    for (int step = 0; step < q; ++step) {
        string type;
        cin >> type;
        if (type == "SET") {
            int position;
            long long value;
            cin >> position >> value;
            long long delta = value - a[position];
            a[position] = value;
            tree.add(position, delta);
        } else {
            // Dau vao bao dam thao tac con lai la SUM.
            int left, right;
            cin >> left >> right;
            cout << tree.rangeSum(left, right) << '\n';
        }
    }
}
```

### 5.3. Tại sao xây chỉ cần O(n)?

Ban đầu bit[i] giữ a[i - 1]. Duyệt i tăng và đưa tổng đã có ở i tới cha Fenwick của nó. Các đóng góp từ những chỉ số nhỏ đã được gộp trước khi i truyền lên, nên cuối cùng mỗi bit[i] là tổng đúng của đoạn mà ô ấy đại diện.

Mỗi i thực hiện tối đa một phép truyền lên cha trong bước build, không phải một vòng add riêng qua mọi tổ tiên. Vì vậy bước build O(n).

Cập nhật về sau dùng add và có O(log n) lần truyền, còn prefix có O(log n) lần lấy khối. Chương trình tốn `O(n+(U+Q)*(1+log n))` thời gian và O(n) bộ nhớ.

### 5.4. Chứng minh trạng thái sau SET

Giả sử Fenwick đang biểu diễn đúng mảng a hiện hành. SET p x tính delta bằng x trừ giá trị cũ, rồi cộng delta vào đúng vị trí trong Fenwick. Giá trị mới ở vị trí ấy thành x; các vị trí khác không đổi.

Sau đó mảng a cũng giữ x cho lần SET tiếp theo. Nếu quên sửa a[p], lần gán sau sẽ tính chênh lệch từ một giá trị đã cũ dù cây vừa cập nhật đúng lần trước.

SUM là hiệu hai tiền tố phủ đúng đoạn yêu cầu. Giá trị âm không làm công thức tổng sai; chương trình không tìm thứ k bằng một prefix cần tính đơn điệu.

### 5.5. Ví dụ

Đầu vào:

```text
5 6
2 -1 4 0 3
SUM 0 4
SET 1 5
SUM 0 2
SET 1 -2
SUM 1 4
SUM 3 3
```

Đầu ra cần có:

```text
8
11
5
0
```

Hai lần SET cùng vị trí cho delta lần lượt 6 và -7. Tổng đoạn `[1,4]` sau cùng là `-2+4+0+3 = 5`.

Với giới hạn trên, trị tuyệt đối tổng không vượt `n*10^9 = 2*10^14`, nên dùng long long. Chênh lệch hai giá trị có thể tới `2*10^9`; tính trên long long như mã giúp giữ đúng cả khi đổi giới hạn lên cao hơn một chút, nhưng vẫn phải suy cận lại nếu đề thay.

## 6. Gom cập nhật rồi xây lại: đổi truy vấn nhanh lấy cập nhật khấu hao

Có một điểm giữa “xây lại prefix sau mọi SET” và “luôn dùng cây”. Giữ một prefix của trạng thái nền, đồng thời lưu một số vị trí đã đổi kể từ lần xây nền gần nhất.

Khi bộ đệm đủ lớn, xây lại prefix theo toàn bộ mảng hiện hành rồi xóa bộ đệm. Các query nằm giữa hai lần xây trả lời từ prefix nền cộng những phần chênh lệch đang chờ.

### 6.1. Các dữ liệu cần giữ

```text
current[p] = giá trị thật hiện hành.
prefix = tổng tiền tố của mảng tại lần xây lại gần nhất.
delta[p] = current[p] trừ giá trị nền tại vị trí p.
touched = danh sách các vị trí đã có thay đổi kể từ lần xây.
listed[p] = p đã được đưa vào touched trong đợt hiện tại hay chưa.
```

Mỗi vị trí xuất hiện tối đa một lần trong touched. Nếu cùng p được SET nhiều lần, chỉ cộng các chênh lệch vào delta[p], không đưa thêm p vào danh sách.

delta có thể về 0 sau khi giá trị được gán trở lại nền. Có thể giữ vị trí ấy trong touched tới lần xây sau; phép cộng thêm 0 không làm sai. Việc xóa ngay khỏi danh sách cần dữ liệu phụ và chi phí riêng, không bắt buộc cho phiên bản đơn giản.

### 6.2. Gán điểm

SET p x:

```text
d = x - current[p].
Nếu d bằng 0: không cần thay đổi.
current[p] = x.
delta[p] += d.
Nếu p chưa listed: đưa p vào touched và đánh dấu.
```

Cộng d vào delta giữ đúng chênh lệch với **cùng một nền**, kể cả nhiều lần gán lại. Không đặt delta[p] bằng x: x là giá trị thật, không phải chênh lệch.

Nếu touched đạt ngưỡng K, xây prefix mới từ current, đặt delta và listed về 0 cho các vị trí touched, rồi làm rỗng danh sách.

### 6.3. Tổng đoạn

Đầu tiên lấy tổng nền:

```text
answer = prefix[r+1] - prefix[l].
```

Với mỗi p trong touched nằm trong `[l,r]`, cộng delta[p]. Các vị trí khác không có chênh lệch với nền, nên không cần xét.

Nếu cùng một vị trí xuất hiện hai lần trong touched mà mỗi lần lại cộng delta hiện hành đầy đủ, query sẽ cộng trùng. Mảng listed kiểm soát vấn đề ấy.

### 6.4. Thời gian khấu hao

Mỗi SET không gây xây lại có phần việc O(1). Một lần xây lại quét n phần tử và xóa trạng thái của tối đa K vị trí, tốn O(n+K).

Để chạm K vị trí kể từ lần xây trước, phải có ít nhất K cập nhật làm thay đổi giá trị. Với U lần SET tổng cộng, số lần xây do đầy bộ đệm không vượt `floor(U/K)`.

Nếu `1 <= K <= n`, cận toàn bộ là:

```text
O(n + U + (U/K)*n + Q*(K+1)).
```

Bỏ các phần thấp hơn khi phù hợp, có đánh đổi chính:

```text
U*n/K + Q*K.
```

K nhỏ: query chỉ kiểm tra ít delta, nhưng xây lại thường xuyên hơn. K lớn: ít xây lại, nhưng mỗi query quét nhiều vị trí chờ hơn.

### 6.5. Chọn K theo hỗn hợp thao tác

Nếu U và Q đều dương, cân bằng hai số hạng theo mô hình đơn giản cho K cỡ:

```text
sqrt(U*n/Q), sau đó chặn trong [1,n].
```

Đó là một lựa chọn định hướng, còn các hằng số và chi phí bộ nhớ có thể làm điểm phù hợp khác. Nếu không biết tỉ lệ, K cỡ sqrt(n) là lựa chọn cơ sở dễ phân tích, không tự là tối ưu cho mọi hỗn hợp.

Với U bằng 0, không cần bộ đệm: prefix tĩnh đủ. Với Q bằng 0, không cần xây prefix để trả câu hỏi chưa từng xuất hiện nếu đầu ra không cần gì khác; chỉ giữ mảng hoặc thậm chí xử lý theo yêu cầu thật của đề.

Một cập nhật riêng lẻ có thể tốn O(n) khi kích hoạt xây lại. Cận trên là cận tổng/khấu hao, không phải bảo đảm mỗi SET có độ trễ O(1). Nếu đề hoặc hệ thống yêu cầu một cận chặt cho từng thao tác, cần xét điểm này riêng.

## 7. C++17: tổng đoạn với bộ đệm các vị trí thay đổi

Chương trình này dùng đúng quy định đầu vào và đầu ra của chương trình Fenwick, nhưng chọn cơ chế bộ đệm với K gần sqrt(n). Nó là một lời giải thay thế để đánh giá đánh đổi, không phải một lớp cộng thêm vào Fenwick.

```cpp
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using namespace std;

class BufferedSum {
    int n;
    int limit;
    vector<long long> current;
    vector<long long> prefix;
    vector<long long> delta;
    vector<char> listed;
    vector<int> touched;

    void rebuild() {
        prefix[0] = 0;
        for (int i = 0; i < n; ++i) {
            prefix[i + 1] = prefix[i] + current[i];
        }
        for (int position : touched) {
            delta[position] = 0;
            listed[position] = false;
        }
        touched.clear();
    }

public:
    BufferedSum(vector<long long> initial, int bufferLimit)
        : n(int(initial.size())),
          limit(max(1, min(n, bufferLimit))),
          current(move(initial)), prefix(n + 1, 0),
          delta(n, 0), listed(n, false) {
        // Tien dieu kien: n >= 1.
        rebuild();
    }

    void pointSet(int position, long long value) {
        long long difference = value - current[position];
        if (difference == 0) return;

        current[position] = value;
        delta[position] += difference;
        if (!listed[position]) {
            listed[position] = true;
            touched.push_back(position);
        }
        if (int(touched.size()) >= limit) rebuild();
    }

    long long rangeSum(int left, int right) const {
        long long answer = prefix[right + 1] - prefix[left];
        for (int position : touched) {
            if (left <= position && position <= right) {
                answer += delta[position];
            }
        }
        return answer;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    int threshold = max(1, int(sqrt(n)));
    BufferedSum data(move(a), threshold);

    for (int step = 0; step < q; ++step) {
        string type;
        cin >> type;
        if (type == "SET") {
            int position;
            long long value;
            cin >> position >> value;
            data.pointSet(position, value);
        } else {
            int left, right;
            cin >> left >> right;
            cout << data.rangeSum(left, right) << '\n';
        }
    }
}
```

### 7.1. Chứng minh trạng thái và xây lại

Ngay sau rebuild, prefix biểu diễn current, mọi delta bằng 0 và touched rỗng. Bất biến chênh lệch đúng.

SET tăng current và delta ở cùng vị trí bởi cùng difference, nên delta vẫn là current trừ nền. listed bảo đảm chỉ có một bản của vị trí trong danh sách cần cộng.

Query lấy tổng nền rồi cộng đúng chênh lệch của mọi vị trí được hỏi. Những phần không nằm trong touched không đổi so với nền. Vì thế tổng trả đúng mảng hiện hành.

Khi xây lại, chỉ thay nền biểu diễn bằng current rồi đặt chênh lệch về 0. Mảng logic không đổi, nên mọi query trước và sau rebuild trên cùng dữ liệu phải có cùng kết quả.

### 7.2. Cận bộ nhớ và giá trị

Giữ current, prefix và delta cần ba mảng số tuyến tính, cộng listed và touched. Bộ nhớ O(n), với hệ số có thể lớn hơn một Fenwick đơn cộng mảng hiện hành.

Theo miền gán trong bài, mỗi giá trị nền và current có trị tuyệt đối không quá `10^9`. delta là hiệu của chúng nên có trị tuyệt đối không quá `2*10^9`, dù cùng vị trí bị SET nhiều lần: các chênh lệch trung gian cộng lại theo dạng khử liên tiếp, không làm delta tăng vô hạn.

Prefix và tổng query dùng long long. Trong khi cộng các delta vào một tổng nền, cần xét cả cận trung gian; theo n không quá 200000 và mỗi delta không quá `2*10^9`, chúng vẫn nằm an toàn trong long long ở giới hạn này.

### 7.3. Trường hợp cùng một vị trí đổi nhiều lần

Với nền `[2,-1,4,0,3]`, giả sử chưa tới ngưỡng xây lại:

```text
SET 1 5:  current[1] = 5, delta[1] = 6.
SET 1 -2: current[1] = -2, delta[1] = -1.
SET 1 -1: current[1] = -1, delta[1] = 0.
```

touched chỉ có một vị trí 1. Query cộng delta hiện hành một lần. Lưu mỗi lệnh thành một bản vị trí rồi cộng cùng delta cuối ba lần sẽ sai.

Một bộ đệm khác có thể lưu từng delta của từng thao tác rồi cộng mọi bản thao tác, vì đó là một bất biến khác. Nhưng khi làm vậy bộ đệm đầy theo số thao tác, không theo số vị trí khác nhau, và query phải cộng các delta riêng của từng bản. Không trộn hai thiết kế.
## 8. Đổi tiền xử lý và bộ nhớ lấy truy vấn O(1): min đoạn tĩnh

Sparse table là một ví dụ rõ về việc query rất nhanh nhờ chuẩn bị nhiều thông tin trùng nhau.

Với min đoạn tĩnh, lưu:

```text
table[k][i] = min của đoạn bắt đầu tại i, dài 2^k.
```

Mức 0 là từng phần tử. Mức tiếp theo ghép hai nửa liền nhau:

```text
table[k][i]
= min(table[k-1][i], table[k-1][i + 2^(k-1)]).
```

Có O(log n) mức và O(n) ô mỗi mức theo cận, nên xây và lưu O(n log n).

### 8.1. Vì sao truy vấn chỉ đọc hai ô?

Với đoạn đóng `[l,r]`, gọi len bằng r-l+1, k bằng floor(log2(len)). Hai đoạn dài `2^k`:

```text
Đoạn đầu: bắt đầu tại l.
Đoạn cuối: kết thúc tại r, bắt đầu tại r-2^k+1.
```

Hợp của chúng phủ cả query và không đi ra ngoài. Chúng có thể chồng lấn, nhưng min của một phần được xét hai lần vẫn bằng min của nó, nên:

```text
answer = min(table[k][l], table[k][r-2^k+1]).
```

Nếu k được lấy O(1) bằng một bảng log đã chuẩn bị hoặc một thao tác bit có hợp đồng đúng cho len dương, query chỉ có số thao tác hằng số.

Bảng log nguyên từ 1 đến n cũng cần O(n) chuẩn bị và bộ nhớ nếu chọn cách ấy. Không coi phần lấy log là tự miễn phí trong mọi môi trường hoặc dùng log số thực mà chưa xét độ chính xác ở lũy thừa của 2.

### 8.2. Không chuyển công thức chồng lấn sang tổng

Với `[1,2,3]`, hai đoạn dài 2 ở hai đầu có tổng 3 và 5. Cộng chúng được 8, trong khi tổng toàn đoạn là 6, vì phần tử 2 bị tính hai lần.

Min, max, gcd có tính lũy đẳng nên phép chồng lấn phù hợp. Tổng không có tính ấy; có thể chia query thành các đoạn không giao nhau trong O(log n) với sparse table thường, nhưng prefix sum tĩnh đã cho tổng O(1) với O(n) bộ nhớ.

Cũng có các cấu trúc bảng tĩnh khác cho phép gộp kết hợp và truy vấn nhanh theo một cách chia khác. Muốn dùng, cần đúng thuật toán và cận của nó, không chỉ thay min thành cộng trong công thức hai khối chồng lấn.

### 8.3. Bộ nhớ ở giới hạn n cụ thể

Với n bằng 200000, mức k từ 0 đến 17, tổng 18 mức. Nếu cấp một hình chữ nhật 18*n ô:

```text
3600000 ô.
Nếu mỗi ô 32 bit: 14400000 byte, khoảng 13.7 MiB.
Nếu mỗi ô 64 bit: 28800000 byte, khoảng 27.5 MiB.
```

Nếu chỉ lưu các đoạn đầy đủ nằm trong mảng, số ô là:

```text
Tổng (n-2^k+1), k từ 0 đến 17
= 3337875 ô.
```

Cộng thêm dữ liệu đầu vào còn giữ, bảng log và quản lý container. Khi n bằng một triệu, 20 mức với ô 64 bit theo hình chữ nhật đã cần khoảng 160 triệu byte chỉ cho dữ liệu bảng. Giới hạn bộ nhớ có thể quyết định phương án trước khi xét tốc độ query.

### 8.4. Cập nhật phá những dữ liệu đã tổng hợp

Một giá trị a[p] tham gia nhiều đoạn đã lưu. Sửa riêng table[0][p] không tự sửa các mức trên, nên query về sau có thể đọc dữ liệu cũ.

Giao diện sparse table tĩnh thường không cung cấp cập nhật. Một cách đúng là xây lại bảng sau mỗi lần sửa, nhưng tốn O(n log n) cho lần xây theo cách chuẩn. Có thể phân tích một cách cập nhật đặc biệt cho các ô bị ảnh hưởng, nhưng đó là một cài đặt và cận khác cần được nêu rõ.

Nếu U đủ nhiều, segment tree min O(log n) mỗi cập nhật và query thường là lựa chọn phù hợp hơn về tổng chi phí, dù query riêng của nó không còn O(1).

## 9. Xử lý offline: chia sẻ tiền xử lý qua các query

Một cách tiết kiệm là đổi thứ tự xử lý để nhiều query dùng chung trạng thái đang xây, thay vì giữ một cấu trúc rất lớn cho mọi khả năng.

### 9.1. Ví dụ số giá trị phân biệt trong đoạn của dãy tĩnh

Sắp các query `[l,r]` theo r tăng. Quét vị trí i từ trái sang phải, duy trì trong Fenwick một dấu 1 ở **vị trí xuất hiện cuối cùng** của mỗi giá trị trong tiền tố đã quét:

```text
Nếu a[i] đã xuất hiện ở p: bỏ dấu 1 tại p.
Đặt dấu 1 tại i.
Cập nhật vị trí xuất hiện cuối của a[i] thành i.
```

Khi đã quét tới r, số dấu 1 trong `[l,r]` bằng số giá trị phân biệt của đoạn: một giá trị có xuất hiện trong đoạn khi và chỉ khi lần xuất hiện cuối của nó trong tiền tố r nằm trong đoạn ấy.

Mỗi query có một tổng Fenwick; mỗi vị trí tạo tối đa hai cập nhật. Phải cộng chi phí sắp query, ánh xạ giá trị hoặc bảng last và lưu kết quả về id gốc. Với cách sắp và nén thông dụng, tổng có cận cỡ `O((n+Q) log(n+Q+1))`, bộ nhớ O(n+Q).

Không cộng số distinct của các khối đơn giản vì một giá trị có thể xuất hiện ở nhiều khối. Offline thay đổi cách tổ chức thống kê, không chỉ làm cùng một phép gộp sai chạy nhanh hơn.

### 9.2. Đọc trước query đổi cả tài nguyên lẫn quyền xử lý

Lời giải ấy cần giữ query để sắp và trả đầu ra đúng thứ tự. Nếu Q rất lớn, bộ nhớ của các bản ghi query và answer là một khoản đáng kể.

Nếu bài bắt buộc trả online với những query chưa biết trước, không tự sắp được. Có thể cần cấu trúc persistent, cấu trúc nhiều chiều hoặc một cách khác theo mục tiêu; mỗi cách có giá tiền xử lý và bộ nhớ riêng.

Offline có thể đổi việc giữ nhiều trạng thái thành một lượt quét, nhưng không phải lúc nào cũng giảm mọi nguồn tài nguyên. Đọc trước toàn bộ thay vì xử lý từng dòng cũng là một đánh đổi bộ nhớ.

### 9.3. Parallel binary search vẫn cần nhiều vòng chuẩn bị

Nếu nhiều query tìm một thời điểm đầu tiên thỏa điều kiện đơn điệu, có thể gom midpoint rồi quét lịch cập nhật dùng chung trong mỗi vòng.

Nó tiết kiệm việc dựng lại riêng cho từng query, nhưng một DSU hoặc Fenwick thường phải được làm mới và quét lại qua O(log m) vòng, với m là số thời điểm. Tổng công việc không chỉ là một lượt O(m).

Ví dụ DSU chỉ thêm cạnh có một lượt quét rẻ, nhưng nếu mỗi vòng khởi tạo n đỉnh, phải nhân cả O(n) ấy theo số vòng. Nếu mỗi check quét một danh sách dài, phần riêng cũng nhân số lần check.

Tên “parallel” không đồng nghĩa thời gian được chia cho số lõi. Đánh giá theo số thao tác tuần tự và phần việc thực sự được chia sẻ.

### 9.4. Mo và chi phí chuyển cửa sổ

Với query trên mảng tĩnh, Mo sắp lại chúng để giảm số lần thêm hoặc bỏ phần tử ở hai đầu một cửa sổ. Nếu mỗi thao tác thêm/bỏ O(1), một cận phổ biến với chia khối độ dài B là:

```text
O(Q*B + n^2/B), cộng chi phí sắp query.
```

Khi Q có cùng bậc n và B cỡ sqrt(n), phần dịch chuyển có cỡ n*sqrt(n). Các cận chi tiết phụ thuộc thứ tự sắp và miền query; mỗi lần thêm/bỏ đắt hơn hằng số còn phải nhân chi phí ấy.

Không so “Mo dùng căn” với “cây dùng log” mà bỏ loại thống kê. Một thống kê có thể rất dễ thêm/bỏ nhưng không có phép gộp node nhỏ gọn; khi ấy Mo cung cấp một khả năng mà cây đơn giản chưa đáp ứng.

Ngược lại, nếu bài tổng đoạn đã có prefix O(1), Mo thêm nhiều công việc không cần thiết. Lựa chọn phải bắt đầu từ phép toán của bài, rồi mới tới cận.

## 10. Lưu phiên bản: đổi bộ nhớ lấy quyền truy cập lịch sử

Nếu cần hỏi nhiều trạng thái cũ, một cây thường chỉ giữ bản hiện tại là chưa đủ. Sao chép toàn mảng mỗi lần cập nhật cần O(n) dữ liệu cho mỗi bản.

Persistent segment tree với cập nhật điểm tạo bản sao trên đường gốc tới lá, chia sẻ các nhánh còn nguyên. Nếu có U cập nhật và mỗi node giữ số trường hằng số:

```text
Build ban đầu O(n).
Mỗi cập nhật tạo O(log n) node.
Truy vấn một đoạn ở một phiên bản O(log n).
Tổng bộ nhớ node O(n+U log n), cộng bảng gốc phiên bản.
```

Cận này giả định đúng path copying và không sửa node cũ. Một thao tác cập nhật đoạn có lazy cần thiết kế riêng, không lấy nguyên số node của cập nhật điểm để báo cho mọi trường hợp.

### 10.1. Ước lượng byte của một lịch sử lớn

Với n bằng 200000, U bằng 200000, một cây build đầy đủ cần khoảng 400000 node kể cả một ô dự trữ. Mỗi cập nhật điểm có thể tạo tới 19 node theo độ sâu tối đa, nên cận khoảng 4200000 node.

Nếu Node có tổng 64 bit và hai chỉ số con 32 bit, thường có kích thước 16 byte trên môi trường thông dụng. Riêng kho node khoảng 67.2 triệu byte, chưa tính roots, mảng đầu vào và quản lý vùng cấp phát.

Bảng 200001 gốc 32 bit chỉ khoảng 0.8 triệu byte. Nếu chỉ nhìn số gốc mà bỏ node trên các đường sao chép, ước lượng sẽ thiếu phần chính của bộ nhớ.

### 10.2. Rollback giữ lịch sử theo một cách khác

Nếu đọc trước được cây phiên bản hoặc cây thời gian và chỉ cần một trạng thái đang duyệt, rollback có thể ghi các thay đổi rồi phục hồi khi rời nhánh. Nó không cung cấp truy cập tùy ý một phiên bản cũ chỉ bằng một số checkpoint sau khi lịch sử ấy đã bị bỏ.

Với DSU rollback phổ biến, không nén đường đi và dùng cân bằng; find có cận log thay cho alpha của DSU thường. Nếu áp dụng nhiều cạnh trên cây thời gian, tổng số bản ghi cạnh phân phối có thể O(K log q), với K khoảng tồn tại.

Cần cộng dữ liệu tổ chức offline và chi phí mọi lần áp dụng cạnh ở các node. Độ dài lịch sử DSU đang sống nhỏ không có nghĩa toàn lời giải chỉ O(n) bộ nhớ.

### 10.3. Không dùng lịch sử nếu một lượt theo thứ tự đã đủ

Nếu các query chỉ cần trạng thái ở những thời điểm tăng và được phép sắp chúng, có thể quét một cây thường tới từng thời điểm, trả query rồi tiếp tục. Khi đúng mô hình, cách ấy có thể không cần giữ mọi phiên bản.

Nếu query cần đồng thời nhiều phiên bản hoặc cấu trúc không thuận cho một lượt chỉ tiến, persistence có thể có giá trị rõ hơn. So quyền truy cập cần có và bộ nhớ phải trả, không chỉ thấy một từ “phiên bản” rồi chọn mặc định cấu trúc lớn nhất.

## 11. Bộ nhớ: tính những gì cùng tồn tại

### 11.1. Dữ liệu chính, bản sao và dung lượng dự trữ

Một chương trình có thể giữ cùng lúc:

```text
Mảng đầu vào.
Mảng giá trị hiện hành trong lớp cấu trúc.
Cây hoặc bảng tiền xử lý.
Danh sách query đã đọc trước.
Đáp án chờ in.
Bộ đệm hoặc dữ liệu tạm khi sắp, xây lại.
```

Chỉ báo bộ nhớ của lớp dữ liệu mà bỏ những vector trong main có thể thiếu một hoặc nhiều bản mảng. Truyền một vector bằng giá trị còn có thể tạo bản sao; chuyển quyền sở hữu có thể tránh bản sao nếu chương trình không cần dùng dữ liệu cũ nữa.

Với vector, capacity có thể lớn hơn size. Reserve theo một cận quá rộng giữ dung lượng ngay cả khi số node thật ít. Trong lúc tăng dung lượng hoặc xây một cấu trúc mới cạnh cấu trúc cũ, bộ nhớ đỉnh có thể lớn hơn lượng dữ liệu cuối cùng.

### 11.2. Mảng liên tục và cấu trúc nhiều node

Một mảng chứa một triệu int không có cùng bộ nhớ và đặc tính truy cập với một triệu node cây có con trỏ, dữ liệu và phần quản lý cấp phát.

Mỗi node có thể cần căn chỉnh hoặc nhiều trường hơn giá trị thống kê mà đề hỏi. Một vector các vector còn có phần quản lý cho mỗi vector con, kể cả vector rỗng. Không tính bộ nhớ chỉ bằng số giá trị cuối cùng có ý nghĩa toán học.

Mảng liên tục thường thuận cho truy cập tuần tự và bộ nhớ đệm, nhưng đó không phải bằng chứng mọi mảng sẽ nhanh hơn mọi cây cho mọi thao tác. Một cây có cận log có thể tránh quét một miền rất lớn mà mảng trực tiếp vẫn phải trả.

### 11.3. Nén tọa độ giữ thứ tự, không giữ khoảng cách

Nếu các giá trị truy vấn theo thứ tự nằm trong một tập đã biết, nén tọa độ có thể giảm miền từ các số cỡ `10^12` xuống số giá trị phân biệt M.

Nó phù hợp cho tần suất theo giá trị và phép tìm thứ k. Nếu bài cần độ dài hình học của một khoảng, khoảng cách giữa hai hạng kề nhau không tự bằng 1; phải giữ tọa độ gốc để tính chênh lệch.

Đọc trước để nén có thể cần lưu nhiều lệnh. Nếu dữ liệu tương tác chưa biết tương lai, không tự cấp một Fenwick nén theo các giá trị chưa xuất hiện bằng cách bỏ qua những lần chèn mới.

### 11.4. Bitset giảm byte nhưng vẫn có chi phí quét

Một triệu cờ đóng gói bit cần ít dữ liệu hơn một triệu ô int hoặc char, nhưng OR hay dịch một bitset dài thường phải xử lý nhiều từ máy. Không báo mọi phép bitset là O(1) nếu độ rộng của nó tăng theo n.

Nếu DP chỉ lưu khả thi, một phép dịch/OR có thể thay nhiều cập nhật cờ. Nếu query cần tổng trọng số hoặc số cách, một bit không chứa cùng thông tin; đổi sang bitset không phải một phép nén bảo toàn đầu ra tự động.

Bộ nhớ giảm có thể cải thiện truy cập bộ nhớ và làm bảng vừa giới hạn, nhưng cần chứng minh phép xử lý đóng gói trả đúng loại dữ liệu mà bài cần.
## 12. Đánh giá một bước tiền xử lý có đáng dùng không

Giả sử một thông tin được dùng T lần trong các chuyển hoặc query. Tính trực tiếp mỗi lần tốn C, còn chuẩn bị trước tốn P và tra bảng tốn D:

```text
Trước: khoảng T*C.
Sau: khoảng P + T*D.
```

Nếu C lớn hơn D, điểm cân bằng theo mô hình số lượng là khi phần tiết kiệm `T*(C-D)` đủ trả P. Nếu C không lớn hơn D, tiền xử lý không có lợi từ riêng phần so sánh ấy, dù có thể phục vụ một yêu cầu khác.

Cần dùng những đại lượng cùng mô hình khi ước lượng. Không lấy số phép cộng của một phương án trừ trực tiếp số lần cấp phát của phương án khác rồi xem đó là một lượng thời gian đo được.

### 12.1. Tổng tiền tố trong DP: có thể giảm bậc hoặc chỉ giảm một phần

Một DP chia dãy thành k đoạn có O(kn^2) lần thử điểm chia. Nếu mỗi lần cost(l,r) lại quét O(n) phần tử để tính tổng, phần đó có thể tới O(kn^3). Prefix chuẩn bị O(n), mỗi cost O(1), giúp tổng về O(kn^2) cho công thức ấy.

Một DP khác có O(n^2) trạng thái đoạn, mỗi trạng thái thử O(n) điểm chia và tính C(l,r) một lần bằng quét. Cả phần thử chia lẫn phần tính C có thể cùng O(n^3). Thay C bằng O(1) chỉ bỏ một phần bậc ba; phần thử chia vẫn O(n^3).

Lợi ích tiền xử lý phải được tính tại nơi thông tin thật sự được dùng trong mã. Không kết luận “prefix giảm một vòng nên lời giải còn bậc hai” mà chưa đếm phần còn lại.

### 12.2. Chuẩn bị hết mọi khả năng có thể lãng phí

Một bảng tương thích K*K giữa các trạng thái có thể tiết kiệm phép kiểm tra ở nhiều lớp. Nhưng nếu chỉ có vài trạng thái thực sự xuất hiện, chuẩn bị mọi cặp có thể làm nhiều việc không bao giờ dùng.

Ngược lại, một phép kiểm tra tương thích đắt được lặp hàng nghìn lớp có thể đáng chuẩn bị. Có thể lưu danh sách các chuyển hợp lệ thay cho ma trận dày, nhưng cần tính số cạnh chuyển E và phần quản lý danh sách.

Bảng toàn bộ cặp, cấu trúc thưa và kiểm tra theo nhu cầu là ba đánh đổi khác nhau về thời gian chuẩn bị, thời gian truy cập và bộ nhớ. Không có một đáp án chung chỉ từ tên “tiền xử lý”.

### 12.3. Dữ liệu thay đổi thì bảng đã chuẩn bị có còn đúng không?

Prefix thuộc một mảng cụ thể. Sparse table thuộc các giá trị tại thời điểm xây. Bảng chuyển automaton thuộc tập mẫu và bảng chữ cái đang xét. Thay dữ liệu nền có thể làm một phần hoặc toàn bộ bảng hết hiệu lực.

Nếu chương trình dùng lại bảng giữa các cập nhật hoặc nhiều test, cần chứng minh những thông tin quyết định bảng không đổi hoặc đã được cập nhật đủ. Một bảng xây rất nhanh nhưng trả dữ liệu cũ không phải một tối ưu hợp lệ.

Bộ đệm trong bài tổng giải vấn đề này bằng cách định nghĩa prefix chỉ là **nền**, rồi lưu mọi chênh lệch để query phục hồi giá trị hiện hành. Nó không giả định prefix cũ tự biến thành prefix mới.

## 13. Đo hiệu năng và kiểm thử phải cùng một nhiệm vụ

### 13.1. Kiểm tra tính đúng trước khi so thời gian

Hai bản cần trả cùng câu hỏi, cùng quy tắc chỉ số, cùng ý nghĩa SET và cùng cách xử lý phần tử trùng. Không so một bản cộng điểm với một bản gán điểm rồi xem chúng là hai hiện thực tương đương.

Cùng đầu vào, dùng mảng trực tiếp trên dữ liệu nhỏ để đối chiếu cả Fenwick lẫn bộ đệm. Sau khi xác nhận đúng ở những ca phân biệt, mới đánh giá tài nguyên ở giới hạn.

Một chương trình nhanh vì bỏ bớt cập nhật, không trả đủ query hoặc dùng bảng đã cũ không phải một lời giải tối ưu hơn.

### 13.2. Đo cả giai đoạn đầu và chi phí theo thao tác

Nếu tự đo trong môi trường bài, có thể tách:

```text
Đọc và lưu dữ liệu.
Chuẩn bị cấu trúc.
Thực hiện cập nhật và query.
Xây lại hoặc cấp thêm node trong quá trình.
Xuất kết quả.
Tổng thời gian và bộ nhớ đỉnh.
```

Cần có tổng cuối để biết lời giải đáp ứng giới hạn. Một query sau chuẩn bị có thể rất nhanh trong khi bảng chuẩn bị đã chiếm phần lớn thời gian hoặc bộ nhớ.

Với bộ đệm, ghi cả tổng số lần rebuild. Nếu chỉ đo một chuỗi chưa từng chạm ngưỡng, số liệu không phản ánh cận có xây lại. Với persistent tree, không chỉ đo thời gian query sau khi kho node đã được tạo ngoài phần thời gian đang quan sát.

### 13.3. Các họ dữ liệu nên thử

| Họ thao tác | Phần đánh đổi được quan sát |
|---|---|
| Không cập nhật, nhiều query | Lợi ích bảng tĩnh và giá chuẩn bị |
| Cập nhật nhiều, query rất ít | Có cần trả chi phí log cho mọi update không? |
| Cập nhật và query cân bằng | Cận cấu trúc động |
| Nhiều SET liên tiếp cùng vị trí | Gom vị trí trong bộ đệm, giữ giá trị cũ của SET |
| SET trên nhiều vị trí khác nhau | Tần suất chạm ngưỡng và rebuild |
| Query toàn mảng | Trường hợp xấu cho quét trực tiếp |
| Query một điểm hoặc đoạn rất ngắn | Độ dài đoạn có làm cấu trúc đơn giản đủ tốt? |
| Nhiều phiên bản hoặc query offline | Chi phí lưu lệnh, gốc, node và đầu ra |

Nếu điều chỉnh K hoặc kích thước khối, so cùng một lịch thao tác giữa các bản. Một K tốt cho một hỗn hợp cụ thể chưa chắc phù hợp mọi hỗn hợp mà đề cho phép.

Các số đo rất ngắn có thể dao động do môi trường chạy; nếu đo, nên có nhiều lần hoặc nhiều bộ cùng loại và quan sát độ ổn định. Không suy một hệ số tăng tốc cố định cho mọi n, Q, U từ một lần thử duy nhất.

Bài này không đưa số giây hoặc số mili giây thực nghiệm. Những phép so ở trên là dựa trên mô hình chi phí và cận đã nêu.

## 14. Bộ kiểm thử cho hai chương trình tổng

### 14.1. Mảng trực tiếp làm đối chiếu

Giữ vector expected. SET thay đúng một vị trí bằng x. SUM cộng các phần tử từ l đến r.

Với n rất nhỏ, sau mỗi SET có thể hỏi mọi đoạn để so với mỗi cấu trúc. Như vậy một sai lệch trong dữ liệu tổng hợp sẽ bị nhận ra trước khi query đầu vào tình cờ chạm đúng vùng sai.

Không dùng hai cấu trúc tối ưu như hai nguồn sự thật duy nhất. Chúng có thể cùng nhầm chỉ số hoặc cùng coi SET là ADD nếu được viết theo cùng một mô hình sai. Mảng trực tiếp theo định nghĩa là một đối chiếu riêng.

### 14.2. Các ca cơ sở

| Dữ liệu hoặc thao tác | Kết quả cần có | Lỗi được nhấn mạnh |
|---|---|---|
| n bằng 1, a[0] bằng -3; SUM 0 0 | -3 | Một phần tử và số âm |
| SET 0 0 rồi SUM 0 0 | 0 | Giá trị 0 không phải chưa cập nhật |
| SET một vị trí về đúng giá trị hiện hành | Mọi tổng không đổi | Không tạo delta giả |
| q bằng 0 | Không có đầu ra | Chỉ chuẩn bị dữ liệu |
| SUM ở hai biên 0 và n-1 | Tổng đúng phần tử thật | Đổi hệ chỉ số Fenwick đúng một lần |
| Nhiều giá trị `10^9` cùng dấu | Tổng có thể vượt int 32 bit | Kiểu số cho cả cấu trúc và phép cộng |

### 14.3. Chạm ngưỡng bộ đệm với cùng vị trí và nhiều vị trí

Để kiểm tra riêng, có thể khởi tạo lớp BufferedSum với K bằng 2 trên mảng nền `[2,-1,4,0,3]`:

| Thao tác | Giá trị thật cần có | Điều cần kiểm tra |
|---|---|---|
| SET 1 5 | `[2,5,4,0,3]` | delta[1] bằng 6 |
| SET 1 -2 | `[2,-2,4,0,3]` | delta[1] bằng -1, không thêm vị trí lần hai |
| SET 1 -1 | `[2,-1,4,0,3]` | delta[1] về 0, có thể vẫn giữ touched |
| SET 4 10 | `[2,-1,4,0,10]` | Vị trí khác làm chạm K và rebuild |
| SUM 1 4 | 13 | Nền mới đã gồm cả SET cuối |
| SET 4 -3 | `[2,-1,4,0,-3]` | Delta tính từ nền mới, không từ đầu vào gốc |
| SUM 0 4 | 2 | Tổng sau rebuild và cập nhật tiếp |

Ngay sau rebuild, touched rỗng và mọi delta của các vị trí trước đó bằng 0. Không để một delta cũ bị cộng lại vào prefix đã chứa chính thay đổi ấy.

Thử thêm K bằng 1 và K bằng n trên dữ liệu nhỏ. Chúng có cận hiệu năng khác nhau nhưng vẫn phải trả cùng giá trị. K bằng 1 làm mỗi SET có thay đổi lập tức rebuild; K bằng n có thể giữ nhiều vị trí chờ giữa các query.

### 14.4. Các đẳng thức tổng để tạo thêm phép kiểm tra

Theo kiểu số không tràn:

```text
SUM(l,r) = SUM(l,m) + SUM(m+1,r), với l <= m < r.
SET p x rồi SET p y có trạng thái cuối giống SET p y
nếu không có thao tác khác phụ thuộc trạng thái giữa hai lần gán.
Hai SET ở hai vị trí khác nhau có thể đổi thứ tự
mà không đổi mảng cuối.
```

Câu về trạng thái cuối không cho phép xóa query nằm giữa hai SET. Nếu một SUM hỏi trước khi SET thứ hai, nó phải nhìn thấy giá trị x chứ không phải y của tương lai.

Hoán vị mảng có thể làm tổng của một đoạn cố định đổi, nên không dùng nó làm một bất biến cho query theo vị trí. Với query toàn mảng, tổng không đổi sau hoán vị, nhưng đó là một trường hợp hẹp hơn.

### 14.5. Xác nhận cận bộ đệm

Đếm số lần rebuild trên dữ liệu nhỏ. Nếu mỗi lần chỉ kích hoạt khi có ít nhất K vị trí trong touched, số lần do đầy bộ đệm không vượt U/K.

Nếu mã dựng lại sau mọi SET mà vẫn báo cận U*n/K, thực tế chưa hiện thực được cơ chế gom. Nếu giữ nhiều bản của cùng vị trí trong touched, có thể vừa làm query sai vừa khiến ngưỡng chạm theo một nghĩa khác với phân tích.

Các kiểm tra đếm thao tác không thay kết quả thời gian đo, nhưng xác nhận chương trình có tuân mô hình đã dùng để suy cận hay không.

## 15. Quy trình lựa chọn lời giải theo ràng buộc

### Bước 1: Liệt kê khả năng bắt buộc

Tổng hay min, tĩnh hay động, gán hay cộng, điểm hay đoạn, online hay offline, có phiên bản hoặc cần dựng kết quả không? Chỉ so hiệu năng giữa những phương án thật sự đáp ứng đủ yêu cầu.

### Bước 2: Viết cận toàn chuỗi

Dùng n, U, Q và những tham số có ý nghĩa như độ dài đoạn, số giá trị phân biệt M, ngưỡng bộ đệm K. Ghi riêng tiền xử lý và khởi tạo lại giữa nhiều vòng hoặc nhiều test.

Một cận tốt hơn cho query có thể không đủ trả chi phí update lớn hơn. Cần thay các giới hạn của đề vào toàn công thức để tìm phần chi phối.

### Bước 3: Tính bộ nhớ theo số ô và kiểu

Đếm tất cả bảng, mảng, node, query và answer cùng tồn tại. Dùng MiB hay MB nhất quán khi so giới hạn; `1 MiB = 1048576 byte`, khác một triệu byte.

Nếu gần giới hạn, xem sizeof của struct và capacity của container trong môi trường thực. Không chọn int cho tổng vượt miền chỉ để vừa một bảng vốn đã quá lớn.

### Bước 4: Xét trường hợp xấu mà đề cho phép

Nhiều query toàn mảng, nhiều cập nhật khác vị trí, giá trị lớn cùng dấu, số phiên bản tối đa và dữ liệu không chia nhỏ thuận lợi. Không suy từ phân bố ví dụ mẫu để bỏ một họ đầu vào hợp lệ.

Nếu dùng cận khấu hao, giải thích thao tác đắt xảy ra bao nhiêu lần. Phân biệt cận tổng với thời gian một thao tác riêng lẻ.

### Bước 5: Tận dụng bảo đảm thật của đề

Nếu tổng độ dài query nhỏ, nén tọa độ đã biết, chỉ có ít cập nhật, hoặc có thể sắp query mà giữ đúng nghĩa, dùng những thông tin ấy để giảm công việc.

Một bảo đảm không xuất hiện trong đề không được thêm chỉ vì thuật toán cần nó. Đặc biệt, không coi dữ liệu là tĩnh khi có SET xen giữa hoặc coi tần suất không âm khi cập nhật có thể làm nó âm.

### Bước 6: Chọn mức phức tạp đủ cần thiết

Prefix đủ cho tổng tĩnh. Fenwick thường gọn cho tổng với cập nhật phù hợp. Segment tree phục vụ phép gộp và cập nhật rộng hơn khi trạng thái đủ. Khối hoặc bộ đệm có thể tạo một đánh đổi dễ tổ chức khi phù hợp hỗn hợp thao tác.

Nếu hai phương án đều đáp ứng chắc giới hạn, độ rõ ràng và khả năng kiểm tra là những tiêu chí thực tế. Không thêm persistence, lazy hoặc offline chỉ để dùng một kỹ thuật nâng cao mà yêu cầu hiện tại chưa cần.

### Bước 7: Kiểm chứng đúng rồi đánh giá hiện thực

So với mô hình trực tiếp trên dữ liệu nhỏ, giữ ca biên của từng giả thiết, rồi kiểm tra tài nguyên trên những họ thao tác lớn có mục đích. Khi tối ưu thêm bố trí dữ liệu hoặc tham số, giữ nguyên đầu ra và cận được chứng minh.

## 16. Đọc phản hồi từ hệ thống chấm

| Phản hồi hoặc triệu chứng | Phần cần xem lại |
|---|---|
| Wrong Answer sau cập nhật | Bảng tiền xử lý có bị dùng lại khi đã hết hiệu lực không? |
| SET lần hai cùng vị trí sai | Giá trị cũ, delta và danh sách touched có cùng bất biến không? |
| Query tĩnh đúng nhưng query xen update sai | Mô hình có thực sự hỗ trợ động hay chỉ xây dữ liệu ban đầu? |
| Time Limit Exceeded khi có nhiều update | Cận cập nhật có gồm rebuild hoặc sửa cả khối không? |
| Time Limit Exceeded chỉ ở nhiều query dài | Quét trực tiếp có trường hợp xấu O(nQ) không? |
| Query O(1) nhưng tổng vẫn chậm | Phần chuẩn bị, sắp hoặc xây lại có chi phối không? |
| Memory Limit Exceeded | Có bỏ các bản sao, bảng phụ, capacity hoặc node lịch sử khỏi ước lượng không? |
| Runtime Error sau nhiều phiên bản | Kho node có đủ cận và có giữ tham chiếu qua cấp phát lại không? |
| Giá trị lớn đổi dấu bất thường | Tràn tổng, chênh lệch hoặc tích ở biểu thức trung gian |

Khi Wrong Answer, sửa mô hình và bất biến trước khi điều chỉnh các hằng số hiệu năng. Khi Time Limit Exceeded, xác định phần chi phối bằng cận và số thao tác thật; không chỉ đổi cấu trúc theo cảm tính.

Một Fenwick log không sửa một truy vấn distinct đang dùng phép cộng sai. Một bảng ít byte không sửa việc mất thông tin cần dựng lời giải. Một cài đặt chạy được một ca lớn không thay cho cận bộ nhớ đỉnh hoặc chứng minh trên các cập nhật xen kẽ.

Khi tự sửa, giữ lại ca lỗi ngắn và xác nhận các query trước, trong và sau giai đoạn thay đổi dữ liệu. Nó giúp phân biệt lỗi kết quả với việc phương án vẫn đúng nhưng không đáp ứng tài nguyên.

## 17. Bài tập tự kiểm tra

### Câu 1

Với bài tổng đoạn, n bằng 200000, không có cập nhật và có 200000 query, vì sao prefix thường là một lựa chọn đáng xét hơn việc mặc định dùng segment tree? Nếu đổi câu hỏi thành min đoạn, phần lập luận nào không còn áp dụng?

### Câu 2

Một phương án có query O(1) nhưng mỗi SET xây lại O(n). Có thể kết luận nó luôn kém Fenwick O(log n) cho cả hai thao tác không? Hãy nêu hai hỗn hợp U,Q làm đánh đổi thay đổi rõ.

### Câu 3

Fenwick được xây bằng n lần gọi add. Phần chuẩn bị của chương trình là O(n) hay O(n log n)? Muốn dùng cận O(n) cần một cách xây như thế nào?

### Câu 4

Trong BufferedSum, vì sao một vị trí SET nhiều lần chỉ nên có một mục trong touched nếu mỗi query cộng delta hiện hành? Sau khi dựng lại prefix, những dữ liệu nào cần được làm mới?

### Câu 5

Với chi phí chính `U*n/K + Q*K` và U,Q dương, hãy suy kích thước K theo mô hình cân bằng. Vì sao một SET riêng lẻ vẫn có thể O(n) dù nhiều SET khác chỉ O(1)?

### Câu 6

Sparse table min có thể dùng hai khối chồng lấn để query O(1). Vì sao không thay min bằng cộng trong cùng công thức? Cho ví dụ ba phần tử.

### Câu 7

Một DP có bảng chi phí đoạn O(n^2) và bảng trạng thái đã nén O(n). Có thể báo toàn lời giải dùng O(n) bộ nhớ không? Một persistent tree có U gốc mới có nhất thiết chỉ tạo U node không?

### Câu 8

Một lời giải offline trả mỗi query nhanh sau khi sắp, nhưng lưu toàn bộ Q bản ghi query và answer. Những chi phí nào phải được cộng khi so với một cấu trúc xử lý từng dòng online?

### Câu 9

Hai chương trình cho cùng đáp án trên ví dụ mẫu nhưng một chương trình mất các query nằm giữa hai SET cùng vị trí. Vì sao trạng thái cuối khớp không chứng minh lời giải động đúng?

## 18. Đáp án tự đối chiếu

### Câu 1

Prefix xây O(n), trả tổng O(1), nên toàn bộ O(n+Q) với bộ nhớ tuyến tính và công thức đơn giản. Segment tree thêm khả năng cập nhật nhưng query có log, trong khi bài không dùng khả năng ấy. Với min, không có hiệu hai min tiền tố để trả min đoạn; phải chọn cấu trúc phù hợp khác như sparse table min hoặc segment tree.

### Câu 2

Không luôn kém về tổng thời gian. Với một SET và hàng triệu SUM, một lần xây lại n có thể rẻ hơn thêm log cho mọi query. Với hàng trăm nghìn SET và nhiều SUM, U*n có thể quá lớn còn Fenwick có cận log cho mỗi thao tác. Cần thay U,Q vào toàn công thức, không chỉ so một query riêng.

### Câu 3

N lần add thường tốn O(n log n). Muốn xây O(n), khởi tạo các ô từ mảng rồi duyệt mỗi chỉ số một lần để truyền tổng đã có lên cha Fenwick, như chương trình trong bài. Cận phải theo mã thật, không chỉ theo tên cấu trúc.

### Câu 4

Nếu một vị trí xuất hiện nhiều lần mà mỗi lần đều cộng toàn delta cuối, cùng chênh lệch bị tính nhiều lần. listed giữ vị trí một lần, còn delta cộng các chênh lệch để luôn là current trừ nền. Khi rebuild, prefix lấy từ current, delta của các vị trí chờ về 0, listed về false và touched rỗng.

### Câu 5

Cân bằng hai phần theo mô hình cho K cỡ `sqrt(U*n/Q)`, sau đó chặn trong [1,n] và chọn số nguyên phù hợp. Khi một SET làm bộ đệm đủ K vị trí, nó kích hoạt quét n phần tử để rebuild. Số lần quét lớn được chặn theo U/K, nên đây là cận khấu hao chứ không phải cận O(1) cho từng SET.

### Câu 6

Min có tính lũy đẳng: phần giao được xét hai lần không đổi min. Tổng tính phần giao hai lần. Với `[1,2,3]`, hai khối dài 2 có tổng 3 và 5; cộng được 8 thay vì tổng đúng 6. Không được dùng nguyên cách gộp chồng lấn ấy cho tổng.

### Câu 7

Không. Bảng chi phí đang tồn tại O(n^2) chi phối bộ nhớ, dù phần DP chỉ O(n). Với persistent tree, một cập nhật điểm thường tạo cả đường O(log n) node; U gốc có thể đi kèm O(U log n) node mới, ngoài cây ban đầu và dữ liệu phụ.

### Câu 8

Cần cộng thời gian đọc/lưu và sắp query, dựng trạng thái dùng chung, trả từng query, phục hồi thứ tự đầu ra và bộ nhớ của query, answer cùng cấu trúc. Cũng cần xác nhận bài cho phép biết trước và đổi thứ tự tính. Thời gian một query sau chuẩn bị không phải toàn chi phí lời giải.

### Câu 9

Mỗi query phải trả dữ liệu ở đúng thời điểm nó xuất hiện. Hai SET cùng vị trí có thể làm trạng thái cuối chỉ còn giá trị lần sau, nhưng query giữa chúng phải nhìn thấy giá trị lần đầu. Chỉ so trạng thái cuối bỏ qua một phần đầu ra bắt buộc và không kiểm tra đúng lịch thao tác.