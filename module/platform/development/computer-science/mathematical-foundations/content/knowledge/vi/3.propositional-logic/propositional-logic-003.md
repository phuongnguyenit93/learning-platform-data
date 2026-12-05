# Phép kéo theo và sự khác biệt với quan hệ nhân quả

Trong logic mệnh đề, phép kéo theo diễn tả một điều kiện đúng sai giữa hai mệnh đề: khi mệnh đề điều kiện đúng thì mệnh đề kết luận cũng phải đúng. Ký hiệu thường dùng là `P → Q`, đọc là “nếu `P` thì `Q`”. Phép kéo theo là một phép nối logic có định nghĩa chính xác bằng bảng chân trị.

Trong ngôn ngữ đời thường, câu “nếu `P` thì `Q`” đôi khi còn gợi ý rằng `P` tạo ra `Q`, xảy ra trước `Q`, hoặc giải thích vì sao `Q` xuất hiện. Những ý nghĩa đó thuộc về quan hệ nhân quả và cần thêm thông tin về cơ chế, điều kiện nền hoặc bằng chứng thực nghiệm. **Phép kéo theo logic tự nó chỉ ràng buộc giá trị chân lý của hai mệnh đề; nó không khẳng định `P` gây ra `Q`.**

Phân biệt hai khái niệm này giúp lập luận chính xác khi chứng minh tính đúng đắn của chương trình, viết điều kiện, đọc đặc tả và mô hình hóa vấn đề bằng logic.

## 1. Mệnh đề và phép kéo theo

Mệnh đề là một phát biểu có giá trị chân lý xác định: đúng hoặc sai. Ví dụ:

- `P`: “Số nguyên `n` chia hết cho 4”.
- `Q`: “Số nguyên `n` chia hết cho 2”.

Phép kéo theo `P → Q` là mệnh đề ghép, được đọc là “nếu `P` thì `Q`”. Trong ví dụ trên, phát biểu có nghĩa: nếu `n` chia hết cho 4 thì `n` chia hết cho 2.

Trong logic mệnh đề cổ điển, `P → Q` chỉ sai trong trường hợp `P` đúng nhưng `Q` sai. Ba trường hợp còn lại đều làm phép kéo theo đúng.

| `P` | `Q` | `P → Q` |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Có thể đọc bảng theo cách sau: phép kéo theo cấm trường hợp điều kiện `P` được thỏa mãn nhưng kết luận `Q` không được thỏa mãn. Nó không yêu cầu `P` phải đúng trong mọi trường hợp, cũng không yêu cầu `Q` chỉ đúng khi `P` đúng.

### Vì sao `P` sai thì `P → Q` đúng?

Đây là điểm dễ gây ngạc nhiên. Hãy xem `P` là “`n` chia hết cho 4” và `Q` là “`n` chia hết cho 2”. Với `n = 3`, cả `P` lẫn `Q` đều sai. Tuy nhiên, phát biểu “nếu `n` chia hết cho 4 thì `n` chia hết cho 2” không bị trường hợp `n = 3` vi phạm: `n = 3` không thỏa điều kiện chia hết cho 4, nên không tạo ra một phản ví dụ cho quy tắc.

Một phản ví dụ phải có `P` đúng và `Q` sai. Chẳng hạn, nếu tìm được một số nguyên chia hết cho 4 nhưng không chia hết cho 2 thì mệnh đề kéo theo sẽ sai. Không có số như vậy, nên mệnh đề tổng quát đúng.

Khi một phép kéo theo đúng chỉ vì tiền đề sai, ta gọi đó là **đúng rỗng** (*vacuous truth*). Đây không phải một ngoại lệ tùy tiện; nó là hệ quả trực tiếp của định nghĩa bảng chân trị.

## 2. Định nghĩa tương đương và cách kiểm tra

Phép kéo theo có thể được viết lại bằng phép phủ định và phép tuyển:

\[
P\rightarrow Q\ \equiv\ \neg P\lor Q.
\]

Nghĩa là “nếu `P` thì `Q`” tương đương với “`P` sai hoặc `Q` đúng”. Hai vế có cùng giá trị chân lý trong mọi cách gán giá trị cho `P` và `Q`.

| `P` | `Q` | `¬P` | `¬P ∨ Q` | `P → Q` |
|---|---|---|---|---|
| Đúng | Đúng | Sai | Đúng | Đúng |
| Đúng | Sai | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng | Đúng |

Đẳng thức này hữu ích khi biến một điều kiện thành biểu thức Boolean trong chương trình, hoặc khi biến đổi công thức để chứng minh.

Ví dụ, nếu muốn kiểm tra quy tắc “người dùng là quản trị viên thì phải có vai trò quản trị”, đặt:

- `P`: người dùng là quản trị viên.
- `Q`: người dùng có vai trò quản trị.

Điều kiện logic cần kiểm tra là `P → Q`, tương đương `!P || Q`. Nếu `P` đúng mà `Q` sai thì quy tắc bị vi phạm. Nếu `P` sai, quy tắc kéo theo vẫn đúng; điều đó không có nghĩa người dùng được cấp quyền quản trị, mà chỉ có nghĩa mệnh đề điều kiện này không áp đặt yêu cầu lên trường hợp ấy.

## 3. Điều kiện cần và điều kiện đủ

Phép kéo theo cho phép diễn đạt chính xác hai cách nói “đủ” và “cần”.

Nếu `P → Q` đúng, thì:

- `P` là **điều kiện đủ** để có `Q`: chỉ cần `P` đúng là bảo đảm `Q` đúng.
- `Q` là **điều kiện cần** của `P`: không thể có `P` đúng mà `Q` sai.

Xét phát biểu “một số nguyên chia hết cho 4 thì chia hết cho 2”. Đặt `P` là “chia hết cho 4”, `Q` là “chia hết cho 2”. Khi đó:

- Chia hết cho 4 là điều kiện đủ để chia hết cho 2.
- Chia hết cho 2 là điều kiện cần để chia hết cho 4.

Điều này không nói rằng chia hết cho 2 là đủ để chia hết cho 4. Số `6` chia hết cho 2 nhưng không chia hết cho 4.

Một mẹo đọc câu điều kiện là xác định rõ mệnh đề đứng sau chữ “nếu” và mệnh đề đứng sau chữ “thì”. Với `P → Q`, `P` nằm ở vế điều kiện và `Q` ở vế kết luận. Không đảo hai vế chỉ vì câu tiếng Việt có thể được diễn đạt theo nhiều cách.

## 4. Đảo, nghịch và phản đảo

Từ `P → Q`, ta có thể tạo ba mệnh đề liên quan. Chúng không có cùng ý nghĩa và không phải mệnh đề nào cũng tương đương với ban đầu.

| Tên | Công thức | Quan hệ với `P → Q` |
|---|---|---|
| Kéo theo ban đầu | `P → Q` | Mệnh đề gốc |
| Mệnh đề đảo | `Q → P` | Không tương đương nói chung |
| Mệnh đề nghịch | `¬P → ¬Q` | Không tương đương nói chung |
| Mệnh đề phản đảo | `¬Q → ¬P` | Tương đương với mệnh đề gốc |

Ví dụ với `P`: “`n` chia hết cho 4” và `Q`: “`n` chia hết cho 2”:

- Mệnh đề gốc: nếu `n` chia hết cho 4 thì `n` chia hết cho 2. Đúng.
- Mệnh đề đảo: nếu `n` chia hết cho 2 thì `n` chia hết cho 4. Sai, vì `n = 6` là phản ví dụ.
- Mệnh đề nghịch: nếu `n` không chia hết cho 4 thì `n` không chia hết cho 2. Sai, cũng vì `n = 6`.
- Mệnh đề phản đảo: nếu `n` không chia hết cho 2 thì `n` không chia hết cho 4. Đúng.

Mệnh đề gốc và phản đảo tương đương vì:

\[
P\rightarrow Q\ \equiv\ \neg Q\rightarrow\neg P.
\]

Do đó, muốn chứng minh `P → Q`, ta có thể chứng minh rằng `¬Q → ¬P`. Cách này thường thuận tiện khi giả sử kết luận sai rồi suy ra điều kiện cũng phải sai.

Không được suy ra `Q → P` chỉ từ `P → Q`. Việc khẳng định kết luận rồi kết luận ngược lại điều kiện là lỗi **khẳng định hệ quả**. Tương tự, từ `P → Q` và `¬P` không thể suy ra `¬Q`; đó là lỗi **phủ định tiền đề**.

## 5. Các quy tắc suy luận hợp lệ

Phép kéo theo thường xuất hiện trong các quy tắc suy luận. Hai quy tắc quan trọng là:

**Modus ponens (khẳng định tiền đề):**

\[
P\rightarrow Q,\quad P\quad\therefore Q.
\]

Nếu biết “nếu trời mưa thì mặt đường ướt” và biết “trời mưa”, ta có thể suy ra “mặt đường ướt” theo quy tắc đã giả định.

**Modus tollens (phủ định hệ quả):**

\[
P\rightarrow Q,\quad \neg Q\quad\therefore\neg P.
\]

Nếu biết “nếu một số nguyên chia hết cho 4 thì nó chia hết cho 2” và biết số đó không chia hết cho 2, ta suy ra số đó không chia hết cho 4.

Hai dạng suy luận không hợp lệ thường gặp:

**Khẳng định hệ quả:**

\[
P\rightarrow Q,\quad Q\quad\therefore P.
\]

Kết luận này không hợp lệ vì `Q` có thể đúng do một nguyên nhân hoặc điều kiện khác. Mặt đường ướt không chứng minh rằng trời mưa; có thể có người tưới nước.

**Phủ định tiền đề:**

\[
P\rightarrow Q,\quad \neg P\quad\therefore\neg Q.
\]

Kết luận này cũng không hợp lệ. Nếu trời không mưa, mặt đường vẫn có thể ướt do được tưới nước.

Các quy tắc suy luận nói về việc kết luận có được bảo đảm bởi các tiền đề hay không. Chúng không cung cấp một lời giải thích nhân quả cho hiện tượng.

## 6. Phép kéo theo logic không phải quan hệ nhân quả

Hai khái niệm có thể xuất hiện trong cùng một câu ngôn ngữ tự nhiên nhưng trả lời hai câu hỏi khác nhau.

**Phép kéo theo logic** trả lời: có trường hợp nào `P` đúng mà `Q` sai không? Nếu không, `P → Q` đúng. Nó được xác định hoàn toàn bằng giá trị chân lý của `P` và `Q`.

**Quan hệ nhân quả** trả lời một câu hỏi về việc một sự kiện, hành động hoặc yếu tố có tạo ra sự thay đổi ở yếu tố khác hay không. Để lập luận nhân quả, ta thường cần xem xét cơ chế, thứ tự thời gian, điều kiện nền, các yếu tố gây nhiễu và bằng chứng từ quan sát hoặc can thiệp. Quan hệ nhân quả có thể mang tính xác suất thay vì bảo đảm kết quả trong mọi trường hợp.

Ví dụ về công tắc và bóng đèn:

- Mệnh đề `P`: “Công tắc được bật”.
- Mệnh đề `Q`: “Bóng đèn sáng”.

Ta có thể mô tả một quy tắc kỹ thuật lý tưởng `P → Q` khi đã giả định nguồn điện hoạt động, bóng đèn còn tốt, dây dẫn được nối đúng và không có lỗi khác. Nhưng bản thân ký hiệu `P → Q` không nêu cơ chế dòng điện, cũng không nói công tắc là nguyên nhân duy nhất khiến bóng đèn sáng. Trong hệ thống thực tế, bóng đèn có thể sáng do một mạch khác; hoặc công tắc bật nhưng bóng không sáng vì mất điện.

Ngược lại, một quan hệ nhân quả có thể không tạo thành phép kéo theo tất định. Chẳng hạn, một yếu tố có thể làm tăng xác suất xảy ra kết quả nhưng không bảo đảm kết quả xuất hiện trong mọi trường hợp. Khi đó, câu “nếu có yếu tố `P` thì chắc chắn có `Q`” không diễn tả đúng quan hệ xác suất ấy.

### Những điều phép kéo theo không khẳng định

Từ việc `P → Q` đúng, không thể tự động kết luận rằng:

- `P` thực sự đã xảy ra hoặc luôn xảy ra.
- `Q` thực sự đã xảy ra trong một tình huống cụ thể.
- `P` xảy ra trước `Q`.
- `P` tạo ra, gây ra hoặc giải thích `Q`.
- `P` là nguyên nhân duy nhất hoặc cần thiết để có `Q`.
- `Q → P` cũng đúng.

Đặc biệt, nếu `P` sai thì `P → Q` vẫn đúng theo định nghĩa, kể cả khi `Q` sai. Điều này cho thấy phép kéo theo không phải một mô hình giải thích cơ chế thế giới.

## 7. Cách đọc câu “nếu... thì...” trong ngôn ngữ tự nhiên

Trong hội thoại, từ “nếu” có thể mang nhiều sắc thái. Khi chuyển một câu thành công thức logic, cần xác định chính xác người nói muốn diễn đạt điều gì.

| Cách dùng trong ngôn ngữ | Ý nghĩa thường được nhấn mạnh | Điều cần làm rõ khi mô hình hóa |
|---|---|---|
| Quy tắc toán học: “Nếu chia hết cho 4 thì chia hết cho 2” | Quan hệ kéo theo tất định | Xác định miền số và định nghĩa phép chia hết |
| Quy tắc hệ thống: “Nếu tài khoản bị khóa thì không cho đăng nhập” | Điều kiện và chính sách | Xác định trạng thái, ngoại lệ và phạm vi áp dụng |
| Quan hệ cơ chế: “Nếu bật công tắc thì đèn sáng” | Hành động được cho là tạo ra kết quả | Nêu điều kiện nền và cơ chế vật lý |
| Điều kiện giả định: “Nếu đầu vào lớn hơn 0 thì...” | Xem xét một trường hợp giả định | Phân biệt giả thiết của lập luận với sự kiện đã xảy ra |

Một câu có thể đồng thời chứa quy tắc và hàm ý nhân quả. Khi cần lập luận hình thức, hãy tách chúng ra: viết phần điều kiện đúng sai thành công thức logic; mô tả cơ chế hoặc quan hệ nhân quả bằng mô hình thích hợp và các giả định bổ sung.

## 8. Ứng dụng trong khoa học máy tính

Logic mệnh đề là nền tảng để viết điều kiện chương trình, đặc tả hành vi, chứng minh thuật toán và kiểm tra các quy tắc.

### Điều kiện Boolean trong chương trình

Trong Java, phép kéo theo có thể được tính bằng biểu thức `!p || q`:

```java
static boolean implies(boolean p, boolean q) {
    return !p || q;
}

public static void main(String[] args) {
    System.out.println(implies(true, false));  // false
    System.out.println(implies(false, false)); // true
}
```

Hàm này hiện thực đúng bảng chân trị của phép kéo theo cổ điển. Kết quả `true` ở trường hợp `p = false` thể hiện đúng rỗng, không có nghĩa chương trình đã xác nhận `q` đúng.

Khi đọc một điều kiện như:

```java
if (isAdmin) {
    requireAdminRole();
}
```

ta có thể hiểu quy tắc cần bảo đảm là `isAdmin → hasAdminRole` tại trạng thái cần kiểm tra. Câu lệnh `if` chỉ chạy phần thân khi điều kiện đúng; nó không tự chứng minh rằng mọi đường đi của chương trình đều duy trì được quy tắc. Muốn xác nhận điều đó, cần xem các thao tác cập nhật trạng thái và mọi nhánh có thể dẫn tới trạng thái liên quan.

### Đặc tả tiền điều kiện và hậu điều kiện

Trong lập luận về chương trình, ta thường mô tả một lệnh `C` bằng tiền điều kiện `P` và hậu điều kiện `Q`:

\[
\{P\}\ C\ \{Q\}.
\]

Ký hiệu này là bộ ba Hoare. Với cách hiểu đúng từng phần (*partial correctness*), nó phát biểu rằng: nếu `P` đúng trước khi chạy `C` và `C` kết thúc, thì `Q` đúng sau khi chạy `C`. Có thể diễn đạt ý cốt lõi bằng một kéo theo giữa điều kiện ban đầu, hành vi thực thi và kết quả, nhưng bộ ba Hoare chứa cả thông tin về chương trình và trạng thái trước/sau; nó không đơn giản chỉ là một phép nối hai mệnh đề độc lập.

Ví dụ, với lệnh gán `x = x + 1`, một đặc tả có thể là:

\[
\{x=n\}\quad x:=x+1\quad\{x=n+1\}.
\]

Tiền điều kiện xác định trạng thái ban đầu; hậu điều kiện mô tả điều phải đúng sau khi lệnh thực thi. Khi dùng kiểu số hữu hạn trong một ngôn ngữ cụ thể, cần bổ sung giả định về miền giá trị để tránh tràn số nếu đặc tả đang dựa trên số nguyên toán học.

### Kiểm tra bất biến và quy tắc

Giả sử một hệ thống yêu cầu: “Nếu một đơn hàng có trạng thái `PAID` thì phải có thời điểm thanh toán”. Đặt:

- `P`: đơn hàng có trạng thái `PAID`.
- `Q`: trường `paidAt` khác rỗng.

Quy tắc được biểu diễn là `P → Q`, hoặc `!P || Q` trong một biểu thức Boolean. Một bộ kiểm tra dữ liệu có thể phát hiện bản ghi vi phạm khi `P` đúng và `Q` sai. Quy tắc này mô tả tính nhất quán của dữ liệu; nó không chứng minh thao tác nào đã gây ra trạng thái `PAID`.

### Điều kiện trong kiểm chứng và kiểm thử

Một yêu cầu dạng “nếu đầu vào thỏa `P` thì kết quả phải thỏa `Q`” có thể được viết thành `P → Q`. Khi tìm lỗi, ta tìm đầu vào làm `P` đúng nhưng `Q` sai. Đây chính là cách tìm phản ví dụ cho một mệnh đề kéo theo.

Kiểm thử hữu hạn có thể tìm thấy phản ví dụ, nhưng không tự chứng minh mệnh đề đúng với mọi đầu vào. Để chứng minh tổng quát, cần lập luận dựa trên định nghĩa, quy nạp hoặc các quy tắc chứng minh thích hợp. Nếu `P` không bao giờ đúng trong miền đầu vào, kéo theo có thể đúng rỗng; khi đó nên kiểm tra thêm rằng đặc tả có yêu cầu tồn tại đầu vào thỏa `P` hay không.

## 9. Phân biệt kéo theo, tương đương và hệ quả logic

Ba khái niệm sau có liên quan nhưng khác nhau:

- `P → Q`: một mệnh đề ghép, được đánh giá bằng bảng chân trị.
- `P ↔ Q`: phép tương đương logic, đúng khi `P` và `Q` có cùng giá trị chân lý; tương đương với `(P → Q) ∧ (Q → P)`.
- `P ⊨ Q`: ký hiệu hệ quả logic, nói rằng trong mọi cách diễn giải làm các tiền đề (ở đây là `P`) đúng, `Q` cũng đúng. Đây là quan hệ giữa tiền đề và kết luận trong ngữ nghĩa, không phải một phép nối được thêm vào công thức như `→`.

Với chỉ một tiền đề `P`, trong logic mệnh đề cổ điển, `P ⊨ Q` tương ứng với việc `P → Q` là hằng đúng khi xét mọi cách gán giá trị. Tuy nhiên, khi viết một công thức cụ thể, không nên nhầm dấu `⊨` với dấu `→`.

Ví dụ, `P → Q` có thể đúng ở một cách gán cụ thể vì `P` sai. Nhưng để nói `P ⊨ Q`, phải bảo đảm không có cách gán nào làm `P` đúng và `Q` sai.

## 10. Quy trình phân tích một phát biểu kéo theo

Khi gặp một câu “nếu... thì...”, hãy phân tích theo các bước:

1. **Tách hai mệnh đề:** xác định chính xác `P` (điều kiện) và `Q` (kết luận); tránh để một vế chứa nhiều ý chưa được định nghĩa.
2. **Xác định phạm vi:** nêu miền đối tượng, thời điểm hoặc trạng thái mà phát biểu áp dụng.
3. **Viết công thức:** biểu diễn câu điều kiện bằng `P → Q` và lập bảng chân trị nếu cần.
4. **Tìm trường hợp vi phạm:** kiểm tra có trường hợp `P` đúng nhưng `Q` sai hay không.
5. **Kiểm tra chiều suy luận:** nếu cần đảo chiều, chứng minh riêng `Q → P`; không tự suy ra từ mệnh đề gốc.
6. **Tách ý nghĩa nhân quả:** nếu câu nói hàm ý `P` gây ra `Q`, hãy nêu cơ chế, điều kiện nền và loại bằng chứng cần có.
7. **Áp dụng vào chương trình:** xác định điều kiện trước/sau, miền kiểu dữ liệu, các nhánh thực thi và bất biến cần bảo toàn.

Quy trình này đặc biệt hữu ích khi đọc tài liệu yêu cầu, thiết kế kiểm tra dữ liệu và chứng minh tính đúng đắn của thuật toán.

## 11. Những lỗi lập luận thường gặp

**Đảo chiều kéo theo.** Từ “nếu chia hết cho 4 thì chia hết cho 2” suy ra “nếu chia hết cho 2 thì chia hết cho 4” là sai. Cần tìm hoặc chứng minh riêng mệnh đề đảo.

**Đồng nhất kéo theo với nhân quả.** Từ `P → Q` không suy ra `P` tạo ra `Q`. Mệnh đề logic có thể đúng vì quan hệ toán học, quy ước hoặc thậm chí vì `P` sai; nhân quả cần mô hình và bằng chứng riêng.

**Bỏ qua đúng rỗng.** Một quy tắc có thể đúng vì điều kiện không bao giờ được thỏa. Nếu yêu cầu nghiệp vụ còn cần điều kiện có thể xảy ra hoặc phải xảy ra ít nhất một lần, cần thêm mệnh đề tồn tại như `∃x P(x)`.

**Khẳng định hệ quả.** Từ `P → Q` và `Q` suy ra `P` là không hợp lệ. Có thể có điều kiện khác làm `Q` đúng.

**Phủ định tiền đề.** Từ `P → Q` và `¬P` suy ra `¬Q` là không hợp lệ. Việc điều kiện không xảy ra không loại trừ các con đường khác dẫn tới kết luận.

**Dùng câu tự nhiên mơ hồ.** Từ “nếu” đôi khi biểu thị quy tắc, đôi khi biểu thị nguyên nhân hoặc giả định. Trước khi hình thức hóa, cần làm rõ phát biểu đang muốn khẳng định điều gì.

## 12. Tự kiểm tra

1. Với `P = false` và `Q = false`, giá trị của `P → Q` là gì? Giải thích theo bảng chân trị.
2. “Nếu một số nguyên chia hết cho 8 thì nó chia hết cho 4.” Trong phát biểu này, điều kiện nào là đủ và điều kiện nào là cần?
3. Mệnh đề phản đảo của `P → Q` là gì? Nó có tương đương với mệnh đề gốc không?
4. Từ “Nếu trời mưa thì mặt đường ướt” và “mặt đường ướt”, có thể kết luận trời mưa không? Vì sao?
5. Một quy tắc kiểm tra là `isAdmin → hasAdminRole`. Trường hợp nào làm quy tắc sai?
6. Vì sao một quy tắc kéo theo có thể đúng rỗng, và khi nào cần bổ sung điều kiện tồn tại?
7. Một yếu tố làm tăng xác suất của kết quả có nhất thiết tạo ra mệnh đề kéo theo tất định không?

**Gợi ý trả lời:**

1. Đúng. Khi `P` sai, `P → Q` đúng theo định nghĩa, bất kể `Q` đúng hay sai.
2. Chia hết cho 8 là điều kiện đủ để chia hết cho 4; chia hết cho 4 là điều kiện cần để chia hết cho 8.
3. `¬Q → ¬P`; có, mệnh đề phản đảo tương đương với mệnh đề gốc.
4. Không. Đây là lỗi khẳng định hệ quả; mặt đường có thể ướt vì nguyên nhân khác.
5. `isAdmin` đúng nhưng `hasAdminRole` sai.
6. Khi `P` sai, kéo theo vẫn đúng. Nếu đặc tả cần ít nhất một trường hợp thỏa `P`, phải bổ sung điều kiện tồn tại như `∃x P(x)`.
7. Không. Tăng xác suất không đồng nghĩa bảo đảm kết quả trong mọi trường hợp; quan hệ xác suất cần cách mô hình hóa riêng.

## Kết luận

Phép kéo theo `P → Q` là một phép nối logic có bảng chân trị rõ ràng: nó chỉ sai khi `P` đúng và `Q` sai. Từ đó ta suy ra các khái niệm điều kiện cần, điều kiện đủ, mệnh đề đảo và phản đảo, cũng như các quy tắc suy luận hợp lệ. Quan hệ nhân quả đặt ra câu hỏi khác về cơ chế và sự thay đổi của thế giới; nó không thể được kết luận chỉ từ bảng chân trị của một phép kéo theo. Trong khoa học máy tính, sự phân biệt này giúp viết điều kiện chính xác, phát hiện phản ví dụ, xây dựng đặc tả và chứng minh chương trình giữ đúng các quy tắc đã mô hình hóa.
