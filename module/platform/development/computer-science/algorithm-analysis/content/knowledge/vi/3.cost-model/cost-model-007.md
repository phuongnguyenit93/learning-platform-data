# Đọc đầu vào, ghi đầu ra và chi phí không thể bỏ qua

Một thuật toán có thể thực hiện rất ít phép tính nhưng chương trình vẫn chạy chậm vì phải đọc một tệp lớn, phân tích cú pháp nhiều bản ghi hoặc ghi ra lượng kết quả khổng lồ. Ngược lại, một thuật toán dùng nhiều phép tính có thể chạy nhanh nếu dữ liệu nằm sẵn trong bộ nhớ và các thao tác được tổ chức tốt. Vì vậy, khi xây dựng mô hình tính chi phí, cần xác định rõ cả công việc xử lý dữ liệu lẫn chi phí đưa dữ liệu vào và đưa kết quả ra khỏi chương trình.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Các mô hình trừu tượng giúp so sánh mức tăng trưởng, còn chi phí vào/ra (I/O) và phép đo thực nghiệm giúp giải thích hành vi của chương trình trên hệ thống thật. Bài này tập trung vào việc đọc đầu vào, chuyển đổi dữ liệu, ghi đầu ra và những cận chi phí phát sinh từ các thao tác đó.

## 1. Ranh giới của phép phân tích chi phí

Trước khi đếm thao tác, hãy xác định chương trình bắt đầu và kết thúc ở đâu trong phép đo. Với một chương trình xử lý tệp, toàn bộ luồng công việc có thể gồm:

```mermaid
flowchart TD
    A[Nhận dữ liệu từ tệp, bàn phím hoặc mạng] --> B[Đọc byte vào bộ đệm]
    B --> C[Giải mã và phân tích cú pháp]
    C --> D[Chuyển đổi thành cấu trúc dữ liệu]
    D --> E[Thực hiện thuật toán]
    E --> F[Tạo và định dạng kết quả]
    F --> G[Ghi kết quả qua bộ đệm]
    G --> H[Đẩy dữ liệu đến tệp, thiết bị hoặc mạng]
```

Ta có thể biểu diễn gần đúng thời gian đầu cuối như sau:

\[
T_{\text{total}} \approx
T_{\text{read}} + T_{\text{parse}} + T_{\text{compute}} +
T_{\text{format}} + T_{\text{write}}.
\]

Đây là cách phân rã để suy nghĩ và đo lường. Trong hệ thống có I/O bất đồng bộ, bộ đệm hoặc xử lý song song, một số công việc có thể chồng lấp nên thời gian thực tế không nhất thiết bằng tổng số học của từng thành phần. Tuy nhiên, mô hình này nhắc ta không bỏ quên các giai đoạn ngoài phần tính toán chính.

Nếu chỉ đo một hàm xử lý trên mảng đã nằm trong RAM, phép đo không bao gồm thời gian đọc tệp hay phân tích cú pháp. Đó có thể là phép đo phù hợp khi nghiên cứu riêng thuật toán, nhưng không đại diện cho thời gian người dùng chờ khi chạy toàn bộ chương trình. Mỗi kết quả đo cần nêu rõ ranh giới này.

## 2. Kích thước đầu vào cần đo bằng gì?

Ký hiệu `n` thường được dùng cho số phần tử đầu vào, nhưng số phần tử không phải lúc nào cũng phản ánh đầy đủ chi phí đọc và phân tích dữ liệu. Cần chọn đơn vị phù hợp với dạng dữ liệu:

| Đại lượng | Ý nghĩa | Khi nào hữu ích |
|---|---|---|
| `n` bản ghi hoặc phần tử | Số đơn vị logic mà thuật toán xử lý | Mảng số, danh sách giao dịch, đỉnh hoặc cạnh đồ thị |
| `S` byte | Kích thước dữ liệu được mã hóa | Tệp văn bản, JSON, dữ liệu mạng, bản ghi có độ dài khác nhau |
| `L` ký tự hoặc token | Số ký tự hay token cần phân tích | Bộ phân tích cú pháp, văn bản, mã nguồn |
| `m` đơn vị đầu ra | Số kết quả cần tạo | Danh sách kết quả, bản ghi được lọc, đường đi |
| `B` phần tử hoặc byte mỗi khối | Kích thước một lần truyền dữ liệu theo mô hình I/O | Tệp lớn, cơ sở dữ liệu, bộ nhớ ngoài |

Ví dụ, hai tệp có cùng một triệu bản ghi nhưng một tệp chứa số nguyên ngắn, tệp kia chứa chuỗi JSON dài có thể có số byte và chi phí phân tích rất khác nhau. Khi dữ liệu có độ dài biến thiên, nên báo cáo cả số bản ghi và kích thước byte.

## 3. Chi phí đọc đầu vào

Đọc đầu vào không chỉ là lấy dữ liệu từ thiết bị lưu trữ. Một chương trình thường phải đưa byte vào bộ đệm, tách trường, giải mã ký tự, kiểm tra định dạng và chuyển văn bản thành kiểu dữ liệu mà thuật toán sử dụng.

### 3.1. Đọc byte và chi phí truyền dữ liệu

Nếu cần đọc toàn bộ một đầu vào có kích thước `S` byte, lượng dữ liệu phải được chuyển vào chương trình là `S` byte. Trong trường hợp không có bản sao hay chỉ mục giúp bỏ qua dữ liệu, thời gian đọc tăng theo lượng byte cần truyền và đặc tính của thiết bị hoặc kết nối.

Đọc tuần tự thường tận dụng được bộ đệm và khả năng truyền theo khối. Đọc ngẫu nhiên ở nhiều vị trí có thể phát sinh nhiều lần định vị hoặc yêu cầu I/O riêng, đặc biệt khi dữ liệu nằm trên thiết bị có độ trễ truy cập lớn. Vì vậy, cùng một lượng byte nhưng thứ tự truy cập khác nhau có thể tạo ra thời gian rất khác nhau.

### 3.2. Phân tích cú pháp và chuyển đổi kiểu

Giả sử đầu vào là các số nguyên được viết dưới dạng văn bản. Chương trình cần xác định ranh giới token, kiểm tra token hợp lệ và chuyển từng chuỗi byte thành số nguyên. Những bước này tiêu tốn CPU và có thể cần bộ nhớ tạm.

Một cách đọc nhanh trong Python là:

```python
import sys

data = sys.stdin.buffer.read().split()
values = [int(token) for token in data]
```

Cách này đơn giản và có thể hiệu quả với đầu vào vừa phải. Tuy nhiên, `read()` giữ toàn bộ byte đầu vào trong bộ nhớ; `split()` tạo các token; danh sách `values` lại giữ các số đã chuyển đổi. Đỉnh bộ nhớ có thể lớn hơn nhiều lần kích thước tệp. Phân tích thời gian chỉ đếm số phép tính của thuật toán sau bước này sẽ bỏ sót một phần đáng kể công việc và bộ nhớ.

Nếu đầu vào lớn, có thể đọc và xử lý từng dòng để giới hạn dữ liệu tạm:

```python
import sys

def main():
    first_line = sys.stdin.buffer.readline()
    if not first_line:
        return

    n = int(first_line)
    total = 0
    for _ in range(n):
        line = sys.stdin.buffer.readline()
        total += int(line)

    sys.stdout.write(f"{total}\n")

if __name__ == "__main__":
    main()
```

Ví dụ này giả định số lượng phần tử nằm trên dòng đầu và mỗi số nằm trên một dòng riêng. Nó chỉ giữ một dòng và biến tích lũy ngoài bộ đệm I/O, nên bộ nhớ phụ trợ của logic xử lý là `O(1)` nếu độ dài mỗi dòng bị chặn. Nếu dữ liệu có nhiều token trên một dòng hoặc bản ghi rất dài, cần chọn chiến lược đọc phù hợp với định dạng thực tế.

### 3.3. Đọc tất cả hay xử lý theo luồng?

| Cách đọc | Ưu điểm | Chi phí cần lưu ý |
|---|---|---|
| Đọc toàn bộ rồi phân tích | Mã ngắn, truy cập dữ liệu dễ dàng, có thể giảm số lần gọi đọc | Bộ nhớ thường tỷ lệ với toàn bộ đầu vào và các bản sao trung gian |
| Đọc từng dòng hoặc từng khối | Giới hạn bộ nhớ, có thể bắt đầu xử lý sớm | Cần xử lý trạng thái giữa các khối và tuân thủ định dạng dữ liệu |
| Đọc ngẫu nhiên theo vị trí | Hữu ích khi chỉ cần một phần dữ liệu và có chỉ mục | Có thể phát sinh nhiều lần I/O nhỏ, chi phí định vị và cache miss |

Xử lý theo luồng phù hợp khi có thể tính kết quả từ trạng thái tóm tắt. Ví dụ, tính tổng, đếm số bản ghi hoặc tìm giá trị lớn nhất có thể cập nhật một biến sau mỗi phần tử. Một số bài toán cần truy cập lại dữ liệu hoặc sắp xếp toàn bộ bản ghi có thể cần bộ nhớ ngoài, tệp tạm hoặc cấu trúc dữ liệu hỗ trợ truy cập nhiều lượt.

## 4. Chi phí ghi đầu ra

Sau khi tính xong, chương trình còn phải chuyển kết quả thành dạng có thể lưu trữ hoặc truyền đi. Nếu kết quả là số nguyên, việc định dạng thành chuỗi cũng có chi phí. Nếu kết quả là danh sách lớn, lượng byte cần ghi có thể trở thành phần tốn thời gian nhất.

Giả sử đầu ra có `L` byte. Dù thuật toán tính ra kết quả rất nhanh, chương trình vẫn phải tạo và chuyển `L` byte đến đích nếu hợp đồng đầu ra yêu cầu đầy đủ nội dung đó. Vì vậy, chi phí ghi có cận dưới tỷ lệ với kích thước đầu ra. Trong mô hình xử lý theo khối, cần ít nhất `⌈L/B⌉` lần truyền khối nếu `L > 0`.

Ví dụ, nếu thuật toán lọc một triệu bản ghi và phải in tất cả bản ghi được giữ lại, thời gian tạo kết quả và ghi dữ liệu có thể lớn hơn thời gian kiểm tra điều kiện lọc. Nếu chỉ cần trả về số lượng bản ghi thỏa mãn, đầu ra có thể chỉ là một số nguyên ngắn; cận dưới ghi đầu ra lúc đó nhỏ hơn nhiều.

### 4.1. Bộ đệm đầu ra

Ghi từng ký tự hoặc gọi thao tác ghi nhỏ liên tục có thể tạo nhiều chi phí gọi hàm hoặc hệ thống. Bộ đệm gom các phần nhỏ thành khối lớn hơn, giảm số lần chuyển dữ liệu. Nhiều thư viện chuẩn đã tự động đệm đầu ra, nhưng gọi `flush` sau mỗi dòng có thể làm mất lợi ích đó.

Trong Python, có thể ghi tuần tự:

```python
import sys

for result in results:
    sys.stdout.write(f"{result}\n")
```

Hoặc gom kết quả rồi ghi một lần:

```python
output = "\n".join(map(str, results))
sys.stdout.write(output + "\n")
```

Cách thứ hai có thể giảm chi phí gọi ghi, nhưng chuỗi đầu ra hoàn chỉnh cần thêm bộ nhớ tỷ lệ với kích thước kết quả. Với lượng dữ liệu lớn, có thể ghi theo từng nhóm có kích thước giới hạn để cân bằng số lần ghi và bộ nhớ tạm.

### 4.2. Kích thước đầu ra là một phần của bài toán

Khi mô tả độ phức tạp, cần phân biệt số kết quả logic và số byte sau khi định dạng. Một số nguyên nhỏ chỉ cần ít byte, trong khi một số nguyên lớn có thể cần nhiều chữ số; chuỗi Unicode có thể chiếm số byte khác số ký tự; định dạng JSON còn thêm dấu ngoặc, dấu phẩy và tên trường.

Nếu bài toán yêu cầu xuất `m` bản ghi, thời gian tạo và ghi đầu ra ít nhất phải tỷ lệ với tổng độ dài biểu diễn của các bản ghi đó. Nếu chỉ yêu cầu một giá trị tổng hợp, không nên tự tạo toàn bộ danh sách trung gian khi không cần thiết.

## 5. Mô hình I/O theo khối

Mô hình RAM thường giả định dữ liệu đã nằm trong bộ nhớ chính và một lần truy cập ô nhớ có chi phí hằng số. Giả định này hữu ích để phân tích thuật toán, nhưng không mô tả đầy đủ tình huống dữ liệu lớn hơn RAM. Với tệp lớn hoặc cơ sở dữ liệu, ta có thể dùng **mô hình I/O** (còn gọi là mô hình bộ nhớ ngoài).

Mô hình này dùng hai tham số:

- `M`: dung lượng bộ nhớ chính có thể dùng, đo bằng số phần tử hoặc số từ dữ liệu.
- `B`: số phần tử được chuyển trong một khối giữa bộ nhớ chính và bộ nhớ ngoài.

Một lần đọc hoặc ghi một khối được tính là một phép truyền I/O. Phân tích tập trung vào số lần truyền khối, bởi một lần truy cập thiết bị thường có chi phí đáng kể và hệ thống thường chuyển dữ liệu theo khối.

### 5.1. Quét tuần tự

Với `n` phần tử được lưu liên tiếp, quét tuần tự cần đọc xấp xỉ `n/B` khối. Bỏ qua hằng số làm tròn ở đầu và cuối, số phép truyền I/O là:

\[
\operatorname{Scan}(n) = \Theta\left(1 + \frac{n}{B}\right).
\]

Nếu thuật toán đọc toàn bộ `n` phần tử rồi ghi toàn bộ `n` phần tử, số phép truyền khối có bậc `\Theta(n/B)` cho lượt đọc và lượt ghi. Khi `B` lớn, một lần truyền khối đưa nhiều phần tử vào bộ nhớ, nên số phép I/O nhỏ hơn số phần tử.

### 5.2. Truy cập ngẫu nhiên

Nếu mỗi lần cần một phần tử ở một khối khác nhau, thuật toán có thể cần gần một phép I/O cho mỗi lần truy cập trong trường hợp xấu. Bộ nhớ đệm có thể giữ lại những khối đã đọc và giảm số lần truyền thực tế nếu truy cập lặp lại có tính cục bộ. Vì vậy, số lần truy cập logic và số lần truyền khối không nhất thiết bằng nhau.

### 5.3. Sắp xếp dữ liệu lớn hơn bộ nhớ chính

Khi toàn bộ dữ liệu không vừa RAM, thuật toán sắp xếp ngoài thường đọc từng đoạn vừa bộ nhớ, sắp xếp đoạn đó, ghi thành các dãy đã sắp xếp rồi trộn nhiều dãy theo từng lượt. Trong mô hình I/O chuẩn, với giả định bộ nhớ đủ chứa ít nhất một số khối và thao tác trộn được tổ chức phù hợp, số phép truyền khối có bậc:

\[
\Theta\left(\frac{n}{B}\left(1 +
\log_{M/B}\frac{n}{B}\right)\right).
\]

Biểu thức này mô tả chi phí I/O của sắp xếp ngoài trong mô hình lý tưởng hóa; chi tiết triển khai, kích thước bản ghi, bộ đệm, tệp tạm và phần cứng có thể ảnh hưởng hằng số và hiệu năng thực tế. Nó cho thấy việc tận dụng mỗi lần truyền để xử lý cả khối dữ liệu là yếu tố quan trọng.

## 6. Cận dưới do phải đọc và ghi dữ liệu

Một số chi phí không thể loại bỏ bằng cách tối ưu vòng lặp, bởi chúng xuất phát từ yêu cầu của bài toán.

### 6.1. Cận dưới đọc đầu vào

Giả sử đầu vào gồm `n` giá trị độc lập và bất kỳ giá trị nào cũng có thể làm thay đổi câu trả lời. Nếu không có chỉ mục, bản tóm tắt đã tính trước hoặc thông tin bổ sung cho phép bỏ qua dữ liệu, thuật toán phải kiểm tra mọi giá trị trong trường hợp xấu nhất. Trong mô hình RAM, điều này tạo cận dưới `Ω(n)` lần kiểm tra. Trong mô hình I/O tuần tự, đọc `n` phần tử đòi hỏi `Ω(1 + n/B)` phép truyền khối.

Ví dụ, để tìm giá trị lớn nhất trong một dãy chưa có thông tin bổ sung, nếu bỏ qua một phần tử thì phần tử đó có thể lớn hơn tất cả phần tử đã xem. Do đó thuật toán phải xem mọi phần tử; đồng thời cần ít nhất `n - 1` phép so sánh để xác định cực đại trong mô hình so sánh.

### 6.2. Cận dưới ghi đầu ra

Nếu đầu ra bắt buộc chứa `L` byte, hệ thống phải ghi hoặc truyền `L` byte đó. Vì vậy, thời gian và số phép truyền dữ liệu có cận dưới theo kích thước đầu ra. Một thuật toán có thể giảm thời gian tính toán, nhưng không thể xuất đầy đủ một danh sách lớn trong thời gian nhỏ hơn mức cần thiết để tạo và chuyển chính danh sách đó.

Không phải bài toán nào cũng cần đọc hoặc xuất toàn bộ dữ liệu. Nếu đầu vào có chỉ mục phù hợp, có thể truy vấn một vùng nhỏ. Nếu đầu ra chỉ là một số đếm, không cần xuất từng bản ghi. Cận dưới luôn phụ thuộc vào đặc tả và giả định về thông tin sẵn có.

## 7. Ví dụ: tìm giá trị lớn nhất trong tệp

Giả sử một tệp chứa `n` số nguyên, mỗi số nằm trên một dòng. Cần tìm giá trị lớn nhất và chỉ xuất một số.

```python
import sys

def main():
    first = sys.stdin.buffer.readline()
    if not first:
        return

    maximum = int(first)
    for line in sys.stdin.buffer:
        value = int(line)
        if value > maximum:
            maximum = value

    sys.stdout.write(f"{maximum}\n")

if __name__ == "__main__":
    main()
```

Đoạn mã giả định tệp không rỗng. Nếu bài toán cho phép tệp rỗng, đặc tả cần quy định kết quả tương ứng, chẳng hạn báo không có dữ liệu.

Với tệp không rỗng, chương trình đọc từng dòng, chuyển đổi thành số nguyên và cập nhật biến `maximum`. Nó không cần lưu toàn bộ dãy trong RAM. Nếu mỗi dòng có độ dài bị chặn, bộ nhớ phụ trợ của thuật toán là `O(1)` ngoài bộ đệm đọc và một số đối tượng tạm. Số lần so sánh trong trường hợp xấu nhất là `n - 1`, nên phần tính toán là `Θ(n)`.

Tuy nhiên, chương trình vẫn phải đọc toàn bộ dữ liệu vì bất kỳ số nào chưa đọc cũng có thể là số lớn nhất. Nếu tệp có `S` byte, chi phí truyền dữ liệu đầu vào tỷ lệ với `S`; chi phí phân tích cú pháp cũng tăng theo số ký tự cần chuyển đổi. Đầu ra chỉ là một số nên lượng dữ liệu ghi rất nhỏ so với đầu vào. Ví dụ này cho thấy đọc đầu vào có thể chi phối chi phí dù thuật toán chỉ giữ một biến cực đại.

## 8. Tối ưu I/O mà vẫn giữ đúng đặc tả

Khi chương trình bị giới hạn bởi I/O, có thể xem xét một số hướng sau:

- **Đọc tuần tự và theo khối:** tận dụng bộ đệm lớn, giảm truy cập rời rạc và hạn chế các lần gọi đọc nhỏ.
- **Xử lý ngay khi đọc:** cập nhật trạng thái tóm tắt nếu bài toán cho phép, tránh giữ toàn bộ đầu vào.
- **Chỉ phân tích trường cần thiết:** tránh giải mã hoặc chuyển đổi dữ liệu không tham gia vào kết quả.
- **Dùng định dạng phù hợp:** định dạng nhị phân có thể giảm số byte và chi phí phân tích so với văn bản trong một số hệ thống, nhưng cần cân nhắc khả năng tương thích và tính dễ kiểm tra.
- **Ghi theo bộ đệm:** gom kết quả thành nhóm hợp lý, hạn chế flush sau mỗi bản ghi.
- **Giảm lượng đầu ra khi đặc tả cho phép:** xuất kết quả tổng hợp hoặc chỉ các trường cần thiết, nhưng không được lược bỏ nội dung mà hợp đồng đầu ra yêu cầu.
- **Tận dụng chỉ mục hoặc tiền xử lý:** nếu nhiều truy vấn lặp lại trên cùng dữ liệu, xây dựng chỉ mục có thể giảm lượng dữ liệu phải đọc cho mỗi truy vấn; cần tính cả chi phí tạo và cập nhật chỉ mục.

Mọi tối ưu cần được kiểm tra về tính đúng đắn. Chẳng hạn, xử lý theo luồng phải giữ trạng thái đủ để kết quả giống với xử lý toàn bộ; đổi sang định dạng nhị phân phải bảo đảm cách mã hóa, thứ tự byte và kiểu dữ liệu được hiểu nhất quán.

## 9. Đo chi phí đầu cuối và diễn giải kết quả

Để biết I/O có thực sự là nút thắt hay không, hãy đo cả thời gian toàn chương trình và các thành phần chính. Một phép thử hữu ích có thể ghi nhận:

| Chỉ số | Điều cần mô tả |
|---|---|
| Thời gian đầu cuối | Từ lúc bắt đầu nhận đầu vào đến khi kết quả được ghi xong theo ranh giới đã chọn |
| Thời gian phân tích | Đọc byte, tách token, giải mã và chuyển đổi kiểu |
| Thời gian tính toán | Phần thực hiện logic thuật toán trên dữ liệu đã chuẩn bị |
| Thời gian ghi | Định dạng và ghi kết quả; xác định có tính thời gian flush hay không |
| Lượng dữ liệu đọc/ghi | Số byte, số bản ghi và kích thước đầu ra |
| Bộ nhớ đỉnh | Bao gồm byte đầu vào, token, cấu trúc dữ liệu và bộ đệm đầu ra |

Nên thử nhiều kích thước đầu vào và nhiều dạng dữ liệu. Một tệp có ít bản ghi dài có thể tạo chi phí phân tích khác tệp có nhiều bản ghi ngắn. Đo lặp lại trong môi trường được kiểm soát, ghi lại thiết bị lưu trữ, cache, hệ điều hành và phiên bản chương trình. Nếu dữ liệu đã nằm trong cache hệ thống ở lần chạy sau, thời gian đọc có thể khác lần chạy đầu; cần nói rõ đang đo trạng thái lạnh hay ấm.

Khi so sánh hai thuật toán, nên báo cáo cả phép đo phần lõi và phép đo đầu cuối nếu cả hai đều có ý nghĩa. Phép đo phần lõi giúp hiểu hiệu quả tính toán; phép đo đầu cuối phản ánh trải nghiệm thực tế. Nếu đầu vào và đầu ra giống nhau, phần I/O có thể làm giảm chênh lệch giữa hai thuật toán hoặc thậm chí khiến thứ tự hiệu năng quan sát được khác dự đoán từ độ phức tạp tính toán.

## 10. Quy trình xây dựng mô hình chi phí đầy đủ

Khi phân tích một chương trình xử lý dữ liệu, hãy lần lượt xác định:

1. **Đầu vào và đầu ra:** dữ liệu đến từ đâu, có bao nhiêu bản ghi và byte, kết quả phải chứa gì?
2. **Ranh giới đo:** thời gian bắt đầu từ lúc mở tệp, nhận byte, hay khi dữ liệu đã nằm trong RAM? Kết thúc khi tạo chuỗi kết quả hay khi dữ liệu được đẩy đến đích?
3. **Mô hình tính toán:** dùng mô hình RAM để đếm thao tác CPU, mô hình I/O để đếm truyền khối, hoặc kết hợp cả hai?
4. **Chi phí đọc và phân tích:** có bao nhiêu byte phải đọc, token phải tách và giá trị phải chuyển đổi?
5. **Chi phí thuật toán:** số phép so sánh, cập nhật, truy cập bộ nhớ và lượng bộ nhớ phụ trợ là bao nhiêu?
6. **Chi phí tạo và ghi đầu ra:** có bao nhiêu kết quả, dài bao nhiêu byte, cần bộ đệm hay lưu toàn bộ kết quả?
7. **Cận dưới:** bài toán bắt buộc phải xem bao nhiêu dữ liệu và phải tạo bao nhiêu đầu ra?
8. **Kiểm chứng thực nghiệm:** đo các thành phần và toàn bộ chương trình trên dữ liệu đại diện.

Một mô hình chi phí tốt làm rõ đơn vị đo và giả định. Nếu phân tích trên mảng đã nằm trong RAM, hãy nói rõ I/O đã được loại khỏi ranh giới đo. Nếu xử lý tệp lớn, cần tính cả byte đọc, byte ghi và số lần truyền khối. Khi đó, ta có thể nhận ra giới hạn đến từ thuật toán, từ cách tổ chức I/O hay từ chính lượng thông tin mà bài toán yêu cầu xử lý.
