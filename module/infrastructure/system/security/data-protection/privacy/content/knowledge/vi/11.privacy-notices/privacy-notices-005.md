# Quyền của chủ thể dữ liệu

Một học viên đọc thông báo quyền riêng tư của nền tảng học trực tuyến và thấy câu “Chúng tôi tôn trọng quyền riêng tư của bạn”. Nhưng họ không tìm được cách xem dữ liệu đã lưu, sửa hồ sơ sai, rút lựa chọn tiếp thị hoặc yêu cầu xử lý dữ liệu khi ngừng học. Bộ phận hỗ trợ chuyển yêu cầu qua nhiều nhóm, còn hệ thống chỉ có một nút “Xóa tài khoản” không liên kết với kho phân tích và nhà cung cấp. **Thông báo quyền riêng tư có câu chữ tích cực chưa đủ để quyền của chủ thể thực sự được thực hiện.**

Bài thuộc chương **Thông báo quyền riêng tư** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Chủ đề là **quyền của chủ thể dữ liệu**: nội dung các quyền, cách giải thích trong thông báo sao cho dễ hiểu, cách tiếp nhận và thực hiện yêu cầu, cũng như các kiểm soát và bằng chứng xuyên vòng đời dữ liệu cá nhân. Nội dung liên hệ với xác định mục đích, giảm thu thập, lawful basis, sự đồng ý, chia sẻ, lưu giữ, xóa dữ liệu, đánh giá tác động quyền riêng tư và *Privacy by Design*.

> **Nguyên tắc:** Thông báo không chỉ kể tên quyền mà cần chỉ rõ **quyền nào có thể áp dụng, chủ thể gửi yêu cầu ở đâu, tổ chức xác minh và xử lý ra sao, phạm vi hoặc ngoại lệ nào có thể có và cách theo dõi kết quả**. Có trang chính sách nhưng không có quy trình thực thi là một khoảng trống quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Nêu các nhóm quyền của chủ thể dữ liệu và phân biệt khuôn khổ Việt Nam với GDPR.
2. Giải thích quyền được biết, xem/truy cập, yêu cầu cung cấp, chỉnh sửa, rút đồng ý, hạn chế, phản đối và xóa theo ngữ cảnh.
3. Nhận biết quyền chuyển dữ liệu và quyền liên quan quyết định tự động trong GDPR, không đồng nhất với các quyền được diễn đạt khác ở Việt Nam.
4. Viết phần “Quyền của bạn” cho privacy notice bằng ngôn ngữ minh bạch và hướng dẫn thực hiện cụ thể.
5. Thiết kế quy trình tiếp nhận, xác minh, phân loại, đối chiếu pháp luật, thực hiện, đối soát và phản hồi.
6. Phân tích quyền trong hệ thống có nhiều mục đích, nhiều kho, bản sao lưu và bên nhận dữ liệu.
7. Xây kiểm thử bảo vệ quyền, tránh lộ dữ liệu người khác hoặc đánh dấu hoàn tất sai thực tế.

## 2. Chủ thể dữ liệu, bên kiểm soát và bên xử lý

**Chủ thể dữ liệu cá nhân** là cá nhân mà dữ liệu đang được xử lý liên quan đến. Ở nền tảng học tập, đó có thể là người đăng ký, học viên, giảng viên, người liên hệ hỗ trợ hoặc người có tên/thông tin trong một bản ghi.

**Quyền của chủ thể** là những quyền được pháp luật quy định để cá nhân được biết, yêu cầu hoặc tìm kiếm biện pháp bảo vệ liên quan đến dữ liệu của mình, trong những điều kiện cụ thể.

| Vai trò | Ví dụ | Vai trò trong thực hiện quyền |
| --- | --- | --- |
| Chủ thể | Học viên yêu cầu xem điểm và thông tin hồ sơ | Nêu yêu cầu, thực hiện xác minh phù hợp khi cần |
| Bên kiểm soát | Đơn vị quyết định mục đích quản lý khóa học | Xác định điều kiện, tổ chức tiếp nhận, xử lý và phản hồi |
| Bên kiểm soát và xử lý | Đơn vị vừa quyết định mục đích vừa trực tiếp vận hành hệ thống | Thực hiện trách nhiệm theo khuôn khổ luật áp dụng |
| Bên xử lý (*processor*) | Nhà cung cấp email hoặc hạ tầng theo chỉ dẫn | Hỗ trợ xử lý yêu cầu trong phạm vi trách nhiệm |
| Bên kiểm soát độc lập | Đối tác có mục đích sử dụng riêng | Chịu trách nhiệm riêng đối với hoạt động của họ |
| Nhiều bên đồng kiểm soát nếu có | Hai đơn vị cùng quyết định một hoạt động | Phân công và phối hợp để chủ thể không bị bỏ sót |

Không nên bắt học viên hiểu cấu trúc hệ thống để tìm đúng bộ phận nhận yêu cầu. Thông báo cần cung cấp **đầu mối liên hệ rõ ràng** và quy trình nội bộ để điều phối.

### 2.1. Quyền không phải chức năng giao diện đơn lẻ

- Nút “Chỉnh sửa hồ sơ” có thể chỉ sửa bản ghi giao diện, không cập nhật nhà cung cấp.
- Nút “Tải dữ liệu” có thể chỉ tải thông tin tài khoản, bỏ qua dữ liệu liên quan ở các kho khác.
- Nút “Xóa” có thể chỉ gắn cờ ẩn, chưa xử lý cache, search, analytics hoặc bản sao lưu.
- Một mục đích tiếp thị có thể ngừng khi người dùng rút đồng ý, nhưng một chứng từ vẫn cần lưu theo nghĩa vụ độc lập hợp lệ.

**Bảo vệ quyền phải đi qua toàn bộ luồng dữ liệu**, không chỉ trang cá nhân.

## 3. Phân biệt các hệ thống pháp luật trước khi liệt kê quyền

Một privacy notice có thể phục vụ nhiều khu vực pháp lý. Không nên sao chép danh sách quyền ở một nước rồi tuyên bố tất cả người dùng đều có cùng nội dung, điều kiện và thủ tục.

### 3.1. Việt Nam: Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15

Luật số **91/2025/QH15** có hiệu lực từ **01/01/2026**. **Khoản 1 Điều 4** nêu các nhóm quyền của chủ thể dữ liệu cá nhân:

- **Được biết** về hoạt động xử lý dữ liệu cá nhân.
- **Đồng ý hoặc không đồng ý**, yêu cầu **rút lại sự đồng ý**.
- **Xem, chỉnh sửa hoặc yêu cầu chỉnh sửa** dữ liệu cá nhân.
- **Yêu cầu cung cấp, xóa, hạn chế xử lý** và **gửi yêu cầu phản đối** xử lý dữ liệu cá nhân.
- **Khiếu nại, tố cáo, khởi kiện, yêu cầu bồi thường thiệt hại** theo pháp luật.
- **Yêu cầu cơ quan có thẩm quyền hoặc bên liên quan thực hiện biện pháp bảo vệ** dữ liệu cá nhân theo pháp luật.

Danh sách trên là khung nhận biết. Cần xem **điều kiện, trình tự, ngoại lệ và quy định chuyên ngành** cho từng quyền. Luật còn quy định nghĩa vụ của chủ thể dữ liệu; một quyền không phải giấy phép tiết lộ dữ liệu của người khác.

**Nghị định 356/2025/NĐ-CP**, có hiệu lực từ **01/01/2026**, có các nội dung hướng dẫn thực hiện quyền, thủ tục và thời hạn tương ứng. Không nên tự giả định mọi loại yêu cầu đều có cùng một thời hạn hoặc cùng một cơ chế gia hạn.

### 3.2. GDPR: các quyền theo Chương III

Theo **GDPR**, Chương III (đặc biệt **Điều 12–22**) nêu yêu cầu minh bạch và các quyền: được thông tin, truy cập, chỉnh sửa, xóa, hạn chế, chuyển dữ liệu, phản đối và các quyền liên quan quyết định chỉ dựa trên xử lý tự động trong điều kiện quy định.

| Nhóm quyền | Việt Nam — Luật 91/2025 | GDPR — quy định tham chiếu |
| --- | --- | --- |
| Biết việc xử lý | Điều 4 và nghĩa vụ thông tin liên quan | Điều 12–14 về minh bạch và thông tin |
| Xem / truy cập / cung cấp | Điều 4 và thủ tục tương ứng | Điều 15 về truy cập |
| Chỉnh sửa | Điều 4 | Điều 16 |
| Xóa | Điều 4, điều kiện liên quan | Điều 17, có giới hạn/ngoại lệ |
| Hạn chế | Điều 4 và các điều kiện cụ thể | Điều 18 |
| Phản đối | Điều 4, quyền gửi yêu cầu phản đối | Điều 21, phụ thuộc căn cứ/mục đích |
| Rút đồng ý | Điều 4 và quy định liên quan | Điều 7(3) đối với xử lý dựa trên consent |
| Chuyển dữ liệu | Không đồng nhất với quyền yêu cầu cung cấp | Điều 20, có điều kiện áp dụng |
| Quyết định tự động | Xem yêu cầu tại luật áp dụng | Điều 22, có điều kiện cụ thể |
| Khiếu nại và biện pháp bảo vệ | Điều 4 và pháp luật liên quan | Các cơ chế ở Chương VIII và điều khác |

**Không tự coi những tên quyền giống nhau là có cùng điều kiện.** Ví dụ, quyền chuyển dữ liệu theo GDPR không phải mọi yêu cầu tải dữ liệu thông thường; phạm vi cũng không nhất thiết bao gồm mọi dữ liệu suy luận của hệ thống.

## 4. Quyền được biết: mục tiêu trọng tâm của privacy notice

Quyền được biết giúp người dùng hiểu **ai xử lý dữ liệu nào, để làm gì và điều gì xảy ra tiếp theo**. Một thông báo hữu ích cần trả lời các câu hỏi tương ứng với nghĩa vụ áp dụng:

| Câu hỏi của người dùng | Nội dung nên thể hiện rõ |
| --- | --- |
| Ai chịu trách nhiệm? | Tổ chức, vai trò và kênh liên hệ có hiệu lực |
| Thu thập dữ liệu gì? | Nhóm dữ liệu và nguồn, kể cả dữ liệu tự ghi nhận nếu liên quan |
| Xử lý để làm gì? | Mục đích cụ thể, phân biệt vận hành, an ninh, phân tích, tiếp thị |
| Dựa trên điều kiện nào? | Lawful basis hoặc điều kiện theo luật thực sự áp dụng |
| Ai nhận dữ liệu? | Bên xử lý và bên nhận có mục đích riêng khi liên quan |
| Lưu đến khi nào? | Thời hạn hoặc tiêu chí lưu giữ, ngoại lệ nếu có |
| Quyền nào được thực hiện? | Danh sách phù hợp với khu vực, căn cứ, điều kiện |
| Thực hiện bằng cách nào? | Kênh liên hệ, trang quản lý, quy trình cơ bản |
| Có quyết định/phân tích tự động đáng kể không? | Thông tin và bảo đảm tương ứng khi pháp luật yêu cầu |
| Có thể khiếu nại ở đâu? | Đầu mối và cơ chế phù hợp với khuôn khổ áp dụng |

Không nên chỉ viết “chúng tôi sử dụng dữ liệu để nâng cao trải nghiệm” nếu thực tế dùng dữ liệu học tập để xây hồ sơ quảng cáo hoặc chia sẻ kết quả cho đối tác.

### 4.1. Thông báo theo lớp

Một thiết kế dễ tiếp cận thường gồm:

1. **Thông báo ngay tại điểm thu**: nội dung chính và lựa chọn liên quan.
2. **Trang privacy notice đầy đủ**: mục đích, dữ liệu, bên nhận, lưu giữ, quyền, liên hệ.
3. **Trung tâm quyền riêng tư**: xem lựa chọn, gửi yêu cầu và theo dõi trạng thái.
4. **Giải thích theo ngữ cảnh**: vì sao điểm thi được dùng để cấp chứng chỉ hoặc vì sao cần thông tin thanh toán.

Lớp ngắn là cách trình bày, không phải lý do bỏ thông tin bắt buộc. Nội dung phải nhất quán giữa giao diện, API, tài liệu và thực tế.

## 5. Quyền xem, truy cập và yêu cầu cung cấp

Người học muốn biết nền tảng đang có thông tin gì về mình. Một trang hồ sơ có thể hiển thị email và tên nhưng dữ liệu còn nằm ở nhiều nơi:

- Kho bài làm, điểm, chứng chỉ và tiến độ.
- Ticket hỗ trợ, lịch sử trao đổi.
- Event tương tác liên kết được bằng ID.
- Kho thống kê, object storage, search index, bản xuất.
- Nhà cung cấp email hoặc đối tác được chia sẻ trong phạm vi trách nhiệm.

Cần đánh giá **phạm vi quyền và dữ liệu có liên quan**, không mặc định phải cung cấp mọi log thô hoặc dữ liệu thuộc người khác. Khi quyền áp dụng, phải có cách tổng hợp thông tin theo phạm vi, kiểm tra quyền truy cập và tạo phản hồi dễ hiểu.

### 5.1. Những điểm cần kiểm thử

- API trả dữ liệu của đúng học viên và đúng tenant không?
- Có bỏ sót dữ liệu ở kho mới hoặc qua mã giả danh không?
- Một ticket có thông tin người thứ ba có cần che/lược bớt không?
- File xuất có bảo vệ quyền truy cập và hạn tải thích hợp không?
- Nội dung dữ liệu dẫn xuất có thuộc phạm vi theo luật đang áp dụng không?
- Nếu không có dữ liệu thuộc phạm vi, phản hồi có giải thích trung thực không?

Một HTTP 200 không đủ chứng minh quyền truy cập đã được thực thi đầy đủ.

## 6. Quyền chỉnh sửa hoặc yêu cầu chỉnh sửa

Người học có thể đổi email, sửa số điện thoại hoặc báo rằng họ tên trên chứng chỉ bị nhập sai. Hệ thống cần phân biệt **sửa dữ liệu hiển thị**, **sửa dữ liệu nguồn**, **sửa bản sao** và **đính chính bản ghi cần bảo toàn lịch sử**.

| Tình huống | Phân tích và hướng xử lý |
| --- | --- |
| Sai số điện thoại | Xác minh phù hợp, sửa thông tin liên hệ, đồng bộ đích |
| Sai tên trên chứng chỉ | Kiểm tra hồ sơ gốc, sửa/cấp lại theo quy trình có lịch sử |
| Email đã thay đổi | Cập nhật kênh xác thực, thông báo và bản sao liên quan |
| Điểm kiểm tra bị khiếu nại | Có quy trình đối soát, không tự ghi đè kết quả không kiểm chứng |
| Dữ liệu ở DB đúng nhưng CRM sai | Điều phối chỉnh sửa theo vai trò bên nhận và xác nhận thực hiện |
| Bài làm nhóm có nhiều học viên | Không làm ảnh hưởng trái phạm vi đến dữ liệu người khác |

Sửa dữ liệu cá nhân không có nghĩa xóa luôn mọi dấu vết phục vụ nghĩa vụ hợp lệ; phần lịch sử cần có mục đích, quyền truy cập và thời hạn riêng.

## 7. Quyền rút đồng ý và quản lý lựa chọn

Một học viên muốn **dừng bản tin giới thiệu khóa mới** nhưng vẫn học khóa đã mua. Điều này đòi hỏi phân biệt mục đích và căn cứ xử lý:

- Thông báo vận hành khóa học cần được đánh giá theo điều kiện riêng.
- Gửi quảng cáo dựa trên consent, nếu có, cần theo đúng phạm vi đồng ý đang có hiệu lực.
- Việc rút đồng ý cho một mục đích không tự động xóa mọi dữ liệu có căn cứ hợp lệ khác.
- Không được dùng dữ liệu còn tồn tại cho một mục đích khác làm đường vòng tiếp tục tiếp thị đã bị dừng.

**Giao diện rõ không đủ nếu backend vẫn xử lý sai.** Kiểm tra cả queue, job gửi email, SDK, CRM và hệ thống phân tích.

### 7.1. Lỗi trạng thái cũ

Ví dụ: danh sách gửi tin tạo lúc 09:00, người dùng thay đổi lựa chọn có hiệu lực lúc 09:05, worker gửi lúc 09:20. Nếu việc gửi cần bị dừng, worker phải kiểm tra trạng thái có hiệu lực **ở điểm dùng dữ liệu** hoặc có cơ chế tương đương; không chỉ tin snapshot lúc xếp lịch.

Cách thay đổi/rút, hiệu lực và ngoại lệ cần theo pháp luật áp dụng. Không mặc định mọi thay đổi đều có cùng hiệu lực hồi tố.

## 8. Quyền hạn chế xử lý và phản đối

Hạn chế xử lý có thể có nghĩa dữ liệu vẫn được giữ có kiểm soát nhưng **không tiếp tục sử dụng cho một số hoạt động**. Phản đối là yêu cầu về việc không tiếp tục xử lý trong phạm vi và điều kiện của luật liên quan.

Ví dụ:

- Học viên cho rằng một kết quả đánh giá sai, đề nghị hạn chế dùng nó trong quá trình xác minh.
- Người dùng gửi yêu cầu phản đối một hoạt động lập hồ sơ quảng cáo.
- Tổ chức có nghĩa vụ giữ một chứng từ nhưng không có lý do tiếp tục dùng nó để tiếp thị.

Không nên xử lý mọi yêu cầu này bằng một nút “xóa toàn bộ”, cũng không nên phản hồi “không thể xóa nên không làm gì được”.

| Trạng thái nghiệp vụ | Ý nghĩa | Cần kiểm soát |
| --- | --- | --- |
| `pending_review` | Đang xác minh hoặc đánh giá quyền | Mốc xử lý, biện pháp tạm thời nếu cần |
| `restricted_for_purpose` | Hạn chế một hoạt động theo quyết định | API, ETL, job và bên nhận không tiếp tục dùng ngoài phạm vi |
| `objected` | Có yêu cầu phản đối | Phân tích điều kiện phản đối và kết quả phải áp dụng |
| `consent_withdrawn` | Đồng ý đã rút trong phạm vi có hiệu lực | Ngừng xử lý dựa trên đồng ý đó |
| `processing_ended` | Một mục đích đã kết thúc | Lưu giữ, xóa/hủy hoặc hạn chế phần còn lại |

Tên trạng thái chỉ là thiết kế minh họa; không thay thế quyết định pháp lý.

## 9. Quyền yêu cầu xóa và giới hạn hợp lệ

Nút “Xóa tài khoản” có thể là điểm tiếp nhận, không phải bằng chứng dữ liệu đã bị hủy trên mọi hệ thống.

Một tài khoản có thể tồn tại ở:

- Kho định danh và token đăng nhập.
- Kho bài làm, tiến độ, chứng chỉ.
- Hệ thống hỗ trợ, CRM và nhà gửi thông báo.
- Cache, search index, object storage, event log.
- Warehouse/feature store, file CSV và bản xuất cho bên nhận.
- Backup/snapshot và kho chứng từ giao dịch.

**Không phải mọi bản ghi đều có cùng hành động.** Có dữ liệu đủ điều kiện xóa, phần cần hạn chế và phần cần giữ theo nghĩa vụ hợp lệ. Yêu cầu phải được đánh giá theo mục đích, loại dữ liệu, vai trò các bên, pháp luật và phạm vi thực tế.

### 9.1. Thông báo về quyền xóa nên nêu

- Cách gửi yêu cầu và xác minh phù hợp.
- Khả năng có ngoại lệ hoặc giới hạn theo luật.
- Cách tổ chức thông báo kết quả, phần còn lại và lý do khi không thực hiện toàn bộ.
- Cơ chế phối hợp với bên xử lý khi liên quan.
- Thực tế vòng đời backup và cách ngăn dữ liệu bị phục hồi ngoài phạm vi.

Tránh hứa “xóa vĩnh viễn mọi dữ liệu ngay lập tức” khi hệ thống không làm được hoặc còn nghĩa vụ lưu giữ; tránh viện lý do backup để bỏ qua mọi nghĩa vụ.

## 10. Những quyền theo GDPR cần nói riêng

### 10.1. Chuyển dữ liệu (*data portability*)

GDPR Điều 20 quy định quyền chuyển dữ liệu trong những điều kiện nhất định. Khi áp dụng, cần xem phạm vi, căn cứ xử lý, phương thức xử lý và định dạng dữ liệu có cấu trúc, thông dụng, đọc được bằng máy.

Ví dụ JSON/CSV có schema rõ có thể hữu ích, nhưng cần bảo vệ kênh tải và dữ liệu người khác. **Không đồng nhất tự động quyền này với yêu cầu cung cấp dữ liệu theo luật Việt Nam**, vì điều kiện và mục tiêu pháp lý có thể khác.

### 10.2. Quyết định chỉ dựa trên xử lý tự động

GDPR Điều 22 có quy định cho những quyết định chỉ dựa trên xử lý tự động gây tác động pháp lý hoặc tương tự đáng kể. Một hệ thống gợi ý bài học không tự nhiên thuộc cùng mức với quyết định tự động bác bỏ ứng viên, nhưng phải đánh giá bối cảnh thực tế.

Nếu có tính năng ảnh hưởng đáng kể đến cá nhân, privacy notice và quy trình có thể cần giải thích thông tin và biện pháp bảo vệ tương ứng theo luật áp dụng. Không ghi “không dùng thuật toán quyết định” nếu hệ thống thật đang dùng.

## 11. Viết phần “Quyền của bạn” dễ hiểu

Một phần tốt gồm:

1. **Quyền và điều kiện:** nêu quyền theo pháp luật áp dụng, tránh hứa quá phạm vi.
2. **Hướng dẫn thực hiện:** kênh, nơi đăng nhập, cách liên hệ khi không còn tài khoản.
3. **Quy trình phản hồi:** xác minh hợp lý, thời hạn/điều kiện/ngoại lệ và kênh khiếu nại khi áp dụng.

### 11.1. Mẫu diễn đạt để tùy biến

> **Quyền của bạn đối với dữ liệu cá nhân**
>
> Tùy pháp luật và hoàn cảnh xử lý, bạn có thể xem hoặc yêu cầu cung cấp thông tin liên quan đến dữ liệu cá nhân của mình, yêu cầu chỉnh sửa dữ liệu không chính xác, gửi yêu cầu xóa hoặc hạn chế xử lý, phản đối một hoạt động xử lý và thay đổi hoặc rút sự đồng ý đối với những hoạt động dựa trên sự đồng ý. Bạn có thể gửi yêu cầu qua **[kênh liên hệ quyền riêng tư]** hoặc sử dụng **[trang quản lý quyền riêng tư]**.
>
> Chúng tôi có thể cần xác minh phù hợp để bảo vệ dữ liệu của bạn và người khác. Một số yêu cầu có điều kiện hoặc ngoại lệ theo pháp luật; nếu có giới hạn, chúng tôi sẽ giải thích phạm vi và cách xử lý phù hợp. Bạn có thể sử dụng kênh liên hệ hoặc cơ chế khiếu nại theo quy định áp dụng.

Đây là **mẫu học tập**, không phải văn bản pháp lý có thể đăng nguyên xi. Khi triển khai phải thay placeholder bằng kênh có thật, bổ sung những quyền/thông tin bắt buộc, thời hạn cụ thể phù hợp và mô tả đúng khả năng xử lý của tổ chức.

### 11.2. Những câu nên tránh

| Câu | Vấn đề | Cách diễn đạt khác |
| --- | --- | --- |
| “Bạn có toàn quyền với dữ liệu” | Dễ hứa vượt quyền và ngoại lệ | Nêu quyền cụ thể, điều kiện và cách liên hệ |
| “Liên hệ nếu có vấn đề” | Thiếu kênh rõ | Địa chỉ/form/kênh hiện hành và cách gửi yêu cầu |
| “Chúng tôi sẽ xóa ngay mọi dữ liệu” | Không phản ánh nhiều kho và nghĩa vụ lưu giữ | Nêu quy trình đánh giá/xử lý đúng phạm vi |
| “Chúng tôi không chia sẻ dữ liệu” | Có thể có processor hoặc bên nhận | Mô tả đúng vai trò và loại chia sẻ |
| “Mọi yêu cầu được xử lý sau 30 ngày” | Thời hạn có thể khác theo quyền và luật | Dùng thời hạn riêng đã xác minh |
| “Bạn có mọi quyền của GDPR” | Không đúng cho mọi người dùng/khu vực | Trình bày theo phạm vi pháp luật áp dụng |

## 12. Trung tâm quyền riêng tư giúp biến thông báo thành thao tác

| Chức năng | Người dùng làm gì | Kiểm soát phía sau |
| --- | --- | --- |
| Xem hồ sơ | Kiểm tra thông tin cơ bản | Đọc đúng chủ thể/tenant và mục đích |
| Cập nhật liên hệ | Đổi email hoặc số điện thoại | Xác minh phù hợp, đồng bộ các đích |
| Lựa chọn tiếp thị | Thay đổi từng mục đích/kênh | Consent registry, worker, CRM và SDK |
| Yêu cầu truy cập/cung cấp | Gửi yêu cầu, nhận dữ liệu theo phạm vi áp dụng | Điều phối nhiều kho, bảo vệ file xuất |
| Yêu cầu chỉnh sửa | Nêu dữ liệu sai | Quy trình xác minh, cập nhật nguồn/bản sao |
| Yêu cầu xóa/hạn chế/phản đối | Chỉ ra mục đích hoặc tập dữ liệu | Phân tích điều kiện, ngoại lệ, thực thi |
| Theo dõi trạng thái | Biết yêu cầu đang ở bước nào | Ticket ID, trạng thái thực tế, deadline |
| Liên hệ/khiếu nại | Gửi phản hồi hoặc thắc mắc | Kênh hoạt động, chủ sở hữu và phản hồi |

Cần hỗ trợ **người không còn đăng nhập**, thiết bị di động, khả năng tiếp cận (trình đọc màn hình, bàn phím, nhãn rõ ràng) và kênh thay thế phù hợp. Không được chỉ thiết kế cho người có tài khoản đang hoạt động.

## 13. Quy trình xử lý yêu cầu quyền

```mermaid
flowchart TD
    A["Chủ thể đọc thông báo và gửi yêu cầu"] --> B["Tiếp nhận, ghi mã và thời điểm"]
    B --> C["Phân loại quyền, phạm vi, luật áp dụng"]
    C --> D["Xác minh danh tính / thẩm quyền tương xứng"]
    D --> E["Tra data map: mục đích, kho, bên nhận"]
    E --> F["Đánh giá điều kiện, ngoại lệ, dữ liệu người khác"]
    F --> G["Lập kế hoạch và thực thi từng đích"]
    G --> H["Đối soát kết quả, retry/khắc phục"]
    H --> I["Phản hồi đúng phạm vi và lưu bằng chứng tối thiểu"]
```

Các bước:

1. **Tiếp nhận:** ghi loại yêu cầu, mốc, kênh và mã tham chiếu, tránh thu thừa.
2. **Xác minh:** bảo đảm người yêu cầu có quyền; không tiết lộ tồn tại tài khoản không cần thiết.
3. **Phân loại:** quyền có thể bị gộp trong cùng một câu; phân tích riêng từng phần.
4. **Xác định luật/điều kiện:** xem căn cứ xử lý, quyền của chủ thể, ngoại lệ, thời hạn.
5. **Tìm dữ liệu:** truy vết database, analytics, log liên quan, backup và bên nhận.
6. **Thực thi:** xem/cung cấp/chỉnh sửa/hạn chế/xóa hoặc xử lý phản đối và consent.
7. **Đối soát:** theo dõi trạng thái từng đích, không nhầm nhận yêu cầu với hoàn thành.
8. **Phản hồi:** nêu kết quả, ngoại lệ có lý do và kênh tiếp theo.
9. **Bảo vệ bằng chứng:** phân quyền, tối thiểu hóa và retention riêng.

### 13.1. Mô hình trạng thái

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verification: Cần xác minh
    Verification --> Assessment: Đã xác minh
    Received --> Assessment: Đã có căn cứ xác minh
    Assessment --> NeedInfo: Cần làm rõ hợp lý
    NeedInfo --> Assessment: Có thông tin
    Assessment --> InProgress: Đã xác định scope
    InProgress --> Reconcile: Có kết quả từng đích
    Reconcile --> Completed: Tất cả điều kiện đóng đạt
    Reconcile --> Partial: Còn lỗi hoặc ngoại lệ
    Partial --> InProgress: Khắc phục / retry
    Completed --> [*]
```

**Không đánh dấu `completed`** nếu còn kho bắt buộc chưa xử lý hoặc processor mới chỉ nhận yêu cầu. Trường hợp có ngoại lệ hợp lệ cần trạng thái/giải thích riêng, không tự biến thành “đã xóa hết”.

## 14. Xác minh danh tính mà không tạo rào cản quá mức

Một kẻ giả mạo có thể yêu cầu xuất điểm hoặc xóa chứng chỉ của người khác. Do đó xác minh rất quan trọng, nhưng yêu cầu ảnh giấy tờ cho mọi thao tác cũng có thể tạo rủi ro.

| Vấn đề | Cách tiếp cận tương xứng |
| --- | --- |
| Yêu cầu xuất dữ liệu nhạy cảm | Xác thực đủ tin cậy trước khi cung cấp |
| Người đã đóng tài khoản | Có phương án xác minh khác không bắt buộc đăng nhập |
| Mã học viên trùng hoặc tenant khác | Kiểm soát bản ghi và scope phía server |
| Người đại diện | Kiểm tra quyền đại diện theo luật và trường hợp cụ thể |
| Đổi email liên hệ | Không chỉ tin vào email cũ chưa còn được kiểm soát |
| Yêu cầu qua hỗ trợ | Không gửi dữ liệu trực tiếp tới email tự khai chưa kiểm chứng |
| Thu ảnh giấy tờ | Chỉ khi cần thiết, bảo vệ và xử lý theo vòng đời rõ |

Cần phân biệt **người yêu cầu biết hệ thống có tài khoản** với **người có quyền truy cập dữ liệu của tài khoản đó**. Thông báo lỗi hoặc xác minh không nên làm lộ dữ liệu không cần thiết.

## 15. Trẻ em, người đại diện và dữ liệu của nhiều người

Nền tảng học tập có thể có trẻ em hoặc một bài làm nhóm. Phải đánh giá yêu cầu riêng về trẻ, người đại diện, độ tuổi và quyền của những người khác theo luật áp dụng.

Ví dụ:

- Phụ huynh gửi yêu cầu liên quan trẻ: cần xác định thẩm quyền và phạm vi.
- Học viên A xin xuất cuộc trò chuyện nhóm có email và số điện thoại của B, C: không tự cấp mọi thông tin.
- Một chứng chỉ chứa thông tin của giảng viên và học viên: cân nhắc việc cung cấp/che thông tin theo quyền và điều kiện.

Có thể cần cung cấp **một phần dữ liệu đã che**, yêu cầu xác minh bổ sung hợp lý hoặc giải thích ngoại lệ. Không mặc định từ chối mọi yêu cầu chỉ vì có dữ liệu người khác.

## 16. Phối hợp giữa các kho và bên thứ ba

```mermaid
flowchart LR
    R["Rights request portal"] --> O["Rights orchestrator"]
    O --> I[("Identity DB")]
    O --> L[("Learning DB")]
    O --> S["Search / object storage"]
    O --> A[("Analytics / warehouse")]
    O --> P["Email provider / CRM / processor"]
    O --> B["Backup lifecycle"]
    I --> V["Đối soát và phản hồi"]
    L --> V
    S --> V
    A --> V
    P --> V
    B --> V
```

Một **data map** nên ghi cho từng đích: dữ liệu, mục đích, khóa tra cứu, bên chịu trách nhiệm, khả năng sửa/xóa, điều kiện lưu giữ và cách xác minh kết quả.

### 16.1. Backup không được biến thành lý do bỏ qua quyền

Backup có thể bất biến hoặc không xóa từng bản ghi được. Cần quản lý vòng đời, hạn chế truy cập và quy trình restore có đối soát những yêu cầu đã xử lý sau snapshot, tránh dữ liệu bị “hồi sinh” phục vụ ngoài phạm vi.

Việc quyền cụ thể đòi hỏi xử lý đến mức nào ở backup phụ thuộc pháp luật, hợp đồng, công nghệ và tình huống. Không nên cam kết “đã xóa ngay khỏi mọi backup” khi chưa xác minh.

### 16.2. Bên nhận: phân biệt đã gửi và đã hoàn tất

- `requested`: đã gửi yêu cầu cho bên xử lý.
- `acknowledged`: bên nhận đã tiếp nhận.
- `completed`: bên nhận xác nhận đã xử lý theo phạm vi.
- `verified`: đã có bằng chứng/đối soát cần thiết để kết luận.

Với bên kiểm soát độc lập, cần phân định trách nhiệm riêng; không mặc định mình có thể ra lệnh xóa mọi dữ liệu họ kiểm soát. Với processor, cần cơ chế chỉ dẫn, hỗ trợ và xác nhận theo hợp đồng/pháp luật.

## 17. Mô hình dữ liệu để theo dõi yêu cầu

Ví dụ phiếu công việc **giả lập**, không chứa dữ liệu người dùng thật:

```yaml
requestId: DSAR-DEMO-001
subjectRef: scoped-subject-key
rightType: access
receivedAt: "2026-11-20T08:00:00Z"
jurisdiction: reviewed_case_context
verification:
  status: verified
  evidenceRef: scoped-verification-reference
assessment:
  status: approved_for_scope
  policyVersion: rights-v3
targets:
  - system: identity_database
    action: collect_eligible_data
    status: queued
  - system: learning_database
    action: collect_eligible_data
    status: queued
  - system: analytics_warehouse
    action: check_applicability
    status: queued
response:
  channel: authenticated_portal
  status: not_sent
```

Bản ghi thực tế cần phân quyền, thời hạn lưu, người chủ trì và các quyết định ngoại lệ. Không cho client tự khai `verification.status = verified` hoặc tự sửa loại quyền để lấy dữ liệu người khác.

### 17.1. Những trường bằng chứng tối thiểu

- Mã yêu cầu, loại quyền, mốc tiếp nhận, kênh.
- Kết quả xác minh, không lưu thừa giấy tờ định danh.
- Phạm vi hoạt động xử lý và dữ liệu liên quan.
- Kết luận về điều kiện, ngoại lệ và nguồn quyết định.
- Trạng thái từng kho/bên nhận, thời điểm kết quả và lỗi.
- Bằng chứng phản hồi, giải thích và bước tiếp theo.
- Phiên bản chính sách/quy trình áp dụng.

**Audit cũng có thể là dữ liệu cá nhân** nếu có ID liên kết được. Không biến hệ thống ghi nhận yêu cầu xóa thành kho chứa bản sao mọi dữ liệu cần xóa.

## 18. Ví dụ TypeScript: cổng kiểm soát quy trình

Ví dụ này minh họa việc **xác minh và đánh giá phạm vi trước khi tạo nhiệm vụ**, không phải hệ thống tự động xác định kết luận pháp lý.

```ts
type Right = "access" | "rectify" | "erase" | "restrict";

type RightsRequest = {
  requestId: string;
  subjectRef: string;
  tenantId: string;
  right: Right;
  verification: "pending" | "verified";
  assessment: "pending" | "approved" | "limited";
};

type Task = {
  target: string;
  action: "collect" | "correct" | "delete" | "restrict";
  status: "queued" | "completed" | "failed" | "not_applicable";
};

const actionByRight: Record<Right, Task["action"]> = {
  access: "collect",
  rectify: "correct",
  erase: "delete",
  restrict: "restrict",
};

function planTasks(
  request: RightsRequest,
  approvedTargets: readonly string[],
): Task[] {
  if (request.verification !== "verified") {
    throw new Error("Request subject not verified");
  }
  if (request.assessment !== "approved") {
    throw new Error("Rights scope requires assessment");
  }

  // Đích phải do backend lấy từ data map/chính sách đã duyệt.
  return approvedTargets.map((target) => ({
    target,
    action: actionByRight[request.right],
    status: "queued",
  }));
}

function allTargetsResolved(tasks: readonly Task[]): boolean {
  return tasks.every(
    (t) => t.status === "completed" || t.status === "not_applicable",
  );
}
```

**Giới hạn:**

- Pháp luật áp dụng và ngoại lệ được quyết định trước, không suy ra từ `right`.
- `not_applicable` phải có giải thích đã xác minh, không phải nhãn dùng để đóng ticket.
- Hệ thống sản xuất cần kiểm tra xác thực, quyền từng bản ghi/tenant, idempotency, retry, outbox, định danh liên kết, kênh xuất an toàn và dữ liệu của người khác.
- Quyền có điều kiện/hạn chế cần mô hình đánh giá riêng, không bị bỏ qua chỉ vì trạng thái khác `approved`.
- Kết quả một service không chứng minh mọi kho đã xử lý.
- `allTargetsResolved` chỉ có ích khi danh sách đích là **đầy đủ và đã được xác minh**.

## 19. Ma trận kiểm thử thông báo và thực hiện quyền

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| RIGHTS-01 | Người dùng không tìm thấy phần quyền | Kiểm tra UX thất bại; phải có đường truy cập dễ tìm |
| RIGHTS-02 | Link gửi yêu cầu bị hỏng | Test fail; kênh tiếp nhận phải hoạt động |
| RIGHTS-03 | Người đã đóng tài khoản gửi yêu cầu | Có kênh và phương án xác minh thay thế |
| RIGHTS-04 | Người A yêu cầu dữ liệu B | Không lộ thông tin ngoài thẩm quyền |
| RIGHTS-05 | Người dùng sửa email | Thay đổi đúng nguồn, đồng bộ đích được phép |
| RIGHTS-06 | Điểm thi bị khiếu nại | Có quy trình xác minh/đính chính có kiểm soát |
| RIGHTS-07 | Rút consent tiếp thị | Job, queue và vendor ngừng xử lý theo phạm vi có hiệu lực |
| RIGHTS-08 | Rút tiếp thị nhưng tài khoản học hợp lệ | Không xóa/hạn chế quá phạm vi |
| RIGHTS-09 | Yêu cầu xóa có chứng từ lưu giữ hợp lệ | Phân tích ngoại lệ, giữ tối thiểu phần cần thiết |
| RIGHTS-10 | DB đã xóa nhưng search còn dữ liệu | Workflow chưa kết luận hoàn tất |
| RIGHTS-11 | Backup cũ được restore | Không hồi sinh dữ liệu đã được xử lý ngoài phạm vi |
| RIGHTS-12 | Vendor mới báo tiếp nhận | Chưa tự chuyển trạng thái thành thực hiện xong |
| RIGHTS-13 | Bài nộp nhóm có dữ liệu B, C | Không xuất toàn bộ dữ liệu người khác |
| RIGHTS-14 | Người đại diện gửi yêu cầu cho trẻ | Xác minh thẩm quyền theo điều kiện áp dụng |
| RIGHTS-15 | Người dùng thay đổi mục đích trong request | Backend kiểm tra scope, không tin tham số tự khai |
| RIGHTS-16 | Yêu cầu truy cập có nhiều kho | Truy vết dữ liệu theo data map và phạm vi |
| RIGHTS-17 | Tải file dữ liệu qua link công khai | Bị chặn; kiểm soát kênh, thời hạn truy cập |
| RIGHTS-18 | Mục đích mới không có trong privacy notice | Trigger review và cập nhật nội dung |
| RIGHTS-19 | Worker mất kết nối giữa chừng | Retry an toàn, lưu trạng thái bền vững |
| RIGHTS-20 | Trang quyền không dùng được bằng bàn phím | Kiểm tra accessibility thất bại |
| RIGHTS-21 | Đối tác có mục đích độc lập | Phân định trách nhiệm, không tự cam kết thay đối tác |
| RIGHTS-22 | Một yêu cầu bao gồm xem và xóa | Phân loại, thực hiện theo phạm vi và thời hạn riêng |
| RIGHTS-23 | GDPR portability được chấp nhận | Cung cấp đúng phạm vi/định dạng phù hợp và an toàn |
| RIGHTS-24 | Dashboard báo hoàn tất còn task lỗi | Không đạt tiêu chí đóng yêu cầu |
| RIGHTS-25 | Kết quả AI tự động có tác động lớn nhưng notice ghi không có | Review điều kiện, sửa nội dung và biện pháp bảo vệ |

Kiểm tra trên dữ liệu giả lập nhiều người/tenant để tránh xâm phạm thật. Không chỉ nhìn response HTTP: cần xác minh dữ liệu thực được cung cấp, thay đổi hoặc xóa đúng phạm vi.

## 20. Thời hạn, phản hồi và trách nhiệm giải trình

Thời hạn xử lý có thể khác theo loại yêu cầu, pháp luật, yếu tố xác minh, độ phức tạp, bên xử lý và các điều kiện gia hạn. **GDPR Điều 12** và **Nghị định 356/2025/NĐ-CP của Việt Nam** có quy định cần được đối chiếu cụ thể, không nên áp một cấu hình chung như `dueInDays = 30` cho mọi yêu cầu.

Các mốc cần quản trị:

| Mốc | Ý nghĩa |
| --- | --- |
| Tiếp nhận | Xác định thời điểm nhận và loại yêu cầu |
| Xác minh | Biết thông tin cần thiết đã đủ chưa, tránh hỏi thừa |
| Phân tích luật/phạm vi | Tính đúng deadline/điều kiện theo quyền cụ thể |
| Giao việc tới đích | Không bỏ sót nơi dữ liệu được lưu/xử lý |
| Có kết quả từng đích | Phân biệt nhận lệnh, thực hiện và kiểm chứng |
| Gia hạn hoặc giới hạn nếu hợp lệ | Có lý do và thông báo phù hợp |
| Trả lời chủ thể | Phản ánh đúng trạng thái và quyền liên quan |
| Đóng hồ sơ | Đã đối soát mọi phần cần xử lý hoặc có kết luận hợp lệ |

Không hứa “mọi yêu cầu trong 24 giờ” nếu luật hoặc hệ thống thực tế không cho phép bảo đảm. Không trì hoãn chỉ vì thiếu một bộ phận chịu trách nhiệm rõ ràng.

### 20.1. Chỉ số vận hành

- Số yêu cầu theo loại quyền và trạng thái.
- Tuổi yêu cầu đang chờ và số trường hợp nguy cơ quá hạn.
- Tỷ lệ yêu cầu cần xác minh bổ sung và lý do.
- Tỷ lệ hoàn tất đúng phạm vi theo từng kho/bên nhận.
- Số yêu cầu bị xử lý thiếu, lỗi retry hoặc phục hồi dữ liệu sau xóa.
- Tỷ lệ phản hồi có giải thích khi có ngoại lệ.
- Số lỗi UI, link hỏng, biểu mẫu khó sử dụng.
- Tỷ lệ yêu cầu có bằng chứng tối thiểu nhưng không chứa dữ liệu thừa.

## 21. Tình huống xuyên suốt: người học yêu cầu xem, sửa và ngừng dùng dữ liệu

**Bối cảnh:** Học viên A có tài khoản, điểm, bài làm, ticket hỗ trợ và tham gia bản tin tiếp thị. Họ yêu cầu: “Cho tôi biết hệ thống lưu gì, sửa email sai và đừng dùng điểm học tập để quảng cáo nữa.”

### 21.1. Không gộp ba yêu cầu làm một

| Phần yêu cầu | Nhóm quyền/cơ chế cần xét | Việc phải làm |
| --- | --- | --- |
| Biết và xem dữ liệu | Được biết, xem/truy cập/yêu cầu cung cấp theo luật áp dụng | Xác minh; tra kho; tổng hợp đúng phạm vi |
| Sửa email | Chỉnh sửa/yêu cầu chỉnh sửa | Kiểm tra thông tin; cập nhật nguồn và bên nhận liên quan |
| Ngừng dùng điểm để quảng cáo | Rút đồng ý/hạn chế/phản đối hoặc kiểm tra mục đích và căn cứ, tùy trường hợp | Xác định đang xử lý theo điều kiện nào; ngừng luồng phải dừng; đối soát |

### 21.2. Những dữ liệu có thể cần tra

| Kho | Dữ liệu có liên quan | Cần kiểm tra |
| --- | --- | --- |
| `identity_db` | Email, tài khoản | Xác minh, sửa và bảo vệ kênh liên hệ |
| `learning_db` | Điểm, bài làm | Quyền truy cập, mục đích học tập độc lập |
| `support_service` | Ticket, dữ liệu người khác | Che thông tin nếu cần, xử lý đúng phạm vi |
| `analytics_warehouse` | Sự kiện/mã giả danh | Tính liên kết và hoạt động quảng cáo |
| `email_processor` | Danh sách email | Đồng bộ sửa/đổi lựa chọn, xác nhận kết quả |
| `marketing_crm` | Phân khúc/quảng cáo | Rà soát mục đích, bên nhận, ngừng sử dụng phù hợp |
| `backup_archive` | Snapshot | Vòng đời, khôi phục không tạo lại sai trạng thái |

### 21.3. Phản hồi minh họa

> Chúng tôi đã tiếp nhận yêu cầu liên quan đến dữ liệu cá nhân của bạn. Để bảo vệ thông tin, chúng tôi sẽ xác minh yêu cầu theo phương thức phù hợp, sau đó xử lý từng phần: cung cấp thông tin trong phạm vi áp dụng, kiểm tra và cập nhật email, đánh giá việc sử dụng điểm học tập cho mục đích quảng cáo. Chúng tôi sẽ thông báo kết quả hoặc lý do giới hạn theo thời hạn quy định và kênh liên hệ đã công bố.

Đây là thông điệp **tiếp nhận**, không phải xác nhận tất cả dữ liệu đã được sửa, xóa hoặc ngừng dùng. Chỉ phản hồi “đã hoàn tất” khi có kết quả đối soát thực tế.

## 22. Những phản mẫu phổ biến

| Phản mẫu | Vấn đề | Cải thiện |
| --- | --- | --- |
| “Chúng tôi tôn trọng mọi quyền” | Không giải thích quyền hoặc cách thực hiện | Nêu quyền cụ thể và đầu mối |
| “Có privacy policy là đủ” | Thiếu năng lực xử lý yêu cầu | Quy trình và hệ thống thực thi |
| “Tất cả người dùng đều có mọi quyền của GDPR” | Không đúng phạm vi luật và điều kiện | Phân biệt luật và ngoại lệ |
| “Tất cả phải đăng nhập mới gửi yêu cầu” | Bỏ sót người đã mất tài khoản | Kênh xác minh thay thế |
| “Luôn gửi ảnh giấy tờ” | Thu thêm dữ liệu không cần | Xác minh tương xứng |
| “Rút đồng ý tức xóa mọi hồ sơ” | Có thể xóa quá phạm vi | Tách mục đích, căn cứ và nghĩa vụ |
| “Đã gửi lệnh xóa là đã xóa” | Bỏ sót kho/bên nhận | Đối soát, retry, phản hồi đúng |
| “Đã xóa ở UI” | Backend, cache, backup còn | Kiểm tra thực tế xuyên hệ thống |
| “Mọi quyền có deadline giống nhau” | Có thể không đúng luật | Theo dõi theo quyền/khuôn khổ |
| “Bên thứ ba có dữ liệu thì hết trách nhiệm” | Không xác định quan hệ các bên | Phân công và phối hợp |
| “Đã xác minh bằng email tự khai” | Có thể lộ dữ liệu người khác | Kiểm tra thẩm quyền trước cung cấp |
| “Cứ trả toàn bộ ticket” | Có dữ liệu người khác | Đánh giá scope và redaction |
| “Giữ đầy đủ bản sao vào audit” | Tạo kho dữ liệu cá nhân mới | Bằng chứng tối thiểu, retention |
| “Thông báo không cần cập nhật” | Mục đích và quyền thay đổi | Trigger khi product/legal change |

## 23. Checklist kiểm tra privacy notice và hệ thống quyền

- [ ] Có danh sách quyền đúng theo pháp luật áp dụng, không gộp hai khuôn khổ làm một.
- [ ] Thông báo nêu ai chịu trách nhiệm, dữ liệu, mục đích, bên nhận, thời hạn/tiêu chí lưu và kênh liên hệ.
- [ ] Các quyền được diễn giải bằng ngôn ngữ dễ hiểu, có điều kiện/ngoại lệ khi cần.
- [ ] Kênh thực hiện quyền có thật, dễ tìm, có lựa chọn cho người không còn tài khoản.
- [ ] Cơ chế xác minh bảo vệ quyền nhưng không thu dữ liệu quá mức.
- [ ] Có data map chứa nguồn, kho chính, kho dẫn xuất, bên xử lý và bản sao.
- [ ] Truy cập/cung cấp dữ liệu được kiểm tra đúng người, tenant, loại dữ liệu và quyền người khác.
- [ ] Chỉnh sửa dữ liệu có bước xác minh và cập nhật đích liên quan.
- [ ] Rút consent, hạn chế và phản đối được xử lý theo từng mục đích/điều kiện phù hợp.
- [ ] Xóa có kế hoạch xuyên hệ thống, ngoại lệ lưu giữ và xử lý backup.
- [ ] Có người xử lý các yêu cầu liên quan trẻ em/người đại diện.
- [ ] Có trạng thái từng công việc, retry và đối soát thay vì một `done` toàn cục.
- [ ] Deadline theo loại yêu cầu và luật đã được xác minh.
- [ ] Có bằng chứng phản hồi, ngoại lệ và những đích chưa hoàn tất.
- [ ] Log/ticket về yêu cầu không lưu thừa dữ liệu cá nhân.
- [ ] Có test cho cross-tenant, yêu cầu giả mạo, queue cũ, đối tác và restore.
- [ ] Thông báo cập nhật khi sản phẩm, bên nhận, luật hoặc quy tắc lưu giữ thay đổi.
- [ ] Có đánh giá tác động quyền riêng tư khi thay đổi có rủi ro cần xem xét.

## 24. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Vì sao phần “Quyền của bạn” không thể chỉ là một danh sách tên quyền?
2. Nêu bốn nhóm quyền tại Điều 4 Luật 91/2025/QH15, kèm một ví dụ thực hành.
3. Vì sao không thể đồng nhất quyền yêu cầu cung cấp ở Việt Nam với quyền chuyển dữ liệu GDPR?
4. Một nút xóa tài khoản không xử lý backup có đủ để khẳng định mọi dữ liệu đã hủy không?
5. Vì sao người đã đóng tài khoản vẫn cần kênh yêu cầu quyền?
6. Khi chỉnh sửa email, vì sao phải xét cả nhà cung cấp gửi thư?
7. Học viên rút đồng ý quảng cáo nhưng vẫn dùng khóa học. Cần phân biệt những mục đích nào?
8. Một ticket hỗ trợ có thông tin hai người. Cần kiểm tra gì trước khi cung cấp?
9. Khi nào trạng thái `acknowledged` khác `completed` đối với processor?
10. Vì sao thời hạn xử lý yêu cầu phải được quản trị theo loại quyền và luật áp dụng?
11. Nếu người đại diện gửi yêu cầu cho trẻ, bước xác minh nào cần được cân nhắc?
12. Một hệ thống đánh giá tự động ảnh hưởng đáng kể tới người học có thể liên quan phần thông báo nào?

### Bài tập thực hành

Giả sử nền tảng có `identity_db`, `learning_db`, `support_service`, `analytics_warehouse`, `email_processor` và `backup_archive`. Một học viên gửi ba yêu cầu: **xem dữ liệu**, **sửa email**, **ngừng dùng tiến độ học để quảng cáo**.

Hãy thực hiện:

1. Tách ba yêu cầu theo nhóm quyền/cơ chế, nêu điều kiện cần đánh giá.
2. Lập ma trận **quyền → dữ liệu → kho/bên nhận → hành động → owner → bằng chứng**.
3. Viết đoạn thông báo ngắn có kênh liên hệ và giải thích giới hạn trung thực.
4. Vẽ luồng xác minh và thực thi, trong đó không được cấp dữ liệu của tenant khác.
5. Viết ít nhất sáu ca kiểm thử, gồm cross-tenant, dữ liệu người thứ ba, đồng bộ CRM, worker gửi tin trễ, ID giả danh ở warehouse và đích không phản hồi.
6. Đề xuất trạng thái, chỉ số, trách nhiệm và tiêu chí đóng hồ sơ.
7. Chỉ ra những gì **thông báo đã hứa** và bằng chứng nào chứng minh hệ thống **đã thực hiện đúng**.

**Tiêu chí đánh giá:** Lời giải tốt trả lời được ai có quyền, điều kiện nào áp dụng, chủ thể liên hệ ở đâu, ai xác minh/phê duyệt, dữ liệu nào bị ảnh hưởng và chứng cứ nào cho thấy kết quả thực tế.

## 25. Ghi nhớ và tài liệu tham khảo

- **Quyền của chủ thể phải được giải thích và có thể thực hiện**, không chỉ được nêu trong một văn bản dài.
- **Khung quyền khác nhau giữa các hệ pháp luật.** Chỉ trình bày những quyền, điều kiện và ngoại lệ phù hợp.
- **Xác minh tương xứng** giúp tránh lộ dữ liệu người khác mà không biến thủ tục thành rào cản quá mức.
- **Rút đồng ý, phản đối, hạn chế, truy cập và xóa là những hành động khác nhau**, cần quy trình và kiểm soát đúng phạm vi.
- **Một yêu cầu có thể đi qua nhiều hệ thống và bên nhận.** Data map, retention, đối soát và xử lý backup rất quan trọng.
- **Bằng chứng phải chứng minh kết quả thật.** Đã tiếp nhận, đã giao việc, đã thực hiện và đã xác minh khác nhau.
- **Privacy by Design đưa quyền vào thiết kế từ đầu**, trước khi sản phẩm thu và chia sẻ dữ liệu mới.

**Nguồn chính thức để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), đặc biệt Điều 4 về quyền của chủ thể dữ liệu.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Chương III, Điều 12–22.
4. [European Data Protection Board — Data subject rights](https://www.edpb.europa.eu/topics/key-gdpr-concepts/data-subject-rights_en).

Bài là nội dung học thuật/thiết kế hệ thống, không phải kết luận pháp lý cho một hợp đồng hay tổ chức cụ thể. Khi áp dụng cần kiểm tra văn bản hiện hành, nghĩa vụ chuyên ngành và dữ liệu thực tế.

Khi đánh giá một privacy notice, hãy hỏi: **“Nếu ngày mai học viên muốn xem, sửa, hạn chế hoặc xóa dữ liệu, thông báo có chỉ đường rõ ràng — và hệ thống có tìm, xử lý, đối soát và giải thích được kết quả trên mọi đích liên quan không?”**
