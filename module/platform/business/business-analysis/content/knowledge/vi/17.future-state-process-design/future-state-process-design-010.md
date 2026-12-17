# Xác định chỉ số và điều kiện để chấp nhận trạng thái mục tiêu

Một mô hình To-Be không được chấp nhận chỉ vì ít bước hơn hoặc người tham gia thấy hợp lý. Cần biết trạng thái mục tiêu phải tạo ra kết quả gì, đo bằng dữ liệu nào và điều kiện nào cho phép kết luận đã đạt trong phạm vi được xem xét.

BA cần nối mục tiêu cải tiến với chỉ số, quy tắc nghiệp vụ, ca kiểm chứng và bằng chứng vận hành. Nếu chỉ theo dõi thời gian trung bình, quy trình có thể trông nhanh hơn trong khi còn phiếu bị phân sai cấp hoặc chờ rất lâu nhưng chưa bắt đầu. Nếu đặt ngưỡng mà không có nguồn xác nhận, một con số giả định có thể bị hiểu nhầm thành SLA.

Bài học dùng tình huống phân luồng phiếu giả lập. Các ngưỡng thử nghiệm được nêu riêng để luyện đánh giá chấp nhận; chúng không phải chỉ tiêu hoặc chính sách của một tổ chức thực tế.

## 1. Phân biệt mục tiêu, chỉ số, ngưỡng và điều kiện chấp nhận

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Mục tiêu | Muốn thay đổi kết quả nào và vì sao? | Giảm phân sai cấp, làm rõ và giảm chờ sau phân công |
| Chỉ số | Quan sát kết quả bằng đại lượng nào? | Tỷ lệ sai cấp lần đầu, thời gian chờ, tuổi chờ mở |
| Giá trị nền | Hiện trạng đo được là bao nhiêu trong phạm vi nào? | Hai lần sai trên tám lượt đủ điều kiện |
| Ngưỡng mục tiêu | Giá trị nào được mong muốn hoặc yêu cầu, do đâu xác nhận? | Một ngưỡng thời gian giả lập dành cho kỳ thử nghiệm |
| Điều kiện chấp nhận | Cần đồng thời thỏa điều gì để kết luận đạt? | Quy tắc đúng, dữ liệu đủ và các ngưỡng thử nghiệm đã thống nhất đạt |
| Bằng chứng | Lấy gì để chứng minh? | Ca kiểm chứng, log liên kết đúng lượt/lần phân công và báo cáo có mốc chốt |

Chỉ số không tự là tiêu chí chấp nhận. Biết trung bình chờ là 13 phút chưa đủ kết luận đạt nếu chưa có định nghĩa phạm vi, dữ liệu và ngưỡng được xác nhận.

Ngưỡng cũng không thay thế điều kiện bắt buộc. Không dùng việc giảm chờ để bù cho sai thẩm quyền hoặc bỏ qua chứng từ. Một bảng điểm tổng cao không làm các vi phạm đó trở nên phù hợp.

## 2. Tách điều kiện theo quy tắc khỏi mục tiêu cần thống nhất

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Ba quy tắc đầu tạo căn cứ rõ để kiểm chứng hành vi. Quy tắc thứ tư yêu cầu đo nhưng chưa cho một ngưỡng thời gian đạt, tỷ lệ sai cấp cho phép hoặc SLA.

Chưa có danh mục chứng từ, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí phê duyệt cuối cùng. Nếu phạm vi là phân luồng, kết quả cần xác nhận là đủ điều kiện và đúng cấp; không tự tuyên bố đã duyệt hoặc thanh toán.

Có thể phân loại:

| Loại điều kiện | Cách sử dụng |
|---|---|
| Hành vi theo quy tắc đã cung cấp | Dùng trực tiếp làm đáp án cho ca kiểm chứng trong phạm vi |
| Ngưỡng hiệu suất/chất lượng vận hành chưa có | Đề xuất có căn cứ, ghi rõ giả định và người cần xác nhận trong thực tế |
| Điều kiện dữ liệu | Xác định đủ dữ liệu nào để tính và kết luận, không tạo mốc sự kiện giả |
| Sẵn sàng vận hành | Xác nhận quyền, trách nhiệm, hướng dẫn, nguồn lực và xử lý ngoại lệ theo phạm vi |
| Phần ngoài phạm vi | Không dùng kết quả phần đang làm để suy ra đã đạt toàn bộ quy trình |

Nếu muốn đặt mục tiêu “chờ dưới 20 phút”, cần biết đó là trung bình, mọi lượt hay một phân vị; tính từ mốc nào; có gồm giờ ngoài lịch không; áp dụng cho nhóm nào; và ai đã xác nhận. Không viết ngắn một câu rồi để mỗi bên hiểu khác nhau.

## 3. Viết thẻ định nghĩa cho từng chỉ số

Một thẻ chỉ số nên có ít nhất:

- Tên và mục đích quyết định.
- Đơn vị đếm, phạm vi và kỳ quan sát.
- Công thức, tử số/mẫu số hoặc hai mốc thời gian.
- Điều kiện đưa vào, loại ra và trường hợp chưa xác minh.
- Nguồn dữ liệu, khóa liên kết và ý nghĩa timestamp.
- Cách xử lý lượt bổ sung, phân công lại và việc còn mở.
- Giá trị nền, ngưỡng nếu đã có và nguồn xác nhận ngưỡng.
- Người chịu trách nhiệm cung cấp/diễn giải theo cơ cấu thực tế.

“Đo tỷ lệ lỗi” hoặc “theo dõi thời gian xử lý” chưa đủ. Cần phân biệt phiếu độc nhất, lượt gửi và lần phân công. Một phiếu có hai lượt bổ sung không được tự tính thành ba phiếu mới; khi tính tải kiểm tra, lại không được bỏ các lượt đã thực hiện.

Cũng cần phân biệt thời điểm nghiệp vụ xảy ra với thời điểm hệ thống nhận bản tin. Nếu thông điệp đến muộn hoặc sai thứ tự, không lấy thứ tự nhận làm sự thật về hành vi mà chưa đối soát.

## 4. Định nghĩa tỷ lệ sai cấp lần đầu

Định nghĩa dùng trong bài:

> Tỷ lệ sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Trong đó “hợp lệ, đủ chứng từ” được xác định bằng dữ liệu tại thời điểm áp dụng, không lấy trạng thái cuối gán ngược cho trước đó.

| Trường hợp | Cách xử lý trong chỉ số này |
|---|---|
| Tiền sai, chưa chọn cấp | Không thuộc mẫu số; kiểm tra riêng kiểm soát đầu vào |
| Tiền hợp lệ, thiếu chứng từ, trả trước chọn cấp | Không thuộc mẫu số |
| Thiếu chứng từ nhưng đã chọn cấp | Ghi vi phạm thứ tự riêng; không che vấn đề vì ngoài mẫu số sai cấp |
| Hợp lệ, đủ chứng từ, phân công đầu tiên sai rồi sửa | Vẫn sai theo định nghĩa lần đầu |
| Chưa biết chứng từ tại lúc phân công | Chưa xác minh điều kiện, không tự coi là đủ/đúng |
| Còn chờ sau phân công nhưng cấp đã biết | Có thể thuộc mẫu số sai cấp dù chưa có thời gian chờ hoàn tất |

Tỷ lệ này đo chất lượng phân công, không tự đo quyền của người đã thực hiện thao tác duyệt cuối cùng. Muốn đo phê duyệt không đủ quyền cần danh tính, ngữ cảnh quyền và hành vi duyệt thực tế.

Không chỉ báo phần trăm: cần nêu số sai, mẫu số và trường hợp chưa đủ bằng chứng. Không cộng tỷ lệ sai cấp với tỷ lệ thiếu chứng từ hoặc tỷ lệ dữ liệu thiếu khi các mẫu số khác nhau.

## 5. Định nghĩa chờ đã hoàn tất và tuổi chờ mở

Với cùng lần phân công:

> Chờ sau phân công = lúc người được phân công bắt đầu xử lý − lúc phân công.

Chỉ khi có mốc bắt đầu mới có thời gian chờ hoàn tất. Nếu chưa bắt đầu tại mốc chốt:

> Tuổi chờ mở = mốc chốt − lúc phân công.

Hai đại lượng phải được báo riêng. Không đặt chờ của lượt còn mở bằng 0, không lấy mốc chốt làm mốc bắt đầu và không đưa tuổi chờ mở vào trung bình đã hoàn tất như thể đó là thời gian cuối cùng.

Nếu đo lần phân công đầu tiên, một lượt sai cấp có thể đã bắt đầu ở người sai. Chỉ số này vẫn đo đúng định nghĩa người nhận lần đầu nhưng không có nghĩa đã tới đúng cấp. Nếu mục tiêu là chờ tới lúc đúng cấp bắt đầu, phải có mốc tương ứng và định nghĩa khác.

### Chọn cách tổng hợp phù hợp

Trung bình giúp nhìn tổng thể nhưng có thể che một lượt rất lâu. Khi dữ liệu đủ, có thể xem trung vị/phân vị theo phương pháp tính được công bố, số lượt còn chờ và tuổi chờ lớn nhất hoặc phân bố tuổi chờ.

Không dùng một tập rất nhỏ để hứa rằng phân vị đại diện cho toàn bộ hoạt động. Không trộn thời gian thao tác với thời gian chờ hoặc lấy phần trăm giảm chờ để gọi là phần trăm tăng năng lực.

Kỳ quan sát cần rõ: chọn theo tiếp nhận, theo phân công hay theo hoàn tất sẽ cho tập khác nhau. Nếu chỉ lấy những lượt đã bắt đầu nhanh trước mốc chốt, có thể bỏ ngoài những lượt đang chờ lâu nhất.

## 6. Xác định dữ liệu cần để chấp nhận kết quả đo

| Dữ liệu | Dùng để làm gì? | Lỗi cần tránh |
|---|---|---|
| Mã phiếu, mã lượt | Xác định đúng đơn vị và liên kết bổ sung | Nhân đôi phiếu hoặc gộp nhầm nhiều lượt |
| Định danh lần phân công | Nối phân công với người nhận bắt đầu | Ghép mốc bắt đầu của lần khác |
| Tiền và kết quả kiểm tra | Đánh giá điều kiện đầu vào/ngưỡng | Lấy giá trị sửa sau làm giá trị tại quyết định cũ |
| Kết quả chứng từ | Chứng minh đủ trước chọn cấp | Mặc định thiếu log là đủ hoặc thiếu hồ sơ |
| Cấp thực tế, phiên bản quy tắc | Đối chiếu cấp đúng/thực tế | Dùng nhãn To-Be thay cho bằng chứng vận hành |
| Thời điểm phân công/bắt đầu | Tính chờ | Dùng thời điểm nhận log thay cho thời điểm hành vi khi chưa đối soát |
| Mốc chốt, trạng thái mở | Báo tuổi chờ | Tạo mốc bắt đầu giả ở lúc chốt |
| Nguồn và chất lượng dữ liệu | Xác định khả năng kết luận | Xóa bất nhất hoặc trường hợp khó rồi chỉ báo tập sạch |

Không phải mọi ô trống đều là lỗi dữ liệu. Phiếu tiền không hợp lệ có thể chưa kiểm tra chứng từ; lượt còn chờ chưa có mốc bắt đầu là đúng trạng thái. Điều cần là biết trường nào bắt buộc trong điều kiện nào.

Nếu thiếu nguồn để xác nhận một nhánh, kết luận là chưa đủ bằng chứng trong phạm vi đó. Không tự đánh dấu điều kiện chấp nhận đạt chỉ vì báo cáo không tìm thấy lỗi.

Ví dụ độc lập về đơn vị đếm: đơn hàng 900.000 đồng có hai yêu cầu hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu cả hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Số lần nhận thông điệp có thể là ba nhưng không phải ba yêu cầu hoàn duy nhất. Chỉ số và điều kiện chống tác động trùng phải dùng đúng định danh; ví dụ này không được cộng vào mẫu số phân luồng phiếu.

## 7. Chuyển quy tắc thành ca chấp nhận hành vi

Các ca dưới đây kiểm chứng phần quy tắc đã biết. Chúng không tự bao phủ mọi hành vi của hệ thống thực tế.

| Mã | Đầu vào | Kết quả phải thấy trong phạm vi |
|---|---|---|
| A01 | Số tiền 0 | Không đi tiếp như tiền hợp lệ; không chọn cấp |
| A02 | Số tiền âm | Không chọn cấp |
| A03 | Số tiền dương không nguyên, ví dụ 1,5 đồng | Không chọn cấp; đây là giá trị số thập phân, chưa quy định định dạng chuỗi |
| A04 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| A05 | 20.000.000 đồng, đủ chứng từ | Giám đốc |
| A06 | 20.000.001 đồng, đủ chứng từ | Giám đốc |
| A07 | 25.000.000 đồng, thiếu chứng từ | Trả bổ sung trước chọn cấp; không chọn sẵn giám đốc |
| A08 | Tiền hợp lệ, chưa xác minh được chứng từ | Không mặc định đủ; hành vi cụ thể cần được xác nhận trước đặc tả đầy đủ |

Với A01–A03, cách thông báo/trả/giữ cụ thể còn chưa được cung cấp. Tiêu chí chắc chắn là không dùng dữ liệu đó để đi tới chọn cấp như phiếu hợp lệ.

Với A07, không chỉ kiểm tra trạng thái cuối đã trả bổ sung. Cần chứng minh thứ tự: không có quyết định chọn cấp trước đó. Một hệ thống chọn sai rồi sửa cuối cùng vẫn không đáp ứng chất lượng lần đầu theo mục tiêu liên quan.

Nếu có bản bổ sung làm thay đổi tiền, cần kiểm tra lại tiền trước chứng từ theo phạm vi thiết kế. Nếu có quyền duyệt thay hoặc thao tác lặp, cần các ca dựa vào chính sách/định danh thực tế sau khi được xác nhận, không tự tạo quyền mới để có ca kiểm thử.

## 8. Lập bộ điều kiện chấp nhận theo từng lớp

Có thể tổ chức bộ điều kiện thành bốn lớp:

| Lớp | Nội dung | Ý nghĩa khi chưa đạt |
|---|---|---|
| Hành vi và quy tắc | Các ca trong phạm vi đáp ứng đúng tiền, chứng từ và ngưỡng | Cần sửa; lợi ích thời gian không bù cho vi phạm |
| Dữ liệu và đo lường | Định danh, mốc thời gian, mẫu số và phần thiếu đủ rõ để kết luận | Chưa đủ bằng chứng về kết quả đo |
| Hiệu quả mục tiêu | Các ngưỡng đã được thống nhất cho kỳ/phạm vi đạt | Chưa đạt mục tiêu hiệu quả đó, dù phần chức năng có thể đúng |
| Sẵn sàng vận hành | Quyền, người nhận, hướng dẫn, nguồn lực và ngoại lệ được xác nhận | Chưa thể suy từ thử nghiệm chức năng sang vận hành đầy đủ |

Các lớp cần được đọc cùng nhau, không lấy điểm trung bình để che một điều kiện bắt buộc chưa đạt. Một cuộc kiểm tra giới hạn có thể xác nhận “đạt các ca phân luồng đã nêu”, chưa phải “toàn bộ trạng thái tương lai đã sẵn sàng”.

Nếu có nội dung chưa rõ, phải ghi ai có trách nhiệm xác nhận trong cơ cấu thực tế và bằng chứng cần có. Không tự gán người phê duyệt hoặc mặc định im lặng là chấp thuận.

## 9. Ví dụ nền và kỳ thử nghiệm giả lập

### 9.1. Phạm vi dữ liệu

Có hai kỳ giả lập: nền và thử nghiệm. Mỗi kỳ có 12 lượt khác nhau, cùng định nghĩa lượt và cách xác định lần phân công đầu tiên. Không gộp hai kỳ thành một tỷ lệ duy nhất để thay cho so sánh.

Mỗi kỳ gồm:

- 2 lượt tiền không hợp lệ được chặn trước đi tiếp.
- 2 lượt tiền hợp lệ nhưng thiếu chứng từ, được trả trước chọn cấp.
- 8 lượt tiền hợp lệ, đủ chứng từ, có phân công đầu tiên.

Dữ liệu điều kiện, cấp và thời gian trong bài được giả định đầy đủ tới mốc chốt của từng kỳ, với cùng cơ sở thời gian. Trong nhóm tám lượt, sáu lượt đã bắt đầu ở người nhận lần đầu, hai lượt còn mở. Những số lượng giống nhau giúp luyện phép tính nhưng chưa chứng minh mọi đặc điểm hồ sơ, nguồn lực và thời điểm đều tương đương.

### 9.2. Các số liệu

| Chỉ tiêu nguồn | Kỳ nền | Kỳ thử nghiệm |
|---|---|---|
| Lượt hợp lệ, đủ chứng từ có phân công đầu tiên | 8 | 8 |
| Lượt phân sai cấp lần đầu trong nhóm đó | 2 | 0 |
| Chờ của sáu lượt đã bắt đầu, phút | 10, 15, 20, 25, 30, 50 | 8, 10, 12, 14, 16, 18 |
| Tuổi chờ của hai lượt còn mở, phút | 40, 60 | 20, 90 |
| Các ca hành vi theo quy tắc trong bộ kiểm chứng đã chốt cho mô phỏng | Được dùng để xác định điểm cần sửa | Giả định đều cho kết quả đúng trong phạm vi bộ ca |

Chờ trong bảng đo người nhận lần đầu. Nếu kỳ nền có lượt bắt đầu ở cấp sai, không được diễn giải toàn bộ các số này thành chờ tới khi đúng cấp bắt đầu. Dữ liệu đó cần một phép đo bổ sung.

### 9.3. Ngưỡng chỉ dùng cho bài tập

Để luyện quyết định chấp nhận, giả định nhóm trong mô phỏng đã chọn đồng thời các điều kiện sau:

1. Các ca hành vi đã chốt cho phạm vi kiểm chứng phải có kết quả đúng theo quy tắc.
2. Trong tám lượt đủ điều kiện của kỳ thử nghiệm, không có lần phân công đầu tiên sai cấp.
3. Trung bình chờ đã hoàn tất của nhóm đã bắt đầu không quá 20 phút.
4. Không có lượt còn mở nào có tuổi chờ quá 60 phút tại mốc chốt.
5. Dữ liệu bắt buộc cho các kết luận trong phạm vi phải được xác minh; trạng thái mở không bị biến thành dữ liệu hoàn tất giả.

Các giá trị 20 phút, 60 phút và yêu cầu số sai bằng 0 trong tập thử là **giả định chấp nhận của bài tập**, không phải SLA hay mục tiêu vận hành đã được cung cấp cho một tổ chức. Ngoài môi trường học tập, cần xác nhận cơ sở và phạm vi áp dụng trước khi dùng.

Thông tin sẵn sàng về người dùng, quyền duyệt thay, danh mục chứng từ và xử lý ngoại lệ ngoài phạm vi bộ ca chưa được cung cấp đầy đủ. Không tự đánh dấu cả lớp vận hành đạt chỉ vì các con số trên có thể tính được.

## 10. Đánh giá kết quả mà không bỏ các lượt đang mở

### 10.1. Sai cấp

Kỳ nền: 2/8 = 25%. Kỳ thử nghiệm: 0/8 = 0%. Chênh lệch là giảm 25 điểm phần trăm trong hai tập giả lập.

Không có lỗi trên tám lượt không chứng minh xác suất sai của mọi trường hợp tương lai bằng 0. Cần giữ phạm vi, cơ cấu và mức bằng chứng khi báo cáo. Điều kiện số 2 của mô phỏng đạt, nhưng không được mở rộng kết luận hơn dữ liệu.

### 10.2. Chờ đã hoàn tất

Kỳ nền: (10+15+20+25+30+50)/6 = 150/6 = 25 phút.

Kỳ thử nghiệm: (8+10+12+14+16+18)/6 = 78/6 = 13 phút.

Trung bình của nhóm đã bắt đầu giảm 12 phút, tương ứng 48% so với 25 phút. Điều kiện trung bình không quá 20 phút trong mô phỏng đạt.

Đây không phải phần trăm giảm thời gian xuyên suốt toàn bộ quy trình, không phải giảm của mọi lượt và chưa chứng minh nguyên nhân do một thay đổi cụ thể. Cần xem tính so sánh của hai kỳ và các thay đổi đồng thời.

### 10.3. Các lượt mở

Kỳ thử nghiệm còn hai tuổi chờ là 20 và 90 phút. Lượt 90 phút vượt ngưỡng minh họa 60 phút, nên điều kiện số 4 không đạt.

Không đưa 90 vào trung bình 13 như một thời gian hoàn tất, cũng không bỏ qua vì “chưa bắt đầu thì chưa tính”. Cách báo đúng là trình bày hai nhóm riêng, với số lượng và mốc chốt.

Trung bình đã hoàn tất đẹp hơn nhưng còn trường hợp mở lớn tuổi hơn. Vì các điều kiện mô phỏng phải đồng thời đạt, chưa thể chấp nhận mục tiêu hiệu suất đầy đủ theo bộ điều kiện đã cho.

### 10.4. Phạm vi kết luận

Có thể ghi:

> Kỳ thử nghiệm đáp ứng bộ ca phân luồng đã chốt, không ghi nhận sai cấp trong tám lượt đủ điều kiện và có chờ trung bình đã hoàn tất 13 phút. Tuy nhiên còn một lượt mở tuổi chờ 90 phút, vượt ngưỡng minh họa 60 phút, nên chưa đạt đầy đủ điều kiện hiệu suất của mô phỏng. Thông tin vận hành ngoài phạm vi vẫn cần xác nhận.

Cách viết này không phủ nhận kết quả đã đạt và cũng không biến kết quả một phần thành chấp nhận toàn bộ To-Be.

## 11. Thiết kế kế hoạch kiểm chứng trước khi triển khai

Kế hoạch nên được viết đủ rõ trước khi xem kết quả để tránh đổi mẫu hoặc ngưỡng chỉ nhằm làm báo cáo đạt.

| Nội dung | Câu hỏi cần chốt |
|---|---|
| Phiên bản | Mô hình, quy tắc và cấu hình nào được kiểm chứng? |
| Phạm vi | Loại phiếu, đơn vị, thời gian và ranh giới nào nằm trong quyết định? |
| Cách chọn trường hợp | Chọn theo tiếp nhận, phân công hay cách khác? Có bao gồm việc còn mở không? |
| So sánh | Cơ cấu tiền/hồ sơ, tải và nguồn lực khác nhau thế nào giữa các kỳ? |
| Dữ liệu | Nguồn, khóa liên kết, mốc thời gian và quy tắc đối soát là gì? |
| Tiêu chí | Điều kiện nào bắt buộc, ngưỡng nào đã được xác nhận, điều gì còn giả định? |
| Ngoại lệ | Thiếu dữ liệu, sự cố và trường hợp ngoài phạm vi được báo thế nào? |
| Quyết định | Ai có trách nhiệm kết luận trong cơ cấu thực tế và bằng chứng nào cần giữ? |

Nếu chưa đủ dữ liệu, có thể kết luận chưa đánh giá được và xác định bước bổ sung. Không điền kết quả đạt vì công cụ không báo lỗi hoặc vì phần trăm không tính được.

Nếu cần sửa mục tiêu sau khi học từ thử nghiệm, phải ghi lý do và quyết định thay đổi. Không sửa ngưỡng 60 thành 90 sau khi thấy kết quả rồi trình bày như tiêu chí ban đầu đã đạt.

## 12. Bài thực hành

### Đề bài

Dùng dữ liệu hai kỳ và bộ điều kiện giả lập tại phần 9. Thực hiện:

1. Viết thẻ định nghĩa ngắn cho sai cấp lần đầu, chờ đã hoàn tất và tuổi chờ mở.
2. Tính tỷ lệ sai cấp hai kỳ, mức giảm theo điểm phần trăm và chờ trung bình hai kỳ.
3. Tính phần trăm giảm trung bình chờ đã hoàn tất. Nêu ít nhất hai điều không được suy ra từ con số đó.
4. Đánh giá từng điều kiện mô phỏng là đạt, không đạt hoặc chưa đủ thông tin; phân biệt lớp hiệu suất với sẵn sàng vận hành.
5. Giải thích vì sao không điền chờ bằng 0 cho hai lượt mở hoặc dùng tuổi chờ làm thời gian hoàn tất.
6. Một người đề nghị chỉ báo sáu lượt đã bắt đầu vì dữ liệu của chúng “đầy đủ”. Nêu rủi ro và cách trình bày đúng.
7. Đề xuất dữ liệu cần tìm cho lượt mở 90 phút và cách kiểm chứng nguyên nhân mà không tự kết luận do người xử lý chậm.
8. Nêu ca kiểm chứng bắt buộc cho số tiền 0, số dương không nguyên, đúng 20 triệu đủ chứng từ và 25 triệu thiếu chứng từ.
9. Viết một kết luận chấp nhận có phạm vi, kết quả đã đạt, điều kiện chưa đạt và dữ liệu/chính sách còn thiếu.

### Gợi ý tự đối chiếu

**Định nghĩa.** Sai cấp dùng lượt hợp lệ, đủ chứng từ có phân công đầu tiên làm mẫu số. Chờ hoàn tất dùng hai mốc cùng lần phân công và chỉ có khi đã bắt đầu. Tuổi chờ mở dùng mốc chốt trừ lúc phân công khi chưa bắt đầu; không đồng nhất với chờ hoàn tất. Thẻ cần ghi kỳ, nguồn và cách xử lý chưa xác minh.

**Phép tính.** Sai cấp từ 25% về 0% trong hai tập tám lượt, giảm 25 điểm phần trăm. Chờ trung bình từ 25 xuống 13 phút, giảm 12 phút, tương ứng 48% của mức nền. Không suy ra toàn bộ quy trình nhanh hơn 48%, năng lực tăng 48% hoặc mọi lượt đều giảm chờ. Cũng chưa chứng minh nguyên nhân và hiệu quả trên quần thể rộng hơn.

**Điều kiện.** Bộ ca hành vi được giả định đạt trong phạm vi mô phỏng; số sai bằng 0 và trung bình không quá 20 phút đạt. Điều kiện mọi lượt mở không quá 60 phút không đạt vì có 90 phút. Dữ liệu cho phép tính trong mô phỏng được giả định xác minh; mức sẵn sàng vận hành toàn bộ chưa đủ thông tin vì quyền, danh mục và ngoại lệ ngoài bộ ca chưa được cung cấp đầy đủ. Chưa chấp nhận toàn bộ trạng thái mục tiêu theo các lớp đã nêu.

**Trường hợp mở.** Điền 0 kéo trung bình xuống sai; dùng 20/90 như thời gian hoàn tất tạo sự kiện bắt đầu không có thật. Chỉ báo nhóm đã bắt đầu mà không báo nhóm mở có thể che các trường hợp lâu nhất. Nên nêu số đã bắt đầu, phân bố thời gian tương ứng, số còn mở và tuổi chờ tại cùng mốc chốt.

**Lượt 90 phút.** Cần xác định đúng lần phân công, người/cấp nhận, trạng thái, thời gian sẵn có, sự cố dữ liệu, chuyển lại nếu có và nguồn xác nhận chưa bắt đầu. Có thể đặt giả thuyết về tải, lịch, giao nhận hoặc lỗi trạng thái; chưa chọn một nguyên nhân chỉ từ tuổi chờ.

**Ca quy tắc.** 0 và số dương không nguyên không đi tới chọn cấp. Đúng 20 triệu, hợp lệ và đủ chứng từ phải tới giám đốc. 25 triệu thiếu chứng từ phải trả trước chọn cấp. Không tự thêm quyền duyệt thay hoặc một ngưỡng thời gian thật vào đáp án.

**Kết luận.** Có thể dùng mẫu tại phần 10.4, nêu rõ đang đánh giá tập thử nghiệm giả lập, phần hiệu suất chưa đạt do lượt mở 90 phút và thông tin vận hành cần xác nhận. Không sửa ngưỡng sau khi xem dữ liệu để gọi toàn bộ đạt.

## 13. Giữ hồ sơ quyết định và theo dõi sau chấp nhận

Hồ sơ nên liên kết mục tiêu, chỉ số, nguồn quy tắc, phiên bản thiết kế, bộ ca, dữ liệu và kết luận. Với mỗi điều kiện, ghi kết quả, bằng chứng, giới hạn và vấn đề còn mở. Tránh chỉ lưu một dòng “đã nghiệm thu” không biết phạm vi nào.

Chấp nhận một phạm vi thử nghiệm không có nghĩa kết quả tương lai được bảo đảm mãi. Khi lượng việc, cơ cấu tiền, lịch nguồn lực hoặc phiên bản quy tắc thay đổi, cần xem lại khả năng áp dụng của chỉ số và cách vận hành.

Theo dõi sau thay đổi nên giữ cùng định nghĩa và nhìn cả đúng quy tắc, chờ, tuổi chờ mở, tải làm lại và dữ liệu chưa xác minh. Nếu chỉ số thay đổi cách tính, phải công bố để người đọc không hiểu một thay đổi định nghĩa thành cải tiến thực tế.

Trạng thái mục tiêu được chấp nhận có căn cứ khi điều kiện cần đúng được nêu rõ, dữ liệu đủ để kiểm chứng và kết luận giữ đúng phạm vi bằng chứng. Vai trò của BA là làm cho mối nối đó có thể đọc, tính và kiểm tra lại được.