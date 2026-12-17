# Lập customer journey từ nhận biết nhu cầu đến đạt kết quả mong muốn

> **Trọng tâm bài học:** Lập bản đồ từ lúc một người nhận ra nhu cầu đến khi kiểm tra được kết quả trong bối cảnh sống thật, bao gồm cả các bước ngoài sản phẩm và nhánh thất bại. **Nguyên tắc cốt lõi:** Không lấy thanh toán hay trạng thái “hoàn tất” thay cho giá trị người dùng nhận được; mọi điểm đau, cảm xúc và cơ hội phải phân biệt rõ bằng chứng với giả định.

## Mục tiêu học tập

- Xác định người thực hiện, tác nhân khởi phát, điểm đầu, điểm cuối và phần ngoài phạm vi của một hành trình.
- Phân biệt customer journey với phễu chuyển đổi, user flow và service blueprint để chọn đúng công cụ phân tích.
- Thiết kế bản đồ có giai đoạn, mục tiêu, hành động, điểm chạm, rào cản và nhãn độ chắc chắn.
- Bổ sung nhánh thất bại, điểm bàn giao và điều kiện phục hồi trước hạn cần dùng.
- Chuyển điểm đau thành giả thuyết kiểm chứng và định nghĩa chỉ báo kết quả với mẫu số rõ ràng.

Một người đặt được dịch vụ chưa chắc đã giải quyết được vấn đề. Đơn hàng có thể được xác nhận rất nhanh, nhưng giao trễ làm họ lỡ việc; ứng dụng có thể báo hoàn tất, nhưng sản phẩm nhận được vẫn không dùng được. Nếu chỉ nhìn vào thao tác trong ứng dụng hoặc tỷ lệ thanh toán, đội sản phẩm dễ tối ưu một đoạn đường mà bỏ lỡ đích đến của khách hàng.

Customer journey, hay hành trình khách hàng, giúp Product Manager nhìn toàn bộ quá trình một người trải qua: nhận ra nhu cầu, tìm cách giải quyết, lựa chọn, sử dụng và đạt hoặc không đạt kết quả mong muốn. Bản đồ hành trình là công cụ kết nối nghiên cứu người dùng với việc xác định vấn đề, kiểm chứng giả thuyết, ưu tiên cải tiến và theo dõi tác động của sản phẩm.

Sau bài này, bạn có thể xác định phạm vi một hành trình, dựng bản đồ hiện trạng, phân biệt dữ kiện với giả định, nhận diện điểm đứt gãy và chuyển chúng thành câu hỏi cần kiểm chứng trước khi đưa tính năng vào lộ trình.

## 1. Hành trình là đường đến kết quả, không phải đường đến màn hình cuối

Một hành trình luôn gắn với bốn thành phần:

- **Một người hoặc một vai trò cụ thể:** ai đang cố giải quyết vấn đề?
- **Một hoàn cảnh và tác nhân khởi phát:** điều gì khiến nhu cầu trở nên đáng giải quyết lúc này?
- **Một kết quả mong muốn:** điều gì phải thay đổi trong đời sống hoặc công việc của người đó?
- **Một chuỗi trải nghiệm theo thời gian:** họ làm gì, gặp ai, dùng kênh nào, chờ đợi gì và gặp rào cản gì trên đường đến kết quả?

Ví dụ, “hoàn tất đặt giặt ủi” là một mốc giao dịch. “Có ba chiếc áo sạch, khô và sẵn sàng mặc trước cuộc họp” mới thể hiện kết quả người dùng cần. Nút đặt đơn có thể hỗ trợ kết quả đó, nhưng không tự bảo đảm nó.

Khi đặt tên hành trình, ưu tiên cách diễn đạt từ góc nhìn của người dùng:

> Từ lúc nhận ra không có áo phù hợp cho cuộc họp đến lúc kiểm tra và mặc được áo sạch đúng hạn.

Không nên đặt tên toàn bộ hành trình là “Từ màn hình trang chủ đến màn hình thanh toán”, trừ khi bạn chủ ý chỉ phân tích luồng thao tác đó như một phần nhỏ của hành trình lớn hơn.

### Phân biệt các công cụ gần nhau

| Công cụ | Câu hỏi chính | Phần dễ bị bỏ sót nếu dùng thay cho customer journey |
|---|---|---|
| Customer journey map | Người dùng trải qua điều gì để đạt kết quả trong một hoàn cảnh cụ thể? | Bản đồ vẫn cần dữ liệu và cập nhật, không tự chứng minh nguyên nhân của vấn đề |
| Phễu chuyển đổi | Bao nhiêu người đi qua các mốc có thể đo được? | Lý do rời đi, cách giải quyết ngoài sản phẩm, cảm xúc và kết quả sau chuyển đổi |
| User flow | Người dùng thao tác và rẽ nhánh như thế nào trong một tác vụ? | Giai đoạn trước khi mở sản phẩm, thời gian chờ và trải nghiệm ngoài giao diện |
| Service blueprint | Các hoạt động tiền tuyến, hậu trường và hệ thống phối hợp như thế nào để cung cấp dịch vụ? | Góc nhìn mục tiêu và trải nghiệm khách hàng có thể bị lấn át bởi quy trình nội bộ |
| Roadmap | Đội dự định theo đuổi những kết quả hoặc khoản đầu tư nào theo thời gian? | Bằng chứng về vấn đề người dùng cần ưu tiên |

Các công cụ bổ sung cho nhau. Bạn có thể phát hiện điểm khó bằng journey map, dùng phễu để ước lượng phạm vi, dùng user flow để phân tích thao tác, rồi dùng blueprint để tìm điểm bàn giao phía vận hành.

## 2. Chốt người, tình huống, điểm đầu và điểm cuối

Một bản đồ dành cho “mọi khách hàng, mọi nhu cầu” thường quá chung để dẫn tới quyết định. Trước khi vẽ, hãy viết một tuyên bố phạm vi ngắn.

### Hồ sơ phạm vi tối thiểu

| Thành phần | Cần ghi rõ | Ví dụ minh họa |
|---|---|---|
| Người thực hiện | Vai trò, hành vi và hạn chế liên quan | Người đi làm lần đầu dùng dịch vụ giặt ủi lấy và giao tận nhà |
| Tác nhân khởi phát | Sự kiện làm nảy sinh nhu cầu | Sắp có cuộc họp nhưng không còn áo sạch phù hợp |
| Mục tiêu | Kết quả cần có, không phải thao tác sản phẩm | Có đủ áo sạch, khô, sẵn sàng mặc trước hạn |
| Bối cảnh | Thời gian, địa điểm, thiết bị hoặc điều kiện ảnh hưởng | Chỉ ở nhà buổi tối để bàn giao và nhận đồ |
| Điểm đầu | Dấu mốc bắt đầu nghiên cứu hành trình | Nhận ra thiếu áo cho cuộc họp |
| Điểm cuối | Bằng chứng người dùng đã đạt kết quả | Kiểm tra đủ áo, áo dùng được và còn kịp chuẩn bị |
| Ngoài phạm vi | Nội dung chưa phân tích trong bản đồ này | Đơn giặt định kỳ của khách đã dùng lâu năm |

“Người đi làm lần đầu sử dụng” hữu ích hơn một mô tả chỉ có tuổi và giới tính, vì mức độ quen thuộc với dịch vụ ảnh hưởng trực tiếp tới nhu cầu thông tin và sự tin tưởng.

Không bắt buộc một sản phẩm chỉ có một hành trình. Nên tách khi khác biệt làm thay đổi quyết định thiết kế, chẳng hạn khách cần gấp khác khách đặt định kỳ; người đặt khác người nhận; người mua gói phần mềm khác nhân viên sử dụng. Với nhiều vai trò, lập bản đồ riêng hoặc dùng các làn vai trò và đánh dấu điểm bàn giao, thay vì gộp mọi hành động thành một “khách hàng” tưởng tượng.

## 3. Dựng hiện trạng từ bằng chứng, không từ điều đội muốn người dùng làm

Có hai loại bản đồ cần phân biệt ngay từ tiêu đề:

- **Hiện trạng (as-is):** điều đang xảy ra, gồm cả cách giải quyết ngoài sản phẩm, bước vòng, trì hoãn, bỏ cuộc và thất bại.
- **Tương lai mong muốn (to-be):** trải nghiệm đội muốn tạo ra sau một thay đổi. Đây là thiết kế hoặc giả thuyết, chưa phải thực tế đã được xác nhận.

Bạn có thể bắt đầu bằng workshop để tập hợp hiểu biết của đội, nhưng kết quả khi đó là **bản đồ giả thuyết**. Việc nhiều người nội bộ đồng ý với một ô không biến nó thành dữ kiện nghiên cứu.

### Những nguồn bằng chứng có thể sử dụng

| Nguồn | Giúp hiểu | Cần thận trọng |
|---|---|---|
| Phỏng vấn về một lần sử dụng gần đây | Trình tự, động cơ, lựa chọn thay thế và điều người dùng nhớ là khó | Ký ức có thể thiếu hoặc được kể lại theo cách hợp lý hơn thực tế |
| Quan sát hoặc nhật ký sử dụng | Việc thực sự diễn ra trong bối cảnh và theo thời gian | Một vài trường hợp chưa đại diện cho toàn bộ nhóm |
| Dữ liệu sự kiện và thời gian xử lý | Tần suất, thời lượng và nơi có nhiều lượt dừng | Không tự cho biết lý do hay cảm xúc; sự kiện thiếu có thể do lỗi đo lường |
| Yêu cầu hỗ trợ, khiếu nại, hoàn tiền | Điểm đứt gãy và cách người dùng cố phục hồi | Những người không liên hệ hỗ trợ có thể cũng gặp vấn đề |
| Nhân viên bán hàng, hỗ trợ và vận hành | Điểm bàn giao, tình huống ngoại lệ và giới hạn cung cấp dịch vụ | Nhận định của nhân viên không thay thế lời kể hoặc quan sát khách hàng |

Để tái dựng hành trình, hỏi về một tình huống cụ thể: “Lần gần nhất bạn cần giặt đồ gấp bắt đầu như thế nào?”, “Trước khi đặt dịch vụ bạn đã thử cách gì?”, “Sau khi nhận đồ, bạn kiểm tra gì để biết mình đã giải quyết xong?”. Những câu hỏi này thường hữu ích hơn “Bạn có thích tính năng theo dõi đơn không?”.

### Gắn mức độ chắc chắn cho từng phát hiện

Một hệ nhãn đơn giản đủ giúp đội tránh nhầm lẫn:

- **Dữ kiện quan sát hoặc được thuật lại:** có nguồn cụ thể, thời điểm và phạm vi mẫu.
- **Suy luận:** cách đội diễn giải dữ kiện; cần giữ đường liên kết với dữ kiện gốc.
- **Giả định:** điều hợp lý nhưng chưa có bằng chứng.
- **Mong muốn tương lai:** điều đội đề xuất thay đổi, không đưa lẫn vào bản đồ hiện trạng.

Ví dụ, “ba người được phỏng vấn kể rằng họ gọi hỏi vì không thấy giờ giao dự kiến” là dữ kiện trong mẫu đó. “Thiếu thông tin giao hàng làm mọi khách hàng mất tin tưởng” là một suy rộng chưa được chứng minh. “Thêm thông báo sẽ giảm cuộc gọi” là giả thuyết giải pháp, cần kiểm chứng riêng.

Ở bản đồ dùng trong đội, ghi mã nguồn nghiên cứu, ngày, nhóm người dùng và mức độ chắc chắn. Không cần chép thông tin nhận diện cá nhân hoặc toàn bộ nội dung trao đổi nhạy cảm vào bản đồ chia sẻ rộng.

## 4. Chọn các giai đoạn theo mục tiêu của người dùng

Giai đoạn nên diễn đạt sự chuyển đổi trong việc người dùng đang cố hoàn thành, không nhất thiết tương ứng với phòng ban hoặc màn hình.

Một khung khởi đầu có thể là:

```mermaid
flowchart TD
    A["Nhận ra nhu cầu"] --> B["Tìm và so sánh cách giải quyết"]
    B --> C{"Có phương án phù hợp?"}
    C -->|Không| X["Tìm lựa chọn khác hoặc dừng tìm"]
    X -->|Tiếp tục tìm| B
    C -->|Có| D["Chọn và cam kết sử dụng"]
    D --> E["Chuẩn bị, bắt đầu thực hiện"]
    E --> F["Sử dụng, chờ và theo dõi tiến độ"]
    F --> G["Nhận và kiểm tra kết quả"]
    G --> H{"Đủ điều kiện đạt kết quả?"}
    H -->|Có| I["Đạt kết quả trong bối cảnh thật"]
    H -->|Không| J["Đánh giá khả năng phục hồi"]
    J --> K{"Còn phương án kịp hạn?"}
    K -->|Có| L["Thực hiện phương án phục hồi"]
    L --> G
    K -->|Không| M["Chưa đạt kết quả; ghi nhận nguyên nhân"]
```

Đây là khung tham khảo, không phải mẫu bắt buộc cho mọi sản phẩm. Một khách hàng cũ có thể bỏ qua bước so sánh. Một người chưa thanh toán vẫn có thể nhận được một phần giá trị. Một người nhận kết quả không đạt phải quay lại hỗ trợ thay vì đi thẳng đến “trung thành”.

Với mỗi giai đoạn, xác định:

1. **Điều kiện đi vào:** người dùng đang ở hoàn cảnh nào?
2. **Việc cần hoàn thành:** họ muốn biết, làm hoặc quyết định điều gì?
3. **Dấu hiệu đi ra:** điều gì cho thấy họ đã tiến thêm một bước?

Ví dụ, giai đoạn “chọn dịch vụ” kết thúc khi người dùng quyết định chọn một phương án đáp ứng yêu cầu về thời hạn và chi phí. Nó không nhất thiết kết thúc chỉ vì họ đã xem trang giá.

## 5. Thiết kế các hàng thông tin trong bản đồ

Bản đồ có thể đặt giai đoạn theo cột hoặc theo hàng. Điều quan trọng là giữ được mạch thời gian và tách rõ các loại thông tin.

| Lớp thông tin | Câu hỏi để điền |
|---|---|
| Mục tiêu nhỏ | Tại giai đoạn này, người dùng cần hoàn thành việc gì? |
| Hành động | Họ thực sự làm gì, kể cả ngoài sản phẩm? |
| Điểm chạm và kênh | Họ gặp sản phẩm, con người hoặc dịch vụ ở đâu? |
| Câu hỏi và kỳ vọng | Họ đang cần biết điều gì để đi tiếp? |
| Cảm xúc | Họ cảm thấy gì, và có bằng chứng nào cho nhận định đó? |
| Rào cản hoặc điểm đau | Điều gì làm chậm, gây sai, tăng công sức hoặc cản kết quả? |
| Bằng chứng và độ chắc chắn | Nhận định dựa trên nguồn nào? Còn khoảng trống gì? |
| Chỉ báo | Có thể quan sát tiến triển hoặc thất bại bằng cách nào? |

**Điểm chạm** là một lần tương tác, chẳng hạn nhận tin nhắn xác nhận. **Kênh** là môi trường tương tác, chẳng hạn ứng dụng, điện thoại hoặc trực tiếp. “Ứng dụng” tự nó chưa mô tả đủ điểm chạm; “kiểm tra giờ lấy đồ trên màn hình đơn hàng” rõ hơn.

Không cần thêm mọi lớp thông tin ngay lập tức. Nếu đội chưa có dữ liệu cảm xúc, ghi “chưa biết” tốt hơn tự vẽ một đường cảm xúc lên xuống. Nếu có lời kể trực tiếp, hãy phân biệt lời kể đó với diễn giải của người lập bản đồ. Tránh biến cảm xúc thành điểm số chính xác giả tạo khi chưa có cách đo nhất quán.

## 6. Ví dụ hoàn chỉnh: có áo sạch trước cuộc họp

**Toàn bộ nhân vật, dịch vụ và dữ kiện trong ví dụ này là giả định để học cách lập bản đồ.** Đây không phải kết quả nghiên cứu khách hàng hay số liệu của một doanh nghiệp có thật.

Lan lần đầu cân nhắc dùng dịch vụ giặt ủi lấy và giao tại nhà. Tối thứ Ba, Lan nhận ra cần ba chiếc áo cho cuộc họp sáng thứ Sáu. Lan muốn nhận lại áo sạch, khô, đủ số lượng, sẵn sàng mặc trước **20:00 thứ Năm** để còn kiểm tra và chuẩn bị. Lan có thể bàn giao đồ tối thứ Ba, thường chỉ ở nhà từ **19:00 đến 21:00**, và muốn biết tổng chi phí trước khi cam kết.

Phạm vi bắt đầu ở lúc nhận ra nhu cầu, kết thúc khi Lan kiểm tra và xác nhận áo có thể dùng đúng hạn. Việc duy trì thói quen giặt định kỳ không nằm trong bản đồ này. Các điểm đau và cảm xúc dưới đây đều là **giả định cần kiểm chứng**.

| Giai đoạn | Mục tiêu của Lan | Hành động và điểm chạm | Câu hỏi, kỳ vọng hoặc cảm xúc giả định | Rào cản giả định cần kiểm chứng |
|---|---|---|---|---|
| 1. Nhận ra nhu cầu | Tìm cách có đủ áo cho cuộc họp | Kiểm tra tủ đồ, lịch họp và thời gian còn lại; cân nhắc tự giặt | “Tự làm có kịp khô và chuẩn bị không?”; có thể lo vì hạn gần | Chưa biết dịch vụ nào có thể hoàn thành đúng điều kiện |
| 2. Tìm và so sánh | Chọn được phương án khả thi | Hỏi người quen, tìm dịch vụ, đọc thông tin giá và thời gian; cân nhắc tự mang ra tiệm | “Mất bao lâu, có nhận buổi tối và phát sinh phí không?” | Thông tin thời gian chung chung, khó so sánh tổng chi phí |
| 3. Chọn và đặt | Cam kết với dịch vụ phù hợp | Nhập địa chỉ, loại đồ, chọn khung lấy và xác nhận đơn | “Hạn trả có đáp ứng trước 20:00 thứ Năm không?” | Có khung lấy nhưng chưa thấy thời hạn trả đủ rõ để quyết định |
| 4. Bàn giao đồ | Giao đúng đồ, có xác nhận | Chuẩn bị ba áo, giao cho người lấy, nhận biên nhận | “Đã ghi đủ ba áo và lưu ý xử lý chưa?” | Hai bên không có cùng bản ghi về số lượng hoặc lưu ý |
| 5. Chờ xử lý | Biết dịch vụ còn đáp ứng hạn | Kiểm tra trạng thái, đọc cập nhật, có thể gọi hỏi | “Đồ đang ở đâu, có thay đổi lịch không?” | Trạng thái không có ý nghĩa với hạn cần dùng; phải chủ động hỏi |
| 6. Phối hợp nhận lại | Nhận được đồ trong thời gian có mặt | Xem lịch giao, điều chỉnh nếu cần, nhận đồ tại nhà | “Có giao trước 20:00 thứ Năm và lúc mình ở nhà không?” | Dịch vụ coi ngày giao là đủ, nhưng người dùng cần một khoảng giờ phù hợp |
| 7. Kiểm tra và dùng | Có ba áo sạch, khô, sẵn sàng mặc | Đếm áo, kiểm tra tình trạng và chuẩn bị cho cuộc họp | “Đủ, đúng và dùng ngay được chưa?” | Đơn báo hoàn tất nhưng đồ thiếu, còn ẩm hoặc không đạt yêu cầu |

### Sản phẩm bàn giao của bản mẫu

**CJ-LAN-01** là bản đồ giả thuyết hiện trạng phục vụ quyết định: cần kiểm chứng khoảng trống thông tin nào trước khi đầu tư cải tiến lịch lấy và trả? Bảng bảy giai đoạn ở trên là phần chính của đầu ra; sổ bằng chứng và bộ quy tắc dưới đây giúp người khác sử dụng mà không nhầm nó với nghiên cứu đã được xác nhận.

| Phần bản đồ | Trạng thái bằng chứng hiện tại | Cần thu thập để kiểm chứng |
|---|---|---|
| Giai đoạn 1–2: phát sinh nhu cầu, so sánh | Tình huống học tập; chưa có dữ liệu khách hàng | Lời kể một lần cần giặt gấp gần đây, gồm cả phương án ngoài dịch vụ |
| Giai đoạn 3–4: đặt, bàn giao | Rào cản về hạn trả và biên nhận là giả định | Thông tin người dùng đã xem trước khi đặt và cách họ xác nhận đồ khi giao |
| Giai đoạn 5–6: chờ, phối hợp nhận | Nhu cầu hỏi tiến độ và khoảng giờ nhận là giả định | Đối chiếu lời kể với trạng thái đã hiển thị và liên hệ hỗ trợ được phép sử dụng |
| Giai đoạn 7: kiểm tra và dùng | Điều kiện đạt được định nghĩa cho bài học; chưa đo kết quả thật | Xác nhận số lượng, tình trạng, thời điểm nhận và hạn cần dùng của từng đơn |

**Đường thành công giả định đầu-cuối:** Tối thứ Ba, Lan nhận ra thiếu áo, so sánh tự giặt với dịch vụ, kiểm tra tổng chi phí và khả năng trả trước hạn rồi mới đặt. Cô bàn giao đủ ba áo trong khung tối thứ Ba và giữ biên nhận, theo dõi thông tin còn kịp hạn, thống nhất giao trong khoảng từ 19:00 đến trước 20:00 thứ Năm. Khi nhận, Lan đếm đủ ba áo, kiểm tra sạch, khô, dùng được rồi chuẩn bị cho cuộc họp sáng thứ Sáu. Đây là đường đi minh họa của bản mẫu, không phải một ca sử dụng đã được quan sát.

| Mã | Given — điều kiện | When — sự kiện | Then — quy tắc đọc và ghi bản đồ |
|---|---|---|---|
| AC1 | Lan chưa cam kết, cần áo trước 20:00 thứ Năm | Đánh giá một phương án | Ghi việc kiểm tra hạn trả và tổng chi phí trước mốc đặt; nếu chưa biết tính khả thi thì đánh dấu khoảng trống, không coi đã chọn được dịch vụ phù hợp |
| AC2 | Lan giao ba áo tối thứ Ba | Hoàn thành bàn giao | Ghi điểm chạm xác nhận số lượng và lưu ý; nếu thiếu xác nhận thì ghi rủi ro bàn giao, không tự thêm một biên nhận “đã có” |
| AC3 | Đồ được nhận trước hạn cần dùng | Lan kiểm tra đồ | Chỉ ghi đạt kết quả khi đủ ba áo sạch, khô, dùng được; đồ đúng hạn nhưng thiếu hoặc còn ẩm vẫn chưa đạt |
| AC4 | Người lấy không đến trong khung hẹn | Lan phải chọn cách tiếp tục | Rẽ sang phục hồi: kiểm tra khung lấy thay thế hoặc tự mang đến, đánh giá lại khả năng có đồ trước hạn; nếu không còn phương án thì ghi không đạt, không kéo dài đường thành công giả tạo |
| AC5 | Dịch vụ báo đã giao hoặc đóng hỗ trợ | Chưa có xác nhận đồ dùng được trước hạn | Ghi kết quả chưa xác nhận hoặc không đạt theo bằng chứng; không suy ra thành công từ trạng thái vận hành |

Đây là quy tắc nghiệm thu **bản đồ và cách diễn giải kết quả**, không phải mô tả tính năng đang có hay cam kết vận hành của một dịch vụ thật. PM điều phối việc kiểm chứng; nghiên cứu, dữ liệu và vận hành xác nhận phần thuộc chuyên môn của họ. Sau mỗi vòng kiểm chứng, ghi phiên bản, nguồn đã bổ sung và phần kết luận thay đổi.

### Đọc bản đồ để thấy các khoảng cách quan trọng

- **Khoảng cách trước khi có đơn:** Lan cần biết tính khả thi trước khi đặt; việc hiển thị lịch giao chỉ sau thanh toán có thể đến quá muộn.
- **Khoảng cách giữa cam kết và thực thi:** ngày giao đúng chưa chắc đủ; cần tương thích cả hạn cần dùng lẫn thời gian có mặt để nhận.
- **Khoảng cách giữa hệ thống và đời sống:** “đã giao” là trạng thái vận hành, không tương đương “đã có áo dùng được”.
- **Khoảng cách khi thất bại:** nếu đồ không đạt, hỗ trợ sau cuộc họp không thể khôi phục hoàn toàn cơ hội đã mất. Thời điểm phát hiện và khả năng phục hồi trước hạn có ý nghĩa lớn.

Ba lựa chọn thiết kế của bản mẫu là:

1. **Mở phạm vi trước lần tương tác với dịch vụ** để nhìn thấy tự giặt, hỏi người quen và cách so sánh; bắt đầu ở màn hình đặt sẽ làm mất các lựa chọn quyết định việc có đơn hay không.
2. **Tách bàn giao, chờ và nhận lại** vì mỗi đoạn có mục tiêu thông tin khác nhau; gộp thành “xử lý đơn” sẽ che mất vấn đề số lượng, tiến độ và khoảng giờ có mặt.
3. **Tách điều kiện nhận đúng hạn khỏi điều kiện dùng được, kèm nhãn bằng chứng** để không báo thành công giả hoặc ưu tiên theo cảm xúc tự dựng. AC3–AC5 giữ nguyên điều kiện này cả ở nhánh thất bại.

Không nên kết luận ngay rằng phải xây bản đồ theo dõi thời gian thực hay hệ thống thông báo mới. Bản đồ trước hết giúp đặt đúng vấn đề: **người dùng cần biết dịch vụ có còn đáp ứng hạn của họ hay không, và cần làm gì khi có nguy cơ trễ**. Nhiều giải pháp có thể đáp ứng vấn đề này, kể cả thay đổi nội dung cam kết hoặc quy trình vận hành.

## 7. Thêm nhánh thất bại và các điểm bàn giao

Đường thẳng dễ đọc nhưng không mô tả hết trải nghiệm. Với từng giai đoạn quan trọng, hỏi thêm: “Nếu việc này không xảy ra như dự kiến thì người dùng làm gì tiếp?”.

Trong ví dụ của Lan, cần làm rõ ít nhất các nhánh:

- Không tìm thấy phương án kịp hạn: tự giặt, mượn áo, thay trang phục hoặc dừng tìm.
- Không có khung lấy phù hợp: đổi lịch, tự mang đến hoặc chọn dịch vụ khác.
- Người lấy không đến: chờ, gọi hỗ trợ, đặt lại hoặc chuyển phương án.
- Dự kiến giao trễ: yêu cầu lựa chọn thay thế, hủy phần dịch vụ nếu còn khả thi hoặc tự tìm cách cứu tình huống.
- Nhận thiếu hay không đạt: báo vấn đề, làm lại, hoàn tiền hoặc chấp nhận giải pháp tạm thời.

Với nhánh phục hồi, ghi cả **thời gian còn lại để cứu kết quả**, không chỉ thời gian đóng yêu cầu hỗ trợ. Một phản hồi nhanh nhưng không đem lại áo dùng được trước hạn vẫn chưa đạt mục tiêu hành trình.

Các điểm bàn giao cũng cần nhìn từ phía người dùng. Ví dụ, khi nhân viên lấy đồ bàn giao cho nơi xử lý, Lan không cần biết mọi bước nội bộ, nhưng cần tin rằng số lượng và lưu ý không bị mất. Khi phát hiện lỗi, Lan cần biết ai chịu trách nhiệm tiếp tục xử lý, thay vì kể lại từ đầu ở mỗi kênh.

Nếu việc phân tích đòi hỏi chi tiết về năng lực, hệ thống và trách nhiệm nội bộ, hãy mở một service blueprint liên kết với bản đồ hành trình. Không nhồi toàn bộ quy trình hậu trường vào bản đồ tới mức không còn thấy mục tiêu người dùng.

## 8. Biến điểm đau thành cơ hội sản phẩm, chưa vội biến thành tính năng

Một điểm đau mô tả tình trạng bất lợi. Một cơ hội mô tả điều có thể cải thiện để người dùng tiến gần hơn tới kết quả. Một giải pháp là một cách cụ thể để khai thác cơ hội đó.

| Lớp | Ví dụ trong hành trình của Lan |
|---|---|
| Dữ kiện cần thu thập | Người dùng hỏi về hạn trả trước hay sau khi đặt? Có trường hợp đặt xong mới phát hiện không kịp không? |
| Vấn đề giả định | Người dùng không xác định được dịch vụ có đáp ứng hạn cần dùng trước khi cam kết |
| Cơ hội | Giúp người dùng đánh giá tính khả thi và lựa chọn phương án phù hợp trước khi đặt |
| Các hướng giải pháp | Nêu rõ thời gian dự kiến; kiểm tra hạn cần dùng; làm rõ điều kiện cam kết; đề xuất khung khả thi; hướng dẫn chọn phương án khác |
| Giả thuyết cần kiểm chứng | Thông tin về hạn trả được cung cấp đúng lúc sẽ giảm trường hợp đặt nhầm dịch vụ không phù hợp |

Để chọn điểm cần nghiên cứu hoặc cải tiến trước, xem xét:

1. **Tác động tới kết quả:** vấn đề gây bất tiện hay khiến người dùng không đạt mục tiêu?
2. **Mức độ xuất hiện:** gặp ở bao nhiêu trường hợp thuộc nhóm đang xét? Mẫu nghiên cứu cho phép nói tới đâu?
3. **Khả năng phục hồi:** còn thời gian và phương án sửa sai không?
4. **Độ chắc chắn:** có bằng chứng hay mới là suy đoán của đội?
5. **Khả năng tác động:** sản phẩm hoặc phối hợp vận hành có thể thay đổi điều gì?
6. **Chi phí và phụ thuộc:** thay đổi đòi hỏi nội dung, quy trình, dữ liệu hay năng lực cung cấp mới?

Điểm cảm xúc thấp nhất không tự động là ưu tiên cao nhất. Một lúc chờ gây khó chịu nhưng ít ảnh hưởng kết quả có thể đứng sau một lỗi ít gặp nhưng làm mất hoàn toàn cơ hội sử dụng. Ngược lại, một vấn đề nghiêm trọng nhưng chưa được xác minh có thể cần nghiên cứu trước, chưa nên đưa ngay vào kế hoạch xây dựng.

Trong lộ trình, nên liên kết khoản đầu tư với vấn đề và kết quả dự kiến, chẳng hạn “giảm đơn không phù hợp với hạn cần dùng”, thay vì chỉ ghi “thêm một màn hình chọn lịch”. Bản đồ giúp giải thích vì sao ưu tiên đó đáng làm.

## 9. Gắn chỉ báo vào hành trình mà không đánh đồng chuyển đổi với giá trị

Không phải mọi giai đoạn đều có sẵn sự kiện trong hệ thống. Nhu cầu có thể nảy sinh ngoài sản phẩm; người dùng có thể hỏi người quen trước khi truy cập. Không nên giả vờ đo được toàn bộ hành trình chỉ bằng dữ liệu ứng dụng.

Hãy kết hợp ba góc nhìn:

| Góc nhìn | Ví dụ chỉ báo | Giới hạn cần nhớ |
|---|---|---|
| Tiến triển trong hành trình | Tỷ lệ tìm được khung phù hợp, thời gian từ nhận ra nhu cầu đến chọn phương án | Có thể cần nghiên cứu hoặc khảo sát, không chỉ sự kiện số |
| Kết quả cho người dùng | Tỷ lệ đơn có đủ đồ đạt yêu cầu và được nhận trước hạn cần dùng | Phải định nghĩa tiêu chí đạt và cách xác nhận, không dùng trạng thái “đã giao” thay thế |
| Kinh doanh và vận hành | Tỷ lệ đặt thành công, giao đúng hẹn, liên hệ hỏi tiến độ, chi phí phục hồi, hoàn tiền | Một chỉ báo tốt có thể đi kèm chỉ báo khác xấu đi; cần đọc cùng nhau |

### Ví dụ tính toán để tránh chọn sai mẫu số

Giả sử một nhóm học tập có **50 đơn đã thanh toán**, tất cả đã qua hạn cần dùng và có kết quả kiểm tra đầy đủ. Trong đó:

- 44 đơn được nhận trước hạn cần dùng.
- Trong 44 đơn này, 40 đơn có đủ đồ đạt yêu cầu; 4 đơn có vấn đề chất lượng hoặc thiếu đồ.
- 6 đơn còn lại nhận trễ, nên không đạt kết quả “có đồ đạt yêu cầu trước hạn”, dù sau đó đồ có thể dùng được.

Khi đó:

```text
Tỷ lệ nhận trước hạn cần dùng = 44 / 50 = 88%
Tỷ lệ đạt kết quả mong muốn   = 40 / 50 = 80%
Tỷ lệ đạt yêu cầu trong nhóm nhận trước hạn = 40 / 44 ≈ 90,9%
```

Ba chỉ số trả lời ba câu hỏi khác nhau. Chỉ báo 90,9% không thay thế tỷ lệ đạt kết quả của toàn bộ nhóm đã thanh toán. Nếu chỉ báo cáo giao đúng hạn 88%, đội cũng bỏ qua bốn đơn đúng hạn nhưng không dùng được.

Trong dữ liệu thật, cần quy định thêm:

- **Hạn nào đang được dùng:** hạn khách cần, hay lịch doanh nghiệp hứa? Có thể đo cả hai nhưng không nhập làm một.
- **Nhóm đơn nào được tính:** cùng loại dịch vụ và cùng điều kiện; đã đủ thời gian để quan sát kết quả.
- **Cách xử lý đơn hủy, đổi hạn, thiếu phản hồi và dữ liệu chưa xác nhận:** báo rõ, không tự coi là thành công.
- **Nguồn xác nhận chất lượng:** khách xác nhận, kiểm tra vận hành hay một chỉ báo thay thế? Mỗi cách có giới hạn khác nhau.
- **Mốc thời gian và liên kết dữ liệu:** tránh tính hai lần một đơn khi người dùng đổi kênh hoặc liên hệ nhiều lần.

Nếu thử nghiệm thay đổi thông tin hạn trả trước khi đặt, hãy theo dõi cả đơn phù hợp, kết quả sử dụng, hủy đơn và tác động vận hành. Tỷ lệ đặt có thể giảm vì người dùng nhận ra dịch vụ không đáp ứng nhu cầu; điều đó không nhất thiết là kết quả xấu nếu tránh được cam kết không thể thực hiện.

## 10. Kiểm chứng và duy trì bản đồ như một công cụ làm việc

Một bản đồ có ích không phải bản đồ được trình bày đẹp nhất, mà là bản đồ giúp đội đưa ra và sửa quyết định dựa trên bằng chứng.

### Quy trình làm việc gọn

1. **Chọn quyết định cần hỗ trợ.** Ví dụ: trước khi đầu tư tính năng theo dõi, cần biết người dùng đang thiếu thông tin nào và ở thời điểm nào.
2. **Tập hợp bằng chứng hiện có trong phạm vi được phép.** Ghi nguồn, ngày, phân khúc và khoảng trống; không kéo mọi dữ liệu vào chỉ vì có thể truy cập.
3. **Dựng bản đồ giả thuyết hiện trạng.** Đưa cả giai đoạn ngoài sản phẩm và nhánh không đạt kết quả vào.
4. **Kiểm tra với trải nghiệm thực.** Cho người dùng kể một trường hợp đã xảy ra, rồi đối chiếu trình tự, bước thiếu và điểm hiểu sai. Không yêu cầu họ đồng ý với từng ô do đội soạn sẵn.
5. **Đối chiếu các nguồn.** Nếu sự kiện cho thấy ít cuộc gọi nhưng phỏng vấn cho thấy nhu cầu hỏi cao, kiểm tra kênh khác, mẫu nghiên cứu và độ đầy đủ của dữ liệu trước khi kết luận.
6. **Chọn khoảng trống đáng giải quyết nhất.** Có thể là một nghiên cứu bổ sung, một thử nghiệm nội dung hoặc một thay đổi sản phẩm và vận hành.
7. **Cập nhật sau khi có bằng chứng mới.** Lưu phiên bản, ngày, phạm vi và điều đã thay đổi; bản đồ tương lai chỉ trở thành hiện trạng khi thực tế đã thay đổi và được kiểm tra.

Product Manager có thể điều phối bản đồ; nghiên cứu và thiết kế giúp hiểu hành vi, dữ liệu giúp định nghĩa và kiểm tra chỉ báo, vận hành và hỗ trợ giúp nhận diện điểm bàn giao, kỹ thuật giúp đánh giá khả năng thay đổi. Đây không phải tài liệu chỉ một bộ phận viết rồi bàn giao đi.

Nên rà lại bản đồ khi thay đổi chính sách, kênh, quy trình hoặc nhóm người dùng mục tiêu, và khi dữ liệu thực tế mâu thuẫn với giả định quan trọng. Tần suất cập nhật phụ thuộc tốc độ thay đổi của sản phẩm, không cần sửa bản đồ chỉ để tạo hoạt động hình thức.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Bắt đầu ở lúc mở ứng dụng | Không thấy tác nhân nhu cầu và lựa chọn thay thế | Đổi “mở app giặt ủi” thành “nhận ra thiếu áo”; thêm bước tự giặt hoặc tìm dịch vụ trước lần mở app |
| Dừng ở thanh toán hoặc trạng thái hoàn tất | Đánh đồng doanh thu hay vận hành với giá trị khách nhận | Thêm bước kiểm tra đủ, sạch, khô và trước hạn; thay “đã giao = đạt” bằng điều kiện kết quả AC3 |
| Gộp nhiều người và tình huống | Những nhu cầu mâu thuẫn bị biến thành một hành trình trung bình không có thật | Tách khách lần đầu cần gấp khỏi khách đặt định kỳ nếu khác biệt làm thay đổi giai đoạn hoặc quyết định thiết kế |
| Viết quy trình nội bộ thay trải nghiệm | Người dùng biến mất sau tên phòng ban | Đổi “kho chuyển xưởng” thành mục tiêu “biết đồ và lưu ý đã được ghi nhận”; đưa trách nhiệm nội bộ sang blueprint liên kết |
| Chỉ mô tả đường thành công | Không thấy chi phí phục hồi và lý do bỏ cuộc | Thêm nhánh người lấy không đến, phương án thay thế và điểm dừng khi không còn khả năng kịp hạn |
| Ghi cảm xúc như sự thật dù chưa nghiên cứu | Đội ưu tiên theo một câu chuyện tự dựng | Đổi “khách lo lắng” thành “giả định cần kiểm chứng”; khi có lời kể thì ghi mã nguồn, thời điểm và phạm vi mẫu |
| Nhảy từ điểm đau sang một tính năng | Khóa sớm vào giải pháp chưa chắc giải quyết đúng vấn đề | Đổi “phải có theo dõi thời gian thực” thành cơ hội “biết còn kịp hạn”; kiểm chứng nội dung cam kết trước khi chọn giải pháp |
| Không có người sử dụng và cập nhật bản đồ | Bản đồ trở thành hình treo tường | Ghi quyết định được hỗ trợ, PM điều phối, phiên bản và điều kiện rà lại như thay đổi chính sách hoặc xuất hiện bằng chứng trái giả định |

## Bài thực hành

Bốn bài dưới đây có đầu vào riêng, giải được độc lập và tăng dần từ xác định phạm vi đến xử lý ngoại lệ, lập kế hoạch kiểm chứng và đánh giá kết quả. Mọi nhân vật và số liệu đều là giả định học tập, không phải dữ liệu kinh doanh thật. Hoàn thành từng bài trước khi mở đáp án.

### Bài 1. Xác định phạm vi từ kết quả

**Đầu vào:** Tối thứ Ba, Lan lần đầu cân nhắc dịch vụ lấy và giao giặt ủi. Cô cần đủ ba áo sạch, khô, dùng được trước 20:00 thứ Năm cho cuộc họp sáng thứ Sáu; có thể giao đồ tối thứ Ba và thường ở nhà 19:00–21:00.

**Đầu ra:** Viết một câu gồm người, điểm đầu, điểm cuối, kết quả mong muốn; nêu một nội dung ngoài phạm vi. Giải thích vì sao thanh toán không phải điểm cuối phù hợp.

### Bài 2. Bổ sung nhánh người lấy không đến

**Đầu vào:** Lan hẹn lấy ba áo trong khung 19:00–21:00 thứ Ba nhưng đến 21:00 vẫn chưa có người lấy. Cô vẫn cần ba áo sạch, khô trước 20:00 thứ Năm; chưa biết dịch vụ có khung thay thế hay cô có thể tự mang tới đâu.

**Đầu ra:** Lập bảng bốn dòng: phát hiện sự cố, tìm lựa chọn, đánh giá khả năng kịp hạn, kết thúc hoặc quay lại hành trình. Mỗi dòng nêu mục tiêu mới, phản ứng có thể có, thông tin cần biết. Thêm điều kiện phân biệt “còn phục hồi được” với “không còn phương án phù hợp”. Không tự coi một khung lấy mới là bảo đảm trả kịp.

### Bài 3. Thiết kế kế hoạch tìm bằng chứng

**Đầu vào:** Đội dịch vụ giặt ủi chưa nghiên cứu hai giả định: khách lần đầu cần biết hạn trả trước khi đặt; trạng thái hiện tại không giúp khách biết còn kịp hạn. Đội có thể xin phép phỏng vấn người từng cân nhắc dịch vụ và khai thác các bản ghi hỗ trợ được phép sử dụng, nhưng chưa có kết quả nào để kết luận.

**Đầu ra:** Tạo bảng hai hàng, mỗi hàng có giả định, nhóm cần tìm hiểu, nguồn bằng chứng, câu hỏi không dẫn dắt và dấu hiệu khiến đội phải sửa giả định. Kết thúc bằng một câu quyết định cần trì hoãn cho tới khi có bằng chứng; không biến kế hoạch thành khẳng định nhu cầu đã được chứng minh.

### Bài 4. Báo cáo kết quả mà không giấu phần chưa biết

**Đầu vào:** Một nhóm gồm 60 đơn đã thanh toán, cùng loại dịch vụ, không hủy và đều đã qua hạn cần dùng. Có 51 đơn nhận trước hạn: 48 đơn xác nhận đủ đồ đạt yêu cầu, 3 đơn chưa xác nhận chất lượng. Chín đơn còn lại nhận trễ. Trong cả nhóm, 54 đơn được lấy đúng khung, không có khách chủ động đổi khung; tổng chi phí phục hồi ghi nhận đầy đủ là 1.200.000 đồng, đơn không cần phục hồi có chi phí bằng 0.

**Đầu ra:** Báo cáo tỷ lệ nhận trước hạn, tỷ lệ đã xác nhận đạt kết quả trên toàn nhóm và tỷ lệ chưa xác nhận. Định nghĩa và tính một chỉ báo tiến trình, một chỉ báo chi phí để theo dõi đánh đổi. Nêu cách xử lý 3 đơn chưa xác nhận và quy tắc áp dụng nếu nhóm sau có hủy hoặc đổi hẹn.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:** “Từ khi Lan nhận ra thiếu áo tối thứ Ba đến khi kiểm tra có đủ ba áo sạch, khô, dùng được trước 20:00 thứ Năm, để sẵn sàng cho cuộc họp sáng thứ Sáu.” Giặt định kỳ của khách lâu năm nằm ngoài phạm vi. Không dừng ở xác nhận thanh toán hay thông báo giao hàng vì các mốc này chưa chứng minh áo đã dùng được trong thời gian Lan cần.

**Bài 2:** Một nhánh phục hồi phù hợp là:

| Bước | Mục tiêu mới của Lan | Phản ứng có thể có | Thông tin cần biết |
|---|---|---|---|
| Phát hiện sự cố | Biết khung hẹn đã bị lỡ và chuyện gì đang xảy ra | Kiểm tra tin nhắn, gọi hỏi | Người lấy đang tới hay không thể tới; không mặc định Lan chỉ chờ trong app |
| Tìm lựa chọn | Tìm cách tiếp tục còn khả thi | Hỏi khung khác, tìm nơi tự mang đến hoặc chọn phương án khác | Giờ nhận thay thế, địa điểm, chi phí và năng lực hoàn thành |
| Đánh giá lại | Xác định còn cơ hội có áo trước hạn | So sánh thời gian còn lại với từng lựa chọn | Thời điểm đồ có thể dùng được và khả năng Lan nhận trong khoảng có mặt |
| Kết thúc hoặc quay lại | Giữ kết quả mong muốn làm đích | Chọn phương án khả thi, hoặc ghi không đạt và tìm giải pháp tạm | Điều kiện thực tế đã xác nhận; ai tiếp tục xử lý nếu dịch vụ còn tham gia |

Còn phục hồi được khi có ít nhất một phương án khả thi đưa đủ áo dùng được tới Lan trước 20:00 thứ Năm và phù hợp giờ cô có mặt. Nếu chưa biết năng lực trả thì ghi chưa xác nhận; nếu không còn phương án phù hợp thì ghi không đạt. Phản hồi hỗ trợ nhanh hoặc đặt được khung lấy mới không tự khôi phục kết quả.

**Bài 3:** Hai hướng kiểm chứng tham khảo là:

| Giả định | Nhóm và nguồn bằng chứng | Câu hỏi không dẫn dắt | Dấu hiệu phải sửa giả định |
|---|---|---|---|
| Cần biết hạn trả trước khi đặt | Người gần đây cân nhắc dịch vụ, gồm người đặt và người không tiếp tục; lời kể và thông tin họ đã xem nếu được phép | “Ở lần đó, bạn đã kiểm tra những thông tin nào trước khi quyết định?” | Người trong nhóm đã biết đủ hạn trả nhưng không tiếp tục vì giá hoặc giờ lấy; khi đó phải tách nguyên nhân, không gán mọi lượt rời đi cho thiếu hạn trả |
| Trạng thái không giúp biết còn kịp hạn | Người gần đây phải hỏi tiến độ; đối chiếu lời kể, trạng thái họ đã thấy và bản ghi hỗ trợ được phép dùng | “Lần gần nhất bạn phải hỏi tiến độ, chuyện gì xảy ra ngay trước đó và bạn cần biết điều gì?” | Khách đã biết thời gian dự kiến nhưng gọi để đổi địa chỉ hoặc xác nhận số đồ; giả định thiếu thông tin tiến độ chưa giải thích được trường hợp đó |

Không hỏi “Nếu có lịch trả rõ ràng thì bạn sẽ đặt nhiều hơn đúng không?” vì câu hỏi gợi sẵn giải pháp và câu trả lời mong muốn. Số cuộc gọi có thể giúp ước lượng phạm vi nhưng riêng nó không xác nhận nguyên nhân. Trì hoãn quyết định xây theo dõi thời gian thực cho tới khi biết khoảng trống thông tin và thời điểm cần giải quyết; bằng chứng trái giả định giúp sửa phạm vi chứ không nhất thiết phủ định nhu cầu của mọi khách hàng.

**Bài 4:** Các phép tính cho cùng nhóm 60 đơn là:

- Nhận trước hạn cần dùng: 51/60 = **85%**. Đây chưa phải tỷ lệ đạt kết quả vì còn ba đơn chưa xác nhận chất lượng.
- Đã xác nhận đạt kết quả trên toàn nhóm: 48/60 = **80%**; chưa xác nhận: 3/60 = **5%**; nhận trễ nên không đạt: 9/60 = **15%**. Tổng ba trạng thái kết quả bằng 100%, không bỏ âm thầm phần chưa biết.
- Tiến trình: lấy đúng khung trong các đơn đã đến hạn lấy của nhóm = 54/60 = **90%**. Việc chọn cùng nhóm giúp liên kết bước bàn giao với kết quả; không dùng tỷ lệ này thay kết quả cuối.
- Theo dõi đánh đổi: chi phí phục hồi trung bình trên mỗi đơn trong nhóm = 1.200.000/60 = **20.000 đồng/đơn**. Mẫu số gồm cả đơn không phát sinh phục hồi, để thấy chi phí toàn hành trình thay vì chỉ nhìn tốc độ.

Cần tiếp tục xác nhận ba đơn, không tự coi chúng đạt hay không đạt. Trong khi chưa xác nhận, tỷ lệ đạt cuối cùng của nhóm nằm từ 80% đến 85% theo dữ kiện đã cho. Nhóm sau phải công bố quy tắc cho đơn hủy, đổi hạn hoặc khách đổi hẹn, giữ cả mốc gốc và mốc thay đổi để tránh làm đẹp số liệu; không loại đơn sau khi biết kết quả. Có thể thêm chất lượng và hủy đơn vào bộ chỉ báo theo dõi. Không có một bộ chỉ báo duy nhất đúng cho mọi đội; điều cần giữ là mục tiêu người dùng, mẫu số rõ ràng và khả năng phát hiện đánh đổi.

</details>

## Câu hỏi tự kiểm tra

1. Một nhóm nội bộ thống nhất bản đồ hiện trạng nhưng chưa tiếp xúc người dùng. Bản đồ đó có thể được coi là dữ kiện đã xác nhận không? Vì sao?
2. Phễu cho biết tỷ lệ thanh toán tăng. Customer journey còn phải kiểm tra điều gì để đánh giá giá trị người dùng?
3. “Điện thoại” và “gọi hỏi giờ giao sau khi thấy trạng thái không đổi” khác nhau thế nào về kênh và điểm chạm?
4. Tại sao điểm cảm xúc thấp nhất không tự động là ưu tiên cao nhất trong lộ trình?
5. Điều gì có thể xảy ra khi làm rõ hạn trả trước khi đặt khiến tỷ lệ đặt giảm? Cần xem thêm gì trước khi kết luận thử nghiệm thất bại?
6. Khi nào nên tách bản đồ theo nhóm người dùng, và khi nào nên mở service blueprint thay vì thêm mọi chi tiết vào journey map?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. **Chưa.** Sự đồng thuận chỉ tạo bản đồ giả thuyết hiện trạng; cần gắn nhãn giả định và kiểm tra với các trải nghiệm thực vì đội có thể cùng chia sẻ một hiểu lầm.
2. Cần kiểm tra người dùng có nhận được kết quả dùng được đúng bối cảnh và hạn hay không, cùng các bước ngoài sản phẩm và nhánh phục hồi. Thanh toán tăng chỉ xác nhận một mốc giao dịch, có thể đi kèm nhiều cam kết không thực hiện được.
3. Điện thoại là **kênh**; cuộc gọi hỏi giờ giao tại thời điểm cụ thể là **điểm chạm** trên kênh đó. Điểm chạm cho thấy mục tiêu và lý do tương tác nên giúp tìm khoảng trống rõ hơn tên kênh đơn thuần.
4. Cảm xúc chỉ là một lớp thông tin, còn ưu tiên phụ thuộc ảnh hưởng tới kết quả, phạm vi, độ chắc chắn và khả năng phục hồi. Một sự cố ít gặp nhưng khiến người dùng mất hoàn toàn cơ hội sử dụng có thể cần xử lý trước sự chờ đợi khó chịu nhưng không hại kết quả.
5. Người dùng có thể nhận ra dịch vụ không kịp hạn và tránh một đơn không phù hợp. Cần xem tỷ lệ đơn phù hợp, kết quả sử dụng, hủy hoặc hoàn tiền và chi phí vận hành; cũng cần kiểm tra nội dung mới có gây hiểu nhầm hay cản nhầm người có nhu cầu phù hợp không.
6. Tách bản đồ khi khác biệt về người, hoàn cảnh hoặc bước đi làm thay đổi quyết định thiết kế, chẳng hạn cần gấp so với đặt định kỳ. Mở blueprint liên kết khi cần phân tích hoạt động tiền tuyến, hậu trường, hệ thống và trách nhiệm bàn giao; làm vậy giữ journey map tập trung vào trải nghiệm người dùng.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ người thực hiện, hoàn cảnh khởi phát và quyết định mà bản đồ hỗ trợ.
- [ ] Điểm đầu bao gồm lúc nhu cầu xuất hiện; mọi phần bị loại khỏi phạm vi đều được ghi rõ.
- [ ] Điểm cuối có điều kiện kiểm tra kết quả dùng được, không chỉ thanh toán hoặc trạng thái hoàn tất.
- [ ] Mỗi giai đoạn có mục tiêu và hành động của người dùng, gồm cả bước ngoài sản phẩm nếu có.
- [ ] Phân biệt được điểm chạm cụ thể với kênh; điểm bàn giao không làm mất số lượng hoặc thông tin cần thiết.
- [ ] Mọi điểm đau và cảm xúc có nguồn, phạm vi và thời điểm, hoặc được gắn nhãn giả định/chưa biết.
- [ ] Có nhánh thất bại quan trọng, điều kiện phục hồi kịp hạn và điểm dừng khi không còn phương án.
- [ ] Cơ hội được viết theo vấn đề và kết quả; không biến giả thuyết giải pháp thành kết luận đã được kiểm chứng.
- [ ] Chỉ báo có tử số, mẫu số, nhóm quan sát và quy tắc cho đổi hẹn, hủy, dữ liệu chưa xác nhận; có chỉ báo theo dõi đánh đổi.
- [ ] Bản chia sẻ không chứa dữ liệu cá nhân không cần thiết; ghi chủ trì, phiên bản và điều kiện cập nhật khi có bằng chứng mới.

## Kết luận

Lập customer journey là làm rõ một người, trong một hoàn cảnh cụ thể, đi từ nhận ra nhu cầu đến đạt kết quả như thế nào. Bản đồ tốt giữ được cả phần ngoài sản phẩm, những điểm bàn giao và các nhánh không thành công; đồng thời nói rõ đâu là dữ kiện, đâu là điều chưa biết.

Trước khi dùng bản đồ để đề xuất ưu tiên, hãy trả lời ba câu hỏi: **người dùng thực sự cần đạt điều gì, điều gì đang cản họ, và bằng chứng nào cho thấy việc giải quyết cản trở đó đáng làm?** Khi ba câu trả lời rõ ràng, hành trình trở thành nền tảng cho kiểm chứng giả thuyết và phát triển sản phẩm, thay vì chỉ là một sơ đồ đẹp.

## Tài liệu tham khảo

1. [Nielsen Norman Group — Journey Mapping 101](https://www.nngroup.com/articles/journey-mapping-101/). Tra cứu cấu phần của journey map, vai trò của người thực hiện và tình huống, cùng khác biệt với user flow và service blueprint.
2. [GOV.UK Service Manual — Creating an experience map](https://www.gov.uk/service-manual/user-research/creating-an-experience-map). Tra cứu cách tổng hợp trải nghiệm thành các giai đoạn, tách nhóm khi hành trình khác nhau và rà soát bản đồ với đội.
3. [GOV.UK Service Manual — Researching user experiences](https://www.gov.uk/service-manual/user-research/researching-user-experiences). Tra cứu cách thu thập trải nghiệm theo thời gian bằng thẻ sự kiện, phân biệt việc đã xảy ra với ý tưởng cải thiện và lưu dấu vết nghiên cứu.
