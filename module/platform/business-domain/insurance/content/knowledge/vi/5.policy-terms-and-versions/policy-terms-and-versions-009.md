# Phân biệt ngày sự kiện, ngày thông báo và ngày giải quyết yêu cầu

> Ngày doanh nghiệp nhận được thông báo không tự trở thành ngày xảy ra sự kiện bảo hiểm. Ngày hồ sơ được giải quyết cũng không tự làm thay đổi phiên bản quyền lợi của sự kiện đó; người phân tích phải xác định từng mốc dùng cho quyết định nào, căn cứ nào chứng minh và số liệu nào cần đọc tại lúc xử lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt thời điểm xảy ra sự kiện, thời điểm thông báo, tiếp nhận yêu cầu, đủ hồ sơ, quyết định và thanh toán.
- Dùng đúng mốc để chọn phiên bản hợp đồng và kỳ hạn mức, đồng thời kiểm tra riêng điều kiện thông báo hoặc nộp yêu cầu.
- Mô hình hóa nguồn chứng cứ, độ chính xác, múi giờ và lịch sử chỉnh sửa của các mốc thời gian quan trọng.
- Tách thời gian xử lý hồ sơ khỏi thời gian được bảo vệ, không biến thiếu chứng cứ thành kết luận từ chối.
- Xử lý hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ cùng sử dụng hạn mức mà không tạo lại sự kiện hay khoản chi.
- Lập bảng quyết định và bộ dữ liệu kiểm thử giúp giải thích vì sao cùng một hồ sơ có nhiều ngày khác nhau.

Bài học dành cho phân tích nghiệp vụ bảo hiểm, không phải hướng dẫn giải quyết một hợp đồng thật. Các mã hợp đồng, ngày tháng, con người, số tiền, điều kiện sản phẩm và cách phân bổ trong ví dụ đều là **giả định học tập**. Khi triển khai thực tế, phải đối chiếu bộ hợp đồng, quy định pháp luật áp dụng và quy trình đã được phê duyệt cho đúng sản phẩm.

## 1. Một hồ sơ có nhiều đồng hồ, không phải nhiều cách gọi cùng một ngày

Câu “ngày bồi thường” có thể bị dùng cho ngày tai nạn, ngày khách hàng gọi điện, ngày gửi giấy tờ, ngày duyệt hoặc ngày nhận tiền. Nếu đặc tả giữ nguyên cách gọi mơ hồ này, các nhóm có thể xây những quy tắc khác nhau nhưng đều cho rằng mình làm đúng.

Ví dụ, bộ phận sản phẩm dùng ngày sự kiện để chọn điều khoản; bộ phận tiếp nhận dùng ngày nhận thông báo để tính thời gian phản hồi; bộ phận thanh toán cần ngày ngân hàng xác nhận trả tiền. Không thể dùng một trường để phục vụ cả ba mục đích rồi ghi đè dần theo tiến độ.

| Mốc | Câu hỏi nó trả lời | Không được tự suy ra |
|---|---|---|
| Thời điểm xảy ra sự kiện | Điều gì đã xảy ra và khi nào theo định nghĩa của quyền lợi? | Đã đủ chứng cứ, đã thông báo hoặc chắc chắn được chi trả |
| Thời điểm khách hàng biết sự kiện, nếu có ý nghĩa theo điều khoản | Khi nào người có liên quan biết hoặc có thể xác định việc xảy ra? | Luôn bằng ngày sự kiện hoặc luôn thay thế ngày sự kiện |
| Thời điểm thông báo | Bên có nghĩa vụ đã báo cho đúng đầu mối về việc gì, khi nào? | Đã nộp một yêu cầu chính thức với đủ chứng từ |
| Thời điểm nhận yêu cầu | Doanh nghiệp đã tiếp nhận đề nghị giải quyết quyền lợi nào? | Hồ sơ đã đầy đủ, hợp lệ hoặc đã được chấp thuận |
| Thời điểm nhận chứng từ | Mỗi tài liệu hoặc đợt bổ sung thực sự đến khi nào? | Mỗi đợt giấy tờ tạo ra một sự kiện mới |
| Thời điểm hồ sơ đáp ứng điều kiện xử lý | Tại mốc nào hồ sơ đạt bộ điều kiện được quy định cho bước xét? | Mọi phần của hồ sơ đều được bảo hiểm hoặc không cần xác minh nữa |
| Thời điểm ra quyết định | Ai chấp thuận, từ chối hoặc yêu cầu làm rõ phần nào? | Khách hàng đã nhận tiền |
| Thời điểm thông báo kết quả | Kết quả đã được gửi hoặc giao nhận theo phương thức nào? | Cùng ngày với quyết định nội bộ trong mọi trường hợp |
| Thời điểm thanh toán | Khoản tiền nào đã được thực hiện, thất bại hoặc hoàn trả? | Ngày phát lệnh luôn là ngày người nhận được tiền |

“Ngày giải quyết” vì vậy phải được định nghĩa. Trong một báo cáo, nó có thể là ngày quyết định; trong báo cáo khác, nó là ngày hoàn thành nghĩa vụ thanh toán. Đặc tả tốt không chỉ đổi nhãn giao diện mà phải chốt ý nghĩa, nguồn dữ liệu và điều kiện kết thúc của chỉ tiêu.

### 1.1. Ngày sự kiện cũng cần định nghĩa ở cấp quyền lợi

Không lấy ngày trên chứng từ đầu tiên làm ngày sự kiện một cách máy móc. Một ca bệnh có thể có ngày xuất hiện triệu chứng, ngày khám, ngày chẩn đoán, ngày nhập viện, ngày phẫu thuật và ngày ra viện. Quyền lợi chi phí, trợ cấp nằm viện và quyền lợi bệnh hiểm nghèo có thể yêu cầu các dữ kiện khác nhau theo điều khoản.

Công việc của người phân tích là:

1. Xác định quyền lợi đang xét và định nghĩa sự kiện của quyền lợi đó.
2. Liệt kê dữ kiện cần chứng minh và tài liệu có thể hỗ trợ.
3. Phân biệt dữ kiện khách hàng khai với kết luận đã được xác minh.
4. Ghi nhận trường hợp chưa đủ cơ sở chọn ngày, thay vì điền ngày nhận hồ sơ cho hết trống.

Nếu cùng một tai nạn làm phát sinh hai quyền lợi, phải giữ liên kết sự kiện chung nhưng vẫn đánh giá điều kiện kích hoạt của từng quyền lợi. Liên kết chung không có nghĩa mọi quyền lợi cùng số tiền, cùng chứng từ hoặc cùng ngày đủ điều kiện.

### 1.2. Thông báo khác đề nghị chi trả, đề nghị chi trả khác hồ sơ hoàn chỉnh

Một cuộc gọi “tôi vừa gặp tai nạn” có thể là thông báo ban đầu. Người gọi chưa chắc đã gửi yêu cầu thanh toán cho quyền lợi cụ thể. Một yêu cầu trên cổng điện tử có thể đã được tiếp nhận nhưng còn thiếu tài liệu. Hai trạng thái này đều cần được lưu mà không ép thành “chưa có hồ sơ” hay “đã sẵn sàng duyệt”.

Trang dịch vụ của AIA Việt Nam mô tả việc xử lý gắn với điều kiện hồ sơ đầy đủ, hợp lệ và trường hợp cần xác minh thêm. Đây là ví dụ thực tế cho việc phải tách các mốc, **không phải một thời hạn chung cho mọi doanh nghiệp hoặc sản phẩm**. [Nguồn: Dịch vụ giải quyết quyền lợi bảo hiểm](https://www.aia.com.vn/vi/dich-vu/giai-quyet-quyen-loi-bao-hiem.html).

## 2. Chọn mốc theo câu hỏi nghiệp vụ, không chọn theo trường nào dễ lấy

### 2.1. Phiên bản quyền lợi và thời gian xử lý là hai việc khác nhau

Trong bài toán quyền lợi dựa trên sự kiện, cần phục dựng hợp đồng và quyền lợi có hiệu lực tại thời điểm sự kiện để xác định phạm vi, khấu trừ và giới hạn. Không áp bản đang bán hoặc bản có hiệu lực tại ngày duyệt chỉ vì đó là bản hệ thống mở được trước tiên.

Tuy nhiên, điều đó không có nghĩa mọi quyết định chỉ cần ngày sự kiện:

| Quyết định | Nhóm mốc cần đối chiếu | Dữ liệu bổ sung bắt buộc phải xem |
|---|---|---|
| Chọn điều khoản, quyền lợi và người được bảo hiểm | Sự kiện, hiệu lực tham gia, hiệu lực sửa đổi | Phạm vi sửa đổi, điều kiện hồi tố hoặc chuyển tiếp, chứng cứ sự kiện |
| Kiểm tra nghĩa vụ thông báo | Sự kiện hoặc mốc khác được điều khoản chỉ định; thông báo đến đầu mối hợp lệ | Cách đếm, kênh, căn cứ ngoại lệ và quy định áp dụng |
| Kiểm tra nộp yêu cầu | Mốc khởi tính theo đúng nguồn; thời điểm nộp/nhận có giá trị | Định nghĩa yêu cầu, người có quyền gửi, chứng cứ tiếp nhận |
| Theo dõi thời hạn xử lý | Mốc bắt đầu xử lý đã chốt, các bước xác minh và mốc quyết định | Lịch ngày, điều kiện từng nhánh, quy tắc tiếp tục hoặc tạm dừng nếu được phép |
| Chọn sổ hạn mức | Kỳ và khóa hạn mức theo điều khoản | Các khoản đã sử dụng, đang phân bổ và điều chỉnh tại lúc quyết định |
| Xác định người được thanh toán | Quyền nhận của quyền lợi đang xét; tư cách, chỉ định hoặc ủy quyền liên quan | Hiệu lực của giấy tờ và kết quả xác minh người nhận |
| Đối soát thanh toán | Quyết định, phát lệnh, kết quả giao dịch | Khoản đã chi, giao dịch thử lại, khoản hoàn trả hoặc đảo giao dịch |

Phiên bản điều khoản của sự kiện cũ phải được giữ đúng; **số dư hạn mức không vì thế bị đóng băng ở ngày sự kiện**. Khi duyệt một hồ sơ hiện tại, vẫn phải kiểm tra những hồ sơ khác đang cùng sử dụng một sổ hạn mức theo cơ chế sản phẩm. Ngược lại, xem số dư hiện tại không cho phép đổi sự kiện sang điều khoản mới.

### 2.2. Đừng biến điều kiện thông báo thành một phép trừ ngày phổ quát

Để kiểm tra việc thông báo hoặc nộp yêu cầu, cần chốt đủ:

- Quy tắc đến từ điều khoản và phiên bản nào; pháp luật nào có liên quan?
- Mốc khởi tính là xảy ra, phát hiện, chẩn đoán, kết thúc điều trị hay mốc khác?
- Đếm ngày lịch hay ngày làm việc; có bao gồm ngày đầu và ngày cuối không?
- Gửi đi hay được nhận mới đáp ứng điều kiện? Bằng kênh nào và có chứng cứ gì?
- Thông báo ban đầu và yêu cầu chính thức có thời hạn hoặc yêu cầu khác nhau không?
- Có trường hợp được loại trừ khỏi cách đếm, được giải trình hoặc phải chuyển thẩm quyền đánh giá không?
- Hệ quả của việc không đáp ứng là gì và ai có thẩm quyền kết luận?

Khi chưa xác định được các điều này, hệ thống có thể **gắn cờ cần rà soát** và giữ đủ dữ kiện. Nó không được tự tạo quy tắc “quá N ngày thì từ chối” chỉ vì bảng dữ liệu có hai ngày để trừ.

Tách trạng thái “cần kiểm tra thời hạn thông báo” khỏi “sự kiện ngoài phạm vi bảo hiểm”. Đây là hai vấn đề khác nhau, kể cả khi cùng ảnh hưởng đến kết quả cuối.

### 2.3. Có sản phẩm mà thời điểm yêu cầu là điều kiện bảo vệ riêng

Không khái quát rằng thời điểm thông báo chỉ có ý nghĩa vận hành. Một số cấu trúc bảo hiểm trách nhiệm có điều kiện liên quan đến thời điểm yêu cầu lần đầu, thời điểm báo cáo hoặc thời hạn báo cáo mở rộng. Tài liệu của ISMIE minh họa sự khác biệt giữa bảo hiểm theo sự kiện và theo yêu cầu trong bối cảnh trách nhiệm nghề nghiệp Hoa Kỳ. Vì vậy, phải đọc đúng cấu trúc và định nghĩa của hợp đồng, không suy từ ví dụ hoàn trả chi phí trong bài. [Nguồn: ISMIE, Tail Coverage FAQ](https://www.ismie.com/Pages/Tail-Coverage-FAQ).

Trong đặc tả, có thể tách hai kết quả:

```text
Bộ điều khoản và dữ kiện sự kiện áp dụng: đã xác định/chưa xác định
Điều kiện thời gian khác của quyền lợi: đáp ứng/chưa đủ căn cứ/không đáp ứng có căn cứ
```

Đây là mô hình phân tích, không phải một danh mục trạng thái bắt buộc cho mọi hệ thống.

## 3. Lưu thời gian như một dữ kiện có nguồn và lịch sử

### 3.1. Phân biệt lúc xảy ra với lúc hệ thống biết

Ngày 05/07 nhân viên ghi nhận sự kiện xảy ra ngày 28/06. Hai mốc không mâu thuẫn:

- **Ngày 28/06:** dữ kiện nghiệp vụ được khai hoặc xác minh là thời điểm sự kiện.
- **Ngày 05/07:** thời điểm thông tin đó được nhận hoặc ghi nhận trong một luồng cụ thể.

Nếu tài liệu ngày 10/07 làm rõ sự kiện thực sự xảy ra ngày 29/06, cần lưu sự điều chỉnh và căn cứ. Không sửa ngày nhận thông báo thành 29/06, cũng không xóa dấu vết trước đây từng ghi 28/06.

| Thành phần của bản ghi mốc | Ý nghĩa |
|---|---|
| Loại mốc | Sự kiện, thông báo, nhận yêu cầu, nhận chứng từ, đủ hồ sơ, quyết định hoặc thanh toán |
| Giá trị thời gian | Ngày hoặc thời điểm với độ chính xác được chứng minh |
| Múi giờ hoặc quy ước địa phương | Giúp diễn giải đúng khi gần ranh giới ngày, kỳ hoặc lãnh thổ |
| Nguồn | Lời khai, chứng từ, bản ghi kênh tiếp nhận hoặc kết quả xác minh |
| Tình trạng | Khai báo, đang xác minh, đã xác minh hoặc có xung đột |
| Thời điểm ghi nhận | Lúc hệ thống lưu hoặc tiếp nhận bản tin này |
| Người/đơn vị xác nhận | Ai chịu trách nhiệm về kết luận, theo thẩm quyền nào |
| Liên kết thay thế | Bản ghi trước, lý do chỉnh sửa và quyết định nào bị ảnh hưởng |

Không bịa giờ `00:00` rồi coi đó là thời điểm chính xác khi chứng cứ chỉ có ngày. Có thể lưu độ chính xác là “ngày”, “khoảng thời gian” hoặc “chưa đủ căn cứ” theo mô hình của hệ thống. Nếu sự thiếu chính xác ảnh hưởng phiên bản quyền lợi, phải chuyển xác minh thay vì âm thầm chọn một phía của ranh giới.

### 3.2. Các kênh có thể ghi nhận những mốc khác nhau

Khách hàng gọi cho người tư vấn ngày 03/07, gửi email ngày 04/07, tạo hồ sơ trên cổng ngày 05/07 và nhân viên nhập vào hệ thống lõi ngày 06/07. Không mặc định ngày 06/07 là ngày thông báo duy nhất.

Cần xác minh:

1. Kênh nào được công nhận cho loại thông báo hoặc yêu cầu này?
2. Đầu mối nhận có thẩm quyền tiếp nhận theo cơ chế được áp dụng không?
3. Có bằng chứng gửi, nhận và nội dung tối thiểu nào?
4. Bản tin đến hệ thống lõi là thông báo gốc, bản sao hay dữ liệu nhập lại?

Một người tư vấn là điểm liên hệ không tự có mọi thẩm quyền tiếp nhận, quyết định hoặc nhận tiền. Trường hợp chưa chốt vai trò kênh phải được ghi thành vấn đề cần xác nhận, không tự chọn ngày thuận tiện cho hệ thống.

### 3.3. “Đủ hồ sơ” phải có căn cứ, không được ghi lùi tùy ý

Ngày nhận tài liệu cuối cùng và ngày nhân viên xác nhận hồ sơ đủ điều kiện có thể khác nhau. Ví dụ tài liệu đến ngày 12/07, được kiểm tra ngày 14/07. Đặc tả cần xác định mốc nào điều khiển đồng hồ nghiệp vụ theo nguồn đã chốt, đồng thời giữ cả hai dấu vết.

Nên có bản ghi cho từng lần đánh giá:

```text
Đánh giá hồ sơ D-01
  Điều kiện được kiểm: theo bộ yêu cầu chứng từ của quyền lợi đang xét
  Chứng từ được dùng: DS-01, DS-02, DS-03
  Chứng từ cuối trong tập đến: 12/07/2027
  Nhân viên xác nhận: 14/07/2027
  Mốc áp dụng cho bước xử lý: theo quy tắc đã được chốt
  Phần còn cần xác minh: ghi rõ, nếu có
  Lý do và thẩm quyền điều chỉnh mốc: phải truy nguyên được
```

Không cho phép một nút “đánh dấu chưa đủ” tự xóa thời gian đã trôi qua hoặc khởi động lại mọi đồng hồ. Nếu quy trình có cơ chế tạm dừng hoặc chuyển nhánh, cần căn cứ, điều kiện, khoảng thời gian và cách thông tin cho khách hàng; không suy rằng cứ yêu cầu bổ sung là được đặt lại toàn bộ thời hạn.

IAIS ICP 19.10 nhấn mạnh quy trình giải quyết minh bạch, có tài liệu về các bước, thời gian dự kiến và thông tin tiến độ cho người yêu cầu. Bài học vận dụng nguyên tắc đó để yêu cầu một lịch sử giải thích được, không dùng ICP làm thời hạn pháp luật cho hợp đồng Việt Nam. [Nguồn: IAIS, ICP 19 Conduct of Business](https://www.iais.org/icp-online-tool/13530-icp-19-conduct-of-business/).

## 4. Hồ sơ bổ sung, yêu cầu trùng và các quyết định nhiều lần

### 4.1. Bổ sung giấy tờ không tự tạo lại ngày sự kiện

Một hóa đơn nộp sau có thể:

- Bổ sung chi phí hợp lệ cho cùng một sự kiện.
- Làm rõ một dữ kiện đã có mà không tăng số tiền.
- Là bản gửi lại chứng từ đã được sử dụng.
- Thuộc sự kiện khác và phải được phân loại lại.
- Chứng minh dữ kiện thời gian trước đây chưa chính xác, cần tái xét có kiểm soát.

Vì vậy, cần kiểm quan hệ trước khi tính. Không dùng duy nhất ngày tải lên hay tên tập tin để phân biệt. Một chứng từ có thể được chụp lại thành tập tin mới; hai tập tin tên giống nhau có thể chứa dữ liệu khác nhau.

Khi xác nhận cùng sự kiện và cùng quyền lợi, ngày nhận đợt bổ sung được lưu như **một mốc tiếp nhận mới**, còn sự kiện giữ liên kết cũ. Tổng quyền lợi được tính lại theo điều khoản và đơn vị cộng dồn; khoản tăng thêm phải đối chiếu quyết định, phân bổ và tiền đã chi trước đó.

### 4.2. Ngày quyết định không chỉ có một lần duy nhất

Một hồ sơ có thể có:

| Lần | Nội dung | Phải giữ lại |
|---|---|---|
| Q1 | Chấp thuận khoản đủ căn cứ ban đầu | Dữ kiện, điều khoản, bảng tính, người duyệt và số tiền |
| Q2 | Xét chứng từ bổ sung | Liên kết Q1, dữ kiện mới, tổng quyền lợi và phần tăng/giảm |
| Q3 | Xét lại do chứng cứ ngày sự kiện thay đổi | Căn cứ sửa ngày, phiên bản được phục dựng và tác động lên khoản cũ |
| P1, P2 | Thanh toán cho Q1 hoặc phần tăng của Q2 | Mã nghĩa vụ, giao dịch và kết quả đối soát |

Không ghi đè Q1 thành Q2 rồi mất khả năng giải thích vì sao lần trước đã chi một số tiền khác. “Đã giải quyết” ở Q1 không có nghĩa mọi nghĩa vụ liên quan hồ sơ đã đóng vĩnh viễn; ngược lại, nhận lại cùng yêu cầu không có nghĩa phải tạo quyết định và khoản thanh toán mới.

### 4.3. Trùng yêu cầu và thử lại giao dịch là hai lớp khác nhau

- **Yêu cầu trùng:** cùng nội dung quyền lợi được gửi lại qua kênh hoặc lần truyền khác. Cần xác định quan hệ với hồ sơ gốc.
- **Thanh toán thử lại:** cùng nghĩa vụ đã được duyệt được gửi lại khi giao dịch chưa rõ kết quả hoặc thất bại. Không phải một quyền lợi mới.

Giữ cả thời điểm nhận bản sao lẫn mã hồ sơ gốc giúp kiểm tra vận hành. Tuy nhiên, bản sao không được làm mới ngày sự kiện, cấp lại hạn mức hoặc khởi động thêm một khoản chi cho cùng nghĩa vụ.

Nếu kết quả thanh toán chưa chắc chắn, phải đối soát theo quy trình trước khi coi là chưa trả. Không lấy “chưa nhận thông báo thành công” làm bằng chứng đủ rằng khách hàng chưa nhận tiền.

```mermaid
flowchart TD
    A["Nhận thông báo hoặc yêu cầu"] --> B["Nhận diện hợp đồng, người và quyền lợi"]
    B --> C["Đối chiếu sự kiện và hồ sơ gốc"]
    C --> D{"Bản sao hay dữ kiện mới?"}
    D -->|"Bản sao"| E["Liên kết và giữ dấu vết tiếp nhận"]
    D -->|"Dữ kiện mới"| F["Xác minh thời điểm và chứng cứ"]
    F --> G["Phục dựng phiên bản theo mốc áp dụng"]
    G --> H["Kiểm riêng điều kiện thông báo và hồ sơ"]
    H --> I["Tính quyền lợi và kiểm hạn mức dùng chung"]
    I --> J["Lưu quyết định có phiên bản"]
    J --> K["Thông báo kết quả và thực hiện nghĩa vụ"]
    K --> L["Đối soát tiền và giữ lịch sử"]
```

Sơ đồ là khung phân tích. Nhánh thiếu chứng cứ cần được giữ trong trạng thái xác minh ở các bước liên quan; nó không mặc nhiên là nhánh từ chối hoặc chờ vô hạn.

## 5. Ví dụ hoàn chỉnh: sự kiện trước sửa đổi, thông báo và quyết định sau sửa đổi

### 5.1. Bộ điều kiện giả định

Đơn vị tiền là **triệu đồng**. Hợp đồng giả định `HD-N27` bảo vệ chi phí điều trị của Lan trong kỳ từ `01/01/2027 00:00` đến trước `01/01/2028 00:00`, quy ước `UTC+07:00`.

| Vai trò | Dữ kiện giả định |
|---|---|
| Bên mua bảo hiểm | Minh |
| Người được bảo hiểm | Lan |
| Người nộp yêu cầu | Minh, được phép gửi hồ sơ theo quy trình của tình huống |
| Người nhận khoản hoàn trả chi phí đang xét | Lan, đã được xác minh |
| Thu | Được chỉ định cho quyền lợi tử vong riêng; không tự trở thành người nhận khoản điều trị này |

Minh có quyền gửi hồ sơ trong đề bài, nhưng quyền đó không làm Minh thành người được bảo hiểm hoặc người nhận khoản tiền đang xét. Nhánh quyền lợi tử vong không được tính vào ca hoàn trả chi phí này.

Các điều khoản hoàn toàn giả định:

| Mã | Điều kiện để thực hành |
|---|---|
| R-TIME | Quyền lợi chi phí trong bài chọn phạm vi, khấu trừ và giới hạn theo phiên bản áp dụng cho ngày xảy ra tai nạn đã được xác minh |
| R-V1 | Với sự kiện trước 01/07/2027: khấu trừ 1 mỗi sự kiện, giới hạn 30 mỗi sự kiện, trần năm 50 cho nhóm MED/SURG của cùng Lan |
| R-V2 | Từ 01/07/2027, sửa đổi có hiệu lực cho sự kiện từ mốc này: khấu trừ 0,5, giới hạn sự kiện 40, trần năm cho sự kiện thuộc V2 là 70; không hồi tố cho sự kiện trước đó |
| R-LEDGER | V1 và V2 không tạo hai quỹ năm độc lập. Trong kỳ đang xét, mọi sử dụng liên quan vẫn đi vào cùng sổ của Lan; sự kiện thuộc V1 vẫn chịu trần áp dụng 50 |
| R-NOTICE | Trong ca chính, thông báo và yêu cầu đã được đơn vị có thẩm quyền xác nhận đáp ứng điều kiện thời gian của hợp đồng; bài không tự đặt một thời hạn pháp luật |
| R-ADD | Chi phí bổ sung đã xác minh cho cùng sự kiện được cộng để tính tổng, chỉ khấu trừ một lần theo sự kiện; phải trừ phần đã chi cho chính sự kiện khi tìm tiền chi thêm |
| R-ALLOC | Khoản đã phân bổ hợp lệ cho hồ sơ khác phải được tính khi kiểm số dư. Đề bài cung cấp sẵn tình trạng phân bổ; không dùng ngày thông báo đơn thuần để tự đặt thứ tự ưu tiên |

Không đem số 70 trong R-V2 cộng vào 50, không chuyển sự kiện cũ sang V2 do ngày duyệt muộn và không suy rằng một sửa đổi như vậy có ở mọi sản phẩm.

### 5.2. Lịch sử hồ sơ A

Tất cả mốc dưới đây đều thuộc năm 2027. Ngày sự kiện và các điều kiện phạm vi đã được xác minh; chi phí được cung cấp là chi phí hợp lệ sau kiểm tra phạm vi, chưa trừ khấu trừ hay áp giới hạn.

| Mốc | Ngày | Ý nghĩa |
|---|---|---|
| Sự kiện E-A | 28/06 | Lan gặp tai nạn thuộc phạm vi giả định |
| Sửa đổi bắt đầu áp dụng cho sự kiện mới | 01/07 | Không hồi tố E-A |
| Doanh nghiệp nhận thông báo hợp lệ | 05/07 | Lưu bằng chứng kênh nhận N-A |
| Tiếp nhận yêu cầu chính thức | 07/07 | Tạo hồ sơ A, gắn E-A và N-A |
| Nhận đủ tập chứng từ cho lần xét đầu | 12/07 | Bộ phận có thẩm quyền xác nhận điều kiện xử lý của lần này |
| Quyết định Q1 | 19/07 | Duyệt theo dữ kiện và sổ hạn mức lúc Q1 |
| Thanh toán P1 được đối soát thành công | 21/07 | Chuyển tiền cho Lan theo Q1 |
| Nhận chứng từ bổ sung | 10/09 | Chưa tự coi là chi phí mới hợp lệ |
| Hoàn tất xác minh bổ sung | 15/09 | Xác nhận cùng E-A, chi phí mới chưa được tính |
| Quyết định Q2 | 18/09 | Tính lại tổng quyền lợi, kiểm lại sổ dùng chung |

Ngày 19/07 là ngày quyết định đầu, không phải ngày xảy ra E-A. Ngày 21/07 là kết quả thanh toán đầu, không thay ngày quyết định. Đợt ngày 10/09 có mốc tiếp nhận mới nhưng không tạo lại tai nạn vào tháng 9.

### 5.3. Quyết định Q1: dùng bản cũ, kiểm sổ hiện tại

Tại Q1:

- Chi phí hợp lệ ban đầu của E-A: **24**.
- Các sự kiện khác đã chi trong cùng sổ hạn mức của Lan: **20**.
- Hồ sơ B độc lập đang có phân bổ hợp lệ: **4**; chưa chuyển thành đã chi.
- Không có khoản phân bổ hoặc khoản đã chi nào khác.
- B cũng thuộc nhóm phải tính vào trần liên quan của ca này; thứ tự phân bổ 4 cho B đã được chốt trước và được cung cấp như dữ kiện đầu vào.

E-A ngày 28/06 thuộc V1. Công thức cho đúng ca giả định:

```text
Mức E-A trước hạn mức năm = min(max(24 - 1, 0), 30) = 23
Phần năm còn để cấp cho A tại Q1 = max(50 - 20 - 4, 0) = 26
Tổng cấp cho A ở Q1 = min(23, 26) = 23
```

P1 sau đó đã chi 23. Tình trạng sổ được đối chiếu:

| Thành phần | Số tiền |
|---|---:|
| Đã chi cho các sự kiện khác | 20 |
| Đã chi cho E-A | 23 |
| Đang phân bổ cho B | 4 |
| Chưa phân bổ theo trần V1 50 | 3 |

Khi 23 chuyển từ được phân bổ sang đã chi, không giữ cả hai lần trong tổng sử dụng. Nếu vừa tính “A được phân bổ 23” vừa cộng “A đã trả 23”, số dư sẽ sai dù các ngày đều đúng.

### 5.4. Quyết định Q2: giấy tờ đến muộn không tạo khấu trừ hay phiên bản mới

Ngày 15/09, xác minh cho thấy chứng từ bổ sung làm chi phí hợp lệ của cùng E-A tăng thêm **8**. Trong ca chính, các hồ sơ khác vẫn đã chi 20 và B vẫn đang giữ phân bổ 4; không có biến động khác. P1 của A đã đối soát thành công 23.

```text
Tổng chi phí hợp lệ E-A = 24 + 8 = 32
Mức E-A trước hạn mức năm = min(max(32 - 1, 0), 30) = 30
Phần năm có thể dành cho toàn bộ A = max(50 - 20 - 4, 0) = 26
Tổng cấp cho A sau bổ sung = min(30, 26) = 26
Đã chi cho chính A = 23
Khoản có thể cấp thêm ở Q2 = max(26 - 23, 0) = 3
```

Ở đây đã khấu trừ 1 **một lần** trên tổng chi phí sự kiện. Không trừ 1 lần nữa cho chứng từ tháng 9. Không dùng khấu trừ 0,5 hoặc giới hạn 40 của V2, bởi E-A không đổi ngày và sửa đổi không hồi tố.

Cũng không dùng `3` còn lại sau Q1 làm trần **tổng** của A rồi trừ tiếp 23; cách đó trừ khoản của chính A hai lần. Con số 26 là phần tối đa dành được cho toàn bộ A khi đã loại các sử dụng của hồ sơ khác.

Mức theo điều kiện riêng của E-A là 30, trong khi tổng phân bổ tại Q2 mới là 26. Chênh 4 phải được biểu diễn theo quy tắc phân bổ và phản hồi của sản phẩm, không tự biến thành quyết định từ chối do loại trừ. Tháng 9 không cấp một sổ năm mới và cũng không tự kết luận có tiền chờ sẽ chắc chắn được trả sau này.

### 5.5. Các nhánh độc lập và ảnh chụp đầu vào

Hai dòng đầu dưới đây bắt đầu sau khi khoản 3 của Q2 đã được thanh toán và đối soát thành công, tổng A đã chi là 26. Hai dòng cuối là tình huống thay thế **trước Q2**: quay lại ảnh chụp A mới chi 23, rồi xét tính chất chứng từ tháng 9. Xét **riêng từng nhánh**, không nối các nhánh thành cùng diễn biến:

| Nhánh | Dữ kiện tiếp theo | Kết quả đối chiếu |
|---|---|---|
| B được hủy phân bổ đúng căn cứ | 4 của B được giải phóng, các khoản khác không đổi | A có thể được xét cấp thêm tối đa 4 theo điều kiện đã cho: tổng A lên 30; 20 + 30 = 50 |
| B được trả theo quyết định hợp lệ | 4 chuyển từ phân bổ sang đã chi, không tạo chi thứ hai | Sổ vẫn đã dùng 20 + 26 + 4 = 50; không có thêm 4 khả dụng cho A |
| Chứng từ tháng 9 là bản sao đã tính | Trước Q2, A đã chi 23; không có chi phí mới thực chất | Chi phí của A vẫn 24, tổng cấp vẫn 23, cấp thêm 0; liên kết bản sao và giữ dấu vết nhận |
| Chứng từ tháng 9 thuộc tai nạn khác | Trước Q2, A đã chi 23; quan hệ chứng từ mới với E-A bị bác bỏ sau xác minh | Không cộng 8 vào A; phân loại sự kiện riêng và kiểm lại điều kiện, khấu trừ, phiên bản, hạn mức |

B được giải phóng vào ngày nào không sửa ngày E-A, ngày thông báo A hoặc ngày Q1. Nó làm thay đổi khả năng phân bổ tại lần xét tiếp theo. Hồ sơ giữ nguyên lịch sử nhưng có thêm quyết định và bút toán được giải thích.

### 5.6. Tách đo thời gian xử lý khỏi kết luận quyền lợi

Theo lịch của ca chính:

- Từ ngày nhận thông báo 05/07 đến ngày quyết định 19/07 là một khoảng khác với từ ngày nhận đủ tập chứng từ 12/07 đến 19/07.
- Từ 19/07 đến thanh toán 21/07 là khâu thực hiện nghĩa vụ, không phải thời gian xác minh sự kiện.
- Đợt bổ sung có chuỗi riêng 10/09 → 15/09 → 18/09, vẫn liên kết Q1 và E-A.

Chỉ nhìn các mốc này **chưa đủ kết luận có vi phạm thời hạn hay không**. Cần đối chiếu quy tắc khởi tính, ngày lịch/ngày làm việc, điều kiện xác minh, quy định hợp đồng và pháp luật áp dụng. Không lấy một chuẩn dịch vụ của doanh nghiệp khác làm thước đo tự động.

### 5.7. Sản phẩm bàn giao cho nhóm xử lý và kiểm thử

Một bảng quyết định cho ca này cần nêu:

| Nội dung | Kết quả cần thể hiện |
|---|---|
| Sự kiện | E-A, 28/06/2027, đã xác minh; nguồn chứng cứ truy nguyên được |
| Bộ điều khoản | V1; đã xem xét sửa đổi 01/07 nhưng không áp do không hồi tố |
| Thông báo và yêu cầu | N-A 05/07, yêu cầu A 07/07; điều kiện thời gian đã được xác nhận trong giả định |
| Quyết định | Q1 ngày 19/07, Q2 ngày 18/09, mỗi lần có ảnh chụp dữ kiện và bảng tính |
| Bổ sung | Chứng từ đến 10/09, xác minh 15/09; cùng E-A và chưa sử dụng trước |
| Tính tiền | Q1 tổng 23; Q2 tổng 26, cấp thêm 3 trong ca chính |
| Người nhận | Lan; không suy từ người nộp Minh hoặc chỉ định tử vong của Thu |
| Sổ hạn mức | Một sổ dùng chung cho kỳ, loại đúng khoản của chính A khi tính tổng, ghi rõ 4 của B |
| Thanh toán | P1 đã chi 23; khoản tăng của Q2 là nghĩa vụ riêng liên kết Q2, không trả lại toàn bộ 26 |

Các điểm phân tích đáng giữ:

1. **Lịch sử nguồn:** mỗi mốc có ý nghĩa và chứng cứ, không được thay bằng ngày nhập dữ liệu.
2. **Lịch sử quyền lợi:** phiên bản theo sự kiện và phạm vi sửa đổi, không theo ngày ra quyết định.
3. **Lịch sử xử lý:** thông báo, yêu cầu, đủ hồ sơ, quyết định và thanh toán không gộp một trạng thái.
4. **Lịch sử tài chính:** hạn mức dùng chung và khoản đã chi được đối chiếu tại mỗi lần xét, không cấp lại vì nhận thêm giấy tờ.
5. **Ranh giới chủ thể:** quyền nộp hồ sơ, quyền được bảo vệ và quyền nhận tiền phải kiểm tra riêng.

### 5.8. Bộ tiêu chí nghiệm thu đầu-cuối

Các tiêu chí sau là phần kiểm thử của chính sản phẩm bàn giao `HD-N27`, không phải thời hạn xử lý áp dụng chung. Đơn vị tiền vẫn là triệu đồng. Mỗi dòng dùng đúng ảnh chụp đã nêu; hai dòng về B là các nhánh độc lập sau khi A đã chi đủ 26, không chạy nối tiếp nhau.

| Mã | Given — Cho trước | When — Khi | Then — Kết quả và bằng chứng cần đạt |
|---|---|---|---|
| T01 | E-A đã xác minh ngày 28/06; N-A đến 05/07; yêu cầu nhận 07/07; sửa đổi không hồi tố từ 01/07 | Tiếp nhận yêu cầu A | Lưu riêng ba mốc và nguồn tiếp nhận; phục dựng V1 cho E-A. Không thay ngày sự kiện bằng 05/07 hoặc 07/07 để áp V2 |
| T02 | Tập chứng từ lần đầu nhận đủ 12/07; Q1 ngày 19/07; P1 đối soát thành công 21/07 | Xuất lịch sử xử lý hoặc báo cáo | Hiển thị riêng nhận đủ, quyết định và thanh toán. Chỉ tiêu kết thúc ở 21/07 không được gắn nhãn ngầm là thời gian ra quyết định; quy tắc khởi tính phải có căn cứ riêng |
| T03 | Tại Q1, chi phí hợp lệ 24; V1 khấu trừ 1, giới hạn sự kiện 30; hồ sơ khác đã chi 20 và B đang phân bổ 4 trên trần 50 | Tính và duyệt lần đầu | Tổng quyền lợi A là 23; lưu phép tính `min(24 - 1, 30, 50 - 20 - 4)`. Khi P1 trả 23, chuyển sử dụng từ phân bổ sang đã chi, không cộng cả hai; còn 3 khả dụng |
| T04 | P1 đã trả 23; chứng từ mới đến 10/09, xác minh 15/09 là 8 chi phí mới của E-A; các khoản khác vẫn 20 và 4 | Ra Q2 ngày 18/09 | Giữ V1, tính chi phí lũy kế 32, tổng cấp A là 26 và cấp thêm 3. Lưu đủ mốc nhận, xác minh, quyết định; không khấu trừ lần hai hoặc dùng trần tổng A bằng số dư 3 |
| T05 | Quay về trước Q2: A đã chi 23 và đợt tháng 9 chỉ chứa bản sao chứng từ đã tính | Xác minh nội dung đợt gửi lại | Liên kết về hồ sơ gốc, giữ mốc nhận mới nhưng chi phí vẫn 24, tổng A vẫn 23, cấp thêm 0. Không tạo sự kiện, sổ hạn mức hoặc nghĩa vụ tiền mới |
| T06 | Quay về trước Q2: A đã chi 23; tài liệu tháng 9 được chứng minh thuộc một tai nạn khác | Phân loại quan hệ chứng từ | Không cộng 8 vào E-A. Chuyển xác minh sự kiện riêng, điều kiện, phiên bản và hạn mức; không dùng ngày tải lên để tự xác định ngày tai nạn mới |
| T07 | Trong một nhánh riêng, A đã trả tổng 26, các hồ sơ khác đã chi 20, B còn phân bổ 4 | B được giải phóng toàn bộ 4 đúng căn cứ, A được tái xét | Có thể cấp thêm tối đa 4 cho A sau phê duyệt: tổng A lên 30, sổ thành 20 + 30 = 50. Giữ lịch sử Q1/Q2, tạo quyết định và bút toán mới; không sửa ngày E-A |
| T08 | Trong nhánh thay thế, A đã trả tổng 26, các hồ sơ khác đã chi 20, B còn phân bổ 4 | B được thanh toán 4 | Chuyển 4 từ phân bổ sang đã chi một lần; tổng dùng vẫn 50 và A không có thêm 4 khả dụng. Không coi việc hết phân bổ B là giải phóng hạn mức khi tiền B đã chi |
| T09 | Minh là bên mua/người nộp; Lan là người được bảo hiểm và người nhận khoản điều trị đã xác minh; Thu chỉ được chỉ định cho quyền lợi tử vong | Chuẩn bị nghĩa vụ tăng thêm 3 theo Q2 | Đối chiếu quyền nhận của khoản điều trị và trả cho Lan. Không suy Minh nhận vì nộp hồ sơ hoặc Thu nhận mọi quyền lợi vì có tên trong chỉ định khác |
| T10 | Q2 chỉ tạo nghĩa vụ tăng thêm 3; kết quả giao dịch thực hiện nghĩa vụ này chưa rõ | Nhận yêu cầu gửi lại hoặc thử lại thanh toán | Đối soát giao dịch và liên kết nghĩa vụ Q2 trước khi thực hiện tiếp theo quy trình. Không trả lại tổng 26, không tự coi là đã thất bại và không tạo hồ sơ quyền lợi mới chỉ vì chưa có thông báo thành công |

Nếu bằng chứng sau này làm thay đổi chính ngày E-A, bộ kết quả trên phải được đánh giá tác động lại theo thẩm quyền. Không giữ nguyên bảng tính bằng cách sửa âm thầm lịch sử thông báo hoặc quyết định cho khớp kết quả cũ.

## 6. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Điền ngày nhận thông báo vào ngày sự kiện | Chọn sai phiên bản, kỳ hoặc điều kiện bảo vệ | Có trường riêng, nguồn và trạng thái xác minh; không tự lấp chỗ trống bằng ngày vận hành |
| Dùng điều khoản mới nhất tại ngày duyệt | Sự kiện cũ bị nâng/hạ quyền lợi sai căn cứ | Phục dựng quyền lợi theo mốc và phạm vi được áp dụng, giữ nguồn sửa đổi |
| Coi thông báo là hồ sơ đã đủ | Bắt đầu sai đồng hồ hoặc hứa kết quả khi còn thiếu căn cứ | Tách tiếp nhận thông báo, yêu cầu và đánh giá hồ sơ; định nghĩa điều kiện từng bước |
| Coi yêu cầu bổ sung là quyền đặt lại toàn bộ thời hạn | Che thời gian chờ hoặc gây xử lý không minh bạch | Chỉ thay đổi đồng hồ khi có căn cứ, ghi lý do và khoảng thời gian cụ thể |
| Lưu một “ngày giải quyết” cho cả duyệt và trả tiền | Báo cáo sai, khó tìm khoản đã duyệt nhưng chưa trả | Đặt tên theo kết quả, giữ quyết định, thông báo và đối soát thanh toán riêng |
| Lấy ngày nhập lõi làm ngày doanh nghiệp nhận đầu tiên | Làm mất tiếp nhận qua kênh có giá trị trước đó | Giữ nguồn gốc bản tin và bằng chứng nhận, phân biệt dữ liệu đồng bộ |
| Tự coi gửi cho bất kỳ người tư vấn nào là thông báo hợp lệ | Kết luận thời gian không có căn cứ về kênh | Xác minh thẩm quyền và định nghĩa kênh theo nguồn được áp dụng |
| Bổ sung cùng sự kiện nhưng khấu trừ lại | Tính thiếu hoặc trả sai, khó giải thích | Kiểm quan hệ chứng từ, tính lại tổng theo sự kiện rồi đối chiếu đã chi |
| Mỗi lần tải hồ sơ tạo sổ hạn mức mới | Trả trùng hoặc vượt trần dùng chung | Liên kết sự kiện, quyền lợi và kỳ; kiểm các khoản sử dụng liên quan |
| Dùng số dư tại ngày sự kiện cho quyết định hiện tại | Bỏ sót phân bổ hoặc chi trả của hồ sơ khác | Giữ điều khoản lịch sử, nhưng kiểm sổ sử dụng tại lần quyết định theo cơ chế đã chốt |
| Đổi ngày sự kiện mà không đánh giá quyết định cũ | Tái xét không nhất quán hoặc xóa dấu vết tiền đã chi | Lưu chỉnh sửa có lý do, xác định tác động, tạo quyết định điều chỉnh theo thẩm quyền |
| Đồng nhất bên mua, người yêu cầu và người nhận | Trả nhầm người hoặc dùng sai tư cách giao dịch | Đối chiếu vai trò của quyền lợi cụ thể và hồ sơ nhận tiền hợp lệ |

## 7. Bài thực hành

Mỗi bài là một ca **độc lập**. Không nối số dư hoặc kết quả từ bài này sang bài khác. Đơn vị tiền trong bài 2–3 là triệu đồng; không sử dụng một thời hạn pháp luật tự giả định để giải đề.

### Bài 1: Giải nghĩa sáu mốc

Một hồ sơ độc lập có điều kiện giả định: phiên bản được chọn theo ngày tai nạn đã xác minh; V1 áp dụng cho sự kiện trước `01/07/2027 00:00 UTC+07:00`, V2 áp dụng từ mốc đó và không hồi tố. Không có điều kiện nào khác làm thay đổi lựa chọn phiên bản trong bài này. Hồ sơ có các mốc:

- Sự kiện đã xác minh: 28/06/2027.
- Thông báo hợp lệ: 05/07/2027.
- Nhận yêu cầu: 07/07/2027.
- Hồ sơ đủ điều kiện cho lần xét đầu: 12/07/2027.
- Quyết định chấp thuận: 19/07/2027.
- Thanh toán được đối soát thành công: 21/07/2027.

Lập bảng chỉ rõ mốc chọn phiên bản, mốc tiếp nhận và mốc kết quả. Chọn V1 hay V2, giải thích. Nếu một báo cáo lấy 21/07 làm “ngày giải quyết”, nhóm phân tích cần chốt lại điều gì trước khi dùng báo cáo đo thời gian ra quyết định?

### Bài 2: Bổ sung không tạo lại sự kiện

Ca độc lập có sự kiện ngày 28/06/2027, dùng V1: khấu trừ 1/sự kiện, giới hạn 30/sự kiện, trần năm dùng chung 50. Mọi điều kiện phạm vi, thông báo và người nhận đã được xác minh. Các hồ sơ khác đã chi 20, **không có phân bổ khác**.

Chi phí hợp lệ ban đầu 24 đã được tính đúng và đã thanh toán 23. Tháng 9, chứng từ mới đã xác minh cho cùng sự kiện tăng chi phí hợp lệ thêm 8. Không có sử dụng khác giữa hai lần xét.

Tính tổng quyền lợi sau bổ sung, khoản chi thêm và tổng sử dụng sổ năm. Cho biết ngày thông báo hoặc ngày duyệt tháng 9 có làm thay khấu trừ và giới hạn V1 không. Nếu tháng 9 chỉ là bản sao chứng từ cũ, kết quả thay đổi thế nào?

### Bài 3: Chưa rõ ngày ở ranh giới phiên bản

Một hồ sơ độc lập được thông báo ngày 04/07/2027. Khách hàng khai tai nạn lúc `30/06/2027 23:50 UTC+07:00`, nhưng một tài liệu khác ghi `01/07/2027 00:10 UTC+07:00`; chưa rõ tài liệu thứ hai nói thời điểm tai nạn hay thời điểm tiếp nhận cấp cứu.

Phiên bản V1 áp dụng trước 01/07: khấu trừ 1; V2 từ 01/07: khấu trừ 0,5. Chi phí hợp lệ là 10, các giới hạn còn đủ và không có phân bổ khác. Mọi điều kiện khác được giả định đáp ứng; chỉ ngày sự kiện chưa chốt.

- Có thể dùng 04/07 để chọn V2 không?
- Cần làm rõ dữ kiện và ý nghĩa tài liệu nào?
- Tính hai kết quả có điều kiện để minh họa ảnh hưởng của ngày sự kiện, nhưng không coi một trong hai là quyết định đã được phê duyệt.
- Nêu bản ghi cần giữ khi cuối cùng xác minh được ngày đúng.

### Bài 4: Đặc tả kênh nhận và đồng hồ xử lý

Một ca độc lập có các dữ kiện:

1. Khách hàng gửi tin nhắn cho người tư vấn ngày 03/07.
2. Cổng thông báo được chỉ định nhận nội dung bắt buộc lúc 09:00 ngày 05/07, có biên nhận; hệ thống lõi nhập bản tin lúc 08:00 ngày 06/07.
3. Tài liệu cuối cần cho bước xét đến ngày 12/07; nhân viên xác nhận đạt điều kiện ngày 14/07.
4. Quyết định ra ngày 19/07; ngân hàng xác nhận thanh toán ngày 21/07.

Nguồn của ca này đã xác định cổng ngày 05/07 là kênh nhận hợp lệ; **chưa có căn cứ** kết luận tin nhắn người tư vấn ngày 03/07 đáp ứng một điều kiện thông báo khác. Chưa cung cấp quy tắc chọn ngày bắt đầu, ngày lịch/ngày làm việc hoặc nhánh xác minh cho thời hạn xử lý.

Soạn bảng dữ liệu và ba câu hỏi cần xác nhận. Phân biệt dữ kiện đã biết với kết luận chưa đủ căn cứ. Có thể tự kết luận doanh nghiệp quá hạn từ các ngày trong đề không? Giải thích cách lưu ngày 12/07 và 14/07 mà không xóa hoặc ghi lùi dấu vết.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Loại mốc | Ngày | Công dụng trong đề |
|---|---|---|
| Sự kiện | 28/06 | Chọn V1 theo ngày tai nạn và điều kiện không hồi tố trong đề |
| Thông báo | 05/07 | Tiếp nhận thông báo hợp lệ, kiểm riêng điều kiện thông báo đã xác nhận |
| Yêu cầu | 07/07 | Tiếp nhận yêu cầu, không tự coi là đủ hồ sơ |
| Đủ điều kiện xét đầu | 12/07 | Mốc xử lý theo đúng định nghĩa của ca, không thay ngày sự kiện |
| Quyết định | 19/07 | Ghi lần quyết định và người có thẩm quyền quyết định |
| Thanh toán | 21/07 | Ghi kết quả thực hiện nghĩa vụ, không thay ngày quyết định |

Sử dụng V1 vì sự kiện 28/06, không phải vì hồ sơ được nộp sớm hay muộn. Báo cáo lấy 21/07 đang đo đến mốc thanh toán, chưa chắc là báo cáo thời gian ra quyết định. Phải chốt tên chỉ tiêu, điểm bắt đầu/kết thúc, quy tắc lịch và các nhánh; giữ 19/07 riêng thay vì sửa nó thành 21/07.

**Bài 2**

```text
Chi phí lũy kế = 24 + 8 = 32
Mức trước trần năm = min(max(32 - 1, 0), 30) = 30
Phần năm dành được cho toàn bộ hồ sơ = 50 - 20 = 30
Tổng quyền lợi = min(30, 30) = 30
Đã chi chính hồ sơ = 23
Chi thêm = 30 - 23 = 7
Tổng sử dụng năm sau khi chi thêm = 20 + 23 + 7 = 50
```

Không có phân bổ 4 của B trong bài độc lập này; không được kéo dữ kiện B từ ca chính vào. Tháng 9 không làm thay V1 hoặc tạo khấu trừ thứ hai. Nếu chỉ là bản sao chứng từ đã tính, chi phí vẫn 24, tổng quyền lợi vẫn 23, chi thêm 0; ghi nhận và liên kết bản sao với hồ sơ gốc.

**Bài 3**

Không dùng 04/07 để thay ngày sự kiện. Cần xác định hai tài liệu đang ghi cùng loại mốc hay không, nguồn, độ chính xác và kết quả xác minh; đặc biệt thời điểm tiếp nhận cấp cứu không tự là thời điểm tai nạn. Hai kết quả có điều kiện là:

- Nếu xác minh sự kiện trước 01/07: `10 - 1 = 9`.
- Nếu xác minh sự kiện từ 01/07 và đáp ứng điều kiện V2: `10 - 0,5 = 9,5`.

Đây là so sánh ảnh hưởng, không phải quyền chọn kết quả thuận tiện. Giữ cả lời khai và tài liệu, thời điểm ghi nhận, giải thích xung đột, căn cứ kết luận và người xác nhận. Nếu đã có quyết định trước đó, đánh giá tác động và tạo lịch sử tái xét phù hợp, không xóa bản cũ hoặc tự thu hồi/chi thêm khi chưa có thẩm quyền.

**Bài 4**

Bảng tối thiểu phải giữ riêng:

| Dữ kiện | Giá trị | Tình trạng |
|---|---|---|
| Khách hàng nhắn người tư vấn | 03/07 | Có tương tác, chưa chốt giá trị thông báo theo điều kiện khác |
| Cổng chỉ định nhận | 05/07 09:00 | Có biên nhận và được xác định hợp lệ trong ca |
| Nhập hệ thống lõi | 06/07 08:00 | Mốc vận hành, không thay biên nhận cổng |
| Nhận tài liệu cuối | 12/07 | Mốc nhận tài liệu |
| Xác nhận đạt điều kiện | 14/07 | Mốc đánh giá, phải giữ căn cứ và người xác nhận |
| Quyết định | 19/07 | Kết quả xét |
| Thanh toán xác nhận | 21/07 | Kết quả thực hiện nghĩa vụ |

Ba nhóm câu hỏi cần chốt: nguồn và điều kiện nào quy định mốc bắt đầu; quy tắc lịch và cách xử lý nhánh xác minh ra sao; “giải quyết” đang kết thúc ở quyết định, thông báo hay thanh toán. Cũng cần làm rõ giá trị của kênh người tư vấn nếu điều đó ảnh hưởng quyền lợi. Chưa đủ căn cứ kết luận quá hạn; không tự áp thời hạn từ doanh nghiệp hoặc sản phẩm khác. Lưu ngày nhận tài liệu 12/07 và ngày xác nhận 14/07 riêng; nếu quy tắc chọn một ngày làm mốc có hiệu lực cho đồng hồ, gắn lựa chọn với nguồn, không ghi đè dấu vết ngày kia.

</details>

## 8. Câu hỏi tự kiểm tra

1. Vì sao ngày thông báo sau khi hợp đồng hết hạn chưa đủ để kết luận sự kiện không được xem xét?
2. Khi một quyền lợi còn có điều kiện về thời điểm yêu cầu lần đầu hoặc báo cáo, chỉ chọn phiên bản theo ngày sự kiện đã đủ chưa?
3. Tại sao phải giữ cả ngày nhận tài liệu và ngày xác nhận hồ sơ đạt điều kiện?
4. Hồ sơ bổ sung có thể làm thay đổi số tiền mà không đổi ngày sự kiện không? Trường hợp nào cần kiểm lại chính dữ kiện ngày sự kiện?
5. Vì sao dùng phiên bản lịch sử không đồng nghĩa với dùng số dư hạn mức lịch sử?
6. Một lần thanh toán chưa rõ kết quả có phải là căn cứ tạo lại yêu cầu quyền lợi và trả lại toàn bộ tổng được duyệt không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Phải đọc thời điểm sự kiện và cấu trúc bảo vệ, điều kiện thông báo/nộp yêu cầu, các thời hạn liên quan và nguồn áp dụng. Ngày hợp đồng hết hạn không tự xóa mọi nghĩa vụ sự kiện cũ; nhưng sự kiện trong thời hạn cũng chưa tự chứng minh mọi điều kiện khác đã đáp ứng. Không kết luận chỉ từ một ngày.
2. Chưa đủ. Cần kiểm riêng điều kiện thời gian khác theo đúng hợp đồng, định nghĩa và quy định áp dụng; không lấy ví dụ hoàn trả chi phí dựa trên sự kiện để giải mọi cấu trúc bảo hiểm trách nhiệm.
3. Hai mốc phản ánh hai việc khác nhau. Chỉ giữ mốc đánh giá có thể che thời gian chờ nội bộ; chỉ giữ mốc nhận có thể mất dấu việc xác minh. Mốc điều khiển đồng hồ cần nguồn và quy tắc rõ, không thay thế lịch sử thực tế.
4. Có: chứng từ mới hợp lệ của cùng sự kiện làm tăng chi phí được xác minh, nhưng phải tính tổng và đối chiếu đã chi. Nếu chứng cứ mới cho thấy ngày trước đây sai hoặc tài liệu đang ghi một loại mốc khác, cần quy trình xác minh/tái xét ngày; không tự đổi sang ngày nhận bổ sung.
5. Phiên bản lịch sử xác định quy tắc và trần áp dụng cho sự kiện; những hồ sơ khác có thể đã sử dụng hoặc được phân bổ thêm cùng hạn mức trước lần xét hiện tại. Phải kiểm sổ theo cơ chế dùng chung và kỳ đúng, không cấp trùng số dư đã dùng, cũng không nạp lại sổ do một sửa đổi.
6. Không. Phải đối soát giao dịch và nghĩa vụ đã duyệt, phân biệt thử lại với quyền lợi mới. Một lần gửi lại không đổi sự kiện, không cấp lại hạn mức và không tự chứng minh khoản trước chưa trả; việc xử lý tiếp theo cần căn cứ kết quả thanh toán và quy trình đã chốt.

</details>

## 9. Checklist rà soát đặc tả thời gian của yêu cầu

- [ ] Đã định nghĩa sự kiện ở cấp quyền lợi, không lấy mặc định ngày đầu tiên trên chứng từ.
- [ ] Đã tách ngày sự kiện, ngày biết sự kiện nếu liên quan, thông báo và nhận yêu cầu.
- [ ] Các kênh có bằng chứng tiếp nhận và thẩm quyền/giá trị được xác định đúng phạm vi.
- [ ] Ngày nhập hoặc đồng bộ không ghi đè ngày nhận gốc.
- [ ] Mốc quan trọng có nguồn, độ chính xác, múi giờ và tình trạng xác minh.
- [ ] Có cách xử lý ngày chưa rõ hoặc chứng cứ xung đột, nhất là ở biên phiên bản và kỳ.
- [ ] Bộ điều khoản theo sự kiện đã được phục dựng, có xem phạm vi sửa đổi và điều kiện hồi tố/chuyển tiếp.
- [ ] Điều kiện thông báo và nộp yêu cầu được kiểm riêng, không tạo công thức quá hạn phổ quát.
- [ ] Ngày nhận chứng từ, ngày đánh giá đủ điều kiện và các lần bổ sung không bị gộp.
- [ ] Đồng hồ xử lý có mốc bắt đầu/kết thúc và quy tắc lịch được chốt từ nguồn đúng.
- [ ] Quyết định, thông báo kết quả, phát lệnh và thanh toán đối soát có lịch sử riêng.
- [ ] Chứng từ bổ sung và yêu cầu trùng được kiểm trước khi cộng chi phí hoặc tạo nghĩa vụ.
- [ ] Hạn mức chung dùng đúng kỳ/khóa, phân biệt đã chi và đang phân bổ; không trừ khoản của chính hồ sơ hai lần.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, người yêu cầu và người nhận tiền được phân biệt.
- [ ] Chỉnh sửa mốc có căn cứ, người xác nhận và đánh giá ảnh hưởng đến quyết định đã có.
- [ ] Có thể giải thích một kết quả từ dữ kiện thời gian qua phiên bản, bảng tính và giao dịch thực tế.

## 10. Ghi nhớ

Ngày sự kiện giúp xác định sự thật và phạm vi quyền lợi theo nguồn áp dụng. Ngày thông báo và nhận yêu cầu chứng minh hành vi tiếp nhận, còn ngày đủ hồ sơ, quyết định và thanh toán phản ánh các chặng xử lý khác nhau. Cần đọc tất cả trong quan hệ với hợp đồng, không chọn một ngày duy nhất rồi ép mọi quy tắc chạy theo nó.

Với cùng sự kiện, giấy tờ nộp sau có thể làm thay đổi dữ kiện được xác minh và số tiền được xét thêm, nhưng không tự làm mới hợp đồng, khấu trừ, kỳ hay hạn mức. Một hồ sơ được xử lý tốt phải giữ được cả **điều gì có hiệu lực đối với sự kiện** và **điều gì đã thực sự diễn ra trong quá trình giải quyết**.

## Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu ngày 17/12/2026. Chúng hỗ trợ sự phân biệt quy trình và cấu trúc thời gian; không cung cấp các mã R, tỷ lệ hoặc số tiền của tình huống giả định.

1. [AIA Việt Nam — Dịch vụ giải quyết quyền lợi bảo hiểm](https://www.aia.com.vn/vi/dich-vu/giai-quyet-quyen-loi-bao-hiem.html): ví dụ doanh nghiệp phân biệt điều kiện đầy đủ/hợp lệ, xác minh thêm và cập nhật tiến độ. Cam kết dịch vụ trên trang phải đọc đúng phạm vi, không áp thành thời hạn chung.
2. [IAIS — ICP and ComFrame Online Tool, ICP 19 Conduct of Business](https://www.iais.org/icp-online-tool/13530-icp-19-conduct-of-business/): đặc biệt mục 19.10.1–19.10.5 về quy trình, thời gian dự kiến và thông tin cho người yêu cầu. Đây là khuôn khổ giám sát quốc tế, không thay hợp đồng hoặc pháp luật Việt Nam.
3. [ISMIE — What is tail coverage and is it right for me?](https://www.ismie.com/Pages/Tail-Coverage-FAQ): minh họa yếu tố thời điểm báo cáo và kỳ báo cáo mở rộng ở bảo hiểm trách nhiệm nghề nghiệp Hoa Kỳ. Chỉ dùng để nhận diện câu hỏi cần đọc trong đúng hợp đồng, không suy ra điều kiện của sản phẩm giả định trong bài.
