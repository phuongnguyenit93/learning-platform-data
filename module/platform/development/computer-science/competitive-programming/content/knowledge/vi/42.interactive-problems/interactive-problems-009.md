# Kiểm thử số truy vấn tối đa và trường hợp trả lời bất lợi

Trong bài tương tác, một lời giải có thể đúng về suy luận nhưng vẫn thất bại vì hỏi nhiều hơn giới hạn. Chạy thử vài bí mật ngẫu nhiên thường không chạm được nhánh tốn truy vấn nhất. Bài học này tập trung vào cách chứng minh cận, xây bộ chấm giả lập và tạo phản hồi bất lợi nhưng hợp lệ để kiểm tra lời giải trước khi nộp.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, bạn có thể:

- Chuyển giới hạn truy vấn của đề thành một điều kiện được kiểm tra ngay trong hàm hỏi.
- Phân biệt số truy vấn quan sát được trên một số ca với cận trên cho mọi diễn tiến hợp lệ.
- Tạo bộ chấm có bí mật cố định và bộ chấm chọn phản hồi theo hướng bất lợi.
- Kiểm tra cả đáp án, tính hợp lệ của từng truy vấn, ngân sách và trạng thái kết thúc.
- Lưu lại cuộc hội thoại để tái hiện lỗi vượt giới hạn.

Bạn nên biết tìm kiếm nhị phân, bất biến vòng lặp và cách truyền một hàm làm tham số. Mã minh họa dùng C++17 và chạy hoàn toàn cục bộ, không kết nối với hệ thống chấm thật.

## 2. Viết rõ mô hình trước khi đếm

Không thể kiểm thử chính xác khi chưa biết thao tác nào được tính là truy vấn. Với mỗi đề, hãy ghi lại:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Miền bí mật | Bí mật là một số, một hoán vị hay một cấu trúc khác? |
| Truy vấn hợp lệ | Tham số nằm trong miền nào? Có được hỏi lặp lại không? |
| Phản hồi | Những ký hiệu nào có thể nhận? Chúng mô tả quan hệ nào? |
| Ngân sách | Giới hạn cho mỗi test hay cho toàn bộ phiên? |
| Kết thúc | In đáp án có tính là truy vấn không? Có cần đọc xác nhận không? |
| Báo lỗi | Giá trị nào yêu cầu chương trình dừng ngay? |
| Tính thích nghi | Đề cố định bí mật từ đầu hay cho phép bộ chấm thích nghi? |

### Mô hình dùng xuyên suốt bài

Ta xét một trò chơi tự chứa:

- Có số nguyên bí mật `x` trong `[1, n]`, với `1 <= n <= 10^9`.
- Một truy vấn `? m`, với `1 <= m <= n`, nhận một trong ba phản hồi:
  - `<`: `x < m`.
  - `=`: `x = m`.
  - `>`: `x > m`.
- Mỗi lần hỏi được tính một truy vấn, kể cả hỏi lại cùng một giá trị.
- Xuất đáp án cuối không tính vào ngân sách.
- Sau khi tìm thấy đáp án, không hỏi thêm.

Trong mô hình này, ký hiệu mô tả **bí mật so với giá trị được hỏi**, không phải chiều ngược lại. Đổi nhầm quy ước là một lỗi phổ biến khi viết bộ chấm giả lập.

Thuật toán minh họa luôn hỏi trung điểm, kể cả khi khoảng ứng viên chỉ còn một phần tử:

```text
L = 1, R = n
trong khi L <= R:
    m = L + (R - L) / 2
    nhận phản hồi cho m
    nếu phản hồi là "=": trả về m
    nếu phản hồi là "<": R = m - 1
    nếu phản hồi là ">": L = m + 1
```

Đây là một lựa chọn triển khai cụ thể để phân tích và kiểm thử, không phải khẳng định nó dùng ít truy vấn nhất trong mọi biến thể của trò chơi.

## 3. Từ bất biến đến cận truy vấn

### 3.1. Bất biến cần được giữ

Trước mỗi truy vấn, nếu chưa trả về đáp án thì:

1. Bí mật `x` vẫn nằm trong `[L, R]`.
2. Khoảng này không rỗng.
3. Sau một phản hồi khác `=`, khoảng mới nhỏ hơn khoảng cũ.
4. Số truy vấn đã dùng không vượt ngân sách.

Bất biến thứ nhất giúp kiểm tra tính đúng đắn. Bất biến thứ ba giúp phát hiện vòng lặp không tiến triển, chẳng hạn cập nhật `L = m` thay vì `L = m + 1`.

### 3.2. Đếm theo kích thước khoảng lớn nhất còn lại

Gọi `T(s)` là số truy vấn lớn nhất mà cách triển khai trên cần khi còn `s` ứng viên liên tiếp. Với trung điểm làm tròn xuống:

- Có `s` ứng viên trước truy vấn.
- Phản hồi `=` kết thúc ngay.
- Nhánh lớn hơn trong hai nhánh còn lại có `floor(s / 2)` ứng viên.

Do đó:

```text
T(0) = 0
T(s) = 1 + T(floor(s / 2)), với s >= 1
```

Suy ra:

```text
T(n) = floor(log2(n)) + 1, với n >= 1
```

Không cần dùng số thực để tính giới hạn:

```cpp
int worstBound(int n) {
    int queries = 0;
    while (n > 0) {
        ++queries;
        n /= 2;
    }
    return queries;
}
```

Với `n = 10^9`, cận này là 30 truy vấn. Tuy nhiên, thời gian và bộ nhớ vẫn phải được phân tích riêng. Không nên lưu toàn bộ một tập ứng viên có một tỷ phần tử chỉ để mô phỏng việc thu hẹp một khoảng.

### 3.3. Những kích thước dễ lộ lỗi lệch một

| n | Số truy vấn lớn nhất của triển khai này |
|---:|---:|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 7 | 3 |
| 8 | 4 |
| 9 | 4 |
| 15 | 4 |
| 16 | 5 |
| 17 | 5 |

Các giá trị quanh `2^k` quan trọng vì cận tăng tại `n = 2^k`. Nếu chỉ thử `n = 2^k - 1`, bạn có thể bỏ sót một truy vấn ở tầng cuối.

**Không bê công thức giữa hai giao thức.** Nếu truy vấn chỉ hỏi “`x <= m` có đúng không?” và thuật toán dừng khi còn đúng một ứng viên, cận có thể là `ceil(log2(n))`, với `n = 1` không cần hỏi. Đó là một thuật toán và một giao thức khác. Kiểm thử phải bám vào chương trình thực sự được nộp.

## 4. Quan sát một đường đi bất lợi

Cho `n = 8`, bí mật `x = 8`, ngân sách `B = 4`:

| Lần hỏi | Khoảng trước khi hỏi | m | Phản hồi | Kết quả |
|---:|---|---:|:---:|---|
| 1 | [1, 8] | 4 | > | Còn [5, 8] |
| 2 | [5, 8] | 6 | > | Còn [7, 8] |
| 3 | [7, 8] | 7 | > | Còn [8, 8] |
| 4 | [8, 8] | 8 | = | Kết thúc |

Ca này kiểm tra hai điều cùng lúc:

- Truy vấn thứ `B` vẫn được phép.
- Sau phản hồi của truy vấn thứ `B`, thuật toán phải trả lời, không hỏi lần `B + 1`.

Ngược lại, `x = 4` chỉ cần một truy vấn. Chạy nhiều ca “tìm thấy ngay trung điểm” không nói lên điều gì về trường hợp xấu nhất.

Đặt `B = 3` cho cùng ca `n = 8, x = 8` là một **kiểm thử âm cho bộ kiểm tra ngân sách**: nó phải chặn yêu cầu hỏi lần thứ tư. Đây không phải ca mà thuật toán minh họa được kỳ vọng vượt qua.

## 5. Đặt bộ đếm ở đúng một cổng truy vấn

Không tăng bộ đếm thủ công tại nhiều nhánh. Mọi đường hỏi, kể cả hỏi xác nhận và truy vấn dự phòng, phải đi qua cùng một hàm.

```text
ask(m):
    nếu m ngoài miền hợp lệ: báo lỗi
    nếu used >= B: báo lỗi trước khi gửi
    used += 1
    gửi truy vấn và nhận phản hồi
    ghi lại m, phản hồi, used
    trả về phản hồi
```

Điều kiện là `used >= B` **trước** khi gửi truy vấn tiếp theo. Với `used = B - 1`, truy vấn tiếp theo là lần thứ `B` và vẫn hợp lệ.

Trong bộ chấm cục bộ, có thể ném ngoại lệ khi vượt giới hạn để dừng ngay tại nguồn lỗi. Trong chương trình nộp thật, mọi xử lý phải theo giao thức đề, đặc biệt là dừng khi nhận tín hiệu lỗi. Không tự ý in thông báo gỡ lỗi lên kênh xuất truy vấn.

Nếu có nhiều test độc lập và đề đặt ngân sách theo từng test, hãy tạo bộ đếm mới cho từng test. Nếu ngân sách là dùng chung, không được đặt lại bộ đếm ở giữa phiên.

## 6. Bộ chấm bí mật cố định và kiểm thử vét cạn

Bộ chấm đơn giản nhất giữ `x` cố định và tính phản hồi trực tiếp. Nó phải độc lập với trạng thái `L, R` của lời giải: nếu lời giải cập nhật sai khoảng, bộ chấm vẫn trả lời theo bí mật thật.

Với `n` nhỏ, chạy tất cả `x = 1..n` giúp duyệt mọi bí mật hợp lệ của kích thước đó. Đồng thời ghi nhận số truy vấn lớn nhất, thay vì chỉ kiểm tra một giá trị được cho là khó.

### Chương trình kiểm thử C++17

Mã dưới đây gồm:

- Hàm giải không biết bí mật, chỉ được gọi `ask`.
- Bộ chấm cố định có kiểm tra miền, ngân sách và nhật ký.
- Kiểm tra mọi bí mật cho `n = 1..256`.
- Một số ca lớn được chọn sẵn.
- Một kiểm thử âm để xác nhận bộ giới hạn thực sự chặn truy vấn thừa.

```cpp
#include <bits/stdc++.h>
using namespace std;

struct BudgetExceeded : runtime_error {
    using runtime_error::runtime_error;
};

struct Step {
    int query;
    char reply;
};

struct FixedJudge {
    int n, hidden, limit;
    int used = 0;
    vector<Step> trace;

    FixedJudge(int n_, int hidden_, int limit_)
        : n(n_), hidden(hidden_), limit(limit_) {
        if (n < 1 || n > 1000000000 ||
            hidden < 1 || hidden > n || limit < 0) {
            throw invalid_argument("Invalid test configuration");
        }
    }

    char ask(int m) {
        if (m < 1 || m > n)
            throw runtime_error("Query out of range");
        if (used >= limit)
            throw BudgetExceeded("Query limit would be exceeded");

        ++used;
        char reply = hidden < m ? '<' : (hidden > m ? '>' : '=');
        trace.push_back({m, reply});
        return reply;
    }

    void dump() const {
        cerr << "n=" << n << " x=" << hidden
             << " B=" << limit << " used=" << used << '\n';
        for (size_t i = 0; i < trace.size(); ++i) {
            cerr << i + 1 << ": ? " << trace[i].query
                 << " -> " << trace[i].reply << '\n';
        }
    }
};

template<class Ask>
int locate(int n, Ask ask) {
    int left = 1, right = n;
    while (left <= right) {
        int mid = left + (right - left) / 2;
        char reply = ask(mid);
        if (reply == '=') return mid;
        if (reply == '<') right = mid - 1;
        else if (reply == '>') left = mid + 1;
        else throw runtime_error("Unexpected reply");
    }
    throw runtime_error("Candidate interval became empty");
}

int worstBound(int n) {
    int result = 0;
    while (n > 0) {
        ++result;
        n /= 2;
    }
    return result;
}

int verifyFixed(int n, int hidden, int budget) {
    FixedJudge judge(n, hidden, budget);
    try {
        int answer = locate(n, [&](int m) { return judge.ask(m); });
        if (answer != hidden)
            throw runtime_error("Wrong final answer");
        return judge.used;
    } catch (...) {
        judge.dump();
        throw;
    }
}

int main() {
    try {
        for (int n = 1; n <= 256; ++n) {
            int observedMax = 0;
            for (int x = 1; x <= n; ++x) {
                observedMax = max(
                    observedMax, verifyFixed(n, x, worstBound(n))
                );
            }
            if (observedMax != worstBound(n))
                throw runtime_error("Unexpected worst-case count");
        }

        for (int n : {511, 512, 513, 1000000000}) {
            vector<int> targets = {1, n / 2, n / 2 + 1, n};
            for (int x : targets)
                verifyFixed(n, x, worstBound(n));
        }

        FixedJudge tooSmall(8, 8, 3);
        bool rejected = false;
        try {
            locate(8, [&](int m) { return tooSmall.ask(m); });
        } catch (const BudgetExceeded&) {
            rejected = true;
        }
        if (!rejected)
            throw runtime_error("Budget guard failed");

        cout << "OK: tested cases passed\n";
    } catch (const exception& error) {
        cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
```

Nhật ký chỉ chứa truy vấn đã được chấp nhận. Nếu cần biết cả giá trị của yêu cầu bị chặn, hãy ghi riêng “attempted query” trong nhánh báo lỗi, không tăng `used` như thể nó đã được phép gửi.

Thông báo `OK` chỉ xác nhận các ca chương trình này đã chạy, không phải chứng minh đúng với mọi `n <= 10^9`. Chứng minh cận ở phần 3 vẫn cần thiết. Các ca lớn được chọn sẵn cũng không phải vét cạn.

Khi sửa thuật toán để không hỏi trên khoảng một phần tử, phải sửa luôn công thức kỳ vọng trong kiểm thử. Một bộ kiểm thử gắn với hành vi cũ có thể báo lỗi dù thuật toán mới đúng và tiết kiệm truy vấn hơn.

## 7. Bộ chấm chọn phản hồi bất lợi nhưng hợp lệ

Một bộ chấm bất lợi không được tùy tiện trả lời “khó chịu”. Mọi phản hồi phải còn phù hợp với ít nhất một bí mật có thể giải thích toàn bộ lịch sử.

### 7.1. Duy trì tập ứng viên

Gọi `C` là tập mọi bí mật phù hợp với các phản hồi đã trả:

```text
C ban đầu = {1, 2, ..., n}

Khi nhận truy vấn m:
    C_< = {x trong C | x < m}
    C_= = {x trong C | x = m}
    C_> = {x trong C | x > m}

Chọn một tập con không rỗng theo chiến lược bất lợi.
Trả về ký hiệu tương ứng.
Gán C bằng tập con vừa chọn.
```

Trong bài tìm số, `C` luôn là một khoảng nên chỉ cần lưu hai đầu mút. Chẳng hạn với `C = [a, b]`:

- Nhánh `<` là `[a, min(b, m - 1)]`, nếu không rỗng.
- Nhánh `=` là `{m}`, nếu `a <= m <= b`.
- Nhánh `>` là `[max(a, m + 1), b]`, nếu không rỗng.

Không được coi mọi truy vấn nằm ngoài khoảng ứng viên là sai giao thức. Trong mô hình của bài, mọi `m` thuộc `[1, n]` đều hợp lệ, dù có thể không đem lại thông tin mới. Bộ chấm phải trả phản hồi phù hợp và vẫn tính truy vấn đó.

### 7.2. Giữ lại nhánh lớn nhất

Với tìm kiếm nhị phân trên khoảng, một chiến lược hữu ích là chọn nhánh có nhiều ứng viên nhất. Khi hòa, dùng quy tắc cố định, ví dụ ưu tiên `>`, rồi `<`, cuối cùng `=`, để kết quả dễ tái hiện.

Trên thuật toán minh họa, chiến lược này đi theo nhánh có kích thước `floor(s / 2)` khi `s >= 2`; vì vậy nó tạo được đường đi đạt cận `T(n)`. Khi chỉ còn một ứng viên và thuật toán hỏi đúng ứng viên đó, phản hồi hợp lệ duy nhất là `=`.

Ví dụ với `n = 8`, các truy vấn 4, 6, 7 nhận `>`; sau đó truy vấn 8 nhận `=`. Nếu bộ chấm trả `>` cả cho 8, tập ứng viên sẽ rỗng. Đó là lỗi của bộ chấm, không phải bằng chứng rằng lời giải sai.

### 7.3. Không đồng nhất “nhánh lớn nhất” với “tốn nhiều truy vấn nhất”

Chiến lược trên đạt trường hợp xấu nhất cho thuật toán đang xét, nhưng không tự động đúng với mọi bài tương tác. Một nhánh ít ứng viên hơn có thể kích hoạt bước xác nhận dài hoặc một thủ tục dự phòng đắt hơn.

Với trạng thái lời giải `S` và tập ứng viên `C`, số truy vấn còn lại trong trường hợp xấu nhất có dạng:

```text
Q(S, C) = 0                              nếu lời giải đã kết thúc hợp lệ
Q(S, C) = 1 + max Q(S_r, C_r)            nếu lời giải sắp hỏi
```

Giá trị lớn nhất chỉ xét các phản hồi hợp lệ, tức `C_r` không rỗng. Trạng thái `S_r` bao gồm mọi thông tin ảnh hưởng đến quyết định tiếp theo, không chỉ số lượng ứng viên.

Với bài nhỏ, có thể duyệt cây phản hồi này để tìm đường đi dài nhất. Cần phát hiện trạng thái lặp hoặc nhánh không kết thúc; không để bộ kiểm thử treo vô hạn. Với bài lớn, dùng chiến lược bất lợi như một cách tìm lỗi, rồi kết hợp chứng minh cận và kiểm thử có mục tiêu.

### 7.4. Bí mật cố định và bộ chấm thích nghi

Nếu đề yêu cầu bí mật cố định, phản hồi thử nghiệm vẫn phải tạo ra một lịch sử có thể được sinh bởi một bí mật cố định. Duy trì `C` không rỗng sau mỗi bước đảm bảo điều đó cho một lịch sử hữu hạn trong mô hình này.

Tuy vậy, trước khi dùng kết quả làm ca tái hiện chính thức, nên chọn một `x` trong tập ứng viên cuối và chạy lại với bộ chấm cố định. Đối với lời giải ngẫu nhiên, phải giữ nguyên hạt giống ngẫu nhiên để tái hiện các lựa chọn của nó.

Với các bài có quy định thích nghi đặc biệt, chỉ “còn một bí mật phù hợp” có thể chưa đủ. Bộ chấm giả lập phải tuân thủ toàn bộ quy tắc cụ thể của đề.

## 8. Ma trận kiểm thử ngân sách

Một bộ kiểm thử có chủ đích nên có ít nhất các nhóm sau:

| Nhóm | Ca gợi ý trong mô hình tìm số | Lỗi dễ phát hiện |
|---|---|---|
| Nhỏ nhất | n = 1 | Bỏ quên truy vấn hoặc không dừng |
| Sát lũy thừa hai | n = 2^k - 1, 2^k, 2^k + 1 | Tính thiếu một tầng |
| Bí mật ở biên | x = 1, x = n | Cập nhật lệch một, nhánh sâu |
| Kết thúc sớm | x bằng trung điểm đầu | Hỏi tiếp sau khi đã biết đáp án |
| Dùng hết ngân sách | n = 8, x = 8, B = 4 | Cấm nhầm truy vấn thứ B |
| Ngân sách thiếu có chủ ý | n = 8, x = 8, B = 3 | Bộ chặn ngân sách không hoạt động |
| Nhiều test liên tiếp | Lặp các ca trên | Bộ đếm không đặt lại đúng phạm vi |
| Phản hồi bất lợi | Giữ nhánh hợp lệ lớn nhất | Chỉ kiểm tra đường đi thuận lợi |

Nếu lời giải có thuật toán ngẫu nhiên, dùng thêm nhiều hạt giống và lưu hạt giống khi thất bại. Không thay “luôn đúng trong ngân sách” bằng “số truy vấn trung bình nhỏ”. Nếu đề chấp nhận một bảo đảm xác suất, cách đánh giá phải đúng với bảo đảm đó.

Những lỗi giao thức như ký hiệu không hợp lệ hoặc tín hiệu chấm lỗi nên được kiểm tra trong một nhóm riêng. Không trộn chúng với phản hồi bất lợi hợp lệ rồi kết luận rằng thuật toán vượt cận trên một đầu vào đúng.

## 9. Nhật ký để tìm nguyên nhân thay vì chỉ thấy thất bại

Với mỗi ca lỗi, nên lưu:

- `n`, ngân sách và bí mật cố định; hoặc trạng thái ứng viên của bộ chấm thích nghi.
- Hạt giống ngẫu nhiên, nếu có.
- Số thứ tự, nội dung truy vấn và phản hồi.
- Khoảng ứng viên trước và sau từng bước.
- Đáp án cuối, số truy vấn đã dùng và yêu cầu đầu tiên bị từ chối.

Ví dụ nhật ký rút gọn:

```text
n=8, x=8, B=3
1: [1,8] ? 4 -> > ; còn [5,8]
2: [5,8] ? 6 -> > ; còn [7,8]
3: [7,8] ? 7 -> > ; còn [8,8]
attempted 4: ? 8 -> BLOCKED_BY_BUDGET
```

Từ nhật ký này, không nên sửa bằng cách cho phép gửi thêm. Trước hết phải đối chiếu đề:

- Nếu đề thật cho 4 truy vấn, cấu hình bộ chấm đang quá chặt.
- Nếu đề thật chỉ cho 3, triển khai này không phù hợp với giới hạn. Cần thay đổi thuật toán hoặc bỏ truy vấn xác nhận khi đáp án đã được suy ra, nếu giao thức cho phép.

Để thu nhỏ một ca lỗi, giảm `n` hoặc chọn bí mật đơn giản hơn rồi chạy lại. Không xóa tùy ý một dòng phản hồi trong lịch sử: việc đó có thể khiến các truy vấn phía sau không còn là truy vấn mà lời giải thực sự sẽ phát ra.

## 10. Kiểm thử logic chưa thay thế kiểm thử tiến trình

Bộ chấm bằng lời gọi hàm rất hữu ích để kiểm tra ngân sách và tính đúng đắn, nhưng không phát hiện đủ các lỗi vận chuyển dữ liệu như:

- Quên đẩy dữ liệu ra khỏi bộ đệm sau khi in truy vấn.
- Đọc sai số token hoặc xử lý kết thúc luồng không đúng.
- In nhật ký lên đầu ra dành cho giao thức.
- Hỏi tiếp sau khi đã xuất đáp án hoặc sau tín hiệu lỗi của bộ chấm.

Vì thế nên có hai lớp:

1. **Lớp logic:** lời giải gọi một hàm `ask` giả lập; vét cạn ca nhỏ và thử nhánh bất lợi.
2. **Lớp giao thức:** lời giải và bộ chấm là hai tiến trình trao đổi đúng định dạng của đề; có thời gian chờ và ghi lại hai chiều hội thoại.

Lớp thứ hai cần phân biệt “hết truy vấn” với “đang chờ nhau vì chưa xuất dữ liệu”. Một timeout không đủ để kết luận thuật toán tốn quá nhiều truy vấn.

## 11. Bài tự luyện và tự đối chiếu

### Đề luyện

Giữ nguyên thuật toán luôn hỏi trung điểm trong bài và thực hiện:

1. Với `n = 16`, tìm một bí mật khiến thuật toán cần nhiều truy vấn nhất. Viết đầy đủ lịch sử hỏi đáp.
2. Đặt ngân sách bằng 4 cho ca đó. Xác định truy vấn đầu tiên phải bị chặn.
3. Thiết kế bộ chấm bất lợi trên khoảng ứng viên. Sau mỗi phản hồi, kiểm tra khoảng không rỗng và không tăng kích thước.
4. Sửa thuật toán để trả luôn ứng viên khi `L = R`. Viết lại cận truy vấn cho phiên bản mới và kiểm tra các giá trị quanh lũy thừa hai.
5. Tạo một lỗi có chủ ý bằng cách đổi `left = mid + 1` thành `left = mid`. Tìm ca nhỏ lộ lỗi bằng bộ chặn ngân sách.

### Tự đối chiếu

1. Chọn `x = 16`: hỏi 8, 12, 14, 15, 16; phản hồi tương ứng là `>`, `>`, `>`, `>`, `=`. Tổng cộng 5 truy vấn.
2. Truy vấn hỏi 16, tức lần thứ 5, phải bị chặn trước khi gửi.
3. Mỗi nhánh phải là giao của khoảng cũ với điều kiện phản hồi. Chọn nhánh không rỗng; chỉ kiểm tra “không tăng” chưa đủ để bảo đảm tiến triển của lời giải.
4. Khi bỏ truy vấn trên khoảng một phần tử, số truy vấn lớn nhất của phiên bản mới là `floor(log2(n))` cho `n >= 1`. Thật vậy, `T_mới(1) = 0` và `T_mới(s) = 1 + T_mới(floor(s / 2))` với `s >= 2`. Ví dụ `n = 3` chỉ cần hỏi 2 một lần: phản hồi nào cũng xác định được bí mật. Đây vẫn là giao thức ba phản hồi, không phải câu hỏi hai phản hồi ở phần 3.3. Không giữ kiểm tra bằng cận cũ trong mã kiểm thử.
5. Với `n = 2, x = 2`, trung điểm là 1. Cập nhật sai giữ nguyên khoảng `[1,2]`, khiến chương trình hỏi 1 lặp lại cho đến khi bộ chặn ngân sách bắt lỗi.

## 12. Danh sách kiểm tra trước khi nộp

- [ ] Đã xác định chính xác truy vấn nào bị tính phí và phạm vi ngân sách.
- [ ] Mọi truy vấn đều qua cùng một cổng có bộ đếm.
- [ ] Truy vấn thứ B được phép; truy vấn thứ B + 1 bị chặn trước khi gửi.
- [ ] Có chứng minh cận theo đúng triển khai, không chỉ có kết quả thử ngẫu nhiên.
- [ ] Đã thử ca nhỏ nhất, ca quanh lũy thừa hai và nhánh đạt cận.
- [ ] Bộ chấm bất lợi chỉ trả phản hồi hợp lệ, nhất quán với lịch sử.
- [ ] Đáp án cuối được kiểm tra độc lập với số truy vấn.
- [ ] Có nhật ký đủ để tái hiện một ca lỗi.
- [ ] Đã kiểm tra định dạng, xuất dữ liệu và dừng đúng giao thức thật.

Điểm cốt lõi: **chứng minh cho biết vì sao lời giải không vượt ngân sách; kiểm thử giúp phát hiện chương trình có thực sự làm đúng điều đã chứng minh hay không.** Cả hai đều cần thiết trong một bài tương tác.

