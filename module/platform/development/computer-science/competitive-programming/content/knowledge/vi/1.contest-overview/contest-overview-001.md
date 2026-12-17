# Mục tiêu và đặc trưng của lập trình thi đấu

Lập trình thi đấu là hoạt động giải các bài toán được mô tả bằng dữ liệu vào, kết quả cần tìm và những giới hạn cụ thể. Người giải phải tìm ra thuật toán đúng, cài đặt thành chương trình và nộp cho hệ thống chấm tự động. Chương trình phải xử lý được các dữ liệu kiểm thử hợp lệ trong giới hạn thời gian và bộ nhớ của bài.

Trong module này, trọng tâm là luyện giải đề trong các giới hạn đó: phân tích ràng buộc, chọn thuật toán, cài đặt lời giải, tự tạo ca kiểm thử và đọc phản hồi từ hệ thống chấm để sửa lỗi hoặc tối ưu. Viết được một đoạn mã chạy qua ví dụ mới là một bước trong quá trình ấy.

## 1. Người học cần đạt điều gì?

Sau bài này, bạn có thể:

- Giải thích mục tiêu của lập trình thi đấu và các thành phần của một bài toán.
- Phân biệt tính đúng đắn, độ hiệu quả và việc tuân thủ định dạng vào/ra.
- Mô tả quy trình từ đọc đề đến phân tích kết quả chấm.
- Nhận biết giới hạn của ví dụ mẫu và của một lần nộp được chấp nhận.
- Đặt mục tiêu luyện tập dựa trên năng lực giải bài thay vì chỉ đếm số lần nộp.

## 2. Một bài toán là một hợp đồng xử lý dữ liệu

Hãy xem đề bài như một hợp đồng: nếu đầu vào thỏa mãn những điều kiện đã cho, chương trình phải tạo ra đầu ra thỏa mãn yêu cầu.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Nhiệm vụ | Phải tính hoặc xây dựng đối tượng nào? | Tìm tổng lớn nhất của một đoạn gồm đúng `k` phần tử liên tiếp |
| Đầu vào | Dữ liệu được đưa vào theo thứ tự và định dạng nào? | `n`, `k`, sau đó là `n` số nguyên |
| Đầu ra | Phải in chính xác thông tin gì? | Một số nguyên là tổng lớn nhất |
| Ràng buộc | Dữ liệu có thể lớn hoặc đặc biệt đến mức nào? | `1 ≤ k ≤ n ≤ 200 000`, phần tử có thể âm |
| Giới hạn tài nguyên | Chương trình được dùng bao nhiêu thời gian và bộ nhớ? | Các hạn mức được ghi riêng trong đề |
| Ví dụ | Một số đầu vào cụ thể được hiểu như thế nào? | Một dãy nhỏ và đáp án tương ứng |

Từ “đúng” trong hợp đồng có nghĩa là đúng với mọi đầu vào hợp lệ theo đề, không chỉ với những giá trị dễ nhìn thấy trong ví dụ.

Có bài chỉ yêu cầu in một giá trị duy nhất; có bài cho phép nhiều đáp án hợp lệ hoặc chấm theo mức điểm. Vì vậy, trước khi viết mã, cần xác định tiêu chí chấp nhận của chính bài đang làm.

### Ba yêu cầu phải đồng thời thỏa mãn

**Đúng đắn:** chương trình tính đúng đối tượng mà đề yêu cầu. Nếu đề hỏi các phần tử liên tiếp, tự ý sắp xếp dãy sẽ làm thay đổi bài toán.

**Hiệu quả:** lời giải hoàn thành trong giới hạn tài nguyên. Một thuật toán đúng nhưng thực hiện quá nhiều phép tính vẫn không đáp ứng yêu cầu.

**Tuân thủ giao tiếp:** chương trình đọc và in đúng định dạng. Với bài vào/ra chuẩn, việc in thêm `Nhap n:` hoặc thông tin gỡ lỗi có thể khiến kết quả bị từ chối.

Ba yêu cầu này liên quan nhưng không thay thế nhau. Chạy nhanh không bù được đáp án sai; đáp án đúng trong một lần chạy nhỏ không chứng minh chương trình đủ nhanh cho dữ liệu lớn.

## 3. Những đặc trưng của lập trình thi đấu

### 3.1. Đề bài có phạm vi xác định

Các điều kiện hợp lệ thường được nêu rõ: kích thước dữ liệu, miền giá trị, tính chất của đồ thị, số bộ kiểm thử hoặc cách đánh số. Người giải được dựa vào những điều kiện ấy khi thiết kế thuật toán.

Ví dụ, nếu đề bảo đảm `1 ≤ k ≤ n`, lời giải không cần tự đặt ra quy tắc xử lý `k = 0`. Ngược lại, nếu số âm được phép xuất hiện, bạn không được ngầm giả định mọi tổng đều không âm.

Đọc thiếu một điều kiện nhỏ có thể làm hỏng cả hướng giải. Các từ như “đúng”, “tối đa”, “khác nhau”, “liên tiếp” và “có hướng” thường quyết định mô hình toán học của bài.

### 3.2. Ràng buộc định hướng thuật toán

Một cách giải duyệt mọi khả năng có thể tốt với dữ liệu nhỏ nhưng không phù hợp khi dữ liệu tăng lên nhiều bậc.

Chẳng hạn, nếu `n = 200 000`, một quy trình xét mọi cặp phần tử có thể cần khoảng `n² = 40 000 000 000` lượt xét. Một quy trình chỉ đi qua dãy vài lần có quy mô công việc nhỏ hơn rất nhiều. Đây là lý do phải ước lượng độ phức tạp trước khi cài đặt.

Độ phức tạp không tự cho biết chính xác số giây chạy. Thời gian thực tế còn phụ thuộc giới hạn của đề, môi trường chấm, ngôn ngữ, hằng số, cách truy cập bộ nhớ và cài đặt. Không có một ngưỡng số phép toán mỗi giây dùng đúng cho mọi hệ thống.

Bộ nhớ cũng là ràng buộc thiết kế. Lưu mọi cặp của một dãy có thể tạo ra số lượng phần tử bậc hai, dù dữ liệu đầu vào chỉ có kích thước tuyến tính. Khi ước lượng bộ nhớ, cần tính cả cấu trúc phụ và chi phí thực tế của ngôn ngữ đang dùng.

### 3.3. Hệ thống chấm là nguồn phản hồi có giới hạn

Trong dạng bài chấm theo bộ kiểm thử thường gặp, hệ thống biên dịch hoặc chạy chương trình, đưa dữ liệu kiểm thử vào rồi kiểm tra kết quả và việc sử dụng tài nguyên.

| Phản hồi thường gặp | Ý nghĩa cần hiểu | Hướng điều tra ban đầu |
|---|---|---|
| Accepted, thường viết `AC` | Chương trình đáp ứng các kiểm thử và tiêu chí chấm được áp dụng | Ghi nhận kết quả, đối chiếu lại lập luận và độ phức tạp |
| Wrong Answer, thường viết `WA` | Kết quả không thỏa yêu cầu chấm ở ít nhất một tình huống | Tìm ca phản ví dụ, kiểm tra mô hình và các trường hợp biên |
| Time Limit Exceeded, thường viết `TLE` | Chương trình vượt giới hạn thời gian theo cách đo của hệ thống | Kiểm tra độ phức tạp, vòng lặp và chi phí cài đặt |
| Memory Limit Exceeded, thường viết `MLE` | Chương trình vượt giới hạn bộ nhớ | Kiểm tra kích thước cấp phát và cấu trúc phụ |
| Runtime Error, thường viết `RE` | Chương trình gặp lỗi khi chạy | Kiểm tra truy cập ngoài vùng nhớ, phép toán không hợp lệ và các nguyên nhân liên quan |
| Compilation Error, thường viết `CE` | Mã nguồn không biên dịch được trong môi trường đã chọn | Đọc thông báo biên dịch, kiểm tra cú pháp và phiên bản ngôn ngữ |

Tên gọi và mức chi tiết của phản hồi có thể khác nhau giữa các hệ thống. Một mã phản hồi thường chỉ cho biết biểu hiện, chưa xác định duy nhất nguyên nhân. Ví dụ, `TLE` có thể do thuật toán quá chậm hoặc do một vòng lặp không kết thúc.

`AC` là bằng chứng rằng chương trình vượt qua hệ thống kiểm thử đang dùng. Nó không thay thế chứng minh toán học cho mọi đầu vào hợp lệ: bộ kiểm thử hữu hạn có thể chưa bao phủ một lỗi hiếm gặp.

### 3.4. Thời gian của người giải cũng hữu hạn

Trong một cuộc thi, bạn phải phân bổ thời gian cho đọc đề, nghĩ lời giải, viết mã, kiểm thử và sửa lỗi. Thể thức thi có thể là cá nhân hoặc theo đội; cách tính điểm, thời lượng và quy định sử dụng tài liệu tùy cuộc thi.

Tốc độ làm bài hữu ích khi đi cùng tính chính xác. Viết mã ngay sau khi nhìn thấy ví dụ có thể dẫn đến một lời giải nhanh để viết nhưng chậm để sửa.

Một quyết định thực tế là chọn bài đang có hướng giải rõ, kiểm tra hướng đó rồi mới đầu tư thời gian cài đặt. Nếu bế tắc lâu, cần đánh giá lại giả định hoặc chuyển sang bài khác theo tình hình cuộc thi.

### 3.5. Đầu ra thường được kiểm tra tự động

Nhiều bài dùng đầu vào chuẩn và đầu ra chuẩn: chương trình đọc dữ liệu bằng các cơ chế như `cin`, rồi in kết quả bằng `cout`. Tuy nhiên, vẫn có dạng bài giao tiếp, bài dùng tệp hoặc bài chỉ yêu cầu viết một hàm. Luôn làm theo giao diện được đề quy định.

Không nên suy rằng hệ thống sẽ bỏ qua mọi khác biệt định dạng. Hãy in đủ giá trị, đúng thứ tự và đúng yêu cầu của đề. Với số thực, cần đọc quy định về độ chính xác hoặc sai số được chấp nhận.

## 4. Ví dụ xuyên suốt: tổng lớn nhất của một đoạn dài cố định

### 4.1. Đề bài rút gọn

Cho dãy `a` gồm `n` số nguyên và số nguyên `k`. Tìm tổng lớn nhất của một đoạn gồm **đúng `k` phần tử liên tiếp**.

- `1 ≤ k ≤ n ≤ 200 000`.
- `−10⁹ ≤ a[i] ≤ 10⁹`.
- Đầu vào: dòng đầu chứa `n k`; dòng sau chứa `n` số của dãy.
- Đầu ra: một số nguyên là tổng lớn nhất cần tìm.

Ví dụ:

```text
Đầu vào
5 3
2 -1 4 -2 3

Đầu ra
5
```

Có ba đoạn hợp lệ:

| Đoạn | Các phần tử | Tổng |
|---|---|---:|
| Vị trí 1 đến 3 | `2, -1, 4` | 5 |
| Vị trí 2 đến 4 | `-1, 4, -2` | 1 |
| Vị trí 3 đến 5 | `4, -2, 3` | 5 |

Đáp án là `5`. Có hai đoạn cùng đạt tổng lớn nhất, nhưng đề chỉ yêu cầu in giá trị tổng nên không cần chọn một đoạn duy nhất.

### 4.2. Từ ràng buộc đến cách giải

Cách trực tiếp là xét từng vị trí bắt đầu và cộng lại `k` phần tử. Có `n − k + 1` đoạn nên số phép cộng có quy mô `O((n − k + 1)k)`, thường được chặn trên bởi `O(nk)`. Khi `k` xấp xỉ một nửa `n`, cách này có thể cần hàng tỉ phép cộng.

Quan sát hai đoạn liên tiếp: chúng chia sẻ `k − 1` phần tử. Khi dịch đoạn sang phải một vị trí, chỉ cần bỏ phần tử bên trái và thêm phần tử mới bên phải:

```text
tổng đoạn mới = tổng đoạn cũ − phần tử rời đoạn + phần tử vào đoạn
```

Tính đoạn đầu trong `O(k)`, rồi cập nhật mỗi đoạn sau trong `O(1)`. Tổng thời gian là `O(n)`.

Đây là một ví dụ về cách khai thác cấu trúc bài toán để giảm công việc lặp lại. Mục tiêu không phải viết phép cộng nhanh hơn vài phần trăm, mà là tránh cộng lại những phần tử đã xử lý.

### 4.3. Kiểm tra tính đúng trước khi nộp

Một lập luận ngắn có thể đi theo ba bước:

1. Trước vòng lặp dịch đoạn, biến `windowSum` bằng tổng của `k` phần tử đầu tiên, nên mô tả đúng đoạn hợp lệ đầu tiên.
2. Mỗi lần dịch đoạn, phép trừ bỏ đúng phần tử không còn thuộc đoạn và phép cộng thêm đúng phần tử mới. Vì thế `windowSum` tiếp tục là tổng của đoạn đang xét.
3. Mọi đoạn dài `k` được xét đúng một lần; biến `best` luôn lưu giá trị lớn nhất trong các đoạn đã xét. Khi kết thúc, nó bằng giá trị lớn nhất của tất cả các đoạn hợp lệ.

Lập luận cũng gợi ra cách khởi tạo: `best` phải bắt đầu từ tổng đoạn đầu tiên. Khởi tạo bằng `0` sẽ sai nếu mọi đoạn đều có tổng âm.

### 4.4. Cài đặt minh họa bằng C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;

    vector<long long> a(n);
    for (int i = 0; i < n; ++i) {
        cin >> a[i];
    }

    long long windowSum = 0;
    for (int i = 0; i < k; ++i) {
        windowSum += a[i];
    }

    long long best = windowSum;
    for (int right = k; right < n; ++right) {
        windowSum -= a[right - k];
        windowSum += a[right];
        if (windowSum > best) {
            best = windowSum;
        }
    }

    cout << best << '\n';
    return 0;
}
```

Tổng có độ lớn tối đa `k × 10⁹ ≤ 2 × 10¹⁴`. Vì vậy, một số nguyên có dấu 32 bit không đủ để chứa mọi kết quả hợp lệ; mã dùng `long long` cho phần tử và các biến tổng.

Cài đặt này chạy trong `O(n)` thời gian và dùng `O(n)` bộ nhớ vì lưu toàn bộ dãy. Việc chỉ dùng vài biến tổng không làm tổng bộ nhớ trở thành `O(1)` khi mảng vẫn được lưu trong chương trình.

### 4.5. Tự tạo ca kiểm thử có mục đích

| Mục đích | Dữ liệu | Đáp án |
|---|---|---:|
| Dữ liệu nhỏ nhất và có số âm | `n = 1, k = 1`, dãy `[-7]` | −7 |
| Mọi đoạn có tổng âm | `n = 4, k = 2`, dãy `[-4, -2, -5, -1]` | −6 |
| Đoạn bắt buộc chứa toàn bộ dãy | `n = 5, k = 5`, dãy `[2, -1, 4, -2, 3]` | 6 |
| Mỗi đoạn chỉ có một phần tử | `n = 4, k = 1`, dãy `[-3, 8, 2, 5]` | 8 |
| Đoạn tốt nhất nằm cuối | `n = 4, k = 2`, dãy `[1, -5, 4, 7]` | 11 |
| Tổng vượt khả năng của số nguyên có dấu 32 bit | `n = 3, k = 3`, dãy `[1000000000, 1000000000, 1000000000]` | 3000000000 |

Mỗi ca nhắm đến một nguy cơ cụ thể: khởi tạo sai, bỏ sót đoạn cuối, sai ranh giới vòng lặp hoặc tràn số. Đó là cách kiểm thử có ích hơn việc chỉ đổi ngẫu nhiên vài con số trong ví dụ mẫu.

Với bài này, bạn còn có thể viết một lời giải chậm dễ kiểm tra và so sánh với lời giải nhanh trên nhiều dãy nhỏ. Khi hai chương trình cho kết quả khác nhau, đầu vào đó là điểm khởi đầu để điều tra; vẫn cần xác định chương trình nào sai.

## 5. Quy trình giải một bài hoàn chỉnh

### Bước 1: Diễn đạt lại yêu cầu

Nói lại bằng lời của mình: đầu vào là gì, cần tìm gì, có bao nhiêu đáp án hợp lệ và phải in gì. Nếu chưa phân biệt được “đoạn liên tiếp” với “tập phần tử bất kỳ”, chưa nên viết mã.

### Bước 2: Trích xuất ràng buộc

Ghi ra kích thước lớn nhất, miền giá trị và những điều kiện đặc biệt. Nếu có nhiều bộ kiểm thử, đọc cả giới hạn tổng kích thước trên các bộ. Việc mỗi bộ riêng lẻ nhỏ không bảo đảm tổng công việc nhỏ.

### Bước 3: Tìm cách giải và giải thích vì sao đúng

Bắt đầu từ một cách dễ hiểu, rồi tìm phần công việc có thể giảm bớt. Với hướng giải dự kiến, hãy nêu điều gì luôn đúng trong quá trình chạy, hoặc vì sao lựa chọn của thuật toán không bỏ sót đáp án.

Chưa giải thích được vì sao đúng là dấu hiệu cần kiểm tra thêm, nhất là khi dùng một quy tắc tham lam có vẻ hợp lý từ vài ví dụ.

### Bước 4: Ước lượng thời gian và bộ nhớ

Đếm quy mô công việc theo `n` hoặc các tham số của bài. Kiểm tra cả cấu trúc lưu trữ, kiểu số và các giá trị trung gian. Tràn số có thể xảy ra trong phép tính trung gian dù kết quả cuối cùng có vẻ nhỏ.

### Bước 5: Cài đặt theo ý nghĩa rõ ràng

Chọn chỉ số nhất quán, đặt tên biến theo vai trò và giữ đầu ra đúng yêu cầu. Một ý tưởng đúng có thể bị phá vỡ bởi điều kiện `<=` thay vì `<`, hoặc bởi việc cập nhật biến sai thứ tự.

### Bước 6: Kiểm thử trước khi nộp

Chạy ví dụ, ca nhỏ nhất, ca biên, ca dễ phá giả định và dữ liệu có giá trị lớn. Tự tính được đáp án của vài ca nhỏ giúp tách lỗi thuật toán khỏi lỗi cài đặt.

### Bước 7: Đọc kết quả rồi điều tra

Nếu kết quả chưa đạt, tạo một giả thuyết cụ thể rồi kiểm tra. Chẳng hạn: “Có thể tôi bỏ sót đoạn cuối” hoặc “Tổng có thể tràn kiểu số”. Sau khi sửa, chạy lại ca từng làm chương trình sai cùng các ca kiểm thử quan trọng trước đó.

Thay đổi mã không có giả thuyết dễ làm mất dấu nguyên nhân. Mỗi lần nộp nên giúp thu hẹp điều chưa biết.

## 6. Luyện thi giúp phát triển năng lực nào?

Lập trình thi đấu rèn khả năng chuyển mô tả thành mô hình, phân tích thuật toán, lập luận đúng đắn và sửa lỗi dưới áp lực thời gian. Những kỹ năng này cũng hữu ích khi xử lý các bài toán tính toán trong công việc khác.

Tuy nhiên, phạm vi một bài thi thường tập trung vào lõi thuật toán và giao diện vào/ra được quy định. Phát triển một sản phẩm còn có những yêu cầu khác như làm rõ nhu cầu người dùng, thiết kế trải nghiệm, bảo trì, triển khai và vận hành. Thành tích thi đấu phản ánh một tập năng lực có giá trị, không đo đầy đủ mọi năng lực phát triển phần mềm.

Khi luyện tập, có thể theo dõi các dấu hiệu tiến bộ cụ thể:

- Bạn đọc được ràng buộc và loại bỏ một hướng giải không phù hợp trước khi viết mã.
- Bạn giải thích được vì sao thuật toán đúng và đánh giá đúng chi phí của cài đặt.
- Bạn chủ động tạo được phản ví dụ cho một ý tưởng sai.
- Sau khi xem gợi ý, bạn có thể tự triển khai lại và giải thích từng quyết định chính.
- Bạn nhận ra lỗi đã từng gặp và giảm việc lặp lại chúng trong các bài sau.

Đọc lời giải sau khi đã thử là một cách học. Để biến việc đọc thành năng lực, hãy đóng tài liệu, tự diễn đạt lập luận, tự viết mã và kiểm tra lại. Khi tham gia thi, việc dùng tài liệu, công cụ hay trao đổi phải tuân thủ quy định của cuộc thi đó.

## 7. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu phù hợp |
|---|---|
| “Qua ví dụ mẫu nghĩa là thuật toán đúng.” | Ví dụ giúp kiểm tra cách hiểu đề; cần lập luận và kiểm thử thêm. |
| “Chỉ cần tìm công thức, mã sẽ tự đúng.” | Chỉ số, kiểu số và cách cập nhật có thể làm sai một ý tưởng đúng. |
| “Cứ đổi sang ngôn ngữ nhanh hơn là hết TLE.” | Nếu số lượng thao tác quá lớn, cần xem lại thuật toán trước. |
| “Lời giải ngắn nhất là lời giải tốt nhất.” | Mã dễ kiểm tra và đáp ứng yêu cầu thường giúp giảm lỗi hơn việc rút ngắn câu lệnh. |
| “Bài dễ thì không cần kiểm tra biên.” | Dữ liệu nhỏ nhất, số âm hoặc giá trị cực đại vẫn có thể làm lộ lỗi. |
| “Nộp AC rồi là không còn gì để học.” | Có thể tiếp tục hiểu chứng minh, giới hạn tài nguyên và cách kiểm thử lời giải. |

## 8. Tự kiểm tra

Hãy trả lời trước khi đọc phần đối chiếu.

1. Một chương trình in đúng đáp án cho mọi ví dụ trong đề nhưng dùng `O(n²)` thời gian. Có đủ cơ sở kết luận chương trình sẽ được chấp nhận không? Cần kiểm tra thêm gì?
2. Trong bài tổng đoạn dài `k`, vì sao sắp xếp dãy rồi chọn `k` phần tử lớn nhất không giải đúng yêu cầu?
3. Nếu khởi tạo `best = 0`, đầu vào `n = 1, k = 1`, dãy `[-7]` làm chương trình sai như thế nào?
4. Cài đặt minh họa dùng `vector<long long> a(n)` và một số biến tổng. Độ phức tạp bộ nhớ là gì?
5. Nhận `WA` có đủ để kết luận thuật toán sai không? Nêu hai nguyên nhân khác có thể gây ra phản hồi đó.
6. Vì sao một lần nộp `AC` vẫn nên đi kèm khả năng giải thích tính đúng đắn?

### Gợi ý đối chiếu

1. Chưa đủ. Cần xác minh tính đúng với mọi đầu vào hợp lệ, so sánh chi phí với ràng buộc và giới hạn tài nguyên, đồng thời kiểm tra bộ nhớ và định dạng vào/ra. Ký hiệu `O(n²)` tự nó chưa quyết định kết quả nếu chưa biết kích thước và môi trường.
2. Sắp xếp làm thay đổi quan hệ kề nhau. Chọn các giá trị lớn nhất tùy ý giải một yêu cầu khác với chọn một đoạn liên tiếp trong dãy ban đầu.
3. Đáp án đúng là `−7`, nhưng giá trị `0` không bị thay thế nếu chỉ cập nhật khi gặp tổng lớn hơn. Chương trình sẽ in một giá trị không thuộc bất kỳ đoạn hợp lệ nào.
4. `O(n)` vì mảng chứa `n` phần tử. Một số lượng hằng số các biến phụ không làm mất chi phí lưu mảng.
5. Chưa đủ. Ví dụ, thuật toán đúng có thể bị cài sai chỉ số, dùng kiểu số không đủ lớn hoặc in sai định dạng.
6. `AC` xác nhận kết quả đối với tiêu chí và kiểm thử của hệ thống. Lập luận giúp hiểu vì sao lời giải bao phủ mọi trường hợp được đề cho phép và giúp áp dụng ý tưởng đúng ở bài khác.

## 9. Việc nên làm ở bài luyện tập đầu tiên

Chọn một bài có mô tả ngắn và giao diện vào/ra rõ. Trước khi viết mã, ghi bốn dòng: **cần tính gì**, **ràng buộc nào quan trọng**, **vì sao cách giải đúng**, **chi phí bao nhiêu**. Sau đó cài đặt, tự tạo ít nhất ba ca có mục đích rồi mới nộp.

Sau khi nhận kết quả, ghi lại một điều học được: một giả định sai, một ca biên chưa nghĩ tới hoặc một cách giảm công việc lặp lại. Mục tiêu của vòng luyện tập là hình thành một quy trình giải bài có thể lặp lại đáng tin cậy, bên cạnh việc đạt kết quả đúng cho bài hiện tại.