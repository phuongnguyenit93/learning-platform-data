# Thiết kế lazy propagation với phép gộp và thứ tự hợp thành cập nhật

Segment tree thường giải truy vấn trên một đoạn bằng cách chia đoạn thành các node. Khi cần cập nhật toàn bộ một đoạn lớn, ta không muốn đi xuống từng lá. Lazy propagation lưu một cập nhật “đang chờ” tại node và chỉ đẩy nó xuống khi thông tin con thực sự cần được dùng.

Phần khó nhất không phải thêm một trường lazy, mà là xác định cách các cập nhật liên tiếp hợp thành. Cộng sau cộng thì cộng các lượng; gán sau cộng xóa ảnh hưởng cũ; cộng sau gán thay đổi giá trị đã gán. Khi có phép đảo, thứ tự XOR/đảo cũng cần được mô hình hóa rõ.

Bài này dùng segment tree lưu tổng, với hai loại cập nhật trên đoạn: gán tất cả phần tử thành một giá trị và cộng thêm một lượng. Chương trình và ví dụ dùng đoạn đóng `[l, r]`, chỉ số 0 trong mảng gốc; đầu vào bảo đảm mọi đoạn hợp lệ. Kết quả là giá trị đối chiếu suy ra từ thao tác, không phải báo cáo đã chạy mã hoặc kết quả nộp lên hệ thống chấm.

## 1. Hai lớp thông tin: giá trị node và tag trì hoãn

Với mỗi node đại diện đoạn `[L, R]`, lưu:

```text
sum[node] = tổng các phần tử trong đoạn.
```

Khi một cập nhật phủ toàn bộ `[L, R]`, có thể cập nhật sum trực tiếp mà chưa đi xuống con. Nhưng các node con vẫn đang giữ giá trị cũ. Cần ghi một tag để nói rằng nếu sau này phải thăm con, cập nhật ấy phải được áp dụng trước.

Trong bài có hai loại tag:

```text
hasSet[node] = có một phép gán đang chờ hay không.
setValue[node] = giá trị đã gán nếu hasSet là true.
addValue[node] = lượng cộng đang chờ sau phép gán hiện hành.
```

Ý nghĩa bất biến:

> sum[node] đã phản ánh mọi cập nhật áp dụng trên toàn đoạn node; tag của node mô tả chính xác biến đổi cần truyền cho các con trước khi đọc hoặc cập nhật chúng một cách đệ quy.

Nếu node là lá, vẫn có thể giữ tag, dù thường không cần push xuống. Không được bỏ tag của node cha chỉ vì sum cha đã đúng; tag là lịch sử chưa áp dụng cho con.

### 1.1. Không dùng một số lazy duy nhất cho cả gán và cộng

Một số lượng `lazy += x` đủ cho cập nhật cộng, nhưng không thể biểu diễn “đặt tất cả thành 5” sau khi các giá trị cũ khác nhau.

Ngược lại, chỉ lưu setValue mà không lưu addValue sẽ mất cập nhật cộng xảy ra sau phép gán. Hai phép biến đổi có thứ tự khác nhau không thể gộp vào một số đơn nếu không chứng minh một biểu diễn khác đủ thông tin.

### 1.2. Giá trị trung hòa và trạng thái không có tag

Khi `hasSet` bằng false, không có phép gán chờ. `addValue` bằng 0 là không có phép cộng chờ. Đây là trạng thái trung hòa của hai trường trong mô hình này.

Một phép gán giá trị 0 là **có tag**, khác với không có tag và add bằng 0. Không dùng `setValue == 0` để suy ra không có phép gán.

Nếu giá trị đầu vào có thể âm, -1 cũng không thể dùng làm một cờ “chưa gán” mà không có biến bool riêng.

## 2. Phép gộp của một cập nhật trên node

Gọi độ dài đoạn:

```text
len = R - L + 1.
```

### 2.1. Áp dụng phép gán trực tiếp

`set(x)` làm mọi phần tử thành x:

```text
sum[node] = len * x
hasSet[node] = true
setValue[node] = x
addValue[node] = 0
```

Tại sao xóa addValue? Mọi cộng dồn trước đó đã bị phép gán mới ghi đè. Nếu giữ add cũ rồi đẩy xuống sau, con sẽ nhận một cập nhật không còn tác dụng ở trạng thái mới.

### 2.2. Áp dụng phép cộng trực tiếp

`add(d)` làm mỗi phần tử tăng d:

```text
sum[node] += len * d
```

Trong biểu diễn được dùng xuyên suốt bài, luôn cộng lượng mới vào trường add:

```text
addValue[node] += d
```

Nếu hasSet đang đúng, setValue giữ nguyên giá trị tại lần gán, còn addValue chứa tổng các phép cộng xảy ra sau lần gán ấy. Nếu không có gán, addValue là tổng các phép cộng đang chờ. Có một cách khác hấp thụ phép cộng vào setValue khi đã có gán, nhưng không trộn hai quy ước trong cùng một cài đặt.

### 2.3. Phép gộp cho hai con

Khi đẩy tag của node xuống:

1. Nếu có set, áp dụng setValue cho con trái và phải.
2. Nếu addValue khác 0, áp dụng addValue cho cả hai.
3. Xóa tag ở node cha về trạng thái trung hòa.

Thứ tự set trước add là bắt buộc. Nó mô phỏng thứ tự các cập nhật đã xảy ra trên đoạn cha.

Nếu chỉ có add mà không có set, bỏ bước set. Nếu setValue bằng 0, vẫn phải thực hiện bước set vì đó là một phép gán thật.

## 3. Thứ tự hợp thành: cập nhật mới sau cập nhật cũ

Hãy xem tag như một hàm biến đổi trên một phần tử x. Nếu cập nhật cũ là F và cập nhật mới là G, trạng thái sau cùng là:

```text
x mới = G(F(x)).
```

Tag lưu cần biểu diễn hàm hợp thành theo thứ tự **cũ trước, mới sau**. Viết công thức theo chiều ngược dễ tạo lỗi khi cập nhật gán/cộng xen kẽ.

### 3.1. Bảng các cặp cập nhật

| Cập nhật cũ | Cập nhật mới | Kết quả trên x |
|---|---|---|
| cộng a | cộng b | `x + a + b` |
| gán a | cộng b | `a + b` |
| cộng a | gán b | `b` |
| gán a | gán b | `b` |

Các cặp gán/cộng không giao hoán:

```text
set 5 rồi add 3 -> 8
add 3 rồi set 5 -> 5.
```

Không gộp tag bằng phép cộng mù hoặc đặt setValue chỉ khi addValue bằng 0. Cần mô tả chính xác cập nhật mới phủ lên trường nào.

### 3.2. Hàm applySet và applyAdd

Một cách tránh viết lại công thức rải rác:

```cpp
void applySet(int node, int left, int right, long long value) {
    sum[node] = (right - left + 1LL) * value;
    hasSet[node] = true;
    setValue[node] = value;
    addValue[node] = 0;
}

void applyAdd(int node, int left, int right, long long delta) {
    sum[node] += (right - left + 1LL) * delta;
    addValue[node] += delta;
}
```

Mọi cập nhật toàn node và mọi phép push đều dùng hai hàm này. Khi chính sách hợp thành thay đổi, chỉ cần kiểm tra một chỗ cho từng loại tag.

Nếu `left` và `right` là int, biểu thức độ dài cần chuyển sang long long trước phép nhân với value. Không gán một tích int đã tràn vào sum kiểu rộng hơn ở cuối.

## 4. Push: làm cho con nhất quán trước khi đi xuống

```cpp
void push(int node, int left, int right) {
    if (left == right) {
        hasSet[node] = false;
        addValue[node] = 0;
        return;
    }

    int middle = left + (right - left) / 2;
    int leftChild = node * 2;
    int rightChild = leftChild + 1;

    if (hasSet[node]) {
        applySet(leftChild, left, middle, setValue[node]);
        applySet(rightChild, middle + 1, right, setValue[node]);
        hasSet[node] = false;
    }
    if (addValue[node] != 0) {
        applyAdd(leftChild, left, middle, addValue[node]);
        applyAdd(rightChild, middle + 1, right, addValue[node]);
        addValue[node] = 0;
    }
}
```

Ở lá, không có con để nhận tag. Xóa tag ở lá sau khi đã dùng để tránh giữ một phép biến đổi không cần truyền. Tùy cài đặt, có thể giữ tag ở lá mà không sai nếu mọi truy vấn lá xử lý trực tiếp và không push, nhưng cần thống nhất bất biến; mẫu trên làm trạng thái trung hòa rõ ràng.

### 4.1. Vì sao push set trước add?

Giả sử node có tag `set 5` rồi `add 3`. Sau push:

```text
Con nhận set 5 -> sum đúng.
Con nhận add 3 -> sum thành 8.
```

Nếu add trước set, kết quả thành 5 và mất cập nhật mới hơn. Nếu xóa hasSet trước khi đọc setValue hoặc đặt addValue về 0 quá sớm, một phần cập nhật sẽ bị thất lạc.

### 4.2. Push không thay đổi sum của node cha

sum[node] đã phản ánh mọi cập nhật trên toàn đoạn. Push chỉ đưa cùng thông tin xuống con; không cộng lại sum[node]. Sau khi cập nhật một phần con trở về, hàm cha phải gộp:

```text
sum[node] = sum[leftChild] + sum[rightChild].
```

Nếu gộp trước khi push tag cũ, con còn giá trị cũ và sum cha bị tính sai. Vì vậy update/query một phần thường gọi push trước khi đệ quy.

### 4.3. Không gọi push khi đoạn ngoài miền

Một hàm update hoặc query cần xử lý ba trường hợp:

- Ngoài hoàn toàn: trả ngay, không push.
- Phủ hoàn toàn: áp dụng tag ở node, không đi xuống.
- Giao một phần: push rồi đệ quy hai con, sau đó pull sum.

Push một tag hợp lệ chỉ thay cách biểu diễn, không thay mảng logic; vì vậy push ở một node không cần thăm thường là việc thừa, không phải một cập nhật mới vào đoạn ấy. Trả ngay khi ngoài miền giúp tránh các phép đẩy không cần thiết. Với query ngoài hoàn toàn, trả giá trị trung hòa của phép gộp tổng, tức 0.
## 5. Phép gộp node và phép tác động của tag là hai phép khác nhau

Tên “gộp” có thể chỉ hai công việc:

1. Gộp trạng thái hai đoạn kề nhau để có trạng thái đoạn cha.
2. Hợp thành hai cập nhật theo thứ tự thời gian để có một tag tương đương.

Với tổng, phép gộp node là cộng. Với gán và cộng, phép hợp thành tag tuân bảng ở mục 3. Không dùng phép cộng node để suy rằng mọi tag cũng được cộng như số.

### 5.1. Trạng thái đủ để áp dụng cập nhật toàn đoạn

Có thể mô tả trạng thái tổng quát:

```text
S = (sum, length).
merge((s1, l1), (s2, l2)) = (s1 + s2, l1 + l2).
empty = (0, 0).
```

Trong cây đệ quy, length được tính từ hai biên nên không nhất thiết lưu trong mỗi ô. Trong một thư viện tổng quát, lưu length trong S giúp hàm áp dụng tag không cần biết chỉ số hình học của node.

Đối với cộng d:

```text
mapping(add(d), (sum, length))
= (sum + d*length, length).
```

Đối với gán v:

```text
mapping(set(v), (sum, length))
= (v*length, length).
```

Chỉ lưu sum mà không biết length không đủ để cập nhật tổng sau phép cộng toàn đoạn: tổng 10 có thể thuộc một phần tử hoặc năm phần tử; cộng 2 làm hai tổng mới khác nhau.

### 5.2. Những tính chất cần kiểm tra

Với hai trạng thái đoạn X, Y và tag f, cần:

```text
merge có tính kết hợp.
merge(empty, X) = merge(X, empty) = X.
mapping(identityTag, X) = X.
mapping(f, merge(X,Y)) = merge(mapping(f,X), mapping(f,Y)).
```

Tính chất cuối bảo đảm áp dụng cập nhật ở cha tương đương áp dụng cùng cập nhật cho hai con rồi gộp. Đây là điều cho phép trì hoãn việc đi xuống.

Với tổng và phép cộng d:

```text
(s1 + s2) + d*(l1 + l2)
= (s1 + d*l1) + (s2 + d*l2).
```

Với gán v, hai phía đều bằng `v*(l1 + l2)`. Các độ dài vẫn giữ nguyên.

Những đẳng thức này là về giá trị toán học hoặc số học mô-đun đã quy định. Với số nguyên máy, còn phải bảo đảm các kết quả trung gian không vượt kiểu.

### 5.3. Phép hợp thành phải khớp phép tác động

Định nghĩa rõ:

```text
compose(newTag, oldTag) = newTag sau oldTag.
```

Khi ấy phải thỏa:

```text
mapping(compose(g,f), X) = mapping(g, mapping(f,X)).
```

Phép hợp thành hàm có tính kết hợp, nhưng không nhất thiết giao hoán. Điều đó có nghĩa có thể gom ba cập nhật theo từng cặp mà không đổi thứ tự của chúng; không có nghĩa có thể đảo thứ tự set và add.

Nếu một thư viện định nghĩa composition theo thứ tự đối số khác, lời gọi cần đổi tương ứng. Không nhìn tên hàm rồi đoán chiều. Một ví dụ “set 5 rồi add 3” đủ để kiểm tra hai phía của hợp đồng.

## 6. Công thức hợp thành cho tag gán rồi cộng

Dùng bộ ba:

```text
Tag = (hasSet, setValue, addValue).
```

Tác động lên một giá trị x:

```text
Nếu hasSet: x -> setValue + addValue.
Nếu không:  x -> x + addValue.
```

setValue không có ý nghĩa khi hasSet sai. Tag trung hòa có hasSet sai và addValue bằng 0.

Giả sử old là tag đang chờ trên một node và newer là cập nhật xảy ra sau nó.

### 6.1. Tag mới có phép gán

Nếu newer.hasSet đúng, mọi giá trị trước đó bị ghi đè:

```text
compose(newer, old) = newer.
```

Giá trị addValue trong newer vẫn cần giữ: nó diễn tả các phép cộng xảy ra sau phép gán của chính newer.

### 6.2. Tag mới chỉ có phép cộng

Nếu newer.hasSet sai:

```text
result.hasSet = old.hasSet
result.setValue = old.setValue
result.addValue = old.addValue + newer.addValue.
```

Hai trường hợp bao phủ mọi tag của mô hình. Có thể viết một hàm compose để kiểm tra độc lập, dù chương trình dùng applySet và applyAdd làm các thao tác chuyên biệt.

```cpp
struct Tag {
    bool hasSet = false;
    long long setValue = 0;
    long long addValue = 0;
};

Tag compose(const Tag &newer, const Tag &older) {
    if (newer.hasSet) return newer;
    Tag result = older;
    result.addValue += newer.addValue;
    return result;
}
```

### 6.3. Tag cha mới hơn tag còn chờ ở con khi push

Tại thời điểm cha có một tag chờ chưa đẩy, những tag đã nằm ở con là các biến đổi cũ hơn. Khi cần đi xuống, phải áp dụng tag cha **sau** trạng thái và tag hiện tại của con.

Vì sao không có một cập nhật con mới hơn mà cha chưa được đẩy? Trong cài đặt đúng, mọi lần cập nhật một phần node đều push tag cha trước khi đi tới con. Nếu thiếu push ở một nhánh, mối quan hệ thời gian này có thể bị phá.

Do đó lúc push, tag con mới phải là:

```text
compose(parentTag, childTag).
```

Không phải compose(childTag, parentTag) theo hợp đồng vừa định nghĩa. Hàm applySet của con xóa mọi tag cũ, còn applyAdd của con thêm lượng mới phía sau, đúng với chiều này.

### 6.4. Ví dụ kiểm tra thứ tự giữa cha và con

Giả sử con trái đang có phép cộng 4. Sau đó cả đoạn cha được gán 2, nhưng chưa đẩy xuống. Khi push:

```text
Con phải trở thành toàn giá trị 2.
Tag cộng 4 cũ phải bị xóa.
```

Nếu hợp thành ngược, con nhận set 2 rồi add 4, thành 6. Tổng ở cha có thể vẫn đúng ngay sau phép gán, nhưng một truy vấn đoạn nhỏ về sau sẽ lộ lỗi vì phải đọc con sai.

Đây là lý do nên kiểm thử cập nhật toàn đoạn rồi truy vấn một đoạn con, không chỉ truy vấn lại đúng toàn đoạn vừa cập nhật.
## 7. C++17: gán đoạn, cộng đoạn và truy vấn tổng

### 7.1. Đầu vào và giới hạn

Đầu vào gồm:

```text
n q
n giá trị ban đầu
q thao tác trong các dạng:
    SET l r x
    ADD l r d
    SUM l r
```

SET gán tất cả phần tử trên đoạn đóng `[l,r]` thành x. ADD cộng d vào mỗi phần tử trên đoạn. SUM in tổng của đoạn.

```text
1 <= n <= 200000
0 <= q <= 200000
0 <= l <= r < n
|a[i]|, |x|, |d| <= 10^6.
```

Mọi đoạn đầu vào hợp lệ, không có lệnh ngoài ba loại đã nêu. Giá trị âm và phép gán bằng 0 đều được phép. Không lấy mô-đun tổng.

### 7.2. Chương trình đầy đủ

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class LazySegmentTree {
    int n;
    vector<long long> sum;
    vector<long long> setValue;
    vector<long long> addValue;
    vector<char> hasSet;

    void build(int node, int left, int right,
               const vector<long long> &a) {
        if (left == right) {
            sum[node] = a[left];
            return;
        }
        int middle = left + (right - left) / 2;
        build(node * 2, left, middle, a);
        build(node * 2 + 1, middle + 1, right, a);
        pull(node);
    }

    void pull(int node) {
        sum[node] = sum[node * 2] + sum[node * 2 + 1];
    }

    void applySet(int node, int left, int right, long long value) {
        long long length = right - left + 1LL;
        sum[node] = length * value;
        hasSet[node] = true;
        setValue[node] = value;
        addValue[node] = 0;
    }

    void applyAdd(int node, int left, int right, long long delta) {
        long long length = right - left + 1LL;
        sum[node] += length * delta;
        addValue[node] += delta;
    }

    void push(int node, int left, int right) {
        if (left == right) {
            hasSet[node] = false;
            addValue[node] = 0;
            return;
        }
        int middle = left + (right - left) / 2;
        int first = node * 2;
        int second = first + 1;

        if (hasSet[node]) {
            applySet(first, left, middle, setValue[node]);
            applySet(second, middle + 1, right, setValue[node]);
            hasSet[node] = false;
        }
        if (addValue[node] != 0) {
            applyAdd(first, left, middle, addValue[node]);
            applyAdd(second, middle + 1, right, addValue[node]);
            addValue[node] = 0;
        }
    }

    void update(int node, int left, int right,
                int queryLeft, int queryRight,
                long long value, bool assign) {
        if (queryRight < left || right < queryLeft) return;
        if (queryLeft <= left && right <= queryRight) {
            if (assign) applySet(node, left, right, value);
            else applyAdd(node, left, right, value);
            return;
        }

        push(node, left, right);
        int middle = left + (right - left) / 2;
        update(node * 2, left, middle,
               queryLeft, queryRight, value, assign);
        update(node * 2 + 1, middle + 1, right,
               queryLeft, queryRight, value, assign);
        pull(node);
    }

    long long query(int node, int left, int right,
                    int queryLeft, int queryRight) {
        if (queryRight < left || right < queryLeft) return 0;
        if (queryLeft <= left && right <= queryRight) return sum[node];

        push(node, left, right);
        int middle = left + (right - left) / 2;
        return query(node * 2, left, middle, queryLeft, queryRight)
             + query(node * 2 + 1, middle + 1, right,
                     queryLeft, queryRight);
    }

public:
    explicit LazySegmentTree(const vector<long long> &a)
        : n(int(a.size())), sum(4 * n, 0),
          setValue(4 * n, 0), addValue(4 * n, 0),
          hasSet(4 * n, false) {
        // Tien dieu kien: n >= 1.
        build(1, 0, n - 1, a);
    }

    void rangeSet(int left, int right, long long value) {
        update(1, 0, n - 1, left, right, value, true);
    }

    void rangeAdd(int left, int right, long long delta) {
        update(1, 0, n - 1, left, right, delta, false);
    }

    long long rangeSum(int left, int right) {
        return query(1, 0, n - 1, left, right);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;
    LazySegmentTree tree(a);

    for (int step = 0; step < q; ++step) {
        string operation;
        int left, right;
        cin >> operation >> left >> right;

        if (operation == "SUM") {
            cout << tree.rangeSum(left, right) << '\n';
        } else {
            long long value;
            cin >> value;
            if (operation == "SET") tree.rangeSet(left, right, value);
            else tree.rangeAdd(left, right, value);
        }
    }
}
```

### 7.3. Ví dụ đầy đủ

Đầu vào:

```text
5 10
1 2 3 4 5
SUM 0 4
ADD 1 3 2
SUM 0 4
SET 2 4 3
SUM 1 3
ADD 0 4 -1
SUM 0 4
SET 0 4 0
ADD 2 2 5
SUM 1 3
```

Các trạng thái logic sau những cập nhật:

| Cập nhật | Mảng sau cập nhật |
|---|---|
| ADD 1 3 2 | `[1,4,5,6,5]` |
| SET 2 4 3 | `[1,4,3,3,3]` |
| ADD 0 4 -1 | `[0,3,2,2,2]` |
| SET 0 4 0 | `[0,0,0,0,0]` |
| ADD 2 2 5 | `[0,0,5,0,0]` |

Đầu ra cần có:

```text
15
21
10
9
5
```

Truy vấn cuối buộc cập nhật toàn đoạn SET 0 phải được đẩy đúng trước khi cộng ở một lá. Nếu dùng 0 làm dấu không có gán, các giá trị cũ có thể xuất hiện lại khi đi xuống.

### 7.4. Vì sao query không pull sau khi đệ quy?

Query một phần có thể push, làm thay đổi vị trí lưu các tag và tổng của con. Nhưng nó không thay đổi bất kỳ phần tử logic nào. Theo tính tương thích của mapping với merge, sau push tổng hai con vẫn bằng sum cha đã lưu.

Do đó không cần pull chỉ vì đã đẩy tag trong query. Với update một phần, giá trị logic của con có thể thay đổi, nên phải pull sau khi cập nhật hai phía.

Một truy vấn đọc có thể sửa biểu diễn bên trong mà vẫn không sửa mảng logic. Nếu cần một cấu trúc bất biến hoặc lưu nhiều phiên bản, cách query đẩy tag ấy phải được xem xét trong thiết kế riêng.

### 7.5. Chứng minh tính đúng

Build tính tổng lá đúng theo đầu vào rồi gộp lên, mọi tag ban đầu trung hòa.

Với cập nhật phủ toàn đoạn, applySet hoặc applyAdd cập nhật đúng sum theo độ dài và hợp thành đúng tag mới sau tag cũ. Con có thể chưa được sửa, nhưng tag giữ đầy đủ thông tin để sửa về sau.

Với cập nhật giao một phần, push làm hai con phản ánh mọi tác động còn chờ từ cha theo đúng thứ tự. Giả sử các lời gọi đệ quy thực hiện đúng trên hai con; pull cộng hai tổng mới cho đúng đoạn cha. Không có tag cha cũ còn sót để áp dụng lại lần sau.

Với query, ngoài miền đóng góp 0, phủ hoàn toàn trả tổng đúng, còn giao một phần push rồi cộng hai kết quả trên hai phần rời nhau. Quy nạp theo độ dài đoạn cho mọi kết quả truy vấn đúng.

## 8. Đánh giá thời gian, bộ nhớ và miền số

### 8.1. Vì sao mỗi thao tác là O(log n)?

Một đoạn liên tiếp được phân thành O(log n) node chuẩn của segment tree cân bằng. Khi gặp node được phủ hoàn toàn, update chỉ thực hiện apply rồi dừng, không thăm từng lá của đoạn đó.

Các đường cần tiếp tục chia nằm quanh hai biên truy vấn. Số node được thăm có bậc O(log n), mỗi node có apply, push hoặc pull tốn O(1), nên mỗi cập nhật và truy vấn có cận O(log n), hoặc O(1 + log n) để bao gồm n bằng 1.

Nếu một “tag” là một danh sách thao tác ngày càng dài và push phát lại mọi thao tác trong danh sách, chi phí một node không còn hằng số. Hợp thành thành một tag kích thước cố định là một điều kiện của cận trên.

Build tốn O(n). Với q thao tác, tổng thời gian `O(n + q*(1 + log n))`. Ngăn xếp đệ quy sâu O(log n), không phải O(n) khi cây chia đôi cân bằng.

### 8.2. Bộ nhớ thật của các mảng

Chương trình dùng ba mảng long long và một mảng char, mỗi mảng có 4n ô. Trên môi trường long long 64 bit, char 8 bit, riêng các mảng cây có khoảng:

```text
4n * (8 + 8 + 8 + 1) = 100n byte.
```

Với n bằng 200000, khoảng 20 triệu byte, cộng mảng đầu vào, quản lý vector và ngăn xếp. Bộ nhớ có bậc O(n), nhưng hệ số của một cây nhiều tag lớn hơn cây chỉ lưu tổng.

Các ô cấp phát không phải tất cả node thật. 4n là một cận cấp phát thuận tiện cho cách đánh chỉ số đệ quy, không có nghĩa cây có đúng 4n đoạn.

### 8.3. Cận số của chương trình minh họa

Với q không quá 200000, mỗi lượng cộng có trị tuyệt đối không quá `10^6`. Sau lần khởi tạo hoặc lần SET gần nhất của một phần tử, nó chịu không quá q lần ADD. Vì thế trị tuyệt đối giá trị hiện hành không vượt:

```text
(q + 1) * 10^6 <= 200001000000.
```

Tổng một đoạn có trị tuyệt đối không vượt n lần cận ấy, tối đa khoảng `4.00002 * 10^16`, nằm trong long long 64 bit có dấu. Các tích độ dài với lượng cộng hoặc gán cũng nằm trong miền an toàn theo giới hạn này.

addValue là tổng các lượng cộng sau lần SET gần nhất tại tag ấy, nên cũng có cận theo số cập nhật. setValue giữ giá trị của lần gán, không bị hấp thụ các phép cộng trong biểu diễn đang dùng.

Nếu tăng giới hạn, thêm nhân đoạn hoặc để giá trị cỡ `10^18`, cần tính lại các tích và tổng. Dùng long long không tự bảo đảm mọi phép toán lazy đều không tràn.

Không lấy mô-đun tổng nếu đề yêu cầu tổng chính xác. Nếu đề quy định số học mô-đun, có thể hợp thành theo mô-đun một cách nhất quán và chuẩn hóa số âm theo yêu cầu, nhưng đó là một hợp đồng giá trị khác.
## 9. Nhìn gán, cộng và nhân như các hàm affine

Một phép biến đổi affine trên mỗi phần tử có dạng:

```text
f(x) = a*x + b.
```

Các cập nhật quen thuộc là những trường hợp riêng:

| Cập nhật | Cặp hệ số (a,b) |
|---|---|
| Không làm gì | `(1,0)` |
| Cộng d | `(1,d)` |
| Gán v | `(0,v)` |
| Nhân c | `(c,0)` |
| Đổi dấu | `(-1,0)` |

Biểu diễn này giúp suy quy tắc hợp thành bằng đại số thay vì nhớ nhiều trường hợp.

### 9.1. Hợp thành mới sau cũ

Gọi:

```text
f(x) = a_f*x + b_f, là tag cũ.
g(x) = a_g*x + b_g, là tag mới.
```

Khi ấy:

```text
g(f(x)) = a_g*(a_f*x + b_f) + b_g
        = (a_g*a_f)*x + (a_g*b_f + b_g).
```

Vậy theo hợp đồng compose(newer, older):

```text
newA = newer.a * older.a
newB = newer.a * older.b + newer.b.
```

Hệ số b là nơi dễ bị đảo thứ tự. Với phép cộng thuần, hai thứ tự tình cờ cho cùng kết quả nên kiểm thử chỉ cộng không phát hiện được lỗi.

Ví dụ:

```text
Cũ set 5: (0,5), mới add 3: (1,3).
Hợp thành: (0,8).

Cũ add 3: (1,3), mới set 5: (0,5).
Hợp thành: (0,5).
```

Không cần chia hoặc tìm nghịch đảo để hợp thành. Gán vẫn biểu diễn được dù hệ số a bằng 0 và phép biến đổi không khả nghịch.

### 9.2. Áp dụng affine lên trạng thái tổng

Với S là `(sum,length)`:

```text
mapping((a,b), S) = (a*sum + b*length, length).
```

Kiểm tra khả năng phân phối qua merge:

```text
a*(s1+s2) + b*(l1+l2)
= (a*s1+b*l1) + (a*s2+b*l2).
```

Do đó phép affine áp dụng cho từng phần tử tương thích với phép gộp tổng. Một cây lazy có thể dùng một tag cặp hệ số thay cho bool và hai trường gán/cộng, nếu toàn bộ apply, push và composition được thiết kế theo cùng hợp đồng.

Chương trình chính giữ biểu diễn hasSet, setValue, addValue để làm rõ việc gán ghi đè và cộng nối tiếp. Không thay riêng hàm compose bằng cặp affine rồi giữ những lệnh push của biểu diễn khác.

### 9.3. Nhân khiến cận số thay đổi rất mạnh

Với cộng và gán có cận trong chương trình, giá trị tăng tuyến tính theo số ADD. Nếu cho nhân liên tiếp, giá trị và hệ số tag có thể tăng theo hàm mũ số cập nhật.

Ví dụ nhân 2 nhiều lần không còn có cận `(q+1)*maxValue`. Cần chọn một trong các mô hình mà đề cho phép: cận kết quả thật đủ nhỏ, số học mô-đun, số nguyên lớn hoặc một phương pháp khác phù hợp.

Ngay cả nếu đáp án cuối vừa kiểu do một lần gán về 0 sau đó, các phép nhân trước lần gán vẫn có thể vượt kiểu. Không dùng một cập nhật tương lai xóa giá trị để biện minh cho các phép tính trung gian không hợp lệ.

### 9.4. Tác động lên min/max có thể cần thêm thông tin

Nếu chỉ cộng d, min và max đều tăng d. Nếu nhân với một hệ số âm, thứ tự bị đảo:

```text
newMin = c*oldMax
newMax = c*oldMin, khi c < 0.
```

Chỉ lưu min không đủ để biết min mới sau nhân âm, vì cần oldMax. Khi a bằng 0 trong cập nhật affine, mọi giá trị trở thành b; khi a dương hay âm, cách cập nhật cực trị khác nhau.

Một tag có công thức hợp thành đẹp không tự làm mọi loại thống kê của node cập nhật được từ những trường đang có.

## 10. Đảo bit trên đoạn: một kiểu hợp thành khác

Giả sử mảng chỉ có 0 và 1, truy vấn đếm số bit 1 và cập nhật đảo mọi bit trên đoạn. Trạng thái node là:

```text
ones = số bit 1.
length = số phần tử.
```

Áp dụng một lần đảo:

```text
ones = length - ones.
```

Hai lần đảo trở lại trạng thái cũ. Chỉ cần một tag bool:

```text
pendingFlip ^= true.
```

Khi push tag flip từ cha xuống con, con cũng đảo ones và XOR tag của nó. Không đặt tag con đơn giản thành true trong mọi lần: nếu con đã có một lần đảo chờ và nhận thêm một lần nữa, tag mới phải về false.

### 10.1. Gán bit và đảo bit không giao hoán

Nếu bổ sung gán toàn đoạn thành 0 hoặc 1:

```text
Gán 0 rồi đảo -> toàn 1.
Đảo rồi gán 0 -> toàn 0.
```

Một cách mô hình hóa tag là hàm từ tập `{0,1}` về chính nó. Có bốn hàm cần dùng:

```text
Giữ nguyên: 0 -> 0, 1 -> 1.
Đảo:        0 -> 1, 1 -> 0.
Gán 0:      0 -> 0, 1 -> 0.
Gán 1:      0 -> 1, 1 -> 1.
```

Hợp thành bằng cách áp dụng hàm cũ rồi hàm mới cho cả hai đầu vào 0 và 1. Bảng có kích thước hằng số, nên có thể hiện thực trực tiếp và kiểm tra vét cạn mọi cặp tag.

Với node đếm bit 1, ánh xạ tương ứng là giữ ones, lấy length - ones, đặt 0 hoặc đặt length. Tag hợp thành và mapping cùng xuất phát từ một hàm trên từng bit nên dễ đối chiếu hơn nhiều trường hợp xử lý bằng trực giác.

### 10.2. Đảo bit khác đảo thứ tự phần tử

FLIP trong ví dụ này biến 0 thành 1 và ngược lại tại từng vị trí. Nó không đổi thứ tự các phần tử.

Đảo thứ tự một đoạn của dãy là thao tác khác: các phần tử di chuyển giữa vị trí, đoạn đảo có thể cắt qua cách phân chia cố định của cây. Không dùng tag đảo bit hoặc chỉ thay dấu sum để giải một bài đảo đoạn thứ tự.

Nếu thao tác cập nhật là một hoán vị vị trí, cần một cấu trúc hoặc cách biểu diễn đúng với thao tác ấy. Tên “đảo” trong đề không quyết định công thức lazy.

## 11. Kiểm tra trạng thái rỗng và tính kết hợp

### 11.1. Trạng thái rỗng của tổng

Trong query, phần giao rỗng trả 0 vì tổng có phần tử trung hòa 0. Nếu dùng trạng thái `(sum,length)`, trả `(0,0)`.

Áp dụng gán v lên `(0,0)` vẫn cho `(0,0)`, vì `v*0 = 0`. Như vậy một đoạn rỗng không tự biến thành một phần tử có giá trị v.

Trong cây đệ quy chính, không có node thật cho đoạn rỗng; chỉ có nhánh ngoài truy vấn đóng góp giá trị trung hòa. Trong một thư viện có lá đệm hoặc lưu trạng thái tổng quát, length giúp phân biệt ô rỗng với ô thật đang có giá trị 0.

### 11.2. Min và max cần phân biệt rỗng với giá trị thật

Với query min, trạng thái ngoài miền thường có giá trị trung hòa INF; query max thường dùng NEG. Nếu cập nhật gán được áp dụng cho một trạng thái rỗng trong một cài đặt tổng quát, không được biến INF thành v rồi gộp như một phần tử thật.

Có thể lưu length hoặc một cờ empty để mapping giữ rỗng. Với cấu trúc chỉ truy cập các node thật, cũng có thể tránh hoàn toàn áp dụng tag cho rỗng; phải biết hợp đồng nào đang được dùng.

Chọn INF cần theo cận bài toán. Một giá trị thật có thể bằng 0, âm hoặc lớn; không dùng nó như dấu rỗng nếu không phân biệt bằng thông tin khác.

### 11.3. Phép gộp chỉ cần kết hợp, không bắt buộc giao hoán

Tổng có cả tính kết hợp và giao hoán, nhưng các segment tree khác có thể gộp chuỗi, hash có độ dài, tích ma trận hoặc trạng thái có thứ tự trái/phải. Khi ấy:

```text
merge(leftResult, rightResult)
```

phải giữ đúng thứ tự trong dãy. Không được đảo hai kết quả chỉ vì cả hai cùng thuộc một kiểu S.

Muốn thêm lazy, còn phải chứng minh mapping tương thích với merge cho cập nhật cụ thể. Không phải mọi cập nhật từng phần tử đều có thể tác động nhanh lên một tích hoặc một hash chỉ nhờ cùng tên gọi segment tree.

### 11.4. Tính kết hợp trên trạng thái phải có nghĩa

Khi thiết kế một node nhiều trường, đừng kiểm tra từng trường riêng mà bỏ quan hệ giữa chúng. Merge phải trả đúng trạng thái của phép nối hai đoạn, rồi tính kết hợp đi theo việc nối ba đoạn theo thứ tự.

Ví dụ độ dài, tổng và giá trị min đều mô tả cùng đoạn. Nếu merge cộng length nhưng lấy min từ sai phía hoặc không xử lý đoạn rỗng, một số trường trông đúng vẫn không đủ cứu toàn trạng thái.

## 12. Khi nào không thể dùng lazy chỉ với thông tin đang lưu?

### 12.1. Cập nhật chặn trên và node chỉ lưu tổng

Xét cập nhật:

```text
Mỗi phần tử x trở thành min(x,6).
```

Hai đoạn `[0,10]` và `[5,5]` có cùng tổng 10 và cùng độ dài 2. Sau cập nhật:

```text
[0,10] -> [0,6], tổng 6.
[5,5]  -> [5,5], tổng 10.
```

Không tồn tại một hàm chỉ đọc `(sum,length)` cũ mà trả đúng tổng mới cho cả hai trường hợp. Thêm một tag “chặn trên bằng 6” chưa giải quyết việc cập nhật sum tại node phủ hoàn toàn.

Hợp thành hai phép chặn trên thì đơn giản: lấy ngưỡng nhỏ hơn. Nhưng mapping trên trạng thái tổng lại thiếu dữ liệu. Phải thiết kế thông tin hoặc thuật toán chuyên biệt hơn, không coi đây là một cập nhật O(log n) thông thường chỉ vì tag ngắn.

### 12.2. Cộng đoạn và tổng đoạn con lớn nhất

Một node quen thuộc cho tổng đoạn con lớn nhất không rỗng lưu tổng, tiền tố tốt nhất, hậu tố tốt nhất và đoạn con tốt nhất. Xét hai đoạn:

```text
[0,10] và [5,5].
```

Chúng cùng độ dài 2 và cùng bốn giá trị trên bằng 10. Cộng -6 vào mọi phần tử:

```text
[0,10] -> [-6,4], đoạn con lớn nhất bằng 4.
[5,5]  -> [-1,-1], đoạn con lớn nhất không rỗng bằng -1.
```

Cùng một trạng thái cũ nhưng trạng thái mới khác nhau, nên bốn trường ấy chưa đủ để cập nhật sau ADD toàn đoạn bằng một công thức duy nhất.

Cộng d vào một đoạn con làm tổng của nó tăng theo **độ dài đoạn con**, không chỉ d. Độ dài của phương án tốt nhất có thể đổi sau cập nhật. Không viết `best += d*nodeLength` rồi cho rằng phương án tối ưu luôn phủ toàn node.

### 12.3. Một phép tìm kiếm trên cây có giả thiết riêng

Nếu sau cập nhật tổng, muốn tìm vị trí đầu tiên tổng tiền tố đạt k bằng cách nhìn tổng con trái, cần tính không âm hoặc thông tin mạnh hơn phù hợp. Các cập nhật gán/cộng trong chương trình chính cho phép giá trị âm, nên không tự cho phép phép tìm hạng theo tổng ấy.

Tổng đoạn vẫn trả đúng khi có âm. Phép tìm dựa vào tính đơn điệu là một khả năng khác cần kiểm tra riêng. Không thêm hàm kth của cây tần suất vào một cây cho cộng âm rồi suy rằng cả hai dùng sum nên vẫn đúng.
## 13. Kiểm thử từng phép trước khi đối chiếu toàn cây

### 13.1. Kiểm tra hợp thành trên một phần tử

Chọn một số x nhỏ, tag cũ f và tag mới g. So:

```text
Áp dụng f rồi g trực tiếp lên x.
Áp dụng compose(g,f) lên x.
```

Hai kết quả phải bằng nhau. Thử mọi cặp trong một tập nhỏ gồm cộng âm, cộng 0, cộng dương, gán âm, gán 0 và gán dương.

Đặc biệt cần các cặp không giao hoán:

```text
set 5, add 3 -> 8.
add 3, set 5 -> 5.
set 0, add -2 -> -2.
add -2, set 0 -> 0.
set 7, set -1 -> -1.
```

Nếu chỉ thử add 2 và add 3, cả compose đúng chiều lẫn sai chiều đều có thể cho add 5. Kiểm thử phải phân biệt được loại lỗi cần tìm.

### 13.2. Kiểm tra mapping với merge

Dùng hai đoạn rất nhỏ có tổng s1, s2 và độ dài l1, l2. So:

```text
Áp dụng tag lên đoạn gộp.
Áp dụng tag lên từng đoạn rồi gộp kết quả.
```

Kiểm tra cả đoạn rỗng có length bằng 0 nếu cấu trúc tổng quát cho phép rỗng. Với gán, phép kiểm tra này phát hiện việc chỉ đặt sum bằng value mà quên nhân độ dài.

Với một trạng thái nhiều trường, đối chiếu toàn bộ trường cần dùng về sau. Chỉ sum khớp chưa xác nhận min, max hoặc thông tin độ dài cũng đúng.

### 13.3. Kiểm tra một phép push

Tạo hai đoạn con khác giá trị và có các tag cũ khác nhau. Áp dụng một cập nhật phủ cha, rồi push xuống:

```text
Tổng của mỗi con phải bằng kết quả áp dụng trực tiếp lên đoạn con.
Tag của mỗi con phải tương đương cập nhật cha sau tag cũ.
Tag cha trở về trung hòa.
Tổng hai con bằng tổng cha.
```

Sau đó push cha lần nữa khi nó đã trung hòa. Kết quả không được thay đổi. Đây là ca kiểm tra việc quên xóa tag sau truyền khiến một cập nhật bị áp dụng nhiều lần.

Không so cấu trúc tag chỉ bằng từng trường nếu các trường không có ý nghĩa hiện hành. Chẳng hạn setValue cũ khi hasSet sai không ảnh hưởng hàm tác động. So tác động hoặc chuẩn hóa một biểu diễn rồi mới so cấu trúc.

### 13.4. Không đòi tổng con luôn bằng tổng cha khi còn tag

Ngay sau SET phủ toàn cha, sum cha đã mới nhưng con còn cũ. Quan hệ:

```text
sum[parent] == sum[leftChild] + sum[rightChild]
```

chưa bắt buộc đúng khi parent còn tag chưa đẩy.

Nó phải đúng sau một push hoàn chỉnh theo mô hình này, hoặc sau pull khi tag cha đã trung hòa. Một bộ kiểm tra nội bộ bỏ qua trạng thái lazy có thể báo lỗi cho một trạng thái hoàn toàn hợp lệ.

Ngược lại, dùng pull vô điều kiện trên node còn tag có thể thật sự làm hỏng tổng: nó ghi đè tổng mới bằng tổng con cũ. Khi tự kiểm tra toàn cây, có thể đẩy xuống theo một quy trình đúng hoặc tính kỳ vọng theo tác động tag, thay vì gọi pull để “sửa” mọi node.

## 14. Đối chiếu với mảng trực tiếp trên dữ liệu nhỏ

Với n nhỏ, giữ một vector làm mô hình:

```text
SET l r x: gán từng a[i] trong đoạn thành x.
ADD l r d: cộng từng a[i] trong đoạn thêm d.
SUM l r: cộng trực tiếp từng phần tử trong đoạn.
```

Mô hình này chậm hơn nhưng không có tag hoặc push, nên thích hợp để phát hiện lỗi hợp thành và trì hoãn. So mỗi kết quả SUM theo thứ tự thao tác.

### 14.1. Kiểm tra cả điểm và toàn đoạn

Sau mỗi cập nhật trên dữ liệu rất nhỏ, có thể hỏi từng điểm `[i,i]` và mọi đoạn `[l,r]` rồi so với mảng. Như vậy một lỗi con chưa nhận tag có thể được phát hiện sớm ngay cả khi truy vấn đầu vào chỉ hỏi toàn mảng.

Tuy nhiên, các truy vấn điểm có push làm cây bị đẩy thường xuyên. Nếu chỉ thử theo cách ấy, có thể chưa quan sát được một chuỗi nhiều tag cùng chờ ở cha. Cần cả hai kiểu:

- Nhiều cập nhật liên tiếp không có truy vấn xen giữa, rồi mới hỏi đoạn con.
- Cập nhật xen truy vấn nhiều hình dạng đoạn để tạo push ở các tầng khác nhau.

Cả hai vẫn dùng cùng mô hình mảng trực tiếp để kiểm tra giá trị logic.

### 14.2. Chọn những đoạn có quan hệ khác nhau

Thử các cặp đoạn:

- Trùng hoàn toàn.
- Một đoạn nằm trong đoạn kia.
- Giao nhau nhưng không bao hàm.
- Kề nhau, không giao.
- Hai đoạn cách nhau.
- Đoạn một phần tử ở đầu hoặc cuối mảng.

Đoạn phủ toàn node tạo tag ở cao, còn đoạn cắt qua giữa node buộc push và pull. Chỉ thử cập nhật đúng một lá sẽ gần như không kiểm tra lợi ích hoặc các rủi ro của lazy propagation.

### 14.3. Bảng ca đối chiếu

Mỗi hàng sau bắt đầu độc lập từ mảng `[1,2,3,4]`:

| Chuỗi cập nhật | Mảng cần có | Tổng toàn mảng |
|---|---|---:|
| SET 0 3 5; ADD 1 2 3 | `[5,8,8,5]` | 26 |
| ADD 0 3 3; SET 1 2 0 | `[4,0,0,7]` | 11 |
| SET 0 3 0; ADD 2 3 -2 | `[0,0,-2,-2]` | -4 |
| ADD 0 1 5; SET 0 3 2 | `[2,2,2,2]` | 8 |
| SET 0 2 7; SET 1 3 -1 | `[7,-1,-1,-1]` | 4 |
| ADD 0 3 2; ADD 0 3 -2 | `[1,2,3,4]` | 10 |

Sau mỗi chuỗi, thử cả SUM toàn mảng và SUM từng điểm. Ví dụ ở hàng đầu, SUM 1 2 phải bằng 16; chỉ SUM 0 3 bằng 26 chưa kiểm tra đầy đủ con bên trong.

Với n bằng 1, thử SET 0 0 0, ADD 0 0 -5, SUM 0 0 để nhận -5. Với q bằng 0, chương trình chỉ xây cây và không xuất gì.

### 14.4. Các quan hệ biến đổi thao tác

Theo đúng mô hình gán/cộng:

```text
ADD d1 rồi ADD d2 trên cùng đoạn
<-> một ADD d1+d2 trên đoạn ấy.

SET v1 rồi SET v2 trên cùng đoạn
<-> một SET v2.

SET v rồi ADD d trên cùng đoạn
<-> một SET v+d.
```

Các tổng giá trị được gộp trong phép thử phải còn nằm trong giới hạn kiểu và quy định của bộ thử. Với hai đoạn không giao nhau, đổi thứ tự hai cập nhật không làm đổi mảng cuối. Với các đoạn giao nhau và có phép gán, đổi thứ tự có thể làm đổi đáp án.

Hai SUM liên tiếp không có cập nhật phải trả cùng kết quả, dù lần đầu có thể đã đẩy các tag xuống sâu hơn. Đây là một cách kiểm tra sự khác nhau giữa thay biểu diễn và thay giá trị logic.

## 15. Quy trình thiết kế lazy propagation cho một bài mới

### Bước 1: Định nghĩa trạng thái một đoạn

Nêu rõ từng trường mô tả điều gì, cách gộp hai đoạn kề nhau và trạng thái trung hòa. Có cần length, min và max cùng lúc, hoặc một cờ rỗng không?

### Bước 2: Kiểm tra cập nhật được trạng thái toàn node

Từ trạng thái đang lưu và tag, có tính được trạng thái mới mà không xem từng phần tử không? Tìm hai đoạn có cùng trạng thái cũ rồi xem cập nhật có làm trạng thái mới khác nhau không. Nếu có, dữ liệu hiện tại chưa đủ.

Đây là bước phải làm trước khi bàn về push. Một tag ngắn nhưng không thể cập nhật tổng ở node chưa tạo được một lời giải lazy chuẩn.

### Bước 3: Định nghĩa tag như một hàm

Viết tác động lên một phần tử hoặc lên trạng thái node. Xác định tag trung hòa. Nếu có nhiều loại cập nhật, kiểm tra các cặp có thứ tự khác nhau và những giá trị đặc biệt như gán 0.

### Bước 4: Chốt chiều composition

Viết nguyên câu:

```text
compose(newer, older) = newer sau older.
```

Suy công thức từ `newer(older(x))`. Khi push, dùng cùng chiều cho tag con. Nếu dùng mã thư viện, đọc đúng hợp đồng đối số của nó rồi ánh xạ công thức tương ứng.

### Bước 5: Kiểm tra tương thích với merge

Áp dụng tag cho đoạn gộp phải bằng gộp hai đoạn đã áp dụng tag. Kiểm tra cả trường hợp rỗng nếu có. Merge có tính kết hợp; nếu không giao hoán thì query phải giữ thứ tự trái rồi phải.

### Bước 6: Viết bất biến và ranh giới push/pull

Node phủ hoàn toàn cập nhật trực tiếp sum và tag. Node giao một phần phải push trước khi dùng con. Update trở về phải pull. Push chuyển thông tin nhưng không cập nhật logic lần thứ hai ở cha.

### Bước 7: Chứng minh cận mỗi thao tác

Số node được thăm có O(log n), nhưng mapping, composition, push và merge cũng phải có chi phí được tính. Một trạng thái chứa vector dài hoặc tag chứa lịch sử dài không còn là thao tác hằng số.

### Bước 8: Đối chiếu với mảng và tính cận số

Thử các thứ tự SET/ADD khác nhau và các đoạn giao một phần. Tính cận cho tổng, hệ số tag, tích độ dài và mọi trường bổ sung trước khi chọn kiểu số.

## 16. Những lỗi phổ biến và hướng khoanh vùng

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách sửa theo ý nghĩa |
|---|---|---|
| Toàn đoạn đúng, đoạn con sai | Tag chưa được đẩy hoặc hợp thành ngược ở con | Push trước khi đi xuống; dùng tag cha mới sau tag con cũ |
| Gán 0 không có tác dụng | Dùng setValue bằng 0 làm dấu không có gán | Dùng hasSet hoặc một biểu diễn hàm phân biệt được gán 0 |
| ADD trước SET còn bị cộng lại | SET không xóa tag cộng cũ | applySet phải thay phép gán và đặt addValue về 0 |
| ADD sau SET bị mất | Tag mới không được ghép sau phép gán | Trong biểu diễn bài này, tăng addValue và giữ hasSet |
| Query lặp trả khác nhau | Tag bị truyền lại hoặc tổng cha bị cộng lần nữa | Xóa tag cha sau push; không cộng lại sum cha |
| Update một phần làm mất cập nhật toàn đoạn trước | Pull từ các con còn cũ | Push trước đệ quy rồi pull sau update |
| Tổng thiếu hệ số độ dài | Cập nhật sum như một phần tử | ADD tăng length*d; SET đặt length*v |
| Đoạn không giao vẫn đóng góp một giá trị | Trả sai phần tử trung hòa | SUM ngoài miền trả 0; trạng thái tổng quát dùng empty đúng |
| Kết quả phụ thuộc thứ tự gộp ba node | Merge không kết hợp hoặc sai dữ liệu trường | Đối chiếu merge với ý nghĩa nối các đoạn |
| Dữ liệu lớn sai dù các điểm nhỏ đúng | Tràn tổng hoặc tích trước khi gán | Dùng kiểu đủ rộng ở toán hạng và suy cận trung gian |
| Tag ngắn nhưng cập nhật node vẫn cần duyệt lá | Trạng thái không đủ để mapping | Bổ sung thông tin hoặc chọn kỹ thuật khác, không báo O(log n) chuẩn |

### 16.1. Wrong Answer

Tìm thao tác đầu tiên làm mảng logic đối chiếu khác kết quả cây. Xem các node được phủ toàn ở thao tác ấy rồi các node bị đẩy ở truy vấn sau. Phân biệt sai sum ngay khi apply với sai tag chỉ lộ lúc push.

Nếu chỉ sai khi có cả gán và cộng, ưu tiên kiểm tra thứ tự hợp thành. Nếu chỉ sai với gán 0 hoặc âm, kiểm tra cách biểu diễn tag không có cập nhật. Nếu chỉ sai ở đoạn dài lẻ, xem middle, độ dài hai con và việc dùng đoạn đóng hay nửa mở.

Không sửa bằng cách luôn đẩy tới lá sau mỗi cập nhật rồi vẫn nhận cận O(log n). Cách ấy có thể che lỗi tag nhưng bỏ lợi ích lazy và đưa cập nhật toàn mảng về O(n).

### 16.2. Time Limit Exceeded

Kiểm tra nhánh phủ hoàn toàn có dừng ngay sau apply không. Nếu vẫn đệ quy hai con, một cập nhật lớn có thể thăm cả cây.

Xem mapping và composition có đang phát lại danh sách cập nhật cũ hoặc sao chép dữ liệu lớn không. Cận O(log n) giả định mỗi node thực hiện số thao tác hằng số trong cấu trúc này.

Nếu yêu cầu chỉ có một loại cập nhật đơn giản, một phương án Fenwick hoặc mảng hiệu có thể đáp ứng với mã và bộ nhớ nhỏ hơn tùy loại truy vấn. Lazy segment tree là một lựa chọn theo nhu cầu, không phải bước bắt buộc cho mọi phép cộng đoạn.

### 16.3. Memory Limit Exceeded và Runtime Error

Cộng mọi mảng node và tag, mảng đầu vào cùng ngăn xếp. Không tính bộ nhớ của cây chỉ bằng một mảng sum khi thực tế có ba mảng số và một cờ.

Kiểm tra n dương theo hợp đồng constructor, node con không được gọi từ lá trong nhánh giao một phần, và biên truy vấn thuộc miền. Một cây trên đoạn rỗng `[0,-1]` không có trường hợp cơ sở như đoạn thật của chương trình.

Nếu chuyển sang đoạn nửa mở, phải đổi độ dài thành right - left và đổi cả build, điều kiện lá, ngoài miền và biên con. Không chỉ sửa một công thức rồi giữ các lời gọi của đoạn đóng.

## 17. Bài tập tự kiểm tra

### Câu 1

Một node dài 4 có tổng 10. Áp dụng ADD 3 rồi SET 5 cho toàn node. Tổng cuối là bao nhiêu? Nếu đổi thứ tự hai cập nhật thì sao?

### Câu 2

Với biểu diễn hasSet, setValue, addValue trong bài, tag sau SET 5 rồi ADD 3 có những trường nào? Vì sao SET mới phải xóa addValue cũ?

### Câu 3

Con trái có tag cộng 4 cũ. Sau đó cha được gán 2. Khi push, cần hợp thành theo chiều nào và giá trị ở con phải trở thành gì?

### Câu 4

Với affine f cũ bằng `2*x + 3`, g mới bằng `5*x + 7`, hãy tính compose(g,f). So với compose(f,g) để kiểm tra hệ số tự do.

### Câu 5

Mảng `[1,2,3,4]` nhận SET 0 3 5 rồi ADD 1 2 3. Hãy cho SUM 0 3 và SUM 1 2. Vì sao chỉ kiểm tra truy vấn toàn đoạn chưa đủ phát hiện lỗi push?

### Câu 6

Node tổng lưu `(sum,length) = (0,0)` cho đoạn rỗng. Gán 7 lên trạng thái ấy nên trả gì? Vì sao không được trả tổng 7?

### Câu 7

Hai đoạn `[0,10]` và `[5,5]` có cùng tổng và độ dài. Sau cập nhật chặn mỗi giá trị trên bởi 6, tổng của chúng là bao nhiêu? Điều đó nói gì về việc chỉ lưu sum và length?

### Câu 8

Một query push tag xuống con nhưng không pull. Trong cài đặt tổng của bài, điều ấy có sai không? Tại sao update một phần lại cần pull?

### Câu 9

Một node bit có 3 bit 1 trên tổng 8 phần tử. Đảo hai lần liên tiếp cho kết quả bao nhiêu bit 1 và tag flip nào? Vì sao tag con cần XOR thay vì luôn gán true?

## 18. Đáp án tự đối chiếu

### Câu 1

ADD 3 rồi SET 5 cho tổng `4*5 = 20`, vì gán xóa mọi giá trị trước. SET 5 rồi ADD 3 cho tổng `4*(5+3) = 32`. Thứ tự không giao hoán.

### Câu 2

hasSet đúng, setValue bằng 5, addValue bằng 3. Tag biểu diễn gán trước rồi cộng sau. Nếu một SET mới xuất hiện, nó ghi đè mọi tác động cũ nên phải đặt addValue về 0, nếu không phép cộng của quá khứ sẽ bị áp lại sau giá trị gán mới.

### Câu 3

Dùng compose(tag cha, tag con), vì cập nhật cha xảy ra sau tag cũ ở con. Kết quả con toàn 2, phép cộng 4 cũ bị xóa. Hợp thành ngược sẽ tạo 6, sai thứ tự thời gian.

### Câu 4

```text
g(f(x)) = 5*(2*x+3)+7 = 10*x+22.
f(g(x)) = 2*(5*x+7)+3 = 10*x+17.
```

Hệ số nhân tình cờ bằng nhau trong ví dụ, nhưng hệ số tự do khác nhau. Cần kiểm tra cả cặp hệ số.

### Câu 5

Mảng cuối là `[5,8,8,5]`. Tổng toàn đoạn bằng 26, tổng `[1,2]` bằng 16. Cập nhật phủ cha có thể đã làm sum cha đúng trong khi con vẫn cũ hoặc mang tag sai; truy vấn đoạn con buộc dữ liệu ấy được sử dụng và dễ phát hiện lỗi hơn.

### Câu 6

Vẫn là `(0,0)`. Không có phần tử nào để gán nên tổng bằng `7*0 = 0`. Trả 7 sẽ tự tạo đóng góp của một phần tử không tồn tại.

### Câu 7

Hai tổng mới lần lượt là 6 và 10. Vì cùng trạng thái cũ `(10,2)` nhưng kết quả khác nhau, không thể có một mapping đúng chỉ dựa vào sum và length cho cập nhật ấy. Cần thêm cấu trúc thông tin hoặc một thuật toán khác.

### Câu 8

Không sai trong cài đặt đó. Push chỉ chuyển biểu diễn của những cập nhật đã nằm trong sum cha; tổng hai con sau push bằng tổng cha, còn query không thay mảng logic. Update một phần làm giá trị logic của ít nhất một con có thể đổi, nên phải pull để tổng cha phản ánh hai kết quả mới.

### Câu 9

Sau một lần đảo có `8-3 = 5` bit 1; sau lần thứ hai có `8-5 = 3`. Hai phép đảo hợp thành thành không làm gì, nên tag flip về false. XOR biểu diễn đúng tính chẵn lẻ số lần đảo; luôn đặt true sẽ làm hai lần đảo bị hiểu thành một lần.