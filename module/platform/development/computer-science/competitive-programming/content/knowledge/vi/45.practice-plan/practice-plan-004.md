# Tự giải trước khi đọc gợi ý và sử dụng gợi ý theo mức

Trong luyện lập trình thi đấu, một bài được hệ thống chấm chấp nhận chưa đủ để chứng minh bạn đã học được cách giải. Bạn có thể hiểu từng dòng lời giải mẫu nhưng vẫn không tự tìm ra ý tưởng cho bài tương tự. Vì vậy, lộ trình luyện tập cần phân biệt hai việc: **hoàn thành bài hiện tại** và **rèn khả năng tự giải bài tiếp theo**.

Tự giải không có nghĩa là phải ngồi bế tắc vô hạn. Dùng gợi ý cũng không phải là thất bại. Mục tiêu là tự làm phần có thể làm, nhận đúng lượng thông tin còn thiếu, rồi tiếp tục suy luận thay vì nhận toàn bộ lời giải.

## 1. Kết quả cần đạt

Sau bài này, bạn cần làm được bốn việc:

- Tạo một bản phân tích có thể kiểm tra trước khi tìm trợ giúp.
- Nhận ra mình đang thiếu cách hiểu đề, ý tưởng thuật toán, chứng minh hay kỹ năng cài đặt.
- Dùng gợi ý từ ít tiết lộ đến nhiều tiết lộ, dừng ngay khi có thể tiến tiếp.
- Kiểm tra lại khả năng giải độc lập sau khi đã đọc gợi ý hoặc lời giải.

Quy trình này dành cho **luyện tập**. Trong cuộc thi hoặc bài đánh giá, hãy tuân thủ quy định về tài liệu, trợ giúp bên ngoài và công cụ AI. Có thể dành phần đọc gợi ý cho buổi giải lại sau cuộc thi.

## 2. Thế nào mới là một lần tự giải thực sự?

Chỉ đọc đề rồi nghĩ “không biết dùng thuật toán gì” chưa phải là một lần thử đầy đủ. Trước khi mở gợi ý, hãy tạo các dấu vết sau.

| Dấu vết | Câu hỏi cần trả lời |
|---|---|
| Mô hình bài toán | Đầu vào là gì? Cần tìm giá trị, cấu hình hay số cách? |
| Ràng buộc | Kích thước nào quyết định độ phức tạp? Giá trị nào có thể gây tràn số? |
| Cách làm trực tiếp | Nếu dữ liệu rất nhỏ, bạn giải chính xác bằng cách nào? |
| Điểm nghẽn | Vòng lặp, trạng thái hoặc phép tính nào làm cách trực tiếp quá chậm? |
| Giả thuyết | Có tính chất nào giúp bỏ bớt công việc không? |
| Kiểm chứng | Bạn đã thử ví dụ nhỏ, biên hoặc phản ví dụ nào? |

Không bắt buộc phải viết một chương trình vét cạn cho mọi bài. Nhưng nên mô tả được cách trực tiếp và lý do nó đúng. Nếu cách làm trực tiếp cũng chưa rõ, gợi ý hữu ích nhất thường là về mô hình bài toán, không phải tên một cấu trúc dữ liệu.

### Phân biệt suy nghĩ có tiến triển với chờ đợi

Một khoảng thời gian có ích thường để lại thứ mới: một phản ví dụ, một bất biến dự kiến, một công thức, một cận độ phức tạp hoặc một đoạn mã đã kiểm thử.

Ngược lại, nếu bạn lặp lại cùng một ý tưởng mà không kiểm tra được điều gì mới, chỉ tăng thời gian ngồi trước màn hình không giúp nhiều. Khi đó, hãy thu hẹp câu hỏi hoặc xin một gợi ý nhỏ.

## 3. Đặt ngân sách thử sức, không biến đồng hồ thành luật cứng

Với một buổi luyện khoảng 60–90 phút, bạn có thể bắt đầu bằng khung sau:

1. **5–10 phút đầu:** đọc đề, diễn đạt lại và kiểm tra ví dụ.
2. **15–25 phút tiếp:** tìm cách trực tiếp, phân tích ràng buộc, thử cải tiến.
3. **Một điểm kiểm tra:** ghi rõ điều đang biết và đúng một nút thắt.
4. **Nếu cần, mở một mức gợi ý:** đóng nguồn gợi ý rồi làm tiếp 10–15 phút.
5. **Cuối buổi:** hoàn thiện kiểm thử hoặc đọc lời giải có chủ đích, sau đó ghi lại phần còn thiếu.

Các mốc này chỉ là điểm khởi đầu. Với bài nền tảng ngắn, có thể rút ngắn. Với bài khó nhưng bạn liên tục tìm ra tính chất mới, có thể kéo dài. Đừng đợi đủ số phút để được phép xin trợ giúp; cũng đừng mở gợi ý chỉ vì vừa hết một mốc trong khi vẫn tiến triển tốt.

Một bài quá xa kiến thức hiện tại có thể cần học trước một kỹ thuật. Khi đã xác định rõ điều đó, hãy chuyển sang bài giới thiệu kỹ thuật hoặc một bài dễ hơn cùng dạng, thay vì đo năng lực bằng số giờ bế tắc.

## 4. Chẩn đoán nút thắt trước khi xin gợi ý

Gợi ý thuật toán không chữa được mọi vấn đề.

| Biểu hiện | Bước nên làm trước | Trợ giúp phù hợp nếu vẫn kẹt |
|---|---|---|
| Không giải thích được ví dụ | Mô phỏng bằng tay, ghi từng trạng thái | Làm rõ một điều kiện hoặc cách tính đáp án |
| Có nhiều cách hiểu đề | Viết ví dụ phân biệt hai cách hiểu | Xác nhận ngữ nghĩa, chưa hỏi thuật toán |
| Có cách đúng nhưng chậm | Tính độ phức tạp, chỉ rõ phần lặp lại | Hỏi tính chất giúp giảm công việc |
| Có ý tưởng nhưng chưa tin đúng | Tìm phản ví dụ nhỏ, nêu bất biến | Hỏi vào đúng mệnh đề chưa chứng minh được |
| Mã bị Wrong Answer | So với mô phỏng hoặc vét cạn nhỏ | Một ca sai nhỏ, chưa cần mã sửa hoàn chỉnh |
| Mã bị Time Limit Exceeded | Kiểm tra số thao tác và cấu trúc dữ liệu | Xác định điểm nghẽn, không chỉ đổi ngôn ngữ |
| Runtime Error hoặc Memory Limit Exceeded | Kiểm tra chỉ số, cấp phát, ngăn xếp | Khoanh vùng lỗi thực thi hoặc cách lưu dữ liệu |

Kết quả từ hệ thống chấm là bằng chứng để điều tra, không phải mô tả đầy đủ nguyên nhân. Wrong Answer có thể đến từ tràn số chứ không chỉ sai công thức; Time Limit Exceeded có thể do vòng lặp không kết thúc chứ không chỉ do thuật toán có bậc lớn.

## 5. Thang gợi ý từ ít đến nhiều

Có thể dùng thang sau cho một bài mới. “Mức 0” nghĩa là chưa dùng trợ giúp mang thông tin lời giải.

| Mức | Nội dung được tiết lộ | Việc người học phải tự làm tiếp |
|---|---|---|
| 0 | Chỉ đề bài và ví dụ chính thức | Mô hình hóa, tìm và kiểm tra cách giải |
| 1 | Một câu hỏi định hướng hoặc chỉ ra điều kiện đáng chú ý | Tìm tính chất từ điều kiện đó |
| 2 | Một tính chất quan trọng hoặc phản ví dụ cho hướng hiện tại | Chuyển tính chất thành phương pháp |
| 3 | Họ thuật toán, cấu trúc dữ liệu hoặc ý tưởng cốt lõi | Thiết kế trạng thái, bước cập nhật và chứng minh |
| 4 | Quy trình chi tiết hoặc mã giả | Hoàn thành chứng minh và tự cài đặt |
| 5 | Lời giải đầy đủ, gồm lập luận và mã tham khảo | Tái dựng lời giải, kiểm thử và giải lại không nhìn |

Không phải bài nào cũng có đủ năm mức. Nếu một bài rất ngắn, chỉ nêu tên kỹ thuật đã tiết lộ gần hết lời giải. Hãy đánh giá **lượng thông tin thực sự nhận được**, không chỉ tên mức do nguồn gợi ý đặt.

### Quy tắc sau mỗi lần mở gợi ý

1. Chỉ đọc một mức.
2. Viết lại bằng lời của mình: “Thông tin mới là…”.
3. Đóng gợi ý, chưa cuộn xuống mức tiếp theo.
4. Chọn một hành động cụ thể: dựng ví dụ, phát biểu bất biến, viết mã giả hoặc kiểm thử.
5. Chỉ tăng mức khi đã thử hành động đó và xác định được nút thắt mới.

Nếu mức 2 đã đủ để tự tìm ra thuật toán, hãy dừng ở mức 2. Đọc thêm để “xác nhận cho chắc” trước khi thử có thể lấy mất phần suy luận bạn đang cần luyện.

## 6. Cách yêu cầu trợ giúp mà không nhận luôn đáp án

Một câu hỏi tốt có ba phần: **đã làm gì, đang kẹt ở đâu, muốn được tiết lộ đến mức nào**.

Ví dụ khi hỏi người hướng dẫn hoặc công cụ hỗ trợ:

> Tôi đã có cách duyệt mọi lựa chọn và kiểm tra từng lựa chọn, nhưng số thao tác quá lớn với n = 200000. Tôi chưa tìm được phần tính toán có thể tái sử dụng. Chỉ cho một câu hỏi định hướng về dữ kiện trong đề, chưa nêu tên thuật toán, mã giả hay mã nguồn. Sau câu hỏi đó hãy chờ tôi thử tiếp.

Khi đang gỡ lỗi:

> Tôi cho rằng bất biến của vòng lặp là [...]. Mã trả sai trên một số trường hợp. Hãy giúp tìm một đầu vào nhỏ bác bỏ bất biến hoặc cách cài đặt đó. Chưa viết lại lời giải.

Nếu nguồn trợ giúp vô tình tiết lộ nhiều hơn yêu cầu, hãy ghi nhận mức cao hơn đã thực sự đọc. Không thể “bỏ biết” một ý tưởng, nhưng có thể đánh giá tiến bộ trung thực.

Tra tài liệu cú pháp hoặc thư viện khác với đọc lời giải. Chẳng hạn, tra cách dùng một hàm không nhất thiết làm mất tính độc lập về ý tưởng. Tuy nhiên, nếu bạn biết nên dùng chính hàm đó từ lời giải của bài, thông tin định hướng ấy vẫn cần được ghi nhận.

## 7. Bài thực hành: tự thử trước khi xuống phần gợi ý

### Đề bài

Cho một dãy gồm n số nguyên dương và một số nguyên dương S. Hãy tìm độ dài lớn nhất của một **đoạn con liên tiếp không rỗng** có tổng không vượt quá S. Nếu không có đoạn như vậy, in 0.

**Đầu vào**

- Dòng đầu chứa n và S.
- Dòng thứ hai chứa n số a₁, a₂, …, aₙ.

**Ràng buộc**

- 1 ≤ n ≤ 200000.
- 1 ≤ aᵢ ≤ 1000000000.
- 1 ≤ S ≤ 100000000000000.

**Đầu ra**

- Một số nguyên là độ dài lớn nhất cần tìm.

**Ví dụ**

~~~text
Input
6 7
2 1 1 3 2 1

Output
4
~~~

Đoạn ở các vị trí 1 đến 4 có tổng 7 và độ dài 4. Hai đoạn độ dài 5 có tổng lần lượt là 9 và 8; đoạn độ dài 6 có tổng 10. Vì vậy không có đoạn hợp lệ dài hơn 4.

### Nhiệm vụ trước khi xem gợi ý

Hãy ghi lời giải dự kiến cho các câu sau:

1. Với n rất nhỏ, bạn sẽ liệt kê những đoạn nào?
2. Có thể tính tổng đoạn sau bằng cách tận dụng tổng đoạn trước không?
3. Nếu duyệt mọi cặp đầu mút, số cặp lớn đến mức nào?
4. Điều kiện “mọi phần tử đều dương” có thể giúp loại bỏ lựa chọn nào?
5. Kiểu dữ liệu nào chứa được tổng toàn bộ dãy?
6. Bạn sẽ dùng trường hợp nào để kiểm tra đáp án bằng 0 và bằng n?

Đừng xem đáp án của câu 4 như điều kiện bắt buộc để được tiếp tục. Đây chính là chỗ có thể cần một gợi ý theo mức.

### Nhật ký thử sức

Có thể ghi ngắn theo mẫu:

~~~text
Cách trực tiếp:
Vì sao đúng:
Độ phức tạp:
Tính chất đang thử khai thác:
Ví dụ đã kiểm tra:
Nút thắt hiện tại:
Mức gợi ý đã dùng:
Bước tiếp theo sau gợi ý:
~~~

Phần tiếp theo tiết lộ dần lời giải của chính bài này. Hãy dừng ở đây nếu bạn chưa hoàn thành lượt thử độc lập.

## 8. Gợi ý phân tầng cho bài thực hành

### Mức 1: nhìn lại một điều kiện

Giữ nguyên đầu trái của một đoạn. Khi thêm một phần tử vào bên phải, tổng đoạn tăng hay giảm?

Nếu một đoạn đã vượt S, việc nối thêm số dương ở bên phải có làm đoạn đó hợp lệ trở lại không?

**Dừng đọc:** thử viết câu trả lời và dùng một dãy nhỏ để kiểm tra.

### Mức 2: tìm tính đơn điệu của lựa chọn bị loại

Giả sử đoạn từ vị trí l đến r có tổng vượt S. Vì các phần tử đều dương, mọi đoạn bắt đầu tại l và kết thúc sau r cũng vượt S.

Vậy khi xử lý những đầu phải lớn dần, đầu trái đã bị loại có cần quay lại nữa không?

**Dừng đọc:** thử mô tả một cách di chuyển hai đầu mút mà không duyệt lại mọi cặp.

### Mức 3: gọi tên hướng giải

Dùng hai con trỏ để duy trì một cửa sổ liên tiếp:

- Đầu phải đi từ trái sang phải.
- Khi tổng cửa sổ vượt S, dịch đầu trái sang phải.
- Khi cửa sổ hợp lệ, dùng độ dài của nó cập nhật đáp án.

Điều cần tự làm tiếp là xác định khi nào phải thu cửa sổ nhiều lần, vì sao không bỏ sót đáp án và xử lý ra sao khi một phần tử đơn lẻ đã lớn hơn S.

**Dừng đọc:** viết mã giả và bất biến trước khi xem quy trình chi tiết.

### Mức 4: quy trình, chưa có mã nguồn

Dùng chỉ số bắt đầu từ 0:

~~~text
left = 0
sum = 0
best = 0

với right chạy từ 0 đến n - 1:
    cộng a[right] vào sum

    trong khi left <= right và sum > S:
        trừ a[left] khỏi sum
        tăng left

    best = max(best, right - left + 1)

in best
~~~

Phải dùng vòng lặp “trong khi”, không chỉ kiểm tra một lần: thêm một số lớn có thể khiến nhiều phần tử ở đầu cửa sổ cần bị loại.

Nếu thu hết cửa sổ, left = right + 1 và độ dài được tính là 0. Đây là trạng thái trung gian hợp lệ của thuật toán, không phải một đoạn không rỗng được chọn làm đáp án.

**Dừng đọc:** tự cài đặt, giải thích vì sao đáp án đúng và tự tạo các ca biên.

### Mức 5: lời giải đầy đủ để tự đối chiếu

#### Vì sao cách làm đúng?

Sau khi thu cửa sổ cho mỗi đầu phải right, tổng cửa sổ không vượt S; cửa sổ có thể rỗng.

Mỗi lần loại một đầu trái p, đoạn từ p đến đầu phải đang xét đã vượt S. Ở các lần xét sau, đầu phải chỉ tăng và mọi phần tử mới đều dương. Vì thế mọi đoạn bắt đầu tại p và kết thúc ở một đầu phải sau đó vẫn vượt S. Một đầu trái đã bị loại không thể là đầu trái của một đoạn hợp lệ về sau.

Do đó, ở thời điểm cập nhật đáp án:

- Không đầu trái nào nhỏ hơn left tạo được đoạn hợp lệ kết thúc tại right.
- Nếu cửa sổ không rỗng, đoạn từ left đến right là đoạn hợp lệ dài nhất kết thúc tại right.
- Nếu cửa sổ rỗng, không có đoạn không rỗng hợp lệ kết thúc tại right.

Thuật toán xét mọi đầu phải và lấy độ dài lớn nhất trong các ứng viên đó, nên tìm được đáp án toàn cục.

#### Độ phức tạp và kiểu số

Mỗi phần tử được thêm vào cửa sổ một lần và bị loại nhiều nhất một lần. Dù có vòng lặp nằm bên trong vòng lặp, tổng số lần tăng left không vượt n. Thời gian là O(n), không phải O(n²).

Mã dưới đây lưu toàn bộ dãy nên dùng O(n) bộ nhớ; các biến điều khiển ngoài dãy dùng O(1). Tổng dãy có thể lên đến 200000 × 1000000000 = 200000000000000. Vì vậy tổng và S cần kiểu số nguyên 64 bit; chỉ số và độ dài có thể dùng int trong ràng buộc này.

#### Mã C++17 tham khảo

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long S;
    cin >> n >> S;

    vector<long long> a(n);
    for (long long &x : a) {
        cin >> x;
    }

    int left = 0;
    int best = 0;
    long long sum = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];

        while (left <= right && sum > S) {
            sum -= a[left];
            ++left;
        }

        best = max(best, right - left + 1);
    }

    cout << best << '\n';
    return 0;
}
~~~

#### Ca kiểm thử để tự đối chiếu

Mỗi dòng dưới đây là một ca độc lập, không ghép thành một đầu vào nhiều bộ test.

| n, S | Dãy | Kết quả | Điều cần kiểm tra |
|---|---|---:|---|
| 1, 5 | [5] | 1 | Tổng bằng đúng S được chấp nhận |
| 1, 4 | [5] | 0 | Không có đoạn hợp lệ |
| 4, 10 | [1, 2, 3, 4] | 4 | Cả dãy hợp lệ |
| 3, 2 | [3, 4, 5] | 0 | Cửa sổ nhiều lần bị thu rỗng |
| 5, 4 | [2, 2, 10, 1, 1] | 2 | Một phần tử lớn chia các vùng hợp lệ |
| 4, 3 | [1, 1, 1, 1] | 3 | Cần loại phần tử sau khi thêm mới |
| 3, 3000000000 | [1000000000, 1000000000, 1000000000] | 3 | Tổng vượt miền int 32 bit |

Với dữ liệu nhỏ, có thể đối chiếu bằng cách duyệt mọi đầu trái, cộng dồn lần lượt các phần tử ở bên phải và lấy độ dài lớn nhất khi tổng không vượt S. Cách kiểm chứng này dùng O(n²) thời gian nhưng dễ kiểm tra độc lập với thao tác dịch cửa sổ.

## 9. Sau khi dùng gợi ý: biến lời giải thành năng lực

### 9.1. Viết lại phần đã thiếu

Đừng chỉ ghi “học được hai con trỏ”. Hãy ghi cụ thể:

> Tôi đã biết cách duyệt mọi đoạn nhưng chưa nhận ra đầu trái đã bị loại sẽ không bao giờ hữu ích trở lại vì các phần tử đều dương. Gợi ý về tính đơn điệu giúp tôi bỏ được việc xét lại các đầu trái đó.

Dòng ghi này cho biết lần luyện tiếp theo cần tập nhận diện tính chất nào.

### 9.2. Đóng nguồn và tái dựng

Sau khi đối chiếu:

1. Đóng gợi ý và mã tham khảo.
2. Viết lại ý tưởng, bất biến, độ phức tạp và lý do cần số 64 bit.
3. Cài đặt từ đầu mà không sao chép.
4. Chạy ca tự tạo trước khi nộp.
5. Khi bị chấm sai, tự khoanh vùng nguyên nhân trước khi mở lại lời giải.

Chép đúng mã hoặc nhớ vị trí từng dòng chưa đủ. Bạn cần giải thích được vì sao vòng thu cửa sổ không bỏ sót một đáp án tốt hơn.

### 9.3. Giải lại sau một khoảng cách

Có thể chọn giải lại sau 24–48 giờ, rồi thử một bài cùng tính chất sau khoảng một tuần. Đây là lịch gợi ý để đưa vào lộ trình cá nhân, không phải thời hạn bắt buộc.

Ở lần giải lại, bỏ nhãn kỹ thuật của bài nếu có thể. Ghi riêng hai kết quả:

- **Tái dựng:** có giải lại được bài cũ mà không nhìn không?
- **Chuyển giao:** có nhận ra tính chất tương tự trong một bài chưa gặp không?

Giải lại bài cũ bằng trí nhớ là tín hiệu tốt nhưng không thay thế bài kiểm tra chuyển giao.

### 9.4. Thử phá điều kiện của lời giải

Một câu tự kiểm tra quan trọng: nếu cho phép số âm, thuật toán trên còn đúng không?

Ví dụ biến thể ngoài ràng buộc gốc: dãy [5, -4, 1], S = 2. Cả dãy có tổng 2 nên đáp án là 3. Nhưng cách làm trên loại 5 ngay ở đầu và không quay lại đầu trái đó, nên không tìm được đoạn dài 3.

Tính chất bị mất là: một đoạn đang vượt S có thể trở nên hợp lệ sau khi thêm số âm. Bài học cần nhớ là **điều kiện làm phép loại bỏ an toàn**, không phải cứ thấy đoạn con thì dùng hai con trỏ.

## 10. Theo dõi tiến bộ mà không tự đánh lừa

Nhật ký nên ghi kết quả chấm và mức trợ giúp thành hai cột riêng.

| Thông tin | Ví dụ ghi |
|---|---|
| Kết quả | Accepted |
| Mức trợ giúp cao nhất đã đọc | Mức 2: tính chất của đầu trái bị loại |
| Phần tự làm | Tự thiết kế vòng lặp, chứng minh, cài đặt |
| Lỗi cần nhớ | Ban đầu dùng int cho tổng |
| Lần giải lại | Chưa làm / đã tự giải không nhìn |
| Bước luyện tiếp | Một bài mới cần phát hiện tính đơn điệu |

Accepted sau mức 5 là **bài đã học qua lời giải**, không nên gộp vào số bài giải độc lập. Ngược lại, một bài chưa Accepted nhưng bạn đã tự tìm được thuật toán đúng và chỉ còn một lỗi cài đặt cũng cung cấp thông tin tiến bộ đáng ghi nhận. Đừng biến nhãn này thành cuộc thi thành tích; nó giúp chọn đúng bài và đúng mức hỗ trợ.

Nếu nhiều bài liên tiếp đều cần gợi ý mức 3–5 cho cùng một kỹ thuật, hãy lùi về học kỹ thuật đó và làm các bài đơn giản hơn. Nếu hầu hết bài đều được giải ngay mà không cần thử giả thuyết hoặc chứng minh, có thể tăng dần độ khó.

## 11. Checklist dùng ngay cho buổi luyện tới

**Trước gợi ý**

- [ ] Tôi đã diễn đạt lại đề và hiểu ràng buộc.
- [ ] Tôi có cách trực tiếp hoặc biết chính xác vì sao chưa xây dựng được nó.
- [ ] Tôi đã thử ít nhất một giả thuyết trên dữ liệu nhỏ.
- [ ] Tôi đã nêu đúng nút thắt cần trợ giúp.

**Khi dùng gợi ý**

- [ ] Tôi chỉ mở một mức vừa đủ.
- [ ] Tôi ghi thông tin mới và đóng nguồn trước khi làm tiếp.
- [ ] Tôi chưa đọc mức tiếp theo chỉ để xác nhận một hướng chưa tự kiểm tra.

**Sau khi giải**

- [ ] Tôi giải thích được tính đúng đắn và chi phí thời gian, bộ nhớ.
- [ ] Tôi đã thử các ca biên, không chỉ ví dụ trong đề.
- [ ] Tôi ghi mức trợ giúp thực tế, không chỉ kết quả Accepted.
- [ ] Tôi có một lượt tái dựng hoặc một bài chuyển giao trong lộ trình luyện.

Nguyên tắc cốt lõi: **tự suy luận đến một nút thắt cụ thể, xin lượng thông tin nhỏ nhất đủ tháo nút thắt đó, rồi quay lại tự làm.**
