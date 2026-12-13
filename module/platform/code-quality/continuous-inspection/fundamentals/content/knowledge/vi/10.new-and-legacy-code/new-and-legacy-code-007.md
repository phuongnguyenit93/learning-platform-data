# Ngăn vi phạm mới trong khi xử lý dần nợ tồn đọng

Nhiều dự án đã có mã nguồn được phát triển trong thời gian dài. Trong đó có thể tồn tại issue cũ, test chưa đầy đủ, đoạn mã trùng lặp, hàm phức tạp hoặc cấu hình phân tích chưa được áp dụng nhất quán. Nếu yêu cầu mọi vấn đề lịch sử phải được sửa trước khi tiếp tục phát triển, nhóm có thể phải dừng nhiều thay đổi có giá trị. Nhưng nếu bỏ qua toàn bộ kết quả phân tích vì codebase đã có quá nhiều cảnh báo, nợ chất lượng sẽ tiếp tục tăng.

Một cách vận hành thực tế là bảo vệ chất lượng của **mã mới** trong từng commit và pull request, đồng thời lập kế hoạch xử lý **mã cũ** theo mức độ rủi ro và khả năng thực hiện. Cách tiếp cận này thường được gọi là nguyên tắc “Clean as You Code”: mỗi thay đổi mới cần đáp ứng tiêu chuẩn chất lượng đã thống nhất; phần nợ tồn đọng được cải thiện từng bước, có chủ sở hữu và có bằng chứng tiến triển.

Mục tiêu là ngăn nợ chất lượng tăng thêm, tạo không gian để nhóm tiếp tục giao hàng và giảm dần các vấn đề cũ mà không biến toàn bộ lịch sử repository thành một điều kiện chặn không thể đạt.

## 1. Phân biệt mã mới và mã cũ

**Mã mới (new code)** là phần thay đổi được đưa vào phạm vi đánh giá của một lần phân tích. Tùy công cụ, phần này có thể được xác định bằng diff của pull request, so sánh với nhánh đích, kể từ một mốc release hoặc theo một khoảng thời gian được cấu hình.

**Mã cũ (legacy code hoặc existing code)** là phần đã tồn tại trước mốc so sánh được chọn. Mã cũ không nhất thiết là mã kém chất lượng. Nó chỉ là phần không thuộc phạm vi “new code” của lần đánh giá hiện tại. Một đoạn mã được viết từ lâu nhưng vừa được sửa đáng kể có thể trở thành một phần của mã mới theo cách xác định của công cụ.

| Khái niệm | Ý nghĩa trong quy trình | Ví dụ |
| --- | --- | --- |
| New code | Phần thay đổi được đánh giá theo điều kiện chất lượng mới. | Dòng mã thêm vào pull request hoặc phần mã thay đổi kể từ baseline. |
| Existing/legacy code | Phần nằm ngoài new-code period hoặc diff hiện tại. | Module đã tồn tại trước khi dự án áp dụng quality gate. |
| New issue | Finding mới xuất hiện trong phạm vi mã mới hoặc lần phân tích hiện tại theo quy tắc đối chiếu của công cụ. | Một nhánh xử lý lỗi không an toàn được thêm trong pull request. |
| Existing issue | Finding đã tồn tại từ trước hoặc nằm ngoài phạm vi mã mới. | Hàm cũ có complexity cao chưa được sửa. |
| Technical debt | Công việc cần thực hiện để xử lý các vấn đề chất lượng hoặc thiết kế đã tích lũy. | Refactor module khó bảo trì, bổ sung test còn thiếu, loại bỏ logic trùng lặp. |

Không nên đồng nhất “mã mới” với “mọi file mới tạo”. Khi sửa một file cũ, công cụ có thể chỉ tính các dòng thay đổi; công cụ khác có thể tính cả file hoặc đoạn mã liên quan. Cách xác định chính xác phụ thuộc sản phẩm và cấu hình. Nhóm phải biết baseline và quy tắc phân loại mà CI đang sử dụng.

## 2. Vì sao cần bảo vệ mã mới trước?

Nếu mỗi pull request đều thêm một ít issue, tổng nợ chất lượng sẽ tăng theo thời gian. Các vấn đề mới thường dễ xử lý hơn vì người tạo thay đổi còn hiểu rõ mục đích, phạm vi và bối cảnh. Sửa ngay cũng giúp tránh việc nhiều phần khác phụ thuộc vào cách triển khai có vấn đề.

Bảo vệ mã mới tạo ra một giới hạn rõ ràng:

- Thay đổi mới không được tạo thêm vi phạm nghiêm trọng theo chính sách dự án.
- Mã mới cần có kiểm thử phù hợp và đạt điều kiện coverage đã thống nhất.
- Duplication và complexity mới được giữ trong giới hạn hợp lý.
- Các vấn đề bảo mật và lỗi tiềm ẩn mới được xử lý trước khi tích hợp.
- Mọi ngoại lệ đều có lý do, người chịu trách nhiệm và phạm vi rõ.

Khi nhóm ngừng tạo thêm nợ mới, thời gian và năng lực có thể được dành cho việc xử lý nợ cũ. Nếu không có ranh giới này, mỗi lần sửa legacy code lại có nguy cơ thêm một vấn đề mới, khiến tổng khối lượng cần bảo trì không giảm.

## 3. Chọn baseline để xác định mã mới

Baseline là mốc dùng để xác định phần mã được coi là mới. Đây là cấu hình quan trọng vì nó ảnh hưởng tới issue mới, coverage, duplication và kết quả quality gate.

Các cách xác định baseline thường gặp:

| Cách xác định | Phạm vi được xem là mới | Phù hợp khi |
| --- | --- | --- |
| Pull request diff | Phần thay đổi so với nhánh đích hoặc merge base. | Muốn phản hồi trực tiếp trên từng pull request. |
| Reference branch | Phần khác biệt giữa nhánh đang phân tích và một nhánh tham chiếu. | Nhóm có nhánh tích hợp ổn định và cần so sánh liên tục. |
| Previous version/release | Thay đổi kể từ phiên bản hoặc mốc phát hành trước. | Muốn theo dõi chất lượng của phần phát triển từ release gần nhất. |
| Fixed date/period | Mã thay đổi kể từ ngày hoặc khoảng thời gian được chọn. | Dự án cần bắt đầu một giai đoạn cải tiến có mốc thời gian cụ thể. |

Mỗi lựa chọn có cách diễn giải khác nhau. Pull request diff tập trung vào thay đổi sắp tích hợp; release baseline bao quát công việc từ lần phát hành trước; fixed date có thể khiến cùng một file lần lượt chuyển từ mã mới sang mã cũ khi thời gian trôi qua.

### 3.1. Tiêu chí chọn baseline

Khi chọn baseline, nhóm cần cân nhắc:

1. **Nhịp phát triển:** nhóm merge thường xuyên hay theo release dài?
2. **Mô hình nhánh:** có nhánh main ổn định, release branch hoặc nhiều nhánh tích hợp không?
3. **Mục tiêu kiểm soát:** cần bảo vệ từng pull request hay theo dõi chất lượng toàn bộ thay đổi kể từ release?
4. **Khả năng truy vết:** CI có đủ lịch sử Git, merge base và metadata để xác định diff không?
5. **Tính ổn định:** baseline có thay đổi ngoài dự kiến giữa các lần chạy không?
6. **Cách hiển thị:** reviewer có thể hiểu rõ finding nào thuộc mã mới và finding nào đã tồn tại không?

Với quy trình pull request, so sánh với nhánh đích thường giúp gắn điều kiện chất lượng với thay đổi đang chờ merge. Nếu công cụ sử dụng một kiểu baseline khác, nhóm cần ghi rõ và kiểm tra kết quả bằng một pull request mẫu.

### 3.2. Giữ baseline nhất quán

Nếu baseline bị thiếu, sai nhánh hoặc thay đổi ngoài dự kiến, hệ thống có thể đánh dấu nhầm issue cũ thành issue mới hoặc bỏ sót vấn đề trong diff. Cần bảo đảm:

- CI checkout đúng commit và có đủ lịch sử Git theo yêu cầu.
- Metadata pull request và nhánh đích được truyền đúng.
- Merge base được xác định theo cơ chế nhất quán của SCM.
- Các lần chạy lại cùng revision không tự thay đổi baseline.
- Báo cáo lưu lại base revision hoặc định nghĩa new-code period.

Khi thay đổi baseline, cần ghi nhận thời điểm và lý do. Không nên âm thầm đổi baseline chỉ để làm cho quality gate đạt.

## 4. Đặt quality gate tập trung vào mã mới

Quality gate biến kết quả phân tích thành điều kiện quyết định thay đổi có đủ chất lượng để đi tiếp hay không. Để áp dụng cách tiếp cận new code, gate cần tập trung vào những điều kiện có thể đánh giá trên phần mã mới.

Một gate minh họa có thể gồm:

| Điều kiện trên mã mới | Chính sách minh họa | Ý nghĩa |
| --- | --- | --- |
| Issue nghiêm trọng mới | Không chấp nhận issue mới ở mức Blocker/Critical theo phân loại của dự án. | Ngăn đưa thêm lỗi hoặc rủi ro lớn vào nhánh chính. |
| Coverage | Đạt ngưỡng tối thiểu do nhóm quy định. | Khuyến khích kiểm thử phần hành vi vừa thay đổi. |
| Duplication | Không vượt ngưỡng của dự án. | Hạn chế sao chép logic mới. |
| Complexity | Không tạo hàm hoặc cấu trúc mới vượt giới hạn đã thống nhất. | Giữ luồng xử lý dễ hiểu và bảo trì. |
| Security findings | Xử lý các vulnerability mới thuộc chính sách bắt buộc. | Ngăn thêm rủi ro bảo mật. |

Ngưỡng cụ thể phải được lựa chọn theo công nghệ, rủi ro và khả năng kiểm thử của dự án. Không có một con số coverage, duplication hay complexity phù hợp cho mọi hệ thống. Các giá trị trong ví dụ không phải tiêu chuẩn chung.

Quality gate cần phân biệt:

- **Giá trị metric:** số liệu thực tế từ lần phân tích.
- **Điều kiện gate:** ngưỡng và quy tắc dùng để chấp nhận hoặc từ chối.
- **Phạm vi mã mới:** baseline và tập tệp/dòng được đưa vào phép đánh giá.

Gate có thể không đạt dù build và test thành công. Ngược lại, gate đạt chỉ xác nhận các điều kiện đã cấu hình; nó không chứng minh chương trình không còn lỗi. Code review, kiểm thử chức năng và đánh giá bảo mật vẫn cần thiết.

## 5. Luồng xử lý mã mới trong pull request

Một vòng kiểm soát có thể triển khai như sau:

~~~text
Lập trình viên tạo thay đổi
          |
          v
Chạy kiểm tra nhanh tại máy
          |
          v
Commit và tạo/cập nhật pull request
          |
          v
CI checkout commit và xác định baseline
          |
          v
Build + test + coverage + static analysis
          |
          v
Phân loại issue mới và issue tồn tại
          |
          v
Đánh giá quality gate trên mã mới
          |
       +--+--+
       |     |
      Đạt  Không đạt
       |     |
       v     v
   Review   Sửa finding / bổ sung test
       |     |
       v     +------> CI chạy lại
   Merge
       |
       v
Theo dõi mã cũ và kế hoạch nợ chất lượng
~~~

CI cần tạo báo cáo từ đúng revision, sau đó so sánh với baseline để phân loại finding. Khi gate không đạt, báo cáo nên cho biết điều kiện nào thất bại và issue nào thuộc mã mới. Lập trình viên sửa, push commit mới và để pipeline đánh giá lại.

Nếu scanner chỉ báo tổng issue mà không xác định được issue mới/cũ, nhóm cần kiểm tra cách tích hợp baseline hoặc dùng báo cáo diff của SCM để hỗ trợ phân loại. Không nên áp dụng gate bắt buộc trước khi có thể xác định phạm vi một cách đáng tin cậy.

## 6. Phân loại và quản lý nợ chất lượng của mã cũ

Mã cũ có thể chứa hàng trăm hoặc hàng nghìn finding. Không nên xử lý tất cả theo thứ tự xuất hiện trên dashboard. Cần phân loại theo bản chất, rủi ro, phạm vi và khả năng tác động.

### 6.1. Nhóm vấn đề thường gặp

| Nhóm nợ | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| Bug tiềm ẩn | Nhánh xử lý thiếu, null handling yếu, trạng thái không nhất quán. | Tái hiện, đánh giá tác động và sửa theo mức độ rủi ro. |
| Vulnerability | Luồng dữ liệu hoặc cấu hình có thể tạo lỗ hổng. | Ưu tiên theo khả năng khai thác, exposure và dữ liệu bị ảnh hưởng. |
| Code smell | Hàm khó hiểu, trách nhiệm không rõ hoặc xử lý ngoại lệ yếu. | Tái cấu trúc khi có ngữ cảnh và kiểm thử bảo vệ. |
| Coverage thấp | Thiếu test cho module hoặc luồng nghiệp vụ quan trọng. | Bổ sung test theo rủi ro, bắt đầu từ các đường đi quan trọng. |
| Duplication | Logic tương tự nằm ở nhiều nơi. | Xác định phần thực sự cùng ý nghĩa trước khi trích xuất dùng chung. |
| Complexity cao | Hàm có nhiều nhánh hoặc logic lồng nhau. | Chia nhỏ trách nhiệm, làm rõ điều kiện và giữ hành vi bằng test. |
| Dependency cũ | Package hết hỗ trợ hoặc có advisory cần xem xét. | Kiểm tra dependency graph, cập nhật và chạy kiểm thử tương thích. |
| Cấu hình yếu | Quyền quá rộng, cấu hình môi trường không an toàn hoặc pipeline thiếu kiểm tra. | Điều chỉnh policy và xác minh trên môi trường phù hợp. |

### 6.2. Ưu tiên theo rủi ro và khả năng xử lý

Không phải issue cũ nào cũng có mức ưu tiên thấp. Một vulnerability nghiêm trọng trong mã cũ vẫn có thể cần xử lý ngay, dù nó không thuộc diff của pull request hiện tại.

Khi xếp thứ tự, hãy xem:

- Mức độ nghiêm trọng và hậu quả nếu vấn đề xảy ra.
- Khả năng kích hoạt hoặc khai thác.
- Mức độ phơi nhiễm của thành phần.
- Dữ liệu, quyền và dịch vụ bị ảnh hưởng.
- Mức độ sử dụng của module trong sản phẩm.
- Khả năng tái hiện và độ tin cậy của finding.
- Chi phí sửa, phạm vi thay đổi và khả năng kiểm thử.
- Mối liên hệ với công việc sắp thực hiện trong roadmap.

Một ma trận ưu tiên đơn giản:

| Ưu tiên | Điều kiện gợi ý | Cách phản hồi |
| --- | --- | --- |
| P0 - Khẩn cấp | Rủi ro bảo mật hoặc lỗi nghiêm trọng đang phơi nhiễm, có tác động lớn. | Tạo công việc khẩn cấp, phối hợp chủ sở hữu và xử lý theo quy trình incident/security. |
| P1 - Cao | Lỗi ảnh hưởng luồng nghiệp vụ quan trọng hoặc dependency có rủi ro đáng kể. | Đưa vào sprint gần nhất hoặc kế hoạch sửa có thời hạn. |
| P2 - Trung bình | Vấn đề maintainability, coverage hoặc complexity làm tăng chi phí thay đổi. | Lên kế hoạch cùng lần sửa module liên quan. |
| P3 - Thấp | Vấn đề nhỏ, ít ảnh hưởng hoặc có thể xử lý khi chạm tới khu vực đó. | Ghi vào backlog và xử lý theo cơ hội phù hợp. |

Đây là cách phân nhóm minh họa. Nhóm cần định nghĩa tiêu chí cụ thể và người có quyền thay đổi ưu tiên.

## 7. Xây dựng backlog nợ chất lượng có thể hành động

Dashboard scanner cho biết vấn đề được phát hiện; backlog giúp chuyển chúng thành công việc có chủ sở hữu và thời điểm xử lý. Một mục backlog tốt nên có:

- Finding ID hoặc rule ID và liên kết tới báo cáo gốc.
- Module, file hoặc thành phần chịu ảnh hưởng.
- Mô tả nguyên nhân và bằng chứng.
- Mức độ rủi ro, mức ưu tiên và lý do.
- Người hoặc nhóm sở hữu.
- Phạm vi sửa dự kiến và điều kiện hoàn tất.
- Test hoặc bước xác minh cần thực hiện.
- Quan hệ phụ thuộc với công việc khác.
- Thời hạn hoặc mốc xem xét lại.

Không nên tạo một ticket chung chung như “giảm technical debt” mà không có phạm vi. Hãy chia thành các mục đủ nhỏ để có thể review, ước lượng và xác minh. Nếu nhiều finding cùng nguyên nhân, có thể gom thành một công việc gốc nhưng cần liệt kê các finding được xử lý để tránh đóng thiếu.

### Ví dụ mục backlog

~~~text
Tiêu đề:
Giảm complexity trong luồng tính phí của BillingService

Phạm vi:
Module billing, hàm tính tổng phí và áp dụng chiết khấu

Bằng chứng:
- Một số hàm vượt ngưỡng complexity nội bộ
- Có nhiều nhánh xử lý ngoại lệ và điều kiện chiết khấu
- Test hiện tại chưa bao phủ đủ các trường hợp biên

Hành động:
- Bổ sung test cho các nhánh nghiệp vụ quan trọng
- Tách phần áp dụng chính sách chiết khấu khi có ranh giới rõ
- Giữ nguyên kết quả tính phí hiện tại

Điều kiện hoàn tất:
- Test hồi quy và trường hợp biên đạt
- Finding đã được xử lý hoặc có giải trình được review
- Complexity được đo lại trên cùng cấu hình
~~~

Mẫu này giúp công việc tập trung vào hành vi và bằng chứng, không chỉ vào việc làm giảm một con số.

## 8. Kết hợp xử lý nợ cũ với công việc đang thực hiện

Một cách hiệu quả để giảm nợ cũ là sửa những vấn đề liên quan khi nhóm đang thay đổi cùng khu vực mã. Khi đã hiểu module và có kiểm thử phù hợp, chi phí xử lý thường thấp hơn việc quay lại sau nhiều tháng.

Có thể áp dụng các quy tắc:

1. Khi sửa một hàm, xử lý issue nghiêm trọng trực tiếp liên quan nếu phạm vi và rủi ro cho phép.
2. Khi thêm tính năng vào module có coverage thấp, bổ sung test cho luồng mới và các đường đi cũ bị tác động.
3. Khi sửa logic trùng lặp, xác minh các bản sao có cùng ý nghĩa và có thể thay đổi cùng nhau.
4. Khi nâng dependency, kiểm tra các module gọi API bị thay đổi và cập nhật test tương ứng.
5. Khi chạm tới cấu hình triển khai, xử lý những thiết lập rủi ro liên quan nếu có thể xác minh an toàn.

Không nên mở rộng mọi pull request thành một đợt tái cấu trúc lớn. Phạm vi sửa cần tương xứng với mục đích, khả năng kiểm thử và rủi ro regression. Nếu nợ cũ nằm ngoài phạm vi thay đổi, ghi vào backlog và chọn thời điểm xử lý riêng.

## 9. Chiến lược cải thiện dần mã cũ

### 9.1. Ưu tiên khu vực có rủi ro cao

Tập trung vào module có nhiều thay đổi, nhiều lỗi production, dữ liệu nhạy cảm hoặc phụ thuộc quan trọng. Khu vực ít thay đổi và ít ảnh hưởng có thể được xử lý sau, trừ khi có rủi ro bảo mật hoặc tuân thủ cần giải quyết ngay.

### 9.2. Chọn mục tiêu nhỏ và đo được

Ví dụ:

- Bổ sung test cho các nhánh xử lý hoàn tiền trong module thanh toán.
- Giảm số hàm vượt ngưỡng complexity trong một thành phần cụ thể.
- Loại bỏ một nhóm duplication đã xác minh là cùng logic nghiệp vụ.
- Nâng một dependency có advisory đang ảnh hưởng tới runtime.
- Sửa các issue blocker còn mở trong module có exposure cao.

Mỗi mục tiêu cần có phạm vi, người chịu trách nhiệm, bằng chứng ban đầu và điều kiện hoàn tất.

### 9.3. Dùng tỷ lệ thời gian có chủ đích

Nhóm có thể dành một phần năng lực mỗi sprint cho công việc nợ chất lượng, hoặc đặt mục tiêu theo module và milestone. Tỷ lệ cụ thể phụ thuộc mức nợ, áp lực sản phẩm và rủi ro vận hành. Điều quan trọng là công việc cải thiện phải xuất hiện trong kế hoạch và được review như các công việc khác.

### 9.4. Dùng nguyên tắc “ratchet”

Ratchet là cơ chế giữ cho chất lượng không lùi lại sau mỗi lần cải tiến. Khi nhóm xử lý được một phần nợ, điều kiện mới có thể giữ kết quả đó làm mức tối thiểu cho các lần thay đổi tiếp theo.

Ví dụ, sau khi nâng coverage của mã mới lên một ngưỡng đã thống nhất, gate tiếp tục yêu cầu các pull request mới đạt ngưỡng đó. Nếu một module legacy đã được làm sạch một nhóm rule, nhóm có thể đưa các rule tương ứng vào kiểm tra bắt buộc cho module đó.

Không nên đặt ratchet dựa trên số liệu chưa ổn định hoặc scope chưa được xác nhận. Nếu định nghĩa metric hoặc baseline thay đổi, cần kiểm tra lại điều kiện trước khi dùng làm rào chắn.

## 10. Quản lý ngoại lệ khi mã cũ chưa thể sửa ngay

Có trường hợp finding cũ chưa thể xử lý ngay do phụ thuộc, thiếu test, giới hạn tương thích hoặc chi phí thay đổi quá lớn. Ngoại lệ có thể được chấp nhận tạm thời nếu rủi ro đã được đánh giá và có người chịu trách nhiệm.

Một ngoại lệ có kiểm soát cần nêu:

- Finding hoặc rule ID cụ thể.
- Lý do chưa thể sửa.
- Bằng chứng về khả năng kích hoạt và tác động.
- Biện pháp giảm thiểu đang áp dụng.
- Người phê duyệt và nhóm chịu trách nhiệm.
- Phạm vi ngoại lệ, tránh mở rộng sang mã mới.
- Ngày hết hạn hoặc thời điểm đánh giá lại.

Không dùng suppression toàn thư mục để né một nhóm issue cũ nếu điều đó cũng che khuất finding mới. Nếu công cụ hỗ trợ, giữ ngoại lệ trên finding hiện hữu hoặc dùng baseline/accepted state theo cách có thể truy vết. Kiểm tra sau mỗi lần nâng scanner để bảo đảm ngoại lệ vẫn đúng phạm vi.

## 11. Theo dõi tiến triển mà không làm sai lệch số liệu

Để biết nợ chất lượng có thực sự giảm hay không, cần theo dõi nhiều góc nhìn:

| Chỉ số theo dõi | Câu hỏi |
| --- | --- |
| New issues theo pull request | Nhóm có tiếp tục đưa thêm vấn đề mới vào không? |
| Tỷ lệ gate pass | Các thay đổi có đáp ứng điều kiện chất lượng mới không? |
| Issue tồn đọng theo severity | Rủi ro nghiêm trọng của mã cũ đang giảm hay tăng? |
| Tuổi của issue | Vấn đề đã tồn tại bao lâu và có bị trì hoãn không? |
| Issue được xử lý theo kỳ | Backlog có được giảm bằng công việc thực tế không? |
| Coverage theo module | Các khu vực quan trọng có thêm bằng chứng kiểm thử không? |
| Duplication và complexity theo module | Các thành phần khó bảo trì có được cải thiện không? |
| Ngoại lệ đang hiệu lực | Có bao nhiêu rủi ro được chấp nhận tạm thời và sắp tới hạn? |

Nên phân biệt issue được sửa thật với issue biến mất vì thay đổi rule, exclusion hoặc source scope. Khi scanner hoặc profile thay đổi, ghi nhận điểm gãy của chuỗi metrics và so sánh bằng cùng cấu hình khi cần.

Không nên chỉ báo cáo tổng số issue giảm. Tổng số có thể giảm vì tắt rule hoặc loại tệp khỏi phạm vi. Hãy xem lịch sử trạng thái, diff, cấu hình phân tích và các finding đã được xác minh.

## 12. Ví dụ: áp dụng chính sách mã mới trong codebase có nợ cũ

Giả sử một dịch vụ có nhiều năm phát triển. Phân tích toàn bộ repository cho thấy:

- Một số module cũ có coverage thấp.
- Nhiều hàm legacy vượt ngưỡng complexity.
- Có duplication trong các lớp xử lý dữ liệu.
- Một số issue maintainability tồn tại từ lâu.
- Pull request mới vẫn cần được merge thường xuyên để đáp ứng yêu cầu sản phẩm.

Nhóm triển khai theo các bước:

1. **Đo hiện trạng:** lưu analysis, baseline, profile, scanner version, metrics và danh sách issue theo module.
2. **Đặt baseline mã mới:** dùng diff pull request với nhánh đích để phân loại thay đổi mới.
3. **Thiết lập gate:** yêu cầu không có issue nghiêm trọng mới, coverage mã mới đạt ngưỡng của nhóm và duplication/complexity mới nằm trong giới hạn.
4. **Kiểm tra thử:** chạy gate trên một số pull request đại diện, xác minh finding mới/cũ được phân loại đúng.
5. **Bắt đầu thực thi:** dùng gate làm required check sau khi nhóm đã hiểu kết quả và xử lý các vấn đề cấu hình.
6. **Lập backlog legacy:** nhóm issue theo module và nguyên nhân, ưu tiên rủi ro bảo mật, lỗi hành vi và khu vực thay đổi thường xuyên.
7. **Dành năng lực cải tiến:** mỗi sprint chọn một số mục backlog có phạm vi nhỏ, bổ sung test và xử lý issue liên quan.
8. **Đo lại:** so sánh kết quả trên cùng scope và profile; ghi nhận issue đã xử lý và ngoại lệ còn hiệu lực.

Sau một thời gian, pull request mới tiếp tục giữ tiêu chuẩn chất lượng, còn một số khu vực legacy được cải thiện theo kế hoạch. Nhóm có thể mở rộng rule bắt buộc sang module đã được làm sạch, tạo ratchet theo từng vùng thay vì cố áp dụng một ngưỡng không thực tế cho toàn bộ repository ngay lập tức.

## 13. Những lỗi thường gặp khi quản lý mã mới và mã cũ

**Coi mọi issue cũ là không quan trọng:** vulnerability hoặc lỗi nghiêm trọng vẫn có thể gây tác động lớn dù không nằm trong diff. Hãy ưu tiên theo rủi ro thực tế.

**Chặn mọi pull request vì toàn bộ nợ lịch sử:** nhóm có thể không thể tiến lên nếu gate đánh giá tất cả issue cũ như vi phạm mới. Hãy xác định baseline và điều kiện gate cho mã mới, đồng thời có kế hoạch riêng cho nợ cũ.

**Baseline không ổn định:** issue bị phân loại sai giữa các lần chạy. Hãy cố định nhánh đích, revision và metadata SCM.

**Chỉ tập trung vào phần trăm coverage:** tỷ lệ có thể tăng do thay đổi scope hoặc giảm mẫu số. Xem số dòng/nhánh và test thực tế.

**Sửa nhiều legacy code trong một pull request lớn:** phạm vi rộng làm tăng rủi ro regression và khó review. Chia nhỏ theo module và hành vi.

**Dùng suppression rộng để làm gate xanh:** finding mới có thể bị che khuất. Giới hạn ngoại lệ, ghi lý do và đặt ngày xem xét.

**Không có người sở hữu backlog:** nợ chất lượng tồn tại trên dashboard nhưng không trở thành công việc. Gán module, người phụ trách và điều kiện hoàn tất.

**Đo tiến triển bằng số issue giảm mà không xem cấu hình:** số liệu có thể giảm vì rule hoặc scope thay đổi. Lưu cấu hình và xác minh finding được xử lý.

**Đặt ratchet quá sớm:** gate mới có thể dựa trên dữ liệu thiếu hoặc baseline sai. Chạy thử, xác nhận phạm vi và thông báo trước khi bắt buộc.

## 14. Checklist triển khai chính sách mã mới và mã cũ

- [ ] Nhóm hiểu rõ định nghĩa new code và baseline đang dùng.
- [ ] CI phân tích đúng commit, nhánh đích và pull request metadata.
- [ ] Báo cáo phân biệt được finding mới với issue tồn tại.
- [ ] Quality gate tập trung vào điều kiện phù hợp của mã mới.
- [ ] Ngưỡng coverage, duplication và complexity có cơ sở và được giải thích.
- [ ] Gate đã được chạy thử trên các pull request đại diện.
- [ ] Issue cũ được phân loại theo loại, mức độ, module và rủi ro.
- [ ] Backlog legacy có chủ sở hữu, ưu tiên và điều kiện hoàn tất.
- [ ] Rủi ro nghiêm trọng của mã cũ có quy trình xử lý khẩn cấp phù hợp.
- [ ] Ngoại lệ có bằng chứng, người phê duyệt, phạm vi và thời điểm xem xét lại.
- [ ] Có kế hoạch dành năng lực cho cải tiến nợ chất lượng.
- [ ] Metrics được so sánh trên cùng định nghĩa, scope và profile.
- [ ] Ratchet chỉ được áp dụng khi dữ liệu và điều kiện đã ổn định.
- [ ] Báo cáo tiến triển phân biệt sửa lỗi thật với thay đổi do cấu hình phân tích.

Khi mã mới được bảo vệ bằng quality gate và mã cũ được quản lý bằng backlog có ưu tiên, nhóm có thể cải thiện chất lượng theo từng thay đổi. Các vi phạm mới được ngăn từ sớm, nợ tồn đọng giảm theo bằng chứng và nhánh chính duy trì được khả năng tích hợp, kiểm thử và phát hành.
