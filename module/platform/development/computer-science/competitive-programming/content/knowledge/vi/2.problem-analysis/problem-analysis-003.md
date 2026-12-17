# Phân biệt điều được bảo đảm với điều cần tự kiểm tra

Trong lập trình thi đấu, đề bài quy định một tập các đầu vào hợp lệ. Những điều được đề bảo đảm có thể được dùng làm tiền đề để thiết kế thuật toán; bạn thường không phải viết lại một bộ kiểm tra toàn bộ dữ liệu đầu vào. Tuy nhiên, đầu vào hợp lệ không bảo đảm thuật toán bạn chọn đúng, các phép tính không tràn số hay mọi vị trí truy cập trong mã đều hợp lệ.

Kỹ năng cần luyện là đặt từng nhận định vào đúng vai trò: đâu là dữ kiện được cho, đâu là hệ quả cần chứng minh, đâu là điều kiện phải kiểm tra trong quá trình giải, và đâu là giả định chưa có căn cứ. Sự phân biệt này giúp bạn vừa tránh thêm việc không cần thiết, vừa không bỏ sót những bước quyết định tính đúng của lời giải.

## 1. Bốn loại nhận định khi đọc đề

Có thể phân loại các nhận định theo bảng sau:

| Loại nhận định | Nguồn căn cứ | Cách xử lý |
| --- | --- | --- |
| Bảo đảm trực tiếp | Được viết rõ trong đặc tả | Dùng làm tiền đề cho mọi đầu vào hợp lệ |
| Hệ quả suy ra | Có lập luận từ các bảo đảm | Chứng minh hoặc giải thích trước khi dùng |
| Điều kiện cần kiểm tra | Phụ thuộc dữ liệu hoặc trạng thái đang xử lý | Tính toán, so sánh hoặc kiểm tra trong thuật toán |
| Giả định chưa có căn cứ | Chỉ thấy trong mẫu, từ trực giác hoặc từ bài tương tự | Không dùng như sự thật; tìm chứng minh hoặc làm rõ đề |

Ví dụ, đề cho dãy **đã sắp xếp không giảm**:

- `a[i] ≤ a[i + 1]` là bảo đảm trực tiếp.
- Mọi phần tử trước vị trí `i` không lớn hơn `a[i]` là một hệ quả.
- Giá trị tại vị trí tìm được có bằng số cần tìm hay không vẫn có thể phải kiểm tra.
- “Các phần tử đôi một khác nhau” là một giả định không hợp lệ nếu đề chỉ nói không giảm.

Một nhận định không trở thành bảo đảm chỉ vì nó có vẻ thường gặp. “Mạng đường” chưa chắc là đồ thị liên thông; “giá trị” chưa chắc dương; “tìm một phương án” chưa chắc có nghiệm; “có nghiệm” chưa chắc nghiệm là duy nhất.

## 2. Đầu vào hợp lệ không có nghĩa đáp án luôn tồn tại

Hợp lệ về đầu vào và tồn tại lời giải là hai điều khác nhau.

Giả sử đề cho một dãy số và một giá trị `x`, yêu cầu in chỉ số của `x` nếu xuất hiện, ngược lại in `-1`. Một đầu vào không chứa `x` vẫn hoàn toàn hợp lệ. Không tìm được phần tử là một nhánh kết quả bình thường, không phải dữ liệu sai.

Ngược lại, nếu đề ghi rõ “bảo đảm `x` xuất hiện ít nhất một lần”, bạn có thể dựa vào sự tồn tại đó. Nhưng vẫn phải xác định đề cần chỉ số đầu tiên, chỉ số cuối cùng hay bất kỳ chỉ số nào, và chỉ số được đánh từ `0` hay `1`.

| Phát biểu | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Bảo đảm có ít nhất một đáp án | Không cần xử lý đầu vào vô nghiệm nếu đặc tả chỉ gồm trường hợp có nghiệm | Đáp án duy nhất hoặc mọi cách chọn đều tối ưu |
| Có thể có nhiều đáp án, in bất kỳ | Chỉ cần tạo một đáp án thỏa điều kiện | Có thể in một ứng viên chưa kiểm tra tính hợp lệ |
| In `-1` nếu không tồn tại | Vô nghiệm là một trường hợp cần xử lý | Dữ liệu vô nghiệm bị loại khỏi hệ thống chấm |
| Dãy đã sắp xếp | Có thể khai thác thứ tự đã cho | Từng giá trị đều chỉ xuất hiện một lần |
| Đồ thị có đường đi từ `s` đến `t` | Hai đỉnh đó có quan hệ tới được theo loại đồ thị | Có đường đi trực tiếp, đường đi duy nhất hoặc mọi đỉnh đều liên thông |

Khi bài yêu cầu tối ưu, cần phân biệt thêm tồn tại một phương án hợp lệ với tồn tại giá trị tối ưu hữu hạn. Chẳng hạn, trong một bài đường đi có trọng số, sự tồn tại một đường đi chưa tự giải quyết các vấn đề liên quan đến chu trình âm nếu chúng được phép và có thể ảnh hưởng mục tiêu. Phải đọc đúng định nghĩa của bài.

## 3. Không suy bảo đảm từ ví dụ mẫu

Ví dụ mẫu minh họa định dạng và một vài hành vi. Nó không mô tả toàn bộ tập dữ liệu hợp lệ.

Từ một mẫu có dãy tăng, bạn không thể kết luận dãy luôn tăng. Từ một đồ thị mẫu không có cạnh song song, bạn không thể kết luận mọi đồ thị đều như vậy. Từ một đáp án mẫu ngắn, bạn cũng không thể suy ra đáp án luôn nằm trong kiểu số nhỏ.

Một cách tự kiểm tra là hỏi: “Nếu thay dữ liệu mẫu bằng một đầu vào khác vẫn thỏa mọi dòng ràng buộc, nhận định này còn đúng không?”

Ví dụ, đề chỉ nói `1 ≤ a[i] ≤ 10^9`. Dãy `[7, 7, 7]` hợp lệ nếu không có điều kiện khác. Một thuật toán dùng giả định các giá trị phân biệt cần được sửa, dù tất cả giá trị trong mẫu đều khác nhau.

Nếu lời văn, ràng buộc và mẫu thực sự mâu thuẫn, không nên tự chọn phần thuận tiện cho lời giải. Khi có cơ chế hỏi ban tổ chức hoặc phần làm rõ, dùng nguồn đó. Trong lúc phân tích, ghi riêng điểm chưa rõ và tránh xây dựng toàn bộ thuật toán trên một cách hiểu chưa được xác nhận.

## 4. Những bảo đảm cấu trúc thường bị đọc quá mức

### 4.1. Cây và số cạnh

Với một cây vô hướng hữu hạn không rỗng, các tính chất quen thuộc gồm liên thông, không chu trình và có `n - 1` cạnh. Nếu đề thực sự cho một cây, bạn có thể sử dụng các tính chất đó.

Nhưng chỉ biết đồ thị có `n` đỉnh và `n - 1` cạnh chưa đủ để kết luận là cây. Ví dụ, với bốn đỉnh, ba đỉnh tạo một tam giác và đỉnh còn lại đứng riêng: đồ thị có ba cạnh nhưng vừa có chu trình vừa không liên thông.

Vì vậy:

- Nếu đề bảo đảm đầu vào là cây, thường không cần chạy một bước xác minh đầu vào có phải cây hay không.
- Nếu đề yêu cầu kiểm tra một đồ thị có phải cây, tính liên thông và chu trình lại là đối tượng cần xác định.
- Nếu chỉ có một phần tính chất, cần xem các dữ kiện còn lại có đủ để suy ra kết luận hay không.

Ngay cả trên cây, khi cài duyệt bằng danh sách kề chứa hai chiều, bạn vẫn phải tránh quay ngay về đỉnh cha hoặc dùng cơ chế đánh dấu phù hợp. Bỏ qua bước đó không phải là “tin vào đầu vào”; đó là bỏ mất điều kiện điều khiển của thuật toán duyệt.

### 4.2. Đồ thị liên thông

Liên thông không nói lên trọng số cạnh. Đồ thị liên thông vẫn có thể chứa cạnh có trọng số âm nếu đề cho phép. Bởi vậy, “mọi đỉnh đều tới được” không đủ làm điều kiện áp dụng cho một thuật toán đường đi ngắn nhất cần trọng số không âm.

Tương tự, phải phân biệt liên thông trong đồ thị vô hướng với các khái niệm tới được trong đồ thị có hướng. Không tự chuyển một bảo đảm của bài vô hướng sang bài có hướng mà bỏ qua chiều cạnh.

### 4.3. Đồ thị có hướng không chu trình

Nếu đề bảo đảm đồ thị có hướng không chu trình, bạn có thể dựa vào việc tồn tại một thứ tự topo. Điều đó không có nghĩa thứ tự ấy là duy nhất.

Một thuật toán tạo thứ tự topo vẫn cần cập nhật bậc vào hoặc quản lý trạng thái đúng. Không cần kiểm tra lại bảo đảm không chu trình không đồng nghĩa có thể bỏ những thao tác cốt lõi tạo ra thứ tự hợp lệ.

### 4.4. Dữ liệu không âm và dữ liệu dương

“Không âm” cho phép `0`; “dương” thì không. Khác biệt này có thể ảnh hưởng điều kiện chia, tính đơn điệu nghiêm ngặt, số lượng đáp án và cách xử lý các phần tử trùng nhau về tổng.

Nếu mọi phần tử không âm, tổng của một đoạn không giảm khi mở rộng đoạn về bên phải. Nhưng tổng không nhất thiết tăng: thêm số `0` có thể giữ nguyên tổng. Một lập luận dựa vào việc “mỗi bước tổng tăng hẳn” cần được xem lại.

## 5. Bảo đảm của đề và bất biến của thuật toán

Bảo đảm của đề có trước khi chương trình chạy. Bất biến là điều bạn phải duy trì trong quá trình chạy.

Ví dụ, đề cho các giá trị không âm. Đó là bảo đảm. Nếu thuật toán dùng một cửa sổ `[left, right]`, phát biểu “`sum` bằng tổng các phần tử đang nằm trong cửa sổ” là bất biến cần được cài đặt đúng.

Đề không tự bảo đảm biến `sum` của bạn chính xác. Nó cũng không bảo đảm `left` luôn nằm trong phạm vi chỉ vì dữ liệu đầu vào hợp lệ.

Để kiểm tra một bất biến, xét ba phần:

1. **Khởi tạo:** nó có đúng trước lần lặp đầu tiên không?
2. **Duy trì:** các câu lệnh cập nhật có giữ cho nó đúng không?
3. **Sử dụng:** khi thuật toán kết thúc hoặc tạo đáp án, bất biến cho phép kết luận gì?

Nếu đang cần chứng minh một bước tìm kiếm nhị phân, tính đơn điệu của điều kiện kiểm tra có thể là hệ quả phải chứng minh từ mô hình bài toán. Chỉ riêng việc biến tìm kiếm nằm trong một khoảng số không tạo ra tính đơn điệu.

## 6. Ví dụ xuyên suốt: đoạn dài nhất có tổng không vượt quá giới hạn

### 6.1. Đặc tả bài minh họa

Cho `n` số nguyên `a[0], a[1], ..., a[n - 1]` và số nguyên `S`. Các điều kiện:

- `1 ≤ n ≤ 200000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ S ≤ 10^14`.

Hãy tìm độ dài lớn nhất của một đoạn con liên tiếp có tổng không vượt quá `S`. Nếu không có đoạn không rỗng nào thỏa mãn, in `0`.

Ví dụ:

```text
n = 5, S = 5
a = [2, 1, 3, 0, 2]
Đáp án: 3
```

Đoạn `[3, 0, 2]` có tổng `5` và độ dài `3`. Mọi đoạn dài `4` trong dãy này đều có tổng lớn hơn `5`.

### 6.2. Phân loại các điều kiện

| Nhận định | Vai trò |
| --- | --- |
| Mọi `a[i]` không âm | Bảo đảm trực tiếp của đề |
| Mở rộng đoạn sang phải không làm tổng giảm | Hệ quả từ tính không âm |
| Bỏ phần tử bên trái không làm tổng tăng | Hệ quả từ tính không âm |
| Cửa sổ hiện tại có tổng không vượt quá `S` | Điều kiện thuật toán phải thiết lập trước khi cập nhật đáp án |
| `sum` bằng tổng của cửa sổ hiện tại | Bất biến của cài đặt |
| Các phần tử đã được sắp xếp | Không được bảo đảm và không cần giả định |
| Luôn có một phần tử không lớn hơn `S` | Không được bảo đảm; vì vậy có thể phải trả `0` |

Không cần viết vòng lặp kiểm tra từng `a[i]` có không âm trong bài thi thông thường khi hệ thống cam kết cấp đầu vào hợp lệ. Tuy nhiên, vẫn phải kiểm tra tổng của cửa sổ trong khi chạy: đó chính là công việc giải bài.

### 6.3. Ý tưởng hai con trỏ

Mở rộng đầu phải từng bước. Mỗi khi tổng vượt `S`, tăng đầu trái và loại các giá trị tương ứng khỏi tổng cho đến khi cửa sổ hợp lệ trở lại. Sau đó dùng độ dài cửa sổ để cập nhật đáp án.

Tính không âm làm cho việc loại bỏ các đầu trái là an toàn. Nếu đoạn bắt đầu ở một vị trí đã có tổng vượt `S`, kéo đầu phải xa hơn không thể làm tổng của đoạn đó giảm để trở nên hợp lệ. Vì vậy, không cần quay lại các vị trí đầu trái đã loại.

Với mỗi đầu phải, thuật toán giữ đầu trái nhỏ nhất còn có thể tạo đoạn hợp lệ theo quá trình trên. Độ dài thu được là lớn nhất cho đầu phải đó. Lấy lớn nhất trên mọi đầu phải cho đáp án toàn cục.

### 6.4. Cài đặt minh họa bằng C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t limit;
    if (!(std::cin >> n >> limit)) {
        return 0;
    }

    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    int left = 0;
    int best = 0;
    std::int64_t sum = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];

        while (sum > limit) {
            sum -= a[left];
            ++left;
        }

        best = std::max(best, right - left + 1);
    }

    std::cout << best << '\n';
    return 0;
}
```

Định dạng đầu vào của chương trình là `n S`, tiếp theo là `n` giá trị. Nó dựa vào đúng các ràng buộc đã nêu.

Một điểm cần tự giải thích là vòng `while` có thể làm `left` vượt `right` hay không. Có: khi mọi phần tử trong cửa sổ phải bị loại, `left = right + 1`, độ dài là `0`. Lúc đó tổng bằng `0`, và vì `S ≥ 0`, vòng `while` dừng. Chương trình không đọc tiếp `a[left]` sau khi cửa sổ đã rỗng trong tình huống này.

Mỗi đầu phải tăng tối đa `n` lần và đầu trái cũng chỉ tăng tối đa `n` lần. Tổng thời gian là `O(n)`, không phải `O(n²)` chỉ vì có hai vòng lặp lồng nhau. Bộ nhớ lưu dãy là `O(n)`, bộ nhớ phụ ngoài dãy là `O(1)`.

Tổng của toàn dãy không vượt quá `2 × 10^14`, nên kiểu số nguyên 64 bit có dấu đủ cho `sum` trong đặc tả này. Đây là kết luận từ cận dữ liệu, không phải do đầu vào “hợp lệ” tự động ngăn mọi lỗi tràn số trong mã.

### 6.5. Nếu bỏ bảo đảm không âm

Xét bài đã được thay đổi để cho phép số âm:

```text
S = 3
a = [4, -1]
```

Đoạn cả dãy có tổng `3`, độ dài `2`. Thuật toán trên thấy phần tử đầu tiên `4` vượt giới hạn nên loại nó ngay. Khi đọc `-1`, nó không quay lại đầu trái đã bỏ, và chỉ tìm được độ dài `1`.

Đây là phản ví dụ cho việc dùng thuật toán hai con trỏ đó trong bài có số âm. Nó không phải ca hợp lệ để đánh lỗi chương trình của bài gốc, vì bài gốc bảo đảm không âm. Sự phân biệt này rất quan trọng khi kiểm thử: một ca có ích để nghiên cứu giới hạn thuật toán chưa chắc là một ca hợp lệ của đề đang giải.

## 7. Các kiểm tra vẫn phải làm dù đầu vào hợp lệ

### 7.1. Kiểm tra điều kiện tạo đáp án

Nếu đề yêu cầu tìm hai phần tử có tổng bằng `X`, việc các phần tử đều nằm trong phạm vi hợp lệ không bảo đảm mọi cặp đều có tổng đúng. Bạn phải kiểm tra hoặc xây dựng cặp thỏa điều kiện.

Với bài dựng hình hoặc dựng cấu trúc, hệ thống có thể chấp nhận nhiều đáp án, nhưng chương trình vẫn phải bảo đảm đáp án của mình thỏa toàn bộ yêu cầu: số lượng phần tử, quan hệ giữa chúng, giới hạn giá trị và định dạng.

### 7.2. Kiểm tra kết quả của thao tác thư viện

Nếu dùng `lower_bound` để tìm vị trí đầu tiên có giá trị không nhỏ hơn `x`, kết quả không tự có nghĩa là tìm được `x`.

```cpp
auto it = std::lower_bound(a.begin(), a.end(), x);
if (it != a.end() && *it == x) {
    // Tim thay x.
} else {
    // x khong xuat hien.
}
```

Đoạn mã giả định dãy đã được sắp xếp theo điều kiện phù hợp. Kiểm tra `it != a.end()` phải có trước khi đọc `*it`. Nếu đề bảo đảm `x` xuất hiện, có thể suy ra kết quả không phải `end()` và bằng `x`, nhưng phải chắc bảo đảm áp dụng đúng cho `x` đang tìm.

### 7.3. Kiểm tra phạm vi số trung gian

Giả sử `n` và `value` đều là `int` trong C++. Dòng sau không bảo đảm phép nhân được tính bằng kiểu đủ rộng:

```cpp
long long product = n * value;
```

Phép nhân được thực hiện theo kiểu của các toán hạng trước khi gán. Nếu tích không vừa kiểu đó, việc biến nhận là `long long` không sửa được vấn đề. Có thể chủ động đưa phép tính sang kiểu rộng hơn, ví dụ khi các cận bảo đảm kiểu này đủ:

```cpp
long long product = 1LL * n * value;
```

Cũng phải xem các phép cộng với giá trị biểu diễn “vô cùng”, phép nhân trước khi lấy modulo và phép lấy trị tuyệt đối ở biên kiểu số. Đáp án cuối vừa một kiểu không có nghĩa mọi biểu thức trung gian đều vừa kiểu đó.

### 7.4. Kiểm tra trạng thái do chương trình tạo ra

Đầu vào hợp lệ không ngăn chương trình tự tạo chỉ số âm, chia cho `0`, dùng biến chưa khởi tạo hoặc giữ dữ liệu từ test trước.

Ví dụ, nếu một bài có nhiều test, đề chỉ bảo đảm từng test hợp lệ. Việc xóa danh sách kề, đặt lại mảng đánh dấu hoặc khởi tạo đáp án cho test tiếp theo là trách nhiệm của cài đặt.

Tương tự, cây có `n` đỉnh vẫn có thể là một đường đi rất sâu. Bảo đảm “là cây” không bảo đảm phương pháp duyệt đệ quy của bạn đủ ngăn xếp trong mọi môi trường.

## 8. Khi nào không cần kiểm tra lại dữ liệu đầu vào?

Trong bài thi có hệ thống chấm cấp đầu vào hợp lệ, thông thường không cần tự kiểm tra những việc như:

- Có đúng `n` phần tử như định dạng đã mô tả hay không.
- Nhãn đỉnh có nằm trong phạm vi được cam kết hay không.
- Dãy được bảo đảm sắp xếp có thực sự sắp xếp hay không.
- Một cấu trúc được xác định rõ là cây có thực sự là cây hay không.

Bỏ các bước xác minh đó giúp lời giải tập trung vào nhiệm vụ cần tính và có thể tránh chi phí không cần thiết. Tuy nhiên, phải đọc đúng phạm vi của bảo đảm: một điều kiện có thể chỉ áp dụng cho một nhóm điểm hoặc một trường hợp đặc biệt.

Trong quá trình phát triển cục bộ, một số kiểm tra hoặc `assert` có thể hữu ích để xác nhận bộ sinh dữ liệu và trạng thái chương trình. Đây là công cụ tìm lỗi, không phải lý do để thay đổi đặc tả bài. Nếu bộ sinh tạo dữ liệu sai, cần sửa bộ sinh thay vì ép lời giải xử lý như thể dữ liệu đó thuộc đề.

Khi xây dựng chương trình nhận dữ liệu từ nguồn không được kiểm soát ngoài môi trường thi, yêu cầu xác thực đầu vào có thể khác. Không nên lấy thói quen bỏ xác minh dữ liệu trong bài thi để áp dụng tự động cho mọi phần mềm.

## 9. Bảo đảm có điều kiện và các nhóm điểm

Nhiều bài nêu điều kiện chung rồi chia thêm các nhóm kiểm thử, chẳng hạn:

```text
Điều kiện chung: 1 ≤ n ≤ 200000; các giá trị có thể âm.
Nhóm 1: n ≤ 1000.
Nhóm 2: mọi giá trị không âm.
Nhóm 3: không có ràng buộc bổ sung.
```

Ở đây, “mọi giá trị không âm” chỉ được bảo đảm cho nhóm 2, không phải toàn bộ bài. Một lời giải hai con trỏ cần không âm có thể phù hợp với nhóm đó, nhưng không thể dùng nguyên lập luận để yêu cầu điểm toàn bài.

Khi phân tích, nên ghi rõ cột phạm vi:

| Tính chất | Toàn bộ bài hay một nhóm? | Thuật toán đang dùng có cần không? |
| --- | --- | --- |
| `n ≤ 200000` | Toàn bộ bài | Dùng để đánh giá độ phức tạp |
| `n ≤ 1000` | Nhóm 1 | Có thể cho phép lời giải chậm hơn |
| Giá trị không âm | Nhóm 2 | Cần cho lập luận hai con trỏ đang xét |
| Có số âm | Có thể xảy ra ngoài nhóm 2 | Phải xử lý nếu muốn giải toàn bộ |

Không nhất thiết chương trình được biết mã nhóm mà hệ thống đang chấm. Nếu lựa chọn nhánh theo tính chất dữ liệu, việc kiểm tra tính chất đó phải được thiết kế rõ và đúng, đồng thời mỗi nhánh phải xử lý được mọi dữ liệu mà nó nhận.

## 10. Dùng ca kiểm thử để kiểm tra giả định

Một bộ test tốt không chỉ có kích thước nhỏ và lớn. Nó còn cần các ca hợp lệ làm lộ những điều bạn đã vô tình giả định.

| Giả định đáng nghi | Ca hợp lệ nên thử nếu đề cho phép |
| --- | --- |
| Mọi phần tử khác nhau | Nhiều phần tử bằng nhau |
| Mọi số đều dương | Có số `0` hoặc số âm theo phạm vi |
| Luôn có đáp án | Một trường hợp vô nghiệm khi đề có quy định xử lý |
| Đồ thị luôn liên thông | Nhiều thành phần, có đỉnh cô lập |
| Cây luôn cân đối | Cây dạng đường đi hoặc hình sao |
| Đáp án tối ưu duy nhất | Nhiều ứng viên có cùng giá trị tối ưu |
| Tổng vừa số nguyên nhỏ | Nhiều giá trị gần cận lớn nhất |
| Mỗi test không ảnh hưởng test sau | Hai test liên tiếp có cấu trúc trái ngược |

Không cần thử dữ liệu vi phạm đề để đòi lời giải phải cho đáp án. Thay vào đó, hãy tìm dữ liệu nằm trong miền hợp lệ nhưng nằm ngoài các giả định phụ của bạn.

Khi thử một biến thể ngoài phạm vi gốc để hiểu thuật toán, ghi rõ đó là biến thể. Việc này tránh nhầm một giới hạn áp dụng hợp lý với một lỗi của lời giải trên bài gốc.

## 11. Một quy trình đọc đề và kiểm tra giả định

Bạn có thể dùng quy trình sau trước khi viết mã:

1. **Chép lại các bảo đảm chính:** miền giá trị, kích thước, cấu trúc, tồn tại nghiệm và điều kiện đặc biệt.
2. **Đánh dấu phạm vi:** điều kiện nào áp dụng toàn bài, điều kiện nào chỉ thuộc một nhóm điểm hoặc một nhánh.
3. **Liệt kê tiền đề của thuật toán định dùng:** sắp xếp, không âm, đơn điệu, không chu trình, giới hạn số hay tính độc lập.
4. **Nối từng tiền đề với căn cứ:** được đề nêu hay cần chứng minh từ dữ kiện nào?
5. **Tách điều kiện phải tính:** tồn tại đáp án, tính hợp lệ của ứng viên và các kiểm tra trạng thái trong thuật toán.
6. **Kiểm tra cài đặt:** kiểu số, chỉ số, khởi tạo, dữ liệu nhiều test và chi phí tài nguyên.
7. **Tạo phản ví dụ cho giả định phụ:** chỉ dùng các ca hợp lệ khi đánh giá lời giải của bài gốc.

Một bản ghi ngắn có thể như sau:

```text
Được cho: dãy không âm, n ≤ 200000, S ≥ 0.
Suy ra: tổng không giảm khi mở rộng sang phải.
Cần duy trì: sum đúng bằng tổng cửa sổ.
Cần kiểm tra: sum có vượt S không.
Không được giả định: phần tử phân biệt hoặc luôn có đoạn không rỗng hợp lệ.
Cần xác nhận khi cài: tổng dùng kiểu 64 bit; cửa sổ rỗng được tính độ dài 0.
```

Nếu không nối được một tiền đề quan trọng với căn cứ, hãy dừng ở điểm đó để tìm chứng minh hoặc đổi thuật toán. Đừng để tiền đề chưa có căn cứ bị che lấp bởi nhiều dòng cài đặt.

## 12. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Dãy có thứ tự.** Đề bảo đảm dãy sắp xếp không giảm và yêu cầu tìm số lần xuất hiện của `x`. Những điều nào sau đây được bảo đảm: mọi phần tử khác nhau; các vị trí chứa `x` tạo thành một đoạn liên tiếp; `x` chắc chắn xuất hiện; có thể dùng thứ tự để tìm biên? Phân biệt điều được nêu trực tiếp với điều suy ra.

**Bài 2 — Số cạnh của đồ thị.** Một đồ thị vô hướng đơn có `n = 4` và `m = 3`. Có thể bỏ kiểm tra liên thông vì đồ thị chắc chắn là cây không? Hãy đưa một phản ví dụ nếu không.

**Bài 3 — Thuật toán phụ thuộc dấu.** Với bài đoạn dài nhất ở mục 6, vì sao `a[i] ≥ 0` là tiền đề quan trọng? Dãy `[4, -1]`, `S = 3` có phải test hợp lệ của bài gốc không? Nó có giá trị gì khi nghiên cứu thuật toán?

**Bài 4 — Tính hợp lệ và tồn tại.** Đề yêu cầu in một cặp chỉ số có tổng bằng `X`, hoặc `-1` nếu không có. Một người bỏ nhánh `-1` vì “hệ thống luôn cấp dữ liệu hợp lệ”. Nhận định sai ở đâu?

**Bài 5 — Kiểu của phép tính.** Trong C++, `n = 200000` và `value = 1000000000` đều là `int`. Việc gán `n * value` vào `long long` đã đủ để bảo đảm tính đúng chưa? Nêu cách làm và điều kiện còn phải kiểm tra.

**Bài 6 — Bảo đảm theo nhóm.** Một nhóm điểm bảo đảm đồ thị là cây, nhưng điều kiện chung chỉ nói đồ thị vô hướng. Lời giải chỉ duyệt từ đỉnh `1` và bỏ cơ chế thăm lại ngoài việc tránh cha có giải được toàn bộ bài không? Cần xem lại những điều gì?

### Gợi ý tự đối chiếu

1. Không giảm là bảo đảm trực tiếp. Các lần xuất hiện của `x` liên tiếp là hệ quả: nếu hai vị trí đều bằng `x`, mọi giá trị nằm giữa không thể nhỏ hơn hoặc lớn hơn `x`. Có thể tìm biên bằng thứ tự thích hợp. Không được suy ra phân biệt hoặc chắc chắn có `x`.
2. Không. Tam giác trên ba đỉnh và đỉnh thứ tư cô lập có đúng ba cạnh nhưng không phải cây.
3. Tính không âm bảo đảm đoạn đã vượt giới hạn không thể giảm tổng bằng cách chỉ kéo đầu phải xa hơn. Dãy có `-1` vi phạm đầu vào bài gốc, nhưng là phản ví dụ cho việc mở rộng thuật toán đó sang bài cho phép số âm.
4. Đầu vào không có cặp vẫn hợp lệ vì đề đã quy định kết quả `-1`. Tính hợp lệ không đồng nghĩa tồn tại nghiệm.
5. Chưa đủ vì phép nhân có thể được thực hiện bằng `int` trước khi gán. Có thể dùng `1LL * n * value` khi kiểu `long long` đủ cho tích. Vẫn phải tính cận của các biểu thức khác và kiểm tra thuật toán, không chỉ sửa một phép nhân.
6. Chưa thể kết luận giải toàn bài. Ngoài nhóm cây có thể có chu trình, nhiều thành phần hoặc cấu trúc khác được đề cho phép. Cần cơ chế duyệt phù hợp, xác định những đỉnh nào phải xử lý và xây dựng lại lập luận cho trường hợp tổng quát.

Đọc đề chính xác không dừng ở việc nhớ các ràng buộc. Bạn cần biết mỗi ràng buộc cho phép suy ra điều gì, thuật toán đang dựa vào những tiền đề nào, và những điều nào vẫn phải được tính hoặc duy trì trong chương trình. Khi các vai trò này rõ ràng, việc chọn thuật toán, tạo test và sửa lỗi đều có căn cứ cụ thể hơn.