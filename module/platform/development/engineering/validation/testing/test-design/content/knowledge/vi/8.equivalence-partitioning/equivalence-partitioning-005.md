# Kiểm tra lớp rỗng, giao nhau hoặc bị bỏ sót

Phân lớp tương đương giúp giảm số lượng dữ liệu cần kiểm thử bằng cách gom những đầu vào được kỳ vọng xử lý giống nhau thành từng nhóm. Tuy nhiên, một danh sách lớp chỉ có ích khi các lớp được xác định đúng. Nếu một lớp không có giá trị thực tế, hai lớp cùng chứa một đầu vào nhưng dẫn đến kỳ vọng khác nhau, hoặc một phần miền đầu vào không thuộc lớp nào, thiết kế có thể tạo ra test case không thể chạy, kết quả mơ hồ hoặc bỏ sót lỗi.

Khi rà soát phân lớp tương đương, cần kiểm tra ba thuộc tính cốt lõi: **mỗi lớp có thể chứa ít nhất một giá trị thuộc miền đang xét, các lớp không chồng lấn theo cách gây mâu thuẫn, và hợp của các lớp bao phủ toàn bộ miền đầu vào cần kiểm tra**. Sau đó cần xác minh thêm rằng các giá trị trong cùng lớp thật sự có cách xử lý tương đương theo quy tắc nghiệp vụ.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc kiểm tra lớp rỗng, giao nhau và bị bỏ sót giúp chọn dữ liệu đại diện có ý nghĩa, xác định rõ trường hợp hợp lệ và không hợp lệ, đồng thời giữ khả năng truy vết từ yêu cầu đến test case và kết quả mong đợi.

## 1. Phân lớp tương đương đúng nghĩa là gì?

Cho một miền đầu vào (D), phân lớp tương đương chia miền đó thành các tập con. Mỗi tập con là một lớp tương đương (*equivalence partition*). Các giá trị trong cùng một lớp được kỳ vọng có hành vi giống nhau đối với mục tiêu kiểm thử đang xét.

Một phân hoạch đầy đủ có ba tính chất:

1. **Không rỗng:** mỗi lớp có ít nhất một giá trị thuộc miền (D).
2. **Đôi một rời nhau:** một giá trị trong (D) chỉ thuộc đúng một lớp.
3. **Bao phủ đầy đủ:** hợp của tất cả lớp bằng toàn bộ miền (D).

Viết dưới dạng tập hợp:

\[
E_i \ne \varnothing, \qquad E_i \cap E_j = \varnothing \; (i \ne j),
\qquad \bigcup_i E_i = D
\]

Ba điều kiện này nói về cấu trúc toán học của phân hoạch. Trong kiểm thử, còn cần một điều kiện thực tế: các giá trị trong cùng lớp phải thật sự được xử lý tương đương theo hành vi cần kiểm chứng. Nếu hai giá trị cùng lớp nhưng một giá trị được chấp nhận còn giá trị kia bị từ chối, lớp đó quá rộng và phải được chia nhỏ.

Phân lớp tương đương có thể áp dụng cho:

- Một trường đầu vào, như tuổi, số lượng, email hoặc mã bưu chính.
- Một nhóm trường có quan hệ, như ngày bắt đầu và ngày kết thúc.
- Trạng thái của một thực thể, như tài khoản đang hoạt động, bị khóa hoặc đã đóng.
- Một tổ hợp điều kiện nghiệp vụ, nếu các tổ hợp đó tạo ra cách xử lý khác nhau.

Miền (D) phải được xác định trước. Nó có thể là tất cả giá trị mà API nhận được, tất cả giá trị mà giao diện cho phép nhập, hoặc miền dữ liệu sau bước chuẩn hóa. Nếu không nói rõ đang phân lớp trên miền nào, đánh giá lớp rỗng và lớp bị bỏ sót sẽ dễ nhầm lẫn.

## 2. Xác định miền đầu vào trước khi chia lớp

Một lỗi phổ biến là bắt đầu bằng vài nhóm “hợp lệ” và “không hợp lệ” mà chưa xác định miền cần bao phủ. Khi đó, các kiểu dữ liệu, giá trị đặc biệt hoặc trạng thái đầu vào dễ bị bỏ quên.

Trước khi phân lớp, hãy xác định:

- **Nguồn đầu vào:** người dùng nhập qua giao diện, API, tệp nhập, thông điệp hàng đợi hay dữ liệu được tạo nội bộ?
- **Kiểu dữ liệu thô:** chuỗi, số, ngày giờ, boolean, mảng, đối tượng hay có thể là `null`?
- **Bước chuẩn hóa:** có trim khoảng trắng, chuyển chữ hoa/thường, phân tích định dạng, đổi múi giờ hoặc chuẩn hóa Unicode không?
- **Miền nghiệp vụ:** giá trị nhỏ nhất, lớn nhất, danh sách cho phép, trạng thái hoặc quan hệ cần thỏa mãn là gì?
- **Điều kiện liên trường:** các giá trị có phụ thuộc lẫn nhau không, ví dụ ngày kết thúc phải sau ngày bắt đầu?
- **Kết quả quan sát:** chấp nhận, từ chối, thông báo lỗi, trạng thái lưu hoặc tác động phụ nào được kỳ vọng?

Ví dụ, trường `age` có thể được mô tả là “số nguyên từ 18 đến 65”. Cần làm rõ hệ thống nhận số JSON, chuỗi số hay cả hai; có chấp nhận `18.0` hay không; `null`, chuỗi rỗng và khoảng trắng được xử lý thế nào. Những quyết định này làm thay đổi miền đầu vào và cách chia lớp.

Nên phân biệt **miền đầu vào thô** và **miền sau chuẩn hóa**. Nếu hệ thống trim chuỗi trước khi kiểm tra, `"  A123  "` và `"A123"` có thể cùng trở thành một giá trị chuẩn hóa. Nếu việc chuẩn hóa không được quy định hoặc không nhất quán giữa các thành phần, đó là một rủi ro cần có test case riêng.

## 3. Phát hiện lớp rỗng

### Lớp rỗng là gì?

Một lớp ứng viên là rỗng nếu không tồn tại giá trị nào trong miền (D) thỏa điều kiện mô tả lớp đó. Ví dụ, nếu quy tắc đã xác nhận số lượng phải là số nguyên từ 1 đến 30, lớp “số nguyên từ 31 đến 30” là rỗng vì không có số nguyên nào thỏa điều kiện.

Lớp rỗng không có dữ liệu đại diện để thực thi. Không nên tạo một test case giả cho lớp đó hoặc chọn một giá trị nằm ngoài định nghĩa chỉ để có vẻ như đã kiểm tra. Cần xác định vì sao lớp được đề xuất nhưng không có phần tử.

### Phân biệt lớp rỗng với lớp chưa có dữ liệu mẫu

Hai tình huống này khác nhau:

- **Lớp rỗng theo định nghĩa:** điều kiện của lớp không thể được thỏa mãn trong miền đầu vào. Không thể chọn đại diện hợp lệ.
- **Lớp có thể tồn tại nhưng chưa tìm được mẫu:** miền cho phép giá trị đó, nhưng nhóm chưa có dữ liệu hoặc chưa biết cách tạo trạng thái. Cần tiếp tục tìm dữ liệu, fixture hoặc cách chuẩn bị.

Ví dụ, lớp “tài khoản đã xác thực nhưng đang bị khóa” có thể tồn tại dù bộ dữ liệu hiện tại chưa có tài khoản như vậy. Đây không phải lớp rỗng. Nhóm cần tạo fixture phù hợp hoặc tìm nguồn dữ liệu thử nghiệm.

### Vì sao lớp ứng viên trở thành rỗng?

- Điều kiện mâu thuẫn, chẳng hạn `age > 65` đồng thời `age < 18`.
- Miền hợp lệ bị giới hạn bởi một quy tắc khác, khiến khoảng đã mô tả không còn giá trị nào.
- Hai trường có ràng buộc, chẳng hạn ngày kết thúc không thể sớm hơn ngày bắt đầu nhưng lớp lại mô tả kết thúc trước bắt đầu trong khi đang xét miền chỉ chứa các cặp hợp lệ.
- Lớp được suy ra từ một nhánh nghiệp vụ không thể đạt tới do điều kiện tiền đề.
- Quy tắc hoặc giả định dùng để chia lớp không khớp với kiểu dữ liệu thực tế.

### Ví dụ kiểm tra lớp rỗng

Giả sử trường `quantity` nhận số nguyên từ 1 đến 30. Một bản phân lớp ban đầu có thể là:

| Lớp ứng viên | Điều kiện | Có giá trị trong miền? | Nhận xét |
|---|---|---|---|
| Q1 | Số nguyên nhỏ hơn 1 | Có, ví dụ 0 nếu miền thô cho phép số nguyên âm và 0 | Lớp không hợp lệ thấp |
| Q2 | Số nguyên từ 1 đến 30 | Có, ví dụ 12 | Lớp hợp lệ |
| Q3 | Số nguyên lớn hơn 30 | Có, ví dụ 31 | Lớp không hợp lệ cao |
| Q4 | Số nguyên lớn hơn 30 và nhỏ hơn 1 | Không | Lớp rỗng do điều kiện mâu thuẫn |

Q4 không phải một loại đầu vào cần kiểm tra. Hãy loại bỏ lớp này khỏi phân hoạch thực thi và ghi lại lý do nếu nó xuất hiện trong tài liệu thiết kế hoặc sinh tự động. Nếu lớp rỗng được tạo ra từ yêu cầu nghiệp vụ, cần hỏi lại liệu điều kiện có bị viết sai hay không.

### Cách xử lý lớp rỗng

1. Viết điều kiện lớp thành biểu thức rõ ràng.
2. Giao điều kiện đó với miền đầu vào thực tế.
3. Kiểm tra xem có giá trị nào thỏa tất cả điều kiện hay không.
4. Nếu không có, xác định nguyên nhân: mâu thuẫn, ràng buộc khác, nhầm miền hay giả định sai.
5. Ghi nhận lớp không khả thi và lý do; chỉ giữ lại nếu cần làm rõ quyết định thiết kế hoặc chứng minh một nhánh không thể đạt tới.
6. Nếu lớp được cho là phải tồn tại theo yêu cầu, chuyển điểm mâu thuẫn cho chủ sở hữu nghiệp vụ xác nhận.

Với quy tắc số học đơn giản, có thể kiểm tra bằng bất đẳng thức hoặc thử tìm một giá trị thỏa điều kiện. Với nhiều trường và ràng buộc, có thể dùng bộ giải ràng buộc hoặc công cụ sinh dữ liệu. Công cụ hỗ trợ tìm bằng chứng; người thiết kế vẫn phải xác nhận miền và điều kiện được mô hình hóa đúng.

## 4. Phát hiện các lớp giao nhau

### Giao nhau là gì?

Hai lớp giao nhau khi tồn tại ít nhất một giá trị thuộc cả hai lớp:

\[
E_i \cap E_j \ne \varnothing
\]

Trong một phân hoạch của cùng miền và cùng mục tiêu, các lớp cần đôi một rời nhau. Nếu một giá trị thuộc hai lớp có kỳ vọng khác nhau, người kiểm thử không biết phải áp dụng kết quả nào.

Ví dụ, với `age`:

- Lớp A: tuổi từ 18 đến 65.
- Lớp B: tuổi lớn hơn hoặc bằng 60.

Các giá trị từ 60 đến 65 thuộc cả A và B. Nếu A được xem là hợp lệ còn B được xem là không hợp lệ, phân lớp mâu thuẫn.

### Giao nhau không phải lúc nào cũng là lỗi nghiệp vụ

Các quy tắc nghiệp vụ có thể có nhiều điều kiện cùng đúng. Vấn đề nằm ở cách dùng chúng như các lớp tương đương loại trừ nhau.

Ví dụ, một giao dịch có thể vừa là “giao dịch giá trị lớn” vừa là “giao dịch quốc tế”. Đây là hai thuộc tính độc lập, không phải hai lớp loại trừ nhau của cùng một trường. Nếu kết quả phụ thuộc vào tổ hợp của hai thuộc tính, cần dùng bảng quyết định hoặc mô hình tổ hợp thay vì ép chúng thành một phân hoạch đơn.

Do đó, trước khi kết luận có lỗi giao nhau, hãy hỏi: các lớp này có được định nghĩa là các phần rời nhau của cùng một miền không, hay chúng là các chiều điều kiện độc lập?

### Ví dụ chia lại lớp giao nhau

Giả sử chính sách giảm phí được áp dụng cho khách hàng từ 18 đến 65 tuổi, bao gồm cả hai đầu mút. Một thiết kế sai có thể viết:

| Lớp | Điều kiện |
|---|---|
| A | `age >= 18` |
| B | `age <= 65` |
| C | `age < 18` |
| D | `age > 65` |

Giá trị từ 18 đến 65 thuộc cả A và B. A và B cũng không mô tả hai cách xử lý riêng biệt; chúng chỉ là hai nửa điều kiện tạo nên miền hợp lệ. Có thể sửa thành:

| Lớp | Điều kiện | Đại diện | Kỳ vọng |
|---|---|---:|---|
| A | `age < 18` | 17 | Không đủ điều kiện |
| B | `18 <= age <= 65` | 40 | Đủ điều kiện |
| C | `age > 65` | 66 | Không đủ điều kiện |

Ba lớp trên rời nhau và bao phủ toàn bộ miền số nguyên nếu miền đang xét là mọi số nguyên. Nếu miền thô còn bao gồm `null`, chuỗi, số thập phân hoặc giá trị không hữu hạn, cần bổ sung lớp tương ứng cho những kiểu đó.

### Giao nhau do thứ tự chuẩn hóa hoặc ưu tiên quy tắc

Đối với chuỗi, một giá trị có thể được phân loại khác nhau tùy bước xử lý. Ví dụ `" "` vừa là chuỗi không rỗng ở dạng thô, vừa trở thành chuỗi rỗng sau khi trim. Nếu quy tắc xác định trim trước khi xác thực, nó nên thuộc lớp “rỗng sau chuẩn hóa”. Nếu hệ thống xác thực trước khi trim, hành vi có thể khác.

Đối với nhiều điều kiện không hợp lệ, một đầu vào có thể đồng thời vi phạm nhiều quy tắc. Chẳng hạn một yêu cầu có tài khoản bị khóa và khóa học đã đóng. Điều đó không nhất thiết làm các phân hoạch của từng trường giao nhau; đó là một tổ hợp điều kiện. Cần xác định hệ thống phải trả lỗi nào, có trả nhiều lỗi hay có thứ tự ưu tiên. Nếu chưa có quy tắc, hãy ghi câu hỏi nghiệp vụ thay vì tự chọn kết quả.

### Cách xử lý lớp giao nhau

1. Chọn một giá trị cụ thể nằm trong phần giao để chứng minh giao nhau.
2. Xác định các lớp đang phân hoạch cùng một miền hay đang biểu diễn các chiều độc lập.
3. So sánh kỳ vọng của các lớp tại giá trị giao.
4. Nếu kỳ vọng khác nhau, chia lớp tại ranh giới phù hợp hoặc làm rõ điều kiện ưu tiên.
5. Nếu chúng là các chiều độc lập, giữ riêng từng chiều và dùng bảng quyết định, tổ hợp dữ liệu hoặc mô hình khác để kiểm tra kết hợp.
6. Tạo lại dữ liệu đại diện và kiểm tra các giá trị tại ranh giới mới.

Không nên giải quyết giao nhau chỉ bằng cách nói “lớp A được ưu tiên”. Thứ tự ưu tiên chỉ hợp lệ nếu đó là một phần của quy tắc được phê duyệt và được thể hiện trong kỳ vọng kiểm thử.

## 5. Phát hiện các lớp hoặc giá trị bị bỏ sót

### Bỏ sót là gì?

Một phần miền đầu vào bị bỏ sót khi giá trị thuộc miền cần kiểm thử nhưng không thuộc bất kỳ lớp nào:

\[
D \setminus \bigcup_i E_i \ne \varnothing
\]

Khi đó, phân hoạch chưa đầy đủ. Một test case được chọn từ các lớp hiện có không thể chứng minh hành vi cho phần miền chưa được mô tả.

Ví dụ, trường `rating` nhận số nguyên từ 1 đến 5. Thiết kế chỉ có:

- Lớp hợp lệ: từ 1 đến 5.
- Lớp không hợp lệ thấp: nhỏ hơn 1.

Thiết kế này bỏ sót các giá trị lớn hơn 5. Nếu hệ thống nhận `6`, chưa có lớp nào quy định kỳ vọng cho nó. Cần bổ sung lớp không hợp lệ cao.

### Những nguồn bỏ sót thường gặp

- Chỉ mô tả miền hợp lệ, quên các giá trị ngoài miền.
- Chỉ kiểm tra số nhỏ hơn biên, quên số lớn hơn biên.
- Quên `null`, trường không có mặt, chuỗi rỗng, chuỗi chỉ có khoảng trắng hoặc giá trị mặc định.
- Không xét kiểu dữ liệu sai, định dạng không hợp lệ hoặc cấu trúc lồng nhau.
- Bỏ qua giá trị đặc biệt như 0, số âm, số rất lớn, `NaN`, vô cực hoặc ký tự Unicode khi chúng thuộc miền nhận đầu vào.
- Bỏ qua trạng thái hiếm, trạng thái kết thúc hoặc sự kiện đến muộn.
- Chỉ xét từng trường riêng lẻ mà bỏ qua ràng buộc giữa các trường.
- Dùng danh sách lựa chọn nhưng quên giá trị mới hoặc giá trị cũ được giữ lại vì tương thích.
- Không xem xét khác biệt giữa dữ liệu thô và dữ liệu sau chuẩn hóa.

### Kiểm tra tính bao phủ bằng miền và phần bù

Hãy viết rõ miền đầu vào và hợp các lớp đã định nghĩa. Sau đó xem xét phần bù còn lại. Với miền số, có thể chia thành các khoảng và kiểm tra các khoảng liền kề; với danh sách trạng thái, đối chiếu mọi trạng thái trong hợp đồng; với chuỗi, xem xét kiểu, độ dài, định dạng và quy tắc chuẩn hóa.

Ví dụ với `rating` là số nguyên từ 1 đến 5, miền thô được xác định là mọi số nguyên:

| Lớp | Điều kiện | Đại diện | Kỳ vọng |
|---|---|---:|---|
| R1 | Số nguyên nhỏ hơn 1 | 0 | Từ chối |
| R2 | Số nguyên từ 1 đến 5 | 3 | Chấp nhận |
| R3 | Số nguyên lớn hơn 5 | 6 | Từ chối |

Ba lớp bao phủ mọi số nguyên. Nếu API còn nhận JSON `null`, chuỗi hoặc số thập phân, miền đầu vào rộng hơn và cần thêm các lớp kiểu dữ liệu tương ứng. Cụm “mọi đầu vào” phải được hiểu theo hợp đồng nhận dữ liệu, không chỉ theo miền nghiệp vụ mong muốn.

## 6. Ví dụ đầy đủ: phân lớp trường tuổi

Giả sử một chương trình chỉ chấp nhận người từ 18 đến 65 tuổi, tính cả hai đầu mút. API nhận giá trị `age` dưới dạng số nguyên JSON; trường có thể bị thiếu hoặc có giá trị `null`. Các kiểu khác và số nguyên ngoài miền bị từ chối.

### Phân hoạch được đề xuất

| ID lớp | Điều kiện trên đầu vào thô | Đại diện | Kỳ vọng |
|---|---|---|---|
| AGE-01 | Trường bị thiếu | Không gửi `age` | Từ chối vì thiếu trường |
| AGE-02 | `age = null` | `null` | Từ chối vì giá trị null |
| AGE-03 | Kiểu không phải số nguyên | `"20"`, `20.5`, `true` | Từ chối kiểu dữ liệu không hợp lệ theo hợp đồng |
| AGE-04 | Số nguyên nhỏ hơn 18 | 17 | Từ chối vì dưới tuổi tối thiểu |
| AGE-05 | Số nguyên từ 18 đến 65 | 40 | Chấp nhận |
| AGE-06 | Số nguyên lớn hơn 65 | 66 | Từ chối vì vượt tuổi tối đa |

Các lớp này rời nhau theo định nghĩa đầu vào thô và bao phủ các kiểu được nêu trong hợp đồng. Nếu hệ thống chấp nhận chuỗi số sau khi chuẩn hóa, AGE-03 cần được tách lại. Nếu số thập phân được làm tròn trước khi xác thực, phải xác định quy tắc đó và thiết kế lớp tương ứng. Nếu chuỗi, số thập phân và boolean tạo ra mã lỗi hoặc kết quả quan sát khác nhau, hãy chia AGE-03 thành các lớp riêng để giữ tính tương đương.

### Kiểm tra lớp rỗng

Thử thêm lớp ứng viên `18 <= age <= 17`. Không có số nguyên nào thỏa mãn, nên lớp này rỗng. Không cần tạo test case thực thi cho lớp đó; ghi nhận điều kiện mâu thuẫn và bỏ khỏi phân hoạch.

### Kiểm tra giao nhau

Nếu có lớp `age >= 18` và lớp `age <= 65`, các giá trị từ 18 đến 65 thuộc cả hai. Đây là giao nhau vì hai điều kiện không phải hai lớp riêng biệt. Hãy thay bằng ba lớp `age < 18`, `18 <= age <= 65` và `age > 65`.

### Kiểm tra bỏ sót

Nếu phân hoạch chỉ có `age < 18` và `18 <= age <= 65`, miền số nguyên lớn hơn 65 bị bỏ sót. Giá trị 66 là phản ví dụ giúp chứng minh phần thiếu. Bổ sung lớp `age > 65` để hoàn tất phân hoạch cho miền số nguyên.

## 7. Kiểm tra lớp giao nhau hoặc bị bỏ sót giữa nhiều trường

Với nhiều trường đầu vào, mỗi trường có thể có phân hoạch riêng. Khi kết hợp chúng, miền tổng thể là tích Descartes của các miền thành phần, sau đó có thể bị giới hạn bởi các ràng buộc nghiệp vụ.

Ví dụ một khoảng thời gian có `start_date` và `end_date`. Mỗi ngày riêng lẻ có thể hợp lệ, nhưng cặp ngày còn phải thỏa `end_date >= start_date`.

Các chiều cần phân biệt:

- Phân lớp riêng của `start_date`.
- Phân lớp riêng của `end_date`.
- Quan hệ giữa hai ngày.

Nếu chỉ kiểm tra từng trường độc lập, có thể bỏ sót cặp ngày kết thúc trước ngày bắt đầu. Nếu cố gộp tất cả điều kiện vào một danh sách lớp duy nhất, số lớp có thể trở nên khó đọc và dễ giao nhau.

Một cách tổ chức rõ ràng là giữ các lớp của từng trường, sau đó mô tả quan hệ liên trường bằng bảng quyết định hoặc các lớp quan hệ:

| Lớp quan hệ | Điều kiện | Kỳ vọng |
|---|---|---|
| DATE-REL-01 | `end_date < start_date` | Từ chối |
| DATE-REL-02 | `end_date = start_date` | Chấp nhận nếu quy tắc cho phép khoảng cùng ngày |
| DATE-REL-03 | `end_date > start_date` | Chấp nhận |

Điều kiện “khoảng cùng ngày có hợp lệ hay không” phải lấy từ quy tắc nghiệp vụ. Không nên tự suy diễn rằng khoảng thời gian phải có độ dài dương.

Với nhiều điều kiện độc lập, một test case có thể thuộc một lớp của mỗi trường cùng lúc. Đó là tổ hợp các chiều, không phải lỗi giao nhau trong phân hoạch của từng trường. Nếu các tổ hợp tạo ra kết quả khác nhau, hãy dùng bảng quyết định hoặc chiến lược bao phủ tổ hợp phù hợp.

## 8. Dùng kỹ thuật hệ thống để rà soát phân hoạch

### Bảng miền và phần bù

Với dữ liệu số hoặc khoảng, sắp xếp các lớp theo thứ tự và kiểm tra khoảng trống, điểm giao và điểm đầu/cuối. Viết điều kiện bằng ký hiệu rõ ràng (`<`, `<=`, `>`, `>=`) thay vì chỉ ghi “thấp”, “trung bình” hoặc “cao”.

### Bảng quyết định

Khi một kết quả phụ thuộc vào nhiều điều kiện, bảng quyết định giúp nhận ra tổ hợp chưa được xét. Phân lớp của từng trường vẫn cần rõ ràng; bảng quyết định kết hợp chúng thành các quy tắc. Các tổ hợp không thể xảy ra nên được đánh dấu và giải thích, không âm thầm bỏ qua.

### Kiểm tra ràng buộc và sinh dữ liệu

Với các miền có nhiều điều kiện, có thể biểu diễn lớp dưới dạng ràng buộc rồi tìm một giá trị đại diện. Nếu không tìm thấy giá trị, kiểm tra xem lớp có thực sự rỗng hay công cụ thiếu thông tin về miền. Nếu tìm thấy một giá trị thuộc hai lớp, đó là bằng chứng giao nhau cần xem xét.

### Rà soát với chủ sở hữu nghiệp vụ

Người kiểm thử có thể chứng minh rằng hai điều kiện mâu thuẫn về mặt logic, nhưng không thể tự quyết định một chính sách chưa rõ. Hãy dùng các giá trị phản ví dụ để hỏi cụ thể: “Tuổi 65 thuộc nhóm nào?”, “Ngày kết thúc đúng bằng ngày bắt đầu có được chấp nhận không?”, “Chuỗi chỉ có khoảng trắng được xem là thiếu hay sai định dạng?”. Câu hỏi có dữ liệu cụ thể thường dễ nhận được quyết định chính xác hơn.

## 9. Chọn dữ liệu đại diện sau khi phân hoạch

Chỉ chọn dữ liệu đại diện sau khi đã kiểm tra phân hoạch. Một giá trị đại diện phải:

- Nằm trong lớp đã chỉ định.
- Có thể tạo được trong lớp kiểm thử tương ứng.
- Không đồng thời thuộc một lớp khác của cùng phân hoạch.
- Làm rõ kỳ vọng của lớp và có thể quan sát kết quả.
- Có thể tái tạo hoặc truy vết tới fixture và cấu hình.

Với lớp số, có thể chọn một giá trị ở giữa khoảng để đại diện, sau đó dùng phân tích giá trị biên cho các điểm sát giới hạn. Với lớp chuỗi, chọn giá trị có định dạng rõ ràng và tránh vô tình rơi vào một lớp khác do trim, chữ hoa/thường hoặc ký tự Unicode. Với lớp trạng thái, chuẩn bị một thực thể có trạng thái xác định và xác minh trạng thái trước thao tác.

Không cần một giá trị cho mọi phần tử trong lớp. Mục tiêu là chọn một hoặc một số đại diện có lý do, không phải chứng minh mọi giá trị đều đã chạy. Nếu lớp lớn nhưng chứa nhiều quy tắc xử lý khác nhau, hãy chia nhỏ trước khi chọn đại diện.

## 10. Tác động đến kết quả mong đợi và truy vết

Mỗi lớp cần có kỳ vọng tương ứng. Nếu lớp bị giao nhau, một đầu vào có thể dẫn đến hai kỳ vọng mâu thuẫn. Nếu lớp bị bỏ sót, không có kỳ vọng nào được định nghĩa cho giá trị đó. Nếu lớp rỗng, không có test data thực thi để kiểm chứng.

Một bảng truy vết có thể lưu:

| Trường | Nội dung |
|---|---|
| Requirement ID | Yêu cầu hoặc quy tắc nguồn |
| Partition ID | Mã lớp tương đương |
| Điều kiện lớp | Biểu thức hoặc mô tả miền chính xác |
| Trạng thái rà soát | Không rỗng, rời nhau, được bao phủ hoặc cần làm rõ |
| Lý do / bằng chứng | Giá trị đại diện, phản ví dụ giao nhau hoặc khoảng bị bỏ sót |
| Concrete test case | ID test case cụ thể sử dụng lớp |
| Expected result | Kết quả mong đợi cho lớp |
| Risk | Tác động nếu lớp bị xử lý sai |

Ví dụ, nếu `AGE-06` mô tả tuổi trên 65, nó cần liên kết tới yêu cầu giới hạn tuổi, một test case cụ thể như tuổi 66 và kỳ vọng từ chối. Khi giới hạn thay đổi, nhóm có thể xác định lớp và test case nào cần sửa.

## 11. Sai lầm thường gặp

- **Không xác định miền đầu vào:** phân lớp chỉ bao phủ các giá trị nhóm nghĩ đến, không bao phủ hợp đồng thực tế.
- **Dùng lớp rỗng như một test case:** không có giá trị nào để chạy nên test case không thể thực thi.
- **Nhầm lớp chưa có dữ liệu với lớp rỗng:** thiếu fixture không chứng minh lớp không tồn tại.
- **Định nghĩa lớp giao nhau với kỳ vọng khác nhau:** một giá trị có thể vừa hợp lệ vừa không hợp lệ tùy cách đọc.
- **Dùng các điều kiện nửa miền làm lớp:** `age >= 18` và `age <= 65` không phải hai lớp rời nhau.
- **Quên phần bù:** có lớp thấp và lớp hợp lệ nhưng thiếu lớp cao.
- **Gộp mọi đầu vào sai thành một lớp:** lỗi kiểu, thiếu trường, ngoài biên và sai định dạng có thể có cách xử lý khác nhau.
- **Bỏ qua bước chuẩn hóa:** cùng một chuỗi có thể thuộc lớp khác nhau trước và sau trim hoặc chuyển chữ hoa/thường.
- **Nhầm các chiều độc lập với lớp giao nhau:** trạng thái tài khoản và trạng thái khóa học có thể cùng đúng; cần mô hình hóa tổ hợp thay vì ép chúng loại trừ nhau.
- **Không ghi lại giả định:** khi quy tắc đổi, nhóm không biết vì sao lớp được định nghĩa như hiện tại.

## 12. Quy trình rà soát lớp rỗng, giao nhau và bị bỏ sót

1. **Xác định miền:** ghi rõ kiểu dữ liệu, nguồn đầu vào, bước chuẩn hóa và ràng buộc nghiệp vụ.
2. **Liệt kê lớp ứng viên:** bao gồm lớp hợp lệ, không hợp lệ và các giá trị đặc biệt thuộc miền nhận đầu vào.
3. **Viết điều kiện chính xác:** dùng khoảng, danh sách, biểu thức hoặc điều kiện trạng thái có thể đánh giá.
4. **Kiểm tra lớp rỗng:** tìm ít nhất một giá trị thỏa từng lớp; nếu không có, ghi nguyên nhân và xác minh giả định.
5. **Kiểm tra giao nhau:** tìm giao của từng cặp lớp thuộc cùng phân hoạch; dùng giá trị cụ thể làm phản ví dụ nếu giao khác rỗng.
6. **Kiểm tra bao phủ:** xem phần bù của hợp các lớp; tìm giá trị thuộc miền nhưng chưa được phân loại.
7. **Kiểm tra tính tương đương:** xác nhận các giá trị trong cùng lớp có cùng hành vi và cùng kiểu kết quả mong đợi.
8. **Tách các chiều độc lập:** dùng bảng quyết định hoặc mô hình phù hợp khi hành vi phụ thuộc vào nhiều trường.
9. **Chọn đại diện và tạo test case cụ thể:** ghi tiền điều kiện, dữ liệu, thao tác, kết quả và bằng chứng.
10. **Duy trì truy vết:** cập nhật phân hoạch khi yêu cầu, kiểu dữ liệu hoặc quy tắc chuẩn hóa thay đổi.

### Mẫu bảng rà soát phân lớp

| ID lớp | Điều kiện lớp | Có giá trị? | Giao với lớp khác? | Có phần miền bị bỏ ngoài? | Đại diện | Kết quả mong đợi |
|---|---|---|---|---|---|---|
| P-01 | Biểu thức điều kiện chính xác | Có / Không | Cặp lớp và giá trị giao | Khoảng hoặc giá trị chưa phủ | Giá trị cụ thể | Kỳ vọng đã xác nhận |

Khi hoàn tất rà soát, mỗi lớp được giữ lại cần có điều kiện rõ, có thể tìm được giá trị đại diện và có kết quả mong đợi. Các lớp rỗng phải được giải thích; lớp giao nhau phải được tách hoặc mô hình hóa lại; phần miền bị bỏ sót phải được bổ sung. Đây là cơ sở để tạo test case có độ bao phủ có ý nghĩa và có thể truy vết về quy tắc nghiệp vụ.

## 13. Tự kiểm tra chất lượng phân hoạch

Trước khi chuyển các lớp sang thiết kế test case, hãy xác nhận:

- Miền đầu vào thô và miền sau chuẩn hóa đã được phân biệt rõ.
- Mỗi lớp có ít nhất một giá trị hợp lệ theo miền đang xét, hoặc được ghi nhận rõ là lớp không khả thi.
- Các lớp thuộc cùng một phân hoạch không giao nhau.
- Hợp các lớp bao phủ toàn bộ miền đầu vào cần kiểm tra.
- Mỗi lớp phản ánh một cách xử lý tương đương và có oracle phù hợp.
- Các giá trị thiếu, `null`, sai kiểu, biên và giá trị đặc biệt đã được xem xét khi thuộc hợp đồng.
- Ràng buộc giữa các trường được mô hình hóa riêng khi cần.
- Các lớp chưa có dữ liệu mẫu không bị nhầm với lớp rỗng.
- Mọi giả định và điểm chưa rõ đều có người hoặc nguồn xác nhận.
- Mỗi lớp có liên kết tới test case cụ thể, kết quả mong đợi và bằng chứng thực thi.

Phân hoạch tốt không chỉ chia dữ liệu thành các nhóm dễ gọi tên. Nó tạo ra các nhóm không mâu thuẫn, không bỏ sót miền cần kiểm tra và có hành vi đủ giống nhau để chọn đại diện. Việc rà soát lớp rỗng, giao nhau và bị bỏ sót là bước cần thiết để bảo đảm các test case được suy ra từ phân lớp thật sự có thể thực thi và đem lại độ bao phủ đáng tin cậy.
