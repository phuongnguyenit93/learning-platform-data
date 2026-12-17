# Phân biệt làm rõ yêu cầu, sửa lỗi và bổ sung phạm vi

## 1. Cùng một lời đề nghị có thể chứa nhiều loại công việc

Sau khi xem một phần sản phẩm, người dùng nói: “Phiếu đúng 20 triệu phải tới giám đốc; sửa giúp và thêm luôn báo cáo tháng”. Phần đầu có thể là sửa hành vi không đúng quy tắc đã xác nhận. Phần sau có thể là một khả năng mới ngoài phạm vi. Nếu gộp nguyên câu thành một yêu cầu thay đổi, nhóm có thể trì hoãn sửa lỗi để chờ báo cáo hoặc đưa thêm việc vào kế hoạch mà chưa đánh giá.

Một lời đề nghị khác là “làm rõ thế nào là đủ chứng từ”. Đây có thể là khoảng trống cần chủ quy trình quyết định, chưa có đủ căn cứ để kết luận sản phẩm đang làm sai. Nhưng việc làm rõ có thể dẫn tới thay đổi cấu hình, dữ liệu và kiểm tra; không có nghĩa công việc đó không tác động.

BA cần phân biệt bản chất của từng phần dựa trên nguồn có thẩm quyền, phiên bản đang áp dụng, phạm vi và bằng chứng. Không phân loại chỉ theo người gọi nó là gì, thời điểm xuất hiện hoặc mức công sức dự kiến.

Sau bài học, người học có thể:

- Phân biệt làm rõ cách hiểu, khắc phục sai lệch và thay đổi kết quả/phạm vi được yêu cầu.
- Xác định bản tham chiếu và bằng chứng trước khi kết luận.
- Xử lý trường hợp tiêu chí story viết thiếu nhưng quy tắc đã rõ ở nguồn liên quan.
- Tách đề nghị hỗn hợp, giữ liên kết và phân tích tác động từng phần.
- Chọn cách ghi nhận, quyết định, thực hiện và kiểm tra lại theo thẩm quyền.
- Báo rõ phần chưa đủ căn cứ, không dùng nhãn thay cho phân tích hoặc bằng chứng.

**Tình huống học tập:** kiểm soát thay đổi của luồng duyệt phiếu chi phí. Các mã, phạm vi bổ sung, trao đổi, quyết định mô phỏng và quan sát trong bài đều là giả định minh họa, không phải sự kiện trên một dự án thật. Các ca hoàn tiền, hai CRM, ba nhà cung cấp và API giao hàng là tình huống độc lập, không được cộng vào hồ sơ của bài này.

## 2. Ba loại cần phân biệt

| Loại | Dấu hiệu chính | Kết quả phân tích cần có |
|---|---|---|
| Làm rõ yêu cầu | Cần thống nhất ý nghĩa, điều kiện, phạm vi hoặc ví dụ của nội dung đang được xét; chưa đủ rõ để áp dụng nhất quán | Cách hiểu được xác nhận, câu hỏi/giả định còn lại, nội dung và ca kiểm tra cần cập nhật |
| Sửa lỗi | Có hành vi, dữ liệu hoặc hiện vật không phù hợp yêu cầu/quy tắc/chuẩn áp dụng đã có căn cứ | Sai lệch, bằng chứng, phạm vi ảnh hưởng, cách sửa và phép kiểm tra lại |
| Bổ sung hoặc thay đổi phạm vi | Đề nghị một kết quả, đối tượng, kênh, vai trò, khả năng hay quy tắc khác phạm vi hiện hành | Nhu cầu, giá trị, tác động, lựa chọn và quyết định có nhận phần thay đổi không |

Trong bài, “bổ sung phạm vi” bao gồm phần việc mới cần được đánh giá như một thay đổi phạm vi. Một đề nghị đổi chính sách cũng là thay đổi nội dung, dù không thêm màn hình. Cần giữ nó là đề nghị cho tới khi đúng người quyết định; không tự áp dụng.

Ba loại không phải ba ngăn không thể liên quan. Một lần làm rõ có thể phát hiện lỗi của tài liệu hoặc sản phẩm. Một đề nghị bổ sung có thể cần làm rõ trước khi ước lượng. Một bản sửa có thể ảnh hưởng các phần đã được chấp nhận và cần kế hoạch chuyển đổi.

Cũng không phải mọi phản hồi đều nằm ngay trong ba loại với kết luận chắc chắn. Có thể cần ghi “chưa đủ căn cứ phân loại”, một hành động vận hành, vấn đề hướng dẫn hoặc một sự cố cần điều tra. Hãy nói điều đã biết, điều chưa biết và quyết định bị ảnh hưởng, thay vì ép nhãn để đóng tiếp nhận.

Một nhãn không quyết định giá hoặc trách nhiệm thương mại. Bài không suy “lỗi thì miễn phí” hay “làm rõ thì được làm ngay”. Các nghĩa vụ thực tế phải được xem theo phạm vi, cơ chế và thẩm quyền của tổ chức. Phân loại nghiệp vụ và quyết định nguồn lực là hai việc cần liên kết nhưng không thay nhau.

## 3. Bản tham chiếu quan trọng hơn tên người dùng đặt cho đề nghị

Trước khi phân loại, cần xác định kết quả đã được yêu cầu là gì, ở phiên bản nào và trong phạm vi nào.

| Nguồn cần xem | Câu hỏi |
|---|---|
| Nhu cầu và mục tiêu | Đang cố giải quyết công việc hoặc kết quả nào? |
| Quy tắc nghiệp vụ | Điều kiện quyết định nào đã được xác nhận? |
| Yêu cầu và phạm vi | Kênh, vai trò, dữ liệu, loại hồ sơ nào đang thuộc phần được xét? |
| Mô hình và tiêu chí | BPMN, bảng quyết định, câu chuyện, ví dụ có nhất quán với nguồn không? |
| Quyết định thay đổi | Có bản mới hợp lệ, hiệu lực và cách xử lý chuyển tiếp chưa? |
| Thiết kế và phần thực hiện | Sản phẩm dự kiến thực hiện yêu cầu bằng cách nào, bản nào đang chạy? |
| Bằng chứng | Đầu vào, thao tác, quan sát và hiện vật có đủ để xác nhận sai lệch không? |

Một câu trong thẻ công việc không tự là toàn bộ thỏa thuận. Nếu thẻ viết “chọn cấp theo tiền” nhưng quy tắc được dẫn tới đã nói phải đủ chứng từ trước, việc thẻ bỏ câu đó không làm kiểm soát thành nhu cầu mới. Cần đối chiếu nguồn và sửa chỗ mô tả thiếu, đồng thời xử lý hành vi sản phẩm nếu nó sai.

Ngược lại, một mong muốn chưa từng được xác nhận không tự thành lỗi chỉ vì người dùng nói “tôi luôn nghĩ phải có”. Cần hiểu nhu cầu và xem các nguồn có đủ căn cứ hay chưa. Có thể tổ chức đã diễn đạt mơ hồ hoặc bỏ sót một nhu cầu quan trọng; khi đó cần làm rõ và quyết định, không tự phủ nhận người dùng hoặc nhận ngay mọi khả năng họ mong.

Nếu hai nguồn được cho là có thẩm quyền nói trái nhau, ghi xung đột, phiên bản và tình huống làm lộ khác biệt. Xác định người có quyền giải quyết trước khi gọi một kết quả là đúng. Không tự chọn tài liệu mới hơn chỉ vì ngày sửa gần nhất, hoặc chọn tài liệu thuận thiết kế đang có.

Hiệu lực cũng cần được xem. Một quy tắc mới được chấp thuận cho tương lai chưa làm hành vi quá khứ theo bản cũ tự thành lỗi. Cần biết đối tượng, thời điểm và quyết định chuyển tiếp. Bài không có quyền thay quy tắc duyệt được cung cấp nên các ví dụ vẫn giữ ngưỡng 20 triệu.

## 4. Quy tắc và phạm vi của ca duyệt

Dữ kiện nghiệp vụ:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp theo định nghĩa ở mục 12.

Chọn cấp hoặc giao vào hàng chờ chưa có nghĩa người có thẩm quyền đã duyệt. Sự kiện bắt đầu khác giao và khác hoàn tất.

Các giả định bổ sung của bài để phân loại phạm vi:

- Bản tham chiếu **BASE-01** gồm kênh web cho một phạm vi đơn vị giả lập, các quy tắc trên, lịch sử giao cấp và số đo cần thiết.
- Người gửi có khả năng tra trạng thái tối thiểu theo quyền được xác nhận. Chưa có yêu cầu đã nhận về nhập tệp hoặc báo cáo tổng hợp tháng.
- Chức danh/người có quyền duyệt và quyền xem cụ thể phải được chủ quy trình xác nhận; bài không tự trao quyền cho người theo dõi.
- Bản **P1** là sản phẩm giả lập đang được quan sát. Mọi phát hiện bên dưới được đặt ra để thực hành, không phải kết quả một tool đã kiểm tra hệ thống thật.

BASE-01 là bộ tham chiếu mô phỏng, không phải tệp thật được đọc từ kho. Khi làm việc thực, nó cần đúng mã/phiên bản nội dung, phạm vi, quyết định và hiệu lực, không chỉ một tên “bản chính thức”.

Một phần mô tả không được cho phép có thể chưa phải lỗi sản phẩm trong BASE-01, nhưng vẫn có thể là nhu cầu đáng xem xét. “Ngoài phạm vi” trả lời quyết định hiện hành, không có nghĩa không quan trọng hoặc vĩnh viễn không làm.

## 5. Khi nào một đề nghị là làm rõ?

Làm rõ tập trung vào một nghĩa cần được thống nhất. Ví dụ:

| Điều chưa rõ | Câu hỏi cần xác nhận | Điều chưa được tự kết luận |
|---|---|---|
| Thế nào là đủ chứng từ cho một loại phiếu? | Ai sở hữu quy tắc, dữ kiện nào cần, cách xác nhận và ngoại lệ nào thuộc phạm vi? | Không tự bịa danh sách chứng từ hay cho mọi phiếu là đủ |
| Bắt đầu xử lý thực tế được ghi bằng sự kiện nào? | Người làm bắt đầu việc khi nào, hệ thống ghi thế nào, mở xem có luôn là bắt đầu không? | Không tự lấy hoàn tất hoặc mọi lần mở màn hình |
| Thông tin trạng thái tối thiểu cần giúp làm gì? | Ai xem, phần nào được thấy, người gửi cần hành động gì tiếp? | Không tự coi mọi người được xem mọi phiếu hoặc nhận mọi thông báo |
| Khi gửi lại sau bổ sung, dữ liệu và lần gửi liên kết ra sao? | Phải kiểm tra lại điều gì, giữ lịch sử gì, quyết định nào đã có? | Không tự coi được dùng kết quả phân cấp cũ khi số tiền đã đổi |

Không gọi mọi ví dụ chi tiết là bổ sung phạm vi. T07 đúng 20 triệu thuộc giám đốc là làm rõ một điểm biên của quy tắc đã nói “từ 20”. Nó không thêm một ngưỡng mới. Nếu sản phẩm hiện tại đưa đúng 20 triệu sang trưởng bộ phận, phần sản phẩm có lỗi so với căn cứ đó; việc bổ sung ca biên và sửa câu diễn đạt không làm bản chất sai lệch trở thành chỉ làm rõ.

Làm rõ có thể có tác động lớn. Nếu đội từng thiết kế theo một giả định chưa được xác nhận, cách hiểu được quyết định sau đó có thể cần làm lại. Cần ghi giả định ban đầu, căn cứ, tác động và quyết định, thay vì nói “chỉ làm rõ nên không cần ước lượng hoặc cập nhật kế hoạch”.

Nếu nội dung thực sự đổi từ một kết quả đã được xác nhận sang kết quả khác, không gọi làm rõ để tránh đánh giá thay đổi. Ví dụ đề nghị thay ngưỡng 20 bằng một ngưỡng khác là đổi chính sách; nó cần thẩm quyền và không được tự áp dụng trong bài.

Một hoạt động làm rõ hoàn thành khi có cách hiểu đủ cho quyết định đang chờ và phần còn mở được nêu. Nó chưa chứng minh sản phẩm đã đáp ứng cách hiểu đó. Cần cập nhật yêu cầu, mô hình, ca thử và phần thực hiện liên quan theo bằng chứng.

## 6. Khi nào cần ghi sửa lỗi?

Lỗi được xác định khi có kỳ vọng có căn cứ và bằng chứng sai lệch trong phạm vi áp dụng. Bản ghi cần giữ:

- Quy tắc hoặc yêu cầu cùng phiên bản và phạm vi.
- Bản sản phẩm, môi trường, dữ liệu và vai trò của tình huống.
- Kết quả kỳ vọng và kết quả quan sát được.
- Hiện vật đủ để xác nhận, mức tái hiện và phần còn chưa rõ.
- Tác động tới người dùng, dữ liệu, kiểm soát hoặc chỉ số.
- Công việc sửa, phạm vi kiểm tra lại và người xử lý theo phân công.

Ví dụ đã đủ để nhận sai lệch trong dữ kiện giả lập:

| Mã | Quan sát trên P1 | Căn cứ | Kết luận |
|---|---|---|---|
| F01 | 12.000.000,5 được làm tròn rồi chọn trưởng bộ phận | Số tiền phải nguyên dương, không làm tròn để hợp lệ | Không đáp ứng kiểm tra đầu vào |
| F02 | 20.000.000 đủ chứng từ được chọn trưởng bộ phận | Từ 20 triệu thuộc giám đốc | Sai ngưỡng tại chính giá trị 20 triệu |
| F03 | 20.000.000 thiếu chứng từ được tạo giám đốc rồi trả lại/xóa | Thiếu chứng từ phải trả lại trước chọn/tạo cấp | Sai thứ tự kiểm soát |
| F04 | Chờ sau sửa cấp được tính từ giao gần nhất, dù lịch sử có giao đầu | Chỉ số dùng giao đầu tới bắt đầu thực tế | Sai nghĩa phép tính; nguyên nhân kỹ thuật còn cần điều tra |

Không cần biết nguyên nhân kỹ thuật cuối cùng mới được ghi rằng hành vi quan sát không đáp ứng. Nhưng cũng không tự nhận nguồn bị mất lịch sử, lỗi do một người hay toàn hệ thống cùng sai khi bằng chứng chỉ cho một phạm vi.

Một lỗi có thể nằm trong tài liệu, thiết kế, cấu hình, mã, dữ liệu hoặc cách vận hành. Nếu tài liệu con ghi “trên 20” trong khi nguồn đúng là “từ 20”, cần sửa sự không nhất quán và xem sản phẩm/ca thử/hướng dẫn nào đã dùng bản sai. Không chỉ sửa văn bản rồi nhận hành vi sản phẩm đã đạt.

Nhãn sửa lỗi không tự xác định mức khẩn hoặc quyền triển khai ngay. Cần đánh giá tác động và điều kiện vận hành. Với vi phạm kiểm soát đang ảnh hưởng luồng thật, phải báo đúng đầu mối có thẩm quyền để quyết định xử lý phạm vi liên quan; BA không tự có quyền hủy hay dừng mọi hệ thống.

Đánh dấu phần trước từng hoàn thành không làm lỗi mới hợp lệ. Giữ lịch sử và tạo/mở việc liên kết theo quy ước; không sửa yêu cầu đúng cho khớp phần mềm hoặc xóa bằng chứng cũ để chỉ còn trạng thái xanh.

## 7. Khi nào đề nghị làm thay đổi phạm vi?

Bổ sung phạm vi xuất hiện khi cần một kết quả hoặc điều kiện mới ngoài phần đã được nhận, ví dụ:

| Đề nghị giả lập | Vì sao cần đánh giá thay đổi | Thông tin phải làm rõ |
|---|---|---|
| Thêm nhập tệp hàng loạt ngoài web của BASE-01 | Có kênh, dữ liệu và cách xử lý mới | Định dạng, kiểm tra từng phiếu, quyền, phản hồi lỗi, lịch sử và vận hành |
| Báo cáo tổng hợp tháng theo đơn vị | Có mục đích và kỳ/tập dữ liệu mới ngoài tra trạng thái cơ bản | Quyết định cần hỗ trợ, người xem, nguồn, mốc chốt và cách đối chiếu |
| Thông báo chủ động theo tần suất lựa chọn | Thêm cơ chế nhận thông tin, chưa được yêu cầu trong phần cơ bản | Người nhận, nội dung, quyền, thời điểm, giá trị và mức gián đoạn |
| Đề nghị đổi ngưỡng duyệt | Thay nội dung chính sách hiện hành, không chỉ thêm giao diện | Nhu cầu, người có quyền, tác động, hiệu lực và chuyển tiếp |
| Thêm đơn vị có cơ cấu riêng | Mở phạm vi người, danh mục, quyền và hỗ trợ | Điều kiện đơn vị mới, phụ thuộc, bộ nghiệm thu và nguồn lực |

Các ví dụ là đề nghị cần phân tích, không được coi đã chấp thuận. Riêng quy tắc trong bài tiếp tục giữ ngưỡng 20 triệu và thứ tự đã cho. Không có dữ kiện cho phép tự đổi chính sách.

Một khả năng mới có thể dùng lại thành phần hiện có nên công sức nhỏ. Nó vẫn có thể là bổ sung phạm vi nếu kết quả trước đây chưa được nhận. Ngược lại, một lỗi khó sửa vẫn là sai lệch nếu kỳ vọng vốn đã rõ. Kích thước công việc không quyết định loại.

Một phản hồi muộn không tự là phạm vi mới. Nó có thể làm lộ một lỗi hoặc khoảng trống đã có. Một đề nghị sớm cũng không tự thuộc phạm vi nếu chưa được quyết định. Thời điểm chỉ là bối cảnh cần ghi, không thay nguồn và phạm vi.

Khi việc mới đáng làm, người có quyền ưu tiên cùng đội xem giá trị, điều kiện bắt buộc, phụ thuộc, công sức, rủi ro và năng lực. Có thể đổi thứ tự, thay một phần khác, làm rõ thêm hoặc không nhận. Đừng tự thêm việc rồi giữ toàn bộ ngày và cam kết cũ như nguồn lực không đổi.

## 8. Tách một đề nghị hỗn hợp nhưng giữ mục tiêu và quan hệ

Giả định người dùng gửi đề nghị **CHG-01**:

> “Phiếu đúng 20 triệu đang tới trưởng bộ phận. Hãy sửa, giải thích rõ lúc nào bắt đầu xử lý và thêm báo cáo tổng hợp tháng theo đơn vị”.

Không nên ép toàn câu thành một loại duy nhất. Có thể ghi một hồ sơ tiếp nhận và các phần con:

| Phần | Nội dung | Phân loại ban đầu | Điều cần làm tiếp |
|---|---|---|---|
| CHG-01A | P1 giao trưởng bộ phận cho đúng 20 triệu đủ chứng từ | Sửa lỗi, nếu dữ kiện quan sát và căn cứ đúng phạm vi | Giữ bằng chứng, sửa điều kiện ngưỡng và kiểm tra các ca liên quan |
| CHG-01B | Chưa rõ sự kiện nào đại diện bắt đầu thực tế | Làm rõ định nghĩa/cơ chế ghi nhận | Quan sát công việc, xem nguồn, xác nhận với chủ quy trình/chủ dữ liệu; đánh giá phần báo cáo bị ảnh hưởng |
| CHG-01C | Báo cáo tổng hợp tháng theo đơn vị | Bổ sung phạm vi theo BASE-01 giả lập | Làm rõ mục đích, người xem, kỳ, nguồn, quyền, công sức và ưu tiên |

CHG-01B có thể phát hiện thêm lỗi. Nếu nguồn yêu cầu đã định nghĩa rõ bắt đầu mà sản phẩm dùng hoàn tất thay thế, đó là sai lệch cần ghi; không tiếp tục gọi đơn thuần làm rõ để nhẹ phần xử lý. Nếu chính định nghĩa hành vi vẫn chưa được xác nhận, cần quyết định trước khi kết luận thiết kế nào đúng.

Các phần có thể dùng chung nguồn dữ liệu hoặc task nhưng không được trộn kỳ vọng. Sửa ngưỡng không phải chờ xây báo cáo tháng nếu có thể xử lý độc lập theo kế hoạch. Báo cáo tháng cũng không tự được nhận chỉ vì đi cùng lỗi đáng sửa.

Một hồ sơ cha giữ lời đề nghị, nguồn và bối cảnh giúp khép vòng với người dùng. Các phần con giữ kết quả phân tích, trách nhiệm, tiêu chí, phụ thuộc, ước lượng và quyết định riêng. Nếu đội dùng một mục duy nhất, vẫn phải phân biệt các phần này bên trong đủ rõ để không nhầm.

Không tách thành nhiều phần chỉ để làm giảm cảm giác công sức hoặc né thẩm quyền. Khi có tác động chung, báo tổng thể cùng các phần. Nếu việc chung được ước lượng một lần, không cộng lại dưới mọi mục con.

## 9. Cây câu hỏi để phân loại có căn cứ

Có thể đi theo trình tự:

1. **Phản hồi đang nói điều gì?** Tách quan sát, kỳ vọng, giả thuyết nguyên nhân và cách giải quyết được đề nghị.
2. **Phạm vi hiện hành là gì?** Xác định phiên bản, đối tượng, vai trò, kênh và hiệu lực.
3. **Kỳ vọng có nguồn đủ rõ không?** Nếu chưa, làm rõ hoặc giải quyết xung đột; giữ phần chưa đủ căn cứ.
4. **Có bằng chứng sai lệch so kỳ vọng không?** Nếu có, ghi lỗi theo phạm vi; nguyên nhân sâu có thể tiếp tục điều tra.
5. **Đề nghị có đổi kết quả hoặc điều kiện đã được nhận không?** Nếu có, lập phần thay đổi phạm vi/chính sách cần quyết định.
6. **Có nhiều phần không?** Tách về mặt phân tích và giữ liên kết, không gán một nhãn che tất cả.
7. **Tác động và quyền tiếp theo là gì?** Phân loại xong vẫn cần kế hoạch, nguồn lực, bằng chứng và thẩm quyền phù hợp.

Một trường hợp có thể quay lại bước trước khi có thông tin mới. Nhãn ban đầu nên được ghi là tạm thời nếu chưa đủ nguồn. Khi đổi phân loại, giữ lý do và dữ kiện làm thay đổi, không xóa bản cũ như chưa từng có.

### Các tình huống dễ phân loại nhầm

| Tình huống | Cách đánh giá |
|---|---|
| Thẻ bỏ từ “nguyên”, nhưng quy tắc nguồn đã yêu cầu nguyên dương | Cần sửa mô tả thiếu; nếu sản phẩm nhận thập phân trái nguồn, có lỗi sản phẩm, không chỉ nhu cầu mới |
| Người dùng muốn có nhập tệp vì sản phẩm khác có | Cần hiểu nhu cầu; BASE-01 chưa nhận kênh này nên là ứng viên bổ sung, chưa là lỗi chỉ từ so sánh sản phẩm khác |
| Mô tả “dễ tra cứu” chưa nói báo cáo tháng, người dùng mong có tổng hợp | Cần làm rõ nội dung/căn cứ trước khi quyết có thuộc phạm vi; trong BASE-01 của bài đã xác định chỉ trạng thái cơ bản, nên tổng hợp tháng là phần thêm |
| Chủ chính sách muốn đổi ngưỡng sau khi P1 đã làm đúng ngưỡng cũ | Là đề nghị thay chính sách, không gọi P1 lỗi theo bản cũ chỉ vì mong muốn mới |
| Bộ ca có kỳ vọng sai so nguồn và sản phẩm khớp bộ ca đó | Ca xanh không chứng minh đúng; sửa sai lệch của ca/thiết kế/sản phẩm theo tác động và nguồn có quyền |
| Người xử lý không có trong danh mục vì tổ chức vừa đổi | Xác minh hiệu lực, trách nhiệm cập nhật và cơ chế; có thể là hành động vận hành, lỗi hoặc nhu cầu thay đổi, chưa kết luận từ một dòng báo |

Một câu nói như “chỉ thay một chữ” không quyết định tác động. “Trên” thành “từ” thay kết quả ở đúng 20 triệu. “Giao gần nhất” thành “giao đầu” thay số phút và ý nghĩa báo cáo. Cần xem dữ liệu và hành vi, không chỉ số ký tự sửa.

Ngược lại, không biến mọi chỉnh sửa diễn đạt thành thay đổi chức năng. Nếu ý nghĩa không đổi, có thể quản lý nhẹ theo quy ước nhưng vẫn giữ nguồn và bản cần tham chiếu. Điều đó khác với một cách viết mới che việc đổi chính sách.

## 10. Phân tích tác động không phụ thuộc duy nhất vào nhãn

Dù là làm rõ, sửa lỗi hay bổ sung phạm vi, cần xem phần bị ảnh hưởng. Độ sâu phù hợp với rủi ro và quyết định, không cần một thủ tục dài giống nhau cho mọi sửa chữ.

| Góc nhìn | Câu hỏi tác động |
|---|---|
| Nhu cầu và mục tiêu | Nội dung phục vụ kết quả nào, có đổi nhóm người hưởng hoặc sự đánh đổi không? |
| Quy tắc và quy trình | Thứ tự, nhánh, ngoại lệ, bàn giao và thẩm quyền có đổi không? |
| Dữ liệu | Trường, khóa, trạng thái, sự kiện, lịch sử hoặc ý nghĩa báo cáo có bị ảnh hưởng không? |
| Thiết kế và kỹ thuật | Thành phần, điểm nối, cấu hình, kênh hoặc phần thực hiện dùng chung nào cần xem? |
| Quyền và vận hành | Ai được xem/làm, ai duy trì danh mục, hỗ trợ và xử lý hồ sơ đang đi? |
| Kiểm tra | Kỳ vọng, ca biên, quyền, ngoại lệ và phép kiểm tra lại nào cần bổ sung hoặc sửa? |
| Chi phí và nguồn lực | Phần công việc mới, làm lại, dữ liệu, đào tạo, hỗ trợ và phụ thuộc là gì? |
| Lịch và phạm vi | Ảnh hưởng việc đang làm, cam kết, thời điểm dùng hoặc mở rộng thế nào? |
| Bằng chứng và quyết định | Bản cũ có kết luận nào cần ghi giới hạn, ai có quyền chấp thuận bước tiếp? |

Ví dụ F03 sửa thứ tự chứng từ có thể cần xem mô hình BPMN, bảng quyết định, cấu hình luồng, sự kiện, trạng thái trả lại và ca đủ/thiếu chứng từ. Nếu cách sửa tác động kênh hoặc quyền, phải xem phần đó theo thực tế, không tự khẳng định mọi thành phần đều phải viết lại.

Ví dụ báo cáo tháng cần thêm một quyết định kinh doanh được hỗ trợ, đối tượng dữ liệu, kỳ chốt, quyền và cách đối chiếu. Nó có thể dùng dữ liệu chung nhưng không phải vì thế không mất công. Cũng không tự thêm chi phí di chuyển dữ liệu khi chưa biết có cần thay dữ liệu lịch sử không; ghi câu hỏi và ước lượng có giả định.

Một lần làm rõ “bắt đầu thực tế” có thể phát hiện nguồn chưa ghi sự kiện phù hợp. Khi đó phép tính không thể được sửa đúng chỉ bằng đổi nhãn trên báo cáo. Cần cách ghi, trách nhiệm người dùng, dữ liệu và phép kiểm chứng. Đây là tác động dù điểm xuất phát là câu hỏi làm rõ.

Nếu phát hiện ảnh hưởng phần đang dùng, đánh giá hành động hiện tại theo cơ chế vận hành. Không cần chờ toàn bộ phân tích bổ sung phạm vi mới hoàn tất mới báo một vi phạm kiểm soát đã biết. Việc áp dụng biện pháp phải do đúng người có thẩm quyền trong phạm vi thực tế quyết định.

## 11. Ghi nhận, quyết định và đóng việc theo bằng chứng

Một hồ sơ thay đổi hoặc phát hiện có thể giữ:

| Trường | Nội dung |
|---|---|
| Nguồn và tình huống | Người phản hồi theo vai trò, mục tiêu công việc, bản/môi trường, dữ liệu và mốc |
| Nội dung trước và đề nghị | Kỳ vọng hiện hành, quan sát, cách làm muốn thay, phạm vi |
| Phân loại | Làm rõ, sửa lỗi, thêm/đổi phạm vi, hành động vận hành hoặc còn tạm thời; lý do |
| Căn cứ | Yêu cầu, quy tắc, mô hình, quyết định và phiên bản |
| Bằng chứng | Đầu vào, bước, dữ liệu, nhật ký và giới hạn |
| Tác động | Người dùng, dữ liệu, thiết kế, kiểm tra, nguồn lực, lịch và phụ thuộc |
| Lựa chọn | Sửa, thử, làm rõ, tách, hoãn, nhận phần mới hoặc không thực hiện |
| Quyết định | Người có quyền, nội dung được nhận, điều kiện, phạm vi và hiệu lực |
| Thực hiện/kiểm chứng | Bản sửa, ca kiểm tra lại, kết quả, hiện vật, Gap và phần chưa chạy |
| Khép vòng | Thông tin cần trả lại, trạng thái còn lại và lúc xem lại |

Các trạng thái có thể phân biệt tiếp nhận, đang phân tích, chờ quyết định, được cho phép thực hiện, đang thực hiện, chờ kiểm chứng, đã xác nhận xử lý hoặc không thực hiện theo quyết định. Đây là ví dụ quản lý, không phải quy trình bắt buộc của mọi tổ chức.

Không đóng chỉ vì đã phân loại. Một mục làm rõ có thể đóng về nội dung khi cách hiểu đã được xác nhận, nhưng công việc cập nhật/sửa còn lại phải có liên kết và trạng thái. Một mục sửa lỗi chưa được xác nhận khắc phục chỉ vì mã đã được đưa lên nhánh thử. Một đề nghị phạm vi được chấp thuận chưa là chức năng đã hoàn thành.

Nếu thay nội dung có nghĩa, giữ bản trước và bản mới theo quy ước. Ghi hiệu lực và cách xử lý hồ sơ đang đi nếu liên quan. Không dùng ngày sửa tài liệu làm ngày hiệu lực nghiệp vụ mặc định.

Nếu sửa sản phẩm để đáp ứng quy tắc vốn đúng, giữ yêu cầu và nguồn; liên kết công việc sửa với bản sản phẩm mới. Không tạo một yêu cầu mới giống yêu cầu cũ chỉ để làm như đây là giá trị phát sinh ngoài phạm vi. Cũng không xóa lịch sử yêu cầu khi có một bản thay thế.

Người dùng có thể đồng ý với bản trình diễn nhưng chưa có quyền thay chính sách hoặc cho phép mọi phạm vi vận hành. Cần ghi họ đã xác nhận phần nào, bằng chứng nào và còn quyết định gì. Một câu “đồng ý” không tự giải quyết những điều kiện bắt buộc chưa được kiểm chứng.

## 12. Ví dụ đo lường: sai dữ liệu, sai công thức hay phạm vi mới?

### Định nghĩa dùng làm căn cứ

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Sửa cấp không đặt lại mốc giao đầu. Nếu đo từng chặng, định nghĩa một chỉ số khác. Không dùng hoàn tất thay bắt đầu. Phiếu chưa bắt đầu cần số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai bằng 0.

Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện vào hàng duyệt cần đo riêng nếu xét toàn trình. Chờ của hồ sơ không tự là thời gian lao động được giải phóng.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu chưa hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số này. Mẫu số 0 thì tỷ lệ chưa xác định, không báo 0%.

### Nhật ký CHECK độc lập

Bảng sau chỉ để luyện kiểm tra kỳ vọng, **không phải kết quả P1/F01–F04 hoặc một bản sửa đã chạy thật**. Sáu mã phiếu duy nhất được gửi trong [08:00, 09:00), chốt quan sát 10:00 cùng ngày, dùng phút lịch. Mọi mốc bảng cùng ngày; dấu “—” theo trạng thái.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Trạng thái |
|---|---:|---|---|---|---|---|
| C01 | 12.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| C02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc lúc 09:15 rồi bắt đầu |
| C03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| C04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| C05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| C06 | 0 | Thiếu | — | — | — | Dừng sửa số tiền, chưa chọn cấp |

Kỳ vọng:

- C01–C04 là bốn phiếu đủ điều kiện đã giao. C02 sai cấp lần đầu, nên **1/4 = 25%**.
- C01 chờ 10 phút; C02 chờ 25 phút từ 09:05. Trung bình **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- C03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi **50 phút** tại 10:00.
- C04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc, không gán 0 hoặc xếp chưa bắt đầu.
- C05 là một lỗi giao thiếu chứng từ báo riêng. C06 chưa hợp lệ và chưa được giao.

Các tình huống phân loại:

| Đề nghị hoặc phát hiện | Cách phân tích theo BASE-01 |
|---|---|
| Báo cáo lấy 09:15 cho C02 và ra 15 phút | Sai công thức theo định nghĩa giao đầu; sửa lỗi, điều tra nguồn/cách chọn mốc |
| Nguồn không có mốc bắt đầu, chỉ có hoàn tất | Chưa thể đo đúng chờ; làm rõ cách ghi và xác định Gap so yêu cầu đã nhận, không tự dùng mốc thay |
| Người dùng hỏi C04 phải báo ở nhóm nào | Định nghĩa đã nêu dữ liệu thiếu; làm rõ cách thể hiện, nếu sản phẩm gán 0 trái định nghĩa thì có sai lệch |
| Muốn thêm thống kê tháng, lịch sử xu hướng và xuất theo đơn vị | Phần mới theo phạm vi giả lập; cần mục đích, kỳ, quyền, nguồn và quyết định |
| Muốn đổi “chờ” thành tổng từ gửi tới hoàn tất | Đây là chỉ số khác; có thể xem nhu cầu mới hoặc làm rõ cách đặt tên, không âm thầm thay phép đo cũ |

Có thể sửa một phép tính mà không thay dữ liệu nguồn nếu nguồn vẫn giữ đủ. Có thể phải bổ sung nguồn nếu sự kiện chưa có. Cần điều tra chứ không mặc định mọi phản hồi báo cáo đều là việc giao diện hoặc đều là lỗi cơ sở dữ liệu.

Mẫu nhỏ này không chứng minh cải thiện trước/sau, hiệu quả đầu tư hoặc giờ lao động giảm. Nếu đối soát bằng SQL trong dự án thật, cần lược đồ, khóa và nguồn dữ liệu thực; bài không cung cấp để tuyên bố đã chạy truy vấn.

## 13. Kiểm tra lại và thông tin quyết định theo đúng loại việc

### Với làm rõ yêu cầu

Cần có cách hiểu được người có thẩm quyền xác nhận, ví dụ đủ để áp dụng, phần còn mở và tác động. Nếu cách hiểu đó đòi thay sản phẩm, giữ công việc thực hiện và kiểm chứng liên kết. Không nói “đã làm rõ” như thể mọi hành vi đã chạy đúng.

Ví dụ, chốt sự kiện bắt đầu còn cần nguồn ghi đúng, người làm hiểu khi nào ghi, báo cáo đọc đúng và phép đối chiếu các trạng thái. Một tài liệu định nghĩa không tự tạo dữ liệu.

### Với sửa lỗi

Cần chạy lại đúng tình huống đã làm lộ sai lệch và các phần bị ảnh hưởng theo kế hoạch. Với F03, ít nhất xem thiếu chứng từ dưới và tại ngưỡng; xem các ca số tiền sai và đủ điều kiện nếu thứ tự luồng thay. Nếu thay đổi chạm quyền, dữ liệu hoặc điểm nối, bổ sung kiểm tra liên quan.

Một bộ đầu vào có thể gồm 0, số âm, số thập phân, số nguyên dương thiếu chứng từ, 19.999.999, 20.000.000 và 20.000.001 đủ chứng từ. Kết quả phải theo thứ tự và ngưỡng đã cho, không chỉ kiểm tra một màn hình cuối.

Giữ bản lỗi, công việc sửa, bản mới, kết quả và hiện vật. Một ca đạt ở bản mới không xóa việc bản cũ đã sai. Nếu lỗi ảnh hưởng dữ liệu hoặc phiếu đang xử lý, cần kế hoạch đánh giá và xử lý theo quyền riêng, không tự viết lại lịch sử để số báo cáo đẹp hơn.

### Với bổ sung phạm vi

Trước khi thực hiện cần nhu cầu, phạm vi, lựa chọn, tác động và quyết định theo cơ chế tổ chức. Trước chấp nhận cần tiêu chí và bằng chứng cho phần mới cùng phần cũ bị ảnh hưởng. Thêm nhập tệp không tự được coi đạt từ kết quả web; hai đường có thể xử lý định dạng và kiểm soát khác nhau.

Một phần mới có thể bị hoãn hoặc không nhận sau phân tích. Ghi lý do và điều kiện xem lại nếu có. Không xóa phản hồi để người đề nghị không còn biết kết quả, cũng không hứa “đợt sau chắc có” khi chưa có quyết định.

### Trả lời người đề nghị

Thông tin lại nên có điều đã hiểu, phân loại và căn cứ, quyết định, phần sẽ xử lý hoặc còn phải làm rõ, phạm vi kiểm chứng và bước tiếp theo. Đây là mẫu nội dung, không phải tin nhắn bài học đã gửi cho ai.

Ví dụ:

> Đã xác nhận trường hợp đúng 20 triệu đủ chứng từ bị giao trưởng bộ phận không phù hợp quy tắc từ 20 triệu. Phần sửa được tách khỏi đề nghị báo cáo tháng. Báo cáo tháng là ứng viên mới theo BASE-01, cần làm rõ người dùng, dữ liệu và ưu tiên. Bản sửa ngưỡng vẫn chờ kiểm chứng trên phiên bản tương ứng; chưa coi việc tiếp nhận là đã khắc phục hoặc đã nhận toàn bộ phạm vi bổ sung.

Người đề nghị cần biết “không nhận cách làm” khác với “không quan tâm nhu cầu”. Với đề nghị bỏ chứng từ để nhanh hơn, có thể giải thích vì sao không thay kiểm soát và tiếp tục xem các cách giảm nhập lặp hoặc hỗ trợ hợp lệ nếu nhu cầu có căn cứ.

## 14. Bài tập thực hành

Hãy hoàn thành phần đề trước khi xem tự đối chiếu ở mục 15. Dùng dữ liệu và phạm vi giả lập của bài; không cần tìm hợp đồng, luật hoặc sản phẩm thật.

### Bài tập 1 — Phân loại có căn cứ

Phân loại từng nội dung, nêu nguồn, điều đã biết và việc tiếp theo. Nếu chưa đủ dữ kiện, giữ nhãn tạm:

1. Thẻ story không viết chữ “nguyên”, nhưng nguồn quy tắc BASE-01 yêu cầu nguyên dương; P1 làm tròn 12.000.000,5 rồi chọn cấp.
2. Người dùng hỏi chính xác chứng từ nào đủ cho một loại phiếu mà mô tả hiện tại chưa quy định.
3. Phiếu đúng 20 triệu đủ chứng từ tới trưởng bộ phận, trái nguồn quy tắc.
4. Muốn có báo cáo tháng trong khi BASE-01 chỉ có trạng thái cơ bản và số đo đã nêu.
5. Muốn nhập tệp ngoài web đang được xét.
6. Muốn đổi ngưỡng lên 25 triệu để giảm số phiếu giám đốc nhận, chưa có quyết định chính sách.
7. Người duyệt đã đổi vị trí, danh mục chưa phản ánh; chưa biết cơ chế hay phân công có vấn đề.
8. Một người thích giao diện mới nhưng chưa có số liệu về kết quả sử dụng.

Không tự áp ngưỡng 25 triệu vào lời giải; đó chỉ là đề nghị thay chính sách cần xử lý.

### Bài tập 2 — Tách đề nghị hỗn hợp

Từ CHG-01, lập ba bản ghi con gồm nhu cầu, căn cứ, phân loại, phạm vi, kết quả mong đợi, bằng chứng còn thiếu và vai trò có quyền quyết định. Nêu các phần có thể dùng chung task hoặc dữ liệu mà không đếm công việc hai lần.

Nếu báo cáo tháng còn chưa rõ, phần sửa ngưỡng có bắt buộc phải chờ không? Nêu điều kiện để đội chọn trình tự độc lập, không tự cam kết ngày.

### Bài tập 3 — Sửa cách dùng nhãn

Một người quản lý nói:

> “Làm rõ thì không có chi phí hay tác động. Sửa lỗi thì cứ triển khai ngay, không cần xem phạm vi. Bổ sung chỉ là những việc người dùng nêu sau phát hành.”

Hãy chỉ ra vấn đề của từng câu và viết lại bằng nguyên tắc có căn cứ. Không suy nghĩa vụ thương mại hoặc quyền vận hành từ tên loại việc.

### Bài tập 4 — Chứng minh thứ tự

P1 nhận phiếu 20.000.000 đồng thiếu chứng từ, tạo giám đốc rồi trả lại và xóa cấp. Người dùng chụp màn hình cuối trống cấp và gọi đây là “chỉ cần làm rõ thông báo”.

Nêu cách phân loại, quy tắc áp dụng, hiện vật cần giữ và kết quả cần đạt sau sửa. Sau thông báo “đã sửa” chưa có phép chạy lại, trạng thái nào là phù hợp? Có được đóng vì tất cả ca đủ chứng từ đã xanh không?

### Bài tập 5 — Đối chiếu CHECK

Tính tỷ lệ sai cấp, chờ trung bình của đúng nhóm, số/tuổi chưa bắt đầu, số thiếu mốc và lỗi đầu vào. Nếu báo cáo dùng 09:15 cho C02, nó cho chờ và trung bình hai phiếu là bao nhiêu, khác kỳ vọng thế nào?

Người dùng muốn một báo cáo tháng từ cùng nguồn. Phần sửa công thức và phần tổng hợp tháng có nên được coi là cùng một lỗi không? Nêu cách liên kết mà vẫn giữ phạm vi.

### Bài tập 6 — Thiếu bản tham chiếu đáng tin

Hai tài liệu cùng được gọi là “bản đã duyệt”, một ghi từ 20 triệu, một ghi trên 20 triệu. Không có phiên bản, hiệu lực hoặc người xác nhận tra được. Sản phẩm đang dùng nhánh trưởng bộ phận tại đúng 20 triệu.

Trong bài, dữ kiện nghiệp vụ đã cho vẫn là từ 20 triệu giám đốc. Hãy nêu cách xử lý sự không nhất quán của hồ sơ dự án giả lập, bằng chứng cần tìm và cách báo mức chưa đủ căn cứ về lịch sử phê duyệt. Không tự nhận tài liệu sửa gần nhất có thẩm quyền, không làm trái quy tắc tình huống.

### Bài tập 7 — Cập nhật hiện vật và hiệu lực

Sau làm rõ, tổ chức xác nhận một định nghĩa sự kiện bắt đầu phù hợp với xử lý thực tế. Chưa có ngày hiệu lực hoặc kế hoạch chuyển trong đề. Lập bảng hiện vật bị ảnh hưởng: quy trình, yêu cầu, nguồn, dữ liệu, phép đo, ca và hướng dẫn.

Nêu điều cần chốt trước dùng bản mới và cách giữ dữ liệu cũ/mới. Có thể đổi tên cột rồi ghép mọi kỳ để tuyên bố giảm chờ không?

### Bài tập 8 — Viết phản hồi quyết định

Viết đoạn không quá 150 từ trả lời CHG-01. Phải phân biệt phần sửa lỗi, phần làm rõ, phần phạm vi mới, trạng thái bằng chứng và bước cần quyết định. Giữ đây là bản nháp nội dung trả lời, không phải tin nhắn đã gửi hoặc quyết định đã được phê duyệt.

## 15. Gợi ý tự đối chiếu

### Bài tập 1

1. Nguồn đã yêu cầu nguyên dương, nên không chỉ là nhu cầu mới. Sửa mô tả story thiếu để nhất quán; sản phẩm làm tròn và tiếp tục là lỗi theo quy tắc. Cần ca thập phân và dấu vết không chọn cấp cho đầu vào sai.
2. Làm rõ quy tắc chứng từ với chủ quy trình. Chưa có dữ kiện thì không tự bịa danh sách hoặc kết luận mọi lựa chọn hiện tại đều lỗi. Kết quả làm rõ có thể tạo tác động cần ước lượng và kiểm chứng.
3. Lỗi theo ngưỡng đã cho; chính 20 triệu thuộc giám đốc. Giữ bản/đầu vào và kiểm tra ngưỡng cùng nhánh liên quan.
4. Bổ sung phạm vi trong BASE-01 của bài. Cần mục đích, kỳ, dữ liệu, quyền và quyết định nhận/ưu tiên.
5. Thêm kênh, là ứng viên thay đổi phạm vi; phải phân tích dữ liệu, ngoại lệ, quyền và kiểm soát của đường mới.
6. Đề nghị thay chính sách, chưa được áp dụng. Cần đúng thẩm quyền, tác động và hiệu lực; bài vẫn dùng 20 triệu.
7. Hành động vận hành/điều tra ban đầu. Cần xác nhận quyết định tổ chức, thời điểm, người quản lý danh mục và cơ chế cập nhật. Sau đó có thể xác định thiếu phân công, lỗi hoặc nhu cầu thay đổi sản phẩm.
8. Phản hồi tích cực có phạm vi. Có thể lưu cùng mục tiêu và hỏi thêm nếu cần, không bắt buộc tạo story, không tự xác nhận lợi ích định lượng.

### Bài tập 2

CHG-01A khắc phục ngưỡng sai theo quy tắc hiện hành; CHG-01B làm rõ nguồn/sự kiện bắt đầu thực tế; CHG-01C thêm tổng hợp tháng. Mỗi phần giữ nguồn, kỳ vọng, bằng chứng, người có quyền và tác động riêng. Hồ sơ cha giữ yêu cầu ban đầu để thông tin lại nhất quán.

Nguồn dữ liệu hoặc task đối chiếu có thể dùng chung giữa B/C nhưng cần phạm vi rõ và không tính trùng. Sửa ngưỡng có thể được tổ chức thực hiện độc lập nếu không bị phụ thuộc thật và được đưa vào kế hoạch theo quyền. Không cần giữ lỗi chờ toàn bộ báo cáo tháng chỉ vì cùng lời đề nghị. Tuy vậy, trình tự và ngày phải xét đội, rủi ro, phần đang dùng và nghĩa vụ hiện hành, không tự hứa ngay.

### Bài tập 3

Làm rõ có thể làm lộ giả định sai hoặc cần thêm công việc; phải đánh giá tác động tương ứng. Sửa lỗi vẫn cần hiểu phạm vi, chất lượng, dữ liệu, quyền và cách triển khai; nhãn không tự cho phép bỏ kiểm tra hoặc quyền vận hành. Bổ sung được xác định bởi nội dung/phạm vi hiện hành, không phải vì thời điểm người dùng nói.

Cách viết phù hợp: “Phân loại theo nguồn, phạm vi và bằng chứng, rồi đánh giá tác động cùng thẩm quyền. Công việc nhỏ có thể xử lý nhẹ theo cơ chế, nhưng không bỏ điều kiện bắt buộc. Trách nhiệm chi phí và cam kết cần xác nhận riêng, không suy chỉ từ nhãn.”

### Bài tập 4

Dữ kiện đã xác nhận tạo cấp trước trả lại nên đó là lỗi thứ tự, không chỉ câu chữ thông báo. Số tiền hợp lệ nhưng thiếu chứng từ phải được trả lại trước chọn/tạo cấp. Màn hình cuối trống không xóa hành vi trước đó.

Giữ mã phiếu/lần gửi, đầu vào, phiên bản, sự kiện tạo cấp, trả lại/xóa và kết quả quan sát. Sau sửa phải chứng minh chưa tạo cấp ở trường hợp thiếu, đồng thời kiểm tra các nhánh bị ảnh hưởng. Thông báo sửa xong là chờ kiểm chứng; ca đủ chứng từ xanh không bù ca thiếu chứng từ. Không đóng lỗi khi bằng chứng khắc phục chưa đủ.

### Bài tập 5

C01–C04 là bốn phiếu đủ điều kiện đã giao. C02 sai lần đầu nên **1/4 = 25%**. C01 chờ 10 phút, C02 chờ 25 phút từ 09:05; trung bình hai phiếu có đủ mốc **17,5 phút**. C03 chưa bắt đầu, tuổi **50 phút**. C04 đã bắt đầu nhưng thiếu mốc. C05 là một lỗi giao thiếu chứng từ báo riêng; C06 chưa hợp lệ và chưa giao.

Dùng 09:15 cho C02 cho 15 phút thay vì 25, trung bình thành **12,5 phút**, thấp hơn đúng định nghĩa năm phút ở trung bình hai phiếu. Đó là sai phép đo, không là giảm chờ thật. Sửa cấp không xóa lỗi đầu; thiếu mốc không gán 0.

Sửa công thức là đáp ứng chỉ số đã nhận. Báo cáo tháng là kết quả mới trong phạm vi bài; không nên trộn thành một lỗi duy nhất. Có thể liên kết nguồn/task và đánh giá tổng tác động, nhưng giữ tiêu chí, quyết định và phạm vi từng phần. Mẫu không chứng minh hiệu quả sau thay đổi hay lợi ích năm.

### Bài tập 6

Hồ sơ dự án giả lập có xung đột về nguồn và lịch sử cần làm rõ. Tìm quyết định, người có quyền, nội dung/phiên bản, phạm vi và hiệu lực thực; giữ hai bản cùng tình huống đúng ngưỡng để giải thích khác biệt. Không lấy ngày sửa gần nhất hoặc nhãn tên tệp làm bằng chứng phê duyệt.

Dữ kiện bài đã rõ từ 20 triệu giám đốc, nên kỳ vọng học tập không đổi. Cần xử lý tài liệu/cấu hình/ca nếu sai với căn cứ đó và báo phần chưa xác minh về lịch sử dự án. Không tự bịa biên bản đã tồn tại, không cho hai đội dùng hai ngưỡng trong cùng phạm vi. Người có thẩm quyền phải xác nhận cách thống nhất nguồn và tác động trước quyết định áp dụng thật.

### Bài tập 7

Xem lại mô hình hoạt động bắt đầu, yêu cầu dữ liệu, người chịu ghi, hợp đồng sự kiện, ánh xạ nguồn, cấu trúc hoặc cách đọc dữ liệu nếu liên quan, công thức báo cáo, bộ ca và hướng dẫn. Cần bản được xác nhận, phạm vi, hiệu lực, hồ sơ đang đi, cách chuyển và khả năng so dữ liệu cũ/mới.

Không tự đặt ngày, không ghi đè lịch sử. Nếu sự kiện mới khác nghĩa, đổi tên cột không làm các kỳ tương đương; cần đánh dấu giới hạn, tách hoặc đo lại nền theo quyết định phù hợp. Chấp thuận cách hiểu chưa chứng minh nguồn đã thực hiện hoặc báo cáo đã đạt; cần kết quả kiểm tra đúng bản/phạm vi.

### Bài tập 8

Một bản nháp có thể là:

> Đề nghị tách CHG-01 thành ba phần. Đúng 20 triệu đủ chứng từ phải tới giám đốc theo quy tắc hiện hành; hành vi khác cần được sửa và kiểm tra lại. Định nghĩa sự kiện bắt đầu cần chủ quy trình/chủ dữ liệu xác nhận để đo chờ đúng. Báo cáo tháng là ứng viên bổ sung theo BASE-01, cần làm rõ mục đích, quyền, dữ liệu và ưu tiên. Tiếp nhận chưa là phê duyệt toàn bộ phạm vi, và thông báo sửa chưa là bằng chứng khắc phục. Sau phân tích tác động, trình đúng người quyết định kế hoạch và giữ kết quả kiểm chứng từng phần.

## 16. Kiểm tra hồ sơ trước khi quyết định bước tiếp

| Câu hỏi | Dấu hiệu cần sửa |
|---|---|
| Có nguồn và phiên bản hiện hành chưa? | Phân loại chỉ theo ý kiến, tên tệp hoặc ngày sửa gần nhất |
| Có tách kỳ vọng, quan sát, nguyên nhân và giải pháp không? | Đã khẳng định lỗi cơ sở dữ liệu chỉ từ một số hiển thị sai |
| Một đề nghị chứa nhiều loại đã được tách chưa? | Sửa lỗi phải chờ tiện ích mới, hoặc phạm vi mới tự đi theo lỗi |
| Có giữ quy tắc nguồn khi thẻ viết thiếu không? | Gọi kiểm soát đã rõ là yêu cầu mới chỉ vì AC thiếu một câu |
| Phần chưa rõ được ghi đúng chưa? | Tự quyết chứng từ, sự kiện hoặc quyền không có căn cứ |
| Nhãn có bị dùng thay tác động hoặc thẩm quyền không? | “Chỉ làm rõ” nên không xem kế hoạch, hoặc “sửa lỗi” nên tự triển khai |
| Có tiêu chí và bằng chứng để đóng chưa? | Đóng từ lời hứa, trạng thái cuối hoặc một bộ ca không bao phủ ngoại lệ |
| Có phiên bản, hiệu lực và lịch sử không? | Xóa dữ liệu cũ để khớp chính sách mới hoặc sửa yêu cầu cho hợp phần mềm sai |
| Người đề nghị có hiểu quyết định và phần chưa cam kết không? | Tiếp nhận bị hiểu thành đã đồng ý thực hiện mọi thứ |

Không cần một nghi thức nặng cho mọi chỉnh sửa. Cần mức phân tích đủ để quyết định có căn cứ, giữ đúng nội dung nghiệp vụ và tác động. Khi BA phân biệt rõ làm sáng tỏ cách hiểu, sửa một sai lệch và thêm kết quả mới, đội có thể thích ứng phạm vi mà vẫn giữ truy vết từ nhu cầu tới yêu cầu, thiết kế, kiểm tra và giá trị sau thay đổi.
