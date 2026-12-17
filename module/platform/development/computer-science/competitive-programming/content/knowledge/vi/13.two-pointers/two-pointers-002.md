# Duyệt hai đầu trên dãy đã sắp xếp

Trên một dãy đã có thứ tự, hai con trỏ có thể bắt đầu ở hai đầu rồi di chuyển vào trong. Mỗi bước không chỉ thử một cặp; nó dùng quan hệ thứ tự để chứng minh rằng **một nhóm cặp còn lại không thể đáp ứng yêu cầu**, từ đó bỏ cả nhóm chỉ bằng một lần dịch con trỏ.

Bài toán điển hình là tìm hai phần tử khác vị trí có tổng đúng bằng một số đích. Nếu tổng nhỏ quá, tăng đầu trái; nếu lớn quá, giảm đầu phải. Nhưng quy tắc này chỉ đáng tin khi bạn giải thích được những cặp nào đã bị loại và tại sao chúng không thể là đáp án.

Bài học dùng C++17 để xây lời giải giữ chỉ số gốc, chứng minh tính đầy đủ và phân tích tổng số lần dịch. Phần mở rộng phân biệt tìm một cặp với đếm mọi cặp có phần tử trùng, đồng thời chỉ ra những điều kiện không được chuyển nguyên sang bài khác.

## 1. Hình dạng của hai con trỏ đối nhau

### 1.1. Trạng thái cơ bản

Cho dãy tăng không giảm b có n phần tử, dùng chỉ số từ 0:

```text
left=0
right=n−1.
```

Ở mỗi lượt xét cặp b[left], b[right], sau đó tăng left hoặc giảm right theo yêu cầu. Khi cần hai vị trí khác nhau, vòng lặp thường là:

```text
while left<right.
```

Khi left=right, chỉ còn một phần tử. Nó không được ghép với chính mình nếu bài yêu cầu hai vị trí khác nhau.

Mỗi con trỏ chỉ tiến theo một hướng, nên khoảng ứng viên nhỏ dần. Đây là hình dạng duyệt; tính đúng còn phụ thuộc điều kiện quyết định bỏ đầu nào.

### 1.2. Vì sao thứ tự là dữ kiện quan trọng?

Nếu b tăng không giảm và tổng b[left]+b[right] nhỏ hơn đích, b[right] là đối tác lớn nhất còn xét cho b[left]. Ghép b[left] với vị trí nào ở giữa cũng không làm tổng lớn hơn.

Không có thứ tự ấy, một phần tử ở giữa có thể lớn hơn cả phần tử đầu phải. Bỏ đầu trái có thể bỏ mất cặp đúng.

Dãy đã sắp không nhất thiết phải có mọi phần tử dương. Quan hệ so sánh tổng khi thay một toán hạng bằng giá trị lớn hơn vẫn đúng với số âm nếu số học được biểu diễn chính xác.

### 1.3. Hai con trỏ không đồng nghĩa một công thức dùng cho mọi điều kiện

Quy tắc tổng nhỏ thì tăng trái, tổng lớn thì giảm phải gắn với bài tổng của hai số và thứ tự tăng. Một điều kiện như tích, trị tuyệt đối hoặc biểu thức có nhiều nhánh cần được phân tích riêng.

Nếu dãy sắp giảm, quan hệ khi dịch các đầu cũng đổi. Đừng giữ hướng dịch chỉ vì tên biến vẫn là left và right.

Bắt đầu bằng một bất đẳng thức về các ứng viên bị loại. Nếu chưa viết được, cách dịch mới chỉ là giả thuyết cần tìm phản ví dụ hoặc chứng minh.

## 2. Bài toán chính: tìm một cặp có tổng đích

### 2.1. Đề bài đầy đủ

Cho n số nguyên a và một số nguyên S. Tìm hai chỉ số khác nhau i,j sao cho:

```text
a[i]+a[j]=S.
```

In i,j theo chỉ số đầu vào bắt đầu từ 1, với i<j. Nếu có nhiều cặp, được in một cặp bất kỳ. Nếu không có, in `IMPOSSIBLE`.

Dữ kiện minh họa:

```text
1≤n≤200000
−10⁹≤a[i]≤10⁹
−2×10⁹≤S≤2×10⁹
Có đúng một bộ dữ liệu.
```

Mỗi vị trí chỉ dùng một lần trong cặp. Hai phần tử bằng giá trị nhưng ở hai vị trí khác nhau vẫn được dùng cùng nhau.

Ca tự kiểm tra:

```text
Input
6 11
9 1 6 13 2 4
```

Một đầu ra hợp lệ là:

```text
1 5
```

Hai vị trí ấy chứa 9 và 2, tổng 11. Không yêu cầu cặp có đầu nhỏ nhất hay theo thứ tự từ điển ngoài điều kiện i<j.

### 2.2. Có được sắp xếp không?

Đề chỉ quan tâm chọn hai lần xuất hiện và tổng của chúng, không yêu cầu chúng liên tiếp. Đổi thứ tự để tìm theo giá trị không làm mất cặp tồn tại.

Tuy nhiên, đầu ra hỏi chỉ số ban đầu. Mỗi phần tử cần mang cả:

```text
giá trị
chỉ số gốc.
```

Sắp các bản ghi theo giá trị; khi tìm được cặp, lấy lại nhãn gốc. Không in left+1 và right+1 của dãy đã sắp như thể đó là các vị trí đầu vào.

Nếu bài hỏi một đoạn liên tiếp hoặc quan hệ theo thứ tự gốc, sắp xếp có thể đổi bài toán. Cần xác nhận phép biến đổi trước khi dùng cùng khung.

### 2.3. Phần tử trùng không bị gộp

Đầu vào `[5,5]`, S=10 có một cặp hợp lệ. Nếu đưa vào set rồi chỉ giữ một khóa 5, bạn có thể mất sự có mặt của hai vị trí riêng.

Trong bài chính, giữ mọi bản ghi, kể cả bằng giá trị. Sắp xếp có thể dùng chỉ số gốc làm tiêu chí phụ để thứ tự xác định rõ, nhưng thuật toán tồn tại chỉ cần tiêu chí chính tăng không giảm theo giá trị.

## 3. Thuật toán từng bước

Sau khi sắp:

```text
left=0, right=n−1
Khi left<right:
    total=b[left]+b[right]
    Nếu total=S:
        trả cặp chỉ số gốc
    Nếu total<S:
        left tăng 1
    Nếu total>S:
        right giảm 1
Nếu vòng lặp kết thúc:
    báo không có cặp.
```

Với ca đã cho, các bản ghi sau sắp là:

| Vị trí nội bộ | Giá trị | Chỉ số gốc |
|---:|---:|---:|
| 0 | 1 | 2 |
| 1 | 2 | 5 |
| 2 | 4 | 6 |
| 3 | 6 | 3 |
| 4 | 9 | 1 |
| 5 | 13 | 4 |

Truy vết:

| left | right | Cặp giá trị | Tổng | Quyết định |
|---:|---:|---|---:|---|
| 0 | 5 | 1 và 13 | 14 | Quá lớn, bỏ đầu phải |
| 0 | 4 | 1 và 9 | 10 | Quá nhỏ, bỏ đầu trái |
| 1 | 4 | 2 và 9 | 11 | Tìm thấy |

Cặp nhãn lấy được là 5 và 1; sắp hai nhãn để in 1 5 theo yêu cầu i<j. Việc sắp hai nhãn không đổi giá trị được chọn.

## 4. Chứng minh không bỏ mất một cặp

### 4.1. Bất biến về miền ứng viên

Ở đầu mỗi lượt, nếu còn một cặp hợp lệ chưa được loại bằng lập luận, có thể tìm nó với hai vị trí nằm trong đoạn chỉ số `[left,right]`.

Ban đầu đoạn chứa toàn bộ bản ghi nên bất biến đúng. Chỉ cần chứng minh mỗi lần bỏ một đầu không xóa bất kỳ cặp đáp án nào trong miền còn lại.

### 4.2. Tổng nhỏ hơn S: đầu trái không có đối tác phù hợp

Giả sử:

```text
b[left]+b[right]<S.
```

Với mọi j thỏa left<j≤right, do dãy tăng không giảm:

```text
b[j]≤b[right]
⇒ b[left]+b[j]≤b[left]+b[right]<S.
```

Vì vậy không cặp nào dùng vị trí left và một vị trí khác trong miền hiện tại đạt S. Các vị trí đã bỏ ngoài miền trước đó cũng đã được loại hợp lệ theo bất biến.

Có thể tăng left mà không mất đáp án. Đây không chỉ là mong muốn tăng tổng hiện tại; nó là bằng chứng cả nhóm cặp dùng đầu trái không thể đúng.

### 4.3. Tổng lớn hơn S: đầu phải không có đối tác phù hợp

Nếu:

```text
b[left]+b[right]>S,
```

thì với mọi i thỏa left≤i<right:

```text
b[i]≥b[left]
⇒ b[i]+b[right]≥b[left]+b[right]>S.
```

Không cặp nào dùng right trong miền còn lại đạt đích. Giảm right giữ nguyên khả năng tìm một cặp nếu nó tồn tại.

### 4.4. Tìm thấy và không tìm thấy

Khi tổng bằng S, hai vị trí khác nhau vì left<right, và mỗi bản ghi tương ứng một vị trí đầu vào riêng. Cặp được trả hợp lệ.

Nếu vòng lặp kết thúc với left≥right, miền còn lại có nhiều nhất một vị trí, không tạo được cặp hai vị trí khác nhau. Mọi vị trí bị bỏ trước đó đã được loại bằng hai lập luận trên, nên không có cặp đáp án bị bỏ sót.

Bất biến được giữ và mỗi lượt giảm right−left ít nhất 1, nên thuật toán kết thúc.

## 5. Cài đặt C++17 giữ nhãn gốc

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

struct Entry {
    long long value;
    int originalIndex;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;

    vector<Entry> values(n);
    for (int index = 0; index < n; ++index) {
        cin >> values[index].value;
        values[index].originalIndex = index + 1;
    }
    sort(values.begin(), values.end(), [](const Entry& a, const Entry& b) {
        if (a.value != b.value) {
            return a.value < b.value;
        }
        return a.originalIndex < b.originalIndex;
    });

    int left = 0;
    int right = n - 1;
    while (left < right) {
        long long total = values[left].value + values[right].value;
        if (total == target) {
            int firstIndex = values[left].originalIndex;
            int secondIndex = values[right].originalIndex;
            if (firstIndex > secondIndex) {
                swap(firstIndex, secondIndex);
            }
            cout << firstIndex << ' ' << secondIndex << '\n';
            return 0;
        }
        if (total < target) {
            ++left;
        } else {
            --right;
        }
    }

    cout << "IMPOSSIBLE\n";
    return 0;
}
```

### 5.1. Các chi tiết gắn với hợp đồng

Giá trị và target dùng long long, nên phép cộng được tính bằng kiểu rộng. Theo giới hạn, tổng hai phần tử nằm trong ±`2×10⁹`; cách dùng này còn tránh phụ thuộc vào việc thay đổi miền một chút vẫn vừa int.

Nếu một phiên bản cho mỗi giá trị gần hai đầu long long, phép cộng vẫn có thể tràn; cần tính cận lại. Trong C++, tràn số nguyên có dấu là hành vi không xác định, không tự quay theo một giá trị được phép dùng để so sánh.

right có kiểu có dấu và n≥1. Với n=1, left=right=0 nên vòng không chạy và trả IMPOSSIBLE, không lấy cùng một phần tử hai lần.

Comparator dùng `<`, không dùng `<=`; thứ tự phụ theo originalIndex chỉ làm thứ tự rõ ràng, không tạo một quy tắc tối ưu đầu mút không có trong đề.

### 5.2. Độ phức tạp

Sắp xếp O(n log n). Sau đó mỗi lượt tăng left hoặc giảm right; tổng số lần dịch không vượt n−1 trước khi gặp hoặc hết cặp. Phần quét là O(n), không phải O(n²).

Tổng thời gian O(n log n), bộ nhớ O(n) cho các bản ghi, cùng phần phụ của thuật toán sắp xếp. Bản ghi có thể có phần đệm theo môi trường; khi giới hạn chặt, tính byte theo kiểu thực tế thay vì chỉ cộng kích thước hai trường.

Mã và các đáp án trong bài là hướng dẫn cùng lập luận tự đối chiếu, chưa phải báo cáo đã biên dịch, benchmark hoặc nhận verdict của hệ thống chấm.

## 6. Số âm và phần tử bằng nhau có làm hỏng quy tắc dịch không?

### 6.1. Số âm vẫn giữ các bất đẳng thức cần thiết

Xét b=`[−7,−3,2,6]`, S=−1:

```text
−7+6=−1.
```

Thuật toán tìm được ngay. Nếu chưa đạt, tăng một toán hạng trong một tổng vẫn không làm tổng giảm, dù toán hạng ban đầu âm. Chứng minh loại đầu dựa trên thứ tự của b, không dựa vào tất cả số dương.

Điều này khác cửa sổ trượt tổng đoạn thường cần tính không âm để dịch một đầu mà không bỏ mất đoạn. Không lấy giả thiết của một kỹ thuật hai con trỏ áp chung cho mọi kỹ thuật hai con trỏ.

### 6.2. Hai số bằng nhau phải ở hai vị trí

Với `[5,5]`, S=10, left=0 và right=1 khác nhau nên hợp lệ. Với `[5]`, S=10, chỉ có một vị trí nên không vào vòng.

Nếu dùng điều kiện left≤right, một phần tử duy nhất có thể bị dùng hai lần khi 2×value=S. Ca một phần tử phân biệt rõ lỗi này.

Sự bằng nhau về giá trị không phải sự giống nhau về danh tính vị trí. Giữ các bản ghi giúp thể hiện cả hai yếu tố khi cần xuất chỉ số.

## 7. Nếu đổi từ tìm một cặp sang đếm mọi cặp

### 7.1. Không chỉ tăng đáp án rồi dịch cả hai đầu một bước

Với b=`[1,1,3,3]`, S=4, có bốn cặp: mỗi số 1 ở hai vị trí ghép với mỗi số 3 ở hai vị trí.

Nếu gặp tổng đúng, chỉ cộng 1 rồi tăng left và giảm right, bạn có thể chỉ đếm hai cặp. Thuật toán tìm tồn tại được dừng sớm; bài đếm phải tổng hợp mọi cặp và xử lý tần suất.

Đổi mục tiêu cần một lập luận đếm mới, không chỉ thêm biến answer vào bản tìm một cặp.

### 7.2. Hai giá trị đầu khác nhau

Khi b[left]+b[right]=S và hai giá trị khác nhau, gọi cLeft là số bản sao liên tiếp của giá trị đầu trái trong miền, cRight là số bản sao của giá trị đầu phải.

Mọi cách chọn một vị trí từ nhóm trái và một vị trí từ nhóm phải tạo tổng đúng. Có:

```text
cLeft×cRight
```

cặp. Sau khi cộng, bỏ cả hai nhóm vì không còn cặp dùng các giá trị ấy mà chưa được tính trong miền hiện tại.

### 7.3. Hai đầu bằng nhau

Nếu b[left]=b[right], mọi phần tử giữa chúng cũng bằng cùng giá trị vì đã sắp. Khi tổng hai đầu bằng S, mọi cặp vị trí khác nhau trong miền đều hợp lệ.

Gọi length=right−left+1, số cặp là:

```text
length(length−1)/2.
```

Cộng lượng ấy rồi kết thúc. Không nhân cùng một nhóm với chính nó thành length², vì cách đó tính cả tự ghép và hai chiều của mỗi cặp.

### 7.4. Hàm C++17 đếm trên dãy đã sắp

```cpp
long long countPairsSorted(const vector<long long>& values,
                           long long target) {
    // Tiền điều kiện: tăng không giảm, kích thước vừa int.
    // Giá trị và tổng được bảo đảm vừa long long theo bài đang dùng.
    int left = 0;
    int right = static_cast<int>(values.size()) - 1;
    long long answer = 0;

    while (left < right) {
        long long total = values[left] + values[right];
        if (total < target) {
            ++left;
        } else if (total > target) {
            --right;
        } else if (values[left] == values[right]) {
            long long length = right - left + 1;
            answer += length * (length - 1) / 2;
            break;
        } else {
            long long leftValue = values[left];
            long long rightValue = values[right];
            long long leftCount = 0;
            long long rightCount = 0;

            while (left <= right && values[left] == leftValue) {
                ++leftCount;
                ++left;
            }
            while (left <= right && values[right] == rightValue) {
                ++rightCount;
                --right;
            }
            answer += leftCount * rightCount;
        }
    }
    return answer;
}
```

Đoạn hàm dùng vector và các kiểu đã được include, khai báo theo chương trình C++17 phù hợp. Nó không tự sắp xếp và không tự đọc đầu vào; bên gọi phải bảo đảm tiền điều kiện.

Kiểm tra left≤right đứng trước truy cập trong hai vòng gom nhóm. Với hai giá trị đầu khác nhau, các nhóm không phải cùng một nhóm; các cặp đã cộng có hai vị trí khác nhau.

Mỗi phần tử chỉ bị các con trỏ đi qua số lần hằng nên phần quét vẫn O(n). Tại n=200000, đáp án tối đa `19 999 900 000`, cần kiểu đếm đủ rộng. length và các số đếm là long long trước phép nhân, không chỉ biến answer rộng ở cuối.

## 8. Một biến thể đếm theo bất đẳng thức

### 8.1. Đếm cặp có tổng không vượt S

Trên dãy tăng, với left<right:

- Nếu b[left]+b[right]≤S, mọi cặp `(left,j)` với left<j≤right đều hợp lệ. Có right−left cặp; cộng chúng rồi tăng left.
- Nếu tổng>S, mọi cặp `(i,right)` với left≤i<right đều quá lớn. Giảm right.

Ở nhánh đầu, bạn đang **đếm cả nhóm cặp hợp lệ** trước khi bỏ đầu trái. Ở nhánh thứ hai, bạn loại cả nhóm không hợp lệ. Hai nhánh đều có căn cứ từ thứ tự.

Không dùng nguyên logic này cho tổng đúng bằng S. Khi tổng nhỏ hơn S, các đối tác ở giữa cho tổng còn nhỏ hơn, không được cộng là đáp án bằng nhau.

### 8.2. Đếm mọi cặp trong một khoảng tổng

Có thể nghĩ tới lấy số cặp có tổng≤B trừ số cặp có tổng<A. Nếu dùng công thức theo A−1 cho số nguyên, phải kiểm tra A−1 biểu diễn được; cũng có thể thiết kế trực tiếp hàm đếm tổng<A.

Phải giữ cùng ngữ nghĩa cặp i<j và đủ miền cho phép cộng. Không để một biến thể nhận cặp trùng vị trí trong khi biến thể kia không nhận.

Đây là hướng mở rộng từ lập luận loại nhóm. Mỗi hàm đếm cần được chứng minh riêng và kiểm tra ca bằng ngưỡng, không chỉ lấy hiệu hai lời gọi trông tương tự.

## 9. Hai dãy khác nhau và các điều kiện khác

### 9.1. Một phần tử từ mỗi dãy

Nếu cần lấy một giá trị từ A, một từ B, có thể sắp cả hai rồi đặt một con trỏ ở đầu A và một ở cuối B. Quan hệ tổng nhỏ/lớn có thể cho cách loại tương ứng, nhưng miền dừng là hai chỉ số còn nằm trong hai dãy, không còn là left<right của cùng một dãy.

Hai vị trí ở hai dãy khác nhau không bị xem là dùng lại cùng phần tử chỉ vì số chỉ số bằng nhau. Điều kiện danh tính cần đến từ mô hình.

Với bài đếm, phần tử trùng ở từng dãy có thể tạo tích tần suất. Với bài chỉ tìm một cặp, có thể dừng khi gặp. Không chuyển điều kiện dừng của một dãy sang hai dãy mà không diễn giải.

### 9.2. Không mọi biểu thức đều đơn điệu theo cùng hướng

Nếu xét tích trên dãy có cả số âm, tăng một toán hạng khi toán hạng kia âm có thể làm tích giảm. Quy tắc tổng không tự áp dụng.

Nếu mục tiêu là khoảng cách gần một ngưỡng, có thể cần cập nhật đáp án trước khi dịch; nếu mục tiêu có nhiều tiêu chí, việc bỏ một đầu phải bảo toàn khả năng cải thiện mọi tiêu chí liên quan.

Hãy xác định tập cặp bị loại và viết bất đẳng thức cho chính biểu thức cần tối ưu. Một lần chạy đúng trên vài cặp dương không chứng minh hướng dịch cho miền có dấu hoặc quy tắc khác.

## 10. Kiểm thử theo quyết định của thuật toán

### 10.1. Ca độc lập cho bài tìm cặp

| Dãy | S | Kết luận | Điều cần kiểm tra |
|---|---:|---|---|
| `[5]` | 10 | Không có | Không ghép một vị trí với chính nó |
| `[5,5]` | 10 | Có, hai vị trí 1 và 2 | Giữ phần tử trùng |
| `[1,2]` | 4 | Không có | Đã xét hết miền hai phần tử |
| `[9,1,6,13,2,4]` | 11 | Có, chẳng hạn 1 và 5 | Cả hai hướng dịch, chỉ số gốc |
| `[−7,−3,2,6]` | −1 | Có, chẳng hạn 1 và 4 | Số âm vẫn hợp lệ |
| `[0,0,0]` | 0 | Có hai vị trí khác nhau | Giá trị bằng nhau và 0 |
| `[−1000000000,1000000000]` | 0 | Có | Biên số học |

Nếu bài cho phép bất kỳ cặp nào, đầu ra khác ví dụ tự kiểm tra vẫn có thể đúng. Một bộ xác minh cần kiểm tra hai chỉ số đúng miền, khác nhau, in theo thứ tự yêu cầu và tổng hai giá trị bằng S.

Không chỉ so nguyên văn với một cặp tham chiếu. Nhưng cũng không chấp nhận hai số có tổng S nếu chúng không chỉ tới đúng dữ liệu đầu vào.

### 10.2. Ca cho biến thể đếm

- `[1,1,3,3]`, S=4: bốn cặp.
- `[2,2,2]`, S=4: ba cặp.
- `[0,0,0,0]`, S=0: sáu cặp.
- `[-1,1,-1,1]`, S=0: bốn cặp.
- Mọi phần tử khác nhau và chỉ một cặp đúng: xác nhận không cộng dư theo nhóm.

Đối chiếu n nhỏ bằng hai vòng lặp i<j. Bản chậm xét trực tiếp định nghĩa, không cần sắp xếp hoặc dùng cùng cách gom nhóm. Nếu hai bên lệch, lưu đầu vào, số đếm và nhóm tại thời điểm đầu tiên khác nhau.

### 10.3. Dữ liệu lớn và tài nguyên

Dãy toàn bằng nhau kiểm tra nhánh gom một nhóm và cận số đếm. Dãy có nhiều giá trị phân biệt kiểm tra nhiều lần dịch. Thứ tự đầu vào tăng, giảm hoặc xáo trộn giúp xác nhận bước sắp xếp và nhãn gốc, nhưng không tự khẳng định một dạng luôn là chậm nhất của mọi phương pháp sắp.

Đánh giá thời gian tính cả sắp xếp. Đánh giá bộ nhớ tính mọi bản sao và bản ghi gốc được giữ. Tắt log từng bước khi đo bản chuẩn bị nộp.

## 11. Điều tra lỗi từ một phản hồi chấm

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| In cặp có tổng sai ở dữ liệu gốc | Đã in vị trí sau sắp thay nhãn ban đầu |
| Một phần tử duy nhất lại được nhận | Dùng left≤right hoặc không kiểm tra danh tính vị trí |
| Có số âm thì sai | Dùng một quy tắc không được chứng minh cho đúng biểu thức, hoặc kiểu số sai |
| Chỉ sai khi có phần tử trùng | Gộp dữ liệu bằng set hoặc dùng bản đếm không tính tần suất |
| Đếm ít hơn trên `[1,1,3,3]` | Chỉ tăng 1 khi gặp tổng đúng rồi dịch hai đầu |
| TLE dù có hai con trỏ | Đặt lại con trỏ, tính lại dữ liệu hoặc sắp xếp trong vòng lặp |
| Lỗi khi gom nhóm tới cuối | Truy cập trước khi kiểm tra left≤right |
| Sai ở số lớn | Tổng, tích số lượng hoặc kiểu của biểu thức trung gian không đủ |

Verdict không tự chứng minh một hàng cụ thể. Tạo ca hợp lệ nhỏ, xác định kết quả bằng định nghĩa rồi truy vết left, right, hai giá trị và quyết định.

Nếu sửa hướng dịch, phải giữ hoặc viết lại lập luận loại nhóm. Nếu sửa đếm phần tử trùng, cần kiểm tra cả nhóm hai đầu khác nhau và một nhóm duy nhất. Một cách sửa chỉ đúng ca vừa thấy chưa hoàn thành mục tiêu.

## 12. Bài tập tự đối chiếu

1. Khi b[left]+b[right]<S, vì sao không cần thử b[left] với mọi vị trí bên trong?
2. Với tổng>S, nhóm cặp nào được chứng minh không thể đạt S trước khi giảm right?
3. Vì sao điều kiện left<right cần thiết khi dùng hai phần tử của cùng một dãy?
4. Nếu in left+1 và right+1 sau sắp xếp, điều gì có thể sai khi đề hỏi chỉ số gốc?
5. Dữ liệu âm có làm chứng minh loại đầu cho tổng hai số mất hiệu lực không?
6. Tại sao `[1,1,3,3]`, S=4 có bốn cặp mà bản tìm tồn tại chỉ cần trả một cặp?
7. Nếu hai đầu cùng giá trị và tổng đúng, vì sao số cặp là length(length−1)/2?
8. Phần quét O(n) có làm tổng lời giải thành O(n) nếu vẫn phải sắp xếp dãy tùy ý ban đầu không?
9. Với hai dãy riêng, có thể dùng nguyên điều kiện left<right để quyết định còn cặp không?

### Gợi ý đối chiếu

1. Đầu phải là giá trị lớn nhất còn lại; mọi đối tác khác không lớn hơn nó nên tổng với đầu trái vẫn nhỏ hơn S.
2. Mọi cặp dùng right với một chỉ số từ left tới right−1 đều có tổng ít nhất bằng tổng hiện tại, nên còn lớn hơn S.
3. Để có hai vị trí khác nhau và dừng khi miền chỉ còn một phần tử.
4. Đó là vị trí trong dãy đã sắp, không còn tương ứng dữ liệu đầu vào. Cần giữ nhãn gốc.
5. Không với phép cộng và dãy tăng; quan hệ thay toán hạng theo thứ tự vẫn đúng. Phải kiểm tra số học không tràn.
6. Hai lần xuất hiện của 1 ghép hai lần xuất hiện của 3 thành bốn cặp. Mục tiêu tìm một cặp được dừng sớm, mục tiêu đếm không được bỏ các cặp còn lại.
7. Mọi phần tử trong miền bằng nhau; chọn hai vị trí khác nhau không phân biệt thứ tự tạo đúng C(length,2) cặp.
8. Không. Tổng vẫn O(n log n) theo bước sắp; phần quét tuyến tính là một giai đoạn.
9. Không. Mỗi con trỏ thuộc một miền riêng; điều kiện là còn vị trí hợp lệ ở cả hai dãy theo thiết kế.

Hai đầu di chuyển hiệu quả khi mỗi bước có thể bỏ hoặc đếm một nhóm cặp nhờ thứ tự. Hãy chứng minh nhóm ấy, giữ đúng danh tính các lần xuất hiện và xử lý phần tử trùng theo mục tiêu đầu ra. Khi đó số lần dịch nhỏ không chỉ là một quan sát, mà là kết quả của một lời giải đầy đủ và có cơ sở tài nguyên.