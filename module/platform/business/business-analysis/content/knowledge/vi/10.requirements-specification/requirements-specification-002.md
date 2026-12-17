# Diễn đạt điều kiện, hành vi, kết quả và trường hợp ngoại lệ

“Hệ thống xử lý đúng phiếu” có thể được hiểu theo nhiều cách. Người thực hiện cần biết phiếu nào được xử lý, khi nào bắt đầu, kiểm tra gì trước, kết quả nào được tạo và khi không đủ điều kiện thì việc gì phải dừng. Người nghiệm thu cần cùng một cách hiểu để đối chiếu giải pháp.

Đặc tả rõ nối **điều kiện**, **sự kiện kích hoạt**, **hành vi**, **kết quả** và **ngoại lệ** thành một phát biểu có thể quan sát hoặc kiểm tra. Không cần dùng một mẫu câu cứng cho mọi yêu cầu, nhưng không được bỏ những phần quyết định ý nghĩa nghiệp vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tiền điều kiện, sự kiện kích hoạt và điều kiện cần được kiểm tra.
- Viết hành vi bằng động từ cụ thể cùng kết quả quan sát được.
- Đặc tả nhánh không hợp lệ, thiếu đầu vào và lỗi xử lý mà không tự thêm chính sách.
- Giữ đúng thứ tự và điều kiện biên khi chuyển quy tắc thành yêu cầu.
- Dùng ví dụ đối chiếu để phát hiện mơ hồ và kiểm tra độ đầy đủ của đặc tả.

## 1. Năm thành phần của một hành vi rõ

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Điều kiện và bối cảnh | Trong phạm vi, trạng thái và dữ liệu nào? | Phiếu đang được gửi để kiểm tra và phân cấp trong luồng đã xác định. |
| Sự kiện kích hoạt | Điều gì khiến hành vi được thực hiện? | Giải pháp nhận yêu cầu gửi phiếu. |
| Hành vi | Chủ thể phải làm gì, theo thứ tự hoặc quy tắc nào? | Kiểm tra số tiền, sau đó chứng từ, rồi mới chọn cấp khi đủ điều kiện. |
| Kết quả | Điều gì phải quan sát được hoặc được giữ nguyên? | Có cấp phân công đúng, hoặc có kết quả lỗi/trả bổ sung và chưa tạo phân công. |
| Ngoại lệ | Nếu một điều kiện không đạt hoặc xử lý không thể tiếp tục thì sao? | Số tiền không hợp lệ thì dừng trước kiểm tra tiếp; thiếu chứng từ thì trả bổ sung trước chọn cấp. |

Không nhất thiết viết đủ năm nhãn trong mọi câu. Có thể đặt bối cảnh dùng chung ở đầu nhóm yêu cầu, dùng bảng quyết định cho các nhánh, rồi viết tiêu chí theo từng ví dụ. Điều quan trọng là người đọc biết phần nào áp dụng và không phải tự đoán.

Một khung phát biểu:

```text
Trong [bối cảnh và phạm vi],
khi [sự kiện kích hoạt],
[giải pháp hoặc vai trò] phải [hành vi cụ thể]
theo [điều kiện/quy tắc/thứ tự],
để tạo hoặc giữ [kết quả quan sát được].
Nếu [điều kiện không đạt/ngoại lệ],
thì [hành vi thay thế, kết quả và việc không được phát sinh].
```

Khung không thay phân tích. Một câu dài có đủ các từ “khi”, “nếu”, “thì” vẫn có thể sai quy tắc hoặc thiếu trường hợp quan trọng.

## 2. Đừng biến điều kiện phải kiểm tra thành tiền điều kiện ngầm

Tiền điều kiện mô tả trạng thái được giả định đã có trước khi một hành vi bắt đầu. Điều kiện kiểm tra là thứ giải pháp phải đánh giá trong hành vi đang đặc tả. Nhầm hai loại có thể làm nhánh lỗi biến mất.

Ví dụ:

> “Tiền điều kiện: số tiền hợp lệ, đủ chứng từ. Khi gửi phiếu, hệ thống phân cấp.”

Phát biểu này có thể phù hợp cho một thành phần chỉ nhận phiếu đã được kiểm tra bởi bước khác có trách nhiệm rõ. Nhưng nếu nó là toàn bộ đặc tả tiếp nhận, nhóm chưa có hành vi xử lý số tiền sai hoặc chứng từ thiếu. Không được giả định người dùng luôn gửi đúng để tránh viết kiểm tra.

Cần hỏi:

- Ai bảo đảm tiền điều kiện và có bằng chứng gì?
- Kênh nào có thể đi vào hành vi, có bỏ qua bước trước không?
- Nếu điều kiện không đúng, thành phần nào phải phát hiện và phản hồi?
- Phạm vi yêu cầu đang nói về toàn luồng hay chỉ một bước bên trong?

Cũng cần phân biệt điều kiện kiểm tra với quyền quyết định nghiệp vụ. Phần mềm có thể kiểm tra biểu diễn số tiền và phân cấp theo quy tắc; điều đó không tự cho nó quyền chấp thuận nội dung chi.

## 3. Viết hành vi bằng động từ cụ thể

Các từ “xử lý”, “quản lý”, “hỗ trợ”, “phù hợp” thường cần được giải thích. Chọn động từ giúp hình dung điều xảy ra: kiểm tra, trả kết quả, tạo phân công, ngăn tiếp tục, ghi nhận, liên kết, tra cứu hoặc giữ lịch sử.

| Phát biểu mơ hồ | Nội dung cần làm rõ |
|---|---|
| Hệ thống xử lý phiếu thiếu. | Thiếu trường nào, ai xác nhận, kết quả trả cho ai, có tạo phân công không? |
| Hệ thống báo lỗi phù hợp. | Lỗi nào, lúc nào, người nhận cần biết điều gì để tiếp tục? |
| Hệ thống tự động duyệt. | Tự kiểm tra, phân công, bắt đầu xem xét hay chấp thuận khoản chi? |
| Hệ thống xử lý gửi lại. | Nhận diện bằng mã gì, dùng lại kết quả hay tạo xử lý mới, khi nào cần xác minh? |
| Hệ thống ghi nhận đầy đủ. | Ghi sự kiện và dữ liệu nào, ở thời điểm nào, dùng cho đối chiếu gì? |

Không cần chốt mọi chi tiết giao diện khi đặc tả hành vi. Ví dụ, có thể yêu cầu người dùng biết số tiền không hợp lệ mà chưa quy định chính xác màu hoặc câu chữ, nếu những chi tiết đó chưa cần cho quyết định. Tuy nhiên, cần đủ ý nghĩa để không chỉ hiện một thông báo chung “có lỗi” mà người dùng không biết bước tiếp theo.

### Hành vi âm cũng cần cụ thể

“Không được phân sai” quá rộng nếu không biết điều kiện. “Phiếu số tiền nguyên dương nhưng thiếu chứng từ phải được trả bổ sung, không phát sinh phân công cho cấp duyệt” cho biết điều bị ngăn cùng tình huống.

Kết quả không thay đổi tiền hoặc trạng thái có thể là điều quan trọng. Không có bản ghi mới trên màn hình chưa tự chứng minh không có xử lý phía sau; cách kiểm chứng cần phù hợp với điều đang khẳng định.

## 4. Giữ thứ tự khi thứ tự có ý nghĩa

Một nhóm quy tắc có thể đúng từng dòng nhưng sai khi ghép. Nếu chọn cấp trước rồi mới kiểm tra chứng từ, phiếu chưa đủ điều kiện đã bị đưa đến người duyệt. Nếu tự làm tròn trước khi kiểm tra số nguyên, dữ liệu không hợp lệ có thể bị biến thành hợp lệ.

Cần nói rõ thứ tự bằng một trong các cách:

- Diễn đạt tuần tự trong yêu cầu.
- Bảng có các điều kiện loại trừ nhau và hành vi tương ứng.
- Quy trình thể hiện điểm kiểm tra cùng đường đi.
- Tập yêu cầu liên kết điều kiện trước/sau rõ ràng.

Không dùng thứ tự hàng trong một bảng như quy tắc ngầm nếu bảng không nói cách áp dụng. Nếu việc chọn dòng đầu phù hợp là cần thiết, phải nêu cơ chế đó; nếu các dòng đã loại trừ nhau, vẫn kiểm tra bao phủ và điều kiện biên.

### Khi hai điều kiện cùng không đạt

Tạo một ví dụ có chủ đích để kiểm tra ưu tiên. Trong luồng duyệt phiếu của bài, số tiền 0 và thiếu chứng từ phải bị xác định không hợp lệ ở bước số tiền trước, chưa chọn cấp. Không để người thực hiện tự chọn loại lỗi muốn báo trong khi quy tắc đã nêu thứ tự.

Điều này không tự quy định hệ thống có thể hiển thị thêm bao nhiêu thông tin hỗ trợ. Nếu muốn gom nhiều lỗi trong một phản hồi, cần phân tích hành vi đó có giữ thứ tự, kết quả và điều bị ngăn theo căn cứ hay không. Không tự thêm cơ chế tổng hợp lỗi ngoài dữ kiện.

## 5. Đặc tả ngoại lệ mà không bịa chính sách

Ngoại lệ có thể là một nhánh nghiệp vụ dự kiến hoặc một tình huống khiến xử lý không thể tiếp tục. Cần biết căn cứ của từng nhánh.

| Loại | Ví dụ | Cách đặc tả |
|---|---|---|
| Đầu vào không hợp lệ | Số tiền 0, âm hoặc có phần lẻ trong yêu cầu số nguyên dương. | Nêu điều kiện, phản hồi và việc chưa được phát sinh. |
| Thiếu điều kiện nghiệp vụ | Tiền hợp lệ nhưng thiếu chứng từ. | Nêu trả bổ sung trước phân cấp, người nhận cùng phần cần làm rõ. |
| Trường hợp biên | Đúng 20 triệu đồng. | Dùng dấu so sánh rõ và ví dụ chính xác. |
| Kết quả xử lý chưa rõ | Gọi hoàn tiền không nhận phản hồi. | Không đồng nhất chưa rõ với thất bại; làm rõ nguồn tra cứu/đối soát cùng quyền xử lý. |
| Lỗi dữ liệu/tích hợp | Cùng mã sự kiện nhưng nội dung xung đột. | Nêu nhu cầu phát hiện và chuyển xử lý; chính sách chọn nguồn cần được xác nhận. |
| Điều chưa được quy định | Người duyệt vắng, chứng từ mới hoặc sửa tiền sau phân. | Ghi câu hỏi, nguồn/thẩm quyền và tác động; chưa tự tạo cách xử lý. |

“Xử lý như bình thường nếu lỗi” hoặc “cho quản trị viên quyết định” thường còn quá mơ hồ. Cần biết trạng thái, dữ liệu được giữ, khả năng tiếp tục và quyền thật. Chưa biết thì để mở có trách nhiệm, không viết một kết quả giả cho đủ mẫu.

Không dùng ngoại lệ để cấp quyền mới. Nếu không có ủy quyền trong dữ kiện, “giám đốc bận” không tự cho phép trưởng bộ phận duyệt khoản thuộc giám đốc.

## 6. Đặc tả hoàn chỉnh cho luồng duyệt phiếu

### 6.1. Căn cứ giả lập

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

“Có số tiền hợp lệ” chỉ xác nhận điều kiện tiền, chưa đồng nghĩa “đủ điều kiện phân cấp”. Trong bài, đủ điều kiện phân cấp phải có cả số tiền nguyên dương và đủ chứng từ.

### 6.2. Tập yêu cầu hành vi minh họa

| Mã | Điều kiện và hành vi | Kết quả cần giữ |
|---|---|---|
| SPEC-01 | Khi nhận yêu cầu gửi phiếu, kiểm tra số tiền có phải số nguyên dương trước các bước chứng từ và phân cấp. | Nếu không đạt, trả kết quả số tiền không hợp lệ và chưa tạo phân công. Không tự làm tròn/đổi giá trị để cho qua. |
| SPEC-02 | Nếu số tiền nguyên dương, kiểm tra tình trạng đủ chứng từ theo căn cứ được xác nhận. | Nếu thiếu, trả phiếu để bổ sung trước khi chọn cấp, chưa tạo phân công. |
| SPEC-03 | Chỉ khi SPEC-01 và điều kiện chứng từ đạt, chọn cấp theo số tiền. | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc. |
| SPEC-04 | Khi tạo phân công đầu tiên trong phạm vi đo, ghi dữ liệu đủ để liên kết phiếu, điều kiện tại thời điểm phân, cấp phân đầu và thời điểm giao. | Có dấu vết đối chiếu đúng phiếu; sửa phân công sau đó không xóa thông tin lần đầu cần cho chỉ số. |
| SPEC-05 | Ghi nhận mốc bắt đầu xem xét từ nguồn/sự kiện đúng ý nghĩa đã được xác nhận. | Có thể tính chờ và phát hiện thiếu mốc; không thay bằng thời điểm có quyết định hoặc mở danh sách tùy ý. |

SPEC-04, SPEC-05 là hành vi dẫn xuất từ nhu cầu đo và cần được đặc tả dữ liệu, nguồn, quyền cùng cách lưu phù hợp. Bảng không tự quyết tên trường, kiến trúc hoặc thời hạn lưu của tổ chức thật.

Các điểm chưa được dữ kiện xác định gồm danh mục chứng từ từng loại, hành vi gửi lại sau bổ sung, sửa tiền sau phân, ủy quyền khi vắng và kênh lỗi kỹ thuật. BA phải ghi câu hỏi, tác động và người cần xác nhận trước khi phần tương ứng được thực hiện.

### 6.3. Định nghĩa kết quả đo

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Phiếu đủ điều kiện có số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu, sửa lại không xóa sai ban đầu. Nếu mẫu số bằng 0, tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là một khoảng trống dữ liệu khác. Thời gian chuẩn bị/bổ sung nằm ngoài phép đo hàng đợi này; cần định nghĩa thêm nếu mục tiêu liên quan toàn bộ hành trình.

Yêu cầu ghi và tính dữ liệu là đầu ra giải pháp. Mong muốn giảm thời gian chờ hoặc tỷ lệ sai cấp là kết quả vận hành phải đo sau sử dụng, chịu ảnh hưởng cả tải và cách làm. Không ghi một yêu cầu phân cấp rồi cam kết tự động đạt mọi chỉ số nghiệp vụ.

## 7. Kiểm tra câu chữ bằng ví dụ biên

| Số tiền | Chứng từ | Kết quả đúng |
|---:|---|---|
| `0` | Đủ | Tiền không hợp lệ, chưa chọn cấp. |
| `-1000000` | Đủ | Tiền không hợp lệ, chưa chọn cấp. |
| `1000.5` | Đủ | Không phải số nguyên, không hợp lệ, chưa chọn cấp. |
| `0` | Thiếu | Kiểm tra số tiền trước, báo không hợp lệ, chưa chọn cấp. |
| `25000000` | Thiếu | Tiền hợp lệ nhưng trả bổ sung trước chọn cấp. |
| `19999999` | Đủ | Phân trưởng bộ phận. |
| `20000000` | Đủ | Phân giám đốc. |
| `25000000` | Đủ | Phân giám đốc. |
| `1` | Đủ | Số nguyên dương dưới ngưỡng, phân trưởng bộ phận. |

Dấu chấm ở `1000.5` là phần thập phân. Bài dùng giá trị số, chưa đặc tả cách phân tích chuỗi nhập có dấu phân cách khác nhau. Không tự thêm mức tiền tối thiểu lớn hơn một đồng khi nguồn chưa có.

Ví dụ hỗ trợ phát hiện cách hiểu sai, chưa thay quy tắc tổng quát. Chỉ thử 19.999.999 và 20.000.000 chưa chứng minh mọi đầu vào khác được xử lý đúng; cần phạm vi kiểm tra phù hợp. Cũng không dùng một kết quả thảo luận đáp án làm bằng chứng phần mềm đã chạy đúng.

## 8. Hai ví dụ độc lập về kết quả không được làm sai

### Hoàn tiền gửi trùng

Đơn hàng giả lập **900.000 đồng** có hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả sử cả hai yêu cầu độc lập đã hoàn thành công, bản gửi lại không tạo khoản hoàn mới.

Một yêu cầu hành vi có thể viết:

> Khi nhận lại bản gửi của cùng yêu cầu hoàn 200.000 đồng đã được nhận diện trong phạm vi này, giải pháp không được tạo thêm khoản hoàn cho yêu cầu đó. Tổng hoàn thành công của hai yêu cầu vẫn là 500.000 đồng; phần giá trị đơn hàng chưa hoàn là 400.000 đồng.

Cần làm rõ định danh, phạm vi duy nhất, kết quả chưa rõ, gửi đồng thời và dữ liệu xung đột trong đặc tả thật. Không chỉ viết “chống trùng tốt”; không khử trùng theo số tiền, vì hai yêu cầu độc lập có thể cùng giá trị. Không dùng ba lần gửi để cộng thành 700.000 đồng.

### Sự kiện API giao hàng

Dữ kiện yêu cầu đối soát theo **mã vận đơn và mã sự kiện** khi sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc. Kết quả phải giữ là không đếm một sự kiện gửi lại thành sự kiện nghiệp vụ mới, không lùi trạng thái chỉ vì sự kiện cũ đến sau và không tự bịa sự kiện thiếu.

Cần nêu nguồn thời điểm xảy ra/nhận, nguồn tham chiếu và quyền xử lý sai lệch. Nếu chưa có danh sách kỳ vọng hoặc bằng chứng từ nguồn được xác nhận, chưa biết chính xác sự kiện nào thất lạc chỉ từ một chuỗi thông báo chưa đủ bước. Ghi câu hỏi mở thay vì tạo dữ liệu theo phỏng đoán.

Hai bối cảnh này dùng cách đặc tả tương tự nhưng giữ quy tắc riêng, không cộng số liệu hoặc áp ngưỡng duyệt phiếu sang hoàn tiền/giao hàng.

## 9. Bài thực hành: sửa một đặc tả có vẻ ngắn gọn

### Đề bài

Dùng nguyên dữ kiện duyệt phiếu mục 6. Nhóm viết bản nháp:

```text
A. Tiền điều kiện: người dùng luôn nhập đúng và đủ giấy.
B. Khi bấm gửi, hệ thống chọn người duyệt rồi báo nếu thiếu chứng từ.
C. Số tiền lẻ được làm tròn; 0 đồng đổi thành 1 đồng để không gián đoạn.
D. Trưởng bộ phận xử lý đến 20 triệu, giám đốc xử lý trên 20 triệu.
E. Nếu người duyệt bận, hệ thống tự chọn bất kỳ người còn trống.
F. Mọi lỗi xử lý như bình thường và không làm ảnh hưởng trải nghiệm.
G. Chỉ lưu cấp cuối và thời điểm quyết định là đủ tính chờ/sai cấp.
H. Hệ thống tự duyệt, trả thông báo thành công nên khoản chi đã được chấp thuận.
```

Những điểm không có căn cứ trong dữ kiện không được tự điền chính sách thay thế. Bộ ca giả lập để kiểm tra đặc tả:

| Mã | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| C1 | `0` | Thiếu |
| C2 | `1000.5` | Đủ |
| C3 | `25000000` | Thiếu |
| C4 | `19999999` | Đủ |
| C5 | `20000000` | Đủ |
| C6 | `1` | Đủ |

Thực hiện:

1. Chỉ ra lỗi hoặc khoảng trống A–H; phân biệt điều đã có đáp án theo nguồn với điều phải hỏi thêm.
2. Viết lại nhóm yêu cầu theo điều kiện, sự kiện, hành vi, kết quả và ngoại lệ, giữ đúng thứ tự.
3. Xác định kết quả đúng cho C1–C6; ghi rõ điều không được phát sinh.
4. Viết ba câu hỏi mở về ủy quyền, lỗi kỹ thuật hoặc gửi lại sau bổ sung; nêu người/nguồn cần xác nhận thay vì tự đưa đáp án.
5. Nêu dữ liệu cần có để tính thời gian chờ và sai cấp; giải thích vì sao G chưa đủ.
6. Viết một tiêu chí kiểm tra cho trường hợp gửi lại yêu cầu hoàn 200.000 đồng ở mục 8, không tạo khoản hoàn thứ ba.

Hãy tự sửa đặc tả trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Lỗi và điều chưa biết**

A né điều kiện đầu vào của toàn luồng bằng tiền điều kiện chưa có cơ chế bảo đảm; cần đặc tả nhánh không hợp lệ/thiếu. B đảo thứ tự, tạo phân công trước khi đủ chứng từ. C tự thay dữ liệu và trái điều kiện số nguyên dương. D sai tại đúng 20 triệu. H đánh đồng phân công/thông báo với quyền chấp thuận chưa được giao.

E thiếu nguồn ủy quyền và tiêu chí chọn người; không được tự chọn bất kỳ ai. F mơ hồ về loại lỗi, trạng thái, phản hồi và cách tiếp tục; phải làm rõ từng tình huống liên quan. G thiếu cấp phân đầu cùng mốc bắt đầu xem xét đúng nghĩa, nên không đáp ứng hai phép đo đã định nghĩa.

B, C, D có hành vi đúng rõ từ căn cứ; E, các loại lỗi cụ thể ở F và gửi lại sau bổ sung cần nguồn xác nhận thêm. Không nên dùng câu chung “theo quy định” nếu chưa chỉ ra nguồn cùng phần còn thiếu.

**2. Nhóm yêu cầu sửa**

Khi nhận yêu cầu gửi phiếu trong phạm vi, kiểm tra số tiền nguyên dương trước. Nếu không đạt, trả kết quả không hợp lệ và chưa phân cấp, không tự đổi/làm tròn. Nếu tiền hợp lệ, kiểm tra chứng từ; thiếu thì trả bổ sung trước chọn cấp, không tạo phân công. Chỉ khi đủ cả hai điều kiện mới phân trưởng bộ phận cho dưới 20 triệu, giám đốc cho từ 20 triệu.

Ghi dữ liệu lần phân đầu, điều kiện tương ứng và mốc giao; ghi mốc bắt đầu xem xét theo nguồn được xác nhận để phục vụ đo. Nêu rõ phạm vi là phân công cho người có thẩm quyền, chưa tự chấp thuận khoản chi. Ghi các câu hỏi chưa có căn cứ thành việc mở, không biến chúng thành hành vi được phép.

Có thể tách thành các mã như SPEC-01–05 để kiểm tra và quản lý thay đổi; không cần một câu bao hết mọi nhánh. Mỗi đoạn vẫn phải giữ điều kiện với kết quả của nó.

**3. Kết quả các ca**

| Ca | Kết quả đúng |
|---|---|
| C1 | Số tiền 0 không hợp lệ, kiểm tra tiền trước; chưa chọn cấp, không chỉ trả thiếu chứng từ. |
| C2 | Có phần lẻ nên không phải số nguyên; báo không hợp lệ, không làm tròn và chưa chọn cấp. |
| C3 | Tiền hợp lệ nhưng thiếu chứng từ; trả bổ sung trước chọn cấp, chưa giao giám đốc. |
| C4 | Đủ điều kiện, dưới ngưỡng; phân trưởng bộ phận. |
| C5 | Đủ điều kiện, đúng ngưỡng; phân giám đốc. |
| C6 | Một đồng là số nguyên dương dưới ngưỡng; phân trưởng bộ phận trong dữ kiện bài. |

C6 không cho phép kết luận mọi tổ chức phải xử lý khoản một đồng; nó chỉ kiểm tra việc không tự thêm mức tối thiểu ngoài nguồn của tình huống.

**4. Câu hỏi mở có trách nhiệm**

Có thể hỏi chủ quy trình: có ủy quyền khi người duyệt vắng trong phạm vi thật không, nguồn và giới hạn là gì; hỏi nhóm hệ thống cùng nghiệp vụ: nếu không tạo được phân công, trạng thái/kết quả nào được giữ và ai xử lý; hỏi chủ quy trình cùng chủ dữ liệu: sau bổ sung hoặc sửa tiền, dùng cùng mã/phiên bản và kiểm tra lại các điều kiện thế nào, cách đếm vòng ra sao.

Những câu hỏi cần tác động, người phụ trách theo dõi và mốc trước quyết định liên quan. Không có câu trả lời không có nghĩa được phép chọn ngẫu nhiên hoặc bỏ kiểm tra.

**5. Dữ liệu cho phép đo**

Cần mã phiếu, số tiền và chứng từ ở thời điểm phân đầu, cấp phân đầu, mốc giao vào hàng đợi và bắt đầu xem xét đúng nghĩa, kỳ/phạm vi cùng nguồn. Giữ lịch sử liên quan để phân sai rồi sửa vẫn được tính đúng theo quy ước.

G chỉ có cấp cuối có thể che lỗi ban đầu; thời điểm quyết định gồm xử lý, không phản ánh bắt đầu xem xét. Không gán dữ liệu thiếu bằng 0, không đưa phiếu chưa đủ điều kiện vào mẫu số sai cấp. Phiếu còn chờ cần số lượng/tuổi riêng, khác phiếu đã xử lý nhưng thiếu mốc.

**6. Tiêu chí hoàn tiền gửi lại**

Với đơn 900.000 đồng, R01 300.000 đồng và R02 200.000 đồng đã thành công một lần mỗi yêu cầu, khi bản gửi lại được xác định vẫn là R02, không phát sinh khoản hoàn mới. Tổng hoàn giữ 500.000 đồng, phần giá trị chưa hoàn giữ 400.000 đồng. Bằng chứng cần liên kết mã yêu cầu, các lần gửi cùng kết quả thực hiện, không chỉ kiểm tra thông báo màn hình.

Đặc tả rõ giúp người thực hiện biết hành vi phải giữ và người kiểm tra biết tìm bằng chứng gì. Khi dữ kiện chưa đủ, yêu cầu cần thể hiện giới hạn cùng câu hỏi có người xử lý, thay vì dùng những từ chung để che một quyết định chưa được đưa ra.