# So sánh tính ổn định, tính tại chỗ và chi phí so sánh khóa

Khi chọn thuật toán sắp xếp, thời gian chạy không phải tiêu chí duy nhất. Một ứng dụng có thể cần giữ nguyên thứ tự của các bản ghi có cùng khóa, giới hạn bộ nhớ phụ hoặc xử lý khóa có chi phí so sánh cao. Ba thuộc tính thường được xem xét là **tính ổn định** (stability), **tính tại chỗ** (in-place) và **chi phí so sánh khóa**. Chúng mô tả những khía cạnh khác nhau của thuật toán và cần được đánh giá riêng.

Một thuật toán ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau. Một thuật toán tại chỗ sử dụng rất ít bộ nhớ phụ ngoài vùng lưu đầu vào, nhưng quy ước có tính stack đệ quy hay không cần được nói rõ. Chi phí so sánh khóa phụ thuộc vào kiểu dữ liệu và cách cài đặt comparator; so sánh hai số nguyên máy có thể được xem là hằng số, trong khi so sánh chuỗi dài có thể cần duyệt nhiều ký tự.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thuật toán theo kích thước dữ liệu, mô hình chi phí và yêu cầu thực tế. Bài học này giải thích ba thuộc tính trên, so sánh chúng ở các thuật toán sắp xếp phổ biến và chỉ ra cách tính thời gian khi mỗi phép so sánh không có chi phí hằng số.

## 1. Tính ổn định của thuật toán sắp xếp

Một thuật toán sắp xếp là **ổn định** nếu với mọi hai phần tử `x` và `y` có khóa sắp xếp bằng nhau, thứ tự tương đối của chúng trong đầu ra giống thứ tự tương đối trong đầu vào.

Giả sử danh sách bản ghi có trường `score` làm khóa sắp xếp:

```text
Đầu vào:
(An, 90), (Bình, 80), (Chi, 90), (Dũng, 80)
```

Nếu sắp xếp tăng dần theo `score`, một kết quả ổn định có thể là:

```text
(Bình, 80), (Dũng, 80), (An, 90), (Chi, 90)
```

Trong nhóm điểm `80`, Bình vẫn đứng trước Dũng như ở đầu vào. Trong nhóm điểm `90`, An vẫn đứng trước Chi. Một kết quả có Chi đứng trước An vẫn đúng thứ tự theo điểm, nhưng không ổn định.

Tính ổn định quan trọng khi các bản ghi có nhiều trường và ta muốn sắp xếp theo nhiều tiêu chí. Ví dụ, sắp xếp ổn định theo điểm trước, rồi sắp xếp ổn định theo lớp sẽ giữ thứ tự theo điểm bên trong từng lớp. Nhờ đó có thể thực hiện sắp xếp nhiều khóa bằng một chuỗi các lần sắp xếp ổn định, theo thứ tự ưu tiên từ khóa phụ đến khóa chính.

## 2. Tính tại chỗ là gì?

Thuật toán sắp xếp **tại chỗ** thực hiện việc sắp xếp trực tiếp trên vùng lưu trữ đầu vào và chỉ cần lượng bộ nhớ phụ nhỏ. Theo định nghĩa nghiêm ngặt thường dùng trong phân tích thuật toán, một thuật toán tại chỗ dùng `O(1)` bộ nhớ phụ ngoài mảng đầu vào.

Trong thực tế, một số tài liệu vẫn gọi thuật toán là in-place nếu nó chỉ dùng một lượng bộ nhớ phụ nhỏ, chẳng hạn `O(log n)` cho stack đệ quy. Vì vậy, khi so sánh, cần nói rõ có tính ngăn xếp lời gọi vào bộ nhớ phụ hay không.

Ví dụ:

- Insertion sort dịch chuyển phần tử ngay trong mảng, chỉ cần một biến tạm: `O(1)` bộ nhớ phụ.
- Heapsort xây dựng heap ngay trong mảng và dùng một số biến chỉ số: `O(1)` bộ nhớ phụ.
- Merge sort mảng chuẩn thường cần vùng đệm phụ `O(n)` để trộn, nên không phải thuật toán tại chỗ theo định nghĩa nghiêm ngặt.
- Quicksort phân hoạch tại chỗ, nhưng phiên bản đệ quy còn dùng stack. Độ sâu stack trung bình thường `O(log n)`, trường hợp xấu có thể `O(n)` nếu không kiểm soát thứ tự đệ quy.

Tính tại chỗ không nói thuật toán có ổn định hay không. Một thuật toán có thể tại chỗ nhưng không ổn định, hoặc ổn định nhưng cần mảng phụ lớn.

## 3. Hai thuộc tính độc lập

Stability và in-place trả lời hai câu hỏi khác nhau:

- Stability: các phần tử có khóa bằng nhau có giữ nguyên thứ tự tương đối không?
- In-place: thuật toán cần thêm bao nhiêu bộ nhớ ngoài vùng đầu vào?

| Thuộc tính | Điều được kiểm tra | Không tự suy ra điều gì |
|---|---|---|
| Ổn định | Thứ tự tương đối của các khóa bằng nhau | Không cho biết bộ nhớ phụ |
| Tại chỗ | Lượng bộ nhớ phụ ngoài đầu vào | Không bảo đảm giữ thứ tự phần tử bằng khóa |

Ví dụ, insertion sort thông thường vừa ổn định vừa tại chỗ. Heapsort thường tại chỗ nhưng không ổn định. Merge sort chuẩn thường ổn định nhưng cần `O(n)` bộ nhớ phụ. Không có quy tắc rằng thuật toán nhanh hơn phải hy sinh ổn định hoặc thuật toán tại chỗ phải kém hiệu quả; đây là các lựa chọn thiết kế khác nhau.

## 4. Tính ổn định phụ thuộc vào cách xử lý phần tử bằng khóa

Trong insertion sort, để giữ ổn định, ta chỉ dịch phần tử đứng trước nếu khóa của nó **lớn hơn** khóa đang chèn, không dịch khi hai khóa bằng nhau:

```python
def insertion_sort(items, key):
    for i in range(1, len(items)):
        current = items[i]
        j = i - 1

        while j >= 0 and key(items[j]) > key(current):
            items[j + 1] = items[j]
            j -= 1

        items[j + 1] = current
    return items
```

Nếu đổi điều kiện `>` thành `>=`, phần tử mới có khóa bằng nhau có thể vượt qua phần tử cũ, làm mất tính ổn định. Một thay đổi nhỏ trong điều kiện so sánh có thể làm thay đổi thuộc tính này mà không thay đổi bậc thời gian hoặc bộ nhớ.

Trong merge sort, khi hai phần tử ở hai nửa có khóa bằng nhau, chọn phần tử ở nửa trái trước:

```python
if key(left[i]) <= key(right[j]):
    output.append(left[i])
    i += 1
else:
    output.append(right[j])
    j += 1
```

Do nửa trái chứa các phần tử đứng trước nửa phải trong dãy ban đầu, quy tắc ưu tiên nửa trái khi bằng khóa giữ nguyên thứ tự tương đối. Nếu dùng `<` rồi chọn nửa phải khi bằng nhau, thuật toán có thể không còn ổn định.

## 5. So sánh các thuật toán sắp xếp phổ biến

Bảng dưới đây dùng các biến thể thông dụng và giả định phép so sánh khóa có chi phí `O(1)`. Bộ nhớ phụ không tính vùng lưu đầu vào.

| Thuật toán | Ổn định? | Tại chỗ? | Thời gian điển hình | Bộ nhớ phụ điển hình |
|---|---|---|---|---|
| Insertion sort | Có | Có | Tốt nhất `Θ(n)`, xấu nhất `Θ(n²)` | `Θ(1)` |
| Bubble sort chuẩn (chỉ đổi khi `>`) | Có | Có | `Θ(n²)` xấu nhất; bản có cờ có thể `Θ(n)` tốt nhất | `Θ(1)` |
| Selection sort đổi trực tiếp với phần tử nhỏ nhất | Thường không | Có | `Θ(n²)` | `Θ(1)` |
| Heapsort | Không | Có | `Θ(n log n)` | `Θ(1)` |
| Quicksort phân hoạch tại chỗ | Thường không | Gần tại chỗ; cần tính stack | Kỳ vọng `Θ(n log n)`, xấu nhất `Θ(n²)` | Stack kỳ vọng `Θ(log n)`, có thể `Θ(n)` |
| Merge sort mảng | Có | Không theo định nghĩa nghiêm ngặt | `Θ(n log n)` | `Θ(n)` |

Các biến thể cụ thể có thể khác. Chẳng hạn, selection sort có thể được sửa để ổn định bằng cách dịch đoạn thay vì hoán đổi trực tiếp, nhưng khi đó số lần dịch chuyển và cách triển khai thay đổi. Một số biến thể merge sort hoặc quicksort cũng có kỹ thuật giảm bộ nhớ phụ, nhưng cần phân tích riêng thay vì gán thuộc tính chung cho mọi phiên bản.

## 6. Ví dụ: vì sao selection sort thường không ổn định?

Xét ba bản ghi có khóa như sau, trong đó `a` và `b` là nhãn để phân biệt hai phần tử bằng khóa:

```text
[2a, 2b, 1]
```

Selection sort tìm phần tử nhỏ nhất của đoạn chưa sắp xếp rồi hoán đổi nó với phần tử đầu đoạn. Ở lượt đầu, phần tử `1` được đổi chỗ với `2a`:

```text
[1, 2b, 2a]
```

Hai phần tử có khóa `2` đã đổi thứ tự tương đối: `2a` đứng trước `2b` ở đầu vào, nhưng `2b` đứng trước `2a` ở đầu ra. Kết quả vẫn được sắp xếp theo khóa số, song thuật toán không ổn định.

Đây là hệ quả của phép hoán đổi xa. Một thuật toán có thể giữ tính ổn định nếu khi đưa phần tử nhỏ nhất về đầu đoạn, nó dịch các phần tử trung gian sang phải thay vì hoán đổi trực tiếp; đổi lại, có thể phải dịch nhiều phần tử.

## 7. Chi phí so sánh khóa không phải lúc nào cũng O(1)

Trong mô hình RAM với số nguyên vừa một từ máy, so sánh hai số thường được xem là `O(1)`. Nhưng khóa có thể là chuỗi, ngày giờ cần chuẩn hóa, đối tượng nhiều trường hoặc cấu trúc dữ liệu có thứ tự phức tạp.

Gọi `C_sort(n)` là số lần thuật toán sắp xếp gọi comparator và `c_cmp(x,y)` là chi phí so sánh hai khóa cụ thể. Tổng chi phí so sánh là:

\[
T_{compare}=\sum_{(x,y)\text{ được so sánh}}c_{cmp}(x,y)
\]

Nếu mọi phép so sánh có chi phí không vượt quá `C`, ta có cận:

\[
T_{compare}=O(C\cdot C_{sort}(n))
\]

Với một thuật toán so sánh có `O(n log n)` lần so sánh, nếu mỗi lần so sánh tốn tối đa `O(L)`, tổng thời gian so sánh có cận `O(n log n · L)`. Đây là cận theo trường hợp mọi phép so sánh đều có thể phải xử lý `L` đơn vị dữ liệu.

## 8. Ví dụ: so sánh chuỗi theo thứ tự từ điển

So sánh hai chuỗi theo thứ tự từ điển thường duyệt từ trái sang phải cho đến khi gặp ký tự khác nhau hoặc một chuỗi kết thúc. Nếu hai chuỗi có tiền tố chung dài `p`, phép so sánh cần xem khoảng `p+1` ký tự (hoặc hết chuỗi ngắn hơn).

Ví dụ:

```text
"algorithm" < "alligator"
```

Các ký tự đầu trùng nhau một đoạn; comparator phải kiểm tra đến vị trí khác nhau mới quyết định thứ tự. Với hai chuỗi dài tối đa `L`, một phép so sánh có cận xấu nhất `O(L)`.

Nếu sắp xếp `n` chuỗi bằng merge sort hoặc heapsort, số lần so sánh là `O(n log n)`. Một cận trên đơn giản cho thời gian là:

\[
O(nL\log n)
\]

Nhưng cận này có thể lỏng nếu phần lớn chuỗi khác nhau sớm. Mô hình chính xác hơn cộng độ dài tiền tố thực sự được kiểm tra cho từng cặp so sánh.

Nếu độ dài chuỗi khác nhau, có thể đặt `L_max` là độ dài lớn nhất và dùng `O(n log n · L_max)` làm cận trên. Khi cần đánh giá thực nghiệm, nên đo phân bố độ dài và độ dài tiền tố chung của các khóa, vì chúng ảnh hưởng trực tiếp đến chi phí comparator.

## 9. Chi phí trích xuất hoặc chuẩn hóa khóa

Comparator đôi khi không chỉ so sánh hai trường có sẵn. Nó có thể chuẩn hóa chữ hoa/thường, phân tích ngày tháng, chuyển đổi đơn vị, tính điểm tổng hợp hoặc đọc một thuộc tính được tính toán.

Ví dụ, nếu mỗi lần so sánh đều chuyển chuỗi ngày tháng thành đối tượng ngày giờ, cùng một bản ghi có thể bị chuyển đổi lặp lại nhiều lần. Nếu chi phí trích xuất khóa là `K` và comparator thực hiện `C_sort(n)` lần, phần chi phí này có thể lên đến:

\[
O(K\cdot C_{sort}(n))
\]

Một cách tối ưu là tính khóa một lần cho mỗi phần tử, rồi sắp xếp theo khóa đã tính. Kỹ thuật này thường được gọi là decorate-sort-undecorate hoặc key caching:

```python
decorated = [(normalize(record.date), index, record)
             for index, record in enumerate(records)]
decorated.sort(key=lambda item: (item[0], item[1]))
result = [item[2] for item in decorated]
```

Trong ví dụ, `normalize` chỉ chạy một lần trên mỗi bản ghi. Trường `index` giúp giữ thứ tự ban đầu nếu cần mô phỏng tính ổn định một cách tường minh. Tuy nhiên, kỹ thuật trang trí tạo thêm `O(n)` bộ nhớ cho các bộ khóa và bản ghi. Một API sắp xếp có tham số `key` thường tự tính khóa một lần cho mỗi phần tử, nhưng cần xem bảo đảm cụ thể của thư viện đang dùng.

Tối ưu này đổi thêm bộ nhớ để giảm số lần thực hiện phép trích xuất đắt tiền. Khi bộ nhớ phụ bị giới hạn nghiêm ngặt, có thể cần một chiến lược khác hoặc chấp nhận tính lại khóa.

## 10. Cận dưới cho sắp xếp dựa trên so sánh

Trong mô hình sắp xếp bằng so sánh, thuật toán chỉ biết thứ tự giữa các phần tử thông qua kết quả so sánh. Với `n` phần tử phân biệt, có `n!` thứ tự đầu vào cần phân biệt. Cây quyết định của thuật toán phải có ít nhất `n!` lá để biểu diễn mọi hoán vị.

Một cây nhị phân có chiều cao `h` có nhiều nhất `2^h` lá. Vì vậy:

\[
2^h\geq n!\quad\Longrightarrow\quad
h\geq\log_2(n!)=\Omega(n\log n)
\]

Do đó, mọi thuật toán sắp xếp dựa trên so sánh trong trường hợp tổng quát cần `Ω(n log n)` phép so sánh ở trường hợp xấu nhất. Merge sort và heapsort đạt thời gian `O(n log n)` với phép so sánh hằng số, nên tối ưu về bậc trong mô hình này.

Cận dưới nói về số lần so sánh, không tự động bao gồm chi phí nội tại của comparator. Nếu mỗi phép so sánh cần `O(L)` thời gian, tổng thời gian có thể lên đến `O(n log n · L)` dù số lần so sánh vẫn đạt `O(n log n)`.

Các thuật toán không dựa hoàn toàn trên so sánh, như counting sort hoặc radix sort, có thể vượt qua cận `Ω(n log n)` bằng cách khai thác miền khóa hoặc biểu diễn chữ số. Đổi lại, chúng có giả định và chi phí bộ nhớ riêng.

## 11. Thuật toán không dựa trên so sánh: counting sort và radix sort

Counting sort dùng khi khóa là số nguyên trong miền nhỏ có kích thước `k`. Thuật toán đếm số lần xuất hiện của từng khóa rồi dựng lại thứ tự. Một biến thể counting sort ổn định có thể dùng mảng đầu ra và tổng tiền tố để đặt phần tử đúng vị trí. Thời gian thường là `O(n+k)` và bộ nhớ phụ `O(n+k)`.

Radix sort sắp xếp khóa theo từng chữ số hoặc từng nhóm bit. Để bảo đảm thứ tự cuối cùng, mỗi lượt xử lý chữ số thường phải dùng một thuật toán ổn định. Nếu có `d` lượt và mỗi lượt counting sort trên miền `k`, thời gian là `O(d(n+k))` với bộ nhớ phụ tùy cách cài đặt, thường `O(n+k)`.

Các thuật toán này có thể ổn định nhưng thường không tại chỗ theo cách cài đặt phổ biến vì cần mảng đếm hoặc mảng đầu ra. Chúng cho thấy cận `Ω(n log n)` chỉ áp dụng cho mô hình sắp xếp so sánh tổng quát, không phải mọi thuật toán sắp xếp.

## 12. Comparator cần xác định một thứ tự nhất quán

Để thuật toán sắp xếp hoạt động đúng, comparator phải tuân theo các tính chất thứ tự phù hợp. Với nhiều thư viện, yêu cầu là một **strict weak ordering**. Trực giác là:

- Nếu `a` nhỏ hơn `b` thì không thể đồng thời có `b` nhỏ hơn `a`.
- Quan hệ nhỏ hơn phải có tính bắc cầu.
- Các phần tử tương đương theo comparator phải tạo thành các nhóm nhất quán để thuật toán sắp xếp.

Nếu comparator thay đổi kết quả theo thời gian, phụ thuộc trạng thái biến đổi hoặc vi phạm tính bắc cầu, đầu ra có thể không được sắp xếp đúng và một số thư viện có thể báo lỗi hoặc có hành vi không được bảo đảm.

Chi phí comparator và tính nhất quán của comparator là hai vấn đề riêng: comparator có thể rất đắt nhưng vẫn đúng; comparator nhanh nhưng không tạo ra thứ tự nhất quán thì thuật toán vẫn không có bảo đảm đúng đắn.

## 13. Chọn thuật toán theo yêu cầu ổn định, bộ nhớ và khóa

Một số tình huống lựa chọn:

| Yêu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Cần ổn định, có đủ bộ nhớ phụ | Merge sort hoặc thuật toán thư viện ổn định | Giữ thứ tự bản ghi bằng khóa |
| Cần ổn định, dữ liệu nhỏ hoặc gần có thứ tự | Insertion sort | Ổn định, tại chỗ, tốt trên đầu vào nhỏ/gần sắp xếp |
| Bộ nhớ phụ rất hạn chế, cần cận `O(n log n)` worst-case | Heapsort | Tại chỗ và có cận thời gian worst-case |
| Cần hiệu năng thực tế tốt, chấp nhận không ổn định | Quicksort hoặc biến thể introsort | Thường nhanh nhờ locality và chi phí thấp |
| Khóa là số nguyên trong miền nhỏ | Counting sort | Khai thác miền khóa thay vì so sánh từng cặp |
| Khóa có thể tách thành chữ số cố định | Radix sort | Sắp xếp theo nhiều lượt ổn định |

Không có một lựa chọn tốt nhất cho mọi bài toán. Cần cân nhắc số lượng phần tử, phân bố dữ liệu, độ dài khóa, chi phí comparator, yêu cầu ổn định, giới hạn bộ nhớ và bảo đảm thời gian cần có.

## 14. Quy trình phân tích một thuật toán sắp xếp

Khi đánh giá thuật toán hoặc thư viện sắp xếp, hãy kiểm tra:

1. **Định nghĩa khóa:** trường nào quyết định thứ tự và các phần tử nào được xem là bằng khóa?
2. **Tính ổn định:** các phần tử bằng khóa có giữ thứ tự ban đầu không? Xác minh bằng ví dụ có nhãn phân biệt.
3. **Bộ nhớ phụ:** thuật toán dùng mảng phụ, cấu trúc trang trí, stack đệ quy hay bộ đệm nào?
4. **Quy ước in-place:** kết quả có dựa trên định nghĩa nghiêm ngặt `O(1)` hay có bỏ qua stack `O(log n)`?
5. **Số phép so sánh:** cận tốt nhất, trung bình hoặc xấu nhất là bao nhiêu?
6. **Chi phí một phép so sánh:** khóa có độ dài cố định hay biến thiên; comparator có chuẩn hóa hoặc tính toán đắt tiền không?
7. **Chi phí di chuyển dữ liệu:** hoán đổi, dịch chuyển, sao chép hoặc cấp phát phần tử tốn bao nhiêu?
8. **Mô hình bảo đảm:** kết luận là worst-case, expected hay amortized; giả định về dữ liệu và comparator là gì?

Một báo cáo rõ ràng nên tách số lần so sánh khỏi chi phí mỗi phép so sánh, đồng thời tách bộ nhớ vùng đệm khỏi stack. Điều đó giúp người đọc hiểu vì sao hai thuật toán cùng `O(n log n)` phép so sánh vẫn có thể khác nhau đáng kể về thời gian thực tế và bộ nhớ.

## 15. Những lỗi thường gặp

- **Đồng nhất ổn định với tại chỗ:** đây là hai thuộc tính độc lập.
- **Cho rằng mọi lần hoán đổi đều giữ ổn định:** hoán đổi hai vị trí xa có thể đảo thứ tự các phần tử bằng khóa.
- **Coi quicksort hoàn toàn `O(1)` bộ nhớ:** cần tính stack đệ quy, đặc biệt trong trường hợp phân hoạch lệch.
- **Coi merge sort tại chỗ vì nó sắp xếp trực tiếp mảng:** merge sort mảng chuẩn vẫn cần vùng đệm `O(n)`.
- **Giả định comparator luôn `O(1)`:** so sánh chuỗi, đối tượng hoặc khóa đã chuẩn hóa có thể tốn nhiều thời gian.
- **Chỉ đếm số phép so sánh:** bỏ qua chi phí trích xuất khóa, di chuyển và sao chép dữ liệu.
- **Dùng comparator không nhất quán:** có thể làm thuật toán không tạo được thứ tự đúng.
- **Áp dụng cận `Ω(n log n)` cho mọi thuật toán sắp xếp:** cận này thuộc mô hình so sánh tổng quát.
- **Không nêu quy ước bộ nhớ:** cần nói rõ có tính stack, đầu ra và dữ liệu trang trí hay không.

Khi so sánh thuật toán sắp xếp, hãy đánh giá riêng tính ổn định, lượng bộ nhớ phụ và chi phí của comparator. Với khóa đơn giản, phép so sánh có thể được xem là hằng số và số lần so sánh quyết định phần lớn thời gian. Với khóa dài hoặc phép chuẩn hóa đắt tiền, tổng thời gian còn phụ thuộc lượng dữ liệu được đọc và số lần trích xuất khóa. Một lựa chọn phù hợp cần thỏa đồng thời yêu cầu về thứ tự bản ghi, giới hạn bộ nhớ và mô hình chi phí của dữ liệu thực tế.
