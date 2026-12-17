# Làm việc với chuyên gia pháp lý hoặc tuân thủ khi sản phẩm có yêu cầu

> **Trọng tâm bài học:** PM chuẩn bị phạm vi, dữ kiện và phương án để chuyên gia pháp lý hoặc tuân thủ có thể trả lời một quyết định cụ thể. **Nguyên tắc cốt lõi:** chỉ chuyển điều kiện thành hoàn tất khi có người chịu trách nhiệm, bằng chứng phù hợp và xác nhận đúng thẩm quyền; kết luận cho một phạm vi không tự bao phủ phạm vi mới.

## Mục tiêu học tập

- Phân biệt yêu cầu bắt buộc đã được chuyên gia xác định, cam kết hợp đồng, chính sách nội bộ và khuyến nghị giảm rủi ro.
- Lập hồ sơ xem xét có phạm vi, dữ kiện đã xác minh, giả định, câu hỏi và ít nhất hai phương án khả thi.
- Chuyển một kết luận chuyên môn thành điều kiện có chủ thực hiện, bằng chứng nghiệm thu và người xác minh.
- Phát hiện thay đổi nhà cung cấp, người dùng hoặc luồng dữ liệu cần được đưa lại vào quy trình xem xét.
- Cập nhật roadmap và thông tin ra mắt đúng trạng thái quyết định, không suy diễn từ tín hiệu giá trị sang sự sẵn sàng triển khai.

Một tính năng có thể giải quyết đúng vấn đề của người dùng, có nguyên mẫu tốt và đạt chỉ số thử nghiệm, nhưng vẫn chưa đủ điều kiện ra mắt. Đội sản phẩm có thể chưa biết yêu cầu nào áp dụng tại thị trường dự kiến, lời hứa bán hàng có căn cứ không, hoặc đối tác có được sử dụng dữ liệu theo cách thiết kế đang giả định hay không.

Trong quản lý sản phẩm, làm việc với pháp lý và tuân thủ không phải là gửi một liên kết thiết kế ở cuối sprint rồi chờ câu trả lời “được” hoặc “không”. Đó là quá trình làm rõ bối cảnh, cung cấp bằng chứng, cùng tìm phương án và chuyển kết luận thành điều kiện triển khai có thể kiểm tra. Cách phối hợp này giúp PM kiểm chứng giả thuyết đúng phạm vi, ưu tiên công việc có trách nhiệm và lập lộ trình phản ánh những phụ thuộc thực tế.

Bài học tập trung vào cách tổ chức sự phối hợp và chuẩn bị hồ sơ ra quyết định. Nội dung mang tính phương pháp, không xác định nghĩa vụ pháp lý cho một sản phẩm cụ thể. Các ví dụ đều là tình huống giả định, không đại diện cho quy định của một quốc gia, ngành hay tổ chức. Việc xác định yêu cầu áp dụng và cách đáp ứng thuộc về người có chuyên môn, thẩm quyền tương ứng với bối cảnh thực tế.

## 1. PM cần đạt được điều gì từ cuộc trao đổi?

Kết quả hữu ích không chỉ là “đã hỏi pháp lý”. Sau một vòng trao đổi, đội sản phẩm cần biết:

- Đang xem xét sản phẩm, người dùng, thị trường và phiên bản nào.
- Dữ kiện nào đã được xác minh, dữ kiện nào còn là giả định.
- Những vấn đề nào cần kết luận chuyên môn và ai chịu trách nhiệm kết luận.
- Phương án nào có thể tiếp tục, với điều kiện và giới hạn nào.
- Công việc sản phẩm, kỹ thuật, vận hành hoặc truyền thông nào phải hoàn tất trước khi mở rộng phạm vi.
- Bằng chứng nào xác nhận điều kiện đã được đáp ứng và ai kiểm tra bằng chứng đó.
- Khi nào kết luận hết phù hợp và cần đánh giá lại.

Ví dụ, câu “pháp lý đã xem tính năng ghi âm” quá mơ hồ. Một kết quả có thể thực thi sẽ cụ thể hơn:

> Bản thử nghiệm P2 chỉ dùng dữ liệu giả lập trong môi trường nội bộ. Chưa có kết luận cho việc xử lý bản ghi của khách hàng thật. Trước khi đề xuất pilot bên ngoài, PM phải bổ sung sơ đồ luồng dữ liệu, danh sách bên có quyền truy cập và câu trả lời về mục đích sử dụng dữ liệu của nhà cung cấp. Người phụ trách pháp lý và bảo vệ dữ liệu sẽ xem lại phạm vi pilot dựa trên hồ sơ đó.

Đây là mô tả trạng thái của một quyết định, không phải giấy phép chung cho mọi triển khai tương lai.

### Phân biệt các loại yêu cầu

| Loại đầu vào | Ví dụ trong công việc sản phẩm | Cách PM xử lý |
|---|---|---|
| Yêu cầu pháp luật được chuyên gia xác định là áp dụng | Một điều kiện bắt buộc trong thị trường hoặc hoạt động cụ thể | Ghi đúng phạm vi, nguồn kết luận và bằng chứng đáp ứng; không xem là lựa chọn đánh đổi thông thường |
| Cam kết hợp đồng đã được người phụ trách xác nhận | Phạm vi sử dụng dữ liệu hoặc mức dịch vụ đã cam kết với khách hàng | Liên kết với hợp đồng có kiểm soát truy cập; hỏi khi thiết kế có nguy cơ vượt phạm vi |
| Chính sách nội bộ | Quy trình đánh giá nhà cung cấp hoặc phân quyền phê duyệt | Xác định chủ chính sách, phiên bản và quy trình ngoại lệ nếu có |
| Hướng dẫn giảm rủi ro | Đề nghị giới hạn nhóm thử nghiệm hoặc bổ sung kiểm soát | Hỏi rõ mục tiêu, tác dụng và điều kiện chấp nhận phương án thay thế |
| Điều chưa biết | Chưa xác định luồng dữ liệu hoặc thị trường phục vụ | Phân công tìm bằng chứng; không ghi thành “không có yêu cầu” |

Không phải mọi ý kiến của chuyên gia đều là một điều cấm pháp lý. Ngược lại, một nghĩa vụ bắt buộc không trở thành tùy chọn chỉ vì đội có thể chịu chi phí kinh doanh của rủi ro. PM cần nhờ người phụ trách phân loại rõ thay vì tự suy diễn.

## 2. Khi nào cần mời pháp lý hoặc tuân thủ tham gia?

Không nên chờ đến lúc sản phẩm hoàn thiện mới hỏi. Cũng không cần chuyển mọi thay đổi giao diện thành một hồ sơ pháp lý lớn. Hãy dùng các dấu hiệu cần sàng lọc, rồi cùng người phụ trách thống nhất mức đánh giá phù hợp.

### Những dấu hiệu thường đáng đưa vào sàng lọc

- Sản phẩm đi vào thị trường, nhóm khách hàng, ngành hoặc mô hình kinh doanh mới.
- Có thay đổi về thu thập, sử dụng, chia sẻ, lưu trữ hoặc xóa dữ liệu.
- Xuất hiện bên thứ ba mới, đặc biệt khi bên đó tiếp cận dữ liệu hoặc thực hiện một phần dịch vụ.
- Đội dự định phục vụ nhóm người dùng có nhu cầu bảo vệ đặc thù hoặc chưa xác định rõ điều kiện tham gia.
- Luồng thu tiền, đăng ký, gia hạn, hoàn tiền hoặc điều kiện sử dụng thay đổi.
- Tính năng tạo ra quyết định hay nội dung có thể tác động đáng kể đến người dùng.
- Có tài sản trí tuệ, nội dung do người dùng tạo hoặc quyền sử dụng tài liệu chưa rõ.
- Định vị và nội dung ra mắt chứa lời khẳng định mạnh như “an toàn tuyệt đối”, “được chứng nhận”, “không bao giờ lưu dữ liệu”.
- Có phản ánh của khách hàng, sự cố hoặc phát hiện cho thấy cách vận hành thực tế khác hồ sơ đã xem xét.

Danh sách này là công cụ nhận diện, không phải danh mục nghĩa vụ pháp luật và không bảo đảm rằng mục không xuất hiện trong danh sách thì không cần đánh giá.

### Cân đối theo mức độ bất định và hệ quả

PM có thể chuẩn bị thông tin để chuyên gia phân luồng theo ba hướng minh họa:

1. **Đã có hướng dẫn áp dụng rõ:** kiểm tra thay đổi có nằm trọn trong phạm vi đã thống nhất không và lưu bằng chứng theo quy trình nội bộ.
2. **Có điểm mới nhưng giới hạn:** gửi bản mô tả chênh lệch, các câu hỏi cụ thể và phương án dự kiến để được xem xét tập trung.
3. **Có bất định lớn hoặc hệ quả khó đảo ngược:** đưa vào discovery sớm; không mặc định có thể thử với người dùng thật rồi hoàn thiện hồ sơ sau.

Một thử nghiệm nhỏ vẫn có thể gây hậu quả lớn nếu liên quan dữ liệu nhạy cảm hoặc hành động khó khắc phục. “Chỉ có vài người dùng” và “chỉ là beta” không tự tạo ra miễn trừ. Giới hạn quy mô là một yếu tố để đánh giá, không thay thế kết luận chuyên môn.

## 3. Phân định vai trò để không bỏ trống trách nhiệm

Tên bộ phận và thẩm quyền khác nhau giữa các tổ chức. Bảng sau là mô hình phối hợp để điều chỉnh theo cơ cấu thực tế, không phải quy định phân quyền mặc định.

| Vai trò | Đóng góp chính | Không nên bị mặc định là |
|---|---|---|
| PM | Làm rõ vấn đề người dùng, phạm vi, phương án, ưu tiên, quyết định cần có và hồ sơ theo dõi | Người tự xác định toàn bộ nghĩa vụ pháp luật hoặc thay mặt mọi bên chấp nhận rủi ro |
| Chuyên gia pháp lý | Đánh giá câu hỏi pháp lý trong phạm vi chuyên môn, diễn giải kết luận và điều kiện | Người biết chính xác hệ thống đang chạy nếu chưa được cung cấp dữ kiện |
| Người phụ trách tuân thủ | Làm rõ cơ chế kiểm soát, bằng chứng và việc theo dõi yêu cầu thuộc phạm vi phụ trách | Người chỉ ký xác nhận ở cuối mà không cần dữ liệu vận hành |
| Bảo mật, bảo vệ dữ liệu hoặc chuyên gia liên quan | Đánh giá thiết kế kiểm soát và vấn đề chuyên ngành tương ứng | Người có thể tự quyết thay mọi kết luận pháp lý và kinh doanh |
| Kỹ thuật và QA | Mô tả hành vi thực tế, triển khai kiểm soát, kiểm thử và cung cấp bằng chứng | Người tự đặt điều kiện chấp thuận khi chưa có yêu cầu rõ |
| Vận hành và hỗ trợ | Xác nhận quy trình chạy được trong thực tế, cách nhận yêu cầu và xử lý ngoại lệ | Nơi tiếp nhận một nghĩa vụ mới mà không có công cụ, người hoặc hướng dẫn |
| Chủ thể phê duyệt hoặc chủ sở hữu rủi ro được chỉ định | Quyết định trong phạm vi thẩm quyền của tổ chức | Người có thể miễn trừ mọi nghĩa vụ chỉ bằng việc ký nhận |

Với mỗi quyết định quan trọng, ghi riêng bốn câu trả lời:

- Ai đưa ra kết luận chuyên môn?
- Ai cung cấp hoặc xác nhận dữ kiện kỹ thuật?
- Ai kiểm tra điều kiện đã được đáp ứng?
- Ai có thẩm quyền quyết định triển khai trong phạm vi này?

Một người có thể giữ nhiều vai trò nếu cơ cấu cho phép, nhưng các trách nhiệm vẫn phải rõ. Không coi việc một chuyên gia tham dự cuộc họp, được gắn tên trong ticket hoặc không phản hồi là chấp thuận.

## 4. Chuẩn bị hồ sơ: đủ dữ kiện để trả lời, không phải càng nhiều càng tốt

Chuyên gia không thể đánh giá chính xác chỉ từ tên tính năng. “Thêm AI”, “ghi âm tiện hơn” hoặc “đồng bộ dữ liệu” chưa cho biết điều gì xảy ra với ai và trong bối cảnh nào.

Một hồ sơ ngắn, có cấu trúc thường hiệu quả hơn hàng chục trang tài liệu trộn lẫn sự thật và mong muốn. PM nên viết phần tóm tắt trước, sau đó dẫn đến bằng chứng chi tiết với quyền truy cập phù hợp.

### 4.1. Bối cảnh và quyết định cần có

Nêu rõ vấn đề người dùng, lợi ích dự kiến, ai sử dụng, thị trường dự kiến và điều đang cần quyết định. Phân biệt ngày mong muốn của đội với mốc đã có căn cứ hoặc được xác nhận. Không biến ngày ra mắt mong muốn thành áp lực buộc phải có kết luận thuận lợi.

Ví dụ:

> Người tổ chức phỏng vấn muốn giảm thời gian ghi chép. Đội đang cân nhắc gửi âm thanh sang nhà cung cấp để tạo bản chép lời. Cần xác định thông tin còn thiếu và điều kiện cần đáp ứng trước khi tổ chức pilot có người tham gia bên ngoài. Mốc ra mắt hiện là mục tiêu lập kế hoạch, chưa phải cam kết đủ điều kiện triển khai.

### 4.2. Hành vi thực tế của sản phẩm

Cung cấp đường đi chính, trường hợp ngoại lệ và vai trò liên quan:

- Ai khởi tạo hành động, ai bị tác động, ai có thể không có tài khoản.
- Người dùng nhìn thấy thông báo gì, có lựa chọn gì và khi nào.
- Hệ thống tạo, đọc, sửa, gửi hoặc xóa đối tượng nào.
- Điều gì xảy ra khi mất kết nối, xử lý lỗi, khôi phục bản sao hoặc kết thúc tài khoản.
- Bản thiết kế nào đang được đề xuất; phần nào đã triển khai thực tế.

Ảnh giao diện giúp minh họa, nhưng không thay thế mô tả xử lý phía máy chủ, nhà cung cấp hoặc quy trình thủ công.

### 4.3. Luồng dữ liệu và bên tham gia

Có thể dùng sơ đồ đơn giản:

```mermaid
flowchart LR
    A["Người tham gia"] --> B["Thiết bị ghi"]
    B --> C["Máy chủ sản phẩm"]
    C --> D["Nhà cung cấp xử lý"]
    D --> E["Bản chép lời"]
    E --> F["Kho lưu kết quả"]
    F --> G["Người được phân quyền xem"]
```

Sơ đồ này chỉ mở đầu cuộc trao đổi. Với từng mũi tên, bổ sung loại dữ liệu, mục đích, bên gửi và nhận, vị trí xử lý đã biết, phương thức kiểm soát truy cập, thời gian giữ dự kiến và cách xác minh. Nếu chưa biết một trường, ghi “chưa xác minh” cùng người tìm hiểu, không để trống khiến người đọc tưởng rằng không có xử lý đó.

Không đưa dữ liệu khách hàng thật vào hồ sơ chỉ để minh họa nếu dữ liệu giả lập hoặc mô tả đã đủ. Với hợp đồng, báo cáo hoặc tài liệu nhạy cảm, liên kết đến bản được quản lý quyền thay vì sao chép vào một tài liệu phổ biến rộng.

### 4.4. Các phương án có thể lựa chọn

Đừng chỉ gửi phương án đã gần hoàn thành. Đưa hai hoặc ba phương án thực sự có thể làm, kèm ảnh hưởng đến trải nghiệm, giá trị kiểm chứng, chi phí, khả năng đảo ngược và câu hỏi chưa giải đáp.

Ví dụ: nguyên mẫu không xử lý dữ liệu thật; pilot có phạm vi được xem xét riêng; hoặc triển khai rộng. Mỗi phương án cần được đánh giá theo chính phạm vi của nó. Không lấy kết luận cho nguyên mẫu làm căn cứ triển khai rộng.

### 4.5. Chất lượng bằng chứng

| Thông tin | Bằng chứng phù hợp để bắt đầu | Điều còn cần tránh suy diễn |
|---|---|---|
| Thiết kế không tự bật ghi âm | Màn hình, đặc tả và bản kiểm thử của phiên bản cụ thể | Ảnh thiết kế không chứng minh mã đang chạy đúng |
| Nhà cung cấp xử lý dữ liệu theo phạm vi nào | Tài liệu hiện hành và hợp đồng được người phụ trách xem xét | Trang tiếp thị không tự thay thế điều khoản áp dụng |
| Ai đang có quyền xem bản chép lời | Cấu hình phân quyền, kịch bản kiểm thử, xác nhận của người phụ trách | Danh sách vai trò dự kiến không chứng minh quyền thực tế |
| Cơ chế xóa hoạt động ra sao | Thiết kế, kết quả kiểm thử và giới hạn vận hành đã xác minh | Việc biến mất khỏi giao diện không chứng minh mọi bản sao đã được xử lý |

PM không cần tự giải quyết mọi điểm chuyên môn trước khi gửi. Mục tiêu là làm rõ cái biết, cái chưa biết và quyết định nào bị ảnh hưởng.

## 5. Đặt câu hỏi để nhận được câu trả lời có thể thực thi

Câu hỏi tốt gắn với một quyết định, một phạm vi và dữ kiện cụ thể.

| Câu hỏi khó xử lý | Cách đặt lại |
|---|---|
| “Tính năng này có hợp pháp không?” | “Với người dùng, thị trường và luồng xử lý trong hồ sơ P2, còn thông tin nào cần xác minh để kết luận điều kiện cho pilot?” |
| “Thêm checkbox là đủ chứ?” | “Với các bên tham gia và mục đích xử lý này, chúng ta cần cơ chế gì? Thiết kế đề xuất có đáp ứng không, và cần bằng chứng nào?” |
| “Chúng ta giữ dữ liệu bao lâu?” | “Các loại dữ liệu A, B và bản sao phục vụ mục đích nào? Ai xác định yêu cầu giữ hoặc xóa cho từng loại, và hệ thống cần thực hiện thế nào?” |
| “Có thể bỏ qua vì beta không?” | “Trong phạm vi beta dự kiến, yêu cầu nào vẫn áp dụng và phần nào cần điều chỉnh trước khi thử với người thật?” |
| “Cho phép ra mắt thứ Sáu được không?” | “Điều kiện nào đang chặn triển khai, ai xác nhận chúng và phương án thu hẹp nào có thể được xem xét trước mốc mục tiêu?” |

Sau khi nhận phản hồi, kiểm tra thêm:

1. Đây là kết luận cuối trong phạm vi đã nêu hay đánh giá sơ bộ?
2. Kết luận dựa trên giả định nào?
3. Điều nào là bắt buộc; điều nào là khuyến nghị giảm rủi ro?
4. Điều kiện được coi là hoàn thành bằng loại bằng chứng nào?
5. Ai xác nhận điều kiện đó?
6. Thay đổi nào khiến đội phải quay lại xem xét?

Đừng yêu cầu chuyên gia bảo đảm “không có mọi rủi ro”. Hãy yêu cầu làm rõ căn cứ, giới hạn và các điều kiện để đội quyết định đúng thẩm quyền.

## 6. Tích hợp vào discovery, delivery và ra mắt

Pháp lý và tuân thủ là phần của cách làm sản phẩm, không phải một luồng tài liệu tách rời.

### Trong discovery: kiểm chứng đúng điều cần học

- Đánh dấu giả thuyết có thể bị giới hạn bởi yêu cầu chuyên môn, chẳng hạn nhóm người dùng được phục vụ hoặc mục đích dùng dữ liệu.
- Trao đổi sớm khi một ràng buộc có thể làm thay đổi mô hình giá trị, định vị hoặc mô hình kinh doanh.
- Chọn thử nghiệm ít tác động nhưng vẫn trả lời được câu hỏi học tập. Nguyên mẫu dùng dữ liệu giả có thể kiểm tra sự dễ hiểu, nhưng không chứng minh người dùng thật chấp nhận toàn bộ luồng xử lý dữ liệu.
- Ghi rõ giới hạn của bằng chứng nghiên cứu để không suy diễn quá mức khi ưu tiên tính năng.

### Trong delivery: biến điều kiện thành công việc kiểm tra được

Một phản hồi như “phải kiểm soát quyền truy cập” còn quá rộng để nghiệm thu. Cần cùng chuyên gia và kỹ thuật làm rõ đối tượng, hành vi mong muốn và bằng chứng.

Ví dụ một yêu cầu đã được thống nhất trong tình huống giả định:

```text
Mã điều kiện: C-04
Phạm vi: Bản chép lời của pilot P2
Hành vi cần có: Người ngoài nhóm được phân quyền không đọc được nội dung.
Chủ thực hiện: Kỹ thuật
Bằng chứng: Kết quả kiểm thử tài khoản có quyền, không có quyền,
           và tài khoản đã bị thu hồi quyền trên phiên bản pilot.
Người kiểm tra điều kiện: Người phụ trách kiểm soát truy cập được chỉ định
Phụ thuộc: Mô hình vai trò và luồng chia sẻ phải được chốt.
Trạng thái: Chưa đủ bằng chứng
```

Tiêu chí kiểm thử phải bao quát trường hợp từ chối và thay đổi trạng thái, không chỉ luồng thành công. Với việc giữ hoặc xóa dữ liệu, cần hỏi về các lớp liên quan như hệ thống chính, bản sao, nhật ký và bên xử lý ngoài, thay vì tự hứa một kết quả mà hệ thống chưa chứng minh được.

### Trước ra mắt: kiểm tra phạm vi thực tế

Đối chiếu thiết kế và cấu hình thực tế với phạm vi đã xem xét. Kiểm tra cả nội dung bán hàng, trang giới thiệu, hướng dẫn hỗ trợ, quy trình vận hành và tài liệu liên quan. Nếu quảng cáo hứa “không lưu dữ liệu” nhưng hệ thống vẫn giữ một số loại dữ liệu, không thể giải quyết bằng cách chỉ sửa ticket kỹ thuật thành “đã xong”.

Dùng các trạng thái rõ ràng như:

- Chưa gửi xem xét.
- Đang chờ dữ kiện.
- Đang đánh giá.
- Có điều kiện cần thực hiện.
- Đã xác minh đủ điều kiện cho phạm vi cụ thể.
- Chưa đủ điều kiện triển khai phạm vi đang đề xuất.

“Đã gửi” không phải “đã đánh giá”; “đã đánh giá” không phải “đủ điều kiện”; “đủ điều kiện pilot” không phải “đủ điều kiện triển khai rộng”.

### Sau ra mắt: giữ hồ sơ bám sát sản phẩm

Theo dõi việc kiểm soát có hoạt động và giả định có còn đúng. Nhận tín hiệu từ hỗ trợ, sự cố, thay đổi nhà cung cấp và phản hồi người dùng. Cùng người phụ trách xác định chu kỳ hoặc sự kiện đánh giá lại, thay vì tự coi một kết luận là có hiệu lực vô thời hạn.

## 7. Ghi nhận quyết định và quản lý điều kiện

Một hồ sơ quyết định nên ngắn nhưng đủ truy vết:

```text
Mã hồ sơ:
Tên tính năng và phiên bản:
Quyết định cần có:
Người dùng, thị trường, môi trường và phạm vi triển khai:
Dữ kiện đã xác minh và liên kết bằng chứng:
Giả định hoặc câu hỏi còn mở:
Phương án đã xem xét:
Kết luận chuyên môn, người đưa kết luận và ngày ghi nhận:
Điều kiện cần đáp ứng:
Chủ thực hiện, người xác minh và trạng thái từng điều kiện:
Người có thẩm quyền quyết định triển khai:
Kết quả quyết định và phạm vi được phép triển khai:
Những phần chưa có kết luận hoặc bị loại khỏi phạm vi:
Sự kiện phải đánh giá lại:
Nơi lưu hồ sơ và quyền truy cập:
```

Không tự sửa lời đánh giá của chuyên gia thành một kết luận mạnh hơn. Nếu PM tóm tắt sau cuộc họp, gửi phần tóm tắt cho người phụ trách xác nhận theo quy trình đã thống nhất. Trước khi có xác nhận cần thiết, trạng thái phải phản ánh rằng nội dung còn đang chờ, không tự chuyển sang hoàn tất.

### Liên kết để thấy khoảng trống

Một chuỗi truy vết đơn giản:

```mermaid
flowchart TD
    Q["Câu hỏi Q-02 và phạm vi pilot P2"] --> K["Kết luận chuyên môn"]
    K --> C["Điều kiện C-04"]
    C --> T["Ticket triển khai T-18"]
    T --> E["Bằng chứng kiểm thử E-07"]
    E --> V{"Người phụ trách xác minh đạt?"}
    V -->|Chưa đạt| T
    V -->|Đạt| D["Người có thẩm quyền quyết định trong phạm vi đã xét"]
    D --> M["Theo dõi thay đổi và vận hành"]
    M -->|Có thay đổi ảnh hưởng phạm vi| Q
```

Sơ đồ mô tả chuỗi cần có, không khẳng định C-04 đã hoàn tất hoặc pilot P2 đã được mở. Mã hồ sơ và bằng chứng ở đây chỉ minh họa cách liên kết các đối tượng trong quy trình.

Nếu một điều kiện không có người thực hiện hoặc bằng chứng, nó chưa được biến thành cơ chế kiểm soát. Nếu có bằng chứng nhưng sai phiên bản, cần kiểm tra tính phù hợp trước khi sử dụng. Một ảnh màn hình từ bản thử nghiệm cũ không tự chứng minh cấu hình đang chạy ngoài thực tế.

### Bảo vệ hồ sơ khi phối hợp

Tài liệu pháp lý, hợp đồng, thông tin khách hàng và đánh giá nội bộ có thể có mức nhạy cảm khác nhau. Chỉ chia sẻ cho người cần biết theo quy trình của tổ chức. Không tự cho rằng mọi trao đổi có luật sư tham gia đều được bảo mật theo cùng một cơ chế hoặc được phép chuyển tiếp. Hỏi người phụ trách về cách lưu, người nhận và nội dung được chia sẻ khi chưa rõ; không sao chép hồ sơ nhạy cảm sang công cụ chưa được cho phép.

## 8. Xử lý bất đồng, thời hạn và thiếu thông tin

### Khi phản hồi quá chung chung

Nếu nhận được “rủi ro cao”, hỏi yếu tố nào tạo ra rủi ro, dữ kiện nào có thể làm thay đổi đánh giá, điều kiện tối thiểu là gì và có phương án thu hẹp nào đáng xem xét. Không yêu cầu người đánh giá chọn mức rủi ro thấp hơn chỉ để khớp lộ trình.

Nếu nhận được “tùy đội sản phẩm”, làm rõ phần nào thực sự thuộc quyết định kinh doanh, phần nào còn cần kết luận chuyên môn và ai có thẩm quyền nhận rủi ro còn lại. Sự mơ hồ về trách nhiệm không phải là quyền triển khai.

### Khi không thể kịp mốc mục tiêu

PM cần cập nhật lộ trình cùng các phương án, chẳng hạn:

- Dời phần chưa đủ điều kiện nhưng tiếp tục phần độc lập đã được xác nhận.
- Giảm phạm vi thị trường, người dùng, dữ liệu hoặc tính năng để chuyên gia đánh giá một phương án mới.
- Tiếp tục học bằng nguyên mẫu hoặc dữ liệu giả, nếu cách làm đó phù hợp và thực sự trả lời được câu hỏi nghiên cứu.
- Dừng hạng mục khi không còn phương án có giá trị phù hợp với điều kiện áp dụng.

Các phương án trên cần được kiểm tra theo bối cảnh; PM không tự tuyên bố rằng giảm phạm vi đã loại bỏ yêu cầu. Không dùng đổi tên từ “ra mắt” sang “thử nghiệm” để đi vòng một điểm chặn.

### Khi không nhận được phản hồi

Trước hết kiểm tra hồ sơ đã đến đúng người và có đủ thông tin hay chưa. Sau đó dùng đầu mối và đường chuyển cấp nội bộ đã thống nhất. Nêu tác động của việc chưa có quyết định, phương án đang chờ và mốc cần phản hồi. Không suy luận “im lặng là đồng ý”.

Đội có thể thỏa thuận mốc tiếp nhận, mốc phản hồi sơ bộ và tần suất cập nhật dựa trên năng lực của các bên. Đây là thỏa thuận vận hành, không phải thời hạn pháp luật. Với hồ sơ có câu hỏi mới hoặc thiếu bằng chứng, phải cập nhật ước lượng thay vì giữ một ngày hứa không còn căn cứ.

### Khi sản phẩm đã vận hành và xuất hiện vấn đề mới

Dùng quy trình sự cố và chuyển cấp của tổ chức, bảo vệ bằng chứng liên quan, hạn chế tác động trong phạm vi được phân quyền. Việc có phải thông báo cho ai, thông báo gì và khi nào cần được người có thẩm quyền xác định theo bối cảnh. PM không tự đặt thời hạn pháp lý, tự liên hệ cơ quan bên ngoài hoặc gửi cam kết cho khách hàng khi chưa có căn cứ và thẩm quyền.

## 9. Sản phẩm mẫu: hồ sơ quyết định cho tính năng chép lời

### Bối cảnh giả định

Một đội phát triển công cụ lên lịch phỏng vấn muốn thêm ghi âm và chép lời tự động. Người dùng mục tiêu là nhóm nghiên cứu trong doanh nghiệp. Người tham gia phỏng vấn có thể không có tài khoản trong hệ thống. Một nhà cung cấp bên ngoài sẽ xử lý âm thanh.

Đội kỳ vọng giảm thời gian tổng hợp sau phỏng vấn. Bộ phận bán hàng muốn trình diễn tính năng trong hai tuần tới. Đây là mục tiêu kinh doanh của tình huống, không phải mốc pháp lý hay bằng chứng rằng sản phẩm đã đủ điều kiện triển khai.

### Bước 1: PM không bắt đầu bằng việc xin chữ ký

PM xác định các điểm chưa biết:

- Chưa chốt thị trường và điều kiện tham gia pilot.
- Chưa rõ dữ liệu có được nhà cung cấp dùng cho mục đích khác hay không.
- Chưa kiểm chứng luồng xóa xuyên suốt các hệ thống liên quan.
- Chưa rõ người tham gia không có tài khoản được tiếp cận thông tin và thực hiện lựa chọn ra sao.
- Nội dung giới thiệu đang dự kiến ghi “không lưu âm thanh” nhưng thiết kế có bước lưu tạm.

Đây là các vấn đề cần xác minh. PM chưa gán cho chúng kết luận “vi phạm” hoặc “được phép”.

### Bước 2: Chuẩn bị phương án và câu hỏi

| Phương án | Học được gì | Giới hạn và điểm cần xem xét |
|---|---|---|
| A. Trình diễn bằng dữ liệu giả lập, không kết nối nhà cung cấp thật | Người dùng hiểu luồng và tìm thấy kết quả hay không | Không kiểm chứng chất lượng xử lý, hành vi với dữ liệu thật hoặc sự chấp nhận toàn bộ quy trình |
| B. Pilot bên ngoài có phạm vi được xác định rõ | Chất lượng bản chép lời, mức hữu ích và quy trình vận hành trong phạm vi đó | Cần kết luận về điều kiện pilot, luồng dữ liệu, người tham gia, nhà cung cấp và kiểm soát liên quan |
| C. Mở rộng cho toàn bộ khách hàng | Hành vi sử dụng ở quy mô lớn | Chưa có đủ hồ sơ; không suy từ phương án A hoặc B sang C |

PM đề nghị chuyên gia xác định dữ kiện và điều kiện cần có cho B, đồng thời hỏi riêng phạm vi trình diễn A để không nhầm lẫn với một pilot thực tế.

### Bước 3: Ghi kết quả trao đổi giả định

Sau khi xem xét hồ sơ cụ thể, các bên trong tình huống thống nhất chỉ tiếp tục bản trình diễn A theo phạm vi đã xác nhận. B chưa có kết luận triển khai vì thiếu thông tin của nhà cung cấp và bằng chứng về cách xử lý dữ liệu. C nằm ngoài phạm vi quyết định hiện tại.

PM ghi nhận:

- Phần trình diễn dùng dữ liệu giả có nhãn rõ; không được giới thiệu như bản đã sẵn sàng xử lý dữ liệu khách hàng thật.
- Người phụ trách nhà cung cấp tìm tài liệu và thông tin còn thiếu qua kênh được phân công.
- Kỹ thuật hoàn thiện sơ đồ luồng dữ liệu và đánh dấu giới hạn hiện tại của cơ chế xóa.
- Thiết kế chuẩn bị luồng cho cả người dùng có tài khoản và người tham gia không có tài khoản để chuyên gia xem xét.
- Nội dung ra mắt chưa sử dụng lời khẳng định “không lưu âm thanh”; đội cần một mô tả đúng hành vi đã được xác minh và phù hợp với kết luận chuyên môn.
- Sau khi đủ dữ kiện, người phụ trách xem lại B. Chưa đặt ngày mở pilot như một sự kiện đã được phê duyệt.

Đây là kết quả mô phỏng cách làm việc, không phải kết luận áp dụng cho mọi sản phẩm ghi âm hay chép lời.

### Bước 4: Điều chỉnh roadmap và phép đo

PM tách “giá trị sử dụng đã có tín hiệu” khỏi “khả năng vận hành đã đủ điều kiện”. Một bản trình diễn được yêu thích không xóa các công việc về nhà cung cấp hoặc kiểm soát dữ liệu.

Trên roadmap, công việc xác minh nhà cung cấp và kiểm thử luồng xử lý là phụ thuộc của pilot B, không phải việc phụ làm sau ra mắt. Quyết định mở rộng C sẽ cần hồ sơ cập nhật và đánh giá phạm vi riêng.

Khi đo kết quả A, PM chỉ kết luận về mức dễ hiểu, thao tác và phản hồi trên nguyên mẫu. Khi B đủ điều kiện và được triển khai, đội mới có thể thu thập bằng chứng phù hợp về chất lượng đầu ra và tác động đến công việc thực tế trong phạm vi pilot đó.

### Bước 5: Sản phẩm đầu ra hoàn chỉnh để phối hợp

Dưới đây là bản ghi sau vòng trao đổi của chính tình huống này. Các mã QD-17, C-01, E-01 là mã minh họa, không phải đường dẫn đến hồ sơ hay bằng chứng có thật. Giả định trong mô phỏng: người phụ trách đã xác nhận kết luận cho A; kỹ thuật và người xác minh đã hoàn thành hai kiểm tra của A trước khi chủ sản phẩm ra quyết định.

| Trường hồ sơ QD-17 | Nội dung đã ghi nhận |
|---|---|
| Phiên bản và quyết định cần có | P2; chọn phạm vi có thể trình diễn trong mốc kinh doanh hai tuần, không quyết định mở rộng sản phẩm |
| Vấn đề và giả thuyết | Nhóm nghiên cứu muốn bớt thời gian ghi chép; nguyên mẫu A chỉ kiểm tra người xem có hiểu luồng và tìm được kết quả hay không |
| Phạm vi A | Bản trình diễn dùng bộ dữ liệu giả lập; không kết nối nhà cung cấp thật, không có chức năng nhập bản ghi khách hàng; bản giới thiệu ghi rõ là nguyên mẫu |
| Dữ kiện đã xác minh | E-01: kết quả kiểm tra bản P2-demo chỉ chạy bộ dữ liệu giả và không gọi nhà cung cấp; E-02: bản nội dung trình diễn đã bỏ lời hứa “không lưu âm thanh” và gắn nhãn nguyên mẫu |
| Kết luận chuyên môn được ghi lại | Đầu mối pháp lý và tuân thủ xác nhận kết luận cho việc tiếp tục A đúng phạm vi trên; B còn chờ thông tin nhà cung cấp và kiểm chứng kiểm soát; không có kết luận cho C |
| Người quyết định trong mô phỏng | Chủ sản phẩm được tổ chức phân quyền cho buổi trình diễn; không thay người phụ trách pháp lý kết luận về B |
| Kết quả | Tiếp tục A sau khi C-01, C-02 được xác minh; B ở trạng thái chờ dữ kiện và đánh giá, C ngoài phạm vi |
| Sự kiện mở lại hồ sơ | Có ý định nhập dữ liệu thật, bật kết nối nhà cung cấp, đổi bên xử lý, đổi nhóm người tham gia hoặc thay lời giới thiệu về xử lý dữ liệu |
| Nơi lưu và người được xem | Kho hồ sơ dự án đã phân quyền cho nhóm xem xét; ticket chung chỉ có tóm tắt không chứa hợp đồng hoặc dữ liệu khách hàng |

**Sổ điều kiện gắn với quyết định:**

| Mã và phạm vi | Việc cần đạt | Chủ thực hiện | Bằng chứng cần có | Người xác minh và trạng thái |
|---|---|---|---|---|
| C-01, A | P2-demo chỉ dùng dữ liệu giả, không nhập dữ liệu thật hay gọi nhà cung cấp | Kỹ thuật | E-01: kiểm tra cấu hình, đường nhập và kết nối của đúng bản demo | QA được chỉ định; đã xác minh đạt trong mô phỏng |
| C-02, A | Nhãn nguyên mẫu rõ và không có lời hứa vượt hành vi đã xác minh | PM phụ trách nội dung | E-02: bản trình diễn và nội dung giới thiệu đã đối chiếu | Đầu mối tuân thủ; đã xác minh đạt trong mô phỏng |
| C-03, B | Có đủ dữ kiện về mục đích, luồng xử lý và điều kiện của nhà cung cấp để đánh giá | Đầu mối nhà cung cấp | Bộ tài liệu hiện hành, câu trả lời theo câu hỏi mở và bản luồng dữ liệu do kỹ thuật xác nhận | Đầu mối pháp lý và bảo vệ dữ liệu; đang chờ dữ kiện, chưa đóng |
| C-04, B | Kiểm soát truy cập đúng mô hình vai trò của pilot P2 | Kỹ thuật | Kiểm thử tài khoản có quyền, không có quyền và đã thu hồi quyền trên bản pilot | Người phụ trách kiểm soát truy cập; chưa đủ bằng chứng |

C-03 và C-04 chỉ là các điều kiện đang theo dõi, không phải danh mục đầy đủ để tự động mở B. Sau khi đủ dữ kiện, chuyên gia còn phải xác định điều kiện liên quan luồng xóa và người tham gia không có tài khoản; người có thẩm quyền sẽ quyết định trên hồ sơ B đã cập nhật.

**Tiêu chí nghiệm thu của phạm vi A:**

- **Given** bản P2-demo được chuẩn bị, **When** QA kiểm tra mọi đường nhập bản ghi, **Then** chỉ bộ dữ liệu giả định sẵn được dùng và không có đường tải bản ghi khách hàng. Nếu kiểm tra không đạt, C-01 vẫn mở và chưa trình diễn bản đó.
- **Given** nội dung giới thiệu đang dùng cho A, **When** người xác minh đối chiếu với E-01, **Then** có nhãn nguyên mẫu, mô tả đúng phạm vi và không có cam kết “không lưu âm thanh” chưa được chứng minh.
- **Given** A đã được xác nhận, **When** một bên đề nghị dùng bản ghi thật, **Then** PM ghi thay đổi, giữ nguyên phạm vi A và đưa đề xuất sang xem xét B; không đổi trạng thái B thành được triển khai.

**Ba lý do thiết kế hồ sơ:**

1. Tách A, B và C làm rõ giá trị có thể kiểm chứng ở mỗi bước, tránh lấy phản hồi tốt về giao diện để biện minh cho việc xử lý dữ liệu thật.
2. Tách người thực hiện, người xác minh và người quyết định để ticket “đã làm” không tự trở thành xác nhận đủ điều kiện. Mỗi bằng chứng gắn đúng bản, không chỉ gắn tên tính năng.
3. Ghi điều kiện còn mở ngay trong hồ sơ và trên roadmap để đội ưu tiên việc gỡ phụ thuộc, thay vì hứa ngày pilot từ một quyết định chỉ dành cho demo.

**Nhánh ngoại lệ:** ngay trước buổi trình diễn, khách hàng đề nghị tải một bản ghi thật. Người trình diễn chỉ dùng bộ dữ liệu giả trong A và ghi lại nhu cầu đó để PM chuẩn bị hồ sơ B; không nhận hoặc sao chép bản ghi như một bước “thử nhanh”. Nếu phát hiện bản demo thực tế có đường nhập hoặc gửi dữ liệu ngoài phạm vi đã kiểm tra, tạm ngừng dùng bản đó theo thẩm quyền, giữ bằng chứng cần thiết qua kênh được phép và chuyển cấp để xác minh lại. Việc tiếp tục A cần dựa trên bản đã sửa và được kiểm tra lại, không dựa vào nhãn “demo”.

## 10. Đo chất lượng phối hợp mà không tạo động lực “ký cho nhanh”

Số hồ sơ được chấp thuận không phải thước đo duy nhất, và tỷ lệ chấp thuận cao không tự chứng minh rủi ro được quản lý tốt. Một đội làm tốt có thể dừng sớm một ý tưởng không phù hợp, tránh chi phí xây dựng lớn.

Các chỉ số vận hành có thể xem xét:

| Chỉ số | Cách đọc hữu ích | Điểm dễ hiểu sai |
|---|---|---|
| Tỷ lệ hồ sơ bị trả lại vì thiếu dữ kiện cơ bản | Phát hiện mẫu đầu vào chưa rõ hoặc PM chưa chuẩn bị đủ | Không dùng để buộc chuyên gia trả lời khi thông tin thật sự thiếu |
| Thời gian từ lúc hồ sơ được xác nhận đủ đầu vào đến phản hồi | Hiểu năng lực xử lý theo loại hồ sơ | Không trộn hồ sơ đơn giản và hồ sơ mới, phức tạp thành một trung bình duy nhất |
| Thời gian chờ dữ kiện theo bên phụ trách | Phân biệt thiếu thông tin với chờ đánh giá | Không quy mọi chậm trễ cho pháp lý |
| Tỷ lệ điều kiện trước ra mắt có chủ thực hiện và bằng chứng phù hợp | Kiểm tra khả năng truy vết và đóng điều kiện | Có liên kết không đồng nghĩa bằng chứng đạt chất lượng |
| Số phát hiện phải sửa muộn vì phạm vi thay đổi không được báo lại | Nhận biết điểm yếu trong quản lý thay đổi | Số thấp có thể do không phát hiện, cần đối chiếu kiểm tra thực tế |
| Sự cố hoặc phản ánh liên quan kiểm soát đã cam kết | Tìm khoảng cách giữa hồ sơ và vận hành | Không có phản ánh chưa chứng minh không có vấn đề |

Chỉ so sánh thời gian giữa các hồ sơ có đặc tính tương đồng. Không đặt chỉ tiêu “giảm câu hỏi”, “giảm điểm chặn” hay “phải ký trước sprint” khiến đội giấu bất định.

## Lỗi thường gặp và cách sửa

### Gửi quá muộn rồi gọi việc đánh giá là trở ngại

**Biểu hiện:** thiết kế, mã và lời hứa với khách hàng đã chốt trước khi hỏi chuyên gia.

**Nguyên nhân / hệ quả:** coi việc xem xét là thủ tục cuối luồng; phát hiện muộn có thể buộc đội sửa kiến trúc hoặc rút lại kỳ vọng đã tạo cho khách hàng.

**Cách sửa:** đưa dấu hiệu sàng lọc vào discovery; ghi phụ thuộc lên roadmap và cho phép thay đổi phương án trước khi chi phí chìm quá lớn. Sai → Đúng: “đã hứa ngày ra mắt, chỉ chờ ký” → “mốc mục tiêu còn phụ thuộc kết luận và kiểm chứng điều kiện”.

### Ném toàn bộ tài liệu rồi yêu cầu “xem giúp mọi thứ”

**Biểu hiện:** không có quyết định cần có, không đánh dấu cái mới, dữ kiện mâu thuẫn nằm rải rác.

**Nguyên nhân / hệ quả:** nhầm độ dài hồ sơ với chất lượng đầu vào; chuyên gia mất thời gian tìm phạm vi và dễ trả lời dựa trên một giả định khác PM.

**Cách sửa:** mở bằng một bản tóm tắt, đánh số câu hỏi, liên kết bằng chứng và chỉ rõ phần chưa xác minh. Sai → Đúng: “xem giúp toàn bộ thư mục” → “Q-02 cần kết luận phạm vi pilot; kèm luồng dữ liệu và danh sách câu hỏi còn mở”.

### Coi yêu cầu chuyên môn là một đoạn chữ trên giao diện

**Biểu hiện:** thêm checkbox, câu cảnh báo hoặc liên kết là xem như đã hoàn tất, dù luồng xử lý không đổi.

**Nguyên nhân / hệ quả:** nhầm thông điệp giao diện với kiểm soát vận hành; đội tuyên bố hoàn tất nhưng hành vi gây rủi ro vẫn còn.

**Cách sửa:** hỏi mục tiêu và hành vi cần đạt, sau đó kiểm chứng hệ thống, trải nghiệm và quy trình vận hành tương ứng. Một câu cảnh báo không tự thay thế các điều kiện khác. Sai → Đúng: “đã thêm checkbox nên đóng việc” → “đối chiếu cơ chế đã thống nhất với kiểm thử hành vi và xác nhận của người phụ trách”.

### Dùng “rủi ro đã được chấp nhận” để đóng việc chưa rõ

**Biểu hiện:** không có người có thẩm quyền, không phân biệt nghĩa vụ bắt buộc và rủi ro kinh doanh còn lại.

**Nguyên nhân / hệ quả:** dùng một nhãn trạng thái để tránh câu hỏi chưa trả lời; hồ sơ không cho biết ai có thể quyết định và phần nào vẫn phải đáp ứng.

**Cách sửa:** phân loại lại yêu cầu với chuyên gia, ghi thẩm quyền và điều kiện. Không dùng việc nhận rủi ro để tự miễn nghĩa vụ áp dụng. Sai → Đúng: “PM nhận mọi rủi ro, cho mở” → “làm rõ yêu cầu bắt buộc trước, chỉ chuyển phần rủi ro còn lại đến người được phân quyền”.

### Dùng kết luận cũ cho phiên bản mới

**Biểu hiện:** đổi nhà cung cấp, thị trường, mục đích sử dụng hoặc đối tượng người dùng nhưng vẫn dẫn hồ sơ cũ.

**Nguyên nhân / hệ quả:** thiếu theo dõi thay đổi phạm vi; các giả định và bằng chứng cũ có thể không còn mô tả sản phẩm thực tế.

**Cách sửa:** quản lý bản mô tả chênh lệch và các sự kiện bắt buộc đánh giá lại. Trong thời gian chờ, không tự mở rộng ngoài phạm vi đã được xác nhận. Sai → Đúng: “P2 đã được xem nên P3 dùng nhà cung cấp mới cũng xong” → “gửi chênh lệch P3 và ghi đúng phần còn chờ đánh giá”.

### Công khai quá nhiều thông tin trong hồ sơ phối hợp

**Biểu hiện:** sao chép dữ liệu khách hàng, hợp đồng hoặc nhận định nhạy cảm vào ticket toàn công ty.

**Nguyên nhân / hệ quả:** muốn mọi người dễ tìm nhưng không kiểm tra người nhận; làm lộ thông tin ngoài nhóm cần biết và tạo thêm bản sao khó kiểm soát.

**Cách sửa:** dùng dữ liệu giả, tóm tắt cần thiết và liên kết được phân quyền. Xác nhận cách chia sẻ với người phụ trách trước khi phổ biến hồ sơ nhạy cảm. Sai → Đúng: “đính kèm toàn bộ hợp đồng vào ticket chung” → “ticket ghi việc cần làm, dẫn hồ sơ chỉ người được phép mới xem”.

## Bài thực hành

Các dữ kiện dưới đây đều giả định. Mỗi bài độc lập, không cộng gộp bằng chứng hoặc trạng thái giữa các bài; không cần tự xác định điều luật áp dụng.

### Bài 1. Chuẩn bị đầu vào có chất lượng

Đội muốn thêm tính năng xuất báo cáo cho khách hàng doanh nghiệp. PM có bốn thông tin:

- F1: bản kiểm thử giao diện v0.4 xác nhận nút xuất chỉ hiện với quản trị viên, chưa kiểm tra API tải tệp.
- F2: kỹ thuật nói “tệp có lẽ tự xóa sau một ngày”, chưa có cấu hình hay kết quả kiểm tra.
- F3: đầu mối hợp đồng xác nhận bản hợp đồng đang áp dụng có cam kết hạn chế người nhận báo cáo; tài liệu nằm trong kho phân quyền.
- F4: PM dự kiến mở xuất báo cáo cho khách hàng ở thị trường mới, nhưng chưa chốt thị trường nào.

**Đầu ra:** lập bảng bốn dòng gồm trạng thái thông tin, điều có thể và chưa thể kết luận, người cần bổ sung dữ kiện hoặc kết luận. Viết thêm một câu hỏi xem xét có phạm vi, không dùng câu chung chung “tính năng này có hợp pháp không?”.

### Bài 2. Chuyển điều kiện thành tiêu chí nghiệm thu

Với kho tài liệu pilot P3, người phụ trách đã xác nhận điều kiện: “Chỉ thành viên còn quyền mới đọc được tài liệu”. QA kiểm tra bản build-8: tài khoản có quyền đọc được; tài khoản chưa từng có quyền bị từ chối; tài khoản vừa bị thu hồi quyền vẫn tải được bằng liên kết cũ. Chưa có kết quả kiểm tra lại.

**Đầu ra:** viết một dòng điều kiện có mã, phạm vi, chủ thực hiện, bằng chứng, người xác minh và trạng thái; viết hai tiêu chí Given–When–Then bao gồm ca thu hồi quyền. Kết luận điều kiện có thể đóng chưa và hồ sơ cần cập nhật gì. Không cần đề xuất cách lập trình sửa lỗi.

### Bài 3. Đo quy trình mà không thúc ép chấp thuận

Bốn hồ sơ cùng loại có số ngày làm việc minh họa như sau. “Chờ dữ kiện” và “đánh giá sau khi đủ dữ kiện” là hai khoảng nối tiếp, không chồng lấn; không có khoảng chờ khác trong bài.

| Hồ sơ | Bị trả vì thiếu đầu vào cơ bản? | Chờ dữ kiện | Đánh giá sau khi đủ dữ kiện |
|---|---|---:|---:|
| H1 | Không | 0 | 2 |
| H2 | Có | 3 | 4 |
| H3 | Có | 6 | 3 |
| H4 | Không | 0 | 3 |

**Đầu ra:** tính tỷ lệ hồ sơ bị trả và thời gian đánh giá trung bình sau khi đủ dữ kiện. Giải thích vì sao không thể gọi toàn bộ thời gian từ lúc gửi đến lúc có phản hồi là “thời gian pháp lý xử lý”. Đề xuất hai cải tiến chuẩn bị và phối hợp có người phụ trách, không dùng tỷ lệ chấp thuận làm chỉ tiêu.

### Bài 4. Tổng hợp khi thay nhà cung cấp và muốn dùng dữ liệu thật

Bạn là PM trong tình huống công cụ nghiên cứu người dùng ở mục 9. Đội đã hoàn thành bản trình diễn dùng dữ liệu giả. Sau đó, kỹ thuật đề xuất thay nhà cung cấp để giảm độ trễ. Bộ phận bán hàng muốn cho một khách hàng tải bản ghi thật lên ngay trong buổi trình diễn tiếp theo. Hồ sơ hiện tại chỉ ghi nhận kết luận cho phương án A, không có kết luận triển khai B.

Hãy chuẩn bị:

1. Một mô tả ngắn về điều đã thay đổi so với phạm vi được xem xét.
2. Năm câu hỏi cần làm rõ cùng bên có thể cung cấp dữ kiện hoặc kết luận.
3. Hai phương án bước tiếp theo, với giới hạn về điều có thể học được.
4. Một dòng điều kiện triển khai có chủ thực hiện, bằng chứng và người xác minh.
5. Một cập nhật roadmap không khiến người đọc nhầm rằng pilot đã được phê duyệt.

Không cần tự viện dẫn một điều luật hay đưa ra kết luận pháp lý. Mục tiêu là chứng minh bạn tổ chức được quyết định trong bối cảnh thiếu thông tin.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

| Thông tin | Trạng thái và giới hạn kết luận | Người bổ sung |
|---|---|---|
| F1 | Có bằng chứng cho việc hiển thị nút ở v0.4; chưa chứng minh quyền tải tệp phía API | Kỹ thuật và QA kiểm tra đường tải ở đúng phiên bản dự kiến |
| F2 | Giả định chưa xác minh; không được dùng để hứa tệp tự xóa sau một ngày | Kỹ thuật và vận hành tìm cấu hình, hành vi thực tế và bằng chứng kiểm tra |
| F3 | Cam kết đã được đầu mối xác nhận; PM ghi nguồn tham chiếu có phân quyền, không tự diễn giải phạm vi vượt nội dung xác nhận | Đầu mối hợp đồng và chuyên gia làm rõ ảnh hưởng đến thiết kế người nhận |
| F4 | Phạm vi còn mở; chưa đủ để kết luận cho thị trường mới | PM chốt đề xuất thị trường và nhóm người dùng để chuyên gia xem xét |

Câu hỏi có thể dùng: “Với đề xuất xuất báo cáo v0.4 cho quản trị viên khách hàng doanh nghiệp, thị trường triển khai còn chưa xác định, F1 mới kiểm tra giao diện và F2 chưa xác minh. Để đánh giá điều kiện triển khai theo cam kết hạn chế người nhận trong F3, cần PM, kỹ thuật và đầu mối hợp đồng bổ sung dữ kiện gì?” Cách viết này nêu rõ phạm vi còn thiếu trước khi xin kết luận, đồng thời không biến F1 thành chứng minh bảo mật toàn bộ hệ thống.

### Bài 2

| Mã và phạm vi | Chủ thực hiện | Bằng chứng cần có | Người xác minh | Trạng thái |
|---|---|---|---|---|
| C-P3-01: chỉ thành viên còn quyền đọc tài liệu ở pilot P3 | Kỹ thuật sửa hành vi thu hồi quyền | Kết quả QA ba trạng thái tài khoản trên bản đã sửa, gồm thử lại liên kết cũ | Người phụ trách kiểm soát truy cập được chỉ định | Chưa đạt; build-8 còn ca thu hồi quyền thất bại |

- **Given** tài khoản còn quyền trên tài liệu P3, **When** yêu cầu đọc tài liệu, **Then** được đọc đúng phạm vi vai trò; bằng chứng phải ghi phiên bản và kết quả thực tế.
- **Given** tài khoản đã bị thu hồi quyền, **When** dùng lại liên kết cũ để yêu cầu tải tài liệu, **Then** yêu cầu bị từ chối theo điều kiện đã thống nhất và không trả nội dung tài liệu.

Chưa đóng điều kiện vì một ca biên thuộc chính yêu cầu còn thất bại. Gắn phát hiện build-8, chủ sửa, bản sửa dự kiến và kết quả kiểm tra lại vào hồ sơ; chưa có bằng chứng mới thì không ghi “đã khắc phục”. Ca tài khoản chưa từng có quyền cũng cần nằm trong bộ kiểm tra lại để tránh bỏ sót đường từ chối khác.

### Bài 3

- Tỷ lệ bị trả: 2/4 = **50%**. Mẫu bốn hồ sơ chỉ dùng luyện cách đọc, không đủ làm chuẩn năng suất chung.
- Thời gian đánh giá trung bình sau khi đủ dữ kiện: (2 + 4 + 3 + 3)/4 = **3 ngày làm việc**.
- Tổng thời gian trung bình gồm cả chờ dữ kiện là (2 + 7 + 9 + 3)/4 = **5,25 ngày làm việc**. Gọi toàn bộ khoảng này là thời gian chuyên gia xử lý sẽ gộp cả 9 ngày chờ bổ sung dữ kiện; bảng chưa cho biết ai gây ra khoảng chờ, nên không được quy trách nhiệm từ số tổng.

Hai cải tiến: PM kiểm tra đủ đầu vào bằng một mẫu tiếp nhận trước khi gửi; đầu mối mỗi hồ sơ duy trì danh sách câu hỏi còn mở với người cung cấp dữ kiện và mốc cập nhật đã thỏa thuận. Đối chiếu tỷ lệ bị trả cùng chất lượng hồ sơ ở vòng sau; phân tách các khoảng chờ để cải tiến cách phối hợp thay vì yêu cầu chuyên gia giảm câu hỏi hoặc ký nhanh.

### Bài 4

**Mô tả thay đổi:** thay nhà cung cấp làm thay đổi bên xử lý và có thể thay đổi luồng dữ liệu; tải bản ghi thật làm thay đổi từ trình diễn giả lập sang sử dụng dữ liệu thực của khách hàng. Cả hai đều không được tự động bao phủ bởi kết luận cho A.

**Năm câu hỏi có thể dùng:**

- Bản ghi thật có những bên tham gia nào và được tạo ra để phục vụ mục đích gì? PM phối hợp đầu mối khách hàng tìm dữ kiện cần thiết, không yêu cầu gửi nội dung bản ghi khi chưa cần.
- Nhà cung cấp mới xử lý dữ liệu theo luồng và mục đích nào? Người phụ trách nhà cung cấp và kỹ thuật chuẩn bị hồ sơ; chuyên gia liên quan đánh giá các câu hỏi chuyên môn.
- Phạm vi người dùng, thị trường và buổi trình diễn dự kiến là gì? PM xác nhận để tránh yêu cầu đánh giá một phạm vi mơ hồ.
- Cơ chế giữ, xóa, phân quyền và hỗ trợ hiện đã được xác minh đến đâu? Kỹ thuật, QA và vận hành cung cấp bằng chứng theo từng phần.
- Cần điều kiện và thẩm quyền nào trước khi dùng dữ liệu thật trong phạm vi này? Pháp lý, tuân thủ hoặc đầu mối có thẩm quyền làm rõ theo cơ cấu tổ chức.

**Hai phương án:** tiếp tục trình diễn A đúng phạm vi hiện tại và nói rõ giới hạn; hoặc chuẩn bị hồ sơ cho phương án có dữ liệu thật rồi chờ đánh giá, xác minh điều kiện và quyết định phù hợp. Không coi buổi trình diễn với một khách hàng là lý do tự bỏ qua các bước còn thiếu.

**Ví dụ một dòng điều kiện:** “C-B-01; phạm vi: hồ sơ nhà cung cấp mới cho đề xuất B; chủ thực hiện: đầu mối nhà cung cấp; bằng chứng: bộ tài liệu hiện hành và câu trả lời về mục đích xử lý được dẫn trong kho phân quyền; người xác minh: đầu mối pháp lý phụ trách; trạng thái: chờ bổ sung, chỉ đóng khi người xác minh xác nhận đủ đầu vào cho đúng bên cung cấp và phạm vi.” Sơ đồ luồng thực tế do kỹ thuật xác nhận và kiểm chứng kiểm soát là những điều kiện riêng, không tự được đóng cùng C-B-01. Hoàn tất một điều kiện đầu vào chưa phải quyết định cho triển khai B.

**Cập nhật roadmap:** “Trình diễn giả lập tiếp tục theo phạm vi A đã xác nhận. Pilot dùng dữ liệu thật đang chờ hồ sơ nhà cung cấp mới, đánh giá điều kiện áp dụng và xác minh kiểm soát; thời điểm triển khai sẽ được cập nhật sau các quyết định này.”

Một câu trả lời chưa đạt nếu chỉ ghi “xin pháp lý duyệt”, coi im lặng là chấp thuận, tự kết luận dữ liệu của một khách hàng là đủ an toàn, hoặc sửa tên hoạt động thành “demo” để tránh xem xét lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao yêu cầu bắt buộc đã được chuyên gia xác định và khuyến nghị giảm rủi ro cần được ghi khác nhau?
2. Chuyên gia đã dự buổi họp nhưng chưa xác nhận kết luận. PM có thể ghi “đã chấp thuận” không? Vì sao?
3. Nguyên mẫu dữ liệu giả được người dùng đánh giá dễ hiểu có chứng minh khả năng vận hành pilot với dữ liệu thật không?
4. Tại sao kết quả kiểm thử tốt của phiên bản cũ chưa đủ để đóng điều kiện cho phiên bản mới?
5. PM nên làm gì khi bản tóm tắt đánh giá có thông tin nhạy cảm nhưng nhóm giao hàng cần biết việc phải làm?
6. Mốc phản hồi do các bên thỏa thuận khác thời hạn pháp lý ở điểm nào? PM xử lý ra sao khi thiếu thông tin để xác định thời hạn áp dụng?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Hai loại đầu vào có cách xử lý khác nhau. Yêu cầu bắt buộc trong phạm vi được xác định cần bằng chứng đáp ứng; khuyến nghị có thể được thảo luận về phương án thay thế và tác dụng giảm rủi ro với người phụ trách. Gộp cả hai thành “ý kiến tùy chọn” hoặc “mọi thứ đều bị cấm” sẽ làm sai quyết định ưu tiên.
2. Không. Việc tham dự không cho biết người đó đã kết luận gì, cho phạm vi nào và với điều kiện nào. PM ghi “đang chờ xác nhận”, gửi tóm tắt qua quy trình nội bộ và theo dõi người cần trả lời, không lấy im lặng làm chấp thuận.
3. Không. Kết quả đó hỗ trợ giả thuyết về trải nghiệm nguyên mẫu, chưa kiểm tra luồng dữ liệu thực, nhà cung cấp và điều kiện vận hành. PM chỉ dùng nó để quyết định bước học tiếp theo trong phạm vi phù hợp.
4. Phiên bản mới có thể thay đổi cấu hình, quyền, dữ liệu hoặc bên xử lý. Cần đối chiếu phần thay đổi và người phụ trách xác nhận bằng chứng cũ còn phù hợp đến đâu; nếu không đủ, bổ sung kiểm tra đúng bản thay vì chỉ tái sử dụng ảnh kết quả.
5. Kiểm tra người cần biết và quyền truy cập với đầu mối phụ trách. Chia sẻ phần yêu cầu triển khai cần thiết qua kênh được phép, dùng dữ liệu giả khi đủ và dẫn đến hồ sơ hạn chế quyền thay vì sao chép toàn bộ nhận định hoặc hợp đồng vào ticket rộng. Cách này vẫn cho đội làm việc mà không mở rộng người nhận tùy tiện.
6. Mốc thỏa thuận là cam kết vận hành để phối hợp; thời hạn pháp lý phụ thuộc yêu cầu áp dụng được người có chuyên môn xác định. PM ghi rõ nguồn của mỗi mốc, chuyển câu hỏi thiếu dữ kiện cho đúng đầu mối và dùng quy trình chuyển cấp khi cần; không tự đặt hoặc đổi một thời hạn pháp lý để khớp lịch ra mắt.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu tên tính năng, phiên bản, môi trường, nhóm người dùng và thị trường đã xác định; phần còn mở có người tìm hiểu.
- [ ] Quyết định đang cần có được viết thành câu cụ thể, tách ngày mục tiêu kinh doanh khỏi mốc có căn cứ khác.
- [ ] Sơ đồ phản ánh bên gửi, bên nhận, loại dữ liệu và các điểm chưa xác minh; không chỉ có ảnh giao diện.
- [ ] Mỗi dữ kiện quan trọng có nguồn và phiên bản; giả định không được ghi như kết quả kiểm tra.
- [ ] Có ít nhất hai phương án với giá trị có thể học và giới hạn của từng phương án, kể cả phương án chưa triển khai.
- [ ] Kết luận ghi người đưa ra, phạm vi, điều kiện, trạng thái xác nhận và phần chưa được xem xét.
- [ ] Mỗi điều kiện cần thực hiện có chủ, bằng chứng phù hợp, người xác minh và trạng thái thực tế.
- [ ] Bằng chứng nghiệm thu bao gồm luồng bị từ chối và thay đổi trạng thái liên quan, không chỉ ca thành công.
- [ ] Người quyết định có thẩm quyền đã được xác định; không dùng việc đã gửi hồ sơ hoặc im lặng để ghi thành chấp thuận.
- [ ] Roadmap, nội dung bán hàng và hướng dẫn hỗ trợ khớp phạm vi thực tế được xác nhận, không hứa vượt bằng chứng.
- [ ] Hồ sơ nhạy cảm nằm trong nơi lưu được phép; người nhận ticket chỉ thấy phần cần thiết và có quyền xem phần được dẫn.
- [ ] Có sự kiện đánh giá lại khi đổi thị trường, dữ liệu, nhà cung cấp hoặc hành vi sản phẩm; phần chưa đủ điều kiện chưa được mở rộng.

## Kết luận

PM làm việc hiệu quả với pháp lý và tuân thủ bằng cách đưa đúng vấn đề vào đúng thời điểm, trình bày dữ kiện có nguồn, đánh dấu điều chưa biết và đề xuất các phương án thực tế. Chuyên gia đưa ra kết luận trong phạm vi chuyên môn; đội triển khai chuyển điều kiện thành hành vi, kiểm thử và quy trình; người có thẩm quyền quyết định trên hồ sơ đã được xác minh.

Điểm kết thúc không phải một dấu tích “đã hỏi”. Đó là một quyết định có phạm vi rõ, điều kiện có người chịu trách nhiệm, bằng chứng có thể truy vết và cơ chế quay lại đánh giá khi sản phẩm thay đổi. Nhờ vậy, lộ trình và việc ra mắt phản ánh cả giá trị người dùng lẫn khả năng cung cấp giá trị đó một cách có trách nhiệm.

## Tài liệu tham khảo

- [ISO 37301:2021 — Compliance management systems](https://www.iso.org/standard/75080.html): trang giới thiệu chính thức về hệ thống quản lý tuân thủ, dùng định hướng trao đổi với đầu mối tuân thủ về việc tổ chức, đánh giá và cải tiến hệ thống; không phải kết luận một tính năng đã tuân thủ.
- [ISO 37000:2021 — Governance of organizations](https://www.iso.org/standard/65036.html): trang phạm vi chính thức về quản trị tổ chức, dùng tra cứu định hướng trách nhiệm quản trị khi làm rõ ai đưa kết luận, ai thực hiện và ai quyết định theo cơ cấu thực tế.
- [NIST Privacy Framework — Frequently Asked Questions](https://www.nist.gov/privacy-framework/frequently-asked-questions): tra các mục về đối tượng sử dụng, phối hợp giữa pháp lý, kinh doanh và an ninh mạng, cùng quan hệ giữa quản lý rủi ro riêng tư và tuân thủ; khung tự nguyện này không bảo đảm tuân thủ pháp luật.

Hai liên kết ISO là trang giới thiệu và phạm vi, không phải toàn văn tiêu chuẩn miễn phí. Các nguồn trên phục vụ phương pháp quản trị và phối hợp; việc xác định văn bản pháp luật, nghĩa vụ và thời hạn cho từng sản phẩm vẫn cần chuyên gia tra cứu nguồn chính thức của đúng bối cảnh.
