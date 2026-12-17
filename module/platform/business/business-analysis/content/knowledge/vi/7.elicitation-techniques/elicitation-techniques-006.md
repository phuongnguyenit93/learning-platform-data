# Khảo sát hệ thống hiện tại, màn hình và giao diện tích hợp

Một màn hình cho thấy người dùng nhập và xem gì, nhưng chưa cho biết toàn bộ quy tắc, nguồn dữ liệu hoặc cách hệ thống phối hợp với bên khác. Nút bị ẩn có thể do quyền, trạng thái hoặc cấu hình; thông báo “thành công” có thể chỉ là đã nhận yêu cầu, chưa phải hoàn tất giao dịch nghiệp vụ.

Khảo sát hệ thống hiện tại giúp BA nối trải nghiệm trên màn hình với dữ liệu, hành vi xử lý và giao diện tích hợp. Mục đích là hiểu hiện trạng có căn cứ, tìm khoảng trống và phân định trách nhiệm. Hệ thống đang làm như thế nào là một nguồn bằng chứng, không tự trở thành quy tắc nghiệp vụ đúng trong mọi trường hợp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập phạm vi và danh mục màn hình, chức năng, vai trò cùng giao tiếp cần khảo sát.
- Mô tả hành vi màn hình bằng dữ liệu đầu vào, điều kiện, kết quả và nguồn.
- Đọc thông tin tích hợp theo ý nghĩa nghiệp vụ thay vì chỉ liệt kê trường kỹ thuật.
- Đối chiếu tài liệu, giao diện, API và nhật ký để phân biệt cách hiểu với hành vi thực tế.
- Nhận diện gửi trùng, sai thứ tự, dữ liệu thiếu và trách nhiệm đối soát qua mã phù hợp.

## 1. Xác định điều cần hiểu trước khi mở từng màn hình

Một hệ thống lớn có thể có hàng trăm chức năng. Không nên chụp toàn bộ rồi mới tìm mục đích. Bắt đầu từ giao dịch hoặc quyết định trong phạm vi phân tích.

Một bản xác định phạm vi nên nêu:

```text
Quy trình và nhu cầu đang phân tích:
Hệ thống, phiên bản, cấu hình và đơn vị sử dụng:
Vai trò cùng quyền cần xem:
Giao dịch mẫu, trạng thái và ngoại lệ cần theo:
Kênh giao diện người dùng, API hoặc xử lý nền liên quan:
Môi trường, nguồn dữ liệu và giới hạn được phép:
Căn cứ nghiệp vụ để đối chiếu:
Người phụ trách nghiệp vụ, hệ thống, dữ liệu và tích hợp:
Đầu ra khảo sát cùng câu hỏi cần quyết định:
```

Nếu chỉ được xem một vai trò, ghi rõ giới hạn. Không thấy một nút trong tài khoản đó chưa chứng minh hệ thống không có chức năng. Nếu đang dùng môi trường thử, cần biết dữ liệu và cấu hình có khác vận hành không.

Ưu tiên truy cập, quan sát và dữ liệu phù hợp mục đích. Thử hành vi có thay đổi dữ liệu phải được thực hiện trong môi trường, phạm vi và phân công được phép. Không gửi giao dịch thật chỉ để kiểm tra ngoại lệ khi chưa có điều kiện phù hợp.

## 2. Lập danh mục theo luồng công việc

Có thể đi từ danh sách công việc đến chi tiết, thao tác, kết quả và báo cáo. Cùng lúc, nhận diện những hệ thống hoặc tác vụ nền hỗ trợ từng bước.

| Phần khảo sát | Nội dung cần tìm | Đầu ra gợi ý |
|---|---|---|
| Vai trò và quyền | Ai xem, tạo, sửa, phân công hoặc xác nhận trong điều kiện nào? | Bảng vai trò–khả năng cùng câu hỏi thẩm quyền. |
| Màn hình và điều hướng | Điểm bắt đầu, dữ liệu hiển thị, thao tác và đường đi tiếp. | Danh mục màn hình liên kết bước nghiệp vụ. |
| Biểu mẫu và dữ liệu | Ý nghĩa trường, bắt buộc, định dạng, nguồn và giá trị mặc định. | Từ điển dữ liệu và bảng kiểm tra đầu vào. |
| Trạng thái và quy tắc | Điều kiện chuyển, hành vi bị chặn, thông báo và ngoại lệ. | Bảng trạng thái/quy tắc cùng bằng chứng. |
| Tích hợp | Bên gửi/nhận, mục đích, mã, thời điểm và phản hồi. | Danh mục giao tiếp, ánh xạ dữ liệu và xử lý sai lệch. |
| Nhật ký và báo cáo | Sự kiện được ghi, cách liên kết và công thức tổng hợp. | Nguồn phép đo, giới hạn dữ liệu và nhu cầu đối soát. |
| Vận hành | Thao tác thủ công, gửi lại, hỗ trợ và người xử lý lỗi. | Luồng ngoại lệ và phân công trách nhiệm. |

Không phải mỗi mục cần một tài liệu riêng. Có thể liên kết chúng theo mã giao dịch hoặc bước xử lý để theo được cùng một tình huống từ đầu đến cuối.

## 3. Khảo sát màn hình bằng hành vi, không chỉ hình ảnh

Một ảnh chụp hữu ích khi có ngữ cảnh. Cần biết vai trò, trạng thái, dữ liệu đầu vào, bản giải pháp và hành động dẫn đến ảnh đó.

### 3.1. Mẫu mô tả màn hình

```text
Mã/tên màn hình và mục đích nghiệp vụ:
Vai trò, quyền và trạng thái khi xem:
Điểm vào, điều kiện trước:
Trường dữ liệu: nghĩa, nguồn, bắt buộc, giới hạn:
Thao tác và điều kiện cho phép:
Kết quả quan sát được, dữ liệu hoặc trạng thái thay đổi:
Thông báo, lỗi và cách tiếp tục:
Hệ thống/nguồn bên ngoài liên quan:
Bằng chứng, thời điểm, phiên bản:
Khác biệt với quy tắc và câu hỏi mở:
```

Ví dụ, trường “người duyệt” có thể do người gửi chọn hoặc hệ thống tính. Cần xác định nó là đề xuất, phân công hiện tại hay người đã quyết định; ai được sửa và lịch sử được giữ thế nào. Cùng tên trường chưa chắc cùng ý nghĩa ở mọi màn hình.

### 3.2. Xem các trạng thái và trường hợp khác nhau

Không chỉ xem biểu mẫu trống rồi một ca thành công. Cần cân nhắc dữ liệu thiếu, đầu vào không hợp lệ, đúng điều kiện biên, đã gửi, bị trả, chưa có kết quả và lỗi tích hợp theo phạm vi.

So sánh cùng dữ liệu qua các vai trò hoặc kênh phù hợp. Nếu giao diện chặn một giá trị nhưng API không chặn, quy tắc có thể không được bảo vệ toàn bộ. Việc một trường được đánh dấu bắt buộc trên màn hình chưa tự chứng minh phía xử lý cũng thực thi điều kiện.

Không cần BA tự kiểm tra mọi chi tiết kỹ thuật. BA làm rõ hành vi bắt buộc cùng ví dụ; phối hợp phân tích viên hệ thống, nhóm phát triển hoặc người kiểm tra để xác minh cơ chế và phạm vi kênh.

### 3.3. Không suy nguyên nhân từ một dấu hiệu

| Quan sát | Có thể nói | Chưa thể nói |
|---|---|---|
| Nút gửi không xuất hiện ở tài khoản U. | Tài khoản U không thấy nút trong trạng thái đã ghi. | Hệ thống không có chức năng gửi. |
| Màn hình báo đã nhận. | Yêu cầu có phản hồi nhận theo thông báo. | Giao dịch tiền hoặc giao hàng đã hoàn tất. |
| Giá trị hiển thị khác nguồn tham chiếu. | Có sai lệch cần đối chiếu nguồn, thời điểm và ý nghĩa. | Một bên cố tình sửa sai dữ liệu. |
| Phiếu đúng 20 triệu đến trưởng bộ phận. | Có hành vi cần đối chiếu điều kiện và quy tắc. | Chắc chắn lỗi ở giao diện, cơ sở dữ liệu hoặc người dùng khi chưa tìm cơ chế. |

## 4. Khảo sát giao diện tích hợp theo ý nghĩa nghiệp vụ

Giao diện tích hợp là cách các hệ thống trao đổi thông tin hoặc yêu cầu xử lý. Trong bài, tập trung vào API và sự kiện; khi gặp tệp hoặc công việc theo lô, các câu hỏi về ý nghĩa, định danh, thời điểm và trách nhiệm vẫn cần được làm rõ.

| Nội dung | Câu hỏi khảo sát |
|---|---|
| Mục đích | Trao đổi này phục vụ bước hoặc kết quả nghiệp vụ nào? |
| Bên gửi và nhận | Ai khởi tạo, ai xử lý, ai sở hữu kết quả nghiệp vụ? |
| Điều kiện kích hoạt | Khi nào gọi hoặc phát sự kiện; có nhiều kênh hay gửi lại không? |
| Định danh | Mã đối tượng, mã yêu cầu, mã sự kiện dùng cho câu hỏi nào và duy nhất trong phạm vi nào? |
| Dữ liệu | Mỗi trường nghĩa gì, đơn vị, nguồn, bắt buộc và cách ánh xạ? |
| Thời gian | Thời điểm xảy ra, gửi, nhận và xử lý được phân biệt thế nào? |
| Phản hồi | Đã tiếp nhận khác đã hoàn tất ra sao; xác nhận kết quả lấy từ đâu? |
| Ngoại lệ | Thiếu, trùng, sai thứ tự, xung đột, hết thời gian chờ hoặc không nhận phản hồi được xử lý thế nào? |
| Đối soát | Nguồn nào cho biết kỳ vọng và thực tế; ai xử lý sai lệch? |
| Quyền và dữ liệu nhạy cảm | Bên nào được gửi/xem gì, công cụ và nhật ký nào được phép lưu? |
| Phiên bản và vận hành | Điều kiện áp dụng, thay đổi giao tiếp và đầu mối hỗ trợ là gì? |

Một mã phản hồi thành công về mặt truyền nhận chưa tự chứng minh kết quả nghiệp vụ đã hoàn tất. Cần đọc đúng ý nghĩa hợp đồng giao tiếp và bằng chứng kết quả. Không áp một ý nghĩa cho mọi API chỉ vì chúng dùng cùng mã phản hồi.

### Dùng ví dụ dữ liệu để kiểm tra cách hiểu

Ví dụ sau hoàn toàn giả lập, chỉ minh họa trường có ý nghĩa, không khẳng định đây là API thật hoặc hợp đồng đầy đủ:

```json
{
  "trackingCode": "W01",
  "eventCode": "E03",
  "eventType": "DELIVERED",
  "occurredAt": "2026-01-12T12:00:00+07:00"
}
```

Cần biết `trackingCode` nhận diện vận đơn, `eventCode` nhận diện sự kiện trong phạm vi đã xác nhận, `eventType` nghĩa gì và `occurredAt` do nguồn nào cung cấp. Hệ thống nhận có thể ghi thêm thời điểm nhận riêng. Không thay một mốc bằng mốc khác mà giữ nguyên cách diễn giải.

## 5. Phân biệt yêu cầu nghiệp vụ với thông điệp

Một giao dịch nghiệp vụ có thể phát nhiều thông điệp hoặc được gửi lại. Cần kiểm tra cơ chế nhận diện và bằng chứng, không đếm mọi dòng API như giao dịch mới.

Ví dụ độc lập của mô-đun: đơn hàng **900.000 đồng** có hai yêu cầu hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng một lần. Nếu cả hai yêu cầu độc lập đã hoàn thành công và bản gửi trùng không tạo khoản hoàn mới, tổng hoàn đúng là **500.000 đồng**, phần giá trị đơn hàng chưa hoàn là **400.000 đồng**.

Khi khảo sát màn hình và API, cần hỏi:

- Mã yêu cầu nghiệp vụ có giữ nguyên khi gửi lại không?
- Màn hình đang đếm yêu cầu, thông điệp hay khoản hoàn thành công?
- Nếu bên gọi không nhận phản hồi, làm sao tra cứu kết quả trước khi thực hiện lại?
- Nếu hai bản cùng mã nhưng khác số tiền, bên nào xử lý và căn cứ nào được dùng?
- Nhật ký có liên kết yêu cầu gốc, lần gửi và kết quả xử lý không?

Không khử trùng chỉ vì cùng số tiền: hai yêu cầu độc lập có thể có cùng giá trị. Không coi nhãn “đã hoàn” là đủ nếu chưa xác định nguồn cùng điều kiện chuyển trạng thái. Bối cảnh này độc lập với các bài toán duyệt phiếu và giao hàng dưới đây.

## 6. Tình huống duyệt phiếu: đối chiếu hiện trạng với căn cứ

Quy tắc giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ **từ 20.000.000 đồng** do giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không làm tròn phần lẻ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc; phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Tự phân cấp không có nghĩa tự chấp thuận khoản chi.

Khảo sát hiện trạng nên đối chiếu:

| Điểm | Cần xem ở màn hình | Cần làm rõ phía xử lý/nguồn |
|---|---|---|
| Số tiền nguyên dương. | Cách nhập, báo lỗi, dữ liệu có phần lẻ. | Quy tắc có được thực thi ở các kênh nhận không? |
| Thiếu chứng từ. | Thông báo, trạng thái trả, nút gửi. | Phân công có bị ngăn trước khi đủ chứng từ không? |
| Đúng 20 triệu. | Cấp được hiển thị, quyền sửa. | Điều kiện so sánh, lần phân đầu và lịch sử. |
| Đo chờ. | Người duyệt thao tác bắt đầu ở đâu? | Sự kiện nào phản ánh thực sự bắt đầu xem xét? |
| Theo dõi sai cấp. | Báo cáo và cách lọc. | Mẫu số, trạng thái chứng từ tại thời điểm phân và nguồn đối chiếu. |

Có thể định nghĩa trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai ban đầu. Mẫu số bằng 0 thì chưa xác định tỷ lệ; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng và tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là một lỗi dữ liệu khác. Mốc có quyết định còn gồm thời gian xử lý, không thay cho bắt đầu xem xét trong phép đo trên.

Nếu chỉ có màn hình tổng hợp, BA cần tìm định nghĩa và nguồn. Không thấy lỗi trong bảng điều khiển có thể do cách lọc hoặc lịch sử bị bỏ, chưa chứng minh quy trình không có sai lệch.

## 7. Tình huống API giao hàng: trùng, sai thứ tự và thất lạc

Dữ kiện mô-đun yêu cầu đối soát theo **mã vận đơn và mã sự kiện**. Một sự kiện có thể được nhận nhiều lần; thứ tự nhận có thể khác thứ tự xảy ra; một thông báo có thể thiếu so với nguồn tham chiếu.

Luồng khảo sát:

```mermaid
flowchart LR
    A[Thông báo từ đối tác] --> B[Tiếp nhận và lưu dấu]
    B --> C[Nhận diện sự kiện, đối chiếu trạng thái]
    D[Nguồn tra cứu của đối tác] --> C
    C --> E[Hiển thị và xử lý nghiệp vụ]
    C --> F[Sai lệch cần xác minh]
```

Sơ đồ minh họa các phần cần hiểu, không đặc tả toàn bộ thuật toán hoặc hạ tầng.

Các điểm quan trọng:

- Dùng cặp mã đúng phạm vi của dữ kiện để nhận diện bản gửi trùng; kiểm tra nội dung xung đột thay vì xóa tùy ý.
- Giữ thời điểm xảy ra tách khỏi thời điểm nhận; không dùng thứ tự nhận làm bằng chứng duy nhất về trình tự nghiệp vụ.
- Tìm nguồn đối soát để biết sự kiện nào tồn tại hoặc được kỳ vọng. Không tự tạo sự kiện chỉ vì luồng chuẩn thường có bước đó.
- Làm rõ quyền cập nhật trạng thái, cách xử lý thiếu bằng chứng và người tiếp nhận sai lệch.
- Ghi cả các lần nhận khi cần đối chiếu, trong khi kết quả tổng hợp không đếm sự kiện nghiệp vụ trùng nhiều lần.

Một bằng chứng ở đúng một vận đơn giúp phát hiện cơ chế cần kiểm tra. Muốn biết tần suất hoặc mức ảnh hưởng, phải khảo sát dữ liệu rộng hơn với phạm vi rõ.

## 8. Đầu ra khảo sát và cách giữ dấu vết

Một bộ kết quả gọn có thể gồm:

1. Danh mục chức năng/màn hình/giao tiếp liên quan, vai trò và phạm vi.
2. Các giao dịch mẫu liên kết từ đầu vào đến kết quả cùng nhật ký.
3. Từ điển trường, mã định danh và trạng thái quan trọng.
4. Khác biệt giữa tài liệu, hành vi quan sát và quy tắc được xác nhận.
5. Bằng chứng có phiên bản, môi trường, thời điểm và giới hạn.
6. Câu hỏi mở, người xác minh, quyết định cùng bước tiếp theo.

Tách điều đã quan sát, lời giải thích và giả thuyết nguyên nhân. Ví dụ, có thể kết luận trạng thái hiển thị lùi trong mẫu; chưa kết luận chính xác câu lệnh hoặc cơ chế gây ra nếu chưa kiểm tra.

Giữ nguồn hiện hành, đánh dấu tài liệu cũ và không ghi đè bằng chứng lỗi bằng kết quả kiểm tra lại. Dữ liệu nhạy cảm cần giảm chi tiết, nơi lưu và quyền phù hợp. Không đưa mã truy cập, thông tin xác thực hoặc toàn bộ hồ sơ thật vào tài liệu minh họa.

## 9. Bài thực hành: ba nguồn cho một trạng thái

### Đề bài và dữ liệu giả lập

Bạn khảo sát giao diện theo dõi giao hàng của hệ thống A. Mọi dữ liệu dưới đây là giả lập, cùng ngày D1 và cùng múi giờ. Phạm vi là vận đơn W01. Nguồn tra cứu của đối tác tại 12:05 được xác nhận có đủ ba sự kiện dưới đây trong phạm vi bài:

| Mã vận đơn | Mã sự kiện | Nội dung | Thời điểm xảy ra |
|---|---|---|---|
| W01 | E01 | Đã nhận hàng | 10:00 |
| W01 | E02 | Đang vận chuyển | 11:00 |
| W01 | E03 | Đã giao | 12:00 |

Nhật ký kênh thông báo nhận tại A:

| Lần nhận | Mã vận đơn | Mã sự kiện | Thời điểm nhận |
|---|---|---|---|
| N01 | W01 | E03 | 12:01 |
| N02 | W01 | E02 | 12:02 |
| N03 | W01 | E03 | 12:03 |

Tại 12:05, không có dòng thông báo nào khác trong phạm vi dữ liệu bài. Màn hình A lúc đó hiển thị **“Đang vận chuyển”** và bộ đếm **“3 sự kiện”**. Nhãn bộ đếm được chủ nghiệp vụ xác nhận phải thể hiện số sự kiện nghiệp vụ khác nhau mà A đã nhận, không phải số lần nhận. Chưa có bằng chứng về cơ chế mã nguồn gây trạng thái hoặc cách đếm hiện tại.

Có thêm hai phát hiện **độc lập** trong luồng duyệt phiếu, đã xác nhận dữ liệu cùng bản giải pháp:

- Một phiếu đúng 20.000.000 đồng, đủ chứng từ được phân trưởng bộ phận.
- Một phiếu 25.000.000 đồng thiếu chứng từ có phân công giám đốc. Trạng thái thiếu là tại thời điểm phân, không phải thay đổi sau đó.

Quy tắc duyệt phiếu ở mục 6 là căn cứ. Bài không cho số lượng phiếu khác hoặc mốc thời gian chờ của hai phiếu này.

Thực hiện:

1. Đối soát W01 theo cặp mã: số lần nhận, số sự kiện khác nhau đã nhận, bản trùng và sự kiện thiếu ở kênh thông báo.
2. Phân biệt thứ tự xảy ra với thứ tự nhận; nhận định về màn hình cùng bộ đếm trong đúng phạm vi.
3. Viết ba kết luận có căn cứ và ba giả thuyết/câu hỏi cần xác minh; không kết luận nguyên nhân mã nguồn từ một màn hình.
4. Đề xuất dữ liệu, tài liệu và vai trò cần đối chiếu để hiểu cách cập nhật trạng thái và đối soát.
5. Đánh giá hai phát hiện duyệt phiếu, nêu hành vi đúng; giải thích vì sao chưa tính được tỷ lệ sai cấp toàn bộ hoặc thời gian chờ.
6. Đề xuất các tình huống kiểm tra tiếp trên môi trường phù hợp, cùng cách ghi bằng chứng.

Hãy tự làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Số lần nhận khác số sự kiện**

A nhận ba thông báo, nhưng chỉ có hai cặp mã khác nhau: `(W01, E03)` và `(W01, E02)`. N01 và N03 là hai lần nhận cùng sự kiện E03 trong dữ kiện. E01 có trong nguồn tra cứu nhưng chưa có ở kênh thông báo đến thời điểm chốt 12:05.

Không gọi ba lần nhận là ba sự kiện nghiệp vụ khác nhau. Cũng không nói A chưa từng biết E01 qua mọi kênh: dữ liệu chỉ chứng minh kênh thông báo thiếu E01 trong phạm vi chốt. Cần xem A có tra cứu hoặc nguồn khác hay chưa.

**2. Trạng thái và bộ đếm**

Thứ tự xảy ra E01 → E02 → E03; thứ tự nhận là E03 → E02 → E03. Không nên dùng E02 nhận sau để tự hạ trạng thái so với bằng chứng E03 đã giao. Màn hình “Đang vận chuyển” khác trạng thái cuối theo nguồn được cung cấp và cần kiểm tra trách nhiệm cập nhật, độ trễ cùng quy tắc.

Bộ đếm “3 sự kiện” không phù hợp định nghĩa đã xác nhận cho số sự kiện khác nhau A đã nhận: trong kênh thông báo có hai. Chưa được tự khẳng định câu lệnh đang đếm dòng hoặc bản trùng đã xử lý thế nào; đó là giả thuyết cần bằng chứng phía xử lý.

**3. Tách kết luận với giả thuyết**

Kết luận có căn cứ: E03 nhận hai lần; thứ tự nhận không trùng thứ tự xảy ra; E01 thiếu ở kênh thông báo tại thời điểm chốt so với nguồn tra cứu. Có thể bổ sung kết luận về bộ đếm dựa trên định nghĩa đã xác nhận.

Giả thuyết/câu hỏi: A có cập nhật theo thứ tự nhận không; bản trùng có bị bỏ qua ở một phần nhưng vẫn được đếm ở phần khác không; màn hình có dùng bộ nhớ đệm, dữ liệu chưa đồng bộ hoặc một nguồn trạng thái khác không. Các khả năng này cần kiểm tra, không tự coi là nguyên nhân đã xác nhận.

**4. Nguồn cần khảo sát**

Xem hợp đồng/tài liệu API đúng phiên bản, ý nghĩa mã và thời điểm; nhật ký tiếp nhận/xử lý cùng khóa liên kết; nguồn dữ liệu màn hình và định nghĩa bộ đếm; lịch hoặc hành vi đối soát với API tra cứu. Phối hợp chủ nghiệp vụ giao hàng, người phụ trách tích hợp, chủ dữ liệu và đơn vị vận hành theo phân công.

Cần biết ai được xác nhận/sửa trạng thái, ai xử lý khi nguồn mâu thuẫn và ai tiếp nhận sự kiện thiếu. Không tự tạo E01 cho đủ chuỗi hoặc sửa dữ liệu thật trong lúc khảo sát để làm màn hình đẹp hơn.

**5. Hai phiếu là hai loại sai lệch**

Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc, nên phát hiện đầu là sai cấp. Phiếu 25 triệu thiếu chứng từ phải trả bổ sung trước chọn cấp, nên phát hiện thứ hai là lỗi kiểm soát đầu vào và trình tự, không được gọi là phân đúng giám đốc.

Bài chưa cho toàn bộ phiếu đủ điều kiện trong phạm vi đo nên không có mẫu số để kết luận tỷ lệ sai cấp toàn bộ. Nếu chỉ mô tả phiếu đủ điều kiện đã được nêu, có một trường hợp sai, nhưng không đại diện cho mọi hoạt động. Chưa có hai mốc giao/bắt đầu xem xét nên không tính được thời gian chờ; không tự điền 0 hoặc dùng thời điểm phát hiện lỗi thay thế.

**6. Kiểm tra tiếp và ghi nhận**

Với giao hàng, thử cùng một sự kiện gửi lại; thứ tự đến đảo; thiếu so với nguồn tra cứu; cùng cặp mã có nội dung xung đột; tra cứu chưa sẵn hoặc thất bại, theo quyền cùng môi trường được phép. Xác định kỳ vọng nghiệp vụ và cách xử lý trước khi kết luận đạt.

Với duyệt phiếu, kiểm tra số tiền 0, âm, phần lẻ; thiếu chứng từ; sát dưới, đúng và trên ngưỡng; các kênh nhận liên quan. Không tự làm tròn hoặc bỏ bước chứng từ. Ghi bản giải pháp, môi trường, vai trò, dữ liệu, thao tác, kết quả mong đợi/thực tế, mã liên kết và thời điểm.

Liên kết bằng chứng với quy tắc/yêu cầu, giữ câu hỏi nguyên nhân và người xác minh. Khảo sát hệ thống đạt mục đích khi nhóm hiểu được hành vi cùng trách nhiệm dữ liệu trong phạm vi, biết sai lệch nào đã có căn cứ và phần nào cần phân tích tiếp trước khi thiết kế hoặc thay đổi.