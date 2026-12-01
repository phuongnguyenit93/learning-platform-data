# Thu thập phản hồi bằng phỏng vấn, quan sát và dữ liệu sử dụng

## 1. Tại sao Internal Developer Platform cần nghiên cứu người dùng liên tục?

**Internal Developer Platform (IDP)** là một **sản phẩm nội bộ** giúp developer tạo dịch vụ, yêu cầu tài nguyên, triển khai ứng dụng và vận hành theo những lộ trình chuẩn (*golden paths*). Các năng lực thường gặp gồm **service catalog, software template, self-service API, CI/CD integration, policy/guardrail và observability**. Tuy nhiên, sự tồn tại của các năng lực này chưa chứng minh người dùng đang làm việc hiệu quả.

Ví dụ, một dashboard báo rằng 90% yêu cầu tạo service qua portal đều trả về thành công. Con số đó chưa cho biết:

- Developer có tìm được đúng template phù hợp với workload không?
- Service tạo ra có chạy và deploy được hay phải sửa cấu hình bằng tay?
- Người dùng có gặp lỗi, đi hỏi chat hoặc nhờ platform engineer hỗ trợ không?
- Những người không sử dụng portal đã bỏ cuộc, bị thiếu quyền hay dùng script riêng?
- Service sau khi khởi tạo có đủ owner, cảnh báo và cơ chế vận hành theo chính sách không?

Để hiểu đầy đủ, đội platform cần kết hợp ba lăng kính:

1. **Phỏng vấn:** biết người dùng đang cố đạt kết quả gì, tại sao họ chọn cách làm hiện tại, điều gì khiến họ tin hoặc không tin nền tảng.
2. **Quan sát:** thấy trình tự thao tác thực, chuyển ngữ cảnh, vấp lỗi, yêu cầu trợ giúp và đường vòng mà người dùng có thể không nhớ hoặc không kể.
3. **Dữ liệu sử dụng:** biết điều gì xảy ra ở quy mô lớn, tần suất và thời gian của từng bước, phân phối lỗi và kết quả hoàn tất.

Không có phương pháp nào tự đủ. Phỏng vấn có thể thiếu chính xác về thời gian; quan sát có thể làm người tham gia thay đổi hành vi; số liệu telemetry có thể thể hiện một hiện tượng mà không giải thích được nguyên nhân. Kết hợp cả ba giúp chuyển phản hồi rời rạc thành **quyết định sản phẩm có bằng chứng**.

Sau bài này, người học có thể lập kế hoạch nghiên cứu cho một công việc của developer, thực hiện phỏng vấn và quan sát có cấu trúc, thiết kế event telemetry phù hợp, phân tích và đối chiếu bằng chứng, rồi biến phát hiện thành giả thuyết cải tiến có tiêu chí thành công và rào chắn an toàn.

## 2. Phản hồi không chỉ là một ý kiến hoặc phiếu hài lòng

Phản hồi có nhiều dạng, và cần phân biệt **điều người dùng nói**, **điều họ làm** và **điều hệ thống đo được**.

| Loại tín hiệu | Ví dụ | Nó giúp trả lời | Giới hạn |
| --- | --- | --- | --- |
| Ý kiến được nói ra | “Tạo service mới rất khó” | Cảm nhận, ngữ cảnh và động cơ | Dễ chịu ảnh hưởng bởi sự kiện gần nhất |
| Hành vi được quan sát | Người dùng mở năm trang để tìm cách cấp secret | Thao tác thật và điểm chuyển ngữ cảnh | Mẫu nhỏ, có thể bị tác động bởi người quan sát |
| Dữ liệu sự kiện | Nhiều phiên kết thúc sau bước chọn template | Tỷ lệ, phân phối, xu hướng, điểm bỏ dở | Không tự giải thích lý do |
| Yêu cầu hỗ trợ | Ticket “Không có quyền deploy lên staging” | Nơi cần trợ giúp và loại lỗi thường gặp | Không bao gồm người bỏ cuộc không mở ticket |
| Phản hồi sau tác vụ | “Tôi biết bước tiếp theo nhưng không biết ai đang duyệt” | Nhận định ngay sau trải nghiệm | Người trả lời có thể khác nhóm im lặng |
| Kết quả công việc | Service deploy thành công và có owner/telemetry | Giá trị đầu cuối đã tạo | Phải định nghĩa đúng mốc hoàn tất |

Người dùng nói “cần thêm một công cụ” là thông tin quan trọng nhưng là **đề xuất giải pháp**. Nghiên cứu phải đi sâu vào **Jobs-to-be-Done (JTBD)**: khi nào công việc xuất hiện, kết quả cần đạt, bối cảnh kỹ thuật, hạn chế quyền, chính sách và những bước đang cản trở.

Một mô tả JTBD có thể viết:

> **Khi** đội bắt đầu một HTTP API mới, **tôi muốn** có service chạy được trên môi trường thử nghiệm theo chuẩn tổ chức, **để** viết tính năng nghiệp vụ mà không phải tự lắp pipeline, quyền và observability.

Từ đây, câu hỏi nghiên cứu không còn là “bạn thích portal nào?” mà là **người dùng có đạt được kết quả đó không, vì sao, và điều gì cần thay đổi**.

## 3. Bắt đầu bằng câu hỏi nghiên cứu và giả thuyết rõ ràng

Trước khi chọn kỹ thuật thu thập, cần định nghĩa **quyết định sản phẩm** mà kết quả nghiên cứu sẽ hỗ trợ. Nếu không, đội platform có thể gom rất nhiều phản hồi nhưng khó biết phải làm gì.

### 3.1. Từ vấn đề chung đến câu hỏi có thể trả lời

| Vấn đề được nêu | Câu hỏi nghiên cứu hữu ích | Bằng chứng cần thu |
| --- | --- | --- |
| “Developer ít dùng golden path” | Nhóm nào đủ điều kiện nhưng không dùng, tại bước nào họ rời khỏi lộ trình và vì sao? | Phỏng vấn người không dùng, quan sát, funnel theo cohort |
| “Tạo database mất quá lâu” | Bao nhiêu thời gian chờ duyệt/cấp phát/kiểm thử kết nối? Đâu là điều kiện gây chờ? | Journey, ticket, timestamp của provisioning, phỏng vấn |
| “Catalog khó sử dụng” | Người dùng thường muốn tìm owner, docs hay runbook? Có tìm ra thông tin đúng không? | Quan sát tác vụ tìm kiếm, click/search events, độ đúng metadata |
| “Template thường lỗi” | Lỗi xuất hiện ở loại workload và phiên bản template nào; người dùng khắc phục ra sao? | Pipeline run, event lỗi, walkthrough, ticket |
| “Platform hỗ trợ quá nhiều” | Hỗ trợ lặp lại tập trung ở tác vụ nào, nguyên nhân là thiếu hướng dẫn hay thiếu năng lực self-service? | Phân loại ticket, phỏng vấn, telemetry |

Ví dụ giả thuyết ban đầu: “Người mới không dùng template chuẩn vì họ không biết chọn loại nào”. Đây là giả thuyết **cần kiểm chứng**, không phải kết luận. Dữ liệu có thể cho thấy họ biết template nhưng không có quyền tạo repository, hoặc template không đáp ứng workload.

### 3.2. Xác định đơn vị đo: một công việc đầu cuối

Với IDP, điểm kết thúc có ý nghĩa thường là **công việc đã hoàn thành và được xác minh**, không chỉ là thao tác giao diện thành công.

| Công việc | Bắt đầu | Kết thúc nên kiểm chứng |
| --- | --- | --- |
| Tạo service | Developer bắt đầu tạo service cho workload cụ thể | Service có owner, chạy/deploy được trên môi trường mục tiêu và có tín hiệu vận hành cần thiết |
| Cấp database | Người dùng gửi yêu cầu hợp lệ | Tài nguyên được cấp đúng policy và ứng dụng kiểm thử kết nối thành công |
| Deploy thay đổi | Thay đổi đủ điều kiện được đưa vào quy trình triển khai | Phiên bản mục tiêu chạy và qua bước xác minh sau deploy |
| Tìm owner khi có sự cố | Người trực bắt đầu xác định trách nhiệm dịch vụ | Tìm được owner hiện tại và đường liên hệ/runbook hợp lệ |
| Xử lý lỗi pipeline | Người dùng gặp lần chạy thất bại | Hiểu lỗi, có hành động sửa phù hợp và có kết quả chạy lại đã xác minh |

Nếu đo chỉ đến lúc API trả **accepted** hoặc repository được tạo, các phần khó nhất của hành trình có thể bị bỏ sót.

### 3.3. Lập kế hoạch nghiên cứu ngắn gọn

Một kế hoạch trước khi thu thập nên ghi:

1. **Mục tiêu quyết định:** chọn năng lực cần cải tiến hoặc loại bỏ giả thuyết nào.
2. **JTBD/công việc:** người dùng làm gì, mốc bắt đầu và hoàn tất.
3. **Nhóm mục tiêu:** vai trò, mức kinh nghiệm, loại workload, môi trường và mức rủi ro.
4. **Câu hỏi nghiên cứu:** điều chưa biết cần phỏng vấn, quan sát, telemetry trả lời.
5. **Phương pháp và mẫu:** người tham gia, kênh, dữ liệu, thời gian quan sát.
6. **Tiêu chí bằng chứng:** điều gì cho phép tin vào phát hiện, điều gì phải kiểm chứng thêm.
7. **Cách bảo vệ người tham gia:** quyền riêng tư, dữ liệu nhạy cảm, mục đích và thời hạn lưu.
8. **Đầu ra:** insight, mức tin cậy, cơ hội ưu tiên, phép thử tiếp theo.

Kế hoạch này không cần dài, nhưng nên được thống nhất trước để giảm nguy cơ chỉ chọn ví dụ ủng hộ giải pháp đội platform đã thích.

## 4. Tuyển chọn người tham gia: nghiên cứu đúng người, đúng bối cảnh

“Developer” không phải một nhóm đồng nhất. Một người mới nhận service, một người bảo trì production và một platform engineer dùng API hàng loạt có thể trải nghiệm khác hẳn dù đều biết lập trình.

### 4.1. Những chiều phân nhóm hữu ích

| Chiều | Giá trị cần cân nhắc | Vì sao quan trọng |
| --- | --- | --- |
| Mức kinh nghiệm với IDP | Chưa dùng, dùng lần đầu, quen thuộc, dùng tự động | Khác nhau về khả năng khám phá và thao tác |
| Vai trò | Developer, tech lead, SRE, security, platform | Mục tiêu, quyền và trách nhiệm khác nhau |
| Workload | HTTP API, worker, batch, streaming, dữ liệu/ML | Template, hạ tầng và policy có thể khác |
| Giai đoạn vòng đời | Khởi tạo, phát triển, phát hành, vận hành, ngừng dịch vụ | Trải nghiệm không kết thúc khi tạo repository |
| Môi trường và mức rủi ro | Sandbox, staging, production nhạy cảm | Ràng buộc quota, xét duyệt và audit khác |
| Cách dùng | Portal, CLI, API, pipeline, ticket, script riêng | Người dùng ngoài portal cũng chịu ma sát |
| Hành vi | Thành công, lỗi, bỏ dở, dùng workaround | Chỉ khảo sát người thành công sẽ lệch kết quả |

Tuyển chọn có chủ đích để **bao phủ những bối cảnh ảnh hưởng quyết định thiết kế**, không cần tạo persona cho mọi tổ hợp. Một nhóm nhỏ đủ đa dạng có thể cho thông tin khám phá sâu, nhưng không đại diện thống kê cho toàn bộ tổ chức; muốn ước lượng tỷ lệ và mức độ phổ biến phải dùng mẫu và phương pháp định lượng phù hợp.

### 4.2. Tránh các dạng thiên lệch mẫu

- **Chỉ phỏng vấn người nhiệt tình:** họ có thể đã vượt được khó khăn và biết lối đi tắt.
- **Chỉ phỏng vấn người gửi ticket:** bỏ sót người tự giải quyết và người bỏ cuộc.
- **Chỉ hỏi người sử dụng portal:** không thấy nhu cầu của nhóm dùng CLI/API hoặc từ chối sử dụng.
- **Chỉ mời người trong đội platform:** dễ đánh giá thấp khó khăn của người không có kiến thức nội bộ.
- **Chỉ hỏi người mới:** thiếu góc nhìn về tự động hóa, nâng cấp và vận hành dài hạn.
- **Chỉ chọn workload tiêu chuẩn:** có thể bỏ sót ngoại lệ hợp lệ cần lộ trình rõ ràng.

Nên ghi số người được mời, tham gia, không tham gia và những nhóm không tiếp cận được. Không coi số lượng phỏng vấn là thước đo chất lượng duy nhất; quan trọng là **chủ đề đã có bằng chứng đủ đa dạng để ảnh hưởng quyết định hay chưa**.

## 5. Phỏng vấn có cấu trúc: nghe câu chuyện công việc, không hỏi danh sách tính năng

Phỏng vấn là cách hiểu **mục đích, động cơ, bối cảnh, điểm đau và cách người dùng tự xoay xở**. Với IDP, phỏng vấn theo một sự kiện thật gần đây thường cho dữ liệu tốt hơn câu hỏi “bạn nghĩ portal cần có gì?”.

### 5.1. Chuẩn bị

Trước buổi nói chuyện, người nghiên cứu cần:

- Biết mục tiêu JTBD và nhóm người tham gia nhưng không mặc định giải pháp.
- Chuẩn bị một **discussion guide** gồm câu hỏi chính và câu đào sâu.
- Xin phép ghi chú/ghi âm theo chính sách nội bộ; nói rõ mục đích và cách dùng thông tin.
- Nếu sẽ xem pipeline/ticket/log, yêu cầu che secrets, dữ liệu khách hàng và thông tin nhạy cảm.
- Có người điều phối và người ghi chú khi có điều kiện; hạn chế để quá nhiều người quan sát làm người tham gia mất tự nhiên.
- Dành thời gian xem sự kiện thực thay vì thảo luận các tính năng tương lai.

Không cần khiến phỏng vấn giống một cuộc kiểm tra năng lực developer. Người nghiên cứu đang đánh giá trải nghiệm sản phẩm và hệ thống công việc.

### 5.2. Kịch bản phỏng vấn tham khảo

| Giai đoạn | Câu hỏi mở | Mục đích |
| --- | --- | --- |
| Bối cảnh | “Bạn thường làm gì với nền tảng? Workload nào?” | Hiểu vai trò và tần suất |
| Tình huống gần nhất | “Lần gần nhất bạn tạo service hoặc cấp tài nguyên là khi nào?” | Chọn một sự kiện thực |
| Kết quả mong muốn | “Khi bắt đầu, bạn muốn hoàn tất điều gì?” | Xác định JTBD và điểm kết thúc |
| Hành trình | “Bạn đi qua những bước nào từ đầu tới cuối?” | Dựng quy trình thực tế |
| Trở ngại | “Bước nào bạn phải dừng lại, hỏi thêm hoặc làm lại?” | Nhận diện điểm nghẽn và handoff |
| Workaround | “Bạn đã dùng script riêng, copy repo cũ hoặc nhắn ai?” | Phát hiện nhu cầu chưa được hỗ trợ |
| Kết quả | “Bạn biết công việc thành công bằng cách nào?” | Xác định tiêu chí kiểm chứng |
| Giải pháp | “Nếu sửa được một điều, điều gì làm công việc dễ hơn?” | Thu giả thuyết giải pháp sau khi hiểu vấn đề |
| Kết thúc | “Tôi hiểu thế này có đúng không? Còn điều gì quan trọng bị bỏ sót?” | Kiểm tra lại cách diễn giải |

### 5.3. Cách đào sâu mà không dẫn dắt

Khi nghe “pipeline tệ”, có thể hỏi tiếp:

1. “Lần gần nhất điều đó xảy ra là khi nào?”
2. “Thông báo lỗi ghi gì? Bạn hiểu nó như thế nào?”
3. “Bạn đã thử bước nào tiếp theo?”
4. “Có nhờ ai hỗ trợ không? Họ đã làm gì?”
5. “Bạn coi việc sửa xong khi nào?”

Tránh câu hỏi như “nếu dùng công cụ X thì đã ổn, đúng không?”. Khi người dùng đề xuất công cụ, hỏi **tình huống nào khiến họ chọn giải pháp đó và kết quả họ kỳ vọng**, rồi mới thảo luận phương án.

### 5.4. Ghi chú đúng bản chất bằng chứng

Không gộp lời kể, quan sát và nhận định của nhà nghiên cứu thành một “sự thật”.

| Trường | Ví dụ |
| --- | --- |
| Người tham gia và bối cảnh | Developer mới, lần đầu tạo API staging |
| Trích ý chính | “Tôi không biết template nào được hỗ trợ” |
| Sự kiện được kể | Dùng repository cũ để sao chép cấu hình CI |
| Điều người nghiên cứu suy luận | Khả năng khám phá và bảo trì template có thể chưa tốt |
| Bằng chứng cần đối chiếu | Event chọn template, liên kết catalog, lỗi build |
| Câu hỏi còn mở | Template có bị thiếu, khó tìm hay không phù hợp workload? |

Chỉ dùng trích dẫn đủ ngắn và cần thiết; lưu câu nói nguyên văn khi được phép, tránh viết lại ý kiến như thể là câu nói chính xác của người tham gia.

## 6. Quan sát tác vụ: nhìn người dùng tương tác với hệ thống thật

Quan sát (*shadowing/contextual inquiry/usability testing*) giúp phát hiện những bước người dùng xem là “đương nhiên” nên không nhắc tới khi phỏng vấn: copy lệnh từ chat, sửa file cấu hình không có trong tài liệu, tìm secret sai vị trí, chờ quyền mà không biết ai duyệt.

### 6.1. Ba hình thức quan sát

| Hình thức | Cách tổ chức | Dùng khi nào |
| --- | --- | --- |
| **Quan sát trong công việc thực (shadowing)** | Người tham gia làm công việc như thường ngày; người nghiên cứu ghi nhận bối cảnh và câu hỏi sau thao tác | Cần hiểu quy trình thực, công cụ ngoài IDP, handoff |
| **Khảo sát thao tác theo ngữ cảnh** | Người dùng trình diễn sự kiện gần đây và giải thích lựa chọn | Không tiện quan sát live hoặc công việc hiếm |
| **Kiểm thử khả dụng theo tác vụ** | Cho tình huống và mục tiêu, yêu cầu người dùng thực hiện bằng phiên bản hiện tại/prototype | Cần biết người mới tự khám phá và hoàn tất được không |

Trong kiểm thử, nên mô tả **mục tiêu** như “tạo một HTTP API deploy được ở staging” thay vì hướng dẫn “bấm nút Create Service ở góc phải”. Nếu người nghiên cứu chỉ đường, kết quả dễ đánh giá quá cao khả năng tự phục vụ.

### 6.2. Quy trình quan sát từng bước

1. **Đặt nhiệm vụ và giới hạn:** mục tiêu, quyền hiện có, môi trường thử nghiệm, các thao tác được phép.
2. **Nêu nguyên tắc an toàn:** không yêu cầu chia sẻ mật khẩu/token; che dữ liệu khách hàng và những màn hình nhạy cảm.
3. **Quan sát hành động:** ghi các bước, thời điểm, trang/công cụ, điểm nhầm lẫn, lỗi và các lần chuyển ngữ cảnh.
4. **Chỉ hỏi ngắn khi cần:** “Bạn đang tìm gì?”; tránh giải thích hộ hoặc dẫn dắt trong lúc đo.
5. **Để người dùng tự xử lý:** ghi lúc họ dùng tài liệu, hỏi trợ giúp, bỏ dở hoặc dùng workaround.
6. **Phỏng vấn ngắn sau tác vụ:** hỏi quyết định chưa rõ, cảm giác tin tưởng và những bước họ cho là bất thường.
7. **Đánh dấu tác động của người quan sát:** nơi được người điều phối trợ giúp, không tính tác vụ đó là hoàn thành độc lập.

Có thể mời người dùng “nghĩ thành tiếng” (*think-aloud*) để hiểu các quyết định, nhưng điều này có thể làm thay đổi tốc độ và cách thao tác; ghi nhận rõ điều kiện đo, đặc biệt khi so sánh thời lượng.

### 6.3. Bảng ghi nhận khi quan sát

Ví dụ minh họa tình huống tạo service:

| Mốc/hoạt động | Điều người dùng làm | Tín hiệu quan sát | Câu hỏi cần theo |
| --- | --- | --- | --- |
| Tìm điểm bắt đầu | Mở wiki rồi tìm từ khóa “new API” | Không nhận ra catalog có template | Có vấn đề discoverability? |
| Chọn template | Đọc hai template có tên gần giống | Không biết cái nào còn hỗ trợ | Owner/phiên bản template có rõ? |
| Chạy tạo repo | Form báo thiếu quyền | Chuyển sang nhắn chat | Lỗi có hướng khắc phục hoặc owner không? |
| Chạy pipeline | Build thành công, deploy thất bại | Dò nhiều log không có liên kết | Pipeline có trả lỗi đủ ngữ cảnh? |
| Hoàn tất | Repo có rồi nhưng chưa có staging endpoint | Người dùng nói “tạm xong” | Định nghĩa hoàn tất có bị lệch? |

**Quan sát khác diễn giải:** “người dùng chuyển sang chat” là hành vi; “do portal không hữu ích” là diễn giải cần kiểm chứng. Bảng giúp tránh biến giả thuyết thành kết luận quá sớm.

### 6.4. Đo trong quan sát

Một phiên quan sát có thể ghi:

- **Tỷ lệ hoàn thành tác vụ độc lập**, hoàn thành có hỗ trợ, thất bại hoặc bỏ dở.
- **Thời gian từ đầu đến kết quả đã xác minh**, kèm mô tả các khoảng chờ không kiểm soát được.
- **Số lần chuyển ngữ cảnh**, lặp thao tác, lỗi, xin quyền và tìm hỗ trợ.
- **Mức dễ tìm điểm vào**, tính rõ ràng của trạng thái và độ tin tưởng của người tham gia.
- **Điều kiện thử nghiệm**, mức kinh nghiệm, workaround được cho phép và tác động của người quan sát.

Một vài phiên quan sát cho **chiều sâu hiểu vấn đề**, chưa đủ để suy ra tỷ lệ lỗi của toàn công ty. Dùng telemetry để biết vấn đề phổ biến đến mức nào.

## 7. Dữ liệu sử dụng: đo hành trình thay vì đếm lượt nhấp

**Product analytics** của IDP nên phản ánh những công việc cần hoàn thành. Không nên chỉ đo số lần mở portal, số lượt tạo repository hoặc số request API. Chúng là **chỉ số hoạt động**; giá trị của nền tảng xuất hiện khi developer đạt được kết quả với mức tự chủ, thời gian, độ tin cậy và an toàn phù hợp.

### 7.1. Thiết kế chuỗi sự kiện gắn với công việc

Với JTBD “tạo HTTP API mới trên staging”, có thể instrument hành trình:

~~~mermaid
flowchart TD
    A[Job bắt đầu: người dùng muốn tạo HTTP API] --> B[Khám phá và chọn template]
    B --> C[Đăng ký service và owner]
    C --> D[Khởi tạo repository và pipeline]
    D --> E[Chạy build, test và policy checks]
    E --> F[Deploy lên staging]
    F --> G[Xác minh endpoint và telemetry]
    G --> H[Job hoàn tất]
    B --> X[Chờ / bỏ dở / chuyển ra ngoài lộ trình]
    C --> X
    D --> X
    E --> X
    F --> X
    F --> Y[Phát hiện lỗi và thử lại]
    Y --> E
~~~

Mỗi bước cần sự kiện **bắt đầu**, **kết thúc/thay đổi trạng thái**, và **lý do lỗi/chờ** khi có. Không nhất thiết phải tạo một event cho mọi click; chỉ instrument những mốc cần cho câu hỏi nghiên cứu và vận hành.

| Sự kiện mẫu | Ý nghĩa | Kiểm tra quan trọng |
| --- | --- | --- |
| **service_creation_started** | Công việc tạo service bắt đầu | Có phát sinh từ portal, CLI hay API? |
| **template_selected** | Người dùng chọn mẫu cụ thể | Template/version nào, phù hợp workload nào? |
| **repository_created** | Mã nguồn đã khởi tạo | Có service ID và owner không? |
| **pipeline_validation_failed** | Kiểm tra build/test/policy không đạt | Mã lỗi nào, bước nào, có thể tự khắc phục không? |
| **deployment_started** | Deploy vào môi trường mục tiêu được khởi động | Ai/đâu chịu trách nhiệm, có quyền đúng không? |
| **deployment_verified** | Workload chạy và qua kiểm tra đầu cuối | Không chỉ dựa vào HTTP 202 hay trạng thái “submitted” |
| **service_creation_completed** | Công việc đã hoàn tất theo định nghĩa chung | Đã có owner và tín hiệu vận hành bắt buộc chưa? |
| **service_creation_abandoned** | Người dùng hủy hoặc bỏ quy trình | Có lý do xác định hay chỉ suy ra do hết thời gian? |

**Lưu ý:** Một dịch vụ có thể được khởi tạo qua API mà không hề mở portal. Để nghiên cứu adoption toàn nền tảng, nên kết hợp dấu vết từ portal, CLI, API, CI/CD và hệ thống cấp phát. Nếu chỉ instrument portal, những luồng khác sẽ “biến mất” khỏi báo cáo.

### 7.2. Thiết kế mô hình dữ liệu sự kiện

Một event telemetry minh họa:

~~~json
{
  "event_id": "evt-7821",
  "event_type": "deployment_verified",
  "occurred_at": "2026-11-17T03:12:00Z",
  "case_id": "job-291",
  "service_id": "billing-api",
  "workload_type": "http-api",
  "environment": "staging",
  "entry_channel": "portal",
  "template_id": "http-service",
  "template_version": "2.3.0",
  "developer_segment": "first-time-user",
  "outcome": "success",
  "error_code": null,
  "correlation_id": "trace-3d11",
  "schema_version": 1
}
~~~

Đây là **ví dụ schema để học**, không phải định dạng API/telemetry bắt buộc của IDP.

Các trường quan trọng:

- **event_id:** nhận diện sự kiện duy nhất để xử lý trùng.
- **case_id / job_id:** nối tất cả bước của **một công việc người dùng**, xuyên qua nhiều request.
- **occurred_at:** thời điểm xảy ra, nhất quán múi giờ; phân biệt thời điểm event được nhận vào kho.
- **event_type / outcome / error_code:** mô tả trạng thái và lý do có quy ước rõ.
- **service_id, workload_type, environment:** phân nhóm tác vụ theo ngữ cảnh.
- **entry_channel / template_version:** hiểu người dùng tới từ đâu và có gặp vấn đề ở phiên bản nào.
- **schema_version:** hỗ trợ khi event contract thay đổi.

Không đưa token, private key, secret, nội dung cấu hình nhạy cảm, mã nguồn hay dữ liệu khách hàng vào telemetry. Nếu cần phân tích nhóm người dùng, ưu tiên **nhãn nhóm hoặc định danh giả danh có quyền quản lý**, không xây bộ theo dõi hiệu suất cá nhân.

### 7.3. Chất lượng dữ liệu quan trọng hơn dashboard đẹp

Một báo cáo chính xác cần:

1. **Sự kiện có định nghĩa ổn định:** “completed” của portal có cùng nghĩa với “completed” của API không?
2. **Nối được các hệ thống:** cùng case ID đi qua template, CI/CD, provisioning và bước xác minh.
3. **Phân biệt retry với case mới:** một người deploy ba lần không được tự động tính là ba công việc.
4. **Ghi nhận cả thất bại/bỏ dở:** chỉ gửi success event sẽ thổi phồng tỷ lệ hoàn thành.
5. **Xử lý event trùng, đến muộn, thiếu hoặc sai thứ tự:** có kiểm tra và tái xử lý dữ liệu.
6. **Tách công việc đang mở:** chưa hoàn tất không đồng nghĩa lỗi hoặc bỏ dở.
7. **Kiểm tra quyền truy cập và thời hạn lưu:** dữ liệu nghiên cứu là dữ liệu sử dụng nội bộ có giới hạn.
8. **So khớp với nguồn vận hành:** số deploy được xác minh nên phù hợp về bản chất với pipeline/service inventory.

Ví dụ, khi browser bị đóng giữa hành trình, thiếu sự kiện “abandoned” không chứng minh người dùng hoàn tất ở kênh khác. Cần quy tắc timeout có đánh dấu **suy luận**, hoặc liên kết tiếp với API/CI/CD trước khi phân loại.

## 8. Xây chỉ số trả lời đúng câu hỏi nghiên cứu

Với IDP, nên kết hợp **kết quả tác vụ**, **trải nghiệm**, **mức sử dụng đúng nhóm** và **guardrail**.

| Câu hỏi nghiên cứu | Chỉ số gợi ý | Cách diễn giải |
| --- | --- | --- |
| Người dùng có làm xong không? | Task completion rate, first-pass success | “Hoàn tất” phải là kết quả sử dụng được |
| Người dùng tự làm đến đâu? | Self-service completion rate, số lần cần trợ giúp | Định nghĩa rõ thế nào là “can thiệp thủ công” |
| Công việc mất bao lâu? | P50/P90 end-to-end lead time | Đo cả chờ người, chờ hệ thống và xác minh |
| Bước nào thường bị bỏ dở? | Funnel theo event và cohort | Một bước rơi nhiều chưa tự chỉ ra nguyên nhân |
| Lỗi nào thường lặp? | Tỷ lệ case gặp mã lỗi, số retry/case | Phân biệt lỗi theo request và theo công việc |
| Nhóm nào chưa được phục vụ tốt? | Outcome theo mức kinh nghiệm, workload, entry channel | Mức độ khó và policy phải được kiểm soát khi so sánh |
| Lộ trình chuẩn có được chọn không? | Tỷ lệ **eligible** case dùng golden path | Không ép ngoại lệ vào mẫu số |
| Platform có giảm gánh nặng? | Ticket/100 tác vụ hợp lệ, thời gian hỗ trợ thủ công | Đo cả công việc chuyển sang SRE/security |
| Có duy trì an toàn? | Policy violation, resource orphan, deployment failure | Phải đánh giá cùng chỉ số tốc độ |
| Người dùng cảm thấy thế nào? | Điểm dễ hoàn tất tác vụ, nhận định sau tác vụ | Kết hợp với hành vi và tỷ lệ phản hồi |

**Task completion rate** có thể định nghĩa:

\[
\text{Completion rate} =
\frac{\text{số case hoàn tất theo tiêu chí đã thống nhất}}
{\text{số case bắt đầu hợp lệ trong cohort và cửa sổ quan sát}}
\]

Ví dụ: trong 40 công việc đủ điều kiện đã kết thúc hoặc đến hạn đánh giá, có 30 thành công, 6 thất bại và 4 bỏ dở. Completion rate = 30/40 = **75%**, nếu 40 case đều là mẫu số hợp lệ theo quy tắc đã công bố. Nếu một số case vẫn đang chạy, phải xử lý riêng thay vì mặc định chúng thất bại.

**Self-service completion rate** = số case đạt kết quả mà không cần can thiệp thủ công ngoài quy trình được định nghĩa / số case đủ điều kiện self-service theo cùng cách chọn mẫu.

Tỷ lệ đăng nhập portal, số lượt tạo repository, số API call là chỉ số sử dụng hoặc vận hành; chúng không thay thế **kết quả của công việc**.

### 8.1. Funnel phải nối cùng một case

Giả sử dữ liệu 40 case:

| Mốc | Số case đạt mốc | Tỷ lệ trên case bắt đầu |
| --- | ---: | ---: |
| Bắt đầu tạo service | 40 | 100% |
| Chọn template | 38 | 95% |
| Repository được tạo | 36 | 90% |
| Deploy staging thành công | 32 | 80% |
| Xác minh service đủ điều kiện hoàn tất | 30 | 75% |

Bảng **giả định** chỉ mô tả tiến triển của cùng cohort. Hai case tạo được repository nhưng không xác minh deployment thành công có thể đang chờ, thất bại hoặc bỏ dở: cần dữ liệu bổ sung để phân loại. Cũng phải xét những case sử dụng đường CLI/API mà không qua trang chọn template của portal.

Mỗi bước của funnel nên có **định nghĩa điểm vào, cách chọn case, thời hạn tính chuyển đổi và cách xử lý nhánh thay thế**. Nếu không, thay đổi giao diện có thể làm số liệu tăng/giảm chỉ vì event được phát ở nơi khác.

### 8.2. Phân nhóm và đừng để số trung bình che khuất vấn đề

Một golden path có thể có P50 deploy đầu tiên là 20 phút nhưng P90 là 4 giờ vì nhóm mới phải chờ quyền. Thay vì báo duy nhất “trung bình 45 phút”, tách theo:

- Người dùng mới/lặp lại, đội và loại workload phù hợp.
- Production/staging hoặc policy khác nhau.
- Template/version, portal/CLI/API, lần đầu hoặc tác vụ định kỳ.
- Case thành công, thất bại, bỏ dở, đang mở và cần trợ giúp.

Không dùng kết quả theo nhóm nhỏ để gắn nhãn năng lực cá nhân. Mục tiêu là nhận diện **các điều kiện sản phẩm tạo ma sát**, không xếp hạng nhân viên.

### 8.3. Ví dụ truy vấn để kiểm tra event theo case

Giả sử có bảng **events đã chuẩn hóa** với các cột **case_id, event_type, occurred_at**, trong đó một case có thể phát nhiều event cùng loại và các luồng đều dùng cùng case ID. Truy vấn PostgreSQL minh họa đếm số case có event bắt đầu và event hoàn tất, bắt đầu trong một khoảng thời gian:

~~~sql
WITH started_cases AS (
    SELECT
        case_id,
        MIN(occurred_at) AS started_at
    FROM idp_events
    WHERE event_type = 'service_creation_started'
    GROUP BY case_id
),
eligible_cases AS (
    SELECT case_id, started_at
    FROM started_cases
    WHERE started_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
),
completed_cases AS (
    SELECT DISTINCT
        e.case_id
    FROM idp_events AS e
    JOIN eligible_cases AS c ON c.case_id = e.case_id
    WHERE e.event_type = 'service_creation_completed'
      AND e.occurred_at >= c.started_at
      AND e.occurred_at < c.started_at + INTERVAL '14 days'
)
SELECT
    COUNT(*) AS started_cases,
    COUNT(done.case_id) AS completed_cases,
    ROUND(
        100.0 * COUNT(done.case_id) / NULLIF(COUNT(*), 0),
        1
    ) AS completion_percent
FROM eligible_cases AS started
LEFT JOIN completed_cases AS done ON done.case_id = started.case_id;
~~~

**Giả định và giới hạn:** truy vấn sử dụng event hoàn tất có ý nghĩa đúng với JTBD, cửa sổ chuyển đổi 14 ngày và dữ liệu đã qua xử lý trùng/đến muộn. Nó chưa tự lọc case không hợp lệ, môi trường, ngoại lệ, hủy hay workflow đang mở; tỷ lệ thực tế cần các điều kiện đó theo **measurement plan**. Nếu thời điểm báo cáo chưa đủ 14 ngày cho case mới nhất, các case sẽ bị **right-censored** và việc so sánh tỷ lệ có thể sai. Ví dụ mang tính học thuật, không nên chạy trực tiếp trên dữ liệu tổ chức khi chưa xác nhận schema.

## 9. Thu thập phản hồi ngay trong trải nghiệm sử dụng

Ngoài phỏng vấn định kỳ, IDP có thể thu phản hồi **đúng thời điểm hoàn thành hoặc gặp trở ngại**. Điều này giúp nhớ chính xác hơn và liên kết lời kể với một tác vụ cụ thể.

### 9.1. Những điểm kích hoạt phù hợp

- Sau khi hoàn tất tạo service, cấp tài nguyên hoặc deploy: hỏi tác vụ có đạt mục tiêu và bước nào khó nhất.
- Sau lỗi mà người dùng đã thử tự khắc phục: hỏi thông báo có hướng dẫn đúng hành động tiếp theo không.
- Khi người dùng chủ động bỏ tác vụ: cho phép nêu lý do bằng vài lựa chọn và ghi chú tùy ý.
- Sau khi đóng ticket hỗ trợ: hỏi người dùng có thực sự làm tiếp được hay chỉ hết lỗi trước mắt.
- Trong pilot golden path mới: cho phép gửi nhận xét có gắn template/version/workload và case ID.

Không hiển thị biểu mẫu dài sau mọi thao tác. Một câu hỏi đơn giản theo ngữ cảnh và trường “có điều gì khiến bạn không hoàn tất?” thường có tác dụng hơn khảo sát dày đặc.

### 9.2. Câu hỏi ngắn sau tác vụ

| Khi nào hỏi? | Câu hỏi | Dữ liệu bổ sung |
| --- | --- | --- |
| Thành công | “Bạn có hoàn tất mục tiêu mà không cần nhờ người khác không?” | Có/không và loại hỗ trợ |
| Thành công | “Bước nào tốn công nhất?” | Bước, lý do tự do |
| Thất bại | “Thông báo lỗi có giúp bạn biết cần làm gì tiếp không?” | Mức rõ ràng, link lỗi |
| Bỏ dở | “Điều chính khiến bạn dừng lại?” | Thiếu quyền, thiếu thông tin, sai workload, lỗi, thay đổi ưu tiên, khác |
| Khám phá catalog | “Bạn có tìm thấy thông tin đang tìm không?” | Loại thông tin và đường truy cập |

Lưu ý **selection bias**: người trả lời khảo sát thường là người đặc biệt hài lòng hoặc bất mãn. Luôn đi kèm tỷ lệ phản hồi, phân bố người được hỏi và dữ liệu hành vi của toàn bộ cohort, không coi nhận xét từ vài cá nhân là tỷ lệ của cả tổ chức.

### 9.3. Kênh hỗ trợ là nguồn khám phá, không phải toàn bộ người dùng

Ticket, chat hỗ trợ và buổi office hours có thể bộc lộ lỗi lặp lại, thiếu tài liệu, mâu thuẫn quyền hoặc lộ trình không phù hợp. Có thể gắn nhãn theo:

- JTBD/tác vụ, service/workload, môi trường và kênh.
- Bước gặp khó: khám phá, template, quyền, cấp phát, deploy, quan sát, ngừng dịch vụ.
- Nguyên nhân sau xác minh: metadata, hướng dẫn, chính sách, capacity, lỗi kỹ thuật, ownership.
- Trạng thái kết quả: khắc phục, workaround, chuyển nhóm, bỏ dở.
- Khả năng tự phục vụ: có thể tự xử lý bằng tài liệu, cần sửa sản phẩm hay cần ngoại lệ.

Không tự động coi **ít ticket** là sản phẩm tốt: đôi khi người dùng không biết gửi ở đâu hoặc đã bỏ cuộc. Phải xem thêm số task, completion rate và quan sát hành vi.

## 10. Đối chiếu ba nguồn bằng chứng để tìm ra nhu cầu thật

**Triangulation** là việc kiểm tra cùng một câu hỏi từ nhiều nguồn hoặc phương pháp độc lập. Đây là phần quan trọng nhất của nghiên cứu người dùng IDP: nó giúp phân biệt vấn đề phổ biến, cảm nhận chủ quan và giới hạn của dữ liệu đo.

### 10.1. Ví dụ phát hiện cần đối chiếu

Giả sử đội platform đang tìm hiểu lý do developer không hoàn thành lộ trình tạo service.

| Nguồn | Phát hiện minh họa | Cách diễn giải thận trọng |
| --- | --- | --- |
| Phỏng vấn | Người mới nói “Tôi không biết dùng template nào” | Có thể là discoverability hoặc cách giải thích phạm vi template |
| Quan sát | Họ thử hai template, quay về repository cũ và sửa file bằng tay | Có hành vi chuyển lộ trình; lý do có thể là template không phù hợp |
| Telemetry | Funnel giảm mạnh từ chọn template sang tạo repo thành công | Có điểm rơi ở bước khởi tạo; chưa biết là lỗi quyền, schema hay khó hiểu |
| Ticket | Một số yêu cầu nói thiếu quyền tạo repository | Quyền có thể là một nguyên nhân góp phần |
| Đối chiếu tiếp | Event cho thấy lỗi quyền tập trung ở người mới, còn người dùng lâu năm vướng version template | Có ít nhất hai vấn đề khác nhau, không nên giải bằng một hướng dẫn chung |

Một phát hiện tốt thường gồm ba lớp:

1. **Bằng chứng:** điều đã quan sát hoặc đo; nêu rõ nguồn, cohort và giới hạn.
2. **Giải thích giả định:** cơ chế nào có thể gây ra hiện tượng.
3. **Hành động kiểm chứng:** phân tích hoặc thử nghiệm nào xác nhận/bác bỏ cơ chế đó.

### 10.2. Khi các nguồn có vẻ mâu thuẫn

Nếu người dùng phỏng vấn nói “không ai dùng catalog” nhưng telemetry ghi nhiều lượt mở, cần kiểm tra:

- Họ có dùng catalog để **hoàn tất công việc** hay chỉ mở rồi rời đi?
- Log đang đếm **page view**, người dùng duy nhất hay case?
- Các lượt mở có thể do automation, tải lại trang hoặc điều hướng bắt buộc?
- Nhóm được phỏng vấn có phải nhóm dùng thường xuyên trong dữ liệu không?
- “Dùng” trong lời kể nghĩa là **tin cậy và giải quyết được vấn đề**, khác với chỉ truy cập?

Không chọn dữ liệu định lượng vì trông khách quan hơn, cũng không mặc nhiên chọn lời kể vì nghe thuyết phục. Phải kiểm tra **định nghĩa, độ tin cậy, phạm vi và cơ chế đo** của từng nguồn.

### 10.3. Phân biệt tương quan với nguyên nhân

Ví dụ, sau khi triển khai portal mới, thời gian deploy giảm. Điều đó **chưa đủ** để quy toàn bộ cải thiện cho portal: cùng thời điểm tổ chức có thể mở rộng runner, chỉnh policy hoặc thay đổi workload. Các cách củng cố suy luận:

- So sánh nhóm dùng tính năng mới với nhóm đủ điều kiện nhưng chưa dùng, khi có thể và phù hợp.
- Xem xu hướng trước/sau theo cùng định nghĩa và nhóm công việc.
- Ghi các thay đổi đồng thời: người trực, capacity, template, quyền, chính sách.
- Đọc case thành công và thất bại để xem cơ chế cải thiện có phù hợp giả thuyết.
- Dùng thử nghiệm có nhóm đối chứng khi thực tế vận hành và đạo đức cho phép.

Nếu không đủ dữ liệu để chứng minh nguyên nhân, báo **mối liên hệ quan sát được** và giới hạn kết luận thay vì gán chắc chắn cho một sản phẩm.

## 11. Tổng hợp phát hiện thành insight và cơ hội sản phẩm

Sau các buổi nghiên cứu, đội platform không nên chuyển nguyên văn mọi lời phàn nàn thành backlog. Cần tổng hợp các ghi nhận, phân nhóm theo công việc, kiểm chứng mức ảnh hưởng rồi xác định **cơ hội giải quyết vấn đề**.

### 11.1. Quy trình tổng hợp có thể lặp lại

1. **Chuẩn hóa ghi chú:** gắn mã người tham gia, cohort, JTBD, thời điểm, nguồn và phạm vi được phép chia sẻ.
2. **Đánh dấu đoạn có ý nghĩa:** thời gian chờ, lỗi, hành vi tự cứu, chuyển ngữ cảnh, thiếu quyền, vấn đề tìm kiếm, rào cản policy.
3. **Gom theo chủ đề:** ví dụ “không biết owner”, “không chọn được template”, “API báo xong nhưng chưa dùng được”.
4. **Kiểm tra sự khác biệt nhóm:** vấn đề chỉ xảy ra với người mới, hay cả người có kinh nghiệm; staging khác production thế nào?
5. **Đối chiếu telemetry và ticket:** sự kiện này thường gặp đến đâu, ở bước nào, kéo dài bao lâu?
6. **Tách quan sát khỏi giả thuyết:** nguyên nhân đã xác minh hay mới suy đoán?
7. **Viết insight có giá trị hành động:** nêu rõ người dùng, hoàn cảnh, hậu quả và bằng chứng.
8. **Liên kết đến cơ hội và phép thử:** không chọn tool trước khi hiểu năng lực cần thiết.

Một câu insight có cấu trúc:

> **Đối với** [nhóm người dùng], **khi** [bối cảnh], họ **gặp trở ngại** [hiện tượng có bằng chứng], khiến [tác động công việc]. **Chúng tôi tin rằng** [nguyên nhân cần kiểm chứng]; **tiếp theo sẽ** [thử nghiệm/phân tích].

### 11.2. Mẫu thẻ phát hiện

~~~yaml
insight_id: onboarding-template-selection
segment: "Developer tạo HTTP API lần đầu"
job: "Tạo service staging có thể deploy theo chuẩn"
observation: >
  Người dùng mất nhiều bước tìm template, một số chuyển sang
  sao chép repository cũ trước khi khởi tạo thành công.
supporting_evidence:
  - "Phỏng vấn theo sự kiện từ nhóm dùng lần đầu"
  - "Quan sát tác vụ chọn template và tạo repository"
  - "Funnel theo template, version và mã lỗi"
open_questions:
  - "Bước rơi do khó chọn template hay do thiếu quyền?"
  - "Loại workload nào chưa được template hỗ trợ?"
candidate_opportunities:
  - "Mô tả rõ phạm vi và owner của mỗi template"
  - "Kiểm tra quyền trước khi người dùng vào workflow"
confidence: "Chưa đủ: cần đối chiếu theo cohort"
next_validation: "Quan sát và phân tích thêm case ở từng nhánh lỗi"
~~~

Đây là **mẫu nghiên cứu minh họa**, không phải schema hệ thống hiện có. Trường **confidence** nên dựa trên độ phong phú của bằng chứng, chất lượng thu thập và mức nhất quán, thay vì đặt điểm chính xác giả tạo cho một vài cuộc phỏng vấn.

### 11.3. Ưu tiên cơ hội dựa trên giá trị, không dựa trên ai phát biểu mạnh nhất

| Yếu tố | Câu hỏi đánh giá |
| --- | --- |
| **Tác động đến công việc** | Vấn đề gây bỏ dở, chờ lâu, lỗi hay rủi ro nghiêm trọng thế nào? |
| **Độ phủ** | Có bao nhiêu người/tác vụ gặp, trong các cohort nào? |
| **Tần suất** | Công việc xảy ra hàng ngày hay hiếm nhưng thiết yếu? |
| **Độ tin cậy** | Có quan sát và dữ liệu độc lập hỗ trợ không? |
| **Khả năng giải quyết** | Có năng lực dùng lại hoặc thay đổi quy trình khả thi không? |
| **Chi phí và vận hành** | Cần tích hợp, bảo trì, người trực và hỗ trợ ra sao? |
| **Ràng buộc bắt buộc** | Yêu cầu bảo mật, pháp lý, policy có tạo điều kiện tối thiểu không thể bỏ qua? |

Không dùng một công thức điểm để gạt bỏ lỗi bảo mật nghiêm trọng chỉ vì xuất hiện ít. Với cơ hội còn ít bằng chứng, **ưu tiên một nghiên cứu nhỏ tiếp theo** có thể phù hợp hơn việc lập kế hoạch phát triển sản phẩm lớn.

## 12. Chuyển phản hồi thành thử nghiệm cải tiến IDP

Giả sử bằng chứng cho thấy nhóm mới phải hỏi đội platform để biết secret nên cấu hình thế nào. Có ít nhất ba phương án:

1. Sửa hướng dẫn và thông báo lỗi đúng nơi người dùng gặp vướng mắc.
2. Cập nhật software template để tạo sẵn secret reference và validation trong phạm vi quyền cho phép.
3. Xây workflow self-service tích hợp catalog, policy và secrets manager.

Mỗi phương án đều có thể hữu ích ở mức khác nhau. Không nên chọn phương án lớn nhất trước khi biết phần ma sát thực sự nằm ở đâu.

### 12.1. Viết giả thuyết thử nghiệm

Mẫu:

> Nếu [thay đổi cụ thể] cho [cohort đủ điều kiện], thì [kết quả người dùng] sẽ cải thiện, vì [cơ chế được suy ra từ bằng chứng], trong khi [chỉ số guardrail] vẫn đạt yêu cầu.

Ví dụ:

> Nếu bổ sung kiểm tra quyền và hướng dẫn khắc phục ngay khi người dùng chọn template, tỷ lệ tạo repository thành công ở lần đầu của nhóm mới sẽ tăng, vì họ biết trước điều kiện và cách sửa lỗi; không tăng số quyền cấp sai hoặc yêu cầu hỗ trợ phải chuyển nhóm.

### 12.2. Định nghĩa phép đo trước khi phát hành

| Thành phần thử nghiệm | Ví dụ |
| --- | --- |
| Đối tượng | Developer lần đầu tạo HTTP API trên staging |
| Baseline | Tỷ lệ hoàn tất tạo service, P50/P90 thời gian đến deploy được xác minh |
| Can thiệp | Kiểm tra quyền sớm, mô tả template, hướng dẫn lỗi trong workflow |
| Chỉ số chính | Tỷ lệ tạo và triển khai service thành công độc lập |
| Chỉ số phụ | Số lần bỏ dở, số lần tìm hỗ trợ, thời gian tìm template |
| Guardrail | Quyền sai, policy violation, service không có owner/cảnh báo |
| Bằng chứng định tính | Quan sát nhóm mới sau khi thử; phỏng vấn lý do còn vướng |
| Tiêu chí quyết định | Có cải thiện phù hợp mục tiêu mà không làm tăng rủi ro và chi phí hỗ trợ? |

Có thể thử trên một nhóm nhỏ hoặc lần lượt mở rộng. Khi so sánh trước/sau, giữ cùng định nghĩa công việc, loại workload và giai đoạn quan sát; ghi nhận các thay đổi xảy ra đồng thời. Nếu mẫu ít hoặc không có đối chứng, kết luận nên hạn chế tương ứng.

### 12.3. Khép vòng phản hồi với người dùng

Một sản phẩm nội bộ đáng tin cần cho người dùng thấy phản hồi được sử dụng ra sao. Có thể công bố ngắn gọn:

- **Chúng tôi đã nghe:** nhóm mới khó xác định template được hỗ trợ.
- **Chúng tôi quan sát/đo:** các case bỏ dở sau bước chọn và nhiều lỗi quyền ở lần đầu.
- **Chúng tôi đang thử:** mô tả phạm vi template, kiểm tra quyền sớm và liên kết hướng dẫn.
- **Chúng tôi sẽ đo:** completion rate, số yêu cầu hỗ trợ, lỗi quyền và policy.
- **Chúng tôi cần kiểm chứng tiếp:** mức độ phù hợp của template với các workload đặc thù.

Không công bố tên người phản hồi khi không cần thiết, và không hứa phát triển mọi tính năng được đề xuất. Khép vòng phản hồi là giải thích **điều đã hiểu, quyết định và căn cứ**, kể cả khi quyết định là không bổ sung công cụ.

## 13. Tình huống xuyên suốt: cải thiện hành trình tạo service đầu tiên

Phần này dùng **số liệu giả định để minh họa phương pháp**; không phải số liệu của Rental App hoặc bất kỳ hệ thống cụ thể nào.

### 13.1. Vấn đề ban đầu

Nhóm platform nghe nhận xét “portal tạo service khó dùng”, trong khi dashboard ghi lượng repository được tạo khá cao. Product team muốn biết có cần thiết kế lại portal hay nên cải thiện phần khác.

**Câu hỏi nghiên cứu:** “Developer mới có thể tạo và deploy một HTTP API staging có owner, pipeline và telemetry theo golden path mà không cần hỗ trợ thủ công không? Nếu không, bước nào cản trở?”

### 13.2. Ba nguồn bằng chứng

**Phỏng vấn:** một số người mới nói họ không biết chọn template nào; những người khác nói đã chọn được nhưng gặp lỗi quyền và nhờ chat. Người có kinh nghiệm cho biết thường dùng CLI vì portal không tiện cho thao tác lặp lại.

**Quan sát:** các phiên tạo service cho thấy người dùng tìm tài liệu ngoài portal, có lần dừng để xin quyền, rồi tạo repository thành công nhưng không biết phải làm gì để xem endpoint và dashboard. Ghi nhận từng trường hợp cùng bối cảnh; không suy rộng tỷ lệ từ các phiên ít người.

**Telemetry:** với cohort giả định 40 case bắt đầu trong cửa sổ đo đủ dài, 38 chọn template, 36 tạo repository, 32 deploy staging, 30 có kết quả cuối đã xác minh. Các case còn lại cần phân loại là lỗi, hủy, bỏ dở hoặc đang mở theo dữ liệu trạng thái. Như vậy, tỷ lệ hoàn tất được xác minh tối đa từ các mốc này là **30/40 = 75%**, nếu mọi case đều hợp lệ và đã đến hạn đánh giá.

### 13.3. Phân tích và lựa chọn

Các dữ liệu cùng gợi ý ít nhất ba cơ hội:

| Cơ hội | Bằng chứng hỗ trợ | Thử nghiệm thích hợp |
| --- | --- | --- |
| Khó chọn template | Lời kể và quan sát trong hành trình đầu tiên | Cải thiện mô tả workload, trạng thái hỗ trợ, example và tìm kiếm |
| Lỗi quyền bị phát hiện muộn | Ticket và event lỗi tại bước tạo repository | Kiểm tra quyền ngay từ đầu, chỉ dẫn yêu cầu đúng owner |
| Không nhận ra điểm kết thúc công việc | Quan sát sau repository, khác biệt giữa repo và deploy_verified | Hướng dẫn lộ trình deploy, liên kết endpoint, log và dashboard |

Không vội kết luận “phải thay portal” vì khả năng chính là **hợp đồng đầu vào và hướng dẫn liền mạch của golden path**. Tuy nhiên, nếu sau thử nghiệm những vấn đề khám phá vẫn còn và dữ liệu cho thấy người dùng phải chuyển nhiều hệ thống, có thể cần thiết kế điểm vào tốt hơn.

### 13.4. Đo lại sau thay đổi

Trong vòng thử nghiệm tiếp, giữ:

- Cùng loại workload được hỗ trợ và chính sách staging.
- Định nghĩa từ **bắt đầu tạo service** đến **deploy được xác minh, đủ owner và telemetry**.
- Phân nhóm người dùng mới/quen, portal/CLI/API.
- Tỷ lệ hoàn tất độc lập, thời gian P50/P90, hỗ trợ thủ công và lỗi.
- Guardrail: không tăng thiếu owner, quyền sai, lỗ hổng policy hay service không được vận hành.

Nếu completion rate tăng nhưng số ticket security tăng mạnh, phải kiểm tra việc **chuyển gánh nặng** trước khi mở rộng. Nếu telemetry báo thành công nhưng phỏng vấn cho thấy người dùng không tìm được endpoint, cần rà soát lại định nghĩa “completed” và chất lượng instrument.

## 14. Bảo vệ người tham gia và dữ liệu nội bộ

Nghiên cứu developer experience thường đụng tới repository, hệ thống production, pipeline, thông tin tài khoản và cách nhân viên làm việc. Để thu thập hữu ích, đội platform phải tạo sự tin cậy rõ ràng.

### 14.1. Nguyên tắc thiết kế nghiên cứu

1. **Minh bạch mục đích:** nói rõ nghiên cứu dùng để cải thiện IDP, dữ liệu nào thu và ai được quyền xem.
2. **Thu thập tối thiểu:** chỉ lưu thông tin cần trả lời câu hỏi nghiên cứu; ưu tiên nhóm/cohort và số liệu tổng hợp.
3. **Có sự đồng ý phù hợp:** hỏi quyền ghi hình/ghi âm, tôn trọng giới hạn do người tham gia và chính sách nội bộ đặt ra.
4. **Tách phản hồi sản phẩm khỏi đánh giá cá nhân:** không dùng số lần lỗi, chậm deploy hay cần trợ giúp để chấm điểm nhân viên.
5. **Không thu secrets:** tránh token, private key, mật khẩu, payload dữ liệu khách hàng và URL có thông tin đăng nhập.
6. **Phân quyền và thời hạn lưu:** chỉ người cần nghiên cứu mới truy cập bản ghi thô; xác định khi nào xóa/ẩn danh.
7. **Dùng môi trường an toàn:** thử nghiệm thao tác có nguy cơ với sandbox/staging và tài nguyên được phép.
8. **Công bố insight ở mức phù hợp:** trích dẫn và ví dụ được làm mờ định danh, tránh gắn lỗi với cá nhân.

Nếu chính sách nội bộ không cho phép thu một loại dữ liệu, có thể dùng cách khác như dữ liệu tổng hợp, walkthrough tái hiện trong môi trường thử nghiệm hoặc mẫu ẩn danh; không tự ý vượt quyền chỉ vì mục đích nghiên cứu.

### 14.2. Phân biệt observability phục vụ sản phẩm và giám sát cá nhân

IDP cần quan sát được việc một workflow cấp phát lỗi hoặc phải chờ duyệt, nhưng không cần thu tất cả thao tác cá nhân. Định nghĩa event theo **tác vụ, trạng thái và kết quả**, ghi nhóm người dùng khi phù hợp và giới hạn truy xuất định danh. Mục đích là thấy **hệ thống nào gây ma sát**, không phải truy tìm ai làm chậm.

## 15. Xây nhịp thu thập phản hồi thành một phần vận hành IDP

Nghiên cứu người dùng hiệu quả không chỉ diễn ra một lần khi khởi động platform. Nhu cầu thay đổi theo số lượng đội, loại workload, quy định, phiên bản template và trải nghiệm vận hành.

### 15.1. Vòng phản hồi liên tục

~~~mermaid
flowchart LR
    A[Chọn một JTBD và câu hỏi nghiên cứu] --> B[Phỏng vấn và quan sát]
    B --> C[Thu dữ liệu sự kiện, hỗ trợ và phản hồi tại chỗ]
    C --> D[Đối chiếu, tổng hợp và kiểm tra nguyên nhân]
    D --> E[Ưu tiên cơ hội và thử nghiệm]
    E --> F[Đo outcome, guardrail và thông báo kết quả]
    F --> A
~~~

### 15.2. Nhịp hoạt động tham khảo

| Thời điểm | Hoạt động | Đầu ra |
| --- | --- | --- |
| Khi một nhu cầu mới được nêu | Phỏng vấn theo sự kiện và xem trường hợp thật | JTBD, vấn đề cần xác minh |
| Trong pilot template/golden path | Quan sát người mới, đọc lỗi, thu feedback sau tác vụ | Các bước gây nhầm lẫn và mục tiêu cải tiến |
| Định kỳ trong vận hành | Xem funnel, lead time, error rate, ticket và guardrail theo cohort | Xu hướng và điểm bất thường để điều tra |
| Khi có tăng lỗi hoặc rơi funnel | Khoanh cohort, xem trace, gọi người dùng phù hợp | Giả thuyết nguyên nhân có bằng chứng |
| Sau mỗi cải tiến | So sánh với baseline, xem case thất bại và cập nhật insight | Quyết định giữ, sửa, mở rộng hoặc quay lui |
| Khi thay đổi policy/workload | Nghiên cứu tác động đến nhóm bị ảnh hưởng | Ranh giới golden path và quy trình ngoại lệ cập nhật |

Nhịp cụ thể nên điều chỉnh theo quy mô và nguồn lực; không có một số buổi phỏng vấn hay số dashboard cố định cho mọi tổ chức.

### 15.3. Ai chịu trách nhiệm?

- **Platform product owner/đầu mối sản phẩm:** định nghĩa vấn đề, ưu tiên nghiên cứu, tổng hợp quyết định và khép vòng phản hồi.
- **Platform engineer:** kiểm tra tính khả thi, instrument event, phân tích lỗi và thử thay đổi nhỏ.
- **Developer/SRE/security đại diện:** tham gia cung cấp bối cảnh và kiểm chứng các ràng buộc thực tế.
- **Người phụ trách dữ liệu/analytics (nếu có):** giúp định nghĩa metric, kiểm tra event và tránh sai lệch.
- **Service owner:** xác nhận tiêu chí thành công cho service, trách nhiệm hậu triển khai và policy phù hợp.

Phân vai rõ ràng giúp tránh tình trạng mọi người ghi nhận phản hồi nhưng **không ai chịu trách nhiệm xử lý hoặc thông báo kết quả**.

## 16. Sai lầm thường gặp khi thu thập phản hồi developer

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ hỏi “bạn muốn tính năng gì?” | Backlog thành danh sách công cụ | Phỏng vấn công việc gần nhất và kết quả cần đạt |
| Chỉ hỏi nhóm đã sử dụng platform | Bỏ sót non-user, ngoại lệ và người bỏ cuộc | Tuyển mẫu theo hành vi và hoàn cảnh |
| Coi một lời phàn nàn là tỷ lệ toàn tổ chức | Ưu tiên theo mức độ nổi bật | Đối chiếu ticket, event, phỏng vấn nhóm khác |
| Dùng khảo sát thay cho quan sát | Không thấy workaround hoặc thao tác ngầm | Quan sát một số hành trình thực hoặc mô phỏng có kiểm soát |
| Người điều phối chỉ người dùng đúng nút | Tỷ lệ thành công của usability test bị thổi phồng | Giao mục tiêu, ghi cả những lần được trợ giúp |
| Đo page view thay cho thành công | Portal đông truy cập nhưng công việc vẫn khó | Định nghĩa event kết quả đầu cuối |
| Không nối được case xuyên hệ thống | Funnel lệch, retry bị tính thành task mới | Dùng case ID, event contract và kiểm tra dữ liệu |
| Loại bỏ mọi công việc chưa hoàn tất | Chỉ còn mẫu thành công nhanh | Báo backlog, case đang mở và cửa sổ đo |
| Chỉ báo trung bình | Che giấu nhóm chờ lâu hoặc khó khăn của người mới | Xem P50/P90, phân phối và cohort |
| Gộp hành vi với nguyên nhân suy đoán | Chọn giải pháp sai | Tách observation, hypothesis và validation |
| Thu quá nhiều dữ liệu cá nhân | Giảm niềm tin, tăng rủi ro riêng tư | Tối thiểu hóa, phân quyền, ẩn danh phù hợp |
| Không nói lại kết quả cho người dùng | Mất động lực đóng góp ý kiến | Khép vòng phản hồi, nêu quyết định và bằng chứng |
| Đo tốc độ nhưng bỏ policy | Tự phục vụ nhanh nhưng rủi ro tăng | Chỉ số chính luôn đi kèm guardrail |

## 17. Bài tập thực hành: nghiên cứu trải nghiệm self-service của IDP

**Tình huống:** các developer phàn nàn rằng cần một công cụ mới để cấp database staging. Đội platform chưa biết vấn đề là form, quyền, chờ duyệt, thiếu capacity hay không rõ trạng thái.

### 17.1. Nhiệm vụ

1. Viết JTBD với điểm bắt đầu và kết thúc: từ lúc yêu cầu hợp lệ được khởi tạo đến khi ứng dụng **kết nối thành công** với database đúng policy.
2. Xác định ba nhóm cần khảo sát: developer mới, developer đã làm thường xuyên và người xử lý/phê duyệt yêu cầu; thêm nhóm khác nếu bối cảnh yêu cầu.
3. Chuẩn bị ít nhất sáu câu hỏi phỏng vấn về tình huống gần nhất, thao tác, thời gian chờ, nguồn thông tin và cách tự xử lý.
4. Quan sát một lần cấp tài nguyên trong môi trường thử nghiệm; ghi từng bước, chuyển ngữ cảnh, lỗi, người được hỏi và mốc hoàn tất.
5. Đề xuất những event tối thiểu để đo được yêu cầu, trạng thái chờ, bắt đầu cấp phát, kết quả cấp phát, kiểm thử kết nối và các trường hợp bỏ dở.
6. Phân tích các case hợp lệ theo môi trường, profile, quyền và kênh; ghi rõ case chưa xong và dữ liệu thiếu.
7. Viết ít nhất hai insight có bằng chứng, mức tin cậy và điều chưa biết; không ghi tên công cụ như kết luận sớm.
8. Đề xuất một phép thử cải tiến nhỏ, outcome cần đạt, cách đo trước/sau và một số guardrail như quota, quyền, owner, audit.
9. Soạn phản hồi ngắn cho người tham gia: đã học được gì, định thử gì và cách theo dõi kết quả.

### 17.2. Mẫu worksheet quan sát

| Bước | Người/hệ thống thực hiện | Mốc bắt đầu/kết thúc | Hành vi/lỗi quan sát | Bằng chứng | Điều cần hỏi thêm |
| --- | --- | --- | --- | --- | --- |
| Gửi yêu cầu | Developer | ... | ... | Event / ticket | Đầu vào có rõ không? |
| Kiểm tra quyền | Policy/approver | ... | ... | Audit/trạng thái | Vì sao phải duyệt? |
| Cấp phát | API/worker | ... | ... | Trace/job | Có phải chờ capacity? |
| Kiểm thử kết nối | Developer/workload | ... | ... | Health check/log đã che bí mật | Kết quả có dùng được? |
| Đóng công việc | Workflow/người dùng | ... | ... | Completion event | Đã đủ owner, quota, hướng dẫn? |

Các dấu ba chấm là chỗ điền khi khảo sát thực, **không phải dữ liệu đã được thu thập**.

### 17.3. Mẫu thẻ tổng hợp phát hiện

| Mục | Câu trả lời cần có |
| --- | --- |
| Người dùng và hoàn cảnh | Nhóm nào, loại workload, môi trường và quyền nào? |
| JTBD | Họ cần hoàn tất việc gì, trong điều kiện nào? |
| Quan sát | Điều gì đã xảy ra thực tế trong phỏng vấn/quan sát? |
| Telemetry | Tần suất, thời gian, lỗi, completion và cohort nào? |
| Sự nhất quán/khác biệt | Nguồn nào hỗ trợ hoặc mâu thuẫn nhau? |
| Giả thuyết nguyên nhân | Có cơ chế nào giải thích và điều gì chưa được chứng minh? |
| Cơ hội | Sửa bước, khả năng khám phá, dữ liệu, quyền hay năng lực nền tảng? |
| Phép thử | Can thiệp nhỏ nào có khả năng phân biệt phương án? |
| Outcome và guardrail | Biết cải thiện khi nào; rủi ro nào phải không tăng? |

### 17.4. Câu hỏi tự kiểm tra

1. Vì sao một developer nói “portal khó dùng” chưa đủ để kết luận cần xây portal mới?
2. Nếu telemetry ghi 1.000 lần API được gọi nhưng chỉ 200 case, cần báo cáo theo đơn vị nào để đo completion?
3. Vì sao phải đưa người không sử dụng nền tảng và người bỏ dở vào kế hoạch nghiên cứu?
4. Trong quan sát, khi nào người điều phối nên giúp, và sự trợ giúp đó ảnh hưởng phép đo ra sao?
5. Nếu phỏng vấn và dashboard cho hai kết luận trái nhau, cần kiểm tra những định nghĩa và cohort nào?
6. Thế nào là tiêu chí kết thúc phù hợp cho job “cấp database dùng được”?
7. Làm sao thu telemetry để phân tích lỗi mà không ghi lại secrets và dữ liệu cá nhân thừa?
8. Làm thế nào chứng minh cải tiến trải nghiệm developer không chuyển thêm tải hỗ trợ sang SRE hoặc security?

## 18. Checklist trước khi chuyển phát hiện thành backlog

- [ ] Câu hỏi nghiên cứu gắn với **một quyết định sản phẩm hoặc JTBD rõ ràng**.
- [ ] Đã nhận diện nhóm người dùng trực tiếp, non-user và các vai trò liên quan.
- [ ] Có bằng chứng từ **phỏng vấn theo sự kiện**, không chỉ yêu cầu tính năng giả định.
- [ ] Có **quan sát tác vụ** hoặc bằng chứng quy trình thật, ghi rõ tác động của người quan sát.
- [ ] Event telemetry đo **công việc đầu cuối**, có case ID, trạng thái lỗi/chờ và kết quả hoàn tất.
- [ ] Định nghĩa mẫu số, cohort, cửa sổ thời gian và trường hợp hủy/đang mở rõ ràng.
- [ ] Phát hiện được đối chiếu qua các nguồn; nêu giới hạn và điều chưa xác minh.
- [ ] Đã tách **quan sát, nguyên nhân giả định, cơ hội và giải pháp đề xuất**.
- [ ] Insight có người dùng, bối cảnh, ảnh hưởng, nguồn bằng chứng và mức tin cậy.
- [ ] Có phép thử nhỏ, baseline, chỉ số outcome và **guardrail về vận hành/bảo mật**.
- [ ] Dữ liệu được thu tối thiểu, được phân quyền và không phục vụ chấm điểm cá nhân.
- [ ] Có owner chịu trách nhiệm quyết định, theo dõi tác động và thông báo lại cho người dùng.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, việc thu thập phản hồi không kết thúc ở một cuộc phỏng vấn hay dashboard. Đội platform cần kết hợp **điều developer nói, cách họ thực sự làm việc và kết quả hệ thống ghi nhận** để hiểu nhu cầu khi tạo service, cấp tài nguyên và triển khai qua golden path. Các phát hiện đó định hướng cách cải thiện **service catalog, software template, self-service API, chính sách bảo vệ và vận hành nền tảng**, đồng thời tạo ra thước đo đáng tin về **trải nghiệm nhà phát triển và kết quả công việc đã hoàn thành**.
