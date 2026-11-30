# Biểu diễn cây bằng dãy ngoặc cân bằng

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta học cách lựa chọn cấu trúc dữ liệu dựa trên bất biến, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Ở chương **Biểu diễn gọn**, dãy ngoặc cân bằng là cách lưu hình dạng của cây có thứ tự bằng một chuỗi ngắn: mỗi nút được ghi nhận đúng hai lần, khi đi vào nút và khi rời khỏi nút.

Cách biểu diễn này hữu ích khi cây tương đối ổn định, cần lưu trữ hoặc truyền đi gọn, và thứ tự các nút anh em đã được xác định. Nó cũng là nền tảng cho nhiều cấu trúc dữ liệu cây gọn (*succinct tree structures*).

## 1. Ý tưởng và quy ước

Xét một **cây có gốc và có thứ tự**. Mỗi nút có thể có từ 0 đến nhiều nút con; thứ tự các nút con là một phần của cấu trúc. Ta duyệt cây theo chiều sâu (DFS), theo thứ tự trước (preorder):

1. Khi bắt đầu thăm một nút, ghi dấu ngoặc mở `(`.
2. Duyệt lần lượt từng nút con từ trái sang phải.
3. Sau khi đã duyệt xong tất cả nút con, ghi dấu ngoặc đóng `)`.

Vì vậy, một nút lá được mã hóa thành `()`. Một nút có hai con lá được mã hóa thành `(()())`: ngoặc mở đầu tiên bắt đầu nút cha, hai cặp ngoặc bên trong lần lượt biểu diễn hai nút con, và ngoặc đóng cuối cùng kết thúc nút cha.

Có thể định nghĩa đệ quy mã hóa của cây T như sau. Nếu các nút con trực tiếp của gốc là T₁, T₂, ..., Tₖ theo đúng thứ tự, thì:

\[
BP(T) = \texttt{(}\; BP(T_1)\; BP(T_2)\; \cdots\; BP(T_k)\; \texttt{)}
\]

BP là viết tắt của *balanced parentheses*. Với cây có n nút, chuỗi có đúng n ngoặc mở và n ngoặc đóng, tổng cộng 2n ký tự.

Quy ước trên mã hóa **hình dạng và thứ tự** của cây. Nó không tự lưu nhãn, giá trị hay dữ liệu nghiệp vụ của nút. Nếu cần các thông tin đó, ta lưu chúng trong một mảng song song theo thứ tự preorder.

## 2. Bất biến ngoặc cân bằng

Một chuỗi ngoặc là cân bằng khi thỏa mãn đồng thời hai điều kiện:

- Trong mọi tiền tố của chuỗi, số ngoặc mở không nhỏ hơn số ngoặc đóng.
- Trong toàn bộ chuỗi, số ngoặc mở bằng số ngoặc đóng.

Ví dụ, `((()())(()))` là chuỗi cân bằng. Ngược lại, `())(` không hợp lệ vì có tiền tố `())` chứa nhiều ngoặc đóng hơn ngoặc mở; `(()` không hợp lệ vì còn một ngoặc mở chưa được đóng.

Ta có thể kiểm tra bất biến bằng một bộ đếm **độ dư** (*excess*). Duyệt chuỗi từ trái sang phải, cộng 1 khi gặp `(` và trừ 1 khi gặp `)`. Bộ đếm không được âm ở bất kỳ vị trí nào và phải bằng 0 khi kết thúc.

Với một cây đơn có đúng một gốc, chuỗi còn phải tạo thành **một khối ngoặc ngoài cùng duy nhất**. Chẳng hạn `()()` cân bằng nhưng gồm hai khối ở mức ngoài cùng, nên nó biểu diễn một rừng gồm hai cây đơn nút theo quy ước này, không phải một cây có một gốc. Bộ giải mã bên dưới sẽ từ chối trường hợp có nhiều gốc.

### Vì sao quy ước này luôn tạo chuỗi cân bằng?

Mỗi lần đi vào một nút, ta thêm một ngoặc mở. Sau khi duyệt xong toàn bộ cây con của nút đó, ta mới thêm ngoặc đóng tương ứng. Trong quá trình duyệt, một nút đã được mở thì chưa thể đóng trước khi tất cả nút con của nó hoàn tất. Vì vậy, số ngoặc mở luôn đủ để ghép với các ngoặc đóng đã xuất hiện. Khi kết thúc gốc, mọi nút đều đã được đóng, nên tổng hai loại ngoặc bằng nhau.

Ngược lại, một chuỗi ngoặc cân bằng gồm một khối ngoài cùng duy nhất có thể được phân tích duy nhất theo quy tắc: mỗi `(` bắt đầu một nút mới, các khối con trực tiếp nằm bên trong cặp ngoặc của nút đó, và `)` kết thúc nút. Do đó, chuỗi xác định duy nhất hình dạng của cây có thứ tự.

## 3. Ví dụ từng bước

Xét cây sau:

~~~text
          A
        /   \
       B     C
      / \     \
     D   E     F
~~~

Duyệt preorder theo quy tắc vào nút / ra nút:

| Sự kiện | Ký tự được ghi | Chuỗi sau sự kiện |
|---|---:|---|
| Vào A | `(` | `(` |
| Vào B | `(` | `((` |
| Vào D | `(` | `(((` |
| Rời D | `)` | `((()` |
| Vào E | `(` | `((()(` |
| Rời E | `)` | `((()()` |
| Rời B | `)` | `((()())` |
| Vào C | `(` | `((()())(` |
| Vào F | `(` | `((()())((` |
| Rời F | `)` | `((()())(()` |
| Rời C | `)` | `((()())(())` |
| Rời A | `)` | `((()())(()))` |

Kết quả là **`((()())(()))`**, có 6 ngoặc mở và 6 ngoặc đóng, tương ứng với 6 nút.

Mỗi nút được nhận diện bởi vị trí ngoặc mở của nó. Bảng sau dùng chỉ số bắt đầu từ 1:

| Nút | Vị trí mở | Vị trí đóng ghép cặp | Nút cha |
|---|---:|---:|---|
| A | 1 | 12 | — |
| B | 2 | 7 | A |
| D | 3 | 4 | B |
| E | 5 | 6 | B |
| C | 8 | 11 | A |
| F | 9 | 10 | C |

Ta thấy các ký tự của cây con luôn nằm liên tiếp giữa ngoặc mở và ngoặc đóng của nút gốc cây con. Ví dụ, cây con của B chiếm đoạn từ vị trí 2 đến 7; cây con của C chiếm đoạn từ vị trí 8 đến 11. Tính liên tục này làm cho việc lưu cây trong một mảng hoặc chuỗi trở nên thuận tiện.

## 4. Giải mã bằng ngăn xếp

Ta có thể dựng lại cây chỉ bằng một lần quét chuỗi và một ngăn xếp:

- Gặp `(`: tạo một nút mới. Nếu ngăn xếp chưa rỗng, nút trên đỉnh là cha của nút mới, vì vậy thêm nút mới vào danh sách con của nó. Nếu ngăn xếp rỗng, nút mới là gốc.
- Đẩy nút mới lên ngăn xếp.
- Gặp `)`: phải có một nút đang mở trên đỉnh ngăn xếp; lấy nút đó ra vì cây con của nó đã hoàn tất.
- Kết thúc chuỗi: ngăn xếp phải rỗng và phải có đúng một gốc.

Ví dụ, khi đọc `((()())(()))`, lần lượt ta tạo A, B, D; đóng D; tạo E dưới B; đóng E và B; tạo C dưới A; tạo F dưới C; rồi đóng F, C và A.

Mã Python dưới đây minh họa cả mã hóa và giải mã. Thuộc tính `label` chỉ phục vụ ứng dụng; chuỗi ngoặc không chứa nhãn đó.

~~~python
class Node:
    def __init__(self, label=None):
        self.label = label
        self.children = []


def encode(root):
    if root is None:
        return ""

    result = []
    # Cờ True có nghĩa là cần ghi ngoặc đóng cho nút.
    stack = [(root, False)]

    while stack:
        node, closing = stack.pop()

        if closing:
            result.append(")")
            continue

        result.append("(")
        stack.append((node, True))

        # Đẩy ngược để xử lý con theo thứ tự trái sang phải.
        for child in reversed(node.children):
            stack.append((child, False))

    return "".join(result)


def decode(sequence):
    if sequence == "":
        return None

    stack = []
    root = None

    for position, char in enumerate(sequence):
        if char == "(":
            node = Node()

            if stack:
                stack[-1].children.append(node)
            elif root is None:
                root = node
            else:
                raise ValueError(
                    f"Nhieu goc tai vi tri {position}"
                )

            stack.append(node)

        elif char == ")":
            if not stack:
                raise ValueError(
                    f"Ngoac dong khong co cap tai vi tri {position}"
                )
            stack.pop()

        else:
            raise ValueError(
                f"Ky tu khong hop le tai vi tri {position}"
            )

    if stack:
        raise ValueError("Con nut chua duoc dong")

    return root
~~~

Có thể kiểm tra ví dụ bằng cách dựng cây A–F rồi gọi `encode(root)`. Kết quả phải là `((()())(()))`. Sau khi gọi `decode` với chuỗi đó, cây thu được có cùng số nút, quan hệ cha–con và thứ tự các nút con. Nhãn A–F cần được gắn lại từ mảng nhãn theo preorder nếu ứng dụng cần khôi phục dữ liệu ban đầu.

Đoạn mã coi chuỗi rỗng là biểu diễn của cây rỗng. Nếu miền bài toán bắt buộc cây luôn có gốc, ứng dụng có thể từ chối chuỗi rỗng ngay tại lớp kiểm tra đầu vào.

## 5. Đọc thông tin cấu trúc từ chuỗi

Vị trí ngoặc mở của một nút là điểm bắt đầu đoạn biểu diễn cây con của nút đó. Vị trí ngoặc đóng ghép cặp là điểm kết thúc đoạn. Một số hệ quả quan trọng:

**Cây con là một đoạn liên tiếp.** Nếu nút v mở tại vị trí p và đóng tại q, toàn bộ cây con của v nằm trong đoạn từ p đến q. Ta có thể cắt đoạn này để trích xuất cây con mà không cần lần theo từng con trỏ.

**Thứ tự preorder là thứ tự các ngoặc mở.** Khi quét từ trái sang phải, mỗi ngoặc mở tương ứng với lần đầu tiên ta đến một nút. Vì thế, mảng nhãn lưu theo preorder có thể ghép với các nút bằng thứ tự xuất hiện của ngoặc mở.

**Thứ tự hậu tự (postorder) là thứ tự các ngoặc đóng.** Một nút chỉ được đóng sau khi tất cả con của nó đã được đóng. Điều này phù hợp với các phép tính cần xử lý con trước cha, chẳng hạn tính kích thước cây con hoặc đánh giá biểu thức.

**Độ sâu được suy ra từ độ dư.** Gán giá trị +1 cho `(` và -1 cho `)`. Gọi E(i) là tổng giá trị từ vị trí đầu đến i; quy ước E(0) = 0. Nếu nút v có ngoặc mở tại p thì độ sâu của v (gốc có độ sâu 0) bằng E(p - 1), tức số ngoặc mở chưa được đóng trước khi vào v.

**Nút con đầu tiên có thể nhận biết ngay.** Nếu ký tự ngay sau ngoặc mở của v là `(`, đó là nút con đầu tiên. Nếu ký tự đó là `)`, v là nút lá.

**Anh em kế tiếp nằm sau đoạn cây con hiện tại.** Tìm ngoặc đóng ghép cặp q của v. Nếu ký tự ngay sau q là `(`, khối mới đó là nút anh em kế tiếp của v. Nếu ký tự tiếp theo là `)`, cha của v đang kết thúc và v không còn anh em kế tiếp.

Những quy tắc này cho phép đọc cây mà không cần lưu một con trỏ riêng cho từng quan hệ cha–con. Tuy nhiên, việc tìm ngoặc đóng ghép cặp hoặc nút cha trong chuỗi thuần có thể cần quét nhiều ký tự.

## 6. Độ phức tạp thời gian và bộ nhớ

Gọi n là số nút, h là chiều cao cây.

| Công việc | Thời gian với chuỗi thuần | Bộ nhớ phụ |
|---|---:|---:|
| Mã hóa cây bằng duyệt DFS | O(n) | O(h) với ngăn xếp |
| Giải mã chuỗi thành cây | O(n) | O(h) cho ngăn xếp, ngoài bộ nhớ tạo n nút |
| Kiểm tra ngoặc cân bằng | O(n) | O(1) |
| Tìm ngoặc đóng ghép cặp bằng quét | O(n) trong trường hợp xấu nhất | O(1) |
| Tìm nút cha bằng quét | O(n) trong trường hợp xấu nhất | O(1) |
| Trích đoạn cây con khi đã biết hai đầu mút | O(1) để xác định đoạn; O(k) nếu sao chép k ký tự | O(k) nếu sao chép |

Bản mã hóa có đúng 2n ký tự. Nếu lưu như chuỗi ASCII thông thường, mỗi dấu ngoặc thường chiếm một byte, nên phần chuỗi chiếm khoảng 2n byte. Nếu mã hóa hai loại ngoặc thành hai giá trị bit, chẳng hạn `1` cho ngoặc mở và `0` cho ngoặc đóng, phần cấu trúc chỉ cần **2n bit** (xấp xỉ n/4 byte), chưa tính mảng nhãn và cấu trúc phụ trợ.

Đây là lý do dãy ngoặc cân bằng được xem là một biểu diễn gọn. Số hình dạng cây có thứ tự với n nút là số Catalan thứ n:

\[
C_n = \frac{1}{n+1}\binom{2n}{n}
\]

Thông tin tối thiểu để phân biệt các hình dạng đó xấp xỉ:

\[
\log_2 C_n = 2n - \frac{3}{2}\log_2 n + O(1)
\]

Vì vậy, 2n bit của dãy ngoặc nằm gần cận thông tin cần thiết để biểu diễn hình dạng cây có thứ tự. Mảng nhãn, giá trị nút và chỉ mục tăng tốc truy vấn vẫn cần bộ nhớ bổ sung.

### Tăng tốc thao tác bằng chỉ mục

Nếu chỉ có chuỗi ngoặc, tìm cặp đóng/mở hoặc nút bao ngoài có thể phải quét một đoạn dài. Các cấu trúc cây gọn thường bổ sung chỉ mục dựa trên `rank`, `select` và độ dư:

- `rank` đếm số bit hoặc số ngoặc thuộc một loại trong một tiền tố.
- `select` tìm vị trí xuất hiện thứ k của một loại ngoặc.
- Truy vấn độ dư và cực tiểu/cực đại trên đoạn giúp tìm ngoặc ghép cặp hoặc nút bao ngoài nhanh hơn.

Với cấu trúc phụ trợ được thiết kế phù hợp, nhiều thao tác điều hướng cơ bản như tìm cặp ngoặc, nút cha hoặc con có thể đạt thời gian O(1) trong mô hình word-RAM, với phần chỉ mục bổ sung nhỏ hơn tuyến tính so với kích thước dữ liệu. Đây là kết quả của thiết kế chỉ mục chuyên biệt; một chuỗi ký tự thông thường không tự có các bảo đảm thời gian đó.

Khi triển khai thực tế, cần đo cả thời gian truy vấn lẫn bộ nhớ của chỉ mục. Một biểu diễn 2n bit nhưng phải quét toàn bộ chuỗi cho mọi truy vấn có thể chậm hơn danh sách kề hoặc mảng cha trong ứng dụng cần truy vấn dày đặc.

## 7. Khi nào nên dùng?

Dãy ngoặc cân bằng phù hợp khi:

- Cần lưu hoặc truyền hình dạng của một cây có gốc, có thứ tự với chi phí bộ nhớ thấp.
- Cây ít thay đổi sau khi được xây dựng.
- Cần trích xuất cây con theo đoạn liên tiếp hoặc duyệt cây theo thứ tự xác định.
- Có thể dùng mảng song song để lưu nhãn và dữ liệu nút.
- Hệ thống cần một định dạng tuần tự hóa đơn giản, có thể kiểm tra bằng bất biến ngoặc.

Ví dụ ứng dụng gồm cây cú pháp (AST) có thứ tự, cây tài liệu hoặc DOM, cây phân cấp danh mục, cây biểu thức và các cấu trúc dữ liệu cây tĩnh cần lưu trữ gọn. Với cây cú pháp, thứ tự con thường mang ý nghĩa nên biểu diễn này giữ được thứ tự đó.

## 8. Giới hạn và những lỗi dễ gặp

**Không lưu nhãn hoặc payload.** Hai cây có cùng hình dạng nhưng giá trị nút khác nhau sẽ có cùng chuỗi ngoặc. Hãy lưu dữ liệu nút trong mảng riêng và thống nhất thứ tự ghép, thường là preorder.

**Thứ tự con là một phần của dữ liệu.** Hoán đổi hai cây con sẽ làm thay đổi chuỗi. Nếu bài toán coi các con là không có thứ tự, cần quy định thứ tự chuẩn trước khi mã hóa hoặc chấp nhận rằng biểu diễn đang lưu thêm một thứ tự cụ thể.

**Không biểu diễn trực tiếp đồ thị tổng quát.** Dãy ngoặc mô tả cây: mỗi nút (trừ gốc) có đúng một cha và không có chu trình. Đồ thị có chu trình hoặc một nút được nhiều cha cùng tham chiếu cần cấu trúc khác. Nếu ép thành cây bằng cách nhân bản nút dùng chung, ta sẽ mất thông tin về việc các bản sao vốn là cùng một đối tượng.

**Cây nhị phân có thể cần quy ước bổ sung.** Với cây có thứ tự tổng quát, một nút chỉ có một con được hiểu là có một con. Nhưng trong cây nhị phân, một con duy nhất có thể là con trái hoặc con phải. Chuỗi ngoặc cơ bản không phân biệt hai trường hợp đó nếu không bổ sung dấu đánh dấu vị trí rỗng hoặc một quy ước mã hóa riêng.

**Cập nhật giữa chuỗi có thể tốn kém.** Chèn hoặc xóa một cây con làm thay đổi một đoạn của chuỗi; với mảng liên tục, các ký tự phía sau có thể phải dịch chuyển. Chỉ mục tăng tốc cũng có thể cần cập nhật. Vì vậy, cấu trúc con trỏ hoặc danh sách kề thường tiện hơn khi cây thay đổi thường xuyên.

**Cân bằng chưa chắc là một cây đơn.** `()()` thỏa điều kiện tổng ngoặc và tiền tố nhưng có hai khối ngoài cùng. Nếu ứng dụng yêu cầu một cây duy nhất, cần kiểm tra chỉ có một gốc. Tương tự, không được chấp nhận ký tự ngoài hai dấu ngoặc nếu định dạng không quy định chúng.

## 9. So sánh với một số cách biểu diễn cây

| Tiêu chí | Dãy ngoặc cân bằng | Danh sách kề | Mảng cha |
|---|---|---|---|
| Bộ nhớ phần cấu trúc | 2n bit trước chỉ mục | O(n) tham chiếu hoặc chỉ số cạnh | O(n) chỉ số cha |
| Giữ thứ tự các con | Có | Có nếu danh sách con có thứ tự | Không tự đủ nếu chỉ lưu cha |
| Tìm cha | Cần thao tác điều hướng hoặc chỉ mục | Thường cần lưu/tra cứu thêm | O(1) |
| Liệt kê con trực tiếp | Có thể cần quét hoặc chỉ mục | Thuận tiện | Cần quét toàn mảng nếu không có chỉ mục con |
| Cây con thành đoạn liên tiếp | Có | Không nhất thiết | Không nhất thiết |
| Cập nhật thường xuyên | Khó hơn với chuỗi tĩnh | Thường thuận tiện | Có thể thuận tiện tùy thao tác |
| Phù hợp | Lưu trữ gọn, cây tĩnh, truy vấn có chỉ mục | Cây cần duyệt và cập nhật | Bài toán thường xuyên hỏi cha của nút |

Không có biểu diễn nào tốt nhất cho mọi bài toán. Nếu mục tiêu chính là tiết kiệm bộ nhớ cho hình dạng cây tĩnh và vẫn cần điều hướng nhanh, dãy ngoặc kèm chỉ mục là lựa chọn đáng cân nhắc. Nếu mục tiêu là thêm/xóa nút thường xuyên hoặc thao tác trực tiếp với danh sách con, danh sách kề thường đơn giản hơn. Nếu câu hỏi chủ yếu là “cha của nút này là ai?”, mảng cha có thể là lựa chọn dễ triển khai.

## 10. Quy trình kiểm tra một cài đặt

Khi triển khai, có thể kiểm tra theo thứ tự sau:

1. **Kiểm tra đầu vào:** chỉ chấp nhận `(` và `)`; bộ đếm độ dư không âm và cuối cùng bằng 0.
2. **Kiểm tra số nút:** số ngoặc mở phải bằng số nút dự kiến; mỗi nút có đúng một cặp ngoặc.
3. **Kiểm tra gốc:** nếu định dạng yêu cầu một cây, chuỗi không được có nhiều khối ngoài cùng.
4. **Kiểm tra vòng khứ hồi:** mã hóa cây, giải mã chuỗi, rồi mã hóa lại; chuỗi kết quả phải giống chuỗi ban đầu.
5. **Kiểm tra thứ tự:** dùng cây có nhiều anh em và cây có nhiều tầng để chắc chắn thứ tự con không bị đảo khi dùng ngăn xếp.
6. **Kiểm tra trường hợp biên:** cây rỗng (nếu được hỗ trợ), cây chỉ có gốc, cây dạng đường thẳng, cây có nhiều con trực tiếp và chuỗi sai như `)(`, `(()` hoặc `()()` khi chỉ cho phép một gốc.

Phép kiểm tra vòng khứ hồi xác nhận tính nhất quán giữa bộ mã hóa và giải mã. Nó không thay thế việc kiểm tra riêng bất biến của cấu trúc cây đầu vào, chẳng hạn mỗi nút chỉ có một cha và không có chu trình.

## Kết luận

Dãy ngoặc cân bằng biến mỗi nút của cây có thứ tự thành một cặp dấu ngoặc bao trọn các cây con của nó. Nhờ duyệt DFS, chuỗi có độ dài 2n và giữ được hình dạng cùng thứ tự của cây. Ngăn xếp giúp mã hóa, giải mã và kiểm tra chuỗi trong O(n); các chỉ mục `rank`, `select` và độ dư có thể tăng tốc truy vấn điều hướng. Đổi lại, nhãn phải lưu riêng, biểu diễn cơ bản không bao quát đồ thị tổng quát và cập nhật động có thể tốn kém. Lựa chọn phù hợp phụ thuộc vào việc bài toán ưu tiên bộ nhớ, tốc độ truy vấn hay tần suất thay đổi cây.
