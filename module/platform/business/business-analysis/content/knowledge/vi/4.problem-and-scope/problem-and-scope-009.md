# Lập sổ giả định và xác định bằng chứng có thể bác bỏ từng giả định

Khi thông tin chưa đủ, nhóm vẫn phải chọn việc để làm. Họ có thể tin rằng dữ liệu hiện tại đủ để đo, người dùng hiểu hướng dẫn mới hoặc công cụ sẵn có thực thi được một quy tắc. Các nhận định đó giúp tiếp tục công việc, nhưng sẽ nguy hiểm nếu được dùng như sự thật mà không kiểm tra.

Sổ giả định làm rõ điều nhóm đang tạm tin, quyết định nào phụ thuộc vào điều đó và bằng chứng nào có thể khiến nhóm đổi hướng. Một giả định được quản lý tốt không chỉ có câu “cần xác nhận”. Nó cần đủ cụ thể để biết tìm bằng chứng ở đâu, khi nào và phải làm gì nếu bằng chứng không phù hợp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt giả định với dữ kiện, quy tắc, quyết định, rủi ro và vấn đề đã xảy ra.
- Viết giả định theo phạm vi cùng điều kiện kiểm chứng cụ thể.
- Xác định bằng chứng có thể bác bỏ thay vì chỉ tìm dấu hiệu ủng hộ.
- Ưu tiên kiểm tra giả định theo tác động và thời điểm cần quyết định.
- Cập nhật trạng thái cùng các nội dung bị ảnh hưởng khi giả định bị bác bỏ hoặc chưa đủ bằng chứng.

## 1. Giả định là gì và vì sao cần quản lý?

Trong bài học, giả định là một khẳng định nhóm đang tạm dùng để lập kế hoạch, thiết kế hoặc ra quyết định, nhưng chưa có đủ bằng chứng xác nhận trong phạm vi sử dụng. Nó có thể nói về hiện trạng, khả năng giải pháp, hành vi người dùng hoặc kết quả tương lai.

| Loại nội dung | Ví dụ | Cách xử lý |
|---|---|---|
| Dữ kiện đã có căn cứ trong phạm vi | Bản kiểm tra có ba phiếu thiếu mốc bắt đầu xem xét. | Ghi nguồn, phạm vi, thời điểm và giới hạn dữ liệu. |
| Quy tắc được xác nhận | Phiếu hợp lệ, đủ chứng từ từ 20 triệu đồng do giám đốc duyệt. | Quản lý như quy tắc bắt buộc; thay đổi cần đúng thẩm quyền. |
| Giả định | Công cụ hiện tại đã áp dụng đúng ngưỡng 20 triệu đồng. | Kiểm tra hành vi trên phiên bản và kênh liên quan. |
| Quyết định | Thử công cụ hiện tại trước khi xem xét thay mới. | Ghi người quyết định, lý do, phạm vi và điều kiện xem lại. |
| Rủi ro | Nếu công cụ không chặn thiếu chứng từ, có thể đưa phiếu chưa đủ điều kiện vào hàng duyệt. | Đánh giá tác động, chuẩn bị cách ứng phó và kiểm tra giả định liên quan. |
| Vấn đề đã xảy ra | Phiếu 25 triệu thiếu chứng từ đã được giao cho giám đốc. | Xử lý sai lệch theo trách nhiệm, đồng thời điều tra nguyên nhân. |

Một giả định bị bác bỏ có thể tạo ra vấn đề cần xử lý hoặc làm tăng rủi ro. Không cần giữ nó ở trạng thái “đang xác nhận” chỉ để tránh cập nhật kế hoạch.

### Không biến quy tắc thành giả định tùy chọn

Trong tình huống của mô-đun, quy tắc duyệt phiếu là dữ kiện bắt buộc. Nhóm không được gọi “phiếu thiếu chứng từ phải trả lại” là một giả định rồi bỏ qua khi chưa có thời gian kiểm tra. Điều có thể kiểm chứng là **giải pháp có thực thi đúng quy tắc hay không**, hoặc **cách thực thi có tạo kết quả mong muốn hay không**.

Tương tự, người dùng nói “tôi nghĩ ứng dụng đang chặn đầu vào” là một nguồn cho giả định về hành vi hệ thống, chưa thay thế kết quả kiểm tra.

## 2. Viết giả định sao cho có thể bị bác bỏ

“Người dùng sẽ thích” hoặc “dữ liệu chắc đủ” quá mơ hồ. Nếu không biết quan sát nào trái với khẳng định, nhóm khó nhận ra lúc cần đổi hướng.

Một mẫu phát biểu:

```text
Trong [phạm vi, phiên bản hoặc khoảng thời gian],
[đối tượng] có [đặc tính/hành vi/kết quả],
theo [định nghĩa và điều kiện].
Nhóm đang dùng khẳng định này để [quyết định hoặc hành động].
Khẳng định không còn phù hợp nếu quan sát thấy [bằng chứng cụ thể].
```

| Giả định quá rộng | Cách viết có thể kiểm tra |
|---|---|
| Dữ liệu đủ để đo. | Bản trích xuất X của đợt thử có đủ mã phiếu, thời điểm giao và bắt đầu xem xét cho mọi phiếu đã bắt đầu xem xét trong phạm vi đo. |
| Hệ thống phân đúng. | Trên B07 qua kênh gửi K1, phiếu đủ chứng từ đúng 20 triệu đồng được phân giám đốc. |
| Hướng dẫn dễ hiểu. | Trong buổi thử đã định nghĩa, ít nhất 8/10 người thuộc nhóm đã chọn hoàn thành nhiệm vụ mẫu mà không cần người điều phối giải thích. |
| Tự động hóa giảm chờ. | Trong phạm vi và điều kiện so sánh đã thống nhất, thay đổi có thể giảm phần chờ do phân sai; cần tách phần chờ khác và kiểm tra sau áp dụng. |

Dòng cuối vẫn cần được làm rõ bằng phép đo và thiết kế kiểm tra trước khi dùng cho cam kết. Không phải mọi giả định đều dễ đo ngay; đó là lý do cần ghi khoảng trống và hành động, không phải lý do để tuyên bố chắc chắn.

### Tránh gộp nhiều khẳng định

“Công cụ vừa phân đúng, giảm chờ và không tăng công sức” chứa ba giả định khác nhau. Một khẳng định có thể đúng trong khi khẳng định khác sai. Nên tách để có bằng chứng, người kiểm tra và quyết định riêng.

Không sửa giả định sau mỗi kết quả để nó luôn đúng. Nếu ban đầu là “mọi phiếu”, sau khi thấy lỗi lại đổi thành “phần lớn phiếu” thì cần ghi phiên bản, lý do và xem quyết định cũ còn hợp lệ không. Đó là một khẳng định mới, không xóa được bằng chứng trái với khẳng định ban đầu.

## 3. Bằng chứng bác bỏ phải gắn với phạm vi và định nghĩa

Bằng chứng bác bỏ là quan sát đủ phù hợp để cho thấy khẳng định không đúng như đã viết. Cần kiểm tra tính xác thực, nguồn, điều kiện và ý nghĩa trước khi kết luận.

| Dạng giả định | Bằng chứng có thể bác bỏ | Giới hạn khi diễn giải |
|---|---|---|
| Mọi phiếu đủ điều kiện trên B07 được phân đúng cấp. | Một phiếu được xác minh đúng phiên bản, đủ điều kiện nhưng phân sai cấp. | Bác bỏ khẳng định “mọi”; chưa cho biết tỷ lệ lỗi trong toàn bộ vận hành. |
| Không có phiếu thiếu chứng từ được phân cấp qua K1. | Một trường hợp thiếu chứng từ ở thời điểm phân, vẫn tạo phân công qua K1. | Cần chứng minh trạng thái tại thời điểm phân, không dùng trạng thái sau bổ sung. |
| Tệp X có đủ hai mốc cho mọi phiếu đã bắt đầu xem xét. | Một phiếu thuộc phạm vi, đã bắt đầu xem xét nhưng thiếu một mốc cần đo. | Không tự kết luận mọi dữ liệu đều không dùng được; xác định phần thiếu và tác động. |
| Ít nhất 8/10 người trong buổi thử hoàn thành không cần giúp. | Dưới tám người đạt theo cách đếm đã chốt. | Bác bỏ tiêu chí của buổi thử này; chưa suy ra tỷ lệ toàn bộ người dùng. |
| Chi phí phương án không vượt mức được chấp thuận. | Bảng chi phí đủ phạm vi và được xác minh vượt mức đó. | Phải cùng phạm vi, điều kiện và đơn vị; không so báo giá thiếu hạng mục với tổng đầy đủ. |

Một khẳng định tuyệt đối có thể bị bác bỏ bởi một phản ví dụ hợp lệ. Nhưng không thấy phản ví dụ trong vài ca thử không chứng minh tuyệt đối rằng không có lỗi. Cần nói “chưa quan sát thấy lỗi trong các ca đã thử” hoặc “được hỗ trợ trong phạm vi kiểm tra”.

Với giả định về tỷ lệ hoặc tác động ngoài thực tế, mẫu nhỏ có thể chưa đủ để bác bỏ hay xác nhận. Nếu quyết định cần độ chắc chắn cao hơn, nhóm phải thiết kế cách lấy mẫu, so sánh và phân tích phù hợp. Không biến một ngưỡng tự đặt thành kết luận chắc chắn về toàn tổ chức.

### Phân biệt ba kết quả

- **Có bằng chứng trái với khẳng định:** xem xét bác bỏ sau khi kiểm tra nguồn và điều kiện.
- **Có bằng chứng hỗ trợ trong phạm vi:** tăng căn cứ cho quyết định nhưng giữ giới hạn.
- **Chưa có đủ bằng chứng:** giữ trạng thái mở; không coi đây là đã đúng hoặc đã sai.

“Chưa ai báo lỗi” có thể do chưa có người dùng, chưa có kênh ghi nhận hoặc dữ liệu không được theo dõi. “Không tìm thấy trường dữ liệu trong bản xuất” có thể bác bỏ giả định về chính bản xuất đó, nhưng chưa chứng minh hệ thống gốc không hề có trường.

## 4. Thiết kế sổ giả định

Sổ giả định có thể là bảng trong công cụ quản lý công việc hoặc tài liệu có lịch sử. Không cần tách một hệ thống mới nếu công cụ hiện có đã giữ được nội dung và liên kết.

| Trường | Mục đích |
|---|---|
| Mã và phiên bản | Tham chiếu ổn định, biết khẳng định đã được sửa như thế nào. |
| Phát biểu giả định | Một khẳng định rõ, có phạm vi và điều kiện. |
| Nguồn hình thành | Người đề xuất, khảo sát, dữ kiện ban đầu hoặc suy luận. |
| Quyết định phụ thuộc | Cho biết vì sao giả định quan trọng và khi nào cần kết quả. |
| Tác động nếu sai | Tiền, thời gian, chất lượng, quyền hạn, dữ liệu hoặc khả năng vận hành. |
| Bằng chứng đang có | Nguồn hỗ trợ cùng giới hạn; không chỉ kết luận “có vẻ đúng”. |
| Bằng chứng có thể bác bỏ | Quan sát cụ thể và điều kiện để coi đó là phản ví dụ. |
| Cách kiểm tra | Nguồn, mẫu, môi trường, dữ liệu và cách ghi kết quả. |
| Người phụ trách và hạn | Người tổ chức kiểm tra, phối hợp nguồn và cập nhật kết quả. |
| Trạng thái và mức chắc chắn | Đang mở, đang kiểm tra, được hỗ trợ trong phạm vi, bị bác bỏ, bị thay thế hoặc không còn liên quan. |
| Kết quả cùng quyết định tiếp theo | Liên kết bằng chứng, người có quyền quyết định và nội dung cần cập nhật. |
| Ngày xem lại hoặc tín hiệu kích hoạt | Phiên bản mới, đổi quy tắc, dữ liệu mới, hết hạn phụ thuộc. |

Trạng thái phải có ý nghĩa được thống nhất. “Đã đóng” chưa đủ: đóng vì đã kiểm tra, vì không còn quyết định phụ thuộc hay vì chuyển sang một giả định khác là những trường hợp khác nhau.

Người phụ trách giả định không nhất thiết có quyền phê duyệt thay đổi. BA có thể tổ chức kiểm tra; chủ quy trình xác nhận chính sách; chủ dữ liệu xác nhận ý nghĩa nguồn; vai trò có quyền đầu tư hoặc ưu tiên quyết định bước thay đổi phù hợp.

## 5. Ưu tiên kiểm tra trước khi quyết định trở nên đắt

Không cần kiểm tra mọi giả định cùng lúc. Có thể ưu tiên bằng ba câu hỏi:

1. Nếu sai, tác động lớn đến đâu và có vi phạm điều kiện bắt buộc không?
2. Quyết định phụ thuộc sắp phải đưa ra khi nào; sau đó đảo ngược có khó không?
3. Có thể lấy bằng chứng đủ dùng nhanh và với chi phí phù hợp như thế nào?

Giả định chưa được kiểm tra về chống hoàn tiền trùng thường đáng quan tâm trước khi phát hành luồng tiền. Giả định về tên nhãn trang trí có thể ít cấp thiết hơn, trừ khi nó làm người dùng hiểu sai một quyết định quan trọng.

Có thể dùng thang định tính như tác động cao/vừa/thấp và cần trước/sau một mốc, kèm lý do. Điểm số không thay thế bằng chứng hoặc thẩm quyền. Một giả định có nguy cơ vi phạm quy tắc bắt buộc không được bỏ qua chỉ vì điểm tổng thấp hơn một tính năng dễ làm.

### Chọn cách kiểm tra vừa đủ cho quyết định

| Câu hỏi | Cách kiểm tra phù hợp có thể dùng |
|---|---|
| Cấu hình có đúng ngưỡng không? | Xem nguồn được xác nhận, cấu hình và chạy ca sát ngưỡng trên đúng bản. |
| Dữ liệu có đủ để đo không? | Kiểm tra cấu trúc, ý nghĩa trường, độ đầy đủ và một số phiếu đối chiếu. |
| Người dùng có hiểu hướng dẫn không? | Quan sát nhiệm vụ với tiêu chí hỗ trợ được chốt trước; ghi hành vi cùng câu hỏi phát sinh. |
| Đối tác có hỗ trợ năng lực cần thiết không? | Xem tài liệu đúng phiên bản, bằng chứng thử và xác nhận phạm vi cung cấp. |
| Thay đổi có tạo kết quả vận hành không? | Thử ở phạm vi phù hợp, giữ cách đo trước/sau, theo dõi yếu tố khác cùng thay đổi. |

Không dùng dữ liệu giả lập để kết luận hiệu quả kinh doanh thực tế. Dữ liệu giả lập có thể kiểm tra cách hiểu và hành vi trên ca thử; nó không cung cấp mức nền của tổ chức hoặc chứng minh khách hàng thật sẽ phản ứng giống vậy.

## 6. Tình huống: giả định về giải pháp duyệt phiếu

Quy tắc giả lập của mô-đun, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Các quy tắc này không phải giả định chờ được phép bỏ. Những giả định cần kiểm tra có thể là:

| Mã | Giả định về hiện trạng hoặc giải pháp | Phản ví dụ cần tìm |
|---|---|---|
| A01 | B07 qua K1 phân đúng mọi phiếu đủ điều kiện tại ngưỡng 20 triệu. | Phiếu đúng 20 triệu, số tiền nguyên dương, đủ chứng từ vẫn đến trưởng bộ phận. |
| A02 | B07 qua K1 không phân cấp khi thiếu chứng từ. | Phiếu số tiền hợp lệ nhưng thiếu chứng từ vẫn có phân công. |
| A03 | Tệp X đủ dữ liệu tính chờ cho mọi phiếu đã bắt đầu xem xét trong phạm vi. | Phiếu thuộc phạm vi thiếu mốc giao hoặc bắt đầu xem xét. |
| A04 | Phân sai là nguyên nhân chính của thời gian chờ dài. | Cần định nghĩa “chính”, dữ liệu phần chờ theo nguyên nhân và cách kiểm chứng; chưa đủ rõ để dùng làm cam kết. |

A04 phải được làm rõ trước khi thiết kế phép kiểm tra. Chỉ nhìn thấy một phiếu đúng cấp vẫn chờ lâu cho biết còn khả năng nguyên nhân khác; chưa đủ để bác bỏ mọi cách hiểu của câu “nguyên nhân chính”. Nếu ý định là “toàn bộ chờ lâu đều do phân sai” thì một phiếu được xác minh đúng cấp vẫn chờ lâu sẽ là phản ví dụ cho khẳng định tuyệt đối đó.

### Phép đo cần nhất quán

Trong bài này:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân đầu; sửa phân công không xóa sai lệch ban đầu. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt được báo riêng.

Phiếu chưa bắt đầu xem xét phải theo dõi số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu xem xét nhưng thiếu mốc là lỗi dữ liệu cần xác minh, khác với phiếu thực sự chưa bắt đầu. Không lấy thời điểm có quyết định thay mốc bắt đầu rồi vẫn gọi cùng phép đo.

## 7. Khi giả định bị bác bỏ, cập nhật những gì?

Một kết quả trái giả định chỉ có ích khi làm thay đổi cách hành động. BA cần:

1. Xác minh kết quả đúng nguồn, phiên bản, phạm vi và tiêu chí.
2. Lưu bằng chứng cùng diễn giải giới hạn, không ghi đè lịch sử giả định cũ.
3. Xác định quyết định, yêu cầu, thiết kế, lịch, chi phí, kiểm tra hoặc báo cáo đang dựa vào giả định.
4. Đưa lựa chọn đến đúng người có thẩm quyền: sửa, thử lại, thay phương án, thu hẹp, dời mốc hoặc chấp nhận phần bất định được phép.
5. Cập nhật tài liệu và thông báo người bị ảnh hưởng.
6. Giao người kiểm tra lại nếu có thay đổi.

Bác bỏ A01 không có nghĩa đổi chính sách thành “20 triệu do trưởng bộ phận”. Nó cho biết giải pháp chưa đáp ứng quy tắc và phải được xử lý phù hợp. Bác bỏ A03 không có nghĩa mọi đánh giá đều phải hủy; có thể bổ sung nguồn hoặc báo rõ phần dữ liệu dùng được, nhưng không tạo số liệu thiếu để đạt báo cáo.

Nếu chưa đủ bằng chứng mà quyết định sắp đến hạn, trình bày rõ khoảng trống cùng lựa chọn. Thời gian đã trôi không biến giả định thành dữ kiện. Việc chấp nhận tạm một bất định phải đúng thẩm quyền và không tự cho phép vi phạm điều kiện bắt buộc.

## 8. Ví dụ độc lập: thông điệp không phải giao dịch mới

Đơn hàng giả lập có giá trị **900.000 đồng**, gồm hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**, trong đó yêu cầu thứ hai gửi trùng. Giả định cần thách thức là: “Mỗi thông điệp nhận được tương ứng một yêu cầu hoàn độc lập”.

Bằng chứng cùng mã yêu cầu nghiệp vụ của hai lần gửi 200.000 đồng có thể bác bỏ khẳng định đó trong dữ kiện bài. Nếu cả hai yêu cầu độc lập đã hoàn thành công và bản gửi trùng không tạo khoản hoàn mới, tổng hoàn là **500.000 đồng**, phần giá trị đơn hàng chưa hoàn là **400.000 đồng**. Không cộng thành 700.000 đồng theo ba lần gửi; cũng không khử trùng chỉ bằng số tiền vì hai yêu cầu khác nhau có thể cùng giá trị.

Tương tự, với API giao hàng, không được mặc định thông báo luôn đủ, chỉ một lần và đúng thứ tự. Dữ kiện mô-đun yêu cầu đối soát theo **mã vận đơn và mã sự kiện**, xử lý trường hợp sai thứ tự, gửi trùng hoặc thất lạc. Một bản gửi trùng hợp lệ có thể bác bỏ giả định “mỗi sự kiện chỉ nhận một lần”; nguồn đối soát cần thiết để xác định sự kiện thiếu. Các ví dụ này độc lập với dữ liệu duyệt phiếu.

## 9. Bài thực hành: kết luận đến đâu là đủ?

### Đề bài và bằng chứng giả lập

Nhóm định dùng bản B07 qua kênh K1 cho một đợt thử nghiệm duyệt phiếu. Quy tắc tại mục 6 là căn cứ bắt buộc. Các bằng chứng kiểm tra sau có đủ xác nhận bản giải pháp, kênh gửi, dữ liệu đầu vào và kết quả:

| Mã bằng chứng | Kết quả kiểm tra |
|---|---|
| E01 | Phiếu 19.999.999 đồng, đủ chứng từ đến trưởng bộ phận. |
| E02 | Phiếu đúng 20.000.000 đồng, đủ chứng từ đến trưởng bộ phận. |
| E03 | Phiếu 25.000.000 đồng, thiếu chứng từ vẫn được phân giám đốc. |
| E04 | Phiếu số tiền 0 bị báo không hợp lệ, chưa phân cấp. |

Các bằng chứng độc lập khác:

- **E05:** Tệp X có tám phiếu đủ điều kiện đã được xác nhận bắt đầu xem xét; chỉ năm phiếu có đủ cả mốc giao và bắt đầu xem xét, ba phiếu thiếu mốc bắt đầu. Không có nguồn bổ sung đã được xác nhận tại thời điểm chốt.
- **E06:** Trong một buổi thử với đúng mười người theo kế hoạch, bảy người hoàn thành nhiệm vụ bằng hướng dẫn mới mà không cần người điều phối giải thích; ba người cần giải thích. Mỗi người làm một nhiệm vụ, cùng tiêu chí. Tiêu chí đặt trước của buổi này là ít nhất tám trong mười người hoàn thành không cần giúp. Mẫu chọn để thử cách hiểu, chưa đại diện toàn bộ người dùng.
- **E07:** Trước thay đổi có 10/40 phiếu thiếu chứng từ lần đầu; sau thay đổi có 4/40. Hai kỳ đều tính theo phiếu, nhưng chưa đối chiếu cơ cấu phiếu, cách chọn mẫu, nguồn kiểm tra hoặc thay đổi nhân sự.
- **E08:** Chưa có dữ liệu phân tách thời gian chờ do phân sai, do tải người duyệt hoặc nguyên nhân khác.

Các giả định cần xử lý:

| Mã | Phát biểu |
|---|---|
| A01 | B07 qua K1 phân đúng mọi phiếu đủ điều kiện ở ngưỡng 20 triệu đồng. |
| A02 | B07 qua K1 không phân cấp khi thiếu chứng từ. |
| A03 | Tệp X đủ hai mốc để tính chờ cho cả tám phiếu đã bắt đầu xem xét. |
| A04 | Hướng dẫn mới đạt tiêu chí ít nhất 8/10 người hoàn thành không cần giúp trong buổi thử. |
| A05 | Hướng dẫn mới là nguyên nhân duy nhất làm tỷ lệ thiếu chứng từ giảm. |
| A06 | Phân sai là nguyên nhân chính của thời gian chờ dài. |

Thực hiện:

1. Với mỗi giả định, ghi kết quả hiện có: bị bác bỏ, được hỗ trợ trong phạm vi hoặc chưa đủ bằng chứng/định nghĩa; dẫn mã bằng chứng.
2. Nêu bằng chứng có thể bác bỏ và bước kiểm tra tiếp cho A05, A06; làm rõ các thuật ngữ mơ hồ trước.
3. Tính tỷ lệ phiếu có đủ mốc ở E05, kết quả buổi thử ở E06 và tỷ lệ thiếu chứng từ hai kỳ E07.
4. Viết quyết định hoặc hành động cần đưa đến đúng người khi A01–A04 không đạt; không tự đổi quy tắc nghiệp vụ.
5. Đề xuất ba giả định nên kiểm tra trước quyết định phát hành, cùng lý do và người phối hợp.
6. Viết một nhận xét ngắn về hướng dẫn mới, tách quan sát với kết luận nhân quả.

Hãy tự làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Trạng thái cùng căn cứ**

| Giả định | Kết quả phù hợp |
|---|---|
| A01 | Bị bác bỏ bởi E02: đúng 20 triệu, đủ chứng từ phải đến giám đốc. E01 đúng không xóa phản ví dụ tại ranh giới. |
| A02 | Bị bác bỏ bởi E03: phiếu thiếu chứng từ đã có phân công dù phải trả bổ sung trước. |
| A03 | Bị bác bỏ bởi E05: ba trong tám phiếu thiếu mốc bắt đầu. Chưa thể tính chờ cho đủ cả tám từ X. |
| A04 | Bị bác bỏ trong buổi thử đã định nghĩa bởi E06: chỉ 7/10, dưới tiêu chí 8/10. Không suy rộng thành “70% mọi người dùng đều hiểu”. |
| A05 | Chưa đủ bằng chứng nhân quả. E07 cho chênh lệch quan sát được, chưa kiểm soát các giải thích khác. |
| A06 | Chưa đủ rõ nghĩa của “chính” và chưa có dữ liệu phân tách theo E08. Cần sửa thành khẳng định có thể kiểm tra trước khi dùng cho cam kết. |

E04 chỉ hỗ trợ hành vi chặn số tiền 0 trong ca đã thử. Nó không chứng minh mọi số tiền không hợp lệ, mọi chứng từ hoặc mọi kênh đều được xử lý đúng.

**2. Cách làm rõ A05, A06**

A05 dùng từ “duy nhất” rất mạnh. Nếu có bằng chứng một thay đổi khác, như cách kiểm tra chứng từ được điều chỉnh, thực sự góp phần vào chênh lệch, khẳng định duy nhất không còn phù hợp. Chỉ phát hiện có thêm nhân sự chưa đủ tự chứng minh nhân sự là nguyên nhân; cần kiểm tra cơ chế cùng dữ liệu.

Có thể thay bằng giả thuyết hữu ích hơn: hướng dẫn mới có thể góp phần giảm thiếu chứng từ trong nhóm, phạm vi và điều kiện đã xác định, với mức cải thiện mục tiêu cùng thiết kế kiểm tra phù hợp. Ghi đây là phiên bản giả định mới, không xóa khẳng định cũ.

Với A06, cần định nghĩa “phần chờ do phân sai”, tiêu chí “chính”, phạm vi và kỳ đo; ví dụ nhóm có thể thống nhất kiểm tra tỷ trọng của phần chờ đã xác minh theo nguyên nhân. Khi dữ liệu đáng tin cho thấy tỷ trọng không đạt ngưỡng đã chốt, giả định cụ thể đó bị bác bỏ. Không tự áp một tỷ trọng tùy ý sau khi nhìn số liệu.

**3. Các phép tính**

```text
E05: đủ mốc = 5 / 8 × 100 = 62,5%
     thiếu mốc bắt đầu = 3 / 8 × 100 = 37,5%

E06: hoàn thành không cần giúp = 7 / 10 × 100 = 70%
     tiêu chí buổi thử = 8 / 10 = 80%; kết quả không đạt tiêu chí.

E07: trước = 10 / 40 × 100 = 25%
     sau   = 4 / 40 × 100 = 10%
     giảm 15 điểm phần trăm, tương đương giảm 60% so với mức trước.
```

Không gán chờ của ba phiếu thiếu mốc bằng 0. Nếu báo thời gian chờ của năm phiếu đủ dữ liệu, phải ghi phạm vi cùng tỷ lệ thiếu; nhóm đủ dữ liệu có thể không đại diện cho tám phiếu. Không kết luận mức giảm 60% ở E07 hoàn toàn do hướng dẫn mới.

**4. Hành động sau phản ví dụ**

Đưa lỗi A01, A02 đến nhóm thực hiện và chủ quy trình theo phân công, sửa đúng ngưỡng và trình tự; kiểm tra lại trên bản đã sửa cùng các ca liên quan. Không hợp thức hóa kết quả B07 bằng cách đổi quy tắc “từ” thành “trên” hoặc cho phép thiếu chứng từ đi tiếp.

Với A03, phối hợp chủ dữ liệu xác minh nguồn bổ sung hoặc nguyên nhân thiếu và yêu cầu ghi đủ sự kiện; báo giới hạn phép đo đến người quyết định thử nghiệm. Với A04, xem ba điểm cần hỗ trợ, sửa hướng dẫn hoặc nhiệm vụ nếu có căn cứ, thử lại theo kế hoạch; chưa khẳng định mọi người dùng đều không thể sử dụng.

Quyết định phát hành cần được đưa đến đúng thẩm quyền với các điều kiện chưa đạt. Một mục tiêu lịch không tự cho phép bỏ quy tắc bắt buộc hoặc coi phép đo thiếu là đã đầy đủ.

**5. Ưu tiên kiểm tra**

A01, A02 cần được xử lý và kiểm tra lại trước khi phát hành vì trực tiếp ảnh hưởng thẩm quyền và kiểm soát đầu vào; BA phối hợp chủ quy trình, nhóm thực hiện và người kiểm tra theo phân công. A03 cần sớm làm rõ nếu đợt thử phải đánh giá thời gian chờ; phối hợp chủ dữ liệu và người phụ trách vận hành.

A04 cũng cần xem mức ảnh hưởng đến khả năng sử dụng và cách hỗ trợ trước khi đưa cho nhóm mục tiêu. Các lựa chọn ưu tiên phải nêu điều kiện, không coi việc xếp thứ tư là được phép bỏ qua hoàn toàn.

**6. Nhận xét có giới hạn**

> Trong dữ liệu giả lập, tỷ lệ phiếu thiếu chứng từ giảm từ 25% xuống 10% giữa hai kỳ, mỗi kỳ 40 phiếu. Chưa đủ căn cứ quy toàn bộ chênh lệch cho hướng dẫn mới vì các điều kiện so sánh chưa được xác minh. Ở buổi thử khả năng hiểu, bảy trong mười người hoàn thành không cần giúp, dưới tiêu chí tám người đã đặt trước; cần xem những chỗ gây vướng và thử lại sau điều chỉnh.

Nhận xét giữ được thông tin thuận lợi và bất lợi, đồng thời chỉ ra điều phải làm tiếp. Sổ giả định đạt mục đích khi bằng chứng có thể làm nhóm thay đổi quyết định, thay vì chỉ được dùng để chứng minh lựa chọn ban đầu luôn đúng.