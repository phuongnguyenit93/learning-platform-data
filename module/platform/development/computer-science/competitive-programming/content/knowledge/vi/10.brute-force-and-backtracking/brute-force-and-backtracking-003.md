# Cắt tỉa theo ràng buộc và loại bỏ cấu hình không thể hoàn tất

Vét cạn và quay lui tạo ra các cấu hình bằng cách thêm dần quyết định. Nếu một cấu hình dở dang đã chắc chắn không thể phát triển thành nghiệm hợp lệ, không cần đi tiếp xuống nhánh đó. Việc dừng sớm như vậy được gọi là **cắt tỉa**.

Điều quan trọng là từ “chắc chắn”. Một nhánh trông kém hứa hẹn vẫn có thể chứa nghiệm. Muốn cắt đúng, phải chứng minh một điều kiện cần của mọi cách hoàn tất đã bị vi phạm, thay vì chỉ quan sát rằng nhánh hiện tại chưa thỏa mục tiêu.

Bài học tập trung vào cắt tỉa theo tính khả thi: loại những cấu hình không thể hoàn tất thành nghiệm. Các ví dụ dùng giới hạn rõ ràng để người học vừa kiểm tra lập luận vừa đối chiếu thời gian, bộ nhớ của bản cài đặt.

## 1. Cây tìm kiếm và tập cách hoàn tất

Một nút trong cây tìm kiếm biểu diễn một cấu hình dở dang, chẳng hạn:

- Đã xét `pos` phần tử đầu.
- Đã chọn `chosen` phần tử.
- Tổng hiện tại là `sum`.
- Những phần tử chưa xét vẫn còn được chọn hoặc bỏ.

Gọi `C(state)` là tập mọi nghiệm hợp lệ có thể tạo ra bằng cách tiếp tục từ trạng thái đó. Một điều kiện cắt tỉa an toàn cần bảo đảm:

```text
Nếu cut(state) là đúng thì C(state) rỗng.
```

Không cần chiều ngược lại. Có thể còn những trạng thái không có nghiệm mà điều kiện chưa phát hiện được; thuật toán chỉ phải tiếp tục tìm chúng. Điều này làm cắt yếu hơn, nhưng không làm mất nghiệm.

Ngược lại, nếu có một trạng thái bị cắt mà vẫn có một cách hoàn tất hợp lệ, thuật toán có thể bỏ sót đáp án.

### Ví dụ về điều kiện cần

Cần chọn đúng `k` phần tử. Đã chọn `chosen`, còn `remaining` phần tử chưa xét. Mọi cách hoàn tất đều phải thỏa:

```text
chosen ≤ k
chosen + remaining ≥ k
```

Nếu đã chọn quá nhiều hoặc ngay cả chọn hết phần còn lại vẫn chưa đủ, không còn nghiệm trong nhánh đó.

Thỏa hai bất đẳng thức mới chỉ cho biết số lượng còn khả thi. Tổng giá trị hoặc những ràng buộc khác vẫn có thể làm nhánh vô nghiệm.

## 2. Ba mức kiểm tra khác nhau

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| Vi phạm đã xảy ra và không thể sửa | Quyết định sau có khắc phục được không? | Hai vị trí cố định đã xung đột trong một bài không được thay quyết định cũ |
| Tài nguyên còn lại không đủ | Phần chưa xét có đủ để đạt yêu cầu không? | Cần chọn thêm ba nhưng chỉ còn hai phần tử |
| Mục tiêu nằm ngoài cận có thể đạt | Mọi phần hoàn tất đều nằm trong khoảng nào? | Cần tổng thêm mười nhưng tổng lớn nhất của số phần tử cần lấy chỉ là bảy |

Một điều kiện có thể đúng ở một bài và sai ở bài khác. Nếu quyết định cũ được phép thay đổi hoặc có phép hoàn trả tài nguyên, không thể coi mọi vi phạm hiện tại là không thể sửa.

Trước mỗi lệnh `return` dùng để cắt, hãy diễn đạt rõ điều gì khiến **mọi** cách tiếp tục đều thất bại.

## 3. Bài toán xuyên suốt: chọn đúng số phần tử và đúng tổng

### 3.1. Đặc tả

Cho `n` phần tử có giá trị nguyên `a[0], …, a[n - 1]`. Đếm số tập chỉ số thỏa:

- Chọn đúng `k` chỉ số.
- Tổng giá trị tại các chỉ số được chọn bằng `target`.
- Mỗi chỉ số được chọn nhiều nhất một lần.

Giới hạn dùng trong bài:

```text
0 ≤ n ≤ 26
0 ≤ k ≤ n
|a[i]| ≤ 10⁹
|target| ≤ 10¹²
```

Các phần tử bằng giá trị nhưng ở hai vị trí khác nhau vẫn là hai phần tử riêng. Với `[2,2]`, `k = 1`, `target = 2`, đáp án là `2`, không phải `1`.

Nếu `k = 0`, tập rỗng là ứng viên duy nhất, có tổng `0`. Vì vậy đáp án là `1` khi `target = 0`, ngược lại bằng `0`.

### 3.2. Vét cạn không cắt

Xét lần lượt từng vị trí. Ở vị trí `pos`, có hai quyết định:

```text
Bỏ a[pos]
Chọn a[pos]
```

Mỗi tập chỉ số tương ứng duy nhất một chuỗi chọn hoặc bỏ dài `n`. Vét cạn tất cả chuỗi này bao phủ mọi nghiệm, không đếm lặp theo chỉ số.

Số lá là `2ⁿ`. Mục tiêu của cắt tỉa là tránh duyệt những cây con đã biết không chứa lá hợp lệ.

## 4. Cắt theo số lượng: điều kiện rẻ nhưng hiệu quả

Ở trạng thái `(pos, chosen, sum)`, đặt:

```text
need = k - chosen
remaining = n - pos
```

Nếu `need < 0`, đã chọn quá `k`; các bước sau chỉ có chọn thêm hoặc bỏ, nên không thể giảm số đã chọn.

Nếu `remaining < need`, ngay cả chọn mọi phần tử còn lại cũng không đủ.

Nếu `need == 0`, không cần đi tiếp theo mọi lựa chọn bỏ:

- Nếu `sum == target`, có đúng một cách hoàn tất: bỏ tất cả phần còn lại.
- Nếu `sum != target`, không thể thay đổi tổng mà vẫn chọn đúng `k` phần tử, nên không có nghiệm.

Do đó có thể trả kết quả ngay khi `need == 0`.

Một điều kiện đối xứng hữu ích là `remaining == need`: mọi phần tử còn lại buộc phải được chọn. Có thể tính tổng của chúng để kết luận ngay nếu đã có tổng tiền tố hoặc hậu tố. Đây là tối ưu tùy chọn; không cần có nó để lời giải đúng.

### Thứ tự kiểm tra giúp tránh truy cập sai

Hãy xử lý số lượng và trường hợp kết thúc trước khi lấy `a[pos]`. Khi `pos == n`, không còn phần tử tại `a[pos]`.

Nếu `need > 0` mà `pos == n`, điều kiện `remaining < need` đã loại nhánh. Nếu `need == 0`, đã kết luận trước đó. Nhờ vậy các nhánh còn được mở đều có phần tử hợp lệ để xét.

## 5. Cắt theo cận tổng với cả số âm

Quy tắc “tổng hiện tại vượt đích thì cắt” chỉ đúng khi có thêm giả thiết phù hợp về mọi giá trị có thể chọn sau đó. Với số âm, tổng có thể giảm.

Ví dụ, xét theo thứ tự `[8,-5]`, phải chọn cả hai để có tổng `3`. Sau khi chọn `8`, tổng hiện tại là `8 > 3`, nhưng chọn thêm `-5` tạo nghiệm đúng.

Thay vì dùng tính đơn điệu không được bảo đảm, hãy xây một cận cho **tổng phần còn phải chọn**.

### 5.1. Sắp xếp để lấy cận nhỏ nhất và lớn nhất

Sắp các phần tử không giảm. Việc sắp chỉ đổi thứ tự xét; mỗi phần tử gốc vẫn có một vị trí riêng trong dãy đã sắp. Các tập chỉ số có một tương ứng một-một trước và sau sắp xếp, nên số nghiệm theo vị trí không đổi.

Nếu còn phải chọn `need` phần tử từ hậu tố bắt đầu tại `pos`, và `n - pos ≥ need`:

- Tổng nhỏ nhất có thể chọn là tổng `need` phần tử đầu của hậu tố.
- Tổng lớn nhất là tổng `need` phần tử cuối của hậu tố.

Vì hậu tố đã sắp, `need` phần tử cuối toàn dãy cũng nằm trong hậu tố đó. Điều này dùng chính điều kiện `n - pos ≥ need`.

Gọi hai cận là `lower` và `upper`. Mọi cách hoàn tất hợp lệ phải thỏa:

```text
lower ≤ target - sum ≤ upper
```

Nếu mục tiêu phần còn lại nằm ngoài khoảng, không có cách hoàn tất.

### 5.2. Tính cận bằng tổng tiền tố

Định nghĩa sau khi sắp:

```text
prefix[0] = 0
prefix[i + 1] = prefix[i] + a[i]
```

Khi đó:

```text
lower = prefix[pos + need] - prefix[pos]
upper = prefix[n] - prefix[n - need]
```

Mỗi lần kiểm tra tốn `O(1)` sau tiền xử lý.

### 5.3. Vì sao đây là cận an toàn?

Lấy bất kỳ `need` phần tử trong hậu tố đã sắp. Phần tử nhỏ nhất được chọn không thể đứng trước phần tử đầu hậu tố; phần tử nhỏ thứ hai được chọn không thể đứng trước vị trí thứ hai của hậu tố, và tương tự.

Cộng các bất đẳng thức theo vị trí, tổng được chọn không nhỏ hơn tổng `need` phần tử đầu. Lập luận đối xứng từ cuối cho tổng không lớn hơn tổng `need` phần tử cuối.

Điều này đúng cả với số âm, số bằng không, số dương và giá trị trùng nhau, vì chỉ dùng thứ tự không giảm, không dùng giả thiết mọi số dương.

### 5.4. Nằm trong khoảng chưa có nghĩa đạt được

Với các giá trị `[2,6]`, cần chọn đúng một phần tử để có tổng `4`. Có `2 ≤ 4 ≤ 6`, nhưng không phần tử nào bằng `4`.

Điều kiện khoảng chỉ là điều kiện cần. Nếu nó thỏa, thuật toán tiếp tục xét; không được trả ngay rằng có nghiệm.

## 6. Cài đặt C++17 có cắt theo số lượng và cận tổng

Đầu vào gồm `n`, `k`, `target`, tiếp theo là `n` giá trị, theo đúng giới hạn đã nêu.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

class Counter {
private:
    int n, k;
    long long target;
    vector<long long> values;
    vector<long long> prefix;

    long long search(int pos, int chosen, long long sum) const {
        int need = k - chosen;
        if (need < 0) return 0;

        if (need == 0) {
            return sum == target ? 1 : 0;
        }

        int remaining = n - pos;
        if (remaining < need) return 0;

        long long lower = prefix[pos + need] - prefix[pos];
        long long upper = prefix[n] - prefix[n - need];
        long long missing = target - sum;
        if (missing < lower || missing > upper) return 0;

        long long without = search(pos + 1, chosen, sum);
        long long with = search(pos + 1, chosen + 1,
                                sum + values[pos]);
        return without + with;
    }

public:
    Counter(vector<long long> input, int count, long long wanted)
        : n(static_cast<int>(input.size())),
          k(count), target(wanted), values(input) {
        sort(values.begin(), values.end());
        prefix.assign(n + 1, 0);
        for (int i = 0; i < n; ++i) {
            prefix[i + 1] = prefix[i] + values[i];
        }
    }

    long long count_solutions() const {
        return search(0, 0, 0);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    long long target;
    cin >> n >> k >> target;
    vector<long long> values(n);
    for (long long& value : values) cin >> value;

    Counter counter(values, k, target);
    cout << counter.count_solutions() << '\n';
}
```

Mã giả sử đầu vào hợp lệ theo đặc tả, bao gồm `0 ≤ k ≤ n`. Bản lưu của `values` trong đối tượng tách khỏi dữ liệu ngoài để việc sắp không làm thay đổi mảng mà bộ gọi có thể cần dùng lại.

### 6.1. Chứng minh không mất hoặc đếm lặp nghiệm

Nếu không cắt, hai nhánh chọn và bỏ tạo đúng mọi tập chỉ số, mỗi tập một lần.

Mỗi nhánh bị loại vì một trong các lý do đã chứng minh:

- Đã chọn quá nhiều.
- Không còn đủ phần tử.
- Đã chọn đủ nhưng tổng không đúng.
- Tổng cần thêm nằm ngoài cận của mọi cách chọn đủ số phần tử.

Vì vậy mọi nhánh bị cắt đều không có nghiệm. Mọi nghiệm của vét cạn vẫn còn một đường đi trong cây tìm kiếm sau cắt.

Khi `need == 0` và tổng đúng, chỉ có một cách hoàn tất số lượng: không chọn phần tử nào nữa. Trả `1` tại đó không đếm lặp các tập khác nhau; các quyết định trước đó đã xác định tập chỉ số được chọn.

Hai nhánh con có quyết định khác nhau tại `pos`, nên không thể chứa cùng một tập chỉ số. Cộng số nghiệm hai nhánh vì vậy đúng.

### 6.2. Dừng và tài nguyên

Mỗi lời gọi con tăng `pos` một đơn vị. Nhánh chỉ tiếp tục khi còn đủ phần tử để chọn, và các trạng thái cuối được xử lý trước khi truy cập phần tử. Độ sâu không vượt `n + 1` khung của hàm tìm kiếm.

Sắp xếp tốn `O(n log n)`, xây tiền tố tốn `O(n)`. Trường hợp xấu nhất cây tìm kiếm vẫn có `O(2ⁿ)` nút, mỗi nút làm công việc hằng số ngoài hai lời gọi. Bộ nhớ phụ trợ là `O(n)` cho dữ liệu, tiền tố và chuỗi gọi.

Cắt tỉa có thể giảm rất nhiều nút trên một số dữ liệu, nhưng không tự tạo ra một bảo đảm đa thức. Nếu giới hạn tăng mạnh, có thể cần một mô hình khác thay vì chỉ thêm điều kiện cắt.

### 6.3. Kiểu số

Với `n ≤ 26`, tổng các giá trị có trị tuyệt đối không vượt `26 · 10⁹`. Biểu thức `target - sum` cũng nằm rất xa giới hạn của `long long` theo cận `|target| ≤ 10¹²`.

Số nghiệm không vượt số tập chỉ số `2²⁶ = 67108864`. Mã dùng `long long` cho cả số nghiệm để thuận tiện và đủ rộng. Nếu đổi giới hạn, phải kiểm tra lại cả tổng, hiệu, các cận và số nghiệm, không chỉ kiểu của mảng ban đầu.

## 7. Tự lần theo một nhánh bị cắt

Cho:

```text
values = [-4,-1,2,3,7]
k = 2
target = 6
```

Ở gốc, cần chọn hai phần tử:

```text
lower = -4 + -1 = -5
upper = 3 + 7 = 10
```

Mục tiêu `6` nằm trong khoảng nên chưa thể cắt.

Nếu đã chọn `-4`, còn phải chọn một phần tử trong `[-1,2,3,7]`. Tổng còn thiếu là:

```text
6 - (-4) = 10
```

Nhưng phần tử lớn nhất còn lại chỉ là `7`. Vì `10 > 7`, cả nhánh chứa `-4` bị cắt mà không cần thử từng cách ghép.

Nếu bỏ `-4` rồi chọn `-1`, tổng còn thiếu là `7`, có thể đạt bằng phần tử cuối. Nghiệm duy nhất theo vị trí ở ca này là chọn `-1` và `7`, nên đáp án bằng `1`.

Phân tích này giải thích điều kiện cắt bằng khả năng của phần còn lại, không chỉ nhìn tổng hiện tại lớn hay nhỏ hơn đích.

## 8. Phân biệt cắt bất khả thi với cắt theo đáp án tốt nhất

Bài này đếm mọi nghiệm. Không được dừng chỉ vì đã tìm thấy một nghiệm khác tốt hơn theo một tiêu chí không nằm trong đề.

Trong bài tối ưu, có thể có thêm cắt theo cận mục tiêu, thường được gọi là nhánh cận. Ví dụ, nếu một nhánh có cận trên không vượt đáp án tốt nhất đã có và chỉ cần giá trị lớn nhất, có thể không cần xét nhánh đó.

Nhưng cùng điều kiện có thể không phù hợp nếu cần:

- Đếm mọi nghiệm tối ưu.
- Liệt kê mọi nghiệm đạt cực đại.
- Chọn nghiệm tối ưu có thứ tự từ điển nhỏ nhất theo quy tắc phụ.

Khi đó dấu bằng và cách xử lý nhánh hòa cần được chứng minh lại. Một nhánh không thể cải thiện giá trị vẫn có thể chứa một nghiệm khác mà đề yêu cầu giữ.

Cắt theo **không có nghiệm hợp lệ** có phạm vi khác với cắt theo **không cải thiện mục tiêu**. Hãy nói rõ đang dùng loại nào và đầu ra yêu cầu gì.

## 9. Những điều kiện cần khác có thể tận dụng

Tùy bài, có thể kiểm tra thêm những cản trở rẻ.

### 9.1. Chẵn lẻ và phần dư

Nếu mọi phần tử còn có thể chọn đều chẵn, mọi tổng bổ sung đều chẵn. Một tổng còn thiếu lẻ là bất khả thi.

Nếu còn phải chọn đúng `need` phần tử và mọi phần tử còn lại đều lẻ, tổng bổ sung có tính chẵn lẻ bằng `need mod 2`. Đây là hệ quả của cộng các số lẻ, không chỉ một quan sát từ ví dụ.

Có thể tổng quát bằng phần dư, nhưng phải bảo đảm quy tắc tính phần dư với số âm và điều kiện trạng thái được phát biểu chính xác.

### 9.2. Ước chung của các giá trị còn lại

Nếu mọi giá trị còn lại đều chia hết cho một số nguyên dương `g`, tổng của bất kỳ tập nào trong chúng cũng chia hết cho `g`. Vì vậy tổng còn thiếu không chia hết cho `g` có thể bị loại.

Điều kiện này chưa kiểm soát số lượng phải chọn và chưa đủ để bảo đảm có nghiệm. Không dùng phép modulo với `g = 0`; trường hợp mọi giá trị còn lại bằng `0` phải được xử lý theo ý nghĩa tổng riêng.

### 9.3. Xung đột đã cố định

Trong bài đặt quân hoặc phân công, nếu hai lựa chọn đã cố định vi phạm một ràng buộc mà các quyết định sau không thể sửa, nhánh đó không có nghiệm.

Ví dụ, khi đặt từng quân hậu vào một hàng mới và không di chuyển những quân đã đặt, hai quân đã cùng cột hoặc đường chéo không thể được sửa bằng đặt thêm quân. Có thể kiểm tra xung đột ngay khi thêm lựa chọn, thay vì chờ cấu hình hoàn chỉnh.

Không cần dùng mọi loại cắt có thể nghĩ ra. Mỗi điều kiện thêm vào làm tăng chi phí và độ phức tạp cài đặt; chỉ giữ những điều kiện có lập luận rõ và hữu ích với giới hạn.

## 10. Cận phải lạc quan theo đúng chiều

Để chứng minh một nhánh không đạt được mục tiêu, cận phải bao trùm mọi cách hoàn tất thật.

Với tổng bổ sung:

```text
lower ≤ mọi tổng bổ sung hợp lệ ≤ upper
```

Nếu tính `upper` quá nhỏ, thuật toán có thể cắt một nhánh thật sự đạt tổng lớn hơn cận sai đó. Nếu tính `lower` quá lớn, nó có thể cắt một nghiệm có tổng nhỏ hơn.

Một cận lỏng thường vẫn an toàn nhưng cắt ít. Một cận chặt mà sai thì nguy hiểm vì có thể làm mất nghiệm.

### Ví dụ cận lỏng an toàn

Nếu cần chọn `need` phần tử, dùng:

```text
lower = need × giá trị nhỏ nhất còn lại
upper = need × giá trị lớn nhất còn lại
```

là một cận có thể rộng hơn cận chọn các phần tử thực sự khác nhau. Nó cho phép lặp lại cùng giá trị cực trị như một cách nới lỏng, nên vẫn bao các cách chọn hợp lệ theo số lượng.

Cần kiểm tra phép nhân không tràn. Nếu tính được cận từ tổng tiền tố sau sắp như ví dụ chính, cận sẽ chặt hơn mà vẫn có chi phí hằng số mỗi nút.

### Đừng dùng một ước lượng thử vài lựa chọn làm cận chứng minh

Giá trị lớn nhất thấy được từ một vài cách hoàn tất mẫu không chắc là cận trên của mọi cách. Nó chỉ là một giá trị đã đạt. Muốn dùng làm cận để cắt, phải có lập luận cho các trường hợp chưa thử.

## 11. Quản lý trạng thái và hoàn tác khi có cấu hình đang xây

Mã đếm ở trên truyền `sum`, `chosen` theo giá trị, nên mỗi nhánh nhận dữ liệu riêng ở các tham số đó. Nếu còn giữ danh sách chỉ số được chọn, thường dùng:

```text
thêm chỉ số hiện tại
gọi nhánh chọn
bỏ chỉ số vừa thêm
```

Một lệnh cắt trong nhánh con không được làm quên bước hoàn tác của nhánh cha. Nếu dùng một biến dùng chung và thoát ở sai vị trí, các nhánh sau có thể nhìn thấy lựa chọn từ nhánh trước.

Một cách kiểm tra hữu ích là ghi bất biến:

```text
Trước khi mở mỗi nhánh, cấu hình đang lưu đúng các quyết định
trên đường từ gốc tới trạng thái hiện tại, không chứa quyết định của nhánh anh em.
```

Nếu sắp giá trị nhưng cần xuất chỉ số gốc, giữ cặp `(giá trị, chỉ số gốc)` hoặc một ánh xạ phù hợp. Không dùng chỉ số sau sắp như thể nó vẫn là vị trí đầu vào.

Với bài đếm theo vị trí, không tự bỏ qua các giá trị trùng nhau. Kỹ thuật bỏ trùng dành cho một đặc tả khác, chẳng hạn liệt kê các dãy giá trị phân biệt, và cần được chứng minh theo cách tính nghiệm của bài đó.

## 12. Kiểm chứng cắt tỉa bằng một bản không cắt

Với `n` nhỏ, viết một bản duyệt mọi tập chỉ số hoặc mọi chuỗi chọn/bỏ rồi kiểm tra ở lá. Dùng nó làm đối chứng cho bản có cắt.

Các nhóm dữ liệu nên gồm:

| Ca | Điều muốn kiểm tra |
|---|---|
| `n = 0`, `k = 0` | Tập rỗng và mục tiêu `0` hoặc khác `0` |
| `k = 0` | Kết luận ngay không mở nhánh chọn |
| `k = n` | Mọi phần tử bắt buộc được chọn |
| Có cả số âm, số dương | Không dùng sai cắt theo tổng tăng đơn điệu |
| Mọi phần tử bằng `0` | Nhiều nghiệm cùng tổng và đúng số lượng |
| Giá trị trùng nhau | Đếm theo vị trí, không bỏ nghiệm do bỏ trùng sai |
| Mục tiêu ngoài cận | Cắt được ở gốc mà vẫn đúng |
| Mục tiêu trong cận nhưng không đạt | Không nhầm điều kiện cần với điều kiện đủ |
| Tổng lớn | Kiểu số của tổng, hiệu và cận |

Một số đáp án biết trước:

```text
values = [], k = 0, target = 0          → 1
values = [], k = 0, target = 1          → 0
values = [2,2], k = 1, target = 2       → 2
values = [0,0,0,0], k = 2, target = 0   → 6
values = [2,6], k = 1, target = 4       → 0
values = [-4,-1,2,3,7], k = 2, target=6 → 1
```

Ca `[8,-5]`, `k = 2`, `target = 3` cũng hữu ích để bác bỏ một quy tắc cắt tổng không có giả thiết về dấu, trước khi thay nó bằng cận an toàn.

## 13. Tìm chính điều kiện cắt sai

Khi bản có cắt và bản vét cạn cho kết quả khác:

1. Lưu đầu vào và hai kết quả trước khi sửa.
2. Xác định trạng thái đầu tiên bị cắt mà bản đối chứng tìm được ít nhất một nghiệm hoàn tất.
3. Ghi `pos`, số đã chọn, tổng hiện tại, số còn thiếu và cận đang dùng.
4. In hoặc dựng một cách hoàn tất cụ thể để thấy điều kiện nào đã loại sai.
5. Kiểm tra giả thiết của điều kiện đó: dấu giá trị, số lượng, thứ tự sắp, chỉ số tiền tố hoặc trạng thái đã hoàn tác.

Một mẫu log phát triển có thể có:

```text
state: pos=..., chosen=..., sum=...
need=..., remaining=...
missing=..., lower=..., upper=...
cut_reason=...
witness_completion=...
```

Chỉ ghi lượng dữ liệu cần thiết và không để log lẫn vào đầu ra nộp. Một nhân chứng hoàn tất cụ thể trực tiếp bác bỏ một điều kiện cắt, hiệu quả hơn việc thay ngẫu nhiên dấu so sánh cho đến khi vài ca qua.

Khi rút gọn ca, vẫn phải giữ các ràng buộc như `k ≤ n`. Nếu xóa phần tử rồi giữ `k` lớn hơn `n`, bạn đã tạo một bài ngoài miền đã định, không còn là phản ví dụ hợp lệ cho bản cũ.

## 14. Đo hiệu quả mà không nhầm với bảo đảm

Có thể đếm:

- Số nút tìm kiếm được mở.
- Số nhánh bị cắt theo từng lý do.
- Số lá hoặc nghiệm được xử lý.
- Độ sâu lớn nhất.
- Thời gian và bộ nhớ trong môi trường cụ thể.

Giữ cùng dữ liệu và cùng yêu cầu khi so bản không cắt, cắt số lượng và cắt thêm cận tổng. Một số nhóm số liệu giúp biết điều kiện nào thực sự hữu ích.

Tuy nhiên, kiểm tra một điều kiện rất đắt ở mọi nút có thể làm chậm tổng thể dù giảm số nút. Cần cân nhắc chi phí tạo cận và số lần dùng. Tiền xử lý một lần để lấy cận `O(1)` như ví dụ có thể phù hợp hơn tính lại các phần tử nhỏ nhất bằng cách sắp hậu tố ở mỗi nút.

Không ghi một mức giảm cố định như “cắt này luôn nhanh gấp mười”. Trên dữ liệu mà nhiều tổng vẫn nằm trong cận, cây tìm kiếm có thể gần như vẫn lớn. Phân tích trường hợp xấu nhất và số đo cụ thể phải được báo riêng.

## 15. Bài tập tự luyện

### Bài 1 — Không đủ số lượng

Cần chọn đúng `7` phần tử. Đã chọn `3`, còn `3` phần tử chưa xét. Vì sao có thể cắt mà không cần biết giá trị của chúng?

### Bài 2 — Tổng vượt đích

Xét theo thứ tự `[8,-5]`, cần chọn hai phần tử để có tổng `3`. Tại sao cắt khi tổng hiện tại lớn hơn `3` làm sai? Nêu một giả thiết đủ để quy tắc tổng chỉ tăng có cơ sở.

### Bài 3 — Tính cận hậu tố

Dãy đã sắp `[-5,-1,2,4,9]`. Trạng thái đã bỏ hai phần tử đầu, còn phải chọn `2` phần tử từ hậu tố. Tổng bổ sung nhỏ nhất và lớn nhất là bao nhiêu? Tổng còn thiếu `7` có bị loại ngay bởi hai cận này không?

### Bài 4 — Điều kiện cần chưa đủ

Với `[2,6]`, chọn đúng một phần tử, đích `4`, vì sao kiểm tra cận không cắt nhưng đáp án vẫn bằng `0`?

### Bài 5 — Giá trị trùng

Với `[2,2,2]`, chọn đúng `2` chỉ số, tổng `4`, có bao nhiêu nghiệm theo đặc tả bài học? Vì sao bỏ qua mọi nhánh chọn giá trị trùng có thể sai?

### Bài 6 — Mục tiêu đếm và mục tiêu tối ưu

Một điều kiện cắt chứng minh nhánh không thể tạo giá trị lớn hơn đáp án tối ưu đã có, nhưng có thể tạo một nghiệm hòa. Vì sao cần xét lại điều kiện nếu bài yêu cầu đếm mọi nghiệm tối ưu?

### Bài 7 — Đổi giới hạn

Nếu tăng `n` rất nhiều nhưng giữ nguyên mã, những phần tài nguyên và kiểu số nào cần phân tích lại? Vì sao có cắt tỉa chưa đủ để khẳng định sẽ chạy kịp?

## 16. Gợi ý tự đối chiếu

**Bài 1.** Còn thiếu `4` nhưng chỉ còn `3`, nên kể cả chọn hết vẫn chỉ có `6` phần tử. Không có cách hoàn tất đúng số lượng.

**Bài 2.** Chọn `8` rồi `-5` cho tổng `3`. Nếu mọi giá trị có thể chọn tiếp đều không âm, tổng không giảm nên tổng đã vượt đích không thể quay lại; phải kiểm tra đúng miền còn lại và các phép toán theo bài.

**Bài 3.** Hậu tố là `[2,4,9]`. Cận nhỏ nhất là `2 + 4 = 6`, lớn nhất là `4 + 9 = 13`. Tổng thiếu `7` nằm trong cận nên chưa cắt được, dù ba tổng đôi là `6`, `11`, `13` và thực tế không đạt `7`.

**Bài 4.** Khoảng cận là `[2,6]` nên chứa `4`, nhưng chỉ có hai giá trị rời rạc có thể chọn là `2` hoặc `6`. Cận bao trùm mọi nghiệm không có nghĩa mọi điểm trong khoảng đều đạt được.

**Bài 5.** Có `3` tập chỉ số: chọn vị trí `(1,2)`, `(1,3)` hoặc `(2,3)`. Giá trị giống nhau không làm các tập chỉ số trở thành một nghiệm duy nhất theo đặc tả hiện tại.

**Bài 6.** Nhánh hòa có thể chứa một nghiệm tối ưu chưa được đếm. Một điều kiện an toàn cho việc chỉ tìm giá trị lớn nhất không tự an toàn cho việc đếm mọi nghiệm đạt giá trị đó.

**Bài 7.** Cần xem lại số nút xấu nhất, độ sâu, bộ nhớ, tổng các giá trị, phép trừ mục tiêu, các cận và số nghiệm. Dù một số dữ liệu cắt tốt, cận thời gian xấu nhất của cách tìm kiếm vẫn có thể tăng theo hàm mũ.

## 17. Danh sách tự kiểm tra trước khi nộp

1. Mỗi trạng thái có mô tả rõ các quyết định đã cố định và phần còn được chọn không?
2. Mỗi điều kiện cắt có chứng minh rằng không còn nghiệm hợp lệ không?
3. Có giả thiết về dấu, thứ tự hoặc số lượng nào đang bị dùng ngầm không?
4. Cận có bao trùm mọi cách hoàn tất thật, kể cả số âm và giá trị trùng không?
5. Có nhầm điều kiện cần thành điều kiện đủ không?
6. Cách tính nghiệm là theo vị trí hay theo giá trị, và việc bỏ trùng có đúng không?
7. Trạng thái dùng chung có được hoàn tác trước nhánh tiếp theo không?
8. Chỉ số, kiểu tổng, hiệu và số nghiệm có phù hợp giới hạn không?
9. Đã đối chiếu trên miền nhỏ với bản không cắt và giữ các ca lỗi chưa?
10. Thời gian xấu nhất và số đo thực tế có được phân biệt rõ không?

Cắt tỉa đúng bắt đầu từ một khẳng định về mọi cách hoàn tất của một trạng thái. Khi điều kiện được suy ra từ ràng buộc và kiểm tra bằng phản ví dụ nhỏ, bạn có thể giảm công việc tìm kiếm mà vẫn giữ nguyên không gian nghiệm cần đếm hoặc tìm.