# Sắp xếp truy vấn bằng thuật toán Mo và thiết kế thao tác thêm bớt

Một mảng tĩnh có nhiều truy vấn trên đoạn. Nếu tính lại từ đầu cho từng đoạn, ta có thể đọc đi đọc lại cùng những phần tử. Tuy nhiên, khi đã biết đáp án của một đoạn, việc thêm hoặc bỏ đúng một phần tử ở đầu hay cuối đoạn đôi khi rất rẻ.

**Thuật toán Mo** khai thác khả năng đó: sắp lại thứ tự xử lý các truy vấn để hai biên của đoạn hiện tại không phải di chuyển quá nhiều. Mỗi bước dịch biên gọi một thao tác thêm hoặc bớt, còn đáp án được ghi theo mã truy vấn gốc.

Hai phần cần được thiết kế riêng:

- Thứ tự truy vấn giúp chặn tổng số bước di chuyển.
- Trạng thái và công thức thêm/bớt giữ đúng thông tin của đoạn sau từng bước.

Bài học triển khai đồng thời số giá trị phân biệt và số cặp phần tử bằng nhau. Hai đại lượng có công thức theo tần suất rõ ràng, giúp thấy vì sao không phải cứ đổi một biến đáp án là có thể giải mọi bài bằng cùng hàm add/remove.

## 1. Khi nào Mo là một ứng viên phù hợp?

Dạng cơ bản trong bài cần những điều kiện sau:

- Mảng không thay đổi trong quá trình trả lời các truy vấn.
- Có thể đọc trước và xử lý truy vấn theo thứ tự khác đầu vào.
- Khi đoạn thêm hoặc mất một phần tử ở mỗi biên, trạng thái có thể cập nhật nhanh.
- Từ trạng thái hiện tại có thể đọc đáp án đủ nhanh.

Mo không yêu cầu ghép đáp án của hai đoạn tùy ý như segment tree. Nó yêu cầu đi từ một đoạn sang đoạn khác bằng các bước nhỏ ở biên.

Ví dụ số giá trị phân biệt khó ghép chỉ từ hai **con số** distinct của hai nửa: hai nửa có thể chứa nhiều giá trị trùng nhau. Nhưng nếu giữ tần suất từng giá trị trong một đoạn hiện tại, thêm hoặc bỏ một phần tử lại rất trực tiếp.

### Mo không mặc nhiên là lựa chọn tốt nhất

Tổng đoạn có thể trả bằng prefix sum trong O(1) sau O(n) tiền xử lý. Dùng Mo cho tổng đơn thuần thường tạo nhiều công việc hơn cần thiết.

Một số bài đếm phân biệt cũng có hướng ngoại tuyến khác với cận tốt hơn, chẳng hạn khai thác lần xuất hiện cuối và một cây đếm. Nhận diện Mo là tìm một phương án có thể dùng khi thao tác biên rẻ, không phải chứng minh mọi bài truy vấn tĩnh đều nên dùng Mo.

### Khi thứ tự truy vấn không được đổi

Nếu truy vấn sau được mã hóa bằng đáp án trước, hoặc một giao thức yêu cầu trả lời trước khi nhận truy vấn tiếp theo, không thể tự do gom rồi sắp toàn bộ truy vấn theo cách của bài.

Mã dưới đây là lời giải ngoại tuyến. Nó vẫn in theo thứ tự yêu cầu, nhưng tính toán theo một lịch đã đổi; hai khái niệm đó cần được phân biệt.

## 2. Bài toán mẫu: distinct và số cặp bằng nhau

Cho mảng a có n phần tử và Q truy vấn đoạn đóng `[l,r]`, đánh số từ 1. Với mỗi truy vấn, in:

1. Số giá trị khác nhau xuất hiện trong đoạn.
2. Số cặp chỉ số `i<j` nằm trong đoạn và có `a[i]=a[j]`.

Mỗi cặp chỉ được tính một lần. Các lần xuất hiện bằng nhau ở vị trí khác nhau vẫn là những phần tử riêng.

Giới hạn:

- `1<=n<=200000`.
- `0<=Q<=200000`.
- `-10^9<=a[i]<=10^9`.
- `1<=l<=r<=n` với mỗi truy vấn.
- Không có cập nhật mảng.
- Được đọc toàn bộ truy vấn trước khi in kết quả.

Đầu vào gồm `n Q`, tiếp theo là n giá trị và Q dòng `l r`. In Q dòng `distinct equalPairs` theo thứ tự đầu vào.

```text
Input
8 5
1 2 1 3 2 2 4 1
1 5
3 6
2 7
1 8
6 6

Output
3 2
3 1
4 3
4 6
1 0
```

Với đoạn `[1,5]`, giá trị 1 xuất hiện hai lần, 2 xuất hiện hai lần và 3 xuất hiện một lần. Có ba giá trị phân biệt và hai cặp bằng nhau.

Với toàn mảng, 1 và 2 đều xuất hiện ba lần; mỗi nhóm tạo `3*2/2=3` cặp. Hai giá trị còn lại chỉ xuất hiện một lần, nên tổng số cặp là 6.

## 3. Trạng thái hiện tại là một đoạn, không phải mọi đáp án

Dùng chỉ số nội bộ từ 0 và đoạn nửa mở:

\[
[currentLeft,currentRight).
\]

Giữ:

- `frequency[v]`: số lần giá trị v xuất hiện trong đoạn hiện tại.
- `distinct`: số khóa có tần suất dương.
- `equalPairs`: số cặp bằng nhau trong đoạn hiện tại.

Ban đầu đoạn rỗng `[0,0)`, mọi tần suất và hai đại lượng bằng 0.

Truy vấn đầu vào `[l,r]` được đổi thành:

\[
[l-1,r).
\]

Chỉ giảm đầu trái một đơn vị. Đầu phải r giữ nguyên vì nó trở thành vị trí ngay sau phần tử cuối được hỏi.

### Ý nghĩa của hai thao tác

`add(position)` nhận một vị trí hiện chưa nằm trong đoạn và đưa lần xuất hiện ở đó vào trạng thái.

`remove(position)` nhận một vị trí đang nằm trong đoạn và bỏ đúng lần xuất hiện ở đó khỏi trạng thái.

Ở bài mẫu, đóng góp chỉ phụ thuộc tần suất giá trị nên thêm bên trái hay bên phải có cùng công thức. Remove cũng giống nhau ở hai phía.

Không được từ đó suy mọi bài Mo đều dùng chung một hàm cho hai phía. Những đại lượng phụ thuộc thứ tự, chẳng hạn số nghịch thế, có thể cần bốn thao tác riêng: addLeft, addRight, removeLeft, removeRight.

## 4. Nén giá trị để tra tần suất bằng mảng

Các giá trị a[i] có thể âm hoặc lớn tới một tỷ, không phù hợp làm chỉ số trực tiếp của một vector tần suất theo toàn miền.

Tạo dãy giá trị phân biệt đã sắp:

\[
values[0]<values[1]<\cdots<values[V-1].
\]

Mỗi a[i] được đổi thành hạng trong dãy đó. Sau nén, có thể dùng `frequency[0..V-1]`, khởi tạo bằng 0.

Trong bài chỉ hỏi phân biệt và bằng nhau. Nén bảo toàn đúng điều cần:

\[
a[i]=a[j]\quad\Longleftrightarrow\quad rank(a[i])=rank(a[j]).
\]

Những lần xuất hiện trùng vẫn ở những vị trí mảng khác nhau; chỉ dùng cùng một ô tần suất. Không unique mảng a để làm mất phần tử và thay đổi các đoạn truy vấn.

### Giá trị thật có thể vẫn cần trong bài khác

Nếu đáp án là tổng giá trị hoặc một biểu thức như `sum(v*frequency[v]^2)`, hạng chỉ dùng làm khóa. Hệ số v trong biểu thức phải lấy từ giá trị thật được giữ trong bảng values.

Nén không giữ phép cộng hoặc khoảng cách số học. Dùng rank thay cho trọng số v sẽ giải một bài khác.

Có thể dùng map hoặc bảng băm thay nén, nhưng mỗi bước dịch biên sẽ trả thêm chi phí tra khóa tương ứng. Với hàng chục hoặc hàng trăm triệu thao tác biên theo cận của bài lớn, lựa chọn đó ảnh hưởng đáng kể thời gian.

## 5. Suy công thức thêm/bớt từ tần suất

Gọi f là tần suất của giá trị x **trước thao tác**.

### Số giá trị phân biệt

Thêm x:

- Nếu f=0, một giá trị mới xuất hiện, tăng distinct.
- Sau đó tăng frequency[x].

Bỏ x:

- Giảm frequency[x].
- Nếu tần suất mới bằng 0, giảm distinct.

Một bản sao bị bỏ chưa làm giá trị biến mất nếu vẫn còn bản sao khác trong đoạn.

### Số cặp phần tử bằng nhau

Một giá trị có f lần xuất hiện tạo:

\[
\binom f2=\frac{f(f-1)}2
\]

cặp chỉ số.

Thêm một bản sao mới tạo đúng f cặp mới với các bản sao đã có:

\[
\binom{f+1}{2}-\binom f2=f.
\]

Bỏ một trong f bản sao làm mất đúng f-1 cặp:

\[
\binom f2-\binom{f-1}{2}=f-1.
\]

Do đó có thể viết:

```text
add(x):
    equalPairs += frequency[x]
    nếu frequency[x] == 0: tăng distinct
    tăng frequency[x]

remove(x):
    giảm frequency[x]
    equalPairs -= frequency[x]
    nếu frequency[x] == 0: giảm distinct
```

Trong remove, frequency ở phép trừ là **sau khi giảm**, nên bằng f-1. Nếu trừ f trước khi giảm mà không điều chỉnh, sẽ mất thêm một cặp không tồn tại.

### Theo dõi một giá trị riêng

| Thao tác | Tần suất trước | Tần suất sau | Đổi distinct | Đổi equalPairs |
|---|---:|---:|---:|---:|
| Thêm x | 0 | 1 | +1 | 0 |
| Thêm x | 1 | 2 | 0 | +1 |
| Thêm x | 2 | 3 | 0 | +2 |
| Bỏ x | 3 | 2 | 0 | -2 |
| Bỏ x | 2 | 1 | 0 | -1 |
| Bỏ x | 1 | 0 | -1 | 0 |

Chỉ gọi remove khi bản sao thật sự đang thuộc đoạn. Công thức không xử lý một lần xóa tùy ý làm tần suất âm.

## 6. Dịch hai biên mà không xóa phần tử ngoài đoạn

Để chuyển từ đoạn hiện tại sang truy vấn `[left,right)`, dùng thứ tự:

```cpp
while (currentLeft > left) {
    add(--currentLeft);
}
while (currentRight < right) {
    add(currentRight++);
}
while (currentLeft < left) {
    remove(currentLeft++);
}
while (currentRight > right) {
    remove(--currentRight);
}
```

Hai vòng đầu mở rộng để chứa cả đoạn cũ lẫn đoạn mới. Hai vòng sau thu tới đúng đoạn đích. Mỗi add hoặc remove tác động lên một vị trí phù hợp với đoạn đang biểu diễn ở thời điểm đó.

Thứ tự giảm chỉ số trước hoặc sau lời gọi rất quan trọng:

- Mở trái: giảm currentLeft rồi thêm vị trí mới đó.
- Mở phải: thêm tại currentRight rồi tăng biên phải không bao gồm phần tử.
- Thu trái: bỏ tại currentLeft rồi tăng biên trái.
- Thu phải: giảm currentRight rồi bỏ vị trí vừa rời đoạn.

### Vì sao không tùy ý thu trước khi mở?

Giả sử đoạn cũ `[0,2)`, đoạn mới `[5,7)`. Nếu thực hiện `while(currentLeft<5) remove(currentLeft++)` ngay, nó có thể bỏ các vị trí 2,3,4 chưa nằm trong đoạn cũ, làm tần suất âm hoặc làm hỏng đáp án.

Mở phải tới 7 trước rồi thu trái tới 5 giữ mọi vị trí bị xóa là thành viên thật của đoạn trung gian. Tương tự cho trường hợp đoạn mới nằm hẳn bên trái.

Có các thứ tự hoặc giao diện cập nhật khác vẫn đúng nếu giữ đầy đủ hợp đồng. Không chỉ hoán vị bốn vòng theo thói quen mà không xét đoạn rời nhau hoặc đoạn rỗng khởi đầu.

### Bất biến sau mỗi bước dịch

Ngay sau mỗi add/remove và đổi biên tương ứng, frequency biểu diễn đúng đa tập của đoạn hiện tại; hai đại lượng thống kê đúng với đa tập đó.

Khi bốn vòng kết thúc, hai biên bằng đúng truy vấn, nên chỉ cần ghi distinct và equalPairs. Không tính lại bằng một lượt quét đoạn.
## 7. Sắp xếp truy vấn theo khối của đầu trái

Chọn kích thước khối B>=1. Đầu trái left thuộc khối:

\[
block(left)=\lfloor left/B\rfloor.
\]

Sắp truy vấn trước hết theo block tăng dần. Trong cùng một khối, sắp đầu phải tăng dần.

Đây là thứ tự Mo cơ bản:

```text
so sánh block(left)
nếu khác nhau: block nhỏ hơn đứng trước
nếu cùng block: right nhỏ hơn đứng trước
```

Trong một khối, đầu trái chỉ dao động trong khoảng B vị trí, còn đầu phải đi một chiều. Khi chuyển sang khối khác, đầu phải có thể quay lại, nhưng số khối chỉ vào khoảng n/B.

Không sắp theo left tăng tuyệt đối rồi right tùy ý: hai đầu trái gần nhau vẫn có thể đi kèm các đầu phải rất xa nhau và làm đầu phải nhảy qua lại nhiều lần.

### Biến thể đảo chiều đầu phải ở khối lẻ

Để giảm những lượt quay đầu lớn, có thể dùng:

- Khối chẵn: right tăng.
- Khối lẻ: right giảm.

Thứ tự này thường được gọi là kiểu zíc zắc hoặc odd-even order. Nó giữ cùng cận tiệm cận, đồng thời thay đường di chuyển thực tế của đầu phải.

Nó không phải một chứng minh rằng số lần dịch luôn nhỏ hơn mọi thứ tự khác trên từng dữ liệu. Các khối rỗng, vị trí truy vấn và chi phí hai phía có thể ảnh hưởng lượng công việc. Mã đầy đủ dùng biến thể này như một cách tổ chức phổ biến.

### Giữ mã truy vấn gốc

Mỗi truy vấn nhận id từ 0 tới Q-1 trước khi sắp. Khi tính xong, ghi:

```text
answers[id] = thống kê của đoạn hiện tại
```

Cuối cùng in answers theo id tăng. Không in trực tiếp trong vòng xử lý truy vấn đã sắp, trừ khi đầu ra đề thật sự yêu cầu thứ tự đó.

Comparator phải dùng quan hệ nghiêm ngặt. Khi hai truy vấn có cùng thông tin so sánh, nó có thể coi chúng tương đương; không dùng `<=` làm phép so thứ tự cho std::sort.

Mã tính sẵn block trong bản ghi truy vấn để không phải chia nguyên lặp lại trong mỗi phép so sánh của sort.

## 8. Theo dõi thứ tự truy vấn của ví dụ

Chọn B=2 để minh họa. Các truy vấn sau khi chuyển sang đoạn nội bộ là:

| id theo đầu vào | Đoạn [left,right) | Khối đầu trái |
|---:|---|---:|
| 1 | `[0,5)` | 0 |
| 2 | `[2,6)` | 1 |
| 3 | `[1,7)` | 0 |
| 4 | `[0,8)` | 0 |
| 5 | `[5,6)` | 2 |

Các id trong bảng trình bày từ 1 cho dễ khớp đề; mã C++ lưu từ 0.

Với kiểu zíc zắc, thứ tự xử lý là `1,3,4,2,5`:

- Khối 0 có right tăng: 5,7,8.
- Khối 1 chỉ có một truy vấn right=6.
- Khối 2 cũng chỉ có một truy vấn.

Từ truy vấn 1 `[0,5)` sang truy vấn 3 `[1,7)`:

1. Mở phải: thêm vị trí 5, giá trị 2; rồi vị trí 6, giá trị 4.
2. Thu trái: bỏ vị trí 0, giá trị 1.

Đoạn mới chứa `[2,1,3,2,2,4]`. Tần suất 2 bằng 3, nên có ba cặp bằng nhau; bốn giá trị 1,2,3,4 xuất hiện, nên distinct=4.

Từ truy vấn 4 `[0,8)` sang truy vấn 2 `[2,6)`, chỉ cần bỏ hai phần tử đầu và hai phần tử cuối. Trạng thái không bị đặt lại về rỗng giữa các truy vấn.

Lịch tính thay đổi, nhưng answers của truy vấn 2 vẫn nằm ở vị trí gốc của nó. Nếu các truy vấn trùng hệt nhau, lần sau có thể không cần dịch biên nào và chỉ chép kết quả hiện tại.

## 9. Phân tích tổng số lần di chuyển

Gọi B là độ dài khối. Tạm dùng cận đơn giản không bỏ bớt các khối rỗng.

### Đầu trái

Trong cùng một khối, hai giá trị left cách nhau nhỏ hơn B. Tổng dao động nội bộ có cận O(QB).

Khi đổi khối, chỉ số khối tăng. Các khoảng cách lớn do đi từ vùng khối này sang vùng khối sau có tổng O(n), cộng những dao động tối đa B ở các chuyển tiếp đã được bao trong cận trên.

Vì vậy số bước của đầu trái có cận:

\[
O(QB+n).
\]

### Đầu phải

Trong một khối có truy vấn, right chỉ tăng hoặc chỉ giảm. Tổng bước nội bộ không vượt O(n). Chuyển giữa hai khối cũng có thể tốn O(n).

Có nhiều nhất `ceil(n/B)` khối, nên tổng bước đầu phải có cận:

\[
O(n\lceil n/B\rceil).
\]

Kiểu đảo chiều không làm mất lập luận một chiều trong từng khối. Nó chủ yếu thay hệ số và lượng quay đầu trong dữ liệu thực tế.

### Tổng thời gian

Nếu mỗi add/remove tốn O(1), số bước dịch có cận:

\[
O(QB+n^2/B+n).
\]

Cộng sắp truy vấn O(Q log(Q+1)), nén giá trị O(n log(n+1)) và đọc/ghi O(n+Q) để có cận toàn bộ chương trình.

Khi B vào khoảng căn n, phần dịch biên có cận:

\[
O((n+Q)\sqrt n+n).
\]

Không gọi Mo cơ bản là O((n+Q)log n). Không chỉ tính độ phức tạp của sort mà bỏ các lượt di chuyển dữ liệu sau đó.

### Khi Q khác nhiều so với n

Cân bằng hai hạng `QB` và `n²/B` gợi B vào khoảng:

\[
B\approx n/\sqrt Q
\]

khi Q>0, rồi chặn B trong `1..n` và đổi thành số nguyên phù hợp.

Đó là lựa chọn dựa trên cận số lần dịch cho các thao tác có chi phí tương tự nhau, không phải một giá trị luôn nhanh nhất trên mọi máy hoặc mọi phân bố truy vấn. B vào khoảng căn n là lựa chọn đơn giản trong chương trình mẫu; một tinh chỉnh kích thước khối không sửa được add/remove sai.

### Nếu thao tác biên đắt hơn hằng số

Nếu mỗi lần thêm hoặc bớt còn cập nhật một cây có chi phí O(log n), phải nhân chi phí đó với số bước dịch. Nếu đọc đáp án cũng tốn F thay vì O(1), còn có thêm Q*F.

Giá trị n,Q lớn yêu cầu đánh giá lượng thao tác thực tế và giới hạn thời gian của đề. Nhận ra Mo không tự bảo đảm mọi hàm cập nhật biên đều đủ rẻ.

## 10. Chương trình C++17 đầy đủ

```cpp
#include <algorithm>
#include <cmath>
#include <iostream>
#include <vector>
using namespace std;

struct Query {
    int left;
    int right; // Bien phai khong thuoc doan.
    int id;
    int block;
};

struct Answer {
    int distinct = 0;
    long long equalPairs = 0;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, queryCount;
    cin >> n >> queryCount;

    vector<long long> raw(n);
    for (long long& value : raw) {
        cin >> value;
    }

    int blockSize = max(1, static_cast<int>(sqrt(n)));
    vector<Query> queries(queryCount);
    for (int id = 0; id < queryCount; ++id) {
        int left, right;
        cin >> left >> right;
        --left;
        queries[id] = Query{left, right, id, left / blockSize};
    }

    if (queryCount == 0) {
        return 0;
    }

    vector<long long> values = raw;
    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    vector<int> a(n);
    for (int i = 0; i < n; ++i) {
        a[i] = static_cast<int>(
            lower_bound(values.begin(), values.end(), raw[i])
            - values.begin());
    }

    sort(queries.begin(), queries.end(),
         [](const Query& first, const Query& second) {
             if (first.block != second.block) {
                 return first.block < second.block;
             }
             if (first.right != second.right) {
                 if (first.block & 1) {
                     return first.right > second.right;
                 }
                 return first.right < second.right;
             }
             return first.left < second.left;
         });

    vector<int> frequency(values.size(), 0);
    vector<Answer> answers(queryCount);
    int distinct = 0;
    long long equalPairs = 0;

    auto add = [&](int position) {
        int value = a[position];
        equalPairs += frequency[value];
        if (frequency[value] == 0) {
            ++distinct;
        }
        ++frequency[value];
    };

    auto remove = [&](int position) {
        int value = a[position];
        --frequency[value];
        equalPairs -= frequency[value];
        if (frequency[value] == 0) {
            --distinct;
        }
    };

    int currentLeft = 0;
    int currentRight = 0;
    for (const Query& query : queries) {
        while (currentLeft > query.left) {
            add(--currentLeft);
        }
        while (currentRight < query.right) {
            add(currentRight++);
        }
        while (currentLeft < query.left) {
            remove(currentLeft++);
        }
        while (currentRight > query.right) {
            remove(--currentRight);
        }
        answers[query.id] = Answer{distinct, equalPairs};
    }

    for (const Answer& answer : answers) {
        cout << answer.distinct << ' ' << answer.equalPairs << '\n';
    }
    return 0;
}
```

### Kiểu số và các trường hợp biên

Tần suất và distinct không vượt n, nên int đủ theo giới hạn. EqualPairs có thể tới:

\[
\binom{200000}{2}=19999900000,
\]

cần long long. Các hàm cập nhật cộng hoặc trừ một tần suất khỏi biến long long, không có tích int trung gian để tính số cặp.

Nếu bộ đối chiếu tự tính `f*(f-1)/2`, dùng `1LL*f*(f-1)/2` để phép nhân đã ở kiểu đủ rộng trước khi chia.

Khi Q=0, chương trình đọc xong mảng và không in gì. BlockSize vẫn ít nhất 1 vì n>=1, tránh phép chia theo khối 0. Trường hợp n=1 với các truy vấn `[1,1]` luôn có kết quả `1 0`.

Các chỉ số được dùng bằng int có dấu. Các phép giảm biên chỉ thực hiện khi điều kiện vòng lặp bảo đảm vị trí mới trong `0..n-1`; không có phép truy cập a[n] ở đầu phải nửa mở.

### Bộ nhớ

Raw, values, a và frequency dùng O(n+V) ô, với V<=n. Queries và answers dùng O(Q). Tổng bộ nhớ là O(n+Q).

Không có bảng cho mọi đoạn hoặc mọi giá trị từ âm một tỷ tới một tỷ. Nén và mảng tần suất đưa chi phí tra cứu về O(1) trong các thao tác biên của bài.

## 11. Chứng minh toàn bộ chương trình

Có thể tách ba tầng.

### Trạng thái thống kê

Với tần suất đúng, add tăng số cặp bằng f và remove giảm số cặp bằng f-1; hai điều kiện qua tần suất 0 cập nhật đúng distinct. Do đó mỗi thao tác biên giữ đúng hai thống kê của đa tập hiện tại.

### Đoạn hiện tại

Bắt đầu từ đoạn rỗng. Bốn vòng di chuyển thêm và xóa đúng các vị trí ở biên, theo thứ tự giữ mọi remove hợp lệ. Khi chúng kết thúc, đoạn hiện tại là đúng truy vấn được xử lý.

Suy ra thống kê tại thời điểm ghi đáp án là thống kê của đoạn đó.

### Thứ tự đầu ra

Mỗi truy vấn giữ id gốc. Sort chỉ đổi thứ tự tính và số lần di chuyển, không đổi hai đầu của truy vấn hoặc vị trí answers[id]. In theo id trả đúng định dạng đề.

Về tính đúng, có thể xử lý truy vấn theo một hoán vị bất kỳ nếu vẫn di chuyển hợp lệ. Thứ tự Mo không phải điều kiện làm công thức add/remove đúng; nó cung cấp cận hiệu quả cho toàn lượt chạy.

Tách hai vai trò này giúp gỡ lỗi: một thứ tự khác làm kết quả của cùng truy vấn đổi là dấu hiệu trạng thái thêm/bớt hoặc lưu id sai, không phải một hiện tượng được phép của Mo.
## 12. Thiết kế thao tác từ biểu thức đóng góp theo tần suất

Nhiều thống kê có dạng:

\[
answer=\sum_v g(f_v),
\]

trong đó f_v là tần suất giá trị v trong đoạn. Giả sử `g(0)=0`, ta có đáp án đoạn rỗng bằng 0.

Nếu thêm một lần xuất hiện của x, chỉ đóng góp của x thay đổi:

\[
answer\mathrel{+}=g(f_x+1)-g(f_x).
\]

Nếu bỏ một lần xuất hiện:

\[
answer\mathrel{+}=g(f_x-1)-g(f_x).
\]

Đây là cách suy công thức trước khi tối ưu thành vài phép cộng. Một bản cài dễ kiểm tra có thể trừ đóng góp cũ, sửa tần suất rồi cộng đóng góp mới.

| Đại lượng | g(f) | Thay đổi khi thêm, với f là tần suất cũ |
|---|---|---|
| Số giá trị phân biệt | 1 khi f>0, ngược lại 0 | +1 chỉ khi f=0 |
| Số cặp bằng nhau | `f(f-1)/2` | +f |
| Tổng bình phương tần suất | `f²` | `2f+1` |
| Số giá trị xuất hiện đúng T lần, T>=1 | 1 khi f=T, ngược lại 0 | Trừ cờ cũ, cộng cờ mới |
| Số giá trị xuất hiện ít nhất T lần, T>=1 | 1 khi f>=T | +1 chỉ khi f=T-1 |

Với số giá trị xuất hiện đúng T lần, nếu f=T trước thao tác thêm thì giá trị x phải **rời** tập được đếm. Không chỉ tăng khi tần suất đạt T rồi quên giảm khi nó vượt T.

Nếu `g(0)` khác 0, cần xác định miền giá trị được cộng là gì và khởi tạo đóng góp của các khóa chưa xuất hiện đúng theo miền đó. Một câu hỏi như “bao nhiêu số nguyên không xuất hiện” không có cùng ý nghĩa với “bao nhiêu giá trị của mảng gốc không xuất hiện”. Bản mẫu dùng g(0)=0 nên tránh nhập nhằng này.

### Trọng số riêng theo giá trị

Nếu:

\[
answer=\sum_v w_v g(f_v),
\]

thì khi tần suất của x đổi, nhân chênh lệch đóng góp với w_x. Lưu w_x theo hạng hoặc giữ bảng giá trị thật tùy đề.

Phải tính lại kiểu số của tích và tổng. Cận số cặp trong bài không tự đủ cho một biểu thức có thêm trọng số tới một tỷ.

### Không phải mọi đáp án có một công thức g độc lập

Trung vị, giá trị xuất hiện nhiều nhất theo một quy tắc phá hòa hoặc số cặp có điều kiện theo cả hai giá trị có thể cần thêm cấu trúc. Một thay đổi tần suất vẫn có thể làm thống kê đổi nhanh, nhưng phải thiết kế và phân tích riêng.

Mo tổ chức các lần gọi thao tác; nó không tự cung cấp công thức cập nhật cho mọi đại lượng.

## 13. Khi thêm trái và thêm phải khác nhau

Xét số nghịch thế trong đoạn: cặp vị trí i<j và `a[i]>a[j]`.

Nếu thêm x ở **bên phải**, những nghịch thế mới là các phần tử cũ lớn hơn x đứng trước nó.

Nếu thêm x ở **bên trái**, những nghịch thế mới là các phần tử cũ nhỏ hơn x đứng sau nó.

Hai số lượng khác nhau. Một hàm add không biết phía thêm sẽ không phân biệt được hai tình huống chỉ từ giá trị x.

Sau nén, có thể cần một cấu trúc đếm theo giá trị để hỏi số phần tử nhỏ hơn hoặc lớn hơn. Khi đó mỗi bước biên có thể tốn O(log n), và cận thời gian Mo phải nhân thêm chi phí ấy.

Đối với removeLeft hoặc removeRight, cũng phải loại đúng các cặp có liên quan trước hoặc sau khi sửa bảng tần suất theo một quy ước đã chốt. Không sao chép công thức thêm rồi chỉ đổi dấu nếu số phần tử nguồn đang đếm không còn cùng ý nghĩa.

Bài mẫu đếm các cặp **bằng nhau**, nên mỗi bản sao mới ghép với mọi bản sao cùng giá trị đang có, bất kể nó ở trái hay phải. Vì vậy một add và một remove chung cho hai phía là đủ trong chương trình đã viết.

### Hàm thao tác nên nhận vị trí hay giá trị?

Cả hai giao diện đều dùng được nếu nhất quán. Mã mẫu nhận vị trí để bốn vòng dịch biên dễ đối chiếu, rồi lấy hạng a[position] bên trong.

Nếu đổi thành addValue(value), lời gọi phải truyền a[position], không truyền chính position. Các mảng có giá trị vô tình bằng chỉ số có thể che lỗi này; thử một mảng hằng hoặc các số âm, lớn giúp phân biệt.

## 14. Trạng thái nào cần xóa giữa hai truy vấn?

Trong cùng một lần chạy Mo, giữ trạng thái và hai biên qua các truy vấn. Không xóa frequency rồi vẫn giữ currentLeft/currentRight như thể đoạn đó còn được biểu diễn.

Hai lựa chọn sau có ý nghĩa khác nhau:

- Khởi tạo lại cả trạng thái và biên cho mỗi truy vấn: có thể đúng nhưng mất lợi ích dùng lại, thường quay về công việc theo tổng độ dài đoạn.
- Chỉ xóa một phần trạng thái hoặc chỉ đặt lại biên: làm bảng tần suất và đoạn thật không khớp, kết quả sai.

Mã đúng thay đổi trạng thái bằng các add/remove tương ứng với mỗi bước biên. Không có một lời gọi clear sau khi đã lưu answers của truy vấn.

Nếu đề có nhiều test độc lập, phải tạo trạng thái mới cho mỗi test: mảng nén, tần suất, biên, thống kê và answers đều phải tương ứng với test hiện tại. Không giữ hạng cũ rồi dùng nó để tra bảng values mới.

### Nếu mảng có cập nhật giữa các truy vấn

Mo cơ bản của bài không còn đủ hai chiều left và right. Một trạng thái có thể cùng hai biên nhưng ở hai thời điểm mảng khác nhau, nên không có cùng tần suất.

Có một hướng mở rộng thường thêm chiều thời gian và thao tác áp dụng/hoàn tác cập nhật. Khi điểm bị đổi nằm trong đoạn, cần bỏ giá trị cũ rồi thêm giá trị mới đúng lúc; nếu nằm ngoài đoạn, chỉ thay dữ liệu nền phù hợp.

Thiết kế đó có thứ tự sắp, độ phức tạp và bất biến riêng. Không đọc các cập nhật rồi sửa mảng toàn bộ trước khi chạy Mo tĩnh: những query trước cập nhật phải thấy phiên bản cũ.

Tương tự, Mo trên cây có thể cần biến đổi thứ tự duyệt và xử lý một đỉnh được đi qua nhiều lần. Bốn vòng đoạn mảng của bài không tự chuyển thành lời giải đường đi trên cây.

## 15. Lỗi thường gặp và ca nhỏ làm lộ lỗi

### Sắp theo left/B nhưng B bằng 0

Dùng một công thức làm tròn sai với n nhỏ có thể tạo kích thước khối 0 và phép chia không hợp lệ. Mã chặn B ít nhất 1, cùng giả thiết n>=1.

### Dùng right đóng trong một số vòng, right mở trong các vòng khác

Đoạn nội bộ `[left,right)` không chứa a[right]. Mở phải thêm tại currentRight trước khi tăng; thu phải giảm trước khi remove.

Ca n=1, truy vấn `[1,1]` phải thêm đúng một phần tử, không truy cập a[1] và không để đáp án rỗng.

### Thu biên qua một khoảng chưa thuộc đoạn

Hai truy vấn rời nhau như `[1,2]` và `[5,6]` giúp kiểm tra thứ tự mở trước, thu sau. Một bộ chỉ có các đoạn lồng nhau dễ không gặp việc remove vị trí chưa được thêm.

Cần thử cả đi từ trái sang phải lẫn đi từ đoạn phải về đoạn trái trong một bản kiểm tra trực tiếp hàm di chuyển. Lịch Mo cụ thể không nhất thiết tạo mọi kiểu chuyển trong một tập truy vấn nhỏ.

### Thêm đúng nhưng bớt sai thời điểm tần suất

Thêm một bản sao khi f=2 tạo thêm hai cặp. Bỏ một bản sao từ f=2 chỉ làm mất một cặp, không phải hai.

Ca mảng `[7,7]`, các truy vấn cả hai phần tử và một phần tử, giúp phân biệt hai thời điểm đó. Chuyển từ đáp án một cặp về 0 không được thành số âm.

### Tăng distinct khi nhận mọi phần tử mới

Thêm một vị trí mới không có nghĩa có một **giá trị mới**. Với mảng toàn 7, distinct của mọi đoạn không rỗng bằng 1, không bằng độ dài đoạn.

Bỏ một bản sao cũng không làm distinct giảm nếu còn bản sao khác. Kiểm tra qua ngưỡng tần suất 0, không dựa chỉ vào việc add hoặc remove đã được gọi.

### In theo thứ tự đã sắp

Dùng truy vấn có đáp án khác nhau và thứ tự đầu vào khác thứ tự Mo. Nếu các query đều cho cùng đáp án, lỗi lưu id khó lộ.

Comparator chỉ quyết định lịch tính. Mã truy vấn gốc phải được giữ qua sort và dùng khi ghi answers.

### Dùng set phân biệt làm toàn bộ trạng thái

Một set không lưu tần suất. Khi xóa một bản sao x, không biết còn lần xuất hiện khác trong đoạn hay không. Với `[5,5]`, bỏ một phần tử vẫn phải giữ x trong tập phân biệt.

Mảng tần suất giải chính xác việc chuyển qua 0; nếu dùng một cấu trúc khác, nó vẫn phải giữ thông tin tương đương.

### Mỗi query lại quét mọi tần suất để lấy đáp án

Nếu V lớn, thêm/bớt rẻ nhưng đọc distinct bằng cách duyệt V ô cho từng query sẽ tạo thêm O(QV) thời gian. Giữ distinct và equalPairs tăng dần theo các thao tác để đọc đáp án O(1).

### Dùng sort không có quan hệ nghiêm ngặt

Comparator trả true khi hai bản ghi bằng nhau bằng phép <= không đáp ứng hợp đồng std::sort. Kiểm tra query trùng, cùng block và cùng right; không dựa vào dữ liệu ngẫu nhiên thường ít trùng.

### Chỉ thử giá trị nhỏ làm chỉ số trực tiếp

Dùng a[i] gốc làm chỉ số frequency có thể qua miền `0..10` nhưng sai hoặc quá tốn bộ nhớ với số âm và một tỷ. Nén dữ liệu hoặc chọn bảng khóa có chi phí được phân tích đúng.

## 16. Ca truy vấn có đáp án suy được

Mỗi hàng là một trường hợp độc lập. Đoạn trong bảng đánh số từ 1 và chứa cả hai đầu.

| Mảng | Truy vấn | `(distinct,equalPairs)` | Điều cần kiểm tra |
|---|---|---|---|
| `[0]` | `[1,1]` | `(1,0)` | Một phần tử và giá trị 0 |
| `[7,7,7]` | `[1,3]` | `(1,3)` | Đếm mọi cặp chỉ số |
| `[7,7,7]` | `[2,2]` | `(1,0)` | Thu tới một phần tử |
| `[1,2,3,4,5]` | `[1,5]` | `(5,0)` | Tất cả giá trị khác nhau |
| `[1,1,2,2]` | `[1,4]` | `(2,2)` | Hai nhóm có tần suất 2 |
| `[1,2,1,2,1]` | `[1,5]` | `(2,4)` | Tổng số cặp của nhiều nhóm |
| `[-1,1000000000,-1]` | `[1,3]` | `(2,1)` | Giá trị âm và lớn sau nén |
| `[5,5,1,2,2,2]` | `[1,2]`, rồi `[5,6]` | `(1,1)`, `(1,1)` | Hai đoạn rời nhau |
| Cùng mảng hàng trên | `[2,5]` | `(3,1)` | Đoạn giao một phần với các nhóm |
| `[1,2,1,3,2,2,4,1]` | `[1,8]` | `(4,6)` | Ví dụ đầy đủ |

Với một mảng nhỏ, đưa mọi đoạn không rỗng vào tập truy vấn, rồi lặp thêm một số đoạn. Tất cả những lần hỏi cùng cặp đầu mút phải cho cùng đáp án vì mảng không đổi.

### Ca quanh ranh giới khối

Nếu đang chọn B=3, các left nội bộ 2 và 3 nằm ở hai khối khác nhau. Tạo query với left quanh những mốc này và right lớn, nhỏ xen kẽ để quan sát đúng comparator và chuyển biên.

Có thể thử nhiều B hợp lệ trên cùng dữ liệu, chẳng hạn 1, căn n và n. Mọi đáp án phải giữ nguyên; số lần dịch được phép khác nhau nhiều.

Đổi B thành n có thể gây thời gian lớn trên dữ liệu dài vì mất hiệu quả của cận, nên phép thử này nên giữ ở mảng nhỏ. Nó kiểm tra tính đúng không phụ thuộc lịch xử lý, không phải gợi ý chọn B=n cho lời giải giới hạn lớn.

## 17. Bộ đối chiếu quét trực tiếp

Trên đoạn nhỏ, cách tính sau độc lập với công thức cập nhật tần suất của Mo:

```cpp
#include <set>
#include <utility>
#include <vector>
using namespace std;

pair<int, long long> bruteQuery(const vector<long long>& a,
                               int left, int right) {
    // Doan nua mo: 0 <= left <= right <= a.size().
    set<long long> seen;
    long long equalPairs = 0;

    for (int i = left; i < right; ++i) {
        seen.insert(a[i]);
        for (int j = i + 1; j < right; ++j) {
            if (a[i] == a[j]) {
                ++equalPairs;
            }
        }
    }
    return {static_cast<int>(seen.size()), equalPairs};
}
```

Hàm này tính số cặp bằng duyệt trực tiếp mọi i<j, không dùng lại phép cộng f hay trừ f-1. Nó có chi phí O(m²+m log(m+1)) trên đoạn dài m, nên chỉ dùng làm đối chiếu nhỏ.

Một quy trình thực hành:

1. Tạo mảng ngắn trên miền có nhiều trùng như `{-1,0,1}`.
2. Tạo mọi đoạn hợp lệ hoặc một dãy query có các đoạn ngắn, dài, rời và lồng nhau.
3. Tính đáp án mong đợi bằng bruteQuery trên dữ liệu gốc.
4. Chạy Mo, đưa answers về id gốc rồi so từng cặp kết quả.
5. Khi có lỗi, giữ cả đầu vào và query đầu tiên sai, cùng đoạn được xử lý ngay trước nó trong lịch Mo.

Có thể liệt kê mọi mảng với n từ 1 tới 6 trên ba giá trị này để bao phủ một miền nhỏ cụ thể. Thêm các ca số âm lớn và giá trị vượt 32 bit của số cặp ở nhóm khác; miền ba giá trị nhỏ không tự kiểm tra kiểu tổng.

### Kiểm tra riêng hàm di chuyển

Để tránh chỉ thử những đường di chuyển mà một comparator tạo ra, dùng một danh sách đoạn ngắn được sắp cố ý:

```text
[0,2) -> [5,7) -> [1,6) -> [3,4) -> [0,7)
```

với n ít nhất 7. Sau mỗi đích, đối chiếu hai thống kê bằng bruteQuery. Danh sách này thử chuyển đoạn rời nhau, mở trái, mở phải và thu cả hai phía.

Trong bản kiểm tra, có thể giữ cờ từng vị trí đang thuộc đoạn để xác nhận add chỉ nhận vị trí chưa có và remove chỉ nhận vị trí đang có. Chỉ kiểm tra frequency[x]>0 trước remove không phát hiện mọi lỗi: x ở một vị trí sai có thể trùng giá trị với một vị trí đang nằm trong đoạn.

Cờ theo vị trí phục vụ gỡ lỗi, không cần giữ trong chương trình chính khi bốn vòng dịch đã có chứng minh đúng.

## 18. Các bất biến và họ dữ liệu lớn

Trên bản kiểm tra nhỏ, sau khi xử lý một query hãy xác nhận:

\[
\sum_v frequency[v]=currentRight-currentLeft.
\]

Mọi tần suất không âm. Số khóa có tần suất dương bằng distinct và:

\[
equalPairs=\sum_v\frac{frequency[v](frequency[v]-1)}2.
\]

Có thêm đẳng thức:

\[
\sum_v frequency[v]^2
=2\cdot equalPairs+(currentRight-currentLeft).
\]

Các phép kiểm tra này phát hiện lỗi cập nhật không đồng bộ. Không quét V ô sau mọi bước trong bản nộp rồi vẫn báo mỗi bước O(1); đó là công việc chỉ dành cho miền thử hoặc cần tính thêm vào độ phức tạp.

### Đáp án biết trước ở dữ liệu lớn

- Mảng toàn cùng giá trị: đoạn dài m có distinct=1, equalPairs=`m(m-1)/2`.
- Mảng mọi giá trị khác nhau: distinct=m, equalPairs=0.
- Mọi truy vấn là cùng một đoạn: đáp án giống nhau và sau lần đầu không cần dịch biên.
- Truy vấn một phần tử ở nhiều vị trí: luôn `1 0`, dù raw có số âm hoặc rất lớn.
- Q=0: không có dòng đầu ra.

Mảng toàn một giá trị với truy vấn toàn mảng kiểm tra số cặp vượt 32 bit. Mảng mọi giá trị khác nhau kiểm tra kích thước bảng nén có thể tới n.

### Đo lượng công việc theo từng loại thao tác

Đếm số add trái, add phải, remove trái, remove phải trong một bản thử để quan sát ảnh hưởng của B và thứ tự zíc zắc. Sắp xếp trước rồi mới biết tổng số bước của chính lịch ấy; không suy từ số query rằng mỗi query chỉ dịch O(căn n) bước riêng lẻ.

Một chuyển có thể rất dài. Cận Mo được chứng minh cho **tổng dãy di chuyển**, không hứa mọi cặp query kề nhau gần nhau cùng một mức.

Ghi log chi tiết trên từng bước có thể chi phối thời gian chạy. Tách phiên bản ghi vết nhỏ khỏi phiên bản dùng để đánh giá lượng công việc ở giới hạn lớn.

## 19. Quy trình thiết kế một lời giải Mo

1. Xác nhận mảng tĩnh và cho phép đổi thứ tự xử lý truy vấn.
2. Chọn quy ước đoạn và chuyển chỉ số đầu vào một lần.
3. Viết thống kê của đoạn bằng tần suất hoặc trạng thái đủ thông tin.
4. Suy cả thêm và bớt, ghi rõ tần suất trước hay sau thay đổi.
5. Kiểm tra hai phía có cùng công thức hay cần bốn hàm theo hướng.
6. Nén các giá trị hoặc chọn cấu trúc tra tần suất có chi phí phù hợp.
7. Giữ biên rỗng khởi đầu và thứ tự di chuyển bảo đảm không remove ngoài đoạn.
8. Chọn B, sắp query theo khối, giữ id gốc.
9. Tính thời gian của sort, nén, tổng bước biên và việc đọc đáp án.
10. Đối chiếu query nhỏ, thử lịch đoạn rời nhau và dữ liệu trùng; sau đó kiểm tra các họ lớn có đáp án suy được.

Nếu đáp án sai nhưng tổng tần suất vẫn đúng độ dài, kiểm tra công thức thống kê hoặc việc add/remove nhầm vị trí có cùng giá trị. Nếu chỉ in sai thứ tự, kiểm tra answers[id] và vòng in cuối.

Nếu thời gian quá lớn, kiểm tra có đang quét lại đoạn để lấy đáp án, dùng map trong mọi bước biên hoặc chọn B không phù hợp với số query. Chỉ đổi comparator không loại được một chi phí O(V) còn nằm trong mỗi query.

Các mã và ca đối chiếu trong bài là thiết kế để tự luyện. Bài không khẳng định đã chạy chương trình, benchmark, bộ sinh ngẫu nhiên hay nhận một verdict AC từ hệ thống chấm.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Sắp truy vấn Mo có thay đổi đoạn được hỏi không?

**Gợi ý giải:** Không. Chỉ thay thứ tự tính; hai đầu và id được giữ. Answers phải được in lại theo thứ tự id gốc.

### Câu 2: Vì sao cùng một giá trị xuất hiện ba lần tạo ba cặp bằng nhau?

**Gợi ý giải:** Chọn hai trong ba chỉ số có `3*2/2=3` cách. Khi thêm lần thứ ba, nó tạo hai cặp mới với hai bản sao cũ, không chỉ một.

### Câu 3: Trong remove, vì sao mã giảm frequency trước rồi mới trừ khỏi equalPairs?

**Gợi ý giải:** Bỏ từ f bản sao làm mất f-1 cặp. Tần suất sau khi giảm chính là f-1, nên phép trừ dùng trực tiếp giá trị đó.

### Câu 4: Tại sao mở hai phía trước khi thu giúp tránh một lỗi với đoạn rời nhau?

**Gợi ý giải:** Nó làm đoạn trung gian chứa đủ các vị trí sẽ bị bỏ khi thu. Nếu thu trái vượt đầu phải cũ trước khi mở phải, có thể remove vị trí chưa từng nằm trong đoạn.

### Câu 5: Mọi add/remove đều O(1) thì Mo có thời gian O(Q log Q) không?

**Gợi ý giải:** Không. Ngoài sort còn tổng số bước dịch `O(QB+n²/B+n)`. Với B xấp xỉ căn n, thường có cận `O((n+Q)căn n)` cho phần dịch, cộng tiền xử lý và sắp xếp.

### Câu 6: Có thể dùng chung add cho hai phía khi đếm nghịch thế không?

**Gợi ý giải:** Không tự động. Thêm bên phải cần đếm phần tử cũ lớn hơn x; thêm bên trái cần đếm phần tử cũ nhỏ hơn x. Thống kê phụ thuộc thứ tự nên hai phía có ý nghĩa khác nhau.

### Câu 7: Nén x thành rank có được dùng rank thay trọng số x trong mọi công thức không?

**Gợi ý giải:** Không. Nén giữ quan hệ bằng nhau và thứ tự, không giữ giá trị số học. Nếu công thức có trọng số thật, cần giữ bảng ánh xạ để dùng lại đúng trọng số.

### Câu 8: Đổi B hoặc đảo lịch query có được làm đáp án của cùng đoạn thay đổi không?

**Gợi ý giải:** Không trong bài mảng tĩnh này. Chỉ số bước và thời gian được đổi. Đáp án đổi là dấu hiệu trạng thái không được cập nhật nhất quán hoặc id được giữ sai.

### Câu 9: Một query riêng có thể phải dịch O(n) bước dù đã sắp Mo không?

**Gợi ý giải:** Có. Bảo đảm của Mo là tổng số lần dịch trên cả lịch theo khối, không phải cận nhỏ giống nhau cho từng query riêng lẻ.

### Câu 10: Có cập nhật mảng giữa các query thì chỉ sắp theo l và r đã đủ chưa?

**Gợi ý giải:** Chưa. Cùng một đoạn ở hai thời điểm có thể có dữ liệu khác nhau. Cần mô hình hỗ trợ thời gian và áp dụng/hoàn tác thay đổi, hoặc một thuật toán khác phù hợp; mã Mo tĩnh không tự xử lý được.