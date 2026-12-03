# Risk acceptance criteria

## Tiêu chí chấp nhận rủi ro trong quản trị an toàn thông tin

**Risk acceptance criteria (tiêu chí chấp nhận rủi ro)** là tập hợp điều kiện, ngưỡng và nguyên tắc mà tổ chức sử dụng để xác định khi nào một rủi ro còn lại có thể được giữ lại bằng một quyết định có hiểu biết và đúng thẩm quyền. Tiêu chí giúp người đánh giá và người phê duyệt hiểu mức rủi ro nào có thể chấp nhận, trường hợp nào cần xử lý thêm, trường hợp nào phải chuyển cấp và trường hợp nào không được chấp nhận do nghĩa vụ bắt buộc.

Trong module SECURITY_GOVERNANCE_RISK, tiêu chí chấp nhận rủi ro kết nối khẩu vị rủi ro, kết quả đánh giá, phương án xử lý và trách nhiệm của người ra quyết định. Tổ chức cần thiết lập tiêu chí trước khi đánh giá hoặc áp dụng chúng nhất quán trong quy trình. Nếu không có tiêu chí rõ ràng, hai nhóm có thể đưa ra quyết định trái ngược cho những rủi ro tương tự; một ngoại lệ có thể kéo dài mà không có người chịu trách nhiệm; hoặc một rủi ro vượt giới hạn có thể được ghi nhận đơn giản là “đã chấp nhận”.

Tiêu chí chấp nhận không tự phê duyệt rủi ro. Chúng hỗ trợ quyết định bằng cách chỉ ra điều kiện cần đáp ứng; quyết định cuối cùng vẫn thuộc người hoặc cấp có thẩm quyền. Một rủi ro có thể nằm trong ngưỡng định lượng nhưng vẫn không được chấp nhận nếu vi phạm nghĩa vụ pháp lý, hợp đồng, chính sách bắt buộc hoặc điều kiện an toàn không thể miễn trừ.

## 1. Risk acceptance là gì?

Risk acceptance (chấp nhận rủi ro) là quyết định giữ lại rủi ro sau khi đã xem xét thông tin liên quan và các lựa chọn xử lý. Trong thuật ngữ quản trị rủi ro, hành động này thường gắn với lựa chọn retain the risk: tổ chức tiếp tục hoạt động và giữ phần rủi ro còn lại trong phạm vi được phép.

Chấp nhận rủi ro không có nghĩa là rủi ro bằng không, không cần kiểm soát hoặc không cần theo dõi. Quyết định thể hiện rằng người có thẩm quyền hiểu kịch bản, mức độ rủi ro, giới hạn, lợi ích và hậu quả có thể xảy ra; đồng thời chấp thuận việc tiếp tục hoạt động theo điều kiện đã ghi nhận.

Ví dụ, tổ chức đang sử dụng một ứng dụng nội bộ cũ để xử lý một quy trình có phạm vi nhỏ. Ứng dụng chưa hỗ trợ một cơ chế xác thực mới, nhưng có thể được bảo vệ tạm thời bằng phân đoạn mạng, giới hạn người dùng, giám sát truy cập và kế hoạch thay thế có thời hạn. Risk owner có thể đề xuất chấp nhận rủi ro còn lại trong một khoảng thời gian ngắn. Việc chấp nhận chỉ hợp lệ nếu không vi phạm yêu cầu bắt buộc, biện pháp bù trừ có hiệu quả và người phê duyệt có đúng thẩm quyền.

### Phân biệt acceptance criteria và acceptance decision

Hai khái niệm có liên quan nhưng khác vai trò:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk acceptance criteria | Điều kiện và ngưỡng dùng để xác định rủi ro có thể được xem xét chấp nhận hay không | Rủi ro còn lại ở mức thấp, không vi phạm nghĩa vụ, có owner và kế hoạch giám sát |
| Risk acceptance decision | Quyết định cụ thể của người có thẩm quyền đối với một risk record | Giám đốc dịch vụ phê duyệt giữ lại rủi ro trong 60 ngày với điều kiện hoàn thành biện pháp bổ sung |

Tiêu chí là cơ sở chung. Quyết định áp dụng tiêu chí vào một kịch bản, phạm vi, thời điểm và người chịu trách nhiệm cụ thể.

## 2. Vì sao tổ chức cần tiêu chí chấp nhận?

Không thể loại bỏ mọi rủi ro trong mọi hoạt động. Một số rủi ro có thể được giữ lại vì mức độ thấp, chi phí xử lý không tương xứng, hoạt động cần tiếp tục hoặc biện pháp thay thế chưa sẵn sàng. Tuy nhiên, quyết định cần nhất quán và có thể giải trình.

Tiêu chí chấp nhận giúp:

- Thống nhất cách hiểu về mức rủi ro có thể giữ lại giữa các đơn vị.
- Chuyển khẩu vị rủi ro thành ngưỡng và điều kiện có thể áp dụng.
- Phân biệt rủi ro có thể chấp nhận với rủi ro cần xử lý hoặc chuyển cấp.
- Bảo đảm người phê duyệt có thẩm quyền phù hợp với mức độ rủi ro.
- Ngăn việc chấp nhận rủi ro để né tránh nghĩa vụ bắt buộc.
- Xác định điều kiện, thời hạn, biện pháp bù trừ và ngày rà soát.
- Hỗ trợ phân bổ ngân sách và ưu tiên kế hoạch xử lý.
- Tạo bằng chứng cho quản lý, kiểm toán và các bên liên quan.

Tiêu chí cũng giúp giảm thiên lệch cá nhân. Một người có thể đánh giá rủi ro thấp vì quen với hệ thống; người khác có thể đánh giá cao vì vừa xảy ra sự cố tương tự. Việc áp dụng tiêu chí đã thống nhất buộc các bên xem xét cùng một loại bằng chứng và cùng một giới hạn.

## 3. Mối quan hệ giữa risk appetite, tolerance, limit và acceptance criteria

Các thuật ngữ này có liên quan nhưng không nên dùng thay thế cho nhau.

| Khái niệm | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Risk appetite (khẩu vị rủi ro) | Mức và loại rủi ro mà tổ chức sẵn sàng theo đuổi hoặc giữ lại để đạt mục tiêu | Định hướng tổng thể cho quyết định và đầu tư |
| Risk tolerance (mức dung sai) | Mức biến động hoặc sai lệch mà tổ chức có thể chịu quanh mục tiêu hoặc mức rủi ro đã xác định | Đặt biên độ cụ thể theo mục tiêu, dịch vụ hoặc loại rủi ro |
| Risk limit (giới hạn rủi ro) | Ngưỡng cụ thể mà hoạt động hoặc mức phơi nhiễm không được vượt nếu không có quy trình chuyển cấp hợp lệ | Theo dõi, cảnh báo và kích hoạt hành động |
| Risk acceptance criteria | Điều kiện để xác định rủi ro có đủ cơ sở được đề xuất và xem xét chấp nhận hay không | Hướng dẫn đánh giá, hồ sơ và thẩm quyền |
| Risk acceptance authority | Người/cấp có quyền quyết định chấp nhận theo chính sách ủy quyền | Phê duyệt hoặc từ chối một trường hợp cụ thể |

Ví dụ, tổ chức có thể có khẩu vị thấp đối với rủi ro lộ dữ liệu cá nhân. Tolerance có thể xác định mức phơi nhiễm giới hạn theo dịch vụ. Limit có thể đặt ngưỡng số lượng bản ghi hoặc số hệ thống có quyền truy cập. Acceptance criteria có thể yêu cầu rủi ro còn lại không vượt ngưỡng, có kiểm soát bù trừ, không vi phạm nghĩa vụ và có phê duyệt của đúng cấp.

Mối quan hệ và cách định nghĩa các thuật ngữ có thể khác nhau giữa các khung quản trị. Tổ chức cần ghi rõ định nghĩa trong chính sách và áp dụng nhất quán.

## 4. Các nguyên tắc thiết kế tiêu chí chấp nhận

Tiêu chí cần đủ rõ để áp dụng, đủ linh hoạt để phản ánh bối cảnh và đủ chặt để không làm suy yếu nghĩa vụ hoặc mục tiêu bảo vệ.

### 4.1. Gắn với mục tiêu và bối cảnh

Tiêu chí cần phản ánh chiến lược, loại dịch vụ, khách hàng, dữ liệu, môi trường vận hành và mức độ phụ thuộc. Một rủi ro có thể chấp nhận trong môi trường thử nghiệm không nhất thiết chấp nhận được trong production. Một hệ thống không chứa dữ liệu nhạy cảm có thể có ngưỡng khác với hệ thống xử lý hồ sơ sức khỏe hoặc giao dịch tài chính.

### 4.2. Có thể áp dụng và kiểm chứng

Tránh các câu như “rủi ro ở mức hợp lý” nếu không định nghĩa hợp lý là gì. Tiêu chí nên chỉ ra mức định tính, ngưỡng định lượng, bằng chứng, điều kiện và cách xử lý ngoại lệ.

### 4.3. Xét nhiều chiều tác động

Không chỉ xem xét tổn thất tài chính. Cần tính đến khách hàng, quyền riêng tư, tính liên tục, an toàn con người, pháp lý, hợp đồng, uy tín và chiến lược. Một tác động nghiêm trọng ở một chiều có thể cần chuyển cấp dù điểm tổng hợp không cao.

### 4.4. Không thay thế nghĩa vụ bắt buộc

Tiêu chí nội bộ không thể hợp thức hóa hành vi vi phạm pháp luật, giấy phép, hợp đồng hoặc yêu cầu bắt buộc. Nếu có điều kiện không thể miễn trừ, tổ chức phải đáp ứng hoặc thay đổi hoạt động.

### 4.5. Phân định đánh giá và phê duyệt

Người đánh giá cung cấp phân tích và đề xuất. Người có thẩm quyền quyết định dựa trên vai trò và giới hạn được giao. Người vận hành kiểm soát không nên tự phê duyệt việc chấp nhận rủi ro mà kiểm soát đó không xử lý được.

### 4.6. Có thời hạn và điều kiện rà soát

Rủi ro thay đổi theo tài sản, mối đe dọa, nhà cung cấp, quy trình và hiệu quả kiểm soát. Tiêu chí cần yêu cầu xác định ngày xem xét lại và sự kiện khiến quyết định hết hiệu lực.

## 5. Các thành phần của risk acceptance criteria

Một bộ tiêu chí có thể được tổ chức thành các nhóm sau.

### 5.1. Ngưỡng mức rủi ro còn lại

Tổ chức xác định mức residual risk có thể được xem xét chấp nhận theo thang đánh giá đã phê duyệt. Ví dụ:

| Mức rủi ro còn lại | Cách xử lý theo tiêu chí minh họa |
|---|---|
| Thấp | Có thể đề xuất chấp nhận ở cấp owner được ủy quyền nếu các điều kiện khác đều đáp ứng |
| Trung bình | Cần giải trình, kiểm tra biện pháp bù trừ và phê duyệt theo cấp được quy định |
| Cao | Thông thường cần treatment bổ sung hoặc chuyển cấp; chỉ xem xét ngoại lệ nếu chính sách và nghĩa vụ cho phép |
| Rất cao/ngoài giới hạn | Không chấp nhận theo quy trình thông thường; cần dừng, tránh hoặc xử lý để đưa rủi ro về giới hạn |

Đây là ví dụ cấu trúc, không phải ngưỡng phổ quát. Tổ chức phải xác định ma trận, ngưỡng và cấp phê duyệt dựa trên khẩu vị và mô hình quản trị của mình.

### 5.2. Điều kiện bắt buộc

Trước khi xem xét chấp nhận, cần xác nhận:

- Không có nghĩa vụ pháp lý, giấy phép hoặc hợp đồng bị vi phạm.
- Không có yêu cầu bảo mật bắt buộc bị bỏ qua hoặc miễn trừ trái thẩm quyền.
- Tài sản và phạm vi ảnh hưởng đã được nhận diện đủ để ra quyết định.
- Residual risk đã được đánh giá theo phương pháp được phê duyệt.
- Các kiểm soát hiện có có bằng chứng thiết kế và vận hành phù hợp.
- Risk owner và người phê duyệt đã được xác định.
- Biện pháp giám sát và ứng phó trong thời gian chấp nhận đã sẵn sàng.
- Thời hạn và trigger xem xét lại được ghi nhận.

### 5.3. Điều kiện về kiểm soát bù trừ

Nếu kiểm soát chính chưa thể triển khai, có thể xem xét biện pháp bù trừ khi chúng thực sự giảm khả năng xảy ra hoặc hậu quả. Ví dụ, chưa thể nâng cấp ứng dụng có thể được bù trừ bằng cách cô lập mạng, giới hạn truy cập, giảm chức năng, giám sát tăng cường và kiểm tra tính toàn vẹn.

Biện pháp bù trừ cần có owner, phạm vi, cách đo, bằng chứng, ngày hết hạn và điều kiện dừng. Không nên xem một biện pháp mang tính thủ tục hoặc cam kết chung là kiểm soát bù trừ nếu không thể chứng minh hiệu quả.

### 5.4. Điều kiện về nguồn lực và khả năng xử lý

Quyết định cần xét liệu tổ chức có đủ người, công cụ, ngân sách và năng lực ứng phó nếu rủi ro xảy ra không. Nếu không có khả năng phát hiện hoặc khôi phục, cùng một kịch bản có thể có hậu quả lớn hơn và không đáp ứng tiêu chí.

### 5.5. Điều kiện về phạm vi và mức phơi nhiễm

Tiêu chí có thể đặt giới hạn cho:

- Số lượng bản ghi hoặc nhóm dữ liệu được xử lý.
- Số tài khoản hoặc vai trò có quyền truy cập.
- Hệ thống, môi trường và khu vực địa lý được phép.
- Giá trị hoặc số lượng giao dịch.
- Thời gian dịch vụ được duy trì trong trạng thái ngoại lệ.
- Số nhà cung cấp hoặc phụ thuộc chưa được đánh giá.

Nếu vượt giới hạn, quyết định chấp nhận phải được xem xét lại hoặc tự động chuyển cấp theo chính sách.

## 6. Tiêu chí định tính và định lượng

Tổ chức có thể kết hợp thang định tính và ngưỡng định lượng. Định tính giúp đánh giá các tác động khó quy đổi thành tiền; định lượng giúp làm rõ phạm vi, tần suất hoặc mức tổn thất có thể đo.

### 6.1. Tiêu chí định tính

Ví dụ về tiêu chí định tính:

- Không có tác động nghiêm trọng đến an toàn con người hoặc dịch vụ thiết yếu.
- Không làm mất khả năng thực hiện nghĩa vụ pháp lý hoặc hợp đồng trọng yếu.
- Không ảnh hưởng đến tính toàn vẹn của hồ sơ giao dịch hoặc bằng chứng kiểm toán quan trọng.
- Không tạo ra quyền truy cập không kiểm soát vào dữ liệu nhạy cảm.
- Có thể phát hiện và cô lập sự kiện trong khoảng thời gian phù hợp với mục tiêu dịch vụ.
- Có phương án khôi phục đã được kiểm thử và có nguồn dữ liệu độc lập.
- Có người chịu trách nhiệm và nguồn lực để thực hiện kế hoạch xử lý.

Các tiêu chí này cần được cụ thể hóa theo bối cảnh. Ví dụ, “không ảnh hưởng nghiêm trọng đến khách hàng” cần được liên kết với nhóm khách hàng, dịch vụ, thời gian và hậu quả cụ thể.

### 6.2. Tiêu chí định lượng

Tổ chức có thể sử dụng:

- Mức tổn thất kỳ vọng hoặc khoảng tổn thất trong một kỳ.
- Số lượng khách hàng, hồ sơ hoặc giao dịch có thể bị ảnh hưởng.
- Thời gian gián đoạn hoặc thời gian dữ liệu sai lệch tồn tại.
- Tỷ lệ tài khoản đặc quyền chưa đáp ứng kiểm soát.
- Số hệ thống trọng yếu hoặc vùng dữ liệu phụ thuộc.
- Ngưỡng cảnh báo và giới hạn phơi nhiễm.
- Chi phí xử lý và mức tổn thất còn lại sau kiểm soát.

Ví dụ, một đơn vị có thể đặt giới hạn nội bộ rằng một ngoại lệ truy cập chỉ áp dụng cho tối đa hai tài khoản dịch vụ, trong một hệ thống không xử lý dữ liệu nhạy cảm, tối đa 30 ngày và có giám sát độc lập. Các con số này chỉ minh họa; tổ chức cần xác định ngưỡng dựa trên bối cảnh và thẩm quyền.

### 6.3. Tránh dùng một điểm tổng hợp để che khuất tác động nghiêm trọng

Một ma trận rủi ro có thể kết hợp likelihood và impact thành một mức tổng hợp. Tuy nhiên, nếu một chiều tác động là rất nghiêm trọng, điểm trung bình hoặc phép nhân đơn giản không nên làm mất tín hiệu đó. Tiêu chí cần có các điều kiện chặn (hard stops) hoặc quy tắc chuyển cấp cho các tác động như:

- Nguy cơ gây thương tích hoặc ảnh hưởng an toàn con người.
- Mất tính toàn vẹn của giao dịch, hồ sơ hoặc bằng chứng trọng yếu.
- Vi phạm nghĩa vụ pháp lý hoặc yêu cầu bắt buộc.
- Lộ dữ liệu nhạy cảm ở phạm vi lớn.
- Mất khả năng duy trì dịch vụ thiết yếu.
- Không thể khôi phục dữ liệu hoặc chứng minh trạng thái đúng.

## 7. Điều kiện không được chấp nhận hoặc phải chuyển cấp

Tiêu chí cần nêu rõ các trường hợp không được xử lý như một quyết định chấp nhận thông thường. Ví dụ:

- Rủi ro vi phạm nghĩa vụ pháp lý, giấy phép hoặc điều khoản hợp đồng bắt buộc.
- Biện pháp kiểm soát tối thiểu theo chính sách chưa được triển khai và không có cơ chế miễn trừ hợp lệ.
- Không xác định được owner hoặc người có thẩm quyền.
- Phạm vi tài sản, dữ liệu hoặc tác động còn chưa rõ đến mức không thể ra quyết định có hiểu biết.
- Rủi ro vượt giới hạn đã được phê duyệt hoặc có khả năng ảnh hưởng nhiều đơn vị.
- Có sự cố đang diễn ra hoặc bằng chứng cho thấy kiểm soát trọng yếu đã thất bại.
- Không có năng lực phát hiện, ứng phó hoặc khôi phục tương xứng.
- Điều kiện chấp nhận phụ thuộc vào giả định chưa được xác minh nhưng hậu quả tiềm tàng rất lớn.

Trong các trường hợp này, tổ chức cần xử lý, giới hạn hoạt động, tạm dừng, tránh rủi ro hoặc chuyển cấp. Việc chuyển cấp không tự động đồng nghĩa rủi ro được chấp nhận; nó chỉ đưa quyết định đến đúng cấp xem xét.

## 8. Thẩm quyền chấp nhận rủi ro

Thẩm quyền cần tương xứng với mức độ rủi ro, phạm vi ảnh hưởng và trách nhiệm của vai trò. Một mô hình minh họa:

| Mức residual risk | Cấp xem xét/phê duyệt tham khảo | Điều kiện bổ sung |
|---|---|---|
| Thấp | Service owner hoặc risk owner được ủy quyền | Có hồ sơ và giám sát định kỳ |
| Trung bình | Trưởng đơn vị hoặc risk committee theo quy định | Có giải trình, kiểm soát bù trừ và thời hạn |
| Cao | Lãnh đạo cấp cao hoặc ủy ban rủi ro có mandate | Chỉ xem xét nếu chính sách và nghĩa vụ cho phép; cần treatment/giới hạn hoạt động |
| Rất cao/ngoài khẩu vị | Cấp quản trị cao nhất có thẩm quyền xem xét phương án chiến lược | Thông thường phải tránh hoặc giảm trước khi tiếp tục; không dùng phê duyệt để miễn trừ nghĩa vụ bắt buộc |

Đây là ví dụ phân cấp, không phải cơ cấu bắt buộc. Tổ chức phải quy định rõ cấp nào được quyền chấp nhận loại rủi ro nào, theo hạn mức nào và có cần tham vấn pháp chế, privacy, an toàn thông tin hoặc chủ sở hữu dịch vụ hay không.

### Tách biệt các vai trò

- **Risk owner:** chịu trách nhiệm theo dõi và đề xuất cách xử lý rủi ro.
- **Control owner:** chịu trách nhiệm thiết kế hoặc vận hành kiểm soát.
- **Action owner:** thực hiện hành động xử lý cụ thể.
- **Risk approver:** người có quyền phê duyệt chấp nhận theo chính sách ủy quyền.
- **Security/risk function:** tư vấn, kiểm tra tính nhất quán và thách thức cơ sở đánh giá.
- **Legal/compliance/privacy:** xác định nghĩa vụ và các giới hạn không thể miễn trừ.

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng cần kiểm soát xung đột lợi ích. Người trực tiếp hưởng lợi từ việc chấp nhận rủi ro không nên là người duy nhất đánh giá và phê duyệt quyết định đó.

## 9. Chấp nhận rủi ro tạm thời và có điều kiện

Một số quyết định chỉ có thể được chấp nhận trong thời gian chuyển tiếp, ví dụ khi đang thay thế hệ thống cũ hoặc chờ nhà cung cấp khắc phục. Khi đó, quyết định cần có ngày bắt đầu, ngày hết hạn, điều kiện và tiêu chí kết thúc.

### Chấp nhận tạm thời

Chấp nhận tạm thời có thể phù hợp khi:

- Có kế hoạch xử lý đã được phê duyệt và có tiến độ thực tế.
- Rủi ro trong thời gian chờ được giới hạn bằng biện pháp bù trừ.
- Không vi phạm nghĩa vụ bắt buộc.
- Người phê duyệt có thẩm quyền cho thời hạn đó.
- Có ngày hết hạn và không tự động gia hạn.
- Có trigger chuyển cấp nếu điều kiện xấu đi.

Ví dụ, một ứng dụng cũ cần 45 ngày để thay thế. Tổ chức giới hạn truy cập từ một mạng quản trị, chỉ cho phép một nhóm nhỏ sử dụng, bật giám sát tăng cường và yêu cầu đối soát dữ liệu mỗi ngày. Quyết định có hiệu lực tối đa 45 ngày và hết hiệu lực khi hệ thống được thay thế hoặc khi có sự kiện kích hoạt xem xét sớm.

### Chấp nhận có điều kiện

Quyết định có điều kiện chỉ có hiệu lực khi các điều kiện được đáp ứng. Ví dụ:

- Nhà cung cấp phải cung cấp báo cáo kiểm toán trong thời hạn cụ thể.
- Tài khoản đặc quyền phải được chuyển sang MFA trước ngày xác định.
- Phạm vi dữ liệu phải được giới hạn và xác minh.
- Cảnh báo phải được kiểm thử trước khi đưa ngoại lệ vào vận hành.

Nếu điều kiện không được đáp ứng đúng hạn, quyết định cần hết hiệu lực hoặc chuyển cấp theo chính sách. Không nên ghi nhận chấp nhận có điều kiện mà không xác định ai kiểm tra điều kiện và cách xử lý khi thất bại.

## 10. Hồ sơ quyết định chấp nhận rủi ro

Mỗi quyết định cần để lại hồ sơ đủ để người khác hiểu điều gì đã được chấp nhận, vì sao và trong điều kiện nào.

Hồ sơ nên có:

1. Risk ID và mô tả kịch bản.
2. Tài sản, dịch vụ, dữ liệu, đơn vị và phạm vi chịu ảnh hưởng.
3. Likelihood, impact, mức residual risk và độ tin cậy.
4. Tiêu chí áp dụng, khẩu vị, tolerance, limit và nghĩa vụ liên quan.
5. Các phương án treatment đã xem xét.
6. Lý do đề xuất chấp nhận và lợi ích nghiệp vụ.
7. Kiểm soát hiện có, biện pháp bù trừ và bằng chứng hiệu quả.
8. Phạm vi, giới hạn, điều kiện và thời hạn chấp nhận.
9. Risk owner, người tham vấn và người phê duyệt.
10. Căn cứ thẩm quyền và ngày quyết định.
11. Kế hoạch giám sát, chỉ số và trigger xem xét lại.
12. Ngày hết hạn, điều kiện đóng và liên kết đến kế hoạch treatment nếu có.

### Mẫu bản ghi acceptance

| Trường | Nội dung minh họa |
|---|---|
| Risk ID | IAM-RA-014 |
| Risk scenario | Tài khoản dịch vụ cũ chưa hỗ trợ cơ chế xác thực chuẩn có thể bị lạm dụng để truy cập API nội bộ |
| Residual risk | Trung bình theo phương pháp đánh giá nội bộ |
| Criteria result | Đáp ứng có điều kiện; phạm vi được giới hạn và không xử lý dữ liệu nhạy cảm |
| Mandatory obligations | Không có nghĩa vụ bắt buộc bị vi phạm; Legal/Compliance đã xác nhận phạm vi |
| Compensating controls | Giới hạn nguồn truy cập, xoay vòng bí mật, giám sát log và rà soát giao dịch |
| Business rationale | Cần thời gian chuyển đổi tích hợp mà không gián đoạn dịch vụ |
| Risk owner | Owner của dịch vụ API |
| Approver | Người có thẩm quyền theo hạn mức rủi ro trung bình |
| Validity | Tối đa 30 ngày, không tự động gia hạn |
| Conditions | Hoàn thành tích hợp danh tính và thu hồi credential cũ trước ngày hết hạn |
| Monitoring | Rà soát log hằng ngày; cảnh báo truy cập ngoài phạm vi |
| Reassessment trigger | Có truy cập bất thường, thay đổi dữ liệu hoặc điều kiện kiểm soát thất bại |

Thông tin trong bảng là ví dụ minh họa, không phải một quyết định thật. Hồ sơ thực tế phải dùng định danh, thẩm quyền, ngưỡng và bằng chứng của tổ chức.

## 11. Quy trình đánh giá theo acceptance criteria

Một quy trình có thể triển khai theo các bước:

1. **Nhận đề xuất:** risk owner gửi yêu cầu chấp nhận kèm risk ID, lý do và thời hạn.
2. **Kiểm tra hồ sơ:** xác nhận kịch bản, phạm vi, tài sản, likelihood, impact và residual risk.
3. **Xác định tiêu chí:** áp dụng khẩu vị, tolerance, limits, điều kiện bắt buộc và quy tắc chuyển cấp.
4. **Kiểm tra nghĩa vụ:** xác nhận pháp lý, hợp đồng, chính sách và yêu cầu khách hàng.
5. **Xem xét phương án khác:** đánh giá tránh, giảm likelihood, giảm impact, chia sẻ hoặc tiếp tục treatment.
6. **Kiểm tra bằng chứng:** xác minh kiểm soát, biện pháp bù trừ, năng lực phát hiện và phục hồi.
7. **Đánh giá điều kiện:** xác định phạm vi, giới hạn, thời hạn, trigger và rủi ro thứ cấp.
8. **Chuyển đúng cấp:** xác định người phê duyệt theo mức residual risk và mandate.
9. **Ghi quyết định:** chấp thuận, từ chối hoặc yêu cầu bổ sung; lưu lý do và điều kiện.
10. **Theo dõi:** giám sát điều kiện, ngoại lệ, chỉ số và ngày hết hạn.
11. **Đánh giá lại:** gia hạn có kiểm soát, đóng quyết định hoặc mở treatment mới khi cần.

Quy trình có thể hình dung thành chuỗi: risk owner đề xuất → kiểm tra hồ sơ và residual risk → áp dụng acceptance criteria → kiểm tra nghĩa vụ bắt buộc → xác định thẩm quyền → phê duyệt hoặc từ chối → ghi điều kiện và thời hạn → giám sát → đánh giá lại hoặc đóng.

## 12. Theo dõi sau khi chấp nhận

Chấp nhận rủi ro không kết thúc trách nhiệm quản trị. Tổ chức cần theo dõi xem các điều kiện còn đúng và mức rủi ro có thay đổi hay không.

Các hoạt động theo dõi có thể gồm:

- Kiểm tra định kỳ các kiểm soát bù trừ.
- Theo dõi sự cố, cảnh báo và dấu hiệu khai thác.
- Kiểm tra thay đổi về tài sản, dữ liệu, nhà cung cấp và kiến trúc.
- Theo dõi tiến độ kế hoạch xử lý dài hạn.
- Kiểm tra thời hạn và trạng thái ngoại lệ.
- Xác nhận owner và approver vẫn phù hợp.
- Rà soát lại khi khẩu vị, giới hạn hoặc nghĩa vụ thay đổi.

### Trigger đánh giá lại

Quyết định cần được xem xét sớm khi:

- Xảy ra sự cố hoặc sự kiện suýt xảy ra có liên quan.
- Kiểm soát bù trừ thất bại, bị vô hiệu hóa hoặc không còn bao phủ.
- Phạm vi dữ liệu, số người dùng hoặc quyền truy cập tăng.
- Nhà cung cấp, bên thầu phụ hoặc vị trí xử lý dữ liệu thay đổi.
- Xuất hiện lỗ hổng hoặc phương thức khai thác mới có liên quan.
- Rủi ro vượt ngưỡng hoặc tolerance.
- Có thay đổi pháp lý, hợp đồng hoặc chính sách.
- Kế hoạch xử lý bị trễ hoặc không còn khả thi.
- Đến ngày hết hạn hoặc ngày rà soát đã cam kết.

Không nên tự động gia hạn quyết định chỉ vì chưa có sự cố. Không có sự cố được ghi nhận không chứng minh rủi ro không xảy ra; cần kiểm tra chất lượng giám sát và các điều kiện đã phê duyệt.

## 13. Tiêu chí chấp nhận theo nhóm rủi ro

Các loại rủi ro có thể cần tiêu chí khác nhau. Một bộ tiêu chí chung nên có phần lõi và phần bổ sung theo lĩnh vực.

| Nhóm rủi ro | Điều kiện cần xem xét trước khi chấp nhận |
|---|---|
| Danh tính và truy cập | Phạm vi tài khoản, quyền tối thiểu, MFA, log, owner, thời hạn và khả năng thu hồi |
| Dữ liệu và quyền riêng tư | Loại dữ liệu, mục đích, phạm vi xử lý, vị trí, thời hạn lưu, nghĩa vụ và biện pháp bảo vệ |
| Tính sẵn sàng | Mức dịch vụ, RTO/RPO, phụ thuộc, phương án dự phòng và khả năng phục hồi đã kiểm thử |
| Tính toàn vẹn | Khả năng truy vết, đối soát, kiểm soát thay đổi, nguồn dữ liệu độc lập và khôi phục |
| Nhà cung cấp | Mức trọng yếu, due diligence, bên thầu phụ, điều khoản, giám sát và exit plan |
| Phần mềm và thay đổi | Phạm vi triển khai, kiểm thử, lỗ hổng, rollback, dependency và owner |
| Tuân thủ | Nghĩa vụ bắt buộc, bằng chứng, thời hạn báo cáo và người chịu trách nhiệm |

Ví dụ, rủi ro liên quan đến tài khoản dịch vụ có thể được chấp nhận tạm thời nếu có giới hạn truy cập và giám sát. Rủi ro xử lý dữ liệu cá nhân sai mục đích có thể không được chấp nhận chỉ bằng biện pháp bù trừ kỹ thuật vì vấn đề nằm ở căn cứ và mục đích xử lý.

## 14. Vai trò và trách nhiệm

Tiêu chí chỉ có hiệu quả khi tổ chức biết ai thiết lập, ai áp dụng, ai thách thức và ai ra quyết định.

| Vai trò | Trách nhiệm |
|---|---|
| Board/Executive leadership | Phê duyệt khẩu vị và nguyên tắc chấp nhận ở cấp tổ chức; giám sát rủi ro trọng yếu |
| Risk committee | Xem xét trường hợp chuyển cấp, ngoại lệ và xu hướng chấp nhận rủi ro |
| Risk owner | Đề xuất quyết định, giải trình và theo dõi rủi ro |
| Business/service owner | Xác nhận nhu cầu, tác động và điều kiện vận hành |
| Security/risk function | Duy trì phương pháp, kiểm tra tiêu chí và cung cấp đánh giá độc lập phù hợp |
| Control owner | Cung cấp bằng chứng kiểm soát và thông tin về ngoại lệ |
| Legal/compliance/privacy | Xác định giới hạn nghĩa vụ và các trường hợp không thể miễn trừ |
| Risk approver | Quyết định trong phạm vi thẩm quyền và ghi rõ điều kiện |
| Internal audit | Đánh giá độc lập việc tuân thủ quy trình và chất lượng bằng chứng theo mandate |

### RACI tham khảo

| Hoạt động | Risk owner | Security/risk | Legal/compliance | Business owner | Approver |
|---|---|---|---|---|---|
| Thiết lập tiêu chí | C | R | C | C | A |
| Đề xuất acceptance | A/R | C | C | C | I |
| Đánh giá residual risk | A/R | C/challenge | C | C | I |
| Xác minh nghĩa vụ | C | C | A/R | C | I |
| Kiểm tra kiểm soát bù trừ | A | R/C | C | C | I |
| Phê duyệt acceptance | R/đề xuất | C | C | C | A |
| Theo dõi điều kiện | A | C | C | R/C | I |
| Đánh giá lại hoặc đóng | A/R | C | C | C | A theo ngưỡng |

RACI phải được điều chỉnh theo chính sách ủy quyền thực tế. Người phê duyệt không thể chuyển trách nhiệm giám sát hằng ngày cho bộ phận risk hoặc audit nếu owner của rủi ro vẫn là đơn vị kinh doanh.

## 15. Chỉ số theo dõi chất lượng quyết định acceptance

Tổ chức có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số quyết định acceptance còn hiệu lực | Quy mô rủi ro đang được giữ lại theo quyết định |
| Tỷ lệ quyết định có owner và approver hợp lệ | Mức tuân thủ phân quyền |
| Tỷ lệ quyết định có ngày hết hạn | Khả năng kiểm soát acceptance tạm thời |
| Số acceptance quá hạn | Ngoại lệ chưa được rà soát hoặc đóng |
| Tỷ lệ điều kiện được đáp ứng đúng hạn | Hiệu quả của acceptance có điều kiện |
| Số quyết định vượt ngưỡng hoặc có hard-stop | Chất lượng áp dụng tiêu chí và khả năng chuyển cấp |
| Tỷ lệ hồ sơ có bằng chứng kiểm soát | Khả năng giải trình của quyết định |
| Số sự cố liên quan đến rủi ro đã chấp nhận | Mức độ phù hợp của đánh giá và giám sát |
| Tỷ lệ quyết định được đánh giá lại đúng hạn | Kỷ luật rà soát |

Chỉ số cần có định nghĩa, nguồn dữ liệu, owner, tần suất và ngưỡng cảnh báo. Số lượng acceptance cao không tự động có nghĩa quản trị kém; cần xem mức độ, thời hạn, điều kiện và kết quả. Ngược lại, số acceptance thấp cũng không chứng minh tổ chức quản lý rủi ro tốt nếu các quyết định không được ghi nhận.

## 16. Tình huống thực hành: chấp nhận tạm thời ngoại lệ MFA

Một hệ thống quản lý hồ sơ nội bộ có một tài khoản dịch vụ cũ chưa hỗ trợ MFA. Tài khoản được dùng cho tích hợp tự động và có quyền đọc một nhóm dữ liệu nghiệp vụ. Việc thay thế cơ chế xác thực cần thời gian phát triển và kiểm thử.

### Đánh giá ban đầu

Risk owner mô tả kịch bản: nếu bí mật của tài khoản dịch vụ bị lộ, tác nhân có thể sử dụng API để đọc dữ liệu ngoài mục đích. Likelihood được đánh giá theo mức phơi nhiễm, cách lưu bí mật, quyền truy cập và log. Impact được đánh giá theo loại dữ liệu, số hồ sơ và hậu quả nghiệp vụ.

### Áp dụng acceptance criteria

- Xác nhận tài khoản không truy cập dữ liệu thuộc nhóm bị cấm hoặc dữ liệu nhạy cảm hơn phạm vi đã khai báo.
- Xác nhận không có yêu cầu bắt buộc phải áp dụng MFA cho loại danh tính này trong bối cảnh cụ thể; nếu có, không thể dùng acceptance để miễn trừ.
- Giới hạn nguồn gọi API và quyền đọc ở mức tối thiểu.
- Lưu bí mật trong kho quản lý secrets, xoay vòng và giới hạn người có thể truy xuất.
- Bật log độc lập và cảnh báo truy cập bất thường.
- Có kế hoạch thay thế trong thời hạn xác định.
- Có risk owner, approver và ngày hết hạn.

### Quyết định

Nếu residual risk đáp ứng ngưỡng cho phép, không vi phạm nghĩa vụ và các biện pháp bù trừ đã được kiểm chứng, người có thẩm quyền có thể chấp nhận trong thời gian ngắn. Nếu không đáp ứng một điều kiện bắt buộc, đề xuất phải bị từ chối hoặc hoạt động cần được thay đổi.

### Theo dõi và kết thúc

Nhóm vận hành rà soát log theo lịch, kiểm tra quyền và xác nhận secret rotation. Nhóm phát triển hoàn thành cơ chế xác thực mới, kiểm thử và chuyển đổi. Sau khi xác minh tài khoản cũ bị thu hồi và tích hợp mới hoạt động, quyết định acceptance được đóng; risk owner cập nhật hồ sơ rủi ro.

Nếu có truy cập ngoài phạm vi hoặc secret bị lộ trong thời gian chấp nhận, trigger kích hoạt ứng phó sự cố và đánh giá lại ngay. Quyết định acceptance không ngăn tổ chức thực hiện hành động khẩn cấp.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi tiêu chí là một ngưỡng điểm duy nhất | Bỏ qua nghĩa vụ, phạm vi, độ tin cậy và tác động nghiêm trọng | Kết hợp ngưỡng, hard-stop và điều kiện bằng chứng |
| Nhầm acceptance criteria với quyết định acceptance | Không rõ ai có quyền phê duyệt trường hợp cụ thể | Tách tiêu chí chung và hồ sơ quyết định |
| Cho rằng rủi ro dưới ngưỡng tự động được chấp nhận | Bỏ qua nghĩa vụ và thẩm quyền | Kiểm tra tất cả điều kiện trước khi phê duyệt |
| Dùng acceptance để miễn trừ yêu cầu bắt buộc | Tạo vi phạm và trách nhiệm không thể chuyển giao | Xác định hard-stop và chuyển sang xử lý/đổi hoạt động |
| Chấp nhận không có thời hạn | Ngoại lệ tồn tại vô thời hạn | Ghi ngày hết hạn, trigger và owner |
| Gia hạn tự động vì chưa có sự cố | Bỏ qua thay đổi và chất lượng giám sát | Đánh giá lại bằng bằng chứng mới trước khi gia hạn |
| Người vận hành tự phê duyệt rủi ro của mình | Xung đột lợi ích và thiếu challenge | Phân định risk owner, reviewer và approver |
| Không kiểm tra điều kiện bù trừ | Quyết định dựa trên kiểm soát không hiệu quả | Xác minh thiết kế, phạm vi và vận hành |
| Chỉ ghi lý do “chi phí cao” | Không chứng minh đã xem xét phương án khác | Ghi phân tích lựa chọn, lợi ích, chi phí và rủi ro còn lại |
| Không theo dõi sau phê duyệt | Rủi ro thay đổi nhưng quyết định vẫn được coi là hợp lệ | Đặt chỉ số, lịch rà soát và trigger |

## 18. Mẫu checklist đánh giá đề xuất acceptance

Trước khi chuyển đề xuất đến người phê duyệt, reviewer có thể dùng checklist:

- Risk scenario, tài sản, phạm vi và owner đã rõ.
- Likelihood, impact, residual risk và confidence đã được ghi.
- Tiêu chí và ngưỡng áp dụng đã xác định.
- Khẩu vị, tolerance và limit liên quan đã được kiểm tra.
- Nghĩa vụ pháp lý, hợp đồng và chính sách bắt buộc đã được xác minh.
- Các phương án treatment khác đã được xem xét và có lý do lựa chọn.
- Kiểm soát hiện có và biện pháp bù trừ có bằng chứng phù hợp.
- Phạm vi, điều kiện, giới hạn và thời hạn acceptance đã rõ.
- Risk owner, người tham vấn và approver đúng thẩm quyền.
- Kế hoạch giám sát, chỉ số và trigger đánh giá lại đã xác định.
- Có ngày hết hạn và điều kiện đóng hoặc gia hạn.
- Hồ sơ có liên kết đến bằng chứng và quyết định liên quan.

Nếu bất kỳ điều kiện bắt buộc nào không đạt, reviewer cần ghi rõ lý do và chuyển đề xuất sang treatment hoặc cấp quyết định phù hợp. Không nên đánh dấu hồ sơ là “đã chấp nhận” khi mới chỉ nhận được đề xuất.

## Tự kiểm tra

Hãy tự trả lời:

1. Acceptance criteria khác acceptance decision ở điểm nào?
2. Vì sao residual risk thấp vẫn có thể không được chấp nhận?
3. Khi nào cần dùng hard-stop thay vì điểm tổng hợp?
4. Ai là người đề xuất, ai đánh giá và ai có quyền phê duyệt?
5. Vì sao acceptance tạm thời cần ngày hết hạn và trigger?
6. Bằng chứng nào cho thấy biện pháp bù trừ đang hoạt động?
7. Khi nào cần từ chối acceptance và tránh hoặc thay đổi hoạt động?
8. Điều gì cần xảy ra khi điều kiện chấp nhận không còn đúng?

Nếu không thể trả lời rõ, hồ sơ chưa đủ cơ sở để trình quyết định. Một quyết định có hiểu biết phải thể hiện cả mức rủi ro, điều kiện chấp nhận, giới hạn, người chịu trách nhiệm và cách phát hiện khi rủi ro thay đổi.

## Kết luận

Risk acceptance criteria là điều kiện và ngưỡng giúp tổ chức xác định rủi ro còn lại có thể được xem xét giữ lại hay cần xử lý hoặc chuyển cấp. Tiêu chí cần gắn với khẩu vị, tolerance, limits, mục tiêu, nghĩa vụ và bối cảnh; kết hợp đánh giá định tính, định lượng, điều kiện bắt buộc và bằng chứng về kiểm soát.

Một quyết định acceptance hợp lệ cần đúng thẩm quyền, có lý do, phạm vi, điều kiện, thời hạn, owner và kế hoạch giám sát. Rủi ro vượt giới hạn hoặc vi phạm nghĩa vụ không thể được hợp thức hóa chỉ bằng một chữ ký. Khi điều kiện thay đổi, có sự cố hoặc đến ngày hết hạn, tổ chức phải đánh giá lại, tiếp tục treatment hoặc đóng quyết định. Cách làm này giúp việc chấp nhận rủi ro minh bạch, nhất quán và có thể giải trình.
