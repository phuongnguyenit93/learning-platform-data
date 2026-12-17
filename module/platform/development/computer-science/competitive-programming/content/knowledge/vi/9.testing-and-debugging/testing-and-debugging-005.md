# Thu nhỏ ca lỗi để tìm nguyên nhân cốt lõi

Một đầu vào dài có thể cho thấy chương trình sai nhưng chưa cho thấy vì sao. Hàng nghìn thao tác, nhiều đỉnh hoặc nhiều giá trị lớn làm quá trình truy vết khó đọc, trong khi lỗi thật đôi khi chỉ cần một phần tử và vài bước.

**Thu nhỏ ca lỗi** là biến đổi đầu vào thành một ca đơn giản hơn, sau mỗi bước vẫn xác nhận rằng lỗi cần điều tra còn được tái hiện trên dữ liệu hợp lệ. Mục tiêu không phải giữ nguyên đáp án cũ; mục tiêu là giữ lại một bằng chứng sai có thể giải thích.

Bài học dùng lỗi phép gán trong cây Fenwick để minh họa quy trình: xác định điều kiện thất bại, cắt phần sau sai lệch đầu tiên, bỏ thao tác không cần, giảm cấu trúc dữ liệu và đơn giản hóa giá trị. Bạn cũng sẽ học cách tránh biến một Wrong Answer thành một lỗi khác trong quá trình thu nhỏ.

## 1. Thu nhỏ là một chuỗi kiểm chứng

### 1.1. Ba yêu cầu của một phép biến đổi được giữ lại

Sau khi sửa đầu vào, kiểm tra:

1. Dữ liệu mới có còn đúng hợp đồng của bài không?
2. Kết quả đúng của dữ liệu mới được xác định bằng cách nào?
3. Chương trình còn thể hiện đúng loại sai lệch cần điều tra không?

Chỉ giữ thay đổi nếu cả ba phần phù hợp mục tiêu. Một ca ngắn hơn nhưng trái ràng buộc hoặc chỉ làm bộ đọc thất bại không phải bản thu nhỏ có ích của một lỗi thuật toán trên dữ liệu hợp lệ.

### 1.2. Không cần giữ nguyên đáp án mong đợi

Nếu xóa một phần tử, đổi một cạnh hoặc bỏ một truy vấn cập nhật, kết quả đúng có thể thay đổi. Phải tính lại bằng lời giải đối chứng hoặc lập luận trực tiếp.

Không so output của đầu vào mới với đáp án được lưu cho đầu vào cũ. Cách ấy có thể tạo một “ca lỗi” ngay cả khi chương trình hoàn toàn đúng trên dữ liệu mới.

Điều thường cần giữ là quan hệ:

```text
Kết quả chương trình cần kiểm tra
    khác
Kết quả đúng của chính đầu vào mới.
```

Với lỗi chạy hoặc hiệu năng, điều kiện cần giữ sẽ khác và phải được nêu riêng.

### 1.3. Lỗi cụ thể khác với mọi kết quả không thành công

Nếu ban đầu cần tìm nguyên nhân đếm sai, bộ thu nhỏ không nên giữ một ca chỉ vì nó gây chia cho 0 hoặc thiếu input. Bạn đã chuyển sang điều tra một vấn đề khác.

Một điều kiện thất bại tốt nên phân biệt:

| Trạng thái | Ý nghĩa trong bộ thu nhỏ Wrong Answer |
|---|---|
| Dữ liệu không hợp lệ | Loại ứng viên |
| Lời giải đối chứng không hoàn thành | Chưa có căn cứ, không giữ như một WA đã xác nhận |
| Chương trình bị lỗi chạy hoặc không hoàn thành | Phân loại riêng; chỉ giữ nếu đây là loại lỗi mục tiêu |
| Output sai cấu trúc | Phân loại riêng nếu muốn điều tra logic giá trị |
| Hai kết quả hợp lệ nhưng khác nhau | Ứng viên giữ được sai lệch cần tìm |
| Hai kết quả đồng ý | Phép biến đổi đã làm mất sai lệch được theo dõi |

Không gộp mọi trạng thái thành một giá trị bool mang nghĩa “chương trình không ổn” rồi để bộ thu nhỏ tùy ý chuyển lỗi.

## 2. Cố định một lần tái hiện trước khi giảm

### 2.1. Giữ đầu vào gốc và phiên bản mã

Trước khi thay đổi dữ liệu, lưu:

```text
Đầu vào đầy đủ:
Phiên bản mã cần kiểm tra:
Lời giải hoặc cách tính đối chứng:
Compiler/interpreter và cấu hình:
Kết quả thực tế:
Kết quả đúng:
Loại sai lệch:
```

Đầu vào gốc là điểm quay lại nếu một bước thu nhỏ làm mất cơ chế cần quan sát. Không ghi đè bản gốc liên tục mà không còn biết ca ban đầu đã chứa gì.

Giữ nguyên chương trình đang bị điều tra trong suốt một lượt thu nhỏ. Nếu vừa sửa mã vừa xóa dữ liệu, bạn khó biết lỗi biến mất do nguyên nhân nào.

### 2.2. Xác nhận tính ổn định

Chạy lại khi có lý do nghi kết quả biến động, chẳng hạn lỗi bộ nhớ hoặc ca sát giới hạn thời gian. Nếu cùng mã, cùng dữ liệu cho các biểu hiện khác nhau, ghi điều đó trước khi thiết kế bộ thu nhỏ.

Một bộ thu nhỏ tự động thường cần điều kiện đánh giá đủ ổn định. Nếu một ứng viên chỉ “thỉnh thoảng lỗi”, quyết định giữ hoặc bỏ có thể thiếu nhất quán.

Không biến việc lặp lại thành một lời bảo đảm rằng lỗi không còn. Với hành vi không xác định trong C++, vài lần chạy giống nhau vẫn không tạo một bảo đảm ngôn ngữ.

### 2.3. Biết mình đang tối giản đại lượng nào

Các mục tiêu có thể gồm:

- Ít phần tử hơn.
- Ít thao tác hơn.
- Ít đỉnh hoặc cạnh hơn.
- Giá trị số nhỏ hơn.
- Ít ký tự hoặc ít loại ký tự hơn.
- Ít điều kiện đặc biệt cùng xuất hiện hơn.

Một ca có ít dòng chưa chắc dễ hiểu hơn nếu mọi dòng còn chứa số rất lớn và ràng buộc chéo phức tạp. Có thể giảm cấu trúc trước, sau đó giảm giá trị.

Không dùng mục tiêu “số byte ít nhất tuyệt đối” nếu việc đó không giúp giải thích lỗi. Tính dễ đọc và cơ chế sai rõ ràng thường quan trọng hơn rút thêm một ký tự.

## 3. Ví dụ chính: gán lại một phần tử nhưng quên cập nhật giá trị gốc

### 3.1. Đề bài minh họa

Cho dãy n số nguyên không âm và q thao tác:

```text
1 k x  : gán a[k] = x
2 l r  : in tổng từ a[l] đến a[r], tính cả hai đầu.
```

Các chỉ số bắt đầu từ 1.

Giới hạn:

```text
1 ≤ n,q ≤ 200 000
0 ≤ giá trị đầu và giá trị gán ≤ 10⁹
1 ≤ k ≤ n
1 ≤ l ≤ r ≤ n
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, q, n giá trị đầu, rồi q thao tác. Đầu ra có một số cho mỗi thao tác loại 2, theo thứ tự xuất hiện. Phép gán cùng một giá trị hai lần liên tiếp không được làm phần tử tiếp tục tăng.

Một cách giải nhanh là cây Fenwick hỗ trợ cộng một lượng tại một vị trí và tổng tiền tố. Để thực hiện phép gán, cần:

```text
delta = x − a[k]
cộng delta vào cây tại k
a[k] = x.
```

Cả cây và mảng giá trị hiện tại phải mô tả cùng trạng thái.

### 3.2. Lỗi cần điều tra

Giả sử cài đặt thực hiện hai dòng đầu nhưng quên dòng `a[k] = x`.

Lần gán đầu có thể đúng vì a[k] còn là giá trị cũ thật. Lần gán sau lại lấy chênh lệch so với dữ liệu cũ, nên cây có thể bị cộng thêm một lượng không đúng.

Đây là một giả thuyết có thể tái hiện bằng thao tác. Không cần giả định mọi lỗi Fenwick đều có nguyên nhân ấy.

### 3.3. Một đầu vào ban đầu có nhiều chi tiết

```text
6 10
8 3 0 5 2 9
2 1 6
1 5 4
2 4 6
1 2 7
2 1 3
1 5 4
2 5 5
1 6 0
2 1 6
2 2 4
```

Theo mô phỏng trực tiếp, đầu ra đúng là:

```text
27
18
15
4
24
12
```

Với đúng lỗi quên cập nhật mảng giá trị đang xét, các kết quả được suy ra là:

```text
27
18
15
6
26
12
```

Đây là diễn tiến tính bằng mô hình lỗi trong bài, không phải log của một lần chạy đã thực hiện. Khi thực hành, cần chạy mã thật và lưu output thật trước khi gọi đó là bằng chứng quan sát.

Sai lệch đầu tiên xuất hiện tại **thao tác số 7**, là câu hỏi tổng thứ 4. Hai cách đánh số này khác nhau; ghi cả hai nếu cần để tránh truy vết nhầm vị trí.

## 4. Thu nhỏ bằng tay từng tầng

### 4.1. Cắt phần sau sai lệch đầu tiên

Vì các thao tác được xử lý theo thứ tự và kết quả câu hỏi hiện tại không phụ thuộc thao tác tương lai, có thể bỏ thao tác 8–10. Cập nhật q từ 10 thành 7.

Điều này cần dựa vào ngữ nghĩa bài. Với một lời giải xử lý offline hoặc một lỗi phụ thuộc cách đọc toàn bộ dữ liệu, cắt hậu tố có thể làm biểu hiện thay đổi; vẫn phải kiểm tra lại ứng viên thay vì giữ theo suy đoán.

Việc cắt không làm truy vấn số 7 biến thành câu hỏi khác. Nó loại các sự kiện sau bằng chứng đầu tiên, giảm phần phải đọc khi điều tra.

### 4.2. Bỏ các câu hỏi và cập nhật không cần

Các câu hỏi trước đó không thay đổi mảng trong mô hình đúng. Cập nhật vị trí 2 không ảnh hưởng trực tiếp tới câu hỏi chỉ lấy vị trí 5. Thử bỏ chúng rồi xác nhận lại.

Một ca còn lại là:

```text
6 3
8 3 0 5 2 9
1 5 4
1 5 4
2 5 5
```

Kết quả đúng là 4. Bản lỗi tính hai lần delta = `4−2=2`, nên giá trị cây tại vị trí ấy thành 6.

Không được bỏ một trong hai lệnh gán chỉ vì chúng giống nhau. Chính việc lặp là yếu tố bộc lộ mảng giá trị không được cập nhật. Một phép “loại dòng trùng” tự động có thể xóa mất cơ chế gây lỗi.

### 4.3. Giảm dữ liệu tới một vị trí

Chỉ giữ phần tử ở vị trí 5 và ánh xạ nó thành vị trí 1. Cần đổi mọi chỉ số liên quan cùng với n:

```text
1 3
2
1 1 4
1 1 4
2 1 1
```

Đáp án đúng vẫn là 4; theo mô hình lỗi, kết quả là 6.

Đây là phép chiếu dữ liệu được thử và xác nhận trên lỗi cụ thể. Không phải mọi lỗi Fenwick đều giữ khi n giảm từ 6 xuống 1: một lỗi bước nhảy hoặc giới hạn cập nhật có thể cần nhiều vị trí. Nếu sai lệch biến mất sau khi giảm n, giữ cấu trúc cần thiết rồi tìm cách đơn giản hóa khác.

### 4.4. Đơn giản hóa giá trị

Thử đổi giá trị đầu thành 0 và cả hai giá trị gán thành 1:

```text
1 3
0
1 1 1
1 1 1
2 1 1
```

Theo đề, sau cả hai lệnh gán, phần tử vẫn bằng 1, nên đầu ra đúng là:

```text
1
```

Bản lỗi không cập nhật mảng gốc nên hai lần đều tính delta = `1−0=1`. Cây giữ 2, tạo sai lệch rõ ràng mà không cần số lớn hoặc nhiều chỉ số.

Không giữ đáp án 4 của bước trước. Sau đổi giá trị, đáp án đối chứng đã đổi thành 1; quan hệ sai lệch vẫn còn.

### 4.5. Điểm cốt lõi đã hiện ra

| Thời điểm | Giá trị mảng hiện tại đúng | Giá trị mà bản lỗi còn nhớ | Giá trị cây theo bản lỗi |
|---|---:|---:|---:|
| Ban đầu | 0 | 0 | 0 |
| Sau gán 1 lần thứ nhất | 1 | 0 | 1 |
| Sau gán 1 lần thứ hai | 1 | 0 | 2 |

Bất biến bị phá là: mảng dùng tính delta và cây phải cùng mô tả dãy hiện tại. Ca nhỏ làm rõ chính xác dòng thiếu, thay vì chỉ cho thấy một tổng đoạn ở đâu đó bị lớn hơn.

Cách sửa là cập nhật mảng sau phép gán, không phải bỏ qua mọi lệnh gán trùng nhau bằng một quy tắc chưa có dữ liệu trạng thái đúng.

## 5. Định nghĩa điều kiện giữ lỗi cho công cụ tự động

### 5.1. Cần một hàm đánh giá ứng viên

Một bộ thu nhỏ không cần hiểu thuật toán sai thế nào nếu có thể hỏi:

```text
Ứng viên còn hợp lệ không?
Lời giải đối chứng chạy thành công không?
Bản cần kiểm tra chạy thành công không?
Kết quả có còn lệch theo tiêu chí đã chọn không?
```

Với bài truy vấn tổng, đối chứng có thể lưu mảng trực tiếp, thực hiện phép gán và cộng các phần tử cho từng câu hỏi. Nó chậm ở dữ liệu lớn nhưng đáng tin cho những ca đã đủ nhỏ.

So sánh cả dãy câu trả lời theo thứ tự, không chỉ tổng của các câu trả lời. Hai sai lệch trái dấu có thể triệt tiêu nếu bạn gộp output thành một số tổng.

### 5.2. Kiểm tra hợp lệ bằng cấu trúc, không xóa dòng văn bản mù quáng

Nên phân tích đầu vào thành:

```text
Một dãy giá trị ban đầu
Một danh sách thao tác có kiểu và tham số.
```

Sau khi bỏ thao tác, q được tạo lại từ độ dài danh sách. Sau khi bỏ phần tử, n và mọi chỉ số phải được xét lại. Chỉ thay số dòng mà không cập nhật header tạo đầu vào thiếu dữ liệu, dễ biến lỗi logic thành lỗi đọc.

Với đồ thị, xóa đỉnh cần xử lý cạnh và ánh xạ nhãn. Với cây, xóa cạnh tùy ý có thể làm mất tính liên thông. Bộ kiểm tra hợp lệ phải phản ánh miền của bài, không chỉ việc đọc được các số.

### 5.3. Đừng cố giữ nguyên số thứ tự truy vấn sai

Khi bỏ thao tác hoặc câu hỏi, chỉ số của câu trả lời lệch có thể thay đổi. Điều cần giữ thường là sự tồn tại một câu trả lời khác, không phải “câu thứ tư phải tiếp tục sai”.

Nếu mục tiêu nghiên cứu một sự kiện cụ thể, có thể gắn định danh nội bộ cho thao tác trong công cụ. Định danh đó không thuộc input nộp và cần được cập nhật riêng khi xuất ca.

Không để một điều kiện giữ lỗi quá hẹp ngăn mọi phép giảm có ích mà không có lý do thuật toán.

## 6. Xóa theo khối để giảm nhanh danh sách thao tác

### 6.1. Vì sao không thử từng dòng ngay từ đầu?

Với hàng chục nghìn thao tác, thử xóa từng thao tác và chạy lại cả chương trình có thể tốn nhiều lần kiểm tra. Có thể bắt đầu bằng chia danh sách thành vài khối, thử bỏ cả khối.

Nếu bỏ được một khối mà vẫn giữ lỗi, cập nhật ca hiện tại và tiếp tục. Nếu không khối nào bỏ được, tăng độ mịn để thử các khối nhỏ hơn.

Đây là một hướng thu nhỏ theo khối thường gắn với delta debugging. Nó giúp tìm một ca đơn giản hơn nhưng không bảo đảm số lần chạy luôn nhỏ hoặc kết quả là nhỏ nhất toàn cục.

### 6.2. Mã Python thu nhỏ thao tác với bộ đánh giá được truyền vào

```python
from math import ceil


def reduce_operations(initial_values, operations, classify):
    """Giữ các ứng viên được classify trả đúng chuỗi 'MISMATCH'."""
    current = list(operations)
    if classify(initial_values, current) != "MISMATCH":
        raise ValueError("Initial case does not reproduce target mismatch")

    granularity = 2
    while len(current) >= 2:
        block_size = ceil(len(current) / granularity)
        removed = False

        for begin in range(0, len(current), block_size):
            trial = current[:begin] + current[begin + block_size:]
            state = classify(initial_values, trial)
            if state == "MISMATCH":
                current = trial
                granularity = max(2, granularity - 1)
                removed = True
                break

        if removed:
            continue
        if granularity >= len(current):
            break
        granularity = min(len(current), granularity * 2)

    return current
```

Các biến đổi chỉ xóa thao tác, chưa giảm n hoặc đổi giá trị. Bộ đánh giá phải loại danh sách thao tác rỗng nếu đề yêu cầu q ≥ 1. Những loại ứng viên khác như thiếu câu hỏi có thể hợp lệ nhưng không còn tạo output khác, nên không được giữ.

Mỗi lần chấp nhận xóa, số thao tác giảm. Nếu chưa xóa được, granularity tăng tới mức có thể thử xóa từng thao tác. Quy trình kết thúc vì danh sách hữu hạn và độ mịn hữu hạn.

Chi phí chính đến từ số ứng viên được đánh giá nhân với chi phí chạy hai lời giải. Cần ngân sách phù hợp; không coi bộ thu nhỏ là một thuật toán luôn chạy tuyến tính theo số thao tác.

### 6.3. Hợp đồng tối thiểu của classify

Một cách phân loại cho công cụ cục bộ:

```python
def classify(initial_values, operations):
    if not valid_case(initial_values, operations):
        return "INVALID"

    # Mỗi lời giải nhận dữ liệu độc lập nếu có quyền sửa.
    expected = reference(list(initial_values), list(operations))
    actual = candidate(list(initial_values), list(operations))

    if expected == actual:
        return "PASS"
    return "MISMATCH"
```

Các tên valid_case, reference, candidate trong khung phải được người viết cung cấp theo bài thật; đây không phải một chương trình đầy đủ để chạy nguyên trạng. Nếu gọi tiến trình ngoài, bộ đánh giá còn cần phân loại trạng thái chạy, thời gian chờ và cấu trúc đầu ra trước khi so sánh.

Không nuốt mọi ngoại lệ rồi trả MISMATCH. Bạn có thể giữ một lỗi của chính bộ đối chứng hoặc một đầu vào sai định dạng làm “phản ví dụ tối giản” mà không còn kiểm tra thuật toán mục tiêu.

### 6.4. Một lượt cuối xóa đơn lẻ có ý nghĩa gì?

Khi đã thử bỏ từng thao tác mà không còn ứng viên nào giữ được lỗi, ca là tối giản đối với thao tác xóa đơn lẻ mà bộ đánh giá đang dùng.

Nó không khẳng định không tồn tại ca khác có ít thao tác hơn. Có thể phải bỏ đồng thời hai thành phần, đổi một giá trị rồi mới xóa tiếp, hoặc chọn một nhánh giảm khác.

Nếu thời gian cho phép, luân phiên xóa khối, đơn giản hóa giá trị và giảm cấu trúc có thể mở thêm cơ hội. Chỉ tiếp tục khi việc giảm còn giúp điều tra; một ca ba thao tác rõ nguyên nhân thường đã đủ để sửa.

## 7. Thu nhỏ giá trị và quan hệ dữ liệu

### 7.1. Thử các giá trị đơn giản có ý nghĩa

Có thể thử 0, 1, −1 nếu miền cho phép, giá trị bằng nhau, sát ngưỡng hoặc các con số có ít chữ số hơn. Sau mỗi lần vẫn cần đánh giá lại.

Trong ví dụ Fenwick, miền không âm nên không thử −1 như một ca hợp lệ. Đổi hai lệnh gán cùng lúc để chúng vẫn giống nhau có thể giữ cơ chế, trong khi đổi chỉ một lệnh có thể làm quan hệ cần quan sát khác đi.

Giữ các ràng buộc liên quan khi giảm: tính tăng, phần tử phân biệt, tổng cố định, số cạnh hoặc phạm vi truy vấn. Không bỏ những quan hệ ấy chỉ để số nhìn nhỏ hơn.

### 7.2. Bảo toàn quan hệ khác với bảo toàn độ lớn

Nén giá trị về thứ hạng có thể giữ quan hệ lớn hơn và bằng nhau trong một bài so sánh. Nó không tự giữ tổng, khoảng cách hoặc tính chia hết.

Nếu lỗi do phép nhân tràn, đưa mọi giá trị xuống 0 hoặc 1 thường làm mất lỗi. Nếu lỗi do so sánh bằng nhau, giữ các giá trị bằng nhau có thể quan trọng hơn giữ giá trị lớn.

Phép giảm phải phù hợp giả thuyết và điều kiện tái hiện, không dùng một quy tắc nén chung cho mọi bài.

### 7.3. Lỗi theo giá trị không nhất thiết đơn điệu

Không tự tìm giá trị nhỏ nhất gây lỗi bằng nhị phân nếu chưa có tính đơn điệu. Một chương trình có thể sai ở một số giá trị, đúng ở giá trị lớn hơn rồi sai lại ở vùng khác.

Có thể thử các mốc và thu nhỏ có kiểm soát, nhưng kết luận chỉ áp dụng những gì đã đánh giá. Muốn dùng nhị phân trong bộ thu nhỏ, phải chứng minh điều kiện giữ lỗi có dạng một chiều trên phép biến đổi đó, điều thường không tự có.

## 8. Ca có phụ thuộc: đồ thị, chuỗi và thao tác động

### 8.1. Đồ thị và cây

Bỏ một cạnh có thể hợp lệ với đồ thị tổng quát nhưng không hợp lệ nếu đề bảo đảm cây hoặc liên thông. Khi bỏ đỉnh, cần xử lý mọi cạnh kề, nguồn, đích và đánh lại nhãn nếu định dạng yêu cầu liên tiếp từ 1 đến n.

Với lỗi tìm đường, giữ được một đường sai không có nghĩa đáp án tối ưu vẫn như cũ sau xóa cạnh. Phải tính lại bằng cách đối chứng phù hợp.

Với lỗi đệ quy sâu, xóa phần lớn đỉnh có thể làm mất lỗi ngăn xếp. Lúc ấy mục tiêu có thể là tìm một cấu hình đủ nhỏ để tái hiện trên đúng môi trường, chứ không giảm tới vài đỉnh bất chấp loại lỗi.

### 8.2. Chuỗi và trường có cấu trúc

Xóa ký tự tùy ý có thể làm mất dấu phân cách hoặc khiến dữ liệu không còn một biểu thức hợp lệ. Nếu đề cho chuỗi ngoặc đúng, cần biết bộ thu nhỏ có giữ tính đúng ngoặc hay không.

Với các trường chứa khoảng trắng hoặc dòng rỗng, việc trim trước khi thử có thể xóa chính đặc điểm gây lỗi. Thu nhỏ từ biểu diễn có cấu trúc giúp giữ các ranh giới và chỉ thay phần muốn điều tra.

Một tệp ít byte hơn nhưng không còn đọc được không phải phản ví dụ tốt cho một lỗi xử lý trên dữ liệu hợp lệ.

### 8.3. Thao tác có thứ tự và điều kiện tồn tại

Các lệnh thêm, xóa, gán, truy vấn thường phụ thuộc trạng thái trước đó. Nếu đề chỉ cho xóa phần tử đang tồn tại, bỏ lệnh thêm có thể làm các lệnh xóa sau không hợp lệ.

Một bộ thu nhỏ có thể cần giữ cặp phụ thuộc hoặc sửa đồng bộ các tham số. Mọi sửa như vậy làm đầu vào mới khác đi nên phải đối chiếu lại.

Không sắp xếp các thao tác để văn bản trông gọn hơn. Thứ tự chính là dữ liệu và có thể là nguyên nhân cốt lõi của lỗi.

## 9. Thu nhỏ lỗi tài nguyên và lỗi không ổn định

### 9.1. TLE cần điều kiện đo có bối cảnh

Nếu mục tiêu là ca vượt thời gian, đầu vào càng nhỏ có thể đơn giản là chạy đủ nhanh và không còn giữ lỗi. Cần nói rõ ngân sách, cấu hình và cách đo được dùng trong bộ đánh giá.

Một lần chạy chậm do tác vụ nền không phải cơ sở vững để giữ hoặc bỏ ứng viên sát ngưỡng. Có thể cần đo lại hợp lý hoặc tìm một nguyên nhân công việc rõ hơn, chẳng hạn vòng lặp không tiến triển.

Không dùng thời gian bao gồm bộ sinh và lời giải vét cạn để quyết định bản nhanh TLE. Mỗi phép đo phải chỉ đúng phần muốn điều tra.

### 9.2. MLE cần giữ đỉnh liên quan

Bỏ một cấu trúc có thể làm giảm đỉnh và mất lỗi; đổi thứ tự xử lý có thể làm các vùng không còn cùng tồn tại. Nếu đang tìm cấp phát gián tiếp, ghi giai đoạn đạt đỉnh chứ không chỉ kích thước đầu vào cuối.

Đỉnh bộ nhớ và bộ nhớ hiện tại khác nhau. Bộ đánh giá cần dùng một chỉ số có ý nghĩa cho mục tiêu, không coi số đo nông của một container là tổng bộ nhớ tiến trình.

### 9.3. Hành vi không xác định làm ca thu nhỏ đổi biểu hiện

Một lỗi truy cập ngoài mảng có thể chuyển từ crash thành output sai khi xóa bớt dữ liệu hoặc thay log. Nếu mục tiêu là giữ đúng lỗi truy cập đã phát hiện bằng công cụ, điều kiện giữ có thể dựa trên loại báo cáo phù hợp thay vì chỉ “tiến trình kết thúc khác 0”.

Không dựa vào một giá trị số cụ thể do tràn có dấu trong C++ như một bảo đảm lặp lại trên mọi compiler. Chứng minh miền biểu diễn bị vượt là một căn cứ riêng với biểu hiện quan sát.

Nếu công cụ thu nhỏ không ổn định, ưu tiên một ca đủ rõ cùng báo cáo cụ thể hơn việc theo đuổi tối giản tuyệt đối bằng hàng nghìn lần chạy thiếu nhất quán.

## 10. Sửa mã sau khi đã hiểu ca nhỏ

Với ví dụ Fenwick, phần xử lý gán cần giữ mảng hiện tại và cây nhất quán:

```cpp
// values và delta dùng kiểu đủ rộng theo miền tổng.
long long delta = newValue - values[position];
fenwick.add(position, delta);
values[position] = newValue;
```

Giả sử phương thức add đúng và cây đã mô tả dãy trước thao tác:

- Tại position, cộng delta đưa đóng góp từ giá trị cũ về newValue.
- Các vị trí khác không đổi.
- Cập nhật values đưa mảng tính delta về cùng trạng thái mới.

Phép gán tiếp theo có cùng giá trị tạo delta bằng 0, đúng với ngữ nghĩa không làm thay đổi dãy.

Đoạn này chỉ thể hiện phần sửa liên quan, không phải chương trình Fenwick đầy đủ để nộp. Sau sửa cần kiểm tra cả hàm add, tổng tiền tố và quy ước chỉ số của bản thực tế.

### 10.1. Bộ hồi quy liên quan

Sau khi sửa, giữ ca một phần tử rồi bổ sung:

- Gán một lần và hỏi ngay.
- Gán cùng giá trị hai lần.
- Gán tăng rồi giảm trên cùng vị trí.
- Gán hai vị trí xen kẽ rồi hỏi từng vị trí.
- Hỏi một đoạn và toàn dãy.
- Giá trị lớn để kiểm tra kiểu tổng và delta.

Trong miền không âm, delta có thể âm khi giảm giá trị. Chọn kiểu delta có dấu đủ miền, không dùng kiểu không dấu chỉ vì a[i] không âm.

### 10.2. Chạy lại ca gốc

Ca nhỏ xác nhận cơ chế đã sửa, còn ca gốc xác nhận lỗi quan sát ban đầu cũng không còn trên bản mới. Nếu vẫn lệch, có thể còn nguyên nhân khác hoặc bản thu nhỏ đã giữ một lỗi khác với điều cần giải quyết.

Không nộp chỉ sau khi một nhánh riêng trả đúng ca nhỏ. Xác nhận quy tắc sửa chung, những ca liên quan và tài nguyên bị thay đổi trước khi dùng bản mã mới.

Các mã và bảng trong bài là hướng dẫn, không phải báo cáo đã chạy bộ thu nhỏ, đo tài nguyên hoặc nhận Accepted. Khi thực hành, ghi đúng kết quả thật của cấu hình đã dùng.

## 11. Viết báo cáo ca lỗi ngắn, rõ nguyên nhân

Một bản ghi sau khi thu nhỏ có thể là:

```text
Bài toán: gán điểm, hỏi tổng đoạn.
Lỗi: cây đã cập nhật nhưng mảng giá trị dùng tính delta không cập nhật.

Ca nhỏ:
1 3
0
1 1 1
1 1 1
2 1 1

Đúng: 1.
Theo bản lỗi: 2.
Cơ chế: hai lần đều lấy delta = 1−0 thay vì lần hai bằng 0.
Sửa: gán values[position] = newValue sau khi cập nhật cây.
Cần chạy lại: gán lặp, tăng giảm, nhiều vị trí, ca gốc.
```

Một báo cáo như vậy cho phép người khác tự kiểm tra bằng tay. Nó có giá trị hơn việc chỉ nói “Fenwick sai ở test 17” hoặc dán một đầu vào rất dài không có câu trả lời mong đợi.

Nếu chưa xác nhận nguyên nhân, ghi rõ đó là giả thuyết và giữ phần bằng chứng đã biết. Đừng dùng sự đơn giản của ca để thay thế việc đọc mã và đối chiếu bất biến.

## 12. Bài tập tự đối chiếu

1. Vì sao phải giữ đầu vào gốc trước khi thực hiện nhiều phép giảm?
2. Sau khi đổi giá trị của ca lỗi, có được giữ nguyên đáp án đối chứng cũ để so không?
3. Một ứng viên ngắn hơn gây Runtime Error, trong khi mục tiêu ban đầu là một tổng sai. Có nên tự động giữ nó như cùng một lỗi không?
4. Trong ca Fenwick, vì sao xóa một trong hai lệnh gán giống nhau có thể làm mất lỗi?
5. Khi bỏ thao tác, trường q trong input phải được xử lý thế nào?
6. Một bộ thu nhỏ không xóa thêm được từng thao tác có chứng minh đã tìm đầu vào nhỏ nhất toàn cục không?
7. Vì sao giảm n của một lỗi Fenwick xuống 1 không phải phép biến đổi luôn giữ lỗi?
8. Với bài thao tác trên tập hợp, bỏ lệnh thêm có thể làm lệnh nào sau đó trái hợp đồng?
9. Sau khi ca nhỏ đúng, tại sao còn cần chạy lại ca gốc?

### Gợi ý đối chiếu

1. Để có bằng chứng tái hiện ban đầu và điểm quay lại khi một phép giảm làm mất hoặc chuyển cơ chế lỗi.
2. Không. Phải tính đúng kết quả cho chính dữ liệu mới.
3. Không, trừ khi mục tiêu đã được xác định lại có chủ đích. Cần phân loại riêng để tránh chuyển lỗi.
4. Lần gán đầu dùng giá trị cũ còn đúng; lần lặp mới làm lộ việc mảng dùng tính delta chưa được cập nhật.
5. Tạo lại từ số thao tác còn giữ, không để header yêu cầu đọc các thao tác đã bị xóa.
6. Không. Đó chỉ là tối giản đối với các phép xóa đã thử và điều kiện giữ lỗi đang dùng.
7. Một lỗi bước nhảy, giới hạn hoặc quan hệ giữa các vị trí có thể cần nhiều phần tử; phải kiểm tra lại sau phép chiếu.
8. Lệnh xóa hoặc truy vấn đòi phần tử đang tồn tại có thể không còn hợp lệ.
9. Để xác nhận bản sửa giải quyết bằng chứng ban đầu và không chỉ một cơ chế hoặc nhánh riêng trong ca giảm.

Thu nhỏ có ích khi mỗi bước vẫn giữ một bằng chứng lỗi hợp lệ và được giải thích. Từ một đầu vào dài, hãy tìm cấu trúc tối thiểu cần cho cơ chế sai, rồi dùng nó để sửa bất biến, trạng thái hoặc điều kiện của chương trình. Ca nhỏ trở thành công cụ hiểu và kiểm tra hồi quy, không chỉ một tệp ít dòng hơn.