# Scenario testing

Khả năng phục hồi (resilience) thể hiện năng lực của tổ chức trong việc chuẩn bị, duy trì hoạt động thiết yếu, ứng phó và khôi phục khi xảy ra gián đoạn. Kế hoạch liên tục kinh doanh, kế hoạch khôi phục công nghệ, quy trình ứng phó sự cố và hợp đồng với nhà cung cấp đều có thể mô tả cách tổ chức dự định hành động. Tuy nhiên, một kế hoạch được viết đầy đủ chưa chứng minh rằng con người, quy trình, công nghệ và đối tác có thể phối hợp hiệu quả trong tình huống thực tế.

Scenario testing là hoạt động kiểm tra có cấu trúc, sử dụng một tình huống gián đoạn giả định hoặc được kiểm soát để đánh giá khả năng thực hiện các mục tiêu phục hồi. Tổ chức đặt ra bối cảnh, diễn biến và các thông tin được cung cấp theo từng thời điểm; người tham gia phải đưa ra quyết định, kích hoạt quy trình, phối hợp nguồn lực và chứng minh kết quả. Bài kiểm tra có thể diễn ra dưới dạng thảo luận trên bàn, diễn tập quy trình, mô phỏng kỹ thuật, kiểm thử khôi phục thành phần hoặc diễn tập tích hợp nhiều đơn vị.

Scenario testing giúp trả lời những câu hỏi thực tế: ai có quyền tuyên bố sự cố nghiêm trọng; tổ chức biết dịch vụ nào bị ảnh hưởng bằng cách nào; có thể khôi phục trong thời gian mục tiêu không; dữ liệu sau khôi phục có đáp ứng điểm khôi phục yêu cầu không; nhà cung cấp có phối hợp đúng cam kết không; và ai quyết định ưu tiên khi nhiều dịch vụ cùng bị gián đoạn. Kết quả kiểm tra cần dẫn đến bằng chứng, phát hiện, hành động khắc phục và quyết định chấp nhận rủi ro có trách nhiệm.

## 1. Scenario testing là gì?

Scenario testing là cách kiểm tra năng lực phục hồi thông qua một kịch bản có mục tiêu, phạm vi, điều kiện, diễn biến và tiêu chí đánh giá được xác định trước. Kịch bản mô tả một hoặc nhiều sự kiện có thể làm gián đoạn hoạt động, cùng các tác động và quyết định mà tổ chức cần xử lý.

Một bài kiểm tra thường có:

- **Mục tiêu:** Năng lực hoặc giả định nào cần được xác minh.
- **Phạm vi:** Đơn vị, quy trình, hệ thống, địa điểm, nhà cung cấp và nhóm người tham gia.
- **Kịch bản:** Sự kiện khởi phát, diễn biến, tác động và các điều kiện liên quan.
- **Inject:** Thông tin, sự kiện hoặc thay đổi được đưa vào trong lúc diễn tập để kiểm tra phản ứng.
- **Người tham gia:** Người ra quyết định, đội thực hiện, người quan sát và người điều phối.
- **Tiêu chí thành công:** Kết quả có thể quan sát và bằng chứng dùng để đánh giá.
- **Kết quả:** Quyết định, khoảng trống, thời gian, hành động và bài học.

Kịch bản kiểm tra không nhất thiết phải dự đoán chính xác sự cố tiếp theo. Mục tiêu là thử thách những giả định quan trọng bằng một tình huống hợp lý, có tác động đủ lớn để kiểm tra năng lực. Kịch bản cần đủ thực tế để người tham gia có thể ra quyết định, đồng thời được giới hạn để bài kiểm tra an toàn và có thể đánh giá.

### 1.1. Phân biệt scenario, exercise và test

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Scenario | Mô tả tình huống giả định hoặc được kiểm soát | Vùng đám mây chính không khả dụng trong khi dữ liệu giao dịch đang được ghi |
| Exercise | Hoạt động có tổ chức để người tham gia thực hành phản ứng | Nhóm vận hành, nghiệp vụ và nhà cung cấp cùng tham gia diễn tập |
| Test | Hoạt động xác minh một năng lực hoặc kết quả cụ thể | Khôi phục bản sao lưu và đo thời gian, điểm dữ liệu phục hồi |
| Inject | Thông tin được đưa vào theo diễn biến | Trung tâm hỗ trợ nhận nhiều cuộc gọi; nhà cung cấp báo thời gian khôi phục chưa xác định |
| Observation | Điều người quan sát ghi nhận được | Người chỉ huy chưa xác định được ai có quyền ưu tiên giao dịch |
| Finding | Khoảng trống được phân tích từ quan sát và tiêu chí | Danh sách liên hệ khẩn cấp không có người dự phòng |

Trong thực tế, các thuật ngữ có thể được sử dụng khác nhau giữa tổ chức. Điều quan trọng là quy trình nội bộ định nghĩa rõ hoạt động nào chỉ kiểm tra kiến thức và quyết định, hoạt động nào thực sự xác minh kỹ thuật hoặc khả năng vận hành.

### 1.2. Scenario testing trong quản trị rủi ro

Scenario testing kết nối đánh giá rủi ro với bằng chứng vận hành. Risk assessment xác định điều gì có thể xảy ra và mức tác động; kế hoạch phục hồi xác định tổ chức dự định làm gì; scenario testing kiểm tra liệu cách làm đó có khả thi trong điều kiện được mô phỏng hay không.

Kết quả có thể làm thay đổi đánh giá xác suất, tác động, hiệu quả kiểm soát hoặc rủi ro còn lại. Ví dụ, tổ chức có thể cho rằng một dịch vụ sẽ được phục hồi trong bốn giờ, nhưng thử nghiệm cho thấy việc cấp quyền truy cập khẩn cấp và khôi phục khóa mã hóa cần nhiều thời gian hơn. Giả định về thời gian phục hồi khi đó cần được điều chỉnh.

## 2. Mục tiêu và giá trị của kiểm tra theo kịch bản

Một chương trình scenario testing nên đặt mục tiêu cụ thể, gắn với dịch vụ, rủi ro và năng lực cần xác minh:

- **Xác minh khả năng duy trì hoạt động:** Đánh giá quy trình thay thế, năng lực thủ công, mức dịch vụ tối thiểu và thứ tự ưu tiên.
- **Kiểm tra quyết định và chỉ huy:** Xác minh thẩm quyền tuyên bố sự cố, kích hoạt kế hoạch, phân bổ nguồn lực và chuyển cấp.
- **Kiểm tra phối hợp:** Đánh giá việc trao đổi giữa nghiệp vụ, CNTT, an toàn thông tin, pháp chế, truyền thông, nhà cung cấp và lãnh đạo.
- **Kiểm tra phục hồi công nghệ:** Xác minh backup, khôi phục dữ liệu, chuyển vùng, dự phòng, cấu hình và phụ thuộc.
- **Đánh giá nhà cung cấp:** Kiểm tra đầu mối liên hệ, cam kết dịch vụ, khả năng cung cấp thông tin và phương án thay thế.
- **Xác minh thông tin và liên lạc:** Kiểm tra danh sách liên hệ, kênh dự phòng, thông điệp và quy trình thông báo.
- **Phát hiện phụ thuộc ẩn:** Nhận diện dịch vụ, nhân sự, thiết bị, dữ liệu hoặc bên thứ ba mà kế hoạch chưa tính đến.
- **Cải thiện kế hoạch:** Chuyển phát hiện thành hành động có người phụ trách, thời hạn và bằng chứng đóng.

Một bài kiểm tra có thể có nhiều mục tiêu, nhưng nên chọn một số ít mục tiêu chính để tập trung quan sát. Nếu cố kiểm tra mọi năng lực trong một buổi, người tham gia dễ bị quá tải và kết quả khó phân tích.

## 3. Các khái niệm phục hồi cần dùng khi thiết kế kịch bản

Kịch bản phải gắn với mục tiêu phục hồi của hoạt động hoặc dịch vụ. Các khái niệm sau giúp xác định tiêu chí:

### 3.1. Business Impact Analysis

Business Impact Analysis (BIA) xác định hoạt động nào quan trọng, tác động tăng lên thế nào khi hoạt động bị gián đoạn, và cần khôi phục trong điều kiện nào. BIA thường ghi nhận:

- Hoạt động nghiệp vụ và dịch vụ hỗ trợ.
- Mức độ quan trọng và tác động theo thời gian.
- Phụ thuộc vào con người, địa điểm, công nghệ, dữ liệu và nhà cung cấp.
- Mức dịch vụ tối thiểu có thể chấp nhận trong thời gian gián đoạn.
- Thời gian gián đoạn tối đa có thể chịu đựng.
- Nhu cầu và thứ tự khôi phục.

Scenario testing cần dùng kết quả BIA để chọn dịch vụ, phạm vi và tiêu chí. Một dịch vụ có tác động tăng nhanh theo thời gian cần được kiểm tra với diễn biến và thời lượng phù hợp.

### 3.2. MTPD, RTO và RPO

| Thuật ngữ | Ý nghĩa | Cách sử dụng trong kiểm tra |
|---|---|---|
| MTPD / MAO | Thời gian gián đoạn tối đa mà hoạt động có thể chịu đựng trước khi hậu quả trở nên không thể chấp nhận | Xác định giới hạn cuối cần tránh vượt qua |
| RTO | Mục tiêu thời gian khôi phục dịch vụ hoặc hoạt động về mức đã xác định | Đo thời gian từ mốc kích hoạt được quy định đến khi đạt mức dịch vụ phục hồi |
| RPO | Mục tiêu điểm khôi phục, thể hiện mức mất dữ liệu tối đa tính theo thời gian | So sánh thời điểm dữ liệu phục hồi với thời điểm gián đoạn |
| Minimum service level | Mức năng lực tối thiểu cần duy trì trong thời gian phục hồi | Xác định dịch vụ có đủ chức năng thiết yếu hay chỉ mới khởi động được |

RTO thường phải nhỏ hơn MTPD để còn khoảng đệm cho kiểm tra, ổn định và khôi phục hoạt động. RTO không chỉ là thời gian máy chủ bật lại; cần định nghĩa dịch vụ đã sẵn sàng cho nghiệp vụ ở mức nào. RPO cũng không phải thời gian khôi phục hệ thống. Nó mô tả mức dữ liệu có thể mất, tính theo thời điểm dữ liệu.

Ví dụ, RTO bốn giờ và RPO mười lăm phút nghĩa là tổ chức đặt mục tiêu đưa dịch vụ trở lại mức hoạt động đã xác định trong bốn giờ, đồng thời dữ liệu phục hồi không cũ hơn quá mười lăm phút so với mốc gián đoạn được thống nhất. Bài kiểm tra phải xác định cách đo, điểm bắt đầu, nguồn thời gian và điều kiện kết thúc.

### 3.3. Mức dịch vụ tối thiểu và thứ tự phục hồi

Trong sự cố diện rộng, không phải mọi chức năng đều có thể khôi phục cùng lúc. Tổ chức cần xác định:

- Chức năng thiết yếu phải hoạt động trước.
- Mức năng lực tối thiểu chấp nhận được.
- Nhóm người dùng hoặc giao dịch được ưu tiên.
- Các dịch vụ kỹ thuật phải phục hồi trước do phụ thuộc.
- Điều kiện chuyển từ chế độ thủ công hoặc dự phòng về hoạt động bình thường.

Scenario testing cần kiểm tra cả việc ra quyết định ưu tiên và khả năng thực hiện thứ tự đó.

## 4. Các loại scenario testing

Độ sâu của bài kiểm tra có thể tăng dần từ thảo luận đến kiểm tra phục hồi thực tế. Chọn hình thức dựa trên mục tiêu, mức rủi ro, độ trưởng thành, chi phí và tác động vận hành.

| Hình thức | Cách thực hiện | Năng lực có thể đánh giá | Giới hạn chính |
|---|---|---|---|
| Tabletop exercise | Người tham gia thảo luận cách xử lý theo các inject | Nhận biết, quyết định, vai trò, liên lạc và phối hợp | Không chứng minh hệ thống kỹ thuật thực sự khôi phục được |
| Walkthrough | Đi từng bước qua kế hoạch, danh sách liên hệ và quy trình | Tính đầy đủ, tính nhất quán và khả năng hiểu kế hoạch | Ít tạo áp lực về thời gian và tương tác thực tế |
| Functional exercise | Nhóm thực hiện vai trò và nhiệm vụ trong môi trường điều phối | Phối hợp, quy trình, chuyển cấp và bàn giao | Có thể không kiểm tra năng lực kỹ thuật thật |
| Simulation | Dùng mô hình hoặc môi trường mô phỏng để tái hiện trạng thái và diễn biến | Quyết định trong điều kiện thay đổi, phụ thuộc và giới hạn nguồn lực | Kết quả phụ thuộc độ chính xác của mô hình |
| Component recovery test | Khôi phục một thành phần như database, backup hoặc identity service | Khả năng phục hồi kỹ thuật và đạt RTO/RPO thành phần | Không chứng minh toàn bộ dịch vụ đầu cuối hoạt động |
| Integrated recovery test | Kiểm tra nhiều thành phần và quy trình phụ thuộc cùng nhau | Khôi phục dịch vụ từ đầu đến cuối | Cần điều phối, chuẩn bị và kiểm soát rủi ro cao hơn |
| Failover / failback test | Chuyển sang môi trường dự phòng rồi quay lại môi trường chính | Khả năng chuyển vùng, đồng bộ và trở về bình thường | Có thể ảnh hưởng người dùng hoặc dữ liệu nếu không kiểm soát |
| Full-scale exercise | Mô phỏng hoạt động thực tế với nhiều đơn vị và đối tác | Năng lực tổng thể và khả năng phối hợp | Tốn nguồn lực, rủi ro vận hành và khó tổ chức thường xuyên |

Không nên gọi một cuộc họp tabletop là “đã kiểm thử khôi phục” nếu chưa thực hiện khôi phục kỹ thuật. Báo cáo phải mô tả đúng hình thức, phạm vi và giới hạn của bài kiểm tra.

### 4.1. Chọn cấp độ kiểm tra theo rủi ro

- Hệ thống ít trọng yếu có thể bắt đầu bằng walkthrough hoặc tabletop.
- Dịch vụ quan trọng cần functional exercise và kiểm tra một số năng lực kỹ thuật.
- Dịch vụ trọng yếu cần kiểm tra tích hợp, backup/restore, chuyển vùng hoặc failover theo kế hoạch được phê duyệt.
- Phụ thuộc nhà cung cấp quan trọng cần có bài kiểm tra phối hợp hoặc bằng chứng thử nghiệm phù hợp từ nhà cung cấp.

Tổ chức nên tăng dần độ phức tạp khi kế hoạch, đội ngũ và môi trường đã sẵn sàng. Một bài full-scale chưa được chuẩn bị có thể gây gián đoạn thật hoặc làm mất bằng chứng cần thiết.

## 5. Chọn và xây dựng kịch bản

Kịch bản nên bắt nguồn từ đánh giá rủi ro, BIA, sự cố đã xảy ra, thay đổi môi trường và phụ thuộc của dịch vụ. Không nên chỉ chọn tình huống dễ diễn tập hoặc lặp lại cùng một kịch bản hàng năm.

### 5.1. Tiêu chí chọn kịch bản

Đánh giá mỗi kịch bản theo:

- Mức tác động đến mục tiêu và hoạt động trọng yếu.
- Khả năng xảy ra và mức phơi bày.
- Thời gian tổ chức có thể chịu đựng gián đoạn.
- Mức độ phụ thuộc vào nhà cung cấp hoặc dịch vụ dùng chung.
- Độ khó trong việc phát hiện, quyết định và khôi phục.
- Mức độ chưa được kiểm tra trước đây.
- Khả năng tạo ra bằng chứng có ích.
- Rủi ro và chi phí khi thực hiện bài kiểm tra.

Ưu tiên các kịch bản có thể kiểm tra nhiều giả định quan trọng nhưng vẫn có mục tiêu rõ. Ví dụ, sự cố mất danh tính trung tâm có thể ảnh hưởng đăng nhập, quyền quản trị, pipeline triển khai và khôi phục; kịch bản này kiểm tra được nhiều phụ thuộc mà một sự cố máy chủ đơn lẻ không thể hiện.

### 5.2. Thành phần của một kịch bản

Một scenario document nên có:

1. **Tên và mã kịch bản:** Mã duy nhất để liên kết với risk register và kế hoạch.
2. **Mục tiêu kiểm tra:** Năng lực hoặc giả định cần xác minh.
3. **Bối cảnh:** Hoạt động, hệ thống, địa điểm và thời gian.
4. **Sự kiện khởi phát:** Điều gì khiến gián đoạn bắt đầu.
5. **Diễn biến:** Các thay đổi theo thời gian, phạm vi và mức độ.
6. **Tác động:** Dữ liệu, khách hàng, giao dịch, dịch vụ, con người và nghĩa vụ bị ảnh hưởng.
7. **Phụ thuộc:** Danh tính, mạng, DNS, nhà cung cấp, nhân sự, địa điểm, khóa và dữ liệu.
8. **Giả định và giới hạn:** Điều kiện được coi là đúng và phần không kiểm tra.
9. **Injects:** Thông tin sẽ được đưa vào để tạo quyết định hoặc thay đổi diễn biến.
10. **Hành động mong đợi:** Quyết định, quy trình hoặc kiểm soát cần được thực hiện.
11. **Tiêu chí thành công:** Kết quả, thời gian, chất lượng và bằng chứng.
12. **Điều kiện dừng:** Khi nào phải dừng bài kiểm tra để bảo vệ hoạt động thật.

### 5.3. Viết kịch bản có tính thực tế

Một kịch bản tốt mô tả những gì người tham gia biết tại từng thời điểm, không tiết lộ trước toàn bộ lời giải. Inject cần cung cấp đủ thông tin để hành động, nhưng có thể giữ lại một số dữ kiện để kiểm tra cách nhóm tìm kiếm và xác minh.

Ví dụ, thay vì viết “vùng đám mây bị lỗi, hãy chuyển sang vùng dự phòng”, có thể cung cấp các diễn biến:

- Người dùng báo không thể đăng nhập.
- Hệ thống giám sát cho thấy lỗi tăng nhưng chưa xác định nguyên nhân.
- Nhà cung cấp thông báo một vùng dịch vụ bị suy giảm.
- Nhóm vận hành phát hiện một dịch vụ phụ thuộc vẫn đang chạy ở vùng bị ảnh hưởng.
- Dữ liệu giữa hai vùng có độ trễ đồng bộ.
- Bộ phận nghiệp vụ yêu cầu ưu tiên một nhóm giao dịch.

Những thông tin này buộc người tham gia đánh giá tác động, xác định thẩm quyền, kiểm tra dữ liệu và quyết định thời điểm chuyển vùng.

## 6. Thiết kế inject và nhịp diễn tập

Inject là dữ kiện, yêu cầu hoặc sự kiện được người điều phối đưa vào theo trình tự. Inject có thể là tin nhắn, cuộc gọi mô phỏng, dashboard, báo cáo nhà cung cấp, yêu cầu của khách hàng hoặc thay đổi trạng thái kỹ thuật trong môi trường kiểm thử.

### 6.1. Một inject cần có gì?

- Thời điểm dự kiến đưa vào.
- Nội dung người tham gia nhận được.
- Người hoặc kênh gửi.
- Nhóm nhận.
- Quyết định hoặc hành động muốn quan sát.
- Bằng chứng người quan sát cần ghi.
- Điều kiện tiếp theo tùy theo phản ứng của người tham gia.

### 6.2. Inject mở và inject có điều kiện

Inject mở được đưa vào theo lịch đã định, bất kể người tham gia phản ứng thế nào. Inject có điều kiện chỉ được đưa vào khi nhóm đạt hoặc không đạt một mốc nhất định. Cách thứ hai giúp bài kiểm tra thích ứng với diễn biến và tạo cơ hội đánh giá quyết định.

### 6.3. Tăng dần độ phức tạp

Có thể bắt đầu bằng một sự kiện đơn lẻ rồi đưa thêm áp lực:

- Sự cố kéo dài hơn dự kiến.
- Dữ liệu phục hồi không đạt RPO.
- Người ra quyết định chính không liên lạc được.
- Kênh liên lạc thông thường bị gián đoạn.
- Nhà cung cấp chưa thể xác nhận thời gian khôi phục.
- Có dấu hiệu dữ liệu bị truy cập trái phép.
- Nguồn lực phải chia sẻ cho hai dịch vụ trọng yếu.

Không nên thêm quá nhiều inject chỉ để làm bài tập khó hơn. Mỗi inject cần kiểm tra một năng lực hoặc giả định đã nêu trong mục tiêu.

## 7. Chuẩn bị và kiểm soát an toàn bài kiểm tra

Trước khi diễn tập, cần đánh giá rủi ro của chính hoạt động kiểm tra. Một bài test có thể gây mất dữ liệu, gián đoạn dịch vụ, kích hoạt cảnh báo thật hoặc tạo nhầm lẫn cho khách hàng và cơ quan bên ngoài nếu không được kiểm soát.

### 7.1. Phê duyệt và phạm vi

Kế hoạch cần ghi:

- Người bảo trợ và người phê duyệt.
- Hệ thống, môi trường, tài khoản và đơn vị nằm trong phạm vi.
- Hoạt động được phép và hoạt động bị cấm.
- Thời gian, cửa sổ kiểm tra và người trực.
- Nhà cung cấp hoặc bên thứ ba cần phối hợp.
- Kênh liên lạc thật và kênh chỉ dùng cho mô phỏng.
- Điều kiện dừng, người có quyền dừng và quy trình quay lui.

Kiểm thử tác động đến môi trường sản xuất cần được đánh giá và phê duyệt riêng. Không thực hiện thao tác phá hủy, xóa dữ liệu, mã hóa dữ liệu thật hoặc ngắt kết nối trọng yếu nếu chưa có phê duyệt cụ thể, biện pháp bảo vệ và kế hoạch phục hồi được xác minh.

### 7.2. Môi trường và dữ liệu

Ưu tiên môi trường mô phỏng hoặc bản sao được kiểm soát. Dùng dữ liệu giả lập hoặc đã được xử lý phù hợp; tránh sao chép dữ liệu cá nhân thật nếu không cần. Tách thông tin liên lạc diễn tập khỏi kênh thông báo thật để tránh gây hoang mang.

Nếu cần kiểm tra khôi phục từ backup thật, xác định rõ bản sao được sử dụng, quyền truy cập, nơi khôi phục, kiểm tra toàn vẹn và cách ngăn dữ liệu phục hồi ghi đè lên dữ liệu sản xuất.

### 7.3. Điều kiện dừng và quay lui

Bài kiểm tra phải dừng khi:

- Có dấu hiệu ảnh hưởng đến dịch vụ hoặc khách hàng ngoài phạm vi đã duyệt.
- Dữ liệu thật có nguy cơ bị mất, thay đổi hoặc tiết lộ.
- Cảnh báo cho thấy một sự cố thực đang diễn ra.
- Nhà cung cấp hoặc đội vận hành yêu cầu dừng vì điều kiện an toàn.
- Hết cửa sổ kiểm tra hoặc không còn người có thẩm quyền giám sát.
- Không thể bảo đảm phương án quay lui.

Người điều phối cần có kênh liên hệ khẩn cấp và quyền dừng bài test. Sau khi dừng, phải xác nhận trạng thái hệ thống, dữ liệu và hoạt động trước khi kết thúc.

## 8. Tiêu chí đánh giá và đo kết quả

Tiêu chí cần được xác định trước để kết quả không phụ thuộc vào cảm nhận sau diễn tập. Có thể chia thành các nhóm:

### 8.1. Tiêu chí thời gian

- Thời gian phát hiện và xác nhận sự cố.
- Thời gian tuyên bố cấp độ và kích hoạt kế hoạch.
- Thời gian liên hệ được người có thẩm quyền.
- Thời gian khôi phục chức năng thiết yếu.
- Thời gian phục hồi dữ liệu và xác minh tính nhất quán.
- Thời gian chuyển sang phương án thủ công hoặc môi trường dự phòng.

Phải định nghĩa rõ mốc bắt đầu và kết thúc. Ví dụ, RTO có thể bắt đầu từ thời điểm sự cố được xác nhận hoặc thời điểm kích hoạt kế hoạch theo định nghĩa nội bộ. Nếu không thống nhất, số đo giữa các bài kiểm tra không thể so sánh.

### 8.2. Tiêu chí chất lượng

- Quyết định đúng thẩm quyền và được ghi lại.
- Quy trình được kích hoạt đúng điều kiện.
- Vai trò và trách nhiệm được hiểu rõ.
- Kênh liên lạc và danh sách liên hệ hoạt động.
- Dữ liệu phục hồi đạt yêu cầu toàn vẹn và RPO.
- Dịch vụ phục hồi đạt mức chức năng tối thiểu.
- Phụ thuộc được khôi phục theo đúng thứ tự.
- Nhà cung cấp cung cấp thông tin và hỗ trợ theo cam kết.
- Bằng chứng và nhật ký đủ để tái dựng diễn biến.
- Chuyển từ chế độ dự phòng về hoạt động bình thường có kiểm soát.

### 8.3. Đạt, đạt có điều kiện và không đạt

| Kết quả | Cách hiểu | Hành động |
|---|---|---|
| Pass | Đạt các tiêu chí bắt buộc với bằng chứng phù hợp | Ghi nhận kết quả và duy trì kiểm tra theo kế hoạch |
| Conditional pass | Đạt phần lớn mục tiêu nhưng còn khoảng trống có kiểm soát | Giao hành động, chủ sở hữu, hạn hoàn thành và điều kiện theo dõi |
| Fail | Không đạt một hoặc nhiều tiêu chí trọng yếu | Đánh giá rủi ro, lập kế hoạch khắc phục và kiểm tra lại |
| Inconclusive | Không đủ dữ liệu hoặc bài kiểm tra bị gián đoạn nên chưa thể kết luận | Bổ sung bằng chứng hoặc tổ chức lại bài kiểm tra |

Không nên chuyển một bài kiểm tra không đủ bằng chứng thành “pass” chỉ vì không xảy ra sự cố trong lúc diễn tập. Không có lỗi quan sát được không đồng nghĩa năng lực đã được xác minh.

## 9. Thực hiện bài kiểm tra

Một bài scenario testing có thể triển khai theo trình tự:

1. **Briefing:** Nhắc lại mục tiêu, phạm vi, quy tắc an toàn, vai trò và cách liên lạc.
2. **Khởi tạo:** Người điều phối đưa sự kiện ban đầu và ghi thời điểm.
3. **Tiếp nhận:** Người tham gia xác nhận thông tin, phân loại và xác định tác động.
4. **Quyết định:** Nhóm kích hoạt quy trình, phân công, chuyển cấp và chọn phương án.
5. **Inject tiếp theo:** Người điều phối cập nhật diễn biến theo kế hoạch.
6. **Thực hiện:** Người tham gia thực hiện thao tác mô phỏng hoặc kỹ thuật được phê duyệt.
7. **Quan sát:** Người quan sát ghi quyết định, thời gian, bằng chứng và sai lệch.
8. **Kết thúc:** Người điều phối tuyên bố dừng bài kiểm tra và xác nhận an toàn.
9. **Debrief:** Người tham gia chia sẻ điều đã diễn ra, điều khó khăn và giả định chưa đúng.
10. **Báo cáo:** Nhóm tổng hợp kết quả, phát hiện, nguyên nhân và hành động.

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và rủi ro"] --> B["Thiết kế scenario và inject"]
    B --> C["Phê duyệt phạm vi, an toàn và tiêu chí"]
    C --> D["Briefing và chuẩn bị"]
    D --> E["Khởi tạo kịch bản"]
    E --> F["Người tham gia quyết định và hành động"]
    F --> G["Quan sát, ghi thời gian và bằng chứng"]
    G --> H{"Cần inject tiếp?"}
    H -->|Có| I["Đưa diễn biến tiếp theo"]
    I --> F
    H -->|Không| J["Kết thúc an toàn và debrief"]
    J --> K["Báo cáo phát hiện và hành động"]
    K --> L["Khắc phục, xác minh và retest"]
~~~

### 9.1. Vai trò trong buổi diễn tập

- **Exercise sponsor:** Phê duyệt mục tiêu, nguồn lực và mức rủi ro của bài kiểm tra.
- **Exercise director/controller:** Điều phối kịch bản, inject, thời gian và quyết định dừng.
- **Người tham gia:** Thực hiện vai trò và quyết định như trong tình huống được mô phỏng.
- **Evaluator/observer:** Ghi nhận hành vi, thời gian, bằng chứng và đối chiếu tiêu chí.
- **Technical lead:** Quản lý thao tác kỹ thuật được phép và trạng thái an toàn.
- **Safety officer:** Theo dõi nguy cơ ảnh hưởng đến hoạt động thật và yêu cầu dừng khi cần.
- **Scribe:** Ghi timeline, quyết định, người chịu trách nhiệm và câu hỏi còn mở.

Một người có thể đảm nhiệm nhiều vai trò trong bài nhỏ, nhưng người điều phối không nên tự tạo inject rồi tự đánh giá kết quả mà không có ghi nhận độc lập.

## 10. Quan sát, bằng chứng và ghi nhận phát hiện

Người quan sát nên ghi điều thực sự xảy ra thay vì đánh giá chung như “nhóm phối hợp tốt”. Một observation có ích gồm:

- Thời điểm và inject liên quan.
- Người hoặc vai trò phản hồi.
- Hành động hoặc quyết định đã thực hiện.
- Quy trình, tài liệu hoặc hệ thống được sử dụng.
- Thời gian cần để hoàn thành.
- Kết quả quan sát được.
- Tiêu chí liên quan và bằng chứng hỗ trợ.
- Vấn đề, giả định hoặc phụ thuộc chưa được giải quyết.

### 10.1. Phân biệt observation, finding và action

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| Observation | Điều đã quan sát | Nhóm mất 18 phút để tìm danh sách liên hệ của nhà cung cấp |
| Finding | Khoảng trống so với tiêu chí | Danh sách liên hệ khẩn cấp không có vị trí lưu trữ chuẩn và người dự phòng |
| Root cause | Nguyên nhân gốc hoặc yếu tố góp phần | Quy trình cập nhật hợp đồng không kích hoạt rà soát danh sách liên hệ |
| Action | Việc cần làm để xử lý | Gắn cập nhật liên hệ vào quy trình quản lý nhà cung cấp và kiểm tra định kỳ |
| Retest evidence | Bằng chứng xác minh hành động có hiệu quả | Diễn tập lại và liên hệ đúng đầu mối trong thời gian mục tiêu |

### 10.2. Bằng chứng

Bằng chứng có thể gồm timeline, quyết định, biên bản, ảnh chụp màn hình đã được phép, kết quả khôi phục, log, bản ghi kiểm thử, thông tin nhà cung cấp và xác nhận của chủ sở hữu. Cần ghi nguồn, thời điểm, người thu thập, phạm vi và nơi lưu.

Không thu thập dữ liệu cá nhân hoặc thông tin bí mật nhiều hơn mức cần thiết cho đánh giá. Nếu dùng dữ liệu thật trong môi trường kiểm tra, phải áp dụng quyền truy cập và thời hạn lưu giữ phù hợp.

## 11. Đánh giá kết quả và phân tích nguyên nhân

Sau bài kiểm tra, nhóm cần đối chiếu bằng chứng với mục tiêu và tiêu chí. Không nên chỉ tổng hợp số lỗi hoặc số phút; cần xác định vì sao năng lực không đạt và rủi ro nào còn tồn tại.

### 11.1. Phân loại phát hiện

Phát hiện có thể liên quan đến:

- **Con người:** Thiếu kỹ năng, không rõ vai trò, không có người dự phòng hoặc phụ thuộc cá nhân.
- **Quy trình:** Kế hoạch không rõ, bước phê duyệt thiếu, tiêu chí kích hoạt không cụ thể.
- **Công nghệ:** Backup không dùng được, quyền không đủ, cấu hình sai hoặc thiếu giám sát.
- **Dữ liệu:** Bản sao không đầy đủ, thiếu kiểm tra toàn vẹn hoặc không xác định được nguồn dữ liệu chuẩn.
- **Nhà cung cấp:** Không liên lạc được, không rõ cam kết hoặc thiếu bằng chứng phục hồi.
- **Quản trị:** Thẩm quyền không rõ, nguồn lực không được ưu tiên hoặc ngoại lệ chưa được phê duyệt.

### 11.2. Phân tích nguyên nhân

Có thể dùng kỹ thuật 5 Whys, sơ đồ nguyên nhân – kết quả hoặc phân tích lỗi kiểm soát. Cần phân biệt triệu chứng với nguyên nhân. Ví dụ, “khôi phục chậm” là kết quả; nguyên nhân có thể là thiếu quyền truy cập backup, khóa mã hóa không sẵn có, thứ tự phụ thuộc không đúng hoặc chưa có quy trình xác minh dữ liệu.

Một phát hiện có thể có nhiều nguyên nhân góp phần. Không nên kết luận lỗi do cá nhân nếu vấn đề thực chất xuất phát từ quy trình, quyền hạn hoặc thiết kế hệ thống.

### 11.3. Xếp hạng phát hiện

Mức ưu tiên nên xét:

- Mục tiêu phục hồi hoặc hoạt động trọng yếu bị ảnh hưởng.
- Mức vượt RTO, RPO hoặc MTPD.
- Phạm vi dịch vụ và số lượng bên phụ thuộc.
- Khả năng lặp lại và mức phơi nhiễm.
- Nghĩa vụ pháp lý, hợp đồng và khẩu vị rủi ro.
- Hiệu quả của biện pháp bù đắp hiện tại.

Phát hiện ảnh hưởng đến dịch vụ trọng yếu hoặc làm mất khả năng khôi phục dữ liệu cần được chuyển cấp nhanh theo quy trình quản trị rủi ro.

## 12. Hành động khắc phục và kiểm tra lại

Mỗi phát hiện cần chuyển thành hành động có thể theo dõi. Một action record nên có:

- Mã phát hiện và bài kiểm tra nguồn.
- Mô tả khoảng trống và rủi ro liên quan.
- Nguyên nhân đã xác định hoặc giả thuyết cần kiểm chứng.
- Hành động khắc phục hoặc biện pháp bù đắp.
- Chủ sở hữu, người phối hợp và người phê duyệt.
- Thời hạn và mức ưu tiên.
- Bằng chứng hoàn thành.
- Tiêu chí xác minh và yêu cầu retest.
- Trạng thái và ngày đóng.

Không nên đóng phát hiện chỉ vì đã cập nhật tài liệu hoặc hoàn thành một ticket. Cần xác minh rằng thay đổi giải quyết đúng khoảng trống. Nếu phát hiện liên quan đến khả năng khôi phục, việc retest nên kiểm tra lại kết quả thực tế như thời gian, tính toàn vẹn và khả năng vận hành.

### 12.1. Xử lý rủi ro chưa thể khắc phục ngay

Nếu hành động cần thời gian hoặc chi phí lớn, chủ sở hữu rủi ro cần:

- Đánh giá rủi ro còn lại và hậu quả nếu sự kiện xảy ra.
- Xác định biện pháp bù đắp trong thời gian chờ.
- Đặt thời hạn và mốc kiểm tra.
- Trình người có thẩm quyền chấp nhận nếu vượt phạm vi của nhóm.
- Nêu điều kiện phải dừng dịch vụ hoặc kích hoạt phương án khác.

Việc chấp nhận rủi ro phải có thời hạn hoặc điều kiện rà soát. Không nên để một phát hiện lặp lại qua nhiều kỳ kiểm tra mà không có quyết định quản trị.

## 13. Các nhóm kịch bản phục hồi thường gặp

Kịch bản cần phản ánh rủi ro của tổ chức và các phụ thuộc thực tế. Một thư viện scenario có thể bao gồm:

| Nhóm | Ví dụ tình huống | Năng lực cần kiểm tra |
|---|---|---|
| Ransomware / phá hoại dữ liệu | Hệ thống tệp và một số bản sao lưu bị ảnh hưởng | Cô lập, bảo toàn, khôi phục sạch, kiểm tra dữ liệu và thứ tự phục hồi |
| Mất danh tính trung tâm | Dịch vụ SSO hoặc directory không khả dụng | Truy cập khẩn cấp, danh tính dự phòng, thu hồi phiên và khôi phục xác thực |
| Gián đoạn cloud | Vùng hoặc dịch vụ cloud chính bị suy giảm | Chuyển vùng, phụ thuộc, dữ liệu đồng bộ và phối hợp nhà cung cấp |
| Hỏng hoặc sai lệch dữ liệu | Dữ liệu bị xóa nhầm hoặc cập nhật sai trên diện rộng | Phát hiện, xác định điểm dữ liệu tốt, phục hồi và đối soát |
| Mất kết nối | Đường truyền hoặc DNS không khả dụng | Kết nối dự phòng, phương án thủ công và liên lạc ngoài băng |
| Mất địa điểm | Văn phòng hoặc trung tâm vận hành không thể sử dụng | Làm việc từ xa, địa điểm thay thế, thiết bị và nhân sự |
| Thiếu nhân sự chủ chốt | Người có quyền hoặc kiến thức duy nhất không sẵn sàng | Người thay thế, tài liệu hóa, phân quyền và bàn giao |
| Nhà cung cấp trọng yếu ngừng dịch vụ | Nhà cung cấp SaaS hoặc dịch vụ thanh toán không hoạt động | Phương án thay thế, SLA, xuất dữ liệu và liên lạc |
| Lỗi triển khai | Bản phát hành gây gián đoạn hoặc sai lệch dữ liệu | Rollback, feature flag, phục hồi dữ liệu và phê duyệt thay đổi |
| Sự cố kết hợp | Mất cloud đồng thời kênh liên lạc chính suy giảm | Chỉ huy, ưu tiên, phối hợp nhiều đơn vị và kênh dự phòng |

Không nên xây kịch bản dựa trên một mối đe dọa đơn lẻ nếu tác động thực tế đến từ chuỗi phụ thuộc. Ví dụ, mất vùng cloud có thể kéo theo lỗi DNS, không truy cập được hệ thống danh tính, chậm xác nhận của nhà cung cấp và không thể gửi thông báo cho khách hàng.

## 14. Ví dụ thực hành: Gián đoạn nền tảng CRM trên cloud

Một doanh nghiệp sử dụng CRM SaaS để quản lý khách hàng và yêu cầu hỗ trợ. Dịch vụ tích hợp với hệ thống định danh doanh nghiệp, nền tảng gửi thư điện tử, kho dữ liệu phân tích và nhà cung cấp hỗ trợ. CRM được xếp là dịch vụ quan trọng vì bộ phận hỗ trợ và bán hàng phụ thuộc vào dữ liệu trong đó.

### 14.1. Mục tiêu và tiêu chí

Nhóm muốn kiểm tra:

- Khả năng phát hiện và xác nhận sự cố.
- Thẩm quyền kích hoạt kế hoạch liên tục kinh doanh.
- Khả năng duy trì mức hỗ trợ khách hàng tối thiểu.
- Khả năng lấy dữ liệu cần thiết từ bản xuất hoặc bản sao được phê duyệt.
- Quy trình liên lạc với nhà cung cấp và khách hàng.
- Khả năng khôi phục dịch vụ và đối soát dữ liệu sau gián đoạn.

Giả sử BIA đặt RTO là sáu giờ, RPO là một giờ và mức dịch vụ tối thiểu là tiếp nhận, phân loại và phản hồi yêu cầu ưu tiên. Các mục tiêu này chỉ là giả định của ví dụ; tổ chức thực tế phải dùng mục tiêu đã được phê duyệt.

### 14.2. Diễn biến kịch bản

| Thời điểm mô phỏng | Inject | Hành động cần quan sát |
|---|---|---|
| T+0 | Người dùng không đăng nhập được CRM; dashboard cho thấy lỗi tăng | Xác nhận sự cố, xác định phạm vi và mở hồ sơ |
| T+15 phút | Nhà cung cấp xác nhận một vùng dịch vụ suy giảm, chưa có thời gian phục hồi | Liên hệ đầu mối, xác định mức ảnh hưởng và đánh giá kích hoạt kế hoạch |
| T+30 phút | SSO doanh nghiệp cũng gặp lỗi đồng bộ | Kiểm tra phương án danh tính dự phòng và quyền truy cập khẩn cấp |
| T+60 phút | Bộ phận hỗ trợ nhận lượng lớn yêu cầu; khách hàng ưu tiên cần phản hồi | Kích hoạt quy trình thủ công và ưu tiên dịch vụ |
| T+120 phút | Nhà cung cấp cho biết dữ liệu có thể phục hồi từ bản sao nhưng chưa xác nhận điểm dữ liệu | Đánh giá RPO, yêu cầu bằng chứng và lập phương án đối soát |
| T+240 phút | Một số chức năng đã phục hồi nhưng tích hợp gửi thư chưa hoạt động | Kiểm tra mức dịch vụ tối thiểu, phụ thuộc và truyền thông |
| T+360 phút | CRM hoạt động lại; cần xác minh dữ liệu và các yêu cầu đã xử lý thủ công | Đối soát, kiểm tra tính toàn vẹn và quyết định kết thúc chế độ dự phòng |

### 14.3. Tiêu chí đánh giá

- Sự cố được xác nhận và phân cấp trong thời gian mục tiêu.
- Người có thẩm quyền được liên hệ và quyết định kích hoạt được ghi nhận.
- Nhóm hỗ trợ có thể tiếp nhận yêu cầu bằng phương án thay thế.
- Dữ liệu dùng cho hoạt động tối thiểu có nguồn và quyền truy cập được kiểm soát.
- Nhà cung cấp cung cấp thông tin và cập nhật theo đầu mối đã thống nhất.
- RTO và RPO được đo theo định nghĩa đã phê duyệt.
- Dữ liệu thủ công được đối soát khi CRM phục hồi.
- Không có dữ liệu nhạy cảm bị lưu trong kênh không được phép.

### 14.4. Phát hiện minh họa

Trong diễn tập, nhóm không tìm được bản liên hệ khẩn cấp của nhà cung cấp trong mười phút đầu; người thay thế của quản lý dịch vụ chưa được chỉ định; biểu mẫu thủ công không có mã định danh duy nhất nên việc nhập lại dữ liệu có nguy cơ trùng lặp.

Các hành động có thể gồm cập nhật danh bạ và người dự phòng, bổ sung quy trình liên lạc, thiết kế mã tham chiếu duy nhất cho yêu cầu thủ công, kiểm tra quyền truy cập và diễn tập lại việc đối soát. Chỉ đóng phát hiện sau khi kiểm tra cho thấy quy trình mới hoạt động.

## 15. Kết hợp scenario testing với các quy trình quản trị khác

Scenario testing không hoạt động độc lập. Nó cần dữ liệu và quyết định từ các quy trình khác:

| Quy trình | Kết nối với scenario testing |
|---|---|
| Business Impact Analysis | Cung cấp hoạt động ưu tiên, tác động theo thời gian, MTPD, RTO và RPO |
| Risk assessment | Cung cấp kịch bản rủi ro, giả định, mức ưu tiên và rủi ro còn lại |
| Business Continuity Management | Cung cấp phương án duy trì hoạt động và kế hoạch liên tục |
| Disaster Recovery | Cung cấp phương án khôi phục hạ tầng, ứng dụng và dữ liệu |
| Incident Response | Cung cấp quy trình phát hiện, phân loại, chỉ huy và ứng phó sự cố |
| Crisis Management | Cung cấp thẩm quyền, điều phối lãnh đạo và truyền thông khủng hoảng |
| Vendor Risk | Cung cấp phụ thuộc, cam kết, đầu mối và phương án thay thế nhà cung cấp |
| IAM Governance | Cung cấp quyền khẩn cấp, danh tính dự phòng và quy trình thu hồi |
| Data Governance | Cung cấp phân loại dữ liệu, chủ sở hữu, nguồn và yêu cầu toàn vẹn |
| Change Management | Kiểm soát thay đổi phục vụ bài test và thay đổi phát sinh sau phát hiện |

Sau bài kiểm tra, phát hiện có thể tạo ra yêu cầu thay đổi, rủi ro mới, cập nhật kế hoạch, điều chỉnh hợp đồng hoặc yêu cầu đầu tư. Các liên kết này cần được ghi trong hồ sơ để không bị mất khi kết thúc buổi diễn tập.

## 16. Vai trò và trách nhiệm quản trị

| Vai trò | Trách nhiệm |
|---|---|
| Ban lãnh đạo / sponsor | Phê duyệt mục tiêu, phạm vi, nguồn lực và mức chấp nhận rủi ro |
| Business continuity manager | Duy trì chương trình kiểm tra, lịch diễn tập và liên kết với BIA |
| Chủ sở hữu dịch vụ | Xác định tiêu chí phục hồi, phụ thuộc và mức dịch vụ tối thiểu |
| Incident/crisis commander | Thực hành chỉ huy, phân cấp và điều phối quyết định |
| IT / DR team | Thực hiện và xác minh khôi phục kỹ thuật |
| An toàn thông tin | Đánh giá kịch bản cyber, bảo toàn bằng chứng và rủi ro dữ liệu |
| Chủ sở hữu dữ liệu | Xác nhận tính toàn vẹn, quyền truy cập và mức dữ liệu phục hồi |
| Vendor manager | Điều phối nhà cung cấp và xác minh cam kết |
| Exercise director | Thiết kế, điều phối inject, kiểm soát phạm vi và kết thúc bài test |
| Evaluator / observer | Ghi nhận bằng chứng, thời gian, hành động và sai lệch |
| Risk / compliance | Liên kết phát hiện với khẩu vị rủi ro, nghĩa vụ và quy trình chuyển cấp |

Chủ sở hữu dịch vụ chịu trách nhiệm về năng lực phục hồi của dịch vụ, kể cả khi một số thành phần do nhà cung cấp vận hành. Đội kỹ thuật có thể thực hiện khôi phục, nhưng quyết định chấp nhận mức dịch vụ hoặc rủi ro còn lại cần đúng thẩm quyền.

## 17. Tần suất và sự kiện kích hoạt kiểm tra

Không có một tần suất duy nhất phù hợp cho mọi dịch vụ. Lịch kiểm tra nên dựa trên mức trọng yếu, tốc độ thay đổi, mức phụ thuộc và yêu cầu bên ngoài.

Các yếu tố cần xem xét:

- Mức độ quan trọng của hoạt động và tốc độ tăng tác động khi gián đoạn.
- Kết quả BIA và mục tiêu RTO/RPO.
- Mức rủi ro, lịch sử sự cố và phát hiện trước đây.
- Thay đổi kiến trúc, nhà cung cấp, vùng lưu trữ hoặc mô hình vận hành.
- Thay đổi nhân sự chủ chốt, quy trình hoặc đầu mối liên hệ.
- Kết quả kiểm tra trước và hành động quá hạn.
- Yêu cầu hợp đồng, kiểm toán, pháp luật hoặc tiêu chuẩn áp dụng.

Ngoài lịch định kỳ, nên tổ chức kiểm tra lại khi:

- Có thay đổi lớn về kiến trúc hoặc nền tảng.
- Chuyển nhà cung cấp hoặc thay đổi dịch vụ trọng yếu.
- Thay đổi mục tiêu RTO/RPO hoặc thứ tự ưu tiên.
- Xảy ra sự cố thực tế hoặc suýt xảy ra sự cố.
- Có thay đổi đáng kể trong quy trình khôi phục, backup hoặc danh tính.
- Phát hiện cho thấy kế hoạch cũ không còn khả thi.

## 18. Chỉ số theo dõi chương trình

Chỉ số cần phản ánh cả mức bao phủ, kết quả và khả năng cải tiến:

| Chỉ số | Cách hiểu |
|---|---|
| Tỷ lệ dịch vụ trọng yếu có kịch bản được kiểm tra | Mức bao phủ của chương trình |
| Tỷ lệ bài kiểm tra hoàn thành theo kế hoạch | Khả năng thực hiện lịch đã phê duyệt |
| Tỷ lệ đạt RTO | Số bài khôi phục đạt mục tiêu thời gian trên tổng bài có đo RTO |
| Tỷ lệ đạt RPO | Số bài khôi phục đạt điểm dữ liệu trên tổng bài có đo RPO |
| Tỷ lệ đạt mức dịch vụ tối thiểu | Khả năng duy trì chức năng thiết yếu |
| Số phát hiện mức cao còn mở | Rủi ro phục hồi chưa được xử lý |
| Tỷ lệ hành động đóng đúng hạn | Hiệu quả xử lý phát hiện |
| Tỷ lệ phát hiện được xác minh qua retest | Mức độ khắc phục có bằng chứng |
| Thời gian liên lạc đầu mối trọng yếu | Khả năng phối hợp khi gián đoạn |
| Tỷ lệ phụ thuộc trọng yếu đã được kiểm tra | Mức bao phủ nhà cung cấp và dịch vụ hỗ trợ |
| Số phát hiện lặp lại | Dấu hiệu hành động trước chưa xử lý nguyên nhân gốc |

Khi tính tỷ lệ đạt RTO hoặc RPO, cần chỉ rõ đơn vị đo, phạm vi bài test và điều kiện kết thúc. Một bài tabletop không có thao tác khôi phục kỹ thuật không nên được đưa vào mẫu số của chỉ số “tỷ lệ đạt RTO”.

## 19. Những sai lầm thường gặp

- **Chỉ diễn tập tabletop:** Không kiểm tra được khả năng khôi phục kỹ thuật hoặc chất lượng dữ liệu.
- **Chọn kịch bản quá dễ:** Không thử thách giả định quan trọng hoặc phụ thuộc thực tế.
- **Không xác định tiêu chí trước:** Kết quả dễ bị đánh giá theo cảm nhận.
- **Không định nghĩa mốc đo RTO/RPO:** Số liệu không thể so sánh hoặc gây hiểu nhầm.
- **Chỉ kiểm tra một hệ thống:** Bỏ qua danh tính, mạng, DNS, khóa, nhà cung cấp và con người.
- **Không kiểm tra phương án thay thế:** Kế hoạch có nhưng người tham gia không biết cách vận hành thủ công.
- **Dùng dữ liệu thật không kiểm soát:** Tạo rủi ro quyền riêng tư và an toàn thông tin trong chính bài kiểm tra.
- **Không có điều kiện dừng:** Bài test có thể gây gián đoạn ngoài phạm vi.
- **Không mời nhà cung cấp cần thiết:** Phụ thuộc quan trọng chưa được xác minh.
- **Đóng phát hiện khi chỉ cập nhật tài liệu:** Không chứng minh khoảng trống đã được khắc phục.
- **Lặp lại bài kiểm tra mà không thay đổi:** Không kiểm tra các giả định mới hoặc hành động trước đây.
- **Báo cáo “pass” dù thiếu bằng chứng:** Tạo cảm giác an toàn giả và che giấu rủi ro còn lại.

## 20. Tự kiểm tra

Trước và sau một bài scenario testing, hãy tự hỏi:

1. Mục tiêu kiểm tra có gắn với hoạt động, rủi ro và năng lực phục hồi cụ thể không?
2. Kịch bản có phản ánh phụ thuộc về con người, dữ liệu, công nghệ, địa điểm và nhà cung cấp không?
3. RTO, RPO, MTPD và mức dịch vụ tối thiểu đã được định nghĩa và có nguồn phê duyệt chưa?
4. Hình thức kiểm tra có đủ để xác minh mục tiêu không?
5. Inject có tạo ra quyết định và hành động cần quan sát không?
6. Phạm vi, quyền, môi trường, dữ liệu và điều kiện dừng đã được phê duyệt chưa?
7. Người tham gia, người điều phối và người quan sát đã được phân công rõ chưa?
8. Tiêu chí thành công và phương pháp đo đã xác định trước chưa?
9. Bằng chứng có thể truy vết đến hành động, thời gian và quyết định không?
10. Phát hiện có nguyên nhân, chủ sở hữu, thời hạn và kế hoạch retest không?

**Bài tập áp dụng:** Một tổ chức vận hành cổng thanh toán trực tuyến phụ thuộc vào nhà cung cấp cloud, dịch vụ danh tính, DNS, ngân hàng đối tác và nền tảng gửi thông báo. Hãy thiết kế một bài scenario testing cho tình huống vùng cloud chính bị gián đoạn đồng thời dịch vụ danh tính gặp lỗi. Xác định mục tiêu, phạm vi, giả định, MTPD/RTO/RPO cần tham chiếu, người tham gia, hình thức kiểm tra, ít nhất sáu inject theo diễn biến, tiêu chí thành công, điều kiện dừng, bằng chứng cần thu thập và cách đánh giá phát hiện. Sau bài test, lập ba hành động khắc phục có chủ sở hữu, thời hạn và tiêu chí retest. Nêu rõ phần nào có thể xác minh bằng tabletop và phần nào cần kiểm thử kỹ thuật riêng.

Scenario testing có giá trị khi kiểm tra được năng lực thực hiện trong điều kiện có áp lực, phụ thuộc và bất định. Khi tổ chức chọn kịch bản dựa trên rủi ro, xác định tiêu chí trước, bảo vệ hoạt động thật, ghi bằng chứng và kiểm tra lại hành động khắc phục, kết quả diễn tập trở thành đầu vào đáng tin cậy cho quyết định đầu tư, chấp nhận rủi ro và cải thiện khả năng phục hồi.
