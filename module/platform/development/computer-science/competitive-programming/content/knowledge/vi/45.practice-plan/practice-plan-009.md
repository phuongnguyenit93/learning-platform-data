# Ôn lại bài cũ và kiểm tra khả năng vận dụng sang bài mới

Giải lại một bài đã từng được chấp nhận không tự động chứng minh rằng bạn đã nắm được kỹ thuật. Bạn có thể nhớ vị trí vòng lặp hoặc một đoạn mã mà không biết vì sao lời giải đúng. Trong lập trình thi đấu, điều cần giữ lại là khả năng đọc ràng buộc, nhận ra cấu trúc toán học, chọn thuật toán đủ nhanh và tự kiểm tra một cách độc lập.

Bài này hướng dẫn một vòng ôn có đầu ra đo được: **khôi phục lời giải bài cũ từ trí nhớ, giải thích điều kiện áp dụng, rồi xử lý một biến thể chưa xem lời giải**. Ví dụ xuyên suốt dùng tổng tiền tố, nhưng quy trình cũng áp dụng cho đồ thị, tham lam, quy hoạch động và cấu trúc dữ liệu.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn cần làm được bốn việc:

- Phân biệt cảm giác quen đề với khả năng tự giải.
- Tổ chức một lượt ôn không nhìn mã cũ và ghi lại mức trợ giúp đã dùng.
- Tách phần bất biến của lời giải khỏi chi tiết chỉ đúng với đề gốc.
- Đánh giá việc vận dụng bằng lập luận, độ phức tạp, ca kiểm thử và kết quả chấm, không chỉ bằng số bài đã nộp.

Bạn nên biết mảng, vòng lặp, chỉ số bắt đầu từ 1, kiểu số nguyên 64 bit và ký hiệu độ phức tạp như `O(n)`, `O(n log n)`. Phần ví dụ sẽ nhắc lại tổng tiền tố và cách đếm tần suất nên không yêu cầu bạn đã thuộc một mẫu mã.

## 2. Ba mức kết quả thường bị nhầm lẫn

| Mức | Bạn thực sự làm được gì? | Bằng chứng nên thu thập |
|---|---|---|
| Nhận ra | Đọc lời giải thấy hợp lý; nhìn đề nhớ tên thuật toán | Chỉ là tín hiệu để bắt đầu ôn, chưa đủ kết luận |
| Tái tạo | Không mở tài liệu mà tự lập luận, viết lại và kiểm thử bài cũ | Bản giải thích, mã mới, thời gian, lỗi phát hiện |
| Vận dụng | Tự giải bài đổi yêu cầu hoặc điều kiện; biết khi nào kỹ thuật cũ không còn phù hợp | Lời giải biến thể, điều kiện áp dụng, phản ví dụ |

Một bài cũ có thể được giải lại rất nhanh vì bạn nhớ đáp án. Đó không phải điều xấu, nhưng phải bổ sung một phép thử khác: đổi mục tiêu, đổi dữ liệu hoặc bỏ nhãn chủ đề. Nếu bạn chỉ giải được khi đã biết trước “đây là bài tổng tiền tố”, khả năng nhận diện trong đề thi hỗn hợp vẫn chưa được kiểm tra.

**Đơn vị tiến bộ là năng lực được chứng minh, không phải một lần AC.** AC là kết quả hệ thống chấm chấp nhận lời giải ở lần nộp đó; nó không nói bạn dùng bao nhiêu gợi ý hay có giải được biến thể hay không.

## 3. Chuẩn bị một lượt ôn có kiểm soát

### 3.1. Chọn bài cũ theo mục tiêu

Không cần ôn mọi bài với tần suất như nhau. Chọn một bài có ít nhất một lý do cụ thể:

- Bạn từng sai vì hiểu nhầm điều kiện hoặc thiếu chứng minh.
- Bạn từng đọc lời giải rồi cài đặt ngay.
- Bạn thường quên bước khởi tạo, thứ tự cập nhật hay kiểu dữ liệu.
- Kỹ thuật của bài xuất hiện trong mục tiêu luyện tập hiện tại.
- Bạn đã không gặp kỹ thuật đó một thời gian và muốn đo khả năng gọi lại.

Tránh chọn liên tiếp nhiều bài giống hệt nhau rồi kết luận rằng mình đã vận dụng tốt. Khi tất cả bài đều cùng nhãn, việc chọn thuật toán đã được người lập danh sách làm hộ.

### 3.2. Tách đề khỏi tài liệu đối chiếu

Trước khi bắt đầu, chỉ giữ đề bài, giới hạn và mẫu vào/ra. Đóng:

- Mã đã được chấp nhận.
- Lời giải mẫu và ghi chú chứa thuật toán.
- Danh sách thẻ chủ đề, nếu mục tiêu là kiểm tra khả năng nhận diện.
- Kết quả thử trước đây có thể làm lộ lỗi hoặc đáp án.

Chọn một giới hạn thời gian phù hợp. Với bài vừa sức, bạn có thể dành khoảng 25–35 phút cho bài cũ và 30–45 phút cho biến thể; đây là mốc tổ chức buổi học, không phải chuẩn bắt buộc cho mọi trình độ. Nếu chỉ có 30 phút, tách thành hai buổi và giữ lại mốc thời gian, mức trợ giúp của từng buổi.

### 3.3. Viết dự đoán trước khi chạy mã

Dành vài dòng cho:

1. Ràng buộc nào loại các thuật toán quá chậm?
2. Trạng thái hoặc đại lượng nào cần lưu?
3. Vì sao bước chuyển hoặc quy tắc cập nhật đúng?
4. Ca kiểm thử nào dễ làm lời giải sai?
5. Độ phức tạp thời gian và bộ nhớ dự kiến là gì?

Viết trước giúp bạn phân biệt “đã nghĩ đúng” với “chạy thử rồi tình cờ sửa đúng”. Không cần một bài chứng minh dài, nhưng lập luận phải đủ để một người khác kiểm tra.

## 4. Quy trình ôn bài cũ: gọi lại, kiểm chứng, sửa nguyên nhân

### Bước A: Tự giải từ đầu

Bắt đầu tính giờ khi đọc lại đề. Viết thuật toán và mã mới, không sao chép khung lời giải cũ. Nếu bạn nhớ một chi tiết, hãy giải thích vì sao cần nó thay vì cố tình quên đi.

Ví dụ, với truy vấn tổng đoạn, đừng chỉ viết `p[r] - p[l - 1]`. Hãy nói rõ `p[i]` biểu diễn điều gì và vì sao phần trước `l` bị triệt tiêu.

### Bước B: Dùng thang gợi ý nếu bị kẹt

Không nên nhìn toàn bộ lời giải ngay khi đứng hình. Đi từng mức và ghi mức cao nhất đã dùng:

| Mức trợ giúp | Nội dung được mở | Cách ghi kết quả |
|---|---|---|
| H0 | Không dùng gợi ý | Tự giải |
| H1 | Một câu hỏi định hướng, chưa nêu kỹ thuật | Có định hướng |
| H2 | Tên kỹ thuật hoặc đại lượng chính cần lưu | Có gợi ý thuật toán |
| H3 | Công thức, chứng minh hoặc mã mẫu | Học lại lời giải |

Một câu hỏi H1 có thể là: “Có thể biểu diễn đáp án bằng hai trạng thái ở hai đầu đoạn không?” Nếu đã mở tên kỹ thuật, không ghi lần đó là giải độc lập dù sau đó bạn tự viết được mã.

Mốc dừng nên do bạn đặt trước. Ví dụ: sau 12 phút chưa có hướng có thể thử H1; sau một lần thử nữa vẫn không tiến triển thì mở H2. Đích là có dữ liệu trung thực để học tiếp, không phải ngồi vô hạn hoặc che việc cần hỗ trợ.

### Bước C: Kiểm thử trước khi nộp

Tạo ca nhỏ và tự tính đáp án. Sau đó thử ca biên, dữ liệu có dấu, giá trị lớn hoặc trường hợp làm lộ lỗi từng gặp. Với bài khó kiểm bằng tay, có thể viết một lời giải vét cạn cho kích thước nhỏ rồi so sánh với lời giải tối ưu trên nhiều dữ liệu nhỏ.

Vét cạn chỉ là đối chứng thử nghiệm, không thay chứng minh đúng. Hai chương trình cũng có thể cùng hiểu sai đề; hãy giữ vài ca có đáp án tính tay.

### Bước D: Đọc kết quả chấm theo giả thuyết

- **WA (sai đáp án):** tìm ca phản ví dụ nhỏ; kiểm tra mô hình, chỉ số, thứ tự cập nhật và tràn số.
- **TLE (quá thời gian):** đếm số thao tác theo ràng buộc; tìm việc bị lặp lại hoặc thao tác đắt trong vòng lặp.
- **MLE (quá bộ nhớ):** kiểm tra kích thước bảng, số trạng thái và việc giữ dữ liệu không cần thiết.
- **RE (lỗi khi chạy):** kiểm tra truy cập ngoài mảng, ngăn xếp, chia cho 0 và các thao tác không hợp lệ.
- **AC:** tiếp tục giải thích điều kiện áp dụng và làm biến thể; không coi đây là điểm kết thúc của phép đo.

Không sửa đồng thời nhiều chỗ mà không biết lỗi nào đang được xử lý. Mỗi lần sửa nên đi kèm một giả thuyết và một ca thử phân biệt phiên bản đúng với phiên bản sai.

### Bước E: Chốt một ghi chú có thể dùng lại

Ghi ngắn theo mẫu:

> Dấu hiệu nhận diện → đại lượng cần lưu → lập luận đúng → giới hạn áp dụng → lỗi riêng của mình.

Không chép lại toàn bộ lời giải. Ghi chú tốt phải giúp bạn tự tái tạo lời giải ở lần sau, không phải thay thế việc tự suy nghĩ.

## 5. Ví dụ bài cũ: truy vấn tổng đoạn trên mảng tĩnh

### 5.1. Đề bài

Cho mảng số nguyên `a[1..n]` không thay đổi. Với mỗi truy vấn `(l, r)`, in tổng các phần tử từ `a[l]` đến `a[r]`, bao gồm hai đầu.

- `1 ≤ n, q ≤ 200000`.
- `|a[i]| ≤ 10^9`.
- Mỗi truy vấn thỏa `1 ≤ l ≤ r ≤ n`.

Với `a = [2, -1, 2, -2, 3]`:

- Truy vấn `(2, 4)` có đáp án `-1`.
- Truy vấn `(1, 5)` có đáp án `4`.

Nếu cộng lại từng đoạn, một truy vấn có thể tốn `O(n)`; toàn bộ có thể tới `O(nq)`. Với hai giới hạn cùng lớn, hướng này không phù hợp.

### 5.2. Điều cần tự khôi phục khi ôn

Định nghĩa:

```text
p[0] = 0
p[i] = a[1] + a[2] + ... + a[i]
p[i] = p[i - 1] + a[i]

sum(l, r) = p[r] - p[l - 1]
```

Hai tổng cùng chứa `a[1..l-1]`; phép trừ bỏ đúng phần đó và giữ `a[l..r]`. Tạo `p` mất `O(n)`, mỗi truy vấn mất `O(1)`, toàn bộ `O(n + q)`; mảng tiền tố dùng `O(n)` bộ nhớ.

Dùng số nguyên 64 bit cho `p` và đáp án: tổng tuyệt đối có thể đạt `200000 × 10^9 = 2 × 10^14`, vượt phạm vi số nguyên có dấu 32 bit.

Các câu hỏi đóng tài liệu cần trả lời:

- Vì sao có `p[0]`?
- Vì sao trừ `p[l-1]`, không phải `p[l]`?
- Công thức có còn đúng với phần tử âm không?
- Tại sao phải nhấn mạnh mảng không thay đổi?
- Nếu chỉ hỏi tổng toàn mảng một lần, có thật sự cần lưu mọi tiền tố không?

Câu cuối ngăn bạn dùng một cấu trúc chỉ vì vừa ôn nó: một lần cộng tuyến tính đã đủ cho một truy vấn tổng toàn mảng.

## 6. Phép thử vận dụng: không biết trước hai đầu đoạn

Đừng mở phần lời giải ngay. Đọc đề này như một bài mới và thử tự giải trong thời gian đã đặt.

### 6.1. Đề biến thể

Cho mảng `a[1..n]` và số nguyên `K`. Đếm số đoạn con **liên tiếp, không rỗng** có tổng bằng `K`. Hai đoạn khác nhau nếu khác ít nhất một đầu mút.

- `1 ≤ n ≤ 200000`.
- `|a[i]| ≤ 10^9`; phần tử có thể âm hoặc bằng 0.
- `|K| ≤ 10^14`.
- Mục tiêu thiết kế: tránh duyệt mọi cặp đầu mút; sử dụng bộ nhớ tuyến tính hoặc tốt hơn.

**Đầu vào:** dòng đầu gồm `n K`; dòng sau gồm `n` số nguyên.

**Đầu ra:** một số nguyên là số đoạn thỏa mãn.

Ví dụ:

```text
Input
5 3
2 -1 2 -2 3

Output
3
```

Ba đoạn là `[1,3]`, `[3,5]` và `[5,5]`.

### 6.2. Những câu hỏi cần trả lời trước khi xem đối chiếu

1. Công thức tổng đoạn của bài cũ còn dùng được ở phần nào?
2. Nếu xét một đầu phải cố định, đầu trái phải thỏa điều kiện gì?
3. Cần biết một giá trị đã xuất hiện hay cần biết nó xuất hiện bao nhiêu lần?
4. Có được dùng các trạng thái ở tương lai khi đang xét đầu phải hiện tại không?
5. Vì sao cách mở rộng rồi thu hẹp cửa sổ theo tổng không được áp dụng máy móc khi có số âm?
6. Đáp án lớn nhất có thể vượt số nguyên 32 bit không?

Viết một phương án và ít nhất hai ca kiểm thử trước khi đọc tiếp.

---

## 7. Tự đối chiếu: biến công thức thành phép đếm

### 7.1. Phần giữ nguyên và phần phải thay

Bài cũ cho trước `l, r`, nên dùng trực tiếp `p[r] - p[l-1]`. Bài mới không cho các đầu mút; tính nhanh tổng từng đoạn vẫn để lại `O(n²)` đoạn cần xét.

Đặt `i = l - 1`, `j = r`. Điều kiện trở thành:

```text
p[j] - p[i] = K
p[i] = p[j] - K
0 ≤ i < j ≤ n
```

Với mỗi `j`, chỉ cần biết có bao nhiêu tiền tố **ở trước j** bằng `p[j] - K`. Vì nhiều tiền tố có thể có cùng giá trị, một tập hợp chỉ ghi có/không là chưa đủ; cần bảng tần suất.

Đây là bước vận dụng quan trọng: bạn giữ lại phép biểu diễn tổng đoạn bằng hiệu hai tiền tố, nhưng đổi thao tác từ **trả lời một hiệu đã biết chỉ số** sang **đếm các trạng thái trước đó có giá trị phù hợp**.

### 7.2. Bất biến và thứ tự cập nhật

Trước khi xử lý phần tử thứ `j`, duy trì:

> `freq[x]` là số chỉ số `i` trong `[0, j-1]` có `p[i] = x`.

Khởi tạo `freq[0] = 1` để tính cả tiền tố rỗng `p[0]`, tương ứng các đoạn bắt đầu tại vị trí 1.

Ở mỗi phần tử:

```text
prefix += a[j]
answer += số lần prefix - K đã xuất hiện
freq[prefix] += 1
```

**Hỏi trước, thêm sau.** Nếu thêm `p[j]` trước khi hỏi, khi `K = 0` bạn có thể đếm cặp `i = j`, tức đoạn rỗng bị cấm.

Mỗi đoạn hợp lệ có đúng một đầu phải `j` và một tiền tố trái `i = l-1`. Khi xử lý `j`, bảng chứa đúng các `i < j`, nên đoạn đó được đếm một lần. Ngược lại, mỗi lượt tăng đáp án tương ứng một cặp tiền tố có hiệu `K`, do đó tạo một đoạn hợp lệ. Đây là lý do phép đếm không thiếu và không trùng.

### 7.3. Mô phỏng ví dụ

Ban đầu `prefix = 0`, `freq[0] = 1`, `answer = 0`.

| j | a[j] | p[j] | Giá trị cần tìm p[j] - K | Số tiền tố trước đó phù hợp | Đáp án sau bước này |
|---|---:|---:|---:|---:|---:|
| 1 | 2 | 2 | -1 | 0 | 0 |
| 2 | -1 | 1 | -2 | 0 | 0 |
| 3 | 2 | 3 | 0 | 1 | 1 |
| 4 | -2 | 1 | -2 | 0 | 1 |
| 5 | 3 | 4 | 1 | 2 | 3 |

Ở bước cuối, `p[2] = p[4] = 1`, nên có hai đoạn kết thúc tại 5. Nếu chỉ lưu việc giá trị 1 đã xuất hiện, bạn sẽ mất một đoạn.

### 7.4. Cài đặt tham khảo C++17

Mã sau dùng `std::map` để có thời gian `O(log n)` cho mỗi lần tìm hoặc cập nhật. Không cần lưu toàn bộ mảng hay toàn bộ dãy tiền tố.

```cpp
#include <iostream>
#include <map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long k;
    cin >> n >> k;

    map<long long, long long> freq;
    freq[0] = 1;

    long long prefix = 0;
    long long answer = 0;

    for (int j = 1; j <= n; ++j) {
        long long x;
        cin >> x;
        prefix += x;

        auto it = freq.find(prefix - k);
        if (it != freq.end()) {
            answer += it->second;
        }

        ++freq[prefix];
    }

    cout << answer << '\n';
    return 0;
}
```

- Thời gian: `O(n log n)`, với tối đa `n+1` giá trị tiền tố khác nhau.
- Bộ nhớ: `O(n)`; chi phí cụ thể của các nút `map` phụ thuộc thư viện, không chỉ là kích thước hai số nguyên.
- `prefix`, khóa của bảng và `answer` đều dùng `long long`.
- Nếu mọi phần tử bằng 0 và `K = 0`, đáp án là `n(n+1)/2`. Với `n = 200000`, giá trị là `20000100000`.

Một bảng băm có thể cho thời gian trung bình tuyến tính, nhưng không nên đổi tên cấu trúc rồi tuyên bố có bảo đảm xấu nhất `O(n)`. Khi chọn cấu trúc, phải xét cả bảo đảm độ phức tạp, hằng số và giới hạn thực tế của đề. Không có một số giây mặc định bảo đảm mọi cài đặt `O(n log n)` đều qua được mọi hệ thống chấm.

### 7.5. Biết kỹ thuật nào không được giữ nguyên

Với `a = [4, -3, 2]`, `K = 3`, toàn bộ đoạn có tổng 3. Chiến lược đơn giản “nếu tổng cửa sổ lớn hơn K thì bỏ đầu trái” sẽ bỏ 4 ngay ở bước đầu và có thể mất đáp án đó.

Lý do là số âm phá tính đơn điệu của tổng: mở rộng cửa sổ có thể làm tổng giảm; bỏ phần tử đầu cũng có thể làm tổng tăng. Vì vậy, không mang nguyên lập luận cửa sổ dùng cho dữ liệu không âm sang trường hợp tổng có dấu. Cần chứng minh lại điều kiện áp dụng, không quyết định chỉ từ cụm từ “đoạn con”.

## 8. Bộ kiểm thử nhằm đo hiểu biết, không chỉ chạy mã

Một ca kiểm thử có ích phải nhắm đến một giả thuyết sai cụ thể.

| n, K và mảng | Đáp án | Lỗi có thể phát hiện |
|---|---:|---|
| `n=1, K=3, [3]` | 1 | Quên `freq[0] = 1` |
| `n=1, K=0, [0]` | 1 | Thêm tiền tố hiện tại trước khi hỏi |
| `n=3, K=0, [0,0,0]` | 6 | Không lưu tần suất; đếm trùng đoạn rỗng |
| `n=3, K=3, [4,-3,2]` | 1 | Áp dụng sai cửa sổ dựa vào tổng |
| `n=3, K=-2, [-1,-1,2]` | 1 | Bỏ qua tổng âm hoặc khóa âm |
| `n=3, K=7, [1,2,3]` | 0 | Mặc định phải có đáp án |
| `n=3, K=3000000000, [1000000000,1000000000,1000000000]` | 1 | Dùng kiểu 32 bit cho K hoặc tổng |

Thử thêm trường hợp lớn toàn số 0 để kiểm tra kiểu của đáp án. Nếu tự sinh dữ liệu nhỏ, lời giải đối chứng có thể dùng hai vòng lặp: cố định đầu trái, cộng dồn khi tăng đầu phải và đếm khi tổng bằng `K`. Nó mất `O(n²)`, phù hợp để đối chiếu ở kích thước nhỏ, không phải lời giải nộp cho giới hạn lớn.

Nếu hai bản cho kết quả khác nhau:

1. Lưu nguyên đầu vào gây khác biệt.
2. Rút ngắn mảng hoặc giảm giá trị trong khi vẫn giữ được lỗi.
3. Tính lại bằng tay trên phản ví dụ đã rút gọn.
4. Sửa nguyên nhân và giữ ca đó cho lần ôn sau.

Khi ôn lại, hãy thử tự tạo ra ca làm sai phiên bản cũ trước khi mở ghi chú lỗi. Đó cũng là một phép đo khả năng nhớ bản chất.

## 9. Thiết kế bài mới để kiểm tra vận dụng thật

Không cần đổi toàn bộ đề. Chỉ cần đổi một yếu tố đủ để buộc bạn lập luận lại. Chỉ đổi tên nhân vật hoặc câu chuyện không phải phép thử mạnh.

| Thay đổi | Điều cần quan sát | Phản ứng không đủ |
|---|---|---|
| Từ trả lời tổng đoạn sang đếm đoạn | Biến đổi công thức thành điều kiện trên hai tiền tố | Duyệt mọi đoạn rồi gọi hàm tổng nhanh |
| Cho phép số âm | Kiểm tra lại tính đơn điệu và miền giá trị | Giữ nguyên cửa sổ mà không chứng minh |
| Tăng giới hạn n | Ước lượng lại thời gian, bộ nhớ và kiểu dữ liệu | Chỉ bật tối ưu nhập xuất |
| Thêm cập nhật phần tử | Nhận ra bảng tổng tiền tố tĩnh bị lỗi thời | Tiếp tục dùng mảng tiền tố không cập nhật |
| Bỏ thẻ chủ đề trong bộ đề hỗn hợp | Tự nhận diện cấu trúc bài | Chờ người khác nói tên thuật toán |

Ví dụ về ranh giới: khi một phần tử thay đổi, mọi tiền tố ở phía sau vị trí đó có thể thay đổi. Công thức hiệu hai tiền tố vẫn đúng nếu các tiền tố phản ánh mảng hiện tại, nhưng mảng `p` xây một lần không còn đủ để trả lời các truy vấn sau cập nhật. Tùy số lần cập nhật và truy vấn, bạn phải đánh giá cách xây lại hoặc chọn cấu trúc hỗ trợ cập nhật; không được coi lời giải tĩnh vẫn hợp lệ chỉ vì công thức quen thuộc.

### Bài tự kiểm tra A: chia hết thay vì bằng một giá trị

Cho mảng số nguyên có thể âm. Đếm số đoạn con không rỗng có tổng chia hết cho số nguyên dương `M`.

- `1 ≤ n ≤ 200000`, `1 ≤ M ≤ 100000`.
- `|a[i]| ≤ 10^9`.
- Ví dụ `a = [2,-1,2,-2,3]`, `M = 3`.

Trước khi đọc đối chiếu, hãy xác định:

- Hai tiền tố phải liên hệ với nhau thế nào?
- Bảng tần suất cần bao nhiêu trạng thái?
- Làm sao xử lý phần dư âm trong C++?
- Thứ tự hỏi và thêm có cần thay đổi không?

### Bài tự kiểm tra B: nêu giới hạn áp dụng

Vẫn là bài truy vấn tổng đoạn, nhưng sau mỗi truy vấn có thể có lệnh thay `a[i]` bằng giá trị mới. Bạn chưa cần cài đặt thuật toán khác. Hãy:

1. Chỉ ra một ví dụ mà mảng tiền tố xây ban đầu cho đáp án sai sau cập nhật.
2. Tính độ phức tạp nếu xây lại toàn bộ tiền tố sau mỗi lần cập nhật.
3. Nêu thêm thông tin ràng buộc nào bạn cần trước khi chọn cách xử lý.

Câu trả lời “cần cấu trúc dữ liệu khác” chưa đủ. Điều cần đo là bạn có hiểu phần nào của lời giải cũ đã mất hiệu lực hay không.

---

## 10. Đối chiếu hai bài tự kiểm tra

### A. Nhóm tiền tố theo phần dư

Một hiệu chia hết cho `M` khi hai tiền tố có cùng phần dư sau khi chuẩn hóa vào `[0, M-1]`. Vì vậy:

```text
freq[0] = 1
answer = 0
prefix = 0

với mỗi x:
    prefix += x
    r = ((prefix % M) + M) % M
    answer += freq[r]
    freq[r] += 1
```

Với miền `M` đã cho, có thể dùng mảng tần suất dài `M`. Thời gian là `O(n + M)` nếu tính cả khởi tạo mảng; bộ nhớ `O(M)`. Đáp án vẫn cần số nguyên 64 bit.

Ở ví dụ, các phần dư của `p[0..5]` là `[0,2,1,0,1,1]`. Nhóm dư 0 có 2 tiền tố, nhóm dư 1 có 3 tiền tố, nhóm dư 2 có 1 tiền tố. Số cặp là `1 + 3 + 0 = 4`; mỗi cặp chỉ số theo thứ tự tăng xác định một đoạn. Đáp án là 4.

Điểm vận dụng không phải nhớ một đoạn mã mới, mà là nhận ra rằng “hai giá trị chênh nhau K” đã đổi thành “hai giá trị thuộc cùng lớp phần dư”.

### B. Cập nhật làm dữ liệu tiền xử lý lỗi thời

Ví dụ `a = [1,2]`, tiền tố ban đầu là `[0,1,3]`. Thay `a[1]` bằng 5, tổng đoạn `[1,2]` phải là 7; dùng tiền tố cũ vẫn cho 3.

Xây lại sau mỗi lần cập nhật tốn `O(n)` cho một cập nhật. Với `u` lần cập nhật và `q` truy vấn tổng, tổng thời gian có thể là `O(n + un + q)`. Cần biết `n`, số lượng và kiểu cập nhật, số truy vấn, dữ liệu có được biết trước hay không, cùng giới hạn thời gian và bộ nhớ. Nếu cập nhật rất ít, xây lại có thể đủ; nếu cập nhật và truy vấn đều nhiều, phải xét phương án khác.

## 11. Ghi kết quả và quyết định lần ôn tiếp theo

### 11.1. Nhật ký tối thiểu

Mỗi lần ôn chỉ cần một dòng dữ liệu và một ghi chú nguyên nhân:

| Ngày | Bài/kỹ năng | Thời gian bài cũ | Trợ giúp | Kết quả biến thể | Lỗi chính | Lần kiểm tra tiếp |
|---|---|---:|---|---|---|---|
| Buổi 1 | Tổng tiền tố, đếm đoạn | 18 phút | H0 ở bài cũ, H1 ở biến thể | Đúng sau khi sửa | Thêm trạng thái trước khi hỏi | Ca K=0 và biến thể mới |
| Buổi 2 | Cùng kỹ năng | 14 phút | H0 | Chưa làm bài mới | Chỉ số đầu trái | Giải lại không xem ghi chú |

Các dòng trên chỉ minh họa cách ghi, không phải chuẩn thời gian hay kết quả bạn phải đạt. Đừng bỏ lần thất bại khỏi nhật ký: nó cho biết buổi sau nên luyện lập luận, cài đặt hay nhận diện.

### 11.2. Chấm theo từng mặt, không dùng một điểm tổng để che lỗ hổng

Dùng ba mức: **chưa làm được**, **làm được khi có hỗ trợ**, **tự làm được** cho từng tiêu chí:

- Từ ràng buộc chọn được độ phức tạp mục tiêu.
- Nêu được đại lượng cần lưu và lập luận đúng.
- Cài đặt và tự tìm được lỗi trên ca kiểm thử.
- Giải thích được điều kiện áp dụng và một phản ví dụ.
- Tự giải được ít nhất một biến thể chưa xem lời giải.

Ví dụ, nếu bài cũ H0 nhưng biến thể cần H2, kết luận là “đã tái tạo được, chưa chứng minh vận dụng độc lập”, không phải “đã thành thạo”.

### 11.3. Điều chỉnh khoảng cách theo kết quả

Bạn có thể bắt đầu bằng một lịch minh họa: kiểm tra lại sau khoảng 1–2 ngày, sau đó khoảng một tuần, rồi giãn tiếp nếu vẫn tự giải được. Đây là lịch thử để điều chỉnh, không phải công thức tối ưu cho mọi người.

- Nếu quên mô hình hoặc cần H2/H3: học lại nguyên nhân, rồi kiểm tra sớm hơn bằng một lượt đóng tài liệu.
- Nếu lập luận đúng nhưng còn lỗi chỉ số: luyện một ca nhỏ nhắm vào lỗi đó; lần sau vẫn phải làm một kiểm tra đầy đủ.
- Nếu bài cũ rất dễ nhưng biến thể thất bại: bớt lặp nguyên đề, tăng bài đổi điều kiện và trộn chủ đề.
- Nếu cả hai đều tự giải được: giãn khoảng ôn; vẫn giữ một kiểm tra bất ngờ trong bộ đề hỗn hợp.

Ngay sau khi đọc lời giải, việc viết lại chỉ chứng minh bạn vừa hiểu và nhớ ngắn hạn. Cần một lần kiểm tra cách buổi học trước một khoảng thời gian để đo khả năng gọi lại độc lập.

## 12. Checklist kết thúc buổi ôn

Trước khi đánh dấu kỹ năng đã được kiểm tra, tự hỏi:

- [ ] Tôi đã có một lượt không nhìn mã hoặc lời giải cũ chưa?
- [ ] Tôi đã ghi đúng mức gợi ý thay vì chỉ ghi AC chưa?
- [ ] Tôi giải thích được vì sao thuật toán đúng và vì sao đủ nhanh chưa?
- [ ] Tôi biết giả định nào mất đi sẽ làm lời giải cũ không còn dùng nguyên vẹn được chưa?
- [ ] Tôi đã tự tạo ca biên, ca phản ví dụ và kiểm tra kiểu dữ liệu chưa?
- [ ] Tôi đã giải một biến thể có thay đổi thực chất, không chỉ đổi câu chuyện chưa?
- [ ] Tôi đã ghi nguyên nhân lỗi và phép thử cụ thể cho lần sau chưa?

Không cần mọi ô đều được đánh dấu trong buổi đầu. Ô còn trống chính là nhiệm vụ tiếp theo.

**Tóm lại:** ôn bài cũ để gọi lại lập luận, không phải luyện chép lại mã. Dùng bài mới để kiểm tra phần kiến thức nào thật sự được mang sang: công thức, bất biến, cách chọn cấu trúc và điều kiện áp dụng. Một vòng ôn tốt kết thúc bằng bằng chứng bạn làm được gì và một quyết định rõ ràng về việc cần kiểm tra tiếp.
