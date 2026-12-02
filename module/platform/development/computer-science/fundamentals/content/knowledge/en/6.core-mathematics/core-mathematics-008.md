# Quy tắc đếm, hoán vị, chỉnh hợp và tổ hợp

## 1. Vì sao cần đếm mà không liệt kê tất cả?

Một hệ thống học tập có 20 câu hỏi và muốn chọn 5 câu cho một đề kiểm tra. Có bao nhiêu đề khác nhau? Nếu người học có thể sắp xếp 5 câu đã chọn theo thứ tự bất kỳ, số đề sẽ thay đổi ra sao? Nếu câu hỏi được phép lặp lại thì sao?

Đây là những bài toán **đếm (counting)**. Ta muốn xác định số phương án hợp lệ mà không phải tạo từng phương án rồi đếm thủ công. Những nguyên lý này nằm trong **tổ hợp học (combinatorics)**, một nhánh của toán học rời rạc và là nền tảng cho thuật toán, cấu trúc dữ liệu, xác suất, kiểm thử, mã hóa thông tin, truy vấn cơ sở dữ liệu và phân tích độ phức tạp.

Ví dụ, với 20 câu hỏi, số cách **chọn 5 câu khác nhau mà không xét thứ tự** là:

\[
\binom{20}{5}=15\,504.
\]

Nếu 5 vị trí trong đề **có thứ tự** và không lặp câu, số cách là:

\[
20\times19\times18\times17\times16=1\,860\,480.
\]

Hai kết quả khác xa nhau vì chúng đang đếm **hai tập kết quả khác nhau**. Trước khi áp dụng công thức, điều quan trọng nhất là xác định chính xác “hai phương án được coi là khác nhau khi nào?”.

Sau bài này, người học có thể:

1. Dùng quy tắc cộng và nhân để phân rã bài toán đếm.
2. Phân biệt **hoán vị, chỉnh hợp, tổ hợp** dựa trên thứ tự, số lượng phần tử và việc được phép lặp.
3. Xử lý các trường hợp có phần tử giống nhau, sắp xếp vòng tròn, chọn có lặp và các ràng buộc.
4. Biết khi nào dùng phương pháp phần bù, bao hàm – loại trừ, truy hồi hoặc quy hoạch động.
5. Kiểm tra kết quả bằng lập luận, ví dụ nhỏ và mã Python; phân biệt số phương án với chi phí liệt kê chúng.

## 2. Mô hình hóa bài toán: xác định đúng đối tượng cần đếm

Trước khi tính, cần trả lời các câu hỏi:

- **Đối tượng gốc:** có bao nhiêu đối tượng phân biệt? Các đối tượng có nhãn hay có những phần tử giống nhau?
- **Kết quả cần tạo:** chọn một tập, một danh sách có thứ tự, một chuỗi ký hiệu hay một cách phân chia?
- **Kích thước:** sử dụng tất cả `n` phần tử hay chỉ `k` phần tử?
- **Thứ tự:** đổi chỗ hai phần tử có tạo phương án mới không?
- **Lặp lại:** một phần tử có được dùng nhiều lần không?
- **Ràng buộc:** có điều kiện cấm, điều kiện ít nhất, đúng một, nằm cạnh nhau, vị trí cố định... không?
- **Khi nào hai kết quả tương đương:** xoay vòng, đổi tên nhóm, hoặc đổi vị trí có còn được coi là phương án mới không?

Ví dụ chọn An và Bình làm **hai thành viên của một nhóm**: `{An, Bình}` và `{Bình, An}` chỉ là một nhóm. Nhưng chọn An làm trưởng nhóm, Bình làm thư ký khác với việc đổi hai vai trò; lúc này thứ tự hoặc **vai trò** làm cho hai phương án phân biệt.

### 2.1. Không nhầm “số cách đếm” với “số cách làm”

Một phương án có thể được mô tả nhiều lần nếu quá trình đếm không phân biệt rõ. Ví dụ, chọn 3 người vào một nhóm, lần lượt chọn người thứ nhất, thứ hai, thứ ba: một nhóm cố định bị đếm `3! = 6` lần theo các thứ tự chọn. Muốn đếm nhóm **không có vai trò**, phải loại bỏ sự trùng đếm đó.

Ngược lại, nếu có vai trò trưởng – phó – thư ký, sáu cách gán vai trò cho cùng bộ ba là sáu kết quả khác nhau và không được chia đi.

### 2.2. Mỗi công thức gắn với những giả định

| Câu hỏi | Ví dụ | Điều cần xác định |
| --- | --- | --- |
| Có bao nhiêu lựa chọn từ các nhóm? | Chọn một môn Toán hoặc một môn Tin | Hai nhóm có giao nhau không? |
| Có bao nhiêu chuỗi quyết định? | Chọn áo rồi chọn quần | Số lựa chọn ở bước sau có phụ thuộc bước trước không? |
| Sắp xếp toàn bộ? | Xếp 5 cuốn sách khác nhau lên kệ | Các sách có phân biệt được không? |
| Chọn `k`, thứ tự quan trọng? | Gán huy chương vàng, bạc, đồng | Có được gán hai giải cho cùng một người không? |
| Chọn `k`, thứ tự không quan trọng? | Chọn 3 người vào ban kiểm tra | Có vai trò riêng hay chỉ là một nhóm? |
| Cho phép chọn lại? | Mật mã 4 ký tự | Các vị trí có độc lập lựa chọn không? |

Một kết quả chỉ đáng tin nếu các giả định khớp với bài toán thật.

## 3. Quy tắc cộng: chọn một trong các trường hợp loại trừ nhau

**Quy tắc cộng (sum rule):** nếu một kết quả hợp lệ thuộc **chính xác một** trong các nhóm phương án đôi một không giao nhau, với số cách lần lượt là `a₁, a₂, ..., aₘ`, thì tổng số cách là:

\[
N=a_1+a_2+\cdots+a_m.
\]

Ví dụ: một người được chọn đúng **một** chuyên đề để trình bày, trong đó có 4 chuyên đề thuật toán và 3 chuyên đề mạng, tất cả đều khác nhau. Số lựa chọn là:

\[
4+3=7.
\]

Điểm mấu chốt là **một lựa chọn không được xuất hiện trong hai nhóm cùng lúc**.

### 3.1. Khi các nhóm có giao nhau

Giả sử lớp có:

- 18 học viên biết Python;
- 12 học viên biết Java;
- 5 học viên biết cả hai.

Số học viên biết **Python hoặc Java hoặc cả hai** là:

\[
|P\cup J|=|P|+|J|-|P\cap J|
=18+12-5=25.
\]

Nếu cộng 18 + 12, năm học viên biết cả hai bị đếm hai lần. Đây là trường hợp đơn giản nhất của **nguyên lý bao hàm – loại trừ**; phần sau sẽ phát triển kỹ hơn.

### 3.2. Chia trường hợp phải đủ và không chồng lấn

Bài toán chọn một nhóm 3 người có **ít nhất hai nữ**, từ 5 nữ và 4 nam, có thể chia thành:

- Chính xác 2 nữ và 1 nam.
- Chính xác 3 nữ.

Hai trường hợp rời nhau, đồng thời bao quát mọi kết quả hợp lệ, nên có thể cộng kết quả của chúng. Nếu chia thành “có hai nữ” và “có ba nữ” nhưng nhóm “có hai nữ” được hiểu là **ít nhất hai**, các trường hợp sẽ chồng lấn.

## 4. Quy tắc nhân: thực hiện nhiều bước lựa chọn

**Quy tắc nhân (product rule):** một kết quả được tạo qua nhiều bước. Nếu bước 1 có `a` lựa chọn và **với mỗi** lựa chọn ở bước 1, bước 2 có đúng `b` lựa chọn, thì có:

\[
N=a\times b
\]

cách tạo kết quả.

Với `m` bước có số lựa chọn cố định lần lượt `a₁, a₂, ..., aₘ`:

\[
N=\prod_{i=1}^{m}a_i.
\]

**Ví dụ:** một tài khoản được chọn một trong 3 ảnh đại diện và một trong 4 chủ đề giao diện, mỗi ảnh dùng được với mọi chủ đề. Có:

\[
3\times4=12
\]

cấu hình.

**Ví dụ có phụ thuộc:** chọn 2 người **khác nhau** làm trưởng nhóm và phó nhóm trong 6 người. Có 6 cách chọn trưởng nhóm; khi đã chọn xong, còn 5 cách chọn phó nhóm:

\[
6\times5=30.
\]

Số lựa chọn ở bước sau **phụ thuộc vào việc đã chọn ai**, nhưng vẫn luôn bằng 5. Do đó quy tắc nhân áp dụng. Không nên nhầm khái niệm đếm này với **tính độc lập xác suất**: ở đây các lựa chọn có thể phụ thuộc về mặt giá trị.

### 4.1. Khi số nhánh sau không cố định

Giả sử bước đầu có hai lựa chọn `A` và `B`. Sau `A` có 2 cách hoàn tất, còn sau `B` có 5 cách. Tổng là:

\[
2+5=7,
\]

không thể lấy `2 × 5` hoặc `2 × 2`. Nếu số nhánh phụ thuộc vào lựa chọn trước đó, ta **đếm theo từng nhánh rồi cộng**.

Sơ đồ cây:

~~~text
Bước 1
  |
  +-- A --> a1, a2                  (2 kết quả)
  |
  +-- B --> b1, b2, b3, b4, b5      (5 kết quả)

Tổng = 2 + 5 = 7
~~~

Quy tắc nhân và cộng thường được dùng **kết hợp**: nhân dọc theo các bước của một trường hợp; cộng giữa những trường hợp loại trừ nhau.

## 5. Giai thừa: công cụ đếm các thứ tự

Với số nguyên `n ≥ 1`, **giai thừa** của `n` được định nghĩa:

\[
n!=n(n-1)(n-2)\cdots2\cdot1.
\]

Theo quy ước toán học:

\[
0!=1.
\]

Ví dụ:

| n | n! |
| ---: | ---: |
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 10 | 3.628.800 |

`0! = 1` không có nghĩa “không có cách nào”; nó phù hợp với thực tế có **một cách sắp xếp tập rỗng**, là thứ tự rỗng, và làm các công thức tổ hợp thống nhất.

Giai thừa tăng rất nhanh:

\[
10!=3\,628\,800,\qquad
20!=2\,432\,902\,008\,176\,640\,000.
\]

Do đó việc **tính số lượng** có thể vẫn dễ, trong khi việc **liệt kê từng phương án** trở nên không khả thi.

## 6. Hoán vị: sắp xếp toàn bộ các phần tử phân biệt

**Hoán vị (permutation)** của `n` phần tử **đôi một phân biệt** là một cách sắp xếp toàn bộ `n` phần tử thành một thứ tự.

Có `n` cách chọn phần tử đầu, sau đó `n−1` cách chọn phần tử thứ hai, tiếp tục cho đến 1:

\[
P_n=n!.
\]

### 6.1. Ví dụ xếp sách

Có 5 cuốn sách khác nhau, xếp tất cả thành một hàng. Số thứ tự là:

\[
5!=120.
\]

Mỗi cuốn xuất hiện **đúng một lần** và đổi vị trí hai cuốn tạo ra một hoán vị mới.

### 6.2. Ví dụ có vị trí cố định

Có 6 học viên xếp thành một hàng; An phải đứng đầu. Cố định An, còn 5 người khác có:

\[
5!=120
\]

cách xếp.

Nếu **An và Bình phải đứng cạnh nhau**, xem hai người như một **khối**, cùng với 4 người còn lại tạo thành 5 đối tượng. Có `5!` cách xếp khối và 4 người; bên trong khối có 2 thứ tự An–Bình hoặc Bình–An:

\[
5!\times2!=240.
\]

Lập luận “gộp khối” chỉ áp dụng khi yêu cầu chính xác là hai người **liền kề** và các đối tượng khác phân biệt.

### 6.3. Hoán vị với phần tử giống nhau

Nếu có `n` đối tượng, trong đó một số đối tượng **không phân biệt được** và các loại có số lượng lần lượt `n₁, n₂, ..., nₜ` với:

\[
n_1+n_2+\cdots+n_t=n,
\]

số thứ tự **phân biệt** là:

\[
\frac{n!}{n_1!n_2!\cdots n_t!}.
\]

Lý do: đếm như mọi đối tượng đều được gắn nhãn tạo `n!` hoán vị, nhưng hoán đổi giữa `nᵢ` đối tượng giống nhau không làm thay đổi kết quả quan sát được; do đó phải chia cho `nᵢ!` của từng loại.

**Ví dụ:** các chữ cái trong `BANANA` gồm 6 ký tự: `A` lặp 3 lần, `N` lặp 2 lần và `B` một lần. Số cách xếp thành chuỗi khác nhau là:

\[
\frac{6!}{3!\,2!\,1!}=\frac{720}{12}=60.
\]

Không thể lấy `6!` vì các chữ `A`, `N` giống nhau bị đếm lặp.

### 6.4. Hoán vị vòng tròn

Nếu `n≥1` người phân biệt ngồi quanh **một bàn tròn**, hai cách chỉ khác nhau do **xoay cả bàn** được coi là giống nhau, nhưng đảo chiều thứ tự **vẫn được coi là khác** (với `n≥3`), số cách là:

\[
(n-1)!.
\]

Có thể cố định một người làm mốc, rồi xếp `n−1` người còn lại. Ví dụ 5 người quanh bàn tròn có `4! = 24` cách.

Nếu bài toán còn coi **ảnh gương** như nhau (đảo chiều cũng không phân biệt) thì cách đếm có thể khác. Do đó cần nêu rõ ý nghĩa của “hai cách xếp giống nhau” trước khi áp dụng công thức.

## 7. Chỉnh hợp không lặp: chọn k phần tử và sắp thứ tự

**Chỉnh hợp chập `k` của `n` phần tử** (không lặp) là một dãy `k` vị trí có thứ tự lấy từ `n` phần tử phân biệt, mỗi phần tử được sử dụng **tối đa một lần**.

Ký hiệu phổ biến trong nhiều tài liệu Việt Nam: \(A_n^k\), với `0 ≤ k ≤ n`.

\[
A_n^k=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

Với `k = 0`, có một dãy rỗng và \(A_n^0=1\). Với `k = n`:

\[
A_n^n=n!,
\]

tức chỉnh hợp toàn bộ chính là hoán vị.

**Ví dụ:** từ 8 học viên, chọn lần lượt một trưởng nhóm, một phó nhóm và một thư ký; không ai kiêm nhiệm. Ba vai trò khác nhau nên:

\[
A_8^3=8\times7\times6=336.
\]

Nếu chỉ chọn **ba người làm một nhóm không phân vai**, cách đếm này sẽ tính một nhóm 6 lần; ta cần **tổ hợp**.

### 7.1. Chỉnh hợp và xếp hạng

Một cuộc thi có 10 người, trao giải nhất, nhì, ba cho 3 người khác nhau. Số kết quả trao giải là:

\[
A_{10}^3=10\times9\times8=720.
\]

Đổi người nhận giải nhất và nhì tạo kết quả khác, vì **vị trí/giải thưởng mang ý nghĩa**.

### 7.2. Từ hoán vị đến chỉnh hợp

Có `n!` cách xếp toàn bộ `n` phần tử. Nếu chỉ quan tâm `k` vị trí đầu tiên, `n−k` phần tử ở cuối có thể hoán đổi `(n−k)!` cách mà không thay đổi `k` phần tử đầu. Vì vậy:

\[
A_n^k=\frac{n!}{(n-k)!}.
\]

Đây là một cách **đếm rồi loại trùng**; lập luận này chỉ đúng nếu các phần tử là phân biệt và không được lặp.

## 8. Chỉnh hợp có lặp: chọn cho k vị trí, mỗi vị trí có thể dùng lại

Nếu có `n` giá trị được phép và cần tạo **một dãy dài `k` có thứ tự**, cho phép lặp lại giá trị, mỗi vị trí có `n` lựa chọn:

\[
N=n^k.
\]

Trong một số giáo trình đây được gọi là **chỉnh hợp lặp** hoặc **dãy có lặp**.

**Ví dụ:** mã PIN dài đúng 4 chữ số, từ 0 đến 9, cho phép chữ số lặp và cho phép bắt đầu bằng 0:

\[
10^4=10\,000.
\]

Nếu mã PIN **không cho phép lặp**, số cách là:

\[
A_{10}^4=10\times9\times8\times7=5\,040.
\]

Nhưng nếu đề bài là “**số tự nhiên có đúng bốn chữ số**”, thì chữ số đầu **không được là 0**. Khi cho phép lặp, có:

\[
9\times10^3=9\,000
\]

số bốn chữ số. Bài toán về **mã ký tự** và bài toán về **số có bốn chữ số** có giả định khác nhau.

### 8.1. Không gian trạng thái và bit

Một dãy dài `k` từ bảng chữ cái có `n` ký hiệu có `n^k` giá trị khả dĩ nếu mọi ký hiệu được chọn độc lập về khả năng và đều hợp lệ. Số bit tối thiểu để gán cho mỗi dãy một mã nhị phân độ dài cố định là:

\[
b_{\min}=\left\lceil\log_2(n^k)\right\rceil
=\left\lceil k\log_2 n\right\rceil.
\]

Đây là **dung lượng phân biệt trạng thái**, chưa phải dung lượng lưu trữ thực tế của chuỗi trong runtime, tệp hoặc cơ sở dữ liệu. Nếu các ký hiệu được tạo theo phân bố không đều, độ khó đoán hoặc entropy của chúng cũng có thể thấp hơn kích thước không gian `n^k` gợi ý.

## 9. Tổ hợp: chọn k phần tử, không xét thứ tự

**Tổ hợp chập `k` của `n` phần tử phân biệt** là một tập con `k` phần tử, **không xét thứ tự**, không chọn một phần tử hai lần.

Ký hiệu:

\[
C_n^k=\binom{n}{k}
=\frac{n!}{k!(n-k)!},
\quad 0\le k\le n.
\]

Một số tài liệu dùng ký hiệu `C(n,k)` hoặc `\binom{n}{k}`. Đọc là “`n` chọn `k`”.

### 9.1. Vì sao phải chia k!?

Nếu chọn `k` phần tử rồi sắp chúng vào `k` vị trí, mỗi tập con bị đếm `k!` lần: mỗi thứ tự đều dùng đúng bộ `k` phần tử đó. Vì vậy:

\[
\binom{n}{k}=\frac{A_n^k}{k!}.
\]

Ví dụ từ 6 người, chọn nhóm 2 người:

\[
\binom{6}{2}=\frac{6\times5}{2}=15.
\]

Nếu chọn trưởng nhóm và phó nhóm, ta có `6×5 = 30` cách. Sự khác biệt không nằm ở số người được chọn mà ở việc **đổi vị trí có tạo phương án mới hay không**.

### 9.2. Hai tính chất căn bản

Chọn `k` phần tử tương đương với chọn `n−k` phần tử để **loại ra**:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

Với `n≥0`:

\[
\binom{n}{0}=\binom{n}{n}=1.
\]

Có một tập con rỗng và một cách chọn toàn bộ tập.

### 9.3. Ví dụ tổ chức thi

Có 20 câu hỏi khác nhau, chọn 5 câu làm một đề, không xét thứ tự:

\[
\binom{20}{5}
=\frac{20\times19\times18\times17\times16}{5\times4\times3\times2\times1}
=15\,504.
\]

Nếu cần xếp 5 câu vào 5 vị trí có thứ tự, nhân thêm `5!`:

\[
15\,504\times120=1\,860\,480.
\]

Đây là cùng một tập dữ liệu gốc nhưng hai mô hình kết quả khác nhau.

## 10. Bảng quyết định: công thức nào phù hợp?

Trước khi tính, hãy hỏi hai điều: **thứ tự có quan trọng không?** và **có cho phép lặp phần tử không?**

| Bài toán | Thứ tự? | Lặp phần tử? | Số cách cơ bản |
| --- | --- | --- | --- |
| Sắp xếp hết `n` phần tử phân biệt | Có | Không | `n!` |
| Chọn `k` từ `n` và sắp thứ tự | Có | Không | `A_n^k=n!/(n-k)!` |
| Tạo dãy dài `k` từ `n` loại ký hiệu | Có | Có | `n^k` |
| Chọn nhóm `k` phần tử từ `n` phân biệt | Không | Không | `C_n^k=n!/[k!(n-k)!]` |
| Chọn `k` phần tử từ `n` loại, được chọn nhiều phần tử mỗi loại | Không | Có | `C_{n+k-1}^k`, với `n≥1` |
| Sắp xếp `n` phần tử có những nhóm giống nhau | Có | Đang dùng toàn bộ đa tập | `n!/(n_1!\cdots n_t!)` |

Điều kiện ở bảng chỉ là **mô hình cơ bản, chưa xét ràng buộc đặc biệt** như bắt đầu bằng số 0 bị cấm, hai người không được ngồi cạnh nhau, số lượng tối đa của một loại hoặc quan hệ giữa các lựa chọn.

### 10.1. Minh họa với 4 đối tượng A, B, C, D

Lấy đúng 2 đối tượng:

- **Chỉnh hợp không lặp:** `AB` và `BA` khác nhau. Có `4×3=12` dãy.
- **Tổ hợp không lặp:** `{A,B}` và `{B,A}` là một. Có `C(4,2)=6` nhóm.
- **Dãy có thứ tự và lặp:** thêm `AA`, `BB`, ... Có `4²=16` dãy.
- **Chọn không thứ tự và có lặp:** có thể chọn `{A,A}`; `{A,B}` và `{B,A}` là một. Có `C(4+2−1,2)=C(5,2)=10` đa tập.

Hai thuật ngữ **“phân biệt”** và **“lặp”** cần tách bạch: phân biệt nói về **danh tính các phần tử nguồn**; cho phép lặp nói về **một phần tử nguồn có thể được dùng bao nhiêu lần**.

## 11. Tổ hợp có lặp: chia k món vào n loại

Giả sử có `n` **loại** vật phẩm, mỗi loại luôn có đủ số lượng và cần chọn tổng cộng `k` vật phẩm. Ta chỉ quan tâm **mỗi loại được lấy bao nhiêu**, không quan tâm thứ tự chọn.

Đặt `x_i` là số lượng lấy từ loại thứ `i`. Bài toán là đếm nghiệm nguyên không âm của:

\[
x_1+x_2+\cdots+x_n=k,
\qquad x_i\ge0.
\]

Với `n≥1, k≥0`, số cách là:

\[
\binom{n+k-1}{k}=\binom{n+k-1}{n-1}.
\]

Đây là công thức **tổ hợp có lặp** hoặc **phương pháp sao và vạch ngăn (stars and bars)**.

### 11.1. Giải thích “sao và vạch”

Chọn 5 chiếc bánh từ 3 loại A, B, C, mỗi loại có đủ, không xét thứ tự. Mỗi phương án là bộ `(x_A,x_B,x_C)` với tổng bằng 5.

Biểu diễn 5 món bằng 5 dấu sao `*` và dùng 2 dấu `|` chia thành 3 nhóm. Chẳng hạn:

~~~text
**|***|
~~~

tương ứng `x_A=2, x_B=3, x_C=0`.

Ta có tổng `5+2=7` vị trí, chọn 2 vị trí cho vạch ngăn (hoặc 5 vị trí cho sao):

\[
\binom{7}{2}=\binom{7}{5}=21.
\]

Vì mỗi cách đặt vạch tương ứng duy nhất với một nghiệm không âm, phương pháp đếm không bỏ sót và không trùng lặp.

### 11.2. Mỗi loại phải có ít nhất một

Nếu yêu cầu `x_i≥1`, đặt `y_i=x_i−1≥0`. Khi đó:

\[
y_1+\cdots+y_n=k-n.
\]

Với `k≥n≥1`, số nghiệm nguyên dương của phương trình ban đầu là:

\[
\binom{k-1}{n-1}.
\]

Ví dụ chia 7 phần thưởng giống nhau cho 3 học viên, ai cũng phải nhận ít nhất 1 phần:

\[
\binom{7-1}{3-1}=\binom{6}{2}=15.
\]

Nếu `k<n` thì không có cách nào để mỗi người nhận ít nhất một phần.

### 11.3. Ranh giới của công thức

Công thức sao-vạch dùng khi:

- Các loại là **phân biệt** (A khác B).
- Các đơn vị của cùng một loại **không phân biệt**.
- Tổng số đơn vị cố định.
- Không có giới hạn trên theo từng loại, trừ khi đã xử lý giới hạn ấy bằng lập luận bổ sung.

Nếu loại A chỉ có 2 món nhưng loại B, C không giới hạn, không được áp dụng trực tiếp `C(n+k−1,k)` rồi xem mọi nghiệm đều hợp lệ.

## 12. Những ràng buộc thường gặp và cách phân rã

### 12.1. Điều kiện “ít nhất” và “không được”

Ví dụ chọn nhóm 3 người từ 5 nữ và 4 nam, yêu cầu **ít nhất 2 nữ**:

\[
\binom{5}{2}\binom{4}{1}
+\binom{5}{3}\binom{4}{0}
=10\times4+10=50.
\]

Ta chia trường hợp theo số nữ chính xác: 2 hoặc 3. Trong mỗi trường hợp, áp dụng quy tắc nhân vì chọn nữ và chọn nam cùng xác định một nhóm; sau đó cộng các trường hợp loại trừ nhau.

Có thể kiểm tra bằng **phần bù**. Tổng số nhóm bất kỳ là:

\[
\binom{9}{3}=84.
\]

Số nhóm không thỏa yêu cầu gồm 0 nữ hoặc 1 nữ:

\[
\binom{4}{3}+\binom{5}{1}\binom{4}{2}
=4+30=34.
\]

Số nhóm hợp lệ là `84−34=50`, trùng kết quả đầu.

### 12.2. Hai người không được ngồi cạnh nhau

Có 6 người phân biệt đứng thành một hàng. Đếm số cách mà An và Bình **không đứng cạnh nhau**:

- Tổng tất cả thứ tự: `6!=720`.
- Hai người đứng cạnh: gộp làm một khối, có `5!×2!=240`.
- Không đứng cạnh: `720−240=480`.

Phương pháp phần bù thường dễ hơn liệt kê trực tiếp mọi kiểu đặt khoảng trống.

### 12.3. Phương pháp khoảng trống

Xếp 4 người nhóm A và 2 người nhóm B thành một hàng, mọi người phân biệt, yêu cầu **hai người B không đứng cạnh nhau**.

1. Xếp 4 người A trước: `4!` cách.
2. Tạo 5 khoảng trống quanh và giữa người A:

~~~text
_ A _ A _ A _ A _
~~~

3. Chọn 2 **khoảng khác nhau** cho hai người B: `C(5,2)` cách.
4. Xếp hai người B phân biệt vào hai khoảng đã chọn: `2!` cách.

Kết quả:

\[
4!\binom{5}{2}2!=24\times10\times2=480.
\]

Nếu hai người B được coi là **giống nhau**, bước nhân `2!` không còn phù hợp.

### 12.4. Giới hạn trên khi chia số lượng

Đếm nghiệm:

\[
x_1+x_2+x_3=4,\quad 0\le x_i\le2.
\]

Bỏ qua giới hạn trên, sao-vạch cho:

\[
\binom{4+3-1}{3-1}=\binom{6}{2}=15.
\]

Các nghiệm vi phạm `x_1≤2` có `x_1≥3`. Đặt `y_1=x_1−3`, khi đó:

\[
y_1+x_2+x_3=1,
\]

cho `C(3,2)=3` nghiệm. Có 3 biến nên có `3×3=9` nghiệm vi phạm, và không thể đồng thời có hai biến ≥3 vì tổng bằng 4. Kết quả:

\[
15-9=6.
\]

Kiểm tra trực tiếp: các bộ hợp lệ là các hoán vị của `(2,2,0)` và `(2,1,1)`, mỗi loại có 3 cách, tổng 6.

Nếu tổng lớn hơn và có nhiều sự kiện vi phạm có thể giao nhau, phải dùng **bao hàm – loại trừ**, không được chỉ trừ từng nhóm một lần.

## 13. Nguyên lý bao hàm – loại trừ

Khi các nhóm đối tượng **có thể giao nhau**, quy tắc cộng đơn thuần làm một số kết quả bị đếm nhiều lần.

Với hai tập hữu hạn `A` và `B`:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Với ba tập:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Quy luật chung là **cộng** kích thước các giao của một tập, **trừ** giao của hai tập, **cộng** giao của ba tập, ... theo dấu luân phiên.

### 13.1. Ví dụ chuỗi ký hiệu chứa cả 0 và 1

Có bao nhiêu dãy dài 3 trên bảng chữ cái `{0,1,2}` mà **ít nhất một lần xuất hiện 0 và ít nhất một lần xuất hiện 1**?

Tổng số dãy:

\[
3^3=27.
\]

Đặt:

- `A`: dãy không chứa số 0; có `2³=8` dãy.
- `B`: dãy không chứa số 1; có `2³=8` dãy.
- `A∩B`: không chứa cả 0 lẫn 1, tức chỉ gồm số 2; có `1³=1` dãy.

Dãy hợp lệ là phần bù của `A∪B`:

\[
27-(8+8-1)=12.
\]

Nếu chỉ trừ `8+8`, dãy `222` sẽ bị loại hai lần dù cần loại đúng một lần.

### 13.2. Ví dụ hoán vị không phần tử nào đứng đúng chỗ

Có `n` người nhận `n` món quà được đánh nhãn theo người. Đếm cách phát quà sao cho **không ai nhận quà của chính mình**.

Đây là bài toán **hoán vị không điểm cố định (derangement)**. Gọi `D_n` là số cách. Từ nguyên lý bao hàm – loại trừ:

\[
D_n=n!\sum_{j=0}^{n}\frac{(-1)^j}{j!}.
\]

Ví dụ với `n=4`:

\[
D_4=4!\left(1-1+\frac1{2!}-\frac1{3!}+\frac1{4!}\right)=9.
\]

Công thức không phải một quy tắc mới thay thế hoán vị: nó xuất phát từ việc lấy tổng `n!` rồi loại các hoán vị có ít nhất một người nhận đúng quà, đồng thời sửa phần bị trừ lặp.

## 14. Nguyên lý ngăn kéo: đếm để chứng minh chắc chắn tồn tại

**Nguyên lý ngăn kéo (pigeonhole principle)** nói rằng nếu đặt `N` đối tượng vào `m≥1` nhóm, sẽ có ít nhất một nhóm chứa **ít nhất**:

\[
\left\lceil\frac{N}{m}\right\rceil
\]

đối tượng.

Ví dụ có 13 người và 12 tháng sinh. Dù phân bố ngày sinh thế nào, **chắc chắn có ít nhất hai người sinh cùng tháng**, vì:

\[
\left\lceil\frac{13}{12}\right\rceil=2.
\]

Đây là công cụ để **chứng minh một điều phải xảy ra**, không nhất thiết tính chính xác có bao nhiêu cách xảy ra.

Ví dụ khác: một bảng băm có 10 ô và chứa 31 khóa. Bất kể cách phân bố khóa vào ô, có ít nhất một ô chứa:

\[
\left\lceil\frac{31}{10}\right\rceil=4
\]

khóa. Điều đó không cho biết có bao nhiêu ô chứa 4 khóa, hay bảng băm xử lý va chạm ra sao.

### 14.1. Lập luận phản chứng

Nếu mọi ô đều chứa ít hơn `q` đối tượng, mỗi ô chứa nhiều nhất `q−1`, thì tổng tối đa là `m(q−1)`. Khi `N>m(q−1)`, giả định dẫn đến mâu thuẫn. Cách nhìn này rất hữu ích trong chứng minh tính đúng đắn và giới hạn của thuật toán.

## 15. Hệ thức Pascal, nhị thức Newton và số tập con

Các công thức tổ hợp không đứng riêng lẻ; chúng liên kết với nhau qua nhiều đẳng thức có thể giải thích bằng **hai cách đếm cùng một tập kết quả**.

### 15.1. Hệ thức Pascal

Với `1≤k≤n−1`:

\[
\binom{n}{k}
=
\binom{n-1}{k-1}
+
\binom{n-1}{k}.
\]

**Chứng minh theo trường hợp:** cố định một người `An` trong nhóm `n` người, cần chọn nhóm `k` người:

- Nếu **chọn An**, cần chọn thêm `k−1` người trong `n−1` người còn lại: `C(n−1,k−1)` cách.
- Nếu **không chọn An**, chọn cả `k` từ `n−1` người còn lại: `C(n−1,k)` cách.

Hai trường hợp loại trừ nhau và bao quát tất cả nhóm, nên cộng được.

Hệ thức tạo **tam giác Pascal**:

~~~text
n=0                 1
n=1               1   1
n=2             1   2   1
n=3           1   3   3   1
n=4         1   4   6   4   1
n=5       1   5  10  10   5   1
~~~

Mỗi số ở bên trong bằng tổng hai số ngay trên nó.

### 15.2. Số tập con của tập n phần tử

Một tập `n` phần tử có:

\[
2^n
\]

tập con, **bao gồm tập rỗng và chính tập ban đầu**.

Lý do: với mỗi phần tử, ta quyết định **chọn** hay **không chọn**, tạo 2 lựa chọn cho mỗi trong `n` phần tử. Dùng quy tắc nhân cho `n` quyết định nhận được `2^n`.

Mặt khác, tập con có thể có kích thước từ 0 đến `n`, nên cũng có:

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n.
\]

Đây là một đẳng thức quan trọng giúp liên hệ **tổ hợp, nhị phân và không gian trạng thái**. Trong lập trình, một tập con có thể biểu diễn bằng **bitmask `n` bit**, mỗi bit cho biết có chọn phần tử tương ứng hay không.

### 15.3. Nhị thức Newton

Với `n≥0`:

\[
(a+b)^n
=
\sum_{k=0}^{n}\binom{n}{k}a^{n-k}b^k.
\]

Vì sao hệ số là `C(n,k)`? Khi khai triển `n` thừa số `(a+b)`, để nhận một hạng tử `a^{n-k}b^k`, ta phải chọn `b` từ **đúng `k` thừa số**, và chọn `a` từ các thừa số còn lại. Có `C(n,k)` cách chọn vị trí cho `b`.

Ví dụ:

\[
(a+b)^3=a^3+3a^2b+3ab^2+b^3.
\]

Khi đặt `a=b=1`, nhận lại đẳng thức tổng các hệ số bằng `2^n`.

## 16. Đếm đường đi trên lưới: từ tổ hợp đến quy hoạch động

Giả sử một robot xuất phát tại `(0,0)` và muốn đến `(r,d)` trên lưới ô vuông. Robot **chỉ được đi sang phải (R)** hoặc **đi lên (U)** một đơn vị mỗi bước.

Mỗi đường đi phải có đúng `r` bước R và `d` bước U, tổng `r+d` bước. Chọn `r` vị trí trong chuỗi bước để đặt R, còn lại là U:

\[
N=\binom{r+d}{r}=\binom{r+d}{d}.
\]

**Ví dụ:** cần 3 bước sang phải và 2 bước lên. Số đường:

\[
\binom{5}{3}=\binom{5}{2}=10.
\]

Công thức áp dụng vì không có chướng ngại và mọi thứ tự của 3 bước R, 2 bước U đều tạo đường đi hợp lệ.

### 16.1. Có một điểm bị chặn

Giả sử chặn điểm `(1,1)` trong ví dụ đường đi đến `(3,2)`.

- Tổng số đường: `C(5,2)=10`.
- Số đường **đi qua `(1,1)`**: từ `(0,0)` đến `(1,1)` có `C(2,1)=2` cách; từ `(1,1)` đến `(3,2)` còn 2 bước R và 1 bước U, có `C(3,1)=3` cách.
- Quy tắc nhân cho số đường đi qua điểm chặn: `2×3=6`.
- Số đường tránh điểm chặn: `10−6=4`.

Ở đây mỗi đường đi qua điểm `(1,1)` có **một cách phân tách duy nhất** thành tiền tố và hậu tố, nên phép nhân không đếm trùng.

### 16.2. Nhiều vật cản: dùng truy hồi

Khi có nhiều điểm bị chặn hoặc hình dạng lưới phức tạp, việc trừ từng trường hợp đi qua vật cản có thể làm các trường hợp giao nhau phức tạp. Một cách tổng quát là **quy hoạch động**.

Đặt `dp[i][j]` là số đường hợp lệ từ `(0,0)` tới `(i,j)`. Nếu ô `(i,j)` không bị chặn và không phải điểm bắt đầu:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1],
\]

coi các chỉ số ngoài lưới đóng góp 0. Nếu ô bị chặn thì `dp[i][j]=0`; tại điểm xuất phát không bị chặn đặt `dp[0][0]=1`.

Bởi đường tới ô này phải đến từ **bên trái hoặc bên dưới**, và hai trường hợp có bước cuối khác nhau, quy tắc cộng áp dụng chính xác.

~~~python
def dem_duong_di(r: int, d: int, chan: set[tuple[int, int]]) -> int:
    """Đếm đường từ (0, 0) đến (r, d), chỉ đi phải hoặc lên."""
    if r < 0 or d < 0:
        raise ValueError("Toa do dich phai khong am")

    dp = [[0] * (d + 1) for _ in range(r + 1)]

    for i in range(r + 1):
        for j in range(d + 1):
            if (i, j) in chan:
                continue
            if i == 0 and j == 0:
                dp[i][j] = 1
            else:
                tu_trai = dp[i - 1][j] if i > 0 else 0
                tu_duoi = dp[i][j - 1] if j > 0 else 0
                dp[i][j] = tu_trai + tu_duoi

    return dp[r][d]

print(dem_duong_di(3, 2, {(1, 1)}))  # 4
~~~

Thuật toán dùng `O((r+1)(d+1))` ô nhớ và thời gian, giả định tra cứu phần tử trong tập `chan` có chi phí trung bình `O(1)`. Có thể tối ưu bộ nhớ còn `O(d+1)` khi chỉ cần kết quả và xử lý trạng thái theo thứ tự phù hợp.

## 17. Tính số cách bằng Python: công thức và sinh phương án

Python có các công cụ giúp triển khai những phép đếm cơ bản:

~~~python
from math import factorial, perm, comb

print(factorial(5))  # 120
print(perm(8, 3))    # 336: chỉnh hợp không lặp
print(comb(6, 2))    # 15: tổ hợp không lặp
print(comb(20, 5))   # 15504
~~~

Với các phiên bản Python có hỗ trợ, `math.perm(n,k)` tính chỉnh hợp và `math.comb(n,k)` tính tổ hợp theo số nguyên chính xác. Python cho phép số nguyên có độ chính xác tùy ý nhưng bộ nhớ và thời gian tính vẫn có giới hạn thực tế.

### 17.1. Phân biệt đếm với sinh tất cả

Thư viện `itertools` có thể **sinh** các bộ chọn:

~~~python
from itertools import permutations, combinations, product
from itertools import combinations_with_replacement

ds = ["A", "B", "C"]

print(list(permutations(ds, 2)))
# [('A', 'B'), ('A', 'C'), ('B', 'A'),
#  ('B', 'C'), ('C', 'A'), ('C', 'B')]

print(list(combinations(ds, 2)))
# [('A', 'B'), ('A', 'C'), ('B', 'C')]

print(list(product(ds, repeat=2)))
# 9 bộ có thứ tự, cho phép lặp

print(list(combinations_with_replacement(ds, 2)))
# [('A', 'A'), ('A', 'B'), ('A', 'C'),
#  ('B', 'B'), ('B', 'C'), ('C', 'C')]
~~~

Các hàm này tạo bộ kết quả dựa trên **vị trí phần tử trong đầu vào**. Nếu đầu vào có hai giá trị bằng nhau, chẳng hạn `["A", "A", "B"]`, `permutations` hoặc `combinations` có thể tạo các bộ **có giá trị giống nhau** từ những vị trí khác nhau. Muốn đếm các kết quả khác nhau **theo giá trị**, cần xử lý phần tử trùng và mô hình hóa rõ xem các bản sao có phân biệt hay không.

**Chú ý:** dùng `list(...)` để chứa mọi phương án chỉ phù hợp tập nhỏ. Với `n` lớn, `n!`, `A_n^k` hay `n^k` tăng cực nhanh. Nếu mục tiêu chỉ cần **số lượng**, nên tính bằng công thức hoặc quy hoạch động mà không tạo các phương án.

### 17.2. Một ví dụ kiểm tra bằng sinh phương án nhỏ

~~~python
from itertools import combinations

ds = ["An", "Binh", "Chi", "Dung"]
nhom = list(combinations(ds, 2))
print(len(nhom))  # 6
print(nhom)
# [('An', 'Binh'), ('An', 'Chi'), ('An', 'Dung'),
#  ('Binh', 'Chi'), ('Binh', 'Dung'), ('Chi', 'Dung')]
~~~

Ví dụ nhỏ giúp phát hiện lỗi mô hình như thiếu trường hợp hoặc đếm trùng. Tuy nhiên, nó **không thay thế chứng minh tổng quát** cho mọi `n, k`.

## 18. Quy hoạch động khi không có công thức đóng đơn giản

Không phải bài toán đếm nào cũng quy về một công thức giai thừa. Một cách tổng quát là định nghĩa số cách cho **bài toán con**, sau đó kết hợp các trường hợp bằng quy tắc cộng hoặc nhân.

### 18.1. Đếm cách đổi tiền không xét thứ tự

Giả sử có các mệnh giá 1, 2 và 5, mỗi mệnh giá có thể dùng **không giới hạn**. Có bao nhiêu cách trả đúng 5 đơn vị tiền nếu **chỉ xét số tờ mỗi loại**, không xét thứ tự đưa tiền?

Các cách:

- `5`.
- `2+2+1`.
- `2+1+1+1`.
- `1+1+1+1+1`.

Có **4 cách**.

Có thể dùng mảng `dp[s]` lưu số cách tạo tổng `s` bằng các mệnh giá **đã xử lý**:

~~~python
def dem_cach_doi_tien(kinds: list[int], target: int) -> int:
    if target < 0:
        return 0
    if any(c <= 0 for c in kinds) or len(set(kinds)) != len(kinds):
        raise ValueError("Menh gia phai duong va khong trung")

    dp = [0] * (target + 1)
    dp[0] = 1

    for coin in kinds:
        for s in range(coin, target + 1):
            dp[s] += dp[s - coin]

    return dp[target]

print(dem_cach_doi_tien([1, 2, 5], 5))  # 4
~~~

**Vì sao thứ tự vòng lặp quan trọng?** Ta xử lý **từng mệnh giá** ở vòng ngoài; vì vậy một phương án với hai tờ mệnh giá 2 và một tờ mệnh giá 1 chỉ được tính **một lần theo số lượng từng loại**. Vòng tổng tiền đi tăng dần cho phép dùng một mệnh giá nhiều lần.

Nếu yêu cầu đếm **các chuỗi sử dụng tiền có thứ tự**, đặt vòng tổng tiền ở ngoài, mệnh giá ở trong:

~~~python
def dem_chuoi_tien(kinds: list[int], target: int) -> int:
    if target < 0:
        return 0
    if any(c <= 0 for c in kinds) or len(set(kinds)) != len(kinds):
        raise ValueError("Menh gia phai duong va khong trung")

    dp = [0] * (target + 1)
    dp[0] = 1

    for s in range(1, target + 1):
        for coin in kinds:
            if coin <= s:
                dp[s] += dp[s - coin]

    return dp[target]

print(dem_chuoi_tien([1, 2, 5], 5))  # 9
~~~

Kết quả tăng từ **4 lên 9** vì các chuỗi `2,1,2` và `1,2,2` được coi là **khác nhau**. Đây là minh họa rõ rằng **thứ tự có quan trọng hay không** không chỉ quyết định công thức tổ hợp, mà còn quyết định **trạng thái và thứ tự duyệt của thuật toán**.

### 18.2. Chọn mỗi vật phẩm tối đa một lần

Nếu mỗi vật phẩm có một giá trị và được dùng tối đa một lần, có thể dùng quy hoạch động theo tổng. Trong vòng xử lý **mỗi vật phẩm**, duyệt tổng tiền **giảm dần** để không dùng vật phẩm đó nhiều hơn một lần.

~~~python
def dem_tap_con_co_tong(values: list[int], target: int) -> int:
    if target < 0 or any(v <= 0 for v in values):
        raise ValueError("Yeu cau so duong va target khong am")

    dp = [0] * (target + 1)
    dp[0] = 1

    for v in values:
        for s in range(target, v - 1, -1):
            dp[s] += dp[s - v]

    return dp[target]

print(dem_tap_con_co_tong([1, 2, 2], 3))  # 2
~~~

Trong ví dụ, hai vật phẩm giá trị 2 **được coi là hai vật phẩm phân biệt theo vị trí trong danh sách**, nên có hai cách chọn “vật phẩm 1” cùng với một trong hai vật phẩm giá trị 2. Nếu hai vật phẩm 2 **không phân biệt**, cần mô hình đếm khác.

### 18.3. Chi phí của quy hoạch động

Với `m` mệnh giá và tổng mục tiêu `T`, các cách tiếp cận trên thường dùng `O(mT)` phép cập nhật và `O(T)` bộ nhớ. Đây là **độ phức tạp giả đa thức (pseudo-polynomial)** theo giá trị số `T`: nếu `T` được mã hóa bằng hệ nhị phân, độ dài đầu vào để viết `T` chỉ khoảng `O(log T)` bit. Không nên nhầm `O(mT)` với một thuật toán đa thức theo **số bit của đầu vào**.

## 19. Độ phức tạp tính toán và vấn đề số nguyên lớn

### 19.1. Đếm được không có nghĩa liệt kê được

Ví dụ có 30 phần tử phân biệt:

\[
30!\approx 2{,}65\times10^{32}.
\]

Chương trình có thể **tính số `30!`** nhanh bằng nhiều phép nhân trên số nguyên lớn. Nhưng việc **liệt kê** từng hoán vị sẽ tạo khoảng `2,65×10³²` kết quả. Không gian đầu ra quá lớn để xử lý thực tế.

Tương tự, việc tính `C(n,k)` có thể hiệu quả, trong khi liệt kê mọi tập con `k` phần tử phải tạo ít nhất `C(n,k)` kết quả.

Với mỗi kết quả là một bộ `k` phần tử, riêng việc xuất đầy đủ các bộ đã tốn tối thiểu cỡ `Ω(k C(n,k))` thao tác nếu ghi ra từng phần tử và bỏ qua chi phí mã hóa khác. **Kích thước đầu ra** chính là giới hạn của bất cứ thuật toán liệt kê đầy đủ nào.

### 19.2. Tính tổ hợp mà không tạo ba giai thừa lớn

Có thể dùng tính đối xứng:

\[
\binom{n}{k}=\binom{n}{n-k}.
\]

Đặt `r = min(k,n−k)` rồi dùng công thức:

\[
\binom{n}{r}
=\prod_{i=1}^{r}\frac{n-r+i}{i}.
\]

Có thể tính dần bằng các số nguyên; ở mỗi bước trung gian, kết quả `C(n−r+i,i)` vẫn là số nguyên:

~~~python
def to_hop(n: int, k: int) -> int:
    if n < 0 or k < 0 or k > n:
        raise ValueError("Can 0 <= k <= n")
    k = min(k, n - k)
    value = 1
    for i in range(1, k + 1):
        value = value * (n - k + i) // i
    return value

print(to_hop(20, 5))  # 15504
~~~

Cách tính có `O(min(k,n−k))` vòng lặp; chi phí thực của phép nhân/chia số nguyên lớn phụ thuộc độ dài bit, không nên mặc định các phép toán này luôn có chi phí hằng số với mọi kích thước.

Trong Python, `math.comb` là lựa chọn thư viện chuẩn khi chỉ cần kết quả chính xác.

### 19.3. Tràn số trong ngôn ngữ dùng số nguyên cố định

Một biến số nguyên 32 bit có dấu không thể biểu diễn `13! = 6.227.020.800` vì vượt giới hạn `2.147.483.647`. Trong ngôn ngữ như C/C++ hay Java, cần chú ý độ rộng kiểu và quy tắc tràn số; với số lớn có thể dùng thư viện số nguyên tùy ý hoặc phương pháp tính phù hợp.

Không thể suy ra kết quả tổ hợp chính xác bằng cách tính các giai thừa rồi chia nếu **các giai thừa đã bị tràn**.

### 19.4. Tính theo modulo

Trong lập trình thi đấu, đôi khi yêu cầu trả kết quả theo modulo `m`, chẳng hạn `1.000.000.007`, để giữ kích thước kết quả nhỏ.

Nếu `m` là **số nguyên tố** và các mẫu số không chia hết cho `m`, có thể dùng **nghịch đảo modulo** để xử lý phép chia khi tính tổ hợp. Nhưng không được thay phép chia số nguyên bằng “chia bình thường sau khi lấy modulo”:

\[
\frac{a\bmod m}{b\bmod m}
\]

không tự động bằng `(a/b) mod m`. Phép chia modulo cần điều kiện về **phần tử khả nghịch**; khi `b` và `m` không nguyên tố cùng nhau, nghịch đảo của `b` có thể không tồn tại.

Với `m` nguyên tố và `n<m`, có thể dùng bảng giai thừa và nghịch đảo giai thừa để tính nhiều truy vấn `C(n,k)` nhanh. Nếu `n≥m`, giai thừa `n!` bằng 0 modulo `m`, nên cách dùng nghịch đảo trực tiếp cần thay đổi, ví dụ áp dụng định lý Lucas hoặc thuật toán chuyên biệt nếu phù hợp.

## 20. Kết nối với xác suất và không gian mẫu

Đếm số phương án giúp tính xác suất khi các kết quả sơ cấp **đồng khả năng**.

Nếu không gian mẫu hữu hạn là `Ω` và mọi kết quả sơ cấp có xác suất như nhau, với biến cố `E⊆Ω`:

\[
\Pr(E)=\frac{|E|}{|\Omega|}.
\]

**Ví dụ:** gieo hai xúc xắc công bằng, phân biệt được xúc xắc thứ nhất và thứ hai. Mỗi xúc xắc có 6 mặt nên có:

\[
6\times6=36
\]

cặp kết quả **có thứ tự**, đều khả năng.

Số cặp có tổng bằng 7 là:

~~~text
(1,6), (2,5), (3,4), (4,3), (5,2), (6,1)
~~~

Có 6 cặp nên:

\[
\Pr(\text{tổng bằng 7})=\frac6{36}=\frac16.
\]

**Vì sao phải xem thứ tự?** Nếu gộp `(1,6)` và `(6,1)` thành một cặp **không có thứ tự**, các nhóm gộp không còn đồng xác suất như nhau: nhóm `{1,6}` có hai kết quả sơ cấp, còn nhóm `{3,3}` chỉ có một. Không được lấy “số nhóm thuận lợi chia số nhóm tổng” nếu các nhóm không đồng khả năng.

### 20.1. Chọn ngẫu nhiên nhóm k người

Nếu chọn ngẫu nhiên **đều** một nhóm 3 người từ 5 nữ và 4 nam, xác suất nhóm có ít nhất 2 nữ là:

\[
\Pr(\text{ít nhất 2 nữ})
=\frac{\binom{5}{2}\binom{4}{1}+\binom{5}{3}}
{\binom{9}{3}}
=\frac{50}{84}
=\frac{25}{42}.
\]

Điều kiện “chọn nhóm đồng xác suất” là điều cần nêu rõ. Nếu cách chọn ưu tiên một số người, chỉ lấy số nhóm thuận lợi chia số nhóm tổng sẽ không đúng.

## 21. Các ví dụ ứng dụng trong khoa học máy tính

### 21.1. Sinh bộ kiểm thử

Một API nhận ba tham số độc lập theo mô hình kiểm thử:

- `format` có 3 giá trị.
- `language` có 4 giá trị.
- `mode` có 2 giá trị.

Nếu mọi tổ hợp đều hợp lệ, số bộ kiểm thử đầy đủ là:

\[
3\times4\times2=24.
\]

Nếu một số tổ hợp không hợp lệ, không thể lấy tích rồi khẳng định có 24 **bộ hợp lệ**. Cần xác định ràng buộc và trừ hoặc đếm lại. Khi số tham số tăng mạnh, kiểm thử toàn bộ có thể trở nên đắt đỏ; kỹ thuật chọn mẫu hay kiểm thử theo cặp là một **phương án thiết kế kiểm thử**, không làm thay đổi con số của không gian kết hợp đầy đủ.

### 21.2. Không gian trạng thái và bitmask

Có 12 tùy chọn bật/tắt độc lập, số trạng thái là:

\[
2^{12}=4\,096.
\]

Một bitmask 12 bit có thể mã hóa từng tổ hợp theo quy tắc **bit `i` = 1 nếu chọn tùy chọn `i`**. Nếu cần thử mọi cấu hình, số trường hợp tăng theo hàm mũ, có thể làm tìm kiếm vét cạn khó mở rộng.

### 21.3. Cặp quan hệ trong đồ thị

Một đồ thị vô hướng đơn có `n` đỉnh phân biệt, không có vòng tự nối, mỗi cặp đỉnh có **tối đa một cạnh**. Số cặp đỉnh có thể tạo cạnh là:

\[
\binom{n}{2}=\frac{n(n-1)}{2}.
\]

Với `n=10`, có tối đa 45 cạnh.

Nếu là đồ thị **có hướng** không có vòng tự nối, mỗi cạnh `u→v` khác với `v→u`, nên số cặp có thứ tự khả dĩ là:

\[
A_n^2=n(n-1).
\]

Với `n=10` có 90 cung khả dĩ. Đây là khác biệt giữa **tổ hợp** và **chỉnh hợp** ngay trong một mô hình cấu trúc dữ liệu.

### 21.4. Số cặp cần so sánh

Nếu cần so sánh từng **cặp không thứ tự** trong `n` hồ sơ, có `C(n,2)` cặp. Một thuật toán so sánh mọi cặp có số cặp tăng theo `Θ(n²)`, dù thời gian thực còn phụ thuộc chi phí mỗi phép so sánh.

Nếu so sánh hai chiều có ý nghĩa riêng, số cặp có thứ tự có thể lên `n(n−1)`.

### 21.5. Cơ sở dữ liệu và ràng buộc tính duy nhất

Giả sử bảng có `n` tài khoản phân biệt; có `C(n,2)` cặp tài khoản cần kiểm tra nếu thuật toán ngây thơ so sánh **từng cặp** để tìm tên trùng. Dùng tập băm hoặc chỉ mục phù hợp có thể phát hiện giá trị trùng hiệu quả hơn mà không liệt kê mọi cặp.

Các quy tắc đếm giúp nhận ra kích thước không gian cặp tiềm năng, từ đó đánh giá vì sao một hướng thuật toán có thể tốn `O(n²)` thay vì `O(n)` trung bình trong những giả định thích hợp.

## 22. Những lỗi lập luận thường gặp

| Sai lầm | Ví dụ sai | Cách sửa |
| --- | --- | --- |
| Quên xét thứ tự | Chọn 3 vai trò bằng `C(n,3)` | Nếu vai trò khác nhau, dùng `A_n^3` |
| Đếm trùng thứ tự | Chọn một nhóm bằng `A_n^k` | Mỗi nhóm bị tính `k!` lần; dùng `C_n^k` |
| Quên lặp | PIN cho lặp nhưng dùng `A_{10}^4` | Dùng `10^4` khi mọi vị trí đều có 10 khả năng |
| Cho phép số bắt đầu bằng 0 khi không được | “Số 4 chữ số” dùng `10^4` | Chữ số đầu có 9 lựa chọn |
| Cộng các nhóm có giao nhau | `|A∪B|=|A|+|B|` | Trừ `|A∩B|` |
| Nhân khi số nhánh không đều | Nhân một số cố định cho mọi nhánh | Đếm từng nhánh rồi cộng |
| Xem phần tử giống nhau là khác nhau | Xếp `BANANA` bằng `6!` | Chia `3!2!` |
| Dùng sao-vạch khi có giới hạn trên | Chia số lượng với `x_i≤M` nhưng bỏ điều kiện | Dùng chia trường hợp, bao hàm – loại trừ hoặc DP |
| Chỉ đếm giá trị kết quả mà quên cách phân biệt đối tượng | Hai món cùng giá trị nhưng gắn nhãn riêng | Xác định số vật phẩm phân biệt theo danh tính |
| Tin rằng số cách nhỏ thì liệt kê sẽ rẻ | `C(n,k)` có thể rất lớn | Ước lượng kích thước đầu ra trước |
| Đếm để tính xác suất nhưng quên đồng khả năng | Gộp cặp xúc xắc thành nhóm không thứ tự | Dùng không gian mẫu đúng và xác suất từng kết quả |
| Lấy modulo rồi chia thông thường | `(a mod m)/(b mod m)` | Cần nghịch đảo modulo hợp lệ hoặc thuật toán khác |

## 23. Bài tập tự luyện kèm lời giải

### Bài 1. Ba vị trí khác nhau

**Đề:** Từ 7 ứng viên, chọn trưởng nhóm, phó nhóm và thủ quỹ; không ai giữ hai chức vụ. Có bao nhiêu cách?

**Giải:** Có thứ tự vai trò và không lặp:

\[
A_7^3=7\times6\times5=210.
\]

### Bài 2. Chọn nhóm không vai trò

**Đề:** Chọn 4 học viên từ 9 học viên phân biệt để tham dự một buổi đào tạo, không phân vai.

**Giải:**

\[
\binom94=\frac{9!}{4!5!}=126.
\]

### Bài 3. Mã có lặp

**Đề:** Mã gồm 5 ký tự, mỗi ký tự là A, B hoặc C; cho phép lặp, thứ tự quan trọng. Có bao nhiêu mã?

**Giải:**

\[
3^5=243.
\]

### Bài 4. Hoán vị chữ lặp

**Đề:** Có bao nhiêu chuỗi khác nhau tạo từ các chữ cái `LEVEL`?

**Giải:** Có 5 ký tự, `L` lặp 2 lần, `E` lặp 2 lần, `V` xuất hiện 1 lần:

\[
\frac{5!}{2!2!}=30.
\]

### Bài 5. Chọn bánh có lặp

**Đề:** Chọn 4 chiếc bánh từ 3 loại, mỗi loại có đủ, không quan tâm thứ tự chọn. Có bao nhiêu cách?

**Giải:** Tổ hợp có lặp:

\[
\binom{3+4-1}{4}=\binom64=15.
\]

### Bài 6. Chia phần thưởng

**Đề:** Chia 8 phần thưởng giống nhau cho 3 học viên phân biệt, mỗi người nhận **ít nhất một** phần. Có bao nhiêu cách?

**Giải:** Số nghiệm nguyên dương của `x₁+x₂+x₃=8`:

\[
\binom{8-1}{3-1}=\binom72=21.
\]

### Bài 7. Chọn nhóm có điều kiện

**Đề:** Từ 6 nữ và 5 nam, chọn nhóm 4 người có **đúng 2 nữ và 2 nam**.

**Giải:**

\[
\binom62\binom52=15\times10=150.
\]

Đây là một trường hợp xác định nên dùng quy tắc nhân giữa chọn nữ và nam.

### Bài 8. Phần bù trong sắp xếp

**Đề:** Có 5 người phân biệt xếp một hàng. Hai người An và Bình không được đứng cạnh nhau.

**Giải:** Tổng `5!=120`; đứng cạnh `2!4!=48`. Số hợp lệ:

\[
120-48=72.
\]

### Bài 9. Chọn các cạnh

**Đề:** Có 8 máy tính phân biệt. Nếu nối tối đa một đường truyền vô hướng giữa mỗi cặp máy tính, có bao nhiêu đường truyền tiềm năng?

**Giải:**

\[
\binom82=28.
\]

### Bài 10. Đếm đường đi

**Đề:** Robot đi từ `(0,0)` tới `(4,3)`, chỉ được sang phải hoặc lên, không có chướng ngại.

**Giải:** Cần 4 bước phải và 3 bước lên:

\[
\binom74=\binom73=35.
\]

### Bài 11. Bao hàm – loại trừ

**Đề:** Trong 30 học viên, 17 người biết Java, 14 người biết Python và 6 người biết cả hai. Có bao nhiêu người biết ít nhất một trong hai ngôn ngữ? Có bao nhiêu người không biết ngôn ngữ nào trong hai ngôn ngữ?

**Giải:**

\[
|J\cup P|=17+14-6=25.
\]

Số người không thuộc hợp của hai nhóm:

\[
30-25=5.
\]

### Bài 12. Chọn ít nhất một

**Đề:** Từ 8 tính năng bật/tắt độc lập, chọn **ít nhất một** tính năng để kích hoạt. Có bao nhiêu cấu hình?

**Giải:** Tổng `2^8=256` cấu hình; loại cấu hình không bật tính năng nào:

\[
2^8-1=255.
\]

### Bài 13. Hai cách đếm cùng một số

**Đề:** Chứng minh `C(n,k)=C(n,n−k)`.

**Giải:** Mỗi tập con `k` phần tử của một tập `n` phần tử tương ứng duy nhất với tập bù gồm `n−k` phần tử. Ánh xạ lấy tập bù là song ánh (một-một và phủ), nên số lượng hai loại tập con bằng nhau.

### Bài 14. Chọn chính xác k bit bật

**Đề:** Một dãy 12 bit phải có đúng 4 bit bằng 1. Có bao nhiêu dãy hợp lệ?

**Giải:** Chọn 4 vị trí trong 12 vị trí để đặt 1:

\[
\binom{12}{4}=495.
\]

Thứ tự vị trí được cố định, nên mỗi tập 4 vị trí xác định chính xác một dãy bit.

### Bài 15. Phân biệt đếm và liệt kê

**Đề:** Một người muốn sinh tất cả hoán vị của 12 phần tử khác nhau. Có bao nhiêu kết quả? Vì sao chỉ biết thuật toán tạo một hoán vị nhanh chưa đủ để xử lý toàn bộ tập?

**Giải:**

\[
12!=479\,001\,600.
\]

Để xuất đủ tất cả hoán vị, ít nhất phải tạo hoặc phát ra gần 479 triệu kết quả, mỗi kết quả gồm 12 phần tử. Chi phí đầu ra và lưu trữ có thể vượt giới hạn, bất kể việc tính riêng giá trị `12!` rất nhanh.

## 24. Quy trình chọn phương pháp đếm trong thực hành

Khi gặp một đề toán hoặc một yêu cầu phần mềm có câu hỏi “có bao nhiêu cách?”, hãy áp dụng trình tự sau:

1. **Nêu rõ một kết quả là gì:** nhóm, dãy, thứ tự, tập con, cấu hình, phân phối số lượng hay đường đi.
2. **Xác định phân biệt và lặp:** các đối tượng có danh tính riêng? Một đối tượng được dùng bao nhiêu lần?
3. **Kiểm tra thứ tự:** hoán đổi vị trí, vai trò hoặc thời gian có tạo phương án mới không?
4. **Vẽ cây hoặc liệt kê ví dụ cực nhỏ:** với `n=2` hoặc `n=3`, thử xác minh thế nào là trùng kết quả.
5. **Tách trường hợp:** trường hợp loại trừ nhau thì cộng; các bước nối tiếp với số lựa chọn phù hợp thì nhân.
6. **Chọn công thức cơ bản:** `n!`, `A_n^k`, `C_n^k`, `n^k`, tổ hợp có lặp hoặc hoán vị có phần tử giống nhau.
7. **Xử lý ràng buộc:** gộp khối, dùng khoảng trống, phần bù, bao hàm – loại trừ hoặc quy hoạch động.
8. **Kiểm tra bằng cách đếm khác nếu có thể:** ví dụ chia trường hợp và phần bù phải cho cùng kết quả.
9. **Phân biệt chỉ cần số cách với cần xuất từng cách:** nếu chỉ cần số lượng, tránh liệt kê một không gian kết quả rất lớn.
10. **Liên hệ mô hình triển khai:** trong chương trình, cơ sở dữ liệu hay mạng, các quy tắc dữ liệu có cho phép những kết quả đã đếm không?

Một kiểm tra cuối rất hiệu quả là tự hỏi: **“Liệu cùng một kết quả có bị tôi đếm hai lần hay có kết quả hợp lệ nào chưa được đếm?”**. Hai lỗi **đếm trùng** và **bỏ sót** là nguồn gốc của phần lớn sai lầm trong quy tắc đếm và tổ hợp.

Hoán vị, chỉnh hợp và tổ hợp không chỉ là những công thức giai thừa để ghi nhớ. Chúng là kết quả của **quy tắc cộng, quy tắc nhân và cách xác định sự khác nhau giữa các kết quả**. Từ việc chọn nhóm học tập đến xây dựng không gian kiểm thử, từ đếm đường đi đến đánh giá số trạng thái của thuật toán, khả năng mô hình hóa chính xác giúp người học chuyển một câu hỏi thực tế thành một phép tính có thể giải thích, kiểm tra và sử dụng trong thiết kế phần mềm.
