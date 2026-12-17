# Xác định trách nhiệm khi hết thời gian chờ, thử lại hoặc chỉ thành công một phần

Một hệ thống hết thời gian chờ không có nghĩa hệ thống bên kia chưa thực hiện công việc. Một quy trình có bước đã thành công cũng không có nghĩa mọi dữ liệu và tác động sau đó đều hoàn tất. Nếu mỗi bên tự quyết định gửi lại hoặc tự coi phần còn thiếu là thất bại toàn bộ, cùng một ý định có thể tạo hai lần hoàn tiền, hai thông báo hoặc hai lần cập nhật nghiệp vụ.

BA cần giúp các bên thống nhất **kết quả nào đã biết, kết quả nào chưa biết, phần nào được phép thử lại và ai chịu trách nhiệm đến khi có bằng chứng cuối**. Đây là một phần của đặc tả và kiểm chứng tích hợp, không phải một chi tiết kỹ thuật có thể để trống rồi xử lý bằng lời nhắc “tự thử lại nếu lỗi”.

Bài học thuộc BUSINESS_ANALYSIS, kết nối yêu cầu, hợp đồng giao tiếp, phân định trách nhiệm hệ thống và nghiệm thu. Mọi mã, thời điểm, chính sách thử lại, trạng thái và kết quả bổ sung dưới đây đều là **giả lập phục vụ học tập**. Chúng không mô tả năng lực hay cam kết của một nhà cung cấp thật và không ghi nhận một lần triển khai hoặc giao dịch đã diễn ra ngoài thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt lỗi đã xác nhận với kết quả chưa biết sau khi hết thời gian chờ.
- Tách trạng thái của từng bước khỏi trạng thái chung của một quy trình nhiều hệ thống.
- Xác định người sở hữu việc thử lại, nhận dạng ổn định, giới hạn và cơ chế chuyển xử lý ngoại lệ.
- Nhận biết phần đã có tác động cần giữ và phần còn thiếu cần phục hồi.
- Ghi trách nhiệm tra cứu, đối soát, cập nhật dữ liệu, kiểm chứng và xác nhận đóng.
- Xây ca kiểm chứng cho timeout, bản gửi trùng, xử lý đồng thời và thành công một phần.

## 2. Tách các lớp trước khi giao trách nhiệm

Một hoạt động tích hợp thường có nhiều lớp kết quả:

| Lớp | Điều có thể xảy ra | Câu hỏi cần được trả lời |
|---|---|---|
| Truyền yêu cầu | Bên gọi đã gửi nhưng không nhận được phản hồi | Yêu cầu đã đến đâu? Có bằng chứng bên nhận chưa/đã nhận không? |
| Tiếp nhận | Bên nhận đã lưu nhưng chưa xử lý nghiệp vụ | Ai theo dõi phần sau tiếp nhận? Có trạng thái hoặc thông báo kết quả không? |
| Xử lý nghiệp vụ | Bên nhận đã hoàn tất tác động hoặc từ chối theo điều kiện | Thành công/thất bại có phải kết quả cuối theo hợp đồng không? |
| Ghi nhận nội bộ | Tác động bên ngoài có nhưng sổ/trạng thái bên gọi chưa cập nhật | Phải phục hồi bản ghi nào mà không tạo lại tác động bên ngoài? |
| Hậu xử lý | Thông báo, báo cáo hoặc màn hình chưa cập nhật | Phần còn thiếu có làm thay đổi kết quả tài chính không, ai xử lý? |
| Toàn quy trình | Có nhiều bước thành công, chờ hoặc lỗi khác nhau | Trạng thái chung có phản ánh đúng từng phần và quyền hành động tiếp không? |

Một chữ FAILED cho toàn bộ các lớp dễ làm mất nghĩa. Người vận hành có thể bấm “thử lại” và gọi lại phần đã thành công, trong khi thực tế chỉ cần cập nhật một bản ghi hoặc gửi lại thông báo.

Không cần dùng cùng tên trạng thái trong mọi tổ chức. Cần thống nhất định nghĩa, nguồn xác nhận và hành động được phép ở từng trạng thái.

## 3. Hết thời gian chờ là một quan sát, không phải kết quả nghiệp vụ

Giả sử bên gọi chờ năm giây rồi dừng chờ. Quan sát đáng tin cậy là **bên gọi chưa nhận đủ phản hồi trong thời hạn đó**. Có thể tồn tại nhiều thực tế khác nhau:

- Yêu cầu chưa đến bên nhận.
- Yêu cầu đến nhưng chưa được lưu hoặc xử lý.
- Yêu cầu đã được lưu và đang xử lý.
- Tác động đã thành công nhưng phản hồi chậm hoặc bị mất.
- Bên nhận đã từ chối, nhưng bên gọi chưa nhận được kết quả từ chối.

Không thể chọn một trường hợp chỉ vì nó thuận cho việc thử lại. Cần tra cứu, đối soát hoặc dựa vào cơ chế nhận dạng/gửi lại đã được hợp đồng bảo đảm trong phạm vi xác định.

### 3.1. Thời hạn ở các lớp có thể khác nhau

Thời hạn chờ giao diện, thời hạn lời gọi qua mạng, thời hạn xử lý bên nhận và thời gian người vận hành phải xử lý ngoại lệ là những mốc khác nhau. Nếu giao diện dừng chờ sớm hơn bước xử lý, thông điệp nên phản ánh kết quả còn chờ hoặc chưa xác định theo thiết kế đã chốt, thay vì khẳng định công việc chưa xảy ra.

Con số năm giây ở ví dụ chỉ để minh họa dòng thời gian; không phải khuyến nghị thời gian chờ cho mọi API. Ngưỡng, tải, giới hạn và hậu quả cần được xác nhận trong bối cảnh thực tế.

### 3.2. Một số lỗi có thể có kết quả rõ, nhưng phải có căn cứ

Một phản hồi từ chối nghiệp vụ cuối cùng theo hợp đồng có thể cho biết yêu cầu không được thực hiện. Một lỗi xác thực có thể có nghĩa không có quyền thực hiện. Một lỗi truyền tin hoặc trạng thái tạm thời lại có thể không khẳng định tác động đã xảy ra đến đâu.

Cần đọc đúng cam kết của từng kết quả. Không tự gán mọi lỗi máy chủ là “chưa thực hiện”, mọi phản hồi thành công là “đã hoàn tất”, hoặc mọi lỗi người dùng là “không bao giờ có tác động” nếu hợp đồng không nói rõ phạm vi đó.

## 4. Dùng trạng thái nhiều chiều để giữ sự thật

Trong ca hoàn tiền của bài, dùng hai nhóm trạng thái **giả lập**:

| Chiều trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Kết quả hoàn tại đối tác | NOT_SENT, UNKNOWN, SUCCEEDED, REJECTED_FINAL | Công việc tài chính bên ngoài đã biết đến đâu theo nguồn có thẩm quyền |
| Ghi nhận/phục hồi nội bộ | NOT_RECORDED, RECORDING_PENDING, RECORDED, POST_PROCESSING_PENDING | Phần sổ nội bộ và hậu xử lý còn phải làm gì |

UNKNOWN không phải một lời từ chối cuối. SUCCEEDED kèm RECORDING_PENDING là thành công một phần của toàn quy trình: tiền đã được xác nhận hoàn theo phạm vi hợp đồng giả lập, nhưng dữ liệu nội bộ còn cần phục hồi.

POST_PROCESSING_PENDING có thể biểu diễn thông báo hoặc hiển thị chưa cập nhật, tùy phạm vi đã chốt. Nó không tự làm tác động tài chính chuyển ngược thành chưa xảy ra.

Các tên chỉ là mô hình học tập, không yêu cầu mọi hệ thống phải có đúng các trường đó. Nếu chỉ có một trạng thái tổng, cần bảo đảm vẫn truy lại được trạng thái từng bước và hành động tiếp. Trạng thái tổng không được làm người xử lý nhầm rằng mọi bước đều có thể thực hiện lại.

### Điều kiện cho hành động tiếp

Mỗi trạng thái cần liên kết với:

- Nguồn xác nhận và thời điểm quan sát.
- Ai được quyền tra cứu, xử lý lại hoặc sửa dữ liệu.
- Bước nào được phép tiếp tục, bước nào bị chặn.
- Khóa phải được giữ để không tạo ý định mới ngoài mong muốn.
- Điều kiện chuyển trạng thái và bằng chứng dùng để xác nhận.

Nếu đang UNKNOWN mà hệ thống hiển thị “chưa hoàn, hãy gửi lại bằng mã mới”, nó đã biến một trạng thái chưa biết thành một hướng dẫn có thể tạo thêm tác động. Đây là vấn đề yêu cầu/hợp đồng cần làm rõ, không chỉ là câu chữ giao diện.

## 5. Xác định một đầu mối sở hữu quy trình thử lại

Nhiều lớp có thể có khả năng thử lại: trình duyệt, tác vụ nền, bộ kết nối, thành phần truyền tin, bên cung cấp và người vận hành. Nếu không phối hợp, một lỗi có thể kích hoạt nhiều chuỗi gửi lại đồng thời.

Trong mô hình giả lập của bài, quy định:

| Vai trò/hệ thống | Trách nhiệm được giả định | Không được tự suy ra |
|---|---|---|
| Ứng dụng quản lý hoàn | Sở hữu ý định hoàn, trạng thái tổng, quyết định lịch gửi/tra cứu và điều phối phục hồi | Người dùng bấm lại tạo một ý định mới cho cùng công việc |
| Bộ kết nối thanh toán | Gửi/nhận và ghi dấu vết theo lệnh điều phối; giữ mã ý định, trả kết quả/độ chắc chắn | Tự có một lịch thử lại nghiệp vụ độc lập không được phối hợp |
| Đối tác thanh toán | Xác nhận nghĩa kết quả, nhận dạng gửi lại và kết quả tài chính trong phạm vi hợp đồng | Mọi đối tác đều có cùng năng lực hoặc thời hạn bảo vệ |
| Dịch vụ sổ nội bộ | Ghi một kết quả đã được xác nhận theo khóa; báo kết quả ghi nhận | Ghi chưa thành công nghĩa là đối tác chưa hoàn tiền |
| Hậu xử lý/thông báo | Thử lại phần tác động thuộc trách nhiệm khi cần | Gọi hoàn tiền lại chỉ để gửi được thông báo |
| Vận hành/chủ quy trình | Xử lý ngoại lệ vượt tự động, quyết định trong quyền được giao | Tự suy ra kết quả tài chính từ một timeout |
| BA/kiểm thử | Làm rõ trách nhiệm, trạng thái, tiêu chí và cung cấp bằng chứng | Tự sửa sổ, tạo hoàn hoặc miễn trừ quy tắc khi chưa có quyền |

Đây là phân vai học tập, không mô tả hệ thống thật. Trong dự án cần ghi đầu mối nhận nhiệm vụ, cơ chế phối hợp và người có quyền quyết định. Một dòng “hai bên cùng xử lý” chưa đủ để biết ai hành động trước và ai theo dõi đến cuối.

### 5.1. Một chủ điều phối không có nghĩa chỉ một thành phần được truyền lại

Một tầng kỹ thuật có thể truyền lại trong phạm vi đã thống nhất, nhưng phải biết nó giữ khóa gì, tác động nào được bảo vệ và phối hợp ra sao với lịch ở tầng khác. Người sở hữu quy trình cần nhìn thấy tổng hành vi, gồm khả năng người dùng hoặc vận hành bấm lại.

Không mặc định tất cả cơ chế thử lại đều nên tắt hoặc đều nên bật. Quyết định dựa vào nghĩa giao tiếp, rủi ro, khả năng nhận trùng và kế hoạch kiểm chứng. Những cơ chế đang có cần được mô tả đủ để tránh hai bên cùng tạo thêm công việc cho một ý định.

## 6. Nhận dạng ổn định là điều kiện cho thử lại an toàn

Một ý định nghiệp vụ có thể có nhiều lần gửi. Mã ý định phải được phân biệt với mã từng lần gọi và mã kết quả cuối.

Trong ca hoàn:

    Ý định RF-02
      → lần gửi A-02
      → lần gửi lại A-03
      → một kết quả hoàn cuối PAY-02 trong giả định bài

A-02 và A-03 khác nhau để điều tra truyền tin. RF-02 giữ nguyên để các bên nhận biết cùng công việc. PAY-02 là bằng chứng tác động cuối theo hợp đồng, không phải mã do bên gọi tự đoán.

“Cùng ý định” phải được định nghĩa bằng khóa và nội dung, không chỉ số tiền hoặc thời gian gần nhau. Cùng mã khác số tiền/người nhận là xung đột cần phát hiện, không được lặng lẽ ghi đè hoặc đổi mã để vượt kiểm soát.

### 6.1. Những điều phải xác nhận trước khi dựa vào nhận dạng

- Ai tạo mã, duy nhất trong phạm vi nào và có giữ qua mọi đường gửi lại không?
- Bên nhận bảo vệ kết quả nào khi nhận cùng mã/cùng nội dung?
- Hai bản đến đồng thời, phản hồi mất hoặc ứng dụng khởi động lại được xử lý thế nào?
- Cùng mã khác nội dung trả kết quả và đi đến đầu mối nào?
- Nhận dạng và lịch sử được giữ bao lâu so với cửa sổ có thể gửi lại/đối soát?
- Khi hết phạm vi bảo vệ, bên gọi phải làm gì trước một lần gửi tiếp?

Một khóa duy nhất cục bộ hoặc khóa nút giao diện chưa tự chứng minh tác động bên ngoài xảy ra đúng một lần. Cần giải thích cơ chế toàn luồng và năng lực đối tác; BA làm rõ kết quả phải bảo vệ, kỹ thuật và bên sở hữu giao tiếp xác nhận cách đáp ứng.

## 7. Một chính sách thử lại cần những thành phần nào?

Câu “thất bại thì thử lại ba lần” chưa đủ. Nó không nói lỗi nào, từ bước nào, giữ khóa gì và sau lần cuối ai chịu trách nhiệm. Chính sách cần gắn với kết quả nghiệp vụ và hợp đồng.

| Thành phần | Nội dung cần xác nhận |
|---|---|
| Đối tượng thử lại | Truyền lại cùng thông điệp, xử lý lại sự kiện, ghi sổ nội bộ hay tạo ý định mới? |
| Điều kiện được thử | Kết quả nào có thể thử, kết quả nào cần sửa dữ liệu/đối soát/quyết định trước? |
| Bước tiếp tục | Bắt đầu từ điểm chưa hoàn tất nào, bảo toàn phần đã thành công ra sao? |
| Nhận dạng/nội dung | Mã ổn định, mã từng lần gọi, cùng mã khác nội dung và phạm vi bảo vệ |
| Chủ điều phối | Ai ra lệnh và ai tránh nhiều lịch cùng kích hoạt? |
| Nhịp/giới hạn | Thời gian, số lần, cửa sổ tổng và giới hạn gọi theo bối cảnh đã chốt |
| Kết quả chưa biết | Tra cứu/đối soát ở đâu; khi chưa rõ thì trạng thái và hành động nào? |
| Kết thúc tự động | Khi nào dừng gửi tự động và chuyển người/nhóm nào? |
| Bằng chứng | Dấu vết từng lần, trạng thái từng bước, kết quả cuối và người xác nhận |
| Giới hạn/phụ thuộc | Năng lực đối tác, thời hạn lưu nhận dạng, đồng thời và phục hồi |

Bài không đặt số lần hay nhịp thử lại dùng chung. Các tham số cần căn cứ từ hậu quả, tải, giới hạn đối tác và khả năng phục hồi. Thử quá dày có thể tạo tải và làm điều tra khó hơn; dừng quá sớm mà không chuyển trách nhiệm có thể bỏ quên công việc.

### 7.1. Bảng quyết định hành động theo mức chắc chắn

| Dữ kiện hiện có | Cách hành động cần được xác nhận | Điều cần tránh |
|---|---|---|
| Nguồn có thẩm quyền xác nhận thành công | Giữ kết quả thành công, phục hồi phần nội bộ/hậu xử lý còn thiếu | Gọi lại tác động bên ngoài chỉ vì sổ nội bộ chưa cập nhật |
| Nguồn xác nhận từ chối cuối, không có tác động theo hợp đồng | Kết thúc hoặc sửa yêu cầu theo nghiệp vụ, đúng quyền | Gửi lại vô hạn cùng dữ liệu chắc chắn không hợp lệ |
| Chưa biết kết quả | Tra cứu/đối soát; nếu gửi lại thì theo đúng cam kết nhận dạng và phạm vi bảo vệ | Đổi mã để coi lần cũ chưa xảy ra |
| Đã tiếp nhận, xử lý còn chờ | Theo dõi kết quả theo hợp đồng, không tạo tác vụ mới tùy ý | Coi phản hồi tiếp nhận là thành công tài chính hoặc thất bại vì chưa xong ngay |
| Đã nhận sự kiện, lỗi tại xử lý nội bộ | Xử lý lại từ phần lỗi, giữ nhận dạng và chống tác động lặp theo thiết kế | Yêu cầu bên gửi tạo sự kiện nghiệp vụ mới để bỏ qua lỗi nội bộ |
| Cùng khóa khác nội dung | Giữ xung đột, đưa đúng đầu mối xác nhận | Ghi đè hoặc tự đổi khóa để đi tiếp |

Một kết quả tra cứu “chưa tìm thấy” cũng cần hiểu độ trễ, phạm vi và cam kết của nguồn. Nó không mặc định là từ chối cuối. Chính sách phải nói rõ khi nào dữ kiện đủ để gửi tiếp và gửi tiếp có giữ cùng ý định hay không.

## 8. Tình huống chính: hai lần hoàn tiền, bản gửi trùng và cập nhật nội bộ lỗi

### 8.1. Dữ kiện và các giả định bổ sung

Dữ kiện được cung cấp: đơn hàng **900.000 đồng**, có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Để phân tích trách nhiệm, bổ sung các **giả định học tập**:

- RF-01 là ý định hoàn hợp lệ 300.000 đồng; RF-02 là ý định hoàn hợp lệ 200.000 đồng. Bản gửi trùng giữ cùng RF-02 và cùng nội dung, không phải một lần hoàn thứ ba.
- Không có phí, đổi tiền, lần hoàn hoặc điều chỉnh khác.
- Đối tác giả lập nhận dạng cùng refundIntentId trong phạm vi đơn hàng, bảo vệ một kết quả tài chính cho cùng mã/cùng nội dung trong cửa sổ của bài; hai bản RF-02 cùng quy về PAY-02. Đây là năng lực **được giả định**, không phải mọi đối tác đều có.
- Tra cứu/đối soát giả lập xác nhận PAY-01 và PAY-02 là hai khoản hoàn thành công cuối cùng; không chỉ là trạng thái tiếp nhận.
- Ghi sổ nội bộ có thể thực hiện lại theo khóa kết quả mà không tạo dòng trùng; cơ chế cụ thể và mức tin cậy cần được nhóm thiết kế chứng minh trong hệ thống thật.
- Mọi mốc dưới đây cùng ngày, cùng múi giờ UTC+7; các khoảng giây chỉ minh họa dòng thời gian.

### 8.2. Dòng thời gian học tập

| Thời điểm | Thành phần/hành động | Dữ kiện đã biết ở bước đó |
|---|---|---|
| 09:00 | Gửi RF-01, 300.000 đồng | Đối tác xác nhận hoàn thành PAY-01; sổ nội bộ ghi nhận đúng |
| 09:10:00 | Gửi RF-02 qua lần gọi A-02, 200.000 đồng | Đang chờ phản hồi |
| 09:10:03 | Đối tác hoàn tất RF-02, kết quả PAY-02 | Đây là dữ kiện nhìn được về sau qua đối soát; bên gọi chưa nhận phản hồi lúc này |
| 09:10:05 | Bên gọi hết hạn chờ | Bên gọi chỉ biết chưa nhận đủ phản hồi, chưa biết kết quả cuối |
| 09:10:20 | Điều phối giả lập gửi lại cùng RF-02/cùng nội dung qua A-03 theo cam kết đã cho | Đối tác liên kết lại PAY-02, không tạo hoàn mới; trả kết quả thành công hiện hữu |
| 09:10:22 | Ứng dụng nhận bằng chứng PAY-02 thành công | Kết quả bên ngoài đã biết là SUCCEEDED theo giả định |
| 09:10:23 | Ghi sổ nội bộ cho RF-02 lỗi trước khi hoàn tất | Trạng thái tài chính SUCCEEDED, ghi nhận nội bộ RECORDING_PENDING |
| 09:12 | Tra cứu/đối soát xác nhận hai kết quả PAY-01/PAY-02 | Có cơ sở phục hồi phần ghi sổ RF-02, không gọi hoàn lần nữa |
| 09:15 | Ghi sổ RF-02 được phục hồi và đối soát đúng | Sổ đã có đủ hai khoản, thông báo chưa gửi được |
| 09:20 | Thông báo hoàn tiền được gửi thành công theo phạm vi giả lập | Hậu xử lý còn thiếu đã hoàn tất |

Việc A-03 được phép trong bài dựa vào giả định về năng lực nhận dạng của đối tác và điều phối đã thống nhất. Với hệ thống thật, nếu chưa có cam kết đó, không tự dùng dòng thời gian này để cho phép gửi lại tác động tài chính. Trước hết phải làm rõ hợp đồng/tra cứu và trách nhiệm.

### 8.3. Đọc đúng sự thật ở từng mốc

**09:10:05:** bên gọi ở UNKNOWN. Không được dùng dữ kiện đối soát về sau để nói bên gọi lúc đó đã biết thành công, cũng không được nói timeout chứng minh chưa hoàn.

**09:10:22:** đã có bằng chứng PAY-02 thành công theo nguồn có thẩm quyền giả lập. RF-02 không còn là kết quả tài chính chưa biết trong phạm vi đó.

**09:10:23 đến trước 09:15:** quy trình thành công một phần: bên ngoài đã hoàn, sổ nội bộ chưa ghi đủ. Chủ ghi sổ/phục hồi phải xử lý phần thiếu. Gọi hoàn lại không phải cách sửa một lỗi ghi nhận nội bộ.

**09:15:** sổ đã được phục hồi nhưng thông báo còn thiếu. Trạng thái tài chính không đổi về thất bại chỉ vì khách chưa nhận được thông báo. Cần đầu mối hậu xử lý và phản hồi đúng phạm vi cho người dùng.

**09:20:** các phần trong dòng thời gian mẫu đã hoàn tất. Kết luận chỉ cho bộ bước và dữ kiện này, không bảo đảm mọi quy trình hoặc phụ thuộc khác ngoài phạm vi đã hoàn tất.

### 8.4. Các phép tính theo cấp đúng

Tác động tài chính cuối:

    PAY-01: 300.000 đồng
    PAY-02: 200.000 đồng
    Tổng hoàn = 500.000 đồng
    Giá trị còn lại = 900.000 − 500.000 = 400.000 đồng

Nếu cộng các lần gọi RF-01, A-02 và A-03 như ba lần hoàn, sẽ ghi sai **700.000 đồng**, còn lại **200.000 đồng**. Tổng sai vẫn dưới 900.000 đồng, nên kiểm tra tổng không vượt đơn chưa đủ bảo vệ khỏi trùng.

Lúc 09:12, giả định sổ nội bộ chỉ có RF-01 300.000 đồng nhưng nguồn tài chính đã xác nhận 500.000 đồng. Chênh lệch cần giải thích/phục hồi là **200.000 đồng** của RF-02. Chưa được công bố giá trị còn lại nội bộ 600.000 đồng như kết quả tài chính cuối khi đã có bằng chứng thiếu ghi nhận.

Lúc 09:15, sổ nội bộ và nguồn đều có 500.000 đồng; chênh lệch trong phạm vi phép tính bằng không. Điều đó không tự chứng minh thông báo đã gửi — đây là lớp khác, cần bằng chứng riêng.

### 8.5. Phân biệt đếm lặp và tác động lặp thật

Một báo cáo có thể lặp PAY-02 vì nối với A-02/A-03. Đó là nguy cơ đếm lặp ở dữ liệu, chưa chứng minh đối tác hoàn hai lần. Trong giả định có đúng một PAY-02.

Nếu nguồn tài chính thật cho hai giao dịch cuối khác nhau cùng RF-02, cần ghi sai lệch, xác minh nội dung/trạng thái và xử lý theo thẩm quyền. Không tự xóa một dòng, tạo giao dịch bù hoặc đổ lỗi cho một bên chỉ vì có hai mã; cần bằng chứng và quyết định phù hợp.

## 9. Ma trận trách nhiệm cho dòng thời gian hoàn tiền

| Tình huống | Đầu mối sở hữu việc theo dõi theo giả định | Bên cung cấp/xử lý | Kết quả cần có để chuyển tiếp |
|---|---|---|---|
| Bên gọi timeout, kết quả chưa biết | Ứng dụng quản lý hoàn | Bộ kết nối và đối tác hỗ trợ tra cứu/gửi lại đúng hợp đồng | Kết quả cuối hoặc trạng thái chờ có người chịu trách nhiệm |
| RF-02 nhận lại cùng nội dung | Điều phối phía ứng dụng và bên nhận trong cam kết nhận dạng | Bộ kết nối giữ mã; đối tác trả liên kết PAY-02 | Không tạo thêm tác động, có dấu vết các lần truyền |
| Đối tác thành công, sổ nội bộ lỗi | Ứng dụng quản lý hoàn điều phối, dịch vụ sổ chịu trách nhiệm phần ghi | Chủ dữ liệu/sổ và vận hành | Ghi đúng một kết quả PAY-02, đối soát khớp, giữ lịch sử lỗi |
| Sổ đúng nhưng thông báo lỗi | Đầu mối hậu xử lý/thông báo | Thành phần gửi tin/vận hành | Gửi/ghi nhận kết quả theo chính sách, không gọi hoàn lại |
| Cùng mã khác nội dung | Đầu mối giao tiếp đưa đến chủ nghiệp vụ có thẩm quyền | Nguồn yêu cầu, đối tác, kiểm soát liên quan | Quyết định xử lý xung đột có bằng chứng và lịch sử |
| Vượt giới hạn tự động | Chủ quy trình/vận hành được giao quyền | Các bên cung cấp dữ kiện | Có người nhận, phương án được phép và điều kiện đóng |

Một người “đang điều tra” không có nghĩa được quyền sửa mọi dữ liệu. Cần tách người cung cấp bằng chứng, người thực hiện phục hồi và người quyết định hành động có tác động nghiệp vụ.

Nếu chưa xác định đầu mối hoặc người được giao chưa tiếp nhận, ghi trạng thái chưa giao đủ. BA điều phối việc phân công và làm rõ phần bị chặn, không tự nhận quyền tạo/sửa giao dịch để làm hồ sơ hoàn thành.

## 10. Phục hồi phần thiếu không đồng nghĩa chạy lại toàn bộ

Một quy trình nhiều hệ thống cần biết bước nào đã tạo tác động bền vững và bước nào còn thiếu. Sau đó mới quyết định tiếp tục, thử lại, xử lý bù hoặc chuyển người có thẩm quyền.

### 10.1. Bắt đầu từ phần chưa hoàn tất

Với RF-02, sau khi đã xác nhận PAY-02 thành công, phần cần phục hồi là ghi nhận nội bộ. Đầu vào phục hồi phải liên kết RF-02, PAY-02, số tiền, đơn hàng và bằng chứng kết quả. Cơ chế ghi phải phát hiện một kết quả đã ghi để một lần thử lại không tạo dòng thứ hai ngoài mong muốn.

Nếu phản hồi của thao tác ghi sổ cũng bị mất, người điều phối lại có một kết quả chưa biết ở **lớp ghi sổ**, không phải kết quả chưa biết của hoàn tiền bên ngoài. Cần tra cứu/đối soát sổ theo khóa tương ứng trước khi xác nhận đóng. Không suy từ timeout ghi sổ rằng PAY-02 chưa xảy ra.

Khi phục hồi, giữ lịch sử các lần lỗi, lần xử lý lại, người/tác nhân thực hiện và bằng chứng mới. Không sửa lùi mốc hoặc xóa lỗi để báo cáo toàn bộ đã thành công ngay từ lần đầu.

### 10.2. Tiếp tục, thử lại và xử lý bù có nghĩa khác nhau

| Hành động | Ý nghĩa | Ví dụ trong phạm vi bài |
|---|---|---|
| Tiếp tục bước sau | Phần trước đã có kết quả đủ tin cậy; thực hiện phần tiếp theo | Đã xác nhận hoàn thì ghi nhận nội bộ |
| Thử lại cùng bước | Thực hiện lại công việc chưa hoàn tất hoặc chưa biết kết quả theo quy tắc bảo vệ | Ghi sổ theo cùng khóa kết quả, có kiểm tra nhận dạng |
| Đối soát | So sánh nguồn/bằng chứng để xác định tình trạng và sai lệch | So PAY-01/PAY-02 với hai bản ghi nội bộ |
| Xử lý bù | Một hành động nghiệp vụ mới để giải quyết hậu quả của phần đã xảy ra | Cần một quyết định riêng nếu phải điều chỉnh tài chính; bài không tự cho phép thu lại tiền |
| Xử lý thủ công có kiểm soát | Người được quyền giải quyết ngoại lệ theo dữ kiện và quy trình | Xác nhận nguồn, nhập phục hồi hoặc chuyển cấp theo quyền đã chốt |

Xử lý bù không phải một nút quay ngược thời gian. Nó có thể có quyền, nghĩa vụ, dữ liệu và rủi ro riêng. Không mặc định mọi tác động đều đảo ngược được hoặc được phép đảo ngược. Với tiền đã hoàn, một lỗi gửi thông báo không tự tạo quyền thu tiền lại.

### 10.3. Nếu chỉ một phần của một nhóm yêu cầu thành công

Giả sử một thao tác xử lý một nhóm nhiều đối tượng, cần biết kết quả theo từng đối tượng và khóa. Trả “thành công một phần” mà không chỉ ra đối tượng thành công, lỗi và chưa biết sẽ làm việc thử lại cả nhóm dễ tạo lặp.

Hợp đồng cần nêu phần nào có thể được tiếp tục độc lập, phần nào phụ thuộc nhau, có tính tất cả-hoặc-không theo phạm vi nào và nguồn xác nhận cuối. Không giả định một nhóm được xử lý nguyên khối chỉ vì chúng đi chung một lời gọi.

Một nút “thử lại các mục lỗi” phải dùng được dữ liệu đủ tin cậy để chọn đúng mục và đúng bước. Những mục có kết quả chưa biết không tự trở thành mục chắc chắn chưa làm; chúng cần chính sách riêng dựa trên hợp đồng.

## 11. Ca độc lập: sự kiện giao hàng đến muộn, gửi trùng và xử lý lỗi

### 11.1. Dữ kiện và giả định học tập

Bối cảnh yêu cầu đối soát sự kiện API giao hàng theo **mã vận đơn và mã sự kiện**, bao gồm đến khác thứ tự, gửi trùng hoặc chưa tìm thấy. Ca giao hàng này độc lập với RF-01/RF-02; không dùng số bản nhận giao hàng để tính tổng hoàn tiền.

Giả định một nguồn Carrier-A gửi cho hệ thống nhận Order-App:

- eventId duy nhất trong một vận đơn và giữ nguyên qua gửi lại. Khóa sự kiện là cặp trackingNumber/eventId trong namespace Carrier-A của bài.
- sequenceNo là thứ tự nghiệp vụ đáng tin cậy từ nguồn; không suy thứ tự từ lúc nhận hoặc từ chữ trong eventId.
- Một sự kiện có thể có nhiều lần truyền/nhận nhưng chỉ một tác động cập nhật hành trình thuộc phạm vi cam kết. Các lần nhận kỹ thuật vẫn được giữ để điều tra.
- Đã phản hồi tiếp nhận nghĩa là đã lưu bền vững vào nơi tiếp nhận trong mô hình này; chưa có nghĩa đã cập nhật hành trình hoặc đã gửi thông báo.
- Nếu đã lưu tiếp nhận, bên nhận sở hữu việc theo dõi và phục hồi xử lý nội bộ. Bên gửi theo dõi việc nhận/không biết đã nhận theo hợp đồng; không phải tự tạo sự kiện mới để chữa một lỗi nội bộ đã được bên nhận ghi nhận.
- Cùng khóa/cùng nội dung được nhận lại mà không tạo thêm tác động. Cùng khóa/khác nội dung là xung đột, cần quy trình xác nhận riêng.
- Mọi thời điểm dưới đây cùng ngày, cùng múi giờ. Tập kỳ vọng được nguồn cung cấp độc lập và đầy đủ trong cửa sổ quan sát.

Các cam kết trên là giả định để thực hành. Phải xác nhận năng lực, trách nhiệm và giới hạn với các bên trước khi áp dụng cho một API thật.

### 11.2. Tập kỳ vọng và các lần nhận

Nguồn xác nhận trong cửa sổ có đúng bốn cặp sự kiện:

| Vận đơn | eventId | sequenceNo | Loại sự kiện | occurredAt |
|---|---|---:|---|---|
| VN-51 | S1 | 1 | Tiếp nhận | 08:00 |
| VN-51 | S2 | 2 | Đang giao | 08:15 |
| VN-51 | S3 | 3 | Giao thành công | 08:30 |
| VN-52 | S1 | 1 | Tiếp nhận | 08:05 |

Thời điểm chốt đầu là **08:35**. Các bản đến sau được đưa vào đề để xem một lượt quan sát mới, không được đưa ngược vào mốc cũ.

| Lần nhận | Vận đơn/eventId | receivedAt | Tình trạng tiếp nhận |
|---|---|---|---|
| D1 | VN-51/S1 | 08:02 | Đã lưu tiếp nhận |
| D2 | VN-52/S1 | 08:06 | Đã lưu tiếp nhận |
| D3 | VN-51/S3 | 08:31 | Đã lưu tiếp nhận; bên gửi không nhận được phản hồi trong thời hạn |
| D4 | VN-51/S3, cùng nội dung D3 | 08:34 | Bản nhận lại; liên kết sự kiện đã có, trả kết quả tiếp nhận hiện hữu |
| D5 | VN-51/S2 | 08:40 | Đã lưu tiếp nhận, đến sau mốc chốt |

Tại **08:35**, dữ liệu xử lý phía nhận được xác nhận:

- VN-51/S1 và VN-52/S1 đã áp dụng hành trình thành công.
- VN-51/S3 đã được lưu tiếp nhận nhưng lần cập nhật hành trình lỗi; chưa có tác động thành công cho sự kiện này ở mốc chốt.
- VN-51/S2 chưa thấy ở bên nhận theo dữ liệu đã chốt và tập kỳ vọng.
- Không có bản nhận, sự kiện hoặc tác động nào khác trong phạm vi dữ liệu.

### 11.3. Kết luận và trách nhiệm tại 08:35

Có **bốn bản nhận** D1–D4 nhưng chỉ **ba sự kiện duy nhất**. Có **một bản nhận lại**, là D4. So với bốn cặp kỳ vọng, VN-51/S2 chưa thấy; bao phủ tiếp nhận duy nhất là **3/4 = 75%**. Có **hai sự kiện áp dụng thành công**, nên áp dụng trên tập kỳ vọng là **2/4 = 50%**. Hai chỉ số có nghĩa khác nhau.

Cần phân công hai hướng khác nhau:

| Đối tượng | Điều đã biết | Trách nhiệm tiếp theo theo giả định |
|---|---|---|
| VN-51/S2 | Chưa thấy ở bên nhận tại 08:35, có trong danh mục kỳ vọng | Hai bên đối soát nguồn/nhận và tra cứu; bên gửi thực hiện gửi lại cùng nhận dạng nếu cần theo hợp đồng; có đầu mối theo dõi đến kết quả |
| VN-51/S3 | Đã lưu qua D3, D4 là bản nhận lại; xử lý nội bộ còn lỗi | Bên nhận điều tra và phục hồi cập nhật hành trình theo cùng sự kiện, giữ lịch sử; không yêu cầu tạo S4 để coi như công việc mới |

D4 giúp bên gửi biết đã có tiếp nhận theo giả định hợp đồng. Nó không tự sửa lỗi áp dụng của S3 và không biến trạng thái xử lý thành thành công. Bên nhận vẫn phải theo dõi bước sau tiếp nhận.

Chưa thấy S2 không đủ để kết luận mất vĩnh viễn hoặc nguồn chưa từng gửi. Có thể là chậm truyền, chưa được xử lý nhận, sai phạm vi truy vấn hoặc nguyên nhân khác; cần dữ kiện điều tra. Trong đề, D5 sau đó chứng minh có nhận muộn, nhưng không dùng bằng chứng 08:40 để nói tại 08:35 đã đủ.

### 11.4. Lượt cập nhật sau và phần còn thiếu

Giả định tiếp theo:

- S2 đến lúc 08:40 và áp dụng hành trình lúc 08:41.
- S3 được bên nhận phục hồi, áp dụng đúng một lần lúc 08:42.
- Lúc 08:45, cả bốn sự kiện kỳ vọng đã có và đã áp dụng; thông báo giao thành công của S3 còn lỗi.
- Lúc 08:50, phần thông báo được phục hồi. Không có tác động nào khác.

Ở 08:45 có **năm bản nhận**, **bốn sự kiện duy nhất**, **một bản nhận lại**. Bao phủ nhận và áp dụng hành trình đều là **4/4 = 100%** cho danh mục đã cho. Nhưng không được nói toàn quy trình đã hoàn tất nếu thông báo bắt buộc vẫn còn thiếu trong phạm vi yêu cầu.

Đầu mối thông báo xử lý phần đó, không gửi lại một sự kiện giao thành công mới hoặc lặp cập nhật hành trình chỉ để kích hoạt thông báo. Lúc 08:50 có thể xác nhận phần thông báo hoàn tất theo bằng chứng mẫu, giữ lịch sử lỗi và phục hồi.

Vì S3 có thứ tự nghiệp vụ cao hơn S2, giả định quy tắc hành trình của ca không có đính chính là trạng thái mới nhất từ sự kiện có sequenceNo cao nhất đã áp dụng. S2 nhận muộn bổ sung lịch sử, không làm trạng thái lùi sau khi S3 đã áp dụng. Với hủy, sửa trạng thái, nhiều lần giao hoặc sequenceNo không đáng tin, phải có quy tắc riêng; không lấy quy tắc đơn giản này áp dụng mọi giao tiếp.

## 12. Ghi trách nhiệm đến khi có kết quả cuối, kể cả khi chuyển nhóm

Chuyển một phiếu điều tra cho nhóm khác không tự chuyển toàn bộ trách nhiệm theo dõi. Cần chỉ rõ ai sở hữu hồ sơ tổng, ai nhận phần công việc và khi nào bên giao có thể coi phần đó đã được tiếp nhận đủ.

| Việc cần giao | Nội dung đủ để người nhận tiếp tục |
|---|---|
| Tra cứu kết quả chưa biết | Ý định/sự kiện, mã lần gửi/nhận, thời điểm, nguồn đã xem và điều chưa xác nhận |
| Phục hồi bước lỗi | Bước đã thành công, bước cần làm lại, khóa cần giữ, tác động không được lặp và tiêu chí kết thúc |
| Đối soát chênh lệch | Nguồn kỳ vọng, dữ liệu hai bên cùng mốc, số liệu/khóa không khớp và phạm vi |
| Xin quyết định ngoại lệ | Vấn đề, phương án, hậu quả, điều đã/không được phép và người có quyền |
| Xác nhận đóng | Bằng chứng kết quả cuối, trạng thái từng bước, dữ liệu đã khớp và giới hạn còn lại |

Một hồ sơ tối thiểu nên cho phép trả lời: “Nếu người hiện tại ngừng làm việc, ai tiếp tục theo dõi công việc này và dựa vào dữ kiện nào?” Nếu câu trả lời là “chờ ai thấy thì xử lý”, cơ chế trách nhiệm chưa đủ.

### 12.1. Khi vượt giới hạn tự động

Chuyển đến đầu mối ngoại lệ đã được chỉ định, kèm mức ảnh hưởng và mốc xử lý. Dừng một lịch gửi không có nghĩa xóa ý định hoặc gắn kết quả là thất bại cuối. Kết quả chưa biết vẫn cần được giải quyết hoặc được ghi nhận bằng một quyết định phù hợp theo thẩm quyền.

Nếu không có người nhận hoặc phụ thuộc chưa có phản hồi, ghi rõ trạng thái bị chặn và người có quyền phân công/chuyển cấp. Không báo đã đóng chỉ vì hệ thống đã hết số lần thử.

### 12.2. Khi cần người can thiệp

Người vận hành cần nhìn được mã nghiệp vụ, từng lần thử, kết quả chắc chắn/chưa biết và hành động được phép. Các nút “gửi lại”, “ghi nhận”, “bỏ qua”, “đóng” phải phù hợp quyền và trạng thái, có dấu vết cần thiết theo chính sách.

Không cho người dùng tự xác nhận đã hoàn tiền chỉ từ ảnh chụp timeout. Không để một nút chung thử lại toàn quy trình khi một bước đã có tác động không được lặp. Nếu có cơ chế sửa hoặc xử lý bù, nó cần quyết định, dữ liệu và kiểm chứng riêng.

## 13. Thông tin cho người dùng và người vận hành phải phản ánh đúng mức chắc chắn

Người dùng thường cần biết công việc đã được ghi nhận chưa, có cần làm gì tiếp và có nên gửi lại không. Thông điệp cần được thiết kế theo trạng thái, không chỉ đưa một mã lỗi kỹ thuật.

| Trạng thái theo dữ kiện | Thông tin có thể truyền đạt sau khi được chốt | Điều dễ gây hành động sai |
|---|---|---|
| Chưa biết kết quả hoàn | Đang xác minh kết quả, giữ mã theo dõi và hướng dẫn bước tiếp phù hợp | “Chưa hoàn, tạo yêu cầu mới” khi chưa có căn cứ |
| Hoàn đã xác nhận, nội bộ đang cập nhật | Kết quả hoàn đã xác nhận theo nguồn; phần hệ thống đang được cập nhật | “Hoàn thất bại” chỉ vì bản ghi nội bộ lỗi |
| Hành trình đã cập nhật, thông báo lỗi | Phần thông báo đang xử lý, không cần tạo sự kiện mới | Kêu bên gửi làm lại toàn bộ chỉ để người dùng nhận tin |
| Đã từ chối cuối theo hợp đồng | Nêu lý do/bước sửa được phép theo phạm vi quyền | Thử lại tự động vô hạn với cùng dữ liệu sai |

Mẫu thông tin cần được chủ quy trình, trải nghiệm và các vai trò liên quan xác nhận. Không tự hứa một thời gian hoàn tất khi chưa có cơ sở hoặc cơ chế cam kết. Nếu có mốc tiếp nhận/xử lý, nêu đúng mốc và người chịu trách nhiệm theo dõi khi quá hạn.

Thông báo cũng cần quyền xem phù hợp; có mã theo dõi không tự cấp quyền nhìn dữ liệu tài chính của người khác. Các nội dung về dữ liệu cá nhân, lưu trữ và kiểm soát phải dựa trên chính sách có thẩm quyền, không tự đặt ra nghĩa vụ pháp lý trong một bài ví dụ.

## 14. Đặc tả trách nhiệm thành điều kiện có thể kiểm chứng

Một yêu cầu như “hệ thống xử lý timeout và tự khôi phục” quá rộng. Cần tách sự thật cần giữ, hành động được phép và trách nhiệm vận hành, rồi liên kết các phần với cùng một ý định/sự kiện.

| Mã minh họa | Nghĩa vụ cần làm rõ | Tiêu chí hoặc bằng chứng cần có |
|---|---|---|
| R-TIME | Hết thời gian chờ không tự biến thành từ chối cuối | Có trạng thái chưa biết/chờ xác minh đúng nghĩa; không ghi chắc chắn chưa có tác động nếu chưa có nguồn xác nhận |
| R-ID | Các lần gửi lại cùng ý định giữ nhận dạng ổn định | RF-02 liên kết A-02/A-03 và kết quả PAY-02; cùng mã khác nội dung được phát hiện |
| R-OWNER | Có đầu mối theo dõi từ tiếp nhận đến kết quả | Mỗi trạng thái còn mở có người/nhóm nhận, bước tiếp và cơ chế khi vượt giới hạn |
| R-PART | Phần thành công không bị thực hiện lại do phần sau lỗi | Đã xác nhận PAY-02 thì phục hồi ghi sổ; thông báo lỗi không gọi hoàn mới |
| R-REC | Đối soát dùng nguồn và khóa đúng phạm vi | Nguồn tài chính 500.000 đồng so với sổ, hoặc danh mục sự kiện đối chiếu theo vận đơn/eventId |
| R-HIST | Giữ lịch sử các lần thử và quyết định | Mã lần thử, thời điểm, trạng thái từng bước, nguồn kết quả và người/tác nhân |
| R-EXC | Vượt tự động hoặc xung đột có đường xử lý | Dừng gửi theo điều kiện đã chốt, hồ sơ vẫn có chủ trách nhiệm, chưa đóng khi kết quả chưa rõ |
| R-CLOSE | Đóng dựa trên kết quả và phạm vi đã xác nhận | Dữ liệu/tác động khớp, phần còn thiếu được giải quyết hoặc có quyết định riêng đúng thẩm quyền |

Những dòng này là khung đặc tả, chưa chứa đủ mọi tham số để triển khai. Nhịp thử lại, cửa sổ tổng, giới hạn gọi, vòng đời nhận dạng, người nhận ngoại lệ và cách xác nhận kết quả phải được hoàn thiện theo hợp đồng và nhu cầu.

### 14.1. Câu hỏi cần chốt trước khi cho phép tự động thử lại

1. Phản hồi hoặc sự cố nào đủ điều kiện kích hoạt, có bằng chứng chắc chắn đến đâu?
2. Tầng nào sở hữu lịch; các tầng khác có đang truyền lại không và phối hợp thế nào?
3. Gửi lại cùng ý định hay tạo ý định khác; khóa nào ổn định và khóa nào đổi mỗi lần?
4. Bên nhận bảo vệ những tác động nào, trong điều kiện/vòng đời nào?
5. Sau khi hết giới hạn, trạng thái nào, ai nhận, có cảnh báo và hạn xử lý nào đã được xác nhận?
6. Nếu có kết quả đến muộn, thông báo lặp hoặc người vận hành thao tác đồng thời, cơ chế nào giữ đúng kết quả?
7. Bằng chứng nào cho phép xác nhận đã đủ an toàn để chuyển bước hoặc đóng?

Nếu vòng đời nhận dạng có hạn, lịch gửi lại không được mặc định kéo dài vượt phạm vi bảo vệ đó. Cần tra cứu/đối soát và quyết định bước tiếp theo theo năng lực thực tế. Không giải quyết bằng cách tự tạo mã mới để làm cho yêu cầu “chưa từng tồn tại”.

### 14.2. Ngừng chờ không tự đồng nghĩa hủy công việc

Khi trình duyệt hoặc bên gọi dừng chờ, công việc ở bên nhận có thể vẫn tiếp tục. Nếu cần hủy, hợp đồng phải xác định có hủy được không, hủy ở trạng thái nào, ai được phép và kết quả hủy được xác nhận bằng gì.

Một yêu cầu hủy cũng có thể đến khi tác động đã hoàn tất hoặc có kết quả chưa biết. Không tự coi bấm “hủy” là đã đảo ngược tác động bên ngoài. Những tình huống đó cần trạng thái và cách xử lý riêng; không trộn chúng với một timeout thông thường.

### 14.3. Giữ độc lập các quy tắc của bối cảnh học tập

Ngưỡng dưới/từ 20.000.000 đồng thuộc quy trình duyệt phiếu, không phải chính sách thử lại hoàn tiền. Nếu triển khai một API của quy trình phiếu đó, vẫn phải giữ thứ tự: kiểm tra tiền nguyên dương, tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp; phiếu đủ điều kiện dưới ngưỡng chọn trưởng bộ phận, từ ngưỡng chọn giám đốc. Thời gian chờ và sai cấp được đo theo định nghĩa nghiệp vụ, không lấy timeout lời gọi thay cho chờ người duyệt.

Fit-Gap hai phương án CRM và lựa chọn ba hồ sơ nhà cung cấp là các ca độc lập. Không đưa phương án, điểm số hoặc điều kiện hồ sơ từ các ca đó vào chính sách xử lý của ca hoàn tiền/giao hàng này.

## 15. Kiểm chứng trách nhiệm bằng ca lỗi có chủ đích

Kiểm tra luồng thành công không đủ chứng minh hành vi khi kết quả chưa rõ. BA và kiểm thử cần phối hợp kỹ thuật tạo các điểm gián đoạn có kiểm soát, bảo đảm không gây tác động tài chính thật ngoài phạm vi được cho phép.

| Mã | Tình huống kiểm chứng | Kỳ vọng cần đối chiếu |
|---|---|---|
| T1 | Bên nhận chưa nhận yêu cầu nhưng bên gọi timeout | Trạng thái chưa biết theo bằng chứng; tra cứu/gửi lại đúng chính sách, giữ ý định và chủ trách nhiệm |
| T2 | Đối tác đã thành công nhưng phản hồi không đến bên gọi | Không coi chắc chắn thất bại; các lần gửi/tra cứu nối về cùng kết quả trong cam kết bảo vệ |
| T3 | Hai bản cùng RF-02/cùng nội dung đến đồng thời | Không tạo thêm tác động tài chính; dấu vết các lần vẫn liên kết được |
| T4 | Cùng RF-02 nhưng số tiền hoặc đối tượng khác | Phát hiện xung đột, không ghi đè hoặc tự đổi mã để tiếp tục |
| T5 | Sau thành công bên ngoài, ghi nội bộ lỗi | Trạng thái giữ kết quả tài chính; chỉ phục hồi phần ghi nhận còn thiếu, không hoàn lại lần nữa |
| T6 | Thao tác ghi nội bộ thành công nhưng phản hồi ghi bị mất | Tra cứu/ghi lại theo khóa được bảo vệ; không tạo dòng sổ thứ hai hoặc gọi lại đối tác |
| T7 | Sổ đã đúng, thông báo lỗi | Đúng đầu mối thử lại thông báo; kết quả tài chính không bị đảo nghĩa |
| T8 | Hết giới hạn tự động hoặc ngoài vòng đời nhận dạng | Hồ sơ chuyển ngoại lệ có người nhận; không tự đóng, không tiếp tục mù quáng bằng mã mới |
| T9 | Ứng dụng khởi động lại giữa các bước | Có đủ trạng thái/khóa để biết phần đã xác nhận, phần cần tiếp tục và phần chưa biết |
| T10 | Sự kiện giao hàng trùng, đến muộn và xử lý nội bộ lỗi | Đếm đúng cặp vận đơn/eventId; bên nhận phục hồi phần đã nhận, bên gửi/nhận đối soát phần chưa thấy |

Một ca cần ghi điều khoản liên kết, tiền điều kiện, dữ liệu, điểm gây gián đoạn, thao tác, kỳ vọng, cách quan sát và bằng chứng. Các mã T1–T10 là kế hoạch, chưa phải kết quả thử đã đạt.

### 15.1. Quan sát cả tác động và trách nhiệm tiếp theo

Với T5, phản hồi trên màn hình “đang xử lý” chưa đủ. Cần xác nhận tác động bên ngoài đã có đúng một kết quả, sổ còn thiếu, chủ phục hồi có hồ sơ cần xử lý, rồi kiểm chứng ghi nhận đúng mà không phát sinh hoàn mới.

Với T8, việc tự động dừng đúng số lần chưa đủ. Cần kiểm tra có người/nhóm nhận, thông tin đầy đủ, trạng thái chưa biết được giữ và hành động tiếp theo không vượt quyền. Nếu đầu mối không nhận được việc, cơ chế trách nhiệm chưa được chứng minh.

Với T10, số bản nhận bằng số kỳ vọng không đủ vì có thể một bản trùng che một sự kiện còn thiếu. Cần đối chiếu theo cặp khóa và nguồn kỳ vọng độc lập; tách tiếp nhận, áp dụng hành trình và thông báo.

### 15.2. Bằng chứng phải cho phép tính lại và theo dấu

Giữ mã ý định/sự kiện, mã từng lần truyền/nhận/xử lý, phản hồi, trạng thái theo mốc và kết quả đích. Những nguồn có trạng thái hiện tại cần lịch sử hoặc ảnh chụp phù hợp để chứng minh tình trạng ở thời điểm trước.

Nếu chỉ có log một phía, nêu phạm vi và điều chưa xác nhận phía còn lại. Một log ghi “đã gửi” không tự chứng minh bên kia đã nhận; một log ghi “xử lý thành công” cần hiểu tác động nào theo hợp đồng.

### 15.3. Kết luận và quyền chấp nhận

Có bằng chứng trái tiêu chí thì ghi chưa đạt trong phạm vi ca. Không đủ nguồn quan sát thì ghi chưa đủ bằng chứng. Thiếu môi trường/phụ thuộc khiến chưa thể thực hiện thì ghi bị chặn. Không chuyển tất cả thành đạt vì kết quả cuối có vẻ hợp lý.

Việc thử lại an toàn trong một vài kịch bản không chứng minh mọi lỗi và mọi khoảng thời gian đều được bảo vệ. Kết luận phải nêu phiên bản, môi trường, dữ liệu, phạm vi và các giả định. Người có quyền chấp nhận xem bằng chứng và quyết định trong phần được giao; BA không tự phê duyệt tác động tài chính hoặc miễn trừ điều bắt buộc.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 17. Ca hoàn tiền và ca giao hàng độc lập về khóa, đối tượng và phép tính.

### A. Phân loại điều đã biết sau timeout

Một API được gọi lúc 10:00:00. Bên gọi dừng chờ lúc 10:00:05; không có phản hồi hoặc kết quả tra cứu. Đề chưa cung cấp năng lực nhận trùng, cam kết hủy hoặc nguồn kết quả cuối.

Đánh giá từng phát biểu:

1. “Chắc chắn yêu cầu chưa đến, có thể tạo mã mới và gửi tiếp.”
2. “Chắc chắn bên kia đã thực hiện, cứ ghi thành công.”
3. “Bên gọi chưa nhận đủ kết quả đúng hạn; cần giữ trạng thái chưa biết và làm rõ nguồn xác nhận, quy tắc gửi lại, trách nhiệm.”
4. “Người dùng đóng trang nghĩa là yêu cầu bên kia đã bị hủy.”
5. “Đã hết số lần thử tự động thì kết quả trở thành thất bại cuối và được đóng.”

Viết một phản hồi ngắn chỉ ra dữ kiện, điều chưa biết, người cần tham gia và phần chưa được tự áp dụng. Không tự thêm một API tra cứu hoặc cam kết nhận dạng mà đề chưa có.

### B. Lập ma trận cho RF-02

Dùng dòng thời gian ở mục 8 và các giả định của ca. Với các mốc 09:10:05; 09:10:22; 09:12; 09:15; 09:20, ghi:

- Kết quả tài chính đã biết ở phía ứng dụng đến đâu.
- Phần ghi nhận/hậu xử lý còn thiếu.
- Đầu mối chịu trách nhiệm theo mô hình bài.
- Hành động phù hợp và hành động có thể tạo lặp cần tránh.
- Bằng chứng cần trước khi chuyển trạng thái hoặc xác nhận đóng.

Tính tổng hoàn/giá trị còn lại từ kết quả cuối. Tại 09:12, sổ mới có 300.000 đồng nhưng nguồn tài chính xác nhận 500.000 đồng: chênh lệch là gì? Có nên gửi thêm một khoản hoàn 200.000 đồng để “sửa chênh lệch” không?

### C. Đọc chính sách thử lại còn thiếu

Một bản yêu cầu ghi:

> Nếu lỗi thì mọi tầng tự thử lại ba lần ngay lập tức. Mỗi lần tạo một requestId mới. Sau ba lần không thấy phản hồi thì báo thất bại và đóng. Nếu đã hoàn mà sổ lỗi thì chạy lại toàn bộ. Nhân viên hỗ trợ có thể bấm bỏ qua để kết thúc mọi việc.

Hãy:

1. Chỉ ra các khái niệm và trách nhiệm chưa được định nghĩa.
2. Phân biệt trường hợp requestId là mã từng lần truyền với trường hợp nó được dùng làm mã ý định. Vì sao không thể chỉ nhìn tên trường để quyết định?
3. Viết khung chính sách thay thế với các trường cần có, giữ rõ phần chưa chốt.
4. Chọn ít nhất bốn ca T1–T10 để kiểm chứng những rủi ro phát hiện.
5. Nêu vì sao không thể chỉ thay con số ba lần bằng năm lần để làm chính sách đủ.

### D. Đối soát và phân công ca giao hàng

Dùng các dữ kiện tại mục 11, chốt đầu 08:35, lượt sau 08:45 và hoàn tất thông báo ở 08:50.

1. Tại 08:35 có bao nhiêu bản nhận, sự kiện duy nhất, bản nhận lại, sự kiện chưa thấy và sự kiện áp dụng thành công?
2. Ai cần theo dõi VN-51/S2 và VN-51/S3 theo giả định? Vì sao không xử lý cả hai bằng cách yêu cầu tạo mã sự kiện mới?
3. Khi trả kết quả tiếp nhận hiện hữu cho D4, có thể coi S3 đã áp dụng chưa?
4. Tại 08:45, chỉ số nhận/áp dụng thay đổi thế nào? Còn phần trách nhiệm nào chưa xong?
5. Có được sửa kết quả 08:35 thành nhận đủ không? Có được gọi một cập nhật hành trình mới chỉ để gửi thông báo lại không?
6. Viết một ghi nhận bàn giao cho phần thông báo còn lỗi, có trạng thái, khóa, phần đã thành công, đầu ra và điều kiện đóng. Nếu chưa có tên người/thời hạn, ghi đúng tình trạng đó.

### E. Ghi quyết định khi chưa có quyền xử lý bù

Giả sử sau một chênh lệch, có người đề nghị tự tạo giao dịch thu lại tiền để cân bằng sổ. Đề chỉ cho biết có chênh lệch, chưa có bằng chứng giao dịch nào sai, chưa có quy trình xử lý bù hoặc người có quyền đã xác nhận.

Hãy viết:

- Điều được biết và điều chưa được chứng minh.
- Dữ kiện/khóa/nguồn cần đối soát tiếp.
- Người có thẩm quyền nào cần được xác định theo cơ chế thực tế.
- Hành động phân tích/chuẩn bị nào có thể tiếp tục mà không tạo tác động mới.
- Trạng thái và điều kiện để xem xét quyết định tiếp theo.

Không tự tạo một cơ chế thu tiền, thẩm quyền hoặc kết quả điều tra để làm bài tập kết thúc thuận tiện.

## 17. Gợi ý tự đối chiếu

### A. Kết quả chưa biết không thể được đoán thành một kết quả cuối

Phát biểu 3 giữ đúng dữ kiện. Chưa có bằng chứng để chọn chắc chắn yêu cầu chưa đến, đã thành công hoặc đã bị hủy. Hết số lần thử cũng không biến kết quả chưa biết thành từ chối nghiệp vụ cuối; nó chỉ chấm dứt cơ chế tự động theo một điều kiện, và trách nhiệm theo dõi vẫn phải có.

Một phản hồi phù hợp:

> Đến 10:00:05, bên gọi chỉ biết chưa nhận đủ phản hồi trong thời hạn chờ. Chưa có căn cứ tạo mã ý định mới, ghi thành công, ghi từ chối cuối hoặc khẳng định đã hủy. Cần bên sở hữu giao tiếp và chủ quy trình xác nhận nguồn kết quả, năng lực nhận dạng/gửi lại, cơ chế hủy nếu cần và đầu mối theo dõi; trong lúc chờ giữ trạng thái chưa biết cùng dấu vết yêu cầu gốc.

Không tự thêm một endpoint tra cứu. Có thể ghi cần làm rõ liệu có tra cứu, thông báo kết quả hoặc nguồn đối soát nào đáng tin, quyền truy cập và giới hạn của chúng. Khi chưa có nguồn bắt buộc, trạng thái là chờ thông tin/quyết định, không phải đã xử lý xong.

### B. Trạng thái và việc tiếp theo của RF-02

| Mốc | Kết quả tài chính ứng dụng đã biết | Phần còn thiếu | Trách nhiệm/hành động phù hợp |
|---|---|---|---|
| 09:10:05 | UNKNOWN; chưa nhận kết quả | Xác định kết quả RF-02 | Ứng dụng điều phối tra cứu/gửi lại theo cam kết giả lập, bộ kết nối giữ mã, đối tác cung cấp kết quả |
| 09:10:22 | SUCCEEDED theo bằng chứng PAY-02 | Ghi nhận nội bộ chưa hoàn tất trong dòng thời gian | Tiếp tục ghi theo kết quả đã xác nhận; không tạo ý định hoàn mới |
| 09:12 | Hai kết quả cuối đã được đối soát | Sổ RF-02 còn thiếu | Chủ sổ/phục hồi ghi đúng PAY-02 theo khóa; giữ kết quả tài chính và lịch sử lỗi |
| 09:15 | Hai khoản hoàn đã xác nhận, sổ khớp | Thông báo còn lỗi | Đầu mối hậu xử lý thử lại thông báo trong phạm vi, không hoàn hoặc ghi sổ thêm |
| 09:20 | Không đổi kết quả tài chính | Các phần trong dòng thời gian đã hoàn tất theo bằng chứng | Xác nhận đóng trong phạm vi được giao, giữ lịch sử và giới hạn |

Ở 09:10:05, người đọc biết về sau đối tác đã hoàn lúc 09:10:03, nhưng ứng dụng tại mốc đó chưa có bằng chứng. Cần diễn đạt đúng góc nhìn và thời điểm, tránh sửa lại lịch sử hiểu biết.

Tổng hoàn cuối **500.000 đồng**, giá trị còn lại **400.000 đồng**. Tại 09:12, nguồn xác nhận 500.000 đồng còn sổ mới có 300.000 đồng, nên chênh lệch ghi nhận là **200.000 đồng**. Phục hồi ghi sổ RF-02/PAY-02, không gửi một khoản hoàn mới để “cân bằng”. Nếu gửi thêm và thực sự thành công, có thể tạo thêm tác động thay vì sửa dữ liệu thiếu.

Bằng chứng cần gồm khóa ý định và kết quả, các lần gọi, nguồn xác nhận cuối, bản ghi nội bộ trước/sau và kết quả thông báo riêng. Một nhãn trạng thái tổng hoặc số tiền khớp không chứng minh mọi bước khác cũng đã xong.

### C. Hoàn thiện chính sách theo nghĩa, không theo số lần

Các điểm thiếu gồm loại lỗi, mức chắc chắn, bước cần thử, chủ điều phối, phối hợp các tầng, nghĩa requestId, năng lực bên nhận, nhịp/cửa sổ/giới hạn, nguồn tra cứu, trách nhiệm ngoại lệ và điều kiện đóng. “Bỏ qua” cũng cần quyền và ý nghĩa cụ thể; không được dùng để làm biến mất một kết quả tài chính chưa biết.

Nếu requestId chỉ nhận dạng lần truyền, tạo giá trị khác cho mỗi lần có thể phù hợp để theo dõi. Nhưng phải còn một mã ý định ổn định khác. Nếu requestId chính là khóa ý định mà bên nhận dùng để nhận bản gửi lại, đổi nó có thể tạo công việc mới. Cần đọc hợp đồng và quan hệ giữa các mã, không đoán từ tên.

Khung thay thế nên có: đối tượng/bước thử lại; các kết quả kích hoạt; chủ điều phối; mã ý định và mã lần gọi; nội dung phải giữ; cam kết nhận dạng và vòng đời; tra cứu/đối soát cho kết quả chưa biết; nhịp/giới hạn còn chờ xác nhận; trạng thái sau giới hạn; người nhận ngoại lệ; phần thành công phải giữ; quyền cho hành động thủ công; bằng chứng và người xác nhận đóng.

Có thể chọn T2 để kiểm tra mất phản hồi sau thành công, T3 để kiểm tra đồng thời, T5/T6 để kiểm tra phục hồi sổ và T8 để kiểm tra chuyển ngoại lệ. T4 kiểm tra xung đột, T7 kiểm tra thông báo không gọi hoàn lại. Cần chọn ca theo rủi ro thực và tiêu chí, không gắn nhãn đã đạt khi mới chọn danh sách.

Đổi ba thành năm không trả lời bất kỳ điểm nghĩa hoặc trách nhiệm nào. Số lần chỉ là một tham số của một cơ chế cần được định nghĩa đầy đủ.

### D. Hai lớp vấn đề trong ca giao hàng

Ở **08:35**:

- Có **bốn bản nhận** D1–D4, **ba sự kiện duy nhất**, **một bản nhận lại** D4.
- **Một cặp chưa thấy:** VN-51/S2 theo danh mục độc lập.
- **Hai sự kiện đã áp dụng:** VN-51/S1 và VN-52/S1.
- **Một sự kiện đã nhận nhưng xử lý lỗi:** VN-51/S3.
- Bao phủ nhận = **3/4 = 75%**; áp dụng trên tập kỳ vọng = **2/4 = 50%**.

VN-51/S2 cần hai bên đối soát/tra cứu theo nguồn, mốc và khóa; bên gửi thực hiện gửi lại nếu cần theo hợp đồng, giữ nhận dạng gốc. VN-51/S3 đã lưu tiếp nhận, bên nhận sở hữu phục hồi phần áp dụng lỗi theo phân vai giả lập. Tạo mã mới không giải quyết đúng bản chất và có thể làm cùng một việc thành hai sự kiện.

D4 chỉ xác nhận liên kết sự kiện đã tiếp nhận theo hợp đồng, không chứng minh S3 đã áp dụng. Trạng thái tiếp nhận và áp dụng phải được theo dõi riêng.

Ở **08:45**, có năm bản nhận, bốn sự kiện duy nhất, một bản nhận lại; cả bốn đã nhận và áp dụng hành trình, hai chỉ số đều **100%** trong phạm vi danh mục. Phần thông báo S3 còn lỗi, đầu mối thông báo phải theo dõi đến khi có bằng chứng hoàn tất. Không gọi lại hoàn tiền hoặc tạo một sự kiện giao thành công mới; hai ca cũng độc lập nên các hành động hoàn tiền không thuộc phục hồi sự kiện giao hàng.

Giữ kết quả 08:35, ghi S2 đến muộn và S3 phục hồi ở lượt sau. Không biến dữ liệu quan sát mới thành bằng chứng rằng lượt cũ đã đủ. Khi thông báo được phục hồi ở 08:50, cập nhật kết quả mới theo đúng lớp và giữ lịch sử.

Một hồ sơ bàn giao có thể ghi:

> VN-51/S3 đã được tiếp nhận và áp dụng hành trình lúc 08:42 theo bộ dữ liệu giả lập; đến 08:45 thông báo còn lỗi. Phần cần phục hồi là thông báo theo cùng sự kiện, không tạo lại tác động hành trình. Đầu mối hậu xử lý cần cung cấp lịch sử gửi, kết quả cuối và bằng chứng không kích hoạt lại cập nhật hành trình. Người xử lý cụ thể/thời hạn còn chờ phân công nếu hồ sơ chưa có; chưa ghi đã giao hoặc đã đóng. Điều kiện đóng là phần thông báo được giải quyết theo tiêu chí, có người có quyền xác nhận và lịch sử được giữ.

### E. Chênh lệch chưa tự cho phép xử lý bù

Đề chỉ cho biết có chênh lệch; chưa chứng minh bên nào sai, giao dịch nào đã tạo tác động hoặc hành động sửa phù hợp. Không có căn cứ tự thu lại tiền hoặc tạo một giao dịch khác để làm số tổng khớp.

Cần đối soát theo ý định, mã giao dịch cuối, số tiền/đơn vị, trạng thái và mốc của từng nguồn; phân biệt đếm lặp, thiếu ghi nhận, kết quả chưa biết và tác động lặp thật. Giữ dữ kiện, giả thuyết và phần còn thiếu riêng nhau.

Cần xác định chủ giao dịch/chủ quy trình và người có quyền quyết định xử lý bù theo cơ chế thực tế, cùng các bên cung cấp bằng chứng. BA có thể tổng hợp, phân tích ảnh hưởng, chuẩn bị phương án và điều phối; không tự trao quyền cho một chức danh chưa được đề xác nhận.

Trạng thái phù hợp là đang điều tra/chờ bằng chứng hoặc chờ quyết định theo mức đã sẵn sàng. Có thể chuẩn bị dữ liệu và kế hoạch kiểm chứng trong phạm vi được phép; bước có tác động mới chỉ được xem xét khi có đủ nguồn, phương án, thẩm quyền và điều kiện rõ ràng. Ngay cả sau khi có quyết định, phải thực hiện và kiểm chứng đúng phạm vi trước khi đóng.

## 18. Mẫu ma trận trách nhiệm cho một tình huống ngoại lệ

Mỗi dòng nên đại diện cho một tình huống hoặc một bước cần hành động, thay vì một trạng thái tổng quá rộng.

| Trường | Nội dung cần ghi |
|---|---|
| Đối tượng và khóa | Ý định/sự kiện, namespace, mã lần gửi/nhận, kết quả cuối và quan hệ |
| Tình huống/mốc | Timeout, nhận lại, xử lý lỗi hoặc thiếu phần nào; thời điểm quan sát/múi giờ |
| Phần đã biết | Kết quả có nguồn xác nhận, bước đã có tác động và bằng chứng |
| Phần chưa biết/còn thiếu | Kết quả chưa rõ, dữ liệu thiếu, bước chưa hoàn tất và ảnh hưởng |
| Hành động được phép | Tra cứu, gửi lại cùng bước, ghi nhận, thông báo, đối soát hoặc trình quyết định |
| Phần phải giữ | Nhận dạng, nội dung, tác động đã thành công và lịch sử |
| Chủ điều phối | Đầu mối theo dõi hồ sơ tổng đến kết quả, có tiếp nhận nhiệm vụ |
| Bên thực hiện/cung cấp | Người/nhóm xử lý từng phần và nguồn bằng chứng |
| Giới hạn/chuyển cấp | Điều kiện dừng tự động, người nhận ngoại lệ, hạn và phần còn bị chặn |
| Quyền quyết định | Ai có quyền sửa nghiệp vụ, xử lý bù hoặc chấp nhận theo phạm vi |
| Tiêu chí kiểm chứng | Dữ kiện phải khớp, tác động không được lặp, phương pháp quan sát |
| Điều kiện đóng | Bằng chứng cuối, người xác nhận, phạm vi, giới hạn và lịch sử cần giữ |

Trước khi đưa chính sách vào triển khai, chọn vài kịch bản có ý nghĩa và yêu cầu các bên diễn giải ai làm gì ở từng mốc. Nếu cùng một câu hỏi được trả lời bằng những hành động khác nhau, hồ sơ chưa đủ thống nhất để tự động hóa phần đó.

Xác định trách nhiệm tốt giúp quy trình không bị bỏ quên khi máy móc dừng chờ hoặc tự động dừng thử. Mỗi phần đã thành công được bảo toàn, phần còn thiếu có đầu mối xử lý và kết luận cuối dựa trên bằng chứng trong đúng phạm vi.
