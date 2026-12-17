# Phân tích Accepted, Wrong Answer và Presentation Error khi được sử dụng

Sau khi nộp một lời giải, hệ thống chấm đưa ra một trạng thái mô tả kết quả đánh giá. Ba tên thường được nhắc tới là `Accepted`, `Wrong Answer` và `Presentation Error`. Muốn dùng phản hồi để sửa bài, bạn cần hiểu hệ thống đang kiểm tra điều gì và tránh suy một tên trạng thái thành một nguyên nhân duy nhất trong mã.

`Accepted` cho biết lần nộp đã thỏa tiêu chí chấm đang áp dụng. `Wrong Answer` cho biết kết quả không được bộ kiểm tra chấp nhận. `Presentation Error`, nếu hệ thống có dùng, thường tách một loại vấn đề trình bày đầu ra theo quy tắc riêng. Không phải hệ thống nào cũng có trạng thái thứ ba, và một lỗi định dạng ở nơi này có thể chỉ được báo là `Wrong Answer` ở nơi khác.

Bài học này hướng dẫn đọc ba phản hồi, phân biệt giá trị đáp án với cách biểu diễn và xây dựng một quy trình tìm nguyên nhân có căn cứ. Các cấu hình bộ chấm trong ví dụ là giả định minh họa, không đại diện cho cấu hình hiện hành của một nền tảng cụ thể.

## 1. Trạng thái chấm là kết quả của một chuỗi đánh giá

Với một bài vào/ra thông thường, quá trình có thể gồm:

```text
Nhận bài nộp
    → biên dịch hoặc chuẩn bị môi trường
    → chạy trên dữ liệu kiểm thử
    → kiểm tra giới hạn và trạng thái thực thi
    → đưa đầu ra cho bộ kiểm tra
    → tổng hợp kết quả theo thể lệ
```

Chi tiết có thể khác giữa hệ thống và loại bài. Có nơi dừng sau lỗi đầu tiên, có nơi báo theo nhóm, có nơi chỉ công bố một kết quả tổng hợp. Vì vậy, trạng thái bạn nhìn thấy không nhất thiết mô tả mọi lỗi mà chương trình có thể có.

Ví dụ, một bản có thể vừa dùng thuật toán quá chậm trên dữ liệu lớn, vừa sai trên dữ liệu nhỏ. Nếu hệ thống gặp ca sai trước, bạn có thể chỉ thấy WA. Sửa lỗi giá trị xong chưa có nghĩa chương trình chắc chắn đạt thời gian.

Tương tự, nếu lỗi biên dịch hoặc lỗi khi chạy đã ngăn chương trình tạo đầu ra bình thường, cần xử lý phản hồi đó trước. Đừng cố giải mọi trạng thái bằng cách thay số chữ số hoặc khoảng trắng.

## 2. Accepted nói được điều gì?

`Accepted`, thường viết tắt `AC`, cho biết đầu ra và hành vi được chấm của lần nộp đã đạt tiêu chí trong đợt đánh giá đó. Với bài đúng/sai trọn vẹn, đây là phản hồi mong muốn sau khi chạy bộ kiểm thử chính thức đang áp dụng.

Có thể rút ra rằng:

- Bản đã nộp được hệ thống chuẩn bị và chạy thành công theo cách cần thiết để chấm.
- Các yêu cầu mà bộ kiểm tra đánh giá đã được đáp ứng trên dữ liệu được dùng.
- Chương trình không bị loại bởi các giới hạn được áp dụng cho những lần chạy ấy.

Nhưng không nên tự mở rộng thành:

- Đã có một chứng minh toán học cho mọi đầu vào có thể tưởng tượng.
- Mã không chứa hành vi không xác định hoặc giả định môi trường nào.
- Mọi lời giải có cùng ý tưởng đều đúng.
- Chương trình sẽ đủ nhanh với mọi giới hạn lớn hơn trong tương lai.
- Thứ hạng, điểm đánh giá hoặc kết quả toàn kỳ thi đã chắc chắn là cuối cùng.

Một phản hồi AC là bằng chứng thực nghiệm mạnh trong phạm vi chấm, không thay thế việc hiểu thuật toán. Trong một số kỳ thi có kiểm thử bổ sung hoặc chấm lại, kết quả ban đầu còn có thể thay đổi theo thể lệ.

## 3. AC trong bài có điểm và nhiều giai đoạn

Khi bài có điểm từng phần, trạng thái chạy, điểm bài và trạng thái tổng hợp có thể là các thông tin riêng. Cần xem hệ thống dùng nhãn ở cấp nào: một test, một nhóm hay toàn lần nộp.

Đừng chỉ nhìn màu xanh của một dòng mà bỏ số điểm tối đa hoặc nhóm chưa đạt. Cũng không tự coi mọi hệ thống đều dùng cùng một nhãn cho bài đạt một phần.

Nếu kỳ thi có kiểm thử ban đầu và kiểm thử chính, cần xác nhận kết quả đang nhìn thuộc giai đoạn nào. “Đạt kiểm thử ban đầu” không tự tương đương “đã vượt mọi đánh giá cuối cùng”.

Sau AC, một việc học tập hữu ích là:

1. Lưu đúng bản mã đã được chấm.
2. Ghi thuật toán, độ phức tạp và điều kiện áp dụng.
3. Giữ lại các ca từng gây lỗi.
4. Giải thích được vì sao các bước quan trọng đúng.

Không cần tiếp tục nộp những bản thay đổi không có mục tiêu chỉ vì đã được chấp nhận. Nếu muốn cải thiện tài nguyên hoặc học một cách khác, hãy tạo một bản có giả thuyết cụ thể và kiểm tra lại.

## 4. Wrong Answer cho biết đầu ra không đạt, chưa chỉ ra vì sao

`Wrong Answer`, thường viết `WA`, có thể bắt nguồn từ nhiều lớp lỗi:

| Lớp lỗi | Ví dụ |
| --- | --- |
| Hiểu sai đề | Tính đoạn có tối đa `k` phần tử khi đề yêu cầu đúng `k` |
| Mô hình hoặc thuật toán | Dùng hai con trỏ dựa vào tính không âm trong bài cho phép số âm |
| Thiếu trường hợp | Bỏ dữ liệu một phần tử, vô nghiệm hoặc phần tử trùng |
| Cài đặt | Lệch chỉ số, khởi tạo sai, quên đặt lại trạng thái |
| Kiểu số | Tổng hoặc phép nhân trung gian vượt kiểu |
| Đầu ra | In thiếu kết quả, dư log, sai nhãn hoặc sai chữ hoa |
| Số thực | Sai số vượt ngưỡng hoặc in quá ít chữ số |
| Chọn sai bản | Nộp mã cũ, sai tệp hoặc sai cấu hình đọc dữ liệu |

WA không tự chứng minh thuật toán sai ở cấp ý tưởng. Một thuật toán đúng có thể bị cài sai một chỉ số. Ngược lại, sửa vài ký tự đầu ra không thể cứu một mô hình bỏ sót cả một lớp đầu vào.

Phản hồi cũng không nhất thiết chỉ ra dòng mã gây lỗi. Nếu có số thứ tự test, nó giúp khoanh vùng theo thông tin hệ thống cho phép, nhưng không nói nguyên nhân là gì. Nếu chỉ có WA chung, bạn cần chủ động tạo dữ liệu cục bộ.

## 5. Presentation Error chỉ có ý nghĩa theo bộ chấm sử dụng nó

`Presentation Error`, thường viết `PE`, được một số hệ thống dùng để báo một loại đầu ra có nội dung được nhận diện là đúng theo một mức kiểm tra, nhưng không thỏa quy định trình bày được yêu cầu.

Tuy nhiên, không có một quy tắc PE chung cho mọi nền tảng. Có những khả năng:

- Khoảng trắng thừa được bỏ qua và kết quả vẫn AC.
- Khác định dạng bị tính WA mà không có trạng thái PE riêng.
- Bộ kiểm tra có nhánh riêng để phân loại một số lỗi trình bày thành PE.
- Định dạng là một phần ý nghĩa của đáp án, nên khác khoảng trắng thật sự làm đáp án sai.

Vì vậy, khi thấy PE, cần đọc thông tin định dạng và tài liệu chấm liên quan. Không mặc định rằng chỉ xóa một dấu cách cuối dòng là đủ, cũng không mặc định PE luôn là kết quả được tính như AC.

Một hệ thống có thể có loại phản hồi tương tự với tên khác. Điều quan trọng là tiêu chí áp dụng, không phải chỉ tên viết tắt.

## 6. Giá trị, token và chuỗi ký tự là ba mức khác nhau

Xét bài yêu cầu in một số nguyên có đáp án `12`.

Các đầu ra sau khác nhau ở mức văn bản:

```text
12
```

```text
12 
```

```text
12.0
```

```text
Result: 12
```

Một người có thể hiểu cả bốn đang nói tới giá trị mười hai, nhưng hệ thống chỉ chấp nhận theo giao diện được quy định.

Có thể phân biệt:

- **So ký tự hoặc byte:** khác một dấu cách, xuống dòng hoặc ký tự có thể tạo khác biệt.
- **So token văn bản:** bỏ một số khoảng trắng phân cách, nhưng token `12` và `12.0` vẫn khác.
- **Phân tích giá trị:** đọc token theo kiểu số và kiểm tra giá trị; cách biểu diễn nào được nhận phụ thuộc bộ phân tích.

Đừng suy hành vi từ việc hệ thống “chấm số”. Nó có thể vẫn yêu cầu số nguyên đúng cú pháp thay vì chấp nhận mọi biểu diễn gần tương đương theo mắt người.

## 7. Một bảng minh họa hai cấu hình chấm khác nhau

Giả sử có hai bộ kiểm tra tự đặt:

- **Bộ T:** tách theo khoảng trắng, yêu cầu đúng một token văn bản `12`.
- **Bộ I:** yêu cầu đúng một token nguyên thập phân theo cú pháp dấu tùy chọn và các chữ số; đọc giá trị rồi yêu cầu bằng `12`.

| Đầu ra | Bộ T | Bộ I | Điều cần nhận ra |
| --- | --- | --- | --- |
| `12` | Đạt | Đạt | Giá trị và token đều phù hợp |
| ` 12 ` kèm xuống dòng | Đạt | Đạt | Hai bộ giả định đều bỏ khoảng trắng phân cách |
| `012` | Không đạt | Đạt | Chuỗi token khác nhưng giá trị nguyên bằng nhau |
| `+12` | Không đạt | Đạt | Bộ I giả định cho phép dấu cộng |
| `12.0` | Không đạt | Không đạt | Không đúng token T, cũng không đúng cú pháp nguyên của I |
| `12 0` | Không đạt | Không đạt | Có thêm một token ngoài yêu cầu |
| `Result: 12` | Không đạt | Không đạt | Có nhãn không thuộc đầu ra của bài |

Bảng chỉ nói đạt hay không đạt theo hai quy tắc đã định nghĩa. Việc một hệ thống gắn nhãn WA hay PE cho trường hợp không đạt còn là một chính sách khác.

Nếu đề yêu cầu hình vẽ ký tự có khoảng trắng hoặc các dòng mang ý nghĩa, cả hai bộ tách token trên có thể không đủ để kiểm tra bài đó. Bộ kiểm tra phải phù hợp với đặc tả, không phải một cách bỏ khoảng trắng dùng chung cho mọi bài.

## 8. Những vấn đề định dạng cần kiểm tra có mục tiêu

### 8.1. Chữ hoa, chữ thường và từ khóa

Nếu đề yêu cầu `YES` hoặc `NO`, dùng đúng các token đó trừ khi đề nói rõ không phân biệt hoa thường. Đừng suy từ cách một bài khác chấp nhận `Yes`.

Tương tự, các từ như `Impossible`, `-1`, `NONE` hoặc một câu trả lời đặc biệt là phần giao diện. Chọn một từ khác có cùng ý nghĩa tiếng Việt hoặc tiếng Anh với người đọc chưa chắc được chấp nhận.

### 8.2. Nhãn bộ dữ liệu và dấu phân cách

Nếu bài yêu cầu dạng:

```text
Case #1: 12
```

thì số thứ tự, dấu `#`, dấu `:` và vị trí khoảng trắng cần theo đúng quy định. Nếu bài chỉ yêu cầu `12`, tự thêm nhãn có thể làm đầu ra sai.

Không giữ lời nhắc “nhập n” hay thời gian chạy trong `stdout`. Trong lúc gỡ lỗi, tách chẩn đoán và chỉ bật khi cần; bản nộp cần tránh log không thuộc đáp án.

### 8.3. Số lượng kết quả

Thiếu hoặc dư một dòng có thể làm mọi kết quả phía sau bị ghép sai với truy vấn. Với bài động, thao tác cập nhật thường không in kết quả trừ khi đề yêu cầu; thao tác truy vấn mới tạo đầu ra theo giao diện đã mô tả.

Đầu ra nhiều test cũng cần đúng thứ tự và đúng số lượng. Chỉ nhìn giá trị cuối không đủ.

### 8.4. Biểu diễn số

Không dùng dấu phân cách hàng nghìn, đơn vị hoặc ký hiệu trang trí nếu đề chỉ yêu cầu một số. Một giá trị viết `1,000,000` hoặc `1.000.000` có thể không được bộ đọc số hiểu là `1000000`.

Với số thực, chọn kiểu số và số chữ số theo tiêu chí chấm. Không tự xem `nan`, `inf` hoặc một ký pháp không được quy định là đầu ra hữu hạn hợp lệ.

## 9. Số thực có thể WA dù chuỗi trông gần đáp án

Giả sử bài yêu cầu sai số tuyệt đối không quá `10^-6`. Nếu đáp án đúng là `1/3` mà chương trình in `0.333`, sai số lớn hơn ngưỡng, dù mắt người thấy hai số gần nhau.

Nếu đề dùng điều kiện kết hợp tuyệt đối, tương đối, phải đọc đúng công thức. Một độ lệch tuyệt đối lớn có thể được cho phép khi đáp án rất lớn, nhưng không được tự áp dụng quy tắc ấy cho bài chỉ cho sai số tuyệt đối.

Có ít nhất hai nguồn cần phân biệt:

- Sai số khi tính: chia nguyên ngoài ý muốn, tích lũy lỗi hoặc công thức thiếu ổn định.
- Sai số khi in: làm tròn văn bản quá sớm hoặc quá ít chữ số.

In nhiều chữ số không sửa được phép chia `sum / n` đã thực hiện bằng kiểu nguyên trong C++ rồi mới gán vào số thực. Tăng epsilon trong bộ kiểm tra của riêng bạn cũng không thay đổi tiêu chí thật của hệ thống.

Một lỗi số thực không phải mặc định PE. Nếu kết quả vượt điều kiện chấp nhận, hệ thống có thể xem đó là đáp án sai. Chỉ gắn nhãn theo thông tin thực được cung cấp.

## 10. Đáp án nhiều cách đúng: đừng so với mẫu như một chuỗi duy nhất

Một số bài yêu cầu in bất kỳ phương án hợp lệ:

- Một đường đi thỏa điều kiện.
- Một thứ tự topo.
- Một cách chia nhóm.
- Một tập cạnh cần thêm.

Đáp án của bạn có thể khác mẫu nhưng vẫn đúng. Ngược lại, có cùng độ dài hoặc cùng số phần tử với mẫu chưa đủ nếu phương án vi phạm điều kiện.

Ví dụ, với bài thứ tự topo, bộ kiểm tra phù hợp cần xác nhận:

```text
Mỗi đỉnh xuất hiện đúng một lần.
Mọi nhãn đỉnh hợp lệ.
Với mọi cạnh u → v, u đứng trước v.
```

Nó không nhất thiết yêu cầu trùng thứ tự trong mẫu. Nếu đề còn yêu cầu thứ tự nhỏ nhất từ điển, điều kiện đó lại phải được kiểm tra và cách làm cần đáp ứng.

Khi gỡ WA ở bài dựng phương án, hãy tự kiểm tra phương án theo đặc tả. Một công cụ cục bộ chỉ so đầu ra với đúng một chuỗi mẫu có thể báo sai đối với phương án hợp lệ khác; ngược lại, một công cụ chỉ kiểm tra độ dài có thể bỏ qua nhiều lỗi thật.

## 11. Ví dụ tìm WA: tổng lớn nhất của đoạn không rỗng

Xét bài tìm tổng lớn nhất của một đoạn con liên tiếp không rỗng. Dãy có thể chứa số âm.

Một chương trình dùng thuật toán phù hợp nhưng khởi tạo đáp án bằng `0`. Trên mẫu có số dương, nó cho kết quả đúng. Trên dãy:

```text
-5 -2 -8
```

đáp án đúng là `-2`, còn chương trình có thể giữ `0`.

Đây là lỗi giá trị do ý nghĩa khởi tạo không khớp yêu cầu đoạn không rỗng. Thêm xuống dòng, bỏ dấu cách hoặc đổi số chữ số không giải quyết được.

Quy trình phân tích:

1. **Quan sát:** đáp án trên dãy toàn âm bị cao hơn mọi tổng hợp lệ.
2. **Giả thuyết:** giá trị `0` đang ngầm cho phép chọn đoạn rỗng.
3. **Ca tái hiện:** dãy một phần tử `[-2]` cũng đủ làm lộ sai khác.
4. **Sửa theo ý nghĩa:** khởi tạo từ một đoạn không rỗng hợp lệ, chẳng hạn phần tử đầu trong cách cài tương ứng.
5. **Kiểm tra lại:** một phần tử, toàn âm, có cả âm dương và dữ liệu có tổng lớn.

Ca nhỏ giúp nối phản hồi WA với một mệnh đề cụ thể của thuật toán. Sau khi sửa, vẫn phải kiểm tra kiểu số, phạm vi chỉ số và tài nguyên; phát hiện một lỗi không chứng minh không còn lỗi khác.

## 12. Ví dụ phân biệt sai giá trị và sai cấu trúc đầu ra

Xét bài đọc ba số `5`, `-2`, `9` và yêu cầu in tổng trên một dòng. Đáp án là `12`.

| Đầu ra quan sát | Hướng chẩn đoán đầu tiên |
| --- | --- |
| `11` | Kiểm tra dữ liệu đọc, phép cộng hoặc trạng thái |
| `Result: 12` | Bỏ nhãn không thuộc giao diện nếu đề chỉ cần số |
| `12` rồi thêm một số `0` | Kiểm tra số lần in và log |
| `12.000000` | Kiểm tra đề và bộ đọc có nhận dạng số nguyên hay không |
| Không có gì | Kiểm tra đường đọc, điều kiện dừng, lỗi chạy và việc ghi kết quả |
| `12` với khoảng trắng khác | Xem quy tắc so sánh, chưa thể suy lỗi chỉ từ khác biệt hiển thị |

Một công cụ cục bộ có thể tách lỗi định dạng để hỗ trợ tìm nguyên nhân mà không tự nhận đó là PE chính thức.

Ví dụ Python, chỉ dành cho đầu ra đúng một số nguyên thập phân theo cú pháp đã nêu:

```python
import re


def inspect_one_integer(raw_output, expected):
    tokens = raw_output.split()
    if len(tokens) != 1:
        return "LOCAL_FORMAT: expected exactly one token"

    if re.fullmatch(rb"[+-]?[0-9]+", tokens[0]) is None:
        return "LOCAL_FORMAT: expected a decimal integer"

    actual = int(tokens[0])
    if actual != expected:
        return f"LOCAL_VALUE: expected {expected}, received {actual}"

    return "LOCAL_PASS"
```

Hàm nhận dữ liệu dạng byte. Nó chấp nhận khoảng trắng phân cách, dấu cộng hoặc trừ tùy chọn và các chữ số. Nếu đặc tả yêu cầu dạng văn bản chặt hơn, cần đổi tiêu chí.

Các nhãn `LOCAL_FORMAT`, `LOCAL_VALUE`, `LOCAL_PASS` là phân loại của công cụ này, không phải lời khẳng định hệ thống chấm sẽ trả PE, WA hay AC tương ứng. Mã thoát và lỗi khi chạy của chương trình cũng cần được kiểm tra bên ngoài hàm.

## 13. Một quy trình xử lý WA có thể lặp lại

### Bước 1: xác nhận đúng bản và đúng giao diện

Kiểm tra mã đã nộp, ngôn ngữ, phiên bản, định dạng dữ liệu và việc đọc từ đầu vào chuẩn hay tệp. Xác nhận không chạy nhầm bản cũ cục bộ.

Nếu chương trình không thực sự nhận cùng đầu vào, chưa nên bắt đầu sửa thuật toán.

### Bước 2: viết lại yêu cầu bằng vài câu

Làm rõ:

```text
Tính giá trị hay dựng phương án?
Đoạn rỗng có được phép không?
Chỉ số bắt đầu từ đâu, hai đầu có được tính không?
Có thể không có đáp án hoặc có nhiều đáp án không?
Các giá trị có âm, bằng nhau hoặc bằng 0 không?
```

Những câu hỏi này giúp tìm giả định bạn đã thêm mà đề không bảo đảm.

### Bước 3: tạo ca theo điểm dễ sai

Không chỉ thử thêm số ngẫu nhiên. Hãy nhắm vào khởi tạo, dấu bằng, biên chỉ số, tràn số, trạng thái nhiều test và điều kiện áp dụng thuật toán.

Nếu đề cho phép vô nghiệm, phải có một ca vô nghiệm. Nếu có phần tử trùng, tạo nhiều giá trị trùng. Nếu cây có thể là đường đi, đừng chỉ thử cây cân đối.

### Bước 4: đối chiếu với một nguồn tin cậy

Dùng tính tay, lời giải chậm cho miền nhỏ hoặc bộ kiểm tra phương án riêng. Nếu dùng một lời giải tham khảo, vẫn cần hiểu miền mà nó đúng và bảo đảm không cùng mắc một hiểu nhầm.

Khi kiểm thử ngẫu nhiên, giữ đầu vào đầu tiên bị lệch và thông tin tái hiện. Không chỉ in “failed” rồi bỏ dữ liệu.

### Bước 5: thu nhỏ và tìm bước đầu tiên sai

Xóa các phần không cần thiết nhưng giữ đầu vào hợp lệ và vẫn làm lộ lỗi. So trạng thái hoặc các kết quả truy vấn từ đầu, tìm nơi đầu tiên không khớp ý nghĩa dự kiến.

Một ca ba phần tử thường dễ dùng để thấy lỗi hơn một tệp hàng trăm nghìn phần tử. Tuy nhiên, lỗi tràn hoặc tài nguyên có thể cần kích thước đủ lớn; thu nhỏ phải giữ nguyên cơ chế gây sai.

### Bước 6: sửa theo giả thuyết và kiểm tra lại

Ghi rõ thay đổi nhằm sửa điều gì. Chạy lại ca lỗi, các ca liên quan và những kiểm tra đã có. Sau đó nộp bản mới nếu phù hợp buổi luyện và thể lệ.

Không thay nhiều phần không liên quan cùng lúc khi chưa biết nguyên nhân. Nếu bản sau được AC, bạn sẽ khó biết điều gì thật sự đã sửa lỗi và điều gì chỉ tình cờ chưa làm hỏng.

## 14. Quy trình xử lý PE hoặc nghi lỗi định dạng

Nếu hệ thống thật sự báo PE, hoặc thông tin lỗi chỉ rõ vấn đề trình bày, có thể kiểm tra:

1. Cú pháp từng dòng theo đề, gồm từ khóa, nhãn và dấu phân cách.
2. Số lượng kết quả và thứ tự của chúng.
3. Các ký tự phụ như log, lời nhắc hoặc đơn vị.
4. Định dạng số nguyên, số thực và số chữ số bắt buộc.
5. Khoảng trắng, dòng rỗng và ký tự kết thúc dòng nếu chúng có ý nghĩa theo quy định.
6. Dữ liệu thô đã ghi, thay vì chỉ hình ảnh trên terminal.

Một khoảng trắng hoặc ký tự điều khiển có thể khó thấy khi hiển thị. Cục bộ, có thể dùng biểu diễn như `repr()` trong Python để xem các ký tự `\n`, `\r`, `\t` và khoảng trắng ở đầu, cuối. Đó là công cụ quan sát, không phải nội dung cần in trong bản nộp.

Không tự xóa mọi khoảng trắng nếu bài cần giữ chúng. Không thêm dòng trống chỉ vì ví dụ được trang web hiển thị cách đoạn. Hãy phân biệt bố cục trang mô tả với dữ liệu trong khối đầu ra.

Nếu không có PE riêng mà chỉ có WA, kiểm tra định dạng vẫn là một nhánh hợp lý, nhưng đừng dừng ở đó khi đầu ra đã tuân thủ. Tiếp tục kiểm tra giá trị và tính đúng của thuật toán.

## 15. Những điều không thể suy từ một phản hồi đơn lẻ

| Suy luận vội | Vì sao chưa có căn cứ |
| --- | --- |
| Đúng mẫu nên WA chỉ có thể do trình bày | Mẫu không bao phủ toàn bộ dữ liệu hợp lệ |
| Có WA thì ý tưởng chắc chắn sai | Có thể là chỉ số, kiểu số, đầu ra hoặc bản nộp |
| Có PE thì thuật toán đã được chứng minh đúng | Phân loại phụ thuộc bộ kiểm tra và dữ liệu đã chạy |
| AC nghĩa không còn UB | Một hành vi sai có thể chưa biểu hiện thành lỗi trên lần chấm |
| Thay dấu cách rồi AC chứng minh đó là lỗi duy nhất | Có thể đã thay thêm phần khác hoặc kết quả chịu điều kiện khác |
| Số thứ tự test sai cho biết test có kích thước đó | Thứ tự test không tự mô tả dữ liệu bên trong |
| Đáp án khác mẫu nghĩa chắc chắn WA | Bài có thể chấp nhận nhiều phương án hợp lệ |
| Tất cả khoảng trắng đều bị bỏ qua | Quy tắc phụ thuộc bài và bộ kiểm tra |

Mục tiêu là dùng trạng thái để tạo một hướng kiểm tra, rồi dùng dữ liệu và lập luận xác nhận nguyên nhân. Tên trạng thái là điểm bắt đầu của chẩn đoán, không phải toàn bộ chẩn đoán.

## 16. Ghi lại kết quả để học từ lần nộp

Một bản ghi ngắn có thể gồm:

```text
Bài, ngôn ngữ và bản mã:
Trạng thái được hệ thống báo:
Giai đoạn chấm hoặc điểm nhóm nếu có:
Quan sát cục bộ:
Giả thuyết nguyên nhân:
Ca tái hiện:
Thay đổi đã thực hiện:
Kết quả kiểm tra và lần nộp tiếp theo nếu có:
Thói quen cần bổ sung:
```

Phân biệt quan sát và kết luận. “WA ở lần nộp thứ hai” là quan sát. “Quên đặt lại bảng đếm giữa hai test” là kết luận cần có một ca hoặc lập luận xác nhận.

Nếu chưa nộp hoặc chưa chạy, ghi đúng là chưa thực hiện. Không dùng “AC dự kiến” như một phản hồi thật. Nếu đã AC sau khi sửa, giữ bản cuối cùng và ca lỗi để sau này kiểm tra lại kiến thức.

Các hành động phòng ngừa nên cụ thể: kiểm tra tổng bằng kiểu rộng, có ca toàn âm, so số lượng kết quả, kiểm tra quy tắc hòa hoặc xác nhận bản không còn đọc tệp riêng. Ghi “cần cẩn thận hơn” không chỉ ra việc nào sẽ thay đổi.

## 17. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Phạm vi AC.** Một lần nộp được AC. Có thể kết luận rằng mọi đầu vào ngoài giới hạn của đề cũng được xử lý đúng và đủ nhanh không? Một kỳ thi có kiểm thử bổ sung cần xem thêm thông tin nào?

**Bài 2 — Phạm vi PE.** Chương trình in thêm một dấu cách sau số cuối. Có thể khẳng định mọi hệ thống sẽ trả PE không? Nêu các khả năng tùy quy tắc bộ kiểm tra.

**Bài 3 — Giá trị và token.** Theo hai bộ T và I ở mục 7, `012` có được chấp nhận không? Vì sao không thể suy hành vi của một bộ kiểm tra số chỉ từ cách con người đọc giá trị?

**Bài 4 — Lỗi khởi tạo.** Bài tổng đoạn con không rỗng cho dãy `[-4]`, chương trình trả `0`. Đây có phải vấn đề có thể sửa chỉ bằng định dạng không? Cần xem quan hệ nào giữa giá trị khởi tạo và tập ứng viên?

**Bài 5 — Đáp án nhiều cách.** Một bài yêu cầu in bất kỳ thứ tự topo. Đầu ra khác mẫu nhưng mỗi đỉnh xuất hiện một lần và mọi cạnh đều hướng từ trước ra sau. Chỉ khác chuỗi có đủ để kết luận sai không? Nếu đề yêu cầu nhỏ nhất từ điển thì sao?

**Bài 6 — Số thực.** Đáp án là `1/3`, yêu cầu sai số tuyệt đối `10^-6`, chương trình in `0.333`. Cần kiểm tra loại sai số nào? Nếu phép tính đã chia nguyên cho `0` trước khi gán số thực, tăng số chữ số có sửa được không?

**Bài 7 — Nhiều test.** Mỗi test chạy riêng đúng, nhưng khi nối đúng định dạng nhiều test thì sai ở test sau. Hãy đề xuất một giả thuyết và một cách kiểm tra trước khi nộp lại.

**Bài 8 — Sửa có bằng chứng.** Bạn chỉ thấy WA và chưa có ca lỗi. Vì sao thay ngẫu nhiên dấu `<` thành `<=` rồi nộp lại không phải một phương pháp chẩn đoán tốt? Cần xây dựng điều gì trước thay đổi?

### Gợi ý tự đối chiếu

1. Không. Kết quả gắn với phạm vi bài và đợt chấm. Cần biết trạng thái là ban đầu hay cuối cùng, cùng quy định kiểm thử bổ sung hoặc chấm lại.
2. Không. Có thể bị bỏ qua và AC, bị báo WA hoặc được tách thành PE nếu hệ thống có chính sách đó; nếu khoảng trắng mang ý nghĩa, nó có thể là một lỗi nội dung thực sự.
3. T không nhận vì token khác `12`; I nhận theo cú pháp và phép đọc giá trị đã giả định. Bộ kiểm tra có giao diện máy cụ thể, không dựa vào cách diễn giải tự do của con người.
4. Không. `0` có thể ngầm đại diện cho đoạn rỗng không được phép. Cần khởi tạo và cập nhật từ các đoạn hợp lệ, rồi kiểm tra cả dãy toàn âm.
5. Chưa đủ để kết luận sai khi đề cho bất kỳ thứ tự hợp lệ. Nếu yêu cầu nhỏ nhất từ điển, tính hợp lệ topo là cần nhưng chưa đủ, phải kiểm tra thêm điều kiện tối ưu thứ tự.
6. Độ lệch do in ít chữ số đã vượt ngưỡng tuyệt đối. Nếu đã chia nguyên sai, cần sửa kiểu phép chia; in thêm chữ số không khôi phục phần lẻ đã mất.
7. Có thể còn trạng thái của test trước hoặc đọc sai ranh giới dữ liệu. Chạy một test lớn rồi một test nhỏ trong cùng đầu vào, so với khi test nhỏ chạy riêng và kiểm tra bước khởi tạo.
8. Chưa có căn cứ rằng dấu bằng là nguyên nhân; thay đổi có thể làm hỏng trường hợp khác. Cần hiểu ý nghĩa điều kiện, tạo ca hợp lệ ở biên và xác nhận vì sao cập nhật mới đúng.

Hãy đọc kết quả chấm theo đúng phạm vi và quy tắc của hệ thống đang dùng. AC xác nhận đạt tiêu chí chấm đã áp dụng; WA yêu cầu tìm một nguyên nhân có bằng chứng; PE, khi có, cần được hiểu theo chính sách trình bày cụ thể. Kết hợp phản hồi với ca tái hiện, kiểm tra giao diện và lập luận thuật toán sẽ giúp mỗi lần nộp tiếp theo có mục tiêu rõ ràng.