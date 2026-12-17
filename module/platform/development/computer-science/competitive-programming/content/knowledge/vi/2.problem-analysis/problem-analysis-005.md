# Nhận diện đại lượng cần tính, đối tượng cần chọn và điều kiện tối ưu

Trước khi hỏi “dùng thuật toán nào?”, hãy trả lời ba câu hỏi: **ta đang chọn hoặc xây dựng thứ gì**, **thứ đó phải thỏa những điều kiện nào**, và **ta đánh giá nó bằng đại lượng nào**. Nếu nhầm một trong ba phần, chương trình có thể giải chính xác một bài toán khác với đề.

Trong lập trình thi đấu, các từ như “lớn nhất”, “nhỏ nhất”, “đúng k”, “ít nhất k”, “liên tiếp” hay “bất kỳ” đều mang ý nghĩa cụ thể. Bài học này hướng dẫn chuyển chúng thành một mô hình đủ rõ để chọn thuật toán, cài đặt, tự tạo phản ví dụ và đọc kết quả chấm.

## 1. Tách bốn thành phần của yêu cầu

Một bài toán lựa chọn thường có thể mô tả bằng bốn thành phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đối tượng cần chọn hoặc xây dựng | Một phần tử, một đoạn, một tập con, một đường đi, một cách chia nhóm hay một cấu hình? |
| Điều kiện hợp lệ | Đối tượng được phép có những tính chất nào? |
| Đại lượng đánh giá | Tổng, số lượng, độ dài, chi phí, giá trị lớn nhất của một nhóm hay một đại lượng khác? |
| Kết quả phải xuất | Giá trị tối ưu, số cách, câu trả lời có/không hay chính đối tượng đã chọn? |

Ví dụ, “tìm độ dài đường đi ngắn nhất” và “in một đường đi ngắn nhất” có cùng tiêu chí tối ưu nhưng yêu cầu đầu ra khác nhau. Chỉ lưu khoảng cách có thể đủ cho yêu cầu thứ nhất; yêu cầu thứ hai còn cần khả năng khôi phục đường đi.

Tương tự, một bài yêu cầu đếm số tập con hợp lệ không được giải bằng cách tìm ra một tập hợp lệ rồi dừng. Đều có từ “tập con”, nhưng đại lượng cần tính khác nhau.

## 2. Đối tượng được chọn quyết định không gian tìm kiếm

Đọc rõ đối tượng trước khi áp dụng một kỹ thuật quen thuộc.

| Đối tượng | Ý nghĩa điển hình | Điều dễ nhầm |
|---|---|---|
| Phần tử | Một vị trí hoặc một giá trị trong dữ liệu | Hai vị trí có cùng giá trị có thể vẫn là hai lựa chọn khác nhau |
| Đoạn liên tiếp | Các vị trí từ `l` đến `r`, không bỏ phần tử ở giữa | Không được tùy ý lấy những phần tử có lợi rồi bỏ phần tử bất lợi nằm giữa |
| Dãy con giữ thứ tự | Chọn một số vị trí tăng dần, có thể bỏ qua vị trí | Không nhất thiết liên tiếp; không được tự đảo thứ tự |
| Tập con | Chọn một số đối tượng, thường không quan tâm thứ tự liệt kê | `{1, 3}` và `{3, 1}` thường biểu diễn cùng một tập |
| Hoán vị hoặc thứ tự thực hiện | Sắp các đối tượng theo một thứ tự | Đổi thứ tự có thể làm chi phí hoặc tính hợp lệ thay đổi |
| Cách phân chia | Gán các đối tượng vào nhóm theo điều kiện | Cần biết nhóm có nhãn hay không, có được rỗng hay không |
| Đường đi | Một chuỗi đỉnh hoặc cạnh liên tiếp trong đồ thị | Cần đọc quy định về lặp đỉnh, lặp cạnh và hướng đi |

Tên gọi có thể được dùng khác nhau giữa các đề hoặc bản dịch. Hãy lấy định nghĩa và điều kiện cụ thể trong đề làm căn cứ.

### Một ví dụ phân biệt

Với dãy `[5, -100, 6]`:

- Tổng lớn nhất của một **đoạn liên tiếp không rỗng** là `6`.
- Tổng lớn nhất khi chọn một **tập vị trí bất kỳ** là `11`, lấy phần tử đầu và cuối.
- Tổng của đoạn từ vị trí 1 đến 3 là `−89`, vì không được bỏ phần tử ở giữa.

Một chương trình cộng tất cả số dương sẽ đúng cho yêu cầu chọn tập tùy ý trong ví dụ này, nhưng sai nếu đề yêu cầu đoạn liên tiếp.

## 3. Ví dụ xuyên suốt: chọn đúng k công việc

### 3.1. Đề bài học tập

Có `n` công việc. Công việc `i` có thời gian bắt đầu `s[i]`, thời gian kết thúc `e[i]` và thu nhập `w[i]`.

Chọn **đúng `k` công việc**, sao cho không có hai công việc được chọn chồng thời gian. Hãy in tổng thu nhập lớn nhất. Nếu không có cách chọn hợp lệ, in `IMPOSSIBLE`.

Quy ước thời gian:

- Công việc chiếm khoảng nửa kín `[s[i], e[i])`.
- Một công việc kết thúc đúng lúc công việc khác bắt đầu thì chúng không chồng nhau.

Ràng buộc:

```text
1 ≤ n ≤ 200
1 ≤ k ≤ n
0 ≤ s[i] < e[i] ≤ 10⁹
−10⁹ ≤ w[i] ≤ 10⁹
```

Đầu vào: dòng đầu chứa `n k`; mỗi dòng trong `n` dòng tiếp theo chứa `s[i] e[i] w[i]`. Các công việc được đánh số từ 1 theo thứ tự xuất hiện. Đầu ra chỉ yêu cầu giá trị tối ưu hoặc `IMPOSSIBLE`, không yêu cầu in các chỉ số.

Ví dụ:

```text
Đầu vào
4 2
1 3 6
3 5 5
1 5 12
5 6 -2

Đầu ra
11
```

Dữ liệu có thể trình bày như sau:

| Công việc | Khoảng thời gian | Thu nhập |
|---:|---|---:|
| 1 | `[1, 3)` | 6 |
| 2 | `[3, 5)` | 5 |
| 3 | `[1, 5)` | 12 |
| 4 | `[5, 6)` | −2 |

### 3.2. Đối tượng được chọn

Ta chọn một tập chỉ số `S` trong `{1, 2, ..., n}`. Mỗi công việc có thể được chọn hoặc không, không được chọn một công việc nhiều lần.

Đối tượng không phải một đoạn các dòng đầu vào. Nếu công việc số 1 và số 4 tương thích, có thể chọn chúng dù số 2 và số 3 nằm giữa trong tệp dữ liệu.

Thứ tự dữ liệu đầu vào cũng chưa được bảo đảm là thứ tự thời gian. Một thuật toán cần dữ liệu đã sắp xếp phải chủ động tạo ra thứ tự đó, thay vì suy ra từ ví dụ.

### 3.3. Điều kiện hợp lệ

Tập `S` phải đồng thời thỏa:

```text
|S| = k
Mọi cặp công việc khác nhau trong S không chồng thời gian
```

Hai công việc `i, j` tương thích nếu:

```text
e[i] ≤ s[j] hoặc e[j] ≤ s[i]
```

Dấu `≤` quan trọng: công việc 1 kết thúc lúc 3 và công việc 2 bắt đầu lúc 3, nên chúng có thể cùng được chọn.

Từ “mọi cặp” cũng quan trọng. Trong tập `{1, 2, 3}`, có một cặp tương thích là `{1, 2}`, nhưng cả tập vẫn không hợp lệ vì công việc 3 chồng lên công việc 1 và công việc 2.

### 3.4. Đại lượng cần tối đa hóa

Với một tập hợp lệ `S`, tổng thu nhập là:

```text
F(S) = tổng w[i] với i thuộc S
```

Mục tiêu là tìm giá trị lớn nhất của `F(S)` trên tất cả tập hợp lệ. Cần tối đa hóa **tổng thu nhập**, không phải số công việc và cũng không phải thu nhập của một công việc riêng lẻ.

Thu nhập âm vẫn được phép. Vì đề yêu cầu đúng `k` công việc, không được tự bỏ bớt một công việc chỉ vì nó có thu nhập âm.

### 3.5. Đối chiếu các lựa chọn trong ví dụ

| Tập chọn | Đúng 2 công việc? | Không chồng nhau? | Tổng thu nhập | Kết luận |
|---|---|---|---:|---|
| `{1, 2}` | Có | Có | 11 | Hợp lệ |
| `{1, 4}` | Có | Có | 4 | Hợp lệ |
| `{2, 4}` | Có | Có | 3 | Hợp lệ |
| `{3, 4}` | Có | Có | 10 | Hợp lệ |
| `{1, 3}` | Có | Không | 18 | Không hợp lệ |
| `{2, 3}` | Có | Không | 17 | Không hợp lệ |
| `{3}` | Không | Có | 12 | Không hợp lệ vì thiếu công việc |

Bốn tập hợp lệ có tổng lần lượt `11, 4, 3, 10`; giá trị tối ưu là `11`.

Một tổng lớn nhưng vi phạm điều kiện không phải là đáp án tốt hơn. Trước hết phải xét tính hợp lệ, sau đó mới so sánh chất lượng.

## 4. Viết mô hình ngắn gọn trước khi chọn thuật toán

Dùng `C` để chỉ tập tất cả lựa chọn có thể tạo ra, và `F` để chỉ các lựa chọn hợp lệ. Khi đó:

```text
F là một tập con của C
Đáp án tối đa hóa = max f(x), với x thuộc F
```

Trong bài công việc:

- `C`: tất cả tập con của các công việc.
- `F`: những tập có đúng `k` phần tử và không có hai công việc chồng nhau.
- `f(S)`: tổng thu nhập của các công việc trong `S`.

Nếu `F` rỗng thì không tồn tại nghiệm hợp lệ; phải làm theo quy ước `IMPOSSIBLE`. Không được coi giá trị tối ưu là 0 nếu không có căn cứ từ đề.

### Cách biểu diễn bằng biến lựa chọn

Có thể đặt `x[i] = 1` khi chọn công việc `i`, và `x[i] = 0` khi không chọn. Khi đó:

```text
x[i] thuộc {0, 1}
Tổng x[i] = k
Với mỗi cặp chồng nhau i, j: x[i] + x[j] ≤ 1
Tối đa hóa tổng w[i] × x[i]
```

Cách viết này giúp thấy rõ biến quyết định, ràng buộc và mục tiêu. Nó chưa chỉ ra một thuật toán đủ nhanh cho `n = 200`; mô hình hóa và thiết kế thuật toán là hai bước cần được thực hiện tiếp nối nhau.

Không nhất thiết phải dùng ký hiệu toán học trong mọi bài. Một mô tả bằng lời chính xác cũng tốt, miễn bạn chỉ rõ đối tượng, điều kiện và tiêu chí so sánh.

## 5. “Đúng”, “không quá” và “ít nhất” tạo ra những bài khác nhau

Ba điều kiện sau không thể thay thế nhau:

| Cụm từ | Điều kiện số lượng |
|---|---|
| Đúng `k` đối tượng | `|S| = k` |
| Không quá `k` đối tượng | `|S| ≤ k` |
| Ít nhất `k` đối tượng | `|S| ≥ k` |

Với dữ liệu công việc ở trên và `k = 2`:

- Chọn **đúng 2** công việc có tổng lớn nhất là `11`, từ `{1, 2}`.
- Chọn **không quá 2** công việc có thể lấy riêng `{3}` để đạt `12`.
- Nếu mục tiêu đổi thành **chọn được nhiều công việc nhất**, ta có thể chọn `{1, 2, 4}` gồm 3 công việc, dù tổng thu nhập chỉ là `9`.

Hai yêu cầu đầu chỉ khác một cụm từ nhưng đáp án đã khác nhau.

### Khi tất cả giá trị đều âm

Giả sử có hai công việc tương thích, thu nhập `−5` và `−2`, với `k = 1`:

- Chọn đúng 1: đáp án là `−2`.
- Chọn không quá 1 và được phép chọn tập rỗng: đáp án là `0`.
- Chọn không quá 1 nhưng phải chọn ít nhất một công việc: đáp án lại là `−2`.

Vì vậy, phải đọc rõ tập rỗng có được phép không. Không nên khởi tạo đáp án bằng 0 theo thói quen.

## 6. Đại lượng cần tính có thể khác với đối tượng tối ưu

Một đề có thể hỏi những kết quả khác nhau trên cùng tập nghiệm hợp lệ:

| Yêu cầu | Kết quả cần xuất |
|---|---|
| Có tồn tại cách chọn đúng `k` công việc không? | Có hoặc không |
| Có bao nhiêu cách chọn hợp lệ? | Số lượng tập hợp lệ, theo quy định về phân biệt và lấy phần dư nếu có |
| Tổng thu nhập lớn nhất là bao nhiêu? | Một giá trị tối ưu |
| In một cách chọn đạt tổng lớn nhất | Các chỉ số hoặc cấu hình đạt tối ưu |
| Có bao nhiêu cách đạt tổng lớn nhất? | Số nghiệm tối ưu, khác với số nghiệm hợp lệ |

Trong ví dụ, có 4 tập hợp lệ gồm đúng 2 công việc, nhưng chỉ 1 tập đạt thu nhập lớn nhất là `{1, 2}`. Đếm tất cả tập hợp lệ và đếm tập tối ưu cho hai kết quả khác nhau.

Nếu yêu cầu in một nghiệm, cần đọc cách xử lý khi có nhiều nghiệm tối ưu:

- Có được in bất kỳ nghiệm nào không?
- Có ưu tiên ít đối tượng hơn, chi phí phụ nhỏ hơn hay thứ tự từ điển nhỏ hơn không?
- Cần in theo thứ tự thời gian, thứ tự chỉ số hay bất kỳ thứ tự nào?

Nếu đề chỉ yêu cầu giá trị tối ưu, không tự thêm các chỉ số vào đầu ra.

## 7. Đọc đúng cấu trúc của hàm mục tiêu

Không phải mục tiêu nào cũng là tổng của những giá trị được chọn.

### 7.1. Tối thiểu hóa giá trị lớn nhất

Giả sử phân công các công việc có thời lượng `3, 4, 5` cho hai máy giống nhau. Mỗi công việc phải được giao nguyên vẹn cho đúng một máy, hai máy chạy song song, và mục tiêu là giảm thời điểm tất cả công việc hoàn thành.

Nếu tải hai máy là `L1, L2`, đại lượng cần tối thiểu hóa là:

```text
max(L1, L2)
```

Không phải `L1 + L2`, vì tổng thời lượng luôn bằng `12` dù chia thế nào.

| Phân công | Tải máy 1 | Tải máy 2 | Thời điểm hoàn thành |
|---|---:|---:|---:|
| `{3, 4}` và `{5}` | 7 | 5 | 7 |
| `{3, 5}` và `{4}` | 8 | 4 | 8 |
| `{4, 5}` và `{3}` | 9 | 3 | 9 |

Với dữ liệu này, giá trị nhỏ nhất là `7`. Chỉ tối thiểu hóa tổng tải không giúp phân biệt các cách chia.

### 7.2. Tối đa hóa tỷ lệ

Giả sử chỉ được chọn một phương án:

| Phương án | Lợi ích | Chi phí | Lợi ích/chi phí |
|---|---:|---:|---:|
| A | 10 | 2 | 5 |
| B | 15 | 5 | 3 |

Tối đa hóa lợi ích chọn B; tối đa hóa tỷ lệ lợi ích trên chi phí chọn A. Cần xác định đề hỏi tổng, hiệu, tỷ lệ hay đại lượng khác, đồng thời đọc điều kiện để mẫu số hợp lệ.

Với tập nhiều đối tượng, tỷ lệ của các tổng cũng không đồng nghĩa tổng các tỷ lệ. Không được đổi công thức mục tiêu chỉ để thuận tiện cài đặt.

### 7.3. Tối ưu nhiều tiêu chí theo thứ tự

Đề có thể yêu cầu: trước hết tối đa hóa số công việc, trong những cách đạt số lượng đó thì tối đa hóa thu nhập. Khi đó, hai tiêu chí được so sánh theo thứ tự ưu tiên.

Không thể tự thay bằng “số công việc cộng thu nhập” hoặc một tổng có trọng số tùy ý. Một điểm thu nhập rất lớn không được bù cho việc chọn ít công việc hơn nếu số lượng là ưu tiên thứ nhất.

Khi đọc các cụm “nếu có nhiều đáp án” hoặc “trong trường hợp bằng nhau”, hãy ghi chúng vào quy tắc so sánh hai nghiệm.

## 8. Phân biệt điều kiện cứng và mục tiêu

Trong bài công việc:

- “Không chồng thời gian” là điều kiện cứng: vi phạm thì nghiệm không hợp lệ.
- “Đúng `k` công việc” cũng là điều kiện cứng.
- “Tổng thu nhập lớn nhất” là tiêu chí so sánh giữa các nghiệm đã hợp lệ.

Một cách chọn có thu nhập cao không được phép vi phạm điều kiện cứng để đổi lấy lợi ích. Nếu đề cho phép vi phạm kèm mức phạt, mức phạt ấy phải xuất hiện rõ trong mô hình; không tự thêm vào.

Ngược lại, không được nâng một ưu tiên thành điều kiện cứng. Nếu đề chỉ yêu cầu ít chi phí nhất, việc buộc mọi công việc phải có thu nhập dương có thể loại bỏ những nghiệm mà đề vẫn cho phép.

Đây cũng là cơ sở thiết kế bộ kiểm tra kết quả: xác minh tính hợp lệ trước, rồi tính hàm mục tiêu từ dữ liệu gốc.

## 9. Kiểm tra mô hình bằng những ví dụ phân biệt

Trước khi triển khai, hãy cố tìm một đầu vào mà hai cách hiểu dẫn tới hai đáp án khác nhau.

### Phân biệt đúng k và không quá k

Dùng dữ liệu có giá trị âm hoặc có một đối tượng riêng lẻ rất tốt. Ví dụ công việc đã cho phân biệt được hai yêu cầu bằng đáp án `11` và `12`.

### Phân biệt tổng thu nhập và số lượng

Dùng một công việc dài có thu nhập cao so với nhiều công việc ngắn có tổng thu nhập thấp hơn. Trong ví dụ, `{3}` có thu nhập `12`, trong khi `{1, 2, 4}` có 3 công việc nhưng tổng chỉ `9`.

### Phân biệt tiếp xúc và chồng lấn

Dùng `[1, 3)` và `[3, 5)`. Theo quy ước nửa kín, chúng tương thích. Nếu viết điều kiện kết thúc phải nhỏ hơn nghiêm ngặt thời gian bắt đầu, bạn sẽ loại sai cặp này.

### Phân biệt không có nghiệm và nghiệm giá trị âm

- Hai công việc `[1, 3)`, `[2, 4)`, yêu cầu chọn đúng 2: không có nghiệm, phải in `IMPOSSIBLE`.
- Hai công việc tương thích có thu nhập `−5`, `−2`, yêu cầu chọn đúng 1: có nghiệm, đáp án `−2`.

Giá trị âm không có nghĩa là không tồn tại lời giải. Vì vậy, cần biểu diễn trạng thái không khả thi riêng, hoặc dùng một quy ước an toàn và chứng minh nó không trùng miền kết quả hợp lệ.

### Phân biệt giá trị và danh tính đối tượng

Hai công việc có cùng thời gian và thu nhập có thể vẫn là hai công việc khác nhau theo chỉ số. Khi đếm số cách, việc gộp chúng có thể làm sai kết quả. Cần đọc định nghĩa “hai cách khác nhau” trong đề.

## 10. Từ mô hình sang hướng giải và kiểm thử

Sau khi xác định đúng bài toán, mới xem ràng buộc để lựa chọn cách giải.

Với ví dụ chỉ có 4 công việc, có thể liệt kê 16 tập con để đối chiếu mô hình. Nhưng với `n = 200`, liệt kê mọi tập con có `2²⁰⁰` khả năng và không phải một hướng giải khả thi. Việc có một mô hình đúng không tự làm cách duyệt toàn bộ trở nên đủ nhanh.

Một cách tiếp cận tiếp theo là quan sát thứ tự thời gian, quan hệ tương thích và trạng thái cần lưu để tối ưu theo số công việc đã chọn. Khi phát triển thuật toán, cần chứng minh nó vẫn xét đủ các lựa chọn hợp lệ và đánh giá đúng tổng thu nhập.

Trong giai đoạn kiểm thử, lời giải liệt kê tập con trên dữ liệu rất nhỏ có thể dùng làm phương án đối chiếu cho lời giải nhanh. Bộ đối chiếu nên kiểm tra đúng các điều kiện đã mô hình hóa; nếu hai chương trình cùng hiểu sai “đúng k” thành “không quá k”, việc chúng khớp nhau không phát hiện được sai đề.

Khi nhận sai đáp án từ hệ thống chấm, hãy kiểm tra lại mô hình trước khi chỉ sửa chỉ số: bạn đang tối ưu đại lượng nào, có vô tình cho phép tập rỗng, bỏ điều kiện số lượng hoặc xử lý sai thời điểm tiếp xúc không?

## 11. Tự kiểm tra

Hãy trả lời trước khi xem phần gợi ý.

1. Với dãy `[4, -10, 5]`, tổng lớn nhất của đoạn liên tiếp không rỗng là bao nhiêu? Nếu được chọn tập vị trí bất kỳ thì sao?
2. Trong ví dụ công việc, tại sao tập `{1, 3}` không phải đáp án dù có thu nhập `18`?
3. Vì sao `{3}` không hợp lệ khi `k = 2`, dù nó có thu nhập cao hơn `{1, 2}`?
4. Nếu đề hỏi số cách chọn đúng 2 công việc hợp lệ trong ví dụ, phải in `4` hay `11`? Nếu hỏi số cách đạt tối ưu thì sao?
5. Với hai máy, tại sao tối thiểu hóa tổng thời lượng được giao không đồng nghĩa tối thiểu hóa thời điểm hoàn thành?
6. Khi hai nghiệm bằng nhau ở tiêu chí chính, bạn có được tự chọn tiêu chí phụ không?

### Gợi ý đối chiếu

1. Đoạn tốt nhất là `[5]`, tổng `5`. Chọn tập vị trí tùy ý có thể lấy `4` và `5`, tổng `9`.
2. Công việc 1 và 3 chồng thời gian. Giá trị mục tiêu chỉ được so sánh sau khi nghiệm đã thỏa điều kiện hợp lệ.
3. Đề yêu cầu đúng 2 công việc, còn tập đó chỉ có 1. Không thể dùng thu nhập cao để bỏ qua ràng buộc số lượng.
4. Có 4 tập hợp lệ gồm đúng 2 công việc, nên số cách là `4`. Có 1 tập tối ưu là `{1, 2}`; `11` là giá trị tối ưu, không phải số cách.
5. Mọi công việc đều phải được giao đúng một lần nên tổng thời lượng là hằng số. Thời điểm hoàn thành phụ thuộc tải lớn nhất trên một máy.
6. Phải làm theo đề. Nếu cho phép bất kỳ nghiệm tối ưu nào thì có thể chọn một nghiệm; nếu quy định tiêu chí phụ thì phải tuân thủ tiêu chí đó.

## 12. Bản mô hình trước khi viết mã

Với một đề mới, hãy điền:

```text
Dữ liệu đầu vào đại diện cho:
Đối tượng tôi cần chọn hoặc xây dựng:
Hai lựa chọn được coi là khác nhau khi:
Các điều kiện bắt buộc để một lựa chọn hợp lệ:
Có cho phép lựa chọn rỗng không:
Đại lượng được tính cho một lựa chọn:
Cần tối đa hóa, tối thiểu hóa, đếm hay kiểm tra tồn tại:
Quy tắc xử lý khi bằng nhau:
Kết quả chính xác phải in:
Quy ước khi không có nghiệm:
Một ví dụ phân biệt cách hiểu đúng với một cách hiểu sai:
```

Khi các dòng này đã rõ, việc chọn thuật toán và tạo ca kiểm thử sẽ có một mục tiêu cụ thể để bám theo. Nếu còn mâu thuẫn, hãy đọc lại định nghĩa, phần đầu ra và ràng buộc trước khi cài đặt.