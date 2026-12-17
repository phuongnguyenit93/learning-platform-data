# Phân biệt MVP, prototype, proof of concept và sản phẩm pilot

> **Trọng tâm bài học:** Chọn POC, prototype, MVP hoặc pilot theo câu hỏi chưa có bằng chứng, không theo số tính năng hay vẻ hoàn thiện của sản phẩm. **Nguyên tắc cốt lõi:** Mỗi thử nghiệm phải gắn với một quyết định và giới hạn kết luận; bằng chứng khả thi, dễ dùng, có giá trị và vận hành được không thể thay thế cho nhau.

## Mục tiêu học tập

- Phân biệt bốn hình thức theo câu hỏi, bằng chứng và quyết định tiếp theo trong một tình huống sản phẩm.
- Chọn hình thức kiểm chứng phù hợp với giả định rủi ro nhất và giải thích vì sao không cần một trình tự cố định.
- Thiết kế phạm vi thử nghiệm, chỉ số, mẫu số và ngưỡng tiếp tục hoặc dừng trước khi có kết quả.
- Đọc kết quả MVP và pilot để tách tín hiệu giá trị khỏi khả năng vận hành và tránh suy rộng thành độ phù hợp thị trường.
- Lập phiếu quyết định có giới hạn bảo vệ, người chịu trách nhiệm và phương án xử lý ngoại lệ.

Một nhóm quản lý sản phẩm muốn giúp cửa hàng nhỏ đặt hàng bổ sung chính xác hơn. Nhóm có thể dựng màn hình mẫu, thử đọc dữ liệu bán hàng, gửi đề xuất nhập hàng bằng tay hoặc triển khai giới hạn tại vài cửa hàng. Cả bốn việc đều giúp giảm bất định, nhưng mỗi việc trả lời một câu hỏi khác nhau.

Nếu gọi tất cả là “MVP”, nhóm dễ lấy bằng chứng sai để ra quyết định: màn hình được khen trở thành lý do đầu tư xây dựng, một tích hợp chạy được trở thành bằng chứng có thị trường, hoặc vài khách hàng được hỗ trợ tận tình trở thành cơ sở mở rộng toàn bộ sản phẩm.

Bài học này giúp người quản lý sản phẩm chọn đúng hình thức kiểm chứng, xác định bằng chứng cần thu và biết giới hạn của kết luận. Nội dung áp dụng từ lúc xác định vấn đề, ưu tiên tính năng đến lập lộ trình, tổ chức ra mắt và điều chỉnh hướng phát triển bằng số liệu.

## 1. Phân biệt theo câu hỏi cần trả lời

Bốn khái niệm có thể được hiểu ngắn gọn như sau:

| Hình thức | Câu hỏi trọng tâm | Bằng chứng thường tìm kiếm |
|---|---|---|
| Proof of concept, viết tắt là POC | Cách tiếp cận này có khả thi ở điểm rủi ro đang xét không? | Một năng lực kỹ thuật, dữ liệu hoặc quy trình đạt điều kiện thử nghiệm đã định |
| Prototype, hay nguyên mẫu | Người dùng có hiểu và sử dụng được cách giải quyết dự kiến không? | Quan sát cách họ diễn giải, thao tác, mắc lỗi và hoàn thành nhiệm vụ |
| Minimum viable product, viết tắt là MVP | Một đề xuất giá trị đủ hẹp có tạo ra hành vi và kết quả thật cho nhóm khách hàng mục tiêu không? | Sử dụng thực tế, nhận được giá trị, quay lại, cam kết nguồn lực hoặc trả tiền phù hợp với giả thuyết |
| Pilot, hay triển khai thí điểm | Giải pháp có vận hành được trong một phạm vi thực tế được kiểm soát trước khi mở rộng không? | Kết quả sử dụng cùng độ ổn định vận hành, khả năng hỗ trợ, chi phí và điều kiện triển khai |

Tên gọi không hoàn toàn thống nhất giữa các tổ chức. Vì vậy, trước một dự án, nhóm nên viết rõ định nghĩa đang dùng, câu hỏi cần kiểm chứng và quyết định sau thử nghiệm. Bài này dùng **MVP theo nghĩa có chuyển giao giá trị cốt lõi cho người dùng thực**, kể cả khi phần phía sau còn được thực hiện thủ công.

Landing page thu đăng ký, cửa giả để đo lượt quan tâm hoặc khảo sát ý định mua có thể là thử nghiệm nhu cầu hữu ích. Một số nhóm cũng gọi chúng là MVP. Tuy nhiên, nếu chưa giao giá trị, chúng chưa cung cấp bằng chứng về trải nghiệm sử dụng, khả năng giữ chân hay vận hành của giải pháp. Khi báo cáo, cần nêu đúng điều đã được thử thay vì dựa vào nhãn “MVP”.

### Không phải một cầu thang bắt buộc

POC, prototype và MVP chủ yếu mô tả **mục tiêu học hỏi hoặc mức độ hiện thực của giải pháp**. Pilot chủ yếu mô tả **cách giới hạn triển khai và kiểm soát rủi ro trong thực tế**. Các trục này có thể giao nhau:

- Một MVP có thể được triển khai dưới dạng pilot cho một nhóm khách hàng.
- Một sản phẩm đã hoàn thiện có thể chạy pilot tại khu vực hoặc phân khúc mới.
- Một sản phẩm đang hoạt động vẫn có thể cần POC cho một năng lực mới.
- Nhóm có thể dùng prototype nhiều lần trước và sau khi đã có MVP.

Không cần lần lượt làm đủ bốn loại. Hãy bắt đầu từ giả định quan trọng nhất mà bằng chứng hiện có chưa giải quyết được.

## 2. Proof of concept: kiểm tra một điểm khả thi

POC là thử nghiệm có phạm vi hẹp nhằm kiểm tra liệu một cách tiếp cận có làm được điều cốt yếu hay không. Điểm cần kiểm tra thường nằm ở công nghệ hoặc dữ liệu, nhưng cũng có thể thuộc quy trình cung ứng, vận hành hoặc sự phối hợp giữa các bên.

Ví dụ, với sản phẩm hỗ trợ nhập hàng, câu hỏi POC có thể là:

> Có thể chuyển các tệp bán hàng với quy ước mã hàng khác nhau thành một danh sách giao dịch đủ chính xác để tính lượng hàng bán không?

Nhóm chưa cần xây giao diện quản lý cửa hàng. Nhóm cần một tập tệp đại diện, quy tắc đối chiếu, kết quả chuẩn để so sánh và tiêu chí xác định lỗi nào không được chấp nhận.

### Thiết kế một POC có ý nghĩa

1. **Khoanh đúng điểm bất định.** “Làm thử hệ thống nhập hàng” quá rộng; “đọc đúng mã hàng, số lượng và giao dịch hoàn trả từ các mẫu dữ liệu đã chọn” đủ rõ để thử.
2. **Nêu điều kiện thử.** Nguồn dữ liệu, chất lượng đầu vào, trường hợp thiếu, khối lượng và giới hạn môi trường đều ảnh hưởng đến ý nghĩa của kết quả.
3. **Đặt tiêu chí trước khi chạy.** Độ chính xác, thời gian xử lý, lỗi nghiêm trọng và mức can thiệp thủ công phải được tách biệt.
4. **Ghi cả điều chưa thử.** Chạy được trên một tệp sạch khác với xử lý được dữ liệu hỗn hợp của nhiều cửa hàng.
5. **Chốt quyết định.** Tiếp tục với cách tiếp cận đó, thay hướng, thu hẹp phạm vi hoặc dừng.

Kết quả POC tốt là một kết luận có điều kiện, chẳng hạn: “Cách xử lý đáp ứng tiêu chí trên ba định dạng đã thử, nhưng chưa xử lý được giao dịch thiếu mã hàng.” Câu “POC thành công nên sản phẩm khả thi” che mất phạm vi thực tế đã kiểm tra.

### POC không chứng minh điều gì?

POC không tự chứng minh rằng người dùng có vấn đề đủ lớn, thích cách giải quyết, sẵn sàng trả tiền hoặc sẽ tiếp tục sử dụng. Nó cũng không bảo đảm độ tin cậy, bảo mật hay chi phí của một hệ thống triển khai rộng.

Mã hoặc quy trình tạo ra trong POC có thể bỏ đi. Nếu muốn tái sử dụng, cần đánh giá lại chất lượng theo yêu cầu sản phẩm thật. Việc đã có mã chạy không phải lý do đủ để giữ một kiến trúc hoặc giải pháp kém phù hợp.

## 3. Prototype: làm ý tưởng đủ cụ thể để quan sát

Prototype là biểu diễn có chủ đích của giải pháp dự kiến. Nó có thể là bản phác trên giấy, màn hình có thể bấm, mô hình vật lý, kịch bản dịch vụ hoặc một luồng có dữ liệu mô phỏng. Mục tiêu là làm rõ cách người dùng hiểu và tương tác với ý tưởng trước khi đầu tư vào những phần chưa cần thiết.

Với sản phẩm nhập hàng, prototype có thể cho chủ cửa hàng thực hiện nhiệm vụ: xem đề xuất, tìm lý do đề xuất và sửa số lượng đặt. Phần tính toán phía sau có thể chưa tồn tại.

### Chọn độ chi tiết theo câu hỏi

- Nếu còn tranh luận về cấu trúc thông tin, bản phác đơn giản thường đủ để phát hiện mục khó tìm hoặc thuật ngữ gây hiểu nhầm.
- Nếu cần quan sát thứ tự thao tác, dùng luồng tương tác đủ để người tham gia tự đi qua nhiệm vụ.
- Nếu cần kiểm tra cách giải thích một đề xuất, chuẩn bị nội dung và dữ liệu có ý nghĩa với bối cảnh của người dùng.
- Nếu cần đánh giá khả năng tiếp cận, một hình ảnh tĩnh không đủ cho các câu hỏi về thao tác bàn phím hoặc công nghệ hỗ trợ. Phải chọn nguyên mẫu có khả năng thể hiện đúng khía cạnh cần thử.

Độ giống sản phẩm thật càng cao chưa chắc càng tốt. Chỉ đầu tư chi tiết giúp thu được bằng chứng cho quyết định hiện tại. Một nguyên mẫu quá bóng bẩy có thể khiến nhóm ngại thay đổi và khiến người tham gia tưởng rằng quyết định thiết kế đã được chốt.

### Quan sát hành vi thay vì chỉ xin nhận xét

Câu hỏi “Anh/chị thấy màn hình này ổn không?” dễ nhận được lời khen xã giao. Một nhiệm vụ cụ thể có giá trị hơn:

> “Giả sử ngày mai cửa hàng có chương trình khuyến mãi. Hãy điều chỉnh đề xuất nhập hàng và giải thích anh/chị nghĩ điều gì sẽ xảy ra sau khi xác nhận.”

Có thể quan sát người dùng có hiểu “xác nhận” là lưu bản nháp hay gửi đơn thật, có tìm được cách sửa số lượng và có nhận ra giới hạn của dữ liệu hay không. Cần ghi riêng số lần hoàn thành độc lập, hoàn thành sau gợi ý và không hoàn thành. Hướng dẫn trực tiếp trong lúc thử có thể che mất lỗi thiết kế.

Thông báo rõ đây là nguyên mẫu, nhiệm vụ nào là mô phỏng và thao tác nào chưa tạo tác động thật. Không để người tham gia tưởng một đơn hàng, khoản thanh toán hoặc thay đổi dữ liệu đã được thực hiện nếu thực tế chưa có.

### Giới hạn bằng chứng

Prototype giúp kiểm tra sự rõ ràng, khả năng sử dụng và phản ứng với đề xuất. Nó có thể gợi ý rủi ro về giá trị, nhưng lời khen hoặc một nhiệm vụ hoàn thành trong buổi thử không chứng minh người dùng sẽ tự tìm đến, trả tiền hay duy trì thói quen sử dụng ngoài thực tế.

## 4. MVP: giao giá trị hẹp để học từ hành vi thật

MVP là phiên bản có phạm vi tối thiểu nhưng đủ để chuyển giao giá trị cốt lõi và kiểm chứng giả thuyết sản phẩm quan trọng với nhóm khách hàng mục tiêu. “Tối thiểu” không có nghĩa là ít màn hình nhất hoặc làm nhanh bằng mọi giá. Nó có nghĩa là không xây những phần chưa cần cho vòng học hỏi hiện tại.

Với sản phẩm nhập hàng, một MVP có thể phục vụ riêng cửa hàng có danh mục ổn định và dữ liệu bán hàng có thể xuất theo ngày. Chủ cửa hàng gửi tệp, nhận danh sách gợi ý cho các mặt hàng thường bán và quyết định đơn nhập. Nhóm sản phẩm có thể tổng hợp gợi ý bằng công cụ nội bộ và kiểm tra thủ công trước khi gửi.

Giá trị được giao là hỗ trợ một quyết định nhập hàng có thật, không phải một trải nghiệm giả lập. Người dùng vẫn giữ quyền quyết định; hệ thống chưa tự đặt hàng nếu nhóm chưa xây được cơ chế kiểm soát phù hợp.

### Phạm vi chức năng hẹp, chất lượng cốt lõi phải đủ

Có thể hoãn:

- Hỗ trợ mọi kiểu cửa hàng và mọi nguồn dữ liệu.
- Bảng điều khiển phân tích tùy biến.
- Tự động hóa toàn bộ việc tạo và gửi đề xuất.
- Các tùy chọn cá nhân hóa không liên quan đến giả thuyết.

Không nên cắt bỏ những phần cần để người dùng nhận giá trị một cách an toàn và hiểu đúng:

- Sự đúng đắn của dữ liệu dùng để đưa ra đề xuất.
- Giải thích giới hạn và cơ chế sửa sai.
- Quyền truy cập, xử lý dữ liệu phù hợp và sự đồng ý cần thiết.
- Kênh hỗ trợ khi quy trình bị gián đoạn.
- Đo lường được hành vi chính mà nhóm cần học.

Một MVP liên quan đến quyết định có rủi ro cao phải đáp ứng yêu cầu tương ứng của lĩnh vực đó. Gắn nhãn “thử nghiệm” không loại bỏ nghĩa vụ với người dùng.

### Thủ công phía sau vẫn có thể là MVP

Nếu nhân sự trực tiếp cung cấp dịch vụ và người dùng biết cách dịch vụ được thực hiện, nhóm thường gọi đó là cách thử kiểu **concierge**. Nếu phần thao tác được nhóm hỗ trợ phía sau một giao diện, đôi khi gọi là **Wizard of Oz**. Các tên này mô tả cách giao giá trị, không thay thế nghĩa vụ minh bạch về những yếu tố có thể ảnh hưởng đến quyết định tham gia, dữ liệu hoặc rủi ro của người dùng.

Làm thủ công giúp tránh đầu tư tự động hóa quá sớm, nhưng cần ghi lại công sức vận hành. Kết quả khi có chuyên gia theo sát từng khách hàng không thể được dùng nguyên vẹn để dự báo trải nghiệm của sản phẩm tự phục vụ.

### MVP cần một giả thuyết có thể bị bác bỏ

Ví dụ:

> Với cửa hàng thuộc phân khúc đã chọn, danh sách gợi ý nhập hàng sẽ được dùng trong ít nhất ba trên bốn chu kỳ đặt hàng và một phần khách hàng chấp nhận tiếp tục dùng với mức phí thử đã công bố.

Cần định nghĩa “được dùng” bằng hành vi có bằng chứng. Chỉ mở tin nhắn khác với dùng đề xuất để điều chỉnh một đơn nhập. Cũng cần ghi nhận trường hợp không dùng: hàng không đúng nhu cầu, gợi ý đến muộn, số lượng thiếu tin cậy hay quy trình hiện tại đã đủ tốt.

Bằng chứng về sử dụng lặp lại, trả tiền hoặc kết quả công việc phải được đọc cùng phân khúc, cách tuyển người dùng, mức hỗ trợ và thời gian theo dõi. Một MVP có tín hiệu tốt là lý do học tiếp hoặc đầu tư bước kế tiếp; nó chưa tự xác nhận độ phù hợp sản phẩm với thị trường ở quy mô rộng.

## 5. Pilot: đưa giải pháp vào thực tế có kiểm soát

Pilot là triển khai thí điểm trong phạm vi giới hạn, chẳng hạn một nhóm khách hàng, một chi nhánh, một khu vực hoặc một quy trình. Mục tiêu là học trong điều kiện vận hành thật nhưng giữ mức phơi nhiễm rủi ro có thể quản lý.

Một pilot có thể kiểm tra đồng thời giá trị sử dụng và khả năng vận hành. Khi giá trị cốt lõi đã có bằng chứng trước đó, pilot thường tập trung hơn vào việc đưa giải pháp vào quy trình thực: đào tạo, dữ liệu, hỗ trợ, quyền hạn, thời gian phản hồi và chi phí phục vụ.

### Một pilot cần nhiều hơn việc “mở cho ít người”

Trước khi bắt đầu, nên xác định:

- **Phạm vi:** ai tham gia, tác vụ nào nằm trong và ngoài thử nghiệm, thời lượng và số chu kỳ công việc cần quan sát.
- **Điều kiện vào:** dữ liệu tối thiểu, người phụ trách tại đơn vị, khả năng thực hiện quy trình và chấp thuận tham gia.
- **Trách nhiệm:** ai theo dõi, ai hỗ trợ, ai có quyền dừng và ai quyết định mở rộng.
- **Chỉ số:** kết quả người dùng, mức sử dụng, lỗi vận hành và công sức phục vụ.
- **Giới hạn bảo vệ:** sự cố nào cần dừng ngay, dữ liệu nào không được thu, tác động nào không được phép tự động tạo ra.
- **Phương án thoát:** quay lại cách làm cũ thế nào, xử lý dữ liệu ra sao, thông báo kết thúc bằng cách nào.
- **Điều kiện ra:** mở rộng, gia hạn có lý do cụ thể, thay đổi giải pháp hoặc dừng.

Thời hạn giúp tránh một pilot kéo dài vô tận chỉ vì chưa ai thống nhất “đủ bằng chứng” là gì. Tuy nhiên, không nên kết thúc sớm đến mức chưa đi qua một chu kỳ công việc có ý nghĩa.

### Nhận diện thiên lệch của pilot

Khách hàng tình nguyện đầu tiên thường có động lực cao hoặc quan hệ gần với nhóm. Họ có thể được đào tạo kỹ và nhận hỗ trợ nhanh hơn mức phục vụ dự kiến sau này. Vì vậy, một pilot ít lỗi chưa chứng minh rằng mọi phân khúc có thể triển khai tương tự.

Nếu chi nhánh thử nghiệm có nhân sự giỏi, dữ liệu sạch và lượng giao dịch thấp, báo cáo phải ghi rõ các điều kiện đó. Pilot tiếp theo nên nhắm vào phần bất định còn lại, thay vì chỉ lặp lại ở môi trường thuận lợi để tạo thêm kết quả đẹp.

## 6. Bảng đối chiếu để chọn đúng hình thức

Các đặc điểm dưới đây là xu hướng thiết kế, không phải quy tắc tuyệt đối.

| Tiêu chí | POC | Prototype | MVP | Pilot |
|---|---|---|---|---|
| Điểm cần học chính | Khả thi của một cách tiếp cận | Cách người dùng hiểu và tương tác | Giá trị và hành vi trong sử dụng thật | Điều kiện triển khai, hiệu quả và vận hành trong phạm vi kiểm soát |
| Người tham gia điển hình | Nhóm chuyên môn, đôi khi có đối tác hoặc người dùng cung cấp đầu vào | Người đại diện cho nhóm người dùng mục tiêu | Người dùng hoặc khách hàng mục tiêu thực | Đơn vị, nhóm người dùng hoặc thị trường được chọn |
| Dữ liệu | Có thể là dữ liệu tổng hợp hoặc mẫu thực được phép dùng | Có thể mô phỏng nếu đủ sát nhiệm vụ | Đủ thực để giao giá trị và đo giả thuyết | Gắn với quy trình thực trong phạm vi pilot |
| Giá trị vận hành cho khách hàng | Thường chưa phải mục tiêu | Thường được mô phỏng | Cần có trong cách dùng của bài này | Có, nếu pilot đang thử quy trình sử dụng thật |
| Độ hoàn thiện | Đủ cho điểm cần chứng minh | Đủ cho khía cạnh cần quan sát | Đủ tin cậy cho phạm vi giá trị đã cam kết | Đủ để vận hành có kiểm soát và xử lý sự cố |
| Quyết định tiếp theo | Giữ, thay hoặc bỏ cách tiếp cận | Sửa thiết kế hoặc giả thuyết giải pháp | Tiếp tục, thu hẹp, đổi hướng hoặc đầu tư thêm | Mở rộng, sửa điều kiện triển khai, gia hạn có mục tiêu hoặc dừng |
| Kết luận dễ bị suy diễn | “Làm được” thành “nên làm” | “Dễ dùng” thành “có nhu cầu” | “Có người dùng đầu tiên” thành “đã phù hợp thị trường” | “Chạy tốt ở một nơi” thành “mở rộng ở đâu cũng được” |

### Các dấu hiệu không đủ để phân loại

- **Có mã chạy:** có thể xuất hiện trong cả bốn loại.
- **Ít tính năng:** không tự tạo thành MVP nếu chưa có giá trị cốt lõi hoặc câu hỏi học hỏi.
- **Ít người dùng:** có thể là pilot, MVP, beta hoặc một sản phẩm chưa thu hút được người dùng.
- **Giao diện đẹp:** có thể chỉ là prototype.
- **Miễn phí:** không xác định loại thử nghiệm. Miễn phí cũng làm yếu bằng chứng về sẵn sàng trả tiền nếu đó là giả thuyết cần kiểm chứng.
- **Tên gọi alpha hoặc beta:** thường thể hiện giai đoạn hoặc cách phát hành theo quy ước của nhóm, không tự cho biết rủi ro nào đang được kiểm chứng.

### Sơ đồ chọn thử nghiệm theo khoảng trống bằng chứng

```mermaid
flowchart TD
    A["Nêu quyết định cần đưa ra"] --> B["Chọn giả định rủi ro nhất"]
    B --> C{"Cần biết điều gì trước?"}
    C -->|"Cách tiếp cận có làm được?"| D["POC: thử điểm khả thi"]
    C -->|"Người dùng hiểu và thao tác được?"| E["Prototype: quan sát nhiệm vụ"]
    C -->|"Giá trị có được dùng thực sự?"| F["MVP: giao giá trị hẹp"]
    C -->|"Vận hành thực tế trước mở rộng?"| G["Pilot: giới hạn triển khai"]
    D --> H["Đặt tiêu chí, phạm vi và giới hạn bảo vệ"]
    E --> H
    F --> H
    G --> H
    H --> I["Chạy thử và ghi bằng chứng cùng ngoại lệ"]
    I --> J{"Bằng chứng đủ cho quyết định?"}
    J -->|"Đủ"| K["Tiếp tục, thay đổi hoặc dừng theo tiêu chí"]
    J -->|"Chưa đủ"| B
```

Sơ đồ không bắt nhóm đi qua đủ bốn nhánh. Khi chọn MVP rồi giới hạn triển khai ở vài cửa hàng, nhóm có thể vừa thử giá trị vừa chạy pilot, nhưng phải báo cáo hai câu hỏi và hai bộ tiêu chí riêng. Vòng lặp chỉ có ý nghĩa khi nêu được bằng chứng còn thiếu, không phải để gia hạn mãi một thử nghiệm không đạt.

## 7. Sản phẩm mẫu: hồ sơ kiểm chứng dịch vụ nhập hàng

Toàn bộ dữ kiện và ngưỡng trong phần này là **tình huống học tập giả định**, không phải chuẩn ngành hoặc kết quả nghiên cứu. Các hoạt động có liên hệ với cùng một ý tưởng sản phẩm nhưng không cộng gộp số người hay số quan sát giữa các hoạt động để suy ra một tỷ lệ chung.

### 7.1. Bối cảnh và giả định cần tách

Nhóm chọn phân khúc ban đầu là cửa hàng nhỏ có người chủ trực tiếp đặt hàng hằng tuần và có thể xuất dữ liệu bán hàng. Đề xuất giá trị là giảm công sức chuẩn bị đơn nhập và giảm khả năng bỏ sót mặt hàng cần bổ sung.

Bốn bất định khác nhau:

1. Có đọc và chuẩn hóa được dữ liệu đầu vào với công sức chấp nhận được không?
2. Người chủ có hiểu đề xuất và sửa được trước khi quyết định không?
3. Họ có thực sự sử dụng đề xuất qua nhiều chu kỳ, và có coi dịch vụ đủ giá trị để tiếp tục trả phí không?
4. Nhóm có giao dịch vụ đúng nhịp đặt hàng với chi phí hỗ trợ phù hợp không?

Nếu dữ liệu hoàn toàn chưa rõ khả năng xử lý, POC có thể đi trước. Nếu đã biết làm được nhưng còn mơ hồ về quy trình quyết định của chủ cửa hàng, quan sát công việc và prototype có thể cần làm trước. Thứ tự phụ thuộc vào bất định, không phụ thuộc một sơ đồ giai đoạn cố định.

### 7.2. POC cho dữ liệu đầu vào

**Câu hỏi:** Cách xử lý hiện tại có đọc đúng mã hàng và số lượng bán từ các tệp đã chọn không?

**Thiết kế giả định:** Ba định dạng tệp, tổng cộng 300 dòng đã được lập kết quả chuẩn để đối chiếu. Tiêu chí là ít nhất 294 dòng đúng cả mã hàng và số lượng; các dòng thiếu thông tin phải bị chặn để kiểm tra, không được âm thầm tạo dữ liệu sai.

**Kết quả giả định:** Có 296/300 dòng đúng, đạt khoảng 98,7%; bốn dòng còn lại được chặn và đưa vào danh sách xử lý thủ công. Tiêu chí của POC được đáp ứng trong phạm vi mẫu này.

**Quyết định hợp lý:** Tiếp tục với các định dạng đã thử và ghi rõ cần xử lý các ngoại lệ. Chưa kết luận được khả năng tích hợp mọi nguồn dữ liệu, độ tin cậy trên tải lớn hoặc nhu cầu mua của cửa hàng.

### 7.3. Prototype cho quyết định xác nhận

**Câu hỏi:** Chủ cửa hàng có hiểu rằng đề xuất cần được rà soát trước khi dùng để nhập hàng không?

**Thiết kế giả định:** Năm người đại diện cho phân khúc thực hiện nhiệm vụ sửa số lượng và lưu một danh sách. Nhóm quan sát thao tác và yêu cầu họ giải thích điều sẽ xảy ra sau khi xác nhận. Không có đơn thật được gửi.

**Kết quả giả định:** Ba người hoàn thành không cần gợi ý; hai người tưởng nút xác nhận sẽ tự gửi đơn cho nhà cung cấp.

**Quyết định hợp lý:** Sửa nhãn, nội dung xác nhận và cách hiển thị trạng thái trước khi kiểm tra lại. Mẫu quan sát nhỏ này phát hiện một vấn đề đáng xử lý, không dùng để ước lượng chính xác tỷ lệ hiểu nhầm của toàn thị trường.

### 7.4. MVP cho giá trị sử dụng và cam kết tiếp tục

**Câu hỏi:** Đề xuất nhập hàng có trở thành một phần trong công việc thật và tạo lý do tiếp tục dùng không?

**Thiết kế giả định:** Tám cửa hàng tham gia bốn chu kỳ đặt hàng hằng tuần. Nhóm công bố trước phí tiếp tục sau thời gian thử là 300.000 đồng/cửa hàng/tháng. Mỗi chu kỳ, nhóm gửi đề xuất có kiểm tra thủ công; cửa hàng tự rà soát và tự đặt hàng.

Định nghĩa trước:

- Một cửa hàng được tính là **dùng lặp lại** nếu có xác nhận đã dùng đề xuất để rà soát hoặc thay đổi đơn nhập trong ít nhất ba trên bốn chu kỳ.
- **Chấp nhận phí** được tính bằng thanh toán kỳ tiếp theo, không phải câu trả lời “có thể sẽ mua”.
- Ngưỡng để đầu tư vòng tiếp theo là ít nhất năm trên tám cửa hàng dùng lặp lại và ít nhất bốn trên tám cửa hàng thanh toán kỳ tiếp theo.

**Kết quả giả định:** Sáu trên tám cửa hàng dùng lặp lại; bốn trên tám cửa hàng thanh toán kỳ tiếp theo. Nhóm đạt ngưỡng nội bộ đã đặt.

**Quyết định hợp lý:** Có cơ sở tiếp tục học trong phân khúc này. Cần xem lý do hai cửa hàng ít dùng, công sức tạo đề xuất và việc tiếp tục sử dụng sau giai đoạn đầu. Không coi tỷ lệ 6/8 hay 4/8 là dự báo thị trường: mẫu nhỏ, được chọn lọc và nhận hỗ trợ thủ công.

### 7.5. Pilot cho độ tin cậy vận hành

Ở vòng sau, nhóm chọn ba cửa hàng để thử quy trình giao đề xuất ổn định hơn trong sáu tuần. Đây là một pilot riêng với 18 lượt giao đề xuất theo lịch. Nó có thể tiếp tục sử dụng phiên bản MVP; không phải một nhãn thay thế cho MVP.

**Điều kiện giả định:** Ít nhất 17/18 lượt đến đúng hạn đã thống nhất; không phát sinh sự cố nghiêm trọng về dữ liệu; thời gian hỗ trợ có trung vị không quá 20 phút/cửa hàng/tuần. Nhóm đồng thời theo dõi giá trị sử dụng để tránh tối ưu vận hành cho một dịch vụ không còn hữu ích.

Một lỗi dữ liệu có nguy cơ dẫn đến đề xuất sai phải được chặn, thông báo và xử lý theo quy tắc dừng đã thống nhất; không chờ hết sáu tuần mới phản ứng.

**Kết quả giả định:** 17/18 lượt đúng hạn, không ghi nhận sự cố nghiêm trọng, nhưng trung vị hỗ trợ là 35 phút/cửa hàng/tuần. Pilot chưa đạt điều kiện mở rộng vì vượt giới hạn công sức phục vụ.

**Quyết định hợp lý:** Tìm nguồn gây hỗ trợ, sửa quy trình nhập dữ liệu hoặc hướng dẫn, rồi thử lại phần còn bất định. Không mở rộng chỉ vì chỉ số đúng hạn đã đạt.

### 7.6. Đầu ra hoàn chỉnh: biên bản quyết định sau bốn hoạt động

Biên bản dưới đây đã điền từ các dữ kiện giả định ở 7.2–7.5, không bổ sung một mẫu khách hàng khác. Nó là sản phẩm bàn giao cho người quyết định đầu tư, thay vì một nhãn chung như “MVP đã thành công”.

| Thành phần hồ sơ | Nội dung đã chốt |
|---|---|
| Quyết định cần hỗ trợ | Có mở rộng dịch vụ nhập hàng ngoài phạm vi pilot hiện tại không? |
| Phân khúc và giá trị | Chủ cửa hàng nhỏ đặt hàng hằng tuần, xuất được dữ liệu bán hàng; nhận đề xuất để tự rà soát và tự đặt hàng |
| Hình thức đã dùng | POC cho đọc tệp; prototype cho hiểu thao tác; MVP có kiểm tra thủ công cho giá trị; pilot riêng cho vận hành |
| Phạm vi được giữ | Ba định dạng đã thử; người chủ quyết định đơn; không tự gửi đơn hoặc mở sang mọi nguồn dữ liệu |
| Kết luận hiện tại | Tiếp tục học trong phân khúc đã chọn nhưng **chưa mở rộng**, vì công sức hỗ trợ pilot vượt ngưỡng |
| Việc tiếp theo | Nhóm vận hành phân loại nguyên nhân hỗ trợ; nhóm sản phẩm và kỹ thuật sửa điểm gây can thiệp rồi tổ chức một vòng đo vận hành mới |
| Trách nhiệm và thời điểm | Người phụ trách sản phẩm chốt quyết định sau báo cáo sáu tuần; người phụ trách vận hành có quyền tạm dừng gửi đề xuất khi phát hiện rủi ro dữ liệu |
| Bằng chứng còn thiếu | Chi phí hỗ trợ sau sửa quy trình, dùng lặp lại sau giai đoạn đầu và khả năng phục vụ khách ngoài nhóm được chọn |
| Giới hạn kết luận | Chưa có bằng chứng PMF ở quy mô rộng; không cộng mẫu POC, prototype, MVP và pilot thành một tỷ lệ thành công |

**Bộ quy tắc nghiệm thu đã áp dụng:** Các điều kiện trong cùng một hàng là điều kiện đồng thời, không lấy kết quả tốt bù cho điều kiện bị trượt.

| Quy tắc | Given — Điều kiện đã biết | When — Khi đối chiếu kết quả | Then — Quyết định và ràng buộc |
|---|---|---|---|
| POC | 300 dòng chuẩn, cần ít nhất 294 dòng đúng; dòng thiếu thông tin phải bị chặn | 296 dòng đúng, bốn dòng còn lại được chặn | Cho phép tiếp tục với ba định dạng đã thử; giữ xử lý ngoại lệ, chưa suy ra nhu cầu mua |
| Prototype | Nhiệm vụ mô phỏng không gửi đơn thật | Hai trong năm người tưởng xác nhận là gửi đơn | Sửa nhãn và trạng thái, kiểm tra lại cách hiểu trước khi dùng luồng đó để giao giá trị thật |
| MVP | Tám cửa hàng, bốn chu kỳ; cần ít nhất năm cửa hàng dùng từ ba chu kỳ và bốn cửa hàng thanh toán kỳ sau | Sáu cửa hàng dùng lặp lại và bốn cửa hàng thanh toán | Đủ điều kiện đầu tư vòng học tiếp; không gọi đây là xác nhận PMF |
| Pilot | Ba cửa hàng, sáu tuần; cần ít nhất 17/18 lượt đúng hạn, không sự cố dữ liệu nghiêm trọng và trung vị hỗ trợ không quá 20 phút/cửa hàng/tuần | Đạt 17/18 và không sự cố nghiêm trọng nhưng hỗ trợ 35 phút/cửa hàng/tuần | Chưa mở rộng; sửa nút thắt hỗ trợ rồi đo lại theo kế hoạch mới được thống nhất trước khi chạy |

### 7.7. Vì sao thiết kế này và xử lý trường hợp biên

Ba lựa chọn thiết kế quan trọng:

1. **Tách bốn câu hỏi thay vì một điểm thành công tổng hợp.** Nhờ đó kết quả đọc tệp tốt không che việc người dùng hiểu sai thao tác, và tín hiệu giá trị không che chi phí phục vụ cao.
2. **Gắn mẫu số với đơn vị quan sát.** POC dùng dòng dữ liệu; prototype dùng người làm nhiệm vụ; MVP dùng cửa hàng qua nhiều chu kỳ; pilot dùng lượt giao và phút hỗ trợ. Giữ riêng các đơn vị này ngăn báo cáo một tỷ lệ nghe đẹp nhưng không có nghĩa.
3. **Dùng cổng mở rộng gồm cả giá trị, vận hành và bảo vệ.** Đúng hạn không đủ nếu phải hỗ trợ quá nhiều hoặc dữ liệu có thể gây quyết định nhập hàng sai. Phần thủ công được giữ để học, nhưng phải được ghi công sức thay vì coi là miễn phí.

**Ngoại lệ — tệp đến sát giờ giao nhưng thiếu mã hàng:** Không âm thầm đoán mã để giữ thành tích đúng hạn. Nhân sự vận hành chặn đề xuất bị ảnh hưởng, báo cho chủ cửa hàng và đề nghị dùng quy trình nhập hàng cũ do họ tự kiểm soát; chỉ gửi lại sau khi dữ liệu được xác minh. Nếu quá hạn, lượt đó vẫn nằm trong mẫu số 18 lượt và được ghi là trễ; nếu mức độ đạt tiêu chí sự cố nghiêm trọng đã thống nhất thì tạm dừng pilot để rà soát, không đợi hết sáu tuần. Quy tắc này giữ cả an toàn quyết định lẫn tính trung thực của phép đo.

## 8. Biến phân biệt khái niệm thành quyết định sản phẩm

### 8.1. Bắt đầu bằng giả định, không bắt đầu bằng danh sách tính năng

Một trình tự làm việc thực dụng:

1. **Nêu quyết định sắp phải đưa ra.** Ví dụ: có nên đầu tư tự động hóa khâu tổng hợp đề xuất không?
2. **Liệt kê điều phải đúng để quyết định đó hợp lý.** Người dùng có công việc cần giải quyết, dữ liệu đủ tốt, đề xuất tạo giá trị và chi phí phục vụ có đường cải thiện.
3. **Chọn giả định có mức bất định và tác động cao.** Không nhất thiết chọn điều dễ đo nhất.
4. **Chọn hình thức kiểm chứng nhỏ nhất nhưng đủ thật.** POC cho tính khả thi; prototype cho tương tác; MVP cho giá trị thực; pilot cho điều kiện triển khai có kiểm soát.
5. **Đặt bằng chứng và ngưỡng quyết định trước.** Xác định cả tín hiệu thuận lợi, bất lợi và trường hợp chưa đủ dữ liệu.
6. **Chốt hành động sau kết quả.** Tiếp tục, thay giải pháp, thu hẹp phân khúc, thử thêm có lý do hoặc dừng.

“Nhỏ nhất” phải được hiểu theo tổng công sức và rủi ro để thu được bằng chứng, không chỉ theo thời gian viết mã. Một nguyên mẫu rẻ nhưng không trả lời đúng câu hỏi có thể làm nhóm lãng phí hơn một thử nghiệm thực tế được chuẩn bị kỹ.

### 8.2. Phiếu kiểm chứng dùng chung

```text
Quyết định cần hỗ trợ:
Nhóm người dùng và công việc đang xét:
Giả định rủi ro nhất:
Bằng chứng hiện có và khoảng trống:
Hình thức chọn: POC / prototype / MVP / pilot / kết hợp có lý do
Vì sao hình thức này trả lời được câu hỏi:
Phạm vi làm và phần chủ động chưa làm:
Người tham gia, dữ liệu và điều kiện thử:
Hành vi hoặc kết quả sẽ quan sát:
Cách đo, mẫu số, thời lượng hoặc số chu kỳ:
Ngưỡng tiếp tục / thay đổi / dừng:
Giới hạn bảo vệ, người có quyền dừng và cách quay lại:
Công sức vận hành cần ghi nhận:
Điều kết quả không cho phép kết luận:
Chủ sở hữu và thời điểm ra quyết định:
```

Phiếu này giúp người thiết kế, kỹ thuật, vận hành và kinh doanh cùng hiểu “xong” nghĩa là có bằng chứng gì. Nó cũng ngăn việc sửa tiêu chí sau khi đã thấy kết quả để giữ lại một ý tưởng yêu thích.

### 8.3. Kết nối với ưu tiên và lộ trình

Lộ trình giai đoạn chưa chắc chắn nên thể hiện các mốc học hỏi và điều kiện đầu tư. Ví dụ:

- Chỉ đầu tư vào kết nối dữ liệu tự động sau khi biết nguồn dữ liệu đủ dùng và có tín hiệu sử dụng lặp lại.
- Chỉ mở rộng số cửa hàng khi pilot đạt giới hạn hỗ trợ và độ tin cậy đã đặt.
- Chỉ thêm phân khúc có quy trình khác sau khi xác định phần nào của giá trị cốt lõi còn giữ được.

Một tính năng phục vụ demo đẹp nhưng không giảm bất định quan trọng có thể đứng sau một cơ chế ghi nhận lỗi dữ liệu ít bắt mắt. Ngược lại, khi trải nghiệm khó hiểu là nguyên nhân cản trở thử nghiệm giá trị, cải thiện luồng thao tác là công việc ưu tiên chứ không chỉ là “làm đẹp”.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Gọi một bản cắt bớt tùy ý là MVP | Người dùng không nhận được giá trị trọn vẹn, kết quả âm khó diễn giải | Chọn một công việc hẹp có thể hoàn thành; cắt phạm vi ngoài công việc đó |
| Dùng POC để thuyết phục rằng có nhu cầu | Đầu tư xây dựng trước khi hiểu vấn đề | Tách kết luận về khả thi khỏi giả thuyết giá trị; bổ sung quan sát hoặc thử sử dụng thật |
| Lấy lời khen prototype làm bằng chứng mua | Đánh đồng thái độ trong buổi thử với hành vi có đánh đổi | Đo hành vi đúng với giả thuyết ở bước tiếp theo, chẳng hạn dùng lặp lại hoặc thanh toán thực |
| Đòi prototype có hệ thống phía sau hoàn chỉnh | Tốn thời gian trước khi biết luồng có hợp lý không | Chỉ hiện thực phần cần để quan sát đáng tin cậy |
| Không tính nhân sự hỗ trợ MVP | Đánh giá quá lạc quan chi phí và khả năng mở rộng | Ghi thời gian, loại can thiệp và tác động của hỗ trợ đến kết quả |
| Pilot không có ngày đánh giá và điều kiện ra | Thí điểm kéo dài, không dẫn đến quyết định | Thỏa thuận trước chu kỳ quan sát, ngưỡng và người quyết định |
| Cho nhiều khách hàng vào để che lỗi vận hành | Tăng tác động của sự cố mà chưa tăng hiểu biết tương ứng | Sửa nút thắt, giữ giới hạn và chỉ mở rộng theo điều kiện đã định |
| Gộp mọi kết quả thành một tỷ lệ “thành công” | Mất dấu rủi ro nào đã được xử lý và rủi ro nào còn mở | Báo cáo riêng theo câu hỏi, mẫu, điều kiện và giới hạn kết luận |

## Bài thực hành

Bốn bài dưới đây là **bốn tình huống độc lập**, đều dùng dữ kiện học tập giả định. Không cộng số người, đội hoặc lượt quan sát giữa các bài. Làm lần lượt từ phân loại cơ bản đến xử lý biên và thiết kế quyết định tổng hợp.

### Bài 1. Kiểm tra khả thi của bộ lập lịch

**Đầu vào:** Nhóm chưa biết có tạo được lịch thỏa ca làm, khu vực và kỹ năng hay không. Bộ kiểm tra có 200 công việc trong bảy ngày cho 40 nhân viên. Nhóm thống nhất trước hai điều kiện: không vi phạm ràng buộc bắt buộc và thời gian xử lý không quá 10 giây trên môi trường thử đã chọn. Kết quả không vi phạm ràng buộc nhưng mất 12 giây.

**Đầu ra yêu cầu:** Chọn hình thức kiểm chứng; lập bảng hai tiêu chí và kết quả đạt/trượt; viết quyết định tiếp theo trong hai câu, kèm một điều kết quả chưa chứng minh. Không yêu cầu xây thuật toán.

### Bài 2. Xử lý hiểu nhầm trên màn hình mẫu

**Đầu vào:** Sáu người điều phối thử kéo một công việc sang ngày khác trên màn hình mẫu; hệ thống không gửi thông báo thật. Ba người hoàn thành đúng và giải thích đúng mà không cần gợi ý; một người chỉ hiểu đúng sau khi được hướng dẫn; hai người nghĩ thao tác kéo đã thông báo cho khách. Nhóm đặt mục tiêu trước vòng thử kế tiếp: cả sáu người đều tự phân biệt được lưu lịch và gửi thông báo trong nhiệm vụ kiểm tra, không cần người điều phối buổi thử giải thích.

**Đầu ra yêu cầu:** Chọn hình thức; báo cáo tách ba nhóm quan sát; đề xuất hai thay đổi về nhãn/trạng thái/xác nhận và một cách kiểm tra lại không dẫn dắt. Nêu vì sao mục tiêu kiểm tra nhỏ này không phải bằng chứng về tỷ lệ chuyển đổi toàn thị trường.

### Bài 3. Giao giá trị thật bằng quy trình thủ công

**Đầu vào:** Chưa có bằng chứng đội dịch vụ sẽ thay cách lập lịch hiện tại. Sáu đội tham gia bốn chu kỳ tuần; họ nhận lịch do nhóm sản phẩm hỗ trợ tạo bằng tay rồi tự phê duyệt để dùng thật. Số chu kỳ dùng lịch của từng đội lần lượt là 4, 3, 3, 2, 1, 0. Phí tiếp tục được công bố là 400.000 đồng/đội/tháng và ba đội đã thanh toán kỳ sau. Ngưỡng đầu tư tiếp đã chốt: ít nhất bốn trong sáu đội dùng lịch từ ba chu kỳ trở lên **và** ít nhất ba trong sáu đội thanh toán.

**Đầu ra yêu cầu:** Chọn hình thức; tính số đội dùng lặp lại và số đội thanh toán; kết luận đạt hay trượt từng cổng và quyết định chung. Liệt kê hai việc có thể làm thủ công, hai phần không được cắt bỏ và một giới hạn khi suy ra khả năng mở rộng.

### Bài 4. Lập phương án thí điểm cho chi nhánh mới

**Đầu vào:** Công cụ lập lịch đã có tín hiệu tạo giá trị ở nhóm đầu tiên. Chi nhánh mới có ba đội, chạy bốn tuần với 12 lượt giao lịch theo kế hoạch. Điều kiện mở rộng gồm ít nhất 11/12 lượt đúng hạn, không có lịch đã phát hành vi phạm kỹ năng bắt buộc và trung vị hỗ trợ không quá 25 phút/đội/tuần. Kết quả là 11/12 lượt đúng hạn, trung vị hỗ trợ 40 phút/đội/tuần; một lịch đã phát hành phân công người thiếu kỹ năng bắt buộc, được điều phối viên phát hiện trước khi thực hiện. Quy trình cũ vẫn sẵn sàng để dùng lại.

**Đầu ra yêu cầu:** Lập phiếu quyết định gồm phạm vi, hình thức, kết quả từng cổng, quyết định mở rộng hay dừng, người có quyền dừng, cách quay lại và điều kiện thử lại. Giải thích vì sao việc phát hiện trước khi thực hiện không làm cho cổng chất lượng tự động thành đạt. Không tự đổi ngưỡng sau khi thấy số liệu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chọn **POC**, vì bất định là khả năng tạo lịch trong điều kiện đã nêu, không phải sự sẵn lòng dùng lịch.

| Tiêu chí | Kết quả | Đối chiếu |
|---|---|---|
| Không vi phạm ràng buộc bắt buộc | Không có vi phạm | Đạt |
| Xử lý không quá 10 giây | 12 giây | Trượt |

POC chưa đạt toàn bộ điều kiện; cần tìm nguyên nhân hoặc thay cách tiếp cận rồi thử lại trên bộ kiểm tra đã xác định. Chưa được kết luận người điều phối sẽ đổi quy trình hoặc trả tiền, vì không có hành vi sử dụng thật trong phép thử này.

**Bài 2.** Chọn **prototype**. Báo cáo riêng: 3/6 hoàn thành và hiểu đúng độc lập, 1/6 cần hướng dẫn, 2/6 hiểu nhầm gửi thông báo. Không cộng người cần hướng dẫn vào nhóm hoàn thành độc lập vì như vậy che lỗi trải nghiệm.

Có thể dùng hai hành động “Lưu lịch nội bộ” và “Xem trước và gửi thông báo”, đồng thời hiển thị trạng thái “Đã lưu, chưa thông báo khách hàng” sau khi kéo. Ở vòng kiểm tra lại, giao nhiệm vụ đổi ngày và hỏi mở “Theo anh/chị, khách hàng hiện biết gì về thay đổi này?” trước khi giải thích; ghi riêng thao tác và dự đoán của từng người. Sáu người cùng hiểu đúng chỉ đạt mục tiêu của vòng kiểm tra trong điều kiện đó, không ước lượng đáng tin tỷ lệ chuyển đổi thị trường vì mẫu nhỏ và không có quyết định mua thật.

**Bài 3.** Chọn **MVP**, vì người dùng nhận lịch dùng được trong công việc thật dù khâu tạo lịch còn thủ công. Có 3/6 đội dùng từ ba chu kỳ trở lên, thấp hơn cổng 4/6; có 3/6 đội thanh toán, đạt cổng 3/6. Cần đạt cả hai nên chưa đạt điều kiện đầu tư tiếp đã đặt; tìm nguyên nhân ít dùng, sửa giả thuyết hoặc thu hẹp phân khúc rồi chốt vòng thử mới, không tự hạ cổng xuống 3/6.

Nhận và chuẩn hóa đầu vào, cùng soạn lịch đề xuất có thể làm bằng tay. Không cắt kiểm tra ràng buộc quan trọng hoặc phê duyệt của người có quyền; xử lý dữ liệu và thông báo rõ trách nhiệm vẫn phải phù hợp. Ghi thời gian hỗ trợ từng đội vì ba đội thanh toán không chứng minh mô hình tự phục vụ có lãi hoặc vận hành được ở quy mô lớn.

**Bài 4.** Phiếu phù hợp có thể là:

| Trường | Nội dung gợi ý |
|---|---|
| Phạm vi và hình thức | Pilot ở một chi nhánh, ba đội, bốn tuần; không thêm chi nhánh hoặc giao việc tự động ngoài quy trình phê duyệt |
| Cổng đúng hạn | 11/12, đạt điều kiện này |
| Cổng chất lượng | Có một lịch đã phát hành vi phạm kỹ năng bắt buộc, trượt dù chưa thực hiện |
| Cổng hỗ trợ | 40 phút/đội/tuần lớn hơn 25, trượt |
| Quyết định | Không mở rộng; tạm dừng phát hành bằng quy trình thử để xử lý rủi ro chất lượng |
| Người có quyền dừng | Trưởng vận hành chi nhánh được chỉ định trước; người phụ trách sản phẩm chịu trách nhiệm trình quyết định thử lại |
| Quay lại | Thu hồi/đánh dấu lịch lỗi, báo các điều phối viên bị ảnh hưởng, chuyển sang lập và phê duyệt lịch theo quy trình cũ |
| Điều kiện thử lại | Xác minh nguyên nhân, bổ sung kiểm tra chặn lịch thiếu kỹ năng và sửa nút thắt hỗ trợ; duyệt phạm vi, tiêu chí và chu kỳ mới trước khi chạy lại |

Phát hiện sớm giảm tác động nhưng không xóa sự kiện đã phát hành lịch sai; cổng đặt cho lịch đã phát hành chứ không chỉ cho sự cố đã gây thiệt hại. Đúng hạn không được bù cho chất lượng và hỗ trợ bị trượt, vì chúng kiểm soát những rủi ro khác nhau.

Không có ngưỡng tỷ lệ hay thời gian chung cho mọi sản phẩm. Một đáp án tốt giải thích vì sao bằng chứng đủ cho quyết định hiện tại và giữ đúng các ngưỡng đã cho trong từng bài.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tích hợp chạy được trong POC chưa đủ để quyết định xây toàn bộ sản phẩm?
2. Một MVP có thể đồng thời là một pilot không? Hai tên đó mô tả hai khía cạnh nào?
3. Khi nào một landing page thu đăng ký chưa phải MVP theo định nghĩa dùng trong bài, dù nó vẫn là thử nghiệm hữu ích?
4. Tại sao nguyên mẫu có mã chạy vẫn không được chép thẳng vào sản phẩm thật chỉ vì người dùng thử thành công?
5. Điều gì bị mất khi nhóm gộp người hoàn thành nhiệm vụ sau gợi ý với người hoàn thành độc lập?
6. Nếu tất cả khách hàng pilot đều tình nguyện, có dữ liệu sạch và được chuyên gia theo sát, cần hạn chế kết luận mở rộng như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. POC chỉ giảm bất định về cách tiếp cận trong điều kiện thử. Quyết định đầu tư sản phẩm còn cần bằng chứng về vấn đề, giá trị, hành vi thực và điều kiện vận hành; khả thi không đồng nghĩa đáng làm.
2. Có. MVP mô tả phạm vi đủ để giao giá trị và học về giả thuyết sản phẩm; pilot mô tả việc giới hạn triển khai trong thực tế để kiểm soát rủi ro và chuẩn bị mở rộng. Phải ghi riêng tiêu chí học giá trị và tiêu chí vận hành.
3. Khi chỉ đo đăng ký mà chưa chuyển giao giá trị cốt lõi cho người dùng thực. Nó có thể đo quan tâm hoặc cam kết ban đầu, nhưng không chứng minh giữ chân, kết quả sử dụng hay vận hành; bài dùng định nghĩa MVP hẹp đã công bố, không phủ nhận quy ước khác.
4. Thành công trong nhiệm vụ thử không kiểm tra đủ bảo mật, dữ liệu, độ tin cậy, khả năng tiếp cận và tải thực. Phải rà soát chất lượng theo yêu cầu sản phẩm trước khi tái sử dụng; mục đích mã thử là học nhanh chứ không mặc nhiên làm nền tảng sản xuất.
5. Nhóm mất khả năng phân biệt thiết kế tự giải thích được với thiết kế cần người hỗ trợ. Tỷ lệ hoàn thành bị làm đẹp sẽ dẫn đến đánh giá thấp nhu cầu đào tạo và công sức phục vụ khi triển khai thật.
6. Chỉ kết luận trong các điều kiện đã quan sát và nêu rõ thiên lệch tuyển chọn, dữ liệu, hỗ trợ. Cần thử phần bất định còn lại ở điều kiện đại diện hơn và đo chi phí hỗ trợ; kết quả tốt ở nhóm thuận lợi chưa chứng minh mọi phân khúc đều triển khai được.

</details>

## Checklist nghiệm thu

- [ ] Viết được quyết định cần hỗ trợ và một giả định rủi ro cụ thể, không chỉ đặt tên “làm MVP”.
- [ ] Ghi rõ phân khúc, công việc của người dùng, phạm vi thử và phần chủ động chưa làm.
- [ ] Đối với POC, nêu tập dữ liệu, điều kiện chạy, kết quả chuẩn và cách chặn đầu vào không hợp lệ.
- [ ] Đối với prototype, phân biệt thao tác mô phỏng với tác động thật và tách hoàn thành độc lập khỏi có gợi ý.
- [ ] Đối với MVP, mô tả giá trị thực được giao, quyền quyết định của người dùng và các phần thủ công cần công khai phù hợp.
- [ ] Định nghĩa hành vi, mẫu số, số chu kỳ và cách thu bằng chứng; không dùng lượt mở thay cho dùng thực khi giả thuyết yêu cầu dùng thực.
- [ ] Chốt trước tiêu chí tiếp tục, thay đổi, dừng và cách xử lý trường hợp chưa đủ dữ liệu; không sửa cổng sau khi thấy kết quả.
- [ ] Đối với pilot, chỉ định người có quyền dừng, dấu hiệu kích hoạt, phương án quay lại và thời điểm đánh giá điều kiện mở rộng.
- [ ] Ghi công sức hỗ trợ, lỗi dữ liệu, quyền truy cập và biện pháp bảo vệ; kiểm tra từng cổng thay vì lấy đúng hạn bù rủi ro chất lượng.
- [ ] Báo cáo riêng từng phép thử với giới hạn kết luận, không cộng mẫu khác đơn vị và không gọi tín hiệu ban đầu là xác nhận PMF toàn thị trường.

## Kết luận

POC giúp kiểm tra một cách tiếp cận có khả thi; prototype giúp quan sát cách người dùng hiểu và tương tác; MVP giúp học từ việc chuyển giao giá trị thực trong phạm vi hẹp; pilot giúp kiểm tra triển khai thực tế có kiểm soát. Chúng có thể kết hợp và lặp lại, nhưng không thay thế bằng chứng cho nhau.

Trước khi hỏi “Chúng ta đã có MVP chưa?”, hãy hỏi: **Nhóm đang cần quyết định điều gì, điều gì còn chưa biết và bằng chứng nào đủ để thay đổi quyết định đó?** Câu trả lời sẽ giúp chọn đúng thử nghiệm và tránh biến một bước kiểm chứng thành cam kết xây dựng toàn bộ sản phẩm.

## Tài liệu tham khảo

- [The Lean Startup — Methodology](https://theleanstartup.com/principles): Tra cứu MVP và vòng Build–Measure–Learn để thiết kế hoạt động học hỏi, thay vì chỉ cắt số lượng tính năng.
- [GOV.UK Service Manual — Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes): Tra cứu cách chọn mức độ nguyên mẫu, thử thiết kế và phân biệt mã nguyên mẫu với mã vận hành thật.
- [GOV.UK Service Manual — How the beta phase works](https://www.gov.uk/service-manual/agile-delivery/how-the-beta-phase-works): Tra cứu triển khai giới hạn với người dùng thật, hỗ trợ và chuẩn bị mở rộng; dùng để đối chiếu các vấn đề vận hành của pilot, không coi beta và pilot là hai từ đồng nghĩa.
