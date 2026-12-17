# Chứng minh cấu trúc con tối ưu và tính đầy đủ của trạng thái

Một công thức quy hoạch động có thể chạy nhanh, cho kết quả hợp lý trên nhiều ví dụ, nhưng vẫn sai vì đã bỏ mất một thông tin ảnh hưởng đến quyết định sau này. Ngược lại, lưu toàn bộ lịch sử thường làm số trạng thái tăng đến mức không thể chạy trong giới hạn đề bài.

Bài toán thiết kế trạng thái vì thế có hai yêu cầu: giữ đủ thông tin để tiếp tục đúng và loại bỏ những chi tiết không còn ảnh hưởng. Chứng minh **cấu trúc con tối ưu** giải thích vì sao có thể dùng đáp án tối ưu của bài toán con. Chứng minh **tính đầy đủ của trạng thái** giải thích vì sao những thông tin được lưu thực sự mô tả đúng bài toán con đó.

Trong lập trình thi đấu, hai chứng minh này giúp bạn phát hiện lỗi mô hình trước khi viết mã, chọn thứ tự tính phù hợp và tạo ca kiểm thử khi hệ thống chấm báo sai.

## 1. Ba câu hỏi cần tách riêng

Khi đề xuất một lời giải quy hoạch động, hãy trả lời ba câu hỏi:

1. **Trạng thái nói gì?** Mỗi chỉ số hoặc thành phần đại diện cho điều kiện nào? Giá trị lưu là tối đa, tối thiểu, số cách hay tính khả thi?
2. **Vì sao công thức chuyển đúng?** Các lựa chọn có bao phủ mọi nghiệm không? Có tạo ra nghiệm không hợp lệ không?
3. **Vì sao cách tính đúng?** Các trạng thái phụ thuộc đã được xử lý chưa? Khởi tạo và cập nhật có đúng ý nghĩa đã định nghĩa không?

Một lỗi ở câu thứ nhất không thể sửa chỉ bằng đổi thứ tự vòng lặp. Một công thức đúng về toán học cũng có thể bị cài đặt sai ở câu thứ ba.

Ví dụ, tên `dp[i]` chưa phải là định nghĩa. Câu “`dp[i]` là đáp án tốt nhất đến `i`” vẫn thiếu: đã dùng bao nhiêu tài nguyên, có được bỏ phần tử không, có điều kiện gì ở phần tử cuối và đang xét những lựa chọn nào?

## 2. Cấu trúc con tối ưu là gì?

Một bài toán có cấu trúc con tối ưu phù hợp với một cách phân rã nếu có thể xây dựng lời giải tối ưu của bài toán hiện tại từ lời giải tối ưu của các bài toán con **với đúng điều kiện biên và ràng buộc còn lại**.

Cụm “với đúng điều kiện” quyết định tính chính xác. Bài toán con không nhất thiết là phiên bản nhỏ hơn chỉ theo kích thước; nó còn có thể bị cố định ngân sách, điểm cuối, số lần đã dùng một thao tác hoặc trạng thái của biên.

### 2.1. Lập luận thay thế

Một cách chứng minh phổ biến cho bài toán tối đa hóa:

1. Lấy một lời giải tối ưu của bài toán hiện tại.
2. Cố định lựa chọn cuối hoặc một phần quyết định nào đó.
3. Xác định chính xác bài toán con mà phần còn lại phải giải.
4. Giả sử phần còn lại chưa tối ưu cho bài toán con đó.
5. Thay nó bằng một lời giải tốt hơn của cùng bài toán con.
6. Chứng minh phép thay giữ nguyên tính hợp lệ và làm kết quả toàn cục tốt hơn, trái với tính tối ưu ban đầu.

Đối với bài toán tối thiểu hóa, thay “tốt hơn” bằng “chi phí nhỏ hơn”.

Điều khó thường nằm ở bước 5 và 6. Nếu phần thay thế sử dụng nhiều tài nguyên hơn mức được phép, thay đổi điểm nối hoặc vi phạm một ràng buộc với phần đã cố định, phép thay không hợp lệ và lập luận thất bại.

### 2.2. Cấu trúc con tối ưu không phải lựa chọn tham lam

Quy hoạch động có thể xét nhiều lựa chọn rồi lấy giá trị tốt nhất. Cấu trúc con tối ưu bảo đảm rằng sau khi cố định một lựa chọn, phần còn lại có thể được giải tối ưu bằng bài toán con thích hợp.

Nó không tự chứng minh rằng một lựa chọn cục bộ cụ thể luôn tốt nhất. Muốn chỉ chọn một nhánh mà bỏ các nhánh khác, cần thêm lập luận chứng minh việc bỏ đó an toàn.

Ví dụ, trong bài toán ba lô 0/1, việc các bài toán con có đáp án tối ưu không làm cho quy tắc “luôn lấy vật có tỉ lệ giá trị/trọng lượng lớn nhất” trở thành đúng.

## 3. Trạng thái đủ thông tin nghĩa là gì?

Hãy tưởng tượng thuật toán đã thực hiện một số lựa chọn. Những lựa chọn đã thực hiện tạo thành một **lịch sử**. Khi tiếp tục, có thể cần biết một phần của lịch sử đó.

Một cách kiểm tra tính đủ của trạng thái là hỏi:

> Nếu hai lịch sử được biểu diễn bằng cùng một trạng thái, chúng có cho phép những cách tiếp tục giống nhau không? Mỗi cách tiếp tục có tạo ra cùng phần đóng góp bổ sung vào mục tiêu không?

Đây là một điều kiện đủ rất hữu ích cho nhiều bài toán có mục tiêu cộng dồn. Nếu câu trả lời là có, tương lai không cần biết thêm lịch sử. Với cùng một trạng thái:

- Trong bài toán tối đa hóa, chỉ cần giữ lịch sử có giá trị tích lũy lớn nhất.
- Trong bài toán tối thiểu hóa, chỉ cần giữ lịch sử có chi phí tích lũy nhỏ nhất.

Mọi phần tiếp tục hợp lệ có thể ghép với lịch sử được giữ lại, và phần đóng góp tương lai không đổi. Các lịch sử kém hơn không thể tạo ra kết quả toàn cục tốt hơn.

Điều kiện trên là cách chứng minh đơn giản, không phải điều kiện cần duy nhất cho mọi phép rút gọn trạng thái. Có những lời giải dùng quan hệ trội tinh tế hơn; khi đó phải chứng minh riêng rằng lịch sử bị loại luôn có thể được thay thế an toàn.

### 3.1. Những thông tin thường ảnh hưởng đến tương lai

| Ràng buộc của đề | Thông tin có thể cần trong trạng thái |
|---|---|
| Có giới hạn ngân sách | Ngân sách còn lại hoặc đã dùng |
| Chỉ dùng ưu đãi một lần | Ưu đãi đã được dùng hay chưa |
| Chọn đúng `k` đối tượng | Số đối tượng đã chọn hoặc còn phải chọn |
| Không chọn hai phần tử kề nhau | Thông tin về lựa chọn ở biên, hoặc cách phân rã loại bỏ được phụ thuộc đó |
| Một số đỉnh đã đi qua không được dùng lại | Tập đỉnh đã dùng, nếu không có cấu trúc khác giúp bỏ thông tin này |
| Cách ghép phụ thuộc hai đầu một đoạn | Hai đầu đoạn hoặc dữ kiện biên tương đương |

Bảng chỉ gợi ý câu hỏi. Không phải cứ thấy một điều kiện là thêm ngay một chiều. Một cách phân rã tốt đôi khi mã hóa được điều kiện đó mà không cần lưu trực tiếp.

### 3.2. Giữ giá trị tốt nhất cần có lý do

Giả sử hai lịch sử có cùng điểm cuối. Lịch sử A tốn ít tiền hơn lịch sử B. Chỉ từ đó chưa thể kết luận B vô dụng: có thể A đã dùng hết vé miễn phí, còn B vẫn giữ vé cho chặng đường đắt phía trước.

Câu “cùng điểm cuối thì chỉ giữ chi phí nhỏ nhất” chỉ đúng khi điểm cuối đã chứa đủ thông tin cần cho tương lai hoặc khi có một chứng minh trội khác phù hợp.

## 4. Phản ví dụ: đường đi có một mã giảm giá

### 4.1. Đề bài nhỏ

Xét đồ thị có hướng với trọng số nguyên không âm. Chi phí của một hành trình là tổng chi phí các cạnh đã đi. Được dùng một mã giảm giá **nhiều nhất một lần** để thay chi phí một cạnh trọng số `w` thành `⌊w/2⌋`.

Hành trình được phép đi qua đỉnh nhiều lần. Mục tiêu là tìm chi phí nhỏ nhất từ `s` đến `t`.

Đồ thị chỉ có hai cạnh:

```text
s --10--> v --100--> t
```

Tại `v`, có hai lịch sử:

| Lịch sử | Chi phí đã trả | Đã dùng mã? | Chi phí tốt nhất cho cạnh còn lại | Tổng cuối cùng |
|---|---:|---|---:|---:|
| Dùng mã ở cạnh `s → v` | 5 | Có | 100 | 105 |
| Chưa dùng mã | 10 | Chưa | 50 | 60 |

Nếu chỉ lưu chi phí nhỏ nhất đến mỗi đỉnh và giữ lịch sử có chi phí `5` tại `v`, ta có thể loại mất lịch sử dẫn đến đáp án `60`.

Hai lịch sử cùng kết thúc tại `v` nhưng không có cùng khả năng tiếp tục: một lịch sử còn quyền giảm giá, lịch sử kia không còn. Trạng thái chỉ có đỉnh `v` chưa đủ.

### 4.2. Bổ sung thông tin còn thiếu

Định nghĩa:

```text
dist[v][0] = chi phí nhỏ nhất để đến v khi chưa dùng mã
dist[v][1] = chi phí nhỏ nhất để đến v khi đã dùng mã
```

Với cạnh `v → u` trọng số `w`, các chuyển tiếp hợp lệ là:

```text
(v, 0) → (u, 0), chi phí thêm w
(v, 0) → (u, 1), chi phí thêm floor(w / 2)
(v, 1) → (u, 1), chi phí thêm w
```

Không có chuyển tiếp dùng mã từ lớp `1` lần nữa. Khởi đầu ở `(s, 0)` với chi phí `0`. Vì dùng mã nhiều nhất một lần, đáp án là:

```text
min(dist[t][0], dist[t][1])
```

Nếu đề đổi thành bắt buộc dùng đúng một lần thì điều kiện kết thúc cũng phải đổi: chỉ lấy `dist[t][1]`.

### 4.3. Vì sao trạng thái mới đủ?

Hai lịch sử cùng kết thúc tại `(v, used)` có:

- Cùng đỉnh bắt đầu cho phần hành trình còn lại.
- Cùng quyền sử dụng mã giảm giá.
- Cùng đồ thị và trọng số cho các bước tiếp theo.

Vì bài toán cho phép đi qua đỉnh nhiều lần, tập đỉnh đã đi trước đó không hạn chế hành trình tiếp theo. Mọi cách tiếp tục hợp lệ từ một lịch sử đều áp dụng được cho lịch sử kia, với cùng chi phí bổ sung.

Do đó trong mỗi trạng thái `(v, used)`, lịch sử có chi phí lớn hơn không thể tạo ra tổng nhỏ hơn. Có thể chỉ giữ chi phí nhỏ nhất.

Nếu đề bổ sung điều kiện “không được đi lại bất kỳ đỉnh nào”, lập luận này cần được xét lại: hai lịch sử tới cùng `v` có thể đã sử dụng những tập đỉnh khác nhau, làm cho các bước được phép tiếp theo khác nhau.

### 4.4. Trạng thái đủ chưa quyết định thứ tự tính

Đồ thị có thể có chu trình. Vì thế không thể mặc nhiên tính mỗi trạng thái đúng một lần theo thứ tự số hiệu đỉnh như một bảng quy hoạch động không có chu trình.

Có thể xem mỗi cặp `(v, used)` là một đỉnh của đồ thị mở rộng. Các chi phí chuyển tiếp đều không âm, nên có thể chạy Dijkstra trên đồ thị đó. Số đỉnh tăng từ `V` lên `2V`, số cạnh không quá `3E`.

Ví dụ này tách rõ hai vấn đề: mô hình trạng thái đủ thông tin và thuật toán tính khoảng cách trên các trạng thái đó.

## 5. Ví dụ đầy đủ: ba lô 0/1

### 5.1. Đề bài và giới hạn

Có `n` vật. Vật `i` có trọng lượng `wᵢ` và giá trị `vᵢ`. Mỗi vật được chọn nhiều nhất một lần. Tổng trọng lượng không vượt sức chứa `W`; được phép không chọn vật nào. Cần tối đa hóa tổng giá trị.

Giả sử:

- `0 ≤ n ≤ 200`;
- `0 ≤ W ≤ 20000`;
- `1 ≤ wᵢ ≤ 20000`;
- `0 ≤ vᵢ ≤ 10⁹`.

Đầu vào gồm `n`, `W`, sau đó là `n` cặp `wᵢ`, `vᵢ`. Đầu ra là giá trị lớn nhất.

### 5.2. Định nghĩa trạng thái chính xác

Đặt:

> `F(i, c)` là tổng giá trị lớn nhất có thể đạt được khi chỉ được chọn trong các vật `1..i` và tổng trọng lượng không vượt `c`.

Miền trạng thái là `0 ≤ i ≤ n`, `0 ≤ c ≤ W`.

Hai thành phần có vai trò khác nhau:

- `i` xác định tập vật còn được phép tham gia bài toán con.
- `c` xác định ngân sách trọng lượng của bài toán con đó.

Không cần lưu thứ tự các vật đã được chọn vì tính hợp lệ và giá trị chỉ phụ thuộc tập vật và tổng trọng lượng. Không có ràng buộc về thứ tự hoặc quan hệ giữa các vật trong đề bài này.

Cần chú ý: `F(i, c)` là đáp án của một bài toán con với **giới hạn trọng lượng `c`**, không khẳng định rằng nghiệm tối ưu đã dùng đúng `c` đơn vị. Không được diễn giải `c` thành trọng lượng thực tế đã sử dụng rồi tiếp tục tính theo cách khác.

### 5.3. Cơ sở

Không có vật nào thì chỉ chọn được tập rỗng:

```text
F(0, c) = 0, với mọi 0 ≤ c ≤ W
```

Do mọi trọng lượng đều dương, sức chứa bằng `0` cũng chỉ cho phép chọn tập rỗng:

```text
F(i, 0) = 0, với mọi 0 ≤ i ≤ n
```

Tất cả trạng thái của phiên bản “không vượt sức chứa” đều có ít nhất một nghiệm hợp lệ là tập rỗng. Vì thế không cần đánh dấu trạng thái không thể đạt trong bảng này.

### 5.4. Chia trường hợp theo vật cuối

Xét `i ≥ 1` và sức chứa `c`.

**Trường hợp không chọn vật `i`.** Tất cả vật được chọn thuộc `1..i - 1`, với sức chứa vẫn là `c`. Giá trị tốt nhất là `F(i - 1, c)`.

**Trường hợp chọn vật `i`.** Chỉ có thể xảy ra nếu `wᵢ ≤ c`. Sau khi dành trọng lượng `wᵢ` cho vật này, phần còn lại chỉ dùng các vật `1..i - 1` và có trọng lượng không vượt `c - wᵢ`. Giá trị tốt nhất là:

```text
F(i - 1, c - wᵢ) + vᵢ
```

Vì vậy:

```text
Nếu wᵢ > c:
    F(i, c) = F(i - 1, c)

Nếu wᵢ ≤ c:
    F(i, c) = max(F(i - 1, c), F(i - 1, c - wᵢ) + vᵢ)
```

### 5.5. Chứng minh cấu trúc con tối ưu

Lấy một nghiệm tối ưu có chọn vật `i`. Bỏ vật đó ra, gọi tập vật còn lại là `S`. Tập `S` chỉ dùng các vật `1..i - 1` và có tổng trọng lượng không vượt `c - wᵢ`.

Giả sử giá trị của `S` nhỏ hơn `F(i - 1, c - wᵢ)`. Khi đó tồn tại một tập `S*` trong các vật `1..i - 1`, có trọng lượng không vượt `c - wᵢ` và giá trị lớn hơn `S`.

Thay `S` bằng `S*`, rồi giữ nguyên vật `i`:

- Không vật nào bị chọn lặp, vì `S*` chỉ dùng các vật có chỉ số nhỏ hơn `i`.
- Tổng trọng lượng không vượt `(c - wᵢ) + wᵢ = c`.
- Tổng giá trị tăng lên.

Ta thu được một nghiệm hợp lệ tốt hơn nghiệm tối ưu ban đầu, mâu thuẫn. Do đó phần còn lại phải có giá trị tối ưu cho đúng bài toán con `F(i - 1, c - wᵢ)`.

Điểm làm phép thay hợp lệ là sức chứa còn lại và tập vật được phép dùng đều đã được cố định trong trạng thái con.

### 5.6. Chứng minh công thức đầy đủ bằng hai chiều

Khi `wᵢ ≤ c`, đặt:

```text
M = max(F(i - 1, c), F(i - 1, c - wᵢ) + vᵢ)
```

**Không nghiệm nào tốt hơn `M`.** Mọi nghiệm hợp lệ hoặc không chọn vật `i`, hoặc có chọn vật `i`. Hai trường hợp rời nhau và bao phủ mọi nghiệm. Trong từng trường hợp, giá trị không vượt ứng viên tương ứng, nên `F(i, c) ≤ M`.

**Có nghiệm đạt `M`.** Một nghiệm đạt `F(i - 1, c)` vẫn hợp lệ khi cho phép thêm vật `i` nhưng không chọn nó. Một nghiệm đạt `F(i - 1, c - wᵢ)` có thể ghép với vật `i` mà không vượt sức chứa và không chọn lặp. Vì vậy cả hai ứng viên đều có thể đạt được, suy ra `F(i, c) ≥ M`.

Từ hai chiều, công thức chuyển đúng. Khi `wᵢ > c`, mọi nghiệm chứa vật `i` đều không hợp lệ; chỉ còn trường hợp không chọn.

Chỉ chứng minh rằng hai ứng viên không vượt đáp án chưa đủ. Cũng cần chứng minh không có dạng nghiệm nào bị bỏ sót. Ngược lại, chỉ cho một cận trên mà không chỉ ra cách đạt được cũng chưa xác định được đáp án.

### 5.7. Chứng minh thuật toán tính đúng

Giả sử một bảng `dp[i][c]` được khởi tạo đúng hàng `i = 0` và tính các hàng theo thứ tự `i = 1, 2, …, n` bằng công thức trên.

Chứng minh quy nạp theo `i`:

- **Cơ sở:** hàng `0` bằng `F(0, c)` với mọi `c`.
- **Giả thiết:** toàn bộ hàng `i - 1` đã bằng các giá trị `F(i - 1, c)` tương ứng.
- **Bước quy nạp:** mỗi ô hàng `i` chỉ dùng các giá trị hàng `i - 1` và công thức đã chứng minh, nên bằng `F(i, c)`.

Kết thúc sau `n` hàng, `dp[n][W] = F(n, W)` là đáp án. Các vòng lặp hữu hạn nên thuật toán dừng.

## 6. Nén bộ nhớ không làm mất ý nghĩa trạng thái

Vì hàng `i` chỉ phụ thuộc hàng `i - 1`, có thể dùng mảng một chiều. Tuy nhiên, ý nghĩa đầy đủ của trạng thái vẫn gồm cả số vật đã xử lý; thông tin này được mang bởi vòng lặp ngoài.

Cài đặt C++17:

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, W;
    cin >> n >> W;

    vector<long long> dp(W + 1, 0);

    for (int i = 1; i <= n; ++i) {
        int weight;
        long long value;
        cin >> weight >> value;

        for (int c = W; c >= weight; --c) {
            dp[c] = max(dp[c], dp[c - weight] + value);
        }
    }

    cout << dp[W] << '\n';
}
```

### 6.1. Vì sao duyệt sức chứa giảm dần?

Trước khi xử lý vật `i`, mọi `dp[c]` đang bằng `F(i - 1, c)`.

Trong lần xử lý vật `i`, khi đang cập nhật sức chứa `c` từ lớn xuống nhỏ:

- Ô `dp[c]` chưa được cập nhật trong lần xử lý này, nên vẫn là `F(i - 1, c)`.
- Vì `weight ≥ 1`, có `c - weight < c`. Ô `dp[c - weight]` cũng chưa được cập nhật trong lần xử lý này, nên là `F(i - 1, c - weight)`.

Vì thế phép gán áp dụng đúng công thức 0/1. Sau khi duyệt xong, mọi ô biểu diễn hàng `i`; các sức chứa nhỏ hơn trọng lượng vật giữ nguyên, đúng với trường hợp không thể chọn vật đó.

### 6.2. Phản ví dụ nếu duyệt tăng dần

Chỉ có một vật trọng lượng `2`, giá trị `3`, sức chứa `4`. Đáp án đúng là `3` vì vật được chọn nhiều nhất một lần.

Nếu duyệt sức chứa tăng dần:

- Ở `c = 2`, cập nhật `dp[2] = 3` bằng vật hiện tại.
- Ở `c = 4`, dùng lại `dp[2]` vừa cập nhật, thu được `dp[4] = 6`.

Mã đã dùng một vật hai lần. Công thức trong vòng lặp không còn lấy dữ liệu hoàn toàn từ hàng trước.

Đây là ví dụ cho thấy “đã bỏ chiều `i` khỏi mảng” không có nghĩa là có thể bỏ sự phân biệt giữa các giai đoạn xử lý trong chứng minh.

### 6.3. Giới hạn thời gian, bộ nhớ và kiểu số

Mỗi vật xét tối đa `W` sức chứa. Thời gian, kể cả đọc đầu vào khi `W = 0`, là `O(n(W + 1))`; thường viết `O(nW)` khi xét `W ≥ 1`. Bộ nhớ phụ trợ là `O(W + 1)`.

Giá trị tối đa không vượt `n · 10⁹ ≤ 2 · 10¹¹`, nên phải dùng kiểu đủ rộng như `long long`. Mảng và vòng lặp vẫn có thể dùng chỉ số kiểu `int` theo giới hạn đã cho.

Nếu giới hạn `W` tăng đến `10⁹`, trạng thái này vẫn đúng về mặt mô hình nhưng bảng theo sức chứa không còn phù hợp về tài nguyên. Khi đó cần tìm mô hình khác, chẳng hạn xét tổng giá trị nếu giới hạn tổng giá trị nhỏ, hoặc khai thác cấu trúc riêng của đề.

## 7. Những thay đổi đặc tả buộc phải xét lại trạng thái

### 7.1. Tổng trọng lượng phải bằng đúng sức chứa

Đổi đề thành: chọn tập vật có tổng trọng lượng **đúng bằng** `c` và giá trị lớn nhất.

Khi đó trạng thái phải được định nghĩa lại, ví dụ `E(i, c)`. Không thể giữ khởi tạo mọi ô bằng `0`, vì không phải trọng lượng nào cũng đạt được.

Cơ sở đúng:

```text
E(0, 0) = 0
E(0, c) = không thể đạt, với c > 0
```

Công thức chuyển giữ dạng chọn hoặc không chọn, nhưng chỉ tạo ứng viên từ một trạng thái con có nghiệm. Khi dùng một số rất âm để biểu diễn “không thể đạt”, cần kiểm tra tính hợp lệ trước khi cộng, thay vì coi nó là một giá trị tối ưu bình thường.

Ví dụ, chỉ có vật `(trọng lượng 2, giá trị 7)` và yêu cầu trọng lượng đúng `3`. Bài toán không có nghiệm. Bảng “không vượt sức chứa” trả `7`, nên không thể dùng kết quả đó cho phiên bản mới.

### 7.2. Phải chọn đúng `k` vật

Cặp `(i, c)` chưa ghi rõ phải chọn bao nhiêu vật. Một mô hình trực tiếp là:

> `F(i, c, k)` là giá trị lớn nhất khi chọn đúng `k` vật trong `1..i`, tổng trọng lượng không vượt `c`.

Nếu chọn vật `i`, bài toán con phải chọn đúng `k - 1` vật. Nếu bỏ vật `i`, vẫn phải chọn đúng `k` vật. Các trạng thái không thể đạt cần được xử lý rõ ràng.

Chiều `k` làm tăng thời gian và bộ nhớ. Trước khi triển khai, cần đối chiếu tích số lượng trạng thái và số chuyển tiếp với giới hạn đề bài.

### 7.3. Mục tiêu không chỉ là một tổng cộng dồn

Nếu đề tối đa hóa giá trị trung bình, tỉ lệ hoặc một mục tiêu phụ thuộc nhiều đại lượng, giữ riêng “tổng tốt nhất” có thể làm mất phương án cần thiết. Hai lịch sử có tổng khác nhau cũng có thể có số lượng phần tử khác nhau, làm thứ tự theo trung bình đảo ngược.

Cần chứng minh phép so sánh mà bạn dùng để loại một lịch sử vẫn an toàn sau mọi cách tiếp tục. Không thể tự động áp dụng quy tắc giữ một giá trị lớn nhất chỉ vì bài toán có chữ “tối đa”.

## 8. Một quy trình thiết kế và chứng minh trạng thái

### Bước 1 — Viết một lời giải vét cạn theo quyết định

Liệt kê các lựa chọn mà một lời giải hợp lệ có thể thực hiện. Với ba lô 0/1, mỗi vật có hai lựa chọn: lấy hoặc bỏ.

Mục tiêu ở bước này là mô tả đầy đủ không gian nghiệm, chưa phải tối ưu thời gian.

### Bước 2 — Xác định thông tin ảnh hưởng đến phần còn lại

Ở một nút của cây tìm kiếm, hỏi: muốn quyết định tiếp thì cần biết gì?

Với cách xét vật từ cuối về đầu, cần biết còn được dùng các vật nào và sức chứa còn lại. Tổng giá trị của phần đã cố định có thể cộng bên ngoài; hàm con chỉ cần trả giá trị tốt nhất bổ sung.

### Bước 3 — Tìm hai lịch sử có cùng trạng thái dự kiến

Cố tình tìm một cặp có cùng trạng thái nhưng tương lai khác nhau. Nếu tìm thấy, bạn đã có phản ví dụ cho tính đủ của trạng thái.

Mã giảm giá đã dùng hay chưa là loại thông tin rất dễ bị bỏ sót khi chỉ nhìn vào chi phí đến một đỉnh.

### Bước 4 — Chứng minh phép gộp hoặc loại lịch sử

Nếu hai lịch sử có cùng khả năng tiếp tục và cùng cách tính phần đóng góp tương lai, giải thích vì sao chỉ giữ lịch sử tốt hơn là an toàn.

Nếu khả năng tiếp tục khác nhau, cần bổ sung thông tin, đổi cách phân rã hoặc chứng minh một quan hệ trội đủ mạnh. Không nên chỉ thêm một chiều theo cảm giác rồi dừng ở đó.

### Bước 5 — Chứng minh chuyển tiếp hợp lệ và đầy đủ

Mỗi chuyển tiếp phải tạo ra một lời giải hợp lệ. Ngược lại, mọi lời giải hợp lệ phải thuộc một trường hợp hoặc có thể được tạo ra từ các chuyển tiếp.

Với tối ưu hóa, cần chứng minh hai phía của đẳng thức giữa giá trị trạng thái và cực trị các ứng viên. Với đếm, còn phải kiểm tra các nhóm nghiệm có giao nhau và bị đếm lặp hay không.

### Bước 6 — Chọn thứ tự tính và kiểm tra khởi tạo

Trạng thái phụ thuộc vào bài toán con nào? Có một thứ tự không chu trình không? Nếu có chu trình, thuật toán xử lý chúng bằng cơ chế gì?

Khởi tạo phải phân biệt ba tình huống: giá trị tối ưu thực sự bằng `0`, trạng thái chưa tính và trạng thái không thể đạt. Ba khái niệm này không mặc nhiên dùng chung một giá trị biểu diễn.

### Bước 7 — Kiểm tra cài đặt và tài nguyên

Nén mảng, đổi thứ tự vòng lặp hoặc thay kiểu số đều có thể làm mất tính chất mà chứng minh đang dựa vào. Chứng minh phải khớp với mã cuối cùng, kể cả thứ tự cập nhật.

Nếu đề yêu cầu xuất cả một nghiệm, chỉ chứng minh giá trị tối ưu chưa hoàn tất yêu cầu. Cần thêm cơ chế khôi phục các lựa chọn và kiểm tra nghiệm khôi phục hợp lệ, đạt đúng giá trị đã tính.

## 9. Kiểm thử nhằm phát hiện trạng thái thiếu thông tin

Các ca ngẫu nhiên đôi khi không chạm vào điểm yếu của mô hình. Hãy tạo ca kiểm thử từ những lịch sử mà trạng thái định gộp lại.

| Điều muốn kiểm tra | Cách tạo ca nhỏ |
|---|---|
| Thiếu trạng thái dùng ưu đãi | Một cạnh đầu rẻ, cạnh sau đắt để giữ ưu đãi đến cuối có lợi |
| Nhầm “không vượt” với “đúng bằng” | Sức chứa không thể đạt chính xác nhưng vẫn có một tập nhẹ hơn |
| Dùng lại vật trong ba lô 0/1 | Một vật, sức chứa đủ cho hai bản sao giả của nó |
| Bỏ quên số lượng phải chọn | Một vật giá trị lớn so với nhiều vật giá trị nhỏ nhưng đủ số lượng |
| Khởi tạo sai | Không có vật; sức chứa bằng `0`; mọi vật đều quá nặng |
| Tràn tổng giá trị | Nhiều vật nhẹ, giá trị lớn, tất cả đều chọn được |

Với `n` nhỏ, vét cạn mọi tập vật rồi so sánh với quy hoạch động là cách kiểm tra hữu ích. Cần áp dụng đúng cùng một đặc tả: cùng điều kiện trọng lượng, số lần chọn vật và quyền chọn tập rỗng.

Khi nhận Wrong Answer, đừng chỉ sửa các biểu thức trong công thức chuyển. Trước hết hãy tìm phản ví dụ nhỏ và kiểm tra xem hai nghiệm có lịch sử khác nhau đã bị gộp vào một trạng thái hay chưa. Nếu trạng thái thiếu thông tin, thay vài dấu so sánh thường chỉ chữa được một ví dụ riêng.

## 10. Bài tập tự luyện

### Bài 1 — Cặp trạng thái bị gộp sai

Đồ thị chỉ có hai cạnh `s → v` trọng số `12` và `v → t` trọng số `80`. Được giảm một cạnh xuống `⌊w/2⌋`, nhiều nhất một lần.

Hãy viết chi phí đến `v` tương ứng với hai trạng thái dùng mã và chưa dùng mã. Đáp án từ `s` đến `t` là bao nhiêu? Vì sao lịch sử rẻ hơn đến `v` chưa chắc dẫn tới đáp án tốt hơn?

### Bài 2 — Ý nghĩa của ô bằng không

Có một vật trọng lượng `2`, giá trị `7`. Bạn khởi tạo toàn bộ mảng bằng `0`, chạy ba lô 0/1 theo sức chứa giảm dần và lấy ô `dp[3]`.

Kết quả đó trả lời câu hỏi “trọng lượng không vượt `3`” hay “trọng lượng đúng bằng `3`”? Nếu cần câu hỏi thứ hai, phải sửa định nghĩa và cơ sở như thế nào?

### Bài 3 — Chứng minh một chuyển tiếp mới

Vẫn là ba lô 0/1, nhưng phải chọn đúng `k` vật. Dùng trạng thái có ba thành phần đã nêu trong bài. Hãy viết hai ứng viên khi bỏ hoặc chọn vật `i`, điều kiện tồn tại của chúng và cơ sở ở `i = 0`.

### Bài 4 — Lỗi do nén bộ nhớ

Chỉ có một vật trọng lượng `3`, giá trị `5`, sức chứa `6`. Nếu cập nhật sức chứa từ nhỏ đến lớn, kết quả có thể là bao nhiêu? Nêu chính xác tại bước nào giá trị của hàng hiện tại bị sử dụng thay cho hàng trước.

### Bài 5 — Có cần nhớ toàn bộ đường đi?

Một bài toán đường đi cho phép lặp đỉnh, chi phí mỗi cạnh cố định, không có ưu đãi hoặc tài nguyên khác. Một bài toán khác buộc đi qua mỗi đỉnh nhiều nhất một lần.

Hãy giải thích vì sao trong bài toán thứ hai, hai lịch sử cùng đến đỉnh `v` có thể không có cùng cách tiếp tục. Nêu một dạng thông tin cần xem xét bổ sung, chưa cần thiết kế thuật toán hiệu quả cho mọi kích thước.

## 11. Gợi ý tự đối chiếu

**Bài 1.** Đến `v` khi đã dùng mã tốn `6`; khi chưa dùng mã tốn `12`. Tổng tương ứng là `6 + 80 = 86` và `12 + 40 = 52`. Đáp án là `52`. Quyền dùng mã là một tài nguyên ảnh hưởng tương lai, nên hai lịch sử phải được phân biệt.

**Bài 2.** Kết quả `7` trả lời phiên bản trọng lượng không vượt `3`. Phiên bản đúng bằng `3` không có nghiệm. Với trạng thái đúng bằng, khởi tạo giá trị `0` chỉ cho trọng lượng `0`; mọi trọng lượng dương ở hàng chưa có vật phải được đánh dấu không thể đạt. Chỉ chuyển từ trạng thái có nghiệm.

**Bài 3.** Với trạng thái `F(i, c, k)` dùng giới hạn trọng lượng không vượt `c`:

```text
Bỏ i:    F(i - 1, c, k)
Chọn i:  F(i - 1, c - wᵢ, k - 1) + vᵢ
```

Ứng viên chọn chỉ có khi `wᵢ ≤ c`, `k ≥ 1` và trạng thái con có nghiệm. Ứng viên bỏ cũng phải có nghiệm mới được dùng. Cơ sở: `F(0, c, 0) = 0` với mọi `c ≥ 0`; `F(0, c, k)` không thể đạt khi `k > 0`. Nếu không có ứng viên hợp lệ thì trạng thái hiện tại không thể đạt.

**Bài 4.** Ở sức chứa `3`, cập nhật giá trị thành `5`. Khi đến sức chứa `6`, chương trình dùng giá trị vừa cập nhật ở sức chứa `3`, rồi cộng thêm `5`, thu được `10`. Nó đã chọn hai bản sao của cùng một vật; đáp án đúng là `5`.

**Bài 5.** Hai lịch sử đến cùng `v` có thể đã đi qua các tập đỉnh khác nhau. Một cạnh tiếp theo tới `u` có thể hợp lệ với lịch sử chưa dùng `u` nhưng bị cấm với lịch sử đã dùng `u`. Một trạng thái tổng quát có thể cần ghi tập đỉnh đã thăm cùng điểm cuối, thường biểu diễn bằng mặt nạ bit khi số đỉnh nhỏ. Việc thêm tập đỉnh làm số trạng thái tăng theo hàm mũ; cần kiểm tra giới hạn trước khi chọn mô hình này.

## 12. Danh sách tự kiểm tra khi viết chứng minh

Trước khi nộp một lời giải quy hoạch động hoặc một lời giải trên đồ thị trạng thái, hãy kiểm tra:

1. Mỗi thành phần trạng thái đã có ý nghĩa và miền giá trị rõ ràng chưa?
2. Các lịch sử bị gộp có thật sự cho phép cùng cách tiếp tục, hoặc có một chứng minh trội hợp lệ không?
3. Phép thay phần nghiệm bằng lời giải tối ưu của bài toán con có giữ mọi điều kiện biên không?
4. Mỗi chuyển tiếp có tạo nghiệm hợp lệ và mọi nghiệm có được bao phủ không?
5. Cơ sở có phân biệt giá trị `0` với không có nghiệm không?
6. Thứ tự tính có bảo đảm dùng đúng các trạng thái đã có giá trị cần thiết không?
7. Việc nén bộ nhớ có giữ đúng giai đoạn xử lý của các dữ liệu được đọc không?
8. Số trạng thái, số chuyển tiếp, bộ nhớ và kiểu số có phù hợp giới hạn không?

Một trạng thái tốt là một lời mô tả ngắn nhưng đầy đủ về bài toán còn phải giải. Khi chứng minh được điều đó, công thức chuyển có cơ sở rõ ràng và những phản ví dụ cần kiểm thử cũng trở nên dễ xác định hơn.