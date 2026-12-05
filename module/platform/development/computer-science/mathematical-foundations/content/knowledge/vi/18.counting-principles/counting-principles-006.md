# Lựa chọn có lặp và không lặp

Khi tạo mã PIN, ta có thể dùng lại một chữ số ở nhiều vị trí; khi chọn thành viên cho một đội, mỗi người chỉ được chọn một lần. Hai tình huống này khác nhau ở chỗ **có cho phép lặp lựa chọn hay không**. Một câu hỏi khác cũng quan trọng không kém là **thứ tự có tạo ra kết quả khác hay không**. Mã `123` khác mã `321`, nhưng đội gồm An, Bình và Chi vẫn là cùng một đội dù ta liệt kê tên theo thứ tự nào.

Kết hợp hai câu hỏi trên tạo ra bốn mô hình đếm cơ bản: lựa chọn có thứ tự và có lặp, có thứ tự và không lặp, không thứ tự và không lặp, không thứ tự và có lặp. Mỗi mô hình có công thức riêng. Chọn đúng mô hình trước khi thay số là bước quan trọng nhất để tránh đếm thiếu hoặc đếm trùng.

Bài học thuộc chương **Nguyên lý đếm** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Các công thức được xây dựng từ quy tắc nhân, quy tắc chia và phương pháp sao-vạch; chúng hữu ích khi đếm cấu hình, tổ hợp dữ liệu, mã định danh, trường hợp kiểm thử và không gian tìm kiếm của thuật toán.

Sau bài học, bạn có thể:

- Phân biệt lựa chọn có lặp và không lặp.
- Xác định khi nào thứ tự lựa chọn có ý nghĩa.
- Tính số dãy có độ dài k từ n lựa chọn khi cho phép hoặc cấm lặp.
- Tính số cách chọn một nhóm không xét thứ tự, có hoặc không cho phép lặp.
- Giải thích công thức chỉnh hợp, tổ hợp và tổ hợp lặp.
- Dùng quy tắc nhân và phương pháp sao-vạch để suy ra công thức.
- Mô hình hóa bài toán thực tế và kiểm tra các trường hợp biên như `k=0`, `k>n`.

## 1. Hai câu hỏi cần trả lời trước khi đếm

Giả sử có n lựa chọn phân biệt và cần lấy k lần. Trước khi dùng công thức, hãy trả lời:

1. **Có được chọn lại một lựa chọn đã dùng không?** Nếu có, lựa chọn được phép lặp; nếu không, mỗi lựa chọn chỉ được dùng tối đa một lần.
2. **Đổi thứ tự có tạo ra kết quả mới không?** Nếu có, ta đang đếm dãy hoặc cách sắp xếp có thứ tự; nếu không, ta đang đếm nhóm hoặc đa tập.

Hai câu hỏi độc lập với nhau. Không được suy ra “có lặp” đồng nghĩa với “không xét thứ tự”, hoặc “không lặp” đồng nghĩa với “có thứ tự”.

### Ví dụ phân biệt

Có ba màu `Đỏ`, `Xanh`, `Vàng`, cần chọn hai lần:

- Có thứ tự, có lặp: `Đỏ-Xanh` và `Xanh-Đỏ` khác nhau; `Đỏ-Đỏ` được phép.
- Có thứ tự, không lặp: `Đỏ-Xanh` khác `Xanh-Đỏ`; `Đỏ-Đỏ` bị cấm.
- Không thứ tự, không lặp: `{Đỏ, Xanh}` và `{Xanh, Đỏ}` là cùng một nhóm; `{Đỏ, Đỏ}` bị cấm.
- Không thứ tự, có lặp: `{Đỏ, Đỏ}` được phép và là một lựa chọn khác `{Đỏ, Xanh}`.

Với n lựa chọn và k lần chọn, bốn mô hình có công thức:

| Thứ tự | Lặp | Số cách |
|---|---|---|
| Có | Có | \(n^k\) |
| Có | Không | \(n(n-1)\cdots(n-k+1)=\dfrac{n!}{(n-k)!}\) |
| Không | Không | \(\binom nk=\dfrac{n!}{k!(n-k)!}\) |
| Không | Có | \(\binom{n+k-1}{k}\) |

Các công thức trên giả sử n lựa chọn phân biệt, n dương và k là số nguyên không âm. Trường hợp không lặp cần `k≤n`; nếu `k>n` thì không có cách chọn.

## 2. Có thứ tự và có lặp: quy tắc nhân

Khi mỗi vị trí có thể nhận bất kỳ một trong n lựa chọn và việc đổi vị trí tạo ra kết quả khác, ta có:

\[
\boxed{n^k}
\]

cách tạo một dãy độ dài k.

Lý do là quy tắc nhân:

- Vị trí thứ nhất có n cách chọn.
- Vị trí thứ hai vẫn có n cách vì được phép dùng lại lựa chọn.
- Mỗi vị trí tiếp theo cũng có n cách.
- Có k vị trí nên số dãy là tích của k thừa số n.

\[
\underbrace{n\cdot n\cdots n}_{k\text{ thừa số}}=n^k.
\]

### Ví dụ: mã PIN bốn chữ số

Một mã PIN gồm bốn vị trí, mỗi vị trí là một chữ số từ 0 đến 9. Nếu chữ số có thể lặp và mã bắt đầu bằng 0 vẫn hợp lệ, mỗi vị trí có 10 lựa chọn:

\[
10^4=10\,000.
\]

Có 10.000 mã PIN khác nhau. Mã `0042` được tính là một mã hợp lệ vì đây là chuỗi bốn chữ số, không phải số nguyên được viết theo dạng thông thường.

### Ví dụ: chuỗi bit độ dài k

Mỗi vị trí trong chuỗi bit nhận 0 hoặc 1. Có hai lựa chọn cho mỗi vị trí và các bit có thể lặp:

\[
2^k
\]

chuỗi bit độ dài k. Với `k=8`, có `2⁸=256` chuỗi khác nhau.

### Mô hình tổng quát

Nếu các vị trí có số lựa chọn khác nhau, quy tắc nhân vẫn áp dụng nhưng không nhất thiết là lũy thừa:

\[
N=n_1n_2\cdots n_k.
\]

Ví dụ, một mã gồm hai chữ cái in hoa (26 lựa chọn mỗi vị trí) theo sau bởi ba chữ số (10 lựa chọn mỗi vị trí) có:

\[
26^2\cdot10^3
\]

cách tạo, nếu mọi ký tự đều được phép lặp.

## 3. Có thứ tự và không lặp: chỉnh hợp

Khi thứ tự có ý nghĩa nhưng một lựa chọn chỉ được dùng tối đa một lần, số cách tạo dãy k phần tử từ n phần tử phân biệt là:

\[
\boxed{A_n^k=n(n-1)(n-2)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.}
\]

Đây thường được gọi là **chỉnh hợp chập k của n** hoặc số cách chọn có thứ tự không lặp.

Ở vị trí đầu tiên có n lựa chọn. Sau khi đã dùng một phần tử, vị trí thứ hai còn `n−1` lựa chọn. Vị trí thứ ba còn `n−2` lựa chọn, tiếp tục như vậy đến vị trí thứ k còn `n−k+1` lựa chọn. Áp dụng quy tắc nhân ta thu được công thức.

### Ví dụ: xếp hạng ba người trong cuộc thi

Có 8 thí sinh và cần xác định người đứng nhất, nhì, ba. Mỗi người chỉ nhận một vị trí và các vị trí khác nhau có ý nghĩa:

\[
A_8^3=8\cdot7\cdot6=336.
\]

Có 336 kết quả xếp hạng. Kết quả An nhất, Bình nhì, Chi ba khác kết quả Bình nhất, An nhì, Chi ba.

### Ví dụ: mã gồm các chữ số khác nhau

Một mã gồm 4 chữ số, lấy từ 10 chữ số 0–9, không cho phép lặp và cho phép chữ số đầu là 0. Số mã là:

\[
A_{10}^4=10\cdot9\cdot8\cdot7=5040.
\]

Nếu đề bài yêu cầu mã là số có bốn chữ số theo nghĩa số nguyên, chữ số đầu không được là 0. Khi đó vị trí đầu có 9 lựa chọn (1–9), ba vị trí sau lần lượt có 9, 8, 7 lựa chọn:

\[
9\cdot9\cdot8\cdot7=4536.
\]

Hai kết quả khác nhau vì điều kiện về chữ số đầu khác nhau.

### Trường hợp k lớn hơn n

Nếu `k>n` và không cho phép lặp, không thể tạo dãy có k vị trí từ n lựa chọn phân biệt:

\[
A_n^k=0\quad\text{khi }k>n.
\]

Không được dùng tích `n(n−1)...` tiếp tục qua các thừa số âm; công thức chỉnh hợp ở dạng giai thừa được áp dụng trực tiếp khi `0≤k≤n`.

## 4. Không thứ tự và không lặp: tổ hợp

Khi chỉ quan tâm nhóm gồm những phần tử nào, còn thứ tự liệt kê không quan trọng, và mỗi phần tử chỉ được chọn một lần, ta dùng **tổ hợp chập k của n**:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}.}
\]

Ta có thể suy ra công thức từ chỉnh hợp. Có `A_n^k` dãy có thứ tự. Nhưng mỗi nhóm gồm k phần tử phân biệt có đúng `k!` cách sắp xếp. Vì thứ tự không tạo ra nhóm mới, ta chia cho `k!`:

\[
\binom nk=\frac{A_n^k}{k!}
=\frac{n!}{k!(n-k)!}.
\]

### Ví dụ: chọn một đội ba người

Từ 8 người, chọn 3 người vào một đội, không phân vai. Một nhóm gồm An, Bình, Chi chỉ là một đội dù danh sách được viết theo thứ tự nào:

\[
\binom83=\frac{8!}{3!5!}=56.
\]

Có 56 đội khác nhau.

### Ví dụ: chọn môn học tự chọn

Một sinh viên chọn 2 môn trong 6 môn tự chọn, không xét thứ tự đăng ký và không thể chọn cùng một môn hai lần:

\[
\binom62=15.
\]

### Tính chất đối xứng

Chọn k phần tử để đưa vào nhóm tương đương với chọn `n−k` phần tử để loại ra. Vì vậy:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Tính chất này hữu ích khi k gần n: đôi khi tính `C(n,n−k)` ngắn gọn hơn tính trực tiếp `C(n,k)`.

## 5. Không thứ tự và có lặp: tổ hợp lặp

Giả sử có n loại lựa chọn phân biệt và cần lấy k phần tử, cho phép lấy nhiều lần cùng một loại nhưng không quan tâm thứ tự. Ta đang chọn một **đa tập** có kích thước k từ n loại.

Số cách là:

\[
\boxed{\binom{n+k-1}{k}
=\binom{n+k-1}{n-1}.}
\]

Đây là **tổ hợp lặp** (combinations with repetition).

### Suy ra công thức bằng phương pháp sao-vạch

Gọi `xᵢ` là số lần chọn loại i. Ta cần đếm số nghiệm nguyên không âm của:

\[
x_1+x_2+\cdots+x_n=k,
\qquad x_i\ge0.
\]

Mỗi nghiệm mô tả chính xác một lựa chọn không xét thứ tự: `x₁` phần tử loại 1, `x₂` phần tử loại 2, v.v.

Ta biểu diễn k phần tử được chọn bằng k dấu sao `*`. Dùng `n−1` dấu vạch `|` để chia dãy sao thành n nhóm:

- Số sao trước vạch thứ nhất là `x₁`.
- Số sao giữa vạch thứ nhất và thứ hai là `x₂`.
- Tiếp tục cho đến nhóm thứ n.
- Hai vạch đứng cạnh nhau biểu diễn một loại được chọn 0 lần; vạch ở đầu hoặc cuối cũng cho phép nhóm rỗng.

Ví dụ với `n=3`, `k=4`:

```text
**|*|*
```

biểu diễn `(x₁,x₂,x₃)=(2,1,1)`. Dãy:

```text
|****|
```

biểu diễn `(0,4,0)`.

Mỗi cách chọn tương ứng với một dãy gồm k dấu sao và `n−1` dấu vạch. Tổng số ký hiệu là `n+k−1`. Chọn k vị trí đặt sao (các vị trí còn lại là vạch), nên số cách là:

\[
\binom{n+k-1}{k}.
\]

### Ví dụ: chọn bánh có ba hương vị

Một cửa hàng có 5 hương vị kem. Khách chọn 3 viên, được phép chọn cùng hương vị nhiều lần và không phân biệt thứ tự các viên. Ta có `n=5`, `k=3`:

\[
\binom{5+3-1}{3}=\binom73=35.
\]

Có 35 cách chọn. Ví dụ ba viên vani là một lựa chọn; hai viên vani và một viên dâu là một lựa chọn khác, bất kể thứ tự lấy kem.

### Khi mỗi loại có giới hạn số lần chọn

Công thức tổ hợp lặp giả định mỗi loại có thể được chọn không giới hạn, ngoại trừ tổng số phần tử là k. Nếu loại i chỉ có thể chọn tối đa `mᵢ` lần, ta cần đếm nghiệm:

\[
0\le x_i\le m_i,\qquad \sum_{i=1}^{n}x_i=k.
\]

Đây là bài toán khác; không thể áp dụng trực tiếp `C(n+k−1,k)` nếu giới hạn từng loại có thể bị vi phạm.

## 6. So sánh bốn mô hình qua cùng một tình huống

Có 4 loại topping phân biệt và cần lấy 3 phần. Số cách thay đổi tùy việc thứ tự có ý nghĩa và có cho phép lặp hay không:

| Mô hình | Diễn giải | Công thức | Kết quả |
|---|---|---:|---:|
| Có thứ tự, có lặp | Ba vị trí topping, có thể dùng lại loại | `4³` | 64 |
| Có thứ tự, không lặp | Xếp ba loại khác nhau vào ba vị trí | `4·3·2` | 24 |
| Không thứ tự, không lặp | Chọn ba loại topping khác nhau | `C(4,3)` | 4 |
| Không thứ tự, có lặp | Chọn ba phần từ bốn loại, cho phép trùng loại | `C(6,3)` | 20 |

Ví dụ này cho thấy chỉ thay đổi một điều kiện trong đề bài có thể làm số kết quả thay đổi đáng kể. Khi mô hình hóa, hãy nói rõ “một lựa chọn” là một loại, một vật thể cụ thể hay một vị trí trong dãy.

## 7. Trường hợp k bằng 0 và các quy ước biên

Nếu cần chọn 0 phần tử, chỉ có đúng một cách: không chọn gì. Vì vậy:

\[
\binom n0=1,\qquad n^0=1\quad(n>0).
\]

Với chỉnh hợp:

\[
A_n^0=\frac{n!}{n!}=1.
\]

Với tổ hợp lặp và n dương:

\[
\binom{n+0-1}{0}=1.
\]

Kết quả này phù hợp với việc có một dãy rỗng hoặc một nhóm rỗng.

Nếu `n=0` và `k>0`, không có lựa chọn nào để lấy nên số cách bằng 0. Các công thức tổ hợp lặp ở trên được phát biểu cho `n≥1`; trường hợp không có loại lựa chọn cần xử lý riêng.

## 8. Đếm có lặp theo thứ tự khi số lần xuất hiện bị giới hạn

Một số bài toán vẫn xét thứ tự nhưng không cho phép một lựa chọn xuất hiện quá một số lần cố định. Khi đó công thức `n^k` không còn phù hợp nếu giới hạn có thể bị vượt.

Ví dụ, chuỗi độ dài 4 trên bảng chữ cái `{A,B,C}` có điều kiện mỗi ký tự xuất hiện không quá hai lần. Ta có thể đếm bằng cách phân loại theo số lần xuất hiện hoặc dùng hệ số đa thức. Nếu số lần xuất hiện của A, B, C lần lượt là `a,b,c` với:

\[
a+b+c=4,
\]

thì số chuỗi ứng với bộ số lần xuất hiện đó là:

\[
\frac{4!}{a!b!c!}.
\]

Chỉ cộng các bộ `(a,b,c)` thỏa `0≤a,b,c≤2`. Các kiểu phân bố hợp lệ là dạng `(2,2,0)` và `(2,1,1)`, kể cả các hoán vị của từng bộ:

- Có 3 cách chọn ký tự không xuất hiện trong kiểu `(2,2,0)`; mỗi kiểu tạo `4!/(2!2!)=6` chuỗi.
- Có 3 cách chọn ký tự xuất hiện hai lần trong kiểu `(2,1,1)`; mỗi kiểu tạo `4!/(2!1!1!)=12` chuỗi.

Tổng số chuỗi là:

\[
3\cdot6+3\cdot12=54.
\]

Đây là ứng dụng của hệ số đa thức; cần xác định rõ số lần lặp cho từng loại thay vì dùng công thức lựa chọn không hạn chế.

## 9. Ứng dụng trong khoa học máy tính

### Không gian mã và mật khẩu

Một mật khẩu có k ký tự, mỗi vị trí chọn từ bảng chữ cái gồm n ký tự, cho phép lặp thì có `nᵏ` khả năng. Nếu không cho phép lặp, số khả năng là `Aₙᵏ` khi `k≤n`.

Ví dụ, mật khẩu 6 ký tự dùng 26 chữ cái thường và cho phép lặp có:

\[
26^6
\]

khả năng. Nếu chính sách cấm lặp, số khả năng giảm còn:

\[
A_{26}^{6}=26\cdot25\cdot24\cdot23\cdot22\cdot21.
\]

Khi đánh giá không gian tìm kiếm, cần phân biệt chuỗi có thứ tự với tập ký tự không thứ tự. Mật khẩu là chuỗi nên thứ tự ký tự có ý nghĩa.

### Chọn tập kiểm thử

Nếu cần chọn k trường hợp kiểm thử khác nhau từ n trường hợp đã xác định và không quan tâm thứ tự chạy, số bộ kiểm thử là `C(n,k)`. Nếu mỗi lần chạy chọn một trường hợp, được phép chạy lại và thứ tự chạy được ghi nhận, số chuỗi chạy dài k là `nᵏ`.

Hai con số trả lời hai câu hỏi khác nhau: số tập kiểm thử được chọn và số lịch chạy kiểm thử.

### Cấu hình phân bổ tài nguyên

Phân bổ k đơn vị giống nhau cho n máy, không giới hạn số đơn vị mỗi máy, tương đương tìm nghiệm nguyên không âm:

\[
x_1+\cdots+x_n=k.
\]

Số cách phân bổ là `C(n+k−1,k)`. Nếu các máy được xem là phân biệt và thứ tự phân bổ từng đơn vị có ý nghĩa, mô hình sẽ khác; cần xác định đơn vị tài nguyên có phân biệt hay không.

### Đếm các cấu hình trong thuật toán vét cạn

Một thuật toán vét cạn có thể duyệt mọi chuỗi độ dài k trên n giá trị, tạo mọi hoán vị k phần tử, hoặc tạo mọi tập con kích thước k. Số trạng thái cần xét lần lượt có thể là `nᵏ`, `Aₙᵏ` hoặc `C(n,k)`. Nhận diện đúng mô hình giúp ước lượng kích thước không gian tìm kiếm trước khi cài đặt.

## 10. Cách chọn công thức trong một bài toán

Hãy mô tả kết quả cần đếm trước khi tính:

1. **Xác định các lựa chọn phân biệt:** có bao nhiêu loại hoặc phần tử có thể chọn? Gọi số đó là n.
2. **Xác định số lần chọn:** cần tạo bao nhiêu vị trí, lấy bao nhiêu phần tử hoặc chọn nhóm kích thước bao nhiêu? Gọi số đó là k.
3. **Xét thứ tự:** đổi chỗ hai phần tử có tạo ra kết quả khác không?
4. **Xét lặp:** một lựa chọn đã dùng có được dùng lại không?
5. **Kiểm tra giới hạn bổ sung:** có điều kiện về vị trí đầu, số lần xuất hiện, số lượng tồn kho hoặc loại phần tử nào bị cấm không?
6. **Chọn công thức:** dùng bảng bốn trường hợp để xác định mô hình cơ bản.
7. **Kiểm tra biên:** xét `k=0`, `k>n` khi không lặp và các trường hợp đặc biệt của đề.
8. **Kiểm tra bằng ví dụ nhỏ:** liệt kê trực tiếp khi n và k nhỏ để xác nhận công thức không đếm trùng hoặc bỏ sót.

| Dấu hiệu trong đề | Mô hình thường gặp |
|---|---|
| Mã, chuỗi, vị trí, thứ hạng | Có thứ tự |
| Nhóm, đội, tập con, ủy ban | Không thứ tự |
| Được dùng lại, có thể chọn cùng loại nhiều lần | Có lặp |
| Mỗi người/vật chỉ chọn một lần, các phần tử khác nhau | Không lặp |
| Phân chia vật giống nhau vào các nhóm phân biệt | Không thứ tự theo đơn vị, thường dùng sao-vạch |

Các từ khóa chỉ là gợi ý. Cần đọc ý nghĩa của kết quả: hai cách liệt kê khác thứ tự có được xem là hai kết quả khác nhau không?

## 11. Những lỗi thường gặp

- **Nhầm thứ tự với lặp:** đây là hai điều kiện độc lập, tạo ra bốn trường hợp khác nhau.
- **Dùng `nᵏ` cho lựa chọn không lặp:** công thức này cho phép mỗi vị trí có lại n lựa chọn.
- **Dùng chỉnh hợp khi chỉ cần chọn nhóm:** nếu thứ tự không quan trọng, mỗi nhóm đã bị đếm `k!` lần.
- **Dùng tổ hợp `C(n,k)` khi được chọn lặp:** công thức này yêu cầu các phần tử khác nhau.
- **Dùng tổ hợp lặp khi thứ tự quan trọng:** sao-vạch đếm số lượng mỗi loại, không đếm thứ tự sắp xếp.
- **Quên điều kiện `k≤n` khi không lặp:** nếu k lớn hơn n thì số cách bằng 0.
- **Cấm chữ số 0 ở đầu mà không có lý do:** mã PIN có thể bắt đầu bằng 0; số có k chữ số thì không.
- **Chia cho `k!` hai lần:** chỉnh hợp đã đếm thứ tự; chỉ chia `k!` khi chuyển sang nhóm không thứ tự gồm k phần tử phân biệt.
- **Dùng công thức tổ hợp lặp cho kho có giới hạn:** nếu mỗi loại có số lượng tối đa, cần thêm ràng buộc.
- **Không phân biệt loại và vật thể:** hai vật cùng loại nhưng là hai vật thể riêng có thể được xem là phân biệt trong một bài toán khác.
- **Không kiểm tra trường hợp nhỏ:** liệt kê các kết quả khi n=2 hoặc 3 thường giúp nhận ra công thức sai.

## 12. Bài tập tự kiểm tra

**Bài 1 – Có thứ tự, có lặp.** Có 5 ký hiệu khác nhau. Hỏi tạo được bao nhiêu chuỗi độ dài 4 nếu mỗi ký hiệu được dùng lại tùy ý? Giải thích vai trò của quy tắc nhân.

**Bài 2 – Có thứ tự, không lặp.** Từ 9 người, chọn người đứng nhất, nhì và ba. Có bao nhiêu kết quả xếp hạng? Điều gì thay đổi nếu ba người chỉ được chọn thành một đội?

**Bài 3 – Không thứ tự, không lặp.** Một lớp có 12 sinh viên, chọn 4 người vào nhóm dự án không phân vai. Tính số nhóm.

**Bài 4 – Không thứ tự, có lặp.** Một quán có 6 loại bánh. Khách mua 5 chiếc, được mua nhiều chiếc cùng loại và không xét thứ tự. Có bao nhiêu cách mua nếu nguồn cung không giới hạn?

**Bài 5 – Mã số.** Một mã có 5 chữ số lấy từ 0 đến 9, cho phép lặp. Tính số mã nếu chữ số đầu được phép là 0, rồi tính lại nếu mã phải biểu diễn số có đúng 5 chữ số.

**Bài 6 – Sao-vạch.** Dùng phương pháp sao-vạch để đếm số nghiệm nguyên không âm của `x₁+x₂+x₃+x₄=7`. Giải thích vì sao có 3 vạch và 7 sao.

**Bài 7 – Chọn công thức.** Với mỗi tình huống sau, hãy xác định có thứ tự hay không, có lặp hay không, rồi viết công thức: (a) tạo chuỗi 3 ký tự từ 8 ký tự; (b) chọn 3 người từ 8 người; (c) xếp 3 người vào 3 ghế; (d) chọn 3 viên kẹo từ 8 loại, có thể lấy cùng loại nhiều lần.

**Bài 8 – Kiểm tra điều kiện.** Có 4 lựa chọn phân biệt và cần tạo dãy 6 phần tử không lặp. Có bao nhiêu cách? Giải thích vì sao không thể áp dụng công thức chỉnh hợp với tích các thừa số giảm dần.

**Bài tập tổng hợp:** Một hệ thống cần tạo mã gồm 3 chữ cái từ 5 chữ cái và 2 chữ số từ 10 chữ số. Hãy tính số mã nếu mọi vị trí đều cho phép lặp; tính lại nếu không ký tự nào được lặp trong toàn bộ mã; sau đó tính số cách chọn một tập gồm 3 chữ cái khác nhau từ 5 chữ cái và một tập gồm 2 chữ số khác nhau từ 10 chữ số khi không xét thứ tự bên trong từng tập. Nêu rõ vì sao ba mô hình dùng ba biểu thức đếm khác nhau.

Lựa chọn có lặp hay không lặp quyết định số lựa chọn còn lại ở mỗi bước; thứ tự có ý nghĩa hay không quyết định ta giữ nguyên các cách sắp xếp hay chia cho số hoán vị tương ứng. Hãy xác định hai điều kiện này trước, kiểm tra các giới hạn bổ sung và chỉ sau đó mới áp dụng công thức đếm.
