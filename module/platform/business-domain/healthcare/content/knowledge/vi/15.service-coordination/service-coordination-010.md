# Đối chiếu dịch vụ đã làm nhưng chưa ghi nhận trạng thái hoàn tất

> **Trọng tâm bài học:** Đối chiếu hai chiều giữa bằng chứng thực hiện hợp lệ và trạng thái điều phối theo đúng việc, phạm vi, phiên bản và mốc quan sát. **Nguyên tắc cốt lõi:** Sửa đúng nơi bằng đúng thẩm quyền, giữ lịch sử và kiểm tra lại; lời báo, bản kết quả hoặc khoản đã thu riêng lẻ không cho phép tự kết luận hoàn thành hay tạo thêm hoạt động, kết quả và phí.

## Mục tiêu học tập

- Phân biệt thông tin chưa xác minh, thiếu phản ánh, sai liên kết, hoàn thành một phần và hoàn tất sai bằng căn cứ của từng loại.
- Thiết kế bảng đối soát hai chiều, có khóa ghép, khối lượng, nguồn, phiên bản và thời điểm trích xuất rõ ràng.
- Chỉ ra người đề nghị, người duyệt, người sửa và bằng chứng đọc lại cần có trước khi đóng một ngoại lệ.
- Xử lý bản nguồn thay đổi, sự kiện lặp hoặc báo cáo cũ mà không viết lại thời gian, sinh thêm lần thực hiện hay bản kết quả.
- Tính riêng phí hợp lệ, tiền phân bổ, ứng trước, phải thu và phải hoàn của từng bên trong ca giả lập.

## 1. Phạm vi: đối soát bằng chứng, không hoàn tất hộ công việc

Một bộ phận báo đã hoàn thành dịch vụ, trong khi bảng điều phối vẫn hiển thị “đang thực hiện”. Nếu nhân viên chỉ bấm hoàn tất để làm sạch hàng đợi, hệ thống có thể ghi nhận nhầm công việc chưa xong. Nếu tạo lại yêu cầu để “đẩy trạng thái”, công việc hoặc khoản phí có thể bị nhân đôi. Ngược lại, chỉ tin màn hình trung tâm có thể khiến cơ sở yêu cầu làm lại phần đã được xác nhận hoàn thành.

Bài học phân tích cách đối chiếu **một hoạt động thực tế đã được nguồn có thẩm quyền xác nhận** với **trạng thái đang được hệ thống điều phối phản ánh**, sau đó sửa đúng đối tượng và giữ được lịch sử. “Đã làm” trong lời kể ban đầu chỉ là thông tin cần xác minh; nó chưa mặc nhiên là kết luận của cuộc đối soát.

Nội dung thuộc BUSINESS_DOMAIN_HEALTHCARE, nối lịch hẹn, tiếp nhận, lượt khám, chỉ định, công việc, bản kết quả và viện phí/bảo hiểm. Kiến thức BA cơ bản đã có trong BUSINESS_ANALYSIS; trọng tâm ở đây là ranh giới bằng chứng, phiên bản, quyền sửa và tác động dây chuyền của một trạng thái sai.

**Giới hạn học tập:** Toàn bộ mã, vai trò, đơn vị, số tiền, thời điểm và chính sách trong bài đều giả lập. Dịch vụ được ký hiệu trừu tượng; bản kết quả chỉ được xét mã, phiên bản và trạng thái phát hành. Bài không dùng dấu hiệu sức khỏe để suy đoán dịch vụ đã được thực hiện, không hướng dẫn chẩn đoán, điều trị, đọc kết quả hoặc thực hiện thao tác chuyên môn. Khi cần xác nhận thuộc thẩm quyền chuyên môn, BA chỉ mô tả nguồn xác nhận và người được phép cung cấp đầu vào đó, không thay họ kết luận.

## 2. Tách các đối tượng trước khi tìm nguyên nhân

Một màn hình có chữ “xong” nhưng không nói rõ đối tượng rất khó dùng để đối chiếu. BA cần thống nhất đơn vị đối soát trước khi thống kê các trường hợp còn treo.

| Đối tượng | Câu hỏi vận hành | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Đang tham chiếu đúng người theo định danh nào? | Hai mã giống tên là cùng người; một quyết định gộp hồ sơ tự cho phép chuyển tiền |
| Lịch hẹn | Đã bố trí khung giờ, nguồn lực và xác nhận đến đâu? | Lịch đã qua giờ hoặc đã check-in nghĩa là đã thực hiện dịch vụ |
| Lượt tiếp nhận/phục vụ | Hoạt động đang thuộc ngữ cảnh và cơ sở nào? | Lượt đã kết thúc thì mọi công việc, kết quả và viện phí đều hoàn tất |
| Yêu cầu/chỉ định dịch vụ | Phạm vi nào được người có thẩm quyền cho phép? | Có yêu cầu hợp lệ là đã cung cấp xong dịch vụ |
| Công việc điều phối | Ai nhận trách nhiệm, việc thuộc hàng đợi nào? | Người nhận việc đã bắt đầu hoặc hoàn thành |
| Lần thực hiện | Hoạt động nào đã được nguồn có trách nhiệm xác nhận, khối lượng bao nhiêu? | Một thông báo hoặc một lần gửi lại tương ứng một lần thực hiện mới |
| Bản kết quả | Tài liệu nào, của lần nào, phiên bản nào và đã được phép phát hành chưa? | Có tệp đính kèm là hoàn thành đúng người, đúng phạm vi hoặc đủ điều kiện thu phí |
| Dòng phí và chứng từ tiền | Nghĩa vụ nào được ghi nhận, từng bên đã trả hoặc được hoàn bao nhiêu? | Có dòng phí hay biên lai là bằng chứng duy nhất rằng dịch vụ đã làm |
| Hồ sơ đối soát | Chênh lệch nào đã được xác minh và quyết định sửa ra sao? | Hồ sơ đối soát đã đóng là mọi nghĩa vụ liên quan đều đã kết thúc |

**Đơn vị đối soát đề xuất cho ca học tập** là một dòng gồm: cơ sở + mã yêu cầu + dòng dịch vụ + mã lần thực hiện hoặc đơn vị công việc + phạm vi số lượng + phiên bản nguồn. Không lấy riêng mã phiếu hoặc mã người bệnh làm khóa quyết định. Một phiếu có ba dịch vụ, trong đó hai dịch vụ đã làm, không cho phép ghi cả phiếu “đã thực hiện đủ”.

Nếu chưa có mã lần thực hiện đáng tin cậy, hồ sơ phải ghi “chưa xác định được đơn vị đối soát” và giao người xác minh. Không tự ghép theo tên, số tiền hoặc khoảng thời gian gần nhau để tạo cảm giác đã khớp.

## 3. Phân biệt lời báo đã làm với bằng chứng đã xác nhận

### 3.1. Các lớp thông tin không có cùng sức nặng

| Dữ kiện thu nhận | Giá trị khi đối soát | Việc cần làm trước khi đổi trạng thái |
|---|---|---|
| Người dùng nhắn “tôi đã làm rồi” | Mở đầu mối cần xác minh; giữ người báo và thời điểm | Xác định đúng việc/lần, nguồn chịu trách nhiệm và xác nhận hợp lệ |
| Ảnh chụp màn hình có chữ “hoàn tất” | Gợi ý nơi cần tra cứu; có thể cũ hoặc thiếu ngữ cảnh | Tra bản ghi nguồn hiện hành theo quyền, không chỉ nhìn ảnh |
| Nhật ký giao nhận thông báo | Chứng minh lần truyền/nhận hoặc lỗi truyền tương ứng | Kiểm tra nội dung nghiệp vụ, phiên bản và kết quả áp dụng riêng |
| Sự kiện hoàn thành từ nguồn đã được cơ sở chỉ định | Bằng chứng vận hành nếu đúng chủ thể, phạm vi, quyền và phiên bản | Kiểm tra tính hiệu lực, khả năng bị thay thế và liên kết tới việc cần sửa |
| Văn bản xác nhận thủ công được quy trình giả lập cho phép | Có thể là căn cứ trong nhánh ngoại lệ nếu đủ người, phạm vi và phê duyệt | Lưu tham chiếu bản xác nhận, lý do dùng nhánh thủ công và hạn rà soát |
| Bản kết quả hợp lệ gắn cùng lần thực hiện | Bằng chứng hỗ trợ về chuỗi đầu ra | Không bỏ qua kiểm tra định danh, phạm vi, phiên bản và nguồn thực hiện |
| Phiếu thu hoặc dòng đề nghị tính phí | Bằng chứng về khoản tiền hoặc ý định ghi phí | Không dùng để kết luận thay đơn vị thực hiện |

“Đã xác nhận” không chỉ là một ô đã tích. Nó phải trả lời: ai xác nhận điều gì, cho đối tượng nào, dựa vào nguồn nào, có quyền tại thời điểm đó không, và bản xác nhận ấy còn hiệu lực không?

Trong một cơ sở, bản ghi của hệ thống nguồn có thể được xem là căn cứ chính cho tiến độ. Tuy nhiên, **tên hệ thống không làm mọi bản ghi trong nó tự trở thành đúng**. Một sự kiện được nguồn đính chính là nhập nhầm vẫn cần được loại khỏi góc nhìn hiện hành theo quyết định có quyền, đồng thời giữ lịch sử. Không áp quy tắc máy móc “nguồn luôn thắng” khi chính liên kết hoặc tính hợp lệ của nguồn đang bị tranh chấp.

### 3.2. Điều kiện đủ bằng chứng là chính sách cần được chỉ rõ

Với tình huống giả lập trong bài, xác nhận hoàn thành hợp lệ phải có:

1. Đúng cơ sở, hồ sơ và lượt được phép liên kết; không có tranh chấp định danh còn mở.
2. Mã yêu cầu, dòng dịch vụ và lần thực hiện khớp phạm vi được giao.
3. Nguồn xác nhận được cho phép, người xác nhận có thẩm quyền đối với loại xác nhận đó.
4. Khối lượng thực hiện và cách chốt phạm vi được ghi rõ; không lấy một phần thay cho toàn bộ.
5. Thời điểm thực tế, thời điểm ghi nhận, mã sự kiện và phiên bản có thể truy lại.
6. Chưa có bản đính chính hợp lệ làm thay đổi kết luận đang dùng.

Đây là hợp đồng bằng chứng của ca học tập, không phải quy định bắt buộc của HL7 hay mọi cơ sở y tế. Khi triển khai, BA cần làm rõ nguồn nào được dùng, nhánh xác nhận thủ công nào được cho phép và ai chịu trách nhiệm khi các nguồn mâu thuẫn. Một cấu hình “cần hai nguồn” cũng không tự có ý nghĩa nếu hai màn hình thực ra cùng sao chép một bản ghi gốc.

## 4. Hai chiều đối soát: tìm thiếu hoàn tất và tìm hoàn tất sai

Nếu chỉ bắt đầu từ hàng đợi chưa xong, báo cáo sẽ không phát hiện những việc trung tâm đã ghi hoàn tất nhưng nguồn không có xác nhận hợp lệ. Vì vậy cần đối chiếu cả hai chiều trên cùng phạm vi và mốc chốt.

### 4.1. Từ nguồn thực hiện sang hệ thống điều phối

Câu hỏi: “Những lần đã được xác nhận hoàn thành tại nguồn đã được trung tâm phản ánh đúng chưa?”

Các nhóm cần phân loại:

- Có đúng mã việc, trạng thái trung tâm còn cũ: ứng viên sửa phản ánh trạng thái.
- Có sự kiện nhưng thiếu liên kết tới việc trung tâm: ngoại lệ liên kết, không tạo việc mới tùy tiện.
- Có nhiều thông báo cùng mã sự kiện: lặp truyền, không tính nhiều lần hoàn thành.
- Chỉ xác nhận một phần: cập nhật phần thực hiện hợp lệ, không đóng phạm vi còn lại.
- Bản nguồn đã bị thay thế: dùng bản hiện hành cho kết luận mới, giữ phiên bản mà báo cáo cũ từng thấy.

### 4.2. Từ trung tâm sang nguồn thực hiện

Câu hỏi: “Mọi việc trung tâm đang gọi là hoàn tất có căn cứ đúng phạm vi không?”

Các nhóm cần phân loại:

- Có xác nhận hợp lệ, liên kết khớp: không có lệch ở trục tiến độ.
- Chỉ có biên nhận truyền: trung tâm đang hiểu nhầm nhận thông báo thành hoàn thành.
- Không tìm thấy nguồn: chưa kết luận không làm; trước hết kiểm tra quyền, phạm vi truy vấn và độ đầy đủ của dữ liệu.
- Nguồn xác nhận đã được đính chính: mở ngoại lệ hoàn tất sai, chuyển đúng người xử lý.
- Trung tâm tham chiếu nhầm lần/hồ sơ: xử lý liên kết có thẩm quyền; không sửa bằng cách đổi tên hay gộp hồ sơ cho “khớp”.

### 4.3. Các nhóm so sánh phải đầy đủ, không nhân bản

Có thể mô tả ba tập của một đợt: đã khớp, có ở nguồn nhưng chưa phản ánh đúng tại trung tâm, có ở trung tâm nhưng chưa có căn cứ nguồn phù hợp. Các bản ghi chưa đủ khóa hoặc mâu thuẫn không bị loại khỏi báo cáo; chúng nằm ở nhóm “chưa đủ điều kiện ghép”, có số lượng và chủ xử lý riêng.

Khi một lần thực hiện có hai phiên bản tài liệu và ba lần chuyển thông báo, báo cáo vẫn cần giữ **một đơn vị thực hiện**. Bảng lịch sử tài liệu và bảng lần truyền là các bảng con để truy vết. Nếu nối mọi bảng thành sáu dòng rồi cộng khối lượng/phí, chính báo cáo đối soát đã tạo sai lệch.

## 5. Mốc thời gian, phiên bản và giới hạn của ảnh chụp dữ liệu

Một chênh lệch có thể đúng tại 10:00 nhưng không còn đúng lúc 10:20 vì sự kiện vừa tới trung tâm. Điều đó không làm báo cáo 10:00 trở thành giả. Vấn đề là báo cáo có nói rõ mình đã nhìn dữ liệu nào không.

| Trường thời gian | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| Thời điểm hoạt động được nguồn xác nhận đã kết thúc | Mốc của hoạt động thực tế theo nguồn có trách nhiệm | Lấy thời gian nhân viên mở báo cáo làm giờ hoàn thành |
| Thời điểm nguồn ghi nhận | Khi nguồn lưu xác nhận | Coi hoạt động vừa xảy ra chỉ vì nhập bổ sung muộn |
| Thời điểm trung tâm nhận thông báo | Mốc nhận bản tin/tệp | Coi nhận là đã áp dụng thành công |
| Thời điểm trung tâm áp dụng | Khi trạng thái phản ánh được cập nhật | Ghi lùi giờ áp dụng để che độ trễ |
| Thời điểm lấy dữ liệu và mốc chốt đợt | Phạm vi quan sát của kết luận | Trộn hai lần trích xuất rồi gọi là cùng một ảnh chụp |
| Thời điểm người có quyền quyết định sửa | Mốc trách nhiệm với quyết định | Đồng nhất với giờ thực hiện hoặc giờ phát hành tài liệu |

Các mốc phải có múi giờ hoặc quy ước đủ rõ. Trong ca bên dưới, mọi thời điểm là ngày giả lập D, UTC+07:00. Không tính độ trễ bằng cách trừ hai đồng hồ chưa được đối chiếu hoặc hai trường mang ý nghĩa khác nhau.

Nếu phiên bản nguồn thay đổi trong lúc đang duyệt, không áp kết luận lên bản mới chỉ vì cùng mã yêu cầu. Dòng đối soát phải lưu phiên bản đã được xem, so với phiên bản hiện hành trước khi áp dụng. Nếu khác, giữ bản đề nghị cũ để tra cứu và đưa về bước xác minh phù hợp. Việc chạy lại có mã phiên bản đợt mới, liên kết đợt trước và lý do chạy lại.

## 6. Mô hình hồ sơ đối soát và phân quyền sửa

### 6.1. Một dòng đối soát tối thiểu

| Nhóm | Dữ kiện cần có |
|---|---|
| Định danh | Mã đợt/dòng, cơ sở, hồ sơ, lượt, yêu cầu, dòng dịch vụ, việc/lần và khối lượng |
| Hai phía so sánh | Mã bản ghi, trạng thái, phiên bản, nguồn và thời điểm trích xuất của mỗi phía |
| Bằng chứng | Mã sự kiện, người xác nhận, hiệu lực, bản thay thế/đính chính nếu có |
| Chênh lệch | Loại lệch, thời điểm phát hiện, phần đã đủ căn cứ và phần còn nghi vấn |
| Trách nhiệm | Người theo dõi, đơn vị có quyền sửa, người duyệt nếu quy trình yêu cầu, hạn rà soát |
| Phương án | Sửa phản ánh, sửa nguồn, sửa liên kết, nhận lại sự kiện cũ hoặc chưa sửa do thiếu bằng chứng |
| Kết quả | Trạng thái trước/sau, phiên bản sau sửa, mã quyết định và kết quả kiểm tra lại |
| Tác động khác | Kết quả, phí, thu/hoàn, báo cáo và thông báo nào cần đối chiếu riêng |

Danh mục trên là dữ liệu yêu cầu nghiệp vụ, không phải một schema kỹ thuật bắt buộc. Người chỉ cần xử lý trạng thái không được nhận toàn bộ nội dung tài liệu, số tài khoản hoặc thông tin bảo hiểm chi tiết nếu không cần cho vai trò.

### 6.2. Ai được làm gì?

| Vai trò giả lập | Được làm | Không được làm chỉ nhờ vai trò đó |
|---|---|---|
| Điều phối | Phát hiện lệch, lập hồ sơ, xác định việc đang treo và theo dõi tiến độ | Tự xác nhận dịch vụ đã thực hiện thay nguồn |
| Người phụ trách xác nhận tại đơn vị thực hiện | Xác nhận hoặc đính chính thông tin thực hiện trong phạm vi được giao | Tự chuyển tiền hay sửa yêu cầu của người khác |
| Quản trị dữ liệu nghiệp vụ | Sửa liên kết hoặc phản ánh trạng thái theo quyết định hợp lệ và quyền cụ thể | Sửa nội dung chuyên môn hoặc xóa lịch sử để báo cáo sạch |
| Người duyệt ngoại lệ | Duyệt phương án đối soát theo loại ngoại lệ được phân công | Vượt mọi giới hạn cơ sở, hồ sơ hoặc phiên bản |
| Nhóm tích hợp | Tra tình trạng nhận/áp dụng; hỗ trợ xử lý lại đúng sự kiện cũ theo quy trình | Tạo xác nhận thực hiện mới để bù bản tin lỗi |
| Viện phí | Đối chiếu phí/phân bổ; lập điều chỉnh theo thẩm quyền và chứng từ | Coi việc hoàn tất trạng thái là quyền tự thu/hoàn |
| Kiểm soát truy cập/kiểm toán | Kiểm tra truy cập và dấu vết theo phạm vi | Phổ biến nhật ký chứa dữ liệu nhạy cảm cho mọi nhân viên |

BA cần ghi rõ sự khác biệt giữa **đề nghị sửa**, **duyệt sửa**, **thực thi sửa** và **xác nhận kiểm tra lại**. Tùy chính sách giả lập, một số thao tác có thể tự động khi đủ điều kiện; điều đó không có nghĩa bỏ kiểm tra quyền, phiên bản, căn cứ và lưu vết.

## 7. Quy trình từ báo lệch đến kiểm tra lại

```mermaid
flowchart TD
    A[Nhận thông tin hoặc phát hiện lệch] --> B[Chốt phạm vi và ảnh chụp hai phía]
    B --> C[Ghép theo đúng khóa và phiên bản]
    C --> D{Đủ bằng chứng hợp lệ?}
    D -- Chưa --> E[Giữ ngoại lệ có chủ và hạn xác minh]
    D -- Có --> F{Trạng thái và phạm vi đã khớp?}
    F -- Có --> G[Lưu căn cứ không cần sửa]
    F -- Chưa --> H[Phân loại nơi cần sửa và tác động]
    H --> I[Người có quyền duyệt theo quy trình]
    I --> J{Quyền và phiên bản còn đúng?}
    J -- Không --> E
    J -- Có --> K[Áp dụng có lưu bản trước sau]
    K --> L[Đối chiếu lại trạng thái và liên kết]
    L --> M[Kiểm tra kết quả phí và thông báo không nhân đôi]
    M --> N{Đủ tiêu chí đóng phạm vi?}
    N -- Chưa --> E
    N -- Đủ --> O[Đóng đúng ngoại lệ và giữ việc còn mở]
    G --> O
```

### Bước 1: ghi nhận, không kết luận sớm

Lưu người báo, đúng mã việc/lần, nội dung họ quan sát và thời điểm. Nếu nhân viên chỉ biết mã phiếu, giao tìm đúng dòng/lần trước. Không biến lời báo thành xác nhận hoàn thành. Trong khi chờ, điều phối phải thấy công việc đang được xác minh để tránh giao lại vô tình; việc có giữ hay chặn hành động nào phải theo chính sách được duyệt, không tự suy ra dừng hoạt động chuyên môn.

### Bước 2: chốt dữ liệu đủ để so sánh

Lấy đúng phạm vi được cấp quyền của nguồn và trung tâm, ghi phiên bản và các mốc thời gian. Nguồn không truy cập được khác với “nguồn không có hoạt động”. Nếu dữ liệu không đầy đủ, báo cáo phải giữ trạng thái chưa đủ bằng chứng, người phụ trách và lịch rà soát.

### Bước 3: xác minh loại lệch

Không dùng một nhãn “lỗi đồng bộ” cho mọi trường hợp. Nguồn có thể thiếu xác nhận, trung tâm có thể áp sai, hai bên có thể liên kết khác lần, hoặc cả hai đang mô tả đúng nhưng ở hai mức khối lượng khác nhau. Mỗi loại có chủ xử lý khác nhau.

### Bước 4: chọn sửa ở đúng nơi

- Nguồn đúng và trung tâm thiếu phản ánh: xem xét nhận lại đúng sự kiện cũ hoặc áp bản sửa phản ánh có căn cứ.
- Nguồn chưa có xác nhận: đơn vị có trách nhiệm xác minh; điều phối không tự tạo xác nhận thay họ.
- Nguồn đã đính chính: theo quyết định hợp lệ, sửa góc nhìn trung tâm và đối soát tác động liên quan.
- Sai liên kết: giữ dữ liệu gốc, chuyển người có quyền sửa liên kết và kiểm tra các đối tượng bị ảnh hưởng.
- Chỉ báo cáo chậm: sửa/đồng bộ góc nhìn báo cáo, không sửa lại hoạt động nguồn đã đúng.

### Bước 5: áp dụng và kiểm tra lại

Trước áp dụng, đối chiếu lại bản hiện hành và quyền. Sau áp dụng, đọc lại trạng thái, phiên bản và liên kết, kiểm tra lịch sử trước/sau. Một thông báo “đã lưu” chưa chứng minh các hệ thống phụ thuộc đã phản ánh đúng. Cần chỉ ra nơi nào đã khớp và nơi nào vẫn cần theo dõi.

**Nguyên tắc chống nhân đôi:** sửa phản ánh không tạo hoạt động thực tế mới. Việc xử lý lại cùng sự kiện phải truy về cùng mã việc/lần; phiên bản tài liệu không làm tăng số lần thực hiện; hệ thống tài chính phải nhận biết căn cứ cũ thay vì sinh thêm khoản phí chỉ vì có thông báo hoàn tất tới lần thứ hai.

## 8. Sản phẩm mẫu: hai chiều, ba kết luận khác nhau

### 8.1. Phạm vi và giả định

Cơ sở giả lập CS-T10 mở đợt đối soát `DS-T10/v1` lúc 10:00 ngày D, UTC+07:00. Bộ dữ liệu được lấy tại cùng mốc chốt, gồm bản xác nhận của nguồn thực hiện và ảnh chụp trung tâm. Người bệnh, hồ sơ, lượt và ba yêu cầu sau đã được đối chiếu đúng; không có tranh chấp định danh trong ca chính.

- Hồ sơ `HS-T10`, lượt `LK-T10`, phiếu `PC-T10` có ba dòng A/B/C.
- Mỗi dòng trong ca có một đơn vị yêu cầu. Các mã chỉ là dịch vụ trừu tượng, không mang ý nghĩa chuyên môn.
- Xác nhận thực hiện được nguồn `SRC-T10` lưu theo người có thẩm quyền. Điều phối được xem metadata cần thiết, không phải nội dung kết quả.
- Chính sách giả lập chỉ cho tính phí sau xác nhận thực hiện hợp lệ. Một khoản nộp trước cho phần chưa đủ căn cứ vẫn được tách riêng, không tự thành phí.
- Đính chính không thực hiện và việc đảo phí phải có quyết định tương ứng. Việc hoàn chỉ được coi là đã chi khi nguồn giao dịch xác nhận thành công.
- Không có thuế, phí hủy, phí cổng thanh toán, dịch vụ ngoài ba dòng hoặc dòng tiền khác.

### 8.2. Ảnh chụp lúc 10:00

| Dòng | Nguồn thực hiện đã biết tại mốc chốt | Trung tâm | Kết luận đối soát ban đầu |
|---|---|---|---|
| A: `YC-A` / `CV-A` / `TH-A` | `EV-A01/v1`: kết thúc 09:30, lưu 09:31, đủ 1/1; người xác nhận hợp lệ; chưa bị thay thế | `CV-A/v4`: đang thực hiện từ 09:10; sự kiện hoàn thành chưa áp dụng | Nguồn có căn cứ hợp lệ, trung tâm thiếu phản ánh; xác minh kênh nhận/áp dụng rồi sửa đúng việc |
| B: `YC-B` / `CV-B` | `NOTE-B01`: người dùng báo “đã xong” lúc 09:42; chưa có mã lần và xác nhận nguồn phù hợp | `CV-B/v2`: đã nhận, chưa bắt đầu theo dữ kiện trung tâm | Chưa đủ bằng chứng; không đổi hoàn tất, không kết luận chắc chắn chưa làm |
| C: `YC-C` / `CV-C` / `TH-C` | Bản xác nhận cũ `EV-C01/v1` được đính chính bởi `EV-C01/v2` lúc 09:50, lưu 09:51: ghi nhầm, thực tế chưa có hoạt động; `QD-C/v1` duyệt xử lý lúc 09:55 | `CV-C/v5`: hoàn tất theo bản cũ lúc 09:20 | Hoàn tất sai sau đính chính; sửa theo quyết định có thẩm quyền và bảo toàn bản cũ |

A được phát hiện bằng chiều nguồn → trung tâm. C được phát hiện bằng chiều trung tâm → nguồn hiện hành. B cho thấy vì sao không nên đặt tên toàn bộ danh sách là “dịch vụ đã làm chưa hoàn tất”: nếu làm vậy, lời báo chưa xác minh đã bị nâng thành sự thật.

Đính chính C là dữ kiện đã có thẩm quyền trong ca giả lập, không phải suy luận của người đối soát từ một trạng thái trống. Nếu thiếu `QD-C/v1` hoặc đính chính đang bị tranh chấp, phải giữ ngoại lệ chờ rà soát, không tự áp kết luận của ca chính.

### 8.3. Cách xử lý có người chịu trách nhiệm

| Mốc | Diễn biến | Bằng chứng cần giữ | Điều không được làm |
|---|---|---|---|
| 10:00 | Điều phối lập ba dòng `DT-A`, `DT-B`, `DT-C` | Ảnh chụp `DS-T10/v1`, khóa ghép, phiên bản hai phía | Bấm hoàn tất cả phiếu |
| 10:04 | Nhóm tích hợp xác định A có lỗi chậm áp dụng, không phải lần thực hiện mới | Tham chiếu `EV-A01/v1`, trạng thái nhận/áp dụng và đầu mối xử lý | Tạo `TH-A2` để đẩy luồng |
| 10:06 | Trung tâm nhận lại đúng sự kiện A | Mã gốc, lần nhận lại và kết quả kiểm tra phiên bản | Tính nhận lại thành thực hiện lần hai |
| 10:12 | Người có quyền cho áp dụng; trung tâm có `CV-A/v5`, phản ánh hoàn thành 1/1 | Quyết định/kiểm tra tự động theo chính sách, bản trước/sau; kết thúc thực tế vẫn 09:30 | Ghi giờ áp dụng thành 09:30 để che độ trễ |
| 10:14 | Người có quyền xử lý C theo `QD-C/v1`; tạo `CV-C/v6` với nhãn nội bộ “đã đính chính: chưa thực hiện” | Liên kết v5 → v6, nguồn v2, lý do và người áp dụng | Xóa `CV-C/v5`, giả rằng nó chưa từng được ghi hoàn tất |
| 10:20 | Chạy lại `DS-T10/v2`, mốc chốt 10:20 | Dữ liệu mới, liên kết v1, kết quả kiểm tra A/C | Ghi đè kết luận và ảnh chụp của đợt 10:00 |
| 10:20 | B vẫn chưa có xác nhận; giao đầu mối nguồn rà soát lúc 10:40 theo mục tiêu hành chính giả lập | Người theo dõi, điều đang thiếu và mốc rà soát | Đóng B chỉ vì A/C đã khớp hoặc vì hết hạn rà soát |

Nhãn “đã đính chính: chưa thực hiện” là nhãn thiết kế của ca, không phải tuyên bố đây là một mã TaskStatus chuẩn FHIR. Trạng thái hiện hành và chuỗi sự kiện phải phù hợp mô hình mà cơ sở chọn; BA không ép hệ thống nguồn đi lùi qua các bước giả chỉ để sửa màn hình.

### 8.4. Kết quả không được sinh thêm vì sửa trạng thái

A đã có tài liệu `TL-A/v1`, sau đó `TL-A/v2` sửa một nhãn hành chính; cả hai cùng tham chiếu `TH-A`. Đơn vị phát hành có quyền xác nhận v2 là bản hiện hành. Đợt đối soát không tạo `TL-A/v3` và không chỉnh nội dung của tài liệu để làm bằng chứng cho thao tác của mình.

Trong ca chính, có **một lần thực hiện hợp lệ A, một tài liệu với hai phiên bản**. Có thể có nhiều lần truyền thông báo, nhưng không lấy số lần truyền hay số phiên bản làm số dịch vụ. B chưa xác định được lần thực hiện hợp lệ. C có lịch sử một xác nhận nhập nhầm đã bị đính chính, không được tính như một hoạt động thực tế thứ hai.

Nếu A mới chỉ có xác nhận thực hiện còn tài liệu chưa phát hành, việc sửa trạng thái công việc không cho phép tự phát hành tài liệu. Nếu bản kết quả cần sửa, đó là luồng của người có thẩm quyền phát hành, được liên kết vào hồ sơ đối soát chứ không bị người điều phối làm thay.

### 8.5. Bộ đầu ra bàn giao và lý do thiết kế

Sản phẩm của đợt không phải một danh sách đã được bấm hoàn tất. Bộ bàn giao gồm ảnh chụp v1/v2, bảng kết luận từng dòng, tham chiếu quyết định và đọc lại, sổ tài liệu, bảng tiền trước/sau hoàn ở mục 9 và danh sách việc còn mở. Bảng dưới là bản tổng hợp cho người kiểm soát được cấp quyền, không phải dữ liệu mặc định hiển thị cho mọi vai trò.

| Dòng tại mốc 10:20 | Kết luận và bằng chứng áp dụng | Kết quả đọc lại bắt buộc | Phạm vi đóng và việc tiếp tục |
|---|---|---|---|
| DT-A | Thiếu phản ánh đã được sửa; dùng EV-A01/v1 và quyết định áp dụng 10:12 | CV-A/v5 đủ 1/1, kết thúc thực tế 09:30; giữ v4 và lần nhận lại; TH-A vẫn một lần, TL-A vẫn hai phiên bản | Đóng lệch phản ánh A sau đọc lại; viện phí vẫn theo dõi BH phải thu 200.000, không gọi đã tất toán |
| DT-B | Chưa đủ bằng chứng; chỉ có NOTE-B01 | CV-B/v2 và lời báo còn nguyên; chưa tạo mã lần, xác nhận hoặc phí từ lời báo | Không đóng xác minh; đầu mối nguồn theo dõi tới rà soát 10:40; 120.000 ứng trước vẫn riêng |
| DT-C | Hoàn tất sai được đính chính; căn cứ EV-C01/v2, QD-C/v1 | CV-C/v6, bản cũ v5 và quan hệ đính chính còn tra được; không đếm TH-C là thực hiện hợp lệ | Đóng lệch tiến độ sau kiểm tra; hồ sơ điều chỉnh/hoàn thuộc viện phí theo TC-C/v1, chỉ đóng khoản hoàn sau bằng chứng giao dịch 10:30 |

Bảng kết luận đợt v2 phải nói rõ: **A/C đã khớp phản ánh trong phạm vi kiểm tra, B còn mở; tài chính được theo dõi riêng**. Sau xác nhận hoàn C lúc 10:30, bổ sung bằng chứng vào hồ sơ tài chính hoặc ảnh chụp kế tiếp, không giả rằng đợt chốt 10:20 đã biết kết quả giao dịch tương lai. Không đổi kết luận của v1 thành kết luận của v2.

Bốn lựa chọn thiết kế và tác dụng của chúng:

1. **Dùng hai chiều thay vì chỉ làm sạch hàng đợi:** A phát hiện từ nguồn, C phát hiện từ trung tâm, còn B được giữ như thiếu bằng chứng. Cách này không thưởng cho việc bấm hoàn tất và không bỏ sót một bản hoàn tất sai.
2. **Gắn quyết định với phiên bản và đọc lại:** đề nghị dựa trên CV-A/v4 không được áp mù nếu nguồn đã đổi. Lưu bản trước/sau, quyết định và kết quả đọc lại chứng minh đã sửa đúng đối tượng, không chỉ gửi được lệnh.
3. **Tách bảng lần thực hiện khỏi lịch sử tài liệu và lần truyền:** TH-A vẫn một lần dù TL-A có v1/v2 và EV-A01 được gửi lại. Bảng tổng không nhân khối lượng hoặc phí theo số dòng lịch sử.
4. **Đóng theo phạm vi và tách sổ tiền:** đóng lệch phản ánh không đóng xác minh B, công nợ A hay khoản hoàn C. Nhờ vậy 120.000 ứng trước B và 160.000 chờ hoàn C không bị gọi nhầm là tiền đã phân bổ cho phí A.

Các tiêu chí đầu-cuối bổ sung cho bảng nghiệm thu ở mục 11:

| Mã | Given — dữ kiện đầu vào | When — sự kiện kiểm tra | Then — kết quả quan sát được |
|---|---|---|---|
| SP-01 | DS-T10/v1 đang có ba dòng A/B/C như mục 8.2 | Đối soát cùng phạm vi 10:00 | A là thiếu phản ánh, B chưa đủ bằng chứng, C hoàn tất sai; không ghi cả ba “đã làm” |
| SP-02 | CV-A/v5 đã áp đúng EV-A01/v1 | Cùng sự kiện đến thêm lần nữa | Vẫn một TH-A, một căn cứ CHG-A 500.000 và hai phiên bản TL-A; lưu lần nhận, không tạo hoạt động mới |
| SP-03 | Phương án đang dựa trên nguồn v1, nguồn có bản đính chính mới trước khi áp dụng | Người có quyền xác nhận sửa | Dừng áp phương án cũ, giữ đề nghị và chuyển xác minh bản hiện hành; không tự kế thừa kết luận cũ |
| SP-04 | DS-T10/v2 chốt 10:20, B vẫn thiếu xác nhận; hoàn C mới được duyệt | Xuất biên bản đợt | B còn chủ việc và lịch rà 10:40; khoản hoàn không bị báo đã chi; số liệu sau giao dịch 10:30 ở ảnh chụp tài chính tiếp theo |

**Nhánh biên:** nếu không đọc được bản nguồn hiện hành do quyền hoặc gián đoạn, giữ ngoại lệ xác minh có chủ, không coi “không thấy” là “chưa làm”. Nếu dữ kiện C bị tranh chấp trước khi sửa, không dùng sẵn kết luận đính chính của ca chính; giữ phương án, đối chiếu lại qua đúng người có quyền, đồng thời kiểm soát tác động tài chính riêng.

## 9. Đối chiếu tài chính sau sửa trạng thái mà không tính phí lần hai

### 9.1. Sổ đầu vào của ca chính

| Dòng | Phí đang ghi | Trách nhiệm NB/BH đang ghi | Tiền đã xác nhận | Điểm cần kiểm tra |
|---|---:|---|---|---|
| A | 500.000 | NB 200.000; BH 300.000 đã được bên chi trả giả lập chấp nhận | NB 200.000; BH 100.000 | `CHG-A` đã có trước khi sửa trung tâm; không ghi thêm do nhận lại `EV-A01` |
| B | 0 đủ căn cứ ghi phí theo giả định ca | Chưa chốt nghĩa vụ; báo phí tham khảo 300.000 không phải phí đã ghi | NB nộp trước 120.000, chưa phân bổ thành tiền thu cho một dịch vụ đã làm | Giữ 120.000 là tiền ứng trước riêng; chưa được kết luận hoàn hay tính phí từ lời báo |
| C | 400.000 | NB 160.000; BH 240.000 theo bản đang sai | NB 160.000; BH 0 | Cần điều chỉnh theo quyết định; bản đề nghị BH 240.000 chưa gửi ra ngoài |

Tổng tiền cơ sở thực nhận đến thời điểm này là **580.000 đồng**: NB 480.000 và BH 100.000. Phí đang ghi A+C là 900.000, nhưng đây không phải phí đúng sau đối soát vì C đã có quyết định đính chính. Khoản B 120.000 nằm trong tiền nhận mà không nằm trong phí A+C.

### 9.2. Những thay đổi nào có căn cứ?

- **A:** giữ `CHG-A = 500.000`. Đề xuất phí tự phát sinh lại khi nhận thông báo hoàn thành bị giữ/từ chối với lý do cùng căn cứ gốc. Nếu đề xuất chưa ghi sổ, không lập một khoản giảm cho thứ chưa từng được ghi. Nếu thực tế đã ghi trùng, phải mở nhánh điều chỉnh dòng trùng có quyền, không dùng cách sửa trạng thái để xóa tiền.
- **B:** giữ hồ sơ xác minh và khoản nộp trước 120.000 riêng. Chưa có căn cứ trong ca để tự ghi phí 300.000, tự chia nghĩa vụ hay hoàn tiền. Việc tiếp theo do nguồn thực hiện và viện phí có quyền xác minh.
- **C:** viện phí, theo phê duyệt `TC-C/v1`, ghi `ADJ-C = -400.000` tham chiếu dòng gốc. Nghĩa vụ NB giảm 160.000 về 0, BH giảm 240.000 về 0; không tạo khoản hoàn BH vì BH chưa trả. Người nộp khoản C có quyền nhận hoàn theo hồ sơ được kiểm tra; tài chính duyệt hoàn 160.000.

Trước khi khoản hoàn C được xác nhận thành công, tiền thực còn giữ vẫn 580.000. Trong đó 300.000 đã phân bổ cho A, 120.000 là ứng trước B và 160.000 thuộc nghĩa vụ hoàn C đã được duyệt. Sửa trạng thái C không làm 160.000 tự rời tài khoản.

### 9.3. Hai ảnh chụp tiền phải được ghi riêng

| Thành phần | Sau đảo phí C, trước chi hoàn | Sau hoàn C thành công lúc 10:30 |
|---|---:|---:|
| Phí ròng có căn cứ A | 500.000 | 500.000 |
| NB chịu A | 200.000 | 200.000 |
| BH chịu A | 300.000 | 300.000 |
| Tiền đã phân bổ hợp lệ cho A | 300.000 | 300.000 |
| Còn phải thu BH cho A | 200.000 | 200.000 |
| Tiền ứng trước B còn tách riêng | 120.000 | 120.000 |
| Phải hoàn C chưa chi | 160.000 | 0 |
| Hoàn C thực tế lũy kế | 0 | 160.000 |
| Tổng tiền thực cơ sở còn giữ | 580.000 | 420.000 |

Kiểm tra theo phạm vi:

```text
Phí ròng A = 500.000 = NB 200.000 + BH 300.000
             = tiền phân bổ cho A 300.000 + phải thu BH 200.000

Trước chi hoàn C: tiền giữ 580.000
                 = A đã phân bổ 300.000 + ứng trước B 120.000 + phải hoàn C 160.000

Sau chi hoàn C: tiền giữ 420.000
               = tổng đã nhận 580.000 - hoàn thực tế 160.000
               = A đã phân bổ 300.000 + ứng trước B 120.000
```

Không lấy **toàn bộ tiền giữ 420.000** cộng **phải thu 200.000** rồi so với **phí ròng 500.000** để kết luận lệch 120.000: phép so đã trộn tiền ứng trước B vào phạm vi A. Cũng không gọi toàn bộ 420.000 là doanh thu hoặc tiền đã thanh toán cho A.

Nếu chi hoàn C thất bại, dùng cột trước chi hoàn, giữ chủ xử lý và khoản phải hoàn 160.000. Không lập lệnh mới trong lúc giao dịch cũ chưa rõ kết quả; phải tra giao dịch gốc theo quy trình. Không coi thất bại hoàn là lý do khôi phục xác nhận thực hiện sai của C.

## 10. Ngoại lệ cần có trước khi đưa vào vận hành

| Ngoại lệ | Xử lý nghiệp vụ cần mô tả | Chủ việc và bằng chứng đóng |
|---|---|---|
| Người báo khẳng định đã làm nhưng nguồn chưa xác nhận | Giữ thông tin như báo cáo chưa xác minh; tìm đúng người chịu trách nhiệm | Đầu mối nguồn; có xác nhận hoặc kết luận chưa đủ căn cứ kèm việc tiếp theo |
| Không truy cập được nguồn | Phân biệt thiếu quyền, gián đoạn và dữ liệu không có trong phạm vi | Người quản lý nguồn/quyền; có dữ liệu đủ hoặc phương án ngoại lệ được duyệt |
| Hoàn thành một phần | Ghi đúng lượng xác nhận và phần còn mở, không đóng cả dòng | Nguồn thực hiện/điều phối; phương án cho phần còn lại có chủ |
| Hai lần có cùng mã dịch vụ | Kiểm tra mã lần, phạm vi, căn cứ và thời điểm; có thể là hai hoạt động hợp lệ | Người xác minh nghiệp vụ; kết luận không dựa riêng vào mã dịch vụ |
| Một sự kiện đến nhiều lần | Quy về cùng sự kiện gốc; lưu từng lần nhận nhưng không tăng thực hiện/phí | Nhóm xử lý phản ánh; số lần hợp lệ và phí không đổi |
| Bản nguồn bị sửa trong khi đang duyệt | Giữ đề nghị cũ, đối chiếu phiên bản và đưa lại nhánh cần xác minh | Người duyệt; quyết định áp lên đúng phiên bản hiện hành |
| Sự kiện hoàn thành đến sau quyết định hủy | Đối chiếu mốc thực tế và bằng chứng, không xử lý theo thứ tự nhận thuần túy | Đầu mối được phân công; quyết định cho phạm vi và tài chính liên quan |
| Phát hiện liên kết nhầm hồ sơ/lượt | Hạn chế xử lý tự động phần tranh chấp theo quy trình; chuyển người có quyền | Quản trị hồ sơ/liên kết; giữ nguồn trước/sau và kiểm tra tác động |
| Tài liệu đã phát hành nhưng tiến độ mâu thuẫn | Xác minh liên kết/phiên bản qua người có quyền, không tự sửa nội dung tài liệu | Đơn vị phát hành và nguồn thực hiện; kết luận chỉ về metadata/phạm vi được phép |
| Tài chính sinh đề xuất phí trùng | Giữ/từ chối đề xuất chưa ghi; nếu đã ghi, mở điều chỉnh có chứng từ | Viện phí; một căn cứ gốc không biến thành hai khoản hợp lệ |
| Đợt đã đóng rồi xuất hiện đính chính | Mở phiên bản đợt hoặc ngoại lệ liên kết, không xóa kết luận cũ | Chủ đợt; có ảnh chụp mới và lý do thay đổi |

Việc hết hạn rà soát là tín hiệu quản trị, không phải chứng cứ hoạt động đã xảy ra. Một ngoại lệ quá hạn vẫn phải còn người theo dõi; không chuyển tự động thành hoàn thành hay hủy để chỉ số đẹp hơn.

## 11. Yêu cầu nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây là yêu cầu của mô hình giả lập, không phải chỉ dẫn thao tác trên hệ thống thật.

1. Khi chỉ có `NOTE-B01`, hệ thống cho lập ngoại lệ nhưng không cho gọi B đã được xác nhận hoàn thành, không tự tạo mã lần hay phí.
2. Khi `EV-A01/v1` hợp lệ được xử lý lại, `CV-A` phản ánh đúng 1/1, kết thúc thực tế 09:30; lịch sử thể hiện giờ áp dụng 10:12 riêng.
3. Khi nhận cùng sự kiện A lần nữa, số lần thực hiện hợp lệ, khối lượng và phí vẫn giữ nguyên; có thể có thêm dấu vết lần nhận.
4. Khi bản nguồn đang duyệt bị đính chính, phương án không được áp mù lên bản mới; người xử lý thấy khác biệt phiên bản.
5. Khi C được sửa theo quyết định, tra được bản trung tâm cũ, bản nguồn cũ/mới, người duyệt, người áp dụng và lý do; báo cáo hiện hành không đếm C là đã thực hiện hợp lệ.
6. Khi chỉ một phần phạm vi được xác nhận, hàng đợi hiển thị phần còn lại có chủ; không dùng một nhãn hoàn tất chung thay thế.
7. Khi người điều phối yêu cầu xem tài liệu ngoài phạm vi, chỉ cung cấp metadata được phép; không mở nội dung chuyên môn để họ tự đánh giá đã làm hay chưa.
8. Sau sửa trạng thái A, có một tài liệu với hai phiên bản và một lần thực hiện hợp lệ; không tự phát hành tài liệu mới.
9. Khi ghi tài chính sau đối soát, A giữ phí 500.000; C đảo đúng 400.000; tiền nộp trước B 120.000 không biến thành khoản đã trả cho A.
10. Khi mới duyệt hoàn C, tiền đã chi hoàn là 0; chỉ khi giao dịch thành công mới ghi 160.000 đã hoàn, không hoàn cho BH chưa trả.
11. Khi chạy `DS-T10/v2`, báo cáo giữ nguyên ảnh chụp v1, chỉ rõ mốc mới và thay đổi; B chưa đủ bằng chứng không biến mất vì A/C đã khớp.
12. Báo cáo kiểm soát liệt kê cả thiếu phản ánh, hoàn tất sai và chưa đủ khóa/bằng chứng; tổng các nhóm khớp phạm vi, không nhân khối lượng theo số phiên bản tài liệu/lần truyền.

## Lỗi thường gặp và cách sửa

| Sai sót | Vì sao gây hại | Cách mô tả yêu cầu tốt hơn |
|---|---|---|
| Đặt tên danh sách là “đã làm” ngay khi có lời báo | Người sau hiểu thông tin chưa xác minh thành xác nhận có thẩm quyền | Ghi rõ loại bằng chứng và mức xác minh trên từng dòng |
| Đánh dấu hoàn tất ở cấp phiếu | Một phần việc chưa xong bị che khuất; dễ bỏ sót chủ việc | So sánh theo dòng/lần/khối lượng, tổng hợp theo chính sách rõ |
| Mặc định mọi lệch là lỗi đồng bộ | Che lỗi nguồn, sai liên kết hoặc hoàn tất sai | Có bảng phân loại và nơi chịu trách nhiệm sửa |
| Tạo yêu cầu/lần mới để đẩy lại trạng thái | Thực hiện, kết quả hoặc phí có thể bị nhân đôi | Xử lý đúng sự kiện gốc hoặc bản sửa phản ánh có căn cứ |
| Lấy thời gian áp dụng làm thời gian hoàn thành | Sai thời gian vận hành và che lỗi nhận muộn | Giữ riêng thời điểm thực tế, ghi nhận, nhận và áp dụng |
| Xóa trạng thái cũ sau đính chính | Không giải thích được báo cáo/chứng từ từng phát sinh | Giữ phiên bản, căn cứ đính chính và góc nhìn hiện hành |
| Coi có kết quả hoặc đã thu tiền là đủ | Có thể là sai liên kết, bản chưa hợp lệ hoặc khoản ứng trước | Kiểm tra chuỗi nguồn và phạm vi, không suy ngược từ một cột |
| Đóng hồ sơ đối soát khi thông báo đã gửi | Hệ thống đích có thể chưa áp dụng hoặc áp sai | Đọc lại kết quả áp dụng và kiểm tra tác động liên quan |
| Cộng mọi dòng sau khi nối phiên bản/lần truyền | Một hoạt động bị biến thành nhiều dòng tiền/khối lượng | Tách bảng lịch sử khỏi bảng tổng hợp và có tổng kiểm soát |
| Gọi mọi khoản đang giữ là thu cho dịch vụ | Trộn ứng trước, khoản phải hoàn và tiền đã phân bổ | Đối chiếu theo phạm vi, bên chi trả và mục đích giữ tiền |
| Bắt người điều phối đọc nội dung chuyên môn để xác minh | Vượt quyền và thay sai vai trò | Dùng xác nhận từ nguồn có thẩm quyền và metadata cần thiết |

## Bài thực hành

Các tình huống sau độc lập với nhau và với ca `DS-T10`; không cộng số tiền hoặc khối lượng giữa các tình huống.

### Bài 1: lời báo và sự kiện hợp lệ đến khác lúc

Lúc 11:00, trung tâm ghi `CV-P1/v3` đang thực hiện; một nhân viên chỉ báo qua ghi chú rằng đã xong lúc 10:40. Đến 11:08, nguồn có thẩm quyền cung cấp sự kiện `EV-P1/v1`, đúng việc và đủ phạm vi, xác nhận kết thúc 10:45 và lưu lúc 10:46. Trung tâm chưa áp sự kiện. Không có kết quả, không có khoản phí hay tiền được ghi trong dữ kiện này.

Hãy lập hai ảnh chụp kết luận tại 11:00 và 11:08; chỉ ra điều gì chưa được phép kết luận ở ảnh đầu; nêu quyền và bằng chứng cần trước khi sửa. Đừng tự thêm trạng thái phát hành kết quả hoặc thanh toán. Mô tả cách giữ lời báo 10:40 mà không sửa nó thành 10:45 hoặc dùng nó thay sự kiện nguồn.

### Bài 2: phạm vi ba đơn vị, xác nhận hai

Yêu cầu hành chính giả lập `YC-P2` có ba bộ tài liệu, mỗi bộ có mã riêng U1/U2/U3. Nguồn xác nhận U1 và U2 hoàn thành hợp lệ; U3 chưa có xác nhận. Trung tâm đang gọi cả yêu cầu là hoàn tất do lấy trạng thái của U2 làm trạng thái tổng. Có hai lần truyền cùng sự kiện U2, không phải hai lần làm U2.

Hãy thiết kế một bảng đầu ra cho ba đơn vị; phân loại lỗi tổng hợp và thông báo lặp; nêu điều kiện còn thiếu trước khi gọi yêu cầu hoàn thành đủ. Xác định chủ theo dõi U3 và những việc không được tự làm chỉ để đưa tỷ lệ lên 100%.

### Bài 3: trạng thái sửa đúng, tài chính vẫn cần đối soát

Dịch vụ X có phí hợp lệ 360.000 đồng, NB chịu 120.000, BH giả lập chịu 240.000; NB đã trả 120.000, BH chưa trả. Trung tâm thiếu trạng thái hoàn thành nhưng dòng phí X đã ghi đúng. Khi xử lý lại sự kiện hoàn thành gốc, hệ thống tạo đề xuất phí thứ hai 360.000; đề xuất chưa ghi sổ. Không có hủy, hoàn, ứng trước hoặc dịch vụ khác.

Hãy tính phí có căn cứ, tiền thuần và phải thu theo từng bên; nêu xử lý đề xuất chưa ghi khác gì với một dòng phí đã ghi trùng. Viết ba điều kiện nghiệm thu để chứng minh một lần thực hiện chỉ giữ một căn cứ tính phí trong tình huống này. Không gọi khoản phải thu BH là tiền đã nhận.

### Bài 4: sửa báo cáo không phải sửa nguồn

Nguồn và trung tâm đều có `CV-P4/v7` hoàn tất hợp lệ lúc 14:05. Bảng tổng hợp được lấy lúc 14:00 nên vẫn hiển thị đang thực hiện. Người dùng yêu cầu quản trị “sửa nguồn thêm một lần để bảng chạy”. Không có thông tin nào cho thấy nguồn sai hoặc có hoạt động mới.

Hãy phân biệt chênh do ảnh chụp cũ với sai dữ liệu nguồn; nêu dữ kiện phải kiểm tra trước khi làm mới báo cáo. Thiết kế cách hiển thị thời điểm dữ liệu và mốc chốt để người xem không yêu cầu tạo lại một hoạt động. Nêu bằng chứng đủ để đóng đúng ngoại lệ báo cáo mà không viết lại lịch sử nguồn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lúc 11:00 chỉ có báo cáo của nhân viên; kết luận là cần xác minh, không ghi nhận kết thúc 10:40 và không tự kết luận chưa làm. Lúc 11:08, EV-P1/v1 là ứng viên bằng chứng hợp lệ xác nhận kết thúc 10:45, lưu nguồn 10:46; trung tâm vẫn chưa phản ánh. Trước khi sửa, kiểm tra đúng hồ sơ/việc/phạm vi, người và nguồn có thẩm quyền, phiên bản hiện hành và quyền áp dụng. Người được giao quyền sửa xử lý đúng sự kiện, giữ CV-P1/v3, quyết định, bản sau và giờ áp dụng thực tế; đọc lại rồi mới đóng lệch phản ánh. Giữ nguyên ghi chú “10:40” như lời báo, gắn kết luận đối chiếu với bằng chứng “10:45”, không sửa lời báo thành sự kiện. Không có dữ kiện để thêm kết quả hoặc thanh toán.

**Bài 2.** Một đầu ra phù hợp là:

| Đơn vị | Kết luận hiện hành | Đối chiếu trung tâm | Việc cần theo dõi |
|---|---|---|---|
| U1 | Có xác nhận hợp lệ | Giữ đúng mã sự kiện và lượng 1 | Đọc lại phản ánh, không tạo lần mới |
| U2 | Có xác nhận hợp lệ, hai lần truyền cùng sự kiện | Chỉ tính lượng 1; hai dấu vết truyền nằm riêng | Không biến lần truyền thứ hai thành U4 hoặc lần làm mới |
| U3 | Chưa có xác nhận | Không được suy thành hoàn tất từ U2 | Điều phối chỉ định đầu mối nguồn xác minh; lưu người nhận trách nhiệm và mốc rà theo quy trình giả lập |

Theo dữ kiện, mới xác nhận 2/3; nhãn tổng “đủ toàn bộ” là sai quy tắc tổng hợp. Chưa có xác nhận U3 không chứng minh U3 chắc chắn chưa làm. Để gọi hoàn thành đủ ba đơn vị, phải có bằng chứng hợp lệ cho U3 hoặc một thay đổi phạm vi riêng đã được phê duyệt và kiểm tra lại. Đề bài chưa có quyết định đổi phạm vi, nên không tự rút U3, tạo xác nhận hộ, đếm trùng U2 hoặc bỏ U3 khỏi mẫu số để đạt 100%.

**Bài 3.** Phí hợp lệ vẫn **360.000 = NB 120.000 + BH 240.000**. Tiền thuần NB 120.000, BH 0; phải thu NB 0, BH 240.000. Kiểm tra **360.000 = 120.000 + 240.000**; không có hoàn hay ứng trước. Đề xuất phí thứ hai chưa ghi sổ phải bị giữ/từ chối theo căn cứ gốc có nhật ký, không lập bút toán giảm 360.000 cho một khoản chưa từng ghi. Nếu đã có dòng trùng, phải mở hồ sơ để người có quyền duyệt điều chỉnh tham chiếu dòng trùng, giữ sổ gốc và kiểm tra liên quan; không tự xóa dòng.

Ba AC có thể viết:

- Given dòng phí gốc đúng đã ghi và sự kiện gốc đã được xử lý, When nhận lại sự kiện, Then liên kết về cùng lần và chỉ giữ một căn cứ phí 360.000.
- Given đề xuất thứ hai chưa ghi sổ, When viện phí xác minh cùng căn cứ gốc, Then lưu quyết định từ chối/giữ xử lý, không thêm dòng tăng hoặc giảm và không đổi số phải thu BH 240.000.
- Given sửa trạng thái trung tâm đã áp dụng, When đọc lại tiến độ và sổ phí/tiền, Then vẫn một lần thực hiện, phí 360.000, tiền thực nhận 120.000, phải thu BH 240.000; không gọi đã thanh toán đủ.

**Bài 4.** Nguồn và trung tâm đã đúng; báo cáo lấy 14:00 đương nhiên không thấy hoàn thành có hiệu lực 14:05. Kiểm tra múi giờ, mốc nghiệp vụ, thời điểm trích xuất, bộ lọc, mã CV-P4 và phiên bản v7, cùng bằng chứng áp dụng tại trung tâm. Nếu cần báo cáo hiện hành, chạy ảnh chụp mới với mốc đã bao gồm 14:05 và thời điểm trích xuất phù hợp, ghi rõ cả hai mốc; không chỉ thay dữ liệu trong bản chốt 14:00 rồi vẫn gọi là bản cũ. Giữ ảnh chụp trước và lý do làm mới. Mẫu hiển thị có mã đợt/phiên bản, mốc chốt và giờ lấy dữ liệu, mã CV-P4/v7, giờ hoàn thành 14:05 cùng nguồn. Chỉ đóng ngoại lệ báo cáo sau khi bản mới phản ánh đúng và đối chiếu lại nguồn/trung tâm không đổi; không tạo sự kiện, phiên bản nguồn hoặc hoạt động mới để ép báo cáo chạy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lời báo “đã làm” không đủ để đặt tên toàn bộ danh sách là “đã thực hiện nhưng chưa hoàn tất”?
2. Đối soát từ trung tâm về nguồn bổ sung được điều gì mà chiều nguồn về trung tâm có thể bỏ sót?
3. Nếu nguồn không truy cập được, có thể kết luận hoạt động chưa xảy ra không? Hồ sơ phải giữ gì?
4. Thời điểm kết thúc thực tế và giờ trung tâm áp dụng khác nhau có tự chứng minh dữ liệu sai không?
5. Hai phiên bản tài liệu và ba lần truyền cùng sự kiện có tạo sáu lần thực hiện không? Vì sao?
6. Trong ca DS-T10 sau hoàn C, vì sao không lấy 420.000 tiền còn giữ cộng 200.000 phải thu để so trực tiếp với phí A 500.000?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lời báo mới là đầu mối, chưa chứng minh đúng người/việc/phạm vi và thẩm quyền. Danh sách nên mang tên phản ánh chênh lệch cần xác minh; từng dòng có loại bằng chứng và kết luận riêng để không biến giả thuyết thành sự thật.
2. Chiều này kiểm tra những bản trung tâm đã gọi hoàn tất nhưng thiếu căn cứ hợp lệ, sai liên kết hoặc dựa vào nguồn đã đính chính. Nếu chỉ rà hàng đợi chưa xong, một bản hoàn tất sai có thể bị bỏ qua.
3. Không. Có thể thiếu quyền, phạm vi truy vấn hoặc gián đoạn. Giữ ảnh chụp đã thấy, điều chưa đủ, người chịu trách nhiệm, việc xác minh và mốc rà soát; không tạo kết luận không làm hay tự hoàn tất để xóa ngoại lệ.
4. Không tự chứng minh sai; có thể hoạt động kết thúc trước khi thông báo được nhận/áp dụng. Phải giữ đúng ý nghĩa từng mốc, múi giờ và bằng chứng; không ghi lùi giờ áp dụng hoặc thay giờ kết thúc bằng giờ sửa màn hình.
5. Không. Đó là lịch sử tài liệu và lần truyền của cùng một hoạt động. Giữ khóa lần thực hiện, sự kiện gốc và các bảng con riêng, tổng hợp theo đơn vị nghiệp vụ trước khi đối chiếu để không nhân lượng hay phí.
6. Vì 420.000 gồm 300.000 phân bổ A và 120.000 ứng trước B. Chỉ phạm vi A có **500.000 = 300.000 + 200.000**; khoản B chưa đủ căn cứ phí phải tách riêng. Hoàn C 160.000 đã làm tiền giữ giảm từ 580.000 xuống 420.000, không tạo phí mới hoặc xóa công nợ A.

</details>

## Checklist nghiệm thu

- [ ] Đã chốt khóa việc/lần, phạm vi số lượng và liên kết hồ sơ/lượt, không ghép chỉ bằng tên hoặc tiền.
- [ ] Có cả chiều nguồn → trung tâm và trung tâm → nguồn; nhóm chưa đủ khóa/bằng chứng không bị loại.
- [ ] Lời báo, biên nhận truyền và xác nhận thực hiện có thẩm quyền được gắn loại riêng.
- [ ] Mỗi kết luận có nguồn, phiên bản, hiệu lực và thời điểm trích xuất/mốc chốt có múi giờ.
- [ ] Có người đề nghị, duyệt, sửa và đọc lại theo quyền/phạm vi; không mở nội dung chuyên môn không cần thiết.
- [ ] Phiên bản thay đổi trước áp dụng làm phương án cũ quay lại xác minh, không bị ghi đè mù.
- [ ] Bản nguồn/trung tâm trước sửa, căn cứ đính chính và thời điểm áp dụng thực tế vẫn tra được.
- [ ] Gửi lặp, nhiều phiên bản tài liệu và nhiều lần truyền không tăng số lần thực hiện hoặc căn cứ phí.
- [ ] Ca DS-T10 giữ A một lần hợp lệ, B còn xác minh có chủ, C đính chính không đếm như thực hiện thật.
- [ ] Tài chính tách phí A 500.000, tiền phân bổ A 300.000, phải thu BH 200.000, ứng trước B 120.000 và hoàn C 160.000.
- [ ] Trước xác nhận hoàn C, tiền giữ 580.000/phải hoàn 160.000; sau thành công tiền giữ 420.000, không hoàn cho BH chưa trả.
- [ ] Đã đọc lại hệ thống bị ảnh hưởng, giữ phiên bản đợt và đóng đúng phạm vi; ngoại lệ còn mở không biến mất do quá hạn.

## Ghi nhớ

Đối soát tốt không chỉ biến một ô “đang làm” thành “hoàn tất”. Nó chứng minh đã nhận đúng bằng chứng cho đúng việc/lần, sửa đúng nơi với đúng người và đúng phiên bản, giữ dấu vết thời gian, đồng thời không tạo thêm hoạt động, bản kết quả hoặc khoản phí không có căn cứ. Những phần còn chưa xác minh phải tiếp tục có chủ việc và phạm vi rõ ràng.

## Tài liệu tham khảo

Các nguồn dưới đây đã được đối chiếu ở phiên bản HL7 FHIR R4. Chúng hỗ trợ phân biệt dữ liệu và truy vết; không tự quy định thẩm quyền tại một cơ sở, bộ bằng chứng phải dùng, điều kiện tính phí, mức tiền hoặc quyết định chuyên môn.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tham khảo cách biểu diễn công việc và tiến độ. Bài vận dụng để tách công việc điều phối khỏi đầu ra và giữ lịch sử trạng thái; mô hình đối soát là thiết kế giả lập riêng.
2. [HL7 FHIR R4 — TaskStatus](https://hl7.org/fhir/R4/codesystem-task-status.html): đối chiếu ý nghĩa các mã trạng thái. Không coi “đã nhận”, “đang thực hiện” và “hoàn thành” là cùng một mốc, và không tự gắn nhãn nội bộ với mã chuẩn.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, hoạt động và tác nhân tạo hoặc sửa một phiên bản tài nguyên. Bài vận dụng vào việc giữ căn cứ của bản xác nhận và đính chính.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo dấu vết sự kiện và kiểm soát truy cập. Nhật ký truy cập không thay thế xác nhận thực hiện hoặc chứng từ thu/hoàn tiền.
5. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tham khảo ranh giới giữa dữ liệu hành chính làm căn cứ tính phí và giao dịch tiền. Các công thức, con số và cơ chế phân bổ trong ca là giả định học tập, không phải biểu phí do FHIR ban hành.

