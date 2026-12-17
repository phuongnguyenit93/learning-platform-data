# Chứng minh tính đơn điệu trước khi tìm kiếm nhị phân

Tìm kiếm nhị phân không chỉ dùng để tìm một giá trị trong mảng đã sắp xếp. Nó còn giúp tìm ngưỡng nhỏ nhất hoặc lớn nhất thỏa một điều kiện, miễn là các câu trả lời thay đổi theo một chiều đã biết.

Điểm cần chứng minh là: **khi thay đổi ngưỡng, vì sao một câu trả lời đúng không thể trở lại sai, hoặc một câu trả lời sai không thể trở lại đúng theo chiều đang xét?** Nếu chưa có lập luận này, thao tác chia đôi miền tìm kiếm có thể loại mất đáp án.

Một lời giải đầy đủ cần tách ba phần:

1. Điều kiện toán học có tính đơn điệu.
2. Hàm kiểm tra trong chương trình tính đúng điều kiện đó.
3. Khoảng tìm kiếm và cách cập nhật giữ lại đúng ngưỡng cần tìm.

Thiếu một phần vẫn có thể gây Wrong Answer dù mã có dạng vòng tìm kiếm nhị phân quen thuộc. Bài học dùng bài tìm thời gian sản xuất tối thiểu để nối cả ba phần, sau đó xét chiều tìm kiếm ngược và các phản ví dụ thường gặp.

## 1. Tính đơn điệu của một hàm điều kiện

### 1.1. Định nghĩa hàm trả lời đúng hoặc sai

Giả sử miền tìm kiếm là các số nguyên trong một khoảng. Với mỗi giá trị x, định nghĩa:

```text
P(x) = true nếu điều kiện cần kiểm tra được thỏa tại x,
       false trong trường hợp ngược lại.
```

Hàm P thường được gọi là hàm điều kiện hoặc hàm quyết định. Trong chương trình, nó có thể được cài bằng `check`, `feasible` hoặc một tên thể hiện ý nghĩa bài toán.

Muốn tìm giá trị nhỏ nhất làm P đúng bằng một lần chuyển ngưỡng, cần dạng:

```text
false false ... false true true ... true
```

Điều phải chứng minh là:

```text
Nếu x ≤ y và P(x) = true thì P(y) = true.
```

Mệnh đề tương đương hữu ích khi loại miền là:

```text
Nếu P(y) = false thì P(x) = false với mọi x ≤ y.
```

Hai mệnh đề nói cùng một tính chất theo hai cách. Chúng giải thích vì sao một kết quả tại điểm giữa cho phép loại cả một phía.

### 1.2. Chiều ngược lại

Nếu miền câu trả lời có dạng:

```text
true true ... true false false ... false,
```

thì thường cần tìm giá trị lớn nhất làm P đúng. Khi ấy chứng minh:

```text
Nếu x ≤ y và P(y) = true thì P(x) = true.
```

Ví dụ, yêu cầu các vị trí được chọn cách nhau ít nhất D thường khó hơn khi D tăng. Nếu làm được với một khoảng cách lớn, cùng các vị trí ấy cũng thỏa khoảng cách nhỏ hơn.

Không có quy tắc “true thì luôn giảm biên phải”. Cách cập nhật phụ thuộc chiều đơn điệu, mục tiêu tìm đầu tiên hay cuối cùng và bất biến của biến thể tìm kiếm.

### 1.3. Không bắt buộc phải có cả hai loại câu trả lời

Một hàm hằng toàn true hoặc toàn false vẫn đơn điệu. Nhưng kết quả tìm ngưỡng cần được xử lý theo hợp đồng của bài:

- Toàn true trong khoảng: giá trị đầu hoặc cuối khoảng có thể là đáp án tùy mục tiêu.
- Toàn false trong khoảng: có thể không có đáp án, hoặc khoảng được chọn chưa bao phủ miền cần xét.

Trước khi dùng một đoạn mã trả về biên cuối cùng, phải biết có bảo đảm tồn tại ngưỡng đúng hay có giá trị đánh dấu trường hợp không tồn tại.

## 2. Chứng minh bằng cách giữ lại một phương án làm chứng

### 2.1. Câu hỏi “khó hơn hay dễ hơn” phải được cụ thể hóa

Trực giác như “có nhiều thời gian hơn thì dễ hơn” có ích để đề xuất tính đơn điệu. Để thành chứng minh, hãy chỉ ra vì sao một phương án ở ngưỡng nhỏ vẫn hợp lệ ở ngưỡng lớn.

Một mẫu lập luận:

```text
Giả sử x ≤ y và có phương án hợp lệ tại x.
Dùng lại chính phương án ấy tại y.
Kiểm tra từng điều kiện và thấy chúng vẫn được thỏa.
Suy ra có phương án hợp lệ tại y.
```

Đối với giới hạn trên về chi phí, tăng ngân sách thường giữ được phương án cũ. Đối với giới hạn dưới về chất lượng, tăng yêu cầu thường làm tập phương án nhỏ đi. Tuy nhiên, phải đọc đúng điều kiện và loại lượng từ trong đề.

### 2.2. Định nghĩa tập phương án giúp nhìn rõ hơn

Gọi F(x) là tập phương án hợp lệ tại x. Nếu chứng minh được:

```text
x ≤ y ⇒ F(x) là tập con của F(y),
```

thì điều kiện “F(x) không rỗng” có dạng false rồi true.

Nếu quan hệ tập con đi ngược lại, điều kiện tồn tại có dạng true rồi false.

Không cần liệt kê cả tập trong chương trình. Cách biểu diễn này giúp phân biệt các bài giống về câu chuyện nhưng khác về điều kiện, chẳng hạn chi phí **không vượt** B và chi phí **đúng bằng** B.

## 3. Ví dụ chính: thời gian sản xuất tối thiểu

### 3.1. Đề bài và các giả thiết

Có n máy. Máy thứ i cần đúng `tᵢ` đơn vị thời gian để hoàn thành một sản phẩm. Mọi máy bắt đầu từ thời điểm 0, hoạt động độc lập, không có sản phẩm sẵn và có thể liên tục làm sản phẩm tiếp theo ngay sau sản phẩm trước.

Hãy tìm thời điểm nguyên nhỏ nhất T mà tổng số sản phẩm đã hoàn thành của tất cả máy **ít nhất bằng G**.

Dữ kiện:

- `1 ≤ n ≤ 200 000`.
- `1 ≤ tᵢ ≤ 10⁹`.
- `1 ≤ G ≤ 10⁹`.
- Thời gian hoàn thành được tính cả tại đúng thời điểm T.
- Sản phẩm đang làm dở chưa được tính.
- Đầu vào có một bộ dữ liệu: dòng đầu là `n G`, tiếp theo là n giá trị `tᵢ`.
- Đầu ra chỉ là thời gian nhỏ nhất, không cần in lịch sản xuất.

Ví dụ:

```text
Input
3 5
2 3 7

Output
6
```

Tại T = 5, các máy làm được `2+1+0=3` sản phẩm. Tại T = 6, số sản phẩm là `3+2+0=5`.

### 3.2. Xây dựng hàm quyết định

Máy có chu kỳ `tᵢ` hoàn thành sản phẩm vào các thời điểm:

```text
tᵢ, 2tᵢ, 3tᵢ, ...
```

Số sản phẩm hoàn thành không muộn hơn T là:

```text
floor(T / tᵢ).
```

Do các máy độc lập, tổng là:

```text
S(T) = Σ floor(T / tᵢ).
```

Định nghĩa:

```text
P(T) = [S(T) ≥ G].
```

Dấu `≥` đến trực tiếp từ yêu cầu ít nhất G sản phẩm. Không được tự đổi thành `=` chỉ vì muốn tìm thời điểm đạt mục tiêu.

### 3.3. Chứng minh đơn điệu

Xét hai thời điểm nguyên `T₁ ≤ T₂`. Với mọi máy i, vì `tᵢ > 0`:

```text
floor(T₁ / tᵢ) ≤ floor(T₂ / tᵢ).
```

Cộng theo mọi máy:

```text
S(T₁) ≤ S(T₂).
```

Nếu `P(T₁)` đúng, ta có `S(T₁) ≥ G`, nên:

```text
S(T₂) ≥ S(T₁) ≥ G.
```

Vì vậy `P(T₂)` cũng đúng. Hàm điều kiện có dạng false rồi true; có thể tìm thời điểm đúng đầu tiên.

Cũng có thể giải thích bằng phương án làm chứng: những sản phẩm đã hoàn thành tại `T₁` vẫn là sản phẩm hoàn thành không muộn hơn `T₂`. Không có điều kiện nào buộc sản phẩm mất đi khi thời gian tăng.

### 3.4. Hàm không tăng nghiêm ngặt vẫn dùng được

Có những thời điểm không máy nào hoàn thành thêm sản phẩm, nên S(T) có thể giữ nguyên. Cũng có những thời điểm nhiều máy cùng hoàn thành, nên S(T) nhảy nhiều đơn vị.

Tìm kiếm ngưỡng chỉ cần không giảm, không yêu cầu mỗi lần tăng T đều tăng sản lượng. Trên mẫu:

| T | Các số lượng theo máy | S(T) | P(T) |
|---:|---|---:|---|
| 0 | `0,0,0` | 0 | false |
| 1 | `0,0,0` | 0 | false |
| 2 | `1,0,0` | 1 | false |
| 3 | `1,1,0` | 2 | false |
| 4 | `2,1,0` | 3 | false |
| 5 | `2,1,0` | 3 | false |
| 6 | `3,2,0` | 5 | true |
| 7 | `3,2,1` | 6 | true |

Sản lượng bỏ qua giá trị 4 ở đoạn thời gian này không ảnh hưởng đến câu hỏi ít nhất 5.

## 4. Hàm kiểm tra đúng không chỉ là công thức đúng

### 4.1. Tổng toán học có thể lớn hơn kiểu số

Với giới hạn của ví dụ, thời gian thử có thể lên tới `10¹⁸`. Nếu có nhiều máy chu kỳ 1, tổng `Σ(T/tᵢ)` có thể lớn hơn miền số nguyên có dấu 64 bit, dù thời gian và mục tiêu riêng lẻ vẫn vừa kiểu đó.

Nếu cộng trực tiếp rồi bị tràn, chương trình có thể trả false tại thời gian lớn sau khi đã trả true ở thời gian nhỏ. Đó là lỗi cài đặt làm hàm kiểm tra không còn biểu diễn điều kiện toán học đã chứng minh.

Trong C++, tràn số nguyên có dấu là hành vi không xác định. Không dựa vào giả định rằng tổng chắc chắn quay vòng theo một công thức cố định.

### 4.2. Chỉ cần biết đã đủ G hay chưa

Một cách tránh cộng quá lớn là giữ số sản phẩm còn thiếu:

```text
need = G
Với mỗi máy:
    made = T / tᵢ
    nếu made ≥ need: trả true
    ngược lại: need -= made
Trả false.
```

Bất biến trước mỗi máy:

> Nếu hàm chưa trả về, need dương và bằng số sản phẩm còn thiếu sau khi tính các máy đã xét.

Nếu máy hiện tại làm đủ phần còn thiếu, tổng sản lượng đã đạt mục tiêu nên có thể dừng. Nếu chưa đủ, phép trừ giữ đúng bất biến. Không cần tính sản lượng dư sau thời điểm đã đạt G.

Với các cận đã nêu, `T/tᵢ` không vượt `10¹⁸`, còn need luôn trong `1..G` trong quá trình chưa trả về. Các biến này vừa số nguyên có dấu 64 bit trên môi trường C++ thông dụng.

### 4.3. Chứng minh hàm kiểm tra riêng với chứng minh đơn điệu

Hai kết luận khác nhau:

- Công thức P(T) đơn điệu vì sản lượng không giảm theo T.
- Đoạn mã trả đúng P(T) vì đếm chính xác số hoàn thành và dừng khi đủ mục tiêu.

Một hàm tham lam sai có thể tình cờ cũng đơn điệu nhưng kiểm tra một điều kiện khác. Ngược lại, một điều kiện toán học đơn điệu có thể bị cài sai do tràn số hoặc chia sai thời điểm.

Vì vậy, không dùng câu “hàm check đơn điệu” để bỏ qua yêu cầu chứng minh nó trả lời đúng bài toán quyết định.

## 5. Chọn cận có thể chứng minh

### 5.1. Cận dưới và cận trên

Có thể đặt:

```text
low = 0
high = min(tᵢ) × G.
```

- Thời gian không âm nên đáp án không nhỏ hơn 0.
- Chỉ cần máy nhanh nhất làm G sản phẩm thì đã đủ mục tiêu, nên high chắc chắn khả thi.
- Theo giới hạn, tích không vượt `10⁹ × 10⁹ = 10¹⁸`, vừa số nguyên có dấu 64 bit trên môi trường đang xét.

Không cần high là cận chặt nhất. Nó cần hữu hạn, tính được an toàn và bảo đảm chứa đáp án.

Cận dưới low không bắt buộc là một ngưỡng sai trong biến thể đoạn đóng này. Nó chỉ cần không lớn hơn đáp án. Riêng G dương nên P(0) sai, nhưng vòng tìm kiếm không dựa vào việc low luôn sai.

### 5.2. Không chọn số lớn tùy ý

Đặt high bằng một hằng số “rất lớn” có thể gây hai vấn đề:

- Hằng số vẫn nhỏ hơn đáp án của một ca hợp lệ.
- Hằng số hoặc phép tính trong hàm kiểm tra vượt miền kiểu số.

Trong bài khác, nếu chưa có cận trên trực tiếp, có thể cân nhắc nhân đôi cận đến khi gặp ngưỡng khả thi. Tuy nhiên, phải xử lý khả năng không có đáp án và tràn khi nhân đôi. Việc mở rộng cận cũng cần điều kiện dừng có căn cứ, không thay thế được bước hiểu miền đáp án.

## 6. Chứng minh vòng tìm kiếm giá trị đúng đầu tiên

### 6.1. Bất biến của đoạn đóng

Duy trì:

```text
Đáp án nhỏ nhất nằm trong [low, high].
high là một ngưỡng khả thi.
```

Khi `low < high`, đặt:

```text
mid = low + (high - low) / 2.
```

- Nếu P(mid) đúng, đáp án nhỏ nhất không thể lớn hơn mid. Đặt `high = mid` vẫn giữ đáp án và một cận trên khả thi.
- Nếu P(mid) sai, mọi T ≤ mid cũng sai theo tính đơn điệu. Đặt `low = mid+1` loại đúng một phần miền không chứa đáp án.

Khi `low < high`, mid nhỏ hơn high. Vì vậy cập nhật một trong hai nhánh luôn làm khoảng ngắn hơn. Khi hai cận bằng nhau, giá trị duy nhất còn lại là đáp án.

### 6.2. Truy vết trên ví dụ

Dãy chu kỳ `[2,3,7]`, G = 5 có cận ban đầu `[0,10]`:

| low | high | mid | P(mid) | Khoảng sau cập nhật |
|---:|---:|---:|---|---|
| 0 | 10 | 5 | false | `[6,10]` |
| 6 | 10 | 8 | true | `[6,8]` |
| 6 | 8 | 7 | true | `[6,7]` |
| 6 | 7 | 6 | true | `[6,6]` |

Đáp án là 6. Hai kiểm tra cuối cùng cho lời giải thích trực tiếp: tại 6 đủ sản phẩm; mọi thời điểm không lớn hơn 5 đều chưa đủ.

### 6.3. Ba tính chất khác nhau đã được sử dụng

1. Cận trên có một ngưỡng đúng, nên đáp án tồn tại trong khoảng.
2. Tính đơn điệu cho phép loại cả một phía khi kiểm tra mid.
3. Cập nhật biên làm khoảng ngắn đi và giữ bất biến.

Nếu viết `low = mid` ở nhánh sai của biến thể này, khoảng có thể không đổi khi hai cận kề nhau. Dù P đơn điệu, chương trình vẫn có thể lặp mãi. Chứng minh đơn điệu không tự chứng minh vòng lặp kết thúc.

## 7. Cài đặt C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

bool enough(const vector<long long>& cycle,
            long long goal, long long time) {
    long long need = goal;
    for (long long duration : cycle) {
        long long made = time / duration;
        if (made >= need) {
            return true;
        }
        need -= made;
    }
    return false;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long goal;
    cin >> n >> goal;

    vector<long long> cycle(n);
    long long fastest = 1000000000LL;
    for (long long& duration : cycle) {
        cin >> duration;
        fastest = min(fastest, duration);
    }

    long long low = 0;
    long long high = fastest * goal;

    while (low < high) {
        long long mid = low + (high - low) / 2;
        if (enough(cycle, goal, mid)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    cout << low << '\n';
    return 0;
}
```

Mã dựa vào các bảo đảm n và G dương, chu kỳ máy dương. Nếu một phiên bản khác cho phép G = 0, thời gian đáp án là 0; hàm kiểm tra cần được định nghĩa để P(T) luôn đúng cho mục tiêu đó. Không tự dùng nguyên các giả thiết của phiên bản này cho một đề khác.

### Phân tích tài nguyên

Một lần kiểm tra tốn `O(n)` thời gian trong trường hợp xấu nhất. Với cận trên U ban đầu, tổng thời gian là:

```text
O(n × (1 + log(U+1))).
```

Với U ≤ `10¹⁸`, số lượt chia đôi không quá khoảng 60. Ở n tối đa, quy mô phần kiểm tra đầy đủ không quá khoảng 12 triệu lượt xét máy. Đây là số lượt theo mô hình, không phải thời gian chạy đã được đo hoặc bảo đảm theo giây.

Dãy chu kỳ cần `O(n)` bộ nhớ; hàm kiểm tra chỉ dùng `O(1)` bộ nhớ phụ. Thời gian đọc và tính cận là `O(n)`.

## 8. Chiều ngược: tìm khoảng cách lớn nhất còn khả thi

### 8.1. Mô hình và điều kiện

Cho n vị trí trên một đường thẳng và số k, với `2 ≤ k ≤ n`. Chọn k vị trí sao cho khoảng cách nhỏ nhất giữa hai vị trí được chọn lớn nhất. Mỗi vị trí đầu vào dùng tối đa một lần.

Với một số nguyên D ≥ 0, đặt:

```text
Q(D) = có thể chọn k vị trí mà mọi khoảng cách
       giữa các cặp được chọn đều ít nhất D.
```

Nếu D₂ ≥ D₁ và Q(D₂) đúng, giữ nguyên các vị trí đã chọn. Mọi khoảng cách ít nhất D₂ cũng ít nhất D₁. Suy ra Q(D₁) đúng.

Vậy Q có chiều true rồi false; mục tiêu là D đúng cuối cùng.

### 8.2. Hàm kiểm tra vẫn cần lập luận riêng

Sau khi sắp xếp tọa độ, một hàm kiểm tra thường chọn vị trí sớm nhất, rồi luôn chọn vị trí đầu tiên cách vị trí vừa chọn ít nhất D.

Cơ sở tham lam: so với một phương án hợp lệ bất kỳ, vị trí đầu của tham lam không nằm bên phải vị trí đầu của phương án kia. Nếu vị trí thứ j của tham lam không nằm bên phải vị trí thứ j của phương án kia, thì vị trí thứ j+1 của phương án kia vẫn đủ xa so với vị trí thứ j của tham lam. Tham lam chọn ứng viên hợp lệ đầu tiên nên vị trí thứ j+1 của nó cũng không nằm bên phải vị trí tương ứng kia.

Theo quy nạp, nếu tồn tại cách chọn k vị trí, tham lam không thể hết lựa chọn sớm hơn. Đây là chứng minh hàm kiểm tra đúng. Nó khác với chứng minh Q đơn điệu bằng cách giữ lại phương án.

### 8.3. Một biến thể biên đúng và biên sai

Có thể đặt:

```text
low = 0                  // biết là khả thi
high = maxPosition - minPosition + 1  // biết là không khả thi
```

D = 0 khả thi vì k ≤ n. Ngưỡng lớn hơn toàn bộ khoảng trải tọa độ không thể thỏa khi phải chọn ít nhất hai vị trí. Các phép tính khoảng trải phải dùng kiểu đủ rộng theo miền tọa độ.

Duy trì low đúng và high sai:

```text
while high - low > 1:
    mid = low + (high - low) / 2
    nếu Q(mid) đúng:
        low = mid
    ngược lại:
        high = mid
trả low
```

Đây là một bất biến khác với tìm true đầu tiên trong đoạn đóng. Không thay dấu cập nhật giữa hai biến thể mà vẫn giữ nguyên điều kiện dừng.

Với các vị trí `[0,4,7,10]`, k = 3, D = 4 khả thi bằng `0,4,10`; D = 5 không khả thi. Giá trị tối ưu là 4.

## 9. Những hàm điều kiện không được tự giả định là đơn điệu

### 9.1. “Đúng bằng” thường khác “ít nhất”

Với hai máy chu kỳ 2 và 3, yêu cầu G = 2:

| T | S(T) | S(T) bằng đúng 2? | S(T) ít nhất 2? |
|---:|---:|---|---|
| 2 | 1 | false | false |
| 3 | 2 | true | true |
| 4 | 3 | false | true |

Điều kiện bằng đúng có thể chuyển false → true → false. Không thể dùng nó trong vòng tìm true đầu tiên theo giả thiết false rồi true.

Cũng không được chỉ thay dấu bằng thành dấu ≥ cho bất kỳ bài nào để có đơn điệu. Sự thay đổi phải giữ đúng yêu cầu cần tối ưu. Trong bài sản xuất, đề đã hỏi ít nhất; với một bài yêu cầu số lượng chính xác và không cho phép bỏ phần dư, ngữ nghĩa có thể khác.

### 9.2. Tham số đã sắp theo thứ tự chưa đủ

Cho dãy `[1,2,4]` và định nghĩa:

```text
R(L) = tồn tại đoạn liên tiếp có đúng L phần tử và tổng đúng 3.
```

Ta có:

```text
R(1) = false
R(2) = true   // đoạn [1,2]
R(3) = false.
```

Miền L là các độ dài tăng dần và mọi phần tử đều dương, nhưng điều kiện vẫn không có một lần chuyển theo một chiều. Không được nhị phân theo L chỉ vì đang tìm một độ dài.

Muốn dùng một điều kiện khác như “có đáp án độ dài ít nhất L”, phải thiết kế và chứng minh hàm kiểm tra tương ứng, đồng thời phân tích liệu kiểm tra ấy có thực sự dễ hơn bài ban đầu hay không.

### 9.3. Chuyển động theo thời gian không luôn làm dễ hơn

Nếu mục tiêu là “mọi người phải có mặt cùng lúc” hoặc “vật thể nằm trong một vùng tại đúng thời điểm T”, phương án ở thời điểm sớm chưa chắc còn đúng khi T tăng. Câu chuyện có từ “thời gian” không tự tạo tính đơn điệu.

Cần tìm quan hệ giữ được phương án hoặc chứng minh trực tiếp bất đẳng thức. Nếu không có, tìm phản ví dụ nhỏ trước khi chọn tìm kiếm nhị phân.

### 9.4. Hàm kiểm tra thay đổi dữ liệu giữa các lần gọi

Một hàm kiểm tra có thể đúng khi chạy trên trạng thái ban đầu nhưng sai khi lần gọi sau dùng dữ liệu đã bị lần gọi trước sửa. Khi đó kết quả phụ thuộc lịch sử gọi, không còn chỉ là P(x).

Tìm kiếm nhị phân thử các ngưỡng theo thứ tự không đơn giản là tăng dần. Vì vậy, các bộ đếm, mảng trạng thái hoặc mô phỏng trong `check` phải được khởi tạo lại hoặc quản lý theo cách đã chứng minh đúng cho mọi thứ tự gọi.

Trong cài đặt sản xuất, dãy chu kỳ chỉ được đọc và các biến need, made đều cục bộ, nên hàm là phép kiểm tra độc lập cho mỗi T.

## 10. Kiểm thử hỗ trợ chứng minh

### 10.1. Kiểm tra ngưỡng sát đáp án

Với một đáp án nguyên A cho bài tìm true đầu tiên, cần có:

```text
P(A) = true
P(A-1) = false, nếu A-1 nằm trong miền.
```

Với bài tìm true cuối cùng, kiểm tra P(A) đúng và P(A+1) sai khi nằm trong miền.

Điều này chỉ xác nhận vị trí chuyển của hàm kiểm tra đang dùng. Nếu hàm kiểm tra sai bài toán, hai điều kiện vẫn có thể cùng đúng. Cần giữ việc đối chiếu ngữ nghĩa riêng.

### 10.2. Ca độc lập cho bài sản xuất

| Chu kỳ máy | G | Thời gian đúng | Điều cần kiểm tra |
|---|---:|---:|---|
| `[5]` | 1 | 5 | Không có sản phẩm sẵn tại 0 |
| `[5]` | 3 | 15 | Một máy, đáp án bằng cận trên |
| `[2,3,7]` | 5 | 6 | Tổng có thể nhảy nhiều đơn vị |
| `[2,2]` | 3 | 4 | Sản lượng vượt G vẫn được chấp nhận |
| `[1,100]` | 3 | 3 | Không cần mọi máy đều đã làm xong sản phẩm |
| `[1000000000]` | 1000000000 | 1000000000000000000 | Cận lớn và phép nhân kiểu rộng |

Ngoài ra, có thể gọi hàm `enough` tại T = `10¹⁸` trên nhiều máy chu kỳ 1, với G trong giới hạn, để kiểm tra việc không cộng tổng quá lớn. Đây là kiểm tra hàm riêng; không phải thời điểm tối ưu của đầu vào đó.

### 10.3. Đối chiếu trên miền nhỏ

Với chu kỳ và G nhỏ, tính trực tiếp S(T) cho T từ 0 tăng dần tới một cận đã biết khả thi. Thời điểm đầu tiên đủ G là đáp án đối chứng.

So sánh với tìm kiếm nhị phân trên cùng đầu vào. Có thể kiểm tra thêm dãy kết quả P(0), P(1), … để tìm trường hợp true rồi lại false. Một trường hợp như vậy chứng tỏ có lỗi trong định nghĩa hoặc cài đặt nếu bài đã được chứng minh đơn điệu.

Tuy nhiên, kiểm tra nhiều ngưỡng mà không thấy đảo chiều không chứng minh tính đơn điệu trên toàn miền. Chứng minh phải đến từ cấu trúc bài toán; kiểm thử giúp tìm lỗi trong việc chuyển cấu trúc đó sang mã.

## 11. Bài tập tự đối chiếu

1. Vì sao cùng một phương án hợp lệ ở ngân sách B có thể chứng minh tính đơn điệu khi tăng B, nếu điều kiện chi phí là không vượt ngân sách?
2. Hàm P(x) toàn false trên một khoảng có phải đơn điệu không? Có luôn trả được một ngưỡng đúng trong khoảng ấy không?
3. Trong bài sản xuất, vì sao `S(T) == G` không thể thay cho `S(T) >= G`?
4. Chứng minh P đơn điệu có đủ để kết luận một hàm tham lam `check` tính đúng P không?
5. Vì sao tổng sản lượng có thể tràn dù T và G đều vừa số nguyên có dấu 64 bit?
6. Với chu kỳ `[3,5]`, G = 4, hãy tính đáp án và kiểm tra ngưỡng ngay trước nó.
7. Nếu tìm D lớn nhất còn khả thi, tại sao một kết quả đúng ở D không cho phép tự kết luận các D lớn hơn cũng đúng?
8. Nếu một bài cho phép G = 0, cần sửa hoặc xác định lại phần nào trong hàm kiểm tra sản xuất?

### Gợi ý đối chiếu

1. Chi phí phương án không đổi và vẫn không vượt B lớn hơn; tập phương án không bị thu hẹp khi tăng ngân sách.
2. Có đơn điệu, nhưng không có ngưỡng đúng trong khoảng đó. Cần bảo đảm tồn tại hoặc quy tắc trả kết quả không có đáp án.
3. Sản lượng có thể nhảy qua G hoặc tăng vượt G về sau; điều kiện bằng đúng không có dạng false rồi true và cũng không đúng yêu cầu ít nhất.
4. Không. Cần chứng minh `check` trả đúng điều kiện tồn tại, không chỉ chứng minh điều kiện toán học có tính đơn điệu.
5. Tổng cộng qua nhiều máy có thể lớn hơn nhiều từng số hạng. Chỉ cần biết đạt G nên có thể dừng hoặc giữ lượng còn thiếu để tránh cộng phần dư quá lớn.
6. T = 8 có `2+1=3` sản phẩm, T = 9 có `3+1=4`; đáp án là 9.
7. Tăng yêu cầu khoảng cách làm bài khó hơn. Chiều đúng là làm được ở D lớn thì cũng làm được ở D nhỏ.
8. P(T) phải đúng với mọi T không âm vì đã đủ 0 sản phẩm. Có thể trả true ngay khi goal bằng 0 và trả đáp án thời gian 0; không giữ bất biến need dương của phiên bản G ≥ 1 mà không điều chỉnh.

Trước một vòng tìm kiếm nhị phân, hãy viết trọn câu “nếu làm được tại x thì cũng làm được tại … vì …”. Sau đó xác nhận hàm kiểm tra đúng, cận có căn cứ và mỗi nhánh cập nhật giữ bất biến. Chuỗi lập luận ấy mới là lý do thuật toán có thể loại một nửa miền mà không mất đáp án.