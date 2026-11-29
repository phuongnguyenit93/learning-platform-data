# Đối tượng, cấu trúc, quan hệ và phép biến đổi trong mô hình toán

Khi mô tả một hệ thống bằng toán học, ta cần trả lời bốn câu hỏi: có những thứ gì, chúng được tổ chức ra sao, chúng liên hệ với nhau thế nào và chúng có thể thay đổi bằng cách nào. Bốn câu hỏi này tương ứng với **đối tượng**, **cấu trúc**, **quan hệ** và **phép biến đổi**.

Trong khoa học máy tính, cách nhìn này xuất hiện từ những việc rất quen thuộc: mô tả dữ liệu đầu vào, thiết kế cơ sở dữ liệu, biểu diễn mạng máy tính, xác định điều kiện hợp lệ của chương trình và lập luận xem một thao tác có giữ hệ thống đúng hay không. Ta không cần mô hình hóa mọi chi tiết của thế giới thực. Ta cần chọn những chi tiết có ảnh hưởng đến câu hỏi đang giải quyết và diễn đạt chúng đủ chính xác để suy luận.

Bài học thuộc chương **Bản đồ nền tảng toán**, xây dựng ngôn ngữ chung để tiếp cận logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc. Các ký hiệu trong bài được giới thiệu tại chỗ; mục tiêu trước mắt là biết đọc và tự tạo một mô hình nhỏ.

## 1. Bốn thành phần của một mô hình

Xét một thư viện cho mượn sách. Muốn biết một độc giả có thể mượn một bản sách hay không, ta cần biết:

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong thư viện |
|---|---|---|
| Đối tượng | Những thực thể nào được xét? | Độc giả An, độc giả Bình, bản sách B01, bản sách B02 |
| Cấu trúc | Chúng được tổ chức bằng hình thức nào? | Tập độc giả, tập bản sách, tập các lượt mượn hiện tại |
| Quan hệ | Những đối tượng nào liên hệ với nhau? | An đang mượn B01 |
| Phép biến đổi | Một thao tác làm trạng thái thay đổi thế nào? | Cho An mượn B02 hoặc ghi nhận An trả B01 |

Bốn vai trò này có liên hệ chặt chẽ. Một quan hệ cũng có thể được coi là đối tượng khi ta lưu nó, truyền nó vào một hàm hoặc so sánh nó với quan hệ khác. Một cấu trúc có thể chứa nhiều quan hệ và phép toán. Vì vậy, đây là các góc nhìn để phân tích mô hình, không phải bốn ngăn hoàn toàn tách biệt.

Một cách mô tả ngắn gọn là:

```text
Chọn đối tượng và miền giá trị
          ↓
Chọn cách tổ chức dữ liệu
          ↓
Đặt quan hệ và các điều kiện hợp lệ
          ↓
Định nghĩa những thay đổi được phép
          ↓
Kiểm tra mô hình trả lời đúng câu hỏi ban đầu
```

Không phải bài toán nào cũng cần tất cả các thành phần với cùng mức chi tiết. Bài toán đếm số sinh viên có thể chỉ cần một tập hợp. Bài toán điều phối mượn sách cần thêm trạng thái và quy tắc thay đổi trạng thái.

## 2. Đối tượng: ta đang nói đến những gì?

### 2.1. Miền đang xét quyết định ý nghĩa

Một **đối tượng** là thứ ta chọn để nói đến trong mô hình: số, chuỗi, người dùng, bản sách, đỉnh của đồ thị, tập hợp hoặc thậm chí một hàm.

Ta thường gom các đối tượng cùng loại vào một **miền**. Chẳng hạn:

- `U` là tập các độc giả đã đăng ký.
- `B` là tập các bản sách thuộc thư viện.
- `Z` hay `ℤ` là tập số nguyên.
- `Σ*` là tập các chuỗi hữu hạn tạo từ một bảng ký tự `Σ` đã chọn.

Ký hiệu `x ∈ U` đọc là “x thuộc U”. Nó cho biết x là một đối tượng trong miền U đang xét.

Miền không phải phần trang trí. Cùng một biểu thức có thể mang ý nghĩa khác khi thay miền:

| Phát biểu | Khi xét số nguyên | Khi xét số thực |
|---|---|---|
| Tìm x sao cho `2x = 1` | Không có nghiệm | Có nghiệm `x = 1/2` |
| Tìm x sao cho `x² = 2` | Không có nghiệm | Có hai nghiệm `√2` và `−√2` |

Một mô tả như “nhận vào một số” chưa đủ để xác định hợp đồng của chương trình. Cần biết số nguyên hay số thực, có chấp nhận số âm hay không và dùng biểu diễn hữu hạn nào trong máy tính.

### 2.2. Danh tính khác thuộc tính

Thư viện có hai bản của cùng một tựa sách:

```text
B01: tựa sách = Nhập môn thuật toán
B02: tựa sách = Nhập môn thuật toán
```

B01 và B02 là hai đối tượng khác nhau dù chúng có cùng tựa sách. Một người có thể mượn B01 trong khi B02 vẫn nằm trên giá.

Nếu dùng tựa sách làm danh tính, mô hình có thể gộp nhầm hai bản thành một. Nếu dùng mã định danh cho từng bản, ta có thể phân biệt chúng. Mã ISBN thường gắn với một ấn bản sách; mô hình quản lý từng bản vật lý vẫn cần cách phân biệt các bản thuộc cùng ấn bản.

Điều này dẫn đến một câu hỏi quan trọng: **khi nào ta coi hai giá trị là bằng nhau?**

- Với bản sách: có thể dựa trên mã bản sách.
- Với tập hợp: hai tập bằng nhau nếu có đúng cùng các phần tử.
- Với dãy: hai dãy bằng nhau nếu cùng độ dài và các phần tử ở từng vị trí tương ứng bằng nhau.
- Với phân số biểu diễn số hữu tỉ: `1/2` và `2/4` biểu diễn cùng một giá trị, dù hai cặp số nguyên `(1,2)` và `(2,4)` khác nhau.

Không có một quy tắc so sánh duy nhất dùng được cho mọi loại đối tượng. Mô hình phải xác định đối tượng đại diện cho điều gì và ý nghĩa của sự bằng nhau tương ứng.

### 2.3. Trừu tượng hóa là lựa chọn có mục đích

Nếu chỉ xét quyền mượn sách, màu áo của độc giả có thể không liên quan. Nếu xét việc tìm người trong ảnh camera, thuộc tính đó có thể lại cần thiết.

Một mô hình tốt không nhất thiết chứa nhiều chi tiết nhất. Nó phải giữ lại những khác biệt có thể làm thay đổi kết quả của bài toán. Ta có thể kiểm tra một lựa chọn bằng câu hỏi:

> Nếu bỏ chi tiết này, có hai tình huống cần xử lý khác nhau nhưng lại trở nên không phân biệt được trong mô hình hay không?

Nếu câu trả lời là có, việc bỏ chi tiết có thể khiến mô hình quá thô. Trong thư viện, bỏ mã bản sách khiến tình huống “B01 đang được mượn, B02 còn rảnh” khó được biểu diễn chính xác.

## 3. Cấu trúc: các đối tượng được tổ chức thế nào?

Cùng một nhóm giá trị có thể tạo thành các cấu trúc khác nhau. Lựa chọn cấu trúc quyết định thông tin nào được giữ lại.

### 3.1. Tập hợp, bộ có thứ tự và dãy

**Tập hợp** mô tả sự có mặt của phần tử, không ghi thứ tự và không ghi số lần xuất hiện:

```text
{An, Bình} = {Bình, An}
{An, An, Bình} = {An, Bình}
```

**Bộ có thứ tự** phân biệt vai trò theo vị trí. Với cặp `(b, u)`, ta có thể quy ước vị trí thứ nhất là bản sách, vị trí thứ hai là độc giả. Đổi chỗ tạo ra một cặp có ý nghĩa khác, hoặc một cặp không đúng kiểu dữ liệu của mô hình.

**Dãy** giữ thứ tự và có thể có phần tử lặp:

```text
[An, Bình, An] ≠ [Bình, An, An]
[An, Bình, An] ≠ [An, Bình]
```

| Nhu cầu | Cấu trúc phù hợp ở mức mô hình | Thông tin cần giữ |
|---|---|---|
| Danh sách người đã đăng ký, mỗi người xuất hiện một lần | Tập hợp | Thành viên |
| Hàng chờ nhận sách | Dãy | Thứ tự và từng vị trí trong hàng |
| Cặp “bản sách, người mượn” | Bộ có thứ tự | Vai trò của mỗi thành phần |
| Số lượng mỗi tựa sách đã bán | Đa tập hoặc hàm đếm | Số lần xuất hiện |

Nếu dùng tập hợp để mô tả hàng chờ, ta sẽ mất thông tin ai đến trước. Nếu dùng tập hợp để thống kê các mặt hàng trong giỏ, ta cần thêm số lượng hoặc chuyển sang cấu trúc khác để phân biệt mua một chiếc và mua ba chiếc.

### 3.2. Một cấu trúc thường có nhiều thành phần

Mô hình một đồ thị đơn vô hướng có thể được viết:

```text
G = (V, E)
```

Trong đó `V` là tập đỉnh và `E` là tập cạnh; mỗi cạnh là một tập gồm hai đỉnh khác nhau. Ví dụ:

```text
V = {A, B, C}
E = {{A, B}, {B, C}}
```

Chỉ biết `V` chưa đủ để biết đồ thị. Với cùng tập đỉnh, ta có thể có nhiều tập cạnh khác nhau. Nếu mô hình là đồ thị có hướng, cạnh được biểu diễn bằng cặp có thứ tự, chẳng hạn `(A, B)`; lúc đó hướng của cạnh mang thông tin.

Ví dụ này cho thấy một **cấu trúc toán học** có thể gồm một hoặc nhiều tập nền cùng các quan hệ hay phép toán được chỉ định trên chúng. Không cần học thuộc một định nghĩa quá rộng ngay từ đầu; cần nhận ra rằng “có những đối tượng nào” thường chưa đủ. Ta còn phải nói rõ cách tổ chức và tương tác giữa chúng.

### 3.3. Cấu trúc toán học và cách cài đặt

Một tập độc giả có thể được cài đặt bằng nhiều cách: mảng với kiểm tra trùng, bảng băm hoặc bảng trong cơ sở dữ liệu có khóa duy nhất. Các cách cài đặt này có thể khác nhau về bộ nhớ và tốc độ truy vấn nhưng cùng hướng đến một ý nghĩa mô hình: mỗi độc giả là một phần tử, không phụ thuộc vào vị trí lưu trữ.

Tách hai lớp này giúp ta đặt câu hỏi rõ hơn:

- Về mô hình: có được phép xuất hiện hai độc giả cùng mã định danh không?
- Về biểu diễn: dùng cấu trúc lưu trữ nào để ngăn hoặc phát hiện việc đó?
- Về thuật toán: thao tác kiểm tra và thêm mới cần bao nhiêu công việc khi dữ liệu tăng?

Nền tảng toán học giúp ta xác định nghĩa và tính đúng đắn trước khi phân tích hiệu quả cài đặt.

## 4. Quan hệ: những đối tượng nào liên hệ với nhau?

### 4.1. Quan hệ là tập các cặp thỏa điều kiện

Với hai tập `A` và `B`, **tích Descartes** `A × B` là tập tất cả các cặp có thứ tự `(a, b)` trong đó `a ∈ A` và `b ∈ B`.

Ví dụ:

```text
A = {An, Bình}
B = {B01, B02}

A × B = {
  (An, B01), (An, B02),
  (Bình, B01), (Bình, B02)
}
```

Một **quan hệ hai ngôi từ A đến B** là một tập con của `A × B`. Ta viết `R ⊆ A × B`, trong đó `⊆` nghĩa là “là tập con của”.

Nếu quy ước `(u, b) ∈ R` có nghĩa là “độc giả u đang mượn bản sách b”, thì:

```text
R = {(An, B01), (An, B02)}
```

biểu diễn việc An đang mượn hai bản, còn Bình chưa mượn bản nào. Các cặp không thuộc R là những liên hệ không tồn tại trong trạng thái này.

Quan hệ có thể được diễn đạt tương đương bằng một điều kiện đúng/sai:

```text
Borrowing(u, b) đúng khi và chỉ khi (u, b) ∈ R
```

Cách nhìn tập các cặp thuận tiện cho thao tác trên dữ liệu. Cách nhìn điều kiện đúng/sai thuận tiện cho việc viết quy tắc và lập luận bằng logic.

### 4.2. Cần phân biệt ý nghĩa với tính chất

Khi quan hệ được đặt trên cùng một tập `A`, tức `R ⊆ A × A`, ta có thể hỏi các tính chất sau:

| Tính chất | Nội dung | Ví dụ |
|---|---|---|
| Phản xạ | Mỗi a đều có quan hệ với chính nó | `a ≤ a` trên số nguyên |
| Đối xứng | Nếu a liên hệ với b thì b liên hệ với a | “a cùng lớp với b”, khi mỗi người có lớp xác định |
| Bắc cầu | Nếu a liên hệ với b và b liên hệ với c thì a liên hệ với c | `a ≤ b` và `b ≤ c` kéo theo `a ≤ c` |

Những tính chất này cần được kiểm tra từ định nghĩa, không suy ra chỉ từ cách gọi tự nhiên. Chẳng hạn:

- “a theo dõi b” trên mạng xã hội không bắt buộc đối xứng.
- “a là bạn trực tiếp của b” không bắt buộc bắc cầu.
- “a nhỏ hơn b” trên số nguyên có tính bắc cầu nhưng không phản xạ.

Phản xạ, đối xứng và bắc cầu là ngôn ngữ để diễn đạt quy tắc chính xác. Không phải quan hệ nào cũng cần có cả ba tính chất.

### 4.3. Quan hệ không bắt buộc chọn duy nhất một kết quả

Trong quan hệ mượn sách, một độc giả có thể liên hệ với nhiều bản sách. Ngược lại, nếu quy định mỗi bản chỉ được một người mượn tại một thời điểm, thì mỗi bản liên hệ với nhiều nhất một độc giả trong trạng thái hiện tại.

Đây là hai hướng kiểm tra khác nhau:

```text
Từ một độc giả → có thể có nhiều bản sách.
Từ một bản sách → có nhiều nhất một người mượn hiện tại.
```

Khi đọc dữ liệu dạng cặp, luôn xác định ý nghĩa của từng vị trí và yêu cầu duy nhất theo hướng nào. Nhầm hướng dễ dẫn đến việc vô tình giới hạn mỗi độc giả chỉ được mượn một bản.

## 5. Phép biến đổi: từ đầu vào đến đầu ra

### 5.1. Hàm là một dạng quan hệ có điều kiện duy nhất

Một hàm `f: A → B` gán **mỗi** phần tử của A với **đúng một** phần tử của B.

Ví dụ:

```text
title: B → T
```

Trong đó `B` là tập bản sách và `T` là tập tựa sách. Mỗi bản sách có một tựa sách xác định trong mô hình này, nên `title` là hàm. Hai bản khác nhau có thể có cùng tựa; hàm không yêu cầu các đầu vào khác nhau phải cho đầu ra khác nhau.

Ba điều cần phân biệt:

1. Mọi đầu vào trong miền A đều phải có đầu ra.
2. Mỗi đầu vào chỉ có một đầu ra.
3. Không bắt buộc mọi phần tử của B đều được dùng làm đầu ra.

Nếu một bản sách có hai tựa đang cùng được coi là giá trị chính thức mà mô hình không có cách chọn, quy tắc `title` chưa xác định được một hàm như đã khai báo. Ta cần sửa mô hình, chẳng hạn phân biệt tựa chính với tựa thay thế hoặc cho đầu ra là một tập các tựa.

### 5.2. Hàm bộ phận và điều kiện đầu vào

Ta có thể muốn viết:

```text
borrower(b) = người đang mượn bản sách b
```

Nhưng một bản chưa được mượn sẽ không có người mượn. Quy tắc này không phải hàm toàn phần từ toàn bộ B vào U.

Có ít nhất hai cách mô tả chính xác:

- Dùng một **hàm bộ phận** từ B đến U, chỉ xác định trên những bản đang được mượn.
- Dùng một hàm toàn phần từ B vào `U ∪ {NONE}`, trong đó `NONE` là một giá trị riêng, không phải độc giả nào, biểu thị chưa có người mượn.

Hai lựa chọn có cách biểu diễn khác nhau nhưng đều có thể hợp lý nếu được dùng nhất quán. Khi cài đặt, giá trị `null`, kiểu tùy chọn hoặc một kiểu kết quả riêng là các quyết định về biểu diễn; chúng phải phù hợp với hợp đồng của mô hình.

Điều tương tự xuất hiện với phép chia. Quy tắc `f(x) = 1/x` trên số thực cần loại `x = 0` khỏi miền xác định hoặc mô tả rõ trường hợp đó bằng một loại kết quả phù hợp.

### 5.3. Biến đổi trạng thái cần nhiều hơn tên thao tác

Một thao tác như “mượn sách” có thể được mô tả bằng ba phần:

- **Tiền điều kiện**: điều phải đúng trước thao tác.
- **Hậu điều kiện**: điều phải đúng nếu thao tác hoàn tất thành công.
- **Bất biến**: điều cần đúng trong mọi trạng thái hợp lệ và phải được các thao tác bảo toàn.

Ví dụ:

```text
Thao tác: cho độc giả u mượn bản b

Tiền điều kiện:
  u đã đăng ký;
  b thuộc thư viện;
  b chưa được ai mượn.

Hậu điều kiện:
  u đang mượn b;
  những lượt mượn hiện tại khác vẫn giữ nguyên.

Bất biến:
  một bản sách có nhiều nhất một người mượn hiện tại.
```

Câu “u đang mượn b sau thao tác” chưa đủ để đặc tả toàn bộ thay đổi. Một chương trình xóa hết các lượt mượn khác rồi thêm `(u, b)` vẫn làm câu đó đúng, nhưng không đáp ứng hành vi mong muốn. Mô tả phần giữ nguyên giúp đặc tả đầy đủ hơn.

Không phải mọi phép biến đổi đều là một hàm xác định duy nhất kết quả. Nếu hệ thống được phép chọn ngẫu nhiên hoặc có nhiều kết quả hợp lệ, ta có thể dùng một quan hệ giữa trạng thái trước và trạng thái sau. Một thao tác xác định là trường hợp mà đầu vào hợp lệ quyết định duy nhất trạng thái kết quả.

## 6. Xây dựng trọn vẹn một mô hình mượn sách

Để nhìn thấy cách bốn thành phần phối hợp, ta xây dựng một mô hình nhỏ. Mô hình này chỉ xét độc giả, bản sách và việc mượn hiện tại; chưa xét hạn trả, phạt trễ, đặt trước hay nhiều chi nhánh.

### 6.1. Đối tượng và trạng thái

Chọn:

```text
U = tập độc giả đã đăng ký
B = tập bản sách thuộc thư viện
R ⊆ U × B = quan hệ mượn hiện tại
S = (U, B, R) = trạng thái hệ thống
```

Quy ước xuyên suốt phần này là **độc giả đứng trước, bản sách đứng sau** trong mỗi cặp của R.

Một trạng thái cụ thể:

```text
U = {An, Bình}
B = {B01, B02, B03}
R = {(An, B01)}
```

Từ đó suy ra An đang mượn B01, Bình chưa mượn bản nào, B02 và B03 chưa được mượn. Ta chỉ suy ra các kết luận này vì đã định nghĩa R là dữ liệu đầy đủ về những lượt mượn hiện tại trong phạm vi hệ thống.

### 6.2. Điều kiện hợp lệ

Ta yêu cầu hai nhóm điều kiện:

**Điều kiện về miền:** mọi cặp trong R đều dùng độc giả thuộc U và bản sách thuộc B. Điều này chính là `R ⊆ U × B`.

**Điều kiện duy nhất người mượn:** nếu `(u₁, b) ∈ R` và `(u₂, b) ∈ R` thì `u₁ = u₂`.

Điều kiện thứ hai không cấm An mượn cả B01 và B02. Nó chỉ cấm một bản cụ thể đồng thời gắn với hai độc giả khác nhau.

Ví dụ sau không hợp lệ:

```text
R_bad = {(An, B01), (Bình, B01)}
```

R_bad vẫn là tập con của `U × B`, nhưng vi phạm quy tắc duy nhất người mượn. Vì vậy, đúng kiểu dữ liệu chưa có nghĩa là thỏa mọi ràng buộc nghiệp vụ.

### 6.3. Định nghĩa thao tác mượn

Với đầu vào u và b, tiền điều kiện là:

```text
u ∈ U
b ∈ B
Không tồn tại v ∈ U sao cho (v, b) ∈ R
```

Nếu các điều kiện trên đúng, đặt:

```text
U' = U
B' = B
R' = R ∪ {(u, b)}
S' = (U', B', R')
```

Dấu phẩy trên, như trong `R'`, đọc là “R sau thao tác”; nó không phải phép đạo hàm ở đây. Ký hiệu `∪` là hợp của hai tập: lấy các phần tử thuộc ít nhất một trong hai tập.

Trong trạng thái ví dụ, cho Bình mượn B02 tạo ra:

```text
R' = {(An, B01), (Bình, B02)}
```

Cho Bình mượn B01 không thỏa tiền điều kiện. Đặc tả hiện tại chỉ định nghĩa nhánh thành công; một giao diện đầy đủ cần mô tả cả trường hợp thất bại. Chẳng hạn, thao tác trả về lỗi “bản sách đang được mượn” và giữ nguyên S. Không nên coi một kết quả lỗi là một lần chuyển thành công sang trạng thái vi phạm ràng buộc.

### 6.4. Vì sao thao tác giữ bất biến?

Giả sử trạng thái trước thao tác hợp lệ và tiền điều kiện đều đúng.

1. Các cặp cũ trong R đã dùng đúng độc giả và bản sách. Cặp mới `(u, b)` cũng dùng phần tử của U và B. Do đó `R' ⊆ U × B`.
2. Các bản khác b giữ nguyên người mượn vì không có cặp mới nào nói đến chúng.
3. Bản b chưa xuất hiện trong một cặp mượn nào trước thao tác. Sau khi thêm, nó chỉ gắn với u.

Vì vậy R' vẫn thỏa điều kiện một bản có nhiều nhất một người mượn. Đây là một lập luận nhỏ về tính đúng đắn: ta kết hợp giả thiết về trạng thái ban đầu, tiền điều kiện và định nghĩa biến đổi để suy ra trạng thái sau hợp lệ.

Nếu một chuỗi thao tác bắt đầu từ trạng thái hợp lệ và mỗi thao tác đều bảo toàn bất biến khi tiền điều kiện của nó được đáp ứng, ta có cơ sở để dùng quy nạp lập luận rằng mọi trạng thái trong chuỗi cũng hợp lệ. Các bài về chứng minh và quy nạp sẽ phát triển cách suy luận này chi tiết hơn.

### 6.5. Định nghĩa thao tác trả

Cho u trả bản b:

```text
Tiền điều kiện:
  (u, b) ∈ R

Trạng thái sau:
  U' = U
  B' = B
  R' = R \ {(u, b)}
```

Ký hiệu `R \ {(u, b)}` là hiệu hai tập: bỏ cặp `(u, b)` khỏi R. Xóa một cặp không tạo thêm người mượn cho bản nào, nên điều kiện duy nhất tiếp tục được giữ.

Tiền điều kiện ở đây còn kiểm tra đúng người đang mượn. Nếu chỉ kiểm tra “b đang được mượn”, một người khác có thể thực hiện thao tác dưới danh nghĩa sai mà mô hình không phát hiện.

### 6.6. Giới hạn của mô hình

R chỉ lưu lượt mượn hiện tại. Khi trả B01, cặp liên quan bị loại khỏi R. Vì vậy mô hình này không trả lời được “tháng trước ai đã mượn B01?” hoặc “An đã mượn bao nhiêu lần?”.

Để trả lời các câu hỏi lịch sử, ta cần bổ sung dữ liệu, chẳng hạn một dãy sự kiện có thời điểm hoặc tập các bản ghi lượt mượn với mã lượt riêng. Không thể mong một cấu trúc chỉ chứa trạng thái hiện tại tự khôi phục đầy đủ lịch sử đã bị loại bỏ.

Tương tự, mô hình toán ở trên coi mỗi lần chuyển trạng thái là một bước theo đúng quy tắc. Khi cài đặt nhiều yêu cầu mượn đồng thời, chương trình phải bảo đảm việc kiểm tra “chưa được mượn” và ghi nhận lượt mượn được phối hợp sao cho bất biến vẫn giữ. Viết ra quy tắc toán giúp nhận diện điều phải bảo đảm; nó không tự thực thi cơ chế phối hợp trong phần mềm.

## 7. Biểu diễn, biến đổi và thông tin được bảo toàn

### 7.1. Một nội dung có nhiều cách biểu diễn

Quan hệ:

```text
R = {(An, B01), (Bình, B02)}
```

có thể được biểu diễn thành bảng:

| Độc giả | Bản sách |
|---|---|
| An | B01 |
| Bình | B02 |

hoặc ánh xạ từ độc giả đến tập bản đang mượn:

```text
An   ↦ {B01}
Bình ↦ {B02}
```

Nếu quy ước rõ những trường hợp rỗng và miền độc giả, hai biểu diễn này có thể chứa cùng thông tin về R. Việc sắp xếp lại các dòng của bảng không làm thay đổi quan hệ, vì quan hệ là tập các cặp.

Nhưng chuyển R thành một bảng chỉ có số lượng:

```text
An   ↦ 1
Bình ↦ 1
```

sẽ làm mất thông tin bản nào đang được ai mượn. Ta vẫn biết số lượng, nhưng không thể suy ra duy nhất R ban đầu: An mượn B02 và Bình mượn B01 cũng cho cùng bảng đếm.

### 7.2. Mỗi phép biến đổi bảo toàn điều gì?

Khi dùng một phép biến đổi, cần hỏi cả kết quả mới lẫn thông tin còn giữ được:

| Biến đổi | Điều được giữ | Điều có thể mất hoặc thay đổi |
|---|---|---|
| Đổi thứ tự dòng của bảng biểu diễn một quan hệ | Tập các cặp | Thứ tự hiển thị |
| Sắp xếp một dãy số | Độ dài và số lần xuất hiện của từng giá trị | Thứ tự ban đầu |
| Đổi dãy thành tập | Những giá trị có xuất hiện | Thứ tự và số lần xuất hiện |
| Lấy số lượng phần tử của một tập hữu hạn | Quy mô của tập | Danh tính từng phần tử |
| Thêm một lượt mượn hợp lệ | Những lượt mượn cũ và ràng buộc duy nhất | Số lượt mượn hiện tại tăng một |

Một phép biến đổi làm mất thông tin không nhất thiết sai. Nó có thể đúng với mục tiêu thống kê. Vấn đề là biết nó còn trả lời được câu hỏi nào.

### 7.3. Trừu tượng đúng nhưng biểu diễn sai vẫn gây lỗi

Trong toán học, số nguyên có thể lớn tùy ý. Một kiểu số nguyên cố định số bit chỉ biểu diễn được hữu hạn giá trị. Vì vậy, một chứng minh dựa trên số nguyên toán học không tự động bảo đảm mọi phép tính bằng kiểu số nguyên hữu hạn đều có kết quả như mong muốn.

Ví dụ, công thức tăng bộ đếm:

```text
count' = count + 1
```

là rõ nghĩa trên số nguyên không âm. Khi cài đặt, cần biết miền biểu diễn của count và chính sách khi vượt giới hạn. Có thể bổ sung tiền điều kiện “count còn nhỏ hơn giá trị lớn nhất biểu diễn được”, dùng biểu diễn số nguyên lớn, hoặc định nghĩa rõ hành vi khác phù hợp với bài toán.

Đây là lý do mô hình cần phân biệt giá trị toán học với phương tiện lưu giá trị trong máy tính.

## 8. Một quy trình mô hình hóa có thể dùng lại

Khi gặp một bài toán mới, có thể đi theo các bước sau.

1. **Nêu câu hỏi cần trả lời.** Ví dụ: “Bản này có thể cho người này mượn ngay không?” Câu hỏi giúp giới hạn chi tiết phải giữ.
2. **Chọn đối tượng và danh tính.** Phân biệt tựa sách với từng bản, người dùng với tên hiển thị.
3. **Nêu miền và kiểu dữ liệu.** Giá trị nào hợp lệ, có trường hợp rỗng hoặc chưa xác định không?
4. **Chọn cấu trúc.** Cần tập hợp, dãy, bộ, đồ thị hay kết hợp nhiều thành phần?
5. **Định nghĩa quan hệ.** Viết ý nghĩa từng vị trí trong cặp và những điều kiện như duy nhất hoặc thứ tự.
6. **Định nghĩa phép biến đổi.** Ghi tiền điều kiện, thay đổi chính xác, phần giữ nguyên và cách xử lý đầu vào không hợp lệ.
7. **Thử các trạng thái nhỏ.** Có phần tử trùng thuộc tính, miền rỗng, đối tượng chưa liên hệ hoặc hai thao tác xung đột không?
8. **Đối chiếu với câu hỏi ban đầu.** Mô hình có đủ thông tin để đưa ra kết quả mong muốn không?

Không cần dùng nhiều ký hiệu ngay từ đầu. Có thể viết quy tắc bằng tiếng Việt chính xác, thử vài ví dụ rồi mới đưa ký hiệu vào để làm câu dài gọn hơn.

### Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Không nêu miền | Phát biểu có thể được hiểu theo nhiều cách | Ghi tập đầu vào và các giá trị bị loại |
| Dùng thuộc tính không duy nhất làm danh tính | Gộp nhầm đối tượng | Chọn tiêu chí định danh phù hợp |
| Dùng tập cho dữ liệu cần thứ tự | Mất vị trí hoặc lịch sử | Dùng dãy hoặc thêm thông tin thứ tự |
| Coi mọi quan hệ là hàm | Bỏ qua nhiều kết quả hoặc trường hợp chưa xác định | Kiểm tra tồn tại và duy nhất theo đúng hướng |
| Chỉ nêu thay đổi mong muốn | Có thể cho phép thay đổi ngoài ý muốn | Nêu cả phần cần giữ nguyên |
| Kiểm tra một ví dụ rồi coi là chứng minh | Bỏ sót trạng thái khác | Tìm phản ví dụ và lập luận trên các giả thiết chung |
| Đồng nhất trạng thái hiện tại với lịch sử | Truy vấn quá khứ không có dữ liệu để trả lời | Bổ sung mô hình sự kiện hoặc lượt phát sinh |

## 9. Bài tập tự kiểm tra

### Bài 1: Chọn cấu trúc

Một ứng dụng cần mô tả ba thứ: tập tài khoản đã đăng ký, hàng chờ in tài liệu và chuỗi thao tác người dùng vừa thực hiện. Với mỗi thứ, chọn tập hợp hay dãy và giải thích thông tin nào cần giữ.

### Bài 2: Phân biệt quan hệ và hàm

Cho tập nhân viên E và tập dự án P. Quan hệ `WorksOn ⊆ E × P` ghi nhận nhân viên tham gia dự án. Một nhân viên có thể tham gia nhiều dự án hoặc chưa tham gia dự án nào.

`WorksOn` có phải là một hàm `E → P` không? Có thể định nghĩa một hàm từ E vào tập các tập con của P hay không?

### Bài 3: Kiểm tra trạng thái

Cho:

```text
U = {An, Bình}
B = {B01, B02}
R = {(An, B01), (Bình, B02)}
```

Xét ba yêu cầu độc lập, mỗi yêu cầu đều bắt đầu từ trạng thái trên:

1. An mượn B02.
2. An trả B01.
3. Bình trả B01.

Yêu cầu nào thỏa tiền điều kiện đã định nghĩa? Trạng thái sau yêu cầu thành công là gì?

### Bài 4: Tìm thông tin bị mất

Một hệ thống chuyển dãy `[A, B, A, C]` thành tập `{A, B, C}`. Có thể khôi phục duy nhất dãy ban đầu từ tập kết quả không? Nêu hai dãy khác nhau cùng tạo ra tập đó.

### Bài 5: Bổ sung bất biến

Thư viện thêm quy tắc mỗi độc giả được mượn nhiều nhất ba bản cùng lúc. Hãy mô tả bất biến mới và bổ sung tiền điều kiện cho thao tác mượn.

## 10. Gợi ý lời giải

**Bài 1.** Tập tài khoản có thể được mô hình bằng tập hợp nếu chỉ quan tâm thành viên. Hàng chờ in cần dãy vì thứ tự ảnh hưởng tài liệu được xử lý trước. Chuỗi thao tác cũng cần dãy để giữ thứ tự và những thao tác lặp. Nếu tài khoản có thuộc tính, phần dữ liệu chi tiết có thể được gắn với từng mã tài khoản bằng các hàm hoặc bản ghi.

**Bài 2.** WorksOn không nhất thiết là hàm `E → P`: một nhân viên có thể không có dự án hoặc có nhiều dự án, trong khi hàm này yêu cầu đúng một dự án cho mỗi nhân viên. Có thể định nghĩa:

```text
projects(e) = {p ∈ P | (e, p) ∈ WorksOn}
```

Ký hiệu `|` trong cách viết tập này đọc là “sao cho”. Hàm projects nhận một nhân viên và trả về một tập dự án xác định duy nhất; tập kết quả có thể rỗng. Miền đích của nó là tập tất cả các tập con của P, thường ký hiệu `𝒫(P)`.

**Bài 3.** Yêu cầu 1 không hợp lệ vì B02 đang được Bình mượn. Yêu cầu 2 hợp lệ và cho `R' = {(Bình, B02)}`. Yêu cầu 3 không hợp lệ vì cặp `(Bình, B01)` không thuộc R. Nếu giao diện áp dụng quy tắc báo lỗi và giữ trạng thái, hai yêu cầu thất bại giữ nguyên trạng thái ban đầu.

**Bài 4.** Không khôi phục duy nhất được. Hai dãy `[A, B, C]` và `[C, A, B, A]` đều tạo ra tập `{A, B, C}`. Phép đổi thành tập đã bỏ thứ tự và số lần xuất hiện, kể cả thông tin về độ dài ban đầu.

**Bài 5.** Với mỗi `u ∈ U`, đặt:

```text
Borrowed(u) = {b ∈ B | (u, b) ∈ R}
```

Bất biến mới là `|Borrowed(u)| ≤ 3` với mọi u; dấu `|...|` ở đây biểu thị số phần tử của tập hữu hạn. Trước thao tác mượn cần thêm `|Borrowed(u)| < 3`, bên cạnh các tiền điều kiện cũ. Vì b chưa được ai mượn nên b chưa thuộc Borrowed(u); sau thao tác tập này tăng đúng một phần tử và vẫn có nhiều nhất ba phần tử.

Khi mô hình được diễn đạt theo đối tượng, cấu trúc, quan hệ và phép biến đổi, các câu hỏi về chương trình trở nên cụ thể: đầu vào thuộc miền nào, trạng thái nào hợp lệ, thao tác nào được phép và điều gì được bảo toàn sau thao tác. Đó là điểm xuất phát để dùng logic và chứng minh lập luận về tính đúng đắn, rồi tiếp tục phân tích các thuật toán vận hành trên những cấu trúc đã chọn.
