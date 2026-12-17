# Kiểm chứng quy luật quan sát bằng chứng minh hoặc mô hình đầy đủ

Trong bài toán trò chơi của lập trình thi đấu, một bảng kết quả nhỏ thường gợi ra quy luật rất đẹp: “cứ bội của ba là thua”, “chẵn thắng, lẻ thua”, hoặc “chu kỳ dài bảy”. Bảng ấy giúp tìm ý tưởng, nhưng chưa đủ để thay quy hoạch động bằng một công thức cho đầu vào rất lớn.

Bài học này trình bày hai con đường để biến một phỏng đoán thành lời giải có cơ sở:

- **Chứng minh quy luật** cho mọi trạng thái thuộc miền đầu vào.
- **Xây dựng mô hình đầy đủ** và giải chính xác toàn bộ trạng thái cần xét, hoặc chứng minh rằng mô hình hữu hạn ấy bao phủ cả những trạng thái lớn hơn.

Mục tiêu không phải tìm được nhiều quy luật, mà là biết lúc nào một quy luật đủ đáng tin để đưa vào bài nộp.

## 1. Xác định chính xác điều cần kiểm chứng

Xét trò chơi một đống sỏi:

- Ban đầu có `n ≥ 0` viên.
- Hai người luân phiên bốc đúng 1, 3 hoặc 4 viên.
- Không được bốc quá số viên còn lại.
- Người đến lượt mà không còn nước đi hợp lệ thì thua.
- Cả hai đều chơi tối ưu.

Mỗi nước đi làm số sỏi giảm, nên ván chơi luôn kết thúc. Các nước đi không phụ thuộc danh tính người chơi.

Ta gọi:

- **Trạng thái thua**, ký hiệu `P`: người đang đến lượt sẽ thua nếu đối thủ chơi tối ưu.
- **Trạng thái thắng**, ký hiệu `W`: người đang đến lượt có chiến lược buộc mình thắng.

Đây là kết quả nhìn từ **người sắp đi**, không phải từ người bắt đầu ván. Sau một nước đi, đối thủ trở thành người sắp đi tại trạng thái mới.

Với luật trên, `n = 0` là trạng thái thua. Nếu đề đổi thành “người lấy viên cuối cùng thua”, điều kiện kết thúc và kết quả phải được phân tích lại; không được giữ nguyên bảng của luật cũ.

### Phạm vi của một phát biểu

“Các trạng thái thua là những số có phần dư 0 hoặc 2 khi chia 7” chỉ có ý nghĩa khi đi kèm:

1. Bộ nước đi chính xác là `{1, 3, 4}`.
2. Quy tắc không đi được thì thua.
3. Chỉ có một đống sỏi.
4. Không có quyền bỏ lượt, giới hạn số lần dùng một nước đi hay thông tin lịch sử khác.
5. Miền đầu vào là các số nguyên không âm.

Một công thức có thể đúng cho mô hình này và sai ngay sau một thay đổi nhỏ của đề.

## 2. Dùng dữ liệu nhỏ để đặt giả thuyết, không để kết luận

Tính bằng cách xét mọi nước đi, ta có:

| Số sỏi `n` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kết quả | P | W | P | W | W | W | W | P | W | P | W | W | W | W | P |

Nếu chỉ nhìn `n = 0, 1, 2, 3`, ta có thể đoán “số chẵn thua”. Nhưng `n = 4` là trạng thái thắng: bốc 4 viên, đưa đối thủ về `0`.

Bảng dài hơn gợi ra một giả thuyết khác:

> Với bộ nước đi `{1, 3, 4}`, trạng thái thua chính xác là các `n` thỏa `n mod 7 ∈ {0, 2}`.

Cần phân biệt ba mức độ tin cậy:

| Điều đã làm | Điều thật sự biết |
|---|---|
| Xem vài kết quả và thấy có vẻ lặp | Có một giả thuyết để nghiên cứu |
| So sánh với lời giải chính xác đến `B` | Giả thuyết đúng trên đoạn `[0, B]` |
| Chứng minh hoặc kiểm tra toàn bộ miền bằng mô hình đầy đủ | Có cơ sở kết luận trên toàn miền đã nêu |

Một phản ví dụ hợp lệ đủ bác bỏ mệnh đề “đúng với mọi `n`”. Ngược lại, hàng triệu ví dụ đúng vẫn không tự tạo thành chứng minh cho miền vô hạn.

## 3. Xây dựng lời giải chính xác làm mốc đối chiếu

### 3.1. Công thức trạng thái thắng và thua

Đặt `win[n]` bằng `true` khi `n` là trạng thái thắng. Với trò chơi đang xét:

```text
win[0] = false

win[n] = tồn tại d thuộc {1, 3, 4} sao cho:
         d ≤ n và win[n - d] = false
```

Tương đương:

- Có ít nhất một nước đi sang trạng thái thua thì trạng thái hiện tại thắng.
- Nếu mọi nước đi hợp lệ đều sang trạng thái thắng thì trạng thái hiện tại thua.
- Khi không có nước đi, không tồn tại nước sang trạng thái thua, nên kết quả là thua.

Từ “tồn tại” rất quan trọng. Người chơi chỉ cần **một** lựa chọn tốt, không cần mọi lựa chọn đều tốt.

### 3.2. Vì sao công thức đúng?

Chứng minh theo số sỏi:

- **Cơ sở:** `n = 0` không có nước đi, đúng là thua.
- **Giả thiết quy nạp:** mọi trạng thái có ít hơn `n` viên đã được phân loại đúng.
- **Bước quy nạp:**
  - Nếu đi được đến một trạng thái thua, người hiện tại chọn nước ấy. Đối thủ nhận một thế thua, nên người hiện tại thắng.
  - Nếu mọi đích đến đều thắng cho người sắp đi ở đó, bất kể người hiện tại chọn gì, đối thủ cũng nhận một thế thắng. Người hiện tại thua.

Mọi nước đi đều làm giảm `n`, nên giả thiết quy nạp luôn áp dụng được.

Đây là lý do quy hoạch động từ nhỏ đến lớn là một lời giải chính xác, chứ không chỉ là công cụ tạo số liệu.

### 3.3. Độ phức tạp và miền bao phủ

Với tập nước đi cố định `S`, tính các trạng thái từ `0` đến `N` tốn:

- Thời gian: `O(N × |S|)`.
- Bộ nhớ khi lưu toàn bộ bảng: `O(N)`.

Nếu đề chỉ hỏi `n ≤ 10^6`, mô hình một chiều này có thể là lời giải trực tiếp sau khi đối chiếu giới hạn thời gian và bộ nhớ. Không bắt buộc phải tìm công thức.

Nếu đề cho `n ≤ 10^18`, bảng đến `10^6` chỉ giải chính xác một miền nhỏ. Muốn trả lời phần còn lại cần thêm chứng minh hoặc phép rút gọn đã được chứng minh.

## 4. Chứng minh quy luật bằng hai tính chất của tập trạng thái thua

Giả sử ta dự đoán một tập `L` gồm tất cả trạng thái thua. Trong trò chơi hữu hạn, không có hòa, một cách chứng minh rất hữu ích là kiểm tra:

1. **Từ mỗi trạng thái trong `L`, không có nước đi hợp lệ nào đến một trạng thái khác trong `L`.**
2. **Từ mỗi trạng thái ngoài `L`, có ít nhất một nước đi hợp lệ đến `L`.**

Ngoài ra phải bảo đảm các trạng thái kết thúc được phân loại đúng. Với cách phát biểu trên, trạng thái không có nước đi phải nằm trong `L`; nếu ở ngoài thì tính chất 2 không thể đúng.

Tính chất 1 nói rằng người ở thế thua không thể thoát bằng cách đưa đối thủ vào thế thua. Tính chất 2 cung cấp chiến lược cụ thể cho người ở thế thắng.

Hai tính chất này dẫn tới đúng công thức ở mục 3. Có thể chứng minh bằng quy nạp theo số sỏi, hoặc theo một đại lượng nguyên không âm giảm sau mọi nước đi.

### 4.1. Tập ứng viên

Với trò chơi `{1, 3, 4}`, đặt:

```text
L = { n ≥ 0 : n mod 7 bằng 0 hoặc 2 }
```

Cần kiểm tra cả hai chiều:

- Mọi số thuộc `L` thực sự thua.
- Mọi số không thuộc `L` thực sự thắng.

Chỉ chứng minh “các số có dư 0 hoặc 2 đều thua” chưa loại trừ khả năng còn những trạng thái thua khác.

### 4.2. Từ trong tập không thể đi vào tập

Xét phần dư sau khi trừ một nước đi:

| Phần dư hiện tại | Trừ 1 | Trừ 3 | Trừ 4 |
|---|---:|---:|---:|
| 0 | 6 | 4 | 3 |
| 2 | 1 | 6 | 5 |

Không kết quả nào là 0 hoặc 2.

Bảng xét phần dư; với số nhỏ, một số phép trừ có thể không hợp lệ. Chẳng hạn ở `n = 2` không được trừ 3 hoặc 4. Loại các nước không hợp lệ chỉ làm giảm số lựa chọn, không thể tạo thêm một nước đi vào `L`.

Riêng `n = 0` không có nước đi, phù hợp với kết luận thua.

### 4.3. Từ ngoài tập luôn có nước đi vào tập

Với mỗi phần dư còn lại, chọn một nước đi:

| `n mod 7` | Bốc `d` viên | Phần dư của `n - d` | Vì sao luôn đủ sỏi? |
|---|---:|---:|---|
| 1 | 1 | 0 | `n ≥ 1` |
| 3 | 1 | 2 | `n ≥ 3` |
| 4 | 4 | 0 | `n ≥ 4` |
| 5 | 3 | 2 | `n ≥ 5` |
| 6 | 4 | 2 | `n ≥ 6` |

Mỗi dòng cho một nước hợp lệ và đích thuộc `L`. Điều kiện đủ sỏi không nên bị bỏ qua: một phép trừ đúng về đồng dư chưa chắc là nước đi hợp lệ.

Hai tính chất đều đúng. Vì trò chơi luôn kết thúc, kết luận là:

```text
n thua ⇔ n mod 7 thuộc {0, 2}.
```

Bảng thứ hai còn cho biết cách đi ở mọi thế thắng. Khi đến lượt mình ở ngoài `L`, đưa đối thủ vào `L`; nếu ván chưa kết thúc, đối thủ buộc phải trả lại một trạng thái ngoài `L`.

### Vì sao cần giả thiết luôn kết thúc?

Nếu có chu trình và cho phép chơi vô hạn, hai người có thể không bao giờ đến trạng thái kết thúc. Khi đó đề phải quy định cách xử lý ván vô hạn, và có thể xuất hiện kết quả hòa.

Không được áp dụng nguyên xi chứng minh quy nạp theo số sỏi cho trò chơi có nước đi làm số sỏi tăng, hay cho đồ thị có chu trình mà chưa tìm được đại lượng giảm. Mô hình đầy đủ vẫn phải dùng một phương pháp giải phù hợp với luật kết thúc của đề.

## 5. Cài đặt công thức cùng bộ kiểm tra đối chiếu

### Bài toán minh họa

Đầu vào gồm `T` trường hợp. Mỗi trường hợp có một số nguyên `n`, với `0 ≤ n ≤ 10^18`.

Với trò chơi bốc `1, 3, 4` viên ở trên, in:

- `WIN` nếu người đi trước thắng khi cả hai tối ưu.
- `LOSE` nếu người đi trước thua.

Ví dụ:

```text
Input
7
0
1
2
4
7
9
10

Output
LOSE
WIN
LOSE
WIN
LOSE
LOSE
WIN
```

### C++17

Hàm `isWinning` là phần dùng khi nộp bài. Phần `LOCAL` tính quy hoạch động độc lập để đối chiếu công thức và kiểm tra nước đi đề xuất.

```cpp
#include <bits/stdc++.h>
using namespace std;

bool isWinning(long long n) {
    int r = static_cast<int>(n % 7);
    return r != 0 && r != 2;
}

// Tra ve 0 neu trang thai thua; con lai la so soi nen boc.
int winningMove(long long n) {
    static const int take[7] = {0, 1, 0, 1, 4, 3, 4};
    return take[n % 7];
}

#ifdef LOCAL
void selfCheck() {
    constexpr int B = 100000;
    const int moves[] = {1, 3, 4};
    vector<char> win(B + 1, false);

    // Oracle: chi dung dinh nghia va cac nuoc di, khong dung modulo 7.
    for (int n = 1; n <= B; ++n) {
        for (int d : moves) {
            if (d <= n && !win[n - d]) {
                win[n] = true;
                break;
            }
        }
    }

    for (int n = 0; n <= B; ++n) {
        assert(isWinning(n) == static_cast<bool>(win[n]));

        if (isWinning(n)) {
            int d = winningMove(n);
            assert(d == 1 || d == 3 || d == 4);
            assert(d <= n);
            assert(!win[n - d]);
        } else {
            assert(winningMove(n) == 0);
            for (int d : moves) {
                if (d <= n) {
                    assert(win[n - d]);
                }
            }
        }
    }
}
#endif

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

#ifdef LOCAL
    selfCheck();
#endif

    int T;
    cin >> T;
    while (T--) {
        long long n;
        cin >> n;
        cout << (isWinning(n) ? "WIN" : "LOSE") << '\n';
    }
}
```

Khi biên dịch kiểm tra cục bộ, bật định nghĩa `LOCAL` và không tắt `assert` bằng `NDEBUG`. Đoạn mã này minh họa cách tự kiểm tra; việc viết mã kiểm tra không có nghĩa là nó đã được chạy trong môi trường của người học.

Độ phức tạp:

- Bản nộp không bật `LOCAL`: `O(T)` thời gian, `O(1)` bộ nhớ phụ.
- Bộ tự kiểm tra: `O(B × |S|)` thời gian, `O(B)` bộ nhớ.
- `long long` đủ chứa `10^18`; không chuyển toàn bộ `n` sang `int`.

Bộ kiểm tra và chứng minh có nhiệm vụ khác nhau:

- Chứng minh bảo đảm quy luật cho toàn miền.
- Đối chiếu bằng mã giúp phát hiện lỗi cài đặt, sai bảng nước đi hoặc sai điều kiện biên.
- Nếu cả “lời giải nhanh” và “bộ kiểm tra” đều gọi cùng hàm modulo, chúng có thể cùng sai và không còn là hai cách tính độc lập.

## 6. “Mô hình đầy đủ” phải đầy đủ ở đâu?

Một chương trình duyệt mọi giá trị của một biến chưa chắc đã duyệt mọi trạng thái của trò chơi.

### 6.1. Trạng thái phải chứa đủ thông tin quyết định tương lai

Đổi luật thành:

- Mỗi lượt được bốc 1 hoặc 2 viên.
- Không được bốc đúng số viên mà đối thủ vừa bốc ở lượt trước.
- Không có nước đi hợp lệ thì thua.

Chỉ lưu `n` không còn đủ. Với một viên còn lại:

| Trạng thái | Nước đi hợp lệ | Kết quả |
|---|---|---|
| `n = 1`, lượt trước bốc 1 | Không có | P |
| `n = 1`, lượt trước bốc 2 | Bốc 1, đưa về 0 | W |

Hai trạng thái có cùng `n` nhưng khác kết quả. Một bảng `win[n]` sẽ gộp sai chúng.

Có thể dùng trạng thái `(n, last)`, trong đó:

- `last = 0`: chưa có lượt trước, chỉ dùng ở trạng thái khởi đầu.
- `last = 1` hoặc `2`: số viên vừa bị bốc.

Nước đi hợp lệ là `d ∈ {1, 2}`, `d ≤ n` và `d != last`. Sau nước ấy:

```text
(n, last) → (n - d, d)
```

Công thức chính xác là:

```text
win[n][last] = tồn tại d hợp lệ sao cho win[n - d][d] = false
```

Nếu cần lấy kết quả người đi trước, truy vấn `win[n][0]`. Tất cả các chuyển trạng thái vẫn giảm `n`, nên có thể quy hoạch động từ nhỏ đến lớn.

### 6.2. Các điều kiện để việc vét cạn là bằng chứng trên miền hữu hạn

Trước khi gọi mô hình là đầy đủ, kiểm tra:

1. **Biểu diễn trạng thái:** có lưu đủ đống sỏi, lượt chơi nếu luật bất đối xứng, quyền đặc biệt và lịch sử còn ảnh hưởng tương lai không?
2. **Sinh nước đi:** có đúng tất cả nước hợp lệ, không bỏ sót và không thêm nước trái luật không?
3. **Kết thúc:** trạng thái dừng được nhận diện đúng theo đề không?
4. **Tối ưu:** thuật toán dùng “tồn tại” và “mọi” đúng cho lựa chọn của hai bên không?
5. **Bao phủ:** mọi trạng thái có thể xuất hiện từ đầu vào đều được tính hoặc được ánh xạ tới một trạng thái đã tính bằng một phép rút gọn hợp lệ không?
6. **Thứ tự giải:** quan hệ phụ thuộc có phù hợp với quy hoạch động hay đệ quy đang dùng không?

Với một trò chơi có miền đầu vào hữu hạn, mô hình đầy đủ cùng thuật toán giải đã chứng minh đúng có thể thay cho công thức đóng. Nhưng mô hình bỏ sót một bit trạng thái vẫn cho ra bảng đẹp, chạy nhanh và sai.

## 7. Chứng minh chu kỳ bằng trạng thái cửa sổ

Không phải lúc nào ta cũng đoán được một tập phần dư gọn như `{0, 2}`. Với trò chơi bốc sỏi từ một tập hữu hạn cố định, có một cách biến việc phát hiện chu kỳ thành lập luận hữu hạn.

### 7.1. Giả thiết

Giả sử:

- Có một đống sỏi.
- Tập nước đi `S` hữu hạn, không rỗng và chỉ chứa số nguyên dương.
- Mỗi lượt được trừ một phần tử của `S` nếu còn đủ sỏi.
- Không có luật phụ thuộc lịch sử hay số lượt.
- Người không đi được thua.

Đặt `M = max(S)`. Khi xét một `n ≥ M`, mọi phần tử của `S` đều đủ điều kiện `d ≤ n`. Giá trị `win[n]` chỉ phụ thuộc vào `M` giá trị trước đó.

### 7.2. Phải lặp toàn bộ trạng thái cần cho tương lai

Với `i ≥ M - 1`, định nghĩa cửa sổ:

```text
V_i = (win[i - M + 1], ..., win[i])
```

Từ `V_i`, tính được duy nhất `win[i + 1]`, rồi dịch cửa sổ để có `V_(i+1)`.

Nếu hai cửa sổ giống hệt nhau:

```text
V_i = V_j, với M - 1 ≤ i < j
```

thì:

1. Hai cửa sổ cho cùng giá trị tiếp theo.
2. Hai cửa sổ sau khi dịch vẫn bằng nhau.
3. Lặp lập luận đó cho mọi bước sau.

Suy ra `win[i + t] = win[j + t]` với mọi `t ≥ 0`. Đuôi dãy từ chỉ số `i` có chu kỳ `p = j - i`. Với `n ≥ i`, có thể trả lời bằng:

```text
win[n] = win[i + (n - i) mod p]
```

Các chỉ số trước `i` vẫn dùng bảng đã tính, không tự áp dụng công thức chu kỳ cho chúng.

Có tối đa `2^M` cửa sổ nhị phân. Vì thế, trong `2^M + 1` cửa sổ kể từ `V_(M-1)` chắc chắn có lặp, nên dãy thắng/thua là **cuối cùng tuần hoàn**. Điều này không khẳng định chu kỳ bắt đầu ngay từ `n = 0`.

### 7.3. Những giới hạn quan trọng

- Hai ô `win[i] = win[j]` không đủ. Ví dụ `win[0] = win[2] = false` trong trò chơi `{1, 3, 4}`, nhưng chu kỳ 2 sai tại `n = 4`.
- Thấy hai đoạn lặp ngắn không đủ nếu độ dài đoạn chưa chứa toàn bộ trạng thái quyết định tương lai.
- Chỉ xét cửa sổ sau khi công thức chuyển đã ổn định như trên; đoạn đầu có những nước đi chưa đủ sỏi.
- Nếu lưu khóa bằng hàm băm, va chạm băm không phải chứng minh hai cửa sổ bằng nhau. Cần khóa chính xác hoặc đối chiếu đầy đủ trước khi chấp nhận một lần lặp.
- Cận `2^M` có thể quá lớn. Chứng minh tồn tại chu kỳ không đồng nghĩa có thuật toán tìm chu kỳ đủ nhanh với mọi `M`.
- Luật có thêm giới hạn theo số lượt hay lịch sử phải đưa thông tin ấy vào trạng thái; cửa sổ các bit thắng/thua có thể không còn đủ.

Điểm khác biệt so với “nhìn bảng thấy lặp” là ta đã chứng minh: **cùng trạng thái đầy đủ thì có cùng tương lai**.

## 8. Thiết kế kiểm thử để tìm sai sót nhanh

Kiểm thử nên được thiết kế để phá giả thuyết, không chỉ để tạo thêm ví dụ thuận mắt.

### 8.1. Các nhóm cần có

| Nhóm | Ví dụ với `S = {1, 3, 4}` | Lỗi dễ bắt |
|---|---|---|
| Kết thúc | `0` | Đảo luật thắng/thua ở trạng thái dừng |
| Thiếu sỏi cho một số nước | `1, 2, 3` | Cho phép trừ quá số sỏi |
| Phản ví dụ sớm | `4` | Đoán theo tính chẵn lẻ từ đoạn quá ngắn |
| Ranh giới chu kỳ | `6, 7, 8, 9, 10` | Sai phần dư, lệch chỉ số |
| Nhiều chu kỳ liên tiếp | Mọi `n` trong một đoạn vừa sức | Sai bảng hoặc sai công thức |
| Miền số lớn | Gần giới hạn đề bài | Tràn số, ép kiểu hoặc nhập sai kiểu |
| Nước đi được in ra | Mỗi trạng thái thắng nhỏ | In một nước có vẻ đúng nhưng trái luật |

Với miền kiểm tra nhỏ, duyệt **toàn bộ** thường tốt hơn chỉ lấy ngẫu nhiên. Khi phát hiện lệch, in trường hợp nhỏ nhất để phân tích.

### 8.2. Một quy trình đối chiếu hợp lý

1. Viết mô hình chính xác từ luật đề, chưa tối ưu bằng giả thuyết.
2. Dùng bảng để đề xuất quy luật.
3. Tìm phản ví dụ trên miền nhỏ.
4. Nếu chưa có phản ví dụ, chứng minh quy luật hoặc xác định mô hình hữu hạn đầy đủ.
5. Cài đặt lời giải nhanh.
6. So sánh hai cách tính trên miền nhỏ và kiểm tra riêng giới hạn kiểu số.
7. Khi thay đổi luật hoặc sửa mô hình, làm lại các bước liên quan.

Nếu chương trình nhanh lệch với mô hình chậm, chưa vội kết luận chương trình nhanh sai. Mô hình chậm cũng có thể thiếu trạng thái hoặc sinh sai nước đi. Dùng trường hợp lệch nhỏ nhất để đối chiếu trực tiếp với luật.

## 9. Lỗi lập luận thường gặp

### Chỉ chứng minh một nửa của tập trạng thái thua

“Các phần dư 0, 2 không đi được sang nhau” mới là tính chất 1. Vẫn cần chứng minh mọi phần dư còn lại có đường về tập đó.

### Nhầm trạng thái thắng với nước đi bất kỳ đều thắng

Một trạng thái thắng có thể chứa nhiều nước đi thua. Kết quả `WIN` chỉ bảo đảm tồn tại chiến lược đúng. Nếu đề yêu cầu in nước đi, phải xây dựng và kiểm chứng nước đi ấy.

### Dùng một lời giải nhỏ làm chứng minh cho đầu vào lớn

Tính chính xác `n ≤ 100000` không bao phủ `n = 10^18` nếu chưa có định lý nối hai miền.

### Tin rằng Accepted là chứng minh

Hệ thống chấm xác nhận chương trình qua bộ kiểm thử của bài. Kết quả đó hữu ích để đánh giá bài nộp, nhưng không thay thế một lập luận toán học cho phát biểu tổng quát. Khi bị Wrong Answer, nên kiểm tra lại mô hình và phản ví dụ nhỏ trước khi tối ưu tốc độ.

### Sửa công thức để khớp từng phản ví dụ

Thêm các ngoại lệ không có lý do có thể chỉ che lỗi. Mỗi ngoại lệ cần xuất phát từ điều kiện biên thật hoặc một phân tích đúng của trò chơi.

### Mang kết quả sang trò chơi khác

Công thức cho một đống không tự áp dụng cho nhiều đống. Quy luật dưới luật “không đi được thì thua” không tự áp dụng dưới luật “lấy viên cuối cùng thì thua”. Bằng chứng phải gắn với đúng mô hình của đề.

## 10. Bài tập tự kiểm tra

Hãy tự giải trước khi đọc phần đối chiếu.

### Bài 1: Bộ nước đi nhỏ hơn

Có một đống `n ≥ 0` viên. Mỗi lượt bốc 1 hoặc 2 viên; không đi được thì thua.

1. Tính kết quả từ `0` đến `8`.
2. Đề xuất tập trạng thái thua.
3. Chứng minh bằng hai tính chất ở mục 4.
4. Nêu nước đi cho từng phần dư thắng.

### Bài 2: Thêm một nước đi

Giữ trò chơi chính nhưng cho phép bốc `{1, 3, 4, 7}`.

Một người tiếp tục dùng công thức “dư 0 hoặc 2 theo modulo 7 là thua”. Hãy tìm phản ví dụ nhỏ nhất và chỉ ra tính chất nào của chứng minh cũ bị phá vỡ.

### Bài 3: Mô hình có lịch sử

Với luật bốc 1 hoặc 2 viên và không được lặp số vừa bốc ở lượt trước:

1. Giải thích vì sao `n` không đủ làm khóa lưu kết quả.
2. Viết chuyển trạng thái cho `(n, last)`.
3. Cho biết kết quả của `(1, 1)`, `(1, 2)` và trạng thái đầu `(1, 0)`.

### Đối chiếu

**Bài 1.** Dãy là `P, W, W, P, W, W, P, W, W`. Tập thua gồm các bội của 3. Từ dư 0, trừ 1 hoặc 2 đều ra ngoài tập. Từ dư 1 bốc 1, từ dư 2 bốc 2 để trở về bội của 3; các nước này luôn đủ sỏi. Trạng thái `0` thua đúng luật.

**Bài 2.** Phản ví dụ nhỏ nhất là `n = 7`. Công thức cũ nói thua, nhưng bốc 7 đưa đối thủ về `0`, nên thực tế thắng. Với mọi `n < 7`, nước mới chưa hợp lệ nên kết quả chưa thay đổi. Tính chất “từ trong tập không có nước đi vào tập” bị phá vỡ.

**Bài 3.** Cùng `n = 1` nhưng lịch sử khác làm tập nước đi khác. Nước `d` phải thuộc `{1, 2}`, không quá `n` và khác `last`; trạng thái mới là `(n - d, d)`. Các kết quả lần lượt là `P, W, W`.

## 11. Checklist trước khi nộp

- [ ] Tôi đang kiểm chứng đúng luật kết thúc và đúng đối tượng cần trả lời.
- [ ] Trạng thái chứa đủ thông tin quyết định các nước đi tiếp theo.
- [ ] Mọi nước trong chứng minh đều hợp lệ, kể cả khi đầu vào rất nhỏ.
- [ ] Nếu dự đoán tập thua, tôi đã chứng minh cả hai tính chất.
- [ ] Nếu dùng chu kỳ, tôi đã chứng minh trạng thái đầy đủ lặp, không chỉ vài kết quả.
- [ ] Nếu vét cạn, miền được bao phủ đúng bằng toàn miền đầu vào hoặc có phép rút gọn đúng.
- [ ] Mã nhanh được đối chiếu với cách tính độc lập và kiểm tra kiểu số.
- [ ] Thời gian và bộ nhớ phù hợp giới hạn đề bài.

**Ghi nhớ:** dữ liệu nhỏ giúp tìm quy luật; phản ví dụ giúp loại quy luật sai; chứng minh hoặc mô hình đầy đủ mới xác định được phạm vi quy luật đúng.
