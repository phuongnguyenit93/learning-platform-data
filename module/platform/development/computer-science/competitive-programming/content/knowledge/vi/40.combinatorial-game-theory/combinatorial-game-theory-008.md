# Phân biệt luật kết thúc thông thường với luật đảo điều kiện thắng

Trong bài toán trò chơi, cùng một tập nước đi nhưng khác điều kiện thắng có thể tạo ra hai chiến lược khác nhau. Trước khi viết quy hoạch động hoặc dùng công thức XOR, cần xác định chính xác **ai thắng khi người đến lượt không còn nước đi hợp lệ**.

Bài này xét trò chơi hai người, luân phiên, thông tin đầy đủ, không có yếu tố ngẫu nhiên và chắc chắn kết thúc. Hai người đều chơi tối ưu. Khi nói đến Nim, hai người có cùng tập nước đi từ một trạng thái.

## 1. Đọc điều kiện kết thúc trước khi chọn thuật toán

Hai quy ước phổ biến là:

| Quy ước | Người không còn nước đi khi đến lượt | Người thực hiện nước đi cuối cùng |
| --- | --- | --- |
| Luật thông thường, hay **normal play** | Thua | Thắng |
| Luật đảo, hay **misère play** | Thắng | Thua |

Hai cách diễn đạt ở mỗi hàng tương đương đối với một ván có ít nhất một nước đi, kết thúc vì không còn nước đi hợp lệ. Nếu đề cho phép bắt đầu ở trạng thái không có nước đi, hãy dùng quy định trực tiếp về người đến lượt; lúc đó chưa có “người vừa đi nước cuối”.

Ví dụ, một đống có một viên sỏi, mỗi lượt phải lấy ít nhất một viên:

- Theo normal play, lấy viên cuối là thắng.
- Theo misère play, lấy viên cuối là thua.

Tuy nhiên, không được suy ra rằng misère luôn có nghĩa là “không lấy viên cuối cùng”. Trong một trò chỉ cho lấy đúng hai viên, đống còn một viên đã là trạng thái kết thúc dù chưa hết sỏi. Điều quyết định là **còn nước đi hợp lệ hay không**, không phải số vật còn lại có bằng không hay không.

### Danh sách cần gạch chân trong đề

1. Mỗi lượt bắt buộc làm gì? Có được bỏ lượt không?
2. Điều kiện nào khiến ván dừng?
3. Người không thể đi thắng hay thua?
4. Có điều kiện thắng tức thì, chẳng hạn chạm đích hoặc đạt điểm, trước khi kiểm tra hết nước đi không?
5. Mọi ván có chắc chắn hữu hạn không?

Không đổi “thắng” thành “thua” theo cảm giác khi đề có tính điểm, hòa, lượt bỏ qua hoặc điều kiện kết thúc riêng. Những trò đó phải được mô hình hóa theo đúng luật được cho.

## 2. Trạng thái thắng và trạng thái thua đều nhìn từ người sắp đi

Gọi:

- `W(s)`: người đến lượt ở trạng thái `s` có chiến lược bảo đảm thắng.
- `L(s)`: người đến lượt ở trạng thái `s` chắc chắn thua nếu đối thủ chơi tối ưu.
- `Next(s)`: tập trạng thái có thể đạt sau đúng một nước đi hợp lệ.

Trong trò chơi hữu hạn, không có hòa, mỗi trạng thái thuộc đúng một trong hai loại.

Cũng có thể gặp ký hiệu:

- **N-position** tương ứng trạng thái thắng cho người sắp đi.
- **P-position** tương ứng trạng thái thua cho người sắp đi.

Không gắn cứng `W` với người chơi thứ nhất. Sau mỗi nước đi, người “sắp đi” đã đổi.

### Trường hợp cơ sở khác nhau

Nếu `Next(s)` rỗng:

- Normal play: `W(s) = false`.
- Misère play: `W(s) = true`.

### Quy tắc chuyển ở trạng thái còn nước đi không thay đổi

Nếu `Next(s)` không rỗng:

```text
W(s) = true  nếu tồn tại t thuộc Next(s) sao cho W(t) = false.
W(s) = false nếu mọi t thuộc Next(s) đều có W(t) = true.
```

Lý do:

- Đi được sang trạng thái thua thì đối thủ nhận trạng thái thua.
- Nếu mọi nước đi đều đưa đối thủ vào trạng thái thắng, người hiện tại không thể tránh thua.

**Misère thay điều kiện cơ sở, không thay phép “tồn tại một nước đi sang trạng thái thua”.**

Cần tách trường hợp không có nước đi trước khi áp dụng công thức. Nếu chỉ viết “không tìm thấy trạng thái con thua thì hiện tại thua”, chương trình sẽ đánh dấu trạng thái kết thúc là thua, tức vô tình quay về normal play.

## 3. Ví dụ đối chiếu: mỗi lượt lấy 1 hoặc 2 viên

Có một đống `n` viên. Mỗi lượt lấy 1 hoặc 2 viên nhưng không vượt số viên hiện có. Người không thể lấy phải chịu kết quả theo quy ước đang xét.

Đặt `win[n]` là kết quả cho người sắp đi.

### 3.1. Normal play

`win[0] = false`.

- `n = 1`: lấy 1, đưa đối thủ về 0, nên thắng.
- `n = 2`: lấy 2, đưa đối thủ về 0, nên thắng.
- `n = 3`: chỉ đưa đối thủ về 2 hoặc 1; cả hai đều thắng, nên thua.
- `n = 4`: lấy 1, đưa đối thủ về 3, nên thắng.

Các trạng thái thua là `0, 3, 6, 9, ...`.

### 3.2. Misère play

`win[0] = true`: người đến lượt không phải đi nữa và được xử thắng.

- `n = 1`: bắt buộc lấy 1, đưa đối thủ về trạng thái thắng 0, nên thua.
- `n = 2`: lấy 1 để đối thủ nhận 1, nên thắng. Lấy cả 2 lại là nước thua.
- `n = 3`: lấy 2 để đối thủ nhận 1, nên thắng.
- `n = 4`: chỉ đưa đối thủ về 3 hoặc 2; cả hai đều thắng, nên thua.

| Số viên `n` | Normal play | Misère play |
| ---: | :---: | :---: |
| 0 | L | W |
| 1 | W | L |
| 2 | W | W |
| 3 | L | W |
| 4 | W | L |
| 5 | W | W |
| 6 | L | W |
| 7 | W | L |
| 8 | W | W |

Các trạng thái thua của misère là `1, 4, 7, 10, ...`.

Đặc biệt, `n = 2` là trạng thái thắng theo **cả hai luật**. Vì vậy, lấy đáp án normal rồi đảo `WIN ↔ LOSE` là sai.

### 3.3. Công thức và chứng minh

Với đúng tập nước lấy `{1, 2}`:

- Normal play thua khi và chỉ khi `n % 3 == 0`.
- Misère play thua khi và chỉ khi `n % 3 == 1`.

Chứng minh cho misère:

1. Với `n = 1`, nước duy nhất buộc người hiện tại lấy viên cuối và thua.
2. Từ một số dương dư 1 khi chia 3, lấy 1 hoặc 2 sẽ sang số dư 0 hoặc 2. Riêng `n = 1`, chỉ có nước lấy 1; đích đến là trạng thái thắng 0.
3. Từ số dương dư 2, lấy 1 để sang số dư 1.
4. Từ số dương dư 0, lấy 2 để sang số dư 1.
5. Kết hợp quy nạp theo `n`: các trạng thái dư 1 là thua, các trạng thái dương còn lại là thắng. Trạng thái 0 thắng theo quy ước cơ sở.

Công thức này giảm mỗi truy vấn xuống `O(1)). Nhưng nó được chứng minh cho tập `{1, 2}`, không được áp dụng nguyên xi khi đổi tập số được lấy.

## 4. Cài đặt quy hoạch động cho tập nước lấy bất kỳ

Một mô hình tổng quát hơn:

- Có `n` viên.
- Cho `k` số nguyên dương `a[i]`.
- Mỗi lượt chọn một `a[i] <= n` và lấy đúng số đó.
- `mode = 0` là normal play, `mode = 1` là misère play.

Ví dụ giới hạn phù hợp: `0 <= n <= 10^6`, `1 <= k <= 20`, `1 <= a[i] <= 10^6`. Vì mỗi nước giảm số viên ít nhất 1, không có chu trình. Có thể tính từ 0 đến `n`.

Không chỉ `n = 0` mới có thể hết nước đi. Nếu tập được lấy là `{2, 5}`, cả 0 và 1 đều là trạng thái kết thúc. Phải nhận diện tất cả những trạng thái này.

### Mã C++17

Chương trình in:

- Dòng 1: `WIN` hoặc `LOSE` cho người sắp đi.
- Dòng 2: số viên nên lấy trong một nước thắng; in `-1` nếu đang thua hoặc không có nước đi. Trạng thái kết thúc theo misère là thắng nhưng vẫn không có nước nào để in.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k, mode;
    cin >> n >> k >> mode;

    vector<int> moves(k);
    for (int &x : moves) cin >> x;
    sort(moves.begin(), moves.end());
    moves.erase(unique(moves.begin(), moves.end()), moves.end());

    const bool misere = (mode == 1);
    vector<unsigned char> win(n + 1, 0);

    for (int s = 0; s <= n; ++s) {
        bool hasLegalMove = false;
        bool canWin = false;

        for (int x : moves) {
            if (x > s) break;
            hasLegalMove = true;
            // Sau nước này, đối thủ là người đến lượt.
            if (!win[s - x]) {
                canWin = true;
                break;
            }
        }

        if (!hasLegalMove) {
            win[s] = misere;  // Normal: thua. Misere: thắng.
        } else {
            win[s] = canWin;
        }
    }

    int chosenMove = -1;
    if (win[n]) {
        for (int x : moves) {
            if (x > n) break;
            if (!win[n - x]) {
                chosenMove = x;
                break;
            }
        }
    }

    cout << (win[n] ? "WIN" : "LOSE") << '\n';
    cout << chosenMove << '\n';
}
```

### Ví dụ chạy

Đầu vào:

```text
4 2 1
1 2
```

Đầu ra:

```text
LOSE
-1
```

Đổi `n` thành 2, giữ luật misère:

```text
2 2 1
1 2
```

Đầu ra:

```text
WIN
1
```

Không chọn 2 vì lấy hết sẽ nhường chiến thắng cho đối thủ.

### Tính đúng đắn

Chứng minh bằng quy nạp theo số viên `s`:

- Nếu không có nước hợp lệ, chương trình gán đúng kết quả theo luật kết thúc.
- Nếu có nước hợp lệ, mọi `s - x < s` đã được tính đúng.
- Nếu tồn tại một trạng thái con thua, người hiện tại chọn nó để thắng.
- Nếu không có trạng thái con thua, mọi lựa chọn đều để đối thủ thắng, nên hiện tại thua.

Do đó `win[s]` đúng cho mọi `0 <= s <= n`. Với trạng thái thắng còn nước đi, vòng tìm `chosenMove` tìm được một nước chuyển sang trạng thái thua.

### Thời gian và bộ nhớ

- Sắp xếp: `O(k log k)`.
- Quy hoạch động: `O(nk)` ở trường hợp xấu nhất.
- Truy xuất một nước đi: `O(k)`.
- Bộ nhớ: `O(n + k)`; mảng `win` dùng khoảng `n + 1` byte dữ liệu.

Nếu `n` lên tới `10^18`, không cấp phát mảng theo `n`. Khi đó cần chứng minh công thức, tính tuần hoàn hoặc một cấu trúc khác phù hợp với đúng trò chơi. Không suy ra chu kỳ chỉ từ vài trạng thái đầu.

## 5. Nim: cùng luật lấy sỏi nhưng không thể dùng XOR một cách máy móc

Nim có nhiều đống. Mỗi lượt chọn đúng một đống và lấy một số dương viên bất kỳ từ đống đó. Các đống rỗng không tạo nước đi.

Gọi:

- `X = a[0] ^ a[1] ^ ... ^ a[m-1]`: XOR kích thước các đống.
- `ones`: số đống có đúng 1 viên.
- `large`: số đống có ít nhất 2 viên.

### 5.1. Normal Nim

Người sắp đi thắng khi và chỉ khi `X != 0`.

Khi `X != 0`, có thể chọn một đống để đổi XOR tổng thành 0. Khi `X == 0`, mọi nước đi đều làm XOR khác 0.

### 5.2. Misère Nim

Quy tắc xác định người thắng:

```text
Nếu large == 0:
    Thắng khi ones chẵn.
Nếu large > 0:
    Thắng khi X != 0.
```

Trường hợp `ones = 0, large = 0` là không có nước đi, nên thắng theo quy ước misère. Nếu đề bảo đảm còn sỏi lúc bắt đầu thì không gặp trường hợp này ở đầu vào, nhưng vẫn gặp khi phân tích trạng thái con.

**Vì sao vùng toàn đống một viên đặc biệt?**

Mỗi lượt chỉ có thể xóa đúng một đống. Số nước còn lại bằng `ones`:

- Lẻ: người hiện tại buộc thực hiện nước cuối, nên thua.
- Chẵn: đối thủ thực hiện nước cuối, nên người hiện tại thắng.

| Các đống | XOR | Normal Nim | Misère Nim |
| --- | ---: | :---: | :---: |
| `[1]` | 1 | W | L |
| `[1, 1]` | 0 | L | W |
| `[1, 1, 1]` | 1 | W | L |
| `[2]` | 2 | W | W |
| `[2, 2]` | 0 | L | L |
| `[1, 1, 4]` | 4 | W | W |

Các đống kích thước 0 không ảnh hưởng XOR hoặc số đống một viên.

### 5.3. Kết quả thắng giống nhau chưa chắc nước đi thắng giống nhau

Xét `[1, 1, 4]`:

- Normal Nim: xóa đống 4 để đưa XOR về 0, còn `[1, 1]`.
- Misère Nim: cách đó sai, vì đối thủ nhận hai đống một viên và thắng.
- Nước đúng trong misère: giảm đống 4 xuống 1, để lại ba đống một viên. Đối thủ phải nhận trạng thái thua.

Vì vậy, điều kiện “có đống lớn thì xét XOR” dùng để **phân loại kết quả**, không có nghĩa luôn dùng y nguyên nước đi normal Nim.

### 5.4. Xây dựng nước thắng trong misère Nim

- **Không có đống lớn:** nếu số đống một viên chẵn và dương, xóa một đống để đối thủ nhận số lẻ.
- **Đúng một đống lớn:** luôn thắng. Nếu `ones` chẵn, giảm đống lớn xuống 1; nếu `ones` lẻ, xóa đống lớn. Cả hai đều để đối thủ nhận số lẻ đống một viên.
- **Ít nhất hai đống lớn:** nếu XOR khác 0, dùng nước đưa XOR về 0 như normal Nim. Sau một nước vẫn còn ít nhất một đống lớn, nên chưa rơi vào vùng toàn đống một viên.

Vì sao công thức phân loại ở trên đúng?

1. Vùng toàn đống một viên đã được giải bằng chẵn lẻ.
2. Với đúng một đống lớn, XOR không thể bằng 0: XOR của các đống một viên chỉ là 0 hoặc 1, không thể triệt tiêu một số ít nhất 2. Luôn có nước thắng như mô tả.
3. Với trạng thái có đống lớn và XOR bằng 0, thực tế phải có ít nhất hai đống lớn. Mọi nước đi làm XOR khác 0 và không thể xóa hết các đống lớn trong một lượt.
4. Với ít nhất hai đống lớn và XOR khác 0, nước XOR chuẩn đưa về 0 và không thể loại bỏ tất cả đống lớn.

Bằng quy nạp theo tổng số viên, các trạng thái có đống lớn và XOR 0 là thua; những trạng thái có đống lớn và XOR khác 0 là thắng.

### Giới hạn của ngoại lệ Nim

Không áp dụng công thức trên cho trò giới hạn số viên được lấy, lấy đồng thời nhiều đống, tách/gộp đống hoặc các luật khác. Chúng có đồ thị nước đi khác Nim.

Định lý Sprague–Grundy và cách XOR các giá trị Grundy quen thuộc áp dụng cho tổng các trò vô tư hữu hạn theo **normal play**. Không tự động chuyển sang misère bằng cách chỉ đảo Grundy ở trạng thái rỗng rồi tiếp tục dùng XOR. Misère Nim có công thức riêng không có nghĩa mọi trò misère đều có một ngoại lệ chẵn lẻ đơn giản.

## 6. Kiểm thử để bắt lỗi nhầm luật kết thúc

Trước khi nộp, tự tạo các ca nhỏ và viết đáp án bằng tay.

### 6.1. Bộ kiểm thử cho chương trình lấy sỏi

| `n` | Tập lấy | Luật | Kết quả | Nước thắng có thể chọn | Lỗi có thể phát hiện |
| ---: | --- | --- | :---: | ---: | --- |
| 0 | `{1, 2}` | Normal | LOSE | -1 | Cơ sở normal sai |
| 0 | `{1, 2}` | Misère | WIN | -1 | Gán mọi trạng thái hết nước là thua |
| 1 | `{1, 2}` | Misère | LOSE | -1 | Nhầm lấy viên cuối là thắng |
| 2 | `{1, 2}` | Misère | WIN | 1 | Tham lam lấy hết |
| 3 | `{1, 2}` | Normal | LOSE | -1 | Sai phép chuyển |
| 4 | `{1, 2}` | Misère | LOSE | -1 | Đảo đáp án normal thay vì tính lại |
| 1 | `{2}` | Misère | WIN | -1 | Chỉ nhận diện 0 là trạng thái kết thúc |
| 2 | `{2}` | Misère | LOSE | -1 | Bỏ sót việc nước cuối làm mình thua |

Ngoài kết quả thắng/thua, cần kiểm tra nước đi được in:

1. Nước đó hợp lệ.
2. Nếu còn nước đi và trạng thái được báo thắng, nước chọn phải đưa đối thủ vào trạng thái thua.
3. Nếu hết nước đi, không in một thao tác giả để cố “thực hiện chiến thắng”.

### 6.2. Đọc phản hồi từ hệ thống chấm

- Đúng nhiều ca nhưng sai đống nhỏ: kiểm tra luật kết thúc và vùng toàn đống một viên.
- Kết quả thắng/thua đúng nhưng phần dựng nước đi sai: kiểm tra thời điểm chuyển sang giai đoạn cuối.
- Sai khi còn vật nhưng không thể lấy: kiểm tra mọi trạng thái không có nước hợp lệ.
- Quá thời gian hoặc quá bộ nhớ: đối chiếu `n` với `O(nk)` và `O(n)`, không chỉ tối ưu nhập xuất.
- Chương trình dùng đệ quy gặp tràn ngăn xếp: nếu số viên luôn giảm, có thể dùng thứ tự tăng dần như mã trên.

Các dấu hiệu này là gợi ý khoanh vùng; không thay cho một ca phản ví dụ cụ thể.

## 7. Tự luyện và đối chiếu

### Đề bài

1. Với tập lấy `{1, 2}`, đống 8 viên theo misère là thắng hay thua? Nếu thắng, lấy bao nhiêu?
2. Chỉ được lấy đúng 2 viên, ban đầu có 3 viên. Xác định kết quả theo cả hai luật.
3. Misère Nim có các đống `[1, 1, 4]`. Tìm một nước thắng và giải thích vì sao nước XOR chuẩn của normal Nim không phù hợp.

### Tự đối chiếu

1. Thắng, lấy 1 để đối thủ nhận 7, là trạng thái thua vì `7 % 3 == 1`.
2. Chỉ có nước `3 → 1`, rồi không còn nước đi. Normal: người hiện tại thắng. Misère: người hiện tại thua. Không cần lấy hết sỏi mới kết thúc.
3. Giảm 4 xuống 1, để lại ba đống một viên. Xóa hẳn đống 4 để XOR về 0 sẽ để đối thủ nhận hai đống một viên, là trạng thái thắng theo misère.

## 8. Ghi nhớ khi giải đề

- Hỏi trước: **người không đi được thắng hay thua?**
- Gán đúng kết quả cho mọi trạng thái kết thúc.
- Với trạng thái còn nước đi, vẫn tìm một nước sang trạng thái thua.
- Không đảo toàn bộ đáp án normal để có đáp án misère.
- Không chỉ kiểm tra ai thắng; phải kiểm tra cả nước đi thắng.
- Chỉ dùng công thức Nim hoặc Sprague–Grundy khi đúng các giả thiết của chúng.
