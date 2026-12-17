# Xác định nhu cầu tự động hóa và giới hạn cần con người can thiệp

Một nhóm muốn tự động hóa quy trình phiếu để giảm thời gian chờ. Hệ thống có thể kiểm tra số tiền và suy ra cấp duyệt rất nhanh. Tuy nhiên, việc thấy một tệp đính kèm chưa chứng minh chứng từ đầy đủ; việc chọn cấp giám đốc chưa phải giám đốc đã duyệt; việc không nhận được phản hồi cũng chưa chứng minh yêu cầu chưa được xử lý.

Nhiệm vụ của BA là xác định **phần việc nào nên giao cho hệ thống, trong điều kiện nào, với quyền hạn gì và khi nào phải chuyển cho người có trách nhiệm**. Một thiết kế To-Be tốt cần mô tả được cả phần chạy tự động lẫn những điểm dừng, điểm bàn giao và cách tiếp tục sau can thiệp.

Bài học sử dụng quy trình phiếu làm tình huống chính. Hai ví dụ ngắn về hoàn tiền và sự kiện giao hàng giúp kiểm tra ranh giới khi có gửi trùng hoặc chưa rõ kết quả. Quy tắc nghiệp vụ được cho trước sẽ được giữ nguyên. Các cơ chế hàng chờ, vai trò, mã nhận diện, ngưỡng đo và cách xử lý ngoại lệ được đề xuất để học tập; chúng cần được xác nhận trước khi áp dụng thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Tách một quy trình thành tác vụ, quyết định và hành động có tác động nghiệp vụ.
- Xác định nhu cầu tự động hóa từ vấn đề và bằng chứng, thay vì từ mong muốn dùng một công cụ.
- Đánh giá mức sẵn sàng về dữ liệu, quy tắc, quyền hạn, tích hợp và khả năng phục hồi.
- Chọn hình thức phối hợp giữa hệ thống và con người cho từng phần việc.
- Đặc tả điểm can thiệp với điều kiện kích hoạt, người nhận, thông tin, quyền xử lý và cách tiếp tục.
- Đề xuất tiêu chí để kiểm tra lợi ích, lỗi định tuyến, công việc còn chờ và tải xử lý ngoại lệ.

## 2. Tự động hóa điều gì, quyết định điều gì, ai chịu trách nhiệm?

### 2.1. Phân biệt bốn lớp

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Thu thập và chuẩn bị thông tin | Hệ thống có thể lấy, chuẩn hóa hoặc gợi ý thông tin nào? | Lấy số tiền từ trường nhập, hiển thị danh sách chứng từ cần có |
| Đánh giá điều kiện | Quy tắc nào có thể thực thi dựa trên đầu vào đã biết? | Kiểm tra số nguyên dương; xác định phiếu dưới hay từ 20 triệu đồng |
| Thực hiện hành động | Hệ thống được phép làm gì sau kết quả đánh giá? | Trả thông báo lỗi, tạo nhiệm vụ bổ sung, đưa phiếu vào hàng chờ đúng cấp |
| Quyền quyết định và trách nhiệm | Ai được quyết định và chịu trách nhiệm với kết quả? | Người có thẩm quyền duyệt; chủ quy trình xác nhận quy tắc và ngoại lệ |

Một bước có thể tự động ở lớp chuẩn bị thông tin nhưng vẫn cần người quyết định. Ví dụ, công cụ trích xuất dữ liệu từ chứng từ có thể đưa ra gợi ý; người được giao vẫn phải xác nhận những nội dung chưa đủ bằng chứng. Ngược lại, một quy tắc rõ như “số tiền phải là số nguyên dương” có thể được hệ thống kiểm tra trực tiếp mà không cần người xem từng trường hợp thông thường.

Tự động thực thi quy tắc không làm hệ thống trở thành chủ chính sách. Chủ quy trình vẫn cần xác nhận quy tắc, phạm vi hiệu lực và người có quyền sửa. BA không mặc nhiên có quyền biến một bước chọn cấp thành quyết định chấp thuận phiếu.

### 2.2. Tự động hóa không đồng nghĩa với AI

Tự động hóa có thể dùng kiểm tra dữ liệu, biểu thức, bảng quyết định, luồng công việc hoặc tích hợp API. AI có thể hữu ích cho dữ liệu khó cấu trúc, nhưng mang thêm câu hỏi về sai số, phạm vi sử dụng và cách người vận hành kiểm tra kết quả.

Không cần dùng mô hình suy đoán để thay phép so sánh rõ ràng ở ngưỡng 20 triệu đồng. Nếu cần hỗ trợ đọc chứng từ, phải tách **kết quả trích xuất**, **kết quả kiểm tra chứng từ** và **quyết định nghiệp vụ**. Một câu trả lời có vẻ thuyết phục không tự trở thành bằng chứng chứng từ đủ hoặc thật.

Đối với hệ thống có AI, NIST AI RMF 1.0 nêu việc xác định rõ vai trò và trách nhiệm trong phối hợp người–AI, cùng quy trình giám sát của con người. Bài học tham khảo định hướng này khi phân tích phần có AI; đây không phải yêu cầu pháp lý mặc định áp dụng cho mọi quy trình trong tình huống. [NIST — AI RMF Core, GOVERN 3.2 và MAP 3.5](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/).

## 3. Xác định nhu cầu trước khi chọn công cụ

### 3.1. Bắt đầu từ vấn đề và kết quả cần cải thiện

Các phát biểu sau chưa đủ để tạo yêu cầu tự động hóa:

- “Đối thủ đã dùng robot.”
- “Bước này có người làm nên cần bỏ người.”
- “Có nhiều phiếu nên phải tự động hóa toàn bộ.”
- “Dùng AI sẽ giảm chờ 50%.”

Thay vào đó, BA cần làm rõ người gặp vấn đề, tần suất, hậu quả, nguyên nhân có thể tác động và kết quả mong muốn. Ví dụ giả định:

> Nhân viên tiếp nhận phải nhập lại số tiền và tự tra ngưỡng cấp duyệt. Nhóm muốn giảm thao tác lặp và sai cấp. Chưa biết phần chờ chủ yếu nằm ở tiếp nhận, xác nhận chứng từ hay chờ người duyệt; cần kiểm tra dữ liệu trước khi dự báo mức giảm chờ đầu cuối.

Từ đó, nhu cầu tự động hóa có thể là hỗ trợ kiểm tra số tiền, chọn cấp và ghi sự kiện. Nhu cầu giảm chờ ở người duyệt có thể cần thay đổi phân công hoặc năng lực, không chỉ thêm chức năng chuyển phiếu.

Hướng dẫn chọn công nghệ của GOV.UK đề nghị xem xét hiệu quả chi phí, khả năng vận hành bền vững, tổng chi phí sở hữu và tác động tới trải nghiệm cũng như độ tin cậy của quyết định. Trong bài này, các điểm đó là góc nhìn tham khảo để tránh đánh giá công cụ chỉ bằng tốc độ trình diễn. [GOV.UK — Choose the right tools and technology](https://www.gov.uk/service-manual/service-standard/point-11-choose-the-right-tools-and-technology).

### 3.2. Kiểm tra có thể bỏ, đơn giản hóa hoặc chuẩn hóa phần việc trước không

Một tác vụ nhập lại số tiền từ hệ thống A sang hệ thống B có thể được xử lý bằng tích hợp. Nhưng trước đó nên hỏi: hệ thống B có thực sự cần giữ một bản sao độc lập không; dữ liệu nào là nguồn chính; quy trình có đang yêu cầu người gửi nộp cùng thông tin hai lần không?

Một danh sách chứng từ không thống nhất giữa các bộ phận cần được làm rõ trước khi tự động kiểm tra đầy đủ. Nếu chính sách còn mâu thuẫn, tự động hóa chỉ khiến những cách hiểu khác nhau được thực hiện nhanh hơn.

Không phải mọi cải tiến đều cần dự án lớn. Một hướng dẫn rõ, bỏ bước nhập lại không có mục đích hoặc hiển thị trạng thái chính xác có thể giải quyết một phần nhu cầu. BA nên so sánh với phương án chưa tự động hóa để biết giá trị tăng thêm của công nghệ.

### 3.3. Thu bằng chứng theo từng phần việc

| Thông tin | Cần biết để quyết định | Giới hạn thường gặp |
|---|---|---|
| Khối lượng và phân bố | Số trường hợp, thời điểm dồn việc, mùa cao điểm | Trung bình tháng che mất giờ cao điểm |
| Thời gian thao tác | Công sức thật sự có thể giảm | Thời gian đầu cuối thường gồm cả chờ |
| Lỗi và làm lại | Lỗi nào có thể được kiểm tra bằng quy tắc | Cấp hiện tại có thể đã che lần chọn sai |
| Dữ liệu đầu vào | Độ đầy đủ, đúng kiểu, nguồn và độ mới | Có dữ liệu không đồng nghĩa dữ liệu dùng được |
| Quy tắc | Độ rõ, biến động, chủ sở hữu, ngoại lệ | Tài liệu cũ có thể khác thực hành |
| Tích hợp | Cách nhận phản hồi, tra cứu kết quả, giới hạn sử dụng | Trình diễn thành công chưa bao phủ mất kết nối |
| Quyền hạn | Tác vụ nào được ủy quyền cho hệ thống | Có khả năng kỹ thuật chưa có nghĩa có quyền nghiệp vụ |
| Vận hành | Ai theo dõi, hỗ trợ và sửa lỗi | Một hàng chờ không có người trực dễ thành điểm nghẽn |

Nếu chưa có số liệu, ghi rõ “chưa có đường cơ sở” và kế hoạch thu bằng chứng. Không chuyển một ước tính công sức thành số tiền tiết kiệm đã thực hiện, hoặc coi số giờ có thể giải phóng tương đương giảm biên chế.

## 4. Lập danh mục cơ hội tự động hóa theo tác vụ

Không gán nhãn cả quy trình là “tự động” hoặc “thủ công”. Một phiếu có thể qua nhiều bước với ranh giới khác nhau.

| Phần việc | Đầu vào/kết quả cần có | Khả năng đề xuất | Điều phải làm rõ |
|---|---|---|---|
| Kiểm tra tiền | Giá trị theo đơn vị đồng; kết quả hợp lệ/không hợp lệ | Tự động theo quy tắc xác định | Cách diễn giải chuỗi nhập, giá trị trống, không làm tròn để hợp lệ |
| Kiểm tra danh mục chứng từ | Loại phiếu và danh sách tài liệu cần có | Tự động kiểm tra phần cấu trúc khi danh mục rõ | Tệp có đúng loại, đọc được, đúng phiên bản và đủ nội dung không? |
| Xác nhận nội dung chứng từ | Nội dung và tiêu chuẩn nghiệp vụ | Con người xử lý phần chưa đủ bằng chứng; có thể có công cụ hỗ trợ | Tiêu chuẩn đủ, vai trò xác nhận, phạm vi hỗ trợ |
| Trả yêu cầu bổ sung | Kết quả thiếu và thông tin cần bổ sung | Tự động gửi thông báo theo kết quả đã xác nhận | Nội dung, trạng thái, cách nộp lại và liên kết với phiếu |
| Chọn cấp | Tiền hợp lệ và chứng từ đã xác nhận đủ | Tự động theo ngưỡng rõ ràng | Quy tắc hiệu lực, dấu vết đầu vào và kết quả |
| Phân công cá nhân nhận | Cấp đúng, bộ phận, danh sách người có quyền | Tự động khi dữ liệu và chính sách phân công đã rõ | Thiếu người, vắng mặt, ủy quyền chưa được quy định |
| Quyết định duyệt | Hồ sơ và quyền quyết định | Giữ bước của người có thẩm quyền theo phạm vi bài | Không suy ra được phép tự động chấp thuận từ quy tắc chọn cấp |
| Ghi sự kiện/đo chờ | Mã phiếu/lượt và các mốc được định nghĩa | Tự động thu thập và tính theo công thức đã chốt | Sự kiện thiếu/trùng, phiếu còn mở, nguồn thời gian |
| Xử lý phản hồi chưa rõ | Mã yêu cầu, dấu vết, kết quả tra cứu | Tra cứu tự động có giới hạn; chuyển người khi chưa giải quyết được | Ai xác minh, quyền hành động, tránh tạo tác động lặp |

Cột “khả năng đề xuất” không phải kết luận đã triển khai. Nó định hướng phần cần nghiên cứu, thử nghiệm và xác nhận.

## 5. Đánh giá mức sẵn sàng và chọn cách phối hợp

### 5.1. Những câu hỏi phải qua trước khi giao hệ thống tự thực hiện

1. **Quy tắc có xác định được không?** Hai người có thẩm quyền áp dụng cùng dữ liệu có cho cùng kết quả không? Nếu có ngoại lệ, đã mô tả được phạm vi không?
2. **Đầu vào có đủ và đáng tin cho quyết định đó không?** Dữ liệu trống, mâu thuẫn hoặc chưa xác minh sẽ dẫn tới kết quả nào?
3. **Hệ thống có quyền thực hiện hành động không?** Quyền chọn cấp khác quyền chấp thuận; quyền tra cứu khác quyền sửa hồ sơ hoặc tạo hoàn tiền.
4. **Có thể biết điều gì đã xảy ra không?** Có mã nhận diện, trạng thái và bằng chứng để phân biệt chưa làm, đã làm và chưa rõ không?
5. **Có thể xử lý gửi lại và tác động một phần không?** Không nhận phản hồi có được tra cứu trước; gửi lại có tạo công việc hoặc giao dịch trùng không?
6. **Có điểm tiếp nhận khi không đủ điều kiện tự động không?** Có người, thông tin, quyền và năng lực xử lý không?
7. **Có thể kiểm chứng và theo dõi sau thay đổi không?** Có ca ranh giới, dữ liệu đo, quyền dừng phần tự động và cách khôi phục trách nhiệm không?

Một câu trả lời “chưa biết” là đầu việc phân tích, không phải mặc nhiên đạt. Có thể giới hạn phạm vi tự động hóa vào tập trường hợp đã đủ điều kiện, đồng thời thiết kế điểm chuyển cho các trường hợp còn lại.

### 5.2. Các hình thức phối hợp thường dùng

Đây là cách phân loại phục vụ phân tích, không phải thang trưởng thành bắt buộc:

| Hình thức | Hệ thống làm gì? | Con người làm gì? | Ví dụ đề xuất |
|---|---|---|---|
| Công cụ hỗ trợ | Hiển thị, kiểm tra sơ bộ, gợi ý | Xác nhận và thực hiện hành động | Gợi ý tài liệu có thể thiếu để người kiểm tra đối chiếu |
| Người xác nhận trước hành động | Chuẩn bị kết quả và bằng chứng | Xác nhận trong thẩm quyền rồi mới cho hành động tiếp | Xác nhận chứng từ đủ trước khi tự động chọn cấp |
| Tự động trong phạm vi đã chốt | Thực hiện khi mọi điều kiện đều đạt | Xử lý ngoại lệ và theo dõi vận hành | Chọn cấp từ tiền hợp lệ và kết quả chứng từ đủ |
| Tự động có giám sát sau | Thực hiện và lưu dấu vết; phát hiện bất thường | Theo dõi, kiểm tra theo cơ chế được duyệt, xử lý sự cố | Tổng hợp chỉ số và cảnh báo hàng chờ |
| Chưa tự động hóa phần quyết định | Lưu thông tin và hỗ trợ bàn giao | Đánh giá bối cảnh hoặc quyết định trong quyền hạn | Giải quyết mâu thuẫn về nội dung chứng từ chưa có quy tắc |

Giám sát sau không thay được bước xác nhận trước nếu nghiệp vụ yêu cầu phải xác nhận trước. Cũng không thể bù cho một tác động không thể thu hồi chỉ bằng lời hứa “sẽ có người kiểm tra sau”.

Không cần người duyệt từng phép so sánh 20 triệu đồng nếu quy tắc đã rõ và hệ thống được kiểm chứng. Ngược lại, để một người bấm “đồng ý” trước mọi kết quả nhưng không có thời gian, thông tin hoặc quyền từ chối không tạo ra sự kiểm soát có ý nghĩa.

### 5.3. Ưu tiên cơ hội mà không bỏ qua điều kiện bắt buộc

Sau khi xác định phần có thể thực hiện đúng điều kiện, có thể so sánh lợi ích dự kiến, công sức triển khai, chi phí duy trì, chất lượng đầu vào và tải ngoại lệ. Nếu dùng bảng điểm, giải thích thang điểm và bằng chứng; không cho điểm tốc độ bù một điều kiện bắt buộc chưa đáp ứng.

Một việc lặp lại nhiều nhưng chính sách đang thay đổi hàng tuần có thể chưa thích hợp để tự động hóa toàn bộ. Một việc khối lượng vừa phải nhưng kiểm tra rõ, thường xuyên gây sai cấp và có dấu vết tốt có thể là ứng viên thí điểm hữu ích. Kết luận cần gắn với bối cảnh, không dựa vào một ngưỡng khối lượng chung cho mọi tổ chức.

## 6. Xác định ranh giới tự động hóa trong quy trình phiếu

### 6.1. Giữ đúng thứ tự quy tắc được cho trước

Tình huống giả lập quy định:

1. Trước tiên kiểm tra **số tiền phải là số nguyên dương**.
2. Nếu tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Quy tắc chọn cấp có thể được diễn đạt độc lập với công cụ:

| Tiền | Kết quả chứng từ | Hành vi nghiệp vụ |
|---|---|---|
| Không phải số nguyên dương | Bất kỳ/chưa xét | Không đi tiếp sang xét chứng từ/chọn cấp; xử lý lỗi tiền trước |
| Nguyên dương | Thiếu | Trả bổ sung, chưa chọn cấp |
| Nguyên dương | Chưa xác định | Chưa đủ điều kiện chọn cấp; cần cơ chế xác minh được thống nhất |
| Nguyên dương và < 20.000.000 | Đã xác nhận đủ | Chọn trưởng bộ phận |
| Nguyên dương và ≥ 20.000.000 | Đã xác nhận đủ | Chọn giám đốc |

Hàng “chưa xác định” làm rõ giới hạn thông tin, không thêm một quy tắc duyệt mới. Cách phân công người xác minh là thiết kế đề xuất cần được xác nhận.

Các ca tối thiểu để phân biệt ranh giới gồm 0 đồng, số âm, số có phần lẻ, 1 đồng, 19.999.999 đồng và đúng 20.000.000 đồng. Số có phần lẻ không được tự làm tròn để trở thành đầu vào hợp lệ. Nếu chuỗi nhập mơ hồ do dấu phân cách, cần thống nhất cách diễn giải; không âm thầm đoán một giá trị có thể đổi cấp duyệt.

### 6.2. Luồng logic minh họa

Sơ đồ dưới đây mô tả logic phân tích, không thay thế mô hình BPMN hoặc đặc tả triển khai đầy đủ:

```mermaid
flowchart TD
    A[Tiếp nhận thông tin phiếu] --> B{Tiền là số nguyên dương?}
    B -- Không --> X[Thông báo lỗi tiền; chưa chọn cấp]
    B -- Có --> C{Kết quả kiểm tra chứng từ}
    C -- Thiếu --> R[Trả bổ sung; chưa chọn cấp]
    C -- Chưa rõ --> H[Người được giao xác minh]
    H --> C
    C -- Đủ --> D{Tiền dưới 20 triệu đồng?}
    D -- Có --> T[Chọn cấp trưởng bộ phận]
    D -- Không --> G[Chọn cấp giám đốc]
    T --> E{Có người nhận đúng cấp?}
    G --> E
    E -- Có --> Q[Đưa vào hàng chờ; ghi nhận mốc thời gian]
    E -- Chưa có --> N[Chủ tiếp nhận ngoại lệ xử lý phân công]
    N --> E
    Q --> U[Người có thẩm quyền bắt đầu xử lý]
```

Các nhánh xử lý phân công và xác minh chứng từ là cơ chế đề xuất. Sơ đồ dừng ở bắt đầu xử lý; dữ kiện chưa cho phép xác định mọi kết quả chấp thuận, từ chối, thanh toán hoặc hủy. Nếu người gửi sửa số tiền trong lúc bổ sung, cần quy tắc về phiên bản và tái kiểm tra; không tự dùng kết quả kiểm tra cũ cho dữ liệu đã đổi.

### 6.3. Phần nào tự động được, phần nào cần xác nhận?

**Kiểm tra tiền:** ứng viên tự động hóa theo quy tắc xác định. BA cần đặc tả kiểu giá trị, đơn vị, trường bắt buộc và phản hồi. Người sử dụng sửa dữ liệu khi nhận lỗi; không cần một nhân viên bỏ qua lỗi để đẩy phiếu sang bước sau.

**Chứng từ:** có thể tự kiểm tra một số điều cấu trúc như danh sách loại tài liệu bắt buộc đã có đủ tệp hay chưa. Nhưng tính đủ nghiệp vụ có thể còn phụ thuộc nội dung, sự phù hợp với phiếu hoặc chất lượng bản chụp. Cần định nghĩa rõ thế nào là đủ và ai/cơ chế nào được xác nhận. Trong phương án minh họa, con người xác nhận phần chưa được hệ thống chứng minh; không coi tải tệp thành công là chứng từ đủ.

**Chọn cấp:** sau khi đầu vào đã qua điều kiện, quy tắc ngưỡng là ứng viên tự động hóa trực tiếp. Đúng 20 triệu đồng phải chọn giám đốc. Việc “nhắc một người kiểm tra lại” không cho phép hệ thống chọn trưởng bộ phận trước rồi hy vọng người đó sửa.

**Phân công cá nhân:** cần ánh xạ giữa cấp và người có quyền nhận. Nếu thiếu ánh xạ, có thể đề xuất đưa vào hàng chờ ngoại lệ phân công; vẫn giữ cấp đúng. Người vận hành không được tùy tiện chọn cấp thấp hơn để giải tỏa hàng chờ. Quy tắc ủy quyền hoặc thay người chưa được cho, cần làm rõ với bên có thẩm quyền.

**Quyết định duyệt:** quy tắc chọn cấp không trao quyền cho hệ thống tự chấp thuận phiếu. Phương án bài học giữ công việc của người có thẩm quyền; nếu muốn tự động hóa một quyết định khác, cần phân tích và ủy quyền riêng trong phạm vi phù hợp.

**Ghi sự kiện và tính chỉ số:** có thể tự động, nhưng chỉ có ý nghĩa nếu sự kiện phản ánh đúng việc đã xảy ra. Ghi “bắt đầu xử lý” ngay lúc gửi thông báo cho người duyệt sẽ làm sai phép đo chờ.

### 6.4. Dữ liệu và dấu vết cần thiết

Một tập thông tin đề xuất để thảo luận gồm:

- Mã phiếu, mã lượt xử lý/lượt vào hàng chờ và mã yêu cầu gửi.
- Số tiền, đơn vị, phiên bản thông tin dùng khi kiểm tra.
- Kết quả kiểm tra tiền; kết quả chứng từ, người/cơ chế xác nhận và thời điểm.
- Phiên bản quy tắc; cấp được chọn lần đầu và các lần sửa sau đó.
- Người/nhóm nhận, lý do chưa phân công được nếu có.
- Mốc vào hàng chờ, mốc bắt đầu xử lý, trạng thái còn mở.
- Lý do chuyển người can thiệp, người tiếp nhận, hành động và kết quả.

Đây không phải yêu cầu lưu mọi nội dung vào mọi nhật ký. Cần xác định mục đích, quyền truy cập, thời hạn lưu và bảo vệ dữ liệu với những vai trò liên quan. Điều quan trọng cho BA là chứng minh đủ thông tin để vận hành và đối chiếu, không tạo một danh sách trường không có người sử dụng.

## 7. Đặc tả một điểm can thiệp của con người

“Chuyển xử lý thủ công” chưa phải yêu cầu hoàn chỉnh. Tối thiểu cần trả lời các câu hỏi sau:

| Thành phần | Cần đặc tả | Ví dụ đề xuất: chứng từ chưa rõ |
|---|---|---|
| Điều kiện kích hoạt | Dấu hiệu nào làm hệ thống dừng phần tự động? | Có tài liệu nhưng chưa xác định đủ nội dung theo danh mục đã chốt |
| Phạm vi bị dừng | Dừng hành động nào; phần nào vẫn được làm? | Chưa chọn cấp; vẫn có thể tra cứu và bổ sung thông tin |
| Người nhận | Vai trò, cách phân công và người tiếp nhận khi chưa nhận được | Nhóm xác minh được chủ quy trình giao; có chủ hàng chờ |
| Gói thông tin | Dữ liệu, bằng chứng, kết quả kiểm tra đã có, điểm chưa rõ | Mã phiếu, phiên bản, danh mục và lý do cần kiểm tra |
| Quyền hành động | Những lựa chọn được phép và giới hạn | Xác nhận đủ/thiếu hoặc yêu cầu làm rõ theo hướng dẫn; không đổi ngưỡng cấp |
| Thời hạn và quá hạn | Thời gian phản hồi, lịch áp dụng, ai nhận khi quá hạn | Ngưỡng và tuyến nhắc việc cần được thống nhất |
| Tranh chấp/trùng xử lý | Ai đang nhận; cách tránh hai người ghi kết quả trái nhau | Nhận việc có dấu vết; phát hiện phiên bản đã đổi |
| Cách tiếp tục | Điều kiện để vào lại luồng, có kiểm tra lại không? | Khi có kết quả đủ trên phiên bản còn hiệu lực thì tiếp tục chọn cấp |
| Dấu vết | Ai làm gì, lý do, khi nào, dữ liệu nào | Ghi kết quả xác minh và thông tin dùng để xác minh |
| Thất bại hoặc chưa giải quyết | Có thể chuyển cho ai, giữ trạng thái nào? | Không tự mặc định đủ; chuyển chủ xử lý theo quy tắc được duyệt |

**Phản hồi đã nhận việc khác hoàn tất can thiệp.** Nếu người nhận chỉ bấm xác nhận tiếp nhận, không tự chuyển phiếu thành “đủ chứng từ”. Nếu quá hạn, hành vi hợp lý có thể là nhắc việc hoặc chuyển người có thẩm quyền theo cơ chế đã thống nhất; không tự biến quá hạn thành chấp thuận.

Con người cần có năng lực, thời gian và thông tin để kiểm tra. Một giao diện chỉ hiển thị kết luận “đề xuất đủ” và nút “đồng ý” dễ khiến thao tác trở thành hình thức. Thiết kế nên cho người xử lý xem bằng chứng liên quan, nhận biết điểm chưa chắc và ghi lý do khi chọn kết quả khác trong quyền hạn.

Quyền can thiệp cũng cần được chia rõ:

- Người dùng sửa dữ liệu của mình theo quyền được cấp.
- Người xác minh quyết định kết quả kiểm tra trong phạm vi được giao.
- Người có thẩm quyền thực hiện quyết định duyệt.
- Chủ chính sách xác nhận thay đổi quy tắc.
- Người vận hành/kỹ thuật xử lý sự cố theo nhiệm vụ được giao.

Một người có thể giữ nhiều vai trò, nhưng quyền khắc phục lỗi kỹ thuật không mặc nhiên bao gồm quyền quyết định nghiệp vụ. Sửa cấu hình sai ngưỡng cần được quản lý và đối chiếu tác động; không âm thầm sửa dữ liệu lịch sử để chỉ số đẹp hơn.

## 8. Phân biệt các loại tình huống ngoài luồng thông thường

| Loại tình huống | Ví dụ | Hướng xử lý đề xuất và giới hạn |
|---|---|---|
| Dữ liệu không hợp lệ | Tiền 0 hoặc có phần lẻ | Hệ thống phản hồi lỗi; người gửi sửa; không chọn cấp |
| Thiếu điều kiện đã biết | Tiền hợp lệ, thiếu chứng từ | Trả bổ sung trước chọn cấp; đây là kết quả nghiệp vụ, không phải lỗi kỹ thuật |
| Chưa đủ bằng chứng | Chứng từ không đọc rõ hoặc thông tin mâu thuẫn | Dừng phần cần kết luận; người được giao xác minh |
| Quy tắc thiếu/mâu thuẫn | Hai hướng dẫn khác nhau về loại chứng từ | Chủ nghiệp vụ làm rõ; không để mỗi nhân viên tự tạo chính sách |
| Thiếu nguồn lực/ánh xạ | Không tìm được người nhận đúng cấp | Chủ tiếp nhận ngoại lệ giải quyết; không tự hạ cấp |
| Lỗi kỹ thuật có thể thử lại | Dịch vụ tạm không sẵn sàng trước khi ghi tác động | Thử lại có giới hạn khi biết hành động an toàn; theo dõi và chuyển hỗ trợ khi cần |
| Chưa rõ tác động đã xảy ra | Gửi yêu cầu xong nhưng mất phản hồi | Tra cứu/đối soát theo mã yêu cầu; không tạo yêu cầu nghiệp vụ mới chỉ để thử |
| Xung đột nhận diện | Cùng mã yêu cầu nhưng nội dung khác | Không coi là bản trùng giống hệt; giữ dấu vết và xử lý xung đột theo quy tắc |

Không phải mọi tình huống trong bảng đều cần một người xử lý từng lần. Ví dụ, thiếu một tài liệu bắt buộc có thể tự trả bổ sung nếu tiêu chuẩn rõ; bản gửi lại giống hệt có thể tự trả kết quả cũ. Người can thiệp được dùng ở điểm chưa thể kết luận hoặc cần thẩm quyền, thay vì trở thành nơi đổ mọi lỗi.

Phải thiết kế cách phục hồi có giới hạn. “Thử lại đến khi thành công” có thể tạo tải, che lỗi chính sách hoặc gây tác động lặp. Số lần thử, khoảng thời gian, điều kiện tra cứu và tuyến tiếp nhận khi không giải quyết được là quyết định vận hành cần được xác nhận. Một lỗi sau khi đã tạo tác động có thể cần đối soát; nó khác lỗi được xác định chắc chắn xảy ra trước tác động.

## 9. Kiểm tra ranh giới bằng hai tình huống độc lập

Các ví dụ dưới đây không cộng dồn với số liệu phiếu. Chúng cho thấy cùng một câu hỏi BA: hệ thống có đủ thông tin và quyền để tiếp tục, hay cần dừng hành động và làm rõ?

### 9.1. Hoàn tiền: gửi lại không phải lần hoàn mới

Dữ kiện giả lập: đơn hàng **900.000 đồng**, có hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng.

Để minh họa phép đối chiếu, **giả định hai khoản hoàn hợp lệ đã hoàn tất** và bản gửi trùng được xác nhận là cùng yêu cầu thứ hai, không phải yêu cầu hoàn mới. Khi đó:

```text
Tổng tiền đã hoàn = 300.000 + 200.000 = 500.000 đồng
Giá trị chưa hoàn theo phép đối chiếu = 900.000 − 500.000 = 400.000 đồng
Bản gửi trùng yêu cầu thứ hai không làm tăng tổng đã hoàn.
```

400.000 đồng không phải lợi nhuận, cũng chưa tự chứng minh có quyền hoàn thêm số tiền đó. Điều kiện và thẩm quyền hoàn tiếp chưa được cung cấp. Nếu chỉ biết “đã tiếp nhận yêu cầu” mà chưa biết hoàn tất, chưa được tính khoản đó là đã hoàn.

**Phần có thể tự động hóa khi đủ điều kiện:** kiểm tra số tiền, đối chiếu mã yêu cầu, tra trạng thái cũ, không tạo thêm tác động cho bản gửi lại đã xác định giống hệt và tính tổng từ các khoản hoàn tất duy nhất.

**Điểm cần dừng/làm rõ:** cùng mã nhưng số tiền khác; không biết nhà cung cấp đã hoàn hay chưa; chênh lệch giữa sổ nội bộ và nguồn xác nhận; chưa có chính sách cho yêu cầu hoàn thêm. Người tiếp nhận cần mã yêu cầu, tham chiếu giao dịch và trạng thái từ nguồn liên quan; không chỉ nhận một thông báo “lỗi API”.

AWS Builders’ Library mô tả cách dùng mã yêu cầu để nhận biết lần thử lại và phân biệt cùng mã nhưng tham số khác. Điểm tham khảo ở đây là bảo toàn ý định và tác động nghiệp vụ khi gửi lại, không suy rằng mọi API sẵn có đều hỗ trợ cơ chế đó. [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

BA còn cần đặt câu hỏi về xử lý đồng thời: hai yêu cầu không được cùng vượt giới hạn chỉ vì mỗi yêu cầu đọc một số dư cũ. Yêu cầu nghiệp vụ phải bảo đảm giới hạn nhất quán; giải pháp kỹ thuật cụ thể cần được nhóm triển khai chứng minh. Chỉ chuyển người khi có lỗi vẫn chưa thay thế kiểm soát này.

### 9.2. API giao hàng: thứ tự nhận không phải thứ tự nghiệp vụ

Dữ kiện yêu cầu đối soát sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc theo **mã vận đơn và mã sự kiện**. Các nội dung dưới đây là hướng thiết kế đề xuất cần chốt với bên cung cấp dữ liệu:

- Nhận diện sự kiện trong phạm vi nguồn đã thống nhất, dùng mã vận đơn và mã sự kiện; nếu nhiều nguồn có thể trùng mã, phải làm rõ phạm vi nhận diện.
- Bản nhận lại cùng sự kiện và cùng nội dung có thể được ghi nhận là trùng mà không tạo tác động trạng thái lặp.
- Cùng mã nhưng nội dung khác là xung đột cần xử lý, không âm thầm bỏ như bản trùng giống hệt.
- Không dùng thứ tự nhận để mặc định thứ tự nghiệp vụ. Cần thời điểm, số thứ tự hoặc quy tắc chuyển trạng thái được nguồn xác nhận.
- Chỉ kết luận một sự kiện thất lạc khi có quy tắc xác định sự kiện nào được kỳ vọng, nguồn đối chiếu và thời hạn/điều kiện chờ đã thống nhất. “Chưa thấy” chưa tự chứng minh “không tồn tại”.

Hệ thống có thể tự phát hiện khoảng trống, tra lại và chờ có giới hạn. Người phụ trách đối soát cần can thiệp khi vẫn xung đột, thiếu bằng chứng hoặc phải liên hệ nguồn để xác nhận. Người đó không tự đánh dấu “đã giao” chỉ vì chờ quá lâu. Hành động cập nhật hoặc hiệu chỉnh cần quyền, bằng chứng và dấu vết theo quy tắc nghiệp vụ.

## 10. Đo lợi ích cùng chất lượng và tải can thiệp

### 10.1. Giữ hai chỉ số được yêu cầu trong tình huống phiếu

Các công thức sau là **đề xuất định nghĩa đo**, cần được chủ quy trình và chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần chốt thời gian lịch hay thời gian làm việc, múi giờ, mã lượt, sự kiện bắt đầu và kỳ thống kê. Thời gian quyết định cuối không thay được thời gian bắt đầu xử lý. Phiếu đang chờ chưa có thời gian chờ đã kết thúc; báo tuổi chờ của nó, không gán 0.

Ví dụ giả lập, bốn phiếu đủ điều kiện được định tuyến lần đầu, một phiếu 20 triệu đồng bị chọn trưởng bộ phận: tỷ lệ sai cấp là `1/4 × 100% = 25%`. Sau đó sửa về giám đốc vẫn phải giữ lần sai đầu tiên trong phép đo này. Một phiếu thiếu chứng từ nhưng vẫn bị định tuyến là vi phạm điều kiện đầu vào, cần báo riêng; không đưa nó vào mẫu số phiếu đủ điều kiện để làm tỷ lệ thấp hơn. Nếu mẫu số bằng 0, báo chưa đánh giá được, không tự ghi 0%.

### 10.2. Bổ sung chỉ số để biết phần tự động có ích không

| Chỉ số đề xuất | Cách dùng | Điều phải tránh |
|---|---|---|
| Công sức thao tác theo tác vụ | So sánh phần việc thực sự được giảm | Lấy giảm thời gian máy chạy làm giảm giờ lao động |
| Tỷ lệ chuyển can thiệp | Theo dõi số lượt tác vụ chuyển người trên tổng lượt được đánh giá điều kiện trong cùng tập | Đếm một lượt gửi lại thành nhiều lượt mới hoặc bỏ qua lượt còn chờ |
| Thời gian/tuổi chờ can thiệp | Biết người dùng có đang kẹt ở hàng chờ ngoại lệ | Chỉ đo các ca người xử lý đã giải quyết |
| Tỷ lệ sửa kết quả sau tự động | Phát hiện kết quả cần điều chỉnh và nguyên nhân | Coi mọi sửa khác là lỗi hệ thống khi có thể dữ liệu đầu vào đã đổi |
| Số tác động trùng | Kiểm tra gửi lại có tạo phiếu, hàng chờ hoặc giao dịch thừa không | Chỉ kiểm tra số thông điệp nhận, bỏ tác động nghiệp vụ |
| Vi phạm điều kiện đầu vào | Phát hiện phiếu chưa đủ điều kiện vẫn đi tiếp | Giấu vi phạm trong tỷ lệ đúng cấp |
| Tải hỗ trợ/bảo trì | Nhìn tổng công sức sau thay đổi | Bỏ giờ theo dõi, cấu hình, đối soát và đào tạo |
| Phạm vi và kết quả tự động | Biết bao nhiêu trường hợp thuộc phạm vi đủ điều kiện và kết quả của chúng | Gọi cả quy trình tự động chỉ vì một bước chạy tự động |

Từng chỉ số cần quy tắc đếm và tập đối tượng. Với tỷ lệ chuyển can thiệp, có thể đề xuất đếm một mã lượt một lần khi xuất hiện lần chuyển đầu; các lần chuyển qua lại của cùng lượt báo thêm như mức độ làm lại. Cần giữ cùng cách đếm khi so sánh trước/sau.

Nếu muốn báo tỷ lệ hoàn tất tác vụ không có người chạm, nêu rõ mẫu số và tình trạng công việc còn mở. Một tỷ lệ cao trên các lượt đã hoàn tất có thể bỏ sót những ca khó đang chờ. Đồng thời, cần báo quy mô tập được chọn để tự động, tránh chỉ tự động một nhóm rất nhỏ rồi diễn giải như hiệu quả của toàn luồng.

### 10.3. Tính thử công sức, gồm cả ngoại lệ

Ví dụ sau dùng **một tác vụ giả định độc lập**, không phải số đo thật của quy trình phiếu. Phạm vi chỉ tính công sức của tác vụ đó, không bao gồm thời gian người có thẩm quyền duyệt:

- 1.000 lượt/ngày.
- Cách cũ: 2 phút thao tác/lượt.
- Cách mới: trường hợp thông thường không cần thao tác; mỗi ca can thiệp cần trung bình 6 phút.
- Theo dõi và bảo trì vận hành: giả định 120 phút/ngày.

```text
Công sức cũ = 1.000 × 2 = 2.000 phút/ngày

Nếu 20% lượt cần can thiệp:
Công sức mới = 1.000 × 20% × 6 + 120 = 1.320 phút/ngày
Chênh lệch có thể giải phóng = 680 phút/ngày = 11 giờ 20 phút

Nếu 50% lượt cần can thiệp:
Công sức mới = 1.000 × 50% × 6 + 120 = 3.120 phút/ngày
Công sức tăng = 1.120 phút/ngày = 18 giờ 40 phút
```

Kết quả nhạy với tỷ lệ ngoại lệ và công sức mỗi ngoại lệ. Giả định 20% tương ứng 200 ca, riêng xử lý can thiệp cần 1.200 phút, tức 20 giờ công mỗi ngày. Cần kiểm tra phân bố ca đến, thời gian làm việc thực tế, kỹ năng và nguồn lực; không chỉ vẽ một hàng chờ ngoại lệ rồi cho rằng đã đủ khả năng vận hành.

Các con số này chưa bao gồm chi phí xây dựng, giấy phép, tích hợp hoặc thay đổi quy tắc. Công suất giải phóng cũng chưa đồng nghĩa tiết kiệm tiền thực tế; cần xác định công suất sẽ được dùng vào đâu. Khi chưa có dữ liệu thật, trình bày đây là ước lượng và kiểm tra độ nhạy, không báo như lợi ích đã đạt.

## 11. Xác định tiêu chí trước khi thí điểm

Một đề xuất tự động hóa có thể được kiểm chứng theo bốn nhóm. Mức đạt, phạm vi và người xác nhận phải được thống nhất trước khi đánh giá.

### 11.1. Đúng nghiệp vụ

- Tiền 0, âm, có phần lẻ không đi tiếp sang chọn cấp.
- Tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung trước chọn cấp.
- Tiền 19.999.999 đồng và chứng từ đủ chọn trưởng bộ phận; đúng 20.000.000 đồng và chứng từ đủ chọn giám đốc.
- Chứng từ chưa rõ không tự trở thành đủ.
- Chọn cấp không tự hoàn tất quyết định duyệt.

Các ca bắt buộc phải có kết quả đúng; không lấy tỷ lệ tự động cao để bù một ca chọn sai cấp. Một mẫu hữu hạn đúng hết vẫn cần được diễn giải theo phạm vi đã thử, không tuyên bố không bao giờ có lỗi.

### 11.2. Điểm can thiệp hoạt động được

- Mỗi lý do chuyển người có chủ tiếp nhận và thông tin cần thiết.
- Người nhận biết đang xử lý phiên bản nào, đã có bước kiểm tra nào và còn điều gì chưa rõ.
- Người không có quyền không thể dùng can thiệp để tự đổi chính sách hoặc xem hồ sơ ngoài phạm vi.
- Nhận việc, hoàn tất việc và chuyển tiếp được phân biệt; không có người nhận thì phiếu vẫn nhìn thấy ở nơi có chủ trách nhiệm.
- Quá hạn có hành vi được xác nhận; không tự chấp thuận vì người xử lý im lặng.

Thử với người vận hành bằng những ca thực tế mô phỏng. Chỉ có một ô gán tên người nhận trên màn hình chưa chứng minh người đó xử lý được ngoại lệ.

### 11.3. Gửi lại, xung đột và phục hồi

- Gửi lại cùng yêu cầu theo định nghĩa đã chốt không tạo thêm tác động nghiệp vụ.
- Cùng mã nhưng nội dung khác không bị bỏ qua như bản trùng giống hệt.
- Mất phản hồi sau hành động có cách tra cứu và đối chiếu trước khi quyết định tiếp.
- Khi tạm dừng phần tự động, có người giữ trách nhiệm với công việc đang mở; không tạo hai nhánh cùng xử lý mà không kiểm soát.
- Sau khi sửa lỗi, biết những phiếu nào bị ảnh hưởng và đối chiếu kết quả mà vẫn giữ lịch sử ban đầu.

### 11.4. Lợi ích và vận hành quan sát được

- Có nguồn dữ liệu để tính chờ, sai cấp, vi phạm đầu vào và tải can thiệp theo định nghĩa đã chốt.
- Có đường cơ sở hoặc kế hoạch đo rõ ràng; mức giảm chưa có bằng chứng được ghi là giả thuyết.
- Có người theo dõi hàng chờ, nguồn lực xử lý, hướng dẫn thao tác và cơ chế hỗ trợ.
- Phạm vi thí điểm và điều kiện mở rộng/tạm dừng được xác nhận bởi vai trò có thẩm quyền.

Ví dụ điều kiện tạm dừng đề xuất là phát hiện tác động trùng hoặc sai quy tắc cấp duyệt trong phạm vi tự động. Cần chốt ai được dừng phần nào, bảo toàn công việc ra sao và bằng chứng nào cần có để chạy lại. Đây là nội dung thiết kế vận hành, chưa phải xác nhận được phép triển khai.

## 12. Hồ sơ phân tích một cơ hội tự động hóa

BA có thể dùng mẫu sau cho một tác vụ, thay vì viết chung “tự động hóa quy trình”:

```text
Mã cơ hội và tác vụ:
Vấn đề, người bị ảnh hưởng, bằng chứng/giới hạn:
Kết quả mong muốn và phép đo:
Điểm bắt đầu/kết thúc; tập trường hợp thuộc phạm vi:
Đầu vào, nguồn, điều kiện tin cậy:
Quy tắc, quyền thực hiện, người sở hữu:
Hành động tự động đề xuất:
Điều kiện không được tự động tiếp:
Điểm can thiệp: lý do, chủ nhận, thông tin, quyền, thời hạn:
Cách trở lại luồng và xử lý dữ liệu thay đổi:
Gửi lại, mất phản hồi, xung đột và phục hồi:
Dấu vết, quyền truy cập, thông tin cần bảo vệ:
Lợi ích dự kiến, tải ngoại lệ, chi phí và giả định:
Ca kiểm chứng, mức đạt, người xác nhận:
Vấn đề còn mở và quyết định tiếp theo:
```

Ví dụ tóm tắt cho tác vụ **chọn cấp duyệt**:

> Đề xuất cho hệ thống chọn cấp sau khi tiền nguyên dương và chứng từ đã xác nhận đủ. Dùng ngưỡng dưới 20 triệu đồng/trên hoặc bằng 20 triệu đồng đúng như dữ kiện. Đầu ra là cấp có thẩm quyền và dấu vết lần chọn đầu, không phải quyết định chấp thuận. Nếu thiếu chứng từ, trả bổ sung; nếu chưa rõ chứng từ, chuyển xác minh; nếu chưa tìm được cá nhân nhận đúng cấp, có chủ tiếp nhận ngoại lệ, không hạ cấp. Quy tắc phân công, gửi lại, phiên bản dữ liệu và nguồn sự kiện cần được xác nhận. Đánh giá bằng ca ranh giới, lần sửa cấp, mất phản hồi và dữ liệu đo chờ/sai cấp. Mức giảm chờ cần đường cơ sở, chưa được khẳng định chỉ từ việc chọn cấp nhanh hơn.

Hồ sơ này là đầu vào để tiếp tục mô hình hóa quy trình, đặc tả quyết định hoặc yêu cầu hệ thống. Nó giúp người triển khai biết phần được giao tự thực hiện và phần cần bàn giao; nó chưa tự chứng minh giải pháp đã đáp ứng.

## 13. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Các giả định bổ sung trong đáp án là gợi ý thiết kế, không thay thế quy tắc được cho trước.

### Bài 1 — Tách phạm vi tự động khỏi quyền quyết định

Một đề xuất có nội dung:

> “Hệ thống nhận phiếu, đọc số tiền và thấy có tệp đính kèm thì chọn cấp. Dưới hoặc bằng 20 triệu đồng chọn trưởng bộ phận. Nếu giám đốc không phản hồi trong hai giờ thì tự duyệt để tránh chờ. Mất phản hồi API thì gửi yêu cầu mới đến khi thành công.”

Yêu cầu:

1. Chỉ ra ít nhất năm điểm sai hoặc chưa đủ cơ sở.
2. Viết lại phạm vi tự động hóa đề xuất, giữ đúng quy tắc tiền → chứng từ → cấp.
3. Nêu hai điểm cần người can thiệp và thông tin người đó phải nhận.

### Bài 2 — Thiết kế điểm can thiệp

Phiếu có tiền 20.000.000 đồng, chứng từ được xác nhận đủ. Hệ thống đã chọn cấp giám đốc nhưng danh sách phân công không tìm được người nhận đang có quyền. Chưa có quy tắc ủy quyền được xác nhận.

Hãy đặc tả điểm can thiệp gồm điều kiện kích hoạt, phạm vi bị dừng, chủ tiếp nhận đề xuất, gói thông tin, quyền/giới hạn, cách xử lý quá hạn và điều kiện tiếp tục. Nêu một ca thử để chứng minh phiếu không bị hạ cấp hoặc biến mất khỏi theo dõi.

### Bài 3 — Đo chất lượng sau tự động hóa

Có bốn phiếu hợp lệ và đủ chứng từ được định tuyến lần đầu trong kỳ, một phiếu đúng 20.000.000 đồng bị chọn trưởng bộ phận rồi sửa thành giám đốc. Có thêm một phiếu 12.000.000 đồng thiếu chứng từ nhưng vẫn bị chọn cấp.

Hai lượt đủ điều kiện vào hàng chờ, cùng ngày và múi giờ, tính theo thời gian lịch:

- Lượt A: vào lúc 09:00, bắt đầu xử lý lúc 09:20.
- Lượt B: vào lúc 09:10, chưa bắt đầu ở mốc báo cáo 12:00.

Yêu cầu:

1. Tính tỷ lệ sai cấp lần đầu theo định nghĩa trong bài và nêu vi phạm cần báo riêng.
2. Tính chờ của A và tuổi chờ của B.
3. Nhận xét câu “Chọn cấp tự động trong một giây nên chờ duyệt chỉ một giây”.
4. Nêu hai dữ kiện cần có trước khi khẳng định tự động hóa đã giảm công sức toàn quy trình.

### Bài 4 — Giới hạn khi gửi lại và thiếu sự kiện

Tình huống A: đơn 900.000 đồng, hai khoản hoàn hợp lệ đã hoàn tất là 300.000 và 200.000 đồng; bản gửi lại thứ hai được xác nhận cùng yêu cầu và cùng nội dung.

Tình huống B độc lập: API giao hàng nhận lại cùng mã vận đơn và mã sự kiện nhưng nội dung khác; một sự kiện được kỳ vọng khác chưa thấy trong dữ liệu nhận.

Yêu cầu:

- Với A, tính số đã hoàn và giá trị chưa hoàn theo phép đối chiếu; xác định bản gửi lại có tạo khoản hoàn mới không. Nếu chưa biết khoản 200.000 đồng hoàn tất hay chưa, điều gì phải thay đổi trong kết luận?
- Với B, phân biệt bản trùng giống hệt, xung đột và sự kiện chưa thấy. Nêu bằng chứng cần trước khi kết luận sự kiện thất lạc và thông tin cần chuyển cho người đối soát.

## 14. Gợi ý tự đối chiếu

### Bài 1

Những vấn đề cần nhận ra:

- Chưa nêu điều kiện tiền nguyên dương được kiểm tra trước. Đọc được số tiền chưa có nghĩa tiền hợp lệ.
- Có tệp đính kèm chưa chứng minh đủ chứng từ. Nếu tiền hợp lệ nhưng thiếu chứng từ, phải trả bổ sung trước chọn cấp.
- Ngưỡng “dưới hoặc bằng 20 triệu đồng chọn trưởng bộ phận” sai; đúng 20 triệu đồng phải chọn giám đốc khi đủ điều kiện.
- Tự duyệt do hết hai giờ không có cơ sở từ dữ kiện. Thời hạn chờ không trao quyền chấp thuận cho hệ thống.
- Không phản hồi không chứng minh hành động chưa xảy ra. Gửi yêu cầu mới có thể tạo tác động trùng; cần tra cứu và cơ chế gửi lại phù hợp.
- Chưa chỉ rõ người nhận ngoại lệ, dấu vết, nguồn thời gian hoặc cách đo hiệu quả.

Một phạm vi viết lại phù hợp:

> Hệ thống kiểm tra tiền nguyên dương trước. Tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung, chưa chọn cấp; kết quả chứng từ chưa rõ được chuyển xác minh. Khi đủ điều kiện, hệ thống chọn trưởng bộ phận dưới 20 triệu đồng, giám đốc từ 20 triệu đồng; sau đó phân công theo quy tắc được xác nhận và ghi dấu vết. Quyết định duyệt thuộc người có thẩm quyền. Mất phản hồi được tra cứu/đối soát theo mã yêu cầu; gửi lại không được tạo thêm tác động cho cùng yêu cầu.

Hai điểm can thiệp ví dụ là xác minh chứng từ chưa rõ và giải quyết kết quả API chưa xác định. Điểm thứ nhất cần phiên bản phiếu, danh mục và tài liệu liên quan cùng lý do chưa rõ; điểm thứ hai cần mã yêu cầu, thời điểm, dấu vết và kết quả tra cứu. Người xử lý phải có quyền tương ứng.

### Bài 2

Một cách đặc tả đề xuất:

- **Kích hoạt:** cấp đúng đã được xác định là giám đốc nhưng chưa có cá nhân nhận hợp lệ.
- **Phạm vi dừng:** chưa hoàn tất phân công vào hàng chờ của cá nhân; không hạ cấp, không tự duyệt. Phiếu vẫn có trạng thái và chủ theo dõi.
- **Chủ tiếp nhận:** vai trò điều phối do chủ quy trình giao; tên vai trò cụ thể cần xác nhận.
- **Gói thông tin:** mã phiếu/lượt, phiên bản, tiền 20 triệu đồng, kết quả chứng từ đủ, cấp đã chọn, lý do không phân công được và dữ liệu ánh xạ liên quan.
- **Quyền và giới hạn:** kiểm tra/sửa phân công trong quyền được cấp hoặc yêu cầu người có thẩm quyền làm rõ; không tự đặt quy tắc ủy quyền hay đổi ngưỡng.
- **Quá hạn:** nhắc/chuyển tiếp theo tuyến và thời gian được xác nhận; không mặc định chấp thuận.
- **Tiếp tục:** có người nhận đúng thẩm quyền theo chính sách đã được xác nhận, thông tin còn hiệu lực; ghi nhận sự kiện phân công và mốc hàng chờ đúng ý nghĩa.

Ca thử: xóa ánh xạ người nhận trong môi trường thử, nộp phiếu đủ điều kiện đúng 20 triệu đồng; kiểm tra cấp vẫn là giám đốc, phiếu xuất hiện trong danh sách ngoại lệ có chủ, chưa bị ghi là đã duyệt. Sau khi cấu hình người nhận hợp lệ theo quyền, xác minh một lần bàn giao có dấu vết. Đây là cách kiểm chứng đề xuất, chưa phải kết quả đã chạy.

### Bài 3

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`; sửa sau không xóa lỗi đầu. Phiếu thiếu chứng từ bị chọn cấp là một vi phạm điều kiện đầu vào, báo riêng và không đưa vào mẫu số bốn phiếu đủ điều kiện theo công thức này.

Lượt A chờ 20 phút. Lượt B chưa có chờ đã kết thúc; tuổi chờ tại 12:00 là 170 phút. Không gán B bằng 0.

Một giây chọn cấp là thời gian của một tác vụ hệ thống, không phải khoảng từ vào hàng chờ đến khi người có thẩm quyền bắt đầu xử lý. Vì vậy câu nhận xét về chờ duyệt không đúng định nghĩa.

Để đánh giá công sức, có thể cần công sức thao tác trước/sau trên cùng phạm vi, tỷ lệ và thời lượng ngoại lệ, tải theo dõi/bảo trì, khối lượng và cơ cấu phiếu. Cũng cần biết phần tự động hóa có chuyển công việc sang người gửi hoặc nhóm hỗ trợ hay không.

### Bài 4

Với A, tổng đã hoàn là `300.000 + 200.000 = 500.000 đồng`; giá trị chưa hoàn theo đối chiếu là `400.000 đồng`. Bản gửi lại cùng yêu cầu không tạo lần hoàn mới. Nếu khoản 200.000 đồng chưa rõ hoàn tất, chưa được kết luận đã hoàn 500.000 đồng; cần tra trạng thái và đối soát. Không nhận phản hồi chưa đủ để hoàn thêm lần nữa. Giá trị chưa hoàn không phải lợi nhuận hoặc quyền hoàn tiếp tự động.

Với B, cùng mã và nội dung khác là xung đột, không phải bản trùng giống hệt có thể bỏ qua tác động. Sự kiện chưa thấy cần đối chiếu với quy tắc kỳ vọng, nguồn dữ liệu và thời hạn/điều kiện chờ đã thống nhất trước khi kết luận thất lạc. Người đối soát cần mã vận đơn, mã sự kiện, nguồn, các nội dung xung đột, thời điểm nghiệp vụ/nhận nếu có, quy tắc kỳ vọng và kết quả truy vấn lại. Không dùng thứ tự nhận để khẳng định thứ tự nghiệp vụ.

## 15. Những lỗi cần tránh khi hoàn thiện To-Be

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Tự động hóa một bước chưa rõ mục đích | Tăng tốc công việc không tạo giá trị | Làm rõ nhu cầu, loại bỏ/đơn giản hóa trước khi chọn công cụ |
| Gộp kiểm tra, chọn cấp và chấp thuận | Hệ thống thực hiện vượt quyền | Tách đầu vào, quyết định, hành động và quyền hạn |
| Dùng người như nút xác nhận hình thức | Không phát hiện điểm chưa đủ bằng chứng | Cung cấp thông tin, thời gian, năng lực và quyền từ chối/chuyển tiếp |
| “Xử lý thủ công” không có chủ | Ngoại lệ bị bỏ quên | Đặc tả điểm bàn giao và nguồn lực |
| Tự chuyển thiếu/chưa rõ thành đạt | Phiếu sai điều kiện vẫn đi tiếp | Biểu diễn kết quả chưa rõ, không mặc định đủ |
| Thử lại bằng yêu cầu mới | Tạo tác động nghiệp vụ trùng | Nhận diện ý định, tra cứu và gửi lại theo cơ chế được xác nhận |
| Chỉ đo tỷ lệ tự động | Che sai cấp, hàng chờ và tải hỗ trợ | Đo chất lượng, tuổi chờ và tổng công sức cùng phạm vi |
| Thay đổi dữ liệu nhưng dùng kết quả cũ | Quyết định không còn phù hợp | Quản lý phiên bản và điều kiện tái kiểm tra |
| Đánh đồng năng lực với thẩm quyền | Công cụ làm được nhưng không được phép | Xác nhận quyền và giới hạn với chủ nghiệp vụ |

Một ranh giới tự động hóa rõ phải trả lời được: hệ thống làm gì khi đủ điều kiện, không tiếp tục ở đâu, ai tiếp nhận và điều gì cho phép quay lại luồng. Trong quy trình phiếu, quy tắc tiền → chứng từ → cấp là nền bắt buộc; tốc độ và mức tự động hóa chỉ có ý nghĩa khi giữ đúng nền đó và công việc ngoài luồng vẫn được xử lý có trách nhiệm.