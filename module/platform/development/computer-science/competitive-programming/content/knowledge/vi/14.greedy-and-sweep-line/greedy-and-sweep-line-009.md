# So sánh tham lam với quy hoạch động và tìm kiếm đáp án

Khi giải một bài tối ưu, câu hỏi quan trọng không chỉ là “dùng thuật toán nào?” mà còn là “mình đang quyết định điều gì, và vì sao có thể bỏ những khả năng còn lại?”. Một lựa chọn có vẻ tốt ở hiện tại có thể làm mất đáp án tốt nhất ở cuối. Ngược lại, lưu mọi khả năng có thể khiến chương trình vượt giới hạn thời gian hoặc bộ nhớ.

Bài này so sánh ba cách tiếp cận thường gặp trong lập trình thi đấu: tham lam, quy hoạch động và tìm kiếm đáp án. Chúng có vai trò khác nhau, có thể cùng xuất hiện trong một lời giải. Phần quan trọng nhất là xác định điều kiện đúng, xây dựng chứng minh và đối chiếu chi phí tính toán với ràng buộc đề bài.

## 1. Ba câu hỏi khác nhau phía sau ba phương pháp

| Phương pháp | Câu hỏi cốt lõi | Điều phải chứng minh | Chi phí thường cần kiểm soát |
|---|---|---|---|
| Tham lam | Có thể chốt ngay một lựa chọn rồi tiếp tục với phần còn lại không? | Lựa chọn đó vẫn cho phép tạo ra một lời giải tối ưu | Sắp xếp, số lần quét, thao tác trên cấu trúc dữ liệu |
| Quy hoạch động | Những thông tin nào đủ mô tả phần đã xử lý để so sánh các khả năng? | Trạng thái đủ thông tin; các chuyển trạng thái bao phủ lời giải hợp lệ | Số trạng thái nhân số chuyển, bộ nhớ lưu trạng thái |
| Tìm kiếm đáp án | Nếu ấn định một ngưỡng, có quyết định được ngưỡng ấy khả thi không? | Mệnh đề kiểm tra đơn điệu; bộ kiểm tra chính xác | Số lần thử ngưỡng nhân chi phí một lần kiểm tra |

Tham lam và quy hoạch động thường mô tả cách xây dựng hoặc tính lời giải. Tìm kiếm đáp án tổ chức việc thử một giá trị mục tiêu. Hàm kiểm tra bên trong tìm kiếm đáp án có thể dùng tham lam, quy hoạch động, luồng cực đại hoặc một phương pháp khác.

Ví dụ, để chia một dãy số không âm thành các đoạn liên tiếp sao cho tổng đoạn lớn nhất nhỏ nhất, ta có thể:

- Dùng quy hoạch động để tính trực tiếp giá trị tối ưu.
- Tìm kiếm nhị phân giá trị tổng lớn nhất, rồi dùng tham lam để kiểm tra mỗi giá trị.

Hai lời giải trên cùng đúng nếu xây dựng đầy đủ. Ràng buộc đầu vào giúp chọn lời giải phù hợp.

## 2. Chuẩn hóa bài toán trước khi chọn phương pháp

Trước khi nhìn vào từ khóa, hãy ghi rõ những điều sau:

1. **Đối tượng và tính hợp lệ:** chọn các công việc, chia mảng hay chọn các đồng tiền? Có bắt buộc liên tiếp hoặc không rỗng không?
2. **Đại lượng cần tối ưu:** số lượng, tổng lợi ích, chi phí hay giá trị lớn nhất trong nhiều phần?
3. **Quyền thay đổi:** được đổi thứ tự đầu vào không? Được bỏ phần tử không? Được chia nhỏ một công việc không?
4. **Miền dữ liệu:** số âm có xuất hiện không? Các trọng số có bằng nhau không? Hai khoảng chạm đầu mút có xung đột không?
5. **Giới hạn:** số phần tử, tổng giá trị, số nhóm, dung lượng bộ nhớ và kiểu dữ liệu cần dùng.

Một thay đổi nhỏ có thể đổi hoàn toàn lời giải. “Chọn nhiều công việc nhất” khác “chọn các công việc có tổng lợi ích lớn nhất”. “Chia thành các đoạn liên tiếp” khác “phân các phần tử tùy ý vào nhiều nhóm”. “Không quá k nhóm” cũng cần được phân biệt với “đúng k nhóm không rỗng”.

Trong các ví dụ về lịch công việc dưới đây, mỗi công việc chiếm khoảng nửa mở `[s, f)` với `s < f`. Hai công việc tương thích nếu công việc trước kết thúc không muộn hơn thời điểm bắt đầu công việc sau. Vì thế `[1, 3)` và `[3, 5)` có thể cùng được chọn.

## 3. Khi tham lam đúng: chọn nhiều khoảng không giao nhau nhất

### 3.1. Đề bài

Có `n` công việc. Công việc thứ `i` bắt đầu tại `s_i`, kết thúc tại `f_i`. Mỗi công việc có giá trị như nhau: chọn được một công việc thì tăng đáp án lên một. Cần chọn nhiều công việc nhất sao cho không có hai công việc đang diễn ra đồng thời.

Chiến lược tham lam:

1. Sắp xếp công việc theo thời điểm kết thúc tăng dần.
2. Duyệt theo thứ tự đó.
3. Chọn công việc nếu nó bắt đầu không sớm hơn thời điểm kết thúc của công việc vừa chọn.

Trực giác là kết thúc sớm để dành phần thời gian còn lại. Nhưng trực giác mới chỉ tạo ra giả thuyết; chứng minh mới cho phép loại bỏ các lựa chọn khác.

### 3.2. Chứng minh bằng trao đổi

Gọi `g` là công việc kết thúc sớm nhất trong tập đang xét. Xét một lời giải tối ưu không rỗng, với công việc đầu tiên là `o`.

Theo cách chọn `g`, ta có:

```text
f_g <= f_o
```

Thay `o` bằng `g`. Mọi công việc phía sau trong lời giải cũ đều bắt đầu từ thời điểm `f_o` trở đi, nên cũng bắt đầu từ `f_g` trở đi. Lời giải sau khi thay vẫn hợp lệ và có cùng số công việc.

Vậy tồn tại một lời giải tối ưu bắt đầu bằng lựa chọn tham lam. Sau khi chọn `g`, phần còn lại là bài toán cùng dạng trên những công việc bắt đầu từ `f_g` trở đi. Lặp lại lập luận này cho từng bước, ta có tính đúng đắn của toàn bộ thuật toán.

Điểm then chốt là **thay lựa chọn đầu tiên mà không giảm mục tiêu và không làm mất tính hợp lệ của phần sau**. Chỉ phát biểu “kết thúc sớm là tốt nhất” chưa thể hiện được điều đó.

### 3.3. Những tiêu chí có vẻ hợp lý nhưng sai

**Chọn bắt đầu sớm nhất:** với các khoảng `[0, 10)`, `[1, 3)`, `[3, 5)`, `[5, 7)`, chọn khoảng bắt đầu sớm nhất chỉ lấy được một công việc. Ba khoảng ngắn phía sau tạo thành lịch có ba công việc.

**Chọn công việc ngắn nhất:** với `[2, 4)`, `[0, 3)`, `[3, 6)`, khoảng ngắn nhất là `[2, 4)`, nhưng nó xung đột với cả hai khoảng còn lại. Hai khoảng `[0, 3)` và `[3, 6)` lại tương thích với nhau, cho đáp án hai.

Hai phản ví dụ cho thấy không thể suy ra tính đúng của tham lam chỉ từ một tiêu chí có vẻ tiết kiệm tài nguyên.

### 3.4. Cài đặt C++17

Giả sử `1 <= n <= 200000`, các thời điểm có trị tuyệt đối không quá `10^12`, và mỗi công việc thỏa `s < f`.

Đầu vào gồm `n`, sau đó là `n` dòng `s f`. Đầu ra là số công việc lớn nhất có thể chọn.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Job {
    long long start, finish;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<Job> jobs(n);
    for (auto &job : jobs) {
        cin >> job.start >> job.finish;
    }

    sort(jobs.begin(), jobs.end(), [](const Job &a, const Job &b) {
        if (a.finish != b.finish) return a.finish < b.finish;
        return a.start < b.start;
    });

    int answer = 0;
    long long lastFinish = 0;
    bool hasChosen = false;

    for (const auto &job : jobs) {
        if (!hasChosen || job.start >= lastFinish) {
            ++answer;
            lastFinish = job.finish;
            hasChosen = true;
        }
    }

    cout << answer << '\n';
}
```

Biến `hasChosen` giúp xử lý công việc đầu tiên mà không phải chọn một giá trị âm vô cùng giả định cho `lastFinish`. Điều kiện `>=` phù hợp với khoảng nửa mở. Bộ so sánh dùng `<`, không dùng `<=`, để thỏa yêu cầu của `sort`.

Sắp xếp tốn `O(n log n)`, quét tốn `O(n)`. Chương trình lưu `O(n)` dữ liệu đầu vào; trạng thái quét chỉ dùng `O(1)` bộ nhớ ngoài mảng công việc.

## 4. Khi thay mục tiêu làm tham lam cũ thất bại

Bây giờ mỗi công việc có lợi ích `w_i`. Mục tiêu là tối đa hóa tổng lợi ích của các công việc tương thích.

| Công việc | Khoảng thời gian | Lợi ích |
|---|---|---:|
| A | `[0, 2)` | 1 |
| B | `[2, 4)` | 1 |
| C | `[0, 4)` | 100 |

Tham lam theo thời điểm kết thúc chọn A rồi B, tổng lợi ích bằng `2`. Chọn riêng C được `100`.

Chứng minh trao đổi ở bài trước đã mất một điều kiện: thay một công việc bằng công việc kết thúc sớm hơn giữ nguyên **số công việc**, nhưng không giữ nguyên **tổng lợi ích**. Do đó không được mang nguyên thuật toán từ bài không trọng số sang bài có trọng số.

Đổi sang “lợi ích lớn nhất trước” cũng không giải quyết được: một công việc `[0, 4)` có lợi ích `5` có thể bị vượt bởi hai công việc `[0, 2)` và `[2, 4)`, mỗi công việc có lợi ích `3`. Muốn dùng tham lam, phải chứng minh đúng chiến lược cụ thể cho đúng tập giả thiết; không thể tiếp tục đổi tiêu chí cho đến khi hết thấy phản ví dụ.
## 5. Quy hoạch động giữ lại các khả năng cần thiết

### 5.1. Trạng thái cho bài chọn khoảng có trọng số

Sắp xếp các công việc theo thời điểm kết thúc tăng dần, đánh số từ `1` đến `n`. Đặt:

```text
dp[i] = tổng lợi ích lớn nhất khi chỉ được dùng i công việc đầu tiên
p(i)  = chỉ số lớn nhất j < i thỏa f_j <= s_i
```

Nếu không có công việc nào đứng trước tương thích, đặt `p(i) = 0`. Giá trị cơ sở là `dp[0] = 0`, tương ứng với tập công việc rỗng.

Với công việc `i`, mọi lời giải thuộc đúng một trong hai trường hợp:

- Không chọn `i`: lợi ích tốt nhất là `dp[i - 1]`.
- Chọn `i`: các công việc còn lại phải kết thúc không muộn hơn `s_i`, nên lợi ích tốt nhất là `dp[p(i)] + w_i`.

Do đó:

```text
dp[i] = max(dp[i - 1], dp[p(i)] + w_i)
```

Đây không phải việc thử mọi tập con riêng biệt. Những tập công việc khác nhau tạo ra cùng bài toán “tối ưu trên một tiền tố” được gom vào cùng một trạng thái.

### 5.2. Vì sao trạng thái này đủ?

Nếu chọn `i`, mọi công việc đã chọn khác có thời điểm kết thúc không quá `s_i`. Vì danh sách đã sắp theo thời điểm kết thúc, chúng nằm trong tiền tố kết thúc ở `p(i)`. Một lời giải tối ưu của tiền tố ấy có thể ghép với `i` mà vẫn hợp lệ.

Nếu không chọn `i`, toàn bộ lời giải nằm trong `i - 1` công việc đầu tiên. Hai trường hợp bao phủ mọi lời giải, và không trường hợp nào đưa vào một tập công việc không hợp lệ. Kết hợp với giá trị cơ sở, công thức tính được giá trị tối ưu bằng quy nạp theo `i`.

Đây là điểm khác với tham lam: khi xử lý `i`, ta chưa chốt “luôn chọn” hoặc “luôn bỏ”. Ta so sánh giá trị tối ưu của hai nhánh rồi lưu kết quả cho những trạng thái sau.

### 5.3. Tìm công việc tương thích bằng tìm kiếm nhị phân

Các giá trị kết thúc đã được sắp tăng dần. Có thể dùng `upper_bound` để đếm số công việc trước `i` có thời điểm kết thúc `<= s_i`. Số lượng ấy chính là chỉ số tiền tố dùng trong `dp`.

Đây là **tìm kiếm nhị phân trên mảng đã sắp xếp**, khác với **tìm kiếm nhị phân trên không gian đáp án** sẽ trình bày phía sau. Cả hai dùng tính đơn điệu, nhưng đối tượng tìm kiếm và vai trò trong lời giải khác nhau.

### 5.4. Cài đặt C++17

Giả sử `1 <= n <= 200000`, `0 <= s_i < f_i <= 10^12`, `0 <= w_i <= 10^9`. Tổng lợi ích có thể đến `2 * 10^14`, nên `dp` dùng `long long`.

Đầu vào gồm `n`, sau đó là `n` dòng `s f w`. Đầu ra là tổng lợi ích lớn nhất.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Job {
    long long start, finish, weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<Job> jobs(n);
    for (auto &job : jobs) {
        cin >> job.start >> job.finish >> job.weight;
    }

    sort(jobs.begin(), jobs.end(), [](const Job &a, const Job &b) {
        if (a.finish != b.finish) return a.finish < b.finish;
        return a.start < b.start;
    });

    vector<long long> ends(n);
    for (int i = 0; i < n; ++i) {
        ends[i] = jobs[i].finish;
    }

    vector<long long> dp(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        const auto &job = jobs[i - 1];

        // Tim trong i - 1 cong viec dung truoc cong viec hien tai.
        int compatibleCount = int(
            upper_bound(ends.begin(), ends.begin() + (i - 1), job.start)
            - ends.begin()
        );

        long long take = dp[compatibleCount] + job.weight;
        long long skip = dp[i - 1];
        dp[i] = max(take, skip);
    }

    cout << dp[n] << '\n';
}
```

Với ví dụ A, B, C ở trên, các giá trị tối ưu qua ba công việc là `1`, `2`, `100` nếu B đứng trước C trong thứ tự hòa thời điểm kết thúc. Nếu C đứng trước B, các trạng thái trung gian có thể khác nhưng kết quả cuối vẫn là `100`.

Mỗi trạng thái dùng một phép tìm kiếm nhị phân, nên phần DP tốn `O(n log n)`. Cộng với sắp xếp, toàn bộ thuật toán vẫn là `O(n log n)` thời gian và `O(n)` bộ nhớ. DP không đồng nghĩa với `O(n^2)`; chi phí phải được suy ra từ trạng thái và cách chuyển cụ thể.

## 6. Dấu hiệu để nghĩ đến quy hoạch động

Quy hoạch động thường phù hợp khi:

- Một lựa chọn hiện tại ảnh hưởng đến các lựa chọn sau, và chưa có chứng minh đủ mạnh để bỏ các nhánh còn lại bằng tham lam.
- Nhiều lịch sử khác nhau dẫn tới cùng một tình trạng cần xử lý tiếp.
- Có thể mô tả tình trạng đó bằng một số tham số vừa đủ, chẳng hạn vị trí đã xét, dung lượng còn lại hoặc số nhóm đã tạo.
- Tổng số trạng thái và số chuyển trên mỗi trạng thái nằm trong giới hạn.

Không tìm được tham lam chưa đủ để kết luận một DP bất kỳ sẽ chạy được. Cũng không phải cứ có hai lựa chọn “lấy hoặc bỏ” là trạng thái một chiều đã đủ.

### 6.1. Ví dụ đổi tiền

Có các mệnh giá dương `1`, `3`, `4`, được dùng mỗi mệnh giá không giới hạn. Cần tạo đúng tổng `6` với ít đồng tiền nhất.

Chọn đồng lớn nhất trước cho `4 + 1 + 1`, dùng ba đồng. Phương án `3 + 3` chỉ dùng hai đồng. Tham lam ấy sai với bộ mệnh giá này.

Một DP phù hợp là:

```text
dp[0] = 0
dp[x] = min(dp[x - c] + 1) với mọi mệnh giá c <= x
```

Chỉ chuyển từ trạng thái đạt được; các tổng không thể tạo được mang giá trị vô cùng. Nếu có `m` mệnh giá và tổng đích là `X`, cách tính tăng dần theo `x` tốn `O(mX)` thời gian, `O(X)` bộ nhớ.

Độ phức tạp này phụ thuộc vào **giá trị số** `X`. Khi `X` quá lớn, lời giải không còn phù hợp dù `m` nhỏ. Đây là ví dụ vì sao phải đọc cả giới hạn số lượng và giới hạn giá trị.

Một bộ mệnh giá cụ thể có thể có tính chất cho phép tham lam. Tuy nhiên, điều đó cần một chứng minh hoặc định lý áp dụng đúng điều kiện; vài ví dụ đổi tiền quen thuộc không chứng minh được cho mọi bộ mệnh giá.

### 6.2. Ví dụ ba lô 0/1

Với sức chứa `50`, ba đồ vật có cặp `(khối lượng, giá trị)` lần lượt là `(10, 60)`, `(20, 100)`, `(30, 120)`. Mỗi đồ vật chỉ lấy nguyên vẹn tối đa một lần.

Chọn theo tỉ lệ giá trị trên khối lượng giảm dần lấy hai đồ vật đầu, tổng giá trị `160`. Hai đồ vật sau có khối lượng `50`, tổng giá trị `220`.

Trạng thái DP theo số đồ vật đã xét và sức chứa có thể xử lý bài 0/1 khi giới hạn sức chứa cho phép. Nếu nén thành một mảng, thứ tự duyệt sức chứa cũng ảnh hưởng đến việc một đồ vật có bị dùng lặp lại hay không. Vì vậy, “có công thức DP” vẫn cần đi cùng mô hình trạng thái và thứ tự cập nhật chính xác.

## 7. Tìm kiếm đáp án: đổi tối ưu thành quyết định

Giả sử cần tìm giá trị nhỏ nhất `B` để một yêu cầu thực hiện được. Xây dựng mệnh đề:

```text
feasible(B) = có tồn tại một lời giải hợp lệ với chi phí không quá B không?
```

Nếu chi phí của một lời giải không quá `B`, chính lời giải đó cũng có chi phí không quá mọi `B' >= B`. Khi đó miền kiểm tra có dạng:

```text
B tăng dần: false false false true true true
                             ^
                       đáp án nhỏ nhất
```

Ta có thể dùng tìm kiếm nhị phân để tìm vị trí đầu tiên có giá trị `true`.

Với bài tối đa hóa một mức đảm bảo, miền có thể mang dạng ngược lại:

```text
B tăng dần: true true true false false false
                       ^
                    true cuối
```

Không được dùng cùng một quy tắc cập nhật biên cho hai dạng mà không xét lại bất biến.

### 7.1. Ba điều kiện phải kiểm tra

1. **Diễn đạt đúng mệnh đề:** kiểm tra sự tồn tại của lời giải hợp lệ, có đầy đủ các điều kiện đề bài.
2. **Chứng minh đơn điệu:** giải thích vì sao khả thi ở một ngưỡng kéo theo khả thi ở mọi ngưỡng theo một phía.
3. **Kiểm tra đủ nhanh:** một lần kiểm tra đúng nhưng quá chậm vẫn có thể khiến toàn bộ tìm kiếm vượt giới hạn.

Tính đơn điệu không chứng minh được bộ kiểm tra. Một hàm tham lam sai có thể trả về một dãy `false/true` nhìn có vẻ hợp lý nhưng vẫn dẫn tới đáp án sai.

### 7.2. “Bằng đúng” và “không quá” có thể khác nhau

Với các mệnh giá `3` và `5`, dùng không giới hạn:

- Tạo đúng tổng `6`: được, bằng `3 + 3`.
- Tạo đúng tổng `7`: không được.
- Tạo đúng tổng `8`: được, bằng `3 + 5`.

Mệnh đề “tạo được đúng tổng `B`” không đơn điệu theo `B`, nên không thể tìm tổng khả thi đầu tiên bằng tìm kiếm nhị phân theo cách thông thường.

Khi xây dựng mệnh đề, cần chứng minh quan hệ giữa các ngưỡng. Không nên suy tính đơn điệu chỉ từ việc đề bài có chữ “nhỏ nhất” hoặc “lớn nhất”.

## 8. Một bài toán, hai hướng giải: chia mảng liên tiếp

Cho mảng `a[1..n]` gồm các số nguyên **không âm**. Phải chia toàn bộ mảng thành **đúng `k` đoạn liên tiếp không rỗng**, với `1 <= k <= n`. Mỗi phần tử thuộc đúng một đoạn, không được đổi thứ tự các phần tử.

Chi phí của một cách chia là tổng lớn nhất trong các đoạn. Cần tìm chi phí nhỏ nhất.

Ví dụ:

```text
a = [7, 2, 5, 10, 8], k = 2

[7, 2, 5] | [10, 8]
    14         18

Chi phí = max(14, 18) = 18
```

Các vị trí cắt khác lần lượt cho:

| Vị trí cắt | Tổng đoạn trái | Tổng đoạn phải | Chi phí |
|---|---:|---:|---:|
| Sau phần tử 1 | 7 | 25 | 25 |
| Sau phần tử 2 | 9 | 23 | 23 |
| Sau phần tử 3 | 14 | 18 | 18 |
| Sau phần tử 4 | 24 | 8 | 24 |

Đáp án của ví dụ là `18`.

## 9. Hướng giải trực tiếp bằng quy hoạch động

Đặt tổng tiền tố:

```text
S[0] = 0
S[i] = a[1] + ... + a[i]
```

Tổng đoạn từ `j + 1` đến `i` là `S[i] - S[j]`.

Trạng thái:

```text
D[g][i] = chi phí nhỏ nhất khi chia i phần tử đầu thành đúng g đoạn không rỗng
```

Nếu đoạn cuối bắt đầu ở `j + 1`, thì `j` phần tử trước đó phải tạo thành đúng `g - 1` đoạn. Chi phí của toàn bộ cách chia là giá trị lớn hơn giữa chi phí phần trước và tổng đoạn cuối:

```text
D[g][i] = min theo j từ g - 1 đến i - 1 của
          max(D[g - 1][j], S[i] - S[j])
```

Giá trị cơ sở cho mảng không âm:

```text
D[0][0] = 0
D[0][i] = vô cùng nếu i > 0
D[g][i] = vô cùng nếu g > i
```

Các trạng thái không hợp lệ không được dùng để tạo đáp án. Đáp án cuối là `D[k][n]`.

### 9.1. Vì sao công thức đúng?

Mỗi cách chia hợp lệ có duy nhất một vị trí bắt đầu đoạn cuối, tức là một giá trị `j`. Khi cố định `j`, phần trước và đoạn cuối phải có chi phí tổng hợp bằng phép `max` trong công thức.

Nếu phần trước chưa tối ưu cho trạng thái `D[g - 1][j]`, thay nó bằng một cách chia tốt hơn không thể làm tăng giá trị lớn nhất của toàn bộ cách chia. Vì thế chỉ cần giữ giá trị tốt nhất cho từng trạng thái. Thử tất cả vị trí `j` hợp lệ bao phủ mọi vị trí của đoạn cuối.

### 9.2. Vì sao có thể quá chậm?

Có `O(kn)` trạng thái, mỗi trạng thái thử `O(n)` vị trí cắt. Cách triển khai trực tiếp có thời gian `O(kn^2)`, bộ nhớ `O(kn)`; nếu chỉ cần giá trị đáp án, có thể dùng hai hàng để giảm bộ nhớ xuống `O(n)`.

Giảm bộ nhớ không tự làm giảm số chuyển trạng thái. Nếu `n = 200000`, ngay cả một lượt xét mọi cặp vị trí cũng đã có bậc `n^2`. Cần tìm một hướng phù hợp hơn cho ràng buộc lớn, hoặc chứng minh thêm cấu trúc để tối ưu DP.

DP trực tiếp vẫn có ích: nó giải thích bài toán một cách rõ ràng và có thể làm lời giải đối chiếu cho các bộ dữ liệu nhỏ.

## 10. Tìm kiếm đáp án kết hợp tham lam cho bài chia mảng

### 10.1. Cố định ngưỡng tổng lớn nhất

Với một giá trị `B`, xét câu hỏi:

> Có thể chia mảng thành đúng `k` đoạn liên tiếp không rỗng sao cho tổng mỗi đoạn không quá `B` không?

Nếu làm được với `B`, cùng cách chia đó vẫn làm được với `B + 1`. Do đó mệnh đề khả thi là đơn điệu theo chiều từ `false` sang `true`.

Vấn đề còn lại là kiểm tra chính xác và đủ nhanh cho mỗi `B`.

### 10.2. Tham lam đếm số đoạn ít nhất

Với các phần tử không âm, ta thực hiện:

1. Bắt đầu đoạn hiện tại với tổng bằng `0`.
2. Đưa phần tử tiếp theo vào đoạn hiện tại nếu tổng mới không vượt `B`.
3. Nếu tổng mới vượt `B`, kết thúc đoạn hiện tại và mở đoạn mới từ phần tử đó.
4. Nếu có một phần tử lớn hơn `B`, kết luận không thể chia với ngưỡng này.

Thuật toán cố kéo dài mỗi đoạn về bên phải nhiều nhất có thể. Gọi số đoạn tạo ra là `g`.

Ví dụ với `B = 17`:

```text
[7, 2, 5] | [10] | [8]
    14       10     8

g = 3
```

Với `B = 18`:

```text
[7, 2, 5] | [10, 8]
    14         18

g = 2
```

### 10.3. Chứng minh tham lam tạo ít đoạn nhất

Gọi `p_t` là vị trí cuối cùng mà tham lam phủ được sau `t` đoạn. Xét một cách chia hợp lệ bất kỳ với các đoạn đều có tổng không quá `B`, gọi các điểm kết thúc của nó là `q_t`.

Ta chứng minh: sau cùng số đoạn, tham lam phủ được ít nhất xa bằng cách chia bất kỳ.

- Với đoạn đầu tiên, tham lam chọn tiền tố dài nhất có tổng không quá `B`, nên `p_1 >= q_1`.
- Giả sử `p_(t-1) >= q_(t-1)`. Nếu tham lam đã phủ đến hoặc qua `q_t`, kết luận cho đoạn thứ `t` là hiển nhiên.
- Nếu chưa đến `q_t`, các phần tử từ `p_(t-1) + 1` đến `q_t` là một hậu tố của đoạn thứ `t` trong cách chia đang so sánh. Vì các phần tử không âm, tổng hậu tố không lớn hơn tổng đoạn ấy, nên vẫn không quá `B`.
- Tham lam kéo dài đoạn thứ `t` xa nhất có thể, vì thế nó cũng phủ được đến ít nhất `q_t`.

Nếu một cách chia dùng `h` đoạn để phủ toàn bộ mảng, tham lam cũng phủ xong sau không quá `h` đoạn. Vậy số đoạn do tham lam tạo ra là nhỏ nhất.

Phần “tổng hậu tố không lớn hơn tổng đoạn” sử dụng trực tiếp giả thiết không âm. Chứng minh không còn nguyên vẹn khi cho phép số âm.

### 10.4. Từ không quá k đoạn sang đúng k đoạn

Tham lam vừa tìm số đoạn ít nhất. Vì thế:

- Nếu `g > k`, không thể có cách chia dùng đúng `k` đoạn.
- Nếu `g <= k`, ta cần lý giải vì sao có thể tăng số đoạn lên đúng `k`.

Với `g < k <= n`, còn ít nhất một đoạn chứa từ hai phần tử trở lên. Tách đoạn ấy thành hai đoạn liên tiếp không rỗng. Do mọi phần tử không âm, tổng mỗi đoạn con không lớn hơn tổng đoạn cũ, nên vẫn không vượt `B`.

Lặp lại việc tách đến khi có đúng `k` đoạn. Do đó, với đầy đủ các giả thiết của bài này:

```text
feasible(B) tương đương với số đoạn tham lam tạo ra <= k
```

Điều kiện `<= k` không phải một quy tắc áp dụng tự động cho mọi bài chia nhóm. Nó đúng ở đây nhờ `k <= n`, đoạn phải liên tiếp không rỗng, và các phần tử không âm cho phép tách đoạn mà không tăng tổng lớn nhất.

### 10.5. Chọn biên tìm kiếm

Đặt:

```text
M = max(a[i])
S = tổng tất cả a[i]
```

Vì các phần tử không âm, đoạn chứa phần tử lớn nhất có tổng ít nhất là `M`. Do đó đáp án không nhỏ hơn `M`.

Ngưỡng `S` luôn khả thi: mọi đoạn của một cách chia bất kỳ đều có tổng không quá tổng toàn mảng. Với `1 <= k <= n`, luôn tồn tại một cách chia thành đúng `k` đoạn không rỗng.

Ta tìm đáp án trong đoạn nguyên đóng `[M, S]`. Nếu toàn bộ mảng bằng `0`, hai biên đều bằng `0` và đáp án được xác định ngay.

Có thể tăng cận dưới bằng `ceil(S / k)`, nhưng cần tính toán số nguyên chính xác. Đây chỉ là cách thu hẹp khoảng tìm kiếm; nó không thay thế bộ kiểm tra.

### 10.6. Theo dõi các lần thử trên ví dụ

Bắt đầu với `low = 10`, `high = 32`:

| `low` | `high` | `mid` | Số đoạn tham lam | Khả thi với `k = 2`? | Cập nhật |
|---:|---:|---:|---:|---|---|
| 10 | 32 | 21 | 2 | Có | `high = 21` |
| 10 | 21 | 15 | 3 | Không | `low = 16` |
| 16 | 21 | 18 | 2 | Có | `high = 18` |
| 16 | 18 | 17 | 3 | Không | `low = 18` |

Hai biên gặp nhau ở `18`.

Bất biến của cách viết này là: **đáp án nhỏ nhất còn nằm trong đoạn `[low, high]`, và `high` là một giá trị khả thi**. Không cần yêu cầu `low` là một giá trị không khả thi.

Nếu `mid` khả thi, đáp án có thể bằng `mid`, nên giữ `mid` bằng cách đặt `high = mid`. Nếu `mid` không khả thi, mọi giá trị không lớn hơn `mid` đều bị loại, nên đặt `low = mid + 1`.

## 11. Cài đặt C++17 cho tìm kiếm đáp án kết hợp tham lam

Giả sử:

```text
1 <= n <= 200000
1 <= k <= n
0 <= a[i] <= 10^9
```

Tổng mảng không vượt `2 * 10^14`. Biến tổng, ngưỡng và biên tìm kiếm phải dùng số nguyên 64 bit.

Đầu vào gồm `n k`, sau đó là `n` số của mảng. Đầu ra là tổng đoạn lớn nhất nhỏ nhất có thể đạt được.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

bool feasible(const vector<long long> &a, int k, long long limit) {
    int groups = 1;
    long long current = 0;

    for (long long value : a) {
        if (value > limit) return false;

        // Sau kiem tra tren: 0 <= value <= limit.
        // Viet dang tru de tranh cong hai so lon khi doi rang buoc.
        if (current > limit - value) {
            ++groups;
            current = value;
            if (groups > k) return false;
        } else {
            current += value;
        }
    }
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    vector<long long> a(n);

    long long low = 0;
    long long high = 0;
    for (long long &value : a) {
        cin >> value;
        low = max(low, value);
        high += value;
    }

    while (low < high) {
        long long mid = low + (high - low) / 2;
        if (feasible(a, k, mid)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    cout << low << '\n';
}
```

Một lần kiểm tra tốn `O(n)` thời gian, `O(1)` bộ nhớ bổ sung. Mỗi vòng tìm kiếm làm giảm khoảng đáp án xấp xỉ một nửa. Số lần gọi kiểm tra là `O(log(S - M + 1))`; với khoảng một giá trị thì không cần gọi. Toàn bộ chương trình dùng `O(n)` bộ nhớ để lưu mảng.

Theo các giới hạn trên, khoảng tìm kiếm không quá `2 * 10^14`, nên cần không quá 48 vòng tìm kiếm nhị phân. Như vậy số lượt xét phần tử có cận khoảng `48n`, phù hợp hơn nhiều so với DP trực tiếp `O(kn^2)` ở dữ liệu lớn. Thời gian chạy cụ thể còn phụ thuộc môi trường chấm và cách cài đặt.

Hai lớp chứng minh cần được giữ riêng: tham lam chứng minh bộ kiểm tra đếm số đoạn đúng; tính đơn điệu chứng minh tìm kiếm nhị phân tìm đúng ngưỡng tối ưu.

## 12. Điều gì hỏng khi cho phép số âm?

Xét:

```text
a = [4, 4, -3], k = 1, B = 5
```

Cả mảng có tổng `5`, nên một đoạn duy nhất là hợp lệ. Nhưng bộ kiểm tra tham lam dành cho số không âm thấy `4 + 4 > 5` và mở đoạn mới quá sớm. Nó không tận dụng được phần tử `-3` phía sau để làm tổng giảm xuống.

Đây là một phản ví dụ cụ thể cho bộ kiểm tra khi bỏ giả thiết không âm.

Các thành phần khác cũng cần được xét lại:

- Với `[5, -5]` và `k = 1`, đáp án là `0`, nhỏ hơn phần tử lớn nhất `5`. Cận dưới `max(a[i])` không còn đúng.
- Cũng với `[5, -5]` và `B = 0`, một đoạn là hợp lệ, nhưng tách thành hai đoạn cho tổng `5` và `-5`, không còn thỏa ngưỡng `0`. Suy luận từ “không quá k” sang “đúng k” không còn được bảo đảm.
- Một phần tử lớn hơn `B` không tự làm bài toán bất khả thi, vì nó có thể nằm cùng các số âm trong một đoạn.

Tuy vậy, mệnh đề **tồn tại cách chia đúng k đoạn có tổng mỗi đoạn không quá B** vẫn đơn điệu theo `B`: một cách chia hợp lệ ở ngưỡng nhỏ vẫn hợp lệ ở ngưỡng lớn. Thành phần bị hỏng là bộ kiểm tra tham lam và các cận dựa vào tính không âm, chứ không phải lập luận đơn điệu ấy.

Nếu muốn giải phiên bản có số âm, cần xây dựng lại bộ kiểm tra hoặc dùng một lời giải trực tiếp phù hợp. Công thức DP theo vị trí cắt vẫn có thể được phát triển cho phiên bản này, nhưng cách khởi tạo cũng phải cho phép chi phí tối ưu âm. Chẳng hạn, có thể dùng `D[1][i] = S[i]` cho `i >= 1`, rồi tính các hàng `g >= 2` trên những trạng thái hợp lệ. Không được giữ máy móc giá trị cơ sở `D[0][0] = 0` trong biểu thức `max` rồi cho rằng nó xử lý cả tổng âm.

## 13. Những phương pháp này có thể kết hợp ra sao?

| Bài toán | Tham lam trực tiếp | Quy hoạch động | Tìm kiếm đáp án |
|---|---|---|---|
| Chọn nhiều khoảng tương thích nhất, mỗi khoảng giá trị 1 | Kết thúc sớm nhất là đúng | Có thể mô hình hóa nhưng thường không cần | Không cần thêm một lớp tìm kiếm khi đã có lời giải trực tiếp đơn giản |
| Chọn khoảng tương thích có tổng lợi ích lớn nhất | Kết thúc sớm nhất nói chung sai | DP tiền tố và công việc tương thích, `O(n log n)` | Chỉ có ích nếu xây được bộ kiểm tra có lợi về chi phí; không thay thế việc tính lợi ích |
| Chia mảng không âm thành k đoạn để giảm tổng đoạn lớn nhất | Quét tham lam chưa tự cho ngay ngưỡng tối ưu | DP trực tiếp `O(kn^2)` | Tìm kiếm ngưỡng và dùng tham lam kiểm tra, `O(n log(S - M + 1))` |
| Đổi tiền tùy ý để tạo đúng tổng, ít đồng nhất | Lấy mệnh giá lớn nhất có thể sai | DP theo tổng nếu tổng đủ nhỏ | Mệnh đề tạo đúng tổng không tự có tính đơn điệu |

Bảng này không phải danh sách các thuật toán duy nhất có thể tồn tại cho từng bài. Nó đối chiếu những cách tiếp cận đã được phân tích trong bài, cùng các điều kiện làm chúng đúng.

### 13.1. DP và tham lam có thể dùng cùng một thứ tự duyệt

Cả hai lời giải chọn khoảng đều sắp theo thời điểm kết thúc. Tuy nhiên, phần sau khi sắp khác nhau:

- Bài không trọng số chốt một lịch duy nhất theo lựa chọn đã được chứng minh an toàn.
- Bài có trọng số giữ các giá trị tối ưu cho những tiền tố để so sánh chọn hoặc bỏ.

Không thể nhận diện một lời giải là tham lam chỉ vì nó có `sort`, cũng không thể nhận diện DP chỉ vì nó có một mảng.

### 13.2. Tìm kiếm đáp án không loại bỏ độ khó của bài quyết định

Giả sử kiểm tra một ngưỡng cần `O(T)` thời gian, và miền đáp án nguyên có `V` giá trị ứng viên. Tìm kiếm nhị phân thường dẫn tới `O(T log V)`, cộng các chi phí chuẩn bị.

Nếu một lần kiểm tra vẫn phải thử số lượng cấu hình tăng theo hàm mũ, lớp tìm kiếm phía ngoài không tự biến lời giải thành đa thức. Nếu DP trực tiếp đã tính được đáp án nhanh hơn nhiều lần gọi kiểm tra, tìm kiếm đáp án có thể còn làm lời giải chậm hơn.

Vì vậy, cần đánh giá chi phí của **toàn bộ** lời giải, không chỉ số vòng lặp tìm kiếm nhị phân.

## 14. Quy trình chọn hướng giải khi làm bài thi

### Bước 1: Viết một mô hình chính xác

Mô tả lời giải hợp lệ và hàm mục tiêu bằng vài dòng hoặc biểu thức. Giữ rõ các điều kiện như thứ tự ban đầu, số nhóm chính xác, trọng số và quy ước đầu mút.

Ví dụ, bài chia mảng yêu cầu giữ nguyên thứ tự. Sắp mảng để phần tử nhỏ đứng trước có thể làm đổi bài toán. Với `[1, 10, 1, 10]`, `k = 2`, đáp án là `11`. Nếu sắp thành `[1, 1, 10, 10]`, đáp án của mảng mới là `12`.

### Bước 2: Ước lượng một lời giải chắc chắn đúng

Có thể là duyệt tập con, thử mọi vị trí cắt hoặc DP trực tiếp. Mục đích là hiểu các lựa chọn và tìm giới hạn chi phí, chưa cần tối ưu ngay.

Trong bài chia mảng, thử vị trí đoạn cuối dẫn tới DP. Trong bài chọn khoảng có trọng số, phân loại theo chọn hoặc bỏ công việc cuối dẫn tới DP tiền tố.

### Bước 3: Nếu nghi tham lam, viết rõ tiêu chí và chứng minh

Một phát biểu như “ưu tiên phần tử tốt nhất” còn thiếu tiêu chí cụ thể. Cần ghi thứ tự so sánh, cách xử lý hòa, thời điểm kiểm tra tính hợp lệ và trạng thái sau lựa chọn.

Thử tìm phản ví dụ nhỏ trước khi đầu tư cài đặt. Các cặp “một lựa chọn lớn đối đầu nhiều lựa chọn nhỏ” hoặc “tiết kiệm một tài nguyên nhưng mất nhiều lợi ích” thường bộc lộ lỗi của tiêu chí.

Nếu có chứng minh trao đổi hoặc chứng minh tham lam luôn đi xa ít nhất bằng mọi phương án sau cùng số bước, hãy nêu rõ đại lượng được bảo toàn.

### Bước 4: Nếu dùng DP, kiểm tra trạng thái có đủ thông tin

Hãy hỏi: hai lịch sử đi đến cùng trạng thái có luôn có cùng tập lựa chọn hợp lệ trong tương lai không? Nếu không, trạng thái đang thiếu thông tin.

Sau đó tính số trạng thái, số chuyển, miền giá trị và bộ nhớ. Đừng dừng ở câu “dùng DP” mà chưa viết được công thức và điều kiện cơ sở.

### Bước 5: Nếu dùng tìm kiếm đáp án, tách ba chứng minh

- Vì sao đáp án nằm trong khoảng đã chọn?
- Vì sao mệnh đề kiểm tra đơn điệu?
- Vì sao chương trình kiểm tra trả về đúng mệnh đề ấy?

Sau đó mới chọn mẫu cập nhật biên và phân tích tổng chi phí.

### Bước 6: Chọn cách đơn giản nhất đáp ứng giới hạn

Một DP rõ ràng có thể phù hợp khi dữ liệu nhỏ. Với dữ liệu lớn, một bộ kiểm tra tuyến tính kết hợp tìm kiếm đáp án có thể cần thiết. Nếu tham lam trực tiếp đã được chứng minh và đủ nhanh, không có lợi ích tự động nào từ việc thêm trạng thái DP hoặc một lớp tìm kiếm bên ngoài.

## 15. Những lỗi cài đặt thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Đúng khi mọi công việc có trọng số 1, sai khi trọng số khác nhau | Mang tiêu chí kết thúc sớm từ bài đếm sang bài tổng lợi ích | Xét lại chứng minh trao đổi; dùng trạng thái phản ánh lợi ích |
| Hai công việc chạm đầu mút bị loại | Dùng `>` thay vì `>=` cho khoảng nửa mở | Thống nhất quy ước khoảng trước khi viết điều kiện |
| DP chọn khoảng bị thiếu phương án nối tiếp | Tìm công việc có `finish < start` thay vì `finish <= start` | Dùng đúng quan hệ tương thích, chọn `upper_bound` phù hợp |
| DP trả kết quả quá tốt dù không có cách chia | Cho trạng thái không hợp lệ bằng 0 hoặc vẫn chuyển từ nó | Dùng giá trị vô cùng và giới hạn chỉ số đúng |
| Tìm kiếm nhị phân không dừng | Cập nhật không loại được `mid` hoặc dùng mẫu biên không tương thích | Viết bất biến, bảo đảm khoảng giảm sau mỗi vòng |
| Bị từ chối ở trường hợp lớn | Tổng, trọng số cộng dồn hoặc biên tìm kiếm dùng `int` | Suy ra cận số học và dùng kiểu đủ rộng |
| Bài chia mảng sai khi tổng vừa bằng ngưỡng | Mở đoạn mới khi `current + value >= B` | Chỉ mở khi tổng mới **lớn hơn** `B` |
| Bài chia mảng báo không được dù có thể tách thêm | Kiểm tra số đoạn tham lam phải bằng đúng k | Dùng `<= k` sau khi chứng minh được việc tách đoạn |
| Bài có số âm sai dù bộ dữ liệu dương đều đúng | Dùng cận hoặc tham lam chỉ hợp lệ cho số không âm | Đọc lại miền dữ liệu, thiết kế lại lời giải |

Cụm từ “vô cùng” trong DP phải được hiện thực hóa bằng một giá trị vượt mọi đáp án hợp lệ, đồng thời không gây tràn khi tính toán. Nếu trạng thái vô cùng tham gia phép cộng, cần chặn chuyển từ trạng thái đó hoặc dùng một cận có khoảng an toàn.

Trong tìm kiếm nguyên, cách tính `mid = low + (high - low) / 2` tránh phép cộng `low + high` có thể tràn khi hai biên đều lớn. Bản thân hiệu `high - low` và tổng đầu vào vẫn phải nằm trong miền của kiểu dữ liệu đã chọn.

## 16. Tự tạo bộ kiểm thử có khả năng phân biệt lời giải

Các kết quả dưới đây là giá trị đối chiếu suy ra từ lập luận và dữ liệu nhỏ. Chúng không phải báo cáo chạy chương trình hoặc kết quả nộp bài trên hệ thống chấm.

### 16.1. Chọn khoảng

| Dữ liệu | Kết quả cần có | Điều được kiểm tra |
|---|---:|---|
| Một khoảng `[2, 5)` | 1 | Trạng thái ban đầu |
| `[1, 3)`, `[3, 5)`, `[5, 7)` | 3 | Cho phép chạm đầu mút |
| `[0, 10)`, `[1, 3)`, `[3, 5)`, `[5, 7)` | 3 | Phân biệt kết thúc sớm với bắt đầu sớm |
| `[2, 4)`, `[0, 3)`, `[3, 6)` | 2 | Phản ví dụ cho tiêu chí khoảng ngắn nhất |
| `[0, 2)` trọng số 1; `[2, 4)` trọng số 1; `[0, 4)` trọng số 100 | 100 | Phân biệt tối đa số lượng và tối đa lợi ích |

Với rất ít công việc, có thể liệt kê mọi tập con, kiểm tra các khoảng trong tập con có tương thích không, rồi lấy mục tiêu tốt nhất. Đây là bộ đối chiếu độc lập với tiêu chí tham lam và công thức DP nhanh.

Các quan hệ hữu ích để tự kiểm tra:

- Hoán vị các dòng công việc không được làm đổi đáp án.
- Nếu mọi trọng số đều bằng 1, đáp án DP có trọng số phải bằng đáp án đếm công việc.
- Thêm một công việc vào tập lựa chọn không thể làm giảm giá trị tối ưu.
- Dịch mọi thời điểm cùng một lượng không làm thay đổi quan hệ giao nhau, do đó không đổi đáp án.

### 16.2. Chia mảng không âm

| Mảng | `k` | Đáp án | Điều được kiểm tra |
|---|---:|---:|---|
| `[5]` | 1 | 5 | Chỉ có một phần tử |
| `[0, 0, 0]` | 2 | 0 | Hai biên bằng nhau, đoạn không rỗng vẫn hợp lệ |
| `[2, 0, 2]` | 2 | 2 | Phần tử 0 và khả năng tách đoạn |
| `[3, 1, 4]` | 1 | 8 | Một đoạn chứa toàn bộ mảng |
| `[3, 1, 4]` | 3 | 4 | Mỗi phần tử là một đoạn |
| `[7, 2, 5, 10, 8]` | 2 | 18 | Trường hợp tổng quát |
| `[1000000000, 1000000000, 1000000000]` | 1 | 3000000000 | Tổng vượt số nguyên 32 bit có dấu |

Với `n` nhỏ, có `n - 1` khe giữa các phần tử. Chọn đúng `k - 1` khe để cắt, tính tổng từng đoạn rồi lấy chi phí nhỏ nhất. Cách liệt kê này bám sát định nghĩa, phù hợp để đối chiếu với DP và tìm kiếm đáp án trên dữ liệu nhỏ.

Với các mảng không âm, còn có thể kiểm tra các tính chất:

- `k = 1` thì đáp án bằng tổng mảng.
- `k = n` thì đáp án bằng phần tử lớn nhất.
- Tăng `k` nhưng vẫn giữ `k <= n` không được làm đáp án tăng.
- Nhân mọi phần tử với cùng một số nguyên không âm `c` thì đáp án cũng được nhân với `c`.
- Các giá trị `feasible(B)` khi duyệt `B` tăng dần chỉ được chuyển từ `false` sang `true` một lần.

Các tính chất này giúp phát hiện lỗi, nhưng không thay cho chứng minh. Một chương trình có thể thỏa vài quan hệ trên mà vẫn tính sai ở những trường hợp khác.

## 17. Đọc kết quả chấm để xác định phần cần sửa

Khi lời giải bị từ chối, hãy tách khả năng sai mô hình khỏi lỗi cài đặt.

**Wrong Answer:** ưu tiên kiểm tra giả thiết thuật toán, phản ví dụ cho tiêu chí tham lam, định nghĩa trạng thái, đầu mút và số nhóm. Với tìm kiếm đáp án, thử một ngưỡng cụ thể và tự xác định `feasible` đúng hay sai trước khi kiểm tra vòng lặp tìm kiếm.

**Time Limit Exceeded:** tính lại số trạng thái, số chuyển và số lần kiểm tra. Một hàm `feasible` chứa hai vòng lặp lồng nhau có thể làm toàn bộ lời giải thành `O(n^2 log V)`, dù vòng tìm kiếm nhị phân chỉ chạy vài chục lần.

**Memory Limit Exceeded:** kiểm tra kích thước bảng DP. Nén hàng khi chuyển chỉ phụ thuộc hàng trước có thể giúp bộ nhớ, nhưng cần bảo toàn dữ liệu còn được dùng. Nếu phải dựng lại lời giải, còn phải tính chi phí lưu dấu vết hoặc lựa chọn một cách dựng lại phù hợp.

**Lỗi ở dữ liệu lớn:** kiểm tra tràn số, phép cộng với vô cùng, độ rộng kiểu dữ liệu của tổng và biên. Cũng cần xác định thuật toán đang vượt giới hạn hay chỉ có lỗi số học; hai nguyên nhân dẫn đến hai hướng sửa khác nhau.

Sau mỗi sửa đổi có ý nghĩa, dùng lại ca nhỏ đã gây lỗi, rồi kiểm tra những trường hợp liên quan đến điều kiện vừa sửa. Không nên đổi thuật toán ngẫu nhiên theo từng phản hồi mà chưa hiểu vì sao phiên bản cũ sai.

## 18. Bài tập tự kiểm tra

### Câu 1

Một bạn nói: “Chọn khoảng kết thúc sớm nhất đã đúng cho bài đếm số khoảng, vậy thêm trọng số chỉ cần cộng trọng số của các khoảng được chọn.” Hãy chỉ ra lỗi trong lập luận và đưa ra dữ liệu phản ví dụ.

### Câu 2

Trong DP chọn khoảng có trọng số, vì sao nhánh chọn công việc `i` dùng `dp[p(i)]`, không dùng luôn `dp[i - 1]`?

### Câu 3

Với `a = [2, 3, 1, 2, 4, 3]`, `k = 3`, hãy tìm tổng đoạn lớn nhất nhỏ nhất. Chứng minh một ngưỡng thấp hơn đáp án là không khả thi.

### Câu 4

Với bài chia mảng không âm, vì sao `g < k` trong bộ kiểm tra vẫn có thể trả về `true`? Nếu cho phép số âm, hãy đưa ra một ví dụ làm lập luận ấy thất bại.

### Câu 5

Một bộ kiểm tra tốn `O(n^2)`, khoảng đáp án có tối đa `10^12` giá trị nguyên. Bọc bộ kiểm tra bằng tìm kiếm nhị phân có làm toàn bộ thuật toán trở thành `O(n log n)` không?

### Câu 6

Có các mệnh giá `3` và `5`, dùng không giới hạn. Mệnh đề “tạo được đúng tổng B” có cho phép tìm kiếm nhị phân theo B không? Hãy kiểm tra các tổng `6`, `7`, `8`.

## 19. Gợi ý và đáp án tự đối chiếu

### Câu 1

Chứng minh trao đổi chỉ bảo toàn số lượng khi thay công việc đầu bằng công việc kết thúc sớm hơn; nó không bảo toàn tổng trọng số. Dùng `[0, 2)` trọng số 1, `[2, 4)` trọng số 1, `[0, 4)` trọng số 100. Tiêu chí kết thúc sớm cho tổng 2, trong khi giá trị tối ưu là 100.

### Câu 2

Một lời giải tối ưu của `i - 1` công việc đầu có thể chứa công việc giao với `i`. Chỉ những công việc kết thúc không muộn hơn `s_i` mới được ghép với `i`. Chúng tạo thành tiền tố đến `p(i)` sau khi sắp theo thời điểm kết thúc, vì thế cần dùng `dp[p(i)]`.

### Câu 3

Đáp án là `6`, với cách chia:

```text
[2, 3, 1] | [2, 4] | [3]
     6         6      3
```

Ở ngưỡng `5`, tham lam tạo:

```text
[2, 3] | [1, 2] | [4] | [3]
```

Cần bốn đoạn. Vì tham lam đã được chứng minh tạo ít đoạn nhất cho mảng không âm, không có cách chia thành ba đoạn với ngưỡng 5. Tính đơn điệu loại luôn các ngưỡng nhỏ hơn 5.

### Câu 4

Khi các phần tử không âm và `k <= n`, có thể tách thêm một đoạn có ít nhất hai phần tử mà không làm tổng đoạn con vượt tổng cũ. Lặp đến đúng `k` đoạn.

Với `[5, -5]`, ngưỡng `0`, một đoạn hợp lệ nhưng hai đoạn không hợp lệ. Số âm làm tổng một đoạn con có thể lớn hơn tổng đoạn ban đầu.

### Câu 5

Không. Số lần kiểm tra có bậc `log V`, nên toàn bộ phần kiểm tra có thời gian `O(n^2 log V)`, với `V` là số giá trị ứng viên. Khoảng `10^12` cần khoảng 40 vòng, nhưng mỗi vòng vẫn có chi phí bậc hai theo `n`.

### Câu 6

Không thể dùng trực tiếp tìm kiếm nhị phân với mệnh đề ấy: `6` tạo được bằng `3 + 3`, `7` không tạo được, `8` tạo được bằng `3 + 5`. Dãy kết quả không đơn điệu. Cần một mô hình khác phù hợp với đúng câu hỏi tối ưu đang giải.