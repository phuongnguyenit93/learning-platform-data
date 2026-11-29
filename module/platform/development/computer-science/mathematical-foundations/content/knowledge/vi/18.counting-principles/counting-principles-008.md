# Hoán vị của các phần tử không hoàn toàn phân biệt

Công thức \(n!\) đếm các thứ tự của `n` phần tử phân biệt. Nhưng nếu một số phần tử giống nhau và việc đổi chỗ chúng không tạo ra kết quả mới, dùng \(n!\) sẽ đếm trùng.

Ví dụ, ba ký tự `A`, `A`, `B` chỉ tạo ba chuỗi `AAB`, `ABA`, `BAA`, dù ba đối tượng được gắn nhãn riêng sẽ có `3! = 6` thứ tự. Bài học này xây dựng công thức đếm hoán vị có phần tử lặp, giải thích vì sao được chia để loại trùng và chỉ ra những tình huống cần điều chỉnh khi có ràng buộc bổ sung.

## 1. “Giống nhau” phụ thuộc đối tượng đang đếm

Giả sử có hai thẻ cùng ghi chữ `A` và một thẻ ghi chữ `B`.

Nếu hai thẻ `A` được theo dõi theo danh tính vật lý, chẳng hạn `A₁` và `A₂`, thì:

```text
A₁ A₂ B
A₂ A₁ B
```

là hai thứ tự khác nhau.

Nếu kết quả chỉ là chuỗi ký tự nhìn thấy, cả hai đều tạo:

```text
AAB
```

và chỉ được tính một lần.

Vì vậy, trước khi tính, cần quyết định một kết quả gồm những thông tin nào. Hai bản ghi có cùng tên vẫn có thể là hai đối tượng phân biệt nếu mã định danh khác nhau; ngược lại, hai lựa chọn nội bộ khác nhau có thể cho cùng một chuỗi đầu ra.

### Đa tập

Một **đa tập** cho phép một loại phần tử xuất hiện nhiều lần. Chẳng hạn, các ký tự của `BANANA` tạo đa tập gồm:

- `3` bản sao của `A`.
- `2` bản sao của `N`.
- `1` bản sao của `B`.

Hoán vị của đa tập là một chuỗi chứa đúng số bản sao đã quy định của từng loại, trong đó các bản sao cùng loại không phân biệt.

## 2. Công thức tổng quát

Giả sử có `s` loại phần tử khác nhau. Loại thứ `i` xuất hiện \(m_i\) lần, với:

\[
m_1+\cdots+m_s=n.
\]

Số thứ tự tuyến tính khác nhau là:

\[
\boxed{
M(m_1,\ldots,m_s)=\frac{n!}{m_1!m_2!\cdots m_s!}
}.
\]

Các điều kiện của mô hình:

- Dùng toàn bộ `n` phần tử.
- Số lượng của từng loại được giữ nguyên.
- Phân biệt các vị trí trong chuỗi.
- Các bản sao thuộc cùng một loại không phân biệt.
- Chưa có ràng buộc bổ sung như ký tự đầu, vị trí cấm hoặc điều kiện kề nhau.

Biểu thức này còn được gọi là một hệ số đa thức, thường ký hiệu:

\[
\binom{n}{m_1,m_2,\ldots,m_s}.
\]

Không cần các loại xuất hiện cùng số lần. Từ “không hoàn toàn phân biệt” chỉ nói có ít nhất một nhóm phần tử không phân biệt nếu bài toán thực sự có lặp.

## 3. Chứng minh bằng cách gắn nhãn rồi bỏ nhãn

Tạm gắn nhãn riêng cho các bản sao cùng loại. Khi đó có `n` phần tử phân biệt và số thứ tự là:

\[
n!.
\]

Bây giờ xét một chuỗi ký hiệu cuối cùng cố định. Trong các vị trí của loại thứ `i`, có:

\[
m_i!
\]

cách hoán đổi các nhãn mà không làm thay đổi ký hiệu nhìn thấy.

Các loại độc lập với nhau nên một chuỗi cuối cùng có đúng:

\[
m_1!\cdots m_s!
\]

thứ tự có nhãn đại diện cho nó.

Vì mọi chuỗi cuối cùng đều được đếm đúng cùng số lần, ta có:

\[
n!=M(m_1,\ldots,m_s)\,m_1!\cdots m_s!.
\]

Chia hai vế cho tích các giai thừa cho công thức cần chứng minh.

### Ví dụ AAB

Gắn nhãn hai chữ `A` thành `A₁`, `A₂`. Sáu hoán vị có nhãn chia thành ba lớp:

| Chuỗi không nhãn | Các thứ tự có nhãn |
|---|---|
| AAB | `A₁A₂B`, `A₂A₁B` |
| ABA | `A₁BA₂`, `A₂BA₁` |
| BAA | `BA₁A₂`, `BA₂A₁` |

Mỗi lớp có \(2!=2\) phần tử. Do đó số chuỗi là:

\[
\frac{3!}{2!1!}=3.
\]

Điều làm phép chia hợp lệ không chỉ là “có đếm trùng”, mà là mỗi đối tượng cuối được đếm trùng **đều nhau**.

## 4. Chứng minh bằng chọn vị trí

Ta cũng có thể xây chuỗi trực tiếp mà không gắn nhãn.

1. Chọn \(m_1\) trong `n` vị trí cho loại thứ nhất.
2. Chọn \(m_2\) trong `n - m₁` vị trí còn lại cho loại thứ hai.
3. Tiếp tục cho các loại còn lại.

Số cách:

\[
\binom n{m_1}
\binom{n-m_1}{m_2}
\cdots
\binom{m_s}{m_s}.
\]

Thay công thức tổ hợp vào và rút gọn các giai thừa trung gian:

\[
\frac{n!}{m_1!\cdots m_s!}.
\]

Mỗi chuỗi có đúng một cách xác định tập vị trí của từng loại, nên không có đếm trùng.

Cách chứng minh này liên kết hoán vị có phần tử lặp với việc chia một tập vị trí phân biệt thành các nhóm có kích thước đã biết.

## 5. Ví dụ tính toán

### Các chữ của BANANA

Có `6` ký tự, với số lần xuất hiện:

\[
m_A=3,\qquad m_N=2,\qquad m_B=1.
\]

Số chuỗi khác nhau khi dùng tất cả ký tự là:

\[
\frac{6!}{3!2!1!}
=\frac{720}{12}=60.
\]

Kết quả không đòi hỏi chuỗi tạo ra phải là một từ có nghĩa. Nếu có yêu cầu về từ điển hoặc ngữ pháp, đó là ràng buộc bổ sung và công thức cơ bản chưa đủ.

### Các chữ của MISSISSIPPI

Từ này có `11` ký tự:

\[
m_M=1,\quad m_I=4,\quad m_S=4,\quad m_P=2.
\]

Số chuỗi khác nhau:

\[
\frac{11!}{1!4!4!2!}=34\,650.
\]

Chỉ đếm đúng tổng số ký tự là chưa đủ; phải lập bảng số lần xuất hiện của từng loại.

### Một cấu hình trạng thái

Có `8` vị trí phân biệt, cần đặt:

- `3` ký hiệu `READY`.
- `3` ký hiệu `WAITING`.
- `2` ký hiệu `DONE`.

Nếu các vị trí được gắn chỉ số và những bản sao cùng trạng thái không phân biệt, số cấu hình là:

\[
\frac{8!}{3!3!2!}=560.
\]

Nếu mỗi trạng thái lại gắn với một tác vụ có mã riêng và phải đếm cách gán từng tác vụ, đối tượng đã thay đổi; không được mặc nhiên giữ nguyên kết quả `560`.

## 6. Các trường hợp biên

### Mọi phần tử đều phân biệt

Nếu mỗi \(m_i=1\), mẫu số bằng `1`, nên số thứ tự là \(n!\), khớp công thức hoán vị thông thường.

### Mọi phần tử giống nhau

Chỉ có một loại với \(m_1=n\). Khi đó:

\[
\frac{n!}{n!}=1.
\]

Dù đổi chỗ các bản sao theo cách nào, chuỗi nhìn thấy vẫn giống nhau.

### Có loại xuất hiện 0 lần

Một loại không được dùng đóng góp \(0!=1\) ở mẫu và không làm thay đổi kết quả. Có thể bỏ nó khỏi danh sách loại.

### Không có phần tử nào

Có đúng một chuỗi rỗng. Công thức cho:

\[
\frac{0!}{0!\cdots0!}=1.
\]

Nếu không liệt kê loại nào, tích rỗng ở mẫu cũng được quy ước bằng `1`.

### Số lượng không hợp lệ

Các \(m_i\) phải là số nguyên không âm và tổng phải bằng `n`. Số lượng âm không mô tả được một đa tập; không được thay vào công thức giai thừa như một đầu vào bình thường.

## 7. Ràng buộc ký tự đầu: không phải lúc nào cũng dùng công thức một lần

Xét các chữ số:

```text
0, 0, 1, 2
```

Nếu đếm chuỗi dài `4`, số lượng là:

\[
\frac{4!}{2!}=12.
\]

Nếu đếm số nguyên có đúng `4` chữ số, chữ số đầu không được là `0`.

Đếm các chuỗi không hợp lệ bằng cách cố định `0` ở đầu. Ba vị trí còn lại chứa `0`, `1`, `2`, đều phân biệt, nên có:

\[
3!=6
\]

chuỗi không hợp lệ.

Số nguyên có `4` chữ số là:

\[
12-6=6.
\]

Có thể liệt kê để kiểm tra:

```text
1002, 1020, 1200, 2001, 2010, 2100
```

Khi cố định một bản sao `0` ở đầu, ta chỉ giảm số lượng của loại `0` đi `1`. Không nhân thêm `2` vì chọn “bản sao 0 thứ nhất hay thứ hai” không tạo hai chuỗi khác nhau.

## 8. Ràng buộc kề nhau và phương pháp khối

Xét đa tập:

```text
A, A, B, B, C
```

Cần đếm các chuỗi trong đó hai chữ `A` đứng cạnh nhau.

Gộp hai chữ `A` thành một khối `AA`. Ta sắp xếp bốn đối tượng:

```text
AA, B, B, C
```

Hai chữ `B` vẫn không phân biệt, nên số cách:

\[
\frac{4!}{2!}=12.
\]

Mỗi cách sắp xếp các đối tượng này tạo đúng một chuỗi hợp lệ; ngược lại, mỗi chuỗi hợp lệ có đúng một khối gồm toàn bộ hai chữ `A`.

### Khi nào cách gộp khối có thể gây trùng?

Nếu có nhiều hơn hai chữ `A` và chỉ yêu cầu “có ít nhất một cặp `AA`”, một chuỗi chứa `AAA` có nhiều vị trí để chỉ ra một cặp `AA`. Gộp một cặp tùy ý có thể đếm cùng chuỗi nhiều lần.

Cần kiểm tra tính duy nhất của phép gộp và tách, thay vì áp dụng phương pháp khối chỉ dựa vào từ “cạnh nhau”.

## 9. Không có hai chữ A liền nhau

Giả sử có `p` chữ `A` và `q` chữ `B`, các bản sao cùng loại không phân biệt. Muốn đếm chuỗi dùng hết chúng và không có hai chữ `A` liên tiếp.

Trước hết xếp các chữ `B`:

```text
_ B _ B _ ... B _
```

Có `q + 1` khe. Để không có hai chữ `A` liền nhau, mỗi khe được đặt nhiều nhất một chữ `A`.

Vì thế chỉ cần chọn `p` khe trong `q + 1` khe:

\[
\boxed{\binom{q+1}{p}}
\]

nếu \(p\le q+1\); nếu \(p>q+1\), số cách bằng `0`.

Ví dụ, với ba chữ `A` và hai chữ `B`, chỉ có:

```text
ABABA
```

vì phải chọn cả ba khe quanh hai chữ `B`.

Công thức cơ bản \((p+q)!/(p!q!)\) đếm mọi chuỗi với số lượng cố định. Điều kiện cấm kề nhau thay đổi tập cần đếm, nên cần lập luận về khe hoặc một phương pháp bổ sung khác.

## 10. Quan hệ truy hồi theo loại ký tự đầu

Đặt:

\[
M(m_1,\ldots,m_s)
\]

là số chuỗi có các số lượng tương ứng. Nếu tổng số lượng dương, chia các chuỗi theo loại ký tự đầu tiên.

Với mỗi loại `i` có \(m_i>0\), dùng một bản sao ở đầu rồi đếm phần đuôi:

\[
\boxed{
M(m_1,\ldots,m_s)
=\sum_{i:m_i>0}
M(m_1,\ldots,m_i-1,\ldots,m_s)
}.
\]

Cơ sở:

\[
M(0,\ldots,0)=1.
\]

Các trường hợp rời nhau vì ký tự đầu khác nhau và bao phủ mọi chuỗi không rỗng.

Không có hệ số \(m_i\) trước mỗi số hạng: các bản sao của loại `i` giống nhau, nên dùng bản sao nào ở đầu không tạo lựa chọn mới.

### Kiểm tra bằng công thức giai thừa

Nếu \(n=m_1+\cdots+m_s>0\), số hạng ứng với `i` là:

\[
\frac{(n-1)!}{(m_i-1)!\prod_{j\ne i}m_j!}
=\frac{m_i}{n}\frac{n!}{\prod_jm_j!}.
\]

Cộng theo `i`, hệ số tổng là:

\[
\sum_i\frac{m_i}{n}=1.
\]

Ta nhận lại đúng công thức hoán vị đa tập. Đây là sự kết nối giữa quy tắc cộng, truy hồi và công thức tường minh.

## 11. Sinh các chuỗi khác nhau mà không tạo trùng

Một cách trực tiếp là lưu số lượng còn lại của từng loại. Tại mỗi vị trí, chọn một **loại** còn số lượng dương, thay vì chọn một bản sao được gắn danh tính riêng.

```text
generate(prefix, counts, remaining):
    if remaining == 0:
        output prefix
        return

    for each symbol type i:
        if counts[i] > 0:
            counts[i] = counts[i] - 1
            append symbol[i] to prefix

            generate(prefix, counts, remaining - 1)

            remove last symbol from prefix
            counts[i] = counts[i] + 1
```

Giả sử danh sách loại ký hiệu không chứa hai mục đại diện cho cùng một loại. Mỗi chuỗi được tạo theo đúng một đường đi qua các loại ký tự liên tiếp, nên không có bản sao đầu ra.

### Vì sao phải khôi phục counts?

Sau khi quay lại từ một nhánh, cần trả số lượng và tiền tố về trạng thái trước lựa chọn đó. Nếu không, nhánh sau sẽ chạy với số lượng bị mất hoặc tiền tố dư, dẫn đến bỏ sót hay tạo chuỗi sai.

### So với sinh mọi hoán vị có nhãn rồi loại trùng

Với `6` chữ `A` và `6` chữ `B`, số chuỗi khác nhau là:

\[
\frac{12!}{6!6!}=924.
\]

Nhưng nếu gắn nhãn cả `12` bản sao rồi sinh mọi hoán vị, có:

\[
12!=479\,001\,600
\]

thứ tự trung gian. Mỗi chuỗi nhìn thấy lặp lại:

\[
6!6!=518\,400
\]

lần.

Thiết kế bộ sinh theo loại tránh được phần lớn công việc đếm trùng ngay từ đầu.

### Số kết quả khác chi phí xuất kết quả

Nếu có `M` chuỗi, mỗi chuỗi dài `n`, việc ghi đầy đủ tất cả ký tự đã cần công việc ít nhất bậc \(nM\) trong mô hình mỗi lần ghi ký tự có chi phí hằng. Công thức đếm đầu ra không tự động là công thức thời gian của mọi cách cài đặt.

## 12. Không chia thêm cho số vị trí khi chuyển sang vòng tròn

Công thức \(n!/\prod m_i!\) đếm các chuỗi **tuyến tính**, tức các vị trí đầu và cuối được phân biệt. Nếu coi các phép quay của một vòng tròn là cùng kết quả, đó là một bài toán khác.

Không phải lúc nào cũng lấy số chuỗi tuyến tính chia cho `n` được.

Ví dụ với `A`, `A`, `B`, `B`, có `6` chuỗi tuyến tính. Các phép quay tạo hai nhóm:

```text
AABB, ABBA, BBAA, BAAB
```

và:

```text
ABAB, BABA
```

Nhóm thứ nhất có `4` chuỗi, nhóm thứ hai chỉ có `2`, do `ABAB` có tính lặp khi quay. Vì số biểu diễn không đều, phép chia `6/4` không có ý nghĩa đếm đúng.

Nếu chỉ đồng nhất các phép quay, có hai cách sắp xếp vòng tròn trong ví dụ này. Các bài toán đối xứng như vậy cần phân tích riêng; không được nối thêm một phép chia nếu chưa kiểm tra số lần biểu diễn của mỗi đối tượng.

## 13. Tính số lượng trên máy

Giai thừa tăng rất nhanh, nên dùng kiểu nguyên cố định có thể tràn trước khi phép chia được thực hiện. Ngay cả khi kết quả cuối cùng vừa kiểu dữ liệu, tử số `n!` có thể quá lớn.

Hai cách tiếp cận thường dùng:

- Dùng số nguyên tùy ý và thực hiện phép tính chính xác.
- Tính bằng tích các tổ hợp chọn vị trí, thay vì tạo tử số giai thừa lớn trước.

Ví dụ:

\[
M(m_1,\ldots,m_s)
=\binom n{m_1}
\binom{n-m_1}{m_2}\cdots.
\]

Mỗi thừa số có ý nghĩa đếm rõ ràng và là số nguyên. Cách này cũng thuận tiện nếu đã có hàm tính tổ hợp chính xác.

Nếu chỉ cần quy mô tăng trưởng hoặc số chữ số xấp xỉ, có thể dùng:

\[
\ln M=\ln(n!)-\sum_i\ln(m_i!).
\]

Cách dùng logarit tránh tạo trực tiếp một số khổng lồ, nhưng không tự động cho kết quả nguyên chính xác. Nếu cần làm tròn hoặc kết luận số chữ số chắc chắn, phải kiểm soát sai số.

## 14. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Dùng `n!` dù có các bản sao không phân biệt | Chia cho giai thừa số bản sao của từng loại |
| Chỉ chia cho số lượng lặp, không chia giai thừa | Một nhóm `m` bản sao có `m!` cách gán nhãn |
| Quên một loại ký tự | Lập bảng tần suất và kiểm tra tổng bằng `n` |
| Nhân số lượng khi chọn ký tự đầu | Chỉ chọn loại; các bản sao giống nhau không tạo lựa chọn mới |
| Dùng công thức cơ bản dù có vị trí cấm | Xử lý điều kiện bổ sung bằng chia trường hợp, phần bù hoặc phương pháp khác |
| Gộp một cặp trong dãy có nhiều bản sao mà không kiểm tra trùng | Chứng minh phép gộp và tách là duy nhất |
| Chia thêm cho `n` khi xếp vòng tròn có lặp | Kiểm tra kích thước các nhóm đối xứng trước |

## 15. Quy trình mô hình hóa

1. Xác định đang đếm chuỗi, giá trị, đối tượng có danh tính hay đối tượng đã bỏ nhãn.
2. Gom các phần tử thực sự không phân biệt thành từng loại.
3. Lập tần suất \(m_1,\ldots,m_s\) và kiểm tra tổng số lượng.
4. Nếu không có ràng buộc khác, dùng \(n!/\prod_i m_i!\).
5. Nếu có ràng buộc, định nghĩa lại tập hợp cần đếm và xử lý chúng trước hoặc sau bằng một lập luận phù hợp.
6. Với mọi phép chia để loại trùng, kiểm tra mỗi đối tượng cuối có cùng số biểu diễn.
7. Liệt kê một ví dụ nhỏ để kiểm tra mô hình, nhất là ký tự đầu, chuỗi rỗng và các bản sao giống nhau.

## 16. Bài tập tự luyện

### Bài 1: tần suất cơ bản

Có bao nhiêu chuỗi khác nhau khi sắp xếp toàn bộ các ký tự trong `AABBC`? Hãy giải theo hai cách: gắn nhãn rồi chia và chọn vị trí cho từng loại.

### Bài 2: ký tự đầu bị cấm

Dùng các chữ số `0`, `0`, `1`, `1`, `2` đúng số lần đã cho để tạo số nguyên có `5` chữ số. Hãy đếm tất cả chuỗi rồi trừ các chuỗi bắt đầu bằng `0`.

### Bài 3: không kề nhau

Có `2` chữ `A` và `4` chữ `B`. Có bao nhiêu chuỗi dùng hết các ký tự mà hai chữ `A` không đứng cạnh nhau? Giải bằng các khe giữa và ngoài các chữ `B`.

### Bài 4: truy hồi theo ký tự đầu

Với `2` chữ `A` và `2` chữ `B`, hãy viết truy hồi chia theo ký tự đầu, tính hai số hạng rồi đối chiếu với \(4!/(2!2!)\).

### Bài 5: phát hiện phép chia không hợp lệ

Vì sao việc lấy số chuỗi tuyến tính của `AABB` chia cho `4` không cho số cách xếp vòng tròn khi đồng nhất các phép quay? Hãy chỉ ra hai nhóm phép quay có số phần tử khác nhau.

## 17. Điều cần nắm vững

Khi có \(m_i\) bản sao không phân biệt của từng loại và dùng toàn bộ chúng trong một thứ tự tuyến tính, số chuỗi là \(n!/(m_1!\cdots m_s!)\). Công thức đúng vì mỗi chuỗi sau khi bỏ nhãn có cùng một số hoán vị có nhãn đại diện cho nó.

Ràng buộc vị trí, quan hệ kề nhau và đối xứng vòng tròn có thể thay đổi mô hình. Cách làm đáng tin cậy luôn bắt đầu từ ý nghĩa của một kết quả và kiểm tra chính xác khi nào hai cách sắp xếp được xem là giống nhau.