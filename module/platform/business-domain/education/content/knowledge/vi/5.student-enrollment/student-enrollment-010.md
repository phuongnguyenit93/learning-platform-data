# Bảo lưu kết quả trúng tuyển theo chính sách từng trường

> **Trọng tâm:** Phân tích quyền nhập học được giữ lại từ một kết quả trúng tuyển cụ thể, từ lúc đề nghị bảo lưu đến khi tiếp nhận quay lại hoặc kết thúc quyền. **Nguyên tắc cốt lõi:** Mỗi quyết định phải truy được cơ sở đào tạo, phiên bản chính sách và phạm vi quyền; không đồng nhất hồ sơ được duyệt với đã nhập học hay đã có chỗ trong lớp học phần.

## Mục tiêu học tập

- Phân biệt kết quả trúng tuyển, xác nhận nhập học, hồ sơ bảo lưu, quyền bảo lưu và nhập học thực tế.
- Xác định phiên bản chính sách, thời hạn, minh chứng và thẩm quyền cần kiểm tra cho một yêu cầu.
- Mô hình hóa riêng vòng đời hồ sơ đề nghị và vòng đời quyền được cấp, kể cả xử lý lặp hoặc xung đột.
- Thiết kế bộ đầu ra quyết định và tiêu chí chấp nhận cho việc quay lại khóa sau.
- Kiểm chứng việc áp dụng chương trình của khóa nhập học thực tế mà không biến bảo lưu thành ưu tiên đăng ký lớp, miễn tiên quyết hoặc công nhận tín chỉ.

## 1. Mục tiêu và phạm vi nghiệp vụ

Bảo lưu kết quả trúng tuyển là việc cơ sở đào tạo cho phép người đã trúng tuyển sử dụng kết quả đó để nhập học ở một thời điểm sau, trong phạm vi và điều kiện ghi trong quyết định được duyệt. Quyền này phải được xác định từ chính sách áp dụng, không thể suy ra chỉ từ việc thí sinh có giấy báo trúng tuyển hoặc đã nộp tiền.

Bài học tập trung vào giai đoạn chuyển từ **trúng tuyển** sang **nhập học** trong nghiệp vụ quản lý đào tạo. Khi phân tích, cần làm rõ ba câu hỏi:

1. Kết quả trúng tuyển nào được bảo lưu, theo chính sách nào của cơ sở đào tạo nào?
2. Quyết định bảo lưu giữ lại quyền gì, đến khi nào và với những điều kiện nào?
3. Khi quay lại, người học phải hoàn thành những việc gì để được tiếp nhận vào khóa mới?

Sau bài học, người học có thể phân biệt bảo lưu trúng tuyển với bảo lưu học tập, mô hình hóa hồ sơ và trạng thái, xác định điều kiện xét duyệt và xây dựng các tình huống kiểm chứng quyền nhập học trở lại.

> Toàn bộ mã, thời hạn và quy tắc trong tình huống minh họa dưới đây là giả định học tập. Chúng không mô tả quy định hiện hành của một trường hoặc quy định pháp luật. Khi triển khai thực tế, phải đối chiếu văn bản có thẩm quyền và phiên bản chính sách của đúng cơ sở đào tạo; không lấy ví dụ này làm căn cứ giải quyết hồ sơ.

## 2. Những khái niệm phải tách riêng

| Khái niệm | Ý nghĩa cần quản lý | Không được tự suy ra |
|---|---|---|
| Kết quả trúng tuyển | Kết quả của một người trong một đợt, phương thức, ngành/chương trình và cơ sở đào tạo xác định | Người đó đã nhập học hoặc đã có quyền đăng ký học phần |
| Xác nhận nhập học | Hành vi xác nhận theo quy trình áp dụng cho đợt tuyển sinh | Đã hoàn thành mọi thủ tục nhập học; được bảo lưu trong mọi trường hợp |
| Hồ sơ yêu cầu bảo lưu | Đề nghị của người trúng tuyển cùng lý do, thời điểm xin quay lại và minh chứng | Đã được chấp thuận hoặc hạn nhập học gốc tự động dừng lại |
| Quyết định bảo lưu trúng tuyển | Văn bản/quyết định có thẩm quyền xác lập quyền được giữ lại và các điều kiện kèm theo | Quyền được kéo dài vô hạn hoặc được chuyển sang bất kỳ ngành nào |
| Nhập học | Quá trình xác minh và tiếp nhận người học vào chương trình, khóa áp dụng | Tự hoàn tất chỉ vì hồ sơ bảo lưu được duyệt |
| Bảo lưu học tập | Việc xử lý gián đoạn học tập của người đã là người học theo quy chế tương ứng | Có cùng hồ sơ, thẩm quyền và hệ quả với bảo lưu kết quả trúng tuyển |

Một cơ sở đào tạo có thể dùng tên gọi khác hoặc cấp mã sinh viên sớm. Vì vậy, không dùng sự tồn tại của mã sinh viên để kết luận người đó thuộc quy trình nào. Cần căn cứ vào mốc hoàn tất nhập học và trạng thái người học được định nghĩa trong chính sách.

### 2.1. Các đối tượng học vụ liên quan khi quay lại

Bảo lưu trúng tuyển không trực tiếp tạo hoạt động học tập. Khi người được bảo lưu thực sự nhập học, phải tiếp tục phân biệt:

- **Khóa tuyển sinh/khóa học:** nhóm người vào chương trình tại một đợt hoặc năm xác định, gắn với chương trình áp dụng cho khóa đó.
- **Kỳ học:** khoảng thời gian tổ chức hoạt động đào tạo.
- **Học phần:** đơn vị kiến thức trong chương trình, có mã, số tín chỉ và các điều kiện học tập.
- **Lớp học phần:** một lần tổ chức giảng dạy học phần trong một kỳ, với lịch và sức chứa cụ thể.
- **Lần đăng ký học phần:** giao dịch của người học đối với lớp học phần, có trạng thái và thời điểm riêng.
- **Lần thi:** một lần dự thi/đánh giá theo quy định; không phải một lần đăng ký học phần mới.

Người chuyển từ khóa K27 sang K28 do bảo lưu không mặc nhiên có lần đăng ký, lần thi hoặc kết quả học tập của K27. Nếu có kết quả học tập từ nơi khác, việc công nhận tín chỉ là một hồ sơ riêng theo chương trình K28 và chính sách công nhận áp dụng.

## 3. Xác định chính sách có thể áp dụng

Câu trả lời “trường cho bảo lưu một năm” chưa đủ để xây dựng quy trình. Cần xác định phạm vi và điều kiện cụ thể của văn bản.

| Nhóm quy tắc | Nội dung cần xác minh |
|---|---|
| Chủ thể và phạm vi | Cơ sở đào tạo, đơn vị/cơ sở trực thuộc, bậc học, hình thức đào tạo, ngành/chương trình, đợt và phương thức tuyển sinh |
| Trạng thái đầu vào | Chỉ cần trúng tuyển hay phải xác nhận nhập học; đã nhập học thì chuyển sang quy trình nào |
| Điều kiện và minh chứng | Những lý do nào được xem xét; giấy tờ nào cần có; ai xác minh; thông tin nào có thể bổ sung |
| Thời hạn | Hạn nộp, hạn hoàn thiện hồ sơ, thời gian bảo lưu, kỳ/đợt được quay lại, số lần gia hạn nếu có |
| Thẩm quyền | Người tiếp nhận, người thẩm định, người ký quyết định; phạm vi ủy quyền và xử lý ngoại lệ |
| Phạm vi quyền giữ lại | Giữ kết quả trúng tuyển nào; có ràng buộc ngành, hình thức học hoặc việc mở chương trình hay không |
| Quyền lợi tài chính | Khoản nào được hoàn, chuyển tiếp, khấu trừ; học bổng có được giữ không; học phí theo thời điểm nào |
| Quay lại | Thủ tục thông báo, kiểm tra điều kiện, tiếp nhận vào khóa nào và cách xử lý khi chương trình thay đổi |
| Kết thúc hoặc tranh chấp | Khi nào quyền hết hiệu lực; quyền rút yêu cầu, đề nghị xem xét lại; căn cứ thu hồi quyết định |

### 3.1. Phiên bản chính sách và thời điểm áp dụng

Một chính sách cần có ít nhất mã, phiên bản, cơ sở đào tạo ban hành, phạm vi áp dụng, thời điểm có hiệu lực, văn bản phê duyệt và quy tắc chuyển tiếp. Cũng cần chỉ rõ phiên bản được chọn theo **đợt tuyển sinh**, **ngày nộp**, **ngày ra quyết định** hay một căn cứ khác được văn bản quy định.

Hệ thống không được mặc định lấy “phiên bản mới nhất” cho mọi hồ sơ. Ví dụ, quyết định năm 2027 đã cho phép quay lại năm 2028 có thể chịu điều khoản chuyển tiếp riêng khi trường ban hành chính sách mới. BA cần yêu cầu đơn vị có thẩm quyền xác định:

- Quyền đã được quyết định theo phiên bản cũ có được giữ không?
- Thủ tục quay lại dùng phiên bản nào?
- Các yêu cầu mới áp dụng cho tất cả người quay lại hay chỉ hồ sơ mới?
- Nếu thay đổi ảnh hưởng quyền đã được duyệt, ai đánh giá và thông báo cách xử lý?

Lưu bản tham chiếu bất biến của quy tắc dùng để quyết định, thay vì chỉ liên kết tới một trang chính sách có thể bị sửa. Một ghi chú tự do như “theo quy định hiện hành” không đủ để giải thích kết quả sau này.

## 4. Sản phẩm mẫu: bảo lưu và tiếp nhận quay lại tại An Minh

### 4.1. Dữ kiện giả định

Cơ sở đào tạo **An Minh** có chương trình **Kỹ thuật phần mềm**, tuyển sinh khóa **K27** vào tháng 9/2027. Thí sinh **Mai** có kết quả **TT-2027-041**, đã xác nhận nhập học nhưng chưa hoàn tất nhập học. Hạn nhập học gốc là **25/08/2027**.

Chính sách giả định **AM-BLTT-2027.1** được xác định là phiên bản áp dụng cho đợt tuyển sinh này, với các điều kiện sau:

| Nội dung | Quy tắc của tình huống |
|---|---|
| Đối tượng | Người đã xác nhận nhập học, chưa hoàn tất nhập học của đợt tuyển sinh K27 thuộc phạm vi chính sách |
| Lý do được xem xét | Điều trị sức khỏe hoặc thực hiện nghĩa vụ bắt buộc, có minh chứng theo danh mục do trường ban hành |
| Hạn nộp yêu cầu | Đến hết ngày 20/08/2027 theo giờ địa phương của cơ sở đào tạo |
| Quyền khi đang chờ | Nộp hồ sơ không tự gia hạn hạn nhập học gốc; chỉ một quyết định tạm giữ riêng mới có tác dụng đó |
| Thời gian được duyệt | Một lần, quay lại đợt tháng 9/2028, không tự gia hạn |
| Chương trình quay lại | Cùng chương trình, với điều kiện chương trình có mở đợt tương ứng; áp dụng chương trình đào tạo cho K28 |
| Thủ tục quay lại | Thông báo nguyện vọng quay lại chậm nhất 15/07/2028; hoàn thiện hồ sơ theo yêu cầu chậm nhất 20/08/2028 |
| Suất K27 | Sau khi quyết định bảo lưu có hiệu lực, suất sử dụng cho nhập học K27 được giải phóng theo quy trình tuyển sinh |
| Năng lực tiếp nhận K28 | Quyền quay lại được ghi vào kế hoạch tiếp nhận K28; không trừ vào sức chứa của một lớp học phần K27 |
| Tài chính | Khoản thu trước được đối soát theo quyết định tài chính riêng; không mặc nhiên giữ mức học phí hoặc học bổng K27 |
| Không mở chương trình K28 | Chuyển người có thẩm quyền giải quyết quyền đã duyệt; không tự đổi ngành và không đánh dấu người học bỏ nhập học |

Ngày **10/08/2027**, Mai nộp yêu cầu với minh chứng điều trị đáp ứng danh mục của chính sách. Ngày **18/08/2027**, người có thẩm quyền ký quyết định **BL-2027-015**, cho phép Mai quay lại đợt tháng 9/2028 theo các điều kiện trên. Từ thời điểm quyết định có hiệu lực, hồ sơ nhập học K27 của Mai chuyển sang nhánh bảo lưu được duyệt, không tiếp tục bị xử lý như trường hợp không đến nhập học không có lý do.

### 4.2. Kết quả nghiệp vụ cần ghi nhận

Quyết định phải liên kết đúng kết quả TT-2027-041; không chỉ gắn với tên Mai. Nội dung cần thể hiện chương trình được bảo lưu, đợt quay lại, các mốc thực hiện, điều kiện mở chương trình và căn cứ AM-BLTT-2027.1.

Khi Mai quay lại đúng hạn, trường kiểm tra điều kiện tiếp nhận và thực hiện nhập học vào K28. Hệ thống giữ lịch sử trúng tuyển K27 để truy vết, đồng thời ghi nhận khóa nhập học thực tế K28. Không sửa toàn bộ lịch sử thành “trúng tuyển K28”, vì cách đó làm mất căn cứ của quyền quay lại.

### 4.3. Bộ đầu ra hoàn chỉnh của kịch bản thuận

Để khép kín kịch bản mẫu, giả định bổ sung: BL-2027-015 có hiệu lực ngay ngày ký; An Minh xác định mốc sử dụng quyền là **hoàn tất tiếp nhận nhập học K28**, không phải lúc gửi thông báo. Mai thông báo ngày 10/07/2028, hoàn thiện hồ sơ và được tiếp nhận ngày 18/08/2028; chương trình K28 có mở, các điều kiện trong quyết định đã được kiểm tra đạt. Đây là dữ kiện bổ sung của sản phẩm mẫu, không thay đổi quy tắc cho các ca độc lập ở phần thực hành.

| Đầu ra | Nội dung đã điền và điều kiện hoàn thành |
|---|---|
| Hồ sơ yêu cầu | Liên kết TT-2027-041, Mai, An Minh, Kỹ thuật phần mềm K27; nhận ngày 10/08/2027; căn cứ AM-BLTT-2027.1; minh chứng đã được kiểm tra; kết quả yêu cầu: ĐƯỢC_DUYỆT |
| Quyết định | BL-2027-015, ký và có hiệu lực 18/08/2027 bởi người có thẩm quyền theo chính sách; giữ quyền quay lại cùng chương trình đợt 9/2028; không tự gia hạn; lưu tham chiếu người ký thực tế trong hồ sơ, không dùng tên người tiếp nhận thay người ký |
| Quyền được cấp | Một quyền duy nhất liên kết BL-2027-015 và TT-2027-041; CÒN_HIỆU_LỰC từ 18/08/2027 đến khi được sử dụng hoặc có căn cứ kết thúc; hạn thông báo 15/07/2028, hạn hồ sơ 20/08/2028 |
| Tác động nhập học gốc | Không hoàn tất nhập học K27 từ TT-2027-041; ghi nhận giải phóng suất nhập học gốc một lần sau hiệu lực, kèm dấu vết quyết định; không tác động sức chứa lớp học phần |
| Hồ sơ quay lại | Thông báo 10/07/2028, kiểm tra chương trình mở và điều kiện đạt; hoàn tất tiếp nhận 18/08/2028 vào K28, áp dụng chương trình Kỹ thuật phần mềm của K28 |
| Kết thúc quyền | Quyền chuyển CÒN_HIỆU_LỰC → ĐÃ_SỬ_DỤNG ngày 18/08/2028, liên kết hồ sơ nhập học K28; hồ sơ yêu cầu vẫn ĐƯỢC_DUYỆT, kết quả gốc vẫn là trúng tuyển K27 |
| Tài chính và thông báo | Tài chính có nhiệm vụ đối soát riêng, chưa có chứng từ thì không ghi đã hoàn/chuyển tiền; thông báo cho Mai phạm vi quyền, hai hạn quay lại, chương trình áp dụng và kết quả tiếp nhận; không đưa chi tiết bệnh án vào thông báo chung |

Các tiêu chí chấp nhận dưới đây là hợp đồng kiểm chứng cho chính sản phẩm mẫu, không phải quy tắc của mọi trường:

| Mã | Given — điều kiện đã có | When — sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| SP-01 | TT-2027-041 chưa nhập học, hồ sơ hợp lệ theo AM-BLTT-2027.1 | BL-2027-015 có hiệu lực 18/08/2027 | Một quyền bảo lưu được kích hoạt; nhập học gốc không còn được hoàn tất theo luồng thông thường; tác động suất được ghi đúng một lần |
| SP-02 | Đã ghi nhận hiệu lực BL-2027-015 | Nhận lại cùng thông báo quyết định | Trả kết quả đã có hoặc ghi nhận trùng; không tạo quyền, giải phóng suất hay khấu trừ tiền lần thứ hai |
| SP-03 | Quyền còn hiệu lực; Mai thông báo 10/07/2028, hồ sơ hoàn thiện và chương trình mở | Hoàn tất tiếp nhận ngày 18/08/2028 | Ghi khóa thực tế K28 và chương trình K28; quyền ĐÃ_SỬ_DỤNG; không tạo lần đăng ký hoặc lần thi từ quyết định bảo lưu |
| SP-04 | Mai thông báo đúng hạn nhưng chương trình K28 không mở | Bộ phận tiếp nhận kiểm tra điều kiện quay lại | Chuyển cấp có thẩm quyền giải quyết quyền đã cấp; chưa ghi ĐÃ_SỬ_DỤNG, không ghi Mai tự bỏ nhập học, không tự đổi ngành |

### 4.4. Vì sao chọn cách thiết kế này?

1. **Liên kết tới kết quả gốc thay vì chỉ tới người:** Một người có thể có nhiều kết quả tuyển sinh; dùng TT-2027-041 tránh bảo lưu nhầm kết quả của ngành khác và giữ nguyên lịch sử K27.
2. **Tách quyết định, quyền và tiếp nhận:** Quyết định đã duyệt là sự kiện lịch sử; quyền có thể còn hiệu lực hoặc đã sử dụng. Nhờ tách riêng, việc Mai quay lại không làm mất lịch sử duyệt và việc gửi thông báo không tiêu thụ quyền sớm.
3. **Gắn chương trình K28 với tiếp nhận thực tế:** Bảo lưu giữ quyền nhập học, không đóng băng chương trình K27. Cách này buộc các bước công nhận tín chỉ và kiểm tra tiên quyết dùng đúng chương trình khi học.
4. **Tách kết quả quyết định khỏi tác vụ phụ:** Đối soát hoặc gửi thông báo có thể chậm; theo dõi riêng giúp xử lý lại mà không nhân đôi quyền hoặc nói sai về tiền. Nhánh không mở chương trình được chuyển xử lý quyền đã cấp thay vì quy lỗi cho Mai.

## 5. Luồng nghiệp vụ từ đề nghị đến kết thúc

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu gắn kết quả trúng tuyển"] --> B["Chọn chính sách và kiểm tra trạng thái nhập học"]
    B --> C{"Đúng quy trình và đủ hồ sơ?"}
    C -->|Thiếu minh chứng| D["Yêu cầu bổ sung theo hạn được phép"]
    D --> B
    C -->|Đã nhập học| E["Phân loại sang quy trình học tập phù hợp"]
    C -->|Đủ điều kiện thẩm định| F["Thẩm định và quyết định có thẩm quyền"]
    F -->|Không duyệt| G["Thông báo lý do và quyền xem xét lại"]
    F -->|Duyệt có hiệu lực| H["Kích hoạt quyền và đồng bộ hệ quả một lần"]
    H --> I["Kiểm tra yêu cầu quay lại cùng chương trình và hạn"]
    I --> J{"Đủ điều kiện tiếp nhận?"}
    J -->|Đạt| K["Tiếp nhận khóa thực tế và ghi sử dụng quyền"]
    J -->|Trường không mở chương trình| L["Chuyển thẩm quyền giải quyết quyền đã cấp"]
    J -->|Vướng điều kiện khác| M["Xử lý theo căn cứ và thông báo kết quả"]
```

Sơ đồ mô tả nhánh xử lý nghiệp vụ, không mặc định mọi nhánh đều được phép kéo dài hạn. Kết quả ở nhánh M có thể là bổ sung, điều chỉnh hoặc kết thúc quyền tùy căn cứ; phải kiểm tra lại trạng thái nhập học gốc trước lúc ghi quyết định để tránh xung đột.

### Bước 1. Xác định đúng kết quả và quy trình

Bộ phận tiếp nhận tìm đúng kết quả trúng tuyển, xác minh danh tính và trạng thái nhập học. Nếu người nộp đã hoàn tất nhập học, hồ sơ phải được phân loại theo quy trình gián đoạn học tập phù hợp, không dùng thao tác đổi trạng thái để ép vào bảo lưu trúng tuyển.

Một người có nhiều kết quả trúng tuyển phải chọn rõ kết quả cần xử lý. Không để yêu cầu bảo lưu của ngành A tự tác động đến kết quả ngành B.

### Bước 2. Tiếp nhận và kiểm tra hồ sơ

Ghi thời điểm nhận, phiên bản chính sách, kỳ xin quay lại và danh sách minh chứng. Phân biệt “đã gửi”, “đã tiếp nhận” và “đủ điều kiện thẩm định”. Nếu cần bổ sung, thông báo rõ mục còn thiếu và hạn bổ sung.

Phải làm rõ ý nghĩa của “nộp đúng hạn”: chỉ cần gửi yêu cầu trước hạn hay phải có bộ hồ sơ đầy đủ? Đối với việc bổ sung sau hạn, không tự coi ngày gửi đầu tiên là đủ để giữ quyền nếu chính sách chưa quy định.

### Bước 3. Thẩm định và quyết định

Người thẩm định kiểm tra lý do, minh chứng, thời hạn, số lần đã sử dụng và phạm vi chương trình. Kết quả có thể là đề xuất duyệt, từ chối hoặc chuyển xử lý ngoại lệ trong phạm vi thẩm quyền đã được quy định.

Quyết định duyệt/từ chối cần có người ký, thời điểm hiệu lực, căn cứ và lý do. Trường hợp chưa có quy tắc phù hợp phải chuyển cấp có thẩm quyền; nhân viên tiếp nhận không tự thêm ngoại lệ vì hệ thống cho phép sửa ngày.

### Bước 4. Đồng bộ các hệ quả của quyết định

Khi quyết định có hiệu lực, cập nhật quyền nhập học gốc, kế hoạch tiếp nhận đợt sau và các nhiệm vụ tài chính cần đối soát. Những hệ quả này có liên quan nhưng không nhất thiết hoàn thành cùng lúc.

Ví dụ, quyền bảo lưu đã có hiệu lực nhưng khoản thu trước chưa được đối soát. Cần hiển thị “bảo lưu được duyệt, tài chính đang đối soát”, không hiển thị “đã hoàn tiền” hoặc coi toàn bộ quyết định thất bại.

### Bước 5. Theo dõi và tiếp nhận quay lại

Đến giai đoạn quay lại, kiểm tra hồ sơ thông báo, thời hạn, tình trạng quyết định, việc mở chương trình và các điều kiện ghi trong quyết định. Sau đó tạo hoặc tiếp tục hồ sơ nhập học cho đợt được duyệt.

Chỉ đánh dấu quyền bảo lưu **đã sử dụng** khi đạt mốc tiếp nhận được chính sách quy định. Một thao tác bấm “đăng ký quay lại” chưa chắc đã là mốc đó. Hệ thống phải chặn việc sử dụng cùng quyền hai lần.

### Bước 6. Xử lý kết thúc và đề nghị xem xét lại

Quyền có thể kết thúc do đã sử dụng, người có quyền chủ động từ bỏ, hết hạn hoặc bị thu hồi theo căn cứ cụ thể. Không gộp các kết quả này thành “hủy”. Trường hợp chưa rõ nguyên nhân, thiếu thông báo hoặc có hồ sơ xem xét lại đang được xử lý phải đi đúng quy trình, không tự suy ra hết quyền.

## 6. Mô hình trạng thái: hồ sơ khác với quyền được cấp

### 6.1. Trạng thái yêu cầu

```text
NHÁP → ĐÃ_NỘP → ĐANG_THẨM_ĐỊNH → ĐƯỢC_DUYỆT
                     │                hoặc TỪ_CHỐI
                     ↓
               CHỜ_BỔ_SUNG → ĐANG_THẨM_ĐỊNH

ĐÃ_NỘP / CHỜ_BỔ_SUNG / ĐANG_THẨM_ĐỊNH
  → ĐÃ_RÚT, nếu chính sách cho phép rút ở trạng thái đó
```

Hồ sơ **được duyệt** là kết quả xét yêu cầu. Nếu người được duyệt sau đó không quay lại, hồ sơ này vẫn từng được duyệt. Không đổi lịch sử xét duyệt thành “từ chối” để thể hiện việc quyền đã hết hạn.

### 6.2. Vòng đời quyền bảo lưu

```text
CHƯA_CÓ_HIỆU_LỰC → CÒN_HIỆU_LỰC → ĐÃ_SỬ_DỤNG
                              ├→ HẾT_HẠN
                              ├→ ĐÃ_TỪ_BỎ
                              └→ BỊ_THU_HỒI
```

Nếu quyết định có hiệu lực ngay, không cần duy trì trạng thái chưa có hiệu lực. Nếu có tạm dừng hiệu lực hoặc gia hạn, chỉ thêm nhánh khi chính sách thực sự cho phép và xác định rõ căn cứ.

Yêu cầu quay lại có thể có trạng thái thẩm định riêng trong khi quyền bảo lưu vẫn còn hiệu lực. Nếu trường chưa xác nhận mở chương trình, đây là nhiệm vụ xử lý của cơ sở đào tạo; không gán lỗi không quay lại cho người học.

### 6.3. Quy tắc nhất quán quan trọng

- Một kết quả trúng tuyển không được đồng thời hoàn tất nhập học gốc và kích hoạt quyền bảo lưu cho cùng kết quả, trừ quy trình điều chỉnh có thẩm quyền được định nghĩa riêng.
- Duyệt lại cùng một quyết định hoặc nhận lại cùng một thông báo không được giải phóng suất hai lần, tạo hai quyền hoặc khấu trừ tiền hai lần.
- Mọi chuyển trạng thái làm mất quyền cần có căn cứ, thời điểm và người hoặc quy trình có thẩm quyền thực hiện.
- Chỉnh sửa sai sót phải tạo dấu vết điều chỉnh; không xóa quyết định cũ để viết lại lịch sử.

## 7. Dữ liệu và trách nhiệm giữa các bộ phận

| Nhóm hồ sơ | Dữ liệu cần có |
|---|---|
| Kết quả trúng tuyển gốc | Mã kết quả, người trúng tuyển, cơ sở đào tạo, đợt/phương thức tuyển sinh, chương trình, trạng thái xác nhận và nhập học |
| Yêu cầu bảo lưu | Mã yêu cầu, kết quả gốc, thời điểm nộp, lý do, kỳ đề nghị quay lại, minh chứng, lịch sử bổ sung/rút |
| Căn cứ chính sách | Mã và phiên bản, phạm vi, thời điểm hiệu lực, quy tắc lựa chọn phiên bản, căn cứ ngoại lệ nếu có |
| Quyết định | Số quyết định, người ký, hiệu lực, quyền được cấp, đợt quay lại, điều kiện, hạn và căn cứ thu hồi/kết thúc |
| Hồ sơ quay lại | Thời điểm thông báo, hồ sơ cần bổ sung, đợt nhập học thực tế, khóa và chương trình áp dụng, kết quả tiếp nhận |
| Tài chính | Tham chiếu khoản thu, kết quả đối soát, số được hoàn/chuyển/khấu trừ, chứng từ; không lưu trạng thái suy đoán |
| Dấu vết xử lý | Ai làm gì, lúc nào, từ trạng thái nào sang trạng thái nào, lý do, phiên bản quyết định/thông báo |

Tuyển sinh quản lý căn cứ trúng tuyển và quyền nhập học; bộ phận học vụ xác nhận khóa, chương trình và điều kiện tiếp nhận; tài chính quản lý khoản thu và đối soát. Người ký quyết định chịu trách nhiệm phê duyệt trong thẩm quyền. BA cần xác định một đầu mối điều phối để tránh hồ sơ bị chờ qua lại không có người chịu trách nhiệm.

Minh chứng sức khỏe có thể chứa thông tin nhạy cảm. Chỉ thu thập phần cần cho điều kiện xét duyệt, phân quyền người được xem và quy định thời hạn lưu. Danh sách theo dõi chung nên hiển thị kết quả kiểm tra minh chứng, không hiển thị chi tiết bệnh án. Thông báo trạng thái cũng không nên đưa lý do sức khỏe vào tiêu đề hoặc nội dung gửi tới người không có quyền biết.

## 8. Những điểm dễ nhầm khi quay lại khóa sau

### 8.1. Giữ kết quả trúng tuyển không đồng nghĩa giữ nguyên chương trình

Trong tình huống An Minh, quyền nhập học có nguồn gốc K27 nhưng chương trình áp dụng là K28. Nếu K28 đổi cấu trúc học phần, trường phải dùng chương trình K28 để kiểm tra điều kiện tiên quyết và kế hoạch học tập. Quyết định bảo lưu không tạo quyền bỏ qua học phần mới.

Nếu Mai đề nghị công nhận một học phần đã học ở nơi khác, phải có quyết định công nhận theo chính sách tương ứng và ghi rõ học phần/tín chỉ được công nhận trong chương trình K28. Chỉ sau khi kết quả này có hiệu lực mới dùng nó để kiểm tra điều kiện tiên quyết. Không tự đánh dấu “đã học ở K27” và không biến tín chỉ công nhận thành một lần thi do trường tổ chức.

### 8.2. Giữ quyền nhập học không đồng nghĩa giữ chỗ ở mọi lớp học phần

Mai đã nhập học K28 vẫn phải đăng ký vào lớp học phần của kỳ tương ứng. Khi hai người tranh suất cuối của một lớp, việc cấp suất phải theo quy tắc đăng ký và được xử lý nhất quán; quyết định bảo lưu trúng tuyển không tự cấp ưu tiên.

Nếu lớp đã đủ chỗ, Mai có thể vào danh sách chờ theo chính sách đăng ký. Hệ thống không được tự vượt sức chứa vì xem Mai là “đã có suất từ năm trước”. Tương tự, việc bảo lưu không miễn kiểm tra trùng lịch, không tạo quyền học lại hay lần thi bổ sung, và không thay thế quy trình phúc khảo điểm.

### 8.3. Giữ kết quả không đồng nghĩa giữ nguyên chi phí

Cần tách ba vấn đề: hiệu lực quyền bảo lưu, điều kiện hoàn tất thủ tục tài chính và việc xử lý khoản đã nộp. Nếu chính sách yêu cầu nghĩa vụ tài chính trước khi tiếp nhận quay lại, phải có quy tắc rõ. Không tự thêm điều kiện này chỉ vì tài chính chưa trả lời đối soát.

Học phí, học bổng, phí đã thu và khoản ứng trước có thể có căn cứ khác nhau. Quyết định bảo lưu cần dẫn chiếu đúng chính sách liên quan; câu “bảo lưu toàn bộ quyền lợi” quá mơ hồ nếu chưa xác định từng quyền lợi.

## 9. Tình huống ngoại lệ cần thiết kế trước

| Tình huống | Cách phân tích và kết quả mong muốn |
|---|---|
| Hồ sơ gửi trước hạn nhưng thiếu minh chứng | Áp dụng đúng quy tắc hồ sơ đúng hạn và bổ sung; không tự duyệt hoặc tự từ chối chỉ dựa vào ngày gửi |
| Yêu cầu còn chờ đến hạn nhập học gốc | Xác định có quyết định tạm giữ hay không, cơ chế cảnh báo và đầu mối giải quyết; không hứa rằng nộp yêu cầu đã dừng hạn |
| Nhân viên nhập học và người duyệt bảo lưu thao tác đồng thời | Kiểm tra lại trạng thái tại thời điểm ghi nhận; chỉ một nhánh được hoàn tất, nhánh còn lại nhận xung đột để xử lý |
| Người học xin quay lại sớm hơn quyết định | Tiếp nhận yêu cầu điều chỉnh nếu được phép; không sửa trực tiếp kỳ quay lại trên quyết định đã ký |
| Người học xin gia hạn thêm | Kiểm tra giới hạn, căn cứ và thẩm quyền; không đổi ngày hết hạn bằng thao tác hỗ trợ kỹ thuật |
| Chính sách mới xuất hiện trước ngày quay lại | Áp dụng điều khoản chuyển tiếp đã được xác định, giữ căn cứ phiên bản cũ và mới |
| Chương trình không mở ở đợt được duyệt | Chuyển hồ sơ giải quyết quyền đã cấp, ghi nguyên nhân từ phía trường; phương án đổi chương trình cần được thông báo và chấp thuận phù hợp |
| Yêu cầu đổi ngành hoặc hình thức học | Tách thành yêu cầu thay đổi phạm vi; không coi quyền bảo lưu ngành gốc là chấp thuận chuyển ngành |
| Người học đề nghị xem xét lại việc từ chối | Gắn hồ sơ xem xét lại với quyết định bị đề nghị xem xét, lưu thời hạn và kết quả; không xóa lý do từ chối ban đầu |
| Minh chứng sau đó bị phát hiện không hợp lệ | Chuyển quy trình xác minh và quyết định có thẩm quyền; không để người tiếp nhận tùy ý thu hồi quyền |
| Đã duyệt nhưng gửi thông báo thất bại | Giữ trạng thái quyết định đúng thực tế, ghi lỗi thông báo và xử lý gửi lại; không coi gửi lỗi là từ chối hồ sơ |

## 10. Kiểm chứng yêu cầu bằng các ca chấp nhận

Các ca sau kiểm tra tính đúng của nghiệp vụ, không chỉ việc màn hình có lưu được dữ liệu.

| Mã | Điều kiện và sự kiện | Kết quả phải kiểm tra |
|---|---|---|
| BL-01 | Mai nộp 10/08/2027, chưa nhập học, minh chứng hợp lệ; quyết định ký 18/08 | Tạo một quyền cho TT-2027-041 theo AM-BLTT-2027.1; không tạo kết quả học tập |
| BL-02 | Một người đã hoàn tất nhập học gửi yêu cầu theo chính sách minh họa | Không duyệt theo luồng bảo lưu trúng tuyển; hướng sang quy trình phù hợp và giữ dấu vết phân loại |
| BL-03 | Quyết định BL-2027-015 được xử lý lặp lại | Vẫn một quyền, một lần xử lý suất K27; không nhân đôi nghĩa vụ tài chính |
| BL-04 | Trong khi thẩm định, nhập học gốc vừa hoàn tất | Không ghi chồng thành hai kết quả; chuyển xử lý xung đột theo thẩm quyền |
| BL-05 | Mai quay lại đúng hạn, chương trình mở, mọi điều kiện được đáp ứng | Tiếp nhận K28 và ghi nhận sử dụng quyền đúng mốc; vẫn giữ kết quả trúng tuyển K27 |
| BL-06 | Chính sách phiên bản mới đã có, quyết định cũ vẫn thuộc điều khoản chuyển tiếp | Chọn đúng căn cứ chuyển tiếp; không tính lại bằng bộ quy tắc mới nhất một cách tự động |
| BL-07 | Chương trình K28 không mở dù Mai thông báo đúng hạn | Ghi nhiệm vụ xử lý của trường; không đánh dấu Mai bỏ nhập học hoặc tự đổi ngành |
| BL-08 | Mai chưa có kết quả công nhận tín chỉ nhưng đăng ký lớp có tiên quyết | Dùng dữ liệu học tập có hiệu lực theo chương trình K28; bảo lưu không thay cho điều kiện tiên quyết |
| BL-09 | Mai và người khác đăng ký vào suất cuối của một lớp học phần | Xử lý theo quy tắc sức chứa, ưu tiên và danh sách chờ của lớp; không dùng suất tuyển sinh K27 để vượt chỉ tiêu lớp |
| BL-10 | Tài chính đang đối soát, chưa có xác nhận hoàn tiền | Hiển thị trạng thái thực tế; không báo đã hoàn tiền và không tự thu hồi quyền |
| BL-11 | Người học được tiếp nhận quay lại rồi gửi lại yêu cầu sử dụng quyền | Không tạo lần nhập học thứ hai từ cùng quyền; trả lại kết quả đã ghi nhận hoặc chuyển xử lý trùng |

Với mốc hạn, phải kiểm tra thời điểm ngay trước, đúng tại và ngay sau hạn theo múi giờ của trường; trường hợp đúng hạn nhưng hệ thống ngừng hoạt động phải theo cơ chế tiếp nhận sự cố được phê duyệt. Không dùng giờ trên máy cá nhân của người xử lý làm căn cứ mặc định.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Có giấy báo hoặc mã sinh viên thì ghi “đã bảo lưu” | Dùng dấu hiệu hành chính thay quyết định; có thể tạo quyền chưa được duyệt | Sai: mã sinh viên → quyền có hiệu lực. Đúng: kiểm tra mốc nhập học và quyết định có thẩm quyền, chỉ kích hoạt đúng thời điểm hiệu lực |
| Nộp yêu cầu là tự dừng hạn nhập học gốc | Nhầm hồ sơ đang xét với quyền đã cấp; người trúng tuyển có thể lỡ hạn | Hiển thị hạn gốc và trạng thái đang xét riêng; chỉ thay hạn khi có quyết định tạm giữ hoặc căn cứ được chính sách cho phép |
| Áp AM-BLTT-2028.1 cho mọi hồ sơ quay lại năm 2028 | Chọn bản mới nhất theo ngày thao tác, bỏ mất điều khoản chuyển tiếp | Ghi căn cứ lựa chọn phiên bản cho BL-2027-015; nếu chưa xác định chuyển tiếp thì chuyển thẩm quyền, không tự tước quyền bằng bản mới |
| Ghi đè “trúng tuyển K27” thành “trúng tuyển K28” | Gộp kết quả gốc và khóa nhập học thực tế, mất nguồn gốc quyền quay lại | Giữ TT-2027-041 thuộc K27; thêm hồ sơ tiếp nhận K28 có liên kết tới quyết định và quyền đã dùng |
| Duyệt lại quyết định là giải phóng suất hoặc chuyển tiền lại | Thiếu nhận diện tác động đã thực hiện, làm sai kế hoạch tiếp nhận và đối soát | Nhận diện duy nhất quyết định cùng loại tác động; nhận lại cùng sự kiện phải trả kết quả cũ, không thực hiện thêm tác động |
| Giữ suất tuyển sinh nghĩa là phải nhận vào lớp học phần đã đầy | Nhầm năng lực tiếp nhận khóa với sức chứa lớp; dẫn tới vượt chỗ hoặc bỏ kiểm tra lịch | Sau nhập học, tạo lần đăng ký theo chính sách lớp/kỳ riêng; kiểm tra tiên quyết, trùng lịch, sức chứa và danh sách chờ như các người học thuộc diện tương ứng |
| Tài chính chưa đối soát thì ghi toàn bộ bảo lưu “thất bại” | Gộp trạng thái tài chính với hiệu lực quyết định, thông báo sai quyền của người học | Hiển thị hai trạng thái; chỉ ghi hoàn/chuyển tiền khi có xác nhận tương ứng và chỉ kết thúc quyền khi có căn cứ hợp lệ |

## Bài thực hành

### Đề bài

Dùng đúng tình huống An Minh và AM-BLTT-2027.1 ở mục 4. Các trường hợp dưới đây độc lập, không cộng dồn tác động:

1. Ngày 17/08/2027, Mai rút hồ sơ bảo lưu trước khi có quyết định. Đến ngày 25/08/2027, Mai có tự động được xem là đã nhập học không?
2. Mai đã có quyết định BL-2027-015. Ngày 10/07/2028, Mai thông báo quay lại. Trường xác nhận K28 vẫn mở, nhưng lớp học phần mà Mai muốn đăng ký sau nhập học đã đủ chỗ. Quyết định bảo lưu có buộc lớp nhận thêm Mai không?
3. Mai thông báo quay lại đúng hạn, nhưng trường thông báo không mở chương trình K28. Nhân viên đề nghị tự đổi hồ sơ của Mai sang ngành khác. Cần xử lý điều gì trước khi cập nhật?
4. Trường ban hành AM-BLTT-2028.1, nhưng chưa cấu hình hoặc xác định điều khoản chuyển tiếp cho BL-2027-015. Hệ thống có được tự từ chối Mai bằng phiên bản mới không?
5. Khi tiếp nhận K28, Mai đưa bảng điểm từ cơ sở khác và đề nghị miễn một học phần tiên quyết. Cần những quyết định và liên kết dữ liệu nào trước khi cho đăng ký học phần tiếp theo?

Hãy lập bảng cho từng ca gồm: đối tượng bị tác động, chính sách cần kiểm tra, trạng thái trước/sau, người có thẩm quyền và thông tin phải thông báo cho người học.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho 5 bài thực hành</summary>

1. Rút yêu cầu không tạo kết quả nhập học. Phải kiểm tra đã có quyết định hay chưa và trạng thái nhập học gốc; nếu chưa có quyết định, hạn nhập học gốc vẫn áp dụng theo tình huống. Không ghi “đã nhập học” chỉ vì hồ sơ bảo lưu đã đóng.
2. Không. Quyền quay lại được giải quyết ở cấp tiếp nhận vào khóa/chương trình. Đăng ký lớp học phần phải theo sức chứa, lịch học, điều kiện tiên quyết và danh sách chờ của kỳ đó.
3. Ghi nhận việc trường không mở chương trình, chuyển cấp có thẩm quyền giải quyết quyền đã duyệt, làm rõ phương án và sự chấp thuận của người học khi thay đổi chương trình. Không tự coi đây là bỏ nhập học hay sửa đè chương trình trên quyết định cũ.
4. Không được chọn phiên bản mới chỉ vì ngày ban hành gần hơn. Cần xác định căn cứ chuyển tiếp có thẩm quyền trước khi quyết định; giữ hồ sơ ở trạng thái chờ giải quyết phù hợp, không tự tước quyền đã được duyệt.
5. Cần hồ sơ và quyết định công nhận tín chỉ theo chương trình K28, ánh xạ tới học phần được công nhận và thời điểm hiệu lực. Chỉ dùng kết quả công nhận có hiệu lực để kiểm tra tiên quyết; bảng điểm gửi kèm hoặc quyết định bảo lưu chưa đủ.

Đối chiếu các cột đầu ra của từng bài (không tự bổ sung thẩm quyền chưa có trong chính sách):

| Bài | Đối tượng, trạng thái trước → sau | Căn cứ và người xử lý | Thông tin cần thông báo |
|---|---|---|---|
| 1 | Yêu cầu đang xét → ĐÃ_RÚT nếu được phép; nhập học gốc chưa hoàn tất → vẫn chưa hoàn tất | Kiểm tra điều khoản rút của AM-BLTT-2027.1; người được giao tiếp nhận rút xử lý trong thẩm quyền. Nếu điều khoản chưa rõ, chuyển xác minh, không tự đóng hồ sơ | Xác nhận việc rút nếu hợp lệ; nhắc hạn nhập học gốc 25/08/2027 vẫn còn áp dụng, không khẳng định Mai đã nhập học |
| 2 | Quyền CÒN_HIỆU_LỰC → ĐÃ_SỬ_DỤNG chỉ tại mốc tiếp nhận; lớp đủ chỗ vẫn không tăng sức chứa | Bộ phận tiếp nhận theo quyết định bảo lưu; đăng ký lớp theo chương trình K28 và chính sách đăng ký của kỳ, do đơn vị quản lý đăng ký xử lý | Quyền quay lại không bị đồng nhất với suất lớp; thông báo lựa chọn lớp khác hoặc danh sách chờ nếu chính sách cho phép, không hứa chắc có chỗ |
| 3 | Hồ sơ quay lại → chờ giải quyết việc không mở chương trình; chưa ghi sử dụng quyền hoặc tự bỏ nhập học | Nhánh “Không mở chương trình K28” của AM-BLTT-2027.1; chuyển người có thẩm quyền giải quyết quyền đã duyệt | Lý do từ phía trường, đầu mối xử lý và phương án cần người học chấp thuận; không gửi thông báo đã chuyển ngành khi chưa được giải quyết |
| 4 | Hồ sơ quay lại → chờ làm rõ chuyển tiếp; không tự chuyển quyền sang bị thu hồi/hết hạn | Người có thẩm quyền xác định quan hệ AM-BLTT-2027.1 và AM-BLTT-2028.1; lưu cả căn cứ cũ và kết luận chuyển tiếp | Hồ sơ đang được xác định căn cứ áp dụng, chưa có quyết định từ chối; thông báo nghĩa vụ và hạn chỉ sau khi đã xác minh, không tự hứa gia hạn |
| 5 | Đề nghị công nhận chưa duyệt → được duyệt/từ chối theo thẩm quyền; kết quả chưa hiệu lực không được tính đạt tiên quyết | Quy chế công nhận của An Minh áp dụng K28; đơn vị chuyên môn thẩm định, người có thẩm quyền ban hành quyết định, ánh xạ kết quả tới học phần K28 | Kết quả công nhận, thời điểm được dùng để kiểm tra tiên quyết và điều kiện đăng ký còn lại; không tạo lần thi giả từ bảng điểm ngoài trường |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã sinh viên chưa đủ để phân loại một người vào quy trình bảo lưu học tập thay vì bảo lưu trúng tuyển?
2. Hồ sơ đề nghị đã được duyệt nhưng quyền đã hết hạn: cần giữ những trạng thái nào để không viết sai lịch sử?
3. Vì sao cần lưu bản tham chiếu bất biến của phiên bản chính sách thay vì chỉ một liên kết “quy định hiện hành”?
4. Một quyết định bảo lưu có hiệu lực nhưng gửi thông báo thất bại: quyền có tự trở thành bị từ chối không, và phải xử lý gì?
5. Kết quả học phần ở cơ sở khác đã được công nhận cho K28 có đồng nghĩa với một lần đăng ký lớp hoặc một lần thi do An Minh tổ chức không?
6. Khi hai người tranh suất cuối của lớp, bảo lưu kết quả trúng tuyển có tự tạo ưu tiên, miễn trùng lịch hoặc miễn điều kiện tiên quyết không?

<details>
<summary>Mở đáp án cho 6 câu hỏi tự kiểm tra</summary>

1. Không đủ, vì cơ sở đào tạo có thể cấp mã sớm trước khi hoàn tất nhập học. Phải kiểm tra mốc tiếp nhận và trạng thái người học theo chính sách của chính trường đó mới chọn đúng quy trình và thẩm quyền.
2. Hồ sơ giữ ĐƯỢC_DUYỆT, quyền ghi HẾT_HẠN nếu đã xác định đủ căn cứ và không có điều chỉnh hợp lệ. Hai trạng thái mô tả hai đối tượng khác nhau; đổi hồ sơ sang TỪ_CHỐI sẽ làm mất sự kiện từng cấp quyền.
3. Nội dung tại liên kết có thể thay đổi, khiến không giải thích được quyết định đã ký. Bản tham chiếu gắn phiên bản, phạm vi và quy tắc lựa chọn giúp tái kiểm tra hồ sơ, kể cả khi năm sau có chính sách mới.
4. Không. Hiệu lực do quyết định và căn cứ áp dụng xác lập, không phải do hệ thống gửi tin thành công. Ghi lỗi gửi, phân công gửi lại và lưu dấu vết; nếu chính sách có mốc hạn tính từ việc được thông báo thì phải xử lý mốc đó theo đúng quy định, không suy đoán đã nhận.
5. Không. Công nhận tạo kết quả được sử dụng trong chương trình theo quyết định tương ứng; không chứng minh An Minh đã tổ chức dạy hoặc thi cho người đó. Lần đăng ký và lần thi có định danh, trạng thái riêng; học lại hay phúc khảo nếu phát sinh cũng theo quy trình riêng, không sửa quyết định bảo lưu để thay thế.
6. Không. Quyền tiếp nhận vào khóa và quyền đăng ký vào một lớp học phần có phạm vi khác nhau. Chỉ một người được nhận suất cuối theo chính sách đăng ký có hiệu lực; người còn lại vào danh sách chờ hoặc nhận kết quả không còn chỗ theo quy định. Tiên quyết và trùng lịch vẫn phải được kiểm chứng trên chương trình K28.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu chỉ rõ kết quả trúng tuyển, cơ sở đào tạo, chương trình và trạng thái nhập học gốc đã kiểm tra.
- [ ] Phiên bản chính sách có phạm vi, hiệu lực, căn cứ lựa chọn và bản tham chiếu không bị ghi đè khi có bản mới.
- [ ] Các hạn nộp, bổ sung, thông báo quay lại và hoàn thiện hồ sơ có mốc thời gian, múi giờ và cách xử lý đúng tại hạn.
- [ ] Không tự dừng hạn nhập học gốc khi mới nhận đề nghị; quyết định tạm giữ nếu có được quản lý riêng.
- [ ] Người thẩm định, người ký, hiệu lực và điều kiện của quyết định được kiểm chứng trong đúng thẩm quyền.
- [ ] Hồ sơ đề nghị, quyền bảo lưu và hồ sơ quay lại có vòng đời riêng; mọi kết thúc quyền đều có căn cứ và dấu vết.
- [ ] Kiểm thử nhập học gốc đồng thời với duyệt bảo lưu chỉ hoàn tất một nhánh hợp lệ, không tạo hai quyền sử dụng cùng kết quả.
- [ ] Nhận lặp quyết định hoặc yêu cầu quay lại không nhân đôi quyền, suất, hồ sơ tiếp nhận hoặc tác động tài chính.
- [ ] Tiếp nhận quay lại lưu khóa thực tế và chương trình áp dụng; không biến bảo lưu thành kết quả học tập, lần thi hoặc ưu tiên suất lớp.
- [ ] Nhánh trường không mở chương trình được chuyển xử lý quyền đã cấp; không tự gán người học bỏ nhập học hoặc tự chuyển ngành.
- [ ] Trạng thái tài chính có chứng từ riêng, minh chứng nhạy cảm được phân quyền và thông báo không làm lộ bệnh án.
- [ ] Các ca chấp nhận và đáp án bao phủ chuyển tiếp chính sách, công nhận tín chỉ, lớp đủ chỗ và sử dụng quyền đúng một lần.

## 12. Tổng kết

Một quy trình bảo lưu trúng tuyển đáng tin cậy phải giữ được mối liên hệ giữa **kết quả gốc, cơ sở đào tạo, phiên bản chính sách, quyết định bảo lưu và lần tiếp nhận quay lại**. Hồ sơ đề nghị, quyền được cấp và việc thực sự nhập học có vòng đời riêng.

Điểm cốt lõi của phân tích là mô tả chính xác quyền được giữ, điều kiện thực hiện quyền và cách xử lý thay đổi giữa hai khóa. Khi chuyển sang học tập, phải dùng chương trình áp dụng cho khóa nhập học thực tế và các quy trình học vụ riêng; không dùng quyết định bảo lưu để thay thế đăng ký lớp, công nhận tín chỉ, thi, điểm hay nghĩa vụ tài chính.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu và đối chiếu cách phân định nghiệp vụ. Khi giải quyết hồ sơ thật, phải xác minh hiệu lực, văn bản sửa đổi, điều khoản chuyển tiếp và quy định của đúng trường, đúng đợt; không xem tình huống An Minh là bản sao của các văn bản này.

1. **Bộ Giáo dục và Đào tạo, Thông tư 06/2026/TT-BGDĐT, Quy chế tuyển sinh các ngành đào tạo trình độ đại học và ngành Giáo dục Mầm non trình độ cao đẳng, Điều 10.** Tra cứu căn cứ bảo lưu kết quả trúng tuyển và thủ tục nhập học trở lại trong phiên bản văn bản được nêu. [Bản công bố trên Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/thong-tu-so-06-2026-tt-bgddt-469029.htm).
2. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học, Điều 15.** Tra cứu quy trình nghỉ học tạm thời và bảo lưu kết quả đã học để phân biệt với bảo lưu kết quả trúng tuyển của người chưa nhập học. [Bản gốc trên Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/FileData/TW/Lists/vbpq/Attachments/147704/VanBanGoc_08-2021-TT-BGD%C4%90T%20full.pdf).
3. **Trường Đại học Bách khoa – ĐHQG-HCM, “Các bước thực hiện xác nhận nhập học dành cho tân sinh viên khóa 2025”.** Tra cứu ví dụ hướng dẫn có phạm vi khóa cụ thể, phân biệt xác nhận nhập học, hồ sơ nhập học và trường hợp được xem xét bảo lưu; không áp thời hạn năm 2025 cho khóa khác. [Thông báo trên website khoa Cơ khí của trường](https://fme.hcmut.edu.vn/cac-buoc-thuc-hien-xac-nhan-nhap-hoc-danh-cho-tan-sinh-vien-khoa-2025.html).
