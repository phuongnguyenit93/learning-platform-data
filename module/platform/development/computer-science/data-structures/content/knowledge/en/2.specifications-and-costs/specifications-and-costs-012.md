# Mô hình so sánh, mô hình RAM và giả định về kích thước từ máy

Khi nói “sắp xếp cần `O(n log n)`” hay “tra cứu bảng băm trung bình `O(1)`”, ta đang ngầm giả định những phép toán nào được thực hiện trong thời gian hằng số. Hai thuật toán xử lý cùng một dữ liệu có thể có độ phức tạp khác nhau khi **mô hình tính toán** hoặc **kích thước đối tượng dữ liệu** thay đổi. Vì thế, trước khi phân tích chi phí, cần xác định **đơn vị công việc được đếm**.

Bài học thuộc chương **Đặc tả và chi phí** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, nơi ta học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; xem xét bất biến và thao tác; đồng thời phân tích thời gian và bộ nhớ để chọn cấu trúc dữ liệu phù hợp. Chủ đề này cung cấp nền tảng để những phát biểu về độ phức tạp trong các bài tiếp theo có ý nghĩa chính xác.

Sau bài học, bạn có thể:

- Giải thích mô hình so sánh cho phép thuật toán biết gì về khóa và vì sao có giới hạn dưới `Ω(n log n)` cho sắp xếp dựa trên so sánh.
- Phân biệt mô hình RAM chi phí đơn vị với **word-RAM** có từ máy (*machine word*) rộng `w` bit.
- Xác định điều kiện để phép truy cập mảng, so sánh khóa, phép số học và thao tác con trỏ được tính là `O(1)`.
- Nhận diện khi nào counting sort, radix sort hoặc bảng băm dùng được những phép toán nằm ngoài mô hình so sánh.
- Ghi rõ giả định về `n`, `w`, miền khóa `U`, độ dài khóa và kích thước dữ liệu đầu vào trước khi đưa ra kết luận hiệu năng.

## 1. Phát biểu độ phức tạp phải đi kèm mô hình

Mệnh đề “thuật toán chạy trong `O(n)`” có nghĩa là số **bước tính toán theo mô hình đã chọn** tăng không quá tuyến tính theo `n`, tính đến hằng số và các giá trị `n` đủ lớn. Mệnh đề ấy không tự trả lời:

1. `n` là số bản ghi, số đỉnh, số bit, hay tổng kích thước đầu vào?
2. Một phép so sánh khóa gồm một phép toán máy hay phải duyệt hàng nghìn ký tự?
3. Một ô nhớ chứa một từ máy 64 bit hay một số nguyên dài tùy ý?
4. Có được dùng giá trị khóa để chỉ mục mảng hoặc để tính hàm băm không?
5. Phân tích là **trường hợp xấu**, **trung bình theo phân bố đầu vào**, **kỳ vọng do ngẫu nhiên của thuật toán**, hay **khấu hao** qua nhiều thao tác?

Ví dụ, duyệt `n` số nguyên 32 bit và duyệt `n` chuỗi, mỗi chuỗi dài một triệu ký tự, đều là “duyệt `n` phần tử”. Nhưng nếu phép xử lý mỗi phần tử phải đọc hết khóa, tổng chi phí của trường hợp sau phụ thuộc cả độ dài chuỗi.

| Mô hình | Ta thường đếm gì? | Những gì được cho phép | Ứng dụng điển hình |
| --- | --- | --- | --- |
| **Mô hình so sánh** (*comparison model*) | Số lần hỏi thứ tự giữa hai khóa | So sánh hai khóa theo quan hệ thứ tự; không khai thác trực tiếp bit/chữ số để quyết định thứ tự | Sắp xếp dựa trên so sánh, tìm kiếm theo thứ tự |
| **RAM chi phí đơn vị** (*unit-cost RAM*) | Số lệnh sơ cấp | Đọc/ghi ô nhớ theo địa chỉ; các phép số học, logic và nhánh được quy định là sơ cấp | Mô tả thuật toán tuần tự ở mức lý tưởng hóa |
| **Word-RAM** | Số phép toán trên từ có độ rộng `w` bit | Truy cập bộ nhớ và phép toán sơ cấp trên từ máy; số lớn hơn một từ cần nhiều thao tác | Phân tích mảng, bảng băm, cây, cấu trúc bit và thuật toán trên số nguyên |

**Chú ý:** Mô hình so sánh thường là một **hạn chế về loại thông tin** được dùng, còn RAM là một **mô hình thực thi**. Ta có thể phân tích một thuật toán so sánh trên RAM: vừa đếm số phép so sánh, vừa tính chi phí truy cập bộ nhớ và di chuyển dữ liệu.

## 2. Mô hình so sánh: chỉ hỏi quan hệ thứ tự giữa các khóa

Trong mô hình sắp xếp bằng so sánh, quyết định về thứ tự các phần tử dựa vào những câu hỏi như:

- “Khóa `a` nhỏ hơn khóa `b` hay không?”
- “Hai khóa bằng nhau hay không?”
- “`a` đứng trước hay sau `b` theo bộ so sánh đã định nghĩa?”

Thuật toán có thể hoán đổi, sao chép và lưu phần tử; điều bị hạn chế là **không dùng trực tiếp biểu diễn số của khóa** để suy ra vị trí. Ví dụ, không thể lấy một số nguyên `k` làm chỉ số trực tiếp vào mảng đếm rồi vẫn gọi đó là thuật toán thuần so sánh.

Phân tích này thường giả định mỗi lần so sánh có chi phí hằng số hoặc tách số phép so sánh ra khỏi chi phí thực tế của mỗi lần so sánh. Một bộ so sánh cần cho kết quả nhất quán; đối với khóa có quan hệ thứ tự toàn phần, tính bắc cầu và sự phù hợp giữa bằng/nhỏ hơn là cơ sở để sắp xếp đúng. Với dữ liệu đặc biệt như số thực có `NaN`, phải xác định quy tắc sắp thứ tự phù hợp trước khi sử dụng.

### 2.1. Cây quyết định của thuật toán sắp xếp

Xét `n` phần tử có **khóa đôi một phân biệt** và không có thông tin bổ sung về thứ tự. Có `n!` thứ tự đầu vào khả dĩ. Mỗi phép so sánh giữa hai khóa phân biệt cho hai khả năng: nhỏ hơn hoặc lớn hơn. Ta biểu diễn các chuỗi quyết định bằng một **cây nhị phân**:

```text
                  so sánh a ? b
                   /         \
                a < b       a > b
                /             \
          so sánh tiếp    so sánh tiếp
              ...             ...
        lá: xác định một hoán vị đầu vào
```

Muốn luôn sắp xếp đúng, thuật toán phải phân biệt được tất cả `n!` thứ tự khả dĩ; mỗi lá của cây quyết định ứng với ít nhất một kết quả phân biệt được. Một cây nhị phân có độ cao `h` chứa tối đa `2^h` lá, nên:

```text
2^h >= n!
h   >= log₂(n!)
log₂(n!) = Θ(n log n)

Suy ra: ít nhất Ω(n log n) phép so sánh trong trường hợp xấu.
```

Vì một thuật toán như **merge sort** dùng `O(n log n)` phép so sánh trong trường hợp xấu, giới hạn trên và giới hạn dưới khớp nhau: bài toán sắp xếp tổng quát bằng so sánh có độ phức tạp so sánh **`Θ(n log n)` trong trường hợp xấu đối với thuật toán tối ưu theo mô hình này**.

Có thể thấy trực giác của `log₂(n!) = Θ(n log n)`: trong tích `1 × 2 × ... × n`, ít nhất khoảng một nửa số thừa số có giá trị từ `n/2` trở lên. Vì thế, logarit của tích tăng theo bậc `n log n`; mặt khác `n! <= n^n` cho giới hạn trên cùng bậc.

### 2.2. Giới hạn này áp dụng đến đâu?

Giới hạn `Ω(n log n)` nói về **sắp xếp mọi hoán vị của `n` khóa phân biệt bằng thông tin so sánh**. Nó **không** khẳng định:

- Mọi thuật toán sắp xếp đều phải tốn `Ω(n log n)`: counting sort và radix sort có thể tận dụng miền số nguyên hoặc chữ số của khóa.
- Mọi đầu vào đều tốn `Ω(n log n)`: một thuật toán thích nghi có thể xử lý một số lớp đầu vào đặc biệt, chẳng hạn dãy đã có thứ tự, nhanh hơn.
- Số lần so sánh bằng thời gian thực thi: nếu mỗi khóa là chuỗi dài, một phép so sánh có thể đọc nhiều ký tự; truy cập bộ nhớ cũng tạo chi phí.
- Đếm số phép so sánh là đủ để kết luận về bộ nhớ: merge sort, heap sort và các phương án khác có nhu cầu bộ nhớ phụ khác nhau.

**Tìm kiếm** cũng minh họa điểm này. Tìm tuyến tính trong dãy chưa sắp xếp có thể cần `Θ(n)` lần so sánh trong trường hợp xấu; tìm nhị phân trên **mảng đã sắp xếp, có truy cập chỉ số `O(1)`** cần `Θ(log n)` lần so sánh. Nhưng chi phí sắp xếp ban đầu chưa nằm trong giá của một lần tìm; cũng không thể áp dụng ngay chi phí truy cập ngẫu nhiên của mảng cho một danh sách liên kết.

## 3. Mô hình RAM: đếm các lệnh sơ cấp trên bộ nhớ truy cập ngẫu nhiên

**RAM** là viết tắt của *Random Access Machine*. Đây là mô hình máy tính tuần tự trừu tượng: các ô nhớ có địa chỉ, bộ xử lý thực hiện lần lượt các lệnh sơ cấp và có thể đọc/ghi một ô khi biết địa chỉ của nó.

Trong mô hình RAM chi phí đơn vị thường gặp, mỗi thao tác sau được quy ước có chi phí `O(1)` khi đối số thuộc phạm vi mà mô hình cho phép:

- Đọc hoặc ghi một ô nhớ tại địa chỉ được tính ra.
- Gán giá trị cho thanh ghi hoặc biến.
- So sánh hai giá trị thuộc loại nguyên thủy được hỗ trợ.
- Cộng, trừ và các phép toán số học được **định nghĩa là sơ cấp trong phiên bản RAM đang dùng**.
- Phép toán logic, rẽ nhánh và cập nhật bộ đếm.

Không có một danh sách lệnh RAM duy nhất được mọi tài liệu sử dụng: chẳng hạn việc coi phép nhân, chia hoặc phép dịch bit là `O(1)` phải được ghi rõ nếu kết luận phụ thuộc vào chúng. Mô hình RAM cũng thường bỏ qua cache, truy cập đĩa, tranh chấp luồng và sự khác biệt độ trễ giữa các địa chỉ nhớ.

### 3.1. Đếm lệnh RAM qua một vòng lặp

Giả sử mảng `A` chứa `n` số nguyên, mỗi số vừa một từ máy:

```text
sum = 0
for i = 0 to n - 1:
    sum = sum + A[i]
return sum
```

Mỗi vòng lặp thực hiện số lượng hữu hạn lệnh: kiểm tra điều kiện, tính địa chỉ, đọc `A[i]`, cộng, gán và tăng `i`. Nếu các phép toán đều có giá hằng số theo mô hình, tổng thời gian là **`Θ(n)`**. Nếu đã có mảng đầu vào, vùng nhớ phụ cho biến `sum` và `i` là **`O(1)` từ máy**.

Hai giả định quan trọng đang được dùng:

1. Địa chỉ `A[i]` có thể tính và truy cập trực tiếp trong `O(1)`; giả định này đúng với mảng theo chỉ số trong RAM, không đúng cho thao tác đi tới phần tử thứ `i` bằng cách lần qua `i` nút của danh sách liên kết.
2. Phép cộng của `sum` là hằng số thời gian **nếu kết quả luôn nằm trong số từ máy cố định được phép**. Nếu yêu cầu tổng chính xác vượt khỏi một từ máy và sử dụng số nguyên độ dài tùy ý, phải tính thêm chi phí số học trên nhiều từ.

### 3.2. RAM chi phí đơn vị có thể quá mạnh nếu không giới hạn số

Một phiên bản RAM lý tưởng hóa cho phép một ô chứa số nguyên lớn tùy ý và vẫn cộng, nhân hoặc truy cập nó trong một bước. Nếu không kiểm soát độ lớn toán hạng, phân tích có thể che giấu việc xử lý hàng triệu bit sau chữ “`O(1)`”.

Hai cách thường dùng để diễn đạt chặt hơn là:

- **RAM chi phí theo độ dài biểu diễn:** phí của một phép toán phụ thuộc số bit cần xử lý; cách tính cụ thể thay đổi theo phép toán.
- **Word-RAM:** mỗi ô/thanh ghi chứa đúng một từ rộng `w` bit; chỉ các phép toán sơ cấp trên một số lượng hằng từ máy mới được tính `O(1)`.

Trong phân tích cấu trúc dữ liệu hiện đại, word-RAM thường gần trực giác về phần cứng thực tế hơn, nhưng vẫn là mô hình đơn giản hóa.

## 4. Word-RAM và giả định về kích thước từ máy `w`

Một **từ máy** là khối `w` bit có thể được đọc, ghi hoặc xử lý bởi một phép toán sơ cấp của mô hình. Số nguyên không dấu nằm trong khoảng `0` đến `2^w - 1` nếu dùng toàn bộ `w` bit để biểu diễn; kiểu số có dấu có phạm vi khác tùy quy ước biểu diễn.

Trong phân tích tiệm cận, `w` là một **tham số**, không nhất thiết luôn là hằng số 32 hoặc 64. CPU thực tế thường có từ 32/64 bit, nhưng mô hình lý thuyết cần xác định cách `w` liên hệ với kích thước đầu vào khi `n` tăng không giới hạn.

### 4.1. Địa chỉ ô nhớ cần đủ số bit

Nếu thuật toán phải đánh địa chỉ trực tiếp `M` ô nhớ phân biệt bằng một từ, phải có đủ mã địa chỉ:

```text
2^w >= M
hay w >= ⌈log₂ M⌉.
```

Nếu thuật toán sử dụng ít nhất `n` ô nhớ có địa chỉ phân biệt, thông thường cần **`w = Ω(log n)`**. Một giả định hay gặp là `w = Θ(log n)`, khi ta nghiên cứu đầu vào có kích thước đa thức theo `n`, số ô nhớ được đánh địa chỉ bằng một từ, và các khóa/địa chỉ cần thao tác cũng vừa trong số bit ấy. Không phải bài toán nào cũng cho phép chọn `w = Θ(log n)`: khóa có thể dài hơn đáng kể và phải lưu trên nhiều từ.

**Ví dụ:** để phân biệt một triệu địa chỉ, cần ít nhất `⌈log₂(1.000.000)⌉ = 20` bit. Một từ 64 bit đủ cho nhiều hơn số địa chỉ đó; nhưng không vì thế mà một bản ghi dài hàng nghìn bit tự nhiên trở thành dữ liệu “một từ”.

### 4.2. Khóa dài hơn một từ không còn chi phí nguyên thủy

Giả sử một số nguyên cần `B` bit và một từ có `w` bit. Chỉ để lưu hoặc đọc toàn bộ biểu diễn của số ấy đã cần **`Θ(⌈B/w⌉)` từ máy** trong biểu diễn thông thường. Phép cộng hai số `B` bit bằng cách truyền nhớ theo từng từ có chi phí `O(⌈B/w⌉)`. Phép nhân, chia hoặc so sánh có chi phí tùy thuật toán và đặc tính đầu vào; không nên mặc định mọi phép toán số lớn đều có giá một bước.

Tương tự:

- So sánh hai khóa nguyên nằm trọn trong một từ: `O(1)` theo word-RAM, nếu so sánh từ được mô hình hỗ trợ.
- So sánh từ điển hai chuỗi dài tối đa `L` ký tự: có thể phải kiểm tra `Θ(L)` ký tự trong trường hợp xấu với biểu diễn và bộ so sánh theo từng ký tự; không thể tự động thay bằng `O(1)`.
- Bản ghi gồm nhiều trường có thể có **khóa sắp xếp ngắn**: chi phí so sánh khóa và chi phí sao chép toàn bộ bản ghi là hai khoản khác nhau.
- Cấp phát hoặc sao chép `k` từ máy nói chung tốn `Ω(k)` thao tác nếu phải khởi tạo/di chuyển thực sự cả `k` từ; một lệnh “copy” ở mức thư viện không làm chi phí ấy biến mất.

### 4.3. Phạm vi khóa và phép toán số học

Giả sử khóa là số nguyên trong miền `{0, 1, ..., U-1}`:

- Muốn chứa mỗi khóa trong **một từ** cần `w >= ⌈log₂ U⌉`, nếu `U >= 2`.
- Muốn dùng khóa làm chỉ số mảng kích thước `U` phải đủ bộ nhớ và phải quy định tính địa chỉ hợp lệ.
- Nếu sử dụng số nguyên có thể vượt `w` bit, cần mô tả phép toán đa từ hoặc cơ chế kiểm tra tràn.
- Các phép nhân, dịch bit hay thao tác trên `w` bit chỉ được tính `O(1)` nếu thuộc tập lệnh sơ cấp đã giả định; dịch vượt phạm vi hoặc thao tác tạo kết quả nhiều từ cần được xử lý nhất quán.

**Không đồng nhất `U` với `n`:** `n` là số phần tử hiện có, còn `U` là kích thước miền khóa. Dữ liệu chứa 1.000 phần tử có thể dùng khóa 64 bit, tức miền tiềm năng cực lớn, nên một mảng đếm có `U` ô không khả thi chỉ vì `n` nhỏ.

### 4.4. Bộ nhớ theo từ máy và bộ nhớ theo byte

Một cấu trúc dùng `O(n)` từ máy cần khoảng `O(nw)` bit ở mức mô hình, với phần hệ số phụ thuộc cách mã hóa và con trỏ. Nếu `w` cố định trong một môi trường cụ thể, số byte có thể vẫn tỉ lệ tuyến tính với `n`; nhưng không được bỏ qua `w` khi nó là tham số tăng theo `n`.

Ví dụ, mảng một triệu số nguyên 64 bit cần **8.000.000 byte** (xấp xỉ 7,63 MiB) chỉ cho vùng chứa giá trị. Một cấu trúc danh sách liên kết còn cần ít nhất vùng lưu liên kết, và trong ứng dụng thật có thể phát sinh metadata cấp phát, căn chỉnh bộ nhớ hoặc phần dung lượng dự trữ.

## 5. Vì sao thuật toán số nguyên có thể vượt giới hạn so sánh?

Xét bài toán sắp tăng `n` khóa nguyên. Mô hình so sánh chỉ biết thứ tự giữa hai khóa, nhưng word-RAM có thể truy cập chữ số, thực hiện số học và dùng khóa/chữ số làm chỉ số trong mảng.

### 5.1. Counting sort: tận dụng miền khóa nhỏ

Nếu mọi khóa đều thuộc `0..U-1`, counting sort đếm số lần xuất hiện của từng giá trị, rồi dựng kết quả theo thứ tự:

```text
Input: [3, 0, 3, 1, 2], U = 4
Count:
  value: 0  1  2  3
  count: 1  1  1  2
Output: [0, 1, 2, 3, 3]
```

Với mảng đếm đủ lớn và cập nhật mỗi bộ đếm bằng phép toán một từ, thời gian **`O(n + U)`**, bộ nhớ phụ điển hình **`O(n + U)`** đối với biến thể tạo mảng đầu ra ổn định, hoặc **`O(U)`** cho biến thể chỉ sinh dãy khóa đã sắp mà không cần giữ các bản ghi. Nếu `U = O(n)`, thời gian là `O(n)`.

Không có mâu thuẫn với giới hạn `Ω(n log n)` của sắp xếp bằng so sánh: counting sort **đọc trực tiếp giá trị khóa để chỉ mục**, là thao tác mô hình so sánh không cho phép. Nếu `U` quá lớn, bộ nhớ và thời gian khởi tạo mảng đếm có thể khiến phương án này tệ hơn sắp xếp so sánh.

### 5.2. Radix sort: khai thác các chữ số của khóa

Radix sort phân tách khóa thành `d` chữ số trong cơ số `b`, xử lý theo từng chữ số bằng một phép sắp xếp ổn định như counting sort (đối với biến thể LSD). Khi một lượt tốn `O(n+b)`, tổng thời gian là:

```text
T(n, b, d) = O(d(n + b)).

Với khóa w bit, chọn mỗi chữ số r bit:
  b = 2^r
  d = ⌈w/r⌉
T = O(⌈w/r⌉ (n + 2^r)).
```

Chẳng hạn với khóa 32 bit và mỗi chữ số 8 bit, ta có `d = 4` lượt, `b = 256` giá trị chữ số. Công thức cho thấy thuận lợi khi số lượt và kích thước bảng đếm đều nhỏ. Với giả định word-RAM `w = Θ(log n)` và có thể chọn `b = Θ(n)` một cách phù hợp, số lượt có thể là hằng số, cho thời gian `O(n)` trên khóa nguyên nằm trong một từ và bộ nhớ phụ `O(n)`.

Điều kiện về `w`, biểu diễn khóa, phép truy cập chữ số và bộ nhớ phụ là thiết yếu. Không được diễn giải công thức thành “radix sort luôn tuyến tính với mọi số nguyên có độ dài bất kỳ”.

### 5.3. So sánh ba lựa chọn

| Thuật toán | Hành động quyết định thứ tự | Thời gian tiêu biểu | Điều kiện đáng chú ý |
| --- | --- | --- | --- |
| Merge sort | So sánh hai khóa | `O(n log n)` lần so sánh trong trường hợp xấu | Cần bộ so sánh nhất quán; khi so sánh khóa tốn `C`, thời gian so sánh có thể thành `O(Cn log n)` |
| Counting sort | Đọc giá trị khóa làm chỉ số đếm | `O(n+U)` | Miền nguyên hữu hạn nhỏ, có bộ nhớ `Θ(U)` cho đếm |
| Radix sort | Đọc chữ số của khóa qua nhiều lượt | `O(d(n+b))` | Cần xác định số chữ số `d`, cơ số `b` và cách sắp xếp mỗi lượt |

Những giới hạn trên là theo thao tác và giả định được nêu; cùng thuật toán có thể có chi phí khác khi biểu diễn khóa hoặc mô hình máy khác đi.

## 6. Tác động đến phân tích cấu trúc dữ liệu

Các mệnh đề quen thuộc về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hay đồ thị thường được trình bày trong word-RAM với con trỏ/chỉ số và khóa nguyên thủy vừa một từ, cùng các điều kiện bổ sung theo cấu trúc.

| Cấu trúc / thao tác | Chi phí thường được nêu | Giả định phải kiểm tra |
| --- | --- | --- |
| Mảng: `A[i]` | `O(1)` | Tính và truy cập địa chỉ bằng số thao tác từ máy hằng số; `i` hợp lệ và địa chỉ không tràn |
| Danh sách liên kết: tìm nút thứ `i` | `O(i)` | Mỗi lần đi theo liên kết tốn `O(1)`; không có chỉ mục truy cập trực tiếp |
| Stack dùng mảng động: `push` | `O(1)` **khấu hao** | Mảng tăng dung lượng theo chính sách phù hợp; một lần cấp phát lại có thể tốn `O(n)` |
| Queue dùng mảng vòng: `enqueue/dequeue` | `O(1)`, thường khấu hao nếu có mở rộng | Chỉ số đầu/cuối và phép tính modulo hoặc cách xử lý vòng là hằng số trên từ máy |
| Map/Set dùng bảng băm: tìm/thêm/xóa | Thường `O(1)` **kỳ vọng hoặc trung bình** | Hàm băm có chi phí phù hợp; phân bố băm và hệ số tải được kiểm soát; va chạm xấu có thể tốn `O(n)` |
| Map/Set dùng cây tìm kiếm cân bằng | `O(log n)` phép so sánh | Cây giữ cân bằng; mỗi bước cập nhật con trỏ `O(1)`; khóa so sánh được với chi phí đã giả định |
| Priority queue dùng heap nhị phân: thêm/lấy min | `O(log n)` lần so sánh và hoán đổi | Heap được giữ bất biến; truy cập mảng và so sánh ưu tiên là hằng số |
| Đồ thị dùng danh sách kề: duyệt toàn bộ | `O(V+E)` | Danh sách kề có thể duyệt tuần tự; mỗi đỉnh/cạnh là đơn vị biểu diễn kích thước phù hợp |
| Đồ thị dùng ma trận kề: kiểm tra cạnh | `O(1)` | Biểu diễn trực tiếp ma trận `V × V`; tính địa chỉ ô trong thời gian hằng số; bộ nhớ `Θ(V²)` ô |

**Ví dụ với khóa chuỗi:** một cây tìm kiếm cân bằng có chiều cao `O(log n)` nên thao tác tìm thực hiện `O(log n)` phép so sánh khóa. Nếu một so sánh từ điển có chi phí trường hợp xấu `O(L)` với chuỗi dài tối đa `L` ký tự, thời gian tìm theo cách triển khai so sánh từng ký tự có thể là **`O(L log n)`**. Gọi trực tiếp thời gian là `O(log n)` mà không nói đơn vị đang đếm sẽ che giấu chi phí xử lý chuỗi.

**Ví dụ với bảng băm:** nếu khóa là chuỗi dài `L`, riêng việc tính mã băm từ đầu có thể cần `Θ(L)` ký tự (trong thiết kế thông thường). Kể cả khi số lần tra ô là hằng số kỳ vọng, thời gian tra cứu còn chịu chi phí băm và so sánh khóa; một giá trị băm đã lưu sẵn có thể thay đổi khoản chi phí ấy.

**Ví dụ với đồ thị:** biểu diễn ma trận kề cho phép truy vấn có cạnh giữa hai đỉnh trong `O(1)`, nhưng dùng `Θ(V²)` ô. Khi `E` nhỏ hơn nhiều so với `V²`, danh sách kề có thể tiết kiệm bộ nhớ rõ rệt. So sánh này dùng `V`, `E` làm số đỉnh và cạnh; nếu mỗi trọng số cạnh là số nguyên dài tùy ý, cần bổ sung chi phí lưu và xử lý trọng số.

## 7. Cách viết một tuyên bố chi phí không mơ hồ

Khi đặc tả hoặc đánh giá một cấu trúc dữ liệu, nên ghi được đầy đủ:

1. **Kích thước đầu vào:** ví dụ `n` phần tử, `V` đỉnh, `E` cạnh, `L` ký tự/khóa, `U` giá trị trong miền khóa.
2. **Mô hình:** mô hình so sánh, unit-cost RAM hay word-RAM; phép nào được tính một bước.
3. **Độ rộng từ `w`:** một khóa và địa chỉ có vừa trong một từ hay không; nếu không, biểu diễn và chi phí đa từ là gì.
4. **Kiểu bảo đảm:** worst-case, expected, average-case hay amortized; nếu kỳ vọng thì theo nguồn ngẫu nhiên nào, nếu trung bình thì theo phân bố nào.
5. **Chi phí thời gian và bộ nhớ:** tính bộ nhớ phụ hay tổng bộ nhớ, tính theo số từ, bit hay byte; dữ liệu đầu vào có được tính không.

Thay vì chỉ viết “bảng băm tìm kiếm `O(1)`”, một phát biểu hữu ích hơn là:

> Với `n` khóa vừa một từ máy, hàm băm có chi phí `O(1)`, chiến lược giải quyết va chạm và duy trì hệ số tải phù hợp, một phép tra cứu có thể đạt `O(1)` thời gian kỳ vọng theo mô hình word-RAM. Trong tình huống va chạm bất lợi, chi phí có thể tăng đến `O(n)`, tùy cách cài đặt.

Thay vì “sắp xếp không thể nhanh hơn `n log n`”, hãy viết:

> Với `n` khóa đôi một phân biệt mà thuật toán chỉ được xác định thứ tự bằng so sánh giữa cặp khóa, mọi thuật toán sắp xếp đúng trên mọi hoán vị cần `Ω(n log n)` phép so sánh trong trường hợp xấu.

### 7.1. Sai lầm phổ biến và cách sửa

| Phát biểu thiếu điều kiện | Bổ sung cần thiết |
| --- | --- |
| “Một phép toán số học luôn `O(1)`.” | Chỉ khi toán hạng vừa số từ hằng và phép toán thuộc tập lệnh sơ cấp; số lớn cần xét số bit. |
| “Cứ có `n` phần tử thì đầu vào dài `n`.” | Mỗi phần tử có thể dài `L` bit/ký tự; tổng dữ liệu có thể tăng theo `nL`. |
| “Sắp xếp `Ω(n log n)` trong mọi trường hợp.” | Đó là giới hạn dưới của mô hình so sánh cho bài toán tổng quát, không cấm counting/radix sort. |
| “Tìm nhị phân trên danh sách liên kết là `O(log n)` thời gian.” | `O(log n)` lần so sánh không bảo đảm `O(log n)` thời gian nếu tìm vị trí giữa cần lần theo liên kết. |
| “Bảng băm luôn `O(1)`.” | Cần nêu kỳ vọng/trung bình, chi phí băm và trường hợp va chạm xấu. |
| “`O(n)` từ máy nghĩa là `O(n)` bit.” | Khi `w` thay đổi, `n` từ tương ứng `Θ(nw)` bit với biểu diễn chuẩn. |
| “Máy 64 bit làm được mọi phép tính một bước.” | Chỉ đúng cho một tập phép toán với đối số đủ nhỏ; số nguyên/khóa nhiều từ có chi phí khác. |

## 8. Bài tập vận dụng

**Bài 1 — Giới hạn dưới.** Có `n` bản ghi mang khóa phân biệt, bạn chỉ được gọi bộ so sánh `compare(a,b)` để xác định thứ tự. Vì sao không thể bảo đảm sắp xếp mọi đầu vào trong `O(n)` phép so sánh? Nếu mỗi lần so sánh tốn `Θ(L)` trong trường hợp xấu, cần bổ sung biến gì khi ước lượng thời gian?

**Bài 2 — Địa chỉ và từ máy.** Một chương trình cần đánh địa chỉ trực tiếp khoảng `2²⁴` ô nhớ. Độ rộng từ tối thiểu để mã hóa mọi địa chỉ là bao nhiêu bit? Nếu mỗi khóa cần `256` bit và từ rộng `64` bit, một khóa cần ít nhất bao nhiêu từ để lưu đủ bit?

**Bài 3 — Chọn thuật toán sắp xếp.** Bạn có `n = 100.000` số nguyên trong miền `0..999`. So sánh điều kiện áp dụng và độ phức tạp của merge sort với counting sort. Nếu thay miền thành `0..2⁶⁴-1`, nhận xét nào thay đổi?

**Bài 4 — Tìm kiếm khóa chuỗi.** Cây cân bằng chứa `n` khóa; mỗi phép so sánh chuỗi dài tối đa `L` có thể cần `O(L)` bước. Hãy nêu giới hạn trên theo `n` và `L` cho một lần tìm theo triển khai so sánh từng ký tự. Vì sao số lần so sánh và thời gian không đồng nhất?

**Bài 5 — Kiểm tra giả định.** Phân tích sau có gì thiếu: “`sum` lần lượt cộng `n` số nguyên dài tùy ý, mỗi phép cộng `O(1)` nên tổng `O(n)`”? Hãy nêu một mô hình mà cách đếm này cần sửa.

<details>
<summary>Gợi ý đáp án</summary>

1. Với `n` khóa phân biệt có `n!` thứ tự khả dĩ; cây quyết định nhị phân của thuật toán cần ít nhất `n!` lá, dẫn đến chiều cao `Ω(log(n!)) = Ω(n log n)`. Cần nêu độ dài khóa `L`; chi phí một lần so sánh không nhất thiết hằng số.
2. Cần ít nhất `24` bit cho các địa chỉ `0..2²⁴-1`. Mỗi khóa 256 bit cần ít nhất `⌈256/64⌉ = 4` từ để lưu đầy đủ bit.
3. Merge sort tốn `O(n log n)` phép so sánh. Counting sort dùng `O(n+1000) = O(n)` thời gian nếu chỉ mục mảng và bộ đếm có chi phí hằng số, với bộ nhớ mảng đếm kích thước 1000. Miền `2⁶⁴` giá trị làm mảng đếm trực tiếp quá lớn trong thực tế; tính khả thi của counting sort thay đổi, dù khóa vẫn có thể vừa trong từ 64 bit.
4. Có `O(log n)` lần so sánh nên chi phí thời gian trường hợp xấu theo cận trên là `O(L log n)` trong triển khai đã mô tả. Mỗi lần so sánh có thể phải quét nhiều ký tự.
5. Nếu phép cộng chính xác trên số nguyên có độ dài thay đổi, tổng trung gian có thể cần nhiều từ. Trong word-RAM, cộng hai số dài `B` bit thường cần `O(⌈B/w⌉)` thao tác theo cách truyền nhớ; không được đếm mọi phép cộng số lớn là một bước.

</details>

## 9. Ghi nhớ

**Độ phức tạp chỉ có ý nghĩa sau khi chỉ rõ mô hình và đơn vị chi phí.** Mô hình so sánh giới hạn thông tin về thứ tự khóa, từ đó dẫn đến giới hạn dưới `Ω(n log n)` cho sắp xếp tổng quát bằng so sánh. RAM đếm lệnh sơ cấp và truy cập bộ nhớ theo địa chỉ; word-RAM bổ sung giới hạn từ máy `w` bit, giúp làm rõ lúc nào phép toán là `O(1)` và khi nào phải xử lý nhiều từ.

Khi lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hoặc biểu diễn đồ thị, hãy luôn hỏi: **phép toán nào được đếm, khóa dài bao nhiêu, địa chỉ có vừa trong một từ, và kết luận thời gian/bộ nhớ đúng theo kiểu bảo đảm nào?** Các giả định ấy là một phần của đặc tả chi phí, không phải chú thích tùy ý.
