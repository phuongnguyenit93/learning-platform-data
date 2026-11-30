# Quay lui, khôi phục trạng thái và cắt bỏ nhánh không khả thi

Một nền tảng học tập cần chọn một số bài tập sao cho tổng thời lượng đúng bằng 60 phút. Ta có thể thử lần lượt từng bài, nhưng nếu đã chọn 65 phút thì không cần thử thêm bài có thời lượng dương; nếu những bài còn lại cộng lại cũng không đủ 60 phút thì nhánh hiện tại cũng không thể thành công. Vấn đề không chỉ là **tạo ra phương án**, mà là biết **khi nào nên dừng một nhánh** và **làm sao thử phương án tiếp theo mà không mang theo trạng thái của phương án cũ**.

Đó là tinh thần của **quay lui** (*backtracking*): xây dựng lời giải từng phần bằng các lựa chọn, kiểm tra ràng buộc, đi sâu khi còn hy vọng và **hoàn tác lựa chọn** để thử nhánh khác. Kỹ thuật này là một dạng tìm kiếm theo chiều sâu có cấu trúc, thường dùng trong bài toán tổ hợp, giải đố, phân công, xếp lịch, kiểm tra điều kiện và liệt kê nghiệm.

Bài thuộc chương **Thiết kế thuật toán** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nó kết nối tư duy tính toán, logic, cấu trúc dữ liệu và phân tích độ phức tạp với việc triển khai chương trình thực tế, đồng thời làm rõ ranh giới giữa trạng thái tìm kiếm trong bộ nhớ với trạng thái bền vững của hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra bài toán phù hợp với quay lui và mô hình hóa nó thành **trạng thái**, **lựa chọn**, **ràng buộc** và **điều kiện nghiệm hoàn chỉnh**.
2. Vẽ cây tìm kiếm và giải thích quan hệ giữa **nhánh**, **độ sâu**, **nghiệm từng phần** và **nghiệm đầy đủ**.
3. Viết đúng mẫu **chọn → kiểm tra/đệ quy → hoàn tác**, bảo đảm trạng thái sau khi trở về một lời gọi giống trạng thái lúc lời gọi bắt đầu.
4. Phân biệt **cắt nhánh vì đã vi phạm ràng buộc**, **cắt nhánh vì không thể đạt mục tiêu** và **cắt nhánh theo cận tối ưu**.
5. Giải thích tính **an toàn** của điều kiện cắt nhánh bằng lập luận toán học thay vì chỉ dựa vào trực giác.
6. Triển khai và kiểm tra lời giải cho bài toán **tổng tập con** và **N quân hậu** bằng Python.
7. Phân tích số trạng thái có thể duyệt, thời gian chạy, bộ nhớ ngăn xếp và các rủi ro thường gặp khi dùng trạng thái thay đổi.

## 2. Khi nào cần quay lui?

Quay lui có ích khi bài toán chứa một **chuỗi lựa chọn rời rạc** và lựa chọn ở bước trước ảnh hưởng đến những bước có thể chọn ở bước sau.

Ví dụ:

| Bài toán | Lựa chọn ở một bước | Ràng buộc cần duy trì |
| --- | --- | --- |
| Chọn bài học theo ngân sách thời gian | Chọn hoặc bỏ qua một bài | Tổng thời lượng, danh sách bài bắt buộc |
| Xếp N quân hậu | Đặt quân hậu vào một cột của hàng hiện tại | Không trùng hàng, cột, đường chéo |
| Sudoku | Gán một chữ số vào ô trống | Không trùng trong hàng, cột, ô vuông |
| Sinh hoán vị | Chọn một phần tử chưa dùng | Mỗi phần tử chỉ xuất hiện một lần |
| Phân công công việc | Giao một việc cho một người | Năng lực, lịch và giới hạn tải |
| Cấu hình theo điều kiện | Chọn một phương án cho mỗi tham số | Những cặp lựa chọn không tương thích |

Quay lui thường cần thiết khi không có một **quy tắc tham lam** đơn giản bảo đảm chọn đúng ngay từ đầu. Ta thử có hệ thống nhiều phương án; nhờ **ràng buộc**, nhiều nhánh có thể bị loại bỏ sớm.

**Không phải mọi bài toán đều nên giải bằng quay lui.** Nếu một thuật toán tuyến tính, quy hoạch động hoặc tham lam đã có chứng minh đúng và hiệu quả hơn, nên cân nhắc chúng. Quay lui là một cách thiết kế tìm kiếm, không phải bảo đảm thời gian đa thức.

## 3. Bốn thành phần của một bài toán quay lui

Để thiết kế thuật toán, trước hết cần xác định:

### 3.1. Trạng thái (*state*)

**Trạng thái** mô tả những gì đã quyết định và những thông tin cần thiết để chọn bước tiếp theo. Ví dụ, khi chọn bài học:

```text
index         = đang quyết định bài thứ mấy
chosen        = những bài đã chọn
current_total = tổng thời lượng đã chọn
```

Không nhất thiết phải lưu mọi dữ liệu đã biết. Tuy nhiên, trạng thái phải chứa **đủ thông tin** để kiểm tra điều kiện và không được đánh mất các quyết định ảnh hưởng đến kết quả.

### 3.2. Lựa chọn (*choice*)

Tại một trạng thái, có một số hành động hợp lệ. Với một bài học đang xét:

```text
Nhánh 1: chọn bài này
Nhánh 2: bỏ qua bài này
```

Với N quân hậu, mỗi bước có thể thử từng cột của hàng tiếp theo, rồi loại các cột bị quân trước đó tấn công.

### 3.3. Ràng buộc (*constraint*)

Ràng buộc cho biết trạng thái từng phần có còn được tiếp tục hay không. Một số ràng buộc có thể kiểm tra **ngay**; một số khác chỉ được xác định khi lời giải đã hoàn chỉnh.

Ví dụ, nếu mọi thời lượng đều **dương**, trạng thái có tổng lớn hơn mục tiêu sẽ không bao giờ quay về đúng mục tiêu bằng cách chọn thêm bài. Do đó có thể cắt nhánh.

### 3.4. Điều kiện chấp nhận nghiệm (*goal condition*)

Nghiệm hoàn chỉnh là trạng thái đáp ứng **toàn bộ** yêu cầu. Cần phân biệt:

- **Trạng thái hợp lệ từng phần:** chưa vi phạm ràng buộc đã kiểm tra.
- **Nghiệm đầy đủ:** đã quyết định đủ số biến và đáp ứng mọi điều kiện cuối.
- **Trạng thái bế tắc:** chưa có nghiệm, nhưng không còn cách tiếp tục hợp lệ.

Một trạng thái từng phần hợp lệ **chưa chắc** có thể hoàn thành thành nghiệm; cắt nhánh tốt giúp nhận ra một số trạng thái bế tắc sớm.

## 4. Cây tìm kiếm và luồng quay lui

Mỗi nút trong **cây tìm kiếm** là một trạng thái; mỗi cạnh là một lựa chọn. **Gốc** biểu diễn trạng thái chưa chọn gì, còn **lá** là trạng thái đã hoàn tất hoặc bị loại bỏ.

Ví dụ với ba bài có thời lượng 2, 3, 5 phút, tìm tổng bằng 5 phút:

```mermaid
flowchart TD
    R["Bắt đầu: tổng 0"] --> A["Chọn 2: tổng 2"]
    R --> B["Bỏ 2: tổng 0"]
    A --> A1["Chọn 3: tổng 5 ✓"]
    A --> A2["Bỏ 3: tổng 2"]
    B --> B1["Chọn 3: tổng 3"]
    B --> B2["Bỏ 3: tổng 0"]
    A2 --> A21["Chọn 5: tổng 7 ✕"]
    B2 --> B21["Chọn 5: tổng 5 ✓"]
```

Sơ đồ chỉ vẽ **một số nhánh tiêu biểu**, không phải toàn bộ cây. Những nút có tổng 5 đã đạt mục tiêu có thể dừng ngay **nếu tất cả thời lượng còn lại đều dương** và mục tiêu chỉ là tìm tập phần tử có tổng chính xác; nút tổng 7 có thể loại ngay vì vượt mục tiêu.

Ở ví dụ này có hai nghiệm theo **chỉ số bài**: chọn 2 và 3; hoặc chỉ chọn 5.

### 4.1. Tại sao quay lui là tìm kiếm theo chiều sâu?

Thay vì xét đồng thời mọi nút ở một tầng, quay lui thường:

1. Đi sâu theo lựa chọn đầu tiên.
2. Nếu gặp nghiệm, ghi nhận; nếu gặp bế tắc, dừng nhánh.
3. **Quay lên** trạng thái cha.
4. Thử lựa chọn khác từ cùng trạng thái cha.

Đây là mô hình **DFS trên cây trạng thái**. Tuy nhiên, DFS thuần túy chỉ mô tả **thứ tự duyệt**; quay lui nhấn mạnh việc **kiểm tra ràng buộc và khôi phục trạng thái** trong quá trình sinh phương án.

## 5. Mẫu thuật toán: chọn, đi sâu, hoàn tác

Một khung tổng quát:

```text
search(state):
    nếu state vi phạm ràng buộc có thể kiểm tra:
        return

    nếu state là nghiệm hoàn chỉnh:
        ghi nhận nghiệm
        return

    với mỗi lựa chọn có thể thử:
        áp dụng lựa chọn vào state
        search(state sau lựa chọn)
        hoàn tác đúng thay đổi vừa áp dụng
```

**Bất biến quan trọng:** nếu một lời gọi bắt đầu với trạng thái S, sau khi mọi nhánh bên trong được xét và lời gọi trả về, **trạng thái mà người gọi nhìn thấy phải trở lại S**, trừ những kết quả được cố ý xuất ra một cấu trúc riêng.

Lỗi phổ biến nhất là chỉ thử được nhánh đầu tiên, rồi nhánh thứ hai dùng phải dữ liệu đã bị nhánh đầu tiên thay đổi.

### 5.1. Một ví dụ cực nhỏ về hoàn tác

Giả sử xây dựng mọi chuỗi nhị phân có đúng hai bit:

```python
def binary_strings(length: int) -> list[str]:
    if isinstance(length, bool) or not isinstance(length, int) or length < 0:
        raise ValueError("length phải là số nguyên không âm")

    current: list[str] = []
    results: list[str] = []

    def dfs() -> None:
        if len(current) == length:
            results.append("".join(current))  # Lưu một giá trị độc lập.
            return

        for bit in ("0", "1"):
            current.append(bit)  # CHỌN
            try:
                dfs()           # ĐI SÂU
            finally:
                current.pop()   # HOÀN TÁC

    dfs()
    return results


assert binary_strings(2) == ["00", "01", "10", "11"]
assert binary_strings(0) == [""]
```

Tại mức đầu tiên, `current` trở thành `["0"]`; sau đó đi sâu tạo `"00"` và `"01"`. Khi trở về, phép `pop` loại `"0"` để nhánh đầu khác là `["1"]`, từ đó tạo `"10"` và `"11"`.

Với hai bit không có điều kiện cắt nhánh, ta đang **liệt kê toàn bộ không gian lựa chọn**. Đây là nền tảng của quay lui, nhưng chưa khai thác tính chất “loại sớm những nhánh không thể thành công”.

### 5.2. Vì sao lưu bản sao của nghiệm?

Nếu `current` là danh sách **thay đổi tại chỗ**, không nên viết:

```python
# Sai về ý tưởng:
# results.append(current)
```

Khi đó nhiều phần tử trong `results` có thể cùng trỏ đến **một đối tượng danh sách** bị sửa rồi bị xóa phần tử trong những lần quay lui sau. Cần lưu `current.copy()`, `tuple(current)` hoặc một chuỗi đã ghép, tùy dạng kết quả.

Điều này khác với **sao chép toàn bộ trạng thái ở mỗi nhánh**: lưu một bản sao **chỉ khi tìm được nghiệm** thường tiết kiệm hơn việc sao chép mọi bước.

## 6. Khôi phục trạng thái: chính xác đến từng thay đổi

Khôi phục (*state restoration*) có thể thực hiện theo ba cách chính:

| Cách làm | Ý tưởng | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| **Sửa rồi hoàn tác** (*mutate/undo*) | Thêm/xóa/đổi giá trị, sau đệ quy trả lại | Ít cấp phát, phù hợp state lớn | Dễ sai nếu quên một thay đổi hoặc hoàn tác sai thứ tự |
| **Truyền trạng thái mới** (*copy-on-branch*) | Tạo bản sao cho nhánh con | Dễ suy luận độc lập giữa các nhánh | Có thể tốn thời gian/bộ nhớ sao chép |
| **Trạng thái bất biến** (*immutable state*) | Tạo phiên bản trạng thái mới, không sửa bản cũ | Giảm tác động phụ | Cần cấu trúc và cách biểu diễn thích hợp |

Ví dụ với một lựa chọn thêm phần tử vào danh sách:

```python
chosen.append(candidate)
try:
    explore()
finally:
    chosen.pop()
```

Nếu một bước thay đổi **nhiều** cấu trúc, phải hoàn tác tất cả thay đổi. Có thể dùng `try/finally` để giữ bất biến ngay cả khi lời gọi con phát sinh ngoại lệ; ngoại lệ vẫn được truyền ra ngoài trừ khi mã chủ động xử lý nó.

### 6.1. Ví dụ hoàn tác nhiều cấu trúc

Trong N quân hậu, khi đặt quân ở hàng `r`, cột `c`, ta có thể cập nhật:

```text
placement.append(c)
used_columns.add(c)
used_diag_down.add(r - c)
used_diag_up.add(r + c)
```

Khi quay lui phải hoàn tác đối xứng:

```text
used_diag_up.remove(r + c)
used_diag_down.remove(r - c)
used_columns.remove(c)
placement.pop()
```

**Không dùng lệnh xóa bừa bãi** nếu một thay đổi chưa được thực hiện hoặc nếu cấu trúc có thể chứa dữ liệu do lời gọi khác cùng sở hữu. Phải có hợp đồng rõ ai đã thêm gì và ai chịu trách nhiệm hoàn tác.

### 6.2. Khi nào cần cẩn thận với trạng thái toàn cục?

Nếu mọi lời gọi dùng chung biến toàn cục để ghi tập các lựa chọn đã thử, một phép hoàn tác không đầy đủ có thể làm những nhánh sau bị loại oan. Tốt hơn nên giữ trạng thái trong **phạm vi một lần giải** bằng biến cục bộ hoặc truyền qua tham số, tránh kết quả của lần chạy trước ảnh hưởng lần chạy sau.

Trong chạy song song, **không an toàn** để nhiều worker cùng sửa một trạng thái tạm mà không có cơ chế cô lập hoặc đồng bộ. Cách tự nhiên là mỗi nhánh sở hữu bản sao hoặc phiên bản trạng thái độc lập; đây là vấn đề thiết kế song song, không chỉ bổ sung `pop()`.

## 7. Cắt nhánh (*pruning*): loại bỏ điều gì, dựa trên chứng cứ nào?

Nếu toàn bộ cây có quá nhiều phương án, ta cần loại **các nhánh chắc chắn không cần xét tiếp**. Một điều kiện cắt nhánh **an toàn** phải có lập luận:

> Nếu điều kiện cắt nhánh đúng ở trạng thái S, **không có cách hoàn thiện nào từ S** có thể tạo ra nghiệm hợp lệ cần tìm, hoặc không có cách hoàn thiện nào tốt hơn nghiệm đã biết trong bài toán tối ưu.

Cắt nhánh dựa trên phỏng đoán mà không chứng minh tính an toàn có thể bỏ sót nghiệm.

### 7.1. Ba nhóm cắt nhánh thường gặp

**(1) Vi phạm ràng buộc không thể phục hồi.** Ví dụ đã đặt hai quân hậu cùng cột trong bài toán chỉ cho phép **thêm quân**, không có thao tác sửa lại các quân đã đặt trong nhánh hiện tại. Mọi hậu duệ đều không hợp lệ.

**(2) Không thể đạt mục tiêu dù chưa vi phạm ràng buộc.** Ví dụ đang có tổng 3, cần đạt 12, nhưng tổng tất cả số dương còn lại tối đa chỉ 6. Không có phương án nào tiếp tục đạt 12.

**(3) Không thể cải thiện đáp án tối ưu hiện có.** Ví dụ cần tìm lịch có tổng chi phí thấp nhất; nếu chi phí hiện tại đã lớn hơn hoặc bằng đáp án tốt nhất và mọi chi phí cộng thêm **không âm**, nhánh đó không thể cải thiện kết quả.

Nhóm (3) thường được gọi là **cắt nhánh theo cận** và là cơ sở của *branch and bound*. Không phải mọi dạng quay lui đều cần giữ một nghiệm tối ưu hiện có; nhiều bài toán chỉ cần tìm một nghiệm bất kỳ hoặc liệt kê tất cả nghiệm.

### 7.2. Cắt nhánh không an toàn

Ví dụ: muốn tìm các số có tổng 5 trong dãy `[8, -3]`.

Nếu dùng quy tắc:

```text
Đang có tổng 8 > 5 nên bỏ toàn bộ nhánh.
```

ta sẽ **bỏ sót nghiệm** `8 + (-3) = 5`. Quy tắc “tổng vượt mục tiêu thì không thể quay lại” chỉ an toàn khi **mọi số được chọn tiếp đều không âm**; nếu muốn dừng ngay lúc tổng bằng mục tiêu để ghi nghiệm duy nhất, thường cần điều kiện **dương nghiêm ngặt** để không bỏ sót nghiệm chứa các số 0.

Mỗi điều kiện cắt nhánh phải **đính kèm giả định** như “mọi thời lượng đều dương” hay “mọi chi phí bổ sung không âm”. Giả định là một phần của đặc tả thuật toán, không phải chú thích tùy ý.

### 7.3. Thứ tự kiểm tra rất quan trọng

Trong một số bài toán, thứ tự hợp lý là:

1. Kiểm tra trạng thái đã **vi phạm điều kiện không thể phục hồi** chưa.
2. Kiểm tra có thể **loại bằng cận khả thi** không.
3. Kiểm tra trạng thái đã là **nghiệm hoàn chỉnh** chưa.
4. Nếu vẫn còn khả năng, tạo các nhánh kế tiếp.

Tuy nhiên, thứ tự có thể thay đổi tùy bài toán. Với bài toán tổng các số **dương nghiêm ngặt**, khi tổng đã bằng mục tiêu, ta có thể ghi nghiệm và dừng nhánh trước khi xét phần tử còn lại. Với bài toán cho phép số 0, làm như vậy sẽ bỏ sót các tập con khác nhau theo chỉ số nhưng cùng tổng.

## 8. Ví dụ 1: chọn tập con có tổng đúng mục tiêu

Bài toán: cho dãy số nguyên **dương nghiêm ngặt** `values` và một mục tiêu `target ≥ 0`. Mỗi phần tử được nhận dạng bằng **vị trí** và chỉ được chọn tối đa một lần. Hãy **liệt kê mọi tập con theo chỉ số** sao cho tổng các phần tử được chọn đúng bằng target.

Ví dụ:

```text
values = [2, 3, 5, 6]
target = 8

Các tập chỉ số nghiệm (đánh số từ 0):
(0, 3)   -> 2 + 6 = 8
(1, 2)   -> 3 + 5 = 8
```

Nếu dữ liệu chứa giá trị bằng nhau, hai tập **chỉ số** khác nhau vẫn được coi là hai phương án khác nhau. Ví dụ, với `[2,2]` và target 2, nghiệm chỉ số là `(0,)` và `(1,)`. Nếu nghiệp vụ muốn liệt kê các **tổ hợp giá trị duy nhất**, cần thêm quy tắc khử trùng phù hợp; không được tự đồng nhất hai mô hình.

### 8.1. Trạng thái và ràng buộc

Tại bước `i`:

- `i`: vị trí đang được xét, nằm trong `0..n`.
- `chosen`: các chỉ số đã chọn từ các vị trí **trước i**.
- `total`: tổng giá trị của các chỉ số trong `chosen`.
- `suffix[i]`: tổng của **tất cả phần tử từ i đến cuối dãy**.

Hai nhánh:

1. **Chọn** phần tử `i`; tăng tổng thêm `values[i]`.
2. **Bỏ qua** phần tử `i`; giữ nguyên tổng.

Hai điều kiện cắt nhánh:

```text
total > target
    -> đã vượt mục tiêu, thêm số dương không thể giảm tổng.

total + suffix[i] < target
    -> ngay cả chọn tất cả phần tử còn lại vẫn không đạt mục tiêu.
```

Điều kiện thứ hai dựa vào tính chất **tổng phần còn lại là cận trên** cho phần tổng có thể thêm. Mọi phần tử đều dương nên không thể thêm nhiều hơn `suffix[i]`.

### 8.2. Cây quyết định rút gọn

```mermaid
flowchart TD
    R["Bắt đầu: tổng 0"] --> A["Chọn 2: tổng 2"]
    R --> B["Bỏ 2: tổng 0"]
    A --> A1["Chọn 3: tổng 5"]
    A --> A2["Bỏ 3: tổng 2"]
    B --> B1["Chọn 3: tổng 3"]
    B --> B2["Bỏ 3: tổng 0"]
    A2 --> A21["Bỏ 5, chọn 6: tổng 8 ✓"]
    B1 --> B11["Chọn 5: tổng 8 ✓"]
    A1 --> A11["Chọn 5: tổng 10 ✕"]
    B2 --> B21["Tổng còn đạt tối đa 11, tiếp tục xét"]
```

Sơ đồ chỉ trình bày một số nhánh. Ở trạng thái tổng 10 có thể cắt ngay. Ở trạng thái tổng 8, do các giá trị còn lại đều dương, không cần thử bổ sung phần tử khác.

### 8.3. Cài đặt Python: chọn, hoàn tác, cắt nhánh

```python
from collections.abc import Sequence


def subset_sum_indices(
    values: Sequence[int], target: int
) -> list[tuple[int, ...]]:
    """Liệt kê mọi tập chỉ số có tổng giá trị đúng target.

    Tiền điều kiện: target >= 0; mọi phần tử trong values là
    số nguyên dương nghiêm ngặt. Hai phần tử bằng giá trị nhưng
    khác chỉ số là hai lựa chọn khác nhau.
    """
    if isinstance(target, bool) or not isinstance(target, int) or target < 0:
        raise ValueError("target phải là số nguyên không âm")
    if any(
        isinstance(x, bool) or not isinstance(x, int) or x <= 0
        for x in values
    ):
        raise ValueError("Mọi giá trị phải là số nguyên dương")

    n = len(values)
    suffix = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix[i] = suffix[i + 1] + values[i]

    chosen: list[int] = []
    solutions: list[tuple[int, ...]] = []

    def dfs(i: int, total: int) -> None:
        # Chặn những nhánh đã vượt hoặc không còn đủ tiềm năng.
        if total > target or total + suffix[i] < target:
            return

        # Do values luôn dương, đạt đúng target thì không cần chọn thêm.
        if total == target:
            solutions.append(tuple(chosen))
            return

        # Đã xét hết phần tử mà chưa đạt mục tiêu.
        if i == n:
            return

        # Nhánh 1: chọn phần tử thứ i.
        chosen.append(i)
        try:
            dfs(i + 1, total + values[i])
        finally:
            chosen.pop()

        # Nhánh 2: không chọn phần tử thứ i.
        dfs(i + 1, total)

    dfs(0, 0)
    return solutions


assert subset_sum_indices([2, 3, 5, 6], 8) == [
    (0, 3), (1, 2)
]
assert subset_sum_indices([2, 2], 2) == [(0,), (1,)]
assert subset_sum_indices([4, 6], 3) == []
assert subset_sum_indices([], 0) == [()]
assert subset_sum_indices([], 1) == []
```

Đây là cài đặt minh họa cho **một lần chạy tuần tự**. Hàm không thay đổi `values`, còn `chosen` là danh sách chỉ số thay đổi tại chỗ. Mỗi nghiệm được lưu thành `tuple` độc lập trước khi quay lui.

### 8.4. Diễn giải một nhánh cụ thể

Chọn nhánh tìm `2 + 6 = 8`:

| Bước | Quyết định | `chosen` | `total` |
| --- | --- | --- | --- |
| Ban đầu | Chưa chọn | `[]` | 0 |
| `i=0` | Chọn 2 | `[0]` | 2 |
| `i=1` | Bỏ 3 | `[0]` | 2 |
| `i=2` | Bỏ 5 | `[0]` | 2 |
| `i=3` | Chọn 6 | `[0,3]` | 8 |
| Ghi nghiệm | Lưu `(0,3)` | `[0,3]` | 8 |
| Quay lui | Bỏ lựa chọn 6 | `[0]` | 2 |

Sau khi hoàn tác, thuật toán có thể xét nhánh tiếp theo mà không bị giữ lại chỉ số 3. Nếu quên `chosen.pop()`, các nghiệm sau có thể chứa **cả chỉ số của nhánh cũ**, dẫn đến kết quả sai.

### 8.5. Chứng minh cắt nhánh an toàn

Giả sử `values[j] > 0` cho mọi vị trí.

**Cắt vì `total > target`:** tất cả phần tử thêm vào đều dương. Do đó tổng của mọi phương án hoàn thiện lớn hơn hoặc bằng total, nên cũng lớn hơn target. Không nghiệm nào bị bỏ sót.

**Cắt vì `total + suffix[i] < target`:** mọi phương án hoàn thiện chỉ chọn một tập con của các phần tử còn lại. Tổng phần thêm **không vượt** `suffix[i]`. Vì vậy mọi tổng hoàn thiện nhỏ hơn target.

**Dừng khi `total == target`:** thêm bất kỳ phần tử dương nào sẽ làm tổng lớn hơn target. Phương án hiện tại đã là một nghiệm; không có **nghiệm mở rộng khác** từ nhánh này.

Hai nhánh “chọn” và “bỏ” bao phủ mọi cách quyết định cho vị trí `i`. Theo quy nạp trên số vị trí còn lại, mỗi tập chỉ số hợp lệ có đúng một chuỗi quyết định và không bị loại bởi cắt nhánh an toàn. Vì thế thuật toán liệt kê đủ các tập chỉ số nghiệm, không lặp một chuỗi chỉ số.

### 8.6. Phân tích độ phức tạp

Nếu không có cắt nhánh, `n` lựa chọn nhị phân tạo tối đa `2^n` tập con và cây đệ quy chứa `O(2^n)` nút. Việc tính mảng `suffix` cần `O(n)` thời gian và bộ nhớ.

Với cắt nhánh, số nút thực tế có thể ít hơn rất nhiều, nhưng **trường hợp xấu nhất** vẫn có thể tăng theo hàm mũ. Nếu có `K` nghiệm và mỗi nghiệm dài tối đa `n`, riêng việc lưu toàn bộ kết quả có thể tốn `O(Kn)` bộ nhớ. Trạng thái làm việc (không tính danh sách nghiệm) dùng `O(n)` cho ngăn xếp, `chosen` và `suffix`.

Nếu chỉ cần biết **có nghiệm hay không**, ta có thể dừng ở nghiệm đầu tiên và trả Boolean. Nếu cần **liệt kê tất cả nghiệm**, chi phí đầu ra tự thân có thể rất lớn; không thể hứa thuật toán chạy nhanh khi số nghiệm đã tăng theo cấp số mũ.

## 9. Ví dụ 2: N quân hậu trên bàn cờ

Bài toán **N quân hậu** (*N-Queens*): đặt `N` quân hậu lên bàn cờ `N × N` sao cho **không quân nào tấn công quân nào**. Một quân hậu có thể tấn công cùng hàng, cùng cột hoặc cùng đường chéo.

### 9.1. Giảm không gian tìm kiếm nhờ thiết kế trạng thái

Thay vì thử mọi ô trên bàn cờ, ta quyết định **đặt đúng một quân ở mỗi hàng**. Khi xử lý hàng `r`, chỉ thử các cột `c` thuộc `0..N−1`.

Vì mỗi hàng có đúng một quân, ta không cần kiểm tra xung đột **cùng hàng**. Chỉ cần xét:

- **Cột đã dùng:** không đặt hai quân ở cùng cột.
- **Đường chéo xuống:** hai ô cùng giá trị `r − c` nằm trên một đường chéo.
- **Đường chéo lên:** hai ô cùng giá trị `r + c` nằm trên một đường chéo.

Nếu một cột hay đường chéo đã được dùng thì **loại ngay lựa chọn**. Đây là cắt nhánh vì ràng buộc trực tiếp, không phải dự đoán một nhánh có vẻ ít cơ hội.

### 9.2. Biểu diễn trạng thái

Ta duy trì:

```text
row               hàng đang xử lý
placement         placement[r] = c, với các hàng đã đặt
used_columns      tập cột đã có quân
used_diag_down    tập giá trị r - c đã sử dụng
used_diag_up      tập giá trị r + c đã sử dụng
```

**Bất biến:** trước khi xử lý hàng `r`, đã đặt đúng `r` quân ở các hàng `0..r−1`; chúng không xung đột nhau. Mỗi lựa chọn hợp lệ thêm đúng một quân và duy trì bất biến này.

### 9.3. Ví dụ nghiệm N = 4

Một nghiệm theo chỉ số cột là `(1,3,0,2)`:

```text
Hàng 0: . Q . .
Hàng 1: . . . Q
Hàng 2: Q . . .
Hàng 3: . . Q .
```

Đọc `placement = (1,3,0,2)` nghĩa là quân ở hàng 0/cột 1, hàng 1/cột 3, hàng 2/cột 0, hàng 3/cột 2. Mỗi cột xuất hiện đúng một lần; các giá trị đường chéo cũng khác nhau.

### 9.4. Cài đặt Python với hoàn tác đa trạng thái

```python
def solve_n_queens(n: int) -> list[tuple[int, ...]]:
    """Liệt kê nghiệm dưới dạng cột của mỗi hàng, đánh số từ 0."""
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError("n phải là số nguyên dương")

    placement: list[int] = []
    used_columns: set[int] = set()
    used_diag_down: set[int] = set()
    used_diag_up: set[int] = set()
    solutions: list[tuple[int, ...]] = []

    def dfs(row: int) -> None:
        if row == n:
            solutions.append(tuple(placement))
            return

        for col in range(n):
            d_down = row - col
            d_up = row + col
            if (
                col in used_columns
                or d_down in used_diag_down
                or d_up in used_diag_up
            ):
                continue  # Không sinh nhánh vi phạm ràng buộc.

            placement.append(col)
            used_columns.add(col)
            used_diag_down.add(d_down)
            used_diag_up.add(d_up)

            try:
                dfs(row + 1)
            finally:
                used_diag_up.remove(d_up)
                used_diag_down.remove(d_down)
                used_columns.remove(col)
                placement.pop()

    dfs(0)
    return solutions


assert solve_n_queens(1) == [(0,)]
assert solve_n_queens(2) == []
assert solve_n_queens(3) == []
assert solve_n_queens(4) == [
    (1, 3, 0, 2),
    (2, 0, 3, 1),
]
```

Ở các lệnh `remove`, điều kiện đúng là phần tử đã được **chính nhánh này thêm vào** và chưa bị lấy đi. Nếu còn một đường thực thi khác chỉnh sửa tập khi nhánh đang chạy, hợp đồng khôi phục sẽ không còn được bảo đảm. Vì thế mã trên có giả định chạy **tuần tự**, trạng thái thuộc riêng một lần giải.

### 9.5. Vì sao không bỏ sót nghiệm?

Trong mọi cách đặt hợp lệ, mỗi hàng có đúng một quân. Thuật toán xét các cột theo từng hàng. Một vị trí chỉ bị bỏ qua nếu nó xung đột với quân đã đặt; vì việc tiếp tục chỉ **thêm quân**, không có thao tác nào trong nhánh có thể xóa xung đột đó. Mọi nghiệm hợp lệ phải không xung đột ở mọi tiền tố; vì vậy đường đi tương ứng với nghiệm sẽ không bị cắt.

Khi `row == n`, có đúng n quân trên n hàng, không trùng cột hay đường chéo; đó là nghiệm hợp lệ. Mỗi nghiệm được tạo từ đúng một dãy cột, nên thuật toán không lưu trùng các nghiệm theo biểu diễn này.

### 9.6. Độ phức tạp

Nếu không kiểm tra ràng buộc, mỗi hàng có n lựa chọn và có thể sinh tới `n^n` dãy cột. Với kiểm tra **không trùng cột**, số tiền tố hợp lệ theo cột có chặn bởi các hoán vị; một chặn trên thường dùng là `O(n!)` cho số tiền tố được thăm (với `n ≥ 2`), và mỗi tiền tố có thể thử tối đa n cột. Vì thế thời gian có chặn trên **`O(n · n!)`** đối với cách duyệt vòng cột này, chưa tính chi phí lưu các nghiệm. Ràng buộc đường chéo làm giảm thực tế số nhánh nhưng không biến bài toán thành đa thức.

Tập trạng thái và độ sâu đệ quy dùng `O(n)` bộ nhớ làm việc, nếu bỏ qua bộ nhớ dành cho danh sách nghiệm. Số nghiệm có thể lớn; riêng lưu mỗi nghiệm dài n phần tử cần `O(n)` bộ nhớ cho mỗi nghiệm.

N-Queens có thể được tối ưu bằng bitmask, đối xứng, lựa chọn thứ tự và nhiều kỹ thuật khác, nhưng những tối ưu đó nên thực hiện **sau khi** hiểu chính xác bất biến và cơ chế khôi phục.

## 10. Cắt nhánh theo ràng buộc, theo cận và theo tính đối xứng

Ba cách cắt có mục tiêu khác nhau:

### 10.1. Kiểm tra khả thi từng phần

Đây là kỹ thuật chính của quay lui: một điều kiện đã sai và **không thể sửa bằng cách thêm quyết định**.

Ví dụ:

- Sudoku: hai ô cùng hàng đã chứa cùng chữ số.
- N-Queens: hai quân đã cùng đường chéo.
- Lịch học: hai bài cùng khung giờ mà một học viên bắt buộc tham gia cả hai.

Trường hợp bị loại phải thực sự không thể hoàn thiện; nếu bài toán cho phép **di chuyển lại** quân hoặc đổi lịch đã chọn, định nghĩa trạng thái và cách tìm kiếm cần thay đổi.

### 10.2. Cận khả thi (*feasibility bound*)

Một cận giúp biết **dù chọn tốt nhất trong những phần còn lại, mục tiêu cũng không thể đạt**.

Trong bài toán tổng tập con với số dương:

```text
total + sum(remaining_values) < target  -> cắt
```

Nếu lựa chọn còn lại có thêm ràng buộc, tổng tất cả giá trị là **cận trên lạc quan**: nó có thể quá cao nhưng không được thấp hơn tổng của một phương án hợp lệ nào. Cận quá lạc quan sẽ cắt ít, nhưng vẫn an toàn; cận sai theo hướng **quá thấp** có thể loại nhầm nghiệm.

### 10.3. Branch and bound cho tối ưu

Giả sử cần **tối thiểu hóa** tổng chi phí, có nghiệm tốt nhất hiện tại là `best`. Từ trạng thái từng phần, ta tính một **cận dưới** `LB(state)` sao cho mọi cách hoàn thiện hợp lệ đều có chi phí **ít nhất** bằng LB.

```text
Nếu LB(state) >= best:
    nhánh này không thể tạo nghiệm có chi phí nhỏ hơn best.
    Có thể cắt nếu mục tiêu chỉ là tìm một nghiệm tối ưu.
```

Nếu cần **liệt kê tất cả nghiệm tối ưu**, việc cắt khi bằng best có thể bỏ sót những nghiệm khác có cùng chi phí; khi đó phải điều chỉnh quy tắc cắt theo yêu cầu đầu ra.

Với bài toán **tối đa hóa**, dùng **cận trên** `UB(state)`. Nếu `UB(state) ≤ best`, nhánh không thể cải thiện nghiệm hiện có. Những cận này phải được **chứng minh** phù hợp với miền bài toán.

### 10.4. Loại các phương án đối xứng

Trong N-Queens, một lời giải có thể phản chiếu hoặc quay thành một lời giải khác. Nếu mục tiêu chỉ là đếm **các lớp nghiệm tương đương theo đối xứng**, có thể tránh duyệt nhiều nhánh tương đương.

Nhưng nếu người dùng yêu cầu **liệt kê mọi cách đặt trên bàn cờ với tọa độ cụ thể**, tự động bỏ nghiệm đối xứng sẽ làm **thiếu kết quả**. Việc áp dụng đối xứng đòi hỏi định nghĩa rõ **khi nào hai nghiệm được coi là một**.

## 11. Quay lui, vét cạn, tham lam và quy hoạch động khác nhau thế nào?

| Cách tiếp cận | Tư tưởng | Khi nào phù hợp? |
| --- | --- | --- |
| **Vét cạn** (*brute force*) | Tạo và kiểm tra tất cả phương án | Không gian nhỏ, làm mốc đối chiếu |
| **Quay lui** (*backtracking*) | Sinh phương án từng phần và loại nhánh không khả thi | Bài toán ràng buộc; cần tìm một hoặc nhiều nghiệm |
| **Tham lam** (*greedy*) | Chọn bước tốt nhất cục bộ, thường không quay lại | Khi có chứng minh lựa chọn cục bộ dẫn đến tối ưu toàn cục |
| **Quy hoạch động** (*dynamic programming*) | Lưu và tái sử dụng kết quả các bài toán con chồng lặp | Khi có trạng thái con lặp lại và công thức chuyển hợp lệ |
| **Branch and bound** | Dùng cận để loại nhánh không thể cải thiện nghiệm tốt nhất | Bài toán tối ưu có thể xây cận an toàn |

Quay lui không đối lập tuyệt đối với các phương pháp khác. Một bộ giải có thể dùng **DFS quay lui + memoization** hoặc **quay lui + cận tối ưu**.

Tuy nhiên, **trạng thái con lặp lại** không được xác định chỉ bằng một biến tùy tiện. Ví dụ, hai lời gọi có cùng tổng nhưng đã dùng **những phần tử khác nhau** có thể có các lựa chọn còn lại khác nhau. Nếu cache theo `total` mà bỏ qua chỉ số/vị trí còn lại, thuật toán có thể trả sai.

### 11.1. Quay lui và khôi phục trạng thái không phải rollback giao dịch

Từ “rollback” trong cơ sở dữ liệu thường chỉ hành động hủy những thay đổi trong một **transaction** được hệ quản trị quản lý. `chosen.pop()` của quay lui chỉ thay đổi **một cấu trúc dữ liệu trong bộ nhớ**.

Nếu thuật toán ghi một bản ghi vào cơ sở dữ liệu ở mỗi nhánh rồi chỉ hoàn tác danh sách Python, bản ghi trong DB **không tự biến mất**. Với bài toán tìm kiếm, nên giữ các lựa chọn tạm trong bộ nhớ, chỉ thực hiện **tác động bền vững** khi đã xác định phương án được chấp nhận và có quy tắc giao dịch phù hợp.

## 12. Đổi thứ tự lựa chọn để tìm nghiệm nhanh hơn

Ngay cả khi **tập nghiệm không đổi**, thứ tự thử nhánh có thể làm thay đổi lớn thời gian tìm **nghiệm đầu tiên**:

- Thử lựa chọn có khả năng xung đột cao trước để sớm phát hiện trạng thái vô vọng.
- Trong bài toán ràng buộc, chọn **biến có ít giá trị hợp lệ còn lại nhất** (MRV — *minimum remaining values*).
- Sau khi chọn biến, thử giá trị có xu hướng hạn chế ít nhất lựa chọn của các biến khác (*least constraining value*).

Ví dụ Sudoku: chọn ô chỉ còn 2 chữ số khả thi thường giúp phát hiện mâu thuẫn sớm hơn chọn ô có 9 chữ số khả thi.

Đây là những **heuristic về thứ tự tìm kiếm**, không phải lý do hợp lệ để loại một nhánh chưa chứng minh vô nghiệm. Nếu thuật toán vẫn thử đầy đủ mọi lựa chọn cần thiết và chỉ cắt bằng điều kiện an toàn, việc đổi thứ tự không làm mất nghiệm.

### 12.1. Tìm một nghiệm khác liệt kê tất cả

Nếu chỉ cần **một nghiệm**, hãy dừng ngay khi tìm thấy; thuật toán có thể giảm nhiều công việc.

Nếu cần **đếm mọi nghiệm**, không thể dừng ở nghiệm đầu tiên. Đôi khi có thể chỉ lưu một **bộ đếm** thay vì toàn bộ danh sách, giảm bộ nhớ đầu ra.

Nếu cần **liệt kê tất cả nghiệm**, riêng dữ liệu đầu ra có thể rất lớn; khi đó cân nhắc trả dần từng nghiệm (*generator/streaming*) và quản lý trạng thái cẩn thận để không làm rò rỉ các cấu trúc mutable đã bị hoàn tác.

## 13. Lỗi thường gặp khi viết mã quay lui

| Lỗi | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Quên hoàn tác sau đệ quy | Nghiệm sau có lựa chọn dư hoặc bị loại nhầm | Gắn cặp **chọn/hoàn tác** cạnh nhau; dùng `try/finally` nếu cần |
| Hoàn tác không đủ các cấu trúc | Cột đã xóa nhưng tập đường chéo vẫn đánh dấu | Lập danh sách mọi thay đổi của một lựa chọn |
| Lưu tham chiếu tới `chosen` thay vì bản sao | Các nghiệm cùng bị rỗng hoặc cùng giá trị cuối | Lưu `tuple(chosen)` hoặc `chosen.copy()` |
| Cắt theo điều kiện thiếu giả định | Bỏ sót nghiệm khi có số âm hoặc số 0 | Phát biểu và chứng minh điều kiện cắt |
| Dừng ở nghiệm đầu tiên trong bài toán liệt kê | Kết quả thiếu nghiệm | Phân biệt đầu ra “một”, “đếm”, “tất cả” |
| Không tăng chỉ số hoặc không giảm không gian còn lại | Đệ quy vô hạn hoặc lặp trạng thái | Xác định độ đo tiến triển giảm nghiêm ngặt |
| Không kiểm tra trạng thái tại lá | Lưu phương án chưa đáp ứng đủ ràng buộc | Định nghĩa nghiệm đầy đủ riêng với tiền tố hợp lệ |
| Đánh dấu “đã thấy” với khóa trạng thái không đủ thông tin | Loại nhầm các nhánh có tương lai khác nhau | Chỉ memoize khi khóa xác định đủ bài toán con |
| Sao chép mọi cấu trúc lớn ở mỗi nhánh | Tốn bộ nhớ và thời gian | Dùng mutate/undo khi có thể bảo đảm hoàn tác |
| Dùng biến mutable toàn cục giữa nhiều lần chạy | Kết quả phụ thuộc lịch sử gọi hàm | Giữ trạng thái riêng cho mỗi lần giải |
| Giả định quay lui sẽ luôn nhanh | Vẫn bị tăng theo cấp số mũ trong trường hợp xấu | Ước lượng kích thước tìm kiếm, chọn thuật toán phù hợp |

### 13.1. Lỗi tinh vi: kết thúc nhánh mà chưa kiểm tra mọi điều kiện

Giả sử một bộ giải chọn ba nhân viên cho ba ca, chỉ kiểm tra “không ai nhận hai ca cùng lúc”. Khi đã chọn đủ ba ca, chương trình lưu nghiệm. Nhưng nếu yêu cầu còn nói “mỗi nhân viên phải có chứng chỉ phù hợp”, lời giải đó **chưa đúng**.

Vì vậy, khi thiết kế cần tách:

```text
valid_partial(state): các điều kiện luôn phải đúng trong quá trình sinh
is_complete(state): đã quyết định đủ các biến
valid_complete(state): toàn bộ điều kiện nghiệm cuối được đáp ứng
```

Không phải ràng buộc nào cũng kiểm tra được trước khi hoàn tất, nhưng tất cả đều phải được đối chiếu **trước khi chấp nhận nghiệm**.

## 14. Kiểm thử và đánh giá quay lui

### 14.1. Các trường hợp biên

Với bài toán tổng tập con số dương:

| Dữ liệu | Mục tiêu | Kết quả mong đợi |
| --- | --- | --- |
| `[]` | 0 | Một tập chỉ số rỗng `()` |
| `[]` | 1 | Không có nghiệm |
| `[2,3,5,6]` | 8 | `(0,3)` và `(1,2)` |
| `[2,2]` | 2 | `(0,)` và `(1,)` theo chỉ số |
| `[4,6]` | 3 | Không có nghiệm |
| `[5]` | 5 | Một nghiệm `(0,)` |
| `[5]` | 1 | Không có nghiệm |

Với N-Queens:

| N | Số nghiệm theo quy ước bàn cờ có tọa độ |
| --- | --- |
| 1 | 1 |
| 2 | 0 |
| 3 | 0 |
| 4 | 2 |
| 5 | 10 |

Nếu có tối ưu đối xứng, cần làm rõ con số đang đếm **mọi nghiệm có tọa độ** hay **các lớp nghiệm không tương đương theo phép đối xứng**.

### 14.2. Kiểm thử bất biến

Ngoài kiểm tra các đáp án cụ thể, có thể kiểm tra **tính chất**:

- Mỗi nghiệm subset-sum có các chỉ số duy nhất trong `0..n−1`, sắp theo thứ tự tăng và có tổng đúng target.
- Không có hai nghiệm chỉ số trùng nhau.
- Mỗi nghiệm N-Queens có đúng n cột, không trùng cột và không trùng hai tập đường chéo.
- Sau mỗi phép hoàn tác, kích thước `chosen` trở về đúng kích thước trước khi chọn.
- Dữ liệu đầu vào không bị thay đổi ngoài ý muốn.

Kiểm thử các tính chất không thay thế được chứng minh tính **đầy đủ**. Một bộ giải chỉ trả một phần nghiệm vẫn có thể vượt qua phép kiểm tra “mọi nghiệm được trả đều hợp lệ”.

### 14.3. Đối chiếu với vét cạn cho đầu vào nhỏ

Một cách kiểm tra tốt là viết một thuật toán vét cạn đơn giản cho dữ liệu nhỏ, không dùng các cắt nhánh phức tạp, sau đó so sánh **tập nghiệm** với bộ giải quay lui.

Ví dụ, với n nhỏ, có thể duyệt mọi `2^n` mặt nạ lựa chọn, tính tổng theo chỉ số và đối chiếu kết quả. Nếu bộ quay lui bỏ sót hoặc thêm nghiệm, phép so sánh sẽ giúp phát hiện. Không cần làm vậy trên đầu vào lớn, vì mục tiêu của phép đối chiếu là **kiểm chứng quy tắc** chứ không phải chạy bộ giải vét cạn trên quy mô sản xuất.

### 14.4. Đo hiệu năng đúng cách

Ghi riêng:

- Số nút đệ quy đã thăm.
- Số nhánh bị cắt và lý do cắt.
- Số nghiệm được phát hiện.
- Độ sâu ngăn xếp tối đa.
- Thời gian và bộ nhớ theo kích thước đầu vào.

Không nên đánh giá cắt nhánh chỉ bằng số dòng code hoặc tốc độ một bộ dữ liệu thuận lợi. Một điều kiện cắt có thể đúng nhưng tốn nhiều thời gian tính cận đến mức không cải thiện tổng chi phí.

## 15. Liên hệ với hệ thống thực tế

### 15.1. Lập lịch học và phụ thuộc

Đặt bài học vào các khung giờ là bài toán có ràng buộc: không trùng lịch, tuân thủ điều kiện tiên quyết, số lượng học viên không vượt sức chứa, có thể có giảng viên dùng chung. Quay lui có thể thử một phương án, kiểm tra xung đột rồi hoàn tác khi không phù hợp.

Khi số biến lớn, có thể sử dụng kỹ thuật **constraint satisfaction (CSP)**, suy diễn ràng buộc, lựa chọn biến theo MRV hoặc các bộ giải tối ưu chuyên dụng. Không nên mặc định quay lui thuần túy đủ nhanh cho mọi kỳ học thực tế.

### 15.2. Cơ sở dữ liệu và tác động phụ

Giả sử đang thử các phương án phân bổ chỗ học. Trạng thái quay lui nên là **mô hình tạm trong bộ nhớ**; chỉ khi chốt phương án mới gửi yêu cầu cập nhật vào cơ sở dữ liệu.

Nếu nhiều người đăng ký đồng thời, phép chọn phương án hợp lệ trong bộ nhớ **không tự bảo đảm** dữ liệu không vượt sức chứa khi ghi. Hệ thống cần transaction, kiểm tra điều kiện tại thời điểm ghi và chiến lược đồng bộ thích hợp. Thuật toán quay lui giải **bài toán tìm phương án**, không thay thế cơ chế bảo vệ **tính nhất quán lưu trữ**.

### 15.3. Hệ điều hành, mạng và giới hạn tài nguyên

Đệ quy quay lui tiêu thụ **ngăn xếp lời gọi**. Với độ sâu rất lớn, chương trình có thể vượt giới hạn stack của runtime. Khi cần, có thể chuyển sang ngăn xếp tường minh hoặc thiết kế biểu diễn trạng thái khác.

Khi một bước gọi API mạng, gửi email hoặc tạo giao dịch, không thể chỉ dùng thao tác `pop()` để thu hồi tác động bên ngoài. Cần tách **tìm kiếm thử nghiệm** khỏi **thực thi tác động thật**, hoặc có giao thức bù trừ/giao dịch rõ ràng.

Quyền hạn, timeout, hạn mức và việc không có phương án hợp lệ đều là những kết quả cần được đặc tả để thuật toán có thể được vận hành an toàn.

## 16. Bài tập có hướng dẫn đáp án

### Bài 1 — Nhận diện thành phần của quay lui

**Đề:** Cho `values=[1,4,6]`, target 5. Hãy nêu trạng thái, hai lựa chọn tại mỗi vị trí và nghiệm.

**Đáp án:** Trạng thái có thể là `(i,total,chosen)`. Hai nhánh là chọn hoặc bỏ phần tử ở vị trí i. Nghiệm theo chỉ số là `(0,1)` vì `1+4=5`. Cần khôi phục `chosen` sau khi thử nhánh chọn.

### Bài 2 — Chứng minh cắt nhánh

**Đề:** Mọi phần tử còn lại đều dương. Đang có tổng 12, mục tiêu 10. Có thể cắt nhánh không?

**Đáp án:** **Có**, vì thêm số dương chỉ làm tổng lớn hơn 12; không thể trở về 10. Lập luận dựa trên giả định giá trị dương.

### Bài 3 — Phản ví dụ cho cắt nhánh sai

**Đề:** Dãy `[8,-3]`, target 5. Điều kiện cắt “total > target” có còn an toàn không?

**Đáp án:** **Không**. Nếu chọn 8 trước, total=8 > 5 nhưng vẫn có thể chọn -3 để đạt 5. Điều kiện cắt không được phép dùng khi có giá trị âm mà không bổ sung một cận phù hợp.

### Bài 4 — Khôi phục trạng thái

**Đề:** Một thuật toán dùng `used_columns` và `placement`. Nó thêm cột c vào cả hai cấu trúc rồi chỉ `placement.pop()` khi quay lui. Điều gì xảy ra?

**Đáp án:** Cột c vẫn bị đánh dấu **đã dùng**, khiến nhánh sau không thể thử c dù quân tương ứng đã bị hoàn tác khỏi placement. Phải đồng thời `used_columns.remove(c)` và `placement.pop()`, cùng hoàn tác mọi cấu trúc phụ khác đã cập nhật.

### Bài 5 — N quân hậu

**Đề:** Vì sao hai quân tại `(r1,c1)` và `(r2,c2)` cùng đường chéo nếu `r1−c1 = r2−c2` hoặc `r1+c1 = r2+c2`?

**Đáp án:** Các ô theo một đường chéo có độ thay đổi hàng và cột bằng nhau theo cùng hướng hoặc ngược hướng. Vì thế giá trị `r−c` không đổi trên một họ đường chéo, còn `r+c` không đổi trên họ còn lại. Kiểm tra hai biểu thức đủ phát hiện xung đột đường chéo.

### Bài 6 — Tìm một nghiệm hay mọi nghiệm

**Đề:** Với `values=[2,3,5,6]` và target 8, nếu dừng sau khi gặp nghiệm đầu tiên, chương trình có đáp ứng yêu cầu “liệt kê tất cả” không?

**Đáp án:** Không. Bộ dữ liệu có hai nghiệm theo chỉ số `(0,3)` và `(1,2)`. Dừng ở nghiệm đầu tiên chỉ phù hợp khi đặc tả yêu cầu **tìm một nghiệm bất kỳ**.

### Bài 7 — Cận tối ưu

**Đề:** Đang giải bài toán **tối thiểu hóa**, nghiệm tốt nhất hiện tại có chi phí 20. Một nhánh có cận dưới được chứng minh là 23. Có thể loại không? Nếu cận dưới bằng 20 thì sao?

**Đáp án:** Với cận dưới 23, nhánh không thể tạo nghiệm tốt hơn chi phí 20, nên **cắt an toàn**. Nếu cận dưới bằng 20, có thể cắt khi chỉ cần **một nghiệm tối ưu**, nhưng không nên cắt nếu cần **liệt kê mọi nghiệm có chi phí tối ưu**.

### Bài 8 — Thiết kế trạng thái

**Đề:** Cần chọn các bài bắt buộc và không bắt buộc sao cho tổng thời lượng không vượt 120 phút, đồng thời phải chọn ít nhất một bài từ mỗi nhóm chủ đề. Chỉ lưu `total` có đủ không?

**Đáp án:** Không. Hai phương án có cùng total nhưng đã chọn **những nhóm chủ đề khác nhau** sẽ có khả năng hoàn thiện khác nhau. Trạng thái cần thêm thông tin về **vị trí đang xét**, **những nhóm đã được đại diện**, **các lựa chọn đã dùng** và những ràng buộc cần kiểm tra.

### Bài 9 — Tập con chứa số 0

**Đề:** Nếu cho phép `values=[0,5]` và target 5, điều gì xảy ra khi ghi nghiệm ngay lúc total=target rồi dừng nhánh?

**Đáp án:** Có hai tập chỉ số nghiệm: `(1,)` và `(0,1)`. Nếu dừng sớm và không xét phần tử 0 còn lại, có thể bỏ sót một nghiệm. Đoạn mã mục 8 cố ý **cấm số 0** để quy tắc dừng sớm là an toàn.

### Bài 10 — Độ phức tạp

**Đề:** Một bài toán có 20 quyết định chọn/bỏ độc lập. Có tối đa bao nhiêu tập lựa chọn trước khi xét ràng buộc? Vì sao cắt nhánh không tự bảo đảm thời gian đa thức?

**Đáp án:** Có `2^20 = 1.048.576` tập lựa chọn. Cắt nhánh giúp giảm số nút trong dữ liệu cụ thể, nhưng có thể tồn tại đầu vào mà hầu hết nhánh vẫn khả thi đến rất sâu, khiến số trạng thái phải xét còn tăng theo hàm mũ.

## 17. Bảng ghi nhớ và quy trình tự kiểm

| Khái niệm | Ý cần nhớ |
| --- | --- |
| Quay lui | Thử lựa chọn, đi sâu, hoàn tác và thử lựa chọn khác |
| Trạng thái | Thông tin đủ để xác định các bước tiếp theo |
| Bất biến | Tính chất phải luôn đúng ở các tiền tố đã chấp nhận |
| Cắt không khả thi | Loại nhánh được chứng minh không thể có nghiệm |
| Cận trên khả thi | Nếu giá trị tối đa còn đạt được vẫn dưới mục tiêu thì cắt |
| Branch and bound | Loại nhánh không thể cải thiện nghiệm tối ưu đã biết |
| Hoàn tác | Đưa các biến mutable về đúng trạng thái của lời gọi cha |
| Nghiệm đầy đủ | Thỏa tất cả điều kiện và đã quyết định đủ biến |
| Tính đúng | Mọi nghiệm trả về đều hợp lệ |
| Tính đầy đủ | Không bỏ sót nghiệm được yêu cầu |
| Worst-case | Quay lui vẫn có thể cần thời gian hàm mũ hoặc giai thừa |

Trước khi viết một bộ giải quay lui, hãy kiểm tra:

1. Mỗi lựa chọn có làm **tiến gần đến trạng thái kết thúc** không? Ví dụ chỉ số tăng hoặc số biến chưa gán giảm.
2. Các lựa chọn từ một nút có bao phủ **đầy đủ** các khả năng không?
3. Ràng buộc nào có thể kiểm tra **sớm**, và vì sao vi phạm không thể sửa ở nhánh hiện tại?
4. Có **cận khả thi** hoặc **cận tối ưu** nào thực sự an toàn không?
5. Sau khi quay lui, **mọi thay đổi tạm** có được hoàn tác không?
6. Khi ghi nghiệm, dữ liệu được lưu có phải **bản sao độc lập** không?
7. Bài toán cần **một nghiệm**, **đếm nghiệm**, **liệt kê tất cả**, hay **tìm tối ưu**?
8. Chi phí tính cận, số trạng thái và độ sâu đệ quy có phù hợp giới hạn tài nguyên không?

## 18. Kết luận

**Quay lui** biến một không gian tổ hợp lớn thành một cây các quyết định, đi sâu theo từng phương án và trở lại trạng thái cha để thử phương án khác. Ba thao tác cốt lõi là **chọn, khám phá, hoàn tác**; một điều kiện cắt nhánh chỉ được dùng khi có lý do chắc chắn rằng nhánh không thể tạo nghiệm cần tìm hoặc không thể cải thiện đáp án theo yêu cầu tối ưu.

Bài toán tổng tập con cho thấy cách sử dụng **cận trên của phần còn lại**, còn N quân hậu cho thấy cách duy trì nhiều cấu trúc trạng thái và **cắt ngay lựa chọn xung đột**. Cả hai ví dụ cũng chỉ ra rằng **trạng thái, giả định và định nghĩa nghiệm** quan trọng không kém câu lệnh đệ quy.

Trong thiết kế thuật toán thực tế, quay lui là công cụ mạnh khi cần giải các bài toán có ràng buộc, nhưng phải được kết hợp với **chứng minh cắt nhánh an toàn, phân tích độ phức tạp, kiểm thử bất biến và quản lý tác động phụ**. Khi nắm vững những nguyên tắc này, ta có thể áp dụng quay lui có kiểm soát cho giải đố, chọn phương án, lập lịch và nhiều bài toán tối ưu tổ hợp.
