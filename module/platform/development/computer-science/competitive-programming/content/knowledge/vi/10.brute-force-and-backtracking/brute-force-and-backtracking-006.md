# Loại bỏ đối xứng và tránh sinh trùng nghiệm

Một thuật toán quay lui có thể tạo nhiều đường đi trong cây tìm kiếm nhưng những đường đó lại cho cùng một đáp án theo cách đề định nghĩa. Ví dụ, hai số `1` ở hai vị trí khác nhau có thể bị hoán đổi mà dãy giá trị cuối không thay đổi. Một chu trình cũng có thể được viết bắt đầu từ nhiều đỉnh hoặc theo hai chiều.

Loại bỏ phần lặp như vậy giúp giảm số cấu hình phải xét. Tuy nhiên, trước khi bỏ một nhánh, phải biết đề coi hai cấu hình là cùng một nghiệm hay là hai nghiệm khác nhau. Bỏ trùng sai có thể làm thiếu số cách hoặc bỏ mất một nghiệm tối ưu.

Bài học trình bày cách chọn một đại diện cho mỗi nhóm nghiệm tương đương, các quy tắc bỏ trùng ngay khi sinh và những trường hợp không được chia đơn giản số nghiệm cho một hệ số đối xứng.

## 1. Trước hết phải định nghĩa “cùng một nghiệm”

Cho ba phần tử có giá trị `[1,1,2]`. Gọi hai vị trí chứa `1` là `1a`, `1b` để phân biệt đối tượng.

Nếu cần liệt kê hoán vị của **ba đối tượng có nhãn**, có `3! = 6` nghiệm. Hai thứ tự `1a,1b,2` và `1b,1a,2` khác nhau vì đối tượng ở từng vị trí khác nhau.

Nếu chỉ cần các **dãy giá trị khác nhau**, cả hai thứ tự trên đều tạo `1,1,2`. Chỉ có ba kết quả:

```text
1 1 2
1 2 1
2 1 1
```

Cùng dữ liệu, cùng một cây quay lui ban đầu, nhưng hai yêu cầu có số nghiệm khác nhau.

Bảng câu hỏi cần đọc từ đề:

| Đặc điểm | Có thể làm thay đổi cách tính nghiệm |
|---|---|
| Phần tử có chỉ số hoặc danh tính riêng | Hai phần tử cùng giá trị vẫn có thể là hai lựa chọn khác nhau |
| Thứ tự được tính | Hoán đổi hai vị trí có thể tạo một nghiệm mới |
| Nhóm có nhãn | Chia vào nhóm A và B có thể khác đổi nhãn hai nhóm |
| Vòng tròn không có điểm bắt đầu | Các phép quay có thể được coi là tương đương |
| Hướng của chu trình | Đảo chiều có thể giống hoặc khác tùy bài |
| Mục tiêu và ràng buộc | Một phép biến đổi chỉ là đối xứng nếu giữ các điều kiện liên quan |

Không suy ra quyền bỏ trùng chỉ từ việc hai kết quả nhìn giống nhau khi in. Có thể đề yêu cầu đếm theo vị trí nhưng định dạng không in danh tính của từng phần tử.

## 2. Hai nguồn trùng thường gặp

### 2.1. Nhiều cách xây cùng một cấu hình

Nếu muốn chọn một tập gồm `k` phần tử mà không xét thứ tự, cho phép chọn tự do mọi vị trí còn lại ở mỗi bước có thể sinh tập đó theo `k!` thứ tự.

Một cách tránh ngay từ đầu là chỉ chọn các chỉ số tăng dần. Tập `{2,5,7}` chỉ được xây qua thứ tự `2 → 5 → 7`.

Đây là thay cách biểu diễn và thứ tự xây để mỗi tập có một đường sinh duy nhất. Nếu các chỉ số là đối tượng khác nhau, vẫn giữ mọi tập chỉ số, kể cả chúng có cùng dãy giá trị.

### 2.2. Nhiều cấu hình được đề coi là tương đương

Một chu trình vô hướng có thể được viết từ nhiều đỉnh và theo hai chiều. Các dãy chỉ số khác nhau nhưng cùng mô tả một vòng đi.

Muốn chỉ lấy một đại diện, cần một quan hệ tương đương rõ ràng, chẳng hạn “giống nhau sau phép quay hoặc đảo chiều”. Sau đó phải bảo đảm:

1. Mỗi nhóm tương đương hợp lệ còn ít nhất một đại diện.
2. Không còn hai kết quả được xuất thuộc cùng một nhóm.

Hai điều này tương ứng với không bỏ sót và không sinh trùng. Chỉ chứng minh một phía chưa đủ.

## 3. Chọn đại diện chuẩn

Một cách tổng quát là tạo một dạng chuẩn cho mỗi cấu hình. Ví dụ, chọn dãy nhỏ nhất theo thứ tự từ điển trong các cấu hình tương đương.

```text
canonical(configuration) = đại diện chuẩn của nhóm tương đương
```

Có hai cách sử dụng:

- Sinh cấu hình đầy đủ, chuyển về dạng chuẩn rồi đưa vào một tập hợp.
- Chỉ sinh các cấu hình có thể là đại diện chuẩn ngay trong quá trình quay lui.

Cách dùng tập hợp thường dễ làm bản đối chứng, nhưng vẫn trả chi phí sinh các bản trùng. Nếu lưu mọi kết quả, còn có chi phí bộ nhớ lớn.

Bỏ trùng ngay khi sinh có thể tiết kiệm hơn, nhưng điều kiện cắt phải được chứng minh. Không được cắt một tiền tố chỉ vì nó chưa giống dạng chuẩn nếu các quyết định sau vẫn có thể làm thay đổi quan hệ so sánh hoặc lớp tương đương.

Một nguyên tắc hữu ích là tìm một quy tắc đại diện có thể thực thi cục bộ, chẳng hạn ưu tiên bản sao có chỉ số nhỏ hơn của cùng một giá trị ở mỗi mức chọn hoán vị.

## 4. Hoán vị có giá trị trùng: quy tắc ở cùng mức đệ quy

### 4.1. Trạng thái

Sắp mảng không giảm. Dùng:

- `used[i]`: phần tử tại vị trí `i` trong mảng đã sắp đã được chọn vào tiền tố hay chưa.
- `current`: dãy giá trị đang xây.
- `depth`: số vị trí đã điền.

Nếu chỉ kiểm tra `!used[i]`, hai bản sao bằng nhau vẫn được phân biệt theo chỉ số, nên sinh nhiều lần cùng dãy giá trị.

### 4.2. Điều kiện bỏ trùng

Khi thử phần tử `i`, bỏ qua nếu:

```text
values[i] == values[i - 1]
và phần tử i - 1 chưa được dùng
```

Đầy đủ trong vòng lặp:

```cpp
if (used[i]) continue;
if (i > 0 && values[i] == values[i - 1] && !used[i - 1]) {
    continue;
}
```

Ý nghĩa:

> Nếu còn hai bản sao bằng nhau cùng có thể được chọn cho vị trí hiện tại, chỉ mở nhánh dùng bản sao đứng trước.

Nếu bản sao đứng trước đã nằm trong tiền tố, bản sao hiện tại vẫn được dùng. Nhờ vậy có thể tạo các dãy chứa nhiều lần cùng giá trị.

### 4.3. Vì sao không được bỏ mọi bản sao sau?

Điều kiện sai:

```cpp
if (i > 0 && values[i] == values[i - 1]) continue;
```

sẽ không bao giờ cho chọn bản sao thứ hai. Với `[1,1,2]`, không thể điền đủ ba vị trí bằng quy tắc đó.

Điểm quan trọng không phải “một giá trị chỉ được dùng một lần”, mà là “cùng một vị trí quyết định không mở nhiều nhánh tương đương do hoán đổi danh tính những bản sao chưa dùng”.

## 5. Cài đặt C++17 và chứng minh không mất dãy giá trị

### 5.1. Bài toán minh họa

Cho `0 ≤ n ≤ 10` số nguyên, trị tuyệt đối không quá `10⁹`. Đếm các dãy giá trị khác nhau thu được bằng cách hoán vị toàn bộ phần tử. Quy ước với `n = 0` có đúng một dãy rỗng.

Chương trình dưới dùng quay lui để minh họa cách sinh duy nhất. Nếu chỉ cần số lượng cho một bài có cấu trúc đúng như vậy, công thức đa tập ở phần sau có thể tính trực tiếp mà không sinh từng dãy.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class UniquePermutations {
private:
    vector<long long> values;
    vector<char> used;
    vector<long long> current;
    long long count = 0;

    void search() {
        if (current.size() == values.size()) {
            ++count;
            return;
        }

        for (int i = 0; i < static_cast<int>(values.size()); ++i) {
            if (used[i]) continue;
            if (i > 0 && values[i] == values[i - 1] && !used[i - 1]) {
                continue;
            }

            used[i] = true;
            current.push_back(values[i]);
            search();
            current.pop_back();
            used[i] = false;
        }
    }

public:
    explicit UniquePermutations(vector<long long> input)
        : values(input), used(input.size(), false) {
        sort(values.begin(), values.end());
    }

    long long count_all() {
        count = 0;
        search();
        return count;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> values(n);
    for (long long& value : values) cin >> value;

    UniquePermutations generator(values);
    cout << generator.count_all() << '\n';
}
```

Đầu vào:

```text
3
1 1 2
```

Đầu ra:

```text
3
```

Tại lá, `current` chính là một dãy giá trị duy nhất. Nếu bài yêu cầu liệt kê, có thể xử lý hoặc xuất `current` tại đó. Không cần lưu toàn bộ kết quả nếu có thể xử lý lần lượt.

### 5.2. Bất biến về thứ tự dùng các bản sao

Với mỗi nhóm phần tử cùng giá trị trong mảng đã sắp, các bản sao đã dùng luôn là một tiền tố của nhóm đó theo thứ tự chỉ số.

Ban đầu chưa dùng bản sao nào, tính chất đúng. Một bản sao chỉ được chọn khi bản đứng trước nó đã dùng, hoặc nó là bản đầu nhóm. Sau bước hoàn tác, bản vừa chọn được bỏ đúng theo nhánh đang kết thúc, khôi phục trạng thái cha.

Do đó, nếu có ba bản sao bằng nhau, chúng chỉ có thể được dùng theo thứ tự chỉ số thứ nhất, thứ hai, thứ ba. Danh tính không được phép hoán đổi để sinh cùng dãy giá trị lần nữa.

### 5.3. Không bỏ sót

Lấy một dãy giá trị bất kỳ tạo được từ đa tập ban đầu. Gán lần xuất hiện đầu của một giá trị cho bản sao có chỉ số nhỏ nhất, lần xuất hiện tiếp theo cho bản sao kế tiếp, và cứ như vậy.

Đường chọn chỉ số này thỏa mọi điều kiện của thuật toán: khi chọn một bản sao sau, bản trước đã có trong tiền tố. Vì vậy dãy giá trị đó có một đường được sinh.

### 5.4. Không sinh trùng

Với một dãy giá trị đã cố định, lần xuất hiện thứ `j` của một giá trị buộc dùng bản sao thứ `j` của giá trị đó theo thứ tự đã sắp. Không còn một lựa chọn chỉ số khác tạo cùng dãy mà vẫn thỏa bất biến.

Mỗi dãy vì vậy được sinh đúng một lần.

### 5.5. Tài nguyên và giới hạn

Độ sâu không vượt `n + 1` lời gọi. Mảng và tiền tố đang xây dùng `O(n)` bộ nhớ phụ; không giữ mọi hoán vị.

Trong trường hợp mọi giá trị khác nhau, số lá là `n!`. Mỗi nút kiểm tra tối đa `n` ứng viên, nên một cận trên thuận tiện cho thời gian là `O(n · n!)`, ngoài chi phí sắp `O(n log n)`.

Bỏ trùng không loại được tăng trưởng giai thừa nếu dữ liệu vốn không trùng. Nếu phải xuất mọi dãy dài `n`, riêng lượng xuất cũng có thể theo `n` nhân số dãy.

Với `n ≤ 10`, số dãy không vượt `10! = 3628800`, kiểu `long long` đủ chứa số đếm. Khi đổi giới hạn hoặc thêm mục tiêu khác, phải phân tích lại kiểu số và số cấu hình.

## 6. Đối chứng bằng công thức đa tập

Nếu các giá trị phân biệt có tần suất `c₁, c₂, …, c_m`, tổng bằng `n`, số hoán vị giá trị là:

```text
n! / (c₁! · c₂! · ... · c_m!)
```

Lý do: với một dãy giá trị cố định, hoán đổi danh tính của `c_j` bản sao cùng giá trị tạo `c_j!` hoán vị đối tượng có nhãn cùng ánh xạ về dãy đó. Số tiền ảnh này giống nhau cho mọi dãy giá trị.

Ví dụ:

```text
[1,1,2]       → 3! / 2! = 3
[1,1,2,2]     → 4! / (2!·2!) = 6
[7,7,7,7]     → 4! / 4! = 1
```

Ở đây phép chia là hợp lệ vì đã giải thích được cùng một hệ số cho mọi dãy. Không phải mọi bài có đối xứng đều cho phép chia tổng số cấu hình theo cách đơn giản như vậy.

Với giới hạn lớn, giai thừa có thể tràn trước khi chia, dù kết quả cuối nhỏ hơn. Nếu tính theo modulo, phép chia số nguyên trực tiếp cũng không tự tương đương phép chia theo modulo. Công thức toán học vẫn cần một cách tính phù hợp với miền số của bài.

## 7. Chọn tổ hợp từ các giá trị có thể trùng

Nếu cần chọn đúng `k` phần tử và chỉ liệt kê các dãy giá trị không giảm khác nhau, dùng tham số `start` để các chỉ số được chọn tăng dần.

Ở cùng một lần gọi, bỏ một bản sao nếu nó bằng phần tử trước và không phải ứng viên đầu tiên của mức đó:

```cpp
void choose(int start) {
    if (current.size() == k) {
        process(current);
        return;
    }

    for (int i = start; i < n; ++i) {
        if (i > start && values[i] == values[i - 1]) continue;
        current.push_back(values[i]);
        choose(i + 1);
        current.pop_back();
    }
}
```

Đoạn mẫu giả sử `values` đã sắp, `0 ≤ k ≤ n`, và các biến cùng `process` được định nghĩa trong bộ gọi.

Với `[1,1,2]`, `k = 2`, có hai dãy giá trị:

```text
1 1
1 2
```

Tại gốc, nhánh bắt đầu bằng bản sao `1` thứ hai bị bỏ vì nhánh bắt đầu bằng bản đầu đã bao phủ cùng lựa chọn giá trị. Nhưng sau khi chọn `1` thứ nhất, lời gọi sâu hơn có `start` mới, nên vẫn được chọn `1` thứ hai để tạo `1,1`.

Điều kiện là `i > start`, không phải luôn `i > 0`. Nếu dùng điều kiện toàn cục, có thể loại mất nhu cầu dùng nhiều bản sao ở các mức khác nhau.

Nếu đề đếm **tập chỉ số**, cùng ví dụ có ba tập: chọn hai vị trí chứa `1`, hoặc chọn một trong hai vị trí `1` cùng vị trí `2`. Khi đó không được dùng bước bỏ giá trị trùng này để giảm số cách còn hai.

## 8. Đối xứng quay và phản ví dụ cho phép chia đơn giản

Xét chuỗi nhị phân dài `4`, coi hai chuỗi giống nhau nếu quay vòng được thành nhau. Không xét phản chiếu trong ví dụ này.

Có `16` chuỗi có vị trí bắt đầu được đánh dấu, nhưng mỗi lớp quay không có cùng số phần tử:

- `0000` chỉ có một dạng sau các phép quay.
- `0101` có hai dạng: `0101`, `1010`.
- `0001` có bốn dạng.

Các chuỗi có tính tuần hoàn có thể được một phép quay khác không vẫn giữ nguyên. Vì vậy không thể lấy `16 / 4 = 4` làm số lớp.

Thực tế có sáu đại diện nhỏ nhất theo thứ tự từ điển:

```text
0000
0001
0011
0101
0111
1111
```

Một bản đối chứng trên kích thước nhỏ có thể tạo mọi chuỗi, lấy dạng quay nhỏ nhất rồi đưa vào tập:

```python
from itertools import product


def canonical_rotation(text):
    if not text:
        return text
    return min(text[offset:] + text[:offset]
               for offset in range(len(text)))


def binary_rotation_classes(length):
    classes = set()
    for symbols in product("01", repeat=length):
        text = "".join(symbols)
        classes.add(canonical_rotation(text))
    return classes
```

Với `length = 4`, tập có sáu phần tử nêu trên. Đoạn mã này là phương pháp đối chứng để tự chạy, không phải báo cáo một lần thực thi đã có.

Tạo và so mọi phép quay bằng cách cắt, nối chuỗi có thể tốn `O(n²)` cho một chuỗi dài `n`. Toàn bộ vét cạn nhị phân có thời gian theo `2ⁿ` nhân chi phí chuẩn hóa và bộ nhớ theo số lớp lưu. Nó chỉ phù hợp kích thước nhỏ hoặc làm đối chứng cho một thuật toán tốt hơn.

### Khi nào được chia theo một hệ số?

Phải chứng minh mọi lớp tương đương có đúng cùng số đại diện được bộ sinh ban đầu tạo ra. Nếu có cấu hình bất biến dưới một phép đối xứng không tầm thường, kích thước lớp có thể nhỏ hơn và phép chia đều cần được xét lại.

Không dùng phép chia nguyên để “sửa” một số đếm trùng khi chưa hiểu số lần mỗi nghiệm đã xuất hiện.

## 9. Chu trình qua các đỉnh phân biệt: cố định điểm đầu và chiều

Xét một đồ thị vô hướng đơn có `n ≥ 3` đỉnh phân biệt, đánh số `1..n`. Cần liệt kê các chu trình Hamilton, coi cùng một vòng là một nghiệm bất kể điểm bắt đầu và chiều đi.

Một dãy biểu diễn chu trình có thể được quay để bắt đầu từ bất kỳ đỉnh nào. Vì các đỉnh phân biệt và mọi chu trình dùng tất cả đỉnh, đỉnh `1` xuất hiện đúng một lần.

### 9.1. Cố định đỉnh đầu

Chỉ sinh các dãy bắt đầu bằng `1`. Mỗi lớp quay có đúng một dãy như vậy, nên không mất một vòng nào và loại trùng do điểm bắt đầu.

Sau khi đã cố định điểm đầu, hai chiều vẫn tạo hai dãy:

```text
1, v₂, ..., vₙ
1, vₙ, ..., v₂
```

### 9.2. Chọn một chiều

Có thể chỉ nhận khi:

```text
v₂ < vₙ
```

Vì `n ≥ 3` và các đỉnh phân biệt, `v₂` khác `vₙ`, nên đúng một trong hai chiều thỏa bất đẳng thức. Đảo chiều giữ tính hợp lệ vì đồ thị vô hướng.

Bộ sinh còn phải kiểm tra các cạnh liên tiếp và cạnh từ đỉnh cuối về đỉnh `1`. Quy tắc đối xứng không thay thế kiểm tra chu trình thật sự tồn tại.

### 9.3. Những thay đổi làm lập luận không còn áp dụng

- Đồ thị có hướng: đảo chiều chưa chắc vẫn là đường đi hợp lệ.
- Đề coi chiều là một phần của nghiệm: hai chiều phải được giữ riêng.
- Đề đánh dấu điểm bắt đầu hoặc có chi phí phụ thuộc thời điểm bắt đầu: không được tự cố định đỉnh `1` theo lập luận quay cũ.
- Có đỉnh lặp hoặc cấu hình tuần hoàn: số dạng quay có thể không còn đồng nhất như chu trình qua các đỉnh phân biệt.

Các giả thiết “vô hướng”, “đỉnh phân biệt”, “`n ≥ 3`” và “coi quay, đảo là cùng nghiệm” đều là phần cần có trong chứng minh.

## 10. Đối xứng phải giữ ràng buộc và mục tiêu

Một phép đổi tên hoặc đổi vị trí chỉ là đối xứng hữu ích nếu đưa nghiệm hợp lệ sang nghiệm hợp lệ và giữ ý nghĩa mà bài yêu cầu.

### Hai nhóm không có nhãn

Nếu chia một tập đối tượng thành hai nhóm không rỗng, hai nhóm không có tên và điều kiện hai nhóm hoàn toàn đối xứng, có thể buộc một đối tượng cố định thuộc nhóm đầu để chọn một hướng biểu diễn của phép chia.

Nếu hai nhóm có sức chứa khác nhau, vai trò khác nhau hoặc đề đặt nhãn A, B có ý nghĩa, đổi nhóm có thể làm thay tính hợp lệ hoặc tạo một nghiệm khác. Không áp quy tắc cố định đối tượng chỉ từ việc có hai nhóm.

### Bài tối ưu

Nếu một phép biến đổi giữ tính hợp lệ nhưng đổi giá trị mục tiêu, các cấu hình không tương đương cho mục đích tối ưu. Chỉ giữ một đại diện tùy ý có thể bỏ nghiệm tốt nhất.

Nếu mục tiêu chính giữ nguyên nhưng có quy tắc phụ như nhỏ nhất theo thứ tự từ điển, đại diện được chọn cần thỏa quy tắc phụ. Việc giữ một nghiệm tối ưu bất kỳ chưa giải hết yêu cầu.

### Đếm nghiệm theo nhãn

Có thể dùng đối xứng để giảm việc tìm kiếm bên trong rồi khôi phục số lượng, nhưng phải biết đúng trọng số của từng đại diện. Không tự nhân một hệ số chung nếu các lớp có kích thước khác nhau.

## 11. Loại trùng sau khi sinh và khi đang sinh

| Cách làm | Ưu điểm | Chi phí hoặc nghĩa vụ |
|---|---|---|
| Sinh mọi cấu hình rồi dùng tập | Dễ viết đối chứng, ít điều kiện cắt | Vẫn tốn thời gian sinh bản trùng; giữ nhiều kết quả |
| Chuẩn hóa từng cấu hình | Có định nghĩa đại diện rõ | Chi phí tạo dạng chuẩn, bộ nhớ nếu lưu |
| Bỏ trùng ngay ở mỗi mức | Giảm nhánh trước khi đi sâu | Phải chứng minh không mất và không trùng |
| Phá đối xứng bằng ràng buộc đại diện | Có thể giảm mạnh không gian | Chỉ hợp lệ khi phép đối xứng giữ toàn bộ bài toán |

Một quy trình thực hành là dùng cách đơn giản sau khi sinh làm bản tham chiếu trên `n` nhỏ. Sau đó thêm điều kiện bỏ trùng trực tiếp và so tập kết quả của hai cách.

Nếu chỉ so số lượng, hai lỗi khác nhau có thể tình cờ bù nhau. So tập các cấu hình chuẩn còn giúp xác nhận không chỉ đủ số mà đúng các nghiệm cần có.

## 12. Kiểm thử để phát hiện bỏ trùng quá mạnh hoặc quá yếu

Với hoán vị giá trị, nên có:

```text
[]             → 1 dãy rỗng
[5]            → 1
[1,2,3]        → 6
[1,1,2]        → 3
[1,1,2,2]      → 6
[7,7,7,7]      → 1
```

Các nhóm này tấn công những lỗi khác nhau:

- Mọi phần tử khác nhau: không được bỏ nhánh hợp lệ vì điều kiện sai.
- Mọi phần tử giống nhau: không được sinh lại cùng dãy nhiều lần.
- Hai hoặc nhiều nhóm trùng: kiểm tra quy tắc `used` trong các mức sâu.
- Dãy rỗng nếu miền cho phép: kiểm tra quy ước một cấu hình rỗng.

Với quay vòng, có cả chuỗi không tuần hoàn và chuỗi tuần hoàn như `0000`, `0101`. Chỉ thử chuỗi có đủ `n` dạng quay sẽ che lỗi chia đồng loạt cho `n`.

Với chu trình vô hướng, thử cả hai chiều của một vòng và xác nhận đúng một dạng được giữ sau cố định điểm đầu, chiều. Nếu mở rộng sang có hướng, thay bộ kiểm tra theo hợp đồng mới thay vì giữ nguyên tiêu chí cũ.

### Khi kết quả khác nhau

Lưu một cấu hình bị thiếu hoặc bị sinh nhiều lần, rồi ghi đường chọn chỉ số đã tạo ra nó. Cấu hình giá trị cùng danh tính bản sao như `1a`, `1b` thường làm rõ điều kiện nào đã bỏ quá nhiều hoặc mở nhánh tương đương.

Không chỉ đổi `!used[i - 1]` thành `used[i - 1]` theo một mẫu chép ở nơi khác mà không chứng minh lại. Cùng hình thức điều kiện có thể xuất hiện trong những cách đặt trạng thái hoặc cách nhận đại diện khác nhau.

## 13. Hiệu năng và lượng đầu ra

Đối xứng có thể giảm số cấu hình cần duyệt, nhưng tốc độ còn phụ thuộc chi phí kiểm tra đại diện và chuẩn hóa.

Nếu mỗi nghiệm có `n` phần tử và cần xuất `K` nghiệm, riêng lượng phần tử xuất là `nK`. Không thể làm toàn bộ thời gian nhỏ hơn lượng kết quả phải tạo chỉ bằng một điều kiện cắt.

Nếu đề chỉ hỏi tồn tại, có thể dừng sau nghiệm đầu, nhưng đó là yêu cầu khác với liệt kê hoặc đếm. Nếu đề chỉ hỏi số hoán vị đa tập, một công thức đếm có thể phù hợp hơn sinh từng hoán vị; dùng quay lui chỉ vì đã loại trùng chưa chắc đáp ứng một giới hạn lớn hơn.

Khi đo, ghi:

- Số nút mở và số cấu hình hoàn chỉnh.
- Số cấu hình chuẩn khác nhau.
- Chi phí của bước chuẩn hóa.
- Bộ nhớ lưu kết quả nếu có.
- Lượng đầu ra và thời gian xử lý nó.

Không so một bản liệt kê mọi nghiệm với một bản chỉ đếm rồi quy toàn bộ chênh lệch cho kỹ thuật loại đối xứng.

## 14. Bài tập tự luyện

### Bài 1 — Giá trị hay danh tính?

Với `[1,1,2]`, cần đếm cách chọn hai **chỉ số**. Có bao nhiêu tập? Nếu chỉ liệt kê các dãy giá trị không giảm khác nhau thì có bao nhiêu? Giải thích vì sao một quy tắc bỏ trùng không thể dùng chung mà không đọc đặc tả.

### Bài 2 — Điều kiện thiếu `used`

Trong sinh hoán vị, vì sao bỏ mọi `i` có `values[i] == values[i - 1]` làm sai? Dùng `[1,1]` để chỉ ra dãy bị mất.

### Bài 3 — Cùng mức đệ quy

Trong sinh tổ hợp, điều kiện là `i > start` thay vì `i > 0`. Vì sao việc chọn `1` thứ hai ở mức sâu hơn vẫn phải được phép khi muốn tạo dãy `[1,1]`?

### Bài 4 — Phép chia theo quay

Có `16` chuỗi nhị phân dài `4`. Vì sao chia cho `4` không cho số nhóm quay đúng? Nêu hai chuỗi có số dạng quay khác nhau.

### Bài 5 — Đồ thị có hướng

Quy tắc cố định đỉnh đầu rồi giữ `v₂ < vₙ` được chứng minh cho chu trình vô hướng. Vì sao không thể tự áp sang đồ thị có hướng?

### Bài 6 — Nhóm có vai trò khác nhau

Hai nhóm có sức chứa khác nhau. Một bạn buộc phần tử đầu vào nhóm A để loại đối xứng đổi tên nhóm. Phần nào của lập luận đối xứng cần được kiểm tra và có thể thất bại?

### Bài 7 — Chỉ so số lượng

Bản sinh mới cho cùng số kết quả với bản tham chiếu trên một ca. Vì sao vẫn nên so các tập cấu hình chuẩn nếu kích thước nhỏ cho phép?

## 15. Gợi ý tự đối chiếu

**Bài 1.** Có ba tập chỉ số: hai vị trí chứa `1`, hoặc mỗi vị trí `1` ghép với vị trí `2`. Chỉ có hai dãy giá trị `[1,1]`, `[1,2]`. Bỏ trùng theo giá trị thay đổi cách tính nghiệm nếu đề giữ danh tính.

**Bài 2.** Bản sao thứ hai không bao giờ được dùng nên không thể điền đủ hai vị trí. Cần cho phép nó sau khi bản trước đã có trong tiền tố, và chỉ bỏ các nhánh tương đương đang cạnh tranh ở cùng mức.

**Bài 3.** Sau khi chọn một `1`, ứng viên đầu của lời gọi mới có thể chính là bản sao `1` kế tiếp. Nó không trùng với một nhánh anh em ở mức mới; nó là lần xuất hiện thứ hai cần thiết trong nghiệm.

**Bài 4.** `0000` có một dạng quay, `0101` có hai, còn `0001` có bốn. Các lớp không cùng kích thước, nên không được chia đều. Có sáu lớp theo đại diện đã liệt kê.

**Bài 5.** Một vòng hợp lệ theo chiều này có thể không có các cạnh theo chiều đảo. Đảo không còn là phép biến đổi giữ tính hợp lệ, nên cắt một chiều có thể bỏ một nghiệm không có bản tương đương còn lại.

**Bài 6.** Đổi hai nhóm phải giữ mọi ràng buộc và mục tiêu. Sức chứa khác nhau có thể làm một phép đổi nhóm biến nghiệm hợp lệ thành không hợp lệ; hai nhóm không phải đối xứng chỉ vì đều được gọi là nhóm.

**Bài 7.** Một nghiệm bị thiếu và một nghiệm sai được thêm có thể làm số lượng bằng nhau. So tập chuẩn kiểm tra danh tính các nghiệm, giúp thấy trực tiếp phần thiếu hoặc phần thừa.

## 16. Danh sách tự kiểm tra trước khi nộp

1. Đề tính nghiệm theo chỉ số, danh tính, thứ tự hay chỉ theo giá trị?
2. Phép quay, đảo hoặc đổi nhãn có thực sự được coi là cùng nghiệm không?
3. Mỗi phép đối xứng có giữ tính hợp lệ, mục tiêu và quy tắc phụ không?
4. Mỗi lớp còn ít nhất một đại diện và không còn hai đại diện được sinh không?
5. Điều kiện bỏ trùng đang áp ở cùng mức hay vô tình cấm dùng bản sao ở mức sâu hơn?
6. Nếu chia hoặc nhân số nghiệm theo một hệ số, đã chứng minh kích thước lớp tương ứng chưa?
7. Các cấu hình tuần hoàn, mọi giá trị bằng nhau và nhiều nhóm trùng đã được thử chưa?
8. Trạng thái `used` và cấu hình hiện tại có được hoàn tác đúng không?
9. Có bản đối chứng đơn giản để so tập kết quả trên miền nhỏ không?
10. Số cấu hình xấu nhất, kiểu số, bộ nhớ và lượng xuất có phù hợp giới hạn không?

Loại trùng đúng bắt đầu từ cách đề định nghĩa nghiệm tương đương. Khi chọn được một đại diện có chứng minh không mất và không lặp, bạn có thể giảm công việc quay lui mà vẫn giữ nguyên kết quả cần tìm, đếm hoặc liệt kê.