# Miền giá trị, bảng chữ cái và miền khóa của bài toán

Khi phân tích một thuật toán, ta cần biết đầu vào có thể chứa những giá trị nào, các giá trị đó được biểu diễn bằng những ký hiệu nào và thuật toán dùng thành phần nào của dữ liệu để so sánh hoặc tra cứu. Những thông tin này quyết định kích thước đầu vào, điều kiện áp dụng của thuật toán và đôi khi cả độ phức tạp của lời giải.

Ba khái niệm cần phân biệt là **miền giá trị**, **bảng chữ cái** và **miền khóa**. Miền giá trị mô tả các giá trị hợp lệ của dữ liệu theo nghĩa bài toán. Bảng chữ cái mô tả các ký hiệu có thể xuất hiện trong một chuỗi hoặc biểu diễn. Miền khóa mô tả các giá trị được dùng làm căn cứ nhận diện, so sánh, sắp xếp hoặc tra cứu phần tử. Chúng có liên hệ với nhau qua cách mã hóa và cách thuật toán khai thác dữ liệu, nhưng không đồng nghĩa.

Trong học phần phân tích thuật toán, việc xác định rõ các miền này giúp ta chọn đúng tham số kích thước như số phần tử, số bit, độ dài chuỗi hoặc độ rộng miền khóa. Nó cũng giải thích vì sao hai bài toán cùng có `n` phần tử vẫn có thể dùng các thuật toán và mô hình chi phí khác nhau.

## 1. Miền giá trị của bài toán

**Miền giá trị** (value domain) là tập hợp các giá trị mà một biến hoặc một trường dữ liệu được phép nhận theo đặc tả. Ký hiệu thường dùng là `D`. Miền này có thể hữu hạn hoặc vô hạn, có thứ tự hoặc không có thứ tự, và có thể chứa các giá trị có cấu trúc.

Ví dụ:

- Tuổi của một người trong một hệ thống có thể thuộc tập số nguyên từ `0` đến `130`.
- Một mã trạng thái có thể chỉ nhận một trong các giá trị `{NEW, ACTIVE, CLOSED}`.
- Một số nguyên độ chính xác tùy ý có miền giá trị rất lớn, về mặt toán học có thể là toàn bộ số nguyên.
- Một đồ thị có tập đỉnh `V` và tập cạnh `E`; miền các nhãn đỉnh có thể là số nguyên, chuỗi hoặc các đối tượng khác.
- Một bản ghi sinh viên có thể gồm mã, họ tên, ngày sinh, điểm và trạng thái; mỗi trường có miền giá trị riêng.

Miền giá trị được xác định bởi yêu cầu bài toán và các ràng buộc đầu vào. Nó không nhất thiết trùng với mọi giá trị mà kiểu dữ liệu của ngôn ngữ lập trình có thể biểu diễn. Chẳng hạn, kiểu số nguyên 32 bit có thể biểu diễn một khoảng giá trị rộng, nhưng trường `tuổi` trong ứng dụng vẫn chỉ hợp lệ trong một miền nhỏ hơn nhiều.

### Miền hợp lệ và miền biểu diễn được

Ta nên phân biệt:

- **Miền hợp lệ:** các giá trị được đặc tả cho phép.
- **Miền biểu diễn được:** các giá trị mà định dạng hoặc kiểu dữ liệu đang dùng có thể mã hóa.

Một thuật toán có thể giả định đầu vào thuộc miền hợp lệ nếu hợp đồng của nó nêu rõ điều kiện đó và nơi gọi bảo đảm điều kiện được thỏa mãn. Nếu dữ liệu đến từ người dùng hoặc nguồn không tin cậy, chương trình có thể cần kiểm tra và từ chối giá trị ngoài miền trước khi chạy thuật toán.

Ví dụ, nếu bài toán yêu cầu sắp xếp các số nguyên trong đoạn `[0, 999]`, ta có thể khai thác giới hạn này. Nếu đầu vào thực tế có thể chứa số âm hoặc số lớn hơn `999`, thuật toán dựa trên giả định đó sẽ không còn đúng nếu không có bước kiểm tra hoặc xử lý bổ sung.

## 2. Bảng chữ cái và chuỗi biểu diễn

**Bảng chữ cái** (alphabet), thường ký hiệu là `Σ`, là một tập hữu hạn các ký hiệu có thể dùng để tạo chuỗi. Một chuỗi là một dãy hữu hạn các ký hiệu thuộc bảng chữ cái; tập mọi chuỗi trên `Σ` được ký hiệu là `Σ*`.

Ví dụ:

- Bảng chữ cái nhị phân `Σ = {0, 1}` dùng để biểu diễn số và dữ liệu ở mức bit.
- Bảng chữ cái thập phân `Σ = {0, 1, ..., 9}` dùng trong cách viết số quen thuộc.
- Bảng chữ cái DNA có thể là `{A, C, G, T}`.
- Một tập ký tự tiếng Việt hoặc Unicode có thể được dùng để tạo văn bản, nhưng cần nêu rõ đơn vị ký tự đang xét.

Nếu bảng chữ cái có `|Σ|` ký hiệu, một chuỗi dài `m` ký hiệu có tối đa `|Σ|^m` khả năng khác nhau. Với mã hóa cố định độ dài, cần ít nhất `⌈log₂ |Σ|⌉` bit cho mỗi ký hiệu nếu số bit được cấp theo từng ký hiệu. Vì vậy, một chuỗi gồm `m` ký hiệu cần khoảng `m ⌈log₂ |Σ|⌉` bit theo cách mã hóa cố định đơn giản này.

Trong thực tế, cách mã hóa có thể dùng số bit biến đổi cho mỗi ký hiệu. Ví dụ, UTF-8 mã hóa các điểm mã Unicode bằng số byte khác nhau. Khi đo kích thước văn bản cho thuật toán xử lý tệp hoặc mạng, số byte thường là thước đo phù hợp; khi thuật toán thao tác theo điểm mã hoặc cụm tự vị, số đơn vị đó cũng có thể quan trọng. Không nên mặc định “một ký tự” luôn bằng một byte hoặc một đơn vị duy nhất trong mọi môi trường.

### Mã hóa giá trị thành chuỗi

Một cách mã hóa có thể được mô tả bằng hàm:

\[
enc: D \rightarrow \Sigma^*.
\]

Hàm giải mã tương ứng chuyển chuỗi hợp lệ về giá trị ban đầu. Để mã hóa phân biệt được các giá trị khác nhau, nó phải đơn ánh trên miền đang xét: nếu `x ≠ y` thì `enc(x) ≠ enc(y)`. Nếu hai giá trị khác nhau cùng tạo ra một chuỗi mã, ta không thể khôi phục duy nhất giá trị ban đầu chỉ từ chuỗi đó.

Với mã có độ dài biến đổi, định dạng còn cần cách xác định ranh giới giữa các trường hoặc ký hiệu. Có thể dùng dấu phân cách, tiền tố độ dài, mã tiền tố hoặc cấu trúc dữ liệu có quy tắc phân tích rõ ràng. Nếu không xác định được ranh giới, việc nối nhiều giá trị có thể gây nhập nhằng.

## 3. Kích thước miền và lượng thông tin

Nếu một miền hữu hạn `D` có `M` giá trị khác nhau, cần ít nhất `⌈log₂ M⌉` bit để gán một mã nhị phân cố định và phân biệt tất cả các giá trị đó. Đây là cận thông tin cơ bản: với `b` bit chỉ có `2^b` chuỗi khác nhau, nên không thể mã hóa đơn ánh hơn `2^b` giá trị bằng các chuỗi dài đúng `b` bit.

Ví dụ:

- Một trường chỉ có 4 trạng thái cần tối thiểu 2 bit để mã hóa cố định.
- Một miền có 1.000 mã khác nhau cần tối thiểu 10 bit, vì `2^9 < 1.000 ≤ 2^10`.
- Một số nguyên không âm có giá trị tối đa `U` cần khoảng `⌈log₂(U+1)⌉` bit để mã hóa cố định, với trường hợp `U = 0` cần ít nhất 1 bit theo quy ước biểu diễn thông dụng.

Nếu miền giá trị vô hạn, không thể gán mã có cùng độ dài hữu hạn cho mọi giá trị. Ta cần biểu diễn có độ dài thay đổi hoặc đặt một giới hạn miền trong đặc tả. Với số nguyên không âm `x > 0`, độ dài biểu diễn nhị phân chuẩn là `⌊log₂ x⌋ + 1` bit; số `0` có thể được quy ước dùng một bit.

Khi phân tích thuật toán, độ dài mã hóa là một phần của kích thước đầu vào. Một thuật toán `O(N)` theo giá trị số học `N` có thể là `O(2^b)` theo độ dài nhị phân `b = Θ(log N)`. Do đó, cần nêu rõ tham số đang đo là giá trị, số lượng phần tử hay số bit của biểu diễn.

## 4. Miền khóa của bài toán

**Khóa** (key) là giá trị hoặc tổ hợp giá trị được thuật toán dùng để nhận diện, so sánh, sắp xếp hoặc tra cứu một phần tử. **Miền khóa** `K` là tập các giá trị khóa có thể xuất hiện.

Với dữ liệu dạng bản ghi, ta thường có hàm trích khóa:

\[
keyOf: D \rightarrow K.
\]

Ví dụ, một bản ghi nhân viên có thể chứa mã nhân viên, họ tên, phòng ban và mức lương. Tùy yêu cầu, thuật toán có thể dùng:

- Mã nhân viên làm khóa tra cứu một nhân viên.
- Mức lương làm khóa sắp xếp theo lương.
- Cặp `(phòng ban, họ tên)` làm khóa sắp xếp theo phòng ban rồi đến tên.
- Cặp `(năm, tháng, ngày)` làm khóa thứ tự thời gian.

Miền khóa có thể nhỏ hơn, lớn hơn hoặc khác hoàn toàn miền của toàn bộ bản ghi. Nhiều bản ghi có thể có cùng khóa, chẳng hạn nhiều nhân viên cùng mức lương. Khóa chỉ duy nhất nếu đặc tả hoặc ràng buộc dữ liệu bảo đảm điều đó.

### Khóa duy nhất và khóa không duy nhất

Một **khóa duy nhất** xác định tối đa một bản ghi trong tập dữ liệu. Mã nhân viên thường được thiết kế theo yêu cầu này. Một **khóa không duy nhất** có thể xuất hiện ở nhiều bản ghi, như điểm thi, tên thành phố hoặc mức lương.

Sự khác biệt này ảnh hưởng đến yêu cầu thuật toán:

- Tra cứu theo khóa duy nhất thường cần tìm một bản ghi tương ứng.
- Tra cứu theo khóa không duy nhất có thể cần trả về mọi bản ghi có khóa bằng giá trị truy vấn.
- Sắp xếp theo khóa không duy nhất có thể cần giữ thứ tự tương đối của các bản ghi có cùng khóa nếu bài toán yêu cầu tính ổn định.

Không nên suy ra tính duy nhất chỉ từ tên trường. Tính chất đó phải được bảo đảm bởi đặc tả, cơ sở dữ liệu hoặc quy tắc tạo dữ liệu.

## 5. Miền khóa quyết định lựa chọn thuật toán

Khi biết miền khóa, ta có thể chọn thuật toán khai thác cấu trúc của miền thay vì xem khóa là giá trị bất kỳ.

### Miền khóa nguyên nhỏ và sắp xếp đếm

Giả sử có `n` số nguyên khóa trong đoạn `[0, R-1]`. Sắp xếp đếm (counting sort) dùng một mảng đếm có `R` vị trí, mỗi vị trí lưu số lần một khóa xuất hiện:

```text
countingSort(A, R):
    count = array of R zeros
    for each value x in A:
        count[x] = count[x] + 1

    output = empty sequence
    for key from 0 to R - 1:
        repeat count[key] times:
            append key to output
    return output
```

Với giả định mọi khóa là số nguyên trong miền đã nêu, thời gian là `O(n + R)` và bộ nhớ phụ là `O(R + n)` nếu tạo mảng đầu ra riêng. Nếu chỉ cần đếm hoặc có thể ghi đè theo một biến thể phù hợp, lượng bộ nhớ có thể khác. Khi `R` nhỏ so với `n`, cách này có thể rất hiệu quả. Khi `R` cực lớn, mảng đếm có thể tốn quá nhiều bộ nhớ dù số phần tử `n` không lớn.

Vì vậy, cận `O(n + R)` phụ thuộc trực tiếp vào độ rộng miền khóa. Chỉ biết có `n` phần tử là chưa đủ để kết luận thuật toán phù hợp.

### Miền khóa lớn hoặc không giới hạn rõ

Nếu khóa là số nguyên lớn, chuỗi tùy ý hoặc đối tượng phức tạp, không thể tự động dùng mảng trực tiếp theo mọi giá trị khóa. Ta có thể cân nhắc:

- Sắp xếp dựa trên so sánh, khi khóa có quan hệ thứ tự phù hợp.
- Bảng băm, khi cần tra cứu theo phép băm và quan hệ bằng nhau.
- Cây tìm kiếm, khi cần tra cứu có thứ tự hoặc truy vấn theo khoảng.
- Trie hoặc thuật toán theo chữ số/ký hiệu, khi khóa là chuỗi và cấu trúc tiền tố hữu ích.
- Nén tọa độ, khi chỉ có một tập hữu hạn khóa xuất hiện và có thể ánh xạ chúng về các chỉ số liên tiếp.

Mỗi lựa chọn dựa trên những giả định khác nhau về miền khóa, phép so sánh, hàm băm, số lượng khóa phân biệt và các truy vấn cần hỗ trợ.

## 6. Thứ tự khóa và thứ tự mã hóa

Một miền khóa có thứ tự cho phép xác định khóa nào đứng trước khóa nào. Tuy nhiên, thứ tự của giá trị không nhất thiết trùng với thứ tự từ điển của chuỗi mã hóa.

Ví dụ, khi so sánh chuỗi thập phân theo thứ tự từ điển:

```text
"10" < "2"
```

vì ký tự đầu tiên `'1'` đứng trước `'2'`. Nhưng về giá trị số học, `2 < 10`. Nếu thuật toán cần sắp xếp theo giá trị số, so sánh trực tiếp chuỗi thập phân sẽ cho kết quả sai.

Một số cách xử lý gồm:

- Giải mã chuỗi thành số rồi so sánh theo giá trị.
- Chuẩn hóa độ rộng bằng cách thêm số 0 ở đầu nếu miền và định dạng cho phép, chẳng hạn `"02"` và `"10"`.
- Dùng một mã hóa nhị phân được thiết kế để thứ tự từ điển bảo toàn thứ tự số học, nếu thuật toán cần tính chất đó.

Với số âm, số nguyên độ dài thay đổi hoặc số có dấu, việc bảo toàn thứ tự phức tạp hơn và phải xét quy tắc mã hóa cụ thể. Không thể giả định rằng mọi biểu diễn nhị phân hoặc văn bản đều sắp xếp đúng theo giá trị khi so sánh từ điển.

## 7. Miền khóa trong tìm kiếm và bảng băm

Tìm kiếm chính xác thường nhận một khóa truy vấn `q` và tìm phần tử có `keyOf(record) = q`. Để phép tìm kiếm có nghĩa, cần xác định:

- Khóa thuộc kiểu và miền nào?
- Hai khóa được xem là bằng nhau theo quy tắc nào?
- Khóa có duy nhất không?
- Có cần trả về một kết quả hay tất cả kết quả trùng khóa?
- Truy vấn có thể chứa khóa ngoài miền hiện tại không?

Với bảng băm, hàm băm chuyển khóa thành một giá trị dùng để chọn vị trí lưu trữ. Hàm băm phải nhất quán với quan hệ bằng nhau: nếu hai khóa được xem là bằng nhau thì chúng phải có cùng giá trị băm. Hai khóa khác nhau vẫn có thể cho cùng giá trị băm; hiện tượng đó gọi là va chạm và cần được xử lý.

Miền khóa cũng ảnh hưởng đến thiết kế hàm băm. Khóa số nguyên có thể được trộn bit; khóa chuỗi thường cần kết hợp các ký hiệu; khóa tổ hợp cần băm các thành phần theo thứ tự và quy tắc rõ ràng. Hiệu năng trung bình của bảng băm phụ thuộc vào phân bố khóa, hàm băm và chiến lược xử lý va chạm, không chỉ phụ thuộc số phần tử.

## 8. Miền khóa của chuỗi và cấu trúc tiền tố

Khi khóa là chuỗi trên bảng chữ cái `Σ`, có thể phân tích theo:

- `n`: số chuỗi hoặc số bản ghi.
- `m`: độ dài tối đa của một chuỗi theo đơn vị đang xét.
- `L`: tổng độ dài của tất cả chuỗi, `L = Σ |sᵢ|`.
- `|Σ|`: số ký hiệu trong bảng chữ cái.

Nếu so sánh hai chuỗi, chi phí có thể tỷ lệ với số ký hiệu cần kiểm tra cho đến vị trí khác nhau đầu tiên hoặc đến hết chuỗi ngắn hơn. Vì vậy, so sánh chuỗi không nhất thiết là `O(1)`. Với dữ liệu văn bản lớn, `L` thường mô tả lượng dữ liệu tốt hơn chỉ số lượng chuỗi `n`.

Trie khai thác các tiền tố chung của khóa chuỗi. Với một khóa dài `m`, thao tác tìm kiếm thường cần thời gian `O(m)` nếu mỗi bước truy cập con có chi phí hằng số theo mô hình cấu trúc đã chọn. Bộ nhớ phụ thuộc số nút được tạo và cách biểu diễn các nhánh; nếu dùng mảng con có `|Σ|` vị trí tại mỗi nút, miền chữ cái lớn có thể làm cấu trúc tốn nhiều bộ nhớ. Bảng con thưa hoặc cấu trúc từ điển có thể phù hợp hơn.

## 9. Chọn tham số kích thước phù hợp

Một bài toán có thể cần nhiều tham số cùng lúc. Chẳng hạn, với `n` bản ghi có khóa chuỗi, ta có thể cần cả số bản ghi `n`, tổng độ dài ký hiệu `L`, độ dài tối đa `m` và kích thước bảng chữ cái `|Σ|`. Với khóa số nguyên, có thể cần số phần tử `n`, số bit tối đa `b` và độ rộng miền khóa `R`.

| Loại dữ liệu | Tham số nên xem xét | Ví dụ chi phí có thể phụ thuộc |
| --- | --- | --- |
| Mảng số nguyên bị chặn | `n`, miền khóa `R` | Sắp xếp đếm `O(n + R)` |
| Số nguyên độ dài tùy ý | `n`, tổng số bit `L` hoặc độ dài tối đa `b` | Cộng số lớn, so sánh và nhân số nguyên |
| Tập chuỗi | `n`, `m`, tổng độ dài `L`, `|Σ|` | So sánh chuỗi, trie, xử lý văn bản |
| Đồ thị | `|V|`, `|E|`, miền nhãn đỉnh | Duyệt đồ thị, lưu trữ và tra cứu đỉnh |
| Bản ghi có khóa | `n`, số khóa phân biệt, độ dài khóa | Sắp xếp, tìm kiếm, bảng băm |

Kích thước đầu vào cần phản ánh lượng thông tin mà thuật toán phải đọc và xử lý. Nếu một thuật toán chỉ nhận `n` làm tham số nhưng chi phí mỗi phép so sánh phụ thuộc độ dài khóa, phân tích theo `n` riêng lẻ sẽ thiếu thông tin.

## 10. Quy trình xác định miền trước khi phân tích

Khi nhận một bài toán mới, hãy thực hiện các bước sau:

1. Liệt kê từng trường đầu vào và miền giá trị hợp lệ của nó.
2. Ghi rõ ràng buộc như miền số, giới hạn độ dài, tính duy nhất hoặc khả năng trùng lặp.
3. Xác định bảng chữ cái và đơn vị đo chuỗi: bit, byte, điểm mã, ký hiệu hay phần tử.
4. Mô tả cách mã hóa và giải mã; kiểm tra mã hóa có phân biệt được các giá trị và có xác định ranh giới hay không.
5. Xác định khóa mà thuật toán dùng, hàm trích khóa, quan hệ bằng nhau và thứ tự khóa.
6. Chọn tham số kích thước phản ánh số phần tử, độ dài biểu diễn và độ rộng miền khóa.
7. Kiểm tra thuật toán có dựa vào giả định miền hẹp, khóa duy nhất, thứ tự đã sắp xếp hoặc phân bố dữ liệu nào không.

Quy trình có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Đọc đặc tả bài toán] --> B[Xác định miền giá trị hợp lệ]
    B --> C[Xác định bảng chữ cái và cách mã hóa]
    C --> D[Xác định miền khóa và phép so sánh]
    D --> E[Chọn tham số kích thước đầu vào]
    E --> F[Kiểm tra giả định của thuật toán]
    F --> G[Phân tích thời gian và bộ nhớ]
```

## 11. Những ngộ nhận cần tránh

- **“Miền giá trị là kiểu dữ liệu.”** Kiểu dữ liệu chỉ cho biết khả năng biểu diễn; miền hợp lệ còn phụ thuộc đặc tả và ràng buộc nghiệp vụ.
- **“Bảng chữ cái chỉ dùng cho ngôn ngữ tự nhiên.”** Bất kỳ chuỗi mã hóa nào cũng được tạo từ một bảng ký hiệu, kể cả bit, chữ số, ký tự DNA hoặc điểm mã Unicode.
- **“Khóa luôn duy nhất.”** Nhiều bản ghi có thể có cùng khóa; thuật toán phải đáp ứng đúng yêu cầu trả về một hay nhiều kết quả.
- **“So sánh hai khóa luôn tốn thời gian hằng số.”** Với số nguyên lớn hoặc chuỗi dài, chi phí so sánh có thể tăng theo độ dài biểu diễn.
- **“Thứ tự từ điển luôn giống thứ tự giá trị.”** Chuỗi thập phân `"10"` đứng trước `"2"` theo thứ tự từ điển nhưng giá trị số học thì ngược lại.
- **“Miền khóa càng nhỏ thì mọi thuật toán càng nhanh.”** Miền hẹp có thể cho phép thuật toán chuyên biệt, nhưng còn phải tính chi phí khởi tạo cấu trúc theo kích thước miền và bộ nhớ cần dùng.
- **“Chỉ cần biết số phần tử `n` là đủ.”** Độ dài chuỗi, số bit, số khóa phân biệt và độ rộng miền khóa có thể ảnh hưởng trực tiếp đến chi phí.

## 12. Danh sách kiểm tra

Trước khi chọn hoặc phân tích thuật toán, hãy tự hỏi:

- Miền giá trị hợp lệ của từng trường đầu vào là gì?
- Miền hợp lệ có nhỏ hơn miền mà kiểu dữ liệu biểu diễn được không?
- Dữ liệu được mã hóa bằng bảng chữ cái nào và mỗi đơn vị được đo ra sao?
- Mã hóa có đơn ánh, giải mã được và phân định ranh giới rõ ràng không?
- Thuật toán dùng khóa nào; khóa có duy nhất hay có thể trùng?
- Quan hệ bằng nhau và thứ tự khóa được định nghĩa như thế nào?
- Chi phí so sánh, băm hoặc xử lý một khóa phụ thuộc độ dài của nó ra sao?
- Miền khóa có đủ hẹp để dùng mảng trực tiếp hoặc sắp xếp đếm không?
- Các tham số `n`, `R`, `b`, `m` hoặc `L` nào cần xuất hiện trong phân tích?

Xác định đúng miền giá trị, bảng chữ cái và miền khóa giúp chuyển đặc tả bài toán thành mô hình đầu vào rõ ràng. Từ mô hình đó, ta mới chọn được cách biểu diễn, thuật toán và thước đo độ phức tạp phù hợp với quy mô dữ liệu thực tế.
