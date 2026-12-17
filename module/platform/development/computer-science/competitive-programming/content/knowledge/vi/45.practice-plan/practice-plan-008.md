# Xây dựng sổ tay mẫu tư duy, phản ví dụ và lỗi thường gặp

## 1. Sổ tay cần giúp bạn làm gì?

Trong luyện thi lập trình, giải xong một bài chưa có nghĩa là lần sau bạn sẽ nhận ra cùng ý tưởng trong một đề khác. Một sổ tay hữu ích phải giúp bạn rút ngắn ba khoảng thời gian:

1. Từ đọc đề và ràng buộc đến chọn được hướng giải có cơ sở.
2. Từ có ý tưởng đến cài đặt đúng trong giới hạn thời gian, bộ nhớ.
3. Từ nhận kết quả sai trên hệ thống chấm đến tìm được giả định hoặc dòng xử lý sai.

Vì vậy, đừng biến sổ tay thành kho chép lời giải. Đơn vị ghi chép nên là **một quyết định có thể tái sử dụng**, chẳng hạn:

- Khi nào tổng tiền tố biến câu hỏi về đoạn con thành câu hỏi về hai đầu mút?
- Vì sao phải truy vấn tần suất trước khi thêm trạng thái hiện tại?
- Một phản ví dụ nào bác bỏ việc dùng hai con trỏ khi có số âm?
- Nếu đáp án đếm số đoạn con, kiểu số cần chứa tối đa bao nhiêu?

Một mục tốt có thể rất ngắn, nhưng phải nói rõ **khi dùng được, vì sao đúng và khi nào không dùng được**.

### Kết quả cần đạt sau bài học

Bạn có thể:

- Chuyển một bài đã giải thành mục ghi chép về mẫu tư duy, thay vì chỉ lưu mã nguồn.
- Tạo phản ví dụ nhỏ, có đầu vào và đáp án chính xác.
- Phân loại lỗi và ghi cách ngăn lỗi tái diễn.
- Dùng sổ tay để ôn chủ động, kiểm tra khả năng nhận dạng và điều chỉnh lộ trình luyện tập.

## 2. Tổ chức theo quyết định, không chỉ theo tên thuật toán

Chỉ tạo các mục “tham lam”, “quy hoạch động”, “đồ thị” thường chưa đủ. Khi đọc đề mới, bạn chưa biết nó thuộc mục nào. Hãy bổ sung cách tra cứu theo tín hiệu của bài toán.

| Tín hiệu nhìn thấy | Câu hỏi phải đặt ra | Hướng có thể xem xét |
|---|---|---|
| Nhiều câu hỏi về tổng đoạn trên mảng không đổi | Có biểu diễn bằng hiệu hai tổng tiền tố được không? | Tổng tiền tố |
| Tìm ngưỡng nhỏ nhất thỏa điều kiện | Điều kiện có đơn điệu theo ngưỡng không? | Tìm kiếm nhị phân trên đáp án |
| Đếm đoạn con có tổng bằng một giá trị | Có thể đếm các tổng tiền tố trước đó phù hợp không? | Tổng tiền tố và bảng tần suất |
| Mỗi bước muốn chọn phương án tốt nhất hiện tại | Có chứng minh được lựa chọn đó không làm mất nghiệm tối ưu không? | Tham lam, nếu chứng minh được |
| Một vị trí bị xử lý lại qua nhiều nhánh | Những thông tin nào quyết định hoàn toàn phần còn lại? | Trạng thái quy hoạch động |

Các tín hiệu này chỉ là **gợi ý để kiểm tra**, không phải luật nhận dạng chắc chắn. Có từ “nhỏ nhất” không đồng nghĩa với tìm kiếm nhị phân; có “đoạn con” không đồng nghĩa với hai con trỏ.

Bạn có thể tổ chức sổ tay như sau, trên giấy hoặc trong công cụ ghi chú:

```text
Chỉ mục
  - Theo tín hiệu và ràng buộc
  - Theo mẫu tư duy
  - Theo lỗi hay tái phạm

Mẫu tư duy
  - M01: Đếm cặp tổng tiền tố bằng bảng tần suất
  - M02: Tìm ngưỡng bằng điều kiện đơn điệu

Phản ví dụ
  - P01: Số âm phá quy tắc co cửa sổ theo tổng

Lỗi
  - E01: Quên trạng thái tiền tố rỗng
  - E02: Thêm trạng thái trước khi truy vấn
  - E03: Tràn số trước phép gán
```

Mỗi mục nên có mã ngắn để liên kết với nhau. Không cần tạo ba bản sao của một lời giải: mục mẫu tư duy có thể dẫn đến phản ví dụ và lỗi liên quan.

Nếu lưu đề hoặc lời giải của người khác, ghi nguồn riêng với phần kết luận do bạn tự viết. Sau này bạn cần biết một nhận xét là điều đã tự chứng minh, điều đã kiểm thử, hay điều mới đọc và chưa hiểu đủ.

## 3. Mẫu ghi một “mẫu tư duy”

Mẫu tư duy không phải đoạn mã để dán. Nó là một chuỗi biến đổi từ bài toán ban đầu đến một cách giải có thể chứng minh và cài đặt.

Dùng khung sau cho mỗi mục quan trọng:

```text
Mã và tên:
Bài toán hạt nhân: Một câu nêu việc cần tính hoặc tối ưu.
Tín hiệu: Chi tiết nào của đề khiến mình nghĩ đến hướng này?
Điều kiện áp dụng: Giả định nào thực sự cần?
Biến đổi chính: Công thức, cách mô hình hóa hoặc trạng thái.
Bất biến / lý do đúng: Điều gì luôn đúng trong quá trình xử lý?
Độ phức tạp: Thời gian, bộ nhớ và đối chiếu với ràng buộc.
Cài đặt dễ sai: Chỉ số, thứ tự cập nhật, kiểu số...
Phản ví dụ và kiểm thử: Đầu vào, đáp án, giả định bị kiểm tra.
Tự kiểm tra: Một câu hỏi hoặc biến thể để giải khi đóng sổ.
```

Không phải lần nào cũng điền dài mọi dòng. Tuy nhiên, nếu bỏ điều kiện áp dụng và lý do đúng, mục ghi chép dễ trở thành một công thức bị dùng sai.

### Phân biệt ba mức hiểu

- **Nhớ tên:** “Bài này dùng tổng tiền tố.”
- **Nhớ thao tác:** “Tính tổng rồi tra bảng tần suất.”
- **Hiểu cơ chế:** “Mỗi đoạn có tổng bằng K tương ứng với một cặp tiền tố có hiệu K; chỉ đếm tiền tố ở bên trái nên phải tra trước khi thêm.”

Sổ tay cần đưa bạn đến mức thứ ba. Nếu chưa giải thích được cơ chế, hãy đánh dấu “chưa vững”, kể cả khi mã đã được chấp nhận.

## 4. Một mục hoàn chỉnh: đếm đoạn con có tổng bằng K

Ta dùng một bài cụ thể để thấy cách kết nối mẫu tư duy, phản ví dụ và lỗi.

### 4.1. Đề bài hạt nhân

Cho mảng số nguyên `a` có `n` phần tử. Đếm số **đoạn con liên tiếp, không rỗng** có tổng bằng `K`.

Giả sử:

- `1 ≤ n ≤ 200 000`.
- `|a[i]| ≤ 10^9`, có thể có số âm và số 0.
- `|K| ≤ 10^9`.
- Đầu vào gồm `n K`, tiếp theo là `n` số nguyên.
- Đầu ra là số đoạn con thỏa mãn.

Ví dụ:

```text
Input
3 1
1 -1 1

Output
3
```

Ba đoạn là phần tử đầu, phần tử cuối và cả mảng.

### 4.2. Nhận dạng và loại một hướng không hợp lệ

Mảng có đến 200 000 phần tử nên duyệt mọi cặp đầu mút có thể tạo gần 20 tỷ đoạn cần xét. Đây không phải hướng phù hợp cho giới hạn thi thông thường; vẫn phải đối chiếu với thời gian thực tế của đề.

Quy tắc “nếu tổng cửa sổ lớn hơn K thì bỏ phần tử bên trái” không an toàn khi có số âm. Một phần tử âm xuất hiện sau có thể kéo tổng giảm trở lại.

Điều nên ghi không phải “đoạn con thì dùng hai con trỏ”, mà là:

> Muốn điều chỉnh cửa sổ theo tổng, phải kiểm tra tính đơn điệu của tổng khi dịch từng đầu mút. Số âm làm mất tính chất thường được dùng ở mảng số dương.

### 4.3. Biến đổi về tổng tiền tố

Đặt:

- `P[0] = 0`.
- `P[r] = a[0] + ... + a[r - 1]` với `1 ≤ r ≤ n`.

Đoạn `a[l..r-1]` có tổng:

```text
P[r] - P[l]
```

Muốn tổng bằng `K`, cần:

```text
P[l] = P[r] - K, với 0 ≤ l < r.
```

Khi xét một đầu phải `r`, chỉ cần biết có bao nhiêu tổng tiền tố trước đó bằng `P[r] - K`.

**Tín hiệu nhận dạng:** Câu hỏi đếm các đoạn có thể chuyển thành câu hỏi đếm các cặp trạng thái tiền tố. Ta không cần giữ từng đoạn riêng lẻ, chỉ cần giữ số lần xuất hiện của từng tổng.

### 4.4. Bất biến và thứ tự cập nhật

Trước khi xử lý `P[r]`, bảng `freq` chứa đúng số lần xuất hiện của:

```text
P[0], P[1], ..., P[r - 1]
```

Thứ tự bắt buộc:

1. Cộng `freq[P[r] - K]` vào đáp án.
2. Sau đó mới tăng `freq[P[r]]`.

Khởi tạo `freq[0] = 1` để biểu diễn tiền tố rỗng `P[0]`.

**Vì sao đúng?**

- Mỗi tổng tiền tố trước đó có giá trị `P[r] - K` tạo ra đúng một đoạn không rỗng kết thúc tại `r - 1`.
- Không có đoạn không hợp lệ, vì các tiền tố trong bảng đều có chỉ số nhỏ hơn `r`.
- Mỗi đoạn được đếm đúng một lần, tại đầu phải của nó.
- Thêm `P[r]` sau truy vấn duy trì bất biến cho vòng tiếp theo.

Đây là phần quan trọng nhất để nhớ. Mã nguồn chỉ là cách thể hiện bất biến đó.

### 4.5. Cài đặt minh họa C++17

```cpp
#include <iostream>
#include <unordered_map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long K;
    cin >> n >> K;

    unordered_map<long long, long long> freq;
    freq[0] = 1;

    long long prefix = 0;
    long long answer = 0;

    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        prefix += x;

        auto it = freq.find(prefix - K);
        if (it != freq.end()) {
            answer += it->second;
        }

        ++freq[prefix];
    }

    cout << answer << '\n';
    return 0;
}
```

Với bảng băm, thời gian kỳ vọng là `O(n)`, bộ nhớ `O(n)`. Không nên ghi “luôn O(n)”: thao tác bảng băm có thể suy giảm trong trường hợp xấu. Nếu cần bảo đảm theo trường hợp xấu, có thể dùng `std::map` với thời gian `O(n log n)` và bộ nhớ `O(n)`.

Về kiểu số:

- Trị tuyệt đối của một tổng tiền tố không vượt `200 000 × 10^9 = 2 × 10^14`.
- Số đoạn con tối đa là `n(n + 1)/2`.
- Khi `n = 200 000`, số này bằng `20 000 100 000`.

Các giá trị trên vượt khả năng của số nguyên có dấu 32 bit nhưng nằm trong phạm vi của `long long` trong C++17. Bảng tần suất cũng dùng khóa đủ rộng cho tổng tiền tố.

### 4.6. Bảng kiểm thử gắn với ý nghĩa

| Mảng | K | Đáp án | Điều muốn kiểm tra |
|---|---:|---:|---|
| `[5]` | 5 | 1 | Có tính đoạn bắt đầu ở phần tử đầu không? |
| `[0]` | 0 | 1 | Có đếm nhầm đoạn rỗng không? |
| `[0, 0]` | 0 | 3 | Có giữ tần suất, thay vì chỉ giữ sự tồn tại không? |
| `[2, -1]` | 1 | 1 | Có dùng sai quy tắc co cửa sổ không? |
| `[1, -1, 1]` | 1 | 3 | Có đếm đầy đủ các đầu trái không? |
| `[2, 2]` | 1 | 0 | Có xử lý đúng khi không có đáp án không? |

Bổ sung ca lớn gồm 200 000 số 0, `K = 0`, với đáp án `20 000 100 000` để kiểm tra kiểu số của đáp án. Ca này không thay thế các ca nhỏ: mỗi nhóm kiểm tra một loại sai khác nhau.

### 4.7. Rút gọn thành mục tra cứu

Sau khi hiểu đầy đủ, phần thường tra cứu chỉ cần:

```text
M01 — Đếm đoạn bằng hiệu tiền tố
Dùng khi: cần đếm đoạn tổng K, có cả số âm.
Biến đổi: P[r] - P[l] = K => P[l] = P[r] - K.
Bất biến: freq chỉ chứa P[0..r-1] trước truy vấn.
Thứ tự: freq[0]=1; tra prefix-K; rồi thêm prefix.
Chi phí: O(n) kỳ vọng với bảng băm, O(n) bộ nhớ.
Bẫy: quên tiền tố rỗng; thêm trước khi tra; dùng set; tràn số.
Kiểm tra: [5],K=5 => 1; [0],K=0 => 1; [0,0],K=0 => 3.
Câu hỏi đóng sổ: Vì sao cần tần suất thay vì chỉ biết đã xuất hiện?
```

Giữ phần diễn giải chi tiết để đọc khi cần, nhưng để phần tra nhanh ở đầu mục.

## 5. Viết phản ví dụ để sửa một niềm tin sai

Một phản ví dụ không chỉ là “test khiến chương trình sai”. Nó cần chỉ ra **mệnh đề nào bị bác bỏ**.

Khung ghi:

```text
Mệnh đề đang tin:
Đầu vào nhỏ:
Đáp án đúng và cách tính:
Cách nghĩ / chương trình sai cho kết quả gì:
Bước đầu tiên mất tính đúng:
Kết luận mới, có giới hạn áp dụng rõ ràng:
```

### 5.1. Phản ví dụ về hai con trỏ

**Mệnh đề sai:** Khi tổng hiện tại lớn hơn K, luôn có thể bỏ phần tử trái mà không bỏ lỡ đoạn hợp lệ kết thúc về sau.

**Đầu vào:** `a = [2, -1]`, `K = 1`.

**Đáp án đúng:** 1, vì cả mảng có tổng bằng 1.

**Diễn tiến sai:**

1. Đọc 2, tổng bằng 2 và lớn hơn 1.
2. Bỏ 2 khỏi cửa sổ.
3. Đọc -1, cửa sổ còn lại không thể khôi phục đoạn `[2, -1]`.

**Kết luận:** Không dùng quy tắc co theo tổng này cho mảng có số âm nếu chưa có một lập luận khác bảo đảm đúng. Phản ví dụ bác bỏ quy tắc cụ thể, không phải mọi thuật toán có hai chỉ số.

### 5.2. Phản ví dụ về thứ tự cập nhật

**Mệnh đề sai:** Có thể thêm tiền tố hiện tại trước hoặc sau truy vấn mà không thay đổi kết quả.

**Đầu vào:** `a = [0]`, `K = 0`.

- Ban đầu `freq[0] = 1`.
- Nếu thêm trước, `freq[0]` thành 2.
- Truy vấn sau đó cộng 2, trong khi chỉ có một đoạn không rỗng.

Phần đếm thừa tương ứng với cặp chỉ số tiền tố trùng nhau, tức đoạn rỗng.

**Kết luận:** Nếu đề chỉ cho phép đoạn không rỗng, bảng ở thời điểm truy vấn phải chỉ chứa các tiền tố có chỉ số nhỏ hơn chỉ số hiện tại.

### 5.3. Cách thu nhỏ một ca sai

Khi tìm được một đầu vào lớn khiến chương trình sai:

1. Giữ lại đầu vào ban đầu để có thể tái hiện.
2. Thử bỏ từng phần không cần thiết, nhưng vẫn giữ đầu vào hợp lệ.
3. Giảm độ lớn giá trị hoặc số phần tử, mỗi lần chỉ đổi một yếu tố.
4. Sau mỗi thay đổi, tính lại đáp án chuẩn và kiểm tra lỗi còn xảy ra không.
5. Dừng khi ca đủ nhỏ để giải thích bằng tay.

“Nhỏ” ở đây phục vụ hiểu lỗi, không nhất thiết là đầu vào nhỏ nhất có thể về mặt toán học. Đừng thu nhỏ đến mức vô tình loại mất nguyên nhân.

Nếu viết lời giải vét cạn để đối chiếu trên dữ liệu nhỏ, hãy ghi rõ giới hạn của nó. Việc hai lời giải khớp trên nhiều test làm tăng khả năng phát hiện lỗi, nhưng không thay thế chứng minh đúng.

Một bài có thể sinh nhiều phản ví dụ, nhưng chỉ lưu riêng những ca đại diện cho **những giả định sai khác nhau**. Mười ca cùng chứng minh “quên khởi tạo” thường không hữu ích bằng một ca nhỏ và lời giải thích rõ.

## 6. Ghi lỗi theo nguyên nhân, không chỉ theo verdict

Các nhãn từ hệ thống chấm cho biết biểu hiện, chưa chắc cho biết nguyên nhân:

| Kết quả | Việc nên kiểm tra | Điều không nên kết luận vội |
|---|---|---|
| WA, đáp án sai | Mô hình, chứng minh, biên, kiểu số, thứ tự cập nhật | “Chắc chỉ sai một test đặc biệt” |
| TLE, quá thời gian | Tổng số thao tác, số test, vòng lặp, I/O, cấu trúc dữ liệu | “Cứ tối ưu cú pháp là đủ” |
| MLE, quá bộ nhớ | Số phần tử lưu, kích thước trạng thái, bản sao, bộ nhớ phụ | “Chỉ cần đổi tất cả kiểu số nhỏ hơn” |
| RE, lỗi khi chạy | Truy cập ngoài vùng, phép toán không hợp lệ, ngăn xếp, bộ nhớ | “Thuật toán chắc chắn đúng rồi” |
| CE, lỗi biên dịch | Thông báo lỗi, chuẩn ngôn ngữ, tên và kiểu dữ liệu | “Lỗi này không đáng ghi lại” |

Không cần lưu mọi lỗi gõ nhầm. Ưu tiên lỗi đã lặp lại, lỗi bắt nguồn từ hiểu sai và lỗi khó tìm.

### Một mục lỗi đủ dùng

```text
E02 — Thêm trạng thái trước khi truy vấn
Biểu hiện: WA ở các ca K=0.
Nguyên nhân: Bảng chứa cả tiền tố hiện tại, nên đếm đoạn rỗng.
Ca tái hiện: n=1, K=0, a=[0]; đúng=1, bản lỗi=2.
Sửa: Truy vấn trước, tăng tần suất sau.
Ngăn tái diễn: Viết rõ bảng được phép chứa những chỉ số nào.
Liên kết: M01, phản ví dụ về thứ tự cập nhật.
Trạng thái học: Đã sửa; chưa kiểm tra lại khi đóng sổ.
```

Một ghi chú như “cẩn thận hơn” không phải biện pháp phòng ngừa. Hãy thay bằng hành động kiểm tra được: viết bất biến, thử ca một phần tử, ước lượng cận số hoặc kiểm tra chỉ số trước vòng lặp.

### Ví dụ lỗi kiểu số cần ghi chính xác

Nếu tính số đoạn bằng:

```cpp
int n = 200000;
long long count = n * (n + 1) / 2; // Sai: phép nhân diễn ra bằng int.
```

thì kiểu của biến nhận không cứu được phép nhân đã tràn. Với số nguyên có dấu trong C++, tràn số là hành vi không xác định, không nên giả định nó chỉ “quay vòng”.

Cách viết phù hợp với giới hạn này:

```cpp
long long count = 1LL * n * (n + 1) / 2;
```

Mục ghi chép phải nói rõ: **ép phép tính sang kiểu đủ rộng trước khi nhân**, chứ không chỉ ghi “dùng long long”.

## 7. Đưa sổ tay vào vòng luyện tập

Sổ tay chỉ có ích nếu nó thay đổi lần giải tiếp theo. Một quy trình sau mỗi bài có thể gồm:

### Bước 1: Ghi lại đúng chỗ bị mắc

Trước khi đọc lời giải, ghi một hoặc hai câu:

- Mình đã thử hướng nào?
- Mình mắc ở nhận dạng, chứng minh, cài đặt hay tìm lỗi?
- Có giả định nào đang dùng mà chưa kiểm tra?

Điều này giữ được dấu vết tư duy ban đầu. Nếu chỉ viết sau khi xem lời giải, bạn dễ quên vì sao mình không tự tìm ra nó.

### Bước 2: Hiểu lời giải rồi đóng tài liệu

Tự viết lại biến đổi chính, điều kiện và lý do đúng. Nếu cần nhìn lại liên tục, đánh dấu mục đó là chưa vững.

Không chép nguyên một lời giải dài rồi coi là đã học. Với mã mẫu, chỉ giữ mã đầy đủ khi nó thực sự hỗ trợ việc ôn; phần mô tả bất biến vẫn phải đọc được độc lập với mã.

### Bước 3: Bổ sung vào mục cũ trước khi tạo mục mới

Hỏi: “Bài này dạy một quyết định mới hay chỉ là ví dụ khác của M01?”

- Nếu chỉ là cách đặt đề khác, thêm một dòng về tín hiệu mới.
- Nếu điều kiện áp dụng khác, bổ sung ranh giới đó.
- Nếu có một giả định sai mới, thêm phản ví dụ.
- Nếu không có kiến thức mới, không bắt buộc tạo mục.

Mục tiêu không phải làm sổ tay dày lên sau mọi bài.

### Bước 4: Ôn bằng hồi tưởng, không chỉ đọc

Một lịch thử nghiệm đơn giản là xem lại sau 2 ngày, 1 tuần và 3 tuần. Đây là điểm khởi đầu để điều chỉnh, không phải lịch tối ưu cho mọi người.

Ở mỗi lần ôn:

1. Chỉ nhìn tên mục hoặc một đề ngắn.
2. Nói hoặc viết ra điều kiện áp dụng, biến đổi và bất biến.
3. Tự tạo một phản ví dụ cho cách dùng sai.
4. Cài lại phần quan trọng hoặc giải một bài có bề ngoài khác.
5. Sau đó mới mở ghi chú để đối chiếu.

Nếu nhớ mã nhưng không giải thích được vì sao đúng, chưa đánh dấu vững. Nếu nhận ra nhầm mẫu, quay lại phần tín hiệu và điều kiện, không chỉ luyện gõ nhanh hơn.

### Bước 5: Dùng lỗi để chọn bài tiếp theo

| Quan sát qua vài buổi | Điều chỉnh luyện tập |
|---|---|
| Biết thuật toán nhưng thường không nhận ra | Trộn đề thuộc nhiều chủ đề, thử phân loại và giải thích lựa chọn |
| Nhận ra hướng nhưng chứng minh mơ hồ | Viết bất biến, tìm phản ví dụ trước khi cài |
| Ý tưởng đúng nhưng liên tục WA ở biên | Giải ít bài hơn, bắt buộc lập bảng test trước khi nộp |
| Thường TLE vì chọn sai độ phức tạp | Ước lượng thao tác từ ràng buộc trước khi viết mã |
| Đọc ghi chú thấy quen nhưng không tự làm lại được | Chuyển thời gian đọc sang hồi tưởng và cài lại không nhìn |

Đừng kết luận từ một bài duy nhất. Dùng các lần mắc tương tự để thấy xu hướng.

## 8. Theo dõi tiến bộ và giữ sổ tay gọn

Không lấy số trang làm thước đo. Các câu hỏi hữu ích hơn là:

- Với một bài mới, mình có nêu được lý do chọn và loại một hướng giải không?
- Mình có giải thích được bất biến trước khi viết mã không?
- Lỗi đã ghi có tiếp tục tái phạm không?
- Sau một khoảng nghỉ, mình có tái tạo được cách giải mà không nhìn mã không?
- Khi xem phản ví dụ, mình có hiểu giả định bị phá vỡ không?

Có thể gắn trạng thái học riêng cho từng mục:

- **Mới gặp:** Đọc hiểu nhưng chưa tự tái tạo.
- **Tự làm được:** Giải thích và cài lại được khi đóng sổ.
- **Cần củng cố:** Vẫn nhầm điều kiện hoặc lặp lại lỗi.
- **Đã vận dụng:** Dùng được trong một bài khác mà không cần gợi ý.

Một lần được chấp nhận chỉ xác nhận chương trình vượt các kiểm tra của lần nộp đó; nó không tự chứng minh rằng bạn đã ghi nhớ hoặc hiểu mọi điều kiện.

Định kỳ gộp các mục trùng cơ chế, sửa kết luận quá rộng và đưa phần tra nhanh lên đầu. Giữ các ca hồi quy nhỏ còn hữu ích. Có thể chuyển phần diễn giải ít dùng sang cuối mục, nhưng đừng xóa điều kiện áp dụng để lấy sự ngắn gọn.

## 9. Bài tập thực hành và tự đối chiếu

### Phần tự làm

**Bài 1 — Hoàn thiện mục lỗi.** Bạn dùng thuật toán ở mục 4 nhưng bỏ `freq[0] = 1`. Tìm một ca một phần tử khiến đáp án sai. Ghi nguyên nhân bằng ngôn ngữ của bất biến.

**Bài 2 — Chứng minh cần tần suất.** Với `a = [0, 0]`, `K = 0`, liệt kê các đoạn hợp lệ. Giải thích vì sao chỉ lưu các tổng tiền tố đã xuất hiện trong một tập hợp là chưa đủ.

**Bài 3 — Phản ví dụ cho tham lam.** Có đồng xu mệnh giá 1, 3, 4, mỗi loại dùng không giới hạn. Cần đổi tổng bằng 6 với ít đồng nhất. Kiểm tra chiến lược luôn lấy đồng lớn nhất không vượt số tiền còn lại. Ghi mệnh đề sai và kết luận mới.

**Bài 4 — Tạo mục của chính bạn.** Chọn một bài gần đây từng làm sai hoặc cần gợi ý. Viết một mẫu tư duy, một phản ví dụ hoặc một mục lỗi. Đóng sổ rồi giải thích lại điều kiện, lý do đúng và một ca kiểm thử.

### Phần tự đối chiếu

**Bài 1:** `a = [5]`, `K = 5`, đáp án đúng là 1. Không có `P[0] = 0` trong bảng, thuật toán không tính được đoạn bắt đầu từ chỉ số 0. Trước truy vấn đầu tiên, bảng không còn chứa đủ các tiền tố có chỉ số nhỏ hơn đầu phải.

**Bài 2:** Ba đoạn là phần tử thứ nhất, phần tử thứ hai và cả mảng. Hai tiền tố trước đầu phải cuối cùng đều có giá trị 0, nhưng tương ứng với hai đầu trái khác nhau. Một tập hợp chỉ lưu “có giá trị 0” làm mất số cách.

**Bài 3:** Chiến lược tham lam lấy `4 + 1 + 1`, cần 3 đồng. Phương án `3 + 3` chỉ cần 2 đồng và không thể dùng 1 đồng vì không có mệnh giá 6. Kết luận đúng là chiến lược này không bảo đảm tối ưu cho mọi hệ mệnh giá; không được suy rộng thành “mọi lời giải tham lam đều sai”.

**Bài 4:** Mục đạt yêu cầu khi có thể dùng nó mà không mở lại đề gốc: nêu đủ dữ kiện cần thiết, chỉ rõ giả định, có ca kiểm thử với đáp án và có hành động phòng lỗi cụ thể. Nếu chỉ còn tên thuật toán hoặc mã nguồn, hãy bổ sung phần quyết định và lý do.

## 10. Checklist trước khi lưu một mục

- [ ] Tôi ghi lại điều có thể dùng lại, không chỉ diễn biến của một lần giải.
- [ ] Có tín hiệu nhận dạng và điều kiện áp dụng.
- [ ] Có biến đổi chính và lý do đúng hoặc bất biến.
- [ ] Có thời gian, bộ nhớ và cận kiểu số khi cần.
- [ ] Phản ví dụ nêu rõ mệnh đề sai, đầu vào và đáp án.
- [ ] Lỗi được gắn với nguyên nhân và cách phòng ngừa cụ thể.
- [ ] Mục mới không sao chép một mục cũ cùng cơ chế.
- [ ] Có câu hỏi để kiểm tra lại khi đóng sổ.

Sổ tay tốt không thay bạn suy nghĩ. Nó giúp bạn nhớ phải đặt câu hỏi nào, phát hiện giả định nào và kiểm tra điều gì trước khi nộp lời giải.
