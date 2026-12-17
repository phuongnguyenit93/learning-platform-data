# Bảo đảm đại diện cho nhóm ít được lắng nghe và người dùng gián tiếp

Một nhóm dự án có thể nhận nhiều ý kiến nhưng vẫn bỏ sót người chịu tác động lớn. Người thường dự họp chưa chắc biết công việc của ca khác; người quản lý chưa chắc đại diện đầy đủ cho trải nghiệm của người nhập liệu; người không đăng nhập hệ thống vẫn có thể dựa vào dữ liệu của nó để làm việc.

BA cần nhận diện và tạo điều kiện tham gia cho các nhóm này để hiểu đúng nhu cầu, tác động và ngoại lệ. Trong module BUSINESS_ANALYSIS, cách làm đó hỗ trợ khảo sát, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị sau thay đổi. Mục tiêu là làm rõ bằng chứng từ những công việc liên quan, không phải chỉ tăng số người trong cuộc họp.

Sau bài học, bạn có thể:

- Phát hiện nhóm ít được tham gia dựa trên luồng công việc và mức chịu tác động.
- Nhận diện người dùng gián tiếp qua thông tin, quyết định và công việc họ phụ thuộc.
- Chọn người đại diện có căn cứ, nêu rõ giới hạn của mẫu khảo sát.
- Điều chỉnh kênh và cách điều phối để các nhóm có thể đóng góp thực chất.
- Truy vết phản hồi tới quyết định và kiểm tra tác động sau thay đổi.

## 1. Hiểu đúng hai nhóm cần chú ý

### 1.1. Nhóm ít được lắng nghe

Trong bài này, nhóm ít được lắng nghe là nhóm có trải nghiệm hoặc nhu cầu liên quan nhưng chưa được phản ánh đầy đủ trong hoạt động phân tích. Nguyên nhân có thể là lịch làm việc, vị trí, công cụ, cách tổ chức cuộc họp, ít quyền quyết định hoặc giả định sai rằng đã có người nói thay.

Ví dụ cần kiểm tra trong bối cảnh thực tế:

- Người làm ca khác với lịch họp của nhóm dự án.
- Nhân viên ở điểm vận hành xa hoặc ít tiếp cận kênh tài liệu đang dùng.
- Người mới nhận công việc, chưa biết những quy ước ngầm mà người lâu năm coi là hiển nhiên.
- Người xử lý trường hợp hiếm, công việc làm lại hoặc hồ sơ bị trả về.
- Nhóm có ít số lượng nhưng chịu tác động đáng kể từ một thay đổi.
- Người cần cách đọc, thao tác hoặc trao đổi khác để tham gia hiệu quả.

Không nên mặc định mọi người trong một nhóm có cùng nhu cầu. Các ví dụ là hướng khảo sát, không phải nhãn tính cách hoặc năng lực của họ.

### 1.2. Người dùng gián tiếp

Người dùng gián tiếp sử dụng kết quả, dữ liệu hoặc quyết định của một hệ thống mà có thể không trực tiếp thao tác trên hệ thống đó.

| Ví dụ | Quan hệ với giải pháp | Nhu cầu cần làm rõ |
|---|---|---|
| Người tổng hợp báo cáo vận hành | Nhận dữ liệu phiếu và sự kiện | Đúng đơn vị dòng, trạng thái và thời điểm chốt |
| Người hỗ trợ người đề nghị | Trả lời phiếu đang ở đâu hoặc cần bổ sung gì | Nguồn trạng thái đáng tin và thông tin tra cứu phù hợp |
| Người tiếp nhận dữ liệu sang quy trình khác | Dùng kết quả để làm việc tiếp | Định danh, điều kiện bàn giao và dữ liệu còn thiếu |
| Chủ quy trình | Dùng chỉ số để quyết định cải tiến | Công thức, phạm vi đo và giới hạn diễn giải |
| Khách hàng của một quy trình liên quan | Nhận kết quả thông qua nhân viên hoặc đối tác | Kết quả đúng, thời điểm và cách biết trạng thái |

Người dùng gián tiếp khác với người chỉ cần nhận thông báo dự án. Họ có một công việc hoặc quyết định phụ thuộc vào kết quả. BA cần tìm được quan hệ đó.

## 2. Vì sao danh sách người dự họp có thể chưa đủ?

Những cách bỏ sót thường gặp gồm:

- Chỉ mời người có chức danh cao hoặc người được một quản lý giới thiệu đầu tiên.
- Chỉ khảo sát các trường hợp hoàn tất thuận lợi, bỏ hồ sơ thiếu, bị trả lại hoặc còn chờ.
- Chọn người dễ sắp lịch rồi gọi họ là đại diện cho mọi ca hoặc địa điểm.
- Dùng bảng hỏi trực tuyến khi một số nhóm không tiếp cận được công cụ đó.
- Gộp ý kiến của người nhập, người duyệt và người dùng báo cáo thành “người dùng”.
- Coi không có góp ý là không có vấn đề.
- Chỉ xem số lượng nhóm mà bỏ qua mức độ tác động nếu nhu cầu của nhóm đó không được đáp ứng.

Hậu quả có thể xuất hiện muộn: biểu mẫu khó dùng trong điều kiện thực tế, công việc bổ sung chuyển sang nhóm hỗ trợ, trạng thái không đủ cho quy trình tiếp theo hoặc chỉ số không thể tính đúng. Không kết luận mọi sai sót đều do thiếu đại diện; cần kiểm tra bằng chứng của từng tình huống.

## 3. Nhận diện bằng luồng công việc và luồng thông tin

### 3.1. Đi qua một trường hợp từ đầu đến cuối

Với một hồ sơ, hỏi:

1. Ai tạo dữ liệu ban đầu và trong điều kiện nào?
2. Ai nhận, kiểm tra, sửa hoặc bổ sung thông tin?
3. Khi có lỗi, hồ sơ quay về ai; người đó phải làm thêm việc gì?
4. Ai ra quyết định, ai truyền kết quả và ai giải thích cho người hỏi?
5. Dữ liệu được gửi tới hệ thống, đối tác hoặc báo cáo nào?
6. Nếu kết quả chậm hoặc sai, ai phát hiện trước và ai chịu tác động?
7. Những trường hợp nào không đi theo luồng thuận lợi?

Có thể dùng BPMN hoặc sơ đồ bối cảnh để tìm vai trò và điểm bàn giao. Sau đó xác nhận với người thực hiện; sơ đồ do BA tự vẽ chưa chứng minh danh sách đã đủ.

### 3.2. Phân nhóm theo đặc điểm công việc có liên quan

Những chiều phân nhóm hữu ích có thể là vai trò, ca, địa điểm, tần suất sử dụng, mức kinh nghiệm, thiết bị hoặc cách tiếp cận, loại hồ sơ và tình huống ngoại lệ.

Không cần thu thập thông tin cá nhân không phục vụ câu hỏi. Khi một người cần cách tham gia khác, có thể hỏi họ điều kiện hỗ trợ phù hợp thay vì suy đoán từ tuổi, chức danh hoặc đặc điểm cá nhân.

### 3.3. Dùng bảng bao phủ đại diện

| Nhóm hoặc tình huống | Mức tác động và quan hệ | Đã có bằng chứng từ đâu? | Khoảng thiếu | Cách bổ sung |
|---|---|---|---|---|
| Người đề nghị ca A | Nhập và bổ sung hồ sơ | Đã phỏng vấn theo trường hợp | Chưa quan sát thao tác | Đi qua một hồ sơ phù hợp |
| Người đề nghị ca B | Cùng vai trò nhưng lịch và điều kiện khác | Chỉ có lời kể từ quản lý | Chưa có phản hồi trực tiếp | Buổi ngắn theo ca hoặc kênh thuận tiện |
| Nhóm hỗ trợ | Tra cứu và giải thích kết quả | Chưa được liệt kê ban đầu | Chưa biết thông tin cần dùng | Theo dõi một yêu cầu hỗ trợ |
| Người làm báo cáo | Dùng dữ liệu tổng hợp | Có tên báo cáo | Chưa rõ công thức, nguồn | Làm việc với ví dụ và dữ liệu mẫu |
| Người xử lý phiếu bị trả lại | Chịu công việc làm lại | Dữ liệu mới có tổng số | Chưa biết nguyên nhân và trải nghiệm | Chọn trường hợp trả lại để khảo sát |

Các dòng là ví dụ về cách làm, không phải kết luận rằng một tổ chức cụ thể có các nhóm này. Bảng phải được cập nhật theo nguồn và phạm vi thực tế.

## 4. Chọn đại diện có căn cứ

### 4.1. Xác định đại diện cho điều gì

Một người có thể đại diện để chia sẻ cách làm của ca mình nhưng không có quyền chấp nhận quy tắc cho toàn tổ chức. Cần tách:

- **Đại diện trải nghiệm:** cung cấp tình huống và điều kiện sử dụng.
- **Đại diện tri thức:** giải thích nghiệp vụ, dữ liệu hoặc các trường hợp đặc thù.
- **Đại diện quyết định:** được giao thẩm quyền xác nhận nội dung cụ thể.

Khi dùng một người nói thay nhóm, hỏi họ đã tham khảo những ai, phạm vi hiểu biết đến đâu và phần nào cần gặp người thực hiện trực tiếp.

### 4.2. Chọn mẫu theo câu hỏi

Khảo sát định tính có thể chủ động chọn các trường hợp khác nhau để hiểu nhu cầu và phát hiện ngoại lệ. Một vài cuộc phỏng vấn có thể cho thấy một vấn đề tồn tại; chưa đủ để nói tỷ lệ bao nhiêu phần trăm người dùng gặp vấn đề đó.

Nếu cần ước lượng mức phổ biến, phải thiết kế cách lấy dữ liệu hoặc mẫu phù hợp với tập cần suy rộng. Không biến số người phản ánh trong một nhóm nhỏ thành tỷ lệ của toàn tổ chức.

Không có số lượng đại diện cố định cho mọi nhiệm vụ. Cần cân nhắc độ khác biệt giữa các nhóm, mức tác động, câu hỏi còn mở và khả năng thông tin mới làm thay đổi quyết định. Khi còn thiếu góc nhìn quan trọng, ghi rõ giới hạn thay vì tuyên bố đã đại diện đầy đủ.

### 4.3. Tìm cả người thuận lợi và người gặp khó

Ngoài người dùng thành thạo, nên cân nhắc người mới, người ít sử dụng, người thường phải bổ sung hoặc người xử lý tình huống hiếm nếu họ liên quan đến phạm vi. So sánh giúp phát hiện quy ước ngầm và điều kiện mà giải pháp cần hỗ trợ.

Không dùng việc một người thao tác chậm làm bằng chứng họ không đủ năng lực. Cần xem hướng dẫn, thiết bị, thông tin, cách thiết kế và điều kiện công việc trước khi giải thích nguyên nhân.

## 5. Tạo điều kiện tham gia thực chất

### 5.1. Chọn kênh người tham gia dùng được

Có thể kết hợp phỏng vấn ngắn theo ca, quan sát công việc, trả lời bằng lời hoặc văn bản, đi qua bản mẫu, tài liệu dễ tìm và buổi trao đổi riêng khi phù hợp. Trước khi chọn, hỏi điều kiện và thời gian thuận tiện trong phạm vi công việc.

Không buộc mọi người cùng một hình thức nếu điều đó làm mất thông tin cần thiết. Đồng thời, phải tổng hợp kết quả về nguồn chung phù hợp để quyết định không bị chia thành nhiều luồng không liên kết.

### 5.2. Điều phối để giảm việc một nhóm lấn át

- Gửi câu hỏi và ví dụ ngắn trước nếu có thể.
- Cho thời gian suy nghĩ hoặc ghi ý kiến riêng trước phần thảo luận chung.
- Mời người trực tiếp thực hiện mô tả trường hợp của họ trước khi giải thích hoặc kết luận.
- Hỏi ý kiến khác nhau, gồm trường hợp không đi theo nhận định phổ biến.
- Không yêu cầu người ít quyền quyết định phải tranh luận trực tiếp với cấp quản lý mới được ghi nhận vấn đề.
- Khi cần, dùng buổi riêng rồi kiểm tra nội dung tổng hợp theo cách phù hợp.

Ghi nhận dữ kiện công việc và tác động, tránh biến lời kể thành đánh giá cá nhân. Nếu có ghi âm hoặc hình ảnh, phải thống nhất mục đích và cách sử dụng với người tham gia theo điều kiện của nhiệm vụ.

### 5.3. Dùng câu hỏi trung tính

Thay “màn hình mới chắc sẽ dễ hơn, đúng không?” bằng “với nhiệm vụ này, bạn sẽ tìm thông tin và thực hiện bước tiếp theo thế nào?”. Thay “vì sao bạn không làm đúng?” bằng “khi nhận phiếu này, bạn có thông tin nào và đã làm gì tiếp?”.

Cách hỏi giúp hiểu cơ chế và điều kiện. Nó cũng giảm việc người tham gia trả lời theo điều họ nghĩ nhóm dự án muốn nghe.

### 5.4. Khép vòng phản hồi

Sau khảo sát, cho người tham gia biết nhóm đã hiểu điều gì, phần nào cần kiểm tra thêm và ý kiến của họ được xử lý ra sao. Có thể ghi nhận: đưa vào yêu cầu, điều chỉnh quy trình, chuyển sang câu hỏi khác, hoãn có lý do hoặc chưa đủ căn cứ.

Không phải mọi ý kiến đều được triển khai. Tuy nhiên, sự vắng mặt trong tài liệu cuối không nên là cách duy nhất người tham gia biết ý kiến đã bị bỏ qua.

## 6. Ví dụ áp dụng vào phiếu đề nghị chi

### 6.1. Quy tắc giả lập bắt buộc

Dùng các dữ kiện sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, thuộc trưởng bộ phận.
4. Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ chưa được chọn cấp. Các nhóm được tham gia để hiểu tác động và cách đáp ứng quy tắc, không tự tạo ngoại lệ bỏ qua điều kiện.

### 6.2. Các góc nhìn dễ bị bỏ sót

Giả định bổ sung cho ví dụ: có người đề nghị theo hai ca, nhóm tiếp nhận, người hỗ trợ tra cứu và nhóm làm báo cáo. Đây là các vai trò giả lập để luyện phân tích; cần xác nhận lại trong tổ chức thực.

| Nhóm | Câu hỏi cần khảo sát | Tác động tới sản phẩm BA |
|---|---|---|
| Người đề nghị ở ca ít trùng lịch dự án | Khi phiếu bị trả lại, họ biết thiếu gì và có thể bổ sung bằng cách nào? | Luồng phản hồi, nội dung yêu cầu và cách nghiệm thu |
| Người ít gửi phiếu | Thuật ngữ hoặc hướng dẫn nào đang dựa vào kinh nghiệm ngầm? | Định nghĩa, ví dụ và thông tin hỗ trợ |
| Nhóm tiếp nhận hồ sơ chưa đủ | Tiêu chí đủ chứng từ có nhất quán; công việc làm lại ở đâu? | Quy trình, quy tắc và câu hỏi danh mục chứng từ |
| Người hỗ trợ | Cần thông tin nào để giải thích trạng thái mà không suy đoán? | Trạng thái, dấu vết, trách nhiệm và yêu cầu dữ liệu |
| Nhóm báo cáo | Một dòng là phiếu hay lượt giao; mốc thời gian ở đâu? | Đặc tả chỉ số, nguồn và kiểm tra đối soát |

Nếu chỉ hỏi hai cấp duyệt, nhóm có thể nắm ngưỡng tiền nhưng chưa hiểu nhánh bổ sung, cách người dùng biết kết quả hoặc khả năng đo dữ liệu. Nếu chỉ hỏi người đề nghị, nhóm lại có thể thiếu quyền xác nhận quy tắc và ý nghĩa dữ liệu nguồn.

### 6.3. Gắn người dùng gián tiếp với hai chỉ số

Trong bài, dùng định nghĩa làm việc:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu tiên.

Người làm báo cáo là người dùng gián tiếp cần tham gia xác nhận đơn vị, nguồn và cách tính cùng chủ chỉ số. Nhóm vận hành có thể giúp xác nhận dấu thời gian có phản ánh đúng sự kiện không. Không để một nhóm tự chọn công thức chỉ vì họ là người viết SQL.

Người có phiếu còn đang chờ cũng cần được phản ánh qua dữ liệu hoặc khảo sát. Nếu chỉ chọn phiếu đã bắt đầu xử lý để báo trung bình, những trải nghiệm chờ kéo dài có thể bị che. Chỉ số phải giữ giới hạn của nó và được trình bày cùng nhóm còn mở khi phù hợp.

## 7. Thực hành: kiểm tra độ bao phủ của kế hoạch khảo sát

### Đề bài

Nhóm cải tiến phiếu chi dùng các quy tắc ở phần 6. Đã phỏng vấn hai trưởng bộ phận và hai người đề nghị thường xuyên của ca A. Nhóm dự định chốt yêu cầu ngay sau một cuộc họp với chủ quy trình.

Có các ghi nhận giả lập:

| Mã | Ghi nhận |
|---|---|
| G01 | Ca B không trùng lịch họp; quản lý ca A nói có thể trả lời thay, nhưng chưa làm việc với ca B |
| G02 | Nhân viên mới ít gửi phiếu, chưa được hỏi vì nhóm cho rằng họ chưa có nhiều kinh nghiệm |
| G03 | Nhóm hỗ trợ không đăng nhập chức năng nhập phiếu nhưng phải trả lời phiếu đang ở đâu và thiếu gì |
| G04 | Nhóm báo cáo nhận tệp dữ liệu; chưa biết cột số lần giao có thể gồm giao lại hay không |
| G05 | Mẫu khảo sát hiện chỉ gồm phiếu đã đủ chứng từ và đã bắt đầu xử lý |
| G06 | Trong một cuộc họp, người quản lý trả lời trước mọi câu; một số người trực tiếp nhập không phát biểu |
| G07 | Một người đề nghị ít dùng công cụ nhận xét trực tuyến; nhóm chưa hỏi kênh nào thuận tiện |

Ngoài ra, có ba ca dùng để kiểm tra yêu cầu:

| Ca | Số tiền, đồng | Đủ chứng từ |
|---|---:|---|
| P01 | 19.999.999 | Có |
| P02 | 20.000.000 | Có |
| P03 | 25.000.000 | Không |

Hãy thực hiện:

1. Xác định các nhóm hoặc tình huống còn thiếu, cùng lý do cần có góc nhìn của họ.
2. Lập bảng bổ sung đại diện gồm nhóm, câu hỏi, kênh phù hợp và bằng chứng mong đợi.
3. Đề xuất cách thay đổi cuộc họp G06 mà không mặc định người im lặng không có ý kiến.
4. Nêu người dùng gián tiếp và thông tin họ cần để làm việc đúng.
5. Xác định kết quả đúng P01–P03 và chỉ ra góc nhìn nào cần kiểm tra ngoài cấp duyệt.
6. Viết một phát biểu giới hạn của khảo sát hiện tại; không suy rộng từ bốn người đã gặp.
7. Đề xuất cách phản hồi cho người tham gia sau khi tổng hợp.

### Tự đối chiếu: khoảng thiếu và cách bổ sung

| Nhóm hoặc tình huống | Câu hỏi cần biết | Cách tham gia có thể phù hợp | Bằng chứng mong đợi |
|---|---|---|---|
| Ca B | Điều kiện gửi, nhận phản hồi và bổ sung có khác ca A không? | Buổi ngắn đúng ca hoặc cách trả lời được họ xác nhận thuận tiện | Trường hợp thực tế, điểm giống/khác và tác động |
| Người mới hoặc ít dùng | Hướng dẫn, thuật ngữ nào chưa đủ để làm việc? | Đi qua một nhiệm vụ, để họ diễn giải và thao tác | Chỗ phải hỏi thêm hoặc dựa vào tri thức ngầm |
| Nhóm hỗ trợ | Cần nguồn trạng thái nào để trả lời đúng? | Đi qua yêu cầu hỗ trợ cụ thể | Thông tin, định danh và khoảng thiếu trạng thái |
| Nhóm báo cáo | Dòng dữ liệu và cách đếm hiện tại là gì? | Làm việc trên mẫu, công thức và nguồn | Đơn vị, khóa, lần giao đầu, nguồn thời gian |
| Phiếu bị trả lại hoặc còn chờ | Người dùng nhận phản hồi và xử lý tiếp ra sao? | Chọn trường hợp phù hợp để khảo sát, kiểm tra dữ liệu | Lý do, các mốc và công việc chưa có trong mẫu |
| Người khó tiếp cận công cụ góp ý | Cách trao đổi nào giúp họ cung cấp thông tin? | Hỏi trực tiếp, dùng lời hoặc hình thức phù hợp | Phản hồi không bị giới hạn bởi công cụ dự án |

Không nhất thiết mời từng người trong tổ chức, nhưng phải có cách chọn và giới hạn rõ. Quản lý ca A có thể cung cấp góc nhìn quản lý; chưa đủ căn cứ thay toàn bộ trải nghiệm ca B nếu chưa biết điều kiện của ca đó.

### Tự đối chiếu: điều phối và người dùng gián tiếp

Có thể gửi câu hỏi trước, để từng người ghi ý kiến riêng, mời người trực tiếp mô tả trường hợp trước phần tổng hợp và tổ chức trao đổi riêng nếu phù hợp. Khi tổng hợp, kiểm tra lại cách hiểu với người cung cấp tình huống. Không buộc họ phải tranh luận với quản lý để ý kiến được ghi nhận.

Nhóm hỗ trợ và nhóm báo cáo là người dùng gián tiếp trong dữ kiện. Họ cần trạng thái, lý do trả lại, mã phiếu, dấu vết và định nghĩa dữ liệu phù hợp với công việc. Cụ thể cần xác nhận phạm vi thông tin, nguồn và cách tra cứu, không tự cho rằng họ cần toàn bộ dữ liệu của hệ thống.

G05 còn thiếu trải nghiệm của người có hồ sơ chưa đủ hoặc chưa đến lượt xử lý. Nếu mục tiêu là hiểu toàn hành trình, kế hoạch phải xem lại tập khảo sát. Không dùng sự hài lòng của người đã hoàn tất thuận lợi làm kết luận cho nhóm bị trả lại.

### Tự đối chiếu: quy tắc và giới hạn

P01 thuộc trưởng bộ phận; P02 thuộc giám đốc; P03 phải trả lại bổ sung trước khi chọn cấp. Ngoài cấp duyệt, cần kiểm tra người đề nghị có biết phải bổ sung gì, nhóm tiếp nhận có tiêu chí rõ và người hỗ trợ/báo cáo có nhận được trạng thái đúng không.

Một phát biểu giới hạn phù hợp là:

> Kết quả hiện tại phản ánh hai trưởng bộ phận và hai người đề nghị thường xuyên của ca A, với các trường hợp đã đủ chứng từ và bắt đầu xử lý. Chưa có bằng chứng trực tiếp từ ca B, người ít dùng, nhóm hỗ trợ, nhóm báo cáo hoặc hồ sơ còn thiếu/chờ; vì vậy chưa đủ căn cứ kết luận nhu cầu và tác động của toàn bộ nhóm liên quan đã được bao phủ.

Không biến số người đã gặp thành tỷ lệ đại diện, cũng không kết luận ca B chắc chắn có nhu cầu khác. Khoảng thiếu cho biết cần kiểm tra trước khi chốt các yêu cầu chịu ảnh hưởng.

### Tự đối chiếu: khép vòng phản hồi

Sau tổng hợp, gửi hoặc trao đổi lại bản tóm tắt theo kênh phù hợp: điều đã hiểu, ví dụ liên quan, nội dung dự kiến thay đổi và câu hỏi còn mở. Cho người tham gia cách chỉ ra hiểu sai trong khoảng thời gian được thống nhất.

Với ý kiến chưa chọn, nêu lý do như ngoài phạm vi đợt này, cần thêm bằng chứng hoặc xung đột với quy tắc đang áp dụng. Với quyết định quan trọng, ghi người có thẩm quyền xác nhận. Phản hồi của nhóm trải nghiệm không tự thay quyền quyết định, nhưng phải được xem xét trong lập luận.

## 8. Theo dõi tác động sau khi thay đổi

Đại diện không chỉ cần ở giai đoạn đầu. Khi có bản mẫu, bộ quy tắc hoặc giải pháp, kiểm tra lại các tình huống đã phát hiện. Sau triển khai, cân nhắc phân tích theo nhóm công việc liên quan nếu dữ liệu và mục đích phù hợp.

Ví dụ, một chỉ số trung bình chung có thể che việc một ca hoặc nhóm phiếu còn phải bổ sung nhiều lần. Nếu phân nhóm, phải có định nghĩa, số lượng và giới hạn; không so sánh các nhóm rất nhỏ rồi kết luận về năng lực con người.

Các câu hỏi theo dõi có thể là:

- Người ít dùng có hiểu phản hồi và làm tiếp được không?
- Nhóm hỗ trợ có giảm việc phải hỏi lại nguồn trạng thái không?
- Người làm báo cáo có tính lại được chỉ số theo cùng định nghĩa không?
- Công việc bị loại ở một bước có chuyển sang nhóm khác không?
- Có nhóm hoặc tình huống mới xuất hiện mà bản đồ ban đầu chưa bao phủ không?

Không mặc định giải pháp dùng được với nhóm phổ biến là đã phù hợp mọi điều kiện trong phạm vi. Mức kiểm tra cần cân đối với tác động và khác biệt thực tế.

## 9. Kiểm tra trước khi chốt nhu cầu và yêu cầu

- Đã đi theo cả hồ sơ thuận lợi, thiếu, bị trả lại và còn chờ chưa?
- Các nhóm được chọn dựa trên công việc và tác động, hay chỉ vì dễ tiếp cận?
- Người đại diện đang cung cấp trải nghiệm, tri thức hay quyết định; phạm vi có rõ không?
- Có người dùng dữ liệu hoặc kết quả mà không thao tác trực tiếp chưa được nhận diện không?
- Kênh, lịch và cách điều phối có cho phép các nhóm tham gia thực chất không?
- Kết luận định tính có được giữ đúng phạm vi, tránh biến thành tỷ lệ toàn tổ chức không?
- Phản hồi đã được truy vết và giải thích cách xử lý chưa?
- Các góc nhìn còn thiếu có được ghi cùng tác động lên quyết định không?

Bảo đảm đại diện giúp BA hiểu việc thay đổi được trải nghiệm ở nhiều điểm trong hệ thống. Kết quả cần thể hiện bằng những câu hỏi được làm rõ, yêu cầu có căn cứ và tác động được kiểm tra, thay vì chỉ một danh sách người đã được mời.