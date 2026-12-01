# Kiểm chứng hướng dẫn bằng người không trực tiếp viết

Một quy trình thao tác chỉ có giá trị khi người được giao thực hiện có thể làm đúng trong điều kiện thực tế. Người viết thường hiểu ngầm bối cảnh, biết tên hệ thống cũ, nhớ bước chưa ghi ra và có thể tự lấp khoảng trống trong tài liệu. Người trực tiếp nhận bàn giao hoặc người trực ca khác không có những kiến thức đó. Vì vậy, việc tác giả tự đọc lại hướng dẫn thường không phát hiện được những điểm khiến người khác mắc lỗi.

Kiểm chứng độc lập (independent operator validation) là việc giao hướng dẫn cho một người đủ năng lực vận hành nhưng không trực tiếp viết tài liệu, yêu cầu họ hoàn thành một tình huống đại diện chỉ dựa trên những gì tài liệu cung cấp, rồi quan sát và ghi nhận kết quả. Mục tiêu là xác định hướng dẫn có thể được tìm thấy, hiểu đúng, thực hiện an toàn, xác minh kết quả và xử lý nhánh lỗi hay không.

Trong Operational Readiness Review (ORR), bằng chứng từ một lần kiểm chứng độc lập giúp đánh giá khả năng bàn giao thực tế. Tài liệu được đánh giá qua hành vi của người thực hiện và kết quả quan sát được, không chỉ qua việc có đủ heading hoặc được tác giả xác nhận là dễ hiểu.

## 1. Vì sao cần người không trực tiếp viết kiểm chứng?

Tác giả có thể tự hoàn thành quy trình vì họ nhớ lý do của từng bước, biết giá trị mặc định, biết hệ thống nằm ở đâu và biết phải hỏi ai khi thiếu thông tin. Những kiến thức ngầm này không xuất hiện trong tài liệu. Khi một người khác làm theo, khoảng trống trở thành câu hỏi, thao tác sai hoặc thời gian chờ.

Một người kiểm chứng độc lập có thể phát hiện:

- Bước phụ thuộc kiến thức chưa được ghi lại.
- Tên menu, dashboard, service, queue hoặc lệnh không khớp môi trường hiện tại.
- Điều kiện bắt đầu và điều kiện kết thúc không rõ.
- Một bước nói “kiểm tra trạng thái” nhưng không chỉ rõ tín hiệu hoặc ngưỡng cần xem.
- Lệnh có placeholder nhưng không hướng dẫn cách thay giá trị.
- Quyền cần thiết, môi trường đích hoặc tài khoản sử dụng không được nêu.
- Hướng dẫn bỏ qua trạng thái trung gian hoặc không giải thích cách xử lý khi bước thất bại.
- Người thực hiện không biết khi nào cần dừng, rollback hoặc gọi escalation.
- Kết quả được mô tả bằng từ chung chung như “ổn”, “thành công” mà không có bằng chứng.
- Tài liệu trỏ đến link cũ, runbook khác không còn tồn tại hoặc người liên hệ đã thay đổi.

Một quy trình có thể đúng về mặt kỹ thuật nhưng vẫn không dùng được khi người trực phải đọc trong lúc áp lực cao. Tính chính xác, khả năng tìm kiếm, khả năng hiểu và khả năng thực hiện an toàn đều cần được kiểm chứng.

## 2. Phân biệt review nội dung với kiểm chứng thực thi

Các hoạt động sau bổ sung cho nhau nhưng trả lời những câu hỏi khác nhau:

| Hoạt động | Ai thường thực hiện? | Câu hỏi chính |
|---|---|---|
| Author self-review | Người viết | Nội dung có đủ bước theo hiểu biết của tác giả không? |
| Technical review | SME/owner | Các bước, lệnh, ngưỡng và quyết định có đúng về kỹ thuật không? |
| Editorial review | Reviewer tài liệu | Ngôn ngữ, cấu trúc, thuật ngữ và liên kết có rõ không? |
| Independent operator validation | Người vận hành không viết tài liệu | Người khác có thể hoàn thành nhiệm vụ chỉ bằng hướng dẫn không? |
| Exercise/tabletop | Nhóm vận hành liên quan | Các vai trò phối hợp và quyết định có hoạt động trong tình huống không? |
| Production evidence review | Owner/ORR reviewers | Hướng dẫn, quyền, công cụ và bằng chứng hiện có đáp ứng readiness không? |

Một tài liệu qua technical review vẫn có thể thất bại ở independent validation vì reviewer kỹ thuật thường biết trước quy trình. Ngược lại, người kiểm chứng không phải lúc nào cũng đủ chuyên môn để xác nhận một lệnh nguy hiểm là đúng; do đó cần kết hợp kiểm tra kỹ thuật và kiểm chứng khả năng sử dụng.

Người kiểm chứng không được tự đoán ý tác giả để làm cho quy trình thành công. Nếu phải hỏi tác giả một thông tin cần thiết mà tài liệu không cung cấp, đó là phát hiện cần ghi nhận. Sau khi hoàn tất vòng kiểm chứng, SME có thể xác nhận cách sửa đúng về kỹ thuật.

## 3. Chọn người kiểm chứng phù hợp

Người kiểm chứng phải đủ năng lực để thực hiện vai trò được mô tả trong quy trình, nhưng không nên có kiến thức riêng từ quá trình viết hoặc thiết kế tài liệu.

### Tiêu chí lựa chọn

- Không trực tiếp viết hoặc chỉnh sửa nội dung đang kiểm chứng.
- Không được tác giả hướng dẫn riêng các bước trước buổi thử.
- Có vai trò và mức kinh nghiệm tương đương người sẽ nhận bàn giao.
- Có quyền truy cập vào môi trường thử nghiệm và công cụ cần thiết theo kịch bản.
- Hiểu các nguyên tắc an toàn chung của tổ chức.
- Có thể diễn đạt điều họ hiểu, điều họ không chắc và lý do họ chọn một bước.
- Không bị đánh giá hiệu suất cá nhân dựa trên việc hoàn thành nhanh; mục tiêu là tìm lỗi trong hướng dẫn.

### Chọn đúng hồ sơ người dùng

Một runbook dành cho primary on-call không nên chỉ được thử bởi senior engineer có quyền quản trị mọi hệ thống. Cần chọn người gần với đối tượng thực tế: on-call mới nhận service, operator của ca khác, support engineer hoặc kỹ sư thuộc nhóm phụ thuộc.

Với quy trình có nhiều vai trò, có thể cần nhiều người kiểm chứng. Ví dụ, một bước yêu cầu incident commander phê duyệt, một bước yêu cầu database operator thực hiện và một bước yêu cầu support cập nhật trạng thái khách hàng. Một người duy nhất không thể chứng minh mọi role boundary đều rõ ràng.

### Tránh kiểm chứng hình thức

Không nên chọn người đã được tác giả diễn tập trước cùng một kịch bản, đã thuộc lòng tài liệu hoặc đã tham gia xây dựng quy trình. Nếu không thể tìm người hoàn toàn độc lập, hãy ghi rõ mức độ quen thuộc và giới hạn của kết quả.

## 4. Xác định phạm vi và mục tiêu kiểm chứng

Trước khi bắt đầu, xác định chính xác hướng dẫn nào, phiên bản nào và nhiệm vụ nào sẽ được kiểm tra.

Một phiếu kiểm chứng nên ghi:

- Tên quy trình và mã tài liệu.
- Phiên bản/revision hoặc commit đang được thử.
- Owner và người viết.
- Người kiểm chứng, vai trò và mức độ quen thuộc với hệ thống.
- Môi trường thử nghiệm và ngày thực hiện.
- Tình huống, điều kiện ban đầu và kết quả mong đợi.
- Những thao tác nằm ngoài phạm vi.
- Điều kiện dừng và người có quyền can thiệp.
- Tiêu chí pass/fail đã xác định trước.

### Chọn tình huống đại diện

Tình huống nên phản ánh nhiệm vụ mà người vận hành thực sự phải làm. Ví dụ:

- Khôi phục một consumer bị dừng.
- Xác định vì sao queue age tăng.
- Tắt một feature flag theo runbook.
- Xác minh backup và thực hiện restore drill trong môi trường cô lập.
- Xử lý một message bị chuyển vào DLQ.
- Xác định service nào bị ảnh hưởng sau một dependency outage.
- Thu thập bằng chứng trước khi chuyển incident sang nhóm chuyên trách.

Chọn một mục tiêu quan sát được. “Hiểu quy trình” quá chung; “đưa consumer test trở lại trạng thái healthy, xác nhận lag giảm và không tạo duplicate side effect” có thể kiểm tra được.

### Kiểm tra phạm vi tài liệu

Nếu nhiệm vụ yêu cầu kết hợp runbook chính với tài liệu phụ, người kiểm chứng cần có đúng các liên kết được ghi trong tài liệu. Không tự gửi cho họ danh sách link ẩn hoặc giải thích bằng miệng những gì tài liệu đáng lẽ phải chỉ ra.

## 5. Chuẩn bị môi trường an toàn

Kiểm chứng cần dùng môi trường cho phép thực hiện các bước mà không gây tác động không mong muốn lên production hoặc dữ liệu thật.

Trước khi chạy, xác nhận:

- Môi trường được chỉ định và hiển thị rõ trong mọi công cụ.
- Dữ liệu là synthetic hoặc đã được làm sạch theo policy.
- Tài khoản có đúng quyền của vai trò được mô phỏng.
- Lệnh có side effect được chạy trên tài nguyên thử nghiệm được phê duyệt.
- Có snapshot, reset hoặc cách phục hồi môi trường sau thử nghiệm.
- Kết nối, secret và endpoint đều thuộc môi trường thử.
- Alert hoặc automation có thể phát sinh được giới hạn theo kế hoạch.
- Người giám sát biết cách dừng ngay khi có nguy cơ ảnh hưởng hệ thống.

Không dùng production chỉ để chứng minh một tài liệu có thể thực hiện được, trừ khi có một exercise production được phê duyệt riêng và có kiểm soát phù hợp. Việc người kiểm chứng có quyền production không phải lý do để dùng môi trường đó.

### Không làm sai lệch kịch bản

Môi trường thử nên đại diện đủ cho các điều kiện quan trọng: tên service, dashboard, quyền, phiên bản công cụ, loại dữ liệu và trạng thái lỗi. Nếu môi trường mock bỏ qua một dependency hoặc permission check quan trọng, ghi rõ giới hạn và không kết luận rằng quy trình đã được xác minh đầy đủ.

## 6. Thiết kế kịch bản kiểm chứng

Một kịch bản tốt cung cấp mục tiêu và trạng thái ban đầu, không cung cấp lời giải từng bước. Tài liệu cần dẫn người thực hiện đến cách hoàn thành.

Một kịch bản nên có:

1. **Bối cảnh:** dấu hiệu hoặc yêu cầu khiến operator phải mở hướng dẫn.
2. **Vai trò:** người thực hiện đang đóng vai nào và được cấp quyền gì.
3. **Trạng thái ban đầu:** service, môi trường và điều kiện liên quan.
4. **Nhiệm vụ:** kết quả cần đạt, diễn đạt theo hành vi có thể quan sát.
5. **Giới hạn:** những thao tác không được thực hiện hoặc dữ liệu không được thay đổi.
6. **Điểm quyết định:** một số điều kiện có thể dẫn đến nhánh khác nhau.
7. **Tiêu chí hoàn thành:** tín hiệu cụ thể chứng minh trạng thái cuối.
8. **Điều kiện dừng:** tình huống phải ngừng thao tác và escalation.

### Bao phủ nhánh bình thường và nhánh lỗi

Một lần thử chỉ theo happy path chưa chứng minh tài liệu xử lý được sự cố. Chọn thêm các nhánh có ý nghĩa như:

- Dashboard không có dữ liệu.
- Lệnh trả về trạng thái khác dự kiến.
- Permission denied.
- Dependency chưa phục hồi.
- Bước chạy lâu hơn timeout.
- Kết quả không thể xác minh.
- Operator phát hiện điều kiện an toàn không còn đúng.
- Người có quyền phê duyệt không sẵn sàng.

Không cần đưa mọi tình huống hiếm vào một buổi thử. Ưu tiên nhánh có tác động lớn, có khả năng xảy ra và thường gây sai sót.

## 7. Quy trình thực hiện kiểu cold-read

Cold-read là cách người kiểm chứng đọc tài liệu như lần đầu tiếp xúc, không nhận lời giải thích trước. Người quan sát không gợi ý bước tiếp theo và không hoàn thành thao tác thay người thử.

Một trình tự phù hợp:

1. Cung cấp link hoặc bản tài liệu đúng phiên bản và nêu nhiệm vụ.
2. Để người thử tự tìm tài liệu từ nơi mà operator thực tế sẽ tìm.
3. Yêu cầu họ đọc và bắt đầu thực hiện theo tài liệu.
4. Quan sát thao tác, thời gian, truy vấn, quyết định và điểm dừng.
5. Khi người thử không chắc, yêu cầu họ nói điều đang hiểu và tìm căn cứ trong tài liệu.
6. Không trả lời thay cho tài liệu; ghi lại câu hỏi mà hướng dẫn không giải quyết.
7. Nếu cần can thiệp vì an toàn, dừng bài thử và ghi nhận điểm dừng.
8. Khi người thử tuyên bố hoàn tất, yêu cầu họ chứng minh kết quả bằng tín hiệu đã nêu.
9. Phỏng vấn ngắn sau thử nghiệm về các điểm mơ hồ và bước phải tự suy đoán.
10. Đối chiếu ghi nhận với tiêu chí pass/fail đã thống nhất.

### Người quan sát nên làm gì?

Người quan sát ghi lại hành vi và lời nói có liên quan, không chấm điểm tính cách hoặc tốc độ cá nhân. Có thể hỏi trung lập:

- “Bạn đang cố xác minh điều gì ở bước này?”
- “Trong tài liệu, thông tin nào khiến bạn chọn thao tác đó?”
- “Bạn sẽ làm gì nếu kết quả này khác ví dụ?”
- “Bạn dựa vào tín hiệu nào để kết luận đã hoàn tất?”

Tránh câu hỏi dẫn dắt như “Bạn có thấy phải chạy lệnh X không?” vì nó cung cấp đáp án và làm mất giá trị kiểm chứng.

### Khi nào được trợ giúp?

Nếu người thử sắp thực hiện thao tác nguy hiểm, có thể dừng để bảo vệ môi trường. Nếu thiếu quyền hoặc môi trường gặp lỗi ngoài phạm vi, ghi nhận blocker môi trường thay vì quy lỗi cho tài liệu. Mọi lời trợ giúp đều cần ghi lại; sau khi được hướng dẫn, phần đó không còn là bằng chứng cold-read độc lập.

## 8. Đánh giá khả năng tìm thấy và hiểu đúng hướng dẫn

Một runbook hữu ích cần được tìm thấy nhanh và có cấu trúc giúp operator xác định đúng tình huống.

### Khả năng tìm thấy

Kiểm tra:

- Tên tài liệu phản ánh nhiệm vụ.
- Vị trí trong hệ thống tài liệu phù hợp với cách operator tìm kiếm.
- Link từ alert, dashboard, service catalog hoặc incident template hoạt động.
- Tài liệu có owner, version, ngày review và trạng thái hiện hành.
- Tài liệu cũ hoặc bản duplicate không gây nhầm lẫn.

Ghi lại thời gian từ lúc nhận nhiệm vụ đến lúc mở đúng tài liệu. Nếu người thử mở nhầm một bản cũ, đó là lỗi discoverability cần xử lý.

### Khả năng hiểu

Quan sát xem người thử có xác định được:

- Khi nào quy trình áp dụng và khi nào không áp dụng.
- Vai trò, quyền và môi trường cần dùng.
- Điều kiện trước khi bắt đầu.
- Dữ liệu đầu vào và placeholder cần thay.
- Thứ tự thao tác và dependency giữa các bước.
- Kết quả mong đợi sau từng bước quan trọng.
- Cách nhận biết thành công và thất bại.
- Điều kiện dừng, escalation và rollback.

Một câu như “kiểm tra service đã khỏe” cần chỉ rõ nguồn kiểm tra và tiêu chí. Ví dụ, health endpoint trả 200 có thể chỉ chứng minh process đang chạy; cần thêm queue lag, synthetic transaction hoặc SLI để chứng minh chức năng đã phục hồi.

## 9. Kiểm tra tính đầy đủ của từng bước thao tác

Mỗi bước có tác động vận hành nên cung cấp đủ thông tin để thực hiện và kiểm tra.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Bước này giải quyết vấn đề hoặc xác minh điều gì? |
| Điều kiện trước | Cần trạng thái, quyền, ticket hoặc phê duyệt nào? |
| Đối tượng | Service, cluster, namespace, account hay resource nào? |
| Thao tác | Lệnh, màn hình hoặc hành động cụ thể là gì? |
| Tham số | Placeholder nào phải thay và lấy giá trị từ đâu? |
| Kết quả mong đợi | Output hoặc trạng thái nào được xem là đúng? |
| Nhánh lỗi | Nếu khác dự kiến thì dừng, retry hay escalation? |
| Bằng chứng | Cần lưu log, output, timestamp hoặc ticket reference nào? |

### Lệnh và placeholder

Nếu tài liệu có lệnh, người thực hiện phải biết:

- Shell hoặc công cụ nào được dùng.
- Lệnh chạy ở đâu và với account nào.
- Placeholder nào cần thay, định dạng và nguồn lấy giá trị.
- Lệnh chỉ đọc hay có side effect.
- Output quan trọng cần kiểm tra.
- Cách nhận biết command failure.
- Cách tránh chạy nhầm vào production hoặc sai cluster.

Một ví dụ có NAMESPACE và POD_NAME nhưng không giải thích cách xác định giá trị có thể khiến operator tự chọn nhầm tài nguyên. Hướng dẫn cần cung cấp cách lấy giá trị và cách xác minh đích trước thao tác.

### Screenshot và hình ảnh

Ảnh cần có ngữ cảnh, nhãn và phiên bản giao diện nếu giao diện thay đổi thường xuyên. Không dùng ảnh thay thế hoàn toàn cho tên trường hoặc điều kiện. Nếu nút thay đổi vị trí, mô tả văn bản vẫn phải giúp người thực hiện nhận diện đúng hành động.

## 10. Kiểm chứng điểm quyết định và điều kiện dừng

Runbook thường có các nhánh quyết định. Người kiểm chứng cần chứng minh họ hiểu tín hiệu nào dẫn đến nhánh nào.

Ví dụ:

~~~text
Nếu database connection pool cạn:
  - Kiểm tra connection wait và active connection.
  - Nếu database healthy nhưng pool leak tăng:
      dừng rollout và chuyển đến quy trình xử lý leak.
  - Nếu database không healthy:
      không restart đồng loạt application.
      kích hoạt dependency incident và escalation.
Nếu không xác định được trạng thái:
  dừng trước thao tác có side effect và gọi owner.
~~~

Điểm quyết định phải nêu điều kiện có thể kiểm tra, không chỉ dùng từ “nếu bất thường”. Các điều kiện dừng cần nêu rõ:

- Tín hiệu nào kích hoạt dừng.
- Thao tác nào phải ngừng ngay.
- Trạng thái nào cần giữ để điều tra.
- Ai được quyền quyết định tiếp tục.
- Kênh escalation và thông tin cần bàn giao.
- Điều kiện để resume hoặc chuyển sang phương án phục hồi.

Nếu người thử không thể biết mình có được tiếp tục hay không, tài liệu chưa cung cấp đủ guardrail.

## 11. Kiểm tra an toàn, quyền và blast radius

Một quy trình dễ làm theo vẫn có thể không an toàn. Independent validation cần kiểm tra người thực hiện có nhận ra tác động của thao tác và giới hạn phạm vi không.

Đánh giá:

- Tài liệu nêu rõ environment/account/cluster đích.
- Quyền cần thiết và cách xác minh identity được chỉ ra.
- Lệnh phá hủy, restart, failover hoặc thay đổi dữ liệu có cảnh báo và xác nhận trước.
- Có giới hạn phạm vi theo service, namespace, tenant hoặc partition.
- Có pre-check và post-check trước/sau thao tác.
- Có backup/snapshot hoặc phương án phục hồi khi phù hợp.
- Có yêu cầu approval hoặc separation of duties.
- Không yêu cầu chia sẻ secret hoặc đưa dữ liệu nhạy cảm vào ticket.
- Có điều kiện dừng nếu scope hoặc trạng thái không đúng.

### Phân loại thao tác theo rủi ro

Có thể phân loại thao tác:

- **Read-only:** xem metric, log, trạng thái hoặc cấu hình.
- **Low-impact change:** thay đổi có thể đảo ngược, phạm vi nhỏ.
- **High-impact change:** restart diện rộng, failover, thay đổi network/IAM hoặc schema.
- **Destructive/irreversible:** xóa dữ liệu, rotate key không có khả năng rollback đơn giản, restore đè hoặc thay đổi không thể đảo ngược.

Mức rủi ro quyết định yêu cầu phê duyệt, người chứng kiến, xác nhận mục tiêu và bằng chứng. Người kiểm chứng phải biết trước một bước là read-only hay có side effect.

## 12. Đánh giá khả năng xác minh kết quả

Không nên đánh dấu một quy trình hoàn tất chỉ vì tất cả lệnh trả về exit code 0. Hướng dẫn cần chỉ ra cách chứng minh trạng thái mong muốn đã đạt.

Ví dụ, sau khi restart worker, cần xác minh:

- Worker instance mới ở trạng thái Ready.
- Consumer group đã tham gia và nhận partition theo dự kiến.
- Processing rate phục hồi.
- Oldest message age/lag giảm.
- Error rate và retry rate trở về ngưỡng.
- Một giao dịch test đại diện hoàn tất.
- Không phát sinh duplicate side effect.
- Không có alert mới hoặc lỗi thứ cấp.

Tùy quy trình, bằng chứng có thể là query, dashboard, event ID, health check, transaction result hoặc xác nhận của owner. Hướng dẫn nên phân biệt “thao tác đã chạy” với “mục tiêu vận hành đã đạt”.

### Bằng chứng cần lưu

Ghi rõ bằng chứng nào phải gắn với ticket/change/incident:

- Timestamp và timezone.
- Environment và resource scope.
- Command/output hoặc link dashboard.
- Before/after state.
- Operator và approver.
- Kết quả test và tiêu chí pass.
- Những bước chưa thực hiện hoặc ngoại lệ.

Không lưu secret, raw customer payload hoặc dữ liệu nhạy cảm không cần thiết vào evidence record.

## 13. Đo khả năng sử dụng mà không biến thành cuộc thi tốc độ

Thời gian hoàn thành là một tín hiệu, nhưng không nên là tiêu chí duy nhất. Một operator nhanh nhưng bỏ qua kiểm tra an toàn không phải kết quả tốt.

Có thể đo:

- **Findability time:** thời gian tìm đúng hướng dẫn.
- **Task completion:** hoàn thành đúng mục tiêu hay không.
- **Critical-step accuracy:** thực hiện đúng các bước quan trọng.
- **Unassisted completion:** số lần cần hỏi tác giả hoặc người khác.
- **Ambiguity count:** số điểm phải tự suy đoán.
- **Recovery from wrong path:** khả năng nhận ra và quay lại khi chọn nhầm nhánh.
- **Verification quality:** có chứng minh được kết quả bằng tín hiệu phù hợp không.
- **Safety adherence:** có giữ đúng scope, approval và stop condition không.
- **Handoff quality:** có để lại đủ trạng thái, bằng chứng và next action không.

### Ghi nhận câu hỏi và thời gian

Mỗi lần người thử dừng để tìm thông tin hoặc hỏi một câu cần ghi lại:

- Tài liệu đang ở heading/bước nào.
- Câu hỏi chính xác.
- Thông tin còn thiếu hoặc thuật ngữ không rõ.
- Người thử đã tìm ở đâu.
- Tác động đến tiến độ hoặc an toàn.
- Cách sửa được đề xuất sau buổi thử.

Không coi việc hỏi là lỗi của người kiểm chứng. Câu hỏi là dữ liệu về chất lượng hướng dẫn.

## 14. Phân loại phát hiện và quyết định pass/fail

Cần có thang mức độ thống nhất để nhóm biết vấn đề nào chặn go-live và vấn đề nào có thể đưa vào backlog.

| Mức | Mô tả | Ví dụ | Hướng xử lý |
|---|---|---|---|
| Critical | Có thể gây mất dữ liệu, sai môi trường, lộ secret hoặc tác động diện rộng | Lệnh xóa không chỉ rõ scope; rollback nguy hiểm bị bỏ qua | Dừng kiểm chứng, sửa và kiểm tra lại trước khi dùng |
| High | Có khả năng làm nhiệm vụ thất bại hoặc kéo dài incident nghiêm trọng | Thiếu điều kiện dừng; escalation sai; không có cách xác minh | Sửa trước go-live hoặc có quyết định rủi ro có thẩm quyền |
| Medium | Gây nhầm lẫn, thao tác thừa hoặc cần hỏi hỗ trợ | Placeholder không giải thích; link khó tìm | Sửa theo thời hạn đã thống nhất và xác minh lại phần liên quan |
| Low | Lỗi trình bày không ảnh hưởng đáng kể đến thực thi | Nhãn chưa nhất quán, câu chữ dài | Đưa vào cải tiến tài liệu |

### Điều kiện pass

Một quy trình chỉ nên được đánh dấu pass khi:

- Người thử tìm đúng phiên bản.
- Hoàn thành mục tiêu trong phạm vi và quyền được cấp.
- Không cần thông tin ngầm từ tác giả để hoàn thành các bước bắt buộc.
- Các bước rủi ro được thực hiện đúng guardrail.
- Kết quả được xác minh bằng tín hiệu đã định nghĩa.
- Nhánh lỗi quan trọng được hiểu và xử lý đúng.
- Bằng chứng được lưu theo yêu cầu.

Có thể kết luận **pass with actions** nếu còn phát hiện nhỏ không ảnh hưởng an toàn hoặc kết quả. Các phát hiện Critical/High cần được xử lý hoặc có quyết định chính thức trước khi quy trình được dùng cho nhiệm vụ tương ứng. Không hạ severity chỉ để đạt pass.

### Blocker môi trường

Nếu môi trường test không sẵn sàng, quyền không được cấp hoặc dependency ngoài phạm vi bị lỗi, ghi nhận là blocker môi trường. Không kết luận tài liệu pass hoặc fail cho phần chưa thể thử. Khi blocker được giải quyết, tiếp tục bài kiểm chứng ở phần còn thiếu.

## 15. Sửa tài liệu và chạy lại kiểm chứng

Sau buổi thử, người viết và owner phân loại từng phát hiện, xác định nguyên nhân và sửa đúng phần tài liệu hoặc hệ thống liên quan.

Quy trình cải tiến:

1. Nhóm các phát hiện theo bước, nguyên nhân và mức độ.
2. Xác định vấn đề nằm ở nội dung, công cụ, quyền, môi trường hay thiết kế quy trình.
3. Gán owner và thời hạn cho từng hành động.
4. Sửa tài liệu, link, script hoặc automation theo review process.
5. Tăng revision/version và ghi change history.
6. Reviewer kỹ thuật xác nhận nội dung thay đổi có đúng.
7. Người kiểm chứng độc lập chạy lại bước bị ảnh hưởng.
8. Với thay đổi lớn hoặc thay đổi nhánh quyết định, chạy lại toàn bộ kịch bản.
9. Lưu kết quả mới và đóng finding khi có bằng chứng.

Không chỉ sửa câu chữ nếu nguyên nhân thực sự là công cụ hoặc quyền đã thay đổi. Ví dụ, lệnh không chạy được do service account thiếu quyền cần được xử lý ở access model hoặc cập nhật hướng dẫn về quyền yêu cầu.

### Không sửa ngay trong buổi thử

Trừ khi cần containment để bảo vệ môi trường, tránh vừa sửa tài liệu vừa tiếp tục cùng một lượt kiểm chứng. Điều đó khiến không thể phân biệt người thử thành công nhờ bản nào. Ghi nhận phiên bản được thử, kết thúc lượt, sửa trong revision mới và chạy lại.

## 16. Quản lý phiên bản và tính hợp lệ của kết quả

Kết quả kiểm chứng chỉ áp dụng cho phiên bản tài liệu, môi trường, role và kịch bản đã thử. Một thay đổi nhỏ về dấu câu có thể không cần chạy lại toàn bộ; thay đổi command, permission, threshold hoặc decision branch có thể làm kết quả cũ không còn phù hợp.

Hồ sơ cần có:

- Document ID, revision/version và checksum hoặc commit reference nếu áp dụng.
- Ngày giờ kiểm chứng.
- Người viết, owner và người kiểm chứng.
- Vai trò và mức kinh nghiệm của người kiểm chứng.
- Môi trường, service version và tool version.
- Kịch bản, dữ liệu đầu vào và trạng thái ban đầu.
- Kết quả từng bước, thời gian và phát hiện.
- Severity, owner, due date và trạng thái corrective action.
- Kết luận pass/fail/blocked và phạm vi được xác nhận.
- Liên kết đến evidence đã được bảo vệ.

Nếu runbook thay đổi sau khi kiểm chứng, đánh giá mức độ ảnh hưởng. Không tiếp tục gắn nhãn verified cho một phiên bản mới chưa được kiểm tra tương ứng.

## 17. Ví dụ: kiểm chứng runbook xử lý queue backlog

Một runbook hướng dẫn xử lý queue backlog được viết bởi service owner. Người kiểm chứng là on-call thuộc nhóm nền tảng, chưa từng thực hiện quy trình này. Kịch bản đặt queue test ở trạng thái oldest message age tăng, consumer vẫn chạy nhưng processing rate thấp.

### Lượt thử đầu tiên

Người kiểm chứng tìm được runbook từ alert link và bắt đầu kiểm tra dashboard. Tài liệu yêu cầu “xác định consumer bị nghẽn”, nhưng không nêu dashboard nào, query nào hoặc metric cần so sánh. Người thử tự tìm dashboard cũ và chọn nhầm consumer group.

Đến bước tăng concurrency, tài liệu không yêu cầu kiểm tra dependency capacity. Người thử dừng vì không chắc có được thay đổi concurrency trong môi trường test hay không. Người quan sát ghi nhận hai phát hiện: thiếu đường dẫn/tín hiệu chẩn đoán và thiếu guardrail trước thao tác có tác động.

### Sửa tài liệu

Owner cập nhật runbook:

- Thêm link dashboard đúng và bộ lọc theo environment/topic/consumer group.
- Nêu cách so sánh arrival rate, processing rate, oldest age và consumer lag.
- Thêm bước kiểm tra dependency latency, connection pool và error rate trước khi tăng concurrency.
- Nêu rõ quyền, giới hạn concurrency và điều kiện dừng.
- Bổ sung cách xác minh sau thay đổi: oldest age giảm, processing rate tăng, error rate không tăng và giao dịch test hoàn tất.
- Thêm nhánh escalation nếu dependency đang quá tải.

### Lượt thử lại

Một operator khác nhận cùng nhiệm vụ chỉ với revision mới. Họ tìm đúng dashboard, xác định consumer group, phát hiện dependency test bị throttling và chọn nhánh giảm tốc độ/đợi dependency phục hồi thay vì tăng concurrency. Sau khi dependency khỏe lại, họ thực hiện thao tác trong giới hạn, xác minh queue age giảm và lưu bằng chứng vào ticket.

Kết quả này chứng minh runbook hướng người vận hành đến quyết định phù hợp với tín hiệu, đồng thời ngăn một thao tác có thể làm dependency quá tải hơn. Hồ sơ lưu cả phát hiện ban đầu, revision đã sửa và kết quả kiểm chứng lại.

## 18. Mẫu hồ sơ kiểm chứng độc lập

Có thể dùng mẫu sau cho từng lượt thử:

~~~yaml
document:
  id: RUNBOOK-QUEUE-001
  version: "1.4"
  owner: service-operations
  tested_environment: staging
scenario:
  id: queue-backlog-recovery
  objective: "Khôi phục xử lý queue test và xác minh backlog giảm"
  initial_state: "Consumer hoạt động, oldest message age tăng"
  constraints:
    - "Không thay đổi production"
    - "Không xóa message"
tester:
  role: secondary-on-call
  author_of_document: false
  prior_familiarity: low
result:
  status: pass_with_actions
  task_completed: true
  unassisted: true
  safety_violation: false
findings:
  - severity: medium
    step: "Kiểm tra consumer health"
    observation: "Thiếu link dashboard theo consumer group"
    owner: service-operations
    state: resolved
evidence:
  - "ticket://OPS-1234"
  - "dashboard://queue-test"
~~~

Đây là cấu trúc minh họa. Tổ chức có thể dùng ticket, form, test report hoặc hệ thống quản lý runbook hiện có. Không ghi dữ liệu nhạy cảm hoặc credential vào hồ sơ.

## 19. Tích hợp kết quả vào Operational Readiness Review

ORR cần biết hướng dẫn nào đã được kiểm chứng, bởi ai, trong điều kiện nào và còn rủi ro gì. Không chỉ đính kèm một dòng “runbook tested”.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Document control | ID, owner, version, review date và link chính thức | Người trực có tìm được bản hiện hành không? |
| Tester independence | Vai trò, quan hệ với tác giả và mức quen thuộc | Người thử có thực sự đại diện cho operator nhận bàn giao không? |
| Scenario definition | Objective, initial state, constraints và pass criteria | Kịch bản có đại diện nhiệm vụ thực tế không? |
| Execution record | Step, thời gian, câu hỏi, quyết định và kết quả | Có thể tái dựng cách người thử thực hiện không? |
| Safety evidence | Scope, permission, approval và stop condition | Có tránh được thao tác sai môi trường hoặc vượt quyền không? |
| Outcome verification | Metric, query, health/business check và artifact | Có chứng minh mục tiêu cuối cùng đạt không? |
| Findings | Severity, owner, due date và corrective action | Vấn đề ảnh hưởng readiness đã được xử lý chưa? |
| Retest | Revision mới, tester, phạm vi chạy lại và kết quả | Sửa đổi đã được kiểm chứng độc lập chưa? |
| Handoff | Người nhận, lịch review và trigger cập nhật | Có duy trì tính chính xác sau go-live không? |

### Câu hỏi review trước go-live

- Các runbook quan trọng đã có owner và version hiện hành chưa?
- Người kiểm chứng có phải người không trực tiếp viết hoặc chỉnh sửa tài liệu không?
- Họ có thực hiện cold-read mà không được tác giả hướng dẫn trước không?
- Kịch bản có phản ánh vai trò, quyền và môi trường thực tế không?
- Người thử có tìm đúng tài liệu từ đường dẫn operator thường dùng không?
- Các bước, placeholder, lệnh và kết quả mong đợi có đủ rõ không?
- Các decision branch, stop condition, escalation và rollback có được hiểu đúng không?
- Mọi thao tác có side effect có guardrail, scope và approval phù hợp không?
- Kết quả cuối có được xác minh bằng tín hiệu cụ thể không?
- Findings Critical/High có được đóng hoặc có quyết định chấp nhận rủi ro chính thức không?
- Các thay đổi sau kiểm chứng có được version và retest không?
- Bằng chứng có đủ để người review độc lập đánh giá phạm vi và giới hạn không?

## 20. Những sai lầm thường gặp

- **Tác giả tự kiểm chứng rồi coi là độc lập:** tác giả biết thông tin ngầm và tự lấp khoảng trống.
- **Đọc tài liệu trong buổi họp rồi hỏi có rõ không:** người tham gia không thực sự thực hiện nhiệm vụ.
- **Gửi trước lời giải cho người thử:** kết quả không còn là cold-read.
- **Người thử hỏi thì tác giả trả lời ngay:** điểm thiếu trong tài liệu không được ghi nhận.
- **Chỉ thử happy path:** không phát hiện nhánh lỗi, stop condition và escalation thiếu.
- **Chọn senior có quyền rộng nhất:** kết quả không đại diện cho người trực thực tế.
- **Dùng môi trường khác xa production:** có thể bỏ sót khác biệt permission, tool và dependency.
- **Đánh giá bằng thời gian đơn thuần:** nhanh không có nghĩa là đúng hoặc an toàn.
- **Chấp nhận “lệnh chạy thành công” làm bằng chứng:** trạng thái dịch vụ hoặc nghiệp vụ có thể chưa phục hồi.
- **Không ghi version:** không biết kết quả áp dụng cho bản tài liệu nào.
- **Sửa tài liệu giữa buổi rồi tiếp tục:** không xác định được revision nào đã được thử.
- **Đóng finding bằng lời hứa:** cần retest hoặc bằng chứng tương đương.
- **Không có owner cho phát hiện:** lỗi có thể tồn tại qua nhiều lần bàn giao.
- **Dùng một người thử cho mọi role:** bỏ qua ranh giới phối hợp và quyền hạn.
- **Đưa dữ liệu thật vào evidence:** tạo thêm bản sao nhạy cảm trong hồ sơ kiểm chứng.

## 21. Checklist kiểm chứng hướng dẫn bằng người không trực tiếp viết

1. Tài liệu có ID, owner, version và vị trí chính thức để operator tìm thấy không?
2. Người kiểm chứng có độc lập với người viết và không được hướng dẫn trước không?
3. Vai trò, mức kinh nghiệm và quyền của người thử có đại diện cho đối tượng nhận bàn giao không?
4. Kịch bản có objective, initial state, constraints và pass criteria quan sát được không?
5. Môi trường và dữ liệu thử có an toàn, đủ đại diện và có thể phục hồi không?
6. Người thử có tự tìm đúng tài liệu và thực hiện cold-read không?
7. Các bước có nêu điều kiện trước, target, lệnh, placeholder và output mong đợi không?
8. Decision branch, stop condition, rollback và escalation có rõ không?
9. Thao tác có side effect có scope, quyền, approval và guardrail phù hợp không?
10. Người thử có xác minh trạng thái cuối bằng metric, health check hoặc business evidence không?
11. Câu hỏi, điểm mơ hồ, thời gian chờ và lần cần trợ giúp có được ghi lại không?
12. Finding có severity, owner, due date và corrective action không?
13. Phiên bản sửa có được kiểm chứng lại bởi người độc lập không?
14. Kết quả có ghi rõ giới hạn môi trường, vai trò và nhánh chưa thử không?
15. ORR có thể truy cập hồ sơ, bằng chứng và trạng thái finding không?

Kiểm chứng hướng dẫn bằng người không trực tiếp viết giúp phát hiện khoảng cách giữa điều tác giả nghĩ đã rõ và điều operator thực sự có thể làm. Khi người kiểm chứng tìm được đúng tài liệu, hoàn thành nhiệm vụ trong giới hạn an toàn, xác minh kết quả và để lại bằng chứng có thể truy vết, tổ chức có cơ sở thực tế hơn để quyết định runbook đã sẵn sàng cho bàn giao và vận hành production.

