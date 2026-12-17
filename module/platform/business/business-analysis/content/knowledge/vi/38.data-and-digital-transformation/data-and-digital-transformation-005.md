# Đánh giá cơ hội số hóa, tự động hóa quy trình và quyết định

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt việc biến thông tin thành dữ liệu số, cải tiến luồng công việc và tự động hóa một quyết định.
- Chuyển một đề xuất như “dùng công cụ để duyệt nhanh hơn” thành cơ hội có phạm vi, bằng chứng và tiêu chí đánh giá.
- Sàng lọc rủi ro trước khi chấm điểm ưu tiên; ước tính giá trị mà không nhầm thời gian chờ với chi phí lao động.
- Đề xuất một thử nghiệm có giới hạn, xác định việc máy được làm, việc người vẫn phải làm và cách đo kết quả.

Trong công việc Business Analysis (BA), đầu ra quan trọng không phải danh sách công nghệ. Đó là một khuyến nghị có thể kiểm chứng: **nên thay đổi điều gì, vì sao, trong điều kiện nào và làm sao biết thay đổi có ích**.

## 1. Ba loại cơ hội không nên đánh đồng

| Loại cơ hội | Nội dung thay đổi | Ví dụ trong quy trình đề nghị thanh toán |
|---|---|---|
| Số hóa thông tin | Biến dữ liệu giấy hoặc thông tin rời rạc thành dữ liệu có cấu trúc, tra cứu được | Biểu mẫu có mã phiếu, số tiền, người đề nghị và liên kết chứng từ |
| Tự động hóa quy trình | Cho hệ thống thực hiện hoặc điều phối các bước theo sự kiện và trạng thái | Chuyển phiếu đủ điều kiện vào hàng chờ phù hợp, nhắc việc, lưu vết |
| Tự động hóa quyết định | Cho hệ thống áp dụng quy tắc đã thống nhất để tạo kết quả quyết định | Xác định “lỗi số tiền”, “bổ sung chứng từ” hoặc “chuyển cấp nào” |

Một tệp PDF được tải lên vẫn có thể là thông tin khó xử lý nếu số tiền chỉ nằm trong ảnh. Một biểu mẫu điện tử vẫn có thể giữ nguyên năm bước bàn giao không cần thiết. Một hệ thống tự động chọn cấp duyệt cũng chưa có nghĩa hệ thống được tự phê duyệt khoản chi.

Trong bài này, **quyết định định tuyến** và **quyết định chấp thuận khoản chi** là hai việc khác nhau. Quy tắc định tuyến có thể được tự động hóa; quyền phê duyệt vẫn thuộc người được giao thẩm quyền.

### Cải tiến trước, tự động hóa sau

Khi khảo sát một bước, BA nên hỏi theo thứ tự:

1. Kết quả của bước này có còn cần thiết không?
2. Có thể bỏ thao tác nhập lại hoặc hợp nhất một lần bàn giao không?
3. Có thể chuẩn hóa đầu vào, trạng thái và trách nhiệm không?
4. Phần còn lại có đủ rõ và đủ ổn định để hệ thống thực hiện không?

Nếu nhân viên phải chép cùng số tiền qua ba bảng, cơ hội tốt có thể là dùng chung một nguồn dữ liệu. Tự động chép qua cả ba bảng chỉ làm nhanh hơn một thiết kế có khả năng gây lệch dữ liệu.

## 2. Bắt đầu từ vấn đề và bằng chứng

Một đề xuất công nghệ thường bắt đầu bằng giải pháp: “mua hệ thống”, “dùng bot” hoặc “thêm AI”. BA cần đưa cuộc trao đổi về kết quả nghiệp vụ.

Mẫu phát biểu cơ hội:

> Trong [phạm vi], [nhóm người dùng] gặp [vấn đề có bằng chứng], gây [tác động]. Thay đổi [một phần quy trình hoặc quyết định] có thể cải thiện [chỉ số], với điều kiện [giả định và giới hạn].

Ví dụ:

> Trong luồng đề nghị thanh toán nội bộ, phiếu được giao nhầm cấp và có thời gian chờ lớn. Chuẩn hóa dữ liệu đầu vào, kiểm tra điều kiện và tự động định tuyến có thể giảm sai cấp. Việc này không thay thế quyết định phê duyệt của trưởng bộ phận hoặc giám đốc.

Không nên biến lời nhận xét “duyệt chậm” thành kết luận rằng cần tự động duyệt. Chậm có thể do thiếu chứng từ, thiếu người nhận việc, lịch phê duyệt hoặc quy tắc không rõ. Mỗi nguyên nhân dẫn đến một thay đổi khác nhau.

### Bộ bằng chứng tối thiểu

| Cần biết | Cách thu thập | Dùng để quyết định |
|---|---|---|
| Khối lượng và biến động | Đếm phiếu theo ngày, tháng, bộ phận | Cơ hội có đủ lớn, có cao điểm không |
| Thời gian thao tác và thời gian chờ | Quan sát mẫu và nhật ký trạng thái | Đang lãng phí công sức hay bị tắc hàng chờ |
| Ngoại lệ và nguyên nhân trả lại | Phân loại hồ sơ lỗi, phỏng vấn người xử lý | Phần nào chuẩn hóa được, phần nào cần người |
| Quy tắc và người có quyền xác nhận | Tài liệu hiện hành và buổi xác nhận nghiệp vụ | Có đủ cơ sở cấu hình quyết định không |
| Chất lượng và nguồn dữ liệu | Kiểm tra trường trống, kiểu dữ liệu, mã trùng | Hệ thống có đủ đầu vào đáng tin cậy không |
| Quyền truy cập và trách nhiệm | Làm rõ ai xem, sửa, phê duyệt, xử lý lỗi | Có triển khai an toàn trong phạm vi cho phép không |

Ghi rõ bằng chứng là đo trực tiếp, lấy từ nhật ký hay chỉ là ước lượng của người dùng. Một mẫu nhỏ có thể gợi ý vấn đề nhưng chưa đại diện cho toàn bộ tháng.

## 3. Tình huống xuyên suốt: định tuyến phiếu thanh toán

Tất cả số liệu trong bài là **giả lập để học**, không phải số liệu của một tổ chức thực.

### 3.1. Quy tắc nghiệp vụ đã thống nhất

Áp dụng theo đúng thứ tự:

1. Số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

“Số tiền không hợp lệ” là lỗi đầu vào cần sửa, không phải quyết định từ chối khoản chi. Khi lỗi số tiền tồn tại, chưa xét việc chọn cấp duyệt, dù người gửi đã đính kèm tài liệu.

Trong tình huống này, “đủ chứng từ” là kết quả kiểm tra theo danh mục mà chủ quy trình đã xác nhận. **Có tệp đính kèm không tự động đồng nghĩa với đủ chứng từ.** Nếu chưa thể kiểm tra đầy đủ bằng hệ thống, một người kiểm tra và ghi nhận kết quả; hệ thống chỉ dùng kết quả ấy để định tuyến.

### 3.2. Mẫu nhật ký hiện trạng

Sáu phiếu dưới đây đều có số tiền hợp lệ và đã được xác nhận đủ chứng từ lúc 09:00 cùng một ngày làm việc. Mốc “hành động đầu tiên” là lần đầu người được giao phiếu thực sự nhận xét, duyệt hoặc trả lại, không phải thời điểm hệ thống gửi thông báo.

| Phiếu | Số tiền (đồng) | Cấp đầu tiên được giao | Hành động đầu tiên | Chờ lần đầu (phút) |
|---|---:|---|---|---:|
| P01 | 5.000.000 | Trưởng bộ phận | 09:10 | 10 |
| P02 | 19.999.999 | Giám đốc | 10:50 | 110 |
| P03 | 20.000.000 | Trưởng bộ phận | 09:30 | 30 |
| P04 | 45.000.000 | Giám đốc | 12:00 | 180 |
| P05 | 7.000.000 | Trưởng bộ phận | 09:20 | 20 |
| P06 | 25.000.000 | Giám đốc | 09:10 | 10 |

Định nghĩa hai chỉ số của mẫu:

- **Thời gian chờ lần đầu** = thời điểm hành động đầu tiên − thời điểm phiếu sẵn sàng định tuyến.
- **Tỷ lệ sai cấp lần đầu** = số phiếu có cấp đầu tiên được giao khác cấp phải giao / tổng số phiếu hợp lệ, đủ chứng từ đã được giao cấp lần đầu.

Kết quả:

- Tổng thời gian chờ: 10 + 110 + 30 + 180 + 20 + 10 = **360 phút**.
- Thời gian chờ trung bình: 360 / 6 = **60 phút/phiếu**.
- P02 và P03 sai cấp: 2 / 6 × 100% = **33,33%**.

Giao phiếu dưới ngưỡng lên giám đốc vẫn là sai cấp, dù không làm giảm thẩm quyền. Giao phiếu đúng 20 triệu cho trưởng bộ phận cũng sai vì điểm biên thuộc giám đốc.

Đây chỉ là chờ lần đầu, chưa bao gồm chờ do chuyển lại sau một lần giao sai. Không dùng nó để tuyên bố đã đo tổng thời gian hoàn thành quy trình. Hai phiếu sai cấp cũng chưa chứng minh toàn bộ thời gian chờ là do sai cấp.

### 3.3. Cần bổ sung dữ liệu nào?

Để đánh giá cơ hội thật sự, BA cần:

- Mẫu lớn hơn, bao phủ ngày thường, ngày cao điểm và các bộ phận.
- Thời gian nhân viên thực sự kiểm tra và nhập dữ liệu, tách khỏi thời gian phiếu nằm chờ.
- Số lần chuyển lại, thời gian đến quyết định cuối cùng và lý do chờ.
- Số phiếu bị lỗi số tiền hoặc thiếu chứng từ, không chỉ phiếu đã sẵn sàng định tuyến.
- Số phiếu chưa được xử lý tại thời điểm chốt báo cáo và tuổi của các phiếu đang chờ.

Nếu chỉ tính các phiếu đã có hành động, báo cáo có thể bỏ sót những phiếu đang mắc kẹt lâu nhất.

## 4. Chọn mức tự động hóa phù hợp

Không phải mọi bước đều nên chạy hoàn toàn tự động.

| Đặc điểm công việc | Cách xử lý phù hợp để xem xét |
|---|---|
| Quy tắc rõ, dữ liệu có cấu trúc, ngoại lệ thấp | Tự động kiểm tra hoặc thực hiện, kèm lưu vết |
| Quy tắc rõ nhưng đầu vào chưa đáng tin cậy | Chuẩn hóa và kiểm tra dữ liệu trước |
| Có thông tin khó đánh giá, hậu quả sai lớn | Hệ thống hỗ trợ, người xác nhận quyết định |
| Quy trình đổi liên tục, trách nhiệm chưa rõ | Làm rõ quy trình và quyền quyết định trước |
| Khối lượng thấp, bước thủ công rất ngắn | So sánh với chi phí vận hành giải pháp; có thể chưa cần tự động hóa |

Với tình huống thanh toán:

- Kiểm tra số nguyên dương là ứng viên tự động hóa tốt.
- So sánh ngưỡng 20 triệu là quyết định xác định được bằng quy tắc.
- Kiểm tra tính đầy đủ thực chất của chứng từ có thể cần người, tùy dữ liệu và khả năng kiểm tra.
- Chấp thuận khoản chi vẫn do cấp có thẩm quyền thực hiện theo quy tắc đã nêu.

BA không cần chọn ngay một sản phẩm. Trước hết cần xác định năng lực cần có: biểu mẫu có cấu trúc, kiểm tra dữ liệu, lưu kết quả kiểm tra chứng từ, bảng quyết định, hàng chờ và nhật ký.

## 5. Sàng lọc điều kiện bắt buộc trước khi chấm điểm

Một phương án hấp dẫn về lợi ích vẫn có thể chưa đủ điều kiện thực hiện. Điểm ưu tiên không thay thế điều kiện bắt buộc.

Ví dụ điều kiện cho sáng kiến này:

1. Có chủ quy trình xác nhận quy tắc và chịu trách nhiệm khi quy tắc thay đổi.
2. Có quyền sử dụng dữ liệu cần thiết trong phạm vi được cho phép.
3. Giữ đúng quyền phê duyệt, không tự chấp thuận khoản chi thay người.
4. Có cách phát hiện lỗi, ngừng tự động định tuyến và chuyển về xử lý thủ công.
5. Có dữ liệu tối thiểu để đo kết quả và truy vết một lần định tuyến.

Các trạng thái có thể là **đạt**, **chưa đủ bằng chứng**, **không đạt**. “Chưa đủ bằng chứng” không được xem là đạt. BA ghi hành động cần bổ sung thay vì gán điểm thấp rồi để lợi ích cao bù lại.

### Ba phương án giả lập

| Phương án | Phạm vi | Qua điều kiện bắt buộc? |
|---|---|---|
| A | Biểu mẫu số, dữ liệu có cấu trúc, nhân viên vẫn chọn cấp duyệt | Đạt trong giả định của bài |
| B | Phương án A, thêm kiểm tra đầu vào và tự động định tuyến sau khi xác nhận đủ chứng từ | Đạt trong giả định của bài |
| C | Tự động chấp thuận khoản chi sau khi kiểm tra số tiền và chứng từ | Không đạt: thay quyền phê duyệt đã quy định |

C bị loại khỏi bước chấm điểm. Điều này không có nghĩa mọi quyết định chấp thuận trong mọi tổ chức đều cấm tự động hóa. Nó có nghĩa **phương án C không phù hợp với phạm vi và thẩm quyền đã thống nhất trong tình huống này**.

### Ma trận ưu tiên minh họa

Giả sử các bên thống nhất thang 1–5, điểm càng cao càng thuận lợi:

- Giá trị nghiệp vụ: 35%.
- Khả năng triển khai: 25%.
- Khả năng kiểm soát, truy vết và phục hồi: 25%.
- Mức sẵn sàng tiếp nhận của người dùng: 15%.

| Tiêu chí | Trọng số | A | B |
|---|---:|---:|---:|
| Giá trị nghiệp vụ | 0,35 | 2 | 4 |
| Khả năng triển khai | 0,25 | 5 | 4 |
| Kiểm soát và phục hồi | 0,25 | 3 | 4 |
| Sẵn sàng tiếp nhận | 0,15 | 4 | 3 |
| **Tổng điểm** | **1,00** | **3,30** | **3,85** |

Công thức: tổng điểm = tổng của từng điểm tiêu chí × trọng số.

Các điểm ở đây là giả định phục vụ học tập, không phải kết quả khảo sát. Trong thực tế, mỗi điểm cần một lý do hoặc bằng chứng: khả năng hệ thống hiện có, số ngoại lệ, thời gian đào tạo, mức độ truy vết…

**Khuyến nghị trong giả định trên:** thử nghiệm B trong phạm vi nhỏ. B có giá trị cao hơn nhưng đòi hỏi người dùng tin vào cách định tuyến; cần cho họ xem lý do và có kênh báo sai.

Trước khi chốt, kiểm tra độ nhạy: nếu chi phí tích hợp hoặc chất lượng dữ liệu kém hơn dự kiến thì điểm B thay đổi thế nào? Nếu thay đổi nhỏ đã đảo thứ tự, ưu tiên bước khảo sát hoặc thử nghiệm rẻ để giảm bất định, chưa cam kết triển khai lớn.

## 6. Ước tính giá trị mà không phóng đại lợi ích

### 6.1. Phân biệt bốn loại thời gian

- **Thời gian thao tác:** người đang thực sự xử lý phiếu.
- **Thời gian chờ:** phiếu chưa được ai xử lý.
- **Thời gian làm lại:** công sức sửa lỗi, chuyển lại, nhập lại.
- **Thời gian hoàn tất:** từ điểm bắt đầu đã định nghĩa đến quyết định cuối cùng.

Giảm 60 phút chờ không đồng nghĩa tiết kiệm 60 phút lương. Người duyệt có thể đang làm việc khác trong khoảng chờ đó. Giá trị của việc giảm chờ cần gắn với tác động thật, chẳng hạn tránh trễ hạn, giảm khiếu nại hoặc đáp ứng cam kết dịch vụ.

### 6.2. Ví dụ tính năng lực được giải phóng

Giả sử để lập phương án ban đầu:

| Dữ kiện | Giá trị giả lập |
|---|---:|
| Phiếu đủ điều kiện mỗi tháng | 600 |
| Thời gian kiểm tra và định tuyến thủ công hiện tại | 6 phút/phiếu |
| Thời gian còn lại sau thay đổi | 1,5 phút/phiếu |
| Giá trị quy đổi một giờ công | 100.000 đồng/giờ |
| Chi phí triển khai một lần | 30.000.000 đồng |
| Chi phí vận hành tăng thêm mỗi tháng | 2.000.000 đồng |

Tính toán:

~~~text
Thời gian giảm mỗi tháng
= 600 × (6 − 1,5) / 60
= 45 giờ

Giá trị năng lực giải phóng mỗi tháng
= 45 × 100.000
= 4.500.000 đồng

Giá trị ròng vận hành mỗi tháng, nếu sử dụng được toàn bộ năng lực này
= 4.500.000 − 2.000.000
= 2.500.000 đồng

Thời gian hoàn vốn đơn giản theo giá trị quy đổi
= 30.000.000 / 2.500.000
= 12 tháng
~~~

Kết quả **không phải lời hứa tiết kiệm tiền mặt**. Nếu không giảm chi trả hay chuyển được giờ công sang việc có giá trị, khoản 4,5 triệu chỉ là năng lực tiềm năng.

Ví dụ thận trọng: nếu chỉ sử dụng hữu ích được 50% năng lực, lợi ích quy đổi còn 2,25 triệu/tháng. Trừ 2 triệu vận hành, còn 0,25 triệu/tháng; hoàn vốn đơn giản thành 120 tháng. Điều này cho thấy cần xác nhận cách sử dụng giờ công, không chỉ đo thao tác nhanh hơn.

Phép tính này chưa xét giá trị thời gian của tiền, thay đổi khối lượng hoặc các lợi ích khác. Nếu giá trị ròng vận hành không dương thì không có thời gian hoàn vốn theo mô hình này.

### 6.3. Các khoản thường bị bỏ quên

- Làm sạch dữ liệu và chuyển đổi dữ liệu cũ.
- Tích hợp, quản lý tài khoản và phân quyền.
- Kiểm thử quy tắc, xử lý sự cố và cập nhật khi chính sách thay đổi.
- Đào tạo, hướng dẫn và thời gian vận hành song song.
- Theo dõi ngoại lệ và hỗ trợ người dùng.

Không cộng lợi ích giảm thao tác với lợi ích giảm làm lại nếu hai ước tính cùng bao gồm một khoảng công sức. Không biến tỷ lệ sai cấp của sáu phiếu thành chi phí cả năm khi chưa có mẫu đủ đại diện.

## 7. Từ khuyến nghị sang thử nghiệm có kiểm soát

Một thử nghiệm tốt phải trả lời được cả “có nhanh hơn không?” và “có làm sai hoặc đẩy việc sang chỗ khác không?”.

### 7.1. Thiết kế phạm vi

Ví dụ kế hoạch thử nghiệm:

- Chọn một bộ phận có khối lượng ổn định và người phụ trách sẵn sàng tham gia.
- Chỉ thử tự động kiểm tra và định tuyến; không tự phê duyệt.
- Ban đầu cho hệ thống chạy đối chiếu: tạo cấp đề xuất nhưng chưa tự chuyển phiếu. Người phụ trách so sánh với kết quả đúng theo quy tắc.
- Khi các ca kiểm thử đạt và chủ quy trình đồng ý, mới bật định tuyến trong phạm vi đã thống nhất.
- Có nút hoặc cách vận hành để ngừng định tuyến tự động mà không mất phiếu.

Một người vẫn phải chịu trách nhiệm kiểm tra chứng từ nếu hệ thống chưa làm được. Không âm thầm chuyển công việc này sang người đề nghị rồi tuyên bố đã tiết kiệm công sức.

### 7.2. Nhật ký tối thiểu

Mỗi lần xử lý cần truy vết được:

- Mã phiếu và lần gửi hoặc lần sửa.
- Số tiền dùng để ra quyết định, kết quả kiểm tra số tiền.
- Kết quả kiểm tra chứng từ, người hoặc cơ chế xác nhận.
- Phiên bản quy tắc, kết quả định tuyến và lý do.
- Mốc sẵn sàng định tuyến, mốc giao cấp, mốc hành động đầu tiên.
- Lỗi, chuyển thủ công, điều chỉnh và người thực hiện.

Nếu số tiền thay đổi sau khi đã định tuyến, phải kiểm tra lại theo quy trình đã thống nhất, không giữ kết quả cũ. Nếu hệ thống không ghi được kết quả hoặc không xác định được đầu vào, đưa phiếu vào hàng chờ xử lý ngoại lệ, không mặc định chọn một cấp.

Việc gửi lại cùng một lần xử lý không được tạo nhiều phiếu trong hàng chờ. Khi khảo sát, BA cần xác định mã nhận diện và cách phân biệt một lần gửi lại với một lần sửa nội dung.

### 7.3. Tiêu chí đánh giá và hàng rào an toàn

Ví dụ mục tiêu để các bên thảo luận, không phải chuẩn chung:

| Mặt đánh giá | Chỉ số hoặc điều kiện đề xuất |
|---|---|
| Đúng quy tắc | Toàn bộ ca kiểm thử bắt buộc cho kết quả đúng trước khi bật |
| Đúng cấp | Không có phiếu sai cấp trong mẫu thử được đối chiếu đầy đủ |
| Chờ | Chờ lần đầu trung bình giảm ít nhất 30% so với mẫu nền tương đương |
| Công sức | Thời gian thao tác trung bình còn không quá 1,5 phút/phiếu |
| An toàn đầu vào | Phiếu lỗi số tiền hoặc thiếu chứng từ không được đưa vào hàng chờ duyệt |
| Quan sát được | Mọi lần định tuyến đều có lý do và phiên bản quy tắc |
| Không chuyển gánh nặng | Theo dõi thêm công sức bổ sung hồ sơ và xử lý ngoại lệ |

Nếu nền so sánh đúng là 60 phút, mục tiêu giảm 30% tương ứng không quá **42 phút**. Tuy nhiên mẫu sáu phiếu chỉ dùng minh họa; trước thử nghiệm thật cần lấy mẫu nền đủ đại diện.

Báo cáo phải nêu số phiếu, khoảng thời gian, thành phần mẫu, phiếu chưa hoàn tất và ngoại lệ. Không kết luận từ một ngày ít phiếu so với một ngày cao điểm.

**Điều kiện dừng:** phát hiện chọn sai cấp, định tuyến khi chưa đủ điều kiện hoặc mất khả năng truy vết thì ngừng tự động định tuyến trong phạm vi bị ảnh hưởng, chuyển sang xử lý có người kiểm soát và điều tra trước khi bật lại. Không coi “chưa có ai phàn nàn” là bằng chứng an toàn.

## 8. Bài thực hành

### Đề bài

Bạn là BA đề xuất cải tiến luồng thanh toán theo đúng quy tắc tại mục 3. Không thay đổi ngưỡng hoặc quyền phê duyệt.

#### Phần A: đánh giá cơ hội

Dùng nhật ký sáu phiếu và các giả định chi phí trong bài:

1. Viết phát biểu cơ hội trong tối đa bốn câu, phân biệt vấn đề đã có bằng chứng với giả thuyết cần kiểm tra.
2. Tính thời gian chờ trung bình và tỷ lệ sai cấp lần đầu. Giải thích mẫu số của từng chỉ số.
3. Nêu ít nhất ba dữ liệu còn thiếu trước khi quyết định triển khai.
4. Chọn A, B hoặc C. Áp dụng điều kiện bắt buộc trước, sau đó sử dụng ma trận ưu tiên.
5. Tính giờ công giảm mỗi tháng, giá trị ròng quy đổi và thời gian hoàn vốn theo hai mức sử dụng năng lực 100% và 50%.
6. Đề xuất một phạm vi thử nghiệm, một chỉ số giá trị và một điều kiện dừng.

#### Phần B: chứng minh quy tắc không bị đổi khi tự động hóa

Các số tiền dưới đây là **giá trị dữ liệu**, không phải chuỗi hiển thị tiền tệ. `1000.5` nghĩa là một nghìn phẩy năm đồng; `abc` không phải số.

| Ca | Số tiền đầu vào | Chứng từ |
|---|---|---|
| T01 | -1000 | Thiếu |
| T02 | 0 | Đủ |
| T03 | 1000.5 | Đủ |
| T04 | abc | Thiếu |
| T05 | 25000000 | Thiếu |
| T06 | 19999999 | Đủ |
| T07 | 20000000 | Đủ |
| T08 | 20000001 | Đủ |

Với từng ca, ghi một kết quả duy nhất: lỗi số tiền, yêu cầu bổ sung chứng từ, chuyển trưởng bộ phận hoặc chuyển giám đốc. Giải thích vì sao T01 không được xử lý giống T05.

**Sản phẩm nộp:** một trang đề xuất cơ hội và một bảng kết quả tám ca. Đề xuất phải nêu rõ điều hệ thống không được tự làm.

## 9. Tự đối chiếu

### Phần A

- Vấn đề quan sát được trong mẫu: chờ trung bình 60 phút và sai cấp 2/6, tức 33,33%. Mẫu này chưa chứng minh nguyên nhân chờ, chưa đại diện mọi bộ phận và chưa đo tổng thời gian hoàn tất.
- Trung bình dùng sáu phiếu đã có hành động đầu tiên. Tỷ lệ sai cấp dùng sáu phiếu hợp lệ, đủ chứng từ đã được giao cấp lần đầu. Phiếu lỗi đầu vào không thuộc mẫu số sai cấp; cần chỉ số riêng theo dõi việc chặn đầu vào.
- Có thể bổ sung thời gian thao tác thực, khối lượng theo kỳ, nguyên nhân chờ, công sức làm lại, phiếu tồn chưa xử lý và chất lượng kết quả kiểm tra chứng từ.
- C không qua điều kiện bắt buộc. Trong giả định chấm điểm, B đạt 3,85 so với A 3,30; chọn thử B trước khi cam kết triển khai lớn.
- Năng lực giảm: 45 giờ/tháng. Với mức sử dụng 100%, giá trị ròng quy đổi 2,5 triệu/tháng, hoàn vốn đơn giản 12 tháng. Với 50%, còn 0,25 triệu/tháng và 120 tháng.
- Thử nghiệm hợp lý có thể bắt đầu ở một bộ phận, chạy đối chiếu trước khi tự chuyển phiếu. Dừng khi phát hiện sai cấp hoặc đưa phiếu chưa đủ điều kiện vào duyệt.

Một bài làm tốt không chỉ lặp các con số. Nó nêu được giả định nào cần xác minh để những con số có ý nghĩa.

### Phần B

| Ca | Kết quả đúng | Lý do |
|---|---|---|
| T01 | Lỗi số tiền | Số âm; dừng ở kiểm tra đầu vào |
| T02 | Lỗi số tiền | Không phải số dương |
| T03 | Lỗi số tiền | Không phải số nguyên |
| T04 | Lỗi số tiền | Không phải số |
| T05 | Yêu cầu bổ sung chứng từ | Số tiền hợp lệ nhưng thiếu chứng từ; chưa chọn cấp |
| T06 | Chuyển trưởng bộ phận | Hợp lệ, đủ chứng từ, dưới 20 triệu |
| T07 | Chuyển giám đốc | Hợp lệ, đủ chứng từ, đúng ngưỡng 20 triệu |
| T08 | Chuyển giám đốc | Hợp lệ, đủ chứng từ, trên 20 triệu |

T01 và T05 cùng thiếu chứng từ nhưng khác điểm dừng: T01 chưa qua kiểm tra số tiền, còn T05 đã qua. Nếu chỉ kiểm tra số tiền rồi lập tức so ngưỡng, T05 sẽ bị đưa sai vào hàng chờ giám đốc.

## 10. Mẫu hồ sơ cơ hội ngắn cho BA

~~~text
Tên cơ hội:
Chủ quy trình và người xác nhận quy tắc:
Vấn đề, bằng chứng và độ tin cậy của mẫu:
Phạm vi bao gồm / không bao gồm:
Quy trình hiện tại và điểm cần bỏ hoặc đơn giản hóa:
Quyết định nào được tự động hóa:
Đầu vào bắt buộc và nguồn dữ liệu:
Điều kiện bắt buộc, bằng chứng đạt / chưa đạt:
Các phương án và lý do ưu tiên:
Giá trị, chi phí, giả định và độ nhạy:
Rủi ro, xử lý ngoại lệ và cách quay về thủ công:
Kế hoạch thử nghiệm:
Chỉ số nền, mục tiêu, người đo và thời điểm đánh giá:
Điều kiện mở rộng / điều chỉnh / dừng:
~~~

## Ghi nhớ

- Số hóa không đồng nghĩa với cải tiến, và định tuyến không đồng nghĩa với phê duyệt.
- Làm rõ dữ liệu, thứ tự quy tắc và trách nhiệm trước khi tự động hóa.
- Loại phương án không đủ điều kiện trước khi chấm điểm ưu tiên.
- Đo riêng công sức, thời gian chờ và sai cấp; lợi ích quy đổi chưa chắc là tiền tiết kiệm.
- Mở rộng dựa trên thử nghiệm có bằng chứng và cơ chế kiểm soát, không chỉ dựa trên trình diễn chạy nhanh.
