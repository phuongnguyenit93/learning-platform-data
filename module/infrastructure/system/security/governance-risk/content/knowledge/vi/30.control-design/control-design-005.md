# Control evidence

Trong quản trị rủi ro an toàn thông tin, tổ chức có thể ban hành chính sách, triển khai công cụ và phân công người chịu trách nhiệm cho nhiều biện pháp kiểm soát. Tuy nhiên, chỉ có tên kiểm soát trong danh mục hoặc lời xác nhận rằng kiểm soát đang hoạt động chưa đủ để chứng minh kiểm soát đạt mục tiêu. Tổ chức cần bằng chứng cho thấy kiểm soát được thiết kế phù hợp, đã được triển khai đúng phạm vi và vận hành có hiệu lực trong khoảng thời gian cần đánh giá.

**Control evidence (bằng chứng kiểm soát)** là thông tin có thể kiểm tra được, được thu thập và lưu giữ để hỗ trợ kết luận về mục tiêu, thiết kế, việc triển khai, hoạt động và hiệu lực của một kiểm soát. Bằng chứng có thể là tài liệu, cấu hình, nhật ký, bản ghi giao dịch, kết quả kiểm thử, quan sát trực tiếp hoặc xác nhận của người có trách nhiệm. Giá trị của bằng chứng phụ thuộc vào mức độ liên quan, độ tin cậy, tính đầy đủ, thời điểm và khả năng truy xuất.

Bài học này trình bày cách xác định yêu cầu bằng chứng, lựa chọn nguồn, thu thập và kiểm tra chất lượng, ghi nhận kết quả vào hồ sơ kiểm soát và quản lý bằng chứng phục vụ đánh giá rủi ro, kiểm toán và cải tiến an toàn thông tin.

## 1. Control evidence là gì?

Control evidence là dữ liệu hoặc thông tin giúp người đánh giá xác minh một nhận định về kiểm soát. Ví dụ, nếu kiểm soát yêu cầu mọi tài khoản quản trị phải bật xác thực đa yếu tố (MFA), bằng chứng có thể gồm danh sách tài khoản trong phạm vi, cấu hình MFA, báo cáo ngoại lệ, nhật ký xác thực và kết quả kiểm thử tài khoản.

Bằng chứng cần trả lời một hoặc nhiều câu hỏi:

- Kiểm soát có mục tiêu rõ ràng và được thiết kế để xử lý rủi ro liên quan không?
- Kiểm soát đã được triển khai trên đúng hệ thống, dữ liệu, người dùng và nhà cung cấp chưa?
- Kiểm soát có thực sự hoạt động trong kỳ đánh giá không?
- Các ngoại lệ, lỗi hoặc lần thất bại được phát hiện và xử lý như thế nào?
- Kết quả kiểm soát có đạt tiêu chí đã đặt ra không?
- Ai thực hiện, ai rà soát, khi nào và trên phạm vi nào?

Một tài liệu có thể là bằng chứng cho một nhận định nhưng không nhất thiết chứng minh mọi khía cạnh của kiểm soát. Chính sách MFA chứng minh tổ chức đã quy định yêu cầu; nó không tự chứng minh MFA đã được bật cho tất cả tài khoản hoặc đã được sử dụng thành công trong từng phiên đăng nhập.

## 2. Vì sao cần bằng chứng kiểm soát?

Bằng chứng giúp tổ chức chuyển từ tuyên bố sang kết luận có căn cứ. Việc quản lý bằng chứng có hệ thống hỗ trợ:

1. **Xác minh hiệu lực kiểm soát:** kiểm tra kiểm soát có thực hiện đúng mục tiêu và phạm vi hay không.
2. **Đánh giá residual risk:** xác định mức độ có thể ghi nhận tác dụng giảm rủi ro của kiểm soát.
3. **Hỗ trợ quyết định:** cung cấp thông tin cho chủ sở hữu rủi ro, lãnh đạo và cấp phê duyệt khi lựa chọn xử lý hoặc chấp nhận rủi ro.
4. **Phục vụ kiểm toán và tuân thủ:** giúp người đánh giá độc lập tái hiện phạm vi, phương pháp, kết quả và căn cứ.
5. **Phát hiện sai lệch:** nhận diện kiểm soát không hoạt động, ngoại lệ quá hạn, phạm vi bỏ sót hoặc dữ liệu không đáng tin cậy.
6. **Theo dõi cải tiến:** so sánh kết quả qua các kỳ và xác minh hành động khắc phục đã đạt mục tiêu.
7. **Làm rõ trách nhiệm:** xác định ai tạo, phê duyệt, rà soát và chịu trách nhiệm về thông tin.

Nếu không có bằng chứng, tổ chức khó phân biệt kiểm soát thực sự hiệu quả với kiểm soát chỉ tồn tại trên tài liệu. Điều này có thể dẫn đến đánh giá residual risk thấp hơn thực tế hoặc chấp nhận rủi ro dựa trên giả định chưa được xác minh.

## 3. Bằng chứng gắn với thiết kế, triển khai và vận hành kiểm soát

Khi đánh giá kiểm soát, cần phân biệt ít nhất ba khía cạnh. Mỗi khía cạnh cần loại bằng chứng phù hợp.

| Khía cạnh | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Thiết kế (design) | Kiểm soát có được thiết kế để xử lý đúng rủi ro và đạt mục tiêu không? | Chính sách, tiêu chuẩn, mô tả kiểm soát, sơ đồ quy trình, ma trận quyền, tiêu chí cấu hình |
| Triển khai (implementation) | Kiểm soát đã được cấu hình, áp dụng và bao phủ đúng đối tượng chưa? | Cấu hình hệ thống, danh sách tài sản, danh sách tài khoản, bản ghi triển khai, hợp đồng và biên bản bàn giao |
| Hiệu lực vận hành (operating effectiveness) | Kiểm soát có hoạt động nhất quán trong kỳ đánh giá không? | Nhật ký, báo cáo chạy định kỳ, ticket, phê duyệt giao dịch, kết quả kiểm thử, bằng chứng xử lý ngoại lệ |

Ví dụ, kiểm soát rà soát quyền truy cập hằng quý có thể có:

- Thiết kế: quy trình quy định phạm vi hệ thống, người rà soát, tiêu chí đánh giá và thời hạn.
- Triển khai: danh sách hệ thống và chủ sở hữu đã được xác định; công cụ có chức năng tạo chiến dịch rà soát.
- Hiệu lực vận hành: hồ sơ các kỳ rà soát, quyết định giữ/thu hồi quyền, ticket xử lý, bằng chứng hoàn thành đúng hạn và kiểm tra độc lập.

Một kiểm soát có thể được thiết kế tốt nhưng chưa triển khai; đã triển khai nhưng vận hành không nhất quán; hoặc vận hành thường xuyên nhưng thiết kế không xử lý đúng rủi ro. Kết luận cần chỉ rõ khía cạnh nào đã được kiểm tra và giới hạn của bằng chứng.

## 4. Các loại bằng chứng kiểm soát

Không có một loại bằng chứng duy nhất phù hợp với mọi kiểm soát. Nên kết hợp các nguồn để kiểm tra chéo khi mức độ trọng yếu yêu cầu.

| Loại bằng chứng | Mô tả | Ví dụ |
|---|---|---|
| Chính sách và quy trình | Quy định mục tiêu, trách nhiệm, tần suất và cách thực hiện | Chính sách quản lý truy cập, quy trình quản lý thay đổi |
| Cấu hình kỹ thuật | Trạng thái cài đặt hoặc tham số đang áp dụng | Cấu hình MFA, quy tắc firewall, chính sách mã hóa |
| Nhật ký hệ thống (logs) | Bản ghi sự kiện và hành động trong hệ thống | Log đăng nhập, log thay đổi quyền, log sao lưu |
| Báo cáo tự động | Kết quả do công cụ tạo theo truy vấn hoặc lịch | Báo cáo tài khoản đặc quyền, báo cáo lỗ hổng, báo cáo tuân thủ cấu hình |
| Hồ sơ giao dịch | Bằng chứng cho một hành động hoặc quyết định cụ thể | Phiếu phê duyệt thay đổi, ticket cấp quyền, biên bản xử lý sự cố |
| Quan sát trực tiếp | Người đánh giá quan sát hoạt động kiểm soát tại thời điểm thực hiện | Quan sát quy trình cấp quyền hoặc diễn tập khôi phục |
| Phỏng vấn/xác nhận | Thông tin từ người thực hiện hoặc chủ sở hữu | Xác nhận trách nhiệm, giải thích ngoại lệ, xác nhận phạm vi |
| Kết quả kiểm thử | Bằng chứng kiểm soát được thử theo tiêu chí xác định | Kết quả restore test, kiểm thử quyền truy cập, kiểm thử cảnh báo |
| Bằng chứng từ bên thứ ba | Thông tin do nhà cung cấp hoặc tổ chức độc lập cung cấp | Báo cáo bảo đảm, chứng nhận, SLA, báo cáo kiểm toán nhà cung cấp |
| Bằng chứng vật lý | Ghi nhận trạng thái kiểm soát tại địa điểm hoặc thiết bị | Nhật ký ra vào, hồ sơ kiểm tra thiết bị, camera theo chính sách |

Phỏng vấn thường hữu ích để hiểu quy trình, nhưng lời nói đơn lẻ thường không đủ để chứng minh kiểm soát đã vận hành. Có thể dùng phỏng vấn để định hướng kiểm tra, sau đó đối chiếu với cấu hình, nhật ký, hồ sơ giao dịch hoặc quan sát.

## 5. Tiêu chí đánh giá chất lượng bằng chứng

Bằng chứng chỉ hữu ích khi hỗ trợ trực tiếp kết luận cần đưa ra. Người thu thập nên đánh giá các tiêu chí sau:

### 5.1. Tính liên quan (relevance)

Bằng chứng phải liên quan đến mục tiêu kiểm soát, phạm vi, kỳ đánh giá và nhận định cần xác minh. Báo cáo MFA của hệ thống thử nghiệm không chứng minh MFA đã bật trên môi trường sản xuất. Báo cáo sao lưu thành công không chứng minh dữ liệu có thể khôi phục nếu chưa có kiểm thử phục hồi.

### 5.2. Độ tin cậy (reliability)

Cần hiểu bằng chứng được tạo ra như thế nào, bởi hệ thống hoặc người nào, có thể bị sửa đổi hay không và có cơ chế kiểm soát nguồn hay không. Nhật ký tự động từ hệ thống được bảo vệ và đồng bộ thời gian thường có độ tin cậy cao hơn một bảng tính được nhập thủ công, nhưng vẫn cần kiểm tra cấu hình, phạm vi và quyền sửa log.

### 5.3. Tính đầy đủ (completeness)

Bằng chứng phải bao phủ toàn bộ phạm vi cần kết luận. Một báo cáo chỉ chứa các tài khoản đã bật MFA không cho biết có tài khoản nào bị bỏ khỏi truy vấn. Cần xác minh tổng số tài khoản, nguồn danh sách, điều kiện lọc và các trường hợp ngoại lệ.

### 5.4. Tính kịp thời (timeliness)

Bằng chứng phải phù hợp với kỳ đánh giá. Ảnh chụp cấu hình từ năm trước có thể không phản ánh trạng thái hiện tại. Với kiểm soát thay đổi liên tục, cần dữ liệu đủ mới hoặc chuỗi bản ghi trong toàn kỳ.

### 5.5. Tính xác thực và toàn vẹn (authenticity and integrity)

Cần có cơ sở xác nhận bằng chứng đến từ nguồn được nêu và không bị thay đổi ngoài kiểm soát. Có thể dùng quyền truy cập hạn chế, chữ ký số, mã băm, dấu thời gian, lưu trữ bất biến hoặc cơ chế kiểm soát phiên bản phù hợp.

### 5.6. Khả năng truy xuất và tái hiện (traceability and reproducibility)

Người đánh giá cần biết bằng chứng thuộc kiểm soát nào, lấy từ đâu, vào lúc nào, do ai thu thập và truy vấn hoặc phương pháp nào đã sử dụng. Với báo cáo tự động, nên lưu tham số truy vấn hoặc mô tả cách tạo để có thể tái hiện khi cần.

### 5.7. Tính đầy đủ về ngữ cảnh

Một ảnh chụp màn hình có thể cho thấy một giá trị cấu hình nhưng thiếu tên hệ thống, môi trường, thời điểm hoặc người thực hiện. Bằng chứng cần đi kèm ngữ cảnh đủ để người khác hiểu nó chứng minh điều gì và không chứng minh điều gì.

## 6. Tính đầy đủ và độ tin cậy: không đánh đồng số lượng với chất lượng

Một tập tin có hàng nghìn dòng không tự động là bằng chứng tốt. Tổ chức cần đánh giá bằng chứng có bao phủ đúng tổng thể, có đại diện và có thể tin cậy không.

Ví dụ, kiểm soát yêu cầu rà soát toàn bộ tài khoản đặc quyền mỗi quý. Một báo cáo liệt kê 90 tài khoản đã được rà soát không đủ để kết luận nếu không biết tổng thể có 90 hay 120 tài khoản. Cần đối chiếu với nguồn danh mục độc lập, xác định tài khoản dịch vụ, tài khoản khẩn cấp, tài khoản nhà cung cấp và tài khoản bị vô hiệu hóa có thuộc phạm vi hay không.

Tương tự, một email xác nhận “đã hoàn thành rà soát” không thay thế được hồ sơ quyết định. Bằng chứng tốt hơn có thể gồm danh sách quyền tại thời điểm rà soát, người phê duyệt, từng quyền được giữ hoặc thu hồi, ticket xử lý và xác nhận hoàn thành.

Khi bằng chứng chưa đầy đủ, cần ghi rõ giới hạn và điều tra thêm. Không nên biến thiếu bằng chứng thành kết luận rằng kiểm soát chắc chắn thất bại; cũng không được coi thiếu bằng chứng là bằng chứng kiểm soát hiệu quả. Kết luận phải phản ánh đúng những gì đã xác minh.

## 7. Lập kế hoạch thu thập bằng chứng

Trước khi yêu cầu tài liệu hoặc xuất dữ liệu, người đánh giá nên xác định cần chứng minh điều gì. Điều này giảm việc thu thập quá nhiều dữ liệu không liên quan và giúp tránh bỏ sót bằng chứng quan trọng.

Một kế hoạch thu thập bằng chứng nên xác định:

1. **Kiểm soát và mục tiêu:** mã kiểm soát, rủi ro liên quan và kết quả cần đạt.
2. **Nhận định cần kiểm tra:** thiết kế, triển khai, vận hành, hiệu lực hoặc nhiều khía cạnh.
3. **Phạm vi:** hệ thống, môi trường, đơn vị, tài khoản, giao dịch, địa điểm và nhà cung cấp.
4. **Kỳ đánh giá:** thời điểm bắt đầu/kết thúc hoặc ngày chụp trạng thái.
5. **Nguồn dữ liệu:** hệ thống nguồn, chủ sở hữu, công cụ và nơi lưu giữ.
6. **Phương pháp:** xem xét tài liệu, kiểm tra cấu hình, lấy mẫu, quan sát, phỏng vấn hoặc kiểm thử.
7. **Tiêu chí chấp nhận:** điều kiện để kết luận đạt, không đạt hoặc cần bổ sung.
8. **Người thực hiện và người rà soát:** trách nhiệm thu thập, xác minh và phê duyệt kết quả.
9. **Yêu cầu bảo vệ:** phân loại dữ liệu, quyền truy cập, mã hóa, che dữ liệu và thời hạn lưu giữ.

Mẫu kế hoạch ngắn:

| Trường | Ví dụ |
|---|---|
| Kiểm soát | Rà soát quyền truy cập đặc quyền hằng quý |
| Mục tiêu | Bảo đảm quyền đặc quyền phù hợp nhiệm vụ và được phê duyệt |
| Nhận định | Kiểm soát vận hành đầy đủ trong quý gần nhất |
| Phạm vi | Tất cả hệ thống sản xuất trong danh mục được phê duyệt |
| Kỳ đánh giá | Quý gần nhất |
| Nguồn | IAM, CMDB, ticket, hồ sơ phê duyệt |
| Phương pháp | Đối chiếu tổng thể, kiểm tra mẫu và xác minh thu hồi quyền |
| Tiêu chí | 100% quyền trong phạm vi có quyết định; quyền không phù hợp được xử lý theo SLA nội bộ |
| Chủ sở hữu | IAM; người rà soát độc lập thuộc quản trị rủi ro/đảm bảo |

## 8. Quy trình thu thập và xác minh bằng chứng

### Bước 1: Xác định nhận định cần chứng minh

Viết nhận định cụ thể, có thể kiểm tra. Ví dụ: “Mọi tài khoản quản trị tương tác với môi trường sản xuất phải sử dụng MFA trong kỳ đánh giá”. Nhận định này rõ hơn câu “MFA được triển khai”.

### Bước 2: Xác định tổng thể và phạm vi

Lấy danh mục tài sản, tài khoản hoặc giao dịch từ nguồn có thẩm quyền. Xác định tiêu chí bao gồm/loại trừ và cách xử lý trường hợp đặc biệt. Ghi nhận nguồn và thời điểm trích xuất.

### Bước 3: Chọn nguồn bằng chứng phù hợp

Ưu tiên nguồn trực tiếp chứng minh hoạt động kiểm soát. Với nhận định về cấu hình, kiểm tra cấu hình. Với nhận định về vận hành theo thời gian, kiểm tra nhật ký hoặc hồ sơ giao dịch. Với nhận định về khả năng khôi phục, cần kết quả thử khôi phục chứ không chỉ báo cáo backup job.

### Bước 4: Thu thập theo phương pháp đã xác định

Yêu cầu dữ liệu hoặc thực hiện truy vấn có kiểm soát. Ghi người thu thập, thời điểm, hệ thống nguồn, bộ lọc, truy vấn và định dạng. Với quan sát hoặc phỏng vấn, ghi người tham gia, nội dung và bối cảnh.

### Bước 5: Kiểm tra nguồn và tính toàn vẹn

Xác minh danh tính nguồn, quyền truy cập, dấu thời gian, phiên bản và khả năng sửa đổi. Khi phù hợp, tính mã băm hoặc lưu bản xuất chỉ đọc để phát hiện thay đổi về sau. Không được sửa dữ liệu nguồn để làm bằng chứng trông hoàn chỉnh hơn.

### Bước 6: Đối chiếu và kiểm tra chéo

So sánh các nguồn độc lập. Ví dụ, đối chiếu danh sách tài khoản từ IAM với danh mục hệ thống và log xác thực; đối chiếu ticket thay đổi với log triển khai; đối chiếu báo cáo backup với kết quả restore test.

### Bước 7: Phân tích sai lệch và ngoại lệ

Xác định mục nào thiếu, trễ, không phù hợp hoặc không có căn cứ. Phân biệt lỗi dữ liệu, lỗi truy vấn, ngoại lệ được phê duyệt và kiểm soát thực sự thất bại. Mọi ngoại lệ cần có người phê duyệt, lý do, phạm vi, thời hạn và biện pháp bù nếu quy trình yêu cầu.

### Bước 8: Kết luận và rà soát độc lập

Đánh giá bằng chứng theo tiêu chí đã định. Kết luận có thể là đạt, đạt một phần, không đạt hoặc chưa đủ bằng chứng theo phương pháp của tổ chức. Người rà soát kiểm tra tính hợp lý, phạm vi và căn cứ trước khi phê duyệt.

### Bước 9: Lưu giữ và liên kết hồ sơ

Lưu bằng chứng cùng mã kiểm soát, kỳ đánh giá, kết quả, phát hiện và hành động. Bảo đảm người có thẩm quyền có thể truy xuất và hiểu cách đi đến kết luận.

## 9. Lấy mẫu bằng chứng

Khi tổng thể lớn, người đánh giá có thể chọn mẫu thay vì kiểm tra từng phần tử. Việc lấy mẫu cần có phương pháp và phạm vi rõ. Mẫu phải phù hợp với mục tiêu, rủi ro và mức độ tin cậy cần đạt.

Các cách lấy mẫu thường gặp:

- **Lấy mẫu ngẫu nhiên:** mỗi phần tử trong tổng thể có cơ hội được chọn theo phương pháp xác định; phù hợp khi muốn giảm thiên lệch lựa chọn.
- **Lấy mẫu theo rủi ro:** ưu tiên tài khoản đặc quyền, hệ thống trọng yếu, thay đổi khẩn cấp hoặc giao dịch có dấu hiệu bất thường.
- **Lấy mẫu theo phân tầng:** chia tổng thể thành nhóm như hệ thống, đơn vị, mức đặc quyền hoặc loại giao dịch rồi chọn mẫu trong từng nhóm.
- **Kiểm tra toàn bộ:** áp dụng khi tổng thể nhỏ, kiểm soát trọng yếu hoặc sai lệch có hậu quả lớn và việc kiểm tra toàn bộ khả thi.

Khi lấy mẫu, cần ghi:

1. Tổng thể và nguồn tạo tổng thể.
2. Tiêu chí chọn mẫu, phương pháp và kích thước mẫu.
3. Kỳ thời gian và các nhóm được bao phủ.
4. Kết quả kiểm tra từng phần tử và ngoại lệ.
5. Giới hạn của kết luận khi suy rộng từ mẫu ra tổng thể.

Không có kích thước mẫu duy nhất phù hợp cho mọi kiểm soát. Kích thước và phương pháp phụ thuộc tần suất kiểm soát, mức độ rủi ro, mức sai lệch dự kiến, mức tin cậy cần đạt và quy định đánh giá áp dụng. Nếu phát hiện sai lệch trong mẫu, cần xem xét nguyên nhân, mức độ lan rộng và khả năng phải mở rộng mẫu hoặc kiểm tra toàn bộ.

## 10. Ví dụ: bằng chứng cho kiểm soát MFA tài khoản đặc quyền

Một tổ chức quy định mọi tài khoản có quyền quản trị môi trường sản xuất phải sử dụng MFA. Kiểm soát được thực hiện liên tục và được rà soát hằng tháng.

### 10.1. Nhận định cần kiểm tra

“Tất cả tài khoản con người và tài khoản quản trị tương tác thuộc phạm vi môi trường sản xuất đều được bảo vệ bằng phương thức MFA được phê duyệt trong kỳ đánh giá; mọi ngoại lệ đều được ghi nhận, phê duyệt và có thời hạn.”

### 10.2. Bằng chứng cần thu thập

| Bằng chứng | Mục đích | Kiểm tra cần thực hiện |
|---|---|---|
| Chính sách và tiêu chuẩn MFA | Xác minh yêu cầu và phạm vi | Phiên bản, ngày hiệu lực, nhóm tài khoản, ngoại lệ được phép |
| Danh mục tài khoản đặc quyền | Xác định tổng thể | Đối chiếu IAM, hệ thống quản trị, CMDB và tài khoản nhà cung cấp |
| Cấu hình MFA | Xác minh triển khai | Tài khoản nào bật/tắt, phương thức nào được dùng, có nhóm bị loại trừ không |
| Nhật ký xác thực | Xác minh vận hành | Đăng nhập thành công/thất bại, phương thức MFA, sự kiện bỏ qua hoặc khôi phục |
| Danh sách ngoại lệ | Xác minh kiểm soát ngoại lệ | Lý do, người phê duyệt, biện pháp bù, ngày hết hạn và trạng thái |
| Ticket khắc phục | Xác minh xử lý sai lệch | Thời điểm phát hiện, người xử lý, kết quả và kiểm tra lại |
| Kết quả kiểm thử | Xác minh khả năng thực thi | Thử truy cập tài khoản thuộc phạm vi và xác nhận MFA được yêu cầu |

### 10.3. Cách đối chiếu

Trước hết, lấy danh sách tài khoản đặc quyền từ nguồn IAM và đối chiếu với danh mục hệ thống sản xuất để tìm tài khoản bị bỏ sót. Tiếp theo, kiểm tra cấu hình MFA cho toàn bộ tổng thể hoặc mẫu phù hợp. Sau đó, đối chiếu log trong kỳ để xác minh cơ chế thực sự được áp dụng. Cuối cùng, kiểm tra từng ngoại lệ và ticket xử lý.

Nếu báo cáo cấu hình cho thấy 98% tài khoản bật MFA, không thể kết luận kiểm soát đạt yêu cầu nếu chính sách yêu cầu 100% và hai phần trăm còn lại là tài khoản đặc quyền không có biện pháp bù. Cần xác định các tài khoản đó có thuộc phạm vi, có ngoại lệ hợp lệ hay không và mức rủi ro phát sinh.

### 10.4. Kết luận minh họa

Giả sử tổ chức phát hiện ba tài khoản nhà cung cấp có quyền quản trị chưa nằm trong báo cáo IAM. Hai tài khoản đã bật MFA nhưng một tài khoản chưa bật và không có ngoại lệ được phê duyệt. Kết luận phù hợp là kiểm soát có sai lệch về tính đầy đủ của tổng thể và có ít nhất một trường hợp không đáp ứng yêu cầu. Cần mở hành động khắc phục, xác minh phạm vi các tài khoản khác và đánh giá lại residual risk.

Không nên chỉ ghi “MFA đạt 98%” mà bỏ qua tài khoản bị thiếu trong nguồn dữ liệu. Tính đầy đủ của tổng thể là một phần quan trọng của kết luận.

## 11. Bằng chứng cho các nhóm kiểm soát thường gặp

| Nhóm kiểm soát | Bằng chứng thường dùng | Lưu ý xác minh |
|---|---|---|
| Quản lý truy cập | Danh sách tài khoản, ma trận quyền, phê duyệt, log, hồ sơ rà soát | Đối chiếu tổng thể và kiểm tra quyền thực tế |
| Quản lý thay đổi | Ticket, phê duyệt, kết quả kiểm thử, log triển khai, rollback | Kiểm tra thay đổi khẩn cấp và thay đổi ngoài quy trình |
| Quản lý lỗ hổng | Báo cáo quét, phân loại, SLA, ticket vá lỗi, kết quả quét lại | Kiểm tra tài sản bỏ sót và lỗ hổng quá hạn |
| Sao lưu và phục hồi | Lịch backup, log job, danh sách bản sao, restore test | Job thành công không chứng minh khôi phục thành công |
| Giám sát và ứng phó | Quy tắc cảnh báo, log, ticket sự cố, lịch trực, kết quả diễn tập | Kiểm tra cảnh báo có được xử lý đúng thời hạn không |
| Mã hóa và quản lý khóa | Cấu hình mã hóa, danh sách khóa, quyền truy cập, log sử dụng khóa | Xác minh vòng đời khóa, phân tách quyền và khôi phục |
| An ninh vật lý | Nhật ký ra vào, danh sách quyền, hồ sơ khách, kiểm tra camera | Xem xét tính toàn vẹn và thời hạn lưu giữ |
| Nhà cung cấp | Hợp đồng, SLA, báo cáo bảo đảm, đánh giá định kỳ, hồ sơ sự cố | Kiểm tra phạm vi dịch vụ và thời kỳ của báo cáo |
| Đào tạo và nhận thức | Danh sách đối tượng, nội dung, kết quả hoàn thành, bài kiểm tra | Hoàn thành khóa học không tự chứng minh hành vi đã thay đổi |

## 12. Quản lý bằng chứng số và khả năng truy nguyên

Bằng chứng số có thể được tạo ra bởi nhiều hệ thống và thay đổi liên tục. Tổ chức cần bảo đảm có thể xác định nguồn, thời điểm, phạm vi và lịch sử xử lý.

Các thông tin nên ghi kèm:

- Mã bằng chứng duy nhất và mã kiểm soát liên quan.
- Tên hệ thống nguồn, môi trường và chủ sở hữu.
- Người thu thập, người cung cấp và thời điểm thu thập.
- Khoảng thời gian dữ liệu bao phủ và múi giờ nếu có liên quan.
- Truy vấn, bộ lọc, phiên bản báo cáo hoặc phương pháp xuất dữ liệu.
- Mã băm hoặc cơ chế xác minh toàn vẹn khi cần.
- Vị trí lưu trữ, phân loại, quyền truy cập và thời hạn lưu giữ.
- Lịch sử xem xét, phê duyệt, bổ sung hoặc thay thế bằng chứng.

Đối với log, cần xem xét đồng bộ thời gian, quyền quản trị, chính sách lưu giữ, tính đầy đủ và khả năng sửa/xóa. Đối với ảnh chụp màn hình, nên giữ thông tin hệ thống, môi trường, thời điểm và người thực hiện. Ảnh chụp đơn lẻ có thể hữu ích nhưng thường cần đối chiếu với dữ liệu nguồn.

### 12.1. Mã băm và lưu trữ bất biến

Mã băm mật mã có thể giúp phát hiện một tệp đã thay đổi so với bản được ghi nhận tại thời điểm tính mã. Tuy nhiên, mã băm không tự chứng minh nguồn gốc, tính chính xác nội dung hoặc việc tệp đã được tạo từ hệ thống hợp lệ. Cần kết hợp với kiểm soát truy cập, dấu thời gian, chữ ký hoặc quy trình xác nhận nguồn khi phù hợp.

Lưu trữ bất biến hoặc cơ chế chống sửa đổi có thể tăng khả năng bảo toàn log và hồ sơ. Việc áp dụng cần xét chi phí, khả năng truy xuất, quyền riêng tư, thời hạn lưu giữ và quy trình xử lý dữ liệu nhạy cảm.

## 13. Bảo vệ dữ liệu trong bằng chứng

Bằng chứng kiểm soát có thể chứa dữ liệu cá nhân, thông tin xác thực, địa chỉ IP, cấu hình nội bộ, sơ đồ kiến trúc, thông tin khách hàng hoặc chi tiết lỗ hổng. Việc thu thập quá mức hoặc chia sẻ sai người có thể tạo thêm rủi ro.

Nguyên tắc quản lý gồm:

1. **Thu thập tối thiểu:** chỉ lấy dữ liệu cần thiết để chứng minh nhận định.
2. **Phân loại và gắn nhãn:** xác định mức độ nhạy cảm và yêu cầu xử lý.
3. **Giới hạn quyền:** chỉ cấp quyền cho người có nhiệm vụ; rà soát quyền định kỳ.
4. **Che hoặc giả danh dữ liệu:** khi không cần giá trị thật, dùng dữ liệu đã che hoặc giả danh nhưng vẫn giữ được khả năng kiểm tra.
5. **Mã hóa khi lưu và truyền:** áp dụng biện pháp phù hợp với mức độ nhạy cảm.
6. **Lưu giữ có thời hạn:** tuân thủ yêu cầu pháp lý, hợp đồng, điều tra và chính sách tổ chức.
7. **Hủy an toàn:** khi hết thời hạn và không còn nghĩa vụ giữ, xóa hoặc hủy theo quy trình được phê duyệt.

Không nên gửi log đầy đủ, danh sách tài khoản hoặc ảnh cấu hình qua kênh không được phê duyệt chỉ để thuận tiện cho việc đánh giá. Có thể cung cấp bản trích xuất đã che dữ liệu không liên quan, miễn là vẫn đủ thông tin để xác minh.

## 14. Bằng chứng từ nhà cung cấp và bên thứ ba

Nhiều kiểm soát được vận hành một phần hoặc toàn bộ bởi nhà cung cấp. Tổ chức có thể sử dụng báo cáo bảo đảm, chứng nhận, kết quả kiểm toán hoặc xác nhận dịch vụ, nhưng phải kiểm tra phạm vi và giới hạn.

Khi xem xét báo cáo của bên thứ ba, cần hỏi:

- Báo cáo bao phủ dịch vụ, pháp nhân, địa điểm và hệ thống nào?
- Kỳ đánh giá có trùng hoặc bao phủ kỳ mà tổ chức cần xác minh không?
- Tiêu chí và mục tiêu kiểm soát có phù hợp với yêu cầu của tổ chức không?
- Có ngoại lệ, phát hiện hoặc ý kiến giới hạn nào không?
- Các dịch vụ phụ/subservice organizations có nằm trong phạm vi không, và phương pháp xử lý phụ thuộc đó là gì?
- Có thư xác nhận bổ sung hoặc bằng chứng về thay đổi trọng yếu sau kỳ báo cáo không?
- Tổ chức cần thực hiện kiểm soát bổ sung ở phía mình (complementary user entity controls) nào?

Chứng nhận hoặc báo cáo độc lập không tự động chứng minh mọi yêu cầu của tổ chức đã được đáp ứng. Cần xác định đúng phạm vi dịch vụ, thời kỳ, tiêu chí và trách nhiệm còn lại của tổ chức sử dụng dịch vụ.

## 15. Kết luận kiểm soát và xử lý phát hiện

Sau khi kiểm tra, người đánh giá cần đưa ra kết luận rõ ràng, tránh chỉ liệt kê tài liệu đã nhận.

Một cấu trúc kết luận có thể gồm:

| Thành phần | Nội dung |
|---|---|
| Nhận định | Điều gì được kiểm tra? |
| Phạm vi và kỳ | Hệ thống, đối tượng và khoảng thời gian nào? |
| Phương pháp | Xem xét tài liệu, kiểm tra cấu hình, lấy mẫu, quan sát hay kiểm thử? |
| Bằng chứng | Nguồn nào đã được thu thập và xác minh? |
| Kết quả | Đạt, đạt một phần, không đạt hoặc chưa đủ bằng chứng theo phương pháp áp dụng |
| Sai lệch | Mô tả trường hợp, phạm vi, nguyên nhân hoặc giới hạn đã phát hiện |
| Tác động | Kiểm soát thất bại có ảnh hưởng đến rủi ro hoặc nghĩa vụ nào? |
| Hành động | Chủ sở hữu, biện pháp, thời hạn và tiêu chí hoàn thành |
| Rà soát | Người xác nhận và ngày phê duyệt kết luận |

Khi phát hiện sai lệch, cần phân biệt:

- Kiểm soát không được thiết kế phù hợp.
- Kiểm soát được thiết kế nhưng chưa triển khai.
- Kiểm soát đã triển khai nhưng không vận hành đúng hoặc không bao phủ đầy đủ.
- Bằng chứng không đủ để kết luận, dù chưa xác định được kiểm soát thất bại.
- Ngoại lệ được phê duyệt nhưng cần đánh giá tính hợp lệ, thời hạn và biện pháp bù.

Các trường hợp này dẫn đến hành động khác nhau. Nếu thiếu bằng chứng, tổ chức có thể cần bổ sung dữ liệu hoặc thực hiện kiểm thử. Nếu kiểm soát thất bại, cần corrective action và đánh giá lại residual risk. Nếu thiết kế không phù hợp, cần thiết kế lại kiểm soát thay vì chỉ yêu cầu người vận hành tuân thủ tốt hơn.

## 16. Hồ sơ bằng chứng và cấu trúc lưu trữ

Tổ chức nên quản lý bằng chứng theo mã kiểm soát và kỳ đánh giá để có thể tìm lại, so sánh và truy xuất lịch sử. Một bản ghi evidence register có thể gồm:

| Trường | Nội dung |
|---|---|
| Evidence ID | Mã định danh duy nhất |
| Control ID | Mã kiểm soát được hỗ trợ |
| Control objective | Mục tiêu kiểm soát |
| Assertion | Nhận định cần chứng minh |
| Evidence description | Mô tả nội dung và loại bằng chứng |
| Source/system | Nguồn tạo và hệ thống liên quan |
| Scope/period | Phạm vi và kỳ dữ liệu |
| Collected by/at | Người thu thập và thời điểm |
| Method/query | Phương pháp, truy vấn, bộ lọc hoặc cách quan sát |
| Integrity/reference | Mã băm, phiên bản, đường dẫn hoặc tham chiếu lưu trữ |
| Sensitivity/access | Phân loại dữ liệu và nhóm được phép truy cập |
| Review result | Kết quả kiểm tra và sai lệch |
| Reviewer/approval | Người rà soát và phê duyệt |
| Retention/disposition | Thời hạn lưu và cách xử lý khi hết hạn |

Nên tách bản gốc, bản làm việc và bản đã che dữ liệu nếu quy trình yêu cầu. Không ghi đè bằng chứng gốc khi cập nhật kết quả; lưu phiên bản mới và lịch sử thay đổi. Đường dẫn lưu trữ cần ổn định và có quyền truy cập được quản lý.

## 17. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu kiểm soát | Xác định mục tiêu, phạm vi, tần suất và bảo đảm kiểm soát được vận hành |
| Người vận hành kiểm soát | Thực hiện hoạt động, tạo và lưu bằng chứng đúng quy trình |
| Chủ sở hữu hệ thống/dữ liệu | Cung cấp dữ liệu nguồn, xác nhận phạm vi và bảo vệ thông tin |
| Quản trị rủi ro | Liên kết bằng chứng với kịch bản, residual risk, appetite và kế hoạch xử lý |
| Bộ phận an toàn thông tin | Hướng dẫn yêu cầu kỹ thuật, xác minh cấu hình và kiểm soát chuyên môn |
| Bộ phận đảm bảo/kiểm toán | Đánh giá độc lập phương pháp, bằng chứng và kết luận theo phạm vi được giao |
| Quản lý nhà cung cấp | Thu thập, rà soát và theo dõi bằng chứng từ bên thứ ba |
| Pháp chế/tuân thủ/quyền riêng tư | Tư vấn nghĩa vụ, quyền truy cập, lưu giữ và chia sẻ bằng chứng |
| Cấp phê duyệt | Xem xét phát hiện trọng yếu, ngoại lệ và quyết định chấp nhận rủi ro theo thẩm quyền |

Người vận hành kiểm soát thường là người tạo bằng chứng; người rà soát cần đủ độc lập để kiểm tra tính hợp lý. Với kiểm soát trọng yếu, nên tránh để cùng một người tự tạo, tự xác nhận và tự phê duyệt kết quả mà không có kiểm tra bổ sung.

## 18. Chỉ số theo dõi chất lượng bằng chứng

Một số chỉ số có thể giúp tổ chức theo dõi khả năng sẵn sàng và chất lượng bằng chứng:

- Tỷ lệ kiểm soát trọng yếu có bằng chứng đầy đủ trong kỳ.
- Tỷ lệ bằng chứng được thu thập đúng hạn.
- Tỷ lệ hồ sơ có nguồn, thời gian, phạm vi và người thu thập rõ ràng.
- Số sai lệch về tính đầy đủ của tổng thể hoặc phạm vi báo cáo.
- Tỷ lệ bằng chứng phải thu thập lại do lỗi nguồn hoặc lỗi truy vấn.
- Số phát hiện lặp lại do kiểm soát không có bằng chứng vận hành.
- Thời gian trung bình để cung cấp bằng chứng theo yêu cầu.
- Tỷ lệ hành động khắc phục được xác minh bằng bằng chứng độc lập.

Chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu và tần suất đo. Không nên dùng số lượng tài liệu hoặc số lượng ảnh chụp màn hình làm đại diện trực tiếp cho chất lượng. Một tập bằng chứng nhỏ nhưng trực tiếp, đầy đủ và đáng tin cậy có thể hữu ích hơn một kho tài liệu lớn nhưng không có liên kết với mục tiêu kiểm soát.

## 19. Những sai lầm thường gặp

- **Dùng chính sách làm bằng chứng vận hành:** chính sách cho thấy yêu cầu đã được quy định, không chứng minh kiểm soát được thực hiện.
- **Chỉ dùng ảnh chụp màn hình:** ảnh có thể thiếu ngữ cảnh, nguồn, thời điểm và tính toàn vẹn; cần đối chiếu với dữ liệu nguồn.
- **Không xác minh tổng thể:** báo cáo có thể bỏ sót tài khoản, hệ thống hoặc giao dịch ngoài bộ lọc.
- **Thu thập sai kỳ:** bằng chứng cũ không phản ánh trạng thái trong kỳ đánh giá.
- **Chỉ dựa vào phỏng vấn:** lời xác nhận cần được hỗ trợ bằng hồ sơ, log, cấu hình hoặc kiểm thử phù hợp.
- **Nhầm backup thành khả năng khôi phục:** log sao lưu thành công không chứng minh dữ liệu có thể phục hồi.
- **Không lưu truy vấn và bộ lọc:** người đánh giá sau không thể tái hiện báo cáo hoặc kiểm tra phạm vi.
- **Bỏ qua ngoại lệ:** tài khoản, hệ thống hoặc nhà cung cấp bị loại khỏi báo cáo có thể chứa rủi ro lớn.
- **Lấy mẫu thiếu phương pháp:** mẫu thuận tiện có thể bỏ qua nhóm rủi ro trọng yếu và không đại diện cho tổng thể.
- **Không bảo vệ dữ liệu bằng chứng:** log và ảnh cấu hình có thể tiết lộ thông tin nhạy cảm hoặc thông tin xác thực.
- **Không liên kết với kết luận:** lưu tài liệu nhưng không nêu bằng chứng hỗ trợ nhận định nào sẽ làm hồ sơ khó sử dụng.
- **Đánh dấu kiểm soát đạt khi chưa đủ bằng chứng:** thiếu bằng chứng cần được ghi nhận đúng mức và điều tra thêm.

## 20. Bài tập tự kiểm tra

Một tổ chức tuyên bố rằng tất cả thay đổi trên môi trường sản xuất đều phải được phê duyệt trước khi triển khai, kiểm thử và có kế hoạch quay lui. Trong kỳ đánh giá, nhóm kiểm soát cung cấp một bảng tính gồm 40 thay đổi và email xác nhận của quản lý rằng “các thay đổi đều đã được phê duyệt”. Không có danh sách tổng thể từ hệ thống quản lý thay đổi và không có log triển khai.

Hãy đánh giá chất lượng bằng chứng và đề xuất cách kiểm tra tiếp:

1. Bảng tính và email hiện có chứng minh được những nhận định nào?
2. Những điểm nào về tính đầy đủ, độ tin cậy và tính kịp thời chưa được xác minh?
3. Cần thu thập thêm nguồn bằng chứng nào?
4. Nếu lấy mẫu, cần xác định tổng thể và phương pháp ra sao?
5. Kết luận tạm thời nên được ghi nhận thế nào?

**Gợi ý trả lời:**

- Bảng tính có thể là danh sách làm việc hoặc bản tổng hợp, email là xác nhận của quản lý; chúng chưa chứng minh toàn bộ thay đổi đã được ghi nhận và phê duyệt đúng thời điểm.
- Chưa biết 40 thay đổi có phải toàn bộ thay đổi sản xuất hay không; bảng tính được tạo từ nguồn nào, có thể sửa không, thời điểm phê duyệt so với triển khai ra sao và có bao gồm thay đổi khẩn cấp không.
- Cần lấy tổng thể từ hệ thống quản lý thay đổi, đối chiếu với log triển khai, pipeline, hệ thống quản lý cấu hình và ticket. Kiểm tra mẫu hồ sơ để xác minh phê duyệt trước triển khai, kết quả kiểm thử và kế hoạch quay lui.
- Tổng thể cần được xác định từ nguồn độc lập phù hợp. Có thể phân tầng theo hệ thống, mức độ rủi ro hoặc loại thay đổi; ưu tiên kiểm tra thay đổi khẩn cấp và thay đổi có tác động lớn. Ghi phương pháp, kích thước mẫu và giới hạn suy rộng.
- Kết luận ban đầu nên là “chưa đủ bằng chứng để xác nhận hiệu lực vận hành trên toàn bộ phạm vi”, đồng thời yêu cầu bổ sung dữ liệu và kiểm tra. Không kết luận kiểm soát đạt chỉ dựa trên email xác nhận.

## 21. Kết nối control evidence với chu trình quản trị rủi ro

Bằng chứng kiểm soát tạo cầu nối giữa thiết kế, vận hành và quyết định quản trị. Khi được thu thập đúng cách, bằng chứng hỗ trợ xác minh kiểm soát, đánh giá residual risk, phát hiện sai lệch, triển khai corrective action và cung cấp căn cứ cho kiểm toán.

```text
Xác định rủi ro và mục tiêu kiểm soát
                ↓
       Thiết kế kiểm soát và tiêu chí
                ↓
     Triển khai và vận hành kiểm soát
                ↓
     Thu thập control evidence
                ↓
 Kiểm tra nguồn, phạm vi và chất lượng
                ↓
       Kết luận hiệu lực kiểm soát
                ↓
 Cập nhật residual risk và hành động
                ↓
       Lưu giữ, theo dõi, kiểm toán
```

Một hồ sơ bằng chứng tốt cần cho biết nhận định nào đang được kiểm tra, bằng chứng đến từ đâu, bao phủ thời gian và phạm vi nào, ai thu thập và rà soát, kết quả là gì và giới hạn còn lại ra sao. Khi tổ chức duy trì được chuỗi thông tin này, các quyết định về kiểm soát và rủi ro có thể được giải thích, kiểm tra lại và cải tiến theo thời gian.
