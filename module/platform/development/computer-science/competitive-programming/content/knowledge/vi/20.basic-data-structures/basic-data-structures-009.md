# Lựa chọn cấu trúc theo thao tác cập nhật và truy vấn thực tế

Một bài toán nói về hàng người không nhất thiết cần queue, bài nói về tập số không nhất thiết cần set, và bài có nhiều truy vấn không nhất thiết cần segment tree. Cấu trúc phù hợp được quyết định bởi những thao tác phải thực hiện và thông tin cần trả lời sau mỗi lần thay đổi.

Chọn đúng cấu trúc thường bắt đầu bằng việc viết lại đề thành một hợp đồng ngắn: lưu những gì, thay đổi thế nào, hỏi điều gì, có giữ phần tử trùng không và phải trả lời ở thời điểm nào. Sau đó tính tổng chi phí trên toàn bộ chuỗi thao tác, thay vì chỉ nhìn một phép tìm kiếm có vẻ nhanh.

Bài học dùng hai ví dụ chính: chọn một vé giá lớn nhất không vượt ngân sách rồi xóa đúng vé đó; và truy vấn tổng đoạn khi có phép gán một phần tử. Các ví dụ giúp so sánh những lựa chọn tưởng gần nhau nhưng có khả năng cập nhật, truy vấn khác nhau.

## 1. Viết hợp đồng thao tác trước khi chọn container

Một bản tóm tắt nên có các mục sau:

| Mục | Câu hỏi cần trả lời |
|---|---|
| Dữ liệu | Dãy có vị trí, tập khóa, đa tập có bản sao hay cặp khóa và giá trị? |
| Cập nhật | Thêm, xóa, gán, cộng thêm, đổi ưu tiên hay cập nhật cả đoạn? |
| Truy vấn | Có tồn tại, số lần xuất hiện, cực trị, phần tử gần ngưỡng, tổng đoạn hay phần tử thứ k? |
| Thứ tự | Thứ tự đầu vào, thứ tự khóa, FIFO, LIFO hay thứ tự ưu tiên? |
| Thời điểm | Phải trả ngay sau mỗi lệnh hay được phép xử lý lại toàn bộ ngoại tuyến? |
| Quy mô | Có tối đa bao nhiêu phần tử sống, cập nhật và truy vấn? |
| Quy tắc phụ | Có dữ liệu trùng, giá trị âm, yêu cầu giữ id hoặc xử lý hòa không? |

Ví dụ một yêu cầu cụ thể là:

```text
Lưu nhiều vé, có thể cùng giá.
Mỗi khách đưa một ngân sách x.
Tìm giá vé lớn nhất không vượt x trong số vé còn lại.
Nếu có, trả giá và xóa đúng một vé.
Khách sau nhìn thấy kết quả xóa của khách trước.
```

Đây là truy vấn tiền nhiệm có ngưỡng trên một đa tập thay đổi. Mô tả này chỉ ra yêu cầu cần thiết rõ hơn câu “cần lấy vé tốt nhất”.

## 2. Phân biệt những truy vấn thường bị gom chung

Cùng lưu các số `[2, 5, 5, 9]`, nhưng những câu hỏi sau khác nhau:

| Câu hỏi | Đáp án ví dụ |
|---|---|
| Có số 5 không? | Có |
| Số 5 xuất hiện bao nhiêu lần? | 2 |
| Số lớn nhất toàn bộ là gì? | 9 |
| Số lớn nhất không vượt 6 là gì? | 5 |
| Có bao nhiêu phần tử không vượt 6? | 3 |
| Phần tử thứ ba nếu sắp tăng là gì? | 5 |
| Tổng các phần tử có giá trị từ 3 đến 8 là gì? | 10 |

Một cấu trúc hỗ trợ nhanh câu hỏi này chưa chắc hỗ trợ nhanh câu hỏi khác. Heap cho cực trị toàn cục, nhưng không tự cho tiền nhiệm theo mọi ngưỡng x. Set có lower_bound, nhưng không có sẵn thao tác lấy hạng thứ k trong thời gian logarithm qua giao diện chuẩn C++17.

Thêm vào đó, tổng theo **đoạn chỉ số** khác tổng theo **khoảng giá trị**. Trong dãy `[9, 2, 5, 5]`, đoạn chỉ số đầu tiên có thể chứa 9, trong khi khoảng giá trị từ 2 đến 5 chứa những phần tử ở các vị trí khác. Miền đặt cây hay mảng phải khớp miền truy vấn.

## 3. Bắt đầu bằng phương án đơn giản và tính cả chuỗi lệnh

Một bản quét trực tiếp có thể là lựa chọn tốt khi số truy vấn nhỏ. Nó cũng tạo lời giải tham chiếu dễ kiểm tra trước khi tối ưu.

Với n phần tử và q lần hỏi phần tử tốt nhất theo ngưỡng:

```text
Quét toàn bộ mỗi lần: O(nq) trong trường hợp xấu nhất.
```

Nếu n bằng 20 và q bằng 100, đây chỉ là một quy mô nhỏ. Nếu cả hai lên đến 200000, tích có thể lên tới hàng chục tỷ lần kiểm tra và cần cấu trúc khác.

Tuy nhiên, phải tính cả cập nhật. Một phương án dùng tìm kiếm nhị phân O(log n) rồi xóa giữa vector O(n) vẫn có chi phí tuyến tính cho một lần bán vé. Chỉ ghi thời gian của bước tìm không mô tả được lời giải.

Tương tự, một truy vấn O(1) nhờ tổng tiền tố có thể đi cùng cập nhật O(n) để dựng lại các tổng sau mỗi phép gán. Quy tắc chọn dựa vào tổng số lần gọi từng thao tác, không chỉ một cột trong bảng độ phức tạp.

## 4. Dữ liệu tĩnh và dữ liệu động làm thay đổi lựa chọn

### Dữ liệu tĩnh

Nếu dữ liệu không đổi sau khi đọc, có thể đầu tư tiền xử lý:

- Sắp một vector để tìm kiếm theo giá trị.
- Dựng tổng tiền tố để trả tổng đoạn.
- Nén tọa độ để làm nhỏ miền chỉ số.
- Xây một cấu trúc truy vấn chuyên biệt khi số câu hỏi đủ lớn.

Ví dụ, trên vector đã sắp tăng, số phần tử không vượt x là vị trí upper_bound(x), và lấy phần tử theo hạng chỉ là truy cập chỉ số. Những phép đó thuận tiện vì toàn bộ thứ tự đã cố định.

### Dữ liệu động

Nếu thêm hoặc xóa giữa chuỗi truy vấn, phải duy trì thông tin tiền xử lý. Một vector đã sắp không tự giữ thứ tự nếu push_back một giá trị tùy ý; một mảng prefix sum không tự sửa khi a[i] đổi.

Cần chọn một trong các hướng:

```text
Chấp nhận cập nhật đắt vì số cập nhật ít.
Dùng cấu trúc hỗ trợ cập nhật phù hợp.
Tổ chức lại xử lý ngoại tuyến nếu đề cho phép và có chứng minh.
```

Không xóa từ “động” bằng cách chỉ thêm một bước sort sau mọi lần sửa mà không tính lại chi phí tổng.

## 5. Bài toán vé: so sánh các cấu trúc ứng viên

Cần tìm giá lớn nhất không vượt x, xóa một bản sao, giữ mọi vé khác cho khách sau.

| Phương án | Khả năng và hạn chế |
|---|---|
| Vector chưa sắp | Quét để tìm vé hợp lệ tốt nhất, có thể O(n) mỗi khách |
| Vector đã sắp, xóa trực tiếp | Tìm O(log n), nhưng xóa có thể dịch O(n) phần tử |
| Max-heap | Chỉ biết giá lớn nhất toàn bộ; không tìm nhanh vé tốt nhất dưới mọi ngưỡng |
| Unordered_map tần suất | Biết có đúng giá p hoặc còn bao nhiêu, không cho thứ tự giá gần ngưỡng |
| Set giá | Có thứ tự nhưng tự gộp giá trùng, làm mất bản sao nếu chỉ dùng set đơn thuần |
| Multiset giá | Có thứ tự, giữ bản sao, tìm cận và xóa một phần tử |
| Map giá sang số lượng | Có thứ tự theo giá, giữ số lượng tại mỗi giá, cần quản lý khóa khi hết vé |

Multiset là lựa chọn trực tiếp cho bài mẫu. Map đếm có thể dùng ít nút hơn nếu nhiều vé trùng giá, nhưng cần giảm số lượng đúng và xóa khóa khi số lượng về 0. Không có yêu cầu chọn một cấu trúc giống nhau cho mọi phân bố dữ liệu; cả hai cần được đánh giá theo thao tác và bộ nhớ.

### Vì sao không bỏ vé đắt khỏi heap để tìm vé rẻ hơn?

Giả sử còn vé `[5, 10]`, khách đầu có ngân sách 6, khách sau có ngân sách 10. Vé 10 không phù hợp khách đầu nhưng vẫn cần cho khách sau.

Nếu pop rồi bỏ hẳn mọi vé vượt 6, làm mất vé 10 hợp lệ về sau. Nếu tạm lấy các vé đắt ra rồi thêm lại sau mỗi khách, một nhóm vé có thể bị lấy ra và đưa lại rất nhiều lần, không còn cận một pop cho mỗi vé.

Heap không sai về cực trị; nó thiếu thao tác tiền nhiệm theo ngưỡng mà bài yêu cầu.

## 6. Đề bài bán vé đầy đủ

Ban đầu có n vé. Vé i có giá price[i]; các vé cùng giá vẫn là những vé riêng. Có q khách đến theo thứ tự cho trước. Khách có ngân sách x phải nhận vé còn lại có giá lớn nhất không vượt x. Nếu có nhiều vé cùng giá đó, bán đúng một vé. Nếu không có, không thay đổi kho.

Sau mỗi khách, in giá được bán hoặc -1 nếu không có vé phù hợp.

Ràng buộc:

```text
0 ≤ n, q ≤ 200000
0 ≤ price[i], x ≤ 10^9
```

Đầu vào:

```text
n q
price[0] price[1] ... price[n - 1]
x[0] x[1] ... x[q - 1]
```

Không có số giá nếu n bằng 0, không có số ngân sách nếu q bằng 0. Các số có thể xuống dòng tùy ý vì chương trình đọc theo token.

Ví dụ:

```text
Input
4 5
5 5 9 12
6 5 8 20 20

Output
5
5
-1
12
9
```

Hai khách đầu mua hai bản sao giá 5. Khách ngân sách 8 không còn vé phù hợp; các vé 9 và 12 vẫn được giữ. Sau đó bán 12 cho khách ngân sách 20 rồi bán 9 cho khách cuối.

Giá vé không âm nên -1 không trùng một giá hợp lệ. Nếu đề cho giá âm và dùng một dấu hiệu khác cho thất bại, phải thay định dạng trả lời tương ứng.

## 7. Tìm tiền nhiệm bằng upper_bound

Với multiset tăng dần, `upper_bound(x)` trả iterator tới phần tử đầu tiên lớn hơn x, hoặc end nếu không có. Phép tìm thành viên này có thời gian logarithm theo số phần tử, theo [cppreference: multiset::upper_bound](https://en.cppreference.com/cpp/container/multiset/upper_bound).

Nếu iterator trả về bằng begin, không có phần tử nào trước nó và không có giá nào không vượt x. Điều này cũng xử lý multiset rỗng vì begin bằng end.

Nếu khác begin, lùi một bước:

```cpp
auto it = tickets.upper_bound(budget);
if (it == tickets.begin()) {
    // Không có vé hợp lệ.
} else {
    --it;
    // *it là giá lớn nhất không vượt budget.
}
```

Nếu mọi vé đều không vượt x, upper_bound trả end. Lùi từ end là hợp lệ khi tập không rỗng; kiểm tra khác begin ở trên bảo đảm điều kiện đó.

Không lùi begin. Không dereference end. Không dùng lower_bound(x) rồi lùi vô điều kiện: lower_bound trỏ đến phần tử đầu tiên không nhỏ hơn x, nên có thể đang trỏ đúng một vé giá x mà ta cần bán.

### Xóa một bản sao bằng iterator

```cpp
int soldPrice = *it;
tickets.erase(it);
```

Khác với:

```cpp
tickets.erase(soldPrice);
```

Theo [cppreference: multiset::erase](https://en.cppreference.com/cpp/container/multiset/erase), overload nhận khóa xóa mọi phần tử tương đương khóa, còn overload nhận iterator xóa phần tử cụ thể ấy. Bài bán một vé cần cách thứ nhất theo iterator.

Đọc giá vào một biến trước erase. Iterator và tham chiếu tới phần tử bị xóa không còn dùng được; không in `*it` sau khi đã xóa nó.

## 8. Chương trình C++17 cho bài bán vé

```cpp
#include <iostream>
#include <set>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    std::multiset<int> tickets;
    for (int i = 0; i < n; ++i) {
        int price;
        std::cin >> price;
        tickets.insert(price);
    }

    for (int i = 0; i < queryCount; ++i) {
        int budget;
        std::cin >> budget;

        auto it = tickets.upper_bound(budget);
        if (it == tickets.begin()) {
            std::cout << -1 << '\n';
            continue;
        }

        --it;
        int soldPrice = *it;
        tickets.erase(it);
        std::cout << soldPrice << '\n';
    }

    return 0;
}
```

### Chứng minh

Trước mỗi khách, multiset chứa đúng giá và số bản sao của những vé chưa bán. Đúng tại cơ sở vì mỗi vé đầu vào được thêm một lần.

Upper_bound xác định ranh giới giữa các vé không vượt ngân sách và các vé lớn hơn. Nếu ranh giới là begin thì nhóm hợp lệ rỗng; chương trình trả -1 và giữ nguyên kho.

Nếu có phần tử trước ranh giới, nó là giá lớn nhất trong nhóm hợp lệ. Chương trình trả giá đó và xóa đúng một phần tử, nên kho sau khách trùng kho theo quy tắc đề. Bất biến tiếp tục đúng cho khách sau.

Đây là mô phỏng một quy tắc lựa chọn được đề yêu cầu, không phải chứng minh một mục tiêu khác như tối đa doanh thu tổng cộng. Nếu đề chỉ cho phép chọn tùy ý để tối ưu toàn bộ khách, cần xây dựng lập luận cho mục tiêu đó thay vì mặc định quy tắc bán của bài mẫu.

### Độ phức tạp

Thêm n vé bằng các lần insert có thời gian O(n log(n + 1)). Mỗi khách có một upper_bound và có thể xóa một iterator. Cận logarithm cho cả lượt đủ để kết luận:

```text
Tổng thời gian: O((n + q) log(n + 2)).
Bộ nhớ phụ: O(n) phần tử multiset.
```

Cận log(n + 2) tránh cách viết log 0 khi kho ban đầu rỗng. Bộ nhớ thực có phần quản lý nút, không chỉ n lần sizeof(int). Khi giá trùng nhiều, map tần suất là một cách lưu khác đáng cân nhắc nếu cần giảm số nút.

Dùng hàm upper_bound thành viên của multiset. Gọi `std::upper_bound(tickets.begin(), tickets.end(), budget)` có thể vẫn cần tuyến tính số bước tăng iterator vì iterator của cây không có truy cập ngẫu nhiên, dù số so sánh logarithm.

## 9. Bài truy vấn tổng: dữ liệu tĩnh có lời giải đơn giản hơn

Với dãy cố định a[0..n-1], cần tổng nửa khoảng `[left, right)`, đặt:

```text
prefix[0] = 0.
prefix[i + 1] = prefix[i] + a[i].
```

Khi không có cập nhật:

```text
sum(left, right) = prefix[right] - prefix[left].
```

Tiền xử lý O(n), mỗi truy vấn O(1), bộ nhớ O(n). Các số âm không làm công thức tổng sai vì nó dựa trên phép cộng và trừ, không dựa trên tính đơn điệu.

Ví dụ a bằng `[3, -2, 5, 1]`:

```text
prefix = [0, 3, 1, 6, 7].
sum(1, 4) = 7 - 3 = 4.
sum(2, 2) = 0.
```

Nếu chỉ có câu hỏi tổng trên dữ liệu tĩnh, Fenwick hay segment tree thường thêm chi phí logarithm và mã cài đặt mà bài không cần.

Nếu toàn bộ cập nhật điểm được áp dụng trước mọi truy vấn, có thể cập nhật trực tiếp mảng rồi xây prefix một lần sau cùng. Không cần duy trì một cây trong lúc chưa ai hỏi dữ liệu trung gian.

Thời điểm truy vấn quan trọng như tên phép cập nhật: “có cập nhật” không tự đồng nghĩa “phải trả tổng động sau mọi cập nhật”.

## 10. Cập nhật gán điểm xen kẽ truy vấn tổng

Bây giờ có hai lệnh:

```text
SET position value: gán a[position] thành value.
SUM left right: hỏi tổng các phần tử trong [left, right).
```

Phải trả lời theo đúng chuỗi lệnh, mỗi SUM nhìn thấy mọi SET trước nó và không nhìn thấy SET sau nó.

So sánh:

| Cách làm | SET | SUM | Khi nào đáng cân nhắc? |
|---|---:|---:|---|
| Mảng trực tiếp, mỗi SUM quét | O(1) | O(n) xấu nhất | Rất ít truy vấn tổng hoặc các đoạn ngắn |
| Prefix sum dựng lại sau SET | O(n) xấu nhất | O(1) | Rất ít lần đổi dữ liệu, nhiều câu hỏi giữa các lần đổi |
| Fenwick sum | O(log n) | O(log n) | Cập nhật điểm và tổng đoạn xen kẽ nhiều |
| Segment tree sum | O(log n) | O(log n) | Cần thêm phép tổng hợp hoặc khả năng khác phù hợp cây đoạn |

Nếu có U lần SET và Q lần SUM dài, mảng quét có tổng theo `O(n + U + Qn)`. Dựng lại prefix theo mỗi cập nhật có tổng theo `O(n(U + 1) + Q)`. Không chọn chỉ từ việc O(1) ở một cột mà bỏ cột còn lại.

Fenwick sum phù hợp vì tổng đoạn có thể lấy bằng hiệu hai tổng tiền tố, còn phép gán điểm chuyển được thành cộng chênh lệch:

```text
delta = giá trị mới - giá trị cũ.
```

Cần giữ giá trị hiện tại của a[position] để tính delta. Cộng thẳng value mới vào cây sau mỗi SET sẽ biến phép gán thành phép cộng và cho kết quả sai sau những cập nhật lặp cùng vị trí.

## 11. Đề và mã C++17 cho tổng động bằng Fenwick

### Đề bài

Cho n số nguyên và q lệnh SET, SUM như đã định nghĩa. Chỉ số bắt đầu từ 0, SUM dùng nửa khoảng đóng trái mở phải.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
-10^9 ≤ giá trị ban đầu và giá trị gán mới ≤ 10^9
0 ≤ position < n
0 ≤ left ≤ right ≤ n
```

Đầu vào gồm `n q`, n số ban đầu rồi q dòng lệnh. Mỗi SUM in một dòng kết quả; SET không in gì.

Ví dụ:

```text
Input
4 5
3 -2 5 1
SUM 0 4
SET 2 -4
SUM 1 4
SUM 2 2
SUM 0 1

Output
7
-5
0
3
```

Sau SET, dãy là `[3, -2, -4, 1]`; tổng các vị trí 1, 2, 3 bằng -5.

### Giao diện Fenwick

Dùng hai hàm:

```text
add(position, delta): cộng delta vào một vị trí 0-based.
prefixSum(end): tổng các vị trí trong [0, end).
```

Bên trong cây dùng chỉ số từ 1. Khi cập nhật vị trí p của dãy, bắt đầu từ p + 1. Khi hỏi tổng của end phần tử đầu, bắt đầu ngay từ end.

Cách tổ chức tổng tiền tố và cập nhật điểm logarithm là chức năng cơ bản của [Fenwick tree tại cp-algorithms](https://cp-algorithms.com/data_structures/fenwick.html). Bài này dùng quy ước biên nửa khoảng để thống nhất với đầu vào.

```cpp
#include <iostream>
#include <string>
#include <vector>

class FenwickSum {
private:
    int size;
    std::vector<long long> tree;

public:
    explicit FenwickSum(int n) : size(n), tree(n + 1, 0) {}

    void add(int position, long long delta) {
        for (int p = position + 1; p <= size; p += p & -p) {
            tree[p] += delta;
        }
    }

    long long prefixSum(int end) const {
        long long result = 0;
        for (int p = end; p > 0; p -= p & -p) {
            result += tree[p];
        }
        return result;
    }

    long long rangeSum(int left, int right) const {
        return prefixSum(right) - prefixSum(left);
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    std::vector<long long> values(n);
    FenwickSum fenwick(n);

    for (int i = 0; i < n; ++i) {
        std::cin >> values[i];
        fenwick.add(i, values[i]);
    }

    for (int i = 0; i < queryCount; ++i) {
        std::string command;
        std::cin >> command;

        if (command == "SET") {
            int position;
            long long newValue;
            std::cin >> position >> newValue;

            long long delta = newValue - values[position];
            fenwick.add(position, delta);
            values[position] = newValue;
        } else if (command == "SUM") {
            int left, right;
            std::cin >> left >> right;
            std::cout << fenwick.rangeSum(left, right) << '\n';
        }
    }

    return 0;
}
```

### Tính đúng và tài nguyên

Mỗi nút Fenwick lưu tổng một đoạn xác định. Add cộng delta vào đúng những nút có đoạn chứa vị trí đổi; các đoạn không chứa nó không đổi. PrefixSum gộp các đoạn không giao nhau phủ đúng tiền tố cần hỏi.

Khi SET, delta là chênh lệch giữa giá trị mới và giá trị hiện tại, nên cây sau cập nhật tiếp tục biểu diễn đúng dãy. Hiệu hai tổng tiền tố trả đúng tổng `[left, right)`. Khi left bằng right, hiệu bằng 0 mà không cần trường hợp riêng.

Chương trình khởi tạo bằng n lần add, nên thời gian khởi tạo O(n log(n + 1)); các biến thể dựng tuyến tính tồn tại nhưng không được cài trong mã này. Tổng thời gian là `O((n + q) log(n + 1))`, bộ nhớ phụ O(n).

Tổng một đoạn có độ lớn không vượt `n*10^9`, tối đa `2*10^14`; delta có độ lớn tối đa `2*10^9`. Dùng long long cho giá trị, chênh lệch và tổng giúp toàn bộ các biểu thức nằm trong miền đủ rộng theo ràng buộc.

Việc các phần tử có thể âm không ảnh hưởng phép tính tổng này. Nhưng nếu sau đó muốn tìm vị trí mà tổng tiền tố đạt một ngưỡng bằng một kỹ thuật dựa trên đơn điệu, điều kiện không âm của tần suất hoặc phần tử có thể trở nên cần thiết. Hai loại truy vấn khác nhau phải được kiểm tra riêng.

## 12. Đổi phép tổng hợp có thể buộc đổi cấu trúc

Tổng đoạn dùng được hiệu hai tổng tiền tố vì phép cộng có phép trừ tương ứng. Với min hoặc max, không có công thức lấy hiệu hai cực trị tiền tố.

Ví dụ:

```text
Dãy: [10, 1, 2].
Max tiền tố 3 phần tử: 10.
Max tiền tố 1 phần tử: 10.
Max đoạn chỉ gồm 1, 2: 2.
```

Lấy 10 trừ 10 không tạo được kết quả 2. Một cực trị ngoài đoạn có thể che mất toàn bộ thông tin của phần trong đoạn.

Nếu có gán điểm tùy ý và hỏi min đoạn, segment tree là một lựa chọn trực tiếp: lá giữ giá trị điểm, nút trong gộp min của hai con; sau gán, tính lại các nút tổ tiên. Nó không cần phép nghịch đảo của min.

Một số biến thể Fenwick min hoặc max chỉ hỗ trợ cập nhật theo một chiều, chẳng hạn chỉ cải thiện giá trị nhỏ nhất. Không dùng chúng như thể đã hỗ trợ mọi phép gán tăng, giảm.

Tương tự, thêm yêu cầu cập nhật cả đoạn làm bài toán khác với cập nhật điểm. Cần xét tính chất phép cập nhật và phép hỏi: mảng hiệu, nhiều Fenwick hoặc segment tree có cơ chế truyền lười có thể phù hợp các tổ hợp cụ thể. Không thay mọi cập nhật đoạn bằng một vòng lặp cập nhật từng điểm rồi tiếp tục ghi cận logarithm.

## 13. Khóa thưa hay khóa dày?

Giả sử chỉ cần tần suất của từng mã nguyên.

### Miền mã nhỏ, có cận rõ

Nếu mã nằm trong `0..M-1` và M phù hợp bộ nhớ, mảng đếm cho:

```text
Tăng hoặc giảm một tần suất: O(1).
Hỏi đúng một tần suất: O(1).
Khởi tạo toàn bộ mảng: O(M).
Bộ nhớ: O(M).
```

Phép tra cứu không cần cấu trúc cây hoặc băm. Tuy nhiên, nếu có nhiều test nhỏ và M rất lớn so với số mã xuất hiện, bước xóa cả M ô ở mỗi test có thể là công việc chính. Có thể lưu danh sách ô đã chạm hoặc chọn cấu trúc theo khóa thưa, với quản lý trạng thái đúng giữa các test.

### Miền mã lớn, ít khóa xuất hiện

Map hoặc unordered_map tránh cấp một ô cho mọi giá trị nguyên trong miền rộng. Unordered_map hỗ trợ tra cứu, thêm, xóa theo khóa với thời gian trung bình hằng số, nhưng không duy trì thứ tự; đặc điểm này được mô tả tại [cppreference: std::unordered_map](https://en.cppreference.com/cpp/container/unordered_map).

Map có thứ tự khóa, cho tìm cận theo giá trị, với số bước logarithm. Bảng băm có thể có thao tác tuyến tính trong trường hợp xấu; phải phân biệt cận trung bình với cận xấu nhất khi đánh giá lời giải.

Nếu truy vấn chỉ hỏi có đúng mã x không, thứ tự có thể không cần. Nếu hỏi mã nhỏ nhất không nhỏ hơn x, thứ tự lại là thông tin cốt lõi. Đổi từ map sang unordered_map chỉ vì tra cứu đúng khóa nhanh hơn sẽ làm mất thao tác cần cho câu hỏi thứ hai.

### Truy vấn đọc không nên vô tình tạo khóa

Trong bảng tần suất, `++count[x]` cố ý tạo khóa mới khi cần. Nhưng `count[x]` để đọc một mã không có cũng có thể chèn giá trị 0.

Với C++17, dùng find khi cần đọc mà không sửa:

```cpp
auto it = count.find(x);
int answer = (it == count.end() ? 0 : it->second);
```

Nếu bài hỏi số mã đang xuất hiện, một khóa có tần suất 0 cần được phân biệt với mã thật còn tồn tại. Có thể xóa khóa khi tần suất về 0, hoặc giữ một biến số khóa có số lượng dương, theo bất biến cụ thể.

## 14. Số lần xuất hiện và hạng thứ k không giống nhau

Set giữ các khóa phân biệt. Multiset giữ nhiều phần tử bằng khóa. Map giá sang count giữ một khóa cho mỗi giá và số lượng trong mapped value.

Cần xác định:

```text
Hỏi số khóa phân biệt hay số phần tử tính cả bản sao?
Xóa một bản sao hay mọi bản sao?
Phần tử thứ k trong thứ tự các bản sao hay trong thứ tự khóa phân biệt?
```

Với multiset chuẩn, tìm iterator đến một giá bằng lower_bound có thời gian logarithm. Nhưng đếm số phần tử từ begin đến iterator đó bằng `std::distance` có thể cần đi qua từng nút, tức tuyến tính. `std::next(begin, k)` cũng không tự cho truy cập hạng O(log n).

Nếu cần nhiều truy vấn hạng và các giá trị có thể nén, một mảng tần suất kèm Fenwick hoặc segment tree đếm có thể hỗ trợ:

- Cập nhật số lượng tại một giá.
- Hỏi số phần tử có giá không vượt x bằng tổng tiền tố.
- Tìm vị trí của phần tử thứ k bằng cách đi trên tổng đếm, khi tần suất không âm và k hợp lệ.

Đó là một mô hình khác với chỉ dùng multiset lấy tiền nhiệm. Nó cần tọa độ, số lượng và phép tìm theo tổng. Không ghi cận logarithm cho thao tác hạng nếu chương trình vẫn dùng distance tuyến tính trên iterator cây.

Trong bài vé, có thể dùng cách đếm này nếu thực hiện đầy đủ việc tìm giá của bản sao cuối không vượt x, nhưng multiset là một cách diễn đạt ngắn hơn cho đúng thao tác đang hỏi. Thêm một yêu cầu đếm hoặc lấy hạng có thể làm cán cân thay đổi.

## 15. Trực tuyến và ngoại tuyến: biết trước dữ liệu không có nghĩa được đổi ngữ nghĩa

Trực tuyến ở đây nghĩa là phải xử lý câu hỏi theo trạng thái đúng tại thời điểm nó xuất hiện. Ngoại tuyến là được xem toàn bộ dữ liệu để tổ chức một thuật toán có thể xử lý theo thứ tự khác, rồi ghép kết quả lại đúng yêu cầu.

Hai tình huống cần phân biệt:

### Được biết mọi tọa độ cập nhật

Có thể đọc toàn bộ lệnh, gom các tọa độ sẽ xuất hiện, sắp xếp và nén. Sau tiền xử lý, vẫn chạy lại các lệnh theo thứ tự thời gian ban đầu để giữ đúng trạng thái.

Đây là dùng thông tin ngoại tuyến để xây miền lưu, không phải sắp xếp lại hiệu lực các cập nhật.

### Đổi thứ tự khách hoặc lệnh

Trong bài bán vé, hai vé 5, 9 và hai khách ngân sách 9 rồi 5 phải nhận lần lượt 9, 5 theo quy tắc. Việc đổi thứ tự khách có thể thay ai nhận giá nào trên những dữ liệu khác và không bảo toàn các kết quả theo thời gian nói chung.

Một bài chỉ yêu cầu ghép tối đa số khách mua được có thể cho phép chiến lược sắp khách, nhưng đó là mục tiêu khác. Muốn xử lý truy vấn theo thứ tự mới phải chứng minh phép đổi thứ tự không làm mất trạng thái mà mỗi truy vấn cần thấy, hoặc có cơ chế khôi phục trạng thái phù hợp.

Biết trước mọi lệnh SET không cho phép đưa hết chúng vào cây trước mọi SUM. Mỗi SUM chỉ nhìn những SET xảy ra trước nó.

## 16. Mật độ cập nhật và độ dài đoạn cũng là dữ kiện

Không phải trường hợp nào có cùng n, q cũng tạo cùng lượng công việc cho bản quét.

Nếu tổng độ dài mọi đoạn SUM là L, một cách quét trực tiếp tốn O(L) cho phần truy vấn, không nhất thiết n*q. Với mọi đoạn rất ngắn, bản mảng có thể đủ nhanh và đơn giản hơn một cấu trúc cây.

Nếu chỉ có một lần cập nhật rồi hàng trăm nghìn truy vấn, dựng lại prefix một lần có thể tốt hơn dùng O(log n) cho mọi câu hỏi. Nếu cập nhật và truy vấn dài xen kẽ liên tục, tiền xử lý lại cả dãy thường không còn phù hợp.

Một bảng phân tích nên dùng những đại lượng thật:

```text
N: số phần tử.
U: số lần cập nhật.
Q: số lần truy vấn.
L: tổng độ dài những vùng mà cách quét trực tiếp phải đọc.
S: số khóa phân biệt hoặc số trạng thái còn sống tối đa.
```

Không chọn một thuật toán chỉ vì nó có số mũ đẹp hơn khi đề còn cho một cận phụ làm tổng công việc của cách đơn giản nhỏ. Ngược lại, không dựa vào dữ liệu ví dụ ngắn để suy tổng độ dài truy vấn lớn nhất cũng nhỏ.

## 17. Bộ nhớ, cấp phát và kiểu phần tử có thể quyết định lựa chọn

Hai cấu trúc cùng O(n) bộ nhớ có thể khác lượng byte và cách truy cập:

- Vector chứa các phần tử liên tục và có capacity có thể lớn hơn size.
- Multiset, map thường có phần lưu nút và liên kết ngoài khóa, giá trị.
- Bảng băm có bucket và dữ liệu phần tử, cùng công việc khi rehash.
- Một cây đoạn thường giữ nhiều nút tổng hợp so với số phần tử gốc.
- Lazy deletion trong heap có thể giữ nhiều bản ghi cũ cho một thực thể thật.

Không suy số đo bộ nhớ chính xác chỉ từ số phần tử logic. Nếu bảng có nhiều container con, còn phải tính các đối tượng container và những vùng cấp riêng.

Kiểu dữ liệu cũng ảnh hưởng thao tác. Băm một chuỗi dài không có cùng chi phí với băm một số nguyên nhỏ. Di chuyển hoặc sao chép một bản ghi chứa cả vector có thể đắt hơn một mã id. Khi chỉ cần định danh và khóa ưu tiên, giữ dữ liệu gọn trong container giúp giảm công việc không cần thiết.

Tính ổn định của cách truy cập là một điều kiện thiết kế:

```text
Có giữ iterator hoặc tham chiếu qua lần thêm, xóa không?
Cấu trúc có cấp lại hoặc rehash không?
Chỉ số đang biểu diễn vị trí hay danh tính thực thể?
```

Trong bài vé, iterator chỉ dùng để đọc giá rồi xóa ngay, nên không cần giữ qua thao tác sau. Trong bài tổng, values cố định số phần tử, cập nhật theo chỉ số, nên không cần chèn, xóa làm đổi vị trí. Chọn giao diện đơn giản có thể loại cả một nhóm lỗi vòng đời.

## 18. Một cấu trúc giữ trạng thái thật, cấu trúc khác giữ ứng viên

Có bài cần kết hợp cấu trúc thay vì ép một container làm mọi việc. Ví dụ quản lý công việc vừa cần tìm theo id, vừa cần lấy ưu tiên nhỏ nhất:

```text
Bảng theo id giữ trạng thái hiện tại.
Heap giữ các ứng viên theo ưu tiên.
Version phân biệt bản ghi heap mới và bản đã cũ.
```

Trước khi trả top, bỏ các bản ghi không còn khớp trạng thái thật. Nếu hỏi số công việc đang hoạt động, không lấy heap.size vì nó có thể gồm bản ghi cũ; cần đếm active riêng.

Cách kết hợp đúng cần một bất biến nối hai cấu trúc, không chỉ hai container có những thao tác nhanh riêng rẽ. Mỗi thao tác thêm, hủy, đổi ưu tiên phải cập nhật những thông tin liên quan theo cùng quy tắc.

Một tình huống khác là vừa cần xuất dãy theo thứ tự đầu vào, vừa cần tần suất theo khóa. Có thể giữ vector làm nguồn thứ tự và map hoặc mảng đếm làm chỉ mục. Không sắp vector gốc rồi đánh mất thứ tự chỉ để có tra cứu nhanh nếu đề vẫn cần xuất theo vị trí ban đầu.

Bộ nhớ của các bản biểu diễn bổ sung cần được tính. Nếu chỉ cần một truy vấn cuối cùng, việc duy trì nhiều chỉ mục suốt quá trình có thể không cần thiết.

## 19. Một quy trình lựa chọn có thể dùng khi giải đề

1. **Viết trạng thái thật của bài.** Phân biệt phần tử, khóa, bản sao và id.
2. **Viết từng phép cập nhật và câu trả lời.** Dùng điều kiện chính xác như nhỏ hơn hay không lớn hơn, đúng K hay không quá K.
3. **Xác định thời điểm hiệu lực.** Dữ liệu tĩnh, cập nhật theo đợt hay lệnh xen kẽ.
4. **Lập lời giải đơn giản.** Tính tổng công việc theo ràng buộc để biết có cần tối ưu.
5. **Liệt kê ít nhất hai ứng viên nếu có đánh đổi.** Với mỗi ứng viên, ghi cả thời gian cập nhật, thời gian hỏi và bộ nhớ.
6. **Kiểm tra thao tác đắt bị che.** Dịch vector, tính distance trên iterator, tìm tuyến tính, sao chép hay rehash.
7. **Chọn giao diện và bất biến.** Mỗi thao tác cần giữ trạng thái gì sau khi hoàn tất?
8. **Tạo ca phân biệt các lựa chọn.** Ví dụ giá trùng để phân biệt set với multiset, ngân sách nhỏ rồi lớn để phát hiện heap làm mất vé.
9. **Đối chiếu với bản đơn giản trên ca nhỏ.** Sau đó kiểm tra quy mô lớn theo loại công việc thực tế.

Không cần chọn cấu trúc tổng quát nhất nếu một giao diện nhỏ hơn đã đủ. Nhưng cũng không bỏ một thao tác bắt buộc chỉ vì cấu trúc đang thích không hỗ trợ nó.

## 20. Kiểm thử bài bán vé theo hợp đồng thao tác

| Vé ban đầu | Ngân sách lần lượt | Kết quả | Điều cần kiểm tra |
|---|---|---|---|
| Rỗng | `0, 10` | `-1, -1` | Begin bằng end, không lùi iterator rỗng |
| `[5]` | `4, 5, 5` | `-1, 5, -1` | Không có vé không làm mất kho |
| `[5, 5]` | `5, 5, 5` | `5, 5, -1` | Giữ bản sao, chỉ xóa một vé |
| `[5, 10]` | `6, 10` | `5, 10` | Không loại hẳn vé lớn hơn khách hiện tại |
| `[3, 9]` | `9, 9` | `9, 3` | Chọn lớn nhất hợp lệ, kho giảm sau mỗi lượt |
| `[0, 0]` | `0, 0, 0` | `0, 0, -1` | Giá 0 hợp lệ, không dùng nó làm dấu rỗng |
| `[2, 7]` | `100, 100, 100` | `7, 2, -1` | Upper_bound trả end vẫn có thể lùi khi còn vé |

Nếu có n vé và q khách, số lần bán thành công không vượt min(n, q). Một lần thất bại không được đổi kho. Mỗi kết quả thành công phải không vượt ngân sách và trước khi xóa không còn giá nào hợp lệ lớn hơn nó.

Với dữ liệu nhỏ, dùng một vector cùng cờ đã bán. Mỗi khách quét các vé chưa bán để tìm giá hợp lệ lớn nhất rồi đánh dấu đúng một vị trí. So sánh toàn bộ dãy kết quả với multiset, không chỉ tổng giá cuối.

Hoán đổi thứ tự ban đầu của các vé không thay dãy kết quả theo giá vì kho là đa tập. Hoán đổi khách nói chung có thể đổi kết quả theo từng khách; không dùng nó như một quan hệ bất biến.

## 21. Kiểm thử bài tổng động theo ngữ nghĩa gán

Các ca cần có:

- n bằng 1, hỏi cả phần tử, gán rồi hỏi lại.
- SUM có left bằng right: kết quả 0.
- Hỏi toàn dãy `[0, n)` và từng phần tử `[i, i+1)`.
- SET một vị trí thành chính giá trị hiện tại: không đổi các tổng.
- SET cùng một vị trí nhiều lần: dùng giá trị gần nhất khi tính delta.
- Gán từ âm sang dương và từ dương sang âm.
- Nhiều cập nhật trước một truy vấn và nhiều truy vấn trước một cập nhật.
- Tổng vượt int dù từng phần tử còn trong int.

Ví dụ nhỏ:

```text
Dãy đầu: [5].
SET 0 2 → [2].
SET 0 7 → [7].
SUM 0 1 phải trả 7, không phải 14 hoặc một tổng cộng dồn khác.
```

Một bản tham chiếu lưu mảng trực tiếp và quét từng SUM là đủ rõ ràng trên n nhỏ. Khi sinh ngẫu nhiên, luôn tạo chỉ số hợp lệ và lưu đầu vào cùng hạt giống nếu có để tái hiện lỗi.

Có thể kiểm tra quan hệ:

```text
SUM(l, r) = SUM(l, mid) + SUM(mid, r), với l ≤ mid ≤ r.
SET p thành giá trị cũ không thay bất kỳ SUM nào.
SET p từ a sang b làm tổng toàn dãy đổi đúng b - a.
```

Các quan hệ hỗ trợ phát hiện lỗi biên và delta nhưng không thay thế đối chiếu với định nghĩa. Những hướng kiểm thử trong bài là hướng dẫn thực hành; tài liệu không tuyên bố mã đã chạy, đo hiệu năng hoặc được chấp nhận trên hệ thống chấm cụ thể.

## 22. Đọc kết quả chấm để xem lại lựa chọn cấu trúc

| Biểu hiện | Câu hỏi cần đặt |
|---|---|
| Đúng khi không có dữ liệu trùng, sai khi trùng | Có dùng set thay đa tập hoặc xóa mọi bản sao bằng khóa không? |
| Đúng ban đầu, sai sau cập nhật | Thông tin tiền xử lý có được duy trì, delta có dùng đúng giá trị cũ không? |
| Đúng với ngân sách tăng, sai khi thứ tự thay đổi | Có dựa vào việc ngưỡng đơn điệu mà đề không bảo đảm không? |
| TLE dù tìm kiếm logarithm | Sau tìm có xóa giữa vector, đi iterator tuyến tính hoặc sắp lại toàn bộ không? |
| Sai khi hỏi thứ k | Cấu trúc có thật sự hỗ trợ hạng, hay chỉ có tìm theo khóa? |
| Sai ở khoảng min, max | Có lấy hiệu hai cực trị tiền tố như tổng không? |
| MLE với số khóa ít | Có cấp theo miền giá trị quá rộng, reserve quá mức hoặc giữ nhiều bản sao không? |
| Crash ở kho rỗng | Có lùi begin, dereference end hoặc lấy top khi không có phần tử không? |
| Chỉ sai ở tổng lớn | Kiểu tổng và phép tính chênh lệch có đủ rộng không? |

Khi bản đơn giản đúng nhưng bản tối ưu sai, tìm thao tác đầu tiên tạo trạng thái khác nhau. Kiểm tra không chỉ câu trả lời mà cả số lượng bản sao, giá trị mảng hiện tại và tập phần tử còn sống sau cập nhật ấy.

Khi cả hai đều đúng trên ca nhỏ nhưng bản tối ưu vẫn chậm, tính số lần gọi từng thao tác ở ca lớn và phần việc ẩn bên trong. Đổi container chỉ có ích nếu nó giảm phần công việc thật sự đang chiếm thời gian.

## 23. Bài tập tự luyện

### Bài 1: nhận diện truy vấn bị thiếu

Một hệ thống lưu nhiều số, hỗ trợ thêm số, xóa một bản sao và hỏi số lớn nhất không vượt x. Người giải đề xuất max-heap rồi bỏ các phần tử vượt x trước khi trả lời.

Hãy tạo ca hai truy vấn cho thấy bỏ hẳn các phần tử vượt x là sai. Nếu lấy tạm rồi thêm lại, vì sao không có bảo đảm mỗi phần tử chỉ bị pop một lần trong toàn bộ thuật toán?

### Bài 2: dữ liệu tĩnh và động

Có n bằng 200000, chỉ một lần thay giá trị rồi một triệu truy vấn tổng đoạn. So sánh việc dựng prefix sau lần thay với duy trì Fenwick cho mọi truy vấn. Điều gì thay đổi nếu một triệu truy vấn đó xen kẽ với một triệu cập nhật?

### Bài 3: chọn kiểu lưu bản sao

Kho có một triệu phần tử nhưng chỉ 20 giá trị phân biệt. Cần tìm tiền nhiệm và xóa một bản sao. So sánh multiset mỗi phần tử với map giá sang count về số nút logic và thao tác phải quản lý khi count về 0.

### Bài 4: khóa và thứ tự

Hai yêu cầu:

```text
A: Hỏi số lần xuất hiện đúng mã x.
B: Hỏi mã nhỏ nhất không nhỏ hơn x trong các mã đang tồn tại.
```

Một unordered_map tần suất có đáp ứng trực tiếp cả hai không? Nếu thêm yêu cầu phần tử thứ k tính cả bản sao, map hoặc multiset chuẩn có tự cho thao tác logarithm không?

### Bài 5: tránh nhầm phép cập nhật

Dãy `[3, -2, 5, 1]`. Thực hiện `SET 2 -4`, rồi `SET 2 6`, sau đó hỏi `SUM 1 4`.

Tính hai delta và kết quả. Vì sao chỉ cộng giá trị mới vào Fenwick mỗi lần không mô phỏng đúng SET?

### Gợi ý tự đối chiếu

**Bài 1.** Kho `[5, 10]`, khách ngân sách 6 rồi 10 phải nhận 5 rồi 10. Vé 10 cần được giữ sau lần hỏi đầu. Nếu lấy tạm rồi thêm lại, nhiều khách ngân sách nhỏ có thể khiến cùng vé đắt bị lấy ra nhiều lần, nên không có cận một pop cho mỗi vé.

**Bài 2.** Khi mọi câu hỏi nằm sau lần thay duy nhất, cập nhật mảng rồi dựng prefix một lần cho thời gian tiền xử lý tuyến tính và truy vấn O(1). Khi thay và hỏi xen kẽ nhiều, dựng lại prefix sau mỗi thay có thể quá tốn; Fenwick cung cấp cả hai thao tác logarithm.

**Bài 3.** Multiset giữ một nút cho mỗi bản sao; map đếm chỉ cần một mục cho mỗi giá đang có. Map cần giảm count và xóa mục khi hết bản sao để upper_bound phản ánh đúng kho thật. Bộ nhớ byte cụ thể còn phụ thuộc cách triển khai và kiểu dữ liệu.

**Bài 4.** Unordered_map phù hợp tra đúng khóa nhưng không có thứ tự để lấy cận gần x. Map hoặc multiset có thứ tự khóa, nhưng tính hạng bằng cách đi iterator vẫn có thể tuyến tính; cần cấu trúc đếm hoặc thống kê thứ tự phù hợp nếu truy vấn thứ k nhiều.

**Bài 5.** Hai delta là `-4 - 5 = -9` rồi `6 - (-4) = 10`. Dãy cuối là `[3, -2, 6, 1]`, tổng đoạn `[1,4)` bằng 5. Cộng trực tiếp các giá trị mới tạo hiệu ứng ADD thay vì thay thế giá trị hiện tại.

Một lựa chọn cấu trúc tốt cần khớp toàn bộ hợp đồng cập nhật và truy vấn. Khi mô tả rõ dữ liệu sống, thời điểm hiệu lực, cách giữ bản sao và tổng chi phí thao tác, ta có thể chọn một cách lưu đủ đơn giản để kiểm chứng và đủ hiệu quả cho ràng buộc đề.