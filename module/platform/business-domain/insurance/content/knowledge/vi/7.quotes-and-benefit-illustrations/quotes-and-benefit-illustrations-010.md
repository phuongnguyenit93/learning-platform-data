# Quản lý phiên bản báo giá và dấu vết khách hàng xác nhận

> **Trọng tâm:** Một xác nhận chỉ có ý nghĩa nghiệp vụ khi biết đúng người xác nhận, đúng nội dung, đúng phiên bản và đúng mục đích xác nhận. Không chuyển dấu vết từ báo giá cũ sang báo giá mới, không coi việc đã mở tài liệu là đã đồng ý mua, và không dùng báo giá thay cho hợp đồng có hiệu lực khi giải quyết quyền lợi bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dòng báo giá, phương án, phiên bản báo giá, bản tài liệu đã gửi và sự kiện khách hàng xác nhận.
2. Xác định thay đổi nào phải tạo phiên bản mới và thay đổi nào chỉ là sự kiện giao nhận hoặc ghi chú nội bộ.
3. Đặc tả dấu vết đủ để trả lời: ai đã xác nhận điều gì, vào lúc nào, trên bản nào, với tư cách gì.
4. Xử lý đường dẫn phiên bản cũ, báo giá hết hạn, kết quả xác nhận đến muộn, gửi lại nhiều kênh và thao tác đồng thời.
5. Nối báo giá đã được lựa chọn với hồ sơ yêu cầu bảo hiểm, kết quả thẩm định và hợp đồng phát hành mà không đánh đồng các mốc này.
6. Kiểm chứng khả năng truy nguyên khi có hồ sơ bổ sung, yêu cầu trùng hoặc nhiều hồ sơ cùng sử dụng một hạn mức sản phẩm.

## 1. Bối cảnh và phạm vi

Bài học thuộc nghiệp vụ bảo hiểm, không trình bày lại phương pháp quản lý phiên bản tài liệu nói chung. Đối tượng phân tích là số tiền phí, quyền lợi, mức khấu trừ, giới hạn, điều kiện bảo hiểm, giả định minh họa và lời xác nhận mà khách hàng thực sự nhìn thấy.

Các mã, nhân vật, mức phí, ngày tháng và quy tắc vận hành trong ví dụ đều là **dữ liệu giả lập để học phân tích**, không phải sản phẩm đang bán hay tư vấn lựa chọn bảo hiểm. Quy tắc pháp lý, hình thức xác nhận và thời hạn lưu giữ của hệ thống thực tế phải được đối chiếu theo sản phẩm, kênh phân phối, thẩm quyền và quy định áp dụng.

## 2. Vì sao không thể chỉ lưu “báo giá mới nhất”

Một tư vấn viên gửi báo giá có phí 6 triệu đồng. Sau đó khách hàng đổi mức khấu trừ, hệ thống tính lại thành 7,2 triệu đồng. Khách hàng bấm xác nhận trong thư cũ. Nếu màn hình chỉ có `quote_id` và một ô `customer_confirmed = true`, bộ phận phát hành có thể hiểu nhầm rằng khách hàng đã đồng ý mức phí mới.

Sai sót không nằm ở phép tính phí. Nó nằm ở việc mất quan hệ giữa **nội dung đã trình bày** và **hành động xác nhận**.

Một hồ sơ truy nguyên tốt phải trả lời được ít nhất năm câu hỏi:

- Tại thời điểm xác nhận, khách hàng được trình bày bản phí và quyền lợi nào?
- Tài liệu đính kèm thực tế có giống bản đang lưu trong hệ thống không?
- Người thực hiện là bên mua, người được bảo hiểm, người thụ hưởng hay người được ủy quyền?
- Hành động đó là xác nhận đã nhận tài liệu, lựa chọn phương án hay chấp thuận một nội dung cụ thể?
- Khi phát hành có thay đổi sau thẩm định, khách hàng có được trình bày và xác nhận lại phần thay đổi cần thiết không?

**Mới nhất**, **đã gửi**, **đã xác nhận**, **đang được lựa chọn** và **đã dùng để phát hành** là năm thuộc tính khác nhau. Một phiên bản cũ vẫn có thể là bản từng được xác nhận hợp lệ trong lịch sử, nhưng không còn đủ điều kiện sử dụng cho giao dịch mới.

## 3. Những đối tượng cần tách riêng

### 3.1. Dòng báo giá, phương án và phiên bản

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ giả lập |
|---|---|---|
| Dòng báo giá | Tập hợp các lần đề xuất liên quan đến một nhu cầu hoặc hồ sơ tư vấn | `Q-470` |
| Phương án | Một lựa chọn bảo hiểm có thể so sánh với phương án khác | Phương án A: khấu trừ cao; B: khấu trừ thấp |
| Phiên bản báo giá | Ảnh chụp nội dung đã đóng băng của một phương án | `Q-470/B/v2` |
| Bộ tài liệu | Danh sách chính xác các tài liệu đi cùng phiên bản | Bảng phí, bảng quyền lợi, điều kiện, thông báo |
| Lần giao nhận | Một lần gửi hoặc cung cấp bộ tài liệu qua một kênh | Email lần 1, cổng khách hàng lần 2 |
| Yêu cầu xác nhận | Việc mời một chủ thể xác nhận một nội dung cụ thể | Chọn B/v2 để nộp hồ sơ |
| Sự kiện xác nhận | Kết quả hành động và bằng chứng liên quan | Người dùng đã xác thực chọn B/v2 |
| Hồ sơ yêu cầu bảo hiểm | Đề nghị giao kết và dữ liệu phục vụ thẩm định | `APP-470` tham chiếu B/v2 |
| Hợp đồng/phiên bản hợp đồng | Nội dung được phát hành và lịch sử thay đổi hiệu lực | `POL-470/rev1`, phụ lục `rev2` |

Không dùng số phiên bản để biểu diễn phương án: A/v2 là lần sửa của A, không có nghĩa A/v2 tốt hơn B/v1. Nếu khách hàng còn cân nhắc A và B đồng thời, hệ thống phải giữ rõ nhánh và phương án được chọn.

Một phiên bản đã công bố không được sửa âm thầm. Muốn thay đổi nội dung nằm trong phạm vi khách hàng xác nhận, tạo phiên bản hoặc bộ tài liệu thay thế có quan hệ với bản trước. Bản cũ được lưu để giải thích lịch sử, không phải để tiếp tục bán nếu đã bị thay thế hoặc thu hồi.

### 3.2. Báo giá không đồng nghĩa với minh họa hoặc hợp đồng

- **Báo giá** trình bày đề xuất phí và phạm vi theo dữ liệu, giả định, điều kiện và thời hạn sử dụng đã nêu.
- **Minh họa quyền lợi** có thể chứa diễn biến quyền lợi hoặc giá trị theo thời gian. Nếu có yếu tố không bảo đảm, phải giữ chúng tách biệt với phần bảo đảm trong ảnh chụp nội dung.
- **Xác nhận báo giá** phải có mục đích rõ ràng. “Đã nhận”, “đã được giải thích”, “chọn để nộp yêu cầu” và “chấp thuận điều kiện sửa đổi” không được gom thành một nhãn chung.
- **Hồ sơ yêu cầu bảo hiểm** đi vào thẩm định; việc khách hàng chọn một báo giá không tự chứng minh doanh nghiệp đã chấp nhận rủi ro.
- **Hợp đồng phát hành và các thay đổi có hiệu lực** là đầu vào để xác định phạm vi bảo hiểm trong vận hành hợp đồng. Không suy ra hiệu lực bảo hiểm chỉ từ trạng thái xác nhận của báo giá.

NAIC Model Regulation #582, trong phạm vi minh họa bảo hiểm nhân thọ thuộc mô hình đó, phân biệt yếu tố bảo đảm/không bảo đảm và có yêu cầu đối với minh họa sửa đổi khi hợp đồng phát hành khác với đề nghị. Đây là tham chiếu hữu ích về việc gắn xác nhận với đúng bản tài liệu, không phải quy định tự động áp dụng cho mọi sản phẩm tại Việt Nam. [NAIC, Life Insurance Illustrations Model Regulation, mục 4 và 9](https://content.naic.org/sites/default/files/model-law-582.pdf).

## 4. Đúng người và đúng tư cách xác nhận

Không thiết kế một trường `customer_id` thay cho toàn bộ vai trò trong bảo hiểm.

| Vai trò | Cần nhận diện khi quản lý báo giá | Không được mặc nhiên suy ra |
|---|---|---|
| Bên mua bảo hiểm dự kiến | Người lựa chọn phương án, nhận đề xuất và thực hiện các xác nhận thuộc quyền của mình | Có quyền ký mọi nội dung thay cho người được bảo hiểm |
| Người được bảo hiểm dự kiến | Người có rủi ro được đề xuất bảo hiểm; có thể có xác nhận riêng theo sản phẩm và quy định | Đồng nhất với người đóng phí hoặc người nhận mọi khoản chi trả |
| Người thụ hưởng dự kiến | Người được chỉ định cho quyền lợi liên quan nếu sản phẩm có cơ chế này | Có quyền chấp thuận báo giá thay bên mua |
| Người đại diện/được ủy quyền | Tư cách, phạm vi, thời hạn và tài liệu chứng minh quyền đại diện | Mọi tài khoản cùng gia đình đều có thẩm quyền |
| Tư vấn viên/đại lý | Người trình bày, giải thích và thực hiện nghiệp vụ trong phạm vi được giao | Được tự đánh dấu thay khách hàng rằng khách hàng đã đồng ý |
| Thẩm định/phát hành | Người quyết định hoặc thực hiện bước tiếp theo theo phân quyền | Được sửa nội dung đã xác nhận để khớp kết quả thẩm định |

Ví dụ, Lan là bên mua dự kiến, Minh là người được bảo hiểm, Hoa là người thụ hưởng dự kiến cho quyền lợi tử vong do tai nạn của sản phẩm giả lập. Xác nhận lựa chọn gói của Lan không thay thế xác nhận riêng của Minh nếu quy trình yêu cầu Minh khai báo hoặc chấp thuận nội dung liên quan. Tên Hoa trên báo giá cũng không chứng minh Hoa được nhận tiền cho mọi quyền lợi y tế.

BA cần chốt **ma trận vai trò × loại xác nhận × sản phẩm × điều kiện đại diện** với chủ nghiệp vụ. Việc xác thực tài khoản trả lời một phần câu hỏi “người thao tác là ai”; việc kiểm tra tư cách trả lời câu hỏi khác: “người này được xác nhận nội dung gì trong hồ sơ này?”.

## 5. Khi nào tạo phiên bản mới

### 5.1. Quy tắc xuất phát từ nội dung được trình bày

Mỗi sản phẩm cần danh mục trường ảnh hưởng đến báo giá và mức thay đổi làm phát sinh nghĩa vụ trình bày lại. Không chỉ so sánh tổng phí: phí giữ nguyên nhưng một quyền lợi bị loại trừ vẫn có thể là thay đổi quan trọng.

| Thay đổi | Xử lý theo mô hình trong bài | Lý do |
|---|---|---|
| Tăng/giảm số tiền bảo hiểm, hạn mức chung hoặc hạn mức con | Tạo phiên bản mới, đánh giá lại xác nhận | Khách hàng đang lựa chọn phạm vi khác |
| Đổi mức khấu trừ, đồng chi trả, phạm vi địa lý hoặc thời gian chờ | Tạo phiên bản mới | Tác động điều kiện và số tiền có thể được chi trả |
| Đổi tuổi tính phí, nghề nghiệp, người được bảo hiểm hoặc dữ liệu đánh giá rủi ro | Tạo phiên bản và tính lại khi quy tắc sản phẩm yêu cầu | Đầu vào và kết quả có thể khác |
| Đổi biểu phí, quy tắc sản phẩm hoặc điều kiện thẩm định | Tạo phiên bản mới gắn bộ quy tắc tương ứng | Không thể tái lập kết quả chỉ bằng dữ liệu khách hàng |
| Đổi giả định hoặc kịch bản minh họa không bảo đảm | Tạo phiên bản mới | Khách hàng cần biết giả định đã thay đổi |
| Thêm điều khoản loại trừ sau thẩm định | Tạo đề xuất sửa đổi và yêu cầu xác nhận thích hợp | Bản cũ không chứng minh sự đồng ý với loại trừ mới |
| Gửi lại chính bộ tài liệu không đổi | Thêm lần giao nhận, giữ nguyên phiên bản | Không có thay đổi nội dung đề xuất |
| Đổi địa chỉ email nhận tài liệu | Cập nhật thông tin liên hệ có lịch sử, thêm lần giao nhận | Không tự làm đổi phí/quyền lợi nhưng cần kiểm tra đúng người nhận |
| Thêm ghi chú nội bộ không được trình bày cho khách hàng | Thêm sự kiện nội bộ, không sửa ảnh chụp báo giá | Ghi chú không phải nội dung khách hàng xác nhận |
| Sửa tài liệu khách hàng đã được cung cấp, kể cả lỗi trình bày | Tạo bản tài liệu mới và đánh giá tác động | Không được để cùng mã tài liệu trỏ tới hai nội dung khác nhau |

Nếu sửa lỗi chính tả không làm đổi nghĩa, chủ nghiệp vụ có thể quy định không phải lấy lại một số loại xác nhận. Tuy nhiên, hệ thống vẫn phải lưu bản tài liệu trước/sau, lý do và quyết định đánh giá tác động. Không được gắn dấu vết xác nhận cũ trực tiếp vào tệp mới rồi làm như khách hàng đã nhìn thấy tệp mới.

### 5.2. Bốn quan hệ cần giữ

1. **`supersedes`**: phiên bản mới thay phiên bản cũ trong cùng phương án.
2. **`derived_from`**: phương án hoặc đề xuất được tạo từ một bản trước nhưng có mục tiêu so sánh khác.
3. **`selected_for_application`**: phiên bản thực sự được dùng để lập hồ sơ yêu cầu bảo hiểm.
4. **`issued_from` và đối chiếu sai khác**: hợp đồng phát hành liên hệ với đề xuất nào, có khác gì sau thẩm định.

Không suy ra quan hệ thứ ba từ số phiên bản lớn nhất. Có thể vừa tạo B/v3 để khách hàng cân nhắc nhưng A/v2 vẫn là phương án đang được lựa chọn. Ngược lại, khi B/v3 được công bố để thay thế B/v2, việc dùng lại B/v2 phải đi qua quy tắc hiệu lực của chính B/v2, không dựa vào thói quen của tư vấn viên.

## 6. Ảnh chụp phiên bản phải chứa những gì

Một `version_id` chỉ là nhãn. Để tái hiện nội dung, cần đóng băng những thành phần quyết định kết quả và những gì khách hàng được trình bày.

| Nhóm | Nội dung cần xác định | Câu hỏi kiểm chứng |
|---|---|---|
| Định danh | Dòng báo giá, phương án, phiên bản, bản trước, lý do sửa | Có phân biệt hai nhánh cùng số phiên bản không? |
| Chủ thể | Vai trò của bên mua, người được bảo hiểm, người thụ hưởng dự kiến | Ai đang được đề xuất bảo hiểm trong bản này? |
| Đầu vào rủi ro | Thông tin được phép sử dụng để tính phí, nguồn và thời điểm dữ liệu | Có thể giải thích vì sao phí thay đổi không? |
| Sản phẩm và quy tắc | Mã sản phẩm, phiên bản điều khoản, biểu phí, quy tắc thẩm định | Tính lại bằng quy tắc mới có vô tình làm thay lịch sử không? |
| Phạm vi và phí | Quyền lợi, loại trừ, hạn mức, khấu trừ, đồng chi trả, phí, kỳ đóng, tiền tệ | Có đủ phân biệt hai đề xuất có cùng tổng phí không? |
| Giả định | Ngày bắt đầu dự kiến, độ tuổi tính phí, giả định minh họa, phần bảo đảm/không bảo đảm | Đâu là giả định, đâu là điều kiện cam kết? |
| Thời gian | Thời điểm tạo/công bố, hạn dùng báo giá, múi giờ, điều kiện hết hiệu lực sớm | Xác nhận tại mốc biên có được tiếp nhận không? |
| Tài liệu | Mã và phiên bản từng tệp, mẫu biểu, ngôn ngữ, dấu vân tay nội dung | Mở lại có đúng tệp đã gửi không? |
| Phê duyệt | Người/cơ chế duyệt, kết quả, phạm vi quyền hạn | Bản đã gửi có được phép công bố chưa? |
| Hạn chế | Điều kiện chờ thẩm định, điều kiện áp dụng phí, ghi chú phạm vi | Người đọc có thể nhầm báo giá với bảo hiểm đã có hiệu lực không? |

**Dấu vân tay nội dung** như mã băm hỗ trợ phát hiện nội dung khác nhau. Nó không tự chứng minh người ký là ai, quyền đại diện, thời điểm thực tế hay sự tự nguyện chấp thuận. Không thay quy trình bằng câu “có hash nên đủ bằng chứng”.

Trong cùng một phiên bản, bảng quyền lợi và bảng phí phải cùng thuộc một bộ tài liệu đã khóa. Nếu màn hình tải phí v3 nhưng liên kết PDF mở quyền lợi v2, hệ thống chưa có một gói xác nhận nhất quán, dù từng tệp riêng lẻ đều còn nguyên vẹn.

## 7. Quản lý trạng thái trên ba trục

### 7.1. Trục nội dung báo giá

Ví dụ trạng thái: `DRAFT`, `PUBLISHED`, `SUPERSEDED`, `EXPIRED`, `WITHDRAWN`.

- `DRAFT`: còn có thể sửa trong quyền hạn được giao, chưa dùng làm bản xác nhận chính thức.
- `PUBLISHED`: ảnh chụp đã được khóa và được phép cung cấp.
- `SUPERSEDED`: bị thay thế trong nhánh, vẫn giữ lịch sử.
- `EXPIRED`: đã hết khoảng thời gian sử dụng theo quy tắc.
- `WITHDRAWN`: bị thu hồi theo quyết định nghiệp vụ, có lý do và người thực hiện.

### 7.2. Trục giao nhận

Ví dụ sự kiện: `SEND_REQUESTED`, `DELIVERY_CONFIRMED`, `DELIVERY_FAILED`, `OPEN_OBSERVED`, `DOWNLOAD_OBSERVED`.

Không dùng sự kiện mở thư hoặc tải tệp để tự động phát sinh `ACCEPTED`. Cơ chế quan sát mở thư cũng không đủ chứng minh khách hàng đã đọc toàn bộ và hiểu quyền lợi.

### 7.3. Trục xác nhận và lựa chọn

Ví dụ: `NOT_REQUESTED`, `PENDING`, `RECEIVED`, `VERIFIED`, `REJECTED`, `REQUIRES_RECONFIRMATION`.

`RECEIVED` nghĩa là đã tiếp nhận một kết quả; `VERIFIED` nghĩa là các kiểm tra nghiệp vụ được quy định đã đạt. Có thể cần kiểm tra bất đồng bộ, chẳng hạn xác thực kết quả từ nhà cung cấp ký hoặc đối chiếu bản giấy. Đừng đánh dấu thành công cuối cùng ngay khi giao diện trả về “đã gửi”.

```mermaid
flowchart TD
    A["Soạn phương án"] --> B["Kiểm tra và đóng băng phiên bản"]
    B --> C["Công bố bộ tài liệu"]
    C --> D["Gửi tới đúng người và đúng vai trò"]
    D --> E["Tiếp nhận hành động xác nhận"]
    E --> F{"Đúng phiên bản và đủ điều kiện?"}
    F -->|Không| G["Lưu sự kiện và lý do không dùng được"]
    G --> H["Trình bày bản hợp lệ hoặc xử lý ngoại lệ"]
    H --> D
    F -->|Có| I["Xác minh bằng chứng và ghi lựa chọn"]
    I --> J["Lập hồ sơ yêu cầu bảo hiểm"]
    J --> K{"Thẩm định thay đổi đề xuất?"}
    K -->|Có| L["Tạo phiên bản sửa đổi và đối chiếu"]
    L --> C
    K -->|Không| M["Chuyển phát hành theo điều kiện áp dụng"]
```

Sơ đồ mô tả luồng nghiệp vụ, không tuyên bố rằng bước M luôn đủ để làm bảo hiểm có hiệu lực. Các điều kiện hiệu lực, thu phí và chấp nhận rủi ro phải có quy tắc riêng trong sản phẩm.

## 8. Thiết kế dấu vết khách hàng xác nhận

### 8.1. Một bằng chứng phải gắn được vào một phát biểu

Không lưu mỗi giá trị “đồng ý”. Lưu ý nghĩa của câu mà người dùng đã xác nhận, ví dụ:

> Tôi lựa chọn phương án B, phiên bản 2 của báo giá Q-470 để tiếp tục nộp yêu cầu bảo hiểm. Tôi đã được cung cấp bộ tài liệu được liệt kê trên màn hình này. Việc lựa chọn báo giá chưa phải thông báo bảo hiểm đã có hiệu lực.

Đây chỉ là nội dung minh họa để BA phân tích. Câu chữ thực tế cần được chủ sản phẩm và bộ phận có thẩm quyền duyệt; không dùng mẫu này làm tuyên bố pháp lý chung.

Nếu quy trình còn có xác nhận đã được giải thích phần không bảo đảm, chấp thuận đề xuất sau thẩm định hoặc xác nhận riêng của người được bảo hiểm, mỗi mục phải có mã mục đích và điều kiện hoàn tất của nó. Không dùng sự đồng ý nhận tiếp thị để chứng minh khách hàng đã lựa chọn bảo hiểm.

### 8.2. Dữ liệu tối thiểu để truy nguyên

| Trường/nhóm dữ liệu | Ý nghĩa cần giữ |
|---|---|
| `acknowledgement_id`, `request_id` | Phân biệt yêu cầu và kết quả xác nhận; hỗ trợ đối chiếu gửi lại |
| `quote_id`, `option_id`, `version_id` | Đích nội dung chính xác; không chỉ lưu “latest” |
| `document_manifest_id`, dấu vân tay các tệp | Bộ nội dung đã trình bày, không chỉ URL có thể thay đổi |
| `statement_id`, `statement_version`, `purpose` | Người dùng đã xác nhận phát biểu nào, cho mục đích nào |
| `actor_ref`, `role`, `authority_ref` | Người thao tác, tư cách và căn cứ đại diện khi cần |
| `channel`, `authentication_result` | Kênh và kết quả xác thực theo cơ chế được phê duyệt |
| `action`, `outcome`, `reason_code` | Đồng ý/từ chối, tiếp nhận/xác minh/không dùng được và lý do |
| `occurred_at`, `received_at`, múi giờ/độ tin cậy thời gian | Phân biệt thời gian hành động và thời gian hệ thống nhận |
| `evidence_ref`, thông tin kiểm tra bằng chứng | Vị trí lưu có kiểm soát và kết quả kiểm tra; không phát tán bằng chứng vào mọi log |
| `correlation_id`, khóa chống xử lý lặp | Nối sự kiện giữa kênh bán, xác nhận và lập hồ sơ |

Dữ liệu chi tiết bổ sung phải có mục đích rõ ràng. Không ghi mã OTP còn giá trị, khóa bí mật, toàn bộ dữ liệu sức khỏe hay giấy tờ định danh vào nhật ký sự kiện chung. Dấu vết cần đủ để kiểm chứng nhưng vẫn phải hạn chế truy cập theo vai trò.

Tại Việt Nam, Điều 10 và 11 Luật Giao dịch điện tử số 20/2023/QH15 đề cập tính toàn vẹn, khả năng truy cập và các căn cứ đánh giá giá trị chứng cứ của thông điệp dữ liệu. Từ đó, bài học rút ra yêu cầu thiết kế phải bảo toàn nội dung và nguồn gốc; không kết luận rằng một thao tác OTP bất kỳ đương nhiên đủ cho mọi giao dịch bảo hiểm. [Cổng Thông tin điện tử Chính phủ, Luật Giao dịch điện tử và bản toàn văn đính kèm](https://vanban.chinhphu.vn/?classid=1&docid=208421&orggroupid=1&pageid=27160).

### 8.3. Nhật ký nghiệp vụ không phải một ô ghi chú

Một sự kiện quan trọng cần biết loại sự kiện, thời điểm, chủ thể, đối tượng và kết quả. Không cho người bán sửa thẳng lịch sử khách hàng xác nhận. Nếu cần đính chính, tạo sự kiện đính chính liên kết với sự kiện gốc, nêu người thực hiện và lý do.

NIST SP 800-53 Rev. 5 có các kiểm soát AU-3 về nội dung bản ghi kiểm toán và AU-9 về bảo vệ thông tin kiểm toán. Trong bài này chúng được dùng như tham chiếu thiết kế kiểm soát, không phải một quy định bảo hiểm bắt buộc áp dụng chung. [NIST, Security and Privacy Controls, nhóm AU](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).

BA cần làm rõ thêm: ai được xem bằng chứng; ai được xuất hồ sơ; ai được thay đổi cấu hình ghi nhận; thời hạn lưu theo căn cứ nào; xử lý khi có yêu cầu bảo toàn hồ sơ; cách khôi phục tài liệu sau sự cố. Không sao chép thời hạn lưu của một thị trường hoặc loại sản phẩm sang mọi sản phẩm khác.

## 9. Quy tắc nghiệp vụ mẫu

Những quy tắc sau là đặc tả **của mô hình học tập**, cần điều chỉnh khi áp dụng vào sản phẩm thực tế.

| Mã | Quy tắc | Kết quả kiểm chứng |
|---|---|---|
| BR-01 | Mỗi bản công bố có định danh duy nhất trong dòng báo giá và phương án | Không tồn tại hai nội dung dưới cùng một định danh phiên bản |
| BR-02 | Nội dung công bố và bộ tài liệu tương ứng không sửa tại chỗ | Sửa đổi tạo bản mới, giữ quan hệ và lý do |
| BR-03 | Mọi xác nhận có đích là một phiên bản và một mục đích cụ thể | Không có xác nhận chỉ gắn ở cấp dòng báo giá |
| BR-04 | Gửi, nhận, mở, tải và chấp thuận là các sự kiện riêng | Gửi thành công không tự chuyển sang đã chấp thuận |
| BR-05 | Kiểm tra quyền xác nhận theo vai trò, sản phẩm và quyền đại diện | Sai tư cách không tạo lựa chọn hợp lệ |
| BR-06 | Kiểm tra hiệu lực sử dụng tại thời điểm có thẩm quyền mà sản phẩm quy định | Hết hạn hoặc bị thu hồi không được âm thầm sử dụng |
| BR-07 | Trong ca mẫu, bản bị thay thế không nhận xác nhận để lựa chọn mới | Vẫn lưu hành động đến từ đường dẫn cũ và lý do không dùng được |
| BR-08 | Một kết quả lặp không làm phát sinh nhiều lựa chọn hoặc nhiều hồ sơ | Có khóa đối chiếu và kết quả xử lý nhất quán |
| BR-09 | Khi nội dung quan trọng đổi, đánh giá lại xác nhận theo từng mục đích | Không sao chép cờ đồng ý của bản trước |
| BR-10 | Hồ sơ nộp thẩm định tham chiếu bản được chọn, không tra bản mới nhất động | Có thể tái hiện chính đề xuất đã nộp |
| BR-11 | Trước phát hành, đối chiếu kết quả thẩm định với nội dung khách hàng được trình bày | Chênh lệch cần xử lý được ghi rõ trước khi đi tiếp |
| BR-12 | Xác nhận không tự sửa ngày hiệu lực hoặc nội dung hợp đồng đã phát hành | Thay đổi hợp đồng theo quy trình và mốc hiệu lực riêng |

Hạn dùng báo giá cần được biểu diễn không nhập nhằng. Ví dụ ca mẫu sử dụng khoảng `published_at <= t < valid_until_exclusive`. Nếu `valid_until_exclusive` là `2026-12-06T00:00:00+07:00`, thời điểm đúng bằng mốc đó đã nằm ngoài hạn. Câu “có giá trị đến ngày 05/12” trên giao diện phải được hiển thị và giải thích nhất quán với quy tắc này.

Nếu quy trình giấy cho phép hành động trước hạn nhưng nhập hệ thống sau hạn, BA phải đặc tả cách xác minh thời điểm hành động và ai quyết định ngoại lệ. Không lấy `received_at` để mặc nhiên bác bỏ, cũng không tin mọi thời gian do thiết bị khách gửi lên. Trong ca trực tuyến dưới đây, thời điểm xác nhận là thời điểm máy chủ tiếp nhận và kiểm tra hành động, theo quy tắc giả lập đã chọn.

## 10. Ví dụ hoàn chỉnh: Q-470 từ gửi báo giá đến truy nguyên quyền lợi

### 10.1. Dữ kiện và giả định

Sản phẩm giả lập `HEALTH-LAB` có các quyền lợi y tế cùng dùng một hạn mức năm. Mọi số tiền dưới đây tính bằng **triệu đồng**. Lan là bên mua dự kiến, Minh là người được bảo hiểm; Hoa được chỉ định dự kiến cho quyền lợi tử vong do tai nạn riêng nếu được phát hành, không có quyền xác nhận thay Lan.

Ở phần y tế của ca mẫu:

- Mức khấu trừ áp dụng **một lần cho mỗi sự kiện điều trị**, kể cả khi bổ sung hồ sơ của cùng sự kiện.
- Không có đồng chi trả, hạn mức con hoặc quyền lợi hoàn trả khác trong các phép tính minh họa.
- Các chi phí được nêu trong phần tính toán đã được giả định là hợp lệ, thuộc phạm vi, đáp ứng thời gian chờ và điều kiện cần thiết.
- Hạn mức năm là hạn mức chung cho các quyền lợi y tế được xét. Không lấy hạn mức quyền lợi tử vong để cộng vào hạn mức y tế.
- Trình tự ghi nhận hạn mức trong ví dụ là tuần tự, các khoản “đã chi” đã được ghi sổ cuối cùng; không có khoản dự phòng hoặc phê duyệt đang chờ khác.

| Phiên bản | Nội dung chính | Trạng thái/xác nhận liên quan |
|---|---|---|
| Q-470/B/v1 | Phí năm 6,0; hạn mức y tế năm 100; khấu trừ 1,0/sự kiện | Gửi email ngày 01/12/2026; chưa được lựa chọn |
| Q-470/B/v2 | Phí năm 7,2; hạn mức y tế năm 150; khấu trừ 0,5/sự kiện | Công bố ngày 02/12/2026, thay v1; gửi qua cổng khách hàng |
| Q-470/B/v3 | Phí năm 7,8; giữ hạn mức 150 và khấu trừ 0,5; thêm loại trừ X sau thẩm định | Đề xuất sửa đổi ngày 03/12/2026; cần trình bày và xác nhận thích hợp lại |

Cả ba bản có hạn dùng được ghi rõ; v3 có `valid_until_exclusive = 2026-12-06T00:00:00+07:00`. Loại trừ X chỉ là nhãn giả lập; không cần dữ liệu bệnh lý của một người thật để phân tích phiên bản.

### 10.2. Dòng thời gian và quyết định

| Mốc giả lập, UTC+07 | Sự kiện | Xử lý và dấu vết cần có |
|---|---|---|
| 01/12, 09:00 | v1 được công bố và gửi email | Lưu ảnh chụp v1, bộ tài liệu và lần gửi E1 |
| 02/12, 10:00 | Theo yêu cầu của Lan, công bố v2 thay v1 | Lưu lý do thay đổi; đánh dấu v1 bị thay thế; không xóa E1 |
| 02/12, 10:05 | Lan mở thư cũ và chọn xác nhận v1 | Lưu hành động nhắm tới v1; không ghi Lan đã đồng ý v2; hướng dẫn xem bản hiện hành |
| 02/12, 10:20 | Lan mở đầy đủ bộ tài liệu v2 và thực hiện xác nhận lựa chọn | Kiểm tra người, tư cách, phiên bản, thời hạn; lưu bằng chứng A2 cho v2 |
| 02/12, 10:21 | Hệ thống lập APP-470 | Chốt tham chiếu v2, không dùng biến “bản mới nhất” |
| 03/12, 15:00 | Thẩm định đề xuất thêm loại trừ X và đổi phí | Giữ APP-470 và lịch sử v2; tạo v3, lập bảng sai khác, đánh dấu cần xác nhận nội dung sửa đổi |
| 04/12, 09:00 | Lan xác nhận đề xuất v3 theo quy trình; các xác nhận riêng cần thiết cũng hoàn tất | Lưu bằng chứng A3 cho v3; A2 vẫn thuộc v2, không đổi đích |
| 04/12, 11:00 | Hồ sơ đủ điều kiện chuyển phát hành trong ca mẫu | Đối chiếu nội dung dự kiến phát hành với v3 và bằng chứng cần thiết |
| 01/01/2027 | POL-470/rev1 bắt đầu hiệu lực theo giả định hợp đồng | Lưu bộ điều khoản và phạm vi thực tế của rev1; không gọi v3 là hợp đồng |

### 10.3. Phân tích 1: Lan xác nhận v1 sau khi v2 đã công bố

Theo BR-07 của ca mẫu, v1 không đủ điều kiện được chọn mới vì đã bị thay thế. Tuy vậy, hành động của Lan là một sự kiện có thật và cần giữ: người thao tác, thời điểm, đích v1 và kết quả không sử dụng được.

Kết quả đúng không phải “không có gì xảy ra”, cũng không phải “Lan đã đồng ý v2”. Giao diện cần nói rõ bản đang mở đã có bản thay thế, cung cấp v2 và yêu cầu hành động thích hợp trên v2. Không thay nội dung phía sau đường dẫn v1 bằng v2, vì như vậy dấu vết không còn phản ánh đúng tài liệu Lan đang xác nhận.

### 10.4. Phân tích 2: v2 đã được chọn nhưng thẩm định tạo v3

Chênh lệch gồm phí tăng 0,6 triệu đồng và bổ sung loại trừ X. Đây không phải ghi chú nội bộ. Phiên bản v2 cùng A2 chứng minh lịch sử lựa chọn ban đầu, không chứng minh Lan đã chấp thuận nội dung v3.

Hệ thống phải lập danh sách thay đổi có nghĩa nghiệp vụ, trình bày v3 và kiểm tra các xác nhận cần có trước khi bước phát hành được tiếp tục. Nếu chỉ đổi `quote.current_version = v3` trong APP-470 mà giữ cờ `accepted = true`, hồ sơ sẽ thể hiện sai sự đồng ý của khách hàng.

Khi khách hàng từ chối v3, giữ kết quả từ chối và dừng hoặc chuyển hướng hồ sơ theo quy trình. Không tự quay lại v2 để phát hành nếu v2 không còn là đề xuất được doanh nghiệp chấp nhận sau thẩm định.

### 10.5. Phân tích 3: hợp đồng đổi sau này không làm đổi lịch sử báo giá

Giả sử phụ lục `POL-470/rev2` nâng hạn mức y tế lên 200 và giảm khấu trừ xuống 0,25, **có hiệu lực từ 01/07/2027**. Một sự kiện điều trị xảy ra ngày 20/06/2027 nhưng đến tháng 8 mới đủ hồ sơ không được tự động áp các mức mới này.

Phải chọn phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện và các điều khoản thời gian liên quan. Trong giả định ca mẫu, sự kiện ngày 20/06 thuộc `rev1`, với hạn mức 150 và khấu trừ 0,5. Báo giá v3 giúp giải thích quá trình tư vấn/phát hành, nhưng căn cứ tính quyền lợi là hợp đồng rev1 và sổ sử dụng hạn mức phù hợp, không phải v3 hay rev2 chỉ vì chúng dễ tìm trên màn hình.

### 10.6. Phân tích 4: hồ sơ bổ sung, yêu cầu trùng và hạn mức chung

Trước các sự kiện dưới đây, sổ hạn mức y tế của rev1 đã ghi nhận chi 120. Phần còn lại của hạn mức 150 là 30. Hai sự kiện đều xảy ra trước 01/07, cùng thuộc nhóm quyền lợi dùng chung hạn mức năm trong ca mẫu.

| Bước | Dữ kiện | Phép tính theo giả định | Chi thêm | Còn lại |
|---|---|---|---:|---:|
| 0 | Đã chi trước đó 120 | 150 − 120 | 0 | 30 |
| 1 | Sự kiện C1 ngày 20/06; chi phí hợp lệ 21 | Sau khấu trừ: 21 − 0,5 = 20,5; nhỏ hơn phần còn lại 30 | 20,5 | 9,5 |
| 2 | Bổ sung chứng từ hợp lệ 4 cho chính C1 | Tổng chi phí C1 là 25; tổng quyền lợi trước trần 25 − 0,5 = 24,5; trừ đã chi C1 là 20,5 | 4,0 | 5,5 |
| 3 | Gửi lại đúng yêu cầu bổ sung ở bước 2 | Nhận diện kết quả lặp; không chi lại và không trừ lại hạn mức | 0 | 5,5 |
| 4 | Sự kiện C2 ngày 25/06; chi phí hợp lệ 10 | Sau khấu trừ là 9,5; bị giới hạn bởi phần còn lại 5,5 | 5,5 | 0 |

Tổng cuối cùng: `120 + 20,5 + 4 + 5,5 = 150`. Khấu trừ của C1 chỉ áp một lần khi xét tổng quyền lợi của C1; không trừ thêm 0,5 chỉ vì có một đợt bổ sung. Việc kiểm tra chứng từ bổ sung phải xác định đúng sự kiện, dòng chi phí mới và khoản đã giải quyết; không coi “có tệp mới” là một sự kiện điều trị mới.

Đây là kiểm chứng đầu cuối của liên kết dữ liệu: báo giá được lựa chọn → đề xuất sau thẩm định → hợp đồng phát hành → phiên bản có hiệu lực tại sự kiện → sổ hạn mức dùng chung. Việc có chữ ký ở v3 không cho phép bỏ qua kiểm tra hồ sơ bổ sung, yêu cầu trùng và phần hạn mức đã dùng bởi hồ sơ khác.

### 10.7. Ngoại lệ ở mốc hết hạn

Giả sử v3 chưa được xác nhận, Lan bấm nút vào đúng `2026-12-06T00:00:00+07:00`. Với khoảng hiệu lực đã khai báo, phiên bản đã hết hạn tại thời điểm đó. Hệ thống lưu hành động và lý do, không tạo lựa chọn hợp lệ, không tự gia hạn bằng cách đổi ngày trên v3.

Nếu nghiệp vụ cho phép đề xuất lại cùng mức phí, phải tạo bản mới qua quy trình có thẩm quyền, ghi nguồn gốc từ v3 và yêu cầu xác nhận phù hợp. “Số tiền giống nhau” không đủ để dùng lại bằng chứng của một giao dịch đã hết hạn.

### 10.8. Sản phẩm bàn giao: gói truy nguyên đã điền cho Q-470

Bảng sau là đầu ra nghiệp vụ của ca thuận, được hoàn thiện qua các mốc ở mục 10.2. Các mã M2, M3, R3 và ST-REVISED/1 được bổ sung để định danh bộ tài liệu, yêu cầu và phát biểu trong chính ca giả lập, không phải tên mẫu biểu của một doanh nghiệp thật.

| Thành phần bàn giao | Giá trị đã chốt | Điều kiện kiểm chứng trước khi dùng |
|---|---|---|
| Lựa chọn nộp hồ sơ ban đầu | APP-470 tham chiếu Q-470/B/v2; A2 thuộc v2 và bộ tài liệu M2 | Mở lại đúng bản phí 7,2; hạn mức 150; khấu trừ 0,5 đã trình bày ngày 02/12 |
| Đề xuất sau thẩm định | Q-470/B/v3 thay v2; phí 7,8; hạn mức 150; khấu trừ 0,5; thêm loại trừ X | Bảng sai khác ghi tăng phí 0,6 và thêm X; bản v2/A2 không bị sửa |
| Bộ tài liệu trình bày lại | M3 gồm bảng phí v3, bảng quyền lợi v3 và nội dung loại trừ X của v3 | Kiểm tra toàn vẹn từng tài liệu, truy cập lại đúng bộ; không ghép PDF v2 vào M3 |
| Yêu cầu xác nhận sửa đổi | R3 đích Q-470/B/v3 + M3 + phát biểu ST-REVISED/1; mục đích chấp thuận đề xuất sửa đổi | Phát biểu nêu rõ đề xuất v3, thay đổi so với v2 và chưa xác lập hiệu lực bảo hiểm |
| Kết quả xác nhận | A3 của Lan, vai trò bên mua dự kiến; R3; 04/12/2026 09:00 UTC+07; kết quả VERIFIED trong ca thuận | Đã kiểm tra danh tính, tư cách, thời hạn, nội dung và tham chiếu bằng chứng có kiểm soát; không dùng A2 thay A3 |
| Cửa kiểm soát phát hành | 04/12/2026 11:00: APP-470 đủ điều kiện chuyển phát hành, đề xuất được chấp thuận là v3; các xác nhận riêng cần thiết đã hoàn tất | Đối chiếu dự thảo hợp đồng với v3 và danh sách xác nhận bắt buộc; không đọc con trỏ “latest” để chọn nội dung |
| Kết quả hợp đồng | POL-470/rev1 hiệu lực từ 01/01/2027 theo giả định đã nêu; liên kết nguồn v3 và gói xác nhận tương ứng | Lưu bộ điều khoản hợp đồng thực tế; thời điểm đủ điều kiện chuyển phát hành không thay cho ngày bắt đầu hiệu lực |
| Kết quả truy nguyên C1/C2 | Cả hai sự kiện thuộc rev1; sổ hạn mức ghi tổng đã chi 150 sau các bước ở mục 10.6 | Hồ sơ bổ sung C1 chỉ chi thêm 4; bản lặp không chi thêm; C2 chỉ còn 5,5 được chi |

**Cách sử dụng sản phẩm:** bộ phận phát hành nhận APP-470 cùng gói v3/M3/R3/A3, kiểm tra đầy đủ trước khi phát hành và nối hợp đồng thực tế với gói đó. Bộ phận quyền lợi truy từ hợp đồng đến phiên bản hiệu lực tại ngày sự kiện; chỉ quay lại báo giá khi cần giải thích quá trình đề xuất, không lấy hạn mức báo giá thay cho hạn mức hợp đồng.

**Nhánh bị chặn:** nếu R3 chỉ trả về trạng thái RECEIVED hoặc một tệp trong M3 không mở lại được, gói bàn giao chưa đạt. Giữ kết quả đã nhận và lỗi kiểm chứng, chưa đánh dấu VERIFIED, chặn bước cần bằng chứng hoặc chuyển quy trình ngoại lệ có thẩm quyền; không “vá” bằng cách lấy A2 của v2. Thiết kế này giữ ba ranh giới: lịch sử lựa chọn ban đầu, sự đồng ý với sửa đổi và hiệu lực hợp đồng thực tế.

## 11. Tình huống vận hành cần đặc tả trước khi xây dựng

### 11.1. Hai tư vấn viên sửa cùng một phương án

Một người đang tạo v3, người khác tạo v4 từ v2. BA cần chỉ rõ quyền công bố, bản nền và cách phát hiện xung đột. Không cho phép ghi đè thầm lặng. Người duyệt phải thấy thay đổi dựa trên bản nào và khách hàng đang được trình bày bản nào.

### 11.2. Hai kênh gửi cùng phiên bản

Email và cổng khách hàng có thể cùng gửi v2. Đây là hai lần giao nhận, không phải hai phiên bản. Một kết quả xác nhận hợp lệ có thể hoàn tất yêu cầu tương ứng theo quy tắc, nhưng kết quả gửi lại không được tạo hai hồ sơ yêu cầu bảo hiểm.

Không gộp máy móc mọi hành động của cùng một người: người đó có thể cần xác nhận hai mục đích khác nhau. Chống xử lý lặp theo đúng yêu cầu xác nhận, không chỉ theo tên khách hàng.

### 11.3. Kết quả ký hoặc xác nhận đến muộn

Một kết quả từ hệ thống bên ngoài đến khi v2 đã bị thay bởi v3. Phải kiểm tra đích nội dung, loại kết quả, thời gian có độ tin cậy phù hợp, trạng thái phiên bản và quy tắc về ngoại lệ. Lưu kết quả đến muộn nhưng không tự dời chữ ký sang v3.

Nếu chưa xác minh được bằng chứng, trạng thái là chờ kiểm tra hoặc cần xử lý, không phải đã chấp thuận cuối cùng. Khi hệ thống không ghi nhận được dấu vết cần thiết, chặn bước cần bằng chứng hoặc chuyển quy trình ngoại lệ có kiểm soát; không chỉ hiện một thông báo thành công rồi mất hồ sơ.

### 11.4. Bản giấy hoặc xác nhận có người đại diện

Bản giấy cần nhận diện đúng phiên bản và bộ tài liệu; bản quét phải có liên kết với bản gốc/quy trình đối chiếu. Nếu người được ủy quyền xác nhận, kiểm tra quyền đại diện tương ứng với hành động. Không dùng tài khoản của tư vấn viên làm chủ thể khách hàng.

Thời điểm ký, thời điểm nhận giấy và thời điểm nhập hệ thống có thể khác nhau. Cần lưu riêng và quy định căn cứ quyết định hiệu lực sử dụng. Không sửa lùi thời gian sự kiện để hồ sơ có vẻ được hoàn tất trước hạn.

## 12. Tiêu chí chấp nhận mẫu

Các tiêu chí dưới đây áp dụng cho quy tắc giả lập của bài, không thay quy trình thực tế.

### AC-01: Không chuyển xác nhận sang bản thay thế

- **Given:** v1 đã bị v2 thay thế; yêu cầu xác nhận R1 chỉ đích danh v1.
- **When:** Lan thực hiện hành động trên R1.
- **Then:** hệ thống lưu đích v1 và kết quả không sử dụng được để lựa chọn mới; không tạo bằng chứng hợp lệ cho v2; hướng dẫn xem v2.

### AC-02: Gửi lại không tạo phiên bản hoặc hồ sơ trùng

- **Given:** v2 và bộ tài liệu không đổi; email lần trước chưa được phản hồi.
- **When:** tư vấn viên gửi lại v2 qua cổng khách hàng và kết quả xác nhận được chuyển về hai lần với cùng định danh kết quả.
- **Then:** có thêm lần giao nhận; chỉ một kết quả nghiệp vụ cuối cùng; tối đa một hồ sơ từ yêu cầu đó; cả hai lần nhận được ghi nhận để đối chiếu.

### AC-03: Thay đổi sau thẩm định không thừa kế cờ đồng ý

- **Given:** APP-470 tham chiếu v2 và có A2 hợp lệ; thẩm định thay phí và thêm loại trừ X.
- **When:** v3 được công bố.
- **Then:** A2 vẫn thuộc v2; hệ thống đánh dấu phần xác nhận cần làm lại, trình bày sai khác và không cho bỏ qua điều kiện trước phát hành.

### AC-04: Đúng tài khoản nhưng sai vai trò

- **Given:** Hoa có tài khoản đã xác thực và là người thụ hưởng dự kiến, không có quyền đại diện cho Lan.
- **When:** Hoa tìm cách lựa chọn báo giá thay Lan.
- **Then:** hệ thống không ghi lựa chọn hợp lệ thay Lan; lưu lý do từ chối phù hợp và không để Hoa xem thêm dữ liệu ngoài quyền được cấp.

### AC-05: Mốc hết hạn được xử lý nhất quán

- **Given:** v3 có thời hạn kết thúc loại trừ tại 00:00 ngày 06/12, UTC+07.
- **When:** máy chủ tiếp nhận hành động đúng mốc đó theo quy tắc của ca trực tuyến.
- **Then:** ghi nhận hết hạn; không sửa v3; muốn đề xuất lại phải có giao dịch mới theo thẩm quyền.

### AC-06: Phân biệt thời điểm sự kiện và thời điểm bổ sung hồ sơ

- **Given:** sự kiện C1 xảy ra 20/06; rev2 chỉ hiệu lực từ 01/07; tháng 8 nhận hồ sơ bổ sung của C1.
- **When:** người xử lý truy nguyên quyền lợi.
- **Then:** chọn rev1 theo giả định thời gian của ca; tính lại tổng quyền lợi C1 và trừ khoản đã chi; không dùng hạn mức rev2, không áp khấu trừ thêm và không chi lại yêu cầu trùng.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa/kiểm chứng |
|---|---|---|
| Lưu mỗi `quote_id` và `accepted = true` | Không biết khách hàng đồng ý bản phí nào | Bắt buộc đích phiên bản, bộ tài liệu và mục đích |
| Đường dẫn cũ luôn mở tệp mới nhất | Bằng chứng không phản ánh nội dung đã cung cấp | Giữ địa chỉ bản bất biến; thông báo bản thay thế riêng |
| Dùng lượt mở thư thay chấp thuận | Phát hành dựa trên hành động không có ý nghĩa lựa chọn | Tách giao nhận, quan sát mở và xác nhận chủ động |
| Đồng nhất bên mua, người được bảo hiểm và người thụ hưởng | Sai tư cách xác nhận hoặc lộ dữ liệu | Ma trận vai trò, quyền đại diện và xác nhận riêng khi cần |
| Giữ tổng phí không đổi nên bỏ qua thay đổi quyền lợi | Khách hàng không biết phạm vi đã khác | So sánh cấu trúc quyền lợi, khấu trừ, loại trừ và giả định |
| Sửa bản đã công bố để khớp thẩm định | Mất lịch sử đề xuất ban đầu và dấu vết khác biệt | Tạo phiên bản sửa đổi; nối bằng chứng đúng bản |
| Nhận lại kết quả gây tạo thêm hồ sơ | Hồ sơ trùng, giao dịch sau đó có thể trùng | Định danh yêu cầu/kết quả; xử lý lặp nhất quán |
| Chỉ lưu ảnh chụp chữ ký không lưu bộ tài liệu | Không chứng minh nội dung được ký | Liên kết bằng chứng với bộ tài liệu đầy đủ và kết quả kiểm tra |
| Coi báo giá xác nhận là hợp đồng đã có hiệu lực | Xác định sai mốc bảo hiểm hoặc kỳ vọng khách hàng | Tách đề xuất, thẩm định, phát hành và điều kiện hiệu lực |
| Dùng hợp đồng mới nhất cho sự kiện quá khứ | Sai hạn mức, khấu trừ, loại trừ hoặc số tiền chi | Chọn phiên bản hiệu lực tại ngày sự kiện và lịch sử sửa đổi |
| Tách hồ sơ bổ sung thành sự kiện mới | Áp khấu trừ lần nữa hoặc chi trùng | Nhận diện sự kiện gốc, dòng bổ sung và khoản đã giải quyết |
| Chỉ xem hạn mức của hồ sơ hiện tại | Nhiều hồ sơ vượt hạn mức chung | Dùng sổ hạn mức đúng sản phẩm, kỳ và nhóm quyền lợi |

## 14. Bài thực hành

### Bài 1: Phân loại sự kiện

Một báo giá v4 đã được công bố. Hãy quyết định trường hợp nào cần phiên bản mới, trường hợp nào chỉ cần sự kiện giao nhận hoặc nghiệp vụ; giải thích:

1. Gửi lại đúng tệp v4 qua email khác đã kiểm tra của bên mua.
2. Giữ nguyên phí nhưng đổi khấu trừ từ 1 xuống 0,5 triệu đồng.
3. Tư vấn viên ghi chú nội bộ “khách hẹn phản hồi chiều mai”.
4. Thay tệp bảng quyền lợi vì sửa lỗi khiến hạn mức đã hiển thị từ 150 thành 100 triệu đồng.

<details>
<summary>Đáp án Bài 1</summary>

1. Thêm lần giao nhận và lịch sử thay đổi thông tin liên hệ; không tạo phiên bản phí/quyền lợi nếu nội dung không đổi. Vẫn kiểm tra đúng người nhận.
2. Tạo phiên bản mới vì điều kiện chi trả thay đổi dù phí giữ nguyên; đánh giá lại xác nhận.
3. Thêm ghi chú/sự kiện nội bộ có chủ thể và thời gian, không sửa ảnh chụp khách hàng đã nhận.
4. Tạo bản thay thế có lý do và xử lý tác động, vì hạn mức hiển thị đã đổi. Không giữ cùng định danh tệp rồi coi xác nhận cũ áp vào nội dung sửa. Cần chủ nghiệp vụ quyết định thông báo và xác nhận lại thích hợp.

</details>

### Bài 2: Thiết kế dấu vết

Một bản ghi chỉ có `customer = Lan`, `quote = Q-470`, `status = accepted`, `time = 02/12`. Nêu ít nhất tám thông tin còn thiếu để dùng bản ghi cho việc xác minh lựa chọn báo giá và đưa ra một câu hỏi nghiệp vụ mà mỗi thông tin giúp trả lời.

<details>
<summary>Đáp án Bài 2</summary>

Có thể chọn các cặp sau:

- Phương án và phiên bản: Lan chọn A hay B, bản nào?
- Bộ tài liệu: những tệp nào đã được trình bày?
- Nội dung/mã phát biểu và mục đích: đã nhận hay chọn để nộp hồ sơ?
- Định danh người thao tác và kết quả xác thực: có đúng Lan không?
- Vai trò và quyền đại diện: Lan có quyền xác nhận hành động này không?
- Thời gian đầy đủ, múi giờ, nguồn thời gian: hành động trước hay sau hạn?
- Định danh yêu cầu và kết quả: có phải thông báo lặp không?
- Kênh và lần giao nhận: khách hàng tiếp cận từ đâu?
- Tham chiếu bằng chứng và kiểm tra toàn vẹn: có thể mở đúng bằng chứng không?
- Trạng thái nội dung tại thời điểm kiểm tra: bản có bị thay thế/thu hồi không?

Tên hiển thị và ngày rút gọn không đủ thay cho các trường này. Không cần đưa dữ liệu sức khỏe đầy đủ vào log để bù cho thiếu đích phiên bản.

</details>

### Bài 3: Thẩm định sửa đề xuất

Trong một hồ sơ giả lập độc lập, Lan là bên mua dự kiến đã chọn báo giá v2; A2 là bằng chứng lựa chọn v2 và chưa có xác nhận sửa đổi nào khác. Thẩm định không tăng phí nhưng thêm loại trừ X. Tư vấn viên đề nghị giữ v2, đính thêm ghi chú vào hồ sơ và dùng A2 cho bước phát hành. Hãy nêu kết quả đúng, ít nhất ba dấu vết phải giữ và một tình huống khiến không được tiếp tục phát hành.

<details>
<summary>Đáp án Bài 3</summary>

Không tiếp tục theo cách đề nghị. Tạo phiên bản sửa đổi thể hiện loại trừ X, giữ quan hệ với v2, lập sai khác và lấy xác nhận cần thiết theo quy trình. Phí không đổi không làm loại trừ mới trở thành ghi chú vô hại.

Cần giữ: bản v2 và A2; kết quả thẩm định/lý do sửa; bộ tài liệu của bản sửa đổi; lần trình bày và bằng chứng xác nhận hoặc từ chối mới; kết quả đối chiếu trước phát hành. Khi khách hàng từ chối loại trừ hoặc chưa có bằng chứng bắt buộc, không được coi điều kiện xác nhận đã hoàn tất để tiếp tục bước bị chặn. Không sửa A2 thành bằng chứng cho phiên bản mới.

</details>

### Bài 4: Truy nguyên hợp đồng và hạn mức

Hợp đồng giả lập độc lập POL-815 có rev1 hiệu lực từ 01/01/2027: hạn mức y tế năm 150 triệu đồng, khấu trừ 0,5 triệu đồng một lần cho mỗi sự kiện; đã dùng 120 triệu đồng trước C1. Rev2 hiệu lực từ 01/07/2027 nâng hạn mức lên 200 và giảm khấu trừ còn 0,25. C1 xảy ra 20/06/2027, có chi phí hợp lệ ban đầu 21; sau đó bổ sung chứng từ mới 4 cho cùng C1. C2 xảy ra 25/06/2027 có chi phí hợp lệ 10. Mọi số tiền đều tính bằng triệu đồng; các chi phí đã đáp ứng phạm vi và thời gian chờ; không có đồng chi trả, hạn mức con hoặc khoản dự phòng khác. Các quyền lợi cùng dùng một hạn mức năm, không được cấp lại hạn mức khi rev2 bắt đầu hiệu lực. Trong tháng 8, hệ thống giải quyết tuần tự: C1 ban đầu → bổ sung C1 → gửi lặp đúng yêu cầu bổ sung → C2.

**Đầu ra:** lập bảng số chi thêm và hạn mức còn lại sau mỗi bước, giải thích phiên bản hợp đồng áp dụng, rồi viết hai tiêu chí Given–When–Then cho yêu cầu lặp và việc nhiều hồ sơ cùng sử dụng hạn mức. Nêu kiểm soát bổ sung nếu hai hồ sơ được xử lý đồng thời thay vì tuần tự.

<details>
<summary>Đáp án Bài 4</summary>

Dùng rev1 của POL-815 vì cả C1 và C2 xảy ra trước mốc hiệu lực rev2 theo giả định của đề. Không chọn rev2 theo ngày xử lý tháng 8.

| Bước | Chi thêm | Hạn mức còn lại | Căn cứ |
|---|---:|---:|---|
| C1 ban đầu | 20,5 | 9,5 | 21 − 0,5 = 20,5; trước đó còn 150 − 120 = 30 |
| Bổ sung C1 | 4 | 5,5 | Tổng quyền lợi C1: 25 − 0,5 = 24,5; trừ 20,5 đã chi |
| Gửi lặp bổ sung | 0 | 5,5 | Kết quả đã xử lý, không có chi phí hợp lệ mới |
| C2 | 5,5 | 0 | Quyền lợi sau khấu trừ 9,5 nhưng chỉ còn 5,5 trong hạn mức chung |

Tổng chi năm là 120 + 20,5 + 4 + 5,5 = 150. Không áp lại khấu trừ cho lần bổ sung C1; số tiền tăng của phụ lục không tự áp hồi tố vào hai sự kiện trước mốc hiệu lực.

- **AC lặp:** Given kết quả bổ sung C1 đã chi 4 và hạn mức còn 5,5; When nhận lại cùng định danh yêu cầu/kết quả và chứng từ; Then trả lại kết quả nghiệp vụ đã có, chi thêm 0, không ghi giảm hạn mức lần nữa và giữ dấu vết lần nhận lặp.
- **AC hạn mức chung:** Given sau bổ sung C1 hạn mức còn 5,5 và C2 thuộc cùng kỳ/nhóm quyền lợi; When C2 có quyền lợi trước trần là 9,5; Then chỉ ghi chi 5,5, số còn lại bằng 0 và liên kết giao dịch với cùng sổ hạn mức.

Nếu xử lý đồng thời, bước kiểm tra số còn lại và ghi sử dụng/giữ chỗ hạn mức phải được phối hợp như một quyết định nhất quán trên cùng sổ theo quy tắc sản phẩm. Không cho hai hồ sơ cùng đọc 5,5 rồi mỗi hồ sơ chi 5,5; nếu có giữ chỗ cần xác định cả giải phóng khi giao dịch bị hủy. Đây là kiểm soát hạn mức, không phải lý do tạo phiên bản báo giá mới.

</details>

## 15. Câu hỏi tự kiểm tra

1. Một bản “đã được xác nhận trong lịch sử” có nhất thiết còn được sử dụng cho lựa chọn mới không?
2. Vì sao mã băm tệp không đủ chứng minh khách hàng đã chấp thuận đúng tư cách?
3. Khi cùng một người có tài khoản đã xác thực, cần kiểm tra thêm điều gì trước khi nhận xác nhận của họ?
4. Đổi giả định minh họa nhưng không đổi tổng phí có thể cần phiên bản mới không?
5. Vì sao phải lưu cả thời điểm xảy ra hành động và thời điểm hệ thống nhận kết quả?
6. Hồ sơ bổ sung đến sau ngày phụ lục có hiệu lực có tự động được hưởng điều kiện phụ lục không?

<details>
<summary>Đáp án tự kiểm tra 1–6</summary>

1. Không. Bản có thể đã hết hạn, bị thay thế hoặc bị thu hồi. Giữ lịch sử xác nhận nhưng kiểm tra điều kiện sử dụng cho hành động mới.
2. Mã băm giúp đối chiếu nội dung, không tự xác lập danh tính, quyền đại diện, ý nghĩa hành động hay thời gian đáng tin cậy.
3. Vai trò trong đúng hồ sơ, phạm vi quyền đại diện nếu có, mục đích xác nhận và điều kiện theo sản phẩm. Xác thực danh tính không đồng nghĩa với có thẩm quyền.
4. Có. Giả định là một phần nội dung người đọc dựa vào, nhất là các yếu tố không bảo đảm. Cần giữ ảnh chụp và đánh giá xác nhận lại theo nội dung thay đổi.
5. Kết quả có thể đến muộn hoặc được nhập lại từ giấy. Hai thời điểm giúp kiểm tra thứ tự và hiệu lực theo quy tắc; cần nguồn thời gian và cách xác minh, không tự tin thời gian do thiết bị gửi lên.
6. Không. Phải xét sự kiện và điều khoản thời gian áp dụng để chọn phiên bản hợp đồng phù hợp, sau đó xét tổng quyền lợi, khoản đã chi và hạn mức chung. Ngày bổ sung không tự làm đổi ngày sự kiện.

</details>

## 16. Checklist nghiệm thu đặc tả

- [ ] Phân biệt dòng báo giá, phương án, phiên bản và bản tài liệu.
- [ ] Danh mục thay đổi quan trọng bao gồm quyền lợi, khấu trừ, loại trừ và giả định, không chỉ tổng phí.
- [ ] Bộ dữ liệu và tài liệu công bố được khóa, có thể mở lại đúng bản.
- [ ] Tách vai trò bên mua, người được bảo hiểm, người thụ hưởng và đại diện.
- [ ] Mỗi mục đích xác nhận có phát biểu, phiên bản và điều kiện hoàn tất rõ ràng.
- [ ] Tách gửi/nhận/mở/tải khỏi hành động chấp thuận hoặc lựa chọn.
- [ ] Có quy tắc về bản thay thế, bản hết hạn, bản thu hồi và mốc thời gian biên.
- [ ] Không dùng liên kết “latest” làm đích bằng chứng lịch sử.
- [ ] Có cách xử lý kết quả đến muộn, gửi lặp và hai kênh cùng trả kết quả.
- [ ] Có kiểm tra quyền xác nhận, quyền đại diện và phân quyền xem bằng chứng.
- [ ] Hồ sơ yêu cầu bảo hiểm tham chiếu rõ bản được chọn.
- [ ] Thay đổi sau thẩm định có bảng sai khác và điều kiện trình bày/xác nhận lại.
- [ ] Phân biệt xác nhận báo giá với chấp nhận rủi ro, phát hành và hiệu lực hợp đồng.
- [ ] Có đường truy nguyên đến phiên bản hợp đồng có hiệu lực tại ngày sự kiện.
- [ ] Kiểm thử hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng chung hạn mức theo sản phẩm.
- [ ] Nhật ký có chủ thể, thời gian, đối tượng, kết quả; đính chính không xóa lịch sử.
- [ ] Thời hạn lưu, bảo toàn hồ sơ, quyền xuất và khôi phục bằng chứng được xác định theo căn cứ áp dụng.
- [ ] Tiêu chí nghiệm thu kiểm chứng cả luồng thuận và trường hợp bị chặn, không chỉ ảnh chụp màn hình thành công.

## 17. Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra ngày **17/12/2026**. Các quy tắc BR và số liệu ca Q-470 là thiết kế học tập của bài, không phải trích quy định từ các nguồn này.

1. [Quốc hội Việt Nam, Luật Giao dịch điện tử số 20/2023/QH15, bản đăng trên Cổng Thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=208421&orggroupid=1&pageid=27160). Ban hành 22/06/2023, có hiệu lực 01/07/2024; tham khảo Điều 10–11 khi phân tích toàn vẹn và chứng cứ điện tử. Luật không tự quy định toàn bộ nội dung, điều kiện và hình thức của từng giao dịch bảo hiểm.
2. [NAIC, Life Insurance Illustrations Model Regulation #582](https://content.naic.org/sites/default/files/model-law-582.pdf). Bản tài liệu ghi April 2001; tham khảo mục 4 và 9 trong phạm vi mô hình minh họa nhân thọ của Hoa Kỳ. Phải kiểm tra việc áp dụng tại từng thẩm quyền, không coi đây là pháp luật Việt Nam.
3. [NIST, SP 800-53 Revision 5, Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Bản September 2020, cập nhật 10/12/2020; tham khảo AU-3/AU-9 cho nhật ký và bảo vệ dấu vết. Đây là nguồn kiểm soát hệ thống, không phải hướng dẫn xác định quyền lợi bảo hiểm. [Trang công bố NIST](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) ghi nhận bản phát hành nhỏ 5.2.0 năm 2025; khi triển khai cần chốt phiên bản tiêu chuẩn được tổ chức lựa chọn.

**Điểm chốt:** Chứng minh “khách hàng đã xác nhận” không phải tìm một dấu tích xanh. Đó là tái hiện được đúng chủ thể, phát biểu, nội dung, phiên bản và điều kiện của hành động, rồi nối chúng với quyết định thẩm định và hợp đồng thực tế mà không thay thế các kiểm tra quyền lợi ở giai đoạn sau.
