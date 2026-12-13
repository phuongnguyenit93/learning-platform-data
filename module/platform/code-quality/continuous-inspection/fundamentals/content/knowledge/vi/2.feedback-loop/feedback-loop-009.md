# Thiết kế vòng phản hồi ngắn, rõ trách nhiệm và có thể lặp lại

Continuous Inspection chỉ tạo ra giá trị khi kết quả phân tích dẫn tới hành động cải thiện mã. Một báo cáo có nhiều cảnh báo nhưng không ai hiểu mức độ ảnh hưởng, không rõ ai xử lý hoặc không có bước xác minh sau sửa sẽ nhanh chóng trở thành tiếng ồn.

**Vòng phản hồi chất lượng mã** là chu trình khép kín: một thay đổi được kiểm tra, kết quả được giải thích và giao cho người có trách nhiệm, vấn đề được xử lý hoặc chấp nhận ngoại lệ có kiểm soát, sau đó hệ thống phân tích lại để xác nhận kết quả. Vòng phản hồi tốt cần ngắn để người viết còn nhớ ngữ cảnh, rõ trách nhiệm để không có cảnh báo bị bỏ quên và lặp lại được để mọi pull request được đánh giá theo cùng một cách.

## 1. Vòng phản hồi cần trả lời những câu hỏi nào?

Với mỗi phát hiện chất lượng, nhóm cần trả lời được năm câu hỏi:

1. **Điều gì vừa xảy ra?** Commit hoặc pull request nào kích hoạt phân tích, và phát hiện nằm ở file, dòng hoặc phần mã nào?
2. **Vì sao cần quan tâm?** Phát hiện liên quan tới bug, lỗ hổng, code smell hay một ngưỡng chỉ số? Mức độ ảnh hưởng và độ tin cậy ra sao?
3. **Ai chịu trách nhiệm tiếp theo?** Ai cần sửa, ai review, ai duy trì quy tắc hoặc quyết định ngoại lệ?
4. **Cần làm gì để đóng phát hiện?** Sửa mã, bổ sung kiểm thử, xác minh false positive hay ghi nhận ngoại lệ có thời hạn?
5. **Làm sao biết đã xong?** Chạy lại phân tích và kiểm thử nào, kết quả nào xác nhận vấn đề đã được giải quyết?

Nếu thiếu một trong các câu trả lời này, kết quả inspection khó trở thành phản hồi có thể hành động.

## 2. Thiết kế chu trình từ thay đổi tới xác minh

Một vòng phản hồi thực tế có thể được tổ chức thành các bước sau:

### Bước 1: Kích hoạt kiểm tra tại thời điểm phù hợp

Chọn sự kiện kích hoạt theo mức độ cần phản hồi:

- Khi lập trình viên lưu hoặc commit mã, các kiểm tra nhanh như formatter, lint hoặc kiểm tra cục bộ có thể phát hiện lỗi đơn giản sớm.
- Khi mở hoặc cập nhật pull request, CI chạy build, test và phân tích chất lượng trên phần thay đổi.
- Khi hợp nhất vào nhánh chính hoặc theo lịch, nhóm có thể chạy phân tích rộng hơn để theo dõi toàn bộ mã nguồn và xu hướng chất lượng.

Không phải mọi kiểm tra đều cần chạy ở mọi sự kiện. Hãy đặt kiểm tra gần nơi người có thể sửa vấn đề nhất, đồng thời cân bằng thời gian chạy và chi phí pipeline.

### Bước 2: Tạo tín hiệu đủ rõ để người nhận hành động

Một phản hồi hữu ích nên chỉ ra:

- Commit hoặc pull request liên quan.
- Tên rule, loại phát hiện và mức độ nghiêm trọng.
- File và vị trí mã nguồn có vấn đề.
- Lý do phát hiện quan trọng, cùng mô tả hoặc gợi ý khắc phục khi công cụ cung cấp.
- Trạng thái Quality Gate và điều kiện cụ thể chưa đạt.
- Phạm vi đo, chẳng hạn mã mới hay toàn bộ mã nguồn.

Quality Profile quyết định những quy tắc nào được dùng để phân tích. Quality Gate xác định các điều kiện cần đạt dựa trên kết quả. Vì vậy, thông báo nên chỉ ra cả rule tạo phát hiện và điều kiện gate bị vi phạm; chỉ gửi một dòng “pipeline failed” không đủ để người viết biết phải làm gì.

### Bước 3: Phân loại trước khi quyết định

Không phải cảnh báo nào cũng có cùng mức ưu tiên. Nhóm nên xem xét ít nhất bốn yếu tố:

- **Mức độ ảnh hưởng:** Có thể gây lỗi chức năng, rò rỉ dữ liệu hoặc làm tăng chi phí bảo trì tới mức nào?
- **Độ tin cậy:** Phát hiện có bằng chứng rõ ràng hay phụ thuộc nhiều vào suy luận của công cụ?
- **Phạm vi:** Phát hiện nằm trong mã mới, mã cũ hay dependency? Nó ảnh hưởng một dòng, một module hay toàn hệ thống?
- **Khả năng xử lý:** Có thể sửa ngay trong pull request, cần thay đổi thiết kế lớn hay phải chuyển thành công việc riêng?

Có thể dùng cách phân loại sau để thống nhất hành động:

| Nhóm kết quả | Cách xử lý thường dùng |
|---|---|
| Lỗi hoặc lỗ hổng có ảnh hưởng cao, bằng chứng rõ | Ưu tiên sửa trước khi merge hoặc phát hành theo chính sách của nhóm |
| Code smell làm tăng rủi ro bảo trì | Đánh giá trong pull request; sửa ngay nếu liên quan trực tiếp hoặc tạo công việc có người phụ trách |
| Ngưỡng metrics không đạt | Xem chỉ số, phạm vi đo và xu hướng; xác định phần mã cần bổ sung kiểm thử hoặc cải thiện |
| Phát hiện nghi là false positive | Kiểm tra ngữ cảnh, đối chiếu rule và ghi nhận lý do nếu cần điều chỉnh |
| Vấn đề tồn tại từ trước | Đưa vào kế hoạch giảm nợ kỹ thuật với phạm vi và mức ưu tiên phù hợp |

Mức độ nghiêm trọng do công cụ gán là một tín hiệu để bắt đầu đánh giá. Quyết định cuối cùng cần xét ngữ cảnh hệ thống và chính sách của nhóm.

### Bước 4: Giao quyền sở hữu rõ ràng

Một phát hiện cần có người hoặc vai trò chịu trách nhiệm cho hành động kế tiếp. Có thể phân công theo mô hình sau:

| Vai trò | Trách nhiệm trong vòng phản hồi |
|---|---|
| Tác giả commit/pull request | Đọc phản hồi, giải thích ngữ cảnh, sửa vấn đề phát sinh từ thay đổi và cập nhật pull request |
| Reviewer | Đánh giá tính đúng đắn của cách sửa, xem xét tác động và xác nhận yêu cầu chất lượng liên quan |
| Người duy trì CI hoặc công cụ phân tích | Giữ pipeline hoạt động, xử lý lỗi tích hợp công cụ và bảo đảm kết quả được trả về đúng nơi |
| Người phụ trách Quality Profile/Quality Gate | Duy trì rule, tham số và điều kiện gate; xem xét thay đổi cấu hình dựa trên bằng chứng |
| Nhóm phát triển | Thống nhất tiêu chuẩn, ưu tiên nợ kỹ thuật và xem lại xu hướng chất lượng |

Với mã mới, tác giả thường là người xử lý đầu tiên vì họ hiểu rõ ý định của thay đổi. Reviewer giúp xác nhận cách sửa. Người duy trì profile hoặc gate chịu trách nhiệm về chất lượng của chính sách kiểm tra, không nên chuyển mọi cảnh báo thành công việc của một quản trị viên duy nhất.

### Bước 5: Sửa hoặc ghi nhận ngoại lệ có kiểm soát

Khi phát hiện hợp lệ, người phụ trách sửa mã, bổ sung kiểm thử hoặc điều chỉnh thiết kế. Khi nghi ngờ công cụ nhận diện sai, cần kiểm tra điều kiện của rule và ngữ cảnh thực tế trước khi loại bỏ cảnh báo.

Ngoại lệ nên có đủ thông tin để người khác hiểu và xem xét lại:

- Rule hoặc điều kiện gate được miễn trừ.
- Phạm vi miễn trừ cụ thể, tránh bỏ qua cả thư mục hoặc toàn dự án nếu chỉ có một trường hợp đặc biệt.
- Lý do kỹ thuật và bằng chứng hỗ trợ.
- Người phê duyệt hoặc chịu trách nhiệm.
- Thời điểm xem xét lại hoặc điều kiện kết thúc ngoại lệ.

Không nên biến ngoại lệ tạm thời thành cách vô hiệu hóa rule vĩnh viễn. Nếu một rule tạo nhiều cảnh báo không hữu ích, người duy trì profile cần xem lại cấu hình hoặc cách áp dụng để giảm nhiễu cho toàn nhóm.

### Bước 6: Chạy lại và đóng vòng phản hồi

Sau khi cập nhật mã, pipeline cần phân tích lại cùng phần thay đổi và chạy các kiểm thử liên quan. Chỉ đóng phát hiện khi có bằng chứng phù hợp, ví dụ:

- Rule không còn báo phát hiện hoặc kết quả được xác minh là false positive theo quy trình.
- Điều kiện Quality Gate đã đạt, hoặc ngoại lệ được ghi nhận đúng thẩm quyền.
- Kiểm thử liên quan tiếp tục đạt.
- Reviewer xác nhận thay đổi đáp ứng mục đích và không tạo vấn đề mới.

Việc sửa mã mà không chạy lại kiểm tra mới chỉ là hành động đã thực hiện, chưa phải bằng chứng rằng vấn đề đã được giải quyết.

## 3. Rút ngắn thời gian phản hồi mà vẫn giữ chất lượng

Thời gian từ lúc tạo thay đổi tới lúc nhận được phản hồi có ảnh hưởng trực tiếp tới khả năng xử lý. Khi kết quả đến quá muộn, người viết có thể đã chuyển sang công việc khác hoặc pull request đã tích lũy thêm nhiều thay đổi.

Có thể tổ chức phản hồi theo ba lớp:

| Lớp phản hồi | Thời điểm | Nội dung phù hợp |
|---|---|---|
| Cục bộ | Trong lúc viết hoặc trước commit | Formatter, lint nhanh, kiểm tra lỗi phổ biến |
| Pull request | Khi mở hoặc cập nhật pull request | Build, test, phân tích mã mới, cảnh báo có vị trí rõ ràng và Quality Gate |
| Nhánh chính/định kỳ | Sau merge hoặc theo lịch | Phân tích toàn bộ mã, xu hướng metrics, nợ kỹ thuật và thay đổi cấu hình |

Các kiểm tra chặn merge nên có thời gian chạy và mức độ ổn định phù hợp. Những phân tích nặng hoặc có phạm vi rộng có thể chạy ở lớp sau nếu chúng không cần thiết để đưa ra quyết định ngay trên pull request.

Để rút ngắn thời gian phản hồi, nhóm có thể:

- Chạy các bước độc lập song song khi hạ tầng cho phép.
- Chỉ phân tích lại phần cần thiết khi cache và cơ chế incremental analysis bảo đảm tính chính xác.
- Trả kết quả theo từng bước thay vì đợi toàn bộ pipeline mới hiển thị.
- Giữ thông báo gắn với commit mới nhất, tránh để người viết nhầm kết quả cũ là kết quả của lần sửa gần nhất.
- Theo dõi thời gian từ lúc phát hiện tới lúc có người nhận xử lý và thời gian tới khi xác minh hoàn tất.

Không nên rút ngắn pipeline bằng cách bỏ các kiểm tra bảo vệ quan trọng. Mục tiêu là loại bỏ thời gian chờ và thao tác không cần thiết, đồng thời giữ tín hiệu đáng tin cậy.

## 4. Dùng metrics để cải thiện vòng phản hồi

Các chỉ số coverage, duplication và complexity giúp nhóm nhận ra xu hướng, nhưng cần được diễn giải cùng bối cảnh.

| Chỉ số | Câu hỏi cần đặt ra | Hành động có thể thực hiện |
|---|---|---|
| Coverage | Phần mã mới quan trọng nào chưa được kiểm thử? Các test có xác minh kết quả và trường hợp biên không? | Bổ sung test cho nhánh nghiệp vụ, lỗi và trường hợp biên có rủi ro |
| Duplication | Đoạn lặp có cùng ý nghĩa nghiệp vụ và có thay đổi cùng nhau không? | Trích xuất logic dùng chung khi abstraction làm mã dễ hiểu và dễ sửa hơn |
| Complexity | Hàm hoặc module nào có quá nhiều nhánh, trách nhiệm hoặc đường đi? | Chia nhỏ hàm, làm rõ điều kiện hoặc tách trách nhiệm khi điều đó cải thiện khả năng đọc và kiểm thử |

Nên kết hợp hai góc nhìn:

- **Mã mới:** Dùng để phát hiện suy giảm do thay đổi hiện tại và tạo phản hồi gần với tác giả.
- **Toàn bộ mã nguồn:** Dùng để hiểu hiện trạng, nhận ra khu vực có nợ kỹ thuật và lập kế hoạch cải thiện theo từng giai đoạn.

Ví dụ, coverage toàn dự án có thể chưa cao do lịch sử của hệ thống, nhưng coverage của phần mã mới vẫn có thể được kiểm soát theo mục tiêu phù hợp. Điều kiện Quality Gate cần nói rõ phạm vi đo để tránh so sánh các con số không cùng cơ sở.

Một chỉ số tăng hoặc giảm không tự động chứng minh chất lượng đã tốt hơn. Coverage tăng nhưng test không có assertion hữu ích, duplication giảm do tạo abstraction khó hiểu, hoặc complexity giảm bằng cách chuyển logic sang nơi khác đều có thể làm số liệu đẹp lên mà chất lượng thực tế không cải thiện. Hãy đọc metrics cùng review, test và bằng chứng về hành vi của hệ thống.

## 5. Ví dụ: Xử lý Quality Gate thất bại trên pull request

Giả sử một lập trình viên thêm logic áp dụng mã giảm giá. CI chạy build và unit test thành công, nhưng Continuous Inspection báo coverage của mã mới thấp hơn điều kiện trong Quality Gate và phát hiện một nhánh xử lý có complexity cao.

Vòng phản hồi được thực hiện như sau:

1. Pipeline gắn kết quả với pull request, chỉ ra phần mã bị ảnh hưởng, chỉ số chưa đạt và rule liên quan.
2. Tác giả kiểm tra các nhánh nghiệp vụ, nhận ra trường hợp mã giảm giá hết hạn chưa có test, đồng thời xác định hàm đang trộn việc kiểm tra điều kiện với tính toán số tiền.
3. Tác giả bổ sung test cho trường hợp hết hạn và tách phần xử lý thành các hàm có trách nhiệm rõ hơn.
4. CI chạy lại build và test; Continuous Inspection phân tích lại commit mới.
5. Coverage của mã mới đạt điều kiện đã đặt, phát hiện complexity được giải quyết và Quality Gate chuyển sang trạng thái đạt.
6. Reviewer xem lại logic nghiệp vụ và kết quả kiểm thử trước khi pull request được hợp nhất.

Nếu phát hiện complexity không phù hợp với ngữ cảnh và là false positive, tác giả có thể cung cấp bằng chứng để người có trách nhiệm xem xét rule hoặc ngoại lệ. Kết quả cần được ghi lại để cùng tình huống đó không tạo ra tranh luận lặp lại ở các pull request sau.

Điểm quan trọng là vòng phản hồi kết thúc bằng một kết quả được xác minh và có thể truy nguyên về commit, người xử lý và điều kiện chất lượng.

## 6. Làm cho vòng phản hồi có thể lặp lại

Một vòng phản hồi chỉ nhất quán khi các lần chạy có cùng cơ sở đánh giá. Nhóm nên chuẩn hóa những yếu tố sau:

- **Phiên bản cấu hình:** Lưu hoặc quản lý phiên bản Quality Profile, Quality Gate, rule và tham số theo quy trình thay đổi cấu hình của nhóm.
- **Môi trường phân tích:** Giữ phiên bản công cụ, plugin và dependency cần thiết ổn định giữa các lần chạy.
- **Phạm vi đo:** Xác định rõ nhánh tham chiếu, cách tính mã mới, khoảng thời gian và cách xử lý file được loại trừ.
- **Liên kết kết quả:** Lưu kết quả theo commit hoặc pull request để người xem biết phân tích thuộc phiên bản nào.
- **Quy trình ngoại lệ:** Dùng cùng tiêu chí phê duyệt, phạm vi và thời hạn xem xét để các trường hợp tương tự được xử lý nhất quán.
- **Khả năng quan sát:** Theo dõi lỗi pipeline, thời gian chạy, cảnh báo lặp lại và thời gian xử lý để phát hiện vòng phản hồi đang chậm hoặc thiếu tin cậy.

Khi thay đổi profile hoặc gate, nhóm nên giải thích lý do, đánh giá ảnh hưởng và thông báo cách áp dụng. Một thay đổi cấu hình có thể khiến cùng một commit nhận kết quả khác nhau; vì vậy, cần giữ dấu vết về cấu hình được dùng cho mỗi lần phân tích khi công cụ hỗ trợ.

### Sơ đồ vòng phản hồi

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI và Continuous Inspection"]
    B --> C["Kết quả gắn với commit"]
    C --> D["Phân loại mức độ và phạm vi"]
    D --> E["Giao người chịu trách nhiệm"]
    E --> F{"Kết quả hợp lệ?"}
    F -->|Có| G["Sửa mã / bổ sung test"]
    F -->|Nghi false positive| H["Xác minh rule và bằng chứng"]
    H --> I{"Cần ngoại lệ?"}
    I -->|Có| J["Phê duyệt và ghi thời hạn"]
    I -->|Không| G
    G --> K["Chạy lại kiểm tra"]
    J --> K
    K --> L{"Đã đạt điều kiện?"}
    L -->|Chưa| D
    L -->|Đạt| M["Reviewer xác nhận và đóng vòng"]
    M --> N["Theo dõi xu hướng, cải thiện rule/gate"]
```

Sơ đồ mô tả chu trình chung. Trong thực tế, bước phân loại và giao trách nhiệm có thể được hỗ trợ bởi hệ thống quản lý pull request hoặc công cụ phân tích. Ngoại lệ chỉ được chấp nhận theo chính sách của dự án.

## 7. Theo dõi sức khỏe của chính vòng phản hồi

Ngoài metrics của mã nguồn, nhóm nên đo hiệu quả của quy trình phản hồi. Một số chỉ số vận hành hữu ích:

| Chỉ số quy trình | Ý nghĩa |
|---|---|
| Thời gian tới phản hồi đầu tiên | Khoảng thời gian từ khi tạo hoặc cập nhật pull request tới khi có kết quả kiểm tra hữu ích |
| Thời gian xử lý phát hiện | Khoảng thời gian từ lúc phát hiện được giao cho người phụ trách tới khi được xác minh và đóng |
| Tỷ lệ phát hiện bị xác nhận là false positive | Gợi ý mức độ phù hợp của rule và cấu hình với mã nguồn thực tế |
| Tỷ lệ Quality Gate thất bại theo nguyên nhân | Giúp nhận diện điều kiện thường xuyên bị vi phạm hoặc cấu hình gây nhiễu |
| Số phát hiện cũ còn tồn đọng | Cho thấy quy mô nợ kỹ thuật và khả năng nhóm dành thời gian xử lý |

Không nên dùng các chỉ số này để xếp hạng cá nhân hoặc tạo động lực đóng cảnh báo cho nhanh. Chúng phù hợp hơn để phát hiện điểm nghẽn của quy trình, cải thiện cấu hình và phân bổ thời gian kỹ thuật.

Nhóm có thể tổ chức buổi xem lại ngắn theo chu kỳ: chọn các cảnh báo lặp lại, các pull request bị chậm và các ngoại lệ sắp hết hạn; xác định nguyên nhân; thống nhất thay đổi cụ thể cho rule, gate hoặc cách phối hợp. Mỗi thay đổi cần có người phụ trách và thời điểm đánh giá lại để biết nó có cải thiện vòng phản hồi hay không.

## 8. Checklist cho một vòng phản hồi chất lượng mã

Trước khi coi quy trình đã sẵn sàng, nhóm có thể kiểm tra:

- [ ] Kiểm tra được kích hoạt đúng lúc trên commit, pull request hoặc nhánh chính.
- [ ] Kết quả chỉ rõ commit, rule, vị trí mã và điều kiện Quality Gate liên quan.
- [ ] Người nhận hiểu mức độ ảnh hưởng và hành động cần thực hiện.
- [ ] Có người chịu trách nhiệm cho việc sửa, review và duy trì cấu hình.
- [ ] False positive và ngoại lệ được xác minh, ghi lý do, phạm vi và thời hạn.
- [ ] Sau khi sửa, pipeline chạy lại và cung cấp bằng chứng xác nhận.
- [ ] Phạm vi đo metrics và cấu hình phân tích nhất quán giữa các lần chạy.
- [ ] Nhóm xem lại thời gian phản hồi, cảnh báo lặp lại và nợ kỹ thuật để cải thiện quy trình.

## Kết luận

Vòng phản hồi chất lượng mã hiệu quả bắt đầu từ một thay đổi có thể truy nguyên, tạo ra tín hiệu rõ ràng, được phân loại theo rủi ro và giao cho người chịu trách nhiệm. Việc sửa hoặc chấp nhận ngoại lệ phải có lý do; việc đóng phát hiện phải dựa trên kết quả phân tích và kiểm thử lại.

Khi nhóm giữ vòng phản hồi ngắn, minh bạch và nhất quán, Continuous Inspection trở thành một phần tự nhiên của commit, pull request và CI. Các cảnh báo giúp người viết cải thiện thay đổi hiện tại, còn dữ liệu về thời gian xử lý và xu hướng metrics giúp cả nhóm cải thiện chính cách kiểm tra chất lượng.

