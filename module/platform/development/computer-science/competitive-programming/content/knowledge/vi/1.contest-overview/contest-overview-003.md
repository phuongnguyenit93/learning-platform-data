# Vai trò của thuật toán, chứng minh và kỹ năng cài đặt

Một lời giải lập trình thi đấu phải trả lời đồng thời ba câu hỏi: **cần làm những bước nào, vì sao các bước đó luôn cho kết quả đúng, và làm thế nào để máy thực hiện chúng trong giới hạn đề bài**. Ba câu hỏi tương ứng với thuật toán, chứng minh tính đúng đắn và kỹ năng cài đặt.

Ba năng lực này bổ sung cho nhau. Một thuật toán đúng nhưng có độ phức tạp quá lớn không xử lý được dữ liệu tối đa. Một ý tưởng chạy nhanh nhưng chỉ đúng trên ví dụ mẫu vẫn có thể bị chấm sai. Một thuật toán đã được chứng minh vẫn có thể thất bại nếu chương trình dùng sai kiểu số, hiểu sai điều kiện biên hoặc xuất sai định dạng.

Sau bài học, bạn cần có khả năng:

- Phân biệt nhiệm vụ của thuật toán, chứng minh và chương trình.
- Đi từ giới hạn đầu vào đến một phương án có cơ sở về thời gian và bộ nhớ.
- Chứng minh một lựa chọn tham lam bằng lập luận đổi chỗ.
- Chuyển điều kiện toán học thành điều kiện trong mã nguồn và tự kiểm tra các điểm dễ sai.
- Dùng kết quả của hệ thống chấm để thu hẹp nguyên nhân lỗi, thay vì sửa mã theo phỏng đoán.

## 1. Ba phần của cùng một lời giải

| Thành phần | Câu hỏi chính | Sản phẩm cần có |
|---|---|---|
| Thuật toán | Từ đầu vào, ta tạo ra đáp án bằng quy trình nào? | Các bước xử lý, cấu trúc dữ liệu và độ phức tạp |
| Chứng minh | Vì sao quy trình ấy đúng với mọi đầu vào hợp lệ? | Lập luận dựa trên giả thiết, bất biến, đổi chỗ hoặc quy nạp |
| Cài đặt | Chương trình có thực hiện đúng quy trình ấy không? | Mã nguồn đúng định dạng, kiểu dữ liệu, điều kiện biên và giới hạn tài nguyên |

Ví dụ, muốn tìm phần tử lớn nhất trong một dãy không rỗng:

1. Thuật toán giữ một giá trị lớn nhất tạm thời và duyệt lần lượt các phần tử.
2. Chứng minh dùng bất biến: sau khi xử lý một đoạn đầu của dãy, giá trị đang giữ chính là phần tử lớn nhất của đoạn đầu đó.
3. Cài đặt phải khởi tạo bằng một phần tử thật hoặc một giá trị đủ nhỏ. Khởi tạo bằng `0` sẽ sai nếu toàn bộ dãy là số âm.

Sai lầm ở bước cuối không phủ nhận thuật toán tìm cực đại bằng một lần duyệt. Nó cho thấy chương trình chưa bảo toàn điều kiện mà chứng minh yêu cầu.

Có thể xem một lời giải hoàn chỉnh như chuỗi:

```text
Đề bài và ràng buộc
        ↓
Mô hình toán học
        ↓
Thuật toán + chứng minh + phân tích tài nguyên
        ↓
Cài đặt
        ↓
Kiểm thử và kết quả từ hệ thống chấm
        ↓
Đối chiếu, sửa lỗi hoặc thay đổi phương án
```

Các bước có thể lặp lại. Một phản ví dụ khi thử tay có thể buộc ta bỏ thuật toán, còn một lỗi truy cập mảng thường chỉ cần sửa cài đặt.

## 2. Thuật toán biến yêu cầu thành một quy trình khả thi

### 2.1. Mô hình hóa trước khi chọn kỹ thuật

Đọc đề không chỉ để biết phải in gì. Cần xác định:

- Đối tượng nào được xử lý: số, đoạn thời gian, chuỗi, đỉnh và cạnh hay trạng thái?
- Một lời giải hợp lệ phải thỏa những điều kiện nào?
- Mục tiêu là tìm một đối tượng, đếm số cách, kiểm tra tồn tại hay tối ưu một giá trị?
- Những giả thiết nào được bảo đảm: số dương, dữ liệu đã sắp xếp, đồ thị có chu trình hay không?
- Giới hạn của kích thước dữ liệu, giá trị số, thời gian và bộ nhớ là bao nhiêu?

Cùng một câu chuyện về lịch làm việc có thể dẫn tới hai bài khác nhau. Nếu mỗi công việc có giá trị bằng nhau và cần chọn nhiều việc nhất, một cách tham lam có thể phù hợp. Nếu mỗi công việc có lợi nhuận riêng và cần tối đa tổng lợi nhuận, lựa chọn đó có thể sai; bài toán cần một mô hình khác.

Tên kỹ thuật chỉ có ích sau khi đã xác định đúng bài toán. Nhận ra từ khóa “đoạn” không đủ để kết luận phải dùng tham lam hay cây đoạn.

### 2.2. Ràng buộc giúp loại các phương án không khả thi

Giả sử `n = 200 000`:

| Dạng chi phí | Quy mô biểu thức tại `n = 200 000` | Ý nghĩa ban đầu |
|---|---:|---|
| `n` | 200 000 | Thường là điểm xuất phát tốt |
| `n log₂ n` | Khoảng 3,5 triệu | Thường phù hợp cho sắp xếp hoặc cấu trúc dữ liệu logarit |
| `n²` | 40 tỷ | Thường quá lớn cho giới hạn vài giây |
| `2ⁿ` | Rất lớn | Không phù hợp với kích thước này nếu phải liệt kê đầy đủ |

Các con số trong bảng chỉ phản ánh quy mô của biểu thức, không phải số lệnh máy hay cam kết thời gian chạy. Thao tác trên chuỗi dài, truy cập bộ nhớ, ngôn ngữ lập trình và hệ thống chấm đều ảnh hưởng đến thời gian thực tế.

Cũng phải phân biệt **độ lớn của giá trị** với **số phần tử**. Tọa độ có thể đạt `10⁹` trong khi chỉ có `2 × 10⁵` đoạn. Việc tạo một mảng cho mọi tọa độ từ `0` đến `10⁹` có thể tốn bộ nhớ lớn, dù số đoạn khá nhỏ.

Phân tích tài nguyên cần bao gồm:

- Chi phí đọc dữ liệu, tiền xử lý và xử lý chính.
- Chi phí mỗi thao tác nhân với tổng số lần thực hiện.
- Bộ nhớ của dữ liệu đầu vào và các cấu trúc phụ.
- Độ sâu đệ quy, nếu có.
- Tổng kích thước dữ liệu qua nhiều bộ kiểm thử, nếu đề có nhiều bộ.

Tối ưu hằng số sau khi đã chọn đúng quy mô thuật toán. Thay cách đọc dữ liệu có thể giúp một chương trình đủ sát giới hạn; nó không biến quy trình duyệt `n²` cặp thành quy trình `n log n`.

## 3. Chứng minh kiểm tra ý tưởng trước khi đầu tư vào mã

### 3.1. Ví dụ mẫu không chứng minh được tính đúng đắn

Ví dụ mẫu giúp xác nhận cách đọc đầu vào và cách hiểu kết quả. Nó chỉ bao phủ một số trường hợp cụ thể.

Muốn khẳng định thuật toán đúng, cần giải thích điều gì xảy ra với một đầu vào hợp lệ bất kỳ. Ngược lại, chỉ cần tìm được **một** đầu vào hợp lệ mà thuật toán sai là đủ bác bỏ thuật toán đó.

Ví dụ, hai con trỏ thường được dùng để tìm đoạn liên tiếp có tổng thỏa điều kiện. Với dãy số không âm, mở rộng đầu phải không làm tổng giảm; bỏ phần tử ở đầu trái không làm tổng tăng. Đây là cơ sở để quyết định dịch con trỏ. Khi xuất hiện số âm, các tính chất này không còn được bảo đảm. Không thể giữ nguyên chứng minh chỉ vì mã vẫn chạy được.

Thói quen cần hình thành là hỏi: **bước quyết định này dựa vào giả thiết nào của đề?**

### 3.2. Chọn kiểu chứng minh phù hợp với thuật toán

| Kiểu lập luận | Khi nào hữu ích? | Câu hỏi cần trả lời |
|---|---|---|
| Bất biến vòng lặp | Duyệt dãy, hai con trỏ, cấu trúc dữ liệu | Điều gì đúng trước và sau mỗi lượt lặp? |
| Quy nạp | Công thức truy hồi, xử lý tăng dần theo kích thước | Nếu các bài toán nhỏ đúng, bước xây dựng tiếp theo có đúng không? |
| Đổi chỗ | Một số thuật toán tham lam | Có thể thay một lựa chọn trong lời giải tối ưu bằng lựa chọn tham lam mà không làm kết quả xấu đi không? |
| Liệt kê đầy đủ | Vét cạn, quay lui | Có bỏ sót hoặc đếm trùng trường hợp nào không? |
| Phân hoạch theo quyết định cuối | Nhiều bài quy hoạch động | Các trường hợp có phủ hết và công thức có giữ được phương án tốt nhất không? |

Không cần biến mỗi lời giải thi đấu thành một bài viết hình thức dài. Tuy nhiên, lập luận phải đủ rõ để giải thích được bước có thể làm mất đáp án. “Có vẻ tốt nhất”, “thường đúng” hoặc “đã thử nhiều lần” không thay thế được bước đó.

### 3.3. Tách tính hợp lệ và tính tối ưu

Một thuật toán chọn lịch có thể tạo ra các công việc không chồng lấn nhưng vẫn chọn quá ít việc.

Vì vậy, chứng minh thường có hai phần riêng:

1. **Hợp lệ:** kết quả không vi phạm điều kiện đề bài.
2. **Đạt mục tiêu:** kết quả là tối ưu, đếm đúng hoặc trả lời đúng yêu cầu.

Nếu thuật toán là một quy trình lặp, cũng cần bảo đảm nó kết thúc. Chẳng hạn, mỗi lượt xử lý thêm một phần tử hoặc làm giảm một đại lượng nguyên không âm.

## 4. Ví dụ xuyên suốt: chọn nhiều công việc không chồng lấn nhất

### 4.1. Đề bài và hợp đồng đầu vào

Có `n` công việc. Công việc thứ `i` chiếm khoảng thời gian **nửa mở** `[sᵢ, eᵢ)`: bắt đầu tại `sᵢ` và không còn chiếm tài nguyên ở thời điểm `eᵢ`.

Chỉ có một máy để thực hiện công việc. Hãy chọn số lượng công việc lớn nhất sao cho không có hai công việc được chọn chồng lấn nhau.

Dữ kiện và quy ước:

- `0 ≤ n ≤ 200 000`.
- `−10⁹ ≤ sᵢ < eᵢ ≤ 10⁹`.
- Dữ liệu không được bảo đảm đã sắp xếp; có thể có các công việc giống hệt nhau.
- Mỗi công việc chỉ được chọn tối đa một lần và mọi công việc đều có giá trị như nhau.
- Hai công việc `[a, b)` và `[b, c)` được phép cùng xuất hiện trong lịch.
- Giới hạn minh họa: 2 giây và 128 MiB. Khả năng chạy trong thời gian này cần được kiểm tra trên môi trường thực tế.

Đầu vào gồm `n` ở dòng đầu, tiếp theo là `n` dòng, mỗi dòng chứa `sᵢ eᵢ`. Đầu ra là một số nguyên: số công việc lớn nhất có thể chọn. Khi `n = 0`, kết quả bằng `0`.

Ví dụ:

```text
Input
6
1 4
2 3
3 5
0 6
5 7
7 8

Output
4
```

Một lịch đạt được đáp án là `[2,3)`, `[3,5)`, `[5,7)`, `[7,8)`.

### 4.2. Loại bỏ hai ý tưởng tham lam chưa đúng

**Chọn công việc bắt đầu sớm nhất.** Xét bốn công việc `[0,10)`, `[1,2)`, `[2,3)`, `[3,4)`. Chọn `[0,10)` trước chỉ lấy được một công việc; ba công việc còn lại có thể cùng nằm trong một lịch.

**Chọn công việc ngắn nhất trước.** Xét `[0,4)`, `[4,8)`, `[3,5)`. Công việc ngắn nhất là `[3,5)`, nhưng chọn nó khiến cả hai công việc còn lại bị loại. Đáp án tối ưu là hai công việc `[0,4)` và `[4,8)`.

Cả hai phản ví dụ đều rất nhỏ. Tìm chúng trước khi viết mã giúp tiết kiệm thời gian sửa một hướng đi vốn không đúng.

### 4.3. Thuật toán: chọn công việc kết thúc sớm nhất

Sắp xếp các công việc theo thời điểm kết thúc tăng dần. Duyệt theo thứ tự ấy:

1. Nếu chưa chọn công việc nào, chọn công việc hiện tại.
2. Nếu đã có công việc được chọn, chỉ chọn công việc hiện tại khi `sᵢ ≥ lastEnd`.
3. Khi chọn, tăng đáp án và cập nhật `lastEnd = eᵢ`.

Trong đó, `lastEnd` là thời điểm kết thúc của công việc được chọn gần nhất.

Nếu hai công việc có cùng thời điểm kết thúc, có thể dùng thời điểm bắt đầu tăng dần làm tiêu chí phụ để thứ tự được xác định rõ. Lập luận tối ưu dưới đây chỉ cần tiêu chí chính là thời điểm kết thúc.

Với dữ liệu mẫu:

| Thứ tự sau sắp xếp | Công việc | Quyết định | `lastEnd` sau bước này | Số đã chọn |
|---:|---|---|---:|---:|
| 1 | `[2,3)` | Chọn công việc đầu tiên | 3 | 1 |
| 2 | `[1,4)` | Bỏ vì `1 < 3` | 3 | 1 |
| 3 | `[3,5)` | Chọn vì `3 ≥ 3` | 5 | 2 |
| 4 | `[0,6)` | Bỏ vì `0 < 5` | 5 | 2 |
| 5 | `[5,7)` | Chọn vì `5 ≥ 5` | 7 | 3 |
| 6 | `[7,8)` | Chọn vì `7 ≥ 7` | 8 | 4 |

### 4.4. Chứng minh tính đúng đắn

**Tính hợp lệ.** Công việc đầu tiên luôn hợp lệ. Mỗi công việc được chọn tiếp theo đều có thời điểm bắt đầu không nhỏ hơn thời điểm kết thúc công việc vừa chọn. Do đó lịch luôn không chồng lấn. Mỗi lượt duyệt xử lý thêm một công việc, nên thuật toán kết thúc sau `n` lượt.

**Lựa chọn đầu tiên có thể thuộc một lời giải tối ưu.** Gọi `g` là công việc có thời điểm kết thúc nhỏ nhất. Xét một lịch tối ưu bất kỳ và gọi `o` là công việc đầu tiên của lịch đó.

Do cách chọn `g`, ta có:

```text
e(g) ≤ e(o)
```

Mọi công việc đứng sau `o` trong lịch tối ưu đều bắt đầu không sớm hơn `e(o)`. Vì vậy, chúng cũng bắt đầu không sớm hơn `e(g)`. Thay `o` bằng `g` vẫn tạo ra một lịch hợp lệ và không làm giảm số công việc.

Suy ra tồn tại một lịch tối ưu bắt đầu bằng `g`. Vì các công việc có thời lượng dương, `g` không thể đồng thời là một công việc xuất hiện sau `o` trong lịch này: một công việc đứng sau phải kết thúc muộn hơn `e(o)`. Phép thay thế vì thế không tạo ra việc chọn trùng một công việc.

**Phần còn lại có cùng dạng bài toán.** Sau khi chọn `g`, chỉ cần xét các công việc bắt đầu từ `e(g)` trở đi. Nếu phần còn lại của một lịch tối ưu chưa là lịch có số công việc lớn nhất trong tập tương thích này, ta có thể thay bằng một lịch tốt hơn và cải thiện toàn bộ lời giải. Điều đó mâu thuẫn với tính tối ưu ban đầu.

Áp dụng lại cùng lập luận cho tập còn lại, hoặc quy nạp theo số công việc, ta thu được lựa chọn kết thúc sớm nhất ở mọi bước mà vẫn đạt số công việc tối đa. Khi không còn công việc tương thích, không thể nối thêm công việc nào.

**Liên hệ với một lần duyệt.** Sau khi sắp xếp theo thời điểm kết thúc, công việc tương thích đầu tiên gặp được chính là một công việc kết thúc sớm nhất trong các lựa chọn còn lại. Công việc bị bỏ vì bắt đầu trước `lastEnd` không thể phù hợp về sau, vì thời điểm kết thúc của lịch đã chọn chỉ tăng. Do đó vòng duyệt thực hiện đúng quy trình tham lam vừa chứng minh.

Chỉ chứng minh “công việc kết thúc sớm để lại nhiều thời gian hơn” là chưa đủ. Phép thay thế trong lịch tối ưu chính là bước giải thích tại sao lựa chọn ấy không làm mất đáp án tốt nhất.

### 4.5. Phân tích tài nguyên

- Sắp xếp cần `O(n log n)` thời gian.
- Duyệt và đếm cần `O(n)` thời gian.
- Tổng thời gian là `O(n log n)`.
- Lưu toàn bộ công việc cần `O(n)` bộ nhớ; phần duyệt chỉ dùng thêm một số biến.

Trong cài đặt C++ dưới đây, `std::sort` không cần một bản sao đầy đủ của mảng. Các triển khai thông dụng dùng thêm ngăn xếp cỡ `O(log n)` cho việc sắp xếp; tổng bộ nhớ của chương trình vẫn là `O(n)` do mảng công việc.

Có thể ước lượng dung lượng mảng bằng `n × sizeof(Interval)`. Nếu một `Interval` chiếm 16 byte trên môi trường đang dùng, `200 000` công việc chiếm khoảng 3,2 MB theo hệ thập phân. Đây chỉ là phần lưu phần tử; vẫn phải tính bộ nhớ của môi trường chạy, thư viện và các cấu trúc khác khi đối chiếu giới hạn tổng.

## 5. Kỹ năng cài đặt giữ cho mã nguồn khớp với chứng minh

### 5.1. Cài đặt C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Interval {
    long long start;
    long long finish;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }

    vector<Interval> jobs(n);
    for (auto& job : jobs) {
        cin >> job.start >> job.finish;
    }

    sort(jobs.begin(), jobs.end(),
         [](const Interval& a, const Interval& b) {
             if (a.finish != b.finish) {
                 return a.finish < b.finish;
             }
             return a.start < b.start;
         });

    int answer = 0;
    long long lastEnd = 0;
    bool hasChosen = false;

    for (const auto& job : jobs) {
        if (!hasChosen || job.start >= lastEnd) {
            ++answer;
            lastEnd = job.finish;
            hasChosen = true;
        }
    }

    cout << answer << '\n';
    return 0;
}
```

Mã giả ngắn có thể chỉ nói “nếu phù hợp thì chọn”. Mã chạy thật phải quyết định chính xác “phù hợp” là phép so sánh nào, trạng thái ban đầu ra sao và kiểu dữ liệu nào lưu được giá trị.

### 5.2. Những quyết định cài đặt có cơ sở

**Dùng `>=` để cho phép hai công việc tiếp giáp.** Đề dùng khoảng nửa mở `[s,e)`, nên `[1,3)` và `[3,5)` được chọn cùng nhau. Đổi điều kiện thành `>` sẽ giải một bài toán khác và làm mất đáp án hợp lệ.

**Dùng `hasChosen` để biểu diễn trạng thái chưa có lịch.** Biến `lastEnd` khởi tạo bằng `0`, nhưng chương trình không dùng giá trị ấy để loại công việc trước lần chọn đầu tiên. Điều này cần thiết vì đầu vào cho phép thời điểm âm. Nếu bỏ `hasChosen` và luôn yêu cầu `start >= 0`, chương trình sẽ bỏ sai các công việc âm.

**So sánh trực tiếp khi sắp xếp.** Comparator trả về kết quả của `<`, không dùng phép trừ và không dùng `<=`. Comparator của `std::sort` phải tạo ra thứ tự yếu nghiêm ngặt; một phần tử không được đứng trước chính nó. Với hai công việc giống nhau, cả hai chiều so sánh đều trả về `false`.

**Chọn kiểu dữ liệu theo miền giá trị và phép toán.** `answer` không vượt `200 000`, nên dùng `int` là phù hợp trên môi trường thi C++ thông dụng. Các mốc thời gian dùng `long long` để có miền biểu diễn rộng; thuật toán này chỉ so sánh chúng, không cần tính độ dài hay cộng dồn thời gian.

**Giữ đúng hợp đồng đầu ra.** Chỉ in đáp án và xuống dòng, không in lời nhắc nhập hay thông báo gỡ lỗi. Chương trình này xử lý đúng một bộ dữ liệu, phù hợp với đề minh họa; nếu đề có nhiều bộ, phải bổ sung vòng đọc tương ứng và khởi tạo lại trạng thái cho từng bộ.

### 5.3. Bất biến nối chương trình với thuật toán

Trước mỗi lượt duyệt:

- `answer` là số công việc chương trình đã chọn.
- Nếu `hasChosen` đúng, `lastEnd` là thời điểm kết thúc của công việc được chọn gần nhất.
- Các công việc đã chọn tạo thành một lịch hợp lệ.

Khi bỏ một công việc, các khẳng định trên không thay đổi. Khi chọn, điều kiện `start >= lastEnd` giữ cho lịch hợp lệ; ba phép cập nhật giữ cho biến đếm và trạng thái nhất quán.

Bất biến này xác nhận cách chương trình lưu lịch và đếm đáp án. Tính tối ưu còn dựa vào thứ tự sắp xếp và lập luận đổi chỗ ở phần trước. Một vòng lặp bảo toàn lịch hợp lệ nhưng sắp xếp theo thời điểm bắt đầu vẫn có thể trả về đáp án kém tối ưu.

### 5.4. Kiểu của biểu thức cũng quan trọng

Ở một bài khác, nếu cần tính số đoạn con `n(n+1)/2` với `n = 200 000`, kết quả là `20 000 100 000`, vượt miền số nguyên có dấu 32 bit.

Trong C++, đoạn sau vẫn có thể tràn trước khi gán vào biến lớn:

```cpp
int n = 200000;
long long count = n * (n + 1) / 2;  // Tích được tính bằng int trước.
```

Cần đưa phép tính sang kiểu rộng ngay từ đầu:

```cpp
long long count = 1LL * n * (n + 1) / 2;
```

Tràn số nguyên có dấu trong C++ là hành vi không xác định. Không nên dựa vào việc nó “quay vòng” theo một cách cố định. Kiểm tra kiểu biến đích là chưa đủ; phải xét cả kiểu và giới hạn của giá trị trung gian.

## 6. Tự kiểm thử dựa trên điểm dễ phá vỡ lời giải

### 6.1. Thiết kế ca kiểm thử theo từng giả thiết

Các dòng dưới đây là **các ca độc lập**; mỗi dòng cần được tạo thành một đầu vào riêng theo định dạng đã mô tả.

| Các công việc | Đáp án | Điều được kiểm tra |
|---|---:|---|
| Không có công việc, `n = 0` | 0 | Tập rỗng, vòng duyệt không chạy |
| `[5,9)` | 1 | Một phần tử và lần chọn đầu tiên |
| `[1,2)`, `[2,3)`, `[3,4)` | 3 | Cho phép hai đầu mút bằng nhau |
| `[0,10)`, `[1,9)`, `[2,8)` | 1 | Các công việc chồng lấn nhau |
| `[1,3)`, `[1,3)`, `[3,4)` | 2 | Công việc trùng và comparator khi bằng nhau |
| `[-5,-3)`, `[-3,-1)` | 2 | Mốc âm, tránh khởi tạo sai `lastEnd` |
| `[7,8)`, `[1,4)`, `[5,7)`, `[2,3)`, `[3,5)` | 4 | Đầu vào chưa sắp xếp |
| `[-1000000000,0)`, `[0,1000000000)` | 2 | Giá trị biên và công việc tiếp giáp |

Ngoài đáp án cuối, có thể ghi lại thứ tự sau sắp xếp và mỗi lần cập nhật `lastEnd` khi gỡ lỗi cục bộ. Phải bỏ hoặc tắt các dòng xuất gỡ lỗi trước khi nộp.

### 6.2. Dùng lời giải vét cạn nhỏ làm đối chứng

Với `n` nhỏ, chẳng hạn `n ≤ 18`, có thể viết một chương trình đối chứng:

1. Liệt kê mọi tập con của các công việc.
2. Với mỗi tập con, sắp xếp các công việc được chọn theo thời điểm bắt đầu.
3. Kiểm tra các cặp liên tiếp: thời điểm kết thúc công việc trước phải không lớn hơn thời điểm bắt đầu công việc sau.
4. Lấy số lượng lớn nhất trong các tập hợp lệ.
5. So sánh kết quả với thuật toán tham lam trên cùng đầu vào.

Do mọi công việc có thời lượng dương, điều kiện trên các cặp liên tiếp trong thứ tự thời gian đủ để xác nhận cả lịch không chồng lấn. Chi phí vét cạn tăng theo `2ⁿ`, nên chỉ phù hợp để kiểm tra dữ liệu nhỏ.

Để tránh hai chương trình cùng mắc một lỗi, lời giải đối chứng nên thể hiện trực tiếp định nghĩa hợp lệ thay vì sao chép quy tắc tham lam. Khi sinh dữ liệu, cần bảo đảm `start < finish`, đồng thời chủ động tạo mốc âm, đầu mút trùng và đoạn trùng. Lưu hạt giống ngẫu nhiên hoặc toàn bộ đầu vào gây lệch để tái hiện lỗi.

So sánh nhiều ca nhỏ có khả năng tìm phản ví dụ và lỗi cài đặt. Nó vẫn không thay thế chứng minh cho mọi đầu vào hợp lệ.

### 6.3. Kiểm tra tính chất mà không cần biết trước đáp án

Một số phép biến đổi phải giữ nguyên kết quả của bài này:

- Đảo thứ tự các dòng công việc không làm thay đổi đáp án.
- Cộng cùng một hằng số vào mọi mốc thời gian không làm thay đổi đáp án, nếu dữ liệu mới vẫn nằm trong miền hợp lệ.
- Thêm một công việc vào dữ liệu không thể làm giảm đáp án tối ưu.

Nếu chương trình vi phạm một tính chất, chắc chắn có lỗi. Nếu nó vượt qua các phép thử, chưa thể kết luận chương trình hoàn toàn đúng.

## 7. Đọc kết quả chấm để xác định lớp vấn đề

Tên và chi tiết thông báo có thể khác nhau giữa các hệ thống, nhưng các nhóm kết quả thường dùng có ý nghĩa sau:

| Kết quả | Điều đã biết | Hướng kiểm tra ban đầu |
|---|---|---|
| Compile Error | Mã chưa được biên dịch thành công | Đọc thông báo lỗi đầu tiên, kiểm tra cú pháp, thư viện và chuẩn ngôn ngữ |
| Wrong Answer | Chương trình không cho kết quả được chấp nhận ở ít nhất một ca | Đối chiếu mô hình, chứng minh, điều kiện biên, kiểu số và định dạng đầu ra |
| Time Limit Exceeded | Chương trình vượt giới hạn thời gian | Tính lại độ phức tạp, số lần xử lý, vòng lặp không kết thúc và chi phí thao tác |
| Memory Limit Exceeded | Chương trình vượt giới hạn bộ nhớ | Kích thước mảng, bản sao dữ liệu, bảng trạng thái, cấp phát và độ sâu đệ quy |
| Runtime Error | Chương trình gặp lỗi trong khi chạy | Truy cập ngoài mảng, chia cho 0, ngăn xếp và các thao tác không hợp lệ |
| Accepted | Chương trình vượt qua các ca kiểm thử của hệ thống | Ghi nhận kết quả; khi học, tiếp tục diễn giải được vì sao thuật toán đúng |

Một verdict không tự xác định nguyên nhân. Wrong Answer có thể xuất phát từ tham lam sai hoặc chỉ từ dấu `>` thay vì `>=`. Time Limit Exceeded có thể do độ phức tạp lớn hoặc vòng lặp không tiến lên. Các lỗi bộ nhớ và hành vi không xác định cũng có thể biểu hiện khác nhau tùy lần chạy.

Với bài chọn lịch, có thể thu hẹp lỗi theo trình tự:

1. Kiểm tra đọc đủ `n` công việc và chỉ in một số.
2. Chạy ca hai công việc tiếp giáp để xác nhận dấu so sánh.
3. Chạy ca mốc âm để xác nhận trạng thái đầu tiên.
4. Chạy phản ví dụ của “bắt đầu sớm nhất” để xác nhận tiêu chí sắp xếp.
5. Nếu sai ở ca lớn nhưng đúng ở ca nhỏ, kiểm tra kiểu số, giới hạn mảng và các khác biệt của cài đặt; vẫn không loại trừ khả năng thuật toán sai.
6. Nếu quá thời gian, xác nhận không còn vòng lặp xét mọi cặp và đo thời gian ở dữ liệu lớn hợp lệ.

Một lần sửa nên gắn với nguyên nhân cụ thể và một ca tái hiện được. Sau khi sửa, chạy lại ca gây lỗi cùng những ca biên có liên quan.

## 8. Phối hợp ba năng lực trong thời gian thi

Khi thời gian có hạn, không nhất thiết viết chứng minh dài ra giấy. Cần giữ một bản giải thích đủ ngắn để tự kiểm tra quyết định chính:

| Thời điểm | Việc cần chốt | Ví dụ trong bài chọn lịch |
|---|---|---|
| Sau khi đọc đề | Mục tiêu, điều kiện hợp lệ, miền dữ liệu | Tối đa số lượng; khoảng nửa mở; cho phép mốc âm |
| Trước khi viết mã | Thuật toán và bước bảo đảm tối ưu | Chọn kết thúc sớm nhất; phép đổi công việc đầu tiên |
| Trước khi chọn cấu trúc dữ liệu | Thời gian và bộ nhớ dự kiến | Sắp xếp `O(n log n)`, lưu `O(n)` |
| Trong khi viết mã | Mỗi biến biểu diễn điều gì | `lastEnd` chỉ có ý nghĩa sau lần chọn đầu |
| Trước khi nộp | Ca nhỏ, ca biên, định dạng | Rỗng, tiếp giáp, âm, trùng, chưa sắp xếp |
| Khi nhận verdict | Lỗi thuộc lớp nào, có ca tái hiện không | Phân biệt hướng tham lam sai với dấu so sánh sai |

Nếu chưa giải thích được vì sao lựa chọn quan trọng là an toàn, nên dành thời gian tìm phản ví dụ nhỏ trước khi cài đặt dài. Nếu đã chứng minh được nhưng mã sai ở ca đơn giản, hãy truy vết trạng thái và so sánh nó với ý nghĩa đã định của từng biến.

Tốc độ thi đấu được cải thiện khi những công việc này thành thói quen. Việc viết mã nhanh giúp tiết kiệm thời gian, còn mô hình đúng và chứng minh rõ giúp tránh phải viết lại cả lời giải.

## 9. Bài tập tự đối chiếu

Hãy tự trả lời trước khi đọc phần gợi ý bên dưới.

1. Vì sao hai công việc `[1,3)` và `[3,5)` phải được chọn cùng nhau khi cần tối đa số lượng?
2. Một chương trình khởi tạo `lastEnd = 0` và không dùng `hasChosen` sai ở đầu vào nhỏ nào?
3. Cho ba công việc có lợi nhuận: `[0,2)` nhận 1, `[2,4)` nhận 1, `[0,4)` nhận 100. Nếu đổi mục tiêu thành tối đa lợi nhuận, thuật toán kết thúc sớm nhất có còn đúng không?
4. Mệnh đề “các công việc đã chọn không chồng lấn” còn thiếu gì để chứng minh thuật toán tối ưu?
5. Vì sao chương trình đạt Accepted vẫn cần một lời giải thích về tính đúng đắn khi dùng làm tài liệu học?

### Gợi ý đối chiếu

1. Các khoảng là nửa mở; công việc đầu không còn chiếm máy tại thời điểm 3. Hai công việc hợp lệ và chọn cả hai đạt số lượng 2.
2. Chỉ cần `n = 1` với công việc `[-2,-1)`. Đáp án đúng là 1, còn điều kiện bắt đầu không nhỏ hơn 0 sẽ loại công việc đó.
3. Không. Tham lam chọn hai công việc đầu, tổng lợi nhuận bằng 2; chọn riêng `[0,4)` đạt 100. Phép đổi công việc trong chứng minh số lượng không bảo toàn tổng lợi nhuận.
4. Nó chỉ chứng minh tính hợp lệ. Cần chứng minh không có lịch hợp lệ nào chọn được nhiều công việc hơn, chẳng hạn bằng lập luận đổi chỗ và quy nạp.
5. Accepted xác nhận chương trình qua bộ kiểm thử của hệ thống. Chứng minh giải thích vì sao phương pháp đúng trên toàn bộ miền đầu vào đã nêu và giúp xác định giả thiết nào phải được giữ khi biến đổi bài toán.