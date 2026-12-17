# Kiểm tra bất biến, thuộc tính và quan hệ giữa các bộ dữ liệu

Không phải lúc nào bạn cũng biết sẵn đáp án của một ca lớn. Tuy nhiên, có thể biết điều gì phải luôn đúng trong lúc thuật toán chạy, kết quả phải thỏa những ràng buộc nào, hoặc một phép biến đổi đầu vào phải tác động đến đáp án ra sao.

Những thông tin đó tạo ra ba hướng kiểm thử bổ sung: kiểm tra **bất biến**, kiểm tra **thuộc tính** và kiểm tra **quan hệ giữa các bộ dữ liệu**, thường gọi là kiểm thử biến hình. Chúng giúp tìm lỗi ngoài những ví dụ có đáp án cố định, nhưng bản thân các điều kiện kiểm tra cũng cần được suy ra đúng từ đặc tả.

Sau bài học, bạn cần có khả năng:

- Phân biệt một bất biến trạng thái với một thuộc tính đầu ra.
- Viết quan hệ biến hình có tiền điều kiện rõ ràng.
- Kiểm tra hệ thống có trạng thái bằng gán lặp, thứ tự cập nhật và truy vấn không làm đổi ý nghĩa dữ liệu.
- Nhận ra những thuộc tính quá yếu hoặc sai với một phần miền đầu vào.
- Lưu, rút gọn và giải thích một lần vi phạm thay vì chỉ báo chương trình sai.

## 1. Ba loại điều kiện cần phân biệt

| Loại | Câu hỏi chính | Ví dụ |
|---|---|---|
| Bất biến | Trong các thời điểm đã định, trạng thái phải mang ý nghĩa gì? | Sau khi xử lý `k` phần tử, tổng đang giữ bằng tổng tiền tố dài `k` |
| Thuộc tính đầu ra | Một kết quả hợp lệ phải thỏa điều gì? | Đường đi không ra ngoài lưới và kết thúc đúng đích |
| Quan hệ biến hình | Khi biến đổi đầu vào, các kết quả liên hệ thế nào? | Đảo mảng và ánh xạ đúng đầu mút giữ nguyên tổng đoạn tương ứng |

Ba loại có thể liên quan. Một thuộc tính có thể là hệ quả của bất biến; một quan hệ giữa hai lần chạy có thể dùng để kiểm tra cùng một thuộc tính. Nhưng cách thu thập bằng chứng khác nhau:

- Bất biến có thể kiểm tra ngay trong một lần chạy.
- Thuộc tính thường kiểm tra một trạng thái hoặc đầu ra cụ thể.
- Quan hệ biến hình so các lần chạy trên những dữ liệu có liên hệ đã biết.

Không phải mọi thuộc tính đều là một bất biến. “Đáp án cuối tối ưu” không tự là một mệnh đề đúng sau mỗi bước của một thuật toán đang xây nghiệm.

## 2. Bất biến phải có thời điểm và ý nghĩa rõ ràng

Ví dụ, sau khi xây đến vị trí `k`, mảng tiền tố có nghĩa:

```text
prefix[0] = 0
prefix[j] = tổng j phần tử đầu, với 1 ≤ j ≤ k
```

Ở thời điểm đó, không được yêu cầu các ô `j > k` đã là tổng đúng nếu chúng chưa được tính.

Một chứng minh bất biến thường có:

1. **Khởi tạo:** trạng thái ban đầu thỏa mệnh đề.
2. **Duy trì:** một bước hợp lệ giữ mệnh đề đúng ở thời điểm kế tiếp.
3. **Kết luận:** khi kết thúc, mệnh đề suy ra yêu cầu của bài.

Một kiểm tra trong mã chỉ quan sát những lần chạy đã thực hiện. Nó không tự thay ba phần lập luận này thành một chứng minh tổng quát.

### Ví dụ kiểm tra tiền tố trên ca nhỏ

Có thể xác nhận:

```text
prefix[0] = 0
prefix[i] - prefix[i - 1] = a[i]
```

theo quy ước mảng một gốc. Các đẳng thức nối giá trị lưu với dữ liệu gốc. Nếu chỉ kiểm tra `prefix[0] = 0`, một bảng toàn số `0` vẫn qua dù sai ở các ô còn lại.

### Một bất biến tưởng đúng nhưng sai

“`prefix` luôn không giảm” chỉ phù hợp khi mọi phần tử không âm. Với dãy `[3, -5]`, các tổng tiền tố là `[0, 3, -2]`, có bước giảm nhưng hoàn toàn đúng.

Bộ kiểm tra dùng bất biến sai sẽ báo lỗi cho một thuật toán đúng. Luôn ghi các điều kiện như không âm, đã sắp xếp hoặc đồ thị không có chu trình ngay trong phát biểu.

## 3. Bất biến biểu diễn khác với trạng thái có thể quan sát

Một cấu trúc dữ liệu có thể thay cách biểu diễn bên trong mà không đổi ý nghĩa bên ngoài.

Ví dụ:

- Truy vấn trên một cây đoạn có truyền nhãn có thể đẩy nhãn xuống các con.
- Tìm đại diện trong DSU có thể nén đường đi và sửa mảng cha.
- Một cấu trúc có thể xây bộ nhớ đệm khi đọc.

Vì thế, thuộc tính “truy vấn không thay đổi dữ liệu” nên được hiểu là không thay đổi **trạng thái trừu tượng mà người dùng quan sát**, không nhất thiết mọi byte trong cấu trúc phải giữ nguyên.

Nếu bạn so toàn bộ mảng nội bộ trước và sau truy vấn rồi yêu cầu giống hệt, có thể từ chối một cách cài đặt hợp lệ.

### Ví dụ DSU

Những điều có thể kiểm tra nếu đó là hợp đồng cài đặt:

- Mỗi đỉnh có một đại diện hợp lệ.
- Các gốc có cha là chính chúng.
- Hai đỉnh thuộc cùng tập thì tìm được cùng đại diện.
- Tổng kích thước tại **các gốc** bằng `n`.
- Một phép hợp nhất hai tập khác nhau làm số thành phần giảm `1`; hợp nhất hai đỉnh cùng tập không đổi số thành phần.

Không cộng mọi ô của mảng kích thước nếu các ô không phải gốc được phép giữ giá trị cũ không còn ý nghĩa. Bất biến phải khớp phần biểu diễn mà thuật toán thực sự định nghĩa.

## 4. Bài toán xuyên suốt: mảng với phép gán và tổng đoạn

Để có các quan hệ cụ thể, xét một bài tự chứa:

- Mảng có `n ≥ 1` số nguyên, chỉ số từ `1`.
- `assign(k, value)` gán giá trị ở vị trí `k`.
- `sum_range(L, R)` trả tổng trên đoạn đóng `[L,R]`.
- Giá trị được phép âm, bằng không hoặc dương.

Khi viết bộ kiểm thử nhỏ, có thể lấy `n ≤ 30`, giá trị khởi tạo và gán trong `[-1000,1000]`. Giả sử miền bài cho phép các giá trị đến `10⁶` về trị tuyệt đối, nên các phép biến đổi nhỏ trong ví dụ sau vẫn hợp lệ.

Dùng trường hợp:

```text
Mảng đầu: [2, -1, 4, 3]

Hỏi [2,4]
Gán vị trí 2 thành 7
Hỏi [1,3]
Gán vị trí 4 thành -2
Gán vị trí 1 thành 5
Hỏi [1,4]
```

Ba kết quả để tự đối chiếu là:

```text
6
13
14
```

Ví dụ này không phụ thuộc cấu trúc dữ liệu cụ thể. Có thể kiểm tra một mảng duyệt trực tiếp, cây Fenwick hoặc cây đoạn qua cùng hợp đồng thao tác.

## 5. Thuộc tính cục bộ của tổng đoạn

### 5.1. Đoạn một phần tử là một điểm neo

```text
sum_range(i, i) = giá trị hiện tại tại i
```

Sau `assign(i, value)`, truy vấn `[i,i]` phải trả đúng `value`.

Điểm neo này nối kết quả của cấu trúc với một dữ kiện có đáp án biết trực tiếp. Nó giúp phát hiện những hàm sai nhưng vẫn thỏa một số quan hệ đại số.

### 5.2. Chia đoạn không chồng lấn

Với `L ≤ M < R`:

```text
sum_range(L,R)
    = sum_range(L,M) + sum_range(M + 1,R)
```

Hai đoạn con rời nhau và hợp lại đúng đoạn ban đầu. Không dùng `[L,M]` và `[M,R]`, vì như vậy đếm phần tử `M` hai lần.

Nếu `L == R`, không có điểm chia thỏa điều kiện trên; không tự gọi một khoảng rỗng nếu giao diện không cho phép nó.

### 5.3. Lặp lại truy vấn không đổi kết quả

Nếu không có cập nhật xen giữa:

```text
query(L,R), query(L,R)
```

phải trả cùng giá trị. Truy vấn có thể thay biểu diễn nội bộ nhưng không được làm đổi mảng trừu tượng.

### 5.4. Đừng gán tính đơn điệu khi dữ liệu có số âm

Không thể kết luận mở rộng một đoạn luôn làm tổng tăng. Với `[5,-10]`, tổng `[1,1]` là `5`, còn tổng `[1,2]` là `-5`.

Một bộ kiểm tra áp tính đơn điệu này sẽ sai trên chính miền có số âm của bài.

## 6. Quan hệ của các phép cập nhật

### 6.1. Gán lặp là lũy đẳng

```text
assign(i, v)
assign(i, v)
```

đưa mảng tới cùng trạng thái với chỉ một lần gán. Các truy vấn sau đó phải có cùng kết quả.

Thuộc tính này dễ phát hiện một bản cài đặt nhầm phép gán thành cộng thêm. Khi biến đổi cả chuỗi thao tác, có thể nhân đôi liền nhau mỗi phép gán và giữ nguyên các truy vấn; dãy kết quả phải không đổi.

### 6.2. Hai phép gán ở hai vị trí khác nhau có thể đổi chỗ

Với `i ≠ j`, hai chuỗi:

```text
assign(i, x); assign(j, y)
assign(j, y); assign(i, x)
```

cho cùng trạng thái cuối, miễn là không đang so những truy vấn được đặt giữa hai phép gán.

Nếu có một truy vấn xen giữa, đầu ra trung gian có thể khác và không được yêu cầu giống nhau. Nếu hai phép gán cùng vị trí với hai giá trị khác nhau, đổi thứ tự cũng có thể đổi trạng thái cuối.

### 6.3. Gán rồi khôi phục

Nếu biết giá trị cũ tại `i` là `old`, chuỗi gán một giá trị khác rồi gán lại `old` khôi phục mảng ban đầu, khi không có thao tác khác làm thay đổi vị trí đó.

Có thể kiểm tra những truy vấn trước và sau chuỗi. Tuy nhiên, phải giữ đúng giá trị cũ, không dùng một giá trị đã bị ghi đè hoặc dữ liệu từ test trước.

## 7. Quan hệ biến hình trên toàn bộ dữ liệu

Một phép biến đổi phải áp vào mọi phần đầu vào ảnh hưởng đến ý nghĩa. Với hệ có cập nhật, chỉ đổi mảng đầu thường chưa đủ.

### 7.1. Cộng cùng một hằng số

Tạo bài toán mới bằng cách:

- Cộng `c` vào mọi phần tử ban đầu.
- Với mọi phép gán `assign(i,v)`, đổi thành `assign(i,v + c)`.
- Giữ nguyên các chỉ số truy vấn.

Khi đó ở mọi thời điểm, mảng mới bằng mảng gốc cộng `c` tại từng vị trí. Vì vậy truy vấn `[L,R]` có quan hệ:

```text
new_answer = old_answer + c · (R - L + 1)
```

Với `c = 3`, ba kết quả của ví dụ lần lượt trở thành:

```text
15
22
26
```

Nếu chỉ cộng vào mảng đầu mà giữ các giá trị gán cũ, quan hệ không còn đúng sau khi một vị trí bị cập nhật.

Ví dụ `[1,2]`, gán vị trí `1` thành `5`, rồi hỏi toàn mảng có đáp án `7`. Cộng `3` vào mảng đầu nhưng vẫn gán `5` tạo kết quả `10`, không phải `7 + 3·2 = 13`. Phép biến đổi đúng phải gán vị trí đó thành `8`.

### 7.2. Nhân với một hệ số

Nhân cả giá trị ban đầu và mọi giá trị gán với cùng số nguyên `k`, giữ nguyên chỉ số. Khi miền đầu vào và kiểu số vẫn cho phép:

```text
new_answer = k · old_answer
```

Vì mục tiêu ở đây là tổng, quan hệ đúng cả khi `k` âm hoặc bằng `0`. Với `k = -2`, kết quả ví dụ là `-12`, `-26`, `-28`.

Đừng suy rộng điều này sang một bài cực đại mà không kiểm tra điều kiện. Nhân số âm đảo thứ tự so sánh, nên một quan hệ đúng cho tổng chưa chắc giữ nguyên cho bài tối ưu khác.

### 7.3. Đảo mảng và ánh xạ chỉ số

Với mảng dài `n`, phép đảo đổi vị trí:

```text
i → n + 1 - i
```

Để giữ bài toán tương ứng:

- Đảo mảng ban đầu.
- Đổi phép gán vị trí `i` thành vị trí `n + 1 - i`, giữ giá trị.
- Đổi truy vấn `[L,R]` thành `[n + 1 - R, n + 1 - L]`.
- Giữ thứ tự các thao tác.

Mọi truy vấn tương ứng có cùng tổng, nên toàn bộ dãy kết quả giữ nguyên.

Chỉ đảo mảng mà không đổi chỉ số truy vấn và cập nhật không phải phép biến đổi đúng cho quan hệ này.

## 8. Mẫu kiểm tra quan hệ qua một giao diện chung

Giả sử `factory(values)` tạo một cấu trúc mới với hai phương thức:

```text
assign(position, value)
sum_range(left, right)
```

Các vị trí đều từ `1`. Đầu vào kiểm thử nhỏ có mọi giá trị ban đầu và gán trong `[-1000,1000]`, còn bài cho phép trị tuyệt đối đến `10⁶`. Các biến đổi cộng `3` và nhân `-2` dưới đây vì vậy giữ miền hợp lệ.

```python
def require_equal(label, actual, expected):
    if actual != expected:
        raise AssertionError({
            "property": label,
            "actual": actual,
            "expected": expected,
        })


def replay(factory, initial, operations):
    structure = factory(initial[:])
    answers = []
    for kind, first, second in operations:
        if kind == 1:
            structure.assign(first, second)
        else:
            answers.append(structure.sum_range(first, second))
    return answers


def check_relations(factory, initial, operations):
    n = len(initial)
    checked = []

    # Neo ket qua vao gia tri da biet cua mang ban dau.
    structure = factory(initial[:])
    for position, value in enumerate(initial, 1):
        require_equal(
            "initial singleton",
            structure.sum_range(position, position),
            value,
        )
    checked.append("initial singletons")

    baseline = replay(factory, initial, operations)

    shifted_initial = [value + 3 for value in initial]
    shifted_operations = [
        (1, first, second + 3) if kind == 1
        else (2, first, second)
        for kind, first, second in operations
    ]
    query_lengths = [
        right - left + 1
        for kind, left, right in operations if kind == 2
    ]
    shifted_expected = [
        answer + 3 * length
        for answer, length in zip(baseline, query_lengths)
    ]
    require_equal(
        "translation",
        replay(factory, shifted_initial, shifted_operations),
        shifted_expected,
    )
    checked.append("translation")

    scaled_initial = [-2 * value for value in initial]
    scaled_operations = [
        (1, first, -2 * second) if kind == 1
        else (2, first, second)
        for kind, first, second in operations
    ]
    require_equal(
        "scaling",
        replay(factory, scaled_initial, scaled_operations),
        [-2 * answer for answer in baseline],
    )
    checked.append("scaling")

    reversed_operations = [
        (1, n + 1 - first, second) if kind == 1
        else (2, n + 1 - second, n + 1 - first)
        for kind, first, second in operations
    ]
    require_equal(
        "reversal",
        replay(factory, initial[::-1], reversed_operations),
        baseline,
    )
    checked.append("reversal")

    duplicated = []
    for operation in operations:
        duplicated.append(operation)
        if operation[0] == 1:
            duplicated.append(operation)
    require_equal(
        "assignment idempotence",
        replay(factory, initial, duplicated),
        baseline,
    )
    checked.append("assignment idempotence")

    for index in range(len(operations) - 1):
        left = operations[index]
        right = operations[index + 1]
        if left[0] == right[0] == 1 and left[1] != right[1]:
            swapped = operations[:]
            swapped[index], swapped[index + 1] = right, left
            require_equal(
                "commuting distinct assignments",
                replay(factory, initial, swapped),
                baseline,
            )
            checked.append("commuting distinct assignments")
            break

    return checked
```

Mẫu kiểm tra hoạt động qua hợp đồng, không cần biết cấu trúc là Fenwick hay cây đoạn. Mỗi lần `replay` tạo một đối tượng mới để các bài toán gốc và biến đổi không dùng nhầm trạng thái còn sót.

Nếu không có hai cập nhật liên tiếp ở vị trí khác nhau, quan hệ đổi chỗ không được kiểm tra trong ca đó. Danh sách `checked` thể hiện điều thực sự đã làm; không coi quan hệ không được kích hoạt là một lần đã qua.

Khi một lần kiểm tra thất bại, lớp chạy bên ngoài cần lưu cả dữ liệu gốc, dữ liệu biến đổi và phiên bản cấu trúc đang thử. Mã trên chỉ minh họa phần xác nhận quan hệ, không khẳng định đã chạy một ứng viên cụ thể.

## 9. Một phép kiểm tra cục bộ theo từng thao tác

Ngoài so các lần chạy, có thể kiểm tra ngay sau mỗi thao tác trong một ca nhỏ:

```text
Sau gán i := v:
    hỏi [i,i] phải bằng v

Khi hỏi [L,R]:
    hỏi lại phải cho cùng kết quả
    nếu L < R, chia tại M rồi kiểm tra tổng hai phần
```

Nếu có một mảng tham chiếu trực tiếp, có thể kiểm tra mọi đoạn trên kích thước rất nhỏ. Điều này tạo một điểm neo mạnh hơn cho các quan hệ.

Tuy nhiên, kiểm tra mọi đoạn sau mọi cập nhật có thể làm chi phí tăng mạnh. Chế độ kiểm tra phát triển và chế độ đo hiệu năng phải được phân biệt rõ. Không thêm một vòng kiểm tra `O(n²)` vào mỗi thao tác rồi dùng thời gian đó để đánh giá thuật toán nhanh.

Với C++, có thể biểu diễn một số giả thiết bằng `assert` tại điểm thích hợp. Không đặt tác dụng phụ bắt buộc trong biểu thức `assert`, vì nó có thể bị tắt trong một số cấu hình. Với Python, cũng không nên dựa vào các `assert` có thể bị bỏ qua trong chế độ tối ưu cho một bộ kiểm thử cần chạy chắc chắn; mẫu phía trên dùng kiểm tra và ném lỗi tường minh.

## 10. Quan hệ hữu ích cho đồ thị

Các ý tưởng tương tự áp dụng ngoài mảng, nhưng phải thay đúng mọi trường liên quan.

### 10.1. Đổi nhãn đỉnh bằng một song ánh

Nếu chỉ đổi tên đỉnh bằng một phép ánh xạ một-một, đồng thời đổi mọi cạnh, nguồn, đích và các ràng buộc theo đỉnh, các tính chất cấu trúc tương ứng phải giữ nguyên.

Ví dụ:

- Số thành phần liên thông không đổi.
- Khả năng đi từ nguồn tới đích tương ứng không đổi.
- Độ dài đường ngắn nhất theo số cạnh không đổi trong đồ thị tương ứng.

Nếu đầu ra là một đường đi cụ thể, cần ánh xạ hoặc kiểm tra tính hợp lệ của đường, không bắt hai chuỗi nhãn phải giống hệt.

### 10.2. Đổi thứ tự các cạnh đầu vào

Nếu thứ tự cạnh không thuộc ý nghĩa bài toán, các đại lượng như tính liên thông và khoảng cách ngắn nhất phải giữ nguyên. Nhưng thứ tự DFS hoặc một cây duyệt cụ thể có thể thay đổi.

Do đó, không dùng “danh sách đỉnh DFS phải giống nhau” làm thuộc tính nếu đề chỉ yêu cầu tìm thành phần hoặc một nghiệm bất kỳ.

### 10.3. Thêm một cạnh hợp lệ

Trong đồ thị vô hướng, thêm một cạnh làm số thành phần không tăng; nó giảm `1` nếu cạnh nối hai thành phần khác nhau, không đổi nếu hai đầu đã cùng thành phần.

Với đường ngắn nhất trong đồ thị không trọng số, thêm cạnh không làm mất các đường cũ, nên đáp án tối ưu không xấu đi theo quan hệ thích hợp. Cần xử lý rõ trạng thái không tới được, thay vì đem một số đánh dấu tùy ý vào phép so như chi phí thật.

Nếu đề cấm khuyên hoặc cạnh trùng, phép biến đổi phải giữ các điều kiện đó. Một ca mới ngoài miền không thể dùng để buộc thuật toán đáp ứng đặc tả cũ.

## 11. Thuộc tính quá yếu có thể để lọt một chương trình sai

Một hàm luôn trả `0` thỏa:

```text
Q(L,R) = Q(L,M) + Q(M + 1,R)
```

vì cả hai vế đều bằng `0`. Nó cũng thỏa nhiều quan hệ nhân và đảo nếu mọi lần chạy đều trả `0`.

Một hàm trả gấp đôi tổng thật cũng có thể thỏa tính cộng theo đoạn, quan hệ nhân và quan hệ đảo. Các đẳng thức đại số không tự neo kết quả vào đúng thang đo của bài.

Vì vậy, cần kết hợp:

- Ca có đáp án đã biết.
- Thuộc tính điểm neo, như đoạn một phần tử bằng giá trị hiện tại.
- Các quan hệ độc lập tấn công những lỗi khác nhau.
- Lời giải tham chiếu trên miền nhỏ nếu có.
- Chứng minh ý nghĩa trạng thái và tính đúng tổng quát.

Tăng số lần chạy một thuộc tính quá yếu không làm nó trở thành một đặc tả đầy đủ.

## 12. Những quan hệ tưởng đúng nhưng sai

### Sắp xếp mảng rồi giữ mọi truy vấn cũ

Sắp xếp giữ tổng toàn mảng, nhưng không giữ tổng từng đoạn theo vị trí. Với `[1,10,2]`, tổng `[1,2]` là `11`; sau sắp xếp thành `[1,2,10]`, tổng cùng chỉ số là `3`.

### Mọi truy vấn mở rộng đều có tổng không giảm

Sai khi cho số âm, như ví dụ `[5,-10]`. Tiền điều kiện không âm là điều thiết yếu nếu muốn dùng tính chất này.

### Đổi thứ tự hai cập nhật bất kỳ

Sai nếu cùng vị trí hoặc có truy vấn trung gian mà bạn vẫn so đầu ra theo vị trí cũ. Phải phát biểu đúng quan hệ giữa các thời điểm quan sát.

### Chỉ biến đổi mảng đầu trong bài động

Sai nếu các giá trị gán sau đó không được biến đổi đồng bộ. Quan hệ phải mô tả toàn bộ chuỗi trạng thái, không chỉ trạng thái đầu.

### Đòi nghiệm dựng giống hệt sau một phép biến đổi

Một thuật toán có thể chọn một nghiệm hợp lệ khác khi thứ tự ứng viên đổi. Nếu bài không yêu cầu duy nhất, hãy kiểm tra tính hợp lệ và mục tiêu tương ứng, thay vì áp sự giống nhau không cần thiết.

## 13. Giữ phép biến đổi trong miền hợp lệ và miền kiểu số

Trước khi chạy biến đổi, kiểm tra:

- Kích thước và chỉ số mới hợp lệ.
- Giá trị sau cộng hoặc nhân còn trong miền đề.
- Mọi điều kiện cấu trúc vẫn đúng.
- Kết quả mong đợi và phép tính tạo nó không tràn kiểu số.

Ví dụ, trong C++, nếu `c` và độ dài đều là `int`, phép nhân `c * length` có thể tràn trước khi cộng vào một biến `long long`. Dùng kiểu đủ rộng ngay ở biểu thức, dựa trên giới hạn đã chứng minh.

Nếu phép biến đổi không hợp lệ với ca hiện tại, không coi ca biến đổi là một phản ví dụ cho bài gốc. Có thể chọn hệ số nhỏ hơn, chọn dữ liệu nền khác hoặc ghi rằng quan hệ đó không được kích hoạt trong ca này.

Đừng âm thầm kẹp giá trị vượt cận về biên rồi vẫn dùng công thức tuyến tính ban đầu. Việc kẹp là một phép biến đổi khác và có thể không giữ quan hệ.

## 14. Quy trình khi một thuộc tính bị vi phạm

### Bước 1 — Lưu bằng chứng trước khi sửa

Giữ dữ liệu gốc, dữ liệu biến đổi, tên thuộc tính, tham số biến đổi, đầu ra tương ứng và phiên bản chương trình. Nếu dữ liệu có seed, lưu cả seed và tệp thực tế.

### Bước 2 — Kiểm tra tiền điều kiện của chính thuộc tính

Quan hệ có yêu cầu không âm, hai vị trí khác nhau, không có truy vấn xen giữa hoặc cùng một định dạng không? Bộ kiểm tra có biến đổi đủ mọi trường không?

Một lỗi ở phần dựng ca biến đổi có thể tạo báo động giả cho chương trình đúng.

### Bước 3 — Tìm thời điểm sai đầu tiên

Với hệ có trạng thái, ghi số thứ tự thao tác và truy vấn đầu tiên lệch. Đối chiếu mảng hoặc trạng thái trừu tượng trước điểm đó trên một ca nhỏ.

Nếu lời giải bị dừng, ghi trạng thái chạy và thông báo lỗi. Đừng chỉ so dãy kết quả thiếu rồi suy ra một đẳng thức số học sai.

### Bước 4 — Rút gọn theo cặp có quan hệ

Khi giảm dữ liệu gốc, tạo lại dữ liệu biến đổi bằng cùng quy tắc. Không rút gọn hai ca độc lập đến mức chúng không còn quan hệ đã phát biểu.

Ví dụ, giảm `n` phải tạo lại ánh xạ đảo `n + 1 - i`; bỏ một cập nhật cần bỏ hoặc biến đổi cập nhật tương ứng ở cả hai vết chạy.

### Bước 5 — Xác định và sửa nguyên nhân

Vi phạm gán lặp có thể gợi ý nhầm gán thành cộng. Vi phạm đảo có thể gợi ý lệch chỉ số ở một đầu. Vi phạm điểm neo sau gán có thể nằm ở cập nhật hoặc cách truy vấn một phần tử.

Đó là các giả thuyết để kiểm tra, không phải kết luận duy nhất từ tên thuộc tính.

### Bước 6 — Giữ kiểm thử hồi quy

Lưu ca gốc và ca rút gọn cùng điều kiện đã vi phạm. Sau khi sửa, chạy lại nhóm liên quan và đối chiếu bản cuối. Không xóa thuộc tính chỉ vì nó làm lộ lỗi chưa hiểu, trừ khi đã chứng minh thuộc tính đó sai hoặc không áp dụng.

## 15. Nhật ký kiểm tra nên ghi gì?

| Trường | Nội dung |
|---|---|
| Bài và đặc tả | Miền giá trị, quy ước chỉ số, mục tiêu |
| Thuộc tính | Phát biểu chính xác và tiền điều kiện |
| Dữ liệu nền | Tệp hoặc cấu trúc cụ thể, seed nếu có |
| Biến đổi | Hằng số, hệ số, ánh xạ hoặc thao tác được thay |
| Phiên bản | Mã ứng viên, bộ kiểm tra và môi trường |
| Kết quả | Thực nhận, quan hệ mong đợi, vị trí sai đầu |
| Bao phủ | Quan hệ nào đã thực sự được kích hoạt |
| Xử lý tiếp | Ca rút gọn, nguyên nhân đã xác định và bản sửa |

Nếu chỉ chạy các quan hệ mà không có đáp án tham chiếu, hãy ghi đúng mức bằng chứng: chương trình chưa vi phạm các điều kiện đã kiểm tra trên những ca đó. Không đổi câu này thành một chứng minh rằng chương trình đúng trên toàn miền.

## 16. Bài tập tự luyện

### Bài 1 — Bất biến có tiền điều kiện

Vì sao `prefix[i] ≥ prefix[i - 1]` không phải bất biến cho mọi dãy số nguyên? Hãy nêu một điều kiện đủ để tính chất đó đúng và một phản ví dụ khi bỏ điều kiện.

### Bài 2 — Chia đoạn

Với chỉ số một gốc, đóng hai đầu, hãy chia `[2,7]` tại `M = 4` thành hai đoạn để tổng hai đoạn bằng tổng đoạn gốc. Nếu dùng `[2,4]` và `[4,7]`, lỗi là gì?

### Bài 3 — Dịch giá trị trong bài động

Dãy đầu `[1,2]`, sau đó gán vị trí `1` thành `5` và hỏi `[1,2]`. Khi cộng `3` vào toàn bộ bài toán, giá trị gán phải đổi thành gì? Hai đáp án tương ứng là bao nhiêu?

### Bài 4 — Đảo chỉ số

Mảng dài `8`, phép gán ở vị trí `3`, truy vấn `[2,6]`. Sau khi đảo, vị trí gán và truy vấn tương ứng là gì?

### Bài 5 — Tính lũy đẳng và đổi chỗ

Phân biệt hai quan hệ: gán cùng một giá trị hai lần vào một vị trí; đổi chỗ hai phép gán ở hai vị trí khác nhau. Vì sao một truy vấn xen giữa có thể làm việc so toàn bộ vết đầu ra sau khi đổi chỗ không còn đúng?

### Bài 6 — Thuộc tính chưa đủ mạnh

Một hàm luôn trả `0` vượt qua kiểm tra chia đoạn và đảo mảng. Điều gì còn thiếu trong bộ kiểm tra? Đề xuất một điểm neo cụ thể.

### Bài 7 — Rút gọn ca biến hình

Bạn giảm độ dài mảng từ `10` xuống `6` nhưng giữ nguyên ánh xạ đảo `11 - i` của ca cũ. Vì sao kết quả kiểm thử có thể báo sai cho một chương trình đúng?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Hiệu hai tổng tiền tố là phần tử mới. Nếu phần tử đó âm, tiền tố giảm. Điều kiện mọi phần tử không âm là đủ; dãy `[3,-5]` cho tiền tố `[0,3,-2]` là phản ví dụ khi không có điều kiện đó.

**Bài 2.** Chia thành `[2,4]` và `[5,7]`. Dùng `[2,4]` và `[4,7]` đếm phần tử thứ `4` hai lần.

**Bài 3.** Giá trị gán phải thành `8`. Bài gốc có đáp án `7`; bài dịch có đáp án `13`, đúng bằng `7 + 3·2`. Giữ giá trị gán `5` sẽ phá quan hệ.

**Bài 4.** Vị trí `3` thành `8 + 1 - 3 = 6`. Đoạn `[2,6]` thành `[3,7]`.

**Bài 5.** Lũy đẳng so trạng thái sau một và hai lần gán giống nhau. Đổi chỗ dựa trên việc hai vị trí độc lập và so trạng thái sau cả hai cập nhật. Một truy vấn giữa chúng nhìn thấy một trạng thái trung gian khác, nên không được đòi kết quả trung gian giữ nguyên.

**Bài 6.** Các quan hệ đại số có thể được một hàm sai tầm thường thỏa. Cần neo vào dữ liệu biết trước, chẳng hạn với mảng `[5]`, truy vấn `[1,1]` phải bằng `5`; sau gán thành `-2`, nó phải bằng `-2`.

**Bài 7.** Ánh xạ đảo đúng cho độ dài mới là `7 - i`. Giữ `11 - i` có thể tạo chỉ số ngoài miền hoặc ánh xạ sai phần tử. Ca gốc và ca biến đổi không còn quan hệ đã định, nên báo động không phản ánh tính đúng của ứng viên.

## 18. Danh sách tự kiểm tra trước khi dùng một thuộc tính

1. Thuộc tính có được suy ra từ đặc tả và có thời điểm áp dụng rõ ràng không?
2. Các tiền điều kiện như không âm, hai vị trí khác nhau hoặc không có quan sát xen giữa đã đủ chưa?
3. Phép biến đổi có thay đủ mảng đầu, cập nhật, chỉ số và các trường liên quan không?
4. Dữ liệu mới và phép tính mong đợi có còn trong miền hợp lệ và miền kiểu số không?
5. Có đang yêu cầu biểu diễn nội bộ không đổi khi chỉ cần ý nghĩa trừu tượng không đổi không?
6. Có điểm neo hoặc đối chứng để tránh một hàm sai vẫn thỏa các quan hệ quá yếu không?
7. Quan hệ có thực sự được kích hoạt trong ca, hay đang bị bỏ qua do không đủ điều kiện?
8. Khi thất bại, cả hai dữ liệu và điểm sai đầu tiên có được giữ để tái tạo không?
9. Ca rút gọn có còn giữ đúng quan hệ giữa các đầu vào không?

Kiểm tra bất biến và quan hệ giúp biến hiểu biết về bài toán thành các phép thử có mục tiêu. Giá trị của chúng nằm ở phát biểu đúng, tiền điều kiện đầy đủ và khả năng nối một lần vi phạm trở lại trạng thái hoặc phép chuyển cụ thể cần sửa.