# Duy trì nhật ký lỗi và checklist trước khi nộp lại

Sau một lần bị chấm sai, việc sửa được mã là cần thiết nhưng chưa đủ để học từ lỗi. Nếu chỉ nhớ “bài này từng Wrong Answer”, lần sau bạn khó biết điều kiện nào đã bị bỏ quên, vì sao bản sửa đúng và cần kiểm tra gì trước khi nộp lại.

Một nhật ký lỗi hữu ích giữ lại **bằng chứng tái hiện, nguyên nhân đã xác nhận, thay đổi và ca cần dùng để tránh lỗi quay lại**. Checklist trước khi nộp lại giúp xác nhận bản mã cuối vẫn đáp ứng đầu vào, đầu ra, tính đúng và giới hạn tài nguyên liên quan.

Hai công cụ này cần vừa đủ cho thời gian thi. Một lỗi đơn giản có thể chỉ cần vài dòng. Một lỗi nhiều nguyên nhân hoặc phụ thuộc môi trường cần chi tiết hơn. Mục tiêu là hỗ trợ quyết định tiếp theo và lần luyện sau, không tạo một thủ tục dài làm gián đoạn việc giải bài.

Bài học dùng ví dụ tổng lớn nhất của đoạn liên tiếp không rỗng. Các bản ghi và verdict minh họa đều là tình huống học tập giả định, không phải báo cáo đã nộp, đo hoặc được chấm trên một nền tảng cụ thể.

## 1. Nhật ký phải giúp trả lời câu hỏi nào?

Một bản ghi tốt giúp bạn hoặc người khác trả lời:

1. Bài yêu cầu gì tại điểm có liên quan đến lỗi?
2. Đúng phiên bản nào đã có biểu hiện sai?
3. Có đầu vào và đáp án nào tái hiện được không?
4. Điều gì mới là giả thuyết, điều gì đã được xác nhận?
5. Bước nào trong mô hình, thuật toán hoặc cài đặt đã sai?
6. Thay đổi nào khôi phục điều kiện đúng?
7. Ca nào đã chạy lại và điều gì còn chưa kiểm tra?
8. Lần nộp tiếp theo thuộc bản mã nào, nhận phản hồi thật gì?

Nếu một trường không liên quan đến lỗi đơn giản, có thể gộp hoặc bỏ. Đừng dùng bảng biểu như lý do để trì hoãn sửa một dấu so sánh đã có ca rõ ràng.

### 1.1. Một dòng verdict chưa phải một bài học

| Bản ghi ít thông tin | Bản ghi có thể hành động |
|---|---|
| “WA, sửa xong” | “Dãy toàn âm trả 0 vì khởi tạo đáp án như cho phép đoạn rỗng; dùng phần tử đầu để khởi tạo; giữ ca ba số âm” |
| “Sai số lớn” | “Tổng ba phần tử `10⁹` vượt int 32 bit; đổi trạng thái và phép cộng sang long long” |
| “Lỗi nhiều test” | “Biến tốt nhất chưa reset giữa hai bộ; bộ âm sau bộ dương giữ đáp án cũ” |
| “Chậm, đổi code” | “Mỗi lượt tính lại tổng cả đoạn, tạo O(n²); chuyển sang trạng thái cập nhật O(1) mỗi phần tử và kiểm tra lại” |

Bản ghi thứ hai nối triệu chứng với cơ chế. Khi xem lại, bạn biết cần thay thói quen hoặc phép kiểm tra nào.

### 1.2. Giữ đúng mức bằng chứng

Phân biệt các câu:

```text
Hệ thống báo Wrong Answer.
Tôi nghi ngờ khởi tạo sai khi toàn số âm.
Ca [-8,-2,-5] phải trả -2 nhưng bản này trả 0.
Mã khởi tạo best=0 và luôn giữ current>=0.
Đã sửa khởi tạo theo phần tử đầu và kiểm tra lại ca liên quan.
```

Chỉ câu đầu có thể đến trực tiếp từ verdict. Các câu sau cần ca, phân tích mã và kết quả thực tế tương ứng.

Không ghi “do tràn” chỉ vì mẫu nhỏ đúng còn test ẩn sai. Ghi đó là giả thuyết cho tới khi có cận số, phép tính hoặc ca xác nhận cơ chế. Không đổi một con số dự đoán thành số đo trong nhật ký.

## 2. Mẫu ghi ngắn cho một vòng sửa lỗi

```text
Bài và yêu cầu liên quan:
Phiên bản mã / lần nộp:
Môi trường chạy:
Quan sát hoặc verdict thật:
Ca tái hiện và đáp án mong đợi:
Nguyên nhân đã xác nhận hoặc giả thuyết hiện tại:
Thay đổi:
Ca đã chạy lại và kết quả:
Điều còn chưa xác nhận:
Quy tắc cần nhớ cho lần sau:
```

Một lỗi nhỏ có thể viết gọn thành:

```text
Vấn đề: đoạn phải không rỗng, nhưng đáp án ban đầu bằng 0.
Ca: [-8,-2,-5], đúng -2; bản lỗi giữ 0.
Sửa: khởi tạo trạng thái từ phần tử đầu.
Hồi quy: một âm, toàn âm, toàn 0, trộn âm dương.
Bằng chứng tiếp theo: chạy bản đã sửa; verdict hệ thống chưa có.
```

Nếu chưa chạy, giữ câu “cần chạy” thay vì ghi “đã đạt”. Nhật ký hữu ích nhờ trung thực về phần chưa biết, không nhờ mọi dòng đều có chữ PASS.

### 2.1. Nhận diện phiên bản vừa đủ

Có thể dùng mã phiên bản quản lý nguồn, số lần nộp, tên bản lưu rõ nghĩa hoặc một định danh nội bộ. Điều cần biết là bản nào chứa thay đổi nào.

Không cần dán cả mã nguồn vào từng mục lỗi nếu đã có nơi giữ đúng phiên bản. Nhưng chỉ ghi tên `main.cpp` không đủ nếu tệp ấy liên tục bị ghi đè và không còn cách nhận lại bản đã gây lỗi.

Khi có nhiều lời giải hoặc nhiều ngôn ngữ, ghi rõ bên nào đang được kiểm tra. Một lần chạy Python đúng không tự xác nhận bản C++ đã đổi kiểu phù hợp.

### 2.2. Lưu đầu vào, không chỉ số test

Nếu hệ thống chỉ công bố “sai test 12”, lưu thông tin ấy như một quan sát. Không suy rằng test 12 là dãy toàn âm hoặc luôn là dữ liệu lớn.

Khi tìm được ca cục bộ, lưu chính đầu vào cùng đáp án và cách giải thích. Nếu ca được sinh, lưu cả dữ liệu đã sinh; seed hữu ích nhưng còn phụ thuộc bộ sinh và thứ tự gọi.

Sau khi thu nhỏ, giữ liên hệ với ca gốc. Ca nhỏ giải thích cơ chế; ca gốc giúp xác nhận vấn đề ban đầu cũng đã được giải quyết.

## 3. Ví dụ xuyên suốt: tổng đoạn liên tiếp không rỗng lớn nhất

### 3.1. Đề bài minh họa

Mỗi bộ dữ liệu gồm n số nguyên. Hãy in tổng lớn nhất của một đoạn liên tiếp **không rỗng**.

Dữ kiện:

```text
1 ≤ số bộ ≤ 100
1 ≤ n ≤ 200 000 cho mỗi bộ
Tổng n qua mọi bộ không vượt 200 000
−10⁹ ≤ a[i] ≤ 10⁹
```

Đầu vào có số bộ, rồi mỗi bộ là n và n giá trị. Đầu ra có một số nguyên cho mỗi bộ, theo thứ tự đầu vào. Không yêu cầu in chỉ số đoạn, nhãn bộ hoặc thời gian chạy.

Ca tự kiểm tra:

```text
Input
3
3
-8 -2 -5
5
4 -1 2 -7 3
1
-6

Output
-2
5
-6
```

Bộ đầu phải chọn ít nhất một phần tử, nên đáp án là −2. Bộ giữa có đoạn `[4,-1,2]` đạt 5. Bộ cuối chỉ có một đoạn là phần tử −6.

### 3.2. Một mô hình trạng thái đúng

Đặt current là tổng lớn nhất của một đoạn không rỗng kết thúc đúng ở phần tử hiện tại. Với phần tử mới x, đoạn tốt nhất kết thúc ở đó chỉ có hai dạng:

```text
Bắt đầu mới: x
Nối từ đoạn tốt nhất kết thúc ở vị trí trước: current + x.
```

Cập nhật:

```text
current = max(x, current + x)
best = max(best, current).
```

Khởi tạo cả current và best bằng phần tử đầu. Vì n≥1, phần tử này luôn có. best là tổng lớn nhất trên mọi đoạn đã xét tới hiện tại.

Tổng có độ lớn không vượt `n × 10⁹ ≤ 2 × 10¹⁴`, nên cần kiểu rộng hơn int 32 bit cho các trạng thái. Có thể đọc và xử lý từng phần tử mà không lưu cả dãy.

### 3.3. Lỗi minh họa thứ nhất: vô tình cho phép đoạn rỗng

Một bản dùng:

```cpp
long long current = 0;
long long best = 0;
for (long long x : values) {
    current = max(0LL, current + x);
    best = max(best, current);
}
```

Trên dãy toàn âm, current và best không xuống dưới 0. Mã đang giữ lựa chọn không lấy phần tử nào, khác đề yêu cầu đoạn không rỗng.

Với `[-8,-2,-5]`, kết quả 0 của bản này có thể suy ra trực tiếp từ các dòng trên; đáp án đúng là −2. Đây là một ca phản ví dụ hợp lệ, không cần biết dữ liệu ẩn.

Không sửa bằng quy tắc “nếu best bằng 0 thì in phần tử lớn nhất” mà chưa xét các trường hợp có tổng 0 thật. Cách trực tiếp là khôi phục trạng thái không rỗng từ khởi tạo và công thức.

## 4. Một bản ghi hoàn chỉnh từ lỗi tới hành động

Bản dưới đây là ví dụ học tập được điền bằng phân tích, chưa phải nhật ký của một lần nộp thật:

| Trường | Nội dung minh họa |
|---|---|
| Yêu cầu liên quan | Đoạn liên tiếp phải không rỗng; số âm được phép |
| Bản lỗi | Khởi tạo current=best=0, current luôn bị chặn dưới bởi 0 |
| Quan sát có căn cứ | Với dãy toàn âm, mã trên giữ kết quả 0 |
| Ca nhỏ | Một bộ n=3, dãy −8, −2, −5 |
| Đáp án đúng | −2, chọn phần tử thứ hai |
| Nguyên nhân | Trạng thái và khởi tạo cho phép đoạn rỗng, không khớp mô hình |
| Thay đổi | Đọc phần tử đầu, gán current=best=first; dùng công thức max(x,current+x) |
| Hồi quy cần chạy | Một phần tử âm; toàn âm; toàn 0; âm dương trộn |
| Tài nguyên cần giữ | O(n) thời gian, O(1) bộ nhớ phụ; tổng long long |
| Trạng thái bằng chứng | Phân tích xong; chạy thực tế và verdict chưa được ghi nhận trong ví dụ |
| Quy tắc cần nhớ | Với bài tối ưu, kiểm tra miền nghiệm có cho đối tượng rỗng trước khi chọn giá trị ban đầu |

Mục cuối chuyển một lỗi của bài cụ thể thành câu hỏi có thể dùng lại. Nó không phải khẩu hiệu “cẩn thận hơn”; nó chỉ ra điểm phải quyết định trước khi cài đặt.

### 4.1. Nếu nhật ký bắt đầu từ một verdict thật

Thay dòng quan sát bằng đúng phản hồi đã nhận, nhưng vẫn giữ ca tái hiện và nguyên nhân riêng. Ví dụ, Wrong Answer không tự cho biết đoạn rỗng là vấn đề; bạn cần bước phân tích như trên để kết luận.

Ghi thông tin công bố bởi hệ thống ở phạm vi nó có. Không ghi thời gian của một lần dừng sớm thành thời gian đã chạy toàn bộ dữ liệu, cũng không suy mọi lỗi khác đã được loại trừ.

### 4.2. Nếu chưa xác định được nguyên nhân

Có thể ghi:

```text
Đã biết: ca toàn âm sai.
Nghi ngờ: khởi tạo cho phép kết quả 0 không thuộc miền đoạn không rỗng.
Cần kiểm tra: truy vết current và best, so với liệt kê đoạn.
```

Một mục đang mở không phải thất bại của nhật ký. Nó giữ câu hỏi còn thiếu để lần tiếp theo không bắt đầu lại từ đầu.

Đừng đổi nhãn “nghi ngờ” thành “đã xác nhận” chỉ vì một thay đổi làm một ca chạy đúng. Có thể bạn mới che triệu chứng hoặc còn nguyên nhân khác.

## 5. Ghi nguyên nhân ở đúng lớp

### 5.1. Các lớp giúp tìm hành động cụ thể

| Lớp nguyên nhân | Ví dụ trong quá trình luyện | Hành động phòng lặp có cơ sở |
|---|---|---|
| Hiểu mô hình | Bỏ yêu cầu đoạn không rỗng | Viết rõ ứng viên và trường hợp rỗng trước chọn khởi tạo |
| Ý tưởng hoặc chứng minh | Loại một trạng thái mà không có quan hệ thay thế | Tìm phản ví dụ và chứng minh bước loại |
| Kiểu số | Tổng vượt miền int dù phần tử vừa int | Tính cận tổng và kiểu của phép cộng trung gian |
| Chỉ số | Đọc a[n] khi vector có n phần tử | Ghi quy ước đoạn và kiểm tra phần tử đầu/cuối |
| Trạng thái | best của bộ trước đi sang bộ sau | Xác định vòng đời, khởi tạo ở đầu mỗi bộ |
| Đầu vào/đầu ra | Đọc nhầm số test, in nhãn thừa | Đối chiếu định dạng và thu stdout đúng |
| Tài nguyên | Tính lại mọi tổng đoạn | Đếm số ứng viên, chọn cập nhật trạng thái hoặc thuật toán tốt hơn |
| Môi trường | Chọn chuẩn hoặc tệp nguồn khác bản đã kiểm tra | Ghi đúng công cụ, cấu hình và phiên bản nộp |

Có thể dùng vài nhãn ổn định trong nhật ký cá nhân để xem lại, nhưng phần mô tả cơ chế quan trọng hơn số lượng nhãn. Một lỗi có thể liên quan nhiều lớp; chọn lớp giải thích được thay đổi, không cố ép mọi lỗi vào một ô duy nhất.

### 5.2. Triệu chứng không phải nguyên nhân

“WA ở dữ liệu lớn” mô tả biểu hiện, chưa nói đã tràn số, quá nhiều trạng thái hay đọc thiếu dữ liệu. “RE do mảng” cũng chưa đủ nếu không chỉ ra chỉ số nào vượt miền và vì sao.

Một nguyên nhân tốt thường gồm một điều kiện bị vi phạm:

```text
Biểu thức current+x có thể tới 2×10¹⁴ nhưng được tính bằng int.
Biến best không được gán lại khi bắt đầu bộ thứ hai.
Vòng while giữ nguyên hai biên khi khoảng còn hai giá trị.
```

Từ đó mới chọn ca hồi quy và sửa thói quen.

### 5.3. Một bản sửa có thể giải quyết chưa hết

Nếu đã sửa toàn âm nhưng ca tổng lớn vẫn không bảo toàn số học, ghi lỗi kiểu số như một nguyên nhân khác. Không gọi mục “đã sửa hoàn toàn” khi chỉ một cấu hình dữ liệu đã đạt.

Ngược lại, nếu sau sửa thời gian mới hiện Wrong Answer, không tự kết luận tối ưu vừa tạo lỗi. Lỗi đáp án có thể tồn tại từ trước nhưng chưa được phản ánh vì lần chạy bị dừng theo hạn thời gian.

Nhật ký nên giữ phần đã giải thích và phần chưa giải thích riêng. Điều đó ngăn việc quay lại những giả thuyết đã bị dữ liệu bác bỏ hoặc bỏ quên một lỗi còn mở.

## 6. Duy trì ca hồi quy từ lỗi đã hiểu

### 6.1. Mỗi ca nên có một lý do

Với bài tổng đoạn, các ca độc lập sau kiểm tra các điều kiện khác nhau:

| Dãy | Đáp án | Lý do giữ |
|---|---:|---|
| `[-6]` | −6 | Một phần tử và đoạn không rỗng |
| `[-8,-2,-5]` | −2 | Toàn âm, không được giữ 0 tùy ý |
| `[0,0]` | 0 | Tổng 0 thật là đáp án hợp lệ |
| `[4,-1,2,-7,3]` | 5 | Nối đoạn rồi bắt đầu lại |
| `[1,2,3]` | 6 | Tốt nhất là toàn dãy |
| `[5,-100,6]` | 6 | Không giữ một đoạn kéo dài qua âm lớn |
| `[1000000000,1000000000,1000000000]` | 3000000000 | Trạng thái vượt miền 32 bit |

Một ca không cần kiểm tra mọi thứ. Tên hoặc ghi chú ngắn nên cho biết đặc điểm nó bảo vệ, để sau này không xóa nó vì nhìn giống một ca khác.

Không giữ hàng trăm đầu vào gần giống nhau nếu chúng không thêm bằng chứng đáng kể. Giữ ca nhỏ giải thích cơ chế, ca gốc nếu cần và một số ca liên quan có mục đích.

### 6.2. Hồi quy nhiều bộ khác với nhiều lần chạy riêng

Để kiểm tra reset, một tệp có thể chứa:

```text
2
1
9
1
-4
```

Đầu ra đúng:

```text
9
-4
```

Nếu best được giữ toàn cục và không đặt lại, bộ thứ hai có thể còn đáp án 9. Chạy hai ca riêng trong hai tiến trình mới có thể không lộ lỗi ấy.

Đề minh họa thật sự có số bộ ở đầu, nên tệp này hợp lệ. Với một bài chỉ đọc một bộ, không tự nối các ca rồi coi việc chưa xử lý hết là lỗi chương trình.

Có thể đổi thứ tự bộ hoặc dùng một bộ lớn rồi bộ nhỏ để kiểm tra vòng đời và kích thước cũ. So kết quả theo đúng bộ tương ứng khi đã thay thứ tự.

### 6.3. Ca hồi quy không thay thế chứng minh

Ca toàn âm xác nhận bản sửa xử lý một điều kiện quan trọng. Nó không tự chứng minh mọi dãy trộn đều được tính đúng. Vẫn cần ý nghĩa current, công thức và cách best tổng hợp các vị trí kết thúc.

Hồi quy giữ các lỗi từng biết không quay lại dễ dàng. Nó bổ sung cho lập luận và kiểm thử đối chiếu, không phải danh sách hữu hạn làm mọi thay đổi sau đó tự đúng.

## 7. Bản C++17 sau sửa để đối chiếu kế hoạch

```cpp
#include <algorithm>
#include <iostream>
using namespace std;

void solveCase() {
    int n;
    cin >> n;

    long long first;
    cin >> first;
    long long current = first;
    long long best = first;

    for (int index = 1; index < n; ++index) {
        long long value;
        cin >> value;
        current = max(value, current + value);
        best = max(best, current);
    }

    cout << best << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCases;
    cin >> testCases;
    for (int caseIndex = 0; caseIndex < testCases; ++caseIndex) {
        solveCase();
    }
    return 0;
}
```

### 7.1. Vì sao các thay đổi khớp nguyên nhân?

Đọc phần tử đầu bảo đảm current và best biểu diễn một đoạn thật. Sau đó mọi đoạn không rỗng kết thúc ở vị trí mới hoặc bắt đầu tại chính vị trí ấy, hoặc nối một đoạn kết thúc ngay trước nó. Lấy max của hai khả năng giữ đúng trạng thái.

best lấy max qua mọi vị trí kết thúc, nên sau phần tử cuối nó là tổng lớn nhất của mọi đoạn không rỗng.

Các biến trong solveCase được tạo lại cho mỗi bộ. Không có kết quả của bộ trước làm giá trị ban đầu cho bộ sau. Phần tử, current và best dùng long long để giữ cận số đã phân tích.

Thuật toán đọc và xử lý mỗi phần tử một lần, cần O(n) thời gian cho một bộ và O(1) bộ nhớ phụ. Không giữ cả dãy vì không cần truy cập lại hoặc in phương án.

### 7.2. Kiểm tra trung gian, không chỉ đáp án cuối

Tại mỗi bước, current+value là tổng của một đoạn có không quá n phần tử của bộ, nên có độ lớn không vượt `2×10¹⁴`. Cận này phù hợp với số nguyên có dấu 64 bit trong môi trường thi thông dụng.

Chỉ đổi best sang long long nhưng để current và value bằng int có thể vẫn làm phép cộng sai trước khi gán. Nhật ký cần chỉ rõ biến và biểu thức phải đổi, không chỉ ghi “dùng kiểu lớn”.

Mã trong bài là hướng dẫn. Các ca và đáp án là tự đối chiếu bằng lập luận, chưa có tuyên bố đã chạy mã, đo tài nguyên hoặc nhận Accepted.

## 8. Checklist trước khi nộp lại theo phạm vi thay đổi

Checklist hiệu quả gồm phần chung ngắn và phần tập trung vào lỗi vừa sửa. Mỗi mục phải có điều kiện để xác nhận, không đánh dấu chỉ vì đã đọc qua.

### 8.1. Đúng bản và đúng môi trường

- [ ] Tệp chuẩn bị nộp đúng phiên bản chứa thay đổi đã kiểm tra.
- [ ] Lựa chọn ngôn ngữ, chuẩn hoặc interpreter khớp môi trường đích đã xác nhận.
- [ ] Bản mới đã được tạo hoặc chạy thành công; không dùng tệp thực thi cũ sau một lần biên dịch lỗi.

Đây là phần cần làm rõ trước khi gán mọi kết quả cục bộ cho bản nộp. Tên tệp giống nhau không bảo đảm nội dung và cấu hình giống nhau.

### 8.2. Đúng lỗi vừa sửa

- [ ] Ca tái hiện ban đầu hoặc ca thu nhỏ nay có kết quả đúng theo nguồn đối chiếu.
- [ ] Có thể giải thích thay đổi khôi phục điều kiện hoặc bất biến nào.
- [ ] Các ca liên quan trực tiếp tới nhánh, kiểu hoặc trạng thái vừa đổi đã được kiểm tra.

Nếu thay khởi tạo cho đoạn không rỗng, ưu tiên một phần tử, toàn âm và tổng 0 thật. Không cần benchmark lại nhiều lần chỉ để xác nhận một con số output ở ca nhỏ, trừ khi thay đổi có ảnh hưởng tài nguyên cần giải quyết.

### 8.3. Hợp đồng đầu vào và đầu ra

- [ ] Đọc đúng một bộ, số bộ hoặc EOF theo đề; không giữ cấu trúc template sai.
- [ ] Chỉ in những trường được yêu cầu, theo đúng thứ tự và trường hợp đặc biệt.
- [ ] Không còn log, lời nhắc hoặc số đo trên stdout của bản nộp.

Nếu đề có nhiều phương án hoặc sai số, cách đối chiếu phải phù hợp. Không ép một đáp án hợp lệ phải trùng chuỗi mẫu khi đề cho quyền chọn khác.

### 8.4. Tài nguyên bị ảnh hưởng

- [ ] Kiểu và biểu thức trung gian đủ miền theo ràng buộc.
- [ ] Thời gian và bộ nhớ sau thay đổi vẫn có phân tích phù hợp.
- [ ] Nếu cần số đo vì còn sát giới hạn, đã đo đúng bản và dữ liệu có mục đích; ghi rõ phạm vi.

Không đánh dấu “đã đo” khi mới ước lượng. Một thay đổi thêm bản sao, lưu toàn bộ input hoặc mở rộng bảng cần được xem lại bộ nhớ ngay cả khi ca nhỏ vẫn đúng.

### 8.5. Phần theo đúng nguyên nhân của ví dụ

- [ ] best và current khởi tạo từ một phần tử thật, không cho phép đoạn rỗng.
- [ ] current+value dùng kiểu đủ rộng ngay khi tính.
- [ ] Trạng thái được khởi tạo lại cho từng bộ.
- [ ] Ca toàn âm và tệp nhiều bộ dương rồi âm có kết quả được đối chiếu.

Đây là các mục riêng của bài và lỗi đã xác nhận. Không chép nguyên chúng sang mọi bài rồi coi một checklist dài là bảo đảm chung.

## 9. Khi nào cần mở rộng kiểm tra?

### 9.1. Thay ý tưởng cần bằng chứng rộng hơn sửa một nhãn

| Thay đổi | Kiểm tra tương ứng thường cần |
|---|---|
| Chỉ sửa chuỗi nhãn output | Định dạng, số dòng và vị trí xuất liên quan |
| Sửa dấu điều kiện biên | Các ca dưới, bằng, trên ngưỡng và nhánh liên quan |
| Đổi kiểu số | Cận biểu thức, giá trị lớn, chuyển kiểu và bộ nhớ nếu số phần tử lớn |
| Đổi khởi tạo trạng thái | Ca đầu tiên, trường hợp đặc biệt và ý nghĩa bất biến |
| Nén bảng DP | Quan hệ phụ thuộc, thứ tự cập nhật, ca nhỏ đối chiếu và bộ nhớ |
| Thay thuật toán | Chứng minh mới, đối chiếu nhỏ, phân tích và kiểm tra giới hạn tài nguyên |

Không phải thay đổi nào cũng cần một bộ kiểm thử mới rất lớn. Nhưng một thay đổi ở trạng thái cốt lõi không nên chỉ được xác nhận bằng việc hết lỗi cú pháp.

### 9.2. Đừng mở rộng vô hạn khi không có câu hỏi mới

Sau khi ca gây lỗi, các ca liên quan và kiểm tra bắt buộc đã đạt, tiếp tục công việc nộp hoặc báo cáo theo mục tiêu. Không cần chạy lại cùng một bộ hàng chục lần khi kết quả ổn định và không có thay đổi.

Nếu xuất hiện lỗi mới hoặc một phần chưa được giải thích, quay lại nhật ký và bổ sung câu hỏi. Việc mở rộng kiểm tra có ích khi giảm một bất định cụ thể, không chỉ tạo cảm giác đã làm nhiều.

Trong thời gian thi, ưu tiên phép thử có sức phân biệt cao. Sau thi, có thể dành thêm thời gian để tìm phản ví dụ, hiểu công cụ và khái quát bài học.

## 10. Cập nhật nhật ký sau lần nộp tiếp theo

### 10.1. Nếu Accepted

Ghi đúng lần nộp, phiên bản và kết quả thật. Giữ ca hồi quy cùng nguyên nhân. Khi học, tự diễn giải lại vì sao thuật toán đúng và ràng buộc nào làm các lựa chọn cài đặt an toàn.

Accepted xác nhận lần chấm đã đáp ứng các kiểm tra của hệ thống, không tự mở rộng bảo đảm sang một đề khác có số âm, đối tượng rỗng hoặc yêu cầu dựng phương án khác.

Không xóa mục lỗi chỉ vì đã qua. Mục đã có cơ chế và cách phòng lặp là phần có ích nhất để xem lại.

### 10.2. Nếu vẫn cùng verdict

Xác nhận bản nộp có thật sự chứa thay đổi. Sau đó hỏi:

- Ca ban đầu đã hết sai chưa?
- Thay đổi mới giải thích toàn bộ biểu hiện hay chỉ một phần?
- Có giả thuyết khác chưa được kiểm tra không?
- Bản đối chứng hoặc bộ so sánh có thể sai không?
- Có điều kiện của đề chưa đi vào mô hình không?

Không quay lại sửa cùng một dòng ngẫu nhiên chỉ vì tên verdict chưa đổi. Một verdict chung có thể chứa nhiều nguyên nhân độc lập.

### 10.3. Nếu chuyển sang verdict khác

Ghi phản hồi mới như một bằng chứng mới. Nếu hết CE rồi nhận WA, đó là quá trình đã đi thêm tới phần chạy và kiểm tra kết quả; nó không chứng minh compiler vừa làm thuật toán sai.

Nếu hết TLE rồi lộ WA, kiểm tra xem lỗi cũ về kết quả có thể đã tồn tại trước đó. Nếu tối ưu có sửa thuật toán hoặc kiểu, kiểm tra cả khả năng thay đổi mới gây sai. Giữ hai giả thuyết tới khi có ca phân biệt.

Nhật ký tốt không ép một câu chuyện đơn giản khi bằng chứng chưa đủ. Nó giữ những gì cần biết để chọn bước điều tra tiếp theo.

## 11. Xem lại nhật ký để thay đổi cách luyện

### 11.1. Tìm cơ chế lặp, không chỉ đếm lần sai

Nếu nhiều mục cùng xuất phát từ việc bỏ yêu cầu “không rỗng”, hãy thêm bước xác định miền nghiệm trước khi khởi tạo. Nếu thường sai kiểu tổng, tập thói quen lập cận giá trị trung gian. Nếu nhiều lỗi reset, tổ chức lại vòng đời dữ liệu theo bộ hoặc lời gọi.

Đếm số lần WA mà không phân tích cơ chế có thể không phản ánh tiến bộ. Một lỗi được tìm và hiểu sớm nhờ ca nhỏ khác với nhiều lần nộp thử không thu thêm bằng chứng.

Không cần gọi mọi lỗi có cùng verdict là cùng một nhóm. Tràn số và in sai nhãn có thể cùng WA nhưng đòi hai thói quen phòng lặp khác nhau.

### 11.2. Rút thành một bộ câu hỏi cá nhân ngắn

Sau vài bài, chọn những câu có cơ sở từ lịch sử của chính bạn:

```text
Đối tượng rỗng có được phép không?
Giá trị trung gian lớn nhất là gì?
Biến nào phải khởi tạo lại mỗi bộ?
Phép biến đổi có giữ thứ tự bài cần không?
Vòng lặp có nhánh nào không tiến lên không?
```

Chỉ giữ các mục bạn thật sự có thể kiểm tra nhanh và thường hữu ích. Cập nhật khi mô hình lỗi thay đổi; không biến checklist thành một danh sách cố định dài mãi.

### 11.3. Dùng ca cũ để thực hành lại sau một khoảng thời gian

Có thể giải lại mà không xem bản sửa, rồi dùng ca hồi quy để xác nhận. Sau đó giải thích bằng lời tại sao khởi tạo và cập nhật đúng.

Nếu chỉ nhớ một dòng mã cần sao chép mà không nhớ miền nghiệm, lỗi tương tự có thể quay lại ở một biến thể khác. Mục tiêu là hình thành câu hỏi và lập luận, không chỉ thuộc một mẫu cài đặt.

## 12. Bài tập tự đối chiếu

1. “WA do dữ liệu lớn” đã là nguyên nhân được xác nhận chưa? Cần thêm điều gì để mục nhật ký có thể hành động?
2. Với bài tổng đoạn không rỗng, vì sao dãy một phần tử âm là ca hồi quy có giá trị?
3. Chỉ đổi best sang long long có đủ nếu current+value vẫn được tính bằng int không?
4. Tại sao nên chạy một bộ dương rồi một bộ âm trong cùng đầu vào khi kiểm tra reset?
5. Nếu mới chạy đúng các ca cục bộ, có được ghi Accepted trong mục kết quả không?
6. Một lần sửa chỉ liên quan nhãn output có bắt buộc đo lại mọi ca hiệu năng không? Khi nào cần mở rộng?
7. Nếu bản sửa hết TLE nhưng nhận WA, vì sao chưa thể kết luận ngay tối ưu mới đã gây lỗi đáp án?
8. Nhật ký đã sửa xong nên giữ lại câu nào để hữu ích cho một bài khác?

### Gợi ý đối chiếu

1. Chưa. Cần ca, cận hoặc đường thực thi chỉ ra điều kiện sai cụ thể, cùng thay đổi và phép kiểm tra tương ứng.
2. Nó buộc khởi tạo bằng một đoạn thật và ngăn đáp án 0 do vô tình cho phép rỗng; đồng thời kiểm tra xử lý phần tử đầu.
3. Không. Phép tính trung gian có thể đã vượt miền trước khi gán; cần toán hạng và trạng thái phù hợp ngay lúc tính.
4. Nếu best không được đặt lại, giá trị dương bộ trước dễ làm lộ đáp án cũ ở bộ âm sau. Chạy riêng hai tiến trình có thể không phát hiện.
5. Không. Ghi đúng ca, cấu hình và kết quả đã quan sát; Accepted phải là verdict thật.
6. Không nếu không có ảnh hưởng hoặc vấn đề tài nguyên chưa giải quyết. Mở rộng khi thay đổi, lỗi mới hoặc bất định liên quan tạo nhu cầu cụ thể.
7. Lỗi đầu ra có thể tồn tại từ trước nhưng chưa được phản ánh vì lần chạy bị dừng; cũng cần kiểm tra thay đổi mới nếu nó sửa logic.
8. Một quy tắc có thể kiểm tra, chẳng hạn xác định quyền chọn rỗng trước khởi tạo, tính cận tổng hoặc đặt vòng đời trạng thái theo bộ.

Nhật ký lỗi giúp giữ bằng chứng và bài học, còn checklist giúp xác nhận bản sửa cụ thể đã sẵn sàng cho lần đánh giá tiếp theo. Viết đủ để tái hiện và giải thích, kiểm tra theo nguyên nhân đã biết, rồi ghi đúng kết quả thực tế của bản mã được nộp.