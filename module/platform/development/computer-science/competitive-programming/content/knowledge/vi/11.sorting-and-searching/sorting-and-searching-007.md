# Xử lý biên, tràn số và điều kiện dừng của binary search

Một vòng tìm kiếm nhị phân có thể chỉ gồm vài dòng nhưng kết hợp nhiều điều kiện: miền có thứ tự, đáp án nằm trong khoảng, điểm giữa hợp lệ, phép kiểm tra không tràn và mỗi nhánh thật sự làm khoảng nhỏ đi.

Phần lớn lỗi khó thấy xuất hiện khi trộn các mẫu đúng riêng lẻ: dùng điều kiện dừng của đoạn đóng với cập nhật của biên đúng/sai, lấy điểm giữa làm tròn xuống nhưng giữ low=mid, hoặc dùng n làm giá trị đánh dấu rồi đọc a[n].

Cách kiểm soát là **chọn một bất biến, chứng minh từng cập nhật giữ bất biến và kiểm tra mọi biểu thức trung gian**. Bài học dùng C++17 và ví dụ căn bậc hai nguyên để xử lý đồng thời đầu mút, tràn số, chia cho 0 và tiến triển của vòng lặp.

## 1. Bốn điều cần chốt trước vòng while

| Điều cần chốt | Câu hỏi |
|---|---|
| Mục tiêu | Tìm vị trí đúng đầu tiên, đúng cuối cùng hay một giá trị bất kỳ? |
| Miền và cận | Các biến biên là chỉ số thật, ranh giới hay giá trị đánh dấu? Đáp án có tồn tại trong miền không? |
| Bất biến | Điều gì luôn đúng về phần đã loại và khoảng còn lại? |
| Tiến triển | Mỗi nhánh loại ít nhất một ứng viên nào? Vì sao không mắc lại cùng trạng thái? |

Sau đó kiểm tra số học của mid và của hàm điều kiện. Một công thức mid an toàn không cứu được phép nhân bị tràn bên trong check.

Tính đơn điệu cũng cần được chứng minh từ đề. “Đáp án là một con số” không đủ để chia đôi miền. Điều kiện có thể đúng rồi sai rồi đúng, hoặc hàm kiểm tra cài sai có thể không khớp điều kiện đã chứng minh.

### 1.1. Tách ba trách nhiệm

Một lời giải tìm kiếm nhị phân cần:

1. Điều kiện toán học có một chiều phù hợp.
2. Hàm kiểm tra trả lời đúng điều kiện trên mọi giá trị được thử.
3. Vòng tìm kiếm tìm đúng ranh giới của các câu trả lời ấy.

Nếu một trong ba sai, chương trình có thể trả kết quả hợp lý trên mẫu nhưng sai ở biên. Khi điều tra, kiểm tra riêng hàm điều kiện tại các giá trị biết trước trước khi sửa vòng while theo phỏng đoán.

## 2. Biến thể thứ nhất: vị trí đầu tiên đạt điều kiện

### 2.1. Hợp đồng và biểu diễn không có đáp án

Cho dãy a tăng không giảm, có n phần tử và chỉ số từ 0. Tìm vị trí đầu tiên p sao cho a[p]≥x. Nếu không có, trả n.

Ranh giới trả về thuộc 0..n. Các chỉ số được phép đọc của a chỉ thuộc 0..n−1. n là một kết quả đánh dấu hợp lệ, không phải phần tử thật.

Dùng khoảng ban đầu:

```text
low = 0
high = n.
```

Bất biến:

```text
Mọi chỉ số <low có giá trị <x.
Mọi chỉ số ≥high và <n có giá trị ≥x.
Ranh giới cần tìm thuộc [low,high].
```

Ban đầu hai miền bên ngoài có thể rỗng; đáp án nằm trong 0..n theo định nghĩa.

### 2.2. Cập nhật và chỉ số giữa

```cpp
int firstAtLeast(const std::vector<long long>& a, long long x) {
    // Giả sử a tăng không giảm và kích thước vừa int.
    int low = 0;
    int high = static_cast<int>(a.size());

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (a[mid] < x) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

Khi low<high, mid<high≤n nên mid<n. Vì vậy a[mid] được đọc trong miền dù high có thể bằng n.

- Nếu a[mid]<x, mọi phần tử trước hoặc tại mid cũng nhỏ hơn x. Loại chúng bằng low=mid+1.
- Nếu a[mid]≥x, vị trí đầu tiên đạt không nằm bên phải mid. Giữ mid bằng high=mid.

Khoảng luôn ngắn đi. Khi low=high, hai miền đã được phân định và đó là ranh giới cần tìm.

### 2.3. Những ca biên được xử lý thế nào?

| Dãy | x | Kết quả | Diễn giải |
|---|---:|---:|---|
| Rỗng | 5 | 0 | Không vào vòng lặp, không đọc phần tử |
| `[5]` | 5 | 0 | Phần tử đầu đã đạt |
| `[5]` | 6 | 1 | Trả n, không đọc a[n] |
| `[2,2,2]` | 2 | 0 | Tìm đầu tiên trong khối bằng nhau |
| `[1,3,7]` | 4 | 2 | Có thể trả phần tử lớn hơn x khi x không tồn tại |
| `[1,3,7]` | 0 | 0 | Mọi phần tử đều đạt |

Nếu bài hỏi tồn tại x, cần thêm `position<n && a[position]==x`. Ranh giới hợp lệ không tự bảo đảm tìm đúng một phần tử bằng x.

Nếu hàm hoặc bài không cho dãy rỗng, ca rỗng không phải phản ví dụ của miền ấy. Mẫu hàm trên xử lý được vì đã định nghĩa n=0 là một trường hợp có ranh giới 0.

## 3. Điểm giữa và cập nhật phải đi cùng nhau

### 3.1. Làm tròn xuống và nhánh low=mid+1

Trong biến thể đầu, mid làm tròn xuống. Khi khoảng chỉ còn hai ranh giới kề nhau, mid có thể bằng low. Nhánh tiến biên trái phải bỏ mid bằng `mid+1` nếu đã chứng minh nó không phải đáp án.

Nếu viết:

```text
nếu a[mid]<x:
    low=mid
```

thì low có thể giữ nguyên. Ví dụ a=[5], x=6 tạo low=0, high=1, mid=0 mãi mãi.

Không chữa bằng dừng sau một số lượt tùy ý rồi trả low. Điều đó làm chương trình kết thúc nhưng không bảo đảm ranh giới đã tìm đúng.

### 3.2. Nếu cần giữ mid ở biên trái, chọn một thiết kế khác

Với mục tiêu tìm giá trị đúng cuối cùng trong đoạn đóng, nhánh đúng thường cần giữ mid vì chính mid có thể là đáp án. Khi dùng low=mid, điểm giữa nên làm tròn lên trong biến thể sẽ trình bày ở ví dụ căn bậc hai.

Khi low<high, mid làm tròn lên lớn hơn low, nên giữ mid vẫn làm biên trái tiến lên. Nhánh sai có thể loại mid bằng high=mid−1.

Không phải mọi binary search đều cần mid trên hoặc mid dưới theo cùng một quy tắc. Sự lựa chọn phải được chứng minh cùng bất biến và điều kiện dừng.

### 3.3. Biên đúng/sai là một biến thể riêng

Một mẫu khác có thể giữ low là một giá trị đúng, high là một giá trị sai, và lặp khi high−low>1. Mẫu đó có cách khởi tạo, giá trị đánh dấu và hậu điều kiện riêng.

Nếu high là giá trị ngay sau miền, phải biểu diễn được nó. Dùng `maximum+1` khi maximum đã là giới hạn kiểu có thể làm hỏng chương trình trước lượt while đầu tiên.

Chọn một mẫu đủ cho bài và giữ nó nhất quán. Đừng ghép high=mid của một mẫu với low=mid, while khác mẫu chỉ vì từng dòng đã xuất hiện trong một lời giải đúng khác.

## 4. Công thức mid không phải phép bảo vệ cho mọi miền số

### 4.1. Tránh cộng hai cận khi không cần

Công thức:

```cpp
mid = (low + high) / 2;
```

có thể tràn ở low+high dù kết quả trung bình nằm giữa hai số và vừa kiểu.

Với miền `0≤low≤high≤MAX` trong một kiểu có dấu, dùng:

```cpp
mid = low + (high - low) / 2;
```

Hiệu không âm và không vượt MAX; kết quả nằm giữa low và high. Đây là căn cứ an toàn trên miền đó.

### 4.2. Hiệu hai cận cũng cần miền phù hợp

Nếu low rất âm và high rất dương, high−low có thể vượt miền có dấu. Công thức dùng hiệu không tự an toàn trên mọi cặp long long.

Ví dụ, một khoảng gần toàn bộ miền số nguyên có dấu 64 bit cần cách tính điểm giữa hoặc kiểu trung gian phù hợp với môi trường, hoặc biến đổi miền đã được chứng minh. Không chỉ chuyển hai biến sang long long rồi xem vấn đề đã hết.

Trong các ví dụ của bài, miền chỉ số nhỏ hoặc miền đáp án không âm có cận rõ, nên hiệu nằm trong kiểu. Khi làm bài khác, kiểm tra lại đúng cận ấy.

### 4.3. Tránh cộng 1 trong công thức mid trên nếu nó có thể tràn

Một công thức mid làm tròn lên thường viết:

```text
low + (high−low+1)/2.
```

Nếu high−low bằng giá trị lớn nhất của kiểu, phần +1 có thể vượt miền. Có thể tính bằng chia và lấy dư của hiệu không âm:

```cpp
long long difference = high - low;
long long mid = low + difference / 2 + difference % 2;
```

Kết quả vẫn nằm trong [low,high]. Trong bài có cận `10¹⁸`, cả hai cách có thể vừa long long, nhưng dạng theo thương và dư làm rõ rằng không cần tạo hiệu cộng 1.

Điều kiện hiệu không âm và vừa kiểu vẫn phải được đáp ứng. Không biến một công thức thành quy tắc chung không có tiền điều kiện.

## 5. Ví dụ chính: căn bậc hai nguyên không dùng số thực

### 5.1. Đề bài và dữ kiện

Cho q số nguyên X. Với mỗi X, in số nguyên lớn nhất r sao cho:

```text
r ≥ 0
r² ≤ X.
```

Dữ kiện minh họa:

```text
1 ≤ q ≤ 200 000
0 ≤ X ≤ 10¹⁸
Mỗi X là một câu hỏi độc lập.
```

Đầu vào có q rồi q số. Đầu ra có một r cho mỗi X theo thứ tự đầu vào. Không yêu cầu số thực hay sai số; kết quả là căn bậc hai nguyên lấy sàn chính xác.

Ca tự kiểm tra:

```text
Input
7
0
1
2
15
16
17
1000000000000000000

Output
0
1
1
3
4
4
1000000000
```

Các giá trị 15, 16, 17 nằm ngay dưới, tại và trên một số chính phương. Chúng giúp phát hiện dấu so sánh và hậu điều kiện sai.

### 5.2. Hàm điều kiện và tính đơn điệu

Trên miền r không âm, đặt:

```text
P(r) = [r² ≤ X].
```

Nếu r₂≥r₁≥0 và P(r₂) đúng, thì `r₁²≤r₂²≤X`, nên P(r₁) cũng đúng. Các câu trả lời có dạng true rồi false theo r tăng.

Mục tiêu là giá trị true cuối cùng. Miền không âm là một phần lập luận: hàm r² không tăng theo cùng một chiều trên toàn miền có cả số âm và dương.

### 5.3. Cận không cần phép cộng sentinel

Chọn đoạn đóng:

```text
low=0
high=X.
```

0 luôn khả thi. Nếu X=0, hai cận đã bằng nhau. Nếu X≥1, căn bậc hai nguyên không thể lớn hơn X, nên đáp án nằm trong khoảng.

high không bắt buộc là ngưỡng sai. Với X=0 hoặc 1, nó còn là đáp án. Bất biến của biến thể này chỉ cần low khả thi và đáp án thuộc đoạn đóng [low,high].

Có thể chọn cận trên chặt hơn từ giới hạn đề, nhưng không cần làm vậy để có khoảng hữu hạn và cỡ 60 lượt chia đôi trong miền hiện tại.

## 6. Tránh tràn trong hàm kiểm tra

### 6.1. mid vừa kiểu không có nghĩa mid*mid vừa kiểu

Với high=X có thể bằng `10¹⁸`, những mid đầu cũng rất lớn. mid² có thể đạt cỡ `10³⁶`, vượt số nguyên có dấu 64 bit thông dụng.

Đoạn:

```cpp
if (mid * mid <= value) {
    // ...
}
```

vì vậy không an toàn trên toàn miền thử, dù đáp án cuối chỉ cỡ `10⁹`.

Đừng tính tích rồi tìm cách phát hiện tràn từ kết quả. Trong C++, tràn số nguyên có dấu là hành vi không xác định; không có bảo đảm rằng tích sẽ quay vòng theo một giá trị cố định để kiểm tra sau.

### 6.2. Chuyển so sánh tích thành so sánh thương

Với mid>0 và X≥0:

```text
mid² ≤ X
khi và chỉ khi
mid ≤ floor(X/mid).
```

Dùng phép chia nguyên để kiểm tra mà không tạo tích. Cần xử lý mid=0 riêng để tránh chia cho 0:

```cpp
bool squareWithin(long long candidate, long long value) {
    // Tiền điều kiện: candidate >= 0 và value >= 0.
    return candidate == 0 || candidate <= value / candidate;
}
```

`||` đoản mạch nên khi candidate bằng 0, biểu thức chia không được đánh giá. Nếu tách thành hai câu lệnh mà vẫn tính value/candidate trước nhánh, bạn chưa tránh lỗi.

Phép biến đổi dựa trên dấu và mẫu dương. Không áp một công thức chia bất đẳng thức cho các giá trị âm mà bỏ qua việc chiều có thể đổi hoặc quy tắc làm tròn khác.

### 6.3. Biến đích rộng không cứu tích tính bằng kiểu nhỏ

Nếu mid là int và bạn viết:

```cpp
long long square = mid * mid;
```

thì phép nhân có thể đã được thực hiện bằng int trước khi gán. Chuyển một toán hạng sang long long có thể sửa cho miền có tích vừa long long, nhưng không đủ khi miền mid cho phép tới `10¹⁸`.

Cần chọn một trong hai căn cứ rõ:

- Chứng minh tích luôn vừa kiểu của phép tính.
- Dùng một phép kiểm tra tương đương không tạo tích vượt miền, như so sánh qua thương ở trên.

Không đổi kiểu theo tên gọi “lớn hơn” mà chưa tính cận trung gian.

## 7. Biến thể tìm true cuối cùng trong đoạn đóng

### 7.1. Bất biến và cập nhật

Duy trì:

```text
low là một giá trị khả thi.
Đáp án lớn nhất còn nằm trong [low,high].
```

Khi low<high, lấy mid làm tròn lên. Khi đó `low<mid≤high`.

- Nếu P(mid) đúng, đáp án không nhỏ hơn mid. Đặt low=mid; low mới vẫn khả thi.
- Nếu P(mid) sai, mọi r≥mid cũng sai theo tính đơn điệu. Đặt high=mid−1.

Ở nhánh sai, mid≥1 vì low≥0 và mid>low. Phép trừ mid−1 không xuống dưới 0. Ở nhánh đúng, low tăng thật; ở nhánh sai, high giảm thật. Khoảng luôn thu hẹp.

Khi low=high, đáp án vẫn nằm trong khoảng một giá trị, nên đó là kết quả cần in.

### 7.2. Truy vết X=15

| low | high | mid làm tròn lên | P(mid) | Khoảng sau cập nhật |
|---:|---:|---:|---|---|
| 0 | 15 | 8 | false | `[0,7]` |
| 0 | 7 | 4 | false | `[0,3]` |
| 0 | 3 | 2 | true | `[2,3]` |
| 2 | 3 | 3 | true | `[3,3]` |

Tại khoảng [2,3], mid phải là 3 để nhánh low=mid tiến lên. Nếu lấy sàn bằng 2 và P(2) đúng, khoảng không đổi.

Kết quả 3 thỏa `3²≤15`, còn 4 không thỏa. Đây là hậu điều kiện toán học để xác nhận căn bậc hai lấy sàn, không chỉ là việc while đã kết thúc.

## 8. Cài đặt C++17 hoàn chỉnh

```cpp
#include <iostream>
using namespace std;

bool squareWithin(long long candidate, long long value) {
    return candidate == 0 || candidate <= value / candidate;
}

long long integerSquareRoot(long long value) {
    long long low = 0;
    long long high = value;

    while (low < high) {
        long long difference = high - low;
        long long mid = low + difference / 2 + difference % 2;

        if (squareWithin(mid, value)) {
            low = mid;
        } else {
            high = mid - 1;
        }
    }
    return low;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    cin >> queryCount;
    for (int query = 0; query < queryCount; ++query) {
        long long value;
        cin >> value;
        cout << integerSquareRoot(value) << '\n';
    }
    return 0;
}
```

Các hàm nhận giá trị không âm theo đề. squareWithin không được trình bày như hàm cho mọi số nguyên có dấu. integerSquareRoot không cần dùng số thực hoặc làm tròn từ một xấp xỉ.

Mọi cận ở trong `[0,10¹⁸]`, nên hiệu high−low, mid và các phép cộng tạo mid đều vừa long long trên môi trường thi có miền 64 bit có dấu thông dụng. Phép chia dùng mẫu dương hoặc bị bỏ qua ở trường hợp 0.

Mỗi câu hỏi cần O(1+log(X+1)) thời gian và O(1) bộ nhớ phụ. Với X≤`10¹⁸`, có không quá khoảng 60 lượt tìm kiếm. Ở q tối đa, cần đánh giá cả số phép chia và nhập xuất theo ngân sách thời gian thật; con số lượt không tự là bảo đảm số giây.

Các mã và bảng trong bài là nội dung hướng dẫn cùng tính toán tự đối chiếu, chưa phải báo cáo đã biên dịch, benchmark hoặc nhận verdict của hệ thống chấm.

## 9. Không có đáp án, toàn đúng và toàn sai

### 9.1. Bài căn luôn có ngưỡng đúng nhưng bài khác có thể không

0 luôn thỏa căn bậc hai nên ví dụ không có trường hợp miền nghiệm rỗng. Đừng suy bảo đảm đó sang một bài tìm ngưỡng khác.

Với bài tìm giá trị đầu tiên có thể hoàn thành công việc trong ngân sách, có thể không có giá trị phù hợp trong khoảng cho trước. Cần xác định trả gì khi không có và cách vòng tìm kiếm biểu diễn nó.

Một mẫu trả n cho vị trí đầu tiên đã giải quyết trường hợp toàn sai bằng sentinel. Một mẫu giữ high khả thi yêu cầu bạn đã chứng minh high thật sự đúng. Không thể dùng nguyên mẫu ấy khi chưa có ngưỡng đúng nào.

### 9.2. Kiểm tra cận theo đúng vai trò

Phân biệt:

```text
Cận của miền: đáp án không vượt hoặc không nhỏ hơn giá trị này.
Biên đã biết đúng: hàm điều kiện trả true ở đó.
Biên đã biết sai: hàm điều kiện trả false ở đó.
Giá trị đánh dấu: có ý nghĩa ngoài các ứng viên thật.
```

Một biến tên high không quyết định nó thuộc loại nào. Vai trò đến từ bất biến bạn chọn.

Ví dụ high=X của căn là cận miền có thể đúng hoặc sai. high=n của firstAtLeast là ranh giới sau phần tử cuối, không có một a[n] để kiểm tra.

### 9.3. Mở rộng cận cần kiểm tra tràn và tồn tại

Nếu tìm bằng nhân đôi cận tới khi check đúng, mỗi lần tăng vẫn cần nằm trong kiểu và trong miền hợp đồng. Nếu không có ngưỡng đúng, vòng mở rộng có thể không dừng hoặc vượt miền.

Trước khi dùng, có một cận tồn tại hoặc quy tắc dừng hợp lệ khi không thể mở rộng nữa. Nhân đôi là một cách tìm cận, không phải lý do để giả định mọi bài đều có đáp án.

Với một bài có giá trị tối đa đã cho, thường nên dùng trực tiếp căn cứ ấy nếu nó tạo được khoảng rõ và không gây phép tính không an toàn.

## 10. Kiểm tra điều kiện dừng của tìm kiếm số thực

Bài số thực có thể chia đôi một khoảng nhưng không dùng nguyên kết luận của miền số nguyên. Sau nhiều lần, hai số thực biểu diễn được có thể không còn điểm giữa khác cả hai cận do độ chính xác hữu hạn.

Một điều kiện kiểu `while (low<high)` không tự bảo đảm kết thúc trên số thực khi cập nhật một cận bằng mid. Điều kiện theo sai số hoặc số lượt cố định cần gắn với:

- Độ rộng khoảng ban đầu.
- Số lần chia đôi để đạt sai số mong muốn.
- Độ chính xác kiểu số và phép kiểm tra.
- Cách lấy kết quả và số chữ số in.

Nếu dùng sai số tuyệt đối cho một miền rất rộng hoặc rất nhỏ, cần kiểm tra nó có đúng tiêu chí của đề không. Nếu dùng số lượt cố định, giải thích cận độ rộng còn lại chứ không chọn một số theo thói quen.

Tăng precision khi in không sửa được một hàm kiểm tra không ổn định hoặc một khoảng đã mất đáp án. Giữ tách ba phần: tính đơn điệu, kiểm tra và điều kiện dừng theo miền số đang dùng.

## 11. Thiết kế ca kiểm thử cho từng loại biên

### 11.1. Ca của căn bậc hai nguyên

| X | Kết quả | Mục đích |
|---:|---:|---|
| 0 | 0 | Không vào vòng lặp, không chia cho 0 |
| 1 | 1 | Khoảng nhỏ và cả hai cận có thể khả thi |
| 2 | 1 | Nhánh sai sát đáp án |
| 3 | 1 | Giá trị trước số chính phương |
| 4 | 2 | Dấu bằng phải được chấp nhận |
| 15 | 3 | Khoảng hai giá trị và mid trên |
| 16 | 4 | Số chính phương |
| 17 | 4 | Ngay sau số chính phương |
| 999999999999999999 | 999999999 | Gần cận lớn và gần số chính phương |
| 1000000000000000000 | 1000000000 | Đáp án lớn nhất theo giới hạn |

Với kết quả r, có thể kiểm tra P(r) đúng và P(r+1) sai. Trong miền bài, r+1≤`10⁹+1` nên biểu diễn được. Dùng cùng kiểm tra qua thương thay vì tạo một tích không được phân tích.

Hai hậu điều kiện ấy xác nhận r là điểm chuyển của điều kiện đúng. Nếu hàm điều kiện sai yêu cầu toán học, chúng chưa đủ; cần đối chiếu cách kiểm tra riêng.

### 11.2. Đối chiếu trên miền nhỏ

Với X nhỏ, có thể tăng r từ 0 trong một bản đối chứng có cận được kiểm soát, hoặc liệt kê các r tới một giới hạn nhỏ rồi lấy r cuối thỏa bình phương. Khi phép nhân được dùng, chứng minh miền nhỏ làm tích vừa kiểu.

So với bản nhị phân trên cùng X. Nếu lệch, lưu low, high, mid và kết quả kiểm tra từng bước quanh vị trí sai. Khoảng hai giá trị thường giúp phát hiện cập nhật không tiến hoặc trả nhầm cận.

Không dùng bản tăng r tuyến tính ở X tối đa rồi gán thời gian của nó cho thuật toán nhị phân.

### 11.3. Ca tổng quát cho mọi vòng tìm kiếm

Trước khi nộp, xem các dạng hợp lệ tương ứng:

- Miền chỉ có một ứng viên.
- Đáp án ở đầu hoặc cuối miền.
- Không có đáp án nếu bài cho phép.
- Hàm điều kiện đúng với mọi ứng viên.
- Có nhiều giá trị bằng nhau trong dữ liệu.
- Một lần chuyển tại đúng ngưỡng bằng nhau.
- Hai biên kề nhau.
- Giá trị số lớn đủ kích hoạt phép tính trung gian nguy hiểm.

Không cần mọi bài có mọi trường hợp. Ví dụ căn không có miền toàn sai; một bài chỉ cho n≥1 không cần đầu vào n=0. Lấy các ca từ hợp đồng đã nêu.

## 12. Khi verdict không như mong đợi

Nếu TLE ngay trên một ca rất nhỏ, kiểm tra khoảng có thay đổi ở mọi nhánh không. Với low=mid và mid sàn, hãy xem trường hợp hai cận kề nhau trước khi tối ưu nhập xuất.

Nếu Runtime Error chỉ khi không có đáp án, xem sentinel hoặc end có bị đọc như phần tử thật không. Nếu có chia, kiểm tra mẫu số và nhánh đánh giá trước phép chia.

Nếu Wrong Answer ở số lớn, tính lại cận của low+high, high−low, mid² và mọi biểu thức trong check. Đừng chỉ đổi biến kết quả mà bỏ kiểu của toán hạng.

Nếu sai với phần tử trùng, xác định bạn cần vị trí đầu, cuối hay một vị trí bất kỳ. Nếu sai sau nhiều câu hỏi, kiểm tra low, high và trạng thái của check có được tạo lại cho mỗi lần không.

Nếu đổi tối ưu hoặc thêm log làm biểu hiện đổi, xem hành vi không xác định và dữ liệu chưa khởi tạo. Một công thức được chứng minh đúng về số nguyên toán học vẫn phải được chuyển sang phép tính máy hợp lệ.

Một nhật ký ngắn có thể ghi:

```text
Mục tiêu và miền tìm:
Bất biến đã chọn:
Ca gây lỗi:
low, high, mid tại bước đầu sai:
Điều kiện số học hoặc truy cập bị vi phạm:
Thay đổi và ca chạy lại:
```

## 13. Bài tập tự đối chiếu

1. Trong firstAtLeast, tại sao high=n không dẫn tới việc đọc a[n] khi vòng lặp đúng?
2. Vì sao low=mid ở nhánh bỏ mid có thể khiến tìm kiếm không kết thúc?
3. Công thức `low+(high−low)/2` có tự an toàn nếu low và high nằm gần hai đầu đối diện của miền long long không?
4. Vì sao mid² có thể tràn ở bài căn dù đáp án chỉ tới `10⁹`?
5. Với candidate dương, phép so sánh nào tương đương candidate²≤X mà không tạo tích?
6. Tìm true cuối cùng với low=mid trong biến thể đoạn đóng đã nêu nên dùng mid sàn hay mid trần? Vì sao?
7. Một hàm điều kiện toàn false có phải không đơn điệu không? Vấn đề cần xử lý là gì?
8. Khi tìm kiếm trên số thực, vì sao while(low<high) cùng một cập nhật mid chưa đủ bảo đảm dừng?

### Gợi ý đối chiếu

1. Khi low<high, mid<high≤n nên mid≤n−1. n chỉ là ranh giới kết quả.
2. Mid có thể bằng low, đặc biệt khi hai cận kề nhau, nên toàn bộ trạng thái giữ nguyên.
3. Không. Hiệu high−low có thể đã vượt miền; cần kiểm tra cận theo bài hoặc dùng thiết kế số học phù hợp.
4. Các giá trị được thử trong khoảng ban đầu có thể tới cỡ `10¹⁸`; bình phương chúng không vừa 64 bit.
5. `candidate≤X/candidate`, với X≥0 và phép chia nguyên; xử lý candidate=0 trước.
6. Mid làm tròn lên để khi low<high thì mid>low và nhánh đúng luôn tiến.
7. Nó vẫn đơn điệu. Cần biểu diễn và trả đúng trường hợp không có đáp án, hoặc chứng minh cận ban đầu phải chứa một ngưỡng đúng.
8. Do làm tròn hữu hạn, mid có thể bằng một cận nên cập nhật không làm khoảng thay đổi. Điều kiện dừng cần gắn với sai số hoặc số lượt có căn cứ.

Một vòng binary search đáng tin phải có cận đúng vai trò, biểu thức an toàn và một lý do tiến triển cho mọi nhánh. Hãy kiểm tra các khoảng nhỏ nhất cùng các giá trị lớn nhất: một phía làm lộ lỗi biên và dừng, phía kia làm lộ giới hạn của phép tính máy.