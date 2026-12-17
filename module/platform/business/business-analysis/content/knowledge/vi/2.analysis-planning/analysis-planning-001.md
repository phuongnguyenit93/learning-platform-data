# Xác định mục tiêu, phạm vi và kết quả cần bàn giao của hoạt động BA

Một kế hoạch phân tích tốt giúp nhóm biết BA đang giải quyết câu hỏi nào, cần tìm hiểu đến đâu và phải tạo ra bằng chứng gì để có thể đi tiếp. Nếu chỉ ghi “khảo sát, viết tài liệu, họp với người dùng”, kế hoạch mới mô tả hoạt động mà chưa làm rõ giá trị và điều kiện hoàn thành.

Trong chương Lập kế hoạch phân tích của module BUSINESS_ANALYSIS, bài này hướng dẫn xây dựng một bản kế hoạch BA cho tình huống phiếu đề nghị chi. Bản kế hoạch kết nối khảo sát nhu cầu, mô hình quy trình BPMN, quy tắc có thể diễn đạt bằng DMN, đặc tả và nghiệm thu yêu cầu, cùng cách đối soát và đo giá trị sau thay đổi. Không phải nhiệm vụ nào cũng cần mọi loại sản phẩm; lựa chọn bàn giao phải dựa vào quyết định mà nhóm cần đưa ra.

Sau bài học, bạn có thể:

- Phân biệt mục tiêu kinh doanh, mục tiêu phân tích, hoạt động và kết quả bàn giao.
- Xác định phạm vi BA theo câu hỏi nghiệp vụ, ranh giới quy trình và phần giao tiếp với hệ thống khác.
- Mô tả đầu ra có nội dung, người sử dụng và điều kiện chấp nhận rõ ràng.
- Lập kế hoạch ngắn có phụ thuộc, giả định và cách xử lý thay đổi phạm vi.

## 1. Bốn nội dung cần tách rõ

| Nội dung | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Mục tiêu kinh doanh | Tổ chức mong có kết quả gì sau thay đổi? | Giảm giao sai cấp và giảm thời gian chờ của phiếu đủ điều kiện |
| Mục tiêu phân tích | Hoạt động BA cần làm rõ hoặc xác nhận điều gì? | Thống nhất thứ tự kiểm tra, phân cấp duyệt và định nghĩa hai chỉ số |
| Hoạt động BA | BA sẽ làm gì để đạt mục tiêu phân tích? | Phỏng vấn, quan sát, mô hình hóa, phân tích dữ liệu và rà soát kịch bản |
| Kết quả bàn giao | Người khác sẽ nhận được gì để quyết định hoặc thực hiện? | Mô hình quy trình, bộ quy tắc, yêu cầu kèm tiêu chí nghiệm thu và đặc tả đo lường |

Một cuộc họp là hoạt động. Biên bản ghi các quy tắc đã xác nhận, câu hỏi mở và quyết định có thể là đầu ra của cuộc họp. Tuy nhiên, hoàn thành biên bản chưa tự chứng minh rằng quy tắc đã đúng hoặc nhu cầu đã được đáp ứng.

Tương tự, “hoàn thành 30 trang tài liệu” chỉ đo khối lượng đầu ra. Một bộ đặc tả ngắn nhưng giúp phát triển và kiểm thử không hiểu sai có thể phù hợp hơn. Chất lượng bàn giao phải được đánh giá bằng tính hữu ích và khả năng kiểm chứng.

## 2. Bắt đầu từ câu hỏi quyết định

Trước khi chọn kỹ thuật hoặc mẫu tài liệu, hãy làm rõ:

1. Ai cần sử dụng kết quả phân tích?
2. Người đó chuẩn bị quyết định hoặc thực hiện việc gì?
3. Điều gì hiện chưa rõ khiến họ chưa thể quyết định hoặc làm đúng?
4. Bằng chứng nào sẽ đủ để giải quyết phần chưa rõ?
5. Khi nào cần kết quả, và điều kiện nguồn lực nào đang giới hạn?

Ví dụ, nếu nhóm chuẩn bị xây chức năng giao cấp duyệt, họ cần quy tắc, trạng thái và tình huống nghiệm thu rõ ràng. Nếu nhóm chưa biết nên cải tiến khâu nào, việc đầu tiên có thể là khảo sát và đo hiện trạng, chưa phải viết ngay đặc tả chi tiết cho một phương án đã chọn.

Một nhiệm vụ BA có thể kết thúc bằng khuyến nghị chưa triển khai hoặc cần khảo sát thêm nếu bằng chứng chưa đủ. Điều đó vẫn có giá trị khi câu hỏi ban đầu và tiêu chí ra quyết định được trả lời trung thực.

## 3. Dữ kiện của tình huống phiếu đề nghị chi

Bài tập dùng các quy tắc giả lập sau:

- **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, bằng 0, âm hoặc có phần thập phân không vượt qua bước này.
- Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
- Với phiếu hợp lệ và đủ chứng từ, **trưởng bộ phận duyệt dưới 20.000.000 đồng**.
- Với phiếu hợp lệ và đủ chứng từ, **giám đốc duyệt từ 20.000.000 đồng**.
- Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là dữ kiện đã cho, không phải kết quả khảo sát một tổ chức có thật. Bài chưa cung cấp mức thời gian chờ hiện tại, danh mục chứng từ, công cụ đang dùng hoặc người có quyền xác nhận. Kế hoạch phải chỉ ra cách làm rõ các nội dung này, thay vì tự điền thành sự thật.

Đúng 20.000.000 đồng và đủ chứng từ thuộc giám đốc. Phiếu 25.000.000 đồng thiếu chứng từ phải được trả lại bổ sung, chưa chọn cấp. Hai trường hợp này cần xuất hiện trong nội dung phân tích và bằng chứng nghiệm thu.

## 4. Viết mục tiêu phân tích có thể kiểm chứng

### 4.1. Gắn mỗi mục tiêu với kết quả và bằng chứng

Có thể dùng cấu trúc:

> Làm rõ hoặc xác nhận **nội dung cần biết**, trong **phạm vi xác định**, để **người sử dụng kết quả** có thể **quyết định hoặc thực hiện**, được kiểm chứng bằng **điều kiện hoàn thành**.

Ví dụ:

> Thống nhất quy trình tiếp nhận đến giao cấp duyệt của phiếu đề nghị chi, để nhóm thực hiện và kiểm thử có cùng cách hiểu, được kiểm chứng bằng mô hình quy trình và các kịch bản bao phủ điều kiện số tiền, chứng từ và ngưỡng 20 triệu đồng.

Mục tiêu này có thể kiểm tra được mà không hứa rằng chỉ riêng việc phân tích sẽ làm quy trình vận hành nhanh hơn.

### 4.2. Bộ mục tiêu mẫu

| Mã | Mục tiêu phân tích | Bằng chứng hoàn thành |
|---|---|---|
| OBJ-01 | Thống nhất ranh giới và thứ tự xử lý từ tiếp nhận đến giao cấp duyệt | Mô hình thể hiện đầy đủ nhánh số tiền không hợp lệ, thiếu chứng từ và đủ điều kiện |
| OBJ-02 | Diễn đạt quy tắc phân cấp không mâu thuẫn và có ví dụ biên | Bộ quy tắc và ca kiểm tra xác định đúng trường hợp dưới ngưỡng, đúng ngưỡng và trên ngưỡng |
| OBJ-03 | Mô tả yêu cầu đủ rõ để phát triển và nghiệm thu trong phạm vi đã thống nhất | Yêu cầu truy được về quy tắc hoặc nhu cầu; mỗi yêu cầu có điều kiện kiểm tra phù hợp |
| OBJ-04 | Thống nhất cách đo thời gian chờ và sai cấp | Có công thức, tập phiếu, mốc thời gian, nguồn dữ liệu, cách xử lý thiếu hoặc trùng dữ liệu |
| OBJ-05 | Làm rõ phần chưa biết ảnh hưởng quyết định | Danh sách câu hỏi có người phụ trách trả lời và tác động nếu chưa được giải đáp |

Thời hạn thực hiện phải được bổ sung theo cam kết của nhiệm vụ. Không gắn một ngày tùy ý vào mục tiêu rồi coi đó là thời hạn đã được chấp thuận.

### 4.3. Phân biệt mục tiêu BA với mục tiêu hiệu quả vận hành

“Giảm thời gian chờ 30%” có thể là mục tiêu kinh doanh nếu tổ chức đã có dữ liệu nền và người có thẩm quyền xác nhận. Nó không phải một mức mặc định suy ra từ đề bài.

Trong tình huống này, BA cần xác định dữ liệu nền và hỗ trợ thống nhất mục tiêu. Kế hoạch có thể cam kết bàn giao cách đo và kết quả khảo sát; không nên cam kết mức cải thiện chưa có cơ sở hoặc nằm ngoài quyền kiểm soát của hoạt động BA.

## 5. Xác định phạm vi theo nhiều chiều

Phạm vi không chỉ là danh sách tính năng. BA cần mô tả nội dung phân tích, ranh giới và các mối liên quan phải được làm rõ.

| Chiều phạm vi | Câu hỏi | Áp dụng vào tình huống |
|---|---|---|
| Quy trình | Bắt đầu và kết thúc ở đâu? | Từ tiếp nhận phiếu đến kiểm tra điều kiện, trả lại hoặc giao cấp duyệt |
| Đối tượng nghiệp vụ | Xử lý loại thông tin hoặc hồ sơ nào? | Phiếu đề nghị chi, số tiền, chứng từ và thông tin giao duyệt |
| Quy tắc | Những quyết định nào cần phân tích? | Số nguyên dương, đủ chứng từ, dưới hoặc từ 20 triệu đồng |
| Vai trò | Ai tạo, kiểm tra, quyết định hoặc sử dụng kết quả? | Người đề nghị, hai cấp duyệt và các vai trò kiểm tra, quản lý quy trình cần xác nhận |
| Hệ thống và giao tiếp | Thành phần nào thực hiện hoặc cung cấp dữ liệu? | Công cụ tiếp nhận, giao duyệt và nhật ký; nguồn thực tế cần khảo sát |
| Dữ liệu và đo lường | Cần dữ liệu nào để kiểm tra yêu cầu và giá trị? | Mã phiếu, số tiền, trạng thái chứng từ, cấp giao thực tế và dấu thời gian |
| Thời gian và đợt bàn giao | Phân tích cho giai đoạn nào? | Theo đợt và thời hạn được thống nhất; có thể chia phần khám phá và đặc tả |

### 5.1. Bảng ranh giới mẫu

| Thuộc phạm vi phân tích | Ranh giới cần nêu |
|---|---|
| Điều kiện tiếp nhận số tiền | Làm rõ báo lỗi và thông tin cần sửa; không tự quy định cơ chế kỹ thuật chi tiết |
| Kiểm tra chứng từ và nhánh trả lại | Cần xác nhận danh mục chứng từ và vai trò kiểm tra |
| Xác định cấp duyệt | Áp dụng đúng ngưỡng và điều kiện tiên quyết đã cho |
| Giao xử lý và thông tin trạng thái cần thiết | Cần xác nhận cách nhận diện người giữ vai trò duyệt |
| Nhật ký phục vụ nghiệm thu và đo chỉ số | Chỉ ra sự kiện và dữ liệu cần ghi, cùng nguồn đối soát |

Các nghiệp vụ thanh toán ngân hàng, hạch toán và quản lý ngân sách là phần giao tiếp có thể cần ghi nhận nhưng chưa thuộc nội dung đặc tả của nhiệm vụ mẫu. Nếu một bên liên quan đề nghị bổ sung, cần đánh giá thành một thay đổi phạm vi cụ thể.

Nêu ranh giới giúp người đọc hiểu trách nhiệm và mức chi tiết. Điều đó không có nghĩa bỏ qua tác động tới hệ thống khác: BA vẫn cần mô tả thông tin đầu vào, đầu ra hoặc câu hỏi phụ thuộc có liên quan.

### 5.2. Phạm vi phân tích khác phạm vi giải pháp

**Phạm vi phân tích** nói BA cần tìm hiểu và làm rõ đến đâu. **Phạm vi giải pháp** nói giải pháp dự kiến sẽ cung cấp khả năng gì.

BA có thể phải khảo sát cách thanh toán sau phê duyệt để hiểu dữ liệu đầu ra, trong khi nhiệm vụ hiện tại chỉ đặc tả đến giao cấp duyệt. Ngược lại, có thể phân tích nhiều phương án rồi chỉ chọn một phương án để triển khai.

Cũng cần phân biệt phạm vi đợt đầu với toàn bộ sáng kiến. Một câu hỏi còn mở không nên bị biến thành yêu cầu triển khai chỉ vì đã xuất hiện trong buổi khảo sát.

## 6. Thiết kế kết quả bàn giao theo người sử dụng

Mỗi kết quả cần có nội dung, người dùng, điều kiện chấp nhận và phụ thuộc. Có thể gom nhiều kết quả trong một tài liệu hoặc kho chung; không cần một tệp riêng cho mỗi dòng bảng.

| Mã | Kết quả bàn giao | Người sử dụng chính | Điều kiện chấp nhận |
|---|---|---|---|
| DEL-01 | Bản mô tả mục tiêu, phạm vi, giả định và câu hỏi mở | Chủ quy trình, người quản lý công việc, nhóm BA | Mục tiêu và ranh giới rõ; giả định tách khỏi dữ kiện; biết ai xử lý từng câu hỏi |
| DEL-02 | Mô hình quy trình cùng diễn giải trạng thái và trách nhiệm | Người vận hành, nhóm phát triển, kiểm thử | Không giao cấp khi số tiền sai hoặc thiếu chứng từ; các nhánh và vai trò nhất quán |
| DEL-03 | Bộ quy tắc và ví dụ quyết định | Chủ quy trình, phát triển, kiểm thử | Đúng ngưỡng 20 triệu; bao phủ điều kiện tiên quyết; không có kết quả mâu thuẫn cho cùng điều kiện |
| DEL-04 | Yêu cầu và tiêu chí nghiệm thu có truy vết | Phát triển, kiểm thử và đại diện nghiệp vụ | Mỗi yêu cầu có nguồn hoặc lý do; tiêu chí kiểm tra được; bao phủ ca biên và ca không đủ điều kiện |
| DEL-05 | Đặc tả đo lường và đối soát dữ liệu | Chủ quy trình, nhóm dữ liệu, vận hành | Công thức, thời điểm, đơn vị dòng, tập đo và dữ liệu cần thu thập được định nghĩa rõ |
| DEL-06 | Gói rà soát và bản ghi quyết định | Người có thẩm quyền xác nhận phạm vi và quy tắc | Phân biệt nội dung được chấp nhận, cần sửa và còn mở; ghi người xác nhận cùng điều kiện tiếp theo |

Chủ quy trình và người có quyền chấp nhận là vai trò dự kiến cần xác nhận. BA có thể điều phối rà soát nhưng không tự nhận quyền quyết định quy tắc hoặc chấp nhận thay cho người được giao thẩm quyền.

### 6.1. Điều kiện hoàn thành phải kiểm tra được

“Quy trình đầy đủ” là phát biểu khó đánh giá nếu không có tiêu chí. Có thể cụ thể hóa bằng các câu hỏi:

- Có bước kiểm tra số nguyên dương trước các quyết định khác không?
- Nhánh thiếu chứng từ có trả lại trước khi chọn cấp không?
- Trường hợp đúng 20 triệu đồng có đến giám đốc không?
- Các kịch bản nghiệm thu có chứng minh cả hành vi được phép và hành vi bị chặn không?
- Các mốc thời gian để đo chờ có dữ liệu nguồn xác định không?

Một tài liệu đã được gửi không đồng nghĩa đã được chấp nhận. Một tài liệu được chấp nhận có điều kiện phải ghi rõ điều kiện còn lại và ảnh hưởng tới công việc tiếp theo.

### 6.2. Truy vết để tránh bàn giao thiếu hoặc dư

| Mục tiêu | Kết quả liên quan | Ví dụ bằng chứng |
|---|---|---|
| OBJ-01 | DEL-01, DEL-02 | Sơ đồ và diễn giải thống nhất điểm bắt đầu, kết thúc, các nhánh trả lại |
| OBJ-02 | DEL-03, DEL-04 | Ca đúng ngưỡng và ca trên ngưỡng nhưng thiếu chứng từ |
| OBJ-03 | DEL-02, DEL-03, DEL-04 | Người phát triển và kiểm thử cùng xác định được kết quả mong muốn |
| OBJ-04 | DEL-05 | Có thể tính lại chỉ số từ dữ liệu mẫu theo cùng định nghĩa |
| OBJ-05 | DEL-01, DEL-06 | Câu hỏi mở có người phụ trách và quyết định xử lý |

Nếu một đầu ra không phục vụ mục tiêu hoặc người dùng cụ thể, cần xem lại mức cần thiết. Nếu một mục tiêu không có bằng chứng tương ứng, kế hoạch đang thiếu kết quả bàn giao.

## 7. Đưa việc đo giá trị vào kế hoạch từ đầu

Yêu cầu “đo thời gian chờ và tỷ lệ sai cấp” cần được cụ thể hóa trước khi thu thập dữ liệu.

Một định nghĩa làm việc cho nhiệm vụ mẫu là:

- **Thời gian chờ lượt giao đầu tiên:** từ lúc giao cấp duyệt đến lúc người được giao bắt đầu xử lý lượt đó, tính theo thời gian trôi qua. Các lượt chưa bắt đầu xử lý phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ được giao lần đầu khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa được giao không thuộc mẫu số của chỉ số sai cấp này. Khi mẫu số bằng 0, báo chưa có dữ liệu để tính thay vì ghi 0%.

Đặc tả đo lường cần làm rõ thêm:

- Một phiếu hoặc một lượt giao được nhận diện bằng khóa nào?
- Thời điểm nào được ghi, bởi nguồn nào và theo múi giờ nào?
- Nếu giao lại hoặc bản ghi bị gửi trùng, cách tính có giữ đúng đơn vị đo không?
- Nếu thiếu thời điểm hoặc dữ liệu đến muộn, xử lý và báo cáo thế nào?
- Kỳ dữ liệu nền và kỳ sau thay đổi có so sánh được không?
- Có cần chỉ số riêng cho bổ sung hồ sơ và thời gian toàn hành trình không?

SQL có thể giúp kiểm tra tính duy nhất, đối chiếu cấp chuẩn và tính thời gian, nhưng phải có định nghĩa đúng trước khi viết truy vấn. Nhiệm vụ BA có thể bàn giao đặc tả dữ liệu và cách kiểm chứng trước khi hệ thống mới được triển khai; khi đó chưa thể bàn giao kết quả cải thiện thực tế.

## 8. Lập lịch theo phụ thuộc và điều kiện sẵn sàng

Dưới đây là lịch **minh họa cho một bài tập nhỏ trong năm ngày làm việc**, giả định người cần trao đổi và dữ liệu mẫu đều sẵn có. Đây không phải ước lượng áp dụng cho mọi dự án.

| Ngày tương đối | Công việc chính | Đầu ra hoặc mốc kiểm tra | Phụ thuộc |
|---|---|---|---|
| Ngày 1 | Làm rõ mục tiêu, người dùng kết quả, ranh giới và nguồn thông tin | DEL-01 bản nháp, câu hỏi ưu tiên | Có người giao nhiệm vụ và đầu mối nghiệp vụ |
| Ngày 2 | Khảo sát luồng và vai trò, phân biệt hiện trạng với quy trình mong muốn | DEL-02 bản nháp | Có người hiểu quy trình và bằng chứng hiện trạng phù hợp |
| Ngày 3 | Làm rõ quy tắc, yêu cầu và trường hợp biên | DEL-03, DEL-04 bản nháp | Có người xác nhận quy tắc và danh mục chứng từ |
| Ngày 4 | Định nghĩa dữ liệu, chỉ số, truy vết và kiểm tra chéo | DEL-05 cùng danh sách điểm chưa thống nhất | Có cấu trúc hoặc mẫu dữ liệu đủ để kiểm tra |
| Ngày 5 | Rà soát chung, xử lý phản hồi và ghi quyết định | Gói bàn giao cùng DEL-06 | Các vai trò chấp nhận tham gia và phản hồi |

Không nên đặt toàn bộ rà soát vào ngày cuối. Các bản nháp cần được trao đổi sớm để phát hiện hiểu sai khi chi phí sửa còn thấp.

Nếu ngày 3 chưa có danh mục chứng từ, có thể tiếp tục phân tích nhánh “thiếu/đủ” ở mức khái niệm, đồng thời đánh dấu phần chưa đủ để đặc tả chi tiết. Không ghi “đã hoàn thành kiểm tra chứng từ” khi nội dung quyết định còn thiếu.

## 9. Thực hành lập kế hoạch BA

### Đề bài

Bạn được giao chuẩn bị kết quả BA cho quy trình phiếu chi trong năm ngày làm việc của một bài tập nhỏ. Dùng đúng các quy tắc ở phần 3. Công cụ triển khai chưa được lựa chọn, danh mục chứng từ chưa được cung cấp và người có quyền chấp nhận cuối cùng chưa được chỉ định.

Dữ liệu sau dùng để kiểm tra độ bao phủ của kế hoạch và bộ tiêu chí nghiệm thu. Đây là dữ liệu giả lập; dấu phẩy trong P03 là dấu thập phân.

| Mã phiếu | Số tiền, đồng | Đủ chứng từ |
|---|---:|---|
| P01 | 0 | Có |
| P02 | -100 | Có |
| P03 | 20.000.000,5 | Có |
| P04 | Thiếu giá trị | Có |
| P05 | 19.999.999 | Có |
| P06 | 20.000.000 | Có |
| P07 | 25.000.000 | Không |
| P08 | 10.000.000 | Không |

Hãy bàn giao một bản kế hoạch ngắn gồm:

1. Hai đến bốn mục tiêu phân tích có thể kiểm chứng, tách khỏi mục tiêu hiệu quả vận hành.
2. Phạm vi phân tích, ranh giới giao tiếp và những nội dung cần xác nhận.
3. Ba đến năm gói kết quả bàn giao, có thể gom các DEL ở phần 6; mỗi gói ghi người sử dụng và điều kiện chấp nhận.
4. Thứ tự công việc và phụ thuộc quan trọng trong năm ngày.
5. Kết quả mong muốn của tám phiếu để chứng minh bộ nghiệm thu bao phủ quy tắc.
6. Cách xử lý đề nghị mới vào ngày 4: “bổ sung luôn tích hợp thanh toán ngân hàng”.

Không cần đặc tả giao diện hoặc viết chương trình. Hãy tập trung vào câu hỏi cần giải quyết và bằng chứng để xác nhận kết quả BA.

### Tự đối chiếu: mục tiêu và phạm vi

Một câu trả lời đạt yêu cầu có thể chọn ba mục tiêu: thống nhất quy trình và trách nhiệm; làm rõ quy tắc kèm tiêu chí nghiệm thu; xác định cách đo thời gian chờ và sai cấp. Mỗi mục tiêu phải có bằng chứng tương ứng trong gói bàn giao.

Phạm vi hợp lý là từ tiếp nhận đến trả lại hoặc giao cấp duyệt, cùng dữ liệu phục vụ kiểm tra và đo. Cần ghi rõ danh mục chứng từ, đầu mối chấp nhận và công cụ hiện tại là thông tin chưa có. Kế hoạch phải dành hoạt động và người phụ trách để làm rõ; không biến chỗ trống thành giả định được xác nhận.

Các kết quả có thể gom thành bốn gói: mục tiêu/phạm vi/câu hỏi mở; quy trình và quy tắc; yêu cầu cùng tiêu chí nghiệm thu; đặc tả đo lường và bản ghi rà soát. Điều kiện chấp nhận vẫn phải giữ được dù gom thành ít tài liệu hơn.

### Tự đối chiếu: độ bao phủ nghiệm thu

| Phiếu | Kết quả cần được mô tả và kiểm tra |
|---|---|
| P01 | Số tiền không phải số nguyên dương; chưa chuyển duyệt |
| P02 | Số tiền âm, không hợp lệ; chưa chuyển duyệt |
| P03 | Có phần thập phân, không hợp lệ; không làm tròn ngầm để chuyển duyệt |
| P04 | Thiếu số tiền, không hợp lệ; chưa chuyển duyệt |
| P05 | Hợp lệ, đủ chứng từ; trưởng bộ phận |
| P06 | Hợp lệ, đủ chứng từ; giám đốc |
| P07 | Số tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung, chưa chọn cấp |
| P08 | Số tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung, chưa chọn cấp |

P07 và P08 cho thấy thiếu chứng từ phải được xử lý trước phân cấp, ở cả hai phía của ngưỡng tiền. Bộ dữ liệu này chưa kiểm tra mọi ngoại lệ của một hệ thống thật; các tình huống như gửi lại sau bổ sung hoặc thay đổi người giữ chức danh cần khảo sát thêm theo phạm vi cụ thể.

### Tự đối chiếu: đề nghị thay đổi phạm vi

Đề nghị tích hợp thanh toán ngân hàng làm thay đổi đối tượng phân tích, hệ thống liên quan, dữ liệu, bên xác nhận và khối lượng nghiệm thu. Cần ghi nhận thành đề nghị cụ thể rồi:

1. Làm rõ nhu cầu và kết quả mong muốn của phần tích hợp.
2. Đánh giá tác động lên mục tiêu, bàn giao, phụ thuộc và lịch năm ngày.
3. Trình các lựa chọn cho người có thẩm quyền: tách đợt, đổi ưu tiên, điều chỉnh thời hạn hoặc thay phạm vi.
4. Cập nhật kế hoạch sau quyết định và thông báo phần bị ảnh hưởng cho người sử dụng kết quả.

BA có thể khảo sát sơ bộ để làm rõ tác động. Không âm thầm nhận thêm toàn bộ nội dung vào lịch cũ hoặc tự từ chối chỉ vì không có trong bản nháp ban đầu. Quyết định cần dựa trên giá trị và khả năng thực hiện, với thẩm quyền được xác định.

## 10. Kiểm tra bản kế hoạch trước khi sử dụng

Một bản kế hoạch sẵn sàng để trao đổi và xác nhận khi người đọc trả lời được:

- Vì sao cần phân tích, và kết quả hỗ trợ quyết định nào?
- Phạm vi bắt đầu, kết thúc và giao tiếp với phần khác ở đâu?
- Mỗi đầu ra phục vụ ai và được chấp nhận bằng điều kiện nào?
- Dữ kiện, giả định và câu hỏi mở đã được phân biệt chưa?
- Thứ tự công việc có phản ánh phụ thuộc và thời gian phản hồi không?
- Ai có quyền xác nhận quy tắc, phạm vi và kết quả bàn giao?
- Cách đo giá trị đã được chuẩn bị, và mức cải thiện kỳ vọng có căn cứ chưa?
- Nếu xuất hiện đề nghị mới, kế hoạch sẽ được đánh giá và cập nhật bằng cách nào?

Kế hoạch BA cần được điều chỉnh khi hiểu biết thay đổi. Sự rõ ràng về mục tiêu, ranh giới và bằng chứng hoàn thành giúp việc điều chỉnh có căn cứ, đồng thời giữ các hoạt động khảo sát, mô hình hóa, đặc tả và đối soát phục vụ đúng nhu cầu.