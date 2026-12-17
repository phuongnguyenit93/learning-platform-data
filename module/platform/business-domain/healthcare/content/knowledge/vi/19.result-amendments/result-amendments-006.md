# Thu hồi quyền xem bản cũ trên kênh trả kết quả khi có thể kiểm soát

> **Trọng tâm bài học:** Phân tích việc ngừng cung cấp đúng phiên bản kết quả cũ trên từng kênh cơ sở y tế còn kiểm soát được, với phạm vi và bằng chứng hiệu lực rõ ràng. **Nguyên tắc cốt lõi:** Tách trạng thái phiên bản, quyền truy cập và tiến độ thu hồi; chỉ tính hoàn tất khi đã xác minh tác động đúng phạm vi, đồng thời đánh giá lại quyền trước khi cấp bản thay thế.

Thu hồi quyền truy cập không đồng nghĩa với xóa hồ sơ gốc, thu hồi mọi bản sao đã phát hành hoặc tước mọi quyền của người nhận. Toàn bộ mã, số tiền, thời điểm và tình huống dưới đây là giả lập, chỉ phục vụ phân tích vận hành, không có dữ liệu người bệnh thật, hướng dẫn chẩn đoán hay điều trị. Nội dung chuyên môn của kết quả được xem là dữ liệu không diễn giải trong bài.

## Mục tiêu học tập

- Phân biệt được trạng thái phiên bản, trạng thái quyền và trạng thái nhiệm vụ thu hồi bằng một bảng đối chiếu.
- Lập được sổ phạm vi theo kết quả, phiên bản, bản trình bày, kênh và người nhận mà không khóa nhầm tài liệu khác.
- Thiết kế được luồng thu hồi có xác minh, xử lý kênh chưa phản hồi và theo dõi bản sao ngoài kiểm soát riêng.
- Kiểm chứng được việc cấp V2 theo quyền hiện hành, kể cả đại diện hết hạn và trường hợp có V3 thay thế.
- Tính được tỷ lệ hoàn tất trong phạm vi, phần viện phí từng bên chịu và tiền thu ròng mà không gộp nhầm các nghĩa vụ.
- Viết được tiêu chí nghiệm thu bảo toàn lịch sử, nhật ký tối thiểu và quyết định phê duyệt đối với ngoại lệ.

## 1. Bài toán nghiệp vụ

Một cơ sở y tế đã trả tài liệu kết quả V1 qua cổng người bệnh, liên kết xem có thời hạn và cổng đối tác. Sau đó, một điều chỉnh hành chính được phê duyệt và V2 thay thế V1. Chỉ đổi dòng chữ trên danh sách thành “đã điều chỉnh” chưa đủ: các quyền chia sẻ trước đó có thể vẫn cho phép mở V1 từ kênh khác.

Yêu cầu đúng phải trả lời được:

- Thu hồi quyền nào, của ai, với đúng tài liệu và phiên bản nào?
- Kênh nào có thể ngừng cung cấp V1, kênh nào chỉ có thể thông báo thay thế?
- Làm sao biết hành động đã có hiệu lực, thay vì mới gửi yêu cầu?
- Người nhận nào vẫn đủ điều kiện xem V2 và người nhận nào đã hết quyền?
- V1 còn được lưu ở đâu để phục vụ truy vết được cấp phép?
- Việc thay đổi quyền xem có ảnh hưởng gì đến lịch hẹn, lượt khám, chỉ định và viện phí?

Sau bài này, người học có thể lập bảng phạm vi thu hồi theo phiên bản–kênh–người nhận, mô tả luồng xử lý khi có kênh chưa xác nhận, và xây dựng tiêu chí nghiệm thu dựa trên bằng chứng vận hành. Bài không nhắc lại kỹ thuật BA nền tảng đã có ở BUSINESS_ANALYSIS.

## 2. Tách các đối tượng trước khi quyết định thu hồi

| Đối tượng | Ý nghĩa trong bài | Sai lầm cần tránh |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể, có thể có liên kết sau khi gộp hồ sơ được duyệt | Thu hồi theo tên hoặc thông tin liên lạc rồi ảnh hưởng sang người khác |
| Lịch hẹn | Cam kết thời gian tiếp nhận dự kiến | Hủy lịch hẹn rồi suy ra mọi kết quả phải bị thu hồi |
| Lượt khám | Một lần tiếp nhận thực tế, có liên kết hồ sơ | Dùng một lượt khám làm đại diện cho toàn bộ lịch sử người bệnh |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ trong phạm vi lượt khám | Thu hồi tài liệu của mọi chỉ định khi chỉ một tài liệu thay đổi |
| Kết quả nghiệp vụ | Đối tượng có định danh ổn định và các phiên bản phát hành | Ghi đè V1 bằng V2 nên không còn biết đã phát hành gì |
| Bản trình bày | Tệp hoặc trang hiển thị của một phiên bản kết quả | Thu hồi một bản PDF nhưng quên bản xem trên cổng |
| Quyền chia sẻ | Phạm vi cho phép người nhận truy cập qua một kênh | Cho rằng đăng nhập thành công có nghĩa được xem mọi phiên bản |
| Phiếu điều chỉnh | Căn cứ được duyệt, liên kết phiên bản cũ với phiên bản mới | Để nhân sự vận hành tự quyết nội dung chuyên môn |
| Nhiệm vụ thu hồi | Công việc có chủ sở hữu, phạm vi và bằng chứng hoàn tất | Gộp mọi kênh vào một cờ “đã thu hồi” |

Một kết quả có thể có nhiều bản trình bày và nhiều quyền chia sẻ. Vì vậy, đơn vị quản lý thực tế thường là tổ hợp **kết quả + phiên bản + bản trình bày + kênh + người nhận hoặc nhóm quyền được xác định**. Thiết kế có thể gom các quyền giống nhau để vận hành, nhưng phải giải thích được các quyền cụ thể nào nằm trong nhóm.

Định danh lịch hẹn và lượt khám là dữ kiện ngữ cảnh, không thay thế định danh tài liệu. Nếu có gộp hồ sơ trùng, chỉ dùng quan hệ gộp đã được người có thẩm quyền phê duyệt và lưu vết. Không tự mở rộng việc thu hồi sang các hồ sơ “có vẻ giống nhau”.

## 3. Bốn việc thường bị nhầm thành một

### 3.1. Đánh dấu phiên bản cũ đã được thay thế

V1 không còn là phiên bản được cung cấp theo luồng trả kết quả thông thường. Quan hệ V2 thay thế V1 vẫn được lưu cùng lý do hành chính và người phê duyệt. Việc đánh dấu trạng thái này chưa chứng minh mọi kênh đã ngừng phục vụ V1.

HL7 FHIR R4 phân biệt trạng thái tham chiếu tài liệu `current`, `superseded`, `entered-in-error` với trạng thái tài liệu ở trường `docStatus`. Đây là tham chiếu hữu ích để phân biệt trạng thái, không phải lệnh tự động thu hồi quyền. Không coi mọi bản bị thay thế là tài liệu được tạo nhầm. [HL7 FHIR R4 – DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

### 3.2. Thu hồi quyền truy cập qua kênh đang quản lý

Một quyền hoặc liên kết cũ không còn được phép làm hệ thống cung cấp V1 trong phạm vi xác định. Đây là tác động lên việc cung cấp tài liệu từ thời điểm hiệu lực trở đi, không làm biến mất những thông tin người nhận đã nhìn thấy.

### 3.3. Lưu giữ lịch sử có kiểm soát

Cơ sở vẫn giữ V1 cùng lịch sử phát hành và điều chỉnh theo chính sách hồ sơ được áp dụng. Người làm công việc truy vết chỉ được truy cập khi có quyền, mục đích và phạm vi phù hợp. Luồng xem lịch sử này tách khỏi kênh trả kết quả thông thường; không tạo ngoại lệ chỉ vì một người có tài khoản quản trị.

### 3.4. Xử lý bản sao ngoài tầm kiểm soát

Tệp đã tải về, tệp đính kèm đã giao, ảnh chụp màn hình và bản giấy không thể được xem là đã bị thu hồi chỉ vì quyền trên cổng bị đóng. Đơn vị có thể thông báo có bản thay thế, đề nghị ngừng dùng bản cũ qua quy trình được duyệt và ghi nhận phản hồi. Không cam kết “đã xóa mọi bản sao” khi không có khả năng xác minh.

## 4. Lập bản đồ khả năng kiểm soát của từng kênh

Bảng dưới đây là khung phân tích đề xuất cho cơ sở giả lập, không khẳng định mọi sản phẩm có cùng khả năng.

| Kênh hoặc bản sao | Phạm vi có thể kiểm soát khi đã có năng lực tương ứng | Giới hạn phải công khai | Bằng chứng nghiệp vụ phù hợp |
|---|---|---|---|
| Cổng người bệnh đăng nhập | Dừng cung cấp V1, cập nhật danh sách phiên bản hiện hành | Không lấy lại nội dung người dùng đã xem hoặc lưu riêng | Ghi nhận thay đổi quyền và kết quả xác minh từ tài khoản giả lập đúng vai trò |
| Liên kết xem do cơ sở quản lý | Vô hiệu hóa quyền của liên kết cụ thể | Liên kết từng được mở có thể đã tạo bản sao ngoài kênh | Mã quyền chia sẻ, thời điểm hiệu lực, kết quả truy cập bị từ chối sau thu hồi |
| Ứng dụng đang kết nối hệ thống | Ngừng cấp V1 ở các lần yêu cầu tiếp theo; cập nhật cảnh báo nếu sản phẩm hỗ trợ | Không mặc định đã xóa nội dung đang hiển thị hoặc lưu ngoại tuyến | Xác nhận phạm vi online và riêng phần lưu cục bộ có thể kiểm chứng |
| Cổng đối tác có cơ chế thu hồi đã thống nhất | Chặn cấp tiếp từ nguồn; yêu cầu đối tác dừng cung cấp tại phía họ | Xác nhận đã nhận yêu cầu chưa chứng minh đã thực hiện | Xác nhận hiệu lực gắn đúng phiên bản, phạm vi và thời điểm |
| Tệp đã tải về hoặc đính kèm đã giao | Quản lý việc phát hành tiếp và thông báo thay thế | Không điều khiển chắc chắn bản sao đã nằm bên ngoài | Nhật ký đã phát hành, nhiệm vụ liên hệ, kết quả phản hồi |
| Bản in | Dừng in/phát hành bản cũ từ nguồn đang quản lý | Bản giấy đã giao không tự biến mất | Biên bản giao nhận hoặc xử lý theo quy trình được duyệt nếu có |

BA cần xác minh cả các đường cung cấp tài liệu trong phạm vi sản phẩm như trang xem, chức năng tải, bản xem trước và chức năng in. Chỉ ẩn một dòng ở màn hình danh sách không đủ làm bằng chứng thu hồi.

Việc xác minh trong bài là kiểm tra chức năng được cấp phép trên môi trường giả lập, theo các vai trò và quyền đã thống nhất. Không bao gồm cách vượt quyền, khai thác điểm yếu hoặc truy cập dữ liệu thật.

FHIR cũng không tự cung cấp một hệ thống bảo mật hoàn chỉnh. Mô hình trao đổi dữ liệu cần phối hợp với thành phần xác thực, quyết định quyền và nhật ký của hệ thống triển khai. Vì vậy, đổi trạng thái tài liệu không thể thay cho việc thực thi quyền ở các kênh phát hành. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html).

## 5. Quyền hạn và trách nhiệm

| Vai trò giả lập | Được làm trong quy trình | Không mặc định được làm |
|---|---|---|
| Chủ sở hữu nghiệp vụ kết quả | Xác nhận phạm vi tài liệu, căn cứ và quan hệ thay thế | Tự thay chính sách truy cập của toàn cơ sở |
| Người phê duyệt điều chỉnh | Phê duyệt nội dung/phạm vi theo phân công của cơ sở | Bỏ qua bằng chứng phát hành trước đó |
| Nhân sự vận hành trả kết quả | Thi hành thu hồi và phát hành theo quyết định đã duyệt | Tự sửa nội dung chuyên môn hoặc tự cấp quyền cho đại diện đã hết hạn |
| Quản trị quyền | Cấu hình/thực hiện thay đổi quyền được phê duyệt | Xem toàn bộ nội dung chỉ vì có quyền quản trị kỹ thuật |
| Hỗ trợ người dùng | Xem trạng thái tác vụ và thông tin tối thiểu phục vụ hỗ trợ | Nhận toàn bộ tài liệu kết quả trong phiếu hỗ trợ |
| Kiểm soát hồ sơ/kiểm toán được giao nhiệm vụ | Tra cứu lịch sử theo quyền và mục đích được duyệt | Đưa V1 trở lại kênh trả kết quả thông thường |
| Đối tác được ủy quyền | Thi hành trong hệ thống thuộc phạm vi đã thỏa thuận, trả xác nhận | Dùng xác nhận tiếp nhận thay cho xác nhận thu hồi có hiệu lực |

Quyền xem V2 phải được đánh giá lại theo chính sách hiện hành: đúng người nhận, đúng quan hệ đại diện, phạm vi chia sẻ và thời hạn. Người đã xem V1 không đương nhiên được xem V2. Ngược lại, việc ngừng cung cấp V1 không có nghĩa người bệnh bị mất mọi quyền tiếp cận thông tin theo chính sách áp dụng. Nếu cần cung cấp lịch sử, dùng quy trình riêng đã được cơ sở phê duyệt.

Thông báo ngoài hệ thống phải qua kênh và nội dung đã được duyệt. Thông báo trên màn hình khóa hoặc kênh liên lạc không xác minh chỉ nên cho biết có cập nhật cần kiểm tra; không đính kèm nội dung nhạy cảm hoặc quyền xem mới một cách tự động.

## 6. Các trạng thái cần quản lý độc lập

Không dùng một trường duy nhất cho trạng thái tài liệu, quyền truy cập và tiến độ điều phối.

### 6.1. Trạng thái phiên bản trong mô hình nghiệp vụ

- **Hiện hành:** Phiên bản được chọn cho luồng trả kết quả thông thường, nếu đã đủ điều kiện phát hành.
- **Đã bị thay thế:** Giữ lịch sử nhưng không được cung cấp như bản hiện hành.
- **Tạm ngừng phát hành:** Đang chờ xử lý, chưa được đưa ra kênh thông thường.

Đây là nhãn nghiệp vụ của bài. Ánh xạ sang tài nguyên trao đổi dữ liệu cần được xác định riêng; không xem toàn bộ nhãn ở đây là mã FHIR chuẩn.

### 6.2. Trạng thái một nhiệm vụ thu hồi

| Trạng thái đề xuất | Điều kiện ghi nhận |
|---|---|
| Chờ thực hiện | Đã xác định phạm vi, người chịu trách nhiệm và căn cứ |
| Đã gửi yêu cầu | Đã yêu cầu kênh xử lý nhưng chưa có bằng chứng hiệu lực |
| Có hiệu lực đã xác minh | Có bằng chứng kênh không còn cung cấp đúng V1 trong phạm vi đã nêu |
| Chưa hoàn tất/Lỗi | Chưa thực hiện được hoặc xác minh chưa đạt; còn người chịu trách nhiệm |
| Ngoài khả năng thu hồi | Bản sao nằm ngoài phạm vi kiểm soát; chuyển sang nhiệm vụ thông báo/đối soát riêng |

“Đã gửi yêu cầu” không được cộng vào số lượng đã thu hồi thành công. “Ngoài khả năng thu hồi” cũng không phải là thành công thu hồi, dù nhiệm vụ xử lý hành chính về sau có thể được đóng theo chính sách ngoại lệ.

### 6.3. Trạng thái cấp hồ sơ điều phối

Có thể ghi riêng: đang xử lý, đã hoàn tất phạm vi kiểm soát nhưng còn theo dõi bên ngoài, hoặc đã đóng theo quyết định được duyệt. Khi đóng có ngoại lệ, màn hình vẫn phải hiển thị ngoại lệ và căn cứ chấp nhận; không đổi lịch sử bản sao ngoài kiểm soát thành “đã thu hồi”.

## 7. Luồng nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Nhận quyết định điều chỉnh đã duyệt"] --> B["Đối chiếu hồ sơ, chỉ định, kết quả và V1"]
    B --> C["Lập danh sách bản trình bày và quyền đã phát hành"]
    C --> D["Chặn phát hành tiếp V1 trong phạm vi kiểm soát"]
    D --> E{"Từng kênh có thể thu hồi?"}
    E -->|Có| F["Thực hiện thu hồi theo phạm vi được duyệt"]
    F --> G{"Có bằng chứng hiệu lực?"}
    G -->|Chưa| H["Giữ tác vụ mở, giao người xử lý và thời hạn"]
    H --> F
    G -->|Có| I["Ghi trạng thái đã xác minh"]
    E -->|Không| J["Theo dõi bản sao ngoài kiểm soát và thông báo"]
    H --> N["Tổng hợp trạng thái, nhật ký và ngoại lệ"]
    I --> N
    J --> N
    D --> K["Rà quyền, bản hiện hành và chính sách cấp V2"]
    K --> L{"Đủ điều kiện phát hành?"}
    L -->|Có| M["Cấp bản thay thế đúng quyền"]
    L -->|Không| O["Chờ xử lý, không bật lại V1"]
    M --> N
    O --> N
```

Hai nhánh từ bước chặn V1 được theo dõi độc lập: thu hồi từng kênh và đánh giá cấp bản thay thế. Nhánh cấp V2 chỉ đi tiếp khi chính sách được duyệt cho phép với trạng thái tồn đọng hiện tại; sơ đồ không buộc chờ tất cả kênh thành công, cũng không tự cho phép bỏ qua điều kiện đó. Tổng hợp trạng thái là bước báo cáo, không mặc nhiên đóng hồ sơ khi một nhánh còn mở.

### Bước 1: Xác định căn cứ và phạm vi

Cần có phiếu điều chỉnh hợp lệ, người phê duyệt, mã kết quả, phiên bản cũ và quan hệ với phiên bản thay thế. Nếu phát hiện sai người bệnh, sai chỉ định hoặc phiếu mâu thuẫn, dừng việc thi hành theo phiếu đó và chuyển người có thẩm quyền xác minh. Không tự suy luận quan hệ từ tên tệp.

### Bước 2: Kiểm kê phát hành trước đó

Lấy từ sổ phát hành: kênh, bản trình bày, người nhận/nhóm quyền, thời điểm, tình trạng tải hoặc giao nếu hệ thống có bằng chứng. “Không có bản ghi tải” không đủ để khẳng định chưa từng tồn tại bản sao bên ngoài nếu cơ chế ghi nhận không bao phủ đầy đủ.

### Bước 3: Ngăn phát hành tiếp V1

Khi quyết định ngừng cung cấp V1 có hiệu lực, nguồn đang kiểm soát không được tạo thêm quyền hoặc tài liệu phát hành V1. Nếu V2 chưa sẵn sàng, hiển thị trạng thái chờ cập nhật phù hợp thay vì tiếp tục đưa bản cũ như bản hiện hành. Điều kiện và thẩm quyền tạm ngừng phải được cơ sở phê duyệt; BA không tự đặt quyết định chuyên môn.

### Bước 4: Thi hành và xác minh theo kênh

Mỗi kênh có người phụ trách, hạn xử lý theo chính sách giả lập và bằng chứng riêng. Với đối tác, cần phân biệt rõ xác nhận tiếp nhận, xác nhận áp dụng và phạm vi bản sao họ quản lý. Chỉ xác nhận chặn từ nguồn chưa chứng minh bản sao phía đối tác đã được ngừng cung cấp.

### Bước 5: Phát hành bản thay thế đúng quyền

Kiểm tra V2 đã được duyệt, không còn bản thay thế mới hơn, và người nhận còn đủ điều kiện. Không sao chép mù quáng toàn bộ danh sách quyền của V1. Chính sách của cơ sở phải quyết định có cho phát hành V2 khi còn một kênh thu hồi chưa hoàn tất hay không, cùng người duyệt ngoại lệ và cách hiển thị rủi ro. Không che trạng thái còn tồn đọng để thuận tiện đóng hồ sơ.

### Bước 6: Đối soát và kết thúc phạm vi

Đối chiếu số quyền nằm trong phạm vi với số đã xác minh, số còn lỗi và số ngoài khả năng thu hồi. Kiểm tra V1 vẫn lưu trong lịch sử hạn chế, V2 đúng nhánh thay thế, không có biến động viện phí tự sinh chỉ vì thay quyền xem. Người sở hữu hồ sơ chỉ đóng theo điều kiện đã được định nghĩa.

## 8. Dữ liệu tối thiểu để truy vết

| Nhóm | Dữ liệu cần quản lý | Lưu ý tối thiểu hóa |
|---|---|---|
| Căn cứ | Mã phiếu, loại điều chỉnh, người duyệt, thời điểm hiệu lực | Không chép toàn bộ nội dung kết quả vào tác vụ thu hồi |
| Đối tượng | Mã hồ sơ, lượt khám, chỉ định, kết quả, V1, V2 | Định danh rõ từng loại, không dùng một mã cho mọi đối tượng |
| Phát hành | Mã bản trình bày, kênh, mã quyền, chủ thể nhận | Lưu mã tham chiếu; hạn chế lặp lại thông tin liên lạc |
| Thực hiện | Người hoặc dịch vụ thi hành, lần yêu cầu, thời điểm, phạm vi | Một lần gửi lại vẫn liên kết cùng nghĩa vụ thu hồi |
| Bằng chứng | Kết quả áp dụng, thời điểm có hiệu lực, tham chiếu xác minh | Không ghi liên kết truy cập còn hiệu lực hoặc bí mật xác thực vào nhật ký |
| Ngoại lệ | Lý do, chủ sở hữu, hạn tiếp theo, quyết định được duyệt | Không ghi “xong” khi thiếu xác nhận |
| Liên hệ | Kênh được duyệt, tình trạng gửi, phản hồi nếu có | Phân biệt gửi, giao và người nhận xác nhận |

Nhật ký cần giúp trả lời ai đã quyết định, ai thực hiện, tác động lên phiên bản nào, qua kênh nào, kết quả ra sao. Cần bảo vệ việc truy cập và tính toàn vẹn nhật ký theo chính sách. HL7 FHIR R4 có `AuditEvent` cho thông tin sự kiện kiểm toán; việc ghi sự kiện không tự chứng minh hành động nghiệp vụ đã thành công. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 9. Sản phẩm mẫu: điều chỉnh hành chính và thu hồi đa kênh

### 9.1. Dữ kiện giả lập

Cơ sở Minh Họa sử dụng các đối tượng sau, tất cả thuộc dữ liệu học tập:

| Loại | Mã và dữ kiện |
|---|---|
| Hồ sơ người bệnh | `NB-MH006`; không sử dụng tên thật, số điện thoại hoặc địa chỉ |
| Lịch hẹn | `LH-MH006`; là lịch dẫn đến lần tiếp nhận trong ví dụ |
| Lượt khám | `LK-MH006`; tham chiếu `NB-MH006` |
| Chỉ định chính | `CD-MH006-A`; có kết quả `KQ-MH006` |
| Kết quả | V1 đã phát hành, V2 sửa nhãn đơn vị phát hành trên phần hành chính; không mô tả nội dung chuyên môn |
| Phiếu điều chỉnh | `DC-MH006`; quan hệ V2 thay thế V1 đã được người có thẩm quyền duyệt |
| Người nhận | `TK-NB006` là tài khoản của người bệnh; `DD-006` là đại diện có quyền đã hết hiệu lực tại thời điểm xét V2 |
| Chính sách ca | Ngừng cấp V1 từ khi quyết định có hiệu lực. Cho phép phát hành V2 ở cổng người bệnh khi đã duyệt và quyền còn hợp lệ, dù đối tác còn chờ xác nhận; phải hiển thị tác vụ tồn đọng |

Các mốc dưới đây là thời gian vận hành giả lập trong cùng ngày D, múi giờ UTC+07:00, không phải hạn pháp lý hoặc thời hạn dùng chung cho cơ sở thực tế.

### 9.2. Sổ phát hành V1 trước điều chỉnh

| Mục | Kênh | Quyền/bản sao | Phạm vi kiểm soát |
|---|---|---|---|
| P1 | Cổng người bệnh | Quyền của `TK-NB006` xem V1 | Cơ sở có thể ngừng cấp từ cổng |
| P2 | Liên kết xem | Quyền `Q-DD006` cấp cho `DD-006` | Cơ sở có thể vô hiệu hóa quyền của liên kết |
| P3 | Cổng đối tác | Quyền `Q-DT006`, có cơ chế thu hồi và xác nhận được thống nhất | Cần cả trạng thái nguồn và bằng chứng phía đối tác |
| E1 | Tệp đính kèm đã giao cho người bệnh | Một bản V1 đã nằm ngoài hệ thống | Không có cơ chế lấy lại bản sao đã giao |

Có **ba nghĩa vụ thu hồi trong phạm vi kiểm soát P1–P3** và **một nghĩa vụ theo dõi bản sao ngoài kiểm soát E1**. Không gộp E1 vào tử số “thu hồi thành công”. Bằng chứng về số lượng chỉ giới hạn ở sổ phát hành của ca, không bảo đảm người nhận không tạo thêm bản sao riêng.

### 9.3. Diễn biến xử lý

| Mốc | Hành động và bằng chứng | Kết luận đúng |
|---|---|---|
| 09:00 | Quyết định `DC-MH006` có hiệu lực; nguồn ngừng phát hành tiếp V1 | Đã chặn cấp tiếp tại nguồn, chưa đủ kết luận cả ba kênh đã thu hồi |
| 09:02 | P1 được áp dụng và xác minh không cung cấp V1 theo luồng thông thường của tài khoản giả lập | P1 có hiệu lực đã xác minh |
| 09:03 | P2 bị vô hiệu hóa, có xác minh đúng quyền `Q-DD006` | P2 có hiệu lực; không cấp V2 cho `DD-006` do quan hệ đại diện đã hết hạn |
| 09:05 | P3 xác nhận đã nhận yêu cầu, chưa xác nhận áp dụng | Báo cáo 2/3 kênh đã xác minh, P3 còn mở |
| 09:06 | V2 được cấp cho `TK-NB006` sau kiểm tra quyền, theo chính sách ca | Phát hành V2 không làm P3 tự thành công |
| 09:08 | Tạo tác vụ thông báo E1 bằng nội dung tối thiểu theo kênh đã duyệt | E1 vẫn là bản sao ngoài khả năng thu hồi, chưa đồng nghĩa người nhận đã đọc thông báo |
| 09:20 | P3 trả bằng chứng đúng phiên bản và phạm vi ngừng cung cấp phía họ; vận hành đối soát đạt | 3/3 nghĩa vụ thu hồi trong phạm vi đã xác minh |

Tại 09:20, báo cáo nên ghi: “Hoàn tất thu hồi trên ba kênh kiểm soát. Có một bản sao đã giao ngoài hệ thống, tác vụ thông báo đang theo dõi.” Không ghi “V1 đã bị xóa hoàn toàn”. V1 còn trong kho lịch sử hạn chế; phiên bản đó không được đưa trở lại luồng thông thường khi có sự cố ở V2.

Nếu sau đó đại diện có quyền mới hợp lệ, đó là quyết định cấp quyền mới cho đối tượng và phiên bản phù hợp, không phải khôi phục quyền `Q-DD006` đã bị thu hồi.

### 9.4. Ranh giới với viện phí

Ca giả lập có hai dòng độc lập trong sổ thu:

| Dòng | Giá trị và bên chịu | Diễn biến |
|---|---|---|
| `CD-MH006-A` | 1.000.000 đồng: người bệnh chịu 300.000; bên bảo hiểm giả lập chịu 700.000 | Điều chỉnh hành chính V1 → V2 không đổi giá, không đổi phần chịu và không tạo khoản thu mới |
| `CD-MH006-B` | 200.000 đồng: người bệnh chịu toàn bộ, đã thu | Dịch vụ bị hủy theo quyết định riêng, chưa có kết quả được phát hành; có phiếu hoàn 200.000 được duyệt và hoàn tất |

Số tiền người bệnh đã nộp ban đầu là 500.000 đồng; hoàn 200.000 nên tiền thu ròng từ người bệnh là 300.000 đồng. Bên bảo hiểm giả lập còn phải thanh toán 700.000 đồng, chưa có tiền về. Sau hủy, giá trị còn lại là 1.000.000 đồng = 300.000 người bệnh chịu + 700.000 bảo hiểm chịu. Đây là cách chia được cho sẵn trong ca, không phải quy tắc xác định quyền lợi thực tế.

Thu hồi quyền xem V1 không tạo thêm hoàn tiền, không xóa khoản phải thu 700.000 và không thay chứng từ hoàn của `CD-MH006-B`. Nếu một hủy dịch vụ khác có tài liệu đã phát hành, phải đánh giá riêng căn cứ xử lý tài liệu; không suy ra hủy tài chính tự động làm mọi bản sao biến mất. Bên bảo hiểm cũng không được xem toàn bộ kết quả chỉ vì có nghĩa vụ thanh toán.

### 9.5. Các biến thể cần kiểm chứng với cùng nguyên tắc định danh

- **Lịch hẹn trùng:** `LH-MH006-TRUNG` bị hủy sau khi nhân sự xác nhận là lịch trùng; chỉ `LK-MH006` thực tế mới liên quan đến `KQ-MH006`. Việc hủy lịch trùng không phát sinh nhiệm vụ thu hồi kết quả của lịch hẹn khác.
- **Hồ sơ trùng:** `NB-MH006-PHU` chỉ được liên kết vào `NB-MH006` sau quyết định gộp có người duyệt và nhật ký. Tác vụ thu hồi phải bao phủ các quyền V1 đã phát hành từ cả hai định danh nếu có bằng chứng thuộc cùng tài liệu, nhưng không tự kế thừa quyền đại diện. Nếu chưa đủ căn cứ gộp, tách thành việc xác minh, không mở quyền xem chéo.
- **Hủy dịch vụ đã thu tiền:** `CD-MH006-B` có phiếu hủy và hoàn tiền riêng như trên. Không thu hồi V2 của `CD-MH006-A` để thay cho việc xử lý hoàn 200.000 đồng.
- **Điều chỉnh tiếp:** Nếu V3 đã được duyệt trước khi tác vụ cấp V2 hoàn tất, phải đối chiếu lại chuỗi thay thế. Không phát hành V2 như bản hiện hành chỉ vì một yêu cầu cũ vừa được xử lý xong.

### 9.6. Quyết định thiết kế và bộ quy tắc bàn giao

Ba lựa chọn thiết kế giữ cho sản phẩm mẫu kiểm chứng được:

1. **Tách P1–P3 khỏi E1:** Mẫu số thu hồi là ba nghĩa vụ có khả năng kiểm soát, còn E1 có chủ sở hữu thông báo riêng. Nhờ đó báo cáo 3/3 không bị diễn giải thành đã lấy lại mọi bản sao.
2. **Tách quyền V2 khỏi quyền V1:** Quyết định cấp bản thay thế dùng quan hệ đại diện và phiên bản hiện hành tại thời điểm cấp. Cách này ngăn quyền cũ của `DD-006` tự chuyển sang tài liệu mới, kể cả sau gộp hồ sơ.
3. **Tách điều phối tài liệu khỏi sổ thu:** `DC-MH006` chỉ điều phối V1/V2 và quyền; phiếu hủy B mới là căn cứ hoàn 200.000 đồng. Nhờ vậy gửi lại tác vụ thu hồi không thể trở thành căn cứ thu/hoàn lần hai.

Bộ quy tắc dưới đây là sản phẩm nghiệp vụ bàn giao cho vận hành và nghiệm thu, cùng sổ phát hành, dòng thời gian và sổ thu ở trên. Given là điều kiện đã có; When là sự kiện; Then là đầu ra phải quan sát được.

| Mã | Given | When | Then |
|---|---|---|---|
| MH-01 | `DC-MH006` hiệu lực, P1/P2 đã xác minh và P3 chỉ xác nhận tiếp nhận | Tổng hợp tại 09:05 | Hiển thị 2/3 nghĩa vụ thu hồi đã xác minh; P3 còn mở với chủ sở hữu vận hành trả kết quả và mốc đối soát tiếp 09:20; E1 báo riêng |
| MH-02 | V2 được duyệt và hiện hành; `TK-NB006` còn đủ quyền; chính sách ca cho phép P3 còn mở | Xét cấp V2 tại 09:06 | Chỉ cấp cho `TK-NB006`, không cấp cho đại diện hết hạn; giữ nguyên trạng thái P3, không khôi phục V1 |
| MH-03 | P3 trả bằng chứng đúng V1, phạm vi và thời điểm; P1/P2 vẫn đạt | Đối soát tại 09:20 | Ghi 3/3 trong phạm vi, lưu bằng chứng; E1 vẫn đang theo dõi thông báo, không ghi đã thu hồi bản sao ngoài hệ thống |
| MH-04 | Gửi lại cùng nghĩa vụ thu hồi sau khi phiếu hoàn B đã hoàn tất | Ghi nhận lần xử lý tiếp | Liên kết lịch sử vào nghĩa vụ cũ, không nhân đôi số hoàn tất; người bệnh vẫn chịu 300.000, bảo hiểm chịu 700.000, không thêm hoàn tiền |

V1 tiếp tục có mặt trong lịch sử hạn chế với quan hệ V2 thay thế V1. Nếu P3 không có bằng chứng đạt tại mốc 09:20, MH-03 không được thỏa mãn: vận hành giữ P3 mở, ghi mốc xử lý tiếp và chuyển cấp theo chính sách; không sửa mẫu số chỉ để báo 100%.

## 10. Điểm quyết định và tiêu chí nghiệm thu

Các tiêu chí sau kiểm tra quy trình nghiệp vụ trong môi trường giả lập được cấp phép, không phải hướng dẫn kiểm thử xâm nhập.

| Điểm quyết định | Tiêu chí quan sát được |
|---|---|
| Đúng đối tượng | Tác vụ ghi đủ mã kết quả, V1 và căn cứ điều chỉnh; không tác động tài liệu độc lập khác của cùng người bệnh |
| Đúng hiệu lực | Sau mốc ngừng cấp, kênh thuộc phạm vi không tiếp tục phát hành V1 theo luồng thông thường |
| Đúng người nhận | Tài khoản người bệnh còn quyền được xem V2; đại diện đã hết hạn không nhận quyền V2 tự động |
| Đúng bằng chứng | P3 mới xác nhận tiếp nhận thì vẫn còn mở; chỉ đóng thu hồi sau bằng chứng hiệu lực đúng phạm vi |
| Đúng lịch sử | V1 còn trong lịch sử có kiểm soát; truy cập lịch sử cần quyền riêng và có lưu vết |
| Đúng số liệu | Báo cáo 09:05 là 2/3, 09:20 là 3/3 trong phạm vi; E1 được báo riêng |
| Đúng độc lập tài chính | Không sinh hoàn/thu do đổi quyền; hoàn 200.000 chỉ gắn phiếu hủy B; phần chịu A giữ 300.000/700.000 |
| Không lặp tác động | Gửi lại cùng nghĩa vụ không sinh thêm quyền mới, thông báo trùng ngoài chính sách hoặc hoàn tiền lần hai |
| Có xử lý khi thất bại | Kênh lỗi có chủ sở hữu, thời hạn và đường chuyển cấp; không tự chuyển thành hoàn tất |
| Không công bố sai phiên bản | Tác vụ cũ được đối chiếu lại khi có V3; không làm V1 hoặc V2 trở lại hiện hành sai quy tắc |

## 11. Ngoại lệ và cách xử lý

### Kênh đối tác không phản hồi

Giữ trạng thái chưa hoàn tất; nguồn vẫn chặn phát hành tiếp V1 trong phạm vi kiểm soát. Chủ sở hữu phối hợp theo đầu mối đã thỏa thuận, ghi thời hạn và chuyển cấp theo chính sách. Nếu không có năng lực thu hồi ở phía đối tác, điều chỉnh phân loại phạm vi với căn cứ rõ ràng, không xóa nghĩa vụ theo dõi bản đã giao.

### Quyền cũ xuất hiện lại sau một thay đổi quản trị

Thiết kế nghiệp vụ phải giữ được quyết định thu hồi trong các lần đồng bộ quyền tiếp theo. Việc đổi nhóm quyền hoặc khôi phục cấu hình không được tự đưa V1 trở lại luồng thông thường. Đối soát lại theo mã phiên bản và phạm vi, thay vì chỉ dựa vào nhãn trên danh sách.

### V2 chưa sẵn sàng hoặc cần thu hồi tiếp

Không bật lại V1 chỉ để người dùng có thứ để xem. Cơ sở áp dụng trạng thái tạm ngừng hoặc quy trình thay thế đã được phê duyệt. Nếu quyết định nghiệp vụ thay đổi, cần căn cứ và phê duyệt mới có lưu vết; thao tác khôi phục kỹ thuật không được tự quyết phiên bản nào là hợp lệ.

### Người nhận đang mở tài liệu tại thời điểm thu hồi

Phải mô tả rõ hiệu lực đối với yêu cầu mới, khả năng cập nhật phiên đang xem và giới hạn của nội dung đã hiển thị. Nếu sản phẩm chưa bảo đảm xóa phần đã lưu ở thiết bị, ghi đúng giới hạn đó. Không dùng xác nhận chặn truy cập tiếp để khẳng định đã thu hồi nội dung trong trí nhớ, ảnh chụp hoặc tệp ngoại tuyến của người nhận.

### Đổi người nhận hoặc gộp hồ sơ trong khi xử lý

Kiểm tra lại quyết định định danh, quan hệ đại diện và quyền hiện hành. Phạm vi bổ sung cần căn cứ được duyệt, liên kết với hồ sơ điều phối ban đầu và giữ lịch sử ai thay đổi phạm vi. Không gửi tài liệu sang thông tin liên lạc mới chỉ vì một hồ sơ vừa được gộp.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách sửa yêu cầu |
|---|---|---|
| “Thu hồi bản cũ” nhưng không có danh sách kênh | Không biết tài liệu còn được cung cấp ở đâu | Lập sổ phát hành; phân P1–P3 trong phạm vi, E1 ngoài kiểm soát thay vì một dòng “thu hồi V1” |
| Đổi trạng thái tài liệu là coi như đã thu hồi | Quyền chia sẻ cũ vẫn chưa được xử lý | Tách ba trạng thái; V1 đã bị thay thế nhưng P3 vẫn có thể “đã gửi yêu cầu” |
| Xóa V1 để ngăn xem | Mất lịch sử đã phát hành và căn cứ điều chỉnh | Chặn luồng thường, lưu V1 ở lịch sử hạn chế kèm căn cứ và người duyệt; không dùng xóa làm bằng chứng thu hồi |
| Tự chuyển mọi quyền V1 sang V2 | Người hết quyền vẫn nhận tài liệu mới | Rà lại người nhận và thời hạn tại lúc cấp; `DD-006` hết hạn không nhận V2 |
| Báo thành công sau khi gửi yêu cầu đối tác | Hồ sơ đóng khi tác động chưa có hiệu lực | Chỉ cộng thành công khi có bằng chứng đúng phạm vi; tại 09:05 ghi 2/3 thay vì 3/3 |
| Thu hồi theo toàn bộ hồ sơ người bệnh | Khóa cả kết quả không liên quan | Giới hạn theo kết quả, V1, bản trình bày và quyền; không đóng V2 của A vì B bị hủy |
| Nói đã xóa bản sao tải về | Cam kết vượt khả năng kiểm soát | Đổi kết luận thành “E1 ngoài kiểm soát, đang theo dõi thông báo”; tách đã gửi khỏi người nhận xác nhận |
| Trộn quyền xem với quyền lợi thanh toán | Phát sinh hoàn/thu hoặc chia sẻ sai | Giữ sổ quyền, sổ phát hành và chứng từ riêng; khoản phải thu bảo hiểm 700.000 không tự mở quyền xem kết quả |

## Bài thực hành

Mỗi bài dùng dữ kiện độc lập, không cộng số tiền hoặc số nghĩa vụ giữa các bài. Chỉ mô tả quy trình quản trị được cấp phép trên dữ liệu giả lập; không tạo liên kết xem thật hay diễn giải nội dung chuyên môn.

### Bài 1. Phân loại sổ phát hành và báo cáo cơ bản

Dùng riêng tình huống giả lập sau, không cộng số liệu vào ca Minh Họa:

- Kết quả `KQ-TH006` có V1 đã phát hành; V2 được duyệt thay thế do sửa tiêu đề hành chính.
- Có bốn mục trong sổ phát hành: một quyền trên cổng người bệnh, một liên kết cho đại diện vừa hết hạn, một bản tại cổng đối tác có cơ chế xác nhận thu hồi, và một bản giấy đã giao.
- Cổng người bệnh và liên kết đã xác minh thu hồi thành công. Đối tác mới xác nhận tiếp nhận yêu cầu. Chưa có phản hồi về thông báo thay thế bản giấy.
- Chỉ định tương ứng có giá trị giả lập 800.000 đồng; người bệnh chịu 250.000, bên chi trả giả lập chịu 550.000. Điều chỉnh này không thay đổi dịch vụ, giá trị hoặc phần chịu.

**Yêu cầu thực hiện:**

1. Lập bảng bốn mục phát hành, ghi khả năng kiểm soát, trạng thái đúng và hành động tiếp theo.
2. Viết một câu báo cáo tiến độ không đánh đồng tiếp nhận yêu cầu với thu hồi thành công.
3. Quyết định người nào có thể nhận V2 theo dữ kiện đã có; nêu điều kiện cần xác minh nếu chưa đủ thông tin.
4. Nêu dữ liệu nhật ký tối thiểu cần có để truy từ V2 về V1 và chứng minh phạm vi thu hồi.
5. Viết ba tiêu chí nghiệm thu cho tình huống đối tác chậm xác nhận, đại diện hết hạn và bản giấy đã giao.
6. Nêu số tiền mỗi bên chịu sau điều chỉnh và giải thích vì sao không tạo thêm khoản hoàn chỉ vì quyền xem V1 bị đóng.

### Bài 2. Xử lý phạm vi khi gộp hồ sơ và hủy lịch trùng

`NB-TH2-A` và `NB-TH2-B` đã có quyết định gộp được duyệt, giữ lịch sử cả hai định danh. Sổ phát hành xác nhận hai quyền `Q-21`, `Q-22` cùng trỏ V1 của `KQ-TH2-X`, lần lượt phát hành từ hai hồ sơ trước gộp. `Q-23` trỏ một kết quả độc lập `KQ-TH2-Y`, không có quyết định điều chỉnh. Lịch `LH-TH2-TRUNG` đã bị hủy vì trùng với lịch dẫn đến lượt khám thực tế `LK-TH2`. Quyết định thu hồi chỉ áp dụng V1 của X. `Q-21` đã xác minh thu hồi; `Q-22` mới gửi yêu cầu. Đại diện trước đây của B đã hết hạn.

**Đầu ra:** Lập bảng phạm vi ba quyền, báo cáo tỷ lệ hoàn tất cho X, nêu cách giữ lịch sử gộp và quyết định cấp bản thay thế cho đại diện. Giải thích hủy lịch trùng có làm đổi phạm vi thu hồi không.

### Bài 3. Tác vụ đến muộn và phiên bản thay thế tiếp

`KQ-TH3` có V1 bị thay thế bởi V2, sau đó V3 được duyệt và chọn là bản hiện hành trước lúc tác vụ cấp V2 được thực hiện. Tài khoản người bệnh `TK-TH3` còn đủ quyền nhận bản hiện hành. Quyền cũ của đại diện `DD-TH3` đã bị thu hồi. Chính sách ca cho phép cấp bản hiện hành đã duyệt sau khi kiểm tra quyền, nhưng cấm tự khôi phục quyền cũ. Một kênh đối tác mới trả xác nhận thu hồi V1; chưa có căn cứ về việc V2 từng được cấp cho họ.

**Đầu ra:** Viết bốn quy tắc quyết định cho tác vụ V2, quyền `TK-TH3`, quyền `DD-TH3` và xác nhận đối tác. Nêu ít nhất năm trường nhật ký đủ phân biệt phiên bản được yêu cầu với phiên bản thực tế đã cấp hoặc lý do không cấp. Không suy diễn V2 đã được thu hồi từ xác nhận chỉ ghi V1.

### Bài 4. Thiết kế nghiệm thu tổng hợp với ngoại lệ tài chính

`KQ-TH4` được điều chỉnh hành chính V1 → V2, V2 đã duyệt và hiện hành. Có hai nghĩa vụ thu hồi kiểm soát được: cổng người bệnh đã xác minh; cổng đối tác chưa phản hồi, chủ sở hữu là vận hành trả kết quả. Một bản giấy đã giao thuộc ngoài kiểm soát. Chính sách giả lập yêu cầu chuyển cấp cho quản lý vận hành tại mốc `D+1`, không đóng hồ sơ như không có tồn đọng; cho phép người bệnh còn đủ quyền xem V2. Dịch vụ A có giá trị 900.000 đồng: người bệnh chịu 350.000, bên chi trả chịu 550.000 chưa thanh toán. Dịch vụ B độc lập trị giá 150.000 đồng do người bệnh chịu, đã thu và vừa hoàn đầy đủ theo phiếu hủy được duyệt. Tổng tiền ban đầu đã thu từ người bệnh là 500.000 đồng.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then bao phủ đối tác quá mốc, bản giấy, cấp V2 và chống hoàn lặp. Tính tỷ lệ thu hồi đã xác minh, tiền thu ròng người bệnh, giá trị dịch vụ còn lại và khoản bên chi trả còn nợ; đề xuất trạng thái hồ sơ điều phối trung thực tại D+1.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1**

1. Cổng người bệnh và liên kết: trong phạm vi, đã xác minh; giữ bằng chứng hiệu lực. Đối tác: trong phạm vi, đã gửi/tiếp nhận yêu cầu, còn mở; vận hành theo dõi xác nhận áp dụng đúng V1. Bản giấy: ngoài khả năng thu hồi; giữ tác vụ thông báo và ghi chưa có phản hồi. Không biến bản giấy thành một kênh đã thu hồi.
2. “Đã xác minh 2/3 nghĩa vụ thu hồi trong phạm vi; đối tác mới xác nhận tiếp nhận, một bản giấy ngoài kiểm soát đang theo dõi thông báo.” Mẫu số ba chỉ gồm những nghĩa vụ có cơ chế thu hồi.
3. Đại diện vừa hết hạn không được cấp V2. Với tài khoản người bệnh, phải xác minh đúng người, quyền hiện hành, phạm vi và chính sách cho cấp khi đối tác chưa hoàn tất; dữ kiện chưa cho phép khẳng định mọi điều kiện đó đã đạt. V2 đã duyệt là cần thiết nhưng chưa đủ.
4. Nhật ký tối thiểu: mã quyết định/người duyệt, mã hồ sơ–lượt khám–chỉ định–kết quả, V1/V2 và quan hệ thay thế, bản trình bày/kênh/mã quyền/người nhận, người thi hành/thời điểm/lần xử lý, trạng thái/bằng chứng hiệu lực, chủ sở hữu và mốc tiếp theo của ngoại lệ. Chỉ lưu mã tham chiếu, không ghi nội dung kết quả hoặc quyền truy cập đang dùng được.
5. Đối tác: khi mới tiếp nhận, Then nhiệm vụ còn mở, chưa cộng vào số thành công. Đại diện: khi xét cấp V2 với quan hệ đã hết hạn, Then không tạo quyền V2 tự động. Bản giấy: khi đã gửi thông báo nhưng chưa có phản hồi, Then báo ngoài kiểm soát và chưa xác nhận người nhận đã biết. Cả ba tiêu chí đều tách hành động đã gửi khỏi tác động được chứng minh.
6. Người bệnh vẫn chịu 250.000; bên chi trả vẫn chịu 550.000; tổng 800.000 đồng. Đề không cho số thực thu nên không suy ra tiền mặt đã nhận; thay quyền xem không phải căn cứ hoàn tiền.

**Bài 2**

| Quyền | Phạm vi và trạng thái | Hành động |
|---|---|---|
| `Q-21` | Đúng X/V1, đã xác minh | Giữ bằng chứng và tham chiếu định danh A trước gộp |
| `Q-22` | Đúng X/V1, đã gửi yêu cầu, còn mở | Theo dõi hiệu lực, giữ tham chiếu B trước gộp |
| `Q-23` | Kết quả Y độc lập, ngoài quyết định | Không thay quyền chỉ vì cùng hồ sơ sau gộp |

Thu hồi X đạt 1/2 nghĩa vụ, không phải 1/3. Lưu căn cứ/người duyệt gộp và các định danh gốc để không bỏ sót `Q-22`, nhưng quyền đại diện đã hết hạn không được kế thừa sang bản thay thế. Hủy lịch trùng không đổi phạm vi X/V1: lịch hẹn không thay thế định danh lượt khám và kết quả.

**Bài 3**

1. Không cấp V2 theo tác vụ đến muộn như bản hiện hành; ghi lý do bản đã bị thay thế và đối chiếu V3.
2. Đánh giá quyền `TK-TH3` theo chính sách ca, rồi cấp V3 đã duyệt và hiện hành, ghi đó là hành động sau đối chiếu chứ không sửa lịch sử yêu cầu V2.
3. Không khôi phục quyền `DD-TH3`; cấp lại cần quyết định mới hợp lệ, không dựa vào việc từng xem bản cũ.
4. Xác nhận đối tác chỉ có giá trị cho V1 trong phạm vi được nêu. Đối chiếu sổ phát hành V2 trước khi kết luận có thêm nghĩa vụ; không tự coi xác nhận V1 là xác nhận V2.

Nhật ký gồm mã tác vụ, mã kết quả, phiên bản yêu cầu V2, phiên bản hiện hành V3, phiên bản thực cấp hoặc lý do không cấp, người nhận, căn cứ/quyết định quyền và thời điểm thi hành. Các trường riêng giữ được dấu vết quyết định đến muộn thay vì làm như yêu cầu ban đầu luôn là V3.

**Bài 4**

- Given đối tác chưa phản hồi, When tới D+1, Then giữ nghĩa vụ mở, chuyển cấp quản lý vận hành, ghi chủ sở hữu và mốc theo dõi tiếp; không ghi thu hồi thành công.
- Given bản giấy đã giao, When tổng hợp báo cáo, Then ghi riêng ngoài kiểm soát, có tác vụ thông báo theo quy trình được duyệt, không khẳng định đã lấy lại giấy.
- Given V2 đã duyệt, hiện hành và người bệnh còn đủ quyền, When xét cấp theo chính sách ca, Then cấp V2 mà không đóng giả nghĩa vụ đối tác hay bật lại V1.
- Given phiếu hoàn B đã hoàn tất, When xử lý lại tác vụ thu hồi V1, Then không hoàn thêm 150.000 và không đổi phần chịu A; tác vụ quyền không tạo chứng từ tài chính.

Thu hồi đã xác minh 1/2 nghĩa vụ trong phạm vi. Thu ròng người bệnh = 500.000 − 150.000 = 350.000 đồng; giá trị còn lại = 900.000 = 350.000 người bệnh chịu + 550.000 bên chi trả chịu; khoản bên chi trả còn nợ 550.000. Hồ sơ ở trạng thái đang xử lý, có ngoại lệ quá mốc và bản giấy ngoài kiểm soát; chưa thể ghi hoàn tất phạm vi kiểm soát vì đối tác chưa có bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Trạng thái V1 “đã bị thay thế” chứng minh điều gì và chưa chứng minh điều gì về các kênh trả kết quả?
2. Vì sao một bản sao ngoài kiểm soát không được cộng vào số thu hồi thành công dù đã gửi thông báo?
3. Ai có thể được xem V1 trong lịch sử sau khi luồng trả kết quả thường đã chặn, và vì sao quyền quản trị kỹ thuật chưa đủ?
4. Một bản ghi AuditEvent có tự chứng minh thu hồi thành công không? Cần đối chiếu thêm gì?
5. Người thanh toán viện phí có mặc nhiên được xem toàn bộ kết quả không? Nêu căn cứ cần kiểm tra.
6. Nếu một thay đổi cấu hình làm quyền cũ xuất hiện lại, BA cần yêu cầu gì để không tái phát hành sai V1?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Chứng minh V1 không còn là bản hiện hành trong mô hình phiên bản; chưa chứng minh quyền cũ đã bị chặn ở mọi kênh. Phải đối chiếu từng nghĩa vụ với bằng chứng có hiệu lực.
2. Gửi thông báo không lấy lại bản sao và chưa chứng minh người nhận đã đọc hoặc ngừng dùng. Nghĩa vụ thông báo phải báo riêng để tỷ lệ trong phạm vi phản ánh đúng tác động.
3. Người được giao nhiệm vụ truy vết, có quyền riêng, mục đích và phạm vi được duyệt mới được xem qua luồng lịch sử có lưu vết. Quyền cấu hình hệ thống không đồng nghĩa được đọc nội dung nhạy cảm.
4. Không. Bản ghi có thể phản ánh yêu cầu hoặc kết quả một sự kiện; phải đối chiếu đúng phiên bản, kênh, phạm vi, trạng thái áp dụng và bằng chứng xác minh theo quy trình.
5. Không. Kiểm tra người nhận, căn cứ chia sẻ, quan hệ đại diện, mục đích/phạm vi và thời hạn theo chính sách; nghĩa vụ thanh toán riêng không thay quyết định quyền đọc.
6. Giữ hiệu lực quyết định thu hồi qua đồng bộ/khôi phục cấu hình, đối soát lại theo mã phiên bản và quyền, giữ tác vụ lỗi có chủ sở hữu nếu chưa đạt. Không chỉ sửa nhãn “đã thu hồi” hoặc tự bật lại V1.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định đủ kết quả, V1, bản thay thế và căn cứ/người duyệt; không dùng mã hồ sơ thay mọi định danh.
- [ ] Kiểm kê bản trình bày, kênh và người nhận; tách rõ nghĩa vụ kiểm soát được với bản sao bên ngoài.
- [ ] Có mốc ngừng cấp V1 và kiểm chứng không phát hành tiếp qua các chức năng thông thường thuộc phạm vi.
- [ ] Tách tiếp nhận yêu cầu, áp dụng và hiệu lực đã xác minh; mỗi kết luận hoàn tất có bằng chứng đúng kênh/phiên bản.
- [ ] Tỷ lệ báo cáo dùng đúng số nghĩa vụ trong phạm vi; không cộng bản giấy hoặc bản tải về vào số thành công.
- [ ] Đánh giá lại quyền và bản hiện hành tại lúc cấp; đại diện hết hạn không tự nhận V2, tác vụ cũ không cấp nhầm khi có V3.
- [ ] Kênh chưa đạt có chủ sở hữu, mốc xử lý và chuyển cấp; đóng có ngoại lệ phải có căn cứ và vẫn hiển thị tồn đọng.
- [ ] V1 còn trong lịch sử hạn chế; quyền quản trị không tự mở quyền xem nội dung; nhật ký không chứa bí mật hay liên kết xem dùng được.
- [ ] Quyết định gộp hồ sơ có phê duyệt và lưu vết; hủy lịch trùng không khóa nhầm kết quả của lượt khám thực tế.
- [ ] Thu hồi không tự phát sinh thu/hoàn hoặc xóa khoản phải thu; đối soát được phần từng bên chịu và tiền thu ròng sau phiếu hủy riêng.
- [ ] Gửi lại cùng nghĩa vụ không nhân đôi số hoàn tất, cấp lại quyền cũ hay gây hoàn tiền lần hai.
- [ ] Tất cả ví dụ dùng mã giả lập, không có nội dung chuyên môn, dữ liệu thật hoặc hướng dẫn vượt quyền; tài liệu tham khảo là nguồn chính thức.

## 12. Tóm tắt

Thu hồi quyền xem bản cũ là quy trình điều phối **phiên bản, quyền, kênh và bằng chứng**. Phải ngừng cung cấp đúng V1 trong phạm vi kiểm soát, rà lại quyền trước khi cấp V2, giữ lịch sử có hạn chế và nói rõ các bản sao không thể lấy lại. Việc này không tự hủy lịch hẹn, gộp hồ sơ, thay đổi chỉ định hay điều chỉnh phần viện phí mỗi bên chịu.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức đã được mở đối chiếu. Bài dùng cố định phiên bản FHIR R4 để tránh trộn khác biệt giữa các bản chuẩn; các mã trạng thái tác vụ và chính sách ca là thiết kế minh họa của bài, không phải yêu cầu bắt buộc từ FHIR.

1. [HL7 FHIR R4 – DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tham chiếu tài liệu, phân biệt trạng thái và quan hệ giữa các tham chiếu tài liệu.
2. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html): ranh giới của FHIR với xác thực, kiểm soát truy cập và hệ thống bảo mật triển khai.
3. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô hình ghi nhận sự kiện phục vụ kiểm toán; quyền đọc nhật ký cần được kiểm soát riêng.
