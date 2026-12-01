# Giữ đánh giá phù hợp mức rủi ro và tránh thủ tục không tạo bằng chứng

Operational Readiness Review (ORR) cần giúp tổ chức hiểu dịch vụ có thể được vận hành an toàn đến đâu, rủi ro nào còn tồn tại và ai có thẩm quyền quyết định đưa dịch vụ vào production. Để làm được điều đó, phạm vi đánh giá phải tương xứng với tác động có thể xảy ra. Một API nội bộ ít ảnh hưởng không cần cùng một quy trình phê duyệt như nền tảng thanh toán hoặc hệ thống điều khiển hoạt động thiết yếu. Tuy vậy, dịch vụ nhỏ vẫn phải có những kiểm soát cơ bản phù hợp với rủi ro của nó.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Cách tiếp cận theo rủi ro giúp tập trung thời gian vào những hành trình, phụ thuộc và chế độ lỗi có hậu quả lớn. Nó cũng giúp tránh các thủ tục chỉ tạo thêm biểu mẫu, cuộc họp hoặc chữ ký mà không chứng minh kiểm soát có hiệu lực.

## 1. Đánh giá theo rủi ro có nghĩa là gì?

Đánh giá theo rủi ro (risk-based readiness assessment) là cách xác định mức độ sâu, phạm vi và hình thức kiểm tra dựa trên tác động có thể xảy ra khi dịch vụ lỗi, xác suất hoặc khả năng phơi nhiễm, mức độ không chắc chắn và khả năng phát hiện, ứng phó, khôi phục. Kết quả là một kế hoạch đánh giá phù hợp với bối cảnh dịch vụ thay vì một danh sách câu hỏi giống nhau cho mọi hệ thống.

Nguyên tắc này có hai vế:

- **Tăng mức kiểm tra khi rủi ro tăng:** Dịch vụ có ảnh hưởng lớn, dữ liệu nhạy cảm, phụ thuộc phức tạp hoặc khả năng khôi phục khó cần bằng chứng mạnh hơn, reviewer phù hợp hơn và quyết định ở cấp có thẩm quyền tương ứng.
- **Giữ quy trình gọn khi rủi ro thấp:** Chỉ yêu cầu những kiểm soát thực sự liên quan. Có thể dùng bằng chứng tự động, mẫu đánh giá ngắn hoặc phê duyệt không cần họp nếu chính sách cho phép và vẫn truy vết được kết luận.

Đánh giá theo rủi ro không phải cách bỏ qua yêu cầu bắt buộc, hạ thấp tiêu chí để kịp phát hành hoặc coi dịch vụ ít người dùng là không quan trọng. Một hệ thống chạy theo lịch có thể ảnh hưởng đến chốt sổ; một API nội bộ có thể nằm trên đường đi của mọi giao dịch. Mức rủi ro phải được xác định từ hành trình và hậu quả thực tế.

Một ORR có ích phải trả lời được ba câu hỏi: điều gì có thể xảy ra, bằng chứng nào cho thấy tổ chức có thể phát hiện và xử lý điều đó, và ai chấp nhận rủi ro còn lại. Nếu một hoạt động không giúp trả lời câu hỏi nào, cần xem lại lý do duy trì hoạt động đó.

## 2. Xác định rủi ro trước khi chọn thủ tục

Không thể chọn độ sâu đánh giá chỉ từ tên dịch vụ, ngôn ngữ lập trình hoặc số lượng máy chủ. Trước tiên, hãy mô tả dịch vụ làm gì, ai phụ thuộc vào nó, hành trình quan trọng nào được hỗ trợ và hậu quả khi dịch vụ suy giảm.

### Các chiều rủi ro cần xem xét

| Chiều đánh giá | Câu hỏi | Ví dụ tín hiệu rủi ro cao |
|---|---|---|
| Tác động nghiệp vụ | Nếu dịch vụ ngừng hoạt động hoặc trả dữ liệu sai, kết quả nào bị ảnh hưởng? | Giao dịch không thể hoàn tất, mất doanh thu đáng kể, dừng hoạt động thiết yếu |
| Phạm vi ảnh hưởng | Có bao nhiêu người dùng, quy trình hoặc dịch vụ phụ thuộc? | Nhiều sản phẩm hoặc nhiều khu vực cùng phụ thuộc vào một API |
| Tính quan trọng về thời gian | Hậu quả xuất hiện ngay hay tích lũy đến một thời hạn nghiệp vụ? | Giao dịch thời gian thực, xử lý cuối ngày có hạn chốt sổ |
| Dữ liệu | Dịch vụ xử lý loại dữ liệu nào và hậu quả khi mất, lộ hoặc sai dữ liệu? | Dữ liệu cá nhân nhạy cảm, thông tin tài chính, dữ liệu cần tính toàn vẹn cao |
| Bảo mật và lạm dụng | Dịch vụ có quyền hạn gì, có bề mặt tấn công hoặc khả năng bị lạm dụng nào? | Quyền quản trị, xử lý danh tính, truy cập dữ liệu diện rộng |
| Phụ thuộc | Có bao nhiêu hệ thống, nhà cung cấp hoặc nhóm bên ngoài tham gia? | Chuỗi phụ thuộc dài, một nhà cung cấp không có phương án thay thế |
| Khả năng phục hồi | Có thể khôi phục trong thời gian cần thiết và có mất dữ liệu chấp nhận được không? | Restore chưa thử, phụ thuộc không thể thay thế, RTO/RPO khó đáp ứng |
| Khả năng phát hiện | Có thể nhận ra lỗi trước khi tác động lan rộng không? | Không có telemetry cho hành trình quan trọng, cảnh báo không có người nhận |
| Mức độ thay đổi | Thay đổi có mới, lớn, khó đảo ngược hoặc chưa có lịch sử vận hành không? | Di chuyển dữ liệu, thay đổi schema, thay nền tảng hoặc mở rộng quyền |
| Bằng chứng và độ không chắc chắn | Nhận định có dựa trên dữ liệu thực tế hay giả định? | Thiếu dữ liệu tải, chưa biết consumer, chưa diễn tập sự cố |

Đừng chỉ đếm số lượng yếu tố. Một rủi ro đơn lẻ nhưng có hậu quả nghiêm trọng có thể quyết định mức đánh giá. Ngược lại, nhiều yếu tố nhỏ có thể được kiểm soát bằng một cơ chế chung đã được kiểm chứng.

### Phân biệt tác động, khả năng xảy ra và độ không chắc chắn

Tác động cho biết mức thiệt hại nếu sự kiện xảy ra. Khả năng xảy ra phản ánh mức độ dễ gặp hoặc tần suất của sự kiện trong bối cảnh cụ thể. Độ không chắc chắn cho biết tổ chức hiểu tình huống đó đến đâu. Ba yếu tố không nên bị gộp thành một con số duy nhất nếu việc gộp làm mất thông tin cần thiết để quyết định.

Ví dụ:

- Một dịch vụ tra cứu nội bộ có thể có nhiều lỗi timeout nhưng người dùng có phương án thay thế và dữ liệu không bị thay đổi. Tần suất lỗi cao chưa chắc đồng nghĩa tác động nghiêm trọng.
- Một job đối soát chạy một lần mỗi đêm có thể ít khi lỗi, nhưng nếu thất bại thì không thể hoàn tất báo cáo đúng hạn. Xác suất thấp không loại bỏ tác động lớn.
- Một dịch vụ mới chưa có lịch sử sự cố có thể chưa biết xác suất lỗi. Thiếu dữ liệu là độ không chắc chắn cần được bù bằng thử nghiệm, rollout giới hạn và giám sát tăng cường.

Khi không đủ dữ liệu để ước lượng xác suất, ghi rõ điều chưa biết và chọn biện pháp kiểm soát tương ứng. Không mặc định “chưa có sự cố” có nghĩa là “rủi ro thấp”.

## 3. Phân tầng để quyết định độ sâu đánh giá

Tổ chức có thể dùng các mức rủi ro như thấp, trung bình, cao và rất cao hoặc một mô hình phân loại riêng. Điều quan trọng là có tiêu chí, ví dụ và quyền phê duyệt rõ ràng. Mức phân tầng là công cụ chọn cách đánh giá, không phải nhãn để gắn vĩnh viễn cho dịch vụ.

Ví dụ mô hình phân tầng tham khảo:

| Mức | Đặc điểm thường gặp | Cách đánh giá phù hợp |
|---|---|---|
| Thấp | Phạm vi nhỏ, không nằm trên hành trình trọng yếu, dữ liệu ít nhạy cảm, có phương án thay thế đơn giản | Tự đánh giá có lưu vết, kiểm tra các kiểm soát nền tảng, reviewer theo mẫu hoặc kiểm tra chọn mẫu |
| Trung bình | Có consumer nội bộ quan trọng, tác động có giới hạn, phụ thuộc đã biết và có cách khôi phục | Reviewer kỹ thuật và vận hành xác nhận bằng chứng, đánh giá cảnh báo/runbook và kế hoạch rollback |
| Cao | Hành trình khách hàng hoặc quy trình kinh doanh quan trọng, nhiều phụ thuộc, dữ liệu nhạy cảm hoặc yêu cầu phục hồi chặt | ORR đa chuyên môn, bằng chứng kiểm thử trực tiếp, xác nhận business owner và operations owner, decision maker được ủy quyền |
| Rất cao | Ảnh hưởng diện rộng hoặc thiết yếu, hậu quả lớn về an toàn, tài chính, pháp lý, bảo mật hay liên tục hoạt động | Đánh giá độc lập sâu, diễn tập kịch bản, kiểm soát bắt buộc, phê duyệt cấp cao và kế hoạch triển khai/khôi phục chặt chẽ |

Các mô tả trên là ví dụ. Tổ chức cần hiệu chỉnh ngưỡng theo ngành, khẩu vị rủi ro, nghĩa vụ pháp lý, cấu trúc vận hành và mức độ phụ thuộc thực tế. Một dịch vụ có thể được phân tầng khác nhau cho những thay đổi khác nhau: cập nhật nội dung tĩnh và thay đổi schema dữ liệu cốt lõi không nên tự động có cùng mức đánh giá.

### Quy tắc chọn mức khi có nhiều tín hiệu

Một cách thực dụng là áp dụng quy tắc “yếu tố nghiêm trọng nhất quyết định mức tối thiểu”. Nếu dịch vụ có một yếu tố bắt buộc phải đánh giá ở mức cao, các yếu tố còn lại thấp không làm giảm yêu cầu đó. Ví dụ, dịch vụ chỉ có ít consumer nhưng xử lý dữ liệu nhạy cảm hoặc có quyền quản trị diện rộng vẫn cần reviewer bảo mật và kiểm soát tương ứng.

Nếu các tín hiệu nằm giữa hai mức, hãy chọn mức cao hơn khi:

- Hậu quả có thể không đảo ngược.
- Không có phương án thay thế hoặc khôi phục đã kiểm chứng.
- Bằng chứng hiện tại yếu hoặc không đại diện.
- Có thay đổi lớn về kiến trúc, dữ liệu, quyền hoặc phụ thuộc.
- Có nghĩa vụ bắt buộc yêu cầu kiểm soát sâu hơn.

Có thể chọn mức thấp hơn khi có bằng chứng rõ rằng phạm vi và tác động đã được giới hạn, biện pháp bảo vệ hoạt động và người có thẩm quyền xác nhận. Mọi điều chỉnh mức rủi ro cần ghi lý do và người phê duyệt.

## 4. Chuyển mức rủi ro thành kế hoạch đánh giá

Sau khi phân tầng, người điều phối ORR xác định những kiểm soát cần xem, loại bằng chứng, reviewer, hình thức đánh giá và thẩm quyền quyết định. Mục tiêu là đủ bằng chứng để trả lời các rủi ro đã nhận diện.

### Ma trận phạm vi đánh giá tham khảo

| Nội dung | Thấp | Trung bình | Cao / Rất cao |
|---|---|---|---|
| Ownership và hỗ trợ | Owner và đầu mối hỗ trợ được ghi nhận | Xác nhận owner, consumer chính và escalation | Xác nhận trách nhiệm nghiệp vụ/kỹ thuật/vận hành, trực, hỗ trợ và phụ thuộc trọng yếu |
| SLI/SLO | Chỉ số sức khỏe phù hợp với chức năng | SLI cho hành trình chính, mục tiêu được owner thống nhất | SLI/SLO có cơ sở dữ liệu, error budget hoặc cơ chế theo dõi độ tin cậy được thống nhất |
| Năng lực | Kiểm tra giới hạn và tải dự kiến cơ bản | Kiểm thử đại diện cho tải thông thường và đỉnh | Kiểm thử tải/khả năng mở rộng, headroom, giới hạn bảo vệ và tình huống suy giảm phụ thuộc |
| Observability | Log/metric cơ bản và người xem được | Dashboard và cảnh báo cho lỗi quan trọng | Telemetry gắn hành trình, cảnh báo đã kiểm thử, phân biệt lỗi nội bộ và phụ thuộc |
| Runbook và sự cố | Hướng dẫn hỗ trợ và owner | Runbook cho tình huống thường gặp, escalation rõ | Diễn tập kịch bản, vai trò chỉ huy, liên hệ khẩn cấp và quy trình truyền thông |
| Backup và recovery | Theo chính sách nền tảng nếu dữ liệu có liên quan | Có bằng chứng backup/restore phù hợp | Kiểm thử khôi phục, RTO/RPO, tính toàn vẹn và phụ thuộc phục hồi |
| Bảo mật và dữ liệu | Kiểm soát mặc định của nền tảng | Rà soát quyền, secrets và phân loại dữ liệu | Đánh giá chuyên môn, threat/risk review và phê duyệt ngoại lệ theo thẩm quyền |
| Phê duyệt | Luồng phê duyệt đơn giản có lưu vết | Service/operations owner và reviewer liên quan | ORR chính thức, reviewer đa chuyên môn và decision maker được ủy quyền |
| Sau triển khai | Theo dõi thông thường | Theo dõi tăng cường trong thời gian xác định | Rollout theo giai đoạn, guardrail, hypercare và điều kiện dừng rõ |

Ma trận không phải danh sách miễn trừ. Chính sách bảo mật, quyền riêng tư, quản lý thay đổi hoặc yêu cầu pháp lý có thể áp dụng cho mọi mức rủi ro. Nếu một kiểm soát bắt buộc không nằm trong ma trận, vẫn phải thực hiện.

### Mỗi kiểm soát phải gắn với rủi ro

Với từng kiểm soát, ghi:

1. Rủi ro hoặc hành trình mà kiểm soát bảo vệ.
2. Mục tiêu kiểm soát: ngăn ngừa, phát hiện, giới hạn tác động hay khôi phục.
3. Bằng chứng cần có và tiêu chí đạt.
4. Người thực hiện, reviewer và người chấp nhận kết quả.
5. Hành động khi không đạt.

Ví dụ, cảnh báo độ trễ p95 không nên được thêm chỉ vì dashboard nào cũng có latency. Hãy xác định hành trình nào bị ảnh hưởng, mức trễ nào làm người dùng không hoàn thành công việc, nguồn metric nào phản ánh đúng trải nghiệm và cảnh báo phải đến ai. Nếu không có hành động cụ thể khi ngưỡng bị vượt, cảnh báo có thể chỉ tạo tiếng ồn.

## 5. Phân biệt kiểm soát bắt buộc, kiểm soát theo rủi ro và lựa chọn tùy chọn

Không phải mọi yêu cầu đều có thể điều chỉnh theo mức rủi ro. Trước khi tinh giản quy trình, hãy phân loại yêu cầu:

| Loại yêu cầu | Cách áp dụng | Có thể miễn hoặc thay thế không? |
|---|---|---|
| Bắt buộc theo pháp luật, hợp đồng hoặc chính sách | Áp dụng theo phạm vi đã quy định | Chỉ theo cơ chế ngoại lệ hợp lệ nếu văn bản cho phép; ORR không tự miễn |
| Kiểm soát nền tảng bắt buộc | Áp dụng cho các dịch vụ thuộc phạm vi nền tảng | Theo quy trình quản trị nền tảng, không tự bỏ qua |
| Kiểm soát theo rủi ro | Chọn dựa trên tác động, khả năng xảy ra, phụ thuộc và độ không chắc chắn | Có thể điều chỉnh độ sâu nếu có bằng chứng và người có thẩm quyền xác nhận |
| Thực hành khuyến nghị | Áp dụng khi tạo giá trị rõ hoặc chi phí phù hợp | Có thể chọn cách khác nếu đạt mục tiêu tương đương |
| Thủ tục nội bộ không còn giá trị | Xem xét loại bỏ hoặc tự động hóa | Có thể bỏ sau khi xác nhận không làm mất kiểm soát hoặc dấu vết cần thiết |

Một số kiểm soát nền tảng như quản lý danh tính, lưu trữ secrets, phân quyền tối thiểu và audit log có thể được thực hiện tập trung. Khi đó, ORR của dịch vụ nên xác minh dịch vụ đã kế thừa và cấu hình đúng kiểm soát đó, không cần lặp lại toàn bộ cuộc đánh giá nền tảng. Tuy nhiên, phải có bằng chứng phạm vi áp dụng và trách nhiệm của nền tảng.

Không được dùng phân tầng rủi ro để bỏ yêu cầu bắt buộc, che giấu ngoại lệ hoặc chuyển rủi ro sang nhóm vận hành mà không có sự chấp nhận hợp lệ. Nếu không rõ một yêu cầu có bắt buộc hay không, cần hỏi owner của chính sách hoặc bộ phận quản trị liên quan trước khi đánh dấu không áp dụng.

## 6. Bằng chứng thực chất khác với thủ tục hình thức

Một hoạt động ORR chỉ tạo giá trị khi nó giúp xác nhận kiểm soát đang hoạt động, phát hiện một khoảng trống hoặc tạo ra quyết định có trách nhiệm. Tên biểu mẫu, số lượng chữ ký và số cuộc họp không phải bằng chứng về độ sẵn sàng.

### Tiêu chí của bằng chứng tốt

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Có liên hệ với rủi ro | Bằng chứng cho thấy kiểm soát nào đang giảm rủi ro nào? | Kiểm thử cảnh báo cho hành trình checkout |
| Có thể tái kiểm tra | Reviewer có thể truy cập nguồn hoặc tái hiện kết quả không? | Báo cáo test có phiên bản, thời điểm, môi trường và kết quả |
| Đúng phạm vi | Bằng chứng có thuộc dịch vụ và thay đổi đang đánh giá không? | Kết quả tải trên cấu hình gần với production |
| Còn hiệu lực | Có thay đổi nào khiến bằng chứng cũ không còn đại diện? | Kiểm thử restore sau khi thay đổi cách mã hóa hoặc lưu trữ |
| Có tiêu chí đạt | Người khác có thể hiểu tại sao kết quả được coi là đạt không? | Cảnh báo đến đúng tuyến trực trong thời gian mục tiêu |
| Có owner | Ai chịu trách nhiệm duy trì kiểm soát sau release? | Operations owner nhận dashboard và lịch trực |

Ví dụ bằng chứng yếu:

- Một checkbox “monitoring configured” nhưng không có dashboard hoặc kết quả kiểm tra.
- Một runbook có nội dung nhưng chưa xác nhận người trực có quyền truy cập.
- Một email nói “đã kiểm thử” mà không có phạm vi, phiên bản, môi trường và kết quả.
- Một cuộc họp có đủ người nhưng không có phát hiện, quyết định hoặc hành động được ghi lại.
- Một báo cáo tải của phiên bản cũ được dùng cho thay đổi lớn về truy vấn hoặc kiến trúc.

Ví dụ bằng chứng mạnh:

- Kịch bản lỗi được kích hoạt trong môi trường phù hợp; cảnh báo xuất hiện, đến đúng nhóm trực và người nhận thực hiện được hành động trong runbook.
- Bài kiểm thử tải mô tả profile lưu lượng, giới hạn hệ thống, kết quả latency/error, điểm nghẽn và mức headroom.
- Bài diễn tập restore ghi lại nguồn backup, thời gian khôi phục thực tế, kiểm tra tính toàn vẹn và sai lệch so với RTO/RPO.
- Dashboard liên kết metric kỹ thuật với hành trình quan trọng, có owner và hướng dẫn xử lý khi ngưỡng bị vượt.

Không phải mọi bằng chứng đều cần là một bài kiểm thử mới. Có thể dùng telemetry production hiện có, kết quả kiểm thử trước đó, kiểm soát nền tảng hoặc hồ sơ vận hành nếu chúng vẫn phù hợp với phiên bản, phạm vi và rủi ro hiện tại. Điều cần chứng minh là kiểm soát đang có hiệu lực, không phải số lượng tài liệu được tạo.

## 7. Thiết kế thủ tục ngắn gọn nhưng vẫn giữ khả năng kiểm soát

Một quy trình ORR tốt giảm thời gian chờ, loại bỏ bước lặp lại và tự động thu thập bằng chứng có thể tái sử dụng. Việc tinh giản nên bắt đầu từ câu hỏi: bước nào đang tạo ra quyết định hoặc giảm rủi ro, bước nào chỉ lặp lại thông tin đã được kiểm soát ở nơi khác?

### Những cách tinh giản có cơ sở

**Dùng bằng chứng nền tảng dùng chung.** Nếu nền tảng đã chứng minh logging, identity, secrets, backup hoặc patching theo một chuẩn chung, dịch vụ có thể tham chiếu kết quả đó và chỉ xác nhận cấu hình/áp dụng của mình. Không yêu cầu mỗi nhóm tạo một bản báo cáo giống nhau.

**Tự động thu thập trạng thái.** Pipeline có thể đính kèm kết quả test, scan, policy check, cấu hình deployment và liên kết dashboard vào hồ sơ release. Tự động hóa giảm thao tác nhập liệu nhưng cần kiểm tra nguồn, thời điểm và phạm vi dữ liệu.

**Dùng đánh giá theo thay đổi.** Nếu một release chỉ cập nhật nội dung không ảnh hưởng hành vi, có thể dùng đánh giá thay đổi nhỏ theo chính sách. Nếu thay đổi schema, quyền truy cập, luồng dữ liệu hoặc phụ thuộc, phải đánh giá lại phần rủi ro bị tác động.

**Dùng reviewer theo phạm vi.** Mời chuyên gia bảo mật khi có thay đổi liên quan bảo mật, chuyên gia dữ liệu khi có thay đổi dữ liệu, SRE khi thay đổi độ tin cậy hoặc vận hành. Với rủi ro cao, vẫn cần kiểm tra chéo các phụ thuộc và tác động tổng thể.

**Thay cuộc họp bằng phê duyệt có lưu vết khi phù hợp.** ORR cho thay đổi rủi ro thấp có thể được duyệt bất đồng bộ nếu reviewer truy cập được bằng chứng, có thời hạn phản hồi và có cơ chế escalation khi không thống nhất. Rủi ro cao hoặc có phát hiện nghiêm trọng thường cần phiên thảo luận chính thức.

**Tái sử dụng hồ sơ còn hiệu lực.** Không yêu cầu nhóm điền lại thông tin owner, kiến trúc hoặc chính sách mỗi lần release nếu không thay đổi. Hãy kiểm tra ngày xác nhận và các thay đổi làm mất hiệu lực hồ sơ.

### Không được tinh giản bằng cách nào?

- Không bỏ người có thẩm quyền quyết định.
- Không bỏ owner vận hành hoặc tuyến nhận cảnh báo cho dịch vụ cần hỗ trợ.
- Không bỏ kiểm soát bắt buộc vì dịch vụ được xếp mức thấp.
- Không thay bằng chứng bằng tuyên bố “đã làm”.
- Không dùng kết quả của phiên bản hoặc môi trường khác khi khác biệt có thể làm thay đổi rủi ro.
- Không chấp nhận ngoại lệ không có owner, phạm vi, thời hạn và phê duyệt.
- Không gộp mọi tiêu chí vào một điểm số khiến blocker nghiêm trọng bị che khuất bởi nhiều tiêu chí đạt.

## 8. Quy trình đánh giá theo rủi ro qua từng bước

### Bước 1: Định nghĩa phạm vi dịch vụ và thay đổi

Người đề xuất ghi tên dịch vụ, phiên bản, môi trường, hành trình, consumer, loại dữ liệu, phụ thuộc và nội dung thay đổi. Cần chỉ ra điều gì đã khác so với lần đánh giá gần nhất. Nếu không xác định được phạm vi, chưa thể đánh giá đúng mức rủi ro.

### Bước 2: Thu thập thông tin và nhận diện rủi ro

Kết hợp hồ sơ dịch vụ, sơ đồ phụ thuộc, telemetry, lịch sử sự cố, kiểm thử và trao đổi với business owner cùng operations owner. Ghi rủi ro theo kịch bản cụ thể: điều kiện kích hoạt, chế độ lỗi, hậu quả, khả năng phát hiện và cách khôi phục.

### Bước 3: Phân tầng rủi ro

Áp dụng tiêu chí đã thống nhất. Ghi lý do chọn mức, yếu tố quyết định và những điều chưa biết. Nếu một tiêu chí bắt buộc đưa dịch vụ vào mức đánh giá cao hơn, áp dụng mức tối thiểu đó.

### Bước 4: Xác định kiểm soát và bằng chứng cần có

Với từng rủi ro, chọn biện pháp ngăn ngừa, phát hiện, giới hạn hoặc phục hồi. Xác định reviewer, tiêu chí đạt, nguồn bằng chứng và cách kiểm tra. Loại bỏ câu hỏi không liên quan nhưng giữ lại yêu cầu bắt buộc.

### Bước 5: Đánh giá và ghi phát hiện

Reviewer kiểm tra bằng chứng, ghi kết quả và phân loại khoảng trống. Khi bằng chứng chưa đủ, ghi “chưa xác minh” thay vì tự đánh dấu đạt. Người đề xuất chịu trách nhiệm bổ sung, còn reviewer xác nhận kết quả sau khắc phục.

### Bước 6: Quyết định và chấp nhận rủi ro

Decision maker xem xét blocker, rủi ro tồn dư và thẩm quyền chấp nhận. Kết luận GO, CONDITIONAL GO, NO-GO hoặc DEFERRED phải có lý do, owner, điều kiện, thời hạn và phạm vi hiệu lực.

### Bước 7: Theo dõi điều kiện và thay đổi bối cảnh

Trước go-live, kiểm tra điều kiện tiên quyết và xác nhận bàn giao. Sau triển khai, theo dõi guardrail và thời hạn ngoại lệ. Nếu tải, kiến trúc, dữ liệu, consumer hoặc mức ảnh hưởng thay đổi, đánh giá lại mức rủi ro và phần kiểm soát liên quan.

## 9. Quản lý ngoại lệ và rủi ro tồn dư

Không phải mọi khoảng trống đều có thể khắc phục trước cùng một thời điểm. Một số rủi ro có thể được chấp nhận có thời hạn nếu chính sách cho phép, tác động được giới hạn và có biện pháp giám sát. Ngoại lệ phải được quản lý như một quyết định có kiểm soát, không phải một ghi chú để quên.

Mỗi ngoại lệ cần có:

- Mô tả rủi ro và kịch bản gây tác động.
- Kiểm soát hoặc yêu cầu chưa đạt.
- Lý do chưa thể khắc phục ngay.
- Biện pháp bù đắp và cách kiểm tra hiệu lực.
- Người sở hữu rủi ro và cấp phê duyệt.
- Phạm vi dịch vụ, môi trường và release được áp dụng.
- Ngày hết hạn, điều kiện xem xét lại và kế hoạch khắc phục.
- Hành động khi biện pháp bù đắp thất bại hoặc điều kiện thay đổi.

Ví dụ, một dịch vụ mới có thể chưa có đủ dữ liệu để thiết lập SLO dài hạn. Tổ chức có thể cho phép giai đoạn quan sát giới hạn nếu đã có chỉ báo sức khỏe cơ bản, cảnh báo hành trình quan trọng, người trực, ngưỡng dừng và thời hạn hoàn tất đo lường. Đây không phải miễn trừ việc đo độ tin cậy; đó là một kế hoạch có giới hạn để thu thập dữ liệu trước khi chốt mục tiêu.

Không dùng ngoại lệ để vượt qua kiểm soát bắt buộc nếu chính sách không cho phép. Rủi ro có thể vượt thẩm quyền của service owner; khi đó cần chuyển đến risk owner hoặc cấp được ủy quyền. Nếu không có người chấp nhận hợp lệ, trạng thái quyết định phải phản ánh rằng rủi ro chưa được chấp nhận.

### Ví dụ bản ghi đánh giá rủi ro

~~~yaml
readiness_assessment:
  service: "Internal Reporting API"
  change: "Thêm trường lọc báo cáo"
  scope:
    environment: "production"
    critical_journeys:
      - "Nhân viên tra cứu báo cáo vận hành"
  risk:
    impact: "Trung bình; có thể làm chậm báo cáo nội bộ"
    likelihood: "Thấp đến trung bình theo dữ liệu hiện có"
    uncertainty: "Chưa có dữ liệu tải cho bộ lọc mới"
    dependencies:
      - "Reporting database"
  tier:
    value: "MEDIUM"
    rationale: "Phạm vi người dùng nội bộ, có truy vấn thay thế và không cập nhật dữ liệu gốc"
  controls:
    - objective: "Phát hiện truy vấn chậm"
      evidence: "Load test và dashboard query latency"
      owner: "Service team"
      reviewer: "Operations"
  decision:
    status: "CONDITIONAL_GO"
    conditions:
      - "Giới hạn thời gian truy vấn và kiểm tra cảnh báo trước rollout"
      - "Theo dõi latency trong 5 ngày làm việc"
    risk_owner: "Reporting service owner"
    expires: "Khi kết thúc giai đoạn theo dõi"
~~~

Đây là ví dụ minh họa, không phải thang điểm hay schema dùng chung. Giá trị rủi ro phải được tính theo tiêu chí của tổ chức và được người có thẩm quyền xác nhận. Một ghi chú YAML không tự tạo ra phê duyệt; cần lưu quyết định trong hệ thống quản lý có kiểm soát.

## 10. Ví dụ so sánh: cùng một thay đổi, hai mức độ rủi ro

Giả sử hai dịch vụ cùng bổ sung một endpoint đọc dữ liệu.

**Dịch vụ A: API tra cứu danh mục nội bộ.** Dịch vụ phục vụ một nhóm nhỏ, dữ liệu không nhạy cảm, không nằm trên hành trình giao dịch và có thể dùng bản xuất dữ liệu dự phòng trong thời gian ngắn. Thay đổi không cập nhật dữ liệu gốc. Đánh giá có thể tập trung vào kiểm thử chức năng, quyền truy cập, giới hạn truy vấn, dashboard lỗi/latency và owner hỗ trợ. Nếu chính sách cho phép, reviewer có thể xác nhận bất đồng bộ qua hồ sơ release.

**Dịch vụ B: API tra cứu số dư tài khoản.** Dịch vụ phục vụ nhiều kênh khách hàng, xử lý dữ liệu tài chính và là một phần của hành trình giao dịch. Sai dữ liệu hoặc truy cập trái phép có thể gây hậu quả nghiêm trọng. Cùng là endpoint đọc, nhưng cần đánh giá bảo mật và dữ liệu chuyên sâu, kiểm tra phân quyền, audit, tính nhất quán, tải, phụ thuộc, cảnh báo, quy trình ứng phó và khả năng rollback. Business owner và risk owner cần xác nhận các yêu cầu thuộc phạm vi của họ; decision maker phải có thẩm quyền phù hợp.

Khác biệt nằm ở hậu quả và bối cảnh, không nằm ở việc endpoint là GET hay POST. Nếu chỉ phân loại theo loại công nghệ, tổ chức có thể bỏ qua rủi ro lớn của một thao tác đọc dữ liệu nhạy cảm.

## 11. Phát hiện thủ tục không tạo giá trị và cải tiến quy trình

Thủ tục có thể đã trở thành hình thức khi nó lặp lại dữ liệu đã có, không dẫn đến kiểm tra, không thay đổi quyết định và không có owner sử dụng kết quả. Cần quan sát quy trình thực tế để biết bước nào gây chậm trễ mà không giảm rủi ro.

### Dấu hiệu cần xem lại

- Nhiều biểu mẫu hỏi cùng một thông tin nhưng không có nguồn dữ liệu chuẩn.
- Reviewer ký duyệt mà không truy cập bằng chứng hoặc không ghi phạm vi đã xem.
- Cuộc họp ORR lặp lại toàn bộ nội dung dù không có phát hiện hay thay đổi.
- Mọi dịch vụ đều phải có cùng số lượng reviewer bất kể tác động.
- Các tiêu chí “không áp dụng” được đánh dấu theo thói quen, không có lý do.
- Hành động được đóng khi ticket chuyển trạng thái, dù kiểm soát chưa được xác minh.
- Cảnh báo được tính là đã cấu hình dù chưa thử tuyến nhận và hành động.
- Quy trình đo thời gian hoàn thành biểu mẫu nhưng không theo dõi sự cố hoặc khoảng trống sau go-live.

### Cách cải tiến

1. **Xác định mục tiêu của từng bước.** Ghi rõ bước đó ngăn ngừa, phát hiện, giảm thiểu hay phục hồi rủi ro nào.
2. **Đo chi phí và kết quả.** Theo dõi thời gian chờ, số vòng trả lại, phát hiện quan trọng, sự cố sau release và hành động quá hạn.
3. **Loại bỏ trùng lặp có kiểm soát.** Chọn một nguồn dữ liệu chuẩn và tham chiếu thay vì sao chép cùng nội dung sang nhiều biểu mẫu.
4. **Tự động hóa việc có thể xác minh.** Thu thập trạng thái test, scan, deployment, dashboard và quyền truy cập từ nguồn tin cậy.
5. **Giữ đánh giá con người ở nơi cần phán đoán.** Tác động nghiệp vụ, chấp nhận rủi ro và đánh giá ngoại lệ cần người có trách nhiệm.
6. **Thử quy trình với các mức rủi ro khác nhau.** Kiểm tra xem dịch vụ nhỏ có bị thủ tục quá nặng và dịch vụ quan trọng có bị đánh giá quá nhẹ hay không.
7. **Rà soát định kỳ.** Cập nhật tiêu chí khi có sự cố, thay đổi kiến trúc, nghĩa vụ mới hoặc bằng chứng cho thấy cách phân tầng không còn phù hợp.

### Chỉ số đánh giá hiệu quả ORR

Không nên tối ưu quy trình chỉ theo tốc độ phê duyệt. Có thể theo dõi một nhóm chỉ số cân bằng:

| Nhóm chỉ số | Ví dụ | Cách diễn giải |
|---|---|---|
| Tốc độ | Thời gian từ khi nộp hồ sơ đến quyết định; thời gian chờ reviewer | Phát hiện nút thắt, nhưng không tự chứng minh chất lượng |
| Chất lượng bằng chứng | Tỷ lệ phát hiện do thiếu bằng chứng; tỷ lệ kiểm soát được kiểm thử thực tế | Cho biết hồ sơ có giúp xác minh kiểm soát hay không |
| Rủi ro sau phát hành | Sự cố liên quan khoảng trống ORR; rollback do điều kiện chưa được đánh giá | Cho thấy khả năng dự báo và kiểm soát rủi ro |
| Hành động | Tỷ lệ điều kiện quá hạn; thời gian đóng blocker | Cho thấy mức độ hoàn tất cam kết |
| Tính tương xứng | Phân bố thời gian đánh giá theo mức rủi ro; tỷ lệ đánh giá lại do phân tầng sai | Phát hiện thủ tục quá nặng hoặc quá nhẹ |
| Giá trị vận hành | Cảnh báo hữu ích, thời gian phát hiện, thời gian khôi phục, lỗi lặp lại | Cho biết kiểm soát ORR có cải thiện vận hành hay không |

Chỉ số cần được đọc cùng bối cảnh. Tỷ lệ sự cố thấp có thể do lưu lượng thấp hoặc chưa có dữ liệu đủ dài. Thời gian phê duyệt ngắn có thể là kết quả của tự động hóa tốt hoặc do reviewer bỏ qua kiểm tra. Không dùng một chỉ số đơn lẻ để đánh giá chất lượng ORR.

## 12. Khi nào phải đánh giá lại?

Mức rủi ro và bằng chứng không cố định mãi mãi. Một quyết định ORR áp dụng cho phạm vi và giả định đã ghi. Khi những điều kiện đó thay đổi, tổ chức cần xác định phần nào phải được đánh giá lại.

Các tín hiệu thường cần xem xét lại:

- Thay đổi hành trình nghiệp vụ, số lượng người dùng hoặc mức độ quan trọng.
- Thay đổi kiến trúc, vùng triển khai, cơ sở dữ liệu, broker hoặc nhà cung cấp.
- Thay đổi schema, luồng dữ liệu, quyền truy cập hoặc loại dữ liệu xử lý.
- Tăng tải vượt profile đã kiểm thử hoặc xuất hiện consumer mới.
- Sự cố nghiêm trọng, near miss hoặc phát hiện bảo mật mới.
- SLI/SLO suy giảm kéo dài hoặc error budget bị tiêu thụ nhanh.
- Owner, lịch trực, quy trình hỗ trợ hoặc nhà cung cấp thay đổi.
- Ngoại lệ hết hạn hoặc biện pháp bù đắp không còn hoạt động.

Không nhất thiết phải tổ chức lại toàn bộ ORR cho mọi thay đổi nhỏ. Hãy dùng phân tích tác động để xác định kiểm soát liên quan và độ sâu đánh giá lại. Tuy nhiên, nếu thay đổi làm mất giả định quan trọng hoặc làm tăng mức rủi ro, phải nâng mức đánh giá và xin quyết định mới theo thẩm quyền.

## 13. Checklist: đánh giá đủ sâu mà không tạo thủ tục thừa

Trước khi kết thúc ORR, người điều phối và decision maker có thể kiểm tra:

- Ranh giới dịch vụ, hành trình quan trọng, người dùng và phụ thuộc đã được xác định.
- Mức rủi ro có tiêu chí và lý do, bao gồm các yếu tố tác động nghiêm trọng và độ không chắc chắn.
- Kiểm soát bắt buộc được phân biệt với kiểm soát lựa chọn theo rủi ro và thực hành khuyến nghị.
- Mỗi kiểm soát được đánh giá gắn với một rủi ro hoặc yêu cầu cụ thể.
- Bằng chứng có thể truy cập, đúng phạm vi, đủ mới và có tiêu chí đạt.
- Reviewer được chọn theo chuyên môn và mức rủi ro; kết quả đánh giá có lưu vết.
- Những thủ tục lặp lại đã được thay bằng tham chiếu hoặc tự động hóa mà vẫn giữ được khả năng kiểm tra.
- Không có blocker bị che bởi điểm số tổng hợp hoặc các mục đã đạt.
- Ngoại lệ có risk owner, phê duyệt, phạm vi, thời hạn và biện pháp bù đắp.
- Người quyết định có đúng thẩm quyền; điều kiện và hành động sau triển khai có owner.
- Kế hoạch theo dõi và tiêu chí đánh giá lại khi bối cảnh thay đổi đã rõ.

Nếu một bước không tạo bằng chứng, không giảm rủi ro, không hỗ trợ quyết định và không đáp ứng nghĩa vụ bắt buộc, hãy xem xét loại bỏ hoặc thiết kế lại. Ngược lại, nếu một rủi ro có hậu quả lớn mà chưa có bằng chứng đủ sức thuyết phục, cần bổ sung đánh giá dù điều đó làm tăng thời gian chuẩn bị.

Một ORR hiệu quả không được đo bằng số trang biểu mẫu hay số chữ ký. Giá trị của nó nằm ở việc tổ chức hiểu rủi ro, có bằng chứng cho các kiểm soát quan trọng, giao đúng trách nhiệm và đưa ra quyết định có thể giải thích. Khi mức đánh giá tương xứng với rủi ro, nhóm có thể dành nhiều thời gian hơn cho việc bảo vệ hành trình quan trọng và ít thời gian hơn cho các thủ tục không tạo thêm hiểu biết hay khả năng kiểm soát.
