# Phân tích rủi ro, phụ thuộc nhà cung cấp và khả năng chuyển đổi

Một phương án có thể đáp ứng hôm nay nhưng trở nên khó duy trì khi cách tính phí, lịch nâng cấp, khả năng tích hợp hoặc nguồn hỗ trợ thay đổi. Nó cũng có thể xuất được một tệp dữ liệu nhưng không chuyển được nghĩa của quy tắc, lịch sử quyết định và công việc đang mở. Đánh giá phương án cần nhìn cả điều kiện sử dụng hiện tại lẫn khả năng thay đổi lựa chọn sau này.

Trong Business Analysis, phân tích rủi ro giúp nối một sự kiện có thể xảy ra với mục tiêu bị ảnh hưởng, bằng chứng hiện có và cách xử lý. Phân tích phụ thuộc giúp thấy năng lực nào nằm ngoài quyền chủ động của nhóm. Đánh giá khả năng chuyển đổi giúp xác định cần mang theo những gì, thử như thế nào và giữ đúng trách nhiệm khi hai hệ thống cùng tồn tại.

Bài học sử dụng tình huống duyệt phiếu giả lập cùng các ví dụ độc lập về hoàn tiền và API giao hàng. Tên hồ sơ, điều kiện kỹ thuật, mẫu kế hoạch và kết quả thực hành đều giả lập; không phải thông tin về nhà cung cấp thật, khuyến nghị sản phẩm hoặc kết luận về một hợp đồng cụ thể. Chưa có SLA, danh sách chứng từ, quyền hạn mới hay chỉ tiêu rủi ro được cung cấp.

## 1. Bắt đầu từ những kết quả cần bảo vệ

Các quy tắc đã được xác nhận cho duyệt phiếu:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức mục tiêu, thời hạn xử lý, khối lượng hoặc ngân sách để tự đặt thành giới hạn bắt buộc.

Những kết quả cần bảo vệ gồm:

- Đúng điều kiện và đúng thứ tự áp dụng quy tắc.
- Đúng cấp được giao trong công việc thực tế.
- Không mất hoặc tạo lặp tác động khi gửi lại hay đổi hệ thống.
- Truy lại được dữ kiện, phiên bản và lịch sử cần thiết.
- Tiếp tục đo chỉ số theo cùng nghĩa sau chuyển đổi.
- Có trách nhiệm vận hành và xử lý vấn đề rõ ràng.

Không đánh giá rủi ro chỉ bằng danh sách sự cố kỹ thuật chung. Phải chỉ ra mỗi sự cố có thể làm mất kết quả nào trong phạm vi đang chọn.

## 2. Phân biệt sự kiện rủi ro, vấn đề và giả định

| Khái niệm | Ví dụ giả lập | Cách xử lý |
|---|---|---|
| Rủi ro | Lần nâng cấp sau có thể thay đổi cách xử lý số tiền phần lẻ | Xác định ảnh hưởng, tín hiệu, cách kiểm chứng và ứng phó |
| Vấn đề đã quan sát | Bản đang thử chọn trưởng bộ phận ở đúng 20 triệu | Ghi sai lệch hiện có, khắc phục và thử lại |
| Giả định | Tin rằng có thể xuất đủ lịch sử cấp đầu | Kiểm chứng bằng xuất và đối soát; chưa coi như đúng |
| Phụ thuộc | Cần bên cung cấp hỗ trợ một cấu hình không tự sửa được | Làm rõ phạm vi, trách nhiệm và cách tiếp tục khi bị chặn |
| Ràng buộc đã xác nhận | Phải tuân thủ R1–R4 | Kiểm tra điều kiện bắt buộc, không bù bằng điểm giá |

Không gọi lỗi hiện có là “rủi ro thấp” để cho qua. Khi đã quan sát việc chọn sai cấp, đó là bằng chứng không phù hợp của phiên bản đang xét.

Cũng không biến mọi điều chưa biết thành lỗi. Chưa có kết quả xuất dữ liệu nghĩa là chưa chứng minh khả năng xuất, không tự chứng minh dữ liệu đã bị mất. Nếu khả năng đó là điều kiện cần cho bước quyết định, phải bổ sung bằng chứng trước khi qua bước.

### Viết rủi ro thành một kịch bản

Một cấu trúc có thể dùng:

```text
Do điều kiện hoặc phụ thuộc nào,
sự kiện gì có thể xảy ra,
gây ảnh hưởng gì đến mục tiêu/nhóm người nào,
trong phạm vi và thời điểm nào?
```

Ví dụ:

> Nếu bản xuất chỉ giữ cấp hiện tại, khi chuyển khỏi hệ thống có thể mất cấp giao lần đầu. Nhóm theo dõi sẽ không tái dựng được tỷ lệ sai cấp lần đầu của các phiếu từng sửa cấp.

Phát biểu này cụ thể hơn “rủi ro khóa nhà cung cấp cao”. Nó chỉ ra dữ liệu cần kiểm tra và mục tiêu bị ảnh hưởng.

Một ví dụ khác:

> Nếu nguồn và đích cùng có quyền tạo công việc cho một phiếu trong giai đoạn chuyển đổi, một lần gửi lại có thể tạo hai công việc. Cần xác định quyền xử lý và cơ chế nhận diện cùng yêu cầu xuyên suốt hai hệ thống.

Điều kiện chưa được chứng minh phải được ghi rõ. Không tuyên bố sự cố chắc chắn sẽ xảy ra nếu chưa có bằng chứng.

## 3. Lập bản đồ phụ thuộc theo năng lực

Phụ thuộc nhà cung cấp không chỉ là phí thuê. Có thể nằm ở dữ liệu, quy tắc, kiến thức, công cụ triển khai hoặc cách vận hành.

| Nhóm phụ thuộc | Câu hỏi cần kiểm tra | Tác động có thể liên quan |
|---|---|---|
| Dữ liệu | Có lấy được dữ kiện gốc, lịch sử, thời điểm và định danh không? | Khó chuyển, khó đối soát hoặc mất căn cứ |
| Quy tắc | Có đọc, xuất và tái dựng điều kiện, thứ tự, phiên bản không? | Mô hình chuyển sang nơi khác nhưng đổi hành vi |
| Tích hợp | Có dùng định dạng hoặc chức năng riêng cần thay thế không? | Phải sửa nhiều điểm kết nối khi chuyển |
| Cấu hình | Phần nào tổ chức tự thay đổi được, phần nào phải nhờ hỗ trợ? | Trễ thay đổi, phụ thuộc lịch và năng lực bên ngoài |
| Vận hành | Ai giám sát, xử lý sự cố và xác minh tác động? | Không có người tiếp nhận hoặc không đủ bằng chứng |
| Tri thức | Kiến thức nằm trong tài liệu, công cụ hay một vài cá nhân? | Mất khả năng duy trì khi người hoặc đội thay đổi |
| Chi phí và mức dùng | Đơn vị tính phí là gì, giả định lưu lượng nào đang dùng? | Tổng chi phí thay đổi khác dự kiến |
| Chuyển đi | Có thể lấy dữ liệu, tiếp tục việc mở và đối soát đến đâu? | Gián đoạn, làm lại hoặc mất khả năng kiểm tra |

Các nội dung về quyền sử dụng, hỗ trợ hoặc xuất dữ liệu phải được xác minh từ thông tin và thỏa thuận thực tế. Bài chỉ đưa câu hỏi cần làm rõ, không khẳng định một quyền pháp lý mặc nhiên tồn tại.

### Phụ thuộc không tự đồng nghĩa với phương án kém

Một dịch vụ bên ngoài có thể có tài liệu và cách xuất dữ liệu tốt hơn một hệ thống tự xây thiếu lịch sử. Tái sử dụng nền tảng nội bộ vẫn có thể phụ thuộc lịch ưu tiên của nhóm dùng chung. Tự xây vẫn phụ thuộc nhân sự, thư viện và hạ tầng.

Điều cần đánh giá là phụ thuộc nào ảnh hưởng đến mục tiêu, mức chủ động còn lại, bằng chứng và công sức để thay thế. Không chọn chỉ theo nhãn “nội bộ” hay “bên ngoài”.

### Nhìn cả phụ thuộc dùng chung

Nếu hai nhà cung cấp cùng dùng một nguồn dữ liệu hoặc một thành phần nền tảng, đổi từ bên này sang bên kia có thể không loại bỏ rủi ro từ nguồn chung đó.

Không coi hai tên nhà cung cấp là bằng chứng hai đường vận hành độc lập. Cần sơ đồ luồng dữ liệu và các thành phần quan trọng để thấy điểm chung.

## 4. Đánh giá rủi ro mà không tạo độ chắc giả

Một sổ rủi ro có thể giữ:

```text
Mã và kịch bản:
Mục tiêu, nghĩa vụ hoặc nhóm người bị ảnh hưởng:
Phương án, thành phần và thời điểm liên quan:
Bằng chứng hiện có:
Khả năng xảy ra và căn cứ:
Mức ảnh hưởng và căn cứ:
Điểm chưa biết:
Cách phòng ngừa/giảm ảnh hưởng:
Tín hiệu phát hiện và hành động khi xuất hiện:
Trách nhiệm cần xác nhận:
Rủi ro còn lại sau xử lý:
Bằng chứng và điều kiện xem xét lại:
```

Nếu dùng mức thấp, vừa, cao, cần định nghĩa các mức trong dự án. Không lấy hai con số thứ bậc nhân nhau rồi trình bày như một xác suất hoặc giá trị thiệt hại chính xác.

Không có dữ liệu về khả năng xảy ra thì ghi chưa ước lượng được hoặc mô tả bằng chứng hạn chế. Không gán 5% chỉ để bảng có đủ cột. Thiếu căn cứ là một nhu cầu kiểm chứng, không phải bằng chứng rủi ro thấp.

Ảnh hưởng cần gắn với điều gì cụ thể: chọn sai cấp, lặp giao dịch, không tiếp tục công việc, mất lịch sử hoặc tăng công sức. Một lỗi hiếm vẫn có thể làm phương án không đáp ứng điều kiện bắt buộc; không dùng số điểm rủi ro để miễn R1–R4.

### Các cách xử lý cần được mô tả cụ thể

| Hướng xử lý | Ví dụ giả lập | Bằng chứng cần có |
|---|---|---|
| Đổi phạm vi hoặc cách thiết kế để tránh kịch bản | Không để cả nguồn và đích cùng tự tạo công việc cho cùng phiếu | Quy tắc quyền xử lý và thử tình huống giao thoa |
| Giảm khả năng xảy ra | Kiểm thử bộ ca biên sau thay đổi phiên bản | Kết quả cùng cấu hình/phiên bản và phạm vi |
| Giảm ảnh hưởng | Giữ dữ kiện, lịch sử và cách đối soát tác động | Thử truy lại và thực hiện đối soát |
| Chuyển một phần trách nhiệm thực hiện | Xác định bên nào cung cấp xuất dữ liệu hoặc hỗ trợ chuyển đổi | Phạm vi công việc và cơ chế phối hợp được xác minh |
| Chấp nhận phần còn lại | Người có quyền xem xét một rủi ro không vi phạm điều kiện bắt buộc | Kịch bản, lý do, giới hạn và trách nhiệm được ghi |

Chuyển một công việc cho nhà cung cấp không tự làm mất tác động nghiệp vụ đối với tổ chức. Vẫn cần khả năng xác minh công việc đã được thực hiện và điều gì xảy ra nếu không được thực hiện.

Sau mỗi biện pháp, mô tả rủi ro còn lại. Ví dụ, xuất dữ liệu định kỳ có thể hỗ trợ phục hồi lịch sử, nhưng còn rủi ro về khoảng từ lần xuất cuối đến thời điểm chuyển đổi hoặc về dữ liệu xuất không đủ nghĩa.

Không coi “có sao lưu” là câu trả lời hoàn chỉnh cho khả năng chuyển đi. Cần biết sao lưu chứa gì, có đọc được ngoài sản phẩm không và khôi phục/đối soát ra sao.

## 5. Kiểm tra khả năng chuyển dữ liệu theo nghĩa nghiệp vụ

Dữ liệu xuất được không đồng nghĩa dữ liệu sử dụng được ở đích. Cần một danh mục theo mục đích, không chỉ đếm dòng và dung lượng.

| Nhóm cần xem xét | Ví dụ trong duyệt phiếu | Điều có thể mất nếu chỉ xuất hiện trạng |
|---|---|---|
| Dữ kiện | Số tiền theo đồng, trạng thái chứng từ đã dùng | Không tái dựng được điều kiện tại thời điểm quyết định |
| Định danh | Mã phiếu, lượt đánh giá, công việc và liên kết | Không nối được lịch sử hoặc nhận diện gửi lại |
| Thời điểm | Giao lần đầu, bắt đầu, sửa cấp, mốc sự kiện | Chỉ số chờ đổi nghĩa hoặc không tính được |
| Kết quả | Kết quả thô, cấp được chọn, cấp thực tế | Không phân biệt lỗi quyết định với lỗi áp dụng |
| Lịch sử | Cấp lần đầu và những lần sửa | Sai cấp ban đầu biến mất khỏi báo cáo |
| Phiên bản | Quy tắc, cấu hình, ánh xạ tương ứng | Dùng quy tắc hiện tại để đánh giá nhầm quyết định cũ |
| Trạng thái việc mở | Người/vai trò đang nhận, bước đã làm, dữ liệu còn thiếu | Tạo lại bước đã làm hoặc bỏ sót bước còn chờ |
| Bằng chứng | Mã nguồn bằng chứng, dấu vết hoặc tài liệu cần truy lại | Có kết quả nhưng không còn căn cứ kiểm tra |

Không cần sao chép mọi trường không phục vụ mục đích chuyển đổi. Cần biết trường nào bắt buộc để bảo vệ nghĩa vụ và trường nào phải giữ trong nguồn lưu trữ có thể truy cập.

### Các điểm ánh xạ dễ làm đổi nghĩa

- Đồng và triệu đồng không được đổi lẫn khi thiếu quy tắc chuyển đổi.
- Chuỗi tiền có dấu phân cách không tự tương đương giá trị số.
- `null`, thiếu trường và giá trị 0 là những trạng thái khác nhau.
- “Chưa có bản ghi bắt đầu” khác “đã xác nhận chưa bắt đầu”.
- Thời điểm xảy ra khác thời điểm hệ thống nhận bản ghi.
- Cấp hiện tại khác cấp giao lần đầu.
- Mã sự kiện chỉ có nghĩa trong phạm vi khóa và nguồn đã xác định.

Các điểm này cần từ điển ánh xạ, ví dụ mẫu và đối soát hai phía. Không chỉ kiểm tra tệp mở được hoặc số dòng bằng nhau.

### Thử xuất và đối soát sớm

Một phép thử có thể chọn dữ liệu đại diện cho:

1. Phiếu đúng cấp và đã bắt đầu.
2. Phiếu từng sai cấp rồi sửa.
3. Phiếu xác nhận đang chờ.
4. Phiếu mốc bắt đầu chưa xác minh.
5. Phiếu bị dừng do tiền sai.
6. Phiếu được trả lại bổ sung trước chọn cấp.

Thử xuất, nạp vào môi trường đích phù hợp, rồi dựng lại cùng câu hỏi nghiệp vụ. Nếu không dựng lại được, xác định dữ liệu chưa xuất, mất nghĩa khi ánh xạ hay thiếu chức năng ở đích.

Giữ nguồn gốc và cách chuyển đổi. Một giá trị được suy diễn khi chuyển phải phân biệt với dữ liệu đã được xác nhận từ nguồn.

## 6. Chuyển mô hình phải bảo vệ quy tắc và hành vi

Chuyển được tệp mô hình chưa chứng minh mô hình thực thi cùng nghĩa. Cần kiểm tra biểu thức, kiểu dữ liệu, quy tắc chọn kết quả, phần mở rộng và cách tích hợp ở đúng phiên bản sử dụng.

Với R1–R4, một bộ ca nền là:

| Số tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng vì số tiền, chưa chọn cấp |
| 0 | Đủ | Dừng vì số tiền, chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì tiền không nguyên, chưa chọn cấp |
| 19.999.999 | Thiếu | Trả lại bổ sung trước chọn cấp |
| 25.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp |

Đây là các ca minh họa, không phải kết quả đã chạy và không bao phủ mọi tình huống. Nếu tạo dữ liệu JSON, số phần lẻ dùng dấu chấm; các số trong bảng là cách trình bày để đọc.

Với phiếu thiếu chứng từ, phải kiểm tra chưa chọn cấp hoặc tạo công việc trước khi trả lại. Không chỉ so phản hồi cuối.

### Tách tương thích với nguồn và đúng nghiệp vụ

Nếu nguồn và đích đều chọn trưởng bộ phận tại 20 triệu, chúng giống nhau ở ca đó nhưng cùng sai R4. Không lấy việc “không có khác biệt” làm tiêu chuẩn duy nhất.

Cần hai cột kỳ vọng:

- Kết quả theo quy tắc đã xác nhận.
- Hành vi của nguồn và đích trong phiên bản đang thử.

Nếu phát hiện nguồn có lỗi, ghi lỗi và phạm vi lịch sử liên quan. Không sửa dữ liệu quá khứ âm thầm để khớp quy tắc hiện tại.

Khi quy tắc đổi hợp lệ, cần chính sách phiên bản cho phiếu đang mở và cách đánh giá lại được tổ chức xác nhận. Bài không tự quy định mọi phiếu cũ phải dùng quy tắc mới hoặc tiếp tục dùng quy tắc cũ.

### So song song mà không tạo hai tác động thật

Có thể đánh giá cùng đầu vào tại nguồn và đích trong môi trường kiểm chứng hoặc chế độ chỉ tính kết quả. Không để cả hai tự tạo công việc, khoản hoàn hoặc thông báo thật cho cùng yêu cầu.

Việc đồng bộ kết quả quyết định và việc áp dụng tác động là hai trách nhiệm cần tách rõ. Cần một nơi hoặc một cơ chế được xác định có quyền tạo tác động cho mỗi đối tượng tại từng thời điểm.

## 7. Chuyển công việc đang mở và quyền xử lý

Một bản chụp dữ liệu tại thời điểm chuyển chưa đủ nếu vẫn có công việc được tạo, sửa hoặc bắt đầu trong lúc chuyển. Cần cách phân biệt những gì đã chuyển và những gì phát sinh sau đó.

Một kế hoạch đề xuất nên trả lời:

| Câu hỏi | Nội dung cần xác định |
|---|---|
| Đối tượng nào chuyển trước? | Phạm vi phiếu, trạng thái và các trường hợp cần giữ ở nguồn |
| Mốc đối soát là gì? | Bản chụp, phiên bản dữ liệu, tập thay đổi sau mốc và nguồn xác nhận |
| Ai có quyền xử lý? | Nguồn hay đích chịu trách nhiệm với từng phiếu trong từng giai đoạn |
| Yêu cầu đang thực hiện thì sao? | Cách xác minh đã tạo tác động hay chưa trước khi thử lại |
| Bản gửi lại nhận ở đâu? | Khóa nghiệp vụ và cơ chế nhận diện có hiệu lực xuyên qua nguồn/đích |
| Dữ liệu đến muộn thì sao? | Cách thu nhận, đối soát và chuyển tiếp theo hợp đồng |
| Công việc chưa rõ trạng thái thì sao? | Hồ sơ cần xác minh, người nhận và hành động đang chờ |
| Khi nào hoàn tất? | Điều kiện đối soát, xác nhận trách nhiệm và phần còn phải giữ để tra cứu |

Các cách thực hiện có thể khác nhau: chia theo nhóm phiếu, tạm giới hạn một số bước hoặc chuyển theo mốc đã kiểm soát. Không có đủ dữ kiện để chọn sẵn một cách cho mọi hệ thống.

Nếu nguồn vẫn nhận được yêu cầu sau khi đích nhận quyền xử lý, cần cơ chế ngăn hai bên cùng tạo tác động. Chỉ đặt cùng một mã ở hai nơi không tự chứng minh cơ chế chống lặp xuyên hệ thống hoạt động.

### Quay lại không phải xóa mọi hậu quả

Cần tách:

- Đổi lại cấu hình hoặc đường định tuyến.
- Đưa công việc chưa xử lý về nơi được xác định.
- Đối soát và khắc phục tác động đã xảy ra.

Hoàn tác một bản phát hành không tự hủy công việc đã được người nhận thực hiện, không tự thu hồi một khoản hoàn đã phát sinh. Hành động bù hoặc sửa phải có quy tắc, quyền hạn và bằng chứng riêng.

Nếu nguồn đã biết có lỗi, quay về nguồn không tự là cách đáp ứng R1–R4. Cần phương án chuyển tiếp được xác nhận phù hợp cho nghĩa vụ đang bảo vệ.

Không đặt một điều kiện như “không có lỗi nào trong 24 giờ” thành tiêu chuẩn kết thúc nếu chưa có căn cứ. Có thể đề xuất tiêu chí, nhưng thời gian, mẫu và mức chấp nhận cần được chốt trong dự án.

## 8. Hai tình huống độc lập về tác động khi chuyển đổi

### 8.1. Hoàn tiền: lịch sử nhận diện trùng cũng cần chuyển

Dữ kiện: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Giả định phục vụ minh họa: hai yêu cầu có khóa `RF01` và `RF02`; bản gửi lại giữ `RF02`. Không có phí hay giao dịch khác trong phép đối soát này.

Nếu mỗi yêu cầu được thực hiện đúng một lần:

```text
Tổng hoàn = 300000 + 200000 = 500000 đồng.
Giá trị còn lại = 900000 - 500000 = 400000 đồng.
```

Giả sử nguồn đã thực hiện RF02, sau đó đích nhận bản gửi lại. Nếu đích chỉ có số dư hiện tại mà không có lịch sử hoặc cách xác minh RF02, nó có thể không biết đây là yêu cầu đã thực hiện.

Rủi ro cần đánh giá là mất khả năng nhận diện và đối soát cùng yêu cầu sau chuyển đổi. Cần giữ hoặc tra được định danh, trạng thái thực hiện và bút toán tương ứng theo hợp đồng.

Không coi lần truyền thứ ba là yêu cầu hoàn mới để ra tổng 700.000 đồng. Không dùng riêng số tiền làm khóa chống trùng; hai yêu cầu độc lập có thể cùng số tiền.

Trạng thái “chưa biết lần trước đã thực hiện chưa” không tự cho phép thực hiện lại. Cần cơ chế xác minh và người xử lý theo quyền thực tế. Bài không đặt chính sách hoàn tiền hoặc quyền hủy/bù giao dịch.

### 8.2. API giao hàng: chuyển đổi không xóa sự kiện đến muộn

Dữ kiện: sự kiện giao hàng có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Trong giai đoạn chuyển, cần nhìn cả:

- Sự kiện đã được nguồn áp dụng rồi gửi lại vào đích.
- Sự kiện có thời điểm nghiệp vụ trước mốc chuyển nhưng đến sau mốc đó.
- Sự kiện được nhận ở một phía nhưng thiếu ở phía còn lại.
- Cùng mã sự kiện xuất hiện ở các vận đơn khác nhau.

Định danh đối soát là cặp mã vận đơn + mã sự kiện, không chỉ mã sự kiện đơn lẻ. Thứ tự nhận không tự là thứ tự nghiệp vụ.

Cần nguồn và cách kiểm tra độ đầy đủ. Không thấy sự kiện ở đích chưa chứng minh hoạt động giao hàng chưa xảy ra; có thể sự kiện nằm ở nguồn hoặc thất lạc trên đường chuyển.

Nếu không có hợp đồng chuyển trạng thái, thời hạn chờ hoặc quy tắc thứ tự, ghi rõ điểm cần làm rõ trước khi kết luận trạng thái cuối. Không tự thêm một chính sách giao hàng để hoàn thiện kế hoạch.

Hai ví dụ độc lập này minh họa dữ liệu trạng thái hiện tại không thay thế toàn bộ lịch sử cần cho tác động. Không cộng số giao dịch hoặc sự kiện vào chỉ số duyệt phiếu.

## 9. Bảo vệ nghĩa của chỉ số sau chuyển đổi

Một bảng theo dõi có số liệu sau chuyển chưa chứng minh đo cùng nghĩa trước chuyển.

### Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có số tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã được xác minh.

Tử số:
  Phiếu trong mẫu số có cấp đầu khác cấp theo R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Nếu chỉ chuyển cấp hiện tại, lỗi đã sửa có thể biến mất. Cần giữ cấp đầu và dữ kiện tương ứng hoặc giữ nguồn tra cứu đủ để dựng lại.

Phiếu tiền sai hoặc thiếu chứng từ nhưng đã được chọn cấp là vi phạm cần báo riêng; không đưa tùy tiện vào mẫu số trên. Dữ liệu cấp đầu chưa xác minh phải được báo riêng, không coi là đúng. Không có mẫu số đủ điều kiện thì không ghi 0% như bằng chứng không có lỗi.

### Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu
    - lúc giao lần đầu.
```

Khi chuyển, không lấy thời điểm nạp dữ liệu vào đích làm thời điểm giao mới rồi xóa phần chờ ở nguồn. Nếu có một lần giao mới thực sự, cần ghi quan hệ với lịch sử và phân biệt chỉ số đang đo.

Tách khoảng chờ hoàn tất, tuổi chờ đang mở đã xác nhận và mốc bắt đầu chưa xác minh. Không đổi dữ liệu thiếu thành 0 hoặc tự coi mọi trường trống là đang mở.

Cần cùng ngày, múi giờ, ý nghĩa mốc và định danh lần giao. Chờ ở người nhận sai cấp không phải thời gian đến người có đúng thẩm quyền bắt đầu sau khi sửa. Chưa có SLA thì không kết luận tuân thủ SLA.

Một phép đối soát tốt dựng lại chỉ số trên cùng tập dữ liệu tại nguồn và đích, kiểm tra từng nhóm tạo nên số tổng. Hai trung bình bằng nhau vẫn có thể che việc mất hoặc đổi mốc ở các phiếu khác nhau.

## 10. Thực hành: ba hồ sơ và một phép thử chuyển dữ liệu

### 10.1. Bối cảnh và cổng đủ điều kiện

NCC-A, NCC-B, NCC-C là **ba hồ sơ giả lập riêng**, độc lập với hai phương án CRM của bài Fit-Gap. Không kế thừa điểm, tính năng hoặc kết luận từ CRM.

Trong bài tập, trước khi so tiêu chí có thể đánh đổi, hồ sơ phải chứng minh thực hiện R1–R4, áp dụng đúng công việc và có dữ liệu đo hai chỉ số trong hệ thống hiện tại. Đây là cổng học tập được nêu trước; chưa đặt một định dạng xuất cụ thể thành điều kiện đủ điều kiện bắt buộc.

Bên chưa chứng minh đủ điều kiện phải loại khỏi tập chấm hiện tại. Không cho điểm thấp rồi để ưu điểm khác bù lại.

Các dữ kiện mô phỏng:

| Nội dung | NCC-A | NCC-B | NCC-C |
|---|---|---|---|
| R1–R4 và công việc thực tế trên bộ ca chung | Có bằng chứng phù hợp | Phản hồi cuối phù hợp nhưng chưa chứng minh thiếu chứng từ được trả trước chọn cấp | Có bằng chứng phù hợp |
| Dữ liệu đo trong hệ thống hiện tại | Có dữ kiện, cấp đầu, lịch sử và các nhóm trạng thái | Chưa chứng minh đầy đủ lịch sử cần thiết | Có dữ kiện, cấp đầu, lịch sử và các nhóm trạng thái |
| Phép thử xuất dữ liệu | Có gói dữ liệu, từ điển và liên kết đủ để dựng lại bộ dữ liệu thực hành bên dưới trong môi trường đích mô phỏng | Chỉ có lời đề nghị sẽ hỗ trợ xuất sau | Bản xuất đã thử chỉ giữ cấp hiện tại; không giữ cấp đầu và không phân biệt hai loại trống của mốc bắt đầu |
| Quy tắc và phiên bản | Đã dựng lại đúng bộ ca nền trong mô phỏng có ghi phiên bản; còn phải thử phạm vi tích hợp thực tế | Có tệp mô hình nhưng chưa có kết quả thử chuyển | Có mô hình nguồn; chưa chứng minh tái dựng được phần mở rộng ở đích |
| Quyền xử lý khi chuyển | Có thiết kế một bên tạo công việc theo từng phiếu; chưa thử sự cố khi bàn giao | Chưa có thiết kế được xác minh | Có đề xuất để hai bên chạy song song; chưa chỉ ra cơ chế ngăn hai tác động |
| Trách nhiệm và công sức chuyển | Chưa được dự án thực tế xác nhận | Chưa được xác nhận | Chưa được xác nhận; có đề xuất bổ sung bản xuất nhưng chưa thử |

Mọi bằng chứng là dữ kiện giả lập cho bài tập, không phải thực thi trên một sản phẩm hay engine cụ thể. “Có bằng chứng phù hợp” chỉ có nghĩa trong phạm vi mô phỏng đã mô tả, không chứng minh sẵn sàng triển khai.

### 10.2. Dữ liệu gốc cần bảo vệ khi chuyển

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00. Các phiếu đều có số tiền nguyên dương và chứng từ đủ đã xác minh.

| Phiếu | Số tiền, đồng | Cấp giao lần đầu | Cấp hiện tại | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| R01 | 19.000.000 | Trưởng bộ phận | Trưởng bộ phận | 09:00 | 09:10 |
| R02 | 20.000.000 | Trưởng bộ phận | Giám đốc, đã sửa | 09:05 | 09:25 |
| R03 | 25.000.000 | Giám đốc | Giám đốc | 09:10 | 09:40 |
| R04 | 18.000.000 | Trưởng bộ phận | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| R05 | 19.000.000 | Trưởng bộ phận | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |

Cấp đầu của cả năm phiếu đã được xác minh. Chưa có mốc người nhận đúng cấp bắt đầu sau khi sửa R02; chưa có phê duyệt cuối và không có SLA.

Bản xuất NCC-C trong phép thử vẫn giữ tiền, chứng từ, cấp hiện tại và hai mốc của R01–R03. Nó bỏ cấp đầu; R04 và R05 đều chỉ còn mốc bắt đầu trống, không có trường phân biệt trạng thái.

Một người đề nghị ở đích:

> Dùng cấp hiện tại thay cấp đầu, và coi mốc bắt đầu trống là chờ 0 phút để báo cáo không có ô thiếu.

Đây là đề xuất cố ý sai trong bài tập, chưa phải cách xử lý được chấp nhận.

### 10.3. Nhiệm vụ

1. Chọn tập hồ sơ đủ điều kiện để tiếp tục so sánh, giải thích việc xử lý NCC-B.
2. Phân biệt vấn đề chuyển đổi đã quan sát, rủi ro tương lai và điều chưa chứng minh của NCC-A, NCC-C.
3. Tính tỷ lệ sai cấp, trung bình chờ hoàn tất, tuổi chờ đang mở và dữ liệu chưa rõ từ nguồn.
4. Tính những con số sai có thể xuất hiện nếu dùng đề xuất ở đích.
5. Viết ít nhất ba kịch bản rủi ro, cách kiểm chứng và hành động tiếp theo.
6. Đề xuất một phép thử quyền xử lý cho giai đoạn chuyển.
7. Viết khuyến nghị không vượt quá phạm vi bằng chứng.

### 10.4. Tự đối chiếu: đủ điều kiện không đồng nghĩa dễ chuyển

Theo cổng của bài, NCC-A và NCC-C có đủ bằng chứng để tiếp tục đánh giá tương ứng trong phạm vi hiện tại. NCC-B chưa chứng minh R2 và dữ liệu đo nên phải loại khỏi tập chấm hiện tại.

Không đưa NCC-B vào bảng tổng điểm với điểm 0 ở các ô còn thiếu. Có thể giữ một bảng trạng thái ghi lý do chưa đủ điều kiện. Nếu được bổ sung theo cơ chế đánh giá đã thống nhất, cần kiểm tra lại cổng trước khi chấm.

NCC-C có khả năng đo trong sản phẩm nguồn hiện tại, nhưng bản xuất đang thử không giữ đủ nghĩa để chuyển chỉ số. Hai phát biểu không mâu thuẫn. Một chức năng hiện tại có thể hoạt động nhờ lịch sử chưa được đưa vào gói xuất.

Trong phạm vi bài, thiếu lịch sử trong bản xuất là **vấn đề đã quan sát**. Việc chuyển nguyên gói đó rồi báo sai chất lượng là **rủi ro của kế hoạch tiếp theo**. Lời hứa bổ sung bản xuất là **đề xuất khắc phục chưa được chứng minh**.

NCC-A có bằng chứng chuyển dữ liệu và bộ ca sâu hơn trong mô phỏng. Nhưng cơ chế bàn giao khi có sự cố, trách nhiệm và công sức vẫn chưa xác nhận. Không ghi “không có rủi ro” hoặc “đã sẵn sàng chuyển”.

Không dùng phần yếu của NCC-C để kết luận mọi sản phẩm của kiểu triển khai đó đều khó chuyển. Kết luận gắn với gói xuất, phiên bản và phạm vi cụ thể.

### 10.5. Tự đối chiếu: chỉ số đúng và sai

Tập mẫu số sai cấp gồm cả năm phiếu. R02 sai cấp lần đầu tại đúng 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.

Khoảng chờ hoàn tất:
  R01: 10 phút.
  R02: 20 phút.
  R03: 30 phút.

Trung bình = (10 + 20 + 30) / 3 = 20 phút.
```

R04 có tuổi chờ đang mở được xác nhận là 40 phút. Báo riêng.

R05 chưa xác minh được mốc bắt đầu. Không gán 0 và không khẳng định đang mở 30 phút. Nguồn cấp đầu của R05 vẫn đủ dùng cho chỉ số sai cấp.

Khoảng 20 phút của R02 là chờ ở người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu. Không đủ căn cứ tính chờ đến cấp đúng, phê duyệt cuối hoặc SLA.

Nếu thay cấp đầu bằng cấp hiện tại, cả năm cấp đều có vẻ đúng nên báo cáo sai thành `0/5 = 0%`. Lỗi ban đầu ở R02 biến mất.

Nếu gán hai mốc trống bằng chờ 0 và tính chung:

```text
Trung bình sai = (10 + 20 + 30 + 0 + 0) / 5
              = 12 phút.
```

Con số 12 phút không chứng minh chuyển hệ thống làm chờ nhanh hơn. Nó xuất hiện do đổi cách xử lý dữ liệu và đổi tập mẫu.

Ngay cả khi không tính sai như trên, gói xuất vẫn chưa đủ để phân biệt R04 với R05. Cần bổ sung dữ liệu từ nguồn hoặc một nguồn bằng chứng tương ứng; không suy ra từ trường trống.

### 10.6. Tự đối chiếu: sổ rủi ro và phép thử

| Kịch bản | Bằng chứng/điểm chưa rõ | Hành động và phép kiểm chứng |
|---|---|---|
| Mất cấp đầu làm chỉ số sai cấp thấp giả | Gói xuất NCC-C đã bỏ cấp đầu | Bổ sung lịch sử hoặc nguồn tra cứu; xuất và dựng lại R02 cùng tập chỉ số |
| Gộp trống làm mất phân biệt đang mở/chưa biết | R04, R05 chỉ còn cùng biểu diễn | Bổ sung trạng thái và nguồn xác nhận; thử giữ đúng hai nhóm sau nạp |
| Phần mở rộng mô hình đổi nghĩa tại đích | NCC-C chưa có kết quả chuyển mô hình | Thử bộ ca theo kỳ vọng R1–R4, giữ phiên bản và kết quả gốc |
| Hai bên tạo công việc cho cùng phiếu | Đề xuất song song chưa có cơ chế quyền xử lý | Thiết kế quyền theo từng phiếu/giai đoạn, thử yêu cầu đến ở cả hai phía |
| Thiết kế bàn giao không xử lý được tình huống mất phản hồi | NCC-A chưa thử sự cố bàn giao | Giả lập mất phản hồi ở môi trường phù hợp; xác minh tác động trước khi thử lại |

Một phép thử quyền xử lý cần dùng cùng định danh nghiệp vụ, tạo tình huống yêu cầu bị gửi lại ở phía còn lại sau bàn giao và kiểm tra chỉ có tác động được phép. Cần thử cả trường hợp đã tạo công việc nhưng phản hồi chưa đến nơi gọi.

Không chỉ kiểm tra mỗi hệ thống tự chống trùng trong cơ sở dữ liệu riêng. Phải chứng minh cơ chế có hiệu lực qua ranh giới chuyển đổi.

Dữ liệu, thời điểm bàn giao và phản hồi được giả lập có kiểm soát; không tạo hai tác động thật để quan sát hậu quả. Nếu phép thử không xác minh được trạng thái, hồ sơ phải được đối soát theo cơ chế đã thống nhất, không tự thực hiện lại.

Một khuyến nghị phù hợp:

> NCC-B chưa đủ điều kiện để chấm trong vòng hiện tại. Trong hai hồ sơ còn lại, NCC-A có bằng chứng mô phỏng tốt hơn về giữ nghĩa dữ liệu và quy tắc; còn phải xác minh bàn giao khi sự cố, trách nhiệm và công sức. NCC-C có vấn đề đã quan sát ở bản xuất và khoảng trống về mô hình/quyền xử lý, cần khắc phục rồi thử lại trước khi dựa vào phương án chuyển đó. Chưa có đủ căn cứ quyết định nhà cung cấp cuối cùng hoặc kết luận sẵn sàng triển khai.

## 11. Duy trì hồ sơ để điều kiện chuyển đổi không bị quên

Hồ sơ đánh giá nên giữ:

```text
Phương án, phiên bản và phạm vi:
Quy tắc cùng kết quả cần bảo vệ:
Cổng đủ điều kiện và tập được đánh giá:
Bản đồ phụ thuộc:
Vấn đề đã quan sát:
Kịch bản rủi ro, bằng chứng và phần chưa biết:
Biện pháp, trách nhiệm và rủi ro còn lại:
Danh mục dữ liệu/quy tắc/công việc cần chuyển:
Ánh xạ và kết quả thử xuất, nạp, đối soát:
Cơ chế quyền xử lý và nhận diện gửi lại:
Điều kiện dừng, tiếp tục hoặc xem xét lại:
Công sức/chi phí đã biết và giả định:
Quyết định hiện tại cùng bước còn chờ:
```

Nếu phát hiện thêm một phần phải làm để chuyển được, cập nhật phạm vi, công sức và trách nhiệm. Không giữ ước lượng cũ trong khi âm thầm thêm lưu trữ lịch sử hoặc thay toàn bộ tích hợp.

Khả năng chuyển đổi cũng có thể thay đổi theo phiên bản và phạm vi sử dụng. Khi nâng cấp, thêm phần mở rộng hoặc đổi cách ghi dữ liệu, cần xem các bằng chứng chuyển đổi cũ còn áp dụng không.

Phân tích có ích phải chỉ ra phụ thuộc nào đang chấp nhận, điều kiện nào chưa được giải quyết và phép thử nào có thể thay đổi kết luận. Một tệp xuất, một điều khoản hỗ trợ hoặc một nhãn “ít phụ thuộc” riêng lẻ chưa chứng minh có thể rời khỏi phương án mà vẫn giữ đúng nghiệp vụ và công việc.
