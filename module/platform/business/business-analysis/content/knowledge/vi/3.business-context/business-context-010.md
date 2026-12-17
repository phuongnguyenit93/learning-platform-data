# Xác định động lực thay đổi, giả định và các ràng buộc ban đầu

Một đề nghị thay đổi thường bắt đầu bằng một câu như “phiếu duyệt quá chậm”, “cần mua CRM” hoặc “đối tác đã có API”. Những câu này có thể chứa vấn đề, phương án hoặc thông tin về khả năng kỹ thuật, nhưng chưa tự giải thích vì sao tổ chức nên đầu tư, điều gì cần đạt và giới hạn nào phải tuân theo. BA cần tách các thành phần để nhóm đưa ra quyết định trên cùng một cơ sở.

Trong chương **Bối cảnh kinh doanh** của module **BUSINESS_ANALYSIS**, việc làm rõ động lực, giả định và ràng buộc giúp định hướng khảo sát, BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát SQL. Nó cũng tạo căn cứ để đánh giá nhà cung cấp, phân định trách nhiệm hệ thống và kiểm chứng giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt động lực thay đổi với mục tiêu, giải pháp và nguyên nhân giả định.
- Ghi giả định dưới dạng có thể kiểm tra và gắn với quyết định bị ảnh hưởng.
- Xác định ràng buộc có căn cứ, phạm vi, người sở hữu và điều kiện hiệu lực.
- Phân biệt ràng buộc, sở thích, phụ thuộc và rủi ro.
- Lập một bản tóm tắt ban đầu đủ để tổ chức khảo sát và ra quyết định tiếp theo.

## 2. Động lực thay đổi: điều gì khiến tổ chức cần hành động?

Động lực là yếu tố thúc đẩy tổ chức xem xét thay đổi. Nó có thể là vấn đề cần xử lý, cơ hội mới, mục tiêu chiến lược hoặc một điều kiện bên ngoài buộc cách làm hiện tại phải được xem lại.

| Nhóm động lực | Ví dụ khái quát | Điều BA cần kiểm tra |
|---|---|---|
| Kết quả vận hành | Nhiều phiếu chuyển lại, thời gian chờ tăng. | Tình trạng có thật trong phạm vi nào, nguồn dữ liệu và tác động là gì? |
| Nhu cầu người dùng hoặc khách hàng | Người gửi không hiểu hồ sơ cần bổ sung. | Ai gặp vấn đề, trong tình huống nào và cần kết quả gì? |
| Định hướng tổ chức | Muốn thống nhất cách phục vụ giữa các đơn vị. | Mục tiêu cụ thể, người sở hữu và mức ưu tiên. |
| Năng lực hoặc cơ hội mới | Đối tác cung cấp thêm cách trao đổi dữ liệu. | Khả năng đó giải quyết nhu cầu nào và điều kiện sử dụng là gì? |
| Điều kiện bên ngoài | Cam kết với đối tác hoặc quy định có hiệu lực thay đổi. | Nguồn chính thức, phạm vi áp dụng, thời điểm và người xác nhận. |

Bảng là các nhóm câu hỏi, không khẳng định có một quy định hoặc nghĩa vụ cụ thể áp dụng cho tổ chức đang học. Nếu có yếu tố pháp lý thực tế, cần xác minh nguồn và người chuyên trách phù hợp trước khi đưa thành căn cứ.

### 2.1. Không đồng nhất triệu chứng với nguyên nhân

“Phiếu chờ lâu” mô tả tình trạng. “Vì giám đốc xử lý chậm” là một cách giải thích cần kiểm tra. Có thể thời gian nằm ở bổ sung chứng từ, gửi sai cấp hoặc không có dữ liệu để phân biệt các giai đoạn.

BA nên hỏi:

- Chậm so với mốc nào hoặc kỳ vọng nào?
- Bắt đầu và kết thúc đo tại đâu?
- Nhóm phiếu nào chịu ảnh hưởng?
- Tác động là công sức, thời điểm thực hiện công việc, chất lượng hay yếu tố khác?
- Bằng chứng nào ủng hộ nguyên nhân được nêu và còn cách giải thích nào khác?

Thay đổi nhắm vào nguyên nhân chưa được kiểm tra có thể không cải thiện kết quả dù triển khai đúng yêu cầu.

### 2.2. Một động lực có thể dẫn đến nhiều phương án

Nhu cầu giảm sai cấp có thể được hỗ trợ bằng làm rõ quy tắc, hướng dẫn, điều chỉnh quy trình, tự động định tuyến hoặc kết hợp các thay đổi. Câu “phải mua một công cụ mới” cần được kiểm tra xem là quyết định có thẩm quyền đã được đưa ra hay mới là một đề xuất.

Nếu đã có quyết định chọn công cụ, BA vẫn cần hiểu mục tiêu và giới hạn của quyết định để phân tích phần còn được lựa chọn. Không tự giả định mọi đặc điểm của giải pháp đều đã cố định.

## 3. Tách các khái niệm trong phát biểu ban đầu

| Khái niệm | Câu hỏi | Ví dụ trong phiếu chi |
|---|---|---|
| Động lực | Vì sao cần xem xét thay đổi lúc này? | Có phản ánh phiếu chờ lâu và gửi sai cấp. |
| Vấn đề | Khoảng cách hiện tại cần xử lý là gì? | Phiếu chưa đi đúng luồng tiếp nhận và định tuyến. |
| Mục tiêu | Muốn đạt kết quả nào? | Giảm chờ và giảm sai cấp trong phạm vi được xác định. |
| Giả định | Điều gì đang tạm được coi là đúng nhưng chưa đủ bằng chứng? | Hệ thống có sẵn mọi dấu thời gian cần đo. |
| Ràng buộc | Giới hạn hoặc điều kiện nào phải được đáp ứng? | Phải tuân theo thứ tự kiểm tra và ngưỡng cấp duyệt đã được giao. |
| Phụ thuộc | Công việc hoặc quyết định nào cần đầu vào từ bên khác? | Cần chủ quy trình xác nhận tiêu chí đủ chứng từ. |
| Rủi ro | Điều gì có thể làm kết quả hoặc cách thực hiện bị ảnh hưởng? | Thiếu dữ liệu khiến không thể so sánh thời gian chờ như đã cam kết. |
| Phương án | Có thể thay đổi bằng cách nào? | Tự động kiểm tra và định tuyến, kèm hướng dẫn bổ sung. |

Một câu có thể chứa nhiều thành phần. Ví dụ: “Phải xong trong hai tuần vì mọi dữ liệu đã có” gồm một mốc được nêu như ràng buộc và một giả định về dữ liệu. Cần kiểm tra nguồn quyền quyết định mốc, phạm vi “xong” và bằng chứng dữ liệu thay vì ghi nguyên câu thành yêu cầu chắc chắn.

## 4. Ghi động lực thành một phát biểu có thể khảo sát

Có thể dùng cấu trúc:

```text
Trong [bối cảnh và phạm vi], [nhóm đối tượng] đang gặp [tình trạng].
Bằng chứng ban đầu là [nguồn, thời điểm, giới hạn].
Tình trạng ảnh hưởng đến [kết quả hoặc giá trị].
Tổ chức muốn đạt [kết quả], còn cần xác minh [điều chưa rõ].
```

Ví dụ phù hợp với dữ kiện chưa có đường cơ sở:

> Trong khâu tiếp nhận và chọn cấp duyệt phiếu chi, doanh nghiệp muốn giảm thời gian chờ và tỷ lệ sai cấp. Hiện đã có quy tắc xử lý đầu vào và cấp duyệt, nhưng chưa có dữ liệu đủ để lượng hóa hiện trạng hoặc kết luận nguyên nhân chính. Cần khảo sát luồng thực tế, trách nhiệm và nguồn dữ liệu trước khi thống nhất mục tiêu cải thiện cụ thể.

Cách viết này giữ rõ điều đã biết và điều chưa biết. Nó chưa khẳng định sai cấp là nguyên nhân duy nhất của chờ, chưa đặt mức giảm không có cơ sở và chưa gắn sẵn một sản phẩm công nghệ vào giải pháp.

## 5. Quản lý giả định: tạm dùng có điều kiện, không biến thành dữ kiện

Giả định thường cần thiết để bắt đầu công việc. Vấn đề xuất hiện khi nhóm quên đó là giả định và dùng nó cho quyết định có hậu quả lớn.

### 5.1. Viết giả định có thể bác bỏ

| Cách ghi mơ hồ | Cách ghi có thể kiểm tra |
|---|---|
| Người dùng sẽ hợp tác. | Đại diện người gửi và người kiểm tra có thể tham gia hai phiên xác nhận theo lịch dự kiến; cần xác nhận đầu mối và thời gian. |
| Dữ liệu đã đủ. | Có thể lấy mã phiếu, số tiền, tình trạng chứng từ, cấp thực tế và hai mốc đo chờ trong phạm vi được chọn; cần kiểm tra mẫu và độ đầy đủ. |
| API hoạt động tốt. | Bên nhận có thể liên kết mã vận đơn, mã sự kiện và trạng thái xử lý; cần thử các tình huống sai thứ tự, trùng và thiếu. |
| CRM đáp ứng yêu cầu. | Phương án có thể thực hiện những tình huống nghiệp vụ cụ thể; cần bằng chứng trình diễn hoặc kiểm tra theo cùng tiêu chí. |

Nội dung càng gần một quyết định quan trọng thì cách kiểm tra càng phải rõ. Không cần kiểm chứng mọi giả định cùng lúc; cần ưu tiên những giả định sai sẽ làm đổi hướng, gây sửa lớn hoặc khiến quyết định không hợp lệ.

### 5.2. Sổ giả định tối thiểu

| Trường | Mục đích |
|---|---|
| Mã và nội dung | Biết đang tạm tin điều gì. |
| Lý do tạm dùng | Chỉ rõ nguồn hoặc cơ sở sơ bộ. |
| Quyết định bị ảnh hưởng | Biết điều gì có thể sai nếu giả định không đúng. |
| Cách kiểm chứng | Nguồn, mẫu, người xác nhận hoặc phép thử. |
| Người theo dõi và mốc cần kết quả | Tránh để giả định tồn tại qua điểm cam kết quan trọng. |
| Kết quả | Được xác nhận trong phạm vi nào, bị bác bỏ hay chưa đủ bằng chứng. |
| Hành động tiếp theo | Cập nhật phân tích, kế hoạch hoặc quyết định liên quan. |

“Được xác nhận” luôn có phạm vi. Kiểm tra được một mẫu dữ liệu chưa chứng minh mọi bản ghi và mọi thời điểm đều đầy đủ. BA cần giữ giới hạn đó khi sử dụng kết quả.

### 5.3. Khi giả định sai

Không chỉ sửa một ô trong sổ. Cần lần theo quyết định đã dùng giả định: phạm vi, đặc tả, ca kiểm thử, dữ liệu đo, ước lượng hoặc trách nhiệm có bị ảnh hưởng không? Nếu thay đổi vượt quyền của nhóm phân tích, phải trình đúng người quyết định với tác động đã làm rõ.

## 6. Xác định ràng buộc: yêu cầu nguồn và giới hạn áp dụng

Ràng buộc thu hẹp các lựa chọn có thể chấp nhận. Nó có thể liên quan đến nguồn lực, thời điểm, công nghệ đã được quyết định, hợp đồng, phạm vi được phép thay đổi hoặc quy tắc nghiệp vụ phải giữ.

Với mỗi ràng buộc, BA nên hỏi:

1. Nguồn nào xác lập ràng buộc và ai có quyền xác nhận?
2. Áp dụng cho đối tượng, đơn vị và khoảng thời gian nào?
3. Có thể thương lượng không, nếu có thì ai quyết định?
4. Ràng buộc xung đột với mục tiêu hoặc ràng buộc nào khác không?
5. Bằng chứng nào cho thấy phương án đáp ứng?

### 6.1. Ràng buộc khác với sở thích và thực trạng

- “Muốn giao diện giống hệ thống cũ” có thể là sở thích hoặc nhu cầu giảm học lại; cần tìm hiểu, chưa tự là giới hạn bắt buộc.
- “Hệ thống hiện chưa ghi sự kiện bắt đầu xử lý” là thực trạng. “Không được thay đổi hệ thống đó” chỉ là ràng buộc khi có quyết định và phạm vi rõ.
- “Chủ quy trình chỉ tham gia được vào thứ ba” là điều kiện sẵn có cần phản ánh trong lịch; cần xác nhận thời gian thực tế và cơ chế xử lý việc gấp.
- “Không được bỏ kiểm tra chứng từ trước chọn cấp” là yêu cầu bắt buộc từ dữ kiện tình huống, không thể tự bù bằng cải thiện tốc độ.

Một điều khó thay đổi chưa chắc hoàn toàn không được thay đổi. Ngược lại, một giới hạn rõ đã có thẩm quyền không mất hiệu lực chỉ vì nhóm có cách làm kỹ thuật thuận tiện hơn.

### 6.2. Khi ràng buộc xung đột

Giả sử người tài trợ muốn báo cáo thời gian chờ trong một mốc ngắn, nhưng dữ liệu thiếu sự kiện bắt đầu xử lý và chưa có quyền bổ sung. BA cần nêu xung đột, các lựa chọn và hệ quả: bổ sung dữ liệu với kế hoạch phù hợp, dùng chỉ số thay thế được đặt tên đúng, hoặc điều chỉnh mốc/phạm vi theo thẩm quyền.

Không giải quyết bằng cách dùng thời điểm quyết định cuối rồi gọi đó là bắt đầu xử lý. Giữ đúng nghĩa chỉ số là điều kiện để quyết định sau thay đổi có căn cứ.

## 7. Tình huống chính: động lực và giới hạn của cải tiến phiếu chi

### 7.1. Dữ kiện bắt buộc đã được giao

- Trước tiên kiểm tra số tiền phải là **số nguyên dương**, theo đơn vị đồng.
- Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
- Với phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
- Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có số liệu đường cơ sở, tiêu chí chi tiết đủ chứng từ, lịch tham gia, ngân sách hoặc thời hạn bắt buộc trong dữ kiện này. Không tự điền chúng thành sự thật.

### 7.2. Bản tóm tắt ban đầu minh họa

| Mục | Nội dung |
|---|---|
| Động lực | Mong muốn giảm chờ và sai cấp trong khâu xử lý phiếu chi. |
| Kết quả cần làm rõ | Tập phiếu và giai đoạn đo, mức cải thiện kỳ vọng sau khi có hiện trạng. |
| Quy tắc phải giữ | Kiểm tra số tiền trước, chứng từ tiếp theo, rồi mới chọn cấp theo ngưỡng. |
| Giả định cần kiểm chứng | Dữ liệu có thể liên kết các lượt xử lý và có dấu thời gian phù hợp. |
| Câu hỏi mở | Ai xác nhận đủ chứng từ, có danh mục nào và nguồn dữ liệu nào dùng đo? |
| Phụ thuộc | Cần người sở hữu quy tắc, người vận hành và kỹ thuật/dữ liệu cung cấp bằng chứng. |
| Quyết định chưa đưa ra | Có tự động hóa phần nào, có cần bổ sung dữ liệu và ưu tiên triển khai thế nào? |

Một bản như vậy giúp người đọc không hiểu nhầm rằng mọi thiếu sót đã được giải quyết. BA có thể tiếp tục mô hình hóa những quy tắc rõ, đồng thời khảo sát các câu hỏi ảnh hưởng đến phần còn lại.

### 7.3. Thử bằng các ca ranh giới

| Đầu vào | Kết quả theo dữ kiện bắt buộc | Ý nghĩa với phân tích |
|---|---|---|
| Số tiền bằng 0 hoặc âm | Không hợp lệ; chưa chọn cấp duyệt. | Không bắt đầu bằng câu hỏi dưới hay từ 20 triệu. |
| Số tiền có phần lẻ đồng | Không hợp lệ; chưa chọn cấp duyệt. | Kiểm tra điều kiện số nguyên, không tự làm tròn để hợp lệ. |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung; chưa chọn cấp duyệt. | Thiếu chứng từ không được bỏ qua vì số tiền đã biết. |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận. | Kiểm tra phía dưới mốc. |
| 20.000.000 đồng, đủ chứng từ | Giám đốc. | “Từ” gồm đúng mốc 20 triệu. |

Ca mẫu giúp phát hiện cách hiểu mâu thuẫn trước khi viết sâu đặc tả hoặc tạo DMN. Nó chưa thay thế việc kiểm thử hệ thống thật.

## 8. Định nghĩa cách đo trước khi đặt mục tiêu cụ thể

Có thể đề xuất để các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý duyệt − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp ở lần định tuyến đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần làm rõ tính theo giờ liên tục hay giờ làm việc, xử lý lượt gửi lại ra sao và báo cáo phiếu còn chờ thế nào. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn vào hàng chờ phải theo dõi riêng như vi phạm điều kiện tiếp nhận.

Giả định “hệ thống có đủ dữ liệu đo” cần được kiểm tra bằng trường, ý nghĩa sự kiện, độ đầy đủ và khả năng liên kết. Chỉ có thời điểm gửi lần đầu và quyết định cuối sẽ cho một khoảng thời gian khác, có thể gồm bổ sung và xử lý; không tự gọi đó là thời gian chờ duyệt.

Sau khi có đường cơ sở, chủ sở hữu kết quả cùng các bên liên quan thống nhất mục tiêu phù hợp. BA nêu bằng chứng và giới hạn; không tự đặt một tỷ lệ giảm để làm đề xuất có vẻ thuyết phục hơn.

## 9. Nhận diện giả định trong những bài thực hành liên quan

### 9.1. Hoàn tiền và bản gửi lại

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định nguy hiểm là mỗi lần nhận thông điệp đều là một lần hoàn mới. Cần làm rõ cách định danh một yêu cầu và bản gửi lại của nó.

Nếu hai lần hoàn hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Đây là kết quả giao dịch cần giữ; chưa có căn cứ gọi số tiền còn lại là lợi nhuận hoặc khẳng định đã tăng mức hài lòng khách hàng.

### 9.2. Fit–Gap và hồ sơ nhà cung cấp

Fit–Gap so sánh hai phương án CRM. Những tuyên bố đáp ứng chưa được kiểm chứng phải được đánh dấu và có cách thu bằng chứng theo cùng tình huống.

Lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với bài Fit–Gap. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm. “Sẽ cung cấp bằng chứng sau” không được tự coi là đã đạt điều kiện ở bước đang xét. Nếu có cơ chế bổ sung, cần đúng quyền và quy tắc đã thống nhất; không tự cộng điểm để bù cho điều kiện bắt buộc còn thiếu.

### 9.3. Sự kiện API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; phải đối soát theo mã vận đơn và mã sự kiện. Các giả định cần tránh gồm “sự kiện nhận cuối là trạng thái mới nhất” và “chưa thấy một sự kiện là chắc chắn thất lạc”. Cần biết nguồn sự kiện kỳ vọng, thời hạn chờ và quy tắc trạng thái cùng trách nhiệm khôi phục.

Những tình huống này minh họa cách kiểm tra giả định trong các phạm vi độc lập. Không gộp dữ liệu hoàn tiền, phiếu chi, CRM và nhà cung cấp thành một bài toán tính chung.

## 10. Bài thực hành: phân loại và lập kế hoạch xác minh

### 10.1. Đề bài

Dùng quy tắc phiếu chi ở mục 7. Các phát biểu dưới đây là thông tin giả lập thu được trong buổi khởi đầu; mức thẩm quyền hoặc độ đúng cần được xem xét theo từng câu:

| Mã | Phát biểu |
|---|---|
| P1 | “Chúng tôi muốn giảm thời gian chờ và phiếu bị chuyển sai cấp.” |
| P2 | “Chắc chắn phần lớn chậm là do giám đốc.” |
| P3 | “Hệ thống đã lưu đủ mọi thời điểm cần đo.” |
| P4 | “Chủ quy trình chỉ tham gia được một phiên trong tuần tới.” |
| P5 | “Hãy bỏ bước chứng từ để làm xong sớm.” |
| P6 | “Cần có câu trả lời từ kiểm soát trước khi chốt tiêu chí đủ chứng từ.” |
| P7 | “Phải xong trong mười ngày”, nhưng chưa rõ ai quyết định và “xong” gồm gì. |
| P8 | “Nhân viên thích giao diện giống bản cũ.” |

Bốn phiếu:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| I01 | -500.000 | Đủ |
| I02 | 25.000.000 | Thiếu |
| I03 | 19.999.999 | Đủ |
| I04 | 20.000.000 | Đủ |

Yêu cầu:

1. Phân loại P1–P8, nêu điều cần xác minh thay vì chấp nhận mọi phát biểu là sự thật.
2. Chọn ba mục ưu tiên kiểm chứng; viết quyết định bị ảnh hưởng, bằng chứng và người cần tham gia.
3. Viết một phát biểu động lực và mục tiêu ban đầu, không tự đặt tỷ lệ cải thiện.
4. Xác định kết quả của bốn phiếu và phản hồi phù hợp với P5.
5. Nếu P3 bị bác bỏ vì thiếu mốc bắt đầu xử lý, nêu cách cập nhật kế hoạch và thông tin cần trình quyết định.

### 10.2. Tự đối chiếu

| Phát biểu | Cách hiểu phù hợp |
|---|---|
| P1 | Mục tiêu hoặc kết quả mong muốn; cần phạm vi và đường cơ sở. |
| P2 | Giả thuyết về nguyên nhân; cần phân tách các khoảng thời gian và kiểm tra dữ liệu. |
| P3 | Giả định về dữ liệu; cần kiểm tra ý nghĩa, độ đầy đủ và khả năng liên kết. |
| P4 | Điều kiện khả dụng của người tham gia; cần xác nhận lịch và kế hoạch xử lý phần phụ thuộc. |
| P5 | Đề nghị thay hành vi trái quy tắc đang có; cần phân tích và đúng thẩm quyền, chưa được tự áp dụng. |
| P6 | Phụ thuộc đầu vào và quyết định; cần đầu mối và mốc cần câu trả lời. |
| P7 | Một ràng buộc được nêu nhưng chưa đủ căn cứ; cần xác minh người quyết định, phạm vi và điều kiện. |
| P8 | Phản hồi hoặc sở thích; cần tìm hiểu mục đích và kiểm chứng khả năng sử dụng. |

Có thể ưu tiên P3 vì nó ảnh hưởng trực tiếp cách đo; P6 vì tiêu chí chứng từ ảnh hưởng hành vi; P7 vì mốc chưa rõ có thể dẫn đến cam kết không phù hợp. P2 cũng cần phân tích để tránh chọn sai giải pháp. Thứ tự cuối cùng phụ thuộc quyết định nào sắp được đưa ra và khả năng tiếp cận bằng chứng.

Một mục giả định tham khảo:

```text
Mã: AS-DATA-01
Nội dung: Có đủ dữ liệu để tính thời gian chờ duyệt theo định nghĩa đã đề xuất
Quyết định bị ảnh hưởng: Yêu cầu báo cáo, đường cơ sở và kế hoạch bổ sung dữ liệu
Cách kiểm chứng: Xem mẫu và cấu trúc; xác nhận nghĩa hai sự kiện cùng độ đầy đủ
Tham gia: BA, kỹ thuật, dữ liệu, vận hành và chủ chỉ số
Mốc: Trước khi cam kết công thức báo cáo và mục tiêu cải thiện
Kết quả: Ghi rõ đã xác nhận trong phạm vi nào hoặc phần còn thiếu
```

Phát biểu ban đầu có thể nêu doanh nghiệp muốn cải thiện chờ và sai cấp, cần khảo sát luồng tiếp nhận, quyền kiểm tra chứng từ và dữ liệu hiện trạng. Chưa đủ căn cứ quy nguyên nhân cho giám đốc hoặc hứa mức giảm cụ thể.

| Phiếu | Kết quả đúng |
|---|---|
| I01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| I02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| I03 | Chuyển trưởng bộ phận. |
| I04 | Chuyển giám đốc. |

Với P5, BA ghi mục đích làm nhanh, nêu mâu thuẫn với quy tắc có hiệu lực, phân tích tác động và trình đúng người nếu cần xem xét thay chính sách. Chưa có quyết định mới nên giữ thứ tự số tiền – chứng từ – chọn cấp.

Nếu thiếu mốc bắt đầu xử lý, cần cập nhật giả định, nêu giới hạn và phân tích các lựa chọn: bổ sung sự kiện; tổ chức thu dữ liệu phù hợp; hoặc chấp thuận chỉ số thay thế có nghĩa và tên gọi khác. Kế hoạch phải phản ánh việc mới, người thực hiện, quyết định cần có và phần báo cáo đang phụ thuộc. Các phần quy tắc đã rõ có thể tiếp tục trong phạm vi được phép.

## 11. Đầu ra ban đầu đủ để dẫn đường cho phân tích

Một bản tóm tắt có thể ngắn nhưng cần giữ được các phần:

```text
Bối cảnh và phạm vi:
Động lực, nguồn và ảnh hưởng:
Kết quả mong muốn, cách đo dự kiến:
Điều đã biết và căn cứ:
Giả định, quyết định bị ảnh hưởng và cách kiểm chứng:
Ràng buộc, nguồn quyền và phạm vi hiệu lực:
Phụ thuộc, đầu mối và mốc cần kết quả:
Rủi ro hoặc mâu thuẫn ưu tiên:
Quyết định tiếp theo và thông tin cần có:
```

Đầu ra này được cập nhật khi có bằng chứng mới. Trong hồ sơ năng lực BA, có thể lưu một ví dụ giả định bị bác bỏ, cách bạn phân tích tác động và điều chỉnh kế hoạch. Điều đó thể hiện khả năng giữ các quyết định gắn với bằng chứng, thay vì làm bản mô tả ban đầu có vẻ chắc chắn hơn thực tế.