# Áp dụng monotonic stack cho phần tử lớn hơn hoặc nhỏ hơn gần nhất

Các bài “tìm phần tử lớn hơn gần nhất bên phải”, “tìm giá trị nhỏ hơn gần nhất bên trái” thường có một lời giải trực tiếp: với mỗi vị trí, đi lần lượt sang phía cần tìm cho tới khi gặp phần tử phù hợp. Cách ấy có thể xét số cặp vị trí bậc hai trên những dãy tăng hoặc giảm.

Monotonic stack, hay ngăn xếp đơn điệu, giữ một danh sách ứng viên theo thứ tự giá trị để loại bỏ những vị trí không còn cần thiết. Mỗi chỉ số được đẩy vào và lấy ra tối đa một lần, nên nhiều bài gần nhất theo quan hệ lớn/nhỏ có thể giải trong O(n).

Điểm dễ nhầm nhất là ý nghĩa của stack và cách xử lý các giá trị bằng nhau. Cùng một bài có thể được giải bằng cách lấy đáp án cho vị trí đang xét hoặc chốt đáp án cho những vị trí đang chờ; hai cách dùng những dấu so sánh khác nhau nhưng không mâu thuẫn.

Bài này dùng chỉ số từ 0, lưu chỉ số trong stack, phân tích tính đúng và đưa hai chương trình C++17 hoàn chỉnh. Các bảng kết quả là giá trị đối chiếu suy ra từ dữ liệu, không phải báo cáo chạy mã hoặc kết quả nộp lên hệ thống chấm.

## 1. Định nghĩa “gần nhất” và quan hệ so sánh

Với dãy `a[0..n - 1]`, phần tử lớn hơn nghiêm ngặt gần nhất bên phải của i là vị trí j thỏa:

```text
j > i
a[j] > a[i]
j nhỏ nhất trong các vị trí thỏa hai điều kiện trên.
```

Gần nhất là gần theo **vị trí**, không phải phần chênh lệch giá trị nhỏ nhất.

Ví dụ:

```text
a = [4, 9, 5]
```

Với vị trí 0, đáp án lớn hơn gần nhất bên phải là chỉ số 1, giá trị 9. Dù 5 gần 4 hơn về giá trị, nó nằm xa hơn về chỉ số.

Các biến thể cần chốt gồm:

| Hướng | Điều kiện giá trị | Mục tiêu chỉ số |
|---|---|---|
| Bên trái | `a[j] > a[i]` hoặc các quan hệ khác | j lớn nhất với j < i |
| Bên phải | `a[j] > a[i]` hoặc các quan hệ khác | j nhỏ nhất với j > i |

Bốn quan hệ thường gặp là lớn hơn `>`, lớn hơn hoặc bằng `>=`, nhỏ hơn `<`, nhỏ hơn hoặc bằng `<=`.

### 1.1. Không có đáp án và cách xuất

Có thể dùng -1 để biểu diễn không có vị trí phù hợp. Với một số công thức biên, vị trí không tồn tại bên phải được đặt là n. Đó là quy ước phục vụ tính toán, không phải phần tử thật của mảng.

Không truy cập `a[-1]` hoặc `a[n]`. Nếu cần giá trị thay vì chỉ số, chỉ đổi qua `a[index]` sau khi xác nhận index tồn tại.

Nếu đề dùng chỉ số từ 1, hãy chuyển khi đọc hoặc khi in theo một quy ước nhất quán. Một đáp án chỉ số -1 hoặc 0 theo đề không phải cùng ý nghĩa với giá trị của phần tử âm hay bằng 0.

### 1.2. Những giá trị bằng nhau phải có kết luận từ đề

Với `[2, 2, 3]`:

```text
Lớn hơn nghiêm ngặt bên phải của vị trí 0: chỉ số 2.
Lớn hơn hoặc bằng bên phải của vị trí 0: chỉ số 1.
```

Không thể chọn dấu so sánh bằng cách chỉ thử trên dãy có mọi giá trị khác nhau. Dữ liệu có lặp là ca bắt buộc để phân biệt những biến thể này.

## 2. Vì sao chỉ lưu một stack thông thường chưa đủ?

Stack là cấu trúc vào sau ra trước. Để dùng nó hiệu quả cho bài gần nhất, ta duy trì thêm một bất biến về giá trị của các chỉ số đang nằm trong stack.

Ví dụ, muốn tìm phần tử nhỏ hơn bên trái, có thể giữ các chỉ số có giá trị tăng từ đáy lên đỉnh. Những giá trị quá lớn ở gần cuối được bỏ khi gặp một giá trị mới nhỏ hơn hoặc bằng, vì chúng không còn là ứng viên tốt cho các truy vấn tương lai.

Cần lưu **chỉ số** thay vì chỉ giá trị để biết:

- Vị trí đáp án nằm ở đâu.
- Khoảng cách tới vị trí hiện tại.
- Độ rộng của một đoạn giữa các biên.
- Hai giá trị bằng nhau thuộc những vị trí khác nhau.

Trong C++, có thể dùng `vector<int>` làm stack với `push_back`, `pop_back`, `back`. Cách này đơn giản và cho phép cấp phát trước bằng `reserve(n)` khi cần.

Mọi thao tác `back()` hoặc `pop_back()` phải có điều kiện stack không rỗng trước. Không sử dụng giá trị mặc định để che một trường hợp chưa có ứng viên.

## 3. Cách A: lấy đáp án cho vị trí hiện tại

Trước hết xét phần tử lớn hơn nghiêm ngặt gần nhất **bên trái**. Duyệt i từ trái sang phải.

Trước khi lấy đáp án:

```text
Bỏ các chỉ số ở đỉnh có giá trị <= a[i].
Nếu còn stack, đỉnh là đáp án.
Sau đó thêm i vào stack.
```

Mã khung:

```cpp
vector<int> answer(n, -1);
vector<int> st;

for (int i = 0; i < n; ++i) {
    while (!st.empty() && a[st.back()] <= a[i]) {
        st.pop_back();
    }
    if (!st.empty()) answer[i] = st.back();
    st.push_back(i);
}
```

Sau khi thêm i, các chỉ số tăng từ đáy lên đỉnh; các giá trị giảm nghiêm ngặt. Những phần tử bằng nhau cũ hơn bị loại, vì bản mới gần các vị trí tương lai hơn mà có cùng khả năng đáp ứng so sánh.

### 3.1. Chứng minh việc loại là an toàn

Giả sử chỉ số p đang ở stack, rồi gặp i lớn hơn p với:

```text
a[p] <= a[i].
```

Với một truy vấn tương lai t lớn hơn i, nếu p là một phần tử lớn hơn a[t], ta có:

```text
a[i] >= a[p] > a[t].
```

Vị trí i cũng thỏa quan hệ và gần t hơn p. Vì vậy p không thể là đáp án lớn hơn gần nhất bên trái của t nữa.

Đối với chính truy vấn i, p không lớn hơn nghiêm ngặt a[i], nên nó cũng không phải đáp án. Loại p tại thời điểm này không mất một đáp án cần dùng.

### 3.2. Vì sao đỉnh còn lại là gần nhất?

Sau khi bỏ các giá trị không đủ lớn, mọi chỉ số còn trong stack có giá trị lớn hơn a[i]. Đỉnh là chỉ số mới nhất trong số đó, nên gần i nhất trong các ứng viên được giữ.

Một chỉ số cũ đã bị loại không thể là đáp án bị bỏ sót: nó đã có một vị trí mới hơn với giá trị ít nhất lớn bằng thay thế. Nếu vị trí thay thế cũng bị loại, lập luận được lặp qua các vị trí mới hơn. Cuối cùng, một ứng viên thỏa quan hệ gần hơn vẫn được giữ, hoặc chính giá trị mới tại i đã làm các chỉ số ấy không thể đáp ứng.

Một cách nhìn tương đương là chọn đáp án thật j gần nhất. Nếu j từng bị loại bởi một vị trí r giữa j và i có `a[r] >= a[j]`, thì r cũng lớn hơn a[i], trái với việc j là gần nhất. Do đó đáp án thật không thể đã mất khỏi stack.

### 3.3. Chiều duyệt cho phía bên phải

Muốn hỏi lớn hơn gần nhất bên phải, duyệt từ phải sang trái và giữ cùng quy tắc bỏ `<=`.

```cpp
for (int i = n - 1; i >= 0; --i) {
    while (!st.empty() && a[st.back()] <= a[i]) {
        st.pop_back();
    }
    if (!st.empty()) answer[i] = st.back();
    st.push_back(i);
}
```

Khởi tạo st rỗng trước vòng lặp. Với i là int và n bằng 0, i bắt đầu -1 nên vòng không chạy. Không dùng một biến chỉ số không dấu rồi mong điều kiện `i >= 0` giúp nó dừng.

Lúc này đỉnh là vị trí gần i nhất ở phía phải trong số ứng viên còn lại. Cấu trúc vẫn giảm nghiêm ngặt theo giá trị từ đáy lên đỉnh, nhưng thứ tự chỉ số từ đáy lên đỉnh giảm vì đang duyệt ngược.

## 4. Bảng dấu so sánh cho cách A

Ở cách A, ý nghĩa thao tác là “bỏ các ứng viên không thể làm đáp án của phần tử hiện tại”. Sau khi bỏ, đọc đỉnh rồi mới thêm i.

| Muốn tìm gần nhất có giá trị | Bỏ ở đỉnh khi | Giá trị stack từ đáy lên đỉnh sau thêm |
|---|---|---|
| Lớn hơn `a[i]` | `a[top] <= a[i]` | Giảm nghiêm ngặt |
| Lớn hơn hoặc bằng `a[i]` | `a[top] < a[i]` | Không tăng |
| Nhỏ hơn `a[i]` | `a[top] >= a[i]` | Tăng nghiêm ngặt |
| Nhỏ hơn hoặc bằng `a[i]` | `a[top] > a[i]` | Không giảm |

Hướng bên trái hay bên phải được quyết định bằng chiều duyệt. Dấu loại trong bảng áp dụng cho **cách lấy đáp án của i**, không được chuyển nguyên sang cách chốt đáp án cho các phần tử cũ mà không xét lại ý nghĩa.

Nhớ theo câu hỏi thường dễ hơn học thuộc dấu: nếu cần lớn hơn nghiêm ngặt, mọi giá trị nhỏ hơn hoặc bằng đều không đủ điều kiện, nên phải bỏ. Nếu chấp nhận bằng, giá trị bằng phải được giữ làm ứng viên gần nhất.
## 5. Cách B: chốt đáp án cho các vị trí đang chờ

Cũng tìm phần tử lớn hơn nghiêm ngặt gần nhất bên phải, nhưng lần này duyệt từ trái sang phải. Stack chứa những chỉ số chưa có đáp án.

Khi đọc a[i], mọi chỉ số ở đỉnh có giá trị nhỏ hơn a[i] nhận ngay đáp án là i:

```cpp
vector<int> nextGreater(const vector<long long> &a) {
    int n = int(a.size());
    vector<int> answer(n, -1);
    vector<int> st;
    st.reserve(n);

    for (int i = 0; i < n; ++i) {
        while (!st.empty() && a[st.back()] < a[i]) {
            answer[st.back()] = i;
            st.pop_back();
        }
        st.push_back(i);
    }
    return answer;
}
```

Các thư viện cần cho đoạn hàm là `<vector>`; tên kiểu trong đoạn dùng quy ước `using namespace std`. Những chỉ số còn trong stack khi kết thúc không có phần tử lớn hơn ở phía phải, nên giữ -1.

### 5.1. Vì sao gặp i là phải chốt ngay?

Với chỉ số j được lấy ra, ta có `j < i` và `a[j] < a[i]`, nên i thỏa quan hệ.

Nếu có một vị trí t nằm giữa j và i với `a[t] > a[j]`, thì khi xử lý t, j đã phải được lấy ra. Stack giữ các giá trị không tăng từ đáy lên đỉnh; các chỉ số nằm phía trên j không lớn hơn a[j], nên đều cũng bị t lấy ra trước khi tới j. Không có một phần tử phía trên ngăn j nhận đáp án ở t.

Nhưng j còn đang chờ đến i, nên t như vậy không tồn tại. Vì thế i là vị trí đầu tiên bên phải có giá trị lớn hơn, đúng nghĩa gần nhất.

### 5.2. Vì sao giá trị bằng nhau được giữ?

Với yêu cầu lớn hơn nghiêm ngặt, một số 2 mới không thể trả lời cho số 2 cũ. Cả hai tiếp tục chờ một giá trị lớn hơn 2, nên dấu lấy ra là `<`, không phải `<=`.

Sau khi thêm i, stack có các chỉ số tăng và các giá trị không tăng. Những vị trí bằng nhau có thể cùng ở stack và sau này cùng nhận đáp án là một vị trí có giá trị lớn hơn.

Nếu đề yêu cầu lớn hơn hoặc bằng, dấu lấy ra đổi thành `<=`: số 2 mới đã là đáp án cho số 2 cũ.

### 5.3. Hai cách có dấu khác nhau nhưng cùng bài toán

Với phần tử lớn hơn nghiêm ngặt gần nhất bên phải:

```text
Cách A, duyệt phải sang trái:
    Bỏ ứng viên <= a[i], rồi lấy đỉnh làm đáp án của i.

Cách B, duyệt trái sang phải:
    Lấy ra các vị trí có giá trị < a[i], gán i làm đáp án của chúng.
```

Ở cách A, phần tử bằng nhau không đủ lớn để trả lời cho i và vị trí bằng nhau mới gần các truy vấn tương lai hơn. Ở cách B, vị trí bằng nhau cũ vẫn chưa có đáp án, nên không được gán i cho nó.

Nhầm hai ý nghĩa này thường dẫn tới dùng đúng một stack có thứ tự nhưng tính sai bài toán khi có giá trị lặp.

### 5.4. Bảng dấu cho cách B khi tìm phía bên phải

Duyệt i từ trái sang phải; mỗi lần lấy j ở đỉnh ra thì đặt `answer[j] = i`:

| Quan hệ cần có ở đáp án bên phải | Lấy j ra khi |
|---|---|
| Lớn hơn nghiêm ngặt | `a[j] < a[i]` |
| Lớn hơn hoặc bằng | `a[j] <= a[i]` |
| Nhỏ hơn nghiêm ngặt | `a[j] > a[i]` |
| Nhỏ hơn hoặc bằng | `a[j] >= a[i]` |

Ở cách B, điều kiện while chính là “phần tử hiện tại đủ điều kiện làm đáp án cho j”. Ở cách A, điều kiện while là “phần tử trên stack không thể làm đáp án cho i”. Hai câu hỏi này giúp suy lại dấu mà không phụ thuộc trí nhớ.

## 6. Theo dõi một dãy có giá trị lặp

Cho:

```text
a = [2, 2, 3, 1, 2].
```

Tìm lớn hơn nghiêm ngặt gần nhất bên phải bằng cách B:

| i | a[i] | Các vị trí được chốt | Stack sau thêm i, ghi `chỉ số:giá trị` |
|---:|---:|---|---|
| 0 | 2 | Chưa có | `[0:2]` |
| 1 | 2 | Chưa có, bằng nhau không đủ | `[0:2, 1:2]` |
| 2 | 3 | Vị trí 1 và 0 nhận đáp án 2 | `[2:3]` |
| 3 | 1 | Chưa có | `[2:3, 3:1]` |
| 4 | 2 | Vị trí 3 nhận đáp án 4 | `[2:3, 4:2]` |

Kết quả:

```text
[2, 2, -1, 4, -1].
```

Vị trí 0 không được nhận đáp án 1, vì a[1] chỉ bằng a[0]. Vị trí 2 và 4 còn chờ khi hết dãy nên không có đáp án.

Nếu dùng cách A từ phải sang trái, những ứng viên không đủ lớn sẽ được loại trước khi lấy đỉnh và kết quả cuối phải giống hệt. Trạng thái stack trung gian không cần giống, vì nó có ý nghĩa khác nhau giữa hai cách.

## 7. C++17: bốn mảng gần nhất với quan hệ nghiêm ngặt

### 7.1. Quy định

Đầu vào gồm n, sau đó n giá trị:

```text
0 <= n <= 200000
|a[i]| <= 10^12.
```

Chương trình in bốn dòng có nhãn:

- PREV_GREATER: lớn hơn nghiêm ngặt gần nhất bên trái.
- PREV_SMALLER: nhỏ hơn nghiêm ngặt gần nhất bên trái.
- NEXT_GREATER: lớn hơn nghiêm ngặt gần nhất bên phải.
- NEXT_SMALLER: nhỏ hơn nghiêm ngặt gần nhất bên phải.

Mỗi kết quả là chỉ số từ 0; không có đáp án thì in -1. Với n bằng 0, mỗi dòng chỉ có nhãn.

### 7.2. Chương trình

```cpp
#include <iostream>
#include <vector>
using namespace std;

vector<int> nearestStrict(const vector<long long> &a,
                          bool wantGreater, bool searchLeft) {
    int n = int(a.size());
    vector<int> answer(n, -1);
    vector<int> st;
    st.reserve(n);

    for (int step = 0; step < n; ++step) {
        int i = searchLeft ? step : n - 1 - step;

        while (!st.empty()) {
            int top = st.back();
            bool cannotAnswer = wantGreater ? a[top] <= a[i]
                                           : a[top] >= a[i];
            if (!cannotAnswer) break;
            st.pop_back();
        }

        if (!st.empty()) answer[i] = st.back();
        st.push_back(i);
    }
    return answer;
}

void printAnswer(const char *label, const vector<int> &answer) {
    cout << label;
    for (int index : answer) cout << ' ' << index;
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    auto previousGreater = nearestStrict(a, true, true);
    auto previousSmaller = nearestStrict(a, false, true);
    auto nextGreater = nearestStrict(a, true, false);
    auto nextSmaller = nearestStrict(a, false, false);

    printAnswer("PREV_GREATER", previousGreater);
    printAnswer("PREV_SMALLER", previousSmaller);
    printAnswer("NEXT_GREATER", nextGreater);
    printAnswer("NEXT_SMALLER", nextSmaller);
}
```

Hàm dùng cách A cho cả hai phía. Biến searchLeft quyết định chiều quét để phần đã xử lý đúng là phía cần tìm. Biến wantGreater chọn nhóm giá trị bị loại, còn cả hai quan hệ trong chương trình đều là nghiêm ngặt.

Không dùng toán tử trừ hai giá trị để quyết định so sánh, như `a[top] - a[i] > 0`, khi phép trừ có thể vượt kiểu. So sánh trực tiếp bằng `<`, `<=`, `>` hoặc `>=` thể hiện đúng yêu cầu và không tạo phép trừ trung gian không cần thiết.

### 7.3. Ví dụ đầu ra

Đầu vào:

```text
5
2 2 3 1 2
```

Đầu ra cần có:

```text
PREV_GREATER -1 -1 -1 2 2
PREV_SMALLER -1 -1 1 -1 3
NEXT_GREATER 2 2 -1 4 -1
NEXT_SMALLER 3 3 3 -1 -1
```

Với NEXT_SMALLER ở vị trí 0, vị trí 1 bằng 2 không đủ nhỏ, vị trí 2 bằng 3 cũng không đủ nhỏ, nên đáp án là vị trí 3 có giá trị 1.

### 7.4. Chứng minh và chi phí

Mỗi lần gọi hàm duy trì đúng bất biến và quy tắc loại của cách A. Thứ tự quét bảo đảm mọi phần tử trong stack nằm đúng phía của i. Sau khi bỏ các ứng viên không đủ quan hệ, đỉnh còn lại là chỉ số gần nhất theo lập luận lấn át đã nêu.

Mỗi chỉ số được thêm một lần và lấy ra tối đa một lần trong mỗi lượt quét. Một vòng while có thể lấy ra nhiều phần tử, nhưng tổng số lần lấy ra trên toàn lượt không vượt n. Vì vậy mỗi mảng kết quả tốn O(n), bốn lượt vẫn O(n).

Chương trình giữ dãy đầu vào, bốn mảng chỉ số và stack của lượt đang thực hiện, tổng bộ nhớ O(n). Không có đảm bảo stack luôn nhỏ: với một chiều và quan hệ phù hợp, toàn bộ n chỉ số có thể cùng nằm trong stack.

Việc có hai vòng lặp lồng nhau không tự tạo O(n^2). Cần đếm tổng số lần phần tử được thêm và xóa; đó là phân tích khấu hao. Ngược lại, nếu tự đẩy lại các chỉ số đã lấy ra trong nhiều vòng khác nhau, cận “mỗi phần tử chỉ xóa một lần” không còn áp dụng nguyên trạng.
## 8. Từ vị trí đáp án sang khoảng cách và độ dài

Nhiều đề không yêu cầu in giá trị hay chỉ số, mà hỏi phải chờ bao lâu hoặc có bao nhiêu phần tử liên tiếp thỏa một điều kiện.

### 8.1. Chờ một giá trị lớn hơn bên phải

Nếu nextGreater[i] là chỉ số lớn hơn nghiêm ngặt gần nhất bên phải:

```text
Khoảng cách chờ = nextGreater[i] - i, nếu có đáp án.
```

Nếu không có đáp án, dùng giá trị đề yêu cầu, chẳng hạn 0. Không tính `-1 - i` rồi coi đó là một khoảng cách hợp lệ.

Trong một bài nhiệt độ, ngày có cùng nhiệt độ không phải ngày ấm hơn nếu đề dùng quan hệ nghiêm ngặt. Dấu lấy ra trong cách B là `<`, không phải `<=`.

### 8.2. Độ dài một đoạn kết thúc tại i

Giả sử cần độ dài đoạn liên tiếp dài nhất kết thúc tại i mà mọi giá trị trong đoạn không lớn hơn a[i]. Phần tử đầu tiên chặn về bên trái là vị trí có giá trị **lớn hơn** a[i], gọi là p.

Độ dài là:

```text
i - p, nếu p tồn tại.
i + 1, nếu không có p; cũng có thể đặt p = -1 để dùng chung công thức.
```

Các giá trị bằng a[i] vẫn được nằm trong đoạn, nên không được dùng phần tử lớn hơn hoặc bằng làm chặn. Với `[5, 5]`, ở i bằng 1, độ dài đúng là 2.

Nếu yêu cầu mọi giá trị trước i trong đoạn phải **nhỏ hơn** a[i], giá trị bằng nhau trở thành một vật chặn và cần phần tử lớn hơn hoặc bằng gần nhất. Đổi một từ trong đề làm đổi quy tắc dấu.

### 8.3. Đoạn giữa hai vật chặn

Nếu L và R là hai chỉ số chặn và cả hai không nằm trong đoạn hợp lệ, các vị trí còn lại là:

```text
L + 1, L + 2, ..., R - 1.
```

Số vị trí là `R - L - 1`, không phải `R - L`. Các quy ước L bằng -1 và R bằng n giúp công thức bao phủ đoạn chạm đầu hoặc cuối mảng.

## 9. Histogram: hai biên nhỏ hơn cho một chiều cao

Cho n cột liên tiếp, mỗi cột rộng 1, chiều cao không âm h[i]. Tìm diện tích hình chữ nhật lớn nhất nằm dưới histogram, với cạnh đáy liên tiếp theo các cột.

Một hình chữ nhật phủ các cột từ l đến r có chiều cao tối đa là min của các h trong đoạn ấy. Vì vậy một giá trị h[i] có thể đóng vai trò chiều cao giới hạn của một đoạn rộng.

### 9.1. Cách hai lượt tìm biên nghiêm ngặt

Đặt:

```text
L[i] = chỉ số nhỏ hơn nghiêm ngặt h[i] gần nhất bên trái, không có thì -1.
R[i] = chỉ số nhỏ hơn nghiêm ngặt h[i] gần nhất bên phải, không có thì n.
```

Trong đoạn từ `L[i] + 1` đến `R[i] - 1`, mọi cột cao ít nhất h[i]. Đoạn không thể mở thêm qua một biên vì sẽ gặp cột thấp hơn. Do đó:

```text
area[i] = h[i] * (R[i] - L[i] - 1).
```

Lấy max trên mọi i. Mọi hình chữ nhật tối ưu có ít nhất một cột đạt chiều cao nhỏ nhất trong đoạn; mở đoạn tới biên nhỏ hơn của cột ấy không làm chiều cao đó mất hợp lệ, nên các ứng viên trên đủ để đạt diện tích tối ưu.

Hai biên được tìm bằng cách A, bỏ các giá trị `>= h[i]` để nhìn qua những cột bằng nhau.

### 9.2. Ví dụ

```text
h = [2, 1, 5, 6, 2, 3].
```

| i | h[i] | L[i] | R[i] | Độ rộng | Diện tích |
|---:|---:|---:|---:|---:|---:|
| 0 | 2 | -1 | 1 | 1 | 2 |
| 1 | 1 | -1 | 6 | 6 | 6 |
| 2 | 5 | 1 | 4 | 2 | 10 |
| 3 | 6 | 2 | 4 | 1 | 6 |
| 4 | 2 | 1 | 6 | 4 | 8 |
| 5 | 3 | 4 | 6 | 1 | 3 |

Diện tích lớn nhất là 10, dùng hai cột chiều cao 5 và 6 với chiều cao chữ nhật 5.

### 9.3. Cột bằng nhau và mục tiêu max

Với `[2, 2]`, dùng hai biên nhỏ hơn nghiêm ngặt cho mỗi cột đều cho đoạn cả hai cột, diện tích 4. Hai cột tạo cùng một ứng viên hình chữ nhật, nhưng lấy max không bị ảnh hưởng bởi việc xét lại cùng diện tích.

Nếu bài hỏi số hình chữ nhật hoặc tổng đóng góp của mọi đoạn, việc cùng một đoạn được đại diện bởi nhiều cột có thể đếm trùng. Không dùng nguyên quy tắc biên nghiêm ngặt hai phía cho một bài đếm mà chưa có cách chọn đại diện duy nhất.

## 10. C++17: histogram trong một lượt stack

Có thể tính diện tích ngay khi một cột không còn kéo dài được về bên phải. Chương trình sau dùng stack có chiều cao tăng nghiêm ngặt và lấy ra khi chiều cao đỉnh **lớn hơn hoặc bằng** chiều cao hiện tại.

### 10.1. Quy định

Đầu vào gồm n và n chiều cao:

```text
0 <= n <= 200000
0 <= h[i] <= 10^9.
```

In diện tích hình chữ nhật lớn nhất; histogram rỗng có diện tích 0.

### 10.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> height(n);
    for (long long &value : height) cin >> value;

    vector<int> st;
    st.reserve(n);
    long long answer = 0;

    for (int i = 0; i <= n; ++i) {
        // Cot ao cuoi cung cao 0, khong truy cap height[n].
        long long current = (i == n ? 0 : height[i]);

        while (!st.empty() && height[st.back()] >= current) {
            int middle = st.back();
            st.pop_back();

            int left = st.empty() ? -1 : st.back();
            long long width = i - left - 1;
            long long area = height[middle] * width;
            answer = max(answer, area);
        }

        if (i < n) st.push_back(i);
    }

    cout << answer << '\n';
}
```

Diện tích không vượt `n * max(h[i])`, có thể tới `2 * 10^14`, nên dùng long long. Trong chương trình, height là long long và width cũng là long long, nên phép nhân diễn ra trên kiểu đủ rộng trước khi gán.

Cột ảo cuối có chiều cao 0 chỉ phục vụ lấy hết các cột còn trong stack. Nó không được đẩy vào stack và không phải phần tử được truy cập trong mảng. Với n bằng 0, vòng duy nhất không lấy hoặc thêm gì, đáp án giữ 0.

### 10.3. Ý nghĩa hai biên trong bản một lượt

Khi lấy middle ra ở i:

- Cột i có chiều cao không lớn hơn height[middle], hoặc là cột ảo cuối.
- Sau khi lấy middle, đỉnh left còn lại có chiều cao nhỏ hơn height[middle], nếu tồn tại.
- Mọi cột giữa left và i cao ít nhất height[middle], nên hình chữ nhật vừa tính luôn hợp lệ.

Nếu current bằng height[middle], middle được lấy ra sớm dù vẫn có thể kéo dài qua cột bằng nhau ấy. Điều đó không làm mất giá trị max: vị trí mới i có cùng chiều cao sẽ đại diện cho một khoảng kéo dài hơn về sau.

Với `[2, 2]`:

```text
Gặp cột thứ hai: lấy cột đầu ra, tính diện tích 2.
Gặp cột ảo cuối: lấy cột thứ hai ra, tính diện tích 4.
```

Không được nói rằng bản một lượt này tìm **biên nhỏ hơn nghiêm ngặt ở cả hai phía cho từng cột**. Nó có cách giao đại diện khác ở những cột bằng nhau. Các hình chữ nhật được tính đều hợp lệ, và một đại diện phù hợp vẫn đạt max của toàn bài.

### 10.4. Vì sao vẫn đủ để đạt đáp án tối ưu?

Xét một hình chữ nhật tối ưu có chiều cao dương và chọn cột có chiều cao nhỏ nhất ở phía phải nhất trong đoạn của nó. Các cột sau cột ấy trong đoạn đều cao hơn nó; mọi cột trước trong đoạn đều không thấp hơn.

Khi cột đại diện bị lấy ra, biên trái nhỏ hơn và biên phải không lớn hơn của nó không thể nằm bên trong đoạn đang xét. Vì vậy khoảng được tính có độ rộng ít nhất bằng đoạn tối ưu, với cùng chiều cao giới hạn.

Mặt khác mọi khoảng tính được là hợp lệ, nên không thể cho diện tích vượt quá tối ưu thật. Hai phía suy ra giá trị lớn nhất của thuật toán bằng đáp án tối ưu.

Nếu mọi chiều cao bằng 0, đáp án 0 được giữ và lập luận về hình chữ nhật dương không cần áp dụng.

### 10.5. Chi phí

Mỗi chỉ số thật vào stack một lần và ra tối đa một lần. Cột ảo không tạo thêm một tập ứng viên mới, chỉ chốt các chỉ số còn lại. Thời gian O(n), bộ nhớ O(n).

Nếu dùng hai lượt tìm L, R như mục trước, thời gian vẫn O(n), bộ nhớ O(n), nhưng có thêm hai mảng biên. Cách hai lượt dễ đối chiếu định nghĩa; cách một lượt tính ngay khi chốt biên. Chọn cách có thể giải thích và kiểm tra đúng theo yêu cầu bài.

## 11. Tổng min của các đoạn con: phá hòa để không đếm trùng

Một ứng dụng khác hỏi tổng giá trị nhỏ nhất trên mọi đoạn con không rỗng. Ta có thể tính mỗi phần tử đóng góp cho bao nhiêu đoạn mà nó được chọn làm đại diện min.

Để một đoạn có nhiều phần tử bằng min không bị đếm nhiều lần, chọn một quy tắc đại diện. Ví dụ: chọn **vị trí min ở bên phải nhất** của mỗi đoạn.

Với i, đặt:

```text
L[i] = vị trí nhỏ hơn nghiêm ngặt a[i] gần nhất bên trái, không có thì -1.
R[i] = vị trí nhỏ hơn hoặc bằng a[i] gần nhất bên phải, không có thì n.
```

Các đoạn mà i là đại diện min có:

```text
Điểm đầu l thuộc [L[i] + 1, i].
Điểm cuối r thuộc [i, R[i] - 1].
```

Bên trái có thể có các giá trị bằng a[i], nhưng bên phải trước r không có giá trị bằng hoặc nhỏ hơn. Vì vậy i chính là min ở bên phải nhất.

Số đoạn là:

```text
(i - L[i]) * (R[i] - i).
```

Đóng góp của i:

```text
a[i] * (i - L[i]) * (R[i] - i).
```

### 11.1. Các dấu so sánh tương ứng

Dùng cách A:

- Tìm L bằng quét trái sang phải, bỏ `a[top] >= a[i]` để lấy nhỏ hơn nghiêm ngặt.
- Tìm R bằng quét phải sang trái, bỏ `a[top] > a[i]` để giữ cả ứng viên bằng nhau.

Có thể dùng quy tắc đối xứng: L là nhỏ hơn hoặc bằng, R là nhỏ hơn nghiêm ngặt, tương ứng min ở bên trái nhất. Cả hai đúng nếu dùng nhất quán.

### 11.2. Phản ví dụ nếu hai phía cùng nghiêm ngặt

Với `[2, 2]`, ba đoạn không rỗng là:

```text
[0, 0], [1, 1], [0, 1].
```

Tổng min bằng 6.

Nếu cả hai phía đều dùng biên nhỏ hơn nghiêm ngặt, mỗi vị trí sẽ đại diện cả đoạn `[0, 1]`. Hai đóng góp đều bằng 4, tổng 8, đếm đoạn cả hai phần tử hai lần.

Nếu cả hai phía đều dùng nhỏ hơn hoặc bằng, đoạn `[0, 1]` lại không được đại diện bởi bên nào, tổng chỉ 4.

Với quy tắc L nghiêm ngặt và R không nghiêm ngặt:

```text
Vị trí 0: L = -1, R = 1, đóng góp 2*1*1 = 2.
Vị trí 1: L = -1, R = 2, đóng góp 2*2*1 = 4.
Tổng = 6.
```

Histogram chỉ lấy max nên có thể xét lặp một hình chữ nhật. Bài tổng đóng góp dùng phép cộng, nên phải kiểm soát đúng số lần đại diện. Cùng một stack đơn điệu không có nghĩa mọi bài cần cùng cách xử lý phần tử bằng nhau.

### 11.3. Cận số của đóng góp

Số đoạn có thể là `n(n + 1)/2`, nên tổng min có thể lớn hơn miền 64 bit nếu cả n và a lớn. Phải xét cận theo đề trước khi nhân ba thừa số.

Nếu đề yêu cầu mô-đun, lấy mô-đun ở các bước thích hợp và dùng kiểu trung gian đủ rộng. Chỉ gán một tích đã tràn int hoặc long long vào kiểu rộng hơn ở cuối không sửa được lỗi đã xảy ra.

Nếu có giá trị âm, chuẩn hóa phần dư theo quy ước đầu ra. Tính chất gần nhất của stack chỉ dùng so sánh, không cần các giá trị dương; còn công thức số học vẫn phải theo đúng miền giá trị của bài.
## 12. Biến thể dãy vòng

Trong dãy vòng, phía sau vị trí n - 1 là vị trí 0. Để tìm lớn hơn nghiêm ngặt gần nhất bên phải theo vòng, mỗi vị trí được phép nhìn tối đa n - 1 phần tử tiếp theo, không dùng chính nó làm đáp án.

Có thể mô phỏng hai lượt dãy bằng cách B. Chỉ đẩy mỗi chỉ số thật vào stack trong lượt đầu; lượt thứ hai dùng để chốt những vị trí chưa gặp giá trị lớn hơn ở phía phải thông thường.

```cpp
vector<int> nextGreaterCircular(const vector<long long> &a) {
    int n = int(a.size());
    vector<int> answer(n, -1);
    if (n == 0) return answer;

    vector<int> st;
    st.reserve(n);
    for (int step = 0; step < 2 * n; ++step) {
        int i = step % n;
        while (!st.empty() && a[st.back()] < a[i]) {
            answer[st.back()] = i;
            st.pop_back();
        }
        if (step < n) st.push_back(i);
    }
    return answer;
}
```

Đoạn hàm dùng n đủ nhỏ để `2*n` biểu diễn được trong int, như n không quá 200000. Với quan hệ lớn hơn nghiêm ngặt, một vị trí không thể tự trả lời cho nó vì giá trị không lớn hơn chính nó.

Nếu có phần tử lớn hơn ở một nơi trong vòng, nó sẽ được gặp trước khi một vị trí đã chờ đi hết một vòng. Nếu không có, vị trí ấy còn trong stack và giữ -1. Không có chỉ số nào được thêm hai lần, nên tổng thời gian O(n), bộ nhớ O(n).

Ví dụ `[1, 2, 1]` có đáp án chỉ số `[1, -1, 1]`. Vị trí 2 đi qua vị trí 0 có cùng giá trị 1 rồi mới gặp vị trí 1 có giá trị 2.

Không dùng nguyên lập luận “không thể chọn chính nó” khi đổi sang quan hệ lớn hơn hoặc bằng: lúc đó bản thân phần tử có giá trị bằng nó, và việc quét đủ vòng có thể tạo một đáp án không được phép. Biến thể không nghiêm ngặt cần giới hạn khoảng cách hoặc tổ chức chỉ số mở rộng để kiểm soát tự ghép đúng theo đề.

## 13. Stack đơn điệu và deque đơn điệu có vai trò khác nhau

Cả hai đều dùng việc loại ứng viên bị thay thế, nhưng ý nghĩa phần tử đang giữ và nơi loại có thể khác.

| Đặc điểm | Stack đơn điệu trong bài gần nhất | Deque đơn điệu trong cửa sổ |
|---|---|---|
| Mục tiêu quen thuộc | Tìm vị trí đầu tiên theo một quan hệ lớn/nhỏ | Lấy min/max trong một cửa sổ đang dịch |
| Loại do giá trị | Thường từ đỉnh stack | Thường từ cuối deque |
| Hết hạn theo biên trái | Không có trong bài tĩnh cơ bản này | Thường loại từ đầu deque |
| Kết quả dùng | Chỉ số đáp án của i hoặc những vị trí được chốt | Ứng viên cực trị ở đầu deque |
| Lý do tuyến tính | Mỗi chỉ số vào, ra tối đa một lần | Mỗi chỉ số vào, ra tối đa một lần |

Một bài có chữ “gần nhất” thường quan tâm thứ tự vị trí đầu tiên thỏa so sánh; một bài có chữ “nhỏ nhất trong k phần tử gần đây” quan tâm giá trị cực trị trên cửa sổ. Không đổi cấu trúc chỉ vì cả hai có một vòng while loại phần tử.

### 13.1. Tính tĩnh và thay đổi dữ liệu

Các chương trình trong bài xử lý một dãy cố định bằng một hoặc vài lượt. Nếu một giá trị được cập nhật sau đó, nhiều đáp án gần nhất có thể thay đổi; bảng đã tính không tự cập nhật đúng bằng cách sửa một ô.

Nếu bài có nhiều cập nhật hoặc truy vấn với các điều kiện khác nhau, cần xem lại cấu trúc phù hợp và độ phức tạp toàn bộ. Kỹ thuật stack vẫn có thể xuất hiện trong một bước xử lý ngoại tuyến, nhưng phải có cách tổ chức đúng theo yêu cầu mới.

### 13.2. Không sắp xếp dãy rồi dùng kết quả như giữ nguyên vị trí

Tính gần nhất phụ thuộc thứ tự gốc. Sắp xếp các giá trị làm thay đổi các hàng xóm và các vật chặn. Ví dụ `[4, 9, 5]` và `[4, 5, 9]` có đáp án lớn hơn gần nhất bên phải của vị trí đầu khác nhau về giá trị.

Một thuật toán có dùng sắp xếp và vẫn giữ quan hệ vị trí có thể tồn tại cho các yêu cầu khác, nhưng không được bỏ thứ tự gốc chỉ để tạo một dãy đơn điệu sẵn. Stack **duy trì các ứng viên đơn điệu trong lúc quét**, không yêu cầu đầu vào vốn đã được sắp.

## 14. Quy trình thiết kế một lời giải

### Bước 1: Viết điều kiện đầy đủ của đáp án

Ví dụ:

```text
j > i, a[j] > a[i], và không có t trong (i, j) thỏa a[t] > a[i].
```

Câu thứ ba thể hiện gần nhất. Nếu chỉ kiểm tra đáp án có giá trị lớn hơn, chưa đủ xác nhận nó là phần tử cần tìm.

### Bước 2: Chọn ý nghĩa stack

Chọn một trong hai cách và giữ nhất quán:

- Cách A: stack là các ứng viên, đọc đỉnh để trả lời i.
- Cách B: stack là các chỉ số chưa có đáp án, phần tử i giúp chốt một số chỉ số cũ.

Viết ý nghĩa ấy ngay trước khi suy dấu while. Không ghép dấu từ cách A với vị trí gán đáp án của cách B.

### Bước 3: Suy chiều quét

Nếu lấy đáp án cho i từ phần đã xử lý, phải quét sao cho phần đã xử lý nằm ở đúng phía cần hỏi. Nếu chốt phần tử đang chờ, phải quét theo phía nơi các đáp án sẽ xuất hiện.

### Bước 4: Xử lý bằng nhau từ định nghĩa

Thử một cặp bằng nhau trước khi dùng ví dụ dài. Hỏi: số mới có thể trả lời cho số cũ không? Số bằng nhau có làm vật chặn cho khoảng hay chỉ có vai trò chọn đại diện?

Với bài tổng đóng góp, bổ sung quy tắc đại diện cho một đoạn có nhiều min hoặc max bằng nhau.

### Bước 5: Chứng minh vì sao được loại vĩnh viễn

Cách A cần lập luận một vị trí mới hơn và có giá trị phù hợp hơn thay được vị trí cũ cho các truy vấn tương lai. Cách B cần lập luận i là vị trí đầu tiên đáp ứng, nên đáp án của j đã chốt và không cần chờ thêm.

Nếu việc xóa chỉ có vẻ tốt ở hiện tại mà một phần tử có thể cần quay lại trong tương lai, chứng minh đang thiếu hoặc cấu trúc chưa phù hợp.

### Bước 6: Chốt quy ước biên và loại đầu ra

Chỉ số, giá trị, khoảng cách, độ rộng và diện tích là những đại lượng khác nhau. Ghi rõ thiếu đáp án là -1, n hay 0 theo ngữ cảnh. Xác định có tính hai vật chặn vào độ rộng hay không.

### Bước 7: Phân tích tổng thao tác và cận số

Đếm số lần mỗi chỉ số được thêm và xóa, không chỉ nhìn số vòng lặp lồng nhau. Với diện tích hoặc tổng đóng góp, suy cận phép nhân trước khi chọn kiểu.

### Bước 8: Đối chiếu bằng cách quét trực tiếp

Một lời giải O(n^2) dễ hiểu trên dữ liệu nhỏ là bộ đối chiếu tốt. So toàn bộ mảng đáp án và tìm vị trí sai đầu tiên; kiểm tra đủ quan hệ, hướng và tính gần nhất.

## 15. Bộ kiểm thử nhỏ cho quan hệ nghiêm ngặt

### 15.1. Lớn hơn gần nhất bên phải

| Dãy | Đáp án chỉ số | Điều được kiểm tra |
|---|---|---|
| `[]` | `[]` | Không truy cập phần tử của dãy rỗng |
| `[7]` | `[-1]` | Không có phần tử bên phải |
| `[1, 2, 3]` | `[1, 2, -1]` | Gặp đáp án ngay vị trí kế |
| `[3, 2, 1]` | `[-1, -1, -1]` | Nhiều phần tử không có đáp án |
| `[2, 2, 3]` | `[2, 2, -1]` | Bằng nhau không phải lớn hơn |
| `[4, 9, 5]` | `[1, -1, -1]` | Gần theo chỉ số, không theo chênh giá trị |
| `[2, 2, 3, 1, 2]` | `[2, 2, -1, 4, -1]` | Nhiều lần lấy ra và các phần tử còn chờ |
| `[-3, -1, -2, 0]` | `[1, 3, 3, -1]` | Giá trị âm không làm thay đổi quy tắc so sánh |

Với quan hệ lớn hơn hoặc bằng, `[2, 2, 3]` phải cho `[1, 2, -1]`. Một chương trình cho cùng kết quả ở cả hai biến thể đã không xử lý đúng ít nhất một yêu cầu.

### 15.2. Nhỏ hơn gần nhất bên trái

| Dãy | Đáp án chỉ số | Điều được kiểm tra |
|---|---|---|
| `[1, 2, 3]` | `[-1, 0, 1]` | Đỉnh là vị trí gần nhất, không phải giá trị nhỏ nhất toàn tiền tố |
| `[3, 2, 1]` | `[-1, -1, -1]` | Loại các ứng viên quá lớn |
| `[2, 2, 3]` | `[-1, -1, 1]` | Phải nhìn qua phần tử bằng nhau ở truy vấn thứ hai |
| `[3, 1, 2]` | `[-1, -1, 1]` | Giữ chỉ số của ứng viên mới nhỏ hơn |

Với quan hệ nhỏ hơn hoặc bằng, `[2, 2, 3]` cho `[-1, 0, 1]`. Kiểm tra những dãy này trước khi viết một bài phức tạp dựa trên các biên ấy.

### 15.3. Histogram

| Chiều cao | Diện tích lớn nhất | Điều được kiểm tra |
|---|---:|---|
| `[]` | 0 | Không có cột |
| `[5]` | 5 | Cần chốt ở cuối dãy |
| `[2, 2]` | 4 | Nhìn qua các cột bằng nhau |
| `[1, 2, 3]` | 4 | Cột chờ tới khi gặp cột ảo |
| `[3, 2, 1]` | 4 | Chốt dần trong quá trình quét |
| `[0, 0]` | 0 | Cột cao 0 và sentinel |
| `[2, 0, 2]` | 2 | Cột 0 chặn hình chữ nhật dương |
| `[2, 1, 5, 6, 2, 3]` | 10 | Hai biên và độ rộng ở giữa |

Nếu chỉ thử dãy tăng, một lỗi về bằng nhau có thể chưa lộ. Nếu chỉ thử dãy giảm, một lỗi quên chốt phần tử cuối có thể vẫn bỏ sót nhiều trường hợp khác.

### 15.4. Tổng min đoạn con

| Dãy | Tổng min | Điều được kiểm tra |
|---|---:|---|
| `[2]` | 2 | Một đoạn duy nhất |
| `[2, 2]` | 6 | Không trùng, không bỏ đoạn chứa hai số bằng nhau |
| `[1, 2, 3]` | 10 | Tính đúng số lựa chọn hai đầu |
| `[3, 1, 2]` | 9 | Phần tử nhỏ ở giữa đại diện nhiều đoạn |

Với `[3, 1, 2]`, các min theo sáu đoạn là 3, 1, 2, 1, 1, 1, tổng 9. Dữ liệu nhỏ này cho phép đối chiếu trực tiếp công thức đóng góp với danh sách đoạn.

## 16. Đối chiếu độc lập và các quan hệ kiểm tra

### 16.1. Quét trực tiếp cho một truy vấn

Để đối chiếu lớn hơn gần nhất bên phải, với mỗi i, quét j từ i + 1 đến n - 1, dừng ngay khi `a[j] > a[i]`. Nếu không gặp thì -1.

Với bên trái, quét từ i - 1 giảm dần. Với nhỏ hơn hoặc biến thể không nghiêm ngặt, đổi đúng điều kiện đáp ứng.

Cách đối chiếu này bám sát nghĩa “gần nhất” và không dùng cùng bất biến stack, nên phù hợp để kiểm tra trên n nhỏ. So từng chỉ số, không chỉ so số lượng đáp án tồn tại.

### 16.2. Kiểm tra một đáp án được trả về

Nếu answer[i] bằng j tồn tại, xác nhận:

1. j ở đúng phía.
2. Giá trị tại j thỏa đúng quan hệ.
3. Không có vị trí nằm giữa i và j cũng thỏa quan hệ.

Nếu answer[i] không tồn tại, xác nhận toàn phía cần tìm không có ứng viên. Chỉ kiểm tra hai điều đầu không phát hiện một đáp án đúng quan hệ nhưng nằm xa hơn đáp án gần nhất.

### 16.3. Vét cạn cho histogram và tổng min

Với n nhỏ, thử mọi đoạn `[l, r]`, duy trì min khi tăng r:

```text
Histogram: lấy max của minHeight * (r - l + 1).
Tổng min: cộng minHeight cho mọi đoạn.
```

Hai mục tiêu dùng cùng min đoạn nhưng khác phép tổng hợp cuối. Bộ đối chiếu này làm rõ vì sao xét lặp một diện tích không ảnh hưởng max, còn đếm trùng một đoạn ảnh hưởng phép cộng.

### 16.4. Các phép đổi dữ liệu giữ quan hệ

Với các bài phần tử gần nhất theo so sánh:

- Thêm cùng một hằng số vào mọi giá trị không đổi mảng chỉ số đáp án, nếu không tràn kiểu.
- Nhân mọi giá trị với cùng một số dương không đổi các so sánh và chỉ số đáp án.
- Đảo dãy đổi vai trò trái và phải; chỉ số j của dãy gốc tương ứng n - 1 - j trong dãy đảo.
- Đổi dấu mọi giá trị đổi bài lớn hơn thành nhỏ hơn và ngược lại, nếu phép đổi dấu biểu diễn được trong kiểu.

Đừng dùng một phép biến đổi gây tràn để kiểm tra tính chất toán học. Ví dụ đổi dấu giá trị nhỏ nhất của một kiểu có dấu cần được xét riêng vì giá trị dương tương ứng có thể không chứa được.

Hoán vị tùy ý không giữ đáp án gần nhất. Nếu một chương trình luôn trả cùng kết quả sau mọi cách sắp xếp lại dãy, rất có thể nó đang bỏ thông tin thứ tự cần thiết.
## 17. Những lỗi thường gặp và cách đọc phản hồi chấm

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng sửa |
|---|---|---|
| Chỉ sai khi hai phần tử bằng nhau | Nhầm nghiêm ngặt và không nghiêm ngặt | Giải tay `[2, 2]` và suy lại dấu theo ý nghĩa stack |
| Cùng một bài nhưng hai cách quét cho kết quả khác | Trộn cách A với điều kiện của cách B | Chốt stack là ứng viên hay phần tử đang chờ |
| Giá trị đáp án phù hợp nhưng quá xa | Chọn cực trị về giá trị thay vì gần nhất theo vị trí | Kiểm tra không có đáp án khác nằm giữa |
| In ra số như 2 thay vì giá trị 9 cần tìm | Nhầm chỉ số với giá trị | Đổi qua a[index] sau khi kiểm tra tồn tại |
| Khoảng cách âm khi không có đáp án | Dùng trực tiếp -1 trong phép trừ | Xử lý thiếu đáp án trước theo định dạng đề |
| Runtime Error khi dãy tăng hoặc giảm | Đọc đỉnh sau khi đã lấy hết stack | Kiểm tra empty trước mọi back/pop |
| Vòng quét ngược không kết thúc | Dùng chỉ số không dấu và điều kiện >= 0 | Dùng kiểu có dấu phù hợp hoặc một mẫu vòng ngược an toàn |
| Histogram thiếu các cột ở cuối | Không chốt stack sau khi hết dãy | Dùng một bước xử lý cuối hoặc xả stack đúng biên n |
| Diện tích thừa một cột | Tính R - L thay vì R - L - 1 | Xác định rõ hai biên chặn không thuộc hình chữ nhật |
| Tổng min sai khi có cột bằng nhau | Hai phía cùng nghiêm ngặt hoặc cùng không nghiêm ngặt | Chọn một đại diện trái nhất hoặc phải nhất nhất quán |
| Dữ liệu lớn có diện tích âm hoặc bất thường | Tràn phép nhân trước khi gán | Dùng toán hạng và kết quả đủ rộng |
| Dãy vòng nhận chính nó làm đáp án | Đổi sang quan hệ có bằng nhưng chưa giới hạn khoảng cách | Thiết kế lại điều kiện tự ghép cho biến thể đó |

### 17.1. Wrong Answer

Tìm vị trí sai đầu tiên rồi liệt kê các phần tử ở phía cần xét. Xác định đáp án thật bằng quét trực tiếp. Sau đó nhìn stack ngay trước thao tác trả lời hoặc ngay lúc một chỉ số được chốt.

Nếu đáp án thật đã bị xóa, ghi lại phần tử nào xóa nó và điều kiện so sánh. Hỏi liệu ứng viên mới có thực sự thay thế được ứng viên cũ cho mục tiêu của bài không. Nếu hai giá trị bằng nhau, kiểm tra đề dùng quan hệ nào và có một quy tắc đại diện cho bài đóng góp hay không.

Không sửa dấu `<` thành `<=` chỉ vì một ca mẫu sai mà chưa xác định ý nghĩa. Dấu ấy có thể đang thuộc cách A hoặc cách B, và sửa một chỗ theo cách không nhất quán có thể làm hỏng những ca khác.

### 17.2. Time Limit Exceeded

Kiểm tra mỗi chỉ số được đẩy bao nhiêu lần. Thuật toán tuyến tính chuẩn không dựng lại stack từ đầu cho từng i và không đẩy lại các phần tử đã bị loại để quét thêm nhiều lần.

Nếu thân while chỉ lấy phần tử ra và mỗi chỉ số vào một lần, tổng số thao tác không phải n^2 dù một i có thể lấy ra gần n chỉ số. Ngược lại, nếu mỗi lần lấy ra còn sao chép một đoạn dài, phải cộng chi phí sao chép ấy; cận về số thao tác stack chưa bao phủ công việc phụ.

Tránh xuất toàn bộ stack sau mỗi vị trí trong chương trình nộp chính thức. Việc này có thể tạo lượng đầu ra bậc hai trên dãy mà stack giữ nhiều phần tử, che mất lợi ích của thuật toán.

### 17.3. Runtime Error và lỗi số học

Kiểm tra rỗng trước khi lấy đỉnh, đọc giá trị bằng chỉ số sentinel, sai độ dài mảng và vòng quét ngược có dấu. Với histogram, cột ảo không có nghĩa có một ô `height[n]` được cấp phát.

Kiểm tra kiểu ngay tại phép nhân. Nếu height và width đều là int, phép nhân có thể tràn trước khi gán sang long long. Chọn một toán hạng đủ rộng hoặc chuyển kiểu trước phép tính, đồng thời suy cận cho cả kết quả thật.

Khi dùng tổng đóng góp, cận có thể lớn hơn nhiều diện tích histogram vì cộng qua O(n^2) đoạn. Không lấy cận diện tích để kết luận tổng mọi min cũng vừa cùng kiểu.

## 18. Bài tập tự kiểm tra

### Câu 1

Với `[2, 2, 3, 1, 2]`, tìm lớn hơn nghiêm ngặt gần nhất bên phải và nhỏ hơn nghiêm ngặt gần nhất bên trái. Hãy ghi cả chỉ số, không chỉ giá trị.

### Câu 2

Cùng bài lớn hơn nghiêm ngặt bên phải, vì sao cách A quét từ phải sang trái bỏ `<= a[i]`, còn cách B quét từ trái sang phải chỉ chốt những giá trị `< a[i]`?

### Câu 3

Với `[5, 5]`, kết quả lớn hơn nghiêm ngặt bên phải của vị trí 0 là gì? Nếu đổi thành lớn hơn hoặc bằng thì sao? Trong cách B, dấu while cần đổi thế nào?

### Câu 4

Một vòng while lấy ra 100 chỉ số khi gặp một phần tử rất lớn. Điều đó có bác bỏ thời gian O(n) không? Cần kiểm tra tính chất nào của các lần thêm và lấy ra?

### Câu 5

Trong histogram `[2, 1, 5, 6, 2, 3]`, với cột i bằng 2 có chiều cao 5, hai biên nhỏ hơn nghiêm ngặt là gì? Độ rộng và diện tích ứng viên bằng bao nhiêu?

### Câu 6

Với histogram `[2, 2]`, vì sao cách một lượt lấy ra khi `>= current` vẫn có thể cho diện tích 4 dù cột đầu bị chốt sớm khi gặp cột thứ hai? Có thể nói hai biên của cột đầu đều là biên nhỏ hơn nghiêm ngặt không?

### Câu 7

Tính tổng min của mọi đoạn con không rỗng trong `[2, 2]`. Nếu dùng nhỏ hơn nghiêm ngặt ở cả hai phía, đoạn nào bị đếm trùng? Hãy chọn hai loại biên để dùng min ở bên phải nhất làm đại diện.

### Câu 8

Tìm lớn hơn nghiêm ngặt gần nhất bên phải theo vòng cho `[1, 2, 1]`. Vì sao không dùng nguyên lập luận loại tự ghép của bản nghiêm ngặt khi chuyển sang lớn hơn hoặc bằng?

### Câu 9

Một chương trình trả vị trí j bên phải i với `a[j] > a[i]`. Hai điều kiện ấy đã đủ chứng minh đúng bài gần nhất chưa? Bộ kiểm tra còn phải xác nhận điều gì?

## 19. Đáp án tự đối chiếu

### Câu 1

```text
Lớn hơn nghiêm ngặt bên phải:
[2, 2, -1, 4, -1]

Nhỏ hơn nghiêm ngặt bên trái:
[-1, -1, 1, -1, 3]
```

Với vị trí 2 có giá trị 3, cả hai vị trí 0 và 1 có giá trị 2 đều nhỏ hơn, nhưng vị trí 1 gần hơn nên được chọn.

### Câu 2

Cách A bỏ những phần tử không đủ điều kiện làm đáp án cho i: giá trị nhỏ hơn hoặc bằng không phải lớn hơn nghiêm ngặt. Sau đó mới lấy đỉnh để trả lời i.

Cách B dùng a[i] để trả lời cho các vị trí cũ j: chỉ khi `a[j] < a[i]` thì i đủ lớn. Giá trị bằng nhau cũ chưa có đáp án và vẫn phải chờ. Hai dấu thuộc hai câu hỏi khác nhau.

### Câu 3

Quan hệ nghiêm ngặt không có đáp án, nên -1. Quan hệ lớn hơn hoặc bằng cho đáp án chỉ số 1. Trong cách B, điều kiện chốt đổi từ `a[top] < a[i]` sang `a[top] <= a[i]`.

### Câu 4

Không. Một bước có thể đắt, nhưng nếu mỗi chỉ số vào một lần và sau khi ra không được đưa lại vào, tổng số lần lấy ra không vượt n. Cận tuyến tính là cận tổng khấu hao, không phải khẳng định mọi vòng i có số thao tác hằng số.

### Câu 5

Biên trái là chỉ số 1, chiều cao 1; biên phải là chỉ số 4, chiều cao 2. Độ rộng `4 - 1 - 1 = 2`, diện tích `5 * 2 = 10`, dùng hai cột ở chỉ số 2 và 3.

### Câu 6

Cột thứ hai cùng chiều cao thay cột đầu làm đại diện cho đoạn rộng hơn. Cột đầu chốt diện tích 2, cột thứ hai khi gặp cột ảo cuối có thể kéo rộng qua cả hai cột và cho diện tích 4.

Không thể nói cột thứ hai là biên nhỏ hơn nghiêm ngặt của cột đầu, vì hai chiều cao bằng nhau. Đây là một cách giao đại diện khi hòa, khác việc tính hai biên nghiêm ngặt cho từng cột trong bản hai lượt.

### Câu 7

Có ba đoạn: mỗi đoạn một phần tử có min 2, đoạn cả hai phần tử cũng có min 2, tổng 6. Nếu hai phía đều nghiêm ngặt, đoạn cả hai phần tử được đại diện bởi cả vị trí 0 và 1, nên tổng đóng góp thành 8.

Chọn L là nhỏ hơn nghiêm ngặt, R là nhỏ hơn hoặc bằng. Vị trí 0 góp 2, vị trí 1 góp 4; mỗi đoạn có duy nhất min ở phía phải nhất đại diện.

### Câu 8

Đáp án là `[1, -1, 1]`. Vị trí cuối đi vòng qua vị trí 0 bằng nhau, rồi gặp vị trí 1 lớn hơn.

Ở quan hệ nghiêm ngặt, phần tử không lớn hơn chính nó nên không tự chốt. Với quan hệ có bằng, chính nó có thể thỏa khi quét thêm đủ vòng; phải kiểm soát khoảng cách và loại tự ghép theo đúng miền n - 1 phần tử được phép xét.

### Câu 9

Chưa đủ. Cần bảo đảm không có t nằm giữa i và j với `a[t] > a[i]`. Nếu có, t gần hơn và j dù đúng hướng, đúng quan hệ vẫn không phải đáp án. Với trường hợp báo không tồn tại, phải xác nhận toàn phía bên phải không có phần tử thỏa điều kiện.