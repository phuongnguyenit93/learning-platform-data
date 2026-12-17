# Thiết kế bộ ví dụ kiểm chứng cùng chủ sở hữu nghiệp vụ

Một bảng quyết định có thể được đọc theo nhiều cách nếu các điều kiện, biên và kết quả chưa được kiểm tra bằng tình huống cụ thể. Bộ ví dụ kiểm chứng giúp BA và chủ sở hữu nghiệp vụ cùng trả lời: với dữ kiện này, kết quả phải là gì và vì sao? Khi có đáp án có căn cứ, nhóm mới có thể phân biệt lỗi logic, dữ liệu, cách gọi hay khác biệt cách hiểu.

Ví dụ không chỉ để minh họa những ca dễ. Nó cần có trường hợp bình thường, đúng mốc, không đủ điều kiện, dữ liệu chưa biết và trạng thái chưa hoàn tất. Tuy nhiên, không tự tạo đáp án cho phần chính sách chưa được cung cấp chỉ để bộ ca có vẻ đầy đủ.

Bài học dùng tình huống phân luồng phiếu giả lập. Mã quy tắc, ca và vai trò tham gia là quy ước học tập, không phải một bộ kiểm thử hoặc quyết định chấp thuận của tổ chức thực tế.

## 1. Mục đích của bộ ví dụ dùng chung

Bộ ví dụ có thể hỗ trợ:

- Làm rõ ý nghĩa thuật ngữ, điều kiện trước và đầu ra.
- Xác nhận cách hiểu quy tắc bằng dữ liệu phân biệt được các phương án.
- Kiểm tra bảng có đúng biên, đủ miền và phù hợp hit policy không.
- Kiểm chứng cách gọi trong quy trình, không chỉ kết quả bảng riêng lẻ.
- Chuẩn bị dữ liệu cho phát triển, nghiệm thu và đối soát sau thay đổi.
- Giữ những ca quan trọng khi sửa phiên bản.

Một tập ca chạy đạt chưa tự chứng minh mọi trường hợp tương lai đều đúng. Cần nói bộ ca bao phủ phần nào và điều gì còn thiếu. Số ca nhiều cũng không bảo đảm giá trị nếu tất cả chỉ nằm xa ngưỡng và đủ dữ liệu.

Đáp án phải được suy từ quy tắc/căn cứ, không sao chép kết quả hệ thống hiện tại rồi gọi đó là mong đợi. Nếu hệ thống đang phân sai, cách làm sau sẽ bảo tồn lỗi.

## 2. Làm rõ ai xác nhận điều gì

Chủ sở hữu nghiệp vụ trong công việc thực tế cần được xác định theo trách nhiệm và thẩm quyền phù hợp. Không mặc định trưởng bộ phận hoặc giám đốc trong bảng ngưỡng là người có quyền thay mọi quy tắc của quy trình.

| Vai trò tham gia | Đóng góp cần có | Điều không tự suy ra |
|---|---|---|
| Người có trách nhiệm xác nhận nghiệp vụ | Xác nhận nghĩa, đáp án và phạm vi theo nguồn có hiệu lực | Có thể bỏ điều kiện hoặc thêm ngoại lệ không có căn cứ |
| Người trực tiếp thực hiện | Giải thích cách làm, tình huống thật và giới hạn vận hành | Mọi thói quen đều là chính sách đúng |
| BA | Chuẩn hóa câu hỏi, dữ liệu, liên kết quy tắc và câu hỏi mở | Tự quyết định quyền duyệt hoặc SLA |
| Người hỗ trợ kỹ thuật/kiểm chứng | Làm rõ kiểu dữ liệu, cách gọi, phiên bản và bằng chứng thực thi | Kết quả đang chạy tự là đáp án nghiệp vụ |

Có thể một người đảm nhiệm nhiều vai trò, nhưng phạm vi xác nhận cần rõ. Nếu chưa có người/căn cứ quyết định một nội dung, ghi trạng thái chưa chốt; không coi không có ý kiến là đã chấp thuận.

Trong bài này, đáp án các ca cốt lõi dựa trên quy tắc giả lập được cung cấp. Việc xác nhận/thẩm quyền thực tế của một tổ chức chưa được mô tả.

## 3. Chốt phạm vi trước khi tạo dữ liệu

Bốn câu hỏi cần trả lời:

1. Đang kiểm chứng quyết định nào và đầu ra có nghĩa gì?
2. Miền nào được phép đưa vào bảng?
3. Đang kiểm logic riêng hay cả thứ tự/quy trình?
4. Kết luận sau kiểm chứng được dùng cho phạm vi nào?

Ví dụ câu hỏi là “cấp yêu cầu của lượt đã hợp lệ, đủ chứng từ là gì?”. Đầu ra trưởng bộ phận/giám đốc chưa phải người dùng cụ thể hoặc phiếu được chấp thuận cuối cùng.

Cần phân biệt hai lớp ca:

| Lớp | Đầu vào có thể dùng | Điều chứng minh được |
|---|---|---|
| Logic quyết định riêng | Trạng thái tiền/chứng từ đã được giả lập hoặc xác minh | Ngưỡng và kết quả đúng trong miền |
| Quy trình từ tiếp nhận tới phân công | Dữ liệu và công việc kiểm tra có căn cứ | Thứ tự tiền trước, thiếu trả trước chọn cấp, dữ liệu/phiên bản được dùng đúng |

Đưa `chứng từ = đủ` vào một ca logic không chứng minh hệ thống thực sự biết kiểm tra đủ. Ca quy trình cần danh mục, nguồn và bằng chứng tương ứng. Bài chưa cung cấp danh mục nên không tự tạo danh sách giấy tờ để tuyên bố kiểm chứng toàn bộ.

## 4. Căn cứ của tình huống thực hành

Quy tắc giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có SLA, quyền duyệt thay, người dùng cụ thể, danh mục chứng từ hoặc tiêu chí chấp thuận cuối cùng.

Có thể đặt mã để truy vết:

| Mã | Nội dung |
|---|---|
| BR1 | Tiền phải nguyên dương |
| BR2 | Kiểm tra tiền trước các bước sau |
| BR3 | Thiếu chứng từ khi tiền hợp lệ phải trả trước chọn cấp |
| BR4 | Đủ điều kiện, dưới 20 triệu: trưởng bộ phận |
| BR5 | Đủ điều kiện, từ 20 triệu: giám đốc |

Các mã là quy ước của bài. Đầu ra “không chọn cấp” ở một ca là mô tả điều không được xảy ra trong phạm vi, không phải cấp thứ ba hoặc một trạng thái từ chối vĩnh viễn mới.

## 5. Mẫu bản ghi cho một ví dụ

| Trường | Nội dung cần có |
|---|---|
| Mã/tên ca | Định danh ổn định và mục đích ngắn |
| Câu hỏi/quy tắc | Decision và BR nào được kiểm chứng |
| Loại ca | Bình thường, biên, không hợp lệ, thiếu dữ liệu, thứ tự hoặc đo lường |
| Đối tượng/đơn vị | Phiếu, lượt, lần phân công hay thông điệp |
| Đầu vào | Giá trị, đơn vị, trạng thái và phiên bản cần dùng |
| Điều kiện trước | Điều gì đã được xác minh hoặc được giả lập có chủ ý |
| Kích hoạt | Đánh giá bảng riêng, thực hiện process hoặc đối soát log |
| Mong đợi | Kết quả có căn cứ và điều không được tạo ra |
| Bằng chứng | Đầu ra, dòng khớp, dấu vết thứ tự hoặc dữ liệu lịch sử |
| Nguồn/trạng thái đáp án | Đã có căn cứ, đang mâu thuẫn hoặc cần xác nhận |
| Kết quả thực tế | Ghi khi chạy/quan sát, tách khỏi mong đợi |

Ví dụ một ca đúng mốc:

| Trường | Nội dung minh họa |
|---|---|
| Mã | EX-20M |
| Quy tắc | BR4/BR5, kiểm tra biên phân cấp |
| Đầu vào | Giá trị số 20.000.000 đồng; tiền đã hợp lệ, chứng từ đủ được giả lập cho ca logic |
| Kích hoạt | Đánh giá cấp yêu cầu trong miền đủ điều kiện |
| Mong đợi | Giám đốc |
| Bằng chứng | Kết quả cấp và điều kiện/dòng áp dụng đúng mốc, phiên bản được dùng |
| Giới hạn | Chưa kiểm chứng cách xác minh chứng từ thật, người dùng hoặc chấp thuận cuối |

Không điền kết quả thực tế bằng đáp án mong đợi trước khi chạy/quan sát. Hai trường có mục đích khác nhau.

## 6. Chọn bộ ca có khả năng phân biệt lỗi

### Bộ ca cốt lõi

| Mã ca | Đầu vào/chủ đề | Mong đợi tối thiểu theo căn cứ | Quy tắc |
|---|---|---|---|
| EX01 | Tiền 0 | Kiểm tra tiền trước, không đi tới chọn cấp như lượt hợp lệ | BR1/BR2 |
| EX02 | Tiền -1 | Không chọn cấp | BR1/BR2 |
| EX03 | Tiền dương không nguyên, ví dụ 1,5 đồng | Không chọn cấp | BR1/BR2 |
| EX04 | 1 đồng, đủ chứng từ | Trưởng bộ phận trong miền hợp lệ | BR4 |
| EX05 | 19.999.999 đồng, đủ | Trưởng bộ phận | BR4 |
| EX06 | 20.000.000 đồng, đủ | Giám đốc | BR5 |
| EX07 | 20.000.001 đồng, đủ | Giám đốc | BR5 |
| EX08 | 25.000.000 đồng, thiếu | Trả bổ sung trước chọn cấp | BR3 |
| EX09 | Tiền hợp lệ, chứng từ chưa xác minh | Chưa đủ căn cứ chọn cấp; xử lý cụ thể cần xác nhận | Điều kiện trước BR3–BR5 |
| EX10 | Tiền vắng/sai kiểu/chưa đọc được | Không tự biến thành tiền hợp lệ hoặc cấp mặc định; phản hồi cần đặc tả | Hợp đồng dữ liệu và BR1/BR2 |

1,5 là một giá trị số thập phân, chưa quy định cách đọc chuỗi có dấu phẩy. Một giá trị số 20.000.000,0 vẫn có giá trị nguyên; điều kiện số nguyên khác một quy tắc định dạng ký tự chưa được cung cấp.

Các ca dưới/đúng/trên mốc giúp bắt sai `<`, `<=`, `>` hoặc `>=`. Ca 25 triệu thiếu giúp phát hiện việc chọn cấp theo tiền trước khi đủ điều kiện.

Không kết hợp mọi điều kiện sai vào một ca rồi coi đã kiểm chứng từng điều kiện. Nếu tiền 0 và hồ sơ thiếu, quy trình phải chặn ở tiền; ca đó không chứng minh nhánh thiếu chứng từ với tiền hợp lệ hoạt động đúng.

## 7. Kiểm chứng cả kết quả và thứ tự

EX08 không chỉ có mong đợi “cuối cùng trả bổ sung”. Nếu hệ thống chọn giám đốc rồi trả, kết quả cuối có thể giống nhưng vi phạm đã xảy ra.

Bằng chứng cần chỉ ra:

- Tiền đã được kiểm tra trước khi đi tiếp.
- Chứng từ đã được xác định thiếu theo phạm vi ca.
- Không tạo lựa chọn cấp trước khi trả bổ sung.
- Định danh và phiên bản dữ liệu liên kết đúng lượt.

Tương tự, EX01 không đạt chỉ vì trạng thái cuối không có cấp nếu trước đó đã có chọn cấp rồi bị xóa. Cần giữ lịch sử khi mục tiêu là chất lượng lần đầu/thứ tự.

Các policy như U/F/C quyết định cách diễn giải các dòng khớp của bảng, không thay thứ tự công việc. Ngữ nghĩa hit policy và khớp dòng được mô tả trong [đặc tả DMN](https://www.omg.org/spec/DMN/1.5/PDF#page=80); ca quy trình vẫn phải kiểm tra điểm gọi và dữ liệu được tạo trước/sau.

## 8. Thiết kế ca thiếu dữ liệu mà không tự tạo chính sách

Có thể chia kết quả thảo luận:

| Tình huống | Điều đã biết | Điều còn cần xác nhận |
|---|---|---|
| Tiền sai | Không đi tới chọn cấp như hợp lệ | Thông báo, trả hay giữ cụ thể |
| Chứng từ thiếu | Trả bổ sung trước chọn cấp | Danh mục, nội dung bổ sung và người thực hiện |
| Chưa xác minh chứng từ | Chưa đủ căn cứ chọn cấp | Cách xử lý sự cố/thiếu nguồn và trách nhiệm |
| Tiền chưa đọc được | Không tự coi là số hợp lệ | Kiểu/chuyển đổi và phản hồi dữ liệu |
| Người đúng cấp chưa sẵn có | Không tự tạo quyền thay thế | Cơ chế phân công/ủy quyền nếu có |
| Dữ liệu đổi từ 19 lên 20 triệu | Kết quả theo giá trị cũ không đủ căn cứ cho giá trị mới | Cách kiểm tra lại, quyền sửa và phân công cũ |

Một ca có thể có mong đợi một phần đã rõ và câu hỏi mở cho hành vi còn lại. Ghi như vậy tốt hơn tự đặt từ chối vĩnh viễn, duyệt thay hoặc hạn 24 giờ để có đáp án đầy đủ.

Nếu phần chưa rõ ảnh hưởng trực tiếp phạm vi triển khai, cần được giải quyết trước khi coi yêu cầu tương ứng đã sẵn sàng. Những ca độc lập đã có căn cứ vẫn có thể tiếp tục được chuẩn bị/kiểm chứng trong phạm vi của chúng.

## 9. Tổ chức buổi xây ví dụ cùng chủ sở hữu nghiệp vụ

Một cách làm thực hành:

1. Nêu câu hỏi, đầu ra và phạm vi; phân biệt cấp với người dùng/duyệt cuối.
2. Đọc căn cứ và thống nhất thuật ngữ/đơn vị.
3. Tạo ca bình thường, rồi ca sát biên và không đủ điều kiện.
4. Để người tham gia giải thích đáp án trước khi đối chiếu cấu hình hiện tại.
5. Ghi khác biệt cách hiểu, nguồn và câu hỏi cần người có thẩm quyền làm rõ.
6. Tách ca logic khỏi ca quy trình/dữ liệu.
7. Liên kết mỗi ca với quy tắc và bằng chứng cần thu.
8. Ghi phạm vi đáp án đã được xác nhận và phần chưa chốt.

Nếu người thực hiện nói “tôi thường cho 20 triệu tới trưởng bộ phận”, ghi đây là lời kể hiện trạng. Theo căn cứ bài, đúng 20 triệu đủ phải tới giám đốc. Hai thông tin khác loại; không đổi đáp án để khớp thói quen.

Nếu người tham gia không có căn cứ xác nhận một ngoại lệ, không biểu quyết đơn thuần hoặc coi số đông là chính sách. Cần nguồn và trách nhiệm xác nhận thực tế.

## 10. Ma trận bao phủ và khoảng còn thiếu

Có thể giữ một ma trận nhỏ:

| Quy tắc/chủ đề | Ca chính | Lớp kiểm chứng | Phần cần thêm khi áp dụng thực tế |
|---|---|---|---|
| Tiền nguyên dương | EX01–EX04 | Logic và process | Hợp đồng dữ liệu/chuyển đổi, mọi đường nhận |
| Tiền trước | EX01/EX03, ca process đủ | Process | Dấu vết thứ tự và nguồn đáng tin |
| Thiếu trả trước chọn cấp | EX08 | Process, không chỉ bảng ngưỡng | Danh mục và công việc xác minh |
| Dưới/từ 20 triệu | EX05–EX07 | Logic, rồi điểm gọi trong process | Phiên bản thực thi và dữ liệu áp dụng |
| Chưa xác minh/dữ liệu vắng | EX09/EX10 | Hợp đồng và xử lý ngoại lệ | Chính sách/nguồn còn thiếu |
| Lịch sử/chờ mở | Ca đối soát riêng | Dữ liệu và báo cáo | Định danh lần phân công, mốc chốt và độ đầy đủ nguồn |

Một ô có mã ca chưa chứng minh ca thật sự kiểm quy tắc. Nếu EX06 mang tên kiểm mốc 20 triệu nhưng dữ liệu là 19 triệu, cần sửa nội dung. Nếu ca chỉ dùng `chứng từ=đủ` giả lập, không coi đã kiểm toàn bộ danh mục chứng từ.

Số ca không thay phân tích bao phủ. Cần nói đã kiểm nhánh/biên/đường nào và phần nào vẫn chưa có bằng chứng. Không hứa chứng minh toàn bộ không gian đầu vào chỉ bằng một tập ví dụ hữu hạn thông thường.

## 11. Ghi kết quả và xử lý khác biệt

Khi một ca không khớp mong đợi, có thể có:

| Khả năng | Cách kiểm tra |
|---|---|
| Mô hình/bảng sai logic | So điều kiện, miền, output và hit policy với căn cứ |
| Gọi bảng sai thời điểm | So process/dấu vết tiền–chứng từ–chọn cấp |
| Dữ liệu ca sai hoặc ánh xạ sai | Kiểm giá trị, đơn vị, kiểu và phiên bản |
| Bản chạy khác bản đã xem | Đối chiếu phiên bản mô hình/cấu hình thực dùng |
| Mong đợi chưa có căn cứ hoặc hiểu khác | Đưa lại câu hỏi, nguồn và người xác nhận |
| Log/bằng chứng chưa đủ | Đối soát trước kết luận hành vi thực tế |

Không sửa đáp án cho bằng thực tế chỉ để bộ ca “xanh”. Cũng không lập tức quy lỗi người thực hiện khi chưa biết cơ chế. Giữ đầu vào, mong đợi, thực tế, phiên bản và phát hiện để người khác tái hiện.

Sau sửa, kiểm chứng lại ca đã bắt lỗi và các đường bị ảnh hưởng. Nếu đổi điều kiện ngưỡng, xem dưới/đúng/trên; nếu đổi điểm gọi, xem tiền sai/thiếu/chưa xác minh; nếu đổi log, xem cả lần đầu/sửa sau/còn mở.

## 12. Ví dụ độc lập về gửi trùng và tổng hợp

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác.

Một ca kiểm chứng về định danh/tổng hợp cần giữ:

- Hai yêu cầu nghiệp vụ khác nhau, có định danh phù hợp.
- Ba lần nhận nếu tính cả bản gửi lại.
- Tổng hoàn duy nhất 500.000 đồng, còn 400.000 đồng.
- Bản gửi lại yêu cầu thứ hai không tạo khoản thứ ba.

Không khử trùng theo số tiền hoặc mã đơn hàng đơn độc; không xóa mọi event của một yêu cầu vì còn các mốc vòng đời hợp lệ. Ca này chưa cung cấp chính sách cho phép hoàn mới hoặc quyền duyệt hoàn.

Một ca độc lập khác về API giao hàng phải xét đến sai thứ tự, gửi trùng hoặc thất lạc, đối soát theo mã vận đơn + mã sự kiện. Cùng khóa khác nội dung cần đối soát; khác vận đơn không gộp; thời điểm nhận không tự là thứ tự nghiệp vụ; thiếu event chưa chứng minh hoạt động không xảy ra.

Các ca này không được cộng vào mẫu số phân luồng phiếu. Chúng minh họa vì sao bộ ví dụ cần nêu đúng đối tượng và khóa trước khi xác nhận tổng/kết quả.

## 13. Bài thực hành đối soát chỉ số cùng người xác nhận

### Đề bài

Có bảy lượt giả lập thuộc sáu phiếu. P04 có lượt đầu thiếu, sau bổ sung đủ. Số tiền có đơn vị đồng; thời điểm cùng ngày và múi giờ; mốc chốt 10:00. Tiền/chứng từ/cấp đầu tiên của các lượt đã phân công được giả định đủ để đối chiếu cấp. Riêng nguồn mốc bắt đầu P06/L1 chưa đủ xác minh. Dấu “—” không phải 0.

| Phiếu/lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| P01/L1 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02/L1 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| P03/L1 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| P04/L1 | 25.000.000 | Thiếu; trả bổ sung lúc 08:50, trước chọn cấp | Chưa chọn | — | — |
| P04/L2 | 25.000.000 | Lượt bổ sung, đủ trước phân công | Giám đốc | 09:10 | 09:40 |
| P05/L1 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu, đã xác nhận |
| P06/L1 | 19.000.000 | Đủ; nguồn mốc bắt đầu còn thiếu | Trưởng bộ phận | 09:30 | Chưa rõ |

Không có mốc đúng cấp bắt đầu sau chuyển lại P02/L1. Chưa có ai đã duyệt cuối cùng.

Định nghĩa dùng cho bài:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên đã xác minh.

> Chờ sau phân công = lúc người nhận cùng lần đầu bắt đầu − lúc phân công lần đầu, chỉ có thời gian hoàn tất khi đã biết mốc bắt đầu.

Thực hiện:

1. Chốt đơn vị phiếu/lượt/lần phân công và đếm đối tượng trong tập.
2. Chọn các lượt được dùng bảng cấp, ghi đáp án theo quy tắc và thực tế.
3. Tính sai cấp lần đầu; vì sao không chia cho tổng sáu phiếu hoặc bảy lượt?
4. Tính chờ hoàn tất trung bình, tuổi chờ mở đã xác nhận và số lượt chưa đủ dữ liệu chờ.
5. Viết một ca cho P05/L1 và một ca cho P06/L1 để người xác nhận thấy hai kiểu mốc vắng khác nhau.
6. Nêu phần đáp án có căn cứ và phần chưa thể xác nhận về SLA, đúng cấp bắt đầu hoặc duyệt cuối.
7. Lập ít nhất ba ca từ bộ EX01–EX10 và ghi lớp logic/process, nguồn, bằng chứng.

### Gợi ý tự đối chiếu

**Đơn vị/miền.** Có sáu phiếu và bảy lượt. P04/L1 và P04/L2 liên kết cùng phiếu nhưng khác lượt; không gộp thành một lần phân công hoặc tạo hai phiếu mới. P01/L1, P02/L1, P04/L2, P05/L1, P06/L1 là năm lượt đủ điều kiện có phân công đầu tiên. Cấp yêu cầu tương ứng trưởng bộ phận, giám đốc, giám đốc, trưởng bộ phận, trưởng bộ phận.

**Sai cấp.** P02/L1 sai trong năm lượt đủ điều kiện, tỷ lệ 1/5 = 20%. P03/L1/P04/L1 không thuộc mẫu số. Định nghĩa theo lượt đủ điều kiện, không theo mọi phiếu hoặc mọi lượt. Sửa sau không xóa sai lần đầu của tập lịch sử.

**Chờ.** Ba chờ hoàn tất là 10,20,30 phút, trung bình 20 phút. P05/L1 có tuổi chờ mở 40 phút đã xác nhận. P06/L1 thiếu bằng chứng mốc bắt đầu nên báo một trường hợp chưa rõ, không điền 0, không tự coi đang chờ 30 phút và không đưa vào trung bình hoàn tất. Dữ liệu P06/L1 đủ cho câu hỏi cấp nhưng chưa đủ cho câu hỏi chờ.

**Ca mốc vắng.** Ca P05/L1 có điều kiện nguồn xác nhận chưa bắt đầu tại chốt, mong đợi còn mở 40 phút. Ca P06/L1 không có xác nhận đó, mong đợi giữ trạng thái chưa đủ dữ liệu và yêu cầu đối soát nguồn theo quy trình đã chốt, không tạo một mốc/báo cáo giả. Không coi mọi ô trống cùng nghĩa.

**Giới hạn.** Chưa có SLA để kết luận chờ 40 phút là vi phạm thời hạn. Chưa có mốc đúng cấp bắt đầu sau chuyển P02/L1 hoặc dữ liệu ai đã duyệt cuối cùng. Các phần đó cần nguồn/chính sách khác. Ca logic có trạng thái chứng từ giả lập không thay ca xác minh danh mục thực tế.

## 14. Giữ bộ ví dụ như tài sản sống của nghiệp vụ

Bộ ví dụ cần giữ mã, nguồn, phiên bản quy tắc/mô hình, phạm vi đáp án và lịch sử thay đổi. Khi sửa cách diễn đạt hoặc logic, xem ca nào cần cập nhật và ca nào phải giữ để bắt lỗi quay lại.

Không thay đáp án lịch sử theo quy tắc hiện tại mà không biết hiệu lực. Không xóa ca hiếm quan trọng chỉ vì làm bộ kiểm chứng dài. Có thể tổ chức một tập nhỏ bắt lỗi cốt lõi và các tập theo phạm vi, miễn không đánh mất ca biên/ngoại lệ cần thiết.

Kết luận cùng chủ sở hữu nên nói rõ phần nào đã được xác nhận, bởi nguồn/người nào trong thực tế và điều gì còn mở. Việc kiểm chứng đúng các ví dụ trong phạm vi không tự chứng minh toàn bộ vận hành đã sẵn sàng; quyền, dữ liệu, nguồn lực và ngoại lệ liên quan vẫn cần bằng chứng.

Bộ ví dụ tốt giúp các bên thống nhất bằng dữ kiện và kết quả có thể kiểm tra lại. Khi mỗi ca có mục đích, đáp án có nguồn và bằng chứng tách khỏi thực tế quan sát, BA có cơ sở dùng cùng bộ đó để làm rõ quy tắc, kiểm tra triển khai và đánh giá sau thay đổi.