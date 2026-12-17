# Viết giải thích ngắn gọn gắn với từng bước của thuật toán

Một lời giải thích tốt cho thuật toán cần giúp người đọc kiểm tra được ba điều: chương trình đang giữ thông tin gì, vì sao mỗi bước cập nhật đúng và vì sao kết quả cuối đáp ứng yêu cầu. Nó không cần kể lại mọi câu lệnh, nhưng phải giải thích những quyết định làm cho thuật toán hoạt động.

Trong lập trình thi đấu, viết ngắn không có nghĩa bỏ qua chứng minh. Bạn có thể nêu một bất biến, một phép trao đổi hoặc một điều kiện đơn điệu bằng vài câu nếu các đối tượng và quan hệ đã được định nghĩa rõ. Ngược lại, một đoạn dài chỉ nói “duyệt, cập nhật rồi in đáp án” vẫn chưa giải thích được tính đúng.

Bài học này tập trung vào cách biến phân tích của bạn thành một bản giải thích đủ ngắn để tự kiểm tra trong lúc thi và đủ cụ thể để người khác đối chiếu với mã nguồn.

## 1. Giải thích hành động bằng lý do và ý nghĩa

Xét hai cách mô tả cùng một bước:

```text
Cách 1: Tăng left, trừ giá trị cũ khỏi sum rồi cập nhật best.
```

```text
Cách 2: Loại phần tử rời cửa sổ khỏi sum để sum tiếp tục bằng tổng
các phần tử đang xét; sau khi cửa sổ hợp lệ, dùng độ dài của nó
để cập nhật đáp án tốt nhất trong các đầu phải đã xử lý.
```

Cách thứ nhất chủ yếu kể tên thao tác. Cách thứ hai cho biết trạng thái đại diện cho điều gì và tại sao nó được dùng để tạo đáp án. Tuy nhiên, nếu thuật toán loại đầu trái để tối ưu độ dài, vẫn cần giải thích vì sao những đầu trái đó không còn tạo được phương án tốt hơn. Tùy bài, chỉ nói cửa sổ hợp lệ có thể chưa đủ.

Một câu giải thích có ích thường chứa ít nhất một quan hệ:

- Trạng thái mới tương ứng với phần dữ liệu nào.
- Điều kiện nào cho phép bỏ một ứng viên.
- Giá trị nào được so sánh để giữ phương án tốt nhất.
- Tập trường hợp nào đã được bao phủ sau một bước.

Mục tiêu là làm rõ những quan hệ không thể thấy chỉ bằng cách đọc cú pháp.

## 2. Chọn những bước thực sự cần giải thích

Không phải mọi dòng đều cần một câu mô tả. Hãy ưu tiên các bước có thể thay đổi tính đúng nếu làm khác:

| Loại bước | Điều cần giải thích |
| --- | --- |
| Đặt trạng thái | Biến hoặc cấu trúc lưu đại lượng gì? |
| Khởi tạo | Vì sao giá trị đầu phù hợp với dữ liệu nhỏ nhất hoặc phần rỗng? |
| Chuyển trạng thái | Vì sao công thức mới bao gồm đúng những khả năng cần xét? |
| Loại ứng viên | Vì sao ứng viên bị bỏ không thể tạo đáp án cần thiết? |
| Chọn tham lam | Vì sao lựa chọn hiện tại vẫn tương thích với một lời giải tối ưu? |
| Chọn thứ tự duyệt | Vì sao dữ liệu cần dùng đã có và chưa bị ghi đè sai? |
| Cập nhật đáp án | Vì sao đại lượng đang xét là một ứng viên hợp lệ và đủ để bao phủ các trường hợp? |
| Dừng và trả kết quả | Vì sao phần việc đã xử lý bao gồm toàn bộ yêu cầu? |

Những thao tác như khai báo một biến đếm vòng lặp hoặc in một ký tự xuống dòng thường không cần giải thích trong chứng minh. Nhưng nếu quy ước in kết quả ảnh hưởng giao thức, như bài tương tác, chi tiết đó lại có vai trò thực sự.

## 3. Một khung giải thích ngắn

Với nhiều bài cơ bản, có thể tổ chức thành năm phần ngắn:

1. **Nhận xét chính:** tính chất nào biến cách làm chậm thành cách làm đang dùng?
2. **Trạng thái và quy ước:** các biến quan trọng có ý nghĩa gì, đoạn đóng hay nửa mở, chỉ số bắt đầu từ đâu?
3. **Các bước:** khởi tạo, cập nhật, tạo đáp án.
4. **Lý do đúng:** bất biến, bao phủ trường hợp hoặc lập luận cho bước khó nhất.
5. **Tài nguyên và cài đặt:** thời gian, bộ nhớ, kiểu số cùng một vài biên quan trọng.

Khung không phải một danh sách bắt buộc phải tách thành năm tiêu đề ở mọi bài. Một lời giải ngắn có thể dùng vài đoạn liên tiếp. Điều quan trọng là không thiếu một mắt xích mà người đọc phải tự đoán.

Nên định nghĩa một ký hiệu trước khi dùng nhiều lần. Chẳng hạn, “`sum` là tổng của cửa sổ hiện tại” giúp những câu cập nhật phía sau ngắn hơn việc lặp lại toàn bộ mô tả dãy.

## 4. Ví dụ xuyên suốt: tổng lớn nhất của đoạn có đúng k phần tử

### 4.1. Đề bài minh họa

Cho dãy `n` số nguyên và số nguyên `k`, với:

```text
1 ≤ k ≤ n ≤ 200000
|a[i]| ≤ 10^9
```

Tìm tổng lớn nhất của một đoạn con liên tiếp có **đúng `k` phần tử**. Dãy có thể chứa số âm. Chỉ cần in tổng lớn nhất, không cần in chỉ số.

Ví dụ:

```text
n = 5, k = 3
a = [2, -1, 4, -2, 3]
```

Ba đoạn có độ dài `3` có tổng lần lượt là `5`, `1`, `5`, nên đáp án là `5`.

Một lời giải trực tiếp cộng lại từng đoạn dùng `O((n - k + 1)k)` thời gian. Hai đoạn kề nhau chỉ khác phần tử rời bên trái và phần tử mới vào bên phải; đây là nhận xét cần nêu để dẫn đến cách cập nhật nhanh.

### 4.2. Định nghĩa trạng thái trước khi mô tả thao tác

Ta dùng:

- `sum`: tổng của cửa sổ hiện tại có đúng `k` phần tử.
- `best`: tổng lớn nhất trong các cửa sổ đã xét.

Khởi tạo cả hai bằng tổng của `k` phần tử đầu. Khi chuyển sang cửa sổ tiếp theo, trừ phần tử rời bên trái và cộng phần tử mới ở bên phải.

Nếu phần tử mới có chỉ số `right`, phần tử rời cửa sổ có chỉ số `right - k`.

Câu cuối nối trực tiếp mô hình cửa sổ với chỉ số trong mã. Không cần kể từng phép gán phụ, nhưng không nên để người đọc tự suy ra chỉ số quan trọng này từ một tên gọi mơ hồ.

### 4.3. Giả mã

```text
sum = tổng a[0] đến a[k − 1]
best = sum

Với right từ k đến n − 1:
    sum = sum − a[right − k] + a[right]
    best = max(best, sum)

Trả best
```

Khởi tạo `best = 0` không phù hợp nếu mọi tổng cửa sổ đều âm. Dùng tổng cửa sổ đầu tiên bảo đảm `best` luôn là tổng của một ứng viên thật.

## 5. Gắn lời giải thích với từng bước của ví dụ

| Bước thuật toán | Lời giải thích cần có |
| --- | --- |
| Tính tổng `k` phần tử đầu | Đây là cửa sổ đầu tiên và tồn tại vì `1 ≤ k ≤ n` |
| Gán `best = sum` | Đáp án tạm thời là tốt nhất trong đúng một cửa sổ đã xét, kể cả khi tổng âm |
| Trừ `a[right - k]` | Loại đúng phần tử không còn nằm trong cửa sổ mới |
| Cộng `a[right]` | Thêm đúng phần tử mới, giữ lại `k - 1` phần tử chung giữa hai cửa sổ |
| Lấy `max(best, sum)` | Cửa sổ mới là ứng viên tiếp theo, nên lấy tốt nhất giữa nó và mọi cửa sổ trước |
| Kết thúc sau `right = n - 1` | Mọi cửa sổ độ dài `k` đã được xét đúng một lần theo đầu phải |

Bảng có thể dùng khi học hoặc tự kiểm tra. Trong một bài giải hoàn chỉnh, bạn thường rút lại thành một đoạn chứng minh, thay vì giữ một bảng cho mọi câu lệnh.

### Chứng minh ngắn bằng bất biến

Sau khi xử lý cửa sổ kết thúc tại `right`, `sum` bằng tổng của đúng cửa sổ độ dài `k` kết thúc tại đó, còn `best` là tổng lớn nhất trong mọi cửa sổ đã xét. Phát biểu đúng với cửa sổ đầu do cách khởi tạo. Khi dịch sang phải một vị trí, hai cửa sổ chỉ khác phần tử ở chỉ số `right - k` bị bỏ và phần tử `right` được thêm, nên công thức cập nhật giữ đúng tổng; phép lấy `max` giữ đúng đáp án tốt nhất. Mọi cửa sổ độ dài `k` có một đầu phải duy nhất từ `k - 1` đến `n - 1`, nên khi kết thúc, `best` là đáp án toàn bài.

Đoạn này làm bốn việc: nêu trạng thái, kiểm tra khởi tạo, giải thích cập nhật và chứng minh bao phủ. Không cần chứng minh riêng cho từng giá trị cụ thể trong mẫu.

### Thời gian và bộ nhớ

Tính tổng đầu tốn `O(k)`, sau đó có `n - k` lần cập nhật hằng số, nên tổng thời gian là `O(n)`. Nếu lưu toàn bộ dãy, bộ nhớ là `O(n)` và bộ nhớ phụ ngoài dãy là `O(1)`.

Nếu muốn đọc trực tuyến và không giữ cả dãy, vẫn cần biết phần tử rời cửa sổ. Có thể dùng vùng lưu vòng kích thước `k`, nhưng khi đó bộ nhớ của dữ liệu cửa sổ là `O(k)`, không phải tự động `O(1)`.

## 6. Cài đặt đối chiếu với phần giải thích

Ví dụ C++17 đọc `n k`, sau đó là `n` giá trị:

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, k;
    if (!(std::cin >> n >> k)) {
        return 0;
    }

    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    std::int64_t sum = 0;
    for (int i = 0; i < k; ++i) {
        sum += a[i];
    }
    std::int64_t best = sum;

    for (int right = k; right < n; ++right) {
        sum -= a[right - k];
        sum += a[right];
        best = std::max(best, sum);
    }

    std::cout << best << '\n';
    return 0;
}
```

Các điểm kiểm tra kết nối giữa chứng minh và mã:

- Vòng đầu xử lý đúng `k` phần tử: chỉ số từ `0` đến `k - 1`.
- Vòng sau bắt đầu tại `right = k`, vì cửa sổ đầu đã được tính.
- Phần tử bị trừ là `a[right - k]`, chưa phải `a[right - k + 1]`.
- `best` chỉ được so sánh với các tổng của cửa sổ có đúng độ dài yêu cầu.
- Trường hợp `n = k` không vào vòng sau; cửa sổ đầu cũng là cửa sổ duy nhất.

Trị tuyệt đối của một tổng cửa sổ không vượt `k × 10^9 ≤ 2 × 10^14`. Các bước cộng, trừ trong chương trình cũng nằm trong phạm vi kiểu số nguyên 64 bit có dấu theo các cận đã cho. Vì vậy, kiểu này phù hợp; kiểu 32 bit không đủ chỉ vì từng phần tử riêng lẻ vừa nó.

Phần giải thích không cần lặp cú pháp `std::int64_t` ở mọi bước, nhưng cần nêu cận số để người đọc thấy kiểu được chọn có căn cứ.

## 7. Rút gọn lời giải thích mà không bỏ lý do

Xét bản mô tả dài nhưng ít thông tin:

> Đầu tiên đọc `n` và `k`, sau đó đọc mảng. Tiếp theo tạo biến tổng, dùng vòng lặp cộng các số rồi tạo biến đáp án. Sau đó dùng một vòng lặp khác, trừ một số, cộng một số, nếu lớn hơn đáp án thì cập nhật. Cuối cùng in đáp án.

Nội dung này chủ yếu kể lại mã. Có thể thay bằng:

> Hai đoạn liên tiếp có độ dài `k` chỉ khác phần tử đầu bị bỏ và phần tử cuối được thêm. Vì vậy, tính tổng đoạn đầu rồi cập nhật mỗi đoạn tiếp theo bằng một phép trừ và một phép cộng. Sau mỗi bước, tổng đang lưu đúng bằng tổng đoạn hiện tại; đáp án là lớn nhất trong mọi đoạn đã xét. Các đầu phải được duyệt từ `k - 1` đến `n - 1`, nên không bỏ sót đoạn nào. Khởi tạo đáp án bằng tổng đoạn đầu để xử lý đúng cả trường hợp toàn số âm.

Bản rút gọn bỏ thao tác đọc và tên vòng lặp không quan trọng, nhưng giữ nhận xét, ý nghĩa trạng thái, bao phủ và điều kiện khởi tạo.

Một phép biên tập hữu ích là xem từng câu trả lời câu hỏi nào. Nếu hai câu cùng chỉ nói “sau đó cập nhật”, có thể gộp. Nếu một câu là nơi duy nhất giải thích vì sao được bỏ ứng viên, không nên xóa chỉ để giảm độ dài.

## 8. Ví dụ ngắn với quyết định tham lam

### Bài toán và các bước

Có các hoạt động chiếm khoảng `[s, f)`, với `s < f`. Chọn nhiều hoạt động không chồng nhau nhất; hai hoạt động được phép chạm ở đầu mút.

Thuật toán:

1. Sắp theo thời điểm kết thúc tăng dần.
2. Chọn hoạt động đầu tiên còn tương thích với phần đã chọn.
3. Tiếp tục quét cho đến hết.

Câu “chọn kết thúc sớm để còn nhiều thời gian” là trực giác, chưa đầy đủ vì chưa so sánh với phương án tối ưu.

### Lời giải thích ngắn có căn cứ

> Xét phần bài toán còn lại sau các hoạt động đã chọn. Gọi `g` là hoạt động tương thích kết thúc sớm nhất, `o` là hoạt động tiếp theo trong một phương án tối ưu mở rộng phần đã chọn. Vì `f[g] ≤ f[o]`, thay `o` bằng `g` không làm xung đột với các hoạt động sau và vẫn tương thích với phần trước. Phép thay giữ nguyên số hoạt động, nên có một phương án tối ưu đồng ý thêm với lựa chọn tham lam. Lặp lập luận cho mọi bước cho thấy toàn bộ chuỗi được chọn là tối ưu.

Đoạn này gắn hai hành động chính với hai lý do:

- Sắp theo kết thúc giúp lấy được `g` theo quy tắc cần chứng minh.
- Chọn `g` an toàn nhờ phép thay giữ tính hợp lệ và số lượng.

Phần thời gian có thể viết riêng: sắp xếp `O(n log n)`, quét `O(n)`, tổng `O(n log n)`. Nếu hoạt động có trọng số và mục tiêu là tổng trọng số, chứng minh “giữ số lượng” không còn chứng minh được mục tiêu mới.

Sự ngắn gọn đến từ việc chọn đúng phép trao đổi và nêu đúng bất đẳng thức, không phải từ việc bỏ phần so sánh với tối ưu.

## 9. Ví dụ ngắn với thứ tự cập nhật quy hoạch động

Giả sử mỗi phần tử có giá trị nguyên dương và chỉ được chọn tối đa một lần. Cần xác định những tổng không vượt `W` có thể tạo bằng một tập con.

Trạng thái một chiều:

```text
reachable[s] = có thể tạo tổng s bằng các phần tử đã xử lý
```

Khởi tạo `reachable[0] = true`, các trạng thái khác là `false`. Với phần tử `x ≤ W`, duyệt `s` từ `W` xuống `x` và cập nhật:

```text
reachable[s] = reachable[s] hoặc reachable[s − x]
```

Một lời giải thích đủ ngắn cần nêu:

> Sau mỗi phần tử, `reachable[s]` đúng khi có thể tạo tổng `s` bằng các phần tử đã xử lý. Một tập con đạt `s` hoặc không dùng phần tử mới, giữ trạng thái cũ, hoặc dùng nó và cần tổng `s - x` từ các phần tử trước. Duyệt tổng giảm dần bảo đảm trạng thái `s - x` chưa được cập nhật bởi chính phần tử mới, nên phần tử đó không bị dùng hai lần. Khởi tạo tổng `0` biểu diễn tập rỗng; sau khi xử lý hết, bảng bao phủ mọi lựa chọn hợp lệ.

Nếu bỏ câu giải thích chiều duyệt, người đọc có thể đổi sang duyệt tăng và vô tình giải một bài cho phép dùng lặp. Đây là ví dụ về một chi tiết cài đặt cần có lý do trong phần thuật toán.

Thời gian là `O(nW)`, bộ nhớ bảng `O(W)` trong cách cài đơn giản. Nếu `W` lớn đến mức không thể cấp phát bảng, công thức đúng vẫn chưa tạo ra lời giải đủ tài nguyên.

## 10. Chọn loại lập luận phù hợp thay vì ép một khuôn

| Dấu hiệu của thuật toán | Câu hỏi trọng tâm khi giải thích |
| --- | --- |
| Quét và cập nhật thông tin | Sau mỗi lượt, biến lưu đúng phần dữ liệu nào? |
| Loại một phần miền tìm kiếm | Vì sao phần bị loại không chứa đáp án cần tìm? |
| Chọn tham lam | Có thể đưa lựa chọn vào một tối ưu bằng trao đổi nào? |
| Quy hoạch động | Trạng thái là gì, các lựa chọn cuối cùng có đầy đủ và không dùng sai dữ liệu không? |
| Đồ thị trạng thái | Mỗi trạng thái, cạnh tương ứng với điều gì trong bài gốc? |
| Đếm tổ hợp | Mỗi đối tượng được tính đúng một lần hay cần xử lý số lần lặp? |
| Biến đổi biểu thức | Hai chiều tương đương và miền xác định có được giữ không? |

Không cần gọi tên nhiều phương pháp trong một bài giải nếu một lập luận trực tiếp đã đủ. Cũng không nên viết “dễ thấy” ở đúng bước mà thuật toán phụ thuộc mạnh nhất.

Ví dụ, với tìm kiếm nhị phân, câu “điều kiện là đơn điệu” cần kèm lý do nó đơn điệu trong bài đang xét. Chỉ có một biến số và một khoảng tìm kiếm chưa tạo ra tính đơn điệu.

## 11. Giải thích biên bằng ý nghĩa, tránh danh sách rời rạc

Các trường hợp biên quan trọng thường gắn với một giả định của thuật toán:

| Biên | Ý nghĩa cần nêu |
| --- | --- |
| Dữ liệu nhỏ nhất | Khởi tạo đã tạo được một trạng thái hợp lệ chưa? |
| Không có đáp án | Kết quả biểu diễn vô nghiệm được xác định ra sao? |
| Nhiều đáp án bằng nhau | Cần bất kỳ đáp án hay có quy tắc ưu tiên? |
| Tất cả giá trị âm | Giá trị khởi tạo có vô tình cho phép phương án rỗng không? |
| Giá trị trùng | Tần suất, dấu bằng và chỉ số có được xử lý đúng không? |
| Giá trị cực lớn | Có tổng hoặc tích trung gian vượt kiểu số không? |
| Nhiều test | Dữ liệu nào phải đặt lại trước test mới? |

Không cần đưa toàn bộ bảng này vào mọi lời giải. Hãy chọn các biên thực sự liên quan và nói vì sao cách làm đã xử lý chúng.

Với bài cửa sổ độ dài cố định, câu “khởi tạo bằng tổng cửa sổ đầu xử lý được toàn âm” có giá trị hơn việc chỉ viết “đã xét trường hợp âm”. Nó cho thấy chính chi tiết nào của thuật toán đáp ứng biên đó.

## 12. Phân biệt chứng minh, ví dụ và kiểm thử

Ba thành phần này có vai trò khác nhau:

- **Chứng minh:** giải thích tính đúng trên toàn bộ miền đầu vào được xét.
- **Ví dụ minh họa:** giúp người đọc hình dung trạng thái và bước cập nhật.
- **Kiểm thử:** kiểm tra mã cụ thể, tìm phản ví dụ hoặc xác nhận một bản sửa.

Một bảng chạy tay trên một ví dụ không thay thế chứng minh. Nó có thể cho thấy `sum` biến đổi như thế nào, nhưng không chứng minh mọi cửa sổ đều được tính đúng.

Ngược lại, một chứng minh thuật toán không bảo đảm mã không gõ sai chỉ số. Cần đối chiếu giữa trạng thái trong chứng minh và câu lệnh thực tế, rồi kiểm thử những điểm dễ lệch.

Với bài cửa sổ minh họa, có thể dùng:

```text
n = 1, k = 1, a = [-5]              → -5
n = 3, k = 3, a = [2, -1, 4]       → 5
n = 4, k = 1, a = [-4, -2, -8, -3] → -2
n = 4, k = 2, a = [1, 2, 3, 4]     → 7
```

Mỗi ca kiểm tra một điểm: khởi tạo âm, không có lần dịch, độ dài một phần tử hoặc đáp án ở cửa sổ cuối. Nếu có lỗi, quay lại câu giải thích của bước tương ứng thay vì chỉ sửa để khớp đầu ra.

## 13. Đồng bộ lời giải thích sau khi sửa thuật toán

Trong lúc làm bài, ý tưởng có thể thay đổi. Nếu phần giải thích vẫn mô tả bản cũ, người đọc sẽ không kiểm tra được lời giải cuối.

Những thay đổi cần cập nhật lại lời giải thích gồm:

- Đổi đoạn đóng sang đoạn nửa mở.
- Đổi chỉ số từ `1` sang `0`.
- Nén DP từ hai chiều xuống một chiều.
- Thay bảng có thứ tự bằng bảng băm.
- Bỏ một mảng để đọc dữ liệu trực tuyến.
- Đổi từ thuật toán chính xác sang một lời giải chỉ cho nhóm điểm.

Mỗi thay đổi có thể tác động tính đúng, độ phức tạp hoặc cách phục hồi đáp án. Ví dụ, dùng bảng băm thay cây cân bằng cần cập nhật cách nói về cận kỳ vọng và trường hợp xấu. Bỏ dãy gốc khi dùng cửa sổ cần giải thích nơi lưu phần tử sắp rời.

Trước khi kết thúc, hãy đọc phần giải thích và đối chiếu với mã theo các điểm: tên trạng thái, phạm vi chỉ số, thứ tự cập nhật, cách tạo đáp án và thời gian, bộ nhớ đã nêu.

## 14. Tự biên tập bằng những câu hỏi ngắn

Một bản giải thích có thể được kiểm tra qua các câu hỏi:

1. Người đọc có biết bài đang tối ưu hoặc tính đại lượng nào không?
2. Mọi trạng thái quan trọng đã có ý nghĩa chính xác chưa?
3. Lý do của bước khó nhất có được viết ra hay chỉ nói “hiển nhiên”?
4. Khởi tạo có phù hợp với dữ liệu nhỏ nhất và trường hợp rỗng được phép không?
5. Mỗi nhánh loại ứng viên hoặc cập nhật có giữ quan hệ đã nêu không?
6. Có giải thích vì sao mọi khả năng cần thiết đã được xét không?
7. Cận thời gian có tính thao tác thư viện, nhiều test và chi phí dựng cấu trúc không?
8. Cận bộ nhớ có phân biệt dữ liệu đầu vào, bộ nhớ phụ và ngăn xếp không?
9. Có câu nào chỉ lặp lại cú pháp mà không thêm ý nghĩa không?
10. Phần giải thích có còn đúng với phiên bản mã cuối không?

Nếu một câu chưa cần thiết để hiểu hoặc kiểm tra lập luận, có thể rút. Nếu một câu là mắt xích duy nhất giữa hai bước, hãy làm nó rõ hơn thay vì xóa.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Sửa câu kể mã.** Câu “sau đó trừ phần tử cũ, cộng phần tử mới và lấy max” còn thiếu điều gì? Viết lại thành hai hoặc ba câu cho bài cửa sổ có đúng `k` phần tử.

**Bài 2 — Bổ sung khởi tạo.** Một bản giải thích nói “`best` là tổng lớn nhất đã gặp” nhưng mã khởi tạo `best = 0`. Với đề cho phép số âm, bạn cần sửa mã và lời giải thích thế nào?

**Bài 3 — Bao phủ.** Vì sao việc duyệt các đầu phải từ `k - 1` đến `n - 1` giúp chứng minh không bỏ sót cửa sổ độ dài `k`? Có tổng cộng bao nhiêu cửa sổ?

**Bài 4 — Tham lam.** Rút gọn lập luận chọn hoạt động kết thúc sớm thành tối đa bốn câu, nhưng phải giữ đủ: phương án tối ưu đối chứng, phép thay, tính hợp lệ và số lượng không giảm.

**Bài 5 — Thứ tự DP.** Trong bài tập con mỗi phần tử chỉ dùng một lần, vì sao “duyệt mọi tổng và cập nhật” chưa đủ rõ? Hãy viết câu giải thích chiều duyệt đúng.

**Bài 6 — Phân tích tài nguyên.** Với bài cửa sổ, một người ghi thời gian `O(n)` và bộ nhớ `O(1)` dù mã đọc toàn bộ dãy vào mảng. Cần làm rõ điều gì? Nếu không lưu dãy, phần tử rời cửa sổ phải được lấy từ đâu?

**Bài 7 — Bản giải thích cuối.** Bạn thay một bảng tra cứu có thứ tự bằng bảng băm để thử tăng tốc. Ngoài mã, phần giải thích tài nguyên nào cần được xem lại?

### Gợi ý tự đối chiếu

1. Cần nói tổng hiện tại đại diện cho cửa sổ nào và vì sao cập nhật vẫn đúng. Có thể viết: hai cửa sổ liên tiếp cùng độ dài chỉ khác phần tử rời bên trái và phần tử mới vào bên phải; trừ và cộng đúng hai giá trị giữ tổng của cửa sổ hiện tại; lấy lớn nhất với đáp án cũ giữ tốt nhất trong mọi cửa sổ đã xét.
2. Khởi tạo bằng tổng cửa sổ đầu tiên vì nó là một ứng viên hợp lệ. Sau đó phát biểu `best` là lớn nhất trong các cửa sổ đã xét. Dãy có mọi tổng âm sẽ không bị so với một giá trị `0` không thuộc tập ứng viên.
3. Mỗi cửa sổ có đúng một đầu phải trong khoảng đó và đầu trái được xác định duy nhất bởi độ dài `k`. Có `n - k + 1` cửa sổ.
4. Cần có bất đẳng thức `f[g] ≤ f[o]`, từ đó giữ tương thích với phần sau; lựa chọn `g` cũng phải tương thích phần đã chọn. Bỏ một, thêm một giữ số lượng nên có một tối ưu đồng ý với bước tham lam.
5. Cần nêu duyệt tổng giảm dần để `reachable[s - x]` vẫn là trạng thái trước khi dùng phần tử hiện tại, tránh dùng nó nhiều lần trong cùng một lượt.
6. Có thể ghi bộ nhớ lưu dãy `O(n)`, bộ nhớ phụ ngoài dãy `O(1)`. Nếu xử lý trực tuyến, cần một cấu trúc lưu cửa sổ, chẳng hạn vùng lưu vòng `O(k)`, hoặc một cách lấy lại phần tử cũ phù hợp; không thể bỏ dữ liệu mà vẫn mặc định biết nó.
7. Cần phân biệt cận theo trường hợp xấu với cận trung bình hoặc kỳ vọng của bảng băm, cùng mức bộ nhớ theo cách lưu. Không giữ nguyên phát biểu bảo đảm của cây có thứ tự cho một cấu trúc khác.

Một lời giải thích ngắn có giá trị khi mỗi câu làm rõ một quan hệ cần cho tính đúng hoặc tài nguyên. Hãy gắn câu giải thích với bước quyết định của thuật toán, giữ những lý do không thể tự suy ra từ cú pháp và đối chiếu lại với mã cuối trước khi coi lời giải đã hoàn chỉnh.