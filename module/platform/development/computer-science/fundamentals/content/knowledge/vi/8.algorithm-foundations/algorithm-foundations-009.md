# Sắp xếp, thứ tự so sánh và ý nghĩa của tính ổn định

Khi một nền tảng học tập hiển thị danh sách bài làm theo **điểm từ cao xuống thấp**, có hai câu hỏi tưởng đơn giản nhưng khác nhau: “Bài nào phải đứng trước bài nào?” và “Nếu hai bài có cùng điểm, thứ tự cũ của chúng có cần được giữ không?”. Câu thứ nhất liên quan đến **quan hệ thứ tự và quy tắc so sánh**; câu thứ hai liên quan đến **tính ổn định của thuật toán sắp xếp**.

Một chương trình có thể sắp xếp “đúng theo điểm” nhưng vẫn gây trải nghiệm khó hiểu nếu liên tục đổi vị trí các bản ghi bằng điểm. Tệ hơn, một hàm so sánh có quy tắc mâu thuẫn có thể khiến kết quả không dự đoán được hoặc phá vỡ giả định của thư viện sắp xếp. Hiểu sắp xếp từ góc độ **đặc tả, toán học và thuật toán** giúp tránh những lỗi đó.

Bài thuộc chương **Nền tảng thuật toán** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối tư duy tính toán, biểu diễn dữ liệu, logic và độ phức tạp với các tình huống thực tế: xếp hạng học viên, sắp xếp log, truy vấn cơ sở dữ liệu, xử lý dữ liệu lớn và tối ưu bộ nhớ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **khóa sắp xếp**, **quy tắc so sánh**, **thứ tự tăng/giảm** và **thứ tự từ điển**.
2. Giải thích các tính chất cần có của quan hệ thứ tự và hậu quả khi hàm so sánh không nhất quán.
3. Định nghĩa chính xác **sắp xếp ổn định (stable sort)** và chỉ ra điều được giữ lại khi hai phần tử có khóa bằng nhau.
4. Mô phỏng các thuật toán tiêu biểu như insertion sort và merge sort, hiểu vì sao một số thuật toán có thể ổn định hoặc không ổn định.
5. So sánh thời gian, bộ nhớ và các đánh đổi giữa insertion sort, merge sort, quicksort, heapsort và các cách sắp xếp khác.
6. Thực hiện sắp xếp nhiều tiêu chí trong Python, dùng khóa ghép hoặc nhiều lượt sắp xếp ổn định.
7. Nêu cách xác định thứ tự **tất định** khi đọc từ cơ sở dữ liệu và nhận diện giới hạn của câu lệnh ORDER BY.
8. Kiểm thử ba thuộc tính cơ bản: **không mất bản ghi**, **đúng thứ tự**, và **giữ thứ tự phần tử bằng khóa nếu yêu cầu ổn định**.

## 2. Sắp xếp là bài toán gì?

**Sắp xếp (sorting)** là biến một dãy phần tử thành dãy có thứ tự theo một quy tắc đã xác định.

Giả sử dữ liệu đầu vào là:

\[
A=[a_0,a_1,\ldots,a_{n-1}].
\]

Ta tìm một hoán vị:

\[
B=[a_{\pi(0)},a_{\pi(1)},\ldots,a_{\pi(n-1)}]
\]

sao cho:

1. **Không mất hoặc thêm phần tử:** B chứa đúng các phần tử của A, tính cả số lần xuất hiện.
2. **Có thứ tự:** Với mọi cặp vị trí liên tiếp, phần tử phía trước không đứng sau phần tử phía sau theo quy tắc đã chọn.

Nếu sắp xếp **tăng dần** theo khóa số \(k\), điều kiện là:

\[
k(B_i)\le k(B_{i+1})\quad\text{với mọi }0\le i<n-1.
\]

Nếu sắp xếp **giảm dần**, thay bằng dấu \(\ge\).

Đối với bản ghi có nhiều trường, phải trả lời thêm: so sánh toàn bộ bản ghi, hay chỉ một số trường? Nếu hai bản ghi có giá trị bằng nhau ở các trường so sánh, hệ thống làm gì?

### 2.1. Phân biệt bản ghi và khóa sắp xếp

Xét danh sách bài làm được nhận theo thứ tự ban đầu:

| Vị trí gốc | ID bài làm | Điểm | Thời điểm nộp |
| ---: | --- | ---: | --- |
| 0 | A | 8 | 09:01 |
| 1 | B | 9 | 09:02 |
| 2 | C | 8 | 09:03 |
| 3 | D | 8 | 09:04 |
| 4 | E | 9 | 09:05 |

Nếu **chỉ sắp xếp theo điểm giảm dần**, các bài B và E có cùng khóa 9, còn A, C, D có cùng khóa 8. ID bài làm khác nhau nhưng **khóa bằng nhau**. Sắp xếp không nhất thiết phân biệt chúng nếu không có tiêu chí phụ.

Một kết quả sắp xếp theo điểm giảm dần là:

~~~text
B(9), E(9), A(8), C(8), D(8)
~~~

Một kết quả khác cũng đúng **theo điều kiện điểm giảm dần** là:

~~~text
E(9), B(9), D(8), A(8), C(8)
~~~

Hai dãy cùng thỏa điều kiện về điểm, nhưng chỉ dãy đầu giữ nguyên thứ tự tương đối của các bài **bằng điểm** so với đầu vào.

## 3. Quan hệ thứ tự và quy tắc so sánh

Một thuật toán sắp xếp phải có cách quyết định phần tử nào **đứng trước**, **đứng sau** hoặc **được coi ngang nhau đối với tiêu chí sắp xếp**.

### 3.1. Khóa (key) và bộ so sánh (comparator)

Có hai cách mô tả thường gặp:

- **Hàm khóa:** \(k(x)\) trích từ bản ghi x một giá trị có thể so sánh, ví dụ **điểm**, **thời điểm**, hoặc bộ **(điểm, mã)**.
- **Hàm so sánh:** \(\operatorname{cmp}(a,b)\) đưa ra kết luận a đứng trước, ngang thứ tự, hay sau b; các thư viện thường biểu diễn bằng giá trị âm, 0 hoặc dương.

Ví dụ trong Python:

~~~python
bai_lam = [
    {"id": "A", "diem": 8},
    {"id": "B", "diem": 9},
    {"id": "C", "diem": 8},
]

ket_qua = sorted(bai_lam, key=lambda x: x["diem"], reverse=True)
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

Ở đây **key** trả về số điểm. Hai bài A và C được xem là **bằng khóa**, dù là hai đối tượng khác nhau.

### 3.2. Những tính chất làm thứ tự nhất quán

Đối với quan hệ “đứng trước hoặc bằng” ký hiệu \(\preceq\), một **thứ tự toàn phần (total order)** trên các giá trị đòi hỏi:

- **Phản xạ:** \(a\preceq a\).
- **Phản đối xứng:** nếu \(a\preceq b\) và \(b\preceq a\), thì \(a=b\) trong tập đang xét.
- **Bắc cầu:** nếu \(a\preceq b\) và \(b\preceq c\), thì \(a\preceq c\).
- **So sánh được mọi cặp:** với a, b bất kỳ, có \(a\preceq b\) hoặc \(b\preceq a\).

Trong thực tế, **hai bản ghi khác nhau** có thể cùng khóa. Khi sắp xếp theo khóa, ta thường có một **thứ tự toàn phần trên các giá trị khóa**, nhưng trên các bản ghi có thể chỉ là **thứ tự tiền toàn phần (total preorder)**: hai bản ghi khác nhau được xem là ngang thứ tự do cùng khóa.

Một cách phổ biến khác trong API sắp xếp là dùng quan hệ **“đứng trước nghiêm ngặt”** ký hiệu \(a\prec b\). Nhiều thư viện yêu cầu tính chất tương tự **strict weak ordering**, gồm:

1. Không phần tử nào đứng trước chính nó.
2. Nếu a trước b thì b không trước a.
3. Quan hệ “trước” có tính bắc cầu.
4. Quan hệ “ngang thứ tự” do **không cái nào trước cái nào** cũng phải nhất quán, có tính bắc cầu.

Chi tiết hợp đồng của comparator phụ thuộc vào ngôn ngữ và thư viện. Điểm chung: **quy tắc so sánh không được tự mâu thuẫn**.

### 3.3. Một comparator sai như thế nào?

Xét quy tắc không hợp lệ:

~~~text
A đứng trước B
B đứng trước C
C đứng trước A
~~~

Ba phát biểu tạo một **chu trình**. Không có thứ tự tuyến tính nào đồng thời thỏa cả ba. Nếu cung cấp kiểu comparator đó cho thuật toán, kết quả có thể phụ thuộc cách thuật toán gọi comparator, hoặc vi phạm hợp đồng mà thư viện yêu cầu.

Một lỗi khác là dùng so sánh **a ≤ b** để trả lời câu hỏi “a có đứng trước b một cách nghiêm ngặt không?”. Khi a = b, cả \(a\le b\) và \(b\le a\) đều đúng, trái với yêu cầu của quan hệ “đứng trước nghiêm ngặt”. Nhiều API dùng **a < b** thay vì **a ≤ b**.

### 3.4. Phân biệt “bằng nhau” trong ba nghĩa

| Câu hỏi | Ví dụ A và C cùng điểm 8 | Kết luận |
| --- | --- | --- |
| Hai bản ghi là cùng một đối tượng? | ID A khác ID C | Không |
| Hai bản ghi có cùng khóa so sánh? | 8 = 8 | Có |
| Hai bản ghi bằng nhau ở tất cả trường? | ID khác nhau | Không |

**Tính ổn định** của sắp xếp liên quan đến hàng thứ hai: **bằng nhau theo quy tắc sắp xếp**, không yêu cầu hai đối tượng hoặc toàn bộ nội dung hoàn toàn giống nhau.

## 4. Tính ổn định của sắp xếp

### 4.1. Định nghĩa hình thức

Một thuật toán sắp xếp là **ổn định (stable)** nếu với mọi hai phần tử \(a_i\), \(a_j\) trong đầu vào:

\[
i<j\quad\text{và}\quad k(a_i)=k(a_j)
\]

thì trong đầu ra, \(a_i\) **vẫn đứng trước** \(a_j\).

Nói cách khác, **sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa ngang nhau**.

Quay lại dữ liệu điểm:

~~~text
Đầu vào:           A(8), B(9), C(8), D(8), E(9)
Sắp xếp ổn định:   B(9), E(9), A(8), C(8), D(8)
Sắp xếp có thể
không ổn định:     E(9), B(9), D(8), A(8), C(8)
~~~

Kết quả thứ hai chỉ mang tính **minh họa một thứ tự hợp lệ nhưng không giữ ổn định**, không phải khẳng định thuật toán không ổn định nào cũng xuất đúng thứ tự đó.

### 4.2. Tính ổn định bảo vệ điều gì?

Ổn định đặc biệt có ích khi:

- **Thứ tự cũ mang ý nghĩa:** Các bài cùng điểm nên giữ thứ tự nộp trước/sau.
- **Đã sắp xếp theo tiêu chí phụ:** Một lượt sắp xếp ổn định theo tiêu chí chính có thể giữ thứ tự tiêu chí phụ.
- **Bảng giao diện:** Người dùng đổi bộ lọc hoặc khóa chính nhưng không muốn các hàng ngang hạng bị đảo tùy tiện.
- **Xử lý log:** Khi các bản ghi có cùng khóa thời gian đã được đặt theo thứ tự đọc vào, sắp xếp ổn định giữ thứ tự đó trong cùng nhóm khóa.

Tuy nhiên, **ổn định không tự xác định một thứ tự duy nhất** nếu đầu vào có thứ tự bất định. Nếu dữ liệu được đọc từ cơ sở dữ liệu mà không có ORDER BY, thứ tự ban đầu **không được đảm bảo**. Một thuật toán ổn định chỉ bảo toàn một thứ tự đầu vào đang có, chứ không tạo ra thứ tự nghiệp vụ đúng từ dữ liệu thiếu tiêu chí.

### 4.3. Ổn định khác tính tất định

- **Ổn định:** Bảo toàn thứ tự tương đối của phần tử có khóa bằng nhau **so với đầu vào**.
- **Tất định (deterministic):** Cùng dữ liệu, cấu hình và điều kiện đã xác định thì nhận cùng kết quả.
- **Thứ tự tổng có quy tắc phá hòa (tie-breaker):** So sánh thêm khóa phụ như ID duy nhất để xác định thứ tự giữa các bản ghi ngang khóa chính.

Một thuật toán không ổn định vẫn có thể cho kết quả tất định trên cùng một đầu vào. Ngược lại, một thuật toán ổn định có thể cho kết quả khác khi **thứ tự đầu vào khác**.

## 5. Thứ tự tăng, giảm, từ điển và đa khóa

### 5.1. Tăng dần và giảm dần

Với khóa số, hai cách quen thuộc:

- **Tăng dần:** 1, 2, 3, 4.
- **Giảm dần:** 4, 3, 2, 1.

Với văn bản, cần xác định **cách so sánh chuỗi**: theo byte, Unicode code point, quy tắc phân biệt hoa/thường hay đối chiếu ngôn ngữ (*collation*). “Sắp xếp theo bảng chữ cái” chưa phải đặc tả đầy đủ cho mọi hệ thống đa ngôn ngữ.

Với ngày giờ, cần xác định định dạng và múi giờ. So sánh chuỗi ngày tùy tiện có thể sai nếu định dạng không chuẩn hóa hoặc dữ liệu chứa múi giờ khác nhau.

### 5.2. Thứ tự từ điển (lexicographic order)

Với khóa dạng bộ:

\[
k(x)=(k_1(x),k_2(x),\ldots,k_m(x)),
\]

ta so sánh **thành phần đầu tiên khác nhau**. Thành phần đầu có mức ưu tiên cao nhất.

Ví dụ khóa **(điểm giảm dần, thời gian nộp tăng dần)**:

- Điểm 9 đứng trước điểm 8.
- Nếu cùng điểm, thời gian 09:02 đứng trước 09:05.

Trong Python, tuple được so sánh theo thứ tự từ điển, nên có thể dùng **(-điểm, thời gian)** nếu điểm là số và muốn điểm giảm dần:

~~~python
bai_lam = [
    {"id": "A", "diem": 8, "gio": "09:01"},
    {"id": "B", "diem": 9, "gio": "09:02"},
    {"id": "C", "diem": 8, "gio": "09:03"},
    {"id": "D", "diem": 8, "gio": "09:04"},
    {"id": "E", "diem": 9, "gio": "09:05"},
]

ket_qua = sorted(
    bai_lam,
    key=lambda x: (-x["diem"], x["gio"]),
)
print([x["id"] for x in ket_qua])
# ['B', 'E', 'A', 'C', 'D']
~~~

Chuỗi giờ dạng **HH:MM** trong ví dụ có cùng ngày và được đệm số 0, nên thứ tự từ điển phù hợp. Trong hệ thống thực, nên lưu thời điểm bằng kiểu thời gian có múi giờ và quy tắc xử lý rõ ràng, thay vì mặc định chuỗi biểu diễn là đủ để so sánh.

### 5.3. Tie-breaker và khóa duy nhất

Giả sử hai bài có cùng điểm **và** cùng thời điểm nộp. Nếu cần thứ tự không thay đổi giữa các lần truy vấn, có thể thêm **ID duy nhất** vào cuối khóa:

~~~python
key=lambda x: (-x["diem"], x["gio"], x["id"])
~~~

Khi đó mọi cặp ID khác nhau có thể được phân biệt bởi khóa cuối, miễn ID thực sự duy nhất và có quy tắc so sánh hợp lệ. Tính ổn định ít còn tác động lên thứ tự vì gần như không có hai bản ghi cùng khóa tổng hợp.

**Đánh đổi:** Thêm ID làm tiêu chí phụ có thể khác kỳ vọng “các bản ghi ngang điểm phải giữ thứ tự đầu vào”. Phải chọn dựa trên đặc tả, không thêm khóa phụ vô cớ.

## 6. Sắp xếp nhiều lượt và vì sao phải ổn định

Giả sử bảng đăng ký được yêu cầu sắp theo:

1. **Lớp** tăng dần — tiêu chí **chính**.
2. **Điểm** giảm dần — tiêu chí **phụ**.
3. **Thứ tự nộp ban đầu** — chỉ dùng khi cùng lớp và cùng điểm.

Có hai cách triển khai:

**Cách 1 — Khóa ghép:** Sắp một lượt theo **(lớp, -điểm)** bằng thuật toán ổn định để giữ thứ tự gốc khi cả hai trường ngang nhau.

**Cách 2 — Nhiều lượt ổn định:** Sắp theo tiêu chí **phụ trước**, rồi sắp ổn định theo tiêu chí **chính**. Lượt sau phải ổn định để giữ kết quả của lượt trước trong mỗi nhóm khóa chính.

~~~python
records = [
    {"id": "A", "lop": "B", "diem": 8},
    {"id": "B", "lop": "A", "diem": 9},
    {"id": "C", "lop": "B", "diem": 8},
    {"id": "D", "lop": "A", "diem": 8},
    {"id": "E", "lop": "B", "diem": 9},
]

# Tiêu chí PHỤ trước: điểm giảm dần.
records = sorted(records, key=lambda x: x["diem"], reverse=True)

# Tiêu chí CHÍNH sau: lớp tăng dần.
# sorted của Python ổn định, nên giữ thứ tự điểm bên trong mỗi lớp.
records = sorted(records, key=lambda x: x["lop"])

print([x["id"] for x in records])
# ['B', 'D', 'E', 'A', 'C']
~~~

Kết quả:

- Lớp **A**: B(9), D(8).
- Lớp **B**: E(9), A(8), C(8).
- Hai bài A và C cùng lớp B, cùng điểm 8 vẫn giữ thứ tự gốc A trước C.

Nếu **lượt sắp xếp theo lớp không ổn định**, nó có thể đảo thứ tự các bài trong cùng lớp, làm mất ưu tiên điểm của lượt trước.

**Quy tắc ghi nhớ:** Khi muốn sắp xếp ổn định theo nhiều khóa bằng nhiều lượt, **sắp từ khóa ít ưu tiên nhất đến khóa ưu tiên nhất**.

## 7. Thuật toán sắp xếp ổn định và không ổn định

Tính ổn định là **thuộc tính của cách triển khai**, không phải chỉ của tên gọi thuật toán. Một thuật toán vốn thường không ổn định đôi khi có thể được sửa để ổn định, nhưng phải trả thêm chi phí hoặc thay đổi cấu trúc.

| Thuật toán (triển khai thông dụng) | Thời gian tốt nhất | Trung bình | Xấu nhất | Bộ nhớ phụ điển hình | Ổn định? |
| --- | --- | --- | --- | --- | --- |
| **Insertion sort** | O(n) | O(n²) | O(n²) | O(1) | Có |
| **Bubble sort** có dừng sớm | O(n) | O(n²) | O(n²) | O(1) | Có, nếu chỉ đổi chỗ khi thực sự ngược thứ tự |
| **Selection sort** đổi trực tiếp hai vị trí | O(n²) | O(n²) | O(n²) | O(1) | Thường không |
| **Merge sort trên mảng** | O(n log n) | O(n log n) | O(n log n) | O(n) | Có nếu xử lý bằng khóa theo quy tắc giữ phần tử trái khi hòa |
| **Quicksort tại chỗ thông dụng** | O(n log n) | O(n log n) kỳ vọng với phân hoạch thích hợp | O(n²) | O(log n) trung bình cho đệ quy; O(n) xấu nhất | Thường không |
| **Heapsort trên mảng** | O(n log n) | O(n log n) | O(n log n) | O(1) | Thường không |
| **Timsort** | O(n) | O(n log n) | O(n log n) | Có thể tới O(n) | Có |

**Lưu ý về bảng:**

- “O(1) bộ nhớ phụ” không tính mảng đầu vào; “O(n) bộ nhớ phụ” thường tính bộ đệm hoặc bản sao trung gian.
- Với quicksort, độ phức tạp phụ thuộc cách chọn pivot và phân hoạch; một lựa chọn pivot kém có thể gây O(n²). Mức O(log n) của ngăn xếp lời gọi là mô tả trường hợp điển hình của phân hoạch tương đối cân bằng.
- Timsort là thuật toán ổn định được dùng bởi **sorted** và **list.sort** trong Python; tận dụng những đoạn dữ liệu đã có thứ tự.
- Không nên chọn thuật toán chỉ dựa trên Big-O. Dữ liệu đầu vào, giới hạn RAM, tính ổn định, truy cập bộ nhớ, môi trường chạy và khả năng bảo trì cũng quan trọng.

### 7.1. Ba câu hỏi trước khi chọn thuật toán

1. **Dữ liệu có bao nhiêu phần tử và được sắp xếp sẵn phần nào?**
2. **Các phần tử bằng khóa có cần giữ nguyên thứ tự không?**
3. **Bộ nhớ, độ trễ và cách dữ liệu được lưu/truy cập có giới hạn gì?**

Với danh sách nhỏ hoặc gần có thứ tự, insertion sort có thể đơn giản và hiệu quả. Với tập lớn trên bộ nhớ RAM, thuật toán O(n log n) thường phù hợp hơn. Khi dữ liệu không nằm trọn trong bộ nhớ, cần chiến lược **sắp xếp ngoài (external sorting)**.

## 8. Insertion sort: vì sao ổn định?

**Insertion sort** duyệt từ trái sang phải và chèn từng phần tử vào vị trí đúng trong **đoạn đầu đã sắp xếp**.

Để sắp xếp tăng dần, khi xét phần tử mới x, thuật toán dịch sang phải những phần tử có khóa **lớn hơn** x. Quan trọng: **không dịch những phần tử có khóa bằng x**; vì vậy phần tử mới được đặt **sau** các phần tử bằng khóa đã xuất hiện trước nó.

### 8.1. Mô phỏng bằng bản ghi có ID

Đầu vào theo thứ tự:

~~~text
A(3), B(1), C(3), D(2)
~~~

Các bước:

| Bước | Phần tử cần chèn | Đoạn đã sắp xếp sau bước |
| ---: | --- | --- |
| Khởi tạo | A(3) | A(3) |
| 1 | B(1) | B(1), A(3) |
| 2 | C(3) | B(1), A(3), C(3) |
| 3 | D(2) | B(1), D(2), A(3), C(3) |

Hai bản ghi A và C cùng khóa 3 vẫn giữ thứ tự **A trước C**.

### 8.2. Mã Python

~~~python
def insertion_sort_stable(items):
    """Sắp tăng theo trường 'diem', giữ thứ tự của các khóa bằng nhau."""
    a = items[:]  # Tạo bản sao để không sửa danh sách đầu vào.

    for i in range(1, len(a)):
        x = a[i]
        j = i - 1

        # Chỉ dịch phần tử LỚN HƠN x, không dịch nếu bằng khóa.
        while j >= 0 and a[j]["diem"] > x["diem"]:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = x

    return a


mau = [
    {"id": "A", "diem": 3},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 3},
    {"id": "D", "diem": 2},
]
print([x["id"] for x in insertion_sort_stable(mau)])
# ['B', 'D', 'A', 'C']
~~~

Điểm cốt lõi nằm ở điều kiện **>**, không phải **>=**. Nếu thay bằng **>=**, phần tử đến sau có thể vượt lên trước phần tử bằng khóa, làm mất tính ổn định.

### 8.3. Bất biến vòng lặp và tính đúng

Trước mỗi vòng lặp i, đoạn **a[0:i]** đã được sắp xếp và giữ thứ tự tương đối của các phần tử bằng khóa đã xử lý. Vòng lặp dịch các phần tử có khóa lớn hơn x, rồi đặt x ngay sau các phần tử có khóa không lớn hơn nó. Vì thế:

- Đoạn a[0:i+1] có thứ tự.
- Không có phần tử nào bị mất hoặc sinh thêm.
- Những phần tử có khóa bằng nhau giữ thứ tự xuất hiện.

Khi i chạy đến n, cả danh sách có thứ tự và ổn định.

### 8.4. Độ phức tạp

- Nếu danh sách đã tăng dần, điều kiện **a[j] > x** hầu như thất bại ngay: **O(n)** thời gian.
- Nếu danh sách giảm dần, mỗi phần tử có thể phải dịch qua toàn bộ đoạn trước: số bước tỷ lệ \(1+2+\cdots+(n-1)=n(n-1)/2\), nên **O(n²)**.
- Mã tạo bản sao **a = items[:]**, vì vậy dùng **O(n)** bộ nhớ phụ xét toàn bộ hàm, dù thuật toán insertion sort khi sửa tại chỗ có thể chỉ dùng **O(1)** bộ nhớ phụ.

Sự khác biệt cuối rất quan trọng: **độ phức tạp của thuật toán lõi** và **độ phức tạp của phiên bản mã cụ thể** có thể không giống nhau do thao tác sao chép đầu vào.

## 9. Merge sort: giữ ổn định tại bước gộp

**Merge sort** sử dụng chia để trị:

1. Chia dãy thành hai nửa.
2. Sắp xếp mỗi nửa.
3. **Gộp (merge)** hai dãy đã có thứ tự thành một dãy chung.

Để giữ ổn định, khi khóa ở đầu hai nửa **bằng nhau**, chọn phần tử của **nửa bên trái** trước. Vì trong đầu vào ban đầu, phần tử thuộc nửa trái xuất hiện trước phần tử ngang khóa thuộc nửa phải, lựa chọn này bảo vệ thứ tự gốc.

### 9.1. Ví dụ gộp

Hai nửa đã tăng dần:

~~~text
Trái:   A(2), C(5)
Phải:   B(2), D(4)
~~~

Gộp ổn định:

~~~text
A(2), B(2), D(4), C(5)
~~~

Ở bước đầu, A(2) và B(2) ngang khóa; ta lấy A trước vì A nằm ở nửa trái. Nếu thuật toán luôn lấy **bên phải khi bằng nhau**, nó có thể đảo A và B.

### 9.2. Mã Python

~~~python
def merge_sort_stable(items):
    if len(items) <= 1:
        return items[:]

    mid = len(items) // 2
    left = merge_sort_stable(items[:mid])
    right = merge_sort_stable(items[mid:])

    merged = []
    i = j = 0

    while i < len(left) and j < len(right):
        # Lấy bên trái khi bằng khóa => giữ tính ổn định.
        if left[i]["diem"] <= right[j]["diem"]:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    merged.extend(left[i:])
    merged.extend(right[j:])
    return merged


mau = [
    {"id": "A", "diem": 2},
    {"id": "B", "diem": 2},
    {"id": "C", "diem": 1},
]
print([x["id"] for x in merge_sort_stable(mau)])
# ['C', 'A', 'B']
~~~

**A và B** cùng điểm 2, vẫn giữ A đứng trước B. Trong phiên bản này, slicing và tạo danh sách trung gian cũng tiêu tốn bộ nhớ. Với triển khai merge sort trên mảng thông thường, bộ nhớ phụ đỉnh vào khoảng **O(n)**, còn thời gian **O(n log n)**.

### 9.3. Vì sao O(n log n)?

Ở mỗi mức chia, tổng số phần tử được xử lý khi gộp là O(n). Số mức chia xấp xỉ **\(\log_2 n\)**. Do đó:

\[
T(n)=2T(n/2)+O(n)=O(n\log n).
\]

Độ phức tạp này áp dụng cả khi đầu vào tốt, trung bình hay xấu đối với merge sort cơ bản. Nhưng chi phí truyền dữ liệu và cấp phát bộ đệm có thể khiến kết quả thực tế khác các thuật toán khác trên dữ liệu nhỏ.

## 10. Vì sao selection sort và heapsort thường không ổn định?

### 10.1. Selection sort đổi chỗ có thể phá thứ tự bằng khóa

Một cách selection sort quen thuộc là tìm giá trị nhỏ nhất trong phần chưa sắp và **đổi chỗ** nó với phần tử đầu của đoạn đó.

Ví dụ:

~~~text
Ban đầu:    A(2), B(2), C(1)
Chọn min:   C(1) ở cuối
Đổi chỗ:    C(1), B(2), A(2)
~~~

Hai phần tử A và B cùng khóa 2 đã bị đảo: **A trước B** trở thành **B trước A**. Dãy vẫn được sắp đúng theo điểm, nhưng **không ổn định**.

Có thể hiện thực selection sort ổn định bằng cách lấy phần tử nhỏ nhất rồi **dịch** các phần tử thay vì đổi chỗ trực tiếp; đổi lại cần dịch chuyển nhiều phần tử. Do đó, không nên nói “mọi thuật toán có tên selection sort đều luôn không ổn định”.

### 10.2. Heapsort

Heapsort dùng **heap**, một cấu trúc cho phép truy cập phần tử lớn nhất hoặc nhỏ nhất theo quy tắc ưu tiên. Trong triển khai heapsort tại chỗ thông dụng, nhiều lần hoán đổi phần tử giữa đỉnh heap và cuối vùng chưa sắp có thể thay đổi thứ tự của những phần tử có khóa ngang nhau.

Thuật toán có thời gian **O(n log n)** và bộ nhớ phụ **O(1)** với cách hiện thực mảng điển hình, nhưng **không ổn định** nếu không bổ sung cơ chế xử lý tie.

### 10.3. Quicksort

Quicksort phân hoạch các phần tử quanh một **pivot**, rồi đệ quy vào các phần. Nhiều cách phân hoạch tại chỗ đổi vị trí các phần tử và không giữ nguyên thứ tự các phần tử bằng khóa, vì vậy thường **không ổn định**.

Quicksort có thể rất hiệu quả trong bộ nhớ trên dữ liệu phù hợp, nhưng:

- Hiệu năng phụ thuộc chọn pivot và cách phân hoạch.
- Trường hợp xấu có thể đạt O(n²).
- Nếu cần giữ thứ tự các khóa bằng nhau, phải chọn **phiên bản ổn định** hoặc dùng thuật toán khác có hợp đồng ổn định rõ ràng.

## 11. Tính ổn định không miễn phí, nhưng cũng không luôn tốn hơn

Có hai ý cần phân biệt:

1. Một thuật toán sắp xếp ổn định **không nhất thiết phải chậm hơn** thuật toán không ổn định. Insertion sort và merge sort có thể ổn định tự nhiên theo cách xử lý các phần tử bằng khóa; Timsort vừa ổn định vừa có hiệu năng tốt trên dữ liệu thực tế.
2. Để biến một thuật toán không ổn định thành ổn định, có thể cần **bộ nhớ phụ**, **ghi thêm chỉ số gốc** hoặc **thay đổi cơ chế phân hoạch**.

### 11.1. Trang trí khóa bằng chỉ số đầu vào

Một cách biến thứ tự thành rõ ràng là thêm **vị trí gốc** làm khóa phụ:

\[
k'(a_i)=(k(a_i),i).
\]

Khi \(k(a_i)=k(a_j)\) và \(i<j\), chỉ số i quyết định phần tử \(a_i\) phải đứng trước.

Ví dụ:

~~~python
du_lieu = [
    {"id": "A", "diem": 3},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 3},
]

da_gan_vi_tri = [
    (record["diem"], vi_tri, record)
    for vi_tri, record in enumerate(du_lieu)
]

da_gan_vi_tri.sort(key=lambda x: (x[0], x[1]))

ket_qua = [record for _, _, record in da_gan_vi_tri]
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

Với cặp khóa **(điểm, chỉ số gốc)**, phần tử có cùng điểm nhưng xuất hiện trước có khóa nhỏ hơn. Cách này sử dụng **O(n)** bộ nhớ bổ sung để lưu các cặp hoặc bộ ba, nhưng giúp thể hiện rõ tie-breaker ngay cả khi bước sắp xếp sau không bảo đảm ổn định.

Cần lưu ý: **chỉ số gốc gắn với thứ tự đầu vào đang có**, không phải thời điểm nghiệp vụ. Nếu đầu vào đến từ một truy vấn không có thứ tự rõ ràng, chỉ số gốc không tạo được thứ tự nghiệp vụ bền vững.

## 12. Comparator phải nhất quán và an toàn với dữ liệu thật

### 12.1. Không dùng phép trừ tùy tiện cho comparator

Trong một số ngôn ngữ hoặc thư viện, comparator cần trả số âm/0/dương. Cách viết kiểu:

~~~text
compare(a, b) = a.score - b.score
~~~

có thể gây **tràn số nguyên** nếu kiểu số có giới hạn và giá trị chênh lệch vượt phạm vi biểu diễn; khi đó dấu của kết quả có thể sai. Nên dùng hàm so sánh số của ngôn ngữ hoặc các phép so sánh tường minh.

Trong Python có thể viết comparator như sau, nhưng **key** thường dễ hiểu và ít lỗi hơn:

~~~python
from functools import cmp_to_key

def cmp_diem_tang(a, b):
    return (a["diem"] > b["diem"]) - (a["diem"] < b["diem"])

du_lieu = [
    {"id": "A", "diem": 8},
    {"id": "B", "diem": 7},
    {"id": "C", "diem": 8},
]

ket_qua = sorted(du_lieu, key=cmp_to_key(cmp_diem_tang))
print([x["id"] for x in ket_qua])  # ['B', 'A', 'C']
~~~

Comparator trên giả định **điểm là các số bình thường có thể so sánh được**. Với dữ liệu có NaN hoặc nhiều kiểu không tương thích, phải định nghĩa quy tắc cụ thể.

### 12.2. Giá trị thiếu và NaN

Giả sử một bài làm **chưa có điểm**. Nếu trong Python trường điểm là **None**, so sánh số nguyên với None sẽ không hợp lệ. Một giá trị **NaN** (*Not a Number*) cũng đáng chú ý: so sánh nhỏ hơn/lớn hơn/bằng nhau với NaN không tuân theo trực giác về thứ tự toàn phần.

Không nên lặng lẽ coi điểm thiếu là 0, vì **“chưa được chấm” khác “được 0 điểm”**.

Đặc tả có thể chọn một trong các chính sách:

- Bản ghi chưa có điểm **đứng cuối**.
- Bản ghi chưa có điểm **đứng đầu**.
- Loại khỏi danh sách xếp hạng nhưng giữ ở danh sách chờ.
- Từ chối dữ liệu không hợp lệ trước khi sắp xếp.

Ví dụ: **có điểm trước, điểm giảm dần, chưa có điểm cuối**:

~~~python
import math

def khoa_diem(record):
    diem = record["diem"]
    if diem is None:
        return (1, 0)  # Nhóm chưa có điểm đứng cuối.
    if isinstance(diem, bool) or not isinstance(diem, (int, float)):
        raise ValueError("Điểm phải là số hoặc None")
    if not math.isfinite(diem):
        raise ValueError("Điểm phải hữu hạn")
    return (0, -diem)  # Nhóm có điểm, điểm giảm dần.

du_lieu = [
    {"id": "A", "diem": None},
    {"id": "B", "diem": 0},
    {"id": "C", "diem": 9},
    {"id": "D", "diem": None},
]

ket_qua = sorted(du_lieu, key=khoa_diem)
print([x["id"] for x in ket_qua])
# ['C', 'B', 'A', 'D']
~~~

A và D đều chưa có điểm, cùng khóa **(1,0)**, nên Python giữ A trước D nhờ tính ổn định. Không nên dùng một quy tắc “thiếu dữ liệu” khác nhau giữa các tầng, như ứng dụng coi NULL cuối nhưng truy vấn DB coi NULL đầu, nếu yêu cầu là cùng thứ tự ở mọi nơi.

### 12.3. Văn bản và quy tắc đối chiếu

Sắp xếp các chuỗi tiếng Việt không chỉ là so sánh ký tự thô. Cần xác định:

- Có phân biệt chữ hoa/chữ thường không?
- Có phân biệt dấu và kiểu dấu không?
- Có dùng thứ tự đối chiếu theo **locale** và ngôn ngữ cụ thể không?
- Nếu hai chuỗi ngang nhau theo collation, có giữ thứ tự gốc hay thêm khóa phụ không?
- Có chuẩn hóa Unicode trước khi xử lý không?

Ví dụ, hai chuỗi có thể hiển thị giống nhau nhưng được biểu diễn bằng các chuỗi mã Unicode khác nhau. Việc chuẩn hóa Unicode hoặc dùng collation đúng giúp kết quả nhất quán với kỳ vọng người dùng, nhưng cách so sánh cuối cùng vẫn phải được mô tả trong đặc tả.

## 13. Sắp xếp theo phép so sánh và giới hạn O(n log n)

### 13.1. Cận dưới của sắp xếp dựa trên so sánh

Giả sử có **n phần tử phân biệt**, và thuật toán chỉ thu thập thông tin thứ tự bằng cách hỏi kết quả so sánh giữa hai phần tử. Có \(n!\) hoán vị đầu vào có thể xảy ra.

Một cây quyết định nhị phân với **h** phép so sánh trên đường dài nhất phân biệt được tối đa \(2^h\) trường hợp. Để phân biệt được mọi hoán vị:

\[
2^h\ge n!\quad\Longrightarrow\quad h\ge\log_2(n!).
\]

Theo xấp xỉ tăng trưởng của giai thừa:

\[
\log_2(n!)=\Theta(n\log n).
\]

Do đó, **mọi thuật toán sắp xếp tổng quát chỉ dựa trên so sánh** có cận dưới **\(\Omega(n\log n)\)** phép so sánh trong trường hợp xấu. Đây là lý do merge sort, heapsort và nhiều thuật toán tối ưu theo so sánh đạt **O(n log n)** trong trường hợp xấu là đáng chú ý.

Cận dưới trên áp dụng cho **mô hình sắp xếp bằng so sánh** với các giả định đã nêu; không có nghĩa mọi bài toán sắp xếp cụ thể đều bắt buộc tốn n log n.

### 13.2. Khi nào có thể nhanh hơn?

Nếu khóa có cấu trúc đặc biệt, ta có thể dùng thuật toán không chỉ dựa vào so sánh cặp:

- **Counting sort:** Đếm tần suất khóa nguyên trong khoảng nhỏ. Có thể đạt **O(n + K)** thời gian và bộ nhớ bổ sung liên quan đến n, K, với K là số giá trị khóa có thể có; có phiên bản ổn định nếu phân phối theo chỉ số tích lũy đúng cách.
- **Radix sort:** Xử lý lần lượt các chữ số/vị trí khóa. Với số chữ số d và chi phí xử lý mỗi lượt O(n + K), tổng là **O(d(n + K))**. Khi sắp từ chữ số ít quan trọng đến chữ số quan trọng hơn (**LSD radix sort**), các lượt xử lý thường cần **ổn định** để giữ kết quả lượt trước.
- **Bucket sort:** Phân bố vào các nhóm và sắp bên trong nhóm; hiệu năng phụ thuộc phân bố đầu vào và cách sắp từng nhóm.

Những phương pháp này không phá vỡ cận dưới của so sánh tổng quát vì chúng **khai thác thêm giả định về miền khóa và cách biểu diễn dữ liệu**.

### 13.3. Tại sao ổn định rất quan trọng trong radix sort?

Giả sử sắp số nguyên hai chữ số bằng hai lượt:

1. Theo **chữ số hàng đơn vị**.
2. Theo **chữ số hàng chục**.

Nếu lượt thứ hai ổn định, trong các số cùng hàng chục, thứ tự theo hàng đơn vị được giữ từ lượt một, nên kết quả cuối tăng dần theo cả hai chữ số.

Nếu lượt thứ hai không ổn định, nó có thể đảo thứ tự trong nhóm cùng hàng chục, phá kết quả của lượt thứ nhất. Đây chính là nguyên tắc **“khóa phụ trước, khóa chính sau”** ở Mục 6.

## 14. Bộ nhớ, truy cập dữ liệu và các đánh đổi thực tế

Big-O là công cụ quan trọng nhưng không mô tả toàn bộ chi phí của máy tính thực.

### 14.1. Thuật toán tại chỗ và bộ nhớ phụ

- **In-place:** Thường chỉ dùng thêm lượng bộ nhớ nhỏ so với n để sắp trực tiếp trên cấu trúc đầu vào; cần nêu định nghĩa cụ thể trong từng trường hợp.
- **Out-of-place:** Tạo thêm bộ đệm, danh sách hoặc cấu trúc phụ để sinh kết quả.

Ví dụ, merge sort trên mảng thường cần O(n) bộ nhớ phụ, trong khi heapsort trên mảng có thể dùng O(1) bộ nhớ phụ. Nhưng merge sort có thể **ổn định và dễ kết hợp khi xử lý dữ liệu ngoài RAM**, nên yêu cầu tiết kiệm bộ nhớ phải được cân đối với các tiêu chí khác.

### 14.2. Tác động của bộ nhớ đệm CPU

Trên phần cứng thực:

- Dữ liệu lưu liên tiếp có thể tận dụng **cache locality** tốt hơn so với truy cập rải rác.
- Số lần cấp phát bộ nhớ và di chuyển bản ghi có thể ảnh hưởng nhiều tới độ trễ.
- So sánh chuỗi dài có thể đắt hơn so sánh số nguyên.
- Nếu tính khóa đòi hỏi truy vấn hoặc xử lý phức tạp, chi phí của **hàm khóa** cần được tính riêng.

Vì thế, hai thuật toán cùng O(n log n) vẫn có thời gian thực tế khác nhau trên cùng dữ liệu.

### 14.3. Sắp xếp ngoài (external merge sort)

Nếu dữ liệu quá lớn để nằm trong RAM, một chiến lược phổ biến:

1. Đọc những phần dữ liệu vừa bộ nhớ.
2. Sắp xếp từng phần thành những **run** có thứ tự.
3. Ghi các run ra lưu trữ.
4. **Gộp nhiều run** để tạo dãy có thứ tự cuối cùng.

Nếu cần ổn định **trên toàn bộ luồng dữ liệu gốc**, phải bảo toàn thứ tự của các bản ghi ngang khóa khi gộp các run, ví dụ ghi thêm chỉ số gốc hoặc có quy tắc ưu tiên run/phần tử bảo đảm không đảo thứ tự ban đầu.

Khi đánh giá external sort, chi phí **đọc/ghi đĩa**, kích thước bộ đệm và số lượt trộn dữ liệu có thể quan trọng hơn số phép so sánh trong RAM. Trong hệ thống phân tán, còn có chi phí **truyền dữ liệu qua mạng** và khả năng các phân vùng dữ liệu đến không theo cùng thứ tự.

## 15. Sắp xếp trong Python: viết đúng, dễ bảo trì

### 15.1. sorted và list.sort

Python có hai cách phổ biến:

- **sorted(iterable, key=..., reverse=...)** trả về một danh sách mới đã sắp, không cần sửa container đầu vào.
- **list.sort(key=..., reverse=...)** sắp trực tiếp danh sách đang có và trả về **None**.

Cả hai đều **ổn định** theo hợp đồng của Python.

~~~python
x = [4, 1, 3]
y = sorted(x)

print(x)  # [4, 1, 3]
print(y)  # [1, 3, 4]

ket_qua = x.sort()
print(x)         # [1, 3, 4]
print(ket_qua)   # None
~~~

### 15.2. key tốt hơn comparator khi có thể

Một hàm **key** làm rõ “giá trị nào được dùng để sắp”. Nó thường dễ kiểm tra hơn một comparator với nhiều nhánh và dễ tránh tính không bắc cầu.

Ví dụ sắp bài làm theo điểm giảm dần, tên tăng dần và ID tăng dần:

~~~python
records = [
    {"id": "u02", "ten": "Lan", "diem": 8},
    {"id": "u01", "ten": "An", "diem": 9},
    {"id": "u03", "ten": "Binh", "diem": 9},
]

records_sorted = sorted(
    records,
    key=lambda r: (-r["diem"], r["ten"], r["id"]),
)
print([r["id"] for r in records_sorted])
# ['u01', 'u03', 'u02']
~~~

Trong ứng dụng tiếng Việt, việc sắp tên cần có quy tắc collation phù hợp nếu muốn thứ tự theo ngôn ngữ tự nhiên. Phép so sánh chuỗi Python ở đây là thứ tự mã Unicode chứ **không mặc nhiên** là thứ tự bảng chữ cái tiếng Việt.

### 15.3. reverse=True có phá ổn định không?

**Không.** Python bảo đảm sắp xếp ổn định cả khi **reverse=True**. Hai phần tử cùng khóa vẫn giữ thứ tự tương đối ban đầu.

Tuy nhiên, cách tạo khóa có giá trị âm như **-điểm** chỉ phù hợp với **khóa số**. Không thể áp dụng trực tiếp dấu trừ cho chuỗi hoặc ngày giờ. Với nhiều trường có chiều tăng/giảm khác nhau, có thể dùng nhiều lượt sắp xếp ổn định hoặc xây dựng cấu trúc khóa/so sánh phù hợp.

## 16. Sắp xếp trong SQL: ổn định của thuật toán không phải bảo đảm của truy vấn

Cơ sở dữ liệu quan hệ lưu trữ và xử lý **tập/đa tập các hàng**. Không nên coi thứ tự vật lý của bản ghi là thứ tự kết quả truy vấn.

Ví dụ:

~~~sql
SELECT submission_id, student_id, score, submitted_at
FROM submissions
ORDER BY score DESC;
~~~

Truy vấn yêu cầu **điểm giảm dần**, nhưng những hàng cùng điểm có thể xuất hiện theo thứ tự khác nhau giữa các lần chạy hoặc các kế hoạch thực thi. SQL **không mặc nhiên hứa giữ thứ tự chèn** cho những bản ghi cùng khóa ORDER BY.

### 16.1. Muốn thứ tự rõ ràng, thêm khóa phụ

Nếu cần **điểm giảm dần**, sau đó **thời gian nộp tăng dần**, cuối cùng **ID tăng dần**:

~~~sql
SELECT submission_id, student_id, score, submitted_at
FROM submissions
ORDER BY
    score DESC,
    submitted_at ASC,
    submission_id ASC;
~~~

Nếu **submission_id** là duy nhất và tất cả các giá trị đã được xử lý theo chính sách về NULL/collation, bộ khóa này có thể tạo thứ tự tất định giữa các hàng khác nhau.

**Không đồng nhất điều đó với “SQL sử dụng thuật toán sắp xếp ổn định”**: đây là tính tất định do đặc tả ORDER BY đủ chi tiết, không phải do thuật toán nội bộ của cơ sở dữ liệu.

### 16.2. NULL, collation, chỉ mục và phân trang

- Thứ tự của **NULL** trong ORDER BY có thể khác giữa các hệ quản trị và cấu hình; cần định nghĩa rõ chính sách và cú pháp phù hợp cơ sở dữ liệu dùng.
- **Collation** quyết định thứ tự so sánh chuỗi, chữ hoa/thường, dấu và cách đối chiếu ngôn ngữ.
- **Index** có thể giúp tránh sắp xếp tốn kém đối với một số truy vấn, nhưng không có nghĩa mọi ORDER BY đều được xử lý hoàn toàn bằng chỉ mục.
- Khi **phân trang** bằng LIMIT/OFFSET, cần thứ tự đủ chi tiết để tránh các hàng ngang khóa đổi vị trí tùy lần truy vấn.
- Nếu dữ liệu thay đổi giữa hai lần tải trang, ngay cả ORDER BY có khóa duy nhất cũng không tự bảo đảm các trang được lấy từ **cùng một ảnh chụp dữ liệu**. Có thể cần snapshot/transaction hoặc keyset pagination phù hợp bài toán.

Đây là minh họa cách một ý tưởng thuật toán đơn giản gắn với **lưu trữ**, **giao dịch**, **mạng** và **trải nghiệm người dùng**.

## 17. Sắp xếp log và dữ liệu phân tán

Giả sử log có các trường:

~~~json
{
  "event_id": "evt-104",
  "service": "enrollment",
  "timestamp_utc": "2026-11-29T09:00:00Z",
  "sequence": 104
}
~~~

Mục tiêu có thể là hiển thị sự kiện theo thời gian. Nhưng hai sự kiện có cùng timestamp **không nhất thiết xảy ra đồng thời**:

- Đồng hồ có độ phân giải hữu hạn.
- Các máy chủ khác nhau có thể không hoàn toàn đồng bộ đồng hồ.
- Gói tin mạng có thể đến trễ hoặc đổi thứ tự.
- Việc ghi log nhiều luồng có thể xen kẽ.

Nếu thứ tự **sequence** được định nghĩa và đáng tin cậy trong phạm vi một dịch vụ, có thể dùng khóa **(timestamp_utc, service, sequence)** để cho ra thứ tự tái lập. Tuy vậy, nếu sequence chỉ tăng **trong từng máy chủ**, không được suy ra một thứ tự nhân quả toàn cục giữa các máy chủ.

**Sắp xếp theo thời gian không tự chứng minh quan hệ nhân quả.** Muốn khôi phục quan hệ “sự kiện nào xảy ra trước về mặt nhân quả” trong hệ thống phân tán, cần thêm mô hình và dữ liệu thích hợp như quan hệ gửi/nhận thông điệp và đồng hồ logic.

## 18. Khi nào không cần sắp xếp toàn bộ?

Bài toán đôi khi chỉ cần:

- **Phần tử lớn nhất/nhỏ nhất:** Duyệt một lượt có thể đạt O(n) thời gian, O(1) bộ nhớ phụ.
- **K phần tử lớn nhất:** Dùng heap kích thước k có thể đạt O(n log k) thời gian và O(k) bộ nhớ, khi \(1\le k\le n\).
- **Một ngưỡng xếp hạng:** Có thể dùng thuật toán chọn phần tử thích hợp thay vì sắp mọi phần tử.
- **Duy trì danh sách đã có thứ tự:** Nếu liên tục chèn các phần tử, cần chọn cấu trúc dữ liệu giúp cập nhật/truy vấn hiệu quả, thay vì sắp lại toàn bộ mọi lần.

Với **top-k**, phải quyết định rõ cách xử lý các phần tử **bằng điểm tại vị trí k**. Có thể chọn đúng k phần tử theo tie-breaker, hoặc trả về tất cả phần tử đồng hạng. Hai chính sách này dẫn đến số lượng kết quả khác nhau.

Đối với **luồng dữ liệu vô hạn**, không thể đợi thu thập toàn bộ rồi sắp thành một danh sách hữu hạn. Hệ thống thường xử lý theo **cửa sổ thời gian**, **top-k hiện hành** hoặc một tiêu chí giới hạn khác.

## 19. Kiểm thử tính đúng của thuật toán sắp xếp

Một bài kiểm thử tốt không chỉ kiểm tra “kết quả nhìn có vẻ được sắp”.

### 19.1. Ba thuộc tính bắt buộc

**Thuộc tính 1 — Bảo toàn dữ liệu:** Đầu ra phải là hoán vị của đầu vào, giữ đúng số lần xuất hiện của từng phần tử.

**Thuộc tính 2 — Có thứ tự:** Với mọi cặp kề nhau, khóa không vi phạm chiều sắp đã chọn.

**Thuộc tính 3 — Ổn định (nếu yêu cầu):** Trong mỗi nhóm khóa ngang nhau, thứ tự ID phải giống thứ tự gốc.

Ba thuộc tính độc lập: một thuật toán có thể tạo dãy tăng dần nhưng **làm mất bản ghi**; hoặc giữ đủ bản ghi và có thứ tự nhưng **đảo các phần tử ngang khóa**.

### 19.2. Ví dụ kiểm tra trong Python

~~~python
def kiem_tra_sap_xep_on_dinh(dau_vao, dau_ra):
    # Giả định ID duy nhất và mỗi phần tử có trường 'id', 'diem'.
    id_vao = [x["id"] for x in dau_vao]
    id_ra = [x["id"] for x in dau_ra]

    # Bảo toàn các bản ghi (vì ID duy nhất).
    if set(id_vao) != set(id_ra) or len(id_vao) != len(id_ra):
        return False

    # Đúng thứ tự điểm tăng dần.
    if any(dau_ra[i]["diem"] > dau_ra[i + 1]["diem"]
           for i in range(len(dau_ra) - 1)):
        return False

    # Với cùng điểm, chỉ số gốc phải tăng.
    vi_tri_goc = {item["id"]: i for i, item in enumerate(dau_vao)}
    for i in range(len(dau_ra) - 1):
        a, b = dau_ra[i], dau_ra[i + 1]
        if a["diem"] == b["diem"]:
            if vi_tri_goc[a["id"]] > vi_tri_goc[b["id"]]:
                return False

    return True


mau = [
    {"id": "A", "diem": 2},
    {"id": "B", "diem": 1},
    {"id": "C", "diem": 2},
]
ket_qua = sorted(mau, key=lambda x: x["diem"])
print(kiem_tra_sap_xep_on_dinh(mau, ket_qua))  # True
~~~

Mã này minh họa **ý tưởng kiểm tra**, với giả định ID duy nhất, dữ liệu không thay đổi trong khi kiểm tra và điểm so sánh được. Trong một thư viện dùng chung, phải bổ sung xác thực kiểu, xử lý bản ghi trùng ID và giá trị như None/NaN nếu được phép.

### 19.3. Bộ dữ liệu kiểm thử nên có

| Trường hợp | Mục đích |
| --- | --- |
| Dãy rỗng | Không truy cập vượt chỉ số |
| Một phần tử | Không thay đổi |
| Đã tăng dần | Kiểm tra trường hợp thuận lợi |
| Giảm dần hoàn toàn | Kiểm tra số lần dịch/chia lớn |
| Tất cả khóa bằng nhau | Kiểm tra ổn định |
| Khóa bằng nhau xen kẽ | Phát hiện đảo thứ tự sau hoán đổi |
| Giá trị âm, 0, số lớn | Kiểm tra comparator và miền khóa |
| Thiếu dữ liệu/NaN nếu được phép | Kiểm tra chính sách rõ ràng |
| Bản ghi cùng khóa nhưng khác ID | Phân biệt khóa với bản ghi |
| Dữ liệu rất lớn hoặc lưu trữ ngoài RAM | Kiểm tra độ phức tạp, bộ nhớ và giới hạn vận hành |

**Thử nghiệm hữu hạn không thay thế chứng minh tính đúng** đối với mọi đầu vào; kết hợp lập luận bất biến, phân tích độ phức tạp và kiểm thử tự động sẽ đáng tin cậy hơn.

## 20. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng “bằng điểm” là “cùng bản ghi” | Hiểu sai ổn định | Tách khóa và định danh |
| Không định nghĩa tie-breaker | Thứ tự bảng có thể thay đổi | Xác định khóa phụ hoặc yêu cầu giữ thứ tự gốc |
| So sánh không bắc cầu | Comparator vi phạm hợp đồng | Kiểm thử chu trình, tính nhất quán và tính phản xạ/phủ định phù hợp |
| Dùng **<=** trong comparator cần “nhỏ hơn nghiêm ngặt” | Hai giá trị bằng nhau đều được xem đứng trước nhau | Dùng quan hệ nghiêm ngặt đúng giao diện |
| Dùng **>=** khi dịch trong insertion sort | Đảo phần tử bằng khóa | Chỉ dịch phần tử lớn hơn để giữ ổn định tăng dần |
| Gộp merge sort bằng cách chọn bên phải khi hòa | Có thể mất ổn định | Chọn bên trái trước nếu hai khóa ngang nhau |
| Tưởng reverse=True phá ổn định của Python | Hiểu sai kết quả cùng khóa | Dựa trên hợp đồng stable sort của Python |
| Sắp tiêu chí chính rồi phụ trong nhiều lượt stable sort | Có thể làm mất ưu tiên chính | Sắp phụ trước, chính sau |
| Coi NULL là 0 | Xếp hạng sai ý nghĩa dữ liệu | Quy định chính sách thiếu dữ liệu |
| Mặc định thứ tự DB khi thiếu ORDER BY | Kết quả không ổn định theo nghiệp vụ | Viết ORDER BY rõ ràng, đủ tie-breaker |
| Chỉ kiểm tra kết quả có tăng dần | Bỏ sót mất bản ghi hoặc phá stable | Kiểm tra permutation và thứ tự gốc của khóa bằng nhau |
| Luôn sắp n phần tử khi chỉ cần top-k | Tốn tài nguyên không cần thiết | Cân nhắc heap hoặc thuật toán chọn |

## 21. Bài tập thực hành

### Bài 1 — Sắp theo một khóa

Dữ liệu đầu vào:

~~~text
A(7), B(9), C(7), D(8), E(9)
~~~

Hãy viết kết quả sắp **điểm giảm dần ổn định**. Sau đó viết một kết quả **đúng thứ tự điểm nhưng không ổn định**.

### Bài 2 — Ổn định có ý nghĩa gì?

Một bảng có ba bản ghi X, Y, Z cùng khóa “trạng thái = đang chờ”. Tại sao thuật toán sắp xếp có thể đổi vị trí các bản ghi nếu không ổn định? Nếu cần thứ tự dựa trên thời điểm tạo thực tế, chỉ dùng stable sort đã đủ chưa?

### Bài 3 — Tính chất của comparator

Một comparator quy định:

~~~text
a trước b, b trước c, c trước a
~~~

Nó vi phạm tính chất gì? Có thể có một danh sách duy nhất thỏa cả ba quy tắc không?

### Bài 4 — Insertion sort

Cho:

~~~text
A(4), B(2), C(4), D(1)
~~~

Hãy mô phỏng insertion sort tăng dần ổn định và giải thích vì sao A phải đứng trước C.

### Bài 5 — Merge sort

Hai nửa đã tăng theo điểm:

~~~text
Trái:   A(1), C(3)
Phải:   B(1), D(2)
~~~

Gộp ổn định cho ra thứ tự nào? Khi hai phần tử bằng điểm, tại sao cần chọn từ nửa trái?

### Bài 6 — Đa khóa

Cho các bản ghi:

| ID | Nhóm | Điểm |
| --- | --- | ---: |
| A | B | 8 |
| B | A | 9 |
| C | B | 8 |
| D | A | 8 |

Hãy sắp **nhóm A trước nhóm B**, trong từng nhóm **điểm giảm dần**, và giữ thứ tự gốc của các bản ghi ngang cả hai tiêu chí. Viết khóa ghép hoặc hai lượt sắp xếp ổn định.

### Bài 7 — Bộ nhớ và thời gian

Giải thích:

1. Vì sao insertion sort có trường hợp tốt nhất O(n)?
2. Vì sao merge sort thường cần O(n) bộ nhớ phụ cho mảng?
3. Một phiên bản insertion sort tạo bản sao đầu vào trước khi sắp có còn dùng O(1) bộ nhớ phụ cho **toàn bộ hàm** không?

### Bài 8 — SQL

Một truy vấn:

~~~sql
SELECT id, score FROM submissions ORDER BY score DESC;
~~~

Hai bản ghi cùng score có thể thay đổi thứ tự giữa các lần thực thi không? Hãy viết cách sắp có thứ tự rõ ràng hơn khi **id** là duy nhất.

### Bài 9 — Dữ liệu thiếu

Một danh sách gồm điểm **9, None, 0, 8, None**. Hãy định nghĩa một chính sách sắp điểm giảm dần với giá trị thiếu ở cuối. Phân biệt None với 0 và giải thích các bản ghi None có giữ thứ tự gốc hay không trong stable sort.

### Bài 10 — Cận dưới

Vì sao sắp xếp bằng so sánh với n phần tử phân biệt có cận dưới \(\Omega(n\log n)\) trong trường hợp xấu? Vì sao counting sort trên khóa nguyên trong miền nhỏ không mâu thuẫn với điều đó?

### Bài 11 — Chọn cấu trúc xử lý

Một hệ thống nhận 10 triệu bản ghi nhưng chỉ cần 100 bản ghi có điểm cao nhất. Nêu một cách tiếp cận không cần sắp toàn bộ. Độ phức tạp theo n và k là gì, và cần quy định điều gì khi nhiều bản ghi bằng điểm ở vị trí thứ 100?

### Bài 12 — Thiết kế kiểm thử

Hãy nêu một bộ đầu vào nhỏ có thể phát hiện selection sort đổi chỗ không ổn định. Ngoài kiểm tra khóa tăng dần, cần kiểm tra những điều kiện nào để xác nhận một thuật toán stable sort được viết đúng?

## 22. Gợi ý lời giải

**Bài 1.** Kết quả ổn định: **B(9), E(9), D(8), A(7), C(7)**. Một kết quả đúng theo điểm nhưng không ổn định: **E(9), B(9), D(8), C(7), A(7)**.

**Bài 2.** Nếu thuật toán không ổn định, các phần tử bằng khóa được phép đổi thứ tự mà vẫn thỏa điều kiện sắp theo trạng thái. Nếu cần theo thời điểm tạo, phải định nghĩa khóa phụ **created_at** và có thể thêm ID duy nhất; chỉ stable sort chưa đủ nếu đầu vào không theo thứ tự thời gian.

**Bài 3.** Vi phạm **tính bắc cầu** của thứ tự nghiêm ngặt. Không tồn tại một thứ tự tuyến tính thỏa chu trình a → b → c → a.

**Bài 4.** Sau khi chèn B: **B(2), A(4)**. Sau C: **B(2), A(4), C(4)**. Sau D: **D(1), B(2), A(4), C(4)**. C không vượt qua A vì khi bằng khóa, thuật toán không dịch A.

**Bài 5.** Kết quả: **A(1), B(1), D(2), C(3)**. Chọn từ nửa trái khi bằng khóa giữ thứ tự đầu vào của những phần tử ngang khóa.

**Bài 6.** Kết quả: **B(9), D(8), A(8), C(8)**. Khóa ghép có thể là **(nhóm, -điểm)** và dùng sắp xếp ổn định; hoặc sắp điểm giảm dần trước, nhóm tăng dần sau, với hai lượt đều ổn định.

**Bài 7.** (1) Dãy đã có thứ tự khiến phần tử mới không phải dịch qua nhiều vị trí. (2) Gộp hai nửa thường dùng bộ đệm chứa nhiều phần tử để xuất ra đúng thứ tự. (3) **Không**: bản sao cần O(n) bộ nhớ, dù lõi insertion sort có thể là in-place.

**Bài 8.** **Có**. ORDER BY score DESC chỉ đặt điều kiện về điểm, không quyết định thứ tự hai bản ghi bằng điểm. Có thể dùng **ORDER BY score DESC, id ASC** nếu id duy nhất, theo quy tắc nghiệp vụ cho phép.

**Bài 9.** Quy tắc: nhóm có điểm trước, nhóm thiếu điểm sau; trong nhóm có điểm sắp giảm dần. Kết quả khóa là **9, 8, 0, None, None**. None khác 0 vì thiếu kết quả chấm không có nghĩa được điểm 0. Với stable sort, hai bản ghi None giữ thứ tự tương đối gốc.

**Bài 10.** Có n! thứ tự khác nhau cần phân biệt; cây quyết định so sánh cần độ sâu ít nhất log₂(n!) = Θ(n log n). Counting sort dùng giá trị khóa nguyên làm **chỉ số đếm**, khai thác thêm thông tin về miền khóa, nên không bị ràng buộc bởi cận dưới của mô hình chỉ so sánh.

**Bài 11.** Dùng heap kích thước k=100, duyệt n bản ghi với chi phí **O(n log k)** và **O(k)** bộ nhớ phụ. Cần quyết định chọn đúng 100 theo khóa phá hòa, hay lấy tất cả các bản ghi đồng hạng ở ngưỡng thứ 100.

**Bài 12.** Ví dụ **A(2), B(2), C(1)**: selection sort đổi chỗ A với C có thể tạo **C(1), B(2), A(2)**, đảo A/B. Phải kiểm tra bảo toàn bản ghi, đúng thứ tự khóa và giữ nguyên thứ tự tương đối của phần tử bằng khóa.

## 23. Danh sách tự kiểm tra

Trước khi triển khai sắp xếp trong một chương trình hoặc hệ thống dữ liệu, hãy xác định:

- [ ] **Dữ liệu nào** được sắp xếp: số, chuỗi, bản ghi hay đối tượng có trạng thái?
- [ ] **Khóa so sánh** và chiều tăng/giảm của mỗi khóa đã rõ ràng?
- [ ] Comparator có **nhất quán, bắc cầu** và phù hợp hợp đồng thư viện?
- [ ] Trường hợp hai phần tử **bằng khóa** được xử lý thế nào?
- [ ] Có cần **tính ổn định** để giữ thứ tự đầu vào?
- [ ] Có cần **thứ tự tất định** bằng khóa phá hòa duy nhất?
- [ ] Dữ liệu có **None, NULL, NaN**, chuỗi đa ngôn ngữ hoặc thời điểm khác múi giờ?
- [ ] Thuật toán có độ phức tạp phù hợp với quy mô n?
- [ ] Đã xem xét **bộ nhớ phụ, cấp phát, truy cập đĩa, cache và mạng**?
- [ ] Nếu sắp xếp nhiều lượt, có làm từ **khóa phụ tới khóa chính** khi dùng stable sort?
- [ ] Nếu dùng SQL, đã viết **ORDER BY** đầy đủ và xác định cách phân trang?
- [ ] Nếu chỉ cần top-k, có tránh sắp xếp toàn bộ không cần thiết?
- [ ] Có kiểm thử **permutation, sortedness và stability** cùng các trường hợp biên?

## 24. Tổng kết

**Sắp xếp** không chỉ là đưa các số vào thứ tự tăng hay giảm. Nó là bài toán thiết kế một **quan hệ so sánh hợp lệ**, bảo toàn dữ liệu và chọn thuật toán đáp ứng yêu cầu về **thứ tự, tính ổn định và chi phí tài nguyên**.

Một thuật toán **ổn định** giữ nguyên thứ tự tương đối của các phần tử **ngang khóa**. Thuộc tính này làm cho sắp xếp nhiều tiêu chí dễ ghép, giữ được thông tin về thứ tự trước đó và giúp giao diện ít thay đổi bất ngờ. Tuy nhiên, nó **không tự tạo thứ tự tất định** nếu đầu vào chưa có thứ tự hoặc đặc tả chưa quy định cách phá hòa.

Hiểu mối liên hệ giữa **key, comparator, Big-O, cấu trúc dữ liệu, bộ nhớ, cơ sở dữ liệu và mạng** giúp chọn đúng giải pháp: dùng stable sort khi cần bảo toàn thứ tự, dùng khóa ghép để có tiêu chí rõ ràng, dùng tie-breaker khi cần kết quả tái lập, và dùng top-k hoặc external sort khi quy mô dữ liệu khiến việc sắp xếp toàn bộ trở nên không phù hợp.

