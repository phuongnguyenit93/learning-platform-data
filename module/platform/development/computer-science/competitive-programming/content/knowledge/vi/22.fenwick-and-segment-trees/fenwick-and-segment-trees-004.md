# Thiết kế segment tree với phép gộp và phần tử đơn vị

Một segment tree không nhất thiết là “cây tính tổng”. Nó là cách chia dãy thành các đoạn, lưu một bản tóm tắt cho mỗi đoạn rồi ghép những bản tóm tắt ấy để trả lời truy vấn. Tổng, min, max và nhiều đại lượng phức tạp hơn có thể dùng cùng một khung cây nếu phép gộp được thiết kế đúng.

Ba câu hỏi quyết định thiết kế là:

```text
Một nút phải giữ đủ thông tin gì về đoạn của nó?
Từ thông tin của đoạn trái và đoạn phải, tính thông tin của đoạn ghép thế nào?
Đoạn rỗng phải có giá trị nào để không làm thay đổi kết quả khi gộp?
```

Bài học xây dựng segment tree cập nhật gán điểm và truy vấn đoạn bằng C++17. Phần cài đặt giữ đúng thứ tự trái sang phải nên dùng được cả với phép gộp không giao hoán. Ví dụ chính trả đồng thời tổng, giá trị nhỏ nhất và lớn nhất; các ví dụ sau mở rộng sang đếm cực đại và tổng đoạn con lớn nhất.

## 1. Bản tóm tắt đoạn là hợp đồng của mỗi nút

Cho dãy a[0..n-1]. Với mỗi đoạn liên tiếp, ta muốn lưu một đối tượng Summary mô tả đúng thông tin cần cho câu hỏi.

Ví dụ với đoạn `[3,-2,5]`:

| Thông tin cần hỏi | Một bản tóm tắt phù hợp |
|---|---|
| Tổng | 6 |
| Giá trị nhỏ nhất | -2 |
| Giá trị lớn nhất | 5 |
| Tổng, min và max | Một bộ chứa 6, -2, 5 |
| Cực đại và số lần xuất hiện | Một bộ chứa 5 và 1 |
| Trung bình | Tổng 6 và số phần tử 3 |

Cây không cần lưu lại toàn bộ đoạn tại mỗi nút nếu một bản tóm tắt nhỏ đã đủ cho phép gộp. Một nút con phải cung cấp đủ dữ liệu để nút cha tính được bản tóm tắt đúng của hợp hai đoạn.

Giả sử A mô tả đoạn trái, B mô tả đoạn phải. Hàm:

```text
merge(A, B)
```

phải trả thông tin của đoạn trái nối tiếp đoạn phải. Các đoạn được ghép theo đúng thứ tự chỉ số ban đầu, không phải hợp tùy ý các phần tử như một tập không có thứ tự.

Không viết mã đệ quy hay vòng lặp cây trước rồi đoán các trường dữ liệu sau. Nếu chỉ biết câu trả lời của mỗi con mà không tính được câu trả lời của cha, bản tóm tắt còn thiếu thông tin hoặc bài cần một mô hình khác.

## 2. Điều kiện của phép gộp

### Tính kết hợp

Cần:

```text
merge(merge(A,B),C) = merge(A,merge(B,C)).
```

Ý nghĩa là ghép ba đoạn kề nhau theo hai cách đặt ngoặc vẫn mô tả cùng đoạn A rồi B rồi C. Segment tree có thể chia một truy vấn thành những khối khác với cách cộng từng phần tử, nên kết quả phải độc lập với cách đặt ngoặc ấy.

Cộng số nguyên, min, max, XOR, nhân ma trận cùng kích thước là các ví dụ có tính kết hợp trong miền số học phù hợp. Tổng nguyên trong mã chỉ đúng nếu không bị tràn; tính chất toán học không cho phép bỏ qua giới hạn kiểu dữ liệu.

Phép trừ không kết hợp:

```text
(10 - 3) - 2 = 5.
10 - (3 - 2) = 9.
```

Vì vậy không thể đặt merge(A,B) bằng A-B rồi mong cây trả “lấy phần tử đầu trừ lần lượt mọi phần tử sau” cho mọi đoạn. Có thể có một bản tóm tắt khác biểu diễn phép biến đổi cần thiết, nhưng phép trừ trực tiếp không phải một phép gộp hợp lệ cho khung này.

### Không bắt buộc giao hoán

Giao hoán là:

```text
merge(A,B) = merge(B,A).
```

Cộng và max có tính chất ấy, nhưng ghép chuỗi không có: `"ab" + "cd"` khác `"cd" + "ab"`. Nhân ma trận cũng không giao hoán nói chung.

Segment tree vẫn hỗ trợ các phép này nếu luôn ghép đoạn trái trước đoạn phải, kể cả khi gom kết quả truy vấn. Không được dùng một khung làm đảo thứ tự mà chỉ kiểm tra bằng tổng rồi kết luận đúng cho mọi merge.

### Kết quả vẫn thuộc cùng kiểu trạng thái

Nếu A và B là các bản tóm tắt hợp lệ, merge phải trả một bản tóm tắt cùng kiểu để có thể tiếp tục ghép với khối khác. Các trường không được chỉ đúng cho lá mà mất ý nghĩa sau vài tầng.

Một cách chứng minh mạnh là định nghĩa summary(X) cho một dãy X, rồi chứng minh:

```text
merge(summary(X), summary(Y)) = summary(X nối Y).
```

Vì phép nối các dãy có tính kết hợp, đẳng thức ấy cho một cơ sở tự nhiên để chứng minh tính kết hợp của merge trên các trạng thái có thể xuất hiện.

## 3. Phần tử đơn vị là bản tóm tắt của đoạn rỗng

Cần một giá trị e thỏa cả hai phía:

```text
merge(e,A) = A.
merge(A,e) = A.
```

E được gọi là phần tử đơn vị. Nó cho phép xử lý:

- Một truy vấn đoạn rỗng.
- Một nhánh không giao với đoạn cần hỏi trong cách cài đệ quy.
- Các lá đệm không thuộc dãy thật.
- Giá trị khởi đầu khi tích lũy kết quả truy vấn.

Cặp điều kiện kết hợp và đơn vị là hợp đồng monoid dùng trong [AtCoder Library: Segtree](https://atcoder.github.io/ac-library/production/document_en/segtree.html). Không cần dùng thuật ngữ đại số trong mọi lời giải, nhưng cần thực hiện đúng hai điều kiện ấy trong mã.

### Những đơn vị thường gặp

| Phép gộp | Đơn vị | Điều kiện hoặc cách đọc |
|---|---|---|
| Cộng | 0 | Cộng 0 không đổi |
| Min | Một giá trị không nhỏ hơn mọi giá trị hợp lệ | Thường ký hiệu +INF |
| Max | Một giá trị không lớn hơn mọi giá trị hợp lệ | Thường ký hiệu -INF |
| XOR | 0 | XOR 0 không đổi |
| GCD trên số không âm | 0 | gcd(x,0) = x |
| Nhân | 1 | Miền tính phải đóng và không tràn |
| Ghép chuỗi | Chuỗi rỗng | Không thêm ký tự |
| Nhân ma trận vuông | Ma trận đơn vị | Cần giữ chiều nhân |

Min không có đơn vị 0 trên miền có số dương: min(0,5) bằng 0, không phải 5. Max không có đơn vị 0 trên miền có số âm: max(0,-5) bằng 0, không phải -5.

Với +INF, -INF trong kiểu số hữu hạn, phải chọn theo miền của trường cần so sánh. Nếu sau đó còn cộng những giá trị ấy, việc cộng có thể tràn hoặc tạo một kết quả giả. Một trạng thái có cờ rỗng có thể giúp tránh tính toán trên sentinel khi các công thức phức tạp.

### Phần tử đơn vị không phải lúc nào là một phần tử đầu vào

Một đoạn rỗng không có min thật hoặc max thật. Ta dùng giá trị biểu diễn sao cho merge đúng, không phải khẳng định đoạn rỗng chứa một số có giá trị INF.

Cũng không mặc định phần tử đơn vị là “mọi trường bằng 0”. Ví dụ trạng thái cực đại và số lần xuất hiện phải bảo đảm một đoạn rỗng không tự thêm một lần xuất hiện của giá trị 0.

## 4. Vì sao không chỉ lưu trung bình?

Giả sử đoạn A có một phần tử 10, đoạn B có ba phần tử đều bằng 2. Trung bình A là 10, B là 2.

Nếu gộp bằng trung bình hai số:

```text
(10 + 2)/2 = 6,
```

trong khi trung bình đoạn ghép thật là:

```text
(10 + 2 + 2 + 2)/4 = 4.
```

Hai đoạn khác độ dài không có cùng trọng số. Bản tóm tắt đúng có thể là:

```text
(sum, length).
```

Gộp bằng cộng từng trường. Khi cần trả trung bình cho đoạn không rỗng, tính sum/length theo quy tắc đầu ra của đề. Đơn vị là `(0,0)`; không chia cho 0 nếu kết quả truy vấn rỗng.

Đây là mẫu thiết kế thường gặp: câu trả lời cuối cùng chưa đủ làm trạng thái nút. Cần giữ thêm những đại lượng hỗ trợ để gộp đúng, rồi mới suy ra câu trả lời sau truy vấn.

Nếu giữ số thực và phép cộng gần đúng, tính kết hợp có thể không đúng tuyệt đối do làm tròn. Khi đầu vào nguyên và có thể giữ tổng nguyên đủ rộng, nên giữ tổng chính xác rồi xử lý phần chia hoặc định dạng tại đầu ra. Nếu đề yêu cầu số thực, cần phân tích sai số theo phép tính thực tế thay vì coi hai cách đặt ngoặc luôn cho cùng bit kết quả.

## 5. Cấu trúc cây và bất biến nút

Dùng một cây đầy đủ với số lá base là lũy thừa hai nhỏ nhất không nhỏ hơn n. Với n bằng 5, base bằng 8.

Các vị trí lá được đặt tại:

```text
tree[base + i] = summary của a[i], với 0 ≤ i < n.
Các lá từ n đến base - 1 chứa e.
```

Nút trong p lưu:

```text
tree[p] = merge(tree[2*p], tree[2*p+1]).
```

Con trái luôn là đoạn nằm trước con phải. Gốc ở chỉ số 1, ô 0 không dùng.

Ví dụ các khoảng của cây base bằng 8:

```text
                     [0,8)
             [0,4)             [4,8)
         [0,2) [2,4)       [4,6) [6,8)
         ... các đoạn lá có độ dài 1 ...
```

Nửa khoảng [l,r) chứa các chỉ số l đến r-1 và có độ dài r-l. Hai đoạn con [l,m), [m,r) ghép đúng đoạn cha, không giao và không bỏ sót phần tử.

Những lá đệm là e, nên không làm thay đổi thông tin của các phần tử thật. Nếu đơn vị sai, dữ liệu đệm có thể làm sai cả truy vấn toàn dãy ở một độ dài không phải lũy thừa hai.

Bất biến “mỗi nút tóm tắt đúng đoạn của nó” là cơ sở cho dựng cây, cập nhật và truy vấn. Tư duy chọn dữ liệu nút và phép gộp trước khi dựng cũng được trình bày tại [cp-algorithms: Segment Tree](https://cp-algorithms.com/data_structures/segment_tree.html).

## 6. Dựng cây từ dưới lên

Sau khi đặt các lá, đi từ base-1 giảm về 1:

```cpp
for (int p = base - 1; p >= 1; --p) {
    tree[p] = merge(tree[2 * p], tree[2 * p + 1]);
}
```

Các con có chỉ số lớn hơn cha, nên khi tính một nút thì cả hai con đã đúng. Bằng quy nạp từ lá lên gốc, mọi nút có summary đúng.

Có base lá và base-1 nút trong. Với phép gộp và bản sao trạng thái có chi phí hằng số, dựng trực tiếp mất O(base), tức O(n) khi n dương. Không cần gọi cập nhật logarithm n lần nếu dữ liệu ban đầu đã có và có thể dựng như trên.

Với n bằng 0, mã có thể chọn base bằng 1, một lá đơn vị và gốc đơn vị. Không được tiếp tục suy một hằng số bằng 0 từ O(n) rồi quên trường hợp cấu trúc rỗng vẫn có phần quản lý tối thiểu; có thể dùng O(n+1) cho cách lưu thống nhất.

Một cách cài khác dùng cây đệ quy và khoảng 4n ô. Cả hai đều có thể đúng. Đừng sao chép các công thức chỉ số của cây đệ quy vào phần lá ở base của cây lặp mà không đổi toàn bộ quy ước.

## 7. Gán một điểm và tính lại tổ tiên

Muốn SET vị trí i thành x:

```text
Gán lá tree[base+i] bằng summary của một phần tử x.
Đi lên cha và gộp lại hai con.
Dừng sau khi tính gốc.
```

Chỉ các đoạn chứa i có thể thay đổi; chúng đúng là các tổ tiên của lá đó. Những nút khác mô tả đoạn không chứa i nên không cần tính lại.

Mẫu:

```cpp
int p = base + position;
tree[p] = newSummary;
for (p /= 2; p >= 1; p /= 2) {
    tree[p] = merge(tree[2 * p], tree[2 * p + 1]);
}
```

Đây là phép **gán** summary mới tại điểm. Không phải chmax hoặc cộng thêm trừ khi giao diện gọi tự chuyển yêu cầu đó thành giá trị lá mới.

Nếu đề cho ADD position delta, cần biết giá trị điểm hiện tại để tạo lá mới, hoặc cung cấp thao tác biến đổi lá đúng nghĩa. Với nút giữ nhiều trường, không được chỉ cộng delta vào sum của lá mà giữ min, max của lá là giá trị cũ.

Chiều cao là O(log(n+1)), mỗi tầng gộp một lần, nên SET có chi phí logarithm khi merge hằng số. Kết luận không phụ thuộc giá trị mới tăng hay giảm; cha luôn được tính lại từ dữ liệu con hiện tại.

## 8. Truy vấn lặp cần hai phần tích lũy

Cần summary của [left,right). Đưa hai đầu tới tầng lá:

```text
l = left + base.
r = right + base.
```

Khởi tạo:

```text
leftResult = e.
rightResult = e.
```

Trong mỗi tầng:

- Nếu l là con phải, đoạn của nó chưa ghép với anh em bên trái trong phạm vi hỏi. Lấy nó vào cuối leftResult rồi tăng l.
- Nếu r là con phải, giảm r để lấy nút ngay bên trái biên phải. Đoạn ấy nằm trước phần đã thu từ phía phải, nên gộp vào đầu rightResult.
- Chia cả l và r cho 2 để chuyển các khối còn lại lên tầng cha.

Mã cốt lõi:

```cpp
while (l < r) {
    if ((l & 1) != 0) {
        leftResult = merge(leftResult, tree[l++]);
    }
    if ((r & 1) != 0) {
        rightResult = merge(tree[--r], rightResult);
    }
    l /= 2;
    r /= 2;
}
return merge(leftResult, rightResult);
```

Hai phía có thứ tự đối xứng nhưng khác hướng gộp. Viết `rightResult = merge(rightResult, tree[--r])` có thể đúng tình cờ với cộng hoặc max nhưng sai với phép không giao hoán.

### Ví dụ ghép chuỗi để nhìn thấy thứ tự

Dãy lá là `a,b,c,d,e` và các lá đệm là chuỗi rỗng; base bằng 8. Hỏi [1,5), cần kết quả `bcde`.

Ban đầu l bằng 9, r bằng 13:

```text
Lấy b ở phía trái: leftResult = b.
Lấy e ở phía phải: rightResult = e.
Đi lên: l = 5, r = 6.
Lấy khối cd ở phía trái: leftResult = b nối cd = bcd.
Kết thúc, ghép bcd với e được bcde.
```

Trong một truy vấn khác, phía phải có thể nhận nhiều khối qua nhiều tầng. Khối được lấy về sau ở phía phải nằm về bên trái những khối đã lấy trước, nên phải thêm trước chúng.

Chuỗi là ví dụ minh họa thứ tự, không phải cam kết rằng lưu và nối các chuỗi dài sẽ có merge O(1). Chi phí dữ liệu của merge được phân tích riêng ở phần tài nguyên.

## 9. Truy vấn rỗng và quy ước không giao

Khi left bằng right, l bằng r ngay từ đầu. Vòng lặp không chạy; kết quả là merge(e,e), bằng e.

Không cần tự phát minh một số khác để biểu diễn “không có nút nào được chọn”. E đã làm vai trò ấy. Mọi accumulator có thể bắt đầu từ e, dù khối đầu tiên được tìm thấy ở phía nào.

Với cách đệ quy, nếu đoạn của nút không giao đoạn truy vấn thì trả e. Nếu giao toàn bộ thì trả summary nút. Nếu giao một phần thì truy vấn hai con và gộp trái trước phải. E bảo đảm nhánh không giao không thay đáp án của nhánh có dữ liệu.

Một số phép tổng hợp như min không có câu trả lời số học tự nhiên trên đoạn rỗng. Giao diện cây vẫn có thể trả một trạng thái đơn vị, rồi lớp đầu ra quyết định in EMPTY, báo không có dữ liệu hoặc cấm đoạn rỗng theo đề.

Không mặc định in +INF như thể đó là min của một đoạn có phần tử thật. Cần phân biệt giá trị kỹ thuật dùng trong cây với câu trả lời mà đề quy định.

## 10. Thiết kế summary cho đồng thời tổng, min, max

Dùng:

```cpp
struct Summary {
    int length;
    long long sum;
    long long minimum;
    long long maximum;
};
```

Với một phần tử x:

```text
length = 1.
sum = minimum = maximum = x.
```

Đoạn rỗng biểu diễn bằng:

```text
length = 0.
sum = 0.
minimum = maximum = 0, nhưng hai trường này không được đọc như cực trị thật.
```

Merge xử lý rỗng trước:

```text
Nếu trái rỗng: trả phải.
Nếu phải rỗng: trả trái.
Nếu cả hai không rỗng:
    length = length trái + length phải.
    sum = sum trái + sum phải.
    minimum = min(minimum trái, minimum phải).
    maximum = max(maximum trái, maximum phải).
```

Giá trị 0 ở minimum, maximum của trạng thái rỗng không tham gia min hoặc max của đoạn thật. Vì vậy nó không gây lỗi ở dãy toàn dương hoặc toàn âm. Length đồng thời cho biết truy vấn có dữ liệu thật hay không.

Bản tóm tắt này mô tả chính xác bốn đại lượng của một đoạn. Ghép ba đoạn kề nhau theo cách đặt ngoặc nào cũng cho cùng length, sum, min và max. Hai phía rỗng giữ nguyên phía còn lại, nên phần tử đơn vị có đủ tính chất cần thiết.

Không suy từ việc mọi trường của e bằng 0 rằng có thể bỏ hai điều kiện rỗng. Nếu gộp trực tiếp minimum bằng min(0,x), một lá đệm sẽ làm min của dãy dương sai thành 0.

## 11. Đề bài mẫu đầy đủ

Cho dãy n số nguyên và q lệnh:

```text
SET p x: gán a[p] = x, không in gì.
QUERY l r: hỏi thông tin của đoạn [l,r).
```

Với đoạn không rỗng, QUERY in ba số: tổng, giá trị nhỏ nhất, giá trị lớn nhất. Với đoạn rỗng, in EMPTY.

Chỉ số dãy bắt đầu từ 0. Ràng buộc:

```text
0 ≤ n, q ≤ 200000
-10^9 ≤ giá trị ban đầu và giá trị gán mới ≤ 10^9
Với SET: 0 ≤ p < n
Với QUERY: 0 ≤ l ≤ r ≤ n
```

Nếu n bằng 0 thì không có SET hợp lệ và mọi QUERY đều là [0,0). Đầu vào gồm n, q, n giá trị rồi q dòng lệnh.

Ví dụ:

```text
Input
5 6
3 -2 5 1 4
QUERY 1 4
SET 2 -7
QUERY 0 5
QUERY 3 3
SET 0 10
QUERY 0 1

Output
4 -2 5
-1 -7 4
EMPTY
10 10 10
```

QUERY đầu hỏi các giá trị `-2,5,1`, có tổng 4, min -2, max 5. Sau SET đầu, dãy thành `[3,-2,-7,1,4]`, tổng toàn bộ bằng -1. Sau SET cuối, truy vấn một điểm trả ba lần giá trị của chính điểm ấy.

Đoạn rỗng được tách rõ ở đầu ra; không có min hay max giả được in thành một giá trị thật.

## 12. Khung segment tree dùng phép gộp và đơn vị

Template dưới đây nhận kiểu trạng thái S, hàm operation và hàm identity. Đó là ba thành phần cần thay khi đổi loại truy vấn, miễn chúng giữ hợp đồng kết hợp và đơn vị.

```cpp
#include <vector>

template <class S, S (*operation)(S, S), S (*identity)()>
class SegmentTree {
private:
    int length;
    int base;
    std::vector<S> tree;

public:
    explicit SegmentTree(const std::vector<S>& initial)
        : length(static_cast<int>(initial.size())), base(1) {
        while (base < length) {
            base *= 2;
        }

        tree.assign(2 * base, identity());
        for (int i = 0; i < length; ++i) {
            tree[base + i] = initial[i];
        }
        for (int p = base - 1; p >= 1; --p) {
            tree[p] = operation(tree[2 * p], tree[2 * p + 1]);
        }
    }

    // 0 <= position < length.
    void set(int position, S value) {
        int p = base + position;
        tree[p] = value;
        for (p /= 2; p >= 1; p /= 2) {
            tree[p] = operation(tree[2 * p], tree[2 * p + 1]);
        }
    }

    // 0 <= left <= right <= length; hỏi nửa khoảng [left, right).
    S query(int left, int right) const {
        S leftResult = identity();
        S rightResult = identity();
        int l = left + base;
        int r = right + base;

        while (l < r) {
            if ((l & 1) != 0) {
                leftResult = operation(leftResult, tree[l++]);
            }
            if ((r & 1) != 0) {
                rightResult = operation(tree[--r], rightResult);
            }
            l /= 2;
            r /= 2;
        }

        return operation(leftResult, rightResult);
    }

    S all() const {
        return tree[1];
    }
};
```

Length là số phần tử thật; base bao gồm các lá đệm. Tiền điều kiện truy vấn theo length, không phải theo base. Người gọi không được hỏi những vị trí đệm chỉ vì chúng có ô lưu trong tree.

Với n bằng 0, base vẫn bằng 1, tree có hai ô đơn vị và all trả e. SET không có vị trí hợp lệ, nhưng query(0,0) đúng và trả e.

Không dùng default `S{}` thay identity một cách tùy ý. Giá trị khởi tạo mặc định của kiểu C++ không tự biết đơn vị của phép toán. Với tích, mặc định số 0 sẽ sai; với một bản tóm tắt có cờ rỗng, cần đặt cờ đúng.

Các hàm trong template truyền S theo giá trị để đoạn mã ngắn và thích hợp cho các trạng thái có số trường nhỏ. Nếu S chứa dữ liệu lớn, chi phí sao chép phải được phân tích; khung cú pháp chung không tự làm mọi S có kích thước hằng số.

## 13. Chương trình C++17 hoàn chỉnh cho tổng, min, max

Đoạn dưới gồm cả định nghĩa trạng thái và cây, có thể dùng độc lập với đề mẫu.

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

struct Summary {
    int length;
    long long sum;
    long long minimum;
    long long maximum;
};

Summary identity() {
    return {0, 0, 0, 0};
}

Summary fromValue(long long value) {
    return {1, value, value, value};
}

Summary mergeSummary(Summary left, Summary right) {
    if (left.length == 0) {
        return right;
    }
    if (right.length == 0) {
        return left;
    }
    return {
        left.length + right.length,
        left.sum + right.sum,
        std::min(left.minimum, right.minimum),
        std::max(left.maximum, right.maximum)
    };
}

template <class S, S (*operation)(S, S), S (*emptyValue)()>
class SegmentTree {
private:
    int length;
    int base;
    std::vector<S> tree;

public:
    explicit SegmentTree(const std::vector<S>& initial)
        : length(static_cast<int>(initial.size())), base(1) {
        while (base < length) {
            base *= 2;
        }

        tree.assign(2 * base, emptyValue());
        for (int i = 0; i < length; ++i) {
            tree[base + i] = initial[i];
        }
        for (int p = base - 1; p >= 1; --p) {
            tree[p] = operation(tree[2 * p], tree[2 * p + 1]);
        }
    }

    void set(int position, S value) {
        int p = base + position;
        tree[p] = value;
        for (p /= 2; p >= 1; p /= 2) {
            tree[p] = operation(tree[2 * p], tree[2 * p + 1]);
        }
    }

    S query(int left, int right) const {
        S leftResult = emptyValue();
        S rightResult = emptyValue();
        int l = left + base;
        int r = right + base;

        while (l < r) {
            if ((l & 1) != 0) {
                leftResult = operation(leftResult, tree[l++]);
            }
            if ((r & 1) != 0) {
                rightResult = operation(tree[--r], rightResult);
            }
            l /= 2;
            r /= 2;
        }
        return operation(leftResult, rightResult);
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    std::vector<Summary> initial;
    initial.reserve(n);
    for (int i = 0; i < n; ++i) {
        long long value;
        std::cin >> value;
        initial.push_back(fromValue(value));
    }

    SegmentTree<Summary, mergeSummary, identity> segment(initial);

    for (int i = 0; i < queryCount; ++i) {
        std::string command;
        std::cin >> command;

        if (command == "SET") {
            int position;
            long long value;
            std::cin >> position >> value;
            segment.set(position, fromValue(value));
        } else if (command == "QUERY") {
            int left, right;
            std::cin >> left >> right;
            Summary result = segment.query(left, right);

            if (result.length == 0) {
                std::cout << "EMPTY\n";
            } else {
                std::cout << result.sum << ' ' << result.minimum << ' '
                          << result.maximum << '\n';
            }
        }
    }

    return 0;
}
```

Trong khung đầy đủ, tên emptyValue của tham số template chỉ tránh nhầm lẫn với hàm identity ở bên ngoài; cả hai vẫn là cùng vai trò phần tử đơn vị.

Các chỉ số và lệnh đầu vào được bảo đảm hợp lệ theo đề. Cây không tự kẹp vị trí SET vào 0..n-1, vì làm vậy có thể âm thầm sửa một phần tử khác với yêu cầu của người gọi.

Mỗi SET tạo lại đủ bốn trường của lá bằng fromValue. Nếu chỉ sửa sum rồi tính tổ tiên, min và max ở lá vẫn sai và lan lên những nút cha.

## 14. Chứng minh tính đúng đắn theo ba lớp

### Định nghĩa summary và phép gộp đúng

Với một đoạn không rỗng, Summary giữ đúng số phần tử, tổng, min và max. Hai đoạn kề không giao có số lượng và tổng bằng tổng hai giá trị thành phần; min của hợp là min của hai min, max tương tự.

Nếu một đoạn rỗng, nối nó vào bên nào không đổi đoạn còn lại. Nhánh xử lý length bằng 0 trả đúng trạng thái phía có dữ liệu. Vì vậy mergeSummary đúng với phép nối đoạn và identity đúng là tóm tắt đoạn rỗng.

### Mọi nút lưu đúng bản tóm tắt

Dựng cây đặt lá thật bằng fromValue và lá đệm bằng identity, nên cơ sở đúng. Mỗi nút cha được gộp từ hai con đúng, theo thứ tự trái rồi phải, nên đúng với đoạn của cha.

SET thay đúng lá của một phần tử. Chỉ các tổ tiên chứa vị trí ấy có thể đổi. Khi đi lên, mỗi cha được tính lại từ hai con hiện tại đúng; những nút ngoài đường không chứa điểm thay đổi nên vẫn đúng.

### Query trả đúng thứ tự đoạn được hỏi

Trong vòng truy vấn, có thể mô tả đoạn ban đầu bằng ba phần theo thứ tự:

```text
Các khối đã gom ở bên trái.
Phần chưa xử lý đang được [l,r) đại diện ở tầng hiện tại.
Các khối đã gom ở bên phải.
```

LeftResult tóm tắt đúng phần trái theo thứ tự ban đầu; rightResult tóm tắt đúng phần phải. Khi lấy một khối từ biên trái, nối nó vào sau leftResult. Khi lấy từ biên phải, nối nó vào trước rightResult. Những khối còn lại được ghép cặp để đi lên tầng cha, không đổi nội dung hoặc thứ tự.

Khi l bằng r, phần giữa rỗng. Hai accumulator ghép lại là đúng toàn đoạn truy vấn. Tính kết hợp cho phép đổi cách đặt ngoặc giữa các khối; phần tử đơn vị cho phép bắt đầu từ rỗng và trả kết quả rỗng đúng.

Mọi cập nhật và truy vấn của chương trình đều sử dụng ba lớp đúng ấy, nên trả đúng kết quả sau chuỗi lệnh.

## 15. Độ phức tạp phải tính chi phí của summary

Gọi B là base. Với n dương:

```text
n ≤ B < 2n.
Số ô tree = 2B < 4n.
Chiều cao = log2 B.
```

Nếu Summary có số trường cố định và merge, copy có thời gian O(1):

```text
Dựng cây: O(n).
SET: O(log(n + 1)).
QUERY: O(log(n + 1)) trường hợp xấu nhất.
Bộ nhớ cây: O(n + 1).
```

Query không xuống mọi lá của đoạn. Ở mỗi tầng, nhiều nhất lấy thêm một khối ở mỗi biên, còn phần nằm giữa được đưa lên như các khối lớn hơn. Có O(log n) tầng nên tổng số khối cần gộp là logarithm.

Với q lệnh, thời gian gồm khởi tạo và các phép xử lý là O(n + q log(n+1)), cộng chi phí đọc và xuất dữ liệu. Truy vấn toàn dãy có thể trả từ gốc trong một giao diện all(), nhưng không cần tối ưu riêng để giữ đúng cận chung của query.

[AtCoder Library Segtree](https://atcoder.github.io/ac-library/production/document_en/segtree.html) cũng nêu rằng nếu phép gộp hoặc lấy đơn vị không hằng số, các cận cần nhân thêm chi phí tương ứng.

### Không suy merge hằng số từ cú pháp một lời gọi

Nếu mỗi nút lưu toàn bộ chuỗi trong đoạn và merge nối hai chuỗi, thao tác ấy có thể sao chép số ký tự theo độ dài. Tổng dữ liệu chuỗi được giữ trên các tầng có thể theo O(n log n), thay vì O(n) phần tử nhỏ như trạng thái cố định.

Ví dụ ghép chuỗi ở phần thứ tự là một công cụ giải thích, không phải bằng chứng truy vấn chuỗi dài chỉ mất O(log n) thời gian hay đầu ra dài được tạo miễn phí.

Với ma trận k*k, mỗi nút giữ k² số và phép nhân trực tiếp có chi phí theo k³. Khi k không phải hằng số của bài, phải đưa nó vào phân tích thời gian và bộ nhớ.

### Cận kiểu số trong đề mẫu

Mọi phần tử hiện tại vẫn trong `[-10^9,10^9]` vì SET là gán theo ràng buộc, không cộng tích lũy tùy ý. Tổng một đoạn có độ lớn tối đa `200000*10^9 = 2*10^14`, vừa long long.

Length tối đa n, vừa int trong miền đang cho. Min, max chỉ giữ một giá trị đầu vào hiện tại, nhưng dùng cùng long long với sum làm các phép gộp rõ ràng. Nếu đổi sang phép nhân hoặc một công thức tổng phức tạp, phải tính lại cận trung gian, không chỉ đáp án cuối.

### Dung lượng thực tế

Với n bằng 200000, base bằng 262144, tree có 524288 ô. Dung lượng phần tử tree được tính bằng `524288*sizeof(Summary)`.

Sizeof(Summary) có thể gồm phần đệm căn chỉnh, không chỉ là 4 cộng 3 lần 8 byte. Chương trình còn giữ vector initial của n trạng thái và các đối tượng quản lý khác. Đây là phần cần tính vào bộ nhớ cực đại; không đưa một số byte đoán trước làm số đo của hệ thống chấm.

## 16. Ví dụ mở rộng: cực đại và số lần xuất hiện

Đề có thể hỏi giá trị lớn nhất trên đoạn và có bao nhiêu phần tử bằng giá trị ấy. Chỉ max của mỗi con chưa cho số lượng; cần trạng thái:

```text
(maximum, count).
```

Một lá x là `(x,1)`. Đoạn rỗng có count bằng 0. Có thể chọn maximum bằng 0 ở trạng thái rỗng nếu luôn xử lý count bằng 0 trước khi so sánh:

```cpp
struct MaxCount {
    long long maximum;
    int count;
};

MaxCount emptyMaxCount() {
    return {0, 0};
}

MaxCount mergeMaxCount(MaxCount left, MaxCount right) {
    if (left.count == 0) {
        return right;
    }
    if (right.count == 0) {
        return left;
    }
    if (left.maximum > right.maximum) {
        return left;
    }
    if (right.maximum > left.maximum) {
        return right;
    }
    return {left.maximum, left.count + right.count};
}
```

Hai đoạn khác cực đại: đoạn có cực đại nhỏ hơn không đóng góp phần tử đạt cực đại chung. Hai cực đại bằng nhau: mọi lần xuất hiện ở cả hai đoạn đều cần cộng.

Ví dụ trái là `[4,1,4]`, phải là `[2,4]`. Hai trạng thái `(4,2)`, `(4,1)` gộp thành `(4,3)`.

Count bằng 0 là dấu hiệu đoạn rỗng, còn count dương có thể đi cùng maximum bằng 0 thật. Không dùng maximum bằng 0 để nhận diện rỗng vì dãy có thể chứa 0 hoặc toàn số âm.

Trạng thái biểu diễn đúng max và số lần xuất hiện nên merge theo phép nối có tính kết hợp. Không đòi mọi summary của mọi loại truy vấn có cùng các trường như ví dụ chính; thay cả kiểu trạng thái, lá, op và e theo hợp đồng của bài mới.

## 17. Ví dụ mở rộng: tổng đoạn con lớn nhất không rỗng

Một truy vấn hỏi tổng lớn nhất của một đoạn con liên tiếp không rỗng nằm trong [l,r). Nếu chỉ giữ câu trả lời best của hai con, chưa đủ: đoạn tối ưu có thể đi qua ranh giới hai con.

Cần bốn đại lượng cho một đoạn không rỗng:

```text
sum: tổng của cả đoạn.
prefix: tổng lớn nhất của một tiền tố không rỗng.
suffix: tổng lớn nhất của một hậu tố không rỗng.
best: tổng lớn nhất của một đoạn con liên tiếp không rỗng.
```

Có thêm length hoặc cờ empty để nhận diện đoạn rỗng. Với lá x, cả sum, prefix, suffix, best đều bằng x.

Với hai đoạn không rỗng L rồi R:

```text
sum = L.sum + R.sum.
prefix = max(L.prefix, L.sum + R.prefix).
suffix = max(R.suffix, L.suffix + R.sum).
best = max(L.best, R.best, L.suffix + R.prefix).
```

Giải thích best có ba trường hợp: nằm hẳn trong trái, nằm hẳn trong phải hoặc đi qua ranh giới. Trường hợp thứ ba gồm một hậu tố không rỗng của trái và một tiền tố không rỗng của phải; hai cực trị riêng có thể ghép nhau vì chúng kề biên.

Prefix của đoạn ghép hoặc kết thúc ngay trong trái, hoặc lấy toàn trái rồi một tiền tố phải. Suffix có lập luận đối xứng. Giữ sum giúp tính những trường hợp lấy toàn một bên.

### Phần tử đơn vị phải giữ yêu cầu không rỗng

Một cách đơn giản là dùng length bằng 0, mọi trường số bằng 0 và merge trả nguyên phía còn lại nếu một phía rỗng. Khi cả hai có dữ liệu mới áp dụng bốn công thức.

Không bỏ kiểm tra rỗng rồi dùng prefix, suffix, best của e bằng 0 trong các phép max: nó sẽ vô tình cho phép chọn đoạn con rỗng. Với dãy `[-5,-2,-7]`, best không rỗng phải bằng -2, không phải 0.

Nếu đề cho chọn rỗng, có thể định nghĩa khác với best ít nhất 0. Đó là một hợp đồng khác, cần thay cả lá và đơn vị tương ứng. Không dùng khởi tạo từ phiên bản cho rỗng trong một đề bắt buộc không rỗng.

### Phép gộp không giao hoán

L là `[-100,5]`, R là `[6,-100]`:

```text
L rồi R: đoạn con [5,6] có tổng 11.
R rồi L: [6,-100,-100,5] có tổng đoạn con lớn nhất là 6.
```

Vì vậy merge đổi thứ tự có thể làm sai best, dù tổng toàn đoạn vẫn như nhau. Hai accumulator giữ chiều trong khung truy vấn là cần thiết cho ví dụ này, không chỉ cho ghép chuỗi.

Tính kết hợp được chứng minh bằng việc bốn trường luôn tóm tắt đúng đoạn nối, không phải bằng cách đoán từ vài kết quả số. Các trường hợp cực đại qua biên bao phủ mọi cách một đoạn con có thể nằm trong dãy ghép.

## 18. Một ví dụ khác về thứ tự: hợp thành hàm

Giả sử mỗi phần tử là hàm affine:

```text
f_i(x) = a_i*x + b_i theo modulo P.
```

Một đoạn [l,r) cần áp dụng f_l trước, rồi f_(l+1), tiếp tục đến f_(r-1). Summary của đoạn là một hàm `(a,b)` tương ứng toàn quá trình.

Nếu L là hàm của đoạn trái, R là hàm của đoạn phải, ghép trái rồi phải nghĩa là áp dụng R lên kết quả của L:

```text
merge(L,R) = R hợp thành L.

a = R.a*L.a mod P.
b = (R.a*L.b + R.b) mod P.
```

Đơn vị là hàm x không đổi, `(1,0)`. Hợp thành hàm có tính kết hợp nhưng không giao hoán nói chung.

Ví dụ L(x) bằng `2x+1`, R(x) bằng `3x+4`:

```text
L rồi R: 3(2x+1)+4 = 6x+7.
R rồi L: 2(3x+4)+1 = 6x+9.
```

Nếu một bộ khung query dùng sai hướng gom phía phải, những truy vấn này có thể sai ngay cả khi tất cả phép sum, min, max trước đó đều đạt kiểm thử.

Giá trị modulo cần được chuẩn hóa theo miền của đề nếu hệ số âm. Các tích trung gian phải vừa kiểu số trước khi lấy modulo. P bằng một số vừa phải có thể phù hợp long long, nhưng không suy rằng mọi P đều cho tích an toàn chỉ vì kết quả sau modulo nhỏ.

Ví dụ này nhằm minh họa cách chọn op và e từ ngữ nghĩa, không yêu cầu mọi bài phải thêm tính năng hợp thành hàm vào lớp cây chính.

## 19. Bốn phép kiểm tra trước khi dùng một summary mới

### Một: trạng thái lá có đúng không?

Summary của một phần tử phải khớp định nghĩa, không lấy đơn vị làm lá mặc định. Với tổng đoạn con không rỗng, lá âm phải có best âm; với count cực đại, lá có count 1.

### Hai: dữ liệu con có đủ để gộp không?

Hãy thử tìm hai đoạn khác nhau có cùng summary nhưng khi ghép với cùng một đoạn khác lại cho câu trả lời khác. Nếu tìm được, summary đang mất thông tin cần thiết.

Ví dụ chỉ lưu best của đoạn con là thiếu: hai đoạn cùng best nhưng khác suffix có thể tương tác khác nhau với prefix của đoạn bên phải.

### Ba: đơn vị đúng cả bên trái và bên phải không?

Kiểm tra op(e,A) và op(A,e), không chỉ một hướng. Với phép không giao hoán, một giá trị chỉ trung hòa ở một phía chưa đủ cho khung tích lũy hai phía và các lá đệm.

Phải gồm các trạng thái có giá trị âm, bằng 0 và những trạng thái mà các trường phụ khác nhau. Một sentinel tình cờ đúng với dữ liệu dương không phải đơn vị cho toàn miền.

### Bốn: merge đúng thứ tự và có tính kết hợp không?

Với các đoạn nhỏ X,Y,Z, so:

```text
op(op(summary(X),summary(Y)),summary(Z)).
op(summary(X),op(summary(Y),summary(Z))).
summary(X nối Y nối Z) tính trực tiếp.
```

Sinh trạng thái từ các đoạn thật sẽ kiểm tra đúng miền có thể xuất hiện, thay vì tạo các bộ trường mâu thuẫn với định nghĩa rồi đòi chúng mô tả một dãy hợp lệ.

Một template tổng quát cần hợp đồng op đúng trên miền trạng thái nó có thể đưa vào. Nếu dùng một định nghĩa monoid trên mọi S, op phải đáp ứng tính chất trên miền đã chọn. Việc dùng test nhỏ là cách tìm lỗi, còn chứng minh từ ý nghĩa đoạn là cơ sở để áp dụng cho mọi kích thước.

## 20. Kiểm thử chương trình tổng, min, max

### Các ca có chủ đích

| Dãy hoặc thao tác | Kết quả cần kiểm tra |
|---|---|
| n bằng 0, QUERY 0 0 | EMPTY |
| Một phần tử -5, QUERY 0 1 | Tổng, min, max đều -5 |
| Bất kỳ dãy nào, QUERY i i | EMPTY, không đọc min hay max của rỗng |
| `[2,4,6]`, hỏi toàn dãy | `12 2 6`, lá đệm không kéo min về 0 |
| `[-8,-3,-5]`, hỏi toàn dãy | `-16 -8 -3`, lá đệm không kéo max về 0 |
| SET một phần tử thành chính nó | Mọi truy vấn giữ nguyên |
| SET một điểm từ dương sang âm rồi tăng trở lại | Cả ba trường đều được tính lại |
| QUERY từng đoạn độ dài 1 | Summary trùng giá trị hiện tại của đúng phần tử |
| n quanh lũy thừa hai như 7,8,9 | Kiểm tra lá đệm và biên base |
| Giá trị gần giới hạn, đoạn dài | Tổng dùng kiểu rộng |

Ví dụ n bằng 3 đặc biệt hữu ích: base bằng 4, có một lá đệm. Một đơn vị sai có thể không lộ khi n đúng lũy thừa hai hoặc khi truy vấn không đi qua phần có dữ liệu đệm.

### Đối chiếu bằng quét trực tiếp

Trên n nhỏ, giữ mảng a tham chiếu. SET sửa a[p]. QUERY không rỗng quét a[l..r-1] để tính sum, min, max; rỗng trả EMPTY.

Sinh nhiều cập nhật tăng, giảm, số âm, số trùng và các khoảng nằm sát biên. So kết quả sau mọi lệnh. Khi khác nhau, lưu đầu vào và hạt giống nếu có rồi tìm truy vấn đầu tiên sai.

Có thể so summary của toàn dãy với summary của hai nửa gộp lại:

```text
query(l,r) = op(query(l,m), query(m,r)), với l ≤ m ≤ r.
```

Đẳng thức phải giữ đúng thứ tự hai vế trong op. Với bài cho phép query rỗng, chọn m bằng l hoặc r cũng kiểm tra hai phía của đơn vị.

### Kiểm tra riêng khung cho phép không giao hoán

Dùng các ký tự phân biệt hoặc hàm affine trên một dãy ngắn. Ví dụ tám ký tự `a..h`, hỏi [1,7) phải ghép thành `bcdefg`.

Trong truy vấn ấy, phía phải có thể lấy g trước rồi khối ef sau. Thứ tự đúng là ef nối g. Nếu thêm khối sau vào cuối accumulator phải, có thể nhận `bcdgef`, làm lộ lỗi mà sum không phát hiện được.

Không dùng nhiều ký tự giống nhau hoặc những hàm tình cờ giao hoán để kiểm tra thứ tự. Dữ liệu cần làm khác biệt giữa hai thứ tự có thể quan sát được.

Các kiểm thử trong bài là hướng dẫn thực hành. Tài liệu không tuyên bố mã đã được chạy, đo hiệu năng hoặc được chấp nhận trên một hệ thống chấm cụ thể.

## 21. Giới hạn mở rộng: có merge không nghĩa là có lazy update

Cây hiện tại hỗ trợ gán một điểm rồi tính lại tổ tiên. Một lệnh cập nhật cả đoạn không tự trở thành logarithm chỉ vì đã có merge và e.

Ví dụ biết min của một đoạn không đủ biết tổng mới sau khi nhân hoặc gán theo mọi quy tắc tùy ý. Muốn cập nhật nhanh nhiều phần tử, cần biết tác động lên summary mà không đi tới mọi lá, đồng thời có cách kết hợp các cập nhật đang chờ.

Một thiết kế lazy cần thêm:

```text
Kiểu thao tác cập nhật.
Phần tử không làm gì của thao tác.
Cách một thao tác biến đổi summary.
Cách ghép hai thao tác theo đúng thứ tự thời gian.
```

Các điều kiện này khác với chỉ tính kết hợp của merge đoạn. Một summary đủ cho truy vấn có thể vẫn thiếu trường để áp dụng cập nhật hàng loạt; ví dụ cộng x vào mọi phần tử làm sum tăng length*x, nên cần biết length hoặc độ dài đoạn từ cấu trúc.

Không lấy point SET trong mã rồi lặp cho mọi phần tử của một đoạn và báo thời gian O(log n). Cách ấy có thể đúng về kết quả nhưng chi phí theo độ dài đoạn nhân logarithm.

Nếu bài chỉ cần tổng với cộng điểm, Fenwick thường có giao diện nhỏ hơn. Nếu cần một phép gộp kết hợp không có nghịch đảo hoặc summary nhiều trường, segment tree cho khung phù hợp hơn. Chọn theo phép cập nhật và truy vấn thực tế thay vì thêm tính năng chưa cần.

## 22. Đọc kết quả chấm để tìm lớp thiết kế sai

| Biểu hiện | Điểm cần xem trước |
|---|---|
| Chỉ sai khi n không là lũy thừa hai | Lá đệm có dùng đúng e không? |
| Min sai trên dãy dương | Có lấy 0 làm đơn vị min mà không xử lý rỗng không? |
| Max sai trên dãy âm | Có vô tình cho đoạn rỗng giá trị 0 tham gia max không? |
| Sum đúng, min/max sai sau SET | Có tạo lại đủ trường summary của lá không? |
| Các đoạn rỗng trả số vô nghĩa | Giao diện đầu ra có xử lý trạng thái e đúng yêu cầu không? |
| Tổng đúng nhưng phép hợp thành hoặc đoạn con sai | Có đảo thứ tự con hoặc accumulator bên phải không? |
| Kết quả phụ thuộc cách chia đoạn | Op có thật sự kết hợp hoặc summary có đủ thông tin không? |
| Sai ở giá trị lớn | Sum hoặc biểu thức merge có bị tràn trước khi gán kiểu rộng không? |
| TLE dù có segment tree | Merge có sao chép chuỗi, vector dài hoặc truy vấn có đang duyệt nhiều lá không? |
| MLE | Có nhân đủ số nút với sizeof trạng thái và dữ liệu nguồn còn giữ không? |

Nếu cây xây đúng nhưng cập nhật làm sai, kiểm tra đường từ lá lên gốc và cách gán summary mới. Nếu lỗi có cả trước mọi cập nhật, thử kiểm tra từng nút có bằng summary của đoạn nó đại diện không.

Nếu chỉ phép không giao hoán sai, đừng sửa toán học của summary trước khi kiểm tra thứ tự của khung. Nếu một phép gộp mới sai ngay cả trên hai đoạn nhỏ tính tay, lỗi nằm ở hợp đồng trạng thái chứ chưa cần xét chỉ số cây.

## 23. Bài tập tự luyện

### Bài 1: chọn phần tử đơn vị

Nêu phần tử đơn vị cho tổng, min, max, GCD số không âm và ghép chuỗi. Với max trên dãy số nguyên âm, giải thích vì sao số 0 không phải một đơn vị hợp lệ nếu không có cờ rỗng.

### Bài 2: phát hiện phép gộp sai

Một người lưu trung bình của đoạn và gộp bằng trung bình của hai con. Dùng đoạn trái `[10]`, phải `[2,2,2]` để chứng minh sai. Đề xuất summary, lá và e giúp tính được trung bình đúng sau truy vấn.

### Bài 3: cực đại và số lượng

Đoạn trái có max 7 xuất hiện hai lần, đoạn phải có max 5 xuất hiện ba lần. Summary ghép là gì? Nếu đoạn phải cũng có max 7 xuất hiện ba lần, kết quả đổi thế nào? Đoạn rỗng phải có count bao nhiêu?

### Bài 4: giữ thứ tự hàm

Hai phần tử là `f(x)=2x+1`, `g(x)=3x+4`, áp dụng f trước g. Summary của đoạn có hệ số nào? Nếu khung gộp đảo hai con, kết quả tại x bằng 1 thay đổi thế nào?

### Bài 5: trạng thái đủ thông tin cho đoạn con

Ghép L là `[-100,5]` với R là `[6,-100]`. Tính sum, prefix, suffix, best của đoạn ghép theo yêu cầu đoạn con không rỗng. Tại sao chỉ lấy max(L.best,R.best) bị thiếu?

### Bài 6: phân tích tài nguyên

Một cây có O(n) nút nhưng mỗi nút giữ cả vector mọi phần tử trong đoạn, merge sao chép các phần tử của hai con. Vì sao không thể chỉ nhìn số nút rồi kết luận dựng O(n), bộ nhớ O(n), truy vấn O(log n) như cây summary cố định?

### Gợi ý tự đối chiếu

**Bài 1.** Lần lượt là 0, +INF đủ lớn, -INF đủ nhỏ, 0, chuỗi rỗng; hoặc các trạng thái rỗng có xử lý phù hợp. Max(0,-5) bằng 0 khác -5, nên 0 không trung hòa trên miền ấy.

**Bài 2.** Trung bình ghép thật bằng 4, không phải 6. Giữ `(sum,length)`, lá x là `(x,1)`, e là `(0,0)`, gộp cộng từng trường. Chỉ chia khi length dương.

**Bài 3.** Kết quả đầu là `(7,2)`, trường hợp hòa là `(7,5)`. Count của rỗng bằng 0 và không được đóng góp như một phần tử cực đại thật.

**Bài 4.** G hợp thành F là `6x+7`, tại x bằng 1 cho 13. Đảo lại là `6x+9`, tại x bằng 1 cho 15. Hợp thành có tính kết hợp nhưng cần giữ thứ tự.

**Bài 5.** Dãy ghép `[-100,5,6,-100]` có sum -189, prefix -89, suffix -89, best 11. Đoạn `[5,6]` đi qua biên, lớn hơn best từng con là 5 và 6, nên phải xét L.suffix+R.prefix.

**Bài 6.** Số dữ liệu trong một nút không còn hằng số. Mỗi phần tử có thể được giữ ở nhiều tầng, và mỗi lần merge có thể sao chép một đoạn dài. Cần đếm tổng dữ liệu và chi phí sao chép trên các nút được dựng hoặc truy vấn, không áp nguyên cận theo số lời gọi merge.

Segment tree dùng tốt khi bản tóm tắt đoạn đủ thông tin, phép gộp biểu diễn đúng việc nối hai đoạn và phần tử đơn vị biểu diễn đúng đoạn rỗng. Khung cây chỉ thay cách nhóm các đoạn; giữ tính kết hợp và thứ tự trái sang phải là điều giúp cách nhóm ấy không làm thay đổi câu trả lời.