# Chuyển phát biểu thành mô hình đầu vào, đầu ra và điều kiện hợp lệ

Đề lập trình thi đấu thường mô tả một câu chuyện: chọn công việc, giao hàng, đi qua các thành phố hoặc xử lý một dãy yêu cầu. Máy chấm không đánh giá mức độ hiểu câu chuyện; nó nhận một chương trình đọc dữ liệu và tạo kết quả theo một hợp đồng cụ thể.

Bước phân tích đầu tiên là viết lại hợp đồng đó bằng những đối tượng và điều kiện có thể kiểm tra. Trước khi chọn thuật toán, bạn cần biết **đầu vào nào hợp lệ, kết quả biểu diễn điều gì, khi nào một kết quả được chấp nhận và phải chọn kết quả nào nếu có nhiều khả năng**.

Một mô hình sai có thể dẫn tới chương trình chạy nhanh, không lỗi cú pháp và vẫn bị Wrong Answer. Chẳng hạn, tìm một tập phần tử bất kỳ khác với tìm một đoạn liên tiếp; “không vượt quá” khác với “nhỏ hơn”; tìm một phương án hợp lệ khác với tìm phương án tốt nhất.

Sau bài học, bạn cần có khả năng:

- Tách câu chuyện thành dữ liệu, đối tượng cần tìm và quan hệ giữa chúng.
- Phân biệt miền đầu vào với điều kiện của một đáp án hợp lệ.
- Viết rõ mục tiêu tối ưu, cách xử lý hòa và trường hợp không có đáp án.
- Chuyển mô hình sang chỉ số, kiểu dữ liệu và quy tắc đọc, xuất của chương trình.
- Tạo ca nhỏ để phát hiện cách hiểu sai trước khi cài đặt thuật toán chính.

## 1. Hợp đồng của bài toán gồm những gì?

Có thể tổ chức mô hình thành năm phần:

| Phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Miền đầu vào | Dữ liệu gồm gì và được bảo đảm điều gì? | Có `n` số nguyên không âm; `1 ≤ n ≤ 200 000` |
| Đối tượng cần tìm | Một ứng viên đáp án có hình dạng gì? | Một cặp chỉ số `(l,r)` biểu diễn đoạn liên tiếp |
| Điều kiện hợp lệ | Ứng viên nào được phép chọn? | `1 ≤ l ≤ r ≤ n` và tổng đoạn không vượt ngân sách |
| Mục tiêu và quy tắc hòa | Trong các ứng viên hợp lệ, chọn ứng viên nào? | Độ dài lớn nhất; nếu hòa thì chọn `l` nhỏ nhất |
| Biểu diễn đầu ra | In thông tin gì, theo định dạng nào? | In `l r`; nếu không có đoạn thì in `0 0` |

Kích thước tối đa, thời gian và bộ nhớ còn giúp chọn thuật toán khả thi. Tuy nhiên, độ phức tạp không thay thế được việc xác định đúng yêu cầu. Một thuật toán `O(n)` giải bài “tổng nhỏ nhất” không thể dùng làm lời giải cho bài “độ dài lớn nhất” chỉ vì chạy đủ nhanh.

### 1.1. Tách điều được cho và điều phải tìm

Câu “dãy gồm các số không âm” là **tiền điều kiện của đầu vào**. Chương trình thi thường được quyền dựa vào bảo đảm này; không cần tự phát minh cách xử lý số âm nếu đề không cho phép chúng.

Câu “đoạn được chọn có tổng không vượt ngân sách” là **điều kiện của đáp án**. Không phải mọi đoạn của đầu vào đều thỏa điều kiện này.

Câu “chọn đoạn dài nhất” là **mục tiêu tối ưu**. Tìm được một đoạn hợp lệ chưa hoàn thành nhiệm vụ.

Câu “nếu không có đoạn thì in `0 0`” là **quy tắc biểu diễn trường hợp đặc biệt**. Nó không biến cặp chỉ số `(0,0)` thành một đoạn thông thường trong dãy đánh số từ 1.

### 1.2. Đầu ra có thể không phải là toàn bộ đối tượng

Đề có thể yêu cầu:

- Chỉ in giá trị tối ưu.
- In một phương án đạt giá trị tối ưu.
- In cả giá trị và phương án.
- Đếm số phương án.
- Trả lời có tồn tại phương án hay không.

Đây là các nhiệm vụ khác nhau. Với cùng một bài chọn đường đi, “độ dài đường ngắn nhất”, “một đường ngắn nhất” và “số đường ngắn nhất” có mô hình đầu ra khác nhau.

Nếu đề cho phép in bất kỳ phương án đúng nào, đáp án của bạn có thể khác ví dụ mẫu mà vẫn hợp lệ. Nếu đề quy định cách xử lý hòa, bạn phải tuân theo; không thể chọn tùy ý.

## 2. Quy trình chuyển câu chuyện thành mô hình

### 2.1. Liệt kê đối tượng và thuộc tính

Tìm các danh từ mang dữ liệu: phần tử, công việc, thành phố, cạnh, yêu cầu, truy vấn, vị trí, thời điểm. Với mỗi đối tượng, ghi thuộc tính có trong đầu vào.

Ví dụ:

| Câu chuyện | Đối tượng toán học có thể dùng |
|---|---|
| Chi phí của các ngày liên tiếp | Dãy số theo thứ tự ngày |
| Thành phố và đường nối | Tập đỉnh và tập cạnh |
| Thời gian bắt đầu, kết thúc công việc | Các khoảng thời gian |
| Thực hiện nhiều lệnh cập nhật và hỏi | Một trạng thái thay đổi theo thứ tự thao tác |

Đây mới là bước biểu diễn. Không phải cứ có thành phố là cần tìm đường ngắn nhất, cũng không phải cứ có dãy là cần sắp xếp.

Phải giữ lại những đặc điểm có ý nghĩa: thứ tự, hướng, số lần xuất hiện, quan hệ kề nhau và trạng thái qua thời gian. Loại bỏ một đặc điểm chưa được chứng minh là không cần có thể làm đổi bài toán.

### 2.2. Viết miền giá trị và các bảo đảm

Một bảng biến ngắn nên có:

- Tên biến và ý nghĩa.
- Kiểu đối tượng: số nguyên, chuỗi, dãy hay quan hệ.
- Giới hạn số lượng.
- Giới hạn giá trị.
- Các bảo đảm như đã sắp xếp, đôi một khác nhau hoặc có ít nhất một đáp án.

Đừng biến điều chỉ xuất hiện trong mẫu thành bảo đảm chung. Mẫu không có số 0 không có nghĩa số 0 bị cấm. Các đỉnh trong mẫu được đánh số tăng dần không có nghĩa cạnh đầu vào đã được sắp xếp.

### 2.3. Định nghĩa một ứng viên đáp án

Trước khi nói ứng viên tốt hay xấu, hãy xác định nó là gì:

- Một phần tử: chỉ số `i`.
- Một đoạn liên tiếp: cặp `(l,r)`.
- Một tập con: tập các chỉ số được chọn.
- Một cách gán: giá trị gán cho từng đối tượng.
- Một đường đi: dãy đỉnh hoặc cạnh có quan hệ nối tiếp.
- Một lịch thực hiện: thứ tự các công việc cùng thời điểm thực hiện nếu đề yêu cầu.

Việc này làm rõ không gian tìm kiếm và ngăn các phép biến đổi thiếu cơ sở. Nếu đáp án là đoạn của dãy ban đầu, sắp xếp dãy trước khi chọn sẽ thay đổi quan hệ liên tiếp.

### 2.4. Viết điều kiện hợp lệ thành các mệnh đề riêng

Tách từng yêu cầu để có thể kiểm tra độc lập. Ví dụ, một tập công việc có thể phải đồng thời:

1. Chỉ chứa công việc thuộc đầu vào.
2. Không chọn lặp cùng một công việc.
3. Không có hai công việc chồng lấn.
4. Không vượt một giới hạn tổng tài nguyên.

Dùng “và” khi tất cả điều kiện phải cùng đúng. Dùng “hoặc” khi chỉ cần một trong các điều kiện. Đọc nhầm liên kết logic có thể biến miền nghiệm thành một tập hoàn toàn khác.

Các lượng từ cũng quan trọng. “Mỗi đỉnh có ít nhất một hàng xóm” khác với “tồn tại một đỉnh có ít nhất một hàng xóm”. “Mọi cặp được chọn không xung đột” khác với “tồn tại hai phần tử không xung đột”.

### 2.5. Viết mục tiêu sau khi đã có miền nghiệm

Nếu cần tối ưu, xác định hàm mục tiêu và chiều tối ưu:

```text
Trong các ứng viên hợp lệ,
tối đa hóa / tối thiểu hóa một giá trị cụ thể.
```

Nếu có ưu tiên thứ hai, ghi thứ tự rõ. “Tối đa số lượng rồi tối thiểu chi phí” không giống “tối thiểu chi phí rồi tối đa số lượng”. Không gộp chúng thành một phép cộng tùy ý nếu chưa chứng minh phép gộp giữ đúng thứ tự ưu tiên.

Cuối cùng, ghi trường hợp miền nghiệm rỗng. Nếu đề không nói rõ trong khi trường hợp ấy có thể xảy ra, cần tìm phần bảo đảm hoặc yêu cầu làm rõ, không tự chọn `-1`, `0` hay một dòng trống.

## 3. Ví dụ đầy đủ: chọn một đoạn ngày theo ngân sách

### 3.1. Phát biểu minh họa

Có `n` ngày, đánh số từ 1 đến `n`. Ngày thứ `i` có chi phí `aᵢ`, là một số nguyên không âm. Bạn có ngân sách `B` và muốn chọn **một đoạn ngày liên tiếp không rỗng** sao cho tổng chi phí không vượt `B`.

Hãy chọn đoạn có nhiều ngày nhất. Nếu có nhiều đoạn cùng đạt độ dài lớn nhất, chọn đoạn có ngày bắt đầu nhỏ nhất. In chỉ số ngày đầu và ngày cuối của đoạn. Nếu không tồn tại đoạn không rỗng nào phù hợp, in `0 0`.

Giới hạn dùng cho ví dụ:

- `1 ≤ n ≤ 200 000`.
- `0 ≤ aᵢ ≤ 10⁹`.
- `0 ≤ B ≤ 10¹⁴`.
- Đầu vào chứa đúng một bộ dữ liệu.
- Các số nguyên được phân cách bằng khoảng trắng.

Định dạng thường trình bày như sau:

```text
n B
a1 a2 ... an
```

Đầu ra:

```text
l r
```

Các chữ `n`, `B`, `a1`, `l`, `r` mô tả trường dữ liệu; chương trình không in các nhãn ấy. Các nhãn `Input` và `Output` trong ví dụ cũng không thuộc dữ liệu thực tế.

### 3.2. Bảng biến và miền đầu vào

| Ký hiệu | Ý nghĩa | Miền giá trị |
|---|---|---|
| `n` | Số ngày | Số nguyên từ 1 đến 200 000 |
| `aᵢ` | Chi phí ngày thứ `i` | Số nguyên từ 0 đến `10⁹` |
| `B` | Ngân sách | Số nguyên từ 0 đến `10¹⁴` |
| `l,r` | Hai đầu đoạn được chọn | Chỉ số từ 1 đến `n`, nếu có đáp án |

Không có quyền bỏ một ngày nằm giữa hai đầu đoạn. Hai ngày có cùng chi phí vẫn là hai vị trí khác nhau. Thứ tự ngày là dữ liệu có ý nghĩa.

### 3.3. Mô hình ứng viên và tính hợp lệ

Một ứng viên thông thường là cặp chỉ số `(l,r)`. Cặp này hợp lệ khi:

```text
1 ≤ l ≤ r ≤ n
và
a[l] + a[l+1] + ... + a[r] ≤ B
```

Độ dài và tổng chi phí là hai đại lượng khác nhau:

```text
length(l,r) = r - l + 1
cost(l,r)   = a[l] + a[l+1] + ... + a[r]
```

Điều kiện hợp lệ sử dụng `cost`; mục tiêu tối ưu sử dụng `length`.

Có thể viết tập ứng viên hợp lệ:

```text
F = {(l,r) | 1 ≤ l ≤ r ≤ n và cost(l,r) ≤ B}
```

Nếu `F` không rỗng, đáp án `(l*,r*)` phải thỏa:

1. `(l*,r*)` thuộc `F`.
2. `length(l*,r*)` lớn nhất trong `F`.
3. Trong các cặp đạt độ dài đó, `l*` nhỏ nhất.

Khi `l*` và độ dài đã cố định, `r* = l* + length - 1` cũng được xác định. Đề này vì vậy cho một kết quả duy nhất sau quy tắc hòa.

Nếu `F` rỗng, đầu ra là cặp đặc biệt `(0,0)`. Không thay nó bằng đoạn rỗng tùy ý hoặc coi ngày 0 là một phần tử của dãy.

### 3.4. Phân tích ví dụ bằng mô hình

```text
Input
9 5
2 0 1 2 6 0 2 1 2

Output
1 4
```

Xét một số ứng viên:

| Ứng viên | Dãy chi phí | Tổng | Độ dài | Đánh giá |
|---|---|---:|---:|---|
| `(1,4)` | `2,0,1,2` | 5 | 4 | Hợp lệ |
| `(6,9)` | `0,2,1,2` | 5 | 4 | Hợp lệ |
| `(2,5)` | `0,1,2,6` | 9 | 4 | Vượt ngân sách |
| `(2,4)` | `0,1,2` | 3 | 3 | Hợp lệ nhưng ngắn hơn |
| `(5,5)` | `6` | 6 | 1 | Vượt ngân sách |

Ngày 5 có chi phí 6, lớn hơn ngân sách 5. Vì mọi chi phí không âm, bất kỳ đoạn nào chứa ngày này đều không hợp lệ. Các đoạn hợp lệ chỉ nằm trong các ngày 1–4 hoặc 6–9, nên độ dài lớn nhất không thể vượt 4.

Cả `(1,4)` và `(6,9)` đạt độ dài 4. Quy tắc hòa yêu cầu chọn `(1,4)` vì ngày bắt đầu 1 nhỏ hơn 6.

Không được chọn tất cả các ngày trừ ngày 5 rồi trả lời độ dài 8. Đó là một tập ngày có khoảng trống, không phải một đoạn liên tiếp.

### 3.5. Kiểm tra trường hợp không có đáp án

Với:

```text
Input
3 2
3 4 5

Output
0 0
```

Mỗi ngày riêng lẻ đã có chi phí lớn hơn 2. Vì không có số âm để giảm tổng khi thêm ngày, mọi đoạn không rỗng đều vượt ngân sách.

Ngược lại, ngân sách bằng 0 không tự động dẫn đến `0 0`:

```text
Input
4 0
1 0 0 2

Output
2 3
```

Hai ngày liên tiếp có chi phí 0 tạo thành một đoạn không rỗng hợp lệ. Đây là lý do phải đọc cả miền giá trị `aᵢ` và quy tắc cho phép đoạn không rỗng.

## 4. Các từ dễ làm đổi bài toán

### 4.1. Liên tiếp, dãy con và tập con

Thuật ngữ có thể được diễn đạt khác nhau giữa các đề, nên cần đọc định nghĩa cụ thể. Những khái niệm thường gặp là:

| Đối tượng | Giữ thứ tự ban đầu? | Được bỏ phần tử ở giữa? |
|---|---|---|
| Đoạn liên tiếp | Có | Không |
| Dãy con theo thứ tự | Có | Có |
| Tập các chỉ số được chọn | Quan hệ thứ tự thường không phải phần của tập | Có |

Ví dụ, với dãy `4,1,4`, việc chọn hai vị trí đầu và cuối không tạo ra đoạn liên tiếp gồm hai phần tử. Nếu chọn đoạn từ vị trí 1 đến 3 thì phần tử ở vị trí 2 bắt buộc có mặt.

Trong bài ngân sách, không sắp xếp chi phí để lấy những ngày rẻ nhất. Thao tác đó bỏ mất quan hệ ngày liên tiếp của đầu vào.

### 4.2. Không vượt, nhỏ hơn, ít nhất và đúng bằng

| Cụm từ | Mô hình điều kiện |
|---|---|
| Không vượt `B` | `value ≤ B` |
| Nhỏ hơn `B` | `value < B` |
| Ít nhất `k` | `value ≥ k` |
| Lớn hơn `k` | `value > k` |
| Đúng `k` | `value = k` |

Ca có giá trị đúng bằng ngưỡng giúp phân biệt `<` và `≤`. Với ví dụ chính, tổng của `(1,4)` bằng đúng 5 nên phải được chấp nhận.

“Chọn không quá `k` phần tử” cũng khác “chọn đúng `k` phần tử”. Nếu không có đủ phần tử phù hợp, hai phát biểu có thể có cách xử lý khác nhau.

### 4.3. Phần tử và giá trị phân biệt

Dãy `2,2,2` có ba phần tử, nhưng chỉ có một giá trị phân biệt. Nếu đề đếm cách chọn theo vị trí, ba lần xuất hiện có thể tạo ra những lựa chọn khác nhau. Nếu đề yêu cầu đếm giá trị phân biệt, các lần xuất hiện được gộp theo một quan hệ khác.

Trong bài ngân sách, độ dài đoạn đếm số ngày, kể cả ngày có chi phí trùng nhau hoặc bằng 0. Không được chuyển dãy sang tập giá trị rồi giải.

### 4.4. Một lần dùng, nhiều lần dùng và thứ tự thao tác

Các câu hỏi cần ghi rõ gồm:

- Mỗi đối tượng được dùng tối đa một lần hay có thể tái sử dụng?
- Một thao tác làm thay đổi dữ liệu cho các truy vấn sau hay chỉ dùng tạm?
- Mỗi bộ dữ liệu bắt đầu từ trạng thái mới hay tiếp tục trạng thái trước?
- Kết quả được hỏi trước hay sau thao tác cập nhật vừa mô tả?

Với bài có thao tác, đầu vào là một chuỗi sự kiện có thứ tự. Chỉ mô tả tập các thao tác mà bỏ thứ tự có thể làm mất kết quả đúng.

### 4.5. Trường hợp được bảo đảm và trường hợp phải xử lý

Nếu đề bảo đảm có đáp án, mô hình có thể dựa vào bảo đảm đó. Nếu không có bảo đảm, phải xác định đầu ra khi không tồn tại lời giải.

Nếu đề bảo đảm đồ thị liên thông, không cần giải bài tổng quát cho mọi đồ thị không liên thông. Nếu đề chỉ cho một ví dụ liên thông, đó chưa phải bảo đảm.

Các bảo đảm là một phần của miền đầu vào; thuật toán có thể cần chúng để đúng hoặc để đạt độ phức tạp mong muốn. Khi viết lại mô hình, không bỏ sót chúng và không tự bổ sung bảo đảm thuận tiện cho thuật toán mình muốn dùng.

## 5. Từ mô hình sang biểu diễn trong chương trình

### 5.1. Chỉ số toán học và chỉ số trong mảng

Ví dụ dùng chỉ số từ 1 vì đó là cách đầu ra được yêu cầu. Chương trình có thể lưu mảng từ 0, nhưng phải có quy tắc chuyển đổi rõ.

| Mô tả của đề | Biểu diễn mảng từ 0 |
|---|---|
| Ngày thứ `i` | `a[i - 1]` |
| Đoạn đóng `[l,r]` | Các chỉ số `l-1` đến `r-1` |
| Độ dài đoạn | `r-l+1` ở chỉ số của đề |
| Cặp chỉ số nội bộ `(left,right)` | In `left+1` và `right+1` |

Nếu chương trình dùng đoạn nửa mở `[left,right)`, độ dài là `right-left`; phần tử cuối có chỉ số `right-1`. Khi `left` và `right` là chỉ số từ 0, đoạn không rỗng này được in theo quy ước của đề là `left+1` và `right`.

Không trộn công thức của đoạn đóng với công thức của đoạn nửa mở. Hãy ghi ý nghĩa hai đầu mút ngay khi khai báo hoặc thiết kế vòng lặp.

### 5.2. Kiểu dữ liệu theo giá trị trung gian

Từng chi phí không vượt `10⁹`, nhưng tổng cả dãy có thể đạt:

```text
200 000 × 1 000 000 000 = 200 000 000 000 000 = 2 × 10¹⁴
```

Tổng này không chứa được trong số nguyên có dấu 32 bit. Trong C++ trên môi trường thi thông dụng, `long long` phù hợp cho ngân sách và tổng của ví dụ. Chỉ số và độ dài tối đa là 200 000 nên có thể dùng `int` trong môi trường đó.

Một biểu thức cũng cần được tính bằng kiểu đủ rộng, không chỉ biến nhận kết quả. Ví dụ, nếu tính giới hạn từ các số nguyên 32 bit, phải đưa phép nhân sang kiểu rộng trước khi nhân.

Các ràng buộc về số còn có thể cho biết cần số thực, số nguyên lớn hoặc kết quả theo mô đun. Nếu đề yêu cầu in kết quả theo mô đun, cần xác định đại lượng nào được lấy mô đun. Không tự lấy mô đun một chi phí đang dùng để so sánh ngưỡng, vì phép biến đổi đó nói chung không giữ thứ tự lớn nhỏ.

### 5.3. Đọc đúng cấu trúc bộ dữ liệu

Đề minh họa có đúng một bộ dữ liệu. Số đầu tiên là `n`, không phải số bộ kiểm thử `t`.

Với đầu vào số nguyên phân cách bằng khoảng trắng như đã quy định, chương trình không cần phụ thuộc vào việc toàn bộ dãy nằm trên một dòng. Tuy nhiên, không áp dụng thói quen này tùy tiện cho dữ liệu văn bản: một dòng có thể là một chuỗi chứa khoảng trắng nếu đề định nghĩa như vậy.

Các dạng “có `t` bộ”, “đọc đến hết tệp” và “đọc đến một giá trị kết thúc” là ba hợp đồng khác nhau. Chỉ dùng dạng mà đề yêu cầu. Nếu có nhiều bộ độc lập, phải xác định biến và cấu trúc dữ liệu nào cần khởi tạo lại ở đầu mỗi bộ.

### 5.4. Xuất đúng thông tin, đúng phạm vi

Bài ngân sách cần in hai đầu mút, không chỉ in độ dài hay tổng chi phí. Không in lời nhắc nhập dữ liệu hoặc chú thích giải thích đáp án.

Nếu không có đoạn, in đúng `0 0`. Không in chỉ số đã cộng 1 từ một cặp biến nội bộ chưa có đáp án, vì điều đó có thể vô tình thành `1 1`.

Nên biểu diễn trạng thái “chưa có đáp án” rõ ràng. Chẳng hạn, lưu độ dài tốt nhất bằng 0, và chỉ chuyển chỉ số nội bộ sang chỉ số đầu ra sau khi biết đã tìm được đoạn không rỗng.

## 6. Dùng mô hình để viết lời giải đối chứng nhỏ

Trước khi có thuật toán đủ nhanh, có thể viết một chương trình phản ánh trực tiếp định nghĩa. Với bài ngân sách, liệt kê mọi cặp `l ≤ r`, tính tổng và so sánh mục tiêu là một cách làm như vậy.

Đoạn Python sau dùng chỉ số từ 0 bên trong và trả về chỉ số từ 1 theo đề:

```python
def reference(a, budget):
    best_length = 0
    best_left = 0
    best_right = 0

    for left in range(len(a)):
        total = 0
        for right in range(left, len(a)):
            total += a[right]
            if total <= budget:
                length = right - left + 1
                candidate_left = left + 1
                if (length > best_length or
                    (length == best_length and
                     candidate_left < best_left)):
                    best_length = length
                    best_left = candidate_left
                    best_right = right + 1

    return best_left, best_right
```

Đây là **lời giải đối chứng cho dữ liệu nhỏ**, không phải lời giải để nộp với `n = 200 000`:

- Hai vòng lặp xét mọi đoạn không rỗng, không bỏ sót ứng viên.
- `total` cộng dần đúng chi phí của đoạn đang xét.
- `total <= budget` thể hiện điều kiện hợp lệ.
- So sánh độ dài rồi chỉ số trái thể hiện đúng mục tiêu và quy tắc hòa.
- Nếu không có đoạn hợp lệ, hai giá trị trả về vẫn là `0,0`.
- Thời gian là `O(n²)`, bộ nhớ phụ ngoài dãy đầu vào là `O(1)`.

Tại `n = 200 000`, số đoạn là `n(n+1)/2 = 20 000 100 000`, nên cách duyệt này không phù hợp với giới hạn thi thông thường. Dùng nó cho `n` nhỏ, chẳng hạn vài chục phần tử, để đối chiếu một thuật toán tốt hơn.

Đặc biệt, lời giải đối chứng không cần sao chép cách tối ưu hóa của lời giải chính. Mục tiêu là thể hiện định nghĩa thật rõ để hai chương trình ít có khả năng cùng mắc một lỗi ý tưởng.

## 7. Tạo ca kiểm thử để kiểm tra cách hiểu

### 7.1. Mỗi ca nhằm vào một điều khoản

Các dòng sau là các ca độc lập của bài ngân sách:

| Dãy `a` | `B` | Đầu ra đúng | Cách hiểu được kiểm tra |
|---|---:|---|---|
| `[5]` | 5 | `1 1` | Tổng bằng ngân sách vẫn hợp lệ |
| `[5]` | 4 | `0 0` | Có thể không có đoạn hợp lệ |
| `[0]` | 0 | `1 1` | Đoạn không rỗng có tổng 0 |
| `[0,0,0]` | 0 | `1 3` | Đếm ngày, không đếm giá trị phân biệt |
| `[2,9,2]` | 4 | `1 1` | Không được bỏ ngày ở giữa; hòa chọn trái nhất |
| `[1,1,1]` | 2 | `1 2` | Chọn dài nhất rồi xử lý hòa |
| `[3,1,1]` | 3 | `2 3` | Ưu tiên độ dài, không ưu tiên bắt đầu sớm trước |
| `[1,2,3]` | 10 | `1 3` | Có thể chọn toàn dãy |

Ca `[3,1,1]`, ngân sách 3, đặc biệt hữu ích: đoạn `(1,1)` bắt đầu sớm nhất nhưng độ dài 1; đoạn `(2,3)` dài 2 nên phải được chọn. Quy tắc chỉ số trái nhỏ nhất chỉ áp dụng sau khi đã tối đa độ dài.

### 7.2. Kiểm tra đầu ra theo ba lớp

Với một kết quả được in ra, kiểm tra theo thứ tự:

1. **Định dạng:** có đúng hai số nguyên cần xuất không?
2. **Tính hợp lệ:** nếu khác `0 0`, chỉ số có đúng miền, đoạn có không rỗng và tổng có không vượt `B` không?
3. **Tính tối ưu và quy tắc hòa:** có đoạn dài hơn không; nếu cùng độ dài, có đoạn bắt đầu sớm hơn không?

Một kết quả qua lớp 2 vẫn có thể sai ở lớp 3. Ví dụ, `(2,4)` trong dữ liệu mẫu là một đoạn hợp lệ nhưng chưa dài nhất.

Cặp `0 0` cũng cần kiểm tra ngữ nghĩa: nó chỉ đúng khi thật sự không có đoạn hợp lệ. Không chấp nhận cặp đặc biệt chỉ vì nó đúng định dạng.

### 7.3. Truy nguyên lỗi về mô hình

Nếu kết quả khác mong đợi, hãy hỏi:

- Tôi đã giải đúng đối tượng chưa: đoạn, dãy con hay tập con?
- Dấu so sánh có đúng với phát biểu không?
- Tôi tối ưu đúng đại lượng chưa?
- Thứ tự ưu tiên giữa các tiêu chí có bị đảo không?
- Chỉ số in ra có dùng cùng quy ước với đề không?
- Trường hợp không có đáp án có bị nhầm với đáp án giá trị 0 không?
- Có bảo đảm đầu vào nào tôi tự thêm hoặc bỏ quên không?

Chỉ sau khi mô hình đã khớp mới tiếp tục truy vết trạng thái của thuật toán. Nếu mô hình sai, sửa vài dòng mã ngẫu nhiên thường chỉ làm chương trình giải một biến thể khác.

## 8. Nhìn mô hình để chuẩn bị chọn thuật toán

Mô hình chưa phải thuật toán, nhưng cho biết các tính chất có thể khai thác:

- Các ứng viên là đoạn liên tiếp nên có thể nghĩ đến tổng tiền tố, cửa sổ hoặc quy hoạch động tùy điều kiện cụ thể.
- Chi phí không âm tạo ra tính đơn điệu của tổng khi mở rộng hoặc thu hẹp đoạn.
- Kích thước 200 000 khiến việc liệt kê mọi đoạn không phù hợp.
- Tổng lớn yêu cầu kiểu số đủ rộng.
- Quy tắc hòa cần được bảo toàn khi cập nhật đáp án.

Trong bài này, tính không âm có thể hỗ trợ một thuật toán cửa sổ trượt. Tuy nhiên, cần chứng minh riêng vì sao các bước dịch cửa sổ không bỏ mất đoạn tốt nhất; việc nhận ra từ khóa “đoạn liên tiếp” chưa đủ để kết luận kỹ thuật nào luôn đúng.

Nếu đổi miền `aᵢ` để cho phép số âm, định nghĩa đoạn hợp lệ vẫn có thể giữ nguyên nhưng tính đơn điệu thay đổi. Nếu đổi “đoạn liên tiếp” thành “chọn tùy ý một số ngày”, không gian ứng viên thay đổi. Nếu chỉ đổi đầu ra từ cặp chỉ số thành độ dài, thuật toán có thể gần giống nhưng phần dựng và in đáp án thay đổi.

Việc tách rõ các lớp này giúp bạn biết mình phải xem lại điều gì khi phát biểu có một chi tiết khác với bài quen thuộc.

## 9. Bài tập tự mô hình hóa

Với mỗi phát biểu sau, viết: miền đầu vào, ứng viên, điều kiện hợp lệ, mục tiêu, quy tắc hòa hoặc quyền chọn tùy ý, và đầu ra khi không có đáp án. Các tình huống độc lập, không dùng chung dữ liệu.

### Bài A: chọn đúng hai vị trí

Cho `n` số nguyên, `2 ≤ n ≤ 100`, và số nguyên `S`. Chọn hai chỉ số khác nhau `i < j` sao cho `aᵢ + aⱼ = S`. In một cặp bất kỳ thỏa điều kiện; nếu không có, in `-1`.

### Bài B: đoạn có đúng một độ dài

Cho `n` số nguyên không âm và số nguyên `k`, với `1 ≤ k ≤ n`. Tìm tổng nhỏ nhất của một đoạn gồm đúng `k` phần tử liên tiếp. Chỉ in tổng nhỏ nhất.

### Bài C: đếm giá trị phân biệt

Cho một dãy không rỗng gồm `n` số nguyên. In số giá trị phân biệt xuất hiện trong dãy. Thứ tự xuất hiện không ảnh hưởng đến kết quả.

### Gợi ý đối chiếu

**Bài A:** ứng viên là cặp chỉ số `(i,j)`, không phải cặp giá trị phân biệt. Điều kiện gồm `1 ≤ i < j ≤ n` và tổng bằng `S`. Hai phần tử bằng nhau ở hai vị trí khác nhau vẫn có thể tạo đáp án. Không có tiêu chí tối ưu; mọi cặp hợp lệ đều được chấp nhận. Chỉ cần in `-1` khi không tồn tại cặp.

**Bài B:** ứng viên là đoạn `[l,l+k-1]` với `1 ≤ l ≤ n-k+1`. Vì `k ≤ n`, luôn có ít nhất một ứng viên. Mục tiêu là tổng nhỏ nhất, không phải độ dài nhỏ nhất; độ dài đã cố định. Chỉ in giá trị tổng nên không cần chọn đầu mút khi nhiều đoạn có cùng tổng.

**Bài C:** đối tượng được đếm là tập giá trị có xuất hiện, không phải tập vị trí. Với đầu vào `7,7,2`, kết quả là 2. Không có bước chọn một phương án tối ưu hay quy tắc hòa. Việc thứ tự không ảnh hưởng là một tính chất được nêu trong phát biểu này, không được tự áp dụng sang bài đoạn liên tiếp.

## 10. Mẫu ghi nhanh trước khi cài đặt

Có thể dành vài dòng để tự viết lại đề:

```text
Dữ liệu và các bảo đảm:
Một ứng viên đáp án là:
Điều kiện để ứng viên hợp lệ:
Đại lượng cần tìm hoặc tối ưu:
Thứ tự ưu tiên khi hòa:
Trường hợp không tồn tại đáp án:
Định dạng và quy ước chỉ số đầu ra:
Giới hạn số phần tử và giá trị trung gian:
Hai ca nhỏ phân biệt các cách hiểu dễ nhầm:
```

Mỗi dòng nên truy nguyên được về phát biểu, định dạng hoặc ràng buộc của đề. Nếu chưa điền được một dòng quan trọng, hãy đọc lại trước khi chọn thuật toán. Một mô hình rõ tạo ra căn cứ chung cho chứng minh, cài đặt, ca kiểm thử và việc phân tích verdict từ hệ thống chấm.