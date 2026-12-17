# Sử dụng binary trie cho truy vấn XOR

Một truy vấn thường gặp trong lập trình thi đấu là: cho số x và một tập các số y, tìm giá trị lớn nhất của x XOR y. Duyệt tất cả y cho mỗi truy vấn mất O(n), quá chậm khi vừa có nhiều phần tử vừa có nhiều truy vấn.

Binary trie, hay trie nhị phân, lưu mỗi số dưới dạng một dãy bit có độ rộng cố định. Các số có cùng những bit đầu dùng chung đường đi. Khi truy vấn XOR, cấu trúc này cho biết có thể chọn bit kết quả mong muốn hay không mà không phải xét từng số riêng lẻ.

Bài học xây dựng một multiset hỗ trợ thêm, xóa một bản sao, lấy XOR lớn nhất và đếm số y thỏa x XOR y<K. Các truy vấn đều đi từ bit cao xuống bit thấp, nhưng cách chọn nhánh khác nhau theo mục tiêu tối ưu hoặc đếm.

## 1. Biểu diễn số thành một chuỗi bit cố định

Chọn độ rộng W. Mỗi khóa y là một số nguyên không âm trong miền:

\[
0\le y<2^W.
\]

Biểu diễn y bằng đúng W bit, kể cả các số 0 ở đầu. Với W=4:

| Y | Biểu diễn |
|---:|---|
| 0 | 0000 |
| 2 | 0010 |
| 5 | 0101 |
| 12 | 1100 |

Trie đọc từ bit W-1 xuống bit 0. Mỗi cạnh được gắn nhãn 0 hoặc 1. Gốc chưa đọc bit nào; lá ở độ sâu W tương ứng một giá trị số.

Nếu lưu 2 và 5 với W=4, chúng dùng chung cạnh đầu mang nhãn 0 rồi tách ra ở bit tiếp theo. Nếu lưu thêm một bản sao của 5, không tạo một đường đi mới; chỉ tăng số đếm trên đường đi của 5.

### Vì sao phải thêm các số 0 ở đầu?

So sánh giá trị số cần căn theo cùng trọng số bit. Nếu lưu 2 bằng `10` và 5 bằng `101` mà không thống nhất độ rộng, các cạnh ở cùng độ sâu không còn đại diện cùng một vị trí bit.

Trong mã, chỉ cần lặp đủ W vị trí và lấy:

```cpp
int bitValue = (value >> bit) & 1U;
```

Không phải tạo một chuỗi `0` và `1` thật. Mỗi mức trie đã ngầm xác định trọng số của bit đang đọc.

### Chốt W theo miền dữ liệu

Nếu mọi giá trị đều nhỏ hơn 2^31, dùng W=31, xử lý các bit 30,29,...,0. Số 0 vẫn có đủ 31 bit bằng 0.

Nếu đầu vào có thể chứa bit cao hơn, chọn W tương ứng. Bỏ một bit cao của x hoặc y sẽ khiến chương trình đang tính XOR của các giá trị đã bị cắt, khác bài toán ban đầu.

Bài này xét thứ tự giá trị số không âm. Nếu đề cho số có dấu âm và so kết quả theo thứ tự signed, phải xác định lại biểu diễn và ý nghĩa tối ưu; không dùng nguyên lập luận bit cao cho miền không âm rồi áp vào một thứ tự khác.

## 2. Số đếm trên nút và hỗ trợ phần tử trùng

Mỗi nút lưu:

- Hai chỉ số con child[0],child[1], dùng -1 nếu chưa được tạo.
- count: số bản sao đang tồn tại trong cây con của nút.

Count tính theo số lần xuất hiện, không phải số giá trị khác nhau. Với multiset {2,5,5}, count ở gốc là 3; lá của 5 có count=2.

Các bất biến quan trọng:

1. Count ở gốc bằng kích thước multiset hiện tại.
2. Count ở mỗi nút bằng tổng số bản sao có tiền tố bit tương ứng.
3. Một nhánh có thể dùng khi nút con tồn tại và count của nó dương.
4. Sau khi đọc đủ W bit, count tại lá là số bản sao của giá trị đó.

Với nút trong, count bằng tổng count của các con hiện có. Không cần một cờ kết thúc từ riêng như trie chữ khi mọi khóa đều có cùng độ dài W.

### Thêm một bản sao

Tăng count ở gốc. Với mỗi bit từ cao xuống thấp:

1. Chọn nhánh bằng bit của y.
2. Tạo nút con nếu chưa có.
3. Đi xuống và tăng count tại nút đó.

Một lần thêm mất O(W). Nó tạo nhiều nhất W nút mới, nhưng có thể không tạo nút nào nếu toàn bộ đường đi đã có.

### Xóa một bản sao

Trước hết xác nhận giá trị cần xóa đang có count ở lá lớn hơn 0. Sau đó đi lại đúng đường đi, giảm count ở gốc và mỗi nút trên đường một đơn vị.

Kiểm tra trước giúp tránh giảm dở một đoạn đường khi phát hiện khóa không tồn tại. Không giảm count nếu thao tác xóa không hợp lệ.

Có thể giữ nguyên các nút đã cấp phát kể cả khi count về 0. Cách này đơn giản, nhưng truy vấn phải bỏ qua nhánh count=0. Việc con tồn tại trong bộ nhớ không còn đồng nghĩa có phần tử đang hoạt động ở đó.

Nếu xóa 5 khỏi {2,5,5}, còn {2,5}; nhánh của 5 vẫn hoạt động. Chỉ sau lần xóa 5 tiếp theo, lá ấy mới có count=0. Một cờ có-không không đủ để biểu diễn đúng tình huống phần tử trùng.

## 3. Tìm y làm x XOR y lớn nhất

Tại một bit, XOR có bảng giá trị:

| Bit của x | Bit của y | Bit XOR |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Muốn kết quả lớn, ưu tiên bit XOR bằng 1 ở vị trí cao nhất còn đang quyết định. Vì vậy, nếu bit hiện tại của x là b, ưu tiên nhánh của y bằng b XOR 1.

- Nếu nhánh ưu tiên có count>0, đi vào đó và đặt bit kết quả bằng 1.
- Nếu không, đi vào nhánh b và giữ bit kết quả bằng 0.

Nếu multiset đang không rỗng, tại mỗi nút trên đường truy vấn phải có ít nhất một con đang hoạt động cho tới đủ W bit.

### Ví dụ theo bit

Cho W=4, multiset gồm {2,5,12}, truy vấn x=6:

```text
x = 0110
2 = 0010  => XOR = 0100 = 4
5 = 0101  => XOR = 0011 = 3
12= 1100  => XOR = 1010 = 10
```

Tại bit 3 của x là 0, có nhánh 1 chứa 12 nên chọn ngay. Bit XOR cao nhất bằng 1; các số bắt đầu bằng 0 không thể bù lại bằng các bit thấp hơn.

Tiếp tục trong nhánh vừa chọn để hoàn thành kết quả 10. Không phải ở mỗi mức chọn một bit từ một số khác nhau: mỗi lần đi xuống đều thu hẹp tập ứng viên có cùng tiền tố y đã chọn.

### Chứng minh lựa chọn tham lam

Xét bit b từ cao xuống thấp, sau khi các bit kết quả cao hơn đã được cố định. Nếu tồn tại ứng viên cho bit XOR hiện tại bằng 1, ứng viên đó hơn mọi ứng viên có bit này bằng 0, bất kể các bit thấp hơn.

Lý do là trọng số 2^b lớn hơn tổng mọi trọng số thấp hơn:

\[
2^b>\sum_{j=0}^{b-1}2^j=2^b-1.
\]

Vì thế không mất nghiệm tối ưu khi bỏ các ứng viên có bit XOR hiện tại bằng 0 nếu có thể lấy 1. Nếu không có nhánh tạo 1, mọi ứng viên còn lại đều buộc tạo 0.

Áp dụng lần lượt cho W bit cho giá trị XOR lớn nhất. Mỗi truy vấn mất O(W), không phụ thuộc số lượng phần tử đang chứa ngoài chi phí đã xây cây.

### Giá trị XOR và phần tử được chọn là hai đầu ra khác nhau

Nếu truy vấn trả best=x XOR y, đó là **giá trị XOR**, không phải y. Có thể khôi phục giá trị y bằng:

\[
y=x\operatorname{XOR}best.
\]

Nếu đề yêu cầu một chỉ số trong mảng gốc, giá trị y chưa đủ vì có thể có nhiều vị trí cùng giá trị. Cần lưu thêm thông tin chỉ số phù hợp, nhất là khi có xóa hoặc truy vấn theo cửa sổ.

### XOR nhỏ nhất

Nếu muốn giá trị nhỏ nhất, ưu tiên bit XOR bằng 0, tức nhánh có cùng bit với x. Chỉ chuyển sang nhánh đối diện khi nhánh cùng bit không có phần tử hoạt động.

Lập luận bit cao quyết định thứ tự vẫn giống nhau; mục tiêu đổi từ ưu tiên 1 sang ưu tiên 0. Không cần đổi cách lưu trie.

## 4. Đếm số y thỏa x XOR y nhỏ hơn K

Truy vấn tối ưu chỉ chọn một nhánh ở mỗi mức. Truy vấn đếm phải cộng số phần tử thuộc những nhánh đã chắc chắn thỏa điều kiện.

Gọi z=x XOR y. Khi so z với K từ bit cao xuống, trong quá trình đi tiếp ta chỉ giữ các ứng viên có tiền tố z bằng tiền tố K đã đọc. Những ứng viên đã nhỏ hơn K có thể cộng cả cây con mà không xét từng bit sau.

Với bit hiện tại của x là xb và của K là kb:

### Nếu kb=0

Muốn z<K mà tiền tố trước vẫn bằng, bit hiện tại của z không được là 1. Chỉ được tiếp tục nhánh tạo zbit=0, tức chọn ybit=xb.

Không cộng cả nhánh này ngay, vì các bit sau vẫn cần làm z nhỏ hơn K. Nhánh tạo zbit=1 bị loại do đã lớn hơn tại bit đầu tiên khác nhau.

### Nếu kb=1

Có hai nhóm:

- Nhánh tạo zbit=0 đã nhỏ hơn K ngay tại bit này. Cộng toàn bộ count của nhánh ybit=xb.
- Nhánh tạo zbit=1 vẫn bằng K ở phần đã đọc. Đi tiếp nhánh ybit=xb XOR 1 để xét các bit sau.

Mỗi lần cộng lấy cả một cây con O(1). Các nhóm đã cộng tách rời nhau theo bit đầu tiên làm z nhỏ hơn K nên không đếm trùng.

### Kết thúc sau bit cuối

Nếu đi hết W bit trong trạng thái vẫn bằng K, những y còn trên nhánh đó cho x XOR y=K. Vì điều kiện là **nhỏ hơn nghiêm ngặt**, không cộng chúng.

Đây là chỗ khác giữa <K và <=K. Với miền số nguyên không âm, có thể chuyển truy vấn <=K thành <K+1 nếu kiểu số đủ rộng cho K+1 và xử lý đúng cận miền.

### Ví dụ có phần tử trùng

Cho W=3, multiset {1,2,2,7}, x=3, K=5. Các kết quả:

```text
3 XOR 1 = 2
3 XOR 2 = 1
3 XOR 2 = 1
3 XOR 7 = 4
```

Tất cả bốn bản sao đều thỏa <5. K=4 chỉ nhận các kết quả 2,1,1 nên số đếm là 3; giá trị XOR bằng 4 bị loại.

Nếu nút lưu số giá trị phân biệt thay vì số bản sao, hai lần xuất hiện của 2 bị gộp và kết quả sai với hợp đồng multiset.

### Hai cận phải xử lý trước khi đọc bit của K

Vì 0<=x,y<2^W nên 0<=x XOR y<2^W:

- Nếu K=0, không có kết quả nào nhỏ hơn K.
- Nếu K>=2^W, mọi phần tử hiện có đều thỏa; trả count ở gốc.

K=2^W cần W+1 bit để biểu diễn. Nếu chỉ đọc W bit thấp của nó, tất cả bit ấy đều bằng 0 và có thể trả nhầm 0. Dùng một kiểu rộng hơn cho ngưỡng và xử lý cận này trước khi xuống trie.

Với 0<K<2^W, quy trình trên đi tối đa W mức và mất O(W) thời gian. Nếu nhánh cần đi tiếp không tồn tại hoặc có count=0, dừng; các nhóm đã cộng vẫn là kết quả hợp lệ.
## 5. Bài toán hoàn chỉnh: multiset và hai loại truy vấn XOR

Ban đầu multiset rỗng. Thực hiện Q thao tác thuộc bốn loại:

- `+ x`: thêm một bản sao của x.
- `- x`: xóa đúng một bản sao của x; dữ liệu bảo đảm x đang tồn tại.
- `? x`: in giá trị lớn nhất của x XOR y với y thuộc multiset; in -1 nếu multiset rỗng.
- `< x K`: in số bản sao y trong multiset thỏa x XOR y<K.

Ràng buộc:

\[
1\le Q\le200000,
\]

\[
0\le x<2^{31},\qquad 0\le K\le2^{31}.
\]

Ngân sách bộ nhớ minh họa là 256 MiB. Mọi số được so theo giá trị không âm. Không có phần tử 0 ngầm định ban đầu; nếu muốn có 0 trong multiset, phải có thao tác thêm.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo chứa các thao tác theo định dạng trên. Mỗi truy vấn `?` hoặc `<` in một dòng kết quả.

Ví dụ vào:

```text
12
+ 5
+ 2
+ 5
? 1
< 1 4
- 5
? 1
- 5
? 1
- 2
? 7
< 7 2147483648
```

Ví dụ ra:

```text
4
1
4
3
-1
0
```

Trước truy vấn đầu, multiset là {2,5,5}. Với x=1, XOR lớn nhất là 4 từ giá trị 5. Điều kiện <4 chỉ nhận bản sao của 2 vì 1 XOR 2=3, còn 1 XOR 5=4 không nhỏ hơn 4.

Xóa một bản sao của 5 vẫn còn một bản sao nên truy vấn lớn nhất tiếp theo vẫn trả 4. Khi xóa hết các phần tử, truy vấn lớn nhất trả -1 và truy vấn đếm trả 0.

## 6. Cài đặt C++17

```cpp
#include <array>
#include <cstdint>
#include <iostream>
#include <optional>
#include <vector>
using namespace std;

class BinaryTrie {
private:
    static constexpr int BITS = 31;

    struct Node {
        array<int, 2> child;
        int count;

        Node() : child{-1, -1}, count(0) {}
    };

    vector<Node> nodes;

    int subtreeCount(int index) const {
        return index == -1 ? 0 : nodes[index].count;
    }

public:
    explicit BinaryTrie(size_t maximumInsertions) {
        nodes.reserve(1 + maximumInsertions * BITS);
        nodes.emplace_back();  // Goc o chi so 0.
    }

    int size() const {
        return nodes[0].count;
    }

    void insert(uint32_t value) {
        int current = 0;
        ++nodes[current].count;

        for (int bit = BITS - 1; bit >= 0; --bit) {
            int branch = (value >> bit) & 1U;
            int next = nodes[current].child[branch];
            if (next == -1) {
                next = static_cast<int>(nodes.size());
                nodes[current].child[branch] = next;
                nodes.emplace_back();
            }
            current = next;
            ++nodes[current].count;
        }
    }

    bool contains(uint32_t value) const {
        int current = 0;
        if (nodes[current].count == 0) {
            return false;
        }

        for (int bit = BITS - 1; bit >= 0; --bit) {
            int branch = (value >> bit) & 1U;
            current = nodes[current].child[branch];
            if (current == -1 || nodes[current].count == 0) {
                return false;
            }
        }
        return true;
    }

    bool eraseOne(uint32_t value) {
        if (!contains(value)) {
            return false;
        }

        int current = 0;
        --nodes[current].count;
        for (int bit = BITS - 1; bit >= 0; --bit) {
            int branch = (value >> bit) & 1U;
            current = nodes[current].child[branch];
            --nodes[current].count;
        }
        return true;
    }

    optional<uint32_t> maxXor(uint32_t value) const {
        if (size() == 0) {
            return nullopt;
        }

        int current = 0;
        uint32_t result = 0;
        for (int bit = BITS - 1; bit >= 0; --bit) {
            int branch = (value >> bit) & 1U;
            int opposite = nodes[current].child[branch ^ 1];

            if (subtreeCount(opposite) > 0) {
                result |= uint32_t{1} << bit;
                current = opposite;
            } else {
                current = nodes[current].child[branch];
            }
        }
        return result;
    }

    long long countLess(uint32_t value, uint64_t limit) const {
        if (limit == 0 || size() == 0) {
            return 0;
        }
        if (limit >= (uint64_t{1} << BITS)) {
            return size();
        }

        long long result = 0;
        int current = 0;
        for (int bit = BITS - 1;
             bit >= 0 && current != -1 && nodes[current].count > 0;
             --bit) {
            int valueBit = (value >> bit) & 1U;
            int limitBit = (limit >> bit) & 1ULL;

            if (limitBit == 1) {
                // XOR bit 0: ket qua da nho hon limit.
                result += subtreeCount(nodes[current].child[valueBit]);
                // XOR bit 1: tien to van bang limit.
                current = nodes[current].child[valueBit ^ 1];
            } else {
                // Chi XOR bit 0 con co the hop le.
                current = nodes[current].child[valueBit];
            }
        }
        return result;  // Khong cong nhanh bang dung limit.
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }
    BinaryTrie trie(static_cast<size_t>(q));

    for (int i = 0; i < q; ++i) {
        char operation;
        uint32_t x;
        cin >> operation >> x;

        if (operation == '+') {
            trie.insert(x);
        } else if (operation == '-') {
            trie.eraseOne(x);  // Dau vao bao dam x dang ton tai.
        } else if (operation == '?') {
            auto answer = trie.maxXor(x);
            if (answer.has_value()) {
                cout << *answer << '\n';
            } else {
                cout << -1 << '\n';
            }
        } else if (operation == '<') {
            uint64_t limit;
            cin >> limit;
            cout << trie.countLess(x, limit) << '\n';
        }
    }
    return 0;
}
```

### Vì sao dùng chỉ số nút thay cho con trỏ?

Các nút nằm trong một vector. Chỉ số nguyên vẫn xác định đúng nút khi vector chuyển vùng nhớ. Nếu giữ một tham chiếu tới một phần tử rồi gọi emplace_back làm vector cấp phát lại, tham chiếu đó có thể hết hiệu lực.

Mã trên không giữ tham chiếu hay con trỏ vào vector qua lần thêm nút. Nó lưu chỉ số next và cập nhật cạnh bằng chỉ số. Việc reserve giúp hạn chế cấp phát lại, nhưng tính đúng của cách truy cập không dựa vào việc mọi tham chiếu phải sống qua emplace_back.

### Vì sao nhánh dự phòng của maxXor tồn tại?

Truy vấn chỉ bắt đầu khi gốc có count>0. Ở mỗi mức, current luôn nằm trên một cây con có phần tử đang hoạt động.

Nếu nhánh đối diện có count>0, mã chọn nó và bất biến tiếp tục giữ. Nếu nhánh đó không có phần tử, toàn bộ count dương của current phải nằm ở nhánh cùng bit, nên nhánh dự phòng tồn tại và có count>0.

Lập luận này phụ thuộc các thao tác thêm, xóa giữ đúng số đếm. Nếu cho xóa một khóa chưa có mà vẫn giảm count, bất biến có thể hỏng và truy vấn không còn được bảo đảm an toàn.

### Số 0 là một khóa bình thường

Một trie chỉ chứa 0 không rỗng: gốc và đường đi toàn bit 0 đều có count>0. Truy vấn maxXor(x) trả x vì x XOR 0=x.

Ngược lại, trie rỗng không được giả sử chứa 0. Dùng kết quả 0 để báo rỗng cũng không phù hợp vì 0 có thể là kết quả XOR hợp lệ, chẳng hạn truy vấn x=5 khi chỉ có y=5. optional tách hai trường hợp rõ ràng.

## 7. Chứng minh tính đúng của cấu trúc

### Số đếm biểu diễn đúng multiset

Ban đầu chỉ có gốc count=0, đúng với multiset rỗng. Một lần thêm tăng đúng các nút đại diện tiền tố bit của giá trị được thêm. Những cây con không chứa giá trị đó không đổi.

Một lần xóa hợp lệ đi cùng đường và giảm một đơn vị tại mỗi nút. Do đã kiểm tra khóa tồn tại, không nút nào trên đường bị giảm âm. Các phần tử trùng được giữ đúng theo số bản sao còn lại.

Quy nạp theo các thao tác cho count ở mỗi nút bằng số bản sao đang tồn tại trong cây con đó.

### Truy vấn lớn nhất chọn tiền tố kết quả tối ưu

Ở mỗi mức, nếu có ứng viên tạo bit XOR bằng 1 thì mọi ứng viên tạo 0 tại bit đó đều nhỏ hơn, khi các bit cao hơn đã như nhau. Mã chọn đúng cây con có count dương tạo bit tốt nhất.

Nếu không thể tạo 1 thì buộc tạo 0 và tiếp tục trong cây con còn hoạt động. Sau W bước, kết quả là XOR lớn nhất trong toàn bộ multiset. Trường hợp rỗng được trả riêng trước khi đi xuống.

### Truy vấn đếm phân hoạch các kết quả nhỏ hơn ngưỡng

Trong countLess, current chỉ chứa những y có tiền tố XOR bằng tiền tố limit đã đọc. Khi bit limit bằng 1, cây con tạo XOR bit 0 chính là toàn bộ các kết quả có bit đầu tiên nhỏ hơn tại vị trí đó; mọi đuôi bit đều được chấp nhận.

Mỗi y có XOR nhỏ hơn limit có duy nhất một bit cao nhất nơi nó khác limit và có bit 0 trong khi limit có bit 1. Vì vậy nó được cộng đúng một lần ở cây con tương ứng. Các y có XOR bằng hoặc lớn hơn limit không được cộng.

Các cận limit=0 và limit>=2^W được xử lý trực tiếp theo miền kết quả. Do đó countLess trả đúng số bản sao thỏa bất đẳng thức nghiêm ngặt.

## 8. Thời gian và bộ nhớ

Mỗi lần thêm, kiểm tra có tồn tại, xóa, lấy XOR lớn nhất hoặc đếm dưới ngưỡng đi tối đa W mức. Xóa có thêm một lượt contains trước khi giảm đếm, nhưng hai lượt O(W) vẫn là O(W).

Với W=31, mỗi thao tác có số bước theo bit cố định. Khi trình bày tổng quát, nên giữ ký hiệu O(W), hoặc O(log U) nếu U=2^W là kích thước miền giá trị, để thấy độ rộng bit là một phần của mô hình.

Gọi A là tổng số thao tác thêm từ đầu tới cuối. Vì mã không thu hồi nút khi xóa, số nút tối đa là:

\[
1+AW.
\]

Cận phụ thuộc số lần thêm trong toàn bộ lịch sử, không chỉ số phần tử đang còn. Chèn nhiều giá trị khác nhau rồi xóa hết vẫn giữ các nút đã cấp phát.

Trong bài, A<=Q nên reserve(1+QW) đủ chỗ cho cận nút. Với Q=200000,W=31, cận là 6200001 nút. Trên môi trường dùng int 4 byte và Node chiếm 12 byte, phần vùng nút xấp xỉ 74.4 MB, tức khoảng 71 MiB. Cần kiểm tra kích thước kiểu và cấu trúc thực tế khi áp dụng cho một giới hạn bộ nhớ cụ thể.

Reserve theo cận Q tránh việc vector tự tăng dung lượng vượt nhiều so với số nút đang dùng, nhưng cũng đặt trước dung lượng lớn kể cả khi phần lớn thao tác chỉ là truy vấn. Một lời giải có thể chọn chiến lược cấp phát khác nếu giới hạn bộ nhớ chặt hơn, đồng thời phải tính cả dung lượng dự phòng và bộ nhớ tạm khi vector chuyển vùng.

Lưu chỉ hai cạnh thay vì một bảng cạnh lớn là lợi thế của bảng chữ bit. Dù vậy, O(AW) vẫn có thể lớn với hàng triệu số hoặc W=64; cần ước lượng byte trước khi chọn binary trie.
## 9. Mở rộng: phần tử nhỏ thứ k theo thứ tự XOR

Với một x cố định, xét multiset các giá trị x XOR y. Có thể tìm phần tử nhỏ thứ k, đánh hạng từ 1, bằng count trên trie.

Tại một bit, sau khi các bit XOR cao hơn đã cố định:

1. Nhánh ybit bằng bit của x tạo XOR bit 0; mọi kết quả trong đó đứng trước nhánh tạo XOR bit 1.
2. Gọi c0 là count của nhánh tạo bit 0.
3. Nếu k<=c0, đi vào nhánh đó và giữ k.
4. Nếu k>c0, bỏ qua c0 phần tử nhỏ hơn, gán k-=c0, đi vào nhánh tạo bit 1 và đặt bit tương ứng của kết quả.

Phải yêu cầu 1<=k<=size() trước khi truy vấn. Nhờ cận này, nhánh cần chọn luôn chứa đủ số bản sao còn lại.

Phần tử trùng chiếm nhiều hạng. Với multiset {1,2,2,7} và x=3, các giá trị XOR đã sắp tăng là:

```text
1 1 2 4
```

Hạng 1 và 2 cùng trả 1. Nếu chỉ lưu số giá trị khác nhau, truy vấn hạng sẽ có một ngữ nghĩa khác và không đáp ứng multiset.

Truy vấn đi W mức, mất O(W). Nó dùng cùng thứ tự theo bit cao như truy vấn tối ưu, nhưng count cho biết phải bỏ qua bao nhiêu phần tử khi chuyển nhánh.

## 10. Ứng dụng vào cặp số và prefix XOR

### XOR lớn nhất của một cặp chỉ số khác nhau

Cho dãy a[0],...,a[n-1], cần tìm max(a[i] XOR a[j]) với i<j. Có thể duyệt từ trái sang phải:

```text
trie rỗng
với mỗi a[j]:
    nếu trie không rỗng:
        truy vấn maxXor(a[j]) và cập nhật đáp án
    thêm a[j] vào trie
```

Trước khi xử lý j, trie chỉ chứa các phần tử có chỉ số i<j. Vì vậy mỗi kết quả ghép đều dùng hai chỉ số khác nhau.

Thứ tự truy vấn rồi thêm là cách giữ đúng tập ứng viên. Nếu thêm a[j] trước, truy vấn có thể chọn chính nó. Trong bài chỉ in một giá trị cực đại không âm, lựa chọn tự ghép cho 0 có thể không làm tăng đáp án, nhưng nó không phải một cặp chỉ số hợp lệ và có thể làm sai việc dựng chứng cứ hoặc đếm.

Hai giá trị bằng nhau ở hai chỉ số khác nhau vẫn là một cặp hợp lệ và có XOR bằng 0. Nếu n<2, không có cặp; cần xử lý theo định dạng đề, không tự coi 0 là đáp án của một cặp tồn tại.

Tổng thời gian O(nW), bộ nhớ O(nW) theo cận nút.

### Đếm cặp có XOR nhỏ hơn K

Cũng duyệt theo thứ tự chỉ số, nhưng thay truy vấn tối ưu bằng countLess:

```text
answer = 0
trie rỗng
với mỗi a[j]:
    answer += countLess(a[j], K)
    thêm a[j] vào trie
```

Mỗi truy vấn đếm đúng các i<j thỏa điều kiện, nên mỗi cặp được cộng một lần. Không chia kết quả cho 2 vì thứ tự duyệt đã chọn duy nhất phía i<j.

Phần tử trùng phải được giữ đúng số lần. Nếu a có ba số bằng nhau và K>0, ba cặp chỉ số khác nhau có XOR bằng 0; gộp chúng thành một khóa có-không sẽ làm thiếu cặp.

Dù một truy vấn đếm không vượt n, tổng answer có thể tới n(n-1)/2. Với n=200000, giá trị này gần 2*10^10, không vừa int 32 bit. Dùng long long cho tổng và cho phép nhân tính cận nếu cần.

### XOR lớn nhất của một đoạn con không rỗng

Đặt prefix XOR:

\[
p[0]=0,
\qquad p[j]=a[0]\operatorname{XOR}\cdots
                 \operatorname{XOR}a[j-1].
\]

XOR của đoạn nửa mở [l,r) là:

\[
a[l]\operatorname{XOR}\cdots\operatorname{XOR}a[r-1]
=p[l]\operatorname{XOR}p[r].
\]

Các phần trước l bị triệt tiêu vì v XOR v=0. Bài tìm đoạn con trở thành chọn hai prefix XOR với chỉ số l<r.

Thực hiện:

1. Thêm p[0]=0 vào trie.
2. Với r từ 1 tới n, tính p[r].
3. Truy vấn p[r] với các p[l] đã có để lấy XOR lớn nhất kết thúc tại r.
4. Sau truy vấn, thêm p[r].

Việc thêm 0 ở đây là có ý nghĩa bài toán: p[0] đại diện đoạn bắt đầu ở vị trí 0. Nó không phải một mặc định của cấu trúc binary trie.

Ví dụ a=[3,1,2] có prefix XOR [0,3,2,0]. Khi xử lý r=2, p[2]=2 được so với p[0]=0 và p[1]=3; ứng viên từ p[0] cho 2, từ p[1] cho 1. Những prefix phía sau chưa được phép làm đầu trái của đoạn kết thúc tại r.

Nếu cần vị trí l,r, lưu thêm một chỉ số prefix phù hợp ở lá. Với dữ liệu chỉ thêm, một đại diện có thể đủ để dựng một đoạn đạt giá trị; với dữ liệu có xóa, đại diện phải còn thuộc tập đang hoạt động.

Thay maxXor bằng countLess cho phép đếm số đoạn con có XOR<K, cũng với thứ tự truy vấn trước khi thêm prefix hiện tại. Prefix XOR trùng nhau đại diện những chỉ số khác nhau và phải được tính đủ số lần.

### Giới hạn độ dài đoạn bằng multiset động

Nếu chỉ nhận đoạn có độ dài từ L tới R, với 1<=L<=R, khi xét đầu phải r, chỉ được dùng các chỉ số prefix:

\[
r-R\le l\le r-L,
\qquad l\ge0.
\]

Khi r tăng từng đơn vị, có thể duy trì trie chứa đúng cửa sổ chỉ số này:

- Thêm p[r-L] nếu r>=L.
- Xóa một bản sao của p[r-R-1] nếu chỉ số r-R-1 không âm.
- Sau khi cập nhật, truy vấn p[r] nếu tập ứng viên không rỗng.

Các thao tác theo giá trị có thể dùng insert và eraseOne dù nhiều prefix bằng nhau, vì count giữ đúng số bản sao đang thuộc cửa sổ. Nếu cần dựng chỉ số, còn phải quản lý danh sách chỉ số đang hoạt động cho mỗi giá trị.

Không chỉ “xóa phần tử cũ” theo cảm tính. Hãy viết rõ miền chỉ số hợp lệ ở đầu phải hiện tại, rồi suy ra phần tử đi vào và đi ra để tránh lệch một vị trí.

## 11. Điều kiện bổ sung và giới hạn của trie

### Truy vấn chỉ nhận y không vượt m

Nếu mỗi truy vấn có điều kiện y<=m và tập số gốc là tĩnh, có thể xử lý offline:

1. Sắp các giá trị y tăng dần.
2. Sắp truy vấn theo m tăng dần, giữ chỉ số ban đầu để trả kết quả.
3. Với mỗi truy vấn, thêm vào trie mọi y chưa thêm có y<=m.
4. Truy vấn maxXor(x) trên trie hiện tại.

Trie chỉ chứa các phần tử đủ điều kiện, nên thao tác chọn bit không phải tự kiểm tra y<=m ở mỗi nhánh. Nếu chưa có phần tử nào đủ điều kiện, trả kết quả rỗng theo đề.

Cách này dùng tính đơn điệu của tập ứng viên theo m và yêu cầu được đổi thứ tự truy vấn. Nếu có cập nhật theo thời gian mà đề bắt giữ đúng thứ tự, không áp dụng nguyên mô hình offline trên mà bỏ yếu tố thời gian.

Chi phí gồm sắp xếp và O((n+q)W) cho thêm, truy vấn. Cần tính cả bộ nhớ lưu truy vấn và chỉ số đầu ra ngoài vùng nút trie.

### Một phép XOR chung lên toàn bộ tập

Nếu có thao tác XOR mọi giá trị hiện tại với cùng tag, có thể biểu diễn trì hoãn bằng một biến mặt nạ, tùy hợp đồng bài. Gọi t là mặt nạ hiện tại; khóa lưu vật lý u tương ứng giá trị thật u XOR t.

Với truy vấn x:

\[
x\operatorname{XOR}(u\operatorname{XOR}t)
=(x\operatorname{XOR}t)\operatorname{XOR}u.
\]

Do đó có thể truy vấn trie vật lý bằng x XOR t. Khi thêm hoặc xóa giá trị thật y, thao tác trên khóa y XOR t. Khi XOR toàn tập với d, cập nhật t=t XOR d.

Mọi giá trị và mặt nạ phải nằm trong cùng miền W bit. Đây là phép đổi biểu diễn dựa vào tính chất XOR, không phải cách xử lý tự động các điều kiện thứ tự số như y<=m sau cập nhật toàn tập.

### XOR với một phần tử khác bài XOR của một tập con

Binary trie ở đây chọn **một giá trị y đã được lưu**. Nó không tạo ra mọi tổ hợp XOR của nhiều giá trị.

Với tập {1,2} và x=0, truy vấn lớn nhất với một phần tử trả 2. Nhưng XOR của tập con gồm cả 1 và 2 bằng 3. Hai bài có miền ứng viên khác nhau.

Một bài tối ưu XOR của tổ hợp tập con thường cần một cách biểu diễn khác, chẳng hạn cơ sở tuyến tính XOR. Không coi đường đi trên trie là quyền tự chọn mỗi bit từ các phần tử khác nhau; đường đi phải kết thúc ở một khóa thật đang tồn tại.

### Lớn nhất theo y không có nghĩa lớn nhất theo XOR

Với x=8 và các ứng viên y=7,8:

```text
8 XOR 7 = 15
8 XOR 8 = 0
```

Chọn y lớn nhất về giá trị số sẽ trả kết quả XOR nhỏ hơn. Binary trie tối ưu bit của x XOR y, không đơn thuần tìm số lớn nhất hay gần x nhất trong thứ tự số thông thường.

## 12. Các lỗi cài đặt cần chú ý

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Đọc bit thấp trước để tham lam XOR lớn nhất | Cố tối ưu các trọng số nhỏ trước khi biết bit quyết định; truy vấn tối ưu phải đi từ bit cao xuống |
| Chọn nhánh đối diện chỉ vì child khác -1 | Nhánh có thể đã bị xóa hết; cần count>0 |
| Chỉ đánh dấu lá có-không | Không giữ được nhiều bản sao và số đếm cây con |
| Xóa cả đường hoặc bỏ lá sau một lần xóa | Làm mất các bản sao còn lại hoặc các khóa dùng chung tiền tố |
| Giảm count trước khi biết khóa tồn tại | Có thể tạo số đếm âm hoặc sửa dở đường đi |
| Quên tăng hoặc giảm count ở gốc | size và truy vấn rỗng sai dù các nút dưới còn có vẻ đúng |
| Tự thêm 0 dù bài yêu cầu tập ban đầu rỗng | Đưa thêm một ứng viên không thuộc đề |
| Dùng 0 làm mã báo không có kết quả | Không phân biệt được rỗng với XOR hợp lệ bằng 0 |
| Trả y khi đề hỏi x XOR y | Nhầm hai đại lượng; phải tích lũy bit kết quả hoặc đổi lại đúng công thức |
| Trong countLess, cộng nhánh đang bằng ngưỡng ở cuối | Biến <K thành một phép đếm khác, có thể nhận thêm XOR bằng K |
| Chỉ đọc W bit thấp của K=2^W | Có thể coi ngưỡng toàn miền như 0; xử lý cận trước |
| Lưu tổng số cặp trong int | Tổng có thể tăng theo n^2 dù mỗi truy vấn chỉ đếm tối đa n |
| Giữ tham chiếu tới vector rồi thêm nút | Cấp phát lại có thể làm tham chiếu hết hiệu lực |
| Ước lượng bộ nhớ theo số phần tử đang còn | Bỏ qua các nút của khóa đã xóa mà mã chưa thu hồi |

### Dịch bit phải đúng kiểu và đúng số vị trí

Dùng kiểu unsigned cho khóa và mặt nạ giúp diễn giải theo bit không âm nhất quán. Trong mã, `uint32_t{1} << bit` tạo mặt nạ theo kiểu phù hợp; biến bit là int giảm từ 30 tới 0.

Không viết một vòng có biến bit unsigned với điều kiện bit>=0 rồi giảm mãi: khi về 0 rồi trừ 1, nó sẽ quay thành một số unsigned rất lớn, điều kiện không kết thúc như mong muốn.

Không dịch một giá trị 32 bit đi 32 vị trí, hoặc giá trị 64 bit đi 64 vị trí. Nếu mở rộng W lên 64, biểu thức 1ULL<<W không còn hợp lệ và ngưỡng 2^64 không biểu diễn được trong uint64_t. Cần thiết kế riêng cách nhận ngưỡng và xử lý đầu mút, không chỉ đổi một hằng số BITS.

Một bài dùng giá trị có dấu âm cần xác định rõ thứ tự kết quả. Chuyển kiểu để nhìn mẫu bit không tự chứng minh truy vấn tối ưu cho mọi cách diễn giải signed.

## 13. Tự tạo ca kiểm thử và đối chiếu

Các tình huống sau phục vụ người học kiểm tra cài đặt. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Các ca nhỏ cho maxXor và countLess

Với multiset {1,2,2,7} và x=3:

| Truy vấn | Kết quả đúng | Giải thích |
|---|---:|---|
| XOR lớn nhất | 4 | Từ y=7 |
| XOR nhỏ nhất nếu cài mở rộng | 1 | Từ y=2 |
| Đếm XOR<0 | 0 | Không có kết quả âm |
| Đếm XOR<1 | 0 | Hai kết quả nhỏ nhất bằng 1, chưa được nhận |
| Đếm XOR<2 | 2 | Hai bản sao của 2 |
| Đếm XOR<4 | 3 | Nhận 1,1,2; loại 4 |
| Đếm XOR<5 | 4 | Nhận toàn bộ |

Trong bảng, giá trị sau dấu < là ngưỡng K của truy vấn, không phải giá trị khóa được thêm.

Nên có thêm chuỗi thao tác:

1. Truy vấn khi trie rỗng.
2. Thêm 0 rồi truy vấn với x=0 và x khác 0.
3. Thêm hai bản sao cùng giá trị, xóa một lần rồi kiểm tra giá trị vẫn còn.
4. Xóa hết bản sao của một nhánh, truy vấn lại để chắc nhánh count=0 không được chọn.
5. Thêm lại một giá trị đã xóa để kiểm tra các nút cũ được tái sử dụng đúng.
6. Xóa hết tập, truy vấn rỗng rồi thêm một khóa khác.

Các thao tác xóa trong dữ liệu chính phải hợp lệ. Nếu kiểm tra riêng API eraseOne với khóa chưa có, hàm phải trả false và toàn bộ count phải giữ nguyên.

### Kiểm tra bit cao và ngưỡng toàn miền

Với W=31, dùng các giá trị 0,2^30,2^31-1 để chắc bit 30 được xử lý. Những test chỉ dùng số nhỏ có thể không phát hiện việc thiếu bit cao nhất.

Xét multiset {0,0,2^30,2^31-1}, truy vấn x=0:

- XOR lớn nhất là 2^31-1.
- Đếm <1 bằng 2, do hai bản sao của 0.
- Đếm <2^30 bằng 2, vì giá trị đúng bằng 2^30 chưa được nhận.
- Đếm <2^31 bằng 4, nhận toàn bộ.

Ngưỡng 0 và 2^31 nên được kiểm tra cả khi tập rỗng lẫn khi có nhiều phần tử. Xóa một bản sao 0 phải làm các truy vấn đếm tương ứng giảm 1 nhưng không khiến khóa 0 biến mất hoàn toàn.

### Lời giải tham chiếu trực tiếp

Trên dữ liệu nhỏ, giữ một vector chứa mọi bản sao:

- Thêm bằng cách thêm một phần tử.
- Xóa bằng cách tìm và xóa đúng một lần xuất hiện.
- Max XOR bằng cách duyệt toàn bộ và lấy lớn nhất, xử lý vector rỗng riêng.
- CountLess bằng cách duyệt toàn bộ và đếm đúng điều kiện nghiêm ngặt.
- Nếu có truy vấn hạng, tạo các giá trị XOR rồi sắp để lấy phần tử thứ k.

So từng kết quả truy vấn với trie sau cùng một chuỗi thao tác. Cách tham chiếu không dùng cây và có thể chậm O(n) mỗi truy vấn, nhưng phù hợp cho dữ liệu nhỏ.

Có thể giảm W xuống một số nhỏ khi kiểm tra thuật toán, rồi thử mọi x trong [0,2^W) và mọi K từ 0 tới 2^W trên nhiều multiset nhỏ. Cách này bao phủ các kiểu rẽ nhánh của truy vấn đếm, trong đó có đầu mút K=2^W.

### Kiểm tra bất biến và các biến đổi giữ kết quả

Sau thao tác thêm hoặc xóa:

- Count ở gốc phải bằng số bản sao của cấu trúc tham chiếu.
- Không count nào được âm.
- Ở nút trong, count bằng tổng count các con.
- Nếu một nút có count>0 và chưa tới độ sâu W, ít nhất một con có count>0.
- Count tại lá của một khóa bằng tần suất khóa đó.

Nếu thêm một bản sao y, kết quả countLess(x,K) tăng đúng 1 khi x XOR y<K và giữ nguyên nếu không. Max XOR không giảm khi thêm phần tử; nó không tăng khi xóa phần tử, khi cả hai trạng thái đang so đều không rỗng.

Nếu nhân đôi số bản sao của mọi khóa, giá trị XOR lớn nhất giữ nguyên còn mọi số đếm dưới ngưỡng nhân đôi. Nếu XOR đồng thời x và mọi khóa y với cùng một mặt nạ t trong miền W bit, các kết quả XOR giữ nguyên vì:

\[
(x\operatorname{XOR}t)\operatorname{XOR}
(y\operatorname{XOR}t)=x\operatorname{XOR}y.
\]

Các quan hệ này giúp phát hiện lỗi nhưng không thay thế việc so với một kết quả tham chiếu đúng.

### Quan sát thời gian, bộ nhớ và phản hồi hệ thống chấm

Thêm nhiều bản sao cùng khóa kiểm tra số đếm mà không cần tạo nhiều nút. Thêm nhiều khóa khác nhau rồi xóa kiểm tra sự khác biệt giữa kích thước multiset đang hoạt động và vùng nút đã cấp phát.

Đo bộ nhớ theo số nút và dung lượng vector, không chỉ số lần truy vấn. Một giới hạn bộ nhớ thấp có thể buộc thay cấu trúc lưu hoặc tận dụng thêm tính chất của bài, dù độ phức tạp O(W) của từng thao tác đã tốt.

Nếu bị Wrong Answer, giữ một chuỗi thao tác ngắn và đối chiếu multiset sau từng bước. Nếu bị lỗi thực thi, kiểm tra chỉ số -1, dịch bit quá độ rộng và tham chiếu hết hiệu lực khi vector đổi vùng nhớ. Nếu bị Memory Limit Exceeded, tính lại số nút đã từng tạo, sizeof(Node), capacity và các dữ liệu ngoài trie.

## 14. Câu hỏi tự kiểm tra

1. **Vì sao mọi khóa phải dùng cùng W bit?** Để cạnh ở cùng độ sâu luôn đại diện cùng trọng số bit, kể cả với số có nhiều số 0 ở đầu.
2. **Vì sao truy vấn lớn nhất ưu tiên bit XOR cao bằng 1?** Trọng số của một bit cao lớn hơn tổng tất cả bit thấp hơn nên không thể bị bù lại.
3. **Con đã được cấp phát có luôn được phép chọn không?** Không. Khi hỗ trợ xóa, phải có count>0.
4. **Xóa một lần một khóa trùng làm gì?** Giảm một đơn vị dọc đường của khóa, giữ các bản sao còn lại và các nhánh dùng chung.
5. **Khi bit ngưỡng bằng 1, vì sao cộng được toàn bộ nhánh tạo XOR bit 0?** Vì tiền tố đã nhỏ hơn ngưỡng tại bit đầu tiên khác nhau, mọi đuôi bit đều hợp lệ.
6. **Vì sao không cộng nhánh còn bằng ngưỡng sau bit cuối?** Điều kiện là XOR<K, không nhận XOR=K.
7. **Tại sao phải xử lý K=2^W riêng?** Ngưỡng cần thêm một bit ngoài W bit của khóa; mọi XOR trong miền đều nhỏ hơn nó.
8. **Khi đếm cặp i<j, truy vấn trước hay sau khi thêm a[j]?** Trước khi thêm, để trie chỉ chứa các chỉ số i<j và mỗi cặp được tính đúng một lần.
9. **Vai trò của prefix XOR bằng 0 là gì?** Nó đại diện điểm bắt đầu trước phần tử đầu tiên, cho phép xét các đoạn con bắt đầu tại 0.
10. **Binary trie này có tối ưu XOR của một tập con nhiều phần tử không?** Không. Nó chọn một khóa đã lưu; miền tổ hợp tập con cần cách biểu diễn khác.

Khi trình bày lời giải XOR bằng binary trie, cần chỉ rõ miền bit, ý nghĩa count, tập ứng viên đang có tại thời điểm truy vấn và cách chọn nhánh. Những yếu tố đó quyết định cả tính đúng, số bước theo bit và bộ nhớ cần cấp phát dưới giới hạn của đề.