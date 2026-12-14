# Xác định nội dung thuộc phạm vi và ngoài phạm vi kiểm thử

> **Đối tượng và căn cứ** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Trước khi viết test case hoặc chọn công cụ, người kiểm thử cần xác định rõ đang kiểm tra sản phẩm nào, dựa trên thông tin nào, ở mức độ nào và giới hạn đến đâu. Phạm vi rõ ràng giúp tập trung vào rủi ro quan trọng, phối hợp đúng với các bên liên quan và diễn giải kết quả một cách trung thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **phạm vi kiểm thử (test scope)** và phân biệt phạm vi kiểm thử với phạm vi sản phẩm, đối tượng kiểm thử, căn cứ kiểm thử và điều kiện kiểm thử.
2. Xác định những thành phần, chức năng, luồng nghiệp vụ, thuộc tính chất lượng, giao diện tích hợp, môi trường và loại dữ liệu cần được kiểm tra.
3. Chỉ ra nội dung thuộc phạm vi, ngoài phạm vi, chưa xác định hoặc chỉ được kiểm tra khi có điều kiện.
4. Dùng yêu cầu, user story, tiêu chí chấp nhận, thiết kế, hợp đồng giao diện, quy định và rủi ro làm **căn cứ kiểm thử (test basis)**.
5. Xây dựng bảng phạm vi có lý do, mức ưu tiên, người chịu trách nhiệm và rủi ro còn lại.
6. Điều chỉnh phạm vi khi yêu cầu, kiến trúc, phiên bản hoặc bối cảnh thay đổi; tránh tuyên bố bao phủ vượt quá bằng chứng đã có.

## 1. Tình huống mở đầu: “Đã kiểm thử thanh toán” có nghĩa là gì?

Một cửa hàng trực tuyến chuẩn bị phát hành tính năng thanh toán mới. Trong buổi họp, nhóm dự án thống nhất câu ngắn gọn: **“Đội QA sẽ kiểm thử thanh toán.”**

Nhưng mỗi người hiểu câu đó theo một cách:

- Người phát triển nghĩ cần kiểm tra hàm tính tổng tiền và tạo yêu cầu thanh toán.
- Người kiểm thử giao diện nghĩ cần kiểm tra màn hình chọn thẻ, nút xác nhận và thông báo thành công.
- Người phụ trách sản phẩm nghĩ cần kiểm tra cả luồng đặt hàng từ giỏ hàng đến email xác nhận.
- Đội vận hành muốn biết điều gì xảy ra khi cổng thanh toán chậm hoặc không phản hồi.
- Nhóm bảo mật quan tâm việc người dùng có thể sửa số tiền trong yêu cầu hoặc xem thông tin thanh toán của người khác hay không.

Nếu không làm rõ phạm vi, mọi người có thể hoàn thành phần việc của mình nhưng vẫn để trống một rủi ro quan trọng. Một bộ test có thể kiểm tra rất kỹ màn hình thanh toán trong khi chưa hề kiểm tra việc đơn hàng bị tạo hai lần khi người dùng nhấn nút nhiều lần.

Vì vậy, câu hỏi hữu ích không phải chỉ là **“Có kiểm thử thanh toán không?”**, mà là:

- Đối tượng nào đang được kiểm thử?
- Hành vi, thuộc tính chất lượng và rủi ro nào nằm trong phạm vi?
- Căn cứ nào xác định kết quả đúng?
- Thành phần và điều kiện nào được loại trừ, vì sao?
- Phần nào phụ thuộc môi trường, dữ liệu, bên thứ ba hoặc quyết định khác?
- Kết quả cuối cùng cho phép nhóm kết luận đến mức nào?

**Phạm vi kiểm thử** biến một ý định chung thành ranh giới công việc có thể lập kế hoạch, thực hiện, theo dõi và đánh giá.

## 2. Phạm vi kiểm thử là gì?

**Phạm vi kiểm thử (test scope)** mô tả phần sản phẩm hoặc sản phẩm công việc được chọn để kiểm thử, các khía cạnh sẽ được đánh giá, mức độ kiểm tra và những giới hạn liên quan. Nó giúp xác định **điều gì sẽ được kiểm tra, trong điều kiện nào và đến đâu**.

Một phạm vi có thể bao gồm:

- Đối tượng kiểm thử và các thành phần liên quan.
- Chức năng, luồng nghiệp vụ, giao diện và thuộc tính chất lượng cần đánh giá.
- Cấp độ kiểm thử và loại kiểm thử sẽ áp dụng.
- Nền tảng, trình duyệt, thiết bị, môi trường, cấu hình và dữ liệu.
- Rủi ro cần ưu tiên, chiều sâu kiểm tra và bằng chứng cần thu thập.
- Nội dung được loại trừ, phụ thuộc bên ngoài, giả định và giới hạn.
- Trách nhiệm, thời gian, điều kiện bắt đầu và điều kiện kết thúc.

Phạm vi có thể được mô tả trong test plan, test strategy cấp dự án, ticket, checklist hoặc tài liệu phù hợp với quy mô nhóm. Dù tài liệu ở dạng nào, người liên quan cần hiểu được **phần nào đã được kiểm tra, phần nào chưa và vì sao**.

### 2.1. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ trong cửa hàng trực tuyến |
| --- | --- | --- |
| **Phạm vi sản phẩm (product scope)** | Những năng lực, chức năng và kết quả mà sản phẩm dự định cung cấp. | Cho khách chọn hàng, đặt hàng và thanh toán trực tuyến. |
| **Đối tượng kiểm thử (test object)** | Hệ thống, thành phần hoặc sản phẩm công việc được đưa ra đánh giá. | Dịch vụ thanh toán, ứng dụng web, API tạo đơn hoặc tài liệu yêu cầu. |
| **Phạm vi kiểm thử (test scope)** | Phần đối tượng, hành vi, thuộc tính, điều kiện và mức độ được chọn để kiểm tra. | Kiểm tra tính đúng của tổng tiền, trạng thái đơn, xử lý timeout và phân quyền giao dịch trên bản web phát hành. |
| **Căn cứ kiểm thử (test basis)** | Thông tin dùng để xác định điều kiện và kết quả mong đợi. | Yêu cầu thanh toán, hợp đồng API, quy tắc nghiệp vụ, thiết kế và chính sách bảo mật. |
| **Điều kiện kiểm thử (test condition)** | Khía cạnh hoặc tình huống cụ thể cần được kiểm tra, có thể được chia thành nhiều test case. | Khi cổng thanh toán timeout, đơn hàng không bị ghi nhận là đã thanh toán. |
| **Test case** | Một tập hợp điều kiện, dữ liệu, bước thực hiện và kết quả mong đợi dùng để kiểm tra một tình huống. | Gửi yêu cầu thanh toán, giả lập timeout, xác nhận trạng thái giao dịch và đơn hàng. |

Những khái niệm này liên kết với nhau nhưng không thay thế nhau. Một test object có thể rất lớn, trong khi test scope chỉ chọn một phần của nó. Một test basis có thể chứa hàng trăm yêu cầu, nhưng không có nghĩa mọi yêu cầu đều được kiểm tra trong một vòng test.

### 2.2. Phạm vi kiểm thử không phải danh sách test case

Danh sách test case trả lời câu hỏi **“sẽ chạy những phép thử cụ thể nào?”**. Phạm vi trả lời câu hỏi rộng hơn: **“vì sao chọn những phép thử đó, chúng đại diện cho phần nào và bỏ lại những phần nào?”**

Ví dụ, ba test case kiểm tra thẻ hợp lệ, thẻ bị từ chối và thẻ hết hạn có thể thuộc phạm vi xác minh xử lý phản hồi thẻ. Nhưng chúng không tự động chứng minh đã kiểm tra:

- Quy tắc tính tổng tiền.
- Xử lý yêu cầu lặp lại.
- Quyền truy cập và bảo vệ dữ liệu.
- Tích hợp với dịch vụ tạo đơn.
- Hành vi trên thiết bị hoặc trình duyệt khác.
- Khả năng khôi phục sau sự cố.

Ngược lại, một phạm vi được viết rất rộng nhưng không chuyển thành điều kiện và test case cụ thể thì cũng chưa đủ để thực thi.

## 3. Xác định đối tượng kiểm thử

Đối tượng kiểm thử có thể là một sản phẩm hoàn chỉnh hoặc một phần nhỏ hơn. Trước tiên hãy xác định **đang đánh giá cái gì**, sau đó xác định ranh giới giữa phần được kiểm tra và phần liên quan.

### 3.1. Các loại đối tượng thường gặp

| Đối tượng | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| **Tài liệu yêu cầu** | Business requirement, user story, acceptance criteria | Yêu cầu có rõ, nhất quán, có thể kiểm chứng và phản ánh nhu cầu không? |
| **Thiết kế và mô hình** | Sơ đồ kiến trúc, luồng dữ liệu, thiết kế giao diện | Thiết kế có đáp ứng ràng buộc và xử lý đúng các trường hợp đã xác định không? |
| **Mã nguồn / đơn vị** | Hàm tính phí, lớp xử lý giao dịch | Logic và điều kiện biên có đúng không? |
| **Thành phần / dịch vụ** | API thanh toán, dịch vụ đơn hàng | Thành phần có thực hiện đúng hợp đồng và xử lý lỗi không? |
| **Hệ thống tích hợp** | Website, dịch vụ đơn hàng, cổng thanh toán, email | Các thành phần phối hợp có tạo ra kết quả đúng không? |
| **Cấu hình / dữ liệu** | Quyền truy cập, bảng phí, dữ liệu chuyển đổi | Cấu hình có phù hợp, dữ liệu có toàn vẹn và được kiểm soát không? |
| **Sản phẩm vận hành** | Quy trình triển khai, hướng dẫn hỗ trợ, cảnh báo | Người vận hành có thể triển khai, giám sát và xử lý tình huống theo yêu cầu không? |

Kiểm thử không chỉ nhắm vào mã nguồn. Một yêu cầu mâu thuẫn, cấu hình sai hoặc tài liệu hướng dẫn thiếu bước cũng có thể gây ra vấn đề chất lượng.

### 3.2. Xác định ranh giới thành phần

Giả sử luồng thanh toán có các thành phần:

1. Trình duyệt gửi yêu cầu xác nhận đơn.
2. Backend tính tổng tiền và kiểm tra tồn kho.
3. Backend gửi yêu cầu đến cổng thanh toán.
4. Cổng thanh toán trả trạng thái giao dịch.
5. Backend cập nhật trạng thái đơn.
6. Dịch vụ thông báo gửi email cho khách.

Nếu vòng kiểm thử chỉ bao gồm backend và cổng thanh toán giả lập, cần nói rõ:

- Có kiểm tra bước tính tổng tiền và gửi yêu cầu không?
- Cổng thanh toán là sandbox, mock hay hệ thống thật?
- Có kiểm tra việc cập nhật trạng thái đơn không?
- Email được kiểm tra nội dung, việc gửi hay chỉ xác minh lệnh gửi?
- Trình duyệt có nằm trong phạm vi hay API được gọi trực tiếp?
- Các bước ngoài ranh giới được mô phỏng như thế nào?

**Mô phỏng một thành phần không có nghĩa là đã kiểm thử thành phần thật.** Mock có thể giúp kiểm tra cách ứng dụng phản ứng với các phản hồi dự kiến, nhưng không chứng minh tích hợp thực tế với nhà cung cấp bên ngoài hoạt động đúng.

### 3.3. Sản phẩm công việc cũng cần ranh giới

Khi review tài liệu yêu cầu, phạm vi có thể bao gồm:

- Các yêu cầu thuộc chức năng thanh toán.
- Quy tắc chuyển trạng thái giao dịch.
- Định nghĩa timeout và thử lại.
- Các vai trò được phép xem giao dịch.

Nếu tài liệu không mô tả thời hạn giữ đơn khi thanh toán đang xử lý, đây có thể là khoảng trống cần làm rõ. Không nên tự viết expected result cho một quy tắc nghiệp vụ chưa được bên có thẩm quyền thống nhất.

## 4. Xác định căn cứ kiểm thử (test basis)

**Căn cứ kiểm thử** là nguồn thông tin mà người kiểm thử dùng để xác định điều kiện cần kiểm tra và đánh giá kết quả mong đợi. Chất lượng của căn cứ ảnh hưởng trực tiếp đến chất lượng test case.

### 4.1. Những nguồn căn cứ thường gặp

| Nguồn | Có thể cung cấp điều gì? | Điều cần kiểm tra khi sử dụng |
| --- | --- | --- |
| **Yêu cầu nghiệp vụ** | Mục tiêu, quy tắc và giới hạn nghiệp vụ | Có được phê duyệt, còn hiệu lực và không mâu thuẫn không? |
| **User story / use case** | Vai trò, mục tiêu và luồng tương tác | Có mô tả ngoại lệ và điều kiện trước/sau không? |
| **Acceptance criteria** | Điều kiện chấp nhận một tính năng | Có quan sát/đo được và thống nhất không? |
| **Đặc tả chức năng** | Đầu vào, đầu ra, quy tắc xử lý | Có trường hợp biên, dữ liệu không hợp lệ và lỗi không? |
| **Thiết kế / kiến trúc** | Thành phần, giao diện, luồng dữ liệu và phụ thuộc | Thiết kế có khớp phiên bản triển khai và yêu cầu không? |
| **Hợp đồng API** | Endpoint, schema, mã phản hồi, xác thực, giới hạn | Các bên tích hợp có cùng phiên bản hợp đồng không? |
| **Mã nguồn / cấu hình** | Logic hiện tại, nhánh xử lý, cấu hình triển khai | Đây là thông tin về hiện trạng; có thể chưa phản ánh hành vi mong muốn. |
| **Tiêu chuẩn / quy định / hợp đồng** | Nghĩa vụ và tiêu chí bên ngoài | Phạm vi áp dụng, phiên bản và người có thẩm quyền diễn giải đã rõ chưa? |
| **Rủi ro và phản hồi vận hành** | Sự cố cũ, hành vi bất thường, khu vực dễ sai | Có bằng chứng, mức ảnh hưởng và bối cảnh tái hiện không? |

Không phải dự án nào cũng có đầy đủ tất cả các nguồn. Với sản phẩm nhỏ, user story và tiêu chí chấp nhận có thể là căn cứ chính. Với hệ thống chịu quy định nghiêm ngặt, tiêu chuẩn và yêu cầu tuân thủ có thể cần được quản lý chặt chẽ hơn.

### 4.2. Đánh giá căn cứ trước khi viết test case

Với mỗi nguồn, hãy xem xét:

- **Tính đúng thẩm quyền:** ai xác nhận yêu cầu hoặc quy tắc này?
- **Phiên bản:** căn cứ áp dụng cho bản phát hành nào?
- **Tính rõ ràng:** có thể hiểu theo nhiều cách không?
- **Tính nhất quán:** có mâu thuẫn với nguồn khác không?
- **Tính kiểm chứng:** có thể quan sát hoặc đo kết quả không?
- **Tính đầy đủ:** đã nêu điều kiện, ngoại lệ, trạng thái và vai trò liên quan chưa?
- **Khả năng truy vết:** có ID hoặc liên kết để tìm lại nguồn không?

Nếu hai căn cứ mâu thuẫn, đừng tự chọn nguồn thuận tiện nhất rồi tiếp tục như thể vấn đề đã được giải quyết. Hãy ghi nhận xung đột, xác định người có thẩm quyền làm rõ và theo dõi quyết định.

### 4.3. Khi chưa có căn cứ đầy đủ

Ví dụ, tài liệu nói “thử lại thanh toán khi xảy ra lỗi tạm thời” nhưng không định nghĩa:

- Thử lại tự động hay do người dùng yêu cầu?
- Số lần tối đa là bao nhiêu?
- Khoảng chờ giữa các lần thử là bao lâu?
- Làm thế nào tránh thu tiền hai lần nếu lần đầu thành công nhưng phản hồi bị mất?
- Khi nào giao dịch được coi là thất bại cuối cùng?

Người kiểm thử có thể nêu các câu hỏi và rủi ro, đề xuất tình huống cần quyết định. Nhưng expected result cho những quy tắc này cần được thống nhất với người phụ trách nghiệp vụ/kỹ thuật. **Không biến giả định cá nhân thành yêu cầu đã được phê duyệt.**

## 5. Phân biệt nội dung trong phạm vi và ngoài phạm vi

Một nội dung **trong phạm vi (in scope)** là phần được lựa chọn để kiểm tra trong vòng kiểm thử hoặc mục tiêu đã xác định. Nội dung **ngoài phạm vi (out of scope)** là phần được loại khỏi vòng đó, thường vì giới hạn mục tiêu, quyền truy cập, thời gian, môi trường hoặc quyết định quản lý rủi ro.

Ngoài hai nhóm này, thực tế còn có trạng thái **chưa xác định** và **có điều kiện**. Ghi rõ các trạng thái này giúp tránh hiểu nhầm rằng một nội dung chưa được quyết định đã bị loại trừ.

### 5.1. Bốn trạng thái nên sử dụng

| Trạng thái | Ý nghĩa | Cách ghi nhận |
| --- | --- | --- |
| **In scope** | Đã thống nhất sẽ kiểm tra trong vòng này. | Ghi nội dung, căn cứ, cách kiểm tra và mức ưu tiên. |
| **Out of scope** | Đã quyết định loại khỏi vòng này. | Ghi lý do, người quyết định, rủi ro còn lại và cách xử lý nếu cần. |
| **Pending / TBD** | Chưa đủ thông tin hoặc chưa có quyết định. | Ghi câu hỏi mở, người chịu trách nhiệm và thời điểm cần quyết định. |
| **Conditional** | Chỉ thực hiện khi có điều kiện cụ thể. | Ghi điều kiện kích hoạt, phụ thuộc, phương án thay thế và ảnh hưởng nếu không đáp ứng. |

Ví dụ:

- Kiểm tra API tạo giao dịch trong sandbox: **In scope**.
- Kiểm tra tải ở mức hàng triệu giao dịch đồng thời khi vòng này chỉ dành cho kiểm thử chức năng: có thể **Out of scope**, nếu đã có quyết định và kế hoạch đánh giá hiệu năng riêng.
- Xác minh quy tắc hoàn tiền khi tài liệu chưa được phê duyệt: **Pending**.
- Kiểm tra tích hợp với cổng thanh toán thật sau khi nhà cung cấp cấp môi trường và thông tin truy cập: **Conditional**.

Không nên gộp mọi thứ chưa thực hiện vào “out of scope”. Một nội dung bị chặn do môi trường chưa sẵn sàng vẫn là việc cần theo dõi, không phải quyết định loại bỏ.

### 5.2. Ví dụ bảng phạm vi cho tính năng thanh toán

Giả sử mục tiêu của vòng kiểm thử là đánh giá chức năng thanh toán trực tuyến của phiên bản web chuẩn bị phát hành. Bảng sau là **ví dụ minh họa**, cần được điều chỉnh theo dự án thật.

| Hạng mục | Trạng thái | Lý do / ghi chú |
| --- | --- | --- |
| Tính tổng tiền, thuế và phí theo quy tắc đã phê duyệt | In scope | Ảnh hưởng trực tiếp số tiền khách phải trả. |
| Gửi yêu cầu thanh toán và xử lý kết quả thành công/từ chối | In scope | Luồng cốt lõi của tính năng. |
| Timeout, phản hồi chậm và yêu cầu lặp | In scope | Rủi ro giao dịch không nhất quán hoặc bị thu tiền trùng. |
| Cập nhật trạng thái đơn và trạng thái giao dịch | In scope | Cần bảo đảm trạng thái nhất quán giữa các thành phần. |
| Phân quyền xem và thao tác giao dịch | In scope | Bảo vệ dữ liệu và ngăn thao tác trái phép. |
| Email xác nhận thanh toán | Conditional | Kiểm tra khi dịch vụ email tích hợp có sẵn; nếu dùng mock phải ghi rõ giới hạn. |
| Hiệu năng tải cực đại | Out of scope trong vòng chức năng | Có kế hoạch performance test riêng; rủi ro không được coi là đã đóng. |
| Đối soát kế toán cuối ngày | Pending | Cần chủ quy trình xác nhận quy tắc và dữ liệu đầu vào. |
| Ứng dụng di động native | Out of scope | Vòng này chỉ đánh giá web; cần kế hoạch riêng cho ứng dụng di động. |

Một bảng phạm vi tốt có thể có thêm cột ID yêu cầu, mức rủi ro, test level, môi trường, chủ sở hữu và bằng chứng hoàn thành.

### 5.3. Loại trừ phải có lý do và người chấp nhận rủi ro

Một mục không được kiểm tra có thể vì:

- Không thuộc mục tiêu của vòng kiểm thử.
- Được kiểm tra ở một vòng hoặc nhóm khác.
- Thành phần ngoài quyền kiểm soát, chưa có môi trường hoặc chưa có dữ liệu.
- Ràng buộc thời gian, ngân sách hoặc nhân lực.
- Không có căn cứ đủ rõ để xác định kết quả mong đợi.
- Rủi ro được đánh giá thấp hơn các mục được ưu tiên trong vòng này.

Tuy nhiên, **“không đủ thời gian” không làm rủi ro biến mất**. Cần nêu phần chưa kiểm tra, tác động tiềm tàng, phương án giảm thiểu và người có trách nhiệm chấp nhận rủi ro nếu vẫn phát hành.

## 6. Các chiều cần xem xét khi lập phạm vi

Phạm vi không nên chỉ là danh sách chức năng. Hãy rà soát các chiều sau để tránh bỏ sót.

### 6.1. Theo chức năng và luồng nghiệp vụ

Xác định chức năng, quy tắc, trạng thái và hành trình người dùng:

- Chức năng chính và chức năng phụ.
- Luồng thành công, luồng thay thế và luồng ngoại lệ.
- Quy tắc nghiệp vụ, điều kiện biên và tính toán.
- Trạng thái trước/sau và chuyển trạng thái.
- Quyền theo vai trò và hành động được phép.
- Các luồng liên quan khi một chức năng thay đổi.

Ví dụ: kiểm tra thanh toán thành công thôi chưa đủ nếu không xem xét giao dịch bị từ chối, đang xử lý, timeout, hủy hoặc nhận phản hồi trễ.

### 6.2. Theo thuộc tính chất lượng

Tùy loại sản phẩm, có thể xem xét:

| Thuộc tính | Câu hỏi định hướng |
| --- | --- |
| **Chức năng** | Hệ thống có thực hiện đúng công việc được yêu cầu không? |
| **Hiệu năng / hiệu quả** | Thời gian phản hồi, thông lượng và mức sử dụng tài nguyên có phù hợp không? |
| **Tương thích** | Có phối hợp đúng với trình duyệt, hệ điều hành, dịch vụ và phiên bản liên quan không? |
| **Khả dụng (usability)** | Người dùng mục tiêu có hiểu và hoàn thành tác vụ được không? |
| **Độ tin cậy** | Hệ thống có duy trì hành vi ổn định và phục hồi phù hợp sau lỗi không? |
| **Bảo mật** | Có bảo vệ tính bí mật, toàn vẹn, xác thực và quyền truy cập không? |
| **Khả năng bảo trì** | Thay đổi có thể được kiểm soát, chẩn đoán và kiểm thử lại không? |
| **Tính linh hoạt / khả năng thích ứng** | Có thể vận hành trong nền tảng, cấu hình hoặc môi trường dự kiến không? |
| **An toàn** | Failure có thể gây hại cho con người, tài sản hoặc môi trường không? |

Không phải mọi dự án cần kiểm tra mọi thuộc tính ở cùng mức độ. Hãy dựa trên mục tiêu sản phẩm, rủi ro, tiêu chuẩn áp dụng và thỏa thuận chất lượng.

### 6.3. Theo cấp độ kiểm thử

Phạm vi nên chỉ ra cấp độ nào sẽ được áp dụng:

- **Component / unit:** kiểm tra đơn vị nhỏ, ví dụ hàm tính tổng tiền.
- **Integration:** kiểm tra tương tác giữa các thành phần, ví dụ backend và cổng thanh toán.
- **System:** kiểm tra hệ thống hoàn chỉnh, ví dụ người dùng hoàn tất đặt hàng.
- **Acceptance:** xác nhận tiêu chí chấp nhận và mục đích sử dụng với các bên liên quan.

Một chức năng có thể được kiểm tra ở nhiều cấp độ. Nếu unit test đã kiểm tra hàm tính phí, điều đó không thay thế kiểm tra tích hợp xem dịch vụ tạo đơn có dùng đúng kết quả đó không.

### 6.4. Theo nền tảng, thiết bị và môi trường

Nêu rõ các tổ hợp được chọn, ví dụ:

- Trình duyệt và phiên bản.
- Hệ điều hành, thiết bị, kích thước màn hình.
- Mạng ổn định, mạng chậm, mất kết nối.
- Môi trường development, test, staging hoặc sandbox.
- Cấu hình vùng, múi giờ, ngôn ngữ, tiền tệ.
- Dịch vụ giả lập và dịch vụ thật.

Không nên ghi chung “kiểm tra trên nhiều trình duyệt” nếu không chỉ rõ trình duyệt nào và phiên bản nào. Nếu chỉ kiểm tra trên một môi trường, báo cáo phải nói rõ giới hạn đó.

### 6.5. Theo dữ liệu và vai trò

Xác định loại dữ liệu và danh tính cần thiết:

- Dữ liệu hợp lệ, không hợp lệ, thiếu, biên và dữ liệu lớn.
- Dữ liệu mới, dữ liệu cũ và dữ liệu sau chuyển đổi.
- Tài khoản khách, nhân viên, quản trị viên và người dùng không có quyền.
- Dữ liệu có quan hệ, dữ liệu trùng, dữ liệu đã xóa hoặc hết hạn.
- Dữ liệu giả lập, dữ liệu ẩn danh và dữ liệu được phép sử dụng.

Không dùng dữ liệu cá nhân hoặc dữ liệu thanh toán thật nếu dữ liệu giả lập/an toàn đủ đáp ứng mục tiêu. Nếu cần dữ liệu đặc biệt, phải xác định quyền truy cập, cách bảo vệ và quy trình làm sạch.

### 6.6. Theo giao diện tích hợp và phụ thuộc

Liệt kê các hệ thống mà đối tượng kiểm thử tương tác:

- API nội bộ và API của nhà cung cấp.
- Cổng thanh toán, dịch vụ email, SMS, định danh.
- Cơ sở dữ liệu, hàng đợi, bộ nhớ đệm.
- Thiết bị hoặc phần cứng.
- Dịch vụ vận hành, giám sát và sao lưu.

Với mỗi phụ thuộc, xác định phần nào được kiểm tra thật, phần nào được mock/stub, hợp đồng phiên bản nào được dùng và ai chịu trách nhiệm xác nhận phần ngoài ranh giới.

## 7. Từ test basis đến điều kiện kiểm thử

Một cách làm có hệ thống là đi từ căn cứ đến điều kiện, rồi đến test case và bằng chứng.

~~~mermaid
flowchart TD
    A["Căn cứ kiểm thử<br/>yêu cầu, thiết kế, hợp đồng, rủi ro"] --> B["Xác định đối tượng<br/>và ranh giới"]
    B --> C["Chọn phạm vi<br/>in / out / pending / conditional"]
    C --> D["Trích xuất điều kiện kiểm thử"]
    D --> E["Thiết kế test case<br/>dữ liệu, bước, expected result"]
    E --> F["Chuẩn bị môi trường và dữ liệu"]
    F --> G["Thực thi, ghi nhận bằng chứng"]
    G --> H["Đánh giá bao phủ<br/>và rủi ro còn lại"]
    H --> I{"Có thay đổi căn cứ<br/>hoặc phạm vi?"}
    I -- "Có" --> A
    I -- "Không" --> J["Báo cáo trong giới hạn đã xác định"]
~~~

### 7.1. Ví dụ từ yêu cầu đến điều kiện

Giả sử căn cứ đã được phê duyệt:

> Khi cổng thanh toán xác nhận giao dịch thành công, hệ thống cập nhật giao dịch thành “Đã thanh toán” và đơn hàng sang trạng thái “Đang xử lý”. Một yêu cầu xác nhận lặp lại có cùng mã giao dịch không được tạo thêm giao dịch thu tiền.

Có thể trích xuất điều kiện kiểm thử:

1. Giao dịch thành công cập nhật đúng trạng thái.
2. Đơn hàng được cập nhật đúng sau xác nhận.
3. Cùng một mã giao dịch được gửi lặp không tạo thêm lần thu tiền.
4. Phản hồi thành công đến trễ sau timeout được xử lý nhất quán.
5. Một mã giao dịch không thể cập nhật đơn hàng khác.

Mỗi điều kiện có thể cần nhiều test case với dữ liệu, vai trò, thứ tự sự kiện và môi trường khác nhau. Nếu yêu cầu chưa nói rõ cách xử lý phản hồi đến trễ, cần ghi câu hỏi mở trước khi kết luận expected result.

### 7.2. Đừng nhầm “đã có test” với “đã bao phủ điều kiện”

Một điều kiện có thể có một test case nhưng test case đó chưa thử đủ biến thể. Ví dụ kiểm tra thanh toán lặp chỉ dùng hai yêu cầu tuần tự, trong khi rủi ro thực tế là hai yêu cầu đến đồng thời. Cần xem điều kiện, rủi ro và kỹ thuật kiểm thử có đại diện cho hành vi cần kiểm tra không.

Một bảng truy vết đơn giản:

| ID căn cứ | Điều kiện | Test case | Trạng thái thực thi | Bằng chứng |
| --- | --- | --- | --- | --- |
| PAY-REQ-01 | Thanh toán thành công cập nhật trạng thái | PAY-TC-01 | Pass | Log giao dịch và trạng thái đơn |
| PAY-REQ-02 | Không thu tiền trùng khi gửi lặp | PAY-TC-02, PAY-TC-03 | Chưa chạy | Chưa có |
| PAY-REQ-03 | Người không có quyền không xem được giao dịch | PAY-TC-04 | Fail | Phản hồi API và log xác thực |

ID và trạng thái trong bảng chỉ minh họa. Trong dự án thật, cần dùng mã căn cứ và công cụ quản lý chính thức của nhóm.

## 8. Xác định phạm vi theo rủi ro

Khi thời gian và nguồn lực có hạn, không thể kiểm tra mọi thứ ở cùng chiều sâu. Cần đánh giá **khả năng xảy ra**, **mức độ tác động** và những yếu tố như khả năng phát hiện, mức độ không chắc chắn hoặc nghĩa vụ bắt buộc theo bối cảnh.

### 8.1. Ví dụ xếp ưu tiên

| Hạng mục | Tác động nếu sai | Hướng ưu tiên |
| --- | --- | --- |
| Tính sai số tiền phải thu | Có thể gây thiệt hại tài chính và tranh chấp | Rất cao |
| Ghi nhận giao dịch hai lần khi retry | Có thể thu tiền trùng và làm sai đối soát | Rất cao |
| Người dùng trái quyền xem dữ liệu giao dịch | Rủi ro bảo mật và riêng tư | Rất cao |
| Email xác nhận đến chậm vài phút | Ảnh hưởng trải nghiệm; mức độ phụ thuộc nghiệp vụ | Trung bình hoặc cao theo yêu cầu |
| Một biểu tượng phụ lệch nhẹ | Thường có tác động thấp | Thấp hơn, trừ khi cản trở tác vụ hoặc khả năng truy cập |

Các mức trên là ví dụ, không phải phân loại cố định. Một vấn đề giao diện có thể rất nghiêm trọng nếu làm người dùng bấm nhầm thanh toán hoặc không tiếp cận được chức năng quan trọng.

### 8.2. Quy trình ưu tiên thực tế

1. Liệt kê chức năng, luồng, thuộc tính và phụ thuộc liên quan.
2. Xác định điều gì có thể sai và hậu quả với người dùng, tổ chức hoặc hệ thống khác.
3. Ước lượng khả năng xảy ra dựa trên độ phức tạp, lịch sử lỗi, thay đổi gần đây và số lượng tương tác.
4. Xem xét nghĩa vụ bắt buộc, yêu cầu bảo mật/an toàn và hậu quả khó khắc phục.
5. Chọn độ sâu kiểm thử và kỹ thuật phù hợp.
6. Ghi lại những phần không thể kiểm tra và người chấp nhận rủi ro còn lại.

**Ưu tiên thấp không đồng nghĩa không cần ghi nhận.** Nó chỉ cho biết thứ tự và chiều sâu trong bối cảnh nguồn lực hiện tại.

### 8.3. Phân biệt mức ưu tiên và trạng thái phạm vi

Một mục có thể là:

- **In scope, priority high:** phải kiểm tra trong vòng hiện tại và cần ưu tiên.
- **In scope, priority low:** vẫn thuộc phạm vi, có thể kiểm tra sau.
- **Out of scope, high risk:** bị loại khỏi vòng này nhưng rủi ro cần được công khai và có quyết định chấp nhận hoặc kế hoạch riêng.
- **Pending, high risk:** thiếu quyết định/căn cứ; cần được đẩy lên để giải quyết sớm.

Không nên âm thầm chuyển một hạng mục rủi ro cao thành out of scope chỉ vì khó thực hiện.

## 9. Viết một tuyên bố phạm vi kiểm thử rõ ràng

Một tuyên bố phạm vi nên đủ cụ thể để người khác có thể trả lời: **đã kiểm tra những gì, theo căn cứ nào, trong điều kiện nào, và còn giới hạn gì?**

### 9.1. Mẫu tham khảo

~~~text
Tên vòng kiểm thử:
Mục tiêu:
Phiên bản / bản build:
Đối tượng kiểm thử:
Căn cứ kiểm thử và phiên bản:
Phạm vi trong (In scope):
- Chức năng / luồng:
- Thuộc tính chất lượng:
- Cấp độ và loại kiểm thử:
- Nền tảng / môi trường:
- Dữ liệu / vai trò:
- Giao diện tích hợp:

Ngoài phạm vi (Out of scope):
- Nội dung:
- Lý do:
- Người quyết định:
- Rủi ro còn lại / kế hoạch xử lý:

Chưa xác định (Pending):
- Câu hỏi:
- Người phụ trách:
- Thời hạn quyết định:

Có điều kiện (Conditional):
- Điều kiện cần:
- Phương án thay thế:
- Ảnh hưởng nếu điều kiện không đạt:

Giả định và ràng buộc:
Phụ thuộc:
Tiêu chí bắt đầu:
Tiêu chí kết thúc:
Bằng chứng cần lưu:
Người chịu trách nhiệm:
Ngày cập nhật / lịch sử thay đổi:
~~~

Không cần dùng đủ mọi trường trong mọi dự án. Với một thay đổi nhỏ, có thể ghi ngắn trong ticket. Với hệ thống phức tạp hoặc rủi ro cao, phạm vi nên được quản lý chặt và có lịch sử thay đổi.

### 9.2. Ví dụ tuyên bố phạm vi ngắn

**Mục tiêu:** kiểm tra chức năng thanh toán thẻ của website ở bản build phát hành dự kiến.

**Trong phạm vi:** tính tổng tiền theo yêu cầu đã duyệt; gửi yêu cầu đến cổng thanh toán sandbox; xử lý phản hồi thành công, từ chối, timeout và gửi lặp; cập nhật trạng thái giao dịch/đơn hàng; phân quyền xem giao dịch; kiểm tra trên hai trình duyệt được hỗ trợ theo ma trận tương thích đã thống nhất.

**Ngoài phạm vi của vòng này:** kiểm thử hiệu năng tải cực đại và ứng dụng di động native. Hai mục có kế hoạch riêng; kết quả của vòng chức năng không được dùng để tuyên bố hai mục đã đạt.

**Có điều kiện:** email xác nhận được kiểm tra tích hợp thật nếu dịch vụ email staging sẵn sàng; nếu chỉ dùng mock, báo cáo chỉ xác nhận ứng dụng phát ra yêu cầu gửi theo hợp đồng mô phỏng.

**Chưa xác định:** quy tắc đối soát cuối ngày đang chờ chủ quy trình phê duyệt; không tạo expected result giả định cho phần này.

**Giới hạn:** kết quả sandbox không chứng minh cổng thanh toán production hoạt động giống hệt. Cần xác nhận tích hợp production theo quy trình được phê duyệt trước phát hành.

Tuyên bố này giúp người đọc không hiểu nhầm “đã kiểm thử thanh toán” thành “đã kiểm tra mọi khía cạnh của mọi kênh thanh toán”.

## 10. Quản lý phạm vi khi dự án thay đổi

Phạm vi không phải tài liệu viết một lần rồi giữ nguyên bất kể thay đổi. Nó phải được xem xét lại khi căn cứ, kiến trúc, rủi ro hoặc môi trường đổi.

### 10.1. Những sự kiện có thể làm thay đổi phạm vi

- Yêu cầu mới hoặc acceptance criteria thay đổi.
- Sửa lỗi ảnh hưởng đến thành phần dùng chung.
- Thêm/bỏ API hoặc nhà cung cấp.
- Nâng phiên bản thư viện, nền tảng, trình duyệt hoặc cơ sở dữ liệu.
- Thay đổi mô hình quyền, dữ liệu hoặc chính sách bảo mật.
- Phát hiện rủi ro mới từ review, test, production incident hoặc phản hồi người dùng.
- Thay đổi thời gian, nhân lực, môi trường hay mức chấp nhận rủi ro.

### 10.2. Đánh giá ảnh hưởng của thay đổi

Khi một yêu cầu thay đổi, hãy lần theo:

1. **Căn cứ nào đổi?** Ghi ID, phiên bản, nội dung và người xác nhận.
2. **Đối tượng nào chịu ảnh hưởng?** Thành phần trực tiếp và thành phần phụ thuộc.
3. **Điều kiện/test case nào cần thêm, sửa hoặc bỏ?**
4. **Rủi ro nào tăng hoặc giảm?** Có cần kiểm tra hồi quy không?
5. **Môi trường và dữ liệu có cần cập nhật?**
6. **Phạm vi, lịch và trách nhiệm có thay đổi không?**
7. **Bằng chứng nào cần lưu để chứng minh thay đổi đã được kiểm tra?**

Ví dụ: cổng thanh toán bổ sung trạng thái “Đang xác minh”. Nhóm không chỉ thêm một test case cho trạng thái mới; cần xem trạng thái này ảnh hưởng thời hạn giữ đơn, email thông báo, thao tác thử lại, báo cáo giao dịch và quy tắc hoàn tiền như thế nào.

### 10.3. Quản lý thay đổi phạm vi minh bạch

Không nên lặng lẽ xóa một hạng mục khỏi kế hoạch vì sắp hết thời gian. Hãy ghi:

- Nội dung thay đổi và lý do.
- Tác động đến mục tiêu và độ bao phủ.
- Rủi ro phát sinh hoặc còn tồn tại.
- Người phê duyệt/chấp nhận.
- Kế hoạch thay thế, thời điểm kiểm tra lại.

Điều này đặc biệt quan trọng khi nhóm cần báo cáo cho người quyết định phát hành.

## 11. Các lỗi thường gặp khi xác định phạm vi

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ ghi “test chức năng thanh toán” | Mỗi người hiểu phạm vi khác nhau | Ghi rõ luồng, trạng thái, tích hợp và điều kiện. |
| Chỉ dựa vào mã nguồn | Có thể kiểm tra hiện trạng nhưng bỏ qua hành vi mong muốn | Kết hợp yêu cầu, hợp đồng, tiêu chí chấp nhận và rủi ro. |
| Coi mọi thứ không chạy trong vòng này là out of scope | Che giấu mục bị chặn hoặc chưa có quyết định | Dùng riêng Pending và Conditional. |
| Loại trừ không có lý do | Rủi ro biến mất khỏi báo cáo | Ghi lý do, người quyết định và rủi ro còn lại. |
| Ghi “test trên nhiều thiết bị” | Không thể biết đã kiểm tra nền tảng nào | Liệt kê thiết bị, hệ điều hành, trình duyệt và phiên bản. |
| Dùng mock nhưng báo tích hợp thật đã đạt | Kết luận vượt quá bằng chứng | Nêu rõ thành phần mô phỏng và giới hạn xác nhận. |
| Chỉ theo dõi số lượng test case | Bỏ sót luồng hoặc rủi ro quan trọng | Truy vết từ căn cứ, điều kiện, rủi ro đến bằng chứng. |
| Không cập nhật phạm vi khi yêu cầu đổi | Test cũ không còn đại diện cho phiên bản mới | Đánh giá tác động và cập nhật có kiểm soát. |
| Không phân biệt phạm vi với mức ưu tiên | Mục thuộc phạm vi có thể bị bỏ qua mà không ghi nhận | Theo dõi trạng thái phạm vi và ưu tiên riêng. |
| Tự đặt expected result khi yêu cầu mơ hồ | Test có thể kiểm tra một giả định sai | Ghi câu hỏi, xin quyết định và cập nhật test basis. |

## 12. Bài thực hành: xác định phạm vi cho tính năng mã giảm giá

### Bối cảnh

Một cửa hàng trực tuyến bổ sung chức năng nhập mã giảm giá khi thanh toán. Yêu cầu đã được phê duyệt:

- Mỗi đơn hàng chỉ áp dụng một mã giảm giá.
- Mã hợp lệ được giảm 10% tiền hàng, tối đa 100.000 đồng.
- Mã chỉ áp dụng cho sản phẩm thuộc danh mục được phép.
- Mã hết hạn hoặc không hợp lệ không được áp dụng.
- Khi đơn hàng được xác nhận, hệ thống lưu mã đã dùng cùng số tiền giảm.

Giả sử vòng kiểm thử hiện tại dành cho **chức năng mã giảm giá trên website**, môi trường test có dịch vụ đơn hàng nhưng chưa có môi trường tích hợp hệ thống kế toán. Các quy tắc khác như hoàn tiền sau khi hủy đơn chưa được mô tả trong yêu cầu nêu trên.

### Nhiệm vụ

1. Xác định đối tượng kiểm thử và căn cứ kiểm thử.
2. Liệt kê ít nhất năm hạng mục in scope.
3. Đề xuất hai hạng mục out of scope có lý do hợp lý cho vòng hiện tại.
4. Nêu một hạng mục pending và một hạng mục conditional.
5. Tạo ít nhất năm điều kiện kiểm thử, bao gồm trường hợp biên.
6. Chỉ ra một rủi ro còn lại nếu nhóm chỉ kiểm tra giao diện nhập mã.
7. Nêu bằng chứng cần lưu để báo cáo mức độ bao phủ.

### Gợi ý đáp án

**1. Đối tượng và căn cứ**

- Đối tượng: giao diện nhập mã, logic xác thực/áp dụng giảm giá, API tính tổng, dữ liệu lưu mã và số tiền giảm, luồng xác nhận đơn.
- Căn cứ: năm quy tắc nghiệp vụ đã được phê duyệt trong đề bài; hợp đồng API và thiết kế liên quan nếu có. Nếu chưa có hợp đồng API thì cần ghi nhận phần đó chưa có căn cứ chi tiết, không tự suy diễn schema.

**2. In scope**

- Mã hợp lệ và sản phẩm thuộc danh mục được phép.
- Mã không hợp lệ và mã hết hạn.
- Chỉ áp dụng một mã trên một đơn.
- Tính 10% và giới hạn tối đa 100.000 đồng.
- Không áp dụng mã cho sản phẩm ngoài danh mục.
- Lưu mã và số tiền giảm khi xác nhận đơn.
- Tính lại tổng thanh toán và bảo đảm số tiền hiển thị nhất quán với đơn được lưu.

**3. Out of scope có lý do**

- Kiểm thử đối soát kế toán cuối kỳ trong vòng này vì môi trường kế toán tích hợp chưa sẵn sàng; phải ghi đây là rủi ro/phạm vi còn lại và xác định kế hoạch kiểm tra riêng.
- Kiểm thử ứng dụng di động native nếu mục tiêu vòng hiện tại chỉ là website; không suy rộng kết quả web sang mobile.

Việc loại trừ chỉ hợp lý nếu người phụ trách phạm vi chấp thuận và rủi ro được ghi nhận.

**4. Pending và Conditional**

- **Pending:** quy tắc hoàn tiền khi đơn đã dùng mã giảm giá bị hủy; yêu cầu chưa nêu cách hoàn lại hạn mức hoặc mã.
- **Conditional:** kiểm tra dữ liệu đơn được đồng bộ sang kế toán khi môi trường tích hợp được cấp; nếu chỉ dùng stub, kết quả chỉ xác nhận hành vi theo stub.

**5. Điều kiện kiểm thử**

- Mã hợp lệ, đúng danh mục, giảm đúng 10%.
- Giá trị giảm 10% vượt 100.000 đồng thì chỉ giảm tối đa 100.000 đồng.
- Mã hợp lệ nhưng sản phẩm không thuộc danh mục thì không được áp dụng.
- Mã hết hạn bị từ chối.
- Mã không tồn tại bị từ chối và không thay đổi tổng tiền.
- Thử nhập mã thứ hai sau khi một mã đã được áp dụng; kết quả phải tuân theo quy tắc chỉ một mã.
- Sau khi xác nhận đơn, mã và số tiền giảm được lưu đúng.

Với trường hợp thời điểm hết hạn, cần xác định rõ cách tính và múi giờ nếu đặc tả chưa nói. Không tự đặt expected result cho thời điểm biên khi căn cứ chưa đầy đủ.

**6. Rủi ro nếu chỉ kiểm tra giao diện**

Giao diện có thể hiển thị mức giảm đúng nhưng backend vẫn nhận một mã khác hoặc lưu sai số tiền. Người dùng có thể sửa request, gửi lặp hoặc bỏ qua giao diện. Vì vậy cần kiểm tra logic phía server, dữ liệu lưu, API và quyền hạn phù hợp.

**7. Bằng chứng**

- ID yêu cầu/căn cứ và phiên bản.
- Danh sách điều kiện và test case liên kết.
- Dữ liệu đầu vào, cấu hình mã và môi trường.
- Kết quả mong đợi/thực tế, trạng thái Pass/Fail/Blocked/Not run theo quy ước nhóm.
- Log, phản hồi API, ảnh chụp hoặc bản ghi dữ liệu đã loại thông tin nhạy cảm.
- Các hạng mục out of scope, pending, conditional và rủi ro còn lại.

Bài tập không có một danh sách phạm vi duy nhất cho mọi cửa hàng. Điều quan trọng là bạn giải thích được lựa chọn bằng căn cứ, rủi ro và mục tiêu của vòng kiểm thử.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Phạm vi kiểm thử và danh sách test case khác nhau ở điểm nào?

**Đáp án:** Phạm vi xác định ranh giới, mục tiêu, phần được/không được kiểm tra và điều kiện thực hiện. Test case là phép kiểm tra cụ thể được thiết kế bên trong phạm vi đó.

**Câu 2.** Một API được kiểm thử với mock của cổng thanh toán. Có thể kết luận tích hợp thật với nhà cung cấp đã đạt không?

**Đáp án:** Không. Kết quả chỉ xác nhận hành vi của ứng dụng khi tương tác với mock theo cấu hình đã dùng. Tích hợp thật cần được kiểm tra trong môi trường và điều kiện phù hợp.

**Câu 3.** Hạng mục chưa có quyết định nghiệp vụ nên được ghi là out of scope hay pending?

**Đáp án:** Thường nên ghi pending vì chưa có quyết định loại trừ. Cần nêu câu hỏi, người chịu trách nhiệm và thời hạn làm rõ.

**Câu 4.** Một hạng mục thuộc phạm vi nhưng có mức ưu tiên thấp có thể bị bỏ qua mà không ghi nhận không?

**Đáp án:** Không. Nếu chưa thực hiện, phải cập nhật trạng thái và lý do, nêu ảnh hưởng đến độ bao phủ và rủi ro còn lại.

**Câu 5.** Khi yêu cầu thay đổi, vì sao cần xem lại phạm vi và test case?

**Đáp án:** Vì thay đổi có thể ảnh hưởng đến đối tượng, điều kiện, dữ liệu, tích hợp và rủi ro. Bộ test cũ có thể không còn đại diện cho hành vi cần xác nhận.

**Câu 6.** Tại sao test basis không nên chỉ lấy từ mã nguồn hiện tại?

**Đáp án:** Mã nguồn cho biết cách hệ thống đang được triển khai, nhưng không tự chứng minh cách đó là điều đúng theo nhu cầu hoặc quy tắc đã được phê duyệt. Cần đối chiếu với yêu cầu, hợp đồng, tiêu chí chấp nhận và các căn cứ có thẩm quyền khác.

## 14. Tổng kết

Xác định phạm vi là bước nền tảng để kiểm thử có mục tiêu và có thể giải thích được:

- **Đối tượng kiểm thử** cho biết đang đánh giá hệ thống, thành phần hay sản phẩm công việc nào.
- **Căn cứ kiểm thử** cho biết dựa vào nguồn nào để xác định điều kiện và kết quả mong đợi.
- **Phạm vi kiểm thử** xác định nội dung, chiều đánh giá, mức độ và điều kiện sẽ được kiểm tra.
- Phân biệt rõ **in scope, out of scope, pending và conditional** để không che giấu nội dung chưa thực hiện hoặc chưa có quyết định.
- Xem xét chức năng, thuộc tính chất lượng, cấp độ, nền tảng, dữ liệu, vai trò và tích hợp để tránh phạm vi quá hẹp.
- Ưu tiên theo rủi ro; mọi loại trừ cần có lý do, người chịu trách nhiệm và rủi ro còn lại.
- Khi căn cứ hoặc sản phẩm thay đổi, phải đánh giá tác động và cập nhật phạm vi, điều kiện, test case cùng bằng chứng.

Một tuyên bố “đã kiểm thử” chỉ có ý nghĩa khi người đọc biết **đã kiểm tra phần nào, dựa trên căn cứ nào, trong điều kiện nào và còn điều gì chưa được kiểm chứng**. Đây là nền tảng để các kỹ năng thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn phương pháp kiểm thử và đánh giá độ bao phủ theo rủi ro tạo ra kết quả đáng tin cậy.
