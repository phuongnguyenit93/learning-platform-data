# Chuyển phòng trong cùng lượt khám và bàn giao công việc còn chờ

> **Trọng tâm bài học:** phân tích một lần chuyển phòng phải làm rõ hai việc độc lập: cập nhật nơi phục vụ trong lượt khám và xác nhận trách nhiệm đối với từng công việc còn chờ. **Nguyên tắc cốt lõi:** chủ hiện tại chỉ được thay bằng chủ mới khi có xác nhận hợp lệ về đúng phạm vi, quyền hạn và phiên bản; “đã gửi”, “đã đến phòng” và “đã nhận trách nhiệm” là ba sự kiện khác nhau.

## Mục tiêu học tập

1. Phân biệt ít nhất bảy đối tượng dữ liệu liên quan đến chuyển phòng và chỉ ra đối tượng nào giữ nguyên mã trong tình huống cùng lượt.
2. Lập danh sách bàn giao có chủ trách nhiệm hiện tại, bên được đề nghị nhận, phạm vi, hạn xử lý và phiên bản cho từng việc.
3. Mô tả luồng nhận toàn bộ, nhận một phần, từ chối, hết hạn và thay đổi dữ liệu trong lúc chờ xác nhận mà không tạo việc vô chủ.
4. Kiểm chứng việc đổi phòng không tự sinh lịch hẹn, chỉ định, kết quả hoặc khoản thu mới; đối chiếu được khoản người bệnh và bên bảo hiểm dự kiến chịu trong ví dụ.
5. Xác định dữ liệu tối thiểu từng vai trò được xem và bằng chứng cần lưu để truy lại lần bàn giao.

## 1. Phạm vi của bài học

Trong vận hành cơ sở y tế, một người bệnh có thể được điều phối từ phòng A sang phòng B khi lượt khám vẫn đang mở. Nếu hệ thống chỉ thay tên phòng trên màn hình, các việc còn chờ dễ bị bỏ sót: ai theo dõi kết quả chưa có, ai xử lý khoản hoàn tiền, ai xác minh một mục hàng đợi bị lặp và ai nhận thông báo khi tài liệu đã được điều chỉnh?

Bài học thuộc phân tích nghiệp vụ vận hành y tế, không lặp lại phương pháp BA cơ bản. Mọi mã, thời điểm, giá tiền, phân công và thời hạn dưới đây đều là **giả lập để học tập**. Quy tắc trạng thái là đề xuất cho tình huống, không phải quy định chung cho mọi cơ sở.

Quyết định chuyên môn cho phép chuyển từ A sang B được coi là **đầu vào đã được người có thẩm quyền cung cấp**. Bài không hướng dẫn chọn phòng, đánh giá tình trạng người bệnh, chẩn đoán, điều trị, chăm sóc hoặc xử trí khi có thay đổi sức khỏe. Khi đầu vào chuyên môn thiếu, không rõ hoặc hết hiệu lực, hệ thống tạo việc làm rõ cho đúng người có thẩm quyền theo quy trình của cơ sở; phần mềm không tự suy ra quyết định thay thế.

## 2. Những đối tượng phải tách biệt

| Đối tượng | Vai trò trong lần chuyển phòng | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Xác định đúng chủ thể bằng mã định danh được cơ sở quản lý | Cùng tên không đủ để gộp hai hồ sơ |
| Lịch hẹn | Kế hoạch thời gian trước hoặc cho một hoạt động đã đặt | Chuyển phòng không tự tạo lịch hẹn thứ hai |
| Lượt khám | Ngữ cảnh vận hành đang được phục vụ | Đổi phòng không mặc nhiên kết thúc lượt cũ rồi mở lượt mới |
| Lịch sử vị trí phục vụ | Ghi phòng đi, phòng đến, thời gian hiệu lực và nguồn cập nhật | Phòng dự kiến chưa phải phòng đã xác nhận đến |
| Chỉ định/yêu cầu dịch vụ | Đối tượng nghiệp vụ do người có thẩm quyền tạo | Việc “theo dõi kết quả” không phải chỉ định mới |
| Kết quả/tài liệu trả về | Nội dung đầu ra có mã, trạng thái và phiên bản riêng | Bên nhận xác nhận đã nhận tài liệu không có nghĩa đã phê duyệt chuyên môn |
| Công việc vận hành | Việc cần làm như theo dõi trạng thái, chuyển thông báo hoặc đối chiếu hoàn tiền | Hoàn tất chuyển phòng không làm mọi việc con tự hoàn tất |
| Phiếu bàn giao | Tập hợp phạm vi được đề nghị, phản hồi từng việc và ngoại lệ | Một dấu “đã nhận” chung không thay được các xác nhận theo phạm vi |
| Giao dịch tài chính | Khoản thu, công nợ, điều chỉnh và hoàn tiền có liên kết nguồn | Đổi nơi phục vụ không đổi người trả, tạo phí hay xóa công nợ |

Trong tình huống bài này, chính sách giả lập của cơ sở quy định **giữ nguyên mã hồ sơ và mã lượt khám**, bổ sung lịch sử vị trí và phiếu bàn giao. Đây là lựa chọn mô hình cho tình huống cùng lượt, không phải khẳng định mọi hệ thống đều tổ chức lượt như nhau. HL7 FHIR R4 mô tả người bệnh có thể thay đổi địa điểm trong một Encounter, đồng thời phân biệt Encounter với Appointment; cách gom/tách Encounter phụ thuộc bối cảnh triển khai. [Tham khảo Encounter của HL7 FHIR R4](https://hl7.org/fhir/R4/encounter.html).

### Ba lớp trạng thái độc lập

- **Lượt khám:** còn mở hay đã kết thúc theo quy trình lượt khám.
- **Chuyển vị trí:** mới đề nghị, bên đến đã chấp nhận tiếp nhận theo phạm vi, hoặc đã ghi nhận đến phòng.
- **Công việc:** chưa làm, đang làm, đang chờ phụ thuộc, hoàn tất hoặc hủy có lý do.

Một phiếu bàn giao có thể chốt với ngoại lệ được giữ lại, trong khi công việc tài chính vẫn đang chờ. Ngược lại, đóng một công việc điều phối không đủ bằng chứng để ghi nhận người bệnh đã tới phòng B.

## 3. Quy tắc trách nhiệm khi công việc chưa xong

### 3.1. Chủ hiện tại khác bên được đề nghị nhận

Mỗi công việc mở phải có một **đơn vị hoặc vai trò chịu trách nhiệm chính** theo quy định cơ sở. Khi cần, đơn vị đó phân công tiếp cho một cá nhân đang trực; cần có phương án thay thế khi người đó hết ca. Một việc có thể có nhiều người phối hợp, nhưng hệ thống phải xác định được đầu mối phải trả lời về tiến độ.

Trong mô hình của bài, đề nghị bàn giao **không xóa chủ hiện tại**. Chủ mới chỉ có hiệu lực khi:

1. Bên nhận có quyền nhận đúng loại việc.
2. Phạm vi, tài liệu và phiên bản liên quan đã được kiểm tra.
3. Bên nhận chấp nhận rõ từng việc hoặc nhóm việc có danh mục xác định.
4. Hệ thống ghi nhận được sự kiện đổi chủ và cung cấp xác nhận cho hai bên.

Trước khi đủ các điều kiện này, chủ cũ vẫn chịu trách nhiệm theo dõi, kể cả khi màn hình phòng hiện tại đã đổi. Với việc do bộ phận thứ ba sở hữu, chẳng hạn phát hành kết quả hay hoàn tiền, việc chuyển phòng không tự chuyển trách nhiệm đó sang A hoặc B.

### 3.2. Phân biệt việc sản xuất đầu ra và việc theo dõi đầu ra

Ví dụ một yêu cầu dịch vụ đang chờ kết quả:

- Bộ phận thực hiện sở hữu công việc **hoàn tất/phát hành đầu ra** trong hệ thống nghiệp vụ của họ.
- Phòng A sở hữu công việc **theo dõi thông báo vận hành của đầu ra trong lượt khám**.
- Phòng B có thể nhận công việc theo dõi này, nhưng không vì thế được sửa hoặc phát hành kết quả.

Hai việc phải có mã và quyền riêng. Nếu chỉ có một ô “đang chờ kết quả”, người dùng khó biết đang chờ ai và ai phải phát hiện việc quá hạn. Cách tách đối tượng công việc khỏi đối tượng yêu cầu cũng phù hợp với định hướng của HL7 FHIR R4 Task: Task theo dõi việc thực thi và có thể tham chiếu đến đối tượng nghiệp vụ liên quan. Các trạng thái nội bộ trong bài không phải ánh xạ trực tiếp, đầy đủ sang bộ mã FHIR. [Tham khảo Task của HL7 FHIR R4](https://hl7.org/fhir/R4/task.html).

### 3.3. Những bất biến cần kiểm chứng

| Mã | Bất biến trong tình huống giả lập |
|---|---|
| R1 | Một lần chuyển phòng trong phạm vi bài giữ nguyên `patient_id` và `encounter_id` |
| R2 | Mỗi công việc mở có một chủ trách nhiệm chính xác định; việc bị từ chối vẫn giữ chủ cũ |
| R3 | Gửi, giao thông báo, mở màn hình và nhận trách nhiệm được ghi nhận khác nhau |
| R4 | Xác nhận chỉ có hiệu lực cho danh mục việc và phiên bản đã được kiểm tra |
| R5 | Không đóng chỉ định, hủy dịch vụ, sửa kết quả hay điều chỉnh tiền chỉ vì chuyển phòng |
| R6 | Gửi lại cùng một yêu cầu không tạo thêm phiếu, việc, lượt hoặc giao dịch tài chính |
| R7 | Việc phát sinh sau thời điểm chốt danh sách phải được đối soát; không biến mất khỏi danh sách theo dõi |
| R8 | Quyền đọc theo nhu cầu thực hiện công việc; biết mã lượt không đồng nghĩa được đọc toàn bộ hồ sơ |

## 4. Phiếu bàn giao cần chứa gì?

### 4.1. Thông tin cấp phiếu

| Nhóm dữ liệu | Nội dung cần mô tả |
|---|---|
| Định danh | Mã phiếu, mã lượt, mã hồ sơ đang có hiệu lực; cơ sở phát hành |
| Phạm vi chuyển | Phòng đi, phòng đến đã được chỉ định trong đầu vào; loại chuyển trong cùng lượt |
| Căn cứ | Tham chiếu quyết định/ủy quyền hợp lệ; người dùng vận hành không tự diễn giải nội dung chuyên môn |
| Mốc thời gian | Lập phiếu, gửi, nhận phản hồi, ghi nhận đến phòng; múi giờ và thời điểm hiệu lực |
| Phiên bản | Phiên bản phiếu, thời điểm chốt danh sách, phiên bản các đối tượng được tham chiếu |
| Trách nhiệm | Người gửi, vai trò có quyền nhận, đầu mối điều phối, chủ xử lý từng ngoại lệ |
| Kết quả xác nhận | Danh mục đã nhận, danh mục chưa nhận, lý do, hạn tiếp tục theo dõi |
| Kiểm soát | Mã yêu cầu chống tạo trùng, mã liên kết sự kiện, dấu vết sửa đổi và truy cập |

### 4.2. Mỗi dòng công việc

Một dòng “còn việc xét nghiệm” quá mơ hồ. Dòng bàn giao tối thiểu cần trả lời:

```text
Mã việc: W-02
Loại việc: Theo dõi thông báo vận hành của yêu cầu SR-41
Trong lượt: ENC-DEMO-13
Trạng thái thực thi: Chờ đầu ra
Chủ hiện tại: Điều phối phòng A
Bên được đề nghị nhận: Điều phối phòng B
Phạm vi nhận: Theo dõi trạng thái, nhận thông báo và chuyển đến vai trò được phép
Không thuộc phạm vi: Sửa nội dung hoặc phê duyệt kết quả chuyên môn
Phụ thuộc: Việc phát hành đầu ra W-01 do bộ phận dịch vụ sở hữu
Hạn rà soát tiếp: 10:00 cùng ngày giả lập
Phiên bản việc: 4
Tài liệu tham chiếu: Theo danh mục liên kết được phép, không đính kèm toàn bộ hồ sơ
Nếu chưa được nhận: Điều phối phòng A tiếp tục theo dõi
```

Hạn 10:00 là mốc điều phối giả lập, không phải thời gian xử trí chuyên môn. Chỉ dùng hạn xử lý do chính sách vận hành hoặc đầu vào có thẩm quyền cung cấp; bài không thiết lập mức ưu tiên dựa trên triệu chứng.

Không nên sao chép nguyên khối hồ sơ vào ghi chú tự do để “đảm bảo đủ”. Nên dùng dữ liệu có cấu trúc và tham chiếu có kiểm soát quyền. Với thông tin cần thiết nhưng bên nhận chưa được cấp quyền, tạo ngoại lệ quyền truy cập có người xử lý; không lách bằng cách chụp ảnh hoặc gửi qua kênh không được phê duyệt.

## 5. Luồng nghiệp vụ chuyển phòng

```mermaid
flowchart TD
    A["Nhận đầu vào chuyển phòng có thẩm quyền"] --> B["Đối chiếu hồ sơ và lượt đang mở"]
    B --> C{"Đúng phạm vi cùng lượt?"}
    C -- Chưa rõ --> D["Tạo ngoại lệ làm rõ; giữ chủ các việc đang mở"]
    C -- Đúng --> E["Chốt danh sách việc và phiên bản tham chiếu"]
    E --> F["Gửi đề nghị nhận theo từng việc"]
    F --> G{"Phản hồi đúng quyền và đúng phiên bản?"}
    G -- Không --> H["Ghi lý do; chủ cũ tiếp tục; điều phối xử lý"]
    H --> E
    G -- Có --> I["Đổi chủ những việc được nhận"]
    I --> J["Liệt kê việc giữ lại hoặc do bộ phận thứ ba sở hữu"]
    J --> K["Chốt phạm vi và ngoại lệ của bàn giao"]
    K --> L["Ghi nhận đến phòng bằng sự kiện riêng khi có xác nhận"]
    L --> M["Đối soát việc mới và cập nhật phát sinh"]
```

Sơ đồ thể hiện kiểm soát dữ liệu và trách nhiệm, không phải hướng dẫn di chuyển hay phục vụ chuyên môn. Thứ tự ghi nhận đến phòng và hoàn tất một số xác nhận có thể khác theo quy trình đã được cơ sở duyệt; hệ thống phải ghi trung thực sự kiện đã xảy ra và làm nổi bật phần bàn giao chưa xong, không sửa lịch sử để tạo cảm giác mọi việc đều đúng thứ tự.

### Bước 1. Kiểm tra phạm vi và nhận diện lượt

Điều phối đối chiếu mã hồ sơ, mã lượt đang mở và đầu vào chuyển phòng. Nếu nhận diện còn nghi ngờ, tạo ngoại lệ theo quy trình xác minh danh tính của cơ sở. Không tự gộp hồ sơ, đổi người bệnh của chỉ định hoặc lấy việc trùng tên làm bằng chứng đủ.

Nếu đầu vào yêu cầu mở lượt mới hoặc chuyển cơ sở, trường hợp đó ra ngoài phạm vi bài. Không cố ép vào thao tác đổi phòng cùng lượt để né quy trình khác.

### Bước 2. Lấy danh sách việc còn chờ

Thu thập cả việc được đề nghị chuyển chủ và việc chỉ được thông báo để phối hợp. Với mỗi việc, lưu chủ hiện tại, phụ thuộc, quyền cần thiết, hạn tiếp tục theo dõi và phiên bản nguồn.

Danh sách phải có thời điểm chốt, ví dụ “dữ liệu đến 09:00”. Từ lúc chốt đến lúc bên nhận xác nhận, vẫn có thể phát sinh kết quả, phản hồi tài chính hoặc yêu cầu mới. Cần cơ chế đối soát phần thay đổi, thay vì cho rằng ảnh chụp lúc gửi luôn là dữ liệu mới nhất.

### Bước 3. Bên nhận xác nhận theo phạm vi

Bên nhận được chọn nhận một số việc, yêu cầu làm rõ hoặc từ chối có lý do. Câu “đã nhận bệnh nhân” không đủ để chuyển toàn bộ trách nhiệm tài chính, xử lý dữ liệu hay phát hành kết quả.

Phản hồi cần gắn với `handoff_id`, phiên bản phiếu, danh sách mã việc, phiên bản việc và các tài liệu trọng yếu đã được xem. Nếu phiên bản liên quan đổi trước khi ghi nhận, hệ thống báo xung đột và yêu cầu xem phần thay đổi. Không tự coi xác nhận cũ là chấp thuận cả nội dung mới.

### Bước 4. Ghi nhận đổi chủ và việc giữ lại

Mỗi việc được nhận có thời điểm đổi chủ hiệu lực, chủ cũ, chủ mới và bằng chứng chấp thuận. Bên gửi không tiếp tục được xem là chủ chính của chính việc đó chỉ vì vẫn theo dõi được thông báo. Các vai trò phối hợp được ghi riêng.

Việc bị từ chối hoặc chưa phản hồi giữ nguyên chủ cũ và có đầu mối điều phối. Việc thuộc bộ phận thứ ba tiếp tục do bộ phận đó sở hữu; phiếu chỉ ghi rõ cơ chế liên hệ/trạng thái để các phòng biết đang chờ ai. Không tạo bản sao cùng một việc trong hai hàng đợi rồi để cả hai bên tưởng bên kia xử lý.

### Bước 5. Cập nhật vị trí và đối soát

Khi có xác nhận thực tế được phép ghi nhận, hệ thống đóng khoảng thời gian vị trí A và mở khoảng B theo chính sách dữ liệu đã duyệt. Giữ lịch sử, không ghi đè chỉ còn “B”. Mốc phòng B đồng ý nhận không bị dùng thay cho mốc người bệnh đã đến.

Sau bàn giao, đối chiếu số việc đầu kỳ, việc mới, việc đã đóng và việc đang mở theo mã. Thông báo mới phải tới đúng chủ hiện tại hoặc chủ ngoại lệ, kể cả khi chủ đó không ở phòng đang phục vụ.

## 6. Trạng thái phiếu và trạng thái việc

### 6.1. Bộ trạng thái phiếu đề xuất

| Trạng thái nội bộ | Ý nghĩa | Trách nhiệm công việc |
|---|---|---|
| Nháp | Danh sách chưa gửi | Các chủ hiện tại giữ nguyên |
| Đã gửi, chờ phản hồi | Có đề nghị nhưng chưa có chấp nhận hợp lệ | Không tự chuyển chủ |
| Đang làm rõ | Có thiếu dữ liệu, thiếu quyền hoặc xung đột phiên bản | Chủ hiện tại tiếp tục; chỉ định rõ người làm rõ |
| Đã chốt phạm vi | Các việc được nhận đã đổi chủ; việc giữ lại có chủ và cách theo dõi rõ | Không hàm ý các việc đã hoàn tất |
| Từ chối | Phạm vi đề nghị không được nhận | Không xóa việc, không tự chọn phòng thay thế |
| Rút đề nghị | Người có quyền rút đề nghị chưa được chốt | Giữ lịch sử; không dùng rút để hoàn tác ngầm việc đã chuyển chủ |

Nếu đã chốt rồi cần chuyển ngược, phải có quy trình bàn giao/điều chỉnh mới với xác nhận phù hợp. Không đổi trạng thái phiếu cũ về “nháp” để xóa dấu vết.

### 6.2. Xác nhận công việc không phải hoàn tất công việc

Một việc đang ở trạng thái “chờ đầu ra” có thể được chuyển từ chủ A sang B mà vẫn giữ nguyên trạng thái thực thi. Giao diện nên hiển thị tối thiểu hai cột: **trạng thái thực thi** và **trạng thái đề nghị bàn giao**. Chỉ cập nhật hoàn tất khi có bằng chứng đầu ra theo tiêu chí của chính công việc đó.

### 6.3. Hết hạn, nhận một phần và gửi lại

- **Hết hạn chờ phản hồi:** sinh cảnh báo điều phối theo mốc vận hành đã cấu hình, giữ chủ cũ; không tự động coi là đã nhận.
- **Nhận một phần:** ghi nhận rõ tập việc được nhận và tập giữ lại. Chỉ chốt nếu mọi việc chưa chuyển có chủ và đường xử lý rõ; không buộc phòng B nhận việc ngoài quyền.
- **Mất kết nối sau khi bấm nhận:** hiển thị chưa xác định kết quả cho đến khi truy vấn được trạng thái đã lưu. Không mặc định bấm lại là một lần chuyển mới.
- **Gửi trùng thông điệp:** cùng mã yêu cầu phải trả về cùng kết quả nghiệp vụ hoặc trạng thái hiện có, thay vì tạo thêm một lần đổi chủ.
- **Hai bên cùng nhận một việc:** kiểm tra chủ và phiên bản tại thời điểm ghi; chỉ một chuyển đổi hợp lệ được chấp nhận. Lần còn lại phải xem trạng thái mới, không ghi đè theo màn hình cũ.

## 7. Sản phẩm mẫu: A sang B, bốn việc chờ

### 7.1. Dữ kiện trước khi gửi

Ngày giả lập 10/03/2030, hồ sơ `P-DEMO-13` có lịch hẹn `APT-DEMO-13`, đã được tiếp nhận thành lượt `ENC-DEMO-13`. Lượt đang mở tại phòng A. Đầu vào `DEC-DEMO-13` đã được người có thẩm quyền xác nhận cho phép chuyển sang phòng B; bài chỉ sử dụng mã tham chiếu, không mô tả hoặc đánh giá căn cứ chuyên môn.

Lúc 09:00, điều phối A lập phiếu `HF-DEMO-13`, phiên bản 1, với bốn việc mở:

| Việc | Nội dung và tham chiếu | Chủ hiện tại | Đề nghị đối với B |
|---|---|---|---|
| W-01 | Hoàn tất phát hành đầu ra cho `SR-41` | Bộ phận dịch vụ X | Chỉ thông báo rằng đang chờ X; không chuyển chủ |
| W-02 | Theo dõi trạng thái `SR-41` và tiếp nhận thông báo vận hành về tài liệu `REP-40/v1` của yêu cầu khác `SR-40` trong cùng lượt | Điều phối A | Đề nghị B nhận; không gồm quyền sửa hoặc phê duyệt kết quả |
| W-03 | Theo dõi hoàn 200.000 đồng đã thu cho `SR-42` bị hủy hợp lệ | Bộ phận tài chính | Chỉ thông báo tình trạng, không chuyển quyền hoàn tiền |
| W-04 | Xác minh mục hàng đợi Q-13b có phải bản lặp của Q-13a hay không | Điều phối A | Đề nghị B nhận nhưng phải có quyền đối soát hàng đợi |

`W-02` là việc điều phối có danh sách hai tham chiếu tách biệt, không có nghĩa `REP-40` là kết quả của `SR-41`. Trong thiết kế thực tế có thể tách thành các việc nhỏ hơn nếu mỗi nhánh có hạn, chủ hoặc tiêu chí hoàn tất khác nhau. Danh mục phải thể hiện quan hệ chỉ định và kết quả chính xác, không nối bằng thứ tự xuất hiện trên màn hình.

Mốc rà soát vận hành tiếp theo của W-01 và W-02 là 10:00; W-03 là 11:00; W-04 là 09:30. Các mốc này chỉ là giả định của bài. Không có công việc nào được đánh dấu hoàn tất lúc 09:00.

### 7.2. Phiên bản thay đổi khi bên nhận đang xem

1. **09:00:** A gửi phiếu phiên bản 1. W-02 tham chiếu `REP-40/v1`; chủ W-02 vẫn là A.
2. **09:02:** Bộ phận có thẩm quyền phát hành bản điều chỉnh `REP-40/v2`, liên kết bản v1 và ghi lý do điều chỉnh trong hệ thống nguồn. Thao tác này không do điều phối phòng thực hiện.
3. **09:03:** B bấm nhận W-02 từ màn hình cũ. Hệ thống phát hiện phiên bản tham chiếu đã đổi, không chuyển chủ và hiển thị yêu cầu xem bản cập nhật theo quyền được cấp.
4. **09:04:** A và B sử dụng phiếu phiên bản 2 có thông tin thay đổi; B xác nhận đúng phạm vi W-02 và bản `REP-40/v2`. Hệ thống lưu thành công việc đổi chủ W-02 từ A sang B. Việc này vẫn đang chờ đầu ra SR-41.
5. B từ chối nhận W-04 với lý do vai trò phòng B không có quyền đối soát hàng đợi. W-04 tiếp tục do A sở hữu; đầu mối điều phối chung nhận yêu cầu hỗ trợ, chưa thay chủ chính của W-04.
6. W-01 tiếp tục thuộc X, W-03 thuộc tài chính. Phiếu phiên bản 2 được chốt phạm vi với W-02 đã chuyển và ba việc được giữ ở các chủ đã nêu.
7. **09:05:** Có xác nhận đến phòng B theo quy trình vận hành. Hệ thống ghi sự kiện vị trí riêng: kết thúc khoảng A, bắt đầu khoảng B; `ENC-DEMO-13` vẫn mở và không đổi mã.

Không sao chép v2 để đè lên v1. Lưu được quan hệ điều chỉnh, nguồn phát hành và phiên bản đã được xác nhận giúp trả lời “B đã nhận thông tin nào?”. Việc xác nhận ở đây chỉ là nhận thông tin trong phạm vi vận hành, không phải đọc hiểu hay chấp thuận nội dung chuyên môn.

### 7.3. Đối chiếu trách nhiệm sau 09:05

| Việc | Chủ sau bàn giao | Trạng thái thực thi | Bằng chứng tiếp theo cần có |
|---|---|---|---|
| W-01 | Bộ phận dịch vụ X | Chờ phát hành đầu ra | Sự kiện từ hệ thống nguồn; không dùng việc đã tới B làm bằng chứng |
| W-02 | Điều phối B | Chờ đầu ra SR-41; đã nhận thông báo vận hành về REP-40/v2 | Theo dõi từng nhánh và chuyển thông báo đúng vai trò có quyền |
| W-03 | Bộ phận tài chính | Hoàn tiền chờ xử lý | Giao dịch hoàn hợp lệ, người duyệt và đối chiếu nguồn thu |
| W-04 | Điều phối A | Chờ xác minh hàng đợi | Kết luận đối soát Q-13a/Q-13b, có lưu vết và quyền phù hợp |

Tổng số việc mở vẫn là **4**, không phải 0. Chỉ có **1 việc đổi chủ**. B được nhận biết ba việc phối hợp, nhưng không trở thành chủ chính của cả ba.

Nếu có việc W-05 phát sinh lúc 09:06, hệ thống tạo việc theo quy tắc sở hữu được cơ sở cấu hình và đưa vào danh sách chênh lệch sau bàn giao. Không tự gắn W-05 vào xác nhận 09:04. Nếu việc mới cần đổi chủ, phải có xác nhận bổ sung hoặc phiếu mới phù hợp.

### 7.4. Tiền không đổi chỉ vì chuyển phòng

Dữ liệu tài chính giả lập chỉ xét `SR-41` và `SR-42`. `SR-40` không nằm trong bảng tiền của bài, nên không được tự cộng thêm giá cho nó.

| Dòng dịch vụ | Giá giả lập | Người bệnh dự kiến chịu | Bảo hiểm dự kiến chịu theo thỏa thuận giả lập | Tiền thực nhận |
|---|---:|---:|---:|---|
| SR-41 còn hiệu lực | 300.000 | 100.000 | 200.000 | Đã thu người bệnh 100.000; bảo hiểm chưa trả |
| SR-42 đã hủy hợp lệ | 600.000 trước điều chỉnh | 200.000 trước điều chỉnh | 400.000 trước điều chỉnh | Đã thu người bệnh 200.000; chưa gửi yêu cầu thanh toán bảo hiểm |

Theo giả định đã duyệt của tình huống, hủy SR-42 làm giảm nghĩa vụ của cả hai bên trên dòng này về 0. Cần hoàn 200.000 đồng đã thu từ người bệnh, và không đưa 400.000 đồng dự kiến trước hủy vào yêu cầu thanh toán bảo hiểm. Đây là kết quả nghiệp vụ hủy đã được đầu vào xác nhận, không phải quy tắc chi trả mặc định cho dịch vụ y tế.

- Tổng giá trước hủy: 900.000 đồng.
- Tổng còn hiệu lực sau hủy: 300.000 đồng, gồm người bệnh 100.000 và bảo hiểm dự kiến 200.000.
- Tiền đã thu người bệnh: 300.000 đồng; chờ hoàn 200.000 đồng.
- Khi hoàn đủ được ghi nhận hợp lệ, tiền ròng đã thu người bệnh còn 100.000 đồng; trước đó tiền đang giữ vẫn là 300.000 đồng, trong đó 200.000 đồng phải hoàn.
- Bảo hiểm thực trả trong tình huống: 0 đồng. Khoản dự kiến 200.000 đồng cho SR-41 chưa được gọi là tiền đã nhận hoặc chắc chắn được chi trả.

Chuyển phòng không tự tạo phí mới và không hoàn tiền lần hai. W-03 chỉ theo dõi giao dịch hoàn có liên kết với dòng hủy, khoản thu gốc và quyết định phê duyệt. B chỉ cần xem dấu hiệu “có việc tài chính đang được bộ phận tài chính xử lý” nếu đó là đủ cho vai trò của họ; không nhất thiết được xem toàn bộ phương thức thanh toán hoặc hồ sơ quyền lợi.

### 7.5. Đầu ra bàn giao và lý do thiết kế

Từ dữ kiện đến 09:05, bộ đầu ra nghiệm thu gồm phiếu dưới đây, bảng bốn việc ở phần 7.3, đối chiếu tiền ở phần 7.4 và các tiêu chí AC ở phần 10. Đây là bản ghi nội bộ theo quyền; màn hình từng vai trò chỉ hiển thị phần được phép xem.

```text
Phiếu: HF-DEMO-13, phiên bản 2; hồ sơ P-DEMO-13; lượt ENC-DEMO-13
Căn cứ đầu vào: DEC-DEMO-13; phạm vi chuyển A sang B trong cùng lượt
Bên lập/gửi: Điều phối A; bên nhận W-02: Điều phối B
Trạng thái phiếu: Đã chốt phạm vi; không phải hoàn tất mọi việc
Đã đổi chủ lúc 09:04: W-02, A -> B; giữ trạng thái chờ SR-41
Tham chiếu đã xác nhận: REP-40/v2 thuộc SR-40; giữ liên kết REP-40/v1
Không đổi chủ: W-01 -> X; W-03 -> Tài chính; W-04 -> A
Ngoại lệ W-04: B từ chối do thiếu quyền; A rà soát 09:30; điều phối chung hỗ trợ
Vị trí: xác nhận đến B lúc 09:05, có lịch sử khoảng A/B riêng
Đối soát việc gốc: 4 mở = 1 đổi chủ + 3 giữ chủ; 0 việc tự đóng
Tài chính tại mốc này: đang giữ 300.000 đồng từ người bệnh, phải hoàn 200.000
Bảo hiểm: dự kiến 200.000 đồng cho SR-41; thực nhận 0 đồng
```

Bốn lựa chọn thiết kế giải thích vì sao đầu ra này không chỉ là thông báo đổi phòng:

1. **Nhận theo việc thay vì theo phòng:** W-02 chuyển sang B nhưng W-01, W-03 và W-04 giữ chủ. Cách này không giao cho B quyền phát hành đầu ra, hoàn tiền hoặc đối soát mà B không có.
2. **Chốt phạm vi tách khỏi thực thi:** phiếu đã chốt trong khi bốn việc vẫn mở. Người đọc không nhầm một thao tác nhận trách nhiệm với bằng chứng việc đã xong.
3. **Xác nhận gắn phiên bản:** chặn màn hình v1 rồi xác nhận v2 giúp lưu đúng thông tin B đã nhận; v1 không bị xóa và sự kiện 09:04 không tự bao gồm thay đổi sau đó.
4. **Vị trí, quyền và tiền là các kiểm soát riêng:** sự kiện đến B không cấp quyền đọc mới, không tạo phí và không tạo hoàn. Do đó có thể đối soát lịch sử phục vụ mà vẫn giữ nguồn phê duyệt tài chính và phân quyền của từng bộ phận.

## 8. Các nhánh ngoại lệ cần thiết kế riêng

| Ngoại lệ | Cách xử lý vận hành đề xuất | Điều tuyệt đối không tự làm |
|---|---|---|
| Phòng B chưa phản hồi | Ghi quá hạn, báo đầu mối điều phối, giữ chủ các việc | Suy ra im lặng là chấp nhận |
| B nhận phòng nhưng từ chối một việc | Tách xác nhận vị trí/phạm vi và phản hồi theo việc; giữ việc ở chủ cũ có hạn theo dõi | Đánh dấu tất cả đã bàn giao |
| Đến B khi phiếu vẫn chờ xác nhận | Ghi nhận sự kiện đến trung thực và cảnh báo phần trách nhiệm chưa chốt | Sửa lùi thời gian hoặc giả lập xác nhận |
| Nhận thấy hai lịch hẹn có dấu hiệu trùng | Tạo việc xác minh lịch, liên kết cả hai mã, giữ lịch sử xử lý | Tự hủy một lịch hoặc mở thêm lượt để “dễ chuyển” |
| Nghi ngờ hai hồ sơ cùng một người | Đưa sang luồng xác minh/gộp hồ sơ có người phê duyệt và kiểm toán; chủ việc chuyển phòng vẫn rõ | Gộp theo tên, hoặc đổi mã người bệnh của chỉ định không có phê duyệt |
| Kết quả được điều chỉnh sau khi đã nhận bản cũ | Giữ bản cũ, liên kết bản mới, tạo/cập nhật việc thông báo điều chỉnh cho chủ hiện tại và theo dõi xác nhận mới | Coi lần nhận v1 là nhận v2 hoặc cho điều phối sửa kết quả |
| Dịch vụ đã thu tiền được hủy | Liên kết việc hủy, dòng thu và việc hoàn; giao đúng bộ phận có quyền | Xóa phiếu thu hoặc để cả A và B cùng hoàn |
| Người được giao hết ca | Đơn vị chủ quản bàn giao nội bộ theo quy trình, lưu người nhận và hiệu lực | Gán cho tài khoản đã hết quyền rồi bỏ khỏi hàng đợi |
| Quyền đọc bị thu hồi trong lúc chờ | Đánh giá lại quyền khi truy cập/xác nhận; tạo ngoại lệ cho người có quyền xử lý | Dùng bản sao cũ để vượt qua kiểm soát quyền |
| Quyết định chuyển thay đổi sau khi gửi | Xác định phạm vi bị ảnh hưởng, thông báo các chủ liên quan và xử lý bằng phiên bản/phiếu điều chỉnh | Tự quyết định phòng thay thế hoặc tự hoàn tác những việc đã thực hiện |

Ngoại lệ phải có chủ, trạng thái và mốc rà soát; một dòng ghi chú “liên hệ lại sau” chưa đủ để chứng minh có người chịu trách nhiệm. Các sự kiện chuyên môn phát sinh được chuyển đến vai trò có thẩm quyền theo quy trình cơ sở, không được phần mềm điều phối tự diễn giải thành hướng dẫn chăm sóc.

## 9. Quyền truy cập và tối thiểu hóa dữ liệu

| Vai trò giả lập | Thông tin phục vụ đúng việc | Quyền không tự có từ việc chuyển phòng |
|---|---|---|
| Điều phối A | Phiếu do A gửi, việc A còn sở hữu, phản hồi cần thiết để chốt | Đọc toàn bộ tài liệu mới của B sau khi hết nhu cầu nghiệp vụ |
| Điều phối B | Định danh cần đối chiếu, lượt, phạm vi đã nhận, tham chiếu liên quan được cấp quyền | Sửa kết quả, gộp hồ sơ hoặc duyệt hoàn tiền |
| Bộ phận dịch vụ X | Yêu cầu dịch vụ thuộc phạm vi và kênh trả thông báo hợp lệ | Xem toàn bộ tình hình tài chính của người bệnh |
| Tài chính | Dòng dịch vụ, khoản thu/hoàn, phần chi trả và bằng chứng phê duyệt cần thiết | Đọc toàn bộ nội dung kết quả chỉ vì xử lý hoàn tiền |
| Người đối soát/kiểm toán được phân quyền | Lịch sử phiên bản và sự kiện cần cho mục đích kiểm tra đã được cho phép | Truy cập vô hạn ngoài mục đích hoặc xuất dữ liệu tùy ý |

Giao diện công khai hoặc màn hình hàng đợi chung chỉ hiển thị mã gọi phù hợp theo chính sách cơ sở; không đưa nội dung kết quả, khoản nợ, số giấy tờ hay thông tin liên hệ lên bảng công khai. Thông báo chuyển phòng nên có mã việc và đường dẫn vào hệ thống có kiểm soát quyền, không nhúng toàn bộ hồ sơ vào email hoặc tin nhắn thông thường.

Quyền cần được kiểm tra tại thời điểm đọc, xác nhận và đổi chủ. Việc từng là chủ một công việc không đồng nghĩa được duy trì quyền xem vô thời hạn. Thời hạn lưu, căn cứ truy cập và cơ chế truy cập đặc biệt phải theo chính sách cơ sở và quy định áp dụng, không do bài học tự quy định.

### Hai loại bằng chứng cần phân biệt

- **Nguồn gốc/phiên bản:** ai tạo hay sửa phiếu, dựa trên bản dữ liệu nào, ai phát hành tài liệu điều chỉnh và tài liệu nào thay thế bản trước.
- **Nhật ký sự kiện:** ai xem, gửi, xác nhận hoặc bị từ chối truy cập; khi nào và kết quả thao tác ra sao.

HL7 FHIR R4 Provenance mô tả nguồn gốc của tài nguyên hoặc phiên bản, còn AuditEvent phục vụ ghi nhận sự kiện để kiểm toán, đặc biệt về bảo mật. Hai cơ chế có phần giao nhau nhưng không thay thế toàn bộ cho nhau. Việc tham chiếu ở đây giúp phân tích yêu cầu lưu vết; không bắt buộc mọi cơ sở phải triển khai FHIR. [Provenance](https://hl7.org/fhir/R4/provenance.html), [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 10. Tiêu chí nghiệm thu cho tình huống

| Mã | Kiểm thử nghiệp vụ | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Chốt chuyển A sang B của ENC-DEMO-13 | Giữ nguyên mã lượt và mã hồ sơ; có lịch sử A/B; không sinh lịch hẹn mới |
| AC-02 | Gửi HF-DEMO-13 rồi chưa có phản hồi | Chủ W-02 vẫn là A; không có thông báo “B đã nhận trách nhiệm” |
| AC-03 | Nhận W-02 dựa trên REP-40/v1 trong khi v2 đã có | Báo xung đột phiên bản; chưa đổi chủ; yêu cầu xem cập nhật |
| AC-04 | Nhận hợp lệ W-02 trên phiên bản phiếu 2 | Một lần đổi chủ từ A sang B, lưu phạm vi và tài liệu phiên bản 2; trạng thái chờ SR-41 vẫn còn |
| AC-05 | B từ chối W-04 | A tiếp tục là chủ; lý do và hạn 09:30 được hiển thị; đầu mối hỗ trợ rõ |
| AC-06 | Đến phòng B lúc 09:05 | Có sự kiện vị trí riêng; W-01, W-03, W-04 không tự chuyển sang B |
| AC-07 | Gửi lại cùng mã yêu cầu nhận W-02 | Không tạo thêm việc hoặc lần đổi chủ; trả trạng thái đã ghi nhận |
| AC-08 | Sau bàn giao, phát hành đầu ra cho SR-41 | W-01 cập nhật từ nguồn có quyền; thông báo theo dõi tới B qua W-02, không gửi nhầm chỉ vì A là nơi lập lượt |
| AC-09 | Hoàn 200.000 đồng cho SR-42 đã được duyệt | Tài chính ghi giao dịch đúng liên kết; không tạo hoàn thứ hai khi gửi lại thông điệp; tiền ròng người bệnh là 100.000 đồng khi đã hoàn đủ |
| AC-10 | Vai trò B thử sửa REP-40 hoặc đọc dữ liệu ngoài quyền | Bị từ chối theo cấu hình quyền; có nhật ký phù hợp và không làm mất chủ W-02 |
| AC-11 | Xuất hiện lịch hẹn/hồ sơ nghi trùng | Có việc xác minh và chủ chịu trách nhiệm, không tự gộp hoặc hủy; giữ liên kết và lịch sử |
| AC-12 | Phát sinh W-05 sau khi chốt | Hiện trong phần chênh lệch với chủ xác định; không bị coi là đã được nhận trong xác nhận cũ |

Đối soát sau tình huống: 4 việc gốc = 1 việc đã đổi chủ + 3 việc giữ chủ. Cả 4 vẫn mở tại mốc 09:05 theo dữ kiện. Đây là đối soát danh mục, không phải thước đo chất lượng phục vụ chuyên môn.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Chỉ lưu `current_room` | Không biết người bệnh ở đâu tại một thời điểm hoặc ai cập nhật | Lưu khoảng thời gian vị trí và lịch sử thay đổi |
| Một nút “nhận tất cả” không hiển thị danh mục | Bên nhận bị gán cả hoàn tiền, sửa dữ liệu hoặc việc không có quyền | Cho xem phạm vi; kiểm tra quyền từng loại việc; lưu tập việc được nhận |
| Ghi “đã giao” ngay sau khi gửi | Tạo khoảng trống trách nhiệm | Đổi nhãn thành “đã gửi”; chỉ chuyển chủ sau xác nhận hợp lệ |
| Gộp trạng thái chuyển phòng với trạng thái yêu cầu dịch vụ | Chuyển phòng làm mất việc còn chờ | Tách trạng thái và điều kiện hoàn tất của từng đối tượng |
| Đè tài liệu v1 bằng v2 | Không chứng minh được bên nhận đã xác nhận bản nào | Lưu dòng phiên bản, liên kết thay thế và yêu cầu xác nhận cập nhật |
| Sao chép mọi tài liệu vào phiếu | Lộ dữ liệu và lưu nhiều bản khó kiểm soát | Tham chiếu nguồn, giới hạn dữ liệu theo vai trò, đánh giá lại quyền |
| Đóng phiếu đồng nghĩa đóng mọi việc | Báo cáo sạch nhưng hàng đợi thực tế còn việc | Định nghĩa “chốt phạm vi” tách khỏi “hoàn tất công việc” |
| Chuyển phòng làm phát sinh phí mới | Thu lặp hoặc lệch phần chi trả | Yêu cầu sự kiện dịch vụ/tài chính độc lập, không suy ra từ sự kiện vị trí |
| Để việc ngoại lệ trong ghi chú | Không có chủ và hạn theo dõi | Mô hình ngoại lệ thành công việc có trách nhiệm và bằng chứng đóng |

## Bài thực hành

### Bài 1. Chốt phạm vi khi nhận một phần

Đầu vào nhánh độc lập lúc 09:10: W-01 phát hành đầu ra SR-41, chủ X, chưa xong; W-02 theo dõi SR-41 và thông báo REP-40/v2, đã được B nhận hợp lệ từ A; W-03 theo dõi hoàn 200.000 đồng cho SR-42, chủ tài chính, chưa hoàn; W-04 xác minh Q-13a/Q-13b, chủ A, bị B từ chối do thiếu quyền, hạn 09:30 và có điều phối chung hỗ trợ. Tất cả thuộc ENC-DEMO-13; SR-41 chưa có đầu ra. Mốc rà soát được cung cấp cho W-01/W-02 là 10:00, W-03 là 11:00, không phải thời hạn chuyên môn.

Lập bảng gồm bốn việc, chủ chính, vai trò phối hợp, trạng thái thực thi, trạng thái bàn giao và hành động kế tiếp. Chỉ ra điều kiện để chốt phiếu mà không tuyên bố bốn việc đã hoàn tất.

### Bài 2. Kiểm tra thông điệp gửi lặp

Đầu vào nhánh độc lập: trước khi nhận, W-02 phiên bản 4 thuộc A, phiếu HF-DEMO-13 phiên bản 2 tham chiếu REP-40/v2. B có quyền nhận và bấm nhận lúc 09:04 với mã yêu cầu `ACK-W02-04` nhưng mất kết nối trước khi nhận phản hồi. Lúc 09:06, cùng thông điệp và cùng mã yêu cầu được gửi lại; chưa biết lần đầu đã lưu hay chưa.

Lập bảng hai khả năng: lần đầu đã lưu thành công và lần đầu chưa lưu. Với mỗi khả năng, mô tả cách tra cứu/trả kết quả, số lần đổi chủ hợp lệ và các kiểm tra nếu cần thực hiện lần nhận. Thêm kết quả khi dữ liệu hoặc quyền đã đổi trong trường hợp chưa lưu lần đầu.

### Bài 3. Điều chỉnh sau bàn giao

Đầu vào nhánh độc lập: W-02 thuộc B sau xác nhận hợp lệ REP-40/v2 lúc 09:04; A còn sở hữu W-04 về hàng đợi, không được cấp quyền đọc toàn bộ tài liệu của B. Lúc 09:12, đúng bộ phận có quyền phát hành `REP-40/v3` thay cho v2 của SR-40. Chưa có xác nhận thông báo v3 từ B.

Lập bản ghi xử lý gồm chủ tiếp nhận thông báo, chuỗi phiên bản cần giữ, trạng thái xác nhận v3, dấu vết nguồn gốc/kiểm toán và phạm vi A còn được xem. Đưa ra kết quả nếu quyền đọc tài liệu của B vừa bị thu hồi. Không đánh giá nội dung chuyên môn của việc điều chỉnh.

### Bài 4. Quyền và tài chính

Đầu vào nhánh độc lập: SR-41 còn hiệu lực, giá 300.000 đồng, người bệnh dự kiến chịu 100.000 và đã nộp đủ phần này, bảo hiểm dự kiến chịu 200.000 nhưng chưa trả. SR-42 giá trước hủy 600.000 đồng, gồm phần người bệnh 200.000 đã thu và bảo hiểm 400.000 chưa yêu cầu thanh toán; hủy đã được duyệt làm nghĩa vụ hai bên của SR-42 về 0. Tài chính vừa hoàn đủ 200.000 đồng của SR-42, có liên kết khoản thu gốc và phê duyệt. B chỉ có quyền xem tình trạng phối hợp tài chính của lượt, không có quyền duyệt hoàn hoặc đọc toàn bộ thông tin thanh toán.

Tính tiền ròng thu người bệnh và khoản dự kiến từ bảo hiểm còn cần đối soát. Thiết kế hai thông báo tối thiểu: một cho điều phối B và một cho tài chính, kèm dữ liệu không cần gửi cho B. Nêu cách xử lý nếu thông điệp xác nhận hoàn tiền bị gửi lặp.

Các bài là những nhánh kiểm chứng, không tự cộng thêm tiền hay tạo nhiều lần chuyển phòng vào tình huống chính.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một bảng đầu ra phù hợp:

| Việc | Chủ chính | Vai trò phối hợp | Thực thi | Bàn giao | Hành động kế tiếp |
|---|---|---|---|---|---|
| W-01 | X | B nhận thông báo qua W-02 | Chờ phát hành đầu ra | Không đề nghị đổi chủ | X cập nhật nguồn; rà soát lại 10:00 theo mốc giả lập |
| W-02 | B | X cung cấp trạng thái SR-41; A cung cấp lịch sử bàn giao cần thiết | Chờ đầu ra SR-41; thông báo v2 đã nhận | Đã nhận hợp lệ từ A | B theo dõi SR-41, chuyển thông báo đúng vai trò; rà soát 10:00 |
| W-03 | Tài chính | B chỉ nhận tình trạng phối hợp cần thiết | Chờ hoàn 200.000 đồng | Không đề nghị đổi chủ | Tài chính xử lý hoàn có phê duyệt, liên kết thu gốc; rà soát 11:00 |
| W-04 | A | Điều phối chung hỗ trợ | Chờ xác minh hàng đợi | B từ chối, giữ A | A đối soát Q-13a/Q-13b, rà soát 09:30 |

Các mốc rà soát được giữ đúng đầu vào vận hành, không tự suy ra từ trạng thái. Có thể chốt phiếu khi bằng chứng nhận W-02 và lý do giữ W-04 đã lưu, mọi việc còn chủ/phạm vi/hạn theo dõi, hai bên tra cứu được kết quả. Có 4 việc mở, chỉ 1 việc đổi chủ; không dùng chốt phiếu để đóng các việc.

**Bài 2.** Tra cứu mã `ACK-W02-04` trước khi quyết định có tạo thao tác nghiệp vụ mới:

| Kết quả lần đầu | Xử lý lần gửi lại | Số lần đổi chủ từ yêu cầu này |
|---|---|---:|
| Đã ghi nhận thành công | Trả lại bằng chứng nhận đã lưu cho mã yêu cầu và trạng thái hiện tại được phép xem; không thực hiện lại thao tác | 1 |
| Chưa ghi nhận | Kiểm tra quyền hiện tại, chủ A, phiên bản W-02/v4, HF/v2 và REP/v2; nếu đều còn đúng thì lưu một lần đổi chủ và kết quả theo mã yêu cầu | 1 nếu kiểm tra đạt; 0 nếu không đạt |

Nếu chưa lưu mà dữ liệu hoặc quyền đã đổi, từ chối xác nhận cũ, giữ chủ hiện tại đang có trong hệ thống và yêu cầu xử lý thay đổi theo quyền; không ép chủ về A nếu có thao tác hợp lệ khác đã đổi chủ. Khi lần đầu đã lưu, phiên bản việc tăng do chính thao tác đó không phải lý do thực hiện lần nhận thứ hai. Hai thông điệp đồng thời cũng chỉ được tạo một kết quả theo mã yêu cầu; các quyền truy cập vẫn được kiểm tra khi trả dữ liệu.

**Bài 3.** Chủ nhánh tiếp nhận thông báo điều chỉnh là B qua W-02, không tự quay về A vì A lập lượt. Giữ chuỗi REP-40/v1 → v2 → v3, quan hệ với SR-40 và nguồn phát hành; lưu xác nhận v2 lúc 09:04, đánh dấu v3 đang chờ xác nhận mới. Nguồn gốc ghi người/bộ phận phát hành, thời điểm, lý do và liên kết thay thế; nhật ký ghi gửi/nhận, phiên bản được xác nhận, truy cập hoặc từ chối truy cập. A được xem W-04 và bằng chứng bàn giao cần cho mục đích được cấp quyền, không tự có quyền xem nội dung v3. Nếu B bị thu hồi quyền, không gửi bản sao v3 để vượt quyền: giữ rõ chủ W-02 hiện tại, tạo ngoại lệ quyền có đầu mối xử lý và mốc rà soát theo chính sách, chỉ chuyển cho vai trò khác khi có xác nhận hợp lệ. Việc phát hành v3 vẫn thuộc bộ phận phát hành, không thuộc điều phối B.

**Bài 4.** Tiền ròng từ người bệnh = 100.000 + 200.000 − 200.000 = **100.000 đồng**. Phần còn hiệu lực là 300.000 = 100.000 người bệnh + 200.000 bảo hiểm dự kiến; bảo hiểm thực nhận **0 đồng**, khoản dự kiến cần đối soát **200.000 đồng** của SR-41. Không yêu cầu 400.000 đồng cho SR-42 đã hủy theo giả định đã duyệt.

- Thông báo cho B: “ENC-DEMO-13: việc theo dõi hoàn W-03 đã được tài chính đối soát hoàn tất; đầu mối tài chính; xem tình trạng theo quyền.” Không cần số tài khoản, phương thức thanh toán, chứng từ đầy đủ hay chi tiết quyền lợi bảo hiểm.
- Thông báo cho tài chính: mã lượt, SR-42, khoản thu gốc, mã và số tiền giao dịch hoàn 200.000 đồng, tham chiếu phê duyệt, trạng thái đối soát; SR-41 còn 200.000 đồng bảo hiểm dự kiến chưa nhận. Đây là thông tin để chứng minh hoàn đúng nguồn và không nhầm dự kiến với thực thu.
- Gửi lặp cùng sự kiện hoàn chỉ cập nhật/trả lại cùng kết quả đã ghi nhận theo mã giao dịch và mã yêu cầu. Không ghi thêm chi tiền hoặc đóng một việc khác chỉ vì nhận thông điệp lần hai; vì vậy tiền ròng vẫn 100.000 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ nguyên mã lượt mà vẫn cần phiếu bàn giao riêng?
2. B đã mở màn hình phiếu nhưng chưa xác nhận. Ai là chủ W-02?
3. Nhận W-02 có khiến B trở thành bên phát hành kết quả SR-41 không?
4. Khi REP-40 đổi phiên bản, thông tin nào chứng minh bên nhận đã xem đúng phạm vi cập nhật?
5. B từ chối W-04 thì việc có được xóa khỏi danh sách bàn giao không?
6. Khoản bảo hiểm dự kiến chịu có thể được hiển thị như tiền đã nhận không?
7. Vì sao việc xác nhận vị trí và việc chấp nhận trách nhiệm phải có mốc riêng?
8. Cần kiểm soát gì để một kết quả điều chỉnh sau chuyển phòng không chỉ được gửi cho nơi lập lượt ban đầu?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Mã lượt biểu diễn ngữ cảnh phục vụ, còn phiếu ghi phạm vi, người gửi/nhận, phiên bản, phản hồi và ngoại lệ của một lần bàn giao. Giữ mã lượt không cung cấp được bằng chứng ai nhận từng việc.
2. A vẫn là chủ W-02 nếu chưa có sự kiện nhận hợp lệ khác. Mở màn hình chỉ là truy cập, không phải chấp nhận phạm vi và không đủ điều kiện đổi chủ.
3. Không. B nhận theo dõi thông báo vận hành qua W-02; X vẫn sở hữu W-01 phát hành đầu ra SR-41. Nhận theo dõi không cấp quyền sửa hoặc duyệt kết quả.
4. Cần liên kết người/vai trò xác nhận, thời điểm, mã và phiên bản phiếu, mã/phiên bản việc, phạm vi đã nhận và phiên bản tài liệu được xác nhận. Sự kiện này là bằng chứng xác nhận theo phạm vi, không chứng minh người đó phê duyệt nội dung chuyên môn.
5. Không xóa lịch sử dòng bàn giao. W-04 vẫn do A sở hữu, lưu lý do từ chối, mốc rà soát và đầu mối hỗ trợ; có thể hiển thị ở nhóm giữ lại để không giả là B đã nhận.
6. Không. Dự kiến là phân bổ theo giả định/thỏa thuận, thực nhận cần có giao dịch và bằng chứng đối soát. Ở ví dụ, 200.000 đồng bảo hiểm dự kiến cho SR-41 đi cùng thực nhận 0 đồng.
7. Hai mốc phản ánh hai sự kiện có thể xảy ra khác thứ tự: hiện diện tại phòng và nhận trách nhiệm công việc. Dùng chung sẽ che mất phần bàn giao chưa xong hoặc ghi sai lịch sử vị trí.
8. Định tuyến theo chủ hiện tại của việc, liên kết yêu cầu–kết quả và phiên bản; kiểm tra quyền lúc gửi/đọc/xác nhận, theo dõi xác nhận mới và ngoại lệ quá hạn. Không chỉ dùng phòng tạo lượt hoặc coi xác nhận bản cũ bao gồm bản mới.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu đúng P-DEMO-13, ENC-DEMO-13 và căn cứ DEC-DEMO-13; chuyển phòng không tự mở lượt hay lịch hẹn mới.
- [ ] Hiển thị riêng sự kiện gửi, nhận trách nhiệm và đến phòng; lịch sử A/B không bị ghi đè hoặc sửa lùi thời gian.
- [ ] Liệt kê đủ W-01 đến W-04 với chủ trước/sau; đối soát đúng 4 việc mở, 1 đổi chủ và 3 giữ chủ tại 09:05.
- [ ] X vẫn phát hành đầu ra W-01, B chỉ theo dõi W-02, tài chính xử lý W-03 và A giữ W-04 bị từ chối.
- [ ] Lưu phạm vi nhận, người/vai trò, phiên bản phiếu/việc/tài liệu và thời điểm hiệu lực cho lần đổi chủ hợp lệ.
- [ ] Chặn xác nhận theo REP-40/v1 khi v2 đã có; giữ dòng phiên bản và không coi xác nhận v2 bao gồm v3 phát sinh sau đó.
- [ ] Gửi lại cùng mã yêu cầu không tạo thêm phiếu, việc, lần đổi chủ hoặc giao dịch hoàn; phản hồi mất kết nối được đối chiếu với kết quả đã lưu.
- [ ] Việc bị từ chối, hết hạn hoặc thiếu quyền có chủ hiện tại, đầu mối xử lý và mốc rà soát; không tự coi im lặng là nhận.
- [ ] Kiểm tra quyền khi đọc/nhận/đổi chủ, không cấp quyền sửa kết quả hoặc duyệt hoàn cho B chỉ vì chuyển phòng.
- [ ] Tách giá còn hiệu lực 300.000 đồng, phần người bệnh 100.000, bảo hiểm dự kiến 200.000 và thực nhận bảo hiểm 0; hoàn 200.000 đúng một lần, không lấy sự kiện vị trí làm căn cứ tiền.
- [ ] Đối soát việc mới sau khi chốt, nghi trùng lịch/hồ sơ và thông báo điều chỉnh; giữ liên kết nguồn, người phê duyệt và nhật ký, không tự gộp/hủy dữ liệu.
- [ ] Chỉ dùng dữ liệu giả lập và tiêu chí vận hành; quyết định chuyên môn là đầu vào của người có thẩm quyền, không có hướng dẫn chẩn đoán hay điều trị.

## Tóm tắt để áp dụng

Khi phân tích chuyển phòng cùng lượt, hãy kiểm tra chuỗi liên kết: **đúng hồ sơ → đúng lượt → đúng quyết định đầu vào → đúng danh mục việc → đúng chủ và quyền → đúng phiên bản → đúng xác nhận → đúng sự kiện vị trí**. Sau đó đối soát các việc giữ lại, việc mới và thông báo cập nhật.

Điểm kết thúc của lần bàn giao là phạm vi và trách nhiệm đã rõ, có bằng chứng và có người theo dõi ngoại lệ. Nó không đồng nghĩa mọi dịch vụ đã xong, mọi kết quả đã được phê duyệt hay mọi khoản tiền đã thanh toán.

## Tài liệu tham khảo

Các liên kết chính thức dưới đây được đối chiếu cho khái niệm dữ liệu và lưu vết; bộ trạng thái, phân công, giá tiền và mốc thời gian trong bài là thiết kế giả lập riêng:

1. [HL7 FHIR R4, Encounter](https://hl7.org/fhir/R4/encounter.html): bối cảnh lượt phục vụ, địa điểm và ranh giới với lịch hẹn.
2. [HL7 FHIR R4, Task](https://hl7.org/fhir/R4/task.html): theo dõi công việc thực thi và quan hệ với yêu cầu nghiệp vụ.
3. [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc, chủ thể tham gia và phiên bản dữ liệu.
4. [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): nhật ký sự kiện cho mục đích kiểm toán và bảo mật.
