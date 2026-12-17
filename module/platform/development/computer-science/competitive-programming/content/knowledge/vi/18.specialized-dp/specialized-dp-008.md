# Phân tích số trạng thái khả đạt và cắt bỏ trạng thái dư thừa

Một bảng quy hoạch động có thể được mô tả bằng vài chỉ số, nhưng số ô trong bảng chưa cho biết đầy đủ lượng công việc cần làm. Nhiều tổ hợp chỉ số không thể xuất hiện; một số trạng thái xuất hiện được nhưng không thể hoàn thành yêu cầu; một số khác vẫn có thể hoàn thành nhưng luôn bị một trạng thái tốt hơn thay thế.

Nhận ra các nhóm này giúp giảm thời gian và bộ nhớ. Tuy nhiên, một quy tắc cắt bỏ chỉ đúng khi có lập luận rằng thông tin bị bỏ không còn ảnh hưởng đến câu trả lời của đề. Việc một trạng thái có vẻ yếu hơn, hiếm xuất hiện hoặc có điểm hiện tại thấp hơn chưa đủ để loại nó.

Bài học phân biệt các loại trạng thái, phân tích chi phí theo số trạng thái được duyệt và xây dựng một lời giải ba lô dùng biên Pareto. Các phần sau trình bày cắt theo khả năng hoàn thành, cận tối ưu, lựa chọn cấu trúc lưu và cách tạo phản ví dụ.

## 1. Bốn số lượng cần phân biệt

Giả sử trạng thái có dạng `D[i][s]`, trong đó i là số phần tử đã xử lý, s là tài nguyên đã dùng.

| Số lượng | Ý nghĩa |
|---|---|
| Miền trạng thái lý thuyết | Mọi bộ chỉ số mà định nghĩa cho phép xét |
| Số ô đã cấp phát | Những ô thực sự được lưu trong bộ nhớ |
| Số trạng thái đạt được | Những bộ chỉ số có ít nhất một lịch sử hợp lệ từ cơ sở |
| Số trạng thái còn được mở rộng | Những trạng thái được giữ để sinh các bước tiếp theo sau các phép lọc |

Bốn số này có thể khác nhau rất lớn.

Ví dụ, với n vật và sức chứa W, bảng đầy đủ có `(n + 1)(W + 1)` ô. Sau khi xét hai vật trọng lượng `5` và `9`, các tổng trọng lượng đạt được chỉ có thể là `0`, `5`, `9`, `14`, nếu chúng không vượt W. Không phải mọi số trong miền đều có một tập vật tương ứng.

Nếu vẫn cấp bảng đầy đủ rồi kiểm tra ô không khả thi bằng `continue`, bộ nhớ đã cấp không giảm. Nếu vẫn duyệt mọi s để kiểm tra, công việc quét miền cũng không biến mất, dù số phép chuyển được thực hiện có thể ít hơn.

Muốn nêu độ phức tạp theo số trạng thái thật, cần tính cả cách tìm và duyệt những trạng thái đó.

## 2. Ba lý do khác nhau để bỏ một trạng thái

### Không thể đạt từ trạng thái cơ sở

Trạng thái chưa có lịch sử hợp lệ dẫn tới thì không cần mở rộng. Ví dụ, sau khi chỉ xét một vật trọng lượng `4`, tổng `3` không đạt được.

Đây là cắt theo tính khả đạt từ đầu vào, không cần so sánh với một phương án khác.

### Đạt được nhưng không thể hoàn thành yêu cầu

Một tiền tố có thể hợp lệ nhưng không còn đủ lựa chọn để đi tới đích. Ví dụ, cần chọn đúng K phần tử, đã chọn c phần tử, còn r phần tử chưa xử lý. Nếu `c + r < K`, không có cách hoàn thành yêu cầu.

Trạng thái này có quá khứ hợp lệ nhưng tương lai không thể đáp ứng điều kiện cuối.

### Có thể hoàn thành nhưng không cần cho mục tiêu đang hỏi

Hai trạng thái cùng giai đoạn có thể có cùng tập lựa chọn còn lại, trong đó một trạng thái dùng ít tài nguyên hơn và có giá trị không kém. Với mục tiêu phù hợp, trạng thái yếu hơn không thể tạo ra giá trị tối ưu tốt hơn.

Đây là loại trạng thái bị trội. Nó không nhất thiết bất khả thi; có thể vẫn tương ứng nhiều phương án hợp lệ cần đếm trong một đề khác.

Phân biệt ba lý do giúp tránh dùng một quy tắc dành cho tối ưu để trả lời sai bài đếm hoặc bài yêu cầu chính xác.

## 3. Đếm công việc bằng trạng thái và phép chuyển

Gọi:

```text
R_i = số trạng thái đạt được ở lớp i.
K_i = số trạng thái còn giữ sau khi lọc ở lớp i.
E_i = số phép chuyển được xét từ lớp i.
```

Nếu có danh sách các trạng thái đang hoạt động và mỗi trạng thái chỉ có hai quyết định, công việc sinh ứng viên có thể theo `O(K_i)`. Nhưng nếu mọi ứng viên phải được sắp xếp, tra cứu hoặc gộp, các chi phí đó còn phải cộng thêm.

Một cách viết có ích là:

```text
Tổng thời gian = chi phí khởi tạo
              + chi phí tìm hoặc duyệt trạng thái
              + chi phí sinh chuyển
              + chi phí gộp và lọc.
```

Không chỉ lấy số trạng thái còn lại nhân với một hằng số khi bước lọc đã xét rất nhiều cặp ứng viên.

Trong đệ quy có ghi nhớ, số khóa được thăm có thể nhỏ hơn toàn bộ miền. Tài liệu [cp-algorithms: Introduction to Dynamic Programming](https://cp-algorithms.com/dynamic_programming/intro-to-dp.html) cũng phân tích thời gian bằng số bài toán con và công việc cho mỗi bài toán con, đồng thời phân biệt chi phí của mảng và các cấu trúc ánh xạ.

Một hàm chỉ tính một lần cho mỗi khóa vẫn có thể chậm nếu số khóa theo hàm mũ hoặc một khóa tạo quá nhiều chuyển.

## 4. Thu hẹp miền bằng điều kiện cấu trúc

### Số phần tử đã chọn

Sau khi xét i phần tử:

```text
0 ≤ chosen ≤ i.
```

Nếu chỉ cần chọn đúng K phần tử, có thể thêm:

```text
chosen ≤ K.
chosen + (n - i) ≥ K.
```

Các điều kiện này giới hạn miền của chỉ số chosen ở mỗi lớp. Không cần duyệt các giá trị lớn hơn số phần tử đã xét rồi kiểm tra lại trong từng phép chuyển.

### Tổng không âm

Với trọng lượng không âm, sau i phần tử:

```text
0 ≤ used ≤ tổng trọng lượng của i phần tử đầu.
```

Nếu không được vượt W, chỉ cần xét đến giá trị nhỏ hơn giữa W và tổng ấy. Giới hạn vòng lặp này có thể giảm công việc mà vẫn dùng được mảng liên tục.

### Bitmask và phần tử cuối

Nếu trạng thái đường đi bắt đầu ở đỉnh `0` là `(mask, last)`, trạng thái hợp lệ phải có bit `0` và bit `last` bật. Bỏ những bộ chỉ số sai cấu trúc trước khi xét cạnh giúp giảm phép chuyển.

Nhưng nếu vẫn cấp `n × 2^n` ô thì dung lượng bảng không giảm chỉ nhờ điều kiện bỏ qua trong vòng lặp. Cần thay cách lưu nếu muốn tiết kiệm phần đó.

### Đại lượng suy ra được

Nếu dùng cả tài nguyên đã dùng và còn lại trong khi tổng tài nguyên cố định, một đại lượng suy ra từ đại lượng kia. Số phần tử trong một bitmask cũng suy ra từ số bit `1`.

Bỏ chiều dư thừa là thay đổi về mô hình trạng thái. Sau đó vẫn cần phân tích trạng thái khả đạt trong miền mới; hai bước tối ưu này không thay thế nhau.

## 5. DP thưa: chỉ lưu những trạng thái đang có

Thay vì mảng cho mọi tổng, có thể lưu danh sách hoặc ánh xạ:

```text
Tổng tài nguyên đã dùng → giá trị tốt nhất tại tổng đó.
```

Ban đầu chỉ có trạng thái `(0, 0)`. Khi xét một vật, từ mỗi trạng thái cũ sinh:

- Bỏ vật: giữ nguyên tài nguyên và giá trị.
- Chọn vật nếu hợp lệ: tăng tài nguyên và giá trị.

Các ứng viên cùng khóa phải được gộp theo mục tiêu. Với tối đa hóa, giữ giá trị lớn nhất. Với đếm, thường phải cộng số cách theo một cách phân nhánh không trùng.

### Không sinh từ trạng thái vừa tạo trong cùng lượt 0/1

Nếu mỗi vật dùng một lần, lớp mới phải được sinh từ lớp cũ. Thêm phần tử vào cùng một cấu trúc đang duyệt có thể làm trạng thái mới được mở rộng ngay, dùng lại vật hiện tại. Với một số cấu trúc, thao tác ấy còn có thể làm mất hiệu lực bộ lặp.

Dùng danh sách đích riêng hoặc chụp nguồn rõ ràng. Không coi việc dùng bảng băm là đã giải quyết thứ tự cập nhật.

### Độ thưa không phải tính chất cố định

Sau vài vật đầu, số tổng đạt được có thể rất nhỏ. Sau nhiều vật, chúng có thể phủ gần hết miền `0..W`. Khi ấy mảng có thể nhanh hơn ánh xạ vì không cần lưu khóa, tính băm hoặc cấp phát từng phần tử.

Nếu trọng lượng nguyên không âm, sau i vật:

```text
R_i ≤ min(W + 1, 2^i).
```

Mỗi tập con chỉ tạo một tổng, nhưng nhiều tập con có thể tạo cùng tổng. Đây là cận trên; không phải mọi đầu vào đều đạt cận đó.

## 6. Bài toán chính: tối đa hóa giá trị với biên Pareto

### Đề bài

Có n vật. Vật i có trọng lượng nguyên dương `weight[i]` và giá trị không âm `value[i]`. Mỗi vật được chọn tối đa một lần.

Chọn một tập vật có tổng trọng lượng không vượt W sao cho tổng giá trị lớn nhất. Được phép chọn tập rỗng. Chỉ cần in giá trị lớn nhất, không cần đếm hoặc in tập vật.

Ràng buộc:

```text
0 ≤ n ≤ 200
0 ≤ W ≤ 200000
1 ≤ weight[i] ≤ 10^9
0 ≤ value[i] ≤ 10^9
```

Đầu vào gồm `n W`, tiếp theo là n dòng, mỗi dòng chứa trọng lượng và giá trị một vật.

Ví dụ:

```text
Input
3 7
2 4
3 3
4 7

Output
11
```

Chọn vật thứ nhất và thứ ba, tổng trọng lượng `6`, tổng giá trị `11`.

Bài ba lô 0/1 cũng có lời giải mảng theo sức chứa với thời gian `O(nW)`; có thể tham khảo định nghĩa và phép chuyển tại [cp-algorithms: Knapsack Problem](https://cp-algorithms.com/dynamic_programming/knapsack.html). Ở đây ta dùng cùng bài toán để quan sát những trạng thái đạt được nhưng không cần giữ cho mục tiêu tối ưu.

## 7. Quan hệ trội giữa hai trạng thái cùng lớp

Sau khi xét cùng i vật, biểu diễn một tiền tố bằng cặp:

```text
(weight, value).
```

Trạng thái A trội B nếu:

```text
weight_A ≤ weight_B
value_A ≥ value_B
```

và ít nhất một bất đẳng thức nghiêm, hoặc hai cặp hoàn toàn bằng nhau và chỉ cần giữ một đại diện cho mục tiêu giá trị tối ưu.

Tại sao có thể bỏ B?

Lấy bất kỳ tập vật còn lại nào có thể ghép vào B. Nó nằm trong cùng phần hậu tố chưa xử lý, nên cũng có sẵn để ghép vào A. Vì A không nặng hơn B, tổng trọng lượng mới của A không vượt tổng của B. Vì A có giá trị không nhỏ hơn B, giá trị sau khi thêm cùng tập vật cũng không nhỏ hơn.

Do đó, mọi cách hoàn thành B đều có một cách hoàn thành từ A không kém. B không cần để tìm giá trị tối ưu.

Lưu những cặp không bị trội là một dạng DP theo danh sách trạng thái, được trình bày trong [chương về quy hoạch động do University of Waterloo lưu trữ](https://www.math.uwaterloo.ca/~bico/papers/comp_chapterDP.pdf). Bài này triển khai phép lọc bằng cách trộn các danh sách đã có thứ tự.

### Hai trạng thái không so sánh được

```text
A = (2, 4)
B = (4, 7)
```

A nhẹ hơn nhưng có giá trị thấp hơn. Không trạng thái nào trội trạng thái kia. Nếu về sau có một vật nặng và giá trị cao, phần sức chứa còn lại của A có thể hữu ích. Nếu không, B có thể cho giá trị lớn hơn.

Chỉ giữ trạng thái có giá trị lớn nhất hiện tại sẽ làm mất những lựa chọn như A.

## 8. Theo dõi quá trình lọc trong ví dụ

Ban đầu:

```text
F_0 = {(0, 0)}.
```

Sau vật `(2, 4)`:

```text
F_1 = {(0, 0), (2, 4)}.
```

Sau vật `(3, 3)`, các ứng viên là:

```text
(0, 0): không chọn gì.
(2, 4): chỉ chọn vật đầu.
(3, 3): chỉ chọn vật thứ hai.
(5, 7): chọn cả hai.
```

Cặp `(3, 3)` bị `(2, 4)` trội, nên:

```text
F_2 = {(0, 0), (2, 4), (5, 7)}.
```

Xét vật `(4, 7)`, giữ trạng thái cũ và tạo các trạng thái chọn mới không vượt W:

```text
Cũ:       (0, 0), (2, 4), (5, 7).
Chọn mới: (4, 7), (6, 11).
```

Từ `(5, 7)` không chọn thêm được vì trọng lượng thành `9 > 7`.

Sau khi trộn theo trọng lượng:

```text
(0, 0), (2, 4), (4, 7), (5, 7), (6, 11).
```

`(5, 7)` bị `(4, 7)` trội. Biên cuối:

```text
F_3 = {(0, 0), (2, 4), (4, 7), (6, 11)}.
```

Giá trị tốt nhất là `11`. Những trạng thái bị bỏ vẫn có thể mô tả các tập vật hợp lệ; chúng bị loại vì không cần cho câu hỏi tối ưu đang xét.

## 9. Tính chất của danh sách không bị trội

Giữ danh sách theo trọng lượng tăng nghiêm ngặt. Sau khi lọc, giá trị cũng tăng nghiêm ngặt.

- Với cùng trọng lượng, chỉ cần giữ giá trị lớn nhất.
- Nếu một cặp nặng hơn có giá trị không lớn hơn một cặp phía trước, nó bị cặp phía trước trội.
- Vì vậy, mỗi cặp được giữ sau phải có giá trị lớn hơn mọi cặp đã giữ trước.

Để lọc một danh sách đã sắp theo trọng lượng:

1. Gộp các cặp cùng trọng lượng bằng lấy giá trị lớn nhất.
2. Quét từ nhẹ đến nặng.
3. Chỉ giữ cặp có giá trị lớn hơn giá trị tốt nhất đã thấy.

Sau khi lọc, giá trị của phần tử cuối là giá trị lớn nhất trên toàn bộ biên. Phần tử cuối không nhất thiết dùng hết sức chứa; bài chỉ yêu cầu không vượt W.

### Vì sao không cần sắp xếp lại từ đầu mỗi lượt?

Danh sách cũ đã tăng theo trọng lượng. Khi chọn cùng một vật `(w, v)` cho mỗi trạng thái cũ, mọi trọng lượng tăng cùng w, nên danh sách mới tạo cũng có thứ tự.

Có thể trộn hai danh sách bằng hai con trỏ, đồng thời gộp trọng lượng trùng và loại trạng thái bị trội. Công việc theo tổng độ dài hai danh sách, thay vì sắp xếp toàn bộ ứng viên với chi phí logarithm.

## 10. Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

struct State {
    long long weight;
    long long value;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    long long capacity;
    std::cin >> n >> capacity;

    std::vector<State> frontier = {{0, 0}};

    for (int item = 0; item < n; ++item) {
        long long weight, value;
        std::cin >> weight >> value;

        if (weight > capacity) {
            continue;
        }

        std::vector<State> shifted;
        shifted.reserve(frontier.size());

        for (const State& state : frontier) {
            if (state.weight > capacity - weight) {
                break;
            }
            shifted.push_back({state.weight + weight,
                               state.value + value});
        }

        std::vector<State> next;
        next.reserve(frontier.size() + shifted.size());

        std::size_t a = 0;
        std::size_t b = 0;

        while (a < frontier.size() || b < shifted.size()) {
            State candidate;

            if (b == shifted.size() ||
                (a < frontier.size() &&
                 frontier[a].weight < shifted[b].weight)) {
                candidate = frontier[a++];
            } else if (a == frontier.size() ||
                       shifted[b].weight < frontier[a].weight) {
                candidate = shifted[b++];
            } else {
                candidate = {
                    frontier[a].weight,
                    std::max(frontier[a].value, shifted[b].value)
                };
                ++a;
                ++b;
            }

            if (next.empty() || candidate.value > next.back().value) {
                next.push_back(candidate);
            }
        }

        frontier.swap(next);
    }

    std::cout << frontier.back().value << '\n';
    return 0;
}
```

### Những điều bảo đảm cài đặt đúng nghĩa

- Cả hai danh sách nguồn đều tăng nghiêm ngặt theo trọng lượng; mỗi danh sách có tối đa một cặp cho mỗi trọng lượng.
- Nhánh trọng lượng bằng nhau lấy giá trị lớn nhất trước khi lọc theo quan hệ trội.
- Tất cả trạng thái chọn vật mới được sinh từ frontier cũ. Không mở rộng lại phần tử vừa tạo, nên mỗi vật chỉ dùng một lần.
- Có thể dừng tạo shifted khi vượt sức chứa vì trọng lượng cũ đã tăng dần và vật có trọng lượng dương.
- Tập rỗng `(0, 0)` luôn còn, nên frontier không rỗng, kể cả khi không vật nào chọn được.
- Một vật nặng hơn W được đọc đầy đủ rồi bỏ qua; nó không thể xuất hiện trong lời giải của bài này.
- Tổng giá trị tối đa không vượt `200 × 10^9 = 2 × 10^11`, nên dùng `long long`.

Điều kiện `candidate.value > next.back().value` dùng dấu nghiêm. Nếu giá trị bằng nhau, cặp mới nặng hơn hoặc bằng một cặp đã giữ, nên không cần giữ thêm cho mục tiêu chỉ tìm giá trị lớn nhất.

## 11. Chứng minh phép lọc không làm mất đáp án

Ta duy trì hai bất biến sau mỗi vật:

1. Mỗi cặp được giữ là một tập con thật sự hợp lệ của những vật đã xét.
2. Với mọi tập con hợp lệ của những vật đã xét, có ít nhất một cặp được giữ dùng không nhiều trọng lượng hơn và có giá trị không nhỏ hơn nó.

**Cơ sở.** Trước khi xét vật nào, chỉ có tập rỗng `(0, 0)`, cả hai điều kiện đều đúng.

**Sinh ứng viên.** Mỗi cặp cũ có nhánh bỏ vật và, nếu vừa sức chứa, nhánh chọn vật. Các cặp được tạo đều hợp lệ vì vật hiện tại chưa nằm trong tiền tố.

Xét một tập con hợp lệ bất kỳ ở lớp mới. Nếu bỏ vật hiện tại, phần còn lại được một cặp cũ đại diện không kém theo giả thiết. Nếu chọn vật, bỏ nó ra rồi thay phần tiền tố bằng cặp cũ không kém. Cặp thay thế nhẹ hơn hoặc bằng, nên vẫn có thể thêm vật hiện tại; giá trị sau khi thêm vẫn không kém.

**Lọc.** Mỗi cặp bị loại có một cặp không nặng hơn và có giá trị không thấp hơn được giữ hoặc được một cặp còn tốt hơn thay thế. Quét theo trọng lượng với giá trị tốt nhất tăng dần bảo đảm luôn còn một đại diện không kém.

Hai bất biến tiếp tục đúng. Cuối cùng, mọi tập con hợp lệ được đại diện bởi một cặp không kém trong frontier, trong khi mọi cặp frontier cũng là một tập con thật. Vì vậy giá trị lớn nhất của frontier đúng bằng đáp án bài toán.

## 12. Độ phức tạp theo kích thước biên

Gọi `K_i` là số cặp được giữ sau i vật. Mỗi lượt:

- Duyệt tối đa `K_(i-1)` cặp để tạo danh sách chọn mới.
- Trộn hai danh sách có tổng độ dài tối đa `2K_(i-1)`.
- Lọc trực tiếp trong khi trộn.

Thời gian tổng là:

```text
O(n + tổng K_i với i từ 0 đến n - 1).
```

Với trọng lượng nguyên nằm trong `0..W`, mỗi trọng lượng có tối đa một cặp được giữ:

```text
K_i ≤ R_i ≤ min(W + 1, 2^i).
```

Vì vậy, ở ràng buộc đề mẫu, có cận xấu nhất `O(n(W + 1))` và bộ nhớ phụ `O(W + 1)`. Phân tích theo K cho biết cách cài đặt có thể dùng ít công việc hơn khi frontier nhỏ, nhưng không khẳng định luôn nhanh hơn DP mảng theo một hệ số cố định.

Tại một thời điểm có frontier cũ, danh sách shifted và danh sách next. Bộ nhớ phụ theo bậc là `O(max K_i)`, với hằng số gồm nhiều danh sách và dung lượng đã reserve. Không chỉ tính các phần tử đang nằm trong frontier cuối cùng.

### Khi sức chứa rất lớn

Thuật toán vẫn đúng về mặt mô hình khi tăng W và kiểu số đủ rộng, nhưng số cặp giữ lại có thể bùng nổ. Không thể vì dùng danh sách thưa mà khẳng định vượt qua mọi giới hạn sức chứa.

Ví dụ lấy các vật:

```text
weight[i] = value[i] = 2^i
W = 2^n - 1.
```

Mỗi tổng trọng lượng có một tổng giá trị bằng chính nó. Cặp nhẹ hơn luôn có giá trị thấp hơn, nên không cặp nào trội cặp khác. Sau n vật có thể có `2^n` cặp.

Trong trường hợp đó, số trạng thái còn giữ vẫn theo hàm mũ. Cần lựa chọn thuật toán dựa vào ràng buộc thật, chẳng hạn miền giá trị nhỏ hoặc số vật phù hợp một hướng giải khác.

## 13. Điều kiện so sánh trạng thái: phải có cùng tương lai

Quan hệ trội ở bài mẫu chỉ được dùng giữa các trạng thái sau khi đã xử lý cùng một tiền tố vật.

Hai trạng thái ở hai lớp khác nhau không có cùng danh sách vật còn lại. Dù một cặp nhẹ hơn và giá trị cao hơn, nó có thể đã sử dụng một vật mà trạng thái kia còn có thể chọn tiếp. Không được gộp chúng chỉ dựa trên cặp trọng lượng, giá trị mà bỏ lớp logic.

Nếu có nhiều chỉ số phụ, chỉ so sánh các trạng thái có cùng điều kiện tương lai cần thiết. Ví dụ, các trạng thái có số lần dùng quyền đặc biệt khác nhau có thể không thay thế được cho nhau.

### Trội giữa trạng thái không có nghĩa trội giữa vật

Giả sử có hai vật:

```text
A = (2, 3)
B = (3, 2)
W = 5.
```

Vật A nhẹ hơn và có giá trị cao hơn B. Nhưng trong bài 0/1, không được vì vậy xóa B khỏi đầu vào. Chọn cả hai cho giá trị `5`, tốt hơn chỉ chọn A được `3`.

Lập luận thay B bằng A thất bại khi A đã được chọn rồi: không có thêm một bản A để thay. Trong khi đó, hai trạng thái cùng lớp có cùng các vật hậu tố chưa xử lý, nên phép thay tiền tố bằng trạng thái không kém có cơ sở.

## 14. Những mục tiêu làm quy tắc trội thay đổi

### Bắt buộc tổng trọng lượng đúng bằng W

Một trạng thái nhẹ hơn không luôn thay thế được trạng thái nặng hơn. Ví dụ, ở lớp cuối có:

```text
A = (3, 10)
B = (4, 9)
W = 4 và phải đạt đúng trọng lượng 4.
```

Theo tiêu chí của bài không vượt sức chứa, A trội B. Nhưng A không đáp ứng yêu cầu đúng trọng lượng, còn B có đáp ứng. Xóa B làm mất lời giải.

Muốn dùng cắt trội trong bài chính xác, cần một lập luận khác phù hợp những phần có thể bù thêm, không giữ nguyên tiêu chí của bài mẫu.

### Đếm tất cả phương án

Hai tiền tố có cùng trọng lượng và giá trị nhưng khác tập chỉ số có thể là hai phương án cần đếm. Gộp bằng lấy một đại diện làm mất số cách nếu không lưu số lượng phù hợp.

### Đếm số phương án tối ưu

Ngay cả khi chỉ đếm tối ưu, trạng thái nặng hơn có cùng giá trị vẫn có thể đóng góp một phương án tối ưu khác.

Ví dụ hai vật `(2, 5)`, `(3, 5)`, W bằng `3`. Hai cách chọn riêng từng vật đều đạt giá trị tối ưu `5`. Nếu chỉ giữ `(2, 5)` và loại `(3, 5)`, giá trị tối ưu còn đúng nhưng số phương án tối ưu bị thiếu.

### Có tiêu chí phụ

Nếu cần giá trị lớn nhất rồi trong số đó tối thiểu hóa số vật, trạng thái hoặc giá trị lưu cần phản ánh tiêu chí thứ hai. Quy tắc trội phải bảo toàn cả thứ tự ưu tiên đó.

Một phép cắt an toàn cho câu trả lời số học không tự bảo toàn mọi yêu cầu truy vết, đếm hay thứ tự từ điển.

## 15. Cắt những trạng thái không thể hoàn thành đích

Xét bài chọn mỗi phần tử không âm tối đa một lần để đạt tổng đúng bằng T. Sau khi xét i phần tử, tổng hiện tại là s. Gọi `remainingSum[i]` là tổng tất cả phần tử còn lại.

Các điều kiện cần để hoàn thành gồm:

```text
s ≤ T.
s + remainingSum[i] ≥ T.
```

Nếu s đã vượt T, thêm số không âm không thể làm nó giảm. Nếu lấy tất cả phần còn lại vẫn chưa đủ T, không cách chọn nào khác có thể đạt.

Điều kiện thứ hai không nói rằng cứ đủ tổng là có lời giải. Ví dụ còn một phần tử `6`, cần bù `4`, thì tổng phần còn lại lớn hơn `4` nhưng không tạo được đúng phần thiếu.

Có thể thêm điều kiện ước chung lớn nhất của các trọng lượng còn lại: phần cần bù phải chia hết cho gcd đó. Khi không còn trọng lượng dương nào, cần xử lý riêng trường hợp gcd bằng `0`: chỉ phần thiếu bằng `0` mới đạt được bằng cách không chọn thêm gì.

Đây vẫn chỉ là những điều kiện cần, trừ khi có thêm cấu trúc đặc biệt. Nhiều phép lọc cần có thể kết hợp mà không biến thành một chứng minh đủ.

### Nếu có số âm

Tổng hiện tại vượt T chưa chắc vô dụng: có thể chọn một số âm để quay về. Nếu muốn dùng khoảng, cần cận dưới và cận trên thật sự cho phần cộng thêm, chẳng hạn tổng các số âm còn lại và tổng các số dương còn lại.

Mọi quy tắc dựa trên tính đơn điệu của tài nguyên phải được xem lại khi phép chuyển có thể làm tài nguyên giảm hoặc hoàn lại ngân sách.

## 16. Kết hợp khả đạt từ đầu và khả năng tới đích

Trong một đồ thị trạng thái không có chu trình, một trạng thái đóng góp vào lời giải chỉ khi:

```text
Có đường từ một trạng thái cơ sở tới nó.
Và có đường từ nó tới ít nhất một trạng thái kết thúc hợp lệ.
```

Có thể đánh dấu từ cơ sở theo chiều thuận, rồi đánh dấu ngược từ các trạng thái kết thúc. Chỉ những đỉnh thuộc giao hai tập mới nằm trên một đường cơ sở tới đích.

Tư duy này có ích khi đồ thị trạng thái có nhiều phần không liên quan. Tuy nhiên, nếu phải xây toàn bộ một đồ thị rất lớn chỉ để làm hai lượt đánh dấu, công việc và bộ nhớ xây đồ thị vẫn tồn tại. Cách cắt tốt cần cân nhắc chi phí phát hiện trạng thái vô ích.

Với trạng thái có điều kiện tài nguyên hoặc tập đã chọn, khả năng tới đích phải được xác định ở đúng mức trạng thái. Việc một đỉnh đồ thị gốc có đường đến đích không bảo đảm trạng thái hiện tại có thể đi đường đó khi nhiều đỉnh đã bị cấm dùng lại.

## 17. Cắt bằng cận tối ưu và đáp án đã biết

Một loại cắt khác dùng một phương án đầy đủ đã tìm được làm mốc.

Với tối đa hóa, gọi L là giá trị của một phương án đầy đủ hợp lệ đã biết. Với một trạng thái, tính U sao cho mọi cách hoàn thành từ nó đều có giá trị không vượt U.

Nếu:

```text
U ≤ L,
```

thì trạng thái ấy không thể tạo ra giá trị tốt hơn L. Có thể bỏ khi chỉ cần giá trị lớn nhất.

Một cận trên đơn giản cho ba lô giá trị không âm là:

```text
U = giá trị tiền tố + tổng giá trị của mọi vật còn lại.
```

Nó bỏ qua giới hạn sức chứa nên lạc quan, nhưng vẫn là cận trên đúng. Cận có thể quá lỏng để giúp nhiều; độ chặt và chi phí tính cận phải được cân nhắc.

### Nếu cần đếm những phương án hòa tối ưu

Khi `U == L`, vẫn có thể có các phương án khác đạt đúng giá trị L. Cắt chúng làm mất số cách. Nếu đếm mọi phương án tối ưu, điều kiện cắt và cách tổng hợp phải bảo toàn các nhánh hòa, thường chỉ có thể bỏ theo cận giá trị khi `U < L` trong lập luận này.

### Cận phải đúng chiều

Đối với tối đa hóa, cần cận trên lạc quan. Một ước lượng có thể thấp hơn giá trị thật không đủ an toàn để cắt. Đối với tối thiểu hóa, vai trò đảo lại: cần cận dưới cho giá trị hoàn thành và một phương án đầy đủ hợp lệ làm cận trên hiện có.

Không gọi một giá trị tham lam là cận theo hướng mong muốn nếu chưa chứng minh bất đẳng thức.

### Không ghi nhớ kết quả bị cắt như một đáp án chính xác

Một nhánh bị bỏ vì không thể cải thiện đáp án toàn cục chưa chắc là một bài toán con không khả thi hoặc có giá trị tối ưu bằng một dấu hiệu đặc biệt.

Nếu khóa ghi nhớ không chứa giá trị tiền tố mà phép cắt sử dụng, cùng một khóa có thể xuất hiện trong một ngữ cảnh tiền tố khác. Lưu một kết quả cắt phụ thuộc ngữ cảnh như thể đó là đáp án chính xác của khóa có thể gây sai.

Cần phân biệt giá trị bài toán con đã tính đúng với kết luận tạm thời rằng một lần mở rộng cụ thể không cần cho mục tiêu toàn cục.

## 18. Chọn cấu trúc lưu theo mật độ và phép toán cần làm

| Cấu trúc | Phù hợp khi | Chi phí cần tính thêm |
|---|---|---|
| Mảng liên tục | Miền chỉ số vừa phải, nhiều trạng thái hoạt động | Khởi tạo và quét cả miền nếu không có danh sách hoạt động |
| Vector có thứ tự | Sinh được danh sách có thứ tự, gộp theo khóa hoặc lọc Pareto | Chi phí trộn hoặc sắp xếp, dung lượng tạm |
| Cây ánh xạ | Khóa thưa, cần tra cứu có thứ tự | Chi phí logarithm, lưu khóa và nút |
| Bảng băm | Khóa thưa, chủ yếu tra cứu hoặc gộp theo khóa | Chi phí kỳ vọng, bộ nhớ phần phụ, cấp phát và băm |
| Danh sách trạng thái hoạt động kèm mảng | Miền cấp được nhưng mỗi lớp chỉ có ít khóa được chạm | Quản lý dấu đã chạm, tránh ghi trùng và xóa dữ liệu đúng lớp |

Thay mảng bằng bảng băm không làm số trạng thái toán học ít hơn. Nếu trạng thái phủ gần hết miền, bảng băm có thể tốn bộ nhớ và thời gian hơn mảng.

Một cách kết hợp là dùng mảng giá trị nhưng chỉ ghi nhận các chỉ số được chạm vào một vector. Sau mỗi lớp, xóa hoặc đánh dấu lại đúng những ô đó. Cần bảo đảm mỗi khóa chỉ được thêm vào danh sách một lần và các phép gộp vẫn được thực hiện đầy đủ.

Khi dùng ánh xạ cho memoization, phân biệt thao tác kiểm tra có khóa với thao tác truy cập có thể tự chèn một giá trị mặc định. Việc kiểm tra vô tình tạo khóa làm số phần tử tăng, đồng thời giá trị mặc định có thể bị hiểu nhầm là một kết quả đã tính.

## 19. Chuẩn hóa miền và giới hạn của nén tọa độ

Nếu mọi trọng lượng đều là bội của một số dương g, có thể chia trọng lượng cho g.

- Với giới hạn không vượt W, sức chứa mới là `floor(W / g)`.
- Với đích đúng T, nếu T không chia hết cho g thì không thể đạt; nếu chia hết thì chia cả đích.

Đây là phép biến đổi bảo toàn phép cộng nhờ quan hệ số học cụ thể, có thể giảm miền trạng thái trước khi chọn cấu trúc lưu.

Ngược lại, nén các giá trị thành thứ hạng không tự bảo toàn phép cộng. Ví dụ các trọng lượng `10`, `100` được gán các hạng nhỏ không có nghĩa tổng hai hạng tương ứng với trọng lượng `20`.

Có thể dùng ánh xạ để lưu các tổng thật sự đã xuất hiện, nhưng các phép chuyển vẫn phải tính trên giá trị trọng lượng thật hoặc một phép biến đổi có chứng minh bảo toàn. Không cộng các chỉ số nén chỉ vì chúng thay thế được giá trị trong những bài chỉ cần so sánh thứ tự.

## 20. Đo những gì để hiểu hiệu quả cắt trạng thái?

Trong chương trình thử nghiệm của người học, có thể ghi lại cho từng lớp:

```text
Số trạng thái trước khi sinh.
Số ứng viên vừa tạo.
Số khóa khác nhau sau gộp.
Số trạng thái còn lại sau lọc trội hoặc lọc khả thi.
Số phép chuyển đã kiểm tra.
```

Các con số này giải thích việc giảm đến từ đâu. Frontier nhỏ ở lớp cuối không có nghĩa các lớp trước đều nhỏ; thời gian và bộ nhớ cực đại phụ thuộc toàn bộ quá trình.

Nên dùng các nhóm dữ liệu có tính chất khác nhau:

- Trọng lượng trùng nhiều, dễ gộp cùng khóa.
- Có nhiều trạng thái nặng hơn nhưng không có thêm giá trị, dễ bị trội.
- Giá trị tăng cùng trọng lượng, ít trạng thái bị trội.
- Miền tổng dần trở nên dày.
- Vật quá nặng để chọn.

Nếu cần đo thời gian, dùng cùng điều kiện biên dịch và đầu vào gần giới hạn. Không kết luận ưu thế chung chỉ từ một ca có rất nhiều trạng thái bị cắt.

Không để dữ liệu chẩn đoán lẫn vào đầu ra chính thức khi nộp bài.

## 21. Kiểm thử tính an toàn của phép lọc

### Các ca cho chương trình Pareto

| Dữ liệu | Đáp án | Điều cần kiểm tra |
|---|---:|---|
| Không có vật | 0 | Tập rỗng và frontier không rỗng |
| W bằng 0, mọi trọng lượng dương | 0 | Không tạo trạng thái quá sức chứa |
| Một vật `(2, 3)`, W bằng 4 | 3 | Không dùng lại vật hiện tại |
| Hai vật `(2, 3)`, W bằng 4 | 6 | Hai vật trùng thuộc tính vẫn được chọn riêng |
| Vật `(2, 5)` và `(2, 7)`, W bằng 2 | 7 | Gộp cùng trọng lượng bằng giá trị tốt nhất |
| Vật `(2, 5)` và `(3, 5)`, W bằng 3 | 5 | Loại cặp nặng hơn có giá trị bằng nhau |
| Vật `(2, 3)` và `(3, 2)`, W bằng 5 | 5 | Không xóa vật đầu vào chỉ vì thuộc tính bị trội |
| Mọi giá trị bằng 0 | 0 | Nhiều cặp bị trạng thái rỗng trội |
| Ví dụ ba vật của bài | 11 | Lọc ở nhiều lớp và ghép phần tiếp tục |

### Đối chiếu bằng lời giải đơn giản

Với n nhỏ, vét cạn mọi tập con, tính tổng trọng lượng và giá trị, rồi lấy giá trị lớn nhất trong các tập không vượt W.

So sánh thêm với DP mảng theo sức chứa. Nếu bản mảng và vét cạn đồng ý nhưng bản Pareto khác, tập trung vào:

```text
Hai danh sách có còn đúng thứ tự không?
Đã gộp hết các cặp cùng trọng lượng chưa?
Có dùng trạng thái mới làm nguồn chọn lại cùng vật không?
Dấu so sánh trong bước loại trội có đúng không?
```

### Các quan hệ phụ hữu ích

Trong đúng bài mẫu:

- Hoán đổi thứ tự các vật không đổi đáp án cuối, dù kích thước các frontier trung gian có thể đổi.
- Tăng W không làm giá trị tối ưu giảm.
- Thêm một vật không chọn được do quá nặng không đổi đáp án.
- Frontier được giữ tăng nghiêm ngặt theo cả trọng lượng và giá trị.
- Không cặp nào vượt W, và cặp rỗng luôn có đại diện.

Các quan hệ trên hỗ trợ tìm lỗi nhưng không thay thế chứng minh. Những quy trình được nêu là hướng dẫn thực hành; bài không đưa ra kết quả chạy trên một hệ thống chấm hoặc số đo hiệu năng của mã mẫu.

## 22. Đọc kết quả chấm và chọn giả định cần kiểm tra

| Biểu hiện | Điểm cần xem trước |
|---|---|
| Đáp án tối ưu bị nhỏ hơn tham chiếu | Có cắt theo một điều kiện chỉ có vẻ hợp lý nhưng không bảo toàn mọi phần tiếp tục không? |
| Đúng giá trị nhưng sai số cách | Có gộp hoặc loại các phương án khác nhau theo quy tắc chỉ dành cho tối ưu không? |
| Sai khi phải đạt đúng tài nguyên | Có dùng quan hệ trội của bài không vượt giới hạn không? |
| Sai sau khi đổi thứ tự dữ liệu | Phép thay tiền tố có cùng tập lựa chọn tương lai không? Có xóa vật đầu vào sai không? |
| Time Limit Exceeded dù ít trạng thái cuối | Có lớp trung gian rất lớn, quét miền dày hoặc lọc bằng mọi cặp không? |
| Memory Limit Exceeded với cấu trúc thưa | Có quá nhiều khóa thật, bản sao lớp, dữ liệu tạm hoặc phần phụ của từng phần tử không? |
| Sai chỉ ở giá trị lớn | Kiểu dữ liệu của tổng, phép cộng và dấu hiệu không khả thi có phù hợp không? |

Một phép cắt mạnh nhưng không đúng có thể chạy rất nhanh và cho đáp án nhỏ hơn tối ưu. Tốc độ không phải bằng chứng cho tính an toàn của quy tắc.

Nếu lỗi xuất hiện sau khi thêm một phép lọc, đối chiếu trạng thái đầu tiên bị bỏ trong một ca nhỏ và hỏi: lời giải tham chiếu có cần đi qua nó không, và trạng thái thay thế đã được chứng minh có thể hoàn thành cùng phần còn lại hay chưa?

## 23. Bài tập tự luyện

### Bài 1: lọc một frontier

Các cặp cùng lớp, đều không vượt sức chứa, là:

```text
(0, 0), (2, 4), (3, 3), (4, 7), (5, 7), (6, 11), (6, 9).
```

Hãy gộp cùng trọng lượng rồi loại những cặp bị trội theo mục tiêu của bài mẫu.

### Bài 2: cắt theo số phần tử còn lại

Cần chọn đúng K bằng 5 phần tử trong tổng số n bằng 8. Sau khi xét i bằng 6 phần tử, trạng thái đã chọn c bằng 2 phần tử.

Trạng thái có thể hoàn thành không? Viết điều kiện tổng quát rồi giải thích nó là điều kiện cần hay đã đủ trong mọi bài có thêm ràng buộc khác.

### Bài 3: frontier có thể rất lớn

Có bốn vật với trọng lượng và giá trị lần lượt cùng bằng `1`, `2`, `4`, `8`; W bằng `15`.

- Có bao nhiêu cặp không bị trội sau khi xét hết?
- Vì sao mỗi cặp nhẹ hơn không trội cặp nặng hơn?
- Nếu tăng số vật theo cùng mẫu, số cặp tăng thế nào?

### Bài 4: quy tắc cắt phụ thuộc mục tiêu

Có hai vật `(2, 5)`, `(3, 5)`, W bằng `3`.

- Giá trị tối ưu là bao nhiêu?
- Có bao nhiêu tập chỉ số đạt giá trị đó?
- Vì sao chỉ giữ cặp nhẹ hơn vẫn đúng cho câu hỏi đầu nhưng chưa đủ cho câu hỏi sau?

### Bài 5: cận tối ưu

Trong một bài tối đa hóa, đã có phương án hợp lệ giá trị L bằng `30`. Một trạng thái có cận trên hoàn thành U bằng `30`.

Có thể bỏ nó khi chỉ cần giá trị tối ưu không? Nếu cần đếm mọi phương án tối ưu thì điều gì còn có thể nằm trong nhánh đó?

### Gợi ý tự đối chiếu

**Bài 1.** Giữ `(0, 0)`, `(2, 4)`, `(4, 7)`, `(6, 11)`. Cặp `(6, 9)` bị cặp cùng trọng lượng có giá trị `11` thay thế; `(3, 3)` và `(5, 7)` bị các cặp nhẹ hơn trội.

**Bài 2.** Chỉ còn hai phần tử, nên nhiều nhất chọn được `2 + 2 = 4`, không đủ 5. Điều kiện cần là `c ≤ K` và `c + (n - i) ≥ K`; khi có các ràng buộc khác, thỏa chúng chưa bảo đảm có phương án.

**Bài 3.** Có `16` cặp `(s, s)` với s từ `0` đến `15`. Cặp nhẹ hơn cũng có giá trị thấp hơn, nên không trội. Với n vật theo lũy thừa hai và sức chứa đủ lớn, có thể có `2^n` cặp.

**Bài 4.** Giá trị tối ưu là `5`, có hai tập một phần tử đạt được. Bỏ cặp `(3, 5)` không thay giá trị tốt nhất nhưng làm mất một tập chỉ số cần đếm.

**Bài 5.** Có thể bỏ nếu chỉ cần giá trị lớn nhất vì nhánh không thể vượt phương án đã biết. Nếu đếm tối ưu, nhánh vẫn có thể chứa những phương án khác cùng giá trị `30`, nên không được loại chỉ bằng phép so sánh hòa đó.

Phân tích trạng thái hiệu quả cần đi cùng hai câu hỏi: có bao nhiêu trạng thái thực sự phải xử lý, và lý do toán học nào cho phép bỏ những trạng thái khác? Khi trả lời rõ cả hai, ta có thể chọn cấu trúc lưu và phép cắt phù hợp mà vẫn giữ được một lời giải đúng trong giới hạn tài nguyên.