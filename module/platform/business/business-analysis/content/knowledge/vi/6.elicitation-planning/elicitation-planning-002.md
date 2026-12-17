# Lựa chọn đối tượng, cỡ mẫu và cách tuyển người tham gia

Một đợt khảo sát có thể tổ chức nhiều cuộc phỏng vấn nhưng vẫn trả lời sai câu hỏi nếu chỉ gặp những người dễ liên hệ. Ngược lại, không phải nhiệm vụ nào cũng cần khảo sát toàn bộ tổ chức. BA cần chọn **ai có thông tin liên quan, cần bao nhiêu trường hợp ở mức ban đầu và làm thế nào để tiếp cận họ mà không che mất những nhóm quan trọng**.

Trong chương Chuẩn bị khảo sát của module BUSINESS_ANALYSIS, bài này hướng dẫn thiết kế việc chọn và tuyển người tham gia theo mục đích. Kết quả hỗ trợ tìm hiểu nhu cầu, mô hình hóa BPMN, xác nhận quy tắc DMN, đặc tả và nghiệm thu, kiểm tra dữ liệu bằng SQL và đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Phân biệt tập đối tượng cần hiểu, danh sách có thể tiếp cận và mẫu thực tế tham gia.
- Chọn cách lấy mẫu phù hợp với khám phá định tính hoặc đo lường định lượng.
- Lập cỡ mẫu ban đầu có căn cứ, điều kiện bổ sung và giới hạn kết luận.
- Chuẩn bị tiêu chí sàng lọc, lời mời và phương án xử lý không phản hồi.
- Báo cáo ai đã tham gia và góc nhìn nào còn thiếu.

## 1. Bắt đầu từ câu hỏi, không bắt đầu từ số người

Trước khi hỏi “phỏng vấn bao nhiêu người”, cần làm rõ:

1. Khảo sát nhằm hiểu cách làm, nhu cầu hoặc ngoại lệ, hay nhằm ước lượng mức phổ biến?
2. Quyết định nào sẽ dùng kết quả?
3. Những khác biệt nào giữa người tham gia có thể làm thay đổi câu trả lời?
4. Cần người cung cấp trải nghiệm, tri thức chuyên môn hay quyết định có thẩm quyền?
5. Có thể tiếp cận những nguồn và nhóm nào trong thời gian hiện có?

Ví dụ, muốn hiểu vì sao hồ sơ thường phải bổ sung cần người đã trải nghiệm nhánh bổ sung, không chỉ người phê duyệt. Muốn xác nhận ngưỡng phân cấp cần đúng vai trò có thẩm quyền. Muốn đo tỷ lệ sai cấp cần dữ liệu giao việc và cấp chuẩn; số người trả lời phỏng vấn không phải mẫu số của chỉ số đó.

Một cuộc phỏng vấn có thể chứng minh một vấn đề tồn tại trong trường hợp cụ thể. Nó chưa cho biết vấn đề phổ biến đến đâu trong toàn tổ chức.

## 2. Phân biệt tập đích, khung mẫu và mẫu đạt được

| Khái niệm | Cách hiểu | Ví dụ |
|---|---|---|
| Tập đích | Nhóm mà BA cần hiểu hoặc muốn kết luận về | Người tạo, kiểm tra, duyệt hoặc dùng dữ liệu phiếu chi trong phạm vi đã chọn |
| Khung mẫu | Danh sách hoặc nguồn có thể dùng để nhận diện và liên hệ các đối tượng | Danh sách người tham gia quy trình theo vai trò, ca và đơn vị |
| Mẫu dự kiến | Những người hoặc trường hợp được lên kế hoạch chọn | Hai người đề nghị ở mỗi nhóm công việc đã xác định |
| Mẫu được mời | Những người thực tế đã nhận lời mời | Danh sách tuyển theo từng nhóm |
| Mẫu đạt được | Những người thực tế tham gia và cung cấp dữ liệu dùng được | Số cuộc hoàn thành, phân theo nhóm liên quan |

Khung mẫu có thể không bao phủ đủ tập đích. Ví dụ, danh sách người đăng nhập thường xuyên bỏ sót người ít dùng, người dùng gián tiếp và người đã ngừng gửi phiếu vì gặp khó.

Trước khi tuyển, kiểm tra nguồn danh sách, thời điểm cập nhật, phạm vi và các nhóm có thể bị thiếu. Một danh sách dài không tự bảo đảm bao phủ đúng.

### Chọn người hay chọn trường hợp?

Có thể cần cả hai. Người tham gia cung cấp trải nghiệm; hồ sơ hoặc sự kiện cụ thể cung cấp căn cứ. Một người có thể xử lý nhiều hồ sơ, còn một hồ sơ có thể đi qua nhiều người.

Không đếm mười hồ sơ của cùng một người như mười góc nhìn độc lập. Cũng không mặc định mười người kể cùng một sự cố là mười sự cố khác nhau. Định danh và đơn vị phân tích phải rõ.

## 3. Chọn người theo loại đóng góp

| Loại người tham gia | Đóng góp cần tìm | Điều không tự suy ra |
|---|---|---|
| Người trực tiếp thực hiện | Thao tác, khó khăn, thông tin dùng để làm việc và cách xử lý | Có quyền thay đổi quy tắc cho toàn tổ chức |
| Người dùng ít hoặc mới | Hướng dẫn chưa rõ, tri thức ngầm và điều kiện học cách làm | Chưa có kinh nghiệm nên ý kiến không hữu ích |
| Người dùng gián tiếp | Nhu cầu dùng trạng thái, dữ liệu hoặc kết quả | Phải đăng nhập chức năng mới được coi là người dùng |
| Chuyên gia nghiệp vụ | Khái niệm, quy tắc, ngoại lệ và nguồn xác nhận | Một người biết mọi chi tiết hoặc có mọi thẩm quyền |
| Người có quyền quyết định | Xác nhận mục tiêu, quy tắc, phạm vi hoặc lựa chọn theo phân quyền | Đại diện đầy đủ cho trải nghiệm hằng ngày của mọi nhóm |
| Người hiểu dữ liệu/hệ thống | Ý nghĩa nguồn, sự kiện, chất lượng và khả năng thực hiện | Tự được chọn định nghĩa nghiệp vụ của chỉ số |

Cần xác định vai trò cụ thể, không chỉ lấy người có chức danh gần với chủ đề. Một quản lý có thể cung cấp đầu mối nhưng chưa thay được các trường hợp mà nhóm đang cần hiểu.

## 4. Chọn cách lấy mẫu theo mục tiêu

### 4.1. Khám phá định tính

Khi cần hiểu nguyên nhân, cách làm và nhu cầu, có thể chủ động chọn người hoặc trường hợp theo tiêu chí có liên quan. Một số cách hữu ích:

| Cách chọn | Khi nào hữu ích | Giới hạn |
|---|---|---|
| Theo tiêu chí | Cần người đã thực hiện một công việc hoặc gặp một tình huống | Kết quả phụ thuộc tiêu chí và khả năng nhớ/kiểm chứng trải nghiệm |
| Có sự đa dạng | Cần hiểu khác biệt theo ca, vai trò, tần suất hoặc điều kiện sử dụng | Chưa tự đại diện tỷ lệ của từng nhóm trong tập đích |
| Trường hợp điển hình | Cần hiểu luồng phổ biến đã được xác định bằng căn cứ | Có thể bỏ sót ngoại lệ hoặc nhóm chịu tác động lớn |
| Trường hợp khác biệt hoặc bất thường | Cần hiểu lỗi, thời gian chờ dài hoặc cách làm hiếm | Không dùng để ước lượng mức phổ biến chung |
| Giới thiệu qua người tham gia | Khó tìm người nắm một công việc hoặc quan hệ gián tiếp | Mạng lưới giới thiệu có thể chỉ dẫn đến nhóm tương tự nhau |
| Thuận tiện | Cần học nhanh bước đầu từ người sẵn có | Dễ lệch theo khả năng tiếp cận; phải nêu giới hạn và bổ sung khi cần |

Có thể kết hợp các cách. Chẳng hạn, bắt đầu bằng tiêu chí vai trò và ca, rồi chọn thêm trường hợp hồ sơ bị trả lại để kiểm tra một giả thuyết. Không gọi một mẫu thuận tiện là ngẫu nhiên chỉ vì người tuyển không chủ động thiên vị.

### 4.2. Khảo sát định lượng

Khi muốn ước lượng tỷ lệ hoặc so sánh nhóm trong một tập đích, cần thiết kế cách lấy mẫu và phân tích phù hợp. Những yếu tố ảnh hưởng gồm:

- Quy mô và cấu trúc tập đích.
- Mức chính xác và độ tin cậy cần cho quyết định.
- Mức biến thiên hoặc tỷ lệ dự kiến, nếu có căn cứ.
- Số nhóm cần phân tích riêng.
- Cách chọn mẫu, mức không phản hồi và khả năng bao phủ của khung mẫu.

Mẫu xác suất đòi hỏi cơ chế chọn có xác suất xác định được, khác với việc lấy người tự nguyện trả lời một đường liên kết mở. Phân nhóm hoặc phân tầng cũng phải có cách chọn và xử lý phù hợp, không chỉ chia bảng theo chức danh.

Bài này không đặt một công thức hay một con số cỡ mẫu chung cho mọi khảo sát. Nếu quyết định cần ước lượng thống kê, phải chuẩn bị các tham số và năng lực thiết kế phù hợp. Tăng số phản hồi không tự sửa được việc thiếu một nhóm trong khung mẫu hoặc chỉ tuyển những người dễ tiếp cận.

### 4.3. Khảo sát toàn bộ không loại bỏ mọi sai lệch

Với tập nhỏ, có thể mời toàn bộ. Tuy nhiên, mời toàn bộ khác với tất cả đều tham gia. Không phản hồi, hiểu khác câu hỏi hoặc dùng nguồn dữ liệu sai vẫn có thể làm kết quả lệch.

Cần báo số được mời, số tham gia, phân bố theo nhóm và giới hạn. Không mặc định gửi đường liên kết cho mọi người là đã có kết quả đại diện toàn bộ.

## 5. Xác định cỡ mẫu ban đầu và điều kiện bổ sung

### 5.1. Với khám phá định tính

Cỡ mẫu ban đầu nên phản ánh:

- Số nhóm có khác biệt liên quan đến câu hỏi.
- Mức phức tạp của quy trình và số tình huống quan trọng.
- Chất lượng thông tin thu được từ mỗi lần trao đổi.
- Mức tác động nếu bỏ sót một nhu cầu hoặc điều kiện.
- Thời gian, khả năng tiếp cận và phụ thuộc của quyết định.

Có thể chọn một đợt nhỏ để học và kiểm tra khung câu hỏi, rồi xem lại kế hoạch. Đừng dùng ngân sách hiện có như bằng chứng rằng số người đó chắc chắn đủ.

### 5.2. Không dùng một khẩu hiệu để tuyên bố đã đủ

Một dấu hiệu hữu ích là các cuộc trao đổi sau không còn đưa ra khác biệt có ý nghĩa đối với câu hỏi và nhóm đang xét. Tuy nhiên, việc nghe lặp lại từ một nhóm đồng nhất chưa chứng minh đã hiểu nhóm chưa được gặp.

Trước khi dừng, hỏi:

- Các nhóm có tác động lớn đã có bằng chứng phù hợp chưa?
- Những tình huống có thể làm thay đổi phạm vi hoặc quy tắc đã được kiểm tra chưa?
- Có mâu thuẫn quan trọng chưa giải quyết không?
- Người mới hoặc điều kiện khác có thể đưa ra góc nhìn bị thiếu không?
- Phần chưa biết còn lại ảnh hưởng quyết định đến đâu?

Ghi lý do dừng và giới hạn. Không cần kéo dài mọi hướng khảo sát nếu thông tin bổ sung khó làm thay đổi quyết định, nhưng không che một khoảng thiếu trọng yếu bằng câu “đã đủ mẫu”.

### 5.3. Chuẩn bị tuyển thay thế

Có thể có danh sách dự phòng theo cùng tiêu chí để xử lý người không tham gia được. Cần phân biệt số người dự kiến hoàn thành với số mời và số dự phòng.

Không thay người ca B bằng người ca A chỉ vì thuận lịch nếu mục đích là hiểu điều kiện ca B. Nếu không tuyển được nhóm quan trọng, báo khoảng thiếu và xem lại kênh, thời gian hoặc mức kết luận.

## 6. Tuyển người tham gia bằng quy trình rõ

### Bước 1: định nghĩa tiêu chí đủ điều kiện

Chọn tiêu chí liên quan trực tiếp đến câu hỏi: vai trò, phạm vi công việc, tình huống đã gặp, ca hoặc cách sử dụng. Nêu cả điều kiện không phù hợp nếu cần, chẳng hạn người chỉ biết qua lời kể chưa đủ cho câu hỏi trải nghiệm trực tiếp.

Không yêu cầu thông tin cá nhân không cần thiết. Câu sàng lọc phải kiểm tra phù hợp, không dẫn người tham gia trả lời để được chọn.

### Bước 2: kiểm tra khung mẫu và kênh tuyển

Có thể dùng danh sách công việc, đầu mối quản lý hoặc kênh người tham gia thực sự tiếp cận được trong nhiệm vụ. Kiểm tra người giới thiệu có chỉ chọn người giỏi, thuận ý hoặc ít bận không. Nếu cần sự đa dạng, giải thích rõ tiêu chí cho người hỗ trợ tuyển.

### Bước 3: gửi lời mời cụ thể

Lời mời nên nêu:

- Mục đích tìm hiểu và lý do vai trò của họ liên quan.
- Nội dung, hình thức và thời lượng dự kiến.
- Thời gian hoặc cách thống nhất lịch phù hợp.
- Những gì cần chuẩn bị, nếu có.
- Cách ghi nhận và sử dụng thông tin; nếu ghi âm/hình, phải làm rõ trước.
- Người liên hệ và cách phản hồi nếu không phù hợp hoặc cần hình thức tham gia khác.

Giải thích rằng khảo sát tập trung vào công việc và nhu cầu. Không dùng lời mời như một bài kiểm tra năng lực cá nhân hoặc hứa một tính năng sẽ được xây chỉ để khuyến khích tham gia.

### Bước 4: theo dõi và điều chỉnh

Dùng trạng thái như đủ tiêu chí, đã mời, đã đồng ý lịch, hoàn thành, không phù hợp hoặc không thể tham gia. Theo dõi theo nhóm để nhận ra khoảng thiếu; không chỉ đếm tổng số đã xếp lịch.

Khi không phản hồi, có thể kiểm tra kênh và lịch rồi dùng người dự phòng phù hợp. Đừng coi không trả lời là đồng ý hoặc là bằng chứng không có nhu cầu.

### Bước 5: báo cáo mẫu đạt được

Nêu số lượng theo nhóm, cách chọn, tiêu chí, những phần không tuyển được và giới hạn. Nếu mẫu thay đổi từ kế hoạch, giải thích thay đổi có làm mất khả năng trả lời câu hỏi nào không.

## 7. Thực hành: thiết kế mẫu khảo sát phiếu đề nghị chi

### Dữ kiện nghiệp vụ

Dùng quy tắc giả lập sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các quy tắc không phải điều đem bỏ phiếu để chọn. Người tham gia giúp BA hiểu cách áp dụng, tác động và khoảng thiếu; nội dung xác nhận phải theo đúng thẩm quyền. Bài chưa cho danh mục chứng từ hoặc cơ chế ủy quyền.

### Đề bài

Mục đích đợt đầu là **khám phá định tính**: hiểu việc nộp/bổ sung, kiểm tra/giao cấp và khả năng dùng dữ liệu để theo dõi. Chưa có yêu cầu ước lượng tỷ lệ người hài lòng toàn tổ chức.

Khung mẫu giả lập gồm 48 người, các nhóm trong bảng không giao nhau:

| Nhóm | Số người |
|---|---:|
| Người đề nghị ca A, gửi thường xuyên | 12 |
| Người đề nghị ca A, gửi ít | 8 |
| Người đề nghị ca B, gửi thường xuyên | 10 |
| Người đề nghị ca B, gửi ít | 6 |
| Người tiếp nhận/kiểm tra | 4 |
| Người giữ vai trò trưởng bộ phận | 5 |
| Người giữ vai trò giám đốc | 1 |
| Người dùng báo cáo/đối soát | 2 |

“Thường xuyên” và “gửi ít” là nhãn phân nhóm do bài cung cấp, chưa có ngưỡng định lượng; trong kế hoạch thật phải làm rõ tiêu chí để sàng lọc nhất quán. Một số người đề nghị ở mỗi ca đã từng bổ sung hồ sơ; một số là người mới. Bài chưa cung cấp số lượng từng nhóm chồng lấn đó.

Ca B không phù hợp lịch họp của nhóm dự án. Người dùng báo cáo không nhập phiếu trực tiếp. Có thể tiếp cận các vai trò để mời tham gia, nhưng số người thực sự đồng ý chưa biết.

Hãy thực hiện:

1. Xác định tập đích và kiểm tra liệu khung mẫu có bỏ sót góc nhìn nào cần hỏi thêm.
2. Đề xuất mẫu ban đầu theo nhóm, giải thích mục đích và số lượng; không gọi đây là mẫu đại diện thống kê nếu chưa có thiết kế phù hợp.
3. Nêu tiêu chí chọn người mới và người từng bổ sung mà không giả định số lượng chưa được cho.
4. Chuẩn bị bốn câu sàng lọc và lời mời ngắn.
5. Nêu cách tuyển ca B và xử lý người không thể tham gia.
6. Đặt điều kiện bổ sung hoặc dừng khảo sát.
7. Giải thích vì sao mẫu người không phải mẫu số để tính tỷ lệ sai cấp.

### Tự đối chiếu: phạm vi và cỡ mẫu minh họa

Một phương án ban đầu có thể chọn:

| Nhóm | Số hoàn thành dự kiến | Căn cứ chọn |
|---|---:|---|
| Bốn nhóm người đề nghị theo ca/tần suất | 2 mỗi nhóm, tổng 8 | So sánh các điều kiện liên quan; chủ động tìm người mới và người đã bổ sung trong giới hạn khung thực tế |
| Tiếp nhận/kiểm tra | 2 | Tìm hiểu cách đánh giá hồ sơ và giao cấp, kiểm tra khả năng khác biệt cách làm |
| Trưởng bộ phận | 2 | Đi qua trường hợp dưới ngưỡng và điểm bàn giao |
| Giám đốc | 1 | Làm rõ trải nghiệm vai trò từ ngưỡng, đồng thời xác nhận phạm vi quyền với quy tắc nếu phù hợp |
| Báo cáo/đối soát | 2 | Hai vai trò dùng dữ liệu gián tiếp cần làm rõ nguồn và phép đo |
| **Tổng** | **15** | Mẫu chủ động cho khám phá, chưa phải tính toán độ chính xác thống kê |

Đây là một phương án luyện tập, không phải số lượng tối thiểu hay bảo đảm đủ. Các số trong từng nhóm không vượt khung mẫu đã cho. Có thể chọn phương án khác nếu giải thích được khả năng trả lời câu hỏi, nguồn lực và điều kiện bổ sung.

Cần hỏi thêm có nhóm hỗ trợ tra cứu, địa điểm khác, người đã ngừng dùng hoặc đối tác nào liên quan mà khung mẫu chưa có không. Không tự thêm số người cho các nhóm chưa được xác nhận tồn tại.

Trong tám người đề nghị, tìm sự kết hợp phù hợp về người mới và từng bổ sung sau sàng lọc. Các đặc điểm có thể chồng lấn: một người mới cũng có thể đã bổ sung. Không cộng chúng như các nhóm độc lập rồi làm sai tổng mẫu.

### Tự đối chiếu: sàng lọc và lời mời

Bốn câu sàng lọc có thể là:

1. Trong phạm vi đang khảo sát, anh/chị trực tiếp thực hiện phần việc nào đối với phiếu đề nghị chi hoặc dữ liệu của phiếu?
2. Anh/chị làm ca nào và điều kiện tham gia nào thuận tiện?
3. Gần đây anh/chị đã tự gửi hoặc xử lý một phiếu phải bổ sung hồ sơ chưa; có thể mô tả một trường hợp phù hợp không?
4. Anh/chị bắt đầu công việc này khi nào và thường thực hiện với tần suất nào theo tiêu chí nhóm đã thống nhất?

Nếu người dùng báo cáo không trực tiếp gửi phiếu, câu hỏi phải cho phép họ nêu công việc dùng dữ liệu, không loại họ chỉ vì không có thao tác nhập.

Lời mời minh họa:

> Nhóm BA đang tìm hiểu cách nộp, bổ sung và xử lý phiếu đề nghị chi để xác định nhu cầu cải tiến. Chúng tôi muốn trao đổi khoảng 30 phút về một trường hợp anh/chị trực tiếp thực hiện hoặc dữ liệu anh/chị sử dụng. Mục đích là hiểu công việc, thông tin và khó khăn gặp phải. Xin cho biết lịch, hình thức phù hợp và điều cần hỗ trợ; nhóm sẽ thống nhất trước cách ghi nhận, sử dụng thông tin và việc chuẩn bị hồ sơ nếu cần.

Thời lượng 30 phút là dự kiến của ví dụ, phải kiểm tra khi sắp lịch. Không tự yêu cầu cung cấp hồ sơ có thông tin không cần cho câu hỏi; sử dụng trường hợp và nguồn theo phạm vi đã được phép.

### Tự đối chiếu: tuyển và điều chỉnh

Với ca B, trao đổi qua kênh họ thực sự dùng và bố trí thời điểm phù hợp ca, hoặc cách trả lời khác được thống nhất. Người dự phòng phải giữ tiêu chí cần hiểu, không thay toàn bộ ca B bằng ca A cho đủ tổng.

Có thể chuẩn bị một số đầu mối dự phòng theo từng nhóm; họ chưa được tính là cuộc hoàn thành. Nếu vai trò duy nhất không thể tham gia, cần kiểm tra người được giao thẩm quyền phù hợp hoặc ghi giới hạn và tác động, không tự cho BA xác nhận thay.

Bổ sung mẫu khi còn thiếu nhóm quan trọng, xuất hiện khác biệt có thể đổi yêu cầu, giả thuyết chưa kiểm chứng hoặc mâu thuẫn đáng kể. Có thể dừng khi các câu hỏi trọng yếu đã có bằng chứng đủ, các nhóm/tình huống liên quan được bao phủ hợp lý và phần còn thiếu không ngăn quyết định hoặc đã có cách xử lý rõ.

Không dùng việc mọi người ở ca A nói giống nhau làm bằng chứng đã hiểu ca B. Không dùng tổng 15 người như một điều kiện kết thúc tự động.

### Tự đối chiếu: người tham gia và chỉ số vận hành

Tỷ lệ sai cấp được tính từ **phiếu**, không từ số người phỏng vấn. Một định nghĩa làm việc là:

```text
Số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn
────────────────────────────────────────────────────────────── × 100%
Tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong tập đo
```

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số đó. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; lịch sử giao hoặc bản ghi trùng cần được xử lý theo đúng định danh.

Thời gian chờ lượt giao đầu tiên được đo từ giao đến lúc người được giao bắt đầu xử lý, tính theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát. Không coi lời ước lượng của 15 người là phép tính thời gian chờ toàn kỳ.

Phỏng vấn giúp xác định định nghĩa, nguồn, tác động và giả thuyết nguyên nhân. Dữ liệu vận hành hỗ trợ đo mức độ với phạm vi và chất lượng đã kiểm tra. Hai nguồn bổ sung cho nhau, có đơn vị và giới hạn khác nhau.

## 8. Những sai lệch cần theo dõi khi tuyển

| Nguy cơ | Dấu hiệu | Cách kiểm tra hoặc giảm ảnh hưởng |
|---|---|---|
| Chỉ chọn người dễ tiếp cận | Mẫu chỉ có ca trùng lịch dự án | Kiểm tra bảng bao phủ, đổi lịch/kênh và nêu phần còn thiếu |
| Người giới thiệu chọn lọc | Chỉ có người thành thạo hoặc thuận ý | Cung cấp tiêu chí rõ, tìm trường hợp khác có liên quan |
| Tự nguyện tham gia có chọn lọc | Người có trải nghiệm rất tốt hoặc rất xấu phản hồi nhiều | Nêu cách tuyển và giới hạn; không suy ra tỷ lệ toàn tập từ đường liên kết mở |
| Không phản hồi khác nhau giữa nhóm | Một ca hoặc vai trò hầu như không tham gia | Kiểm tra lý do, điều kiện tiếp cận và tác động lên kết luận |
| Nhớ không chính xác | Kể chung, khó xác định trường hợp | Dùng hồ sơ hoặc dấu vết phù hợp để đi qua, phân biệt hồi tưởng và dữ kiện |
| Mạng lưới tương tự nhau | Người tham gia chỉ giới thiệu đồng nghiệp cùng cách làm | So với các chiều khác biệt cần hiểu và tìm nguồn bổ sung |

Không phải mọi nguy cơ đều biến thành sai lệch thực tế trong mỗi nhiệm vụ. Cần theo dõi những điểm có khả năng ảnh hưởng câu hỏi và báo cáo giới hạn thay vì che bằng một tổng số lớn.

## 9. Kiểm tra kế hoạch trước khi tuyển

- Mục tiêu là khám phá hay ước lượng; cách chọn có khớp không?
- Tập đích và khung mẫu có ranh giới cùng nguồn rõ không?
- Các nhóm, người dùng gián tiếp và tình huống quan trọng đã được cân nhắc chưa?
- Số hoàn thành dự kiến, số mời và người dự phòng đã được phân biệt chưa?
- Cỡ mẫu ban đầu có lý do và điều kiện bổ sung/dừng không?
- Tiêu chí sàng lọc có liên quan, trung tính và đủ để tuyển nhất quán không?
- Kênh/lịch có cho phép nhóm cần hiểu thực sự tham gia không?
- Báo cáo sau khảo sát sẽ nêu cách chọn, mẫu đạt được và giới hạn ra sao?

Một kế hoạch tuyển tốt giúp người đọc hiểu vì sao đã gặp những người đó và kết quả có thể được dùng đến đâu. Cỡ mẫu cần đi cùng chất lượng lựa chọn và bằng chứng thu được; số lượng tự nó không thay thế được thiết kế phù hợp với câu hỏi.