# Mở rộng prefix sum và difference array sang hai chiều

Tổng tiền tố một chiều biến tổng đoạn thành hiệu của hai tổng đầu dãy. Mảng hiệu một chiều biến phép cộng trên đoạn thành hai thay đổi ở biên. Trong hai chiều, hai ý tưởng ấy vẫn dùng được, nhưng mỗi vùng có cả biên hàng và biên cột, nên công thức xuất hiện bốn góc cùng nguyên tắc cộng–trừ giao nhau.

Kỹ năng cần nắm là xác định ý nghĩa của mỗi ô bảng, chọn quy ước chỉ số nhất quán và chứng minh các dấu trong công thức. Nếu chỉ học thuộc mẫu bốn số, bạn dễ nhầm giữa truy vấn tổng với cập nhật, giữa góc bắt đầu với vị trí ngay sau vùng và giữa bảng dữ liệu với bảng hiệu chưa được khôi phục.

Bài học dùng chỉ số bắt đầu từ `1`, hình chữ nhật tính cả hai đầu. Ví dụ C++17 là các bài tự chứa để luyện đọc ràng buộc, cài đặt và tạo ca kiểm thử. Cuối bài có đối chiếu với quy ước nửa mở để bạn chuyển đổi khi cần.

## 1. Mô hình vùng trên ma trận

Cho ma trận `A` có `n` hàng, `m` cột. Một hình chữ nhật được xác định bởi:

```text
(r1, c1): góc trên trái.
(r2, c2): góc dưới phải.
1 ≤ r1 ≤ r2 ≤ n.
1 ≤ c1 ≤ c2 ≤ m.
```

Nó gồm mọi ô `(i, j)` thỏa đồng thời:

```text
r1 ≤ i ≤ r2 và c1 ≤ j ≤ c2.
```

Số ô là:

```text
(r2 − r1 + 1) × (c2 − c1 + 1)
```

Một ô riêng là hình chữ nhật hợp lệ khi `r1 = r2`, `c1 = c2`. Một hàng hoặc một cột cũng là hình chữ nhật, không cần xử lý như loại bài khác nếu công thức và vùng đệm được thiết kế đúng.

Cần phân biệt hai nhiệm vụ:

| Nhiệm vụ | Dữ liệu đầu vào chính | Kỹ thuật thích hợp trong bài |
| --- | --- | --- |
| Hỏi tổng vùng, ma trận không đổi | Ma trận và nhiều hình chữ nhật cần hỏi | Tổng tiền tố hai chiều |
| Cộng lên nhiều vùng, chỉ cần ma trận cuối | Danh sách cập nhật hình chữ nhật | Mảng hiệu hai chiều, rồi khôi phục |

Nếu cập nhật và truy vấn phải trả lời xen kẽ theo thời gian, hai bảng tĩnh này không tự cung cấp cùng hiệu quả. Phải xem mô hình thao tác trước khi chọn cấu trúc.

## 2. Tổng tiền tố hai chiều lưu một vùng góc trên trái

Định nghĩa:

```text
P[i][j] = tổng A[r][c] với 1 ≤ r ≤ i, 1 ≤ c ≤ j.
```

Tức `P[i][j]` là tổng hình chữ nhật từ `(1, 1)` đến `(i, j)`.

Thêm hàng `0` và cột `0` bằng `0`:

```text
P[0][j] = 0 với mọi j.
P[i][0] = 0 với mọi i.
```

Các vùng đó rỗng, nên tổng bằng 0 theo ý nghĩa. Nhờ vậy, một truy vấn chạm hàng đầu hoặc cột đầu vẫn dùng cùng công thức mà không cần nhánh trừ đặc biệt.

### Công thức xây

```text
P[i][j] = A[i][j]
        + P[i − 1][j]
        + P[i][j − 1]
        − P[i − 1][j − 1].
```

Hai tổng trước bao phủ hàng trên và cột trái, nhưng vùng góc trên trái `(1,1)..(i-1,j-1)` nằm trong cả hai, nên đã bị cộng hai lần. Trừ một lần phần giao, rồi cộng ô mới `A[i][j]`.

Duyệt hàng tăng và cột tăng bảo đảm những giá trị ở hàng trên, cột trái và chéo trên trái đã có trước khi tính ô hiện tại.

## 3. Truy vấn tổng bằng nguyên tắc bao hàm–loại trừ

Muốn tổng vùng `(r1, c1)..(r2, c2)`:

```text
sum = P[r2][c2]
    − P[r1 − 1][c2]
    − P[r2][c1 − 1]
    + P[r1 − 1][c1 − 1].
```

Lý do từng bước:

1. `P[r2][c2]` lấy toàn bộ vùng từ góc ma trận tới góc dưới phải cần hỏi.
2. Trừ các hàng nằm phía trên `r1`.
3. Trừ các cột nằm bên trái `c1`.
4. Góc vừa ở trên vừa ở trái bị trừ hai lần, nên cộng lại một lần.

Dấu cuối là `+`, không phải một chi tiết tùy ý. Nó khôi phục phần giao đã bị loại thừa.

### Kiểm chứng theo từng ô

Một ô trong vùng cần lấy có hệ số cuối là `1`. Một ô chỉ nằm phía trên hoặc chỉ nằm bên trái có hệ số `1 - 1 = 0`. Một ô trong góc giao bị loại có hệ số `1 - 1 - 1 + 1 = 0`.

Mọi ô ngoài vùng của `P[r2][c2]` không xuất hiện ngay từ đầu. Vì vậy, công thức giữ đúng mỗi ô trong hình chữ nhật cần hỏi một lần, không giữ ô ngoài.

## 4. Ví dụ tính tay đầy đủ

Cho:

```text
A =
 1  2  0 -1
 3  4  5  2
-2  1  6  3
```

Bảng tổng tiền tố, gồm hàng và cột 0:

```text
P =
0  0  0  0  0
0  1  3  3  2
0  4 10 15 16
0  2  9 20 24
```

Ví dụ `P[2][3] = 1 + 2 + 0 + 3 + 4 + 5 = 15`.

Hỏi vùng từ `(2, 2)` đến `(3, 4)`. Cộng trực tiếp:

```text
4 + 5 + 2 + 1 + 6 + 3 = 21.
```

Theo bảng:

```text
P[3][4] − P[1][4] − P[3][1] + P[1][1]
= 24 − 2 − 2 + 1
= 21.
```

Số âm không làm mất công thức, vì đây là đồng nhất thức của tổng và phép trừ. Không cần ma trận không âm hoặc có thứ tự.

Các truy vấn biên:

```text
(1,1)..(1,1) → 1.
(1,1)..(3,4) → 24.
(3,1)..(3,4) → 8.
(1,4)..(3,4) → 4.
```

Những ca này kiểm tra ô riêng, toàn bảng, một hàng và một cột. Đặc biệt, giá trị hàng hoặc cột 0 phải được khởi tạo đúng để công thức không đọc dữ liệu ngoài ý nghĩa.

## 5. Chương trình truy vấn tổng tĩnh C++17

### Đặc tả minh họa

Đọc `n m q`, sau đó `n × m` số nguyên, rồi `q` truy vấn `r1 c1 r2 c2`. In tổng mỗi hình chữ nhật trên một dòng.

```text
1 ≤ n, m ≤ 1000
0 ≤ q ≤ 200000
|A[i][j]| ≤ 10^6
Các truy vấn thỏa miền hình chữ nhật hợp lệ.
```

```cpp
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, m, q;
    if (!(std::cin >> n >> m >> q)) {
        return 0;
    }

    std::vector<std::vector<std::int64_t>> prefix(
        n + 1, std::vector<std::int64_t>(m + 1, 0)
    );

    for (int row = 1; row <= n; ++row) {
        for (int column = 1; column <= m; ++column) {
            std::int64_t value;
            std::cin >> value;
            prefix[row][column] = value
                + prefix[row - 1][column]
                + prefix[row][column - 1]
                - prefix[row - 1][column - 1];
        }
    }

    for (int query = 0; query < q; ++query) {
        int r1, c1, r2, c2;
        std::cin >> r1 >> c1 >> r2 >> c2;

        std::int64_t answer = prefix[r2][c2]
            - prefix[r1 - 1][c2]
            - prefix[r2][c1 - 1]
            + prefix[r1 - 1][c1 - 1];
        std::cout << answer << '\n';
    }

    return 0;
}
```

Không cần lưu riêng `A` nếu sau khi cộng vào bảng, từng ô đầu vào không còn được dùng cho thao tác khác. Việc chỉ giữ tổng tiền tố giảm một vùng dữ liệu so với giữ cả hai ma trận.

### Tài nguyên

- Xây bảng: `O(nm)` thời gian.
- Mỗi truy vấn: `O(1)` trong mô hình số nguyên độ rộng cố định.
- Tổng: `O(nm + q)` thời gian, `O(nm)` dữ liệu.

Nếu cộng trực tiếp mọi ô trong mỗi truy vấn, trường hợp xấu có thể tốn `O(qnm)`. Chi phí tiền xử lý đổi lấy việc trả lời nhanh khi bảng không thay đổi.

### Kiểu số

Có tối đa `10^6` ô, mỗi ô có trị tuyệt đối không quá `10^6`, nên một tổng vùng có trị tuyệt đối không vượt `10^12`. Các tổng trung gian trong công thức xây và truy vấn có thể gồm vài số như vậy, vẫn vừa 64 bit có dấu dưới cận này.

Mã đọc ô vào biến 64 bit và tính với các ô bảng cùng kiểu. Không dùng kiểu 32 bit cho bảng chỉ vì từng giá trị đầu vào riêng lẻ vừa nó.

## 6. Mảng hiệu hai chiều: ghi tác động ở bốn góc

Bây giờ xét ma trận ban đầu toàn 0 và phép cộng `v` vào hình chữ nhật đóng `(r1, c1)..(r2, c2)`.

Dùng bảng `D` để lưu hiệu hai chiều. Với một cập nhật:

```text
D[r1][c1]         += v
D[r2 + 1][c1]     -= v
D[r1][c2 + 1]     -= v
D[r2 + 1][c2 + 1] += v
```

Các vị trí `r2 + 1`, `c2 + 1` là nơi **ngừng** tác động, không phải các ô cuối cùng nằm trong vùng. Vì vậy bảng cần thêm hàng và cột đệm đủ để ghi tới `n + 1`, `m + 1`.

Sau mọi cập nhật, lấy tổng tiền tố hai chiều của `D` để khôi phục giá trị mỗi ô:

```text
B[i][j] = D[i][j]
        + B[i − 1][j]
        + B[i][j − 1]
        − B[i − 1][j − 1].
```

Công thức tích lũy có hình thức giống xây tổng tiền tố, nhưng ý nghĩa kết quả ở đây là **giá trị cuối tại ô**, không phải tổng vùng cuối. Phân biệt ý nghĩa là điều cần thiết để không dùng nhầm `D` hay `B` trả lời truy vấn tổng.

## 7. Chứng minh bốn dấu bằng hàm chỉ báo

Một dấu `+v` tại `(r1, c1)` đóng góp `v` vào mọi ô có hàng không nhỏ hơn `r1` và cột không nhỏ hơn `c1` sau khi lấy tiền tố.

Hai dấu âm hủy tác động khi đi qua biên dưới hoặc biên phải. Vùng vượt cả hai biên đã bị hủy hai lần, nên dấu dương cuối khôi phục một lần để tổng tác động ngoài vùng bằng 0.

Viết bằng biểu thức chỉ báo, tác động tại ô `(i, j)` là:

```text
v × ([i ≥ r1] − [i ≥ r2 + 1])
  × ([j ≥ c1] − [j ≥ c2 + 1]).
```

Trong đó `[điều kiện]` bằng 1 khi đúng, 0 khi sai. Khai triển tích tạo đúng bốn dấu `+`, `-`, `-`, `+`.

Thừa số theo hàng bằng 1 đúng khi `r1 ≤ i ≤ r2`; thừa số theo cột bằng 1 đúng khi `c1 ≤ j ≤ c2`. Tích chỉ bằng 1 trong hình chữ nhật và bằng 0 ngoài nó. Vì các cập nhật là phép cộng, tổng tác động nhiều cập nhật là tổng từng tác động độc lập.

Không dùng nguyên công thức này cho phép gán toàn vùng thành `v`. Phép gán có thể thay thế ảnh hưởng trước đó thay vì cộng thêm, nên tính cộng tuyến tính của mô hình không còn đúng theo cùng cách.
## 8. Ví dụ cập nhật chồng nhau và giá trị âm

Ma trận 3 hàng, 4 cột ban đầu toàn 0. Thực hiện hai phép cộng:

```text
Cộng 3 vào (1,2)..(2,4).
Cộng -2 vào (2,3)..(3,4).
```

Sau phép thứ nhất:

```text
0 3 3 3
0 3 3 3
0 0 0 0
```

Sau phép thứ hai:

```text
0 3  3  3
0 3  1  1
0 0 -2 -2
```

Vùng giao ở hàng 2, cột 3 và 4 nhận cả `+3` lẫn `-2`, nên còn 1. Không cần biết thứ tự hai phép cộng để tạo kết quả cuối, vì chúng cộng tuyến tính.

Các dấu của phép thứ nhất:

```text
D[1][2] += 3
D[3][2] -= 3
D[1][5] -= 3
D[3][5] += 3
```

Cột 5 nằm ngoài bảng 4 cột cần in, nhưng là vị trí đệm hợp lệ để ngừng tác động sang phải.

Các dấu của phép thứ hai:

```text
D[2][3] -= 2
D[4][3] += 2
D[2][5] += 2
D[4][5] -= 2
```

Ở đây `v = -2`, nên các phép trừ `v` trở thành cộng 2. Viết công thức theo biến `v` giúp giữ dấu nhất quán thay vì tự đổi từng góc theo trực giác.

### Một kiểm tra tổng độc lập

Phép thứ nhất ảnh hưởng `2 × 3 = 6` ô, tăng tổng 18. Phép thứ hai ảnh hưởng `2 × 2 = 4` ô, giảm tổng 8. Tổng cuối phải là 10.

Ma trận cuối có tổng hàng lần lượt 9, 5, -4, cũng cho 10. Kiểm tra tổng này có thể phát hiện một số lỗi, nhưng không thay thế kiểm tra từng ô: hai vị trí sai có thể bù nhau về tổng.

## 9. Chương trình cộng vùng rồi xuất ma trận cuối

### Đặc tả minh họa

Đọc `n m q`. Ma trận ban đầu toàn 0. Mỗi cập nhật là `r1 c1 r2 c2 v`, cộng v vào mọi ô trong hình chữ nhật đóng. Sau toàn bộ cập nhật, in ma trận cuối, mỗi hàng một dòng.

```text
1 ≤ n, m ≤ 1000
0 ≤ q ≤ 200000
|v| ≤ 10^6
Các hình chữ nhật đều hợp lệ.
```

```cpp
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, m, q;
    if (!(std::cin >> n >> m >> q)) {
        return 0;
    }

    std::vector<std::vector<std::int64_t>> difference(
        n + 2, std::vector<std::int64_t>(m + 2, 0)
    );

    for (int update = 0; update < q; ++update) {
        int r1, c1, r2, c2;
        std::int64_t value;
        std::cin >> r1 >> c1 >> r2 >> c2 >> value;

        difference[r1][c1] += value;
        difference[r2 + 1][c1] -= value;
        difference[r1][c2 + 1] -= value;
        difference[r2 + 1][c2 + 1] += value;
    }

    for (int row = 1; row <= n; ++row) {
        for (int column = 1; column <= m; ++column) {
            difference[row][column] += difference[row - 1][column]
                + difference[row][column - 1]
                - difference[row - 1][column - 1];
        }
    }

    for (int row = 1; row <= n; ++row) {
        for (int column = 1; column <= m; ++column) {
            if (column > 1) {
                std::cout << ' ';
            }
            std::cout << difference[row][column];
        }
        std::cout << '\n';
    }
    return 0;
}
```

### Khôi phục tại chỗ đổi ý nghĩa của bảng

Trước vòng khôi phục, `difference[i][j]` là một giá trị hiệu hoặc tổng các dấu góc. Trong vòng hàng tăng, cột tăng, ba ô trước đã là giá trị tích lũy; ô hiện tại vẫn là hiệu chưa khôi phục. Công thức biến chính ô ấy thành giá trị cuối của ma trận.

Sau vòng, các ô `1..n`, `1..m` không còn là bảng hiệu ban đầu. Không được tiếp tục ghi bốn góc như thể bảng chưa tích lũy rồi in ngay, vì trạng thái hai dạng đã bị trộn.

Nếu cần giữ cả hiệu gốc và kết quả, tạo bảng riêng và tính lại bộ nhớ. Khi chỉ cần kết quả cuối, khôi phục tại chỗ tránh một ma trận bổ sung.

### Tài nguyên và kiểu số

Mỗi cập nhật ghi bốn ô nên có chi phí `O(1)`. Khôi phục và xuất ma trận cần `O(nm)`. Tổng thời gian là `O(q + nm)`, bộ nhớ dữ liệu `O(nm)`.

Một ô cuối nhận tối đa q lần cộng, nên trị tuyệt đối không vượt:

```text
q × max|v| ≤ 200000 × 10^6 = 2 × 10^11.
```

Một ô hiệu cũng nhận một số hữu hạn dấu góc từ các cập nhật; các giá trị và vài tổng trung gian trong công thức nằm an toàn trong phạm vi 64 bit theo các cận này. Nếu tính tổng toàn ma trận sau cập nhật, cận có thể tới:

```text
n × m × q × max|v| ≤ 2 × 10^17.
```

Vì vậy, không chọn kiểu chỉ từ độ lớn từng v. Nếu thay ràng buộc, phải tính lại cả giá trị cuối, các góc cộng dồn và những phép toán trung gian sẽ dùng ở bước sau.

## 10. Ma trận ban đầu không phải toàn 0

Có hai cách tổ chức thường gặp.

### 10.1. Giữ riêng thay đổi cộng dồn

Dùng D ban đầu toàn 0 để ghi các cập nhật. Sau khi lấy tiền tố D, mỗi ô cho tổng thay đổi `change[i][j]`. Giá trị cuối:

```text
B[i][j] = A[i][j] + change[i][j].
```

Cách này dễ hiểu khi đã giữ ma trận A cho công việc khác. Cần tính bộ nhớ của cả dữ liệu gốc và vùng thay đổi cùng tồn tại.

### 10.2. Chuyển dữ liệu gốc sang hiệu hai chiều

Với hàng và cột 0 của A được hiểu là 0, định nghĩa:

```text
D[i][j] = A[i][j]
        − A[i − 1][j]
        − A[i][j − 1]
        + A[i − 1][j − 1].
```

Sau đó thêm bốn dấu cho mỗi cập nhật và khôi phục D thành ma trận cuối. Công thức hiệu là phép biến đổi ngược của lấy tiền tố hai chiều.

Nếu tính hiệu tại chỗ trên chính bảng A, thứ tự duyệt quan trọng: công thức cần các giá trị gốc của hàng trên và cột trái. Duyệt tăng có thể đã ghi đè những ô đó thành hiệu. Có thể dùng bảng riêng hoặc một thứ tự, bộ đệm được chứng minh giữ đủ dữ liệu gốc, thay vì thay trực tiếp mà không xét phụ thuộc.

Khi chỉ đang học kỹ thuật, cách giữ thay đổi riêng thường dễ kiểm tra hơn. Khi bộ nhớ cần giảm, phân tích vòng đời và thứ tự cập nhật trước khi nén bảng.

## 11. Tất cả cập nhật trước, tất cả truy vấn sau

Nếu đề cho nhiều phép cộng vùng, rồi chỉ hỏi tổng sau khi mọi cập nhật hoàn tất, có thể kết hợp cả hai công cụ:

```text
1. Dùng mảng hiệu ghi các cập nhật: O(q).
2. Khôi phục ma trận cuối: O(nm).
3. Xây tổng tiền tố của ma trận cuối: O(nm).
4. Trả k truy vấn tổng hình chữ nhật: O(k).
```

Tổng là `O(nm + q + k)`, không phải nhân số cập nhật với diện tích hay nhân số truy vấn với số ô.

Có thể ghép khôi phục và xây bảng tổng vào một vòng duyệt theo một thiết kế rõ, nhưng phải giữ đủ giá trị cuối từng ô và tổng tiền tố cần dùng. Hai bảng có cùng kích thước không có nghĩa cùng ý nghĩa; dùng một bảng thay bảng kia mà không biến đổi đúng sẽ cho kết quả sai.

### Khi các thao tác xen kẽ

Nếu sau mỗi cập nhật phải trả ngay tổng theo trạng thái ở thời điểm đó, chờ gom tất cả cập nhật rồi mới trả mọi truy vấn sẽ làm sai ý nghĩa thời gian.

Khôi phục cả bảng sau từng cập nhật có thể đúng nhưng tốn `O(nm)` mỗi lần. Tổng tiền tố tĩnh cũng có thể phải xây lại nhiều ô sau thay đổi. Khi ấy cần xem cấu trúc động hai chiều hoặc một kỹ thuật ngoại tuyến khác thật sự phù hợp loại thao tác và ràng buộc.

Không mặc định một cây Fenwick hai chiều cơ bản tự hỗ trợ mọi tổ hợp cập nhật điểm, cập nhật vùng, truy vấn điểm và truy vấn vùng với cùng công thức. Mỗi biến thể cần một mô hình và chứng minh riêng.

## 12. Hai quy ước chỉ số đều dùng được nếu nhất quán

### Chỉ số từ 1, đoạn đóng của bài

```text
Truy vấn (r1,c1)..(r2,c2):
P[r2][c2] − P[r1−1][c2] − P[r2][c1−1] + P[r1−1][c1−1].

Cộng vùng:
D[r1][c1] += v
D[r2+1][c1] -= v
D[r1][c2+1] -= v
D[r2+1][c2+1] += v.
```

### Chỉ số từ 0, vùng nửa mở

Định nghĩa `P[r][c]` là tổng những ô có chỉ số hàng nhỏ hơn r, chỉ số cột nhỏ hơn c. Vùng cần hỏi:

```text
[r1, r2) × [c1, c2).
```

Khi đó:

```text
sum = P[r2][c2] − P[r1][c2] − P[r2][c1] + P[r1][c1].
```

Với bảng hiệu theo quy ước tương ứng:

```text
D[r1][c1] += v
D[r2][c1] -= v
D[r1][c2] -= v
D[r2][c2] += v.
```

Hai góc kết thúc đã là vị trí ngay sau vùng, nên không thêm 1 nữa. Diện tích là `(r2 - r1) × (c2 - c1)`.

Sai lầm phổ biến là giữ đầu vào đóng nhưng dùng công thức nửa mở mà không đổi góc cuối, hoặc đã đổi sang nửa mở rồi vẫn cộng thêm 1. Cách tránh là viết định nghĩa bằng bất đẳng thức trước khi cài.

## 13. Bộ nhớ hai chiều phải tính theo tích kích thước

Một bảng `(n + 1) × (m + 1)` không có bộ nhớ `O(n + m)`. Số ô là tích, nên phần dữ liệu là `O(nm)`.

Với `n = m = 1000`, bảng tổng có `1001² = 1002001` ô. Nếu mỗi ô là số 64 bit 8 byte, phần phần tử đang dùng cần:

```text
1002001 × 8 = 8016008 byte.
```

Đây chưa gồm đối tượng quản lý từng hàng, bộ cấp phát, bộ đệm và môi trường chạy. Giữ dữ liệu gốc, hiệu, kết quả cuối và tiền tố cuối cùng lúc có thể nhân khoản dữ liệu lớn lên nhiều lần.

`vector<vector<T>>` lưu các hàng qua các vùng riêng theo giao diện, không phải một khối liên tục duy nhất cho cả bảng. Một mảng phẳng có thể giúp quản lý vùng liên tiếp, nhưng lúc đó phải kiểm tra công thức chỉ số `row * width + column` và kiểu của phép nhân.

Trong Python, cấu trúc danh sách lồng có cách lưu tham chiếu và đối tượng khác với mảng nguyên thủy C++. Đặc biệt:

```python
# Cac hang tham chieu cung mot danh sach, de gay sai khi cap nhat.
bad = [[0] * (m + 2)] * (n + 2)

# Tao tung hang doc lap.
good = [[0] * (m + 2) for _ in range(n + 2)]
```

Sửa một ô của `bad` có thể xuất hiện ở nhiều hàng do dùng chung đối tượng. Đây là lỗi biểu diễn tham chiếu được ngôn ngữ quy định, không phải công thức hiệu hai chiều sai.

## 14. Giới hạn của miền tọa độ lớn và nén tọa độ

Nếu tọa độ hàng, cột lên tới `10^9`, cấp một bảng đầy đủ là không khả thi chỉ vì số cập nhật nhỏ. Cần khai thác tính thưa, xử lý sự kiện hoặc một biểu diễn khác phù hợp yêu cầu.

Nén tọa độ giữ thứ tự và quan hệ bằng nhau, nhưng không giữ độ dài vật lý. Nếu đề hỏi diện tích hoặc tổng có trọng số theo kích thước ô, không được lấy chênh lệch hạng nén thay cho khoảng cách gốc.

Ngay cả sau nén, số hàng phân biệt nhân số cột phân biệt vẫn có thể quá lớn. Có `O(q)` tọa độ mỗi chiều không đồng nghĩa bảng đầy đủ chỉ có `O(q)` ô; tích có thể là `O(q²)`.

Trước khi mở rộng kỹ thuật, hãy tính số ô thật, thông tin cần giữ và ý nghĩa mỗi ô sau biến đổi. Tổng tiền tố và mảng hiệu là các phép toán trên một biểu diễn; biểu diễn quá lớn vẫn làm lời giải không khả thi.
## 15. Thiết kế kiểm thử theo các biên hai chiều

Các ca nhỏ nên gồm:

| Ca | Nguy cơ nhắm tới |
| --- | --- |
| Ma trận `1 × 1` | Khởi tạo, ô riêng và mọi biên cùng lúc |
| Một hàng, nhiều cột | Công thức có rút đúng về tổng đoạn không? |
| Nhiều hàng, một cột | Không đổi nhầm hàng và cột |
| Hình chữ nhật không vuông | Nhầm n với m hoặc r với c |
| Vùng toàn ma trận | Ghi các góc đệm `n+1`, `m+1` |
| Vùng chỉ ở hàng cuối hoặc cột cuối | Dừng tác động đúng sau biên |
| Giá trị âm và cập nhật âm | Các dấu cộng, trừ giữ đúng |
| Hai vùng rời nhau | Không lan tác động sang vùng giữa |
| Hai vùng giao nhau | Vùng giao cộng đủ cả hai |
| Hai cập nhật đối nhau trên cùng vùng | Khôi phục trở lại giá trị ban đầu |
| Cập nhật v bằng 0 | Không thay đổi dữ liệu |
| Nhiều lần cùng một ô | Bộ đếm và kiểu số đủ rộng |

Ma trận vuông dễ che việc đổi hàng và cột vì kích thước vẫn hợp lệ. Một bảng `2 × 5` với giá trị khác nhau ở các biên thường hữu ích hơn chỉ thử `3 × 3` toàn số bằng nhau.

### Ca một ô

Bảng `1 × 1`, cộng `5` rồi `-2` vào `(1,1)..(1,1)`. Kết quả cuối phải là `3`. Bốn góc của mỗi cập nhật có thể dùng đến hàng 2, cột 2 của bảng đệm.

Nếu chỉ cấp bảng `n + 1` hàng theo cách có chỉ số `0..n`, truy cập `n + 1` không có phần tử hợp lệ. Cần đối chiếu **chỉ số lớn nhất thật sự được ghi** với số phần tử được cấp, không chỉ nhớ “có thêm một hàng”.

### Ca phân biệt dấu của góc giao

Dùng bảng ít nhất `3 × 3`, chỉ cộng vào một ô giữa. Sau khôi phục, mọi ô ngoài phải bằng 0. Nếu dấu ở góc dưới phải bị viết âm, tác động sai có thể xuất hiện khi đi qua cả biên hàng và biên cột.

Đừng chỉ kiểm tra các ô nằm trong vùng cập nhật. Một lỗi hủy tác động thường làm vùng trong đúng nhưng vùng phía dưới hoặc bên phải sai.

## 16. Đối chiếu bằng lời giải trực tiếp trên bảng nhỏ

Trên `n`, `m` nhỏ, có thể giữ một ma trận tham chiếu và với mỗi cập nhật, duyệt từng ô:

```python
def direct_add(matrix, r1, c1, r2, c2, value):
    # Giao dien nay dung chi so tu 0, hai dau dong.
    for row in range(r1, r2 + 1):
        for column in range(c1, c2 + 1):
            matrix[row][column] += value
```

Đoạn tham chiếu cố ý dùng chỉ số Python từ 0 và ghi rõ quy ước. Nếu đầu vào từ 1, cần chuyển từng tọa độ đúng một lần trước khi gọi. Không vừa chuyển về 0 vừa tiếp tục dùng công thức góc đệm của một quy ước khác trong cùng hàm.

Sau khi xử lý cùng danh sách cập nhật:

1. Khôi phục bảng hiệu.
2. So mọi ô với ma trận trực tiếp.
3. Nếu khác, lưu tọa độ ô sai đầu tiên và toàn bộ cập nhật dẫn tới nó.
4. Rút gọn danh sách hoặc vùng cập nhật nhưng giữ dữ liệu hợp lệ và lỗi còn tái hiện.

Với tổng tiền tố, dùng một hàm cộng trực tiếp vùng nhỏ để so từng truy vấn. Bao gồm hình chữ nhật một ô, toàn bảng, chạm cạnh và nằm bên trong.

Nguồn tham chiếu cũng cần được kiểm tra bằng những ca tính tay. Hai bản cùng chuyển chỉ số sai có thể khớp nhau mà vẫn sai đặc tả. Bản trực tiếp nên giữ cách lập luận đơn giản, không sao chép chính công thức bốn góc đang bị kiểm tra.

## 17. Các quan hệ tổng thể có thể dùng để kiểm tra thêm

Một số tính chất giúp bổ sung kiểm thử:

### Tổng thay đổi bằng giá trị nhân số ô

Một cập nhật `v` trên hình chữ nhật có diện tích ô `area` làm tổng toàn bảng tăng đúng `v × area`. Với nhiều cập nhật, cộng các thay đổi ấy.

Phép nhân kiểm tra cũng cần kiểu đủ rộng. Không tạo một “đáp án tham chiếu” bị tràn rồi quy sai cho bảng hiệu.

### Cập nhật đối nhau triệt tiêu

Cộng `v`, rồi cộng `-v` trên cùng vùng phải tạo tổng thay đổi 0 ở mọi ô. Nếu có một trạng thái nền A, kết quả quay về A.

### Hoán đổi thứ tự các phép cộng không đổi kết quả cuối

Vì phép toán là cộng, cùng một danh sách cập nhật ở thứ tự khác cho cùng ma trận cuối. Nếu kết quả đổi, có thể đang lẫn phép gán với phép cộng, khôi phục quá sớm hoặc giữ trạng thái sai.

Tính chất này không áp dụng cho chuỗi có phép gán hoặc cho đầu ra truy vấn tại từng thời điểm. Đổi thứ tự cập nhật trước một truy vấn có thể làm thay đổi trạng thái mà truy vấn ấy cần quan sát.

### Chia một vùng thành hai phần không giao nhau

Cộng v vào một hình chữ nhật tương đương cộng v vào hai hình chữ nhật tạo thành một phân hoạch của vùng đó. Cần chia đúng tại một biên để không bỏ hoặc nhân đôi hàng, cột.

Các tính chất không thay thế so từng ô, nhưng giúp tìm lỗi theo những nguồn bằng chứng khác nhau.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hậu quả | Cách làm rõ |
| --- | --- | --- |
| Tổng tiền tố hai chiều là `O(n+m)` | Bỏ tích số ô | Tính `n × m` và số byte mỗi ô |
| Chỉ cần trừ hai vùng để hỏi hình chữ nhật | Đếm sai phần giao | Viết đủ bốn hệ số theo từng ô |
| Góc cuối của cập nhật là `r2,c2` | Ngừng tác động trước hàng hoặc cột cuối | Với đoạn đóng, dùng vị trí sau vùng |
| Bảng đệm chỉ cần xét khi in | Vẫn có truy cập sai lúc ghi dấu | Cấp đủ các góc ngoài cần ghi |
| Ô của D đã là giá trị cuối | Trả dữ liệu góc thay vì tác động tích lũy | Khôi phục bằng tiền tố trước |
| Khôi phục D xong rồi tiếp tục ghi hiệu như cũ | Trộn hai cách biểu diễn | Giữ rõ giai đoạn hoặc cấu trúc khác |
| Mảng hiệu xử lý luôn phép gán | Mô hình tuyến tính không còn đúng | Phân tích loại cập nhật riêng |
| Gộp cập nhật rồi trả truy vấn vốn xen kẽ | Sai trạng thái theo thời gian | Đọc đúng thứ tự thao tác yêu cầu |
| Dùng `int` vì mỗi v nhỏ | Tổng ô hoặc vùng vượt kiểu | Tính cận theo số cập nhật và số ô |
| Nén tọa độ rồi lấy hạng làm độ dài | Sai diện tích hoặc trọng số | Giữ độ dài thật của các khoảng |

Mỗi lỗi đều có thể xuất hiện dù hai công thức nhìn rất giống nhau. Hãy gắn tên bảng với ý nghĩa của nó tại đúng thời điểm thay vì chỉ dựa vào ký tự P hoặc D.

## 19. Một quy trình cài đặt trước khi nộp

1. Viết rõ hình chữ nhật đóng hay nửa mở, chỉ số từ 0 hay 1.
2. Xác định ma trận có thay đổi không và khi nào cần trả truy vấn.
3. Định nghĩa chính xác mỗi ô của bảng phụ.
4. Suy công thức bằng việc cộng, trừ vùng hoặc khai triển tác động theo hàng và cột.
5. Tính chỉ số nhỏ nhất, lớn nhất mà mã truy cập và cấp bảng đệm phù hợp.
6. Tính cận số học cho ô gốc, hiệu, giá trị cuối và tổng vùng cần trả.
7. Đếm số ô và các bảng cùng tồn tại để ước lượng bộ nhớ.
8. Kiểm tra ca nhỏ bằng tay và đối chiếu bảng trực tiếp trên miền nhỏ.
9. Chạy dữ liệu lớn có mục tiêu nếu thời gian hoặc bộ nhớ còn là rủi ro.

Với nhiều bộ kiểm thử, đặt lại mọi bảng hoặc những vị trí đã dùng theo một thiết kế đúng. Dấu tại hàng, cột đệm cũng có thể còn dữ liệu nếu tái sử dụng vùng lưu. Chỉ xóa vùng sẽ in chưa chắc đã xóa mọi ô mà một ca sau có thể đọc trong công thức.

Đừng tăng mọi kích thước tùy ý để làm lỗi biến mất. Phải giải thích được vì sao ô `n + 1`, `m + 1` được dùng và vì sao không có truy cập ngoài phần đã cấp. Cận tài nguyên được xây từ cùng phân tích đó.

## 20. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Tổng vùng.** Với ma trận ở mục 4, tính lại tổng `(2,2)..(3,4)` bằng phép cộng trực tiếp và bằng bốn ô P. Vì sao góc giao được cộng lại?

**Bài 2 — Hàng đầu, cột đầu.** Khi `r1 = 1` hoặc `c1 = 1`, những chỉ số nào trong công thức trở thành 0? Vì sao hàng, cột 0 làm công thức thống nhất?

**Bài 3 — Bốn góc cập nhật.** Cộng 7 vào `(2,3)..(4,5)` trong bảng có đủ kích thước. Hãy ghi bốn vị trí và dấu. Nếu cộng -7 thay vì 7, cần đổi những dấu thế nào theo công thức v?

**Bài 4 — Vùng đệm.** Ma trận chỉ có `n` hàng, `m` cột thật. Cập nhật toàn bảng dùng góc nào ngoài vùng thật? Vì sao khai báo chỉ tới chỉ số n, m chưa đủ cho mã ghi trực tiếp bốn góc?

**Bài 5 — Ví dụ chồng nhau.** Với hai cập nhật ở mục 8, giá trị cuối tại `(2,3)`, `(3,3)` là bao nhiêu? Tổng toàn ma trận bằng bao nhiêu và có thể kiểm tra bằng diện tích thế nào?

**Bài 6 — Biểu diễn.** Sau khi tích lũy tại chỗ bảng D, nó lưu hiệu ban đầu hay giá trị cuối? Có thể ghi tiếp bốn dấu cập nhật mới rồi dùng ngay các ô như kết quả hoàn chỉnh không?

**Bài 7 — Thứ tự thao tác.** Có cập nhật rồi hỏi tổng, lại cập nhật rồi hỏi tổng. Vì sao cộng cả hai cập nhật trước khi trả truy vấn đầu có thể sai? Mô hình cập nhật trước, truy vấn sau khác ở đâu?

**Bài 8 — Bộ nhớ.** Bảng P có `(1000 + 1)²` ô, mỗi ô 8 byte. Phần phần tử cần bao nhiêu byte? Nếu còn giữ A, D và B riêng, có thể chỉ tính một bảng không?

**Bài 9 — Quy ước.** Đổi vùng đóng từ 1 thành vùng nửa mở từ 0. Những biên kết thúc nào cần được chuyển? Vì sao công thức nửa mở không tự có `+1` tại góc ngừng tác động?

**Bài 10 — Kiểm thử.** Một lỗi làm vùng trong cập nhật đúng nhưng vùng dưới bên phải bị lệch. Vì sao chỉ kiểm tra ô trong vùng chưa đủ? Quan hệ bốn dấu nào đáng xem lại?

### Gợi ý tự đối chiếu

1. Tổng trực tiếp là `4+5+2+1+6+3=21`. Theo P là `24-2-2+1=21`. Phần góc trên trái bị hai phép trừ cùng loại nên phải cộng lại một lần.
2. `r1-1` hoặc `c1-1` bằng 0. Tổng vùng rỗng bằng 0, nên không cần truy cập chỉ số âm hay tạo công thức riêng.
3. `D[2][3]+=7`, `D[5][3]-=7`, `D[2][6]-=7`, `D[5][6]+=7`. Với v âm, vẫn dùng mẫu cộng v, trừ v, trừ v, cộng v; các giá trị số đổi theo dấu của v.
4. Các góc có hàng `n+1`, cột `m+1`. Cần các phần tử thật ở những chỉ số ấy trong bảng đệm, dù không in chúng.
5. Ô `(2,3)` bằng 1, ô `(3,3)` bằng -2. Tổng là `3×6-2×4=10`, khớp tổng từng hàng của ma trận cuối.
6. Nó đã là giá trị cuối ở miền đã khôi phục. Không trộn ghi hiệu mới với bảng tích lũy rồi dùng ngay; phải có thiết kế giai đoạn hoặc cấu trúc hỗ trợ đúng.
7. Truy vấn đầu phải quan sát trạng thái trước cập nhật thứ hai. Mô hình tĩnh sau mọi cập nhật chỉ trả kết quả của trạng thái cuối, không giữ mọi thời điểm.
8. `8016008` byte cho phần tử đang dùng. Phải tính mọi vùng cùng tồn tại cùng chi phí quản lý, bộ đệm và môi trường, không chỉ một bảng.
9. Vùng hàng `[r1,r2]` theo 1 trở thành `[r1-1,r2)` theo 0, tương tự cột. Biên trên của vùng nửa mở đã là vị trí ngay sau vùng, nên không cộng thêm 1 lần nữa.
10. Các dấu âm và dương ở vị trí ngừng tác động phải hủy đúng bên ngoài. Đặc biệt xem dấu cộng cuối ở góc vượt cả hai biên, cùng quá trình tích lũy phần giao.

Tổng tiền tố và mảng hiệu hai chiều cùng dựa vào việc kiểm soát phần giao theo hàng và cột. Hãy giữ rõ ý nghĩa bảng, quy ước biên và giai đoạn xử lý; sau đó tính cả tích kích thước, tổng cộng dồn và bộ nhớ cùng tồn tại. Những bước ấy giúp công thức bốn góc trở thành một lời giải có thể chứng minh, cài đúng và tự kiểm tra.