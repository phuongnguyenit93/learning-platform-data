# Tính xác định của từng bước, tính hiệu quả thực hiện và điều kiện dừng

Một chỉ dẫn như “lặp đến khi có kết quả” nghe có vẻ giống thuật toán, nhưng chưa cho biết **kết quả nào được coi là đạt**, **làm gì ở mỗi lượt** hoặc **có chắc sẽ dừng không**. Tương tự, “tìm phần tử cần thiết nhanh nhất có thể” nói lên mong muốn nhưng chưa mô tả một quy trình mà máy tính có thể thực hiện và kiểm chứng.

Để biến ý tưởng thành thuật toán, ta cần quan tâm đến ba đặc tính bổ trợ nhau:

1. **Tính xác định của từng bước:** ở mỗi trạng thái, chỉ dẫn cho biết rõ thao tác cần thực hiện và cách xác định bước tiếp theo.
2. **Tính thực hiện được của từng bước:** các thao tác đủ cụ thể để có thể được thực hiện trong thời gian hữu hạn theo mô hình tính toán đã chọn; sau đó phải đánh giá **hiệu quả về thời gian, bộ nhớ và tài nguyên**.
3. **Điều kiện dừng:** quy trình cần có cách kết thúc và, với bài toán yêu cầu thuật toán toàn phần, phải kết thúc sau hữu hạn bước trên mọi đầu vào hợp lệ.

Đây là một bài trong chương **Nền tảng thuật toán** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Những đặc tính trên kết nối tư duy tính toán, biểu diễn thông tin và logic với thiết kế thuật toán, cấu trúc dữ liệu, phân tích độ phức tạp; đồng thời là nền để hiểu chương trình vận hành trong hệ điều hành, mạng, cơ sở dữ liệu và ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt mô tả mục tiêu, thuật toán ở dạng giả mã và chương trình chạy được.
- Phân tích một bước thuật toán có **rõ nghĩa, khả thi và đủ cụ thể** hay chưa.
- Giải thích sự khác biệt giữa tính xác định, thuật toán ngẫu nhiên, tác động của đầu vào và môi trường.
- Xác định **tiền điều kiện**, **hậu điều kiện**, **bất biến vòng lặp** và **đại lượng giảm** dùng để chứng minh kết thúc.
- Chứng minh tính đúng đắn và điều kiện dừng cho thuật toán tìm kiếm tuyến tính, tìm kiếm nhị phân và Euclid.
- Nhận diện vòng lặp không tiến triển, lỗi lệch chỉ số, thao tác có thể chờ vô hạn và các vấn đề do dữ liệu nằm ngoài miền hợp lệ.
- Phân biệt **thực hiện được** với **thực hiện hiệu quả** và so sánh chi phí thời gian, bộ nhớ theo kích thước đầu vào.
- Hiểu vì sao chương trình máy chủ chạy liên tục hoặc thuật toán ngẫu nhiên không nhất thiết trái với nguyên tắc thiết kế thuật toán.

## 2. Một thuật toán cần mô tả những gì?

**Thuật toán** là một quy trình được mô tả đủ rõ để thực hiện các phép tính hoặc biến đổi dữ liệu nhằm giải một lớp bài toán. Mô tả cần gắn với **đầu vào**, **đầu ra**, **trạng thái trung gian**, **các phép biến đổi** và **điểm kết thúc hoặc quy tắc phát sinh kết quả**.

Ví dụ yêu cầu:

> Cho dãy số nguyên `a` và số nguyên `x`. Hãy tìm vị trí đầu tiên có giá trị bằng `x`; nếu không tồn tại thì trả về `-1`.

Một thuật toán tìm kiếm tuyến tính có thể mô tả bằng giả mã:

~~~text
LINEAR_SEARCH_FIRST(a, x)
    for i = 0, 1, ..., len(a) - 1:
        if a[i] == x:
            return i
    return -1
~~~

Quy trình này trả lời rõ câu hỏi “xét phần tử nào trước?”, “so sánh thế nào?”, “khi nào dừng?” và “trả về gì khi không tìm thấy?”. Nó cũng nói ngầm rằng chỉ số mảng bắt đầu từ 0, và mỗi vòng lặp duyệt đúng một vị trí.

Ngược lại, chỉ dẫn:

~~~text
Lặp nhiều lần.
Nếu thấy phần tử thích hợp thì trả về kết quả.
~~~

chưa đủ cụ thể: không nói duyệt phần tử theo cách nào, “thích hợp” được kiểm tra bằng điều kiện gì, khi nào kết thúc nếu không tìm thấy và có thể bỏ sót phần tử hay không.

### 2.1. Đặc tả và thuật toán khác nhau

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Đặc tả bài toán | Cái gì được xem là kết quả đúng? | Trả vị trí **đầu tiên** bằng `x` hoặc `-1` |
| Thuật toán | Tính kết quả đó bằng những bước nào? | Duyệt từ trái qua phải, so sánh từng phần tử |
| Cài đặt | Biến, kiểu, lệnh và API cụ thể nào được dùng? | Hàm Python với `enumerate`, `return` |
| Chứng minh tính đúng | Vì sao mọi kết quả trả về đều thỏa đặc tả? | Trước chỉ số được trả về không có phần tử bằng `x` |
| Chứng minh kết thúc | Vì sao không duyệt mãi trên đầu vào hợp lệ? | Chỉ số tăng và luôn nhỏ hơn độ dài trước mỗi lượt |
| Phân tích chi phí | Tốn bao nhiêu thao tác và bộ nhớ? | Thời gian `O(n)`, bộ nhớ phụ `O(1)` |

Một đặc tả có thể được hiện thực bằng nhiều thuật toán. Một thuật toán đúng không nhất thiết tối ưu về tốc độ, còn một chương trình chạy rất nhanh vẫn có thể sai đặc tả.

### 2.2. Miền hợp lệ là điều kiện đầu tiên

Phát biểu “thuật toán dừng với mọi đầu vào” cần làm rõ **mọi đầu vào thuộc miền nào**.

Đối với `LINEAR_SEARCH_FIRST`, ta có thể chọn:

- `a` là một dãy hữu hạn các số nguyên, có thể rỗng.
- `x` là số nguyên.
- Phép truy cập phần tử và so sánh bằng nhau có thể hoàn tất theo mô hình thực thi được xét.

Với các kiểu số nguyên hữu hạn của ngôn ngữ cụ thể, cần cân nhắc tràn số; với kiểu nguyên độ chính xác tùy ý, chi phí thao tác có thể phụ thuộc độ dài biểu diễn. Các ràng buộc này quyết định phạm vi của phân tích, không nên bị bỏ quên.

## 3. Tính xác định của từng bước

### 3.1. Một bước phải có nghĩa cụ thể

Một mô tả thuật toán có **tính xác định ở từng bước** khi từ trạng thái hiện tại và các dữ liệu/đầu vào được quy định, ta biết rõ thao tác phải thực hiện theo quy tắc nào. Ví dụ:

~~~text
Nếu a[i] < x thì đặt left = i + 1.
Ngược lại đặt right = i.
~~~

Lệnh này chỉ rõ điều kiện và hai trường hợp, nếu `a[i]` và `x` có thứ tự so sánh được xác định.

Trong khi đó:

~~~text
Nếu phần tử đang xét đủ gần x thì xử lý thích hợp.
~~~

còn mơ hồ vì “đủ gần” thiếu ngưỡng so sánh, “xử lý thích hợp” thiếu thao tác cụ thể. Muốn dùng trong thuật toán số thực, có thể cần xác định mức dung sai, đơn vị, quy tắc xử lý `NaN` và giá trị biên.

**Tính xác định ở đây nói về ngữ nghĩa của chỉ dẫn.** Một thuật toán có thể nhận đầu vào khác nhau nên cho kết quả khác nhau, nhưng điều đó không làm mỗi bước trở nên mơ hồ.

### 3.2. Mô hình trạng thái

Có thể hình dung thuật toán như một chuỗi trạng thái:

\[
s_0\longrightarrow s_1\longrightarrow s_2\longrightarrow\cdots
\]

Mỗi trạng thái chứa những thông tin cần thiết, chẳng hạn vị trí lệnh đang chạy, giá trị biến và dữ liệu trong bộ nhớ.

Với thuật toán **tất định** (*deterministic*) trong một môi trường đã xác định, phép chuyển trạng thái có thể mô hình hóa:

\[
T:S\rightarrow S\cup\{\text{HALT}\}.
\]

Khi biết trạng thái `s` và quy tắc `T`, bước tiếp theo được xác định. Một thuật toán không cần phải “có đáp án giống nhau cho mọi dữ liệu”; điều cần là mỗi lần chạy với **cùng đầu vào và cùng các điều kiện ảnh hưởng được đặc tả**, nó thực hiện theo quy tắc đã cho.

Với chương trình thực tế, trạng thái còn có thể bao gồm dữ liệu bên ngoài như thời điểm, phản hồi mạng, bộ sinh số ngẫu nhiên hoặc lịch chạy tiến trình. Nếu chúng không được cố định, hai lần chạy nhìn bề ngoài “cùng đầu vào” có thể có các diễn biến khác nhau.

### 3.3. Xác định không đồng nghĩa không có nhánh

Các câu lệnh `if/else` và vòng lặp vẫn hoàn toàn xác định nếu điều kiện và các nhánh đều có nghĩa rõ ràng.

~~~python
def abs_int(x: int) -> int:
    if x < 0:
        return -x
    return x
~~~

Với một số nguyên `x` cụ thể, chương trình sẽ chọn đúng một nhánh. Nó là **tất định** trong mô hình số nguyên được giả định, dù nhánh được chọn có thể khác nhau với đầu vào khác.

### 3.4. Thuật toán ngẫu nhiên và thuật toán không tất định

Không nên đánh đồng “chỉ dẫn xác định” với “không được sử dụng ngẫu nhiên”.

~~~python
import random

def chon_mot_phan_tu(items: list[int], rng: random.Random) -> int:
    if not items:
        raise ValueError("Danh sách không được rỗng")
    index = rng.randrange(len(items))
    return items[index]
~~~

Các bước đều được nêu rõ: kiểm tra danh sách, lấy một chỉ số từ bộ sinh ngẫu nhiên, trả phần tử tương ứng. **Kết quả có thể khác** theo trạng thái bộ sinh, nhưng đây vẫn là một quy trình cụ thể. Trong phân tích thuật toán ngẫu nhiên, ta phải chỉ rõ phân phối của lựa chọn, điều kiện đúng và bảo đảm dừng.

Thuật toán **không tất định** trong lý thuyết tính toán cho phép mô hình hóa nhiều bước tiếp theo khả dĩ từ một trạng thái, với cách diễn giải chấp nhận riêng; khái niệm này không đơn thuần là “mã viết thiếu rõ ràng”. Trong hệ điều hành, đa luồng và mạng, thứ tự các sự kiện cũng có thể biến đổi theo lịch chạy nhưng quy tắc xử lý từng sự kiện vẫn được đặc tả chính xác.

## 4. Tính thực hiện được và tính hiệu quả

### 4.1. Bước “nguyên tử” phải đủ cụ thể để thực hiện

Một thuật toán không thể dùng chỉ dẫn như “thực hiện phép màu để tìm nghiệm tốt nhất” làm một bước cơ bản. Bước phải có một cách hiện thực rõ ràng trong mô hình tính toán và kết thúc trong thời gian hữu hạn khi được gọi trên đầu vào phù hợp.

Các bước thường được coi là cơ bản trong mô tả thuật toán:

- Gán giá trị cho biến.
- So sánh hai giá trị đã được biểu diễn hợp lệ.
- Tính phép toán số học theo kiểu đã chọn.
- Truy cập phần tử mảng với chỉ số hợp lệ.
- Rẽ nhánh dựa trên điều kiện đã xác định.
- Gọi một thủ tục con mà **hợp đồng**, tính kết thúc và chi phí của nó đã được làm rõ.

Điều này không có nghĩa **mọi bước đều tốn đúng một đơn vị thời gian trong máy thật**. Phép cộng hai số nguyên nhiều nghìn bit đắt hơn phép cộng hai số nguyên máy; truy cập đĩa, mạng hoặc cơ sở dữ liệu đắt hơn truy cập một biến trong bộ nhớ.

### 4.2. Một bước trông đơn giản có thể giấu bài toán lớn

Ví dụ:

~~~text
Bước 1: Tìm phương án tốt nhất trong mọi phương án.
Bước 2: Trả phương án đó.
~~~

Đây chưa phải giải thuật hữu ích nếu “tìm phương án tốt nhất” chính là toàn bộ bài toán cần giải. Muốn xem đây là lời gọi một thủ tục con, ta phải chỉ ra thủ tục đó có thể thực hiện được, trả về đúng kết quả và có điều kiện dừng.

Tương tự, câu “đợi đến khi nhận được phản hồi từ mạng” có thể gây **chờ vô hạn** khi phía bên kia mất kết nối. Nếu công việc yêu cầu dừng trong thời gian hữu hạn, cần có hạn chờ hoặc một giả định đáng tin về thời điểm nhận phản hồi.

### 4.3. Thực hiện được không đồng nghĩa hiệu quả

Giả sử có `n` phần tử, cần tìm xem có phần tử bằng `x` hay không.

Một thuật toán thử **mọi hoán vị của dãy** rồi kiểm tra từng phần tử có thể cuối cùng vẫn trả lời được, nhưng làm quá nhiều việc không cần thiết. Duyệt tuyến tính là cách đơn giản hơn.

Hai mức đánh giá cần tách riêng:

| Thuộc tính | Câu hỏi | Thước đo |
|---|---|---|
| Tính thực hiện được (*effectiveness*) | Bước có thể được thực hiện như một phép tính cụ thể không? | Thao tác, mô hình tính toán, tiền điều kiện |
| Tính kết thúc (*finiteness/termination*) | Quy trình có kết thúc trên miền đầu vào yêu cầu không? | Chứng minh, đại lượng giảm, điều kiện dừng |
| Tính đúng | Kết quả khi kết thúc có thỏa đặc tả không? | Bất biến, hậu điều kiện, kiểm chứng |
| Tính hiệu quả (*efficiency*) | Chi phí tăng thế nào khi đầu vào lớn? | Thời gian, bộ nhớ, I/O, độ phức tạp |

Trong một số giáo trình, từ “tính hiệu quả” được dùng theo nghĩa rộng “mỗi thao tác có thể thực hiện hữu hạn”; trong kỹ thuật phần mềm, nó thường còn hàm ý **chi phí tài nguyên thấp**. Khi thảo luận thuật toán, nên làm rõ mình đang nói đến **khả thi về mặt tính toán**, **kết thúc**, hay **hiệu năng**.

### 4.4. Mô hình chi phí phải được nêu rõ

Trong mô hình RAM đơn giản, một số thao tác trên từ máy có thể được tính là `O(1)`. Nhưng khi làm việc với số nguyên lớn, chuỗi dài, dữ liệu trên đĩa, truy vấn SQL hoặc máy phân tán, chi phí thật sự có thể khác đáng kể.

Ví dụ:

- Đọc một phần tử trong mảng bằng chỉ số có thể `O(1)` theo mô hình truy cập ngẫu nhiên.
- Tìm kiếm tuần tự trong dãy `n` phần tử tốn nhiều nhất `O(n)` phép so sánh.
- Tìm kiếm nhị phân trên dãy **đã sắp xếp** có thể dùng `O(\log(n+1))` phép so sánh.
- Nếu phải sắp xếp trước khi tìm, phải tính cả chi phí sắp xếp hoặc lập chỉ mục.
- Một truy vấn cơ sở dữ liệu có thể chịu chi phí I/O, truyền mạng, khóa và lập kế hoạch thực thi ngoài phép toán thuần túy.

Các ký hiệu `O`, `Θ` và `Ω` diễn tả **tốc độ tăng tiệm cận** theo mô hình chi phí, không phải thời gian chạy tính bằng mili giây và không tự nói số thao tác tại đầu vào nhỏ.

## 5. Điều kiện dừng: kết thúc là một thuộc tính cần chứng minh

Một thuật toán giải một bài toán hoàn tất phải biết khi nào **dừng và trả kết quả** hoặc báo lỗi theo hợp đồng. Việc có một câu lệnh `while`, `for` hay `return` trong mã chưa đủ để bảo đảm điều đó.

Ví dụ:

~~~python
def dem_nguoc(n: int) -> None:
    while n != 0:
        print(n)
        n -= 1
~~~

Với `n=3`, chương trình in 3, 2, 1 rồi dừng. Nhưng với `n=-1`, biến đi qua -1, -2, -3, ... và không bao giờ bằng 0 trong mô hình số nguyên không giới hạn. **Thuật toán chỉ có bảo đảm kết thúc nếu miền đầu vào được xác định phù hợp**, ví dụ `n ≥ 0`.

Nếu miền đầu vào phải bao gồm mọi số nguyên, có thể sửa quy tắc:

~~~python
def dem_nguoc_khong_am(n: int) -> None:
    while n > 0:
        print(n)
        n -= 1
~~~

Hàm này dừng với mọi `n` nguyên; tuy nhiên **hành vi với số âm đã thay đổi** (không làm gì). Nếu nghiệp vụ cấm số âm, nên kiểm tra và từ chối thay vì âm thầm bỏ qua.

### 5.1. Ba yếu tố của chứng minh vòng lặp

Với một vòng lặp, có thể lập luận qua ba thành phần:

1. **Bất biến** (*loop invariant*): một tính chất đúng trước vòng đầu, tiếp tục đúng sau mỗi lượt và giúp suy ra hậu điều kiện khi kết thúc.
2. **Điều kiện tiếp tục/dừng**: xác định khi nào vòng lặp còn công việc và khi nào thoát ra.
3. **Đại lượng giảm** (*ranking function* hoặc *loop variant*): một số đo thuộc tập **có thứ tự tốt** (*well-founded*, không có chuỗi giảm vô hạn) và giảm nghiêm ngặt theo từng lượt khi điều kiện lặp còn đúng.

Ví dụ, nếu có số nguyên không âm \(V\) thỏa:

\[
V_0\ge0,\qquad
V_{k+1}<V_k,\qquad
V_k\in\mathbb{N},
\]

thì không thể có vô số lượt lặp liên tiếp, vì không có dãy số nguyên không âm giảm nghiêm ngặt vô hạn. Với vòng lặp `while n > 0` và `n -= 1`, ta có thể chọn \(V=n\) ngay trước mỗi lượt.

**Lưu ý:** Giảm về phía 0 trên số thực liên tục không tự chứng minh kết thúc. Dãy \(1,\tfrac12,\tfrac14,\ldots\) giảm mãi mà không bằng 0 trong số học thực chính xác. Muốn chứng minh dừng cần một ngưỡng, số vòng giới hạn hoặc một đại lượng giảm trên tập có thứ tự tốt.

### 5.2. Tính đúng bộ phận và tính đúng toàn phần

Hai mức cam kết thường gặp trong lý thuyết xác minh chương trình:

- **Tính đúng bộ phận** (*partial correctness*): **nếu** chương trình kết thúc, kết quả thỏa hậu điều kiện khi tiền điều kiện đúng.
- **Tính đúng toàn phần** (*total correctness*): tính đúng bộ phận **và** bảo đảm chương trình kết thúc cho mọi đầu vào thỏa tiền điều kiện.

Có thể dùng bộ ba Hoare để biểu diễn hợp đồng:

\[
\{P\}\ C\ \{Q\},
\]

trong đó \(P\) là tiền điều kiện, \(C\) là đoạn chương trình, \(Q\) là hậu điều kiện. Theo cách diễn giải Hoare thông thường, bộ ba này nêu **tính đúng bộ phận**; muốn chứng minh tính đúng toàn phần phải bổ sung lập luận về kết thúc.

Ví dụ:

~~~text
PRE:  n là số nguyên không âm
BODY: while n > 0: n = n - 1
POST: n == 0
~~~

**Lập luận về đúng:** bất biến `n ≥ 0` được giữ trong vòng lặp; khi thoát `n ≤ 0`, nên kết hợp bất biến cho `n = 0`.

**Lập luận về dừng:** khi còn lặp, `n > 0` và mỗi lượt giảm `n` đúng 1; do đó không thể lặp vô hạn.

### 5.3. Có điều kiện dừng nhưng không đạt điều kiện dừng

Xét:

~~~python
while left < right:
    mid = (left + right) // 2
    if a[mid] < x:
        left = mid          # Có thể không làm left tăng
    else:
        right = mid
~~~

Với `a=[1,3]`, `x=2` và ban đầu `left=0, right=2`, sau bước đầu ta có `right=1`. Ở lượt sau, `mid=0` và nhánh `left=mid` giữ nguyên `left=0, right=1` **mãi mãi**. Điều kiện `left < right` có thể đúng vô hạn.

Cần sửa thành `left = mid + 1` khi `a[mid] < x`. Chứng minh dừng phải kiểm tra **đại lượng giảm trong mọi nhánh có thể được chọn**, không chỉ một nhánh.

### 5.4. Dừng sớm và dừng do lỗi

Không phải mọi kết thúc đều là kết thúc thành công:

- **Thành công:** tìm được kết quả và trả về theo hậu điều kiện.
- **Không có lời giải:** trả giá trị quy ước như `-1` hoặc một kết quả rỗng khi đó là đáp án hợp lệ.
- **Dữ liệu không hợp lệ:** từ chối bằng lỗi xác thực hoặc ngoại lệ như đã đặc tả.
- **Hết tài nguyên, bị hủy:** có thể kết thúc do timeout, giới hạn bộ nhớ hoặc thao tác người dùng hủy.

Khi chứng minh thuật toán toàn phần, phải nói rõ loại kết thúc nào được cam kết. Một cơ chế **timeout** giúp hệ thống trả quyền kiểm soát trong một khoảng hữu hạn theo những giả định nhất định, nhưng **không chứng minh thuật toán gốc luôn tìm được đáp án**. Hủy công việc giữa chừng có thể cần trả lỗi và hoàn tác tài nguyên.

## 6. Ví dụ 1: Tìm kiếm tuyến tính và chứng minh ba thuộc tính

### 6.1. Đặc tả và mã

**Bài toán:** Cho dãy hữu hạn `a` độ dài `n` và giá trị `x` có thể so sánh bằng nhau với phần tử dãy. Trả chỉ số đầu tiên `i` sao cho `a[i] == x`; nếu không có, trả `-1`.

~~~python
def tim_dau_tien(a: list[int], x: int) -> int:
    for i in range(len(a)):
        if a[i] == x:
            return i
    return -1


print(tim_dau_tien([5, 2, 5, 9], 5))   # 0
print(tim_dau_tien([5, 2, 5, 9], 7))   # -1
print(tim_dau_tien([], 7))            # -1
~~~

Trong ví dụ, ta giả định mỗi phép so sánh số nguyên và truy cập danh sách đều kết thúc theo mô hình thực thi.

### 6.2. Bước rõ ràng, thực hiện được

- Thứ tự xét chỉ số là `0, 1, ..., n-1`.
- Điều kiện khớp là `a[i] == x`.
- Nếu khớp, trả `i` ngay; nếu duyệt hết, trả `-1`.
- Với danh sách hữu hạn và chỉ số trong phạm vi, mỗi thao tác đều có ý nghĩa và thực hiện được.

Các quyết định này loại bỏ sự mơ hồ như “trả một phần tử gần đúng” hoặc “cứ tìm thêm nếu cần”.

### 6.3. Bất biến và hậu điều kiện

Trước khi kiểm tra phần tử `a[i]`, bất biến là:

\[
\forall j\in\{0,1,\ldots,i-1\},\quad a[j]\ne x.
\]

**Khởi tạo:** khi `i=0`, miền chỉ số đã xét rỗng, bất biến đúng.

**Bảo toàn:** nếu `a[i] != x`, phần tử ấy không khớp; chuyển sang `i+1` thì mọi phần tử trước vị trí mới vẫn khác `x`.

**Khi tìm thấy:** nếu `a[i] == x`, bất biến bảo đảm không có vị trí nhỏ hơn `i` chứa `x`; vì vậy `i` là vị trí đầu tiên.

**Khi hết dãy:** đã kiểm tra mọi phần tử mà không khớp; hậu điều kiện của `-1` được thỏa.

### 6.4. Điều kiện dừng và chi phí

Với phiên bản vòng `while` tương đương, có thể dùng biến chỉ số `i` và đại lượng giảm:

\[
V=n-i.
\]

Tại mỗi lượt tiếp tục `i < n`, nên `V > 0`; nếu không trả sớm thì `i` tăng 1, làm `V` giảm 1. Do đó thuật toán kết thúc sau tối đa `n` lượt kiểm tra.

**Chi phí:** thời gian trường hợp xấu nhất `Θ(n)` cho `n > 0`, bộ nhớ phụ `O(1)`. Nếu phần tử cần tìm ở đầu dãy, chỉ cần một phép so sánh. **Hiệu quả** ở đây phụ thuộc vị trí phần tử và kích thước dãy; **tính dừng** đã được chứng minh độc lập với việc phần tử xuất hiện hay không.

## 7. Ví dụ 2: Tìm kiếm nhị phân với khoảng nửa mở

### 7.1. Tiền điều kiện

Cho dãy số nguyên `a` được sắp xếp **không giảm**:

\[
a_0\le a_1\le\cdots\le a_{n-1}.
\]

Cần tìm vị trí đầu tiên chứa `x`, hoặc `-1` khi không có. Điều kiện sắp xếp là **tiền điều kiện** quan trọng: nếu bỏ qua, cách loại bỏ nửa khoảng ở mỗi bước có thể sai.

### 7.2. Mã có tiến triển trong mọi nhánh

~~~python
def tim_nhi_phan_dau_tien(a: list[int], x: int) -> int:
    # Tiền điều kiện: a đã sắp xếp không giảm.
    left, right = 0, len(a)      # Khoảng nửa mở [left, right)

    while left < right:
        mid = (left + right) // 2

        if a[mid] < x:
            left = mid + 1
        else:
            right = mid

    if left < len(a) and a[left] == x:
        return left
    return -1


print(tim_nhi_phan_dau_tien([1, 1, 3, 5], 1))  # 0
print(tim_nhi_phan_dau_tien([1, 1, 3, 5], 2))  # -1
print(tim_nhi_phan_dau_tien([], 9))            # -1
~~~

**Điểm cần để ý:** `right=len(a)` và khoảng tìm kiếm là **nửa mở** `[left, right)`. Khi nhánh `a[mid] >= x` xảy ra, ta đặt `right=mid` vì `mid` có thể chính là chỉ số đầu tiên cần tìm; nhánh còn lại dùng `left=mid+1` vì mọi phần tử đến `mid` đều quá nhỏ.

### 7.3. Bất biến vị trí cận dưới

Trong quá trình tìm, hai tính chất được duy trì:

\[
\forall i<left:\quad a[i]<x,
\]

\[
\forall i\ge right,\ i<n:\quad a[i]\ge x.
\]

Nói cách khác, mọi phần tử trước `left` chắc chắn quá nhỏ, và mọi phần tử từ `right` về sau chắc chắn không nhỏ hơn `x`. Vị trí đầu tiên có giá trị \(\ge x\), nếu tồn tại, nằm trong đoạn biên `[left, right]` khi xét vị trí chèn; thuật toán thu hẹp khoảng chưa quyết định `[left, right)`.

Ở cuối, `left == right` và vị trí đó là **cận dưới**: chỉ số đầu tiên có phần tử \(\ge x\), hoặc `n` nếu không có phần tử như vậy. Kiểm tra `a[left] == x` mới xác định có thật sự tìm thấy mục tiêu không.

### 7.4. Chứng minh điều kiện dừng

Chọn đại lượng giảm:

\[
V=right-left\in\mathbb{N}.
\]

Khi vòng lặp tiếp tục, `left < right` và:

\[
left\le mid<right.
\]

- Nếu `a[mid] < x`, ta đặt `left' = mid+1 > left`, làm `V` giảm.
- Nếu `a[mid] >= x`, ta đặt `right' = mid < right`, cũng làm `V` giảm.

Các biên luôn nằm trong `0 ≤ left ≤ right ≤ n`. Do đó `V` không âm và giảm nghiêm ngặt ở mọi lượt, nên vòng lặp phải dừng.

Mỗi lượt loại bỏ xấp xỉ một nửa số ứng viên; thời gian phần lõi là `O(log(n+1))`, bộ nhớ phụ `O(1)`. Nếu mỗi lời gọi còn phải xác thực dãy đã sắp xếp bằng cách duyệt hết, **tổng thời gian bao gồm xác thực** là `O(n)`. Việc quyết định có kiểm tra lại hay tin hợp đồng đầu vào phải được nêu rõ ở tầng gọi.

### 7.5. Ba lỗi dễ khiến thuật toán sai hoặc không dừng

| Lỗi | Hệ quả |
|---|---|
| Dùng `left=mid` ở nhánh loại nửa trái | Có thể không giảm độ dài khoảng; vòng lặp vô hạn |
| Nhầm khoảng `[left,right)` với `[left,right]` | Dễ truy cập ngoài mảng, bỏ sót hoặc cập nhật sai biên |
| Giả sử dãy đã sắp xếp nhưng không có tiền điều kiện đó | Thuật toán có thể trả sai dù vẫn kết thúc |

**Bài học:** tính đúng, tính dừng và tính hiệu quả cần được kiểm tra riêng, dù đôi khi dùng chung bất biến và đại lượng `right-left` để lập luận.

## 8. Ví dụ 3: Thuật toán Euclid và điều kiện dừng có chứng minh

Thuật toán Euclid tính **ước chung lớn nhất** (*greatest common divisor*, GCD) của hai số nguyên. Đây là ví dụ rõ về cách một phép biến đổi vừa giữ nguyên đáp án vừa làm đại lượng tiến triển nhỏ đi.

### 8.1. Miền đầu vào và kết quả

Chọn tiền điều kiện:

\[
a,b\in\mathbb{Z},\qquad a\ge0,\ b\ge0,\ a+b>0.
\]

Điều này cho phép một số bằng 0 nhưng loại trường hợp `(0,0)`, vì trong đặc tả này ta chỉ nhận cặp có ít nhất một số dương. Đầu ra là số nguyên dương lớn nhất chia hết cả `a` và `b`.

### 8.2. Mã triển khai

~~~python
def uoc_chung_lon_nhat(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("a, b phải là số nguyên")
    if a < 0 or b < 0 or a + b == 0:
        raise ValueError("a, b không âm và không đồng thời bằng 0")

    while b != 0:
        a, b = b, a % b

    return a


print(uoc_chung_lon_nhat(252, 105))  # 21
print(uoc_chung_lon_nhat(0, 15))     # 15
~~~

Chuỗi trạng thái với `(252, 105)`:

| Lượt | `a` trước vòng | `b` trước vòng | `a % b` | Cặp sau cập nhật |
|---:|---:|---:|---:|---|
| 1 | 252 | 105 | 42 | (105, 42) |
| 2 | 105 | 42 | 21 | (42, 21) |
| 3 | 42 | 21 | 0 | (21, 0) |

Khi `b=0`, vòng lặp dừng và thuật toán trả `21`.

### 8.3. Bất biến về tính đúng

Tính chất số học then chốt là:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Vì mọi ước chung của `a` và `b` cũng là ước của `a-kb`, tập ước chung không đổi khi thay `a` bằng phần dư của phép chia cho `b`. Do đó mỗi lần cập nhật giữ nguyên GCD của cặp ban đầu.

Khi `b=0` và `a>0`, ta có:

\[
\gcd(a,0)=a.
\]

Vậy giá trị trả về là GCD mong muốn.

### 8.4. Đại lượng giảm và kết thúc

Khi `b>0` và `a,b` không âm, phần dư `r=a%b` thỏa:

\[
0\le r<b.
\]

Mỗi lượt cập nhật `b'=r`. Chọn **đại lượng giảm** là `V=b`, một số nguyên không âm. Nếu vòng lặp còn tiếp tục thì `b>0`, sau lượt ấy `b'<b`. Không có chuỗi vô hạn các số nguyên không âm giảm nghiêm ngặt, nên thuật toán chắc chắn kết thúc.

Điểm mạnh của chứng minh này là **không cần biết chính xác sẽ lặp bao nhiêu lần**: chỉ cần biết có một đại lượng giảm trên tập có thứ tự tốt.

### 8.5. Hiệu quả tính toán

Trong mô hình coi phép chia lấy dư trên số nguyên máy là một thao tác cơ bản, thuật toán Euclid cần `O(log(min(a,b)+1))` lượt với `a,b>0` và dùng `O(1)` ô lưu trữ phụ. Nếu một toán hạng bằng 0 thì dừng ngay hoặc sau một lượt, tùy thứ tự đầu vào.

Với các số nguyên nhiều nghìn bit, phép lấy dư **không** có chi phí hằng số thực tế; khi phân tích theo **số bit đầu vào**, cần tính chi phí số học lớn. Kết luận “Euclid hiệu quả” đúng trong nhiều ứng dụng nhưng mức chính xác của phân tích phụ thuộc mô hình chi phí đã chọn.

## 9. Đệ quy: điều kiện cơ sở và độ sâu phải có tiến triển

Trong thuật toán đệ quy (*recursion*), thủ tục gọi lại chính nó hoặc gọi một thủ tục khác dẫn tới lời gọi trở lại. Tính kết thúc không chỉ nằm ở vòng lặp; ta cần kiểm tra các **lời gọi đệ quy** có tiến về trường hợp cơ sở không.

### 9.1. Ví dụ giai thừa

Với số nguyên không âm \(n\):

\[
n!=
\begin{cases}
1,&n=0,\\
n(n-1)!,&n>0.
\end{cases}
\]

~~~python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    if n == 0:
        return 1

    return n * giai_thua(n - 1)


print(giai_thua(5))  # 120
~~~

**Tính xác định:** điều kiện `n==0` chọn nhánh cơ sở, còn `n>0` tạo đúng một lời gọi `giai_thua(n-1)`.

**Tính đúng:** bằng quy nạp trên `n`. Trường hợp `n=0` trả 1 theo định nghĩa. Nếu `giai_thua(n-1)=(n-1)!`, lời gọi với `n>0` trả `n*(n-1)!=n!`.

**Tính dừng:** đại lượng `V=n` là số nguyên không âm, giảm một sau mỗi lời gọi đệ quy khi `n>0`, nên sẽ chạm `0`.

**Hạn chế thực thi:** Python có giới hạn độ sâu đệ quy; với `n` quá lớn, hàm có thể phát sinh `RecursionError` **trước khi tới trường hợp cơ sở**. Chứng minh kết thúc theo mô hình toán học không tự bảo đảm thành công trong môi trường có bộ nhớ và ngăn xếp hữu hạn. Với bài toán lớn, dùng vòng lặp thường thực dụng hơn.

### 9.2. Điều kiện cơ sở có nhưng đệ quy không tiến triển

~~~python
def sai(n: int) -> int:
    if n == 0:
        return 0
    return 1 + sai(n)        # Gọi lại cùng n: không có tiến triển
~~~

Với `n>0`, trường hợp cơ sở tồn tại trong mã nhưng không bao giờ được chạm tới. Trong một môi trường có giới hạn ngăn xếp, chương trình có thể dừng do lỗi tràn ngăn xếp; đó không phải kết thúc thành công theo đặc tả.

Sửa thành `sai(n-1)` chỉ bảo đảm tiến triển về 0 nếu đã định nghĩa miền `n>=0`. Đối với số âm, gọi `n-1` lại đi xa 0 hơn.

### 9.3. Nhiều tham số và đại lượng giảm từ điển

Không phải thuật toán nào cũng có một biến giảm đơn giản. Có thể dùng:

- Tổng các kích thước còn lại, nếu luôn không âm và giảm.
- Số đỉnh chưa duyệt trong đồ thị hữu hạn.
- Kích thước cấu trúc dữ liệu chưa xử lý.
- **Bộ nhiều thành phần** với thứ tự từ điển (*lexicographic order*), ví dụ \((k,n)\), nếu có chứng minh mỗi bước giảm trong một quan hệ không có chuỗi giảm vô hạn.

Với thuật toán duyệt đồ thị, tập `visited` giúp tránh đi lại vô hạn trên chu trình. Nếu mỗi đỉnh được đưa vào xử lý nhiều nhất một lần trong đồ thị hữu hạn, số đỉnh chưa duyệt giảm và thuật toán có cơ sở kết thúc. Ngược lại, một cách duyệt “đi sang hàng xóm bất kỳ” mà không đánh dấu có thể quay vòng giữa hai đỉnh mãi mãi.

## 10. Vòng lặp chờ, môi trường ngoài và thuật toán ngẫu nhiên

### 10.1. Chờ mạng không tương đương một phép toán hằng thời gian

Ví dụ:

~~~text
Gửi yêu cầu đến máy chủ khác.
Chờ cho tới khi nhận được phản hồi.
Xử lý dữ liệu vừa nhận.
~~~

Trong hệ thống thật, phản hồi có thể không bao giờ đến. Nếu đặc tả yêu cầu “trong mọi trường hợp hệ thống đều phải trả quyền kiểm soát”, cần một **giới hạn chờ** hoặc cơ chế hủy được quy định.

~~~python
# Giả mã API: "fetch" có hợp đồng hỗ trợ timeout.
def tai_du_lieu(fetch, url: str):
    try:
        return fetch(url, timeout_seconds=5)
    except TimeoutError:
        return {"error": "TIMEOUT"}
~~~

**Giả định cần xác minh:** gọi `fetch` thật sự áp dụng hạn chờ cho toàn bộ thao tác theo hợp đồng đã công bố, và môi trường thực thi có thể xử lý timeout. Chỉ truyền tham số `timeout_seconds=5` không tự chứng minh mọi chương trình có thể dừng sau đúng 5 giây; có thể có chậm trễ do lịch chạy, DNS, kết nối hoặc cách thư viện thực hiện hạn chờ.

### 10.2. Máy chủ chủ ý chạy liên tục

Một máy chủ có thể dùng:

~~~python
while True:
    request = await_next_request()
    handle(request)
~~~

Nếu sản phẩm yêu cầu phục vụ nhiều yêu cầu cho đến khi nhận tín hiệu dừng, vòng lặp vô hạn **theo thiết kế** không có nghĩa mọi thuật toán bên trong đều sai. Ta cần xác định **đơn vị công việc** nào phải kết thúc:

- Một yêu cầu phải được xử lý hoặc báo lỗi trong phạm vi hợp đồng.
- Một tác vụ nền có thể kết thúc, bị hủy hoặc chuyển vào trạng thái chờ.
- Tiến trình máy chủ tồn tại cho đến khi được yêu cầu dừng.
- Các tài nguyên (kết nối, bộ nhớ, tệp) cần được giải phóng khi tác vụ kết thúc hoặc bị hủy.

Vì vậy “mọi thuật toán đều phải có `return` sau số bước cố định” là cách nói quá đơn giản. Điều kiện dừng cần gắn với **bài toán**, **miền đầu vào** và **mức trừu tượng** đang phân tích.

### 10.3. Thuật toán ngẫu nhiên: dừng chắc chắn hay với xác suất 1?

Xét thuật toán tung một đồng xu công bằng độc lập cho đến lần đầu ra ngửa. Số lượt tung \(N\) có phân phối hình học:

\[
P(N=k)=2^{-k},\qquad k=1,2,\ldots
\]

và:

\[
E[N]=2.
\]

Thuật toán kết thúc **với xác suất 1**, bởi:

\[
P(N>k)=2^{-k}\longrightarrow0\quad(k\to\infty).
\]

Nhưng không có số lượt cố định \(K\) bảo đảm mọi chuỗi kết quả ngẫu nhiên sẽ kết thúc trước \(K\). Chuỗi toàn sấp vô hạn vẫn là một chuỗi khả dĩ về mặt mô hình, dù có xác suất bằng 0 khi xét xác suất của chuỗi vô hạn. Cần phân biệt:

- **Kết thúc với mọi chuỗi lựa chọn**.
- **Kết thúc với xác suất 1** (*almost-sure termination*).
- **Số bước kỳ vọng hữu hạn**.
- **Có một giới hạn số bước chắc chắn cho mọi lần chạy**.

Bốn bảo đảm này không tương đương trong mọi mô hình. Chẳng hạn, thời gian kỳ vọng hữu hạn kéo theo xác suất kết thúc bằng 1 cho biến thời gian không âm trong mô hình chuẩn; chiều ngược lại không bắt buộc đúng khi phân phối đuôi rất dày.

### 10.4. Lịch chạy đồng thời và tính công bằng

Trong thuật toán nhiều tiến trình hoặc nhiều luồng, một vòng chờ có thể chỉ kết thúc nếu **một luồng khác được chạy và thay đổi trạng thái**. Để chứng minh tiến triển, có thể cần giả định lịch chạy *công bằng* (*fair scheduling*) hoặc điều kiện môi trường như “không mất thông điệp vĩnh viễn”.

Một chương trình dùng khóa có thể mắc **deadlock**: mỗi luồng giữ một tài nguyên và chờ tài nguyên của luồng kia. Các bước riêng lẻ có thể được mô tả chính xác, nhưng toàn bộ chương trình không tiến triển. Vì vậy, tính xác định của từng câu lệnh **không tự bảo đảm** tính kết thúc hoặc tránh deadlock trong hệ thống đồng thời.

## 11. Đánh giá ba đặc tính trên cùng một bài toán

Giả sử hệ thống có `n` bản ghi và cần tìm một bản ghi theo mã định danh. Có nhiều cách tiếp cận:

1. **Duyệt tuyến tính:** kiểm tra từng bản ghi cho đến khi tìm thấy.
2. **Tìm kiếm nhị phân:** áp dụng khi bản ghi đã sắp xếp theo khóa và có thể truy cập theo chỉ số.
3. **Tra cứu bảng băm:** xây dựng chỉ mục từ khóa đến bản ghi, rồi tìm theo khóa.
4. **Quét toàn bộ mọi hoán vị:** có thể thực hiện nếu `n` hữu hạn nhỏ, nhưng thường là cách cực kỳ kém hiệu quả và không có lợi ích khi chỉ tìm bản ghi.

Nếu bài toán yêu cầu tìm **bản ghi đầu tiên theo thứ tự gốc**, cách tổ chức chỉ mục và quy tắc xử lý khóa trùng còn phải được xác định; không thể mặc định mọi giải pháp cho cùng kết quả.

| Cách giải | Điều kiện quan trọng | Dừng khi đầu vào hợp lệ? | Chi phí cần quan tâm |
|---|---|---|---|
| Quét tuyến tính | Dãy hữu hạn, so sánh xác định | Có, sau nhiều nhất `n` lượt | `O(n)` thời gian, `O(1)` bộ nhớ phụ |
| Tìm kiếm nhị phân | Dãy đã sắp xếp, truy cập ngẫu nhiên | Có, khoảng tìm kiếm giảm | `O(log(n+1))` thời gian lõi, `O(1)` bộ nhớ phụ |
| Bảng băm | Hàm băm và quy tắc bằng nhau nhất quán | Có với các thao tác và chính sách va chạm phù hợp | Tra cứu thường kỳ vọng `O(1)`, cần bộ nhớ xây bảng và xét trường hợp xấu |
| Duyệt hoán vị | Số trường hợp hữu hạn | Có nếu duyệt hết hữu hạn | Số hoán vị có thể là `n!`, tăng rất nhanh |

**Tính kết thúc không đủ để lựa chọn thuật toán.** Một giải pháp có thể dừng sau hữu hạn bước nhưng mất thời gian vượt xa khả năng cho phép. Ngược lại, giải pháp nhanh trên đầu vào mẫu vẫn có thể sai vì thiếu điều kiện đầu vào hoặc không kết thúc trên một nhánh hiếm.

### 11.1. Chi phí theo đầu vào hay theo số bước nội bộ?

Trong phân tích độ phức tạp, nên nêu rõ:

- **Thước đo kích thước đầu vào**: số phần tử `n`, số cạnh `E`, số bit của số nguyên, chiều dài chuỗi…
- **Phép toán cơ bản**: so sánh, truy cập mảng, nhân số nguyên máy, đọc đĩa, thông điệp mạng…
- **Trường hợp được phân tích**: xấu nhất, tốt nhất, trung bình theo phân phối, kỳ vọng với thuật toán ngẫu nhiên hoặc khấu hao qua nhiều thao tác.
- **Tài nguyên**: thời gian CPU, bộ nhớ phụ, I/O, độ trễ, số thông điệp, năng lượng…
- **Tiền xử lý**: chi phí kiểm tra dữ liệu, sắp xếp, lập chỉ mục hoặc tải dữ liệu ban đầu.

Ví dụ, với số nguyên lớn, phân tích thuật toán Euclid theo **số lượt chia lấy dư** khác với phân tích tổng chi phí xử lý các số có hàng triệu bit. Với cơ sở dữ liệu, `O(log n)` phép so sánh ở một cấu trúc chỉ mục không đồng nghĩa một truy vấn mạng hoàn thành trong thời gian tương ứng nếu còn độ trễ truyền hoặc tranh chấp khóa.

### 11.2. Tăng kích thước đầu vào ảnh hưởng thế nào?

Bảng sau chỉ minh họa **số bước theo hàm tăng trưởng**, không phải phép đo thời gian của một máy cụ thể:

| `n` | `log₂(n)` xấp xỉ | `n` | `n²` | `2ⁿ` |
|---:|---:|---:|---:|---:|
| 10 | 3,32 | 10 | 100 | 1.024 |
| 20 | 4,32 | 20 | 400 | 1.048.576 |
| 30 | 4,91 | 30 | 900 | 1.073.741.824 |

Đối với `n=30`, thuật toán thử tất cả tập con có thể cần xét khoảng một tỷ trường hợp, trong khi quét tuyến tính chỉ cần khoảng 30 phần tử. Tuy vậy, **mô hình bài toán phải phù hợp**: không thể dùng tìm kiếm nhị phân giải mọi bài toán thử tập con. Bảng chỉ giúp hình dung vì sao “hữu hạn và có thể thực hiện về lý thuyết” khác “khả thi trong giới hạn thực tế”.

## 12. Quy trình kiểm tra thuật toán trước khi cài đặt

Khi có một ý tưởng thuật toán, hãy đi qua quy trình sau:

1. **Định nghĩa bài toán:** ghi rõ đầu vào hợp lệ, đầu ra, trường hợp không có kết quả và hậu điều kiện.
2. **Nêu trạng thái:** các biến, cấu trúc dữ liệu, phạm vi chỉ số và những dữ liệu môi trường có thể ảnh hưởng.
3. **Viết các bước cụ thể:** mỗi nhánh phải có điều kiện rõ; mọi thao tác phải có hợp đồng thực thi.
4. **Tìm bất biến:** điều gì luôn đúng sau mỗi bước xử lý? Bất biến giúp liên hệ trạng thái hiện tại với mục tiêu cuối.
5. **Xác định điểm dừng:** thuật toán dừng khi đạt điều kiện nào? Mọi trường hợp đều có đường kết thúc phù hợp không?
6. **Đề xuất đại lượng giảm:** có thể chọn số phần tử còn lại, khoảng chỉ số, số đỉnh chưa duyệt hay một bộ tham số có thứ tự tốt?
7. **Kiểm tra mọi nhánh:** nếu có ít nhất một nhánh lặp mà không giảm đại lượng, chưa thể kết luận kết thúc.
8. **Chứng minh hậu điều kiện:** khi vòng lặp thoát hoặc trả sớm, tại sao kết quả đúng?
9. **Phân tích chi phí:** xác định kích thước đầu vào, số bước, bộ nhớ và chi phí môi trường.
10. **Dùng ví dụ phản bác:** thử rỗng, một phần tử, tất cả phần tử bằng nhau, không có đáp án, dữ liệu lớn và nhánh hiếm.

Có thể biểu diễn dòng suy luận:

~~~text
Đặc tả bài toán
      |
      v
Định nghĩa trạng thái, từng bước và các nhánh
      |
      v
Mỗi bước có ý nghĩa và thực hiện được?
      | Không -> làm rõ hoặc thay bằng thủ tục con có hợp đồng
      v Có
Bất biến được bảo toàn?
      | Không -> sửa phép biến đổi hoặc điều kiện
      v Có
Đại lượng giảm trên mọi lượt lặp?
      | Không -> tìm phản ví dụ hoặc thiết kế lại
      v Có
Tại điểm dừng, hậu điều kiện đúng?
      | Không -> sửa điều kiện trả kết quả
      v Có
Phân tích thời gian, bộ nhớ, I/O và kiểm thử biên
~~~

**Chú ý:** Quy trình này là một khung suy luận, không phải một thuật toán tự động có thể chứng minh mọi chương trình. Với chương trình tùy ý, **bài toán dừng** (*halting problem*) không có thuật toán tổng quát quyết định chính xác mọi chương trình có dừng hay không trên mọi đầu vào. Vì vậy cần chứng minh theo cấu trúc, giới hạn miền bài toán, đặc tả thủ tục con, phân tích tĩnh hoặc kiểm tra trường hợp cụ thể.

## 13. Các bẫy làm thuật toán không tiến triển hoặc không kết thúc

### 13.1. Đếm ngược sai miền đầu vào

~~~python
while n != 0:
    n -= 1
~~~

Với `n<0` trong mô hình số nguyên không giới hạn, `n` đi xa 0. Khắc phục bằng việc xác định miền `n≥0` và xác thực, hoặc chọn điều kiện/dữ liệu cập nhật phù hợp với số âm.

### 13.2. Cập nhật một biên mà không loại được ứng viên

~~~python
mid = (left + right) // 2
left = mid               # Có thể left không tăng
~~~

Khi `right=left+1`, `mid=left`. Nếu điều kiện lặp vẫn đúng, phép gán trên không thu hẹp khoảng. Phải kiểm tra bằng **bất biến** và **đại lượng giảm**, không chỉ nhìn thấy câu lệnh gán.

### 13.3. So sánh số thực bằng dấu bằng như điều kiện dừng

~~~python
x = 0.0
while x != 1.0:
    x += 0.1     # Không bảo đảm bằng chính xác 1.0 trong binary64
~~~

Vì `0.1` không được biểu diễn chính xác bằng nhị phân hữu hạn, tổng lặp có thể vượt 1 mà **không bằng đúng 1**, khiến vòng lặp không đạt điều kiện dừng. Không nên dựa vào sự bằng nhau chính xác với một giá trị số thực tính lũy tích nếu chưa có chứng minh.

Nếu yêu cầu là **thực hiện đúng 10 bước**:

~~~python
x = 0.0
for _ in range(10):
    x += 0.1
~~~

Nếu yêu cầu là **tiến tới ngưỡng**, có thể dùng `x < 1.0` với các giả định về tiến triển hoặc kết hợp dung sai và giới hạn số lần lặp. Một điều kiện dừng dựa trên chênh lệch phải có quy tắc cho `NaN`, vô cực, stagnation (giá trị ngừng thay đổi vì làm tròn) và số vòng tối đa nếu cần bảo đảm trả quyền điều khiển.

### 13.4. Tràn số nguyên và đại lượng giảm

Một chương trình sử dụng kiểu nguyên độ rộng cố định có thể tràn số khi cộng chỉ số hoặc bộ đếm. Khi đó biểu thức “biến tăng thêm 1” về toán học không nhất thiết còn đúng theo số học máy; giá trị có thể cuộn về miền khác hoặc gây lỗi tùy ngôn ngữ và cấu hình.

Ví dụ lấy `mid=(left+right)//2` có thể tràn khi `left+right` quá lớn trong ngôn ngữ dùng số nguyên cố định. Một cách tránh cộng trực tiếp hai biên khi không âm là:

~~~text
mid = left + (right - left) // 2
~~~

Vẫn phải bảo đảm `right-left` và các thao tác khác không tràn, hoặc chọn kiểu số phù hợp. Chứng minh đại lượng giảm luôn dựa trên **số học thực sự của mô hình triển khai**, không chỉ đại số lý tưởng.

### 13.5. Duyệt đồ thị không đánh dấu trạng thái

Nếu đồ thị có cạnh hai chiều `A—B`, thuật toán “ở mỗi đỉnh hãy thăm một hàng xóm” có thể đi `A→B→A→B→…` vô hạn. Với các thuật toán DFS/BFS trên đồ thị hữu hạn, tập `visited` bảo đảm một đỉnh không được đưa vào xử lý vô hạn lần; cần kiểm tra chính xác **thời điểm đánh dấu** để tránh đưa cùng đỉnh vào hàng đợi nhiều lần.

### 13.6. Gọi thủ tục con không có bảo đảm

Nếu một bước là “chờ khóa”, “đọc từ mạng”, “đợi người dùng nhập” hoặc “gọi API bên ngoài”, ta cần hỏi:

- Thủ tục có thể chờ vô hạn không?
- Có timeout, hủy, retry giới hạn hoặc phản hồi lỗi không?
- Nếu có retry, mỗi lần có bảo đảm tiến triển hay chỉ có xác suất thành công?
- Nếu yêu cầu kết thúc khi có ngoại lệ, tài nguyên có được giải phóng không?

Không thể chứng minh toàn bộ thuật toán kết thúc chỉ bằng việc chứng minh vòng lặp bên ngoài giảm, nếu **một lời gọi bên trong có thể không bao giờ trả về**.

### 13.7. Đột biến dữ liệu giữa chừng

Giả sử thuật toán chọn `n=len(a)` lúc đầu nhưng luồng khác liên tục thêm phần tử vào cùng cấu trúc. Quy tắc “còn `n-i` phần tử chưa xét” có thể không còn phản ánh dữ liệu hiện tại. Cần quy định thuật toán làm việc trên **ảnh chụp cố định**, khóa dữ liệu, hoặc chấp nhận ngữ nghĩa của một luồng sự kiện mà điều kiện dừng được định nghĩa riêng.

Một cấu trúc dữ liệu đang thay đổi theo thời gian cũng có thể làm **bất biến** sai dù các phép toán trên từng phần tử đều rõ nghĩa.

## 14. Liên hệ với chương trình và hệ thống thực tế

### 14.1. Hệ điều hành: một tác vụ dừng nhưng bộ điều phối tiếp tục hoạt động

Hệ điều hành duy trì nhiều tiến trình và luồng. Một **tác vụ xử lý** có thể kết thúc sau khi tính xong, trong khi bộ lập lịch của hệ điều hành tiếp tục phân phối CPU cho các tác vụ mới.

Ở cấp tác vụ, ta cần đặc tả:

- Tác vụ nhận đầu vào và điều kiện hợp lệ gì?
- Nó có thể chờ tệp, khóa, dữ liệu hoặc tín hiệu bên ngoài bao lâu?
- Khi bị hủy, nó có giải phóng tài nguyên không?
- Nếu dừng do lỗi, kết quả lỗi có được ghi nhận nhất quán không?
- Có nguy cơ tranh chấp hoặc vòng chờ tạo thành deadlock không?

Một tác vụ tính tổng các phần tử của danh sách hữu hạn có thể có số phép cộng bị chặn theo chiều dài danh sách. Nhưng **thời gian thực trên đồng hồ** có thể dài hơn đáng kể nếu luồng bị tạm dừng, hệ điều hành quá tải hoặc bộ nhớ bị trao đổi ra đĩa. Vì thế cần phân biệt số phép toán, thời gian CPU và thời gian chờ thực tế.

### 14.2. Mạng: retry, timeout và điều kiện tiến triển

Một quy trình tải dữ liệu có thể là:

~~~text
for attempt = 1..MAX_ATTEMPTS:
    gửi yêu cầu với timeout đã chỉ định
    nếu nhận phản hồi hợp lệ: trả dữ liệu
    nếu gặp lỗi có thể thử lại: tiếp tục
trả lỗi hết số lần thử
~~~

**Điều kiện dừng:** số lượt thử bị giới hạn bởi `MAX_ATTEMPTS` và mỗi lần gọi mạng phải có hợp đồng không chờ vô hạn. Nếu dùng **backoff** giữa các lượt, thời gian ngủ cũng cần hữu hạn và có giới hạn phù hợp.

**Tính đúng:** trả thành công chỉ nếu dữ liệu đáp ứng điều kiện xác thực, nếu không phải trả lỗi rõ nghĩa. Nếu yêu cầu mạng có tác dụng phụ (tạo đơn hàng, thanh toán), việc retry còn cần cơ chế xử lý trùng như **idempotency key**; dừng đúng thời hạn không tự bảo đảm tránh tạo hai giao dịch.

**Hiệu quả:** tăng số lượt thử có thể tăng xác suất thành công, nhưng cũng tiêu tốn kết nối, tài nguyên máy chủ và làm tăng độ trễ. Cần cân nhắc tổng chi phí và thời gian tối đa theo đặc tả sản phẩm.

### 14.3. Cơ sở dữ liệu: truy vấn có kế hoạch thực hiện rõ ràng

Một câu truy vấn như:

~~~sql
SELECT user_id
FROM users
WHERE status = 'ACTIVE';
~~~

có mục tiêu rõ: trả về các `user_id` thỏa điều kiện. Nhưng hiệu quả phụ thuộc chỉ mục, thống kê, kích thước bảng, bộ nhớ và việc hệ quản trị chọn kế hoạch thực thi.

Tính thực hiện được của một truy vấn không đồng nghĩa sẽ trả lời nhanh trên bảng hàng tỷ dòng. Mặt khác, tác vụ chờ khóa hoặc chờ tài nguyên có thể kéo dài; ứng dụng cần quyết định thời gian chờ, hủy truy vấn và phản hồi lỗi.

Với **truy vấn đệ quy**, cần xem điều kiện kết thúc. Ví dụ tìm các nút có thể đến từ một nút gốc trong đồ thị có chu trình: nếu phần mở rộng tiếp tục thêm lại các nút đã thấy mà không có kiểm soát, một truy vấn đệ quy có thể tạo ra vô hạn lượt mở rộng về mặt mô hình. Dùng tập nút đã thăm, loại trùng phù hợp hoặc giới hạn độ sâu phải tương ứng đặc tả, không chỉ đặt giới hạn tùy tiện rồi coi kết quả là đầy đủ.

### 14.4. Hệ thống phân tán: nhất quán, tiến triển và thất bại

Trong một thuật toán phân tán, “bước tiếp theo” phụ thuộc vào thông điệp nhận được và trạng thái của nhiều máy. Một giao thức có thể có từng quy tắc chuyển trạng thái hoàn toàn rõ, nhưng tiến triển vẫn phụ thuộc mạng, lịch chạy hoặc máy có bị lỗi không.

Cần phân biệt:

- **Safety (an toàn):** một điều xấu **không bao giờ xảy ra**, ví dụ không có hai nút đồng thời được xác nhận là chủ sở hữu duy nhất trong cùng một điều kiện hợp đồng.
- **Liveness (tiến triển):** một điều tốt **cuối cùng sẽ xảy ra**, ví dụ một yêu cầu hợp lệ cuối cùng được xử lý dưới các giả định đã nêu.

Một quy trình có thể giữ an toàn bằng cách chờ vô hạn khi mất kết nối, nhưng không đáp ứng yêu cầu tiến triển. Ngược lại, cho phép xử lý ngay mà thiếu phối hợp có thể hoàn thành nhanh nhưng vi phạm tính nhất quán. Bảo đảm nào là cần thiết phải được nêu trong **đặc tả giao thức và giả định môi trường**.

## 15. Bài luyện tập có lời giải định hướng

### Bài 1 — Chỉnh sửa chỉ dẫn mơ hồ

Một học viên đề xuất:

~~~text
Tìm giá trị gần đúng trong mảng.
Nếu tìm chưa xong, thử lại.
Khi nào hợp lý thì trả về.
~~~

**Yêu cầu:** Nêu ít nhất bốn điểm chưa xác định và viết lại thành quy trình rõ nghĩa.

**Hướng giải:** Cần xác định “gần đúng” theo tiêu chí nào (bằng nhau, sai số tuyệt đối hay tương đối), thứ tự xét phần tử, cách thay đổi trạng thái khi thử lại, điều kiện hết dữ liệu và giá trị trả về khi không tìm thấy. Với mục tiêu tìm bằng chính xác trên dãy hữu hạn, có thể chọn quy trình: duyệt chỉ số tăng từ 0, so sánh từng phần tử với mục tiêu, trả chỉ số đầu tiên khớp, hết dãy trả `-1`.

### Bài 2 — Đếm ngược có dừng không?

Cho:

~~~python
def countdown(n):
    while n != 0:
        n -= 1
    return n
~~~

**Yêu cầu:** Hàm có dừng với mọi số nguyên không? Chọn một tiền điều kiện đủ và một đại lượng giảm.

**Hướng giải:** Không dừng trên số nguyên âm trong mô hình nguyên không giới hạn. Chọn `n≥0`. Khi `n>0`, đại lượng `V=n` là số nguyên không âm và giảm 1. Sau hữu hạn lượt, `n=0`, hàm trả 0. Trong kiểu nguyên độ rộng cố định cần xét quy tắc tràn số riêng.

### Bài 3 — Phản ví dụ tìm kiếm nhị phân

Một phiên bản sử dụng:

~~~python
while left < right:
    mid = (left + right) // 2
    if a[mid] < x:
        left = mid
    else:
        right = mid
~~~

**Yêu cầu:** Cho đầu vào cụ thể làm vòng lặp không dừng và sửa lệnh cập nhật.

**Hướng giải:** Với `a=[1,3]`, `x=2`, sau lượt đầu có `left=0,right=1`; khi đó `mid=0` và nhánh `left=mid` không làm giảm `right-left`. Sửa `left=mid+1`. Sau sửa, khoảng tìm kiếm nửa mở luôn thu hẹp trong cả hai nhánh.

### Bài 4 — Chứng minh Euclid dừng

Giả sử `a,b` là số nguyên không âm, `b>0`. Mỗi lượt dùng phép cập nhật:

\[
(a,b)\leftarrow(b,a\bmod b).
\]

**Yêu cầu:** Chỉ ra bất biến và đại lượng giảm.

**Hướng giải:** Bất biến là `gcd(a,b)` không đổi qua mỗi lượt. Đại lượng giảm là `b`; phần dư thỏa `0≤a%b<b`, vì vậy `b` giảm nghiêm ngặt. Khi `b=0`, trả `a` là GCD của cặp ban đầu.

### Bài 5 — Đệ quy không tiến triển

Cho:

~~~python
def f(n):
    if n == 0:
        return 0
    return 1 + f(n)
~~~

**Yêu cầu:** Vì sao có trường hợp cơ sở mà hàm vẫn không hoàn tất? Sửa thế nào cho miền `n≥0`?

**Hướng giải:** Lời gọi `f(n)` không làm thay đổi tham số nên không tiến gần `0`. Thay bằng `f(n-1)`. Khi đó chọn đại lượng `n` giảm theo mỗi lời gọi; trường hợp `n=0` kết thúc. Với Python vẫn cần xét giới hạn độ sâu đệ quy.

### Bài 6 — Chứng minh bằng bất biến

Cho dãy `a=[7,3,7,2]` và mục tiêu `x=7`. Thuật toán quét từ trái sang phải và trả khi gặp phần tử khớp.

**Yêu cầu:** Vì sao kết quả phải là `0`, không phải `2`? Viết bất biến cần dùng.

**Hướng giải:** Trước lần xét vị trí `i`, mọi vị trí `j<i` đều không chứa `x` (nếu đã gặp thì thuật toán đã trả). Khi gặp vị trí `i=0`, trả ngay. Bất biến bảo đảm vị trí trả là **đầu tiên**; cùng với dừng sau tối đa độ dài dãy, ta có cả tính đúng và kết thúc.

### Bài 7 — Hiệu quả hay tính kết thúc?

Hai thuật toán cùng giải đúng một bài toán hữu hạn:

- A luôn dùng nhiều nhất \(3n+2\) thao tác.
- B dùng khoảng \(2^n\) thao tác.

**Yêu cầu:** Có thể kết luận cả hai đều kết thúc với mỗi `n` hữu hạn không? Thuật toán nào có hiệu quả tăng trưởng tốt hơn?

**Hướng giải:** Nếu mỗi thao tác kết thúc hữu hạn và mô tả số bước thực tế đúng như trên, cả hai kết thúc với mọi `n` hữu hạn. A có độ phức tạp tuyến tính `O(n)`, B có độ phức tạp mũ `O(2^n)`; về tăng trưởng tiệm cận, A hiệu quả hơn nhiều. Từ dữ liệu này chưa thể suy thời gian chạy cụ thể ở từng `n` vì chưa biết hằng số chi phí từng thao tác.

### Bài 8 — Điều kiện dừng của hai vòng lặp lồng nhau

Cho `n,m` là các số nguyên không âm:

~~~python
i = 0
while i < n:
    j = 0
    while j < m:
        process(i, j)
        j += 1
    i += 1
~~~

**Yêu cầu:** Chỉ ra vì sao phần điều khiển vòng lặp dừng và chi phí trong mô hình mỗi lời gọi `process` có thời gian hằng số.

**Hướng giải:** Vòng trong có đại lượng giảm `m-j`, giảm đến 0 ở mỗi `i`. Vòng ngoài có đại lượng giảm `n-i`, giảm mỗi khi vòng trong kết thúc. Cặp thứ tự từ điển `(n-i, m-j)` cũng có thể dùng nếu mô hình hóa các bước điều khiển phù hợp. Có đúng `n*m` lời gọi `process`, nên chi phí xử lý là `Θ(nm)`, cộng chi phí điều khiển `O(n+1)`. Khi `m=0` không có lời gọi `process`, nhưng vòng ngoài vẫn chạy `n` lượt. Bảo đảm kết thúc của toàn bộ mã còn phụ thuộc **thủ tục `process` phải trả về**.

### Bài 9 — Điều kiện dừng với số thực

Cho:

~~~python
x = 0.0
while x != 1.0:
    x += 0.1
~~~

**Yêu cầu:** Vì sao cách này không đáng tin? Viết lại nếu mục tiêu chỉ là thực hiện 10 bước cộng.

**Hướng giải:** Số 0,1 không được biểu diễn chính xác ở binary64 thông thường; phép cộng lặp không nhất thiết tạo giá trị đúng bằng 1,0. Dùng `for _ in range(10): x += 0.1` nếu muốn đúng mười bước. Nếu cần tìm điểm gần ngưỡng, phải định nghĩa sai số, điều kiện dừng và giới hạn số lượt theo đặc tả.

### Bài 10 — Máy chủ chạy không ngừng

Một ứng dụng chạy:

~~~text
while service_is_running:
    request = receive()
    handle(request)
~~~

**Yêu cầu:** Có thể gọi đây là lỗi “thuật toán không dừng” ngay lập tức không? Cần phân tích ở mức nào?

**Hướng giải:** Không nhất thiết. Tiến trình máy chủ có thể được thiết kế chạy đến khi bị yêu cầu dừng. Cần kiểm tra hợp đồng từng request: `receive` có thể chờ thế nào, `handle` có kết thúc hoặc báo lỗi theo deadline không, và cơ chế shutdown có hoạt động không. Chạy dịch vụ lâu dài khác với để một yêu cầu riêng lẻ rơi vào vòng lặp vô hạn.

### Bài 11 — Số lần tung ngẫu nhiên đến khi thành công

Tung đồng xu công bằng độc lập cho đến khi xuất hiện mặt ngửa lần đầu.

**Yêu cầu:** Có giới hạn số lần tung `K` cố định bảo đảm mọi lần chạy dừng trước `K` không? Phát biểu “dừng với xác suất 1” có nghĩa gì?

**Hướng giải:** Không có `K` cố định nào bảo đảm chắc chắn: vẫn có thể nhận `K` lần sấp liên tiếp với xác suất \(2^{-K}>0\). Nhưng xác suất chưa kết thúc sau `K` lần là \(2^{-K}\to0\) khi `K\to\infty`; vì vậy thuật toán kết thúc với xác suất 1. Bảo đảm xác suất khác với giới hạn số bước chắc chắn cho mọi chuỗi kết quả.

### Bài 12 — Khi nào chỉ cần kiểm thử và khi nào cần chứng minh?

Một nhóm chạy một triệu ca kiểm thử cho thuật toán tìm kiếm nhị phân và tất cả đều đúng.

**Yêu cầu:** Điều đó chứng minh thuật toán dừng với **mọi** dãy đã sắp xếp hữu hạn chưa?

**Hướng giải:** Chưa. Kiểm thử có thể phát hiện phản ví dụ nhưng chỉ bao phủ những đầu vào đã chạy, không phải mọi kích thước và giá trị. Chứng minh điều kiện dừng có thể dùng `V=right-left`: với khoảng nửa mở và hai phép cập nhật đúng, `V` là số nguyên không âm và giảm nghiêm ngặt khi còn lặp. Kiểm thử biên, kiểm thử ngẫu nhiên và chứng minh bổ sung cho nhau.

## 16. Những điều cần nhớ và checklist

Một thuật toán đáng tin cậy cần trả lời được cả ba câu hỏi:

- **Bước tiếp theo là gì?** Mỗi thao tác có điều kiện và ý nghĩa chính xác theo dữ liệu và trạng thái đang xét.
- **Bước đó làm được và chi phí thế nào?** Các phép toán có cơ chế thực hiện hữu hạn; tài nguyên tăng theo quy mô đầu vào được phân tích rõ.
- **Vì sao phải dừng?** Mỗi vòng lặp hoặc lời gọi đệ quy phải có tiến triển được chứng minh, hoặc yêu cầu hệ thống phải định nghĩa rõ cơ chế chờ/hủy khi tiến triển phụ thuộc môi trường.

Checklist khi đọc hoặc viết một thuật toán:

- [ ] Đã viết rõ **miền đầu vào hợp lệ** và **hậu điều kiện**?
- [ ] Tất cả các bước, nhánh, phép so sánh và cập nhật đã **không còn mơ hồ**?
- [ ] Mỗi thao tác có thể thực hiện trong mô hình tính toán đang dùng?
- [ ] Có **bất biến** liên hệ trạng thái với kết quả đúng?
- [ ] Có **điều kiện dừng** xác định và **đại lượng giảm** trong mọi nhánh lặp?
- [ ] Với đệ quy, mọi lời gọi có tiến gần đến **trường hợp cơ sở**?
- [ ] Đã xét trường hợp rỗng, một phần tử, phần tử trùng, không tìm thấy, số lớn và dữ liệu sai?
- [ ] Những thao tác bên ngoài có quy tắc timeout, hủy, retry hoặc giả định môi trường phù hợp?
- [ ] Chi phí thời gian và bộ nhớ đã bao gồm tiền xử lý và những thao tác thực tế cần tính?
- [ ] Đã phân biệt **kết thúc**, **đúng kết quả** và **hiệu quả**?
- [ ] Nếu kết quả dùng ngẫu nhiên hoặc đa luồng, các giả định về ngẫu nhiên và lịch chạy đã được nêu rõ?
- [ ] Nếu chương trình phục vụ lâu dài, đã xác định **đơn vị tác vụ cần kết thúc**?

Tính xác định giúp biến ý tưởng thành những bước có thể hiểu và kiểm chứng. Tính thực hiện được bảo đảm mỗi bước có cách tiến hành; phân tích hiệu quả cho biết quy trình có phù hợp giới hạn tài nguyên hay không. Điều kiện dừng và chứng minh tính tiến triển bảo đảm thuật toán **có khả năng hoàn tất công việc đã cam kết**. Ba góc nhìn này kết hợp với đặc tả và tính đúng đắn tạo thành nền tảng để thiết kế thuật toán và xây dựng phần mềm có hành vi dự đoán, kiểm thử và bảo trì được.
