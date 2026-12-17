# Nhận diện bất biến và chiến lược đối xứng

Trong một bài trò chơi lập trình thi đấu, số trạng thái có thể quá lớn để duyệt: hai đống đá đã có thể chứa tới `10^18` viên mỗi đống. Tuy nhiên, để xác định người thắng, đôi khi chỉ cần so sánh hai số hoặc kiểm tra một số dư. Phần khó không nằm ở phép tính mà ở việc chứng minh đối thủ luôn có thể bị đưa trở lại một lớp trạng thái bất lợi.

Bài học này tập trung vào hai cách tìm chứng minh đó: **bất biến** và **chiến lược đối xứng**. Mục tiêu là chuyển một nhận xét về hình dạng, chẵn lẻ hay ghép cặp thành lời giải đúng, chạy trong giới hạn thời gian và bộ nhớ.

## 1. Mô hình trò chơi cần xác nhận trước

Trừ khi một ví dụ nói khác, ta xét trò chơi:

- Có hai người, đi luân phiên, biết toàn bộ trạng thái.
- Không có yếu tố ngẫu nhiên.
- Cả hai có cùng tập nước đi hợp lệ tại cùng một trạng thái.
- Trò chơi chắc chắn kết thúc sau hữu hạn nước đi.
- **Ai đến lượt mà không có nước đi hợp lệ thì thua**. Đây là luật chơi thường, còn gọi là *normal play*.

Một **trạng thái thua** là trạng thái mà người sắp đi sẽ thua nếu đối thủ chơi tối ưu. Một **trạng thái thắng** là trạng thái mà người sắp đi có ít nhất một cách bảo đảm thắng.

Hai tính chất cơ bản:

1. Trạng thái không có nước đi là trạng thái thua.
2. Trạng thái thắng có ít nhất một nước đi đến trạng thái thua; trạng thái thua chỉ có các nước đi đến trạng thái thắng.

Nhận xét “tôi có thể đáp trả” phải được hiểu trong mô hình này. Nếu đề đổi thành “người đi nước cuối cùng thua”, cho phép bỏ lượt, hoặc có thể lặp vô hạn, kết luận thắng thua cần được chứng minh lại.

## 2. Phân biệt ba loại đại lượng

### 2.1. Bất biến theo từng nước đi

Một đại lượng `I(S)` là bất biến nếu mọi nước đi hợp lệ `S → S'` đều thỏa:

```text
I(S') = I(S)
```

Ví dụ: mỗi lượt bỏ đúng hai viên khỏi một đống, nên số viên còn lại modulo 2 không đổi.

Bất biến giúp loại trừ những trạng thái không thể đạt tới. Nhưng **biết một bất biến chưa đồng nghĩa với biết người thắng**. Cần nối bất biến với trạng thái kết thúc hoặc quy tắc thắng thua.

### 2.2. Đại lượng giảm để bảo đảm kết thúc

Một hàm `R(S)` nhận giá trị nguyên không âm và giảm nghiêm ngặt sau mỗi nước đi là một chứng cứ rằng trò chơi không kéo dài vô hạn.

Ví dụ:

- Bỏ đá: tổng số viên đá giảm.
- Đặt quân không được lấy ra: số ô trống giảm.
- Xóa đỉnh: số đỉnh còn lại giảm.

Đây là **đại lượng giảm**, không phải bất biến. Trong một chứng minh chiến lược, nó giải thích vì sao “luôn đáp trả được” cuối cùng dẫn đến chiến thắng, thay vì chỉ dẫn đến một chuỗi chơi vô hạn.

### 2.3. Tính chất được khôi phục sau mỗi lượt của một người

Nhiều chiến lược không giữ một tính chất sau *mọi* nước đi. Đối thủ phá tính chất ấy, rồi ta khôi phục nó.

Ví dụ: sau mỗi lượt của ta, hai đống có cùng số đá. Đối thủ lấy đá ở một đống làm chúng khác nhau; ta lấy đúng lượng đó ở đống kia để lập lại cân bằng.

Ta có thể gọi đây là **bất biến chiến lược**. Khi viết lời giải, phải chỉ rõ thời điểm xét:

> Sau lượt của người dùng chiến lược, ngay trước lượt của đối thủ, trạng thái luôn có tính chất P.

Không được viết “hai đống luôn bằng nhau”, vì điều đó sai ở thời điểm vừa sau nước đi của đối thủ.

| Công cụ | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Bất biến từng nước | Điều gì không thay đổi? | Số đá modulo 2 khi chỉ bỏ số chẵn |
| Đại lượng giảm | Vì sao trò chơi phải kết thúc? | Tổng số đá |
| Bất biến chiến lược | Ta khôi phục điều gì sau lượt của mình? | Hai đống bằng nhau |

## 3. Chẵn lẻ: từ quan sát đến kết luận

### 3.1. Ví dụ hoàn chỉnh: mỗi lượt lấy 1 hoặc 3 viên

Có một đống ban đầu gồm `n ≥ 0` viên. Mỗi lượt lấy 1 hoặc 3 viên, miễn không lấy quá số đang có. Người không đi được thua.

Mỗi nước đi bỏ một số lẻ viên. Gọi:

- `n_t`: số viên sau `t` nước đi;
- `t`: tổng số nước đã thực hiện.

Sau một nước đi, `n_t` đổi tính chẵn lẻ và `t` cũng đổi tính chẵn lẻ. Vì thế:

```text
(n_t + t) modulo 2 = n modulo 2
```

Đây là một bất biến trên trạng thái mở rộng gồm cả số nước đã đi.

Vì luôn có thể lấy 1 viên khi đống chưa rỗng, trò chơi chỉ kết thúc tại `n_t = 0`. Suy ra tổng số nước đi có cùng tính chẵn lẻ với `n`:

- `n` lẻ: tổng số nước lẻ, người thứ nhất đi nước cuối và thắng.
- `n` chẵn: tổng số nước chẵn, người thứ hai thắng.
- `n = 0`: không có nước nào, người thứ nhất thua.

Ở trò chơi này, kết quả không phụ thuộc lựa chọn lấy 1 hay 3. Điều đó đến từ **cả hai** dữ kiện: mỗi nước lấy số lẻ và trạng thái kết thúc duy nhất là đống rỗng.

### 3.2. Vì sao “có bất biến” vẫn có thể chưa đủ?

Nếu chỉ được lấy 2 hoặc 4 viên, tính chẵn lẻ của số đá được bảo toàn. Nhưng:

- `n = 2`: người đầu lấy hết và thắng.
- `n = 6`: người đầu chỉ có thể để lại 4 hoặc 2; đối thủ lấy hết và thắng.

Hai trạng thái có cùng tính chẵn lẻ nhưng khác kết quả. Như vậy, `n modulo 2` không phân loại được toàn bộ trạng thái thắng thua.

Khi gặp một bất biến, hãy hỏi tiếp:

1. Nó phân chia được những trạng thái nào?
2. Các trạng thái kết thúc nằm trong lớp nào?
3. Nó có quyết định số lượt, hay chỉ quyết định khả năng đạt tới một trạng thái?
4. Có hai trạng thái cùng giá trị bất biến nhưng khác kết quả không?

## 4. Bất biến chiến lược qua số dư: trò lấy 1 hoặc 2 viên

Có `n` viên, mỗi lượt lấy 1 hoặc 2 viên. Người không có nước đi thua.

Xét lớp trạng thái:

```text
L = {n : n chia hết cho 3}
```

Đây **không** phải một bất biến của từng nước đi: lấy 1 hoặc 2 viên sẽ đổi số dư modulo 3.

Tuy nhiên, nếu trước lượt đối thủ có `n = 3q > 0`:

- Đối thủ lấy 1, ta lấy 2.
- Đối thủ lấy 2, ta lấy 1.

Sau một cặp lượt, số viên giảm đúng 3 và lại chia hết cho 3. Nước đáp trả luôn hợp lệ:

- Sau khi đối thủ lấy 1 từ ít nhất 3 viên, còn ít nhất 2 viên.
- Sau khi đối thủ lấy 2, còn ít nhất 1 viên.

Trạng thái 0 thuộc `L` và là trạng thái thua. Người bắt đầu lượt tại một số dương chia hết cho 3 không thể thoát khỏi chuỗi đáp trả này.

Do đó:

- `n % 3 == 0`: người thứ nhất thua.
- `n % 3 == 1`: người thứ nhất lấy 1 rồi dùng chiến lược trên.
- `n % 3 == 2`: người thứ nhất lấy 2 rồi dùng chiến lược trên.

Đây là mẫu quan trọng: **tạo một trạng thái mục tiêu, rồi khôi phục nó sau mỗi lượt của đối thủ**.

## 5. Đối xứng là một cơ chế khôi phục trạng thái

Đối xứng có thể là:

- Hoán đổi hai đống bằng nhau.
- Phản chiếu các ô qua một trục.
- Quay bàn cờ để ghép các vị trí tương ứng.
- Hoán đổi hai bản sao độc lập của cùng một trò chơi.

Một phép ghép cặp thường được mô tả bởi hàm `f` thỏa:

```text
f(f(x)) = x
```

Nghĩa là ghép hai lần trở về đối tượng ban đầu. Nếu thêm `f(x) ≠ x`, mỗi đối tượng được ghép với một đối tượng khác, không có điểm cố định.

Nhưng một phép đối xứng đẹp trên hình chưa đủ. Ta cần một quy tắc ở mức **nước đi**:

> Khi đối thủ đi ở một phần, ta thực hiện nước đi tương ứng ở phần còn lại, và nước đáp trả đó vẫn hợp lệ.

### 5.1. Mẫu ghép hai bản sao độc lập

Giả sử trạng thái gồm hai thành phần có trạng thái giống nhau và:

1. Mỗi nước đi chỉ tác động đến đúng một thành phần.
2. Hai thành phần có cùng luật chơi.
3. Thao tác ở một thành phần không thay đổi nước đi hợp lệ ở thành phần kia.
4. Không có chuỗi chơi vô hạn.

Người đi sau có thể sao chép nước vừa đi vào thành phần kia. Sau mỗi lượt đáp trả, hai thành phần lại giống nhau.

Nếu đối thủ có nước đi ở một bản sao, bản sao còn lại trước đó có cùng trạng thái nên cũng có nước đi tương ứng. Đối thủ không thể đi nước cuối mà không bị đáp trả. Do trò chơi hữu hạn, cuối cùng đối thủ đến lượt trong trạng thái không đi được và thua.

Điều kiện “độc lập” rất quan trọng. Nếu một nước đi có thể đồng thời thay đổi cả hai phần, chứng minh trên không tự động áp dụng.

### 5.2. Đối xứng của trạng thái khác với tính hợp lệ của phản chiếu

Để dùng chiến lược phản chiếu trên bàn cờ, cần kiểm tra:

- Phép phản chiếu có giữ nguyên luật và vật cản không?
- Nước đi phản chiếu có nằm trong bàn không?
- Các ô cần dùng có còn trống không?
- Nước đi mới có chồng lên nước vừa đi của đối thủ không?
- Có nước đi nào trùng với chính ảnh phản chiếu của nó không?
- Đề có luật cấm liên quan đến toàn bàn làm nước đáp trả bị vô hiệu không?

Không có điểm cố định ở mức *ô* cũng chưa phải một chứng minh chung cho mọi quân nhiều ô: vẫn phải kiểm tra ảnh của *cả nước đi* có giao nhau hay không.

## 6. Ví dụ trọng tâm: hai đống đá

### 6.1. Đề bài

Có hai đống chứa lần lượt `a, b ≥ 0` viên. Mỗi lượt chọn đúng một đống không rỗng và lấy đi một số nguyên dương viên tùy ý từ đống đó. Không được lấy ở cả hai đống trong cùng lượt. Người không đi được thua.

Hãy xác định người thắng khi cả hai chơi tối ưu; nếu người thứ nhất thắng, tìm một nước mở đầu bảo đảm thắng.

### 6.2. Hai đống bằng nhau là trạng thái thua

Giả sử trước lượt người thứ nhất có `a = b = x`.

- Nếu `x = 0`, người thứ nhất không đi được và thua ngay.
- Nếu `x > 0`, người thứ nhất lấy `k` viên từ một đống, với `1 ≤ k ≤ x`.
- Người thứ hai lấy đúng `k` viên từ đống còn lại.

Sau cặp lượt, hai đống đều còn `x - k` viên. Nước đáp trả hợp lệ vì đống còn lại vẫn có `x` viên.

Tổng số đá giảm nghiêm ngặt. Khi người thứ nhất lấy hết một đống trong trạng thái cân bằng, người thứ hai lấy hết đống kia. Người thứ nhất sau đó không đi được.

Ví dụ:

```text
Ban đầu:             (5, 5)
Người thứ nhất:      (2, 5)   lấy 3 ở đống 1
Người thứ hai:       (2, 2)   lấy 3 ở đống 2
Người thứ nhất:      (2, 1)   lấy 1 ở đống 2
Người thứ hai:       (1, 1)   lấy 1 ở đống 1
Người thứ nhất:      (0, 1)
Người thứ hai:       (0, 0)
Người thứ nhất không đi được.
```

### 6.3. Hai đống khác nhau là trạng thái thắng

Nếu `a > b`, người thứ nhất lấy `a - b` viên ở đống 1. Nếu `b > a`, lấy `b - a` viên ở đống 2.

Cả hai trường hợp đều để lại hai đống bằng nhau. Từ đó, người thứ nhất trở thành người đáp trả trong chiến lược đối xứng.

Kết luận đầy đủ:

```text
a == b  → người thứ hai thắng
a != b  → người thứ nhất thắng
```

Ta đã chứng minh cả hai chiều, không chỉ đưa ra một chiến lược thắng cho vài trường hợp.

### 6.4. Giới hạn của kết luận

Nếu đề chỉ cho lấy đúng 1 viên mỗi lượt, chiến lược đáp trả trên vẫn chứng minh được rằng hai đống bằng nhau là trạng thái thua. Nhưng “khác nhau thì thắng” không còn đúng: `(1, 3)` có tổng 4 viên, nên người thứ hai thắng.

Lý do: khi số lượng được lấy bị hạn chế, người đầu không nhất thiết có thể làm hai đống bằng nhau chỉ trong một lượt. Một chiến lược đủ dùng cho một lớp trạng thái không nhất thiết phân loại được mọi trạng thái.

## 7. Cài đặt cho dữ liệu lớn

### 7.1. Quy ước nhập và xuất của bài mẫu

- Dòng đầu là số bộ kiểm thử `T`, với `1 ≤ T ≤ 200000`.
- Mỗi bộ gồm hai số nguyên `a, b`, với `0 ≤ a, b ≤ 10^18`.
- Luật chơi là luật hai đống đá ở mục 6.
- Nếu người thứ hai thắng, in `Second`.
- Nếu người thứ nhất thắng, in `First i k`: lấy `k` viên ở đống có chỉ số `i`, đánh số 1 và 2.

Ví dụ:

```text
Input
5
0 0
0 7
5 5
9 4
3 8

Output
Second
First 2 7
Second
First 1 5
First 2 5
```

### 7.2. Lời giải C++17

```cpp
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;

    while (T--) {
        long long a, b;
        cin >> a >> b;

        if (a == b) {
            cout << "Second\n";
        } else if (a > b) {
            cout << "First 1 " << (a - b) << '\n';
        } else {
            cout << "First 2 " << (b - a) << '\n';
        }
    }
    return 0;
}
```

- Thời gian: `O(1)` mỗi bộ, `O(T)` cho toàn bộ dữ liệu.
- Bộ nhớ phụ: `O(1)`.
- `long long` chứa được mọi giá trị theo ràng buộc đã nêu.
- Chỉ trừ số nhỏ khỏi số lớn, nên lượng lấy luôn dương và không vượt quá đống được chọn.

Không cần mô phỏng tất cả lượt đi, cũng không cần tạo bảng cho các giá trị đến `10^18`. Chứng minh chiến lược đã thay thế việc duyệt trạng thái.

Nếu đề chỉ yêu cầu tên người thắng, bỏ phần in nước đi. Nếu đề tương tác yêu cầu chơi từng lượt, phải đọc nước đi của đối thủ và thực hiện quy tắc đáp trả theo đúng giao thức; không thể chỉ in một tên người thắng.

## 8. Ví dụ hình học: đặt domino trên hàng có độ dài chẵn

### 8.1. Đề bài

Có một hàng `n` ô trống, đánh số từ 1 đến `n`, với `n ≥ 2` và `n` chẵn. Mỗi lượt đặt một domino che đúng hai ô kề nhau còn trống. Không được chồng quân hoặc lấy quân ra. Người không đặt được thua.

Cần tìm một nước mở đầu bảo đảm người thứ nhất thắng.

### 8.2. Nước mở đầu tạo hai phần độc lập

Viết `n = 2m`. Người thứ nhất đặt domino vào hai ô:

```text
m và m + 1
```

Còn lại hai đoạn trống, mỗi đoạn dài `m - 1`. Hai ô giữa đã bị chiếm nên mọi domino đặt sau đó nằm hoàn toàn ở một trong hai đoạn.

Phản chiếu ô `i` thành ô `n + 1 - i`. Nếu đối thủ đặt vào hai ô `i, i + 1`, ta đặt vào:

```text
n - i, n + 1 - i
```

Hai ô phản chiếu vẫn kề nhau.

Ví dụ với `n = 10`:

```text
Chỉ số:      1 2 3 4 | 5 6 | 7 8 9 10
Mở đầu:      . . . . | A A | . . .  .
Đối thủ:     . B B . | A A | . . .  .
Đáp trả:     . B B . | A A | . C C  .
```

Sau mỗi lượt đáp trả, hai phần lại phản chiếu nhau.

### 8.3. Vì sao nước phản chiếu chắc chắn hợp lệ?

Trước lượt đối thủ, các ô bị chiếm ở hai phần tương ứng với nhau qua phản chiếu. Nếu đối thủ có thể dùng một cặp ô trống, cặp phản chiếu của nó cũng đang trống ở thời điểm đó.

Nước của đối thủ nằm trong một nửa, còn nước đáp trả nằm trong nửa kia. Vì vậy chúng không giao nhau. Nước đáp trả không bị chính nước vừa đi làm mất tính hợp lệ.

Số ô trống giảm sau mỗi lượt. Đối thủ luôn bị đáp trả và cuối cùng sẽ là người hết nước đi trước. Người thứ nhất thắng nhờ đã đặt domino trung tâm rồi làm người đáp trả trên hai phần còn lại.

Không cần giả định bàn phải được phủ kín khi kết thúc. Có thể còn các ô trống lẻ không đặt được domino; chứng minh chỉ dùng việc không còn **nước đi hợp lệ**.

### 8.4. Vì sao không được phản chiếu ngay từ bàn trống?

Bàn `1 × 4` trống có đối xứng, nhưng nếu người thứ nhất đặt domino vào ô 2 và 3 thì nước này phản chiếu thành chính nó. Người thứ hai không thể đặt một domino nữa vào đó.

Đây là ví dụ cho thấy:

> Bàn đối xứng không tự động là trạng thái thua; cần chứng minh mọi nước đi của đối thủ đều có một nước đáp trả khác, còn hợp lệ.

Ở chiến lược đúng, người thứ nhất **chủ động chiếm vùng trung tâm**, loại bỏ nước đi xuyên qua ranh giới ghép cặp.

Kết luận mục này chỉ dành cho `n` chẵn. Với `n` lẻ, không được suy ngược rằng người thứ nhất luôn thua. Chẳng hạn `n = 3` là trạng thái thắng, còn `n = 5` là trạng thái thua theo đúng luật trên.

## 9. Khuôn chứng minh một lớp trạng thái thua

Khi dự đoán một tập trạng thái `L` là tập trạng thái thua, có thể dùng ba bước:

1. **Cơ sở:** các trạng thái kết thúc thuộc `L` và là trạng thái thua.
2. **Rời lớp:** mọi nước đi từ một trạng thái trong `L` đều ra ngoài `L`.
3. **Quay về:** mọi trạng thái ngoài `L` có ít nhất một nước đi đến `L`.

Kết hợp với tính hữu hạn, chứng minh bằng quy nạp ngược theo trạng thái trò chơi cho thấy:

- Trong `L`: mọi nước đi đưa đối thủ đến một trạng thái có đường quay về `L`, nên người sắp đi thua.
- Ngoài `L`: đi vào `L` để giao trạng thái thua cho đối thủ, nên người sắp đi thắng.

Với hai đống đá:

- `L = {(a, b) : a = b}`.
- Trạng thái kết thúc là `(0, 0)`.
- Lấy ở đúng một đống phá tính bằng nhau.
- Nếu hai đống khác nhau, giảm đống lớn để làm chúng bằng nhau.

Với trò lấy 1 hoặc 2 viên:

- `L` gồm các số chia hết cho 3.
- Từ `L` không thể đi vào `L` bằng cách trừ 1 hoặc 2.
- Từ số dư 1 hoặc 2 có thể trừ đúng số dư để trở về `L`.

Nếu chỉ chứng minh được “trong `L` thì thua”, hãy chỉ công bố kết luận đó. Đừng kết luận mọi trạng thái ngoài `L` đều thắng khi chưa có bước quay về.

## 10. Quy trình nhận diện khi làm bài thi

### Bước 1: Chuẩn hóa luật và ràng buộc

Ghi rõ:

- Ai đi trước? Ai thua ở trạng thái không còn nước đi?
- Mỗi lượt được thay đổi đúng một hay nhiều thành phần?
- Có nước bỏ lượt, đi lùi hoặc tái tạo tài nguyên không?
- Dữ liệu nhỏ đủ cho quy hoạch động, hay lớn đến mức cần công thức?

Những từ như “đúng một đống”, “tùy ý số viên”, “hai ô kề nhau” quyết định trực tiếp tính đúng của chiến lược.

### Bước 2: Tìm trạng thái kết thúc và đại lượng giảm

Không mặc định “không còn nước đi” đồng nghĩa “không còn vật nào”. Hàng domino có thể còn ô trống nhưng không còn hai ô trống kề nhau.

### Bước 3: Thử các cấu trúc đơn giản

Ưu tiên kiểm tra:

- Tổng hoặc từng thành phần chẵn/lẻ.
- Số dư theo một chu kỳ ngắn.
- Hai thành phần bằng nhau.
- Các cặp vị trí phản chiếu.
- Một vùng trung tâm có thể xử lý bằng nước đầu tiên.

Đây là các hướng tạo giả thuyết, chưa phải kết luận.

### Bước 4: Viết nước đáp trả cụ thể

Thay câu “đi đối xứng” bằng công thức hoặc thao tác rõ ràng:

- “Đối thủ lấy `k` ở đống 1 thì lấy `k` ở đống 2.”
- “Đối thủ dùng ô `i, i + 1` thì dùng ô `n - i, n + 1 - i`.”
- “Đối thủ lấy `x` viên, với `x ∈ {1, 2}`, thì lấy `3 - x` viên.”

Sau đó kiểm tra điều kiện hợp lệ bằng các giới hạn cụ thể.

### Bước 5: Chứng minh kết thúc và phân loại phạm vi

Trả lời riêng hai câu:

1. Chiến lược này thắng từ những trạng thái nào?
2. Có đủ chứng minh để kết luận các trạng thái còn lại thua không?

### Bước 6: Rút gọn cài đặt và chuẩn bị kiểm thử

Nếu chỉ cần quyết định người thắng, thường không cần lưu hay mô phỏng chiến lược. Giữ chứng minh đầy đủ trong lời giải, còn chương trình chỉ tính điều kiện cần xuất.

## 11. Tự tạo ca kiểm thử và đọc kết quả chấm

### 11.1. Bộ kiểm thử có mục đích cho hai đống đá

| Trường hợp | Dữ liệu | Kết quả cần có | Lỗi dễ phát hiện |
|---|---|---|---|
| Hết nước ngay | `0 0` | `Second` | Quên trạng thái kết thúc |
| Một đống rỗng | `0 1` | `First 2 1` | Chọn sai đống |
| Bằng nhau nhỏ | `1 1` | `Second` | Nhầm người đáp trả |
| Lệch một viên | `6 5` | `First 1 1` | Tính sai lượng lấy |
| Đổi thứ tự | `5 6` | `First 2 1` | Giả định đống 1 luôn lớn |
| Bằng nhau lớn | `10^18 10^18` | `Second` | Dùng kiểu số quá nhỏ |
| Lệch rất lớn | `10^18 0` | `First 1 10^18` | Tràn số hoặc mô phỏng quá lâu |

Trong bảng, `10^18` là cách viết toán học; khi tạo tệp input phải ghi số nguyên `1000000000000000000`.

Với mỗi nước thắng `First i k`, tự kiểm tra ba điều:

1. `k > 0`.
2. Đống `i` chứa ít nhất `k` viên.
3. Sau khi lấy, hai đống bằng nhau.

Những kiểm tra này bắt lỗi xuất nước đi ngay cả khi tên người thắng đã đúng.

### 11.2. Dùng lời giải vét cạn nhỏ để kiểm tra giả thuyết

Với một trò chơi hữu hạn nhỏ, có thể tính:

```text
win(S):
    nếu S không có nước đi: false
    nếu tồn tại S' đi được từ S và win(S') == false: true
    ngược lại: false
```

Lưu kết quả từng trạng thái để không tính lại. Nếu mỗi đống tối đa `M` viên và có thể lấy tùy ý ở một đống, có `O(M^2)` trạng thái, mỗi trạng thái tối đa `2M` nước đi. Cách kiểm tra trực tiếp dùng `O(M^3)` thời gian và `O(M^2)` bộ nhớ.

Cách này chỉ phù hợp cho giá trị nhỏ, không phải lời giải nộp với `10^18`. Nó hữu ích để tìm phản ví dụ cho dự đoán như “cứ tổng chẵn là thua”.

Một dãy kiểm thử khớp không thay thế chứng minh. Chỉ một phản ví dụ đã đủ bác bỏ quy luật sai.

### 11.3. Diễn giải phản hồi từ hệ thống chấm

- **Wrong Answer:** kiểm tra luật nước cuối, trạng thái 0, điều kiện ghép cặp, chỉ số đống và định dạng output. Thêm các ca bất đối xứng nhỏ.
- **Time Limit Exceeded:** kiểm tra có đang mô phỏng từng viên hoặc duyệt mọi trạng thái thay vì dùng điều kiện đã chứng minh không.
- **Runtime Error:** kiểm tra kiểu số, cấp phát bảng không cần thiết và truy cập chỉ số.
- **Accepted:** chương trình vượt qua bộ kiểm thử của hệ thống; phần giải thích vẫn cần nêu đúng phạm vi của chiến lược, không mở rộng sang luật chơi khác.

## 12. Các bẫy thường gặp

### “Đối xứng nên người thứ hai thắng”

Sai nếu có nước đi cố định qua phép đối xứng hoặc nước phản chiếu chồng lên nước vừa đi. Hãy thử một nước ở trung tâm trước khi tin vào lập luận phản chiếu.

### “Cứ làm giống hệt đối thủ”

Cần làm ở một phần khác có cùng trạng thái, không phải lặp thao tác trên đúng phần vừa bị thay đổi. Sau khi đối thủ lấy sạch một đống, lấy thêm ở đống đó là bất hợp lệ; lấy ở đống ghép cặp mới là chiến lược đúng.

### “Một nước từ bên này không ảnh hưởng bên kia”

Phải chứng minh từ luật đề. Một nước được lấy đá ở cả hai đống, đặt quân chắn cả hai vùng, hoặc kích hoạt một giới hạn dùng chung có thể làm mất tính độc lập.

### “Chẵn lẻ giống nhau thì kết quả giống nhau”

Chỉ đúng khi có chứng minh riêng cho trò chơi. Với phép lấy 2 hoặc 4 viên, trạng thái 2 và 6 là phản ví dụ.

### “Người luôn đáp trả chắc chắn thắng trong mọi luật”

Với luật *người lấy viên cuối thua*, hai đống `(1, 1)` không còn là trạng thái thua cho người đi trước. Người đầu lấy một đống; đối thủ buộc lấy viên cuối và thua. Không được tái dùng nguyên kết luận của luật chơi thường.

## 13. Bài tập tự luyện

Hãy giải phần đề trước, rồi mới đọc phần tự đối chiếu.

### Bài 1: Hoàn thành chiến lược hai đống

Có hai đống `(12, 7)`, mỗi lượt lấy tùy ý số viên dương ở đúng một đống.

1. Người đầu nên mở bằng nước nào?
2. Sau nước mở đầu, đối thủ lấy 4 viên ở đống 2. Đáp trả thế nào?
3. Đại lượng nào chứng minh trò chơi kết thúc?

### Bài 2: Thay đổi tập nước đi

Có một đống `n` viên, mỗi lượt lấy từ 1 đến `k` viên, với `k ≥ 1`; người không đi được thua.

1. Dự đoán lớp trạng thái thua.
2. Từ một trạng thái trong lớp đó, nếu đối thủ lấy `x` viên, cần lấy bao nhiêu để quay về lớp mục tiêu?
3. Vì sao nước đáp trả đủ đá để thực hiện?

### Bài 3: Phản chiếu domino

Hàng có 10 ô, mỗi lượt đặt domino lên hai ô trống kề nhau.

1. Nước mở đầu đối xứng là gì?
2. Đối thủ đặt vào ô 1 và 2 thì đáp trả ở đâu?
3. Vì sao không có domino nào ở lượt sau băng qua giữa hai nửa?

### Bài 4: Tìm lỗ hổng

Một lời giải cho hai đống đá phát biểu:

> “Dù mỗi lượt chỉ được lấy tối đa 2 viên ở một đống, nếu hai đống khác nhau thì người đầu luôn lấy phần chênh lệch và thắng.”

Hãy chỉ ra một trạng thái mà nước đề xuất không hợp lệ. Điều này đã đủ chứng minh trạng thái ấy là thua chưa?

## 14. Tự đối chiếu

### Bài 1

Lấy 5 viên ở đống 1, để lại `(7, 7)`. Nếu đối thủ lấy 4 ở đống 2, còn `(7, 3)`; đáp trả bằng cách lấy 4 ở đống 1, để lại `(3, 3)`. Tổng số đá là số nguyên không âm giảm sau mỗi nước.

### Bài 2

Lớp trạng thái thua là các bội của `k + 1`.

Nếu trước lượt đối thủ còn `q(k + 1) > 0` và họ lấy `x`, với `1 ≤ x ≤ k`, ta lấy `k + 1 - x`. Lượng này nằm trong khoảng 1 đến `k`. Số đá còn sau nước đối thủ ít nhất là `k + 1 - x`, nên đáp trả hợp lệ.

Nếu ban đầu không chia hết cho `k + 1`, lấy số dư trước, rồi áp dụng chiến lược đáp trả. Nếu ban đầu bằng 0, người đầu thua ngay.

### Bài 3

Mở đầu ở ô 5 và 6. Đối thủ đặt ở ô 1 và 2 thì đáp trả ở ô 9 và 10. Hai ô trung tâm đã bị chiếm, nên mọi domino sau đó phải nằm hoàn toàn trong một trong hai đoạn còn lại.

### Bài 4

Ở trạng thái `(1, 4)`, phần chênh lệch là 3, vượt quá giới hạn được lấy 2. Điều đó bác bỏ **nước đi và chứng minh được đề xuất**, chưa đủ để kết luận trạng thái này thua.

Muốn phân loại trạng thái `(1, 4)`, cần phân tích đầy đủ các lựa chọn hoặc xây dựng một chiến lược khác. Việc một nước được đề xuất không hợp lệ chỉ bác bỏ lập luận đó, không tự động xác định người thắng.

## 15. Tóm tắt

- Bất biến mô tả điều không đổi; đại lượng giảm bảo đảm kết thúc.
- Bất biến chiến lược có thể chỉ được khôi phục sau mỗi lượt của một người.
- Đối xứng chỉ hữu ích khi biến được thành nước đáp trả **khác và hợp lệ**.
- Ghép hai thành phần giống nhau cần điều kiện độc lập; bàn có hình đối xứng chưa đủ.
- Chứng minh một lớp trạng thái thua phải phân biệt “từ lớp đó luôn thua” với “ngoài lớp đó luôn thắng”.
- Trong bài thi, hãy dùng cấu trúc để rút số trạng thái khổng lồ xuống một phép so sánh hoặc số dư, rồi kiểm thử các ca biên và các tình huống phá đối xứng.

