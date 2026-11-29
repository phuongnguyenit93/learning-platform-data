# Chỉ số, bộ có thứ tự và quy ước đánh số

Trong một tập hợp, ta thường chỉ cần biết phần tử nào có mặt. Trong một dãy, một vector hoặc một bảng dữ liệu, vị trí của phần tử cũng mang thông tin. Muốn nói chính xác “phần tử ở đâu”, ta cần **chỉ số** và một **quy ước đánh số**.

Những quy ước nhỏ như bắt đầu từ 0 hay từ 1, có lấy cận phải hay không, hoặc tọa độ nào đứng trước có thể làm thay đổi toàn bộ ý nghĩa của công thức. Đây cũng là nguồn phổ biến của lỗi truy cập ngoài mảng, bỏ sót phần tử và xử lý thừa một lượt.

Bài học thuộc chương **Ngôn ngữ toán học**, giới thiệu bộ có thứ tự, cách gắn chỉ số cho dữ liệu và cách chuyển nhất quán giữa các quy ước. Mục tiêu là đọc công thức rõ ràng, mô hình hóa cấu trúc rời rạc và dùng miền chỉ số để lập luận về tính đúng đắn của thuật toán.

## 1. Bộ có thứ tự: vị trí là một phần của ý nghĩa

### 1.1. Cặp và bộ n phần tử

Một **cặp có thứ tự** được viết `(a, b)`. Nó có thành phần thứ nhất là a và thành phần thứ hai là b. Hai cặp bằng nhau khi các thành phần tương ứng bằng nhau:

```text
(a, b) = (c, d) ⇔ a = c và b = d
```

Tổng quát, một **bộ n phần tử** hay n-tuple là một cấu trúc có n vị trí với thứ tự xác định. Ví dụ:

```text
(An, B01)
(2, 5, 8)
(tên người dùng, quyền truy cập, trạng thái)
```

Các vị trí có thể chứa những loại dữ liệu khác nhau nếu mô hình cho phép. Một bộ không bắt buộc chỉ gồm số và cũng không bắt buộc các giá trị phải khác nhau.

### 1.2. Khác biệt với tập hợp

| Đặc điểm | Bộ có thứ tự | Tập hợp |
|---|---|---|
| Thứ tự có ảnh hưởng? | Có | Không |
| Các giá trị lặp có thể chiếm nhiều vị trí? | Có | Không ghi số lần lặp |
| Tiêu chí bằng nhau | Cùng số vị trí, cùng giá trị ở từng vị trí | Có cùng các phần tử |

Ví dụ:

```text
(2, 5) ≠ (5, 2)
{2, 5} = {5, 2}

(2, 2, 5) ≠ (2, 5)
{2, 2, 5} = {2, 5}
```

Nếu mô hình một hàng chờ bằng tập hợp, ta sẽ không giữ được ai đứng trước ai. Nếu một mã định danh xuất hiện hai lần trong một dãy sự kiện, hai lần xuất hiện vẫn có thể là hai vị trí khác nhau trong lịch sử.

### 1.3. Thứ tự còn xác định vai trò

Trong quan hệ mượn sách, ta có thể quy ước:

```text
(u, b) nghĩa là độc giả u đang mượn bản sách b
```

Vị trí thứ nhất dành cho độc giả, vị trí thứ hai dành cho bản sách. Đổi thành `(b, u)` không giữ nguyên ý nghĩa theo quy ước này.

Ngay cả khi hai thành phần cùng loại, thứ tự vẫn có thể quan trọng. Với quan hệ theo dõi giữa người dùng, `(An, Bình)` và `(Bình, An)` diễn đạt hai hướng theo dõi khác nhau.

Vì vậy, khi định nghĩa một bộ, nên ghi ý nghĩa của từng vị trí, không chỉ liệt kê tên các giá trị.

## 2. Chỉ số: nhãn cho vị trí, khác với giá trị tại vị trí

### 2.1. Đọc ký hiệu có chỉ số

Một dãy có thể được viết:

```text
a₀, a₁, a₂, ..., a_(n−1)
```

Ký hiệu `a_i` đọc là “a chỉ số i”, chỉ phần tử tại vị trí mang chỉ số i. Nếu dùng cú pháp gần với lập trình, ta có thể viết `a[i]`.

Cần phân biệt:

- i: chỉ số.
- `a_i`: giá trị tại chỉ số i.
- n: số phần tử của dãy.

Ví dụ, với dãy `(8, 8, 3, 5)` đánh số từ 0:

| Chỉ số i | Giá trị a_i | Vị trí theo cách nói thứ nhất, thứ hai... |
|---:|---:|---|
| 0 | 8 | Thứ nhất |
| 1 | 8 | Thứ hai |
| 2 | 3 | Thứ ba |
| 3 | 5 | Thứ tư |

Hai chỉ số khác nhau có thể chứa cùng một giá trị: `a₀ = a₁ = 8`. Từ việc các giá trị bằng nhau không thể suy ra các vị trí là một.

### 2.2. Miền chỉ số phải được khai báo

Với một dãy hữu hạn có n phần tử, đánh số từ 0, ta đặt:

```text
I_n = {i ∈ ℤ | 0 ≤ i < n}
```

Biểu thức `a_i` chỉ được dùng khi `i ∈ I_n`.

Nếu `n = 4`, miền chỉ số là `{0, 1, 2, 3}`. Nếu `n = 0`, miền là tập rỗng: không tồn tại chỉ số phần tử hợp lệ.

Một cách nhìn chính xác về dãy là một hàm từ miền chỉ số đến miền giá trị:

```text
a: I_n → V
```

Trong đó V là tập chứa các giá trị phần tử. Cách nhìn này giải thích vì sao mỗi chỉ số hợp lệ phải xác định đúng một giá trị, trong khi nhiều chỉ số vẫn có thể cho cùng giá trị.

### 2.3. Chỉ số không mặc nhiên là định danh

Mã người dùng 1001 có thể là danh tính của một tài khoản; nó không nhất thiết là vị trí 1001 trong một mảng. Vị trí có thể thay đổi sau khi sắp xếp, còn danh tính tài khoản vẫn giữ nguyên.

Cần phân biệt:

- **Chỉ số vị trí:** xác định chỗ trong một cấu trúc đang được tổ chức theo thứ tự.
- **Định danh:** phân biệt một đối tượng trong mô hình.

Một số cấu trúc dùng nhãn chỉ mục không phải số liên tiếp, chẳng hạn bảng ánh xạ theo mã người dùng. Khi đó phép “sang phần tử tiếp theo bằng cách cộng 1” có thể không có nghĩa. Mọi công thức dựa trên chỉ số số nguyên liên tiếp phải nói rõ giả thiết này.

## 3. Đánh số từ 0 và đánh số từ 1

### 3.1. Hai quy ước đều có thể đúng

Với n phần tử:

| Quy ước | Miền chỉ số | Chỉ số đầu | Chỉ số cuối khi n > 0 |
|---|---|---:|---:|
| Bắt đầu từ 0 | `0 ≤ i < n` | 0 | n − 1 |
| Bắt đầu từ 1 | `1 ≤ j ≤ n` | 1 | n |

Không có quy tắc toán học nói rằng một dãy bắt buộc phải bắt đầu từ 0 hoặc từ 1. Các tài liệu và ngôn ngữ có thể chọn khác nhau. Điều quan trọng là công bố quy ước và dùng nhất quán.

Đánh số từ 0 thường liên hệ trực tiếp với độ lệch tính từ đầu dãy. Đánh số từ 1 thường gần với cách nói “phần tử thứ nhất” và nhiều cách trình bày toán học. Cả hai đều có thể diễn tả cùng dữ liệu.

### 3.2. Chuyển đổi chỉ số

Nếu a đánh số từ 0 còn b biểu diễn cùng dãy nhưng đánh số từ 1, ta có:

```text
j = i + 1
i = j − 1
b_j = a_(j−1)
```

Với dữ liệu `(8, 8, 3, 5)`:

| Chỉ số từ 0 | Chỉ số từ 1 | Giá trị |
|---:|---:|---:|
| 0 | 1 | 8 |
| 1 | 2 | 8 |
| 2 | 3 | 3 |
| 3 | 4 | 5 |

Ta đang đổi nhãn vị trí, không thay giá trị phần tử. Không được cộng 1 vào dữ liệu chỉ vì đã đổi quy ước chỉ số.

### 3.3. Chuyển cả cận, không chỉ đổi một chữ

Ví dụ, tổng của n phần tử có thể viết:

```text
Đánh số từ 0: ∑ từ i = 0 đến n − 1 của a_i
Đánh số từ 1: ∑ từ j = 1 đến n của b_j
```

Đổi quy ước yêu cầu đổi cả cận và cách liên hệ phần tử. Nếu vẫn giữ cận cuối n trong một dãy đánh số từ 0, tổng có thể tham chiếu tới `a_n`, vốn nằm ngoài miền.

Khi dãy rỗng, ta dùng quy ước tổng trên tập chỉ số rỗng bằng 0. Không có phần tử đầu hay phần tử cuối để truy cập trong trường hợp đó.

## 4. Đoạn chỉ số đóng và đoạn nửa mở

### 4.1. Cần biết có lấy điểm cuối hay không

Khi mô tả một phần liên tiếp của dãy, có hai cách phổ biến:

| Cách mô tả | Các chỉ số được lấy | Số chỉ số khi hai cận hợp lệ và l ≤ r |
|---|---|---:|
| Đoạn đóng `[l, r]` | `l ≤ i ≤ r` | r − l + 1 |
| Đoạn nửa mở `[l, r)` | `l ≤ i < r` | r − l |

Ở phần này, ta xét các chỉ số nguyên. Dấu ngoặc biểu thị có hoặc không nhận cận tương ứng; nó không có nghĩa là lấy mọi số thực ở giữa.

Ví dụ:

```text
[2, 5] lấy các chỉ số 2, 3, 4, 5
[2, 5) lấy các chỉ số 2, 3, 4
```

Hai đoạn khác nhau đúng một chỉ số ở cuối, nhưng khác biệt đó có thể dẫn đến truy cập ngoài mảng.

### 4.2. Đoạn nửa mở phù hợp với độ dài

Với dãy có n phần tử đánh số từ 0, toàn bộ miền là `[0, n)`. Nếu một đoạn con là `[l, r)`, điều kiện hợp lệ là:

```text
0 ≤ l ≤ r ≤ n
```

Ta có ngay:

```text
Độ dài = r − l
Đoạn rỗng khi l = r
Nếu không rỗng, chỉ số cuối được lấy là r − 1
```

Cận phải r có thể bằng n vì nó không được lấy làm chỉ số phần tử. Đây là một điểm cần phân biệt với truy cập trực tiếp `a[r]`.

Một lợi ích khác là chia đoạn tại m:

```text
[l, r) = [l, m) và [m, r), với l ≤ m ≤ r
```

Hai phần ghép đủ đoạn ban đầu và không trùng chỉ số nào. Tổng độ dài là `(m − l) + (r − m) = r − l`.

### 4.3. Đoạn đóng vẫn cần cách diễn tả trường hợp rỗng

Đoạn đóng của cả dãy không rỗng thường được viết `[0, n − 1]`. Công thức số phần tử là `r − l + 1` khi `l ≤ r`.

Nếu cần biểu diễn đoạn rỗng, phải dùng thêm một quy ước, chẳng hạn coi cặp cận có l lớn hơn r là không chứa chỉ số nào. Thuật toán phải xử lý quy ước đó nhất quán. Không được áp dụng máy móc công thức `r − l + 1` cho mọi cặp cận rồi coi một độ dài âm là hợp lệ.

Không cần đổi mọi bài toán sang đoạn nửa mở. Cần nhận diện quy ước đang dùng và kiểm tra công thức độ dài, điều kiện dừng, điểm chia theo quy ước đó.

## 5. Chỉ số cục bộ, chỉ số toàn cục và độ lệch

Xét dãy a:

```text
Chỉ số:  0   1   2   3   4   5
Giá trị: 10  20  30  40  50  60
```

Chọn đoạn `[2, 5)`, gồm các giá trị `(30, 40, 50)`. Nếu tạo một dãy con b đánh số lại từ 0:

```text
b₀ = a₂
b₁ = a₃
b₂ = a₄
```

Công thức tổng quát là:

```text
b_k = a_(l+k), với 0 ≤ k < r − l
```

Trong đó:

- k là chỉ số cục bộ trong dãy con.
- `l + k` là chỉ số tương ứng trong dãy gốc.
- l là vị trí bắt đầu, cũng là độ lệch dùng để chuyển chỉ số.

Nếu dùng ngay k để truy cập dãy gốc mà quên cộng l, ta sẽ lấy các phần tử từ đầu a. Ngược lại, nếu đã có chỉ số toàn cục i mà vẫn cộng thêm l, ta sẽ dịch vị trí hai lần.

Một phép cắt dãy có thể tạo bản sao hoặc tạo một cách nhìn vào dữ liệu gốc tùy hệ thống. Điều đó là vấn đề cài đặt. Công thức liên hệ chỉ số cần được nói rõ trước, độc lập với cách lưu dữ liệu.

## 6. Chỉ số nhiều chiều và bộ tọa độ

### 6.1. Mỗi chiều có một miền riêng

Một ma trận m hàng, n cột có thể được đánh số từ 0 bằng:

```text
A_(i,j), với 0 ≤ i < m và 0 ≤ j < n
```

Ta quy ước i là hàng, j là cột. Cặp `(i, j)` là một bộ có thứ tự. Đổi thành `(j, i)` có thể trỏ đến ô khác hoặc ra ngoài miền nếu số hàng và số cột khác nhau.

Ví dụ ma trận hai hàng, ba cột:

| Hàng i / Cột j | 0 | 1 | 2 |
|---|---|---|---|
| 0 | A_(0,0) | A_(0,1) | A_(0,2) |
| 1 | A_(1,0) | A_(1,1) | A_(1,2) |

Ô `(1, 2)` hợp lệ. Ô `(2, 1)` không hợp lệ vì chỉ số hàng 2 nằm ngoài hai hàng 0 và 1.

Trong tài liệu đánh số từ 1, cùng kích thước đó có thể dùng `1 ≤ i ≤ m`, `1 ≤ j ≤ n`. Phải chuyển cả hai tọa độ khi đổi quy ước.

### 6.2. Tọa độ hình học và chỉ số hàng/cột cần quy ước riêng

Trong một hệ tọa độ phẳng, ta thường viết `(x, y)`. Trong một bảng, có thể viết `(hàng, cột)`. Hai cách nói không tự động đồng nhất:

- Tọa độ ngang có thể ứng với cột.
- Tọa độ dọc có thể ứng với hàng.
- Hướng tăng của tọa độ dọc có thể khác giữa hệ hình học và hình ảnh.

Không nên chỉ nhìn cặp số rồi mặc nhiên biết thành phần nào là hàng hoặc cột. Giao diện và công thức chuyển đổi cần công bố quy ước.

### 6.3. Làm phẳng ma trận thành một dãy

Giả sử `m > 0`, `n > 0`, đánh số từ 0 và lưu lần lượt hết hàng này đến hàng tiếp theo. Chỉ số một chiều tương ứng với ô `(i, j)` là:

```text
k = in + j
```

Trong đó in nghĩa là tích `i × n`. Mỗi hàng trước đó chiếm n vị trí, rồi ta dịch thêm j vị trí trong hàng hiện tại.

Với m bằng 2 và n bằng 3:

| Ô (i, j) | Chỉ số k |
|---|---:|
| (0, 0) | 0 |
| (0, 1) | 1 |
| (0, 2) | 2 |
| (1, 0) | 3 |
| (1, 1) | 4 |
| (1, 2) | 5 |

Miền chỉ số một chiều là `0 ≤ k < mn`. Theo chiều ngược lại:

```text
i = floor(k / n)
j = k mod n
```

floor lấy phần nguyên dưới; `k mod n` là số dư không âm của phép chia k cho n trong miền đang xét. Điều kiện n dương cần thiết cho cả phép chia và số dư.

Đây là quy ước lưu theo hàng. Nếu lưu lần lượt theo cột, công thức sẽ khác. Công thức vị trí không thể tách khỏi thứ tự lưu đã chọn. Khi cài đặt bằng số nguyên hữu hạn, còn cần bảo đảm các tích và tổng dùng tính chỉ số không vượt miền biểu diễn.

## 7. Chỉ số trong tổng và trong phép lặp

### 7.1. Chỉ số chạy chỉ có phạm vi cục bộ

Trong tổng:

```text
S = ∑ từ i = 0 đến n − 1 của a_i
```

i là chỉ số chạy, lần lượt nhận các giá trị trong miền được ghi ở cận. Có thể đổi tên nhất quán thành j mà không đổi tổng:

```text
S = ∑ từ j = 0 đến n − 1 của a_j
```

Không được chỉ đổi tên ở cận rồi giữ ký hiệu cũ trong số hạng. Việc đổi tên phải giữ đúng liên hệ giữa vị trí và giá trị.

Cũng cần phân biệt:

```text
a_i + 1: lấy giá trị tại i rồi cộng 1
a_(i+1): lấy giá trị ở chỉ số kế tiếp
```

Hai biểu thức thường khác nhau. Biểu thức thứ hai còn yêu cầu `i + 1` là chỉ số hợp lệ; nếu i là chỉ số cuối, nó không được phép truy cập.

### 7.2. Biến điều khiển có thể đạt một giá trị không phải chỉ số phần tử

Xét vòng lặp mã giả:

```text
i = 0
while i < n:
    process(a[i])
    i = i + 1
```

Trong thân vòng lặp, điều kiện bảo đảm `i < n`; cùng với việc bắt đầu từ 0 và tăng từng đơn vị, i là chỉ số hợp lệ. Khi vòng lặp kết thúc, i có thể bằng n.

Giá trị n hợp lệ với vai trò **vị trí kết thúc** hoặc **số phần tử đã xử lý**, nhưng không hợp lệ để truy cập `a[n]`.

Với n bằng 0, vòng lặp không thực hiện lượt nào. Đây là hành vi phù hợp với dãy rỗng: không có phần tử để xử lý.

### 7.3. Dùng đoạn đã xử lý làm bất biến

Có thể mô tả ý nghĩa trạng thái ở đầu mỗi lượt:

```text
0 ≤ i ≤ n
Các phần tử trong [0, i) đã được xử lý.
Các phần tử trong [i, n) chưa được xử lý.
```

Khi i bằng 0, phần đã xử lý rỗng. Sau một lượt, xử lý phần tử i rồi tăng i làm phần đã xử lý dài thêm một. Khi i bằng n, toàn bộ `[0, n)` đã được xử lý.

Quy ước chỉ số và đoạn nửa mở giúp phát biểu bất biến gọn, bao gồm cả khởi đầu và kết thúc. Đó là một liên hệ trực tiếp giữa ký hiệu chỉ số và chứng minh thuật toán.

## 8. Giá trị biên, điểm chèn và giá trị báo không tìm thấy

### 8.1. Điểm chèn không giống chỉ số phần tử

Một dãy n phần tử có n vị trí phần tử nhưng có `n + 1` ranh giới để chèn: trước phần tử đầu, giữa các phần tử và sau phần tử cuối.

Nếu gắn ranh giới theo số phần tử đứng trước nó, miền điểm chèn là:

```text
0 ≤ p ≤ n
```

Chỉ số phần tử lại có miền `0 ≤ i < n`. Với n bằng 0, không có phần tử nhưng vẫn có điểm chèn 0.

Vì vậy, một hàm trả về n có thể hoàn toàn đúng nếu kết quả là điểm chèn cuối dãy, nhưng không thể dùng trực tiếp n để đọc một phần tử.

### 8.2. Kết quả tìm kiếm cần hợp đồng rõ ràng

Một hàm tìm kiếm có thể chọn:

- Trả chỉ số trong `[0, n)` khi tìm thấy, trả một giá trị riêng như −1 khi không tìm thấy.
- Trả một kết quả tùy chọn: có chỉ số hoặc không có kết quả.
- Trả n làm dấu hiệu không tìm thấy, với quy ước cụ thể.

Không có quy ước nào tự động đúng cho mọi giao diện. Người dùng hàm phải kiểm tra kết quả theo hợp đồng trước khi truy cập dãy.

Nếu trả −1, không thể mặc nhiên hiểu đó là “phần tử cuối”. Một số hệ thống có quy tắc riêng cho chỉ số âm, nhưng mô hình chỉ số từ 0 trong bài không bao gồm quy tắc đó.

### 8.3. Lỗi lệch một đơn vị thường xuất phát từ nhầm vai trò

| Nhầm lẫn | Hệ quả |
|---|---|
| Dùng n làm chỉ số cuối của dãy đánh số từ 0 | Truy cập ngoài miền |
| Dùng `i ≤ n` để duyệt `[0, n)` | Xử lý thừa một lượt |
| Tính số phần tử của `[l, r]` bằng r − l | Đếm thiếu một |
| Tính số phần tử của `[l, r)` bằng r − l + 1 | Đếm thừa một |
| Quên đổi cận khi chuyển từ 1 sang 0 | Bỏ sót đầu hoặc vượt cuối |
| Dùng điểm chèn làm chỉ số đọc | Có thể truy cập vị trí n |
| Nhầm tọa độ hàng và cột | Đọc sai ô hoặc ra ngoài ma trận |

Để tự kiểm tra, nên thử dãy rỗng, một phần tử, đoạn rỗng, đoạn bắt đầu ở 0 và đoạn kết thúc đúng tại n. Những trường hợp này thường làm lộ lỗi quy ước rõ hơn một ví dụ ở giữa dãy dài.

## 9. Cách công bố quy ước trong một đặc tả

Một đặc tả ngắn nhưng đủ rõ có thể viết:

```text
a là dãy độ dài n, với n là số nguyên không âm.
Các phần tử được đánh chỉ số từ 0 đến n − 1 khi n > 0.
Mọi đoạn con dùng quy ước [l, r), với 0 ≤ l ≤ r ≤ n.
Độ dài đoạn con là r − l.
Chỉ số k trong đoạn con tương ứng với chỉ số l + k của a.
```

Với một bảng hai chiều, bổ sung:

```text
A có m hàng, n cột.
Tọa độ (i, j) lần lượt là (hàng, cột).
Chỉ số mỗi chiều bắt đầu từ 0.
```

Với hàm trả về vị trí, cần thêm miền kết quả và trường hợp không tìm thấy. Với việc đổi biểu diễn, cần thêm công thức chuyển đổi. Ghi những điều này một lần giúp tránh phải suy đoán ở từng công thức hoặc dòng mã.

Dấu ngoặc cũng phụ thuộc ngữ cảnh. `(a, b)` có thể là một cặp có thứ tự, còn `(a, b)` trong mô tả khoảng số thực có thể là khoảng mở. Loại đối tượng và phần định nghĩa xung quanh quyết định cách đọc; ký hiệu giống nhau không bảo đảm cùng nghĩa.

## 10. Bài tập tự kiểm tra

### Bài 1: Bộ và tập

Các khẳng định sau đúng hay sai? Giải thích theo vai trò của thứ tự và phần tử lặp.

```text
A. (1, 2) = (2, 1)
B. {1, 2} = {2, 1}
C. (1, 1, 2) = (1, 2)
D. {1, 1, 2} = {1, 2}
```

### Bài 2: Chuyển chỉ số

Dãy `(7, 4, 9, 4)` được đánh số từ 0 là a và đánh số từ 1 là b. Giá trị `a₂` bằng bao nhiêu? Nó tương ứng với `b_j` nào? Giá trị 4 xuất hiện ở những chỉ số nào theo từng quy ước?

### Bài 3: Đếm đoạn

Một dãy có n bằng 8. Xét đoạn `[2, 6)`:

1. Có những chỉ số nào và độ dài bao nhiêu?
2. Nếu đánh lại dãy con từ 0, phần tử cục bộ k bằng 2 tương ứng với chỉ số nào của dãy gốc?
3. Đoạn `[6, 6)` có hợp lệ không và chứa bao nhiêu phần tử?

### Bài 4: Chỉ số hai chiều

Ma trận có 3 hàng, 4 cột, đánh số từ 0 và làm phẳng theo hàng. Tính chỉ số một chiều của ô `(2, 1)`. Từ chỉ số một chiều 7, tìm lại hàng và cột.

### Bài 5: Tìm lỗi vòng lặp

Với dãy a có n phần tử, mã giả sau sai ở đâu?

```text
i = 0
while i <= n:
    process(a[i])
    i = i + 1
```

Xét riêng cả n bằng 0 và n bằng 1. Viết lại điều kiện đúng cho quy ước đánh số từ 0.

### Bài 6: Phần tử hay điểm chèn?

Một dãy có 5 phần tử, đánh số từ 0. Giá trị 5 có hợp lệ làm chỉ số đọc phần tử không? Nó có thể hợp lệ làm điểm chèn không? Nêu hai miền tương ứng.

## 11. Gợi ý lời giải

**Bài 1.** A sai vì hai vị trí bị đổi. B đúng vì tập không ghi thứ tự. C sai vì số vị trí khác nhau. D đúng vì tập không ghi số lần một giá trị được lặp khi liệt kê.

**Bài 2.** `a₂ = 9`, tương ứng `b₃`. Giá trị 4 xuất hiện tại các chỉ số 1 và 3 theo quy ước từ 0, tương ứng 2 và 4 theo quy ước từ 1. Hai lần xuất hiện có cùng giá trị nhưng khác vị trí.

**Bài 3.** Đoạn lấy các chỉ số 2, 3, 4, 5, có độ dài 4. Chỉ số cục bộ k bằng 2 tương ứng `2 + 2 = 4` trong dãy gốc. Đoạn `[6, 6)` hợp lệ vì `0 ≤ 6 ≤ 6 ≤ 8`, nhưng rỗng và có độ dài 0.

**Bài 4.** Ô `(2, 1)` cho `k = 2 × 4 + 1 = 9`. Với k bằng 7, hàng là `floor(7/4) = 1`, cột là số dư `7 mod 4 = 3`, nên ô tương ứng là `(1, 3)`.

**Bài 5.** Vòng lặp cho phép i bằng n rồi truy cập `a[n]`, ngoài miền. Với n bằng 0, ngay lượt đầu đã truy cập `a[0]` của dãy rỗng. Với n bằng 1, lượt i bằng 0 hợp lệ nhưng lượt i bằng 1 không hợp lệ. Điều kiện đúng là `i < n`.

**Bài 6.** Miền chỉ số đọc là `{0, 1, 2, 3, 4}`, nên 5 không hợp lệ để đọc. Miền điểm chèn theo quy ước số phần tử đứng trước là `{0, 1, 2, 3, 4, 5}`, nên 5 hợp lệ để chèn sau phần tử cuối.

Chỉ số cung cấp ngôn ngữ để nói về vị trí, còn bộ có thứ tự giữ ý nghĩa của từng vị trí. Khi miền chỉ số, điểm bắt đầu và cách lấy cận được công bố rõ, ta có thể chuyển đổi biểu diễn, đếm phần tử và lập luận về vòng lặp bằng những điều kiện chính xác thay vì dựa vào cảm giác “đầu” và “cuối”.
