# Ứng dụng logic vào điều kiện và đặc tả chương trình

Điều kiện trong chương trình quyết định nhánh nào được thực hiện, đầu vào nào được chấp nhận và trạng thái nào được coi là hợp lệ. Đặc tả chương trình diễn đạt những bảo đảm mà mã nguồn phải đáp ứng. Logic giúp ta viết các điều kiện ấy chính xác và kiểm tra xem chúng có thật sự thể hiện ý định ban đầu hay không.

Một biểu thức điều kiện ngắn vẫn có thể sai vì đặt ngoặc không đúng, đảo điều kiện cần và đủ, thiếu một trường hợp hoặc đánh giá một phép toán ngoài miền. Ngược lại, một đặc tả có thể quá yếu: chương trình đáp ứng đúng câu đã viết nhưng hành vi vẫn không phù hợp nhu cầu.

Bài học thuộc chương **Logic mệnh đề**, kết nối các phép phủ định, hội, tuyển, kéo theo và tương đương với điều kiện, tiền điều kiện, hậu điều kiện và bất biến. Mục tiêu là dùng logic để diễn đạt và lập luận, đồng thời hiểu những gì phải kiểm tra thêm khi chuyển công thức sang mã thực thi.

## 1. Từ trạng thái chương trình đến mệnh đề đúng/sai

Một điều kiện như:

```text
x > 0
```

phụ thuộc vào giá trị x. Trước khi cố định x, nó là một điều kiện theo biến. Khi chương trình ở một trạng thái cụ thể có x đã xác định, điều kiện cho một kết quả đúng hoặc sai, miễn là phép so sánh có nghĩa trong kiểu và miền đang xét.

Ta có thể đặt tên cho các tính chất của trạng thái:

```text
V: Dữ liệu yêu cầu hợp lệ.
C: Hệ thống còn đủ sức chứa cho yêu cầu.
O: Yêu cầu có quyền dùng ngoại lệ về sức chứa.
P: Hệ thống đang tạm dừng tiếp nhận.
```

Các ký hiệu V, C, O, P là những mệnh đề về trạng thái và yêu cầu đang xét. Khi dữ liệu hoặc trạng thái thay đổi, các mệnh đề tương ứng có thể nhận giá trị khác.

Trước khi kết hợp chúng, cần xác định ý nghĩa đủ rõ. Ví dụ, “hợp lệ” phải được định nghĩa bằng các tiêu chí cụ thể; chỉ đặt tên V không tự giải quyết việc kiểm tra dữ liệu.

## 2. Viết một chính sách bằng công thức có ngoặc rõ ràng

Giả sử chính sách tiếp nhận là:

> Chỉ tiếp nhận dữ liệu hợp lệ khi hệ thống không tạm dừng. Ngoài ra, yêu cầu phải có đủ sức chứa hoặc có quyền ngoại lệ về sức chứa. Quyền ngoại lệ không bỏ qua kiểm tra dữ liệu và không bỏ qua trạng thái tạm dừng.

Điều kiện cho phép là:

```text
Allowed = V ∧ ¬P ∧ (C ∨ O)
```

Ngoặc thể hiện phạm vi của ngoại lệ. Chỉ C và O là các lựa chọn thay thế; V và ¬P vẫn bắt buộc.

### 2.1. Một cách nhóm sai có thể mở rộng điều kiện

Nếu viết:

```text
(V ∧ ¬P ∧ C) ∨ O
```

thì O đúng đủ để toàn bộ điều kiện đúng, kể cả khi V sai hoặc P đúng. Công thức đã cho quyền ngoại lệ vượt ra ngoài sức chứa.

Một trường hợp phân biệt hai công thức:

```text
V sai, P sai, C sai, O đúng
```

- Công thức đúng theo chính sách trả sai vì dữ liệu không hợp lệ.
- Công thức nhóm sai trả đúng vì O đúng.

Một phản ví dụ cụ thể như vậy thường giúp giải thích lỗi điều kiện rõ hơn việc chỉ nói “cần thêm ngoặc”.

### 2.2. Kiểm tra các trường hợp có ý nghĩa

| V | P | C | O | Allowed |
|---|---|---|---|---|
| Đúng | Sai | Đúng | Sai | Đúng |
| Đúng | Sai | Sai | Đúng | Đúng |
| Đúng | Sai | Sai | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Sai |
| Đúng | Đúng | Đúng | Đúng | Sai |

Bảng này là một số trường hợp đại diện, không phải toàn bộ 16 phép gán của bốn biến. Muốn kiểm tra mọi phép gán bằng liệt kê phải có đủ các hàng, hoặc dùng lập luận tương đương khác.

## 3. Phủ định điều kiện để mô tả lý do từ chối

Từ:

```text
Allowed = V ∧ ¬P ∧ (C ∨ O)
```

dùng De Morgan:

```text
¬Allowed
≡ ¬V ∨ P ∨ ¬(C ∨ O)
≡ ¬V ∨ P ∨ (¬C ∧ ¬O)
```

Như vậy không được phép tiếp nhận nếu:

- Dữ liệu không hợp lệ; hoặc
- Hệ thống tạm dừng; hoặc
- Vừa thiếu sức chứa vừa không có quyền ngoại lệ.

Chỉ nói “thiếu sức chứa hoặc không có ngoại lệ” sẽ sai, vì một trong hai điều kiện C hoặc O đúng đã đủ cho nhóm cuối của chính sách.

### 3.1. Phủ định công thức không tự chọn thông báo lỗi

Nhiều lý do từ chối có thể cùng đúng. Công thức ¬Allowed xác định có bị từ chối hay không, nhưng chưa quy định:

- Trả tất cả lý do hay chỉ một lý do.
- Nếu chỉ một lý do thì ưu tiên lý do nào.
- Có được tiết lộ mọi trạng thái liên quan cho người gọi hay không.

Nếu giao diện cần một thông báo cụ thể, quy tắc chọn thông báo phải được đặc tả thêm. Một công thức đúng/sai không tự xác định toàn bộ thiết kế kết quả.

## 4. Điều kiện cần, điều kiện đủ và đặc tả hai chiều

Đặt A là “yêu cầu được tiếp nhận”, R là điều kiện chính sách đã định nghĩa.

Hai mệnh đề:

```text
A ⇒ R
R ⇒ A
```

bảo đảm những việc khác nhau.

- `A ⇒ R`: mọi yêu cầu được tiếp nhận đều thỏa chính sách.
- `R ⇒ A`: mọi yêu cầu thỏa chính sách đều được tiếp nhận trong mô hình thao tác đang xét.

Nếu chỉ viết chiều đầu, một chương trình luôn từ chối có thể không vi phạm điều kiện đó. Nó không tiếp nhận yêu cầu trái chính sách, nhưng cũng không thực hiện chức năng tiếp nhận mong muốn.

Nếu ý định là phân loại chính xác theo R, cần:

```text
A ⇔ R
```

Điều này phải được hiểu trong phạm vi đã xác định, chẳng hạn thao tác đánh giá chính sách đã hoàn tất và các dữ liệu liên quan được cung cấp. Những vấn đề như lỗi vận hành hoặc kết quả chưa hoàn tất cần được mô hình riêng nếu nằm trong phạm vi hệ thống.

Khi đọc hợp đồng, hãy phân biệt “không được trả kết quả sai” với “phải trả được mọi kết quả đúng cần thiết”. Một chiều kéo theo có thể chỉ đảm nhiệm một phần nghĩa vụ.

## 5. Tiền điều kiện và hậu điều kiện

### 5.1. Hợp đồng của một thao tác

Một mô tả thường có dạng:

```text
Nếu tiền điều kiện Pre đúng trước thao tác,
thì khi thao tác kết thúc thành công, hậu điều kiện Post đúng.
```

Ta có thể ghi bằng bộ ba Hoare:

```text
{Pre} Command {Post}
```

Pre và Post là điều kiện về trạng thái; Command là phần chương trình. Dấu ngoặc ở đây là quy ước đặc tả, không phải ký hiệu tập hợp.

Theo cách hiểu về **tính đúng đắn bộ phận**, bộ ba nói: nếu bắt đầu từ trạng thái thỏa Pre và chương trình kết thúc, trạng thái kết thúc thỏa Post. Nó chưa tự bảo đảm chương trình chắc chắn kết thúc.

Muốn có **tính đúng đắn toàn phần**, cần thêm lập luận về sự kết thúc.

### 5.2. Tiền điều kiện sai không có nghĩa hậu điều kiện chắc chắn sai

Nếu đầu vào không thỏa Pre, hợp đồng này thường không đưa ra bảo đảm cho trường hợp ấy. Chương trình có thể báo lỗi, vẫn tình cờ tính đúng hoặc có hành vi ngoài phạm vi đặc tả.

Không nên suy từ `Pre ⇒ Post` sang `¬Pre ⇒ ¬Post`. Đó là phép suy luận không hợp lệ của logic mệnh đề.

Nếu yêu cầu người dùng nhận được lỗi rõ ràng cho đầu vào không hợp lệ, phải bổ sung nhánh xử lý lỗi vào hợp đồng. Không coi “ngoài tiền điều kiện” là một cách mô tả lỗi đầy đủ.

### 5.3. Hậu điều kiện phải mô tả đủ kết quả

Với thao tác thêm phần tử x vào tập S, chỉ viết:

```text
x ∈ S'
```

là chưa đủ nếu ý định giữ mọi phần tử cũ. Một chương trình thay S bằng tập chỉ chứa x vẫn đáp ứng câu đó.

Đặc tả mạnh hơn:

```text
S' = S ∪ {x}
```

vừa bảo đảm x có mặt, vừa giữ các phần tử đã tồn tại, đồng thời không thêm phần tử khác. Dấu phẩy trên chỉ trạng thái sau; S không có dấu là trạng thái trước.

Phần dữ liệu không được thay đổi cũng cần được nêu khi nó ảnh hưởng đến hành vi mà người gọi dựa vào.

## 6. Ví dụ hợp đồng đầy đủ cho hàm giới hạn giá trị

Ta muốn đưa một số nguyên x về trong đoạn từ l đến u:

- Nếu x nhỏ hơn l, trả l.
- Nếu x lớn hơn u, trả u.
- Nếu x nằm trong đoạn, giữ x.

### 6.1. Miền và tiền điều kiện

```text
x, l, u là số nguyên
l ≤ u
```

Nếu l lớn hơn u, “đoạn từ l đến u” không đáp ứng mô hình đang dùng. Có thể thiết kế giao diện trả lỗi trong trường hợp đó, nhưng phải mô tả riêng.

### 6.2. Hậu điều kiện theo các trường hợp

Gọi r là kết quả:

```text
(x < l ∧ r = l)
∨ (l ≤ x ≤ u ∧ r = x)
∨ (x > u ∧ r = u)
```

Ba trường hợp bao phủ mọi số nguyên x khi `l ≤ u`. Chúng cũng xác định duy nhất r cho mỗi đầu vào hợp lệ.

Hậu điều kiện yếu hơn:

```text
l ≤ r ≤ u
```

là đúng với kết quả mong muốn nhưng chưa đủ mô tả hàm: chương trình luôn trả l cũng thỏa nó. Muốn giữ nguyên x khi x đã trong đoạn, phải có điều kiện cụ thể tương ứng.

### 6.3. Mã giả và lập luận theo nhánh

```text
function clamp(x, l, u):
    require l <= u

    if x < l:
        return l
    else if x > u:
        return u
    else:
        return x
```

Ở nhánh cuối, ta biết cả `¬(x < l)` và `¬(x > u)`. Với thứ tự số nguyên, suy ra `l ≤ x ≤ u`, nên trả x đáp ứng trường hợp giữa của hậu điều kiện.

Ở nhánh đầu, tiền điều kiện `l ≤ u` bảo đảm r bằng l nằm trong đoạn. Nhánh thứ hai tương tự với u. Đây là cách kết hợp giả thiết chung với điều kiện của nhánh để chứng minh kết quả.

## 7. Logic của các nhánh chương trình

Với cấu trúc:

```text
if B:
    C₁
else:
    C₂
```

nếu điều kiện trước chung là P, ta phân tích:

```text
Nhánh đúng: P ∧ B
Nhánh sai: P ∧ ¬B
```

Để cả cấu trúc bảo đảm Q khi kết thúc, cần chứng minh mỗi nhánh đạt Q dưới giả thiết tương ứng.

### 7.1. Nhánh sau còn thừa hưởng các lần kiểm tra trước

Trong chuỗi:

```text
if B₁:
    ...
else if B₂:
    ...
else:
    ...
```

điều kiện vào nhánh thứ hai là `¬B₁ ∧ B₂`, không chỉ B₂. Nhánh cuối có `¬B₁ ∧ ¬B₂`.

Điều này giải thích vì sao cùng một kiểm tra có thể dư trong một nhánh nhưng cần ở nơi khác. Khi rút gọn, phải giữ ngữ cảnh giả thiết của nhánh.

### 7.2. Nhiều lệnh if độc lập có thể cho nhiều hành động

```text
if B₁:
    action1()
if B₂:
    action2()
```

không giống chuỗi `if ... else if ...`. Nếu B₁ và B₂ cùng đúng và không có thay đổi làm khác cách đánh giá, cả hai hành động có thể chạy. Với `else if`, chỉ nhánh được chọn theo thứ tự mới chạy.

Logic giúp kiểm tra các điều kiện có loại trừ nhau không; cấu trúc điều khiển còn quyết định hành động nào được thực thi.

## 8. Điều kiện xác định và đánh giá ngắn mạch

### 8.1. Kiểm tra miền trước khi truy cập

Với dãy a có độ dài n, đánh số từ 0, `a[i]` chỉ có nghĩa nếu i nguyên và `0 ≤ i < n`.

Mã giả rõ ràng có thể tách kiểm tra:

```text
function matches(a, i, target):
    require a is a finite sequence
    require i is an integer

    n = length(a)
    if i < 0 or i >= n:
        return false
    return a[i] == target
```

Sau nhánh trả về sớm, phần còn lại có giả thiết chỉ số hợp lệ. Nhờ vậy phép truy cập được xác định.

### 8.2. Phép hội toán học và cách thực thi biểu thức

Một ngôn ngữ có thể cung cấp toán tử đánh giá ngắn mạch: ở phép “và”, khi vế trái sai thì không đánh giá vế phải. Khi có quy tắc đó, một kiểm tra miền đặt trước có thể bảo vệ phép tính ở phía sau.

Ví dụ mã giả, với quy ước đánh giá từ trái sang phải và ngắn mạch:

```text
array_is_present
and 0 <= i
and i < length(array)
and array[i] == target
```

Nếu array không tồn tại, các phần cần truy cập nó không được thực thi. Phải đọc đúng quy tắc của ngôn ngữ và toán tử; không thể tự áp dụng cho mọi cách viết có hình thức giống phép hội.

Trong logic mệnh đề thuần túy, mọi mệnh đề thành phần phải có giá trị chân lý được xác định. Logic không tự đánh giá một phép truy cập ngoài miền rồi biến lỗi ấy thành sai. Khi dùng điều kiện bảo vệ trong mã, ta còn đang dựa vào ngữ nghĩa thực thi của ngôn ngữ.

### 8.3. Tác dụng phụ có thể làm phép đổi thứ tự không còn phù hợp

Về logic, `p ∧ q` tương đương `q ∧ p`. Nhưng nếu p và q trong mã là các lời gọi có thay đổi trạng thái, phát sinh lỗi hoặc phụ thuộc vào trạng thái bị thay đổi, đổi thứ tự có thể đổi hành vi.

Ví dụ, một kiểm tra vừa lấy phần tử ra khỏi hàng đợi không phải một tính chất thuần túy được đánh giá mà không thay đổi gì. Hai lần gọi cũng chưa chắc trả cùng kết quả.

Khi áp dụng phép biến đổi logic để sửa mã, cần kiểm tra:

- Các biểu thức có cùng nói về một trạng thái không?
- Việc đánh giá có thay đổi dữ liệu không?
- Có phần nào chỉ được phép đánh giá sau kiểm tra bảo vệ không?

Tương đương giá trị chân lý là cơ sở tốt cho các điều kiện thuần túy, nhưng chưa bao quát mọi khía cạnh của việc thực thi biểu thức.

## 9. Bất biến vòng lặp: kết hợp điều kiện qua nhiều bước

Xét thuật toán tính tổng một dãy số nguyên. Ta dùng số nguyên toán học trong mô hình; a không bị sửa trong quá trình tính.

```text
function sum(a):
    n = length(a)
    s = 0
    i = 0

    while i < n:
        s = s + a[i]
        i = i + 1

    return s
```

### 9.1. Chọn bất biến

Ở đầu mỗi lượt kiểm tra vòng lặp, đặt:

```text
I:
    0 ≤ i ≤ n
    và s bằng tổng các phần tử của a trong đoạn [0, i)
```

Đoạn `[0, i)` lấy các chỉ số từ 0 đến i − 1, không lấy i. Tổng của đoạn rỗng được quy ước bằng 0.

Bất biến không chỉ nói i hợp lệ với vai trò biến đếm; nó còn nói chính xác s đại diện cho phần dữ liệu nào đã xử lý.

### 9.2. Khởi tạo

Ban đầu i bằng 0, nên đoạn đã xử lý rỗng. s bằng 0 đúng bằng tổng đoạn đó. Vì n là độ dài không âm, `0 ≤ i ≤ n` cũng đúng.

Do đó bất biến đúng trước lượt đầu.

### 9.3. Bảo toàn

Giả sử I đúng và điều kiện lặp `i < n` đúng. Ta có `0 ≤ i < n`, nên `a[i]` là truy cập hợp lệ.

Sau khi cộng `a[i]`, s mới bằng tổng đoạn `[0, i + 1)`. Sau khi tăng i lên một, cách mô tả bất biến lại đúng với i mới. Đồng thời `i + 1 ≤ n`.

Như vậy thân vòng lặp giữ bất biến cho lượt tiếp theo.

### 9.4. Kết thúc và hậu điều kiện

Khi thoát vòng lặp, ta có I và `¬(i < n)`, tức i không nhỏ hơn n. Kết hợp với `i ≤ n` từ I, suy ra `i = n`.

Do đó s bằng tổng toàn bộ đoạn `[0, n)`, đúng với kết quả mong muốn.

Lập luận này bao gồm dãy rỗng: khi n bằng 0, vòng lặp không chạy và trả 0, phù hợp quy ước tổng rỗng.

### 9.5. Chứng minh vòng lặp kết thúc

Đại lượng `n − i` là số nguyên không âm ở đầu mỗi lượt. Nếu còn vào thân vòng lặp, nó dương và giảm đúng một sau bước tăng i. Nó không thể giảm mãi trong các số nguyên không âm, nên vòng lặp kết thúc theo mô hình này.

Đây là phần bổ sung cho lập luận về tính đúng đắn bộ phận. Khi cài đặt bằng kiểu số nguyên hữu hạn, còn cần bảo đảm các phép cộng và chỉ số đáp ứng giả thiết biểu diễn của mô hình, hoặc mô tả rõ chính sách khi vượt giới hạn.

## 10. Đọc độ mạnh của hợp đồng

### 10.1. Giả thiết mạnh hơn thu hẹp lớp đầu vào

Nếu một chương trình được chứng minh đúng khi Pre đúng, thì nó cũng được bảo đảm trên một điều kiện PreStrong kéo theo Pre:

```text
PreStrong ⇒ Pre
```

Vì mọi đầu vào thỏa PreStrong đều nằm trong lớp đã được chứng minh.

Nhưng không thể tùy tiện làm tiền điều kiện yếu hơn rồi giữ nguyên bảo đảm. Lớp mới có thêm đầu vào cần được phân tích.

### 10.2. Kết luận yếu hơn dễ được bảo đảm hơn

Nếu chương trình bảo đảm Post và `Post ⇒ PostWeak`, ta có thể kết luận nó cũng bảo đảm PostWeak.

Ví dụ, hàm clamp với hậu điều kiện theo ba trường hợp bảo đảm `l ≤ r ≤ u`. Chiều ngược lại không đúng: chỉ biết r trong đoạn chưa đủ để suy ra r được chọn đúng theo x.

Khi xem một đặc tả có đủ hay không, hãy thử hỏi: một cài đặt quá đơn giản nhưng không đáp ứng ý định có vẫn thỏa các câu đã viết không? Nếu có, hậu điều kiện có thể quá yếu.

### 10.3. Hợp đồng mâu thuẫn có thể không có đầu vào hợp lệ

Một tiền điều kiện yêu cầu đồng thời `n ≥ 0` và `n < 0` không thể được đáp ứng. Khi không có trạng thái ban đầu hợp lệ, một bảo đảm điều kiện có thể đúng theo logic nhưng không mô tả chức năng hữu ích nào trên lớp đầu vào đó.

Vì vậy, cần kiểm tra tính nhất quán và tính thỏa được của các giả thiết. Đừng chỉ kiểm tra rằng lập luận không có phản ví dụ rồi bỏ qua việc không có trường hợp nào đáp ứng giả thiết.

## 11. Dùng logic để thiết kế các kiểm tra có ý nghĩa

Một số cách xây dựng tình huống kiểm tra từ điều kiện:

- Với phép hội, cho tất cả điều kiện đúng rồi lần lượt tạo trường hợp một điều kiện sai.
- Với phép tuyển, kiểm tra từng lựa chọn đủ và trường hợp không có lựa chọn nào đúng.
- Với ngoại lệ, kiểm tra xem nó có vô tình vượt qua các yêu cầu vẫn bắt buộc không.
- Với cận chỉ số, kiểm tra đầu đoạn, cuối đoạn được lấy, vị trí ngay ngoài đoạn và đoạn rỗng.
- Với kết quả có nhiều nhánh, kiểm tra mỗi nhánh được mô tả trong hậu điều kiện.

Những tình huống này có thể tìm phản ví dụ cho công thức hoặc mã. Chúng không tự thay thế một chứng minh trên mọi đầu vào, trừ khi đã thực sự bao quát toàn bộ miền hữu hạn liên quan.

Với điều kiện thuần túy ít biến logic, có thể lập đủ bảng chân lý để kiểm tra công thức cũ và mới. Với biểu thức phụ thuộc dữ liệu, còn phải bảo đảm mỗi hàng tương ứng được với một trạng thái hợp lệ hoặc ghi rõ các quan hệ nền giữa các điều kiện.

## 12. Bài tập tự kiểm tra

### Bài 1: Công thức chính sách

Một tác vụ được phép chạy khi dữ liệu hợp lệ V, hệ thống không tạm dừng P, và có tài nguyên R hoặc quyền ngoại lệ O. Ngoại lệ chỉ thay thế yêu cầu về tài nguyên. Viết điều kiện được phép và phủ định của nó.

### Bài 2: Một chiều có đủ không?

Đặc tả chỉ nói “nếu hàm trả thành công thì đầu vào hợp lệ”. Hàm luôn trả thất bại có vi phạm riêng câu đó không? Nếu ý định là phân loại chính xác theo tính hợp lệ, cần thêm chiều nào?

### Bài 3: Hậu điều kiện của clamp

Với `l = 2`, `u = 5`, xác định kết quả mong muốn khi x lần lượt bằng 0, 3 và 8. Một hàm luôn trả 2 có thỏa điều kiện “kết quả nằm trong đoạn” không? Có thỏa đầy đủ đặc tả clamp không?

### Bài 4: Giả thiết trong nhánh cuối

Trong hàm clamp, khi đi đến nhánh cuối sau hai kiểm tra `x < l` và `x > u` đều không được chọn, ta biết những điều kiện nào? Chúng giúp chứng minh gì về việc trả x?

### Bài 5: Bất biến tổng dãy

Trong vòng lặp tính tổng, tại đầu một lượt có `i = 3`. Bất biến nói s bằng tổng những phần tử nào? Khi thoát vòng lặp, vì sao kết hợp `i ≤ n` với `¬(i < n)` cho phép kết luận đã xử lý toàn bộ dãy?

### Bài 6: Tương đương logic và mã thực thi

Về logic, `p ∧ q` tương đương `q ∧ p`. Nếu p kiểm tra chỉ số hợp lệ còn q truy cập phần tử tại chỉ số đó, vì sao không thể đổi thứ tự trong mã một cách máy móc?

## 13. Gợi ý lời giải

**Bài 1.** Điều kiện là `V ∧ ¬P ∧ (R ∨ O)`. Phủ định là `¬V ∨ P ∨ (¬R ∧ ¬O)`. O không được tách thành một lựa chọn thay thế cho toàn bộ công thức.

**Bài 2.** Không vi phạm riêng điều kiện một chiều, vì không có trường hợp trả thành công với đầu vào sai. Để phân loại chính xác cần thêm “nếu đầu vào hợp lệ thì hàm trả thành công”, dưới phạm vi hoạt động đã xác định, hoặc gộp thành tương đương hai chiều.

**Bài 3.** Kết quả lần lượt là 2, 3 và 5. Hàm luôn trả 2 đáp ứng điều kiện yếu “nằm trong đoạn”, nhưng sai khi x bằng 3 hoặc 8 so với đặc tả đầy đủ.

**Bài 4.** Biết `¬(x < l)` và `¬(x > u)`, suy ra `l ≤ x ≤ u` trên số nguyên. Vì thế trả x thỏa trường hợp x đã nằm trong đoạn.

**Bài 5.** Khi i bằng 3, s là `a[0] + a[1] + a[2]`. Khi thoát, phủ định điều kiện cho `i ≥ n`, còn bất biến cho `i ≤ n`, nên i bằng n. Phần đã xử lý `[0, i)` lúc đó chính là `[0, n)`.

**Bài 6.** Phép truy cập trong q có thể chưa được xác định nếu chưa biết p đúng. Trong ngôn ngữ đánh giá từ trái sang phải và ngắn mạch, đặt p trước có thể bảo vệ q; đổi thứ tự có thể làm phát sinh truy cập sai trước khi kịp kiểm tra. Tương đương logic không thay thế các điều kiện về miền và quy tắc thực thi.

Logic làm rõ điều kiện nào là bắt buộc, ngoại lệ có phạm vi ra sao và kết quả phải được bảo đảm đến mức nào. Khi những công thức đó được gắn với miền dữ liệu, trạng thái và cách thực thi cụ thể, chúng trở thành công cụ để viết đặc tả có thể kiểm tra, tìm phản ví dụ và chứng minh các bước của chương trình.
