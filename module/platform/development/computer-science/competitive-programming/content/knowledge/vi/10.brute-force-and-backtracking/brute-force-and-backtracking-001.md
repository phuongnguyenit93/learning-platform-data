# Liệt kê tập con, hoán vị, tổ hợp và cấu hình hợp lệ

Vét cạn bắt đầu bằng một câu hỏi rất cụ thể: **một ứng viên đáp án được biểu diễn như thế nào và có thể liệt kê mọi ứng viên đúng một lần hay không?** Tập con, hoán vị và tổ hợp có không gian lựa chọn khác nhau; chọn sai đối tượng có thể làm đếm trùng, bỏ sót hoặc tạo số trường hợp lớn hơn cần thiết.

Quay lui tổ chức việc liệt kê thành những quyết định từng bước. Mỗi nhánh tạo một phần cấu hình, cập nhật trạng thái và quay lại để thử lựa chọn khác. Khi điều kiện hợp lệ đã được hiểu rõ, có thể tránh mở rộng một nhánh chắc chắn không tạo được đáp án.

Bài học dùng C++17 để trình bày các mẫu cơ bản, chứng minh phạm vi liệt kê và ước lượng số trường hợp. Ví dụ cuối chọn đúng k vị trí không kề nhau, giúp nối cách biểu diễn cấu hình với ràng buộc, kiểu số, kiểm thử và đầu ra của lời giải.

## 1. Chọn đúng đối tượng trước khi viết vòng lặp

### 1.1. Bốn dạng cần phân biệt

| Dạng | Một ứng viên là gì? | Thứ tự có ý nghĩa? | Số ứng viên cơ bản |
|---|---|---|---|
| Tập con của n vị trí | Chọn hoặc không chọn từng vị trí | Không xét thứ tự chọn | `2ⁿ` |
| Hoán vị n đối tượng phân biệt | Một thứ tự dùng đủ n đối tượng, mỗi đối tượng một lần | Có | `n!` |
| Tổ hợp k trong n vị trí | Một tập có đúng k vị trí | Không | `C(n,k)` |
| Cấu hình có ràng buộc | Một cách gán hoặc chọn đáp ứng điều kiện riêng | Theo mô hình | Phải phân tích theo bài |

Với các phần tử A, B, C:

- Tập con `{A,C}` không khác `{C,A}`.
- Hai thứ tự `(A,C,B)` và `(C,A,B)` là hai hoán vị khác nhau.
- Tổ hợp hai phần tử gồm `{A,B}`, `{A,C}`, `{B,C}`.
- Nếu cấm chọn hai vị trí kề nhau trong thứ tự A–B–C, tổ hợp hai vị trí hợp lệ chỉ còn `{A,C}`.

Không liệt kê mọi thứ tự chọn k phần tử rồi chia kết quả cho `k!` một cách tùy ý. Một cách biểu diễn không trùng ngay từ đầu thường đơn giản hơn, và các phần tử trùng hoặc điều kiện theo thứ tự có thể làm phép chia ấy sai.

### 1.2. Vị trí và giá trị là hai cách phân biệt khác nhau

Dãy `[2,2,5]` có ba vị trí nhưng chỉ hai giá trị phân biệt. Hai tập vị trí `{1}` và `{2}` khác nhau, dù cùng cho tổng 2.

Nếu đề đếm cách theo vị trí, phải giữ cả hai. Nếu đề chỉ đếm các dãy giá trị khác nhau sau hoán vị, những lần xuất hiện trùng có thể được xem tương đương theo một quy tắc khác.

Trước khi khử trùng, ghi rõ đề phân biệt các cấu hình bằng điều gì. Dùng set để gộp mà chưa có căn cứ có thể làm mất những phương án cần đếm.

### 1.3. Đối tượng rỗng và kích thước không khả thi

Về mặt liệt kê tổ hợp, có một tập con rỗng và một tổ hợp chọn 0 phần tử. Một dãy rỗng cũng có một cách sắp xếp rỗng theo quy ước tổ hợp thông thường.

Bài cụ thể có thể cấm đối tượng rỗng. Khi đó hãy lọc nó hoặc đặt miền của bộ sinh theo đúng đề, không thay đổi các công thức mà không nói rõ.

Nếu k>n, không có tổ hợp k vị trí. Nếu có thêm ràng buộc, ngay cả k≤n vẫn có thể không có cấu hình hợp lệ. Đầu ra khi không có phương án phải đến từ hợp đồng của bài.

## 2. Ước lượng không gian trước khi liệt kê

### 2.1. Kích thước tăng rất nhanh

| n | `2ⁿ` tập con | `n!` hoán vị |
|---:|---:|---:|
| 10 | 1.024 | 3.628.800 |
| 15 | 32.768 | 1.307.674.368.000 |
| 20 | 1.048.576 | Lớn hơn `2×10¹⁸` |
| 25 | 33.554.432 | Rất lớn đối với liệt kê đầy đủ |

Các số là số ứng viên, chưa gồm công việc tính tổng, kiểm tra, sao chép hoặc in từng ứng viên. Một triệu tập con với xử lý hằng khác với một triệu tập con mà mỗi lần phải duyệt cả dãy dài n.

Không có một ngưỡng n dùng chung cho mọi máy và giới hạn thời gian. Dùng số lượng ứng viên, chi phí mỗi ứng viên và môi trường để đánh giá.

### 2.2. Tính cả độ dài đầu ra

Nếu phải in mọi hoán vị dài n, riêng đầu ra đã có n phần tử cho mỗi trong n! hoán vị. Không thể kỳ vọng tổng thời gian nhỏ hơn quy mô dữ liệu cần xuất.

Nếu chỉ cần đếm hoặc tìm giá trị tốt nhất, đừng lưu tất cả cấu hình nếu không có bước sau cần tới chúng. Có thể xử lý một cấu hình rồi tiếp tục, giữ bộ nhớ theo đường đi hiện tại.

Một công cụ kiểm tra có thể liệt kê nhiều hơn lời giải chính ở dữ liệu nhỏ. Nhưng khi n lớn, đổi cách ghi mã không làm biến mất số ứng viên bản chất.

## 3. Liệt kê tập con bằng mặt nạ bit

### 3.1. Biểu diễn quyết định chọn hoặc bỏ

Gán bit i cho vị trí i, dùng chỉ số nội bộ từ 0. Bit bằng 1 nghĩa là chọn vị trí ấy. Một mặt nạ có n bit biểu diễn đúng một tập con.

Với n=3:

| Mặt nạ viết bằng ba bit | Vị trí được chọn theo chỉ số từ 1 |
|---|---|
| `000` | Rỗng |
| `001` | `{1}` |
| `010` | `{2}` |
| `011` | `{1,2}` |
| `100` | `{3}` |
| `101` | `{1,3}` |
| `110` | `{2,3}` |
| `111` | `{1,2,3}` |

Mỗi tập vị trí xác định duy nhất n quyết định bit. Ngược lại, mỗi mặt nạ xác định duy nhất một tập. Duyệt mọi mặt nạ vì vậy đầy đủ và không trùng theo vị trí.

### 3.2. Mẫu C++17 tính tổng từng tập con

Đoạn sau minh họa trường hợp n≤20 và tổng các giá trị được bảo đảm vừa long long:

```cpp
// values đã chứa n phần tử; 0 <= n <= 20.
const unsigned long long limit = 1ULL << n;

for (unsigned long long mask = 0; mask < limit; ++mask) {
    long long sum = 0;
    for (int index = 0; index < n; ++index) {
        if ((mask >> index) & 1ULL) {
            sum += values[index];
        }
    }
    // Xử lý tập con đang có tổng sum.
}
```

Đây là một mảnh liệt kê, chưa phải chương trình nộp có đầu vào và đầu ra. mask=0 là tập rỗng. Nếu đề cấm rỗng, bắt đầu từ mask=1 hoặc loại nó có chủ đích.

`1ULL` cho toán hạng không dấu đủ rộng trong phạm vi n đã nêu. Không viết `1 << n` rồi mặc định kết quả luôn đủ rộng. Số vị trí dịch phải hợp lệ với độ rộng kiểu; một phép dịch hợp lệ cũng chưa chứng minh có thời gian duyệt hết mọi mặt nạ.

Cách tính lại tổng có thời gian `O(n2ⁿ)` và bộ nhớ phụ O(1) ngoài dữ liệu nếu không lưu tập hiện tại. Có thể cải thiện cách cập nhật tổng ở bài phù hợp, nhưng trước hết phải có một mẫu đúng và hiểu chi phí nó thực hiện.

## 4. Liệt kê tập con bằng quay lui

### 4.1. Mỗi mức quyết định cho một vị trí

Ở vị trí index, có hai lựa chọn:

```text
Không chọn index.
Chọn index.
```

Khi index=n, đã quyết định đủ n vị trí. Cấu hình hiện tại là một tập con hoàn chỉnh.

```cpp
#include <vector>
using namespace std;

void enumerateSubsets(int index, int n, vector<int>& chosen) {
    if (index == n) {
        // Xử lý chosen; các phần tử là chỉ số từ 0.
        return;
    }

    enumerateSubsets(index + 1, n, chosen);

    chosen.push_back(index);
    enumerateSubsets(index + 1, n, chosen);
    chosen.pop_back();
}
```

Lời gọi ban đầu dùng index=0 và chosen rỗng. Thứ tự trong chosen tăng dần vì các vị trí được xét tăng dần; nó là một biểu diễn chuẩn của tập, không tạo các thứ tự khác nhau của cùng tập.

### 4.2. Vì sao phải hoàn tác?

Trước lời gọi tại một mức, chosen phải mô tả đúng các vị trí đã chọn trong phần trước index. Sau khi nhánh chọn quay về, `pop_back` khôi phục trạng thái trước nhánh.

Nếu quên hoàn tác, nhánh sau có thể mang thêm phần tử của nhánh trước. Nếu dùng trạng thái bằng giá trị riêng như tổng hiện tại, có thể truyền tổng mới vào lời gọi để không cần phép trừ khôi phục cho biến đó.

Không xem mọi biến trong quay lui đều phải là toàn cục. Có thể dùng tham số, biến cục bộ hoặc cấu trúc sở hữu rõ ràng; điều quan trọng là mỗi nhánh nhận đúng trạng thái và không vô tình sửa nhánh khác.

### 4.3. Độ phức tạp phải gồm việc xử lý lá

Cây quyết định đầy đủ có `2ⁿ` lá và `2^(n+1)−1` nút. Nếu mỗi nút chỉ làm công việc hằng và mỗi lá chỉ cập nhật một giá trị hằng, thời gian là O(2ⁿ).

Nếu tại mỗi lá bạn chép hoặc in cả tập, cần cộng chi phí theo số phần tử của tập. Một cận thường dùng là O(n2ⁿ).

Đường đệ quy sâu n và chosen chứa nhiều nhất n vị trí, nên bộ nhớ phụ O(n) nếu không lưu toàn bộ kết quả.

## 5. Liệt kê tổ hợp bằng chỉ số tăng dần

### 5.1. Tránh tạo hoán vị của cùng tập

Muốn chọn đúng k trong n vị trí, luôn chọn vị trí tiếp theo lớn hơn vị trí vừa chọn. Khi đó mỗi tập k vị trí có đúng một biểu diễn tăng dần.

Nếu chosen đang có r vị trí và vị trí tiếp theo là value, cần còn đủ chỗ để lấy `k−r` vị trí tính cả value. Điều này cho phép dừng vòng ở một cận phù hợp, thay vì đi vào nhánh chắc chắn thiếu phần tử.

### 5.2. Mẫu C++17

Đoạn sau dùng vị trí từ 1 đến n và giả sử `0≤k≤n`:

```cpp
#include <vector>
using namespace std;

void enumerateCombinations(int start, int n, int k,
                           vector<int>& chosen) {
    int remaining = k - static_cast<int>(chosen.size());
    if (remaining == 0) {
        // Xử lý một tổ hợp đủ k vị trí.
        return;
    }

    const int lastChoice = n - remaining + 1;
    for (int value = start; value <= lastChoice; ++value) {
        chosen.push_back(value);
        enumerateCombinations(value + 1, n, k, chosen);
        chosen.pop_back();
    }
}
```

Gọi với start=1 và chosen rỗng. Khi k=0, hàm xử lý một tổ hợp rỗng ngay tại đầu. Nếu bài cấm k=0, không tự dùng ca đó để bác bỏ lời giải chỉ cam kết k≥1.

Điều kiện `value≤n−remaining+1` có nghĩa từ value tới n còn ít nhất remaining vị trí. Nếu start đã vượt cận, vòng không chạy và nhánh không có tổ hợp hoàn chỉnh.

### 5.3. Đầy đủ và không trùng

Mọi tổ hợp có thể viết duy nhất dưới dạng `p₁<p₂<...<p_k`. Ở mức đầu, vòng thử p₁; ở mức sau, start=p₁+1 nên có thể thử p₂; tiếp tục như vậy tới p_k. Cận đủ phần tử không loại tổ hợp hợp lệ nào, vì chính các phần tử còn lại của tổ hợp là bằng chứng còn đủ chỗ.

Hai đường khác nhau phải chọn khác ít nhất một vị trí ở một mức, nên tạo hai dãy chỉ số tăng khác nhau và hai tập khác nhau. Không cần sinh trùng rồi dùng set để xóa.

Có `C(n,k)` kết quả. Nếu chép hoặc in đầy đủ mỗi tổ hợp, phần công việc xuất theo độ dài là `Θ(kC(n,k))` khi k dương. Còn phải tính công việc trên các nút trung gian của cách cài; không nhầm số lá với mọi chi phí chương trình.

Bộ nhớ theo đường hiện tại O(k), không tính dữ liệu gốc và các kết quả nếu bạn chủ động giữ lại.

## 6. Liệt kê hoán vị

### 6.1. Đối tượng phân biệt theo chỉ số

Để liệt kê mọi thứ tự của n vị trí, giữ một dãy hiện tại và cờ đã dùng cho từng vị trí. Ở mỗi mức, thử mọi vị trí chưa dùng.

```cpp
#include <vector>
using namespace std;

void enumeratePermutations(int n, vector<int>& order,
                           vector<unsigned char>& used) {
    if (static_cast<int>(order.size()) == n) {
        // Xử lý một hoán vị của các chỉ số 0..n-1.
        return;
    }

    for (int index = 0; index < n; ++index) {
        if (used[index]) {
            continue;
        }
        used[index] = 1;
        order.push_back(index);
        enumeratePermutations(n, order, used);
        order.pop_back();
        used[index] = 0;
    }
}
```

Lời gọi ban đầu dùng order rỗng và used có n ô bằng 0. Hai phần hoàn tác khôi phục cả danh sách thứ tự lẫn cờ sử dụng.

Mỗi hoán vị của chỉ số được tạo đúng một lần: tại mỗi mức, vị trí tiếp theo đã được xác định trong hoán vị mục tiêu và được thử nếu chưa dùng. Không có đường khác tạo cùng dãy lựa chọn.

Nếu values có hai phần tử bằng nhau, hoán vị chỉ số vẫn xem chúng là hai đối tượng khác. Dùng cách này để in dãy giá trị có thể cho các dòng giống nhau; đúng hay sai phụ thuộc đề đang phân biệt vị trí hay giá trị.

### 6.2. next_permutation cho thứ tự giá trị

Nếu cần mọi hoán vị khác nhau của một dãy giá trị theo thứ tự từ điển, có thể sắp xếp rồi dùng:

```cpp
sort(values.begin(), values.end());
do {
    // Xử lý values hiện tại.
} while (next_permutation(values.begin(), values.end()));
```

Cần thư viện `<algorithm>`. Bắt đầu từ dãy đã sắp tăng để đi qua mọi hoán vị giá trị khác nhau. Nếu bắt đầu giữa thứ tự từ điển, một vòng như trên chỉ đi từ trạng thái hiện tại tới hoán vị cuối trước khi dừng, không tự xử lý phần đã bỏ qua ở đầu.

Với `[1,1,2]`, các dãy giá trị khác nhau là:

```text
1 1 2
1 2 1
2 1 1
```

Có ba dãy, không phải sáu. Hai số 1 bằng nhau không tạo hai dãy giá trị khác nhau khi đổi vị trí cho nhau.

### 6.3. Đếm và chi phí

Với n đối tượng phân biệt, có n! hoán vị. Nếu giá trị có các nhóm trùng kích thước `c₁,c₂,...`, số hoán vị giá trị khác nhau là:

```text
n! / (c₁! c₂! ...).
```

Công thức thuộc một mô hình cụ thể về các phần tử tương đương. Không áp vào một bài còn phân biệt danh tính của những phần tử bằng giá trị.

Một lần next_permutation có thể tốn O(n), nên với P dãy khác nhau, cận liệt kê thường dùng là O(nP). Nếu in cả n phần tử mỗi dãy, độ dài output cũng có quy mô ấy.

Bộ nhớ phụ phụ thuộc cách xử lý kết quả; không cần lưu mọi hoán vị nếu chỉ tính một giá trị tốt nhất hoặc đếm trong một bài phù hợp.

## 7. Từ mọi ứng viên tới cấu hình hợp lệ

### 7.1. Hai cách tổ chức

Có thể:

1. Sinh toàn bộ ứng viên rồi kiểm tra ở cuối.
2. Duy trì điều kiện trong quá trình sinh và không mở rộng phần cấu hình đã chắc chắn không hợp lệ.

Cách đầu thường dễ viết làm lời giải đối chứng. Cách sau có thể giảm nhiều công việc nếu điều kiện cho phép kiểm tra sớm.

Ví dụ, khi chọn vị trí không kề nhau, vừa chọn i thì biết không được chọn i+1. Không cần chờ chọn đủ k rồi mới phát hiện hai vị trí kề nhau.

Tuy nhiên, chỉ loại một nhánh khi **không một cách hoàn thiện nào của nó** có thể tạo đáp án cần giữ. Một phần tổng hiện tại chưa đủ tốt không tự chứng minh phần tiếp theo không thể cải thiện nó.

### 7.2. Tính hợp lệ khác với tính tối ưu

Một bộ sinh có thể tạo đúng các cấu hình thỏa ràng buộc nhưng cập nhật đáp án sai, chẳng hạn khởi tạo giá trị tốt nhất bằng 0 khi mọi cấu hình hợp lệ đều có tổng âm.

Một bộ sinh có thể tìm được phương án hợp lệ đầu tiên nhưng bài yêu cầu phương án tốt nhất. Dừng ở lá đầu chỉ đúng nếu mục tiêu là tồn tại hoặc có một chứng minh thứ tự đặc biệt cho tối ưu.

Mỗi bài cần chốt rõ đếm, tồn tại, tối ưu hay in toàn bộ. Cách dừng, kiểu kết quả và dữ liệu phải giữ đều phụ thuộc mục tiêu ấy.

## 8. Ví dụ hoàn chỉnh: chọn đúng k vị trí không kề nhau

### 8.1. Đề bài

Cho n giá trị nguyên. Chọn đúng k vị trí sao cho không có hai vị trí được chọn kề nhau trong dãy. Hãy in tổng giá trị lớn nhất. Nếu không có cách chọn, in `IMPOSSIBLE`.

Dữ kiện minh họa:

```text
1 ≤ n ≤ 25
0 ≤ k ≤ n
−10⁹ ≤ a[i] ≤ 10⁹
Có đúng một bộ dữ liệu.
```

Nếu k=0, tập rỗng là một cấu hình hợp lệ duy nhất và có tổng 0. Nếu k>0, phải chọn đủ k vị trí, kể cả khi các giá trị âm.

Đầu vào gồm n, k rồi n số. Đầu ra chỉ là giá trị tổng hoặc chuỗi đánh dấu theo trên, không cần in vị trí.

Ví dụ:

```text
Input
5 2
5 -2 4 8 1

Output
13
```

Chọn vị trí 1 và 4, tổng `5+8=13`. Chọn 3 và 4 không hợp lệ vì hai vị trí kề nhau.

### 8.2. Trạng thái quay lui

Dùng:

```text
index  : vị trí tiếp theo được phép xem xét, chỉ số từ 0
chosen : số vị trí đã chọn
sum    : tổng của chúng.
```

Hai nhánh:

- Bỏ index: chuyển sang index+1.
- Chọn index: tăng chosen, cộng a[index], chuyển sang index+2 để bỏ qua vị trí kề bên.

Nếu chosen=k, đã có một cấu hình đủ phần tử; các vị trí còn lại đều bị bỏ và không cần mở thêm nhánh. Nếu hết dãy mà chưa đủ k, nhánh không có cấu hình hợp lệ.

### 8.3. Cắt nhánh thiếu số lượng có căn cứ

Từ index tới n−1 có `remaining=n−index` vị trí liên tiếp. Nhiều nhất có thể chọn các vị trí xen kẽ, tức:

```text
ceil(remaining/2) = (remaining+1)/2
```

với phép chia nguyên không âm.

Nếu chosen cộng khả năng tối đa này vẫn nhỏ hơn k, không thể hoàn thiện. Bỏ nhánh là an toàn vì giới hạn đếm vị trí đã thấp hơn số cần chọn.

Không cắt chỉ vì sum hiện tại nhỏ hơn best. Một nhánh đang thấp có thể thêm các giá trị lớn phía sau; cũng có trường hợp bắt buộc lấy đủ k với giá trị âm. Cần một cận trên đúng riêng nếu muốn thêm điều kiện tối ưu như vậy.

## 9. Cài đặt C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

void search(int index, int chosen, long long sum,
            const vector<long long>& values, int required,
            bool& hasAnswer, long long& bestSum) {
    const int n = static_cast<int>(values.size());

    if (chosen == required) {
        if (!hasAnswer || sum > bestSum) {
            bestSum = sum;
            hasAnswer = true;
        }
        return;
    }
    if (index >= n) {
        return;
    }

    int maximumAdditional = (n - index + 1) / 2;
    if (chosen + maximumAdditional < required) {
        return;
    }

    // Không chọn vị trí hiện tại.
    search(index + 1, chosen, sum, values, required,
           hasAnswer, bestSum);

    // Chọn hiện tại; vị trí kế bên không được chọn.
    search(index + 2, chosen + 1, sum + values[index],
           values, required, hasAnswer, bestSum);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    if (k > (n + 1) / 2) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    bool hasAnswer = false;
    long long bestSum = 0;
    search(0, 0, 0, values, k, hasAnswer, bestSum);

    if (hasAnswer) {
        cout << bestSum << '\n';
    } else {
        cout << "IMPOSSIBLE\n";
    }
    return 0;
}
```

### 9.1. Miền số và trạng thái chưa có đáp án

Tổng có độ lớn không vượt `25×10⁹`, vừa số nguyên có dấu 64 bit thông dụng nhưng có thể vượt int 32 bit. sum, bestSum và các giá trị được lưu long long.

bestSum khởi tạo bằng 0 không có nghĩa luôn cho phép đáp án 0. Cờ hasAnswer cho biết đã có cấu hình thật hay chưa; cấu hình đầu tiên có tổng âm vẫn cập nhật được.

Khi k=0, lời gọi đầu thỏa chosen=required, tạo đáp án 0 đúng hợp đồng. Khi index có thể vượt n do bước +2, hàm kiểm tra trước khi đọc values[index].

sum và chosen được truyền theo giá trị, nên mỗi nhánh có giá trị riêng. Không cần cộng rồi trừ hoàn tác hai biến ấy. values truyền qua tham chiếu hằng, không sao chép cả dãy ở mỗi nút.

### 9.2. Chứng minh cấu hình hợp lệ

Mỗi lần chọn một vị trí, nhánh kế tiếp bắt đầu từ vị trí cách ít nhất 2. Do đó mọi vị trí đã chọn tăng dần và không kề nhau. Chỉ ghi nhận khi đã chọn đúng k vị trí.

Không vị trí nào bị chọn lại vì index luôn tăng. Mỗi cấu hình ghi nhận vì vậy hợp lệ theo bài.

### 9.3. Chứng minh đầy đủ và không trùng

Xét một tập k vị trí hợp lệ bất kỳ. Tại mỗi vị trí đang xét:

- Nếu không thuộc tập, đi theo nhánh bỏ.
- Nếu thuộc tập, đi theo nhánh chọn; vị trí kế bên không thuộc tập do điều kiện không kề nhau, nên bước +2 không bỏ mất lựa chọn cần có.

Nhánh thiếu số lượng không thể loại tập này: phần vị trí còn lại của chính tập chứng tỏ còn đủ khả năng chọn tới k. Vì thế có một đường đi tạo tập mục tiêu.

Mỗi quyết định chọn hoặc bỏ tại vị trí đầu tiên mà hai đường khác nhau làm chúng tạo các tập khác nhau. Thứ tự tăng cũng không sinh thêm hoán vị của cùng tập. Mọi cấu hình hợp lệ được xét đúng một lần.

Cập nhật max trên toàn bộ cấu hình ấy cho tổng tối ưu. Cờ hasAnswer phân biệt miền nghiệm rỗng với một tổng âm hoặc bằng 0.

### 9.4. Tài nguyên

Một cận trên đơn giản là O(2ⁿ) thời gian khi mỗi nút làm công việc hằng: số nhánh và ràng buộc có thể làm công việc thực tế ít hơn cây chọn/bỏ đầy đủ. Ngăn xếp đệ quy sâu O(n), dữ liệu đầu vào O(n).

Có thể phân tích số tập hợp lệ chặt hơn bằng cấu trúc không kề nhau, nhưng không nên dựa vào một cảm giác rằng cắt nhánh “thường rất nhanh”. Với giới hạn lớn hơn nhiều, cần đánh giá lại hoặc chọn thuật toán khác, chẳng hạn quy hoạch động khi mô hình cho phép.

Nếu thêm việc lưu hoặc in mọi tập ở mỗi lá, phải tính lại chi phí đó. Bản hiện tại chỉ giữ một tổng tốt nhất, không lưu toàn bộ cấu hình.

## 10. Kiểm thử tính đầy đủ và trạng thái quay lui

Các ca độc lập cho ví dụ cuối:

| Dãy | k | Đáp án | Điều cần kiểm tra |
|---|---:|---|---|
| `[7]` | 0 | 0 | Tập rỗng được phép đúng khi k=0 |
| `[-7]` | 1 | −7 | Không dùng 0 thay cấu hình âm |
| `[1,2]` | 2 | `IMPOSSIBLE` | Không đủ vị trí không kề nhau |
| `[5,-2,4,8,1]` | 2 | 13 | Nhánh tối ưu không theo giá trị tăng |
| `[-5,-2,-3]` | 2 | −8 | Bắt buộc chọn vị trí 1 và 3 |
| `[4,4,4]` | 1 | 4 | Các vị trí trùng giá trị vẫn là ứng viên riêng |
| `[1000000000,0,1000000000,0,1000000000]` | 3 | 3000000000 | Tổng vượt 32 bit |

Với n nhỏ, có thể dùng mọi mặt nạ làm đối chứng:

1. Chỉ giữ mask có đúng k bit 1.
2. Loại mask có hai bit 1 kề nhau, chẳng hạn kiểm tra quan hệ của mask với mask dịch một bit.
3. Tính tổng các vị trí còn lại và lấy tốt nhất.

Bản đối chứng nên được xác nhận bằng vài ca tay trước khi dùng cho nhiều dữ liệu. Nếu hai bên lệch, lưu chính đầu vào rồi thu nhỏ; không kết luận ngay bên quay lui sai chỉ vì bên kia tên là reference.

Đối với các bộ sinh cơ bản, có thể kiểm tra số lượng và tính duy nhất trên n nhỏ:

- Tập con của 3 vị trí có 8 kết quả, gồm tập rỗng.
- Tổ hợp chọn 2 trong 4 có 6 kết quả.
- Hoán vị 3 chỉ số phân biệt có 6 kết quả.
- Hoán vị giá trị của `[1,1,2]` có 3 kết quả khác nhau.

Các mã và số lượng trong bài là hướng dẫn cùng tính toán lý thuyết, chưa phải báo cáo đã chạy hay nhận verdict của một hệ thống chấm.

## 11. Những lỗi thường gặp khi liệt kê

| Lỗi | Biểu hiện hoặc cách kiểm tra |
|---|---|
| Không xác định phân biệt theo vị trí hay giá trị | Phần tử trùng bị gộp sai hoặc xuất trùng ngoài yêu cầu |
| Quên hoàn tác sau nhánh | chosen hoặc used còn dữ liệu của nhánh trước |
| Liệt kê thứ tự khi chỉ cần tập | Mỗi tập k phần tử bị tạo nhiều lần |
| Cắt theo tổng không có chứng minh | Bỏ mất nhánh có thể cải thiện về sau |
| Khởi tạo đáp án tối ưu bằng 0 tùy ý | Sai khi mọi cấu hình hợp lệ có tổng âm |
| Dịch bit sai kiểu hoặc quá độ rộng | Biểu diễn không hợp lệ trước khi bắt đầu duyệt |
| Chỉ đếm lá, bỏ chi phí kiểm tra và in | Ước lượng thời gian thấp hơn thực tế |
| Giữ mọi cấu hình không cần thiết | Bộ nhớ tăng theo số kết quả thay vì độ sâu |
| Dừng ở phương án đầu khi cần tối ưu | Chỉ có tính hợp lệ, chưa đạt mục tiêu |

Một chương trình chạy đúng trên một ca không có trùng chưa xác nhận phần xử lý bằng nhau. Một ca có ít nhánh cũng chưa kiểm tra thời gian xấu nhất. Thiết kế kiểm thử theo điểm quyết định của từng bộ sinh.

## 12. Bài tập tự đối chiếu

1. Tập con của `[2,2]` theo vị trí có bao nhiêu cấu hình? Các tập có tổng 2 là những tập nào?
2. Vì sao chọn k vị trí theo thứ tự tăng không tạo mọi hoán vị của cùng tập?
3. Khi dùng next_permutation để liệt kê đầy đủ theo giá trị, vì sao cần bắt đầu từ dãy đã sắp tăng?
4. Nếu cần in mọi tập con, tại sao chỉ nói O(2ⁿ) mà không xét độ dài in có thể thiếu?
5. Trong bài không kề nhau, vì sao nhánh chọn chuyển index+2 nhưng nhánh bỏ chỉ chuyển index+1?
6. Vì sao không thể cắt nhánh chỉ vì sum hiện tại nhỏ hơn bestSum?
7. Vai trò hasAnswer khác với bestSum trong trường hợp toàn số âm là gì?
8. Nếu đổi n từ 25 thành 200000, giữ nguyên mã quay lui có còn là một kế hoạch tài nguyên phù hợp không?

### Gợi ý đối chiếu

1. Có 4 tập vị trí: rỗng, `{1}`, `{2}`, `{1,2}`. Hai tập đơn đều có tổng 2 và là hai lựa chọn khác nhau theo vị trí.
2. Mỗi tập có một cách viết tăng duy nhất, nên không có nhánh chọn cùng các vị trí theo thứ tự khác.
3. Vòng đi tới các hoán vị kế tiếp; bắt đầu ở giữa bỏ qua phần đứng trước trong thứ tự từ điển.
4. Mỗi kết quả có thể cần in nhiều phần tử, tạo thêm công việc theo tổng độ dài output.
5. Chọn hiện tại cấm vị trí bên cạnh; bỏ hiện tại không cấm vị trí tiếp theo.
6. Phần còn lại có thể thêm các giá trị lớn; cần một cận trên đúng cho mọi hoàn thiện nếu muốn loại theo tối ưu.
7. Nó xác nhận có cấu hình thật, nên cấu hình đầu có tổng âm vẫn được ghi nhận thay vì bị 0 che mất.
8. Không. Không gian mũ và độ sâu gọi phải được xem lại; cần khai thác cấu trúc hoặc thuật toán khác theo ràng buộc mới.

Bắt đầu bằng đối tượng được liệt kê và cách phân biệt hai cấu hình, rồi chứng minh đầy đủ, không trùng và hợp lệ. Từ số ứng viên cùng công việc mỗi ứng viên, hãy đánh giá tài nguyên trước khi cài đặt thêm tối ưu hoặc cắt nhánh. Đó là nền tảng để vét cạn và quay lui trở thành những lời giải có thể kiểm chứng.