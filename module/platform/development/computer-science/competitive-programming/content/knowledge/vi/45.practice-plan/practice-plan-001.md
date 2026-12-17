# Đánh giá năng lực qua lỗi về mô hình, thuật toán, chứng minh và cài đặt

Trong lập trình thi đấu, một lần được chấp nhận (AC) cho biết chương trình đã vượt qua bộ kiểm thử của hệ thống chấm. Nó không tự cho biết bạn đã hiểu bài sâu đến đâu, có tự tìm ra lời giải hay không, hoặc có giải lại được một biến thể dưới áp lực thời gian hay không.

Muốn lập lộ trình luyện tập hiệu quả, hãy đánh giá **mắt xích khiến lời giải thất bại**, thay vì chỉ đếm số bài đã làm. Bài học này dùng bốn lớp: mô hình, thuật toán, chứng minh và cài đặt. Mục tiêu không phải gắn nhãn bản thân “yếu thuật toán”, mà tìm được việc cụ thể cần luyện tiếp theo.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt lỗi hiểu và biểu diễn bài toán với lỗi chọn phương pháp giải.
- Kiểm tra một ý tưởng bằng lập luận, phản ví dụ và ước lượng tài nguyên.
- Dùng mã nguồn, ca kiểm thử và phản hồi hệ thống chấm làm bằng chứng chẩn đoán.
- Ghi lại nguyên nhân gốc, chọn bài tập sửa đúng điểm nghẽn và kiểm tra lại mức tiến bộ.

Không cần biết thuật toán nâng cao. Bạn chỉ cần đọc được vòng lặp, mảng và các ký hiệu độ phức tạp cơ bản: \(O(n)\) là số bước tăng tuyến tính theo kích thước đầu vào; \(O(n^2)\) tăng theo bình phương.

## 2. Bốn lớp cần đánh giá

| Lớp | Câu hỏi cốt lõi | Sản phẩm quan sát được | Dấu hiệu lỗi điển hình |
| --- | --- | --- | --- |
| Mô hình | Chính xác ta được chọn gì và phải tối ưu hoặc tính gì? | Diễn đạt lại đề, đối tượng, điều kiện hợp lệ, đầu ra | Nhầm đoạn liên tiếp với dãy con; cho phép đáp án rỗng khi đề cấm |
| Thuật toán | Ta tìm đáp án bằng những bước nào, với chi phí nào? | Mô tả cách giải, cấu trúc dữ liệu, độ phức tạp | Cách giải đúng nhưng quá chậm; dùng một kỹ thuật không thỏa điều kiện |
| Chứng minh | Vì sao các bước đó luôn tạo ra đáp án đúng? | Bất biến, lập luận quy nạp, phản chứng hoặc lập luận trao đổi phù hợp | Chỉ nói “thấy hợp lý”; dùng vài ví dụ để kết luận đúng với mọi đầu vào |
| Cài đặt | Chương trình có thực hiện đúng thuật toán đã được lập luận không? | Mã nguồn, kiểu dữ liệu, chỉ số, xử lý đầu vào, kết quả chạy thử | Tràn số, sai biên, khởi tạo sai, quên đặt lại trạng thái giữa các test |

Bốn lớp có liên quan nhưng không thể thay thế nhau:

- Mô hình sai thì một thuật toán rất nhanh vẫn trả lời nhầm câu hỏi.
- Mô hình đúng và vét cạn đúng vẫn có thể vượt giới hạn thời gian.
- Thuật toán nhanh nhưng dựa trên một suy luận sai có thể chỉ vượt được ví dụ mẫu.
- Lập luận đúng không bảo đảm mã nguồn không có lỗi.

Trong bài này, “chứng minh” được tách riêng để chẩn đoán. Trên thực tế, tìm thuật toán và tìm lập luận thường diễn ra cùng nhau.

### Phân biệt lỗi nguyên nhân với lỗ hổng bằng chứng

Không viết được chứng minh chưa đủ để kết luận thuật toán sai. Ngược lại, một thuật toán sai không chỉ có “lỗi trình bày chứng minh”.

Hãy ghi hai điều nếu cần:

1. **Điều gì thực sự sai?** Ví dụ: quy tắc tham lam trả kết quả sai trên một phản ví dụ.
2. **Vì sao bạn đã tin nó đúng?** Ví dụ: chỉ kiểm tra mẫu, chưa xác định điều kiện để loại bỏ ứng viên.

Điều thứ nhất mô tả lỗi trong lời giải; điều thứ hai chỉ ra kỹ năng cần luyện.

## 3. Tạo một lần đánh giá có thể so sánh

Một buổi làm bài chỉ hữu ích cho đánh giá khi điều kiện được ghi rõ. Trước khi bắt đầu, chọn một bài chưa xem lời giải và đặt giới hạn thời gian phù hợp với buổi luyện. Chẳng hạn, một phiên 60 phút có thể chia như sau:

| Khoảng thời gian tham khảo | Việc làm | Bằng chứng cần giữ |
| --- | --- | --- |
| 0–10 phút | Đọc đề, viết lại yêu cầu, xem ràng buộc | Mô hình, điều kiện biên, ví dụ tự tạo |
| 10–25 phút | Tìm cách giải và ước lượng chi phí | Ý tưởng, độ phức tạp, lý do loại cách chậm |
| 25–35 phút | Lập luận và tìm phản ví dụ | Bất biến hoặc điểm còn chưa chắc |
| 35–50 phút | Cài đặt | Phiên bản trước lần nộp đầu tiên |
| 50–60 phút | Kiểm thử, nộp và chẩn đoán | Ca lỗi, phản hồi hệ thống chấm, thay đổi đã thực hiện |

Đây không phải lịch bắt buộc. Nếu bài cần nhiều thời gian hơn, giữ nguyên cách ghi nhận và thay ngân sách thời gian từ đầu. Đừng đổi giới hạn sau khi thấy mình sắp hết giờ rồi coi hai lần làm là tương đương.

Ghi mức hỗ trợ riêng biệt:

- **Độc lập:** không dùng gợi ý, lời giải mẫu hoặc trợ lý để tìm ý tưởng hay sửa bài.
- **Có gợi ý:** đã nhận định hướng nhưng chưa đọc toàn bộ lời giải.
- **Có lời giải:** đã đọc mô tả thuật toán hoặc mã tham khảo.

Nếu đã được hỗ trợ, bạn vẫn học được rất nhiều. Chỉ không nên dùng kết quả đó làm bằng chứng rằng mình đã giải độc lập. Ghi cả việc dùng tài liệu hoặc công cụ nếu điều đó ảnh hưởng khả năng so sánh giữa các buổi.

### Bản nháp trước khi viết mã

Dành vài dòng cho biểu mẫu sau:

~~~text
Đối tượng và điều kiện hợp lệ:
Đầu ra cần tính:
Ràng buộc lớn nhất:
Cách vét cạn làm chuẩn:
Thuật toán dự định dùng:
Vì sao không bỏ sót đáp án:
Thời gian / bộ nhớ:
Ca kiểm thử có khả năng bác bỏ ý tưởng:
Điểm còn chưa chắc:
~~~

Việc viết trước khi nộp giúp tránh “sửa lại ký ức”: sau khi xem lời giải, bạn có thể tưởng rằng mình vốn đã hiểu ý tưởng đó.

## 4. Ví dụ xuyên suốt: tổng đoạn con lớn nhất

### 4.1. Đề bài

Cho dãy số nguyên \(a_1, a_2, \ldots, a_n\). Hãy tìm tổng lớn nhất của một **đoạn con liên tiếp không rỗng**.

- \(1 \le n \le 200\,000\).
- \(-10^9 \le a_i \le 10^9\).
- Giới hạn minh họa: 2 giây, 256 MiB.
- Đầu vào: số \(n\), sau đó là \(n\) phần tử.
- Đầu ra: một số nguyên là tổng lớn nhất.

Ví dụ:

~~~text
Input
3
4 -5 4

Output
4
~~~

Hai số 4 không đứng liền nhau. Không được bỏ số -5 ở giữa rồi cộng hai số 4 để trả lời 8.

### 4.2. Mô hình cần viết được

Một lựa chọn hợp lệ là cặp chỉ số \((l,r)\) thỏa \(1 \le l \le r \le n\). Giá trị cần tối ưu là:

\[
\max_{1 \le l \le r \le n} \sum_{i=l}^{r} a_i.
\]

Từ biểu thức này rút ra ngay ba yêu cầu:

1. Chỉ được chọn một khoảng liên tiếp.
2. Khoảng phải chứa ít nhất một phần tử.
3. Nếu mọi phần tử âm, đáp án là phần tử lớn nhất, không phải 0.

Nếu bạn viết “cộng tất cả phần tử dương”, bạn đang giải bài chọn một tập phần tử tùy ý, không phải bài trên.

### 4.3. Một thuật toán đúng nhưng không phù hợp ràng buộc

Ta có thể thử mọi \(l\), kéo dài \(r\) từ \(l\) đến \(n\), duy trì tổng hiện tại và cập nhật đáp án.

Số đoạn là:

\[
\frac{n(n+1)}{2}.
\]

Với \(n=200\,000\), có \(20\,000\,100\,000\) đoạn, tức hơn 20 tỷ ứng viên. Đây không phải lựa chọn phù hợp cho giới hạn 2 giây. Không cần chờ hệ thống chấm báo quá thời gian mới nhận ra vấn đề này.

Cách vét cạn vẫn rất có ích với dữ liệu nhỏ để đối chiếu. Vì vậy, đánh giá đúng ở đây là: **mô hình đúng, cách giải có thể đúng về kết quả, nhưng lựa chọn thuật toán chưa đáp ứng giới hạn**.

Không suy ra thời gian chạy bằng một hằng số “máy luôn chạy được bao nhiêu phép tính mỗi giây”. Hằng số thực tế phụ thuộc ngôn ngữ, thao tác và môi trường; phân tích tăng trưởng giúp loại các chênh lệch quá lớn trước.

### 4.4. Cách giải tuyến tính và lập luận

Đặt \(E_i\) là tổng lớn nhất của một đoạn không rỗng **kết thúc đúng tại vị trí \(i\)**.

Ta có:

\[
E_1 = a_1,
\qquad E_i = \max(a_i, E_{i-1} + a_i) \quad (i > 1).
\]

Đáp án là giá trị lớn nhất trong các \(E_i\).

Vì sao công thức đúng?

- Một đoạn hợp lệ kết thúc ở \(i\) hoặc chỉ gồm \(a_i\), hoặc kéo dài từ một đoạn kết thúc ở \(i-1\).
- Trong nhóm kéo dài, cộng cùng một giá trị \(a_i\) không làm đổi thứ tự các tổng. Chỉ cần giữ đoạn có tổng lớn nhất kết thúc ở \(i-1\).
- Hai trường hợp trên bao phủ mọi đoạn kết thúc ở \(i\), và mỗi trường hợp đều tạo một đoạn hợp lệ.
- Bắt đầu từ \(E_1=a_1\), lập luận này cho phép quy nạp để xác nhận mọi \(E_i\) đều đúng.
- Mỗi đoạn của toàn dãy có một vị trí kết thúc, nên lấy lớn nhất của các \(E_i\) không bỏ sót đáp án.

Đây là phần chứng minh cần hiểu, không chỉ là công thức cần thuộc.

### 4.5. Mã C++17 tương ứng

Trong mã, `ending` biểu diễn \(E_i\); `best` là đáp án tốt nhất trong phần dãy đã đọc.

~~~cpp
#include <algorithm>
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    long long x;
    cin >> x;                  // n >= 1 theo đề bài
    long long ending = x;
    long long best = x;

    for (int i = 1; i < n; ++i) {
        cin >> x;
        ending = max(x, ending + x);
        best = max(best, ending);
    }

    cout << best << '\n';
    return 0;
}
~~~

Độ phức tạp:

- Thời gian \(O(n)\): mỗi phần tử được xử lý một lần.
- Bộ nhớ phụ \(O(1)\): không cần giữ cả mảng.

Tổng của một đoạn có độ lớn không quá \(200\,000 \times 10^9 = 2 \times 10^{14}\). Kiểu số nguyên có dấu 32 bit thông thường không đủ. Cần dùng kiểu 64 bit cho cả tổng hiện tại và đáp án; chỉ đổi kiểu biến in ra là chưa đủ nếu phép cộng đã tràn trước đó.

### 4.6. Bốn hồ sơ sai khác nhau

| Quan sát trước khi sửa | Phân loại chính | Bằng chứng | Bài tập sửa đúng chỗ |
| --- | --- | --- | --- |
| Người giải mô tả “chọn các phần tử có lợi”, trả 8 với `[4,-5,4]` | Mô hình | Đối tượng được chọn vi phạm tính liên tiếp | Viết điều kiện hợp lệ bằng chỉ số; phân biệt đoạn con và dãy con |
| Người giải xét mọi đoạn bằng hai vòng lặp, kết quả nhỏ đúng | Thuật toán, cụ thể là hiệu năng | Số ứng viên vượt 20 tỷ ở giới hạn lớn | Tìm thông tin có thể tái sử dụng giữa hai vị trí liên tiếp |
| Người giải chủ động đặt lại tổng mỗi khi gặp một phần tử âm | Thuật toán sai về tính đúng; thiếu lập luận là lỗ hổng kèm theo | `[5,-1,5]` có đáp án 9, quy tắc đó chỉ tìm được 5 | Tìm phản ví dụ cho quy tắc loại bỏ; lập luận theo đoạn kết thúc tại i |
| Người giải đã viết đúng công thức và điều kiện không rỗng, nhưng mã dùng `best = 0` | Cài đặt | `[-7,-2,-5]` phải cho -2, mã cho 0 | Đối chiếu khởi tạo với trạng thái cơ sở của chứng minh |

Nhãn phụ thuộc **bằng chứng về suy nghĩ trước khi viết mã**. Nếu người giải cố ý cho phép đoạn rỗng từ lúc mô hình hóa, `best = 0` là biểu hiện của lỗi mô hình, không đơn thuần là sơ suất cài đặt.

## 5. Quy trình chẩn đoán sau một lần thất bại

### Bước 1: Giữ lại phiên bản gây lỗi

Trước khi sửa, lưu ý tưởng, mã, đầu vào lỗi và đầu ra thực tế. Nếu chỉ ghi “WA do bất cẩn”, bạn không có thông tin để kiểm tra xem lỗi có tái diễn hay không.

Chưa có đầu vào gây lỗi thì ghi rõ “chưa xác định”, không bịa nguyên nhân từ phỏng đoán.

### Bước 2: Kiểm tra mô hình bằng tay

Hỏi lần lượt:

1. Đối tượng mà chương trình xét có thật sự được phép chọn không?
2. Có bỏ sót loại đáp án hợp lệ nào không?
3. Có điều kiện nào bị bỏ qua: liên tiếp, không rỗng, dùng đúng một lần, có hướng?
4. Đại lượng cần in ra là giá trị tối ưu, số lượng phương án hay chính một phương án?
5. Các ràng buộc có cho phép số âm, phần tử trùng, đồ thị rời rạc hoặc trường hợp nhỏ nhất không?

Không phải bài nào cũng có các đặc điểm trên. Chỉ kiểm tra những điều liên quan đến đề đang làm.

### Bước 3: Kiểm tra thuật toán và tài nguyên

Viết rõ số trạng thái, số chuyển trạng thái hoặc số ứng viên. Phân biệt:

- Lỗi tính đúng: có đầu vào hợp lệ mà thuật toán cho đáp án sai.
- Lỗi thời gian: thuật toán cần quá nhiều công việc ở cỡ dữ liệu cho phép.
- Lỗi bộ nhớ: cấu trúc lưu trữ quá lớn hoặc giữ dữ liệu không cần thiết.

Ví dụ, một bảng gồm \(n^2\) số nguyên 64 bit với \(n=200\,000\) cần khoảng 320 tỷ byte chỉ cho các phần tử, chưa tính chi phí quản lý. Việc thay vòng lặp bằng một bảng như vậy không giải quyết được giới hạn tài nguyên.

### Bước 4: Tìm mệnh đề chưa được chứng minh

Đừng chỉ đọc lại mã. Hỏi “bước nào cho phép bỏ đi một ứng viên?”

Với ví dụ trên, mệnh đề “gặp phần tử âm thì mọi đoạn đi qua nó đều không thể tối ưu” sai vì `[5,-1,5]`. Một phần tử âm vẫn có thể nối hai phần có tổng dương lớn.

Để kiểm tra một chứng minh, tìm:

- Trạng thái cơ sở có đúng không?
- Giả thiết quy nạp có đủ để suy ra bước kế tiếp không?
- Các trường hợp có bao phủ hết khả năng không?
- Một quyết định cục bộ có làm mất đáp án tốt hơn về sau không?
- Việc sắp xếp, gộp trạng thái hoặc loại ứng viên có giữ điều kiện bài toán không?

### Bước 5: Đối chiếu từng phần mã với thuật toán

Nếu mô hình và thuật toán đã có căn cứ, kiểm tra:

- Kiểu dữ liệu của biến và của chính biểu thức tính.
- Cận vòng lặp, chỉ số đầu/cuối, khoảng đóng hay nửa mở.
- Giá trị khởi tạo và trường hợp \(n=1\).
- Thứ tự cập nhật khi một trạng thái dùng giá trị cũ của trạng thái khác.
- Việc đặt lại dữ liệu giữa nhiều bộ kiểm thử, nếu đề có nhiều bộ.
- Định dạng đầu vào, đầu ra và phần mã còn sót từ lúc gỡ lỗi.

Sau mỗi sửa đổi, chạy lại ca gây lỗi trước, rồi các ca hồi quy khác. Không thay nhiều phần không liên quan cùng lúc nếu muốn biết thay đổi nào thực sự sửa được vấn đề.

### Bước 6: Xác nhận nguyên nhân bằng kết quả sau sửa

Một chẩn đoán tốt cần có chuỗi:

> Quan sát → giả thuyết → kiểm tra phân biệt → sửa cụ thể → kiểm tra lại.

Ví dụ:

> Dãy toàn âm trả 0 → nghi khởi tạo sai → mô hình và công thức đã ghi đều yêu cầu không rỗng → thay khởi tạo bằng phần tử đầu → các test toàn âm và \(n=1\) cho kết quả đúng.

Điều này đáng tin hơn “thêm vài dòng rồi AC”. Kết quả AC là một tín hiệu bổ sung, không thay cho việc hiểu thay đổi vừa thực hiện.

## 6. Đọc phản hồi hệ thống chấm mà không suy diễn quá mức

| Phản hồi thường gặp | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| AC, được chấp nhận | Phiên bản đã nộp vượt bộ kiểm thử theo cách chấm của bài | Đã có chứng minh đầy đủ, đã giải độc lập, sẽ không bao giờ sai ở đầu vào khác |
| WA, sai đáp án | Có sự không phù hợp với đáp án hoặc yêu cầu chấm | Chắc chắn là lỗi mô hình hay chắc chắn là lỗi cài đặt |
| TLE, quá thời gian | Chương trình vượt giới hạn thời gian được áp dụng | Chỉ cần tối ưu nhập xuất là đủ |
| MLE, quá bộ nhớ | Mức sử dụng bộ nhớ vượt giới hạn được áp dụng | Chỉ cần đổi kiểu dữ liệu nhỏ hơn mà vẫn giữ đúng lời giải |
| RE, lỗi khi chạy | Chương trình không kết thúc bình thường theo môi trường chấm | Thuật toán toán học nhất thiết sai |
| CE, lỗi biên dịch | Mã không biên dịch được với cấu hình chấm | Ý tưởng giải bài sai |

Tên gọi có thể khác giữa các hệ thống. Dùng phần giải thích hoặc thông báo cụ thể của bài đang làm.

TLE có thể đến từ \(O(n^2)\), nhưng cũng có thể từ vòng lặp không kết thúc. RE có thể do truy cập ngoài mảng hoặc độ sâu đệ quy. Vì vậy, verdict là **triệu chứng**, chưa phải chẩn đoán.

## 7. Thiết kế kiểm thử để đánh giá, không chỉ để được AC

### 7.1. Bộ test nhỏ có mục đích

Với bài tổng đoạn con, mỗi test sau kiểm tra một giả định khác nhau:

| Dãy | Đáp án | Điều cần kiểm tra |
| --- | --- | --- |
| `[7]` | 7 | Một phần tử dương |
| `[-7]` | -7 | Một phần tử âm, không được chọn rỗng |
| `[-7,-2,-5]` | -2 | Tất cả âm |
| `[0,0,0]` | 0 | Tổng bằng 0 vẫn có đoạn không rỗng hợp lệ |
| `[4,-5,4]` | 4 | Không được bỏ phần tử ở giữa |
| `[5,-1,5]` | 9 | Phần tử âm không buộc phải cắt đoạn |
| `[2,3,-10]` | 5 | Đáp án có thể kết thúc trước phần tử cuối |
| `[1000000000,1000000000,1000000000]` | 3000000000 | Tổng vượt miền số nguyên 32 bit có dấu |

Chạy cả một test cỡ giới hạn để kiểm tra thời gian và bộ nhớ. Một test rất lớn không thay thế được các test nhỏ có ý nghĩa; hai nhóm phục vụ mục đích khác nhau.

### 7.2. Đối chiếu với lời giải vét cạn

Một bộ đối chiếu nhỏ có thể dùng cách vét cạn độc lập:

~~~cpp
#include <algorithm>
#include <climits>
#include <vector>
using namespace std;

// Chỉ gọi với mảng không rỗng và dữ liệu nhỏ.
long long brute(const vector<long long>& a) {
    long long best = LLONG_MIN;
    int n = static_cast<int>(a.size());

    for (int l = 0; l < n; ++l) {
        long long sum = 0;
        for (int r = l; r < n; ++r) {
            sum += a[r];
            best = max(best, sum);
        }
    }
    return best;
}
~~~

Gọi lời giải nhanh và `brute` trên cùng một mảng, rồi so sánh kết quả. Có thể liệt kê mọi mảng độ dài từ 1 đến 6 với mỗi phần tử thuộc tập `{-2,-1,0,1,2}`. Không dùng cách này ở \(n=200\,000\).

Khi tìm thấy khác biệt:

1. Giữ lại mảng và cả hai kết quả.
2. Thử bỏ bớt phần tử hoặc thu nhỏ giá trị, miễn là khác biệt vẫn còn.
3. Tính đáp án bằng tay để xác nhận lỗi thuộc lời giải nhanh hay bộ đối chiếu.
4. Dùng ca nhỏ nhất tìm được để chỉ ra giả định sai.

Bộ đối chiếu cũng có thể có lỗi. Nó nên bám sát định nghĩa và đủ đơn giản để kiểm tra bằng tay.

### 7.3. Kiểm thử quan hệ

Có những quan hệ giúp phát hiện lỗi mà không cần biết trước đáp án của từng mảng:

- Đảo ngược dãy không làm đổi tổng đoạn con lớn nhất: mỗi đoạn có một đoạn tương ứng với cùng tổng trong dãy đảo.
- Nhân mọi phần tử với cùng số nguyên dương \(k\) làm đáp án nhân với \(k\), nếu mọi phép tính vẫn trong miền biểu diễn.
- Với dãy toàn âm, đáp án phải bằng phần tử lớn nhất.

Những kiểm tra này tăng khả năng phát hiện lỗi, nhưng không chứng minh được thuật toán đúng cho mọi đầu vào.

## 8. Thang đánh giá năng lực dựa trên bằng chứng

Dùng thang sau cho từng lớp, thay vì cộng ngay thành một điểm tổng:

| Mức | Mô hình | Thuật toán | Chứng minh | Cài đặt |
| --- | --- | --- | --- | --- |
| 0 | Chưa xác định đúng bài toán | Chưa có cách giải rõ ràng | Chưa có lập luận hoặc lập luận sai | Chưa có bản chạy đúng trên các ca cơ bản |
| 1 | Đúng sau khi được chỉ ra điều kiện bỏ sót | Tìm được vét cạn hoặc cần gợi ý để tối ưu | Giải thích bằng ví dụ, chưa bảo vệ được bước chính | Mã chạy nhưng còn sai ở ca biên đã biết |
| 2 | Tự mô hình hóa đúng trong bài này | Tự chọn được cách phù hợp ràng buộc | Lập luận được cơ sở và bước chính, trả lời được phản biện liên quan | Cài đúng, xử lý biên và kiểu dữ liệu, vượt các kiểm thử đã thiết kế |
| 3 | Tái hiện độc lập trên bài mới có thay đổi bề mặt | Tự điều chỉnh phương pháp cho biến thể và phân tích lại chi phí | Tự tìm được điểm yếu của suy luận và hoàn thiện lập luận | Cài đặt và kiểm thử ổn định qua nhiều bài mới trong điều kiện tương đương |

Đây là thang tự đánh giá phục vụ luyện tập, không phải chuẩn xếp hạng chung. Chưa có quan sát thì ghi **chưa đánh giá**, không tự gán 0. Một bài giải lại ngay sau khi đọc lời giải không đủ làm bằng chứng cho mức 3.

Không cộng điểm theo cách che mất điểm nghẽn. Hồ sơ `Mô hình 2 / Thuật toán 2 / Chứng minh 0 / Cài đặt 2` cho thấy cần tập trung vào lập luận, dù tổng điểm trông không thấp.

### Đọc hồ sơ theo quá trình, không theo một bài đơn lẻ

Một tuần gồm ba bài tương đương có thể cho thấy:

- Hai lần mô hình đúng nhưng chọn cách vượt giới hạn.
- Một lần thuật toán đúng nhưng tràn số.
- Chỉ một lần giải thích được đầy đủ lý do loại bỏ trạng thái.

Kết luận hữu ích là “cần luyện phân tích giới hạn và giải thích quyết định loại bỏ”, không phải “mình yếu toàn bộ quy hoạch động”.

Đừng suy ra năng lực tổng quát từ một bài có mẹo lạ hoặc một bài đã gặp gần giống. Khi so sánh, ghi rõ chủ đề, độ khó tương đối, thời gian và mức hỗ trợ.

## 9. Nhật ký lỗi dẫn đến hành động

Một dòng nhật ký nên đủ cụ thể để người khác hiểu vì sao bạn chọn bài tập tiếp theo.

~~~text
Bài: Tổng đoạn con lớn nhất
Điều kiện: 60 phút; độc lập trước lần nộp đầu
Quan sát: WA; [-7,-2,-5] trả 0 thay vì -2
Mô hình trước khi mã: đoạn liên tiếp không rỗng
Thuật toán trước khi mã: E[i] = max(a[i], E[i-1] + a[i])
Nguyên nhân đã xác nhận: khởi tạo best = 0, trái với cơ sở đã viết
Lớp chính: cài đặt
Lỗ hổng kèm theo: chưa có test toàn âm trước khi nộp
Sửa: khởi tạo ending và best bằng phần tử đầu
Kiểm tra lại: n=1, toàn âm, toàn 0, tổng vượt 32 bit
Bài tập tiếp: viết test cho khởi tạo trước khi cài một bài DP khác
Kiểm tra chuyển giao: giải bài mới có trạng thái không được rỗng
~~~

Nếu chưa xác nhận được nguyên nhân, thay dòng nguyên nhân bằng giả thuyết và ghi kiểm tra cần làm. Không đóng lỗi chỉ vì đã đọc lời giải hoặc đã sửa để vượt một test.

### Chọn bài tập theo điểm nghẽn

| Điểm nghẽn thường lặp lại | Bài tập tập trung | Dấu hiệu tiến bộ cần quan sát |
| --- | --- | --- |
| Mô hình | Chưa viết mã; diễn đạt đối tượng và tạo hai ví dụ dễ nhầm | Tự phát hiện điều kiện bị bỏ sót trước khi chọn thuật toán |
| Thuật toán | Với mỗi bài, viết cách vét cạn, đếm chi phí, rồi tìm phần tính lặp lại | Loại được cách không phù hợp trước lần nộp đầu |
| Chứng minh | Viết mệnh đề cho từng quyết định loại ứng viên; tìm phản ví dụ | Tự bác bỏ một quy tắc sai hoặc chứng minh được quy tắc thay thế |
| Cài đặt | Từ một thuật toán đã hiểu, viết test biên trước rồi mới mã hóa | Giảm lỗi lặp lại cùng loại, không chỉ tăng số lần nộp |
| Chưa rõ nguyên nhân | Tạo lời giải vét cạn và dữ liệu nhỏ để đối chiếu | Có phản ví dụ cụ thể và chẩn đoán được lớp gây lỗi |

Không cần luyện cả bốn lớp với cường độ bằng nhau mỗi ngày. Ưu tiên lỗi lặp lại đang chặn nhiều bài, nhưng vẫn kiểm tra đủ các lớp ở bài mới.

## 10. Kiểm tra lại để phân biệt nhớ lời giải với tiến bộ

Sau khi sửa một lỗi, thực hiện hai lần kiểm tra khác nhau:

1. **Tái hiện:** sau một khoảng nghỉ, viết lại mô hình, thuật toán và lập luận mà không nhìn bài cũ. Ghi đây là bài đã học, không tính thành một bài mới giải độc lập.
2. **Chuyển giao:** làm một bài chưa xem có cùng kỹ năng nhưng không chỉ đổi số liệu. Ví dụ, bài vẫn cần trạng thái “kết thúc tại vị trí hiện tại” nhưng đại lượng tối ưu hoặc điều kiện hợp lệ khác đi.

Với biến thể, phải phân tích lại. Không mặc định công thức cũ còn đúng.

Theo dõi một vài chỉ số có định nghĩa rõ:

- Số lần tự giải độc lập trong nhóm bài mới đã chọn.
- Số lần cùng một loại lỗi tái diễn trên tổng số bài có cơ hội gặp lỗi đó.
- Thời gian đến khi có mô hình và thuật toán đúng, tách khỏi thời gian gỡ lỗi.
- Số lỗi được tự phát hiện trước lần nộp đầu.

Ví dụ, “hai lỗi tràn số trong năm bài cần tổng vượt 32 bit” có ích hơn “tuần này có hai lỗi tràn số”. Mẫu chỉ có vài bài còn nhiều nhiễu; dùng nó để chọn hướng luyện, không để đưa ra kết luận chắc chắn về thứ hạng.

Nếu số bài AC tăng nhưng tất cả đều vừa xem hướng dẫn, đó có thể là tiến bộ về thực hành cài đặt, chưa phải bằng chứng tăng khả năng tự tìm thuật toán. Hãy ghi nhận đúng phần đã tiến bộ.

## 11. Tự đánh giá

Thử trả lời trước khi đọc phần đối chiếu:

1. Bạn hiểu đúng yêu cầu, dùng hai vòng lặp để xét mọi đoạn và bị TLE ở dữ liệu lớn. Lớp nào cần ưu tiên?
2. Bạn nói “gặp số âm thì cắt”, nhưng không tìm phản ví dụ. Sau đó `[5,-1,5]` cho thấy cách giải sai. Cần ghi nguyên nhân và lỗ hổng thế nào?
3. Mã đã AC sau khi đọc toàn bộ lời giải. Có nên ghi “tự giải độc lập” không?
4. Cùng lỗi trả 0 trên dãy toàn âm: khi nào là lỗi mô hình, khi nào là lỗi cài đặt?
5. Hai lời giải cùng trả kết quả như nhau trên mọi mảng nhỏ đã thử. Điều này có thay thế chứng minh không?
6. Một người giải rất nhanh nhưng không giải thích được vì sao bỏ một ứng viên. Bài tập tiếp theo nên nhắm vào điều gì?

### Đối chiếu

1. Ưu tiên lựa chọn thuật toán và phân tích độ phức tạp. Vét cạn có thể giữ làm bộ đối chiếu trên dữ liệu nhỏ.
2. Quy tắc thuật toán sai về tính đúng; việc chấp nhận quy tắc mà không có lập luận và kiểm tra phản ví dụ là lỗ hổng cần luyện thêm.
3. Không. Ghi “có lời giải”; có thể đánh giá việc hiểu, tái hiện và cài đặt, rồi kiểm tra độc lập bằng bài mới.
4. Nếu từ đầu cho phép chọn rỗng thì lỗi mô hình. Nếu mô hình và cơ sở đã yêu cầu không rỗng nhưng mã khởi tạo 0 thì lỗi cài đặt.
5. Không. Đó là bằng chứng kiểm thử trong một phạm vi hữu hạn, và bộ đối chiếu cũng phải được kiểm tra.
6. Yêu cầu phát biểu mệnh đề cho bước loại bỏ, tìm phản ví dụ, rồi hoàn thiện lập luận. Không chỉ giao thêm nhiều bài cài đặt tương tự.

## 12. Tiêu chí kết thúc một vòng luyện

Một vòng luyện có ích khi bạn có đủ bốn thứ:

- **Bằng chứng:** một ca lỗi, một phân tích chi phí hoặc một bước suy luận chưa được bảo vệ.
- **Chẩn đoán:** lớp gây lỗi chính và các lỗ hổng kèm theo, không chỉ tên verdict.
- **Can thiệp:** một thay đổi hoặc bài tập cụ thể nhắm đúng nguyên nhân.
- **Xác nhận:** kiểm tra lại ca cũ và thử kỹ năng trên bài mới trong điều kiện được ghi rõ.

Đừng kết thúc nhật ký bằng “lần sau cẩn thận hơn”. Hãy kết thúc bằng một hành động kiểm tra được, chẳng hạn: “Trước khi mã hóa bài tối ưu không cho chọn rỗng, viết trạng thái cơ sở và test toàn âm.” Khi mỗi lỗi dẫn đến một thay đổi cụ thể như vậy, lộ trình luyện tập mới thực sự dựa trên năng lực của bạn.

