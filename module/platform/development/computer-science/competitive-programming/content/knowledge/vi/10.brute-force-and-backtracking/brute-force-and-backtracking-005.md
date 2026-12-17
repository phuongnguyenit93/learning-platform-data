# Sử dụng cận trong nhánh cận và đánh giá tính an toàn của cắt tỉa

Trong một bài tối ưu, quay lui có thể gặp rất nhiều cấu hình chưa hoàn chỉnh. Nhánh cận giảm công việc bằng cách ước lượng **kết quả tốt nhất mà một nhánh còn có thể đạt**, rồi bỏ nhánh nếu ngay ước lượng lạc quan ấy cũng không cải thiện được nghiệm đang có.

Điểm quan trọng không phải một công thức cận có vẻ gần đáp án, mà là **chiều bất đẳng thức của nó có luôn đúng không**. Một cận quá lỏng thường chỉ làm chạy chậm; một cận quá thấp trong bài tối đa hóa có thể loại mất lời giải tối ưu.

Bài học dùng ba lô 0/1 để thiết kế hai cận trên, chứng minh tính an toàn và cài đặt bằng số nguyên chính xác. Qua đó, bạn sẽ phân biệt cận với nghiệm khả thi, thứ tự thử với điều kiện cắt và mục tiêu tìm giá trị với mục tiêu đếm mọi nghiệm tối ưu.

## 1. Nghiệm đang có và cận của nhánh là hai đại lượng khác nhau

### 1.1. Với bài tối đa hóa

Gọi:

- best là giá trị của một nghiệm khả thi đã biết.
- OPT(node) là giá trị tốt nhất có thể đạt khi hoàn thiện trạng thái tại một nút.
- U(node) là cận trên đã chứng minh, nghĩa là `OPT(node) ≤ U(node)`.

Khi chỉ cần giá trị tối ưu hoặc một nghiệm bất kỳ đạt giá trị đó, có thể cắt nếu:

```text
U(node) ≤ best.
```

Lý do: mọi hoàn thiện của nhánh có giá trị không lớn hơn U, mà U không lớn hơn một nghiệm đã có. Nhánh không thể cải thiện đáp án.

Tính an toàn cần cả hai điều kiện:

1. best thật sự đến từ nghiệm hợp lệ.
2. U thật sự không nhỏ hơn tối ưu của nhánh.

Nếu best là một con số phỏng đoán chưa đạt được hoặc U được tính sai chiều, phép cắt không còn căn cứ.

### 1.2. Với bài tối thiểu hóa

Chiều đổi lại. best là giá trị của một nghiệm khả thi, còn L(node) phải thỏa:

```text
L(node) ≤ OPT(node).
```

Nếu `L(node) ≥ best`, nhánh không thể cải thiện giá trị nhỏ nhất đang có và có thể bị cắt cho mục tiêu chỉ tìm giá trị hoặc một nghiệm tối ưu.

Đừng dùng cùng một dấu cho mọi bài. Hãy viết trực tiếp chuỗi bất đẳng thức giữa các hoàn thiện, cận và nghiệm đã biết trước khi đưa điều kiện vào mã.

### 1.3. Cận lạc quan khác với một phương án thực hiện được

Cận có thể được tạo bằng cách nới lỏng ràng buộc. Nó có thể mô tả một giá trị mà bài gốc không đạt được, nhưng phải ở phía lạc quan phù hợp.

Trong ba lô 0/1, cho phép lấy một phần vật có thể làm tổng giá trị cao hơn việc chỉ lấy nguyên vật. Kết quả phân số là cận trên của bài 0/1, không phải một nghiệm 0/1 hợp lệ để gán vào best.

Một nghiệm tham lam lấy nguyên vật có thể cung cấp best ban đầu nếu nó hợp lệ. Nhưng nếu chưa chứng minh tối ưu, giá trị ấy không tự là cận trên dùng để loại các nhánh khác.

## 2. Mục tiêu đầu ra quyết định được phép cắt tới đâu

### 2.1. Dấu bằng và việc đếm nghiệm

Nếu chỉ in giá trị tối ưu, một nhánh có U=best không thể tăng đáp án, nên cắt được.

Nếu cần **đếm mọi nghiệm tối ưu**, nhánh ấy có thể chứa các nghiệm khác cũng đạt best. Cắt nó sẽ làm thiếu số lượng. Khi ấy không thể dùng nguyên điều kiện `U≤best`; tối thiểu phải giữ nhánh có khả năng bằng best, đồng thời thiết kế lại cách cập nhật số nghiệm.

Ví dụ có hai vật riêng biệt, mỗi vật trọng lượng 1, giá trị 5, sức chứa 1. Giá trị tối ưu là 5, nhưng có hai tập vị trí tối ưu. Tìm được một vật không cho phép bỏ mọi nhánh có cận 5 khi đang đếm.

### 2.2. Quy tắc hòa cũng là một mục tiêu

Nếu đề yêu cầu giá trị lớn nhất rồi chọn tập chỉ số theo thứ tự từ điển nhỏ nhất, nhánh có U=best vẫn có thể cải thiện tiêu chí thứ hai.

Cần chứng minh thêm một cận hoặc quan hệ thứ tự cho tiêu chí hòa nếu muốn cắt nhánh ấy. Không lấy tính đúng của bản chỉ in giá trị mở rộng tự động thành bản in phương án theo mọi quy tắc hòa.

Tương tự, việc có được dừng khi tìm một nghiệm phụ thuộc bài hỏi tồn tại, tối ưu hay liệt kê. Điều kiện cắt phải gắn với đúng hợp đồng đầu ra.

## 3. Đề bài ba lô 0/1 dùng xuyên suốt

Có n vật. Vật i có trọng lượng nguyên dương w[i] và giá trị nguyên không âm v[i]. Mỗi vật được chọn tối đa một lần. Chọn một tập sao cho tổng trọng lượng không vượt W và tổng giá trị lớn nhất.

Dữ kiện minh họa:

```text
1 ≤ n ≤ 30
1 ≤ w[i] ≤ 10⁹
0 ≤ v[i] ≤ 10⁹
0 ≤ W ≤ 10¹²
Được chọn tập rỗng, có giá trị 0.
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, W rồi n dòng w[i], v[i]. Đầu ra chỉ là tổng giá trị lớn nhất, không cần in tập vật, đếm nghiệm hay xử lý hòa theo chỉ số.

Ví dụ:

```text
Input
3 10
6 12
5 9
5 9

Output
18
```

Hai vật trọng lượng 5 cùng được chọn, tạo tổng 18. Chọn vật đầu có tỷ lệ giá trị/trọng lượng cao hơn chỉ đạt 12 nếu không còn chỗ lấy nguyên vật khác.

Các giới hạn ở đây phục vụ minh họa nhánh cận. Không có lời bảo đảm rằng phương pháp luôn hoàn thành trong một ngân sách thời gian ngắn chỉ vì n≤30; trường hợp xấu nhất vẫn có thể tăng theo hàm mũ và cần được đánh giá.

## 4. Trạng thái và một cận trên đơn giản

### 4.1. Cây chọn hoặc bỏ

Sau khi chọn một thứ tự xử lý vật, dùng:

```text
index         : vật tiếp theo cần quyết định
currentWeight : tổng trọng lượng đã chọn
currentValue  : tổng giá trị đã chọn.
```

Mọi vật trước index đã được quyết định. Mỗi nút hợp lệ có currentWeight≤W; nhánh chọn chỉ mở nếu còn đủ sức chứa, nhánh bỏ luôn có thể mở.

Tập đang chọn là một nghiệm khả thi vì được phép bỏ tất cả vật còn lại. Vì vậy có thể cập nhật best từ currentValue ngay tại nút, không nhất thiết chờ quyết định đủ n vật.

Nếu đề bắt buộc chọn một số vật hoặc đạt trọng lượng đúng bằng W, nhận xét này cần được xem lại. Đừng coi mọi cấu hình dở dang là một nghiệm của mọi bài tối ưu.

### 4.2. Bỏ qua sức chứa để tạo cận lạc quan

Đặt:

```text
suffixValue[index] = tổng giá trị các vật từ index tới n−1.
```

Mọi hoàn thiện chỉ chọn một số vật trong phần này. Vì giá trị không âm, tổng thêm không lớn hơn tổng tất cả giá trị còn lại:

```text
OPT(node) ≤ currentValue + suffixValue[index].
```

Đây là một cận trên an toàn. Nó có thể giả vờ lấy cả những vật quá nặng; đó là nới lỏng theo hướng làm kết quả lạc quan hơn, không làm mất một phương án hợp lệ.

Cận tính trong O(1) sau tiền xử lý suffix O(n). Nếu đã không vượt best, cắt ngay mà không cần tính một cận đắt hơn.

### 4.3. Một lỗi về dấu của giá trị

Nếu một bài cho giá trị âm, tổng mọi giá trị còn lại có thể nhỏ hơn tổng của một tập con tốt nhất. Ví dụ phần còn lại có giá trị 10 và −100; được phép bỏ vật âm thì có thể lấy thêm 10, không phải bị chặn bởi −90.

Khi đó cận trên bỏ qua sức chứa có thể dùng tổng các phần dương nếu mô hình cho phép bỏ tùy ý, nhưng phải chứng minh lại. Trong phiên bản này, v[i] không âm nên tổng suffix trực tiếp là phù hợp.

## 5. Cận chặt hơn bằng bài toán nới lỏng phân số

### 5.1. Nới lỏng điều kiện 0/1

Giữ nguyên phần vật đã quyết định và sức chứa còn lại. Với những vật chưa quyết định, tạm cho phép chọn một lượng từ 0 đến 1 của mỗi vật, giá trị và trọng lượng tỷ lệ với lượng chọn.

Mọi cách chọn nguyên vật của nhánh cũng là một phương án hợp lệ trong bài nới lỏng. Vì miền phương án được mở rộng:

```text
Tối ưu 0/1 của nhánh ≤ Tối ưu phân số của nhánh.
```

Nếu tính đúng tối ưu phân số, ta có một cận trên. Cận có thể lớn hơn đáp án nguyên, điều đó chỉ làm ít nhánh bị cắt hơn.

### 5.2. Vì sao lấy theo tỷ lệ giảm dần là tối ưu cho bản phân số?

Sắp vật theo tỷ lệ `v/w` giảm dần. Trong một phương án phân số, nếu còn lấy một lượng trọng lượng từ vật có tỷ lệ thấp trong khi vật tỷ lệ cao hơn chưa lấy hết, có thể chuyển lượng trọng lượng phù hợp sang vật tỷ lệ cao.

Sức chứa dùng không tăng, còn giá trị không giảm. Lặp phép chuyển, tồn tại một phương án tối ưu lấy đầy các vật tỷ lệ cao trước, sau đó lấy một phần của vật tiếp theo nếu cần.

Lập luận này dựa vào việc được chia vật thành phần. Nó không chứng minh tham lam tỷ lệ đúng cho bài 0/1. Ví dụ ba vật của đề đã cho thấy chọn nguyên vật theo tỷ lệ có thể kém tối ưu.

### 5.3. Tính cận tại một nút

Với phần vật còn lại đã sắp theo tỷ lệ giảm dần:

1. Bắt đầu bound=currentValue và remaining=W−currentWeight.
2. Nếu vật tiếp theo vừa remaining, lấy cả vật vào cận và trừ trọng lượng.
3. Với vật đầu tiên không vừa, lấy phần remaining/w của nó, cộng giá trị phân số rồi dừng.

Không cần tiếp tục những vật tỷ lệ thấp sau khi đã dùng hết sức chứa. Nếu mọi vật đều vừa, cận là tổng giá trị hiện tại cộng tất cả phần còn lại.

Trên ví dụ, cận ở gốc là:

```text
12 + 9×4/5 = 19,2.
```

Đáp án nguyên 18 không vượt cận này. Giá trị 19,2 không phải một tập vật hợp lệ của bài gốc và không được dùng làm best.

## 6. Giữ an toàn bằng số nguyên chính xác

### 6.1. Không cần so tỷ lệ bằng số thực

Vì trọng lượng dương:

```text
vA/wA > vB/wB
khi và chỉ khi
vA×wB > vB×wA.
```

Theo giới hạn, mỗi tích không vượt `10¹⁸`, vừa số nguyên có dấu 64 bit thông dụng. Có thể so bằng long long mà không tạo tỷ lệ double và không làm tròn thứ tự.

Nếu miền tăng làm tích vượt kiểu, cách so này phải đổi sang một biểu diễn hoặc phép so sánh đủ miền. Một phép nhân chéo quen thuộc không tự an toàn trên mọi ràng buộc.

### 6.2. Làm tròn cận phân số xuống khi mục tiêu là số nguyên

Gọi Ureal là tối ưu phân số và Z là giá trị tốt nhất của một cách chọn nguyên vật. Z là số nguyên và:

```text
Z ≤ Ureal
⇒ Z ≤ floor(Ureal).
```

Vì vậy **floor của cận trên phân số vẫn là cận trên cho mục tiêu nguyên**. Với Ureal=19,2, dùng Uinteger=19 là an toàn cho bài này.

Cách tính có phần nguyên cộng nhiều giá trị vật đầy đủ và nhiều nhất một phần phân số:

```text
bound = phần nguyên đã cộng
      + floor(v[i] × remaining / w[i]).
```

Không có sai số số thực trong phép chia nguyên không âm này. Đừng mở rộng lập luận floor sang một mục tiêu thực có thể nhận giá trị như 19,1; khi đó cận 19 sẽ thấp hơn một giá trị hợp lệ.

### 6.3. Vì sao tích của phần phân số vẫn vừa kiểu?

Chỉ đi vào bước phân số khi vật không vừa, nên:

```text
0 ≤ remaining < w[i] ≤ 10⁹.
```

Do v[i]≤`10⁹`, tích `v[i]×remaining` nhỏ hơn `10¹⁸`. Dù W có thể tới `10¹²`, không dùng cận W cho remaining tại phép nhân đặc biệt này; điều kiện nhánh cho một cận chặt hơn.

Giá trị nguyên cộng trong bound không vượt tổng giá trị n vật, tối đa `3×10¹⁰`. currentWeight và tổng trọng lượng tối đa cũng có cận vừa long long theo dữ kiện.

Đây là lý do phép tính an toàn. Chỉ khai báo bound kiểu long long mà bỏ qua kiểu và cận của tích trung gian chưa đủ.

### 6.4. Tránh biến một ước lượng thấp thành cận trên

Tính tỷ lệ bằng chia nguyên trước có thể mất phần giá trị cần giữ. Ví dụ coi tỷ lệ của vật trọng lượng 3, giá trị 5 là 1 rồi nhân với sức chứa 3 chỉ cho 3, thấp hơn giá trị lấy nguyên vật là 5.

Đó không phải một cận trên an toàn. Phải tính theo giá trị đầy đủ của những vật vừa, và phần phân số được tính từ tích trước phép chia theo công thức đã chứng minh.

Một sai số nhỏ làm cận thấp hơn thực tế có thể đủ để cắt mất nhánh tối ưu. Trong bài khác dùng số thực, cần phân tích cách giữ cận ở phía an toàn, không thêm một epsilon tùy ý rồi gọi là đã chứng minh.

## 7. Cài đặt nhánh cận C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
#include <utility>
using namespace std;

struct Item {
    long long weight;
    long long value;
    int originalIndex;
};

class Solver {
public:
    Solver(vector<Item> inputItems, long long inputCapacity)
        : items(std::move(inputItems)), capacity(inputCapacity) {
        sort(items.begin(), items.end(), [](const Item& a, const Item& b) {
            long long left = a.value * b.weight;
            long long right = b.value * a.weight;
            if (left != right) {
                return left > right;
            }
            return a.originalIndex < b.originalIndex;
        });

        const int n = static_cast<int>(items.size());
        suffixValue.assign(n + 1, 0);
        for (int i = n - 1; i >= 0; --i) {
            suffixValue[i] = suffixValue[i + 1] + items[i].value;
        }
    }

    long long solve() {
        best = 0;  // Tập rỗng là nghiệm khả thi của đề.
        search(0, 0, 0);
        return best;
    }

private:
    vector<Item> items;
    vector<long long> suffixValue;
    long long capacity;
    long long best = 0;

    long long upperBound(int index, long long weight,
                         long long value) const {
        long long remaining = capacity - weight;
        long long bound = value;
        const int n = static_cast<int>(items.size());

        for (int i = index; i < n; ++i) {
            if (items[i].weight <= remaining) {
                remaining -= items[i].weight;
                bound += items[i].value;
            } else {
                // remaining < weight[i], nên tích vừa miền đã phân tích.
                bound += items[i].value * remaining / items[i].weight;
                break;
            }
        }
        return bound;
    }

    void search(int index, long long weight, long long value) {
        best = max(best, value);
        const int n = static_cast<int>(items.size());
        if (index == n) {
            return;
        }

        // Cận rẻ trước, cận phân số sau.
        if (value + suffixValue[index] <= best) {
            return;
        }
        if (upperBound(index, weight, value) <= best) {
            return;
        }

        const Item& item = items[index];
        if (item.weight <= capacity - weight) {
            search(index + 1, weight + item.weight, value + item.value);
        }
        search(index + 1, weight, value);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long capacity;
    cin >> n >> capacity;

    vector<Item> items(n);
    for (int i = 0; i < n; ++i) {
        cin >> items[i].weight >> items[i].value;
        items[i].originalIndex = i;
    }

    Solver solver(std::move(items), capacity);
    cout << solver.solve() << '\n';
    return 0;
}
```

Header `<utility>` được include trực tiếp cho `std::move`, giúp phụ thuộc của bản mã rõ ràng thay vì dựa vào include gián tiếp của một phiên bản thư viện.

Mã trên chỉ tìm giá trị, đúng với điều kiện cắt bằng dấu ≤. Nó không lưu hay đếm mọi tập tối ưu. Nếu thêm dựng phương án, cần giữ lựa chọn tương ứng với một nghiệm thật và tính lại dữ liệu trạng thái.

Các trạng thái weight và value truyền theo giá trị nên không cần phép trừ hoàn tác ở cha. items và suffixValue không đổi khi tìm kiếm. best tổng hợp các nghiệm đã có, không hoàn tác theo nhánh.

## 8. Vì sao cắt nhánh trong mã không làm mất đáp án?

### 8.1. Bất biến trạng thái

Khi search được gọi:

- Mọi vật trước index đã được chọn hoặc bỏ đúng một lần.
- weight và value mô tả chính xác các vật đã chọn.
- weight≤capacity.
- best là giá trị của một tập hợp lệ đã gặp, gồm ít nhất tập rỗng.

Nhánh chọn kiểm tra sức chứa trước. Nhánh bỏ không thay tổng. index tăng 1 nên cây hữu hạn và mỗi tập có một chuỗi quyết định duy nhất.

### 8.2. Hai phép cắt

Cận suffix giả định lấy tất cả giá trị không âm còn lại, nên không thấp hơn mọi hoàn thiện hợp lệ.

Cận phân số mở rộng miền chọn nguyên sang cho chia vật, được tối ưu theo tỷ lệ đúng; lấy floor vẫn chặn trên các giá trị nguyên của bài gốc.

Nếu một cận không vượt best, mọi hoàn thiện của nhánh không thể cho giá trị lớn hơn best. Bỏ nhánh vì vậy không làm mất một đáp án tốt hơn cần tìm.

Cập nhật best từ value chỉ dùng một tập hợp lệ, không dùng giá trị phân số. Đây là điều giữ hai phía của phép so sánh đúng vai trò.

### 8.3. Sắp xếp và thứ tự thử không loại phương án

Bài chỉ quan tâm tập vật, không yêu cầu giữ quan hệ liên tiếp hoặc thứ tự đầu vào. Sắp theo tỷ lệ chỉ đổi thứ tự ra quyết định; mỗi vật vẫn được chọn hoặc bỏ một lần.

Thử chọn trước có thể tìm một nghiệm tốt sớm hơn, làm best tăng và cắt được thêm. Nó không được coi là lý do bỏ nhánh bỏ. Nếu cận chưa cho phép cắt, cả hai khả năng vẫn phải được xét.

Tiêu chí phụ originalIndex tạo một thứ tự nhất quán khi tỷ lệ bằng nhau. Nó không tự là quy tắc hòa của nghiệm vì đề không yêu cầu xuất tập.

## 9. Cận chặt hơn chưa chắc luôn nhanh hơn

### 9.1. Tính cả công việc tính cận

Cận suffix O(1), còn cận phân số trong cài đặt duyệt tối đa n−index vật, tức O(n) tại một nút.

Cây chọn/bỏ đầy đủ có O(2ⁿ) nút. Một cận xấu nhất an toàn cho phần tìm kiếm của cài đặt này là O(n2ⁿ), cộng sắp xếp O(n log n). Nhánh cận có thể giảm nhiều số nút ở dữ liệu thuận lợi nhưng không tự biến thành thuật toán đa thức.

Bộ nhớ O(n) cho vật, suffix và độ sâu đệ quy. Nếu giữ mọi nghiệm hoặc sao chép dữ liệu lớn tại từng nút, phải tính thêm.

### 9.2. Đo nút và thời gian cùng nhau

Trong công cụ cục bộ có thể ghi riêng:

- Số nút được thăm.
- Số nhánh bị cắt bởi tính không hợp lệ.
- Số nút bị cắt bởi cận suffix.
- Số nút bị cắt bởi cận phân số.
- Tổng thời gian xử lý và phạm vi đo.

Một cận có thể giảm nút nhưng mất thời gian tính nhiều hơn phần tiết kiệm. Chọn cận theo hiệu quả thực tế và giới hạn, sau khi tính đúng đã được xác nhận.

Không in log mọi nút trong phép đo rồi quy thời gian ấy cho bản không log. Các số thống kê phải được thu ngoài hợp đồng đầu ra của bài.

### 9.3. Tạo dữ liệu ít cắt được

Đừng chỉ đo ca có mọi vật vừa sức chứa, vì có thể đạt best và cắt rất sớm. Cần cân nhắc các trường hợp nhiều vật tương tự, nhiều tổ hợp gần nhau về giá trị và cận phân số cao hơn khá nhiều mọi phương án nguyên.

Không có một mẫu dữ liệu duy nhất chắc chắn là xấu nhất cho mọi chiến lược thứ tự và cận. Dùng phân tích cùng nhiều dạng hợp lệ, giữ seed và tệp đầu vào nếu sinh dữ liệu.

Nếu vẫn không đạt tài nguyên, xem lại tham số nhỏ của đề và các hướng khác như DP theo trọng lượng, theo tổng giá trị hoặc chia đôi tập. Không giảm cận thành một ước lượng thấp chỉ để làm cây nhỏ hơn.

## 10. Kiểm tra tính an toàn của cận một cách trực tiếp

### 10.1. Đối chiếu với bản không cắt trên miền nhỏ

Với n nhỏ, liệt kê mọi tập con và tìm giá trị tối ưu. So với nhánh cận trên cùng đầu vào.

Nếu lệch, thử tắt từng phép cắt có kiểm soát để định hướng. Việc tắt cận làm kết quả đúng gợi ý lỗi ở cận hoặc điều kiện sử dụng, nhưng vẫn cần xem trạng thái và phép tính cụ thể trước khi kết luận.

Bản không cắt cũng phải đúng kiểu số và mô hình 0/1. Hai lời giải cùng tính giá trị bằng int có thể cùng sai ở một miền số.

### 10.2. Kiểm tra cận tại một nút

Một công cụ mạnh hơn cho dữ liệu nhỏ là lấy trạng thái nút, liệt kê chính xác mọi cách hoàn thiện từ index, rồi xác định OPT(node). Kiểm tra:

```text
upperBound(node) ≥ OPT(node).
```

Nếu có một nút vi phạm, bạn có bằng chứng trực tiếp cận không an toàn, ngay cả khi best ở ca đó chưa đủ lớn để gây cắt sai cuối cùng.

Cần đưa cùng phần vật còn lại, weight, value và capacity tới công cụ đối chứng. Không dùng tối ưu của toàn bài để so với cận của một nhánh đã cố định nhiều quyết định khác.

### 10.3. Các ca độc lập có mục đích

| Dữ liệu | Đáp án | Điều cần kiểm tra |
|---|---:|---|
| W=0, mọi trọng lượng dương | 0 | Tập rỗng và sức chứa bằng 0 |
| Một vật (w=3,v=5), W=3 | 5 | Lấy đầy vật, không dùng tỷ lệ chia nguyên sai |
| Một vật (w=3,v=5), W=2 | 0 | Cận phân số không phải nghiệm nguyên |
| Ba vật (6,12),(5,9),(5,9), W=10 | 18 | Tham lam tỷ lệ không tối ưu 0/1 |
| Hai vật (1,5),(1,5), W=1 | 5 | Có nhiều nghiệm bằng nhau, nhưng chỉ hỏi giá trị |
| Hai vật (1,0),(2,0), W=3 | 0 | Giá trị 0 và cận bằng best |
| Ba vật (1,10⁹), W=3 | 3000000000 | Tổng vượt 32 bit |

Với hàng cuối, có ba vật riêng cùng trọng lượng 1 và giá trị một tỷ. Không gộp chúng thành một vật chỉ vì thuộc tính giống nhau.

Các mã và đáp án trong bài là hướng dẫn cùng suy luận; chưa có tuyên bố đã chạy benchmark, đối chiếu tự động hoặc nhận verdict trên hệ thống chấm.

## 11. Những phép cắt trông hợp lý nhưng chưa có bảo đảm

### 11.1. “Giá trị hiện tại kém best nên bỏ”

Nhánh còn có thể thêm vật. Chỉ currentValue không phải cận trên cho mọi hoàn thiện. Phải cộng một lượng tối đa còn có thể đạt hoặc dùng một cận khác có chứng minh.

### 11.2. “Thử vật tốt trước rồi không cần xét bỏ”

Thứ tự tốt giúp tìm nghiệm sớm, không bảo đảm lựa chọn đầu thuộc một nghiệm tối ưu. Ví dụ ba vật của bài cho thấy giữ vật tỷ lệ cao có thể chặn hai vật cỡ vừa tốt hơn.

### 11.3. “Lấy kết quả tham lam làm cận trên”

Một cách lấy nguyên vật hợp lệ cho bài tối đa hóa thường tạo cận dưới cho giá trị tối ưu, tức một ứng viên cải thiện best. Nó không tự là cận trên.

Muốn dùng kết quả của một bài nới lỏng làm cận trên, phải chứng minh miền nới lỏng chứa mọi phương án gốc và phương pháp tính thật sự cho tối ưu hoặc một cận trên của bài nới lỏng ấy.

### 11.4. “Cắt mọi nhánh bằng best dù đang đếm”

Một nhánh có thể chứa nhiều nghiệm đạt cùng giá trị. Nếu mục tiêu là số nghiệm hoặc quy tắc hòa, điều kiện bằng cần được xem lại cùng thuật toán tổng hợp kết quả.

### 11.5. “Đã thử nhiều ca nên cận chắc an toàn”

Kiểm thử có thể tìm một phản ví dụ của cận. Không có phản ví dụ trong miền đã thử chưa thay thế chuỗi bất đẳng thức cần đúng trên mọi nút hợp lệ.

Hãy viết rõ: tối ưu nhánh không vượt đại lượng nào, đại lượng ấy được tính chính xác hoặc theo phía nào, và vì sao so với best cho phép bỏ. Nếu không viết được, coi điều kiện cắt là giả thuyết cần tiếp tục phân tích.

## 12. Bài tập tự đối chiếu

1. Trong bài tối đa hóa, cận trên U quá lớn và U quá nhỏ gây hai loại hậu quả nào khác nhau?
2. Vì sao best phải đến từ một nghiệm khả thi?
3. Với bài ba lô chỉ hỏi giá trị, khi U=best có thể cắt không? Nếu cần đếm mọi nghiệm tối ưu thì sao?
4. Vì sao bài cho phép chia vật tạo miền phương án rộng hơn bài 0/1?
5. Với mục tiêu nguyên, tại sao floor(Ureal) vẫn là cận trên nếu Ureal là cận trên đúng?
6. Vì sao phép so tỷ lệ bằng nhân chéo cần được kiểm tra miền tích?
7. Một thuật toán tìm được ít nút hơn có chắc nhanh hơn khi cận tốn nhiều công việc không?
8. Nếu tổng giá trị còn lại gồm cả số âm, vì sao lấy tổng mọi giá trị làm cận trên có thể sai?

### Gợi ý đối chiếu

1. Quá lớn thường chỉ cắt ít và chạy chậm; quá nhỏ có thể làm mất nhánh chứa đáp án tốt hơn.
2. Phép cắt phải so với một giá trị thật sự đạt được. Một con số phỏng đoán quá cao có thể loại các nghiệm mà chưa có lời giải thay thế.
3. Có thể cắt khi chỉ tìm giá trị hoặc một nghiệm bất kỳ. Khi đếm, nhánh có thể chứa nghiệm khác bằng best nên không được áp nguyên điều kiện ấy.
4. Mỗi lựa chọn 0 hoặc 1 cũng là một lượng nằm trong [0,1]; có thêm các lượng phân số, không loại lựa chọn nguyên nào.
5. Một số nguyên không lớn hơn Ureal cũng không lớn hơn số nguyên floor(Ureal).
6. Tránh số thực không đồng nghĩa tránh tràn. Tích có thể vượt kiểu trước khi được so sánh nếu ràng buộc lớn.
7. Không. Phải tính chi phí mỗi nút và đo phù hợp nếu kết luận phụ thuộc hằng số.
8. Có thể bỏ vật âm và chỉ lấy phần dương; tổng mọi giá trị có thể thấp hơn một hoàn thiện hợp lệ.

Một điều kiện cắt an toàn bắt đầu từ bất đẳng thức đúng và mục tiêu đầu ra rõ. Dùng nghiệm khả thi để nâng chất lượng best, dùng cận lạc quan để loại nhánh không thể cải thiện, rồi kiểm tra cả phép tính và hiệu quả của cận trong giới hạn tài nguyên của bài.