# Kết hợp sắp xếp, heap và lựa chọn phần tử tốt nhất

Trong nhiều bài tham lam, phần tử tốt nhất của toàn bộ dữ liệu chưa chắc là phần tử bạn được phép chọn ngay. Có thể nó đòi hỏi nhiều vốn hơn, chỉ xuất hiện sau một thời điểm hoặc cần một mức tài nguyên chưa đạt tới.

Khi đó, bài toán có hai công việc tách biệt:

1. Xác định những phần tử đã đủ điều kiện để trở thành ứng viên.
2. Chọn phần tử tốt nhất trong tập ứng viên hiện tại.

**Sắp xếp** giúp quản lý điều kiện xuất hiện theo một chiều. **Heap** giúp lấy phần tử có mức ưu tiên cao nhất mà không phải sắp xếp lại toàn bộ tập ứng viên sau mỗi lượt.

Tuy nhiên, cấu trúc dữ liệu chỉ giúp thực hiện quyết định nhanh. Tính đúng đắn vẫn phụ thuộc vào việc chứng minh lựa chọn tham lam phù hợp với mục tiêu của đề bài.

Bài học xây dựng đầy đủ cách kết hợp này qua một bài chọn dự án, từ mô hình, bất biến và chứng minh đến mã C++17, giới hạn số và ca kiểm tra.

## 1. Hai khóa khác nhau: điều kiện tham gia và mức ưu tiên

Giả sử mỗi đối tượng có hai đại lượng:

- `requirement`: ngưỡng cần đạt để được phép chọn.
- `value`: giá trị dùng để ưu tiên giữa các đối tượng đang được phép chọn.

Một dự án có lợi nhuận rất lớn nhưng yêu cầu vốn cao chưa thể được chọn khi vốn hiện tại còn thấp. Ngược lại, dự án yêu cầu ít vốn nhất không nhất thiết là lựa chọn có lợi nhất trong số các dự án đã làm được.

Ta muốn duy trì ba nhóm:

| Nhóm | Ý nghĩa | Cách quản lý trong bài học |
|---|---|---|
| Chưa đủ điều kiện | Ngưỡng yêu cầu lớn hơn tài nguyên hiện tại | Phần chưa duyệt của mảng đã sắp xếp |
| Đủ điều kiện, chưa chọn | Có thể chọn ngay ở trạng thái hiện tại | Max-heap theo lợi nhuận |
| Đã chọn | Không được chọn lần nữa | Đã lấy ra khỏi heap |

Sắp theo một khóa rồi ưu tiên theo một khóa khác là điểm quan trọng của kỹ thuật này. Một lần sắp xếp duy nhất theo lợi nhuận không tự giải quyết được việc dự án nào đã mở khóa.

## 2. Bài toán mẫu: tăng vốn bằng tối đa K dự án

Có `n` dự án độc lập. Dự án thứ `i` có:

- Vốn tối thiểu `c_i` để được tham gia.
- Lợi nhuận thuần `p_i` sau khi hoàn thành.

Bạn có vốn ban đầu `W`. Nếu vốn hiện tại là `C`, chỉ được chọn dự án có:

\[
c_i\le C.
\]

Dự án hoàn thành ngay trong mô hình này. Sau đó vốn trở thành:

\[
C'=C+p_i.
\]

Bạn được làm **tối đa `K` dự án**, mỗi dự án tối đa một lần. Hãy tìm số vốn cuối cùng lớn nhất.

### Các giả thiết của đề

- `1 ≤ n ≤ 200000`.
- `0 ≤ K ≤ n`.
- `0 ≤ W ≤ 10^12`.
- `0 ≤ c_i ≤ 10^12`.
- `0 ≤ p_i ≤ 10^9`.
- Các dự án không có thời hạn và không có quan hệ phụ thuộc với nhau.
- Dự án không tiêu tốn một lượt thời gian bên ngoài giới hạn số lượng `K`.
- Vốn tối thiểu là **ngưỡng tham gia**, không bị trừ khỏi vốn.
- `p_i` đã là lợi nhuận thuần; không cần trừ thêm `c_i`.

Chẳng hạn, đang có vốn `10`, làm dự án cần vốn tối thiểu `8` và có lợi nhuận `3` thì vốn mới là `13`, không phải `5`.

Các giả thiết này giúp vốn không giảm và làm cho một dự án đã đủ điều kiện sẽ tiếp tục đủ điều kiện cho tới khi được chọn.

### Đầu vào

Dòng đầu chứa `n K W`. Mỗi dòng trong `n` dòng tiếp theo chứa `c_i p_i`.

### Đầu ra

In số vốn cuối cùng lớn nhất sau khi làm tối đa `K` dự án.

### Ví dụ

```text
Input
6 3 2
0 1
2 4
3 8
6 5
10 12
20 3

Output
26
```

Một chuỗi lựa chọn là:

\[
2\xrightarrow{+4}6\xrightarrow{+8}14\xrightarrow{+12}26.
\]

Dự án yêu cầu vốn `20` chỉ đủ điều kiện sau bước cuối cùng. Ta đã dùng hết `3` lượt, nên không làm thêm dự án đó.

## 3. Vì sao cách quét lại đơn giản quá chậm?

Một cách trực tiếp là lặp tối đa `K` lượt. Mỗi lượt:

1. Duyệt tất cả dự án chưa dùng.
2. Giữ những dự án có `c_i ≤ C`.
3. Chọn dự án có lợi nhuận lớn nhất.

Nếu chứng minh được quy tắc lựa chọn, cách này có thể mô phỏng đúng quyết định. Nhưng mỗi lượt tốn `O(n)`, nên tổng chi phí là `O(nK)`.

Với `n` và `K` cùng gần `200000`, số lần kiểm tra có thể lên tới khoảng `4 · 10^10`, quá lớn cho một lượt duyệt thông thường trong bài thi.

Nhược điểm nằm ở việc hỏi đi hỏi lại cùng một câu: “Dự án này đã đủ vốn chưa?”. Ta có thể tránh lặp công việc bằng hai quan sát:

- Nếu sắp dự án theo vốn tối thiểu tăng dần, các dự án vừa đủ điều kiện nằm ở đầu phần chưa duyệt.
- Nếu vốn không giảm, dự án đã đủ điều kiện không cần kiểm tra điều kiện vốn thêm lần nữa.

Heap sau đó giải quyết câu hỏi còn lại: “Trong các dự án đã đủ điều kiện và chưa dùng, dự án nào có lợi nhuận lớn nhất?”.

## 4. Sắp xếp tạo ra một ranh giới đơn điệu

Sắp các dự án theo `c_i` tăng dần và đặt con trỏ `idx = 0`.

Ở đầu một lượt với vốn `C`, thực hiện:

```text
while idx < n và projects[idx].requirement <= C:
    đưa lợi nhuận của projects[idx] vào max-heap
    tăng idx
```

Sau vòng lặp:

- Các dự án có chỉ số nhỏ hơn `idx` đã từng được đưa vào heap.
- Dự án nào trong số đó chưa được chọn vẫn nằm trong heap.
- Nếu `idx < n`, dự án tại `idx` và mọi dự án phía sau đều có yêu cầu lớn hơn `C`.

Vì mảng đã sắp xếp, gặp một dự án chưa đủ điều kiện là có thể dừng việc thêm ứng viên ở lượt hiện tại. Không có một dự án đủ điều kiện nào bị giấu phía sau nó.

Khi vốn tăng, chỉ cần tiếp tục từ `idx` cũ. Con trỏ này không lùi và mỗi dự án được đưa vào heap tối đa một lần.

### Tại sao phải dùng while thay vì if?

Một lần tăng vốn có thể mở khóa nhiều dự án. Trước khi chọn dự án tiếp theo, phải đưa **tất cả** dự án đã đủ điều kiện vào tập ứng viên.

Nếu chỉ thêm một dự án rồi chọn ngay, heap chưa đại diện cho toàn bộ lựa chọn hợp lệ. Bạn có thể chọn một lợi nhuận nhỏ trong khi một dự án lợi nhuận lớn đã đủ điều kiện nhưng chưa được đưa vào heap.

Các dự án có cùng `c_i` cũng phải được thêm đầy đủ trước khi lấy phần tử tốt nhất.

## 5. Max-heap chọn dự án tốt nhất trong tập hợp lệ

Sau khi thêm các ứng viên, lấy lợi nhuận lớn nhất trong heap:

```text
nếu heap rỗng:
    dừng
ngược lại:
    C += heap.top()
    heap.pop()
```

Trong C++, `priority_queue<long long>` mặc định là max-heap. Phần tử `top()` có giá trị lớn nhất.

Heap hỗ trợ:

| Thao tác | Ý nghĩa | Chi phí theo số phần tử h trong heap |
|---|---|---|
| `push(x)` | Thêm một ứng viên | `O(log h)` khi h lớn hơn 1 |
| `top()` | Xem lợi nhuận lớn nhất | `O(1)` |
| `pop()` | Xóa đúng một ứng viên tốt nhất | `O(log h)` khi h lớn hơn 1 |
| `empty()` | Kiểm tra có ứng viên không | `O(1)` |

Có thể viết gọn cận thêm/xóa là `O(log(h + 1))` để bao gồm cả heap rỗng hoặc chỉ có một phần tử.

Heap không lưu các phần tử theo một thứ tự tăng hay giảm hoàn chỉnh để ta duyệt tùy ý. Nó chỉ bảo đảm phần tử ở đỉnh là tốt nhất theo bộ so sánh đang dùng. Khi minh họa heap bằng một danh sách lợi nhuận đã sắp giảm dần, đó là cách trình bày tập ứng viên, không phải lời hứa về thứ tự lưu nội bộ.

### Vì sao ứng viên cũ có thể giữ lại?

Một dự án được đưa vào heap khi `c_i ≤ C`. Mọi lợi nhuận đều không âm, nên vốn về sau không nhỏ hơn `C`.

Vì vậy, khi lấy dự án đó ra ở một lượt sau, nó vẫn đủ điều kiện. Trong mô hình hiện tại, không cần kiểm tra lại ngưỡng vốn tại lúc lấy ra.

Nếu ứng viên có thể hết hạn hoặc tài nguyên có thể giảm, kết luận này không còn tự động đúng. Khi đó có thể phải loại ứng viên không hợp lệ hoặc dùng một cấu trúc trạng thái khác.

## 6. Bất biến của cách cài đặt

Ngay sau vòng `while` thêm ứng viên và trước quyết định chọn, ta duy trì:

> Heap chứa đúng các dự án đủ điều kiện với vốn hiện tại mà chưa được chọn.

Chứng minh gồm ba ý:

1. Dự án mới được thêm đều thỏa `c_i ≤ C`, nên không có ứng viên mới nào bất hợp lệ.
2. Các dự án đã ở trong heap từ trước vẫn hợp lệ vì vốn không giảm.
3. Tất cả dự án chưa đưa vào heap có yêu cầu lớn hơn `C`, nhờ thứ tự sắp xếp và vị trí `idx`.

Mỗi lần chọn, `pop()` xóa một dự án khỏi heap. Vì `idx` không lùi, dự án đó không được đưa vào lần thứ hai.

Đây là chứng minh **heap đang biểu diễn đúng tập lựa chọn**. Nó chưa thay thế chứng minh **chọn lợi nhuận lớn nhất là tối ưu**. Cần cả hai phần để bảo đảm chương trình giải đúng bài toán.

## 7. Chứng minh lựa chọn lợi nhuận lớn nhất là an toàn

Xét một trạng thái bất kỳ:

- Vốn hiện tại là `C`.
- Còn được làm tối đa `r > 0` dự án.
- Có một tập dự án chưa được chọn.

Nếu không có dự án đủ điều kiện, không thể thực hiện bước đầu tiên nào. Dừng là bắt buộc.

Nếu có, gọi `g` là dự án có lợi nhuận lớn nhất trong số các dự án đang đủ điều kiện. Ta chứng minh tồn tại một phương án tối ưu bắt đầu bằng `g`.

Lấy một chuỗi tối ưu của phần còn lại. Nếu chuỗi rỗng, thêm `g` là hợp lệ vì `r > 0` và `g` đã đủ điều kiện. Lợi nhuận không âm nên vốn cuối không giảm. Do đó trong trường hợp này cũng có một phương án tối ưu bắt đầu bằng `g`.

Bây giờ xét một chuỗi tối ưu không rỗng, có dự án đầu tiên là `a`.

Vì `a` cũng đủ điều kiện tại vốn `C`, và `g` có lợi nhuận lớn nhất trong tập đó:

\[
p_g\ge p_a.
\]

Nếu `a = g`, không cần thay đổi. Nếu `a ≠ g`, xét hai trường hợp.

### 7.1. Chuỗi tối ưu không chứa g

Thay dự án đầu tiên `a` bằng `g`, giữ nguyên mọi dự án sau đó.

- `g` đủ điều kiện tại vốn `C`.
- Ngay sau bước đầu, vốn mới không nhỏ hơn vốn trong chuỗi ban đầu vì `p_g ≥ p_a`.
- Ở các bước sau, ta thực hiện cùng các dự án như chuỗi cũ. Vốn mới luôn lớn hơn hoặc bằng vốn cũ, nên các dự án đó vẫn đủ điều kiện.
- `g` không xuất hiện trong chuỗi cũ, nên không có dự án nào bị dùng hai lần.
- Số dự án không đổi và không vượt `r`.

Vốn cuối không giảm. Ta thu được một phương án tối ưu bắt đầu bằng `g`.

### 7.2. Chuỗi tối ưu có g ở một vị trí phía sau

Giả sử chuỗi có dạng:

\[
a,o_2,\ldots,o_{j-1},g,o_{j+1},\ldots
\]

với `j ≥ 2`. Đổi chỗ `a` và `g`:

\[
g,o_2,\ldots,o_{j-1},a,o_{j+1},\ldots
\]

Kiểm tra tính hợp lệ:

- `g` đã đủ điều kiện từ đầu.
- Trước vị trí `j`, vốn mới bằng vốn cũ cộng thêm `p_g - p_a ≥ 0`. Vì thế các dự án `o_2,...,o_{j-1}` vẫn đủ điều kiện.
- Tại vị trí `j`, dự án `a` vẫn làm được. Nó vốn đã đủ điều kiện với vốn `C`, còn vốn tại đây ít nhất bằng `C` vì mọi lợi nhuận đều không âm.
- Sau khi cả `a` và `g` đã được thực hiện, tổng lợi nhuận tích lũy giống chuỗi cũ. Các bước sau có đúng mức vốn như trước.

Chuỗi mới dùng cùng các dự án, nên vốn cuối và số lượt không đổi. Nó cũng là một phương án tối ưu bắt đầu bằng `g`.

### 7.3. Lặp lại trên phần còn lại

Sau khi chọn `g`:

- Xóa `g` khỏi tập chưa dùng.
- Đặt vốn mới bằng `C + p_g`.
- Giảm số lượt còn lại từ `r` xuống `r - 1`.

Phần còn lại vẫn có cùng dạng bài toán. Áp dụng lập luận cho từng bước, ta thu được thuật toán tối ưu.

Lợi nhuận không âm xuất hiện ở cả mô hình heap và chứng minh trao đổi. Nó bảo đảm ứng viên không mất điều kiện, đồng thời giúp dự án đầu tiên cũ vẫn thực hiện được khi bị chuyển ra sau.

## 8. Khi heap rỗng, vì sao có thể dừng ngay?

Sau khi thêm mọi dự án có `c_i ≤ C`, heap rỗng nghĩa là:

- Không còn dự án đã đủ điều kiện mà chưa dùng.
- Mọi dự án chưa duyệt đều cần vốn lớn hơn `C`.

Muốn tăng vốn phải làm một dự án, nhưng không có dự án nào có thể làm ngay. Không tồn tại một bước trung gian hợp lệ để tự mở khóa dự án khác.

Vì vậy, dừng tại đây không chỉ là cách tránh gọi `top()` trên heap rỗng. Nó phản ánh việc không còn chuỗi tiếp tục hợp lệ nào.

Đừng kiểm tra heap rỗng trước khi chạy vòng thêm ứng viên của lượt hiện tại. Sau lần chọn trước, vốn có thể vừa tăng đủ để mở khóa dự án mới dù heap cũ đã rỗng.

## 9. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct Project {
    long long requirement;
    long long profit;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    long long capital;
    cin >> n >> k >> capital;

    vector<Project> projects(n);
    for (Project& project : projects) {
        cin >> project.requirement >> project.profit;
    }

    sort(projects.begin(), projects.end(),
         [](const Project& a, const Project& b) {
             return a.requirement < b.requirement;
         });

    priority_queue<long long> candidates;
    int idx = 0;

    for (int step = 0; step < k; ++step) {
        while (idx < n && projects[idx].requirement <= capital) {
            candidates.push(projects[idx].profit);
            ++idx;
        }

        if (candidates.empty()) {
            break;
        }

        capital += candidates.top();
        candidates.pop();
    }

    cout << capital << '\n';
    return 0;
}
```

### Chỉ lưu lợi nhuận có đủ không?

Đầu ra chỉ cần vốn cuối. Sau khi một dự án đã đủ điều kiện, thuật toán không cần dùng lại ngưỡng vốn của nó, nên heap chỉ cần lưu lợi nhuận.

Hai dự án có cùng lợi nhuận vẫn là hai lựa chọn khác nhau. `priority_queue` giữ được nhiều phần tử bằng nhau; mỗi lần `pop()` chỉ xóa một bản ghi. Không được thay bằng một tập hợp loại bỏ giá trị trùng nhau.

Nếu đề yêu cầu in danh sách dự án được chọn, có thể lưu thêm mã dự án trong bản ghi và đưa cặp `(profit, id)` vào heap. Khi đó phải bảo toàn mã gốc trước khi sắp xếp.

### Vì sao dùng long long?

Vốn cuối bị chặn trên bởi:

\[
W+K\cdot 10^9
\le 10^{12}+200000\cdot10^9
=201000000000000.
\]

Giá trị này vượt phạm vi số nguyên có dấu 32 bit nhưng nằm trong phạm vi `long long`. Cả `capital`, `requirement` và `profit` được lưu bằng `long long` để phép đọc, so sánh và cộng dùng cùng miền số phù hợp.

Chương trình cộng từng lợi nhuận, không trực tiếp tính tích `K * 10^9`. Nếu tự viết một phép tính cận hoặc tổng bằng phép nhân trong C++, hãy bảo đảm phép nhân cũng được thực hiện ở kiểu đủ lớn, chẳng hạn `1LL * k * 1000000000`.

## 10. Lần theo ví dụ

Sau khi sắp xếp theo vốn tối thiểu, các cặp `(requirement, profit)` là:

```text
(0, 1), (2, 4), (3, 8), (6, 5), (10, 12), (20, 3)
```

Diễn biến ba lượt:

| Lượt | Vốn đầu lượt | Dự án vừa đưa vào heap | Các lợi nhuận có thể chọn | Lợi nhuận chọn | Vốn sau lượt |
|---:|---:|---|---|---:|---:|
| 1 | 2 | `(0,1)`, `(2,4)` | `4, 1` | 4 | 6 |
| 2 | 6 | `(3,8)`, `(6,5)` | `8, 5, 1` | 8 | 14 |
| 3 | 14 | `(10,12)` | `12, 5, 1` | 12 | 26 |

Dự án `(0,1)` vẫn nằm trong heap qua nhiều lượt. Nó chưa được chọn vì luôn có lợi nhuận tốt hơn, nhưng cũng không bị xóa chỉ vì chưa phải tốt nhất tại thời điểm đầu.

Dự án `(20,3)` chưa đủ điều kiện trước lượt thứ ba, nên không có trong tập lựa chọn của lượt đó. Vốn tăng lên `26` sau khi chọn xong, nhưng không còn lượt để tiếp tục.

## 11. Phân tích chi phí bằng tổng số thao tác

Mã có một vòng `while` nằm trong vòng `for`, nhưng không vì vậy mà phần thêm ứng viên có `nK` lần thực hiện.

Con trỏ `idx` chỉ tăng từ `0` đến tối đa `n`. Mỗi lần chạy thân `while` tăng `idx` đúng `1`, nên trên toàn bộ thuật toán:

- Có nhiều nhất `n` lần `push`.
- Có nhiều nhất `K` lần `pop`.
- Heap có nhiều nhất `n` phần tử.

Do đó:

\[
T(n,K)=O(n\log n)+O(n\log n)+O(K\log n).
\]

Với `K ≤ n`, tổng thời gian là:

\[
O(n\log n).
\]

Hai hạng `O(n log n)` đầu lần lượt đến từ sắp xếp và tổng các lần thêm vào heap. Chi phí kiểm tra điều kiện và quản lý vòng lặp không làm thay đổi cận này.

Bộ nhớ là `O(n)` cho mảng dự án và heap. Không cần một mảng đánh dấu đã dùng: mỗi dự án đi qua con trỏ một lần rồi được lấy khỏi heap tối đa một lần.

Một lượt có thể thêm rất nhiều dự án khi vốn tăng mạnh. Điều đó không phá cận tổng, vì các dự án ấy không được thêm lại ở lượt sau.

## 12. Các cách kết hợp sai thường gặp

### 12.1. Sắp theo vốn tối thiểu rồi chọn ngay dự án đầu tiên đủ điều kiện

Vốn đầu là `2`, được chọn `1` dự án:

```text
(requirement, profit)
(0, 1)
(2, 10)
```

Chọn dự án yêu cầu vốn ít nhất chỉ đưa vốn lên `3`. Chọn dự án thứ hai đưa vốn lên `12`.

Khóa sắp xếp giúp tìm ứng viên, không thay thế khóa ưu tiên trong heap.

### 12.2. Sắp theo lợi nhuận rồi bỏ vĩnh viễn dự án chưa đủ vốn

Vốn đầu là `1`, được chọn `2` dự án:

```text
(1, 2)
(3, 100)
```

Nếu xét lợi nhuận `100` trước và bỏ vĩnh viễn vì chưa đủ vốn, sau đó làm dự án lợi nhuận `2`, bạn kết thúc với vốn `3`.

Lời giải đúng làm dự án đầu để có vốn `3`, rồi làm dự án còn lại để có vốn `103`.

Một dự án chưa đủ điều kiện hiện tại có thể trở thành hợp lệ sau này. Nó phải ở phần chờ theo ngưỡng vốn, không bị xóa khỏi bài toán.

Nếu mỗi lượt đều quét lại toàn bộ danh sách lợi nhuận để tìm dự án hợp lệ tốt nhất, có thể mô phỏng quyết định đúng nhưng mất lợi thế thời gian của cách dùng con trỏ và heap.

### 12.3. Chỉ thêm một ứng viên trước khi chọn

Vẫn với vốn `2` và hai dự án `(0,1)`, `(2,10)`, dùng `if` thay cho `while` có thể chỉ đưa lợi nhuận `1` vào heap rồi lấy ngay.

Điều này vi phạm bất biến: heap chưa chứa tất cả dự án đang đủ điều kiện. Thứ tự của các dự án cùng ngưỡng cũng có thể làm sai chương trình nếu không thêm đầy đủ.

### 12.4. Dùng nhầm min-heap

Trong bài này, cần lợi nhuận lớn nhất trong số các dự án đang làm được. Một min-heap sẽ ưu tiên lợi nhuận nhỏ nhất và không thực hiện lựa chọn đã được chứng minh.

Cách khai báo dạng:

```cpp
priority_queue<long long,
               vector<long long>,
               greater<long long>> heap;
```

là min-heap. Nếu dùng cách khai báo này ở một bài khác, cần khai báo header phù hợp cho `greater`, chẳng hạn `<functional>`.

Việc cần min-heap hay max-heap do thao tác cần thực hiện quyết định, không do cứ thấy bài tham lam là dùng cùng một loại heap.

### 12.5. Quên pop hoặc đưa một dự án vào nhiều lần

Nếu chỉ đọc `top()` rồi cộng lợi nhuận mà không `pop()`, cùng một dự án có thể được thực hiện lặp lại, trái với đề bài.

Nếu mỗi lượt đưa lại tất cả dự án đủ điều kiện mà không có con trỏ hay đánh dấu, một dự án cũng có thể xuất hiện nhiều lần trong heap. Lợi nhuận trùng nhau giữa các dự án thật là hợp lệ; bản ghi trùng do thêm lại cùng dự án là lỗi.

### 12.6. Trừ vốn tối thiểu như một khoản chi phí

Mã `capital += profit - requirement` giải một mô hình khác. Ở đề đang xét, `requirement` chỉ là điều kiện tham gia và lợi nhuận đã là phần tăng thuần.

Nếu một đề khác cho chi phí thực chi và doanh thu, cần xây dựng lại công thức cập nhật vốn trước khi chọn tiêu chí tham lam. Chỉ nhìn tên biến như `cost` hoặc `capital` mà không đọc định nghĩa có thể dẫn tới sai mô hình.

## 13. Khi nào không được áp dụng nguyên mẫu này?

### Lợi nhuận có thể âm

Với yêu cầu làm tối đa `K` dự án, việc tiếp tục lấy một lợi nhuận âm có thể làm kết quả kém hơn dừng.

Ví dụ có vốn `5`, `K = 1`, chỉ có dự án `(0,-3)`. Đoạn mã hiện tại sẽ trả `2`, trong khi không làm gì giữ được vốn `5`.

Đầu vào này nằm ngoài giả thiết của bài mẫu. Nếu đề thật cho lợi nhuận âm, phải phân tích lại điều kiện dừng và các tính chất cần dùng. Trong riêng mô hình chỉ có ngưỡng vốn và không có ràng buộc bổ sung, dự án làm giảm vốn không giúp mở khóa một ngưỡng vốn cao hơn.

### Dự án có quan hệ phụ thuộc riêng

Giả sử được làm `2` dự án. Ban đầu A và B đều làm được:

- A có lợi nhuận `4`.
- B có lợi nhuận `5`.
- C có lợi nhuận `100`, nhưng chỉ được làm sau A.

Chọn lợi nhuận hiện tại lớn nhất sẽ làm B rồi A, được tổng `9`. Làm A rồi C được tổng `104`.

Ở mô hình mới này, lựa chọn có thể mở khóa một dự án theo mã riêng, không chỉ theo lượng vốn. Vốn lớn hơn chưa chắc giữ lại mọi cơ hội của một lựa chọn khác. Chứng minh trao đổi của bài mẫu không còn đủ.

### Ứng viên có thời hạn hoặc điều kiện có thể mất đi

Nếu các dự án hết hạn theo thời gian, một ứng viên từng đủ điều kiện có thể không còn hợp lệ khi được lấy khỏi heap. Nếu vốn còn bị giảm bởi giao dịch khác, điều kiện ngưỡng cũng có thể mất.

Bạn phải xác định khi nào cần xóa ứng viên, có thể kiểm tra hợp lệ tại đỉnh hay không, và liệu tiêu chí ưu tiên có còn tối ưu. Việc đã biết cách dùng heap không tự giải quyết các câu hỏi đó.

### Mục tiêu hoặc số lượt thay đổi

“Tối đa `K` dự án” khác “phải làm đúng `K` dự án”. Nếu hết dự án hợp lệ trước khi đủ số lượng, bài bắt buộc đúng số lượt có thể yêu cầu báo không thể thực hiện.

Tối đa vốn cuối cũng khác tối đa số dự án hoặc tối thiểu tổng thời gian. Mỗi mục tiêu cần lựa chọn và chứng minh riêng.

## 14. Nhận diện mẫu sắp xếp kết hợp heap trong bài mới

Khi đọc đề, thử trả lời theo thứ tự sau:

1. **Ai đang được phép tham gia?** Tìm điều kiện ngưỡng như `requirement ≤ current`.
2. **Ngưỡng hiện tại biến đổi thế nào?** Có tăng đơn điệu để dùng một con trỏ không lùi hay không?
3. **Ai vẫn được phép tham gia về sau?** Ứng viên có hết hạn, mất hiệu lực hoặc bị dùng bởi một ràng buộc khác không?
4. **Trong tập hợp lệ, cần thao tác gì?** Lấy lớn nhất, lấy nhỏ nhất hay xóa phần tử kém nhất?
5. **Lựa chọn ấy có an toàn không?** Cần chứng minh trao đổi, quan hệ trội hoặc lập luận phù hợp với cấu trúc bài.
6. **Mỗi phần tử vào và ra cấu trúc bao nhiêu lần?** Dùng tổng số thao tác để phân tích độ phức tạp.

Một bản thiết kế thường gặp là:

```text
sắp đối tượng theo khóa điều kiện
đặt con trỏ ở đầu mảng
khởi tạo cấu trúc ứng viên

trong khi còn lượt quyết định:
    thêm toàn bộ đối tượng vừa đủ điều kiện
    loại đối tượng không còn hợp lệ nếu mô hình yêu cầu
    nếu không có lựa chọn:
        xử lý trạng thái dừng hoặc chuyển trạng thái theo đề
    lấy ứng viên theo tiêu chí đã chứng minh
    cập nhật trạng thái
```

Đây là khung tổ chức dữ liệu. Không thể điền một tiêu chí bất kỳ vào dòng “lấy ứng viên” rồi coi đó là lời giải đúng cho mọi bài.

Trong một số bài, heap lưu toàn bộ ứng viên chờ được chọn như bài mẫu. Trong bài khác, heap có thể lưu các phần tử đang được giữ trong lời giải và cho phép loại phần tử kém nhất khi vi phạm giới hạn. Trước khi viết mã, hãy diễn đạt bằng một câu chính xác rằng heap chứa gì.

## 15. Ca kiểm tra để tự đối chiếu

Mỗi dòng là một trường hợp độc lập. Các dự án được ghi bằng cặp `(vốn tối thiểu, lợi nhuận)`.

| W | K | Các dự án | Vốn cuối tối ưu | Ý nghĩa |
|---:|---:|---|---:|---|
| 7 | 0 | `(0,100)`, `(7,5)`, `(10,20)` | 7 | Không có lượt chọn |
| 0 | 2 | `(1,5)`, `(2,100)` | 0 | Không dự án nào mở khóa được từ đầu |
| 2 | 1 | `(0,1)`, `(2,10)` | 12 | Phải thêm mọi ứng viên trước khi chọn |
| 1 | 2 | `(1,2)`, `(3,100)` | 103 | Dự án mới mở khóa sau lần tăng vốn |
| 0 | 3 | `(0,1)`, `(1,2)`, `(3,4)` | 7 | Chuỗi mở khóa, heap có thể rỗng giữa các lượt |
| 1 | 2 | `(0,2)`, `(1,2)`, `(1,1)` | 5 | Hai dự án có cùng lợi nhuận |
| 0 | 2 | `(0,0)`, `(1,10)` | 0 | Lợi nhuận bằng 0 không mở khóa ngưỡng mới |
| 1 | 2 | `(1,9)`, `(2,3)`, `(4,20)`, `(10,30)` | 40 | Một bước mở khóa nhiều dự án |
| 1000000000000 | 1 | `(1000000000000,1000000000)` | 1001000000000 | So sánh tại đúng ngưỡng và kiểu số lớn |

Một ca giới hạn dễ suy ra đáp án là mọi dự án đều có `c_i = 0`, `p_i = 10^9`, vốn ban đầu bằng `0` và `K = n`. Khi đó vốn cuối là `n · 10^9`.

### Đối chiếu ý tưởng với vét cạn nhỏ

Khi tự luyện, có thể kiểm tra một thuật toán ứng viên trên `n` nhỏ, chẳng hạn `n ≤ 8`:

- Từ một trạng thái, thử lần lượt từng dự án chưa dùng và đang đủ vốn.
- Sau khi chọn, tăng vốn đúng lợi nhuận của dự án và giảm số lượt còn lại.
- Luôn xét cả phương án dừng vì đề yêu cầu tối đa `K` lượt.
- Lấy vốn cuối lớn nhất trong mọi chuỗi hợp lệ rồi so với cách tham lam.

Bộ vét cạn này liệt kê các thứ tự lựa chọn, không chỉ các tập con, vì khả năng thực hiện một tập dự án phụ thuộc vào việc có chuỗi mở khóa hợp lệ hay không. Chẳng hạn, với vốn `1`, dự án `(3,100)` chỉ làm được sau dự án `(1,2)`.

Nên sinh nhiều giá trị bằng nhau, nhiều dự án vừa đúng ngưỡng, và các bước tăng vốn mở khóa một loạt ứng viên. Một sai khác nhỏ sẽ giúp phân biệt lỗi mô hình, lỗi chọn đỉnh heap và lỗi quản lý con trỏ.

Các đáp án trong bài dùng để đối chiếu bằng lập luận. Bài không cung cấp một lần chạy mã, benchmark hay kết quả chấm tự động đã thực hiện.

## 16. Câu hỏi tự kiểm tra

### Câu 1: Vì sao không sắp theo lợi nhuận ngay từ đầu rồi chọn K dự án đầu tiên?

**Trả lời:** Một dự án lợi nhuận cao có thể chưa đủ điều kiện với vốn hiện tại. Ta phải quản lý điều kiện tham gia riêng với mức ưu tiên. Sắp theo ngưỡng giúp mở khóa đúng lúc; heap theo lợi nhuận giúp chọn tốt nhất trong tập đã mở khóa.

### Câu 2: Có phải mỗi lượt chỉ cần thêm dự án có yêu cầu nhỏ nhất còn lại?

**Trả lời:** Không. Phải thêm tất cả dự án có yêu cầu không vượt vốn hiện tại. Nếu bỏ sót một dự án đã hợp lệ, heap không đại diện đầy đủ cho tập lựa chọn và đỉnh heap có thể không phải lợi nhuận lớn nhất thực sự.

### Câu 3: Vì sao không cần xóa một dự án trong heap khi vốn thay đổi?

**Trả lời:** Trong mô hình này, vốn chỉ tăng hoặc giữ nguyên. Một ngưỡng đã đạt vẫn tiếp tục được đạt. Đó là tính chất của đề bài, không phải một bảo đảm chung của heap.

### Câu 4: Nếu hai dự án có cùng lợi nhuận, dùng mã dự án nhỏ hơn để phá hòa có làm sai không?

**Trả lời:** Không trong mô hình đã cho. Cả hai đều đang đủ điều kiện, cùng tăng vốn một lượng và không có phụ thuộc riêng hay thời hạn. Bằng chứng lựa chọn an toàn chỉ cần lợi nhuận lớn nhất, không cần một mã cụ thể.

### Câu 5: Tại sao chứng minh phải xét cả trường hợp dự án g đã nằm trong chuỗi tối ưu?

**Trả lời:** Nếu chỉ thay dự án đầu bằng `g` rồi giữ nguyên phần sau, có thể dùng `g` hai lần. Khi `g` đã xuất hiện ở sau, phải đổi chỗ với dự án đầu và chứng minh thứ tự mới vẫn hợp lệ.

### Câu 6: Có vòng while trong vòng for thì chi phí có phải O(nK) không?

**Trả lời:** Không. Mỗi lần chạy thân `while` tăng `idx`, và `idx` không bao giờ giảm. Tổng số lần đưa dự án vào heap không vượt `n`, nên tổng chi phí các lần thêm là `O(n log n)`, cộng với tối đa `K` lần lấy ra.

### Câu 7: Điều gì phải đúng trước khi gọi top()?

**Trả lời:** Phải hoàn tất việc thêm mọi ứng viên mới và kiểm tra heap không rỗng. Sau đó, bất biến cho biết đỉnh heap là lợi nhuận lớn nhất trong đúng tập dự án đang đủ điều kiện và chưa dùng.