# Sử dụng monotonic queue cho cực trị trong cửa sổ

Cho một dãy, cần tìm số lớn nhất hoặc nhỏ nhất trong từng đoạn gồm `K` phần tử liên tiếp. Hai cửa sổ kề nhau dùng chung gần hết dữ liệu: bỏ một phần tử bên trái và nhận một phần tử bên phải.

Nếu quét lại toàn bộ mỗi cửa sổ, thời gian có thể lên tới `O(nK)`. **Monotonic queue**, thường được cài bằng deque, khai thác việc cửa sổ chỉ dịch về phía trước để giữ một tập ứng viên nhỏ. Đầu deque luôn cho cực trị hiện tại.

Ý tưởng quyết định là: một phần tử cũ có thể bị bỏ vĩnh viễn nếu có phần tử mới không kém nó về giá trị và tồn tại trong mọi cửa sổ tương lai còn có thể chứa nó. Đây là một quan hệ trội, không chỉ là thủ thuật sắp xếp deque.

Bài học xây dựng deque cực đại và cực tiểu, chứng minh các bất biến, xử lý giá trị trùng nhau, phân tích thời gian khấu hao và triển khai C++17 cho mọi cửa sổ dài `K`.

## 1. Bài toán và quy ước cửa sổ

Cho mảng `a[0..n-1]` và số nguyên `K`. Với mỗi đoạn liên tiếp dài đúng `K`, in cả phần tử nhỏ nhất và lớn nhất.

Giới hạn:

- `1≤n≤200000`.
- `1≤K≤n`.
- `-10^9≤a[i]≤10^9`.
- Các phần tử bằng nhau được xem là những lần xuất hiện ở các vị trí khác nhau.
- Cần giá trị cực trị, chưa yêu cầu chỉ số đạt cực trị.

Có đúng:

\[
n-K+1
\]

cửa sổ. Cửa sổ kết thúc tại `i`, sau khi đã có đủ `K` phần tử, là đoạn đóng:

\[
[i-K+1,i].
\]

Một chỉ số `j` hết hạn tại bước này nếu:

\[
j<i-K+1,
\]

hay tương đương `j≤i-K`.

### Đầu vào và đầu ra

Dòng đầu chứa `n K`. Dòng tiếp theo chứa `n` giá trị.

- Dòng thứ nhất của đầu ra chứa cực tiểu của các cửa sổ theo thứ tự trái sang phải.
- Dòng thứ hai chứa cực đại theo cùng thứ tự.

```text
Input
8 3
1 3 -1 -3 5 3 6 7

Output
-1 -3 -3 -3 3 3
3 3 5 5 6 7
```

Ví dụ cửa sổ thứ ba gồm `[-1,-3,5]`, có cực tiểu `-3`, cực đại `5`. Không thay đổi thứ tự phần tử đầu vào để xử lý: cửa sổ liên tiếp phụ thuộc thứ tự gốc.

## 2. Vì sao không chỉ lưu một giá trị lớn nhất?

Khi thêm một số mới, cập nhật `currentMax=max(currentMax,newValue)` là đủ nếu chỉ mở rộng đoạn. Nhưng khi phần tử lớn nhất cũ rời cửa sổ, cần biết ứng viên nào thay thế nó.

Xét dãy `[5,4,3]`, `K=2`:

- Cửa sổ `[5,4]` có cực đại `5`.
- Khi `5` rời đi, cửa sổ `[4,3]` có cực đại `4`.

Nếu trước đó chỉ giữ `5`, không còn dữ liệu để tìm `4` mà không quét lại. Vì vậy cấu trúc cần giữ một số ứng viên dự phòng.

Ngược lại, không cần giữ mọi phần tử. Với `[5,1,4]`, sau khi nhận `4`, phần tử `1` không thể là cực đại của bất kỳ cửa sổ tương lai nào còn chứa nó: các cửa sổ ấy cũng chứa `4`, mới hơn và lớn hơn.

Deque giữ đúng những ứng viên chưa bị loại bởi quan hệ này. Nó cho phép xóa ở cả đầu lẫn cuối:

- Xóa đầu khi chỉ số rời khỏi cửa sổ.
- Xóa cuối khi ứng viên bị phần tử mới làm trội.

Một queue chỉ hỗ trợ thêm cuối và bỏ đầu không đủ cho bước xóa đuôi.

## 3. Giữ chỉ số thay vì chỉ giữ giá trị

Trong deque cực đại, lưu các chỉ số:

\[
q_0<q_1<\cdots<q_t.
\]

Giá trị của ứng viên được lấy bằng `a[q_j]`.

Lưu chỉ số giúp phân biệt:

- Hai lần xuất hiện có cùng giá trị.
- Phần tử đã hết hạn với phần tử vẫn còn trong cửa sổ.
- Giá trị cực trị với vị trí tạo ra nó nếu đề cần mở rộng đầu ra.

Ví dụ `[5,5,1]`, `K=2`, hai lần xuất hiện của `5` rời cửa sổ ở hai thời điểm khác nhau. Một cấu trúc chỉ giữ số `5` mà không biết lần xuất hiện nào đang đại diện cho nó sẽ khó xử lý việc hết hạn đúng.

Có cách lưu giá trị cùng số lần hoặc thông tin thời gian tương ứng, nhưng đó vẫn là việc giữ thông tin phân biệt vòng đời. Bản chỉ số là cách trực tiếp và dễ kiểm tra cho bài này.

## 4. Quan hệ trội cho cực đại

Giả sử `u<v` và:

\[
a[u]\le a[v].
\]

Kể từ khi nhận vị trí `v`, xét một cửa sổ tương lai có đầu phải ít nhất `v`. Nếu nó còn chứa `u`, thì nó cũng chứa `v` vì:

- `v` nằm sau `u`, nên không ở bên trái đầu cửa sổ nếu `u` còn hợp lệ.
- `v` không vượt đầu phải của cửa sổ đang xét.

Giá trị ở `v` lại không nhỏ hơn giá trị ở `u`. Vì vậy `u` không còn cần để trả **giá trị cực đại** của cửa sổ nào như vậy.

Ngoài ra `v` hết hạn không sớm hơn `u`. Không có tình huống `v` đã rời cửa sổ nhưng `u` vẫn ở lại trong một lượt dịch chỉ tiến về phải.

Do đó có thể xóa `u` vĩnh viễn khỏi tập ứng viên.

### Tại sao chỉ cần xóa từ cuối deque?

Các chỉ số tăng theo thời gian, và ta sẽ duy trì giá trị giảm dần từ đầu tới cuối. Những giá trị không lớn hơn `a[v]` ở cuối tạo thành một hậu tố ứng viên có thể bị loại.

Lặp xóa đuôi tới khi:

- Deque rỗng; hoặc
- Phần tử cuối còn có giá trị lớn hơn `a[v]`.

Sau đó thêm `v` ở cuối. Thứ tự chỉ số vẫn tăng, thứ tự giá trị lại giảm nghiêm ngặt.

Không xóa đầu chỉ vì phần tử mới nhỏ hơn đầu: phần tử đầu lớn hơn vẫn có thể là cực đại của cửa sổ hiện tại và nhiều cửa sổ sau.

## 5. Thuật toán deque cực đại

Tại mỗi chỉ số `i` tăng từ `0` tới `n-1`:

```text
1. Xóa các đầu deque có chỉ số <= i-K.
2. Trong khi đuôi có giá trị <= a[i], xóa đuôi.
3. Thêm chỉ số i vào cuối deque.
4. Nếu i >= K-1, đọc a[deque.front()] làm cực đại cửa sổ.
```

Bước `1` chỉ loại ứng viên đã hết thời gian tham gia. Bước `2` loại ứng viên vẫn có thể nằm trong cửa sổ nhưng không còn cần cho cực đại.

Cả hai lý do xóa cần được phân biệt. Không chờ phần tử bị trội tới lúc hết hạn mới xóa, và cũng không giữ một phần tử hết hạn chỉ vì nó có giá trị rất lớn.

### Các bất biến sau khi thêm i

- Mọi chỉ số trong deque thuộc đoạn đang xét `[max(0,i-K+1),i]`.
- Chỉ số tăng nghiêm ngặt từ đầu tới cuối.
- Giá trị giảm nghiêm ngặt nếu xóa đuôi với điều kiện `<=`.
- Mỗi phần tử còn trong cửa sổ nhưng đã bị xóa do trội có một ứng viên mới hơn, không nhỏ hơn, đại diện cho nó qua các lần loại tiếp theo.

Đầu deque có giá trị lớn nhất trong những ứng viên đang giữ. Quan hệ đại diện ở bất biến cuối đảm bảo không có một phần tử bị bỏ nào lớn hơn mọi ứng viên còn lại.

Vì vậy giá trị đầu deque là cực đại thật của toàn cửa sổ, không chỉ của một danh sách con tùy ý.

## 6. Theo dõi deque cực đại trên ví dụ

Bảng viết mỗi ứng viên dưới dạng `chỉ số:giá trị`. Đây là thứ tự thật từ đầu tới cuối deque, không phải dữ liệu đã sắp theo cách khác.

| i | a[i] | Xử lý đáng chú ý | Deque sau thêm | Cực đại nếu đủ cửa sổ |
|---:|---:|---|---|---:|
| 0 | 1 | Thêm phần tử đầu | `[0:1]` | — |
| 1 | 3 | Bỏ `0:1` bị trội | `[1:3]` | — |
| 2 | -1 | Giữ ứng viên dự phòng | `[1:3,2:-1]` | 3 |
| 3 | -3 | Chưa chỉ số nào hết hạn trong deque | `[1:3,2:-1,3:-3]` | 3 |
| 4 | 5 | Bỏ đầu `1:3` hết hạn, rồi bỏ hai đuôi bị trội | `[4:5]` | 5 |
| 5 | 3 | Thêm sau 5 | `[4:5,5:3]` | 5 |
| 6 | 6 | Bỏ đuôi 3 và 5 bị trội | `[6:6]` | 6 |
| 7 | 7 | Bỏ đuôi 6 bị trội | `[7:7]` | 7 |

Tại `i=4`, `1:3` hết hạn vì cửa sổ là `[2,4]`. Các chỉ số `2,3` vẫn thuộc cửa sổ nhưng bị `4:5` làm trội. Những phần tử này ra khỏi deque vì hai nguyên nhân khác nhau.

Một lượt có thể xóa nhiều đuôi. Điều đó không có nghĩa mỗi lượt đều phải trả chi phí bằng độ dài cửa sổ; phần phân tích tổng thao tác sẽ giải thích cận tuyến tính.

## 7. Đối xứng cho cực tiểu

Để lấy nhỏ nhất, giữ chỉ số tăng nhưng giá trị **tăng** nghiêm ngặt từ đầu tới cuối:

```text
1. Xóa đầu có chỉ số <= i-K.
2. Trong khi đuôi có giá trị >= a[i], xóa đuôi.
3. Thêm i.
4. Khi đủ cửa sổ, lấy a[front] làm cực tiểu.
```

Quan hệ trội đối xứng: nếu `u<v` và `a[u]≥a[v]`, phần tử cũ không cần cho cực tiểu tương lai vì phần tử mới nhỏ hơn hoặc bằng và hết hạn muộn hơn.

Bảng so sánh:

| Mục tiêu | Thứ tự giá trị trong deque | Điều kiện loại đuôi |
|---|---|---|
| Cực đại | Giảm nghiêm ngặt | `a[back] <= a[i]` |
| Cực tiểu | Tăng nghiêm ngặt | `a[back] >= a[i]` |

Điều kiện hết hạn giống nhau ở cả hai deque vì nó phụ thuộc vị trí, không phụ thuộc mục tiêu lớn nhất hay nhỏ nhất.

Không chỉ đổi dấu so sánh ở lúc đọc đáp án. Phép giữ ứng viên cũng phải phù hợp với cực trị cần tìm.
## 8. Chương trình C++17 tính cả min và max

```cpp
#include <deque>
#include <iostream>
#include <vector>
using namespace std;

void printLine(const vector<long long>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;

    vector<long long> a(n);
    for (long long& value : a) {
        cin >> value;
    }

    deque<int> minimumCandidates;
    deque<int> maximumCandidates;
    vector<long long> minimums;
    vector<long long> maximums;
    minimums.reserve(n - k + 1);
    maximums.reserve(n - k + 1);

    for (int i = 0; i < n; ++i) {
        while (!minimumCandidates.empty()
               && minimumCandidates.front() <= i - k) {
            minimumCandidates.pop_front();
        }
        while (!maximumCandidates.empty()
               && maximumCandidates.front() <= i - k) {
            maximumCandidates.pop_front();
        }

        while (!minimumCandidates.empty()
               && a[minimumCandidates.back()] >= a[i]) {
            minimumCandidates.pop_back();
        }
        while (!maximumCandidates.empty()
               && a[maximumCandidates.back()] <= a[i]) {
            maximumCandidates.pop_back();
        }

        minimumCandidates.push_back(i);
        maximumCandidates.push_back(i);

        if (i >= k - 1) {
            minimums.push_back(a[minimumCandidates.front()]);
            maximums.push_back(a[maximumCandidates.front()]);
        }
    }

    printLine(minimums);
    printLine(maximums);
    return 0;
}
```

Mã dựa trên đầu vào hợp lệ `1≤K≤n`. Nếu một thư viện hoặc một đề khác cho phép `K=0`, `n=0` hay `K>n`, cần quy định hành vi riêng trước khi tính số cửa sổ hoặc cấp phát kết quả. Không tự coi cửa sổ độ dài `0` có một cực tiểu hay cực đại thông thường.

### Vì sao đọc front ở cuối lượt là an toàn?

Hai deque có thể rỗng sau bước xóa. Nhưng chỉ số hiện tại được thêm vào cả hai trước khi đọc kết quả, nên mỗi deque lúc đọc luôn có ít nhất một phần tử.

Các vòng xóa đều kiểm tra `empty()` trước `front()` hoặc `back()`. Không đảo thứ tự thành đọc phần tử rồi mới xét rỗng.

### Chỉ số i-k có thể âm

Ở các lượt đầu, `i-k<0`, và chưa có chỉ số không âm nào hết hạn. Các biến chỉ số trong mã dùng kiểu `int` có dấu, nên phép trừ phản ánh đúng ý nghĩa này.

Nếu dùng kiểu không dấu cho `i` rồi viết `i-k` khi `i<k`, kết quả có thể trở thành một số rất lớn. Việc so chỉ số với ngưỡng đó có thể xóa nhầm toàn bộ deque.

Có thể chọn quy ước chỉ số khác để tránh số âm, nhưng phải viết lại điều kiện hợp lệ đồng bộ. Không trộn các kiểu số trong phép so sánh chỉ vì cả hai đều chứa chỉ số mảng.

### Kiểu của giá trị

Giới hạn `a[i]` của bài nằm trong 32 bit có dấu, nhưng chương trình dùng `long long` để thuận tiện khi mở rộng tính hiệu max–min hoặc dùng các phép tính khác.

Cấu trúc chỉ so sánh giá trị, không cộng toàn bộ cửa sổ. Số lượng cửa sổ và chỉ số vẫn được đánh giá riêng với miền của giá trị phần tử.

## 9. Chứng minh đầy đủ cho deque cực đại

Ta quy nạp theo đầu phải `i`.

### Các phần tử hết hạn không cần nữa

Cửa sổ trái của những bước sau không đi lùi. Một chỉ số nhỏ hơn đầu trái hiện tại sẽ không xuất hiện trong cửa sổ tương lai nào. Xóa nó không thể làm mất một đáp án về sau.

Vì các chỉ số trong deque tăng, mọi chỉ số hết hạn nếu còn trong deque đều nằm ở một tiền tố. Xóa từ đầu tới khi hết hạn không còn ở đầu sẽ loại đủ chúng.

### Xóa đuôi bị trội không làm mất cực đại

Mỗi đuôi `u` bị xóa khi nhận `i` thỏa `u<i` và `a[u]≤a[i]`. Với mọi cửa sổ tương lai có chứa `u` sau thời điểm này, `i` cũng nằm trong cửa sổ và có giá trị không nhỏ hơn.

Nếu chính `i` về sau lại bị một phần tử mới hơn làm trội, phần tử mới đó tiếp tục đại diện cho cả `i` và các ứng viên mà `i` từng thay thế. Chuỗi đại diện có chỉ số tăng và giá trị không giảm.

Một phần tử đại diện không thể hết hạn trước phần tử cũ mà nó thay thế. Vì vậy, chừng nào một phần tử bị bỏ vẫn thuộc cửa sổ, còn có một ứng viên không nhỏ hơn nó trên chuỗi đại diện chưa hết hạn.

### Đầu deque là tốt nhất

Sau khi thêm, các giá trị trong deque giảm nghiêm ngặt. Đầu deque lớn hơn mọi ứng viên sau nó. Mọi phần tử khác trong cửa sổ đã được một ứng viên như trên che phủ.

Do đó không phần tử cửa sổ nào có giá trị lớn hơn đầu deque, và bản thân đầu deque là một phần tử trong cửa sổ. Giá trị đó chính là cực đại.

Chứng minh cực tiểu đối xứng bằng cách đảo chiều so sánh giá trị. Cách xóa hết hạn và lý do chỉ số đại diện còn hợp lệ giữ nguyên.

## 10. Giá trị trùng nhau và vị trí cực trị

Với cực đại, mã xóa đuôi khi `a[back]≤a[i]`. Nếu hai giá trị bằng nhau, giữ bản sao **mới hơn**.

Điều này an toàn cho bài chỉ hỏi giá trị vì bản sao mới:

- Cho cùng giá trị.
- Rời cửa sổ muộn hơn.

Với dãy toàn `7`, mỗi deque có thể chỉ còn một chỉ số sau mỗi lần thêm. Khi cửa sổ đã đủ, cực trị vẫn là `7`.

### Nếu chỉ xóa khi nhỏ hơn nghiêm ngặt thì sao?

Đối với cực đại, dùng `<` giữ các giá trị bằng nhau. Deque khi đó có giá trị không tăng, và đầu là lần xuất hiện sớm nhất còn sống trong số các giá trị cực đại.

Cả hai cách đều trả đúng **giá trị**:

| Điều kiện xóa đuôi cực đại | Trường hợp bằng nhau | Chỉ số cực đại được ưu tiên |
|---|---|---|
| `a[back] <= a[i]` | Bỏ ứng viên cũ | Mới nhất trong cửa sổ |
| `a[back] < a[i]` | Giữ ứng viên cũ | Cũ nhất trong cửa sổ |

Với cực tiểu, tương ứng dùng `>=` để ưu tiên bản mới và `>` để ưu tiên bản cũ.

Nếu đề hỏi chỉ số nhỏ nhất đạt cực trị, bản xóa cả giá trị bằng nhau ở mã chính không đáp ứng mục tiêu phụ đó. Phải giữ thông tin của lần xuất hiện sớm hơn hoặc chọn điều kiện phù hợp.

### Không đánh đồng cực trị với tần suất cực trị

Xóa các bản sao bằng nhau vẫn giữ giá trị tốt nhất, nhưng không giữ số lần giá trị ấy xuất hiện. Nếu cần đếm bao nhiêu phần tử trong cửa sổ bằng cực đại hoặc đếm số chuyển tối ưu trong DP, cần thông tin bổ sung.

Một cấu trúc đủ cho phép `max` không mặc nhiên đủ cho việc đếm mọi đối tượng đạt `max`.

## 11. Phân tích khấu hao: vì sao vòng while lồng vẫn tuyến tính?

Một phần tử mới rất lớn có thể xóa nhiều đuôi trong một lượt. Nhưng mỗi chỉ số được thêm vào một deque đúng một lần.

Sau khi bị xóa khỏi đầu hoặc cuối, chỉ số đó không bao giờ được đưa lại. Vì vậy, với một deque:

- Số lần `push_back`: đúng `n`.
- Tổng số lần `pop_front` và `pop_back`: không vượt `n`.
- Mỗi lượt có số kiểm tra và truy cập ngoài các lần xóa là hằng số.

Tổng thời gian là `O(n)`. Dùng hai deque chỉ nhân một hệ số hằng số, vẫn là `O(n)`.

Không cộng `n` lần xóa cho mọi lượt rồi suy `O(n²)`. Các lần xóa ở những lượt khác nhau dùng chung một ngân sách `n` chỉ số, không phải mỗi lượt có một tập `n` ứng viên mới.

### Một lượt đắt nhưng toàn lượt chạy vẫn rẻ

Dãy giảm `[9,8,7,6,5]` giữ nhiều ứng viên cực đại. Nếu sau đó nhận `100` trong một cửa sổ đủ lớn, một lượt sẽ xóa hết các ứng viên cũ.

Nhưng năm chỉ số đó đã rời deque; chúng không thể bị xóa thêm ở lượt khác. Đây là cận khấu hao trên toàn quá trình, không dựa vào dữ liệu ngẫu nhiên hay kỳ vọng.

### Bộ nhớ

Sau bước loại hết hạn và thêm, mỗi deque có nhiều nhất `K` chỉ số, nên phần cấu trúc ứng viên dùng `O(K)`.

Chương trình đầy đủ còn lưu:

- Mảng đầu vào `O(n)`.
- Hai dãy kết quả, mỗi dãy `n-K+1` phần tử.

Do đó bộ nhớ toàn chương trình là `O(n)`, không phải chỉ `O(K)`. Khi báo cáo bộ nhớ, phải tính cả những dữ liệu được giữ ngoài deque.

Có thể xử lý dữ liệu luồng bằng cách lưu cặp `(chỉ số,giá trị)` trong mỗi deque. Tuy nhiên, nếu định dạng yêu cầu in toàn bộ min trên một dòng rồi toàn bộ max trên dòng sau như bài mẫu, vẫn phải có kế hoạch giữ hoặc xuất các kết quả theo đúng thứ tự đó.

## 12. Vì sao không dùng heap hoặc multiset ở đây?

Một `multiset` có thể thêm phần tử mới, xóa đúng một lần xuất hiện rời cửa sổ và đọc phần tử nhỏ nhất hoặc lớn nhất. Nó cho một hướng tổng quát với thời gian `O(n log K)` khi tính theo kích thước cửa sổ.

Deque đạt `O(n)` vì khai thác mạnh hơn:

- Thứ tự đến cũng là thứ tự hết hạn.
- Cửa sổ chỉ đi về phía trước.
- Một phần tử mới có thể làm phần tử cũ bị trội vĩnh viễn.

Với heap, nếu dùng xóa lười theo chỉ số, có thể thêm tất cả phần tử rồi chỉ loại các đỉnh heap đã hết hạn. Các phần tử hết hạn bị vùi dưới đỉnh có thể còn trong heap lâu.

Vì vậy một hiện thực heap xóa lười đơn giản có thể dùng `O(n)` ô và thời gian `O(n log n)` theo cận kích thước heap, chứ không được mặc nhiên ghi `O(K)` bộ nhớ hoặc `O(n log K)` nếu không có cơ chế chặn phần tử cũ.

Một multiset có thể phù hợp khi cần thao tác theo thứ tự rộng hơn. Deque phù hợp cho min/max khi đã có các tính chất cửa sổ nói trên. Chọn cấu trúc theo tập thao tác và bất biến, không chỉ vì cấu trúc nào quen tay.
## 13. Cửa sổ thay đổi độ dài nhưng hai đầu vẫn chỉ tiến

Deque đơn điệu không bắt buộc cửa sổ phải có độ dài cố định. Điều cốt lõi là đầu phải nhận phần tử theo thứ tự, còn đầu trái không quay lại.

Ví dụ: tìm đoạn liên tiếp dài nhất thỏa:

\[
\max(a[left..right])-\min(a[left..right])\le T,
\]

với `T≥0`.

Giữ hai deque như bài mẫu. Khi tăng `right`:

1. Loại đuôi bị phần tử mới làm trội và thêm `right` vào hai deque.
2. Nếu hiệu cực đại–cực tiểu vượt `T`, tăng `left` để thu đoạn.
3. Xóa khỏi đầu các chỉ số nhỏ hơn `left` sau mỗi lần thu.
4. Khi đoạn hợp lệ, dùng độ dài `right-left+1` cập nhật đáp án.

Mã giả:

```text
left = 0
answer = 0
với right từ 0 tới n-1:
    thêm right vào deque min và max theo quy tắc đơn điệu

    trong khi maxFrontValue - minFrontValue > T:
        tăng left
        bỏ mọi đầu deque có chỉ số < left

    answer = max(answer, right-left+1)
```

Vì `T≥0`, một đoạn chỉ có phần tử vừa thêm luôn hợp lệ. Vòng thu dừng trước khi đoạn cần bị làm rỗng, nên các deque còn phần tử khi đọc cực trị ở lần kiểm tra tiếp theo.

Đầu trái chỉ tăng, mỗi chỉ số chỉ được thêm và xóa một lần trong mỗi deque. Tổng thời gian vẫn `O(n)`.

### Vì sao thu từ trái không bỏ mất đoạn dài nhất?

Nếu một đoạn đã có hiệu max–min vượt `T`, thêm phần tử ở bên phải không làm hiệu đó giảm: max không giảm và min không tăng. Đoạn đó không thể tự trở nên hợp lệ chỉ bằng việc kéo dài bên phải.

Vì vậy những đầu trái đã bị loại khi đoạn vi phạm không cần xét lại cho các đầu phải sau. Tại mỗi `right`, vòng thu giữ đầu trái sớm nhất còn hợp lệ, cho đoạn dài nhất kết thúc tại đó.

Deque chỉ giúp lấy cực trị nhanh; lập luận hai con trỏ này mới giải thích vì sao có thể bỏ đầu trái vĩnh viễn. Nếu đổi sang một điều kiện khác không có tính chất đó, không mặc nhiên dùng cùng vòng thu.

### Kiểu của hiệu cực trị

Ngay cả khi từng phần tử vừa trong kiểu 32 bit, hiệu hai phần tử có thể lớn hơn miền cùng kiểu nếu giới hạn được mở rộng. Dùng kiểu đủ rộng ngay khi thực hiện phép trừ, không chỉ ở biến nhận kết quả.

Theo giới hạn bài mẫu, `long long` chứa an toàn hiệu giữa `-10^9` và `10^9`.

## 14. Liên hệ với chuyển trạng thái DP

Một công thức:

\[
DP[i]=cost[i]+\min_{\max(0,i-K)\le j<i}DP[j]
\]

cũng hỏi min trên một cửa sổ chỉ số. Có thể duy trì deque các chỉ số `j` theo giá trị `DP[j]`.

Nhưng thứ tự thao tác khác bài cửa sổ mảng:

- Loại các nguồn `j<i-K`.
- Hỏi nguồn tốt nhất để tính `DP[i]`.
- Chỉ sau đó mới thêm `i` cho các trạng thái tương lai.

Nếu thêm `i` trước khi hỏi, nó có thể dùng chính mình làm nguồn hoặc dùng một giá trị mặc định chưa được tính. Bài cực trị mảng lại thêm phần tử hiện tại trước khi xuất kết quả vì phần tử đó thuộc cửa sổ được hỏi.

Điều kiện hết hạn cũng khác một đơn vị do miền nguồn:

| Ngữ cảnh | Các chỉ số hợp lệ ở bước i | Chỉ số cần loại |
|---|---|---|
| Cửa sổ mảng dài K kết thúc tại i | `i-K+1..i` | `j<=i-K` |
| Nguồn DP có bước dài 1..K | `i-K..i-1` | `j<i-K` |

Không sao chép dấu so sánh của một bài sang bài khác chỉ vì cả hai đều dùng deque đơn điệu. Hãy viết miền chỉ số cần lấy min/max trước, rồi suy ra điều kiện hết hạn và thời điểm thêm.

Nếu trạng thái DP có thể không tới được, chỉ thêm các nguồn hợp lệ. Không đưa một sentinel bất khả thi vào deque rồi cộng từ nó như một giá trị thật.

## 15. Phạm vi mà việc bỏ ứng viên còn an toàn

Quan hệ trội dựa trên hai yếu tố: phần tử mới không kém về mục tiêu và không rời miền hợp lệ trước phần tử cũ.

Trong cửa sổ có đầu trái chỉ tiến, chỉ số mới hơn tồn tại lâu hơn. Nếu các truy vấn nhảy tùy ý giữa những đoạn khác nhau, phần tử mới từng thay thế phần tử cũ có thể không nằm trong một truy vấn cũ quay lại.

Ví dụ, với `[1,5]`, sau khi nhận `5`, deque cực đại có thể bỏ chỉ số `0`. Nếu sau đó cần hỏi lại đoạn `[0,0]`, đáp án phải là `1` nhưng ứng viên đó đã bị bỏ. Cấu trúc hiện tại không giữ lịch sử cho truy vấn như vậy.

Tương tự:

- Không tùy ý lùi đầu trái sau khi đã loại dữ liệu hết hạn.
- Không cập nhật một giá trị cũ trong mảng rồi coi deque vẫn đúng.
- Không xóa một ứng viên bất kỳ theo yêu cầu mà không kiểm tra lại những ứng viên nó từng làm trội.
- Không dùng deque min/max để trả trung vị hoặc phần tử nhỏ thứ k: các phần tử bị bỏ có thể vẫn cần cho thứ hạng.

Những yêu cầu đó có thể cần cấu trúc dữ liệu khác. Deque đơn điệu đạt hiệu quả nhờ chủ động quên các phần tử đã được chứng minh không cần trong luồng truy vấn đang xét.

## 16. Các lỗi biên thường gặp

### Loại nhầm phần tử đầu cửa sổ

Cửa sổ dài `K` kết thúc tại `i` bắt đầu ở `i-K+1`. Chỉ số bằng đầu trái vẫn hợp lệ.

Dùng điều kiện `front<=i-K+1` sẽ bỏ nó sớm một lượt. Với `[9,1,2]`, `K=3`, cực đại duy nhất phải là `9`, không phải `2`.

### Giữ lại một phần tử đã hết hạn

Dùng `front<i-K` thay vì `front<=i-K` giữ thêm chỉ số `i-K`.

Với `[9,1,2,3]`, `K=3`, hai cực đại phải là `9,3`. Giữ chỉ số `0` ở lượt cuối sẽ trả dư `9`.

### Xuất kết quả trước khi cửa sổ đủ K phần tử

Điều kiện đầu tiên được xuất là `i>=K-1`. Nếu xuất ở mọi lượt, chương trình đang in thêm cực trị của các tiền tố ngắn chưa phải cửa sổ theo đề.

Nếu đợi tới `i>=K`, lại làm mất cửa sổ đầu. Kiểm tra số kết quả phải đúng `n-K+1` cho cả hai dòng.

### Chỉ pop một lần ở cuối

Một phần tử mới có thể làm trội nhiều ứng viên. Phải dùng `while`, không chỉ `if`.

Với `[5,4,3,10]` và `K=3`, khi nhận `10`, sau loại hết hạn vẫn còn nhiều ứng viên nhỏ hơn nó. Chỉ bỏ một đuôi có thể để một giá trị nhỏ nằm trước `10`, làm cực đại sai.

### Chỉ thay front bằng phần tử mới

Nếu phần tử mới không lớn hơn cực đại hiện tại, nó vẫn có thể cần ở tương lai sau khi cực đại cũ hết hạn. Dãy giảm với `K>1` kiểm tra trường hợp cần giữ ứng viên dự phòng.

### Khởi tạo cực trị bằng 0

Nếu dùng một bản quét đối chiếu, đặt max ban đầu bằng `0` sẽ sai khi cửa sổ toàn số âm; min ban đầu bằng `0` sai khi toàn số dương.

Khởi tạo từ một phần tử thật trong cửa sổ không rỗng hoặc một sentinel đúng miền. Bản deque đọc giá trị từ chỉ số đầu thật, không có một cực trị giả bằng `0`.

### Không xóa deque giữa các test

Chỉ số và giá trị của test trước không còn có cùng ý nghĩa trong mảng mới. Khởi tạo deque và các mảng kết quả riêng cho từng test hoặc xóa chúng đúng lúc.

### Dùng clear vì mất phần tử cực đại

Khi đầu hết hạn, chỉ cần bỏ những chỉ số hết hạn. Xóa toàn deque sẽ làm mất các ứng viên dự phòng còn hợp lệ, chính là lý do cấu trúc đã giữ chúng.

### Chỉ so sánh giá trị khi hết hạn

Hai giá trị bằng nhau có thể thuộc hai vị trí khác nhau. Điều kiện hết hạn cần chỉ số hoặc thông tin vòng đời tương đương, không chỉ kiểm tra giá trị đầu có bằng phần tử vừa rời cửa sổ hay không trong một deque đã loại trùng tùy ý.

## 17. Bộ ca đối chiếu nhỏ

Mỗi hàng là một trường hợp độc lập. Các kết quả min/max được ghi theo thứ tự cửa sổ.

| Mảng | K | Các min | Các max | Mục đích |
|---|---:|---|---|---|
| `[0]` | 1 | `0` | `0` | Một phần tử |
| `[3,-1,2]` | 1 | `3,-1,2` | `3,-1,2` | Mỗi cửa sổ là một phần tử |
| `[3,-1,2]` | 3 | `-1` | `3` | Một cửa sổ toàn mảng |
| `[1,2,3,4,5]` | 3 | `1,2,3` | `3,4,5` | Dãy tăng |
| `[5,4,3,2,1]` | 3 | `3,2,1` | `5,4,3` | Dãy giảm |
| `[4,4,4,4]` | 2 | `4,4,4` | `4,4,4` | Nhiều giá trị hòa |
| `[5,5,1]` | 2 | `5,1` | `5,5` | Bản sao bằng nhau hết hạn khác lúc |
| `[-5,-2,-7,-2]` | 2 | `-5,-7,-7` | `-2,-2,-2` | Toàn số âm |
| `[9,1,2,3]` | 3 | `1,1` | `9,3` | Cực đại cũ hết hạn |
| `[5,4,3,10]` | 3 | `3,3` | `5,10` | Một lần thêm loại nhiều đuôi |
| `[1,3,-1,-3,5,3,6,7]` | 3 | `-1,-3,-3,-3,3,3` | `3,3,5,5,6,7` | Ví dụ đầy đủ |

Với một mảng nhỏ, nên thử mọi `K` từ `1` tới `n`, không chỉ một cửa sổ được chọn ngẫu nhiên. Hai biên `K=1` và `K=n` làm nhiều lỗi về thời điểm xuất hoặc hết hạn xuất hiện rõ ràng.

### Hàm quét trực tiếp để làm đối chiếu

```cpp
#include <algorithm>
#include <utility>
#include <vector>
using namespace std;

pair<vector<long long>, vector<long long>>
bruteWindows(const vector<long long>& a, int k) {
    int n = static_cast<int>(a.size());
    vector<long long> minimums;
    vector<long long> maximums;

    // Hop dong: 1 <= k <= n.
    for (int left = 0; left + k <= n; ++left) {
        long long minimum = a[left];
        long long maximum = a[left];
        for (int i = left + 1; i < left + k; ++i) {
            minimum = min(minimum, a[i]);
            maximum = max(maximum, a[i]);
        }
        minimums.push_back(minimum);
        maximums.push_back(maximum);
    }
    return {minimums, maximums};
}
```

Hàm này tốn `O((n-K+1)K)`, nên chỉ dùng dữ liệu nhỏ. Nó không xóa ứng viên hoặc dùng lại quy tắc deque, giúp đối chiếu độc lập cách thực hiện tối ưu.

So cả độ dài lẫn từng giá trị của hai vector kết quả. Khi sai ở cửa sổ thứ `t`, in đúng đoạn `[t,t+K-1]`, các ứng viên còn trong deque và những thao tác xóa ở đầu phải tương ứng.

Các ca và đoạn mã đối chiếu là thiết kế thực hành. Bài không khẳng định đã chạy chương trình, benchmark hoặc nhận một verdict AC từ hệ thống chấm.

## 18. Kiểm tra bằng tính chất và dữ liệu lớn

### Đảo ngược mảng

Mỗi cửa sổ của mảng gốc tương ứng một cửa sổ đảo thứ tự trong mảng đảo. Min/max không đổi khi đảo thứ tự bên trong một cửa sổ.

Vì vậy, đảo mảng phải tạo dãy min đảo ngược và dãy max đảo ngược so với kết quả gốc.

### Cộng cùng một hằng số

Nếu cộng cùng một số `C` vào mọi phần tử mà vẫn giữ trong miền số hợp lệ, mỗi cực tiểu và cực đại cũng tăng đúng `C`. Cấu trúc chỉ dùng thứ tự nên các vị trí cực trị không thay đổi theo phép biến đổi này.

### Đổi dấu

Đổi dấu mọi phần tử biến cực đại mới thành đối của cực tiểu cũ và ngược lại. Cần kiểu số cho phép lấy đối an toàn; trong miền `[-10^9,10^9]` của bài, `long long` đáp ứng được.

### Kiểm tra miền của kết quả

Trong mỗi cửa sổ:

- Min không lớn hơn max.
- Cả hai đều là giá trị của ít nhất một phần tử trong cửa sổ.
- Không phần tử nào nhỏ hơn min hoặc lớn hơn max.

Kiểm tra mọi phần tử cho mọi cửa sổ là bản quét chậm, phù hợp ở miền nhỏ. Ở dữ liệu lớn, dùng các họ có đáp án biết trước như dãy tăng, giảm, toàn giá trị bằng nhau hoặc `K=1`.

### Kiểm tra cận thao tác thay vì nhìn vòng lặp đơn lẻ

Một bản kiểm tra có thể đếm tổng `push`, `pop_front`, `pop_back`. Trong mỗi deque, số lần thêm là `n`, tổng xóa không vượt `n`.

Các họ tăng nghiêm ngặt và giảm nghiêm ngặt tạo hai kiểu hành vi khác nhau: một phía liên tục xóa đuôi, phía còn lại giữ nhiều ứng viên tới lúc hết hạn. Dãy xen kẽ các số rất nhỏ và rất lớn tạo các đợt xóa nhiều phần tử.

Những phép đếm hỗ trợ đối chiếu phân tích tuyến tính. Chúng không thay phép kiểm tra đáp án. Khi tự đo thời gian, tắt log theo từng phần tử để chi phí ghi ra không lấn át thao tác deque.

## 19. Quy trình giải một bài cực trị cửa sổ

1. Viết chính xác miền chỉ số của cửa sổ được hỏi tại mỗi bước.
2. Xác định đầu trái có chỉ tiến và phần tử mới có vòng đời không ngắn hơn phần tử cũ hay không.
3. Chứng minh quan hệ trội cho min hoặc max.
4. Chọn deque lưu chỉ số, cùng quy tắc xử lý giá trị bằng nhau theo yêu cầu đầu ra.
5. Sắp đúng thứ tự hết hạn, thêm và hỏi; đặc biệt phân biệt cửa sổ mảng với cửa sổ nguồn DP.
6. Kiểm tra các ca `K=1`, `K=n`, trùng giá trị và một cực trị vừa rời cửa sổ.
7. Đối chiếu với quét trực tiếp trên mảng nhỏ, thử nhiều kích thước cửa sổ.
8. Báo thời gian theo tổng số lần thêm/xóa và bộ nhớ của toàn chương trình.

Nếu nhận WA, kiểm tra dấu hết hạn, thời điểm xuất và việc loại đủ các đuôi bị trội. Nếu nhận TLE dù đã dùng deque, kiểm tra có đang quét lại cửa sổ hoặc tìm/xóa một phần tử giữa deque sau mỗi lượt không.

Nếu cần truy vấn các đoạn tùy ý, cập nhật giá trị cũ hay hỏi thứ hạng, hãy kiểm tra lại cấu trúc cần dùng. Những thao tác đó không tự nằm trong hợp đồng của monotonic queue.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Vì sao một phần tử mới lớn hơn có thể làm phần tử cũ không cần nữa trong deque cực đại?

**Gợi ý giải:** Sau khi phần tử mới đã đến, mọi cửa sổ tương lai còn chứa phần tử cũ cũng chứa phần tử mới. Phần tử mới không nhỏ hơn và không hết hạn sớm hơn, nên có thể đại diện cho phần tử cũ ở mọi phép lấy max tương lai.

### Câu 2: Cửa sổ dài K kết thúc tại i loại chỉ số nào?

**Gợi ý giải:** Cửa sổ là `[i-K+1,i]`, nên loại `j<i-K+1`, tương đương `j<=i-K`. Chỉ số bằng đầu trái vẫn hợp lệ.

### Câu 3: Tại sao phải dùng while khi loại đuôi?

**Gợi ý giải:** Một phần tử mới có thể làm trội nhiều ứng viên liên tiếp ở cuối. Chỉ bỏ một đuôi có thể để một giá trị kém nằm trước phần tử mới và phá thứ tự đơn điệu.

### Câu 4: Có while nằm trong vòng n lượt thì vì sao tổng thời gian không thành nK?

**Gợi ý giải:** Mỗi chỉ số được thêm một lần và xóa nhiều nhất một lần trong mỗi deque. Những lượt khác nhau không có một tập K ứng viên mới độc lập để cùng trả chi phí xóa lặp lại.

### Câu 5: Xóa cả ứng viên bằng nhau có luôn đúng không?

**Gợi ý giải:** Đúng nếu chỉ cần giá trị cực trị và muốn giữ bản sao mới hơn. Nếu yêu cầu chỉ số sớm nhất hoặc số lần đạt cực trị, phải giữ thông tin phù hợp với mục tiêu đó.

### Câu 6: Có thể chỉ lưu giá trị mà không lưu chỉ số không?

**Gợi ý giải:** Cần một cách biết chính xác ứng viên nào hết hạn, nhất là khi có giá trị trùng. Lưu chỉ số là cách trực tiếp; một thiết kế chỉ ghi giá trị phải có thông tin vòng đời tương đương để không nhầm các lần xuất hiện.

### Câu 7: Vì sao không lùi đầu trái sau khi đã loại ứng viên?

**Gợi ý giải:** Cấu trúc đã quên những phần tử hết hạn và những phần tử bị trội trong luồng cửa sổ tiến. Một truy vấn quay lại đoạn cũ có thể cần đúng phần tử đã bị bỏ, nên không còn được bảo đảm trả lời đúng.

### Câu 8: Phần deque dùng O(K), vậy mã đầy đủ có bộ nhớ O(K) không?

**Gợi ý giải:** Không. Nó còn lưu mảng đầu vào và hai vector kết quả, nên tổng là `O(n)`. Cần phân biệt bộ nhớ của riêng cấu trúc ứng viên với bộ nhớ của toàn chương trình.