# Thiết kế test nhỏ nhất, lớn nhất và các trường hợp biên

Ví dụ mẫu giúp bạn hiểu định dạng và một vài tình huống của bài toán. Nó thường không đủ để phát hiện mọi giả định sai trong lời giải. Trước khi nộp, bạn cần tự tạo những đầu vào hợp lệ có khả năng làm lộ lỗi: dãy ngắn nhất, tổng lớn nhất, nhiều phần tử trùng, đáp án ở đầu hoặc cuối và những thời điểm một điều kiện vừa chuyển từ đúng sang sai.

Một test có ích cần trả lời được hai câu hỏi: **nó đang kiểm tra nguy cơ nào** và **làm sao biết kết quả đúng**. Chỉ nhập vài số ngẫu nhiên rồi quan sát chương trình chạy xong chưa tạo được nhiều bằng chứng về tính đúng.

Bài học này hướng dẫn chọn ca nhỏ nhất, lớn nhất và các biên theo ràng buộc, sau đó tổ chức chúng thành một bộ kiểm thử có mục tiêu. Các ca phải nằm trong miền đầu vào mà đề cho phép, trừ khi bạn ghi rõ đang nghiên cứu một biến thể ngoài phạm vi bài gốc.

## 1. Test là một giả thuyết lỗi được cụ thể hóa

Ví dụ, nếu bạn nghi biến đáp án khởi tạo bằng `0` có thể sai khi mọi đáp án hợp lệ đều âm, hãy dùng một dãy toàn âm và biết trước đáp án. Nếu bạn nghi truy vấn xử lý thiếu đầu phải, hãy dùng đoạn một phần tử hoặc đặt một giá trị khác biệt ở đúng đầu phải.

Có thể viết trước khi chạy:

```text
Giả thuyết: chương trình bỏ sót phần tử cuối đoạn.
Ca thử: đoạn chỉ gồm phần tử cuối dãy, có giá trị khác 0.
Đáp án đúng: chính giá trị phần tử đó.
Nếu lệch: xem công thức đoạn và điều kiện dừng vòng lặp.
```

Cách này tốt hơn một danh sách test không biết mỗi ca phục vụ điều gì. Khi test thất bại, bạn có ngay một hướng chẩn đoán; khi nó đạt, bạn biết giả thuyết đã được kiểm tra trong phạm vi nào.

Test không thay thế chứng minh thuật toán. Một bộ ca hữu hạn đạt hết vẫn có thể bỏ sót lỗi. Tuy nhiên, test có mục tiêu giúp phát hiện những chỗ mã không khớp lập luận và những tiền đề bạn đã đọc thiếu.

## 2. Bắt đầu bằng miền đầu vào hợp lệ

Trước khi tạo ca, ghi lại:

| Nhóm thông tin | Cần xác định |
| --- | --- |
| Kích thước | `n` nhỏ nhất, lớn nhất; có cho phép rỗng không? |
| Miền giá trị | Có số âm, `0`, giá trị trùng và cận lớn nào? |
| Quan hệ giữa tham số | Ví dụ `1 ≤ k ≤ n`, `l ≤ r` hoặc tổng kích thước nhiều test |
| Cấu trúc | Cây, đồ thị đơn, liên thông, dãy đã sắp hay dữ liệu tùy ý? |
| Tồn tại đáp án | Có bảo đảm nghiệm hay cần trả kết quả vô nghiệm? |
| Định dạng | Một bộ, nhiều bộ, đọc đến EOF hay có dấu kết thúc? |
| Điều kiện chấm | Đáp án duy nhất, số thực có sai số hay nhiều phương án hợp lệ? |

Nếu đề cho `1 ≤ n`, dữ liệu `n = 0` không phải ca hợp lệ để kết luận lời giải sai. Nó có thể hữu ích khi kiểm tra một thư viện tổng quát do bạn viết, nhưng phải tách rõ mục tiêu đó khỏi kiểm tra bài thi.

Tương tự, nếu đề bảo đảm đầu vào là cây, không dùng một đồ thị có chu trình để đòi mã dành riêng cho cây phải xử lý như bài tổng quát. Hãy dùng những cây hợp lệ có cấu trúc khó như đường đi hoặc hình sao.

Một ca “khó” nhưng sai định dạng có thể chỉ kiểm tra bộ đọc hoặc làm chương trình chờ. Nó chưa tạo bằng chứng về thuật toán trên miền thật của đề.

## 3. Test nhỏ nhất: làm lộ khởi tạo và vòng lặp rỗng

Kích thước nhỏ nhất thường khiến một số vòng lặp không chạy, một số cấu trúc chưa có phần tử hoặc phần khởi tạo chính là đáp án cuối.

Các câu hỏi nên đặt:

- Nếu chỉ có một phần tử, chương trình có đọc đúng và trả đúng nó không?
- Nếu cấu trúc rỗng được phép, có truy cập phần tử đầu không tồn tại không?
- Nếu `n = k`, còn đúng một cửa sổ; mã có cần vòng dịch chạy để tạo đáp án không?
- Nếu không có truy vấn, chương trình có in thừa dữ liệu không?
- Nếu chỉ có một đỉnh và không có cạnh, duyệt có khởi tạo đúng không?

Không có một “test nhỏ nhất” duy nhất cho mọi chiều dữ liệu. Với bài có `n`, `m`, `q`, các cận có thể tương tác. Một đồ thị liên thông có `n > 1` không thể có `m = 0`, nên phải chọn tổ hợp hợp lệ.

### Test nhỏ nhất không nhất thiết có giá trị nhỏ nhất

Dãy một phần tử bằng `-10^9` vẫn là ca nhỏ về kích thước nhưng cực trị về giá trị. Nó có thể đồng thời kiểm tra khởi tạo âm và kiểu số.

Ngược lại, một dãy rất dài toàn `0` lớn về số phần tử nhưng đơn giản về giá trị. Phân biệt hai chiều giúp bạn không bỏ sót các kết hợp quan trọng.

## 4. Test lớn nhất: tách số lượng, độ lớn và cấu trúc

Có ít nhất ba nghĩa khác nhau của “lớn nhất”:

1. **Nhiều phần tử hoặc thao tác nhất:** kiểm tra thời gian, bộ nhớ và tổng dữ liệu.
2. **Giá trị có độ lớn lớn nhất:** kiểm tra tổng, tích, phép đổi dấu và chuyển kiểu.
3. **Cấu trúc gây nhiều công việc nhất:** kiểm tra trường hợp xấu của thuật toán.

Một dãy gần cận `n` nhưng mọi truy vấn chỉ hỏi một phần tử chưa phải ca nặng nhất cho thuật toán cộng trực tiếp mỗi đoạn. Một cây nhiều đỉnh nhưng rất nông chưa kiểm tra được độ sâu đệ quy như cây dạng đường đi.

Vì vậy, khi tạo dữ liệu lớn, ghi rõ bạn đang ép giới hạn nào. Nếu muốn kiểm tra thời gian, chọn cấu trúc tạo nhiều lượt xử lý theo phân tích. Nếu muốn kiểm tra tràn số, chọn giá trị làm biểu thức trung gian tiến gần cận của nó.

Không phải mọi cận lớn nhất đều được phép xuất hiện đồng thời. Nếu tổng `n` của mọi test không vượt `200000`, không tạo một nghìn test, mỗi test đều có `n = 200000`, rồi coi đó là đầu vào hợp lệ của bài.

## 5. Biên của điều kiện: thử hai phía và điểm bằng nhau

Một điều kiện có ngưỡng thường cần ít nhất ba vị trí quanh ngưỡng, nếu đều thuộc miền hợp lệ:

```text
Ngay dưới ngưỡng.
Đúng tại ngưỡng.
Ngay trên ngưỡng.
```

Ví dụ:

| Điều kiện | Những ca nên cân nhắc |
| --- | --- |
| Tổng không vượt `S` | Tổng `S - 1`, `S`, `S + 1` với dữ liệu phù hợp |
| Tìm phần tử đầu không nhỏ hơn `x` | Giá trị nhỏ hơn, bằng và lớn hơn `x`; có nhiều phần tử bằng `x` |
| Nhánh thuật toán dùng khi `n ≤ B` | `n = B` và `n = B + 1`, nếu cả hai hợp lệ |
| Hai khoảng được phép chạm nhau | Kết thúc khoảng trước bằng bắt đầu khoảng sau |
| Đếm phần tử thuộc `[L, R]` | Giá trị bằng `L`, bằng `R` và sát ngoài hai đầu |

Điểm bằng nhau dễ làm lộ sự khác biệt giữa `<` với `≤`, hoặc `>` với `≥`. Nhưng không sửa dấu chỉ vì một test lệch: cần hiểu ý nghĩa của điều kiện và cập nhật chứng minh tương ứng.

Với số nguyên có giới hạn, tránh tính `min_value - 1` hoặc `max_value + 1` khi chính phép tạo test đã vượt kiểu. Một bộ sinh sai số học có thể làm bạn kiểm tra một dữ liệu khác ý định.

## 6. Vị trí đáp án là một chiều kiểm thử riêng

Một thuật toán quét có thể đúng khi đáp án nằm giữa nhưng bỏ sót đầu hoặc cuối. Nên thử:

- Đáp án duy nhất ở đầu.
- Đáp án duy nhất ở cuối.
- Đáp án nằm giữa.
- Mọi vị trí đều cho giá trị bằng nhau.
- Có nhiều đáp án tối ưu nhưng không phải mọi vị trí.

Nếu cần in chỉ số, còn phải xem quy tắc hòa: bất kỳ đáp án, chỉ số nhỏ nhất hay thứ tự từ điển? Một bản trả đúng giá trị nhưng sai quy tắc chọn vị trí vẫn có thể bị loại.

Với truy vấn đoạn, có thể thử đoạn một phần tử ở đầu, ở cuối, toàn dãy và đoạn nằm hoàn toàn bên trong. Các ca này gắn trực tiếp với quy ước chỉ số và hai đầu có được tính hay không.

Nếu dãy được đánh chỉ số từ `1` ở đầu vào nhưng lưu từ `0` trong mã, hãy viết rõ bước chuyển. Đừng tạo toàn truy vấn nằm xa hai đầu rồi cho rằng công thức chuyển chỉ số đã được kiểm tra đủ.

## 7. Giá trị đặc biệt: dấu, lặp và thứ tự

Một bộ test cho bài xử lý dãy thường cân nhắc các nhóm sau, tùy đề cho phép:

| Cấu trúc giá trị | Nguy cơ có thể làm lộ |
| --- | --- |
| Toàn số âm | Khởi tạo bằng `0`, vô tình cho phép chọn rỗng |
| Toàn số `0` | Nhầm tăng nghiêm ngặt với không giảm; nhiều đáp án bằng nhau |
| Toàn số dương | Cận tổng lớn, cửa sổ ít hoặc nhiều lần thu hẹp tùy bài |
| Nhiều phần tử trùng | Sai tần suất, dấu bằng, bỏ trùng không đúng |
| Tăng dần hoặc giảm dần | Giả định thứ tự, quy tắc tham lam, trường hợp xấu của cách cài |
| Xen kẽ âm dương | Giả định tổng đơn điệu, cập nhật trạng thái và triệt tiêu |
| Một phần tử khác biệt | Bỏ sót một vị trí, loại nhầm phần tử hoặc cập nhật sai |
| Giá trị gần cận lớn | Tràn tổng, tích hoặc chuyển kiểu |

Không áp dụng máy móc toàn bộ bảng cho mọi bài. Nếu bài chỉ có số dương, “toàn âm” không hợp lệ. Nếu bài về đồ thị, cách diễn đạt tương ứng có thể là đỉnh cô lập, nhiều đường đi bằng nhau hoặc trọng số trùng.

Điểm chung là tạo cấu trúc có lý do. Dữ liệu ngẫu nhiên có thể hiếm khi tạo được dãy toàn bằng nhau hoặc một chuỗi trạng thái sâu nhất, dù những ca đó rất quan trọng.

## 8. Ví dụ xuyên suốt: tổng lớn nhất của đoạn có đúng k phần tử

### 8.1. Đề bài minh họa

Cho `n` số nguyên và số nguyên `k`, với:

```text
1 ≤ k ≤ n ≤ 200000
|a[i]| ≤ 10^9
```

Tìm tổng lớn nhất của một đoạn con liên tiếp có đúng `k` phần tử. Chỉ in giá trị tổng; không cần in vị trí.

Định dạng một đầu vào:

```text
n k
a[0] a[1] ... a[n − 1]
```

Một ca:

```text
5 3
2 -1 4 -2 3
```

Ba tổng cửa sổ là `5`, `1`, `5`, nên đáp án là `5`.

### 8.2. Những giả định dễ sai

Một lời giải cửa sổ trượt có thể mắc:

- Khởi tạo `best = 0` dù mọi tổng hợp lệ có thể âm.
- Tính thiếu phần tử cuối của cửa sổ đầu.
- Dịch sai phần tử bị trừ.
- Không xét cửa sổ cuối.
- Không tạo đáp án khi `n = k` vì chỉ cập nhật trong vòng dịch.
- Lưu tổng bằng kiểu không đủ rộng.
- Dùng dữ liệu của test trước nếu chương trình được tổ chức giải nhiều ca.

Mỗi giả định tạo một mục tiêu kiểm thử riêng. Không cần một dữ liệu lớn để phát hiện mọi lỗi này.

## 9. Bộ ca nhỏ có đáp án tính tay

Mỗi dòng dưới đây mô tả **một lần chạy độc lập** theo định dạng của bài minh họa, không phải các dòng được nối thành một đầu vào mới.

| `n`, `k` | Dãy | Đáp án | Mục tiêu |
| --- | --- | --- | --- |
| `1, 1` | `[-5]` | `-5` | Khởi tạo âm và không có lần dịch |
| `4, 1` | `[-4, -2, -8, -3]` | `-2` | Cửa sổ một phần tử, mọi đáp án âm |
| `4, 4` | `[-4, -2, -8, -3]` | `-17` | Chỉ có đúng một cửa sổ |
| `4, 2` | `[9, 8, -100, -100]` | `17` | Đáp án duy nhất ở đầu |
| `4, 2` | `[-100, -100, 8, 9]` | `17` | Đáp án duy nhất ở cuối |
| `5, 2` | `[-100, 8, 9, -100, -100]` | `17` | Đáp án ở giữa |
| `4, 2` | `[3, 3, 3, 3]` | `6` | Nhiều đáp án bằng nhau |
| `4, 2` | `[0, -2, 0, -1]` | `-1` | Có `0` nhưng không có cửa sổ tổng `0` |
| `4, 2` | `[5, -4, 5, -4]` | `1` | Các tổng bằng nhau với phần tử khác nhau |
| `3, 3` | `[1000000000, 1000000000, 1000000000]` | `3000000000` | Tổng vượt số nguyên có dấu 32 bit |
| `3, 3` | `[-1000000000, -1000000000, -1000000000]` | `-3000000000` | Tổng âm vượt phạm vi 32 bit |

### Kiểm tra lại một ca thay vì chỉ tin bảng

Với `[0, -2, 0, -1]`, `k = 2`, các tổng là:

```text
0 + (-2) = -2
-2 + 0 = -2
0 + (-1) = -1
```

Đáp án là `-1`. Nếu khởi tạo `best = 0`, mã có thể trả một giá trị không thuộc bất kỳ cửa sổ hợp lệ nào.

Với `[-100, -100, 8, 9]`, các tổng là `-200`, `-92`, `17`. Nếu bỏ lượt cuối, lỗi hiện ra rõ và có thể liên hệ trực tiếp với điều kiện vòng lặp.

Các ca có giá trị lớn chỉ có ba phần tử nhưng vẫn kiểm tra được kiểu tổng. Đây là ví dụ về một test nhỏ, dễ hiểu mà có sức phát hiện lỗi số học cao.

## 10. Tạo ca lớn có đáp án bằng công thức

Test lớn khó tính tay từng bước, nên ưu tiên cấu trúc có đáp án suy ra được.

### 10.1. Mọi giá trị bằng nhau

Nếu mọi phần tử đều bằng `c`, mọi cửa sổ có tổng `k × c`.

Ví dụ:

```text
n = 200000
k = 100000
Mọi phần tử bằng 1000000000
Đáp án = 100000000000000
```

Ca này kiểm tra tổng lớn, việc đọc đủ dữ liệu và thời gian quét. Nếu thay mọi phần tử bằng số đối, đáp án là số đối tương ứng; vẫn không được so với `0` như một cửa sổ rỗng.

Nếu `k = n = 200000` và mọi phần tử bằng `10^9`, đáp án là `2 × 10^14`. Đây là cận tổng phù hợp với ràng buộc của bài minh họa.

### 10.2. Giá trị xen kẽ

Với dãy xen kẽ `10^9`, `-10^9`, nếu `k` chẵn, mọi tổng cửa sổ bằng `0`. Nếu `k` lẻ và dãy có cả hai kiểu đầu cửa sổ, giá trị lớn nhất là `10^9`.

Điều kiện “có cả hai kiểu đầu cửa sổ” cần được kiểm tra theo `n`, `k`; không mặc định đúng khi chỉ có một cửa sổ. Ví dụ `n = k` thì dấu của phần tử đầu có thể quyết định tổng duy nhất.

### 10.3. Một khối nổi bật

Tạo một đoạn gồm đúng `k` phần tử lớn ở đầu hoặc cuối, các phần còn lại nhỏ hơn rõ rệt. Bạn có thể suy vị trí cửa sổ tối ưu và kiểm tra việc duyệt đủ hai biên trên kích thước lớn.

Khi tính đáp án tham chiếu bằng công thức, hãy dùng kiểu đủ rộng ngay trong bộ sinh hoặc công cụ kiểm tra. Một đáp án tham chiếu bị tràn có thể khiến chương trình đúng bị báo sai.

Không cần chạy mọi biến thể lớn nếu chúng không kiểm tra thêm một nguy cơ chưa giải quyết. Một vài cấu trúc có lý do thường hữu ích hơn nhiều tệp lớn gần như giống nhau.

## 11. Dùng lời giải chậm làm đối chứng cho ca nhỏ

Với bài minh họa, có thể tính lại tổng từng cửa sổ bằng cách trực tiếp, không dùng cùng công thức cập nhật với lời giải tối ưu:

```python
def reference(a, k):
    assert 1 <= k <= len(a)
    best = None

    for left in range(len(a) - k + 1):
        total = 0
        for position in range(left, left + k):
            total += a[position]
        if best is None or total > best:
            best = total

    return best
```

Hàm cố ý dùng `O((n - k + 1)k)` thời gian để giữ ý nghĩa đơn giản. Chỉ dùng trên dãy nhỏ; nó không phải lời giải hướng tới `n = 200000`.

`best = None` biểu diễn chưa có ứng viên. Mỗi giá trị cập nhật đều đến từ một cửa sổ thật. Bản đối chứng vẫn cần được kiểm tra bằng các ca tính tay, vì một chương trình được gọi là “tham chiếu” chưa tự bảo đảm không có lỗi.

### Liệt kê toàn bộ một miền nhỏ

Để kiểm tra một hàm lời giải tối ưu `candidate(a, k)`, có thể dùng mọi dãy ngắn có giá trị trong `{-1, 0, 1}`:

```python
from itertools import product

for n in range(1, 6):
    for values in product((-1, 0, 1), repeat=n):
        a = list(values)
        for k in range(1, n + 1):
            expected = reference(a, k)
            actual = candidate(a, k)
            if actual != expected:
                print("Mismatch:", a, k, expected, actual)
                raise SystemExit(1)
```

`candidate` là hàm bạn cần cung cấp, không phải một hàm thư viện có sẵn. Nếu chương trình được chạy như tiến trình riêng, công cụ điều phối phải chuyển mỗi ca sang đúng định dạng đầu vào và thu kết quả phù hợp.

Miền liệt kê nhỏ bao phủ nhiều tổ hợp dấu, giá trị trùng và độ dài cửa sổ. Nó không kiểm tra cận số lớn, hiệu năng hoặc mọi giá trị ngoài miền. Vì vậy, kết hợp nó với các ca cực trị đã thiết kế, không dùng như chứng minh toàn bộ.

## 12. Ca biên cho đồ thị và cây

Trong bài đồ thị, biên không chỉ là số đỉnh và cạnh.

| Cấu trúc | Điều cần kiểm tra |
| --- | --- |
| Một đỉnh, không cạnh nếu được phép | Khởi tạo, nguồn bằng đích và thành phần đơn |
| Nhiều đỉnh cô lập nếu được phép | Có duyệt mọi thành phần hay chỉ từ một đỉnh? |
| Đường đi dài | Độ sâu đệ quy, cập nhật theo chuỗi |
| Hình sao | Một đỉnh có bậc rất lớn, nhiều con cùng cha |
| Chu trình | Cơ chế đánh dấu và tránh xử lý lặp |
| Nhiều đường cùng độ dài | Phá hòa, đếm số đường và phục hồi đáp án |
| Đích không tới được nếu được phép | Giá trị vô nghiệm và truy vết |
| Cạnh song song hoặc khuyên nếu được phép | Cách đếm, lưu cạnh và giả định đồ thị đơn |

Mỗi ca phải giữ đúng loại đồ thị. Nếu đề bảo đảm cây, một chu trình không hợp lệ. Nếu bài nói đồ thị đơn, không thêm cạnh song song chỉ để làm chương trình khó xử lý.

Với bài đường đi có trọng số, thử các giá trị trọng số sát biên được cho. Đừng tự thêm trọng số âm vào một bài bảo đảm không âm. Nếu thuật toán chỉ đúng vì trọng số không âm, lập luận và test phải phản ánh đúng phạm vi đó.

Với lưới, cân nhắc một hàng, một cột, đường bị chặn, hành lang hẹp, vị trí ở góc và trường hợp không tới được nếu đề cho phép. Độ lớn hai chiều và tổng số ô cần được phân tích cùng nhau.

## 13. Các trường hợp không tồn tại hoặc nhiều đáp án

### 13.1. Vô nghiệm vẫn có thể là đầu vào hợp lệ

Nếu đề nói in `-1` khi không tìm được, hãy có một ca không có đáp án. Không được bỏ nó vì “hệ thống luôn cấp dữ liệu hợp lệ”: hợp lệ không đồng nghĩa luôn có nghiệm.

Kiểm tra chương trình không truy vết từ một trạng thái chưa tới được, không đọc một vị trí tìm kiếm bằng `end()` và không in một ứng viên mặc định chưa thỏa điều kiện.

### 13.2. Nhiều đáp án đúng cần bộ kiểm tra theo tính chất

Nếu bài yêu cầu bất kỳ đường đi hợp lệ, hai chuỗi bước khác nhau có thể đều đúng. So với đúng một chuỗi mẫu có thể báo sai đối với một lời giải hợp lệ khác.

Công cụ kiểm tra cần xác nhận các điều kiện của bài: điểm bắt đầu, mỗi bước hợp lệ, điểm kết thúc, độ dài và điều kiện tối ưu nếu yêu cầu. Chỉ kiểm tra số bước không đủ để phát hiện đường đi xuyên tường hoặc sai đích.

Tương tự, với một tập cạnh thêm vào để nối các thành phần, cần kiểm tra cả số cạnh và tính liên thông sau khi thêm. Một phương án có đúng số cạnh nhưng nối lặp trong cùng thành phần vẫn có thể sai.

Các ca nhiều đáp án cũng kiểm tra việc bạn đã hiểu đúng quy tắc hòa. Nếu bài yêu cầu đáp án nhỏ nhất theo một thứ tự, bộ kiểm tra chỉ xác nhận tính hợp lệ chưa đủ.

## 14. Nhiều bộ kiểm thử: biên nằm cả ở thứ tự các bộ

Một cấu trúc có thể được khởi tạo đúng cho bộ đầu tiên nhưng còn dữ liệu cũ ở bộ sau. Vì vậy, nếu định dạng bài cho nhiều bộ, hãy kiểm tra:

```text
Một bộ lớn rồi một bộ nhỏ.
Một bộ có đáp án rồi một bộ vô nghiệm.
Một bộ có nhiều quan hệ rồi một bộ hầu như không có.
Hai bộ giống nhau liên tiếp.
Nhiều bộ nhỏ đạt cận tổng cho phép.
```

Nếu đề chỉ nhận một bộ mỗi lần chạy, không tự nối các ca như thể có số `t`. Công cụ có thể khởi động chương trình riêng cho từng tệp. Nếu muốn kiểm tra hàm được gọi nhiều lần trong cùng tiến trình, dùng một bộ điều phối cục bộ riêng và ghi rõ giao diện đó.

### Kiểm tra tổng tài nguyên

Một thuật toán quét tuyến tính theo từng bộ có thể có tổng `O(t + Σ n[i])`. Nhưng nếu mỗi bộ xóa đủ `U` ô của một mảng lớn, còn có thành phần `O(tU)`.

Do đó, nhiều bộ nhỏ có thể là tình huống nặng cho phần khởi tạo, trong khi một bộ lớn có thể nặng cho thuật toán bậc hai. Cần chọn phân bố dữ liệu theo loại chi phí, không chỉ tổng số phần tử.

Bộ nhớ cũng phụ thuộc việc giải phóng hoặc giữ dữ liệu. Nếu giữ mọi bộ và mọi đầu ra đến cuối, đỉnh có thể theo tổng kích thước. Nếu xử lý lần lượt, dữ liệu chính có thể chỉ theo bộ lớn nhất cùng các vùng chung.

## 15. Tách kiểm thử tính đúng khỏi kiểm tra hiệu năng

| Nhóm kiểm tra | Dữ liệu thường phù hợp | Bằng chứng mong đợi |
| --- | --- | --- |
| Tính đúng cơ bản | Ca nhỏ có đáp án tính tay | Hiểu đề, định dạng và công thức đúng trên ca |
| Biên cài đặt | Một phần tử, dấu bằng, đầu cuối, giá trị trùng | Không lệch chỉ số hoặc khởi tạo |
| Đối chiếu thuật toán | Nhiều ca nhỏ và lời giải chậm | Tìm phản ví dụ cho lời giải nhanh |
| Kiểu số | Ít phần tử nhưng giá trị lớn; số đếm lớn | Phép toán trung gian và biến lưu đủ rộng |
| Thời gian | Dữ liệu lớn gây nhiều công việc | Cấu hình thực thi và độ phức tạp phù hợp |
| Bộ nhớ | Dữ liệu làm nhiều vùng cùng tồn tại | Đỉnh bộ nhớ không vượt giới hạn theo cách đo |

Một bộ test có thể phục vụ nhiều mục tiêu, nhưng nên biết bạn đang dùng kết quả để kết luận gì. Chạy rất nhanh trên ba phần tử không cho biết khả năng xử lý hai trăm nghìn phần tử. Chạy xong dữ liệu lớn không biết đáp án lại chưa xác nhận tính đúng.

Nếu bật công cụ phát hiện lỗi bộ nhớ hoặc kiểm tra bổ sung, số đo thời gian và bộ nhớ của bản đó có thể khác bản nộp thông thường. Dùng nó để tìm lỗi trên những đường chạy đã thử, rồi đo tài nguyên bằng cấu hình phù hợp khi cần.

Không thêm hàng triệu dòng log rồi dùng thời gian đó để phán đoán hiệu năng thuật toán. Mốc chẩn đoán chỉ nên đủ để xác định tiến độ và trạng thái đáng nghi.

## 16. Giữ đáp án tham chiếu đáng tin cậy

Một test thiếu nguồn đối chiếu dễ làm bạn chỉ kiểm tra rằng chương trình không bị dừng. Có thể tạo đáp án bằng:

- Tính tay trên dữ liệu nhỏ.
- Công thức cho cấu trúc đặc biệt, như mọi phần tử bằng nhau.
- Một lời giải chậm, đơn giản cho miền nhỏ.
- Một bộ kiểm tra tính hợp lệ cho bài có nhiều đáp án.
- Một phép tính có độ chính xác phù hợp khi bài dùng số thực.

Nên dùng hơn một nguồn cho những ca nền quan trọng. Chẳng hạn, kiểm tra bản vét cạn bằng vài ví dụ tính tay trước khi dùng nó tạo hàng nghìn đáp án.

Đáp án tham chiếu có thể sai do tràn kiểu, nhầm chỉ số hoặc cùng hiểu sai đề với lời giải cần kiểm tra. Khi hai bản khác nhau, đừng mặc định bản nhanh sai; hãy quay lại đặc tả và một ca đã thu nhỏ.

Với số thực, không so chuỗi chỉ vì hai bản cùng in một số chữ số. Dùng đúng điều kiện sai số của bài và một nguồn giá trị đủ tin cậy. Với đầu ra cần khoảng trắng có ý nghĩa, không dùng bộ so bỏ mọi khoảng trắng.

## 17. Lưu ca lỗi và rút gọn trước khi sửa

Khi một ca làm lộ lỗi, giữ:

```text
Đầu vào nguyên vẹn.
Đáp án đúng hoặc lý do phương án không hợp lệ.
Đầu ra thực tế, mã thoát và thông báo liên quan.
Bản mã, ngôn ngữ và cách chạy.
Giả thuyết nguyên nhân.
```

Sau đó tìm cách giảm số phần tử, thao tác hoặc độ lớn giá trị mà vẫn giữ đầu vào hợp lệ và vẫn gây sai. Không bắt buộc phải tìm ca nhỏ nhất tuyệt đối; mục tiêu là một ca đủ nhỏ để hiểu.

Nếu lỗi liên quan tràn, giảm quá mạnh giá trị có thể làm lỗi biến mất. Nếu lỗi liên quan độ sâu, rút ngắn cây có thể không còn vượt tài nguyên. Giữ đúng cơ chế gây lỗi, không chỉ cố giảm mọi con số.

Sau khi sửa, ca đó trở thành một kiểm tra hồi quy: một bằng chứng rằng lỗi cũ không quay lại ở những thay đổi sau. Chạy thêm các ca liên quan đến phần vừa sửa, thay vì chỉ thử lại mẫu.

Không sửa ngẫu nhiên nhiều điều kiện rồi nộp đến khi được chấp nhận mà không ghi nguyên nhân. Khi không biết thay đổi nào có tác dụng, khó chuyển trải nghiệm đó thành một thói quen tránh lỗi ở bài mới.

## 18. Một bộ kiểm thử vừa đủ trước lần nộp

Tùy độ phức tạp của bài, có thể chọn:

1. Mẫu đã cho, để xác nhận định dạng và cách chạy.
2. Kích thước nhỏ nhất hợp lệ.
3. Một vài biên quyết định của chính thuật toán: dấu bằng, phần tử trùng, đáp án đầu hoặc cuối.
4. Ca kiểm tra kiểu số nếu có tổng, tích hoặc số đếm lớn.
5. Ca vô nghiệm hoặc nhiều đáp án nếu bài cho phép.
6. Đối chiếu nhỏ nếu thuật toán mới, nhiều trạng thái hoặc khó tự kiểm chứng bằng mắt.
7. Dữ liệu lớn có mục tiêu nếu tài nguyên còn là rủi ro.

Đây là khung chọn, không phải yêu cầu tạo đủ mọi dạng cho mọi bài. Một bài rất đơn giản có thể chỉ cần vài ca rõ ràng; một cấu trúc dữ liệu mới có thể cần nhiều đối chiếu hơn.

Khi các kiểm tra phù hợp đã đạt và không còn mối lo mới, tiếp tục hoàn thiện hoặc nộp theo mục tiêu buổi luyện. Không cần chạy lại vô hạn những ca giống nhau chỉ để tăng số lượng.

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Tính hợp lệ.** Đề cho `1 ≤ k ≤ n`. Bạn dùng `k = 0` và chương trình bị lỗi. Có đủ cơ sở kết luận lời giải sai với đề không? Nếu muốn dùng ca đó cho hàm tổng quát, cần nói rõ điều gì?

**Bài 2 — Nhỏ nhất.** Trong bài cửa sổ độ dài `k`, vì sao `n = k = 1`, phần tử `-5`, là một ca có giá trị cao? Những vòng nào có thể không chạy, và đáp án đúng là gì?

**Bài 3 — Đúng tại biên.** Một bài hỏi phần tử không nhỏ hơn `x`. Nếu mọi test chỉ có giá trị khác `x`, nguy cơ nào chưa được kiểm tra? Hãy đề xuất một dãy có nhiều phần tử bằng `x`.

**Bài 4 — Tính tay.** Với `n = 4`, `k = 2`, dãy `[0, -2, 0, -1]`, hãy liệt kê mọi tổng và xác định đáp án. Vì sao `best = 0` không phù hợp?

**Bài 5 — Lớn về giá trị.** Với ba phần tử `10^9`, `k = 3`, đáp án là bao nhiêu? Vì sao ca rất nhỏ này vẫn kiểm tra được một rủi ro thường chỉ bị nghĩ là xuất hiện ở dữ liệu lớn?

**Bài 6 — Lớn về cấu trúc.** Bạn muốn kiểm tra độ sâu DFS trên cây. Một cây hình sao rất lớn có đại diện tốt cho độ sâu xấu nhất không? Cây dạng nào phù hợp hơn, và điều gì cần ghi về môi trường?

**Bài 7 — Nhiều test.** Bài giới hạn tổng kích thước `200000`. Bạn sinh 1000 test, mỗi test 200000 phần tử. Vì sao ca này không hợp lệ theo cận tổng? Hai loại phân bố hợp lệ nào có thể kiểm tra các chi phí khác nhau?

**Bài 8 — Nhiều đáp án.** Một chương trình in đường đi khác đáp án mẫu nhưng có cùng độ dài. Có thể kết luận đúng hoặc sai chỉ từ điều đó không? Bộ kiểm tra cần xác nhận những tính chất nào?

**Bài 9 — Chọn bước tiếp.** Một ca ngẫu nhiên lớn cho sai khác giữa lời giải nhanh và đối chứng. Bạn nên lưu gì trước, và vì sao rút gọn ca có thể hữu ích hơn việc sinh thêm nhiều ca rồi bỏ qua đầu vào cũ?

### Gợi ý tự đối chiếu

1. Chưa đủ vì ca vi phạm miền đề. Nếu hàm được thiết kế hỗ trợ `k = 0`, đó là một giao diện khác cần định nghĩa và kiểm tra riêng.
2. Nó kiểm tra dữ liệu nhỏ nhất, tổng âm và trường hợp không có lượt dịch cửa sổ. Khởi tạo phải tự tạo đáp án `-5`, không chờ vòng sau cập nhật.
3. Chưa kiểm tra dấu bằng và quy tắc chọn biên giữa các phần tử trùng. Ví dụ `[1, 3, 3, 3, 8]`, `x = 3`, giúp kiểm tra vị trí đầu hoặc cuối theo yêu cầu.
4. Các tổng là `-2`, `-2`, `-1`; đáp án `-1`. Giá trị `0` không là tổng của cửa sổ hợp lệ nào, nên không thể dùng làm ứng viên đáp án theo ý nghĩa đó.
5. Đáp án `3000000000`, vượt số nguyên có dấu 32 bit. Rủi ro phụ thuộc độ lớn phép toán, không chỉ số phần tử; kiểm tra cả kiểu toán hạng trung gian.
6. Hình sao có độ sâu nhỏ nếu chọn gốc ở tâm. Đường đi có thể tạo độ sâu tuyến tính. Cần ghi ngôn ngữ, phiên bản, lượng dữ liệu mỗi lời gọi và giới hạn ngăn xếp liên quan; không có một ngưỡng an toàn chung cho mọi máy.
7. Tổng lên tới hai trăm triệu, vượt cận. Có thể thử một bộ gần cận để ép phần xử lý, và nhiều bộ nhỏ có tổng hợp lệ để ép khởi tạo hoặc đặt lại trạng thái.
8. Chưa đủ. Cần xác nhận điểm đầu, mỗi bước hợp lệ, điểm đích, giới hạn và tính ngắn nhất hoặc điều kiện tối ưu nếu đề yêu cầu. Cùng độ dài có thể vẫn xuyên tường hoặc sai đích; khác mẫu có thể vẫn đúng.
9. Giữ đầu vào, các kết quả, bản mã và thông tin chạy. Rút gọn giúp tìm giả định hoặc câu lệnh đầu tiên gây sai, tạo một ca dễ tái hiện và kiểm tra bản sửa.

Thiết kế test hiệu quả bắt đầu từ ràng buộc và những quan hệ mà thuật toán cần giữ. Hãy chọn ca nhỏ để hiểu lỗi, ca cực trị để kiểm tra số học và tài nguyên, cùng các biên làm thay đổi điều kiện. Khi mỗi ca có mục tiêu và nguồn đáp án rõ, kiểm thử sẽ tạo bằng chứng hữu ích cho việc sửa và hoàn thiện lời giải.