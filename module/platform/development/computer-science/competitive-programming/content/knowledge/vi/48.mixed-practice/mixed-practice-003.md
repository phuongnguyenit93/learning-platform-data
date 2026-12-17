# Giải bài kết hợp tìm kiếm đáp án, tham lam và cấu trúc dữ liệu

Một bài thi thường không nói sẵn cần dùng thuật toán nào. Ta phải biến mục tiêu tối ưu thành một câu hỏi đúng/sai, giải câu hỏi đó đủ nhanh, rồi ghép các thành phần thành lời giải hoàn chỉnh.

Bài này dùng một tình huống xuyên suốt: **phân công công việc trong ít ngày nhất dưới một ngân sách thuê người**. Ba thành phần có vai trò riêng:

- **Tìm kiếm nhị phân trên đáp án**: tìm số ngày nhỏ nhất.
- **Tham lam**: xử lý công việc khó trước, thuê người rẻ nhất trong số người đang đủ khả năng.
- **Hàng đợi ưu tiên cực tiểu**: duy trì lựa chọn rẻ nhất mà không phải quét lại mọi người.

Đích đến không chỉ là có mã chạy được, mà còn giải thích được vì sao cách chọn đúng, ước lượng tài nguyên và tự tạo kiểm thử trước khi nộp.

## 1. Đề bài thực hành

Có `n` công việc độc lập. Công việc thứ `i` có độ khó `a[i]`.

Có `m` người có thể thuê. Người thứ `j` có:

- Năng lực `s[j]`: chỉ làm được công việc có độ khó không vượt quá `s[j]`.
- Chi phí thuê một lần `c[j]`: trả đúng một lần nếu giao ít nhất một công việc cho người đó.

Mỗi người làm được **tối đa một công việc mỗi ngày**. Mọi người có thể làm song song, đều sẵn sàng từ ngày đầu; các công việc không có thứ tự phụ thuộc hay thời hạn riêng. Một công việc phải do đúng một người thực hiện và không được chia nhỏ.

Tổng chi phí thuê không vượt quá ngân sách `B`. Hãy tìm số ngày nhỏ nhất để hoàn thành tất cả công việc và đưa ra một cách phân công. Nếu không có cách nào, in `-1`.

### Ràng buộc

- `1 ≤ n, m ≤ 200000`.
- `1 ≤ a[i], s[j] ≤ 10^9`.
- `0 ≤ c[j] ≤ 10^9`.
- `0 ≤ B ≤ 10^18`.
- Tất cả giá trị đều là số nguyên.

Chi phí bằng không là hợp lệ. Chi phí không tính theo ngày và cũng không tính theo số công việc.

### Định dạng vào

```text
n m B
a[1] a[2] ... a[n]
s[1] c[1]
s[2] c[2]
...
s[m] c[m]
```

### Định dạng ra

Nếu vô nghiệm:

```text
-1
```

Nếu có nghiệm:

```text
D
p[1] p[2] ... p[n]
```

Trong đó `D` là số ngày nhỏ nhất, `p[i]` là chỉ số người thực hiện công việc thứ `i` **theo thứ tự đầu vào**, đánh số từ `1` đến `m`. Nếu có nhiều cách phân công tối ưu, in cách nào cũng được. Không cần in lịch từng ngày.

### Ví dụ

**Đầu vào**

```text
7 5 12
4 9 1 8 3 6 8
9 7
8 4
6 3
4 2
9 8
```

**Một đầu ra hợp lệ**

```text
3
3 1 4 1 3 3 1
```

Người 1 làm ba công việc có độ khó `9, 8, 8`; người 3 làm `6, 4, 3`; người 4 làm `1`. Tổng phí thuê là `7 + 3 + 2 = 12`. Không ai nhận quá ba công việc, nên có thể hoàn thành trong ba ngày.

Phần chứng minh tối ưu sẽ giải thích vì sao không thể hoàn thành trong hai ngày với ngân sách này.

## 2. Đọc ràng buộc để tìm điểm vào

Nếu thử mọi cách gán một trong `m` người cho từng công việc, số khả năng lên tới `m^n`. Ngay cả việc quét tất cả người để chọn người cho mỗi công việc cũng có thể mất `O(nm)`, không phù hợp với `n, m` tới `200000`.

Đừng bắt đầu bằng câu hỏi “thuê những ai?”. Hãy cố định một số ngày `D` và hỏi:

> Có thể phân công tất cả công việc với tổng chi phí không quá `B`, khi mỗi người nhận tối đa `D` công việc không?

Đây là bài toán kiểm tra khả thi. Vì không có phụ thuộc hay thời hạn riêng, “nhận tối đa `D` công việc” tương đương “làm xong trong `D` ngày”: người nhận `k ≤ D` việc chỉ cần làm lần lượt một việc mỗi ngày trong `k` ngày đầu.

Gọi kết quả kiểm tra là `F(D)`.

## 3. Vì sao tìm kiếm nhị phân trên số ngày được?

Nếu phân công được trong `D` ngày, giữ nguyên phân công đó cũng hoàn thành trong `D + 1` ngày. Ngân sách và năng lực không thay đổi.

Vì vậy:

```text
D tăng:   1   2   3   4   5   ...
F(D):     sai sai đúng đúng đúng ...
```

Ta cần vị trí **đúng đầu tiên**.

Cận trên có thể chọn là `n`: nếu có nghiệm bất kỳ, ít nhất một người được dùng phải làm được công việc khó nhất và có chi phí không quá `B` vì các chi phí không âm. Người đó làm được mọi công việc và có thể làm hết trong `n` ngày. Do đó, nếu `F(n)` sai thì toàn bài vô nghiệm.

Điểm khó thật sự không phải vòng nhị phân, mà là xây dựng `F(D)` đúng và đủ nhanh.

## 4. Xây dựng phép kiểm tra cho một D cố định

### 4.1. Sắp xếp và giữ chỉ số gốc

Sắp xếp:

- Công việc theo độ khó giảm dần, mỗi công việc lưu thêm chỉ số ban đầu.
- Người theo năng lực giảm dần, mỗi người lưu chi phí và chỉ số ban đầu.

Gọi dãy độ khó sau sắp xếp là:

`a[0] ≥ a[1] ≥ ... ≥ a[n-1]`.

Nên xử lý công việc khó trước vì nó có ít người đủ khả năng hơn. Nếu dùng hết người giỏi cho việc dễ trước, các việc khó có thể không còn ai làm.

### 4.2. Gom thành các khối tối đa D công việc

Xét lần lượt các vị trí `0, D, 2D, ...`. Tại vị trí `i`, khối hiện tại là:

`i, i+1, ..., min(n-1, i+D-1)`.

Khối chứa tối đa `D` công việc. Chỉ cần một người có năng lực ít nhất `a[i]` là người đó làm được cả khối.

Ta sẽ thuê một người chưa dùng cho mỗi khối. Đây không chỉ là mẹo để giảm số vòng lặp: cần chứng minh rằng việc bắt một người nhận cả khối không loại mất nghiệm tốt. Phần 6 đưa ra lập luận đổi chỗ cho điều này.

### 4.3. Trong những người đủ năng lực, chọn người rẻ nhất

Với khối bắt đầu tại `i`:

1. Thêm mọi người chưa xét có `s[j] ≥ a[i]` vào một min-heap.
2. Nếu heap rỗng, không ai còn lại làm được công việc khó nhất của khối: trả về sai.
3. Lấy người có chi phí nhỏ nhất khỏi heap.
4. Cộng phí thuê. Nếu tổng vượt `B`, trả về sai.
5. Gán toàn bộ khối cho người vừa lấy và chuyển sang khối tiếp theo.

Heap lưu cặp `(chi phí, chỉ số người)`. Dùng chỉ số để truy vết và làm thứ tự phụ khi chi phí bằng nhau.

**Người được lấy ra không được đưa lại vào heap.** Người đó đã dành sức chứa cho khối hiện tại. Những người chưa chọn vẫn ở lại heap; khi yêu cầu năng lực giảm xuống, họ vẫn đủ khả năng cho khối sau.

### 4.4. Vì sao chỉ cần một con trỏ trên danh sách người?

Do danh sách người đã giảm dần theo năng lực, tại một khối ta đẩy tiếp các người đủ năng lực từ vị trí con trỏ. Khối sau không khó hơn khối trước, nên chỉ có thêm người trở nên hợp lệ.

Trong một lần kiểm tra:

- Mỗi người được đẩy vào heap tối đa một lần.
- Mỗi người được lấy ra tối đa một lần.
- Không cần xóa người “không còn đủ năng lực”, vì yêu cầu chỉ giảm.

Đây là mẫu kết hợp **quét theo ngưỡng đơn điệu + hàng đợi ưu tiên**.

## 5. Chạy tay ví dụ

Dãy độ khó sau sắp xếp:

```text
9 8 8 6 4 3 1
```

Danh sách người ban đầu:

| Chỉ số | Năng lực | Phí thuê |
|---|---:|---:|
| 1 | 9 | 7 |
| 2 | 8 | 4 |
| 3 | 6 | 3 |
| 4 | 4 | 2 |
| 5 | 9 | 8 |

### Thử D = 3

| Khối | Độ khó các việc | Người đang đủ khả năng và chưa dùng | Chọn | Tổng phí |
|---|---|---|---:|---:|
| 1 | 9, 8, 8 | 1: phí 7; 5: phí 8 | 1 | 7 |
| 2 | 6, 4, 3 | 2: phí 4; 3: phí 3; 5: phí 8 | 3 | 10 |
| 3 | 1 | 2: phí 4; 4: phí 2; 5: phí 8 | 4 | 12 |

Có cách hoàn thành trong ba ngày, đúng ngân sách.

### Thử D = 2

Nếu tiếp tục tham lam tới hết mà tạm bỏ qua việc dừng sớm vì ngân sách:

| Khối | Độ khó các việc | Người được chọn | Phí |
|---|---|---:|---:|
| 1 | 9, 8 | 1 | 7 |
| 2 | 8, 6 | 2 | 4 |
| 3 | 4, 3 | 4 | 2 |
| 4 | 1 | 3 | 3 |

Tổng phí nhỏ nhất là `16 > 12`, nên hai ngày không khả thi. Mã có thể dừng ngay ở khối thứ ba vì tổng đã là `13`.

Sau khi chứng minh phép kiểm tra tối ưu chi phí, hai kết quả `F(2) = sai` và `F(3) = đúng` đủ kết luận đáp án là `3`.

## 6. Chứng minh tính đúng đắn của tham lam

Ta chứng minh một mệnh đề mạnh: với `D` cố định, nếu tồn tại một cách phân công hợp lệ cho các công việc còn lại, có thể biến đổi nó để tuân theo lựa chọn của thuật toán ở khối hiện tại mà không tăng chi phí.

Giả sử các khối trước đã được cố định. Chỉ xét những người chưa dùng và những công việc còn lại.

Gọi:

- `x` là công việc khó nhất còn lại.
- `K` là tối đa `D` công việc khó nhất còn lại, gồm cả `x`.
- `g` là người rẻ nhất chưa dùng có khả năng làm `x`, tức người thuật toán chọn.

### 6.1. Có thể bảo đảm nghiệm dùng người g

Lấy một cách phân công hợp lệ bất kỳ cho phần còn lại.

- Nếu nghiệm đã dùng `g`, giữ nguyên tập người thuê ở bước này.
- Nếu nghiệm chưa dùng `g`, gọi `h` là người đang làm `x`. Cả `g` và `h` đều đủ khả năng làm `x`, nên `c[g] ≤ c[h]`. Thay `h` bằng `g` và chuyển tất cả việc của `h` cho `g`.

Phép thay hợp lệ: mọi công việc còn lại đều không khó hơn `x`, còn `g` làm được `x`. Số công việc chuyển sang không quá `D`. Chi phí không tăng.

### 6.2. Có thể cho g nhận toàn bộ khối K

Sau bước trên, nghiệm đã dùng `g`, nhưng có thể giao cho `g` một tập việc không liên tiếp trong thứ tự độ khó.

Ta đổi để `g` nhận đúng khối `K`:

- `g` làm được mọi việc trong `K`, vì làm được việc khó nhất `x`.
- Các việc ngoài `K` mà trước đó `g` đang làm đều không khó hơn bất kỳ việc nào trong `K`.
- Khi chuyển một việc trong `K` từ người khác sang `g`, người đó có một chỗ trống. Có thể chuyển một việc cũ của `g` ở ngoài `K` vào chỗ trống đó, vì việc chuyển tới không khó hơn việc người đó vừa nhường.

Có đủ chỗ trống để chuyển hết việc cũ bên ngoài không? Nếu `|K| = D` và `g` vốn làm `t` việc trong `K`, người khác đang giữ `D - t` việc trong khối, còn `g` có nhiều nhất `D - t` việc ngoài khối. Nếu khối cuối có ít hơn `D` việc thì `K` chính là toàn bộ việc còn lại, không có việc ngoài khối cần chuyển.

Vì thế mọi công việc vẫn được xử lý, năng lực vẫn đủ và không ai vượt sức chứa `D`. Không cần thuê người mới. Người nào không còn việc có thể bỏ đi; chi phí không tăng vì phí thuê không âm.

### 6.3. Áp dụng lặp lại

Hai bước đổi chỗ cho thấy ta luôn cố định được lựa chọn “người rẻ nhất đủ khả năng nhận cả khối khó nhất” mà không làm mất một nghiệm có chi phí tốt hơn.

Lặp lại cho các khối tiếp theo:

- Nếu có nghiệm, tồn tại nghiệm không đắt hơn tuân theo toàn bộ lựa chọn của thuật toán.
- Nếu thuật toán hoàn thành, phân công của nó hợp lệ và có tổng phí nhỏ nhất cho `D` đã chọn.
- Nếu heap rỗng, không còn ai có thể nhận công việc khó nhất còn lại.
- Nếu tổng phí đã vượt `B`, không thể có nghiệm trong ngân sách: các lựa chọn đã cố định không thể bị thay bằng một tiền tố rẻ hơn để cứu tổng phí, và phí của phần còn lại không âm.

Do đó phép kiểm tra trả đúng kết quả. Kết hợp với tính đơn điệu của `F(D)`, tìm kiếm nhị phân trả về số ngày nhỏ nhất.

## 7. Cài đặt C++17 hoàn chỉnh

Việc sắp xếp được thực hiện **một lần bên ngoài** phép kiểm tra. Mỗi lần gọi `feasible` phải tạo lại heap, tổng chi phí và con trỏ người; không được dùng trạng thái sót từ lần thử trước.

```cpp
#include <algorithm>
#include <functional>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

using int64 = long long;

struct Task {
    int difficulty;
    int id;
};

struct Worker {
    int skill;
    int64 cost;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    int64 budget;
    cin >> n >> m >> budget;

    vector<Task> tasks(n);
    for (int i = 0; i < n; ++i) {
        cin >> tasks[i].difficulty;
        tasks[i].id = i;
    }

    vector<Worker> workers(m);
    for (int j = 0; j < m; ++j) {
        cin >> workers[j].skill >> workers[j].cost;
        workers[j].id = j + 1;
    }

    sort(tasks.begin(), tasks.end(),
         [](const Task& x, const Task& y) {
             if (x.difficulty != y.difficulty)
                 return x.difficulty > y.difficulty;
             return x.id < y.id;
         });

    sort(workers.begin(), workers.end(),
         [](const Worker& x, const Worker& y) {
             if (x.skill != y.skill)
                 return x.skill > y.skill;
             return x.id < y.id;
         });

    auto feasible = [&](int days, vector<int>* assignment) -> bool {
        // (cost, original worker id), smallest cost on top
        using Candidate = pair<int64, int>;
        priority_queue<Candidate, vector<Candidate>,
                       greater<Candidate>> available;

        int nextWorker = 0;
        int64 spent = 0;

        for (int first = 0; first < n; first += days) {
            int required = tasks[first].difficulty;

            while (nextWorker < m &&
                   workers[nextWorker].skill >= required) {
                available.push({
                    workers[nextWorker].cost,
                    workers[nextWorker].id
                });
                ++nextWorker;
            }

            if (available.empty()) return false;

            auto [cost, workerId] = available.top();
            available.pop();

            spent += cost;
            if (spent > budget) return false;

            // During binary search, no need to write assignments.
            if (assignment != nullptr) {
                int last = min(n, first + days);
                for (int k = first; k < last; ++k) {
                    (*assignment)[tasks[k].id] = workerId;
                }
            }
        }

        return true;
    };

    if (!feasible(n, nullptr)) {
        cout << -1 << '\n';
        return 0;
    }

    int low = 1, high = n;
    while (low < high) {
        int mid = low + (high - low) / 2;
        if (feasible(mid, nullptr)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    vector<int> answer(n);
    feasible(low, &answer); // low is known to be feasible

    cout << low << '\n';
    for (int i = 0; i < n; ++i) {
        if (i > 0) cout << ' ';
        cout << answer[i];
    }
    cout << '\n';
    return 0;
}
```

### Các chi tiết cài đặt cần giữ đúng

- `priority_queue` mặc định của C++ là max-heap. Cần `greater<Candidate>` để lấy chi phí nhỏ nhất.
- `skill >= required`, không phải `>`: năng lực bằng độ khó vẫn làm được.
- `first += days` đi theo khối. Khối cuối dùng `min(n, first + days)`.
- Chỉ số công việc trong mảng đã sắp xếp khác chỉ số đầu vào. Ghi đáp án qua `tasks[k].id`.
- Thuê một người chỉ cộng phí một lần, khi lấy người đó khỏi heap.
- `spent`, `cost` và `budget` dùng số nguyên 64 bit. Tổng phí tối đa theo ràng buộc là `200000 × 10^9 = 2 × 10^14`, vượt số nguyên 32 bit có dấu.
- Phân công được dựng lại đúng một lần ở đáp án cuối. Không lấy phân công từ lần kiểm tra giữa chừng, vì lần kiểm tra sau có thể thất bại hoặc sử dụng một `D` khác.

## 8. Độ phức tạp và giới hạn tài nguyên

Đặt `q = ceil(n / D)` là số khối của một lần kiểm tra.

- Sắp xếp ban đầu: `O(n log n + m log m)`.
- Trong một lần kiểm tra, tối đa `m` lần đẩy và `q` lần lấy heap, cùng `O(m + q)` bước quét.
- Thời gian kiểm tra, chưa dựng phân công: `O((m + q) log(m + 1))`.
- Một lần dựng phân công cuối cùng thêm `O(n)`.
- Tìm kiếm nhị phân gọi kiểm tra `O(log(n + 1))` lần; cận trên gọn cho toàn bộ là `O((n + m) log(n + m + 1) log(n + 1))`.
- Bộ nhớ: `O(n + m)` cho dữ liệu, heap và phân công.

Với `n, m ≤ 200000`, việc tìm kiếm nhị phân chỉ cần khoảng 18 lần chia đôi miền số ngày. Điều quan trọng là mỗi lần kiểm tra không còn vòng lặp lồng `n × m` và không sắp xếp lại dữ liệu.

## 9. Những cách làm dễ sai

### Chọn người rẻ nhất toàn bộ rồi mới kiểm tra năng lực

Người rẻ nhất có thể không làm được khối khó nhất. Heap chỉ được chứa những người đã đủ năng lực theo ngưỡng hiện tại.

### Chọn người có năng lực vừa đủ nhất

Năng lực sát yêu cầu không đồng nghĩa rẻ. Với một công việc khó `5`, người năng lực `5`, phí `100` không tốt bằng người năng lực `10`, phí `1`. Không có lý do trả thêm để “tiết kiệm năng lực” khi xử lý việc khó nhất còn lại.

### Quét từ công việc dễ lên khó

Ví dụ hai công việc `1, 10`, hai người lần lượt là `(năng lực 10, phí 1)` và `(năng lực 1, phí 2)`, mỗi người nhận tối đa một việc. Chọn người rẻ nhất cho việc dễ trước sẽ dùng mất người duy nhất làm được việc khó, dù có nghiệm dùng cả hai người.

### Chỉ kiểm tra số người và tổng sức chứa

Điều kiện `m × D ≥ n` là cần nhưng chưa đủ. Mọi người có thể quá yếu, hoặc tập người đủ mạnh quá đắt.

### Mở lại sức chứa của người đã được chọn

Lấy một người khỏi heap rồi đưa trở lại có thể giao nhiều khối cho cùng người và làm quá `D` việc. Một lần lấy tương ứng một lần dùng người đó trong toàn bộ phép kiểm tra.

### Tìm kiếm nhị phân sai đại lượng

Tính khả thi đơn điệu theo số ngày, nhưng không có quy tắc “thử người tiếp theo sẽ luôn tốt hơn” theo chỉ số đầu vào. Chỉ tìm kiếm nhị phân trên miền mà ta đã chứng minh có dạng sai rồi đúng.

## 10. Tự kiểm thử trước khi nộp

Không chỉ so khớp một dòng đáp án mẫu. Vì cách phân công có thể không duy nhất, cần kiểm tra **tính hợp lệ** của phân công.

### Bộ ca nhỏ nên có

| Mục tiêu | Dữ liệu chính | Kết quả cần đạt |
|---|---|---|
| Nhỏ nhất, phí bằng 0 | Một việc độ khó 5; một người `(5, 0)`; `B = 0` | Đáp án 1 |
| Không ai đủ mạnh | Một việc độ khó 6; người duy nhất `(5, 0)` | `-1` |
| Phí vượt ngân sách | Một việc độ khó 5; người `(5, 4)`; `B = 3` | `-1` |
| Chỉ một người | Bốn việc `4, 1, 3, 2`; người `(4, 7)`; `B = 7` | Đáp án 4 |
| Làm song song tối đa | Ba việc đều khó 2; ba người đều `(2, 1)`; `B = 3` | Đáp án 1 |
| Khối cuối ngắn | Năm việc đều khó 1; hai người đều `(1, 1)`; `B = 2` | Đáp án 3 |
| Biên năng lực | Một việc khó 10; người `(10, 2)`; `B = 2` | Năng lực bằng vẫn hợp lệ |
| Vượt số nguyên 32 bit | Ba việc khó 1; ba người đều `(1, 10^9)`; `B = 3 × 10^9` | Đáp án 1 |

Thêm các ca độ khó trùng nhau, chi phí trùng nhau, ngân sách vừa đủ hoặc thiếu đúng một đơn vị, và đầu vào không theo thứ tự độ khó.

### Viết bộ kiểm tra kết quả

Với đầu ra `D, p[1..n]`:

1. Mỗi `p[i]` nằm trong `[1, m]`.
2. Người được giao đủ năng lực: `s[p[i]] ≥ a[i]`.
3. Đếm số công việc mỗi người; mọi số đếm không vượt `D`.
4. Cộng phí của **các người khác nhau được dùng**, tổng không vượt `B`.

Các điều kiện này xác nhận tính khả thi, chưa xác nhận tối ưu. Để kiểm tra tối ưu trên dữ liệu nhỏ, có thể dùng một lời giải vét cạn độc lập.

### Đối chiếu với vét cạn

Với `n ≤ 7`, `m ≤ 4`:

- Liệt kê mọi phép gán từng công việc cho một người đủ năng lực.
- Với mỗi phép gán, tính tổng phí thuê theo tập người đã dùng.
- Nếu không vượt ngân sách, số ngày của phép gán là số công việc lớn nhất mà một người nhận.
- Lấy số ngày nhỏ nhất trong tất cả phép gán; nếu không có phép gán hợp lệ thì đáp án là `-1`.

Sinh nhiều dữ liệu nhỏ với năng lực, độ khó và phí trong miền nhỏ để có nhiều trường hợp bằng nhau. So sánh số ngày của lời giải nhanh với vét cạn; đồng thời kiểm tra riêng tính hợp lệ của phân công in ra.

Khi có sai khác, giữ lại toàn bộ đầu vào làm ca hồi quy. Không sửa theo phỏng đoán từ riêng thông báo của hệ thống chấm.

## 11. Đọc phản hồi hệ thống chấm để sửa đúng chỗ

| Phản hồi | Những chỗ nên kiểm tra trước |
|---|---|
| Wrong Answer | Chiều heap, điều kiện `>=`, chỉ số gốc, phí tính lặp, khối cuối, thiếu kiểm tra vô nghiệm |
| Time Limit Exceeded | Quét toàn bộ người cho từng khối, sắp xếp trong mỗi lần kiểm tra, dựng lịch chi tiết không cần thiết |
| Runtime Error | Gọi `top()` khi heap rỗng, vượt chỉ số ở khối cuối hoặc con trỏ người |
| Memory Limit Exceeded | Lưu mọi phân công thử hoặc ma trận người-công việc thay vì dữ liệu tuyến tính |

Đây là hướng khoanh vùng, không phải kết luận nguyên nhân. Hãy tạo ca nhỏ tái hiện lỗi rồi lần theo các bất biến: heap chỉ chứa người đủ năng lực chưa dùng, mỗi người lấy tối đa một lần, mỗi khối nhận đúng một người.

## 12. Tự đối chiếu sau khi học

Trước khi xem lại mã, thử trả lời:

1. Vì sao “tăng số ngày” không thể biến một nghiệm hợp lệ thành vô nghiệm?
2. Vì sao người rẻ nhất chỉ được chọn trong nhóm làm được công việc khó nhất còn lại?
3. Trong lập luận đổi chỗ, vì sao một việc cũ ngoài khối luôn chuyển được cho người vừa nhường việc trong khối?
4. Vì sao phí thuê không âm cho phép dừng khi tổng phí vượt ngân sách?
5. Vì sao có thể để những người chưa chọn ở lại heap cho khối sau?
6. Khi nào một dòng phân công đúng vẫn chưa đủ chứng minh đáp án số ngày là tối ưu?

**Điểm cần nhớ:** tách tối ưu thành kiểm tra khả thi chỉ là bước đầu. Phép kiểm tra cần một quy tắc tham lam có chứng minh; cấu trúc dữ liệu chỉ giúp thực hiện quy tắc đó nhanh hơn. Thứ tự lập luận nên là **mô hình hóa → đơn điệu → tham lam → chứng minh đổi chỗ → min-heap → kiểm thử**.
