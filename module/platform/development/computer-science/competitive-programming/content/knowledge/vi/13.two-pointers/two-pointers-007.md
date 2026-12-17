# Phân tích khấu hao khi mỗi con trỏ chỉ di chuyển một chiều

Một thuật toán hai con trỏ thường có vòng lặp nằm trong vòng lặp. Tuy vậy, vòng trong không nhất thiết duyệt lại toàn bộ n phần tử ở mỗi lượt ngoài. Nếu các con trỏ chỉ tăng và không bị đặt lại, số lần dịch có thể bị chặn trên **toàn bộ lượt chạy**, tạo thời gian tuyến tính cho phần quét.

Phân tích khấu hao giải thích vì sao một lượt ngoài rất đắt vẫn có thể nằm trong một thuật toán nhanh. Công việc ở lượt đó đã dùng những lần dịch mà các lượt khác không còn lặp lại; không thể vừa tính nó là trường hợp xấu nhất độc lập cho mọi lượt ngoài vừa giữ nguyên giới hạn tiến một chiều.

Bài học dùng bài đếm đoạn có tổng không vượt ngân sách để thực hành phép đếm tổng, cách quy chi phí cho phần tử và hàm thế năng. Đồng thời, bạn sẽ phân biệt số lần dịch con trỏ với chi phí thao tác, tính đúng với thời gian, và một lượt quét với toàn chương trình.

## 1. Không suy độ phức tạp chỉ từ số vòng lặp

### 1.1. Hai dạng mã nhìn gần giống nhưng có chi phí khác

Dạng thứ nhất đặt lại đầu phải trong mỗi lượt:

```text
Với mỗi left:
    right=left
    Trong khi right<n và điều kiện:
        right tăng 1.
```

Nếu điều kiện cho phép duyệt tới cuối ở mọi lượt, số lần tăng là:

```text
n+(n−1)+...+1 = n(n+1)/2 = Θ(n²).
```

Dạng thứ hai giữ đầu phải giữa các lượt:

```text
right=0
Với mỗi left:
    Trong khi right<n và điều kiện:
        right tăng 1.
```

Nếu right không bao giờ giảm, không bị đặt lại và chỉ nằm trong 0..n, nó tăng nhiều nhất n lần trong toàn vòng ngoài.

Hai vòng lặp lồng nhau không tự chứng minh O(n²). Nhưng việc có một biến tên right ở ngoài cũng chưa đủ để chứng minh O(n): phải xem mọi nhánh có giữ tính một chiều và công việc mỗi lượt là gì.

### 1.2. Cận trên rộng không phải cận chặt

Nếu mỗi trong n lượt ngoài có nhiều nhất n lượt trong, viết O(n²) là một cận trên có thể đúng nhưng quá rộng cho dạng giữ con trỏ một chiều.

Muốn đánh giá lời giải trong giới hạn thời gian, cần cận phản ánh việc các lượt chia sẻ cùng một ngân sách dịch. Có thể chứng minh tổng n+n thay vì nhân n×n khi hai số lần tiến độc lập theo miền vị trí.

Phân tích khấu hao không làm thay đổi chương trình. Nó dùng đúng ràng buộc giữa các bước để mô tả chi phí đã thực hiện chính xác hơn.

## 2. Phân tích khấu hao không phải thời gian trung bình theo dữ liệu

### 2.1. Một bảo đảm cho cả chuỗi thao tác

Giả sử có n lần thêm và tối đa n lần bỏ, mỗi thao tác tốn công việc hằng. Tổng thời gian của chuỗi là O(n), dù có một lượt thêm kéo theo nhiều lần bỏ.

Đó là một bảo đảm trên toàn chuỗi hợp lệ của thuật toán. Nó không cần giả định dữ liệu ngẫu nhiên, các lượt ngoài có thời gian bằng nhau hoặc trường hợp xấu hiếm khi xảy ra.

Có thể nói chi phí khấu hao hằng cho mỗi lượt thêm khi toàn bộ công việc bỏ được quy về các lần thêm tương ứng. Một lượt riêng vẫn có thể tốn Θ(n).

### 2.2. Khác với kỳ vọng hoặc trung bình

| Khái niệm | Căn cứ |
|---|---|
| Xấu nhất của một lượt | Công việc lớn nhất có thể xảy ra trong đúng lượt đó |
| Tổng hoặc khấu hao của một chuỗi | Ràng buộc tổng số thao tác trên toàn chuỗi |
| Kỳ vọng | Một mô hình xác suất, chẳng hạn lựa chọn ngẫu nhiên hoặc phân bố được nêu |

Câu “thường mỗi lượt chỉ dịch vài lần” là một quan sát chưa đủ cho cận khấu hao. Câu “mỗi vị trí bị bỏ nhiều nhất một lần vì left không giảm” là một lập luận có thể dùng trên mọi dữ liệu trong miền đã chứng minh.

Một container có thao tác trung bình hằng lại là một giả thiết tài nguyên khác. Không gộp hai loại lập luận thành một câu “khấu hao O(1)” cho mọi phần việc.

## 3. Ví dụ xuyên suốt: đếm đoạn có tổng không vượt B

### 3.1. Đề bài đầy đủ

Cho n số nguyên không âm và ngân sách B không âm. Đếm số đoạn liên tiếp **không rỗng** có tổng không vượt B.

Dữ kiện minh họa:

```text
1≤n≤200000
0≤a[i]≤10⁹
0≤B≤10¹⁴
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, B rồi n phần tử. Đầu ra chỉ là số đoạn phù hợp. Các đoạn khác nhau theo cặp đầu mút, kể cả khi các giá trị giống nhau.

Ca tự kiểm tra:

```text
Input
5 4
1 2 1 3 0

Output
10
```

Dữ liệu không âm là giả thiết của thuật toán cửa sổ dùng dưới đây. Nó không phải điều kiện để tổng đoạn được định nghĩa, mà là điều kiện cho việc loại đầu trái và đếm các cửa sổ con.

### 3.2. Thuật toán

Dùng chỉ số từ 0. Tại đầu phải right:

1. Thêm a[right] vào tổng hiện tại.
2. Trong khi tổng>B, bỏ a[left] và tăng left.
3. Cộng `right−left+1` vào đáp án.

Sau bước thu hẹp, cửa sổ hiện tại là `[left,right]` nếu left≤right. Nếu phần tử mới quá lớn, có thể bỏ hết và left=right+1; khi đó độ dài bằng 0, không cộng một đoạn rỗng.

Vì B≥0, cửa sổ rỗng có tổng 0 không còn vi phạm. Vòng trong vì vậy không cần tiếp tục bỏ một phần tử ngoài cửa sổ trong thuật toán đúng với giả thiết đã nêu.

### 3.3. Đếm theo từng đầu phải trên mẫu

| right theo chỉ số từ 1 | Phần tử mới | left sau thu hẹp, từ 1 | Cửa sổ còn lại | Tổng | Số đoạn cộng thêm |
|---:|---:|---:|---|---:|---:|
| 1 | 1 | 1 | `1` | 1 | 1 |
| 2 | 2 | 1 | `1,2` | 3 | 2 |
| 3 | 1 | 1 | `1,2,1` | 4 | 3 |
| 4 | 3 | 3 | `1,3` | 4 | 2 |
| 5 | 0 | 3 | `1,3,0` | 4 | 2 |

Tổng là `1+2+3+2+2=10`. Tại đầu phải 4, vòng trong bỏ hai phần tử, còn các lượt khác của ví dụ không bỏ phần tử. Số lượt ngoài không cho biết trực tiếp mỗi lượt sẽ đắt bao nhiêu.

## 4. Chứng minh tính đúng trước khi phân tích chi phí

### 4.1. Tổng khớp cửa sổ

Ban đầu cửa sổ rỗng và tổng bằng 0. Mỗi lần thêm a[right] cộng đúng phần tử mới. Mỗi lần bỏ trừ đúng a[left] rồi tăng left, nên tổng tiếp tục bằng tổng các phần tử còn trong cửa sổ.

Khi while dừng, tổng≤B. Nếu left=right+1, tổng 0 mô tả cửa sổ rỗng đúng về trạng thái nội bộ.

### 4.2. Đầu trái đã bỏ không thể trở lại hợp lệ về sau

Một đầu trái bị bỏ vì đoạn từ nó tới đầu phải đang có tổng>B. Khi giữ cùng đầu trái và kéo đầu phải sang phải, thêm các số không âm không thể làm tổng giảm.

Do đó mọi đầu trái đã bỏ cũng không thể tạo một đoạn hợp lệ với các đầu phải tương lai. Thu hẹp là an toàn, không cần quay lại một vị trí trước đó.

Lập luận này đồng thời giải thích vì sao có thể duy trì left tăng mãi. Không phải ta chọn không quay lại chỉ để có độ phức tạp đẹp; tính chất bài toán cho phép bỏ vĩnh viễn vị trí ấy.

### 4.3. Vì sao cộng đúng độ dài cửa sổ?

Sau thu hẹp, cửa sổ `[left,right]` có tổng≤B. Mọi đoạn kết thúc tại right và bắt đầu ở vị trí từ left tới right là một đoạn con bỏ bớt phần đầu không âm, nên tổng không lớn hơn tổng cửa sổ.

Có đúng `right−left+1` đầu trái như vậy khi cửa sổ không rỗng. Mọi đầu trái trước left đã bị chứng minh vi phạm. Vì vậy đó là toàn bộ số đoạn hợp lệ kết thúc tại right.

Mỗi đoạn có một đầu phải duy nhất, nên cộng qua các lượt đếm đủ và không trùng. Khi cửa sổ rỗng, lượng cộng là 0, không tính thêm một cách chọn rỗng.

### 4.4. Tính đúng và thời gian là hai chứng minh riêng

Một thuật toán dịch con trỏ sai hướng vẫn có thể chạy O(n) và cho đáp án sai. Một thuật toán đúng có thể chạy O(n²) nếu đặt lại con trỏ hoặc tính lại tổng.

Cần cả lập luận loại đáp án và lập luận số thao tác. “Mỗi con trỏ tăng nhiều nhất n lần” chỉ nói về công việc dịch, chưa tự giải thích vì sao những đáp án bị bỏ không cần xét lại.

## 5. Đếm tổng số lần tăng thay vì nhân các vòng

### 5.1. Hai con trỏ có một miền hữu hạn

Trong một lần giải:

- right đi qua n vị trí đúng một lần.
- left khởi tạo bằng 0, chỉ tăng và không vượt n.
- Mỗi lượt while tăng left đúng 1.

Gọi R là tổng số lượt while. Ta có:

```text
R = left cuối cùng − left ban đầu ≤ n.
```

Không có một R riêng độc lập bằng n cho mỗi right. Tất cả lượt ngoài cùng sử dụng những lần tăng của một left duy nhất.

### 5.2. Tính cả những lần điều kiện while trả false

Một thiếu sót thường gặp là chỉ đếm thân while. Nếu vòng trong được gọi ở mỗi trong n lượt ngoài:

- Có R lần kiểm tra đúng dẫn vào thân.
- Có n lần kiểm tra sai để kết thúc while của mỗi lượt ngoài, với dạng vòng không có break trong mã minh họa.

Tổng số lần kiểm tra điều kiện là R+n≤2n. Cả những lượt không bỏ phần tử vẫn có một lần so sánh, nhưng tổng vẫn tuyến tính.

Điều kiện vòng for còn được kiểm tra n+1 lần, và mỗi lượt có công việc cộng phần tử, tính số đoạn. Tất cả đều O(n) dưới mô hình thao tác số nguyên có cận đủ nhỏ cho kiểu máy của bài.

### 5.3. Một biểu thức tổng chi phí

Có thể viết:

```text
T(n) ≤ c₁n       // đọc và thêm mỗi phần tử
     + c₂R       // bỏ phần tử, tăng left
     + c₃(n+R)   // kiểm tra while
     + c₄n+c₅.   // cập nhật kết quả, điều phối
```

Vì R≤n, có một hằng c sao cho T(n)≤cn+c₅. Phần quét là O(n), và do phải đọc đủ n phần tử trong lời giải này, tổng công việc có cận chặt tuyến tính theo mô hình ấy.

Các hằng không phải số giây. Chúng gom chi phí thao tác và triển khai; khi đối chiếu ngân sách thực tế vẫn cần xem ngôn ngữ, nhập xuất và môi trường.

## 6. Một lượt Θ(n) không làm toàn bộ thành Θ(n²)

### 6.1. Dồn nhiều lần bỏ vào cuối

Xét:

```text
B=5
a=[1,1,1,1,1,100].
```

Năm lượt đầu không bỏ gì. Ở lượt cuối:

```text
Tổng sau thêm =105
Bỏ lần lượt năm số 1: 104,103,102,101,100
Bỏ 100: tổng về 0.
```

Có sáu lượt while ở lần thêm cuối. Một lượt ngoài có thể làm công việc tuyến tính theo n.

Nhưng toàn chương trình chỉ bỏ đúng sáu phần tử, không có sáu lượt bỏ ở mỗi trong sáu bước. Những vị trí đã đi qua không thể lại bị bỏ khi left không lùi.

### 6.2. Suy luận sai bằng nhân các trường hợp xấu nhất

Câu “mỗi lượt ngoài có thể bỏ n phần tử, có n lượt ngoài, nên là n²” bỏ qua quan hệ phụ thuộc: muốn một lượt bỏ gần n phần tử, các lượt khác đã phải để lại chúng chưa bị bỏ.

Không thể đồng thời tạo n phần tử chưa bị bỏ cho mọi lượt khi chỉ có n phần tử được thêm trong toàn chương trình. Phân tích khấu hao sử dụng ràng buộc chung này.

Một hình dung đơn giản là mỗi vị trí có đúng một vé rời cửa sổ. Một lượt có thể dùng nhiều vé, nhưng cả chuỗi không có quá n vé.

### 6.3. Đầu ra của ca này không phải số lần dịch

Năm phần tử 1 đầu tạo 15 đoạn có tổng≤5; phần tử 100 không thể nằm trong đoạn hợp lệ vì các số khác không âm. Đáp án của bài đếm là 15, còn số lượt while là 6.

Thống kê thời gian, số lần dịch và đáp án là các đại lượng khác nhau. Không dùng một giá trị đáp án nhỏ để suy chương trình làm ít việc, hoặc đáp án gần n² để suy nó phải duyệt n² đối tượng trực tiếp.

Ví dụ dãy toàn 0 có `n(n+1)/2` đoạn hợp lệ nhưng thuật toán vẫn đếm bằng n lần cộng lượng, không liệt kê mọi đoạn.

## 7. Quy chi phí cho từng lần xuất hiện

### 7.1. Mỗi phần tử trả cho lần thêm và lần bỏ của nó

Một cách chứng minh khác:

- Khi right đi qua vị trí i, phần tử đó được thêm đúng một lần.
- Nếu left sau này đi qua i, phần tử ấy được bỏ đúng một lần.
- Không có bước nào đưa lại vị trí i vào cửa sổ sau khi đã bỏ.

Quy mỗi phép thêm và bỏ cho vị trí tương ứng. Mỗi vị trí chịu nhiều nhất hai đơn vị chi phí cho hai thao tác ấy, nên tổng không vượt 2n đơn vị.

Các phép kiểm tra kết thúc và cập nhật kết quả được quy thêm số lượng hằng cho mỗi lượt right. Tổng vẫn O(n).

### 7.2. Lần xuất hiện khác với giá trị phân biệt

Nếu dãy có nhiều số 1, mỗi vị trí vẫn có một lần thêm và một lần bỏ riêng. Không cần giá trị phải phân biệt để có cận tổng.

Một bảng tần suất có thể dùng chung khóa cho các vị trí bằng nhau, nhưng ngân sách dịch con trỏ dựa vào **vị trí**, không dựa vào số khóa. Đừng nhầm d là số giá trị phân biệt với n là số lần xuất hiện được xử lý.

### 7.3. Những thao tác không có người trả cần được tính riêng

Nếu mỗi lượt right còn duyệt toàn bộ cửa sổ để in, tính max hoặc tạo một bản sao, các công việc ấy không được chặn chỉ bằng hai lần chạm của phần tử trong logic thêm/bỏ.

Một phần tử có thể được đọc lại trong nhiều bản sao cửa sổ dù con trỏ không lùi. Phải chỉ ra mỗi thao tác thật sự đã được quy về số lần hữu hạn nào, không dùng một câu “mỗi phần tử vào ra một lần” để bao toàn bộ thân vòng có công việc khác.

## 8. Giải thích bằng hàm thế năng

### 8.1. Thế năng bằng số phần tử đang giữ

Để diễn đạt chính thức hơn, xét riêng chuỗi thao tác add và remove. Mỗi thao tác có chi phí thực 1 trong mô hình đơn giản. Đặt:

```text
Φ = số phần tử hiện có trong cửa sổ.
```

Φ không âm và khởi đầu bằng 0. Định nghĩa chi phí khấu hao của một thao tác:

```text
chi_phí_khấu_hao = chi_phí_thực + Φ_sau − Φ_trước.
```

### 8.2. Chi phí của hai thao tác

| Thao tác | Chi phí thực | Thay đổi Φ | Chi phí khấu hao |
|---|---:|---:|---:|
| Thêm một phần tử | 1 | +1 | 2 |
| Bỏ một phần tử đang có | 1 | −1 | 0 |

Có n lần thêm, nên tổng chi phí khấu hao không vượt 2n. Tổng các biến thiên thế năng triệt tiêu theo chuỗi:

```text
Tổng chi phí thực
= Tổng chi phí khấu hao − Φ_cuối + Φ_đầu
≤ 2n,
```

vì Φ_đầu=0 và Φ_cuối≥0.

Một lần bỏ không “miễn phí” trong thực tế. Nó được trả bởi phần thế năng đã tích khi thêm vị trí ấy. Bảng chỉ là cách chứng minh tổng, không phải một dự đoán rằng máy không mất thời gian cho remove.

### 8.3. Phần nào nằm ngoài phép tính này?

Phép thế năng trên đếm add/remove, chưa tính các phép kiểm tra false của while, việc đọc input hoặc cập nhật answer. Như phần đếm tổng đã chỉ ra, chúng thêm O(n), nên không đổi kết luận tuyến tính.

Nếu add hoặc remove là thao tác cây O(log n), không giữ bảng chi phí thực 1 rồi tuyên bố thời gian máy tuyến tính. Có thể trước hết chứng minh có O(n) lần thao tác cấu trúc, sau đó nhân chi phí phù hợp.

Không cần dùng hàm thế năng trong mọi lời giải ngắn. Với hai con trỏ, đếm tổng số lần tăng thường dễ đọc hơn. Hàm thế năng cho một cách nhìn bổ sung khi một chuỗi có nhiều lượt đắt rẻ xen kẽ.

## 9. Cài đặt C++17 của bài đếm đoạn

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long budget;
    cin >> n >> budget;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    int left = 0;
    long long windowSum = 0;
    long long answer = 0;

    for (int right = 0; right < n; ++right) {
        windowSum += values[right];
        while (windowSum > budget) {
            windowSum -= values[left];
            ++left;
        }
        answer += right - left + 1;
    }

    cout << answer << '\n';
    return 0;
}
```

### 9.1. Kiểu số từ ràng buộc

Tổng cửa sổ không vượt tổng toàn dãy, có cận `2×10¹⁴`. budget không vượt `10¹⁴`. Long long đủ trên môi trường thi có miền có dấu 64 bit thông dụng.

answer không vượt số đoạn không rỗng:

```text
n(n+1)/2 = 20 000 100 000 tại n=200000.
```

Vì vậy answer cũng cần kiểu rộng hơn int 32 bit. Lượng cộng mỗi lượt chỉ không vượt n, nhưng tổng các lượng có thể lớn hơn nhiều. Kiểu của lượng và kiểu của biến tích lũy cần được xét riêng.

Chỉ số left,right có cận nhỏ, dùng int trong môi trường int 32 bit thông dụng. left có thể bằng n sau khi bỏ phần tử cuối; nó là một ranh giới hợp lệ nhưng không được đọc values[n]. Vòng chỉ truy cập left khi tổng còn vi phạm, điều không thể xảy ra ở cửa sổ rỗng do budget≥0.

### 9.2. Tổng chi phí của bản cụ thể

Đọc dãy O(n), quét O(n), xuất một số. Tổng thời gian O(n), bộ nhớ O(n) cho dãy và O(1) trạng thái ngoài dãy.

Nếu muốn đọc từng giá trị rồi xử lý ngay, lúc bỏ đầu trái vẫn cần biết giá trị cũ. Phải có cách lưu phần tử còn trong cửa sổ hoặc thông tin đủ tương đương. Không bỏ cả vector rồi tự gọi bộ nhớ O(1) trong khi vẫn cần đọc lại giá trị đã trôi khỏi input.

Mã và đáp án trong bài là hướng dẫn cùng tính toán tự đối chiếu, chưa có tuyên bố đã biên dịch, đo hiệu năng hoặc nhận verdict trên một hệ thống chấm.

## 10. Khi cận số lần dịch vẫn đúng nhưng thời gian không tuyến tính

### 10.1. Thao tác trên tần suất có chi phí riêng

Trong bài không quá K giá trị phân biệt, vẫn có tối đa n lần thêm và n lần bỏ. Nếu dùng map, mỗi lần tra hoặc cập nhật có thể tốn O(log n), nên phần xử lý có cận O(n log n).

Nếu dùng mảng tần suất sau nén, phần quét có thể O(n), nhưng bước nén thường O(n log n). Nếu dùng bảng băm, phải nêu mức trung bình hoặc giả thiết phù hợp, không gọi xấu nhất tuyến tính chỉ từ con trỏ.

Lập luận khấu hao về số thao tác là một thành phần của phân tích tổng, không xóa chi phí container.

### 10.2. Xóa đầu vector có thể dịch cả phần còn lại

Nếu cửa sổ được giữ bằng một vector và mỗi lần remove gọi erase(begin), phần tử sau bị dịch về trước. Mỗi vị trí có thể bị di chuyển nhiều lần dù chỉ được xóa một lần.

Tổng số lần remove vẫn≤n, nhưng chi phí mỗi lần có thể O(n), tạo tổng bậc hai. Dùng ranh giới chỉ số trên mảng gốc, hoặc một cấu trúc hỗ trợ đầu/cuối phù hợp, theo nhu cầu thật của bài.

Không lấy số lần gọi hàm làm số thao tác cơ bản khi hàm có công việc theo kích thước cấu trúc.

### 10.3. Tính lại một thống kê của cả cửa sổ

Nếu ở mỗi right lại cộng tất cả values[left..right], mỗi phần tử có thể được cộng vào nhiều cửa sổ khác nhau. Ví dụ dãy toàn 0 và budget=0 giữ left=0 suốt, tổng độ dài các cửa sổ là `1+2+...+n`.

Phiên bản ấy có thể tính cùng kết quả nhưng không còn thời gian O(n). Duy trì tổng tăng giảm là điều khiến phần việc mỗi lần dịch hằng trong cài đặt đúng.

Tương tự, tìm max của cửa sổ bằng duyệt lại cần phân tích hoặc cấu trúc bổ sung; không thể cập nhật max bằng trừ phần tử ra như cách cập nhật tổng.

### 10.4. Điều kiện kiểm tra có thể không hằng

Một while có thể gọi một hàm kiểm tra toàn bộ cửa sổ trong điều kiện. Dù thân chỉ dịch left, mỗi lần kiểm tra lại tốn theo độ dài.

Phần đếm R+n chỉ cho biết số lần gọi điều kiện. Cần nhân hoặc cộng chi phí thật của các lần gọi ấy, không mặc định một biểu thức trên một dòng là hằng.

## 11. Đặt lại con trỏ ở phạm vi nào?

### 11.1. Một lượt quét và nhiều lượt quét độc lập

Nếu một hàm kiểm tra ngưỡng tạo left=0 rồi quét n phần tử trong O(n), gọi hàm ấy q lần tạo O(nq), hoặc O(n log U) nếu nhị phân gọi cỡ log U lần.

Không dùng cận left tăng nhiều nhất n lần của **một lần gọi** để nói nó chỉ tăng n lần trong toàn chương trình có nhiều lần khởi tạo lại.

Mỗi lần reset bắt đầu một ngân sách dịch mới. Hãy ghi số lượt quét và tổng kích thước chúng xử lý.

### 11.2. Nhiều bộ kiểm thử

Với các bộ có kích thước n₁,n₂,..., nếu mỗi bộ có một lượt quét tuyến tính, tổng là O(Σnᵢ), cộng các chi phí riêng khác.

Nếu đề có giới hạn tổng n, dùng nó. Nếu chỉ có giới hạn từng bộ, phải tính khả năng mọi bộ đều lớn. Bộ nhớ khi xử lý tuần tự thường theo bộ lớn nhất nếu không giữ dữ liệu cũ, nhưng thời gian vẫn cộng qua các bộ.

Không nối nhiều đầu vào vào chương trình một bộ rồi đòi tự xử lý. Phạm vi chạy và reset phải khớp hợp đồng đề hoặc giao diện công cụ cục bộ.

### 11.3. Chia nhiều nhánh có thể duyệt lại cùng đoạn

Trong quay lui hoặc chia để trị, mỗi lời gọi có thể có con trỏ chỉ tiến trong lời gọi ấy. Nhưng cùng phần dữ liệu có thể được xử lý lại ở nhiều lời gọi hoặc nhiều mức.

Ví dụ mỗi mức chia để trị làm O(n) công việc tổng và có O(log n) mức thì tổng có thể O(n log n). Chỉ thấy con trỏ một chiều ở một hàm chưa đủ kết luận O(n) cho cả cây gọi.

Cần xác định tập thao tác đang được đếm và phạm vi mà giới hạn một lần đi qua có hiệu lực.

## 12. Hai đầu đối nhau cũng có một ngân sách khoảng

Nếu left tăng hoặc right giảm trong miền `[left,right]`, có thể dùng độ rộng right−left làm đại lượng tiến triển. Khi left<right và mỗi lượt dịch ít nhất một đầu vào trong, có nhiều nhất n−1 lượt dịch đơn vị trước khi khoảng không còn cặp hai vị trí.

Nếu một lượt gom cả nhóm trùng bằng các while phụ, mỗi vị trí vẫn bị đi qua số lần hằng nếu các đầu không lùi. Tính tổng lượt gom trên toàn chuỗi, không nhân kích thước nhóm lớn nhất với số nhóm một cách độc lập.

Khi cần sắp xếp trước, phần hai đầu có thể O(n) nhưng tổng vẫn O(n log n). Khi có thêm truy vấn nhị phân cho mỗi vị trí, phần phụ có thể tạo O(n log n) dù con trỏ chính chỉ tiến.

Cận theo khoảng giúp chứng minh kết thúc và số lượt. Quy tắc loại đầu vẫn phải được chứng minh theo biểu thức bài, chẳng hạn tổng hai số trên dãy tăng. Một thuật toán tiến đều nhưng bỏ mất đáp án vẫn không đúng.

## 13. Kiểm chứng phân tích bằng thống kê cục bộ

### 13.1. Đếm những sự kiện đã nêu trong chứng minh

Trong công cụ cục bộ, có thể ghi:

```text
Số lần thêm phần tử.
Số lần bỏ phần tử.
Số lần kiểm tra điều kiện while.
Giá trị lớn nhất của left và right.
Số lần khởi tạo lại con trỏ.
```

Với bản mã ví dụ không có break trong while, dự kiến add=n, remove≤n và số lần kiểm tra while=n+remove. Nếu thống kê không phù hợp, kiểm tra chính bộ đếm hoặc mã có đường điều khiển khác với mô hình.

Không đưa số đếm chẩn đoán vào stdout của bài chỉ cần answer. Thu riêng log và tắt phần không cần trước khi đo hoặc nộp.

### 13.2. Các ca nhắm vào phân bố công việc

| Dữ liệu | B | Hành vi cửa sổ đáng quan sát |
|---|---:|---|
| Toàn 0 | 0 | Không bỏ phần tử, answer lớn dù ít dịch left |
| Toàn 1 | 0 | Mỗi lần thêm bỏ ngay một phần tử |
| Năm số 1 rồi 100 | 5 | Nhiều lần bỏ dồn vào lượt cuối |
| Mọi phần tử nhỏ, B lớn hơn tổng | Lớn phù hợp | left giữ nguyên, chỉ mở rộng |
| Xen kẽ 0 và số lớn hơn B | Theo miền | Cửa sổ nhiều lần về rỗng, số 0 vẫn được xử lý |

Tất cả phải nằm trong ràng buộc. Không thêm số âm rồi dùng thất bại của logic tổng không âm để bác bỏ cận hay tính đúng trên miền gốc.

### 13.3. Ca đối chiếu kết quả độc lập

Một số ca nhỏ:

| Dãy | B | Số đoạn đúng |
|---|---:|---:|
| `[1,2,1,3,0]` | 4 | 10 |
| `[0,0,0]` | 0 | 6 |
| `[1,1,1]` | 0 | 0 |
| `[1,1,1,1,1,100]` | 5 | 15 |
| `[2]` | 2 | 1 |
| `[3]` | 2 | 0 |

Duyệt mọi cặp đầu mút và cộng dần để có bản đối chứng O(n²) cho dữ liệu nhỏ. Không dùng vòng lặp cửa sổ làm cả bản nhanh lẫn bản đối chứng nếu chính quy tắc dịch đang cần được kiểm tra.

Thống kê add/remove xác nhận một thuộc tính của cài đặt trên ca đã chạy. Nó không thay thế lập luận R≤n trên mọi đầu vào, cũng không xác nhận đáp án nếu công thức cộng số đoạn sai.

### 13.4. Đo thời gian nếu cần quyết định thực tế

Tăng n với những dạng dữ liệu có mục đích, ghi đúng phiên bản, ngôn ngữ, phạm vi đo và cấu hình. Cận tuyến tính gợi ý thời gian tăng gần tỷ lệ n khi các yếu tố khác phù hợp, nhưng phép đo còn có chi phí cố định, bộ nhớ và biến động môi trường.

Không dùng một tỷ lệ từ hai lần chạy làm bằng chứng duy nhất của độ phức tạp. Nếu thời gian tăng bất ngờ, tìm thao tác ẩn, log hoặc reset ngoài phạm vi đã đếm.

## 14. Bài tập tự đối chiếu

1. Vì sao hai vòng lặp lồng nhau không tự chứng minh thời gian Θ(n²)?
2. Với n lượt ngoài và R lượt thân while không có break, vì sao số lần kiểm tra while là n+R?
3. Trong dãy năm số 1 rồi 100, B=5, có bao nhiêu lần bỏ ở lượt cuối và bao nhiêu lần bỏ trên toàn chuỗi?
4. Phân tích khấu hao O(n) có cần giả định dữ liệu ngẫu nhiên không?
5. Nếu mỗi lần bỏ gọi erase(begin) trên vector, cận số lần bỏ≤n có đủ bảo đảm thời gian O(n) không?
6. Gọi một hàm quét O(n) trong 50 lần thử ngưỡng có thể được mô tả chỉ O(n) mà bỏ số lượt khi ước lượng thực tế không?
7. Một thuật toán chỉ dịch một chiều nhưng cho phép số âm trong bài tổng≤B có tự đúng vì vẫn chạy nhanh không?
8. Trong hàm thế năng, remove có chi phí khấu hao 0 có nghĩa máy không tốn thời gian để bỏ phần tử không?
9. Dãy toàn 0 có số đoạn phù hợp Θ(n²). Vì sao lời giải vẫn có thể O(n)?

### Gợi ý đối chiếu

1. Giới hạn vòng trong có thể chia sẻ một con trỏ không reset, nên tổng số lượt bị chặn qua cả vòng ngoài thay vì độc lập n lần cho mỗi lượt.
2. Mỗi lượt ngoài có một lần kiểm tra false để thoát, ngoài R lần true dẫn vào thân.
3. Sáu lần ở lượt cuối và cũng sáu lần toàn chuỗi; mỗi phần tử chỉ bị bỏ một lần.
4. Không. Cận tổng đến từ cấu trúc di chuyển và miền hữu hạn, áp dụng mọi chuỗi hợp lệ đã chứng minh.
5. Không. Mỗi erase có thể dịch nhiều phần tử, tạo công việc ngoài số lần dịch con trỏ.
6. Theo n với 50 cố định vẫn có thể là O(n), nhưng khi ước lượng phải tính khoảng 50n công việc; nếu số lượt là một tham số hoặc log miền ngưỡng, phải giữ nó trong công thức phù hợp.
7. Không. Tính đúng cần giả thiết về việc tổng không giảm khi mở rộng; một cận thời gian không sửa việc bỏ mất đáp án.
8. Không. Chi phí thực được thanh toán qua thế năng tích ở lần thêm; đây là cách cộng chi phí toàn chuỗi.
9. Thuật toán cộng số đoạn hợp lệ theo từng đầu phải, không in hoặc liệt kê từng đoạn. Một lần cộng có thể đại diện nhiều đối tượng với chứng minh đúng.

Hãy đếm công việc trên đúng phạm vi mà các con trỏ không quay lại, rồi tính riêng chi phí của mỗi thao tác và các giai đoạn bên ngoài. Một lượt đắt không quyết định tổng chi phí nếu nó tiêu thụ một ngân sách hữu hạn không được nạp lại; lập luận ấy giúp phân tích hai con trỏ chính xác và chọn lời giải phù hợp giới hạn thời gian.