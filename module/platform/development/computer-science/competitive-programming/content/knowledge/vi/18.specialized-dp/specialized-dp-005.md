# Quy hoạch động theo cấu hình biên cho lưới hẹp

Một lưới có hàng nghìn cột nhưng chỉ vài hàng có thể chứa rất nhiều ô, trong khi tương tác giữa phần đã xử lý và phần chưa xử lý chỉ đi qua một biên nhỏ. Quy hoạch động theo cấu hình biên, thường gọi là profile DP, tận dụng điều đó: giữ thông tin cần thiết trên biên thay vì lưu toàn bộ cách sắp xếp ở phần đã hoàn thành.

Bài toán lát domino là ví dụ trực quan. Khi quét từng cột từ trái sang phải, những domino đặt hoàn toàn bên trái không còn ảnh hưởng đến lựa chọn về sau. Chỉ các domino nằm ngang đang nhô từ cột trước sang cột hiện tại cần được nhớ. Một bitmask cao bằng chiều hẹp của lưới mô tả đúng phần thông tin này.

Bài học xây dựng trạng thái, sinh chuyển bằng đệ quy, viết chương trình C++17, phân tích giới hạn và mở rộng sang ô cấm. Phần cuối giải thích những tình huống mà chỉ biết ô biên đã chiếm hay chưa vẫn chưa đủ.

## 1. Nhận diện lưới hẹp và chọn hướng quét

Giả sử lưới có `R` hàng và `C` cột. Một mask theo cột cần `R` bit, nên có `2^R` cấu hình. Nếu quét theo hàng, một mask tương tự cần `C` bit.

Với bài lát domino cho phép cả hai hướng và không có điều kiện phân biệt hướng, có thể xoay cách nhìn để đặt:

```text
H = min(R, C): chiều cao của biên, là chiều hẹp.
W = max(R, C): số cột được xử lý.
```

Khi đó phần tăng theo hàm mũ phụ thuộc `H`, thay vì toàn bộ diện tích `R × C`.

Ví dụ:

| Kích thước ban đầu | Số bit nên dùng cho biên | Số mask |
|---|---:|---:|
| `3 × 1000` | 3 | 8 |
| `1000 × 3` | 3 | 8 |
| `10 × 1000` | 10 | 1024 |
| `100 × 100` | 100 | Quá lớn cho cách liệt kê mọi mask trực tiếp |

Có diện tích lớn chưa đủ để kết luận profile DP không dùng được; cần xem độ rộng của biên. Ngược lại, việc lưu được một mask bằng số nguyên không có nghĩa là có thể cấp phát và duyệt mọi mask của nó.

Nếu đề có chi phí phụ thuộc hướng đặt, điều kiện theo hàng hoặc ô cấm, thao tác đổi hướng phải biến đổi cả dữ liệu liên quan. Không chỉ đổi hai kích thước rồi giữ nguyên cách đọc và ý nghĩa tọa độ.

## 2. Biên cần lưu điều gì?

Hãy đặt một đường thẳng đứng giữa hai cột:

```text
Các cột đã hoàn thành | Cột đang chuẩn bị xử lý và phần bên phải
```

Một domino có kích thước `1 × 2` hoặc `2 × 1` chỉ nằm trong một cột hoặc nối hai cột kề nhau. Vì vậy, nó ảnh hưởng qua biên khi nằm ngang và bắt đầu tại cột ngay trước biên.

Trong bài này, quy ước:

```text
Bit r của incomingMask bằng 1:
ô hàng r của cột hiện tại đã bị chiếm bởi domino nằm ngang từ cột trước.

Bit r bằng 0:
ô ấy chưa được chiếm từ bên trái và cần được phủ trong bước xử lý cột.
```

Chỉ số hàng từ `0` đến `H - 1`. Bit `0` tương ứng hàng trên cùng theo cách đánh số của bài. Khi viết mask thành chuỗi nhị phân, bit `0` vẫn nằm bên phải; vị trí trong chuỗi không tự biểu diễn vị trí hình học từ trên xuống.

Ví dụ `H = 4`, mask `0101₂` có bit `0`, `2` bật, nghĩa là hai ô tại hàng `0`, `2` đã có domino từ cột trước kéo sang.

Các tài liệu có thể dùng bit `1` cho ô trống hoặc ô bị chiếm. Cả hai quy ước đều có thể đúng nếu định nghĩa và phép chuyển nhất quán. Phải chọn một quy ước rõ ràng trước khi viết mã.

## 3. Bài toán mẫu: đếm cách lát kín hình chữ nhật

### Đề bài

Cho lưới hình chữ nhật `R × C`. Đếm số cách phủ kín bằng domino kích thước `1 × 2` và `2 × 1`.

Yêu cầu:

- Mỗi ô thuộc đúng một domino.
- Không có domino chồng lên nhau.
- Không có domino nằm ra ngoài lưới.
- Các domino không được phân biệt bằng nhãn; hai cách khác nhau khi cách ghép các ô thành domino khác nhau.

In kết quả modulo `1000000007`.

Ràng buộc:

```text
1 ≤ R, C ≤ 1000
min(R, C) ≤ 10
```

Đầu vào là một dòng `R C`. Đầu ra là một số nguyên.

Ví dụ:

```text
Input
2 3

Output
3
```

Ba cách gồm:

1. Ba domino dọc, mỗi domino phủ một cột.
2. Hai domino ngang phủ hai hàng của hai cột đầu, một domino dọc ở cột cuối.
3. Một domino dọc ở cột đầu, hai domino ngang phủ hai hàng của hai cột cuối.

Nếu diện tích lưới lẻ, không thể lát kín vì mỗi domino phủ đúng hai ô. Có thể trả `0` ngay. Diện tích chẵn là điều kiện cần; với các biến thể có ô cấm, nó không phải điều kiện đủ.

Một bài luyện cùng dạng là [CSES: Counting Tilings](https://cses.fi/problemset/task/2181/), yêu cầu đếm cách lát domino trên một hình chữ nhật có một chiều nhỏ.

## 4. Định nghĩa trạng thái ở thời điểm trước một cột

Sau khi chọn chiều hẹp `H` và chiều dài `W`, đánh số cột từ `0` đến `W - 1`.

Đặt:

```text
dp[c][mask] = số cấu hình lát một phần mà:
              - mọi ô ở các cột nhỏ hơn c đã được phủ đúng một lần;
              - không có domino nào bắt đầu trong phần chưa xử lý;
              - các domino từ cột c - 1 nhô sang cột c
                chiếm đúng những hàng có bit 1 trong mask.
```

Các domino dọc và những domino ngang đã nằm hoàn toàn trong phần bên trái không cần được lưu riêng. Chúng chỉ đóng góp số cách vào ô DP.

Khởi tạo:

```text
dp[0][0] = 1.
Mọi mask khác ở cột 0 có số cách bằng 0.
```

Trước cột đầu không có cột nào bên trái, nên không có domino nào nhô vào. Cấu hình rỗng là một cách bắt đầu, vì vậy số cách của cơ sở là `1`, không phải `0`.

Khi đi hết `W` cột, đáp án là:

```text
dp[W][0].
```

Mask cuối bằng `0` nghĩa là không còn domino nào nhô ra ngoài bên phải. Không lấy tổng mọi mask cuối; không lấy mask toàn bit `1` chỉ vì muốn “mọi ô đã được lấp”. Trong quy ước này, mask mô tả phần nhô vào cột kế tiếp, không phải bản đồ tất cả ô đã lát.

Trong cách sinh chuyển ở phần sau, các hình thức nhô ra ở cột cuối sẽ bị loại trước khi cập nhật, để mọi cấu hình được giữ đều nằm trong lưới.

## 5. Sinh một chuyển trạng thái bằng cách lấp cột hiện tại

Giả sử có `incomingMask`. Cần phủ hết những ô còn trống của cột hiện tại và tạo `outgoingMask` cho cột kế tiếp.

Xử lý các hàng từ trên xuống. Ở hàng `r`:

### Trường hợp ô đã bị chiếm từ trái

Nếu bit `r` của `incomingMask` bật, không đặt thêm domino vào ô ấy. Chuyển sang hàng tiếp theo.

### Trường hợp ô chưa bị chiếm

Có tối đa hai cách:

1. **Đặt domino ngang:** phủ ô hiện tại và ô cùng hàng ở cột kế tiếp. Bật bit `r` trong `outgoingMask`, rồi chuyển sang hàng tiếp theo. Ở cột cuối, cách tạo outgoing khác `0` sẽ bị loại.
2. **Đặt domino dọc:** phủ hai ô tại hàng `r` và `r + 1` trong cùng cột. Cần `r + 1 < H` và ô hàng dưới chưa bị domino từ trái chiếm. Sau đó bỏ qua cả hai hàng.

Khi đã xử lý hết `H` hàng, cột hiện tại được phủ kín. `outgoingMask` là một đích chuyển hợp lệ về mặt hình dạng giữa hai cột.

Ta luôn chọn ô trống đầu tiên theo thứ tự quét. Nhờ vậy, một cách lát cục bộ không bị sinh lại chỉ vì đặt các domino độc lập theo một thứ tự khác.

### Mã sinh các mask đích

```cpp
void buildTransitions(int row, int height,
                      int incomingMask, int outgoingMask,
                      std::vector<int>& destinations) {
    if (row == height) {
        destinations.push_back(outgoingMask);
        return;
    }

    int bit = 1 << row;
    if ((incomingMask & bit) != 0) {
        buildTransitions(row + 1, height, incomingMask,
                         outgoingMask, destinations);
        return;
    }

    // Domino ngang: nhô sang cột kế tiếp ở cùng hàng.
    buildTransitions(row + 1, height, incomingMask,
                     outgoingMask | bit, destinations);

    // Domino dọc: chiếm hai hàng liên tiếp của cột hiện tại.
    if (row + 1 < height &&
        (incomingMask & (1 << (row + 1))) == 0) {
        buildTransitions(row + 2, height, incomingMask,
                         outgoingMask, destinations);
    }
}
```

Khi đặt domino dọc, không cần sửa `incomingMask` trong hàm này vì lời gọi tiếp theo nhảy qua cả hai hàng vừa phủ. Hàm không quay lại lựa chọn một ô đã xử lý ở phía trên.

Cách điền phần còn trống của một dải rồi chuyển sang dải tiếp theo là ý tưởng cơ bản của [cp-algorithms: Dynamic Programming on Broken Profile](https://cp-algorithms.com/dynamic_programming/profile-dynamics.html). Bài này dùng quy ước mask ô đã bị chiếm từ trái như đã định nghĩa.

## 6. Kiểm tra chuyển bằng điều kiện trên hai mask

Gọi `in` là mask đi vào và `out` là mask đi ra. Một chuyển hợp lệ trong lưới không có ô cấm cần:

```text
(in & out) == 0.
```

Một ô không thể vừa nhận domino từ trái vừa bắt đầu domino ngang sang phải.

Những hàng không thuộc cả `in` lẫn `out` phải được phủ bằng domino dọc trong cột hiện tại. Vì domino dọc phủ hai hàng kề nhau, mỗi đoạn liên tiếp gồm các hàng còn lại phải có độ dài chẵn.

Ví dụ với `H = 4`:

```text
in  = 0000
out = 1001
```

Hai hàng ở giữa còn lại liên tiếp và có thể phủ bởi một domino dọc. Đây là chuyển hợp lệ.

Ngược lại:

```text
in  = 0000
out = 0101
```

Hai hàng còn lại nằm tách rời, mỗi đoạn còn trống dài `1`, nên không thể ghép dọc.

Điều kiện hai mask không giao nhau chưa đủ; cần kiểm tra phần còn lại có thể lấp kín. Mô tả này hữu ích để tự đối chiếu bộ sinh chuyển trên các chiều cao nhỏ.

Với domino không nhãn trong một cột, khi `in`, `out` đã cố định, phần còn lại chỉ có thể ghép dọc theo từng cặp trong mỗi đoạn liên tiếp. Vì vậy mỗi cặp mask hợp lệ tương ứng đúng một cách điền cột. Ở các bộ hình phức tạp hơn, nhiều cách điền có thể cho cùng một cặp mask; khi đó phải giữ số lượng chuyển thay vì tùy ý gộp các mask đích trùng nhau.

## 7. Ví dụ đầy đủ với chiều cao hai ô

Với `H = 2`, có bốn mask. Mỗi mask được viết bằng hai bit:

| Mask đi vào | Các mask đi ra | Giải thích |
|---|---|---|
| `00` | `00`, `11` | Một domino dọc, hoặc hai domino ngang |
| `01` | `10` | Hàng 0 đã bị chiếm; hàng 1 phải đặt ngang |
| `10` | `01` | Hàng 1 đã bị chiếm; hàng 0 phải đặt ngang |
| `11` | `00` | Cả cột đã được domino từ trái phủ, không đặt thêm |

Từ cơ sở mask `00` có một cách, nếu tạm xét các chuyển giữa những cột còn có thể kéo dài sang phải:

| Số cột đã hoàn thành | Số cách tại mask `00` | Số cách tại mask `11` |
|---:|---:|---:|
| 0 | 1 | 0 |
| 1 | 1 | 1 |
| 2 | 2 | 1 |

Đến cột thứ ba là cột cuối của lưới `2 × 3`:

- Hai cấu hình tại mask `00` chỉ được chuyển về `00` bằng domino dọc.
- Một cấu hình tại mask `11` chuyển về `00` vì cột cuối đã được phủ từ trái.
- Những chuyển nhô thêm sang bên phải bị loại.

Kết quả tại mask `00` là `2 + 1 = 3`.

Nếu xây bảng chuyển chung cho một dải dài bất kỳ rồi không loại ngay các mask nhô ra ở cột cuối, vẫn có thể chỉ lấy mask `0` sau `W` bước. Tuy nhiên, cần hiểu các mask cuối khác `0` là cấu hình chưa hợp lệ cho hình chữ nhật đích. Chương trình dưới đây chọn loại chúng ngay trong bước cuối.

## 8. Tiền xử lý chuyển và cuộn hai lớp

Lưới mẫu không có ô cấm, mọi cột có cùng hình dạng. Với một chiều cao `H` cố định, tập mask đích chỉ phụ thuộc mask đầu vào, không phụ thuộc số thứ tự cột.

Có thể sinh trước:

```text
transitions[in] = danh sách các outgoingMask hợp lệ khi lấp một cột.
```

Sau đó mỗi cột chỉ thực hiện cộng số cách:

```text
next[out] += current[in]
```

cho mọi chuyển `in → out` phù hợp biên phải.

Phải đặt `next` về `0` trước mỗi cột. Đây là cập nhật cộng dồn; giữ dữ liệu cũ trong vùng đích sẽ trộn số cách của nhiều lớp.

Không cập nhật trực tiếp trên cùng một mảng theo giá trị mask tăng hoặc giảm. Quan hệ chuyển giữa các mask không đơn điệu theo giá trị số: với chiều cao hai, có cả `00 → 11` lẫn `11 → 00`. Ghi đè tại chỗ có thể dùng ngay kết quả mới của cùng cột.

Chỉ số cột mới là chiều tạo thứ tự DP. Dùng hai mảng tách nguồn và đích giữ đúng ranh giới đó.

## 9. Chương trình C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

void buildTransitions(int row, int height,
                      int incomingMask, int outgoingMask,
                      std::vector<int>& destinations) {
    if (row == height) {
        destinations.push_back(outgoingMask);
        return;
    }

    int bit = 1 << row;
    if ((incomingMask & bit) != 0) {
        buildTransitions(row + 1, height, incomingMask,
                         outgoingMask, destinations);
        return;
    }

    buildTransitions(row + 1, height, incomingMask,
                     outgoingMask | bit, destinations);

    if (row + 1 < height &&
        (incomingMask & (1 << (row + 1))) == 0) {
        buildTransitions(row + 2, height, incomingMask,
                         outgoingMask, destinations);
    }
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int rows, cols;
    std::cin >> rows >> cols;

    int height = std::min(rows, cols);
    int width = std::max(rows, cols);

    if ((1LL * height * width) % 2 != 0) {
        std::cout << 0 << '\n';
        return 0;
    }

    int stateCount = 1 << height;
    std::vector<std::vector<int>> transitions(stateCount);
    for (int mask = 0; mask < stateCount; ++mask) {
        buildTransitions(0, height, mask, 0, transitions[mask]);
    }

    const long long MOD = 1000000007LL;
    std::vector<long long> current(stateCount, 0);
    std::vector<long long> next(stateCount, 0);
    current[0] = 1;

    for (int col = 0; col < width; ++col) {
        std::fill(next.begin(), next.end(), 0);

        for (int incomingMask = 0;
             incomingMask < stateCount; ++incomingMask) {
            if (current[incomingMask] == 0) {
                continue;
            }

            for (int outgoingMask : transitions[incomingMask]) {
                if (col == width - 1 && outgoingMask != 0) {
                    continue;
                }

                next[outgoingMask] += current[incomingMask];
                if (next[outgoingMask] >= MOD) {
                    next[outgoingMask] -= MOD;
                }
            }
        }

        current.swap(next);
    }

    std::cout << current[0] << '\n';
    return 0;
}
```

### Các chi tiết cần gắn với định nghĩa

- `current[0] = 1` mô tả cấu hình rỗng trước cột đầu.
- `incomingMask` không thay đổi trong lúc sinh một chuyển; vị trí đệ quy thể hiện phần cột đã xử lý.
- `outgoingMask` được tạo từ `0`, chỉ bật hàng có domino ngang mới.
- Cột cuối chỉ nhận các chuyển có outgoing bằng `0`.
- Sau `swap`, `current` chứa lớp vừa tính; `next` sẽ được xóa trước lượt tiếp theo.
- Đáp án lấy ở `current[0]`, không cộng tất cả phần tử.

Mỗi số trong hai mảng được giữ nhỏ hơn `MOD`. Khi cộng hai phần dư, tổng nhỏ hơn `2 × MOD`; trừ một lần là đủ. Mã dùng `long long` cho các giá trị cộng dồn.

Điều kiện `current[mask] == 0` chỉ bỏ một đóng góp bằng `0` trong phép tính modulo. Không suy ra rằng mask ấy chắc chắn không có cấu hình thật, vì số cách dương vẫn có thể chia hết cho `MOD`. Nếu bài đồng thời cần kiểm tra khả thi độc lập, phải lưu hoặc suy ra tính khả thi bằng thông tin thích hợp.

## 10. Chứng minh không bỏ sót và không đếm trùng

### Bộ sinh điền cột đúng

Xét ô đầu tiên theo thứ tự hàng chưa bị domino từ trái chiếm và chưa được xử lý.

Trong một cách lát hợp lệ, domino phủ nó chỉ có thể:

- Nằm ngang, nối sang cột kế tiếp; hoặc
- Nằm dọc với ô ngay dưới trong cùng cột.

Không thể ghép dọc với ô phía trên vì phần phía trên đã được xử lý. Không thể ghép với cột trước vì những domino từ trái đã được cố định bởi incoming mask.

Bộ sinh thử đúng hai khả năng này khi chúng hợp lệ. Với domino dọc, nó bỏ qua hai ô; với domino ngang, nó ghi nhận phần nhô sang cột kế tiếp. Khi hết hàng, cột được phủ kín và không có chồng lấn.

Mỗi cách điền cột xác định duy nhất lựa chọn tại ô trống đầu tiên, rồi tiếp tục xác định duy nhất các lựa chọn sau. Vì vậy, bộ sinh không tạo lại cùng một cách điền chỉ do khác thứ tự đặt quân.

### Bất biến DP theo cột

Trước cột đầu, chỉ cấu hình rỗng có một cách và không có phần nhô vào, đúng với cơ sở.

Giả sử `current[in]` đếm đúng các cấu hình trước một cột. Ghép mỗi cấu hình ấy với một cách điền cột hợp lệ tạo một cấu hình mới có biên outgoing tương ứng. Phần bên trái đã hoàn thành không bị sửa và cột hiện tại được phủ đúng một lần.

Ngược lại, mọi cấu hình mới có thể tách duy nhất thành phần trước cột hiện tại và cách điền trong cột này, gồm những domino bắt đầu tại cột. Nó tương ứng đúng một nguồn và một nhánh sinh.

Do đó phép cộng các đóng góp đếm đủ và không trùng. Ở cột cuối, loại phần nhô ra ngoài rồi lấy biên rỗng, ta thu đúng những cách lát kín toàn bộ lưới.

## 11. Phân tích độ phức tạp theo số chuyển thật

Gọi:

```text
S = 2^H: số mask.
E = tổng số chuyển hợp lệ in → out giữa hai cột.
```

Sau khi có bảng chuyển:

```text
Một cột: O(S + E) trong trường hợp xấu nhất.
Toàn bộ W cột: O(W(S + E)).
Hai mảng DP: O(S).
Danh sách chuyển: O(S + E).
```

Không ghi thời gian chỉ là `O(W × 2^H)` mà bỏ qua việc mỗi mask có thể có nhiều đích.

### Một cận trên đơn giản cho E

Vì incoming và outgoing không giao nhau, mỗi hàng có thể ở một trong ba nhóm:

1. Bị chiếm từ trái.
2. Bắt đầu domino ngang sang phải.
3. Được phủ dọc trong cột hiện tại.

Có không quá `3^H` cách phân loại các hàng. Điều kiện các hàng nhóm thứ ba ghép thành những đoạn chẵn chỉ loại bớt, nên:

```text
E ≤ 3^H.
```

Với bộ sinh đệ quy, mỗi nhánh hoàn chỉnh dài không quá `H`. Một cận trên an toàn cho công việc tiền xử lý là `O(H × 3^H)`. Vậy có thể nêu cận trên tổng:

```text
O(H × 3^H + W(2^H + 3^H)) thời gian.
O(2^H + E + H) bộ nhớ phụ.
```

Đây là cận cho bài domino không có ô cấm và cách sinh đang xét. Không mặc định mọi bài profile DP đều có cùng số chuyển hoặc cùng cận `3^H`.

Với `H = 10`, có `1024` mask và `3^H = 59049`. Số chuyển hợp lệ thật nhỏ hơn cận này. Lợi ích đến từ việc chiều hàm mũ là chiều hẹp, không phải toàn bộ diện tích.

### Nếu thử mọi cặp mask

Có `4^H` cặp incoming, outgoing. Nếu mỗi cặp còn quét `H` hàng để kiểm tra, tiền xử lý trực tiếp có thể tốn `O(H × 4^H)`. Bộ sinh điền ô chỉ tạo các nhánh hợp lệ, tránh kiểm tra nhiều cặp chắc chắn không thể xuất hiện.

## 12. Bộ nhớ của lớp DP và bộ nhớ của toàn chương trình

Nếu lưu đầy đủ mọi lớp, phần số cách có `(W + 1) × 2^H` ô. Nếu chỉ cuộn hai lớp, có `2 × 2^H` ô.

Giả sử mỗi giá trị chiếm 8 byte, `H = 10`, `W = 1000`:

```text
Bảng đầy đủ: 1001 × 1024 × 8 = 8200192 byte.
Hai lớp:       2 × 1024 × 8 =   16384 byte.
```

Chương trình còn lưu các danh sách chuyển, các đối tượng vector và ngăn xếp đệ quy sâu không quá khoảng `H`. Vì vậy bộ nhớ toàn chương trình không chỉ là hai hàng số cách.

Những con số trên là phép tính dung lượng dữ liệu theo giả định kích thước kiểu, không phải số đo mức sử dụng bộ nhớ khi chạy.

Nếu một biến thể phải giữ toàn bộ lưới đầu vào, dữ liệu đó cũng cần được tính. Nếu sinh chuyển ngay trong mỗi cột thay vì lưu trước, có thể giảm phần lưu E nhưng lặp lại công việc sinh. Lựa chọn phụ thuộc W, mẫu ô cấm, số chuyển và giới hạn tài nguyên.

## 13. Mở rộng sang lưới có ô cấm

Giả sử mỗi cột có mask `blocked[c]`, bit `1` là ô không cần lát và không được domino đi qua.

Trước khi xử lý cột `c`, phải kiểm tra:

```text
(incomingMask & blocked[c]) == 0.
```

Nếu giao khác rỗng, một domino từ trái đang đi vào ô cấm, nên toàn bộ trạng thái đó không hợp lệ.

Có thể xem các ô ban đầu không còn phải xử lý là:

```text
occupied = incomingMask | blocked[c].
```

Sau đó điền các ô trống còn lại. Tuy nhiên, ô cấm và ô bị domino chiếm có nguồn gốc khác nhau; việc gộp chỉ phục vụ bước bỏ qua các ô không được đặt thêm, không thay thế kiểm tra giao ở trên.

### Domino dọc

Cả ô hiện tại và ô ngay dưới phải là ô trống hợp lệ trong cột hiện tại. Nếu hàng dưới bị cấm hoặc bị domino từ trái chiếm, không đặt dọc.

### Domino ngang

Ngoài ô hiện tại trống, còn cần:

```text
c + 1 < W.
Ô cùng hàng ở cột c + 1 không bị cấm.
```

Sau đó mới bật bit outgoing tương ứng. Có thể trì hoãn kiểm tra ô cấm của cột kế đến khi xử lý trạng thái kế tiếp, nhưng cần chọn một quy trình nhất quán. Kiểm tra sớm thường làm ý nghĩa mỗi chuyển rõ hơn và giảm nhánh vô ích.

### Không dùng nguyên bảng chuyển của hình chữ nhật rỗng

Khi mẫu blocked thay đổi theo cột, tập chuyển có thể phụ thuộc cột hiện tại và cả cột kế tiếp. Bảng `transitions[in]` chỉ theo chiều cao không còn mô tả đầy đủ.

Có thể sinh chuyển theo từng cột, hoặc ghi nhớ chuyển theo mẫu ô cấm liên quan nếu những mẫu đó lặp lại. Khóa ghi nhớ phải chứa đủ dữ liệu quyết định chuyển, không chỉ incoming mask.

Ví dụ lưới hai hàng ba cột:

```text
.#.
.#.
```

Hai cột ngoài độc lập, mỗi cột được phủ bởi một domino dọc, nên có một cách. Nếu mọi ô đều bị chặn, theo quy ước lát tất cả ô còn dùng được, có đúng một cách rỗng. Cần đọc quy ước của đề thay vì tự loại lưới này chỉ vì không đặt quân nào.

## 14. Chỉ kiểm tra chẵn lẻ chưa đủ khi có ô cấm

Mỗi domino phủ hai ô, nên số ô cần lát phải chẵn. Nhưng các ô còn lại có thể bị tách thành những thành phần không ghép được.

Ví dụ lưới:

```text
.#
#.
```

Có hai ô trống, tổng là chẵn, nhưng chúng không kề cạnh nên không thể phủ bằng một domino. Profile DP sẽ không sinh được chuỗi chuyển đi từ biên rỗng đến biên rỗng.

Có thể dùng những điều kiện cần như chẵn lẻ hoặc số ô hai màu bàn cờ để phát hiện một số trường hợp không thể. Chúng không thay thế lập luận đủ của phép chuyển trong một miền có chướng ngại tổng quát.

Đây cũng là cách tự kiểm tra mô hình: một điều kiện toàn cục đúng không bảo đảm những tương tác cục bộ đều đã được thỏa.

## 15. Đổi phép tổng hợp để giải mục tiêu khác

### Kiểm tra có cách lát hay không

Giữ `possible[c][mask]` là Boolean, khởi tạo cơ sở bằng `true`, chuyển bằng OR. Biên cuối phải rỗng như trước.

Số cách modulo bằng `0` không tự trả lời được câu hỏi khả thi. Nếu chỉ cần tồn tại, mảng Boolean thể hiện mục tiêu trực tiếp hơn.

### Tối thiểu hóa chi phí lát

Nếu mỗi cách đặt quân có chi phí, có thể đặt:

```text
best[c][mask] = chi phí nhỏ nhất của cấu hình trước cột c có biên mask.
```

Mỗi cách điền cột tạo một chi phí bổ sung. Lấy nhỏ nhất của:

```text
best[c][incoming] + localCost.
```

Trạng thái không khả thi phải có dấu hiệu phù hợp, thường là `INF`, và không cộng từ nguồn ấy.

Nếu nhiều cách điền cho cùng cặp mask có chi phí khác nhau, chỉ danh sách mask đích không đủ để tính tối ưu. Phải giữ chi phí chuyển hoặc sinh từng cách điền rồi gộp theo mục tiêu.

Khi chi phí quân ngang phụ thuộc cả hai cột, cần quy định tính nó đúng một lần, chẳng hạn ngay khi đặt đầu trái. Không tính lại khi ô ở cột sau được nhận qua incoming mask.

### Đếm với nhiều kiểu quân

Nếu thêm những kiểu quân có cùng hình dạng nhưng được phân biệt về màu hoặc nhãn, một cặp incoming, outgoing có thể có nhiều cách tạo. Số cách của chuyển phải được nhân vào số cấu hình nguồn theo đúng định nghĩa phương án.

Không tự loại các chuyển trùng mask đích nếu sự trùng đó đại diện cho những cách đặt thật sự khác nhau cần đếm.

## 16. Khi một bit cho mỗi hàng vẫn chưa đủ

Bài domino chỉ cần biết ô biên đã bị chiếm hay chưa vì không có điều kiện kết nối giữa các domino. Những phần đã hoàn thành không đặt thêm yêu cầu ngoài trạng thái chiếm ô.

Với bài xây một đường đi liên thông, một chu trình duy nhất hoặc nối các điểm, hai tiền tố có cùng tập ô biên đang hoạt động có thể khác cách các ô ấy đã được nối với nhau ở bên trái.

Ví dụ có bốn điểm tiếp xúc trên biên. Một tiền tố nối điểm thứ nhất với thứ hai và thứ ba với thứ tư; tiền tố khác nối theo cặp khác. Cả hai có cùng các điểm hoạt động, nhưng thêm một cạnh mới có thể đóng chu trình sớm ở tiền tố này mà không làm vậy ở tiền tố kia.

Khi đó cần thông tin kết nối, chẳng hạn nhãn thành phần hoặc cặp đầu mút, chứ không chỉ mask chiếm chỗ. Các nhãn cần được chuẩn hóa để những cách đặt tên khác nhau cho cùng quan hệ kết nối không thành các trạng thái riêng thừa.

Chỉ kiểm tra bậc tại từng ô chưa bảo đảm toàn bộ hình cuối là một thành phần liên thông. Đây là giới hạn quan trọng khi chuyển từ lát phủ cục bộ sang các bài profile có ràng buộc kết nối.

### Quân kéo dài qua nhiều cột

Nếu một loại quân có thể kéo dài sang hơn một cột phía trước, mask chiếm chỗ của đúng cột kế tiếp có thể chưa đủ. Cần lưu những phần đã đặt ảnh hưởng đến nhiều dải tương lai, hoặc đổi cách quét và mô hình biên.

Chiều hẹp nhỏ giúp số trạng thái có cơ hội kiểm soát, nhưng vẫn phải xác định đầy đủ những tương tác đi qua biên.

## 17. Quét từng ô và biên gấp khúc

Ngoài cách hoàn thành cả cột trong một bước, có thể quét từng ô và dùng một biên gấp khúc giữa phần đã xử lý và chưa xử lý. Một hàng của cột hiện tại có thể đã hoàn thành trong khi hàng khác vẫn thuộc phía trước.

Ưu điểm là mỗi bước xử lý một ô với ít lựa chọn cục bộ. Đổi lại, ý nghĩa từng vị trí bit có thể thay đổi khi con trỏ tiến, và các phép dịch mask cần gắn chính xác với thứ tự ô.

Không lấy mã dịch của một kiểu quét rồi áp vào quy ước incoming/outgoing theo cả cột mà không định nghĩa lại trạng thái. Cả hai cùng được gọi là profile DP nhưng ánh xạ bit sang vị trí biên có thể khác nhau.

Một cách chọn khi học và cài đặt:

- Dùng sinh chuyển theo cả cột khi hình chỉ nối các cột kề và chiều hẹp rất nhỏ.
- Dùng quét từng ô khi các quyết định cục bộ dễ diễn đạt hơn theo một con trỏ.
- Với mọi cách, viết trước thời điểm của trạng thái và ý nghĩa từng bit ngay trước phép chuyển.

## 18. Tự tạo ca kiểm thử

### Các hình chữ nhật nhỏ

| Kích thước | Số cách | Mục đích |
|---|---:|---|
| `1 × 1` | 0 | Diện tích lẻ |
| `1 × 2` | 1 | Một domino ngang |
| `1 × 3` | 0 | Không được nhô qua biên cuối |
| `1 × 4` | 1 | Truyền incoming qua các cột |
| `2 × 1` | 1 | Đổi hướng nhìn hoặc domino dọc |
| `2 × 2` | 2 | Hai kiểu phủ khác nhau |
| `2 × 3` | 3 | Cộng nhiều nguồn về cùng mask |
| `2 × 4` | 5 | Lặp qua nhiều lớp |
| `3 × 4` | 11 | Chiều cao lẻ, chiều dài chẵn |
| `4 × 4` | 36 | Nhiều nhánh sinh chuyển |

Với hình chữ nhật không có điều kiện phụ, đổi `R` và `C` phải giữ nguyên kết quả. Đây là một quan hệ hữu ích để phát hiện lỗi chọn chiều mask.

Với lưới `1 × W`, kết quả bằng `1` nếu W chẵn và `0` nếu W lẻ. Với lưới `2 × W`, các kết quả nhỏ tạo một dãy quen thuộc từ việc xét cách phủ phần đầu; có thể dùng để đối chiếu cách chuyển mà không coi đó là công thức cho mọi chiều cao.

### Vét cạn trên lưới nhỏ

Một lời giải tham chiếu độc lập có thể làm như sau:

1. Tìm ô trống đầu tiên của toàn lưới theo một thứ tự cố định.
2. Thử ghép với ô bên phải nếu còn trống và trong biên.
3. Thử ghép với ô bên dưới nếu còn trống và trong biên.
4. Khi không còn ô trống, tăng số cách.
5. Hoàn tác các ô vừa đánh dấu khi quay lui.

Chỉ dùng với diện tích nhỏ vì số nhánh tăng nhanh. Đối chiếu với profile DP trên các kích thước nhỏ và, nếu mở rộng, các mẫu ô cấm nhỏ.

Lời giải tham chiếu nên giữ một bảng ô thật để không lặp lại cùng một lỗi ánh xạ mask của bản tối ưu.

### Kiểm tra riêng bộ sinh chuyển

Với chiều cao nhỏ, duyệt mọi cặp `in`, `out` và đối chiếu:

```text
Hai mask không giao nhau.
Các đoạn hàng không thuộc cả hai mask đều có độ dài chẵn.
```

Sau đó so sánh tập cặp hợp lệ với các kết quả đệ quy. Cách này khoanh vùng lỗi ở bộ sinh trước khi xem phần cộng số cách theo cột.

Các kiểm thử được nêu là hướng dẫn dành cho người học; bài không đưa ra kết quả chạy trên hệ thống chấm hay số đo hiệu năng thực tế của chương trình.

## 19. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Câu hỏi nên xem trước |
|---|---|
| Kết quả luôn bằng 0 | Đã đặt trạng thái rỗng bằng 1 chưa? Điều kiện kết thúc có lấy đúng mask 0 không? |
| Kết quả quá lớn | Có đếm một cách lát nhiều lần theo thứ tự đặt quân hoặc quên xóa mảng đích không? |
| Hình một hàng lẻ vẫn có cách | Có tính các domino nhô ra khỏi cột cuối không? |
| Sai khi đổi hai kích thước | Có dùng chiều lớn làm mask hoặc đổi hướng không nhất quán không? |
| Sai khi ô cấm nằm sát biên | Incoming có đè lên ô cấm hoặc domino ngang đi vào ô cấm kế tiếp không? |
| Sai sau nhiều cột | Hai lớp có dùng chung vùng nhớ hoặc giữ đóng góp từ lần tái sử dụng trước không? |
| Runtime Error | Vị trí `row + 1`, độ dịch bit và kích thước `1 << H` có hợp lệ không? |
| Memory Limit Exceeded | Có cấp bảng theo cả diện tích, lưu mọi lớp hoặc tiền xử lý quá nhiều mẫu chuyển không? |
| Time Limit Exceeded | Có sinh lại cùng bảng chuyển ở mọi cột hoặc xét mọi cặp mask không cần thiết không? |

Một lỗi hay gặp là kiểm tra domino dọc chỉ bằng điều kiện `row + 1 < H` nhưng quên kiểm tra ô hàng dưới đã bị chiếm từ trái. Khi đó quân mới có thể chồng lên một domino cũ.

Một lỗi khác là xem bit `1` khi thì mang nghĩa ô trống, khi thì mang nghĩa ô đã chiếm. Hãy đối chiếu từng nhánh mã với câu định nghĩa bit trước khi sửa công thức.

## 20. Bài tập tự luyện

### Bài 1: tự sinh chuyển cho chiều cao ba

Với `H = 3` và incoming bằng `000`:

- Liệt kê mọi outgoing có thể tạo.
- Mô tả cách điền cột cho từng outgoing.
- Vì sao outgoing bằng `000` không hợp lệ?

### Bài 2: điều kiện kết thúc

Một chương trình tính xong W cột rồi lấy tổng số cách trên mọi mask. Với lưới `1 × 2`, hãy chỉ ra nó có thể tính thêm cấu hình nào không phải cách lát hợp lệ của hình đích nếu không lọc phần nhô ra ở cột cuối.

### Bài 3: ô cấm

Xét hai lưới:

```text
Lưới A:
.#.
.#.

Lưới B:
.#
#.
```

- Đếm số cách lát mỗi lưới bằng domino.
- Giải thích vì sao số ô cần lát chẵn chưa đủ để kết luận có cách.
- Incoming mask cần thỏa điều kiện nào khi bắt đầu một cột có ô cấm?

### Bài 4: thông tin qua biên

Một bài yêu cầu chọn các cạnh trên lưới để tạo đúng một chu trình đi qua các ô cần thiết. Người giải chỉ lưu mỗi ô biên có cạnh đi qua hay không.

Hãy giải thích một loại thông tin còn thiếu và vì sao nó có thể quyết định một phép thêm cạnh có tạo chu trình quá sớm hay không.

### Gợi ý tự đối chiếu

**Bài 1.** Có các outgoing `001`, `100`, `111`. Hai trường hợp đầu đặt một domino ngang ở một đầu cột và một domino dọc phủ hai ô còn lại. Trường hợp cuối đặt ba domino ngang. Không thể phủ ba ô hoàn toàn bằng domino dọc, nên outgoing rỗng không hợp lệ.

**Bài 2.** Nếu cho phép sinh phần nhô ra ở mọi bước, sau hai cột có cấu hình chưa kết thúc nào hay không cần được xét theo trạng thái thực tế. Với `H = 1`, chuyển duy nhất từ `0` là `1`, và từ `1` là `0`; sau đúng hai cột chỉ mask `0` có đóng góp nên ví dụ này chưa làm lộ lỗi. Với lưới `1 × 1`, mask `1` sẽ được tính thêm dù domino đi ra ngoài. Với lưới `2 × 2`, mask `11` cũng có đóng góp từ việc cột đầu đặt dọc rồi cột cuối đặt hai domino ngang đi ra ngoài. Một ca kiểm thử chưa lộ lỗi không chứng minh cách lấy tổng mọi mask là đúng.

**Bài 3.** Lưới A có một cách, gồm hai domino dọc ở hai cột ngoài. Lưới B có không cách vì hai ô trống không kề cạnh. Incoming phải không giao với mask ô cấm của cột hiện tại.

**Bài 4.** Cần biết các điểm tiếp xúc trên biên đã được nối với nhau ra sao trong phần đã xử lý. Cùng tập ô hoạt động nhưng khác quan hệ kết nối có thể làm một cạnh mới đóng một chu trình ở một trường hợp và chỉ nối hai thành phần ở trường hợp khác.

Profile DP phù hợp khi phần quá khứ tương tác với tương lai qua một biên nhỏ và có thể mô tả đầy đủ bằng ít trạng thái. Với domino trên lưới hẹp, thông tin ấy là các ô nhận phần quân từ cột trước; khi thay bộ hình hoặc ràng buộc toàn cục, cần xác định lại nội dung biên trước khi giữ nguyên công thức.