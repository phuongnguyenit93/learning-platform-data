# Risk exception là gì

Trong quản trị an toàn thông tin, tổ chức thường ban hành chính sách, tiêu chuẩn và kiểm soát để bảo vệ dữ liệu, hệ thống và hoạt động. Tuy nhiên, đôi khi một đơn vị không thể đáp ứng đầy đủ một yêu cầu trong thời gian hoặc điều kiện hiện tại. Hệ thống cũ có thể không hỗ trợ cơ chế xác thực mới; một dự án khẩn cấp có thể cần thời gian chuyển đổi; hoặc nhà cung cấp chưa thể hoàn thành một biện pháp theo đúng mốc kế hoạch. Nếu vẫn tiếp tục hoạt động, tổ chức cần hiểu rõ khoảng lệch, đánh giá rủi ro và quyết định có cho phép ngoại lệ hay không.

**Risk exception (ngoại lệ rủi ro)** là một quyết định quản trị có kiểm soát, cho phép một phạm vi xác định tạm thời hoặc có điều kiện không đáp ứng một yêu cầu nội bộ về rủi ro, an toàn thông tin hoặc kiểm soát, sau khi đã đánh giá tác động, xác định biện pháp bù đắp, chỉ định người chịu trách nhiệm và được cấp có thẩm quyền phê duyệt. Ngoại lệ cần có lý do, phạm vi, thời hạn hoặc điều kiện kết thúc, cơ chế giám sát và hồ sơ bằng chứng.

Risk exception không có nghĩa rủi ro đã biến mất hoặc yêu cầu được miễn vĩnh viễn. Nó ghi nhận rằng tổ chức nhận biết một khoảng lệch, hiểu rủi ro còn lại và cho phép tiếp tục trong giới hạn được phê duyệt. Khi hết hạn, thay đổi điều kiện hoặc biện pháp bù đắp không còn hiệu lực, ngoại lệ phải được xem xét lại, đóng hoặc chuyển cấp.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Quản lý risk exception giúp xử lý minh bạch những trường hợp chưa thể đáp ứng yêu cầu, bảo đảm quyết định gắn với rủi ro, trách nhiệm và bằng chứng; đồng thời ngăn ngoại lệ tạm thời trở thành lỗ hổng lâu dài trong hệ thống quản trị.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích risk exception và mục đích của quy trình quản lý ngoại lệ.
- Phân biệt risk exception với risk acceptance, policy waiver, control deviation, issue và risk treatment.
- Xác định trường hợp có thể xem xét ngoại lệ và trường hợp không được miễn trừ.
- Chuẩn bị yêu cầu ngoại lệ với phạm vi, lý do, rủi ro, biện pháp bù đắp và kế hoạch khắc phục.
- Xác định vai trò, cấp phê duyệt, thời hạn, điều kiện và cơ chế giám sát.
- Theo dõi ngoại lệ đang hiệu lực, sắp hết hạn, quá hạn hoặc cần thu hồi.
- Đánh giá rủi ro còn lại và ghi nhận bằng chứng trong risk register hoặc exception register.

## 1. Risk exception là gì?

Risk exception là một cơ chế quản trị để xử lý trường hợp một hoạt động, hệ thống, dự án hoặc đơn vị chưa thể đáp ứng một yêu cầu đã được tổ chức ban hành. Yêu cầu đó có thể nằm trong chính sách an toàn thông tin, tiêu chuẩn kỹ thuật, baseline cấu hình, quy trình quản lý, quy tắc phân loại dữ liệu hoặc tiêu chí kiểm soát nội bộ.

Ví dụ:

- Một ứng dụng cũ chưa hỗ trợ xác thực đa yếu tố (MFA), trong khi chính sách yêu cầu MFA cho mọi tài khoản truy cập từ xa.
- Một thiết bị công nghiệp không thể nâng cấp ngay vì nhà sản xuất chỉ chứng nhận phiên bản phần mềm hiện tại; tổ chức cần duy trì thiết bị trong giai đoạn chuyển đổi.
- Một dự án cần kết nối thử nghiệm với dữ liệu thực trong thời gian ngắn, trong khi tiêu chuẩn thông thường yêu cầu chỉ sử dụng dữ liệu giả lập.
- Một nhà cung cấp chưa hoàn thành một kiểm soát theo hợp đồng trong thời hạn đã thống nhất, và đơn vị nghiệp vụ đề xuất tiếp tục dịch vụ trong khi có biện pháp bù đắp.

Trong mỗi trường hợp, tổ chức cần xác định chính xác yêu cầu nào chưa được đáp ứng, tài sản và hoạt động nào bị ảnh hưởng, vì sao chưa thể tuân thủ, hậu quả có thể xảy ra và ai có quyền cho phép tiếp tục.

### Các thành phần của một ngoại lệ hợp lệ

Một risk exception có thể được xem là đầy đủ khi có:

1. **Yêu cầu được ngoại lệ:** chính sách, tiêu chuẩn, kiểm soát hoặc điều khoản nội bộ cụ thể.
2. **Phạm vi rõ ràng:** hệ thống, tài sản, dữ liệu, đơn vị, người dùng, địa điểm và hoạt động được áp dụng.
3. **Lý do và thời điểm:** nguyên nhân chưa thể đáp ứng yêu cầu và thời gian cần ngoại lệ.
4. **Đánh giá rủi ro:** kịch bản, khả năng xảy ra, tác động, kiểm soát hiện có và rủi ro còn lại.
5. **Biện pháp bù đắp:** các kiểm soát bổ sung hoặc giới hạn hoạt động để giảm rủi ro trong thời gian ngoại lệ.
6. **Người chịu trách nhiệm:** risk owner, người yêu cầu, người thực hiện biện pháp và người giám sát.
7. **Phê duyệt:** cấp có thẩm quyền chấp thuận ngoại lệ và rủi ro còn lại.
8. **Thời hạn và điều kiện:** ngày bắt đầu, ngày hết hạn, trigger rà soát và tiêu chí đóng.
9. **Bằng chứng:** căn cứ, quyết định, kiểm soát bù đắp, kết quả giám sát và lịch sử thay đổi.

Thiếu một trong các thành phần quan trọng này có thể khiến ngoại lệ không thể kiểm soát hoặc không thể giải trình.

## 2. Vì sao cần quản lý risk exception?

### Xử lý thực tế các khoảng lệch

Trong môi trường công nghệ và kinh doanh, không phải mọi yêu cầu đều có thể được triển khai đồng thời. Hệ thống cũ, phụ thuộc nhà cung cấp, giới hạn ngân sách, yêu cầu vận hành liên tục hoặc thời gian chuyển đổi có thể tạo ra khoảng lệch tạm thời. Quy trình ngoại lệ giúp tổ chức xem xét những tình huống này một cách có cấu trúc.

### Duy trì hoạt động trong giới hạn kiểm soát

Một ngoại lệ được đánh giá và phê duyệt có thể cho phép hoạt động tiếp tục trong phạm vi hạn chế, đồng thời áp dụng biện pháp bù đắp và theo dõi. Điều này giúp cân bằng nhu cầu kinh doanh với nghĩa vụ bảo vệ thông tin.

### Làm rõ trách nhiệm và thẩm quyền

Quy trình buộc người yêu cầu nêu rõ lý do, risk owner chịu trách nhiệm quản lý và người phê duyệt chịu trách nhiệm về quyết định trong thẩm quyền. Ngoại lệ không còn là một thỏa thuận miệng hoặc sự chấp thuận ngầm của nhóm kỹ thuật.

### Ngăn ngoại lệ trở thành thông lệ không kiểm soát

Nếu không có thời hạn và cơ chế rà soát, một ngoại lệ được cấp cho vài tuần có thể tồn tại nhiều năm. Exception register giúp phát hiện ngoại lệ kéo dài, trùng lặp, quá hạn hoặc có xu hướng tập trung ở một đơn vị hay nền tảng.

### Hỗ trợ kiểm toán và cải tiến

Hồ sơ ngoại lệ cho biết tổ chức nhận diện khoảng lệch như thế nào, ai đã quyết định, kiểm soát bù đắp có hoạt động không và kế hoạch khắc phục có tiến triển không. Dữ liệu tổng hợp cũng giúp phát hiện yêu cầu nội bộ khó thực hiện, kiến trúc lỗi thời hoặc nhu cầu đầu tư kiểm soát chung.

## 3. Phân biệt risk exception với các khái niệm liên quan

Các khái niệm có liên quan nhưng không thể dùng thay thế cho nhau. Tổ chức cần định nghĩa chúng trong chính sách quản trị để tránh nhầm lẫn giữa việc cho phép sai lệch, chấp nhận rủi ro và hoàn thành xử lý.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk exception | Cho phép một phạm vi xác định tạm thời hoặc có điều kiện lệch khỏi yêu cầu nội bộ sau khi đánh giá và phê duyệt | Ứng dụng cũ được miễn MFA trong 60 ngày với kiểm soát bù đắp và kế hoạch thay thế |
| Risk acceptance | Quyết định có thẩm quyền giữ lại rủi ro còn lại đã được đánh giá | Lãnh đạo chấp nhận rủi ro còn lại ở mức thấp trong một thời hạn xác định |
| Policy waiver | Miễn hoặc cho phép không áp dụng một điều khoản chính sách theo cơ chế được quy định | Cấp có thẩm quyền cho phép một đơn vị không áp dụng một yêu cầu nội bộ cụ thể |
| Control deviation | Sai lệch so với thiết kế hoặc cách vận hành kiểm soát | Kiểm soát rà soát quyền được thực hiện hàng quý thay vì hàng tháng |
| Issue / finding | Vấn đề hoặc phát hiện đã tồn tại cần được xử lý | Báo cáo kiểm tra xác định một máy chủ chưa được vá |
| Risk treatment | Lựa chọn và triển khai cách xử lý rủi ro | Giảm thiểu bằng phân vùng mạng, thay đổi hệ thống hoặc dừng hoạt động |
| Compensating control | Kiểm soát thay thế hoặc bổ sung để giảm rủi ro khi kiểm soát chuẩn chưa thể áp dụng | Giới hạn truy cập qua jump server, giám sát phiên và phê duyệt theo từng lần |

### Risk exception và risk acceptance

Risk exception là hồ sơ cho phép một khoảng lệch so với yêu cầu cụ thể. Risk acceptance là quyết định chấp nhận mức rủi ro còn lại. Một ngoại lệ thường cần có quyết định chấp nhận rủi ro đi kèm, nhưng hai việc có bản chất khác nhau: phê duyệt ngoại lệ xác định điều gì được phép lệch và trong phạm vi nào; chấp nhận rủi ro xác định ai có quyền đồng ý tiếp tục chịu hậu quả có thể xảy ra.

Một số tổ chức gộp hai quyết định trong cùng một biểu mẫu hoặc workflow. Dù vậy, hồ sơ vẫn nên ghi rõ người phê duyệt ngoại lệ và người có thẩm quyền chấp nhận rủi ro nếu hai quyền hạn khác nhau.

### Risk exception và policy waiver

Policy waiver thường tập trung vào việc miễn hoặc không áp dụng một điều khoản chính sách. Risk exception có thể bao gồm nhiều loại yêu cầu hơn, chẳng hạn tiêu chuẩn kỹ thuật, baseline hoặc kiểm soát cụ thể. Một waiver có thể là một dạng ngoại lệ trong quy trình tổng thể của tổ chức.

### Risk exception và issue

Issue là tình trạng không phù hợp đã tồn tại, còn exception là quyết định có kiểm soát về việc cho phép tiếp tục trong một khoảng lệch. Phát hiện một kiểm soát không hoạt động không tự động tạo ra ngoại lệ. Nếu đơn vị muốn tiếp tục hoạt động trong khi chưa khắc phục, cần yêu cầu và phê duyệt ngoại lệ theo quy trình.

### Risk exception và compensating control

Compensating control là biện pháp bù đắp rủi ro; nó không phải quyết định ngoại lệ. Có biện pháp bù đắp không có nghĩa ngoại lệ đã được phê duyệt. Ngược lại, một ngoại lệ được phê duyệt nhưng không có biện pháp bù đắp phù hợp có thể vẫn tạo mức rủi ro không thể chấp nhận.

## 4. Trường hợp có thể xem xét và giới hạn không được miễn trừ

### Trường hợp có thể xem xét

Tổ chức có thể xem xét ngoại lệ khi có lý do hợp lệ, phạm vi xác định, rủi ro có thể đánh giá và có phương án kiểm soát hoặc kế hoạch khắc phục khả thi. Một số tình huống thường gặp:

- Hệ thống cũ cần thời gian thay thế hoặc nâng cấp.
- Thiết bị chuyên dụng có giới hạn tương thích hoặc chứng nhận.
- Nhà cung cấp cần thời gian hoàn thành một kiểm soát theo kế hoạch đã thống nhất.
- Hoạt động khẩn cấp cần một quy trình tạm thời để duy trì dịch vụ.
- Một yêu cầu nội bộ chưa phù hợp với kiến trúc hoặc đặc thù hoạt động nhưng có phương án thay thế được kiểm chứng.
- Một thử nghiệm có phạm vi giới hạn, thời gian ngắn và biện pháp bảo vệ rõ ràng.

### Trường hợp cần từ chối hoặc chuyển cấp

Không phải mọi yêu cầu đều có thể được miễn. Cần từ chối hoặc chuyển cấp khi:

- Yêu cầu liên quan đến nghĩa vụ pháp lý, giấy phép hoặc điều kiện bắt buộc mà tổ chức không có quyền miễn trừ.
- Ngoại lệ làm phát sinh nguy cơ nghiêm trọng đối với tính mạng, sức khỏe hoặc an toàn vật lý và chưa có đánh giá, phê duyệt chuyên môn phù hợp.
- Rủi ro vượt khẩu vị hoặc giới hạn mà cấp phê duyệt dự kiến không có thẩm quyền chấp nhận.
- Người yêu cầu không thể xác định phạm vi, tài sản, lý do hoặc người chịu trách nhiệm.
- Không có biện pháp bù đắp khả thi và không thể giới hạn hoạt động.
- Ngoại lệ được yêu cầu để né tránh một phát hiện, che giấu vi phạm hoặc trì hoãn không có kế hoạch khắc phục.
- Không thể giám sát, thu hồi hoặc kết thúc ngoại lệ khi điều kiện thay đổi.

### Không dùng ngoại lệ nội bộ để miễn nghĩa vụ bên ngoài

Một tổ chức không thể dùng quy trình ngoại lệ nội bộ để tự miễn nghĩa vụ theo pháp luật, giấy phép, hợp đồng hoặc yêu cầu của cơ quan có thẩm quyền. Nếu yêu cầu có thể thuộc phạm vi bắt buộc, cần pháp chế hoặc chức năng tuân thủ xác minh trước khi trình quyết định. Khi không có cơ sở hợp lệ để miễn, hoạt động cần được điều chỉnh hoặc dừng cho đến khi đáp ứng yêu cầu.

## 5. Phân loại ngoại lệ và xác định phạm vi

Phân loại giúp xác định tuyến phê duyệt, mức độ kiểm tra và thời hạn phù hợp. Tên nhóm cần được tổ chức định nghĩa; ví dụ dưới đây chỉ mang tính tham khảo.

| Nhóm ngoại lệ | Ví dụ | Nội dung cần làm rõ |
|---|---|---|
| Ngoại lệ chính sách | Chưa đáp ứng một điều khoản trong chính sách quản lý truy cập | Điều khoản, lý do, phạm vi và cấp có quyền miễn |
| Ngoại lệ tiêu chuẩn kỹ thuật | Hệ điều hành hoặc giao thức chưa đáp ứng baseline | Thành phần kỹ thuật, mức phơi nhiễm và phương án thay thế |
| Ngoại lệ kiểm soát | Một kiểm soát chưa thể thực hiện đúng thiết kế hoặc tần suất | Mục tiêu kiểm soát, khoảng trống và biện pháp bù đắp |
| Ngoại lệ dữ liệu | Dữ liệu được xử lý hoặc lưu giữ khác yêu cầu nội bộ | Loại dữ liệu, mục đích, chủ thể, nơi xử lý và thời hạn |
| Ngoại lệ nhà cung cấp | Nhà cung cấp chưa đáp ứng một yêu cầu bảo mật | Điều khoản, dịch vụ, dữ liệu, quyền truy cập và trách nhiệm |
| Ngoại lệ vận hành khẩn cấp | Quy trình chuẩn không thể áp dụng trong tình huống khẩn cấp | Điều kiện kích hoạt, người cho phép, thời hạn và hậu kiểm |
| Ngoại lệ dự án | Một yêu cầu chưa thể hoàn thành trước mốc triển khai | Phạm vi phát hành, điều kiện go/no-go và kế hoạch khắc phục |

### Phạm vi cần cụ thể

Ngoại lệ nên xác định tối thiểu:

- Tổ chức, đơn vị, pháp nhân hoặc địa điểm áp dụng.
- Hệ thống, ứng dụng, thiết bị, dữ liệu và môi trường liên quan.
- Nhóm người dùng, tài khoản, vai trò hoặc nhà cung cấp được phép.
- Yêu cầu cụ thể đang được ngoại lệ.
- Hoạt động được phép và hoạt động bị cấm trong thời gian ngoại lệ.
- Ngày bắt đầu, ngày hết hạn và điều kiện kết thúc sớm.

Không nên ghi phạm vi kiểu “toàn bộ hệ thống kế thừa” nếu không có danh sách hệ thống, phiên bản và owner. Phạm vi quá rộng làm cho việc giám sát và thu hồi trở nên khó khăn.

### Một yêu cầu, nhiều tài sản

Nếu cùng một yêu cầu áp dụng cho nhiều hệ thống, có thể dùng một hồ sơ tổng thể nhưng phải liệt kê từng tài sản, owner, mức phơi nhiễm và biện pháp bù đắp. Nếu rủi ro hoặc điều kiện vận hành khác nhau đáng kể, nên tách thành các ngoại lệ riêng để phê duyệt phù hợp.

## 6. Đánh giá rủi ro trước khi cấp ngoại lệ

Ngoại lệ phải dựa trên đánh giá rủi ro của kịch bản cụ thể. Không nên chỉ ghi “không thể thực hiện vì lý do kỹ thuật” rồi yêu cầu phê duyệt.

### Xác định tài sản và mục tiêu

Ghi rõ dữ liệu, hệ thống, quy trình, dịch vụ, khách hàng và nghĩa vụ có thể bị ảnh hưởng. Xác định owner của tài sản và risk owner. Làm rõ lý do yêu cầu gốc được ban hành và rủi ro mà yêu cầu đó nhằm kiểm soát.

### Xây dựng risk statement

Mô tả nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Ví dụ:

> Do ứng dụng cũ chưa hỗ trợ MFA và vẫn cho phép truy cập từ xa, tài khoản có thể bị chiếm quyền thông qua thông tin xác thực bị lộ, dẫn đến truy cập trái phép dữ liệu khách hàng và thay đổi giao dịch.

Tuyên bố phải phản ánh đúng phạm vi và không được phóng đại hoặc giảm nhẹ hậu quả để tăng khả năng được phê duyệt.

### Đánh giá khả năng xảy ra và tác động

Sử dụng phương pháp đánh giá của tổ chức, xem xét mức phơi nhiễm, threat, vulnerability, lịch sử sự cố, số lượng người dùng, loại dữ liệu, mức đặc quyền, khả năng phát hiện và thời gian tồn tại của ngoại lệ. Đánh giá tác động trên các chiều phù hợp: tài chính, vận hành, khách hàng, quyền riêng tư, tuân thủ, uy tín và an toàn.

### Xem xét kiểm soát hiện có

Ghi nhận kiểm soát chuẩn nào không thể áp dụng, kiểm soát nào vẫn hoạt động và bằng chứng về hiệu lực. Không nên coi một chính sách hoặc cấu hình trên giấy là bằng chứng kiểm soát vận hành.

### Đánh giá rủi ro vốn có và còn lại

Rủi ro vốn có phản ánh kịch bản trước khi xét đến kiểm soát. Rủi ro còn lại phản ánh mức rủi ro sau khi tính đến kiểm soát hiện có và biện pháp bù đắp được đề xuất hoặc triển khai. Nếu biện pháp bù đắp chưa được triển khai, cần đánh giá riêng trạng thái hiện tại và trạng thái dự kiến; không trình bày biện pháp tương lai như thể đã hoạt động.

### Xem xét tác động tích lũy

Một ngoại lệ riêng lẻ có thể có mức rủi ro vừa phải, nhưng nhiều ngoại lệ cùng tồn tại trên một nền tảng, một nhóm người dùng hoặc một nhà cung cấp có thể tạo ra mức phơi nhiễm lớn. Cần kiểm tra ngoại lệ liên quan và nguyên nhân chung trước khi phê duyệt.

## 7. Biện pháp bù đắp và điều kiện kiểm soát

Biện pháp bù đắp (compensating controls) nhằm giảm khả năng xảy ra hoặc tác động của kịch bản trong thời gian yêu cầu chuẩn chưa được đáp ứng. Chúng phải phù hợp với rủi ro và có thể kiểm tra.

### Nguyên tắc thiết kế

- Nhắm trực tiếp vào kịch bản và mục tiêu kiểm soát bị thiếu.
- Có phạm vi bao phủ tương ứng với hệ thống, dữ liệu và người dùng ngoại lệ.
- Có owner, người vận hành, tần suất và tiêu chí đạt.
- Có bằng chứng để xác minh việc thực hiện và kết quả.
- Có thể duy trì trong suốt thời gian ngoại lệ.
- Không tạo ra một rủi ro mới lớn hơn hoặc chuyển rủi ro sang một thành phần không được quản lý.
- Được kiểm tra trước khi dựa vào chúng để kết luận rủi ro còn lại.

### Ví dụ biện pháp bù đắp

| Yêu cầu chuẩn chưa đáp ứng | Biện pháp bù đắp có thể xem xét | Bằng chứng cần có |
|---|---|---|
| Chưa hỗ trợ MFA | Chỉ cho phép truy cập qua jump server có MFA; giới hạn IP và thiết bị; giám sát phiên | Cấu hình gateway, danh sách truy cập, nhật ký phiên và kết quả rà soát |
| Chưa vá được hệ thống cũ | Cô lập mạng, tắt dịch vụ không cần thiết, giới hạn luồng, giám sát bất thường | Sơ đồ phân vùng, cấu hình firewall, kết quả quét và cảnh báo |
| Chưa đáp ứng tần suất rà soát quyền | Rà soát theo sự kiện và kiểm tra mẫu thường xuyên hơn ở nhóm quyền trọng yếu | Danh sách quyền, phê duyệt và biên bản rà soát |
| Nhà cung cấp chưa hoàn thành kiểm soát | Giới hạn dữ liệu chia sẻ, giảm quyền hỗ trợ, giám sát truy cập và yêu cầu báo cáo tiến độ | Hợp đồng, danh sách dữ liệu, nhật ký và báo cáo nhà cung cấp |
| Chưa thể dùng dữ liệu giả lập trong thử nghiệm | Giảm tập dữ liệu, che/mã hóa định danh, giới hạn người dùng và môi trường, xóa sau thử nghiệm | Phê duyệt dữ liệu, kết quả masking, danh sách truy cập và xác nhận xóa |
| Chưa có tự động hóa thu hồi quyền | Tạo tác vụ thủ công có thời hạn, đối chiếu độc lập và báo cáo ngoại lệ | Phiếu yêu cầu, danh sách đối chiếu, bằng chứng thu hồi và kiểm tra |

Các ví dụ cần được điều chỉnh theo kiến trúc và rủi ro thực tế. Không có một biện pháp bù đắp nào phù hợp cho mọi hệ thống.

### Không nhầm biện pháp bù đắp với kế hoạch khắc phục

Biện pháp bù đắp giảm rủi ro trong thời gian ngoại lệ. Kế hoạch khắc phục nhằm đưa hoạt động trở lại đáp ứng yêu cầu chuẩn, chẳng hạn nâng cấp ứng dụng, thay thiết bị hoặc hoàn tất tích hợp. Hai phần cần được theo dõi riêng. Nếu chỉ có biện pháp bù đắp mà không có lộ trình kết thúc, ngoại lệ có thể kéo dài vô thời hạn.

### Kiểm tra tính hiệu quả

Trước khi phê duyệt, cần xác định ai kiểm tra biện pháp bù đắp, bằng cách nào và khi nào. Với biện pháp có thể kiểm thử, cần thực hiện kiểm tra hoặc thử nghiệm phù hợp. Nếu chưa thể kiểm chứng, phải ghi rõ giới hạn và cân nhắc điều kiện chặt hơn hoặc từ chối ngoại lệ.

## 8. Quy trình yêu cầu và phê duyệt risk exception

Quy trình nên thống nhất để mọi đơn vị cung cấp thông tin tương đương và quyết định được lưu vết.

### Bước 1: Xác định yêu cầu không thể đáp ứng

Người yêu cầu chỉ rõ điều khoản, tiêu chuẩn hoặc kiểm soát cần ngoại lệ. Ghi bằng chứng cho thấy yêu cầu chưa thể đáp ứng và vì sao các phương án tuân thủ thông thường chưa khả thi.

### Bước 2: Xác định phạm vi và thời gian

Liệt kê tài sản, hệ thống, dữ liệu, người dùng, nhà cung cấp, địa điểm và hoạt động. Đề xuất thời gian ngoại lệ tối thiểu cần thiết, ngày bắt đầu, ngày hết hạn và điều kiện kết thúc sớm.

### Bước 3: Viết risk statement và đánh giá rủi ro

Mô tả nguyên nhân, sự kiện, hậu quả; đánh giá khả năng xảy ra, tác động, kiểm soát hiện có và rủi ro còn lại. Ghi giả định, nguồn dữ liệu và mức độ không chắc chắn.

### Bước 4: Xem xét phương án thay thế

Đánh giá liệu có thể đáp ứng yêu cầu theo cách khác, thu hẹp phạm vi, dừng chức năng, thay hệ thống hoặc chọn nhà cung cấp khác không. Ngoại lệ chỉ nên được xem xét khi có lý do rõ ràng cho việc không chọn phương án tuân thủ hoàn toàn.

### Bước 5: Đề xuất biện pháp bù đắp

Xác định kiểm soát bổ sung, owner, tần suất, tiêu chí, bằng chứng và cách xử lý khi kiểm soát thất bại. Xác định cả kế hoạch khắc phục dài hạn và mốc chuyển đổi.

### Bước 6: Tham vấn các bên liên quan

Tham vấn risk owner, asset owner, system owner, an toàn thông tin, IT, pháp chế, quyền riêng tư, tuân thủ, vận hành và nhà cung cấp theo phạm vi. Xác minh yêu cầu có thuộc nghĩa vụ bắt buộc hay không.

### Bước 7: Xác định cấp phê duyệt

Đối chiếu mức rủi ro, loại dữ liệu, mức độ trọng yếu, thời hạn và phạm vi với ma trận ủy quyền. Ngoại lệ rủi ro cao hoặc vượt khẩu vị phải được chuyển lên cấp cao hơn. Người phê duyệt cần có quyền cho phép sai lệch và chấp nhận rủi ro tương ứng.

### Bước 8: Phê duyệt có điều kiện

Quyết định cần ghi rõ chấp thuận, từ chối hoặc yêu cầu bổ sung; phạm vi, thời hạn, điều kiện, biện pháp bù đắp, kế hoạch khắc phục, người chịu trách nhiệm và trigger thu hồi. Việc nộp yêu cầu không có nghĩa ngoại lệ đã có hiệu lực.

### Bước 9: Triển khai và xác minh

Action owner triển khai biện pháp bù đắp và kế hoạch đã phê duyệt. Người xác minh kiểm tra bằng chứng trước khi ngoại lệ được đánh dấu có hiệu lực nếu quy trình yêu cầu điều kiện tiên quyết.

### Bước 10: Theo dõi, gia hạn, đóng hoặc thu hồi

Theo dõi rủi ro và điều kiện ngoại lệ trong suốt thời gian hiệu lực. Trước ngày hết hạn, đánh giá lại và quyết định khắc phục, gia hạn có căn cứ, thay đổi phạm vi hoặc thu hồi. Khi yêu cầu chuẩn đã được đáp ứng và kiểm tra đạt, đóng ngoại lệ bằng bằng chứng.

## 9. Thẩm quyền phê duyệt và phân định trách nhiệm

Không phải mọi quản lý đều có quyền phê duyệt mọi ngoại lệ. Cấp phê duyệt nên dựa trên mức độ rủi ro, phạm vi ảnh hưởng, loại dữ liệu, nghĩa vụ và mức vượt khẩu vị.

### Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Requester – Người yêu cầu | Mô tả nhu cầu, yêu cầu bị lệch, phạm vi, lý do và thông tin hỗ trợ |
| Risk owner | Chịu trách nhiệm quản lý kịch bản rủi ro, đề xuất phương án và theo dõi rủi ro còn lại |
| Asset / Information / Data owner | Xác nhận giá trị tài sản, mục đích, phân loại và tác động nghiệp vụ |
| System / Process owner | Xác nhận điều kiện vận hành, phụ thuộc, khả năng thay thế và phương án kỹ thuật/nghiệp vụ |
| Action owner | Thực hiện biện pháp bù đắp và kế hoạch khắc phục |
| Control owner | Duy trì và giám sát kiểm soát hiện có hoặc kiểm soát bù đắp sau triển khai |
| Information security / Risk | Hướng dẫn phương pháp, rà soát kịch bản, đánh giá và theo dõi danh mục ngoại lệ |
| Legal / Privacy / Compliance | Xác minh nghĩa vụ bắt buộc, hợp đồng, quyền riêng tư và yêu cầu tuân thủ |
| Approver – Người phê duyệt | Quyết định trong phạm vi ủy quyền, chấp thuận điều kiện hoặc từ chối ngoại lệ |
| Assurance / Internal audit | Đánh giá độc lập quy trình và bằng chứng theo kế hoạch; không thay thế trách nhiệm quản lý |

### Nguyên tắc phê duyệt

- Người yêu cầu không tự phê duyệt ngoại lệ của chính mình nếu chính sách yêu cầu độc lập.
- Risk owner cần được xác định trước khi trình phê duyệt.
- Người phê duyệt phải có thẩm quyền đối với mức rủi ro và phạm vi được đề xuất.
- Rủi ro vượt khẩu vị, tác động nghiêm trọng hoặc ảnh hưởng nhiều đơn vị cần được chuyển cấp.
- Ngoại lệ liên quan nghĩa vụ pháp lý phải có ý kiến của chức năng có trách nhiệm và không thể được miễn bằng phê duyệt nội bộ nếu pháp luật không cho phép.
- Việc triển khai biện pháp bù đắp phải có owner và người xác minh phù hợp.

### Ví dụ ma trận phê duyệt minh họa

| Mức ngoại lệ | Ví dụ tiêu chí | Tuyến phê duyệt tham khảo |
|---|---|---|
| Thấp | Phạm vi nhỏ, thời hạn ngắn, không liên quan dữ liệu nhạy cảm hoặc dịch vụ trọng yếu | Quản lý có thẩm quyền của đơn vị cùng risk function theo quy định |
| Trung bình | Ảnh hưởng một hệ thống hoặc quy trình quan trọng, có biện pháp bù đắp kiểm chứng được | Lãnh đạo đơn vị sở hữu dịch vụ và cấp quản trị rủi ro được ủy quyền |
| Cao | Dữ liệu nhạy cảm, quyền đặc quyền, nhà cung cấp trọng yếu hoặc rủi ro gần/vượt ngưỡng | Cấp lãnh đạo cao hơn hoặc ủy ban rủi ro theo điều lệ |
| Rất cao / vượt khẩu vị | Có thể gây hậu quả nghiêm trọng hoặc vượt ngưỡng chấp nhận | Cấp có thẩm quyền cao nhất theo chính sách; có thể phải từ chối nếu không được phép |

Đây chỉ là mô hình tham khảo. Tổ chức cần quy định ngưỡng và cấp phê duyệt cụ thể trong ma trận ủy quyền. Không được dùng bảng ví dụ này thay cho thẩm quyền thực tế.

## 10. Thời hạn, gia hạn và điều kiện kết thúc

Ngoại lệ cần có thời hạn hoặc điều kiện kết thúc rõ ràng. Thời hạn không nên được đặt tùy tiện hoặc tự động gia hạn chỉ vì công việc khắc phục chưa hoàn thành.

### Đặt thời hạn phù hợp

Thời hạn nên là khoảng ngắn nhất cần thiết để thực hiện phương án khắc phục hoặc chuyển đổi. Cần tính đến chu kỳ phát hành, thời gian mua sắm, lịch bảo trì, phụ thuộc nhà cung cấp và thời gian kiểm thử. Ngoại lệ càng dài thì mức phơi nhiễm tích lũy càng lớn và cần giám sát phù hợp.

### Gia hạn phải được xem như quyết định mới

Yêu cầu gia hạn cần có:

- Lý do chưa thể đóng ngoại lệ đúng hạn.
- Trạng thái kế hoạch khắc phục và nguyên nhân chậm.
- Đánh giá lại rủi ro và điều kiện môi trường hiện tại.
- Bằng chứng biện pháp bù đắp vẫn hoạt động.
- Phạm vi và thời hạn gia hạn đề xuất.
- Phương án bổ sung nếu mức rủi ro đã tăng.
- Phê duyệt lại theo thẩm quyền.

Không nên gia hạn chỉ bằng cách thay ngày hết hạn trong hệ thống. Gia hạn liên tiếp là tín hiệu cần xem xét nguyên nhân gốc, nguồn lực, kiến trúc hoặc quyết định dừng hoạt động.

### Trigger xem xét lại sớm

Ngoại lệ cần được rà soát trước ngày hết hạn nếu:

- Xuất hiện lỗ hổng mới hoặc mối đe dọa tăng đáng kể.
- Có sự cố hoặc near miss liên quan.
- Phạm vi, dữ liệu, người dùng hoặc kết nối thay đổi.
- Biện pháp bù đắp không hoạt động hoặc mất bằng chứng.
- Nhà cung cấp, chủ sở hữu hoặc kiến trúc thay đổi.
- Có yêu cầu pháp lý, hợp đồng hoặc chính sách mới.
- Rủi ro vượt khẩu vị hoặc tác động thực tế nghiêm trọng hơn đánh giá ban đầu.

### Điều kiện đóng

Ngoại lệ có thể được đóng khi yêu cầu chuẩn đã được đáp ứng và xác minh; hoạt động được dừng; phạm vi được chuyển sang một phương án khác đã phê duyệt; hoặc ngoại lệ được thay thế bằng hồ sơ mới theo quy trình. Cần ghi kết quả, ngày đóng, người xác minh và bằng chứng.

### Thu hồi ngoại lệ

Người có thẩm quyền có thể thu hồi ngoại lệ trước ngày hết hạn nếu điều kiện phê duyệt bị vi phạm, biện pháp bù đắp thất bại, xuất hiện rủi ro không thể chấp nhận hoặc có yêu cầu bắt buộc. Kế hoạch thu hồi cần xác định dừng hoạt động, giới hạn truy cập hoặc biện pháp khẩn cấp để bảo vệ tổ chức.

## 11. Exception register – Sổ đăng ký ngoại lệ

Tổ chức nên duy trì một danh mục tập trung để theo dõi tất cả ngoại lệ được yêu cầu, đang xem xét, được phê duyệt, bị từ chối, hết hạn hoặc đã đóng. Danh mục có thể nằm trong hệ thống GRC hoặc công cụ quản lý rủi ro.

### Trường thông tin cần có

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Tiêu đề | Tên ngắn mô tả khoảng lệch |
| Yêu cầu gốc | Chính sách, tiêu chuẩn, điều khoản hoặc kiểm soát liên quan |
| Lý do | Nguyên nhân cần ngoại lệ và phương án tuân thủ đã xem xét |
| Phạm vi | Tài sản, hệ thống, dữ liệu, đơn vị, người dùng và nhà cung cấp |
| Risk statement | Kịch bản nguyên nhân – sự kiện – hậu quả |
| Risk owner | Người chịu trách nhiệm quản lý rủi ro |
| Requester | Người/đơn vị yêu cầu |
| Approver | Người/cấp phê duyệt và căn cứ thẩm quyền |
| Risk rating | Đánh giá trước và sau biện pháp bù đắp |
| Compensating controls | Kiểm soát bù đắp, owner, tần suất và bằng chứng |
| Remediation plan | Hành động đưa hoạt động trở lại đáp ứng yêu cầu |
| Action owner | Người chịu trách nhiệm từng hành động |
| Start / Expiry date | Ngày hiệu lực và ngày hết hạn |
| Review date | Ngày rà soát định kỳ hoặc tiếp theo |
| Conditions | Điều kiện duy trì, giới hạn và trigger thu hồi |
| Status | Trạng thái xử lý ngoại lệ |
| Evidence | Hồ sơ yêu cầu, phê duyệt, giám sát và đóng ngoại lệ |

### Trạng thái ngoại lệ

Có thể định nghĩa các trạng thái như sau:

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang chuẩn bị yêu cầu, chưa gửi chính thức |
| Submitted | Đã gửi, chờ kiểm tra tính đầy đủ |
| Under review | Đang đánh giá rủi ro và tham vấn |
| Pending approval | Đã hoàn tất đánh giá, chờ cấp có thẩm quyền |
| Approved | Được phê duyệt theo phạm vi, thời hạn và điều kiện ghi nhận |
| Rejected | Bị từ chối; cần tuân thủ, thay đổi hoặc dừng hoạt động |
| Active | Đang có hiệu lực và được giám sát |
| Expiring | Sắp hết hạn, cần quyết định khắc phục hoặc gia hạn |
| Expired | Đã quá hạn; không được tiếp tục dựa vào phê duyệt cũ |
| Revoked | Bị thu hồi trước ngày hết hạn |
| Closed | Đã đáp ứng điều kiện đóng và có bằng chứng |

Tên trạng thái có thể khác theo công cụ. Điều quan trọng là định nghĩa rõ sự khác nhau giữa “đã phê duyệt”, “đang có hiệu lực” và “đã đóng”. Một ngoại lệ được phê duyệt nhưng chưa triển khai biện pháp tiên quyết có thể chưa được phép sử dụng.

### Báo cáo danh mục

Exception register nên hỗ trợ lọc theo risk owner, đơn vị, hệ thống, yêu cầu gốc, mức rủi ro, ngày hết hạn, thời gian tồn tại, nhà cung cấp và trạng thái. Lãnh đạo cần nhìn thấy ngoại lệ quá hạn, ngoại lệ rủi ro cao, gia hạn nhiều lần và các ngoại lệ có nguyên nhân chung.

## 12. Giám sát ngoại lệ đang hiệu lực

Phê duyệt là điểm bắt đầu của giám sát, không phải kết thúc. Risk owner và control owner cần theo dõi liệu điều kiện được phê duyệt còn đúng và biện pháp bù đắp có hoạt động hay không.

### Theo dõi kiểm soát bù đắp

Mỗi kiểm soát cần có owner, tần suất, tiêu chí, bằng chứng và cách xử lý khi thất bại. Ví dụ, nếu ngoại lệ MFA dựa trên jump server có MFA và giám sát phiên, cần kiểm tra rằng toàn bộ truy cập thực sự đi qua jump server, tài khoản không có đường truy cập thay thế và nhật ký được xem xét đúng tần suất.

### Rà soát phạm vi thực tế

Hệ thống, người dùng hoặc dữ liệu có thể tăng thêm trong khi ngoại lệ vẫn giữ phạm vi ban đầu. Cần đối chiếu định kỳ để bảo đảm không có tài sản mới tự động được đưa vào ngoại lệ. Mở rộng phạm vi phải được đánh giá và phê duyệt lại.

### Theo dõi kế hoạch khắc phục

Action owner cập nhật tiến độ, mốc, phụ thuộc và bằng chứng. Risk owner theo dõi ảnh hưởng của việc trễ hạn đến mức rủi ro và quyết định leo thang hoặc áp dụng biện pháp bổ sung.

### Cảnh báo sắp hết hạn và quá hạn

Hệ thống nên cảnh báo trước ngày hết hạn đủ lâu để hoàn tất rà soát. Khi ngoại lệ hết hạn mà chưa được gia hạn hợp lệ, cần xử lý theo chính sách: dừng hoạt động, áp dụng biện pháp khẩn cấp hoặc chuyển cấp quyết định. Không được coi im lặng hoặc không có phản hồi là tự động gia hạn.

### Theo dõi ngoại lệ tập trung

Nhiều ngoại lệ trên cùng một hệ thống hoặc cùng một kiểm soát có thể chỉ ra vấn đề kiến trúc hoặc chính sách. Cần phân tích theo xu hướng để quyết định đầu tư một giải pháp chung thay vì tiếp tục cấp ngoại lệ riêng lẻ.

## 13. Gia hạn, ngoại lệ quá hạn và xử lý vi phạm điều kiện

### Ngoại lệ sắp hết hạn

Trước khi hết hạn, risk owner và action owner cần xác định yêu cầu chuẩn đã được đáp ứng chưa, kế hoạch khắc phục còn khả thi không và rủi ro hiện tại có thay đổi không. Nếu cần gia hạn, phải có hồ sơ và phê duyệt mới trước ngày hết hạn.

### Ngoại lệ đã hết hạn

Ngoại lệ hết hạn không còn là căn cứ hợp lệ để tiếp tục lệch khỏi yêu cầu. Tổ chức cần kích hoạt quy trình xử lý quá hạn, thông báo risk owner và cấp quản lý, xác định biện pháp tạm thời hoặc dừng hoạt động theo thẩm quyền. Không nên sửa lùi ngày hoặc cập nhật ngày hết hạn mà không có phê duyệt.

### Biện pháp bù đắp thất bại

Nếu kiểm soát bù đắp không hoạt động, phải đánh giá lại rủi ro ngay. Tùy mức độ, có thể tăng giám sát, thu hẹp phạm vi, khóa truy cập, tạm dừng chức năng, thu hồi ngoại lệ hoặc chuyển cấp phê duyệt. Cần ghi lại thời điểm phát hiện, tác động và hành động ứng phó.

### Điều kiện phê duyệt bị vi phạm

Nếu đơn vị sử dụng ngoại lệ ngoài phạm vi, thêm người dùng, xử lý loại dữ liệu khác hoặc không thực hiện kiểm soát đã cam kết, đây có thể là vi phạm điều kiện. Risk owner cần đánh giá và báo cáo theo quy trình; không nên âm thầm điều chỉnh hồ sơ để hợp thức hóa việc đã xảy ra.

## 14. Rủi ro tích lũy và ngoại lệ lặp lại

Một ngoại lệ riêng lẻ có thể được kiểm soát, nhưng nhiều ngoại lệ cùng tồn tại có thể làm suy yếu tổng thể kiểm soát. Tổ chức cần đánh giá danh mục ở cấp hệ thống và doanh nghiệp.

### Ngoại lệ cùng tài sản

Một ứng dụng có thể đồng thời được miễn MFA, miễn mã hóa một trường dữ liệu và trì hoãn vá lỗi. Mỗi ngoại lệ riêng lẻ có thể đã được phê duyệt, nhưng kết hợp chúng có thể tạo đường tấn công mạnh hơn. Cần đánh giá tổng hợp và xác định liệu điều kiện ban đầu còn hợp lệ.

### Ngoại lệ cùng kiểm soát

Nếu nhiều đơn vị xin ngoại lệ cho cùng một kiểm soát, có thể tiêu chuẩn chưa phù hợp với kiến trúc hoặc thiếu năng lực triển khai. Cần xem xét giải pháp chung, điều chỉnh lộ trình hoặc làm rõ tiêu chuẩn, thay vì phê duyệt lặp lại mà không xử lý nguyên nhân gốc.

### Ngoại lệ kéo dài hoặc gia hạn liên tiếp

Gia hạn nhiều lần có thể cho thấy kế hoạch khắc phục thiếu nguồn lực, nhà cung cấp không đáp ứng, hệ thống không thể thay thế hoặc đơn vị chưa ưu tiên xử lý. Cần yêu cầu phân tích nguyên nhân, kế hoạch thực tế và cấp phê duyệt cao hơn nếu rủi ro tiếp tục tích lũy.

### Tập trung ngoại lệ theo đơn vị hoặc nhà cung cấp

Một đơn vị có nhiều ngoại lệ có thể thiếu năng lực quản trị hoặc đang vận hành hệ thống cũ. Một nhà cung cấp có nhiều ngoại lệ có thể tạo rủi ro tập trung. Báo cáo tổng hợp giúp lãnh đạo ưu tiên đầu tư và xem xét lại quan hệ dịch vụ.

## 15. Bằng chứng và khả năng kiểm toán

Hồ sơ ngoại lệ cần cho phép người rà soát độc lập hiểu yêu cầu nào bị lệch, ai yêu cầu, rủi ro được đánh giá ra sao, ai phê duyệt, điều kiện nào được áp dụng và ngoại lệ đã kết thúc như thế nào.

Các bằng chứng thường gồm:

- Bản yêu cầu ngoại lệ và lý do.
- Điều khoản chính sách, tiêu chuẩn hoặc kiểm soát liên quan.
- Danh sách tài sản, hệ thống, dữ liệu và người dùng thuộc phạm vi.
- Risk statement, đánh giá rủi ro, giả định và nguồn thông tin.
- Phân tích phương án tuân thủ, thay thế hoặc né tránh đã xem xét.
- Ý kiến của an toàn thông tin, pháp chế, quyền riêng tư, tuân thủ và owner liên quan.
- Quyết định phê duyệt, cấp phê duyệt, ngày và điều kiện.
- Bằng chứng triển khai và kiểm tra biện pháp bù đắp.
- Kế hoạch khắc phục, action owner, mốc và cập nhật tiến độ.
- Biên bản rà soát định kỳ, cảnh báo hết hạn và quyết định gia hạn.
- Bằng chứng thu hồi, đóng ngoại lệ hoặc xử lý khi quá hạn.

### Chất lượng bằng chứng

Bằng chứng nên có nguồn gốc, thời điểm, phạm vi, người thực hiện và kết quả. Ảnh chụp cấu hình không có định danh hệ thống hoặc thời gian có thể không đủ để chứng minh kiểm soát. Một email đồng ý chung chung có thể không cho biết người gửi có thẩm quyền hoặc điều kiện phê duyệt.

### Lưu lịch sử và không sửa dấu vết

Khi phạm vi, thời hạn, kiểm soát hoặc owner thay đổi, cần lưu phiên bản trước và quyết định mới. Không nên ghi đè nội dung cũ khiến tổ chức mất khả năng truy xuất vì sao ngoại lệ đã được phê duyệt hoặc gia hạn.

## 16. Chỉ số quản lý risk exception

Chỉ số giúp lãnh đạo đánh giá mức độ phụ thuộc vào ngoại lệ và hiệu quả của quy trình.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Khối lượng | Số ngoại lệ đang hiệu lực theo đơn vị, hệ thống, loại yêu cầu và mức rủi ro | Cho biết quy mô khoảng lệch đang được chấp thuận |
| Quá hạn | Số và tỷ lệ ngoại lệ hết hạn nhưng chưa đóng hoặc gia hạn hợp lệ | Phát hiện ngoại lệ không còn căn cứ |
| Thời gian tồn tại | Tuổi trung bình và phân bố thời gian của ngoại lệ đang mở | Nhận diện ngoại lệ kéo dài |
| Gia hạn | Tỷ lệ ngoại lệ được gia hạn và số lần gia hạn trung bình | Phát hiện vấn đề khắc phục hoặc tiêu chuẩn không phù hợp |
| Biện pháp bù đắp | Tỷ lệ kiểm soát bù đắp được thực hiện và xác minh đúng hạn | Đánh giá mức độ bảo vệ trong thời gian ngoại lệ |
| Kế hoạch khắc phục | Tỷ lệ hành động đúng hạn và số hành động quá hạn | Theo dõi khả năng đưa hệ thống về trạng thái tuân thủ |
| Chất lượng phê duyệt | Tỷ lệ hồ sơ có đủ đánh giá, thẩm quyền, phạm vi và điều kiện | Đánh giá chất lượng quản trị |
| Rủi ro tích lũy | Số tài sản có nhiều ngoại lệ hoặc nhiều ngoại lệ cùng kiểm soát | Nhận diện rủi ro tổng hợp |
| Kết quả đóng | Tỷ lệ ngoại lệ đóng bằng bằng chứng đáp ứng yêu cầu hoặc dừng hoạt động | Đánh giá hiệu quả kết thúc ngoại lệ |

Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, tần suất, owner và ngưỡng cảnh báo. Không nên chỉ tối ưu số lượng ngoại lệ thấp; tổ chức cũng cần biết ngoại lệ nào là cần thiết, được kiểm soát tốt và đang được xử lý đúng lộ trình.

## 17. Tình huống thực hành: ngoại lệ MFA cho ứng dụng cũ

Một tổ chức sử dụng ứng dụng quản lý đơn hàng đã được triển khai từ lâu. Ứng dụng hỗ trợ đăng nhập bằng mật khẩu nhưng không tương thích với MFA. Ứng dụng vẫn cần thiết trong vài tháng cho đến khi hệ thống mới hoàn thành. Chính sách yêu cầu MFA cho truy cập từ xa và quyền truy cập của nhóm hỗ trợ.

### Yêu cầu và phạm vi

Đơn vị nghiệp vụ đề nghị ngoại lệ trong 90 ngày cho một nhóm người dùng hỗ trợ đã xác định, chỉ truy cập ứng dụng qua kênh quản trị được kiểm soát. Yêu cầu ghi rõ phiên bản ứng dụng, môi trường, danh sách người dùng, dữ liệu xử lý, lý do chưa thể nâng cấp và kế hoạch chuyển sang hệ thống mới.

### Đánh giá rủi ro

Risk statement:

> Do ứng dụng cũ chưa hỗ trợ MFA và tài khoản hỗ trợ có thể truy cập từ xa, thông tin xác thực bị lộ có thể bị sử dụng để truy cập trái phép dữ liệu đơn hàng, dẫn đến tiết lộ thông tin khách hàng hoặc thay đổi giao dịch.

Nhóm đánh giá mức phơi nhiễm, loại dữ liệu, số tài khoản, quyền của từng nhóm và lịch sử sự cố. Pháp chế và quyền riêng tư xác minh dữ liệu và nghĩa vụ liên quan. Risk owner xác nhận tác động nghiệp vụ và mức rủi ro còn lại.

### Biện pháp bù đắp và điều kiện

Các biện pháp có thể gồm:

- Chỉ cho phép truy cập qua jump server có MFA.
- Giới hạn nguồn truy cập và thiết bị được quản lý.
- Cấp quyền theo từng yêu cầu, có thời hạn và phê duyệt.
- Giám sát phiên, ghi nhật ký và rà soát truy cập thường xuyên.
- Không cho phép tài khoản dùng chung hoặc quyền quản trị thường trực nếu không cần.
- Xác định quy trình khóa khẩn cấp nếu có dấu hiệu chiếm quyền.
- Hoàn thành chuyển đổi sang hệ thống mới trước ngày hết hạn.

Biện pháp phải được kiểm tra thực tế. Nếu có đường truy cập trực tiếp bỏ qua jump server, điều kiện bù đắp không đạt và ngoại lệ không nên được kích hoạt cho đến khi khắc phục.

### Phê duyệt và giám sát

Risk owner trình hồ sơ cho cấp có thẩm quyền theo ma trận ủy quyền. Quyết định ghi rõ phạm vi, ngày hết hạn, danh sách người dùng, điều kiện, action owner, tần suất rà soát và trigger thu hồi. Trong thời gian ngoại lệ, control owner cung cấp bằng chứng giám sát; action owner báo cáo tiến độ chuyển đổi.

Nếu phát hiện tài khoản bị chiếm quyền, nhật ký không được thu thập hoặc có người dùng ngoài danh sách truy cập, risk owner phải kích hoạt quy trình xử lý và xem xét thu hồi ngoại lệ. Khi hệ thống mới được xác minh và ứng dụng cũ ngừng hoạt động, ngoại lệ được đóng với bằng chứng thu hồi quyền và xử lý dữ liệu.

## 18. Tình huống thực hành: nhà cung cấp chưa hoàn thành kiểm soát

Một nhà cung cấp dịch vụ xử lý dữ liệu chưa hoàn thành việc triển khai giám sát truy cập quản trị theo mốc hợp đồng. Đơn vị nghiệp vụ muốn tiếp tục sử dụng dịch vụ vì việc chuyển đổi ngay có thể làm gián đoạn hoạt động.

Tổ chức cần xác định điều khoản nào chưa đáp ứng, dữ liệu nào đang được xử lý, tài khoản quản trị nào có thể truy cập, mức độ nhạy cảm và tác động nếu truy cập bị lạm dụng. Pháp chế và vendor manager xác minh nghĩa vụ hợp đồng; an toàn thông tin đánh giá kiểm soát; risk owner đánh giá tác động đến dịch vụ.

Phương án bù đắp có thể gồm giảm quyền hỗ trợ, giới hạn truy cập theo thời gian và nguồn, yêu cầu phê duyệt từng phiên, giám sát độc lập, tăng tần suất báo cáo và quyền kiểm tra bằng chứng. Kế hoạch khắc phục cần có mốc hoàn thành và điều kiện nghiệm thu. Nếu nhà cung cấp không chấp nhận biện pháp hoặc rủi ro vượt giới hạn, tổ chức cần xem xét dừng, chuyển nhà cung cấp hoặc leo thang thay vì tiếp tục gia hạn vô thời hạn.

Ngoại lệ không làm mất trách nhiệm của tổ chức đối với dữ liệu và dịch vụ. Hồ sơ cần ghi rõ phần trách nhiệm của nhà cung cấp, phần tổ chức phải giám sát và các nghĩa vụ không thể chuyển giao theo hợp đồng hoặc pháp luật.

## 19. Những sai lầm thường gặp

**Coi ngoại lệ là miễn trách nhiệm.** Ngoại lệ chỉ cho phép một khoảng lệch trong điều kiện đã phê duyệt; risk owner vẫn phải quản lý rủi ro và giám sát.

**Nhầm phê duyệt ngoại lệ với chấp nhận rủi ro.** Hai quyết định có thể liên kết nhưng không đồng nghĩa. Cần ghi rõ người phê duyệt khoảng lệch và người có quyền chấp nhận rủi ro còn lại.

**Dùng ngoại lệ để bỏ qua nghĩa vụ bắt buộc.** Phê duyệt nội bộ không thể tự miễn yêu cầu pháp luật, giấy phép hoặc hợp đồng nếu không có cơ sở hợp lệ.

**Không xác định phạm vi.** Ngoại lệ chung chung có thể bị áp dụng cho hệ thống, người dùng hoặc dữ liệu ngoài dự kiến. Cần liệt kê rõ tài sản và điều kiện.

**Không có ngày hết hạn.** Ngoại lệ không thời hạn dễ trở thành lỗ hổng lâu dài. Cần có thời hạn, trigger rà soát và kế hoạch kết thúc.

**Coi biện pháp bù đắp là lời hứa.** Chỉ những biện pháp đã triển khai và được xác minh mới có thể được tính vào đánh giá rủi ro còn lại.

**Không có kế hoạch khắc phục.** Kiểm soát bù đắp có thể duy trì tạm thời nhưng không thay thế lộ trình đưa hoạt động về trạng thái đáp ứng yêu cầu.

**Gia hạn tự động hoặc lặp lại.** Gia hạn cần đánh giá lại rủi ro và phê duyệt mới. Nhiều lần gia hạn phải kích hoạt xem xét nguyên nhân gốc và phương án thay thế.

**Không theo dõi ngoại lệ tập trung.** Nếu mỗi đơn vị tự quản lý bằng email hoặc bảng tính riêng, tổ chức khó nhận diện ngoại lệ quá hạn và rủi ro tích lũy.

**Đóng ngoại lệ chỉ vì hành động được đánh dấu hoàn thành.** Cần bằng chứng yêu cầu chuẩn đã được đáp ứng, hoạt động đã dừng hoặc phương án thay thế đã được phê duyệt và xác minh.

**Không đánh giá ngoại lệ liên quan.** Nhiều ngoại lệ trên cùng tài sản hoặc kiểm soát có thể kết hợp thành mức rủi ro lớn hơn từng hồ sơ riêng lẻ.

## 20. Câu hỏi tự kiểm tra

1. Risk exception là gì và cần những thành phần tối thiểu nào?
2. Phân biệt risk exception với risk acceptance bằng một ví dụ.
3. Vì sao tổ chức không thể dùng phê duyệt ngoại lệ nội bộ để miễn nghĩa vụ pháp lý bắt buộc?
4. Một yêu cầu ngoại lệ cần mô tả phạm vi nào để tránh áp dụng vượt giới hạn?
5. Phân biệt biện pháp bù đắp với kế hoạch khắc phục.
6. Vì sao biện pháp bù đắp phải được xác minh trước khi dùng để đánh giá rủi ro còn lại?
7. Khi nào cần từ chối hoặc chuyển cấp một yêu cầu ngoại lệ?
8. Một ngoại lệ được phê duyệt cần có thời hạn và trigger rà soát như thế nào?
9. Nếu ngoại lệ hết hạn nhưng kế hoạch khắc phục chưa hoàn thành, tổ chức cần xử lý ra sao?
10. Nhiều ngoại lệ trên cùng một hệ thống có thể tạo ra rủi ro tích lũy như thế nào?
11. Những trường thông tin nào cần có trong exception register?
12. Hãy đề xuất biện pháp bù đắp và điều kiện giám sát cho một ứng dụng chưa hỗ trợ MFA.

## Kết luận

Risk exception là cơ chế quản trị có kiểm soát để cho phép một phạm vi xác định tạm thời hoặc có điều kiện lệch khỏi yêu cầu nội bộ, sau khi đã đánh giá rủi ro và được phê duyệt đúng thẩm quyền. Một ngoại lệ hợp lệ cần nêu rõ yêu cầu, phạm vi, lý do, risk owner, rủi ro còn lại, biện pháp bù đắp, kế hoạch khắc phục, thời hạn, điều kiện và bằng chứng. Tổ chức phải theo dõi hiệu lực của kiểm soát bù đắp, rà soát trước khi hết hạn, đánh giá rủi ro tích lũy và thu hồi khi điều kiện không còn được đáp ứng. Ngoại lệ không thay thế nghĩa vụ bắt buộc và không làm mất trách nhiệm quản lý rủi ro. Khi được ghi nhận trong exception register và liên kết với risk register, quyết định ngoại lệ trở nên minh bạch, có thể kiểm tra và có lộ trình kết thúc.
