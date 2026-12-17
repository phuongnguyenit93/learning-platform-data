# Xác định miền giá trị và các điều kiện của từng đầu vào

Một bảng quyết định khó có thể đúng nếu chưa biết mỗi đầu vào được phép mang những giá trị nào và giá trị đó có nghĩa gì. Viết hai dòng “dưới 20 triệu” và “từ 20 triệu” chưa đủ nếu số tiền có thể là số âm, số dương không nguyên, chuỗi chưa đọc được hoặc phiếu chưa đủ chứng từ.

BA cần xác định miền đầu vào, chia thành các nhóm điều kiện có ý nghĩa và kiểm tra tổ hợp được phép đi tới quyết định. Điều này giúp phát hiện chồng lấn, khoảng bỏ sót và trường hợp bị đẩy vào nhánh mặc định không có căn cứ.

Bài học sử dụng tình huống phân luồng phiếu giả lập. Các mã miền, trạng thái và bảng phân tích là quy ước học tập, chưa phải cấu hình thực thi của một engine cụ thể.

## 1. Phân biệt đầu vào, miền và điều kiện trong ô bảng

| Nội dung | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Đầu vào/biểu thức đầu vào | Số tiền của lượt, đơn vị đồng | Bảng đang đánh giá giá trị nào? |
| Kiểu cơ sở | Số | Dữ liệu có dạng nào? |
| Miền nghiệp vụ | Số nguyên dương | Giá trị nào đạt điều kiện để đi tiếp? |
| Điều kiện trong một dòng | `<20.000.000` | Giá trị nào làm ô điều kiện này khớp? |
| Điều kiện trước của bảng | Tiền hợp lệ và chứng từ đủ | Khi nào bảng chọn cấp được gọi? |

Trong DMN, input clause có biểu thức đầu vào và các input entry tương ứng trong quy tắc; bảng biểu diễn quan hệ giữa các điều kiện đầu vào và kết quả. [OMG DMN, phần Decision Table](https://www.omg.org/spec/DMN/1.5/PDF#page=71).

Không nhầm kiểu `number` với ràng buộc nguyên dương. Một số âm hoặc có phần lẻ vẫn có thể là giá trị số, nhưng không đáp ứng điều kiện tiền của bài.

Cũng không nhầm việc ô điều kiện khớp với việc cả dòng khớp. Với nhiều đầu vào, phải xem đầy đủ điều kiện tương ứng trong dòng và miền áp dụng của bảng.

## 2. Chốt căn cứ trước khi chia miền

Quy tắc giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, người dùng cụ thể, quyền duyệt thay hoặc tiêu chí chấp thuận cuối cùng. Không tự bổ sung một trường như “phiếu gấp” và tạo ngoại lệ chọn cấp nếu chưa có căn cứ.

Miền cần được định nghĩa theo câu hỏi. Bảng đánh giá tiền có thể phải nhận số 0/âm để kết luận không đạt. Bảng chọn cấp lại chỉ được dùng sau khi tiền hợp lệ và chứng từ đủ. Hai bảng không có cùng miền áp dụng.

## 3. Lập bảng đầu vào tối thiểu có nghĩa

| Đầu vào/khái niệm | Kiểu và đơn vị | Nguồn/ý nghĩa | Câu hỏi còn mở |
|---|---|---|---|
| Số tiền | Giá trị số, đơn vị đồng | Giá trị của lượt tại phiên bản áp dụng | Cách đọc chuỗi, dấu phân cách hoặc đơn vị khác chưa được cung cấp |
| Kết quả tiền hợp lệ | Kết luận theo điều kiện nguyên dương | Được tạo trước các bước sau | Cách phản hồi khi dữ liệu không đọc được cần đặc tả |
| Kết quả chứng từ | Tập trạng thái được định nghĩa | Kết quả kiểm tra sau khi tiền hợp lệ | Danh mục và nguồn xác minh thực tế |
| Cấp yêu cầu | Đầu ra có hai cấp trong miền đủ điều kiện | Trưởng bộ phận hoặc giám đốc | Ánh xạ người dùng và quyền khác chưa có |

Không đưa mọi dữ liệu của phiếu vào bảng nếu nó không ảnh hưởng kết quả đang xét. Ngược lại, không bỏ điều kiện chứng từ chỉ vì nó không thay đổi ngưỡng số tiền. Nó quyết định bảng ngưỡng có được sử dụng hay không.

Có thể giữ một điều kiện như tiền hợp lệ/chứng từ đủ ở cổng quy trình thay vì lặp trong từng ô, nhưng phải ghi miền và liên kết rõ. Một bảng hai dòng bị tách khỏi điều kiện trước rất dễ bị sử dụng sai.

## 4. Tách miền biểu diễn khỏi miền số

Trước khi chia số theo ngưỡng, cần biết có giá trị số để đánh giá chưa.

| Dữ liệu minh họa | Phân loại ban đầu |
|---|---|
| `20000000` là số | Có giá trị số để kiểm tra |
| `"20000000"` là chuỗi | Cần quy ước chuyển đổi nếu được chấp nhận |
| `"20 triệu"` | Chưa có quy tắc đọc/đổi đơn vị trong bài |
| Không có trường hoặc `null` | Chưa có giá trị bắt buộc; không tự là 0 |
| Chuỗi không đọc được | Vấn đề hợp đồng/chuyển đổi dữ liệu, không dùng như tiền hợp lệ |

Không xóa dấu chấm/phẩy hoặc tự thêm đơn vị theo suy đoán. Một bên hiểu `20` là đồng, bên khác hiểu là triệu sẽ cho kết luận khác dù cả hai dùng kiểu số.

Phần tiền không đọc được cần được quản lý, nhưng không tự đưa vào một nhánh cấp mặc định. Cách báo lỗi/trả/giữ chưa được cung cấp; điều chắc chắn là không được sử dụng như tiền hợp lệ để chọn cấp.

## 5. Chia miền số tiền thành các nhóm không chồng lấn

Trong miền các giá trị số đang xét, có thể chia:

| Mã nhóm | Điều kiện bằng nghĩa nghiệp vụ | Ví dụ | Kết luận điều kiện tiền |
|---|---|---|---|
| A1 | Số tiền ≤0 | -1; 0 | Không hợp lệ |
| A2 | Số tiền >0 nhưng không nguyên | 0,5; 20.000.000,5 | Không hợp lệ |
| A3 | Số tiền nguyên, 1≤tiền<20.000.000 | 1; 19.999.999 | Hợp lệ, thuộc phần dưới ngưỡng |
| A4 | Số tiền nguyên, tiền≥20.000.000 | 20.000.000; 20.000.001 | Hợp lệ, thuộc phần từ ngưỡng |

Các dấu phẩy ở ví dụ phần lẻ biểu diễn giá trị thập phân, không quy định định dạng chuỗi đầu vào. Trong A1 có thể có cả số âm nguyên hoặc không nguyên; điều kiện ≤0 đã đủ để không đạt dương. A2 chỉ nhận số dương không nguyên nên không chồng A1.

A3/A4 có điều kiện nguyên rõ. Chỉ viết khoảng số `1≤tiền<20 triệu` trên kiểu số không tự loại các giá trị 1,5 hoặc 100,5. Cần có ràng buộc nguyên ở miền hoặc kiểm tra trước đã được bảo đảm.

Một giá trị số `20000000.0` vẫn là giá trị nguyên 20 triệu; không tự loại chỉ vì cách hiển thị có phần `.0`. Điều kiện nghiệp vụ đang nói về giá trị nguyên, chưa phải quy định cấm ký tự dấu thập phân trong biểu mẫu.

## 6. Xác định giá trị biên trước khi viết điều kiện

| Cách diễn đạt | Điều kiện số học |
|---|---|
| Dưới 20 triệu | `<20.000.000` |
| Từ 20 triệu | `≥20.000.000` |
| Không quá 20 triệu | `≤20.000.000` |
| Trên 20 triệu | `>20.000.000` |

Căn cứ bài dùng dưới/từ, không dùng không quá/trên.

Hai lỗi thường gặp:

- `<20 triệu` và `>20 triệu` bỏ sót đúng 20 triệu.
- `≤20 triệu` và `≥20 triệu` chồng lấn tại đúng 20 triệu.

Một cách chia `≤20 triệu` và `>20 triệu` có thể không chồng lấn/bỏ sót trên miền số, nhưng vẫn sai căn cứ vì đưa mốc 20 triệu tới trưởng bộ phận. Kiểm tra bao phủ không thay thế kiểm tra nghĩa nghiệp vụ.

Ca sát biên tối thiểu nên có 19.999.999, 20.000.000 và 20.000.001 đồng trong miền hợp lệ, đủ chứng từ. Thêm một ca số dương có phần lẻ giúp kiểm tra điều kiện nguyên không bị mất.

## 7. Chia miền trạng thái chứng từ

Một bộ trạng thái minh họa:

| Mã | Định nghĩa | Hành vi trước chọn cấp |
|---|---|---|
| `COMPLETE` | Đã xác minh đủ theo danh mục áp dụng | Nếu tiền hợp lệ, có thể đi tới quyết định cấp |
| `MISSING` | Đã xác minh thiếu | Trả bổ sung trước chọn cấp |
| `UNVERIFIED` | Chưa có căn cứ kết luận đủ/thiếu | Chưa đủ căn cứ chọn cấp; cách xử lý cụ thể cần xác nhận |

Không dùng `false` cho cả thiếu và chưa xác minh nếu bước sau cần phân biệt. Không tự coi không có dữ liệu là thiếu chứng từ, vì có thể chưa kiểm tra hoặc nguồn tra cứu gặp vấn đề.

Trên lượt tiền không hợp lệ, quy trình dừng trước kiểm tra chứng từ theo phạm vi bài. Kết quả chứng từ chưa có ở đây không tự là lỗi dữ liệu. Nếu dữ liệu cũ đã có chứng từ, tiền sai vẫn phải được chặn trước đi tiếp; không dùng sự có mặt của hồ sơ để vượt kiểm tra tiền.

Danh mục chứng từ và cách xác minh chưa được cung cấp nên phần này chỉ định nghĩa trạng thái cần phân biệt, không tạo một danh sách giấy tờ.

## 8. Kết hợp miền đúng tại điểm được phép

Sau khi tiền hợp lệ, có hai nhóm ngưỡng A3/A4 và ba trạng thái chứng từ. Sáu tổ hợp có ý nghĩa cho việc xác định hướng đi sau kiểm tra tiền:

| Nhóm tiền hợp lệ | Chứng từ | Kết quả/hướng đi theo phạm vi |
|---|---|---|
| A3 dưới 20 triệu | `COMPLETE` | Chọn trưởng bộ phận |
| A4 từ 20 triệu | `COMPLETE` | Chọn giám đốc |
| A3 dưới 20 triệu | `MISSING` | Trả bổ sung trước chọn cấp |
| A4 từ 20 triệu | `MISSING` | Trả bổ sung trước chọn cấp |
| A3 dưới 20 triệu | `UNVERIFIED` | Chưa chọn cấp; hành vi tiếp theo cần xác nhận |
| A4 từ 20 triệu | `UNVERIFIED` | Chưa chọn cấp; hành vi tiếp theo cần xác nhận |

Bảng này dùng để phân tích miền và hướng xử lý, chưa phải bảng thực thi hoàn chỉnh. Nó không quy định kiểm tra tiền/chứng từ đồng thời hoặc theo thứ tự dòng.

Nếu nhân máy móc bốn nhóm số với ba trạng thái, sẽ có 12 tổ hợp lý thuyết. Nhưng A1/A2 không được đi tới bước kiểm tra chứng từ/chọn cấp như lượt hợp lệ. Không cần tạo dữ liệu chứng từ giả để lấp các ô đó. Nếu log thực tế có đường đi như vậy, cần giữ và phân tích như sai lệch/đặc điểm dữ liệu, không xóa vì mô hình mong muốn không cho phép.

## 9. Tổ chức bảng và quy trình theo các miền khác nhau

Có thể tách ba phần:

### Phần một: điều kiện tiền

Đầu vào là giá trị số đã đọc được. Kết luận nguyên dương hoặc không đạt. Các trường hợp sai kiểu/thiếu cần hợp đồng xử lý riêng.

### Phần hai: điều kiện chứng từ

Chỉ thực hiện sau tiền hợp lệ. Kết quả thiếu dẫn tới trả bổ sung trước chọn cấp; chưa xác minh không được ép thành đủ. Danh mục kiểm tra thực tế còn cần xác nhận.

### Phần ba: bảng cấp trong miền đủ điều kiện

Miền áp dụng: tiền nguyên dương và chứng từ đủ đã được xác minh.

| Số tiền | Cấp yêu cầu |
|---|---|
| `<20000000` | Trưởng bộ phận |
| `>=20000000` | Giám đốc |

Hai ô dùng cách viết điều kiện ngắn để minh họa. Muốn triển khai trong công cụ cần biểu thức, kiểu, ngôn ngữ và cách gọi phù hợp đã được kiểm chứng; đây chưa phải file DMN thực thi.

Không dùng bảng cấp để xử lý phiếu thiếu bằng cách chọn trước rồi ghi trạng thái chờ bổ sung. Không để một bảng tổng hợp nhiều điều kiện làm người đọc nghĩ thứ tự kiểm tra đã được bảo đảm chỉ vì dòng tiền sai nằm trên cùng. Bảng logic và thứ tự công việc cần được thiết kế cùng nhau.

## 10. Đừng dùng nhánh còn lại để che miền chưa biết

Một nhánh “khác” có thể bao gồm nhiều điều khác nhau: giá trị hợp lệ ngoài nhóm trước, sai kiểu, thiếu dữ liệu, số không nguyên hoặc trạng thái mới chưa được ánh xạ.

Trước khi dùng nhánh mặc định, cần hỏi:

- Miền ban đầu được xác định đầy đủ chưa?
- Phần bù của các điều kiện trước gồm chính xác giá trị nào?
- Tất cả các giá trị đó có cùng kết quả theo căn cứ không?
- Có giá trị chưa biết/không đọc được bị trộn vào không?
- Có đang bỏ điều kiện tiền nguyên hoặc chứng từ đủ không?

Với bảng cấp chỉ trong miền nguyên dương/đủ chứng từ, “không dưới 20 triệu” có thể tương ứng từ 20 triệu. Ngoài miền đó, kết luận không còn an toàn về nghĩa: một giá trị chưa đọc được không tự thuộc một cấp, một giá trị có phần lẻ cũng chưa đạt điều kiện.

Các ký hiệu bỏ qua một đầu vào trong một dòng phải được hiểu theo ngữ nghĩa của bảng/công cụ, không như giấy phép bỏ kiểm tra kiểu hoặc bỏ quy tắc trước đó. Bài này dùng phát biểu rõ bằng lời thay vì giả định một ký hiệu giải quyết mọi trường hợp.

## 11. Ghi điều kiện với nguồn và phiên bản

Một mục mô tả đầu vào nên giữ:

| Nội dung | Ví dụ |
|---|---|
| Mã/tên | Số tiền của lượt |
| Thuật ngữ | Giá trị tiền tại phiên bản áp dụng, đơn vị đồng |
| Kiểu/miền | Giá trị số; nguyên dương là điều kiện nghiệp vụ để đi tiếp |
| Nhóm điều kiện | A1–A4, cùng ca biên |
| Bắt buộc | Cần cho kiểm tra tiền; chứng từ cần theo điều kiện sau đó |
| Nguồn | Dữ liệu nguồn được xác định khi triển khai, căn cứ quy tắc bài |
| Phần chưa biết | Chuyển đổi chuỗi, nguồn danh mục, xử lý chưa xác minh |
| Nơi dùng | Quyết định hợp lệ, cổng quy trình, bảng cấp và đối soát |

Nếu nguồn tiền thay đổi đơn vị hoặc trạng thái mới được thêm vào, cần xem lại miền và các tổ hợp. Không chỉ thêm một giá trị vào danh sách rồi để nó rơi vào nhánh mặc định cũ.

Nếu số tiền được sửa sau kiểm tra, quyết định phải truy được giá trị đã dùng. Cách kiểm tra lại/phân công lại cần chính sách xác nhận; không tự dùng kết quả 19 triệu cũ cho giá trị 20 triệu mới.

## 12. Bài thực hành phần A: tìm lỗi chia miền

### Đề bài

Một bản nháp giả lập ghi:

- Đầu vào tiền là “số bất kỳ”, không nêu đơn vị hoặc điều kiện nguyên.
- Chứng từ chỉ có Có/Không; Không gồm cả chưa tra cứu được.
- Dòng 1: tiền `<=20 triệu` thì trưởng bộ phận.
- Dòng 2: tiền `>20 triệu` thì giám đốc.
- Nếu không đọc được tiền, mặc định trưởng bộ phận.
- Chứng từ được kiểm tra sau khi chọn cấp; nếu thiếu thì trả.

Hãy:

1. Viết lại miền biểu diễn và miền số của tiền.
2. Chia các nhóm A1–A4 và đưa ví dụ phân biệt.
3. Chỉ ra vì sao hai dòng không chồng lấn/bỏ sót vẫn sai căn cứ.
4. Sửa miền trạng thái chứng từ và nói rõ điều chưa có dữ kiện.
5. Dùng 0, 1,5; 19.999.999; 20.000.000; 20.000.000,5 và 25 triệu thiếu để phát hiện vấn đề.
6. Mô tả thứ tự thực hiện đúng và miền được gọi bảng cấp.
7. Nêu vì sao không được mặc định một cấp khi tiền không đọc được.

### Gợi ý tự đối chiếu

Cần đơn vị đồng, phân biệt số đã đọc được với chuỗi/thiếu chưa chuyển đổi. A1 ≤0 và A2 dương không nguyên không đạt; A3/A4 là nguyên dương dưới/từ ngưỡng. Hai dòng `<=`/`>` chia được miền số nhưng sai mốc 20 triệu và bỏ điều kiện hợp lệ/chứng từ.

Chứng từ cần phân biệt đủ, thiếu, chưa xác minh; danh mục thực tế chưa được cung cấp. 0 và 1,5 không được đi tới chọn cấp. 19.999.999 đủ tới trưởng bộ phận; đúng 20 triệu đủ tới giám đốc. 20.000.000,5 dương nhưng không nguyên, không được vào nhánh giám đốc như lượt hợp lệ. 25 triệu thiếu phải trả trước chọn cấp.

Thứ tự là kiểm tra tiền trước, rồi chứng từ nếu đạt, rồi chọn cấp chỉ khi đủ. Tiền không đọc được không tự là giá trị dưới ngưỡng hoặc 0; cách thông báo/trả/giữ cần đặc tả, không tạo một cấp mặc định không có căn cứ.

## 13. Bài thực hành phần B: miền và chỉ số thực tế

### Đề bài

Có sáu lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng. Các thời điểm cùng ngày và múi giờ; mốc chốt 10:00. Dữ liệu điều kiện và lần phân công đầu tiên được giả định đầy đủ; dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| B01 | 19.999.999 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| B02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| B03 | 0 | Chưa kiểm tra; dừng trước chọn cấp | Chưa chọn | — | — |
| B04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| B05 | 20.000.001 | Đủ | Giám đốc | 09:10 | 09:40 |
| B06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của B02. Bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

- Gán nhóm tiền và tổ hợp chứng từ; xác định lượt nào được dùng bảng cấp.
- Tính tỷ lệ sai cấp lần đầu trên lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.
- Tính chờ hoàn tất trung bình của nhóm đủ điều kiện đã bắt đầu và tuổi chờ mở B06.
- Giải thích vì sao B03 không có chứng từ và B06 không có mốc bắt đầu không tự cùng là lỗi dữ liệu.
- Nêu giới hạn kết luận khi chỉ có đầu ra cấp yêu cầu và các dữ kiện trong bảng.

### Gợi ý tự đối chiếu

**Miền.** B01/B06 thuộc A3 và đủ; B02/B05 thuộc A4 và đủ. B03 thuộc A1, không đi tới chứng từ/chọn cấp. B04 thuộc A4 về giá trị tiền nhưng thiếu, nên trả trước chọn cấp. Thuộc nhóm ngưỡng chưa đủ để được hỏi bảng cấp khi điều kiện chứng từ chưa đạt.

**Sai cấp.** B01/B02/B05/B06 là mẫu số bốn lượt đủ điều kiện có phân công đầu tiên. B02 sai ở mốc 20 triệu, tỷ lệ 1/4 = 25%. B03/B04 không thuộc mẫu số này; sửa sau không xóa sai lần đầu.

**Chờ.** Chờ bằng lúc người nhận cùng lần phân công bắt đầu trừ lúc phân công. Ba giá trị 10, 20, 30 phút, trung bình 20 phút. B06 có tuổi chờ mở 40 phút tại 10:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình hoàn tất. Chưa có SLA để gọi 40 phút là vi phạm thời hạn.

**Dữ liệu điều kiện.** B03 chưa kiểm tra chứng từ vì tiền không hợp lệ. B06 có xác nhận chưa bắt đầu tại chốt. Hai ô vắng có nghĩa theo trạng thái, không tự là dữ liệu mất. Nếu nguồn không đủ xác nhận, phải ghi chưa xác minh thay vì tự suy ra như bài đã giả định.

**Giới hạn.** Cấp yêu cầu không thay cấp thực tế, người đã duyệt hoặc thời điểm. Chưa đo được tới khi đúng cấp bắt đầu của B02 vì thiếu mốc sau chuyển. Một tỷ lệ trong tập nhỏ chưa chứng minh nguyên nhân hoặc mức đại diện cho toàn hoạt động.

## 14. Kết quả chuẩn bị miền trước khi lập bảng đầy đủ

Trước khi mở rộng bảng, BA nên có:

- Danh sách đầu vào với nghĩa, kiểu, đơn vị và nguồn.
- Miền thô, miền hợp lệ và miền gọi từng quyết định được phân biệt.
- Các nhóm điều kiện không chồng lấn hoặc có phần chồng lấn được nhận diện rõ.
- Giá trị biên và ca phân biệt dưới/đúng/trên ngưỡng.
- Trạng thái thiếu, chưa xác minh và chưa cần kiểm tra có nghĩa riêng.
- Tổ hợp có ý nghĩa trong từng giai đoạn và các đường sai thực tế cần phân tích.
- Điều kiện trước được liên kết với quy trình, không dựa vào thứ tự dòng.
- Câu hỏi còn mở về chuyển đổi dữ liệu, danh mục và quyền chưa bị tự điền.

Miền giá trị rõ giúp bảng quyết định biểu diễn đúng những trường hợp cần xử lý. Khi các điều kiện được xây từ ý nghĩa nghiệp vụ và kiểm chứng bằng ca biên, BA có cơ sở phát hiện lỗi trước khi chúng bị che bởi một nhánh mặc định hoặc một phép chia số tưởng như đầy đủ.