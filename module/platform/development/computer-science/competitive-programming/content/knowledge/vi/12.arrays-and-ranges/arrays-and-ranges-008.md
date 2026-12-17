# Xử lý đoạn rỗng, chỉ số biên và dữ liệu có giá trị âm

Các lỗi ở bài mảng và đoạn thường nằm trong những chi tiết nhỏ nhưng làm đổi đối tượng cần tìm: đoạn có được rỗng không, hai đầu có thuộc đoạn không, chỉ số bắt đầu từ đâu và các phần tử có thể âm hay không.

Một tổng bằng 0 không tự là đoạn rỗng. Một giá trị 0 khởi tạo cho đáp án lớn nhất có thể vô tình cho phép không chọn gì. Một ranh giới bằng n có thể hợp lệ để biểu diễn đoạn nửa mở nhưng không phải phần tử được đọc của mảng dài n.

Bài học nối ba phần: **biểu diễn đoạn, ý nghĩa của trường hợp rỗng và các tính chất thay đổi khi xuất hiện số âm**. Ví dụ C++17 cuối bài tìm đoạn không rỗng có tổng lớn nhất, trả cả chỉ số và tuân theo quy tắc hòa, để kiểm tra toàn bộ các quyết định ấy trong một lời giải.

## 1. Chọn một quy ước đoạn và viết rõ miền của nó

### 1.1. Đoạn đóng theo chỉ số từ 1

Với mảng có n phần tử đánh số 1..n, đoạn đóng `[l,r]` gồm các vị trí:

```text
l,l+1,...,r.
```

Đoạn không rỗng hợp lệ cần:

```text
1≤l≤r≤n.
```

Độ dài bằng r−l+1. Hai đầu đều được tính. Công thức quen thuộc cho tổng tiền tố dạng 1-based là:

```text
P[0]=0
sum(l,r)=P[r]−P[l−1].
```

Không dùng l=0 trong công thức ấy rồi đọc P[−1]. Nếu đề có một quy tắc riêng biểu diễn không có đáp án bằng `0 0`, đó là một giá trị đánh dấu, không phải đoạn thật trong dãy 1..n.

### 1.2. Đoạn nửa mở theo chỉ số từ 0

Một đoạn nửa mở `[left,right)` gồm các vị trí:

```text
left,left+1,...,right−1.
```

Với dãy n phần tử, nó hợp lệ khi:

```text
0≤left≤right≤n.
```

Độ dài bằng right−left. Nó rỗng khi left=right và không rỗng khi left<right.

right=n là một ranh giới hợp lệ: đoạn có thể kết thúc ngay sau phần tử n−1. Điều đó không cho phép đọc a[n]. Khi duyệt phần tử, dùng điều kiện index<right.

| Dãy dài 5 | Các chỉ số chứa trong đoạn | Độ dài |
|---|---|---:|
| `[0,5)` | 0,1,2,3,4 | 5 |
| `[2,3)` | 2 | 1 |
| `[2,2)` | Không có | 0 |
| `[5,5)` | Không có, ranh giới ở cuối | 0 |

Hai dạng rỗng ở vị trí khác nhau có thể mang cùng tổng nhưng là hai ranh giới khác nhau. Bài cần đếm hay chọn một đoạn rỗng phải quy định nó được nhận diện theo cách nào.

### 1.3. Chuyển đổi mà không trộn công thức

Đoạn đóng 1-based `[l,r]` tương ứng đoạn nửa mở 0-based:

```text
[left,right) = [l−1,r).
```

Ngược lại, một đoạn nửa mở **không rỗng** `[left,right)` in thành hai đầu 1-based là:

```text
l=left+1
r=right.
```

Công thức r=right đúng vì right là ranh giới sau phần tử cuối trong chỉ số từ 0. Nếu right đang là chỉ số cuối được tính cả, cách chuyển lại khác.

Với đoạn rỗng, không dùng phép chuyển rồi tự coi `left+1,right` là một đoạn đóng hợp lệ. Đầu ra rỗng hoặc không có phải theo hợp đồng riêng.

## 2. Đoạn rỗng, tổng bằng 0 và không có đáp án

### 2.1. Ba trạng thái khác nhau

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Đoạn rỗng | `[2,2)` | Không chứa phần tử nào |
| Đoạn không rỗng tổng 0 | Các giá trị `[3,−3]` | Có phần tử thật, tổng triệt tiêu |
| Không có đoạn thỏa yêu cầu | Dãy `[2]`, hỏi đoạn tổng 5 | Miền nghiệm của điều kiện đang hỏi rỗng |

Một chương trình có thể cần biểu diễn cả ba. Không dùng một số 0 làm tất cả các ý nghĩa nếu điều đó gây mơ hồ cho thuật toán hoặc đầu ra.

Ví dụ, bài tìm đoạn tổng K có thể có K=0 và chỉ cho đoạn không rỗng. Không được báo tìm thấy chỉ vì tiền tố rỗng có tổng 0; cũng không được loại mọi đoạn tổng 0 vì cho rằng chúng đều rỗng.

### 2.2. Tổng rỗng có giá trị trung hòa nhưng không tự là ứng viên

Về phép cộng, tổng của không phần tử được quy ước bằng 0. Điều này giúp công thức tiền tố có P[0]=0 và giúp cộng dồn thuận tiện.

Nhưng bài tối ưu có cho phép đoạn rỗng hay không là một điều kiện riêng. Dùng 0 như giá trị trung hòa trong tính toán không có nghĩa được dùng nó như một đáp án hợp lệ.

Với dãy `[-8,−2,−5]`:

- Nếu chỉ xét đoạn không rỗng, tổng lớn nhất là −2.
- Nếu cho phép chọn rỗng, giá trị lớn nhất có thể là 0 nhờ không chọn phần tử nào.

Cả hai kết luận đều có cơ sở cho hai mô hình khác nhau. Cài đặt phải giải đúng mô hình mà đề nêu.

### 2.3. Min, max không có cùng quy ước với tổng

Tổng rỗng có giá trị 0 phù hợp cho phép cộng. “Phần tử nhỏ nhất của một đoạn rỗng” không tự có một giá trị phần tử thật.

Một cấu trúc có thể dùng +INF làm giá trị trung hòa cho min hoặc −INF cho max trong quá trình gộp, nhưng đó là một biểu diễn thuật toán cần được thiết kế theo miền kiểu và các phép toán tiếp theo.

Không cộng chi phí vào một giá trị INF như thể nó là một trạng thái đạt được. Cần phân biệt trạng thái không tồn tại, giá trị trung hòa để gộp và đáp án thật của bài.

Nếu giá trị hợp lệ có thể âm, −1 cũng không phải lúc nào là dấu hiệu không có. Có thể dùng một cờ riêng, một kiểu kết quả có trạng thái hoặc một giá trị ngoài miền đã được chứng minh.

## 3. Tổng tiền tố: giữ đúng ranh giới kể cả đoạn rỗng

### 3.1. Một định nghĩa thống nhất cho chỉ số từ 0

Đặt:

```text
P[0]=0
P[j]=a[0]+...+a[j−1], với 1≤j≤n.
```

P có n+1 phần tử. Tổng đoạn nửa mở `[left,right)` là:

```text
P[right]−P[left].
```

Công thức đúng cả khi left=right: hiệu bằng 0, không cần đọc một phần tử a nào của đoạn.

Nó cũng đúng khi right=n vì P[n] thật sự được cấp phát, trong khi a[n] không tồn tại. Đây là hai cấu trúc có kích thước khác nhau.

### 3.2. Một ví dụ có số âm

Với a=`[4,−7,3]`:

```text
P=[0,4,−3,0].
```

| Đoạn nửa mở | Các giá trị | Tổng theo tiền tố |
|---|---|---:|
| `[0,1)` | 4 | P[1]−P[0]=4 |
| `[1,3)` | −7,3 | P[3]−P[1]=−4 |
| `[0,3)` | 4,−7,3 | P[3]−P[0]=0 |
| `[2,2)` | Rỗng | P[2]−P[2]=0 |

Hai dòng cuối có cùng tổng nhưng không cùng độ dài hoặc đối tượng. Nếu đề cấm rỗng, phải áp điều kiện left<right khi liệt kê hoặc đếm, không sửa công thức tổng.

### 3.3. Cặp tiền tố cần thứ tự

Một đoạn không rỗng tương ứng hai chỉ số tiền tố left<right. Khi đếm đoạn bằng tra cứu tiền tố, tra trong các tiền tố trước rồi mới thêm tiền tố hiện tại để không tự ghép cùng chỉ số.

P[0] vẫn cần cho các đoạn bắt đầu ở phần tử đầu. Bỏ nó không phải cách loại đoạn rỗng; nó làm thiếu một nhóm đáp án hợp lệ.

Số âm có thể khiến nhiều tiền tố không còn tăng. Tổng đúng từ công thức vẫn giữ, nhưng một thuật toán tìm kiếm dựa trên thứ tự của P cần giả thiết khác hoặc cấu trúc khác.

## 4. Số âm làm thay đổi những tính chất nào?

### 4.1. Không phá công thức cộng và trừ tiền tố

Hiệu hai tiền tố vẫn triệt tiêu các phần tử bên ngoài đoạn. Không có bước nào yêu cầu a[i] dương hoặc không âm để công thức sum=P[right]−P[left] đúng.

Mảng hiệu cộng đoạn cũng có thể nhận giá trị âm nếu cận số học được bảo đảm. Đừng gán mọi lỗi gặp với số âm cho việc không thể dùng tổng tiền tố.

Cần phân biệt một công thức đại số vẫn đúng với một tính chất đơn điệu được thuật toán khác khai thác.

### 4.2. Phá tính đơn điệu của tổng khi mở rộng hoặc thu hẹp

Nếu các phần tử không âm, mở rộng đầu phải không làm tổng giảm; bỏ đầu trái không làm tổng tăng. Nhiều cửa sổ trượt dựa vào hai điều này.

Khi có số âm:

- Thêm một phần tử âm có thể giảm tổng.
- Bỏ một phần tử âm có thể tăng tổng.
- Một cửa sổ hiện chưa đủ ngưỡng có thể trở nên đủ bằng cách bỏ bớt bên trái.

Ví dụ, với `[−2,3]`, ngưỡng 3, tổng cả hai phần tử là 1. Một quy tắc chỉ thu hẹp khi tổng hiện tại đã đủ sẽ không thử bỏ −2 ở thời điểm ấy, dù đoạn `[3]` là một đáp án dài 1.

Ca này bác bỏ quy tắc cửa sổ cụ thể trên miền có số âm, không bác bỏ mọi thuật toán dùng hai đầu mút trong mọi bài.

### 4.3. Làm khởi tạo tối ưu bằng 0 trở nên nguy hiểm

Nếu cần tổng lớn nhất của một đoạn không rỗng, khởi tạo best=0 có thể tạo một giá trị không ứng với đoạn hợp lệ khi mọi phần tử âm.

Tương tự, tìm giá trị lớn nhất của một dãy không rỗng không nên mặc định giá trị ban đầu là 0 khi dãy có thể toàn âm. Dùng phần tử thật hoặc một trạng thái chưa có đáp án có ý nghĩa rõ.

Nếu đề cho phép rỗng, 0 có thể là ứng viên hợp lệ, nhưng còn phải quyết định cách biểu diễn và xử lý hòa với các đoạn tổng 0 thật. Không sao chép bản “không rỗng” sang bản “có thể rỗng” hoặc ngược lại mà bỏ qua đầu ra.

## 5. Kiểu số và trị tuyệt đối tại biên

### 5.1. Tính cận của tổng, không chỉ phần tử

Nếu `n≤200000` và `|a[i]|≤10⁹`, tổng mọi đoạn có độ lớn không vượt `2×10¹⁴`. Long long phù hợp trên môi trường thi có miền có dấu 64 bit thông dụng.

Prefix và mọi biến cộng dồn phải dùng kiểu đủ rộng ngay khi thực hiện phép toán. Một answer long long không cứu bảng int đã cộng sai từ trước.

Trong C++, tràn số nguyên có dấu là hành vi không xác định; không dự đoán nó chắc chắn quay thành một số âm cụ thể rồi dùng abs để “sửa”.

### 5.2. Độ lớn của hiệu có thể cần cận riêng

Khi trừ hai tọa độ hoặc hai đại lượng không có quan hệ đoạn như tiền tố, hiệu có thể lớn hơn từng toán hạng. Phải tính cận theo ý nghĩa biểu thức.

Với tổng đoạn từ hai tiền tố, có thể dùng cận trực tiếp từ số phần tử của đoạn. Điều đó mạnh hơn một phép ước lượng tùy ý, nhưng vẫn phải đúng với dữ liệu đang xử lý.

Nếu muốn lấy trị tuyệt đối, phép trừ phải an toàn trước khi gọi abs. Ngoài ra, trị tuyệt đối của giá trị nhỏ nhất trong một kiểu có dấu có thể không biểu diễn được ở cùng kiểu. Đừng coi abs là thao tác luôn hợp lệ với mọi số nguyên máy.

### 5.3. Chỉ số âm không phải dữ liệu âm

Giá trị a[i] âm là hợp lệ nếu đề cho phép. Chỉ số i âm lại có thể nằm ngoài mảng. Không trộn hai miền chỉ vì cả hai cùng lưu bằng kiểu có dấu.

Trong Python, một số chỉ số âm truy cập từ cuối, nên một lỗi l−1 khi l=0 có thể trả dữ liệu thật nhưng sai ý nghĩa. Trong C++, truy cập ngoài mảng không có cùng ngữ nghĩa đó. Cả hai vẫn cần kiểm tra quy ước và miền trước khi đọc.

## 6. Ví dụ chính: tổng đoạn không rỗng lớn nhất và hai đầu mút

### 6.1. Đề bài minh họa

Cho dãy n số nguyên. Tìm đoạn liên tiếp không rỗng có tổng lớn nhất. Nếu nhiều đoạn cùng tổng:

1. Chọn chỉ số đầu nhỏ nhất.
2. Nếu vẫn hòa, chọn chỉ số cuối nhỏ nhất.

In tổng và hai chỉ số đầu, cuối theo cách đánh số từ 1, tính cả hai đầu.

Dữ kiện:

```text
1≤n≤200000
−10⁹≤a[i]≤10⁹
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n và n số. Đầu ra là `sum l r` trên một dòng. Vì n≥1, luôn có ít nhất một đoạn không rỗng; không có đầu ra “không tồn tại” cho phiên bản này.

Ví dụ:

```text
Input
7
-3 4 -1 2 -5 4 -1

Output
5 2 4
```

Đoạn từ vị trí 2 tới 4 gồm `4,−1,2`, tổng 5. Một ví dụ toàn âm độc lập:

```text
Input
3
-5 -2 -2

Output
-2 2 2
```

Hai phần tử −2 cùng cho tổng tối ưu, nên quy tắc đầu nhỏ nhất chọn vị trí 2. Không được in tổng 0 của một đoạn rỗng ngoài miền nghiệm.

### 6.2. Quy ước nội bộ

Trong chương trình:

```text
Mảng a đánh số 0..n−1.
Đoạn kết quả lưu bằng [left,right), 0≤left<right≤n.
```

Khi in:

```text
l=left+1
r=right.
```

Độ dài đoạn có thể kiểm tra bằng right−left. right là ranh giới sau phần tử cuối, không dùng để đọc a[right] như thành viên đoạn.

### 6.3. Trạng thái kết thúc tại vị trí hiện tại

Duyệt từng vị trí index. Giữ currentSum là tổng lớn nhất của một đoạn không rỗng kết thúc tại index, và currentLeft là đầu nhỏ nhất trong các đoạn cùng đạt tổng đó.

Với phần tử mới x, mọi đoạn kết thúc tại nó có hai dạng:

- Bắt đầu mới tại index, tổng x.
- Nối từ một đoạn không rỗng kết thúc ở vị trí trước, tổng currentSum+x.

Nếu x lớn hơn tổng nối, bắt đầu mới. Nếu nhỏ hơn, nối tiếp. Nếu bằng nhau, nối tiếp giữ đầu trái sớm hơn, phù hợp ưu tiên l nhỏ nhất.

Giữ riêng đoạn tốt nhất toàn cục theo bộ tiêu chí tổng lớn nhất, left nhỏ nhất, right nhỏ nhất. Đừng chỉ cập nhật khi tổng lớn hơn nếu lời giải còn cần một quy tắc hòa khác.

## 7. Cài đặt C++17 hoàn chỉnh

```cpp
#include <iostream>
#include <vector>
using namespace std;

struct Segment {
    long long sum;
    int left;
    int right;  // Nửa mở: phần tử cuối là right-1.
};

bool better(const Segment& candidate, const Segment& current) {
    if (candidate.sum != current.sum) {
        return candidate.sum > current.sum;
    }
    if (candidate.left != current.left) {
        return candidate.left < current.left;
    }
    return candidate.right < current.right;
}

Segment bestNonemptySegment(const vector<long long>& values) {
    // Tiền điều kiện: values không rỗng, kích thước vừa int.
    const int n = static_cast<int>(values.size());
    long long currentSum = values[0];
    int currentLeft = 0;
    Segment best{values[0], 0, 1};

    for (int index = 1; index < n; ++index) {
        long long extended = currentSum + values[index];
        if (values[index] > extended) {
            currentSum = values[index];
            currentLeft = index;
        } else {
            currentSum = extended;
        }

        Segment candidate{currentSum, currentLeft, index + 1};
        if (better(candidate, best)) {
            best = candidate;
        }
    }
    return best;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    Segment answer = bestNonemptySegment(values);
    cout << answer.sum << ' ' << answer.left + 1
         << ' ' << answer.right << '\n';
    return 0;
}
```

Hàm có tiền điều kiện không rỗng vì đọc values[0]. Đề bảo đảm n≥1 nên lời gọi hợp lệ. Nếu muốn tái dùng với dữ liệu rỗng, phải chọn một hợp đồng kết quả khác trước, không chỉ thêm một return Segment{0,0,0} rồi coi nó là đoạn không rỗng.

Các biến tổng và phần tử dùng long long; chỉ số có cận nhỏ nên int phù hợp trên môi trường int 32 bit thông dụng. extended là tổng của một đoạn thật có không quá n phần tử, nên cận `2×10¹⁴` áp dụng cho chính phép cộng trung gian.

## 8. Chứng minh cả giá trị lẫn quy tắc hòa

### 8.1. Khởi tạo từ một đoạn thật

Tại vị trí 0, chỉ có một đoạn không rỗng kết thúc ở đó: `[0,1)`. currentSum, currentLeft và best đều được đặt theo đoạn ấy.

Do đó, ngay khi chỉ có một phần tử âm, kết quả vẫn là chính phần tử ấy. Không cần một nhánh chữa riêng “nếu tất cả âm” để khôi phục đối tượng hợp lệ đã mất.

### 8.2. Công thức chuyển xét đầy đủ các khả năng

Mọi đoạn kết thúc ở index hoặc chỉ gồm phần tử index, hoặc là một đoạn kết thúc ở index−1 nối thêm giá trị hiện tại.

Trong nhóm nối, cộng cùng một số giữ quan hệ tổng giữa các tiền đoạn. Vì vậy dùng tổng lớn nhất kết thúc ở index−1 cho tổng nối lớn nhất. Nếu nhiều tiền đoạn cùng tổng, đầu nhỏ nhất vẫn cho đầu nhỏ nhất sau khi nối.

So sánh với đoạn bắt đầu mới cho tổng tối ưu kết thúc ở index. Nếu hai lựa chọn bằng tổng, đoạn nối có đầu trước index, nên chọn nối đúng quy tắc ưu tiên đầu nhỏ nhất.

### 8.3. Tổng hợp qua mọi đầu phải

Mỗi đoạn không rỗng có một đầu phải. Sau khi xét index, candidate là đoạn tốt nhất kết thúc ở đó theo tiêu chí tổng và đầu trái. Hàm better so nó với best trên các đầu phải đã xét.

Nếu tổng và left bằng nhau, right nhỏ hơn được giữ. Một đoạn ngắn hơn về đầu phải ở cùng left vì vậy không bị thay bằng đoạn nối thêm các số có tổng 0 khi đề yêu cầu r nhỏ nhất.

Ví dụ `[1,−1,1]` có tổng tối ưu 1 cho các đoạn 1..1 và 1..3. Cùng đầu trái 1, phải chọn r=1. Cập nhật best chỉ theo “gặp tổng bằng thì lấy mới” sẽ vi phạm yêu cầu.

### 8.4. Tài nguyên và phạm vi

Mỗi phần tử xử lý số thao tác hằng, nên thời gian O(n). Dữ liệu đầu vào được lưu O(n); thuật toán ngoài dãy dùng O(1) trạng thái. Có thể thiết kế đọc tuần tự để giảm vùng lưu nếu không cần truy cập lại, nhưng vẫn phải giữ đủ thông tin để in chỉ số.

Mã và các đáp án trong bài là hướng dẫn cùng tự đối chiếu bằng lập luận; chưa có tuyên bố đã chạy, đo hiệu năng hoặc nhận verdict trên hệ thống chấm.

## 9. Nếu bài cho phép đoạn rỗng thì phải đổi điều gì?

### 9.1. Miền nghiệm đã đổi

Khi cho phép rỗng, giá trị tối ưu ít nhất là 0. Trên dãy toàn âm, chọn rỗng có thể là đúng. Nhưng còn phải biết đầu ra biểu diễn nó thế nào.

Đề có thể quy định in `0 0`, chỉ in tổng 0 hoặc có một vị trí chèn biểu diễn đoạn `[p,p)`. Các cách ấy không tự tương đương về định dạng.

Nếu bài còn đếm số đoạn, phải biết các vị trí rỗng khác nhau có được xem là các cấu hình khác nhau không. Không tự cộng một trường hợp rỗng vào mọi công thức mà chưa có định nghĩa.

### 9.2. Tổng 0 tạo hòa giữa rỗng và không rỗng

Dãy `[0,0]` có nhiều đoạn không rỗng tổng 0, đồng thời đoạn rỗng cũng tổng 0 nếu được phép. Câu “cho phép rỗng” chưa tự chọn loại nào khi cần in một phương án.

Cần một quy tắc hòa hoặc quyền in tùy ý đúng như đề. Nếu phải ưu tiên không rỗng hoặc vị trí cụ thể, đưa điều đó vào so sánh kết quả.

Trong bản không rỗng ở trên, `[0,0]` phải trả `0 1 1`: đầu nhỏ nhất là 1, rồi cuối nhỏ nhất là 1. Không có cặp 0,0 trong đầu ra của hợp đồng ấy.

### 9.3. Một cờ có thể rõ hơn một giá trị số giả định

Trong các bài chọn cấu hình mà có thể không có nghiệm, dùng hasAnswer để phân biệt trạng thái trước khi thấy cấu hình với một tổng thật âm hoặc bằng 0.

Nếu một đoạn thật luôn tồn tại do n≥1 như ví dụ, khởi tạo bằng phần tử đầu là đủ và không cần cờ thêm. Chọn biểu diễn theo bảo đảm, không thêm hoặc bỏ một trạng thái chỉ vì template quen dùng.

## 10. Kiểm thử từng loại biên và dữ liệu âm

### 10.1. Các ca độc lập cho bài chính

| Dãy | Output `sum l r` | Điều được kiểm tra |
|---|---|---|
| `[-6]` | `-6 1 1` | Một phần tử âm, không rỗng |
| `[-5,−2,−2]` | `-2 2 2` | Toàn âm và hòa đầu trái |
| `[0,0]` | `0 1 1` | Tổng 0 thật, hòa đầu phải |
| `[0,1]` | `1 1 2` | Khi tổng nối bằng bắt đầu mới, giữ đầu sớm |
| `[1,−1,1]` | `1 1 1` | Cùng tổng và đầu, chọn cuối nhỏ nhất |
| `[1,2,3]` | `6 1 3` | Đáp án phủ toàn dãy |
| `[−10,5]` | `5 2 2` | Bắt đầu mới ở cuối |
| `[4,−1,2,−7,3]` | `5 1 3` | Đoạn tối ưu ở đầu và số âm ở giữa |
| `[1000000000,1000000000,1000000000]` | `3000000000 1 3` | Tổng vượt miền 32 bit |

Nếu chỉ kiểm tra tổng mà không kiểm tra hai chỉ số, có thể bỏ lọt các lỗi hòa và chuyển quy ước. Nếu chỉ kiểm tra đầu mút hợp lệ, có thể chấp nhận một đoạn có tổng không tối ưu.

### 10.2. Đối chứng bằng liệt kê đoạn không rỗng

Với n nhỏ, duyệt mọi left từ 0 tới n−1 và mọi right từ left+1 tới n, tính tổng `[left,right)`. Dùng chính định nghĩa của quy tắc hòa để so ứng viên.

Một bản Python:

```python
def direct_best(values):
    # values không rỗng.
    best = None
    for left in range(len(values)):
        total = 0
        for last in range(left, len(values)):
            total += values[last]
            candidate = (total, left, last + 1)
            if (best is None or candidate[0] > best[0] or
                (candidate[0] == best[0] and
                 candidate[1:] < best[1:])):
                best = candidate
    return best
```

Tuple kết quả dùng sum và hai ranh giới nửa mở từ 0, giống nội bộ bản C++. So sánh phần `(left,right)` theo thứ tự từ điển phù hợp đúng hai tiêu chí đầu nhỏ rồi cuối nhỏ.

Thời gian O(n²), bộ nhớ phụ O(1) ngoài dữ liệu. Chỉ dùng trên miền nhỏ để đối chiếu, không dùng nó ở n tối đa rồi gán thời gian ấy cho bản nhanh.

### 10.3. Kiểm tra tính hợp lệ của đầu mút trước giá trị tối ưu

Với một output sum,l,r của bài chính:

1. Kiểm tra 1≤l≤r≤n.
2. Cộng trực tiếp các phần tử l..r trên ca nhỏ để xác nhận sum.
3. Đối chiếu sum tối ưu.
4. Kiểm tra quy tắc hòa.

Một đáp án in −2 với đầu mút rỗng vẫn sai dù −2 là giá trị tối ưu. Một cặp chỉ số đúng phạm vi nhưng không có tổng như công bố cũng không được chấp nhận.

## 11. Các điểm dễ sai khi cài đặt mảng và đoạn

| Lỗi | Hậu quả cần kiểm tra |
|---|---|
| Dùng r−l+1 cho đoạn nửa mở | Độ dài thừa một, đoạn rỗng thành dài 1 |
| Duyệt index≤right với đoạn nửa mở | Đọc thêm phần tử ngoài đoạn, có thể ra ngoài mảng |
| Đọc a[n] vì n là ranh giới cuối | Truy cập ngoài vector dài n |
| Trừ prefix[l−1] với l đã là chỉ số từ 0 | Đọc sai hoặc đọc trước đầu mảng |
| best=0 trong bài không rỗng toàn âm | Giữ một giá trị không có ứng viên hợp lệ |
| Dùng số âm dữ liệu làm dấu kết thúc đọc | Bỏ phần còn lại dù số âm hợp lệ |
| Dùng −1 làm chưa có trong bài có đáp án −1 | Nhầm trạng thái với giá trị thật |
| Bỏ P[0] để tránh rỗng | Thiếu đoạn bắt đầu ở đầu dãy |
| Áp cửa sổ không âm lên dãy có số âm | Mất tính đơn điệu cần cho việc dịch con trỏ |
| Chỉ sửa tổng, quên chỉ số khi hòa | Output không thỏa quy tắc lựa chọn |

Không phải mọi bài có số âm đều cần một thuật toán phức tạp. Ví dụ tổng đoạn vẫn có công thức O(1) từ tiền tố, và tổng đoạn lớn nhất không rỗng có lời giải O(n). Điều cần thay là giả thiết cụ thể mà thuật toán đang dùng.

## 12. Đọc phản hồi chấm để thu hẹp lỗi

Nếu Wrong Answer chỉ xuất hiện khi toàn âm, kiểm tra miền nghiệm rỗng và khởi tạo. Nếu tổng đúng nhưng đầu mút khác, xem quy tắc hòa và cách chuyển đoạn nửa mở sang đầu ra.

Nếu Runtime Error ở n=1 hoặc đoạn chạm cuối, lập bảng kích thước a, P và miền chỉ số được đọc. Một ranh giới hợp lệ của P không tự hợp lệ cho a.

Nếu TLE sau sửa để hỗ trợ số âm, xem có đang tính lại mọi tổng đoạn dù có thể dùng cập nhật trạng thái hoặc tiền tố. Nếu dùng một lời giải chậm đối chứng, không tính thời gian của nó như thời gian bản chính.

Nếu sai ở số lớn, kiểm tra phép cộng hoặc trừ đầu tiên vượt miền, không chỉ biến được in. Một phép abs hoặc ép kết quả cuối sang kiểu rộng không khôi phục được biểu thức đã sai trước đó.

Tạo ca nhỏ hợp lệ, ghi quy ước chỉ số và tìm bước đầu tiên vi phạm ý nghĩa trạng thái. Sửa ở đúng lớp, rồi chạy lại các ca liên quan đến âm, 0, đầu và cuối.

## 13. Bài tập tự đối chiếu

1. Đoạn nửa mở `[2,2)` dài bao nhiêu? Nó có đọc a[2] không?
2. Đoạn đóng 1-based `[2,4]` tương ứng ranh giới nửa mở 0-based nào?
3. Tại sao P[0]=0 không đồng nghĩa bài đã cho phép một đoạn rỗng làm đáp án?
4. Với dãy `[3,−3]`, một đoạn tổng 0 có bắt buộc là rỗng không?
5. Vì sao khởi tạo max tổng bằng 0 có thể sai với `[-8,−2,−5]`?
6. Trong bài chính, khi bắt đầu mới và nối tiếp có cùng tổng, vì sao phải nối tiếp?
7. Với `[1,−1,1]`, vì sao output cần là `1 1 1`, không phải `1 1 3`?
8. Nếu một hàm cam kết chỉ nhận dãy không rỗng, truyền dãy rỗng rồi thấy lỗi có bác bỏ đúng hợp đồng đó không?
9. Số âm làm công thức hiệu hai tiền tố sai hay làm một số giả thiết đơn điệu sai?

### Gợi ý đối chiếu

1. Dài 0 và không đọc phần tử nào nếu duyệt đúng điều kiện index<right.
2. `[1,4)`, gồm các chỉ số 1,2,3 trong mảng từ 0.
3. P[0] là công cụ biểu diễn tổng phần trước đoạn; miền ứng viên vẫn do điều kiện left<right hoặc l≤r của đề quyết định.
4. Không. Cả hai phần tử tạo một đoạn không rỗng tổng 0.
5. 0 không phải tổng của một đoạn không rỗng ở dãy đó, còn đáp án thật là −2.
6. Đoạn nối có đầu trái sớm hơn, đúng ưu tiên l nhỏ nhất. Nếu đề có quy tắc hòa khác, quyết định có thể cần đổi.
7. Hai đoạn cùng tổng và cùng đầu 1; quy tắc tiếp theo yêu cầu chỉ số cuối nhỏ nhất.
8. Không. Đầu vào ngoài tiền điều kiện chỉ cho thấy cần một thiết kế khác nếu muốn mở rộng miền.
9. Công thức vẫn đúng; tính tăng của tổng khi mở rộng và thứ tự tăng của tiền tố không còn được bảo đảm.

Hãy giữ rõ đối tượng đoạn ở từng lớp: phần tử được chứa, ranh giới biểu diễn, giá trị tính toán và đầu ra. Từ đó, xác định rỗng có thuộc miền nghiệm không và số âm làm thay đổi giả thiết nào. Một quy ước nhất quán cùng các ca biên có mục đích sẽ giúp thuật toán đúng được chuyển thành chương trình đúng.