# Hiểu quy trình biên dịch, chạy chương trình và kiểm tra đầu ra

Một hệ thống chấm tự động không chỉ chạy mã rồi xem màn hình có một con số hay không. Nó chuẩn bị chương trình trong một môi trường xác định, cung cấp dữ liệu kiểm thử, theo dõi việc chạy và đánh giá đầu ra theo quy tắc của bài.

Hiểu các giai đoạn này giúp bạn đọc phản hồi đúng mức. Compile Error cần được xem từ thông báo biên dịch; Wrong Answer cần đối chiếu kết quả và mô hình; Time Limit Exceeded cần xem công việc thực hiện và cách giới hạn được áp dụng. Một verdict là bằng chứng về lần chấm, chưa phải lời giải thích sẵn nguyên nhân.

Bài học mô tả quy trình chung của bài chấm theo lô. Cách triển khai, tên trạng thái, cơ chế tổng hợp điểm và cách tính tài nguyên có thể khác giữa các nền tảng. Khi tham gia một bài cụ thể, cần đối chiếu hướng dẫn chính thức thay vì coi sơ đồ chung là quy định riêng của hệ thống ấy.

## 1. Chương trình được đánh giá theo một hợp đồng

Trước khi xem quy trình chấm, xác định bốn phần mà lời giải phải đáp ứng:

| Phần | Nội dung |
|---|---|
| Đầu vào | Cấu trúc dữ liệu, ràng buộc, số bộ và các bảo đảm |
| Đầu ra | Giá trị hoặc phương án cần in, định dạng, thứ tự, sai số nếu có |
| Môi trường | Ngôn ngữ, compiler hoặc interpreter, thư viện và cách gọi |
| Tài nguyên | Giới hạn thời gian, bộ nhớ và các hạn mức được công bố |

Một chương trình có thể đáp ứng ba phần và vẫn thất bại ở phần còn lại. Ví dụ:

- Công thức đúng nhưng cú pháp không được compiler đã chọn hỗ trợ.
- Biên dịch thành công nhưng truy cập ngoài mảng khi chạy.
- Chạy xong nhưng in nhầm số lượng hoặc thêm log vào đầu ra.
- In đúng kết quả về toán học nhưng không hoàn thành trong thời gian cho phép.

Mã nguồn phải thực hiện đúng hợp đồng trên toàn miền dữ liệu hợp lệ, không chỉ ví dụ mẫu.

## 2. Sơ đồ chung từ nộp mã đến verdict

```text
Nhận tệp nguồn và lựa chọn ngôn ngữ
                  ↓
Chuẩn bị môi trường và chương trình
   biên dịch / phân tích / chuẩn bị chạy tùy ngôn ngữ
                  ↓
Chạy với các dữ liệu kiểm thử theo cơ chế của bài
                  ↓
Theo dõi kết thúc, thời gian, bộ nhớ và các giới hạn
                  ↓
Kiểm tra đầu ra theo yêu cầu bài
                  ↓
Tổng hợp kết quả, điểm và thông tin phản hồi
```

Một lần chấm có thể dừng sớm khi gặp lỗi hoặc tiếp tục để thu thêm kết quả, tùy cơ chế. Không suy rằng mọi ca đều đã được chạy chỉ vì đã có một verdict cuối.

Các khối cũng không nhất thiết được hiển thị thành từng bước trên giao diện. Sơ đồ giúp phân biệt vai trò, không khẳng định mỗi nền tảng có đúng từng tiến trình hoặc từng màn hình tương ứng.

### 2.1. Trạng thái đang chờ chưa phải kết luận

Những trạng thái như đang xếp hàng, đang biên dịch hoặc đang kiểm thử mô tả tiến độ. Chưa nên sửa mã dựa vào một phản hồi chưa hoàn tất, trừ khi thông tin lỗi đã được công bố rõ.

Nếu nộp nhiều phiên bản, cần biết kết quả đang xem thuộc mã nào, ngôn ngữ nào và thời điểm nào. Một lần Accepted của bản trước không tự xác nhận bản mới có thêm thay đổi.

Lưu mã hoặc định danh phiên bản khi điều tra giúp tránh sửa nhầm tệp trong khi đang đọc kết quả của một bản khác.

## 3. Giai đoạn chuẩn bị và biên dịch

### 3.1. Với ngôn ngữ biên dịch như C++

Hệ thống dùng công cụ và tùy chọn của lựa chọn ngôn ngữ đã đăng ký để tạo chương trình chạy được. Các phần thường được kiểm tra trong bước này gồm:

- Cú pháp và khai báo tên.
- Kiểu và lời gọi hàm theo ngôn ngữ.
- Header hoặc thành phần thư viện được dùng.
- Liên kết và các điều kiện tạo tệp thực thi trong cấu hình ấy.

Nếu compiler không tạo được chương trình, các ca chạy thông thường chưa thể đánh giá lời giải đó. Phản hồi biên dịch và vị trí lỗi là nguồn thông tin trực tiếp nhất.

Một chương trình có thể biên dịch trên máy cá nhân nhưng không biên dịch ở hệ thống chấm do khác chuẩn, phiên bản hoặc phần mở rộng. Cần xác nhận công cụ đích trước khi kết luận thuật toán sai.

### 3.2. Biên dịch thành công xác nhận điều gì?

Nó xác nhận công cụ đã tạo được chương trình cho mã và cấu hình đó. Nó không xác nhận:

- Thuật toán luôn cho đáp án đúng.
- Mọi chỉ số chạy thực tế đều hợp lệ.
- Các phép toán có dấu không vượt miền biểu diễn.
- Vòng lặp chắc chắn kết thúc.
- Thời gian và bộ nhớ phù hợp dữ liệu lớn.

Ví dụ, một phép cộng int có thể hoàn toàn hợp lệ về cú pháp nhưng kết quả trên đầu vào lớn vượt miền kiểu. Lỗi đó không nhất thiết bị phát hiện trong bước biên dịch.

### 3.3. Với Python và các cách thực thi khác

Không nên áp nguyên sơ đồ “compiler tạo một tệp máy độc lập” cho mọi ngôn ngữ. Một hệ thống có thể thực hiện bước kiểm tra hoặc chuẩn bị trước, hoặc interpreter phát hiện cú pháp khi được gọi chạy tệp.

Python có các bước xử lý mã trước khi thực hiện câu lệnh, nhưng thời điểm và cách hệ thống phân loại lỗi cú pháp có thể khác. Hãy đọc thông báo thực tế cùng quy ước verdict của nền tảng.

Một tệp được phân tích cú pháp thành công vẫn có thể lỗi khi thực thi import, gọi hàm, đọc dữ liệu hoặc xử lý một nhánh cụ thể. Phân biệt “đọc được mã” với “chạy đúng bài”.

### 3.4. Khi gặp lỗi ở giai đoạn này

Bắt đầu từ lỗi đầu tiên có ý nghĩa. Một khai báo bị thiếu có thể tạo nhiều thông báo theo sau; không cần sửa từng thông báo như những lỗi độc lập.

Đối chiếu:

```text
Tệp nguồn đúng chưa?
Lựa chọn ngôn ngữ đúng chưa?
Chuẩn hoặc phiên bản đúng chưa?
Tên, kiểu và thư viện được dùng có tồn tại trong môi trường ấy không?
```

Sau khi sửa, cần biên dịch hoặc chạy lại đúng bản mới, không xem việc tệp lưu được trên máy là bằng chứng hoàn thành.

## 4. Giai đoạn chạy với đầu vào kiểm thử

### 4.1. Bài theo lô nhận dữ liệu đã chuẩn bị

Ở mô hình thường gặp, chương trình đọc dữ liệu qua đầu vào chuẩn và ghi kết quả ra đầu ra chuẩn. Tệp đầu vào có thể chứa một bộ hoặc nhiều bộ theo đúng đề.

Không in lời nhắc như `Nhap n:` nếu đề chỉ yêu cầu kết quả. Không chờ người dùng nhấn phím sau khi đã tính xong. Một thao tác có ích trong chương trình dùng thủ công có thể làm sai hợp đồng chạy tự động.

Nếu bài dùng tệp có tên hoặc giao diện khác, làm theo quy định riêng của bài. Không tự chuyển hướng tới một đường dẫn cục bộ chỉ vì máy cá nhân có file ở đó.

### 4.2. Một ca kiểm thử không nhất thiết là một bộ dữ liệu trong đề

Cần phân biệt:

- Một tệp đầu vào do hệ thống dùng để chạy chương trình.
- Các bộ dữ liệu mà định dạng của tệp ấy có thể chứa.
- Một nhóm hoặc phần chấm điểm có thể gồm nhiều tệp.

Nếu đề có t bộ độc lập trong một lần chạy, các biến toàn cục và container vẫn thuộc cùng tiến trình đó, nên cần đặt lại trạng thái theo bộ.

Nếu chương trình được khởi động lại ở một lần chạy khác, trạng thái trong bộ nhớ của tiến trình trước không tự tiếp tục. Cơ chế nào được áp dụng phải được hiểu từ hệ thống và định dạng, không từ một suy đoán rằng “mọi test đều reset” hoặc “mọi test đều nối nhau”.

### 4.3. Chương trình phải thực sự tiến triển và kết thúc

Trong khi chạy, các lỗi có thể gồm:

- Truy cập ngoài vùng lưu trữ.
- Chia cho 0.
- Đệ quy quá sâu hoặc dùng ngăn xếp vượt giới hạn.
- Cấp phát quá lớn hoặc không kiểm soát số trạng thái.
- Đọc sai số lượng dữ liệu rồi xử lý giá trị chưa có.
- Vòng lặp không tiến lên hoặc chờ một sự kiện không thuộc hợp đồng.

Một chương trình thoát bình thường cũng có thể in sai hoặc không in gì. Trạng thái kết thúc và tính đúng của đầu ra là hai loại thông tin khác nhau.

### 4.4. Runtime Error không phải một chẩn đoán duy nhất

Nếu hệ thống báo lỗi khi chạy, cần xem thông báo chi tiết được cung cấp và tìm ca tái hiện. Không mặc định đó luôn là truy cập ngoài mảng hoặc luôn là thiếu bộ nhớ.

Một lỗi bộ nhớ có thể chỉ xuất hiện ở dữ liệu nhất định hoặc biểu hiện thay đổi khi đổi compiler, thêm log hay đổi bố trí biến. Sửa theo nguyên nhân xác nhận được thay vì dựa vào một lần chương trình tình cờ chạy qua.

## 5. Theo dõi thời gian, bộ nhớ và giới hạn khác

### 5.1. Giới hạn thời gian thuộc cơ chế chấm cụ thể

Hệ thống có thể công bố cách tính theo CPU, thời gian thực hoặc quy tắc riêng cho các lần chạy và nhóm. Cần đọc điều đã nêu thay vì tự quy đổi một con số thành số thao tác cố định.

Time Limit Exceeded có thể xuất phát từ:

- Thuật toán có quá nhiều công việc ở dữ liệu lớn.
- Chi phí mỗi thao tác bị đánh giá thiếu.
- Vòng lặp không kết thúc.
- Sao chép hoặc khởi tạo lớn bị lặp lại.
- Nhập xuất hoặc log quá nhiều.

Đổi cú pháp vòng lặp không biến một phương án `O(nq)` thành `O(n+q)`. Ngược lại, nếu thuật toán đã phù hợp nhưng mã bị kẹt ở ca nhỏ, cần sửa tiến triển trước khi tìm cấu trúc dữ liệu mới.

### 5.2. Bộ nhớ gồm các dữ liệu tồn tại đồng thời

Không chỉ tính mảng chính. Cần xét:

- Container và dung lượng còn giữ.
- Bảng trạng thái, dữ liệu tạm và bản sao.
- Ngăn xếp đệ quy hoặc cấu trúc mô phỏng đệ quy.
- Input, output được giữ trong bộ nhớ.
- Chi phí của môi trường ngôn ngữ và cách hệ thống đo.

Một lời giải dùng O(n) vẫn có thể vượt nếu n lớn và hệ số cao. Một lỗi ngăn xếp cũng có thể xuất hiện dù dự toán bộ nhớ tổng trông còn dư.

### 5.3. Thứ tự ưu tiên lỗi có thể khác

Một chương trình có thể vừa quá chậm vừa in sai một phần. Hệ thống có thể dừng khi đạt hạn mức trước khi kiểm tra toàn bộ đầu ra, hoặc có cách ưu tiên verdict khác.

Do đó, sau khi sửa TLE, bạn có thể tiếp tục nhận Wrong Answer. Điều ấy không chứng minh lần sửa tốc độ đã gây lỗi đúng; có thể lỗi kết quả đã tồn tại nhưng chưa được phản ánh trước đó.

Mỗi verdict chỉ phản ánh cơ chế và mức thông tin của lần chấm ấy. Không dùng nó để khẳng định mọi loại lỗi khác đều đã được loại trừ.

## 6. Giai đoạn kiểm tra đầu ra

### 6.1. Kiểm tra số nguyên hoặc văn bản theo định dạng

Một bộ kiểm tra có thể so sánh ký tự hoặc tách token theo quy tắc của hệ thống. Trong cả hai trường hợp, lời giải nên in đúng thông tin và bố cục đề yêu cầu.

Các lỗi thường gặp:

- In độ dài thay vì in một phương án.
- In sai chữ hoa hoặc một giá trị đánh dấu khác.
- Thiếu hoặc thừa token.
- Đảo thứ tự câu trả lời.
- In cả dòng chẩn đoán.
- Dùng dấu phân cách hàng nghìn trong một số nguyên.

Không khẳng định mọi khoảng trắng cuối dòng đều bị bỏ qua, cũng không khẳng định mọi khác biệt khoảng trắng đều bị từ chối. Quy tắc cụ thể thuộc bộ chấm; xuất đúng định dạng là cách tránh phụ thuộc không cần thiết.

### 6.2. Kiểm tra số thực

Nếu đề chấp nhận sai số tuyệt đối hoặc tương đối, bộ kiểm tra đánh giá theo công thức đã được công bố. In đủ chữ số là cần thiết cho một số bài, nhưng không sửa được kết quả nội bộ đã tính sai.

Phải phân biệt:

```text
Sai số do thuật toán hoặc biểu thức tính toán
và
Sai số bổ sung do làm tròn khi in.
```

Một kết quả không trùng từng chữ số mẫu vẫn có thể được chấp nhận theo sai số. Một kết quả chỉ trông gần đúng bằng mắt chưa chắc thỏa tiêu chí, nhất là ở giá trị gần 0 hoặc rất lớn.

### 6.3. Kiểm tra phương án khi có nhiều đáp án

Giả sử đồ thị vô hướng có các cạnh:

```text
1—2, 2—4, 1—3, 3—4.
```

Cần in một đường ngắn nhất từ 1 tới 4. Hai dãy đỉnh `1 2 4` và `1 3 4` đều có hai cạnh và đều hợp lệ.

Một bộ xác minh phương án cần kiểm tra theo hợp đồng, chẳng hạn:

1. Đường bắt đầu và kết thúc đúng.
2. Mỗi cặp đỉnh liên tiếp có cạnh.
3. Các chỉ số và số lượng khai báo đúng.
4. Số cạnh đạt độ dài ngắn nhất nếu đề yêu cầu tối ưu.

Nó không nên loại đường thứ hai chỉ vì đường thứ nhất xuất hiện trong một đáp án tham chiếu. Tuy nhiên, nếu đề còn quy định thứ tự hòa, phải kiểm tra thêm quy tắc ấy.

Đây là ví dụ minh họa vai trò của bộ xác minh, không mô tả một định dạng nộp cụ thể. Khi tự viết bộ đối chiếu cho bài có phương án, cũng cần giữ sự phân biệt này.

### 6.4. Checker và dữ liệu kiểm thử có vai trò khác nhau

Dữ liệu xác định những trường hợp được chạy. Checker xác định cách chấp nhận hoặc từ chối đầu ra trên một trường hợp.

Một bộ dữ liệu phong phú không tự sửa một checker hiểu sai điều kiện. Một checker đúng cũng chỉ đánh giá các trường hợp được cung cấp trong lần chạy ấy.

Đối với người giải, mục tiêu vẫn là chương trình đúng trên toàn miền đầu vào đã nêu. Không thiết kế lời giải chỉ để khai thác chỗ chưa quan sát trong bộ test hoặc bộ kiểm tra.

## 7. Ví dụ xuyên suốt: đếm số giá trị phân biệt

### 7.1. Hợp đồng bài minh họa

Cho n số nguyên, cần in số giá trị khác nhau xuất hiện trong dãy.

```text
1 ≤ n ≤ 200 000
−10¹² ≤ a[i] ≤ 10¹²
Đầu vào có đúng một bộ.
```

Đầu vào gồm n rồi n số. Đầu ra chỉ gồm một số nguyên.

Ca tự kiểm tra:

```text
Input
5
4 -1 4 9 -1

Output
3
```

Các giá trị phân biệt là −1, 4 và 9. Hai lần xuất hiện của 4 không tạo hai giá trị phân biệt khác nhau.

### 7.2. Cài đặt C++17 đúng hợp đồng

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }
    sort(values.begin(), values.end());

    int distinct = 1;  // Đề bảo đảm n >= 1.
    for (int i = 1; i < n; ++i) {
        if (values[i] != values[i - 1]) {
            ++distinct;
        }
    }

    cout << distinct << '\n';
    return 0;
}
```

Sau sắp xếp, các giá trị bằng nhau nằm cạnh nhau. Phần tử đầu tạo một nhóm; mỗi vị trí khác phần tử trước bắt đầu một nhóm mới. Đếm các nhóm cho đúng số giá trị phân biệt.

Thời gian `O(n log n)`, bộ nhớ `O(n)` cho dữ liệu. Kiểu long long chứa được giá trị đến `10¹²`; số lượng phân biệt không vượt n, nên dùng int trong môi trường thi int 32 bit thông dụng.

### 7.3. Theo dấu từng giai đoạn

| Giai đoạn | Điều cần xác nhận trên ví dụ |
|---|---|
| Chuẩn bị | Dùng C++17 và các header chuẩn cần có |
| Biên dịch | Tên sort, vector và các khai báo được nhận đúng |
| Chạy | Đọc n là 5, rồi đúng năm phần tử; không có vòng test ngoài đề |
| Tài nguyên | Sắp xếp và duyệt theo ràng buộc, không có bảng theo miền `10¹²` |
| Đầu ra | Chỉ một token số nguyên 3 và xuống dòng |
| Tổng hợp | Kết luận thuộc lần chạy hoặc lần chấm thật đã thực hiện |

Các kết quả trong bài là giá trị dự kiến và lập luận tự đối chiếu. Bài học không tuyên bố đã biên dịch mã, đo tài nguyên hoặc nhận verdict trên một hệ thống cụ thể.

### 7.4. Những thay đổi sai thuộc các giai đoạn khác nhau

**Thiếu khai báo phù hợp cho sort:** có thể làm compiler báo lỗi ở giai đoạn chuẩn bị. Cần xem thông báo thực tế, không đổi công thức đếm để sửa lỗi khai báo.

**Duyệt tới i bằng n và truy cập values[n]:** tạo truy cập ngoài miền. Biên dịch được không làm truy cập đó hợp lệ.

**Khởi tạo distinct bằng 0 nhưng chỉ tăng khi phần tử khác phần tử trước:** bỏ mất nhóm đầu, nên trả 2 thay vì 3 trên ca mẫu.

**Đọc giá trị `10¹²` vào kiểu không đủ miền:** làm hợp đồng số học không được đáp ứng, dù các giá trị nhỏ của mẫu có thể chưa lộ lỗi.

**In `So gia tri la: 3`:** thêm nội dung không thuộc đầu ra yêu cầu.

**Tạo mảng đếm cho mọi giá trị từ −`10¹²` tới `10¹²`:** mô hình lưu trữ theo toàn miền có quy mô không phù hợp; cần dùng cách lưu khác thay vì chỉ sửa dòng cout.

Nhận ra lớp lỗi giúp chọn bằng chứng tiếp theo cần thu: thông báo compiler, truy vết chỉ số, ca tính tay, cận kiểu số hoặc dự toán bộ nhớ.

## 8. Tổng hợp verdict và điểm

### 8.1. Tên phản hồi thường gặp

| Phản hồi | Điều có thể kết luận trực tiếp |
|---|---|
| Compile Error | Quá trình chuẩn bị theo cơ chế của hệ thống không tạo được chương trình hợp lệ để chấm tiếp theo cách yêu cầu |
| Runtime Error | Có lỗi được hệ thống ghi nhận khi thực thi |
| Time Limit Exceeded | Chương trình vượt hạn thời gian theo cách hệ thống áp dụng |
| Memory Limit Exceeded | Mức dùng bộ nhớ vượt hạn theo cách đo của hệ thống |
| Wrong Answer | Đầu ra không được checker chấp nhận ở phần đã đánh giá |
| Accepted | Lần nộp đáp ứng các kiểm tra được hệ thống áp dụng cho bài theo cơ chế chấm đó |

Mô tả bảng không khẳng định mọi nền tảng dùng đúng tên hoặc cùng thứ tự ưu tiên. Một số cơ chế còn có điểm bộ phận, nhóm test hoặc những trạng thái khác.

### 8.2. Số test lỗi không phải mô tả đầu vào

Nếu chỉ biết sai ở test 12, không thể kết luận test 12 luôn là dữ liệu lớn, có số âm hoặc là góc đặc biệt. Thứ tự ca và nội dung có thể không được công bố.

Hãy dùng số ấy để nhận diện một phần kết quả, không dùng nó làm thay thế cho đầu vào tái hiện. Nếu hệ thống cung cấp dữ liệu hoặc thông báo hợp lệ để xem, dùng đúng thông tin đó; nếu không, chủ động tạo các ca theo giả thuyết lỗi.

Một thuật toán chạy đúng nhiều test trước đó vẫn có thể sai về ý tưởng. Số lượng test qua không phải tỷ lệ bảo đảm tính đúng trên toàn miền.

### 8.3. Điểm bộ phận cần đọc cùng quy tắc nhóm

Nếu bài có nhóm theo ràng buộc, việc đạt một số điểm có thể cho thấy lời giải xử lý được một phần cơ chế chấm. Nhưng không suy một cách tự động rằng “đúng thuật toán, chỉ còn chậm” nếu chưa xem nhóm và phản hồi chi tiết.

Một lời giải vừa có vấn đề thời gian vừa sai ở các trường hợp nhất định có thể tạo nhiều mẫu kết quả. Cần tìm nguyên nhân bằng mô hình, chứng minh và dữ liệu, không chỉ nhìn tổng điểm.

### 8.4. Accepted không thay thế khả năng giải thích

Accepted là kết quả quan trọng của lần chấm thật, nhưng việc học còn cần trả lời vì sao thuật toán đúng, giới hạn nào được dùng và cài đặt có bảo toàn các điều kiện ấy không.

Nếu đổi miền đầu vào hoặc yêu cầu đầu ra, một lần Accepted của bài cũ không tự mở rộng thành bảo đảm cho bài mới. Hãy xem lại giả thiết trong chứng minh và cận tài nguyên.

Không ghi Accepted vào báo cáo khi mới chỉ chạy một ca cục bộ. Ghi rõ “đúng ca tự kiểm tra” để bảo toàn ý nghĩa bằng chứng.

## 9. Tái hiện quy trình ở máy cục bộ

Một chuỗi làm việc có thể gồm:

1. Lưu đúng phiên bản mã và lựa chọn ngôn ngữ.
2. Biên dịch hoặc chuẩn bị với cấu hình tương thích môi trường đích.
3. Chạy ca nhỏ có kết quả được tính độc lập.
4. Thu đầu ra chuẩn riêng với log chẩn đoán nếu công cụ có tách luồng.
5. Đối chiếu theo đúng loại kết quả: số, sai số hay phương án.
6. Chạy dữ liệu lớn hợp lệ sau khi có cơ sở về tính đúng.
7. Ghi thời gian, bộ nhớ và phạm vi phép đo.
8. Nộp bản đã kiểm tra rồi đọc verdict thực tế của đúng phiên bản ấy.

Không nhất thiết mô phỏng hoàn toàn phần cứng của hệ thống chấm để kiểm tra được nhiều lớp lỗi. Nhưng khi báo cáo hiệu năng, ghi rõ khác biệt môi trường thay vì coi mọi số đo cục bộ là dự đoán chính xác cho máy chấm.

Nếu lời giải đối chứng dùng vét cạn, chỉ chạy ở kích thước nhỏ phù hợp. Không biến công cụ kiểm tra thành phần vượt thời gian rồi gán sự chậm ấy cho chương trình chính.

Một nhật ký đủ dùng:

```text
Bài và phiên bản mã:
Ngôn ngữ, công cụ và cấu hình:
Ca đầu vào hoặc cách tái tạo:
Kết quả mong đợi:
Kết quả thực tế:
Thời gian, bộ nhớ và cách đo nếu đã đo:
Verdict thật nếu đã nộp:
Giả thuyết lỗi:
Nguyên nhân đã xác nhận:
Thay đổi và ca cần chạy lại:
```

Mỗi lần sửa nên gắn với một nguyên nhân hoặc một giả thuyết được kiểm tra. Nộp lại cùng mã mà không có thay đổi hay thông tin mới thường không giúp hiểu điều gì đã sai.

## 10. Phân biệt bài theo lô và bài tương tác

Sơ đồ chính của bài học là bài theo lô: đầu vào đã có và chương trình xuất kết quả theo hợp đồng.

Trong bài tương tác, chương trình trao đổi câu hỏi và câu trả lời với một chương trình khác. Cú pháp giao tiếp, giới hạn số lượt hỏi và thời điểm xả bộ đệm trở thành một phần của thuật toán thực thi.

Một dòng log trên stdout có thể bị hiểu là một câu hỏi sai. Một câu hỏi chưa được xả có thể khiến bên kia chưa nhận được để trả lời. Không áp nguyên một cấu hình nhập xuất cho bài theo lô mà bỏ qua giao thức tương tác.

Tương tự, bài chỉ nộp đầu ra hoặc bài có giao diện hàm do hệ thống cung cấp có luồng chuẩn bị khác. Cần đọc cơ chế của bài, không suy rằng mọi lời giải đều phải có một main tự đọc toàn bộ input.

## 11. Bài tập tự đối chiếu

1. Biên dịch thành công có chứng minh một vòng lặp luôn kết thúc không?
2. Một chương trình kết thúc với trạng thái bình thường nhưng không in gì. Có đủ cơ sở nói lời giải đúng không?
3. Đề yêu cầu một đường ngắn nhất. Vì sao hai đường khác chuỗi đỉnh có thể cùng được chấp nhận?
4. Nếu chỉ biết Wrong Answer, có thể kết luận chắc chắn thuật toán tham lam sai, không cần kiểm tra định dạng hay kiểu số không?
5. Với ví dụ đếm phân biệt, dãy `[5,5,5]` phải cho kết quả gì? Nó kiểm tra lỗi đếm nào?
6. Vì sao trạng thái toàn cục cần được đặt lại khi nhiều bộ nằm trong cùng một lần chạy?
7. Một lần TLE có chứng minh các giá trị chương trình đã in trước khi bị dừng đều đúng không?
8. Khi báo cáo kết quả, cần phân biệt “đúng mẫu cục bộ” và Accepted như thế nào?

### Gợi ý đối chiếu

1. Không. Compiler nhận mã không bảo đảm tiến triển của mọi lần chạy.
2. Không. Cần checker hoặc phép đối chiếu xác nhận đầu ra thỏa hợp đồng.
3. Nếu cả hai đúng nguồn, đích, cạnh, độ dài tối ưu và không vi phạm quy tắc hòa, đề cho phép nhiều phương án.
4. Không. Verdict không tự phân biệt lỗi mô hình, ý tưởng, cài đặt và xuất kết quả.
5. Kết quả là 1; cần đếm nhóm giá trị, không đếm số lần xuất hiện như ba giá trị khác nhau.
6. Chúng còn tồn tại trong cùng tiến trình và có thể mang dữ liệu bộ trước sang bộ sau nếu không được xử lý đúng.
7. Không. Hệ thống có thể chưa kiểm tra hoặc chưa phản ánh các lỗi đầu ra khác trước khi áp hạn thời gian.
8. Kết quả cục bộ chỉ có phạm vi ca và cấu hình đã chạy. Accepted phải là verdict thực nhận từ lần chấm của hệ thống.

Hiểu đường đi từ mã nguồn tới verdict giúp bạn đặt đúng câu hỏi khi có lỗi: chương trình đã được tạo chưa, đã chạy đúng dữ liệu chưa, có hoàn thành trong giới hạn không và đầu ra được kiểm tra theo tiêu chí nào. Từ đó, mỗi thay đổi có thể được gắn với một bằng chứng cụ thể trong quá trình giải bài.