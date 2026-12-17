# Viết yêu cầu rõ ràng, đơn nghĩa và có thể kiểm chứng

Một yêu cầu tốt giúp nghiệp vụ, phát triển và kiểm thử xác định cùng một hành vi trong cùng điều kiện. “Hệ thống xử lý phiếu nhanh, đúng và thuận tiện” có thể nêu mong muốn, nhưng chưa đủ để xây hoặc nghiệm thu. Người thực hiện vẫn phải tự đoán thế nào là đúng, ai nhận phiếu và trường hợp nào chưa được chuyển tiếp.

Trong module BUSINESS_ANALYSIS, đặc tả nối kết quả khảo sát với BPMN, quy tắc DMN, dữ liệu, đối soát SQL và bằng chứng nghiệm thu. Bài này tập trung vào cách viết phát biểu có chủ thể, điều kiện, hành vi và kết quả, đồng thời giữ nguồn và phần chưa biết. Viết rõ không thay việc xác nhận nội dung đúng.

Sau bài học, bạn có thể:

- Viết yêu cầu có phạm vi và kết quả quan sát được.
- Phát hiện từ mơ hồ, điều kiện bị thiếu và nhiều ý trộn trong một câu.
- Liên kết yêu cầu với nguồn, quy tắc, dữ liệu và ví dụ nghiệm thu.
- Phân biệt mô tả hành vi với tiêu chí chất lượng và lựa chọn thiết kế.
- Rà soát một bộ yêu cầu bằng trường hợp thông thường, không hợp lệ và đúng ngưỡng.

## 1. Ba phẩm chất cần kiểm tra bằng cách sử dụng

| Phẩm chất | Cách hiểu | Câu hỏi kiểm tra |
|---|---|---|
| Rõ ràng | Có thể hiểu chủ thể, đối tượng, điều kiện và kết quả | Ai hoặc phần nào thực hiện, trên dữ liệu nào, khi nào? |
| Đơn nghĩa | Người đọc phù hợp xác định cùng nghĩa trong phạm vi | Với một đầu vào cụ thể, có thể hợp lý cho hai kết quả khác nhau không? |
| Có thể kiểm chứng | Có cách quan sát, đo hoặc đối chiếu để biết đạt hay chưa | Cần bằng chứng gì, trong điều kiện nào, so với kết quả nào? |

Không chỉ hỏi “mọi người thấy rõ chưa?”. Có thể để người phát triển và người kiểm thử độc lập xác định kết quả cho cùng trường hợp, rồi so sánh. Nếu khác, kiểm tra thuật ngữ, điều kiện, nguồn hoặc mức chi tiết.

Một câu đúng ngữ pháp có thể vẫn thiếu điều kiện. Một tiêu chí nghiệm thu viết đẹp có thể vẫn dựa trên quy tắc sai. Chất lượng phải được rà soát cả nội dung lẫn cách diễn đạt.

## 2. Xác định điều cần đặc tả trước khi viết

Với mỗi nội dung, cần biết:

- Nhu cầu hoặc quy tắc nào làm căn cứ?
- Phần nào thuộc giải pháp và phạm vi đợt này?
- Ai dùng yêu cầu để thực hiện, kiểm thử hoặc vận hành?
- Điều gì đã được xác nhận, điều gì còn là giả định hoặc đề xuất?
- Quan hệ với luồng, quyết định, trạng thái, dữ liệu hoặc giao tiếp nào?

Nếu chưa có danh mục chứng từ, không thể chỉ viết một câu trơn tru để thay quyết định đó. Có thể ghi yêu cầu ở mức phù hợp cùng phần chưa đủ để thực hiện, hoặc ưu tiên khảo sát trước khi chốt đặc tả.

Đừng viết thêm thiết kế nội bộ khi chưa cần cho quyết định. Ngược lại, nếu định dạng hoặc công cụ đã là ràng buộc được giao rõ, phải giữ nó và đặc tả phần liên quan; “tập trung vào nhu cầu” không có nghĩa được tự bỏ ràng buộc.

## 3. Cấu trúc một phát biểu hành vi

Có thể dùng mẫu:

> **Khi** [sự kiện hoặc điều kiện], **[chủ thể/phạm vi giải pháp] phải** [hành vi] **đối với** [đối tượng], **để tạo** [kết quả hoặc trạng thái quan sát được].

Không bắt buộc mọi câu giống hệt mẫu. Các thành phần cần đủ rõ, tránh dùng nhiều mệnh đề khiến người đọc không biết đâu là điều kiện và đâu là hành vi.

| Thành phần | Ví dụ |
|---|---|
| Sự kiện | Khi tiếp nhận phiếu đề nghị chi |
| Điều kiện | Số tiền đã được xác định là số nguyên dương nhưng thiếu chứng từ |
| Chủ thể | Chức năng tiếp nhận và giao duyệt trong phạm vi đặc tả |
| Hành vi | Trả lại để bổ sung |
| Kết quả/ràng buộc | Chưa chọn cấp duyệt cho phiếu tại bước đó |

### Hành vi bị chặn cũng cần quan sát được

“Không chọn cấp duyệt” là một phần quan trọng, không chỉ là chi tiết ngầm. Khi nghiệm thu, cần kiểm tra kết quả lựa chọn/giao và dữ liệu liên quan, không chỉ thấy thông báo bổ sung rồi coi đã đạt.

Không cần buộc yêu cầu nói cách lưu hoặc kiến trúc nội bộ nếu chưa thuộc quyết định. Nhưng phải đủ để xác định bằng chứng cần có.

## 4. Viết từng yêu cầu ở mức kiểm tra riêng được

Một yêu cầu nên tập trung một khả năng hoặc nghĩa vụ có thể xác nhận riêng. Không tách máy móc mỗi động từ thành một mã; những hành vi tạo cùng một kết quả có thể cần ở cùng nhau. Khi có nhiều kết quả độc lập hoặc loại kiểm tra khác nhau, nên tách và liên kết.

Ví dụ “giải pháp kiểm tra số tiền, chọn cấp, gửi email, lập báo cáo và phản hồi trong một giây” chứa nhiều phần. Có thể tách kiểm tra điều kiện, xác định cấp, thông báo, báo cáo và phẩm chất phản hồi theo phạm vi đã được xác nhận.

### Dùng mã và nguồn

Một mục yêu cầu có thể gồm:

| Thuộc tính | Nội dung |
|---|---|
| Mã | Định danh ổn định để tham chiếu |
| Phát biểu | Điều kiện, hành vi và kết quả |
| Nguồn/lý do | Nhu cầu, quy tắc hoặc quyết định liên quan |
| Phạm vi và trạng thái | Bản nháp, đã xác nhận, còn điều kiện hoặc đã thay thế |
| Thuật ngữ/dữ liệu | Định nghĩa hoặc liên kết tới nguồn chính |
| Tiêu chí kiểm chứng | Ví dụ, phép đo hoặc cách đối soát phù hợp |
| Câu hỏi mở | Điều chưa biết, tác động và người cần xác nhận |

Không phải mỗi mục cần một trang. Có thể giữ thuộc tính chung ở cấp nhóm để tránh lặp, miễn người đọc biết phần nào áp dụng cho yêu cầu nào.

## 5. Loại các cách diễn đạt dễ gây hiểu khác

| Cách viết | Vấn đề | Hướng sửa |
|---|---|---|
| “Phiếu hợp lệ” không định nghĩa | Mỗi người có thể hiểu điều kiện khác | Nêu hoặc liên kết định nghĩa số tiền và chứng từ |
| “Còn lại gửi giám đốc” | Có thể bao gồm dữ liệu sai/thiếu hồ sơ | Giới hạn ở phiếu hợp lệ, đủ chứng từ và từ ngưỡng |
| “Trên 20 triệu” khi nguồn là “từ 20 triệu” | Làm đổi kết quả đúng ngưỡng | Giữ điều kiện bao gồm bằng theo nguồn |
| “Hệ thống phải nhanh” | Chưa có nhiệm vụ, điều kiện, mốc và mức đo | Làm rõ thuộc tính, cách đo và mức chấp nhận |
| “Có thể tự động xử lý” | Không rõ là khả năng bắt buộc, tùy chọn hay khả năng dự kiến | Nêu hành vi và trạng thái yêu cầu rõ |
| “Hiển thị thông tin cần thiết” | Không biết thông tin nào và cho ai | Xác định người dùng, mục đích và nội dung |
| “Và/hoặc” | Có thể tạo nhiều cách hiểu tổ hợp điều kiện | Tách điều kiện, dùng bảng quyết định nếu phù hợp |
| “Theo quy định hiện hành” không liên kết | Không biết nguồn hoặc phiên bản nào | Ghi nguồn, phạm vi, hiệu lực và cách quản lý thay đổi |

Không cấm một từ chỉ vì nó xuất hiện trong danh sách. Nếu một thuật ngữ được định nghĩa rõ và dùng nhất quán, có thể tham chiếu để câu ngắn. Tránh lặp cả định nghĩa dài ở mọi yêu cầu.

## 6. Bộ đặc tả mẫu cho phiếu đề nghị chi

### 6.1. Dữ kiện nghiệp vụ bắt buộc

- **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
- Số tiền hợp lệ nhưng **thiếu chứng từ** thì trả lại để bổ sung **trước khi chọn cấp duyệt**.
- Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
- Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
- Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là dữ kiện giả lập. Bài chưa cung cấp danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ vai trò, ủy quyền hoặc mức mục tiêu thời gian. Những phần cần cho triển khai chi tiết phải được làm rõ, không tự thêm vào như đã chấp nhận.

### 6.2. Định nghĩa chung dùng trong bộ mẫu

- Số tiền được xét theo đơn vị **đồng** và phải là **số nguyên lớn hơn 0**.
- “Đủ chứng từ” là kết quả kiểm tra theo danh mục và trách nhiệm cần được xác nhận. Trong các ca mẫu, trạng thái đủ/thiếu được cho sẵn.
- “Cấp duyệt” là vai trò nghiệp vụ trưởng bộ phận hoặc giám đốc, chưa đồng nghĩa đã xác định được người cụ thể.
- “Chưa chọn cấp” nghĩa là tại nhánh này không được tạo kết quả phân cấp từ số tiền; không được mặc định giám đốc chỉ vì một nhánh chưa đạt điều kiện.

Các định nghĩa giúp kiểm tra logic mẫu. Chúng chưa thay đặc tả giao diện hoặc dữ liệu vật lý cho hệ thống thật.

### 6.3. Các yêu cầu hành vi

| Mã | Phát biểu | Căn cứ/điểm cần kiểm chứng |
|---|---|---|
| FR-01 | Khi tiếp nhận phiếu, giải pháp phải kiểm tra số tiền là số nguyên dương trước khi sử dụng dữ kiện chứng từ để quyết định luồng tiếp và trước khi chọn cấp duyệt | Thứ tự và điều kiện đầu tiên |
| FR-02 | Nếu số tiền không đạt điều kiện ở FR-01, giải pháp phải phản hồi dữ liệu không hợp lệ và không chọn hoặc giao cấp duyệt từ giá trị đó | Chặn đầu vào; nội dung phản hồi chi tiết còn cần xác nhận |
| FR-03 | Nếu số tiền hợp lệ nhưng thiếu chứng từ, giải pháp phải trả lại phiếu để bổ sung và chưa chọn cấp duyệt | Điều kiện tiên quyết trước phân cấp |
| FR-04 | Nếu số tiền hợp lệ, đủ chứng từ và dưới 20.000.000 đồng, giải pháp phải xác định cấp duyệt là trưởng bộ phận | Phạm vi dưới ngưỡng |
| FR-05 | Nếu số tiền hợp lệ, đủ chứng từ và từ 20.000.000 đồng trở lên, giải pháp phải xác định cấp duyệt là giám đốc | Bao gồm đúng ngưỡng |

“Phản hồi dữ liệu không hợp lệ” là hành vi đề xuất cụ thể để người dùng biết cần sửa; nếu dùng cho triển khai, cần xác nhận đối tượng nhận, kênh và nội dung. Không coi bảng này đã đặc tả mọi chi tiết chỉ vì phần logic cốt lõi đã rõ.

Việc **giao người cụ thể**, xử lý không có/nhiều người giữ vai trò và các bước quyết định duyệt cần yêu cầu riêng theo phạm vi. Không tự gán mọi nội dung vào FR-04/FR-05.

### 6.4. Các ví dụ kiểm chứng trọng yếu

| Ca | Điều kiện | Kết quả mong muốn | Liên hệ |
|---|---|---|---|
| AC-01 | Số tiền thiếu, dù có chứng từ | Báo không hợp lệ; chưa chuyển duyệt | FR-01/02 |
| AC-02 | 0 hoặc số âm | Không phải số nguyên dương; chưa chuyển duyệt | FR-01/02 |
| AC-03 | 20.000.000,5 đồng, đủ chứng từ | Không phải số nguyên; không làm tròn ngầm để chọn cấp | FR-01/02 |
| AC-04 | 19.999.999 đồng, đủ chứng từ | Cấp trưởng bộ phận | FR-04 |
| AC-05 | 20.000.000 đồng, đủ chứng từ | Cấp giám đốc | FR-05 |
| AC-06 | 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung; chưa chọn cấp | FR-03 |
| AC-07 | 10.000.000 đồng, thiếu chứng từ | Trả lại bổ sung; chưa chọn cấp | FR-03 |

Dấu phẩy ở AC-03 là dấu thập phân. AC-06 và AC-07 kiểm tra thiếu chứng từ ở cả hai phía ngưỡng, giúp phát hiện cách làm sai là chọn cấp trước rồi mới trả lại.

Ví dụ không thay quy tắc tổng quát. Cũng cần kiểm tra điều kiện và nguồn dữ liệu ở ranh giới thực tế, đặc biệt nếu có nhiều kênh đầu vào.

## 7. Viết yêu cầu đo lường có thể đối soát

Một câu “lập báo cáo chờ và sai cấp” cần được cụ thể hóa bằng định nghĩa, tập đo và nguồn. Dùng định nghĩa làm việc cho bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; cần nhận diện giao đầu, giao lại và bản ghi trùng.

Một yêu cầu về dữ liệu có thể nêu:

> Giải pháp phải cung cấp dữ liệu đủ để liên hệ mã phiếu, điều kiện xác định cấp chuẩn, cấp giao đầu tiên, thời điểm giao và thời điểm bắt đầu xử lý lượt đó, theo các định nghĩa được xác nhận.

Trước khi dùng để triển khai, cần xác định nguồn từng trường/sự kiện, kiểu, khóa, thời điểm, dữ liệu thiếu và bên sở hữu. “Đủ dữ liệu” ở đây là bản tóm tắt, không thay phần đặc tả chi tiết tương ứng.

SQL có thể dùng đối soát trên mẫu. Tuy nhiên, truy vấn đúng cú pháp không thay việc xác nhận một dòng là phiếu hay lượt giao. Khi thiếu mốc bắt đầu, không điền 0 hoặc chọn thời điểm cập nhật cuối để gọi là chờ.

Mức mục tiêu như “dưới hai phút” hoặc “sai cấp dưới một tỷ lệ nhất định” phải có căn cứ và người xác nhận. Bài không cung cấp mức đó.

## 8. Phân biệt hành vi, phẩm chất và thiết kế

| Phát biểu | Cách xử lý |
|---|---|
| Khi đủ điều kiện, xác định cấp theo ngưỡng | Hành vi chức năng, cần đầu vào và kết quả |
| Phản hồi kiểm tra đầu vào trong một mức thời gian | Phẩm chất cần định nghĩa tác vụ, điều kiện tải, mốc đo và mức chấp nhận |
| Dùng màu đỏ cho mọi lỗi | Đề xuất tương tác hoặc ràng buộc nếu đã quyết định; cần xem mục đích và khả năng người dùng hiểu |
| Dùng bảng dữ liệu X hoặc nền tảng Y | Chi tiết triển khai/ràng buộc cần nguồn quyết định và phạm vi |
| Người đề nghị biết việc cần bổ sung | Nhu cầu/kết quả sử dụng; cần khả năng và cách kiểm tra phù hợp |

Không loại bỏ chi tiết thiết kế đã được giao rõ. Nhưng nếu mới là ý tưởng, giữ trạng thái và đánh giá theo nhu cầu. Một yêu cầu nêu “thông báo dễ hiểu” chưa được giải quyết bằng việc tự chọn màu hoặc một câu chữ bất kỳ.

Với yêu cầu phi chức năng, dùng cấu trúc đo rõ. Chẳng hạn, định nghĩa nhiệm vụ, nhóm người dùng/thiết bị, dữ liệu, điều kiện thử, đại lượng và mức chấp nhận. Nếu các tham số chưa biết, ghi câu hỏi và mốc cần xác nhận thay vì bịa số.

## 9. Thực hành: sửa một bộ yêu cầu mơ hồ

### Đề bài

Dùng các dữ kiện ở phần 6. Nhóm có bản nháp:

| Mã | Yêu cầu thô |
|---|---|
| R1 | Hệ thống duyệt nhanh và tự động gửi phiếu hợp lệ cho đúng người |
| R2 | Dưới 20 triệu gửi trưởng bộ phận; các trường hợp còn lại gửi giám đốc |
| R3 | Có thể chọn cấp trước, nếu thiếu giấy tờ thì trả sau |
| R4 | Mọi số tiền được làm tròn để không gây gián đoạn |
| R5 | Báo cáo phải chính xác, dễ dùng, hiện đủ thông tin cần thiết |
| R6 | Người duyệt nhận thông báo và chọn phê duyệt, từ chối, gửi trả, đồng thời hệ thống lập báo cáo và phản hồi trong một giây |

Bài chưa có danh mục chứng từ, nguồn người giữ chức danh, quyết định về các thao tác của người duyệt hoặc mục tiêu một giây. Những phần đó chưa được xác nhận thuộc phạm vi đặc tả hiện tại.

Hãy thực hiện:

1. Nêu vấn đề của R1–R6 và hậu quả có thể có.
2. Viết lại phần hành vi cốt lõi thành các yêu cầu liên kết, giữ đúng thứ tự và ngưỡng.
3. Chỉ ra nội dung cần tách, cần xác nhận hoặc chưa thuộc cam kết.
4. Viết ít nhất sáu ví dụ kiểm chứng, gồm đầu vào sai, thiếu chứng từ và đúng ngưỡng.
5. Đề xuất thuộc tính quản lý và quan hệ truy vết tối thiểu.
6. Nêu cách rà soát để biết nghiệp vụ, phát triển và kiểm thử hiểu cùng nghĩa.

### Tự đối chiếu: phát hiện

R1 gộp mục tiêu tốc độ, hành vi giao và điều kiện “hợp lệ/đúng người” chưa định nghĩa. R2 thiếu điều kiện số nguyên dương, đủ chứng từ và có nhánh “còn lại” quá rộng. R3 trái thứ tự chứng từ trước chọn cấp. R4 biến đầu vào có phần thập phân thành hợp lệ bằng cách làm tròn không được cho phép.

R5 thiếu định nghĩa chính xác, người đọc, thông tin và cách kiểm tra; cần làm rõ chỉ số và nhu cầu sử dụng. R6 trộn nhiều hành vi độc lập với phẩm chất thời gian, đồng thời đưa các thao tác/mục tiêu chưa có căn cứ vào như đã chốt.

Không chỉ sửa ngữ pháp. Một số câu cần thay nội dung sai, một số cần tách, một số cần câu hỏi và quyết định trước khi hoàn thiện.

### Tự đối chiếu: hướng viết và kiểm chứng

Có thể dùng bộ FR-01–FR-05 ở phần 6 làm phần cốt lõi, cùng nguồn quy tắc và các câu hỏi còn mở. Tách phản hồi dữ liệu, xác định cấp, giao người cụ thể, báo cáo và phẩm chất thời gian theo phạm vi được xác nhận.

Bộ ví dụ có thể gồm thiếu giá trị, số 0, số âm, số có phần thập phân, 19.999.999 đồng đủ chứng từ, đúng 20.000.000 đồng đủ chứng từ và hai ca thiếu chứng từ ở dưới/trên ngưỡng. Mỗi ca phải nêu kết quả được phép cùng hành vi chưa được phép, nhất là chưa chọn/giao cấp ở nhánh không đủ điều kiện.

Các nội dung chưa được cho như danh mục, cách sửa/gửi lại, nguồn người giữ vai trò, thao tác quyết định duyệt và mục tiêu thời gian cần được làm rõ. Không tự thêm ngoại lệ ủy quyền hoặc chọn một giá trị mặc định để tránh ô trống.

### Tự đối chiếu: quản lý và rà soát

Thuộc tính tối thiểu có thể là mã, phát biểu, nguồn/lý do, phạm vi, trạng thái, liên hệ quy tắc/mô hình/dữ liệu và tiêu chí kiểm chứng. Câu hỏi mở có vai trò xử lý và tác động lên khả năng sử dụng yêu cầu.

Một vòng rà soát có thể:

1. Kiểm tra nguồn quy tắc và phần đã xác nhận.
2. Yêu cầu phát triển và kiểm thử xác định kết quả các ca trước khi trao đổi chung.
3. So các kết quả, tìm điều kiện hoặc thuật ngữ gây khác.
4. Đối chiếu với luồng, bảng quyết định và dữ liệu để tìm mâu thuẫn.
5. Nhờ đúng vai trò xác nhận nội dung nghiệp vụ; ghi quyết định, phần sửa và phần còn điều kiện.

Đã gửi tài liệu hoặc mọi người nói đã xem chưa đồng nghĩa yêu cầu đã được chấp nhận. Phải biết ai xác nhận nội dung nào, ở mức sẵn sàng nào.

## 10. Kiểm tra trước khi bàn giao đặc tả

- Mỗi yêu cầu có chủ thể, đối tượng, điều kiện và kết quả phù hợp không?
- Thuật ngữ quan trọng có định nghĩa hoặc nguồn chung không?
- Có câu nào gộp nhiều kết quả độc lập hoặc dùng nhánh “còn lại” không có giới hạn không?
- Điều kiện tiên quyết và trường hợp đúng ngưỡng đã được giữ đúng chưa?
- Mỗi yêu cầu có bằng chứng kiểm tra phù hợp, gồm hành vi bị chặn không?
- Phẩm chất có điều kiện đo và mức chấp nhận đã xác nhận không?
- Thiết kế gợi ý, ràng buộc và giả định có trạng thái rõ không?
- Luồng, quy tắc, dữ liệu và ví dụ có nhất quán không?
- Phần chưa biết có tác động và người xử lý thay vì bị che bằng từ mơ hồ không?

Yêu cầu rõ và kiểm chứng được giúp nhóm phát hiện hiểu sai sớm, trước khi nó thành hành vi triển khai. Điều cốt lõi là giữ đúng nhu cầu, quy tắc và mức hiểu biết, rồi diễn đạt đủ cụ thể cho người thực hiện và người xác nhận cùng dùng được.