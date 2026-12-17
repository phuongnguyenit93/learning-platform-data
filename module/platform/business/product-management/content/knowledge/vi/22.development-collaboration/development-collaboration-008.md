# Xử lý phát sinh, thay đổi ưu tiên và giới hạn công việc đang làm

> **Trọng tâm bài học:** Phân loại phát sinh bằng tác động tới người dùng và thiệt hại do chờ, rồi chuyển quyết định ưu tiên thành thay đổi phạm vi, năng lực và lời hứa cụ thể. **Nguyên tắc cốt lõi:** Khi công việc đã đầy, nhận thêm phải đi kèm hoàn tất việc cũ hoặc ngoại lệ được phê duyệt minh bạch; chuyển việc sang bị chặn hay tạm dừng không làm nó biến mất khỏi WIP đầu-cuối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thông tin mới cần ghi nhận với tình huống cần ngắt công việc hiện tại.
- Tổ chức tiếp nhận và phân loại phát sinh theo tác động, mức khẩn cấp và độ tin cậy của bằng chứng.
- Đưa ra quyết định đổi ưu tiên kèm đánh đổi cụ thể, người chịu trách nhiệm và thời điểm xem xét lại.
- Thiết lập giới hạn công việc đang làm phù hợp với luồng phát triển, bao gồm cả kiểm thử và công việc bị chặn.
- Theo dõi việc thay đổi ưu tiên có giúp nhóm hoàn tất kết quả quan trọng hơn hay chỉ tạo thêm gián đoạn.

Trong quá trình phát triển sản phẩm, kế hoạch luôn gặp thông tin mới: người dùng không hoàn tất được một bước quan trọng, một giả thuyết bị bác bỏ, đối tác chậm bàn giao hoặc một cơ hội kinh doanh xuất hiện. Nhiệm vụ của Product Manager (PM) không phải là bảo vệ mọi hạng mục đã lên kế hoạch, cũng không phải nhận mọi yêu cầu mới. PM cần cùng nhóm quyết định điều gì đáng thay đổi, công việc nào phải nhường chỗ và kết quả nào vẫn phải được bảo vệ.

Bài học này tập trung vào cách xử lý phát sinh khi công việc đã bắt đầu. Các quyết định cần nối được ba phần: vấn đề của người dùng, khả năng thực hiện của nhóm và tác động đến mục tiêu sản phẩm hoặc kế hoạch ra mắt. Giới hạn công việc đang làm giúp nhóm biến ưu tiên thành kết quả hoàn tất, thay vì chỉ thay đổi thứ tự trong danh sách.

## 1. Ba khái niệm cần tách biệt

### Phát sinh không đồng nghĩa với khẩn cấp

**Phát sinh** là thông tin hoặc công việc chưa nằm trong kế hoạch hiện hành. Một phát sinh có thể quan trọng nhưng không cần xử lý ngay. Ví dụ, phản hồi rằng khách hàng khó tìm chức năng xuất báo cáo là một tín hiệu khám phá sản phẩm; nó chưa tự động trở thành yêu cầu phải sửa trong ngày.

**Thay đổi ưu tiên** là quyết định phân bổ lại sự chú ý, năng lực hoặc thứ tự thực hiện. Quyết định này có thể dẫn đến bắt đầu việc mới, thu hẹp việc đang làm, hoãn một cam kết hoặc dừng một sáng kiến.

**Công việc đang làm**, thường gọi là WIP (*work in progress*), là các hạng mục đã đi vào phạm vi thực hiện nhưng chưa đạt điều kiện hoàn tất đã thống nhất. Một hạng mục chờ kiểm thử hoặc bị chặn vẫn có thể là WIP, dù không có ai đang viết mã cho nó.

| Tình huống | Điều cần xác minh | Phản ứng phù hợp ban đầu |
|---|---|---|
| Có phản hồi mới từ một người dùng | Vấn đề gì, xuất hiện ở đâu, có lặp lại không? | Ghi nhận và kiểm tra bằng chứng |
| Chỉ số chuyển đổi giảm | Dữ liệu có đúng, phân khúc nào bị ảnh hưởng, mức giảm có đáng chú ý không? | Kiểm tra dữ liệu và đánh giá tác động |
| Sự cố được xác nhận làm gián đoạn chức năng cốt lõi | Phạm vi, mức nghiêm trọng, biện pháp giảm thiểu và người điều phối | Kích hoạt cách xử lý sự cố đã thống nhất |
| Một bên liên quan muốn đổi ngày ra mắt | Vì sao ngày này quan trọng, hệ quả nếu trễ, phải bỏ gì để đáp ứng? | Đưa vào quyết định đánh đổi |
| Nhóm phát hiện cách làm đơn giản hơn | Có giữ được mục tiêu, chất lượng và điều kiện chấp nhận không? | Xem xét đổi giải pháp, không nhất thiết đổi mục tiêu |

Đừng đánh đồng người yêu cầu có chức vụ cao với tác động cao. Ngược lại, đừng trì hoãn một tín hiệu có nguy cơ lớn chỉ vì người báo cáo chưa có đầy đủ số liệu. Khi mức độ thiệt hại tiềm tàng cao, nhóm có thể cần bước giảm thiểu tạm thời trong lúc xác minh.

### Ưu tiên chỉ có ý nghĩa khi ảnh hưởng đến lựa chọn thực tế

Nếu tất cả yêu cầu đều được gọi là ưu tiên số một nhưng không hạng mục nào được dừng hoặc hoãn, nhóm chưa thực sự ưu tiên. Nhóm chỉ mở thêm việc.

Một quyết định đủ rõ thường có dạng:

> Bắt đầu xử lý lỗi xác nhận đơn vì lỗi này chặn hành trình mua hàng. Dừng phần gợi ý bổ sung, giữ lại việc kiểm thử đang gần hoàn tất. Mốc bàn giao gợi ý được thay bằng thời điểm dự báo mới sau khi xác định phạm vi sửa lỗi.

Thông tin quan trọng nằm ở phần đánh đổi, không chỉ ở câu “làm lỗi trước”.

## 2. Thống nhất nguyên tắc trước khi có tình huống nóng

Khi đang chịu áp lực, nhóm khó tranh luận bình tĩnh về việc ai có quyền quyết định. Vì vậy, PM nên cùng kỹ thuật, thiết kế và các bên liên quan thống nhất một chính sách ngắn trước.

Chính sách nên trả lời:

1. Mục tiêu hiện tại là gì, có kết quả hoặc điều kiện ra mắt nào không được đánh mất?
2. Những tình huống nào cho phép ngắt công việc đang làm?
3. Ai quyết định đánh đổi về sản phẩm, ai quyết định biện pháp kỹ thuật và ai điều phối sự cố?
4. Giới hạn WIP được tính từ đâu đến đâu, bao gồm những trạng thái nào?
5. Nếu cần thêm việc, ai quyết định việc nào rời khỏi phạm vi đang thực hiện?
6. Ai cần được thông báo khi phạm vi, ngày dự báo hoặc mức rủi ro thay đổi?

Một cách phân vai tham khảo:

| Loại quyết định | Vai trò chịu trách nhiệm chính | Những người cần tham gia |
|---|---|---|
| Thứ tự giá trị sản phẩm và phạm vi tính năng | PM hoặc người được giao quyền ưu tiên | Kỹ thuật, thiết kế, đại diện bên liên quan |
| Độ khả thi, phụ thuộc và cách triển khai | Người phụ trách kỹ thuật cùng nhóm thực hiện | PM, kiểm thử và vai trò chuyên môn liên quan |
| Điều phối sự cố đang diễn ra | Người điều phối sự cố theo quy trình của tổ chức | Kỹ thuật, hỗ trợ, PM và các đầu mối cần thiết |
| Đổi cam kết vượt quyền của nhóm | Người có thẩm quyền với cam kết đó | PM trình bày các phương án và hệ quả |

Đây là cách thiết kế quyền quyết định, không phải khuôn chức danh bắt buộc. Một nhóm nhỏ có thể để một người đảm nhận nhiều vai trò. Điều cần tránh là không ai có quyền chốt hoặc PM tự cam kết thay cho toàn bộ nhóm kỹ thuật.

Với công việc phát triển theo một nhịp cố định, đừng coi kế hoạch đã chốt là bất biến. Khi thông tin thay đổi, hãy thương lượng lại phạm vi và dự báo theo cơ chế của nhóm; tránh đưa thêm việc âm thầm khiến mục tiêu ban đầu không còn khả thi.

## 3. Tiếp nhận phát sinh qua một điểm chung

Một kênh tiếp nhận chung có thể là bảng công việc, hệ thống hỗ trợ hoặc biểu mẫu rất ngắn. Mục đích không phải tăng thủ tục mà là giữ cho thông tin không thất lạc trong tin nhắn riêng.

Với tình huống cần hành động ngay, nhóm có thể xử lý qua kênh sự cố trước và bổ sung bản ghi ngay sau đó. Không bắt người báo cáo hoàn thành biểu mẫu dài rồi mới giảm thiểu thiệt hại.

Mỗi phát sinh nên có tối thiểu:

- **Vấn đề:** người dùng hoặc hoạt động nào đang bị ảnh hưởng?
- **Bằng chứng:** quan sát, dữ liệu, mẫu lỗi, phản hồi trực tiếp; phần nào mới là suy đoán?
- **Phạm vi:** ai bị ảnh hưởng, trong khoảng nào, mẫu quan sát có đại diện không?
- **Mức khẩn cấp:** điều gì xấu đi nếu đợi đến lần xem xét tiếp theo?
- **Hạn chót:** do ràng buộc bên ngoài hay chỉ là mong muốn?
- **Phương án tạm thời:** có thể giảm tác động mà chưa cần làm toàn bộ giải pháp không?
- **Đầu mối:** ai cung cấp thông tin, ai nhận trách nhiệm phân loại?

### Hỏi về vấn đề trước khi nhận giải pháp

Yêu cầu “thêm một nút xuất dữ liệu trước thứ Sáu” có thể che một vấn đề khác: nhân viên vận hành đang phải tổng hợp thủ công để gửi báo cáo định kỳ. Nếu sản phẩm đã có một báo cáo phù hợp nhưng khó tìm, giải pháp tạm thời có thể khác với việc xây một tính năng mới.

PM cần làm rõ:

> “Nếu chưa có nút này vào thứ Sáu, hoạt động nào bị gián đoạn? Có bao nhiêu người bị ảnh hưởng? Cách làm hiện tại còn dùng được trong bao lâu?”

Không dùng câu hỏi để trì hoãn vô hạn. Sau khi có đủ thông tin cho một quyết định tương xứng với rủi ro, hãy chốt bước tiếp theo.

## 4. Phân loại theo tác động và chi phí chờ đợi

Một cách phân loại đơn giản có thể gồm bốn nhóm:

| Nhóm | Dấu hiệu | Cách xử lý |
|---|---|---|
| Khẩn cấp cần can thiệp | Có thiệt hại đang xảy ra hoặc rủi ro nghiêm trọng cần giảm thiểu ngay | Phân công đầu mối, xử lý hoặc giảm thiểu ngay; ghi lại việc phải nhường chỗ |
| Có mốc thời gian thực | Cơ hội hoặc nghĩa vụ có thời điểm cụ thể và hệ quả rõ nếu bỏ lỡ | Lập lịch ngược từ mốc, kiểm tra khả năng đáp ứng và đánh đổi |
| Quan trọng nhưng có thể chờ | Có giá trị đáng kể, chưa có lý do phải ngắt ngay | Đưa vào lần ưu tiên gần nhất với bằng chứng kèm theo |
| Chưa đủ cơ sở | Chưa rõ vấn đề, phạm vi hoặc tác động | Giao một bước xác minh nhỏ, chưa cam kết xây toàn bộ |

Tên nhóm và ngưỡng cụ thể cần do tổ chức thống nhất. Không có một tỷ lệ lỗi hay số khách hàng bị ảnh hưởng phù hợp cho mọi sản phẩm. Một lỗi ít gặp nhưng làm sai dữ liệu quan trọng có thể đáng ưu tiên hơn một lỗi hiển thị xảy ra thường xuyên.

### Những câu hỏi quan trọng hơn một điểm số

- **Tác động:** người dùng mất khả năng làm gì? Chỉ bất tiện hay không thể hoàn thành công việc cốt lõi?
- **Thời gian:** nếu chờ một ngày hoặc một tuần, thiệt hại tăng thế nào? Có cửa sổ cơ hội thực sự đóng lại không?
- **Độ tin cậy:** đã xác nhận hay chỉ có một tín hiệu? Có thể kiểm tra nhanh bằng cách nào?
- **Mục tiêu:** yêu cầu có hỗ trợ mục tiêu hiện tại hoặc bảo vệ một điều kiện quan trọng không?
- **Nỗ lực còn lại:** cần những vai trò nào và khâu nào đang là nút thắt?
- **Khả năng đảo ngược:** nếu chọn sai, có thể quay lại với chi phí nào?

Có thể dùng mô hình chấm điểm để hỗ trợ so sánh những việc tương đồng, nhưng đừng trộn một sự cố nghiêm trọng vào cùng phép xếp hạng với các ý tưởng cải tiến nhỏ rồi coi kết quả là quyết định tự động.

“Chi phí chờ đợi” ở đây là giá trị hoặc cơ hội mất đi khi trì hoãn. Nó có thể được diễn đạt bằng doanh thu, thời gian vận hành, số người bị chặn hoặc rủi ro với chất lượng dữ liệu. Khi chưa có số đáng tin, mô tả rõ chiều hướng và giả định tốt hơn là tạo ra một con số chính xác giả.

## 5. Chọn phương án, không chỉ đổi thứ tự

Trước một phát sinh quan trọng, thường có nhiều lựa chọn hơn “nhận” hoặc “từ chối”.

| Phương án | Khi nên cân nhắc | Điều phải làm rõ |
|---|---|---|
| Tiếp tục việc hiện tại, xếp việc mới sau | Giá trị của việc hoàn tất trước cao hơn thiệt hại do chờ | Thời điểm xem xét hoặc bắt đầu dự kiến |
| Ngắt để xử lý việc mới | Thiệt hại do chờ đáng kể, cần can thiệp ngay | Việc bị ngắt, trạng thái bàn giao, điều kiện quay lại |
| Thu hẹp phạm vi | Có phần nhỏ đủ tạo kết quả hoặc giảm rủi ro | Phần nào được giữ, phần nào không còn trong cam kết |
| Giảm thiểu tạm thời | Có cách bảo vệ người dùng trước khi có giải pháp bền vững | Giới hạn của biện pháp, người theo dõi và việc còn nợ |
| Dừng hẳn một hạng mục | Giả thuyết không còn đúng hoặc giá trị còn lại không đủ | Cách đóng việc và xử lý những phụ thuộc đang chờ |
| Dành một bước xác minh ngắn | Mức bất định lớn, có thể học nhanh trước quyết định lớn | Câu hỏi cần trả lời, thời lượng tối đa và người chốt |

### So sánh phần còn lại, đừng bị chi phối bởi công sức đã bỏ ra

“Đã làm hai tuần rồi” không đủ để tiếp tục một việc không còn giá trị. Tuy nhiên, chi phí thực của việc dừng vẫn phải được tính: bàn giao, lưu lại quyết định, khôi phục ngữ cảnh và tích hợp lại sau này.

Ngược lại, “chỉ còn một chút” cũng cần được kiểm tra. “Xong phần lập trình” có thể còn kiểm thử, sửa lỗi, chuẩn bị vận hành và xác nhận tính năng sử dụng được. Chỉ so sánh công việc theo điều kiện hoàn tất thực tế.

Một ghi chú quyết định nên trả lời được:

```text
Mục tiêu đang bảo vệ:
Thông tin mới và độ tin cậy:
Phương án đã cân nhắc:
Quyết định và lý do:
Việc được bắt đầu / thu hẹp / hoãn / dừng:
Ảnh hưởng đến phạm vi và ngày dự báo:
Người chịu trách nhiệm quyết định:
Bước tiếp theo và thời điểm xem xét lại:
```

Ghi “xem lại khi có thời gian” không đủ. Hãy gắn với một mốc kiểm tra hoặc một điều kiện quan sát được, chẳng hạn sau khi xác nhận lỗi không còn tái xuất hiện trong khoảng theo dõi do nhóm quy định.

## 6. Thiết kế giới hạn WIP theo luồng hoàn tất

### Xác định ranh giới trước khi đặt con số

Ví dụ, một nhóm quy định WIP bắt đầu khi kéo hạng mục từ “Sẵn sàng” sang “Đang thực hiện” và kết thúc khi đáp ứng điều kiện hoàn tất. Nếu điều kiện hoàn tất bao gồm kiểm thử và xác nhận sẵn sàng phát hành, thì việc chờ kiểm thử vẫn nằm trong WIP.

Một bảng đơn giản:

```text
Đề xuất → Sẵn sàng → Đang thực hiện → Rà soát / kiểm thử → Hoàn tất
                       └────── phạm vi WIP của nhóm ──────┘
```

Ranh giới có thể khác ở nhóm khác. Nếu bảng kết thúc ở “Sẵn sàng phát hành”, nhóm phải theo dõi thêm hàng đợi phát hành để không che giấu việc chưa đến tay người dùng. Các số liệu chỉ so sánh được khi dùng cùng một định nghĩa.

### Giới hạn cho cả hệ thống và cho khâu nghẽn

Ví dụ minh họa, một nhóm đặt:

- Tối đa ba hạng mục từ lúc bắt đầu đến khi hoàn tất.
- Trong đó tối đa hai hạng mục ở bước rà soát và kiểm thử.
- Tối đa một hạng mục xử lý khẩn cấp tại một thời điểm; hạng mục này **nằm trong** giới hạn tổng ba.

Đây là chính sách thử nghiệm, không phải định mức cho mọi nhóm. Con số cần dựa trên quy mô hạng mục, kỹ năng, mức phối hợp, năng lực kiểm thử và dữ liệu luồng công việc.

Một cột “khẩn cấp” không tạo thêm năng lực. Nếu nhóm cho phép tạm vượt giới hạn, cần ghi rõ ai chấp thuận, lý do, thời điểm kết thúc ngoại lệ và cách đưa WIP về mức đã thống nhất.

### Khi đã chạm giới hạn

Đừng mặc định kéo thêm việc chỉ để mọi người luôn có việc riêng. Hãy xem nhóm có thể:

1. Hỗ trợ hoàn tất kiểm thử hoặc rà soát đang tồn.
2. Gỡ một phụ thuộc đang chặn công việc.
3. Chia nhỏ phần chưa bắt đầu thành lát cắt có thể bàn giao độc lập.
4. Đưa ra quyết định dừng hoặc hoãn có chủ đích trước khi nhận việc mới.
5. Làm hoạt động hỗ trợ ngắn, không tạo thêm một cam kết lớn mới, nếu kỹ năng không thể hỗ trợ trực tiếp nút thắt.

Mục tiêu là luồng hoàn tất ổn định, không phải tỷ lệ bận rộn tối đa của từng người.

### Công việc bị chặn không tự biến mất khỏi WIP

Chuyển một thẻ sang cột “Blocked” không làm giảm lượng việc dang dở. Thẻ vẫn cần người theo dõi phụ thuộc, giữ ngữ cảnh và quay lại hoàn tất.

Nếu quyết định hoãn thực sự, cần ghi trạng thái dừng, người thông báo, phần việc đã làm, chi phí quay lại và điều kiện tái kích hoạt. Nhóm có thể theo dõi riêng **việc đang được chủ động xử lý** và **việc tạm dừng**, nhưng cả hai vẫn thuộc WIP đầu-cuối nếu đã bắt đầu và chưa kết thúc. Ví dụ, hai việc đang xử lý và một việc tạm dừng là WIP tổng ba, không phải hai. Không đổi ranh giới đo giữa chừng để làm đẹp số liệu. Cách đếm này bám theo định nghĩa bắt đầu–kết thúc trong [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/2025.5/).

Vì vậy, tạm dừng một việc chỉ giải phóng sự chú ý, không tự tạo chỗ trong giới hạn WIP tổng. Khi việc mới bắt buộc phải bắt đầu ngay mà chưa việc nào kết thúc, cần dùng ngoại lệ đã thống nhất: ghi WIP thực tế vượt bao nhiêu, ai phê duyệt, giới hạn thời gian và cách quay về mức cũ. Nếu một việc bị hủy thật, ghi lý do và điểm kết thúc theo chính sách; không tính hủy là một kết quả giá trị đã giao, cũng không gắn nhãn hủy cho việc vẫn định làm tiếp.

## 7. Dự phòng năng lực nhưng không tạo một hàng đợi vô hạn

Nếu công việc ngoài kế hoạch xuất hiện thường xuyên, kế hoạch ban đầu cần phản ánh thực tế đó. Nhóm có thể dành một phần năng lực cho hỗ trợ, vận hành hoặc xử lý lỗi dựa trên dữ liệu các chu kỳ trước.

Ví dụ giả định: năng lực danh nghĩa của một chu kỳ là 40 ngày-người. Dữ liệu nội bộ cho thấy công việc hỗ trợ thường dùng khoảng tám ngày-người. Lập kế hoạch 40 ngày-người tính năng rồi nhận thêm hỗ trợ sẽ gây quá tải; nhóm có thể bắt đầu với khoảng 32 ngày-người công việc đã dự kiến và tám ngày-người dự phòng.

Cần nhớ:

- Tỷ lệ 20% trong ví dụ không phải chuẩn bắt buộc.
- Ngày-người là đơn vị nỗ lực, không phải thời gian lịch. Hai người không phải lúc nào cũng làm xong một việc nhanh gấp đôi.
- Năng lực thiết kế, kỹ thuật và kiểm thử không hoàn toàn thay thế cho nhau. Tổng còn dư không có nghĩa đúng kỹ năng đang rảnh.
- Dự phòng năng lực không thay thế giới hạn WIP. Nhóm vẫn phải quyết định nhận việc theo khả năng hoàn tất.
- Khi công việc phát sinh vượt phần dự phòng, cần thương lượng lại phạm vi hoặc mốc dự báo, không mặc định làm thêm giờ.

Nếu nhu cầu hỗ trợ thường xuyên vượt dự phòng, hãy tìm nguyên nhân hệ thống: chất lượng sản phẩm, cách tiếp nhận yêu cầu, nợ kỹ thuật, chất lượng bàn giao hay một loại nhu cầu lặp lại chưa được giải quyết tận gốc.

## 8. Sản phẩm mẫu: quyết định xử lý lỗi xác nhận đơn trước đợt ra mắt

Toàn bộ dữ kiện trong ví dụ là giả định phục vụ học tập.

Một nhóm đang cải thiện hành trình đặt hàng. Mục tiêu là giúp người dùng xác nhận đơn thành công hơn; ngày ra mắt dự kiến còn ba ngày. Nhóm đặt giới hạn WIP tổng là ba, có tối đa một việc khẩn cấp và việc khẩn cấp vẫn tính trong tổng này. Chính sách cho phép PM và đầu mối kỹ thuật cùng phê duyệt một ngoại lệ WIP khi lỗi cốt lõi đã xác minh cần can thiệp ngay; ngoại lệ phải được kiểm tra ở buổi rà soát kế tiếp, không tự gia hạn.

Bảng công việc hiện tại:

| Hạng mục | Trạng thái | Ý nghĩa |
|---|---|---|
| A. Làm rõ lỗi nhập địa chỉ | Đang thực hiện | Hỗ trợ trực tiếp mục tiêu đặt hàng |
| B. Bổ sung theo dõi lỗi xác nhận | Đang kiểm thử | Giúp phát hiện và theo dõi vấn đề khi ra mắt |
| C. Gợi ý mua thêm | Bị chặn vì chờ duyệt nội dung | Cam kết từ trước, không bắt buộc cho mục tiêu đợt ra mắt này |

WIP là ba, không phải hai. C vẫn là việc đã bắt đầu nhưng chưa hoàn tất.

Nhóm nhận một tín hiệu mới: trong 5.000 lượt thử xác nhận đơn được ghi nhận ở khoảng quan sát vừa qua, 300 lượt thất bại bởi cùng một lỗi đã được xác minh. Tỷ lệ quan sát là:

```text
300 / 5.000 = 0,06 = 6% số lượt thử xác nhận trong mẫu quan sát
```

Đây không phải kết luận rằng 6% toàn bộ người dùng bị ảnh hưởng. Một người có thể thử nhiều lần; nhóm cần phân tích thêm nếu muốn biết số người dùng riêng biệt bị ảnh hưởng. Cũng chưa có cơ sở khẳng định mọi thất bại trong toàn bộ hành trình đặt hàng đều do lỗi này.

### Bước 1: xác minh đủ để quyết định

Người phụ trách kỹ thuật xác nhận lỗi có thể tái hiện, ảnh hưởng chức năng cốt lõi và chưa có cách tự khắc phục phù hợp cho người dùng. Nhóm thống nhất đây là việc D cần can thiệp khẩn cấp theo chính sách của họ. Kiểm thử cung cấp thời điểm có thể xác nhận bản sửa.

### Bước 2: đưa ra đánh đổi

PM và nhóm cân nhắc:

- Giữ nguyên A, B, C rồi chờ: tránh gián đoạn nhưng để lỗi cốt lõi tiếp tục ảnh hưởng người dùng.
- Làm thêm D trong khi giữ nguyên mọi việc: tăng WIP lên bốn và làm hàng đợi kiểm thử căng hơn.
- Tạm dừng C có chủ đích, xin ngoại lệ WIP để nhận D: giải phóng sự chú ý cho hành trình chính, nhưng WIP tổng vẫn tăng lên bốn và cần được kiểm soát.

Nhóm chọn phương án thứ ba. Người phụ trách C ghi lại phần đã làm, phụ thuộc nội dung và lưu ý khi khởi động lại. PM thông báo việc gợi ý mua thêm không còn nằm trong phạm vi cam kết của đợt này. PM và đầu mối kỹ thuật phê duyệt ngoại lệ tổng bốn, tối đa một việc khẩn cấp; nhóm không kéo thêm việc khác.

Bảng đang chủ động xử lý gồm A, B, D; C nằm trong danh sách tạm dừng. **WIP đầu-cuối là bốn**, trong đó ba việc đang được xử lý và một việc tạm dừng. Khi một hạng mục hoàn tất thật, tổng về ba và ngoại lệ kết thúc. Nếu đến buổi rà soát kế tiếp vẫn chưa về ba, hai đầu mối phải quyết định lại cách giảm tải hoặc phê duyệt ngoại lệ mới có lý do; không âm thầm giữ mức bốn.

### Bước 3: bảo vệ khâu hoàn tất

Nhóm dành chỗ kiểm thử cho bản sửa D, đồng thời đánh giá có thể hoàn tất B trước hoặc hỗ trợ xác minh D mà không tạo tắc nghẽn mới hay không. Không mặc định bỏ mọi việc đang kiểm thử để tất cả cùng lập trình một bản sửa.

D không được đánh dấu hoàn tất chỉ vì đã sửa mã. Nhóm phải đáp ứng tiêu chí kiểm thử, triển khai phù hợp và theo dõi kết quả theo cách đã thống nhất. Quyết định có giữ ngày ra mắt còn phụ thuộc vào bằng chứng đó, không chỉ vào việc “đã ưu tiên lỗi”.

### Bước 4: cập nhật lời hứa và theo dõi kết quả

Một thông báo nội bộ phù hợp có thể là:

> “Nhóm đang ưu tiên sửa lỗi xác nhận đơn đã được xác minh trong mẫu theo dõi. Phần gợi ý mua thêm được hoãn khỏi đợt này để giữ trọng tâm cho hành trình đặt hàng. A và B vẫn tiếp tục. Sau khi có kết quả kiểm thử và theo dõi bản sửa, PM cùng kỹ thuật sẽ cập nhật dự báo ra mắt trong buổi kiểm tra kế tiếp. Hiện chưa xác nhận giữ nguyên ngày ra mắt.”

Thông báo nêu điều đã quyết định và điều chưa được xác nhận. Nó không biến một ước lượng triển khai thành cam kết chắc chắn.

Sau xử lý, nhóm kiểm tra cả tỷ lệ lỗi của D và tỷ lệ hoàn tất hành trình. Lỗi D giảm không tự động chứng minh toàn bộ mục tiêu chuyển đổi đã đạt; vẫn có thể còn điểm nghẽn khác.

### Đầu ra hoàn chỉnh: bản ghi quyết định và điều kiện nghiệm thu

Bản dưới đây là sản phẩm có thể dùng trong buổi phối hợp. Các mốc kiểm tra và điều kiện quan sát là lựa chọn minh họa của nhóm, không phải tiêu chuẩn áp dụng cho mọi sản phẩm.

| Trường | Nội dung đã chốt trong tình huống |
|---|---|
| Mục tiêu được bảo vệ | Người dùng xác nhận đơn được; chưa tuyên bố đạt mục tiêu chuyển đổi |
| Bằng chứng | D tái hiện được; 300/5.000 lượt thử trong mẫu thất bại do D; chưa biết số người riêng biệt |
| Quyết định | Nhận D khẩn cấp; giữ A, B; tạm dừng C và bỏ C khỏi phạm vi ra mắt hiện tại |
| Năng lực và WIP | Tổng bốn so với giới hạn ba; chủ động xử lý A, B, D; tạm dừng C; tối đa một việc khẩn cấp; không nhận việc mới khác |
| Thẩm quyền | PM chốt đánh đổi phạm vi; đầu mối kỹ thuật chốt khả năng thực hiện; hai người cùng duyệt ngoại lệ theo chính sách |
| Trách nhiệm | Kỹ thuật phụ trách D; kiểm thử xác minh bản sửa và kiểm thử hồi quy hành trình; PM cập nhật kế hoạch và các bên đang chờ; người phụ trách C giữ hồ sơ tạm dừng |
| Điều kiện đóng D | Ca tái hiện đã đạt trên bản sửa, hồi quy hành trình đạt, triển khai được xác nhận; theo dõi tối thiểu một ngày và 5.000 lượt thử cùng định nghĩa, không ghi nhận lại lỗi D; thiếu dữ liệu thì chưa đóng |
| Theo dõi sản phẩm | So tỷ lệ lỗi D theo cùng định nghĩa lượt thử trước/sau; xem riêng tỷ lệ hoàn tất toàn hành trình, không suy ra quan hệ nhân quả chỉ từ hai tỷ lệ |
| Phạm vi và dự báo | C hoãn; chưa xác nhận giữ ngày ra mắt; PM cập nhật dự báo sau kết quả kiểm thử và tại buổi rà soát kế tiếp |
| Thoát ngoại lệ và quay lại C | Kết thúc ngoại lệ ngay khi tổng về ba; rà soát chậm nhất buổi kế tiếp; chỉ xem xét C sau khi D đạt điều kiện đóng và nội dung được duyệt, vẫn phải ưu tiên lại trước khi tiếp tục |

Không quan sát lại D trong mẫu đạt ngưỡng là điều kiện đóng của ví dụ này, không chứng minh lỗi không bao giờ tái xuất hiện. Nếu lỗi quay lại, nhóm mở lại xử lý theo chính sách sự cố và cập nhật dự báo.

Ba tiêu chí Given–When–Then giúp kiểm chứng bản ghi được thực thi:

1. **Given** A, B, C chưa kết thúc và D được duyệt nhận ngay, **When** nhóm cập nhật bảng, **Then** tổng hiển thị bốn, C có lý do/người theo dõi/điều kiện quay lại và ngoại lệ có hai đầu mối phê duyệt. Nếu bảng hiển thị ba thì bản ghi chưa đạt.
2. **Given** D đã sửa mã nhưng chưa đủ kiểm thử hoặc chưa đủ dữ liệu theo dõi, **When** có yêu cầu chốt ngày ra mắt, **Then** PM ghi trạng thái còn chờ bằng chứng và hẹn lần cập nhật kế tiếp, không đánh dấu D hoàn tất để giữ ngày cũ.
3. **Given** D đạt điều kiện đóng và WIP tổng về ba, **When** kết thúc ngoại lệ, **Then** nhóm ghi kết quả xác minh, giữ lịch sử tuổi việc C từ lần bắt đầu cũ và chỉ tái kích hoạt C sau quyết định ưu tiên mới.

### Vì sao thiết kế quyết định như vậy?

- **Giữ mẫu số của bằng chứng:** 6% là tỷ lệ trên lượt thử quan sát, tránh phóng đại phạm vi ảnh hưởng thành tỷ lệ toàn bộ người dùng.
- **Tách sự chú ý khỏi WIP tổng:** hoãn C giúp tập trung nhưng không xóa nợ công việc; tổng bốn buộc nhóm thấy và xử lý ngoại lệ thật.
- **Bảo vệ khâu hoàn tất:** giữ B và dành năng lực xác minh D vì mã đã sửa chưa phải kết quả đã giao an toàn.
- **Tách quyết định khỏi dự báo:** có thể chốt ưu tiên D ngay trong khi ngày ra mắt vẫn chưa chắc; mốc cập nhật tạo trách nhiệm mà không bịa một hạn hoàn tất.

### Nhánh ngoại lệ: có lỗi khẩn cấp thứ hai khi D chưa xong

Giả sử E mới được báo cáo là lỗi làm sai dữ liệu đơn, trong lúc cả A, B, C, D vẫn chưa kết thúc. Người điều phối phải xác minh mức độ và kích hoạt xử lý sự cố theo quyền hạn; không tự đưa E vào bằng nhãn “khẩn cấp” thứ hai. Nếu E cần can thiệp trước D, ghi quyết định đổi việc khẩn cấp, phân công giảm thiểu và cập nhật ảnh hưởng của D. Nếu cả hai thật sự cần xử lý song song, phải có phê duyệt ngoại lệ mới cho cả năng lực lẫn số việc khẩn cấp. Dù chuyển thứ tự hay làm song song, WIP tổng khi nhận E là năm, không được giấu bằng cách tạm dừng D. Chưa có phê duyệt không có nghĩa bỏ mặc thiệt hại: nhóm thực hiện biện pháp an toàn đã được quy trình sự cố cho phép, đồng thời đưa quyết định vượt quyền tới người điều phối.

## 9. Giữ minh bạch khi ưu tiên thay đổi

### Cập nhật cùng một nguồn kế hoạch

Thay đổi cần phản ánh trong bảng công việc và kế hoạch ra mắt mà các bên đang sử dụng. Nếu tin nhắn nói “đã hoãn” nhưng lộ trình vẫn giữ ngày cũ, nhóm sẽ tiếp tục bị hỏi về một cam kết không còn thực tế.

Mỗi thay đổi nên nêu:

- Điều gì mới được biết và nguồn bằng chứng.
- Quyết định vừa có hiệu lực.
- Phạm vi hoặc cam kết nào bị ảnh hưởng.
- Ai chịu trách nhiệm thực hiện và liên hệ.
- Khi nào có cập nhật tiếp theo, hoặc cần điều kiện nào để chốt dự báo mới.

Không hứa một ngày mới chỉ để thay thế ngày cũ khi chưa có dữ liệu. Có thể đưa ra khoảng dự báo có điều kiện hoặc cam kết thời điểm cung cấp dự báo, đồng thời nêu điều còn thiếu.

### Khi không đồng thuận

PM không cần đạt đồng thuận tuyệt đối với mọi yêu cầu. Nhóm cần có cách ra quyết định rõ ràng:

1. Viết ra các phương án và tác động thay vì tranh luận bằng mức độ quyết liệt.
2. Làm rõ phần bất đồng là dữ kiện, mục tiêu hay quyền quyết định.
3. Xác minh nhanh dữ kiện có thể làm đảo chiều lựa chọn.
4. Đưa quyết định vượt thẩm quyền đến đúng người, kèm khuyến nghị.
5. Ghi quyết định cuối cùng và thực thi; chỉ mở lại khi có thông tin đủ quan trọng.

Nếu một bên yêu cầu giữ mọi phạm vi, mọi ngày và mức chất lượng dù có thêm công việc, hãy làm rõ ràng buộc đang xung đột. Không dùng tăng ca mặc định để che giấu sự xung đột đó.

## 10. Đo xem nhóm có đang hoàn tất tốt hơn không

Đừng chỉ đo số lần đổi ưu tiên. Có nhóm đổi ít vì bỏ qua tín hiệu quan trọng, cũng có nhóm đổi nhiều vì thiếu tập trung. Cần kết hợp kết quả sản phẩm với dữ liệu luồng công việc.

| Chỉ số hoặc tín hiệu | Câu hỏi cần trả lời | Lưu ý diễn giải |
|---|---|---|
| WIP theo thời gian | Có thường xuyên vượt giới hạn không? | Đếm cả việc chờ và bị chặn theo cùng ranh giới |
| Tuổi của việc đang mở | Việc nào đã ở trong hệ thống quá lâu? | Xem từng việc và nguyên nhân, không chỉ trung bình |
| Thời gian từ bắt đầu đến hoàn tất | Nhóm mất bao lâu để chuyển việc đang làm thành kết quả? | Giữ nguyên định nghĩa đầu và cuối khi so sánh |
| Số hạng mục hoàn tất trong một khoảng | Tốc độ hoàn tất có ổn định không? | Kích thước, loại việc khác nhau có thể làm số đếm méo lệch |
| Tỷ lệ nỗ lực ngoài kế hoạch | Dự phòng có phản ánh thực tế không? | Phân biệt sự cố, hỗ trợ lặp lại và yêu cầu đổi ý |
| Số lần ngắt rồi quay lại | Chi phí gián đoạn đang tập trung ở đâu? | Dùng để sửa chính sách, không để phạt người nhận việc |
| Chất lượng và kết quả người dùng | Việc ưu tiên mới có giải quyết vấn đề không? | Theo dõi cả lỗi, phản hồi và chỉ số mục tiêu |

### Một quan hệ giúp hình dung tác động của WIP

Trong một hệ thống ổn định, khi các đại lượng được tính trên cùng ranh giới và cùng tập hạng mục, có thể dùng quan hệ trung bình:

```text
WIP trung bình = Tốc độ hoàn tất trung bình × Thời gian trong hệ thống trung bình
```

Ví dụ giả định, một luồng ổn định hoàn tất trung bình hai hạng mục mỗi tuần và có WIP trung bình bốn hạng mục. Thời gian trong hệ thống tương ứng là hai tuần. Nếu tốc độ hoàn tất vẫn giữ ở hai hạng mục mỗi tuần mà WIP trung bình tăng lên sáu, thời gian tương ứng là ba tuần.

Đây là quan hệ trung bình của luồng, không phải cam kết thời hạn cho từng hạng mục. Không dùng một ảnh chụp bảng công việc hiện tại để khẳng định thời gian hoàn tất, không áp dụng máy móc khi hàng đợi đang tăng nhanh và không suy ra rằng giảm WIP bao nhiêu sẽ tự động rút thời gian bấy nhiêu. Hạng mục quá lớn, nút thắt kiểm thử và phụ thuộc bên ngoài vẫn cần được xử lý riêng.

Một cuộc rà soát ngắn có thể tập trung vào ba câu hỏi: việc nào già nhất, vì sao chưa hoàn tất và thay đổi nào giúp nó đi tiếp? Câu hỏi này thường hữu ích hơn việc hỏi từng người hôm nay sẽ bắt đầu thêm gì.

## Lỗi thường gặp và cách sửa

### Mọi yêu cầu đều được gắn nhãn khẩn cấp

**Biểu hiện sai:** nhận thêm việc ngay chỉ vì người gửi ghi “gấp”, dù chưa biết hệ quả nếu chờ.

**Hệ quả:** nhóm không còn thứ tự thật sự, các việc khẩn cấp tranh chỗ với nhau.

**Cách sửa:** yêu cầu nêu thiệt hại do chờ, giới hạn số việc khẩn cấp và kiểm tra lại lý do sau xử lý. Nếu phát sinh nhiều sự cố cùng lúc, người điều phối phải phân loại và phân bổ năng lực; nhãn khẩn cấp không xóa giới hạn thực tế.

### Dừng việc cũ trên bảng nhưng vẫn mong nó hoàn tất như cũ

**Biểu hiện sai:** chuyển một thẻ sang tạm dừng nhưng vẫn giữ nguyên ngày và phạm vi đã hứa với bên nhận.

**Hệ quả:** cam kết ẩn tồn tại, người thực hiện phải chia thời gian hoặc làm thêm để bù.

**Cách sửa:** cập nhật rõ phạm vi, dự báo và người nhận thông báo. Một việc bị hoãn phải thực sự được phép chưa hoàn tất.

### Tăng giới hạn WIP mỗi khi gặp giới hạn

**Biểu hiện sai:** đổi giới hạn từ ba thành bốn ngay khi có thẻ thứ tư, không có lý do hay mốc đánh giá.

**Hệ quả:** chính sách không còn buộc nhóm đưa ra lựa chọn.

**Cách sửa:** xem vì sao việc không thoát khỏi hệ thống. Chỉ thay giới hạn như một thử nghiệm có giả thuyết và thời điểm đánh giá, không để hợp thức hóa quá tải.

### Chia nhỏ thẻ nhưng không chia được kết quả

**Biểu hiện sai:** tách một tính năng thành nhiều thẻ thao tác nội bộ và báo mỗi thẻ là một phần giá trị đã giao.

**Hệ quả:** bảng trông có nhiều việc hoàn tất nhưng người dùng chưa nhận được giá trị; số liệu luồng khó diễn giải.

**Cách sửa:** ưu tiên lát cắt có thể kiểm chứng hoặc bàn giao, giữ liên kết với kết quả lớn và quan sát cả thời gian hoàn tất ở cấp kết quả đó.

### Cố giữ dự báo cũ sau khi đổi phạm vi

**Biểu hiện sai:** nói “đã ưu tiên lỗi” nhưng không kiểm tra lại ngày ra mắt có còn khả thi hay không.

**Hệ quả:** mọi người tiếp tục chuẩn bị ra mắt dựa trên thông tin không còn đúng.

**Cách sửa:** cập nhật dự báo cùng lúc với quyết định đổi ưu tiên, kể cả khi kết luận hiện tại là chưa đủ cơ sở để chốt ngày.

### Loại việc tạm dừng khỏi WIP tổng

**Biểu hiện sai:** có hai việc đang xử lý, một việc tạm dừng rồi báo WIP bằng hai để nhận thêm thẻ dưới giới hạn ba.

**Hệ quả:** tổng việc đã bắt đầu thực tế lên bốn, tuổi việc tạm dừng và chi phí quay lại bị che khuất.

**Cách sửa:** báo tổng ba trước khi nhận mới, tách số đang xử lý và tạm dừng nếu cần. Chỉ nhận khi có chỗ thật hoặc ngoại lệ được duyệt; giữ ngày bắt đầu cũ của việc tạm dừng. Không coi hủy việc là hoàn tất giá trị.

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; dữ kiện đều giả định, không cộng dồn với Sản phẩm mẫu. Hãy ghi giả định nếu cần thêm dữ kiện, thay vì tự gán một mức độ nghiêm trọng hoặc ngày hoàn tất.

### Bài 1. Phân loại trước khi đổi ưu tiên

**Đầu vào:** Nhóm công cụ bán hàng phân loại theo bốn nhóm ở mục 4. Có bốn yêu cầu: P là lỗi đã tái hiện đang làm sai tổng tiền đơn và không có cách tránh; Q là yêu cầu xuất báo cáo trước hạn nộp hồ sơ sau mười ngày, có xác nhận hạn và hệ quả nộp muộn; R là cải tiến tìm kiếm có bằng chứng tiết kiệm thao tác nhưng chờ đến lần ưu tiên tuần tới không làm tăng thiệt hại; S là đề nghị đổi trang chủ từ một lãnh đạo, chưa rõ người dùng gặp vấn đề gì. Chính sách nhóm yêu cầu can thiệp ngay lỗi làm sai dữ liệu đơn.

**Đầu ra:** Lập bốn dòng, mỗi dòng có nhóm phân loại, một lý do và một hành động kế tiếp. Với Q, nêu một điều cần kiểm tra trước khi hứa đáp ứng hạn.

### Bài 2. Phân biệt dự phòng năng lực với chỗ trống WIP

**Đầu vào:** Chu kỳ tới có 45 ngày-người năng lực danh nghĩa. Dữ liệu cùng loại chu kỳ cho thấy hỗ trợ thường tiêu tốn chín ngày-người; nhóm chọn mức này làm dự phòng thử nghiệm. Danh sách tính năng dự kiến cần 39 ngày-người. Hiện có ba việc chưa hoàn tất: lập trình, chờ kiểm thử và bị chặn, mỗi trạng thái một việc; WIP tổng tối đa ba, không có ngoại lệ được duyệt.

**Đầu ra:** Tính số ngày-người còn lại cho tính năng và lượng cần giảm khỏi kế hoạch 39. Kết luận có được nhận thêm một tính năng chỉ vì còn dự phòng hay không, giải thích bằng WIP và nêu một cách dùng thời gian để giúp luồng hoàn tất.

### Bài 3. Không che giấu việc tạm dừng khi nhận việc khẩn cấp

**Đầu vào:** Nhóm có giới hạn WIP đầu-cuối ba, tối đa một việc khẩn cấp. X đang phát triển, Y chờ kiểm thử, Z đã bắt đầu nhưng tạm dừng chờ dữ liệu. Vừa xác minh lỗi T làm chặn hành trình chính và cần can thiệp ngay. Đầu mối kỹ thuật có thể điều chuyển người từ X sang T, nhưng X chưa kết thúc. Người điều phối được quyền duyệt ngoại lệ WIP, hiện chưa duyệt; nhóm chưa có việc khẩn cấp nào.

**Đầu ra:** Ghi WIP trước/sau nếu nhận T và chuyển X sang tạm dừng. Soạn yêu cầu ngoại lệ tối đa năm dòng, có đánh đổi, người duyệt, giới hạn và mốc xem lại; nêu cách đưa tổng về ba. Không được ghi WIP thấp hơn chỉ vì chuyển trạng thái.

### Bài 4. Tổng hợp quyết định cho một bản phát hành

Các dữ kiện sau độc lập với ví dụ ở trên và đều là giả định.

Nhóm phát triển một công cụ quản lý đơn, đang chuẩn bị một bản phát hành. Quy định của nhóm:

- WIP tối đa là hai hạng mục, tính cả chờ kiểm thử và bị chặn.
- Có tối đa một việc khẩn cấp, vẫn nằm trong WIP tổng.
- PM được quyền đổi phạm vi bản phát hành sau khi trao đổi với đầu mối kỹ thuật.
- Nhóm đã thống nhất lỗi làm sai dữ liệu đơn đang phát sinh phải được can thiệp ngay.
- Ngoại lệ WIP cần người điều phối được ủy quyền phê duyệt; quyền đổi phạm vi của PM không tự bao gồm quyền tăng giới hạn.

Tình trạng hiện tại:

| Hạng mục | Dữ kiện |
|---|---|
| A. Bộ lọc đơn theo trạng thái | Đã lập trình xong, chờ kiểm thử; người kiểm thử ước lượng còn nửa ngày làm việc của họ |
| B. Tích hợp danh mục từ đối tác | Đã bắt đầu, đang bị chặn; đối tác dự kiến hai ngày nữa mới trả lời, không bắt buộc cho bản phát hành này |
| C. Lỗi tạo trùng đơn | Mới phát hiện, được xác minh trong 7 trên 1.000 thao tác thuộc mẫu kiểm tra; làm sai dữ liệu đơn và vẫn đang xảy ra |
| D. Đổi biểu tượng nút | Một khách hàng lớn yêu cầu trước ngày mai; chưa có thông tin cho thấy biểu tượng hiện tại chặn công việc nào |

Đầu mối kỹ thuật xác nhận có thể tạm dừng B sau khi ghi lại trạng thái; chưa đủ dữ liệu để dự báo ngày hoàn tất bản sửa C.

**Đầu ra cần nộp:** Một bản ghi quyết định ngắn trả lời đủ năm yêu cầu sau.

1. Xác định WIP trước khi nhận C. B có được loại khỏi WIP chỉ vì đang bị chặn không?
2. Đề xuất phương án nhận C mà không âm thầm vượt giới hạn; ghi WIP thực tế và ai phải phê duyệt nếu B chỉ tạm dừng.
3. Nêu ít nhất bốn nội dung phải cập nhật cho nhóm và các bên đang chờ bản phát hành.
4. Viết hai câu hỏi để phân loại D mà chưa mặc định nhận làm ngay.
5. Nêu điều cần kiểm tra trước khi công bố bản sửa C đã hoàn tất.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:**

| Yêu cầu | Phân loại và lý do | Hành động kế tiếp |
|---|---|---|
| P | Khẩn cấp cần can thiệp: dữ liệu đơn đang sai và không có cách tránh | Kích hoạt đầu mối xử lý, đánh giá giảm thiểu và xác định đánh đổi khi nhận việc |
| Q | Có mốc thời gian thực: hạn và hệ quả đã xác nhận | Kiểm tra nỗ lực còn lại, phụ thuộc, năng lực kiểm thử/bàn giao trước khi cam kết; lập lịch ngược từ hạn |
| R | Quan trọng nhưng có thể chờ: có giá trị, không có thiệt hại tăng do đợi lần ưu tiên gần nhất | Đưa bằng chứng vào lần ưu tiên tuần tới, chưa ngắt việc đang làm |
| S | Chưa đủ cơ sở: mới có giải pháp mong muốn, chưa có vấn đề | Giao bước xác minh người dùng, trở ngại và hệ quả nếu chờ; không suy ra khẩn cấp từ chức vụ |

Như vậy, có hạn thật không đồng nghĩa phải ngắt việc ngay, còn việc chưa có ngày cụ thể vẫn có thể khẩn cấp như P.

**Bài 2:** Năng lực tính năng dự kiến là `45 − 9 = 36` ngày-người; danh sách 39 vượt ba ngày-người nên phải giảm ít nhất ba theo đơn vị ước lượng này hoặc thương lượng lại kế hoạch. Không suy ra tiết kiệm chính xác ba ngày lịch. WIP hiện tại là ba, đã đầy; phần dự phòng không tạo thêm một ô WIP. Người có kỹ năng phù hợp có thể hỗ trợ kiểm thử hay gỡ phụ thuộc để một việc kết thúc, thay vì mở thẻ tính năng thứ tư. Đây vẫn là kế hoạch thử nghiệm vì mức hỗ trợ và năng lực theo kỹ năng còn biến động.

**Bài 3:** Trước nhận T, tổng là ba: X, Y, Z. Sau khi nhận T và tạm dừng X, tổng là bốn: hai việc chủ động xử lý Y/T và hai việc tạm dừng X/Z. Một yêu cầu ngoại lệ có thể viết:

> T chặn hành trình chính đã được xác minh; đề nghị người điều phối duyệt WIP tổng bốn thay cho ba, tối đa một việc khẩn cấp là T. Tạm dừng X, lưu trạng thái và cập nhật dự báo của X; giữ Y đi tới hoàn tất. Không nhận việc mới khác. Ngoại lệ kết thúc khi Y hoặc T hoàn tất làm tổng về ba; rà soát chậm nhất buổi kiểm tra kế tiếp, không tự gia hạn. Nếu chưa được duyệt, chuyển quyết định tới người điều phối ngay và thực hiện giảm thiểu an toàn đã được quy trình sự cố cho phép.

Không hứa Y sẽ xong ngay vì đề không cho nỗ lực còn lại. Tạm dừng X giúp tập trung nhưng không phải cơ chế giảm tổng.

**Bài 4:**

1. WIP hiện tại là hai: A và B. Trạng thái bị chặn không tự loại B khỏi phạm vi đã bắt đầu/chưa kết thúc.
2. PM trao đổi với kỹ thuật, quyết định tạm dừng B có ghi nhận và hoãn khỏi phạm vi phát hành. Để nhận C ngay, người điều phối phải phê duyệt ngoại lệ tổng ba: A, B, C; tối đa một việc khẩn cấp là C. A/C được chủ động xử lý, B vẫn có người theo dõi phản hồi đối tác. Ghi mốc rà soát kế tiếp, ngừng kéo việc khác và đưa tổng về hai khi A hoặc C hoàn tất thật. Không được tuyên bố “vẫn đúng giới hạn hai” chỉ nhờ tạm dừng B. Nếu không có ngoại lệ, phải đưa xung đột ràng buộc tới người có quyền quyết định; nửa ngày ước lượng kiểm thử A không bảo đảm có thể an toàn trì hoãn C.
3. Thông báo lý do ưu tiên C, việc B bị hoãn, ngoại lệ WIP, ảnh hưởng phạm vi/ngày dự báo, người phụ trách và mốc cập nhật tiếp theo. Chưa đủ dữ kiện để hứa ngày hoàn tất C hoặc giữ ngày phát hành. Nửa ngày kiểm thử của A không phải dự báo cho toàn bộ bản phát hành.
4. Có thể hỏi: “Biểu tượng hiện tại gây trở ngại cụ thể nào và cho nhóm người dùng nào?”; “Nếu đổi sau ngày mai, hệ quả thực tế là gì và có cách tạm thời nào không?”. Quy mô khách hàng là dữ kiện cần cân nhắc, không thay thế bằng chứng về mức khẩn cấp.
5. Cần tiêu chí kiểm thử bản sửa, kiểm thử tác dụng phụ quan trọng, cách triển khai và bằng chứng theo dõi sau sửa phù hợp. Đồng thời xác định cách nhận diện, xử lý các bản ghi trùng đã tạo và người có quyền phê duyệt việc xử lý dữ liệu. Ngăn tạo lỗi mới chưa đồng nghĩa dữ liệu cũ đã đúng; `7/1.000 = 0,7%` chỉ mô tả thao tác thuộc mẫu, không phải tỷ lệ toàn bộ người dùng.

</details>

## Câu hỏi tự kiểm tra

1. Phát sinh và thay đổi ưu tiên khác nhau ở điểm nào? Vì sao ghi nhận một ý tưởng chưa phải là nhận làm ngay?
2. Vì sao một lỗi hiếm làm sai dữ liệu có thể cần xử lý trước một lỗi hiển thị xuất hiện thường xuyên?
3. WIP đầu-cuối khác số việc đang được chủ động xử lý như thế nào? Chuyển sang tạm dừng có đặt lại ngày bắt đầu không?
4. Vì sao giới hạn một việc khẩn cấp vẫn cần nằm trong giới hạn WIP tổng?
5. Điều gì xảy ra với độ tin cậy của lời hứa nếu nhóm đã đổi phạm vi nhưng giữ nguyên mọi mốc ra mắt trên kế hoạch?
6. Có thể dùng một ảnh chụp WIP và tốc độ hoàn tất tuần trước để cam kết ngày xong của từng thẻ không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Phát sinh** là thông tin/công việc mới so với kế hoạch; **thay đổi ưu tiên** là quyết định phân bổ lại thứ tự hoặc năng lực. Ý tưởng cần được xác minh và so với mục tiêu trước khi thành cam kết, nên ghi nhận không tự cấp quyền kéo vào thực hiện.
2. Mức khẩn cấp phụ thuộc thiệt hại do chờ, mức nghiêm trọng, khả năng tránh và độ tin cậy của bằng chứng, không chỉ tần suất. Sai dữ liệu có thể tích lũy hậu quả khó khôi phục dù tỷ lệ xảy ra thấp.
3. WIP đầu-cuối tính mọi việc đã bắt đầu/chưa kết thúc, gồm chờ, bị chặn và tạm dừng; số đang xử lý chỉ là một phần. Không đặt lại ngày bắt đầu chỉ vì tạm dừng, vì như vậy sẽ che thời gian thực của việc trong hệ thống.
4. Làn khẩn cấp không tăng năng lực thực hiện hay kiểm thử. Nếu nó đứng ngoài tổng, nhóm có thể vượt tải mà bảng vẫn báo đạt giới hạn, làm chậm cả việc khẩn cấp lẫn việc cũ.
5. Các bên tiếp tục chuẩn bị theo cam kết lỗi thời, trong khi người thực hiện phải gánh phần việc ẩn. Cần cập nhật phạm vi, dự báo có điều kiện và mốc cung cấp bằng chứng tiếp theo, kể cả khi chưa thể đưa ngày mới.
6. Không. Quan hệ giữa WIP, tốc độ hoàn tất và thời gian trong hệ thống dùng các giá trị trung bình trên cùng ranh giới, với điều kiện phù hợp; ảnh chụp không phải trung bình ổn định. Kích thước, tuổi việc và phụ thuộc của từng thẻ còn khác nhau nên không suy ra ngày chắc chắn.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phát sinh có vấn đề, bằng chứng, phạm vi ảnh hưởng và điều còn chưa biết; không tự biến suy đoán thành dữ kiện.
- [ ] Phân loại khẩn cấp dựa trên thiệt hại do chờ; yêu cầu có hạn thật đã được kiểm tra hệ quả nếu trễ.
- [ ] Quyết định chỉ rõ việc nhận mới, giữ, thu hẹp, tạm dừng hoặc hủy; có người đủ thẩm quyền chốt.
- [ ] Ranh giới bắt đầu/kết thúc WIP được ghi rõ; tổng đếm đủ việc chờ kiểm thử, bị chặn và tạm dừng.
- [ ] Việc khẩn cấp nằm trong tổng; mọi ngoại lệ ghi mức vượt, người duyệt, mốc kiểm tra và điều kiện quay về giới hạn.
- [ ] Mỗi việc tạm dừng có hồ sơ phần đã làm, người theo dõi và điều kiện xem lại; ngày bắt đầu cũ không bị xóa.
- [ ] Kế hoạch theo kỹ năng còn chỗ cho kiểm thử/hỗ trợ; phần dự phòng không bị dùng để hứa thêm ngoài năng lực.
- [ ] Bảng công việc, phạm vi ra mắt và thông báo liên quan đã thống nhất; ngày chưa được xác nhận được ghi là dự báo có điều kiện.
- [ ] Tiêu chí hoàn tất gồm xác minh, triển khai và theo dõi phù hợp; có cách xử lý dữ liệu sai đã tạo nếu tình huống cần.
- [ ] Chỉ số luồng và kết quả người dùng được theo dõi riêng; mẫu số, khoảng quan sát và việc hủy không bị trộn vào số kết quả hoàn tất.

## Tóm tắt để áp dụng

Khi xuất hiện một yêu cầu mới, hãy đi qua chuỗi quyết định:

```mermaid
flowchart TD
    A["Tiếp nhận phát sinh và bằng chứng"] --> B{"Đủ cơ sở quyết định chưa?"}
    B -->|Chưa| C["Xác minh nhỏ; giảm thiểu nếu rủi ro cao"]
    C --> B
    B -->|Đủ| D{"Cần ngắt việc ngay?"}
    D -->|Không| E["Lên lịch hoặc không nhận; ghi lý do và mốc xem lại"]
    D -->|Có| F{"Còn chỗ trong WIP tổng?"}
    F -->|Có| H["Chốt phạm vi, trách nhiệm và điều kiện hoàn tất"]
    F -->|Không| G["Hoàn tất việc cũ hoặc xin ngoại lệ có thẩm quyền"]
    G --> I{"Đã có chỗ hoặc ngoại lệ hợp lệ?"}
    I -->|Chưa| J["Đưa quyết định vượt quyền tới người điều phối"]
    J --> G
    I -->|Có| H
    H --> K["Cập nhật WIP thật, kế hoạch và thông báo"]
    K --> L["Xác minh kết quả; kết thúc ngoại lệ đúng điều kiện"]
    E --> M["Theo dõi kết quả sản phẩm và cải thiện chính sách"]
    L --> M
```

Một nhóm phối hợp tốt có thể thay đổi kế hoạch mà không đánh mất khả năng tập trung. Dấu hiệu thành công là công việc quan trọng được hoàn tất với các đánh đổi minh bạch, người dùng nhận được kết quả và các bên liên quan biết cam kết nào còn hiệu lực.

## Tài liệu tham khảo

1. [The Kanban Guide, bản tháng 5/2025](https://kanbanguides.org/the-kanban-guide/2025.5/)
   - Tra mục Definition of Workflow, kiểm soát WIP và Flow Metrics để xác định ranh giới đo, cách quản lý việc đang mở và bốn chỉ số luồng. Chính sách ngoại lệ cụ thể trong bài là thiết kế minh họa của nhóm.
2. [The Scrum Guide, bản tháng 11/2020](https://scrumguides.org/scrum-guide.html)
   - Tra The Sprint, Sprint Goal, Sprint Backlog và Definition of Done để phân biệt mục tiêu được bảo vệ với phạm vi có thể thương lượng, cùng trách nhiệm Product Owner/Developers nếu nhóm sử dụng Scrum. PM không tự động đồng nghĩa Product Owner.
3. [Google, The Site Reliability Workbook: Incident Response](https://sre.google/workbook/incident-response/)
   - Tra phân vai điều phối, thực thi và truyền thông khi có sự cố; tham khảo cách giữ bản ghi và cập nhật tình hình mà không để mọi người cùng điều khiển xử lý. Đây là hướng dẫn cho sự cố, không phải lý do gắn nhãn sự cố cho mọi đổi ưu tiên.
