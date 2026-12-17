# Tìm phản ví dụ cho tiêu chí tham lam chưa được chứng minh

Một tiêu chí tham lam thường bắt đầu từ một trực giác hấp dẫn: chọn phần tử lớn nhất, hoạt động ngắn nhất, vật có tỉ lệ tốt nhất hoặc quyết định đang có vẻ rẻ nhất. Trước khi dành thời gian cài đặt đầy đủ, hãy chủ động tìm dữ liệu làm lựa chọn đó chặn một nghiệm tốt hơn.

Một phản ví dụ hợp lệ đủ để bác bỏ tính đúng tổng quát của tiêu chí trong phạm vi đã phát biểu. Ngược lại, không tìm thấy phản ví dụ sau nhiều lần thử chưa phải chứng minh. Tìm phản ví dụ là công cụ để làm rõ giả thiết và cấu trúc bài toán, sau đó lựa chọn giữa hoàn thiện chứng minh, sửa quy tắc hoặc đổi thuật toán.

Bài học trình bày cách làm bằng tay và bằng vét cạn trên miền nhỏ, đồng thời phân biệt một tiêu chí sai với một cài đặt sai của tiêu chí đúng.

## 1. Phản ví dụ cần chứa đủ ba phần

Một phản ví dụ cho lời giải tối ưu hóa nên có:

1. **Đầu vào hợp lệ** theo toàn bộ ràng buộc đang xét.
2. **Kết quả của đúng quy tắc tham lam**, bao gồm cách xử lý hòa và điều kiện dừng.
3. **Một nghiệm hợp lệ tốt hơn**, hoặc giá trị tối ưu đã được xác nhận bằng một cách độc lập.

Chỉ nêu một dữ liệu mà chương trình in khác một tệp đáp án chưa đủ nếu bài có nhiều nghiệm tối ưu. Cần so tính hợp lệ và giá trị mục tiêu của chính các nghiệm.

Ví dụ, nếu tham lam chọn một lịch có hai hoạt động, một lịch khác cũng có hai hoạt động không bác bỏ mục tiêu “tối đa số lượng”, dù các chỉ số khác nhau. Phải có lịch nhiều hơn hai hoặc chứng minh lịch tham lam không hợp lệ.

### Phát biểu điều đang bị bác bỏ

Có sự khác nhau giữa:

```text
Tiêu chí chọn cục bộ luôn có thể dẫn tới tối ưu.
Bản mã cụ thể hiện thực hóa tiêu chí và đúng với mọi đầu vào.
```

Một lỗi truy cập mảng hoặc quên reset có thể bác bỏ bản mã, nhưng chưa bác bỏ định lý tham lam nếu mã không thực hiện đúng định lý đó.

Ngược lại, khi đã mô phỏng đúng tiêu chí mà nó cho nghiệm kém hơn, sửa cách đọc hoặc đổi kiểu số không giải quyết được nguyên nhân thuật toán.

## 2. Viết tiêu chí đủ cụ thể trước khi thử

Câu “chọn hoạt động tốt nhất” chưa thể kiểm tra. Cần xác định:

- Tập ứng viên ở mỗi bước.
- Khóa so sánh chính.
- Quy tắc hòa.
- Điều kiện nhận hoặc bỏ ứng viên.
- Có được quay lại thay lựa chọn cũ không.
- Đầu ra cần chỉ giá trị hay một nghiệm theo quy tắc phụ.

Ví dụ một heuristic chọn đoạn:

```text
Sắp mọi đoạn theo thời lượng tăng dần.
Nếu bằng thời lượng, xét đầu trái tăng, rồi đầu phải tăng.
Duyệt theo thứ tự đó; nhận đoạn nếu không giao bất kỳ đoạn đã nhận nào.
Không bỏ lại đoạn đã nhận.
```

Đây là một quy tắc có thể mô phỏng. Nó khác với bản “sắp theo thời lượng rồi chỉ nhận nếu đầu trái sau cuối đoạn vừa chọn”, vì bản sau còn áp một hạn chế theo thứ tự thời gian không phù hợp với thứ tự duyệt theo thời lượng.

Muốn tìm lỗi trong **tiêu chí** ngắn nhất, nên để bước kiểm tra tương thích đúng, tránh tạo một phản ví dụ chỉ do hiện thực hóa thêm một hạn chế sai.

## 3. Chiến lược thủ công: một lựa chọn tốt cục bộ chặn nhiều lựa chọn

Hãy tìm một đối tượng được tiêu chí xếp ưu tiên nhưng nó xung đột với hai hoặc nhiều đối tượng cùng tồn tại trong nghiệm khác.

### 3.1. Bắt đầu sớm nhất trong bài chọn đoạn

Bài toán: chọn nhiều đoạn nửa mở không giao nhau nhất, mỗi đoạn có lợi ích `1`. Mỗi đoạn `[start,end)` có `start < end`; chạm biên được phép.

Dữ liệu:

```text
[0,100), [1,2), [2,3)
```

Tiêu chí bắt đầu sớm nhất nhận `[0,100)`, rồi không thể nhận hai đoạn còn lại. Nó có `1` hoạt động.

Lịch `[1,2)`, `[2,3)` hợp lệ và có `2`. Vì vậy “luôn chọn bắt đầu sớm nhất” không đúng cho mục tiêu số lượng trong miền này.

Không cần biết chính xác mọi lịch tối ưu để bác bỏ: một lịch hợp lệ tốt hơn đã đủ. Ở ca này còn dễ thấy không thể có ba vì đoạn dài giao hai đoạn ngắn, nên tối ưu bằng hai.

### 3.2. Thời lượng ngắn nhất

Dữ liệu:

```text
[0,3), [3,6), [2,4)
```

Đoạn `[2,4)` có thời lượng `2`, ngắn hơn hai đoạn thời lượng `3`, nên được chọn đầu tiên không phụ thuộc cách hòa. Nó giao cả hai đoạn còn lại, nên heuristic có `1` hoạt động.

Hai đoạn `[0,3)`, `[3,6)` tương thích và cho `2`. “Chiếm ít thời gian” chưa đồng nghĩa “để lại nhiều cơ hội nhất”, vì vị trí của đoạn ngắn có thể chặn cả hai phía.

Đây là một phản ví dụ tốt vì:

- Chỉ có ba đoạn.
- Lựa chọn sai có ưu tiên nghiêm ngặt, không bị che bởi quy tắc hòa.
- Hai nghiệm có thể kiểm tra trực tiếp bằng luật đầu mút.
- Nguyên nhân thất bại được giải thích bằng xung đột cụ thể.

## 4. Chiến lược thủ công: chia nhỏ làm lộ giới hạn tài nguyên

### 4.1. Lấy đồng tiền lớn nhất trước

Cho các mệnh giá `1`, `3`, `4`, được dùng không giới hạn. Cần tạo tổng `6` bằng ít đồng nhất.

Tham lam lấy đồng lớn nhất không vượt phần còn lại:

```text
4 + 1 + 1 → 3 đồng
```

Một cách tốt hơn:

```text
3 + 3 → 2 đồng
```

Không có đồng mệnh giá `6`, nên không thể chỉ dùng một đồng; tối ưu là hai. Điều này bác bỏ tiêu chí cho hệ mệnh giá tùy ý có các giá trị trên, không bác bỏ một kết quả riêng về một hệ mệnh giá đặc biệt đã có chứng minh khác.

Thử các tổng nhỏ tăng dần trên một hệ mệnh giá giúp tìm điểm đầu tiên tiêu chí thất bại. Nhưng phải đọc đúng đề: nếu mỗi đồng chỉ được dùng một lần hoặc cần số cách thay vì ít đồng nhất, oracle và tiêu chí phải đổi.

### 4.2. Tỉ lệ giá trị/trọng lượng trong ba lô 0/1

Có ba vật:

| Vật | Trọng lượng | Giá trị | Tỉ lệ |
|---|---:|---:|---:|
| A | 3 | 5 | `5/3` |
| B | 2 | 3 | `3/2` |
| C | 2 | 3 | `3/2` |

Sức chứa là `4`, mỗi vật tối đa một lần, không được lấy một phần vật.

Chọn tỉ lệ lớn nhất trước lấy A, giá trị `5`, còn sức chứa `1`, không lấy được B hoặc C.

Chọn B và C có trọng lượng `4`, giá trị `6`, tốt hơn. Lựa chọn A có tỉ lệ lớn hơn nghiêm ngặt, nên kết luận không phụ thuộc cách hòa giữa B và C.

Tỉ lệ có thể đúng trong một mô hình cho phép lấy phần lẻ của vật, nhưng bài 0/1 không có quyền đó. Phản ví dụ chỉ ra giả thiết nào đã bị thiếu trong việc áp dụng trực giác.

## 5. Thử phá chính bước trao đổi dự kiến

Một chứng minh tham lam thường muốn nói:

```text
Lấy một nghiệm tối ưu khác lựa chọn tham lam.
Thay một phần của nó bằng lựa chọn tham lam.
Giữ tính hợp lệ và không làm mục tiêu xấu đi.
```

Để tìm phản ví dụ, hỏi từng điểm:

- Thay vào có làm vượt sức chứa không?
- Có xung đột với nhiều phần còn lại không?
- Có làm mất tài nguyên cần cho bước sau không?
- Có giữ số lượng nhưng mất tổng lợi ích không?
- Có giữ mục tiêu chính nhưng phá quy tắc hòa bắt buộc không?

Trong bài chọn đoạn ngắn nhất, thay hai đoạn của nghiệm tốt bằng một đoạn ngắn phá số lượng. Trong bài tỉ lệ 0/1, lấy một vật tốt cục bộ làm sức chứa dư không thể sử dụng hiệu quả.

Ngược lại, quy tắc kết thúc sớm nhất cho bài tối đa số đoạn có một trao đổi hợp lệ: thay hoạt động đầu của nghiệm tối ưu bằng hoạt động kết thúc sớm nhất không làm những hoạt động sau bắt đầu quá sớm. Tìm phản ví dụ giúp bạn nhận ra điều kiện trao đổi cần có, sau đó vẫn phải viết chứng minh tổng quát nếu quyết định dùng quy tắc.

## 6. Dùng miền nhỏ có cấu trúc thay vì chỉ ngẫu nhiên

Một tiêu chí có thể thất bại ở các mẫu rất nhỏ. Duyệt có hệ thống giúp không bỏ qua những quan hệ biên:

- Hai đối tượng nhỏ kết hợp tốt hơn một đối tượng được ưu tiên.
- Một khoảng trống vừa đủ hoặc thiếu đúng một đơn vị.
- Hai đầu đoạn chạm nhau.
- Nhiều giá trị bằng nhau gây hòa.
- Một tài nguyên được giữ lại có lợi cho một đối tượng khó hơn phía sau.

Với đoạn thời gian, có thể chọn mọi đầu mút nguyên trong một miền nhỏ. Với ba lô, chọn ít vật, trọng lượng nhỏ, giá trị nhỏ rồi duyệt mọi sức chứa hợp lệ. Với tiền xu, chọn các hệ mệnh giá nhỏ và các tổng nhỏ.

Vét cạn miền nhỏ vẫn có giới hạn phạm vi. Nếu không thấy lỗi, chỉ biết tiêu chí chưa bị bác bỏ trong miền đã duyệt với đúng cách mô phỏng đó. Một lỗi cần số lớn, số âm hoặc nhiều đối tượng có thể chưa xuất hiện.

## 7. Bộ tìm phản ví dụ cho chọn đoạn

Mẫu Python dưới đây:

- Tạo mọi đoạn nửa mở có đầu mút nguyên trong `0..5`, thời lượng dương.
- Xét các bộ từ một tới bốn đoạn phân biệt trong tập đó.
- Dùng duyệt mọi tập con làm oracle số hoạt động tối đa.
- Mô phỏng tiêu chí thời lượng ngắn nhất, kiểm tra tương thích với mọi đoạn đã chọn.
- Dừng và trả ca bất đồng đầu tiên theo thứ tự duyệt.

```python
from itertools import combinations


def compatible(first, second):
    left1, right1 = first
    left2, right2 = second
    return right1 <= left2 or right2 <= left1


def valid_selection(intervals, indices):
    chosen = [intervals[index] for index in indices]
    chosen.sort()
    return all(
        chosen[index - 1][1] <= chosen[index][0]
        for index in range(1, len(chosen))
    )


def brute_maximum_schedule(intervals):
    best = []
    n = len(intervals)
    for mask in range(1 << n):
        indices = [index for index in range(n) if mask & (1 << index)]
        if len(indices) > len(best) and valid_selection(intervals, indices):
            best = indices
    return best


def shortest_first(intervals):
    order = sorted(
        range(len(intervals)),
        key=lambda index: (
            intervals[index][1] - intervals[index][0],
            intervals[index][0],
            intervals[index][1],
            index,
        ),
    )
    chosen = []
    for index in order:
        if all(compatible(intervals[index], intervals[old]) for old in chosen):
            chosen.append(index)
    return chosen


def find_counterexample():
    universe = [
        (left, right)
        for left in range(6)
        for right in range(left + 1, 6)
    ]

    for number_of_intervals in range(1, 5):
        for subset in combinations(universe, number_of_intervals):
            intervals = list(subset)
            expected = brute_maximum_schedule(intervals)
            actual = shortest_first(intervals)

            if not valid_selection(intervals, actual):
                return {
                    "kind": "invalid greedy result",
                    "intervals": intervals,
                    "actual": actual,
                }
            if len(actual) < len(expected):
                return {
                    "kind": "suboptimal greedy result",
                    "intervals": intervals,
                    "actual": actual,
                    "better": expected,
                }
    return None


if __name__ == "__main__":
    print(find_counterexample())
```

Đây là mã để tự chạy, không phải báo cáo một lần chạy đã hoàn tất. Kết quả thực tế của chương trình cần được lưu khi thực hiện thí nghiệm, không tự điền một dòng in giả vào nhật ký.

### Vì sao oracle đơn giản này đúng?

Mỗi tập đoạn ứng viên tương ứng đúng một mặt nạ. Validator kiểm tra theo thứ tự bắt đầu và xác nhận đoạn trước kết thúc không sau đoạn kế tiếp bắt đầu. Với các đoạn thời lượng dương, điều đó tương đương các đoạn được chọn đôi một không giao nhau.

Oracle xét mọi tập con và lấy số lượng lớn nhất trong các tập hợp lệ, nên trả tối ưu trong ca đang xét.

Bản heuristic có cấu trúc khác: chọn tuần tự theo độ dài. Không dùng cùng một lập luận tham lam chưa chứng minh trong cả hai bản để tạo sự đồng ý giả.

## 8. “Phản ví dụ nhỏ nhất” phải có thước đo

Bộ tìm trên duyệt số đoạn tăng dần, nên nếu nó trả một ca, đó là một ca có số đoạn nhỏ nhất **trong miền đã duyệt và với heuristic đã xác định**. Nó không tự chứng minh đầu mút là nhỏ nhất theo mọi cách hoặc không tồn tại một phản ví dụ ngoài miền với tính chất khác.

Các thước đo có thể chọn:

1. Số đối tượng.
2. Tổng độ lớn của các số.
3. Tọa độ lớn nhất.
4. Số loại giá trị phân biệt.
5. Độ dài vết quyết định cần tái tạo lỗi.

Không phải lúc nào cũng cần tối giản tuyệt đối. Một ca ba đoạn có lựa chọn sai nghiêm ngặt có thể dễ giải thích hơn một ca có tọa độ nhỏ hơn nhưng phụ thuộc một chuỗi hòa khó đọc.

Mục tiêu gỡ lỗi là một nhân chứng ngắn, hợp lệ và cho thấy đúng nguyên nhân, không phải cuộc tìm kiếm vô hạn để chứng minh nhỏ nhất theo mọi tiêu chí.

## 9. Xử lý hòa là một phần của thuật toán

Nếu tiêu chí chỉ ghi “chọn giá trị lớn nhất” nhưng có nhiều ứng viên bằng nhau, có hai cách hiểu:

- Chọn bất kỳ ứng viên hòa nào cũng phải đúng.
- Có một quy tắc hòa cụ thể làm lời giải đúng.

Một ca trong đó một lựa chọn hòa thất bại bác bỏ cách hiểu thứ nhất. Nó chưa bác bỏ mọi quy tắc hòa có thể thiết kế, nhưng đặt thêm nghĩa vụ cho phương án thứ hai: phải phát biểu và chứng minh quy tắc đó.

Khi tìm phản ví dụ, nên thử:

- Mọi ứng viên có giá trị tiêu chí khác nhau để lỗi không phụ thuộc hòa.
- Nhiều ứng viên hòa, thử các thứ tự đầu vào.
- Một mục tiêu phụ như nhỏ nhất từ điển nếu đề yêu cầu.

Đổi thứ tự đầu vào có thể đổi kết quả của heuristic dùng sắp ổn định hoặc chọn phần tử gặp đầu tiên. Nếu mục tiêu chỉ là giá trị tối ưu, mọi thứ tự hợp lệ vẫn phải cho giá trị tối ưu, dù nghiệm cụ thể có thể khác.

Đừng dùng việc một quy tắc hòa tình cờ qua ca lỗi làm bằng chứng đủ rằng tiêu chí đã được sửa. Cần tiếp tục chứng minh hoặc đối chiếu trong phạm vi rõ ràng.

## 10. Phân biệt lỗi mô hình, tiêu chí và cài đặt

| Loại lỗi | Ví dụ | Hướng sửa |
|---|---|---|
| Hiểu sai mục tiêu | Tối đa số hoạt động thay vì tổng lợi ích | Viết lại đặc tả và chọn mô hình phù hợp |
| Tiêu chí sai | Tỉ lệ lớn nhất cho ba lô 0/1 tùy ý | Tìm thuật toán hoặc cấu trúc khác, không chỉ sửa cú pháp |
| Chứng minh thiếu giả thiết | Dùng đổi chiều chu trình cho đồ thị có hướng | Bổ sung giả thiết đúng hoặc đổi lập luận |
| Cài đặt sai tiêu chí đúng | Sắp nhầm đầu trái thay vì kết thúc | Sửa mã cho khớp thuật toán đã chứng minh |
| Biên sai | Dùng `>` khi chạm thời điểm được phép | Sửa theo quy ước đầu mút |
| Số học sai | Tính tỉ lệ bằng chia nguyên | Dùng phép so chính xác theo miền |
| Trạng thái sai | Đáp án còn từ test trước | Sửa vòng đời và reset |

Nếu đang so hai tỉ lệ `value1/weight1` với trọng lượng dương, chia nguyên có thể làm chúng bằng nhau sai. So chéo có thể tránh chia, nhưng tích phải được chứng minh vừa kiểu. Nếu dùng số thực, còn có sai số và quy tắc comparator.

Một phản ví dụ do tính sai tỉ lệ không nói rằng tiêu chí tỉ lệ đúng hay sai về toán học. Nó nói bản mã chưa thực hiện đúng tiêu chí. Trong ví dụ ba lô trước, các tỉ lệ được xác định rõ và lựa chọn A vẫn kém tối ưu, nên nguyên nhân nằm ở chính tiêu chí cho mô hình 0/1.

## 11. Rút gọn một phản ví dụ đã tìm được

Giữ bản gốc trước khi thay đổi. Sau đó có thể:

- Bỏ từng đối tượng không cần thiết.
- Giảm sức chứa hoặc miền thời gian.
- Tịnh tiến mọi thời điểm để đầu nhỏ nhất về `0` nếu phép tịnh tiến giữ bài toán.
- Giảm các trọng lượng, giá trị nhưng giữ thứ tự ưu tiên cần thiết.
- Loại những nhánh hòa không liên quan hoặc cố ý làm ưu tiên sai trở thành nghiêm ngặt.

Sau mỗi bước, xác nhận lại:

```text
Đầu vào còn hợp lệ
Nghiệm tham lam được mô phỏng đúng
Có nghiệm hợp lệ tốt hơn
```

Không dùng một phép biến đổi ngoài miền rồi tiếp tục gọi đó là phản ví dụ của bài ban đầu. Chẳng hạn, nếu trọng lượng phải dương, giảm một vật về `0` để giữ lỗi có thể đổi đặc tả. Nếu các đoạn phải có thời lượng dương, không rút đầu phải về đúng đầu trái rồi dùng luật nửa mở cũ mà không xét lại.

### Nén tọa độ không luôn giữ một heuristic

Thay các đầu mút bằng hạng giữ thứ tự và nhiều quan hệ giao nhau, nhưng có thể đổi **thời lượng**. Một heuristic chọn đoạn ngắn nhất dựa trên hiệu hai đầu có thể chọn khác sau nén.

Vì vậy, không rút gọn bằng nén rồi mặc định lỗi vẫn giữ. Chạy lại heuristic và oracle sau phép biến đổi. Đây là ví dụ cho thấy một biến đổi giữ tập nghiệm chưa chắc giữ các quyết định của quy tắc đang bị kiểm tra.

## 12. Phản ví dụ của quy tắc khác với giới hạn tài nguyên

Một thuật toán trả nghiệm tối ưu trên ca nhỏ nhưng quá chậm ở ca lớn có vấn đề tài nguyên, không cần có phản ví dụ về giá trị mục tiêu để chứng minh không đáp ứng bài.

Ngược lại, một heuristic chạy rất nhanh nhưng có ca hợp lệ kém tối ưu không được cứu bằng việc đo hiệu năng tốt. Tính đúng là điều kiện trước khi dùng số đo để chọn bản nộp.

Khi làm thí nghiệm, phân loại:

- Nghiệm không hợp lệ.
- Nghiệm hợp lệ nhưng kém tối ưu.
- Chương trình dừng hoặc có ngoại lệ.
- Quá thời gian hoặc bộ nhớ.
- Thiếu hay sai định dạng đầu ra.

Không coi đầu ra thiếu sau khi bị dừng là một con số mặc định rồi so với oracle. Cũng không ghi Accepted hoặc một thời gian thực tế nếu mới mô phỏng bằng tay hoặc chuẩn bị bộ kiểm thử.

## 13. Từ phản ví dụ tới một hướng giải đúng

Sau khi tìm ca sai, có ba hướng chính.

### Hoàn thiện một quy tắc khác có chứng minh

Trong bài chọn tối đa số đoạn, chuyển sang kết thúc sớm nhất và viết phép trao đổi. Không chỉ chọn một tiêu chí khác vì nó qua đúng ca hiện tại.

### Nhận ra cần trạng thái bài toán con

Ba lô 0/1 có lựa chọn phụ thuộc sức chứa còn lại và tập vật được phép dùng. Một công thức quy hoạch động hoặc phương pháp khác theo giới hạn có thể giữ đủ thông tin mà một khóa tỉ lệ đã làm mất.

### Giới hạn lại phạm vi nếu đề có cấu trúc đặc biệt

Một tiêu chí sai cho dữ liệu tùy ý có thể đúng cho một miền đặc biệt. Nhưng miền đó phải là bảo đảm thật của đề và có chứng minh, không phải điều kiện bạn tự thêm để tránh phản ví dụ.

Ví dụ đồng xu lớn nhất không đúng cho mọi hệ mệnh giá. Nếu bài cho một hệ cụ thể, cần đánh giá đúng hệ đó; phản ví dụ dùng mệnh giá ngoài hệ không tự bác bỏ lời giải cho hệ đã cố định.

Phản ví dụ giúp chỉ ra thông tin hoặc giả thiết quan trọng. Nó chưa tự cung cấp thuật toán đúng cho toàn bài, nên quá trình vẫn cần tiếp tục tới lời giải có căn cứ.

## 14. Thiết kế chiến dịch đối chiếu tiêu chí

Một kế hoạch thực hành có thể gồm:

1. Chốt đặc tả, luật biên và quy tắc hòa.
2. Viết heuristic ngắn, tách khỏi bộ sinh.
3. Viết oracle đơn giản trên miền nhỏ, chứng minh nó xét đủ nghiệm.
4. Thêm các ca thủ công tấn công bước chọn đầu.
5. Duyệt miền nhỏ có hệ thống hoặc sinh ngẫu nhiên có seed.
6. Khi bất đồng, lưu dữ liệu, hai nghiệm và giá trị mục tiêu.
7. Kiểm tra oracle, validator và trạng thái kết thúc của ứng viên.
8. Rút gọn rồi diễn giải chính lựa chọn làm mất tối ưu.
9. Quyết định sửa quy tắc, chứng minh thêm hay đổi mô hình.
10. Giữ ca làm kiểm thử hồi quy cho bản mới.

Nếu dùng ngẫu nhiên, lưu chính đầu vào đã sinh cùng seed, tham số và phiên bản bộ sinh. Cùng seed nhưng mã hoặc thứ tự lấy số đổi có thể tạo ca khác.

Nếu đầu ra nhiều nghiệm, dùng validator để kiểm tra tính hợp lệ rồi so giá trị tối ưu. Hai chương trình cùng giá trị nhưng chọn đối tượng khác không phải một bất đồng cần “sửa” trừ khi có quy tắc phụ bị vi phạm.

## 15. Nhật ký phản ví dụ nên ghi điều gì?

| Mục | Nội dung |
|---|---|
| Bài toán | Mục tiêu, miền hợp lệ và luật tính nghiệm |
| Giả thuyết | Tiêu chí, hòa, điều kiện nhận và dừng |
| Dữ liệu | Ca cụ thể hoặc tệp đã lưu |
| Vết tham lam | Lựa chọn theo từng bước, tài nguyên còn lại |
| Kết quả | Giá trị cùng tính hợp lệ của nghiệm tham lam |
| Nhân chứng tốt hơn | Nghiệm hợp lệ và giá trị của nó |
| Oracle | Cách xác nhận tối ưu hoặc đủ để bác bỏ |
| Môi trường | Phiên bản mã, công cụ, lệnh nếu đã chạy |
| Kết luận | Sai tiêu chí, sai giả thiết hay sai cài đặt |
| Hành động tiếp | Quy tắc cần chứng minh, mô hình mới hoặc ca cần thử lại |

Một mô tả như “tham lam sai ở test 17” chưa truyền được nguyên nhân. Một mô tả như “vật tỉ lệ cao chiếm 3/4 sức chứa, chặn hai vật cùng nhau đạt giá trị 6 thay vì 5” nối dữ liệu trực tiếp với bước lựa chọn sai.

Giữ kết luận đúng phạm vi. Một ca bác bỏ tiêu chí trong miền chứa nó; một chiến dịch không có ca sai chỉ chưa bác bỏ trong phạm vi đã kiểm tra.

## 16. Bài tập tự luyện

### Bài 1 — Bắt đầu sớm

Với `[0,100)`, `[1,2)`, `[2,3)`, viết vết chọn bắt đầu sớm nhất và một lịch tốt hơn. Những phần nào cần ghi để ca này thành một phản ví dụ hoàn chỉnh?

### Bài 2 — Thời lượng ngắn

Với `[0,3)`, `[3,6)`, `[2,4)`, vì sao lỗi không phụ thuộc cách hòa? Điều gì sẽ thiếu nếu bạn chỉ nói “đoạn ngắn nhất có thể nằm giữa” mà không đưa nghiệm tốt hơn?

### Bài 3 — Đồng tiền lớn nhất

Mệnh giá `1`, `3`, `4`, tổng `6`, dùng không giới hạn. Cho kết quả tham lam, một cách tối ưu và lý do không thể dùng ít hơn cách đó.

### Bài 4 — Tỉ lệ trong ba lô

Dùng ba vật A `(3,5)`, B `(2,3)`, C `(2,3)`, sức chứa `4`. Hãy xác nhận lựa chọn đầu theo tỉ lệ, sức chứa dư và nghiệm tốt hơn. Quyền lấy một phần vật có thuộc đặc tả này không?

### Bài 5 — Hòa

Bạn có một ca mà một lựa chọn hòa thất bại, lựa chọn hòa khác đạt tối ưu. Ca đó bác bỏ mệnh đề nào? Nó đã chứng minh mọi cách xử lý hòa đều sai chưa?

### Bài 6 — Nén tọa độ khi rút gọn

Vì sao nén tọa độ các đầu đoạn theo hạng có thể giữ quan hệ giao nhau nhưng đổi quyết định “thời lượng ngắn nhất”? Sau khi nén cần kiểm tra lại điều gì?

### Bài 7 — Không tìm thấy lỗi

Bộ vét cạn không tìm được phản ví dụ với tối đa bốn đoạn, đầu mút trong `0..5`. Có thể kết luận tiêu chí đúng với `200000` đoạn và thời gian tùy ý không? Bước lý luận nào còn thiếu?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Tham lam lấy `[0,100)` và chỉ được một. Hai đoạn còn lại chạm biên nhưng không giao theo nửa mở, tạo lịch hai. Ghi miền, quy tắc, nghiệm tham lam cùng nghiệm hợp lệ tốt hơn.

**Bài 2.** Đoạn giữa dài `2`, hai đoạn còn lại dài `3`, nên ưu tiên sai là nghiêm ngặt. Chỉ có trực giác về vị trí chưa chứng minh giá trị mục tiêu kém; cần hai đoạn ngoài làm nhân chứng đạt số lượng lớn hơn.

**Bài 3.** Tham lam dùng `4+1+1`, ba đồng. `3+3` dùng hai, không có đồng `6` nên một đồng không đủ; tối ưu bằng hai.

**Bài 4.** A có tỉ lệ `5/3` lớn hơn `3/2`, được lấy trước, còn sức chứa `1`, tổng `5`. B+C đạt trọng lượng `4`, giá trị `6`. Không được lấy phần vật vì đây là 0/1.

**Bài 5.** Nó bác bỏ mệnh đề mọi lựa chọn hòa tùy ý đều an toàn. Chưa loại mọi quy tắc hòa, nhưng một phương án dựa vào hòa phải được phát biểu và chứng minh rõ.

**Bài 6.** Hạng giữ thứ tự đầu mút nhưng không giữ độ dài số học. Phải chạy lại heuristic, kiểm tra tính hợp lệ và xác nhận vẫn có nghiệm tốt hơn sau biến đổi.

**Bài 7.** Không. Kết quả chỉ bao phủ miền hữu hạn đã xét và đúng mô phỏng đó. Cần chứng minh lựa chọn tham lam an toàn rồi suy ra tối ưu trên toàn miền của đề, hoặc tiếp tục tìm cấu trúc ngoài miền nhỏ.

## 18. Danh sách tự kiểm tra trước khi tin một tiêu chí tham lam

1. Tiêu chí cùng quy tắc hòa có đủ cụ thể để mô phỏng không?
2. Ca dùng để bác bỏ có thuộc toàn bộ ràng buộc của đề không?
3. Đã kiểm tra nghiệm tham lam thực sự hợp lệ và đúng quy tắc chưa?
4. Có một nghiệm tốt hơn hợp lệ hoặc oracle độc lập xác nhận chênh lệch không?
5. Lỗi nằm ở mục tiêu, giả thiết, tiêu chí hay cài đặt?
6. Bước trao đổi dự kiến có giữ mọi tài nguyên và ràng buộc tương lai không?
7. Ca đã được rút gọn mà vẫn giữ đúng hiện tượng cùng luật biên chưa?
8. Bộ so sánh có cho phép các nghiệm tối ưu khác nhau khi đề không yêu cầu duy nhất không?
9. Kết quả kiểm thử có được báo đúng phạm vi, không thay cho chứng minh không?
10. Sau khi bác bỏ, đã tiếp tục tới quy tắc có chứng minh hoặc một mô hình giải phù hợp hơn chưa?

Tìm phản ví dụ là cách kiểm tra một trực giác trước khi đặt niềm tin vào nó. Một ca nhỏ làm rõ quyết định nào chặn nghiệm tốt hơn sẽ có giá trị hơn nhiều lần thử tùy ý, vì nó chỉ ra chính giả thiết hoặc thông tin mà lời giải cần bổ sung.