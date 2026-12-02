# Quan sát từ hạ tầng đến dịch vụ và trải nghiệm người dùng

Một máy chủ còn nhiều CPU trống không đảm bảo khách hàng đăng nhập được. Một API trả về HTTP 200 cũng không đảm bảo giao diện đã hiển thị kết quả đúng. Ngược lại, CPU tăng cao có thể chỉ là hệ quả bình thường của một chiến dịch bán hàng thành công.

Để vận hành hệ thống dựa trên dữ liệu, cần nối các lớp quan sát: tài nguyên đang chạy, dịch vụ đang xử lý, các phụ thuộc liên quan và kết quả người dùng thực sự nhận được. Datadog cung cấp các khả năng thu thập và phân tích dữ liệu ở nhiều lớp. Trong module này, trọng tâm là kết hợp metrics, logs, APM traces, dashboard và cảnh báo; đồng thời giữ ngữ cảnh tag nhất quán và kiểm soát chi phí thu thập.

Bài học sử dụng hành trình tạo đơn hàng làm ví dụ để trả lời một câu hỏi xuyên suốt: **Từ một biểu hiện bất thường ở một lớp, làm thế nào tìm đúng dữ liệu ở lớp tiếp theo?**

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái tài nguyên, sức khỏe dịch vụ và trải nghiệm người dùng.
- Lập bản đồ một hành trình người dùng qua các thành phần liên quan.
- Chọn tín hiệu phù hợp cho từng lớp quan sát.
- Giải thích vì sao một lớp khỏe chưa đủ để kết luận toàn hành trình khỏe.
- Kết nối dữ liệu theo dịch vụ, môi trường, phiên bản và thời gian.
- Xác định khoảng trống instrumentation và ưu tiên thu thập theo giá trị điều tra.

Bạn chưa cần triển khai một hệ thống thu thập hoàn chỉnh. Kiến thức cơ bản về HTTP, backend và cơ sở dữ liệu đủ để thực hiện các bài tập tư duy trong bài.

## 2. Ba góc nhìn có liên hệ nhưng không thay thế nhau

### Hạ tầng: hệ thống có tài nguyên và nền tảng để chạy không?

Góc nhìn hạ tầng bao gồm máy chủ, container, mạng, đĩa và các tài nguyên nền tảng liên quan. Nó giúp nhận biết giới hạn hoặc trạng thái bất thường như thiếu bộ nhớ, đĩa gần đầy, container khởi động lại hoặc tài nguyên bị tranh chấp.

Tín hiệu hạ tầng thường trả lời “thành phần đang chạy trong điều kiện nào?”. Nó chưa mô tả đầy đủ chức năng mà người dùng đang sử dụng.

### Dịch vụ: công việc được xử lý như thế nào?

Góc nhìn dịch vụ tập trung vào request, thao tác, hàng đợi, lỗi, thời gian xử lý và các lời gọi phụ thuộc. Một dịch vụ có thể chạy trên nhiều instance; một instance cũng có thể hỗ trợ nhiều loại công việc.

Ví dụ, cùng một nhóm backend có thể xử lý API đọc sản phẩm rất nhanh nhưng API tạo đơn hàng rất chậm. Số trung bình của toàn nhóm dễ che khác biệt này.

### Trải nghiệm người dùng: kết quả thực nhận là gì?

Góc nhìn trải nghiệm quan tâm đến khả năng hoàn thành tác vụ, thời gian chờ và lỗi mà người dùng gặp. Dữ liệu có thể đến từ ứng dụng phía người dùng, kiểm tra chủ động hoặc các sự kiện kết quả được thiết kế phù hợp.

Một trang tải HTML thành công nhưng JavaScript lỗi khiến nút thanh toán không hoạt động vẫn là trải nghiệm thất bại. Request backend thành công chỉ xác nhận một phần của hành trình.

| Góc nhìn | Câu hỏi tiêu biểu | Ví dụ tín hiệu | Điều chưa thể kết luận chỉ từ lớp đó |
| --- | --- | --- | --- |
| Hạ tầng | Tài nguyên có đang chịu áp lực không? | CPU, bộ nhớ, I/O, trạng thái container | Người dùng có hoàn thành tác vụ không |
| Dịch vụ | Request hoặc công việc đang được xử lý ra sao? | Lưu lượng, lỗi, độ trễ, span, độ sâu hàng đợi | Toàn bộ thời gian chờ và lỗi phía giao diện |
| Trải nghiệm | Người dùng có đạt kết quả mong muốn không? | Lỗi frontend, thời gian tương tác, kết quả tác vụ | Thành phần hạ tầng cụ thể gây vấn đề |

## 3. Bắt đầu bằng một hành trình cụ thể

“Quan sát toàn hệ thống” là mục tiêu quá rộng để thiết kế bước đầu. Hãy chọn một hành trình có ý nghĩa, chẳng hạn người dùng đặt hàng.

```mermaid
flowchart LR
    U[Người dùng] --> F[Trình duyệt hoặc ứng dụng]
    F --> E[CDN / gateway]
    E --> O[order-api]
    O --> D[(Cơ sở dữ liệu)]
    O --> P[Dịch vụ thanh toán]
    O --> Q[Hàng đợi]
    Q --> W[Worker xử lý tiếp]
```

Sau đó làm rõ kết quả mong muốn:

- Người dùng nhìn thấy kết quả tạo đơn hàng trong thời gian phù hợp.
- Đơn hàng được ghi nhận đúng một lần theo thiết kế nghiệp vụ.
- Nếu có xử lý nền, trạng thái hoàn tất cuối cùng được cập nhật đúng.
- Khi thất bại, hệ thống trả thông tin phù hợp và không để trạng thái dữ liệu mơ hồ.

Bản đồ nên thể hiện cả phần xử lý đồng bộ lẫn bất đồng bộ. Nếu API chỉ tiếp nhận công việc vào hàng đợi, thời gian phản hồi API không đại diện cho thời gian hoàn tất công việc.

### Ba mốc thành công có thể khác nhau

```text
Mốc A: API chấp nhận yêu cầu.
Mốc B: Công việc nghiệp vụ hoàn tất.
Mốc C: Người dùng nhận biết kết quả đúng trên giao diện.
```

Ví dụ, HTTP 202 có thể chỉ biểu thị yêu cầu đã được tiếp nhận để xử lý sau. Nếu dashboard chỉ theo dõi mốc A, hệ thống vẫn có thể trông khỏe khi hàng đợi tồn đọng và mốc B kéo dài. Nếu giao diện không cập nhật kết quả, mốc C có thể thất bại dù mốc B đã thành công.

Định nghĩa rõ các mốc này trước khi chọn metric hoặc đặt cảnh báo.

## 4. Quan sát lớp hạ tầng

Datadog có thể nhận dữ liệu hạ tầng qua Agent và các integration phù hợp với môi trường. Cách thu thập cụ thể tùy nền tảng triển khai; không phải mọi chỉ số đều có sẵn ngay khi kết nối một nguồn.

### Chọn tín hiệu theo loại giới hạn

| Tài nguyên hoặc thành phần | Tín hiệu nên xem xét | Câu hỏi điều tra |
| --- | --- | --- |
| CPU | Mức sử dụng, dấu hiệu giới hạn CPU khi môi trường có hỗ trợ đo | Công việc có thiếu thời gian xử lý không? |
| Bộ nhớ | Mức sử dụng, giới hạn, lỗi hết bộ nhớ, khởi động lại | Ứng dụng có bị áp lực hoặc bị kết thúc do bộ nhớ không? |
| Đĩa và I/O | Dung lượng, độ trễ I/O, hoạt động đọc ghi | Công việc có phải chờ lưu trữ không? |
| Mạng | Lưu lượng, lỗi hoặc dấu hiệu mất kết nối có thể thu thập | Có vấn đề trên đường giao tiếp không? |
| Container hoặc tiến trình | Trạng thái chạy, số lần restart, số instance sẵn sàng | Năng lực phục vụ có bị thay đổi không? |

Đây là các nhóm câu hỏi, không phải danh sách bắt buộc cho mọi hệ thống. Một dịch vụ dùng nền tảng được quản lý có thể không truy cập được toàn bộ chỉ số của máy chủ bên dưới. Khi đó, cần sử dụng dữ liệu mà nền tảng cung cấp và hiểu giới hạn quan sát.

### Đừng chỉ xem trung bình toàn nhóm

Giả sử chín instance hoạt động bình thường và một instance có bộ nhớ gần giới hạn. Biểu đồ trung bình có thể không nổi bật, trong khi người dùng được điều phối tới instance đó gặp lỗi.

Khi dịch vụ có biểu hiện bất thường, có thể cần phân tách theo instance, node, vùng chạy hoặc một chiều triển khai phù hợp. Tuy nhiên, tên instance và pod thường thay đổi. Sức khỏe của dịch vụ phải được theo dõi ở mức ổn định hơn, sau đó mới dùng thực thể hạ tầng để điều tra chi tiết.

### Tài nguyên cao cần được đọc cùng kết quả dịch vụ

CPU cao trong lúc thông lượng tăng, độ trễ ổn định và không có lỗi có ý nghĩa khác với CPU cao đi kèm độ trễ tăng và xử lý không kịp. Ngược lại, CPU thấp không loại trừ chờ mạng, chờ khóa hoặc chờ kết nối.

Tín hiệu hạ tầng nên được đối chiếu với lưu lượng, độ trễ và lỗi thay vì dùng riêng để phán đoán tác động.

## 5. Quan sát lớp dịch vụ và phụ thuộc

Ở lớp dịch vụ, các câu hỏi đầu tiên thường là:

- Có bao nhiêu công việc đi vào và bao nhiêu công việc hoàn tất?
- Mất bao lâu để xử lý?
- Bao nhiêu công việc thất bại theo định nghĩa đã thống nhất?
- Thời gian hoặc lỗi tập trung ở thao tác nào?

### Phân tách theo thao tác có ý nghĩa

Hai route trong cùng một dịch vụ có thể có đặc điểm khác nhau. API tìm kiếm có thể gọi một hệ thống tìm kiếm; API tạo đơn hàng có thể ghi cơ sở dữ liệu và gọi thanh toán. Chỉ xem độ trễ tổng của dịch vụ có thể làm lẫn hai nhóm.

Tên route nên biểu diễn một mẫu thao tác ổn định, chẳng hạn `/orders/{id}`, thay vì tạo một chiều metric riêng cho từng URL chứa mã đơn hàng. Cách chuẩn hóa cụ thể phụ thuộc instrumentation và dữ liệu được thu thập.

### Dùng APM traces để xem thao tác đã được instrument

Một trace có thể cho thấy request đi từ gateway tới `order-api`, rồi gọi cơ sở dữ liệu và dịch vụ thanh toán. Các span biểu diễn thao tác đã được instrument cùng thời gian và thuộc tính liên quan.

```text
POST /orders
└─ order-api
   ├─ đọc trạng thái giỏ hàng
   ├─ gọi dịch vụ thanh toán
   └─ ghi đơn hàng
```

Nếu phần gọi thanh toán kéo dài, đó là nơi cần kiểm tra tiếp. Cần đối chiếu với dữ liệu của dịch vụ thanh toán và các điều kiện giao tiếp; không kết luận ngay phần mềm phía thanh toán là nguyên nhân.

Trace còn có thể thiếu đoạn nếu chưa có instrumentation hoặc ngữ cảnh không được truyền qua. Một lời gọi không xuất hiện trong trace không chứng minh rằng nó không xảy ra.

### Dùng logs để bổ sung nội dung sự kiện

Traces cho biết cấu trúc thao tác; logs có thể bổ sung loại lỗi, trạng thái nghiệp vụ hoặc lý do một nhánh xử lý được chọn.

Ví dụ minh họa:

```json
{
  "timestamp": "2026-02-10T08:15:12Z",
  "env": "production",
  "service": "order-api",
  "version": "2.4.0",
  "level": "warn",
  "message": "Payment response exceeded the expected wait time",
  "dependency": "payment-api",
  "operation": "create_order"
}
```

Bản ghi này cho biết ứng dụng đã ghi nhận một điều kiện chờ trong thao tác tạo đơn hàng. Nó không tự cho biết khách hàng có nhìn thấy lỗi hay hệ thống đã retry thành công sau đó. Cần đọc cùng kết quả request và trạng thái nghiệp vụ.

### Không bỏ qua hàng đợi và xử lý nền

Nếu API đẩy công việc vào hàng đợi, cần quan sát cả tốc độ tiếp nhận, tốc độ xử lý, số việc đang chờ, tuổi công việc và kết quả cuối cùng theo khả năng đo của hệ thống.

Hàng đợi còn ít công việc chưa chắc tốt nếu worker đã ngừng nhận toàn bộ đầu vào. Tương tự, số công việc tăng có thể là đợt tải ngắn bình thường hoặc dấu hiệu worker xử lý không kịp. Cần đọc cùng lưu lượng và thời gian chờ thực tế.

## 6. Quan sát trải nghiệm người dùng

Từ góc nhìn người dùng, thời gian chờ có thể bao gồm nhiều phần ngoài thời gian xử lý backend:

```text
Thao tác người dùng
→ xử lý ở ứng dụng phía người dùng
→ phân giải tên và thiết lập kết nối khi cần
→ truyền request
→ xử lý ở các thành phần phía máy chủ
→ truyền dữ liệu về
→ xử lý và hiển thị kết quả
```

Các phần có thể chồng lấn hoặc diễn ra nhiều lần tùy ứng dụng. Không cộng tùy ý các số liệu từ nhiều công cụ để suy ra một tổng thời gian nếu chúng đo các khoảng khác nhau.

### Dữ liệu từ người dùng thực

Real User Monitoring, thường gọi là RUM, là cách thu thập dữ liệu từ hoạt động thực trên ứng dụng phía người dùng khi đã được tích hợp phù hợp. Trong Datadog, nhóm khả năng này có thể hỗ trợ quan sát hiệu năng và lỗi phía client.

Ví dụ câu hỏi:

- Người dùng ở một vùng có thời gian tải hoặc tương tác chậm hơn không?
- Phiên bản frontend mới có thêm lỗi JavaScript không?
- Tác vụ nào thường bị gián đoạn trước khi hoàn tất?

Dữ liệu thu được phụ thuộc SDK, cấu hình, nền tảng, sampling, sự cho phép cần thiết và điều kiện thực tế của client. Không nên coi tập dữ liệu quan sát được là mặc nhiên đại diện đầy đủ cho mọi người dùng.

### Kiểm tra chủ động

Synthetic monitoring là cách chạy các kiểm tra được định nghĩa trước, chẳng hạn gọi một endpoint hoặc mô phỏng một hành trình trong điều kiện xác định.

Nó hữu ích để kiểm tra định kỳ từ các điểm quan sát đã chọn, kể cả khi lưu lượng người dùng thật thấp. Tuy nhiên, một kịch bản chạy thành công không chứng minh mọi trình duyệt, mạng và trạng thái tài khoản đều có trải nghiệm tốt.

| Nguồn dữ liệu trải nghiệm | Giá trị chính | Giới hạn cần nhớ |
| --- | --- | --- |
| Người dùng thực | Phản ánh hoạt động của các phiên được thu thập | Phụ thuộc mức bao phủ và chất lượng dữ liệu |
| Kiểm tra chủ động | Lặp lại được kịch bản trong điều kiện xác định | Chỉ kiểm tra những kịch bản và điều kiện đã thiết kế |
| Metrics backend | Cho thấy việc xử lý phía dịch vụ | Không bao phủ đầy đủ lỗi và thời gian phía client |
| Sự kiện kết quả nghiệp vụ | Xác nhận các mốc như đơn hàng hoàn tất | Phải định nghĩa đúng mốc và thiết kế ghi nhận đáng tin cậy |

### Thành công kỹ thuật và thành công nghiệp vụ

Một request trả HTTP 200 có thể chứa kết quả “không thể tạo đơn hàng”. Ngược lại, người dùng có thể đóng trang ngay sau khi backend đã tạo đơn thành công. Do đó, cần tách kết quả giao tiếp, kết quả xử lý và kết quả người dùng quan sát.

Khi xây dựng tỷ lệ thành công, hãy ghi rõ mẫu số và tử số. Ví dụ, “số lượt tạo đơn hoàn tất chia cho số lượt bắt đầu hợp lệ” khác với “số HTTP 2xx chia cho tổng request”. Hai tỷ lệ phục vụ hai câu hỏi khác nhau.

## 7. Kết nối các lớp bằng ngữ cảnh chung

Một hành trình đi qua nhiều công nghệ cần các thuộc tính đủ nhất quán để chuyển điểm nhìn.

### Ngữ cảnh ổn định

Các thuộc tính thường hữu ích gồm:

```text
env:production
service:order-api
version:2.4.0
team:commerce
region:ap-southeast-1
```

Bộ tag `env`, `service`, `version` giúp xác định môi trường, dịch vụ và phiên bản khi được gắn đúng ở các nguồn liên quan. Các dịch vụ khác nhau có thể có phiên bản khác nhau. Phiên bản frontend `web-8.2` không cần trùng giá trị với phiên bản backend `2.4.0`; điều cần thiết là biết giá trị đó thuộc thành phần nào và lần triển khai nào.

### Ngữ cảnh của một lần xử lý

Request ID hoặc trace context có thể hỗ trợ nối những sự kiện thuộc cùng một lần xử lý. Việc nối tự động phụ thuộc instrumentation, định dạng tương thích và chính sách thu thập.

Đối với tác vụ bất đồng bộ, cần thiết kế việc truyền ngữ cảnh hoặc sử dụng mã tham chiếu phù hợp. Không mặc nhiên giả định một trace HTTP sẽ tự bao phủ toàn bộ công việc xử lý nhiều phút sau qua hàng đợi.

### Ngữ cảnh thời gian

Khi chuyển giữa các nguồn, giữ đúng khoảng thời gian và múi giờ. Đồng thời biết rằng dữ liệu có thể đến muộn hoặc timestamp ở nguồn có sai lệch.

Một sự kiện frontend lúc 08:15 UTC không nên được so với log backend ở một khoảng cục bộ khác mà không chuyển đổi rõ ràng. Khi chia sẻ điều tra, ghi khoảng thời gian tuyệt đối giúp người khác tái hiện tốt hơn.

### Ngữ cảnh topology

Dịch vụ chạy ở đâu và phụ thuộc vào gì có thể thay đổi theo triển khai hoặc tự động co giãn. Bản đồ phụ thuộc phải được đọc theo dữ liệu quan sát và khoảng thời gian liên quan. Một đường nối bị thiếu có thể do thiếu dữ liệu, không nhất thiết là không có phụ thuộc.

## 8. Hai tình huống cho thấy cần nhiều lớp

### Tình huống A: hạ tầng bình thường, người dùng vẫn không tạo đơn được

Sau một lần triển khai frontend, CPU, bộ nhớ và độ trễ backend không thay đổi đáng kể. Số request tạo đơn lại giảm. Người dùng phản ánh bấm nút nhưng không thấy phản hồi.

Một hướng điều tra hợp lý:

1. Xác định phiên bản frontend, môi trường và khoảng thời gian bắt đầu phản ánh.
2. Kiểm tra dữ liệu lỗi phía client và các thao tác liên quan nếu đã được thu thập.
3. Đối chiếu số lần bắt đầu tác vụ với số request thực sự tới backend.
4. Kiểm tra sự khác biệt theo phiên bản hoặc nhóm môi trường client có dữ liệu đáng tin cậy.
5. Xác nhận sau hành động rằng người dùng tiếp tục gửi được yêu cầu và hoàn tất tác vụ.

Giả sử phát hiện JavaScript lỗi trước bước gửi request. Khi đó, backend bình thường là điều có thể hiểu được: request chưa tới backend. Cảnh báo chỉ dựa trên tỷ lệ lỗi backend sẽ khó phát hiện trường hợp này.

Cần kiểm tra cả khả năng đường thu thập phía client gặp vấn đề. Không có sự kiện thao tác chưa đủ để kết luận không có người dùng thao tác.

### Tình huống B: một phần hạ tầng gặp vấn đề, trải nghiệm suy giảm theo một nhóm request

Một node có dấu hiệu I/O chậm. Một số instance dịch vụ chạy trên node đó có độ trễ cao hơn, trong khi trung bình toàn cụm chỉ tăng nhẹ.

Hướng điều tra:

1. Xác định mức tăng độ trễ theo dịch vụ, route và nhóm instance.
2. Liên hệ các instance chậm với node hoặc tài nguyên chung trong khoảng thời gian sự cố.
3. Đối chiếu traces, logs và chỉ số I/O liên quan.
4. Kiểm tra tác động người dùng để xác định ưu tiên xử lý.
5. Sau hành động phù hợp với quy trình, theo dõi cả tài nguyên lẫn kết quả dịch vụ.

Sự trùng thời điểm giữa I/O chậm và độ trễ tăng là manh mối. Cần thêm bằng chứng để loại trừ lời giải thích khác như request nặng hơn chỉ đi vào nhóm đó.

Hai tình huống cho thấy hướng điều tra có thể bắt đầu ở bất kỳ lớp nào. Giá trị nằm ở khả năng đi qua các lớp mà vẫn giữ đúng phạm vi và phân biệt quan sát với giả thuyết.

## 9. Thiết kế dashboard từ hành trình đến thành phần

Một dashboard phục vụ vận hành nên giúp người xem trả lời lần lượt:

1. Người dùng có đang gặp tác động không?
2. Dịch vụ hoặc thao tác nào có dấu hiệu bất thường?
3. Phụ thuộc và tài nguyên liên quan đang ở trạng thái nào?
4. Có thay đổi triển khai hoặc cấu hình nào cần kiểm tra?

Có thể tổ chức nội dung theo bảng sau:

| Nhóm thông tin | Ví dụ | Cách dùng |
| --- | --- | --- |
| Kết quả hành trình | Tỷ lệ hoàn tất tác vụ, thời gian chờ kết quả | Xác định tác động |
| Dịch vụ | Lưu lượng, lỗi, độ trễ theo thao tác | Thu hẹp phạm vi |
| Phụ thuộc | Thời gian gọi, lỗi, hàng đợi, pool | Kiểm tra cơ chế gây chậm hoặc lỗi |
| Hạ tầng | Tài nguyên, restart, năng lực phục vụ | Tìm giới hạn hoặc trạng thái bất thường |
| Thay đổi | Mốc triển khai, phiên bản | Đặt giả thuyết liên quan thay đổi |

Các biểu đồ đặt cạnh nhau cần dùng phạm vi thời gian và bộ lọc phù hợp. Một biểu đồ production cạnh một biểu đồ tổng mọi môi trường có thể tạo cảm giác liên quan dù chúng không đo cùng tập hoạt động.

Không bắt buộc nhét mọi chi tiết lên một màn hình. Dashboard tổng nên giúp định hướng; dữ liệu chi tiết phục vụ kiểm tra giả thuyết cụ thể.

## 10. Cảnh báo cần phản ánh tác động và khả năng hành động

Có thể thiết kế các nhóm cảnh báo bổ sung nhau:

- Cảnh báo về kết quả hoặc trải nghiệm: tác vụ thất bại, độ trễ cao kéo dài.
- Cảnh báo về nguy cơ thành phần: tài nguyên gần giới hạn hoặc hàng đợi tích lũy.
- Cảnh báo về chất lượng quan sát: nguồn quan trọng ngừng gửi dữ liệu theo điều kiện đã xác định.

Ngưỡng, cửa sổ đánh giá và mức ưu tiên phải gắn với mục tiêu dịch vụ. Một hệ thống batch chạy theo lịch không nên được diễn giải giống API có lưu lượng liên tục.

Thông báo cần chỉ rõ môi trường, dịch vụ, tác động dự kiến, nhóm phụ trách và bước kiểm tra ban đầu. Nếu cảnh báo tài nguyên chưa thể hiện tác động người dùng, hãy mô tả nó là nguy cơ cần kiểm tra thay vì khẳng định một sự cố người dùng đã xảy ra.

## 11. Chọn độ sâu quan sát theo giá trị và chi phí

Quan sát nhiều lớp không có nghĩa thu mọi dữ liệu ở độ chi tiết cao nhất. Một cách ưu tiên hợp lý là:

1. Chọn hành trình quan trọng và định nghĩa kết quả cần bảo vệ.
2. Có tín hiệu nhận biết suy giảm ở cấp hành trình hoặc dịch vụ.
3. Instrument các ranh giới và thao tác quan trọng để điều tra.
4. Bổ sung logs có cấu trúc cho trạng thái khó giải thích bằng số liệu.
5. Đánh giá khoảng trống qua một tình huống điều tra thử.

Các quyết định như sampling, mức log, retention và số chiều metric ảnh hưởng đến dữ liệu còn sẵn khi sự cố xảy ra. Cần hiểu đánh đổi trước khi thay đổi.

Không dùng định danh từng người dùng hoặc từng giao dịch làm tag cho mọi metric. Những chiều có rất nhiều giá trị có thể làm số tổ hợp tăng mạnh. Với các định danh phục vụ điều tra chi tiết, cần chọn nơi lưu phù hợp, giới hạn truy cập và tránh dữ liệu nhạy cảm không cần thiết.

Dữ liệu phía người dùng còn cần được thiết kế theo yêu cầu về quyền riêng tư và chính sách của tổ chức. Không gửi mật khẩu, token, nội dung biểu mẫu nhạy cảm hoặc dữ liệu cá nhân chỉ vì chúng có thể hữu ích khi gỡ lỗi.

## 12. Bài tập: lập bản đồ quan sát cho một hành trình

Chọn một trong các hành trình: đăng nhập, tìm kiếm sản phẩm, tạo đơn hàng hoặc nhận email xác nhận.

Điền bảng sau:

| Nội dung | Câu trả lời của bạn |
| --- | --- |
| Tác vụ người dùng | Người dùng muốn hoàn thành việc gì? |
| Mốc thành công | Tiếp nhận, xử lý hoàn tất và hiển thị kết quả được phân biệt ra sao? |
| Thành phần đi qua | Frontend, gateway, dịch vụ, dữ liệu, hàng đợi và phụ thuộc nào liên quan? |
| Tín hiệu trải nghiệm | Dữ liệu nào cho biết tác vụ thành công hoặc bị chậm? |
| Tín hiệu dịch vụ | Metrics, logs và spans nào giúp điều tra? |
| Tín hiệu hạ tầng | Tài nguyên hoặc nền tảng nào cần đối chiếu? |
| Ngữ cảnh chung | Những tag và mốc thời gian nào cần thống nhất? |
| Khoảng trống | Có phần nào chưa instrument hoặc không có dữ liệu? |
| Chi phí và dữ liệu | Chọn lọc gì, giữ bao lâu và phải loại bỏ thông tin nhạy cảm nào? |

Sau đó mô tả hai tình huống:

- Một trường hợp tài nguyên bình thường nhưng hành trình thất bại.
- Một trường hợp tài nguyên có dấu hiệu bất thường và cần kiểm tra tác động người dùng.

Bài làm đạt yêu cầu khi mỗi tình huống có điểm bắt đầu, dữ liệu tiếp theo cần xem và điều kiện xác nhận phục hồi. Tránh chỉ liệt kê tên công cụ mà không nêu câu hỏi chúng cần giúp trả lời.

## 13. Tự kiểm tra

1. Vì sao HTTP 200 chưa đủ để xác nhận hành trình người dùng thành công?
2. Khi request chưa tới backend, cần thêm góc nhìn nào ngoài APM backend?
3. Vì sao cần theo dõi cả thời gian tiếp nhận lẫn thời gian hoàn tất một công việc qua hàng đợi?
4. Khi một instance chậm nhưng trung bình toàn dịch vụ gần bình thường, cần thay đổi cách phân nhóm ra sao?
5. Những điều kiện nào cần có để kết nối dữ liệu giữa frontend, backend và xử lý nền?
6. Vì sao một bản đồ phụ thuộc thiếu đường nối chưa chứng minh thành phần không giao tiếp?
7. Làm thế nào chọn telemetry có ích mà vẫn kiểm soát chi phí và dữ liệu nhạy cảm?

Hãy trả lời bằng một hành trình cụ thể. Nêu rõ mỗi tín hiệu chứng minh được điều gì, chưa chứng minh được điều gì và cần xem dữ liệu ở lớp nào tiếp theo.
