# Đặt tiêu chí thành công cho từng hành trình tự phục vụ

Internal Developer Platform (IDP) giúp lập trình viên tự thực hiện những công việc thường phải chờ nhóm khác hỗ trợ, chẳng hạn tạo dịch vụ, yêu cầu môi trường, cấp tài nguyên hoặc triển khai phiên bản mới. Để biết một khả năng self-service có thực sự hữu ích hay không, tổ chức cần xác định trước thế nào là thành công đối với người dùng và nền tảng. Số lượng nút bấm, template hay API đã phát hành chỉ cho biết sản phẩm có những thành phần nào; chúng chưa chứng minh lập trình viên đã hoàn thành công việc nhanh hơn, an toàn hơn hoặc dễ dàng hơn.

Tiêu chí thành công cần gắn với **hành trình cụ thể**, từ lúc người dùng có nhu cầu đến khi đạt được kết quả có thể sử dụng. Mỗi hành trình cần có mục tiêu, điểm bắt đầu và kết thúc, điều kiện hợp lệ, chỉ số đo, ngưỡng chất lượng và cách thu thập dữ liệu. Cách xác định này giúp nhóm nền tảng ưu tiên cải tiến dựa trên tác động thực tế, đồng thời giúp các nhóm phát triển hiểu nền tảng cam kết điều gì.

## 1. Bắt đầu từ công việc người dùng muốn hoàn thành

Một hành trình tự phục vụ mô tả chuỗi bước mà một vai trò thực hiện để đạt một kết quả. Ví dụ, “Tạo dịch vụ mới” có thể bắt đầu khi một nhóm cần khởi tạo ứng dụng và kết thúc khi nhóm có repository, pipeline, thông tin catalog và môi trường phát triển sẵn sàng theo tiêu chí đã thống nhất.

Hành trình không nên được định nghĩa chỉ bằng thao tác trên giao diện. Người dùng có thể gửi yêu cầu thành công nhưng vẫn phải chờ một nhóm khác phê duyệt thủ công, tự tìm tài liệu còn thiếu hoặc sửa cấu hình sau khi tài nguyên được tạo. Nếu chỉ đo thời gian phản hồi của nút gửi, tổ chức sẽ bỏ qua phần lớn trải nghiệm.

Để mô tả hành trình, hãy trả lời các câu hỏi:

- **Người dùng là ai?** Ví dụ: lập trình viên mới vào nhóm, trưởng nhóm, người trực vận hành hoặc người quản lý dịch vụ.
- **Nhu cầu bắt đầu từ đâu?** Ví dụ: cần tạo dịch vụ, cần thêm cơ sở dữ liệu, cần môi trường thử nghiệm hoặc cần triển khai phiên bản.
- **Kết quả cuối cùng là gì?** Mô tả trạng thái mà người dùng có thể sử dụng hoặc tiếp tục công việc.
- **Những bước và phụ thuộc nào xuất hiện?** Bao gồm xác thực, kiểm tra quyền, phê duyệt, cấp phát, kiểm tra chính sách và xác nhận hoàn tất.
- **Điều gì được xem là thất bại hoặc phải can thiệp?** Ví dụ: yêu cầu bị từ chối, workflow lỗi, phải mở ticket hoặc phải làm lại thủ công.

| Hành trình | Nhu cầu của người dùng | Kết quả cần đạt |
|---|---|---|
| Tạo dịch vụ mới | Khởi tạo một ứng dụng theo chuẩn tổ chức | Repository, pipeline, catalog và môi trường phát triển sẵn sàng |
| Yêu cầu tài nguyên | Có thêm năng lực lưu trữ, cơ sở dữ liệu hoặc compute | Tài nguyên được cấp đúng cấu hình, quyền và quota |
| Triển khai dịch vụ | Đưa một phiên bản đã kiểm tra đến môi trường đích | Phiên bản được triển khai, kiểm tra sức khỏe và có thể theo dõi |
| Tìm hiểu dịch vụ | Xác định chủ sở hữu, tài liệu và phụ thuộc của một dịch vụ | Người dùng tìm được thông tin đáng tin cậy để phối hợp hoặc xử lý sự cố |

Mỗi hành trình có thể có nhiều nhánh theo loại dịch vụ, môi trường, quyền hoặc mức độ rủi ro. Hãy bắt đầu với những nhánh phổ biến và có thể đo được. Khi các trường hợp ngoại lệ có tác động lớn, bổ sung tiêu chí riêng thay vì gộp chúng vào một con số trung bình khó diễn giải.

## 2. Xác định điểm bắt đầu, điểm kết thúc và phạm vi đo

Chỉ số thời gian hoặc tỷ lệ hoàn tất có ý nghĩa khi mọi người dùng chung một định nghĩa. Ví dụ, “thời gian tạo dịch vụ” có thể được tính từ lúc người dùng mở biểu mẫu, lúc gửi yêu cầu, lúc hệ thống chấp nhận yêu cầu hoặc lúc nhóm bắt đầu thực hiện. Các mốc này trả lời những câu hỏi khác nhau.

Với hành trình tạo dịch vụ, có thể định nghĩa:

- **Bắt đầu:** thời điểm yêu cầu hợp lệ được gửi đến IDP và được ghi nhận bằng request ID.
- **Kết thúc:** thời điểm tất cả tiêu chí của hành trình đạt trạng thái sẵn sàng, chẳng hạn repository tồn tại, pipeline hoạt động, catalog có chủ sở hữu và môi trường phát triển vượt qua kiểm tra sức khỏe.
- **Thời gian hoàn tất:** khoảng thời gian giữa hai mốc trên, tính cả thời gian chờ phê duyệt hoặc phụ thuộc nếu chúng nằm trong trải nghiệm mà IDP cam kết.
- **Đơn vị đo:** một yêu cầu tạo dịch vụ duy nhất, được nhận diện bằng request ID hoặc định danh tương đương.

Nếu muốn đo riêng tốc độ xử lý của workflow, hãy dùng mốc bắt đầu và kết thúc của workflow. Không trộn số này với thời gian người dùng chờ từ đầu đến cuối hành trình. Hai chỉ số có ích cho hai mục tiêu khác nhau: một chỉ số phản ánh trải nghiệm tổng thể, chỉ số còn lại giúp tìm nút thắt trong hệ thống.

Phạm vi đo cũng cần xác định rõ những yêu cầu nào được tính. Có thể loại các yêu cầu thử nghiệm, yêu cầu trùng do retry hoặc yêu cầu bị hủy theo chủ động của người dùng, nhưng phải ghi lại quy tắc loại trừ và báo cáo số lượng bị loại. Không nên loại các yêu cầu thất bại do lỗi nền tảng chỉ để làm đẹp tỷ lệ hoàn tất.

## 3. Chuyển mục tiêu thành tiêu chí thành công có thể kiểm chứng

Một mục tiêu như “tạo dịch vụ nhanh hơn” chưa đủ để đánh giá. Cần chuyển mục tiêu thành một hoặc nhiều tiêu chí có định nghĩa, đơn vị đo, đối tượng áp dụng và ngưỡng kỳ vọng.

Ví dụ cho hành trình tạo dịch vụ mới:

| Khía cạnh | Tiêu chí thành công minh họa | Vì sao cần đo |
|---|---|---|
| Hoàn tất | Ít nhất 95% yêu cầu hợp lệ đạt trạng thái `ready` | Cho biết người dùng có nhận được kết quả đã cam kết hay không |
| Tốc độ | 90% yêu cầu hoàn tất trong tối đa 15 phút | Phản ánh thời gian chờ của phần lớn người dùng |
| Tự phục vụ | Ít nhất 90% yêu cầu hoàn tất mà không cần nhân viên vận hành can thiệp | Đo mức độ giảm công việc thủ công |
| Chất lượng đầu ra | 100% dịch vụ mới có nhóm sở hữu và liên kết repository trong catalog | Bảo đảm tài nguyên được tạo có thể quản lý |
| An toàn | 100% yêu cầu được kiểm tra quyền và policy trước khi cấp tài nguyên | Bảo đảm tốc độ không làm mất kiểm soát |
| Trải nghiệm | Người dùng đánh giá mức dễ hoàn thành đạt mục tiêu đã đặt | Kiểm tra cảm nhận và các trở ngại chưa thể hiện trong log |

Các con số trên là ví dụ để minh họa cách đặt mục tiêu, không phải chuẩn chung cho mọi tổ chức. Mục tiêu thực tế cần dựa trên số liệu ban đầu, mức độ quan trọng của hành trình, năng lực nền tảng và cam kết dịch vụ. Với hành trình rủi ro cao, ngưỡng an toàn có thể quan trọng hơn tốc độ.

Một tiêu chí đủ rõ thường có cấu trúc: **đối tượng + hành vi hoặc kết quả + điều kiện + ngưỡng + khoảng thời gian**. Chẳng hạn: “Trong tháng, ít nhất 95% yêu cầu tạo dịch vụ hợp lệ của các template được hỗ trợ đạt trạng thái `ready` trong vòng 15 phút.” Định nghĩa như vậy cho phép nhóm khác nhau đo cùng một cách.

## 4. Chọn bộ chỉ số cân bằng cho mỗi hành trình

Không có một chỉ số đơn lẻ nào mô tả đầy đủ chất lượng self-service. Tỷ lệ hoàn tất cao nhưng người dùng phải chờ hàng giờ thì trải nghiệm vẫn kém. Thời gian nhanh nhưng tài nguyên thiếu cấu hình bảo vệ có thể tạo ra rủi ro. Vì vậy, mỗi hành trình nên có một bộ chỉ số cân bằng.

### Tỷ lệ hoàn tất

Tỷ lệ hoàn tất cho biết bao nhiêu yêu cầu hợp lệ đạt được kết quả cuối cùng trong phạm vi đo.

\[
\text{Completion rate} = \frac{\text{Số yêu cầu đạt tiêu chí hoàn tất}}{\text{Tổng số yêu cầu hợp lệ được tiếp nhận}} \times 100\%
\]

Ví dụ, có 200 yêu cầu tạo dịch vụ hợp lệ trong một tuần và 190 yêu cầu đạt `ready`, tỷ lệ hoàn tất là 95%. Cần thống nhất thế nào là yêu cầu hợp lệ, trạng thái nào được tính là hoàn tất và cách xử lý yêu cầu vẫn đang chạy ở cuối kỳ.

### Thời gian hoàn tất và phân vị

Thời gian hoàn tất đo khoảng thời gian người dùng chờ để nhận kết quả. Nên theo dõi trung vị (p50) và các phân vị cao như p90 hoặc p95, thay vì chỉ dùng trung bình. Trung bình có thể bị kéo lệch bởi một số yêu cầu rất lâu; p90 cho biết 90% yêu cầu hoàn tất trong khoảng thời gian không vượt quá giá trị được báo cáo.

Ví dụ, p50 là 4 phút nhưng p90 là 38 phút cho thấy nhiều yêu cầu hoàn tất nhanh, song vẫn có một nhóm đáng kể phải chờ lâu. Nhóm nền tảng cần phân tích theo template, môi trường, loại tài nguyên và bước workflow để tìm nguyên nhân.

### Tỷ lệ tự phục vụ thành công

Chỉ số này đo tỷ lệ yêu cầu được hoàn tất mà không cần người khác can thiệp thủ công ngoài các bước đã thiết kế sẵn trong hành trình. Hãy định nghĩa “can thiệp” rõ ràng: một bước phê duyệt theo policy có thể là một phần hợp lệ của quy trình, trong khi việc nhân viên phải đăng nhập để sửa cấu hình hoặc chạy lệnh thay người dùng là can thiệp ngoài luồng.

### Tỷ lệ lỗi và tỷ lệ retry

Theo dõi số yêu cầu thất bại, bị từ chối, timeout hoặc phải gửi lại. Phân loại lỗi theo nguồn: dữ liệu người dùng, quyền, policy, quota, dịch vụ phụ thuộc hay lỗi của IDP. Tỷ lệ retry tăng có thể cho thấy giao diện chưa rõ, hệ thống không ổn định hoặc người dùng không nhận được phản hồi đủ nhanh.

### Chất lượng kết quả

Kiểm tra xem kết quả có đáp ứng tiêu chuẩn đã cam kết hay không. Với dịch vụ mới, có thể đo tỷ lệ bản ghi catalog đầy đủ, tỷ lệ pipeline chạy thành công, tỷ lệ tài nguyên đúng cấu hình hoặc tỷ lệ dịch vụ có tài liệu vận hành. Không nên xem workflow kết thúc là bằng chứng duy nhất rằng tài nguyên được tạo đúng.

### Mức độ hài lòng và nỗ lực của lập trình viên

Log hệ thống không cho biết hết cảm nhận của người dùng. Có thể dùng câu hỏi ngắn sau hành trình, phỏng vấn, phản hồi trong portal hoặc khảo sát định kỳ để đo mức dễ hoàn thành, mức tự tin và nỗ lực cần bỏ ra. Câu hỏi nên gắn với hành trình vừa thực hiện, ví dụ: “Bạn có thể hoàn thành việc tạo dịch vụ mà không cần nhờ hỗ trợ không?”

## 5. Đặt chỉ số bảo vệ để giữ chất lượng và an toàn

Khi tối ưu một chỉ số chính, hành vi của hệ thống có thể thay đổi theo cách làm giảm chất lượng ở khía cạnh khác. Nếu chỉ thưởng cho tốc độ, nhóm có thể bỏ qua bước kiểm tra; nếu chỉ đo tỷ lệ hoàn tất, các yêu cầu khó có thể bị loại khỏi mẫu. Chỉ số bảo vệ (guardrail metrics) giúp phát hiện các tác động không mong muốn.

| Chỉ số bảo vệ | Ví dụ cách theo dõi |
|---|---|
| Vi phạm policy | Số lần tài nguyên được tạo không đáp ứng chính sách hoặc số lần policy bị bỏ qua |
| Sự cố sau cấp phát | Sự cố phát sinh trong khoảng thời gian xác định sau khi hành trình hoàn tất |
| Chi phí | Chi phí trung bình hoặc tổng chi phí tài nguyên được tạo theo hành trình |
| Quyền truy cập | Số lần cấp quyền quá rộng hoặc phải thu hồi quyền do cấu hình sai |
| Chất lượng dữ liệu catalog | Tỷ lệ dịch vụ thiếu chủ sở hữu, môi trường hoặc liên kết cần thiết |
| Tác động đến dịch vụ phụ thuộc | Tỷ lệ lỗi, độ trễ hoặc tải tăng bất thường ở hệ thống được workflow gọi đến |

Không phải mọi guardrail đều phải đạt giá trị bằng không. Một số rủi ro cần ngưỡng, phân loại mức độ nghiêm trọng và quy trình xử lý. Điều quan trọng là nhóm biết giới hạn nào không được vượt qua và ai có quyền dừng hoặc điều chỉnh hành trình khi có dấu hiệu nguy hiểm.

## 6. Đo từng hành trình thay vì chỉ đo toàn bộ IDP

Một dashboard tổng thể hữu ích để theo dõi sức khỏe nền tảng, nhưng có thể che khuất trải nghiệm của từng nhóm người dùng. Ví dụ, hành trình tạo dịch vụ từ template đơn giản có thể rất nhanh, trong khi yêu cầu cơ sở dữ liệu cần phê duyệt và chờ lâu. Khi gộp hai loại vào một số trung bình, nhóm khó biết nên cải tiến ở đâu.

Nên phân tích theo các chiều phù hợp:

- Loại hành trình và template.
- Nhóm người dùng hoặc nhóm sở hữu dịch vụ.
- Môi trường đích và mức độ quan trọng của dịch vụ.
- Khu vực hoặc cụm hạ tầng nếu chúng ảnh hưởng đến thời gian xử lý.
- Phiên bản template, API hoặc workflow.
- Lý do từ chối, bước thất bại và loại can thiệp thủ công.

Việc phân đoạn giúp phát hiện chênh lệch, nhưng cần tránh công bố dữ liệu làm lộ thông tin cá nhân hoặc xếp hạng nhóm theo cách khuyến khích hành vi không an toàn. Mục tiêu là tìm điểm nghẽn và hỗ trợ cải tiến, không tạo áp lực khiến người dùng né các hành trình khó.

## 7. Thiết kế sự kiện đo lường xuyên suốt hành trình

Để tính chỉ số, IDP cần ghi nhận các sự kiện nhất quán. Mỗi sự kiện nên có định danh yêu cầu để nối các bước trong cùng một hành trình. Các trường thường cần gồm:

| Trường sự kiện | Ý nghĩa |
|---|---|
| `eventName` | Tên sự kiện, ví dụ `request.accepted` hoặc `provisioning.completed` |
| `eventTime` | Thời điểm sự kiện xảy ra, theo định dạng thời gian thống nhất |
| `requestId` | Định danh yêu cầu để nối các sự kiện |
| `journeyName` | Hành trình đang được thực hiện |
| `stepName` | Bước cụ thể trong hành trình |
| `status` | Trạng thái hoặc kết quả của bước |
| `templateVersion` | Phiên bản template hoặc workflow liên quan nếu có |
| `errorCode` | Mã lỗi đã chuẩn hóa nếu bước thất bại |
| `correlationId` | Mã liên kết log và trace giữa các hệ thống |

Ví dụ một sự kiện hoàn tất:

```json
{
  "eventName": "journey.completed",
  "eventTime": "2026-12-01T03:15:20Z",
  "requestId": "req-01J8X4M2K7",
  "journeyName": "create-service",
  "stepName": "ready-check",
  "status": "ready",
  "templateVersion": "2.3.0",
  "correlationId": "corr-7f29a1"
}
```

Sự kiện cần được phát ra tại nơi trạng thái thực sự thay đổi, không chỉ khi giao diện hiển thị thông báo. Nếu trình duyệt đóng hoặc mạng bị ngắt, hệ thống vẫn cần ghi nhận trạng thái xử lý ở phía máy chủ. Đồng hồ hệ thống nên được đồng bộ để tính thời gian giữa các sự kiện đáng tin cậy.

Không ghi token, mật khẩu, secret hoặc dữ liệu cá nhân không cần thiết vào event. Dùng định danh kỹ thuật có kiểm soát, phân quyền truy cập dữ liệu đo lường và quy định thời gian lưu giữ phù hợp. Chỉ thu thập dữ liệu đủ để hiểu hành trình và cải thiện nền tảng.

## 8. Xây dựng dashboard từ câu hỏi cần ra quyết định

Dashboard tốt giúp nhóm trả lời câu hỏi và chọn hành động. Trước khi thêm biểu đồ, hãy xác định ai sẽ dùng dashboard và quyết định nào họ cần đưa ra.

| Người xem | Câu hỏi chính | Thông tin nên hiển thị |
|---|---|---|
| Product owner IDP | Hành trình nào đang tạo giá trị và hành trình nào cần ưu tiên? | Tỷ lệ hoàn tất, thời gian p50/p90, mức sử dụng, phản hồi người dùng theo hành trình |
| Nhóm kỹ thuật nền tảng | Bước nào gây chậm hoặc lỗi? | Thời gian từng bước, lỗi theo mã, retry, phụ thuộc và phiên bản |
| SRE hoặc vận hành | Nền tảng có đáp ứng cam kết và guardrail không? | SLO, lỗi, độ trễ, cảnh báo, tác động của workflow đến hệ thống phụ thuộc |
| Bảo mật và tuân thủ | Các kiểm soát có được thực thi đầy đủ không? | Kết quả policy, ngoại lệ, sự kiện audit và vi phạm |
| Nhóm phát triển | Tôi có thể hoàn thành công việc và tìm hỗ trợ ở đâu? | Trạng thái yêu cầu, thời gian dự kiến nếu có cơ sở, lỗi có thể xử lý và liên kết hỗ trợ |

Dashboard cần hiển thị định nghĩa chỉ số, khoảng thời gian, mẫu dữ liệu và thời điểm cập nhật. Khi số lượng yêu cầu thấp, tỷ lệ phần trăm có thể dao động mạnh; hãy hiển thị cả số lượng tuyệt đối để người xem hiểu quy mô mẫu. Cần cung cấp khả năng đi từ chỉ số tổng quan đến nhóm yêu cầu hoặc bước lỗi có quyền truy cập phù hợp.

## 9. Ví dụ: đặt tiêu chí thành công cho hành trình tạo dịch vụ

Giả sử IDP cung cấp hành động tạo dịch vụ web từ template chuẩn. Nhóm nền tảng thống nhất hành trình như sau:

```mermaid
flowchart TD
    A[Chọn template và nhập thông tin] --> B[Gửi yêu cầu]
    B --> C[Kiểm tra quyền và policy]
    C --> D[Tạo repository và pipeline]
    D --> E[Cấp môi trường phát triển]
    E --> F[Đăng ký catalog và kiểm tra sẵn sàng]
    F --> G[Thông báo kết quả và liên kết sử dụng]
```

Tiêu chí hoàn tất của hành trình là repository có thể truy cập, pipeline mẫu được cấu hình, môi trường phát triển vượt qua kiểm tra sức khỏe và catalog ghi nhận đúng nhóm sở hữu. Chỉ khi tất cả điều kiện này đạt, yêu cầu mới chuyển sang `ready`.

Một bộ tiêu chí minh họa:

| Loại | Chỉ số | Mục tiêu minh họa |
|---|---|---|
| Kết quả | Tỷ lệ yêu cầu hợp lệ đạt `ready` | ≥ 95% trong tháng |
| Tốc độ | p90 thời gian từ tiếp nhận đến `ready` | ≤ 15 phút |
| Tự phục vụ | Tỷ lệ yêu cầu không cần can thiệp ngoài luồng | ≥ 90% |
| Catalog | Dịch vụ có nhóm sở hữu và repository hợp lệ | 100% |
| Bảo mật | Yêu cầu được kiểm tra policy trước cấp phát | 100% |
| Trải nghiệm | Điểm đánh giá mức dễ hoàn thành | Đạt ngưỡng khảo sát đã thống nhất |

Giả sử trong một tháng có 400 yêu cầu hợp lệ, 380 yêu cầu đạt `ready`, 350 yêu cầu không cần can thiệp thủ công. Tỷ lệ hoàn tất là 95%, còn tỷ lệ tự phục vụ không cần can thiệp là 87,5%. Kết quả này cho thấy tiêu chí hoàn tất đạt mục tiêu minh họa, trong khi tỷ lệ tự phục vụ còn thấp hơn mục tiêu 90%. Nhóm cần xem xét các yêu cầu đã hoàn tất nhưng phải nhờ hỗ trợ để biết bước nào tạo ra công việc thủ công.

Nếu p90 tăng từ 12 lên 25 phút sau khi thêm bước kiểm tra bảo mật, không nên tự động bỏ bước kiểm tra để khôi phục tốc độ. Hãy phân tích thời gian ở bước đó, xem xét khả năng thực thi song song hoặc cải thiện dịch vụ phụ thuộc, đồng thời giữ guardrail về bảo mật. Mọi thay đổi cần được đánh giá bằng cả chỉ số chính lẫn chỉ số bảo vệ.

## 10. Thiết lập đường cơ sở và cải tiến theo chu kỳ

Trước khi đặt mục tiêu cải thiện, hãy đo hiện trạng. Đường cơ sở (baseline) có thể lấy từ quy trình thủ công, ticket, log hiện có hoặc một đợt thử nghiệm có kiểm soát. Nếu không có dữ liệu lịch sử, hãy ghi rõ giả định và bắt đầu thu thập dữ liệu từ nhóm pilot.

Một chu kỳ cải tiến có thể gồm:

1. Chọn hành trình có vấn đề rõ ràng và đủ số lượt sử dụng để quan sát.
2. Định nghĩa điểm bắt đầu, kết thúc, chỉ số chính, guardrail và cách loại trừ dữ liệu.
3. Thu thập baseline và phản hồi của người dùng.
4. Xác định bước gây chậm, lỗi hoặc nỗ lực cao nhất.
5. Thay đổi một phần quy trình hoặc trải nghiệm, ghi lại phiên bản thay đổi.
6. So sánh kết quả trước và sau trong điều kiện tương đương, kiểm tra cả tác động ngoài dự kiến.
7. Cập nhật tiêu chí hoặc ưu tiên tiếp theo dựa trên bằng chứng.

Không nên kết luận một thay đổi thành công chỉ vì số liệu cải thiện trong một khoảng thời gian ngắn. Hãy xem xét lượng mẫu, tính mùa vụ, thay đổi về loại người dùng hoặc template và những thay đổi đồng thời ở hệ thống phụ thuộc. Khi có thể, thử nghiệm với một nhóm phù hợp trước khi mở rộng.

## 11. Tránh những sai lầm khi đặt tiêu chí

- **Đo số lượng tính năng thay cho kết quả:** số template tăng không chứng minh người dùng hoàn thành công việc dễ hơn.
- **Chỉ đo thời gian xử lý nội bộ:** thời gian workflow ngắn có thể đi cùng thời gian chờ phê duyệt dài.
- **Chỉ dùng giá trị trung bình:** một số yêu cầu rất chậm có thể bị che khuất; cần xem phân vị và phân đoạn.
- **Không định nghĩa mẫu số:** tỷ lệ hoàn tất không thể so sánh nếu mỗi nhóm loại yêu cầu thất bại theo cách khác nhau.
- **Bỏ qua yêu cầu đang chạy:** cần xác định cách xử lý yêu cầu chưa kết thúc tại thời điểm chốt báo cáo.
- **Tối ưu một chỉ số đơn lẻ:** tốc độ hoặc mức sử dụng tăng có thể làm giảm bảo mật, chất lượng hoặc khả năng vận hành.
- **Thu thập quá nhiều dữ liệu:** event không có mục đích, chứa dữ liệu nhạy cảm hoặc không được quản lý sẽ tạo thêm rủi ro và chi phí.
- **Xếp hạng nhóm thiếu bối cảnh:** số liệu khác nhau có thể do loại dịch vụ, độ phức tạp và mức độ rủi ro khác nhau.

## 12. Mẫu đặc tả tiêu chí thành công cho một hành trình

Trước khi triển khai hoặc thay đổi một khả năng self-service, nhóm sản phẩm và nhóm kỹ thuật có thể điền mẫu sau để mọi người dùng chung một định nghĩa:

| Thành phần | Nội dung cần xác định |
|---|---|
| Tên hành trình | Công việc người dùng muốn hoàn thành |
| Người dùng mục tiêu | Vai trò, nhóm và bối cảnh sử dụng |
| Điểm bắt đầu | Sự kiện và điều kiện để tính một lượt hành trình |
| Tiêu chí hoàn tất | Trạng thái hoặc kết quả có thể kiểm chứng |
| Phạm vi mẫu | Yêu cầu được tính, loại trừ và cách xử lý yêu cầu đang chạy |
| Chỉ số chính | Tỷ lệ hoàn tất, thời gian hoặc mức độ tự phục vụ |
| Chỉ số chất lượng | Độ chính xác, tính đầy đủ và chất lượng tài nguyên đầu ra |
| Guardrail | Bảo mật, policy, chi phí, độ tin cậy và tác động hệ thống phụ thuộc |
| Phân đoạn | Template, môi trường, nhóm người dùng hoặc mức độ quan trọng |
| Nguồn dữ liệu | Event, log, trace, khảo sát và chủ sở hữu dữ liệu |
| Mục tiêu và baseline | Giá trị hiện tại, ngưỡng mong muốn và thời hạn đánh giá |
| Chủ sở hữu | Người theo dõi chỉ số và người quyết định hành động cải tiến |

Khi tiêu chí được định nghĩa rõ, IDP có thể chứng minh giá trị bằng kết quả của từng hành trình. Nhóm nền tảng biết phần nào cần cải tiến, nhóm phát triển biết điều gì được cam kết và các bên bảo mật, vận hành có thể theo dõi những giới hạn cần giữ. Việc đo lường khi đó trở thành một phần của thiết kế sản phẩm, giúp IDP phát triển dựa trên công việc thực tế của lập trình viên.
