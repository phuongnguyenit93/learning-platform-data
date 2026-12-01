# Thực hành: Đo thời gian hoàn thành, nhu cầu hỗ trợ và phản hồi người dùng thử

Một Internal Developer Platform (IDP) chỉ có giá trị khi lập trình viên có thể tự hoàn thành công việc thường ngày qua các lộ trình chuẩn. Một luồng tạo dịch vụ có thể trông hợp lý trong bản demo nhưng vẫn gây khó khăn khi người mới sử dụng: họ mất nhiều thời gian tìm template, không hiểu trường cấu hình, phải nhờ đội nền tảng cấp quyền hoặc không biết một lần triển khai đang chờ ở đâu.

Trong bài thực hành này, bạn tổ chức một buổi thử nghiệm có kiểm soát để đo ba khía cạnh của một golden path: **thời gian hoàn thành**, **nhu cầu hỗ trợ** và **phản hồi của người dùng**. Kết quả là một bộ bằng chứng đủ rõ để xác định bước nào đang gây cản trở và chọn cải tiến tiếp theo cho IDP.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Thiết kế một nhiệm vụ thử nghiệm đại diện cho hành trình tự phục vụ của lập trình viên.
- Đo thời gian thực hiện, thời gian chờ và tỷ lệ hoàn thành theo cùng một quy tắc.
- Ghi nhận số lần và mức độ hỗ trợ mà người thử cần từ người hướng dẫn hoặc đội nền tảng.
- Thu thập phản hồi định lượng và ý kiến mở mà không dẫn dắt câu trả lời.
- Tổng hợp dữ liệu thành nhận định có bằng chứng, xác định điểm nghẽn và đề xuất một thay đổi có thể kiểm chứng.
- Bảo vệ thông tin người tham gia và dọn dẹp tài nguyên thử nghiệm sau buổi đo.

**Sản phẩm bàn giao:** một kế hoạch thử nghiệm, nhật ký phiên thử đã ẩn danh, kết quả khảo sát, bảng tổng hợp chỉ số và danh sách cải tiến có dẫn chứng.

## 2. Bối cảnh và nhiệm vụ thử nghiệm

Giả sử nhóm nền tảng vừa cung cấp golden path cho một dịch vụ API. Luồng này cho phép lập trình viên tìm template đã được phê duyệt, tạo repository, khai báo chủ sở hữu, cấp môi trường phát triển và triển khai phiên bản đầu tiên.

Người tham gia nhận nhiệm vụ sau:

> Bạn cần bắt đầu một dịch vụ API mới cho nhóm của mình. Hãy sử dụng cổng IDP để chọn template phù hợp, tạo dịch vụ với thông tin sở hữu chính xác, chuẩn bị môi trường phát triển và triển khai phiên bản đầu tiên. Khi hoàn tất, hãy chỉ ra nơi bạn kiểm tra trạng thái triển khai và tình trạng hoạt động của dịch vụ.

Điều chỉnh tên trường và bước thao tác theo IDP đang thử nghiệm, nhưng giữ nguyên mục tiêu và độ khó cho tất cả người tham gia.

Một phiên được xem là **hoàn thành** khi người tham gia đạt được các kết quả sau, có thể với mức hỗ trợ được ghi nhận:

1. Chọn đúng template hoặc golden path dành cho dịch vụ API.
2. Tạo được dịch vụ/repository và gắn đúng nhóm sở hữu.
3. Cấp phát hoặc kết nối được môi trường phát triển được chỉ định.
4. Khởi chạy triển khai đầu tiên và nhận được trạng thái thành công.
5. Tìm được màn hình, URL hoặc tín hiệu kiểm tra sức khỏe mà nhóm thống nhất dùng để xác nhận dịch vụ đã sẵn sàng.

Nếu IDP của bạn không hỗ trợ một bước trong danh sách, thay bằng kết quả tương đương có thể quan sát được, ghi rõ thay đổi trong kế hoạch và dùng cùng một phiên bản nhiệm vụ trong toàn bộ đợt thử.

Với phiên completed, ghi chế độ hoàn thành là **independent** nếu không có can thiệp H1–H3 hoặc **with_support** nếu người điều phối đã can thiệp ít nhất một lần. Phiên hoàn thành có hỗ trợ vẫn được tính là hoàn thành nhiệm vụ, nhưng không được tính là hoàn thành độc lập. Với phiên not_completed hoặc invalidated, dùng completion_mode là not_applicable; support_count vẫn ghi mọi lần hỗ trợ đã xảy ra trước khi phiên dừng.

## 3. Chuẩn bị

### 3.1. Người tham gia và vai trò

Mời khoảng 5–8 lập trình viên có mức độ quen thuộc khác nhau với nền tảng. Nên có người mới với IDP, người đã từng tạo dịch vụ và người thuộc nhóm phát triển thường xuyên sử dụng quy trình triển khai. Đây là số lượng phù hợp để tìm vấn đề về khả năng sử dụng trong một vòng thử nhỏ; không xem mẫu này là đại diện thống kê cho toàn bộ tổ chức.

Phân công vai trò:

- **Người tham gia:** thực hiện nhiệm vụ như trong công việc thật và nói thành lời điều họ đang tìm kiếm hoặc điều họ chưa hiểu.
- **Người điều phối:** đọc cùng một lời giao nhiệm vụ, theo dõi thời gian và ghi nhận sự kiện; chỉ hỗ trợ theo quy tắc đã định.
- **Người quan sát/ghi chép:** ghi lại bước người dùng dừng, thông báo gây nhầm lẫn, yêu cầu trợ giúp và phản hồi. Với nhóm nhỏ, người điều phối có thể kiêm vai trò này.

Không để người thiết kế golden path trực tiếp hướng dẫn thao tác trong lúc đo nếu có thể bố trí người điều phối độc lập. Người tham gia cần có không gian để bộc lộ những điểm chưa rõ của giao diện và quy trình.

### 3.2. Môi trường và dữ liệu thử

Chuẩn bị trước:

- Một môi trường sandbox hoặc staging có thể khôi phục sau mỗi phiên.
- Một tài khoản thử riêng cho mỗi người tham gia, có quyền tương đương với vai trò lập trình viên mục tiêu.
- Template, catalog entry, chính sách và pipeline ở trạng thái ổn định.
- Một dịch vụ mẫu hoặc namespace riêng để không ảnh hưởng workload đang chạy.
- Đồng hồ đo thời gian và biểu mẫu ghi nhận ở mục 6.
- Khảo sát phản hồi ngắn ở mục 7.
- Một giới hạn thời gian cho phiên, ví dụ 30 phút; công bố giới hạn này trước khi bắt đầu.

Kiểm tra trước một lần bằng tài khoản thử của người điều phối. Xác nhận các quyền, quota, secret giả lập và dependency đều hoạt động. Nếu có sự cố hạ tầng trong phiên, ghi lại thời điểm và ảnh hưởng; không quy lỗi hạ tầng cho người tham gia.

### 3.3. Quy tắc an toàn và riêng tư

- Chỉ dùng dữ liệu giả lập và tài nguyên không thuộc production. Không yêu cầu người tham gia nhập token, mật khẩu hoặc secret thật vào biểu mẫu ghi nhận.
- Thông báo mục đích thử nghiệm, dữ liệu sẽ thu thập, người được xem dữ liệu và thời hạn lưu giữ. Xin sự đồng ý trước khi ghi âm hoặc quay màn hình.
- Dùng mã như U01, U02 thay cho tên trong nhật ký và báo cáo. Không ghi nội dung cá nhân không liên quan đến nhiệm vụ.
- Đánh giá quy trình và trải nghiệm của IDP, không xếp hạng năng lực cá nhân. Nhắc người tham gia rằng họ có thể dừng phiên.
- Cấp quyền tối thiểu cần thiết; đặt hạn mức tài nguyên và thời hạn tự hủy cho môi trường thử.
- Nếu phải ghi hình, tránh hiển thị thông tin đăng nhập, dữ liệu khách hàng, thông báo riêng tư hoặc các tab không liên quan.

## 4. Hoạt động 1 — Chốt quy tắc đo trước khi thử

Trước khi mời người tham gia, cả nhóm thống nhất điểm bắt đầu, điểm kết thúc, cách tính thời gian chờ và định nghĩa một lần hỗ trợ. Việc này giúp các phiên có thể so sánh được.

### 4.1. Thời gian hoàn thành

Ghi ít nhất hai giá trị:

- **Thời gian trải nghiệm (elapsed time):** từ lúc người tham gia bắt đầu đọc nhiệm vụ và được phép thao tác đến khi hoàn thành hoặc chạm giới hạn thời gian. Giá trị này bao gồm cả thời gian chờ hệ thống, vì tốc độ cấp phát và triển khai cũng ảnh hưởng đến trải nghiệm.
- **Thời gian thao tác chủ động (active time):** thời gian người tham gia thực sự đọc, quyết định hoặc thao tác. Ghi riêng thời gian chờ không thể thao tác, chẳng hạn pipeline đang chạy hoặc môi trường đang được cấp phát.

Công thức:

~~~text
elapsed_minutes = (finished_at - started_at) tính theo phút
active_minutes  = elapsed_minutes - wait_minutes
~~~

Không trừ thời gian chờ khỏi elapsed time khi báo cáo trải nghiệm tổng thể. Hãy trình bày cả hai để phân biệt quy trình khó hiểu với nền tảng phản hồi chậm.

Điểm bắt đầu nên được đặt sau khi tài khoản và môi trường đã sẵn sàng nếu mục tiêu là đo riêng golden path. Nếu mục tiêu bao gồm cả đăng nhập và xin quyền, hãy bắt đầu từ bước đó và áp dụng thống nhất cho mọi người. Ghi rõ lựa chọn trong kế hoạch thử nghiệm.

Kết thúc phiên khi đủ tiêu chí hoàn thành hoặc đạt giới hạn thời gian. Nếu người tham gia dừng giữa chừng, ghi kết quả là chưa hoàn thành cùng nguyên nhân quan sát được; không tự suy diễn thời gian hoàn thành.

### 4.2. Nhu cầu hỗ trợ

Đếm mỗi lần người điều phối phải can thiệp để người tham gia tiếp tục. Ghi cả số lần và mức hỗ trợ cao nhất trong phiên.

| Mức | Loại hỗ trợ | Ví dụ |
|---|---|---|
| H0 | Không cần hỗ trợ | Người tham gia tự tìm và hoàn thành bước |
| H1 | Gợi mở trung lập | “Bạn mong đợi tìm thông tin này ở đâu?” |
| H2 | Chỉ dẫn cụ thể | “Hãy mở mục Environments trong trang dịch vụ” |
| H3 | Can thiệp/thực hiện thay | Người điều phối phải thao tác hoặc sửa cấu hình thay người tham gia |

Ghi riêng câu hỏi do người tham gia chủ động yêu cầu và lần người điều phối chủ động gợi ý. Không tính lời nhắc thủ tục đã được công bố trước buổi thử, ví dụ thông báo còn 5 phút. Không cung cấp H2/H3 ngay khi người tham gia tạm dừng; cho họ thời gian suy nghĩ theo quy tắc thống nhất.

### 4.3. Phản hồi của người dùng

Thu thập phản hồi ngay sau nhiệm vụ, trước khi người tham gia trao đổi với nhóm thiết kế. Dùng cùng một thang đo 1–5 cho tất cả phiên:

- 1 — Hoàn toàn không đồng ý
- 2 — Không đồng ý
- 3 — Không ý kiến/khó đánh giá
- 4 — Đồng ý
- 5 — Hoàn toàn đồng ý

Không gộp mọi câu trả lời thành một điểm hài lòng duy nhất nếu các câu hỏi đang đo những khía cạnh khác nhau. Báo cáo phân bố hoặc trung vị theo từng câu hỏi, sau đó dùng ý kiến mở để giải thích nguyên nhân.

## 5. Hoạt động 2 — Chạy phiên thử nghiệm

### Bước 1: Giới thiệu thống nhất

Người điều phối nói ngắn gọn:

> Chúng tôi đang đánh giá quy trình và nền tảng. Không có câu trả lời đúng sai về năng lực của bạn. Hãy làm theo cách bạn thường làm và nói ra điều bạn đang tìm kiếm, điều bạn mong đợi hoặc điểm khiến bạn phân vân. Tôi sẽ chỉ hỗ trợ theo quy tắc đã thống nhất.

Xác nhận người tham gia đã hiểu cách dừng phiên và đồng ý với hình thức ghi nhận. Không giải thích trước vị trí của nút hoặc cấu trúc catalog vì điều đó sẽ làm sai lệch kết quả.

### Bước 2: Đọc nhiệm vụ và bắt đầu đồng hồ

Đọc nguyên văn nhiệm vụ ở mục 2. Bắt đầu đồng hồ tại mốc đã thống nhất trong kế hoạch. Ghi mã người tham gia, phiên bản golden path, ngày thử và môi trường. Không ghi tên thật vào nhật ký phân tích.

### Bước 3: Quan sát và ghi mốc sự kiện

Ghi thời điểm người tham gia đi qua các mốc dưới đây. Nếu một mốc không áp dụng, để trống và ghi lý do.

| Mốc | Sự kiện cần ghi | Điều cần quan sát |
|---|---|---|
| T0 | Bắt đầu nhiệm vụ | Người tham gia hiểu yêu cầu và bắt đầu tìm lộ trình |
| T1 | Chọn template | Có tìm thấy catalog entry phù hợp không? |
| T2 | Tạo dịch vụ/repository | Có hiểu trường tên, owner, nhóm và mặc định không? |
| T3 | Môi trường sẵn sàng | Có hiểu quyền, quota và trạng thái cấp phát không? |
| T4 | Bắt đầu triển khai | Có biết hành động tiếp theo và điều kiện triển khai không? |
| T5 | Triển khai thành công | Có nhận ra trạng thái thành công và lỗi nếu có không? |
| T6 | Xác nhận dịch vụ | Có tìm được URL, health check hoặc tín hiệu sẵn sàng không? |
| T7 | Kết thúc phiên | Hoàn thành, chưa hoàn thành hay hết thời gian? |

Khi người tham gia dừng lâu, ghi lại trang/màn hình đang mở, thông tin họ tìm kiếm và điều họ nói. Mô tả hành vi có thể quan sát, ví dụ “mở catalog rồi quay lại trang chủ ba lần”; tránh ghi nhận xét phán đoán như “người dùng không hiểu”.

### Bước 4: Áp dụng quy tắc hỗ trợ

Khi người tham gia yêu cầu trợ giúp, ghi thời điểm, câu hỏi, mức H0–H3 và thời lượng hỗ trợ. Nếu người điều phối cần can thiệp vì phiên có nguy cơ bị kẹt, dùng mức hỗ trợ thấp nhất đủ để tiếp tục. Ghi nguyên văn gợi ý đã đưa ra để người phân tích biết kết quả có được tạo ra sau một chỉ dẫn hay không.

Nếu người tham gia gặp lỗi có vẻ do nền tảng, không sửa ngay trong im lặng. Ghi thông báo lỗi, thời điểm, thao tác trước lỗi và mã tương quan nếu có thể lấy an toàn. Sau đó quyết định tiếp tục, tạm dừng hay đánh dấu phiên bị ảnh hưởng bởi sự cố hạ tầng.

### Bước 5: Kết thúc và khảo sát

Dừng đồng hồ khi nhiệm vụ hoàn thành hoặc hết giới hạn. Ghi kết quả Có/Không và tiêu chí cuối cùng đã đạt. Đưa khảo sát cho người tham gia tự trả lời. Sau đó hỏi thêm tối đa ba câu mở:

1. Bước nào làm bạn mất nhiều thời gian hoặc phải dừng lại lâu nhất?
2. Bạn đã cần trợ giúp ở đâu, và điều gì khiến bạn cần trợ giúp?
3. Nếu chỉ có thể thay đổi một điều trong luồng này, bạn muốn thay đổi điều gì?

Không tranh luận hoặc giải thích vì sao giao diện đang hoạt động như vậy trong lúc thu thập phản hồi. Có thể hỏi “Bạn có thể kể lại điều gì khiến bạn chọn như vậy?” để làm rõ, nhưng không gợi ý đáp án.

## 6. Hoạt động 3 — Ghi dữ liệu và tính chỉ số

### 6.1. Mẫu nhật ký phiên

Tạo một dòng cho mỗi người tham gia. Có thể dùng bảng tính hoặc CSV với các cột sau:

~~~csv
participant_id,flow_version,started_at,finished_at,elapsed_minutes,wait_minutes,active_minutes,support_count,max_support_level,outcome,completion_mode,feedback_f6,stuck_step,incident_id,observation
U01,golden-path-v1,2026-12-01T09:00:00+07:00,2026-12-01T09:14:00+07:00,14,3,11,0,H0,completed,independent,4,,,
~~~

Dòng trên chỉ minh họa cấu trúc. Hãy thay bằng dữ liệu thực của phiên thử. Lưu các mốc T1–T6 trong một bảng sự kiện riêng nếu cần phân tích chi tiết thời gian từng bước.

Các trường tối thiểu:

- **participant_id:** mã ẩn danh.
- **flow_version:** phiên bản template, catalog và pipeline được thử.
- **started_at**, **finished_at:** thời điểm bắt đầu và kết thúc theo cùng múi giờ.
- **elapsed_minutes**, **wait_minutes**, **active_minutes:** thời gian theo định nghĩa ở mục 4.
- **support_count**, **max_support_level:** số lần hỗ trợ và mức cao nhất.
- **outcome:** completed, not_completed hoặc invalidated.
- **completion_mode:** independent, with_support hoặc not_applicable. Chỉ dùng independent/with_support cho phiên completed; phiên not_completed hoặc invalidated dùng not_applicable.
- **feedback_f6:** điểm của câu F6 nếu cần một trường tóm tắt; lưu riêng câu trả lời F1–F6 trong feedback.csv.
- **stuck_step**, **incident_id**, **observation:** bước bị kẹt, mã sự cố và ghi chú đã ẩn danh.

Không điền 0 cho dữ liệu chưa đo; dùng ô trống và ghi lý do. Một phiên invalidated do môi trường thử bị lỗi cần được tách khỏi mẫu tính thời gian sử dụng, đồng thời vẫn xuất hiện trong báo cáo vận hành như một sự cố.

### 6.2. Chỉ số và cách tính

| Chỉ số | Cách tính | Câu hỏi được trả lời |
|---|---|---|
| Tỷ lệ hoàn thành | Số phiên completed / tổng phiên hợp lệ × 100% | Bao nhiêu người đạt kết quả yêu cầu? |
| Tỷ lệ hoàn thành độc lập | Số phiên completed với completion_mode=independent / tổng phiên hợp lệ × 100% | Bao nhiêu người hoàn thành mà không cần can thiệp? |
| Trung vị thời gian hoàn thành | Trung vị elapsed_minutes của các phiên hoàn thành | Một phiên điển hình mất bao lâu? |
| P75 thời gian hoàn thành | Phân vị 75 của elapsed_minutes ở các phiên hoàn thành | Nhóm mất nhiều thời gian hơn thường cần bao lâu? |
| Thời gian chờ | Tổng hoặc trung vị wait_minutes | Bao nhiêu thời gian bị chi phối bởi phản hồi hệ thống? |
| Tỷ lệ cần hỗ trợ | Số phiên có support_count lớn hơn 0 / tổng phiên hợp lệ × 100% | Bao nhiêu người không thể tự đi hết luồng? |
| Cường độ hỗ trợ | Tổng support_count / tổng phiên hợp lệ | Trung bình mỗi phiên cần bao nhiêu lần can thiệp? |
| Mức hỗ trợ cao nhất | Phân bố H0, H1, H2, H3 | Người dùng cần gợi mở hay cần người khác làm thay? |
| Phản hồi | Trung vị và phân bố từng câu hỏi 1–5 | Bước nào được đánh giá tốt hoặc gây khó chịu? |

Phiên hợp lệ gồm completed và not_completed; loại invalidated khỏi mẫu số và báo cáo riêng số phiên bị loại. Chỉ tính trung vị và P75 thời gian trong nhóm phiên hoàn thành, nhưng luôn báo cáo số phiên không hoàn thành và lý do. Nếu chỉ báo cáo thời gian của người hoàn thành, một luồng có nhiều người bỏ cuộc có thể trông nhanh hơn thực tế. Báo cáo tỷ lệ hoàn thành nhiệm vụ và tỷ lệ hoàn thành độc lập riêng để không che khuất nhu cầu hỗ trợ.

Nếu dùng bảng tính, giả sử cột A là mã người tham gia, B là elapsed minutes, C là support count, D là outcome và E là completion_mode:

~~~text
Tỷ lệ hoàn thành:
=COUNTIF(D2:D100,"completed")/(COUNTIF(D2:D100,"completed")+COUNTIF(D2:D100,"not_completed"))

Tỷ lệ hoàn thành độc lập:
=COUNTIFS(D2:D100,"completed",E2:E100,"independent")/(COUNTIF(D2:D100,"completed")+COUNTIF(D2:D100,"not_completed"))

Trung vị thời gian của phiên hoàn thành:
=MEDIAN(FILTER(B2:B100,D2:D100="completed"))

Tỷ lệ cần hỗ trợ:
=(COUNTIFS(C2:C100,">0",D2:D100,"completed")+COUNTIFS(C2:C100,">0",D2:D100,"not_completed"))/(COUNTIF(D2:D100,"completed")+COUNTIF(D2:D100,"not_completed"))

Số lần hỗ trợ trung bình mỗi phiên:
=(SUMIFS(C2:C100,D2:D100,"completed")+SUMIFS(C2:C100,D2:D100,"not_completed"))/(COUNTIF(D2:D100,"completed")+COUNTIF(D2:D100,"not_completed"))
~~~

Tên hàm và dấu phân cách có thể khác theo ngôn ngữ/cấu hình bảng tính. Loại các dòng invalidated khỏi mẫu tính chỉ số người dùng và báo cáo số lượng phiên bị loại riêng.

### 6.3. Ví dụ đọc kết quả

Bảng sau là **dữ liệu giả lập để minh họa cách tính**, không phải kết quả đo của một IDP thực tế.

| Người thử | Thời gian elapsed | Số lần hỗ trợ | Kết quả | Điểm F6 (1–5) |
|---|---:|---:|---|---:|
| U01 | 14 phút | 0 | Hoàn thành | 4 |
| U02 | 18 phút | 1 | Hoàn thành | 4 |
| U03 | 22 phút | 2 | Hoàn thành | 3 |
| U04 | 16 phút | 0 | Hoàn thành | 5 |
| U05 | 30 phút | 3 | Chưa hoàn thành | 2 |
| U06 | 20 phút | 1 | Hoàn thành | 4 |

Từ dữ liệu giả lập:

- Tỷ lệ hoàn thành là 5/6 = **83,3%**.
- Thời gian của năm phiên hoàn thành sau khi sắp xếp là 14, 16, 18, 20 và 22 phút; trung vị là **18 phút**, P75 theo phương pháp nearest-rank là **20 phút**.
- Có 7 lần hỗ trợ trong 6 phiên, tương đương **1,17 lần/phiên**; 4/6 người cần ít nhất một lần hỗ trợ (**66,7%**).
- Có 2/6 phiên hoàn thành độc lập (U01, U04); 3/6 phiên hoàn thành có hỗ trợ (U02, U03, U06). U05 chưa hoàn thành.
- Trung vị F6 trong ví dụ là **4/5**. Khi báo cáo thực tế, vẫn cần xem điểm của từng câu hỏi để biết người tham gia đang đánh giá khía cạnh nào.

Nhận định có thể viết: “Năm trong sáu người hoàn thành nhiệm vụ. Bốn người cần hỗ trợ và tổng cộng có bảy lần can thiệp. U05 không hoàn thành trong giới hạn 30 phút, cần ba lần hỗ trợ và chấm điểm thấp. Nhóm cần xem lại ghi chú của U05 và mốc sự kiện nơi phiên bị dừng trước khi kết luận nguyên nhân.”

Không kết luận “người dùng không thích IDP” chỉ từ một điểm số hoặc một phiên thất bại. Đối chiếu thời gian, hành vi quan sát, loại hỗ trợ và ý kiến mở để xác định vấn đề.

## 7. Hoạt động 4 — Thu thập và phân tích phản hồi

Dùng cùng một bảng câu hỏi cho tất cả người tham gia. Mỗi phát biểu được chấm từ 1 đến 5 theo thang ở mục 4.3.

| Mã | Phát biểu |
|---|---|
| F1 | Tôi biết bắt đầu tìm lộ trình tạo dịch vụ ở đâu. |
| F2 | Tôi hiểu sự khác nhau giữa các template được hiển thị. |
| F3 | Tôi hiểu các thông tin cần điền khi tạo dịch vụ. |
| F4 | Tôi biết hệ thống đang xử lý ở bước nào và cần chờ điều gì. |
| F5 | Khi gặp lỗi hoặc bị từ chối, tôi biết cần làm gì tiếp theo. |
| F6 | Tôi có thể tự hoàn thành luồng này trong công việc thực tế. |

Giữ nguyên câu trả lời F1–F6. Có thể tính trung vị cho từng câu và đếm số người chấm 1 hoặc 2. Với ý kiến mở, nhóm các câu trả lời theo chủ đề, ví dụ:

- Khó tìm: catalog, tên template, bộ lọc hoặc phân loại.
- Khó hiểu: tên trường, mô tả, mặc định, yêu cầu owner.
- Khó theo dõi: trạng thái cấp phát, pipeline, thời gian chờ, thông báo lỗi.
- Thiếu quyền: policy, role, quota hoặc quy trình xin quyền.
- Thiếu phản hồi: không biết thao tác đã được lưu hay chưa, không biết bước tiếp theo.
- Tích cực: mặc định hữu ích, hướng dẫn rõ, trạng thái dễ theo dõi.

Mỗi chủ đề cần có bằng chứng: mã người tham gia, bước xảy ra, số phiên có cùng biểu hiện và trích dẫn ngắn đã ẩn danh nếu người tham gia đồng ý. Một ý kiến đơn lẻ vẫn có thể chỉ ra vấn đề nghiêm trọng, nhưng cần ghi rõ đó là một trường hợp đơn lẻ.

## 8. Hoạt động 5 — Chuyển kết quả thành quyết định cải tiến

Tổ chức buổi tổng hợp ngắn sau khi hoàn tất các phiên. Đi theo trình tự:

1. **Kiểm tra chất lượng dữ liệu:** xác nhận các phiên dùng cùng phiên bản luồng, quy tắc bắt đầu/kết thúc và điều kiện môi trường. Đánh dấu phiên bị sự cố hoặc thiếu dữ liệu.
2. **Tìm bước gây chậm:** so sánh các mốc T1–T6 để thấy thời gian tập trung ở catalog, form tạo dịch vụ, cấp phát hay triển khai.
3. **Tìm điểm cần hỗ trợ:** xem H2/H3 xuất hiện ở bước nào và câu hỏi nào lặp lại. Nhiều H1 có thể cho thấy thông tin chưa dễ tìm; H3 thường chỉ ra người dùng không thể tự khôi phục.
4. **Đối chiếu phản hồi:** xem các câu F1–F6 thấp có trùng với bước mất thời gian hoặc cần trợ giúp không.
5. **Viết phát hiện theo bằng chứng:** nêu hành vi, mức độ phổ biến trong mẫu, tác động và dữ liệu hỗ trợ.
6. **Chọn cải tiến:** ưu tiên vấn đề làm người dùng không hoàn thành, cần H3, hoặc lặp lại ở nhiều phiên. Giao một người phụ trách và xác định phép đo sẽ dùng để kiểm tra sau thay đổi.

Mẫu phát hiện:

~~~text
Phát hiện:
Người tham gia khó xác định template API phù hợp.

Bằng chứng:
- 3/6 phiên mở nhiều catalog entry trước khi chọn.
- 2/6 phiên cần gợi ý H1 tại bước chọn template.
- Điểm F1 có trung vị 2/5.
- Ghi chú U02, U03 và U06 cho thấy tên template chưa nêu rõ runtime.

Tác động:
Người mới mất thời gian trước khi tạo dịch vụ và không chắc lựa chọn có được hỗ trợ hay không.

Thay đổi đề xuất:
Bổ sung mô tả ngắn về runtime, owner và trường hợp sử dụng ngay trên catalog entry.

Cách kiểm chứng:
Chạy lại cùng nhiệm vụ với phiên bản catalog mới; so sánh thời gian T0–T1,
tỷ lệ cần hỗ trợ tại bước này và điểm F1.
~~~

Tránh đưa ra nhiều thay đổi cùng lúc nếu mục tiêu là biết thay đổi nào tạo ra kết quả. Ghi lại phiên bản trước/sau, ngày thử, thành phần đã đổi và điều kiện thử. Nếu thay đổi đồng thời template, quyền và pipeline, bạn sẽ khó xác định nguyên nhân của cải thiện hoặc suy giảm.

### 8.1. Đặt ngưỡng đánh giá

Không có một ngưỡng thời gian hay tỷ lệ hỗ trợ phù hợp cho mọi IDP. Nhóm nền tảng nên đặt mục tiêu trước buổi thử dựa trên mức độ phức tạp của nhiệm vụ và cam kết trải nghiệm nội bộ. Ví dụ, một đợt pilot có thể đặt mục tiêu:

| Tiêu chí minh họa | Mục tiêu pilot |
|---|---:|
| Tỷ lệ hoàn thành | Ít nhất 90% |
| Trung vị thời gian hoàn thành | Không quá 20 phút |
| Phiên cần H2 hoặc H3 | Không quá 10% |
| Trung vị F1–F6 | Ít nhất 4/5 |

Đây là ngưỡng minh họa để nhóm thảo luận, không phải chuẩn ngành. Với sáu người, một người tương ứng khoảng 16,7 điểm phần trăm; vì vậy hãy trình bày cả số đếm tuyệt đối, mẫu số và ghi chú định tính. Không tuyên bố một thay đổi đã tạo ra cải thiện có ý nghĩa thống kê từ một mẫu thử nhỏ.

## 9. Kiểm tra chất lượng kết quả

Trước khi kết thúc bài thực hành, kiểm tra các điều sau:

- [ ] Nhiệm vụ, tiêu chí hoàn thành và phiên bản golden path được ghi rõ.
- [ ] Tất cả phiên dùng cùng quy tắc bắt đầu, kết thúc và giới hạn thời gian.
- [ ] Elapsed time và wait time được ghi riêng; không loại thời gian chờ khỏi chỉ số trải nghiệm tổng thể.
- [ ] Mỗi lần hỗ trợ có mức H0–H3 và nội dung can thiệp.
- [ ] Phiên chưa hoàn thành và phiên bị sự cố được phân loại rõ.
- [ ] Tỷ lệ hoàn thành nhiệm vụ và tỷ lệ hoàn thành độc lập được báo cáo riêng.
- [ ] Khảo sát dùng cùng câu hỏi và cùng thang điểm.
- [ ] Các phát hiện có mã phiên, bước xảy ra và số lượng bằng chứng.
- [ ] Báo cáo có mẫu số, số phiên hợp lệ và giới hạn của mẫu thử.
- [ ] Đề xuất cải tiến có người phụ trách và cách đo lại.
- [ ] Dữ liệu cá nhân, thông tin xác thực và dữ liệu production không xuất hiện trong tài liệu phân tích.

Một báo cáo đạt yêu cầu phải giúp người đọc trả lời được: người dùng có hoàn thành không, mất bao lâu, cần hỗ trợ ở đâu, họ đánh giá bước nào thấp và nhóm sẽ kiểm chứng cải tiến nào tiếp theo.

## 10. Xử lý tình huống thường gặp

| Tình huống | Cách xử lý |
|---|---|
| Người tham gia hỏi “Tôi nên bấm gì?” | Hỏi lại trung lập họ đang mong đợi điều gì; ghi nhận yêu cầu trợ giúp. Chỉ đưa chỉ dẫn theo mức hỗ trợ đã quy định. |
| Pipeline hoặc cấp phát chạy quá lâu | Ghi thời gian chờ và trạng thái hệ thống. Nếu vượt ngưỡng môi trường đã thống nhất, đánh dấu ảnh hưởng hạ tầng và quyết định tiếp tục hay vô hiệu phiên. |
| Tài khoản thiếu quyền do cấu hình thử nghiệm sai | Dừng đồng hồ nếu đây là lỗi chuẩn bị ngoài phạm vi nhiệm vụ, ghi sự cố và chạy lại sau khi sửa. Nếu kiểm tra quyền là mục tiêu của nhiệm vụ, giữ nguyên như một kết quả quan sát. |
| Người tham gia làm sai nhưng tự sửa được | Không can thiệp. Ghi lỗi, thời gian tự khôi phục và kết quả cuối. Khả năng tự phục hồi là một phần của trải nghiệm. |
| Người tham gia im lặng hoặc không nói thành lời | Nhắc một lần rằng họ có thể nói điều đang tìm kiếm; không yêu cầu giải thích liên tục nếu điều đó làm thay đổi hành vi tự nhiên. |
| Điểm khảo sát cao nhưng thời gian và hỗ trợ đều cao | Xem từng câu hỏi và ý kiến mở. Người dùng có thể thích ý tưởng IDP nhưng vẫn gặp khó ở một bước cụ thể. |
| Một phiên có thời gian rất khác các phiên còn lại | Kiểm tra điều kiện môi trường, mức kinh nghiệm, sự cố và ghi chú. Giữ dữ liệu nếu phiên hợp lệ; giải thích khác biệt thay vì tự ý xóa ngoại lệ. |
| Người tham gia vô tình tạo tài nguyên ngoài phạm vi | Dừng thao tác, thu hồi quyền/tài nguyên theo quy trình sandbox và ghi sự cố. Không tiếp tục nếu có nguy cơ ảnh hưởng hệ thống thật. |

## 11. Dọn dẹp sau thử nghiệm

Sau mỗi phiên hoặc khi kết thúc đợt thử:

1. Xóa repository, dịch vụ, namespace và tài nguyên tạm theo quy trình của môi trường sandbox.
2. Thu hồi tài khoản, role, token và quyền tạm; xác nhận không còn secret thử nghiệm có hiệu lực.
3. Kiểm tra quota, pipeline runner và tài nguyên dùng chung đã trở về trạng thái bình thường.
4. Giữ lại nhật ký đã ẩn danh, bảng tổng hợp và ghi chú sự cố theo thời hạn lưu trữ đã thông báo.
5. Xóa bản ghi âm hoặc video khi hết thời hạn được đồng ý; hạn chế quyền truy cập vào dữ liệu còn giữ.
6. Ghi lại phiên bản golden path và thay đổi cấu hình cần thiết để có thể tái tạo lần đo tiếp theo.

Không xóa log vận hành cần thiết để điều tra sự cố theo chính sách của tổ chức. Nếu cần giữ log kỹ thuật, loại bỏ hoặc che thông tin định danh và secret theo quy trình bảo mật hiện hành.

## 12. Bài nộp và tiêu chí hoàn thành

Nộp một thư mục hoặc bộ tài liệu gồm:

| Tệp/bằng chứng | Nội dung bắt buộc |
|---|---|
| test-plan.md | Mục tiêu, nhiệm vụ, tiêu chí hoàn thành, người tham gia mục tiêu, môi trường, quy tắc đo và giới hạn phiên |
| session-log.csv | Nhật ký ẩn danh, thời gian, hỗ trợ, kết quả và mã sự cố |
| event-log.csv hoặc bảng mốc | Thời điểm T0–T7 và bước người tham gia bị dừng |
| feedback.csv | Điểm F1–F6 và ý kiến mở đã ẩn danh |
| findings.md | Chỉ số, phát hiện, bằng chứng, giới hạn dữ liệu và cải tiến ưu tiên |
| cleanup-checklist.md | Tài nguyên đã xóa, quyền đã thu hồi và dữ liệu được lưu giữ |

Bài thực hành được xem là đạt khi:

- Kế hoạch cho phép một người khác chạy lại cùng nhiệm vụ.
- Nhật ký có thể dùng để tính tỷ lệ hoàn thành, trung vị/P75 thời gian và nhu cầu hỗ trợ.
- Phản hồi được giữ theo từng câu hỏi và có ý kiến mở.
- Ít nhất một phát hiện liên kết được hành vi quan sát với chỉ số và phản hồi.
- Đề xuất cải tiến có cách kiểm chứng sau thay đổi.
- Tài nguyên thử và quyền tạm đã được dọn dẹp, dữ liệu được ẩn danh.

## 13. Câu hỏi suy ngẫm

1. Nếu elapsed time cao nhưng active time thấp, bạn sẽ kiểm tra thành phần nào của IDP trước? Vì sao?
2. Một người hoàn thành nhanh sau khi nhận H3 có nên được tính là hoàn thành tự phục vụ không? Bạn sẽ báo cáo trường hợp đó như thế nào?
3. Nếu tỷ lệ hoàn thành cao nhưng F5 thấp, điều đó gợi ý điều gì về khả năng xử lý lỗi và thông báo trạng thái?
4. Bạn sẽ làm gì để phân biệt một vấn đề trong thiết kế golden path với lỗi quyền hoặc cấu hình môi trường thử?
5. Sau khi thay đổi catalog hoặc template, bạn sẽ giữ những điều kiện nào giống vòng thử trước để kết quả có thể so sánh?
6. Dữ liệu nào cần được giữ để cải tiến IDP, và dữ liệu nào nên được loại bỏ vì không cần thiết hoặc có thể nhận diện người tham gia?

Khi hoàn thành, nhóm nền tảng có một đường cơ sở về thời gian, mức tự phục vụ và cảm nhận của lập trình viên. Lặp lại cùng phương pháp sau mỗi thay đổi quan trọng sẽ giúp xác định liệu golden path có ngày càng dễ tìm, dễ dùng và dễ tự khôi phục khi gặp lỗi hay không.

