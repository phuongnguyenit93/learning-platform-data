# Radix sort theo số lượt, cơ số và độ dài khóa

Radix sort sắp xếp khóa bằng cách xử lý lần lượt từng chữ số hoặc từng ký hiệu của khóa. Thay vì so sánh hai khóa hoàn chỉnh, thuật toán phân nhóm phần tử theo một vị trí chữ số, rồi tiếp tục ở vị trí khác. Với cách sắp xếp ổn định ở mỗi lượt, thứ tự đã thiết lập ở các lượt trước được bảo toàn khi xử lý những chữ số có ý nghĩa lớn hơn.

Thời gian chạy phụ thuộc vào ba đại lượng chính: số phần tử `n`, cơ số `R` của mỗi chữ số và số lượt `p` cần xử lý để bao phủ độ dài khóa. Với khóa có độ dài cố định `p` chữ số trong cơ số `R`, dùng counting sort ổn định cho mỗi lượt, thời gian thường là `O(p(n+R))` và bộ nhớ phụ trợ `O(n+R)`. Vì vậy, nói Radix sort là `O(n)` chỉ hợp lý khi số lượt và chi phí mỗi lượt được xem là hằng số.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích thuật toán cần tính đến cách biểu diễn đầu vào và chi phí thao tác trên từng chữ số. Bài này xây dựng mô hình theo số lượt, cơ số và độ dài khóa; giải thích LSD Radix sort, lựa chọn cơ số, khóa có độ dài biến thiên, cách xử lý số nguyên có dấu và những điều kiện để Radix sort có lợi thế so với thuật toán sắp xếp dựa trên so sánh.

## 1. Ý tưởng của Radix sort

Giả sử mỗi khóa là một chuỗi gồm nhiều chữ số. Radix sort phân loại các khóa theo một chữ số tại một vị trí. Sau đó thuật toán chuyển sang vị trí khác, sử dụng một phép phân loại ổn định để không phá vỡ thứ tự đã có.

Có hai hướng xử lý phổ biến:

- **LSD (Least Significant Digit first):** bắt đầu từ chữ số ít quan trọng nhất, thường là chữ số bên phải, rồi đi dần sang chữ số quan trọng hơn. Mỗi lượt phải ổn định.
- **MSD (Most Significant Digit first):** bắt đầu từ chữ số quan trọng nhất, phân chia thành các nhóm rồi xử lý đệ quy từng nhóm theo các chữ số tiếp theo.

LSD thuận tiện khi khóa có độ dài cố định và có thể dùng một lượt counting sort ổn định cho mỗi vị trí. MSD có thể bỏ qua một số phần khóa phía sau nếu các nhóm đã được phân biệt sớm, nên thường phù hợp với khóa chuỗi có độ dài biến thiên hoặc truy vấn tiền tố.

## 2. Các tham số trong mô hình chi phí

Gọi:

- `n`: số bản ghi hoặc khóa cần sắp xếp.
- `R`: cơ số Radix, tức số giá trị có thể có của một chữ số trong một lượt.
- `p`: số chữ số cần xử lý cho mỗi khóa trong biểu diễn cơ số `R`.
- `w`: độ dài khóa theo bit, nếu khóa là số nguyên hoặc chuỗi bit.
- `b`: số bit được gom vào một chữ số, với `R = 2^b`.
- `L_i`: độ dài khóa thứ `i` theo đơn vị ký hiệu, nếu khóa có độ dài biến thiên.
- `L_max`: độ dài khóa lớn nhất.

Với khóa số không dấu có độ rộng `w` bit và mỗi lượt xử lý `b` bit, số lượt là:

`p = ceil(w / b) = ceil(w / log2(R))`.

Với khóa đã biểu diễn thành đúng `p` chữ số trong cơ số `R`, ta có thể viết:

`T(n,p,R) = O(p(n+R))`.

Trong công thức này, `O(n)` là chi phí phân loại và ghi lại `n` phần tử trong một lượt; `O(R)` là chi phí khởi tạo và quét các bucket đếm. Nếu mỗi chữ số được trích xuất trong thời gian hằng số, tổng `p` lượt cho ra cận trên nêu trên.

Đối với các khóa có độ dài biến thiên, `p` thường được thay bằng `L_max` nếu mỗi lượt xử lý một ký hiệu. Tổng độ dài đầu vào `S = Σ L_i` cũng cần được theo dõi vì nó là lượng dữ liệu phải đọc ít nhất một lần.

## 3. LSD Radix sort với counting sort ổn định

Ở mỗi lượt LSD, ta sắp xếp các phần tử theo chữ số hiện tại. Counting sort phù hợp vì chữ số nằm trong miền nhỏ từ `0` đến `R-1`. Tính ổn định bảo đảm hai phần tử có cùng chữ số hiện tại giữ nguyên thứ tự tương đối đã có từ các lượt trước.

Ví dụ, xét các số thập phân:

`329, 457, 657, 839, 436, 720, 355`.

- Sau lượt hàng đơn vị: `720, 355, 436, 457, 657, 329, 839`.
- Sau lượt hàng chục: `720, 329, 436, 839, 355, 457, 657`.
- Sau lượt hàng trăm: `329, 355, 436, 457, 657, 720, 839`.

Kết quả cuối cùng là dãy tăng dần. Nếu một lượt không ổn định, thứ tự đã thiết lập theo các chữ số ít quan trọng hơn có thể bị phá vỡ và kết quả cuối cùng không còn được bảo đảm đúng.

### Mã giả

```text
LSD-RADIX-SORT(A, p, R)
    for position = 0 .. p-1:
        STABLE-COUNTING-SORT(A, position, R)
```

Với khóa số không dấu, chữ số ở vị trí `position` có thể được lấy bằng:

`digit(x, position) = floor(x / R^position) mod R`.

Trong triển khai thực tế, nên tránh tính lũy thừa lặp lại trong mỗi lần trích chữ số; có thể dùng dịch bit khi `R` là lũy thừa của 2, hoặc duy trì hệ số chia theo lượt.

### Counting sort ổn định cho một lượt

```python
def stable_digit_pass(items, digit, radix):
    count = [0] * radix
    output = [None] * len(items)

    for item in items:
        count[digit(item)] += 1

    for d in range(1, radix):
        count[d] += count[d - 1]

    for item in reversed(items):
        d = digit(item)
        count[d] -= 1
        output[count[d]] = item

    return output
```

Đoạn mã giả định `digit(item)` trả về số nguyên trong khoảng `0..radix-1`. Vòng lặp phân phối đi từ cuối về đầu để giữ tính ổn định khi `count[d]` là vị trí kết thúc của nhóm chữ số `d`. Một cách cài đặt khác có thể dùng vị trí bắt đầu và đi xuôi; điều cốt yếu là giữ nguyên thứ tự tương đối của các phần tử có cùng chữ số.

## 4. Phân tích thời gian và bộ nhớ

Một lượt counting sort thực hiện:

1. Khởi tạo mảng đếm có `R` ô: `O(R)`.
2. Đếm chữ số của `n` phần tử: `O(n)`.
3. Tính tổng tiền tố trên mảng đếm: `O(R)`.
4. Phân phối `n` phần tử vào mảng đầu ra: `O(n)`.

Vì vậy, một lượt tốn `O(n+R)`. Nếu có `p` lượt:

`T(n,p,R) = O(p(n+R))`.

Counting sort ổn định cần mảng đầu ra `O(n)` và mảng đếm `O(R)`, nên bộ nhớ phụ trợ là:

`S(n,R) = O(n+R)`.

Đây là cận cho cách triển khai dùng mảng phụ. Một số biến thể phân phối tại chỗ có thể giảm bộ nhớ phụ, nhưng thường có cách tổ chức phức tạp hơn và phải phân tích riêng tính ổn định cũng như chi phí hoán đổi.

### Khi nào có thể viết Radix sort là tuyến tính?

Nếu `p` và `R` được cố định độc lập với `n`, thì `O(p(n+R)) = O(n)`. Chẳng hạn, sắp xếp số nguyên 32-bit với một cơ số cố định có số lượt hữu hạn không đổi theo số phần tử.

Nếu độ dài khóa tăng theo `n`, hoặc cơ số cũng tăng theo `n`, không thể bỏ các đại lượng này. Cận tổng quát phải giữ dạng `O(p(n+R))`. Với chuỗi có độ dài lớn, số lượt có thể là `L_max`; khi đó thời gian là `O(L_max(n+R))` trong mô hình mỗi ký hiệu được truy cập trong `O(1)`.

## 5. Lựa chọn cơ số: ít lượt hay ít chi phí mỗi lượt?

Cơ số `R` quyết định số giá trị của một chữ số. Cơ số lớn gom nhiều bit vào mỗi lượt, do đó giảm số lượt; đổi lại, mảng đếm có nhiều bucket hơn và cần nhiều thời gian khởi tạo/quét cũng như nhiều bộ nhớ.

Nếu khóa có `w` bit và `R=2^b`, số lượt là `p=ceil(w/b)`. Cận thời gian:

`T = O(ceil(w/b) · (n + 2^b))`.

Bảng sau minh họa với khóa 32-bit. Các con số là số lượt và số bucket của một lượt, không phải thời gian chạy đo được:

| Số bit mỗi chữ số `b` | Cơ số `R=2^b` | Số lượt `p=ceil(32/b)` |
|---:|---:|---:|
| 1 | 2 | 32 |
| 4 | 16 | 8 |
| 8 | 256 | 4 |
| 11 | 2.048 | 3 |
| 16 | 65.536 | 2 |

Cơ số 2 có bucket ít nhưng phải quét dữ liệu nhiều lần. Cơ số 65.536 chỉ cần hai lượt nhưng mỗi lượt phải khởi tạo và quét một bảng đếm rất lớn. Với `n` nhỏ, chi phí `R` có thể lớn hơn đáng kể chi phí xử lý phần tử.

Vì vậy, cơ số tốt phụ thuộc vào `n`, độ rộng khóa, cache, dung lượng bộ nhớ và chi phí truy cập bucket. Không có một cơ số tối ưu cho mọi dữ liệu và mọi máy.

## 6. Ví dụ tính chi phí với khóa 32-bit

Giả sử cần sắp xếp `n=1.000.000` số nguyên không dấu 32-bit bằng LSD Radix sort, dùng cơ số `R=256` (mỗi lượt xử lý 8 bit).

- Độ rộng khóa `w=32` bit.
- Mỗi chữ số có `b=8` bit, nên `R=2^8=256`.
- Số lượt `p=ceil(32/8)=4`.
- Mỗi lượt có chi phí `O(n+256)`.

Tổng thời gian theo mô hình là:

`O(4(n+256)) = O(n)` với `w` và `R` cố định.

Với cách cài đặt counting sort ổn định, cần mảng đầu ra chứa `n` phần tử và mảng đếm 256 ô. Nếu mỗi phần tử là một số nguyên 4 byte, mảng đầu ra chiếm khoảng 4 MB; mảng đếm rất nhỏ so với nó. Nếu mỗi phần tử là một bản ghi lớn, di chuyển toàn bộ bản ghi bốn lần có thể tốn băng thông bộ nhớ đáng kể; khi đó có thể sắp xếp chỉ số hoặc con trỏ rồi áp dụng hoán vị cho dữ liệu.

## 7. Khóa có độ dài biến thiên

Với các chuỗi hoặc khóa có độ dài khác nhau, số lượt có thể phụ thuộc `L_max`. Cần xác định rõ thứ tự mong muốn, đặc biệt khi một khóa là tiền tố của khóa khác.

Với LSD cho thứ tự từ điển, có thể đệm các khóa ngắn ở bên phải bằng một ký hiệu kết thúc `⊥` nhỏ hơn mọi ký tự hợp lệ, rồi xử lý từ vị trí phải nhất về trái nhất bằng các lượt ổn định. Ví dụ:

| Khóa gốc | Sau khi đệm đến độ dài 3 |
|---|---|
| `a` | `a ⊥ ⊥` |
| `ab` | `a b ⊥` |
| `aba` | `a b a` |

Quy ước `⊥` nhỏ hơn mọi ký tự giúp khóa ngắn đứng trước khóa dài hơn khi một khóa là tiền tố của khóa kia. Ký hiệu đệm phải được xử lý như một bucket riêng và không được trùng với ký tự hợp lệ.

Nếu bảng chữ cái có `R` ký hiệu hợp lệ, bucket cần thêm một giá trị cho ký hiệu kết thúc, hoặc ánh xạ lại các ký hiệu vào miền có chỗ cho sentinel. Với `L_max` là độ dài lớn nhất, cách đệm và chạy đủ các lượt có cận:

`O(L_max(n+R))`.

Trong thực tế, đệm logic thường tốt hơn sao chép toàn bộ chuỗi đã đệm. MSD Radix sort có thể hiệu quả hơn khi khóa biến độ dài và nhiều chuỗi được phân biệt ở các tiền tố ngắn, vì nó không nhất thiết xử lý mọi vị trí của mọi khóa.

## 8. Số nguyên có dấu và thứ tự khóa

Radix sort trực tiếp trên biểu diễn bit không dấu sắp xếp theo giá trị không dấu. Đối với số nguyên có dấu dùng biểu diễn bù hai, thứ tự bit thô thường đặt các số âm sau các số không âm, nên không trùng với thứ tự số học.

Có thể xử lý bằng một trong các cách:

- Tách số âm và không âm; sắp xếp nhóm âm theo thứ tự phù hợp rồi ghép với nhóm không âm.
- Với số nguyên có độ rộng cố định `w` theo bù hai, có thể biến đổi khóa bằng phép XOR với mặt nạ chỉ bật bit dấu: `key' = key XOR 2^(w-1)`. Phép biến đổi này đưa miền số âm về trước miền không âm trong thứ tự không dấu và bảo toàn thứ tự số học trong từng miền.

Phép biến đổi phải được chứng minh bảo toàn thứ tự. Không nên chỉ đổi kiểu dữ liệu rồi giả định Radix sort tự hiểu dấu.

Với số nguyên lớn tùy ý, `w` không cố định. Số lượt phụ thuộc độ dài biểu diễn của giá trị lớn nhất; nếu độ dài được tính theo bit, `p=ceil(w/log2 R)`. Chi phí đọc và xử lý biểu diễn cũng tăng theo `w`.

## 9. LSD và MSD: chọn hướng theo đặc điểm khóa

| Tiêu chí | LSD | MSD |
|---|---|---|
| Hướng xử lý | Từ chữ số ít quan trọng đến quan trọng | Từ chữ số quan trọng nhất xuống |
| Tính ổn định | Mỗi lượt phải ổn định | Có thể dùng phân hoạch theo bucket; yêu cầu ổn định phụ thuộc đặc tả |
| Độ dài khóa | Thuận tiện với khóa cố định; khóa biến độ dài cần sentinel/quy tắc đệm | Tự nhiên hơn với chuỗi có độ dài biến thiên và tiền tố |
| Số lượt | Thường xử lý đủ `p` vị trí | Có thể dừng ở độ sâu cần thiết trong từng bucket |
| Tổ chức | Lặp qua toàn bộ danh sách ở mỗi vị trí | Phân nhóm đệ quy hoặc dùng ngăn xếp bucket |

LSD dễ phân tích: nếu mọi khóa có `p` chữ số và mỗi lượt ổn định tốn `O(n+R)`, tổng thời gian là `O(p(n+R))`. MSD có thể tiết kiệm công việc khi tiền tố phân biệt sớm, nhưng thời gian phụ thuộc phân bố tiền tố, cách xử lý bucket rỗng/nhỏ và chi phí đệ quy. Không nên gán trực tiếp công thức LSD cho mọi cài đặt MSD.

## 10. Radix sort và giới hạn của sắp xếp dựa trên so sánh

Trong mô hình sắp xếp dựa trên so sánh, thuật toán tổng quát cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất. Radix sort không chỉ dựa vào so sánh hai khóa; nó khai thác biểu diễn khóa thành chữ số thuộc miền hữu hạn và dùng phân nhóm theo từng chữ số.

Vì vậy, Radix sort có thể sắp xếp `n` khóa có độ rộng cố định trong thời gian tuyến tính theo `n`, nếu số lượt và kích thước bucket được cố định. Điều này không mâu thuẫn với cận dưới `Ω(n log n)`, vì cận dưới đó áp dụng cho mô hình comparison sort.

Đổi lại, Radix sort yêu cầu cấu trúc biểu diễn và miền chữ số phù hợp. Nếu khóa là đối tượng không có cách trích xuất chữ số rẻ, hoặc cơ số quá lớn so với bộ nhớ, lợi thế có thể biến mất. Với khóa chuỗi, tổng số ký tự phải được xử lý cũng là một phần của kích thước đầu vào.

## 11. Những lỗi thường gặp khi phân tích Radix sort

**Bỏ qua số lượt `p`.** Thời gian không chỉ phụ thuộc `n`; khóa dài hơn cần nhiều lượt xử lý hơn.

**Bỏ qua chi phí `R`.** Counting sort cần khởi tạo và quét bucket; cơ số lớn làm phần chi phí này tăng.

**Dùng lượt không ổn định cho LSD.** Điều đó có thể phá thứ tự theo các chữ số đã xử lý ở lượt trước.

**Chọn cơ số lớn mà không xét bộ nhớ.** Bảng đếm có `R` ô; một cơ số quá lớn có thể làm chi phí khởi tạo, cache và bộ nhớ vượt lợi ích giảm lượt.

**Đệm khóa biến độ dài sai phía hoặc sai sentinel.** Với thứ tự từ điển LSD, ký hiệu kết thúc cần nhỏ hơn mọi ký tự hợp lệ và được đặt ở phần đuôi logic của khóa.

**Sắp xếp số có dấu như số không dấu.** Cần biến đổi hoặc tách nhóm để thứ tự bit phản ánh thứ tự số học.

**Bỏ qua chi phí di chuyển bản ghi.** Nếu mỗi phần tử mang payload lớn, việc sao chép toàn bộ bản ghi qua nhiều lượt có thể là nút thắt; có thể cân nhắc sắp xếp chỉ số.

**So sánh trực tiếp với `Ω(n log n)` mà quên mô hình.** Radix sort không thuộc mô hình chỉ dùng phép so sánh; phải nêu rõ giả định về độ rộng khóa và miền chữ số.

## 12. Quy trình phân tích và lựa chọn Radix sort

Khi đánh giá Radix sort cho một bài toán, hãy làm theo các bước:

1. **Xác định kiểu khóa:** số nguyên, chuỗi, bit string hay bản ghi có trường khóa.
2. **Đo độ dài khóa:** xác định `w` bit, số ký hiệu `L`, hoặc `L_max` nếu độ dài thay đổi.
3. **Chọn cơ số `R`:** xác định số bit hoặc ký hiệu xử lý trong một lượt và số lượt `p`.
4. **Chọn biến thể:** LSD cho khóa cố định với lượt ổn định; MSD khi tiền tố và độ dài biến thiên có thể giúp bỏ qua công việc.
5. **Chọn thuật toán cho mỗi lượt:** counting sort hoặc phân nhóm phù hợp, nêu rõ tính ổn định và chi phí `O(n+R)` hay cận khác.
6. **Tính tổng thời gian:** cộng chi phí mọi lượt, chi phí trích chữ số, chuẩn hóa và xử lý khóa đặc biệt.
7. **Tính bộ nhớ:** gồm bucket, mảng đầu ra, bộ đệm bản ghi và dữ liệu tạm.
8. **Kiểm tra thứ tự:** xử lý sentinel, số âm, giá trị trùng và yêu cầu ổn định của bản ghi.
9. **Đối chiếu workload:** đánh giá `n`, `p`, `R`, phân bố khóa và kích thước payload; đo thực nghiệm khi cần.

Radix sort hiệu quả khi khóa có biểu diễn chữ số rõ ràng, số lượt vừa phải và mỗi lượt phân nhóm rẻ. Cơ số lớn giảm số lượt nhưng tăng chi phí bucket và bộ nhớ; độ dài khóa lớn làm tăng số lần quét; khóa biến độ dài cần quy tắc xử lý tiền tố chính xác. Khi giữ đủ `n`, `p` và `R` trong mô hình, ta có thể giải thích được điều kiện Radix sort đạt thời gian gần tuyến tính và khi nào một thuật toán sắp xếp dựa trên so sánh phù hợp hơn.
