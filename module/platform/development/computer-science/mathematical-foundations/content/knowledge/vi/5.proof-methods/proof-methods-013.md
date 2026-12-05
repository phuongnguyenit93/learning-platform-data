# Nhận diện lập luận vòng quanh, thiếu giả thiết và suy diễn sai

Một chứng minh toán học hoặc lập luận về chương trình chỉ có giá trị khi kết luận thực sự được bảo đảm bởi các giả thiết đã nêu. Một lập luận có thể nghe hợp lý, dùng nhiều ký hiệu hoặc chứa những câu đúng riêng lẻ nhưng vẫn không chứng minh được điều cần chứng minh. Ba nhóm lỗi thường gặp là **lập luận vòng quanh**, **thiếu giả thiết** và **suy diễn sai**.

Nhận diện các lỗi này giúp ta đánh giá một chứng minh, đọc đặc tả, tìm phản ví dụ và kiểm tra tính đúng đắn của thuật toán. Trong khoa học máy tính, một kết luận sai có thể xuất phát từ việc dùng định lý ngoài phạm vi áp dụng, bỏ qua giới hạn kiểu dữ liệu hoặc suy ra tính chất của toàn bộ đầu vào từ một vài trường hợp thử nghiệm.

## 1. Khi nào một lập luận được xem là hợp lệ?

Một lập luận gồm các tiền đề (giả thiết) và một kết luận. Lập luận là **hợp lệ về mặt logic** nếu không có cách gán giá trị chân lý nào làm tất cả tiền đề đúng nhưng kết luận sai.

Ký hiệu:

\[
P_1,P_2,\ldots,P_n\models Q
\]

nghĩa là trong mọi cách diễn giải mà tất cả `P₁, P₂, ..., Pₙ` đều đúng, `Q` cũng đúng. Ký hiệu này diễn tả quan hệ hệ quả logic giữa các tiền đề và kết luận.

Ví dụ, quy tắc suy luận:

\[
P\rightarrow Q,\quad P\quad\therefore Q
\]

là hợp lệ. Nếu “nếu một số chia hết cho 4 thì nó chia hết cho 2” và “số đó chia hết cho 4” đều đúng, ta được phép kết luận số đó chia hết cho 2. Đây là quy tắc *modus ponens*.

Một lập luận **đúng đắn** (*sound*) cần thỏa mãn cả hai điều kiện:

- Hình thức suy luận hợp lệ.
- Tất cả tiền đề thực sự đúng trong miền và hoàn cảnh đang xét.

Một hình thức suy luận có thể hợp lệ nhưng áp dụng với tiền đề sai thì không tạo ra kết luận đáng tin cậy. Ngược lại, một kết luận tình cờ đúng không làm cho cách suy luận sai trở thành hợp lệ.

## 2. Lập luận vòng quanh là gì?

Lập luận vòng quanh (*circular reasoning*, còn gọi là ngụy biện cầu xin tiền đề) xảy ra khi người lập luận dùng chính kết luận cần chứng minh, hoặc một phát biểu tương đương với kết luận, làm căn cứ cho lập luận mà không chứng minh độc lập phát biểu đó.

Ví dụ:

> Thuật toán này đúng vì nó luôn trả về kết quả đúng.

Nếu “luôn trả về kết quả đúng” chính là điều cần chứng minh, câu trên chỉ lặp lại kết luận dưới dạng lý do. Nó không đưa ra bất biến, lập luận về từng bước hoặc một định lý nào bảo đảm tính đúng đắn.

Một ví dụ hình thức hơn:

```text
Điều cần chứng minh: Q

Giả thiết được dùng: Q đúng
Suy ra: Q đúng
```

Kết luận không được suy ra từ một cơ sở độc lập; nó đã được giả định ngay từ đầu.

### Vòng quanh có thể bị che giấu như thế nào?

Lỗi này không phải lúc nào cũng lặp nguyên văn kết luận. Nó có thể xuất hiện khi:

- Dùng một định lý chỉ đúng nếu kết luận đang xét đã đúng, nhưng không chứng minh điều kiện đó.
- Dùng hai mệnh đề làm căn cứ cho nhau theo một vòng khép kín mà không có điểm xuất phát đã được xác lập.
- Định nghĩa một thuật toán là “thuật toán trả về đáp án đúng”, rồi dùng định nghĩa đó để khẳng định thuật toán đúng.
- Dùng chính tính chất cần chứng minh làm bất biến, nhưng không chứng minh bất biến đúng lúc khởi tạo và được bảo toàn qua mỗi bước.

Ví dụ về bất biến vòng lặp: ta muốn chứng minh sau vòng lặp, biến `sum` bằng tổng các phần tử đã duyệt. Nếu chỉ nói “bất biến đúng vì sau mỗi vòng lặp nó vẫn đúng”, ta chưa chứng minh gì. Cần kiểm tra riêng:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
2. **Bảo toàn:** nếu bất biến đúng trước một lần lặp và điều kiện lặp cho phép tiếp tục, thân vòng lặp giữ bất biến đúng sau lần lặp đó.
3. **Kết thúc:** khi vòng lặp dừng, bất biến kết hợp với điều kiện dừng suy ra hậu điều kiện cần chứng minh.

Ba bước này tạo ra căn cứ độc lập cho kết luận, tránh dùng kết luận làm tiền đề.

## 3. Phân biệt lập luận vòng quanh với suy luận đúng có dùng kết luận trung gian

Không phải mọi lần nhắc lại một mệnh đề đều là lập luận vòng quanh. Trong một chứng minh dài, ta có thể chứng minh một bổ đề rồi sử dụng bổ đề đó ở bước sau. Điều quan trọng là bổ đề phải được chứng minh bằng các giả thiết hoặc kết quả đã có cơ sở.

Ví dụ hợp lệ:

1. Từ định nghĩa số chẵn, nếu `n = 2k` thì `n` chia hết cho 2.
2. Ta chứng minh `n² = 2(2k²)` khi `n = 2k`.
3. Vì `2k²` là số nguyên, `n²` chia hết cho 2.

Kết luận được xây dựng từ định nghĩa và phép biến đổi đại số. Đây không phải vòng quanh vì không giả sử trước điều cần chứng minh.

Ngược lại, nếu một chứng minh viết “`n²` chẵn vì `n` chẵn” trong khi mục tiêu là chứng minh “`n²` chẵn thì `n` chẵn”, thì nó đã dùng điều ngược lại với mục tiêu mà chưa giải thích vì sao điều đó đúng. Phát biểu “n chẵn thì n² chẵn” là một chiều kéo theo khác, không thể tự động thay thế chiều cần chứng minh.

## 4. Thiếu giả thiết và giả thiết ẩn

Một mệnh đề toán học luôn được phát biểu trong một phạm vi nhất định. Giả thiết có thể quy định miền của biến, tính chất của đối tượng hoặc điều kiện áp dụng định lý. Nếu bỏ qua một điều kiện quan trọng, kết luận có thể không còn đúng.

Ví dụ:

> Nếu `n² = 4` thì `n = 2`.

Phát biểu này sai nếu `n` là số nguyên bất kỳ, vì `n = -2` cũng thỏa `n² = 4`. Muốn kết luận `n = 2`, cần bổ sung giả thiết `n ≥ 0`:

\[
n\in\mathbb{Z},\quad n\ge 0,\quad n^2=4\quad\Rightarrow\quad n=2.
\]

Giả thiết `n ≥ 0` không phải chi tiết phụ. Nó loại bỏ nghiệm âm và làm cho kết luận được bảo đảm.

### Các loại giả thiết thường bị bỏ sót

| Loại giả thiết | Ví dụ điều kiện cần nêu | Hệ quả nếu bỏ qua |
|---|---|---|
| Miền xác định | `n` là số nguyên | Một tính chất về chẵn lẻ có thể không có nghĩa trên số thực |
| Dấu hoặc thứ tự | `x ≥ 0` | Có thể chọn nhầm nghiệm hoặc áp dụng sai bất đẳng thức |
| Khác 0 | `b ≠ 0` khi chia cho `b` | Có phép chia không xác định |
| Tính hữu hạn | Tập hoặc dãy có hữu hạn phần tử | Tổng, vòng lặp hoặc phép quy nạp có thể không áp dụng như dự định |
| Tính độc lập/duy nhất | Mỗi khóa ánh xạ tới đúng một giá trị | Có thể suy ra sai về hàm hoặc ánh xạ |
| Điều kiện định lý | Ma trận khả nghịch, đồ thị liên thông, số nguyên tố... | Dùng kết quả ngoài phạm vi của định lý |
| Giới hạn biểu diễn | Không tràn số, giá trị nằm trong miền kiểu | Chứng minh trên số học lý tưởng không khớp chương trình |

Khi đọc một chứng minh, hãy đánh dấu mọi phép chia, căn bậc hai, phép biến đổi bất đẳng thức, phép đổi thứ tự lượng từ và lần áp dụng định lý. Mỗi thao tác có thể đòi hỏi một điều kiện riêng.

## 5. Ví dụ về thiếu giả thiết trong biến đổi đại số

Xét lập luận:

\[
ab=ac\quad\Rightarrow\quad b=c.
\]

Lập luận này chưa đúng nếu không có giả thiết `a ≠ 0`. Nếu `a = 0`, hai vế đều bằng 0 với mọi `b` và `c`. Chẳng hạn `a = 0`, `b = 2`, `c = 5` thì `ab = ac` nhưng `b ≠ c`.

Phát biểu chính xác là:

\[
ab=ac\quad\land\quad a\ne 0\quad\Rightarrow\quad b=c.
\]

Từ `ab = ac`, chuyển vế được `a(b-c)=0`. Vì tích bằng 0 trong số thực hoặc số nguyên nên `a = 0` hoặc `b-c = 0`. Khi có thêm `a ≠ 0`, ta loại trường hợp đầu và suy ra `b = c`.

Đây là ví dụ điển hình của việc một phép biến đổi tưởng như quen thuộc nhưng thực chất cần giả thiết. “Chia hai vế cho `a`” chỉ hợp lệ khi `a` khác 0.

## 6. Suy diễn sai: hình thức lập luận không bảo đảm kết luận

Suy diễn sai (*invalid inference*) xảy ra khi kết luận không được bảo đảm bởi các tiền đề. Có thể kiểm tra tính không hợp lệ bằng cách tìm một phản ví dụ: một cách gán hoặc tình huống mà tất cả tiền đề đúng nhưng kết luận sai.

### Khẳng định hệ quả

Hình thức sai:

\[
P\rightarrow Q,\quad Q\quad\therefore P.
\]

Biết `P` dẫn đến `Q` và `Q` đã xảy ra không chứng minh `P` là nguyên nhân hoặc điều kiện đã xảy ra. Có thể có một con đường khác làm `Q` đúng.

Ví dụ:

- Nếu trời mưa thì đường ướt.
- Đường đang ướt.
- Kết luận: trời mưa.

Kết luận không được bảo đảm; đường có thể ướt vì được tưới nước.

### Phủ định tiền đề

Hình thức sai:

\[
P\rightarrow Q,\quad \neg P\quad\therefore\neg Q.
\]

Việc `P` không xảy ra không loại trừ khả năng `Q` đúng vì một lý do khác. Ví dụ, trời không mưa nhưng đường vẫn có thể ướt do hệ thống tưới tự động.

### Đảo chiều kéo theo

Từ `P → Q` không thể tự suy ra `Q → P`. Ví dụ, nếu một số nguyên chia hết cho 4 thì nó chia hết cho 2; chiều ngược lại sai vì số 6 chia hết cho 2 nhưng không chia hết cho 4.

### Khái quát hóa từ quá ít trường hợp

Quan sát một vài ví dụ đúng không chứng minh mệnh đề đúng với mọi đối tượng. Nếu phát biểu là `∀x P(x)`, chỉ cần một phản ví dụ để bác bỏ, nhưng cần chứng minh tổng quát để xác nhận.

Ví dụ, thử `n = 1, 2, 3, 4` đều cho thấy `n² ≥ n`, nhưng từ bốn trường hợp này chưa thể kết luận bất đẳng thức đúng với mọi số thực. Thực tế, với `n = 0.5`, ta có `n² = 0.25 < 0.5`.

### Nhầm tương quan với quan hệ nhân quả

Hai đại lượng cùng thay đổi không tự chứng minh đại lượng này gây ra đại lượng kia. Có thể tồn tại yếu tố thứ ba ảnh hưởng đến cả hai. Đây là lỗi suy luận về nguyên nhân, khác với việc chứng minh một kéo theo hình thức. Muốn lập luận nhân quả, cần mô hình và bằng chứng phù hợp, không chỉ một bảng dữ liệu tương quan.

## 7. Dùng phản ví dụ để kiểm tra suy luận

Để bác bỏ một lập luận, hãy tìm một tình huống đáp ứng tất cả tiền đề nhưng làm kết luận sai. Với các công thức Boolean, có thể liệt kê bảng chân trị.

Ví dụ với dạng khẳng định hệ quả `P → Q, Q ∴ P`:

| `P` | `Q` | `P → Q` | Tiền đề `Q` | Kết luận `P` |
|---|---|---|---|---|
| Sai | Đúng | Đúng | Đúng | Sai |

Ở dòng này, cả hai tiền đề đều đúng nhưng kết luận sai. Vì vậy hình thức suy luận không hợp lệ.

Với mệnh đề tổng quát trên một miền, phản ví dụ cần nằm trong đúng miền đó. Nếu giả thiết nói `x` là số nguyên dương, không thể dùng `x = -1` để bác bỏ kết luận. Ngược lại, nếu miền được nêu là toàn bộ số nguyên, `x = -1` hoàn toàn có thể là phản ví dụ hợp lệ.

Một quy trình tìm phản ví dụ hiệu quả:

1. Viết lại tiền đề và kết luận bằng ký hiệu rõ ràng.
2. Xác định điều kiện để từng tiền đề đúng.
3. Xác định điều kiện làm kết luận sai.
4. Tìm giá trị hoặc trạng thái thỏa đồng thời các điều kiện đó.
5. Kiểm tra giá trị có nằm trong miền xác định và thỏa mọi giả thiết ban đầu không.

Nếu không tìm được phản ví dụ, điều đó chưa tự chứng minh lập luận hợp lệ, trừ khi ta đã có một chứng minh tổng quát hoặc đã xét hết miền hữu hạn.

## 8. Lỗi suy luận trong chứng minh thuật toán

Các lỗi logic thường xuất hiện khi lập luận về chương trình. Cần kiểm tra cả giả thiết toán học và điều kiện thực thi.

### Suy ra tính đúng từ vài ca kiểm thử

Giả sử thuật toán sắp xếp chạy đúng với mười mảng thử nghiệm. Điều đó chỉ cho thấy mười lần chạy ấy cho kết quả đúng. Nó không chứng minh thuật toán đúng với mọi độ dài, mọi giá trị và mọi mẫu dữ liệu.

Để chứng minh thuật toán sắp xếp, thường cần xác lập ít nhất hai tính chất:

- **Thứ tự:** mảng kết quả không giảm, ví dụ `a[i] ≤ a[i+1]` với mọi chỉ số kề hợp lệ.
- **Bảo toàn phần tử:** kết quả chứa đúng các phần tử đầu vào, kể cả số lần xuất hiện của từng giá trị.

Chỉ chứng minh thứ tự là chưa đủ: thuật toán trả về mảng rỗng sẽ có thứ tự không giảm nhưng đã làm mất toàn bộ dữ liệu. Chỉ chứng minh bảo toàn phần tử cũng chưa đủ: giữ nguyên mảng đầu vào bảo toàn phần tử nhưng có thể chưa sắp xếp.

### Dùng bất biến mà chưa chứng minh

Một bất biến vòng lặp phải được chứng minh qua ba giai đoạn: khởi tạo, bảo toàn và kết thúc. Nếu bỏ qua khởi tạo hoặc chỉ khẳng định thân vòng lặp “duy trì bất biến” mà không phân tích cập nhật, chứng minh còn thiếu.

Ví dụ, khi tính tổng tiền tố của mảng, có thể chọn bất biến: sau khi xử lý `i` phần tử đầu, `sum` bằng tổng `a[0]` đến `a[i-1]`. Cần chứng minh:

- Ban đầu `i = 0`, `sum = 0`, đúng bằng tổng rỗng theo quy ước.
- Mỗi bước cộng `a[i]` và tăng `i` lên 1, nên bất biến tiếp tục đúng.
- Khi `i = n`, bất biến cho biết `sum` bằng tổng toàn bộ mảng.

Nếu chương trình dùng kiểu số hữu hạn, còn cần bảo đảm tổng trung gian không tràn hoặc có quy tắc số học phù hợp.

### Bỏ qua tiền điều kiện của hàm

Một hàm tìm kiếm nhị phân chỉ có thể dựa vào thứ tự của mảng nếu mảng đã được sắp xếp theo cùng quy tắc so sánh. Nếu bỏ qua tiền điều kiện này, việc suy luận rằng phần tử bị loại khỏi nửa mảng không thể chứa khóa cần tìm sẽ không còn được bảo đảm.

Đặc tả cần nêu rõ:

- Tiền điều kiện: dữ liệu đầu vào có tính chất gì?
- Hậu điều kiện: điều gì phải đúng sau khi hàm kết thúc?
- Điều kiện kết thúc: vì sao thuật toán dừng?
- Miền dữ liệu: kiểu số, kích thước và giá trị đặc biệt nào được phép?

## 9. Phân biệt lỗi logic và lỗi dữ liệu/biểu diễn

Một chương trình có thể sai vì lập luận thuật toán không hợp lệ, hoặc vì giả thiết toán học không khớp với cách dữ liệu được biểu diễn.

Ví dụ, chứng minh trên tập số nguyên `ℤ` có thể dùng tính chất rằng mọi số nguyên dương đều có một số nguyên kế tiếp. Khi cài đặt bằng kiểu số nguyên có giới hạn, phép tăng giá trị lớn nhất có thể tràn. Lập luận toán học vẫn đúng trên `ℤ`, nhưng chương trình đã không thực hiện cùng phép toán trên cùng miền.

Tương tự, `double` chỉ biểu diễn hữu hạn các giá trị dấu phẩy động. So sánh trực tiếp hai kết quả tính toán với `==` có thể không phản ánh đẳng thức trên số thực chính xác. Nếu chứng minh dựa vào số học thực, cần nêu cách xử lý sai số hoặc chọn biểu diễn chính xác phù hợp.

Khi rà soát một kết luận về chương trình, hãy tách ba câu hỏi:

1. **Lập luận có hợp lệ không?** Kết luận có thực sự theo sau từ các tiền đề?
2. **Tiền đề có đúng không?** Các giả thiết có phản ánh đầu vào và trạng thái thực tế?
3. **Biểu diễn có bảo toàn mô hình không?** Kiểu dữ liệu và phép toán có giữ được các tính chất đã dùng trong chứng minh?

## 10. Quy trình rà soát một chứng minh

Khi đọc hoặc viết chứng minh, có thể dùng quy trình sau:

1. **Tách mục tiêu:** viết rõ điều cần chứng minh, các tiền đề và miền xác định.
2. **Đánh dấu giả thiết:** ghi lại mọi điều kiện như khác 0, không âm, hữu hạn, liên thông, sắp xếp hoặc khả nghịch.
3. **Kiểm tra từng bước:** xác định quy tắc suy luận hoặc định lý được dùng ở mỗi chuyển đổi.
4. **Tìm vòng quanh:** xem có bước nào đã giả sử kết luận hoặc dùng một bổ đề chưa được chứng minh tương đương với kết luận không.
5. **Tìm phản ví dụ:** thử xây dựng trường hợp mọi tiền đề đúng nhưng kết luận sai.
6. **Kiểm tra điều kiện áp dụng:** đối chiếu miền và giả thiết của định lý với tình huống đang xét.
7. **Kiểm tra cài đặt:** nếu kết luận áp dụng cho chương trình, xét kiểu dữ liệu, trạng thái, lỗi ngoại lệ và điều kiện kết thúc.
8. **Viết lại chỗ thiếu:** bổ sung giả thiết hợp lệ nếu đó là điều kiện thực sự của bài toán; nếu không thể bổ sung, sửa hoặc bác bỏ kết luận.

Không được tự thêm giả thiết chỉ để làm cho kết luận mong muốn trở thành đúng mà không nói rõ. Nếu một điều kiện không có trong đề bài hoặc hợp đồng phần mềm, cần chỉ ra rằng kết luận hiện tại chưa được chứng minh.

## 11. Tự kiểm tra

1. Một người nói: “Thuật toán đúng vì nó thực hiện đúng đặc tả; đặc tả đúng vì thuật toán thực hiện nó.” Lập luận có vấn đề gì?
2. Phát biểu “nếu `x² = 9` thì `x = 3`” thiếu giả thiết nào nếu `x` là số thực?
3. Vì sao từ `ab = ac` không thể luôn suy ra `b = c`?
4. Cho `P → Q` và `Q`. Có thể kết luận `P` không? Hãy đưa ra một cách gán phản ví dụ.
5. Cho `P → Q` và `¬P`. Có thể kết luận `¬Q` không? Vì sao?
6. Một thuật toán sắp xếp trả về mảng tăng dần nhưng toàn bộ phần tử đã bị xóa. Tính chất nào đúng và tính chất nào sai?
7. Vì sao kiểm thử nhiều đầu vào không tự chứng minh thuật toán đúng với mọi đầu vào?
8. Khi dùng tìm kiếm nhị phân, giả thiết nào về đầu vào là thiết yếu?

**Gợi ý trả lời:**

1. Đây là lập luận vòng quanh: thuật toán và đặc tả được dùng để xác nhận lẫn nhau mà không có căn cứ độc lập chứng minh một trong hai.
2. Cần thêm `x ≥ 0`; nếu không, `x = -3` cũng thỏa `x² = 9`.
3. Cần `a ≠ 0`. Nếu `a = 0`, đẳng thức đúng với mọi `b`, `c`.
4. Không. Chọn `P = false`, `Q = true`; khi đó `P → Q` và `Q` đúng nhưng `P` sai.
5. Không. Khi `P` sai, `Q` vẫn có thể đúng; đây là lỗi phủ định tiền đề.
6. Thứ tự không giảm có thể đúng một cách rỗng, nhưng tính chất bảo toàn phần tử sai.
7. Kiểm thử chỉ xét hữu hạn trường hợp; miền đầu vào có thể lớn hoặc vô hạn và còn nhiều trạng thái chưa được thử.
8. Mảng phải được sắp xếp theo cùng thứ tự và quy tắc so sánh mà thuật toán tìm kiếm sử dụng.

## Kết luận

Một lập luận đáng tin cậy phải bắt đầu từ các giả thiết được nêu rõ và dùng những bước suy luận hợp lệ để đi đến kết luận. Lập luận vòng quanh giả định điều cần chứng minh; thiếu giả thiết làm kết luận vượt quá phạm vi được bảo đảm; suy diễn sai dùng hình thức không hợp lệ hoặc khái quát quá mức. Khi rà soát, hãy xác định miền, kiểm tra điều kiện áp dụng của từng phép biến đổi, tìm phản ví dụ và đối chiếu giả định toán học với dữ liệu thực tế. Những thói quen này giúp chứng minh chặt chẽ hơn và giảm lỗi khi thiết kế, phân tích thuật toán.
