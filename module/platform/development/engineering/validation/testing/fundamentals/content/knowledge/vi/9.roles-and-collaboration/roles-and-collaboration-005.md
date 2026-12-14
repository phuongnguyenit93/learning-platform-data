# Trao đổi khiếm khuyết dựa trên bằng chứng và hành vi sản phẩm

**Chương:** Vai trò và phối hợp  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao báo cáo khiếm khuyết cần mô tả hành vi sản phẩm và bằng chứng quan sát được thay vì phán đoán về con người.
2. Xác định thông tin cần có trong một báo cáo defect: điều kiện trước, môi trường, dữ liệu, bước tái hiện, expected, actual, tần suất, tác động và bằng chứng.
3. Phân biệt symptom, failure, defect, nguyên nhân giả định và nguyên nhân đã được xác minh khi trao đổi với các vai trò khác nhau.
4. Phân loại severity và priority theo tiêu chí có căn cứ; tham gia triage và thống nhất hành động tiếp theo.
5. Trao đổi bất đồng một cách chuyên nghiệp, đặt câu hỏi làm rõ, trình bày bằng chứng và cập nhật kết luận khi có thông tin mới.
6. Theo dõi defect từ lúc phát hiện đến khi sửa, retest, regression, xác nhận đóng hoặc quyết định chấp nhận rủi ro.

## 1. Vì sao cách trao đổi khiếm khuyết quan trọng?

Hãy tưởng tượng người kiểm thử phát hiện rằng khách hàng có giỏ hàng đúng 200.000 đồng không được áp dụng mã giảm giá, dù quy tắc đã duyệt nói rằng mã có hiệu lực từ 200.000 đồng. Một thông điệp như “Phần giảm giá bị code sai, dev làm không kỹ” không giúp nhóm hiểu rõ vấn đề. Người nhận chưa biết dữ liệu nào gây ra lỗi, môi trường nào gặp lỗi, kết quả mong đợi là gì, có thể tái hiện ra sao hay khách hàng bị ảnh hưởng thế nào.

Một báo cáo có ích hơn sẽ nói:

> Với build đang kiểm tra trên staging, giỏ hàng có tiền hàng 200.000 đồng và mã GIAM10 còn hiệu lực, thao tác áp dụng mã trả về mức giảm 0 đồng. Theo quy tắc nghiệp vụ đã duyệt, mức giảm phải là 20.000 đồng. Lỗi tái hiện được ở đúng giá trị ngưỡng; các giá trị 199.999 đồng và 250.000 đồng cho kết quả đúng trong lần kiểm tra này.

Thông điệp này cho người phát triển dữ liệu và điều kiện để tái hiện, cho người phân tích nghiệp vụ một quy tắc cần đối chiếu, cho quản lý kiểm thử thông tin để đánh giá phạm vi, và cho người ra quyết định một căn cứ để xem xét rủi ro.

**Trao đổi khiếm khuyết là quá trình chia sẻ bằng chứng về sự khác biệt giữa hành vi thực tế và hành vi được yêu cầu, cùng tác động và bước xử lý cần thiết.** Mục tiêu là giúp nhóm hiểu đúng vấn đề, sửa đúng nơi, xác minh hiệu quả và giảm khả năng tái diễn.

Một defect report tốt không cần văn phong cầu kỳ. Nó cần chính xác, có thể tái hiện, tách dữ kiện khỏi giả thuyết và đủ rõ để người khác hành động.

## 2. Trao đổi dựa trên hành vi sản phẩm

### 2.1. Mô tả điều quan sát được

Khi phát hiện vấn đề, hãy bắt đầu từ những điều có thể quan sát:

- Người dùng đã làm gì?
- Hệ thống nhận dữ liệu nào?
- Điều kiện trước và trạng thái ban đầu ra sao?
- Hệ thống đã trả về, hiển thị, lưu hoặc phát sự kiện gì?
- Kết quả mong đợi dựa trên căn cứ nào?
- Sai lệch xuất hiện khi nào, ở phiên bản và môi trường nào?

Mô tả như “bấm Lưu thì trang quay về màn hình trước, nhưng hồ sơ không được cập nhật” hữu ích hơn “chức năng Lưu bị hỏng”. Mô tả thứ nhất xác định một hành vi và mở ra hướng kiểm tra giao diện, API, lưu trữ và trạng thái.

### 2.2. Phân biệt dữ kiện, diễn giải và giả thuyết

| Loại thông tin | Ví dụ | Cách trình bày |
|---|---|---|
| **Dữ kiện quan sát** | API trả mã 500 ở build X trên staging khi gửi payload Y. | Ghi trực tiếp, kèm bằng chứng và thời điểm. |
| **Expected theo căn cứ** | Theo tiêu chí AC-12, người dùng có quyền phải cập nhật được hồ sơ hợp lệ. | Ghi nguồn, phiên bản hoặc liên kết căn cứ. |
| **Diễn giải** | Kết quả có vẻ không đáp ứng AC-12. | Nêu rõ đây là đánh giá dựa trên hai thông tin đã ghi. |
| **Giả thuyết nguyên nhân** | Có thể API đang dùng schema cũ sau khi migration. | Đánh dấu giả thuyết, đề xuất cách xác minh. |
| **Kết luận đã xác minh** | Build X gọi schema v1 trong khi dịch vụ đã triển khai schema v2; test đối chứng xác nhận mapping sai. | Chỉ kết luận khi có bằng chứng đủ hỗ trợ. |

Không nên viết giả thuyết như thể đã chứng minh. Nếu chỉ thấy trang trắng, chưa thể kết luận nguyên nhân là JavaScript, API hay cơ sở dữ liệu. Có thể ghi triệu chứng, log liên quan và những giả thuyết cần kiểm tra.

### 2.3. Phân biệt failure và defect

Trong trao đổi hằng ngày, mọi người thường gọi chung là “bug”. Tuy nhiên, phân biệt khái niệm giúp tìm đúng nơi xử lý:

- **Failure:** hành vi sai quan sát được khi hệ thống chạy, ví dụ người dùng bị tính sai tổng tiền.
- **Defect:** khiếm khuyết trong mã, yêu cầu, thiết kế, cấu hình hoặc tạo phẩm liên quan có thể gây ra failure.
- **Error:** sai sót trong hành động hoặc phán đoán của con người, có thể góp phần tạo defect.
- **Root cause:** yếu tố nhân quả sâu hơn giải thích vì sao vấn đề hình thành và thoát khỏi các biện pháp kiểm soát.

Người kiểm thử thường phát hiện failure trước. Việc xác định defect cụ thể và root cause có thể cần phối hợp điều tra. Báo cáo ban đầu không cần chờ biết chính xác dòng mã sai mới được tạo; chỉ cần có sai lệch so với căn cứ và bằng chứng đủ để người khác xác minh.

## 3. Vai trò và trách nhiệm trong trao đổi defect

Chất lượng là trách nhiệm chung. Mỗi vai trò đóng góp một góc nhìn và có trách nhiệm khác nhau trong việc xử lý vấn đề.

| Vai trò | Đóng góp trong quá trình trao đổi | Trách nhiệm thường gặp |
|---|---|---|
| **Tester / QA** | Tái hiện failure, đối chiếu căn cứ, thu thập bằng chứng, đánh giá phạm vi kiểm thử. | Viết báo cáo rõ ràng, giữ dữ liệu tái hiện, retest và kiểm tra regression. |
| **Developer** | Phân tích mã, log, trạng thái, dependency và thay đổi gần đây. | Xác định cơ chế defect, đề xuất sửa, cung cấp build và thông tin kỹ thuật cần thiết. |
| **Business Analyst / Product Owner** | Làm rõ quy tắc nghiệp vụ, ưu tiên người dùng và tiêu chí chấp nhận. | Xác nhận expected, tác động nghiệp vụ và quyết định phạm vi hành vi. |
| **Test Lead / QA Lead** | Điều phối triage, xem xét rủi ro, phụ thuộc và nguồn lực kiểm thử. | Giữ thông tin defect nhất quán, theo dõi quyết định và rủi ro còn lại. |
| **Project Manager / Delivery Lead** | Đánh giá tác động đến tiến độ, phạm vi và phối hợp nhóm. | Điều phối nguồn lực và truyền đạt trạng thái phát hành. |
| **Operations / SRE** | Cung cấp log, metric, trace, trạng thái hạ tầng và lịch sử triển khai. | Hỗ trợ khoanh vùng sự cố, giảm tác động và theo dõi sau triển khai. |
| **Support / Customer Success** | Chia sẻ tình huống người dùng, tần suất phản ánh và mức độ ảnh hưởng. | Ghi nhận trường hợp thực tế, hướng dẫn người dùng theo quyết định đã thống nhất. |
| **Security / Privacy** | Đánh giá rủi ro truy cập, lộ dữ liệu, xác thực và xử lý thông tin nhạy cảm. | Hướng dẫn phản ứng phù hợp khi vấn đề liên quan an toàn thông tin hoặc quyền riêng tư. |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là biết ai có quyền xác nhận quy tắc, ai sửa sản phẩm, ai xác nhận bản sửa và ai chấp nhận rủi ro còn lại.

### 3.1. Phân biệt trách nhiệm với đổ lỗi

Khiếm khuyết có thể xuất phát từ yêu cầu mơ hồ, thiết kế, mã, cấu hình, dữ liệu, dependency hoặc điều kiện vận hành. Việc tìm ra nguyên nhân không nhằm quy kết phẩm chất của một cá nhân.

Trao đổi theo hướng không đổ lỗi (blameless) có nghĩa:

- Tập trung vào hành vi, điều kiện, quyết định và hàng rào kiểm soát.
- Cho phép người liên quan cung cấp dữ kiện mà không bị gán nhãn.
- Xem xét vì sao hệ thống/quy trình cho phép defect đi qua.
- Vẫn xác định rõ người phụ trách, hành động và thời hạn khắc phục.

Không đổ lỗi không có nghĩa là không có trách nhiệm. Trách nhiệm được thể hiện qua hành động cụ thể và việc xác minh kết quả.

## 4. Cấu trúc một báo cáo defect có thể hành động

Một báo cáo cần đủ thông tin để người khác tái hiện, đánh giá và xử lý. Có thể dùng cấu trúc sau.

### 4.1. Tiêu đề ngắn, mô tả đúng failure

Một tiêu đề tốt thường nêu đối tượng, điều kiện và kết quả sai.

| Tiêu đề chưa tốt | Tiêu đề tốt hơn |
|---|---|
| Thanh toán lỗi | Đơn hàng chuyển sang PAID khi gateway trả PENDING |
| Không đăng nhập được | Người dùng có token hết hạn vẫn truy cập được trang hồ sơ qua API |
| Lỗi mã giảm giá | GIAM10 không áp dụng khi tiền hàng đúng 200.000 đồng |
| App bị treo | Màn hình lịch sử đơn hàng không phản hồi sau khi tải 100 bản ghi trên thiết bị thử nghiệm X |

Tránh tiêu đề chỉ ghi “Bug”, “Issue”, “Không chạy” hoặc phán đoán nguyên nhân khi chưa xác minh.

### 4.2. Các trường thông tin cần có

| Trường | Nội dung cần ghi | Mục đích |
|---|---|---|
| ID và tiêu đề | Mã duy nhất, mô tả ngắn | Truy vết và trao đổi |
| Phiên bản/build | Build, commit hoặc phiên bản phát hành | Xác định phạm vi sản phẩm |
| Môi trường | Local, QA, staging, sandbox, production; cấu hình liên quan | Tái hiện đúng điều kiện |
| Tác nhân và quyền | Vai trò, trạng thái tài khoản, quyền truy cập | Phân biệt hành vi theo quyền |
| Điều kiện trước | Trạng thái hệ thống và dữ liệu cần có | Thiết lập bối cảnh |
| Bước tái hiện | Các bước tuần tự, cụ thể, có thể lặp lại | Giúp người khác xác minh |
| Dữ liệu đầu vào | Giá trị quan trọng, định danh test, trạng thái dữ liệu | Tạo lại failure |
| Expected | Kết quả đúng theo căn cứ | Làm chuẩn so sánh |
| Actual | Kết quả thực tế quan sát được | Mô tả sai lệch |
| Tần suất | Luôn xảy ra, thỉnh thoảng, chỉ một lần; số lần chạy | Đánh giá độ tái hiện |
| Bằng chứng | Ảnh, video ngắn, log, response, trace, kết quả test | Hỗ trợ điều tra |
| Tác động | Người dùng, dữ liệu, tiền, bảo mật, vận hành | Đánh giá severity |
| Căn cứ liên quan | Requirement ID, AC, API contract, thiết kế | Xác định expected |
| Liên kết | Ticket, test case, PR/build sửa, incident | Theo dõi vòng đời |

Không phải defect nào cũng cần mọi trường ở mức chi tiết như nhau. Tuy nhiên, phiên bản/môi trường, cách tái hiện, expected, actual và bằng chứng tối thiểu thường là phần không thể thiếu.

### 4.3. Viết bước tái hiện có thể lặp lại

Bước tái hiện cần cụ thể và tránh phụ thuộc vào kiến thức ngầm của người báo cáo.

Ví dụ chưa đủ:

1. Mở app.
2. Thử thanh toán.
3. Bị lỗi.

Ví dụ rõ hơn:

1. Đăng nhập bằng tài khoản thử đã xác minh, không có đơn đang thanh toán.
2. Tạo giỏ hàng có tiền hàng 200.000 đồng và phí giao hàng 20.000 đồng.
3. Bảo đảm mã GIAM10 còn hiệu lực theo dữ liệu staging.
4. Mở trang thanh toán và nhập mã GIAM10.
5. Chọn “Áp dụng”.
6. Ghi lại tiền giảm hiển thị, tổng tiền trên UI và giá trị từ API đơn hàng.

**Expected:** tiền giảm 20.000 đồng, tổng cần thanh toán 200.000 đồng, theo quy tắc AC-PROMO-03 đã được xác nhận.

**Actual:** tiền giảm 0 đồng, tổng cần thanh toán 220.000 đồng ở cả UI và API.

Bước tái hiện tốt phải cho phép người khác biết chính xác trạng thái ban đầu, dữ liệu và điểm quan sát. Nếu cần dữ liệu đã được chuẩn bị trước, hãy nêu cách tạo hoặc mã định danh của dữ liệu thử.

## 5. Thu thập và trình bày bằng chứng

Bằng chứng giúp chuyển báo cáo từ nhận xét chủ quan thành thông tin có thể kiểm chứng. Chọn bằng chứng phù hợp với loại failure.

### 5.1. Các loại bằng chứng

| Loại | Dùng khi nào | Cách sử dụng |
|---|---|---|
| Ảnh chụp màn hình | Sai lệch hiển thị, thông báo, bố cục, trạng thái UI | Chụp đúng trạng thái và che thông tin nhạy cảm |
| Video ngắn | Lỗi phụ thuộc chuỗi thao tác hoặc thời điểm | Ghi đủ bước cần thiết, không thu thập dữ liệu ngoài phạm vi |
| Request/response | API, validation, mapping, status | Ẩn token, cookie, dữ liệu cá nhân; giữ mã phản hồi và trường liên quan |
| Log ứng dụng | Exception, nhánh xử lý, lỗi dependency | Ghi timestamp, build, correlation ID; tránh log secret |
| Distributed trace | Luồng qua nhiều service | Giữ trace ID/span ID và thời gian từng bước |
| Database state | Sai lệch lưu trữ, trùng bản ghi, trạng thái không nhất quán | Dùng truy vấn đọc trong môi trường được phép; không sửa dữ liệu để làm đẹp bằng chứng |
| Test execution report | Lỗi lặp lại, kết quả tự động | Ghi test ID, môi trường, lần chạy và artifact |
| Metric/dashboard | Tỷ lệ lỗi, latency, tài nguyên, phạm vi ảnh hưởng | Chỉ rõ khoảng thời gian, bộ lọc và đơn vị đo |
| Tệp mẫu | Import/export, báo cáo, dữ liệu batch | Dùng dữ liệu giả và giữ bản tái hiện tối thiểu |

### 5.2. Bằng chứng phải có ngữ cảnh

Một ảnh chụp thông báo lỗi không cho biết build nào, tài khoản nào, dữ liệu nào hoặc hành động trước đó. Một log có stack trace nhưng thiếu thời điểm và correlation ID có thể không liên kết được với request. Hãy ghép bằng chứng với:

- Phiên bản và môi trường.
- Thời điểm và múi giờ.
- ID test case hoặc ticket.
- Dữ liệu thử đã được ẩn danh.
- Bước tái hiện và kết quả quan sát.

Với lỗi chỉ xảy ra một lần, hãy ghi số lần thử và các lần không tái hiện. Không nên xóa các lần chạy thành công khỏi bối cảnh vì chúng giúp đánh giá tính ổn định của failure.

### 5.3. Bảo vệ dữ liệu và thông tin truy cập

Không đính kèm mật khẩu, access token, refresh token, cookie phiên, secret, số thẻ đầy đủ hoặc dữ liệu cá nhân không cần thiết vào ticket/chat. Trước khi chia sẻ:

- Thay thông tin thật bằng dữ liệu thử hoặc che/mask phần nhạy cảm.
- Giữ lại các trường cần để phân tích như trạng thái, loại lỗi, mã giao dịch giả lập và correlation ID.
- Dùng kênh lưu trữ có quyền truy cập phù hợp.
- Không đăng công khai log hoặc video có thông tin khách hàng.
- Nếu nghi ngờ lộ dữ liệu hoặc vượt quyền, báo theo quy trình an toàn thông tin thay vì tiếp tục chia sẻ rộng.

### 5.4. Bằng chứng không thay thế căn cứ

Ảnh chụp cho thấy hệ thống hiện tổng tiền 220.000 đồng, nhưng không tự chứng minh expected phải là 200.000 đồng. Expected phải đến từ quy tắc nghiệp vụ, hợp đồng hoặc tiêu chí đã được xác nhận. Báo cáo cần có cả hai phía: **căn cứ xác định đúng** và **bằng chứng về hành vi thực tế**.

## 6. Severity và priority: đánh giá mức độ và độ khẩn cấp

Hai khái niệm này thường bị nhầm lẫn.

- **Severity (mức nghiêm trọng):** mức độ tác động của defect đến chức năng, dữ liệu, người dùng, bảo mật hoặc vận hành.
- **Priority (mức ưu tiên):** mức độ khẩn cấp và thứ tự cần xử lý trong kế hoạch công việc.

Một defect có severity cao thường cần priority cao, nhưng hai chỉ số không nhất thiết giống nhau. Ví dụ một lỗi nghiêm trọng trong tính năng sắp ra mắt có thể được ưu tiên ngay; một lỗi severity trung bình trong sự kiện khách hàng lớn sắp diễn ra cũng có thể được nâng priority theo bối cảnh.

### 6.1. Thang severity minh họa

| Mức | Diễn giải | Ví dụ |
|---|---|---|
| **Critical / Blocker** | Gây mất dữ liệu nghiêm trọng, giao dịch sai diện rộng, lộ dữ liệu nhạy cảm, hệ thống không thể sử dụng hoặc rủi ro không thể chấp nhận | Nhiều khách bị thu tiền hai lần; người dùng thường có thể xem dữ liệu của tài khoản khác |
| **High / Major** | Chức năng nghiệp vụ quan trọng không hoạt động, không có workaround hợp lý hoặc tác động lớn tới nhóm người dùng | Không thể hoàn tất thanh toán ở luồng chính |
| **Medium / Moderate** | Chức năng bị ảnh hưởng nhưng phạm vi hạn chế hoặc có workaround chấp nhận được | Một loại mã giảm giá đặc biệt không áp dụng trong khi các cách thanh toán khác vẫn hoạt động |
| **Low / Minor** | Tác động nhỏ, chủ yếu hiển thị hoặc tình huống hiếm, không ảnh hưởng đáng kể tới nghiệp vụ | Nhãn phụ lệch nhẹ nhưng không cản trở thao tác |

Tên mức và tiêu chí cụ thể phải theo quy ước dự án. Không áp dụng bảng minh họa như chính sách chung cho mọi sản phẩm.

### 6.2. Đánh giá priority

Khi xếp priority, xem xét:

- Mức độ và số lượng người dùng bị ảnh hưởng.
- Tính năng có nằm trong luồng quan trọng hoặc thời điểm phát hành không.
- Có workaround an toàn không, và workaround có gây chi phí không.
- Tần suất failure và khả năng tái hiện.
- Rủi ro dữ liệu, tài chính, pháp lý, bảo mật và uy tín.
- Phụ thuộc của nhóm khác và chi phí trì hoãn.
- Khả năng rollback, tắt feature flag hoặc giảm tác động.

### 6.3. Không dùng số lần tái hiện làm thước đo duy nhất

Một lỗi bảo mật có thể khó tái hiện nhưng tác động rất nghiêm trọng. Một lỗi giao diện có thể xảy ra mỗi lần nhưng ảnh hưởng thấp. Severity cần dựa vào tác động; tần suất và khả năng tái hiện là thông tin hỗ trợ đánh giá, không phải yếu tố duy nhất.

## 7. Triage: cùng xem xét và quyết định cách xử lý

**Defect triage** là hoạt động nhóm liên quan xem xét báo cáo, xác nhận vấn đề, đánh giá mức độ và thống nhất hướng xử lý.

### 7.1. Mục tiêu của buổi triage

1. Xác nhận báo cáo có đủ thông tin và có thực sự là sai lệch so với căn cứ không.
2. Xác định phạm vi ảnh hưởng và rủi ro.
3. Phân loại severity và priority theo quy ước.
4. Quyết định xử lý ngay, đưa vào backlog, cần điều tra thêm hay chấp nhận rủi ro có điều kiện.
5. Chỉ định người phụ trách và mốc thời gian.
6. Xác định cách retest, regression và bằng chứng đóng defect.

### 7.2. Trình tự triage thực tế

| Bước | Câu hỏi | Kết quả mong muốn |
|---|---|---|
| 1. Tiếp nhận | Báo cáo có thể hiểu và tái hiện không? | Thiếu thông tin thì yêu cầu bổ sung cụ thể |
| 2. Xác nhận căn cứ | Expected có nguồn đáng tin cậy không? | Xác nhận hoặc mở câu hỏi nghiệp vụ |
| 3. Tái hiện/đối chứng | Failure có xuất hiện trong điều kiện đã mô tả không? | Ghi kết quả, môi trường và tần suất |
| 4. Đánh giá tác động | Ai, dữ liệu và luồng nào bị ảnh hưởng? | Phạm vi và severity |
| 5. Xếp ưu tiên | Khi nào cần xử lý và vì sao? | Priority và quyết định phát hành liên quan |
| 6. Phân công | Ai điều tra/sửa/xác nhận? | Owner, thời hạn, phụ thuộc |
| 7. Theo dõi | Cần test nào sau sửa? | Retest, regression và tiêu chí đóng |

### 7.3. Những quyết định có thể có

- **Confirmed defect:** đã xác nhận là defect và giao người sửa.
- **Need more information:** thiếu dữ liệu hoặc căn cứ; nêu rõ điều gì cần bổ sung.
- **Need clarification:** yêu cầu chưa rõ hoặc mâu thuẫn; chuyển người có thẩm quyền làm rõ.
- **Duplicate:** trùng với ticket hiện có; liên kết ticket gốc và bổ sung bằng chứng mới nếu có.
- **Cannot reproduce:** chưa tái hiện được; giữ lại thông tin và điều kiện đã thử, không tự động kết luận báo cáo sai.
- **Change request / enhancement:** hành vi hiện tại phù hợp căn cứ, nhưng có nhu cầu thay đổi mới; chuyển quy trình phù hợp.
- **Won't fix / accepted risk:** không sửa trong phạm vi hiện tại; phải ghi lý do, người chấp nhận, phạm vi và biện pháp giảm thiểu.

Không dùng “Not a bug” như cách đóng vội một báo cáo chưa rõ. Nếu vấn đề là hiểu nhầm yêu cầu, cần chỉ ra căn cứ và giải thích hành vi đúng. Nếu yêu cầu chưa xác định, cần mở việc làm rõ.

## 8. Trao đổi khi có bất đồng

Bất đồng có thể xuất hiện khi tester và developer hiểu khác nhau về expected, khi người dùng phản ánh khác với đặc tả hoặc khi nhóm không thống nhất severity. Hãy giải quyết bằng dữ kiện và câu hỏi có mục tiêu.

### 8.1. Quy trình trao đổi

1. **Nêu điểm bất đồng:** “Expected của test này đang khác với phản hồi API”.
2. **Đưa căn cứ:** chỉ ra requirement/AC, phiên bản hoặc quyết định đã duyệt.
3. **Đưa bằng chứng:** request/response, dữ liệu, build, log và các bước tái hiện.
4. **Đặt câu hỏi cụ thể:** “Trạng thái PENDING có được xem là đã thanh toán hay chỉ là đang chờ xác nhận?”
5. **Thử đối chứng:** cùng dữ liệu trên phiên bản hoặc môi trường khác nếu điều đó giúp phân biệt giả thuyết.
6. **Ghi quyết định:** ai xác nhận, căn cứ nào áp dụng và test nào cần cập nhật.

### 8.2. Ví dụ trao đổi chuyên nghiệp

**Tình huống:** Developer cho rằng mã giảm giá hoạt động đúng vì các đơn hàng trên 200.000 đồng đều được giảm.

**Cách trao đổi có căn cứ:**

> Mình đã kiểm tra 199.999 đồng, 200.000 đồng và 250.000 đồng trên cùng build. Hai giá trị 199.999 và 250.000 cho kết quả đúng; riêng 200.000 không được giảm. AC-PROMO-03 ghi “từ 200.000 đồng trở lên”. Bạn có thể kiểm tra nhánh điều kiện tại đúng giá trị ngưỡng không? Nếu quy tắc có thay đổi, mình cần cập nhật expected theo quyết định mới của Product Owner.

Thông điệp này trình bày dữ kiện, dẫn nguồn và đề nghị bước xác minh cụ thể. Nó không quy kết nguyên nhân trước khi người phát triển kiểm tra.

### 8.3. Khi developer không tái hiện được

Không nên lập tức tranh luận rằng “máy tôi bị lỗi”. Hãy cùng kiểm tra:

- Build, cấu hình, feature flag và dữ liệu có giống nhau không?
- Tài khoản có cùng vai trò, quyền và trạng thái không?
- Có khác biệt về thời gian, timezone, cache hoặc dữ liệu cũ không?
- Failure có phụ thuộc tải, đồng thời, thứ tự thao tác hoặc timing không?
- Log/trace có cùng correlation ID không?
- Test có đang dựa vào dữ liệu đã bị thay đổi bởi lần chạy trước không?

Nếu vẫn không tái hiện, ghi lại điều kiện đã thử, số lần, môi trường và bằng chứng. Có thể cần thêm logging có kiểm soát, theo dõi canary hoặc chờ dữ liệu vận hành phù hợp. “Chưa tái hiện được” là trạng thái tri thức, không phải bằng chứng rằng failure không xảy ra.

### 8.4. Khi expected không rõ

Nếu căn cứ mâu thuẫn, đừng yêu cầu developer sửa theo cách tester tự suy đoán. Hãy:

- Trích dẫn hai nguồn và chỉ ra điểm khác nhau.
- Nêu tác động của từng cách hiểu.
- Đề nghị Product Owner/Business Analyst hoặc chủ sở hữu hợp đồng quyết định.
- Ghi trạng thái chờ làm rõ và rủi ro phát hành.
- Sau quyết định, cập nhật test case và báo cáo liên quan.

## 9. Vòng đời defect và trạng thái xử lý

Tên trạng thái khác nhau giữa các công cụ. Điều quan trọng là ý nghĩa và điều kiện chuyển trạng thái phải rõ.

~~~mermaid
flowchart TD
    A["New: phát hiện và ghi báo cáo"] --> B["Triage: xem xét và phân loại"]
    B --> C{"Quyết định"}
    C -->|Xác nhận defect| D["Assigned / In Progress"]
    C -->|Thiếu căn cứ| E["Need Info / Clarification"]
    C -->|Trùng lặp| F["Duplicate + liên kết ticket gốc"]
    C -->|Chưa tái hiện| G["Cannot Reproduce / điều tra thêm"]
    C -->|Chấp nhận rủi ro| H["Accepted Risk / Won't Fix"]
    E --> B
    G --> B
    D --> I["Fixed: có bản sửa/build mới"]
    I --> J["Retest"]
    J -->|PASS| K["Regression / đánh giá tác động"]
    J -->|FAIL| D
    K -->|Đạt tiêu chí| L["Closed"]
    K -->|Có failure khác| D
~~~

### 9.1. Điều kiện chuyển trạng thái

| Trạng thái | Ý nghĩa | Điều kiện/ghi chú |
|---|---|---|
| New/Open | Báo cáo mới được tạo | Có thông tin tối thiểu để xem xét |
| Triaged | Đã phân loại và quyết định hướng xử lý | Severity, priority, owner hoặc lý do chờ đã rõ |
| Assigned | Có người phụ trách | Có phạm vi và thời hạn dự kiến |
| In Progress | Đang điều tra hoặc sửa | Cập nhật phát hiện quan trọng |
| Fixed/Resolved | Có bản sửa được cung cấp | Ghi build/commit và mô tả thay đổi |
| Ready for Retest | Có thể kiểm tra lại | Môi trường, dữ liệu và hướng dẫn triển khai sẵn sàng |
| Reopened | Failure vẫn còn hoặc xuất hiện lại theo điều kiện liên quan | Ghi bằng chứng mới và lý do mở lại |
| Closed | Đã thỏa tiêu chí đóng | Retest/regression đạt hoặc có quyết định chấp nhận được ghi nhận |
| Deferred | Hoãn xử lý | Có lý do, owner, điều kiện xem xét lại |

Không đóng defect chỉ vì developer đã chuyển trạng thái thành Fixed. Người kiểm thử cần xác nhận bản sửa trên build phù hợp và xem xét tác động tới các luồng liên quan.

## 10. Retest, regression và xác nhận đóng

### 10.1. Retest xác minh bản sửa

Retest chạy lại chính điều kiện từng gây failure, với dữ liệu và căn cứ tương ứng. Ghi:

- Build/commit chứa bản sửa.
- Môi trường và cấu hình.
- Test case và dữ liệu.
- Expected/actual mới.
- Bằng chứng sau sửa.

Nếu failure không còn, retest PASS trong phạm vi đã chạy. Không nên diễn đạt thành “đã chứng minh không còn lỗi”.

### 10.2. Regression kiểm tra tác động ngoài dự kiến

Một bản sửa có thể làm thay đổi nhánh khác. Với mã giảm giá, ngoài test đúng ngưỡng 200.000 đồng, cần kiểm tra 199.999 đồng, 200.001 đồng, mức giảm tối đa, mã hết hạn, tổ hợp khuyến mãi và tổng tiền chuyển sang thanh toán.

Regression scope được chọn theo phân tích tác động:

- Thành phần và hàm được sửa.
- Thành phần dùng chung hoặc dependency liên quan.
- Luồng nghiệp vụ có cùng quy tắc.
- API, schema hoặc dữ liệu bị ảnh hưởng.
- Rủi ro lịch sử hoặc vùng từng có defect tương tự.

### 10.3. Khi nào được đóng?

Có thể đóng khi:

1. Bản sửa đã được xác định phiên bản và triển khai vào môi trường kiểm thử phù hợp.
2. Test case ban đầu đạt với expected có căn cứ.
3. Regression theo phạm vi rủi ro đã hoàn tất hoặc phần chưa chạy được ghi rõ và có quyết định.
4. Bằng chứng được lưu và liên kết với defect.
5. Không còn câu hỏi quan trọng chưa xử lý về tác động hoặc trạng thái dữ liệu.

Nếu nhóm chấp nhận rủi ro thay vì sửa, ghi người có thẩm quyền chấp nhận, lý do, phạm vi, thời hạn xem xét và biện pháp giảm thiểu. Không đánh đồng quyết định đó với việc defect đã được sửa.

## 11. Mẫu báo cáo defect hoàn chỉnh

Tình huống minh họa: chức năng mã giảm giá không áp dụng ở đúng ngưỡng.

~~~text
ID: PROMO-142
TIÊU ĐỀ:
  GIAM10 không áp dụng khi tiền hàng đúng 200.000 đồng

MÔI TRƯỜNG:
  Staging, Web build 2.8.14, API build 2.8.14
  Mã GIAM10 còn hiệu lực theo dữ liệu test

ĐIỀU KIỆN TRƯỚC:
  Tài khoản thử có quyền mua hàng
  Giỏ hàng có tiền hàng 200.000 đồng
  Phí giao hàng 20.000 đồng
  Không có khuyến mãi khác

CÁC BƯỚC:
  1. Mở trang thanh toán
  2. Nhập mã GIAM10
  3. Chọn Áp dụng
  4. Ghi nhận tiền giảm và tổng tiền trên UI/API

EXPECTED:
  Theo AC-PROMO-03 v1.2, giảm 10% tiền hàng
  Tiền giảm 20.000 đồng; tổng cần thanh toán 200.000 đồng

ACTUAL:
  Tiền giảm 0 đồng; tổng cần thanh toán 220.000 đồng

TẦN SUẤT:
  Tái hiện 5/5 lần trên cùng điều kiện
  199.999 đồng và 250.000 đồng cho kết quả mong đợi trong lần kiểm tra

BẰNG CHỨNG:
  Screenshot đã che thông tin tài khoản
  Request/response đã loại token và dữ liệu cá nhân
  Correlation ID: test-promo-142
  Test execution: ENR/PROMO boundary suite

TÁC ĐỘNG:
  Khách đủ điều kiện có thể không nhận được ưu đãi
  Phạm vi đơn hàng production chịu ảnh hưởng: chưa xác định

SEVERITY / PRIORITY:
  Đề xuất Medium / High; chờ triage theo quy ước dự án

GIẢ THUYẾT:
  Có thể điều kiện so sánh loại trừ giá trị đúng ngưỡng
  Chưa xác minh nguyên nhân ở thời điểm tạo báo cáo

YÊU CẦU XỬ LÝ:
  Xác minh điều kiện biên, đánh giá phạm vi, cung cấp build sửa
  và hướng dẫn retest/regression
~~~

Mẫu trên cố ý tách **đề xuất severity/priority** khỏi quyết định triage và **giả thuyết** khỏi nguyên nhân đã xác minh. Khi nhóm có dữ liệu mới, cần cập nhật thay vì giữ nguyên kết luận cũ.

## 12. Trao đổi defect qua các kênh làm việc

Chọn kênh phù hợp với mức độ khẩn cấp, tính nhạy cảm và nhu cầu lưu vết.

| Kênh | Phù hợp khi | Cách dùng |
|---|---|---|
| Issue/bug tracker | Theo dõi vòng đời và quyết định | Lưu báo cáo chuẩn, owner, severity, priority, build và bằng chứng |
| Chat nhóm | Cần phối hợp nhanh hoặc báo có ticket mới | Gửi ID, tác động ngắn, câu hỏi/hành động cần thiết; dẫn về ticket |
| Họp triage | Cần nhiều vai trò quyết định hoặc xử lý bất đồng | Chuẩn bị dữ liệu, giới hạn thời gian, ghi quyết định và người phụ trách |
| Incident channel | Sự cố production cần phản ứng nhanh | Ưu tiên giảm tác động, timeline, người điều phối và cập nhật trạng thái |
| Pull request/review | Trao đổi về thay đổi kỹ thuật cụ thể | Liên kết defect, mô tả cách sửa và test chứng minh |
| Báo cáo phát hành | Tổng hợp rủi ro và điều kiện phát hành | Nêu defect mở, tác động, workaround và quyết định chấp nhận |

Không nên để toàn bộ lịch sử xử lý chỉ nằm trong chat. Quyết định, bằng chứng và trạng thái cần được lưu ở nơi nhóm có thể truy vết sau này.

### 12.1. Ví dụ tin nhắn ngắn dẫn về ticket

~~~text
Mình vừa tạo PROMO-142: GIAM10 không áp dụng ở tiền hàng đúng 200.000 đồng trên staging build 2.8.14.

Lỗi tái hiện 5/5 lần; expected theo AC-PROMO-03 v1.2 là giảm 20.000 đồng, actual là 0 đồng. Ticket có bước tái hiện, request/response đã che dữ liệu và correlation ID.

Nhờ nhóm Order/Promotion kiểm tra điều kiện biên và cho biết build nào có thể retest. Severity/priority đang chờ triage.
~~~

### 12.2. Ví dụ cập nhật khi chưa tái hiện được

~~~text
Cập nhật PROMO-142:
  Trên build 2.8.15 ở staging, nhóm chưa tái hiện được với dữ liệu hiện có.
  Đã thử 10 lần trên tài khoản thử A; kết quả đều đúng.
  Chưa có dữ liệu production đã ẩn danh để đối chiếu.

Đề nghị:
  Kiểm tra khác biệt cấu hình và lịch sử thay đổi dữ liệu mã khuyến mãi.
  Giữ ticket ở trạng thái điều tra; chưa đóng vì điều kiện gốc chưa được tái hiện.
~~~

## 13. Theo dõi chất lượng trao đổi và cải tiến

Không nên đánh giá chất lượng tester chỉ bằng số lượng defect được tạo hoặc số defect bị developer từ chối. Các chỉ số cần được diễn giải cùng bối cảnh.

| Chỉ số | Ý nghĩa | Giới hạn cần nhớ |
|---|---|---|
| Tỷ lệ defect có đủ thông tin tối thiểu | Chất lượng báo cáo và khả năng tái hiện | Không đo được mọi khía cạnh của độ chính xác |
| Thời gian từ phát hiện đến triage | Tốc độ xem xét và ra quyết định | Cần xét mức độ khẩn cấp và lịch làm việc |
| Tỷ lệ reopened | Có thể phản ánh sửa chưa triệt để hoặc retest chưa đúng | Cũng có thể do yêu cầu thay đổi hoặc môi trường khác |
| Defect leakage | Vấn đề được phát hiện sau giai đoạn kiểm thử dự kiến | Phụ thuộc cách định nghĩa phạm vi và nguồn phát hiện |
| Thời gian xử lý theo severity | Khả năng đáp ứng theo mức tác động | Không nên tối ưu thời gian bằng cách đóng vội |
| Tỷ lệ duplicate/invalid | Mức rõ ràng của quy trình và căn cứ | Cần phân tích lý do; không dùng để khuyến khích giảm báo cáo |

Một nhóm trưởng thành sử dụng chỉ số để tìm chỗ cải thiện: thiếu căn cứ, môi trường không ổn định, triage chậm, thiếu quan sát hay quy trình retest chưa rõ. Chỉ số không nên trở thành mục tiêu khiến mọi người né báo cáo vấn đề hoặc hạ severity để đạt thành tích.

### 13.1. Học từ defect lặp lại

Khi một loại failure xuất hiện nhiều lần:

1. Nhóm các ticket theo chức năng, nguyên nhân, điều kiện kích hoạt và điểm tiếp xúc.
2. Xác định mẫu chung: thiếu test biên, hợp đồng không rõ, retry sai, migration hoặc cấu hình.
3. Chọn hành động cải tiến: checklist, test tự động, cập nhật căn cứ, giám sát hoặc thay đổi thiết kế.
4. Giao owner và thời hạn.
5. Đo hiệu quả qua defect tái diễn, khả năng phát hiện sớm và tác động vận hành.

## 14. Những sai lầm phổ biến khi báo cáo và trao đổi

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Tiêu đề chung chung | Khó tìm, khó phân loại | Nêu đối tượng, điều kiện và kết quả sai |
| Chỉ gửi ảnh chụp | Không biết bước và dữ liệu gây lỗi | Bổ sung môi trường, bước tái hiện, expected/actual |
| Expected không có căn cứ | Dễ tạo tranh luận chủ quan | Liên kết requirement, AC hoặc hợp đồng đúng phiên bản |
| Khẳng định nguyên nhân khi chưa điều tra | Định hướng sai việc sửa | Tách dữ kiện và giả thuyết |
| Dùng ngôn ngữ quy lỗi cá nhân | Làm giảm hợp tác và che khuất nguyên nhân hệ thống | Mô tả hành vi, điều kiện và bằng chứng |
| Không ghi tần suất | Người khác khó đánh giá mức ổn định | Ghi số lần thử, lần thành công và thất bại |
| Đính kèm dữ liệu nhạy cảm | Tạo rủi ro bảo mật/quyền riêng tư | Dùng dữ liệu giả, mask và kênh có quyền phù hợp |
| Đóng ngay khi có commit sửa | Có thể bỏ sót failure còn tồn tại hoặc regression | Retest trên build sửa và kiểm tra phạm vi liên quan |
| Xem “Cannot Reproduce” là “không có lỗi” | Bỏ qua vấn đề phụ thuộc môi trường/thời gian | Lưu điều kiện đã thử và tiếp tục điều tra có mục tiêu |
| Không cập nhật ticket sau quyết định | Thông tin cũ gây hiểu nhầm | Ghi người quyết định, lý do, build và bước tiếp theo |

## 15. Bài tập vận dụng

### Bài tập 1 — Viết lại báo cáo thiếu bằng chứng

**Báo cáo ban đầu:** “Thanh toán không chạy. Dev kiểm tra giúp.”

Hãy nêu các thông tin còn thiếu và viết lại thành một báo cáo ngắn có thể hành động. Tình huống giả định: trên staging, tài khoản thử có giỏ 350.000 đồng; bấm Thanh toán thì UI hiện “Đang xử lý” mãi; API khởi tạo trả 202 với transaction state PENDING; sau 60 giây đơn vẫn chưa đổi trạng thái. Theo yêu cầu, đơn chỉ chuyển PAID khi nhận xác nhận giao dịch cuối.

**Gợi ý đáp án:**

- Cần bổ sung build, trình duyệt/thiết bị, thời điểm, dữ liệu, điều kiện trước, request ID, log/trace, số lần thử, kết quả mong đợi và nguồn yêu cầu.
- Tiêu đề: “Đơn hàng giữ trạng thái chờ sau khi khởi tạo thanh toán trả PENDING trên staging”.
- Expected: đơn ở trạng thái chờ cho tới khi có xác nhận cuối; không chuyển PAID chỉ vì nhận HTTP 202.
- Actual: UI giữ “Đang xử lý” quá 60 giây; chưa có thông tin callback/đối soát.
- Giả thuyết: callback chưa đến, callback bị từ chối, hoặc job đồng bộ trạng thái chưa chạy. Cần kiểm tra trace/webhook; chưa kết luận nguyên nhân.

### Bài tập 2 — Severity hay priority?

**Tình huống A:** Một nút phụ trên trang quản trị bị lệch nhẹ, không ảnh hưởng thao tác.  
**Tình huống B:** Một số khách có thể xem hóa đơn của tài khoản khác qua API nếu biết ID.  
**Tình huống C:** Lỗi hiển thị logo ở trang sự kiện ra mắt lớn vào ngày mai, không ảnh hưởng chức năng.

Hãy đề xuất severity và priority tương đối, giải thích căn cứ.

**Gợi ý đáp án:**

- A: Severity thấp; priority thường thấp, trừ khi có yêu cầu tiếp cận hoặc thương hiệu đặc biệt.
- B: Severity rất cao do rủi ro quyền riêng tư; priority khẩn cấp, cần xử lý và đánh giá sự cố theo quy trình bảo mật.
- C: Severity thấp về chức năng; priority có thể cao hơn do thời điểm sự kiện và tác động truyền thông. Mức cụ thể theo quy ước dự án.

### Bài tập 3 — Xử lý bất đồng trong triage

**Tình huống:** Tester báo lỗi khi đơn hàng PENDING không hiển thị là PAID. Developer cho rằng API trả HTTP 200 nên xử lý thành công. Tài liệu nghiệp vụ nói chỉ chuyển PAID sau xác nhận cuối từ gateway.

Hãy soạn ba ý cần đưa ra trong buổi triage và xác định bằng chứng cần thu thập.

**Gợi ý đáp án:**

1. Nêu căn cứ: HTTP 200 là kết quả giao tiếp; trạng thái nghiệp vụ PENDING khác PAID theo tài liệu đã duyệt.
2. Đưa bằng chứng: response body, trạng thái DB, webhook/transaction query, timeline và correlation ID.
3. Đề nghị xác minh: quy tắc chuyển trạng thái, callback và luồng đối soát; chỉ sửa expected nếu chủ sở hữu nghiệp vụ phê duyệt thay đổi.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Một defect report tốt phải có gì ngoài ảnh chụp màn hình?  
**Đáp án:** Môi trường/phiên bản, điều kiện trước, dữ liệu, bước tái hiện, expected, actual, tần suất, căn cứ và bằng chứng liên quan.

**Câu 2.** Tester có cần biết root cause trước khi tạo defect report không?  
**Đáp án:** Không. Có thể báo failure đã tái hiện và bằng chứng; nguyên nhân là nội dung điều tra tiếp theo.

**Câu 3.** Severity và priority khác nhau thế nào?  
**Đáp án:** Severity nói về mức tác động; priority nói về độ khẩn cấp và thứ tự xử lý theo bối cảnh.

**Câu 4.** Developer không tái hiện được có nghĩa báo cáo chắc chắn sai không?  
**Đáp án:** Không. Cần so sánh build, môi trường, dữ liệu, quyền, thời gian, tải và trạng thái; ghi rõ điều kiện đã thử.

**Câu 5.** Có thể đóng defect ngay khi có commit sửa không?  
**Đáp án:** Không. Cần xác định build chứa sửa, retest, regression theo rủi ro và lưu bằng chứng hoặc quyết định chấp nhận rủi ro.

**Câu 6.** Vì sao cần tách giả thuyết khỏi kết luận?  
**Đáp án:** Để tránh định hướng sai việc sửa và bảo đảm nhóm chỉ hành động dựa trên điều đã được xác minh.

## Ghi nhớ

Trao đổi khiếm khuyết hiệu quả bắt đầu từ **hành vi sản phẩm có thể quan sát**, so sánh với **căn cứ có thẩm quyền**, rồi cung cấp **bằng chứng có ngữ cảnh** để nhóm cùng xác minh. Một báo cáo tốt giúp người khác tái hiện được vấn đề, hiểu tác động và biết bước tiếp theo.

Tester, developer, product, vận hành và các vai trò liên quan cần phối hợp theo trách nhiệm rõ ràng. Severity và priority được đánh giá theo tác động và bối cảnh; triage thống nhất hướng xử lý; retest và regression xác nhận kết quả. Tách dữ kiện khỏi giả thuyết, trao đổi tôn trọng và ghi lại quyết định giúp nhóm giải quyết defect nhanh hơn, giảm tái diễn và đưa ra quyết định phát hành dựa trên bằng chứng.
