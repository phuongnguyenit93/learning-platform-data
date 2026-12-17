# Phân biệt độ phức tạp xấu nhất, trung bình và khấu hao

Một thao tác có thể thỉnh thoảng rất chậm nhưng cả chuỗi thao tác vẫn nhanh. Một cấu trúc khác có thể thường chạy nhanh nhờ giả định ngẫu nhiên, nhưng vẫn có đầu vào khiến nó chậm đáng kể. Hai nhận xét này nói về hai loại phân tích khác nhau.

Trong lập trình thi đấu, phân biệt **xấu nhất**, **trung bình** và **khấu hao** giúp bạn hiểu đúng bảo đảm của thuật toán, ước lượng tổng thời gian và tạo dữ liệu có mục đích khi kiểm thử. Chỉ viết “`O(1)`” mà không nói đang xét một thao tác hay cả chuỗi, có dùng giả định xác suất hay không, có thể che khuất chi phí quan trọng.

## 1. Ba câu hỏi khác nhau về chi phí

| Loại phân tích | Câu hỏi | Có cần giả định xác suất không? |
|---|---|---|
| Xấu nhất | Với kích thước đã cho, đầu vào hoặc tình huống nào tốn nhiều việc nhất? | Không |
| Trung bình | Chi phí kỳ vọng là bao nhiêu khi đầu vào tuân theo một phân bố đã nêu? | Có |
| Khấu hao | Với một chuỗi thao tác, tổng chi phí bị chặn thế nào, kể cả khi một số thao tác đắt? | Không nhất thiết; khấu hao xác định thông thường không cần xác suất |

Ba loại này không phải ba mức độ lạc quan của cùng một phép đo. Chúng trả lời những câu hỏi khác nhau và có thể được dùng kết hợp.

Ví dụ, một lần thêm phần tử vào mảng động có thể cần `O(n)` thời gian ở trường hợp xấu nhất vì phải chuyển `n` phần tử đang lưu. Tuy nhiên, với chính sách tăng dung lượng phù hợp, `m` lần thêm bắt đầu từ mảng rỗng có tổng chi phí `O(m)`, nên chi phí khấu hao mỗi lần là `O(1)`.

Hai kết luận không mâu thuẫn: một kết luận nói về **một lần thêm đắt nhất**, kết luận kia nói về **tổng của một chuỗi**.

## 2. Trường hợp xấu nhất: bảo đảm cho mọi đầu vào hợp lệ

Giả sử thuật toán xác định có chi phí `C(x)` trên đầu vào `x`. Chi phí xấu nhất theo kích thước `n` là chi phí lớn nhất trong các đầu vào hợp lệ có kích thước đó.

Ví dụ tìm giá trị `target` bằng cách duyệt dãy từ trái sang phải:

```cpp
int findFirst(const vector<int>& a, int target) {
    for (int i = 0; i < static_cast<int>(a.size()); ++i) {
        if (a[i] == target) {
            return i;
        }
    }
    return -1;
}
```

- Nếu tìm thấy ở vị trí đầu tiên, chỉ cần một phép so sánh giá trị.
- Nếu chỉ xuất hiện ở vị trí cuối hoặc không xuất hiện, phải kiểm tra cả `n` phần tử.

Chi phí xấu nhất là `Θ(n)` theo số phép so sánh giá trị. Vì vậy, có chặn trên `O(n)` cho mọi đầu vào độ dài `n`.

### Xấu nhất hữu ích khi nào?

Khi đề cho giới hạn thời gian và có thể chứa dữ liệu bất lợi, một bảo đảm xấu nhất phù hợp giúp loại bỏ việc dựa vào may mắn của đầu vào. Nếu mỗi truy vấn có thể duyệt toàn dãy, `q` truy vấn có thể tạo tổng công việc `O(nq)`; ví dụ mẫu dễ không làm giảm giới hạn đó.

Tuy nhiên, việc nhân chi phí xấu nhất của một thao tác với số thao tác có thể cho chặn rất lỏng nếu các tình huống đắt không thể xảy ra liên tục. Đây là chỗ phân tích khấu hao phát huy tác dụng.

### O lớn không tự có nghĩa là xấu nhất

Ký hiệu `O` mô tả chặn trên của một hàm chi phí. Hàm đó có thể là chi phí xấu nhất, chi phí kỳ vọng hoặc tổng chi phí một chuỗi. Cần nêu loại chi phí trước khi viết ký hiệu.

Ví dụ, “thời gian kỳ vọng `O(n)`” và “thời gian xấu nhất `O(n)`” không đưa ra cùng bảo đảm.

## 3. Trường hợp trung bình: phải nói rõ phân bố

Trung bình không có nghĩa là “những dữ liệu có vẻ bình thường”. Muốn tính trung bình, phải xác định các trường hợp có thể xảy ra và xác suất của chúng.

### 3.1. Tìm kiếm tuần tự với đích chắc chắn tồn tại

Xét lại phép tìm kiếm trên dãy độ dài `n`. Giả sử:

- `target` xuất hiện đúng một lần.
- Mỗi vị trí từ 1 đến `n` có xác suất chứa `target` bằng nhau, đều là `1/n`.

Nếu vị trí của đích là `i`, cần `i` phép so sánh giá trị. Số phép so sánh kỳ vọng là:

```text
E[C] = (1 + 2 + ... + n) / n
     = (n + 1) / 2
```

Đây vẫn là `Θ(n)`. Trung bình khoảng nửa dãy không làm thuật toán trở thành `O(1)`; nó chỉ thay đổi hệ số so với trường hợp phải xem toàn dãy.

Nếu không tìm thấy đích, chương trình cần `n` phép so sánh. Nếu giả sử đích không tồn tại với xác suất `p`, còn khi tồn tại thì vị trí phân bố đều, ta có:

```text
E[C] = p × n + (1 - p) × (n + 1) / 2
```

Công thức thay đổi theo mô hình đầu vào. Không được lấy kết quả của một phân bố rồi khẳng định đúng cho mọi phân bố khác.

### 3.2. Trung bình trên đầu vào khác với kỳ vọng do thuật toán ngẫu nhiên

Có hai nguồn xác suất cần phân biệt:

- **Đầu vào ngẫu nhiên:** thuật toán có thể xác định, nhưng dữ liệu được lấy từ một phân bố giả định.
- **Thuật toán dùng ngẫu nhiên:** với một đầu vào cố định, thuật toán có các lựa chọn ngẫu nhiên bên trong; ta tính kỳ vọng theo những lựa chọn đó.

Cả hai đều có thể tạo ra kết luận về thời gian kỳ vọng, nhưng giả định và bảo đảm khác nhau. Khi đọc một lời giải có cụm “trung bình” hoặc “kỳ vọng”, hãy hỏi xác suất đến từ đâu.

Một phép đo trung bình thời gian trên vài đầu vào tự chọn chỉ mô tả những lần chạy đó. Nó chưa chứng minh chi phí kỳ vọng theo một phân bố rõ ràng, cũng chưa tạo ra bảo đảm xấu nhất.

## 4. Khấu hao: chặn tổng của một chuỗi thao tác

Phân tích khấu hao xem một chuỗi thao tác và tận dụng quan hệ giữa các thao tác. Một lần có thể đắt, nhưng nó không thể đắt lặp lại quá thường xuyên vì các lần trước hoặc sau đã giới hạn tổng công việc.

Với một chuỗi `m` thao tác có tổng chi phí không vượt `c × m` theo mô hình đang xét, ta nói chi phí khấu hao mỗi thao tác là `O(1)`.

Điều này không có nghĩa mỗi thao tác thực tế đều chạy trong thời gian hằng số. Cũng không có nghĩa ta giả sử dữ liệu ngẫu nhiên hoặc lấy trung bình qua nhiều chương trình chạy độc lập.

### Những điều cần ghi rõ

- Cấu trúc bắt đầu từ trạng thái nào?
- Chuỗi gồm những loại thao tác nào?
- Một thao tác đắt làm thay đổi trạng thái ra sao?
- Tổng công việc được chặn bằng đại lượng nào?
- Có chi phí khởi tạo hoặc trạng thái ban đầu cần cộng riêng không?

Ví dụ, bắt đầu từ một cấu trúc có sẵn một triệu phần tử rồi chỉ làm một thao tác không giống bắt đầu từ rỗng rồi xây dựng dần. Một chứng minh có thể cần thêm số hạng phụ thuộc trạng thái ban đầu.

## 5. Ví dụ mảng động tăng gấp đôi dung lượng

### 5.1. Chính sách giả định

Xét một mảng động dùng để thêm phần tử vào cuối, bắt đầu rỗng:

1. Dung lượng đầu tiên là 1.
2. Nếu còn chỗ, ghi phần tử mới vào ô tiếp theo.
3. Nếu đầy, cấp phát vùng mới có dung lượng gấp đôi, chuyển toàn bộ phần tử cũ rồi ghi phần tử mới.

Giả sử sao chép hoặc chuyển một phần tử có chi phí hằng số. Ta đếm số lần ghi phần tử mới và số phần tử phải chuyển khi tăng dung lượng; chi phí quản lý được mô hình hóa ở mức phù hợp với tổng lượng cấp phát và di chuyển này.

Các container cụ thể có thể dùng chi tiết tăng trưởng khác. Ví dụ dưới đây là mô hình để hiểu nguyên lý, không phải khẳng định mọi cài đặt thư viện đều tăng chính xác gấp đôi.

### 5.2. Một lần thêm có thể đắt

Khi mảng có 8 phần tử và dung lượng 8, lần thêm tiếp theo phải chuyển cả 8 phần tử cũ sang vùng mới rồi ghi phần tử thứ 9.

Nếu đang có `n` phần tử và mảng đầy, lần thêm đó có chi phí `Θ(n)` theo mô hình. Không thể hứa thời gian hằng số xấu nhất cho riêng lần này.

### 5.3. Nhưng m lần thêm không chuyển m phần tử ở mọi lượt

Các lần tăng dung lượng phải chuyển lần lượt:

```text
1, 2, 4, 8, 16, ... phần tử
```

Trong `m` lần thêm, tổng số phần tử được chuyển là một tổng cấp số nhân. Nếu số hạng lớn nhất là `2^k < m`, thì:

```text
1 + 2 + 4 + ... + 2^k = 2^(k + 1) - 1 < 2m
```

Ngoài ra, có đúng `m` lần ghi phần tử mới. Vậy tổng số công việc theo mô hình này nhỏ hơn `3m`, bỏ qua hoặc cộng một hằng số khởi đầu phù hợp.

Do đó:

```text
Tổng cho m lần thêm: Θ(m)
Khấu hao mỗi lần thêm: O(1)
Một lần thêm xấu nhất khi có n phần tử: O(n)
```

Không dùng xác suất trong lập luận. Nó áp dụng cho mọi dãy giá trị được thêm nếu chi phí xử lý mỗi phần tử phù hợp với giả định.

### 5.4. Ví dụ 9 lần thêm

| Lần thêm | Số phần tử cũ phải chuyển | Số phần tử mới được ghi |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 1 |
| 3 | 2 | 1 |
| 4 | 0 | 1 |
| 5 | 4 | 1 |
| 6 | 0 | 1 |
| 7 | 0 | 1 |
| 8 | 0 | 1 |
| 9 | 8 | 1 |
| Tổng | 15 | 9 |

Lần thêm thứ 9 đắt hơn những lần ngay trước nó. Tuy nhiên, cả chuỗi chỉ chuyển 15 phần tử cũ, thay vì chuyển 8 hoặc 9 phần tử ở mọi lượt.

### 5.5. Đổi chính sách có thể làm mất bảo đảm

Nếu mảng luôn chỉ cấp thêm đúng một ô, số phần tử phải chuyển có thể là:

```text
1 + 2 + ... + (m - 1) = m(m - 1) / 2
```

Tổng thành `Θ(m²)`, không còn khấu hao hằng số cho mỗi lần thêm theo cách cấp phát đó.

Nếu còn có thao tác xóa và thu nhỏ dung lượng, cần phân tích lại chính sách. Tăng và thu nhỏ quá sát cùng một ngưỡng có thể khiến một chuỗi thêm/xóa quanh ngưỡng phải chuyển nhiều phần tử liên tục. Không được mang nguyên chứng minh cho chuỗi chỉ thêm sang mọi chính sách thu nhỏ tùy ý.

Khấu hao là một kết quả cần chứng minh cho cấu trúc và tập thao tác cụ thể, không phải nhãn gắn sẵn cho mọi mảng động.

## 6. Ba cách nhìn khi chứng minh khấu hao

### 6.1. Cộng tổng công việc

Đếm tất cả việc có thể xảy ra trong cả chuỗi. Ví dụ mảng động ở trên dùng tổng `1 + 2 + 4 + ...` để chặn lượng sao chép.

Đây thường là cách trực tiếp nhất trong lập trình thi đấu: mỗi phần tử được thêm bao nhiêu lần, bị xóa bao nhiêu lần, con trỏ di chuyển tổng cộng bao xa?

### 6.2. Gửi trước “tín dụng” cho thao tác đắt

Có thể tưởng tượng mỗi thao tác rẻ trả thêm một ít tín dụng. Tín dụng được tích lũy để chi trả lần cấp phát và di chuyển sau này. Cần chứng minh số tín dụng không bị âm sau mọi tiền tố của chuỗi thao tác.

Cách nghĩ này không thay đổi thời gian thực tế của chương trình. Nó là công cụ chứng minh vì sao tổng các lần đắt đã được tính vào một mức phí đều cho cả chuỗi.

### 6.3. Hàm thế năng

Chọn một đại lượng `Φ` phụ thuộc trạng thái, biểu diễn “chi phí đã tích lũy” có thể dùng trong tương lai. Định nghĩa chi phí khấu hao của thao tác thứ `i`:

```text
ĉ_i = c_i + Φ_i - Φ_(i-1)
```

Trong đó `c_i` là chi phí thực tế, `Φ_i` là thế năng sau thao tác. Cộng qua `m` thao tác:

```text
Σc_i = Σĉ_i + Φ_0 - Φ_m
```

Nếu thế năng không âm và giá trị ban đầu được kiểm soát, chặn tổng chi phí khấu hao sẽ chặn tổng chi phí thực tế, có cộng phần khởi đầu cần thiết.

Bạn không cần dùng hàm thế năng cho mọi bài. Khi việc đếm tổng đơn giản đã đủ, hãy ưu tiên lập luận rõ ràng đó.

## 7. Ví dụ thi đấu: phần tử lớn hơn gần nhất bên phải

### 7.1. Đề bài

Cho dãy `a` có `n` số nguyên. Với mỗi vị trí `i`, hãy in vị trí nhỏ nhất `j > i` sao cho `a[j] > a[i]`. Nếu không có, in `−1`. Vị trí được đánh số từ 1.

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
```

Đầu vào gồm `n`, sau đó là dãy. Đầu ra gồm `n` số theo thứ tự vị trí.

Ví dụ:

```text
Đầu vào
5
5 3 4 2 6

Đầu ra
5 3 5 5 -1
```

Với vị trí 2 có giá trị 3, phần tử lớn hơn đầu tiên bên phải là giá trị 4 ở vị trí 3. Với vị trí 1 có giá trị 5, phải chờ tới giá trị 6 ở vị trí 5.

### 7.2. Thuật toán ngăn xếp đơn điệu

Duyệt từ trái sang phải. Ngăn xếp giữ các vị trí chưa tìm được phần tử lớn hơn bên phải.

Khi gặp vị trí `i`:

1. Trong khi ngăn xếp không rỗng và `a[i]` lớn hơn giá trị ở đỉnh, lấy đỉnh `p` ra và ghi đáp án của `p` là `i`.
2. Đưa `i` vào ngăn xếp.

Giá trị trong ngăn xếp theo thứ tự từ đáy đến đỉnh không tăng. Mỗi vị trí bị lấy ra khi gặp phần tử lớn hơn đầu tiên đủ để giải quyết nó; nếu trước đó đã có phần tử lớn hơn thì vị trí ấy đã bị lấy ra sớm hơn.

Phải dùng so sánh nghiêm ngặt `a[top] < a[i]`, vì đề hỏi **lớn hơn**, không phải **lớn hơn hoặc bằng**.

### 7.3. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> a(n);
    for (long long& x : a) {
        cin >> x;
    }

    vector<int> answer(n, -1);
    vector<int> st;
    st.reserve(n);

    for (int i = 0; i < n; ++i) {
        while (!st.empty() && a[st.back()] < a[i]) {
            answer[st.back()] = i + 1;
            st.pop_back();
        }
        st.push_back(i);
    }

    for (int i = 0; i < n; ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << answer[i];
    }
    cout << '\n';
    return 0;
}
```

`reserve(n)` chuẩn bị đủ dung lượng cho ngăn xếp chỉ số ngay từ đầu. Bộ nhớ của cả chương trình là `O(n)` cho dãy, đáp án và ngăn xếp.

### 7.4. Vì sao hai vòng lặp lồng nhau vẫn O(n)?

Một lần xử lý `i` có thể lấy ra nhiều phần tử. Với dãy giảm dần rồi xuất hiện một giá trị lớn hơn tất cả, lần cuối có thể lấy ra gần `n` vị trí, nên riêng lượt đó có chi phí tuyến tính.

Nhưng trên toàn bộ dãy:

- Mỗi vị trí được đưa vào ngăn xếp đúng một lần: tổng `n` lần.
- Mỗi vị trí bị lấy ra nhiều nhất một lần: tổng không quá `n` lần.
- Mỗi lượt ngoài chỉ có thêm số hằng các lần kiểm tra không dẫn tới lấy phần tử ra.

Vì vậy, tổng thời gian xấu nhất của toàn bộ thuật toán là `O(n)`. Chi phí khấu hao của việc xử lý một phần tử là `O(1)`, dù chi phí xấu nhất của một lượt riêng có thể là `O(n)`.

Lập luận này áp dụng cho mọi dãy hợp lệ, kể cả dãy bất lợi; không cần giả định dãy ngẫu nhiên. Đây là ví dụ cho thấy phân tích khấu hao có thể chứng minh một chặn xấu nhất cho tổng thời gian.

## 8. Đừng nhầm chi phí băm với chi phí tăng dung lượng

Một cấu trúc bảng băm có thể có hai nguồn chi phí khác nhau:

1. Số lần va chạm và cách xử lý va chạm.
2. Những lần tăng kích thước bảng và phân phối lại các phần tử.

Một kết luận về thao tác băm kỳ vọng hằng số cần giả định phù hợp về hàm băm, phân bố hoặc cơ chế ngẫu nhiên và hệ số tải. Phần tăng kích thước có thể được phân tích khấu hao theo chuỗi thao tác.

Vì vậy, bạn có thể gặp cách mô tả “thời gian kỳ vọng khấu hao `O(1)`”. Cụm này kết hợp hai yếu tố, không phải dùng hai từ cùng nghĩa.

Không được suy ra một bảo đảm `O(1)` xấu nhất cho từng thao tác chỉ từ nhận xét “thường nhanh”. Khi chọn bảng băm trong bài thi, cần hiểu bảo đảm của cấu trúc đang dùng và kiểm tra xem ràng buộc có phù hợp với những giả định ấy không.

## 9. Cách dùng ba loại phân tích khi chọn lời giải

Trước khi kết luận một phương án đủ nhanh, hãy hỏi:

1. **Đối tượng đo là gì?** Một lần truy vấn, một thao tác cập nhật, một bộ kiểm thử hay cả chương trình?
2. **Có chuỗi thao tác không?** Những lần đắt có thể xảy ra liên tục hay mỗi phần tử chỉ gây ra chúng một số lần?
3. **Có dùng xác suất không?** Nếu có, phân bố hoặc nguồn ngẫu nhiên là gì?
4. **Trạng thái đầu và chính sách thay đổi có đúng với chứng minh không?** Ví dụ, chỉ thêm hay còn xóa và thu nhỏ?
5. **Tổng thời gian ở giới hạn lớn nhất là bao nhiêu?** Tính cả khởi tạo, đọc/ghi và nhiều bộ kiểm thử.

Chẳng hạn, một thuật toán có `n` thao tác, mỗi thao tác xấu nhất `O(n)` nhưng khấu hao `O(1)` trên chuỗi đang xét có thể có tổng `O(n)`. Ngược lại, nếu các truy vấn đều có thể độc lập gây ra quét toàn dãy, chưa có lý do để giảm tổng `O(nq)` chỉ bằng cách gọi chi phí đó là khấu hao.

Nếu cần kiểm soát độ trễ của **mỗi thao tác** theo một yêu cầu riêng, bảo đảm tổng tốt chưa đủ. Trong nhiều bài chuẩn, giới hạn áp dụng cho toàn bộ lần chạy nên tổng thời gian là điều trực tiếp cần đối chiếu; vẫn phải tuân thủ các giới hạn riêng khác nếu đề có nêu.

## 10. Kiểm thử đúng điều mà phân tích dự đoán

| Mục tiêu kiểm thử | Ví dụ dữ liệu hoặc phép đo | Giới hạn của kết luận |
|---|---|---|
| Tìm tình huống xấu | Tìm kiếm một giá trị không có; ngăn xếp nhận dãy giảm rồi một số rất lớn | Một đầu vào chậm chưa mô tả hết mọi đầu vào |
| Quan sát chi phí khấu hao | Đếm tổng lượt push/pop hoặc tổng số phần tử được chuyển | Cần lập luận để bảo đảm cho mọi chuỗi hợp lệ |
| Đánh giá một giả định trung bình | Lấy mẫu theo một phân bố được định nghĩa rõ | Kết quả chỉ liên quan mô hình và mẫu đã dùng |
| Kiểm tra hiệu năng đầy đủ | Chạy dữ liệu lớn hợp lệ trong môi trường phù hợp | Thời gian đo phụ thuộc môi trường và cài đặt |

Với ngăn xếp đơn điệu, hãy thử dãy tăng, giảm, toàn phần tử bằng nhau và dãy giảm rồi có một số rất lớn. Dãy cuối làm lộ một lượt xử lý đắt; bộ đếm tổng số lần lấy ra vẫn không vượt `n`.

Khi gặp quá thời gian, kiểm tra giả định của lập luận: có đưa một phần tử trở lại nhiều lần không, có xóa và tạo lại cấu trúc ở mỗi vòng ngoài không, có một phép sao chép lớn nằm trong thao tác tưởng là hằng số không?

Nếu dựa vào thời gian kỳ vọng, dữ liệu chấm có thể khác mô hình đầu vào bạn đã giả định. Nếu dựa vào khấu hao, cần tìm thao tác hoặc chính sách nào làm chứng minh không còn áp dụng.

## 11. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| “Khấu hao là trung bình trên dữ liệu ngẫu nhiên.” | Khấu hao xác định chặn tổng trên chuỗi thao tác, không cần dữ liệu ngẫu nhiên. |
| “Khấu hao O(1) nghĩa là không có thao tác chậm.” | Một thao tác riêng vẫn có thể rất đắt. |
| “Một thao tác có xấu nhất O(n), làm n lần chắc chắn cần Θ(n²).” | Nhân cho chặn trên có thể đúng nhưng lỏng; phải xem các lần đắt có lặp lại được không. |
| “Trung bình O(1) là bảo đảm cho mọi đầu vào.” | Kết quả phụ thuộc mô hình xác suất hoặc giả định được dùng. |
| “Có hai vòng lặp lồng nhau nên chắc chắn bậc hai.” | Cần đếm tổng số lượt thực hiện; mỗi phần tử có thể chỉ được xử lý số lần hằng số. |
| “O lớn tự nói về trường hợp xấu nhất.” | Phải nêu hàm chi phí đang xét trước khi dùng ký hiệu. |
| “Đo vài lần thấy nhanh là đã chứng minh khấu hao.” | Đo đạc hỗ trợ kiểm tra; chứng minh cần chặn tổng cho các chuỗi thuộc phạm vi phân tích. |

## 12. Tự kiểm tra

1. Tìm kiếm tuần tự có đích xuất hiện đúng một lần, vị trí phân bố đều trên dãy dài `n`. Trung bình cần bao nhiêu phép so sánh? Mức tăng có phải hằng số không?
2. Mảng động tăng gấp đôi có một lần thêm phải chuyển `n` phần tử. Điều đó có mâu thuẫn với khấu hao hằng số không?
3. Vì sao cấp thêm đúng một ô sau mỗi lần đầy làm tổng số phần tử chuyển có thể thành bậc hai?
4. Trong ngăn xếp đơn điệu, điều gì chặn tổng số lần lấy phần tử ra ở mức `n`?
5. Một thuật toán khớp thời gian tuyến tính trên 1 000 dãy ngẫu nhiên. Có thể kết luận khấu hao tuyến tính cho mọi dãy hợp lệ không?
6. Nếu một cấu trúc bắt đầu từ trạng thái đã chứa rất nhiều dữ liệu, khi phân tích một chuỗi ngắn có cần tính trạng thái đầu không?

### Gợi ý đối chiếu

1. `(n + 1) / 2` phép so sánh theo giả định đó, vẫn là `Θ(n)`.
2. Không. `O(n)` nói về một lần thêm xấu nhất, còn khấu hao hằng số nói về tổng chi phí tuyến tính của chuỗi thêm bắt đầu từ trạng thái phù hợp.
3. Mỗi lần thêm có thể phải chuyển toàn bộ số phần tử cũ; tổng là `1 + 2 + ... + (m - 1) = Θ(m²)` cho `m` lần thêm.
4. Mỗi vị trí chỉ được đưa vào một lần và khi bị lấy ra thì không được đưa lại vào. Do đó mỗi vị trí gây nhiều nhất một lần pop.
5. Không. Cần một lập luận chặn tổng áp dụng cho mọi dãy trong phạm vi đã nêu. Những lần chạy chỉ cung cấp dữ liệu quan sát.
6. Có. Chi phí hoặc thế năng ban đầu có thể tạo thêm một số hạng; không tự áp dụng nguyên kết luận bắt đầu từ rỗng.

## 13. Bài thực hành

Với dãy `[9, 8, 7, 6, 10]`, mô phỏng thuật toán ngăn xếp và ghi số lần đưa vào, lấy ra ở từng vị trí. Chỉ rõ vị trí nào đắt nhất và tính tổng trên cả dãy.

Sau đó tăng độ dài phần giảm dần nhưng vẫn kết thúc bằng một số lớn hơn tất cả. Trước khi chạy mã, dự đoán tổng số lần push/pop theo `n`. Nếu thêm bộ đếm để kiểm chứng, hãy tách chúng khỏi đầu ra nộp bài.

Cuối cùng, viết một câu phân tích đầy đủ thay cho “thuật toán O(n)”: **Tổng thời gian xấu nhất trên dãy n phần tử là O(n), vì mỗi vị trí được đưa vào đúng một lần và lấy ra nhiều nhất một lần; một lượt riêng có thể tốn O(n), nhưng khấu hao mỗi lượt là O(1).**