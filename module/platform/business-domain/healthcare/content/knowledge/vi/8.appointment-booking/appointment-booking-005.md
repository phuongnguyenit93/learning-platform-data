# Chống tạo hai lịch khi người dùng bấm xác nhận nhiều lần

> **Trọng tâm bài học:** Đặc tả một ý định đặt lịch được tiếp nhận hợp lệ chỉ tạo tối đa một lịch hẹn, dù ứng dụng hoặc tổng đài gửi xác nhận nhiều lần. **Nguyên tắc cốt lõi:** Nhận diện cùng ý định phải đi kèm kiểm soát sức chứa, lịch xung đột và quyền hiện tại; mất phản hồi không phải bằng chứng để tạo lại lịch hoặc thu lại tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã ý định, mã lần gửi, mã lịch hẹn và mã giao dịch tài chính trong một tình huống gửi xác nhận lặp.
- Lập bảng quyết định cho gửi lại cùng nội dung, dùng lại mã nhưng đổi nội dung và xác nhận một ý định mới.
- Đặc tả kết quả quan sát được khi hai lần gửi cùng ý định hoặc hai ý định khác nhau cùng tới một suất cuối.
- Viết tiêu chí nghiệm thu cho mất phản hồi, thu hồi quyền, lịch đã hủy và yêu cầu đến sau cửa sổ gửi lại.
- Đối chiếu số lịch, số suất và khoản tạm thu trên dữ liệu giả lập để phát hiện tác động nghiệp vụ bị nhân đôi.

## 1. Vấn đề nghiệp vụ cần giải quyết

Người bệnh chọn một khung giờ rồi bấm **Xác nhận**. Màn hình vẫn quay nên họ bấm thêm lần nữa, tải lại trang, hoặc gọi tổng đài nhờ kiểm tra. Nếu mỗi lần gửi đều được coi là một yêu cầu đặt mới, cơ sở y tế có thể ghi nhận hai lịch hẹn, chiếm hai suất, gửi hai thông báo và kéo theo hai yêu cầu tạm thu.

Mục tiêu cần đặc tả là: **một ý định đặt lịch đã được tiếp nhận hợp lệ chỉ tạo tối đa một lịch hẹn; các lần gửi lại phải giúp xác định kết quả của ý định đó**. Bảo đảm này có phạm vi và điều kiện nhận diện cụ thể, không phải lời hứa rằng mọi yêu cầu có vẻ giống nhau đều được gộp thành một.

Bài này tập trung vào phân tích vận hành của cơ sở y tế: ai đang đặt cho ai, đang đặt suất nào, kết quả nào đã được ghi nhận, bên nào được xem kết quả và bộ phận nào xử lý khi chưa rõ kết quả. Tất cả mã, thời điểm, số tiền và chính sách minh họa đều là **giả lập**, không phải dữ liệu người bệnh thật, điều khoản bảo hiểm hay hướng dẫn chẩn đoán, điều trị.

### 1.1. Không lẫn các đối tượng nghiệp vụ

| Đối tượng | Vai trò trong tình huống xác nhận lặp | Điều không được suy ra từ một lần xác nhận |
|---|---|---|
| Hồ sơ người bệnh | Xác định đúng người được đặt lịch | Gửi lại yêu cầu không được tạo thêm hồ sơ người bệnh |
| Ý định đặt lịch | Ghi nhận một hành động đặt cụ thể đã được người dùng xác nhận | Không đồng nhất với tài khoản, phiên đăng nhập hay nội dung biểu mẫu |
| Lần gửi xác nhận | Một lần ứng dụng, quầy hoặc tổng đài gửi ý định vào hệ thống | Ba lần gửi không có nghĩa là ba lịch hẹn |
| Lịch hẹn | Cam kết sắp xếp thời gian và nguồn lực sau khi được chấp nhận | Chưa chứng minh người bệnh đã đến hoặc đã sử dụng dịch vụ |
| Lượt khám/tiếp nhận | Ghi nhận một lần người bệnh được tiếp nhận theo quy trình riêng | Không tự tạo lượt chỉ vì nhận lại thông điệp xác nhận lịch |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ thuộc quy trình được phân quyền | Không tự phát sinh chỉ định từ thao tác gửi lại lịch |
| Kết quả dịch vụ | Đầu ra có trạng thái, phiên bản và quyền xem riêng | Không thuộc dữ liệu cần trả trong phản hồi đặt lịch thông thường |

Trong HL7 FHIR R4, `Appointment` mô tả việc đặt một sự kiện y tế tại thời gian xác định; tài nguyên này có định danh nghiệp vụ và trạng thái riêng. Một lịch hẹn có thể liên quan tới một hoặc nhiều `Encounter`, vì vậy không nên dùng chung khái niệm lịch hẹn và lượt khám. Đây là cơ sở đối chiếu thuật ngữ, không phải quy định về khóa chống gửi lặp. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment-definitions.html).

## 2. Nhận diện theo ý định đặt, không theo số lần bấm

### 2.1. Ý định và lần gửi là hai lớp khác nhau

Ví dụ người bệnh giả lập `NB-701` đã xác nhận việc đặt dịch vụ hành chính `DV-A` tại cơ sở `CS-A`, suất `S-0900`. Hệ thống ghi nhận ý định `YD-701`. Hai lần gửi lại vẫn thuộc `YD-701`, nhưng từng lần có mã truy vết riêng để biết kênh nào gửi và nhận phản hồi gì.

Nguyên tắc idempotency cho phép gửi lại một thao tác mà không lặp tác động của thao tác đó. Tài liệu AWS phân tích việc dùng định danh yêu cầu để biểu đạt ý định, thay vì chỉ suy từ các tham số giống nhau; cùng định danh nhưng tham số thay đổi phải được xử lý như một bất đồng cần làm rõ. [AWS Builders’ Library: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

Áp dụng vào mô hình học tập này:

- **Mã ý định** tồn tại xuyên suốt các lần gửi lại của cùng một xác nhận.
- **Mã lần gửi** thay đổi ở mỗi lần gửi, phục vụ truy vết, không dùng để quyết định tạo lịch mới.
- **Mã lịch hẹn** chỉ có sau khi lịch được ghi nhận thành công; đây là kết quả được liên kết về ý định.
- **Mã giữ chỗ**, nếu có, thuộc cơ chế giữ suất tạm thời, có chủ sở hữu và thời hạn riêng.
- **Mã ủy quyền** hoặc quan hệ đặt thay thuộc quản lý quyền; mã ý định không thay thế chúng.

Nếu ứng dụng sinh mã ý định mới sau mỗi lần bấm, hệ thống nhận được ba ý định khác nhau và không còn căn cứ trực tiếp để coi đó là ba lần gửi của một ý định. Nếu ứng dụng dùng một mã duy nhất cho mọi lần đặt của cùng người bệnh, nó lại có thể chặn nhầm lần đặt hợp lệ tiếp theo.

### 2.2. Phạm vi của khóa chống gửi lặp

Một phạm vi nhận diện đề xuất trong bài là:

```text
Phạm vi cơ sở/đơn vị quản lý + loại thao tác + mã ý định đặt
    -> một bản ghi xử lý ý định
    -> tối đa một mã lịch hẹn được tạo bởi thao tác đó
```

Đây là mô hình nghiệp vụ, không phải định dạng API bắt buộc. Bản ghi phải gắn với đúng hồ sơ người bệnh và bối cảnh đặt thay đã được xác minh. Không đưa họ tên, số điện thoại hay thông tin sức khỏe vào chuỗi mã để nhân viên nhìn mã là biết người bệnh nào.

Người thao tác hiện tại được lưu riêng. Khi tổng đài tiếp tục một ý định từ ứng dụng, việc thay đổi nhân viên thao tác không tự sinh ý định mới, nhưng tổng đài phải được phép tiếp cận ý định và hành động thay người bệnh. Cơ chế liên kết xuyên kênh phải do hệ thống kiểm soát, không dựa vào việc ai đó cung cấp một chuỗi mã.

BA cần thống nhất rõ phạm vi ngay từ đặc tả. Khóa chỉ có ý nghĩa trong một phiên trình duyệt sẽ không xử lý được việc đóng trình duyệt rồi mở lại. Khóa chỉ có ý nghĩa riêng ở từng kênh sẽ không đủ để nhận ra cùng một ý định đang được ứng dụng và tổng đài tiếp tục.

### 2.3. Nội dung giống nhau chưa đủ kết luận cùng ý định

| Tình huống | Cách hiểu nghiệp vụ | Hướng xử lý |
|---|---|---|
| Cùng `YD-701`, cùng nội dung xác nhận, gửi lại vì chưa thấy kết quả | Cùng ý định | Tiếp tục hoặc tra kết quả của `YD-701`, không tạo lịch thứ hai |
| Cùng `YD-701` nhưng đổi người bệnh, cơ sở hoặc suất | Nội dung quan trọng không còn khớp | Báo không khớp, không âm thầm sửa lịch cũ hoặc tạo lịch mới |
| Ý định mới, nội dung trùng lịch đang có | Có thể là đặt nhầm hoặc một nhu cầu mới | Kiểm tra quy tắc lịch trùng/xung đột, làm rõ nhu cầu; không tự gọi là gửi lại |
| Người bệnh chủ động đặt thêm lần khác cùng loại dịch vụ | Ý định mới hợp lệ về mặt nhận diện | Cấp mã ý định mới; vẫn phải kiểm tra suất, quyền và chính sách đặt thêm |
| Lịch cũ đã hủy, người bệnh muốn đặt lại | Một giao dịch đặt mới | Không dùng gửi lại xác nhận cũ để khôi phục lịch đã hủy |
| Nhân viên dùng biểu mẫu cũ cho người bệnh khác | Lẫn ngữ cảnh | Chặn việc dùng lại ý định, yêu cầu xác minh người bệnh trước khi lập ý định phù hợp |

Các trường quan trọng để đối chiếu trong ví dụ gồm: hồ sơ người bệnh, cơ sở, mã dịch vụ/loại lịch, suất và phiên bản đề nghị đã được người dùng xác nhận. Dữ liệu như mã lần gửi, thời điểm ghi log hoặc phiên bản ứng dụng không làm thay đổi ý định. Danh sách trường phải được chốt với đơn vị vận hành, không so sánh tùy tiện mọi ký tự của biểu mẫu.

## 3. Bốn hàng rào độc lập phải cùng tồn tại

Không nên gộp mọi lỗi thành “trùng lịch”. Một hệ thống có thể làm đúng chống gửi lặp nhưng vẫn nhận quá số suất do hai người bệnh đặt đồng thời.

| Hàng rào | Câu hỏi cần trả lời | Phạm vi bảo vệ |
|---|---|---|
| Chống gửi lặp theo ý định | Xác nhận này đã được xử lý chưa? | Một ý định không tạo thêm lịch do gửi lại |
| Kiểm soát sức chứa | Còn đủ suất của nguồn lực tại thời điểm chấp nhận không? | Hai ý định khác nhau không cùng lấy suất cuối |
| Quy tắc lịch trùng/xung đột của người bệnh | Nhu cầu mới có chồng lấn hoặc đáng nghi với lịch khác không? | Hạn chế đặt nhầm qua nhiều ý định hoặc nhiều kênh |
| Kiểm soát quyền | Người này được làm thao tác nào với người bệnh và cơ sở này? | Không tạo hoặc trả dữ liệu sai phạm vi |

Nút Xác nhận bị vô hiệu hóa trong lúc chờ là một trợ giúp giao diện. Nó không thay thế bốn hàng rào trên, vì người dùng có thể đổi thiết bị, dùng kênh khác hoặc mất phản hồi sau khi lịch đã được ghi nhận.

### Khóa xử lý khác với giữ suất

“Khóa theo ý định” ở đây là quy tắc chỉ có một kết quả tạo lịch cho ý định đó. Nó không có nghĩa là giữ nguồn lực vô thời hạn cho một tác vụ đang treo.

- Bản ghi đang xử lý giúp các lần gửi sau biết phải theo dõi cùng công việc.
- Giữ chỗ tạm giúp bảo vệ một suất trong khoảng thời gian được chính sách cho phép.
- Lịch đã xác nhận chiếm suất theo trạng thái lịch hẹn và quy định vận hành.
- Khi hết thời hạn xử lý hoặc giữ chỗ, phải kiểm tra nguồn dữ liệu có thẩm quyền trước khi giải phóng, nhận lại hoặc báo thất bại.

Nếu một yêu cầu đã tạo lịch nhưng phản hồi bị mất, hết thời gian chờ trên màn hình không được làm hệ thống tự giải phóng suất đó. Ngược lại, một bản ghi “đang xử lý” bị bỏ quên cũng không được giữ mãi suất chưa được đặt thành công.

## 4. Dữ liệu và trạng thái cần nhìn thấy trong phân tích

### 4.1. Hồ sơ xử lý ý định

| Nhóm dữ liệu | Nội dung tối thiểu trong mô hình giả lập | Mục đích |
|---|---|---|
| Nhận diện | Đơn vị quản lý, loại thao tác, mã ý định | Tìm đúng một công việc đã được tiếp nhận |
| Ngữ cảnh nghiệp vụ | Người bệnh, cơ sở, dịch vụ, suất, phiên bản xác nhận | Phát hiện nội dung thay đổi khi gửi lại |
| Chủ thể và quyền | Người khởi tạo, người thao tác từng lần, căn cứ đặt thay | Phân biệt chủ thể được đặt lịch và người đang thao tác |
| Tiến trình | Trạng thái xử lý, thời điểm tiếp nhận, mốc theo dõi | Tránh lập công việc mới khi công việc cũ chưa rõ kết quả |
| Kết quả | Mã lịch hẹn hoặc lý do từ chối đã xác định | Trả đúng kết quả của ý định |
| Truy vết | Kênh và mã từng lần gửi, tham chiếu xử lý liên quan | Phục vụ đối soát và hỗ trợ vận hành |
| Vòng đời dữ liệu | Hạn được gửi lại, chính sách lưu liên kết tối thiểu | Xử lý yêu cầu đến muộn và giảm lưu dữ liệu không cần thiết |

Không cần lưu nguyên văn mọi phản hồi chứa thông tin người bệnh để giải quyết gửi lặp. Có thể lưu liên kết và kết quả nghiệp vụ tối thiểu rồi tạo lại phần hiển thị theo quyền hiện tại.

### 4.2. Tách trạng thái công việc, trạng thái lịch và nhận thức của màn hình

| Lớp | Ví dụ trạng thái nội bộ của bài | Ý nghĩa |
|---|---|---|
| Xử lý ý định | Đã tiếp nhận, đang xử lý, thành công, từ chối đã xác định, cần đối soát | Công việc tạo lịch đã đi tới đâu |
| Lịch hẹn | Đã xác nhận, đã hủy, đã đến, hoàn tất lịch | Vòng đời của lịch được tạo |
| Màn hình/kênh gửi | Đang chờ, chưa nhận được phản hồi, đã hiển thị kết quả | Những gì kênh đó hiện biết |

“Chưa nhận được phản hồi” trên ứng dụng không chứng minh hệ thống chưa tạo lịch. “Cần đối soát” là một trạng thái vận hành của việc xử lý, không được tự ánh xạ thành trạng thái chuẩn của `Appointment`.

Sau khi ý định đã thành công, lịch có thể được hủy theo một giao dịch khác. Gửi lại xác nhận ban đầu chỉ giúp nhận biết lịch nào đã từng được tạo, không đưa lịch trở lại trạng thái đã xác nhận. Người còn quyền xem cần được thấy rõ cả kết quả tạo ban đầu và trạng thái hiện tại, tránh dùng thông báo cũ để hướng dẫn người bệnh tới cơ sở.

## 5. Bộ quy tắc nghiệp vụ đề xuất

Các quy tắc dưới đây là lựa chọn thiết kế cho mô hình học tập; cơ sở thực tế cần phê duyệt phạm vi, thời hạn và người chịu trách nhiệm.

| Mã | Quy tắc | Kết quả có thể quan sát |
|---|---|---|
| XL-01 | Một ý định được tạo trước hoặc tại thời điểm tiếp nhận xác nhận đầu tiên và được dùng ổn định khi gửi lại | Nhiều mã lần gửi cùng trỏ về một mã ý định |
| XL-02 | Mỗi ý định chỉ có tối đa một kết quả tạo lịch thành công | Không tồn tại hai mã lịch được tạo bởi cùng ý định |
| XL-03 | Một lần gửi lại không tự mở thêm nhánh tạo lịch trong khi nhánh trước đang xử lý | Kênh sau nhận trạng thái theo dõi, không được hứa có thêm suất |
| XL-04 | Nội dung quan trọng khác với bản đã xác nhận phải được làm rõ | Không thay người bệnh hoặc suất của lịch cũ bằng gửi lại |
| XL-05 | Chấp nhận lịch phải gắn với kiểm tra quyền hành động và kiểm tra sức chứa có hiệu lực tại thời điểm ghi nhận | Không dựa riêng vào màn hình còn suất hoặc lần kiểm tra quyền trước đó |
| XL-06 | Ghi nhận kết quả tạo lịch, liên kết ý định và chiếm suất phải nhất quán | Không có lịch đã tạo nhưng mọi lần gửi sau lại được coi là chưa xử lý |
| XL-07 | Khi không xác định được một lần ghi nhận đã thành công hay chưa, đưa về đối soát cùng ý định | Không tạo mới chỉ vì hết thời gian chờ |
| XL-08 | Kết quả cũ chỉ được hiển thị sau khi kiểm tra quyền đọc hiện tại | Người không còn quyền đọc không nhận lại dữ liệu lịch qua phản hồi cũ |
| XL-09 | Lịch đã hủy hoặc thay đổi không được hồi sinh khi gửi lại xác nhận ban đầu | Trả đúng liên kết lịch, kèm trạng thái hiện tại nếu được phép xem |
| XL-10 | Hết cửa sổ gửi lại không có nghĩa là được xử lý mã cũ như yêu cầu mới | Yêu cầu cũ được hướng tới tra cứu/đối soát theo quyền, không tạo âm thầm |
| XL-11 | Ý định mới phải qua đầy đủ quy tắc lịch trùng và sức chứa | Mã mới không phải cách bỏ qua lịch đang có |
| XL-12 | Thu tiền, phát hành chứng từ và gửi thông báo có cơ chế nhận diện công việc riêng | Gửi lại xác nhận không tự thu tiền hoặc gửi thêm xác nhận nghiệp vụ |

Quy tắc XL-06 mô tả tính nhất quán cần nghiệm thu, không áp đặt một công nghệ cơ sở dữ liệu. Khi hệ thống có nhiều thành phần, nhóm kỹ thuật phải giải thích cách phát hiện và xử lý trạng thái dở dang sao cho kết quả vận hành đáp ứng quy tắc này.

## 6. Luồng xử lý dưới góc nhìn vận hành

```mermaid
flowchart TD
    A[Nhận xác nhận có mã ý định] --> B{Đủ quyền cho yêu cầu hiện tại?}
    B -- Không --> C[Từ chối an toàn, không lộ dữ liệu lịch]
    B -- Có --> D{Đã có bản ghi ý định?}
    D -- Có --> E{Nội dung quan trọng khớp?}
    E -- Không --> F[Yêu cầu làm rõ, không tạo hoặc sửa lịch]
    E -- Có --> G{Kết quả đã xác định?}
    G -- Chưa --> H[Theo dõi hoặc đối soát cùng ý định]
    G -- Rồi --> I[Kiểm tra quyền đọc hiện tại]
    I --> J[Trả kết quả phù hợp, không lặp tác động]
    D -- Chưa --> K[Đăng ký xử lý ý định, ngăn nhánh tạo song song]
    K --> L[Kiểm tra quyền tại điểm chấp nhận, sức chứa và lịch xung đột]
    L --> M{Có thể chấp nhận?}
    M -- Không --> N[Ghi lý do từ chối đã xác định]
    M -- Có --> O[Ghi lịch, chiếm suất và liên kết kết quả nhất quán]
    N --> I
    O --> I
```

Sơ đồ cần được đọc với hai lưu ý:

1. Giữa bước “chưa có bản ghi” và “đăng ký xử lý”, yêu cầu khác có thể tới. Hệ thống phải phân xử để chỉ một nhánh trở thành nhánh tạo của ý định; thao tác tra cứu trước đơn thuần không đủ làm bằng chứng chống trùng.
2. Kiểm tra quyền đầu vào, kiểm tra quyền ở điểm chấp nhận và kiểm tra quyền trước khi trả dữ liệu giải quyết những thời điểm khác nhau. Khi xử lý kéo dài hoặc chuyển người thao tác, không được mặc định quyền cũ vẫn còn hiệu lực.

### 6.1. Khi cùng ý định đến qua nhiều kênh

Trên ứng dụng, người bệnh đã có `YD-701` nhưng chưa thấy kết quả. Tổng đài chỉ được tiếp tục ý định này sau khi xác minh và mở được ngữ cảnh theo quy trình phân quyền. Kênh tổng đài ghi mã lần gửi mới nhưng vẫn dùng liên kết của `YD-701`.

Nếu tổng đài chưa có cách liên kết tin cậy, nó không được suy đoán cùng ý định chỉ vì trùng số điện thoại và thời gian. Nhân viên phải tra cứu trong phạm vi được phép, xác minh lịch đang có hoặc chuyển đối soát. Nếu cuối cùng người bệnh xác nhận một nhu cầu mới, hệ thống mới lập ý định mới và kiểm tra lịch trùng như bình thường.

Chống gửi lặp không thể tự biết hai ý định độc lập được tạo ở hai kênh thực ra là cùng nhu cầu trong đầu người bệnh. BA phải chỉ ra khoảng trống này, cùng cơ chế liên kết hoặc bước làm rõ được vận hành chấp nhận.

### 6.2. Khi hai ý định khác nhau tranh suất cuối

`YD-701` của `NB-701` và `YD-702` của `NB-702` cùng đặt suất có sức chứa một. Đây không phải gửi lặp. Kết quả hợp lệ là chỉ một ý định nhận suất; ý định còn lại nhận kết quả hết suất hoặc được mời chọn phương án khác theo chính sách.

Không trả mã lịch của người thắng cho người còn lại. Không gom hai người bệnh thành một lịch. Nếu nguồn lực thực tế có sức chứa lớn hơn một, sức chứa được mô tả theo đơn vị phù hợp; không suy số suất từ số lần gửi thông điệp.

### 6.3. Khi phản hồi bị mất hoặc tiến trình bị gián đoạn

| Điểm gián đoạn | Tình trạng phải làm rõ | Hành vi vận hành mong muốn |
|---|---|---|
| Kênh chưa biết xác nhận đã được tiếp nhận chưa | Chưa có bằng chứng về kết quả | Gửi lại cùng ý định trong phạm vi cho phép hoặc tra trạng thái |
| Đã tiếp nhận, chưa có kết quả cuối | Công việc vẫn đang xử lý | Theo dõi cùng công việc; quá hạn thì chuyển hàng đợi đối soát |
| Đã tạo lịch, phản hồi không tới màn hình | Kết quả thực tế đã có | Tìm lại lịch qua ý định và trả dữ liệu theo quyền hiện tại |
| Có dấu hiệu lịch và liên kết ý định không nhất quán | Không thể kết luận chỉ từ một màn hình | Đối soát nguồn đặt lịch có thẩm quyền, không lập lịch thay thế ngay |
| Đã xác định không tạo lịch do hết suất | Từ chối đã có kết luận | Trả cùng kết luận; muốn thử một đề nghị mới thì lập ý định mới có xác nhận |
| Chỉ thông báo gửi thất bại | Lịch có thể đã tạo thành công | Xử lý gửi thông báo riêng, không chạy lại nghiệp vụ tạo lịch |

Đơn vị trực xử lý cần có danh sách việc quá hạn, người phụ trách, mốc kiểm tra lại và kết quả cuối được ghi nhận. “Đang xử lý” không được là nơi cất lỗi vô thời hạn. Chỉ kết luận thất bại chắc chắn khi đã có đủ bằng chứng rằng không có lịch được tạo hoặc công việc cũ đã được kết thúc an toàn.

## 7. Quyền hiện tại quyết định dữ liệu được trả

OWASP khuyến nghị xác thực quyền trên từng yêu cầu và cho đúng đối tượng được truy cập. Trong bài này, nguyên tắc đó áp dụng cả khi gửi lại và khi đọc kết quả đã có, không chỉ ở lần đặt đầu. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Giả sử người đại diện `DD-21` được đặt thay cho `NB-701` ở lần đầu. Sau đó quyền đặt thay hoặc quyền xem bị thay đổi. Gửi lại `YD-701` không khôi phục quyền đã mất và không cho phép nhận bản sao phản hồi trước đây.

Cần phân biệt ba quyết định:

- **Được tạo lịch:** có thể ghi nhận một cam kết đặt cho đúng người bệnh, cơ sở, loại lịch và phạm vi được giao hay không.
- **Được đọc kết quả:** hiện tại có thể xem mã lịch, người bệnh, thời gian và phần thông tin nào.
- **Được sửa hoặc hủy:** thuộc giao dịch khác, cần quyền và xác nhận tương ứng; không kế thừa chỉ vì biết mã ý định.

Nếu quyền đã bị thu hồi trước khi chấp nhận, không tiếp tục tạo dựa trên quyền cũ. Nếu lịch đã được tạo hợp lệ rồi quyền đọc mới bị thu hồi, giữ nguyên kết quả nghiệp vụ đã ghi nhận nhưng không trả dữ liệu bị hạn chế. Không tự hủy lịch để “sửa” lỗi không được xem.

Với một công việc đang ở trạng thái chưa rõ kết quả, việc người gửi hiện không được đọc không phải căn cứ để đổi kết quả thành “đặt thất bại”. Người có thẩm quyền vẫn phải đối soát nội bộ. Phản hồi ra kênh đó cần trung tính, chẳng hạn “Không thể hiển thị thông tin với quyền hiện tại. Vui lòng dùng kênh hỗ trợ được xác minh”, không tiết lộ tên, suất hoặc tình trạng của lịch ngoài phạm vi được phép.

Mã chống gửi lặp không phải mật khẩu, giấy ủy quyền, bằng chứng thanh toán hay công cụ tra cứu công khai. Phần hiển thị và nhật ký cũng phải theo quyền: nhân viên hỗ trợ có thể cần mã truy vết và tiến trình, nhưng không mặc nhiên cần toàn bộ thông tin dịch vụ hay kết quả của người bệnh.

## 8. Sản phẩm mẫu: ba lần xác nhận, một lịch hẹn

### 8.1. Dữ kiện ban đầu

Cơ sở giả lập `CS-A` mở suất `S-0900` cho ngày **20/04/2027, 09:00–09:20, UTC+07:00**, sức chứa **một lịch**, chưa có giữ chỗ hay lịch chiếm suất. Hồ sơ `NB-701` đã tồn tại. Tài khoản người bệnh đủ quyền tự đặt và xem lịch của mình. Đây là dịch vụ minh họa `DV-A`, không chứa thông tin bệnh lý.

Người bệnh xác nhận đúng phiên bản đề nghị `DG-03`. Ý định `YD-701` gắn với `NB-701`, `CS-A`, `DV-A`, `S-0900`, `DG-03`. Trong cửa sổ gửi lại của tình huống, nội dung không thay đổi.

### 8.2. Diễn biến và kết quả mong muốn

| Bước | Sự kiện giả lập | Cách xử lý đúng | Bằng chứng vận hành |
|---|---|---|---|
| 1 | Ứng dụng gửi lần `GUI-01`, ý định `YD-701` | Tiếp nhận một công việc, kiểm tra quyền, suất và lịch xung đột | Có bản ghi xử lý `YD-701` |
| 2 | Người bệnh bấm thêm, phát sinh `GUI-02` cùng ý định | Không mở nhánh tạo thứ hai | Hai lần gửi liên kết một công việc |
| 3 | Nhánh đầu chấp nhận và tạo `LH-701` | Ghi lịch, chiếm một suất và liên kết `YD-701` nhất quán | Một lịch `LH-701`, sức chứa còn lại bằng 0 |
| 4 | Phản hồi tới ứng dụng bị mất | Không đổi trạng thái lịch vì mất phản hồi | `LH-701` vẫn đã xác nhận |
| 5 | Tổng đài được xác minh tiếp tục `YD-701`, gửi `GUI-03` | Kiểm tra quyền hiện tại rồi trả kết quả của lịch đã có | Tổng đài có bằng chứng liên kết, không tạo lịch mới |
| 6 | Ứng dụng đọc lại trạng thái khi vẫn đủ quyền | Hiển thị `LH-701` và trạng thái hiện tại | Các kênh không có hai mã lịch mâu thuẫn |

Số lần gửi là **3**; số ý định là **1**; số lịch mới là **1**; số suất bị chiếm là **1**. Đây là các chỉ số khác nhau. Không lấy số thông điệp xác nhận nhận được để tính số lượt người bệnh hoặc công suất đã sử dụng.

### 8.3. Những nhánh không được xử lý nhầm

- Nếu `GUI-02` giữ `YD-701` nhưng đổi sang `NB-702`, hệ thống từ chối nội dung không khớp; không chuyển quyền sở hữu của lịch.
- Nếu người bệnh xác nhận một ý định mới `YD-703` với đúng nội dung của lịch đang có, hệ thống kiểm tra lịch trùng và sức chứa. Với suất sức chứa một đã bị `LH-701` chiếm, không thể chấp nhận thêm. Việc trả lời phải phân biệt yêu cầu mới bị từ chối với gửi lại yêu cầu cũ.
- Nếu người bệnh muốn một lịch khác vào suất `S-1000`, đó là đề nghị mới và ý định mới. Không sửa `YD-701` để thay thời gian; đổi lịch, nếu được yêu cầu, phải theo giao dịch đổi lịch riêng.
- Nếu tổng đài không có quyền xem `NB-701`, không trả thông tin `LH-701` dù mã ý định đúng. Việc kiểm tra nội bộ không biến thành quyền tiết lộ dữ liệu cho người gọi.
- Nếu sau này `LH-701` đã được hủy hợp lệ, lần gửi đến muộn của `YD-701` không đặt lại suất. Người đủ quyền được biết lịch đã từng được tạo nhưng hiện đã hủy.

### 8.4. Không nhân đôi nghĩa vụ tài chính

Giả sử sau khi lịch được xác nhận, cơ sở mới đưa ra dự toán giả lập:

| Khoản | Số tiền giả lập | Trạng thái và giới hạn |
|---|---:|---|
| Tổng dự kiến | 500.000 đồng | Dự toán, chưa phải hóa đơn hay dịch vụ đã thực hiện |
| Phần người bệnh dự kiến chịu | 200.000 đồng | Chưa phải số phải thu cuối cùng |
| Phần bên bảo hiểm dự kiến chịu | 300.000 đồng | Chờ xác minh quyền lợi, không tự ghi thành công nợ bảo hiểm đã được chấp nhận |
| Tạm thu của người bệnh theo một giao dịch được chấp thuận riêng | 100.000 đồng | Chỉ ghi nhận khi có bằng chứng thu thành công |

Nếu khoản tạm thu 100.000 đồng đã được ghi nhận, gửi lại xác nhận lịch không tạo khoản tạm thu thứ hai. Trong giả định phân bổ không đổi, phần người bệnh còn dự kiến thanh toán là `200.000 - 100.000 = 100.000 đồng`; phần bảo hiểm vẫn đang chờ xác minh. Không cộng tiền tạm thu vào tổng dự toán để biến tổng thành 600.000 đồng.

Một giao dịch thu tiền chưa rõ kết quả phải được đối soát ở quy trình thu tiền, không dùng mã ý định đặt lịch mới để thu lại. Lịch đã có cũng không chứng minh tiền đã thu; tiền đã thu không chứng minh lịch đã được tạo. Nếu phải hủy lịch đã có tạm thu, liên kết sang quy trình hủy và hoàn tiền có thẩm quyền, không xóa chứng từ hoặc bù trừ bằng cách tạo lịch giả.

### 8.5. Hồ sơ đầu ra và tiêu chí chấp nhận

Hồ sơ mẫu sau là sản phẩm phân tích cho nhánh thành công ở 8.2 và nhánh tạm thu đã thành công ở 8.4. Các nhánh ngoại lệ ở 8.3 được kiểm tra riêng, không cộng dồn vào số liệu này.

| Đầu ra cần đối chiếu | Giá trị cuối của nhánh mẫu | Quy tắc liên quan |
|---|---|---|
| Liên kết ý định | Một bản ghi `YD-701`, nội dung `NB-701 / CS-A / DV-A / S-0900 / DG-03`, kết quả tạo `LH-701` | XL-01, XL-02, XL-04 |
| Dấu vết các lần gửi | `GUI-01`, `GUI-02`, `GUI-03` cùng liên kết `YD-701`; ghi kênh và người thao tác từng lần trong phạm vi quyền | XL-01, XL-03, XL-08 |
| Lịch và nguồn lực | Một `LH-701` đã xác nhận; `S-0900` chiếm một suất, còn 0 suất | XL-05, XL-06 |
| Phản hồi khi tra lại | Người còn quyền đọc thấy kết quả tạo `LH-701` và trạng thái hiện tại; không có mã lịch thứ hai | XL-07, XL-08, XL-09 |
| Dự toán | Tổng 500.000 đồng = người bệnh dự kiến 200.000 + bảo hiểm dự kiến 300.000; bảo hiểm vẫn chờ xác minh | XL-12 và quy trình dự toán riêng |
| Chứng cứ thu | Một giao dịch tạm thu 100.000 đồng đã thành công; người bệnh còn dự kiến trả 100.000 đồng; không có giao dịch thu mới do gửi lại lịch | XL-12 và quy trình thu tiền riêng |

Bộ tiêu chí chấp nhận dùng khi kiểm chứng nghiệp vụ trên bộ dữ liệu giả lập:

| Mã | Given: điều kiện đầu | When: sự kiện | Then: kết quả và bằng chứng phải có |
|---|---|---|---|
| AC-01 | `S-0900` còn một suất; quyền hợp lệ; chưa có `YD-701` | `GUI-01` và `GUI-02` cùng nội dung được gửi sát nhau | Chỉ một nhánh được quyền tạo, tối đa một `LH-701`; cả hai lần gửi truy được về cùng công việc; một suất bị chiếm nếu thành công |
| AC-02 | `LH-701` đã tạo; phản hồi đầu bị mất | Kênh được xác minh tiếp tục `YD-701` bằng `GUI-03` | Kiểm tra quyền hiện tại, trả liên kết kết quả có sẵn nếu được phép; số lịch và số suất chiếm không tăng |
| AC-03 | `YD-701` gắn `NB-701 / S-0900` | Một lần gửi cùng mã đổi sang `NB-702` hoặc `S-1000` | Từ chối nội dung không khớp, giữ nguyên liên kết cũ; không tạo hoặc sửa lịch qua lần gửi này |
| AC-04 | Hai ý định khác nhau đều đủ quyền và đạt điều kiện đặt, nhưng cùng muốn một suất còn lại | Hai ý định được xem xét chấp nhận | Chỉ một ý định nhận suất; bên còn lại không nhận mã lịch hay dữ liệu người bệnh của bên thắng |
| AC-05 | Lịch đã tạo hợp lệ nhưng người đại diện bị thu hồi quyền đọc | Người đại diện gửi lại xác nhận cũ | Không trả dữ liệu lịch; phản hồi trung tính; không tự hủy lịch hoặc đổi kết quả nội bộ thành thất bại |
| AC-06 | `LH-701` đã hủy bằng giao dịch có thẩm quyền | `YD-701` được gửi lại trong cửa sổ cho phép | Không phục hồi lịch, không chiếm lại suất; người còn quyền thấy kết quả tạo trước đây và trạng thái đã hủy |
| AC-07 | Có một chứng cứ tạm thu thành công 100.000 đồng | Nhận lại xác nhận `YD-701` | Không phát sinh khoản thu, chứng từ hoặc nghĩa vụ bảo hiểm mới; đối chiếu tài chính vẫn đúng bảng trên |
| AC-08 | Cửa sổ gửi lại đã hết; kênh chưa biết kết quả | Yêu cầu cũ đến muộn, kể cả khi kho hỗ trợ không còn bản ghi | Không xử lý mã cũ như đặt mới; chuyển tra cứu/đối soát theo quyền và chính sách lưu dấu vết đã phê duyệt |

Mỗi lần nghiệm thu cần ghi điều kiện ban đầu, kết quả quan sát và tham chiếu bằng chứng đã giảm dữ liệu cá nhân. Các trường hợp đổi người bệnh, thu hồi quyền và hủy lịch là những nhánh kiểm chứng độc lập, không phải một chuỗi sửa dữ liệu người bệnh thật.

### 8.6. Vì sao chọn ba điểm thiết kế này?

1. **Liên kết kết quả theo ý định, truy vết từng lần gửi riêng:** giúp tổng đài tìm được công việc cũ mà vẫn giải thích được ba lần gửi đến từ đâu. Dùng mã lần gửi để tạo lịch sẽ phá vỡ kết quả một lịch; dùng số điện thoại để gộp lại không thể chứng minh cùng nhu cầu.
2. **Tách kết quả tạo ban đầu khỏi trạng thái hiện tại và quyền đọc:** lịch từng được tạo là sự kiện cần đối soát, còn hủy lịch và thay quyền là diễn biến về sau. Vì vậy lưu liên kết không đồng nghĩa phát lại nguyên phản hồi cũ hoặc phục hồi lịch đã hủy.
3. **Tách tác động đặt lịch khỏi tác động thu tiền:** một lịch không tự chứng minh tiền đã thu hoặc bảo hiểm đã nhận trách nhiệm. Cơ chế nhận diện giao dịch tài chính riêng giúp đối soát đúng khoản 100.000 đồng mà không biến ba lần xác nhận thành ba lần thu.

## 9. Phản hồi cho người dùng và bàn giao hỗ trợ

Phản hồi cần giúp người dùng biết nên chờ, tra cứu hay xác nhận một nhu cầu mới. Tránh thông báo “Có lỗi, vui lòng đặt lại” khi chưa biết lịch đã được tạo chưa.

| Kết quả thực tế | Thông điệp minh họa cho người đủ quyền | Việc hệ thống không được làm |
|---|---|---|
| Cùng ý định còn đang xử lý | “Yêu cầu đang được xử lý. Bạn chưa cần xác nhận thêm.” | Mở thêm công việc tạo lịch |
| Ý định đã tạo lịch | “Lịch LH-701 đã được ghi nhận. Xem trạng thái hiện tại bên dưới.” | Tạo mã lịch thứ hai vì lần gửi mới |
| Ý định bị từ chối do hết suất | “Yêu cầu này chưa tạo lịch vì suất không còn trống. Bạn có thể chọn đề nghị khác.” | Tự chuyển suất hoặc tự đặt lịch khác |
| Chưa rõ kết quả, đã chuyển đối soát | “Chưa xác định được kết quả. Yêu cầu đang được kiểm tra theo mã theo dõi của bạn.” | Khẳng định thất bại hoặc hứa chắc đã có lịch |
| Nội dung không khớp ý định | “Thông tin đã thay đổi so với lần xác nhận. Vui lòng kiểm tra lại.” | Ghi đè thông tin đã xác nhận |
| Không đủ quyền xem | “Không thể hiển thị thông tin với quyền hiện tại.” | Tiết lộ mã lịch và người bệnh trong thông báo lỗi |

Nhật ký nội bộ nên giúp người được phân quyền trả lời: ý định nào, có bao nhiêu lần gửi, kênh nào tiếp nhận, ai thao tác, kết quả tạo lịch là gì, suất nào đang bị chiếm và có công việc tài chính liên quan nào cần đối soát. Không dùng ảnh chụp màn hình từ người gọi làm bằng chứng duy nhất để hủy, tạo lại hoặc hoàn tiền.

Thông báo cũng có vòng đời riêng. Một lịch đã được tạo nhưng thông báo chưa gửi cần được xử lý lại ở công việc thông báo. Nếu người dùng yêu cầu gửi lại thông tin, đó là một yêu cầu giao tiếp có quyền và giới hạn riêng; không phải xác nhận lại việc tạo lịch. Đối với kênh gửi ngoài hệ thống, cần phân biệt “đã yêu cầu gửi”, “nhà cung cấp đã tiếp nhận” và “đã có bằng chứng phát tới nơi”; không hứa bảo đảm chỉ một lần hiển thị chỉ từ cơ chế chống lặp đặt lịch.

## 10. Thời hạn, yêu cầu đến muộn và trách nhiệm vận hành

BA cần chốt riêng ba loại thời hạn, không lấy một mốc dùng cho tất cả:

1. **Thời gian chờ của màn hình:** quá mốc này thì báo chậm, không kết luận công việc thất bại.
2. **Thời gian xử lý/giữ chỗ:** quá mốc thì có quy trình kiểm tra, kết thúc hoặc chuyển đối soát; không giữ suất không có căn cứ.
3. **Cửa sổ cho phép gửi lại và lưu liên kết ý định:** đủ để nhận diện các lần đến muộn theo hợp đồng nghiệp vụ đã công bố.

Mô hình đề xuất không tái sử dụng mã ý định đã kết thúc cho nhu cầu khác. Khi cửa sổ gửi lại hết hạn, yêu cầu dùng mã cũ được từ chối xử lý tạo mới và chuyển sang tra cứu/đối soát phù hợp. Nếu dữ liệu hỗ trợ đã được rút gọn hoặc xóa theo chính sách, hệ thống không được diễn giải việc “không tìm thấy trong bộ nhớ chống lặp” thành bằng chứng chưa từng tạo lịch.

Cơ sở cần phê duyệt cách nhận diện yêu cầu đã hết hạn, thời gian giữ dấu vết tối thiểu, nơi tra cứu lịch có thẩm quyền và khi nào đủ điều kiện lập một ý định mới. Chính sách lưu trữ phải cân bằng khả năng đối soát với việc giảm dữ liệu cá nhân không cần thiết; không mặc định lưu toàn bộ phản hồi vô thời hạn.

| Vai trò | Trách nhiệm cần làm rõ |
|---|---|
| Đơn vị quản lý đặt lịch | Phê duyệt thế nào là cùng ý định, đặt thêm, đổi lịch và lịch trùng |
| Quầy/tổng đài | Xác minh người liên hệ, tiếp tục đúng ngữ cảnh, không tạo lại khi chưa rõ kết quả |
| Đơn vị quản lý nguồn lực | Xác nhận sức chứa, chính sách giữ chỗ và giải phóng suất |
| Đơn vị quản lý quyền | Xác định quyền tự đặt, đặt thay, đọc lại, sửa và hủy |
| Bộ phận tài chính | Đối soát tạm thu, chứng từ và hoàn tiền theo giao dịch riêng |
| Nhóm vận hành hệ thống | Theo dõi ý định quá hạn, xử lý bất nhất, ghi nhận kết luận và nguyên nhân |

## 11. Bằng chứng cần dùng khi nghiệm thu nghiệp vụ

Không chỉ kiểm tra rằng màn hình hiện một dòng lịch. Cần đối chiếu các bản ghi và tác động thực tế trên dữ liệu giả lập:

- Gửi đồng thời nhiều lần cùng ý định, nội dung không đổi: tối đa một lịch mới và một lần chiếm suất; các lần gửi đều truy về cùng kết quả hoặc cùng việc đang xử lý.
- Mô phỏng mất phản hồi sau khi đã tạo lịch: tra lại trả đúng mã lịch theo quyền hiện tại, không tạo lại.
- Gửi cùng mã ý định nhưng khác hồ sơ hoặc suất: không ghi đè lịch cũ, không tạo mới dưới mã cũ.
- Hai ý định khác nhau đặt suất sức chứa một: chỉ một ý định được chấp nhận, bên còn lại không được xem dữ liệu của bên thắng.
- Tiếp tục cùng ý định giữa ứng dụng và tổng đài: có bằng chứng liên kết được kiểm soát và quyền của từng người thao tác.
- Dùng hai ý định mới có nội dung giống nhau: áp dụng quy tắc lịch trùng, không bỏ qua chỉ vì mã ý định khác nhau và không gộp tự động chỉ vì nội dung giống nhau.
- Thu hồi quyền trước khi chấp nhận hoặc trước khi đọc lại: lần lượt không tạo trái quyền hoặc không trả dữ liệu đã bị hạn chế; không tự hủy lịch đã được tạo hợp lệ.
- Gửi lại xác nhận sau khi lịch đã hủy: không hồi sinh lịch, không chiếm lại suất và không phát sinh tạm thu.
- Gián đoạn giữa các bước ghi nhận: được phát hiện và đối soát; không để lịch mồ côi liên kết hoặc suất bị giữ không xác định chủ.
- Hết hạn gửi lại: không tự chạy lại yêu cầu cũ như một nhu cầu mới.

Các kiểm tra trên là mô hình phòng ngừa lỗi và kiểm chứng vận hành trên dữ liệu giả lập. Bài không mô tả cách khai thác hệ thống thật. Bộ hồ sơ BA cần kết nối được quy tắc, trạng thái, nội dung phản hồi, quyền, người chịu trách nhiệm và bằng chứng nghiệm thu, thay vì chỉ ghi một yêu cầu chung chung “chống double-click”.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ khóa nút Xác nhận trên màn hình | Mất phản hồi hoặc đổi kênh vẫn có thể dẫn tới yêu cầu lặp và hai lịch | Giữ khóa nút như hỗ trợ; nghiệm thu thêm nhận diện cùng ý định ở nguồn xử lý và liên kết một kết quả |
| Sinh mã ý định mới sau mỗi lần bấm | Ba lần bấm bị coi là ba nhu cầu; kiểm tra chống gửi lặp không còn tác dụng nhận diện trực tiếp | Giữ mã ý định khi gửi lại cùng xác nhận; chỉ lập mã mới sau khi người dùng xác nhận nhu cầu mới, rồi kiểm tra lịch trùng |
| Gộp mọi nội dung giống nhau thành cùng ý định | Chặn nhầm nhu cầu đặt thêm hợp lệ hoặc bỏ qua khác biệt quyền/người bệnh | Phân biệt ý định với nội dung; nội dung giống nhưng mã mới vẫn qua kiểm tra suất và quy tắc đặt thêm |
| Hết thời gian chờ là báo thất bại và tạo lịch thay thế | Lịch cũ có thể đã tạo; cơ sở bị chiếm suất hoặc tạm thu hai lần | Giữ trạng thái chưa rõ kết quả, tra nguồn đặt lịch có thẩm quyền và giao người đối soát; không tạo lại chỉ từ lỗi màn hình |
| Trả nguyên phản hồi cũ vì mã ý định khớp | Người đại diện có thể đã mất quyền; phản hồi cũng có thể che việc lịch đã hủy | Kiểm tra quyền đọc từng lần và dựng phần hiển thị từ trạng thái hiện tại; từ chối trung tính khi không đủ quyền |
| Không thấy mã trong kho hỗ trợ sau hết hạn nên tạo mới | Xóa dữ liệu chống lặp không xóa sự kiện đặt lịch đã xảy ra; yêu cầu đến muộn có thể làm lịch sống lại | Quy định mã hết hạn không được chạy tạo mới, tra nguồn lịch và dấu vết tối thiểu theo chính sách được phê duyệt |
| Mỗi phản hồi đặt lịch kích hoạt lại thu tiền hoặc ghi nợ bảo hiểm | Lẫn lịch, dự toán, chứng cứ thu và quyền lợi đã xác minh; phát sinh khoản tài chính sai | Liên kết giao dịch thu có nhận diện riêng; chỉ ghi nhận bằng chứng thu thành công một lần; giữ phần bảo hiểm dự kiến tách khỏi khoản đã được chấp nhận |

## Bài thực hành

Năm bài dưới đây độc lập. Chỉ dùng dữ liệu giả lập và kiểm chứng kết quả nghiệp vụ; không thao tác trên hệ thống hay hồ sơ người bệnh thật. Mỗi bài chỉ giả định quyền hợp lệ khi đề nêu rõ.

### Bài 1. Đếm đúng tác động

**Đầu vào:** `CS-B` có suất `S-81`, sức chứa hai lịch, ban đầu chưa ai chiếm suất. `NB-81` đủ quyền tự đặt và đọc. Bốn lần gửi `G81-1` đến `G81-4` cùng ý định `YD-81`, cùng người bệnh, dịch vụ, suất và phiên bản xác nhận. Lần đầu đã tạo `LH-81`; phản hồi mất một lần; các lần sau nằm trong cửa sổ gửi lại. Không có thu tiền hay giao dịch khác.

**Yêu cầu đầu ra:** Lập một dòng đối chiếu gồm số lần gửi, số ý định, số lịch mới, số suất bị chiếm, số suất còn và số giao dịch thu. Nêu hai bằng chứng cần xem ngoài màn hình để chấp nhận kết quả.

### Bài 2. Gửi lại, đổi nội dung và nhu cầu mới

**Đầu vào:** `NB-82` có `LH-82` đã xác nhận từ `YD-82`, gắn `CS-B / DV-B / S-82A / DG-82`; suất `S-82A` lúc 08:00 còn 0 suất. Suất `S-82B` lúc 10:00 cùng ngày còn một suất, không chồng lấn; chính sách giả lập cho phép một lịch khác ở suất này nếu được xác nhận mới. Người bệnh đủ quyền. Xử lý theo thứ tự:

1. Gửi lại `YD-82` với nội dung ban đầu.
2. Gửi `YD-82` nhưng thay suất thành `S-82B`.
3. Xác nhận ý định mới `YD-82C` cho `S-82A`, các trường khác không đổi.
4. Xác nhận ý định mới `YD-82D` cho `S-82B`, các trường khác không đổi; các kiểm tra nghiệp vụ đều đạt.

**Yêu cầu đầu ra:** Lập bảng bốn dòng, ghi loại yêu cầu, hành vi và số lịch mới do từng dòng tạo. Kết luận số lịch đang tồn tại của `NB-82`; không dùng việc tạo lịch mới để ngầm đổi/hủy lịch cũ.

### Bài 3. Quyền thay đổi và lịch đã hủy

**Đầu vào:** `DD-83` đã được phép đặt thay và tạo hợp lệ `LH-83` cho `NB-83` qua `YD-83`. Sau đó quyền đọc lịch của `DD-83` bị thu hồi. Người đại diện gửi lại `YD-83`; tiếp theo nhân viên có thẩm quyền hủy `LH-83` bằng giao dịch riêng; sau hủy, `DD-83` và chính `NB-83` lần lượt tra lại `YD-83`. Người bệnh vẫn đủ quyền xem; không có tiền thu. Mọi lần gửi đều trong cửa sổ cho phép và cùng nội dung ban đầu.

**Yêu cầu đầu ra:** Viết phản hồi được phép cho ba lần tra/gửi lại và trạng thái nội bộ tương ứng. Nêu lịch hoặc suất có được tạo/chiếm lại không, và người chịu trách nhiệm đối soát khi có bất nhất.

### Bài 4. Đối chiếu khoản tạm thu khi xác nhận lặp

**Đầu vào:** Một ý định đã tạo một lịch hợp lệ. Dự toán riêng là 800.000 đồng, gồm người bệnh dự kiến chịu 300.000 và bảo hiểm dự kiến chịu 500.000, phần bảo hiểm còn chờ xác minh. Một giao dịch tạm thu người bệnh 150.000 đồng có bằng chứng thành công. Sau đó có hai lần gửi lại cùng ý định đặt lịch; không có dịch vụ mới, thu hay hoàn tiền nào khác và dự toán không đổi.

**Yêu cầu đầu ra:** Lập bảng tổng dự kiến, phần dự kiến của từng bên, tiền đã thu, người bệnh còn dự kiến trả và số giao dịch thu thành công. Nêu vì sao không ghi 500.000 đồng thành khoản bảo hiểm đã chấp nhận và cách xử lý nếu bằng chứng thu chỉ là “chưa rõ kết quả”.

### Bài 5. Thiết kế bàn giao đối soát suất cuối

**Đầu vào:** `S-85` có sức chứa một, ban đầu trống. Hai ý định độc lập `YD-85A` của `NB-85A` và `YD-85B` của `NB-85B` cùng muốn suất này, không có giao dịch tiền. Mỗi người đủ quyền cho hồ sơ của mình. Màn hình của cả hai chưa nhận kết quả; nguồn đặt lịch chưa được kiểm chứng. Đơn vị giả lập giao quầy ca trực kiểm tra lại trong 15 phút kể từ khi chuyển đối soát và báo trưởng ca nếu vẫn chưa kết luận. Khi kiểm tra, nguồn có thẩm quyền xác nhận `LH-85A` đã tạo, chiếm suất và liên kết đúng `YD-85A`; `YD-85B` chưa tạo lịch, chưa có giữ chỗ hay xử lý dở dang và không thể được nhận suất. Một lần gửi lại `YD-85A` khác đến sau cửa sổ cho phép.

**Yêu cầu đầu ra:** Viết bảng trước/sau đối soát cho từng ý định, gồm kết luận, phản hồi theo quyền, chủ trì và mốc bàn giao. Viết ba tiêu chí Given–When–Then cho: chưa rõ kết quả; kết luận về suất cuối; yêu cầu cũ đến muộn. Không hứa cho `NB-85B` một suất khác khi người này chưa xác nhận.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Kết quả là **4 lần gửi / 1 ý định / 1 lịch mới / 1 suất chiếm / 1 suất còn / 0 giao dịch thu**. Cần đối chiếu (1) bốn dấu vết gửi cùng liên kết `YD-81` và một kết quả `LH-81`; (2) lịch có thẩm quyền và trạng thái sức chứa của `S-81`. Một dòng hiển thị không loại trừ khả năng có lịch thừa ở nơi khác, còn mất phản hồi không làm mất lịch đã tạo.

**Bài 2.**

| Dòng | Phân loại và hành vi | Lịch mới từ dòng này |
|---|---|---:|
| 1 | Gửi lại cùng ý định, kiểm tra quyền và trả liên kết `LH-82` với trạng thái hiện tại | 0 |
| 2 | Cùng mã nhưng nội dung thay đổi, báo không khớp; không sửa suất của `LH-82` | 0 |
| 3 | Ý định mới, phải kiểm tra sức chứa/lịch trùng; từ chối vì `S-82A` đã hết suất | 0 |
| 4 | Ý định mới được xác nhận riêng, không chồng lấn, đủ suất và đủ quyền nên tạo một lịch gắn `YD-82D` | 1 |

Cuối cùng có **hai lịch** của `NB-82`: lịch cũ `LH-82` và lịch mới từ dòng 4. Mã mới chỉ phân biệt ý định, không bảo đảm được nhận suất; đổi suất trong mã cũ không phải giao dịch đổi lịch hợp lệ.

**Bài 3.**

| Lần kiểm tra | Phản hồi được phép | Kết quả nội bộ |
|---|---|---|
| `DD-83` gửi lại sau khi mất quyền, trước hủy | “Không thể hiển thị thông tin với quyền hiện tại.” Không kèm mã lịch hay người bệnh | Ý định đã tạo lịch hợp lệ; lịch vẫn xác nhận |
| `DD-83` tra sau hủy | Cùng phản hồi trung tính; không tiết lộ việc hủy | Giữ liên kết sự kiện tạo, trạng thái lịch hiện tại đã hủy |
| `NB-83` tra sau hủy | Được biết `YD-83` từng tạo `LH-83`, hiện đã hủy | Không thay đổi trạng thái hoặc tạo lịch mới |

Không lần nào tạo lịch hay chiếm lại suất. Việc giải phóng suất do giao dịch hủy xử lý theo chính sách, không do gửi lại. Nếu phát hiện bất nhất, đơn vị quản lý đặt lịch/quầy được phân quyền phối hợp nhóm vận hành kiểm tra nguồn có thẩm quyền; không giao cho người đại diện đã mất quyền đọc. Cách này giữ sự thật nghiệp vụ mà không trả dữ liệu theo quyền cũ.

**Bài 4.**

| Khoản cần đối chiếu | Giá trị |
|---|---:|
| Tổng dự kiến | 800.000 đồng |
| Người bệnh dự kiến chịu | 300.000 đồng |
| Bảo hiểm dự kiến chịu, chưa xác minh | 500.000 đồng |
| Tạm thu đã có bằng chứng thành công | 150.000 đồng |
| Người bệnh còn dự kiến trả | 150.000 đồng |
| Số giao dịch thu thành công | 1 |

Phần dự kiến của hai bên cộng thành 800.000 đồng; tạm thu là một phần đã nhận thuộc phần người bệnh dự kiến, không cộng thêm vào tổng. Chưa có xác minh/chấp nhận nên không chuyển 500.000 đồng thành công nợ bảo hiểm đã xác nhận. Nếu thu chưa rõ kết quả, không khẳng định đã thu 150.000 đồng và cũng không thu lại ngay: bộ phận tài chính phải đối soát cùng giao dịch; khoản còn cần trả chưa được kết luận như nhánh đã thu thành công.

**Bài 5.**

| Thời điểm và ý định | Kết luận/phản hồi cho đúng người bệnh | Chủ trì và bàn giao |
|---|---|---|
| Trước kiểm chứng, `YD-85A` | Chưa rõ kết quả; thông báo đang kiểm tra cùng mã theo dõi, không hứa thất bại hay đã có suất | Quầy ca trực nhận việc và kiểm tra trong 15 phút từ lúc chuyển đối soát; báo trưởng ca nếu chưa kết luận |
| Trước kiểm chứng, `YD-85B` | Cũng chưa được kết luận; không tạo thay thế để thử lại | Cùng đầu mối và mốc theo chính sách giả lập, nhưng hồ sơ theo dõi riêng từng ý định |
| Sau kiểm chứng, `YD-85A` | Đã tạo `LH-85A`, đang chiếm một suất; người có quyền đọc nhận trạng thái hiện tại | Quầy ghi bằng chứng nguồn và kết luận; nhóm vận hành tham gia nếu cần sửa bất nhất |
| Sau kiểm chứng, `YD-85B` | Không tạo lịch do không còn suất; không tiết lộ mã lịch/người bệnh của bên A | Quầy ghi lý do từ chối đã xác định, không tự chuyển suất; người bệnh chọn đề nghị khác nếu muốn |

Ba tiêu chí mẫu:

1. **Given** chưa có kết luận từ nguồn có thẩm quyền, **When** màn hình hết chờ, **Then** tiếp tục cùng ý định, không tạo lịch/thu tiền thay thế; ghi đầu mối quầy ca trực và mốc kiểm tra lại 15 phút cùng đường báo trưởng ca.
2. **Given** đã đối soát thấy một `LH-85A` chiếm suất cuối và `YD-85B` không có tác động dở dang, **When** kết luận hai việc, **Then** A nhận kết quả của mình theo quyền, B nhận từ chối hết suất; tổng số lịch cho suất là một và số suất còn bằng không.
3. **Given** cửa sổ gửi lại của `YD-85A` đã hết, **When** lần gửi cũ đến muộn, **Then** không chạy tạo mới; dùng luồng tra cứu/đối soát theo quyền và thời hạn lưu dấu vết được phê duyệt. Không kết luận thất bại chỉ vì kho hỗ trợ không còn dữ liệu.

Đầu ra giữ riêng hai ý định vì chúng là hai nhu cầu của hai người, nhưng kiểm chứng chung sức chứa để không nhận quá suất. Mốc 15 phút chỉ là chính sách của bài tập, không phải cam kết mặc định của mọi cơ sở.

</details>

## Câu hỏi tự kiểm tra

1. “Một ý định tạo tối đa một lịch” có bảo đảm ý định đó chắc chắn sẽ tạo được lịch không? Vì sao?
2. Vì sao trùng người bệnh, dịch vụ và suất vẫn chưa đủ chứng minh hai yêu cầu thuộc cùng một ý định?
3. Nếu chống gửi lặp đã đúng, tại sao vẫn cần kiểm soát sức chứa cho hai ý định khác nhau?
4. Khi tra lại, tại sao cần cả kết quả tạo ban đầu, trạng thái lịch hiện tại và quyền đọc hiện tại?
5. Biết mã ý định và thấy lịch đã xác nhận có đủ căn cứ để kết luận đã thu tiền hoặc bảo hiểm đã nhận chi trả không?
6. Khi hết cửa sổ gửi lại và không còn dữ liệu trong kho hỗ trợ, tại sao không được mặc định lịch chưa từng được tạo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** “Tối đa một” giới hạn tác động lặp; hết suất, không đủ quyền hoặc từ chối hợp lệ có thể dẫn tới không lịch nào. Trường hợp chưa rõ kết quả cần đối soát, không tự nhận là thành công hay thất bại.
2. **Nội dung giống không thể hiện đầy đủ ý định.** Có thể là nhu cầu đặt thêm hoặc đặt nhầm qua một xác nhận mới. Phải dùng ngữ cảnh ý định được liên kết có kiểm soát, rồi áp dụng chính sách lịch trùng cho nhu cầu mới.
3. **Mỗi ý định có thể đúng một lịch nhưng hai lịch vẫn vượt một suất.** Chống gửi lặp bảo vệ trong từng ý định; sức chứa bảo vệ nguồn lực chung tại điểm chấp nhận.
4. **Ba yếu tố trả lời ba câu khác nhau:** đã tạo lịch nào, lịch đó hiện thế nào và người hỏi được xem gì. Chỉ phát lại dữ liệu cũ có thể chỉ dẫn tới một lịch đã hủy hoặc tiết lộ cho người đã mất quyền.
5. **Không.** Mã ý định là liên kết công việc đặt lịch; chứng cứ thu và chấp nhận trách nhiệm bảo hiểm thuộc quy trình riêng. Dự toán hay trạng thái lịch không thay thế những chứng cứ đó.
6. **Vòng đời dữ liệu hỗ trợ khác với sự kiện nghiệp vụ.** Lịch có thể vẫn tồn tại hoặc đã hủy trong nguồn có thẩm quyền dù kho chống lặp đã rút gọn; xử lý mã cũ như mới có thể tạo thêm hoặc hồi sinh lịch.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi người bệnh, thời điểm và số tiền kiểm chứng đều giả lập; không đưa ra hướng dẫn chẩn đoán, điều trị hoặc khai thác hệ thống thật.
- [ ] Tách được hồ sơ người bệnh, ý định, lần gửi, lịch, lượt tiếp nhận, chỉ định, kết quả và giao dịch thu; không tự tạo đối tượng khác khi gửi lại lịch.
- [ ] Ghi rõ phạm vi nhận diện ý định, các trường nội dung cần khớp và cơ chế liên kết ứng dụng–tổng đài được kiểm soát.
- [ ] Đối chiếu nhiều lần gửi cùng ý định về một kết quả/công việc; không xuất hiện lịch hoặc tác động chiếm suất thứ hai từ gửi lại.
- [ ] Kiểm chứng hai ý định khác nhau tranh suất cuối: tổng lịch được nhận không vượt sức chứa và không trả dữ liệu chéo người bệnh.
- [ ] Kiểm chứng cùng mã nhưng đổi nội dung bị chặn; nhu cầu mới vẫn qua quy tắc lịch trùng, quyền và sức chứa.
- [ ] Kiểm tra quyền tại điểm chấp nhận và từng lần trả dữ liệu; người mất quyền không nhận phản hồi đã lưu từ trước.
- [ ] Chỉ định nguồn đối soát, người phụ trách, mốc kiểm tra lại và đường bàn giao khi kết quả chưa rõ; không tạo thay thế chỉ từ lỗi màn hình.
- [ ] Kiểm chứng lịch đã hủy và mã hết cửa sổ gửi lại không được phục hồi/chạy mới; phân biệt kết quả tạo ban đầu với trạng thái hiện tại.
- [ ] Đối chiếu tiền dự kiến từng bên, chứng cứ tạm thu và hoàn tiền riêng; gửi lại lịch không tạo thu tiền, chứng từ hoặc công nợ bảo hiểm mới.

## Tài liệu tham khảo

- [HL7 FHIR R4: Appointment, Detailed Descriptions](https://hl7.org/fhir/R4/appointment-definitions.html): đối chiếu khái niệm lịch hẹn, định danh nghiệp vụ và trạng thái lịch. Bài chọn rõ phiên bản R4 để tránh trộn thuật ngữ giữa các phiên bản.
- [AWS Builders’ Library: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham khảo nguyên tắc nhận diện ý định và hành vi gửi lại. Đây không phải chính sách đặt lịch hay quy định tài chính y tế.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tham khảo nguyên tắc kiểm tra quyền trên từng yêu cầu và đối tượng. Ma trận quyền cụ thể phải được cơ sở phê duyệt theo nghiệp vụ áp dụng.

Các trạng thái xử lý ý định, mã quy tắc XL, dữ liệu xuyên suốt và phân công trách nhiệm trong bài là mô hình BA được đề xuất cho tình huống giả lập, không phải yêu cầu mặc định của các tài liệu tham chiếu.
