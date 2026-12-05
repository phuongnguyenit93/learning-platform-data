# Quy tắc cộng và các trường hợp rời nhau

Trong chương **Nguyên lý đếm**, bài học này trình bày quy tắc cộng: nếu một lựa chọn có thể được thực hiện theo nhiều trường hợp loại trừ lẫn nhau, số cách thực hiện là tổng số cách của từng trường hợp. Điều kiện quan trọng là các trường hợp phải rời nhau, tức không có kết quả nào bị tính vào hai trường hợp cùng lúc. Khi các trường hợp chồng lấn, cần tách lại cách phân loại hoặc dùng công thức bao hàm – loại trừ để tránh đếm trùng.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Quy tắc cộng là nền tảng để đếm số cấu hình, phân tích trường hợp trong thuật toán, tính số lựa chọn của định dạng dữ liệu và xác định kích thước không gian trạng thái.

Sau bài học, người học có thể:

- Phát biểu quy tắc cộng cho hai hoặc nhiều trường hợp rời nhau.
- Mô hình hóa các lựa chọn bằng tập hợp và lực lượng của hợp.
- Phân biệt các trường hợp rời nhau với các trường hợp bao phủ toàn bộ không gian kết quả.
- Phát hiện và loại bỏ việc đếm trùng khi các trường hợp giao nhau.
- Áp dụng công thức bao hàm – loại trừ cho hai tập hợp.
- Chia một bài toán đếm thành các trường hợp vừa rời nhau vừa bao phủ đầy đủ.
- Kết hợp quy tắc cộng với quy tắc nhân trong bài toán nhiều bước.
- Kiểm tra giả thiết và diễn giải kết quả đếm trong các tình huống khoa học máy tính.

## 1. Ý tưởng của quy tắc cộng

Giả sử một công việc có thể được thực hiện theo trường hợp `A` hoặc trường hợp `B`. Nếu:

- Có `m` cách thực hiện trường hợp `A`.
- Có `n` cách thực hiện trường hợp `B`.
- Không có cách nào thuộc đồng thời cả `A` và `B`.

thì tổng số cách thực hiện công việc là:

\[
\boxed{m+n.}
\]

Đây là **quy tắc cộng** (*addition rule* hoặc *sum rule*). Ta cộng số cách của từng trường hợp vì mỗi kết quả chỉ xuất hiện trong đúng một trường hợp.

Ví dụ, một sinh viên chọn đúng một môn tự chọn trong danh sách gồm 4 môn khoa học dữ liệu hoặc 3 môn thiết kế. Nếu hai nhóm môn không có môn nào trùng nhau, sinh viên có:

\[
4+3=7
\]

cách chọn.

Từ “hoặc” trong bài toán đếm cần được hiểu cẩn thận. Nếu chọn một phương án thuộc `A` hoặc một phương án thuộc `B`, và một kết quả có thể thuộc cả hai, phép cộng đơn giản có thể đếm kết quả đó hai lần. Điều kiện rời nhau chính là điều giúp phép cộng trực tiếp hợp lệ.

## 2. Phát biểu bằng tập hợp

Gọi `A` và `B` là hai tập hữu hạn các kết quả. Nếu chúng **rời nhau** (*disjoint*), nghĩa là:

\[
A\cap B=\varnothing,
\]

thì:

\[
\boxed{|A\cup B|=|A|+|B|.}
\]

Ký hiệu `|A|` là lực lượng, tức số phần tử của tập `A`.

Với `k` tập hữu hạn đôi một rời nhau `A₁,A₂,...,Aₖ`, ta có:

\[
A_i\cap A_j=\varnothing\quad(i\ne j)
\]

và:

\[
\boxed{\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.}
\]

Điều kiện “đôi một rời nhau” có nghĩa là mọi cặp tập khác nhau đều không giao nhau. Chỉ kiểm tra một vài cặp là chưa đủ nếu có nhiều hơn hai trường hợp.

### Ví dụ: chọn một loại tài khoản

Một hệ thống cung cấp ba loại tài khoản miễn phí, tiêu chuẩn và quản trị. Giả sử mỗi tài khoản chỉ có đúng một loại tại thời điểm tạo. Nếu số cấu hình hợp lệ của ba nhóm lần lượt là 12, 8 và 3, tổng số cấu hình là:

\[
12+8+3=23.
\]

Các nhóm loại tài khoản là rời nhau theo định nghĩa nên không có cấu hình nào bị tính hai lần.

## 3. Phân biệt rời nhau và bao phủ đầy đủ

Hai tính chất thường được dùng khi chia bài toán thành trường hợp:

- **Rời nhau:** một kết quả không thuộc đồng thời hai trường hợp khác nhau.
- **Bao phủ đầy đủ:** mọi kết quả hợp lệ đều thuộc ít nhất một trường hợp.

Một hệ các trường hợp vừa rời nhau vừa bao phủ đầy đủ tạo thành một **phân hoạch** của không gian kết quả. Nếu `Ω` là tập tất cả kết quả có thể có, các tập `A₁,...,Aₖ` là một phân hoạch khi:

\[
\bigcup_{i=1}^{k}A_i=\Omega
\]

và:

\[
A_i\cap A_j=\varnothing\quad\text{với mọi }i\ne j.
\]

Khi đó:

\[
|\Omega|=\sum_{i=1}^{k}|A_i|.
\]

Nếu các trường hợp rời nhau nhưng không bao phủ đầy đủ, phép cộng chỉ đếm các kết quả đã được liệt kê, có thể bỏ sót một số kết quả hợp lệ. Nếu bao phủ đầy đủ nhưng không rời nhau, một số kết quả bị đếm nhiều lần.

### Ví dụ phân loại số nguyên

Xét các số nguyên từ 1 đến 10. Ta chia thành:

- `A`: các số chẵn `{2,4,6,8,10}`.
- `B`: các số lẻ `{1,3,5,7,9}`.

Hai tập rời nhau và hợp của chúng là toàn bộ `{1,2,...,10}`. Vì vậy số phần tử là:

\[
|A|+|B|=5+5=10.
\]

Nếu chỉ lấy các số chẵn mà không có nhóm số lẻ, các trường hợp vẫn rời nhau nhưng không bao phủ toàn bộ không gian ban đầu.

## 4. Kiểm tra các trường hợp có rời nhau không

Để dùng quy tắc cộng, cần chứng minh một kết quả không thể rơi vào hai trường hợp cùng lúc. Có thể kiểm tra bằng một trong các cách sau:

1. **Dựa vào định nghĩa:** các nhóm được định nghĩa bằng những điều kiện loại trừ nhau, chẳng hạn số chẵn và số lẻ.
2. **Dùng giao tập hợp:** chứng minh `Aᵢ∩Aⱼ=∅` với mọi `i≠j`.
3. **Dùng mâu thuẫn:** giả sử một kết quả thuộc cả hai trường hợp, rồi chỉ ra điều đó dẫn đến điều kiện bất khả thi.
4. **Chuẩn hóa phân loại:** chọn một tiêu chí duy nhất để mỗi kết quả được gán vào đúng một nhóm.

Ví dụ, hai nhóm “người dùng đang hoạt động” và “người dùng đã đăng ký” không nhất thiết rời nhau: một người dùng có thể vừa đã đăng ký vừa đang hoạt động. Cộng số người của hai nhóm sẽ đếm những người thuộc cả hai nhóm hai lần.

Ngược lại, hai nhóm “tài khoản có trạng thái `ACTIVE`” và “tài khoản có trạng thái `DISABLED`” là rời nhau nếu hệ thống bảo đảm mỗi tài khoản chỉ có một trạng thái duy nhất trong tập trạng thái đó.

## 5. Khi các trường hợp giao nhau: công thức bao hàm – loại trừ

Nếu hai tập hữu hạn `A` và `B` không rời nhau, cộng `|A|+|B|` sẽ đếm các phần tử thuộc giao `A∩B` hai lần. Ta cần trừ phần giao một lần:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|.}
\]

Đây là công thức **bao hàm – loại trừ** (*inclusion–exclusion*) cho hai tập.

### Ví dụ: người dùng dùng hai tính năng

Một nhóm có 40 người dùng tính năng tìm kiếm, 28 người dùng tính năng xuất báo cáo, trong đó 10 người dùng cả hai. Số người dùng ít nhất một trong hai tính năng là:

\[
40+28-10=58.
\]

Nếu chỉ cộng `40+28`, 10 người dùng chung bị tính hai lần.

Ta cũng có thể chia thành ba trường hợp rời nhau:

- Chỉ dùng tìm kiếm: `40−10=30`.
- Chỉ dùng xuất báo cáo: `28−10=18`.
- Dùng cả hai: `10`.

Khi đó:

\[
30+18+10=58.
\]

Hai cách tính cho cùng kết quả. Cách thứ hai minh họa việc biến các nhóm giao nhau thành những trường hợp rời nhau.

## 6. Chia thành trường hợp rời nhau để đếm dễ hơn

Một bài toán ban đầu có thể được mô tả bằng các nhóm chồng lấn. Ta có thể tạo các trường hợp mới dựa trên một tiêu chí phân loại để chúng rời nhau.

Ví dụ, xét chuỗi nhị phân độ dài 3 có ít nhất một bit bằng 1. Có thể chia theo bit đầu tiên bằng 1 hay bằng 0:

- Trường hợp 1: bit đầu tiên bằng 1. Hai bit còn lại tùy ý, có `2²=4` chuỗi.
- Trường hợp 2: bit đầu tiên bằng 0 và ít nhất một trong hai bit còn lại bằng 1. Có `2²−1=3` chuỗi.

Hai trường hợp rời nhau vì bit đầu tiên không thể đồng thời bằng 0 và 1. Chúng bao phủ tất cả chuỗi có ít nhất một bit bằng 1. Tổng số chuỗi là:

\[
4+3=7.
\]

Ta cũng có thể đếm trực tiếp bằng cách lấy tổng số chuỗi trừ chuỗi toàn 0:

\[
2^3-1=7.
\]

Đây là ví dụ cho thấy quy tắc cộng có thể kết hợp với quy tắc bù hoặc quy tắc nhân.

## 7. Quy tắc cộng kết hợp với quy tắc nhân

Quy tắc cộng dùng khi chọn **một trong các trường hợp rời nhau**. Quy tắc nhân dùng khi thực hiện **nhiều bước liên tiếp**, trong đó mỗi lựa chọn ở bước trước được kết hợp với lựa chọn ở bước sau.

Giả sử một mã có thể thuộc một trong hai dạng:

- Dạng A: gồm 2 chữ cái, mỗi vị trí có 26 lựa chọn. Có `26²` mã.
- Dạng B: gồm 1 chữ cái theo sau bởi 3 chữ số. Có `26·10³` mã.

Nếu hai dạng có độ dài hoặc cấu trúc phân biệt nên không có mã nào thuộc cả hai dạng, tổng số mã là:

\[
26^2+26\cdot10^3.
\]

Trong từng dạng, quy tắc nhân đếm số lựa chọn theo vị trí. Giữa hai dạng, quy tắc cộng kết hợp hai nhóm rời nhau.

Điểm cần kiểm tra là cách định nghĩa dạng mã có tạo ra các tập chuỗi thực sự rời nhau không. Nếu cả hai dạng có thể sinh ra cùng một chuỗi, tổng trên sẽ đếm trùng.

## 8. Quy tắc cộng cho các lựa chọn có nhiều loại

Một cách phân loại hữu ích là chia kết quả theo một thuộc tính có các giá trị loại trừ nhau. Chẳng hạn, khi đếm số chuỗi ký tự độ dài `n`, có thể chia theo ký tự đầu tiên:

- Ký tự đầu là chữ cái thường.
- Ký tự đầu là chữ cái viết hoa.
- Ký tự đầu là chữ số.
- Ký tự đầu thuộc nhóm ký hiệu được cho phép.

Nếu các nhóm ký tự đầu không giao nhau và bao phủ toàn bộ bảng ký tự đầu vào hợp lệ, các trường hợp là một phân hoạch. Ta đếm số chuỗi theo từng nhóm rồi cộng lại.

Nếu mỗi nhóm có `cᵢ` lựa chọn cho ký tự đầu và `r` lựa chọn cho mỗi vị trí còn lại, số chuỗi thuộc nhóm `i` là:

\[
c_i r^{n-1}.
\]

Tổng số chuỗi là:

\[
\sum_i c_i r^{n-1}
=\left(\sum_i c_i\right)r^{n-1}.
\]

Đây là sự kết hợp giữa phân hoạch theo trường hợp và quy tắc nhân cho các vị trí còn lại.

## 9. Đếm theo trường hợp trong thuật toán

Quy tắc cộng thường xuất hiện khi phân tích số khả năng hoặc chi phí theo các nhánh loại trừ nhau.

### Ví dụ: phân tích hai nhánh điều kiện

Giả sử một thuật toán xử lý đầu vào theo hai trường hợp:

```text
if input is empty:
    handle_empty()
else:
    process_nonempty()
```

Hai trường hợp “rỗng” và “không rỗng” rời nhau, đồng thời bao phủ toàn bộ đầu vào chuỗi. Nếu cần đếm số đầu vào trong một miền hữu hạn `Ω`, ta có thể tính:

\[
|\Omega|=|\Omega_{empty}|+|\Omega_{nonempty}|.
\]

Khi phân tích thời gian chạy, ta thường xét từng nhánh riêng rồi lấy cận lớn nhất để mô tả trường hợp xấu nhất; không cộng số đầu vào của hai nhánh để suy ra thời gian chạy. Cần phân biệt **đếm số trường hợp đầu vào** với **cộng chi phí thực thi**.

### Ví dụ: số trạng thái theo loại

Một giao thức có 5 trạng thái khởi tạo, 8 trạng thái xử lý và 3 trạng thái kết thúc. Nếu mỗi trạng thái chỉ thuộc đúng một nhóm, tổng số trạng thái là `5+8+3=16`. Nếu một trạng thái có thể đồng thời được gắn nhãn “xử lý” và “cần xác thực”, hai nhóm nhãn không rời nhau; phải phân loại lại hoặc trừ phần giao.

## 10. Công thức cho nhiều trường hợp

Nếu `A₁,...,Aₖ` là các tập hữu hạn đôi một rời nhau, số phần tử trong hợp là:

\[
\left|A_1\cup A_2\cup\cdots\cup A_k\right|
=|A_1|+|A_2|+\cdots+|A_k|.
\]

Nếu các tập có thể giao nhau, công thức tổng quát hơn phải cộng các lực lượng đơn, trừ các giao đôi, cộng các giao ba, rồi tiếp tục luân phiên dấu:

\[
\begin{aligned}
\left|\bigcup_{i=1}^{k}A_i\right|
={}&\sum_i|A_i|
-\sum_{i<j}|A_i\cap A_j|\\
&+\sum_{i<j<\ell}|A_i\cap A_j\cap A_\ell|
-\cdots\\
&+(-1)^{k+1}|A_1\cap\cdots\cap A_k|.
\end{aligned}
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

Đây là công thức bao hàm – loại trừ tổng quát. Khi các tập đôi một rời nhau, mọi giao của hai tập khác nhau đều rỗng; tất cả các số hạng giao biến mất và công thức rút gọn thành quy tắc cộng.

## 11. Chứng minh quy tắc cộng bằng cách đếm phần tử

Giả sử `A` và `B` là hai tập hữu hạn rời nhau. Vì rời nhau, mỗi phần tử của `A∪B` thuộc đúng một trong hai tập.

Ta có thể liệt kê các phần tử của `A` trước, rồi liệt kê các phần tử của `B`. Không có phần tử nào xuất hiện hai lần giữa hai danh sách vì `A∩B=∅`. Danh sách ghép lại chứa tất cả phần tử của `A∪B` và mỗi phần tử đúng một lần.

Do đó số phần tử của danh sách ghép bằng tổng độ dài hai danh sách:

\[
|A\cup B|=|A|+|B|.
\]

Với nhiều tập đôi một rời nhau, lặp lại lập luận cho từng tập sẽ cho:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.
\]

Lập luận này cũng cho thấy vì sao điều kiện rời nhau là thiết yếu: nếu có phần tử xuất hiện trong hai danh sách, danh sách ghép không còn là cách liệt kê mỗi kết quả đúng một lần.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Cộng số cách của hai nhóm có giao nhau | Kết quả thuộc giao bị đếm hai lần | Kiểm tra giao hoặc dùng bao hàm – loại trừ |
| Nghĩ các trường hợp loại trừ lẫn nhau tự động bao phủ mọi kết quả | Có thể còn kết quả không thuộc trường hợp nào | Kiểm tra cả tính rời nhau và tính bao phủ |
| Chỉ kiểm tra từng trường hợp với một ví dụ | Không chứng minh được hai tập không giao nhau | Dùng định nghĩa tập hợp hoặc lập luận tổng quát |
| Nhầm “A hoặc B” trong ngôn ngữ với OR loại trừ | OR logic thông thường cho phép cả A và B cùng đúng | Xác định rõ giao của hai trường hợp |
| Đếm một đối tượng theo nhiều nhãn | Các nhóm phân loại theo nhãn có thể chồng lấn | Chọn một tiêu chí phân nhóm duy nhất hoặc tách nhóm giao |
| Dùng quy tắc cộng cho các bước liên tiếp | Các bước liên tiếp cần kết hợp lựa chọn | Dùng quy tắc nhân trong từng nhánh, rồi cộng giữa các nhánh rời nhau |
| Cộng thời gian chạy của hai nhánh để lấy trường hợp xấu nhất | Trường hợp xấu nhất phụ thuộc nhánh được thực thi | Dùng cận lớn nhất giữa chi phí các nhánh khi phù hợp |
| Quên trừ phần giao | Kết quả bị đếm trùng | Áp dụng `|A∪B|=|A|+|B|−|A∩B|` |

## 13. Quy trình áp dụng quy tắc cộng

Khi giải một bài toán đếm, hãy thực hiện:

1. **Xác định không gian kết quả:** liệt kê rõ đối tượng hoặc cấu hình cần đếm.
2. **Chia thành trường hợp:** chọn tiêu chí phân loại có ý nghĩa và dễ đếm.
3. **Kiểm tra tính rời nhau:** chứng minh một kết quả không thuộc đồng thời hai trường hợp.
4. **Kiểm tra tính bao phủ:** bảo đảm mọi kết quả hợp lệ đều thuộc ít nhất một trường hợp.
5. **Đếm từng trường hợp:** dùng quy tắc cộng, quy tắc nhân hoặc phương pháp phù hợp bên trong từng nhóm.
6. **Kết hợp kết quả:** nếu các trường hợp rời nhau, cộng số cách; nếu có giao, xử lý phần giao trước.
7. **Kiểm tra đếm trùng và bỏ sót:** thử các trường hợp nhỏ hoặc liệt kê trực tiếp khi không gian đủ nhỏ.
8. **Diễn giải kết quả:** nêu rõ kết quả là số đối tượng, số lựa chọn hay số cấu hình.

Trước khi kết luận, tự hỏi:

- Mỗi kết quả được tính đúng một lần chưa?
- Có kết quả hợp lệ nào chưa thuộc trường hợp nào không?
- Các nhóm có thật sự đôi một rời nhau không?
- Nếu các nhóm giao nhau, phần giao đã được trừ đúng chưa?
- Bên trong từng trường hợp là lựa chọn thay thế hay các bước liên tiếp?
- Kết quả đang đếm số khả năng hay đang mô tả chi phí thuật toán?

## 14. Ghi nhớ

- Quy tắc cộng: nếu các trường hợp rời nhau, số kết quả của hợp bằng tổng số kết quả từng trường hợp.
- Với hai tập hữu hạn rời nhau, `|A∪B|=|A|+|B|`.
- Với nhiều tập đôi một rời nhau, lực lượng hợp bằng tổng lực lượng các tập.
- Một phân hoạch vừa rời nhau vừa bao phủ toàn bộ không gian kết quả.
- Nếu hai tập giao nhau, dùng `|A∪B|=|A|+|B|−|A∩B|` để tránh đếm trùng.
- Có thể biến các nhóm chồng lấn thành những trường hợp rời nhau bằng cách phân loại theo một tiêu chí duy nhất.
- Quy tắc nhân đếm các bước liên tiếp; quy tắc cộng kết hợp các trường hợp lựa chọn thay thế và rời nhau.
- Luôn kiểm tra tính rời nhau, tính bao phủ và khả năng đếm trùng trước khi cộng các kết quả.
