# Thu thập phản hồi định tính cùng dữ liệu vận hành

Một báo cáo cho thấy thời gian chờ trung bình 20 phút, nhưng người dùng nói “phiếu của tôi bị bỏ quên”. Hai thông tin này chưa chắc mâu thuẫn: số trung bình có thể chỉ tính những phiếu đã được bắt đầu, còn người dùng đang nói về một phiếu vẫn nằm trong hàng đợi. Một ý kiến “hệ thống chậm” cũng có thể nói về nhập liệu, phản hồi màn hình, chờ người duyệt hoặc toàn bộ hành trình. Nếu không làm rõ, nhóm có thể sửa sai vấn đề.

Đánh giá giải pháp cần kết hợp **dữ liệu vận hành về điều đã xảy ra** với **phản hồi định tính về trải nghiệm, bối cảnh và cách người dùng hiểu kết quả**. Hai nguồn giúp đặt và kiểm tra các câu hỏi khác nhau. Không dùng vài ý kiến để thay phép đếm, cũng không dùng một số tổng thuận lợi để bác bỏ một khó khăn cụ thể.

Bài học thuộc chương **Đánh giá giải pháp** của BUSINESS_ANALYSIS. Nội dung nối khảo sát nhu cầu, quy trình và quy tắc với đo lường, đối soát, đặc tả điều chỉnh và đánh giá sau thay đổi. Mọi bộ dữ liệu, cuộc phỏng vấn, lời phát biểu, quan sát và kết quả bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có người dùng thật được phỏng vấn, dữ liệu sản xuất được truy vấn hoặc một cải thiện thực tế được xác nhận trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Xác định câu hỏi đánh giá và chọn nguồn có khả năng trả lời từng phần.
- Thu phản hồi theo tác vụ, vai trò và tình huống cụ thể, tránh dẫn người tham gia đến một đáp án mong muốn.
- Định nghĩa dữ liệu vận hành theo khóa, nhóm, mốc và mức đầy đủ phù hợp.
- Nối một trường hợp phản hồi với dữ kiện vận hành mà vẫn giữ bối cảnh và giới hạn.
- Phân tích chủ đề định tính, giữ ý kiến khác biệt và phân biệt số người với số lượt nhắc.
- Xử lý các nguồn đồng thuận, bổ sung, trái chiều hoặc còn thiếu bằng chứng.
- Chuyển phát hiện thành hành động có người chịu trách nhiệm, tiêu chí kiểm chứng và kế hoạch theo dõi.

## 2. Các nguồn trả lời những câu hỏi khác nhau

| Nguồn | Có thể giúp biết | Không tự chứng minh |
|---|---|---|
| Dữ liệu tác nghiệp/lịch sử | Phiếu nào, trạng thái nào, mốc nào, cấp nào được ghi trong phạm vi nguồn | Người dùng đã hiểu gì, vì sao họ làm vậy hoặc dữ liệu nguồn không bao giờ thiếu |
| Nhật ký giao tiếp | Lần gửi/nhận, kết quả kỹ thuật và khóa liên quan | Con người đã đọc thông báo hoặc tác động nghiệp vụ cuối đã hoàn tất |
| Phỏng vấn | Trải nghiệm được kể lại, mục đích, cách diễn giải, điều kiện và điều người dùng coi là quan trọng | Tần suất toàn bộ tổ chức hoặc nguyên nhân đã được xác nhận |
| Quan sát tác vụ | Người tham gia thực hiện/hiểu một tác vụ trong điều kiện quan sát thế nào | Mọi hành vi thường ngày của mọi người dùng |
| Khảo sát | Câu trả lời cho cùng câu hỏi trong nhóm tham gia, có thể mô tả theo mẫu số rõ | Tự động đại diện mọi người, làm được tác vụ hoặc tác động nhân quả |
| Yêu cầu/quy trình/chính sách | Kết quả, quyền và giới hạn được kỳ vọng | Sản phẩm đã thực thi đúng hoặc thực tế phù hợp mọi giả định |

Tính “khách quan” không đến chỉ từ việc dữ liệu nằm trong máy. Một sự kiện được đặt tên bắt đầu xử lý có thể chỉ là tải danh sách. Một bảng báo cáo có thể bỏ phiếu pending. Một mã thành công có thể xác nhận tiếp nhận mà chưa xác nhận áp dụng. Cần đọc đúng nghĩa và kiểm tra nguồn.

Phản hồi cũng không chỉ có giá trị khi xác nhận được bằng log. Người dùng có thể nêu nhu cầu chưa được đo, như không biết ai đang chịu trách nhiệm hoặc mất công nhập lại. Khi không có dữ liệu tương ứng, kết luận là cần tìm hiểu hoặc thiết kế phép đo, không phải trải nghiệm đó không tồn tại.

## 3. Bắt đầu bằng câu hỏi đánh giá có thể dẫn đến hành động

Một câu “người dùng có hài lòng không?” quá rộng để biết phải giữ hoặc sửa điều gì. Có thể tách thành:

- Người lập hiểu kết quả gửi và biết bước tiếp theo không?
- Phiếu đủ điều kiện có đi đúng cấp và được bắt đầu trong điều kiện công việc cần thiết không?
- Người duyệt tìm được phiếu thuộc trách nhiệm không; nhóm nào còn chờ?
- Người xem báo cáo có hiểu số liệu đúng phạm vi và truy về trường hợp cụ thể không?
- Khó khăn nằm ở thiết kế, dữ liệu, quyền, cách tổ chức công việc hay phần còn chưa rõ?

Với mỗi câu, ghi quyết định sẽ được hỗ trợ. Ví dụ cần xác định có sửa bộ lọc mặc định, làm rõ thông điệp, cải thiện dữ liệu hay phân bổ nguồn lực. Nếu chưa có quyền/ngưỡng quyết định, ghi cần xác nhận, không tự dùng lời khen hoặc một tỷ lệ để mở rộng giải pháp.

### Hồ sơ câu hỏi mẫu

| Mã | Câu hỏi | Nguồn ban đầu | Điều cần kiểm tra tiếp |
|---|---|---|---|
| E1 | Vì sao người dùng nói một số phiếu bị bỏ lại? | Phỏng vấn người lập/người duyệt; trạng thái hàng đợi | Có phiếu pending nào, thuộc ai, có nhìn thấy được trong tác vụ không? |
| E2 | Phản hồi gửi phiếu có gây hiểu nhầm thành đã duyệt không? | Lời người lập; nội dung bản thử | Nghĩa trạng thái, hành vi tiếp theo và phạm vi ảnh hưởng |
| E3 | Báo cáo có phản ánh sai cấp ban đầu không? | Ý kiến người xem; lịch sử phân công | Cùng nhóm/mốc/công thức và đầu ra hiển thị |
| E4 | Nhập lại dữ liệu có tạo công việc thừa không? | Kể lại và đi qua tác vụ | Trường, nguồn, lý do, quyền và công sức thực tế |

Đây là các câu hỏi giả lập của bài, không phải kết luận đã có lỗi hay một danh sách thay đổi đã được phê duyệt.

## 4. Cơ sở nghiệp vụ của tình huống xuyên suốt

Quy trình duyệt phiếu dùng đồng Việt Nam và có thứ tự bắt buộc:

1. Kiểm tra số tiền là **số nguyên dương**; không tự làm tròn số thập phân.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với tiền hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp chưa phải quyết định đã duyệt. Đúng cấp cũng chưa chứng minh một cá nhân cụ thể có quyền với phiếu. Chính sách danh tính, đơn vị và ủy quyền cần căn cứ riêng nếu thuộc phạm vi thực hiện. Không tự tạo chúng từ ngưỡng tiền.

0, số âm hoặc 1,5 đồng không đi tiếp theo quy tắc. Tiền 19.999.999 đồng hợp lệ nhưng thiếu chứng từ vẫn phải bổ sung trước chọn cấp. Đúng 20.000.000 đồng đủ chứng từ thuộc giám đốc. Dấu chấm tách hàng nghìn, 1,5 là số thập phân; chuỗi nhập và chuẩn hóa giá trị cần được làm rõ theo kênh thật.

Trong bài, giả định một giải pháp mới hỗ trợ gửi/bổ sung, hàng đợi và báo cáo. Phạm vi đánh giá là người dùng thuộc hai đơn vị DV-A/DV-B trên phiên bản giả lập PH-APP 1.0. Chưa có dữ liệu trước thay đổi, mục tiêu chờ định lượng hoặc quyết định mở rộng được cung cấp. Các mốc/nguồn cụ thể được đặt ra để tự giải bộ dữ liệu, không mô tả sản phẩm đang chạy thật.

Những ca hoàn tiền, Fit-Gap CRM, lựa chọn nhà cung cấp và giao hàng là các tình huống độc lập. Chúng không bổ sung phiếu, người tham gia hoặc mẫu số cho tình huống này.

## 5. Lập kế hoạch thu thập hai nguồn cùng một mục đích

Một kế hoạch có thể ghi:

| Thành phần | Nội dung cần xác định |
|---|---|
| Câu hỏi/quyết định | Cần biết điều gì để lựa chọn hành động nào? |
| Phạm vi | Phiên bản, đơn vị, vai trò, kênh, loại phiếu và khoảng thời gian |
| Dữ liệu vận hành | Tập kỳ vọng, khóa, trạng thái, mốc, nguồn và mức đầy đủ |
| Phản hồi định tính | Vai trò/tình huống cần gặp, cách mời và lý do chọn |
| Hướng hỏi/quan sát | Tác vụ, ví dụ cụ thể, ý kiến thuận lợi/trái chiều và điều cần làm rõ |
| Cách liên kết | Mã trường hợp, mã phiếu hoặc liên kết có quyền phù hợp; nguồn nào không thể nối? |
| Cách phân tích | Công thức, chủ đề, trường hợp khác biệt và mức chắc chắn |
| Trách nhiệm | Người thu, chủ dữ liệu, người phân tích, kiểm chứng và quyết định |
| Giới hạn | Người chưa tham gia, nguồn chưa có, dữ liệu thiếu và cách tránh suy rộng |

Không cần ghép danh tính cá nhân vào mọi dòng vận hành. Có thể dùng mã nghiên cứu và tham chiếu trường hợp phù hợp quyền, giữ chi tiết không cần thiết ra khỏi bảng phổ biến rộng. Ghi rõ mục đích sử dụng, người được xem và cách trích dẫn/ghi chép đã được thống nhất với người tham gia theo cơ chế thực tế.

Nếu dự định ghi âm hoặc dùng câu nói gắn danh tính, cần xác nhận cách thực hiện và sử dụng phù hợp; không mặc định quyền thu mọi nội dung vì có cuộc phỏng vấn. Nhiều câu hỏi có thể giải được bằng ghi chép theo tác vụ và mã trường hợp, không cần sao chép toàn bộ dữ liệu cá nhân hoặc chứng từ.

### Chọn thời gian thu thập có ý nghĩa

Phản hồi có thể thu sau một tác vụ, sau một giai đoạn sử dụng hoặc khi có ngoại lệ. Ghi thời điểm và khoảng người tham gia đang nói tới. Không so cảm nhận “tháng trước” với dữ liệu một giờ hôm nay như thể cùng nhóm.

Cần biết có thay đổi bản/cấu hình hoặc hỗ trợ trong giai đoạn hay không. Một ý kiến trước sửa có thể đúng lúc đó nhưng không phản ánh bản sau; nó vẫn có giá trị lịch sử và cần liên kết đúng phiên bản.

## 6. Chọn người tham gia theo tình huống, không chỉ theo người sẵn lòng

Đánh giá cần hiểu các trải nghiệm có ý nghĩa, gồm đường thuận lợi, trả bổ sung, pending, sai rồi sửa và dữ liệu thiếu. Người có nhiều lời khen hoặc phản đối đều không tự đại diện toàn nhóm.

Có thể chọn có chủ đích để bao phủ:

- Các vai trò tạo, duyệt, xem báo cáo và hỗ trợ.
- Nhóm công việc/đơn vị có điều kiện khác nhau.
- Người hoàn thành thuận lợi, cần trợ giúp hoặc bị chặn.
- Trường hợp theo số liệu cần tìm hiểu, cùng trường hợp khác biệt để kiểm tra giả thuyết.

Cách chọn theo vấn đề là hữu ích để hiểu vấn đề, nhưng không dùng mẫu đó ước lượng tỷ lệ vấn đề của toàn tổ chức. Nếu chỉ mời người có phiếu chờ lâu, không thể lấy tỷ lệ họ bất mãn làm tỷ lệ chung.

Trong bài, giả định mời 10 người có chủ đích, có tám người tham gia phỏng vấn: bốn người lập I01–I04, ba người duyệt I05–I07, một người xem báo cáo I08. Hai người chưa tham gia không được gán đồng ý hoặc phản đối. Chưa có dữ liệu về mọi người dùng của hai đơn vị, nên không suy tám cuộc phỏng vấn là một cuộc điều tra toàn bộ.

Các con số chỉ mô tả quá trình thu thập. Tỷ lệ tham gia 8/10 = 80% không phải mức hài lòng hoặc mức sẵn sàng. Muốn so vai trò/đơn vị, phải biết từng nhóm đã được đại diện thế nào và phần nào còn chưa có tiếng nói.

## 7. Hỏi theo trải nghiệm, rồi kiểm tra cách hiểu

Có thể dùng một hướng trao đổi:

1. Mời người tham gia kể lần gần nhất thực hiện tác vụ liên quan.
2. Làm rõ điểm bắt đầu, mục đích, điều kiện và kết quả họ nhận biết.
3. Hỏi bước thuận lợi, bước khó, điều họ đã làm tiếp và hỗ trợ nếu có.
4. Xin một trường hợp/mã được phép dùng để nối dữ kiện khi cần.
5. Tách điều họ thấy trực tiếp với suy đoán về nguyên nhân hoặc người khác.
6. Hỏi điều kiện nào sẽ giải quyết được khó khăn và trường hợp nào họ không gặp vấn đề.
7. Diễn giải lại ý chính để kiểm tra có hiểu đúng, không biến nó thành một phê duyệt thiết kế.

| Câu hỏi dễ dẫn dắt | Cách hỏi trung tính hơn |
|---|---|
| “Email nhắc giúp anh/chị xử lý nhanh hơn đúng không?” | “Anh/chị biết có phiếu mới bằng cách nào? Sau đó làm gì?” |
| “Vì sao anh/chị không chịu dùng bộ lọc?” | “Lần đó anh/chị tìm phiếu thế nào, điều gì thấy/không thấy?” |
| “Màn hình mới nhanh hơn bao nhiêu?” | “Khi nói nhanh/chậm, anh/chị đang nói về đoạn nào? Có trường hợp gần đây không?” |
| “Báo cáo đúng rồi, còn thắc mắc gì?” | “Số nào anh/chị dùng để quyết định? Có phần nào không khớp công việc hoặc khó giải thích?” |
| “Nếu thêm nút thì sẽ hài lòng chứ?” | “Kết quả nào cần nhận được, và cách làm hiện tại đang vướng ở đâu?” |

Không cần hỏi tất cả câu trong mọi buổi. Theo tình huống nhưng giữ nguồn và ghi khi thay đổi hướng. Một đề xuất giải pháp của người dùng là đầu vào để phân tích, chưa tự thành yêu cầu bắt buộc hoặc bằng chứng biện pháp sẽ có hiệu quả.

Ghi lời nguyên văn khi có mục đích và điều kiện sử dụng phù hợp; tách ghi chép diễn giải của người phỏng vấn. Trong bài, mọi câu trong dấu ngoặc kép là lời phát biểu **được sáng tác để thực hành**, không phải trích dẫn người thật.

## 8. Bộ OPS-QUAL-01: chuẩn bị dữ liệu vận hành đúng nghĩa

### 8.1. Phạm vi và nguồn kỳ vọng

Giả định một ngày học tập, cùng múi giờ UTC+7. Nguồn tiếp nhận xác nhận đúng **24 mã phiếu duy nhất** được gửi trong **[08:00, 09:00)**. Chốt trạng thái lúc **10:00**, tính phút lịch. Các bản gửi lại đã được liên kết về phiếu gốc, không tăng số phiếu.

Trong 24 phiếu:

- **20 phiếu** có tiền nguyên dương, đủ chứng từ và đã được phân công lần đầu trong [08:00, 09:00).
- **Bốn phiếu** có tiền nguyên dương nhưng thiếu chứng từ, không trở nên đủ điều kiện trong cửa sổ. Một phiếu trong nhóm này vẫn bị chọn cấp/phân công, ba phiếu được trả bổ sung mà chưa chọn cấp.
- Không có thay đổi tiền/chứng từ khác trong dữ kiện. Mốc phân công đầu và cấp đầu của nhóm 20 đủ tin cậy để đối soát.
- Trạng thái đã bắt đầu của hai phiếu thiếu mốc được xác nhận bằng một nguồn riêng. Nếu không có nguồn này, không được tự phân chúng vào nhóm đã bắt đầu hoặc pending.

Nguồn kỳ vọng là danh mục tiếp nhận độc lập với báo cáo. Chỉ đếm những dòng đã có trong báo cáo sẽ không phát hiện phiếu bị bỏ trước khi tới báo cáo.

### 8.2. Định nghĩa dùng cho phép tính

    Chờ = mốc người duyệt thực sự bắt đầu xem xét
           − mốc phân công ban đầu vào hàng đợi

    Sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số phiếu đủ điều kiện đã phân công lần đầu

Sửa phân công không đặt lại mốc chờ hoặc xóa lỗi đầu. Không dùng thời điểm hoàn tất hoặc mở danh sách nền thay mốc bắt đầu. Một phiếu chưa bắt đầu có tuổi chờ đến mốc chốt, chưa có chờ hoàn chỉnh; phiếu đã bắt đầu thiếu mốc là dữ liệu thiếu, không phải không phút.

Đếm mã phiếu duy nhất, trong cùng nhóm/cửa sổ. Phiếu chưa đủ điều kiện vẫn bị phân công được báo riêng, không tăng mẫu số sai cấp. Mẫu số bằng không là chưa xác định. Đoạn bổ sung trước khi đủ điều kiện vào hàng đợi có thể được đo riêng nếu muốn đánh giá cả hành trình.

### 8.3. Dữ kiện theo đơn vị và trạng thái

Đơn vị là đơn vị của phiếu lúc tiếp nhận; trong bộ này không có chuyển đơn vị.

| Thành phần của nhóm đủ điều kiện | DV-A | DV-B | Tổng |
|---|---:|---:|---:|
| Đủ điều kiện đã phân công lần đầu | 12 | 8 | 20 |
| Đã bắt đầu, đủ mốc | 8 | 4 | 12 |
| Tổng chờ nhóm có đủ mốc | 120 phút | 120 phút | 240 phút |
| Đã bắt đầu, thiếu mốc | 1 | 1 | 2 |
| Chưa bắt đầu ở 10:00 | 3 | 3 | 6 |
| Sai cấp ở lần đầu, sau đó đã sửa | 1 | 1 | 2 |

Ba nhóm trạng thái không chồng lặp: 12 đủ mốc + hai đã bắt đầu thiếu mốc + sáu pending = 20. Những phiếu sai cấp nằm trong nhóm 20, không phải hai mã bổ sung ngoài 20. Bốn phiếu thiếu chứng từ không thuộc bảng này; lỗi chọn cấp/phân công ở một phiếu thiếu được báo riêng.

Chờ của tám phiếu đo được DV-A là **8, 10, 12, 14, 16, 18, 20, 22 phút**, tổng 120. DV-B là **25, 28, 30, 37 phút**, tổng 120. Chúng cung cấp dữ liệu thời lượng cụ thể cho nhóm đủ mốc, không tạo thời lượng cho hai phiếu thiếu mốc.

Tuổi chờ sáu pending ở 10:00:

| Phiếu | Đơn vị | Phân công đầu | Tuổi chờ |
|---|---|---|---:|
| P17 | DV-A | 08:10 | 110 phút |
| P19 | DV-A | 08:25 | 95 phút |
| P21 | DV-A | 08:40 | 80 phút |
| P18 | DV-B | 08:20 | 100 phút |
| P20 | DV-B | 08:30 | 90 phút |
| P22 | DV-B | 08:45 | 75 phút |

Các mã là những phần tử trong nhóm 20, không được cộng thêm vào tổng. Tuổi đều khả thi với cửa sổ phân công và mốc chốt đã cho.

### 8.4. Những kết quả có thể tính

- Chờ trung bình nhóm đủ mốc: **240/12 = 20 phút**; DV-A **120/8 = 15 phút**, DV-B **120/4 = 30 phút**.
- Pending: **6/20 = 30%**; DV-A **3/12 = 25%**, DV-B **3/8 = 37,5%**. Tuổi lớn nhất toàn nhóm **110 phút**.
- Sai cấp ban đầu: **2/20 = 10%**; mỗi đơn vị có một trường hợp nhưng mẫu số khác nhau.
- Độ đầy đủ mốc trong nhóm đã bắt đầu: **12/(12 + 2) = 12/14 ≈ 85,71%**. Không dùng 12/20 vì sáu pending chưa có mốc bắt đầu cần tồn tại.
- Lỗi kiểm soát đầu vào: **một phiếu thiếu chứng từ vẫn bị chọn cấp/phân công**, trong bốn phiếu thiếu. Không đưa phiếu này vào mẫu số 20.

Chờ 20 phút chỉ thuộc 12 phiếu đủ mốc, không trả lời trọn trải nghiệm của 24 phiếu tiếp nhận hoặc toàn nhóm 20. Số trung bình hai đơn vị (15 + 30)/2 = 22,5 phút cũng không phải trung bình chung; trọng số đúng là tám/bốn phiếu tính được.

Không có đường cơ sở, ngưỡng chờ hoặc các điều kiện so sánh khác, nên chưa kết luận quy trình đã nhanh hơn, đạt mục tiêu hoặc DV-B làm việc kém. Dữ liệu này đủ để tìm nhóm/case cần tìm hiểu và kiểm tra các nghĩa vụ đã rõ.

## 9. Tám cuộc phỏng vấn: giữ lời kể và giả thuyết riêng

Bảng là phần trích **sáng tác từ tám cuộc phỏng vấn giả lập**, không đại diện mọi nội dung hoặc mọi người dùng. Một người có thể nêu nhiều chủ đề. Thời điểm phỏng vấn sau mốc 10:00, người tham gia được yêu cầu nói rõ trường hợp/giai đoạn họ đang nhắc tới.

| Mã/vai trò | Phản hồi minh họa | Diễn giải sơ bộ, chưa là nguyên nhân |
|---|---|---|
| I01 — người lập | “Lần gần đây tôi điền phần gửi nhanh hơn, nhưng sau đó không biết phiếu ở đâu.” | Phân biệt thời gian nhập/gửi với khả năng theo dõi sau gửi |
| I02 — người lập | “Màn hình ghi đã duyệt, nên tôi tưởng người duyệt đã quyết định.” | Có nguy cơ nhầm chọn cấp với quyết định cuối; cần xem đúng bản/thông điệp |
| I03 — người lập | “Tôi nhập lại thông tin đã có; phần đó mới làm tôi thấy chậm.” | Có thể có bước trùng, nhu cầu kiểm tra lại hoặc cách chuyển tiếp cần làm rõ |
| I04 — người lập | “Các phiếu của tôi lần này không vướng, tôi tìm được kết quả.” | Trường hợp thuận lợi cần giữ để tìm điều kiện khác biệt, chưa phủ định trải nghiệm khác |
| I05 — người duyệt | “Tôi không tìm thấy P17 trong danh sách mặc định; có mã mới mở ra được.” | Có thể liên quan bộ lọc, quyền, dữ liệu hoặc cách tìm; cần quan sát |
| I06 — người duyệt | “P18 báo chậm, tôi không biết nó chờ từ sớm.” | Chưa rõ báo chậm là tạo/gửi/nhận/đọc hay nhận biết công việc |
| I07 — người duyệt | “Phiếu khó vẫn nằm đó; trung bình 20 phút không nói hết phần tôi đang chờ.” | Gợi ý xem pending/cơ cấu; không tự chứng minh đang ưu tiên phiếu dễ |
| I08 — người xem báo cáo | “Bảng ghi không sai cấp, nhưng tôi nhớ có phiếu đã phải sửa.” | Cần đối chiếu cấp ban đầu, cấp hiện tại, cùng nhóm/mốc và công thức |

Không biến I04 thành bằng chứng mọi người dùng đều ổn, cũng không xóa I04 vì không phù hợp câu chuyện đang tìm. Trường hợp khác biệt giúp xem điều kiện nào hỗ trợ hoặc làm thay đổi trải nghiệm.

Các từ nhanh, chậm, báo, duyệt có nhiều nghĩa. Làm rõ trước khi nối chúng với một chỉ số. I01/I03 có thể nói đúng về thời gian thao tác, nhưng WAIT ở mục 8 đo đoạn sau phân công; chưa có phép đo thời gian nhập để xác nhận mức tăng/giảm đó.

### 9.1. Một trường hợp quan sát lại trên môi trường thử

Giả định sau phỏng vấn, nhóm dựng lại tình huống P17 bằng dữ liệu/phiên bản thử tương ứng. Chính sách thử đã xác nhận tài khoản người duyệt được phép xem phiếu này. Người tham gia không tìm được phiếu trong danh sách mặc định; dùng mã trực tiếp thì mở đúng phiếu trong quyền. Kiểm tra mô tả bộ lọc cho thấy danh sách mặc định chỉ lấy một tập con không bao phủ P17, nhưng không có dấu hiệu rõ về phạm vi đang lọc.

Đây là bằng chứng cho một vấn đề về khả năng nhận biết phạm vi danh sách trong ca thử. Nó làm giả thuyết bộ lọc có căn cứ hơn. Nó chưa chứng minh đó là nguyên nhân duy nhất khiến P17 pending 110 phút trong dữ liệu vận hành giả lập, hoặc mọi pending đều có cùng nguyên nhân.

Giữ riêng thời điểm quan sát và dữ liệu được dựng lại. Một lần tái hiện sau 10:00 không phải video chứng minh chính xác người duyệt đã làm gì lúc 08:10.

### 9.2. Kiểm tra lời “báo chậm” của P18

Giả định tra cứu theo mã P18 cho thấy thông báo được hệ thống gửi/nhà cung cấp xác nhận giao lúc **08:21**, sau phân công 08:20. Chưa có dữ liệu đáng tin cậy về việc người duyệt đã nhìn, đọc, hiểu hoặc hành động từ thông báo.

Có thể nói không thấy bằng chứng chậm ở đoạn phân công → giao thông báo trong nguồn/mốc này. Không thể nói người duyệt chắc chắn đã biết lúc 08:21 hoặc không nói thật. Cần hỏi họ đang nói tới kênh nào, nhận biết vào lúc nào, nội dung có đủ rõ và điều kiện công việc ra sao.

Một dấu giao thông báo không tự là sự kiện bắt đầu xem xét. Không dùng nó thay mốc WAIT để biến P18 thành đã bắt đầu hoặc gán một phút chờ.

### 9.3. Đối chiếu lời “không sai cấp” với báo cáo

Giả định bản báo cáo được I08 xem sử dụng cùng nhóm 20 và mốc 10:00. Dữ liệu nguồn có hai lần sai cấp ban đầu, sau đó cả hai đã được sửa đúng. Kiểm tra công thức hiển thị cho thấy báo cáo chỉ so cấp hiện tại với cấp kỳ vọng nhưng nhãn lại là “sai cấp ban đầu”, nên ghi **0%**.

Đây là một mâu thuẫn ngữ nghĩa có bằng chứng ở phạm vi ca. Theo định nghĩa đã chốt, kết quả phải là **2/20 = 10%**. Cần sửa nguồn/công thức hoặc nhãn và mục đích tương ứng; không bỏ lỗi ban đầu vì cấp hiện tại đã đúng.

Không kết luận mọi báo cáo, mọi ngày hoặc mọi hệ thống đều có cùng lỗi. Giữ mã/phiên bản, bộ lọc, công thức, lịch sử và đầu ra để người xử lý kiểm chứng lại.

## 10. Phân tích định tính có dấu vết

Một cách làm thực tế là tách ghi chép thành đoạn có bối cảnh, gắn mã chủ đề, rồi tổng hợp theo người/trường hợp. Giữ đường về phát biểu và tác vụ để người khác kiểm tra cách diễn giải.

### 10.1. Mã chủ đề khác với kết luận nguyên nhân

| Mã chủ đề gợi ý | Bao gồm | Không tự đồng nghĩa |
|---|---|---|
| T-FIND | Khó tìm hoặc hiểu phạm vi phiếu đang hiển thị | Mọi phiếu mất do bộ lọc |
| T-STATE | Hiểu nhầm trạng thái, bước tiếp theo hoặc trách nhiệm | Người dùng thiếu kỹ năng là nguyên nhân duy nhất |
| T-REENTER | Nhập lại dữ liệu và công sức được kể/quan sát | Mọi trường nhập lại đều có thể bỏ |
| T-NOTICE | Nhận biết thông báo/công việc mới | Hạ tầng giao thông báo chắc chắn chậm |
| T-METRIC | Quan tâm về công thức/phạm vi/cách dùng số | Mọi phản đối số liệu đều đúng hoặc đều né tránh trách nhiệm |
| T-OK | Trường hợp tác vụ thuận lợi | Sản phẩm đáp ứng mọi vai trò/tình huống |

Một đoạn có thể có nhiều mã; một người có thể nhắc lại cùng chủ đề nhiều lần. Nếu muốn báo số người nhắc, đếm mỗi người một lần theo định nghĩa; nếu báo số lượt nhắc, đặt tên đúng. Không cộng các mã thành tổng người khi chúng chồng lặp.

Bộ bảng trích ở mục 9 chưa có toàn bộ bản ghi để lập một tần suất đầy đủ cho mọi chủ đề. Có thể nêu I05/I07 có các thông tin liên quan nhóm còn chờ, nhưng không tự tạo tỷ lệ “đa số người dùng bị bỏ quên” hoặc một bảng số người từ dữ liệu không có.

### 10.2. Tổng hợp một chủ đề có kiểm tra được

Một bản tổng hợp nên ghi:

- Phát biểu cốt lõi và tình huống áp dụng.
- Các trường hợp/nguồn ủng hộ hoặc bổ sung.
- Ý kiến/trường hợp khác biệt, như I04.
- Giải thích hiện tại và các khả năng khác chưa bị loại.
- Giới hạn mẫu, phiên bản và điều cần quan sát tiếp.

Có thể đề nghị một người phân tích khác rà soát những đoạn mơ hồ hoặc kết luận quan trọng, hoặc kiểm tra lại cách hiểu với người tham gia. Đây là cách giảm diễn giải tùy ý khi phù hợp, không bắt buộc mỗi đoạn đều cần nhiều người. Nếu người tham gia đồng ý cách diễn giải, điều đó xác nhận nghĩa họ muốn nói, chưa chứng minh mọi nguyên nhân hoặc kết quả vận hành.

### 10.3. Không biến đề xuất của người dùng thành lời giải tự động

I05 có thể đề nghị bỏ bộ lọc; I03 có thể muốn tự điền mọi trường. BA vẫn cần hiểu tác vụ, quyền, nguồn dữ liệu và tác động. Giải pháp cần bảo vệ nhu cầu mà không vi phạm quy tắc hoặc làm lộ dữ liệu ngoài phạm vi.

Với đề xuất chọn cấp trước rồi bổ sung sau để ít bước, giữ quy tắc bổ sung trước chọn cấp. Có thể cải thiện hướng dẫn/đường bổ sung hoặc giảm nhập trùng có căn cứ; không lấy số người muốn một cách làm làm quyền thay quy tắc.

## 11. Kết hợp các nguồn bằng bảng bằng chứng

Kết hợp nhiều nguồn là đối chiếu xem chúng đang nói về cùng đối tượng, đoạn hành trình, mốc và nghĩa hay không. Nó không phải bỏ phiếu chọn nguồn có nhiều người đồng ý hơn, hoặc mặc định số liệu máy luôn thắng lời kể.

Có thể phân loại quan hệ giữa nguồn:

| Quan hệ | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Hội tụ | Nhiều nguồn cùng hỗ trợ một nhận định trong phạm vi tương ứng | Ghi nguồn và giới hạn, tăng cơ sở cho nhận định đó |
| Bổ sung | Các nguồn giải thích những phần khác nhau của cùng công việc | Nối các phần nhưng không tự tạo quan hệ nhân quả |
| Có vẻ trái chiều | Các phát biểu/giá trị khác nhau | Kiểm tra đối tượng, thời điểm, định nghĩa, phiên bản, chọn mẫu và chất lượng |
| Chưa có nguồn tương ứng | Có phản hồi nhưng chưa có dữ liệu đo, hoặc có số chưa có bối cảnh | Thiết kế kiểm tra/thu thập phù hợp, giữ phần chưa biết |

### Bảng kết hợp cho OPS-QUAL-01

| Mã phát hiện | Phản hồi/quan sát | Dữ liệu vận hành hoặc cơ sở | Kết luận có căn cứ | Điều chưa được chứng minh |
|---|---|---|---|---|
| F1 — tìm phiếu pending | I05 nêu P17; ca dựng lại thấy danh sách mặc định không bao phủ, tìm bằng mã được | P17 chưa bắt đầu, tuổi 110 phút; quyền thử đã được xác nhận | Có vấn đề nhận biết/phạm vi bộ lọc trong ca; cần kiểm chứng sửa và xem phạm vi | Đây là nguyên nhân duy nhất hoặc nguyên nhân của mọi pending |
| F2 — hiểu trạng thái | I02 kể nhãn đã duyệt khiến họ hiểu đã có quyết định | Quy tắc phân biệt chọn cấp với quyết định; chưa có bản chụp/ca quan sát độc lập của lời kể | Có mối lo đáng kiểm tra về nội dung và cách hiểu trạng thái | Bản hiện tại chắc chắn có cùng nhãn, mọi người hiểu sai hoặc đã có hậu quả thật |
| F3 — nhận biết thông báo | I06 nói P18 báo chậm | Phân công 08:20, giao thông báo 08:21, pending tuổi 100 phút; chưa biết đọc/hiểu | Chưa có bằng chứng chậm ở đoạn giao được đo; trải nghiệm nhận biết còn mở | Người dùng đã biết lúc 08:21, cố tình không xử lý hoặc hạ tầng là nguyên nhân |
| F4 — tin báo cáo | I08 nêu có sửa cấp nhưng báo không lỗi | Cùng nhóm/mốc có hai sai ban đầu; công thức dùng cấp hiện tại, nhãn ban đầu | Có sai lệch công thức/nhãn trong phạm vi đã kiểm tra; phải là 2/20 = 10% cho định nghĩa ban đầu | Mọi báo cáo hoặc mọi ngày đều sai |
| F5 — nhập lại | I03 nêu mất công; I01 nói đoạn điền/gửi nhanh hơn trong trải nghiệm của họ | Chưa có dữ liệu theo trường/công sức cho các trường hợp này | Cần đi qua tác vụ để hiểu nhóm điều kiện khác nhau | Hai người nói mâu thuẫn, hoặc toàn quy trình nhanh/chậm hơn một số phút |
| F6 — nhóm bị bỏ lại | I07 nêu phiếu khó; I04 có trải nghiệm thuận lợi | Sáu pending, tuổi 75–110; 12 phiếu đủ mốc trung bình 20 phút | Trung bình không mô tả nhóm pending; cần xem cơ cấu/điều kiện và trường hợp khác biệt | Có chủ ý bỏ phiếu khó hoặc số trung bình sai về phép tính |

F4 có thể được ghi như phát hiện không đáp ứng một định nghĩa đã rõ. F2 hiện là mối lo cần kiểm chứng. F3 là câu hỏi chưa xác định nguyên nhân. Không gắn cùng trạng thái “đã xác nhận lỗi” cho tất cả chỉ vì chúng nằm trên cùng một bảng.

### 11.1. Xử lý một cặp thông tin tưởng mâu thuẫn

“Trung bình 20 phút” và “P17 chờ 110 phút chưa ai bắt đầu” cùng đúng trong dữ liệu. Trung bình chỉ dùng 12 phiếu đã bắt đầu/đủ mốc; P17 thuộc sáu pending. Cần sửa cách truyền đạt phạm vi và kiểm tra hàng đợi, không chọn một câu để xóa câu kia.

“I01 thấy điền nhanh hơn” và “I03 thấy nhập lại làm chậm” cũng chưa loại trừ nhau. Họ có thể dùng tác vụ, dữ liệu, kênh hoặc mức hỗ trợ khác nhau. Chưa có mốc công sức/hành trình để định lượng. Ghi điều kiện và quan sát thêm thay vì lấy số người đồng ý nhiều hơn làm kết luận.

### 11.2. Kiểm tra những giải thích thay thế

Nếu nghi bộ lọc làm phiếu pending, cần xem ngoài bộ lọc còn quyền, khả năng xử lý, lịch người duyệt và thông tin đầu vào không. Nếu nghi thông báo không rõ, có thể kiểm tra nội dung/tác vụ nhận biết, đồng thời không bỏ qua tải công việc hoặc kênh sử dụng.

Không cần chứng minh mọi nguyên nhân có thể tưởng tượng trước khi sửa một lỗi rõ. F4 có đủ căn cứ sửa phép đo ban đầu, dù chưa giải thích mọi mất niềm tin. Nhưng muốn tuyên bố bản sửa đã giảm pending, cần bằng chứng sau sửa và điều kiện so sánh phù hợp.

### 11.3. Nêu mức chắc chắn bằng ngôn ngữ cụ thể

Có thể ghi: “đã đối chiếu cùng nhóm/mốc”, “tái hiện trong ca thử”, “lời kể chưa có quan sát tương ứng”, “giả thuyết cần kiểm tra”, “chưa có dữ liệu để tính”. Các mô tả này rõ hơn việc gắn một phần trăm tin cậy tùy ý.

Nếu dùng điểm tin cậy trong nhóm, cần định nghĩa nguồn/cách đánh giá và giới hạn. Bài chưa có căn cứ để cho F1 mức chắc chắn 90% hay gán xác suất nguyên nhân cho các nguồn khác nhau.

## 12. Chuyển phát hiện thành hành động có thể kiểm chứng

Một hành động hữu ích chỉ ra điều cần thay đổi/tìm hiểu, ai cung cấp, đầu ra, tiêu chí và người xác nhận. Không kết thúc đánh giá bằng một danh sách ý kiến dài hoặc câu “cần cải thiện trải nghiệm”.

| Phát hiện | Hành động đề xuất | Đầu ra/bằng chứng cần có | Vai trò cần tham gia |
|---|---|---|---|
| F1 | Đánh giá phạm vi/bộ lọc mặc định và cách nhận biết; chọn phương án trong quyền | Kỳ vọng danh sách rõ, dữ liệu đúng, ca người được quyền tìm P17 và trường hợp khác; ngoài quyền vẫn được bảo vệ | Chủ quy trình, trải nghiệm, kỹ thuật, người duyệt, kiểm thử |
| F2 | Xác định bản/thông điệp người dùng đã thấy, đối chiếu nghĩa và quan sát hiểu trạng thái | Nội dung có phiên bản, người dùng phân biệt đã vào hàng đợi với đã duyệt; không tự mở rộng quyền | Chủ quy trình, người lập, thiết kế, kiểm thử |
| F3 | Làm rõ đoạn nào được gọi là chậm và khả năng nhận biết/tác động tiếp | Dữ kiện kênh/mốc, nội dung, tác vụ và giới hạn nguồn; không dùng delivered thay read/start | Bên sở hữu thông báo, người duyệt, vận hành, BA |
| F4 | Sửa chỉ số/nhãn theo mục đích đã xác nhận, đối soát lại | Cùng nhóm 20 ra 10% sai cấp ban đầu, cấp hiện tại là thông tin riêng, truy về hai ca sửa | Chủ dữ liệu/quy trình, báo cáo, kiểm thử |
| F5 | Đi qua một trường hợp nhập lại và một trường hợp thuận lợi | Các trường/nguồn/lý do, thao tác/công sức nếu cần đo; phương án giữ dữ liệu đúng và kiểm soát | Người lập, chủ dữ liệu/quy trình, thiết kế/kỹ thuật |
| F6 | Xem các pending theo mã và điều kiện, không chỉ số trung bình | Nhóm tuổi, trách nhiệm, phụ thuộc, cơ cấu và đầu mối theo dõi; bổ sung dữ liệu còn thiếu | Điều phối, người duyệt, chủ quy trình, dữ liệu |

Các hành động là đề xuất cho mô hình học tập, chưa có người thật nhận việc hoặc thời hạn cam kết. Kế hoạch thực cần đầu mối đã tiếp nhận, hạn có múi giờ, phụ thuộc, nguồn lực và đúng người xác nhận. Nếu chưa có, ghi chờ phân công/quyết định và ảnh hưởng đến bước tiếp.

### 12.1. Ưu tiên theo hậu quả và mức bằng chứng

F4 là sai định nghĩa có thể làm quyết định dựa trên số liệu sai. F1 có vấn đề tác vụ đã tái hiện nhưng nguyên nhân của mọi pending còn mở. F3 cần phân tích thêm trước khi đề nghị đổi hạ tầng. Mức độ khẩn thiết phụ thuộc phạm vi sử dụng, hậu quả, điều kiện bắt buộc và mốc quyết định, không chỉ số lần được nhắc.

Một ý kiến xuất hiện một lần vẫn có thể chỉ ra rủi ro quan trọng, như nhầm trạng thái quyết định. Một chủ đề được nhắc nhiều có thể phản ánh mối quan tâm phổ biến trong mẫu nhưng chưa là lỗi có hậu quả lớn nhất. Báo căn cứ riêng thay vì xếp ưu tiên theo độ lớn của một danh sách từ khóa.

### 12.2. Không dùng đào tạo để thay sửa dữ liệu hoặc quyền

Nếu công thức sai, cần sửa và đối soát. Nếu bộ lọc làm phạm vi khó nhận biết, cần xem thiết kế/tác vụ. Hướng dẫn có thể hỗ trợ sau hoặc cùng sửa, nhưng không làm dữ kiện sai trở thành đúng.

Nếu người dùng chưa biết đường đi mà thiết kế đáp ứng tiêu chí, có thể cần thực hành/hỗ trợ hoặc diễn đạt rõ hơn. Phải kiểm tra điều kiện trước, không tự quy mọi khó khăn cho người dùng hoặc mọi ý kiến thành yêu cầu sửa sản phẩm.

### 12.3. Giữ nghĩa vụ nghiệp vụ khi cải thiện trải nghiệm

Không chọn cấp trước chứng từ để giảm một bước. Không làm tròn 1,5 thành hai đồng cho thuận nhập. Không đổi đúng ngưỡng 20.000.000 về trưởng bộ phận để tránh hàng đợi giám đốc. Các đề xuất như vậy cần được đối chiếu quy tắc bắt buộc của bài và loại khỏi cách xử lý hiện tại.

Trong một dự án thật, đề nghị thay đổi quy tắc cần đúng thẩm quyền, căn cứ, ảnh hưởng và phiên bản. Một cuộc phỏng vấn hoặc một buổi phản hồi không tự là quyết định thay đổi.

## 13. Theo dõi sau hành động bằng cùng câu hỏi và điều kiện rõ

Sau sửa, cần biết vấn đề ban đầu đã được giải quyết ở mức nào, có tác động mới không và bằng chứng còn thiếu gì. Tách ba loại kết quả:

1. **Đầu ra đã có:** bộ lọc/nhãn/công thức hoặc hướng dẫn đã được cập nhật trên bản nào.
2. **Tác vụ được kiểm chứng:** người dùng có tìm/hiểu/làm đúng trong ca nào, với quyền/dữ liệu/trợ giúp ra sao.
3. **Kết quả vận hành:** nhóm phiếu mới có chờ/sai cấp/pending thế nào, dữ liệu và điều kiện có so sánh được không.

Sửa bộ lọc trên bản thử chưa chứng minh pending đã giảm trong vận hành. Công thức báo cáo đúng làm thay đổi chất lượng đo; tỷ lệ sai cấp hiển thị tăng từ 0 lên 10% không có nghĩa quy trình vừa phát sinh thêm hai lỗi sau sửa báo cáo. Nó có thể là nhìn thấy đúng lịch sử vốn có.

### 13.1. Thiết kế lượt thu tiếp có phạm vi

Có thể làm lại tác vụ tìm phiếu với dữ liệu/tiêu chí đã xác nhận, ghi người tự hoàn thành và người cần trợ giúp, giữ các ca ngoài quyền. Có thể hỏi lại cách hiểu trạng thái, đồng thời theo dõi lịch sử chờ/sai cấp/pending của nhóm vận hành được chốt.

Giữ thông tin về người/nhóm, phiên bản, dữ liệu, cửa sổ, tải và nguồn lực. Nếu thay người hoặc độ khó tác vụ, nêu khác biệt. Đề chưa có dữ liệu lượt sau, nên không viết rằng các hành động trong mục 12 đã hiệu quả hoặc người dùng đã hài lòng hơn.

### 13.2. Không quy tác động cho riêng một biện pháp khi chưa đủ cơ sở

Nếu cùng lúc sửa bộ lọc, tăng người duyệt và thay cách ghi mốc, số chờ sau đó có thể thay đổi vì nhiều yếu tố. Cần thiết kế so sánh phù hợp mục đích và khả năng; ít nhất ghi các thay đổi cùng lúc và giới hạn. Không chia tùy ý mức cải thiện cho từng biện pháp hoặc lấy cảm nhận thuận lợi làm bằng chứng nhân quả.

Nếu cần quyết định lớn về mở rộng hoặc giá trị tài chính, có thể cần dữ liệu nhiều cửa sổ, nhóm đối chiếu phù hợp hoặc phân tích chuyên sâu hơn. Không mặc định một phương pháp luôn khả thi; chọn theo câu hỏi và chất lượng dữ liệu. Những cuộc phỏng vấn vẫn hữu ích để hiểu cơ chế và điều kiện, không tự thay được phần so sánh thiếu.

### 13.3. Hiệu chỉnh dữ liệu khác thay đổi hành vi

Hai phiếu đã bắt đầu nhưng thiếu mốc làm trung bình 20 phút có giới hạn. Nếu sau đó khôi phục được mốc từ nguồn đáng tin, tạo bản hiệu chỉnh cho cùng mốc, giữ bản gốc/nguồn/lý do. Không gọi việc số trung bình đổi vì dữ liệu đủ hơn là quy trình nhanh/chậm lên sau một biện pháp.

Sự kiện thật xảy ra sau 10:00 thuộc lượt quan sát sau, không dùng để nói phiếu đã bắt đầu ở 10:00. Cần phân biệt thời điểm nghiệp vụ với thời điểm biết/nhận bằng chứng.

## 14. Những lỗi làm hai nguồn thông tin mất giá trị

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ phỏng vấn người hài lòng hoặc người phản đối | Kết quả bị lựa chọn theo kết luận muốn có | Bao phủ tình huống/nhóm có lý do, giữ mẫu và giới hạn |
| Hỏi một câu có sẵn lời giải | Người tham gia dễ trả lời theo gợi ý | Hỏi tác vụ gần đây, hành động, kết quả và điều kiện |
| Dùng số trung bình để bác trải nghiệm một phiếu pending | So hai nhóm khác nghĩa | Kiểm tra tập, mốc và trạng thái trước khi so |
| Dùng số người nhắc chủ đề như tỷ lệ lỗi của phiếu | Trộn đơn vị người, lượt nhắc và giao dịch | Đếm đúng đối tượng, mẫu số, nguồn và phạm vi |
| Nối lời kể với một phiếu chỉ vì gần thời gian/giống số tiền | Ghép nhầm bằng chứng | Dùng khóa/trường hợp và nguồn xác nhận; giữ phần chưa liên kết được |
| Giao thông báo bị hiểu là người đã đọc/bắt đầu | Đo sai hành vi con người | Giữ các lớp và thiết kế quan sát phù hợp |
| Mọi dữ liệu thiếu thành không | Báo cáo thuận lợi giả | Tách pending, thiếu mốc, chưa rõ trạng thái và lỗi đầu vào |
| Bỏ lời kể khác biệt như I04 | Chỉ còn một câu chuyện được chọn | Tìm điều kiện khác nhau và thử giải thích thay thế |
| Cập nhật công thức rồi nói vận hành đã cải thiện | Nhận hiệu chỉnh đo lường thành tác động giải pháp | Giữ phiên bản và giải thích nguyên nhân thay đổi con số |
| Đề xuất được viết thành quyết định | Nhóm triển khai nghĩa vụ chưa có thẩm quyền | Ghi trạng thái, người quyết định, điều kiện và bước tiếp |

Không cần chờ mọi dữ liệu hoàn hảo mới hành động. Một phát hiện rõ có thể được xử lý trong phạm vi được phép, đồng thời tiếp tục tìm hiểu phần nguyên nhân/chất lượng còn mở. Điều quan trọng là không mô tả kết luận chắc hơn bằng chứng và không làm mất những điều kiện chưa được xác nhận.

## 15. Hai ví dụ ứng dụng ở ca độc lập

### 15.1. Hoàn tiền: cảm nhận mất tiền và bằng chứng tác động

Dữ kiện: đơn hàng **900.000 đồng** có hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả định RF-01/RF-02 là hai ý định hợp lệ riêng, bản gửi lại giữ cùng RF-02/cùng nội dung; cả hai thực sự hoàn thành đúng một lần, không có phí/điều chỉnh khác.

Tổng đúng là **500.000 đồng đã hoàn, 400.000 đồng còn lại**. Nếu cộng bản gửi trùng, số sai là **700.000/200.000 đồng**. Tổng sai vẫn dưới giá trị đơn nên kiểm tra không vượt đơn chưa đủ bảo vệ cùng ý định.

Nếu người dùng thấy ba dòng lần gửi rồi lo đã hoàn ba lần, cần lắng nghe và đối chiếu ý định, từng lần truyền, mã giao dịch cuối, trạng thái/đơn vị và nguồn tài chính. Một bảng bị nhân dòng chưa chứng minh tác động tài chính bị nhân, nhưng sự khó hiểu của bảng vẫn có thể là vấn đề sử dụng cần xử lý.

Timeout không chứng minh chưa hoàn. Không tự hướng dẫn tạo mã mới để gửi tiếp khi kết quả cũ chưa rõ; cần quy tắc/năng lực tra cứu/đối soát và thẩm quyền. Ca hoàn tiền không dùng ngưỡng cấp duyệt hoặc mẫu số 20 phiếu của OPS-QUAL-01.

### 15.2. Giao hàng: lời “mất sự kiện” cần mốc và nguồn kỳ vọng

Bối cảnh yêu cầu đối soát API giao hàng đến khác thứ tự, gửi trùng hoặc chưa tìm thấy theo **mã vận đơn và mã sự kiện**. Cần hợp đồng xác nhận phạm vi khóa, tính ổn định, thứ tự nghiệp vụ và nguồn kỳ vọng độc lập.

Khi người dùng nói trạng thái sai hoặc lịch sử thiếu, hỏi vận đơn, sự kiện, thời điểm và điều họ nhìn thấy. Đối chiếu bản nhận, sự kiện duy nhất, áp dụng và trạng thái hiển thị riêng. Tổng số bản nhận bằng số kỳ vọng vẫn có thể thiếu vì một bản trùng che sự kiện chưa đến. Chưa thấy ở một mốc không tự là mất vĩnh viễn.

Nguồn kỹ thuật và phản hồi có thể cùng đúng ở các lớp: dữ liệu đã nhận nhưng giao diện chưa cập nhật, hoặc trạng thái mới đã hiển thị nhưng lịch sử còn thiếu. Không chọn một nguồn để bác nguồn kia trước khi làm rõ nghĩa. Quy tắc cập nhật với sự kiện muộn/xung đột cần căn cứ, không tự lấy bản đến cuối làm sự thật.

Fit-Gap so sánh hai phương án CRM và lựa chọn ba hồ sơ nhà cung cấp là hai ca độc lập; bên chưa chứng minh đủ điều kiện bị loại trước chấm điểm trong ca lựa chọn. Lời giới thiệu/điểm chọn không tự là dữ liệu kết quả sau sử dụng. Không ghép các tập hồ sơ đó với mẫu người hoặc phiếu trong bài.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu nằm ở mục 17. Dùng đúng OPS-QUAL-01 và các trường hợp I01–I08; mọi nhánh dữ kiện mới phải được nhận diện riêng, không sửa âm thầm dữ liệu gốc.

### A. Đọc số liệu trước khi diễn giải lời kể

1. Tính chờ trung bình chung, theo DV-A/DV-B; nêu đúng nhóm tính được.
2. Tính pending, sai cấp ban đầu, độ đầy đủ mốc và số lỗi đầu vào. Vì sao 24 không phải mẫu số sai cấp ban đầu của ca này?
3. Có thể kết luận I05 nói sai vì P17 chờ 110 phút còn trung bình chỉ 20 phút không?
4. Có thể kết luận DV-B làm việc kém hoặc đã có cải thiện sau thay đổi không? Nêu dữ kiện còn thiếu.
5. Nêu nguồn cần để biết hai mốc thiếu có làm trung bình hiện tại thiên về nhóm thuận lợi hay không. Không tự điền thời lượng cho chúng.

### B. Phân loại bằng chứng theo từng trường hợp

Với F1–F6, lập bảng gồm lời kể/quan sát, dữ kiện vận hành, kết luận hiện tại, giải thích thay thế và bước kiểm tra tiếp.

Yêu cầu cụ thể:

- P17 tái hiện trên môi trường thử cho phép khẳng định đến đâu về nguyên nhân pending trong lượt vận hành?
- P18 có thông báo được giao 08:21, phân công 08:20. Có chứng minh người duyệt đã biết/bắt đầu lúc đó không?
- Báo cáo 0% nhưng nguồn có hai lần sai rồi sửa trong cùng nhóm 20/mốc 10:00 là mâu thuẫn nào?
- I01 nói điền nhanh hơn, I03 nói nhập lại gây chậm. Có cần loại một người khỏi tổng hợp không?
- I02 kể nhãn đã duyệt; chưa có quan sát tương ứng. Ghi mối lo hay lỗi đã xác nhận, và cần thu thêm gì?

### C. Chọn mẫu, mã chủ đề và tần suất

Dùng tám cuộc phỏng vấn từ 10 lời mời có chủ đích:

1. Tỷ lệ tham gia là bao nhiêu? Có thể gọi đó là mức hài lòng hoặc suy tỷ lệ phản đối toàn tổ chức không?
2. Đề xuất các chủ đề cho I01–I08; giữ lời gốc, diễn giải và giả thuyết riêng.
3. Nếu một người nhắc bộ lọc bốn lần, một người khác nhắc một lần, có thể nói năm người gặp lỗi không?
4. Có cần giữ trường hợp thuận lợi I04 không; nó giúp kiểm tra điều gì?
5. Chỉ bảng trích có đủ để tính tỷ lệ chủ đề đầy đủ của mọi người dùng không?
6. Nếu người phỏng vấn chỉ mời thêm các phiếu pending lâu nhất, việc thu thêm đó hữu ích cho câu hỏi nào và không dùng để suy điều gì?

### D. Viết câu hỏi, hành động và theo dõi

Chọn F3 hoặc F5. Viết ba câu hỏi trung tính theo tác vụ, dữ liệu vận hành cần tìm, một cách quan sát và các giả thuyết còn mở.

Chọn F4. Viết một việc xử lý có: cơ sở, kết quả kỳ vọng, nguồn/phiên bản, chủ trách nhiệm theo vai trò, tiêu chí kiểm chứng và điều kiện đóng. Chưa có người/hạn thì ghi chờ phân công.

Sau đó đề xuất cách thu một lượt phản hồi và số liệu sau sửa, tách đầu ra sản phẩm, tác vụ người dùng và kết quả vận hành. Không tự tuyên bố các hành động đã được thực hiện hoặc hiệu quả.

### E. Rà soát kết luận quá mức

Một báo cáo nháp ghi:

> Tám người trả lời nên mẫu đủ đại diện. Hầu hết phản đối vì chưa được đào tạo. Trung bình 20 phút chứng minh hệ thống nhanh; mọi ý kiến chờ lâu là cảm tính. Thông báo đã giao nên người duyệt đã biết. Chúng tôi sửa tỷ lệ từ 0% thành 10%, nghĩa là lỗi vận hành tăng sau thay đổi. Cứ tăng email nhắc, chắc chắn sẽ giảm chờ 50%. Không còn ai phản hồi thì xem như đã chấp thuận mở rộng.

Hãy chỉ ra mỗi suy luận thiếu căn cứ và viết lại một kết luận đánh giá ngắn. Nêu điều đã biết, điều cần điều tra, đề xuất có căn cứ và quyền quyết định chưa được cung cấp.

### F. Áp dụng cho ca độc lập

Hoàn tiền: dùng các giả định ở mục 15.1. Người dùng thấy ba dòng gửi và lo đã hoàn 700.000 đồng. Nêu câu hỏi cần hỏi, kết quả đúng và nguồn/khóa cần đối chiếu để phân biệt lặp dòng với tác động lặp.

Giao hàng: giả định nguồn kỳ vọng S1/S2/S3 của một vận đơn, mã ổn định/duy nhất trong vận đơn. Tại 08:35 có S1 và hai bản S3 cùng nội dung; S2 đến 08:40. Các mốc cùng ngày/múi giờ, danh mục nguồn đầy đủ. Người dùng nói mất sự kiện. Tính kết quả nhận ở hai mốc và viết kết luận không quy mất vĩnh viễn hoặc nguyên nhân khi chưa đủ bằng chứng. Nêu phần nhận dữ liệu khác với phần áp dụng/hiển thị cần kiểm tra thêm.

## 17. Gợi ý tự đối chiếu

### A. Phạm vi số liệu là một phần của kết luận

Chờ chung **240/12 = 20 phút**; DV-A **120/8 = 15 phút**, DV-B **120/4 = 30 phút**. Đây là nhóm đủ điều kiện đã bắt đầu/đủ mốc. Không lấy trung bình hai đơn vị thành 22,5 để gọi là trung bình theo phiếu.

Pending **6/20 = 30%**, DV-A **3/12 = 25%**, DV-B **3/8 = 37,5%**. Tuổi lớn nhất 110 phút. Sai cấp ban đầu **2/20 = 10%**, DV-A **1/12 ≈ 8,33%**, DV-B **1/8 = 12,5%**. Độ đầy đủ mốc chung **12/14 ≈ 85,71%**; hai thiếu mốc là những phiếu đã bắt đầu, sáu pending không thuộc mẫu số này.

Bốn phiếu thiếu chứng từ không đủ điều kiện; một trong đó vẫn bị phân công là lỗi đầu vào riêng. Mẫu số 24 sẽ trộn nhóm chưa đủ điều kiện với nhóm đo sai cấp ban đầu và làm sai định nghĩa. Phải báo sai lệch đầu vào chứ không xóa nó khỏi bức tranh.

P17 pending không góp vào trung bình 20 phút. Hai câu có thể cùng đúng. Chưa có điều kiện tải, độ khó, nguồn lực hoặc đường cơ sở phù hợp để kết luận năng lực DV-B hay cải thiện nhân quả. Nếu muốn biết ảnh hưởng hai mốc thiếu, tìm nguồn đáng tin theo mã và sự kiện, giữ giới hạn nếu không khôi phục được; không dùng trung bình của 12 phiếu để điền cho hai phiếu còn thiếu.

### B. Các mức kết luận cần khác nhau

**F1:** có vấn đề phạm vi bộ lọc/khả năng tìm trong ca dựng lại với quyền đã xác nhận. Đó là lý do sửa/kiểm chứng thiết kế. Chưa chứng minh mọi diễn biến thực của P17 hoặc nguyên nhân duy nhất của 110 phút pending. Cần dữ liệu theo thời điểm, hành vi và điều kiện công việc nếu muốn quy kết sâu hơn.

**F3:** có bằng chứng giao thông báo sau phân công một phút trong nguồn/mốc đã cho. Chưa biết đọc, hiểu, nhận biết trách nhiệm hoặc bắt đầu. Cần hỏi kênh/ngữ cảnh và quan sát thích hợp; không thay delivered thành read hoặc started.

**F4:** cùng tập/mốc, cấp đầu có hai sai rồi sửa. Công thức hiện tại đang đo cấp hiện tại nhưng nhãn nói ban đầu; kết quả đúng của định nghĩa ban đầu là 10%. Sai lệch có căn cứ để xử lý, không chỉ một mối lo chưa xác minh.

**F5:** I01/I03 có thể nói tới điều kiện, dữ liệu và đoạn hành trình khác nhau. Giữ cả hai; hỏi ví dụ gần nhất, trường phải nhập, lý do và nguồn. Chưa có thời gian thao tác để tính số phút tăng/giảm.

**F2:** đang là phản hồi về một trường hợp/phiên bản cần xác định. Thu nội dung/ảnh hoặc tái hiện đúng điều kiện, đối chiếu nghĩa và quan sát cách hiểu. Không tự viết mọi người đã hiểu sai hoặc hệ thống hiện tại chắc chắn còn cùng nhãn.

**F6:** dữ liệu xác nhận có nhóm pending và số trung bình không mô tả họ; chưa biết phiếu khó có bị ưu tiên sau hoặc vì sao. I04 là trải nghiệm thuận lợi cần giữ để so điều kiện, không bác I07 và cũng không bị loại để củng cố giả thuyết.

### C. Mẫu định tính giúp hiểu điều kiện, chưa là tổng thể

Tham gia **8/10 = 80%** trong nhóm được mời. Không biết thái độ hai người chưa tham gia, cũng chưa biết tỷ lệ của toàn tổ chức. Cách mời có chủ đích cho hiểu các tình huống, không tự cung cấp một mẫu đại diện thống kê.

Có thể dùng T-FIND, T-STATE, T-REENTER, T-NOTICE, T-METRIC và T-OK, cùng mã/nhãn mới có căn cứ khi cần. Giữ đoạn nguồn và lý do gắn mã. Hai người nhắc cùng vấn đề tổng năm lượt vẫn chỉ là **hai người**, nếu đã biết đó là hai người; số lượt nhắc là một thước khác.

Bảng trích chưa là toàn bộ ghi chép để tính tần suất đầy đủ, càng không là tỷ lệ lỗi của các phiếu. Giữ I04 để tìm điều kiện thuận lợi/ngoại lệ và kiểm tra giả thuyết không quá rộng. Mời người có pending lâu giúp hiểu trải nghiệm đó; không dùng tỷ lệ phản hồi của họ để suy toàn bộ người dùng đều có cùng khó khăn.

### D. Đầu ra cần kiểm chứng, không chỉ một hoạt động

Với F3, có thể hỏi người tham gia biết P18 từ kênh nào, nhận biết vào lúc nào và đã làm gì sau đó; nội dung nào làm họ hiểu trách nhiệm; lần khác họ nhận biết thuận lợi bằng cách nào. Đối chiếu phân công, phát/giao thông báo và phạm vi dữ liệu đọc nếu có nguồn phù hợp, giữ phần chưa biết. Quan sát có thể đi qua tác vụ nhận biết/tìm phiếu trong điều kiện đã chốt; nó chưa tái hiện chính xác hành vi lịch sử.

Với F5, hỏi trường nào phải nhập lại, nguồn nào đã có, vì sao họ nghĩ không cần nhập và ai dùng thông tin đó tiếp. Xem luồng/trường/phiên bản, tác vụ cụ thể và nguồn có quyền. Đừng mặc định mọi nhập lại là thừa; có thể liên quan kiểm tra, khác nghĩa hoặc bước chuyển tiếp cần quyết định.

Việc xử lý F4 có thể ghi:

> Chủ báo cáo phối hợp chủ dữ liệu/quy trình sửa cách tính và nhãn sai cấp theo định nghĩa đã xác nhận; dùng đúng nhóm 20/mốc 10:00, lịch sử đầu và cấp kỳ vọng. Người kiểm chứng đối chiếu đầu ra phải là 2/20 = 10%, truy về hai phiếu đã sửa và kiểm tra nhóm không sai, mẫu số rỗng hoặc đầu vào chưa đủ điều kiện. Giữ bản cũ/phiên bản sửa và lý do. Người nhận cụ thể, hạn và quyền xác nhận còn chờ phân công nếu chưa có trong hồ sơ; không tự ghi đã hoàn thành.

Lượt sau nên tách kiểm tra công thức, tác vụ người đọc và dữ liệu vận hành theo nhóm/cửa sổ. Nếu mục tiêu là giảm pending sau sửa bộ lọc, cần bằng chứng mới, mức sử dụng và điều kiện so sánh; không lấy việc đã thay nhãn làm bằng chứng tác động.

### E. Kết luận ngắn có thể giữ các nguồn cùng tồn tại

Mẫu tám người chưa tự đủ đại diện; chưa có dữ liệu để quy đa số khó khăn cho đào tạo. Trung bình nhóm đo được không bác pending. Giao thông báo không chứng minh nhận biết. Sửa cách nhìn lịch sử từ 0% thành 10% không tự làm phát sinh lỗi vận hành mới. Tăng email là giả thuyết cần đánh giá, chưa có căn cứ giảm 50%. Không phản hồi không tự là chấp thuận mở rộng.

Một cách viết lại:

> OPS-QUAL-01 có 12 phiếu đủ mốc với chờ trung bình 20 phút, sáu pending tuổi 75–110 phút, hai trường hợp đã bắt đầu thiếu mốc, hai sai cấp ban đầu và một lỗi phân công khi thiếu chứng từ. Phỏng vấn và ca quan sát cung cấp bối cảnh về khả năng tìm phiếu, hiểu trạng thái, nhập lại và tin báo cáo. Đã có bằng chứng sai định nghĩa báo cáo trong phạm vi kiểm tra và vấn đề bộ lọc ở ca thử; chưa xác định nguyên nhân của mọi pending hoặc mối lo thông báo. Cần xử lý các phát hiện rõ, kiểm tra các giả thuyết còn mở và theo dõi lại bằng nguồn/điều kiện xác định. Chưa đủ cơ sở xác nhận cải thiện nhân quả, giá trị tài chính hoặc quyền mở rộng sử dụng.

Kết luận cần đi cùng người nhận công việc và quyết định theo cơ chế thực tế. Không tự gắn một tên đã chấp thuận khi dữ kiện chưa cung cấp.

### F. Giữ các ca độc lập và đúng tầng bằng chứng

Hoàn tiền: hai ý định có kết quả đúng tổng **500.000 đồng**, còn **400.000 đồng** theo giả định. Ba dòng gửi có thể là hai ý định với một lần nhận lại. Cần mã ý định/lần truyền/kết quả cuối, nội dung, trạng thái và nguồn tài chính để kiểm tra tác động; chưa được nói chắc đã mất thêm 200.000 đồng từ một bảng nhân dòng. Cách hiển thị gây lo vẫn có thể cần cải thiện dù tiền thực đúng.

Giao hàng **08:35** có **ba bản nhận**, **hai sự kiện duy nhất**, **một bản nhận lại** S3, **S2 chưa thấy**. Bao phủ nhận **2/3 ≈ 66,67%**. Sau 08:40 có **bốn bản nhận**, **ba sự kiện duy nhất**, bao phủ **100%** trong lượt mới. Giữ kết quả cũ và lịch sử nhận muộn; không gọi mất vĩnh viễn hoặc quy nguồn làm mất từ một mốc thiếu.

Nhận đủ chưa chứng minh đã áp dụng đúng hoặc màn hình đã phản ánh kết quả. Cần nguồn tác động/trạng thái đích, mốc và hợp đồng. Phản hồi về lịch sử thiếu và log đã nhận có thể khác nhau ở tầng, không nhất thiết một nguồn sai.

## 18. Mẫu hồ sơ kết hợp phản hồi và vận hành

| Mục | Nội dung cần ghi |
|---|---|
| Câu hỏi/quyết định | Công việc/kết quả cần hiểu, người có quyền và lựa chọn được hỗ trợ |
| Phạm vi | Phiên bản, vai trò, đơn vị, kênh, dữ liệu, cửa sổ và mốc chốt |
| Dữ liệu vận hành | Nguồn kỳ vọng, khóa/cấp hạt, công thức, nhóm/mẫu số và chất lượng |
| Người tham gia | Cách mời, vai trò/tình huống, người chưa tham gia và giới hạn đại diện |
| Phản hồi/quan sát | Lời nguồn hoặc diễn giải tách riêng, thời điểm, tác vụ, trợ giúp và bằng chứng |
| Liên kết trường hợp | Mã phiếu/trường hợp/nguồn theo quyền; phần chưa nối được không được đoán |
| Chủ đề | Định nghĩa mã, đoạn nguồn, số người/lượt nếu có và trường hợp khác biệt |
| Bảng bằng chứng | Hội tụ, bổ sung, trái chiều hoặc còn thiếu; cùng/khác đối tượng và mốc |
| Kết luận | Phát hiện đã kiểm chứng, giả thuyết, giải thích thay thế và điều chưa biết |
| Hành động | Đầu ra cần có, chủ nhận, hạn, người kiểm chứng và đúng quyền quyết định |
| Theo dõi | Tác vụ, chỉ số vận hành, nhóm/cửa sổ, điều kiện so sánh và giới hạn quy kết |
| Lịch sử | Bản trước/sau, dữ liệu hiệu chỉnh, bằng chứng mới và quyết định thay thế |

Trước khi trình kết luận, kiểm tra mỗi nhận định quan trọng có nguồn và phạm vi tương ứng; ý kiến trái chiều còn được nhìn thấy; số người, phiếu và lượt nhắc không bị trộn; phần chưa biết có bước tiếp cụ thể. Trước khi công bố hiệu quả, cần dữ kiện sau hành động và cách so sánh phù hợp.

Kết hợp phản hồi định tính với dữ liệu vận hành giúp nhóm nhìn được cả kết quả lẫn trải nghiệm và điều kiện tạo ra nó. Khi giữ đúng nghĩa của từng nguồn, BA có thể chỉ ra vấn đề cần xử lý, điều cần kiểm tra tiếp và giới hạn của quyết định một cách rõ ràng.
