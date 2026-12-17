# Khai thác thứ tự lựa chọn để tìm nghiệm sớm

Trong vét cạn và quay lui, cùng một tập khả năng có thể được duyệt theo nhiều thứ tự. Nếu chỉ cần tìm một nghiệm, thay đổi nhánh thử trước có thể giúp gặp nghiệm sau ít bước hơn. Nếu đang tối ưu, một phương án tốt tìm sớm có thể giúp cắt bỏ nhiều nhánh bằng cận. Tuy nhiên, thứ tự có triển vọng không tự chứng minh nghiệm đầu tiên là tối ưu.

Kỹ năng quan trọng là tách ba việc: **thứ tự duyệt**, **điều kiện cắt nhánh** và **điều kiện dừng**. Thứ tự quyết định phần nào được thử trước; cắt nhánh loại những phần đã có lý do không cần xét; dừng quyết định khi nào bằng chứng đã đủ để trả kết quả. Nhầm ba việc này có thể biến một cải thiện hiệu năng thành lời giải thiếu nghiệm hoặc sai tối ưu.

## 1. Thứ tự lựa chọn ảnh hưởng thế nào đến cây tìm kiếm?

Một thuật toán quay lui có thể được xem như duyệt cây:

- Mỗi nút là một trạng thái đã đưa ra một số quyết định.
- Mỗi cạnh là một lựa chọn tiếp theo.
- Một lá hoặc một trạng thái đạt điều kiện hoàn tất là một ứng viên đáp án.

Ví dụ, với mỗi phần tử, chọn hoặc không chọn nó. Thử “chọn” trước tạo thứ tự lá khác với thử “không chọn” trước, dù vẫn có thể bao phủ đúng cùng mọi tập con.

```text
Trạng thái hiện tại
   ├─ Lựa chọn A
   │    ├─ ...
   │    └─ ...
   └─ Lựa chọn B
        ├─ ...
        └─ ...
```

Nếu nghiệm nằm trong nhánh A, thử A trước có thể giảm số nút trước khi dừng. Nếu nghiệm nằm trong B, thứ tự đó có thể lại chậm hơn. Nếu không có nghiệm và không có cắt nhánh phụ thuộc kết quả đã tìm, chương trình vẫn có thể phải xét toàn bộ cây bất kể thứ tự.

Một quy tắc thứ tự là **heuristic** khi nó dựa vào kinh nghiệm hoặc một dấu hiệu có triển vọng, nhưng không có bảo đảm luôn chọn đúng nhánh chứa nghiệm sớm nhất. Heuristic có thể hữu ích mà không làm thay đổi cận xấu nhất theo hàm mũ.

## 2. Đọc yêu cầu đầu ra trước khi quyết định thoát sớm

| Yêu cầu của bài | Khi nào có thể dừng? | Vai trò của thứ tự |
| --- | --- | --- |
| Tìm bất kỳ nghiệm hợp lệ | Khi đã tạo một nghiệm đầy đủ và hợp lệ | Ưu tiên nhánh dễ có nghiệm |
| Kiểm tra có nghiệm hay không | Có thể dừng khi tìm được; chỉ trả không khi đã loại hết khả năng | Giảm công việc trước nghiệm đầu |
| Liệt kê mọi nghiệm | Thường phải tiếp tục sau mỗi nghiệm | Có thể quyết định thứ tự xuất |
| Đếm mọi nghiệm | Phải tính đủ các nhánh, trừ khi có công thức gộp được chứng minh | Thứ tự riêng lẻ không cho phép bỏ số nghiệm còn lại |
| Nghiệm nhỏ nhất từ điển | Có thể dừng ở nghiệm đầu nếu chứng minh duyệt đúng thứ tự từ điển và không bỏ nghiệm hợp lệ trước đó | Thứ tự trở thành một phần chứng minh |
| Giá trị tối ưu | Cần loại khả năng tốt hơn hoặc có định lý riêng về nghiệm đầu | Tìm cận tốt sớm, nhưng không tự được dừng |

Phải nêu rõ “nghiệm” có nghĩa gì. Một cấu hình mới thỏa các điều kiện của phần đã chọn chưa chắc là nghiệm đầy đủ của bài. Chẳng hạn, đã tô một số đỉnh mà không xung đột chưa phải tô xong toàn đồ thị.

Nếu bài cần nhiều thuộc tính, điều kiện hoàn tất phải bao gồm đủ chúng: đúng tổng, đúng số phần tử, đúng mọi ràng buộc và thông tin cần in. Không dừng chỉ vì một điều kiện thuận tiện đã đạt.

## 3. Ba loại thứ tự thường thay đổi được

### 3.1. Thứ tự biến: quyết định đối tượng nào trước

Trong bài gán giá trị, bạn có thể chọn biến theo chỉ số cố định hoặc chọn biến đang có ít giá trị hợp lệ nhất.

Ví dụ tô màu đồ thị: một đỉnh nhiều ràng buộc với các đỉnh đã tô có thể bị phát hiện không còn màu sớm hơn một đỉnh gần như độc lập. Chọn biến khó trước có thể làm một nhánh vô nghiệm lộ ra ở độ sâu nhỏ.

Đây thường được gọi là hướng “thất bại sớm”: nếu nhánh hiện tại không thể hoàn tất, phát hiện điều đó trước khi thử nhiều lựa chọn ít liên quan. Tuy nhiên, số lượng màu còn hợp lệ phải được tính theo đúng trạng thái hiện tại. Chọn theo bậc ban đầu chỉ là một dấu hiệu khác, không đồng nhất với số lựa chọn thật còn lại.

### 3.2. Thứ tự giá trị: thử lựa chọn nào cho biến đã chọn

Sau khi chọn một đỉnh để tô, có thể thử các màu theo số tăng dần, theo số lần đã dùng hoặc theo mức ảnh hưởng đến các đỉnh chưa tô.

Nếu muốn một nghiệm bất kỳ, thử giá trị ít hạn chế tương lai có thể hữu ích. Nếu muốn thứ tự từ điển theo nhãn đỉnh, đổi tùy ý thứ tự biến và màu có thể làm mất bảo đảm nghiệm đầu là nhỏ nhất.

Mục tiêu “tìm một nghiệm nhanh” và “tìm nghiệm đầu theo thứ tự yêu cầu” có thể dẫn đến lựa chọn khác nhau. Cần ưu tiên yêu cầu đề trước.

### 3.3. Thứ tự đối tượng trong biểu diễn

Với bài chọn tập con, sắp các giá trị trước có thể giúp thử phần tử lớn trước, hoặc gom các giá trị bằng nhau để xử lý một cách nhất quán. Nhưng phải xem bài có phụ thuộc thứ tự ban đầu không.

Nếu chỉ cần chọn các vị trí có tổng nhất định, có thể lưu cả giá trị và chỉ số gốc trước khi sắp. Nếu bài hỏi một đoạn con liên tiếp của dãy ban đầu, sắp xếp sẽ thay đổi tập ứng viên, nên không phải một thay đổi thứ tự duyệt an toàn theo cùng cách.

## 4. Giữ tính đầy đủ khi thay đổi thứ tự

Giả sử tại một trạng thái, các lựa chọn hợp lệ là A, B, C. Đổi thứ tự từ A–B–C sang C–A–B vẫn đầy đủ nếu:

1. Mọi lựa chọn cần xét vẫn có mặt.
2. Trạng thái được hoàn tác đúng giữa các lựa chọn.
3. Không có một điều kiện cắt nhánh mới thiếu căn cứ.
4. Điều kiện dừng phù hợp yêu cầu bài.

Thứ tự có triển vọng không cho phép bỏ một nhánh còn lại chỉ vì nó “ít khả năng đúng”. Chọn thử giá trị lớn trước khác với chỉ thử giá trị lớn.

Nếu có nhiều đối tượng trùng giá trị, việc bỏ các lựa chọn được cho là tương đương cần chứng minh theo loại đầu ra. Đếm tập chỉ số phải phân biệt các vị trí khác nhau; tìm một tổng có thể không cần phân biệt mọi biểu diễn. Không tự thêm bước bỏ trùng như một tối ưu thứ tự.

Khi thứ tự biến được chọn động, cũng cần giữ ánh xạ từ vị trí quyết định về đối tượng gốc. Một nghiệm hợp lệ trong mảng đã đổi thứ tự phải được in theo giao diện của đề.

## 5. Ví dụ xuyên suốt: tìm một tập con có tổng đúng T

### 5.1. Đặc tả minh họa

Cho `n` số nguyên dương. Mỗi vị trí được chọn nhiều nhất một lần. Tìm bất kỳ tập con vị trí nào có tổng đúng bằng `T`.

Ràng buộc của ví dụ:

```text
1 ≤ n ≤ 24
1 ≤ a[i] ≤ 10^12
0 ≤ T ≤ 10^12
```

Cho phép tập rỗng; khi `T = 0`, tập rỗng là một đáp án. Nếu có nghiệm, in số phần tử đã chọn trên dòng đầu và các chỉ số gốc bắt đầu từ `1` trên dòng tiếp theo. Nếu không có nghiệm, in `-1`.

Đây là giao diện minh họa tự chứa của bài học, không phải một khẳng định về định dạng của một đề trên nền tảng cụ thể.

Ví dụ:

```text
Đầu vào:
5 11
2 8 3 7 5

Một đầu ra hợp lệ:
2
2 3
```

Vị trí 2 và 3 có giá trị `8 + 3 = 11`. Một đáp án khác có thể hợp lệ, vì đề không yêu cầu ít phần tử nhất hoặc nhỏ nhất từ điển.

### 5.2. Lời giải đầy đủ cơ bản

Với mỗi vị trí, có hai khả năng: chọn hoặc không chọn. Trạng thái có thể gồm:

```text
i: vị trí tiếp theo trong thứ tự đang duyệt.
remaining: tổng còn cần tạo.
chosen: các chỉ số gốc đã chọn trên nhánh hiện tại.
```

Nếu `remaining = 0`, những phần tử đã chọn tạo một nghiệm; được dừng vì bài chỉ cần bất kỳ nghiệm nào và tập rỗng được cho phép.

Nếu đã hết phần tử mà tổng còn dương, nhánh không thể thành công. Với `n` nhỏ, duyệt nhị phân là một hướng có thể xem xét, nhưng vẫn phải tính tài nguyên và kiểm tra giới hạn thực thi cụ thể.

### 5.3. Ưu tiên phần tử lớn là một heuristic

Sắp phần tử giảm dần rồi thử chọn trước có thể làm `remaining` giảm nhanh. Ví dụ, sau sắp dãy là `8, 7, 5, 3, 2`. Thử `8`, bỏ các giá trị đang lớn hơn phần còn lại, rồi chọn `3` có thể gặp tổng `11` sớm.

Nhưng không có định lý rằng mọi nghiệm đều dễ tìm nhất theo cách ấy. Với dãy `[9, 8, 7, 1]` và mục tiêu `15`, nhánh chứa `9` không có nghiệm; chương trình có thể phải quay lui rồi mới gặp `8 + 7`. Thử phần tử lớn trước không cho phép bỏ nhánh không chọn nó.

Đây vẫn là quay lui đầy đủ, không phải thuật toán tham lam chỉ lấy số lớn nhất còn dùng được rồi kết luận vô nghiệm.

## 6. Cắt nhánh có chứng minh hỗ trợ thứ tự duyệt

Đặt `suffix[i]` là tổng mọi phần tử từ vị trí `i` đến cuối trong thứ tự đã chọn.

Vì tất cả phần tử dương:

- Nếu `remaining > suffix[i]`, ngay cả chọn toàn bộ phần còn lại cũng không đủ, nên nhánh vô nghiệm.
- Nếu `a[i] > remaining`, không thể chọn riêng phần tử này: thêm các số dương khác không thể bù để tổng giảm xuống. Vẫn phải xét khả năng bỏ nó.
- Nếu `remaining = 0`, đã có nghiệm và thêm phần tử dương sẽ không cần thiết cho yêu cầu tìm bất kỳ tập con.

Các kết luận này dựa vào miền dấu. Nếu cho số âm, `a[i] > remaining` chưa đủ để cấm chọn `a[i]`: một phần tử âm phía sau có thể bù lại. Cũng không được dùng tổng mọi phần tử còn lại như một cận trên của tổng tập con khi trong đó có số âm mà ta có thể bỏ.

### Thứ tự có thể làm cắt nhánh xảy ra sớm hơn

Chọn một phần tử lớn trước có thể tạo trạng thái `remaining` nhỏ, khiến nhiều phần tử sau không được chọn. Tuy nhiên, nếu mục tiêu khó đạt hoặc vô nghiệm, số nút vẫn có thể rất lớn.

Tính đúng của việc cắt đến từ các bất đẳng thức và tính dương. Thứ tự chỉ ảnh hưởng thời điểm những điều kiện ấy xuất hiện, không thay thế chứng minh cắt nhánh.

## 7. Cài đặt C++17: lưu nghiệm rồi hoàn tác trước khi trả về

```cpp
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <vector>

struct Item {
    std::int64_t value;
    int original_index;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t target;
    if (!(std::cin >> n >> target)) {
        return 0;
    }

    std::vector<Item> items(n);
    for (int i = 0; i < n; ++i) {
        std::cin >> items[i].value;
        items[i].original_index = i + 1;
    }
    std::sort(items.begin(), items.end(),
              [](const Item& a, const Item& b) {
                  if (a.value != b.value) {
                      return a.value > b.value;
                  }
                  return a.original_index < b.original_index;
              });

    std::vector<std::int64_t> suffix(n + 1, 0);
    for (int i = n - 1; i >= 0; --i) {
        suffix[i] = suffix[i + 1] + items[i].value;
    }

    std::vector<int> chosen;
    std::vector<int> answer;

    std::function<bool(int, std::int64_t)> dfs =
        [&](int i, std::int64_t remaining) -> bool {
            if (remaining == 0) {
                answer = chosen;
                return true;
            }
            if (i == n || remaining > suffix[i]) {
                return false;
            }

            if (items[i].value <= remaining) {
                chosen.push_back(items[i].original_index);
                bool found = dfs(i + 1, remaining - items[i].value);
                chosen.pop_back();
                if (found) {
                    return true;
                }
            }

            return dfs(i + 1, remaining);
        };

    if (!dfs(0, target)) {
        std::cout << -1 << '\n';
        return 0;
    }

    std::sort(answer.begin(), answer.end());
    std::cout << answer.size() << '\n';
    for (std::size_t i = 0; i < answer.size(); ++i) {
        if (i > 0) {
            std::cout << ' ';
        }
        std::cout << answer[i];
    }
    std::cout << '\n';
    return 0;
}
```

### Thứ tự kiểm tra và thứ tự cập nhật

Điều kiện `remaining == 0` được kiểm tra trước điều kiện hết phần tử. Nhờ đó, nghiệm vừa đạt sau lựa chọn cuối vẫn được ghi nhận. Với `T = 0`, `answer` là tập rỗng và mã in số lượng `0` cùng một dòng chỉ số rỗng theo giao diện đã nêu.

`answer = chosen` tạo bản lưu nghiệm ở thời điểm tìm thấy. Sau đó các khung lời gọi có thể hoàn tác `chosen` mà không làm mất đáp án.

Trong nhánh chọn, mã luôn `pop_back()` sau khi lời gọi con trả về, kể cả khi nó tìm được nghiệm. Chỉ sau hoàn tác mới trả `true`. Cách này giữ quan hệ: khi một lời gọi kết thúc, đường đi tạm trở lại như trước khi nó thử lựa chọn.

Một cách cài khác có thể chủ động để đường đi giữ nguyên khi thành công, nhưng phải thiết kế và giải thích riêng. Trộn hai cách, vừa hoàn tác vừa chỉ lưu tham chiếu đến đường đi, dễ làm đáp án biến mất.

Việc sắp `answer` trước khi in chỉ đổi thứ tự chỉ số của cùng tập đã chọn. Nó không biến tập tìm được thành tập nhỏ nhất từ điển trong mọi nghiệm.
## 8. Chứng minh cài đặt vẫn tìm đủ nghiệm

### 8.1. Ý nghĩa trạng thái

Ở đầu `dfs(i, remaining)`, các vị trí trước `i` đã được quyết định chọn hoặc bỏ; `chosen` lưu đúng những chỉ số được chọn trong phần ấy; tổng của chúng bằng `target - remaining`.

Ban đầu chưa có quyết định, đường đi rỗng và `remaining = target`, nên quan hệ đúng.

Ở nhánh chọn, thêm giá trị hiện tại làm tổng đã chọn tăng đúng lượng bị trừ khỏi `remaining`. Ở nhánh bỏ, cả tổng đã chọn và `remaining` không đổi. Mỗi lời gọi con tăng `i`, nên không dùng một vị trí hai lần.

### 8.2. Không bỏ một khả năng cần thiết

Với phần tử hiện tại, mọi tập con hoặc chứa nó hoặc không. Nếu giá trị không vượt `remaining`, cả hai khả năng được xét theo thứ tự chọn trước, bỏ sau. Nếu giá trị vượt `remaining`, tính dương chứng minh khả năng chứa nó không thể hoàn tất.

Nếu `remaining > suffix[i]`, mọi tập con của phần còn lại đều có tổng không vượt tổng toàn phần ấy, nên không có nghiệm bị bỏ bởi cắt nhánh này.

Sắp xếp chỉ hoán vị danh sách các vị trí, không xóa vị trí nào. Mỗi tập chỉ số gốc vẫn tương ứng với một dãy quyết định chọn hoặc bỏ duy nhất trong thứ tự mới.

### 8.3. Vì sao được trả về ngay?

Khi `remaining = 0`, đường đi tạo đúng tổng và mỗi vị trí dùng tối đa một lần. Vì bài chỉ cần bất kỳ nghiệm nào, không cần xét nhánh còn lại sau khi lưu nó.

Nếu trả `false` ở gốc, các nhánh chưa cắt đã được xét, còn các nhánh bị cắt đều vô nghiệm theo chứng minh. Khi đó có thể kết luận không có tập con phù hợp.

### 8.4. Thời gian, bộ nhớ và kiểu số

Cây nhị phân theo `n` quyết định có cận số nút `O(2^n)` trong trường hợp xấu. Sắp xếp tốn `O(n log n)`, xây tổng hậu tố `O(n)`. Với các thao tác số nguyên cố định và công việc hằng số ở mỗi nút, thời gian có cận:

```text
O(n log n + 2^n)
```

Bản lưu nghiệm chỉ được tạo khi đã thành công và sau đó toàn bộ tìm kiếm thoát, nên chi phí sao chép `O(n)` đó không xảy ra ở mọi nút. Sắp chỉ số đáp án thêm `O(n log n)` trong cận xấu.

Mảng phần tử, hậu tố, đường đi, đáp án và độ sâu lời gọi đều `O(n)`. Với cận `n ≤ 24`, tổng mọi giá trị không vượt `24 × 10^12`, vừa kiểu số nguyên 64 bit có dấu. Các phép trừ chỉ xảy ra khi giá trị được chọn không vượt phần còn lại, nên `remaining` không âm theo thiết kế.

Cắt nhánh và thứ tự có thể giảm công việc thực tế, nhưng không tạo một bảo đảm đa thức. Với dữ liệu lớn hơn, phải tìm thuật toán phù hợp khác thay vì suy rằng heuristic sẽ luôn tìm được sớm.

## 9. Khi nghiệm đầu có thể được chứng minh nhỏ nhất từ điển

Thứ tự từ điển so tại vị trí đầu tiên khác nhau. Với các chuỗi nhị phân cùng độ dài, nhánh bắt đầu bằng `0` đứng trước nhánh bắt đầu bằng `1`.

Ví dụ, cần một chuỗi dài `n`, có đúng `k` ký tự `1`, không có hai ký tự `1` kề nhau, và phải nhỏ nhất từ điển. Có thể:

1. Quyết định các vị trí từ trái sang phải.
2. Ở mỗi vị trí, thử `0` trước `1`.
3. Chỉ thử `1` khi không xung đột với ký tự trước.
4. Loại nhánh đã có quá `k` ký tự `1` hoặc dù chọn hết vị trí còn lại vẫn không đủ `k`.
5. Chấp nhận khi đã gán đủ `n` vị trí và có đúng `k` ký tự `1`.

Cận “chọn hết vị trí còn lại” có thể lỏng vì còn điều kiện không kề nhau, nhưng nó là cận trên an toàn cho số ký tự `1` có thể thêm. Một cận chặt hơn phải được chứng minh theo trạng thái hiện tại.

### Lý do nghiệm đầu nhỏ nhất

Tại một tiền tố cố định, mọi chuỗi hoàn tất của nhánh `0` đứng trước mọi chuỗi hoàn tất của nhánh `1`. DFS xử lý xong nhánh `0` trước khi sang `1`. Áp dụng tại mọi vị trí cho thấy các lá hợp lệ được gặp theo thứ tự từ điển, miễn là cắt nhánh chỉ bỏ những phần không thể chứa nghiệm hợp lệ.

Vì vậy, nghiệm hoàn chỉnh đầu tiên là nhỏ nhất từ điển. Với `n = 5`, `k = 2`, chuỗi nhỏ nhất thỏa điều kiện là:

```text
00101
```

Hai ký tự `1` ở vị trí 3 và 5 không kề nhau. Những chuỗi có tiền tố nhỏ hơn mà không đủ chỗ đặt hai ký tự `1` hợp lệ phải được loại hoặc xét hết trước khi đến nó.

### Khi lập luận này không còn áp dụng

Nếu chọn vị trí gán theo heuristic “ít khả năng nhất” thay vì từ trái sang phải, thứ tự các lá không còn trực tiếp là thứ tự từ điển của chuỗi đầu ra. Nếu thử `1` trước vì có vẻ nhanh đạt đủ số lượng, nghiệm đầu cũng có thể khác.

Sắp các phần tử của một nghiệm sau khi tìm không sửa được vấn đề đó. Thứ tự biểu diễn bên trong một nghiệm và thứ tự so sánh giữa nhiều nghiệm là hai việc khác nhau.

Muốn vẫn dùng heuristic nhưng cần nghiệm nhỏ nhất, phải có một cơ chế tìm tối ưu hoặc kiểm tra tiền tố phù hợp khác. Không giữ nguyên kết luận về nghiệm đầu sau khi đã thay thứ tự quyết định.

## 10. Với bài tối ưu, nghiệm tốt sớm chỉ cung cấp một mốc

Xét bài chọn nguyên đồ vật trong sức chứa `4`:

| Món | Khối lượng | Giá trị |
| --- | --- | --- |
| A | 3 | 5 |
| B | 2 | 3 |
| C | 2 | 3 |

Nếu thử chọn A trước rồi chấp nhận một phương án khi không thêm được món nào, bạn có thể gặp giá trị `5` trước. Nhưng chọn B và C cho giá trị `6`, tốt hơn.

Thứ tự “giá trị lớn nhất trước” không chứng minh nghiệm đầu tối ưu. Cần tiếp tục xét hoặc có một định lý riêng bảo đảm lựa chọn đó.

### Vai trò trong nhánh cận

Với bài tối đa hóa, một phương án hợp lệ đã tìm có giá trị `best`. Nếu tại một trạng thái có cận trên `upper` cho mọi phương án hoàn tất nhánh ấy và `upper ≤ best`, nhánh không thể cải thiện giá trị nên có thể bỏ nếu chỉ cần một phương án tối ưu.

Tìm `best` cao sớm có thể làm nhiều cận trên trở nên vô ích hơn so với nó, từ đó tăng số nhánh được cắt. Đây là một cách thứ tự giúp tối ưu tìm kiếm mà vẫn giữ chứng minh đúng.

Nhưng cận trên phải thật sự không nhỏ hơn giá trị tốt nhất có thể đạt trong nhánh. Một điểm heuristic hoặc một dự đoán thường đúng chưa đủ làm cận cắt. Cận sai có thể loại mất phương án tối ưu.

Nếu bài đếm mọi phương án tối ưu hoặc có quy tắc phá hòa, điều kiện `upper ≤ best` có thể bỏ những phương án cùng giá trị còn cần xét. Khi đó phải phân tích dấu bằng và thông tin mục tiêu bổ sung, không sao chép điều kiện của bài chỉ cần một nghiệm.

Với tối thiểu hóa, vai trò đảo chiều: giữ một chi phí phương án hợp lệ làm mốc và dùng cận dưới của nhánh để quyết định không thể cải thiện. Không nhầm cận ước lượng với một phương án đạt được.

## 11. Chọn biến khó trước và giá trị ít gây hạn chế trước

Hai heuristic thường gặp có mục tiêu bổ sung nhau:

- **Biến khó trước:** nếu có mâu thuẫn, phát hiện sớm để không đi sâu vô ích.
- **Giá trị ít hạn chế trước:** khi có thể hoàn tất, giữ nhiều lựa chọn cho phần chưa quyết định để dễ gặp nghiệm.

Trong tô màu đồ thị, có thể chọn đỉnh chưa tô có ít màu hợp lệ nhất. Nếu một đỉnh không còn màu nào, nhánh hiện tại vô nghiệm và có thể quay lui ngay. Sau khi chọn đỉnh, thử màu khiến ít đỉnh chưa tô mất lựa chọn có thể là một hướng ưu tiên.

### Phải tính đúng chi phí của heuristic

Quét mọi đỉnh và mọi màu ở mỗi nút có thể tốn hơn nhiều việc chọn theo chỉ số cố định. Nếu cây tìm kiếm vốn rất nhỏ, công việc xếp thứ tự có thể làm bản mới chậm hơn.

Có thể duy trì số lựa chọn tăng dần, nhưng lúc đó trạng thái cần hoàn tác phức tạp hơn: khi thử một màu rồi quay lui, những miền bị thay đổi phải được phục hồi chính xác. Một heuristic thông minh trên giấy không có ích nếu mã làm mất lựa chọn hợp lệ.

Nên bắt đầu từ cách đầy đủ, rõ ràng và kiểm thử được. Chỉ thêm heuristic khi thấy nó giải quyết một lượng tìm kiếm đáng kể hoặc phù hợp với cấu trúc bài.

## 12. Phá hòa xác định giúp chạy lại và đối chiếu

Khi nhiều lựa chọn có cùng điểm ưu tiên, có thể dùng một quy tắc phụ ổn định như chỉ số gốc tăng dần. Lợi ích là cùng mã và cùng dữ liệu có xu hướng đi cùng đường tìm kiếm, thuận tiện đối chiếu số nút hoặc ca lỗi.

Trong mã tập con, hai giá trị bằng nhau được xếp theo chỉ số gốc. Quy tắc phụ không làm một lựa chọn tốt hơn về khả năng đạt tổng, nhưng làm thứ tự được định nghĩa rõ.

Nếu dùng ngẫu nhiên để phá hòa, lưu seed, thuật toán sinh và chính đầu vào. Không tự giả định mọi lần chạy gặp cùng nghiệm đầu. Một thất bại không ổn định cần được tái hiện với đúng cấu hình trước khi kết luận.

Không dùng comparator trả một kết quả ngẫu nhiên mỗi lần so để tạo thứ tự. Quan hệ so sánh phải nhất quán theo hợp đồng của thao tác sắp xếp. Nếu muốn xáo trộn, dùng một bước xáo trộn riêng có quy tắc rồi duyệt thứ tự đó.

## 13. Lỗi thường gặp khi thoát sớm

### Chỉ thoát một vòng, không thoát toàn bộ tìm kiếm

Trong nhiều tầng đệ quy, một lệnh `break` chỉ dừng vòng hiện tại. Nếu đã tìm nghiệm và muốn kết thúc toàn bộ, cần truyền trạng thái thành công qua các lời gọi hoặc dùng một cờ được kiểm tra nhất quán.

Hàm trả `bool` như ví dụ là một cách rõ: `true` nghĩa đã lưu nghiệm và mọi khung cha cần hoàn tác rồi truyền thành công lên trên.

### Hoàn tác làm mất nghiệm

Nếu chỉ giữ một tham chiếu tới đường đi đang dùng rồi tiếp tục `pop_back`, đáp án không còn nguyên. Lưu bản sao tại thời điểm hoàn tất hoặc chủ động thiết kế giữ đường đi khi thành công, không trộn hai cách.

### Quên hoàn tác trên nhánh thành công

Trong một chương trình dừng ngay và không dùng lại trạng thái, đường đi chưa hoàn tác có thể vẫn phục vụ đầu ra. Nhưng nếu cùng hàm được gọi tiếp hoặc trạng thái còn được dùng ở lớp khác, phần dư có thể làm sai ca sau.

Một hợp đồng “mỗi lời gọi trả trạng thái tạm về như lúc vào” thường dễ kiểm tra. Nếu chọn hợp đồng khác, cần nêu rõ trong cách sử dụng.

### Đánh dấu đã thấy quá ít thông tin

Ghi nhớ trạng thái thất bại có thể giảm tìm kiếm lặp. Nhưng khóa chỉ gồm `remaining` chưa chắc đủ: tập phần tử còn dùng có thể khác theo `i` hoặc các lựa chọn trước.

Trong mô hình tập con theo vị trí cố định, `(i, remaining)` chứa nhiều thông tin hơn và có thể phù hợp cho việc ghi nhớ khả năng đạt tổng. Nếu thứ tự biến động hoặc còn ràng buộc khác, cần thêm trạng thái tương ứng. Không gộp chỉ vì hai nhánh có cùng tổng tạm.

## 14. Kiểm thử việc đổi thứ tự lựa chọn

Trước khi đánh giá tốc độ, xác nhận hai bản giữ cùng tính đúng. Với miền nhỏ, liệt kê mọi tập con để biết có nghiệm hay không và kiểm tra phương án trả về:

```text
Các chỉ số nằm trong miền.
Không lặp một vị trí.
Tổng giá trị đúng T.
Nếu trả không có nghiệm, bản vét cạn cũng không tìm thấy.
```

Không so hai danh sách chỉ số như hai chuỗi phải giống nhau khi bài cho bất kỳ nghiệm nào. Một bản thử phần tử lớn trước và một bản thử nhỏ trước có thể cùng đúng nhưng trả hai tập khác nhau.

Các ca cho ví dụ:

| Dữ liệu | Điều cần xác nhận |
| --- | --- |
| `T = 0` | Nhận tập rỗng theo đặc tả |
| Một phần tử bằng `T` | Nghiệm đạt ngay sau lựa chọn cuối |
| Một phần tử lớn hơn `T` | Nhánh bỏ vẫn được xét và kết luận đúng |
| Tổng toàn dãy nhỏ hơn `T` | Cắt bằng tổng hậu tố |
| `[9, 8, 7, 1]`, `T = 15` | Phải quay lui khỏi nhánh lớn đầu tiên để tìm `8 + 7` |
| `[2, 2, 2]`, `T = 4` | Giá trị trùng nhưng chỉ số khác, không dùng một vị trí hai lần |
| `[2, 4, 6]`, `T = 5` | Vô nghiệm dù tổng hậu tố đủ lớn |
| Giá trị gần cận `10^12` | Kiểu tổng và độ chênh đủ rộng |

Nếu muốn so chi phí tìm kiếm, đếm số nút đã vào, số nhánh bị cắt và độ sâu lớn nhất. Ghi điểm dừng là gặp nghiệm đầu hay duyệt hết. Không so một bản dừng khi tìm được với một bản cố tình liệt kê mọi nghiệm rồi gán chênh lệch cho thứ tự.

## 15. Đo lợi ích trên cả ca có nghiệm và vô nghiệm

Một heuristic có thể rất tốt trên một họ dữ liệu nhưng kém trên họ khác. Nên có:

- Nghiệm gần nhánh được ưu tiên.
- Nghiệm nằm ở một nhánh phải quay lui nhiều.
- Nhiều nghiệm, dễ gặp một nghiệm.
- Nghiệm hiếm.
- Không có nghiệm nhưng cận đơn giản chưa phát hiện ngay.

Giữ cùng dữ liệu cho các bản. Nếu ngẫu nhiên, lưu đầu vào và cấu hình để tái hiện. Số nút là chỉ số giải thích lượng công việc, còn thời gian gồm cả chi phí chọn và xếp lựa chọn tại mỗi nút.

Một bản giảm số nút nhưng tốn nhiều thời gian tính heuristic mỗi nút có thể chậm hơn. Một bản nhanh ở ca có nghiệm chưa bảo đảm đủ nhanh khi vô nghiệm và phải duyệt nhiều hơn.

Không cần tìm một heuristic thắng ở mọi đầu vào. Cần một lựa chọn phù hợp ràng buộc, có bằng chứng thực tế và giữ được bảo đảm tính đúng. Nếu giới hạn khiến trường hợp xấu vẫn quá lớn, thay thứ tự chưa đủ làm lời giải khả thi.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Điều kiện dừng.** Bài cần bất kỳ tập con có tổng `T`. Khi đã đạt tổng và mọi lựa chọn hợp lệ, vì sao được dừng? Nếu đổi yêu cầu sang tập ít phần tử nhất, điều này còn đủ không?

**Bài 2 — Thứ tự hay tham lam.** Với `[9, 8, 7, 1]`, `T = 15`, thử số lớn trước rồi bỏ các nhánh còn lại có thể bỏ lỡ nghiệm nào? Cách quay lui đầy đủ khác ở đâu?

**Bài 3 — Cắt nhánh.** Vì sao `remaining > suffix[i]` cho phép kết luận vô nghiệm với mọi giá trị dương? Nếu cho phép số âm, tổng toàn bộ phần còn lại có luôn là cận trên của mọi tổng tập con không?

**Bài 4 — Hoàn tác.** Hàm con tìm được nghiệm, khung cha gọi `pop_back` rồi mới trả `true`. Vì sao đáp án vẫn còn nếu đã gán `answer = chosen`? Nếu `answer` chỉ là tham chiếu tới đường đi, rủi ro là gì?

**Bài 5 — Từ điển.** Chuỗi nhị phân được quyết định từ trái sang phải, luôn thử `0` trước `1` và chỉ bỏ nhánh không thể hoàn tất. Vì sao nghiệm đầu nhỏ nhất từ điển? Chọn biến theo số lựa chọn ít nhất có tự giữ chứng minh ấy không?

**Bài 6 — Tối ưu.** Với sức chứa `4`, các món `(3,5)`, `(2,3)`, `(2,3)`, phương án chọn món giá trị lớn nhất trước có thể gặp giá trị `5`. Vì sao chưa được trả kết quả tối ưu? Nghiệm tốt sớm có ích gì trong nhánh cận?

**Bài 7 — Đo lường.** Bản heuristic duyệt ít nút hơn nhưng chạy chậm hơn. Nêu một nguyên nhân có thể có và những số liệu nên giữ để giải thích thay vì kết luận phép đo chắc chắn sai.

**Bài 8 — Bộ kiểm tra.** Hai bản trả hai tập chỉ số khác nhau cùng có tổng `T`. Có phải một bản sai không? Bộ kiểm tra cần xác nhận những tính chất nào theo bài minh họa?

### Gợi ý tự đối chiếu

1. Yêu cầu bất kỳ nghiệm đã được đáp ứng. Với ít phần tử nhất, còn có thể có một nghiệm khác dùng ít vị trí hơn; phải tiếp tục hoặc có lập luận tối ưu riêng.
2. Nó có thể bỏ `8 + 7 = 15`. Quay lui chỉ ưu tiên nhánh chứa `9` trước, sau khi nhánh đó thất bại vẫn xét nhánh bỏ `9`.
3. Mọi tập con số dương có tổng không vượt tổng toàn phần còn lại. Nếu có số âm, bỏ các số âm có thể tạo tổng lớn hơn tổng toàn phần, nên cận đó không giữ cùng ý nghĩa.
4. Phép gán lưu một bản độc lập của các chỉ số. Tham chiếu tới cấu trúc tạm sẽ thấy những thay đổi khi hoàn tác và có thể mất nghiệm đã tìm.
5. Tại vị trí đầu tiên khác nhau, mọi hoàn tất của nhánh `0` đứng trước nhánh `1`; DFS xử lý các nhánh theo thứ tự ấy. Đổi thứ tự biến không tự giữ thứ tự lá theo biểu diễn đầu ra.
6. Hai món còn lại có tổng khối lượng `4`, giá trị `6`. Giá trị tốt sớm là mốc để cắt những nhánh có cận trên không thể cải thiện, nhưng cận và điều kiện dừng phải được chứng minh.
7. Tính miền, chấm điểm hoặc sắp thứ tự lựa chọn ở mỗi nút có thể đắt. Giữ số nút, số cắt, thời gian theo cùng phạm vi, cấu hình và cùng dữ liệu.
8. Không nhất thiết sai vì đề cho bất kỳ nghiệm. Kiểm tra chỉ số hợp lệ, không dùng lặp một vị trí và tổng đúng; nếu trả vô nghiệm thì cần đối chiếu sự tồn tại trên miền nhỏ.

Thứ tự lựa chọn là một công cụ để điều khiển khi nào tìm được thông tin hữu ích trong cây quay lui. Hãy giữ đầy đủ những khả năng chưa bị loại có căn cứ, dừng theo đúng yêu cầu đầu ra và quản lý trạng thái khi thoát sớm. Khi cần kết luận tối ưu hoặc thứ tự từ điển, bổ sung chứng minh tương ứng thay vì chỉ dựa vào trực giác rằng nhánh đang thử có triển vọng.