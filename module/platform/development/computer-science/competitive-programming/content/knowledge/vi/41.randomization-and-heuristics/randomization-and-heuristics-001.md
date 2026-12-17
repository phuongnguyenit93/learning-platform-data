# Phân biệt thuật toán ngẫu nhiên với lời giải gần đúng bằng heuristic

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt việc dùng số ngẫu nhiên với việc chấp nhận kết quả không tối ưu.
- Nhận diện ba kiểu bảo đảm: luôn đúng, đúng với xác suất đã chứng minh, và chỉ có chất lượng thực nghiệm.
- Chọn cách tiếp cận phù hợp với giới hạn thời gian, bộ nhớ và kiểu chấm.
- Thiết kế phép thử có thể tái lập thay vì kết luận từ một lần chạy may mắn.

Kiến thức cần có: độ phức tạp, thuật toán tham lam, ý nghĩa của xác suất độc lập và khái niệm nghiệm tối ưu.

## 1. Hai câu hỏi độc lập

Trong lập trình thi đấu, gặp `shuffle`, `random` hay một seed chưa đủ để kết luận lời giải là heuristic. Cần hỏi riêng:

1. **Thuật toán lựa chọn bước đi như thế nào?** Cố định hay dùng ngẫu nhiên?
2. **Nó bảo đảm điều gì về kết quả và chi phí?** Luôn đúng, có xác suất sai, có cận chất lượng, hay chưa có cận được chứng minh?

**Thuật toán ngẫu nhiên** dùng các lựa chọn ngẫu nhiên trong quá trình chạy. Với cùng dữ liệu vào, thay đổi nguồn ngẫu nhiên có thể thay đổi đường chạy, thời gian hoặc đầu ra.

**Heuristic** là cách tìm nghiệm dựa trên một quy tắc có vẻ hữu ích, nhưng trong cách dùng đang xét, ta chưa có bảo đảm đầy đủ rằng nó luôn đạt yêu cầu chất lượng mong muốn. Heuristic có thể hoàn toàn tất định, chẳng hạn luôn chọn phần tử có điểm ưu tiên cao nhất. Nó cũng có thể dùng ngẫu nhiên để thử nhiều hướng tìm kiếm.

Vì vậy, “ngẫu nhiên” mô tả **cơ chế**, còn “heuristic” thường mô tả **mức bảo đảm của phương pháp giải**. Hai khái niệm có thể giao nhau nhưng không đồng nghĩa.

| Cách giải | Có ngẫu nhiên? | Bảo đảm cần xét |
|---|---|---|
| Sắp xếp chọn pivot ngẫu nhiên | Có | Sắp xếp đúng; thời gian kỳ vọng tốt |
| Lấy mẫu để phát hiện phần tử đa số | Có | Có thể bỏ sót, nhưng lượng hóa được xác suất |
| Luôn thử bước cải thiện tốt nhất rồi dừng sớm | Không nhất thiết | Có thể mắc ở nghiệm kém |
| Xáo trộn thứ tự rồi tham lam nhiều lần | Có | Thường cải thiện thực nghiệm; chưa tự có chứng minh tối ưu |
| Thuật toán xấp xỉ có chứng minh hệ số | Có thể có hoặc không | Chất lượng so với tối ưu được chặn theo định lý |

Không phải mọi heuristic đều tệ, và không phải mọi thuật toán ngẫu nhiên đều an toàn để nộp.

## 2. Đừng gộp nghiệm hợp lệ, nghiệm tối ưu và câu trả lời đúng

Với một bài tối ưu hóa, cần tách ba tầng:

- **Hợp lệ:** nghiệm không vi phạm ràng buộc.
- **Giá trị mục tiêu:** nghiệm đạt điểm số hoặc chi phí bao nhiêu.
- **Tối ưu:** không tồn tại nghiệm hợp lệ nào tốt hơn.

Ví dụ: chọn một tập đồ vật có tổng trọng lượng không vượt quá sức chứa. Tập rỗng hợp lệ, nhưng có thể rất xa tối ưu. Kiểm tra tổng trọng lượng không vượt sức chứa chỉ chứng minh tính hợp lệ, không chứng minh chất lượng.

Trong bài chấm đáp án chính xác, một nghiệm hợp lệ nhưng không tối ưu vẫn có thể bị **WA**. Trong bài chấm điểm tối ưu hóa, nó có thể nhận điểm thấp thay vì bị loại. Phải đọc đúng định nghĩa đầu ra và cách tính điểm trước khi thiết kế thuật toán.

Với bài quyết định, chẳng hạn “có phần tử xuất hiện quá nửa số lần không?”, đầu ra chỉ có đúng hoặc sai. Không nên gọi một câu trả lời sai là “gần đúng” chỉ vì thuật toán chạy nhanh.

## 3. Hai loại thuật toán ngẫu nhiên thường gặp

### 3.1. Las Vegas: không đánh đổi tính đúng để lấy tốc độ

Thuật toán Las Vegas luôn cho kết quả đúng khi kết thúc; yếu tố ngẫu nhiên ảnh hưởng đến chi phí chạy.

Ví dụ quen thuộc là quicksort chọn pivot ngẫu nhiên:

1. Chọn một pivot ngẫu nhiên trong đoạn đang xét.
2. Phân hoạch các phần tử quanh pivot.
3. Sắp xếp đệ quy các phần.

Tính đúng đến từ phép phân hoạch và lập luận quy nạp, không phụ thuộc pivot có “may mắn” hay không. Trong mô hình chuẩn, quicksort ngẫu nhiên có thời gian kỳ vọng `O(n log n)`, nhưng vẫn có đường chạy `O(n²)`. Việc xử lý phần tử bằng nhau, độ sâu đệ quy và chi phí hằng số còn phụ thuộc cách cài đặt.

Điểm cần đọc đúng:

- Kỳ vọng được lấy theo các lựa chọn ngẫu nhiên, với một dữ liệu vào cố định.
- “Kỳ vọng nhanh” không có nghĩa mọi seed đều nhanh.
- Một đáp án luôn đúng vẫn có thể nhận **TLE** nếu đường chạy vượt thời gian.
- Đặt hạn mức chạy rồi trả một kết quả chưa hoàn tất làm thay đổi bảo đảm. Không thể giữ nhãn “luôn trả đáp án đúng” nếu có thể trả một đáp án đoán.

### 3.2. Monte Carlo: chi phí được khống chế, chấp nhận xác suất sai

Thuật toán Monte Carlo thường có ngân sách tính toán định trước nhưng có thể trả lời sai. Điều quan trọng là xác suất sai phải được phân tích, không chỉ được mô tả bằng câu “rất hiếm”.

Phải chỉ rõ:

- Sai theo một phía hay hai phía?
- Cận xác suất áp dụng cho mỗi truy vấn hay cho cả chương trình?
- Cần những giả định nào về cách lấy mẫu?
- Có thể giảm sai số bằng lặp lại không, và phải tổng hợp các lần lặp thế nào?

Một chương trình dùng ngẫu nhiên nhưng không có phân tích sai số chưa tự trở thành lời giải Monte Carlo với bảo đảm hữu ích.

## 4. Ví dụ có chứng minh: lấy mẫu tìm phần tử đa số

### 4.1. Bài toán

Cho mảng `a` gồm `n ≥ 1` số nguyên. Phần tử đa số là giá trị xuất hiện **nhiều hơn** `n/2` lần.

Ta xét một cách giải để minh họa xác suất:

1. Chọn ngẫu nhiên đều một vị trí trong mảng.
2. Đếm chính xác số lần giá trị tại vị trí đó xuất hiện.
3. Nếu số lần lớn hơn `n/2`, trả về “có”.
4. Lặp `k ≥ 1` lần, mỗi lần chọn vị trí độc lập, cho phép chọn lại vị trí cũ.
5. Nếu chưa tìm thấy, trả về “không”.

Mã giả:

```text
has_majority(a, k):
    repeat k times:
        j = random_uniform_integer(0, n - 1)
        count = số vị trí i có a[i] = a[j]
        if count > n / 2:
            return true
    return false
```

Ở đây, điều kiện được hiểu theo số thực “quá một nửa”, hoặc cài bằng `count > n / 2` với phép chia nguyên cho `n` không âm.

### 4.2. Phân tích tính đúng và sai số

Nếu không có phần tử đa số, phép đếm chính xác không bao giờ xác nhận nhầm. Đầu ra “có” **luôn đúng**.

Nếu có phần tử đa số chiếm tỷ lệ `p > 1/2`, một lần lấy mẫu bỏ lỡ nó với xác suất `1 - p < 1/2`.

Với `k` lần chọn độc lập:

```text
P(trả "không" dù có đa số) = (1 - p)^k < 2^(-k).
```

Ví dụ, với `k = 30`, xác suất bỏ sót nhỏ hơn `2^(-30)`, xấp xỉ `9,32 × 10^(-10)` cho một lần gọi, dưới đúng các giả định trên.

Đây là sai số một phía: có thể âm tính giả, nhưng không có dương tính giả.

Không cần dùng bỏ phiếu đa số trên các lần thử. Chỉ cần **một lần xác nhận thành công** là đủ, vì xác nhận dựa trên việc đếm thật.

### 4.3. Tại sao ví dụ này không phải mẹo heuristic?

Ta biết rõ:

- Khi nào đầu ra chắc chắn đúng.
- Khi nào có thể sai.
- Công thức xác suất sai.
- Chi phí `O(kn)` thời gian và `O(1)` bộ nhớ phụ ngoài mảng.

Cận này không đến từ việc “thử trên nhiều test thấy ổn”. Nó đến từ lập luận cho mọi mảng cố định thỏa điều kiện.

Dù vậy, đây chủ yếu là ví dụ học tập: bài tìm đa số có cách tất định tuyến tính như Boyer–Moore kèm bước đếm xác minh. Khi có cách chính xác `O(n)` đơn giản, thêm ngẫu nhiên và `k` lượt quét thường không phải lựa chọn tốt.

### 4.4. Lặp lại không tự động giảm mọi loại sai số

Công thức trên phụ thuộc tính độc lập giữa các lần lấy mẫu. Nếu luôn chọn lại cùng một vị trí thì thực chất chỉ có một phép thử.

Tương tự, nếu khởi tạo lại bộ sinh bằng cùng seed trước mỗi lần chạy, các lần chạy có thể trùng nhau. Không được lấy xác suất sai của một lần rồi tự nâng lên lũy thừa.

Với thuật toán hai phía, quy tắc tổng hợp có thể là bỏ phiếu đa số và cần một chứng minh khác. Không được sao chép quy tắc “thấy một kết quả thành công thì nhận” khi chưa có bước xác nhận chắc chắn.

## 5. Ví dụ heuristic: xáo trộn rồi chọn tham lam

### 5.1. Bài toán tối ưu hóa

Cho các trọng lượng nguyên dương `w[0..n-1]` và sức chứa nguyên không âm `B`. Mỗi vật được chọn nhiều nhất một lần. Cần tối đa hóa:

```text
S = tổng trọng lượng các vật được chọn
với S ≤ B.
```

Đây là bài tối đa hóa tổng tập con không vượt sức chứa. Một heuristic đơn giản:

1. Chọn một thứ tự duyệt vật.
2. Duyệt theo thứ tự đó; vật nào còn vừa thì lấy.
3. Lặp lại với nhiều thứ tự ngẫu nhiên.
4. Giữ nghiệm hợp lệ có tổng lớn nhất đã thấy.

Heuristic bảo đảm tính hợp lệ nếu cài đặt đúng. Tuy nhiên, việc ngẫu nhiên hóa thứ tự không tự chứng minh rằng số lượt thử hữu hạn sẽ tìm thấy tối ưu.

### 5.2. Một phản ví dụ rất nhỏ

Với `B = 10` và các vật `[1, 10]`:

| Thứ tự | Diễn biến | Tổng |
|---|---|---:|
| `[1, 10]` | Lấy 1, vật 10 không còn vừa | 1 |
| `[10, 1]` | Lấy 10, vật 1 không còn vừa | 10 |

Cả hai đầu ra đều hợp lệ. Chỉ đầu ra thứ hai tối ưu.

Nếu thay 10 bằng số nguyên lớn `B`, một lượt tham lam theo thứ tự `[1, B]` chỉ đạt tỷ lệ `1/B` so với tối ưu. Vì vậy, riêng quy tắc “còn vừa thì lấy” với thứ tự tùy ý không có bảo đảm hệ số hằng cho mọi đầu vào.

Nhiều lần thử thường giúp, nhưng cần phân tích xác suất thành công trên đúng lớp dữ liệu trước khi đưa ra lời hứa.

### 5.3. Vì sao không thể mượn cận 2^(-k) từ ví dụ đa số?

Xét `m` vật trọng lượng 1 và một vật trọng lượng `B`, với `B > m ≥ 1`.

Trong một hoán vị ngẫu nhiên đều:

- Nếu vật `B` đứng đầu, heuristic đạt tối ưu `B`.
- Nếu một vật 1 đứng trước, vật `B` không thể được chọn; thuật toán cuối cùng chỉ đạt `m`.
- Xác suất đạt tối ưu trong một lượt là `1/(m+1)`, không phải ít nhất `1/2`.

Với `k` hoán vị độc lập, xác suất không lần nào đạt tối ưu là:

```text
(1 - 1/(m+1))^k.
```

Đây là công thức cho **họ đầu vào vừa mô tả**, không phải cận chung cho mọi trường hợp của bài toán.

Khi `m` lớn, vài chục lượt thử chưa chắc đủ. Việc lặp lại chỉ khuếch đại xác suất thành công mà ta thực sự có, không tạo ra một cận tốt từ hư không.

### 5.4. Cài đặt C++17 có ngân sách và seed rõ ràng

Chương trình dưới đây là một bộ thử heuristic, không phải lời giải chính xác cho mọi giới hạn.

Quy ước đầu vào:

- Dòng đầu: `n B R seed`.
- Dòng sau: `n` trọng lượng nguyên dương.
- `R ≥ 0` là số lượt xáo trộn thêm; chương trình luôn thử thứ tự gốc trước.
- `n` vừa kiểu `int`, `B` và các trọng lượng vừa `long long`; ngân sách `R × n` phải phù hợp thời gian chạy.

Đầu ra: tổng tốt nhất tìm được, số vật, rồi các chỉ số 1-based của nghiệm đó.

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <random>
#include <utility>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, R;
    long long B;
    uint64_t seed;
    if (!(cin >> n >> B >> R >> seed)) return 0;

    vector<long long> w(n);
    for (auto &x : w) cin >> x;

    vector<int> order(n);
    iota(order.begin(), order.end(), 0);
    mt19937_64 rng(seed);

    long long best = 0;
    vector<int> best_ids;

    auto evaluate = [&]() {
        long long current = 0;
        vector<int> chosen;
        for (int id : order) {
            // Tránh tính current + w[id] trước khi kiểm tra tràn số.
            if (w[id] <= B - current) {
                current += w[id];
                chosen.push_back(id + 1);
            }
        }
        if (current > best) {
            best = current;
            best_ids = move(chosen);
        }
    };

    evaluate();  // Mốc tất định, kể cả khi R = 0.
    for (int trial = 0; trial < R && best < B; ++trial) {
        shuffle(order.begin(), order.end(), rng);
        evaluate();
    }

    cout << best << '\n';
    cout << best_ids.size() << '\n';
    for (int id : best_ids) cout << id << ' ';
    cout << '\n';
}
```

Các bảo đảm thực sự của mã:

- `current ≤ B` được duy trì sau mỗi lần thêm vật.
- Mỗi chỉ số xuất hiện tối đa một lần trong một lượt.
- Nghiệm tốt nhất đã thấy không bị thay bằng nghiệm tệ hơn.
- Nếu `best == B`, đã đạt tối ưu vì không nghiệm nào được phép vượt `B`.
- Nếu `best < B`, chưa có chứng chỉ tối ưu. Thậm chí có thể không tồn tại tập con đạt đúng `B`.
- Chi phí tối đa `O((R+1)n)` thời gian, `O(n)` bộ nhớ phụ.
- Cùng đầu vào, seed, chương trình và môi trường thư viện giúp tái hiện kết quả. Không nên hứa rằng `std::shuffle` cho cùng hoán vị giữa mọi cách triển khai thư viện C++.

Ví dụ tất định để kiểm tra nhánh cơ sở:

```text
Input
2 10 0 42
1 10

Output
1
1
1
```

Đầu ra này cố ý không tối ưu. Nó cho thấy “chương trình chạy đúng quy tắc heuristic” và “giải đúng bài yêu cầu tối ưu” là hai điều khác nhau.

## 6. Thuật toán xấp xỉ có chứng minh khác heuristic ra sao?

Trong bài tối đa hóa có giá trị tối ưu `OPT > 0`, một bảo đảm kiểu:

```text
ALG ≥ α × OPT, với 0 < α ≤ 1,
```

cho biết nghiệm trả về không thấp hơn một tỷ lệ đã xác định của tối ưu. Với bài tối thiểu hóa, một cách viết quen thuộc là `ALG ≤ ρ × OPT`, với `ρ ≥ 1`.

Đó là bảo đảm của thuật toán xấp xỉ nếu đã có chứng minh và các giả thiết được nêu đầy đủ. Với thuật toán ngẫu nhiên, phải nói rõ cận áp dụng cho:

- Mọi lần chạy.
- Giá trị kỳ vọng.
- Hay với xác suất ít nhất một mức nào đó.

Một heuristic có thể về sau được chứng minh một cận và khi ấy có thêm bảo đảm lý thuyết. Không nên xem “heuristic” là nhãn vĩnh viễn của một đoạn mã.

Ngược lại, “chạy 1.000 test và trung bình đạt 98%” không chứng minh hệ số 0,98 cho mọi đầu vào. Chất lượng thực nghiệm phụ thuộc bộ dữ liệu, ngân sách và cách đo.

## 7. Chọn cách giải theo ràng buộc và hệ thống chấm

Trước khi thêm ngẫu nhiên, hãy viết ra “hợp đồng” của lời giải:

| Kiểu bài | Cần bảo đảm | Hướng ưu tiên |
|---|---|---|
| Chấm kết quả chính xác | Đúng trên mọi test trong giới hạn | Thuật toán chính xác; ngẫu nhiên chỉ khi phân tích phù hợp |
| Cho phép xác suất sai | Sai số nằm trong mức chấp nhận được | Monte Carlo với cận rõ ràng |
| Bài xây dựng, mọi nghiệm hợp lệ đều nhận | Thỏa toàn bộ điều kiện | Ngẫu nhiên có xác minh nghiệm; phân tích khả năng tìm thấy và thời gian |
| Tối ưu hóa chấm điểm | Nghiệm hợp lệ, điểm càng tốt càng tốt | Heuristic, tìm kiếm cục bộ, nhiều lần khởi động |
| Yêu cầu hệ số xấp xỉ | Đáp ứng đúng cận chất lượng | Thuật toán có chứng minh tương ứng |

Một số câu hỏi cụ thể:

1. `n`, miền giá trị và số truy vấn có cho phép thuật toán chính xác không?
2. Có thể kiểm tra nghiệm nhanh hơn việc tìm nghiệm không?
3. Bước ngẫu nhiên ảnh hưởng tính đúng, chất lượng hay chỉ thời gian?
4. Đã có cận sai số hoặc thời gian kỳ vọng chưa?
5. Nếu bị ngắt vì hết ngân sách, chương trình còn đầu ra hợp lệ không?

Với bài tổng tập con ở trên, nếu `B` đủ nhỏ thì quy hoạch động theo sức chứa có thể giải chính xác trong `O(nB)` thời gian và `O(B)` bộ nhớ. Nếu `n` nhỏ nhưng trọng lượng lớn, có thể xét chia đôi tập và ghép các tổng. Phải so sánh các hướng chính xác với giới hạn trước khi chọn heuristic.

Một nghiệm “gần đúng” không phải lối thoát mặc định khi chưa tìm ra thuật toán chính xác.

## 8. Quản lý rủi ro trong lời giải ngẫu nhiên

### 8.1. Nhiều truy vấn làm thay đổi ngân sách sai số

Nếu mỗi truy vấn có xác suất sai không quá `ε`, với `Q` truy vấn, bất đẳng thức hợp cho:

```text
P(có ít nhất một truy vấn sai) ≤ Q × ε.
```

Cận này không cần các truy vấn độc lập. Độc lập chỉ cần khi dùng các công thức nhân xác suất phù hợp.

Ví dụ, nếu muốn cận toàn bộ không quá `δ`, cần phân bổ sai số từng truy vấn đủ nhỏ, chẳng hạn `ε ≤ δ/Q`. Một cận nhỏ cho một lần gọi chưa tự đủ cho hàng triệu lần gọi.

### 8.2. Seed là công cụ gỡ lỗi, không phải chứng minh

- Khi kiểm thử, lưu seed và dữ liệu vào gây lỗi.
- Không khởi tạo lại bộ sinh trong vòng lặp bằng cùng seed.
- Dùng phép phân phối đều hoặc phép xáo trộn chuẩn thay vì tùy tiện lấy phần dư nếu cần mô hình đều chính xác.
- Không tìm một seed vượt vài test rồi xem seed ấy là lời giải.
- Không sửa seed để che một phản ví dụ; hãy sửa thuật toán hoặc nêu đúng giới hạn của nó.

Các chứng minh xác suất thường dùng mô hình lựa chọn ngẫu nhiên lý tưởng. Bộ sinh giả ngẫu nhiên là một cách triển khai thực tế; nó không khiến mọi chuỗi số sinh ra trở thành độc lập hoàn hảo theo nghĩa toán học.

### 8.3. Lặp ngẫu nhiên cũng phải có giới hạn

Vòng lặp “thử đến khi tìm thấy” có thể không kết thúc nếu không có nghiệm, hoặc rất chậm nếu xác suất thành công quá thấp.

Nếu dùng ngân sách số lượt hoặc thời gian, cần quyết định trước:

- Giữ nghiệm hợp lệ tốt nhất như thế nào?
- Có lời giải dự phòng không?
- Khi chưa tìm được, đầu ra nào được phép?
- Ngân sách có tính cả đọc dữ liệu, kiểm tra và in kết quả không?

Không được trả một giá trị tùy ý rồi gọi đó là “xác suất lỗi nhỏ”.

## 9. Kiểm thử để hiểu đúng loại bảo đảm

### 9.1. Test nhỏ có đáp án chính xác

Với heuristic chọn tập con, lấy `n` đủ nhỏ và vét cạn `2^n` tập con để tìm `OPT`. So sánh từng nghiệm heuristic với đáp án chuẩn.

Đo riêng:

- Tỷ lệ nghiệm hợp lệ.
- Tỷ lệ tìm đúng tối ưu.
- Khoảng hụt `OPT - best`.
- Tỷ lệ `best/OPT` khi `OPT > 0`.
- Thời gian chạy.

Với `OPT = 0`, không tính tỷ lệ bằng cách chia cho 0; ghi nhận riêng hoặc dùng khoảng hụt.

### 9.2. Bộ test có chủ đích

Cho ví dụ tập con, nên có:

- `B = 0`: nghiệm rỗng có tổng 0.
- Mọi vật đều lớn hơn `B`: chỉ có thể chọn rỗng.
- Một vật vừa khít `B` và nhiều vật nhỏ đứng trước.
- Nhiều trọng lượng bằng nhau.
- Không có tập con nào đạt `B`.
- Trọng lượng rất lớn: kiểm tra phép cộng và kiểu dữ liệu.

Cho ví dụ đa số, nên có:

- `n = 1`.
- Tất cả giá trị giống nhau.
- Một giá trị xuất hiện đúng một nửa: không phải đa số.
- Một giá trị chỉ hơn một nửa đúng một phần tử.
- Không có đa số, kể cả khi có nhiều giá trị lặp.

### 9.3. Đánh giá trên nhiều seed và cùng ngân sách

Đối với heuristic, báo cáo cả kết quả tốt, trung vị và kém trên cùng bộ test với nhiều seed, thay vì chỉ khoe lần tốt nhất.

Khi so sánh hai phương pháp, giữ thời gian hoặc số phép đánh giá ở mức tương đương. Phương pháp thử gấp 100 lần không thể được kết luận tốt hơn chỉ vì đầu ra tốt hơn.

Với Monte Carlo có sai số cực nhỏ, không thấy lỗi sau vài nghìn lần chạy không thể xác nhận cận lý thuyết cực nhỏ. Chứng minh và kiểm thử có vai trò bổ sung nhau.

### 9.4. Đọc kết quả từ hệ thống chấm

- **WA:** có thể là bug, mô hình xác suất sai, hoặc heuristic chưa đạt yêu cầu chính xác. Tách ba khả năng này trước.
- **TLE:** kiểm tra trường hợp xấu, số lần thử, chi phí xác minh và độ sâu đệ quy.
- **Điểm thấp:** so với mốc tất định và nghiệm chuẩn trên test nhỏ; cải thiện chất lượng trong cùng ngân sách.
- **AC:** xác nhận chương trình vượt bộ test của hệ thống, không thay cho chứng minh tối ưu hoặc chứng minh xác suất.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Quicksort chọn pivot ngẫu nhiên trả đúng thứ tự nhưng có thể chạy lâu. Đây có phải heuristic chỉ vì có ngẫu nhiên không?
2. Một chương trình chọn ngẫu nhiên một tập con, tính tổng chính xác, rồi nhận tập đó nếu tổng không vượt `B`. Việc xác minh này chứng minh được điều gì?
3. Trong ví dụ đa số, `k = 20`. Cận xác suất âm tính giả cho một lần gọi là bao nhiêu?
4. Với 99 vật trọng lượng 1, một vật trọng lượng 1.000 và `B = 1.000`, xác suất một lượt xáo trộn tham lam đạt tối ưu là bao nhiêu? Nếu có 50 lượt độc lập thì xác suất tất cả đều bỏ lỡ tối ưu là bao nhiêu? Chỉ tính 50 lượt này, không tính lượt thứ tự gốc.
5. Một heuristic đạt 99% tối ưu trên 10.000 test ngẫu nhiên. Có được khẳng định hệ số xấp xỉ 0,99 cho mọi đầu vào không?
6. Một thuật toán lấy mẫu được chạy lại 30 lần, nhưng mỗi lần đều khởi tạo cùng seed và cùng dữ liệu. Có thể áp dụng cận lỗi lũy thừa 30 không?

### Tự đối chiếu

1. Không. Trong mô hình đã nêu, đây là thuật toán Las Vegas: ngẫu nhiên ảnh hưởng chi phí, không làm sai kết quả.
2. Chứng minh tính hợp lệ về sức chứa. Còn phải kiểm tra mỗi vật dùng tối đa một lần; chưa chứng minh tổng đạt tối ưu.
3. Nhỏ hơn `2^(-20)`, xấp xỉ `9,54 × 10^(-7)`, nếu chọn độc lập, đều và xác minh bằng đếm chính xác.
4. Một lượt thành công với xác suất `1/100`. Cả 50 lượt bỏ lỡ với xác suất `(99/100)^50 ≈ 0,605`. Nhiều lượt nhưng khả năng bỏ lỡ vẫn khoảng 60,5%.
5. Không. Đây là số liệu thực nghiệm trên bộ test đã chọn, không phải bảo đảm cho mọi đầu vào.
6. Không. Các đường chạy có thể hoàn toàn giống nhau, nên việc lặp chưa cung cấp các phép thử độc lập.

## Kết luận

Trước khi nộp một lời giải, hãy hoàn thành câu này:

> “Nguồn ngẫu nhiên ảnh hưởng đến ___; điều tôi chứng minh được là ___; điều tôi mới kiểm tra thực nghiệm là ___.”

Thuật toán ngẫu nhiên không nhất thiết gần đúng. Heuristic không nhất thiết ngẫu nhiên. Sự khác biệt quan trọng nằm ở **bảo đảm mà bạn thật sự có**, và bảo đảm đó có đáp ứng kiểu chấm trong giới hạn thời gian, bộ nhớ hay không.
