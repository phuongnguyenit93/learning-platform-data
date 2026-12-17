# Biến đổi tương đương và quy bài toán về mô hình quen thuộc

Một đề lập trình thường được kể bằng ngôn ngữ của lịch làm việc, trò chơi, bản đồ hoặc các thao tác trên dữ liệu. Thuật toán quen thuộc lại làm việc trên những mô hình như tổng tiền tố, đồ thị, tập con hoặc trạng thái quy hoạch động. Bước nối giữa hai phía là một **phép biến đổi có chứng minh**.

Mục tiêu không chỉ là làm đề trông giống một bài đã biết. Bạn cần xác định chính xác đối tượng mới đại diện cho điều gì, vì sao phương án hợp lệ được giữ và đáp án gốc được khôi phục thế nào. Một phép biến đổi đúng có thể giảm mạnh công việc; một phép biến đổi làm mất thông tin có thể dẫn đến thuật toán rất nhanh nhưng giải một bài khác.

## 1. Biến đổi biểu thức và quy về mô hình

Có thể phân biệt hai mức thường gặp:

- **Biến đổi biểu thức:** viết lại cùng một điều kiện bằng một công thức tương đương, như chuyển tổng đoạn thành hiệu hai tổng tiền tố.
- **Quy về mô hình:** biểu diễn các đối tượng và hành động của bài bằng một cấu trúc chuẩn, như dùng đỉnh cho trạng thái và cạnh cho một bước di chuyển.

Hai mức thường kết hợp. Một biểu thức về dãy có thể dẫn đến bài đếm cặp; bài đếm cặp lại được giải bằng tần suất hoặc bảng tra cứu.

Một chuỗi lập luận rõ có dạng:

```text
Đặc tả gốc
    → biểu diễn mới
    → quan hệ tương đương hoặc bảo toàn mục tiêu
    → thuật toán cho mô hình mới
    → chuyển kết quả về đầu ra gốc
```

Không nên bắt đầu từ tên thuật toán rồi ép mọi chi tiết của đề vào nó. Hãy bắt đầu từ các đối tượng, điều kiện và đại lượng cần tìm.

## 2. Cần bảo toàn điều gì?

Tùy loại yêu cầu, phép biến đổi phải giữ những thông tin khác nhau.

| Yêu cầu gốc | Điều cần chứng minh |
| --- | --- |
| Có tồn tại phương án không? | Có phương án ở bài gốc khi và chỉ khi có phương án tương ứng ở mô hình mới |
| Tìm một phương án | Có thể chuyển đáp án mô hình mới thành phương án gốc hợp lệ |
| Tối thiểu hoặc tối đa | Giá trị mục tiêu được giữ hoặc có công thức chuyển đổi bảo toàn thứ tự tối ưu |
| Đếm số phương án | Mỗi phương án được đếm đúng số lần; phải kiểm soát quan hệ một đối một hoặc số bản sao |
| In chỉ số, đường đi hoặc cấu hình | Biểu diễn mới còn đủ thông tin để phục hồi những chi tiết cần in |

Một phép quy bảo toàn việc tồn tại chưa chắc bảo toàn số lượng. Chẳng hạn, nếu một đối tượng gốc được biểu diễn bằng nhiều trạng thái tương đương, mô hình mới có thể trả lời đúng câu “có hay không” nhưng đếm trùng khi cộng số trạng thái.

Một phép quy bảo toàn giá trị tối ưu cũng có thể chưa đủ cho bài cần in phương án. Nếu chỉ lưu giá trị, có thể phải bổ sung chỉ số gốc, trạng thái trước hoặc lựa chọn đã thực hiện để truy vết.

## 3. Hai chiều của lập luận tương đương

Giả sử bài gốc có tập phương án hợp lệ `A`, mô hình mới có tập phương án hợp lệ `B`.

Để chứng minh một quy về mô hình đủ cho bài tồn tại hoặc tìm phương án, thường cần:

1. **Chiều đi:** từ một phương án gốc hợp lệ, xây dựng được phương án mô hình mới hợp lệ.
2. **Chiều về:** từ phương án mô hình mới được chấp nhận, xây dựng được phương án gốc hợp lệ.

Nếu chỉ có chiều đi, mô hình mới có thể chứa các phương án giả mà bài gốc không cho phép. Nếu chỉ có chiều về, mô hình mới có thể bỏ sót phương án gốc và kết luận vô nghiệm sai.

Với bài tối thiểu hóa và mục tiêu được giữ nguyên, có thể chứng minh giá trị tối ưu bằng hai bất đẳng thức:

- Chiều đi cho thấy mô hình mới có một phương án không đắt hơn phương án tối ưu gốc, nên `OPT_mới ≤ OPT_gốc`.
- Chiều về cho thấy bài gốc có phương án không đắt hơn phương án tối ưu mới, nên `OPT_gốc ≤ OPT_mới`.

Kết hợp được hai phía thì hai giá trị bằng nhau. Nếu chi phí được đổi theo một công thức khác, cần điều chỉnh bất đẳng thức tương ứng.

## 4. Ví dụ 1: từ tổng đoạn sang cặp tổng tiền tố

### 4.1. Bài toán gốc

Cho dãy `n` số nguyên, có thể âm, và giá trị `K`. Đếm số đoạn con liên tiếp **không rỗng** có tổng đúng bằng `K`.

Giả sử:

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10^9
|K| ≤ 10^14
```

Hai đoạn được phân biệt bằng cặp chỉ số đầu và cuối, kể cả khi chúng có cùng giá trị các phần tử.

Ví dụ:

```text
a = [1, -1, 1], K = 1
```

Có ba đoạn: phần tử đầu, phần tử cuối và cả dãy.

### 4.2. Đặt biến biểu diễn mới

Dùng chỉ số nửa mở cho đoạn. Đặt:

```text
P[0] = 0
P[j] = a[0] + a[1] + ... + a[j − 1], với 1 ≤ j ≤ n
```

Tổng đoạn `[i, j)` là:

```text
P[j] − P[i]
```

Đoạn không rỗng tương ứng với `0 ≤ i < j ≤ n`.

Điều kiện cần đếm được viết lại:

```text
P[j] − P[i] = K
⇔ P[i] = P[j] − K
```

Đây là tương đương đại số trên các số nguyên. Tính âm hay dương của phần tử không làm mất tính đúng của công thức.

### 4.3. Chứng minh quan hệ một đối một

Mỗi đoạn không rỗng `[i, j)` có duy nhất cặp đầu mút tiền tố `(i, j)` với `i < j`. Ngược lại, mỗi cặp `0 ≤ i < j ≤ n` xác định đúng một đoạn không rỗng.

Công thức hiệu tiền tố cho thấy:

```text
Đoạn có tổng K
⇔ cặp tiền tố thỏa P[i] = P[j] − K.
```

Vì mỗi đoạn ứng với đúng một cặp, đếm các cặp này là đếm đúng số đoạn, không tạo bản sao hay bỏ sót.

Bước `i < j` là một phần của mô hình. Nếu chỉ đếm mọi cặp giá trị tiền tố bất kể thứ tự vị trí, bạn có thể đếm cả những cặp không tạo đoạn hợp lệ theo chiều đang xét.

### 4.4. Từ mô hình cặp sang thuật toán quét

Khi xét đầu phải tiền tố `j`, cần biết có bao nhiêu tiền tố **đã xuất hiện trước đó** bằng `P[j] - K`.

Duy trì bảng `frequency`, trong đó `frequency[v]` là số chỉ số `i < j` có `P[i] = v`.

```text
frequency[0] = 1
prefix = 0
answer = 0

Với mỗi phần tử x theo thứ tự dãy:
    prefix += x
    answer += frequency[prefix − K]
    frequency[prefix] += 1
```

Khởi tạo `frequency[0] = 1` biểu diễn tiền tố rỗng ở chỉ số `0`. Không có nó, các đoạn bắt đầu ngay tại phần tử đầu có thể bị bỏ sót.

Phải truy vấn trước khi thêm tiền tố hiện tại. Nếu thêm trước, khi `K = 0`, bạn có thể ghép tiền tố với chính nó, tương ứng với đoạn rỗng mà đề không cho phép.

### 4.5. Cài đặt C++17

Đầu vào của ví dụ gồm `n K`, sau đó là `n` số nguyên.

```cpp
#include <cstdint>
#include <iostream>
#include <unordered_map>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t target;
    if (!(std::cin >> n >> target)) {
        return 0;
    }

    std::unordered_map<std::int64_t, std::int64_t> frequency;
    frequency.reserve(static_cast<std::size_t>(2) * n + 1);
    frequency[0] = 1;

    std::int64_t prefix = 0;
    std::int64_t answer = 0;

    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        prefix += value;

        auto it = frequency.find(prefix - target);
        if (it != frequency.end()) {
            answer += it->second;
        }

        ++frequency[prefix];
    }

    std::cout << answer << '\n';
    return 0;
}
```

Với các giả định hiệu năng phù hợp của bảng băm, thời gian có thể được phân tích trung bình hoặc kỳ vọng là `O(n)`. Trường hợp xấu của bảng băm có thể dẫn đến `O(n²)` cho toàn bộ chuỗi thao tác. Nếu cần một lựa chọn có cận thao tác theo cây cân bằng, có thể dùng `std::map` để có tổng `O(n log n)` trong mô hình so sánh khóa số nguyên hằng số.

Số khóa khác nhau không vượt `n + 1`, nên bộ nhớ theo số khóa là `O(n)`. Mức byte thực còn phụ thuộc cấu trúc bảng, nút lưu và hệ số tải.

Các tổng tiền tố có trị tuyệt đối không vượt `2 × 10^14`; biểu thức `prefix - target` cũng nằm trong phạm vi số nguyên 64 bit có dấu dưới các cận đã cho. Số đoạn tối đa là:

```text
n(n + 1)/2 = 20000100000 khi n = 200000
```

Vì vậy, biến đếm đáp án cũng cần kiểu đủ rộng. Việc dữ liệu đầu vào dùng số nhỏ hơn không tự làm đáp án đếm vừa kiểu 32 bit.

### 4.6. Kiểm thử từ chính phép quy

- `a = [0]`, `K = 0`: đáp án `1`, giúp phát hiện đếm thêm đoạn rỗng.
- `a = [1]`, `K = 1`: đáp án `1`, giúp kiểm tra tiền tố ban đầu `P[0]`.
- `a = [0, 0]`, `K = 0`: đáp án `3`, giúp kiểm tra phải lưu tần suất, không chỉ lưu sự tồn tại.
- `a = [1, -1, 1]`, `K = 1`: đáp án `3`, giúp kiểm tra xử lý số âm và tiền tố trùng.
- Dãy không có đoạn phù hợp: đáp án phải là `0`.

Nếu đổi bài sang tìm đoạn ngắn nhất thay vì đếm, chỉ thay câu lệnh cộng đáp án là chưa đủ. Bảng cần lưu thông tin vị trí phù hợp với mục tiêu mới; phép tương đương đại số vẫn hữu ích, nhưng dữ liệu phải giữ để tối ưu đã thay đổi.

## 5. Ví dụ 2: từ di chuyển trên lưới sang đường đi trên đồ thị

### 5.1. Đặc tả

Có một lưới `R × C`, gồm ô trống và ô bị chặn. Từ ô trống, mỗi bước được sang một ô kề theo bốn hướng, không đi ra ngoài lưới và không vào ô bị chặn. Mỗi bước có chi phí `1`.

Cho một ô bắt đầu và một ô đích đều là ô trống. Tìm số bước ít nhất để tới đích; nếu không tới được, trả kết quả vô nghiệm theo yêu cầu đề.

### 5.2. Mô hình đồ thị

- Mỗi ô trống là một đỉnh.
- Hai đỉnh có cạnh nếu hai ô tương ứng kề nhau theo một bước hợp lệ.
- Mỗi cạnh có trọng số `1`.

Không nhất thiết phải tạo một danh sách mọi cạnh. Khi xử lý một ô, có thể sinh tối đa bốn ô hàng xóm bằng công thức tọa độ.

### 5.3. Chứng minh chiều đi

Một hành trình hợp lệ trên lưới là một chuỗi ô mà mỗi hai ô liên tiếp kề hợp lệ. Theo cách tạo cạnh, chuỗi đó là một hành trình trên đồ thị. Số lần di chuyển bằng số cạnh đi qua, nên chi phí được giữ nguyên.

### 5.4. Chứng minh chiều về

Mỗi cạnh của đồ thị chỉ nối hai ô có thể di chuyển trực tiếp theo luật. Vì vậy, mọi hành trình từ đỉnh bắt đầu đến đỉnh đích cho một hành trình lưới hợp lệ với đúng số bước tương ứng.

Hai chiều giữ cùng chi phí cho thấy số bước tối thiểu trên lưới bằng độ dài đường đi ngắn nhất trên đồ thị. Nếu một phía không có hành trình, phía kia cũng không có.

### 5.5. Chọn thuật toán từ mô hình

Vì mọi cạnh có cùng chi phí `1`, có thể dùng BFS để tìm khoảng cách ngắn nhất theo số cạnh.

Có tối đa `RC` đỉnh và tối đa bốn hướng kề cho mỗi ô. Nếu mỗi ô được quản lý để xử lý số lần hằng số, thời gian là `O(RC)` và bộ nhớ `O(RC)` cho khoảng cách, đánh dấu hoặc hàng đợi.

Tính đúng của phép quy và tính đúng của BFS là hai phần có liên hệ nhưng khác nhau. Phép quy chỉ ra BFS giải đúng **đại lượng của bài gốc**; chứng minh BFS chỉ ra thuật toán tìm đúng khoảng cách trong mô hình cạnh đơn vị.

Nếu mỗi ô có một chi phí di chuyển khác nhau, đồ thị vẫn có thể là mô hình đúng, nhưng kết luận dùng BFS theo số cạnh không còn tự đúng. Phải xét trọng số và thuật toán đường đi phù hợp.

## 6. Chọn trạng thái đủ thông tin: vị trí chưa chắc đã đủ

Mô hình một đỉnh cho một ô chỉ phù hợp khi khả năng đi tiếp và chi phí tương lai được quyết định bởi thông tin đã lưu, cùng dữ liệu cố định của bài.

### 6.1. Có chìa khóa và cửa

Nếu cần nhặt chìa khóa trước khi qua một cánh cửa, hai lần tới cùng ô có thể có khả năng đi tiếp khác nhau:

```text
Trạng thái A: đang ở ô (r, c), chưa có chìa khóa.
Trạng thái B: đang ở ô (r, c), đã có chìa khóa.
```

Gộp chúng thành cùng một trạng thái có thể làm mất lời giải. Một biểu diễn phù hợp có thể là `(r, c, tập chìa khóa)`.

Nếu có `k` loại chìa khóa và mỗi loại chỉ cần biết có hay chưa, tập chìa khóa có thể được biểu diễn bằng mặt nạ `k` bit. Số trạng thái tối đa tăng lên `RC × 2^k`. Có giữ được trong giới hạn hay không phải được phân tích lại.

Mỗi cạnh mới phải cập nhật đúng tập chìa khóa và kiểm tra điều kiện qua cửa. Chỉ thêm một trường vào trạng thái mà vẫn sinh cạnh theo luật cũ chưa hoàn thành phép quy.

### 6.2. Luật phụ thuộc thời gian

Nếu một ô chỉ được đi vào ở một số thời điểm, vị trí không luôn đủ để xác định bước tiếp theo. Nếu quy luật lặp theo chu kỳ `p`, đôi khi có thể bổ sung `thời gian modulo p`.

Nhưng chỉ được gộp thời gian theo chu kỳ khi mọi điều kiện tương lai liên quan thực sự được xác định bởi phần dư ấy và thông tin trạng thái còn lại. Nếu còn một hạn chót tuyệt đối, cùng phần dư ở hai thời điểm khác nhau chưa chắc tương đương.

Câu hỏi để kiểm tra trạng thái là:

> Hai quá trình khác nhau đi đến cùng trạng thái mới có luôn có cùng tập khả năng tiếp tục, theo những thông tin mà mô hình giữ lại không?

Nếu câu trả lời là không, cần thêm thông tin hoặc một lập luận mạnh hơn cho phép loại một quá trình bị trội.

## 7. Ví dụ 3: chia hai nhóm thành tổng tập con

### 7.1. Bài toán gốc

Cho các số nguyên không âm `a[0], ..., a[n - 1]`. Chia mọi phần tử vào hai nhóm sao cho trị tuyệt đối của hiệu hai tổng nhỏ nhất. Mỗi vị trí được đưa vào đúng một nhóm; cho phép một nhóm rỗng.

Gọi tổng toàn dãy là `S`. Nếu nhóm thứ nhất có tổng `P`, nhóm thứ hai có tổng `S - P`. Chênh lệch là:

```text
|P − (S − P)| = |2P − S|
```

Như vậy, chỉ cần tìm những tổng `P` có thể đạt bằng cách chọn tập con các vị trí.

### 7.2. Hai chiều và phục hồi phương án

- Mỗi cách chia cho một tập con gồm các vị trí thuộc nhóm thứ nhất; nhóm thứ hai là phần bù.
- Mỗi tập con xác định một cách chia hợp lệ bằng cách lấy phần bù cho nhóm còn lại.
- Công thức `|2P - S|` đúng bằng chênh lệch của cách chia tương ứng.

Do đó, tối thiểu hóa chênh lệch tương đương với tìm tổng tập con làm biểu thức trên nhỏ nhất.

Nếu chỉ in chênh lệch, bảng tổng có thể đạt là đủ. Nếu cần in từng nhóm, phải lưu hoặc xây dựng lại các lựa chọn tạo ra tổng `P` đã chọn.

### 7.3. Vì sao có thể chỉ tìm phía không quá một nửa?

Vì đổi tên hai nhóm không làm thay đổi chênh lệch, mọi tổng `P > S/2` có phần bù `S - P < S/2` tạo cùng giá trị mục tiêu. Với các số không âm, các tổng được xét nằm trong `[0, S]`.

Vì vậy, có thể tìm tổng tập con lớn nhất không vượt `floor(S/2)`. Trong miền này, chênh lệch là `S - 2P`, giảm khi `P` tăng.

Đây là sự kết hợp giữa biến đổi đại số và đối xứng đổi hai nhóm. Nó phù hợp cho giá trị tối ưu, nhưng khi đếm số cách chia, cần đọc xem hai nhóm có tên riêng hay không. Tự chia số tập con cho `2` mà không kiểm tra định nghĩa và trường hợp đặc biệt có thể sai.

### 7.4. Chọn thuật toán theo tham số sau quy

- Nếu `S` nhỏ, quy hoạch động theo tổng có thể phù hợp.
- Nếu `n` nhỏ nhưng các giá trị rất lớn, có thể xem xét liệt kê tập con hoặc chia đôi tập phần tử.
- Nếu cả `n` và miền tổng đều lớn, cần phân tích thêm cấu trúc hoặc yêu cầu của bài.

DP `O(nS)` phụ thuộc giá trị số của tổng, không chỉ số chữ số để viết tổng. Nếu mỗi số được biểu diễn ngắn nhưng giá trị rất lớn, thuật toán theo tổng vẫn có thể không khả thi. Một phép quy đúng không tự bảo đảm thuật toán quen thuộc sẽ đủ nhanh.

### 7.5. Ví dụ

Với `[2, 3, 7]`, ta có `S = 12`. Các tổng tập con không vượt `6` gồm `0`, `2`, `3`, `5`; tốt nhất là `P = 5`.

Chia thành nhóm `[2, 3]` và `[7]` cho chênh lệch:

```text
12 − 2 × 5 = 2
```

Không có tổng tập con `6`, nên không thể tạo hai nhóm có tổng bằng nhau trong ví dụ này.

## 8. Biến đổi mục tiêu: cần giữ thứ tự so sánh

Không nhất thiết giá trị trong mô hình mới phải bằng nguyên giá trị gốc. Một phép đổi mục tiêu có thể dùng được nếu biết cách chuyển và biết nó giữ hướng tối ưu.

### 8.1. Cộng một hằng số chung

Nếu mọi phương án đều có:

```text
cost_new = cost_old + b
```

với cùng một `b`, phương án tối thiểu không đổi. Nhưng nếu bạn cộng `b` vào **mỗi cạnh**, tổng tăng thêm `b × số cạnh`, không phải một hằng số chung khi các đường đi có số cạnh khác nhau.

Ví dụ, đường A có một cạnh chi phí `5`, đường B có hai cạnh tổng chi phí `4`. Ban đầu B rẻ hơn. Cộng `2` vào từng cạnh cho A chi phí `7`, B chi phí `8`, khiến thứ tự đảo ngược.

Vì vậy, không được cộng một số vào tất cả trọng số cạnh để tùy ý loại số âm rồi dùng kết quả như bài đường đi ban đầu.

### 8.2. Nhân với hệ số

Nhân mọi giá trị mục tiêu với cùng hệ số dương giữ thứ tự so sánh. Nhân với hệ số âm đổi hướng tối ưu: tối thiểu giá trị âm tương ứng với tối đa giá trị ban đầu.

Trong cài đặt, còn phải xem phép nhân có làm tràn hoặc tạo sai số không. Tương đương trên số thực lý tưởng chưa bảo đảm một cách tính xấp xỉ có thứ tự hoàn toàn giống nhau ở các trường hợp rất sát.

### 8.3. Đổi dấu không phải phép chữa mọi bài

Đổi trọng số từ `w` sang `-w` biến tổng đường đi thành số đối của tổng cũ trên cùng một hành trình. Nhưng thuật toán sau đổi dấu phải có điều kiện áp dụng phù hợp. Một thuật toán cần trọng số không âm không tự dùng được khi đổi dấu tạo ra số âm.

Ngoài ra, phải giữ định nghĩa đường đi, việc có cho phép lặp đỉnh và sự tồn tại giá trị tối ưu hữu hạn. Biến đổi biểu thức không loại bỏ các khó khăn cấu trúc của bài.

## 9. Những cách làm mất thông tin thường gặp

### 9.1. Sắp xếp khi đề phụ thuộc thứ tự

Sắp xếp giữ lại tập giá trị cùng số lần xuất hiện, nhưng thay đổi vị trí và quan hệ kề nhau. Nó có thể phù hợp khi đếm cặp theo khoảng cách giá trị, nhưng không giữ nguyên tập đoạn con liên tiếp của dãy gốc.

Lưu chỉ số gốc giúp truy vết phần tử, nhưng không có nghĩa mọi thao tác trên dãy đã sắp xếp đều tương đương với thao tác theo thứ tự ban đầu.

### 9.2. Nén tọa độ rồi dùng hiệu hạng như khoảng cách

Nén tọa độ theo thứ tự giữ quan hệ bằng nhau và nhỏ hơn. Nó không giữ độ dài, tổng hoặc tính chia hết nói chung.

Ví dụ, `[10, 20, 1000]` được đổi thành `[0, 1, 2]`. Hiệu từ giá trị đầu đến cuối là `990`, không phải `2`. Nếu cần độ dài, phải giữ tọa độ gốc hoặc trọng số khoảng phù hợp.

### 9.3. Chỉ giữ tập hợp khi cần số lần xuất hiện

Trong bài đếm đoạn có tổng `K`, một tổng tiền tố có thể xuất hiện nhiều lần. Mỗi chỉ số tiền tố khác nhau có thể tạo một đoạn khác nhau. Thay bảng tần suất bằng tập hợp chỉ cho biết có hay không sẽ làm mất số lượng.

### 9.4. Gộp trạng thái có tương lai khác nhau

Cùng vị trí nhưng khác chìa khóa, cùng tổng nhưng khác số phần tử đã dùng, cùng đỉnh nhưng khác số lượt còn lại: có thể là các trạng thái khác nhau theo yêu cầu bài.

Chỉ gộp khi thông tin bỏ đi không còn ảnh hưởng tính hợp lệ, mục tiêu hoặc khả năng tiếp tục cần xét, hoặc khi có lập luận trội cho phép giữ một đại diện tốt nhất.

## 10. Bảo toàn giá trị chưa chắc bảo toàn số cách

Giả sử một bài chia hai nhóm không phân biệt tên. Một tập con và phần bù của nó có thể biểu diễn cùng một cách chia sau khi đổi tên nhóm. Nếu mô hình tập con đếm cả hai, giá trị tối ưu vẫn đúng nhưng số cách có thể bị đếm lặp.

Ngược lại, khi bài phân biệt “nhóm A” và “nhóm B”, hai cách gán có thể phải được tính là khác nhau dù hai tổng bằng nhau.

Để dùng phép quy cho bài đếm, hãy hỏi:

- Một phương án gốc sinh bao nhiêu biểu diễn mới?
- Số biểu diễn có giống nhau cho mọi phương án không?
- Có trường hợp nào được giữ nguyên khi đổi nhãn hoặc biến đổi không?
- Các phần tử trùng giá trị có còn phân biệt bằng vị trí không?

Không tự lấy kết quả chia một hằng số chỉ vì thấy có đối xứng. Cần chứng minh số lần đếm lặp và xử lý các trường hợp đặc biệt.

Trong bài tổng đoạn, tương ứng giữa đoạn và cặp đầu mút là một đối một, nên không có bước chia như vậy. Đây là một lý do nên ghi rõ đối tượng được đếm từ đầu.

## 11. Chi phí dựng mô hình cũng thuộc lời giải

Một phép quy có thể tạo ra nhiều đối tượng hơn đầu vào gốc.

Ví dụ, nếu có `n` khoảng và bạn tạo một cạnh cho mọi cặp có thể nối tiếp, mô hình có thể có `O(n²)` cạnh dù đầu vào chỉ có `O(n)` khoảng. Chạy một thuật toán tuyến tính theo số cạnh trên đồ thị đó không làm tổng thời gian thành tuyến tính theo `n`.

Tương tự:

- Lưới `R × C` có thể tạo `RC` trạng thái vị trí.
- Thêm `k` loại chìa khóa có thể tăng thành `RC2^k` trạng thái.
- Đồ thị trạng thái theo số dư `m` có thể có số đỉnh tỉ lệ với `m`.
- Một bảng tổng tập con có thể có `S + 1` trạng thái, rất lớn so với số phần tử.

Phân tích toàn bộ nên có:

```text
Chi phí tạo biểu diễn
+ chi phí giải trên biểu diễn
+ chi phí phục hồi và xuất kết quả
```

Nếu dữ liệu có nhiều test, cộng theo kích thước biểu diễn của từng test và dùng đúng các cận tổng của đề. Không chỉ phân tích một mô hình nhỏ điển hình.

## 12. Quy trình tự xây dựng một phép quy

Bạn có thể dùng tám bước:

1. Viết rõ phương án hợp lệ và mục tiêu của bài gốc.
2. Chọn đối tượng mới; định nghĩa ý nghĩa từng biến, trạng thái, đỉnh hoặc cạnh.
3. Viết công thức hoặc quy tắc chuyển từ phương án gốc sang mô hình.
4. Kiểm tra chiều ngược, đặc biệt những phương án mới có thể không thuộc bài gốc.
5. So sánh mục tiêu hoặc số lượng phương án theo đúng loại yêu cầu.
6. Chỉ ra cách phục hồi đầu ra, nếu đề yêu cầu nhiều hơn một giá trị.
7. Kiểm tra điều kiện áp dụng thuật toán quen thuộc trên mô hình đã dựng.
8. Tính thời gian, bộ nhớ và phạm vi số cho toàn bộ quá trình.

Một ghi chú ngắn cho ví dụ tổng đoạn có thể là:

```text
Đối tượng gốc: đoạn không rỗng [i, j), i < j.
Đối tượng mới: cặp tiền tố có P[i] = P[j] − K.
Chiều đi / về: cùng cặp chỉ số, hiệu tiền tố chính là tổng đoạn.
Đếm: một đoạn ứng đúng một cặp, giữ tần suất các tiền tố trước j.
Phục hồi: nếu cần chỉ số, lưu các vị trí tiền tố phù hợp thay vì chỉ số đếm.
Thuật toán: quét theo j, truy vấn trước khi thêm P[j].
Tài nguyên: theo số tiền tố phân biệt; tổng và đáp án dùng kiểu đủ rộng.
```

## 13. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Điều kiện tương đương.** Với tổng tiền tố `P`, hãy viết điều kiện cho đoạn không rỗng `[i, j)` có tổng `K`. Vì sao không được bỏ ràng buộc `i < j` khi chuyển thành bài đếm cặp?

**Bài 2 — Thứ tự thao tác.** Với `a = [0, 0]`, `K = 0`, đáp án đúng là bao nhiêu? Nếu thêm tiền tố hiện tại vào bảng trước khi truy vấn, chương trình đang đếm thêm loại đối tượng nào?

**Bài 3 — Trạng thái đồ thị.** Trên lưới có một chìa khóa và một cánh cửa, hai hành trình tới cùng ô nhưng khác tình trạng có chìa khóa có nhất thiết tương đương không? Trạng thái cần bổ sung thông tin gì?

**Bài 4 — Mục tiêu sau quy.** Dãy `[1, 4, 6]` có tổng `11`. Nếu chọn nhóm thứ nhất có tổng `P`, chênh lệch hai nhóm là gì? Trong các tổng tập con không vượt `5`, giá trị lớn nhất là bao nhiêu và chênh lệch tối ưu là bao nhiêu?

**Bài 5 — Dịch trọng số cạnh.** Đường A có một cạnh tổng `5`, đường B có hai cạnh tổng `4`. Sau khi cộng `2` vào mỗi cạnh, thứ tự rẻ hơn có được giữ không? Vì sao “cộng cùng một số” chưa đủ để kết luận phép biến đổi giữ tối ưu?

**Bài 6 — Đếm và tối ưu.** Một phép quy biểu diễn một cách chia hai nhóm không tên bằng cả một tập con và phần bù. Nó có thể vẫn dùng được để tìm chênh lệch nhỏ nhất không? Nếu đếm số cách chia, cần kiểm tra thêm gì?

**Bài 7 — Chi phí mô hình.** Bạn tạo đỉnh cho mỗi trong `n` đối tượng và xét mọi cặp để tạo cạnh, rồi chạy thuật toán `O(V + E)`. Có thể kết luận toàn bộ là `O(n)` không? Cần tính thêm những phần nào?

### Gợi ý tự đối chiếu

1. Điều kiện là `0 ≤ i < j ≤ n` và `P[i] = P[j] - K`. Bỏ thứ tự có thể tạo cặp không tương ứng với đoạn theo chiều hợp lệ hoặc cho phép `i = j`, tức đoạn rỗng.
2. Đáp án `3`: hai đoạn một phần tử và cả dãy. Thêm trước khi truy vấn có thể ghép `P[j]` với chính nó khi `K = 0`, đếm thêm đoạn rỗng tại mỗi đầu phải.
3. Không nhất thiết. Khả năng qua cửa khác nhau, nên cần lưu ít nhất tình trạng có hay chưa có chìa khóa; nhiều loại thì có thể cần tập chìa khóa hoặc một biểu diễn tương đương đủ thông tin.
4. Chênh lệch là `|2P - 11|`. Tổng lớn nhất không vượt `5` là `5` từ `1 + 4`, cho chênh lệch `1`.
5. Sau đổi, A có `7`, B có `8`, nên thứ tự bị đảo. Tổng tăng phụ thuộc số cạnh, không phải cùng một hằng số cho mọi đường.
6. Có thể dùng cho giá trị nhỏ nhất vì đổi hai nhóm giữ chênh lệch. Với đếm, phải xác định thế nào là hai cách khác nhau và số biểu diễn của mỗi cách, kể cả các trường hợp biên; không suy công thức chia chỉ từ trực giác.
7. Không. Xét mọi cặp đã có thể mất `O(n²)`, số cạnh cũng có thể bậc hai. Cần tính dựng mô hình, thuật toán trên `V`, `E`, cùng chi phí phục hồi và xuất kết quả.

Một phép quy đáng tin cậy làm rõ cả thông tin được giữ lẫn thông tin bị bỏ. Khi bạn chứng minh được hai chiều, sự tương ứng của mục tiêu và cách khôi phục đầu ra, việc dùng một thuật toán quen thuộc mới có căn cứ đầy đủ đối với đề đang giải.