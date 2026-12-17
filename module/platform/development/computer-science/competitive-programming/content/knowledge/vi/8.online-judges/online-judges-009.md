# Sử dụng phản hồi của hệ thống chấm để định hướng điều tra lỗi

Một verdict cho biết điều hệ thống chấm đã quan sát và phân loại trong một lần nộp. Nó giúp chọn hướng điều tra, nhưng thường không chỉ rõ nguyên nhân. Wrong Answer có thể đến từ mô hình sai, ý tưởng sai, tràn số hoặc đầu ra thừa. Time Limit Exceeded có thể đến từ độ phức tạp lớn hoặc một vòng lặp không tiến lên.

Cách sử dụng phản hồi hiệu quả là chuyển nó thành chuỗi **bằng chứng → giả thuyết → ca kiểm tra → nguyên nhân → thay đổi được xác nhận**. Khi đó, mỗi lần sửa có một lý do có thể kiểm chứng, thay vì thay mã ngẫu nhiên rồi chờ verdict đổi màu.

Bài học hướng dẫn đọc kết quả đúng mức, ưu tiên giả thuyết và tạo ca cục bộ để phân biệt chúng. Ví dụ xuyên suốt là bài tìm đoạn liên tiếp ngắn nhất có tổng đủ một ngưỡng. Các tình huống verdict trong bài là tình huống giả định phục vụ học tập, không phải kết quả đã nộp hoặc đo trên một nền tảng cụ thể.

## 1. Tách điều đã quan sát khỏi điều đang đoán

### 1.1. Ba lớp thông tin

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| Quan sát trực tiếp | Lần nộp A nhận Wrong Answer | Một đầu ra không được chấp nhận theo cơ chế chấm của lần ấy |
| Giả thuyết | Có thể dùng sai dấu so sánh ở ngưỡng | Cần dữ liệu phân biệt để xác nhận hoặc bác bỏ |
| Nguyên nhân đã xác nhận | Ca một phần tử bằng ngưỡng trả 0 vì mã dùng `>` | Có đầu vào hợp lệ, kết quả đúng và đường thực thi giải thích sai lệch |

Không viết “bị WA do số lớn” chỉ vì ca mẫu nhỏ chạy được. Hãy viết “đã qua mẫu; cần kiểm tra giả thuyết tràn số bằng ca có tổng vượt 32 bit”. Hai cách diễn đạt dẫn tới hai chất lượng điều tra khác nhau.

Tương tự, “test 12 sai” là quan sát nếu hệ thống công bố số đó. “Test 12 chắc là dữ liệu cực đại” là phỏng đoán nếu không có mô tả tương ứng.

### 1.2. Mỗi phản hồi có phạm vi

Phản hồi thuộc một phiên bản mã, lựa chọn ngôn ngữ, cấu hình và lần chấm cụ thể. Trước khi diễn giải, xác nhận bạn đang đọc đúng lần nộp.

Một lần Accepted của bản trước không xác nhận bản sau đã đổi kiểu hoặc điều kiện. Một lần chạy cục bộ đúng không tự là Accepted. Một phép đo trên máy cá nhân không tự mô tả chính xác cách hệ thống chấm tính thời gian hoặc bộ nhớ.

Ghi rõ phạm vi giúp bạn dùng bằng chứng mà không mở rộng quá điều nó đã kiểm tra.

### 1.3. Kết quả không nhất thiết loại trừ các lỗi khác

Một chương trình có thể vừa quá chậm vừa trả sai. Nếu hệ thống dừng ở giới hạn thời gian, nó có thể chưa phản ánh lỗi đầu ra. Sau khi giảm thời gian, Wrong Answer mới xuất hiện không có nghĩa lần tối ưu chắc chắn đã gây lỗi.

Tương tự, Compile Error khiến chương trình chưa được chạy theo cách yêu cầu, nên không cung cấp bằng chứng về độ đúng trên test. Hết CE là bước cần thiết để tiếp tục kiểm tra, không phải bảo đảm thuật toán.

Cơ chế ưu tiên verdict và dừng sớm khác nhau giữa hệ thống; chỉ kết luận theo những gì lần chấm đã công bố.

## 2. Chọn hướng điều tra từ nhóm phản hồi

Bảng sau là định hướng chung, không thay thế tài liệu về verdict của nền tảng cụ thể:

| Phản hồi | Bằng chứng trực tiếp | Những hướng kiểm tra ban đầu |
|---|---|---|
| Compilation Error | Quá trình chuẩn bị không tạo được chương trình hợp lệ theo yêu cầu | Thông báo compiler, tệp nguồn, chuẩn, thư viện, chữ ký và liên kết |
| Runtime Error | Có lỗi được ghi nhận khi thực thi | Ca tái hiện, chỉ số, chia cho 0, đệ quy, cấp phát, trạng thái chưa hợp lệ |
| Wrong Answer | Đầu ra không được checker chấp nhận ở phần đã đánh giá | Mô hình, chứng minh, biên, kiểu số, quy tắc hòa, định dạng |
| Time Limit Exceeded | Vượt hạn thời gian theo cơ chế áp dụng | Tổng công việc, vòng lặp tiến triển, thao tác ẩn, nhập xuất, log |
| Memory Limit Exceeded | Vượt hạn bộ nhớ theo chỉ số hệ thống dùng | Số trạng thái, bản sao, dung lượng giữ lại, container, ngăn xếp và dữ liệu tạm |
| Accepted hoặc điểm đạt được | Các kiểm tra tương ứng của lần chấm đã được đáp ứng | Ghi kết quả thật, đối chiếu phạm vi nhóm nếu có, giữ khả năng giải thích lời giải |

Đọc chi tiết kèm verdict trước khi tạo giả thuyết. Một thông báo về dòng biên dịch cụ thể hữu ích hơn việc đoán từ tên CE. Nếu hệ thống công bố dữ liệu, checker message hoặc nhóm bị lỗi, dùng đúng thông tin được cung cấp và được phép truy cập.

Không giả định mọi hệ thống có các trường chi tiết giống nhau. Nếu thiếu đầu vào lỗi, tiến hành điều tra từ mô hình và cài đặt bằng ca tự tạo.

## 3. Quy trình điều tra có thể lặp lại

### 3.1. Cố định bằng chứng

Lưu hoặc ghi nhận:

```text
Bài và lần nộp:
Phiên bản mã:
Ngôn ngữ và lựa chọn chạy:
Verdict và chi tiết hệ thống công bố:
Ca đã chạy cục bộ:
Đầu ra mong đợi và thực tế nếu có:
```

Không cần sao chép mọi thông tin của giao diện vào nhật ký. Chọn đủ để biết bản mã nào tạo kết quả nào và có thể tái hiện những phép thử quan trọng.

Nếu biên dịch bản mới thất bại nhưng tệp thực thi cũ còn tồn tại, chạy tệp cũ không xác nhận mã mới. Xác nhận bước tạo chương trình thành công trước khi dùng kết quả chạy để sửa logic.

### 3.2. Lập một số giả thuyết cụ thể

Một giả thuyết tốt dự đoán được hành vi:

- “Nếu dùng `>` thay `>=`, ca tổng đúng bằng ngưỡng sẽ bị bỏ.”
- “Nếu giữ tổng bằng int 32 bit, ca tổng ba tỷ có thể vi phạm miền biểu diễn.”
- “Nếu không giảm biến đếm trong vòng lặp, ca đã đủ ngưỡng có thể không kết thúc.”
- “Nếu in log ra stdout, file kết quả sẽ có token ngoài hợp đồng.”

Câu “code có bug” không giúp chọn phép thử. Câu “thuật toán chắc sai” còn quá rộng nếu chưa chỉ ra lựa chọn hoặc trạng thái nào bị nghi ngờ.

Ưu tiên theo bằng chứng, mức liên quan với mã và công sức kiểm tra. Không nhất thiết kiểm tra mọi lỗi có thể tưởng tượng trước khi xem dòng đang dùng sai kiểu rõ ràng.

### 3.3. Tạo ca phân biệt

Một ca phân biệt làm các giả thuyết dự đoán khác nhau. Ví dụ, một phần tử đúng bằng ngưỡng kiểm tra dấu so sánh nhưng không phải ca hữu ích để phân biệt hai thuật toán đều xử lý dấu bằng đúng mà chỉ sai ở số lớn.

Giữ ca nhỏ nhất đủ để tính tay. Với mỗi ca, xác định đáp án trước khi chạy chương trình đang bị nghi ngờ. Nếu chưa biết kết quả đúng, bạn chưa có một phép đối chiếu đáng tin.

### 3.4. Tìm điểm sai đầu tiên

Sau khi tái hiện, truy vết các trạng thái liên quan đến giả thuyết. Tìm lúc chương trình bắt đầu khác với ý nghĩa biến hoặc bất biến, thay vì chỉ nhìn số cuối.

Với tổng tiền tố, có thể là lần cộng đầu tiên vượt miền. Với cửa sổ, có thể là bước trừ sai phần tử. Với đồ thị, có thể là một đỉnh được đưa vào hàng đợi nhiều lần trước khi đánh dấu.

Log phải có tên và chỉ số đủ để đối chiếu. Tắt log chi tiết khi đo tài nguyên hoặc chuẩn bị bản nộp.

### 3.5. Sửa nguyên nhân, chạy lại phần liên quan

Một thay đổi cần có lý do thống nhất, không chỉ một nhánh đặc biệt cho ca vừa tìm được. Sau sửa:

1. Chạy lại ca gây lỗi.
2. Chạy các ca biên có liên quan đến điều vừa đổi.
3. Đối chiếu nhỏ nếu thay thuật toán hoặc trạng thái quan trọng.
4. Kiểm tra tài nguyên nếu thay kích thước, kiểu hoặc số thao tác.
5. Nộp đúng bản đã kiểm tra nếu công việc yêu cầu nộp.

Không cần lặp lại mọi phép đo khi chỉ sửa một nhãn output và không có vấn đề tài nguyên chưa giải quyết. Phạm vi kiểm tra phải phù hợp thay đổi và điều còn bất định.

## 4. Ví dụ xuyên suốt: đoạn ngắn nhất có tổng đủ ngưỡng

### 4.1. Đề bài minh họa

Cho dãy n số nguyên không âm và số nguyên dương S. Tìm độ dài nhỏ nhất của một đoạn liên tiếp không rỗng có tổng **ít nhất S**. Nếu không có đoạn như vậy, in 0.

Dữ kiện:

```text
1 ≤ n ≤ 200 000
0 ≤ a[i] ≤ 10⁹
1 ≤ S ≤ 10¹⁴
Đầu vào có đúng một bộ dữ liệu.
```

Đầu vào gồm n, S rồi n số. Đầu ra chỉ là một số nguyên, không in hai đầu đoạn hoặc lời giải thích.

Ca tự kiểm tra:

```text
Input
6 6
2 1 0 3 2 4

Output
2
```

Hai phần tử cuối có tổng 6 nên có đoạn dài 2. Không phần tử nào đạt 6, vì vậy không có đáp án dài 1; độ dài tối ưu đúng là 2.

### 4.2. Thuật toán dự kiến

Giữ cửa sổ với đầu trái left, duyệt đầu phải right từ trái sang phải. Thêm phần tử mới vào tổng. Khi tổng đã đạt S:

1. Cập nhật độ dài tốt nhất.
2. Bỏ phần tử ở đầu trái và tăng left để thử một đoạn ngắn hơn cùng đầu phải.
3. Lặp đến khi tổng nhỏ hơn S.

Các phần tử không âm bảo đảm bỏ đầu trái không làm tổng tăng. Mỗi con trỏ chỉ tăng nên số lần dịch là O(n).

Mô hình và ý tưởng này tạo căn cứ cho điều tra. Nếu mã làm khác, có thể là lỗi cài đặt; nếu một lập luận của thuật toán không đúng trên miền đề, cần sửa ở tầng ý tưởng.

## 5. Dùng Wrong Answer để đặt câu hỏi có mục tiêu

### 5.1. Tình huống giả định: mẫu đúng nhưng lần chấm bị WA

Thông tin này chưa nói ca ẩn thuộc dạng gì. Dựa trên mã của bài cửa sổ, có thể lập bảng:

| Giả thuyết | Ca nhỏ hợp lệ | Đáp án | Dấu hiệu cần quan sát |
|---|---|---:|---|
| Dùng tổng lớn hơn S, bỏ tổng bằng S | `n=1, S=6, a=[6]` | 1 | Điều kiện vòng thu hẹp có chấp nhận dấu bằng không? |
| Trả nhầm giá trị khi không có đoạn | `n=2, S=4, a=[1,2]` | 0 | Biến đánh dấu chưa có đáp án được chuyển ra sao? |
| Khởi tạo hoặc cập nhật sai ở đầu dãy | `n=2, S=5, a=[5,0]` | 1 | Cửa sổ đầu tiên được xét chưa? |
| Không thử đủ các đầu trái | `n=4, S=6, a=[1,1,2,6]` | 1 | Một đầu phải có được thu hẹp nhiều lần không? |
| Coi số 0 là hết dữ liệu hoặc dịch sai | `n=3, S=3, a=[0,0,3]` | 1 | Các số 0 có được đọc và bỏ đúng vị trí không? |
| Tổng hoặc S lưu bằng kiểu nhỏ | `n=3, S=3000000000, a=[1000000000,1000000000,1000000000]` | 3 | Kiểu của dữ liệu và phép cộng trung gian |
| Thừa thông tin trên stdout | Một ca bất kỳ có đáp án biết trước | Theo ca | File kết quả có đúng một token số nguyên không? |

Các dòng là các lần chạy độc lập, không phải một đầu vào nhiều bộ. Không dán tất cả vào một lần chạy của chương trình chỉ đọc một bộ rồi coi dữ liệu chưa xử lý là lỗi.

### 5.2. Một ca đạt không loại được mọi giả thuyết

Nếu ca `[6]`, S=6 đúng, dấu bằng ở đường xử lý đó có thể đã được dùng đúng. Nhưng vẫn có thể có dấu sai ở một nhánh khác hoặc lỗi kiểu số trên ca lớn.

Nếu ca ba số một tỷ đúng trong một lần chạy của bản dùng kiểu nhỏ, không dùng kết quả tình cờ ấy làm bằng chứng an toàn. Cận đã cho thấy miền biểu diễn không đủ; hành vi số nguyên có dấu vượt miền trong C++ không được bảo đảm.

Kiểm thử cung cấp dữ liệu cụ thể; phân tích miền số và chứng minh vẫn cần để xác nhận cả miền.

### 5.3. Đối chiếu trực tiếp thay vì sửa theo số cuối

Với dữ liệu nhỏ, lời giải đối chứng có thể liệt kê mọi đoạn:

```python
def shortest_direct(values, target):
    best = len(values) + 1
    for left in range(len(values)):
        total = 0
        for right in range(left, len(values)):
            total += values[right]
            if total >= target:
                best = min(best, right - left + 1)
    return 0 if best == len(values) + 1 else best
```

Hàm bám trực tiếp điều kiện tổng ít nhất target, không dùng quy tắc dịch cửa sổ. Thời gian O(n²), bộ nhớ phụ O(1), chỉ dùng cho dữ liệu nhỏ phù hợp.

Đối chứng cũng có thể sai. Trước khi dùng cho nhiều ca, xác nhận các trường hợp tính tay như không có đáp án, một phần tử đúng ngưỡng và có số 0.

Nếu hai lời giải lệch, lưu đầu vào, kết quả đối chứng và kết quả thực tế. Không cần biết dữ liệu ẩn của hệ thống để có một phản ví dụ hợp lệ riêng.

## 6. Dùng Runtime Error để kiểm tra phạm vi trạng thái

### 6.1. Giả thuyết cần gắn với truy cập cụ thể

Trong bài cửa sổ, những điểm đáng xem có thể là:

- Duyệt right tới n và truy cập a[n] thay vì dừng trước n.
- Dùng left sau khi đã tăng ra ngoài phạm vi do điều kiện sai.
- Tạo vector rỗng rồi truy cập bằng chỉ số mà chưa resize.
- Đọc S vào kiểu không phù hợp rồi tiếp tục với trạng thái luồng lỗi.

Không phải mọi RE đều đến từ các điểm này. Dựa trên thông báo và mã thật để chọn nơi điều tra.

Với S dương và dãy không âm, một cửa sổ rỗng có tổng 0, nên không còn thỏa tổng ≥ S. Thuật toán đúng phải dừng thu hẹp trước khi đọc một phần tử ngoài cửa sổ hợp lệ. Nếu chương trình vẫn tiến ra ngoài, xem phép cập nhật hoặc kiểu số đã phá bất biến ở đâu.

### 6.2. Tìm điểm đầu, không chỉ nơi chương trình dừng

Một truy cập sai có thể làm hỏng dữ liệu rồi chỉ gây lỗi rõ ở câu lệnh sau. Vị trí dừng là một đầu mối, chưa luôn là nơi gốc của lỗi.

Công cụ kiểm tra cục bộ phù hợp có thể giúp phát hiện một số truy cập hoặc hành vi không hợp lệ trên các ca đã chạy. Ghi cấu hình đó riêng; không dùng mức thời gian, bộ nhớ có kiểm tra bổ sung như số đo trực tiếp của bản nộp.

Nếu thay một kiểu hoặc thêm log làm lỗi biến mất, tiếp tục tìm nguyên nhân. Không xem biến mất triệu chứng là chứng minh chương trình đã an toàn.

## 7. Dùng TLE để phân biệt quy mô lớn và vòng lặp không tiến lên

### 7.1. Bắt đầu bằng một ca nhỏ có thời gian dự kiến rõ

Giả sử mã có vòng `while (currentSum >= target)` nhưng quên trừ phần tử hoặc tăng left. Với một phần tử đã đủ ngưỡng, nó có thể lặp mãi ngay ở n=1.

Một ca nhỏ phát hiện điều này nhanh hơn việc tạo n tối đa rồi chờ hết thời gian. Kiểm tra đại lượng tiến triển: mỗi lượt while phải bỏ một phần tử khỏi cửa sổ và left tăng.

Ngược lại, nếu mã liệt kê mọi đoạn rồi cộng dần, nó có thể hoàn thành ca nhỏ nhưng có O(n²) công việc. Khi n=200000, có hơn 20 tỷ đoạn, không phù hợp với ngân sách thời gian ngắn thông thường.

Hai nguồn TLE cần hai thay đổi khác nhau: sửa tiến triển hoặc chọn thuật toán tốt hơn.

### 7.2. Xác nhận chi phí thật của cài đặt

Một bản dự kiến hai con trỏ O(n) có thể vô tình:

- Tính lại tổng cả cửa sổ mỗi lần dịch.
- Xóa đầu vector ở mỗi bước, làm phần tử còn lại bị dịch.
- Tạo một bản sao dãy trong hàm được gọi cho từng vị trí.
- In toàn bộ cửa sổ ở mỗi lượt.

Đếm tổng số công việc các thao tác ấy thực hiện, không chỉ đếm số lần tăng con trỏ trong ý tưởng.

Khi đo, phân biệt thời gian đọc, xử lý và xuất nếu cần thu hẹp. Không kết luận thuật toán chính chậm từ một phép đo bao gồm cả lời giải đối chứng bậc hai hoặc bộ sinh đang chạy cùng.

### 7.3. Đừng sửa TLE bằng cách giảm kiểm tra hợp lệ tùy ý

Bỏ qua một phần phần tử, dừng sau một số vòng cố định hoặc không xét ca lớn có thể làm chương trình nhanh hơn nhưng sai hợp đồng.

Một tối ưu cần giải thích vì sao công việc bị bỏ không còn cần cho đáp án. Hai con trỏ có cơ sở nhờ số không âm và cách xử lý các đầu trái, không phải nhờ thử một số ít đoạn rồi hy vọng đủ.

## 8. Dùng MLE để kiểm tra thông tin đang giữ

Bài cửa sổ chỉ cần mảng n phần tử, các biến đầu mút và tổng; không cần bảng cho mọi cặp đầu trái, đầu phải. Nếu mã lưu mọi đoạn, bộ nhớ có thể tăng O(n²) dù cuối cùng chỉ in một số.

Những giả thuyết khác gồm bản sao của mảng, danh sách log giữ trong bộ nhớ, đầu vào đã split còn giữ đồng thời với các biểu diễn khác hoặc container không được đặt lại trong một thiết kế nhiều bộ.

Tính số mục và số byte theo kiểu thực tế. Phân biệt size với capacity, dữ liệu trực tiếp với vùng cấp phát bên trong và bộ nhớ hiện tại với bộ nhớ đỉnh.

Nếu giảm kiểu tổng xuống int để tiết kiệm một vài byte nhưng cận tổng vẫn là `2 × 10¹⁴`, bạn đã đổi một vấn đề tài nguyên thành lỗi đáp án. Chọn thay đổi ở cấu trúc chi phối và bảo toàn miền số.

Nếu hệ thống báo MLE nhưng phép tính vùng dữ liệu chính rất nhỏ, tìm cấp phát gián tiếp và số trạng thái phát sinh trước khi khẳng định hệ thống báo sai.

## 9. Một bản cài đặt làm cơ sở tự đối chiếu

C++17 cho bài minh họa:

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;

    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    int left = 0;
    int bestLength = n + 1;
    long long currentSum = 0;

    for (int right = 0; right < n; ++right) {
        currentSum += values[right];
        while (currentSum >= target) {
            bestLength = min(bestLength, right - left + 1);
            currentSum -= values[left];
            ++left;
        }
    }

    cout << (bestLength == n + 1 ? 0 : bestLength) << '\n';
    return 0;
}
```

### 9.1. Căn cứ để dùng mã làm đối chiếu

Trước mỗi lần xét while, currentSum là tổng cửa sổ từ left đến right. Khi đủ ngưỡng, cửa sổ đó hợp lệ nên được dùng cập nhật đáp án. Bỏ đúng phần tử left rồi tăng left giữ ý nghĩa tổng cho cửa sổ tiếp theo.

Mỗi đầu trái bị bỏ sau khi đã được ghép với một đầu phải tạo tổng đủ ngưỡng. Ở cùng đầu trái ấy, đầu phải xuất hiện về sau chỉ tạo đoạn dài hơn, nên không thể cải thiện độ dài tốt nhất đã ghi cho nó. Vì thế không cần quay lại đầu trái đã bỏ.

Sau khi while dừng, tổng cửa sổ còn lại nhỏ hơn S. Vì mọi phần tử không âm, mọi cửa sổ cùng đầu phải mà bắt đầu muộn hơn cũng không thể có tổng lớn hơn để đạt S. Thuật toán đã xử lý đủ các ứng viên có thể cải thiện kết quả ở bước đó.

Mỗi con trỏ tăng nhiều nhất n lần. Thời gian O(n), bộ nhớ O(n) cho dãy, bộ nhớ phụ ngoài dãy O(1). Tổng không vượt `2 × 10¹⁴`, nên long long phù hợp trên môi trường thi có miền 64 bit có dấu thông dụng.

Các giả thiết S dương và phần tử không âm là thành phần của lập luận. Nếu đề khác cho S bằng 0 hoặc có số âm, không tự dùng nguyên vòng lặp và chứng minh này.

### 9.2. Phạm vi bằng chứng của ví dụ

Mã và các đáp án trong bài là hướng dẫn cùng tự đối chiếu bằng lập luận. Bài học không tuyên bố đã biên dịch, chạy bộ sinh, đo hiệu năng hoặc nộp trên một hệ thống cụ thể.

Muốn có báo cáo thực hành, chạy đúng bản và ghi kết quả thật. Một bảng dự kiến dù được tính kỹ vẫn khác một lần chạy quan sát hoặc một verdict chính thức.

## 10. Thu nhỏ ca và cập nhật mức tin cậy

### 10.1. Giữ lỗi trong khi giảm dữ liệu

Nếu một ca dài gây sai, thử bỏ đoạn đầu, cuối hoặc các phần tử không cần. Sau mỗi thay đổi:

1. Xác nhận đầu vào vẫn hợp lệ.
2. Tính lại kết quả đối chứng.
3. Chạy chương trình cần kiểm tra.
4. Chỉ giữ phép rút gọn nếu sai lệch còn tồn tại.

Giảm n có thể làm mất lỗi tràn; bỏ một phần tử 0 có thể làm mất cấu hình khiến vòng thu hẹp sai. Thu nhỏ là một chuỗi kiểm chứng, không phải xóa tùy ý rồi coi nguyên nhân giữ nguyên.

Không cần tìm ca nhỏ nhất tuyệt đối nếu đã có ca đủ rõ để giải thích cơ chế. Nếu muốn khẳng định nhỏ nhất, phải nêu tiêu chí và có căn cứ loại các ca nhỏ hơn.

### 10.2. Ghi cả điều giả thuyết chưa giải thích được

Ví dụ, đổi tổng sang long long sửa ca ba tỷ nhưng ca tổng đúng bằng S vẫn sai. Khi ấy có ít nhất một nguyên nhân khác chưa giải quyết; không nên gọi thay đổi kiểu là đã sửa toàn bộ WA.

Ngược lại, một ca không có đáp án đúng không bác bỏ giả thuyết về dấu bằng nếu ca ấy không chạm dấu bằng. Dùng phép thử đúng câu hỏi để tránh kết luận quá rộng.

Một bảng nhỏ có thể theo dõi:

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng chưa giải thích | Trạng thái |
|---|---|---|---|
| Tổng tràn kiểu 32 bit | Cận tổng vượt miền; lỗi ở ca tổng lớn | Ca nhỏ bằng ngưỡng vẫn sai | Một nguyên nhân đã xác nhận, chưa giải thích hết |
| Sai dấu ngưỡng | Mã dùng `>`; ca một phần tử bằng S bị bỏ | Không giải thích lỗi số lớn | Nguyên nhân riêng cần sửa |

Mục tiêu là hiểu đủ để sửa lời giải, không phải tạo một hồ sơ dài cho từng lỗi đơn giản.

## 11. Nộp lại để xác nhận, không dùng làm nguồn phỏng đoán duy nhất

Trước khi nộp bản sửa, biết điều gì đã thay đổi và ca nào đã xác nhận nó. Nếu cùng mã và cùng cấu hình không có thông tin mới, việc nộp lặp lại thường không cung cấp thêm hiểu biết.

Khi nhận verdict mới:

- Nếu đạt, lưu đúng phiên bản và kết quả thực tế.
- Nếu lỗi cùng nhóm, xem giả thuyết còn lại hoặc cách sửa chưa bao phủ hết miền.
- Nếu chuyển nhóm, kiểm tra lớp mới mà không vội kết luận lần sửa gây ra mọi vấn đề.
- Nếu điểm thay đổi, đọc quy tắc nhóm và phản hồi chi tiết trước khi gán nguyên nhân.

Không cố suy chính xác dữ liệu ẩn chỉ bằng cách chèn đầu ra đặc biệt cho từng lần nộp. Hướng điều tra cần bám vào hợp đồng và các đầu vào hợp lệ có thể tự giải thích.

Sau Accepted, ghi điều đã học: giả thiết thuật toán dùng, ca biên gây lỗi, nguyên nhân đầu tiên đã xác nhận và cách tránh lặp lại. Việc này biến phản hồi chấm thành năng lực, thay vì chỉ một kết quả của riêng bài.

## 12. Nhật ký ngắn và bài tập tự đối chiếu

Mẫu ghi một vòng điều tra:

```text
Quan sát:
Phiên bản mã và cấu hình:
Giả thuyết có thể kiểm tra:
Ca phân biệt và đáp án độc lập:
Kết quả quan sát:
Điểm đầu tiên vi phạm mô hình hoặc bất biến:
Nguyên nhân đã xác nhận:
Thay đổi:
Ca chạy lại và kiểm tra tài nguyên liên quan:
Verdict thật của bản mới nếu có:
Điều còn chưa giải thích:
```

Hãy trả lời trước khi đọc gợi ý:

1. Mẫu đúng nhưng bị WA có chứng minh ca ẩn dùng số lớn không?
2. Một ca một phần tử bằng S giúp kiểm tra giả thuyết nào rõ nhất trong bài cửa sổ?
3. Chương trình TLE cả ở n=1 nên kiểm tra tiến triển hay lập tức đổi sang thuật toán khác?
4. Sau sửa TLE, chương trình nhận WA. Có thể kết luận chắc chắn tối ưu vừa làm sai kết quả không?
5. Hai chương trình dùng cùng công thức tiền tố cho cùng kết quả có phải nguồn đối chứng độc lập hoàn toàn không?
6. Vì sao cần lưu chỉ số truy vấn hoặc bước sai đầu tiên thay vì chỉ lưu đáp án cuối?
7. Nếu bộ so sánh đầu ra báo khác trong bài cho nhiều phương án, cần kiểm tra thêm gì?
8. Trước khi nộp lại, ngoài việc tệp đã lưu, cần xác nhận điều gì về bản vừa sửa?

### Gợi ý đối chiếu

1. Không. Đó chỉ là một giả thuyết; cần cận số và ca phân biệt cụ thể.
2. Dấu `>=` so với `>` và việc xét được cửa sổ đầu tiên.
3. Trước hết kiểm tra đại lượng tiến triển và điều kiện vòng lặp, vì một ca rất nhỏ đúng ra chỉ cần công việc hữu hạn rất ít.
4. Không. Lỗi đáp án có thể đã có từ trước nhưng chưa được phản ánh do lần chạy bị dừng ở giới hạn.
5. Không. Chúng có thể cùng sai chỉ số hoặc mô hình; cộng trực tiếp trên dữ liệu nhỏ tạo một căn cứ khác.
6. Điểm sai đầu giúp thu hẹp phép cập nhật hoặc dữ liệu gây lỗi, trong khi số cuối đã có thể chịu nhiều sai lệch tích lũy.
7. Xác minh cấu trúc, tính hợp lệ, giá trị mục tiêu và quy tắc hòa; khác chuỗi không tự là sai.
8. Đúng phiên bản được biên dịch hoặc chạy, ca gây lỗi đã sửa, các ca liên quan và tài nguyên bị ảnh hưởng đã được kiểm tra, đầu ra không còn log thừa.

Dùng verdict để chọn câu hỏi tiếp theo, rồi dùng mô hình, chứng minh và ca tái hiện để trả lời câu hỏi ấy. Một nguyên nhân được xác nhận bằng dữ liệu và đường thực thi sẽ dẫn tới thay đổi rõ ràng hơn việc sửa theo tên lỗi hoặc theo số test ẩn.