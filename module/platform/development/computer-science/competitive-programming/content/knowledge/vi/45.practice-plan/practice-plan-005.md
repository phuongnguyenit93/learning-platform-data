# Đọc editorial rồi tự chứng minh và cài đặt lại lời giải

## Mục tiêu của buổi luyện

Editorial là bài giải thích lời giải của một bài toán. Đọc editorial không làm mất giá trị buổi luyện, nhưng đọc xong rồi chép lại mã thường chỉ tạo cảm giác hiểu. Mục tiêu trong lộ trình luyện tập lập trình thi đấu là biến một ý tưởng được gợi ý thành lời giải mà bạn có thể:

- Phát biểu lại bằng lời của mình, kèm điều kiện áp dụng.
- Chứng minh vì sao không bỏ sót đáp án và không chọn đáp án sai.
- Ước lượng thời gian, bộ nhớ theo ràng buộc đề.
- Cài đặt từ một tệp trống, tự tạo kiểm thử và giải thích kết quả chấm.
- Nhận ra ý tưởng khi gặp một bài mới có bề ngoài khác.

Bài này hướng dẫn một quy trình từ lúc mắc kẹt đến lúc tự giải lại. Một bài mẫu về đoạn con liên tiếp sẽ minh họa toàn bộ quy trình, bao gồm chứng minh, mã C++17 và kiểm thử đối chiếu.

## 1. Trước khi mở editorial: xác định mình đang thiếu gì

Đừng dùng thời gian suy nghĩ như một hình phạt, cũng đừng mở lời giải ngay khi chưa đọc kỹ đề. Trước khi xem gợi ý, hãy để lại một bản nháp ngắn:

1. **Bài toán thật sự yêu cầu gì?** Ghi rõ đầu vào, đầu ra, đối tượng cần tối ưu hoặc đếm.
2. **Ràng buộc cho phép làm gì?** Với kích thước lớn nhất, cách duyệt mọi khả năng có chạy được không?
3. **Cách chậm nhưng chắc là gì?** Đây thường là điểm xuất phát cho tối ưu và là bộ đối chiếu khi kiểm thử.
4. **Đã thử ý tưởng nào?** Nêu lý do ý tưởng thất bại, tốt nhất bằng một phản ví dụ.
5. **Mắc ở đâu?** Chưa có hướng, chưa chứng minh được, hay có thuật toán nhưng cài đặt sai?

Ví dụ, “em không làm được” chưa giúp chọn phần cần đọc. “Em có cách xét mọi đoạn trong thời gian bậc hai, nhưng chưa biết bỏ bớt các đầu trái mà không mất đáp án” là một câu hỏi cụ thể.

Thời điểm mở editorial tùy mục tiêu và độ khó bài. Trong một buổi học, bạn có thể đặt trước một khoảng suy nghĩ, chẳng hạn 25–40 phút. Khi hết khoảng đó, đánh giá xem mình còn đang tạo ra giả thuyết mới hay chỉ lặp lại cùng một thử nghiệm. Đây là mốc quản lý buổi học, không phải quy tắc bắt buộc cho mọi người.

Nếu đang thi, tuân thủ quy định của cuộc thi về tài liệu và trợ giúp. Quy trình trong bài này dành cho luyện tập hoặc upsolve sau cuộc thi.

## 2. Đọc theo tầng, dừng ngay khi đã có việc để tự làm

Không nhất thiết đọc từ đầu đến cuối. Chọn tầng nhỏ nhất đủ tháo nút thắt:

| Tầng | Phần nên đọc | Việc tự làm ngay sau đó |
|---|---|---|
| 1 | Tên kỹ thuật hoặc quan sát chính | Tự dựng thuật toán và tìm điều kiện áp dụng |
| 2 | Ý tưởng chuyển trạng thái, quy tắc chọn hoặc bất biến | Tự chứng minh và tính độ phức tạp |
| 3 | Lập luận đúng đắn hoặc mã giả | Đóng tài liệu, dựng lại các bước |
| 4 | Chi tiết cài đặt | Xác định chính xác chi tiết mình chưa biết, rồi tự viết lại |

Sau mỗi tầng, đóng hoặc cuộn khỏi phần vừa đọc và thử trả lời:

> “Với gợi ý này, bước tiếp theo mà mình có thể tự làm là gì?”

Nếu đã có một hướng để thử, hãy quay lại giải. Nếu chưa có, đọc thêm đúng phần đang thiếu. Với một cấu trúc dữ liệu hoàn toàn mới, có thể cần học nó riêng trước khi quay lại bài; cố đoán mã không thay thế được kiến thức nền.

Nếu phải đọc cả mã nguồn, vẫn có thể học tốt: không vừa nhìn vừa gõ lại. Hãy diễn giải vai trò từng biến, đóng mã mẫu rồi viết từ đầu. Ghi nhận trung thực đây là bài “đã giải có trợ giúp”, thay vì gộp với bài tự giải hoàn toàn.

## 3. Biến editorial thành một bản thiết kế có thể kiểm tra

Trước khi viết mã, tạo một “phiếu tái dựng” gồm năm phần.

### 3.1. Điều kiện áp dụng

Liệt kê giả thiết mà lời giải sử dụng. Đừng chỉ ghi “dùng hai con trỏ” hoặc “dùng tham lam”.

Ví dụ:

- Các phần tử có không âm không?
- Trọng số có âm không?
- Quan hệ cần dùng có đơn điệu không?
- Có cho phép chọn rỗng, lặp phần tử hoặc thay đổi thứ tự không?

Một kỹ thuật có thể đúng trong bài này nhưng sai ngay khi bỏ một giả thiết.

### 3.2. Ý nghĩa của trạng thái

Mỗi biến hoặc cấu trúc dữ liệu phải có một câu mô tả chính xác. Nếu có mảng quy hoạch động, xác định cả tập phương án mà một ô đại diện. Nếu có cửa sổ, xác định nó gồm những chỉ số nào và tổng đang tính đoạn nào.

### 3.3. Quy tắc cập nhật

Nêu lúc nào thêm, xóa hoặc chuyển trạng thái; tại sao quyết định đó an toàn. Phân biệt thao tác để duy trì tính hợp lệ với thao tác để tối ưu đáp án.

### 3.4. Lập luận đúng đắn

Một khung hữu ích là:

- Trước vòng lặp, điều gì đúng?
- Sau một bước cập nhật, điều gì tiếp tục đúng?
- Tại sao các phương án bỏ qua không thể làm đáp án tốt hơn?
- Khi kết thúc, điều gì đảm bảo đã xét đủ?

Không cần dùng ngôn ngữ hình thức quá mức. Cần có lý do cho bước “hiển nhiên” mà bạn dễ nhầm nhất.

### 3.5. Chi phí và giới hạn số

Đếm tổng số lần một thao tác có thể xảy ra, không chỉ nhìn số vòng lặp lồng nhau. Ghi bộ nhớ theo dữ liệu thực sự lưu. Tính giá trị trung gian lớn nhất để chọn kiểu số; đáp án nhỏ không đảm bảo các phép cộng trung gian cũng nhỏ.

## 4. Bài mẫu: đoạn liên tiếp dài nhất có tổng không vượt quá K

### 4.1. Đề bài tự luyện

Cho mảng `a` gồm `n` số nguyên **không âm** và số nguyên `K` không âm. Tìm độ dài lớn nhất của một đoạn liên tiếp không rỗng có tổng không vượt quá `K`. Nếu không có đoạn như vậy, in `0`.

**Ràng buộc:**

- `1 ≤ n ≤ 200000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ K ≤ 10^14`.
- Giới hạn giả định của bài luyện: 2 giây, 256 MiB.

**Định dạng đầu vào:**

- Dòng đầu gồm `n K`.
- Dòng tiếp theo gồm `n` phần tử của mảng.

**Đầu ra:** Một số nguyên là độ dài lớn nhất.

Ví dụ:

```text
Input
7 5
2 1 3 1 1 1 2

Output
4
```

Đoạn gồm bốn phần tử cuối `[1, 1, 1, 2]` có tổng bằng `5`. Các đoạn dài năm lần lượt có tổng `8`, `7`, `8`, nên không có đoạn dài năm hợp lệ. Vì phần tử không âm, một đoạn dài hơn hợp lệ sẽ chứa một đoạn dài năm hợp lệ; do đó đáp án là `4`.

**Trước khi đọc tiếp**, hãy thử:

1. Nêu cách duyệt mọi đoạn và chi phí của nó.
2. Xác định điều kiện nào cho phép loại một đầu trái mà không cần quay lại.
3. Dự đoán đáp án khi `K = 0` và mảng có nhiều số `0`.

### 4.2. Gợi ý editorial cần đọc

> Duyệt đầu phải từ trái sang phải. Duy trì một cửa sổ có tổng không vượt quá K bằng cách tăng đầu trái khi tổng quá lớn. Tính không âm giúp đầu trái không cần lùi lại.

Chỉ gợi ý này chưa phải một lời giải hoàn chỉnh. Ta còn phải trả lời: vì sao đầu trái không cần lùi, vì sao cửa sổ còn lại là dài nhất cho đầu phải hiện tại, và tổng số lần thu hẹp là bao nhiêu?

### 4.3. Tái dựng thuật toán

Dùng chỉ số từ `0` đến `n - 1`:

- `l` là đầu trái của cửa sổ hiện tại.
- `r` là đầu phải đang được xét.
- `sum` là tổng của `a[l..r]`.
- Nếu `l = r + 1`, cửa sổ rỗng có tổng `0` và độ dài `0`.
- `best` là độ dài tốt nhất đã ghi nhận.

Với mỗi `r`:

1. Cộng `a[r]` vào `sum`.
2. Khi `sum > K`, trừ `a[l]` rồi tăng `l`.
3. Cập nhật `best = max(best, r - l + 1)`.

Không cần giảm `l` sau khi đã tăng nó. Đây là quyết định quan trọng phải chứng minh, không phải quy tắc được phép dùng chỉ vì editorial gọi tên kỹ thuật.

### 4.4. Chạy tay để kiểm tra ý nghĩa biến

Các giá trị trong bảng được ghi **sau khi thu hẹp xong** tại mỗi `r`:

| r | a[r] | l | sum của cửa sổ | Độ dài | best |
|---|---:|---:|---:|---:|---:|
| 0 | 2 | 0 | 2 | 1 | 1 |
| 1 | 1 | 0 | 3 | 2 | 2 |
| 2 | 3 | 1 | 4 | 2 | 2 |
| 3 | 1 | 1 | 5 | 3 | 3 |
| 4 | 1 | 2 | 5 | 3 | 3 |
| 5 | 1 | 3 | 3 | 3 | 3 |
| 6 | 2 | 3 | 5 | 4 | 4 |

Ở `r = 5`, tổng trước thu hẹp là `6`; bỏ `a[2] = 3` để còn tổng `3`. Thu hẹp không nhất thiết làm tổng về sát `K`, chỉ cần làm cửa sổ hợp lệ.

### 4.5. Tự chứng minh: đầu trái nhỏ nhất còn hợp lệ

Sau mỗi lần xử lý `r`, ta duy trì:

1. `sum` đúng bằng tổng cửa sổ `a[l..r]`, hoặc bằng `0` khi rỗng.
2. Cửa sổ hiện tại có tổng không vượt quá `K`.
3. Mọi đầu trái `s < l` đều tạo đoạn `a[s..r]` có tổng lớn hơn `K`.

**Khởi tạo.** Trước khi xét phần tử đầu, cửa sổ rỗng có tổng `0 ≤ K`, chưa loại đầu trái nào. Khi xét phần tử đầu, quy trình cập nhật dưới đây tạo ra các tính chất tương ứng.

**Duy trì.** Khi thêm `a[r]`, ta cập nhật đúng tổng. Những đầu trái đã bị loại ở bước trước vẫn không thể hợp lệ: tổng của chúng trước đó đã lớn hơn `K`, và thêm một phần tử không âm không thể làm tổng giảm.

Nếu cửa sổ hiện tại có tổng lớn hơn `K`, đầu trái hiện tại không thể là đáp án hợp lệ cho `r`, nên có thể loại nó. Mỗi lần trừ `a[l]` rồi tăng `l` vẫn giữ đúng ý nghĩa của `sum`. Vòng lặp dừng khi tổng không vượt quá `K`. Nó luôn dừng, vì trường hợp cuối cùng là cửa sổ rỗng có tổng `0`, trong khi `K ≥ 0`.

Mọi đầu trái bị loại trong vòng lặp đều đã được kiểm tra là không hợp lệ cho `r`. Kết hợp với các đầu trái bị loại từ trước, ta có tính chất thứ ba.

**Tối ưu cho một đầu phải.** Nếu cửa sổ không rỗng, `l` là đầu trái nhỏ nhất hợp lệ. Đầu trái nhỏ hơn đều sai điều kiện, đầu trái lớn hơn tạo đoạn ngắn hơn. Vì thế `r - l + 1` là độ dài tốt nhất của đoạn kết thúc tại `r`. Nếu cửa sổ rỗng, không có đoạn không rỗng hợp lệ kết thúc tại đó.

**Kết luận.** Mọi đoạn không rỗng đều có một đầu phải. Lấy độ dài tốt nhất trên tất cả đầu phải thu được đáp án toàn cục; nếu không có đoạn hợp lệ, `best` giữ giá trị `0`.

### 4.6. Tự tính độ phức tạp

- `r` tiến đúng `n` lần.
- `l` chỉ tăng, tối đa `n` lần trong **toàn bộ** thuật toán.
- Tổng số lần thêm và bỏ phần tử là `O(n)`, dù có một vòng `while` nằm trong vòng `for`.

Nếu lưu cả mảng, bộ nhớ là `O(n)`; các biến ngoài mảng dùng `O(1)`. Với `n = 200000`, mảng số nguyên 64 bit có khoảng 1,6 triệu byte dữ liệu, chưa kể phần phụ nhỏ của cấu trúc lưu trữ.

Tổng toàn mảng có thể đạt `200000 × 10^9 = 2 × 10^14`, vượt số nguyên có dấu 32 bit. Vì vậy `K`, `sum` và các phần tử trong mã dưới đây dùng `long long`. Độ dài và chỉ số vừa trong `int`.

Phân tích này cho thấy lời giải phù hợp về bậc tăng trưởng và bộ nhớ với giới hạn giả định; thời gian chạy cụ thể vẫn phụ thuộc môi trường chấm.

### 4.7. Cài đặt lại từ tệp trống

Chỉ xem mã sau khi đã thử viết bằng bản thiết kế của mình. Không cần trùng tên biến hoặc cách trình bày với lời giải mẫu.

```cpp
#include <bits/stdc++.h>
using namespace std;

int longestSegment(const vector<long long>& a, long long k) {
    int n = static_cast<int>(a.size());
    int l = 0;
    int best = 0;
    long long sum = 0;

    for (int r = 0; r < n; ++r) {
        sum += a[r];

        while (sum > k) {
            sum -= a[l];
            ++l;
        }

        best = max(best, r - l + 1);
    }

    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long k;
    cin >> n >> k;

    vector<long long> a(n);
    for (long long& x : a) {
        cin >> x;
    }

    cout << longestSegment(a, k) << '\n';
    return 0;
}
```

Các chi tiết gắn trực tiếp với chứng minh:

- Dùng `while`, không dùng `if`: một phần tử mới có thể buộc bỏ nhiều đầu trái.
- Chỉ thu hẹp khi `sum > k`: tổng bằng `k` vẫn hợp lệ.
- Bỏ phần tử trước khi tăng `l`, để trừ đúng đầu trái cũ.
- Ghi nhận đáp án sau khi cửa sổ đã hợp lệ.
- Không trả về `best + 1`: độ dài đã được tính bằng `r - l + 1`.
- Không có nguy cơ đọc quá mảng trong vòng `while` với dữ kiện của đề: sau khi bỏ hết phần tử, tổng là `0 ≤ k` nên vòng lặp dừng. Nếu cho phép `k < 0`, phải thiết kế lại điều kiện; không được mặc nhiên tái sử dụng mã này.

### 4.8. Một phản ví dụ cho việc học thuộc kỹ thuật

Nếu bỏ giả thiết không âm, xét:

```text
n = 2, K = 2
a = [4, -3]
```

Đáp án đúng là `2`, vì cả đoạn có tổng `1`. Thuật toán trên loại phần tử `4` ngay ở bước đầu. Đến khi gặp `-3`, nó không quay lại và chỉ tìm được độ dài `1`.

Mệnh đề hỏng là: “đầu trái không hợp lệ ở bước trước sẽ tiếp tục không hợp lệ khi kéo dài sang phải”. Cộng số âm có thể làm tổng giảm. Đây là điều cần lưu trong ghi chú, thay vì chỉ ghi “bài này dùng sliding window”.

## 5. Kiểm thử để tìm lỗi, không chỉ để thấy kết quả đẹp

### 5.1. Tự tạo các nhóm ca

Với bài mẫu, hãy tự tính đáp án trước khi chạy chương trình:

| Mảng | K | Đáp án | Điều được kiểm tra |
|---|---:|---:|---|
| [0] | 0 | 1 | Một phần tử và tổng bằng ngưỡng |
| [7] | 3 | 0 | Không có đoạn không rỗng hợp lệ |
| [0, 0, 0, 0] | 0 | 4 | Nhiều số 0, không thu hẹp khi bằng K |
| [1, 2, 3] | 6 | 3 | Toàn mảng là đáp án |
| [1, 1, 10] | 2 | 2 | Một bước cần thu hẹp nhiều lần |
| [2, 2, 2] | 3 | 1 | Các phần tử bằng nhau |
| [0, 2, 0, 0] | 0 | 2 | Phải vượt qua phần tử quá lớn |
| [1000000000, 1000000000, 1000000000] | 3000000000 | 3 | K và tổng vượt 32 bit |

Ca `[1, 1, 10]` đặc biệt hữu ích để bắt lỗi thay `while` bằng `if`. Sau khi thêm `10`, bỏ một phần tử vẫn chưa làm cửa sổ hợp lệ.

Tách hai việc:

- **Ca nhỏ có đáp án chắc chắn** để kiểm tra tính đúng.
- **Ca lớn sát giới hạn** để quan sát thời gian, bộ nhớ và kiểu số.

Chạy nhanh trên ca lớn không chứng minh thuật toán đúng; vượt hàng nghìn ca nhỏ cũng không thay thế chứng minh.

### 5.2. So với lời giải vét cạn độc lập

Với mảng nhỏ, xét mọi đầu trái và đầu phải bằng hai vòng lặp. Giữ tổng khi mở rộng đầu phải để cách chậm có thời gian `O(n^2)`. Cách này đủ đơn giản để dùng làm bộ đối chiếu.

Để tự động kiểm tra mã trên, giữ phần khai báo thư viện và hàm `longestSegment`, rồi **thay hàm `main` nộp bài** bằng đoạn dưới đây trong bản kiểm thử cục bộ. Không giữ hai hàm `main` cùng lúc.

```cpp
int brute(const vector<long long>& a, long long k) {
    int best = 0;
    int n = static_cast<int>(a.size());

    for (int l = 0; l < n; ++l) {
        long long sum = 0;
        for (int r = l; r < n; ++r) {
            sum += a[r];
            if (sum <= k) {
                best = max(best, r - l + 1);
            }
        }
    }

    return best;
}

int main() {
    mt19937 rng(20240517);  // Seed cố định để tái hiện lần chạy.
    uniform_int_distribution<int> sizeDist(1, 12);
    uniform_int_distribution<int> valueDist(0, 8);
    uniform_int_distribution<int> limitDist(0, 40);

    for (int tc = 1; tc <= 10000; ++tc) {
        int n = sizeDist(rng);
        long long k = limitDist(rng);
        vector<long long> a(n);

        for (long long& x : a) {
            x = valueDist(rng);
        }

        int fast = longestSegment(a, k);
        int slow = brute(a, k);

        if (fast != slow) {
            cerr << "Mismatch at test " << tc << '\n';
            cerr << n << ' ' << k << '\n';
            for (long long x : a) {
                cerr << x << ' ';
            }
            cerr << "\nfast=" << fast << ", slow=" << slow << '\n';
            return 1;
        }
    }

    cerr << "All generated tests matched\n";
    return 0;
}
```

Bộ sinh này chỉ tạo dữ kiện hợp lệ của bài gốc. Nó không kiểm tra ngưỡng 64 bit, nên vẫn phải chạy riêng các ca giá trị lớn. Thông báo cuối chỉ có nghĩa hai lời giải khớp trên bộ ca vừa sinh, không có nghĩa đã chứng minh đúng trên mọi đầu vào.

Nếu phát hiện sai khác:

1. Lưu nguyên đầu vào gây lỗi và hai kết quả.
2. Xác minh lại đáp án của cách vét cạn bằng tay.
3. Thử bỏ bớt phần tử hoặc giảm giá trị, nhưng chỉ giữ thay đổi nếu lỗi vẫn còn.
4. Chạy tay từng bước để tìm tính chất bị vi phạm.
5. Sửa nguyên nhân, rồi chạy lại cả phản ví dụ và bộ ca cũ.

Không sửa điều kiện ngẫu nhiên cho tới khi chương trình “qua test”. Mỗi sửa đổi cần gắn với một lý do trong thuật toán hoặc chứng minh.

## 6. Đọc kết quả chấm như dữ kiện chẩn đoán

Khi nộp lại mã do mình viết, phân loại vấn đề trước khi mở lại editorial:

| Kết quả | Việc kiểm tra trước |
|---|---|
| Compilation Error | Cú pháp, chuẩn ngôn ngữ, tên biến, hàm main trùng, phần mã kiểm thử còn sót |
| Wrong Answer | Hiểu sai đề, điều kiện bằng ngưỡng, ca rỗng, tràn số, chỉ số và phản ví dụ nhỏ |
| Runtime Error | Truy cập ngoài mảng, vòng lặp không dừng, dữ liệu chưa khởi tạo |
| Time Limit Exceeded | Độ phức tạp thật, thao tác bị lặp nhiều lần, nhập xuất, cài đặt khác bản thiết kế |
| Memory Limit Exceeded | Kích thước vùng nhớ, bản sao dữ liệu, lưu trữ không cần thiết |
| Accepted | Đã qua bộ kiểm tra của hệ thống; tiếp tục kiểm tra khả năng giải thích và tự tái dựng |

Các tên kết quả có thể khác giữa hệ thống chấm. Nếu hệ thống chỉ báo một verdict mà không cho đầu vào lỗi, đừng đoán rằng mình biết ca ẩn nào thất bại. Hãy dùng các nhóm ca và bộ đối chiếu để tạo bằng chứng riêng.

AC là một mốc kiểm tra kỹ thuật quan trọng. Nó chưa tự trả lời được: “Mình hiểu vì sao đúng chưa?” và “Tuần sau mình có tự viết được không?”.

## 7. Đóng editorial và tự giải lại

Ngay sau khi có lời giải đúng, hãy làm một lượt ngắn không nhìn tài liệu:

- Vẽ hoặc diễn giải trạng thái bằng lời.
- Viết lại chứng minh cho bước loại bỏ phương án.
- Tính lại độ phức tạp và giá trị số lớn nhất.
- Chỉ ra một thay đổi giả thiết khiến thuật toán sai.

Sau đó lên lịch tự giải lại. Ví dụ dưới đây là một khung để điều chỉnh, không phải yêu cầu phải chờ đúng số ngày:

| Lần ôn | Việc làm không xem lời giải | Điều quyết định bước tiếp theo |
|---|---|---|
| Cuối buổi | Viết phiếu tái dựng và một phản ví dụ | Còn lỗ hổng thì chỉ đọc lại phần liên quan |
| Sau 1–3 ngày | Từ đề bài, viết thuật toán, chứng minh rồi cài đặt lại | Nếu phải nhìn mã, ghi rõ chỗ cần trợ giúp |
| Khoảng một tuần | Giải một bài gần chủ đề nhưng khác bối cảnh | Kiểm tra mình nhận ra điều kiện, không chỉ nhớ câu chuyện |

Nếu chỉ nhớ hình dạng mã, thử đổi tên biến, đổi cách trình bày đề, hoặc yêu cầu giải thích trước khi được gõ mã. Không cần cố quên hoàn toàn bài cũ; mục tiêu là truy xuất lập luận thay vì nhận diện một đoạn mã quen.

Với bài mẫu, một biến thể nhẹ là: “Chọn nhiều tác vụ liên tiếp nhất sao cho tổng thời lượng không vượt ngân sách thời gian”, với mọi thời lượng không âm. Một biến thể đổi bản chất là cho phép các giá trị âm. Trước khi viết mã cho biến thể, kiểm tra lại giả thiết chứ không mặc nhiên dùng cùng kỹ thuật.

## 8. Ghi nhật ký ngắn nhưng hữu ích

Một bản ghi tốt giúp bạn chọn bài ôn và tránh lặp lại lỗi. Không cần chép lại toàn bộ editorial.

```text
Bài: Đoạn liên tiếp dài nhất có tổng không vượt K
Trợ giúp đã dùng: Đọc gợi ý hai con trỏ; tự viết phần chứng minh và mã.
Nút thắt ban đầu: Chưa hiểu vì sao đầu trái không cần lùi.
Quan sát quyết định: Thêm phần tử không âm không cứu được đầu trái đã sai.
Bất biến: Cửa sổ hợp lệ, mọi đầu trái nhỏ hơn l đều không hợp lệ.
Chi phí: O(n) thời gian vì mỗi con trỏ tăng tối đa n lần; O(n) lưu mảng.
Lỗi cá nhân: Đã dùng int cho K.
Ca bắt lỗi: [10^9, 10^9, 10^9], K = 3 × 10^9, đáp án 3.
Giới hạn áp dụng: Không dùng nguyên trạng khi có số âm.
Lần tự giải lại: Chưa làm.
```

Ghi tiến độ theo bằng chứng cụ thể:

- **Đã đọc:** Biết hướng nhưng chưa tự dựng lại.
- **Đã tái dựng:** Tự giải thích và cài đặt được khi vừa học.
- **Đã tự giải lại:** Làm được sau một khoảng giãn cách, không nhìn lời giải.
- **Đã chuyển giao:** Nhận ra và dùng đúng ý tưởng trong bài mới.

Đếm số bài ở từng mức thường có ích hơn gộp mọi bài từng AC thành một con số.

## 9. Những thói quen làm giảm giá trị của editorial

**Đọc quá sâu trước khi tự thử.** Bạn mất cơ hội tự nối các bước. Đọc từng tầng và dừng khi đã có một giả thuyết để kiểm tra.

**Chép mã rồi đổi tên biến.** Đây không phải cài đặt lại. Bắt đầu từ tệp trống, dựa vào định nghĩa trạng thái và các bước mình đã viết.

**Coi tên kỹ thuật là lời chứng minh.** “Dùng hai con trỏ nên đúng” không giải thích vì sao bỏ đầu trái an toàn. Hãy nói rõ tính chất đơn điệu và phản ví dụ khi nó không còn.

**Chỉ chạy sample.** Sample minh họa định dạng và một số hành vi, không bao phủ hết lỗi biên. Tự tạo ca cho từng nhánh điều kiện và kiểu số.

**Học tất cả chi tiết như nhau.** Tách phần mới về thuật toán khỏi lỗi cài đặt cá nhân. Nếu chỉ vướng cách đọc số 64 bit, không cần đọc lại toàn bộ chứng minh.

**Không quay lại bài cũ.** Cảm giác quen khi đọc lại khác với khả năng tự giải. Hãy kiểm tra bằng một lần tái dựng sau đó và một bài có bối cảnh khác.

## 10. Checklist kết thúc một buổi upsolve

Một bài đã được học đủ cho buổi hiện tại khi bạn có thể đánh dấu:

- [ ] Tôi phát biểu đúng đề, bao gồm trường hợp không có đáp án.
- [ ] Tôi ghi rõ phần editorial đã xem.
- [ ] Tôi nêu được quan sát chính và giả thiết làm nó đúng.
- [ ] Tôi tự giải thích được vì sao các phương án bị bỏ không cần xét lại.
- [ ] Tôi tính được thời gian, bộ nhớ và kiểu số theo ràng buộc.
- [ ] Tôi đã cài đặt từ bản thiết kế của mình, không nhìn chép mã.
- [ ] Tôi có ca biên và ít nhất một cách kiểm tra độc lập.
- [ ] Tôi phân biệt được kết quả kiểm thử, verdict và chứng minh.
- [ ] Tôi đã chọn thời điểm hoặc điều kiện để tự giải lại.

Điểm kết thúc không phải “đã đọc hết editorial”, mà là “đã biến gợi ý thành lập luận và chương trình của mình, đồng thời biết nó dùng được trong điều kiện nào”.
