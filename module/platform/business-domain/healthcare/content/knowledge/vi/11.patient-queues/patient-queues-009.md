# Phục hồi hàng đợi sau mất kết nối mà không gọi trùng người đang phục vụ

> **Trọng tâm bài học:** Khôi phục khả năng điều phối dựa trên bằng chứng của từng mục hàng đợi, giữ đúng lần gọi và quầy đang chịu trách nhiệm. **Nguyên tắc cốt lõi:** Mất kết nối, hết thời gian chờ phản hồi hoặc thiếu bản ghi trên một màn hình không chứng minh công việc chưa diễn ra; mục chưa rõ phải được đối soát trước khi được gọi mới.

## Mục tiêu học tập

- Phân biệt phiếu chờ với hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- Lập bảng bằng chứng để phân loại một phiếu thành tiếp tục chờ, giữ nguyên đang nhận/phục vụ, giữ trạng thái kết thúc hoặc chờ đối soát.
- Mô tả cách xử lý phản hồi thất lạc, sự kiện đến muộn và dữ liệu lặp mà không tạo thêm lần phục vụ.
- Viết điều kiện nghiệm thu cho khôi phục từng mục, phân quyền và truy vết quyết định.
- Đối chiếu đủ tám mục giả lập, tính từng nhóm loại trừ nhau và báo riêng số mục chưa rõ thay vì tuyên bố phục hồi hoàn toàn.
- Kiểm chứng quyền tại thời điểm phục hồi và tách kết luận hàng đợi khỏi khoản phải hoàn, khoản phải thu hoặc phiên bản kết quả.

## 1. Bối cảnh và giới hạn của bài học

Tại một cơ sở y tế, máy tiếp nhận có thể mất kết nối trong khi một quầy khác vẫn tiếp tục nhận và phục vụ người bệnh. Khi kết nối trở lại, màn hình cũ có thể còn hiển thị một phiếu ở trạng thái “chờ”, dù người đó đã được nhận tại quầy. Nếu phục hồi bằng cách đưa mọi phiếu chưa hiện “xong” về hàng chờ, cơ sở có thể gọi trùng, phân hai quầy cho cùng công việc hoặc làm sai thời gian chờ.

Đây là bài phân tích nghiệp vụ của module BUSINESS_DOMAIN_HEALTHCARE, không phải hướng dẫn vận hành máy chủ, thao tác dữ liệu thật hay tái hiện sự cố trên hệ thống đang sử dụng. Mọi mã, thời điểm, tên quầy, số tiền và trạng thái trong ví dụ đều là giả lập. Bài chỉ xét tiếp nhận và điều phối công việc; không hướng dẫn chẩn đoán, phân loại cấp cứu hoặc điều trị. Quy trình liên tục hoạt động và các quyết định chuyên môn của cơ sở nằm ngoài mô hình này.

Các trạng thái, tên trường và quy tắc dưới đây là **mô hình đề xuất cho bài tập BA**, cần được chủ quy trình xác nhận trước khi trở thành yêu cầu của một cơ sở cụ thể.

## 2. Chọn đúng đối tượng cần phục hồi

| Đối tượng | Ý nghĩa trong nghiệp vụ | Sai lầm khi phục hồi hàng đợi |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin liên kết của một người | Dùng tên giống nhau để tự gộp phiếu hoặc gộp hồ sơ |
| Lịch hẹn | Cam kết về khung thời gian, địa điểm và loại dịch vụ dự kiến | Thấy hai lịch hẹn rồi kết luận có hai lần phục vụ hợp lệ |
| Lượt khám | Một lần tương tác được quản lý tại cơ sở | Đóng/mở lại lượt khám chỉ vì màn hình hàng đợi được làm mới |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong đúng ngữ cảnh | Phục hồi phiếu chờ bằng cách tạo thêm chỉ định |
| Kết quả | Đầu ra có trạng thái và phiên bản riêng | Có kết quả điều chỉnh thì tự phát sinh thêm lượt gọi thực hiện dịch vụ |
| Mục hàng đợi | Một công việc cần được điều phối ở một công đoạn xác định | Dùng số thứ tự hiển thị làm định danh duy nhất |
| Lần gọi | Một lần mời đến quầy cho mục hàng đợi đó | Khi tải lại giao diện lại tạo một lần gọi mới |

Một người có thể có nhiều mục hàng đợi hợp lệ cho các công đoạn khác nhau. “Không gọi trùng” không có nghĩa là xóa mọi phiếu có cùng mã người bệnh.

### 2.1. Khóa nghiệp vụ cần phân biệt

Trong mô hình giả lập:

- `queue_item_id`: định danh ổn định của mục hàng đợi, không thay khi màn hình tải lại.
- `work_item_ref`: tham chiếu đến công việc nguồn, gồm lượt khám, chỉ định nếu có và công đoạn cần phục vụ.
- `call_attempt_id`: định danh lần gọi. Việc nhận hoặc bắt đầu phục vụ phải gắn với đúng lần gọi này.
- `event_id`: định danh một sự kiện nghiệp vụ đã được ghi nhận.
- `recovery_case_id`: hồ sơ đối soát khi một mục chưa thể xác định kết quả an toàn.

Số “A023” có thể lặp ở ngày khác hoặc khu vực khác. Mã mục hàng đợi phải phân biệt được cơ sở, phiên hoạt động và công việc tương ứng theo thiết kế của đơn vị. BA không suy ra tính duy nhất chỉ từ nội dung in trên phiếu.

### 2.2. Các bất biến cần bảo vệ

1. Một mục hàng đợi không có hai lần gọi còn hiệu lực đồng thời trong cùng công đoạn.
2. Khi đã có bằng chứng hợp lệ về nhận hoặc bắt đầu phục vụ, mục đó không được tự quay lại “chờ gọi” do phục hồi kết nối.
3. Kết nối trở lại không tự tạo hồ sơ, lượt khám, chỉ định, kết quả, hóa đơn hay lần thanh toán mới.
4. Một sự kiện được nhận lại nhiều lần chỉ có một tác động lên trạng thái nghiệp vụ; dấu vết nhận ở các nguồn vẫn được giữ để đối chiếu.
5. Quyết định phục hồi dựa trên phiên bản hiện hành và thẩm quyền hiện hành, không dựa trên quyền đã lưu tại máy trước khi mất kết nối.
6. Việc sửa sai phải để lại trạng thái trước, trạng thái sau, lý do, bằng chứng và người chịu trách nhiệm; không xóa lịch sử cho các màn hình “khớp nhau”.
7. Không đánh dấu hoàn tất phục hồi toàn bộ nếu vẫn còn mục chưa rõ mà chưa được ghi nhận là ngoại lệ có người phụ trách.

## 3. Bằng chứng: đã gửi, đã gọi, đã nhận và đang phục vụ

Bốn câu này trả lời bốn câu hỏi khác nhau:

| Mốc | Chứng minh điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| Máy đã gửi yêu cầu gọi | Tại máy có ý định gửi một yêu cầu | Bộ phận điều phối đã chấp nhận hay người bệnh đã nghe thấy |
| Nguồn điều phối đã ghi nhận lần gọi | Có lần gọi hợp lệ với mã xác định | Người bệnh đã tới quầy hoặc nhân viên đã nhận |
| Quầy đã xác nhận nhận | Đúng công việc đã được quầy nhận theo quy trình định danh | Công việc đã hoàn thành |
| Quầy đã xác nhận bắt đầu phục vụ | Công việc đang diễn ra theo ghi nhận vận hành | Kết quả đã phát hành hoặc tài chính đã tất toán |

Bảng điện tử hiện số, loa phát âm thanh hoặc phản hồi “gửi thành công” không thay thế bằng chứng đã nhận tại quầy. Ngược lại, màn hình tiếp nhận chưa cập nhật cũng không phủ nhận bằng chứng phục vụ đã được xác lập ở nơi khác.

### 3.1. Gói bằng chứng tối thiểu của một mục

| Nhóm dữ kiện | Thông tin cần có trong bảng đối soát giả lập | Mục đích |
|---|---|---|
| Nhận diện | Mã mục hàng đợi, công việc nguồn, công đoạn, cơ sở | Tránh đối soát nhầm người hoặc nhầm dịch vụ |
| Liên hệ lần gọi | Mã lần gọi, mã yêu cầu nếu có | Ghép phản hồi thất lạc với yêu cầu ban đầu |
| Trạng thái xác lập | Trạng thái nghiệp vụ, phiên bản, nguồn quản lý có thẩm quyền | Phân biệt trạng thái hiện tại với màn hình cũ |
| Tiếp nhận/phục vụ | Mã sự kiện nhận/bắt đầu/kết thúc, quầy, người xác nhận | Bảo vệ người đang được phục vụ khỏi bị gọi mới |
| Thời gian | Thời điểm được ghi là xảy ra, thời điểm ghi nhận, nguồn cung cấp | Nhận biết nhập bù, đến muộn, khác biệt đồng hồ |
| Liên tục dữ liệu | Mốc dữ liệu đã đối soát, khoảng còn thiếu nếu có | Không kết luận “không xảy ra” khi chưa đủ bằng chứng |
| Quyết định | Kết quả đối soát, lý do, người duyệt, trạng thái trước/sau | Giải thích được vì sao mục được mở lại hoặc bị giữ |

Chính sách nguồn có thẩm quyền phải được thống nhất với vận hành. Trong bài tập, **sổ điều phối tập trung** là nguồn trạng thái đã xác lập; bản ghi được quầy lập theo quy trình gián đoạn là bằng chứng cần kiểm tra và hợp thức hóa theo thẩm quyền, không bị bỏ qua cũng không tự động ghi đè sổ.

Nếu một sự kiện phục vụ thực tế chưa được ghi nhận ở bất kỳ nguồn nào, chỉ đọc sổ điều phối không đủ để kết luận. Cần xác minh với quầy theo quy trình được duyệt. Việc thiếu mã sự kiện không phải lý do để giả định người bệnh vẫn đang chờ.

### 3.2. Không chọn bằng chứng bằng thời gian máy

Hai máy có thể ghi thời điểm không đồng nhất. Một bản ghi nhập bù có thời gian ghi nhận mới hơn nhưng mô tả việc xảy ra trước đó. Vì thế:

- Phiên bản nghiệp vụ đã được nguồn có thẩm quyền xác lập dùng để kiểm tra cập nhật cũ.
- Thời gian giúp hiểu diễn biến, không tự quyết định ai là người đang phục vụ.
- Sự kiện trái với trạng thái hiện hành phải được đối soát, không được bỏ qua chỉ vì đến muộn hoặc chọn thắng chỉ vì có giờ lớn hơn.

Nhật ký truy cập và lịch sử hình thành phiên bản phục vụ hai mục đích khác nhau. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) mô tả ghi nhận sự kiện kiểm toán; [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) mô tả ngữ cảnh tạo hoặc sửa một phiên bản tài nguyên. Đây là tài liệu tham khảo cho việc hỏi “ai đã làm gì?” và “phiên bản này hình thành thế nào?”, không phải bảo đảm rằng người bệnh đã thực sự được phục vụ.

## 4. Tách trạng thái nghiệp vụ khỏi trạng thái phục hồi

### 4.1. Trạng thái nghiệp vụ của mục hàng đợi

| Trạng thái đề xuất | Ý nghĩa | Được đưa vào tập chờ gọi mới? |
|---|---|---|
| `WAITING` | Đủ điều kiện chờ tại công đoạn này | Có, nếu đối soát đã rõ và không có yêu cầu chưa rõ kết quả |
| `CALLED` | Đã có lần gọi còn hiệu lực | Không; xử lý theo chính sách lần gọi hiện hữu |
| `ACCEPTED` | Quầy đã nhận đúng mục/công việc | Không |
| `SERVING` | Đã bắt đầu phục vụ | Không |
| `COMPLETED` | Công việc tại công đoạn đã hoàn tất | Không |
| `CANCELLED` | Công việc tại công đoạn đã được hủy hợp lệ | Không |

Việc công việc bị tạm dừng hoặc cần chuyển quầy phải có nhánh nghiệp vụ riêng. Không dùng mất kết nối làm lý do thay thế cho quyết định dừng/chuyển quầy.

### 4.2. Trạng thái đối soát độc lập

- `PENDING_RECONCILIATION`: chưa thu đủ bằng chứng.
- `RECONCILED`: đã xác định được trạng thái phù hợp tại mốc kiểm tra.
- `MANUAL_REVIEW`: bằng chứng thiếu, mâu thuẫn hoặc vượt quyền tự xử lý.

Một phiếu có thể mang `SERVING + MANUAL_REVIEW`: đã có bằng chứng phục vụ nhưng tồn tại tranh chấp quầy. Không đổi thành `WAITING` để “dễ xử lý”. Với trạng thái cuối cùng chưa rõ, giao diện cần hiển thị cả trạng thái đã xác lập gần nhất và nhãn đang đối soát, thay vì trình bày trạng thái cũ như sự thật hiện tại.

Tình trạng kết nối của thiết bị và tình trạng phát thông báo cũng là các thuộc tính riêng. Thiết bị “trực tuyến” không có nghĩa mọi mục hàng đợi đã đối soát xong.

```mermaid
flowchart TD
    A[Thiết bị kết nối lại] --> B[Xác minh phạm vi và quyền hiện hành]
    B --> C[Đối soát từng mục bị ảnh hưởng]
    C --> D{Bằng chứng đủ và nhất quán?}
    D -->|Không| E[Giữ không gọi mới - tạo hồ sơ đối soát]
    D -->|Có| F{Trạng thái nghiệp vụ được xác lập}
    F -->|Đã nhận hoặc đang phục vụ| G[Giữ lần gọi và quầy đã xác nhận]
    F -->|Đã xong hoặc đã hủy| H[Giữ trạng thái kết thúc]
    F -->|Đang gọi| I[Giữ lần gọi hiện hữu - xác minh việc nhận]
    F -->|Đang chờ| J[Kiểm tra điều kiện chờ và yêu cầu còn treo]
    J --> K{Được phép tiếp tục chờ?}
    K -->|Có| L[Khôi phục một vị trí chờ theo chính sách]
    K -->|Chưa rõ| E
    E --> M[Người có thẩm quyền kết luận và lưu bằng chứng]
    M --> C
```

Sơ đồ mô tả quyết định trên bảng nghiệp vụ, không phải trình tự lệnh hay cách thao tác hệ thống thật.

## 5. Quy trình phục hồi từng mục theo góc nhìn BA

### Bước 1. Khoanh vùng ảnh hưởng

Xác định cơ sở, khu vực, quầy, phiên hoạt động và khoảng dữ liệu chưa được đồng bộ. Ghi rõ quầy nào vẫn hoạt động, quầy nào đang theo quy trình gián đoạn và nơi nào chưa xác minh.

Trong phạm vi chưa rõ, ngăn việc giao thêm công việc có nguy cơ xung đột. Không đóng băng toàn cơ sở theo thói quen nếu các hàng đợi khác độc lập và đã được xác nhận an toàn. Nếu không thể khoanh vùng đủ chắc chắn, mở rộng vùng cần xác minh theo quyết định của người phụ trách.

### Bước 2. Kiểm tra quyền và ngữ cảnh hiện tại

Trước khi cung cấp lại danh sách, xác minh vai trò, cơ sở và quầy được giao hiện hành. Một nhân viên đã đổi ca hoặc bị thu hồi quyền trong thời gian mất kết nối không được tiếp tục xử lý bằng quyền cũ.

Màn hình công khai chỉ cần số gọi và vị trí được phép công bố. Bảng đối soát nội bộ chỉ hiển thị dữ kiện cần thiết cho người xử lý; không đưa tên đầy đủ, nội dung kết quả hoặc thông tin viện phí lên bảng công khai để tìm người.

### Bước 3. Đối chiếu trạng thái tại một mốc xác định

Bảng phục hồi cần biết dữ liệu đang phản ánh mốc nào, phiên bản nào và còn thiếu phần nào. Nếu đã có bằng chứng ở mốc mới, một bản hiển thị cũ không được kéo trạng thái lùi lại.

Với mỗi mục, đối chiếu ít nhất:

1. Trạng thái đã xác lập gần nhất.
2. Lần gọi còn hiệu lực và quầy đang chịu trách nhiệm.
3. Bằng chứng đã nhận, bắt đầu hoặc hoàn thành sau mốc màn hình cũ.
4. Yêu cầu đã gửi nhưng chưa biết kết quả.
5. Ghi nhận của quầy theo quy trình gián đoạn, nếu có.

Mốc phục hồi không phải một lần đọc đủ dùng mãi mãi. Trước quyết định gọi hoặc chuyển quầy, phải bảo đảm không có thay đổi mới khiến kết luận vừa lập trở nên cũ.

### Bước 4. Khử lặp nhưng không xóa chứng cứ

- Cùng `event_id` được nhận lại: ghi nhận là bản nhận lặp, không tăng số lần nhận hoặc số lần hoàn thành.
- Cùng `call_attempt_id` đã được chấp nhận: phản hồi muộn chỉ xác nhận lần cũ, không sinh lần mới.
- Hai dòng có cùng tên người bệnh nhưng khác công việc nguồn: chưa đủ cơ sở khử lặp.
- Hai sự kiện khác mã nhưng có vẻ mô tả cùng hành động: cần đối chiếu nguồn, công việc và người xác nhận; không tự gộp chỉ vì gần nhau về thời gian.

“Khử lặp” trong phục hồi là ngăn một sự việc có nhiều tác động nghiệp vụ. Các bản ghi nguồn cần cho truy vết vẫn được bảo tồn theo chính sách lưu trữ.

### Bước 5. Quyết định riêng cho từng mục

Áp dụng bảng quyết định ở phần 6. Nếu một mục chưa rõ thì giữ riêng mục đó cùng các tài nguyên có khả năng xung đột. Những mục độc lập đã rõ có thể được phục hồi mà không chờ toàn bộ ngoại lệ kết thúc, theo phạm vi do người phụ trách phê duyệt.

Không hứa tuyệt đối “chỉ phục vụ đúng một lần” chỉ nhờ gửi lại yêu cầu. Yêu cầu nghiệp vụ ở đây là ngăn quyết định gọi mới khi đã biết có lần gọi/nhận/phục vụ hiệu lực và chủ động đối soát khi chưa biết kết quả. Nhập liệu thiếu hoặc phục vụ ngoài quy trình vẫn cần kiểm chứng thực tế.

### Bước 6. Xác nhận kết quả và bàn giao ngoại lệ

Mỗi mục có kết quả, bằng chứng và người chịu trách nhiệm. Mục chờ đối soát cần có hạn xử lý theo chính sách của cơ sở và nơi tiếp nhận khi quá hạn; bài tập không tự đặt một thời gian chờ chung cho mọi dịch vụ.

Thông báo kết quả phải phân biệt: đã phục hồi điều phối bình thường cho mục nào, mục nào đang giữ để đối soát, quầy nào chưa được giao việc mới. Không dùng một biểu tượng “đã kết nối” thay cho xác nhận phục hồi nghiệp vụ.

## 6. Bảng quyết định: có được gọi mới hay không?

| Tình huống bằng chứng | Kết luận phục hồi | Gọi mới? | Việc cần lưu/đối soát |
|---|---|---|---|
| Màn hình cũ là chờ; nguồn hiện hành xác nhận đang phục vụ | Giữ `SERVING`, đúng lần gọi và quầy hiện có | Không | Phiên bản thay thế màn hình cũ, sự kiện bắt đầu |
| Nguồn hiện hành đã xác nhận nhận tại quầy | Giữ `ACCEPTED` | Không | Người nhận, quầy, công việc và lần gọi |
| Có sự kiện hoàn thành hợp lệ | Giữ `COMPLETED` | Không | Sự kiện kết thúc; không tạo thêm chỉ định/kết quả |
| Đã hủy hợp lệ trước phục vụ; không có bằng chứng phục vụ mâu thuẫn | Giữ `CANCELLED` | Không | Căn cứ hủy; tài chính xử lý bằng luồng riêng |
| Có lần gọi hiệu lực, chưa rõ người bệnh đã được nhận hay chưa | Giữ lần gọi cũ, đối soát với quầy | Không tự gọi mới | Thông tin liên hệ lần gọi và kết quả xác minh |
| Yêu cầu gọi/nhận đã gửi nhưng phản hồi thất lạc | Kết quả chưa biết, kiểm tra yêu cầu ban đầu | Không | Nếu đã có hiệu lực thì nhận lại kết quả; nếu chưa rõ thì giữ đối soát |
| Nguồn xác nhận chờ, phạm vi dữ liệu đủ, không có lần gọi hiệu lực và không có yêu cầu chưa rõ kết quả | Khôi phục đúng một mục trong tập chờ | Có, qua điều phối bình thường | Giữ thứ tự và ưu tiên nghiệp vụ đã được phê duyệt |
| Hai quầy cùng nhận một mục hoặc ghi nhận mâu thuẫn | `MANUAL_REVIEW`; không giao thêm việc xung đột | Không | Xác minh thực tế, người quyết định, tài nguyên liên quan |
| Bản ghi đến muộn cho thấy đã phục vụ nhưng mục đang được xem là chờ | Giữ không gọi mới và đối soát lại | Không | Sự kiện đến muộn và mọi quyết định sau mốc cũ |
| Người thao tác không còn quyền với khu vực | Không cho xử lý hoặc xem quá phạm vi | Không | Sự kiện bị từ chối và bàn giao cho người có quyền |

Việc nhắc lại một thông báo cho **cùng lần gọi** cũng có thể làm người bệnh nhầm. Phải có chính sách riêng về ai được nhắc, điều kiện kiểm tra chưa được nhận, số lần và cách lưu vết. Phục hồi kết nối không tự động phát lại toàn bộ thông báo và không biến “nhắc lại” thành lần gọi mới.

## 7. Sản phẩm mẫu: phục hồi và bàn giao tám mục giả lập

### 7.1. Bối cảnh

Cơ sở giả lập CS-MO-01 có một khu tiếp nhận hành chính. Trong bài tập, mỗi quầy chỉ nhận một công việc cùng lúc; đây là giả định phục vụ kiểm chứng, không phải quy định cho mọi cơ sở y tế.

Máy điều phối M-01 mất kết nối từ 09:00 đến 09:06 trong một ngày học tập giả lập. Các quầy khác có thể vẫn cập nhật được sổ điều phối. Quy trình gián đoạn của ví dụ cho phép quầy lập phiếu xác nhận có mã đối chiếu, nhưng việc nhập bù cần người được giao quyền xác minh. Các mốc giờ chỉ dùng để giải thích diễn biến trong bảng, không dùng để chọn bản ghi thắng khi mâu thuẫn.

Tại 09:06, nhân viên khôi phục thấy tám mục sau. Phiên bản `v` là phiên bản của **từng mục**, không dùng để so lớn nhỏ giữa hai mục khác nhau.

| Mục | Màn hình M-01 trước gián đoạn | Bằng chứng thu được khi đối soát | Kết quả phục hồi ban đầu |
|---|---|---|---|
| Q701 | `WAITING`, v3 | Sổ hiện hành v12: lần A701, quầy C01, sự kiện E701 xác nhận `SERVING` | Giữ phục vụ tại C01, không gọi mới |
| Q702 | `CALLED`, A702, v4 | Sổ v9: sự kiện E702 xác nhận `COMPLETED` | Giữ hoàn tất, loại khỏi tập chờ |
| Q703 | `CALLED`, A703, v5 | Sổ vẫn v5; phiếu gián đoạn DG703 ghi C02 đã nhận đúng công việc thuộc A703; người có quyền đã xác minh | Ghi nhận bù `ACCEPTED` v6 với liên kết DG703; giữ A703, không tạo lần gọi mới |
| Q704 | `WAITING`, v3 | Phạm vi bằng chứng được xác nhận đầy đủ: vẫn v3, không có lần gọi hiệu lực, không có yêu cầu chưa rõ; công việc vẫn đủ điều kiện chờ | Khôi phục một vị trí chờ, chưa tự phát thông báo |
| Q705 | `CALLED`, A705, v6 | Máy quầy báo từng gửi xác nhận bắt đầu nhưng chưa biết kết quả; bằng chứng nhận/phục vụ chưa đủ để kết luận | Giữ không gọi mới, mở RC705; chưa xác nhận quầy liên quan được nhận thêm việc |
| Q706 | `WAITING`, v2 | Sổ v7: dịch vụ đã được hủy hợp lệ trước phục vụ; không có bằng chứng phục vụ trái chiều, tài chính đang xử lý riêng | Giữ `CANCELLED`, không trả về chờ |
| Q707 | `WAITING`, v2 | Sổ v8: A707 đang phục vụ tại C03; cùng sự kiện E707 có hai bản nhận do đồng bộ lặp | Giữ một tác động của E707, một mục đang phục vụ, không tăng đếm |
| Q708 | `CALLED`, A708, v4 | Hai phiếu gián đoạn ghi C05 và C06 đều nhận A708; chưa xác minh người đang ở quầy nào | Mở RC708, không gọi mới, giữ tài nguyên có nguy cơ xung đột để xác minh |

Q701 và Q707 không được gọi lại dù M-01 còn thấy “chờ”. Q703 cần nhập bù nhận theo đúng thẩm quyền, không cần một lần gọi thứ hai để làm giao diện chuyển trạng thái. Q705 không được kết luận “chưa phục vụ” chỉ vì chưa có phản hồi. Q708 không được chọn quầy thắng bằng giờ ghi trên hai phiếu.

### 7.2. Đối soát số lượng, không che mất ngoại lệ

Tám mục được phân nhóm loại trừ nhau tại mốc phục hồi ban đầu:

| Nhóm | Mục | Số lượng |
|---|---|---:|
| Đã xác nhận nhận hoặc đang phục vụ | Q701, Q703, Q707 | 3 |
| Đã kết thúc tại công đoạn | Q702, Q706 | 2 |
| Được khôi phục vào tập chờ | Q704 | 1 |
| Đang chờ xác minh, không gọi mới | Q705, Q708 | 2 |
| **Tổng mục duy nhất** | | **8** |

Cách nhóm này không khẳng định hai mục chờ xác minh chưa chiếm quầy trên thực tế. Quầy liên quan phải được kiểm tra trước khi được giao thêm công việc. Hai bản nhận của E707 không làm tổng số mục thành chín hoặc số lần phục vụ thành hai.

Kết luận đúng là: “Đã phân loại 8/8 mục; 6 mục có quyết định rõ và 2 mục đang giữ để đối soát”. Kết luận “đã phục hồi hoàn toàn” là sai nếu RC705 và RC708 chưa giải quyết hoặc chưa được bàn giao ngoại lệ hợp lệ theo chính sách.

### 7.3. Xử lý tiếp các nhánh chưa rõ

**RC705: xác nhận bắt đầu bị thất lạc phản hồi.** Người phụ trách đối chiếu A705, mã yêu cầu ban đầu, bản ghi quầy và hiện trạng công việc. Nếu chứng minh đã bắt đầu, ghi nhận hoặc liên kết với sự kiện bắt đầu hợp lệ, tiếp tục đúng A705. Nếu chứng minh yêu cầu chưa được thực hiện và chưa có nhận/phục vụ nào, xử lý kết thúc lần gọi cũ hoặc tiếp tục lần gọi đó theo chính sách được phê duyệt rồi mới xét trở về chờ. Nếu vẫn thiếu bằng chứng, RC705 giữ mở. Không coi hết thời hạn chờ là bằng chứng cho nhánh “chưa thực hiện”.

**RC708: hai quầy nhận cùng công việc.** Người có quyền xác minh mục nguồn, định danh trong phạm vi được phép và quầy thực tế đang xử lý. Nếu xác nhận chỉ C05 đã nhận còn C06 ghi nhầm, quyết định giữ C05 phải tham chiếu cả hai phiếu và ghi rõ đính chính của C06. Không xóa phiếu C06. Nếu đã xảy ra hai hoạt động thực tế, ghi nhận sự cố nghiệp vụ và bàn giao người có thẩm quyền; không sửa lịch sử thành “chỉ xảy ra một lần” để đạt chỉ tiêu.

**Q704: bảo toàn công bằng.** Khi đủ điều kiện trở lại chờ, giữ mốc bắt đầu chờ và ưu tiên nghiệp vụ đã xác nhận. Không cấp thời điểm chờ mới 09:06 khiến người bệnh bị đưa xuống cuối hàng chỉ vì máy mất kết nối. Nếu phát hiện chính sách hoặc điều kiện chờ đã thay đổi, phải kiểm tra lại, không cố giữ thứ tự bằng mọi giá.

### 7.4. Chạy lại việc đối soát trên cùng bảng

Sau khi đã ghi quyết định Q703 v6, một lượt đối soát thứ hai phải nhận ra DG703 đã được xử lý, không tạo v7 chỉ để lặp lại cùng hành động nhận. Q701, Q702 và Q707 giữ nguyên kết quả nếu không có sự kiện mới. Q704 vẫn chỉ có một vị trí chờ. RC705 và RC708 vẫn là các hồ sơ đang mở của đúng vấn đề, không được nhân thành nhiều ngoại lệ chưa liên kết.

Nếu có bằng chứng mới, lượt sau được phép thay đổi kết luận với lý do và phiên bản rõ ràng. “Khử lặp” không có nghĩa đóng băng kết luận cũ trước bằng chứng mới.

### 7.5. Bộ quyết định và báo cáo bàn giao hoàn chỉnh

Đầu ra của ca này gồm bảng tám mục ở 7.1, bảng đối chiếu tổng ở 7.2, biên bản quyết định và danh sách ngoại lệ còn mở. Người thực hiện trước hết phải được xác nhận quyền hiện hành tại CS-MO-01; quyền trước gián đoạn không đủ để ký quyết định. Bảng sau điền hai mẫu biên bản ở mốc 09:06 giả lập. Để minh họa trách nhiệm cá nhân, bổ sung ba mã nhân sự giả lập: ĐP01 là điều phối viên, XN02 là người xác minh bằng chứng nhận tại C02 và GS01 là giám sát có quyền phê duyệt; cả ba đã được xác nhận quyền hiện hành đúng phạm vi của ca này.

| Trường biên bản | Quyết định QD703 | Hồ sơ RC705 còn mở |
|---|---|---|
| Mục, công việc và lần gọi | Q703, công việc đã đối chiếu với DG703, A703 | Q705, công việc liên kết A705; không tạo công việc thay thế |
| Phạm vi | CS-MO-01, quầy C02 | CS-MO-01; quầy liên quan chưa được xác nhận đủ điều kiện nhận thêm việc |
| Trước quyết định | `CALLED`, v5 | Trạng thái đã xác lập gần nhất `CALLED`, v6; kết quả bắt đầu chưa biết |
| Bằng chứng | Sổ v5 và DG703 xác nhận nhận đúng A703 tại C02, đã được người có quyền xác minh | Báo cáo máy quầy đã gửi xác nhận bắt đầu; chưa có bằng chứng đủ để kết luận đã hoặc chưa bắt đầu |
| Kết luận tại 09:06 | Nhập bù việc đã nhận, không gọi mới | Giữ không gọi mới và không phân thêm việc có nguy cơ xung đột |
| Sau quyết định | `ACCEPTED`, v6, A703, liên kết DG703 | Giữ trạng thái đã xác lập v6 kèm `MANUAL_REVIEW`; không ghi khống sự kiện bắt đầu |
| Đề nghị, xác minh, phê duyệt | ĐP01 đề nghị; XN02 xác minh DG703 và xác nhận của C02; GS01 phê duyệt nhập bù ở mốc 09:06 | ĐP01 mở hồ sơ; GS01 nhận trách nhiệm đối soát với quầy ở mốc 09:06; chưa có phê duyệt kết luận bắt đầu |
| Điều kiện xử lý tiếp | Khi đối soát lại DG703, giữ nguyên quyết định nếu không có bằng chứng mới | Đối chiếu A705 và yêu cầu ban đầu với quầy; chỉ kết luận khi đủ bằng chứng và đúng thẩm quyền, nếu chưa đủ thì RC705 tiếp tục mở |

RC708 được bàn giao cho GS01 cùng cả hai phiếu C05/C06 và A708. Phạm vi giữ bao gồm công việc và tài nguyên có khả năng xung đột, chưa coi C05 hoặc C06 là quầy “thắng”. Việc đã tiếp nhận hồ sơ ngoại lệ chỉ xác nhận trách nhiệm theo dõi, không phải bằng chứng đã giải quyết mâu thuẫn.

**Báo cáo đầu ra tại mốc 09:06:** “Đã phân loại 8/8 mục duy nhất: 3 đã nhận/đang phục vụ, 2 kết thúc, 1 đủ điều kiện chờ, 2 giữ để đối soát. Sáu mục có kết luận tại mốc kiểm tra; RC705 và RC708 còn mở do giám sát vận hành phụ trách. Q704 chỉ có một vị trí chờ, không tự phát thông báo. Các quầy liên quan ngoại lệ chưa được xác nhận nhận thêm việc. Q706 tiếp tục hủy; hoàn 100.000 đồng và giảm phải thu bảo hiểm 200.000 đồng chưa được coi là hoàn tất tài chính.” Đây là báo cáo phục hồi có ngoại lệ, không phải báo cáo phục hồi hoàn toàn.

### 7.6. Vì sao chọn các điểm thiết kế này?

1. **Giữ định danh mục, công việc và lần gọi riêng:** Q703 giữ A703 nên nhập bù nhận không biến thành một lần gọi khác; đồng thời không nhầm hai công đoạn hợp lệ của cùng người bệnh là phiếu trùng.
2. **Tách trạng thái đã xác lập khỏi kết quả chưa biết:** Q705 vẫn có v6 để truy vết nhưng bị giữ để đối soát. Nếu ép thành `WAITING` hoặc `SERVING` khi chưa đủ chứng cứ, cả giao thêm việc lẫn báo cáo số quầy bận đều có thể sai.
3. **Bảo toàn chứng cứ nhưng khử tác động lặp:** E707 có hai bản nhận vẫn chỉ đóng góp một mục đang phục vụ. Cả hai tham chiếu được giữ để giải thích nguồn dữ liệu, thay vì xóa một dòng rồi mất khả năng kiểm tra.
4. **Dùng quyền hiện hành và phục hồi theo phạm vi đã rõ:** Q703 chỉ được nhập bù bởi vai trò có quyền; Q704 có thể trở lại chờ theo chính sách mà không chờ RC705/RC708 đóng. Cách này hạn chế gián đoạn nhưng không đẩy rủi ro sang quầy chưa xác minh.

Nhánh biên kết thúc ca học tập là **bàn giao có kiểm soát khi chưa đủ bằng chứng**, không phải tự điền cho mọi mục một trạng thái chắc chắn. Nếu sau đó có bằng chứng phục vụ mâu thuẫn với hủy ở Q706 hoặc hai quầy thực sự đã cùng xử lý Q708, phải mở rộng đối soát theo đúng thẩm quyền và giữ lịch sử, không sửa bảng để che sự cố.

## 8. Các ranh giới dễ bị phục hồi sai

### 8.1. Đặt trùng lịch và hồ sơ người bệnh trùng

Hai lịch hẹn cho cùng khung giờ không tự chứng minh hai mục hàng đợi là trùng nghiệp vụ. Cần đối chiếu lịch hẹn được xác nhận, lượt khám và công việc nguồn. Nếu một lịch bị hủy thì áp dụng trạng thái hủy của đúng công việc, không xóa phiếu đang phục vụ để số lượng “đẹp” hơn.

Khi nghi hai hồ sơ người bệnh thuộc cùng một người, chuyển luồng xác minh và phê duyệt gộp hồ sơ có lưu vết. Phục hồi hàng đợi không được tự gộp hồ sơ, thay định danh hay chuyển kết quả giữa hai người chỉ dựa trên tên/số điện thoại giống nhau. Trong thời gian chưa rõ, ngăn gọi mới có nguy cơ nhầm; giữ bằng chứng của các công việc đã diễn ra.

### 8.2. Dịch vụ đã thu tiền rồi hủy

Giả sử riêng Q706 liên kết dịch vụ giả lập 300.000 đồng: phần người bệnh chịu 100.000 đồng đã thu, phần bên bảo hiểm chịu dự kiến 200.000 đồng mới ghi nhận khoản phải thu, chưa thu. Bài tập giả định việc hủy toàn phần đã được duyệt trước phục vụ, không có khoản phí giữ lại.

Kết quả cần tách thành ba vấn đề:

- Hàng đợi: Q706 không còn được gọi.
- Tiền người bệnh: có hồ sơ hoàn 100.000 đồng; chỉ ghi “đã hoàn” khi có chứng từ xác nhận.
- Phần bên bảo hiểm: đề nghị điều chỉnh giảm khoản phải thu 200.000 đồng theo quy trình; không lập khoản hoàn tiền mặt 200.000 đồng khi chưa từng nhận tiền.

Việc máy kết nối lại không thực hiện các giao dịch này, không chuyển phần bên bảo hiểm sang người bệnh và không đánh dấu tài chính đã tất toán. Số tiền trên là giả lập độc lập, không phải quy định quyền lợi bảo hiểm hay hướng dẫn áp dụng pháp luật.

Nếu có bằng chứng thực tế đã phục vụ nhưng hệ thống lại ghi hủy, đây là mâu thuẫn cần đối soát cả nghiệp vụ và tài chính, không áp dụng máy móc nhánh Q706.

### 8.3. Kết quả điều chỉnh có lưu vết

Một công việc đã hoàn thành có kết quả phiên bản KQ-v1, sau đó được đơn vị có thẩm quyền điều chỉnh thành KQ-v2. Phục hồi phải giữ liên kết phiên bản và trạng thái phát hành/thu hồi phù hợp. Không gọi lại thực hiện dịch vụ chỉ vì thấy kết quả thay đổi. Nếu thực sự cần công việc bổ sung, phải có yêu cầu nghiệp vụ được phê duyệt và định danh công việc riêng, không tái sử dụng phiếu cũ một cách ngầm định.

Bài này chỉ xét truy vết vận hành của kết quả; không phân tích nội dung chuyên môn trong kết quả.

## 9. Quyền và trách nhiệm trong phục hồi

| Vai trò giả lập | Được làm trong phạm vi được giao | Không được mặc nhiên làm |
|---|---|---|
| Nhân viên điều phối | Xem mục liên quan, đề nghị đối soát, tiếp tục điều phối các mục đã rõ | Sửa ghi nhận phục vụ của quầy khác hoặc tự gộp hồ sơ |
| Nhân viên quầy | Xác nhận công việc của quầy, cung cấp bằng chứng nhận/phục vụ, đề nghị đính chính | Xóa dấu vết quầy khác hoặc xác nhận hộ ngoài phạm vi |
| Giám sát vận hành | Kết luận ngoại lệ, duyệt chuyển trách nhiệm theo thẩm quyền, bàn giao vấn đề còn mở | Tự sửa nội dung kết quả chuyên môn hoặc giao dịch viện phí ngoài quyền |
| Bộ phận viện phí/bảo hiểm | Đối soát và xử lý khoản thu, hoàn, điều chỉnh phần chịu theo quyền | Dùng việc hoàn tiền làm bằng chứng công việc chưa từng được phục vụ |
| Bộ phận hỗ trợ kỹ thuật | Cung cấp thông tin phục vụ đối soát đã được phép, hỗ trợ kiểm tra tính liên tục dữ liệu | Tự quyết người bệnh phải được gọi lại hoặc công việc đã hoàn thành |

Cơ sở cần xác định rõ ai đề nghị, ai xác minh và ai phê duyệt đối với các thay đổi nhạy cảm. Nếu một người có nhiều vai trò, hồ sơ vẫn phải thể hiện họ đang hành động với vai trò nào và cơ chế kiểm soát xung đột theo quy định nội bộ.

Biên bản của một quyết định phục hồi tối thiểu gồm: mã đối soát; mã mục và lần gọi; phạm vi cơ sở/quầy; trạng thái và phiên bản trước; các bằng chứng tham chiếu; phần chưa rõ; kết luận; trạng thái và phiên bản sau; người đề nghị/xác minh/phê duyệt theo phân quyền; thời điểm; công việc bàn giao. Chỉ lưu thông tin định danh cần thiết, không sao chép nội dung hồ sơ sức khỏe vào phần ghi chú để tiện tìm kiếm.

## 10. Tiêu chí nghiệm thu trên bảng giả lập

Các tình huống sau chỉ được kiểm chứng bằng bộ dữ liệu học tập, không yêu cầu gây mất kết nối hoặc phát lại thao tác trên hệ thống thật.

| Mã | Điều kiện đưa ra cho người học | Kết quả cần quan sát |
|---|---|---|
| AC01 | Màn hình là `WAITING`, bằng chứng hợp lệ là `SERVING` | Không phát sinh lần gọi mới; giữ quầy/lần gọi đang phục vụ |
| AC02 | Xác nhận nhận đã có hiệu lực nhưng phản hồi về máy thất lạc | Đối chiếu với yêu cầu/lần gọi cũ; không tạo nhận hoặc gọi thứ hai |
| AC03 | Chưa biết yêu cầu bắt đầu có hiệu lực hay chưa | Mục không được vào tập gọi mới; có chủ sở hữu đối soát |
| AC04 | Nhận hai bản của cùng E707 | Một tác động trạng thái; vẫn truy được các bản nhận nguồn |
| AC05 | Mục đã hoàn thành/hủy hợp lệ, bản cũ vẫn hiện chờ | Không gọi lại và không tạo công việc nguồn mới |
| AC06 | Hai quầy có bằng chứng nhận mâu thuẫn | Không tự chọn theo thời gian máy; giữ vùng xung đột và chuyển người có quyền |
| AC07 | Q704 đủ điều kiện khôi phục | Chỉ một vị trí chờ; bảo toàn mốc chờ/ưu tiên theo chính sách |
| AC08 | Quyền khu vực đã bị thu hồi trước kết nối lại | Người đó không tiếp tục xử lý hoặc xem vượt quyền cũ |
| AC09 | Đối soát lại cùng dữ kiện đã giải quyết | Không thêm lần gọi, nhận, phục vụ, vị trí chờ hay hồ sơ ngoại lệ trùng |
| AC10 | Có bằng chứng mới tới sau kết luận trước | Đối soát lại mục bị ảnh hưởng, lưu lý do; không áp dụng dữ liệu cũ để kéo lùi trạng thái |
| AC11 | Q706 đang chờ hoàn phần người bệnh và giảm phải thu bảo hiểm | Hàng đợi giữ hủy; không tự ghi đã hoàn, không thu lại hoặc chuyển phần chịu |
| AC12 | Tám mục đã phân loại nhưng RC705 và RC708 còn mở | Báo cáo rõ 6 mục có kết luận, 2 mục còn giữ; không báo phục hồi hoàn toàn |

Chỉ số theo dõi nên phản ánh rủi ro nghiệp vụ: số mục chưa rõ có người phụ trách, tuổi ngoại lệ, số lần gọi trùng được ngăn, số xung đột quầy, số mục mất vị trí chờ và số quyết định bị đổi sau khi có bằng chứng mới. Thời gian kết nối lại nhanh không thay thế các chỉ số này.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai trong đặc tả | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Mạng lên thì gọi lại các phiếu chưa xong” | Đồng nhất màn hình cũ với trạng thái hiện hành, gọi cả người đang được phục vụ | Đối chiếu từng mục; Q701 giữ `SERVING`, A701 và C01, không tạo lần gọi mới |
| “Không có phản hồi nghĩa là thất bại” | Nhầm kết quả chưa biết thành chưa thực hiện, tạo yêu cầu mới khi yêu cầu cũ có thể đã hiệu lực | Giữ yêu cầu/lần gọi ban đầu; Q705 mở RC705 và không được vào tập gọi mới cho đến khi đủ bằng chứng |
| “Chọn bản có giờ mới nhất” | Bản nhập bù hoặc đồng hồ lệch có thể lấn át bằng chứng đúng | So nguồn, phiên bản và xác minh theo thẩm quyền; Q708 không chọn C05/C06 bằng giờ ghi phiếu |
| “Xóa dòng trùng trên màn hình” | Mất liên kết công việc và chứng cứ, dễ nhầm hai việc khác nhau của một người | Với E707, chỉ ghi một tác động nhưng giữ tham chiếu cả hai bản nhận; khác công việc nguồn thì chưa kết luận trùng |
| “Đã hủy thì xóa mọi dấu vết nhận” | Che khuất xung đột phục vụ/hủy, làm sai cả trách nhiệm tài chính | Giữ chứng cứ; chỉ giữ hủy theo nhánh Q706 khi không có phục vụ trái chiều, nếu mâu thuẫn thì chuyển người có quyền đối soát |
| “Sửa trực tiếp thành chờ cho nhanh” | Bỏ qua bằng chứng và thẩm quyền hiện hành, khiến người đã được nhận có thêm lần gọi | Chỉ Q704 đã đủ điều kiện mới trở lại chờ; ghi lý do/trước/sau, kiểm tra quyền hiện hành và giữ một vị trí |
| “Đợi xử lý hết mới cho mọi quầy tiếp tục” | Không khoanh vùng ảnh hưởng, kéo dài gián đoạn ở hàng đợi độc lập | Người phụ trách xác nhận vùng đã rõ để phục hồi; vẫn giữ riêng Q705/Q708 và tài nguyên có thể xung đột |
| “Tổng danh sách bằng nhau là phục hồi đúng” | Một mục gọi trùng và một mục bỏ sót có thể bù số lượng cho nhau | So từng mã mục/công việc/lần gọi và phân nhóm loại trừ nhau; báo 8/8 đã phân loại, 6 rõ và 2 còn giữ, không báo hoàn toàn |

## Bài thực hành

Chỉ giải trên các bảng giả lập dưới đây, không thao tác hệ thống thật hoặc chủ động gây mất kết nối. Bốn bài độc lập được sắp từ phân loại cơ bản tới rà soát đặc tả, xử lý quyền thay đổi và thiết kế đầu ra tổng hợp.

### Bài tập 1. Phân loại phiếu

Bốn mục độc lập có dữ kiện sau:

| Mục | Dữ kiện giả lập |
|---|---|
| T01 | Màn hình cũ chờ; sổ điều phối xác nhận đã nhận tại quầy C11, lần gọi L01 |
| T02 | Có ý định gửi gọi L02 tại máy, chưa biết phía điều phối đã ghi nhận chưa |
| T03 | Chờ, không có yêu cầu chưa rõ; nguồn và quầy xác nhận đủ bằng chứng chưa được nhận; công việc còn hiệu lực |
| T04 | Hai dòng xác nhận hoàn thành cùng `event_id = EV04`, cùng mục và lần gọi |

Với từng mục, ghi: có được vào tập gọi mới không, cần giữ định danh nào và thiếu bằng chứng nào. Không tự thêm giả định rằng hết thời gian chờ là yêu cầu chưa có hiệu lực.

### Bài tập 2. Phát hiện đặc tả nguy hiểm

Một đề xuất viết: “Sau khi mạng ổn định, mọi mục không có kết quả đều chuyển về chờ. Quầy nào xác nhận muộn nhất nhận mục đó. Dòng trùng được xóa để tổng số phục vụ đúng.”

Hãy chỉ ra ít nhất bốn lỗi và viết lại bằng bốn đến sáu câu ở mức nghiệp vụ. Cần đề cập người đang được phục vụ, bằng chứng chưa rõ, xung đột quầy và lưu vết.

### Bài tập 3. Quyền thay đổi khi phục hồi

Trong một ca độc lập, R21 có lần gọi LA21; sổ hiện hành v5 và sự kiện GR21 xác nhận nhân viên NV22 đã nhận R21 tại C21. NV22 còn quyền hợp lệ tại C21. Nhân viên NV21 trước gián đoạn có quyền điều phối khu vực, nhưng quyền đó đã bị thu hồi trước lúc kết nối lại. Giám sát GS21 hiện có quyền xem bằng chứng của khu vực và phê duyệt đính chính; chưa có bằng chứng GR21 sai.

Lập bảng ba hàng cho NV21, NV22, GS21, chỉ rõ quyền xem/xử lý khi phục hồi, trách nhiệm tiếp theo và việc không được làm. Viết thêm kết luận cho R21 gồm trạng thái, lần gọi cần giữ và điều kiện được gọi mới. Không giả định quyền từng có sẽ tự khôi phục.

### Bài tập 4. Thiết kế bộ bàn giao có ngoại lệ và tài chính

Một ca độc lập có bốn mục trong cùng công đoạn; điều phối và giám sát đều có quyền hiện hành trong phạm vi này. Bộ chứng cứ tại mốc kiểm tra được xác nhận đủ, trừ kết quả yêu cầu của S33 đang chưa biết.

| Mục | Dữ kiện đầu vào |
|---|---|
| S31 | Sổ xác nhận đang phục vụ tại D31, lần LC31, sự kiện ES31 có hai bản nhận cùng mã |
| S32 | Dịch vụ hủy toàn phần hợp lệ trước phục vụ, không phí giữ lại và không có bằng chứng trái chiều; giá giả lập 500.000 đồng, người bệnh chịu 150.000 đồng đã thu, bảo hiểm chịu dự kiến 350.000 đồng là phải thu chưa nhận; chưa có chứng từ hoàn hoặc giảm phải thu |
| S33 | Lần LC33 còn hiệu lực; quầy báo gửi xác nhận bắt đầu nhưng chưa biết kết quả |
| S34 | Đang chờ, công việc còn hiệu lực; không có lần gọi hiệu lực, yêu cầu treo hoặc bằng chứng đã nhận/phục vụ |

Nộp bốn đầu ra: (a) bảng kết luận cho S31–S34 và quyền được vào tập gọi mới; (b) tổng phân nhóm bốn mục cùng phát biểu mức phục hồi; (c) hai việc tài chính cần bàn giao cho S32, nêu rõ khoản đã thu và chưa thu; (d) ba tiêu chí **Given–When–Then** lần lượt kiểm tra tác động lặp ES31, kết quả chưa biết LC33 và hủy chưa hoàn tiền S32. Mỗi ngoại lệ phải chỉ ra người phụ trách và điều kiện xử lý tiếp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi đã tự làm</summary>

**Bài 1:** Cả bốn mục đều giữ mã mục và liên kết công việc nguồn. Kết luận riêng như sau:

| Mục | Vào tập gọi mới và định danh cần giữ | Bằng chứng cần bổ sung hoặc kết luận về độ đủ |
|---|---|---|
| T01 | Không; giữ L01 và xác nhận nhận tại C11 | Bằng chứng đã nhận trong đề đủ để chặn gọi mới; màn hình cũ không phủ nhận việc nhận |
| T02 | Không; giữ L02 như tham chiếu ý định/yêu cầu ban đầu, không tự sinh L03 | Cần xác minh phía điều phối đã ghi nhận hay chưa và quầy đã nhận/phục vụ hay chưa; hiện kết quả chưa biết |
| T03 | Có thể trở lại tập chờ với một vị trí T03, sau kiểm tra quyền và thứ tự theo chính sách | Đề đã xác nhận bằng chứng chưa nhận và công việc còn hiệu lực; trước gọi vẫn phải xác nhận không có lần gọi hiệu lực hoặc thay đổi mới. Được chờ không có nghĩa tự phát thông báo khi tải lại |
| T04 | Không; giữ T04, lần gọi liên kết và EV04, một tác động hoàn thành | Dữ kiện đủ kết luận hai bản là cùng EV04; giữ dấu vết cả hai nguồn nhận, không cần một lần phục vụ khác để làm khớp số bản ghi |

**Bài 2:** Không có kết quả không chứng minh chưa nhận hoặc chưa phục vụ. Thời gian xác nhận muộn hơn không quyết định quầy có trách nhiệm. Xóa dòng làm mất chứng cứ. Tổng số đúng có thể che mất một mục bị gọi trùng và một mục bị bỏ sót. Đề xuất cũng bỏ qua trạng thái hủy và yêu cầu chưa biết kết quả.

Một cách viết lại: “Phục hồi từng mục dựa trên trạng thái hiện hành, lần gọi và bằng chứng quầy đã được xác minh. Mục đã nhận hoặc đang phục vụ giữ nguyên trách nhiệm đã xác lập và không được gọi mới. Mục thiếu hoặc mâu thuẫn bằng chứng được giữ để đối soát với người phụ trách cụ thể. Khi hai quầy cùng nhận, người có thẩm quyền xác minh và kết luận, không chọn bằng giờ máy. Dữ liệu lặp không tạo thêm tác động nghiệp vụ nhưng các tham chiếu chứng cứ vẫn được bảo tồn. Chỉ mục đã chứng minh đủ điều kiện chờ mới trở lại tập điều phối theo chính sách.”

**Bài 3:**

| Vai trò | Quyền và trách nhiệm hiện hành | Không được làm |
|---|---|---|
| NV21 | Không xem hoặc xử lý bằng quyền khu vực đã thu hồi; bàn giao vấn đề theo kênh được phép cho người đang có quyền | Không dùng danh sách cũ để nhận hộ, sửa R21 hoặc gọi mới |
| NV22 | Trong quyền C21, cung cấp/xác nhận chứng cứ GR21 và tiếp tục đúng công việc đã nhận | Không xóa chứng cứ hoặc sửa thay quầy khác ngoài phạm vi |
| GS21 | Kiểm tra bằng chứng khu vực; chỉ phê duyệt đính chính khi có căn cứ và lưu lý do/trước/sau | Không đính chính GR21 chỉ vì NV21 không còn quyền hoặc vì màn hình NV21 cũ |

R21 giữ `ACCEPTED`, v5, LA21 và C21; không có căn cứ mở lại để gọi mới. Trước bất kỳ lần gọi mới nào phải có kết luận hợp lệ rằng lần cũ không còn hiệu lực, mục đủ điều kiện chờ và không có nhận/phục vụ đang hiệu lực. Quyền của NV21 thay đổi không phủ nhận việc nhận hợp lệ của NV22.

**Bài 4:**

| Mục | Kết luận tại mốc kiểm tra | Vào tập gọi mới? |
|---|---|---|
| S31 | Giữ `SERVING`, D31, LC31; ES31 có một tác động, bảo toàn hai tham chiếu nhận | Không, vì đã có phục vụ hiệu lực |
| S32 | Giữ `CANCELLED`; bàn giao tài chính chưa hoàn tất | Không, vì hủy đã có hiệu lực |
| S33 | Giữ lần LC33 và nhãn đối soát; giám sát phụ trách xác minh cùng quầy, giữ cả tài nguyên có thể xung đột | Không khi kết quả còn chưa biết; chỉ xử lý tiếp khi đủ bằng chứng và được kết luận theo thẩm quyền |
| S34 | Một vị trí chờ, giữ mốc chờ/ưu tiên đã xác nhận theo chính sách | Có qua điều phối bình thường sau kiểm tra hiện hành, không tự phát thông báo khi tải lại |

Tổng là **4 mục duy nhất = 1 đang phục vụ + 1 kết thúc + 1 chờ + 1 giữ đối soát**. Báo “4/4 đã phân loại, 3 có kết luận, 1 chưa rõ do giám sát phụ trách”, không báo phục hồi hoàn toàn. Hai bản nhận ES31 không làm tổng thành năm.

Bộ phận viện phí được giao hồ sơ hoàn **150.000 đồng đã thu**; bộ phận có quyền đối soát bảo hiểm được giao điều chỉnh giảm **350.000 đồng phải thu chưa nhận** theo quy trình. Chưa có chứng từ thì cả hai việc vẫn chưa hoàn tất; không hoàn 500.000 đồng tiền mặt, không chuyển 350.000 đồng sang người bệnh. Trạng thái hủy hàng đợi được giữ độc lập với tiến độ tài chính.

Ba tiêu chí có thể viết như sau, chỉ đánh giá trên dữ liệu học tập:

1. **Given** S31 đang phục vụ bằng LC31 và ES31 có hai bản nhận, **When** lập lại bảng đối soát với cùng dữ kiện, **Then** vẫn chỉ một mục phục vụ, một tác động ES31, giữ cả tham chiếu nguồn và không sinh lần gọi mới. Mục tiêu là khử tác động lặp, không xóa chứng cứ.
2. **Given** kết quả yêu cầu bắt đầu của LC33 chưa biết, **When** đến mốc rà soát mà chưa có bằng chứng bổ sung, **Then** S33 vẫn được giữ cùng LC33, giám sát tiếp tục phụ trách và không coi hết thời gian chờ là bằng chứng chưa phục vụ.
3. **Given** S32 đã hủy hợp lệ nhưng chưa có chứng từ hoàn/giảm phải thu, **When** lập báo cáo phục hồi, **Then** S32 không trở lại chờ, hoàn 150.000 đồng và giảm phải thu 350.000 đồng vẫn được báo đang xử lý riêng. Như vậy không dùng tiến độ tài chính để mở lại công việc đã hủy.

</details>

## Câu hỏi tự kiểm tra

1. Thiết bị đã trực tuyến có chứng minh mọi mục hàng đợi đã phục hồi nghiệp vụ không? Vì sao?
2. Hai mục có cùng mã người bệnh có đủ để kết luận trùng và xóa một mục không?
3. Hai bản ghi kiểm toán cho cùng một sự việc có chứng minh đã phục vụ hai lần không?
4. `SERVING + MANUAL_REVIEW` có nhất thiết mâu thuẫn không? Khi nào cặp này có ý nghĩa?
5. Vì sao hết thời gian chờ phản hồi không đủ để kết thúc lần gọi cũ và tạo lần gọi mới?
6. Kết quả KQ-v1 được điều chỉnh thành KQ-v2 có tự tạo nhu cầu gọi thực hiện dịch vụ lại không? Cần giữ gì để truy vết?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **Không.** Trực tuyến chỉ mô tả thiết bị; từng mục vẫn có thể thiếu bằng chứng, tranh chấp quầy hoặc chưa rõ kết quả yêu cầu. Phải báo riêng kết luận và ngoại lệ ở mốc đối soát.
2. **Không.** Một người có thể có nhiều công việc hoặc công đoạn hợp lệ. Phải đối chiếu mã mục, công việc nguồn, công đoạn và lần gọi; nghi hồ sơ trùng thì theo luồng xác minh/gộp được phê duyệt, không tự gộp khi phục hồi.
3. **Không.** Cùng sự việc có thể được ghi ở nhiều nguồn. Phải xác định sự kiện và bằng chứng nghiệp vụ liên quan, khử tác động lặp nhưng bảo toàn nguồn, không đếm số bản nhật ký thành số lần phục vụ.
4. **Không nhất thiết.** Có thể đã đủ bằng chứng đang phục vụ nhưng còn mâu thuẫn quầy chịu trách nhiệm. Khi đó giữ bằng chứng phục vụ và trạng thái rà soát riêng; không kéo về chờ để loại bỏ mâu thuẫn trên màn hình.
5. **Vì chưa nhận được phản hồi không chứng minh yêu cầu chưa có hiệu lực.** Lần gọi hoặc xác nhận cũ có thể đã được ghi nhận. Cần đối soát yêu cầu ban đầu; nếu chưa đủ chứng cứ thì tiếp tục giữ, không tạo lần mới theo suy đoán.
6. **Không.** Điều chỉnh phiên bản kết quả không tự tạo công việc dịch vụ mới. Giữ liên kết KQ-v1/KQ-v2, lý do, thẩm quyền và trạng thái phát hành/thu hồi phù hợp; công việc bổ sung nếu có phải có yêu cầu hợp lệ và định danh riêng.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu từng mục bằng mã ổn định, công việc nguồn và lần gọi; không dùng riêng số hiển thị hoặc tên người bệnh.
- [ ] Ghi rõ mốc, nguồn, phiên bản và khoảng bằng chứng còn thiếu trước kết luận được gọi mới.
- [ ] Giữ nguyên lần gọi/quầy đã nhận hoặc đang phục vụ khi có bằng chứng hợp lệ; không kéo lùi bằng màn hình cũ.
- [ ] Tách mục chưa biết kết quả thành hồ sơ có người phụ trách, điều kiện xử lý tiếp và tài nguyên cần giữ để tránh xung đột.
- [ ] Kiểm tra quyền hiện hành theo cơ sở/quầy trước cung cấp lại danh sách và phê duyệt thay đổi; không dùng quyền đã thu hồi.
- [ ] Chứng minh cùng sự kiện hoặc quyết định đã xử lý không tạo thêm nhận, phục vụ, vị trí chờ hay ngoại lệ trùng; giữ bằng chứng nguồn.
- [ ] Bảo toàn một vị trí và mốc chờ/ưu tiên được xác nhận của mục đủ điều kiện; không tự phát lại thông báo khi kết nối lại.
- [ ] Phân nhóm Q701–Q708 thành 3 + 2 + 1 + 2 = 8 mục duy nhất; nêu rõ RC705/RC708 chưa giải quyết thay vì báo phục hồi hoàn toàn.
- [ ] Giữ hủy độc lập với hoàn tiền và giảm phải thu; kiểm tra đúng phần người bệnh đã nộp, phần bảo hiểm chưa trả và chứng từ trước báo đã tất toán.
- [ ] Không tự gộp hồ sơ, tạo chỉ định hoặc gọi lại dịch vụ từ kết quả điều chỉnh; giữ liên kết phiên bản và quyết định có thẩm quyền.
- [ ] Kiểm tra mọi kết luận nhạy cảm có bằng chứng, trạng thái trước/sau và vai trò đề nghị/xác minh/phê duyệt; chỉ công bố dữ kiện tối thiểu đúng đối tượng.
- [ ] Dùng bảng giả lập để kiểm chứng các nhánh nghiệm thu; không yêu cầu gây sự cố, tái hiện lỗi hay thao tác dữ liệu/hệ thống thật.

## Ghi nhớ

Phục hồi an toàn được chứng minh ở từng mục bằng việc giữ đúng người đang được phục vụ, không tạo thêm lần gọi từ kết quả chưa biết, khử tác động lặp và bàn giao minh bạch các trường hợp chưa rõ. Giao diện có dữ liệu trở lại mới chỉ là điểm bắt đầu của đối soát.

## Tài liệu tham khảo

- [HL7 FHIR R4 – Task](https://hl7.org/fhir/R4/task.html): mô tả theo dõi hoạt động và trạng thái thực hiện. Dùng để tham khảo cách tách công việc, chủ thể chịu trách nhiệm và tiến trình. Các trạng thái hàng đợi của bài là mô hình nghiệp vụ đề xuất, không khẳng định ánh xạ một-một sang mã Task.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo việc ghi sự kiện kiểm toán, tác nhân và kết quả hành động. Một hành động có thể được ghi ở nhiều nguồn; không được đồng nhất số bản ghi nhật ký với số lần phục vụ.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo ngữ cảnh tạo/sửa phiên bản và liên kết đến nguồn hình thành. Hữu ích khi mô tả nhập bù có phê duyệt hoặc điều chỉnh kết quả có lưu vết.

Các liên kết trên sử dụng bản R4 công bố để tham khảo nhất quán. Chúng không tự quy định quy trình phục hồi hàng đợi, thời gian chờ, chính sách hoàn tiền hoặc thẩm quyền nội bộ của cơ sở.
