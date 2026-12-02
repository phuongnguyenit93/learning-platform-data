# Xem xét rủi ro và phê duyệt theo mức ảnh hưởng

Mỗi lần triển khai đều có khả năng làm thay đổi hành vi của hệ thống. Một bản cập nhật giao diện nhỏ có thể chỉ ảnh hưởng một trang; một thay đổi schema có thể tác động tới nhiều dịch vụ; một lần xoay vòng credential sai thứ tự có thể làm toàn bộ ứng dụng mất kết nối. Vì vậy, quy trình triển khai cần đánh giá rủi ro trước khi thay đổi đi vào môi trường đích và xác định mức phê duyệt phù hợp với ảnh hưởng có thể xảy ra.

**Xem xét rủi ro** là quá trình nhận diện điều gì có thể sai, đánh giá khả năng xảy ra và hậu quả, sau đó chọn biện pháp giảm thiểu. **Phê duyệt triển khai** là quyết định có cho phép thực hiện thay đổi trong phạm vi, thời điểm và điều kiện đã xác định hay không. Phê duyệt cần dựa trên bằng chứng và rủi ro còn lại sau khi đã áp dụng biện pháp kiểm soát.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cách tiếp cận này giúp nhóm cân bằng tốc độ phát hành với độ tin cậy. Thay đổi ít ảnh hưởng có thể đi qua quy trình tự động đã được định nghĩa; thay đổi có khả năng gây gián đoạn, mất dữ liệu hoặc ảnh hưởng bảo mật cần được xem xét sâu hơn, có người chịu trách nhiệm và có điều kiện dừng rõ ràng.

## 1. Rủi ro triển khai là gì?

Rủi ro triển khai là khả năng một thay đổi gây ra kết quả không mong muốn trong quá trình đưa phiên bản mới vào sử dụng hoặc trong thời gian sau phát hành. Rủi ro có thể xuất hiện ở nhiều lớp:

- **Ứng dụng:** lỗi logic, lỗi khởi động, tăng độ trễ, rò rỉ bộ nhớ hoặc không tương thích với runtime.
- **Dữ liệu:** migration thất bại, mất dữ liệu, sai lệch dữ liệu hoặc không tương thích giữa schema và phiên bản ứng dụng.
- **Cấu hình và bí mật:** sai endpoint, thiếu quyền, credential hết hạn hoặc secret bị lộ.
- **Hạ tầng và mạng:** thiếu capacity, lỗi DNS, firewall, TLS, storage hoặc tài nguyên không được cấp phát.
- **Dịch vụ phụ thuộc:** API nội bộ hoặc nhà cung cấp ngoài chậm, lỗi hoặc thay đổi hợp đồng.
- **Bảo mật và quyền riêng tư:** mở rộng quyền truy cập, cấu hình sai chính sách hoặc làm lộ dữ liệu.
- **Vận hành:** không phát hiện được lỗi, không thể khôi phục nhanh hoặc không có người trực xử lý.
- **Nghiệp vụ:** giao dịch thất bại, tính sai phí, mất khả năng phục vụ khách hàng hoặc ảnh hưởng doanh thu.

Không phải rủi ro nào cũng đồng nghĩa với lỗi chắc chắn xảy ra. Đánh giá rủi ro giúp nhóm hiểu khả năng và hậu quả để quyết định cần kiểm soát ở mức nào.

Cần phân biệt ba khái niệm:

- **Sự cố (incident):** sự kiện đã xảy ra và đang ảnh hưởng tới dịch vụ hoặc người dùng.
- **Rủi ro (risk):** khả năng một sự kiện xảy ra trong tương lai cùng hậu quả của nó.
- **Vấn đề (problem):** nguyên nhân gốc hoặc điều kiện tiềm ẩn cần được xử lý để ngăn sự cố lặp lại.

Đánh giá trước triển khai tập trung vào rủi ro. Khi rủi ro trở thành sự cố, nhóm chuyển sang quy trình ứng phó sự cố và khôi phục dịch vụ.

## 2. Đánh giá cả xác suất và tác động

Một thay đổi có thể có xác suất lỗi thấp nhưng hậu quả rất lớn. Ngược lại, một lỗi nhỏ có thể dễ xảy ra nhưng chỉ ảnh hưởng một chức năng phụ. Vì vậy, không nên chỉ hỏi “khả năng lỗi là bao nhiêu?” mà cần xem xét cả hậu quả nếu lỗi xảy ra.

### Xác suất xảy ra

Xác suất không nhất thiết phải biểu diễn bằng phần trăm chính xác. Nhóm có thể phân loại định tính dựa trên các yếu tố:

- Mức độ phức tạp và phạm vi thay đổi.
- Số lượng thành phần hoặc nhóm phụ thuộc bị tác động.
- Mức độ mới của công nghệ, thư viện hoặc cách triển khai.
- Chất lượng và độ bao phủ của kiểm thử.
- Lịch sử lỗi của thành phần hoặc loại thay đổi tương tự.
- Mức độ giống nhau giữa staging và production.
- Độ tin cậy của quy trình tự động và khả năng tái lập.
- Mức độ không chắc chắn về cấu hình, dữ liệu hoặc dịch vụ ngoài.

Một thay đổi đã được áp dụng nhiều lần bằng pipeline ổn định thường có độ không chắc chắn thấp hơn một thay đổi mới, chưa có kiểm thử tích hợp hoặc phụ thuộc vào thao tác thủ công.

### Mức độ tác động

Tác động cần được đánh giá theo hậu quả thực tế đối với hệ thống và người sử dụng:

- Số lượng người dùng, tenant, khu vực hoặc dịch vụ bị ảnh hưởng.
- Mức độ suy giảm: một chức năng phụ, một luồng nghiệp vụ hay toàn bộ dịch vụ.
- Khả năng mất, sai hoặc không thể truy cập dữ liệu.
- Ảnh hưởng tới bảo mật, quyền riêng tư và tuân thủ.
- Thiệt hại tài chính hoặc ảnh hưởng tới giao dịch.
- Thời gian cần để phát hiện và khôi phục.
- Khả năng tác động lan sang hệ thống phụ thuộc hoặc khách hàng khác.

Tác động không chỉ phụ thuộc vào số lượng instance. Một dịch vụ được dùng chung bởi nhiều ứng dụng có thể tạo phạm vi ảnh hưởng lớn dù chỉ có một thành phần bị thay đổi.

### Phạm vi ảnh hưởng (blast radius)

Blast radius mô tả phạm vi hệ thống hoặc người dùng có thể bị tác động nếu thay đổi thất bại. Có thể giới hạn phạm vi bằng:

- Triển khai canary trên một số instance.
- Chuyển một tỷ lệ lưu lượng nhỏ.
- Chỉ bật tính năng cho nhóm nội bộ hoặc một tenant.
- Triển khai theo từng vùng hoặc cụm.
- Giới hạn quyền truy cập và phạm vi dữ liệu được phép thay đổi.

Giới hạn blast radius giúp nhóm thu thập tín hiệu sớm trước khi mở rộng. Tuy nhiên, nó không loại bỏ rủi ro toàn cục nếu thay đổi liên quan tới database dùng chung, credential chung hoặc một dịch vụ nền tảng trọng yếu.

## 3. Xem xét khả năng đảo ngược và phát hiện lỗi

Ngoài xác suất và tác động, hai yếu tố có ảnh hưởng lớn tới quyết định phê duyệt là khả năng đảo ngược và khả năng phát hiện.

### Khả năng đảo ngược (reversibility)

Một thay đổi dễ đảo ngược thường có rủi ro vận hành thấp hơn thay đổi không thể hoàn tác. Ví dụ:

- Tắt một feature flag thường nhanh và ít tác động.
- Chuyển lưu lượng về phiên bản cũ có thể thực hiện được nếu artifact cũ còn lưu.
- Khôi phục một file cấu hình có thể đơn giản nếu phiên bản cũ vẫn tương thích.
- Xóa cột database sau khi dữ liệu đã bị loại bỏ có thể không đảo ngược được.
- Gửi email hoặc thực hiện thanh toán thật có thể không thể thu hồi tác động.

Không nên đánh đồng rollback ứng dụng với rollback dữ liệu. Đưa image cũ trở lại không tự khôi phục dữ liệu đã ghi hoặc thay đổi schema. Với thay đổi khó đảo ngược, cần có kế hoạch migration, backup, kiểm tra phục hồi và phương án roll-forward nếu không thể quay về trạng thái cũ.

### Khả năng phát hiện (detectability)

Một lỗi dễ phát hiện bằng health check, log, metric hoặc kiểm thử nghiệp vụ có thể được xử lý sớm hơn. Một lỗi âm thầm, chỉ xuất hiện trong báo cáo cuối ngày hoặc gây sai dữ liệu mà không tạo cảnh báo, có thể tồn tại lâu trước khi được nhận ra.

Nhóm nên hỏi:

- Có metric hoặc log nào cho biết thay đổi đang gây lỗi không?
- Có thể xác định lỗi bắt nguồn từ phiên bản hoặc cấu hình mới không?
- Có kiểm thử tổng hợp (synthetic check) cho luồng nghiệp vụ quan trọng không?
- Có thể theo dõi lỗi theo tenant, vùng, phiên bản hoặc tỷ lệ lưu lượng không?
- Ai nhận cảnh báo và trong thời gian nào?
- Có ngưỡng tự động dừng rollout hoặc giảm lưu lượng không?

Nếu khó phát hiện lỗi, cần bổ sung quan sát hoặc giảm phạm vi triển khai trước khi phê duyệt.

## 4. Phân loại mức rủi ro

Một cách thực tế là dùng ma trận xác suất và tác động để phân loại ban đầu. Mỗi tổ chức có thể điều chỉnh tiêu chí, nhưng nên dùng một quy ước nhất quán để các nhóm hiểu cùng một mức rủi ro.

Ví dụ thang định tính:

| Mức | Xác suất | Tác động |
|---|---|---|
| Thấp | Ít khả năng xảy ra, quy trình đã được kiểm chứng | Ảnh hưởng nhỏ, giới hạn và dễ khôi phục |
| Trung bình | Có một số yếu tố chưa chắc chắn hoặc thay đổi đáng kể | Có thể ảnh hưởng một luồng nghiệp vụ hoặc một nhóm người dùng |
| Cao | Có nhiều yếu tố mới, phụ thuộc phức tạp hoặc kiểm thử chưa đủ | Có thể làm gián đoạn dịch vụ quan trọng, gây sai dữ liệu hoặc ảnh hưởng nhiều khách hàng |
| Nghiêm trọng | Khả năng hoặc hậu quả đòi hỏi kiểm soát đặc biệt | Có thể gây mất dữ liệu lớn, sự cố bảo mật, gián đoạn diện rộng hoặc hậu quả pháp lý/tài chính đáng kể |

Ma trận minh họa:

| Xác suất \ Tác động | Thấp | Trung bình | Cao | Nghiêm trọng |
|---|---|---|---|---|
| Thấp | Thấp | Thấp | Trung bình | Cao |
| Trung bình | Thấp | Trung bình | Cao | Cao |
| Cao | Trung bình | Cao | Cao | Nghiêm trọng |
| Rất cao | Trung bình | Cao | Nghiêm trọng | Nghiêm trọng |

Ma trận này chỉ là ví dụ để thống nhất cách trao đổi, không phải ngưỡng chuẩn áp dụng cho mọi tổ chức. Nhóm cần điều chỉnh theo mức độ quan trọng của dịch vụ, nghĩa vụ tuân thủ, yêu cầu phục hồi và khẩu vị rủi ro đã được tổ chức chấp thuận.

Không nên để điểm số che khuất một rủi ro có hậu quả nghiêm trọng. Ví dụ, xác suất lộ khóa mã hóa có thể được đánh giá thấp, nhưng hậu quả vẫn đủ để yêu cầu phê duyệt bảo mật và kiểm soát riêng.

## 5. Các yếu tố làm tăng hoặc giảm mức rủi ro

Có thể dùng danh sách kiểm tra sau để đánh giá một thay đổi cụ thể.

| Yếu tố | Rủi ro tăng khi | Rủi ro giảm khi |
|---|---|---|
| Phạm vi thay đổi | Chạm nhiều dịch vụ hoặc luồng nghiệp vụ | Thay đổi cô lập, phạm vi rõ |
| Dữ liệu | Có migration phá hủy hoặc chuyển đổi lớn | Thay đổi tương thích và có kiểm tra phục hồi |
| Phụ thuộc | Có API ngoài hoặc dịch vụ dùng chung chưa ổn định | Hợp đồng và khả năng sẵn sàng đã được xác minh |
| Kiểm thử | Thiếu kiểm thử tích hợp hoặc dữ liệu đại diện | Có kiểm thử tự động và kiểm thử nghiệp vụ |
| Triển khai | Thao tác thủ công, nhiều bước không thể lặp | Pipeline tự động, có thể tái lập |
| Quan sát | Không có metric hoặc cảnh báo phù hợp | Có health check, tracing và ngưỡng dừng |
| Khôi phục | Không có artifact cũ hoặc dữ liệu khó phục hồi | Có rollback/roll-forward đã diễn tập |
| Thời điểm | Trùng kỳ tải cao hoặc thiếu người trực | Có cửa sổ phù hợp và người phụ trách |
| Tính tương thích | Phiên bản cũ và mới không thể cùng tồn tại | Có chiến lược tương thích trong giai đoạn chuyển tiếp |
| Quyền và bảo mật | Mở rộng quyền hoặc thay đổi secret trọng yếu | Quyền tối thiểu, audit và xác minh độc lập |

Đánh giá không nên chỉ dựa vào số lượng dòng code thay đổi. Một dòng cấu hình DNS, IAM hoặc database endpoint có thể ảnh hưởng nhiều hệ thống hơn một thay đổi lớn ở giao diện không có trạng thái.

## 6. Chọn mức phê duyệt theo mức ảnh hưởng

Mục tiêu của phê duyệt là bảo đảm người có trách nhiệm phù hợp đã xem xét rủi ro và bằng chứng cần thiết. Mức phê duyệt nên tỷ lệ với ảnh hưởng và độ không chắc chắn của thay đổi.

### Thay đổi rủi ro thấp

Ví dụ:

- Sửa nội dung tĩnh hoặc giao diện không ảnh hưởng dữ liệu.
- Cập nhật thư viện nhỏ đã qua kiểm thử và không thay đổi hợp đồng.
- Thay đổi log level trong phạm vi đã định nghĩa.
- Triển khai lại cùng artifact đã được phê duyệt để khôi phục một instance lỗi.

Cách xử lý phù hợp có thể là phê duyệt trước theo chính sách (pre-approved), kiểm tra tự động trong pipeline và ghi nhận audit. Không cần tạo một vòng họp thủ công cho từng thay đổi nếu điều kiện đã rõ và cơ chế kiểm soát đã được xác minh.

### Thay đổi rủi ro trung bình

Ví dụ:

- Thay đổi một API nội bộ có bên tiêu thụ đã xác định.
- Điều chỉnh timeout, connection pool hoặc cache.
- Thay đổi cấu hình định tuyến trong phạm vi một dịch vụ.
- Nâng cấp thư viện có ảnh hưởng tới runtime nhưng đã có kiểm thử tương thích.

Thường cần reviewer kỹ thuật hoặc service owner xem xét kế hoạch, bằng chứng kiểm thử, phạm vi ảnh hưởng và phương án khôi phục. Có thể dùng canary hoặc rollout theo đợt với tiêu chí theo dõi.

### Thay đổi rủi ro cao

Ví dụ:

- Migration schema ảnh hưởng nhiều dịch vụ.
- Thay đổi database endpoint, credential hoặc khóa mã hóa dùng chung.
- Thay đổi xác thực, phân quyền, network policy hoặc TLS trust.
- Nâng cấp nền tảng hoặc runtime cho nhiều workload.
- Thay đổi có khả năng ảnh hưởng nhiều tenant hoặc luồng giao dịch chính.

Cần có đánh giá của các chủ sở hữu liên quan như service owner, data owner, platform/operations hoặc security. Kế hoạch nên xác định dependency, thứ tự triển khai, cách giới hạn blast radius, tiêu chí dừng, phương án phục hồi và người trực trong thời gian thay đổi.

### Thay đổi có mức ảnh hưởng nghiêm trọng

Ví dụ:

- Thao tác có khả năng làm mất dữ liệu hoặc phá vỡ khả năng phục hồi.
- Thay đổi bảo mật có thể mở quyền truy cập diện rộng.
- Thay đổi hệ thống trọng yếu ảnh hưởng nhiều dịch vụ hoặc khách hàng.
- Migration không thể đảo ngược hoặc chuyển đổi dữ liệu quy mô lớn.
- Thay đổi có nghĩa vụ pháp lý, kiểm toán hoặc phê duyệt đặc biệt.

Cần phê duyệt theo quy trình thay đổi trọng yếu của tổ chức, có người chịu trách nhiệm rõ ràng và bằng chứng phục hồi. Có thể cần kế hoạch truyền thông, cửa sổ triển khai, người giám sát độc lập và điều kiện dừng bắt buộc.

Các ví dụ trên chỉ định hướng. Tổ chức cần định nghĩa cụ thể ai có quyền phê duyệt, mức nào cần nhiều bên tham gia và loại thay đổi nào được miễn phê duyệt thủ công theo chính sách.

## 7. Ai tham gia xem xét và phê duyệt?

Vai trò cần tham gia phụ thuộc vào phần hệ thống bị ảnh hưởng. Không phải mọi thay đổi đều cần tất cả nhóm.

| Vai trò | Trách nhiệm trong xem xét |
|---|---|
| Người đề xuất thay đổi (author) | Mô tả mục tiêu, phạm vi, cách triển khai, kiểm thử và khôi phục |
| Reviewer kỹ thuật | Kiểm tra thiết kế, mã nguồn, tương thích và chất lượng kiểm thử |
| Service owner | Đánh giá ảnh hưởng tới dịch vụ, người dùng và SLO |
| Data owner/DBA | Xem xét schema, migration, backup, tính toàn vẹn và phục hồi dữ liệu |
| Platform/Operations | Đánh giá hạ tầng, capacity, rollout, quan sát và khả năng vận hành |
| Security | Đánh giá quyền truy cập, secret, chứng thư, bề mặt tấn công và yêu cầu bảo mật |
| Change approver | Xác nhận thay đổi đáp ứng chính sách và có thể được thực hiện trong điều kiện đã nêu |
| Incident commander hoặc người trực | Điều phối nếu thay đổi gây sự cố hoặc cần dừng/khôi phục |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ nếu chính sách cho phép. Với thay đổi có rủi ro cao, nên có phân tách trách nhiệm hợp lý để người tạo thay đổi không tự xác nhận toàn bộ các kiểm soát quan trọng của chính mình.

Phê duyệt không chuyển toàn bộ trách nhiệm từ người thực hiện sang người duyệt. Người thực hiện vẫn phải tuân thủ kế hoạch, dừng khi điều kiện không còn đúng và báo cáo sai lệch.

## 8. Bằng chứng cần có trước khi phê duyệt

Một yêu cầu phê duyệt tốt phải giúp người xem hiểu điều gì sẽ thay đổi, thay đổi tác động tới đâu và nhóm sẽ nhận biết hoặc xử lý lỗi như thế nào.

Thông tin thường cần có:

1. **Mục tiêu và lý do:** vấn đề cần giải quyết, lợi ích và lý do triển khai vào thời điểm này.
2. **Phạm vi:** dịch vụ, artifact, môi trường, tenant, vùng hoặc nhóm người dùng liên quan.
3. **Danh tính phiên bản:** commit, artifact digest, phiên bản cấu hình và migration tương ứng.
4. **Phân tích phụ thuộc:** database, API nội bộ, dịch vụ ngoài, hạ tầng và nhóm bị ảnh hưởng.
5. **Đánh giá rủi ro:** xác suất, tác động, blast radius, khả năng đảo ngược và rủi ro còn lại.
6. **Kết quả kiểm thử:** build, unit/integration test, kiểm thử bảo mật, kiểm tra tương thích và kiểm thử nghiệp vụ.
7. **Kế hoạch triển khai:** thứ tự, chiến lược rollout, cửa sổ thay đổi và người thực hiện.
8. **Kế hoạch quan sát:** health check, metric, log, dashboard, cảnh báo và ngưỡng dừng.
9. **Kế hoạch khôi phục:** rollback hoặc roll-forward, backup, kiểm tra phục hồi và điều kiện kích hoạt.
10. **Liên lạc và điều phối:** người trực, nhóm liên quan, cách thông báo và kênh xử lý sự cố.

Bằng chứng cần phù hợp với mức ảnh hưởng. Một thay đổi nhỏ có thể chỉ cần liên kết tới pipeline xanh và mô tả phạm vi. Một migration lớn cần thêm kế hoạch dữ liệu, kiểm tra phục hồi và xác nhận của data owner.

### Phê duyệt phải gắn với đúng thay đổi

Phê duyệt cần tham chiếu tới artifact, digest, commit, cấu hình hoặc kế hoạch cụ thể. Nếu sau khi duyệt nhóm thay artifact, đổi migration, thay phạm vi hoặc đổi thời điểm theo cách làm thay đổi rủi ro, yêu cầu phải được xem xét lại.

Một nút “Approved” chung chung mà không ghi phiên bản hoặc phạm vi sẽ khó chứng minh chính xác điều gì đã được cho phép.

## 9. Quy trình xem xét rủi ro và phê duyệt

Một quy trình có thể triển khai theo các bước sau:

1. **Đăng ký thay đổi:** người đề xuất ghi mục tiêu, phạm vi, artifact và môi trường.
2. **Phân loại:** xác định loại thay đổi, mức ảnh hưởng và yêu cầu chính sách.
3. **Phân tích rủi ro:** xem xét xác suất, tác động, phụ thuộc, blast radius, khả năng phát hiện và đảo ngược.
4. **Chọn biện pháp giảm thiểu:** kiểm thử bổ sung, canary, backup, giới hạn lưu lượng hoặc kế hoạch phục hồi.
5. **Thu thập bằng chứng:** gắn kết quả pipeline, digest, kiểm thử, dashboard và kế hoạch.
6. **Phê duyệt:** người có thẩm quyền xem xét rủi ro còn lại và điều kiện thực hiện.
7. **Thực hiện qua pipeline:** kiểm tra lại điều kiện, triển khai theo thứ tự và ghi nhận kết quả.
8. **Theo dõi sau triển khai:** so sánh chỉ số với ngưỡng đã định.
9. **Đóng thay đổi:** xác nhận kết quả, lưu audit và ghi nhận sai lệch hoặc bài học.

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi"] --> B["Xác định phạm vi và artifact"]
    B --> C["Phân tích xác suất, tác động và khả năng khôi phục"]
    C --> D["Chọn biện pháp giảm thiểu"]
    D --> E["Thu thập bằng chứng"]
    E --> F{"Mức phê duyệt cần thiết?"}
    F -->|Thấp: chính sách tự động| G["Kiểm tra tự động"]
    F -->|Trung bình/Cao| H["Reviewer và owner xem xét"]
    F -->|Nghiêm trọng| I["Phê duyệt thay đổi trọng yếu"]
    G --> J{"Điều kiện đạt?"}
    H --> J
    I --> J
    J -->|Không| K["Bổ sung kiểm soát hoặc từ chối"]
    K --> C
    J -->|Có| L["Triển khai theo kế hoạch"]
    L --> M["Theo dõi và xác minh"]
    M --> N{"Chỉ số ổn định?"}
    N -->|Không| O["Dừng rollout hoặc khôi phục"]
    N -->|Có| P["Đóng thay đổi và lưu bằng chứng"]
~~~

Không phải thay đổi nào cũng cần quy trình thủ công dài. Với thay đổi rủi ro thấp, nhiều bước có thể được tự động hóa và chính sách phê duyệt có thể được định nghĩa trước. Với thay đổi rủi ro cao, pipeline nên dừng ở cổng kiểm soát cho đến khi có phê duyệt phù hợp.

## 10. Gắn phê duyệt với các cổng CI/CD

CI/CD có thể tự động kiểm tra nhiều điều kiện trước khi thay đổi được phép đi tiếp:

- Artifact được tạo từ revision được phép.
- Build và test đạt.
- Kết quả quét bảo mật đáp ứng chính sách.
- Artifact có digest và provenance hợp lệ.
- Migration được kiểm tra theo quy tắc tương thích.
- Manifest và cấu hình hợp lệ.
- Kế hoạch rollout có readiness và health check.
- Có người trực và dashboard phù hợp với mức ảnh hưởng.

Một cổng phê duyệt nên kiểm tra cả **danh tính thay đổi** và **trạng thái điều kiện**. Nếu artifact đã được duyệt nhưng sau đó pipeline kéo một tag khác, việc duyệt trước đó không còn bảo đảm nội dung triển khai giống nhau.

Có thể phân chia cổng theo giai đoạn:

| Giai đoạn | Câu hỏi kiểm soát | Bằng chứng |
|---|---|---|
| Trước build | Revision có hợp lệ và nằm trong phạm vi cho phép? | Commit, review, branch policy |
| Sau build | Artifact có đạt yêu cầu chất lượng và bảo mật? | Test, scan, digest, provenance |
| Trước production | Rủi ro còn lại có được chấp thuận? | Risk review, approval record, rollout plan |
| Trong rollout | Hệ thống có tiếp tục đáp ứng ngưỡng? | Readiness, error rate, latency, business metric |
| Sau rollout | Kết quả thực tế có đạt mục tiêu? | Smoke test, dashboard, audit record |

Cổng tự động không thay thế phán đoán của con người trong những tình huống cần đánh giá nghiệp vụ hoặc chấp nhận rủi ro. Ngược lại, phê duyệt thủ công cũng không thay thế kiểm tra kỹ thuật mà pipeline có thể thực hiện nhất quán.

## 11. Đặt điều kiện dừng và tiêu chí khôi phục trước khi triển khai

Trước khi bắt đầu, nhóm cần xác định khi nào phải dừng rollout. Nếu chỉ quyết định sau khi lỗi xuất hiện, nhóm có thể trì hoãn phản ứng hoặc tranh luận về mức độ nghiêm trọng trong lúc hệ thống đang bị ảnh hưởng.

Ví dụ về điều kiện dừng:

- Tỷ lệ lỗi vượt ngưỡng đã định trong một khoảng thời gian.
- Độ trễ p95 hoặc p99 tăng vượt mức chấp nhận.
- Readiness của instance mới không đạt.
- Số lượng giao dịch thất bại tăng bất thường.
- Hàng đợi hoặc replication lag tăng liên tục.
- Kiểm tra dữ liệu phát hiện sai lệch.
- Cảnh báo bảo mật hoặc lỗi xác thực xuất hiện.
- Một dịch vụ phụ thuộc trọng yếu không đáp ứng.

Kế hoạch khôi phục cần nêu rõ:

- Ai có quyền dừng rollout.
- Cách ngừng tạo instance hoặc chuyển lưu lượng.
- Artifact/config revision nào là phiên bản ổn định trước đó.
- Có thể rollback trực tiếp hay cần roll-forward.
- Dữ liệu đã thay đổi được xử lý như thế nào.
- Cần xác minh những gì trước khi mở lại lưu lượng.

Nếu thay đổi có migration phá hủy hoặc giao dịch không thể đảo ngược, nhóm cần xác định phương án phục hồi dữ liệu riêng. Không nên ghi “rollback nếu lỗi” mà không chỉ ra rollback cái gì, bằng công cụ nào và dữ liệu có tương thích hay không.

## 12. Ví dụ: đánh giá và phê duyệt thay đổi database schema

Giả sử nhóm cần thêm trường trạng thái mới vào database đơn hàng để hỗ trợ quy trình thanh toán. Phiên bản ứng dụng mới sẽ ghi trường này, trong khi phiên bản cũ vẫn đang chạy trong quá trình rolling deployment.

**Nhận diện rủi ro:**

- Schema mới có thể không tương thích với ứng dụng cũ nếu thay đổi constraint hoặc xóa trường cũ.
- Migration có thể khóa bảng và làm tăng độ trễ.
- Một số worker hoặc báo cáo có thể chưa biết trường mới.
- Dữ liệu hiện tại có thể không có giá trị mặc định phù hợp.
- Rollback ứng dụng không tự xóa hoặc hoàn tác dữ liệu đã ghi.

**Biện pháp giảm thiểu:**

- Dùng chiến lược expand-and-contract.
- Thêm trường theo cách tương thích ngược.
- Kiểm thử migration trên dữ liệu đại diện.
- Đo thời gian thực hiện và tác động khóa.
- Triển khai ứng dụng có khả năng đọc cả trạng thái cũ và mới trong giai đoạn chuyển tiếp.
- Theo dõi lỗi ghi, lỗi đọc và sai lệch dữ liệu.
- Chỉ xóa cấu trúc cũ ở một lần thay đổi riêng sau khi không còn consumer sử dụng.

**Phê duyệt:**

Service owner xác nhận tác động tới luồng đơn hàng; data owner hoặc DBA xác nhận migration và phương án phục hồi; platform/operations xác nhận capacity, rollout và giám sát. Nếu thay đổi liên quan tới dữ liệu nhạy cảm hoặc chính sách truy cập, security tham gia xem xét.

**Điều kiện thực hiện:**

- Migration đã được kiểm thử và có kết quả đo.
- Artifact mới có digest đã xác định.
- Kiểm thử tương thích với phiên bản cũ đạt.
- Dashboard và ngưỡng dừng đã sẵn sàng.
- Người phụ trách triển khai và người trực đã được xác định.

Sau khi rollout, nhóm xác minh dữ liệu và luồng nghiệp vụ trước khi chuyển sang bước thu hẹp schema. Nếu lỗi xuất hiện, có thể dừng rollout và khôi phục ứng dụng tương thích; migration dữ liệu được xử lý theo kế hoạch riêng.

## 13. Ví dụ: thay đổi endpoint của dịch vụ thanh toán

Một thay đổi endpoint có thể trông nhỏ trong file cấu hình nhưng ảnh hưởng trực tiếp tới giao dịch tài chính. Nhóm cần đánh giá:

- Endpoint mới thuộc sandbox hay production.
- Chứng thư TLS và DNS có hợp lệ không.
- Credential có được cấp cho đúng môi trường không.
- Hợp đồng API và webhook có tương thích không.
- Có thể chuyển một tỷ lệ nhỏ lưu lượng hoặc dùng canary không.
- Giao dịch đã gửi tới endpoint cũ có được đối soát đầy đủ không.
- Nếu chuyển ngược endpoint, trạng thái giao dịch đang xử lý được giải quyết thế nào.

Đây thường là thay đổi cần service owner và nhóm vận hành xem xét; nếu credential, quyền hoặc dữ liệu thanh toán bị ảnh hưởng, cần security và các chủ sở hữu nghiệp vụ liên quan. Phê duyệt cần gắn với endpoint, credential revision và kế hoạch đối soát cụ thể, nhưng tuyệt đối không ghi giá trị secret vào yêu cầu phê duyệt.

## 14. Xử lý thay đổi khẩn cấp

Có những tình huống cần thay đổi nhanh để khắc phục sự cố hoặc lỗ hổng đang bị khai thác. Quy trình khẩn cấp có thể rút gọn một số bước, nhưng vẫn cần giới hạn quyền và ghi nhận quyết định.

Một quy trình khẩn cấp nên:

1. Ghi rõ sự cố hoặc lý do cần thay đổi ngay.
2. Xác định phạm vi tối thiểu cần thay đổi để giảm tác động.
3. Có người chịu trách nhiệm kỹ thuật và người có thẩm quyền chấp thuận theo chính sách.
4. Thực hiện kiểm tra nhanh phù hợp với thời gian và mức độ khẩn cấp.
5. Dùng pipeline hoặc thao tác có thể truy vết, tránh thay đổi không ghi nhận.
6. Theo dõi chặt chẽ sau khi áp dụng.
7. Thực hiện review sau thay đổi để hoàn thiện bằng chứng và đánh giá phần rủi ro còn lại.

Emergency change không nên trở thành lối tắt thường xuyên để bỏ qua kiểm soát. Tổ chức cần định nghĩa rõ điều kiện được xem là khẩn cấp, người có quyền chấp thuận và thời hạn hoàn tất review sau triển khai.

## 15. Những nhầm lẫn thường gặp

**“Thay đổi ít dòng code thì rủi ro thấp.”** Phạm vi và hậu quả quan trọng hơn số dòng. Một thay đổi DNS, IAM hoặc schema có thể tác động diện rộng.

**“Pipeline xanh nghĩa là không còn rủi ro.”** Kiểm thử chỉ bao phủ những điều kiện đã được kiểm tra. Phụ thuộc ngoài, dữ liệu production và hành vi dưới tải vẫn có thể tạo rủi ro còn lại.

**“Mọi thay đổi production đều cần cùng một cấp phê duyệt.”** Mức phê duyệt nên tương xứng với tác động và độ không chắc chắn. Quy trình đồng nhất có thể làm chậm thay đổi nhỏ mà không tăng kiểm soát ở thay đổi lớn.

**“Người phê duyệt chịu toàn bộ trách nhiệm.”** Người thực hiện vẫn chịu trách nhiệm tuân thủ kế hoạch và dừng khi điều kiện thay đổi. Người phê duyệt xác nhận rủi ro trong phạm vi được trình bày.

**“Đã có rollback nên có thể chấp nhận mọi rủi ro.”** Rollback có thể không đảo ngược dữ liệu, giao dịch hoặc tác động bên ngoài. Cần kiểm tra khả năng phục hồi thực tế.

**“Phê duyệt có thể dùng cho bất kỳ artifact nào cùng version.”** Phê duyệt phải gắn với digest, cấu hình, migration và phạm vi cụ thể. Thay đổi các yếu tố đó có thể yêu cầu xem xét lại.

**“Thay đổi khẩn cấp không cần audit.”** Mọi thay đổi production cần truy vết. Quy trình khẩn cấp có thể giảm bước trước triển khai nhưng phải lưu lý do, người chấp thuận và kết quả.

## 16. Checklist trước khi cho phép triển khai

Trước khi phê duyệt, người xem xét nên có thể trả lời:

- Mục tiêu và phạm vi thay đổi đã rõ chưa?
- Dịch vụ, dữ liệu, cấu hình và nhóm người dùng nào bị ảnh hưởng?
- Xác suất, tác động và blast radius đã được đánh giá chưa?
- Có rủi ro bảo mật, quyền riêng tư hoặc tuân thủ nào không?
- Artifact, commit, digest và migration có được xác định chính xác không?
- Kiểm thử nào đã chạy và còn giới hạn nào chưa được kiểm tra?
- Có phụ thuộc nào chưa sẵn sàng hoặc chưa tương thích không?
- Biện pháp giảm thiểu đã đủ để đưa rủi ro còn lại về mức chấp nhận được chưa?
- Người có thẩm quyền phù hợp đã xem xét chưa?
- Có kế hoạch rollout, giám sát, điều kiện dừng và khôi phục cụ thể không?
- Người thực hiện, người trực và kênh liên lạc đã được xác định chưa?
- Phê duyệt có gắn với đúng phiên bản và phạm vi triển khai không?

Sau khi triển khai, nhóm cần ghi lại:

- Artifact/config revision thực tế đã được áp dụng.
- Thời điểm bắt đầu, kết thúc và phạm vi rollout.
- Kết quả health check và kiểm thử nghiệp vụ.
- Các chỉ số vận hành so với ngưỡng đã thống nhất.
- Sai lệch so với kế hoạch, quyết định dừng hoặc khôi phục nếu có.
- Người xác nhận hoàn tất và bài học cần cập nhật vào quy trình.

## 17. Kết nối đánh giá rủi ro với vòng đời triển khai

Xem xét rủi ro và phê duyệt không phải một bước tách rời khỏi kỹ thuật triển khai. Nó dựa trên artifact, cấu hình, dữ liệu, phụ thuộc, môi trường đích, chiến lược rollout và khả năng quan sát. Mỗi quyết định phê duyệt cần gắn với một thay đổi cụ thể cùng các điều kiện thực hiện có thể kiểm tra.

Khi mức phê duyệt phù hợp với mức ảnh hưởng, nhóm có thể xử lý nhanh các thay đổi đã được kiểm chứng và dành sự xem xét sâu hơn cho thay đổi có hậu quả lớn hoặc khó đảo ngược. Pipeline cung cấp bằng chứng lặp lại được; service owner và các nhóm chuyên môn đánh giá tác động; người có thẩm quyền chấp thuận rủi ro còn lại; hệ thống quan sát xác nhận kết quả sau triển khai.

Cách làm này giúp việc phát hành có trách nhiệm và có thể truy vết. Nhóm biết ai đã quyết định, dựa trên bằng chứng nào, điều kiện nào phải được giữ trong khi triển khai và khi nào cần dừng hoặc khôi phục để bảo vệ dịch vụ, dữ liệu và người dùng.

