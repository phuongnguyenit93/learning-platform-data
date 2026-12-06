# Mô hình phân cấp, cây quyết định và biểu thức toán học

Cây là cấu trúc đồ thị đặc biệt dùng để biểu diễn quan hệ phân cấp và cách một đối tượng được tạo từ các thành phần nhỏ hơn. Trong một cây có gốc, mỗi nút (trừ gốc) có đúng một nút cha; một nút có thể có nhiều nút con. Cấu trúc này phù hợp với hệ thống thư mục, sơ đồ tổ chức, danh mục phân cấp, cây quyết định và cây cú pháp của biểu thức toán học.

Ba ứng dụng có vẻ khác nhau nhưng cùng dùng một ý tưởng: một nút đại diện cho một đối tượng hoặc trạng thái; các cạnh thể hiện quan hệ cha–con, lựa chọn hoặc cấu trúc thành phần. Khi đọc đúng ý nghĩa của từng nút và cạnh, ta có thể lần theo đường đi từ gốc đến lá để hiểu một phân cấp, đưa ra quyết định hoặc tính giá trị của biểu thức.

## 1. Cây và thuật ngữ cơ bản

### 1.1. Cây vô hướng

Một cây là đồ thị vô hướng liên thông và không có chu trình. Với cây có \(n\) đỉnh:

\[
|E|=n-1.
\]

Giữa hai đỉnh bất kỳ của cây có đúng một đường đi đơn. Nếu tồn tại hai đường đi đơn khác nhau giữa cùng một cặp đỉnh, hợp của chúng sẽ chứa chu trình; nếu đồ thị không liên thông thì nó không phải cây.

### 1.2. Cây có gốc

Trong nhiều ứng dụng, ta chọn một đỉnh làm **gốc** (root). Khi đó các cạnh được diễn giải theo quan hệ từ cha đến con:

- **Nút gốc:** nút bắt đầu, không có cha.
- **Nút cha:** nút trực tiếp đứng trên một nút khác.
- **Nút con:** nút trực tiếp nằm dưới một nút khác.
- **Nút anh em:** các nút có cùng cha.
- **Nút lá:** nút không có con.
- **Nút trong:** nút có ít nhất một con.
- **Tổ tiên:** một nút nằm trên đường từ gốc đến một nút khác.
- **Hậu duệ:** một nút nằm trong cây con của một nút khác.

Mỗi nút khác gốc có đúng một cha. Một nút có thể có 0, 1 hoặc nhiều con, tùy loại cây.

### 1.3. Độ sâu và chiều cao

**Độ sâu** của một nút là số cạnh trên đường từ gốc đến nút đó. Gốc có độ sâu 0.

**Chiều cao** của một nút là số cạnh trên đường dài nhất từ nút đó đến một lá thuộc cây con của nó. Theo quy ước này, lá có chiều cao 0. Chiều cao của cây là chiều cao của gốc.

Một số tài liệu dùng quy ước đếm số nút thay vì số cạnh; khi so sánh công thức phải kiểm tra quy ước đang dùng.

### 1.4. Cây con và rừng

Cây con tại nút \(v\) gồm \(v\) và toàn bộ hậu duệ của nó, cùng các cạnh liên quan.

Một **rừng** là đồ thị không có chu trình, có thể gồm nhiều thành phần liên thông. Mỗi thành phần của rừng là một cây. Nếu một hệ thống có nhiều gốc độc lập, có thể mô hình hóa bằng rừng hoặc thêm một gốc giả để thu được một cây có gốc.

## 2. Vì sao cây phù hợp với mô hình phân cấp?

### 2.1. Đặc điểm của quan hệ phân cấp

Một quan hệ phân cấp thường có các đặc điểm:

- Có một đối tượng ở cấp cao nhất hoặc một số đối tượng gốc.
- Mỗi đối tượng con thuộc về một cha trực tiếp.
- Một cha có thể quản lý nhiều con.
- Quan hệ không tạo vòng lặp.
- Đường từ gốc đến một nút cho biết vị trí của nút trong hệ thống.

Đây chính là cấu trúc của cây có gốc.

### 2.2. Ví dụ: hệ thống thư mục

Một hệ thống thư mục có thể biểu diễn bằng cây:

~~~text
/
├── home
│   ├── an
│   │   ├── notes.txt
│   │   └── projects
│   └── binh
└── system
    ├── config
    └── logs
~~~

Gốc / là thư mục cao nhất. home và system là con của gốc. Tệp notes.txt là con của thư mục an.

Đường từ gốc đến notes.txt biểu diễn đường dẫn phân cấp:

\[
/\rightarrow home\rightarrow an\rightarrow notes.txt.
\]

### 2.3. Ví dụ: sơ đồ tổ chức

Trong một sơ đồ tổ chức đơn giản:

- Gốc là giám đốc.
- Các trưởng bộ phận là con trực tiếp.
- Nhân viên là hậu duệ ở các cấp dưới.

Đường từ gốc đến một nhân viên thể hiện chuỗi quản lý. Nếu một nhân viên có hai người quản lý trực tiếp độc lập, cấu trúc không còn là cây thuần túy; cần dùng đồ thị có hướng không chu trình (DAG) hoặc một mô hình quan hệ khác.

### 2.4. Ví dụ: danh mục phân loại

Danh mục sản phẩm có thể tổ chức:

\[
\text{Sản phẩm}
\rightarrow
\begin{cases}
\text{Điện tử}\\
\text{Gia dụng}\\
\text{Văn phòng}
\end{cases}
\]

Nhánh Điện tử có thể chia tiếp thành Máy tính, Điện thoại và Phụ kiện. Cây giúp tìm nhóm cha, nhóm con, đường dẫn phân loại và toàn bộ sản phẩm trong một nhánh.

Nếu một sản phẩm được xếp vào nhiều danh mục cha, mô hình cây có thể không còn phù hợp. Có thể dùng DAG hoặc mô hình nhiều quan hệ để tránh nhân bản cùng một thực thể.

## 3. Biểu diễn cây phân cấp

### 3.1. Danh sách con

Một cách biểu diễn phổ biến là lưu danh sách các nút con cho từng nút:

~~~python
tree = {
    "root": ["A", "B"],
    "A": ["C", "D"],
    "B": ["E"],
    "C": [],
    "D": [],
    "E": []
}
~~~

Ở đây root có hai con A và B; A có hai con C và D; B có con E.

### 3.2. Lưu cha của mỗi nút

Nếu thường xuyên cần tìm nút cha, có thể lưu ánh xạ:

~~~python
parent = {
    "A": "root",
    "B": "root",
    "C": "A",
    "D": "A",
    "E": "B"
}
~~~

Gốc không xuất hiện trong ánh xạ cha hoặc được gán giá trị None. Với một cây hợp lệ, mỗi nút khác gốc chỉ có một cha.

### 3.3. Nút và tham chiếu con

Có thể biểu diễn trực tiếp bằng các đối tượng nút:

~~~python
class Node:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children or []
~~~

Một nút giữ giá trị của nó và danh sách các nút con. Cách này thuận tiện khi cần duyệt đệ quy hoặc cập nhật một nhánh.

### 3.4. Chọn cách biểu diễn

| Cách biểu diễn | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Danh sách kề hoặc danh sách con | Cây có số con thay đổi | Dễ duyệt mọi con |
| Mảng cha | Cần truy vấn cha hoặc tổ tiên | Cần mã hóa các nút |
| Nút có tham chiếu con | Cấu trúc được thao tác đệ quy | Có thể cần quản lý bộ nhớ và tham chiếu |
| Mảng theo chỉ số | Cây nhị phân gần đầy hoặc biểu diễn heap | Một số vị trí có thể để trống |

## 4. Các tính chất đếm trong cây

### 4.1. Số cạnh

Với cây có \(n\) nút:

\[
|E|=n-1.
\]

Nếu một cấu trúc được cho là cây nhưng có ít hơn \(n-1\) cạnh thì nó không liên thông; nếu có nhiều hơn \(n-1\) cạnh thì nó có chu trình, với giả thiết là đồ thị vô hướng đơn hữu hạn.

### 4.2. Tổng bậc

Trong đồ thị vô hướng:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

Với cây có \(n\) nút:

\[
\sum_{v\in V}\deg(v)=2(n-1).
\]

Mỗi cạnh đóng góp 1 vào bậc của hai đầu mút.

### 4.3. Cây \(m\)-phân đầy đủ

Một cây \(m\)-phân đầy đủ là cây có gốc mà mỗi nút trong có đúng \(m\) con. Nếu \(I\) là số nút trong và \(L\) là số lá, thì:

\[
\boxed{L=(m-1)I+1.}
\]

Chứng minh bằng cách đếm cạnh theo hai cách:

- Mỗi nút trong có \(m\) cạnh nối đến con, nên có \(mI\) cạnh.
- Tổng số nút là \(I+L\), do đó số cạnh là \(I+L-1\).

Suy ra:

\[
mI=I+L-1
\quad\Longrightarrow\quad
L=(m-1)I+1.
\]

Với cây nhị phân đầy đủ, \(m=2\), nên:

\[
L=I+1.
\]

### 4.4. Cây nhị phân đầy đủ và cây nhị phân hoàn hảo

Hai thuật ngữ cần phân biệt:

- **Cây nhị phân đầy đủ theo nghĩa full:** mỗi nút có 0 hoặc đúng 2 con.
- **Cây nhị phân hoàn hảo (perfect):** mọi nút trong có đúng 2 con và tất cả lá nằm cùng một độ sâu.

Trong cây nhị phân hoàn hảo có chiều cao \(h\) tính theo số cạnh:

\[
|V|=2^{h+1}-1,\qquad L=2^h.
\]

Không nên dùng công thức của cây hoàn hảo cho mọi cây nhị phân.

## 5. Cây quyết định

### 5.1. Ý tưởng

Cây quyết định (decision tree) biểu diễn một chuỗi câu hỏi hoặc phép kiểm tra. Tại mỗi nút trong, hệ thống kiểm tra một điều kiện; nhánh đi tiếp phụ thuộc kết quả; nút lá chứa quyết định cuối cùng.

Một cây quyết định thường có:

- **Nút kiểm tra:** điều kiện hoặc thuộc tính được xét.
- **Nhánh:** kết quả có thể của phép kiểm tra.
- **Nút lá:** kết luận, hành động hoặc nhãn phân loại.
- **Đường đi:** chuỗi điều kiện dẫn từ gốc đến một kết quả.

### 5.2. Ví dụ phân loại số nguyên

Ta muốn phân loại số nguyên \(x\) thành ba nhóm:

- Âm nếu \(x<0\).
- Nhỏ nếu \(0\leq x<10\).
- Lớn nếu \(x\geq10\).

Cây quyết định:

~~~mermaid
flowchart TD
    A["x < 0?"] -->|Có| B["Âm"]
    A -->|Không| C["x < 10?"]
    C -->|Có| D["Nhỏ"]
    C -->|Không| E["Lớn"]
~~~

Mỗi đầu vào đi theo đúng một nhánh và kết thúc ở một lá.

### 5.3. Điều kiện trên một đường đi

Đường từ gốc đến lá là phép AND của tất cả điều kiện trên đường đó.

Ví dụ, đường đến lá Nhỏ có điều kiện:

\[
(x\geq0)\land(x<10).
\]

Đường đến lá Âm có điều kiện \(x<0\); đường đến lá Lớn có điều kiện \(x\geq10\).

Nếu cây quyết định được thiết kế đúng, các đường đến lá phải bao phủ miền đầu vào và không đưa một đầu vào xác định đến hai kết quả khác nhau.

### 5.4. Cây quyết định nhiều nhánh

Một phép kiểm tra không nhất thiết chỉ có hai kết quả. Ví dụ, kiểm tra ký tự có thể cho ba nhánh:

- Là chữ cái.
- Là chữ số.
- Là ký tự khác.

Khi đó nút có ba nhánh. Cây quyết định tổng quát không bắt buộc là cây nhị phân.

### 5.5. Cây quyết định cho quy trình nghiệp vụ

Một quy trình duyệt yêu cầu có thể kiểm tra:

1. Hồ sơ có đủ trường bắt buộc không?
2. Người gửi có quyền thực hiện không?
3. Giá trị yêu cầu có nằm trong hạn mức không?
4. Có cần phê duyệt bổ sung không?

Mỗi câu trả lời dẫn đến một nhánh. Lá có thể là Chấp thuận, Từ chối hoặc Chuyển cấp phê duyệt.

Khi mô hình hóa, phải bảo đảm mọi trường hợp hợp lệ và ngoại lệ đều có đường đi. Nếu có tình huống không được xử lý, cây đang thiếu nhánh hoặc đặc tả chưa đầy đủ.

## 6. Tính đúng đắn và chất lượng của cây quyết định

### 6.1. Bao phủ miền đầu vào

Các nhánh của một nút phải mô tả đầy đủ các kết quả có thể xảy ra. Với phép kiểm tra nhị phân \(P\), hai nhánh thường là:

\[
P,\qquad \neg P.
\]

Chúng bao phủ toàn bộ miền và không giao nhau.

Nếu dùng các khoảng số, cần kiểm tra dấu bằng ở biên. Chẳng hạn \(x<10\) và \(x>10\) bỏ sót \(x=10\); \(x\leq10\) và \(x\geq10\) lại giao nhau tại 10.

### 6.2. Tính xác định

Với một đầu vào, mỗi nút kiểm tra phải chọn được một nhánh duy nhất. Nếu hai nhánh cùng có thể được chọn hoặc không nhánh nào được chọn, cây chưa xác định hành vi.

### 6.3. Đúng kết luận ở lá

Mỗi lá phải có kết luận phù hợp với mọi đầu vào đi đến lá đó. Có thể chứng minh bằng cách:

1. Viết điều kiện đường đi.
2. Kết hợp các điều kiện để mô tả miền của lá.
3. Chứng minh mọi đầu vào trong miền đó thỏa kết luận gắn với lá.

### 6.4. Chiều sâu và số phép kiểm tra

Độ sâu của lá là số phép kiểm tra trên đường đi từ gốc đến lá. Nếu mỗi phép kiểm tra có chi phí như nhau, đường đi dài hơn cần nhiều phép kiểm tra hơn.

Các tiêu chí thường dùng:

- **Độ sâu lớn nhất:** số phép kiểm tra tệ nhất.
- **Độ sâu trung bình:** số phép kiểm tra kỳ vọng theo phân bố đầu vào.
- **Chi phí có trọng số:** tổng chi phí kiểm tra trên một đường đi.

Một cây cân bằng có thể giảm độ sâu lớn nhất, nhưng cây lệch vẫn có thể hợp lý nếu một số trường hợp xảy ra thường xuyên hơn và cần được xử lý nhanh.

### 6.5. Ví dụ về thứ tự kiểm tra

Giả sử kiểm tra A tốn 1 đơn vị và xuất hiện trong 90% trường hợp, còn kiểm tra B tốn 5 đơn vị và chỉ cần ở một nhánh. Đặt A trước có thể giảm chi phí trung bình nếu nó giúp loại sớm nhiều trường hợp.

Không thể chỉ nhìn số nút để kết luận cây nào tốt hơn. Cần xét xác suất đầu vào và chi phí của từng phép kiểm tra.

## 7. Cây quyết định trong phân loại dữ liệu

### 7.1. Thuộc tính và ngưỡng

Trong bài toán phân loại, mỗi nút có thể kiểm tra một thuộc tính:

\[
x_j\leq c,
\]

trong đó \(x_j\) là một đặc trưng và \(c\) là ngưỡng.

Ví dụ, một mô hình phân loại đơn giản có thể xét số lần đăng nhập thất bại, tuổi tài khoản hoặc lượng giao dịch. Mỗi nhánh giới hạn miền dữ liệu; lá chứa nhãn dự đoán.

### 7.2. Phân chia dữ liệu

Ở mỗi nút, dữ liệu được chia thành các nhóm theo kết quả phép kiểm tra. Một phép chia hữu ích thường làm các nhóm con đồng nhất hơn về nhãn.

Một số tiêu chí thường gặp trong học máy:

- Entropy.
- Information gain.
- Gini impurity.

Các tiêu chí này hỗ trợ chọn thuộc tính và ngưỡng, nhưng không thay thế việc kiểm tra chất lượng trên dữ liệu chưa dùng để huấn luyện.

### 7.3. Quá khớp

Nếu cây quá sâu, nó có thể ghi nhớ các chi tiết riêng của dữ liệu huấn luyện và dự đoán kém trên dữ liệu mới. Đây là hiện tượng quá khớp (overfitting).

Một số cách kiểm soát:

- Giới hạn độ sâu.
- Yêu cầu số mẫu tối thiểu ở nút.
- Cắt tỉa cây (pruning).
- Đánh giá trên tập kiểm tra độc lập.

### 7.4. Cây quyết định không đồng nghĩa với cây tìm kiếm

Cả hai đều có nút và nhánh, nhưng mục tiêu khác nhau:

- Cây quyết định mô tả các phép kiểm tra và kết luận.
- Cây tìm kiếm mô tả các trạng thái và hành động có thể dẫn đến trạng thái khác.

Trong một số bài toán, cây tìm kiếm có thể dùng các quyết định để sinh nhánh, nhưng không nên đồng nhất hai khái niệm.

## 8. Cây biểu thức toán học

### 8.1. Biểu thức như một cấu trúc cây

Một biểu thức toán học có thể được biểu diễn bằng cây trong đó:

- Nút lá chứa hằng số hoặc biến.
- Nút trong chứa toán tử.
- Con của một toán tử là các toán hạng của nó.

Ví dụ:

\[
a+b\cdot(c-d)
\]

có cây biểu thức:

~~~text
        +
       / \
      a   *
         / \
        b   -
           / \
          c   d
~~~

Nút + là gốc. Nút * là con phải của +; nút - là con phải của *. Cấu trúc cây thể hiện phép nhân được thực hiện trước phép cộng, còn phép trừ nằm trong ngoặc.

### 8.2. Toán tử có số lượng toán hạng khác nhau

Trong cây biểu thức:

- Toán tử hai ngôi như \(+\), \(-\), \(\times\), \(/\) thường có hai con.
- Toán tử một ngôi như phủ định \(-x\) có một con.
- Hàm có thể có một hoặc nhiều đối số; nút hàm có số con tương ứng với số đối số.

Do đó, cây biểu thức tổng quát không nhất thiết là cây nhị phân. Tuy nhiên, cây nhị phân rất phổ biến khi biểu thức chỉ có toán tử hai ngôi.

### 8.3. Thứ tự ưu tiên và tính kết hợp

Biểu thức văn bản cần tuân theo quy tắc ưu tiên:

- Ngoặc được xử lý trước.
- Nhân và chia thường ưu tiên hơn cộng và trừ.
- Các toán tử cùng mức ưu tiên thường có quy tắc kết hợp trái hoặc phải tùy toán tử.

Ví dụ:

\[
a-b-c
\]

thường được hiểu là:

\[
(a-b)-c,
\]

không phải \(a-(b-c)\). Hai cây biểu thức này khác nhau và có thể cho kết quả khác.

### 8.4. Cây cú pháp và cây biểu thức

Cây cú pháp trừu tượng (Abstract Syntax Tree, AST) biểu diễn cấu trúc cú pháp của chương trình hoặc biểu thức, thường bỏ các ký hiệu không cần cho ý nghĩa như dấu ngoặc dư hoặc dấu phân cách.

Ví dụ, biểu thức:

\[
(a+b)\times c
\]

có thể được biểu diễn bằng nút nhân ở gốc, hai con là nút cộng và biến \(c\). AST là cấu trúc quan trọng trong trình biên dịch, bộ phân tích cú pháp và công cụ phân tích mã.

## 9. Duyệt cây biểu thức

Với cây nhị phân, ba kiểu duyệt cơ bản tạo ra các thứ tự khác nhau.

### 9.1. Duyệt trước (preorder)

Thứ tự:

1. Thăm nút gốc.
2. Duyệt cây con trái.
3. Duyệt cây con phải.

Với cây \(a+(b\cdot(c-d))\), thứ tự preorder là:

~~~text
+ a * b - c d
~~~

Đây là biểu thức tiền tố (prefix).

### 9.2. Duyệt giữa (inorder)

Thứ tự:

1. Duyệt cây con trái.
2. Thăm nút gốc.
3. Duyệt cây con phải.

Với cây nhị phân toán tử, inorder tạo cách viết trung tố. Với cây đang xét, cách viết có ngoặc giữ nguyên cấu trúc là:

~~~text
a + b * (c - d)
~~~

Tuy nhiên, nếu bỏ ngoặc không đúng cách, biểu thức in ra có thể thay đổi cấu trúc. Khi xuất biểu thức, cần thêm ngoặc theo độ ưu tiên và tính kết hợp; cách đơn giản an toàn là đặt ngoặc quanh mọi nút toán tử.

### 9.3. Duyệt sau (postorder)

Thứ tự:

1. Duyệt cây con trái.
2. Duyệt cây con phải.
3. Thăm nút gốc.

Với cây trên, thứ tự postorder là:

~~~text
a b c d - * +
~~~

Đây là biểu thức hậu tố (postfix), có thể tính bằng ngăn xếp mà không cần dấu ngoặc.

### 9.4. So sánh ba thứ tự

| Cách duyệt | Thứ tự | Dạng biểu thức |
|---|---|---|
| Preorder | Gốc, trái, phải | Prefix |
| Inorder | Trái, gốc, phải | Infix |
| Postorder | Trái, phải, gốc | Postfix |

Các thứ tự duyệt đều xử lý mỗi nút đúng một lần, nên thời gian là \(O(n)\) với cây có \(n\) nút.

## 10. Tính giá trị biểu thức bằng cây

### 10.1. Quy tắc đánh giá đệ quy

Để tính giá trị một cây biểu thức:

1. Nếu nút là lá chứa hằng số, trả về giá trị đó.
2. Nếu nút là toán tử, tính đệ quy các cây con.
3. Áp dụng toán tử lên kết quả của các cây con.

Với nút \(+\):

\[
\operatorname{eval}(+(L,R))
=\operatorname{eval}(L)+\operatorname{eval}(R).
\]

Với nút nhân:

\[
\operatorname{eval}(\times(L,R))
=\operatorname{eval}(L)\cdot\operatorname{eval}(R).
\]

### 10.2. Ví dụ

Xét:

\[
3+4\cdot(8-2).
\]

Tính từ các nút con:

\[
8-2=6,
\]

\[
4\cdot6=24,
\]

\[
3+24=27.
\]

Cây biểu thức giữ đúng thứ tự phép toán mà không cần dựa vào việc phân tích lại chuỗi ở mỗi bước.

### 10.3. Cài đặt Python

~~~python
class Expr:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


def evaluate(node):
    if node.left is None and node.right is None:
        return node.value

    a = evaluate(node.left)
    b = evaluate(node.right)

    if node.value == "+":
        return a + b
    if node.value == "-":
        return a - b
    if node.value == "*":
        return a * b
    if node.value == "/":
        if b == 0:
            raise ZeroDivisionError("division by zero")
        return a / b

    raise ValueError("unsupported operator")


tree = Expr(
    "+",
    Expr(3),
    Expr("*", Expr(4), Expr("-", Expr(8), Expr(2)))
)

print(evaluate(tree))  # 27
~~~

Ví dụ trên minh họa toán tử hai ngôi. Một bộ đánh giá tổng quát cần kiểm tra cấu trúc nút, kiểu toán hạng, số lượng con, chia cho 0 và các phép toán được hỗ trợ.

### 10.4. Độ phức tạp

Nếu mỗi nút được xử lý một lần và mỗi phép toán có chi phí \(O(1)\), đánh giá cây có \(n\) nút cần:

\[
T(n)=O(n).
\]

Đệ quy dùng ngăn xếp có độ sâu tối đa bằng chiều cao cây \(h\), nên bộ nhớ phụ là \(O(h)\). Với cây cân bằng, \(h=O(\log n)\); với cây lệch, \(h=O(n)\).

## 11. Chuyển biểu thức giữa các dạng

### 11.1. Từ cây sang hậu tố

Duyệt postorder tạo biểu thức hậu tố. Ví dụ:

\[
(3+4)\times2
\]

có hậu tố:

~~~text
3 4 + 2 *
~~~

### 11.2. Tính hậu tố bằng ngăn xếp

Đọc từng token từ trái sang phải:

- Nếu là toán hạng, đẩy vào ngăn xếp.
- Nếu là toán tử hai ngôi, lấy hai toán hạng trên cùng, thực hiện phép toán và đẩy kết quả.
- Kết thúc, ngăn xếp phải có đúng một giá trị.

Ví dụ:

~~~text
3 4 + 2 *
~~~

Diễn biến:

1. Đẩy 3, đẩy 4.
2. Gặp +: lấy 4 và 3, tính 7, đẩy 7.
3. Đẩy 2.
4. Gặp *: lấy 2 và 7, tính 14, đẩy 14.

Thời gian tính là \(O(n)\) theo số token và bộ nhớ ngăn xếp tối đa \(O(n)\).

### 11.3. Từ cây sang tiền tố

Duyệt preorder tạo biểu thức tiền tố. Ví dụ:

\[
(3+4)\times2
\]

có tiền tố:

~~~text
* + 3 4 2
~~~

### 11.4. Xuất dạng trung tố an toàn

Khi xuất dạng trung tố từ cây, cách đơn giản là thêm ngoặc quanh mỗi nút toán tử:

\[
((3+4)\times2).
\]

Đây là cách biểu diễn không mơ hồ. Nếu muốn bỏ bớt ngoặc, bộ xuất phải xét:

- Độ ưu tiên của toán tử con và cha.
- Vị trí con trái hay con phải.
- Tính kết hợp của toán tử.
- Những toán tử không kết hợp như phép trừ hoặc phép chia.

Ví dụ:

\[
a-(b-c)
\]

không thể viết thành \(a-b-c\), vì biểu thức sau thường được phân tích thành \((a-b)-c\).

## 12. Phân tích cú pháp biểu thức thành cây

### 12.1. Từ chuỗi sang cấu trúc

Một chuỗi như:

~~~text
a + b * (c - d)
~~~

cần được phân tích thành các token, nhận biết dấu ngoặc và độ ưu tiên, rồi tạo cây biểu thức.

Quá trình thường gồm:

1. **Lexing:** tách chuỗi thành token như tên biến, số, toán tử và dấu ngoặc.
2. **Parsing:** áp dụng ngữ pháp để xác định cấu trúc lồng nhau.
3. **AST construction:** tạo nút cho toán hạng và toán tử.
4. **Semantic checking:** kiểm tra kiểu, số lượng đối số và các ràng buộc ngữ nghĩa.

### 12.2. Ngữ pháp đơn giản

Một ngữ pháp biểu thức có thể tách mức ưu tiên:

~~~text
Expr   -> Expr + Term | Expr - Term | Term
Term   -> Term * Atom | Term / Atom | Atom
Atom   -> NUMBER | NAME | ( Expr )
~~~

Trong ngữ pháp này, phép nhân và chia nằm ở mức Term, nên được nhóm trước phép cộng và trừ ở mức Expr. Ngữ pháp thực tế có thể được viết lại để tránh đệ quy trái tùy bộ phân tích cú pháp.

### 12.3. Vì sao cần AST?

AST giúp:

- Kiểm tra biểu thức mà không phải xử lý lại chuỗi.
- Tối ưu biểu thức.
- Tính toán hoặc sinh mã.
- Phát hiện lỗi cú pháp và lỗi kiểu.
- Phân tích phụ thuộc giữa các toán hạng.

Trình biên dịch thường biến mã nguồn thành AST hoặc một cấu trúc trung gian khác trước khi sinh mã máy.

## 13. Cây và đồ thị không phải lúc nào cũng thay thế được nhau

### 13.1. Một cha duy nhất

Trong cây có gốc, mỗi nút khác gốc có đúng một cha. Nếu một đối tượng có nhiều cha, cấu trúc có thể cần DAG.

Ví dụ, một thư viện dùng chung bởi nhiều ứng dụng có thể có nhiều nút cha trong đồ thị phụ thuộc. Sao chép thư viện thành nhiều nút cây có thể làm mất danh tính chung của nó.

### 13.2. Không có chu trình

Cây không có chu trình. Nếu một hệ thống có tham chiếu vòng, chẳng hạn hai đối tượng trỏ đến nhau, mô hình cây thuần túy không thể biểu diễn nguyên trạng.

### 13.3. Cây biểu thức và DAG biểu thức

Trong cây biểu thức, mỗi lần xuất hiện của một biểu thức con thường có một nút riêng. Nếu cùng một biểu thức con được dùng nhiều lần, ta có thể chia sẻ nút đó bằng DAG (Directed Acyclic Graph).

Ví dụ:

\[
(a+b)\times(a+b)
\]

có thể là cây với hai bản sao của nút \(a+b\), hoặc DAG dùng chung một nút cộng cho cả hai đầu vào của phép nhân.

DAG tiết kiệm bộ nhớ và có thể tránh tính lại biểu thức con, nhưng cần xử lý việc một nút có nhiều nút cha. Nếu có phụ thuộc vòng thực sự, DAG cũng không còn phù hợp; phải dùng đồ thị tổng quát và cơ chế xử lý chu trình.

## 14. Duyệt cây phân cấp

### 14.1. Duyệt theo chiều sâu

DFS đi sâu theo một nhánh trước khi quay lui. Với cây có thứ tự con, ta có thể thăm:

- Preorder: nút trước các cây con.
- Postorder: nút sau các cây con.

Preorder phù hợp để sao chép cấu trúc hoặc hiển thị đường dẫn từ cha đến con. Postorder phù hợp khi cần xử lý con trước cha, chẳng hạn tính tổng kích thước thư mục.

### 14.2. Duyệt theo chiều rộng

BFS thăm các nút theo từng mức từ gốc:

~~~python
from collections import deque

def breadth_first(root):
    if root is None:
        return

    queue = deque([root])
    while queue:
        node = queue.popleft()
        print(node.value)
        for child in node.children:
            queue.append(child)
~~~

BFS hữu ích khi cần tìm nút gần gốc nhất thỏa điều kiện hoặc hiển thị cây theo từng tầng.

### 14.3. Độ phức tạp duyệt

Với cây có \(n\) nút:

- DFS thăm mỗi nút và cạnh hữu hạn lần: \(O(n)\).
- BFS cũng thăm mỗi nút và cạnh hữu hạn lần: \(O(n)\).
- Bộ nhớ phụ DFS thường \(O(h)\) cho ngăn xếp đệ quy, ngoài cấu trúc cây.
- BFS có thể cần \(O(w)\), với \(w\) là số nút lớn nhất ở một mức; trường hợp xấu có thể là \(O(n)\).

## 15. Chứng minh tính chất bằng quy nạp cấu trúc

### 15.1. Ý tưởng

Cây được xây từ trường hợp cơ sở và quy tắc tạo nút mới. Vì vậy, ta có thể chứng minh tính chất bằng quy nạp cấu trúc:

1. Chứng minh tính chất đúng cho cây rỗng hoặc nút lá.
2. Giả sử tính chất đúng cho các cây con.
3. Chứng minh tính chất vẫn đúng khi tạo nút cha từ các cây con.

### 15.2. Ví dụ: số cạnh bằng số nút trừ một

Xét cây có gốc được tạo bằng một nút gốc nối với \(k\) cây con \(T_1,\ldots,T_k\). Gọi \(n_i\) là số nút của \(T_i\).

Theo giả thiết quy nạp, mỗi cây con có \(n_i-1\) cạnh. Cây mới có:

- Một nút gốc.
- Tổng cộng \(\sum_i n_i\) nút từ các cây con.
- Tổng cạnh trong cây con là \(\sum_i(n_i-1)\).
- Thêm \(k\) cạnh nối gốc với gốc của từng cây con không rỗng.

Số nút:

\[
n=1+\sum_{i=1}^{k}n_i.
\]

Số cạnh:

\[
\sum_{i=1}^{k}(n_i-1)+k
=\sum_{i=1}^{k}n_i
=n-1.
\]

Trường hợp cây chỉ có một nút cũng thỏa vì có 0 cạnh. Vậy tính chất đúng cho mọi cây hữu hạn được xây theo quy tắc.

### 15.3. Ví dụ: đánh giá biểu thức luôn trả về một giá trị

Với ngữ pháp biểu thức số học gồm hằng số và toán tử hai ngôi:

- Cơ sở: hằng số có một giá trị xác định.
- Bước cấu trúc: nếu hai biểu thức con có giá trị xác định và phép toán được định nghĩa trên hai giá trị đó, nút cha cũng có giá trị xác định.

Do đó, mọi biểu thức được xây hợp lệ theo ngữ pháp đều có giá trị, với giả thiết không có phép toán lỗi như chia cho 0.

## 16. Lựa chọn cây cho bài toán thực tế

| Câu hỏi | Mô hình phù hợp | Lý do |
|---|---|---|
| Đối tượng thuộc cấp nào và ai quản lý nó? | Cây có gốc | Mỗi nút có một cha |
| Tệp nằm trong thư mục nào? | Cây thư mục | Quan hệ chứa lồng nhau |
| Quyết định nào dẫn đến kết quả nào? | Cây quyết định | Nút kiểm tra, nhánh kết quả, lá kết luận |
| Biểu thức được nhóm theo toán tử ra sao? | Cây biểu thức | Nút toán tử có các toán hạng con |
| Một thành phần được nhiều thành phần khác dùng chung? | DAG hoặc đồ thị | Nút có thể có nhiều cha |
| Có nhiều hệ phân cấp độc lập? | Rừng hoặc cây với gốc giả | Nhiều gốc |
| Có quan hệ vòng? | Đồ thị tổng quát | Cây không biểu diễn chu trình |

Trước khi chọn cây, hãy xác nhận quan hệ thực sự có tính phân cấp và không có nhiều cha hay chu trình.

## 17. Những lỗi thường gặp

- **Nhầm cây với mọi đồ thị liên thông:** đồ thị liên thông có chu trình chưa phải cây.
- **Cho phép một nút có hai cha trong cây có gốc:** điều này làm mất tính chất phân cấp cây; hãy xem xét DAG.
- **Nhầm độ sâu với chiều cao:** độ sâu đo từ gốc xuống; chiều cao đo từ nút đến lá xa nhất.
- **Dùng công thức cây nhị phân hoàn hảo cho mọi cây nhị phân:** các công thức đếm phụ thuộc đúng loại cây.
- **Không định nghĩa ý nghĩa nhánh trong cây quyết định:** điều kiện không rõ có thể bỏ sót hoặc chồng lấn đầu vào.
- **Bỏ qua trường hợp biên ở phép so sánh:** các điều kiện \(x<10\) và \(x>10\) bỏ sót \(x=10\).
- **Bỏ ngoặc khi xuất biểu thức:** có thể thay đổi thứ tự ưu tiên hoặc tính kết hợp.
- **Đảo thứ tự hai toán hạng:** phép trừ và phép chia không giao hoán.
- **Đánh giá toán tử trước khi tính cây con:** phải có giá trị toán hạng trước khi áp dụng toán tử.
- **Giả định cây quyết định cân bằng luôn tốt nhất:** cần xét phân bố đầu vào và chi phí kiểm tra.
- **Không kiểm tra chia cho 0 hoặc kiểu dữ liệu:** cây cú pháp hợp lệ chưa bảo đảm phép tính hợp lệ.
- **Bỏ qua nút dùng chung:** nếu nhiều biểu thức cùng tham chiếu một nút, cấu trúc có thể là DAG chứ không còn cây.

## 18. Tự kiểm tra

1. Cây vô hướng được định nghĩa bằng hai tính chất nào?
2. Trong cây có gốc, mỗi nút khác gốc có bao nhiêu cha?
3. Phân biệt độ sâu và chiều cao của một nút.
4. Vì sao hệ thống thư mục thường được mô hình hóa bằng cây?
5. Cây quyết định gồm những loại nút và cạnh nào?
6. Điều kiện trên một đường từ gốc đến lá được diễn giải như thế nào?
7. Vì sao các nhánh của một phép kiểm tra phải bao phủ miền đầu vào?
8. Cây biểu thức dùng nút lá và nút trong để biểu diễn điều gì?
9. Preorder, inorder và postorder tạo ra các dạng biểu thức nào?
10. Vì sao biểu thức \(a-(b-c)\) không thể tùy ý viết thành \(a-b-c\)?
11. Đánh giá một cây biểu thức có \(n\) nút cần bao nhiêu thời gian nếu mỗi phép toán có chi phí hằng số?
12. Khi nào nên dùng DAG thay cho cây?

**Gợi ý trả lời:**

1. Đồ thị liên thông và không có chu trình.
2. Đúng một cha.
3. Độ sâu đếm cạnh từ gốc đến nút; chiều cao đếm cạnh trên đường dài nhất từ nút đến lá.
4. Vì mỗi tệp hoặc thư mục có một thư mục cha trực tiếp và quan hệ chứa tạo thành phân cấp không chu trình.
5. Nút trong chứa phép kiểm tra, nhánh biểu diễn kết quả, lá chứa quyết định.
6. Là phép AND của tất cả điều kiện trên đường.
7. Để mọi đầu vào đều có đường xử lý; đồng thời cần tránh các nhánh chồng lấn nếu quyết định phải duy nhất.
8. Lá chứa hằng số/biến; nút trong chứa toán tử hoặc hàm.
9. Preorder tạo prefix, inorder tạo infix, postorder tạo postfix.
10. Vì phép trừ không kết hợp; hai cách đặt ngoặc có thể cho kết quả khác.
11. \(O(n)\), vì mỗi nút được xử lý một lần.
12. Khi một thành phần con được nhiều nút cha dùng chung và cần biểu diễn danh tính dùng chung hoặc tránh tính lặp.

## 19. Kết nối với các chủ đề tiếp theo

Cây cung cấp cấu trúc tự nhiên để mô hình hóa phân cấp, quá trình lựa chọn và biểu thức. Cây có gốc cho biết quan hệ cha–con; cây quyết định biến chuỗi điều kiện thành đường đi đến kết luận; cây biểu thức giữ nguyên cấu trúc toán tử và toán hạng để phân tích hoặc tính toán.

Khi triển khai, duyệt DFS, BFS, quy nạp cấu trúc và đánh giá đệ quy là các công cụ cốt lõi. Hãy kiểm tra tính chất một cha, không chu trình, độ bao phủ của nhánh và thứ tự ưu tiên toán tử. Nếu dữ liệu có nhiều cha hoặc cần chia sẻ nút, cân nhắc DAG; nếu có quan hệ vòng, dùng đồ thị tổng quát phù hợp hơn.
