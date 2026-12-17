# Mô hình hóa trạng thái, lượt đi và điều kiện thắng thua

## Mục tiêu bài học

Trong lập trình thi đấu, một đề có hai người lần lượt lấy sỏi, di chuyển quân hoặc chọn số chưa chắc cần một công thức trò chơi đặc biệt. Công việc đầu tiên là chuyển luật chơi thành một mô hình đủ chính xác để trả lời ba câu hỏi:

1. Những thông tin nào quyết định các lựa chọn còn lại?
2. Từ một trạng thái, người đang chơi được phép chuyển sang đâu?
3. Khi nào ván chơi kết thúc, và kết quả được tính cho ai?

Sau bài này, bạn có thể xây dựng đồ thị trạng thái, phân biệt thế thắng với thế thua dưới giả định hai bên chơi tối ưu, chọn cách duyệt phù hợp với ràng buộc và tự tạo ca kiểm thử cho mô hình. Bài học tập trung vào nền tảng mô hình hóa, chưa cần dùng số Grundy hay công thức Nim.

## 1. Chốt loại trò chơi trước khi viết truy hồi

Mô hình cơ bản của bài học có các giả định sau:

- Có đúng hai người, ký hiệu A và B.
- Luật chơi xác định, không có xúc xắc hoặc lựa chọn ngẫu nhiên.
- Mọi thông tin cần thiết đều được cả hai người biết.
- Mỗi lượt chỉ một người hành động; thông thường hai người luân phiên.
- Kết quả là thắng, thua hoặc hòa. Trong phần thế thắng/thế thua không hòa, một người thắng thì người kia thua.
- Cả hai người đều chơi tối ưu theo mục tiêu được nêu trong đề.

“Chơi tối ưu” nghĩa là mỗi người chọn hành động tốt nhất trước mọi cách đáp trả của đối thủ. Không được giả định đối thủ sẽ mắc lỗi, chọn ngẫu nhiên hoặc cùng hợp tác để đi tới kết quả mong muốn của mình.

Nếu đề có điểm số, lượt phụ, người chơi có bộ nước đi khác nhau hoặc điều kiện hòa, hãy ghi rõ những khác biệt ấy. Chúng có thể thay đổi trạng thái, công thức chuyển hoặc cách xác định kết quả.

## 2. Trạng thái phải chứa đủ thông tin cho tương lai

### 2.1. Tiêu chuẩn “đủ”

Một trạng thái là tập thông tin dùng để mô tả tình hình hiện tại. Nếu biết trạng thái và luật chơi, ta phải xác định được:

- Ai được hành động tiếp theo.
- Tất cả hành động hợp lệ ở thời điểm đó.
- Trạng thái sau mỗi hành động.
- Trạng thái đã kết thúc hay chưa, và kết quả nếu đã kết thúc.

Hai lịch sử có thể gộp thành cùng một trạng thái khi phần chơi tiếp theo của chúng tương đương: cùng lựa chọn hợp lệ, cùng tác động của từng lựa chọn và cùng cách tính kết quả. Đây là cơ sở để dùng ghi nhớ hoặc quy hoạch động thay vì duyệt lại mọi chuỗi nước đi.

Không cần lưu toàn bộ lịch sử chỉ vì ván chơi đã đi qua nhiều lượt. Nhưng nếu luật phụ thuộc lịch sử, phải giữ phần lịch sử có ảnh hưởng tới tương lai.

### 2.2. Một đống sỏi

Có `n` viên sỏi. Mỗi lượt lấy `1`, `3` hoặc `4` viên, không được lấy quá số còn lại. Người không có nước đi hợp lệ thua.

Với luật giống nhau cho cả hai bên, có thể chọn trạng thái là:

```text
s = số sỏi còn lại
```

Không cần lưu số sỏi đã lấy hay số lượt đã qua. Từ `s = 6`, các khả năng tiếp theo luôn là `5`, `3`, `2`, bất kể đã đến `6` bằng cách nào.

### 2.3. Khi phải bổ sung thông tin

| Luật bổ sung | Thông tin có thể phải thêm vào trạng thái | Vì sao số sỏi đơn thuần chưa đủ? |
|---|---|---|
| A được lấy 1 hoặc 3; B chỉ được lấy 1 hoặc 2 | Người tới lượt `p` | Cùng số sỏi nhưng tập nước đi khác nhau |
| Mỗi người được bỏ lượt nhiều nhất một lần | Quyền bỏ lượt còn lại của từng người | Quyền đã dùng không thể dùng lại |
| Không được lấy bằng số viên của lượt trước | Số viên đã lấy ở lượt trước | Lịch sử gần nhất làm thay đổi nước đi hợp lệ |
| Ai đạt ít nhất `K` điểm trước sẽ thắng | Điểm của các bên hoặc thông tin tương đương đủ dùng | Cùng bàn chơi có thể có điều kiện kết thúc khác nhau |
| Một trạng thái xuất hiện đủ số lần quy định thì hòa | Thông tin lặp lại theo đúng luật | Chỉ nhìn vị trí hiện tại không biết đã tới ngưỡng hòa chưa |

Với quy tắc lặp lại, đôi khi cần thông tin về nhiều vị trí đã gặp, không chỉ số lần xuất hiện của vị trí hiện tại. Hãy xuất phát từ luật cụ thể thay vì mặc định thêm một biến đếm là đủ.

### 2.4. Giảm trạng thái bằng đối xứng

Giả sử có hai đống sỏi, mỗi lượt chọn một đống để lấy, và mọi luật đối xử với hai đống như nhau. Khi đó `(2, 5)` và `(5, 2)` mô tả hai tình huống tương đương. Có thể lưu dạng chuẩn:

```text
(min(a, b), max(a, b))
```

Chỉ chuẩn hóa sau khi chứng minh việc đổi chỗ không ảnh hưởng luật hay kết quả. Nếu đống trái có giới hạn lấy khác đống phải, việc sắp xếp hai kích thước sẽ làm mất thông tin quan trọng.

## 3. Lượt đi và góc nhìn của giá trị

### 3.1. Giá trị theo người đang tới lượt

Một quy ước rất tiện là:

```text
win[s] = true  nếu người đang tới lượt ở s có chiến lược buộc thắng
win[s] = false nếu người đang tới lượt ở s sẽ thua khi đối thủ chơi tối ưu
```

Định nghĩa này chưa áp dụng cho trạng thái hòa. Trong phần quy hoạch động dưới đây, ván chơi luôn kết thúc và không có hòa.

“Người đang tới lượt” không cố định là A. Khi A chuyển từ `s` sang `t`, nếu lượt chuyển cho B thì `win[t]` được đọc theo góc nhìn của B. Bởi vậy, trạng thái tốt cho người tiếp theo là trạng thái xấu cho người vừa đi.

Đây là nguồn gốc của phép đảo thắng/thua trong truy hồi, không phải một mẹo để ghi nhớ máy móc.

### 3.2. Khi nào có thể bỏ biến người chơi?

Trong trò lấy sỏi có cùng luật cho hai bên, ta chỉ quan tâm khả năng thắng của người sắp đi. Do hai bên có vai trò đối xứng, không cần biết người đó tên A hay B.

Nếu luật khác nhau theo người chơi, trạng thái phải phân biệt ít nhất:

```text
(số sỏi, người tới lượt)
```

Vẫn có thể dùng giá trị theo người tới lượt, nhưng các trạng thái của A và B không còn tự động giống nhau.

### 3.3. Khi không nên tự động đảo dấu

Nếu một hành động cho người chơi đi thêm lượt nữa, người tới lượt sau hành động có thể vẫn là người vừa đi. Khi ấy công thức “chuyển sang thế thua của đối thủ” không được áp dụng nguyên xi cho mọi cạnh.

Một lựa chọn dễ kiểm soát hơn là lưu kết quả theo một người cố định, chẳng hạn A:

- Tới lượt A: A chọn kết quả có lợi nhất cho A.
- Tới lượt B: B chọn kết quả bất lợi nhất cho A.

Với điểm số cuối ván, có thể dùng giá trị chênh lệch điểm và truy hồi cực đại/cực tiểu tương ứng. Không nên ép bài tối ưu điểm vào một biến boolean nếu đề thực sự hỏi số điểm hoặc biên độ thắng.

## 4. Nước đi hợp lệ là cạnh của đồ thị

Mỗi trạng thái là một đỉnh. Mỗi hành động hợp lệ là một cạnh có hướng từ trạng thái hiện tại tới trạng thái sau hành động.

Với trò lấy `1`, `3`, `4` viên:

\[
\operatorname{Next}(s) = \{s-d \mid d \in \{1,3,4\},\ d \le s\}.
\]

Chẳng hạn:

```text
6 --lấy 1--> 5
6 --lấy 3--> 3
6 --lấy 4--> 2
```

Khi sinh cạnh, cần kiểm tra cả hai phần:

1. Hành động có hợp lệ trong trạng thái hiện tại không?
2. Toàn bộ thông tin của trạng thái mới đã được cập nhật đúng chưa?

Nếu có quyền dùng một thao tác đặc biệt, cập nhật bàn chơi nhưng quên đánh dấu quyền đã dùng sẽ tạo thêm các đường đi không tồn tại trong luật thật.

### Hành động và trạng thái kế tiếp không phải lúc nào cũng một-một

Hai hành động khác nhau có thể tạo ra cùng một trạng thái kế tiếp. Nếu chỉ cần biết có thể thắng hay không, thường chỉ cần xét trạng thái đó một lần. Nếu phải đếm số hành động thắng hoặc in hành động cụ thể, cần giữ ý nghĩa của hành động, không chỉ đỉnh đích.

## 5. Điều kiện kết thúc phải được đọc theo đúng luật

### 5.1. Luật thông thường: không đi được thì thua

Trong ví dụ lấy sỏi:

```text
s = 0: không có nước đi; người tới lượt thua.
```

Do đó `win[0] = false`. Nếu một người lấy hết sỏi, đối thủ nhận trạng thái `0` và thua. Đây là cách diễn đạt tương đương với “người lấy viên cuối thắng” trong chính trò chơi này.

Không nên thay thế tùy tiện hai cách nói ấy ở trò khác. Một vị trí có thể không còn nước đi dù vẫn còn vật trên bàn.

### 5.2. Chỉ đổi một câu, đáp án có thể đảo ngược

Nếu đề quy định “người lấy viên cuối cùng thua”, với `n = 1` và chỉ được lấy `1` viên:

- Theo luật lấy cuối thắng: người đi trước thắng.
- Theo luật lấy cuối thua: người đi trước buộc phải lấy và thua.

Vì vậy, không thể giữ nguyên điều kiện biên và chỉ đổi tên người thắng trong phần in kết quả. Phải mô hình hóa đúng thời điểm ván kết thúc. Với luật lấy cuối thua, hành động lấy hết tạo kết quả thua ngay cho người thực hiện; không được mặc định mọi trạng thái rỗng đều mang ý nghĩa như luật thông thường.

### 5.3. Một số câu cần làm rõ trên giấy

- Người không có nước đi thua, thắng hay hòa?
- Ván kết thúc ngay sau khi một điều kiện xuất hiện hay chờ hết lượt?
- Có bắt buộc thực hiện một nước đi khi còn nước hợp lệ không?
- Có được bỏ lượt không? Bỏ lượt có giới hạn không?
- Nếu có thể chơi mãi, đề tính hòa hay có một luật kết thúc khác?
- Người đi trước được chỉ định hay được chọn?

Một mô hình sai điều kiện kết thúc vẫn có thể chạy rất nhanh và cho kết quả đúng trên nhiều mẫu nhỏ. Tối ưu thời gian không sửa được sai luật.

## 6. Suy ra thế thắng và thế thua

Xét trò chơi luân phiên, kết thúc hữu hạn, không hòa, không có nước đi nào gây thắng/thua tức thì ngoài điều kiện kết thúc đã mô hình hóa, và người không có nước đi thì thua.

Gọi `W` là thế thắng, `L` là thế thua, đều tính cho người đang tới lượt.

### 6.1. Thế thắng: tồn tại một cách đẩy đối thủ vào thế thua

Nếu có một nước đi từ `s` tới trạng thái `L`, người chơi hiện tại chọn nước đó. Đối thủ sau đó không thể tránh thua nếu người hiện tại tiếp tục chơi tối ưu.

\[
W(s) \iff \exists t \in \operatorname{Next}(s): L(t).
\]

Người chơi chỉ cần **một** nước đi thắng, không cần mọi nước đi đều thắng.

### 6.2. Thế thua: mọi nước đi đều cho đối thủ thế thắng

Nếu tất cả trạng thái có thể chuyển tới đều là `W`, người chơi không thể tránh việc trao lợi thế buộc thắng cho đối thủ:

\[
L(s) \iff \forall t \in \operatorname{Next}(s): W(t).
\]

Trạng thái không có nước đi là `L`, đúng với luật đã chọn.

Trong dạng boolean, khi mọi trạng thái con đã được tính và không có hòa:

```text
win[s] = OR của (!win[t]) với mọi t thuộc Next(s)
```

### 6.3. Vì sao chỉ tìm đường tới đích là sai?

Xét trò lấy `1`, `3`, `4` viên ở `s = 2`:

```text
A lấy 1: còn 1.
B lấy 1: còn 0, B thắng.
```

Có đường đi từ `2` tới `0`, nhưng A vẫn thua. Khả năng tới một đích chỉ là bài toán tồn tại đường đi. Khả năng buộc thắng phải xét các lựa chọn xen kẽ và sự chống đối của người còn lại.

## 7. Ví dụ hoàn chỉnh: lấy 1, 3 hoặc 4 viên

### 7.1. Đề bài

Có `n` viên sỏi, `0 <= n <= 10^6`. A đi trước. Mỗi lượt lấy đúng `1`, `3` hoặc `4` viên, không được lấy quá số còn lại. Không được bỏ lượt. Người không có nước đi hợp lệ thua. Hai người chơi tối ưu.

Hãy in:

- `FIRST` nếu A có thể buộc thắng, ngược lại in `SECOND`.
- Nếu A thắng, in thêm một số viên có thể lấy ở lượt đầu để giữ chiến lược thắng.

Đây là quy ước vào/ra của ví dụ học tập. Khi nộp bài thật, phải dùng đúng định dạng mà đề yêu cầu.

### 7.2. Trạng thái và thứ tự tính

Chọn `win[s]` theo người tới lượt. Mỗi nước đi làm số sỏi giảm nghiêm ngặt:

\[
s-d < s.
\]

Do đó có thể tính lần lượt từ `0` tới `n`, không cần đệ quy. Khi xử lý `s`, các giá trị `win[s-1]`, `win[s-3]`, `win[s-4]` hợp lệ đều đã biết.

| `s` | Các trạng thái có thể tới | Kết quả | Một nước thắng nếu có |
|---:|---|:---:|---:|
| 0 | Không có | L | Không có |
| 1 | 0 | W | Lấy 1 |
| 2 | 1 | L | Không có |
| 3 | 2, 0 | W | Lấy 1 hoặc 3 |
| 4 | 3, 1, 0 | W | Lấy 4 |
| 5 | 4, 2, 1 | W | Lấy 3 |
| 6 | 5, 3, 2 | W | Lấy 4 |
| 7 | 6, 4, 3 | L | Không có |
| 8 | 7, 5, 4 | W | Lấy 1 |

Với `n = 6`, lấy `4` để lại `2` là nước thắng. Với `n = 7`, mọi lựa chọn đều đưa đối thủ tới thế thắng; không có nước đầu nào buộc thắng.

### 7.3. Cài đặt C++17

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    const vector<int> moves = {1, 3, 4};
    vector<unsigned char> win(n + 1, 0);
    vector<int> choice(n + 1, -1);

    // win[0] = false: khong con nuoc di thi thua.
    for (int s = 1; s <= n; ++s) {
        for (int d : moves) {
            if (d > s) continue;
            if (!win[s - d]) {
                win[s] = 1;
                choice[s] = d;
                break;
            }
        }
    }

    if (win[n]) {
        cout << "FIRST\n";
        cout << choice[n] << '\n';
    } else {
        cout << "SECOND\n";
    }
    return 0;
}
```

`choice[s]` lưu một hành động đưa đối thủ tới thế thua. Giá trị `-1` nghĩa là chưa có hành động thắng. Không được đọc nó như một nước đi hợp lệ ở trạng thái thua.

Ví dụ:

```text
Input
6

Output
FIRST
4
```

Với đầu vào `7`, chương trình chỉ in `SECOND`.

### 7.4. Lập luận đúng đắn

Chứng minh bằng quy nạp theo số sỏi:

- Cơ sở: ở `0`, người chơi không có nước đi nên thua. Chương trình đặt `win[0] = false` đúng.
- Giả sử các giá trị nhỏ hơn `s` đã đúng.
- Nếu chương trình đặt `win[s] = true`, tồn tại `d` hợp lệ sao cho `win[s-d] = false`. Người hiện tại lấy `d`, chuyển lượt cho đối thủ ở thế thua, nên buộc thắng được.
- Nếu chương trình giữ `win[s] = false`, mọi `d` hợp lệ đều đưa tới một trạng thái thắng của đối thủ. Người hiện tại không thể buộc thắng và sẽ thua khi đối thủ chơi tối ưu.

Vì mỗi lượt lấy ít nhất một viên, ván chơi kết thúc. Không có trường hợp hòa bị bỏ sót trong lập luận.

### 7.5. Thời gian và bộ nhớ

Với `k` lựa chọn lấy sỏi và số sỏi tối đa `n`:

- Thời gian: `O(nk)`.
- Bộ nhớ: `O(n)` cho bảng kết quả và hành động.

Ở ví dụ này `k = 3`, nên thời gian là `O(n)`. Với `n = 10^6`, hai mảng có kích thước cỡ vài MB trên môi trường thi đấu thông dụng. Nếu chỉ hỏi thắng/thua, có thể bỏ mảng `choice`.

Nếu `n` lên tới `10^18`, không thể cấp phát bảng theo `n`. Khi đó cần tìm thêm cấu trúc của luật, chẳng hạn một chu kỳ đã được chứng minh, hoặc một biểu diễn trạng thái khác. Không được suy công thức từ vài dòng đầu của bảng rồi mặc định nó đúng với mọi `n`.

## 8. Kiểm tra tính hữu hạn: khi nào quy hoạch động an toàn?

### 8.1. Tìm một đại lượng giảm nghiêm ngặt

Để dùng truy hồi không vòng, hãy tìm một hàm hạng `r(s)` nhận giá trị nguyên không âm, sao cho với mọi nước đi `s -> t`:

\[
r(t) < r(s).
\]

Ví dụ:

- Mỗi lượt lấy ít nhất một viên: dùng tổng số sỏi.
- Mỗi lượt xóa ít nhất một phần tử: dùng số phần tử còn lại.
- Quân chỉ được đi sang ô có chỉ số lớn hơn trong một dãy hữu hạn: dùng khoảng cách còn lại tới cuối dãy.

Khi có hàm hạng như vậy, đồ thị trạng thái không có chu trình. Có thể dùng thứ tự tô-pô hoặc ghi nhớ đệ quy. Tuy vậy, một đường đi quá dài vẫn có thể làm đệ quy tràn ngăn xếp; tính lặp là lựa chọn an toàn hơn khi có thứ tự tự nhiên như số sỏi.

### 8.2. Đồ thị có chu trình không thể xử lý bằng boolean chưa tính

Giả sử hai trạng thái chỉ có các cạnh:

```text
x -> y
y -> x
```

Không ai hết nước đi. Nếu luật tính việc chơi vô hạn là hòa, cả hai trạng thái có kết quả hòa, không phải thắng hay thua.

Một DFS đặt giá trị mặc định `false` cho đỉnh chưa xử lý sẽ nhầm “chưa biết” thành “thua”. Ghi nhớ thông thường không giải quyết được vòng phụ thuộc này. Cần phân biệt ít nhất “chưa tính”, “đang tính” và “đã tính”; phát hiện vòng chỉ cho biết không được dùng quy hoạch động DAG trực tiếp, chứ chưa đủ kết luận ai thắng.

Chu trình cũng không tự động đồng nghĩa với hòa. Nếu bổ sung một cạnh `x -> z`, trong đó `z` không còn nước đi, thì `z` là L, `x` là W và `y` là L. Người ở `x` có thể chọn kết thúc thay vì đi vòng.

### 8.3. Hướng xử lý khi đề cho phép hòa

Trên đồ thị trạng thái hữu hạn, luật không có nước đi thì thua và chơi vô hạn thì hòa, có thể phân loại ngược:

1. Đánh dấu các đỉnh không có nước đi là L.
2. Một đỉnh có cạnh tới L được xác định là W.
3. Một đỉnh mà toàn bộ nước đi đã được xác định dẫn tới W được xác định là L.
4. Lặp việc lan truyền cho tới khi không còn kết luận mới.
5. Các đỉnh còn lại là hòa theo những giả định vừa nêu.

Có thể cài đặt bằng hàng đợi, cạnh ngược và bộ đếm nước đi còn chưa bị xác định là dẫn tới W, với chi phí `O(V + E)`. Nhưng trước khi chọn thuật toán, vẫn phải bảo đảm đồ thị được xây dựng từ trạng thái đủ thông tin. Nếu đề quy định hòa do lặp lại theo một ngưỡng riêng, cần mô hình hóa đúng quy tắc đó thay vì áp dụng máy móc kết luận về chơi vô hạn.

## 9. Dự toán kích thước mô hình từ ràng buộc

Một trạng thái viết rất ngắn không đồng nghĩa số trạng thái nhỏ.

| Mô hình | Số trạng thái tối đa theo biểu diễn trực tiếp |
|---|---:|
| Một đống có `0..N` viên | `N + 1` |
| Hai đống, mỗi đống có `0..N` viên | `(N + 1)^2` |
| `m` đồ vật, mỗi đồ vật còn hoặc đã bị lấy | `2^m` |
| Một trạng thái cơ sở và hai người có luật khác nhau | Có thể gấp 2 lần số trạng thái cơ sở |
| Trạng thái cơ sở kèm `k` quyền bật/tắt độc lập | Có thể gấp `2^k` lần |

Sau khi ước lượng số trạng thái `V`, tiếp tục ước lượng số hành động mỗi trạng thái để suy ra số cạnh `E`. Một DP xét mỗi trạng thái một lần thường vẫn cần thời gian theo tổng số chuyển trạng thái, không chỉ theo `V`.

Nếu số trạng thái có thể tới nhỏ hơn nhiều so với toàn bộ tích các miền giá trị, bảng băm và ghi nhớ có thể tiết kiệm việc tính. Tuy nhiên, chúng không tự loại bỏ nguy cơ bùng nổ trạng thái ở trường hợp xấu nhất.

## 10. Tự tạo kiểm thử và đọc lỗi từ hệ thống chấm

### 10.1. Bộ kiểm thử cho trò lấy 1, 3, 4

| Đầu vào `n` | Kết quả | Điều cần kiểm tra |
|---:|---|---|
| 0 | SECOND | Điều kiện biên, không sinh nước đi âm |
| 1 | FIRST, lấy 1 | Thắng bằng một lượt |
| 2 | SECOND | Có đường tới 0 không đồng nghĩa buộc thắng |
| 3 | FIRST, lấy 1 hoặc 3 | Có thể có nhiều nước thắng |
| 4 | FIRST, lấy 4 | Nước đi bằng đúng số còn lại |
| 6 | FIRST, lấy 4 | Không phải cứ chọn số nhỏ nhất hoặc lớn nhất là đúng với mọi trạng thái |
| 7 | SECOND | Mọi nước đi đều cho đối thủ thế thắng |
| 8 | FIRST, lấy 1 | Dùng đúng kết quả của trạng thái 7 |
| `10^6` | Kiểm tra thời gian, bộ nhớ và tính hợp lệ của nước in ra | Ràng buộc lớn nhất |

Ở `n = 3`, cả lấy `1` lẫn lấy `3` đều đúng. Nếu bộ chấm yêu cầu in một nước thắng bất kỳ, không nên tự so chuỗi đầu ra với chỉ một lựa chọn mẫu.

### 10.2. Các bất biến để tự kiểm tra

Với bảng đã tính theo luật thông thường:

- Mỗi trạng thái W phải có ít nhất một cạnh tới L.
- Mỗi trạng thái L phải không có cạnh nào tới L.
- Mỗi nước được in phải hợp lệ và đưa đối thủ tới L.
- Mọi chuyển trạng thái của trò lấy sỏi phải giảm số sỏi.

Với `n` nhỏ, có thể viết một bộ duyệt độc lập bằng đệ quy vét cạn để đối chiếu bảng lặp. Sự độc lập quan trọng hơn việc chép lại cùng một lỗi sang hai hàm.

### 10.3. Liên hệ với verdict

- **Wrong Answer:** kiểm tra góc nhìn của `win`, luật lấy cuối, người đi trước, nước đi vượt giới hạn và trường hợp hòa.
- **Runtime Error:** kiểm tra chỉ số `s-d` âm và độ sâu đệ quy.
- **Time Limit Exceeded:** kiểm tra số trạng thái thật, số cạnh và việc tính lặp lại cùng trạng thái.
- **Memory Limit Exceeded:** kiểm tra tích các miền giá trị, kiểu dữ liệu và thông tin thừa trong trạng thái.

Một verdict chỉ báo triệu chứng. Hãy quay lại mô hình và một ca nhỏ giải được bằng tay trước khi thay đổi thuật toán hàng loạt.

## 11. Bài tập tự kiểm tra

### Đề bài

1. Có `n` viên sỏi, mỗi lượt lấy `1` hoặc `2`, lấy viên cuối thắng. Chọn trạng thái, điều kiện biên và liệt kê W/L từ `0` đến `6`.
2. Vẫn lấy sỏi, nhưng A được lấy `1` hoặc `3`, B được lấy `1` hoặc `2`. Với `2` viên, so sánh tình huống A tới lượt và B tới lượt. Vì sao chỉ lưu số viên là chưa đủ?
3. Một quân cờ đi trên đồ thị: `a -> b`, `b -> a`, `b -> c`; `c` không có cạnh ra. Người không đi được thua. Nếu chơi vô hạn là hòa, phân loại `a`, `b`, `c`.
4. Mỗi người được bỏ lượt nhiều nhất một lần. Ngoài bàn chơi và người tới lượt, trạng thái cần lưu gì? Vì sao cạnh bỏ lượt khiến “số sỏi luôn giảm” không còn là chứng minh hữu hạn hợp lệ?

### Gợi ý và đáp án đối chiếu

1. Trạng thái là số sỏi còn lại, tính theo người tới lượt. `win[0] = false`; kết quả lần lượt là `L, W, W, L, W, W, L`. Mỗi W có thể chuyển tới một L trước nó; ở `3` và `6`, cả hai nước đều tới W.
2. Với `2` viên, A tới lượt chỉ có thể lấy `1`; B sau đó lấy viên còn lại và thắng. Do đó `(2, A)` là thế thua. Nếu B tới lượt ở `2`, B lấy hết `2` viên và thắng ngay, nên `(2, B)` là thế thắng. Chỉ lưu số viên sẽ gộp sai hai tình huống có tập nước đi và kết quả khác nhau.
3. `c` là L; `b` là W vì có thể đi tới `c`; `a` là L vì chỉ đi tới `b`. Có chu trình nhưng không có trạng thái hòa trong đồ thị này.
4. Cần lưu quyền bỏ lượt còn lại của từng người. Bỏ lượt không giảm sỏi, nên hạng chỉ bằng số sỏi chưa đủ. Nếu các nước khác đều lấy ít nhất một viên, có thể dùng tổng `số sỏi + số quyền bỏ lượt còn lại` làm hạng giảm nghiêm ngặt: lấy sỏi giảm vế thứ nhất, bỏ lượt tiêu hao một quyền và giảm vế thứ hai.

## Tóm tắt

Một mô hình trò chơi tốt bắt đầu từ luật, không bắt đầu từ công thức. Hãy xác định đủ trạng thái, biểu diễn đúng người tới lượt, sinh đủ nước đi hợp lệ và chốt điều kiện kết thúc. Với trò chơi hữu hạn luân phiên theo luật không đi được thì thua, một thế thắng có ít nhất một nước tới thế thua; một thế thua chỉ có các nước tới thế thắng. Trước khi cài đặt, chứng minh thứ tự tính không có vòng hoặc xử lý hòa một cách tường minh, rồi đối chiếu số trạng thái và số cạnh với giới hạn thời gian, bộ nhớ.
