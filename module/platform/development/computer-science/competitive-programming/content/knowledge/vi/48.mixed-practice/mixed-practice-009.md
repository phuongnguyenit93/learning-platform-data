# Tối ưu lời giải vượt thời gian hoặc bộ nhớ bằng phân tích nút thắt

Một lời giải đúng vẫn có thể bị **Time Limit Exceeded (TLE)** hoặc **Memory Limit Exceeded (MLE)**. Cách sửa hiệu quả không phải là thay mọi vòng lặp bằng mẹo nhanh hơn, mà là tìm phần chiếm tài nguyên lớn nhất, giải thích vì sao nó lớn và thay đổi đúng phần đó.

Trong bài thực hành tổng hợp này, ta dùng hai tình huống độc lập: đếm đoạn con bị TLE và quy hoạch động ba lô bị MLE. Mục tiêu là rèn một quy trình dùng được khi luyện giải đề và đọc kết quả từ hệ thống chấm tự động.

## 1. Kết quả cần đạt

Sau bài học, bạn cần có thể:

- Từ giới hạn n, số test và kích thước trạng thái, ước lượng lượng việc và bộ nhớ trước khi chạy.
- Phân biệt nút thắt thuật toán, truy cập dữ liệu, cấp phát và nhập xuất.
- Đổi thuật toán khi bậc tăng trưởng không phù hợp; giảm hằng số khi thuật toán đã phù hợp.
- Giảm bộ nhớ dựa trên vòng đời dữ liệu, không làm hỏng quan hệ phụ thuộc.
- Kiểm tra lại tính đúng đắn sau mỗi tối ưu, thay vì chỉ nhìn thời gian giảm.

Cần biết trước: độ phức tạp Big-O, mảng, vòng lặp, tổng tiền tố và quy hoạch động cơ bản. Mã minh họa dùng C++17.

## 2. Đọc verdict như một dấu hiệu, không phải chẩn đoán hoàn chỉnh

| Dấu hiệu | Giả thuyết cần kiểm tra | Điều chưa thể kết luận ngay |
|---|---|---|
| TLE khi n lớn | Thuật toán tăng quá nhanh, vòng lặp thừa, nhập xuất chậm | Không thể khẳng định chỉ cần bật nhập xuất nhanh |
| TLE ở nhiều test nhỏ | Khởi tạo lại vùng lớn, tổng số test lớn, vòng lặp không kết thúc | Không thể chỉ nhìn n lớn nhất của một test |
| MLE ngay sau cấp phát | Mảng trạng thái hoặc bản sao dữ liệu quá lớn | Không có nghĩa mọi biến đều cần đổi kiểu nhỏ hơn |
| Bộ nhớ tăng trong quá trình chạy | Lưu lịch sử không cần thiết, thêm phần tử không giới hạn, nhiều cấu trúc cùng sống | Không phải lúc nào cũng là rò rỉ bộ nhớ |
| Runtime Error (RE) ở dữ liệu lớn | Tràn stack, truy cập ngoài mảng, cấp phát thất bại | Không nên tự đổi nhãn thành MLE |
| Sau tối ưu chuyển sang Wrong Answer (WA) | Mất bất biến, sai thứ tự cập nhật, tràn số | Chạy nhanh không chứng minh lời giải đúng |

Verdict phụ thuộc cơ chế chấm. Một cấp phát quá lớn có thể được báo bằng MLE hoặc lỗi thực thi. Hãy kết hợp verdict với phân tích mã và dữ liệu thử.

Trước khi tối ưu, loại trừ các lỗi như vòng lặp không tiến, đọc sai số lượng phần tử hoặc in kết quả gỡ lỗi quá nhiều. Đây không phải những lỗi có thể sửa bằng cách đổi cấu trúc dữ liệu cho nhanh hơn.

## 3. Lập “ngân sách tài nguyên” từ đề bài

### 3.1. Ngân sách thời gian là lượng việc, không chỉ Big-O

Ghi rõ biến nào quyết định kích thước:

- Một lần duyệt mảng: khoảng n bước.
- Duyệt mọi cặp l < r: n(n − 1)/2 cặp.
- Duyệt mọi đoạn con không rỗng: n(n + 1)/2 đoạn.
- DP hai chiều: số trạng thái nhân với số chuyển trạng thái cho mỗi trạng thái.
- Nhiều test: cộng chi phí của từng test, không chỉ lấy test lớn nhất.

Ví dụ n = 200 000:

- Một lần duyệt: 200 000 phần tử.
- Mọi đoạn con: 20 000 100 000 đoạn.

Giảm vài phép cộng trong mỗi lần kiểm tra không cứu được việc duyệt hàng chục tỷ đoạn.

Không có quy tắc phổ quát “một giây chạy được X phép toán”. Một phép chia, truy cập cây, tìm kiếm bảng băm và cộng số nguyên có chi phí khác nhau; máy chấm, trình biên dịch và dữ liệu cũng ảnh hưởng. Ước lượng giúp loại phương án sai bậc, còn đo đạc dùng để so sánh các phương án còn khả thi.

Với nhiều test, dùng đúng ràng buộc tổng. Nếu tổng n không quá S và mỗi n không quá N, ta có:

- Thuật toán tuyến tính: tổng chi phí O(S).
- Thuật toán bậc hai: tổng nᵢ² ≤ N × S.

Không được tự giả định đề có giới hạn tổng n nếu đề không nói.

### 3.2. Ngân sách bộ nhớ là mức dùng đồng thời lớn nhất

Ước lượng dữ liệu chính:

> Số phần tử × số byte mỗi phần tử.

Trong các ví dụ dưới đây, ta tính với phần tử 64 bit chiếm 8 byte. Cần phân biệt:

- 1 MB thập phân = 1 000 000 byte.
- 1 MiB = 1 048 576 byte.
- Nếu đề chỉ ghi MB, đọc quy ước của hệ thống khi cần so sát giới hạn.

Một triệu số nguyên 64 bit cần khoảng 8 MB, chưa kể đối tượng chứa và phần tài nguyên khác của chương trình.

Với vector, kích thước vùng đã cấp phát có thể lớn hơn số phần tử đang dùng. Cây, bảng băm và cấu trúc chứa nhiều đối tượng còn có con trỏ, metadata và chi phí cấp phát. Do đó không thể dùng số byte của khóa và giá trị để tính chính xác bộ nhớ của chúng.

**Bộ nhớ đỉnh** mới quan trọng. Khi tạo bản sao mảng rồi mới xóa bản gốc, cả hai cùng tồn tại trong một khoảng thời gian. Khi sắp xếp, cũng cần tính bộ nhớ phụ của thuật toán đang dùng.

Một mảng lớn đặt trên stack có thể vượt giới hạn stack dù tổng bộ nhớ chưa vượt giới hạn toàn chương trình. Chuyển nó sang vùng cấp phát động có thể tránh lỗi stack nhưng không giảm số byte dữ liệu cần giữ.

### 3.3. Chọn ứng viên tối ưu bằng bằng chứng

Ghi một dòng cho mỗi khối chính:

| Khối | Số lần thực hiện | Chi phí hoặc dung lượng | Có cần giữ nguyên không? |
|---|---:|---|---|
| Đọc dữ liệu | n | Tuyến tính | Có |
| Vòng lặp lồng nhau | Khoảng n²/2 | Chi phối thời gian | Có thể đổi cách đếm |
| Bảng DP | (n + 1)(W + 1) ô | Chi phối bộ nhớ | Có thể chỉ cần lớp trước |
| In kết quả | Một lần | Rất nhỏ | Không phải ưu tiên |

Quy tắc thực dụng: sửa phần chiếm nhiều nhất trước. Nếu nhập xuất chỉ chiếm 10% thời gian, kể cả loại bỏ toàn bộ phần ấy, chương trình chỉ nhanh hơn tối đa khoảng 1/0,9 ≈ 1,11 lần. Nó không bù được khoảng cách gấp hàng trăm lần của thuật toán.

## 4. Tình huống A: lời giải đếm đoạn con bị TLE

### 4.1. Đề bài tự luyện

Cho mảng a gồm n số nguyên **không âm**. Đếm số đoạn con liên tiếp, không rỗng, có tổng không vượt quá K.

Ràng buộc:

- 1 ≤ n ≤ 200 000.
- 0 ≤ aᵢ ≤ 10⁹.
- 0 ≤ K ≤ 10¹⁴.
- Một test trong mỗi lần chạy.

Định dạng nhập:

~~~text
n K
a1 a2 ... an
~~~

In ra một số nguyên: số đoạn thỏa điều kiện.

Ví dụ:

~~~text
Input
5 4
1 2 1 3 0

Output
10
~~~

Trước khi đọc phần lời giải, hãy trả lời:

1. Tổng tiền tố có giúp duyệt mọi đoạn trong thời gian phù hợp không?
2. Tính không âm của phần tử cho ta tính đơn điệu nào?
3. Số đoạn lớn nhất có vừa số nguyên có dấu 32 bit không?

### 4.2. Khoanh vùng nút thắt

Lời giải trực tiếp dùng tổng tiền tố:

~~~cpp
long long answer = 0;
for (int l = 0; l < n; ++l) {
    for (int r = l; r < n; ++r) {
        if (prefix[r + 1] - prefix[l] <= K) {
            ++answer;
        }
    }
}
~~~

Mỗi tổng đoạn được tính O(1), nhưng số đoạn vẫn là n(n + 1)/2. Vì vậy:

- Thời gian: O(n²).
- Bộ nhớ phụ cho tổng tiền tố: O(n).

**Nút thắt là số đoạn được xét, không phải phép tính tổng.**

Bỏ vòng lặp bằng cách dùng hai con trỏ mới là thay đổi quyết định. Chỉ thay vector bằng mảng tĩnh, giảm tên biến hay bật tối ưu trình biên dịch không đổi được O(n²).

### 4.3. Tính đơn điệu dẫn đến cửa sổ trượt

Giữ cửa sổ [left, right] với tổng sum.

Khi tăng right:

1. Cộng a[right] vào sum.
2. Khi sum > K, bỏ phần tử ở left và tăng left.
3. Khi cửa sổ đã hợp lệ, cộng right − left + 1 vào đáp án.

Tại sao cộng được cả một nhóm đoạn?

Vì mọi phần tử không âm, bỏ một số phần tử đầu cửa sổ không làm tổng tăng. Khi [left, right] hợp lệ, mọi đoạn kết thúc tại right và bắt đầu trong [left, right] đều hợp lệ.

Ngược lại, một vị trí bắt đầu đã bị bỏ khi tổng vượt K sẽ không trở nên hợp lệ trở lại khi ta kéo right sang phải: thêm phần tử không âm không làm tổng giảm. Vì thế left không cần lùi.

Có thể xảy ra left = right + 1 khi riêng a[right] đã lớn hơn K. Khi đó cửa sổ rỗng và đóng góp bằng 0.

### 4.4. Minh họa theo từng đầu phải

Với a = [1, 2, 1, 3, 0], K = 4:

| right, đánh số từ 0 | Cửa sổ sau khi thu gọn | Tổng | Số đoạn mới | Đáp án cộng dồn |
|---:|---|---:|---:|---:|
| 0 | [1] | 1 | 1 | 1 |
| 1 | [1, 2] | 3 | 2 | 3 |
| 2 | [1, 2, 1] | 4 | 3 | 6 |
| 3 | [1, 3] | 4 | 2 | 8 |
| 4 | [1, 3, 0] | 4 | 2 | 10 |

Ở right = 3, ban đầu tổng là 7. Bỏ 1 còn 6, bỏ tiếp 2 còn 4. Hai đoạn hợp lệ kết thúc tại đây là [1, 3] và [3].

### 4.5. Cài đặt hoàn chỉnh

~~~cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long K;
    cin >> n >> K;

    vector<long long> a(n);
    for (long long &x : a) cin >> x;

    int left = 0;
    long long sum = 0;
    long long answer = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];

        while (left <= right && sum > K) {
            sum -= a[left];
            ++left;
        }

        answer += right - left + 1;
    }

    cout << answer << '\n';
    return 0;
}
~~~

**Chứng minh ngắn:** Sau vòng while, cửa sổ hiện tại hợp lệ hoặc rỗng. Mọi vị trí bắt đầu từ left đến right cho đoạn hợp lệ do tính không âm. Mọi vị trí trước left đã bị loại vì tạo tổng quá lớn và không thể trở nên hợp lệ khi đầu phải tăng. Vì vậy có đúng right − left + 1 đoạn hợp lệ kết thúc ở right. Mỗi đoạn có duy nhất một đầu phải nên được đếm đúng một lần.

**Độ phức tạp:**

- right tăng n lần.
- left chỉ tăng, tổng cộng tối đa n lần.
- Tổng thời gian O(n), dù có vòng while nằm trong vòng for.
- Mã trên dùng O(n) bộ nhớ cho mảng, còn các biến làm việc dùng O(1).

Không được gọi toàn bộ lời giải là O(1) bộ nhớ: việc loại mảng tổng tiền tố không đồng nghĩa đã loại mảng đầu vào. Khi left cần bỏ phần tử cũ, ta vẫn phải biết giá trị của nó.

**Kiểu số:** Tổng có thể tới 2 × 10¹⁴; đáp án lớn nhất là 20 000 100 000. Cả hai cần kiểu 64 bit. Nếu tính n(n + 1)/2 bằng mã, dùng biểu thức như 1LL * n * (n + 1) / 2 để tránh tràn ngay ở phép nhân trung gian.

### 4.6. Điều kiện không được đánh mất khi tối ưu

Cửa sổ trượt trên phụ thuộc vào aᵢ ≥ 0.

Nếu có số âm, vị trí bắt đầu đã bị loại có thể hợp lệ trở lại. Ví dụ a = [3, −2], K = 2:

- Ở đầu phải đầu tiên, đoạn [3] bị loại.
- Nhưng khi xét tiếp, đoạn [3, −2] có tổng 1 và phải được đếm.

Thuật toán trên chỉ đếm đoạn [−2], bỏ sót đoạn dài hai phần tử. Khi đề cho số âm, cần phân tích lại, chẳng hạn đếm quan hệ giữa các tổng tiền tố bằng cấu trúc dữ liệu phù hợp; không được giữ nguyên chứng minh cũ.

### 4.7. Ca kiểm thử nhắm đúng rủi ro

| Mảng | K | Đáp án | Lỗi có thể phát hiện |
|---|---:|---:|---|
| [0] | 0 | 1 | Quên đếm đoạn gồm số 0 |
| [5] | 4 | 0 | Cửa sổ rỗng, lỗi chỉ số |
| [0, 0, 0] | 0 | 6 | Xử lý bằng ngưỡng và nhiều số 0 |
| [2, 2, 2] | 3 | 3 | Thu gọn nhiều lần |
| [1, 2, 3] | 100 | 6 | Mọi đoạn đều hợp lệ |
| 200 000 số 0 | 0 | 20 000 100 000 | Tràn kiểu đáp án |

Với n nhỏ, lời giải O(n²) là bộ đối chiếu hữu ích. Sinh nhiều mảng ngắn không âm và so hai đáp án; không cần bỏ lời giải chậm chỉ vì nó không dùng để nộp.

## 5. Tình huống B: bảng ba lô vượt bộ nhớ

### 5.1. Đề bài tự luyện

Có n món đồ. Món i có trọng lượng wᵢ và giá trị vᵢ. Mỗi món được lấy **tối đa một lần**. Chọn các món sao cho tổng trọng lượng không vượt W và tổng giá trị lớn nhất.

Ràng buộc:

- 1 ≤ n ≤ 200.
- 1 ≤ W ≤ 200 000.
- 1 ≤ wᵢ ≤ W.
- 1 ≤ vᵢ ≤ 10⁹.
- Giới hạn bộ nhớ giả định của bài luyện: 64 MiB.
- Chỉ cần giá trị tối ưu, không yêu cầu xuất danh sách món.

Định dạng nhập:

~~~text
n W
w1 v1
w2 v2
...
wn vn
~~~

Ví dụ:

~~~text
Input
3 7
3 4
4 5
2 3

Output
9
~~~

Đáp án lấy món có trọng lượng 3 và 4, tổng trọng lượng 7, tổng giá trị 9.

Hãy tự xác định: n × W có bao nhiêu trạng thái? Nếu mỗi trạng thái chiếm 8 byte, tại sao bảng đầy đủ không phù hợp? Những hàng nào thực sự cần cho phép chuyển trạng thái tiếp theo?

### 5.2. Phân tích lời giải trước khi cấp phát

Định nghĩa D[i][c] là tổng giá trị lớn nhất dùng các món từ 1 đến i, với tổng trọng lượng không vượt c.

- Không lấy món i: D[i − 1][c].
- Nếu c ≥ wᵢ, có thể lấy món i: D[i − 1][c − wᵢ] + vᵢ.

Lấy giá trị lớn hơn trong các lựa chọn hợp lệ. D[0][c] = 0 vì được phép chọn tập rỗng.

Bảng (n + 1) × (W + 1) số 64 bit ở giới hạn lớn nhất cần:

> 201 × 200 001 × 8 = 321 601 608 byte ≈ 306,7 MiB.

Chỉ dữ liệu trong bảng đã vượt 64 MiB. Không cần chạy chương trình để xác nhận cách lưu này không phù hợp.

Trong khi đó số lần cập nhật ở O(nW) không quá khoảng 40 triệu. Đây là ứng viên thời gian cần đánh giá theo giới hạn thời gian thực của đề, nhưng **lỗi bộ nhớ hiện tại đã có bằng chứng rõ ràng**. Nén bộ nhớ không tự biến độ phức tạp thời gian thành O(W).

### 5.3. Tối ưu bằng vòng đời trạng thái

Hàng i chỉ phụ thuộc hàng i − 1. Ta có thể giữ hai hàng thay vì toàn bộ bảng:

- Hàng trước chưa bị sửa khi đang tính hàng mới.
- Sau khi hoàn tất một món, đổi vai trò hai hàng.
- Bộ nhớ giảm còn O(W).

Có thể nén tiếp xuống một mảng dp[c]. Tuy nhiên, cập nhật tại chỗ đòi hỏi chọn đúng thứ tự.

Với mỗi món (w, v), duyệt c **giảm** từ W xuống w:

~~~cpp
dp[c] = max(dp[c], dp[c - w] + v);
~~~

Vì w > 0, chỉ số c − w nhỏ hơn c. Khi duyệt giảm, dp[c − w] chưa bị cập nhật bằng món hiện tại. Nó vẫn biểu diễn kết quả của các món trước. Do đó mỗi món chỉ được lấy tối đa một lần.

Nếu duyệt tăng, dp[c − w] có thể đã chứa chính món này. Khi ấy bạn đã vô tình chuyển sang bài cho phép lấy một món nhiều lần.

Ví dụ một món (w = 2, v = 3), W = 4:

- Duyệt giảm: dp[4] = 3, đáp án đúng.
- Duyệt tăng: cập nhật dp[2] = 3 rồi dp[4] = dp[2] + 3 = 6, sai vì lấy cùng món hai lần.

Đây là minh chứng rằng “giảm một chiều mảng” là thay đổi về phụ thuộc dữ liệu, không chỉ là thay cách cấp phát.

### 5.4. Cài đặt hoàn chỉnh

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, W;
    cin >> n >> W;

    vector<long long> dp(W + 1, 0);

    for (int i = 0; i < n; ++i) {
        int w;
        long long v;
        cin >> w >> v;

        for (int c = W; c >= w; --c) {
            dp[c] = max(dp[c], dp[c - w] + v);
        }
    }

    cout << dp[W] << '\n';
    return 0;
}
~~~

**Tính đúng đắn:** Trước khi xử lý món i, dp lưu đúng kết quả cho i − 1 món. Với c ≥ wᵢ, hai phương án không lấy và lấy món i được so sánh; do duyệt giảm, trạng thái nguồn vẫn thuộc i − 1 món. Với c < wᵢ, món không thể được lấy và trạng thái giữ nguyên. Sau khi hoàn tất, dp đúng cho i món. Quy nạp từ mảng ban đầu toàn 0 cho kết quả cuối cùng đúng.

**Tài nguyên sau tối ưu:**

| Thành phần | Trước | Sau |
|---|---|---|
| Thời gian | O(nW) | O(nW) |
| Dữ liệu DP | Khoảng 306,7 MiB | 200 001 × 8 byte, khoảng 1,53 MiB |
| Lưu toàn bộ đồ vật | Có thể có | Không cần, xử lý từng món khi đọc |
| Khả năng nhìn lại mọi hàng | Có | Không còn |

Tổng giá trị có thể đạt 200 × 10⁹, nên không thể đổi dp sang số nguyên 32 bit chỉ để tiết kiệm bộ nhớ.

Mảng khởi tạo toàn 0 đúng vì trạng thái là “trọng lượng **không vượt** c”, cho phép tập rỗng. Nếu đổi đề thành “trọng lượng **đúng bằng** c”, phải biểu diễn trạng thái không thể đạt, không thể giữ nguyên mọi giá trị ban đầu.

Đề hiện tại không cần truy vết. Nếu phải in danh sách món đã chọn, cần thiết kế riêng cách phục hồi trạng thái. Không được khẳng định luôn truy vết đúng chỉ bằng cách gắn một mảng cha vào DP một chiều mà không kiểm tra việc các trạng thái nguồn bị ghi đè.

### 5.5. Ca kiểm thử sau khi nén bộ nhớ

| Món (trọng lượng, giá trị) | W | Đáp án | Mục đích |
|---|---:|---:|---|
| [(2, 3)] | 4 | 3 | Phát hiện duyệt tăng sai |
| [(3, 10)] | 2 | 0 | Món không vừa; đây là ca mở rộng ngoài điều kiện wᵢ ≤ W để kiểm tra khả năng xử lý |
| [(2, 3), (2, 3)] | 4 | 6 | Hai món giống nhau vẫn là hai món riêng |
| [(3, 4), (4, 5), (2, 3)] | 7 | 9 | So sánh nhiều cách ghép |
| [(1, 10⁹), (1, 10⁹), (1, 10⁹)] | 3 | 3 × 10⁹ | Phát hiện tràn số 32 bit |

Khi kiểm tra theo đúng ràng buộc bài đã cho, dùng các ca hợp lệ. Ca mở rộng giúp suy luận mã nhưng không phải bằng chứng hệ thống chấm sẽ có dữ liệu ngoài đề.

Với số món nhỏ, có thể duyệt mọi tập con để tạo đáp án đối chiếu, tính tổng trọng lượng và giá trị của từng tập. Bộ đối chiếu này độc lập với phép chuyển DP nên đặc biệt hữu ích khi kiểm tra lỗi nén trạng thái.

## 6. Quy trình thực hành: một giả thuyết, một thay đổi, một lần đối chiếu

### Bước 1: Giữ một mốc đúng đắn

Lưu phiên bản đang có cùng các ca nhỏ đã kiểm tra. Nếu lời giải hiện tại đã WA thì phải làm rõ tính đúng trước; kết quả thời gian của một chương trình không giải đúng bài không có nhiều giá trị.

### Bước 2: Viết giả thuyết nút thắt

Dùng câu có thể kiểm chứng:

- “Có khoảng 20 tỷ đoạn cần xét; nút thắt là hai vòng lặp.”
- “Bảng DP cần hơn 300 MiB; nút thắt là giữ mọi lớp.”
- “Mỗi test xóa cả mảng kích thước tối đa dù chỉ dùng ít phần tử; chi phí khởi tạo đang lấn phần xử lý.”

Tránh câu mơ hồ như “C++ chậm” hoặc “chắc do vector”.

### Bước 3: Chọn thay đổi nhỏ nhất giải quyết đúng nguyên nhân

Thứ tự ưu tiên thường hữu ích:

1. Đổi mô hình hoặc thuật toán để giảm lượng việc.
2. Loại trạng thái, dữ liệu và bản sao không cần giữ.
3. Cải thiện cách bố trí và truy cập dữ liệu.
4. Giảm cấp phát, thao tác lặp lại và chi phí nhập xuất.

Đây không phải luật cứng: nếu đo được thời gian chủ yếu nằm ở nhập dữ liệu thì sửa nhập dữ liệu là đúng. Điều quan trọng là có bằng chứng.

Một số ví dụ cần giữ đúng điều kiện:

- Truyền mảng bằng tham chiếu chỉ đọc thay vì sao chép khi hàm không cần sửa.
- Dùng vùng nhớ liên tiếp khi mô hình truy cập phù hợp.
- Cấp phát trước dung lượng vector nếu biết cận, nhưng không đặt cận khổng lồ vô cớ.
- Không xóa cả miền chỉ số lớn sau mỗi test khi chỉ một phần nhỏ được dùng; nếu dùng dấu thời gian hoặc danh sách ô đã chạm, phải kiểm tra trạng thái không bị sót giữa các test.
- Giảm tần suất xả bộ đệm đầu ra; với bài tương tác vẫn phải tuân thủ yêu cầu xả bộ đệm của giao thức.

Đổi kiểu số nhỏ hơn chỉ hợp lệ sau khi chứng minh mọi giá trị, kể cả trung gian, đều nằm trong miền biểu diễn.

### Bước 4: Kiểm tra tính đúng sau thay đổi

Thử bốn nhóm dữ liệu:

- Nhỏ nhất: một phần tử, một món, sức chứa nhỏ.
- Sát ranh giới: bằng ngưỡng, vượt ngưỡng một đơn vị, bằng đúng sức chứa.
- Cấu trúc bất lợi: nhiều số 0, dữ liệu trùng, chỉ một phương án hợp lệ.
- Lớn nhất: kiểm tra tốc độ, bộ nhớ và tràn số.

Với dữ liệu nhỏ, so lời giải tối ưu với lời giải vét cạn. Khi lệch, thu nhỏ dữ liệu để hiểu lỗi trước khi tiếp tục tối ưu.

### Bước 5: So sánh tài nguyên một cách có ý nghĩa

Giữ cùng dữ liệu, phiên bản trình biên dịch và chế độ biên dịch khi so hai phiên bản. Nếu đo thời gian, chạy vài lần để tránh kết luận từ một mẫu nhiễu.

Nếu n tăng gấp đôi, xu hướng lý tưởng của phần chi phối thường là:

| Bậc tăng trưởng | Tỉ lệ lượng việc gần đúng |
|---|---:|
| O(n) | 2 lần |
| O(n log n) | Hơi hơn 2 lần |
| O(n²) | 4 lần |

Đây là chỉ dấu, không phải chứng minh: cache, khởi động chương trình, nhập xuất và phân phối dữ liệu có thể che khuất xu hướng trên các mẫu nhỏ.

Khi đo bộ nhớ, phân biệt dung lượng cấu trúc tự tính với bộ nhớ đỉnh do công cụ hoặc máy chấm báo. Runtime, stack, bộ cấp phát và công cụ kiểm tra lỗi cũng dùng bộ nhớ. Không so trực tiếp số đo từ bản bật công cụ kiểm tra với bản nộp thông thường rồi kết luận thuật toán tăng bộ nhớ.

### Bước 6: Đọc kết quả chấm và cập nhật giả thuyết

- TLE hết nhưng WA xuất hiện: kiểm tra bất biến vừa thay đổi.
- MLE hết nhưng TLE còn: đã xử lý một giới hạn, chưa xử lý giới hạn còn lại.
- Chạy nhanh trên mẫu nhưng TLE ở giới hạn lớn: xem lại bậc tăng trưởng và tổng số test.
- Qua hệ thống chấm: ghi lại ý tưởng tối ưu và lý do đúng để áp dụng có điều kiện ở bài sau.

Giữ một bảng ngắn, không cần ghi nhật ký dài:

| Phiên bản | Giả thuyết | Thay đổi | Đối chiếu đáp án | Kết quả tài nguyên |
|---|---|---|---|---|
| A0 | Duyệt quá nhiều đoạn | Chưa đổi | Đúng trên ca nhỏ | O(n²) |
| A1 | Tận dụng phần tử không âm | Hai con trỏ | So với A0 ở dữ liệu nhỏ | O(n), lưu mảng O(n) |
| B0 | Giữ quá nhiều lớp DP | Chưa đổi | Đúng trên ca nhỏ | Bảng khoảng 306,7 MiB |
| B1 | Chỉ cần trạng thái lớp trước | Một mảng, duyệt giảm | So với vét cạn | DP khoảng 1,53 MiB |

Các con số bộ nhớ ở đây là tính từ dữ liệu mảng, không phải kết quả đo một lần chạy thực tế.

## 7. Bài tập tự kiểm tra

Hãy trả lời trước, sau đó mới mở phần tự đối chiếu.

1. Một lời giải tính tổng đoạn bằng vòng lặp bên trong, rồi duyệt mọi cặp đầu mút. Thay bằng tổng tiền tố có thể giảm bậc nào? Vì sao vẫn chưa đủ cho n = 200 000?
2. Một hàm O(n log n) chỉ chiếm 5% thời gian. Dù làm hàm ấy nhanh vô hạn, toàn chương trình nhanh tối đa khoảng bao nhiêu lần?
3. DP có 100 000 000 ô 64 bit. Dữ liệu ô đã cần bao nhiêu byte? Có thể gọi là phù hợp giới hạn 256 MiB không?
4. Vì sao vòng while lồng trong for của hai con trỏ không tạo O(n²)?
5. Đề ba lô chuyển thành lấy mỗi món tùy ý nhiều lần. Thứ tự duyệt sức chứa nên thay đổi thế nào?
6. Một tối ưu giảm bộ nhớ từ O(nW) xuống O(W). Có thể khẳng định nó sẽ hết TLE không?
7. Vì sao thử với toàn số nhỏ không đủ để xác nhận kiểu số đúng?

### Tự đối chiếu

1. Từ O(n³) xuống O(n²) nếu cách cũ tính lại tổng mỗi đoạn trong O(n). Số đoạn vẫn khoảng 20 tỷ ở giới hạn lớn nhất, cần giảm số lần xét đoạn.
2. Tối đa 1/0,95 ≈ 1,053 lần. Tập trung vào phần 95% còn lại có triển vọng hơn.
3. 800 000 000 byte, khoảng 762,9 MiB, chưa kể phần khác. Không phù hợp 256 MiB.
4. Mỗi con trỏ chỉ tiến tối đa n lần trong toàn bộ thuật toán. Đếm tổng số lần tiến, không nhân máy móc số vòng lặp theo cách chúng được viết lồng nhau.
5. Với trọng lượng dương và DP giá trị tối đa theo sức chứa, duyệt c tăng để nguồn có thể đã dùng món hiện tại. Cần đổi cả cách giải thích trạng thái, không chỉ đảo vòng lặp theo thói quen.
6. Không. Thời gian có thể vẫn O(nW). Bộ nhớ giảm có thể giúp hiệu năng thực tế, nhưng không bảo đảm phù hợp giới hạn thời gian.
7. Tràn số có thể chỉ xảy ra khi tổng hoặc đáp án lớn, ngay cả khi từng phần tử nhỏ. Cần chứng minh cận của phép tính trung gian và kiểm tra ca sát cận.

## 8. Checklist trước khi nộp lại

- [ ] Tôi biết chính xác giới hạn nào đang bị vượt hoặc có nguy cơ bị vượt.
- [ ] Tôi đã tính tổng lượng việc cho tất cả test theo đúng ràng buộc.
- [ ] Tôi đã tính bộ nhớ đỉnh, gồm cả dữ liệu cùng tồn tại và bản sao.
- [ ] Thay đổi đánh vào phần chi phối, không chỉ phần dễ sửa.
- [ ] Tôi nêu được bất biến hoặc quan hệ phụ thuộc sau tối ưu.
- [ ] Tôi đã kiểm tra kiểu số, chỉ số biên và chiều duyệt.
- [ ] Tôi đã đối chiếu với lời giải chậm hoặc vét cạn trên dữ liệu nhỏ.
- [ ] Tôi không nhầm dung lượng tự tính với số đo thực tế.
- [ ] Tôi đánh giá cả thời gian lẫn bộ nhớ sau thay đổi.

**Điểm cần nhớ:** Tối ưu tốt là giảm đúng lượng việc hoặc dữ liệu không cần thiết, trong khi giữ được lập luận đúng đắn. Bắt đầu từ ràng buộc, khoanh vùng bằng chứng, rồi mới thay mã.
