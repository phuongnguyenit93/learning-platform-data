# Quản lý phòng khám có nhiều chuyên khoa dùng chung

> **Trọng tâm bài học:** Quản lý tài nguyên và luồng phục vụ dùng chung mà vẫn nhận diện riêng hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả. **Nguyên tắc cốt lõi:** Mỗi tài nguyên có một nguồn năng lực thống nhất; mọi thay đổi định danh, kết quả và tiền phải giữ được nguồn phát sinh, người chịu trách nhiệm và lịch sử.

## Mục tiêu học tập

- Phân biệt chuyên khoa, đơn vị vận hành, phòng vật lý và tài nguyên để lập ma trận dùng chung không nhân đôi năng lực.
- Kiểm chứng đặt lịch đồng thời bằng khoảng chiếm dụng, thời gian đệm và mã yêu cầu thử lại.
- Thiết kế liên kết hồ sơ, lượt, chỉ định và phiên bản kết quả khi phục vụ qua nhiều chuyên khoa.
- Tính phần tiền từng bên chịu, tiền thu ròng và nghĩa vụ hoàn khi hủy dịch vụ đã thu.
- Xác định quyền xem, sửa, duyệt và dấu vết cần có cho gộp hồ sơ, hoàn tiền và điều chỉnh kết quả.

Một phòng khám có thể có nhiều chuyên khoa nhưng chỉ một khu tiếp nhận, một bộ phận thu ngân, một kho thuốc và một số phòng thực hiện dịch vụ dùng chung. Khó khăn không nằm ở việc tạo nhiều danh mục chuyên khoa. Khó khăn là xác định **cái gì được dùng chung, cái gì phải tách, ai được quyết định và trạng thái nào có hiệu lực trên toàn cơ sở**.

Bài học tập trung vào phân tích vận hành phòng khám đa chuyên khoa: cấu trúc đơn vị, lịch và năng lực phục vụ, tiếp nhận, lượt khám, chỉ định, kết quả, cấp phát thuốc và viện phí. Các tình huống, tên, mã, số tiền và tỷ lệ phân bổ dưới đây đều giả lập để kiểm chứng nghiệp vụ. Chúng không phải quy định thanh toán bảo hiểm hay hướng dẫn chẩn đoán, điều trị.

## 1. Hiểu đúng phạm vi “dùng chung”

### 1.1. Chuyên khoa không đồng nghĩa với phòng vật lý

Cần tách ít nhất các khái niệm sau:

| Khái niệm | Câu hỏi nghiệp vụ cần trả lời | Ví dụ giả lập |
|---|---|---|
| Cơ sở/chi nhánh | Người bệnh đến đâu; lịch và tài nguyên thuộc địa điểm nào? | Cơ sở An Bình |
| Chuyên khoa | Nhóm hoạt động chuyên môn nào phục vụ lượt khám? | Nội, Mắt |
| Đơn vị vận hành | Ai chịu trách nhiệm tiếp nhận, thực hiện, xử lý ngoại lệ? | Tiếp nhận chung, tổ xét nghiệm |
| Phòng vật lý | Hoạt động diễn ra ở vị trí nào? | P101, P102, phòng dịch vụ P201 |
| Tài nguyên | Năng lực hữu hạn nào phải được giữ chỗ? | Bác sĩ, phòng, thiết bị, ghế thực hiện |
| Dịch vụ | Mục thu phí hoặc công việc nào được yêu cầu và thực hiện? | Khám chuyên khoa, dịch vụ xét nghiệm |
| Đơn vị xuất chứng từ | Bên nào ghi nhận doanh thu, công nợ và hoàn trả? | Đơn vị thu phí của cơ sở |

Một phòng vật lý có thể được dùng cho chuyên khoa Nội vào buổi sáng và chuyên khoa Mắt vào buổi chiều. Ngược lại, một chuyên khoa có thể sử dụng nhiều phòng. Nếu đồng nhất hai khái niệm này, hệ thống dễ cho đặt trùng phòng hoặc buộc đổi mã chuyên khoa mỗi khi đổi vị trí làm việc.

Không mặc định một cơ sở luôn tương ứng một đơn vị xuất chứng từ. Nếu nhiều đơn vị độc lập cùng vận hành một địa điểm, phải xác định rõ bên giữ hồ sơ, bên cung cấp dịch vụ, bên thu tiền và bên chịu trách nhiệm điều chỉnh chứng từ. “Dùng chung phần mềm” không tự tạo quyền chia sẻ toàn bộ dữ liệu hay gộp tiền của các đơn vị.

### 1.2. Bốn loại dùng chung cần khảo sát riêng

- **Dùng chung định danh:** một người bệnh có một hồ sơ chủ trong phạm vi quản lý đã thống nhất, không tạo một người bệnh mới cho mỗi chuyên khoa.
- **Dùng chung năng lực:** một bác sĩ, phòng hoặc thiết bị không thể được tính thành nhiều tài nguyên chỉ vì phục vụ nhiều chuyên khoa.
- **Dùng chung luồng phục vụ:** tiếp nhận, lấy số, thực hiện dịch vụ, trả kết quả và thu phí có thể do các đơn vị chung đảm nhiệm.
- **Dùng chung dữ liệu có điều kiện:** kết quả hoặc thông tin hành chính có thể được tham chiếu ở nhiều lượt; quyền xem phải theo vai trò, quan hệ phục vụ và mục đích công việc.

Một thiết kế tốt không phải thiết kế “mọi thứ chung hết”. Nó giữ chung đúng đối tượng nhưng vẫn tách trách nhiệm, tiền và quyền truy cập.

## 2. Mô hình vận hành tham chiếu

Dùng tình huống cơ sở An Bình cho các phần giải thích:

- Hai chuyên khoa: Nội và Mắt.
- Tiếp nhận và thu ngân phục vụ cả hai chuyên khoa.
- P101 có thể được phân cho một chuyên khoa theo từng ca; P102 là phòng khác.
- P201 có thiết bị DV01 dùng chung. Năng lực của ví dụ là một người bệnh tại một thời điểm.
- Tổ xét nghiệm và kho thuốc phục vụ nhiều chuyên khoa.
- Mỗi lượt khám thuộc một chuyên khoa chính. Hai lượt trong cùng hành trình đến cơ sở có thể được liên kết bằng mã nhóm hành trình.

```mermaid
flowchart TD
    CS["Cơ sở An Bình"] --> TN["Tiếp nhận chung"]
    CS --> NOI["Chuyên khoa Nội"]
    CS --> MAT["Chuyên khoa Mắt"]
    CS --> DV["Bộ phận dịch vụ chung"]
    CS --> KHO["Kho thuốc dùng chung"]
    CS --> TC["Thu ngân và đối chiếu quyền lợi"]
    NOI --> PHONG["Phân phòng theo ca: P101, P102"]
    MAT --> PHONG
    NOI --> DV
    MAT --> DV
    DV --> TB["P201, DV01 và tổ xét nghiệm"]
```

Mũi tên từ cơ sở thể hiện phạm vi tổ chức; mũi tên từ chuyên khoa tới phòng và bộ phận chung thể hiện quan hệ sử dụng. Không suy số tài nguyên từ số mũi tên. Cách tách tổ chức và địa điểm có thể đối chiếu với [HL7 FHIR Organization](https://hl7.org/fhir/R5/organization.html) và [Location](https://hl7.org/fhir/R5/location.html).

Đây là lựa chọn mô hình cho tình huống học tập, không phải quy tắc bắt buộc cho mọi phòng khám. Khi khảo sát một cơ sở thật, cần chốt việc nhiều chuyên khoa tạo nhiều lượt hay nhiều phân đoạn trong một lượt. Dù chọn cách nào, phải truy ngược được đơn vị phục vụ, người chịu trách nhiệm, chỉ định, kết quả và các khoản tiền liên quan.

### 2.1. Phân biệt các đối tượng trước khi vẽ luồng

| Đối tượng | Ý nghĩa | Không được nhầm với |
|---|---|---|
| Hồ sơ người bệnh `PAT` | Định danh người và thông tin hành chính dùng lại qua nhiều lần đến | Một cuộc hẹn hoặc một lượt khám |
| Lịch hẹn `APT` | Cam kết thời gian, chuyên khoa và tài nguyên dự kiến | Bằng chứng người bệnh đã đến hoặc dịch vụ đã thực hiện |
| Lượt khám `ENC` | Một lần phục vụ trong phạm vi chuyên khoa đã xác định | Toàn bộ lịch sử của người bệnh |
| Chỉ định `ORD` | Yêu cầu thực hiện một dịch vụ, gắn với nguồn yêu cầu và lượt liên quan | Kết quả hoặc dòng đã thu tiền |
| Phiếu thực hiện `EXE` | Ghi nhận lần thực hiện công việc của một chỉ định | Bản thân yêu cầu ban đầu |
| Kết quả `RES` | Nội dung kết quả và các phiên bản được phát hành | Trạng thái thanh toán |
| Chứng từ viện phí | Các khoản tính phí, thu, hoàn, điều chỉnh và công nợ | Trạng thái hoàn thành chuyên môn |

Các quan hệ tối thiểu cần thể hiện:

- Một người bệnh có thể có nhiều lịch hẹn và nhiều lượt khám.
- Lịch hẹn có thể bị hủy hoặc người bệnh không đến nên không phát sinh lượt thực tế. Người đến trực tiếp có thể có lượt mà không có lịch hẹn trước.
- Trong mô hình ví dụ, một lịch hẹn phục vụ một chuyên khoa có thể tạo một lượt sau tiếp nhận. Nếu phát sinh khám chuyên khoa khác, tạo lượt liên quan theo chính sách đã chốt, không sửa lượt ban đầu thành chuyên khoa khác để “tận dụng” mã.
- Mỗi chỉ định có một nguồn yêu cầu xác định. Bộ phận thực hiện có thể thuộc đơn vị khác với chuyên khoa yêu cầu.
- Một chỉ định có thể có nhiều lần thực hiện hoặc nhiều phiên bản kết quả theo quy trình của cơ sở; mỗi bản phải truy về đúng người bệnh, lượt và chỉ định.
- Một khoản viện phí phải truy được dịch vụ nào, lượt nào, bên nào chịu và các điều chỉnh liên quan.

Ví dụ: người bệnh `PAT-010` có `APT-N01` ở Nội và `APT-M01` ở Mắt. Sau tiếp nhận, cơ sở tạo `ENC-N01` và `ENC-M01`, liên kết qua `JRN-01`. Cả hai lượt vẫn thuộc cùng một hồ sơ người bệnh. Một chỉ định từ `ENC-N01` được thực hiện tại P201 không làm nó chuyển thành chỉ định của chuyên khoa Mắt chỉ vì bộ phận dịch vụ cũng phục vụ Mắt.

## 3. Cấu hình tổ chức và tài nguyên: một nguồn đúng, nhiều nơi sử dụng

### 3.1. Ma trận dùng chung

| Thành phần | Cách quản lý đề xuất cho tình huống | Điểm kiểm soát |
|---|---|---|
| Hồ sơ người bệnh | Hồ sơ chủ toàn cơ sở | Chống tạo trùng; phân quyền không theo việc hồ sơ “thuộc” quầy nào |
| Lịch bác sĩ | Một lịch tài nguyên cho mỗi người | Các chuyên khoa cùng kiểm tra lịch này |
| Phòng vật lý | Một mã phòng, phân ca sử dụng | Không sao chép P101 thành hai mã để đại diện hai chuyên khoa |
| Thiết bị DV01 | Một tài nguyên có năng lực và thời gian ngừng | Mọi lịch có nhu cầu DV01 đều tiêu thụ cùng năng lực |
| Danh mục dịch vụ | Mã dịch vụ ổn định; cấu hình nơi được yêu cầu, nơi được thực hiện | Không suy đơn vị thực hiện chỉ từ đơn vị yêu cầu |
| Giá và quyền lợi | Có phạm vi, điều kiện và thời gian hiệu lực | Lưu căn cứ áp dụng tại giao dịch, không sửa lịch sử khi đổi giá |
| Kho thuốc | Tồn kho theo kho, vị trí, lô và trạng thái hàng | Hai chuyên khoa không nhìn thấy hai bản “tồn kho chung” độc lập |
| Hàng đợi | Tách theo điểm phục vụ, có liên kết hành trình | Biết người bệnh đang ở đâu, không chỉ biết đã lấy bao nhiêu số |

Một nhân sự có thể có nhiều vai trò nhưng không vì vậy được vượt giới hạn thời gian làm việc. Một phòng có nhiều dịch vụ được phép thực hiện cũng không có nghĩa là phục vụ song song vô hạn.

### 3.2. Cấu hình có hiệu lực theo thời gian

Phân phòng, lịch nhân sự, dịch vụ được phép thực hiện, giá và quyền lợi đều có thể thay đổi. Cần lưu khoảng hiệu lực và người phê duyệt thay vì ghi đè một giá trị duy nhất.

Ví dụ, P101 được phân cho Nội từ 07:30 đến 11:30 và Mắt từ 13:00 đến 17:00. Lịch hẹn lúc 10:00 không được coi là hợp lệ cho Mắt chỉ vì sau này cấu hình hiện tại của phòng được đổi sang Mắt. Khi xem lại giao dịch, phải nhìn được căn cứ phân ca tại thời điểm đặt và các lần thay đổi sau đó.

Nếu phòng hoặc bác sĩ bị ngừng sử dụng, không xóa tài nguyên đã có lịch sử. Đánh dấu ngừng nhận mới, xác định các lịch tương lai bị ảnh hưởng và chuyển từng lịch theo quy trình có thông báo. Việc đổi danh mục không được âm thầm dời người bệnh.

### 3.3. Đổi phòng khác với đổi chuyên khoa

Ba yêu cầu bề ngoài giống nhau nhưng có tác động khác:

1. **Đổi vị trí phục vụ:** giữ lượt và chuyên khoa, thay phòng sau khi kiểm tra năng lực.
2. **Đổi người phục vụ:** giữ hoặc cập nhật phân công theo thẩm quyền; kiểm tra lịch nhân sự và lưu người cũ, người mới.
3. **Chuyển sang chuyên khoa khác:** tạo quan hệ chuyển tiếp giữa các lượt hoặc phân đoạn theo mô hình đã chốt; không xóa nguồn yêu cầu và các dịch vụ đã phát sinh.

Mỗi thay đổi cần xác định có phải thông báo lại thời gian, chuyển hàng đợi, điều chỉnh phí hay kiểm tra lại quyền lợi hay không.

## 4. Đặt lịch khi nhiều chuyên khoa tranh cùng năng lực

### 4.1. Đặt lịch là phép giao của các điều kiện

Một khung giờ chỉ được xác nhận khi đồng thời thỏa mãn:

- Cơ sở mở cửa và chuyên khoa có ca phục vụ.
- Nhân sự được phân công phù hợp và còn năng lực.
- Phòng, thiết bị và các tài nguyên bắt buộc đều sẵn sàng.
- Thời lượng phục vụ, thời gian chuẩn bị hoặc chuyển lượt theo cấu hình không gây xung đột.
- Lịch của chính người bệnh không vi phạm chính sách đặt đồng thời của cơ sở.

Trong tình huống này, DV01 và P201 là hai tài nguyên bắt buộc của một dịch vụ. Chỉ kiểm tra bác sĩ rảnh mà bỏ qua DV01 vẫn có thể gây trùng lịch. Ngược lại, có thiết bị rảnh không đồng nghĩa có nhân sự hoặc phòng đủ năng lực.

Các tài nguyên có năng lực lớn hơn một phải có quy tắc cộng tải riêng. Không dùng quy tắc “không được có bất kỳ lịch trùng giờ nào” cho một khu phục vụ được phép tiếp nhận nhiều người đồng thời.

### 4.2. Định nghĩa khoảng chiếm dụng rõ ràng

Với tài nguyên năng lực một, có thể dùng khoảng nửa mở `[bắt đầu, kết thúc)`. Hai khoảng chiếm dụng A và B xung đột khi:

```text
A.bắt_đầu < B.kết_thúc VÀ B.bắt_đầu < A.kết_thúc
```

Giả sử một lịch phục vụ từ 08:30 đến 09:00, cần thêm 5 phút chuyển lượt sau đó. Khoảng chiếm dụng DV01 là `[08:30, 09:05)`, không chỉ `[08:30, 09:00)`.

- Yêu cầu mới bắt đầu 08:45: xung đột.
- Yêu cầu mới bắt đầu 09:00: vẫn xung đột vì 5 phút chuyển lượt.
- Yêu cầu mới bắt đầu 09:05: không xung đột về DV01, nhưng vẫn phải kiểm tra các điều kiện còn lại.

Thời gian đệm trong ví dụ là dữ kiện cấu hình phục vụ kiểm thử, không phải tiêu chuẩn thực hành chuyên môn. Ngày, giờ và múi giờ cơ sở phải nhất quán; không so sánh chỉ chuỗi “08:30” khi hai lịch khác ngày hoặc khác địa điểm.

### 4.3. Kiểm tra đồng thời ở thời điểm xác nhận

Hai quầy có thể cùng nhìn thấy một ô trống trước khi bất kỳ quầy nào hoàn tất đặt. Vì vậy, kiểm tra trên màn hình chỉ mang tính tham khảo. Nghiệp vụ cần yêu cầu hệ thống:

1. Tạo yêu cầu giữ chỗ có hạn nếu quy trình cần bước xác nhận tiếp theo.
2. Kiểm tra lại toàn bộ tài nguyên bắt buộc ngay khi xác nhận.
3. Giữ chỗ hoặc xác nhận tất cả tài nguyên trong một thao tác nhất quán. Nếu một tài nguyên không còn, không để lại phần giữ chỗ thành công dở dang.
4. Trả kết quả rõ ràng cho quầy thua tranh chấp và đưa ra thời gian khác phù hợp.
5. Dùng mã yêu cầu duy nhất để thao tác thử lại không tạo thêm lịch hoặc thu thêm tiền.

Không cần mặc định một kỹ thuật lưu trữ cụ thể trong đặc tả nghiệp vụ. Điều cần kiểm chứng là kết quả: hai yêu cầu đồng thời cho cùng DV01 năng lực một không thể cùng trở thành lịch xác nhận chồng lấn.

Giữ chỗ hết hạn phải giải phóng năng lực. Hủy lịch cũng phải giải phóng đúng các phần chưa sử dụng. Với người đến muộn hoặc công việc kéo dài, cơ sở cần quy tắc xử lý ca sau, thay vì tự kéo dài lịch rồi coi xung đột là lỗi của người đặt tiếp theo.

### 4.4. Xử lý thiết bị hoặc phòng tạm ngừng

Khi DV01 được đánh dấu ngừng phục vụ từ 10:00 đến 12:00:

- Chặn lịch mới sử dụng DV01 trong khoảng đó.
- Liệt kê lịch xác nhận, giữ chỗ và người đang chờ có khả năng bị ảnh hưởng.
- Phân biệt việc chưa bắt đầu với đang thực hiện; người có thẩm quyền quyết định hướng xử lý vận hành.
- Chuyển lịch chỉ sau khi tài nguyên đích đã được kiểm tra; không xóa lịch cũ để che giấu gián đoạn.
- Liên kết thay đổi lịch với trạng thái chỉ định, tiền đã thu và việc thông báo cho người bệnh.

## 5. Tiếp nhận nhiều chuyên khoa mà không nhân đôi người bệnh

### 5.1. Nhận diện trước, tạo lượt sau

Tại quầy tiếp nhận, tìm hồ sơ theo các trường định danh được cơ sở chấp thuận; không dùng riêng tên hoặc số điện thoại làm bằng chứng đủ để gộp. Số điện thoại có thể được nhiều thành viên gia đình sử dụng. Hồ sơ không đủ giấy tờ vẫn cần cơ chế định danh tạm, được đánh dấu để xác minh sau, thay vì bịa thông tin cho qua bước bắt buộc.

Luồng tham chiếu:

```mermaid
flowchart TD
    A["Tìm hồ sơ người bệnh"] --> B["Xác minh người đến"]
    B --> C["Liên kết lịch hẹn nếu có"]
    C --> D["Kiểm tra hành chính và trạng thái quyền lợi"]
    D --> E["Tạo lượt theo chuyên khoa"]
    E --> F["Ghi nhận đã đến cơ sở"]
    F --> G{"Sẵn sàng tại điểm phục vụ?"}
    G -->|Có| H["Vào hàng đợi của điểm phục vụ"]
    G -->|Đang ở điểm khác| I["Ghi lý do chờ và phối hợp hành trình"]
    I --> G
```

Việc kiểm tra quyền lợi là bước nghiệp vụ hành chính và thanh toán. Không được suy kết quả chấp nhận cuối cùng chỉ từ việc người bệnh xuất trình một thông tin bảo hiểm. Cần lưu nguồn xác minh, phạm vi dịch vụ, thời điểm, phần được chấp nhận hoặc đang chờ và người xử lý ngoại lệ.

### 5.2. Gộp hồ sơ trùng phải giữ quan hệ và dấu vết

Giả sử `PAT-010` và `PAT-088` được xác định là cùng một người. `PAT-010` có lịch ở Nội, còn `PAT-088` đã có lượt ở Mắt và một khoản thu.

Quy trình gộp cần có:

1. Người đề nghị và bằng chứng xác minh; tạm khóa hoặc kiểm soát cập nhật trong lúc gộp.
2. Người có quyền duyệt gộp, độc lập với thao tác tạo hồ sơ thông thường khi cơ sở yêu cầu.
3. Lựa chọn hồ sơ chủ; giải quyết xung đột thông tin hành chính theo từng trường, không ghi đè mù quáng.
4. Liên kết lịch, lượt, chỉ định, kết quả, chứng từ và lịch sử cấp phát về hồ sơ chủ theo cách vẫn truy được mã cũ.
5. Duy trì nhật ký hồ sơ nguồn, hồ sơ đích, lý do, người duyệt, thời điểm và những liên kết đã đổi.
6. Kiểm tra lại các cảnh báo trùng lịch, quyền truy cập và thông báo sau gộp.

Gộp định danh không có nghĩa gộp hai lượt khám thành một, xóa một chỉ định giống tên hoặc cộng dồn mọi quyền lợi thành một gói. Chứng từ đã phát hành cần giữ thông tin lịch sử; nếu phải sửa thông tin trên chứng từ thì đi qua quy trình điều chỉnh tương ứng, không sửa âm thầm.

Sau gộp, hai lịch có thể mới lộ ra chồng lấn đối với cùng người. Hệ thống phải đưa vào danh sách cần xử lý, không tự hủy một lịch để làm dữ liệu “đẹp”. Trường hợp gộp sai cần có quy trình khắc phục được kiểm soát, xác định những giao dịch phát sinh sau gộp trước khi tách lại.

### 5.3. Hàng đợi theo điểm phục vụ, hành trình theo người bệnh

Một người có hai lượt không nên bị gọi đồng thời ở hai phòng mà không có thông tin phối hợp. Cần phân biệt:

- Đã đến cơ sở.
- Sẵn sàng tại điểm phục vụ.
- Đang được phục vụ ở điểm khác.
- Tạm vắng, hoãn hoặc đã rời cơ sở.

Nếu chuyên khoa Nội chuyển người bệnh sang P201, lượt Nội có thể ở trạng thái chờ công việc liên quan trong khi P201 có phiếu thực hiện riêng. Không đánh dấu lượt Nội là hoàn tất chỉ để cho phép tạo hàng đợi ở P201. Hàng đợi phải thể hiện lý do chờ và người chịu trách nhiệm xử lý, không chỉ một số thứ tự.

## 6. Chỉ định và kết quả của bộ phận dùng chung

### 6.1. Tách đơn vị yêu cầu với đơn vị thực hiện

Một chỉ định tối thiểu cần có mã người bệnh, lượt nguồn, người yêu cầu, đơn vị yêu cầu, dịch vụ, đơn vị dự kiến thực hiện, mức ưu tiên nếu có, trạng thái và căn cứ thu phí. Khi đổi đơn vị thực hiện, phải lưu lịch sử điều phối; không thay đổi nguồn yêu cầu.

Bộ phận chung nhận việc theo mã chỉ định và xác nhận đúng người, đúng lượt, đúng công việc. Với dữ liệu mẫu hoặc vật phẩm liên quan, phải truy được mã liên kết; không ghép kết quả chỉ bằng tên người bệnh hoặc thứ tự dòng trên một danh sách.

Ví dụ hai chuyên khoa cùng tạo hai chỉ định có cùng mã dịch vụ. Hệ thống nên cảnh báo khả năng trùng để người có thẩm quyền xem xét. Không tự động gộp chúng chỉ vì tên dịch vụ giống nhau. Nếu được phép sử dụng lại một kết quả, cần có quyết định và liên kết rõ tới chỉ định hoặc lượt sử dụng; tránh vừa tạo hai khoản thu vừa ghi nhận chỉ một lần thực hiện mà không có căn cứ.

### 6.2. Trạng thái chuyên môn và tài chính độc lập nhưng có ràng buộc

Một luồng nghiệp vụ có thể gồm:

```text
Chỉ định: Tạo → Chấp nhận → Xếp lịch/Chờ thực hiện → Đang thực hiện → Hoàn tất
                                     └→ Yêu cầu hủy → Hủy được duyệt
Kết quả:  Chưa có → Nháp → Chờ duyệt → Đã phát hành → Có phiên bản điều chỉnh
Tài chính: Chưa tính → Đã tính → Đã thu/ghi công nợ → Có điều chỉnh → Đã hoàn/đối trừ
```

Các nhãn cụ thể phụ thuộc cơ sở. Điểm quan trọng là không dùng một ô trạng thái “xong” cho cả ba luồng. Chỉ định đã thu tiền chưa chắc đã thực hiện; chỉ định hoàn tất chưa chắc bên bảo lãnh đã thanh toán.

Quy tắc cho phép bắt đầu dịch vụ khi chưa thu đủ tiền phải được cơ sở quyết định theo nhóm dịch vụ và loại người bệnh. Không tự đặt quy tắc cứng rằng mọi dịch vụ đều phải thu đủ mới thực hiện. Nếu cho phép ngoại lệ, cần người phê duyệt, lý do và khoản còn phải thu.

### 6.3. Điều chỉnh kết quả đã phát hành

Phần này chỉ mô tả quản lý tài liệu nghiệp vụ, không hướng dẫn tạo hay diễn giải kết quả chuyên môn.

Khi kết quả `RES-01`, phiên bản 1 đã phát hành, việc chỉnh sửa cần:

- Một yêu cầu điều chỉnh có lý do và người đề nghị.
- Người có quyền lập bản sửa và người có quyền duyệt theo quy trình.
- Phiên bản mới liên kết với phiên bản cũ; bản cũ vẫn được lưu và có nhãn đã được thay thế khi phù hợp.
- Thời điểm duyệt, phát hành và thông tin phiên bản đang có hiệu lực.
- Dấu vết người đã truy cập hoặc nhận bản cũ nếu hệ thống có theo dõi, cùng việc thông báo tới các bên sử dụng kết quả theo chính sách cơ sở.

Một lượt của chuyên khoa khác đang tham chiếu kết quả phải nhìn thấy cảnh báo phiên bản đã đổi. Bản in hoặc tệp đã gửi ra ngoài không tự biến mất khi cơ sở phát hành bản mới, vì vậy quy trình cần theo dõi việc gửi lại hoặc thông báo, không chỉ đổi một cờ trong cơ sở dữ liệu.

Không cho phép quầy tiếp nhận sửa nội dung kết quả để sửa lỗi tên người bệnh. Lỗi định danh và lỗi nội dung có phạm vi xử lý khác nhau, nhưng đều phải giữ dấu vết. Không chuyển kết quả sang người khác bằng cách đổi tên trên bản hiển thị.

## 7. Kho thuốc dùng chung và cấp phát theo nguồn yêu cầu

Kho dùng chung cần quản lý tồn thực ở một nguồn thống nhất. Chuyên khoa có thể xem khả năng đáp ứng theo quyền, nhưng không được mỗi nơi giữ một số tồn “của riêng mình” rồi cùng trừ hàng thực tế.

Ở mức nghiệp vụ, cần phân biệt:

- **Yêu cầu cấp phát:** còn chờ xác nhận và có thể thay đổi trong phạm vi được phép.
- **Giữ hàng:** giảm lượng còn có thể hứa cấp nhưng chưa đồng nghĩa hàng đã ra khỏi kho.
- **Đã cấp:** có giao dịch xuất, người giao nhận và liên kết với lượt, nguồn yêu cầu.
- **Hoàn trả:** là giao dịch riêng, có điều kiện tiếp nhận và xác định hàng có được trở lại lượng sẵn sàng cấp hay không.

Ví dụ kho có 10 đơn vị hàng đủ điều kiện cấp. Hai quầy cùng yêu cầu 7 và 6 đơn vị thì không thể xác nhận cả hai như thể còn 13 đơn vị. Cơ sở phải chốt quy tắc giữ hàng, thời hạn giữ, cấp một phần và xử lý phần thiếu. Đây là bài toán phân bổ tồn kho, không phải chỉ định loại thuốc hay liều dùng.

Hủy lượt khám không tự đảo giao dịch xuất thuốc đã hoàn tất. Nếu có hoàn trả, phải xác minh trạng thái hàng và chứng từ liên quan theo quy trình cơ sở. Việc điều chỉnh tiền và việc nhận lại hàng là hai thao tác liên quan nhưng không thay thế cho nhau.

## 8. Viện phí dùng chung nhưng trách nhiệm chi trả phải tách rõ

### 8.1. Tách các trục khi ghi nhận tiền

Mỗi dòng phí cần phân biệt:

1. Dịch vụ hoặc hàng hóa tạo ra khoản phí.
2. Lượt và chuyên khoa nguồn.
3. Đơn vị thực hiện, đơn vị ghi nhận doanh thu hoặc xuất chứng từ.
4. Giá, giảm trừ hợp lệ và số tiền sau điều chỉnh.
5. Bên chịu tiền: người bệnh, bên bảo hiểm/bảo lãnh hoặc bên khác theo thỏa thuận.
6. Trạng thái quyền lợi: dự kiến, đã xác minh, được chấp nhận, bị từ chối hoặc chờ đối chiếu.
7. Trạng thái thanh toán: chưa thu, đã thu, còn nợ, đã hoàn hoặc đã đối trừ.

Số tiền phân cho một bên không có nghĩa bên đó đã trả. “Được bảo lãnh 120.000 đồng” khác “đã nhận 120.000 đồng”. Các khoản tạm tính cũng không nên hiển thị như quyền lợi chắc chắn khi chưa được xác minh.

### 8.2. Ví dụ phân bổ trong một hành trình

Giả định cơ sở đã xác minh một thỏa thuận chi trả giả lập. Không suy rộng các tỷ lệ dưới đây thành quyền lợi bảo hiểm thực tế. Tất cả số tiền tính bằng đồng Việt Nam.

| Dòng | Nguồn | Giá sau giảm trừ | Người bệnh chịu | Bên bảo lãnh chịu |
|---|---|---:|---:|---:|
| Khám Nội | `ENC-N01` | 200.000 | 80.000 | 120.000 |
| Khám Mắt | `ENC-M01` | 250.000 | 100.000 | 150.000 |
| Dịch vụ tại P201 | `ORD-201`, nguồn `ENC-N01` | 300.000 | 180.000 | 120.000 |
| Dịch vụ xét nghiệm | `ORD-L01`, nguồn `ENC-M01` | 150.000 | 100.000 | 50.000 |
| **Tổng** | | **900.000** | **460.000** | **440.000** |

Quầy có thể thu một lần 460.000 đồng của người bệnh trong phạm vi cùng đơn vị thu phí đã xác định, nhưng từng khoản vẫn phải được phân bổ tới dòng dịch vụ. Phần 440.000 đồng là trách nhiệm của bên bảo lãnh theo giả định, còn trạng thái đã trả hay chưa phải theo chứng từ đối chiếu riêng.

Không sao chép một dòng dịch vụ dùng chung vào cả hai lượt để làm báo cáo chuyên khoa. Nếu cần phân tích mức sử dụng của từng đơn vị, dùng nguồn yêu cầu hoặc cơ chế phân bổ quản trị có công thức rõ, không tạo thêm một khoản phải thu của người bệnh.

### 8.3. Hủy dịch vụ đã thu tiền

Tiếp tục ví dụ trên: đã thu 460.000 đồng từ người bệnh; phần bảo lãnh chưa nhận tiền. `ORD-201` chưa bắt đầu thực hiện, và cơ sở duyệt hủy toàn bộ dịch vụ 300.000 đồng, không áp dụng phí hủy trong tình huống này.

Trình tự cần kiểm soát:

1. Nhận yêu cầu hủy và lý do; xác minh đúng dòng dịch vụ, trạng thái thực hiện và khoản đã thu.
2. Người có quyền duyệt kiểm tra các ràng buộc, bao gồm công việc đã bắt đầu hay có chi phí không hoàn lại theo chính sách đã thỏa thuận.
3. Chặn bắt đầu thực hiện đối với chỉ định đã được duyệt hủy, giải phóng chỗ giữ và tài nguyên chưa dùng.
4. Lập điều chỉnh viện phí liên kết với dòng gốc: giảm 300.000 đồng, gồm 180.000 đồng của người bệnh và 120.000 đồng của bên bảo lãnh.
5. Ghi nhận nghĩa vụ hoàn 180.000 đồng cho người bệnh và thực hiện theo phương thức được phép; giảm công nợ hoặc quyền lợi đang ghi nhận của bên bảo lãnh 120.000 đồng.
6. Đối chiếu và đóng yêu cầu chỉ khi các bước cần thiết hoàn tất. Không đồng nhất “đã duyệt hoàn” với “đã hoàn thành công”.

Sau điều chỉnh:

```text
Giá trị dịch vụ còn hiệu lực = 900.000 − 300.000 = 600.000
Người bệnh còn chịu         = 460.000 − 180.000 = 280.000
Bên bảo lãnh còn chịu       = 440.000 − 120.000 = 320.000
Kiểm tra                   = 280.000 + 320.000 = 600.000
Tiền thu ròng người bệnh   = thu 460.000 − hoàn thành công 180.000 = 280.000
```

Chứng từ thu ban đầu không bị xóa. Điều chỉnh và hoàn tiền là các bản ghi liên kết. Nếu lệnh hoàn bị lỗi, hệ thống phải thể hiện khoản còn phải hoàn 180.000 đồng, không báo rằng người bệnh đã nhận. Khi thao tác thử lại hoặc nhận thông báo thanh toán lặp, chỉ được tạo một khoản hoàn thực sự cho cùng nghĩa vụ.

Nếu bên bảo lãnh đã thanh toán trước khi hủy, xử lý hoàn hoặc đối trừ cho bên đó theo thỏa thuận, không tự chuyển phần 120.000 đồng sang người bệnh. Nếu quyền lợi bị từ chối sau đó, phải có bước xác định trách nhiệm và thông báo phù hợp; không âm thầm đẩy công nợ qua một lượt khác.

## 9. Quyền truy cập và trách nhiệm tại điểm giao nhau

### 9.1. Ma trận quyền tham chiếu

| Vai trò | Phạm vi cần có | Giới hạn quan trọng |
|---|---|---|
| Tiếp nhận | Tìm hồ sơ, cập nhật hành chính theo quyền, đặt lịch, tạo lượt, xem trạng thái phục vụ | Không sửa nội dung kết quả; không mặc định xem toàn bộ ghi nhận chuyên môn |
| Nhân sự chuyên khoa | Lượt được phân công, chỉ định liên quan, dữ liệu cần cho công việc được cho phép | Không tự có quyền mọi hồ sơ chỉ vì cùng cơ sở |
| Bộ phận dịch vụ chung | Chỉ định được giao, định danh cần thiết, phiếu thực hiện, lập kết quả theo quyền | Không xem dữ liệu tài chính hoặc ghi nhận không liên quan nếu không cần |
| Người duyệt kết quả | Duyệt và phát hành trong phạm vi được phân công | Không ghi đè bản đã phát hành mà bỏ lịch sử |
| Thu ngân | Dòng phí, phân bổ bên trả, thu, đề nghị hoàn, tình trạng phục vụ cần thiết | Không cần đọc toàn bộ nội dung kết quả để thu phí |
| Đối chiếu bảo lãnh | Căn cứ quyền lợi, hồ sơ thanh toán cần thiết, công nợ liên quan | Không được xuất toàn bộ hồ sơ cho bên ngoài chỉ vì có quyền đối chiếu |
| Quản lý vận hành | Năng lực, hàng đợi, ngoại lệ, số liệu tổng hợp | Quyền quản lý không tự thay thế quyền xem chi tiết chuyên môn |
| Quản trị cấu hình | Danh mục, lịch tài nguyên, phân quyền theo thẩm quyền | Quyền cấu hình không mặc nhiên cấp quyền đọc nội dung hồ sơ |

Đây là ma trận khởi điểm để cơ sở xác nhận, không phải bộ quyền pháp lý áp dụng sẵn. Quyền nên xét đồng thời vai trò, cơ sở, đơn vị, quan hệ với lượt và loại dữ liệu. Việc chuyển chuyên khoa cần cập nhật quan hệ phân công, không cấp quyền toàn cơ sở cho tiện.

### 9.2. Hành động nhạy cảm cần kiểm soát riêng

Gộp hồ sơ, đổi liên kết định danh, hủy dịch vụ đã thu, hoàn tiền và điều chỉnh kết quả đã phát hành cần quyền riêng. Có thể áp dụng người lập và người duyệt khác nhau theo mức rủi ro của cơ sở. Không dùng tài khoản chung của quầy vì sẽ không xác định được người thực hiện.

Nhật ký hữu ích phải trả lời được: ai, làm gì, trên đối tượng nào, trước và sau ra sao, lúc nào, lý do gì, ai duyệt và giao dịch nào bị ảnh hưởng. Quyền sửa hồ sơ không bao gồm quyền sửa nhật ký. Quyền xem, xuất dữ liệu và chia sẻ dữ liệu ra ngoài cũng cần được xét riêng; không mặc định người xem trên màn hình được tải tất cả xuống máy.

Các truy cập ngoại lệ nếu có phải theo cơ chế được cơ sở phê duyệt, có lý do, thời hạn và hậu kiểm. Không giải quyết thiếu quyền bằng cách để nhân viên mượn tài khoản của chuyên khoa khác.

## 10. Theo dõi vận hành mà không đếm trùng

Một bảng điều hành đa chuyên khoa nên phân biệt rõ đơn vị đếm:

| Chỉ số | Định nghĩa cần chốt | Nguy cơ nếu chỉ cộng theo chuyên khoa |
|---|---|---|
| Người bệnh đến trong ngày | Số hồ sơ chủ khác nhau có ít nhất một lượt đã tiếp nhận trong ngày | Một người khám hai khoa bị đếm thành hai người |
| Số lượt khám | Số lượt theo mô hình đã chọn, có tiêu chí loại lượt hủy | Nhầm số người với số lượt |
| Số lần thực hiện dịch vụ | Đếm phiếu thực hiện hợp lệ, tách làm lại và hủy | Đếm cả chỉ định chưa thực hiện |
| Mức sử dụng DV01 | Thời gian sử dụng theo định nghĩa / thời gian khả dụng của cùng tài nguyên | Cộng tỷ lệ riêng của hai khoa thành trên 100% |
| Thời gian chờ | Từ mốc sẵn sàng tại điểm phục vụ tới bắt đầu thực hiện | Gộp cả thời gian người bệnh đang ở phòng khác vào lỗi của điểm phục vụ |
| Tiền thu ròng | Tiền thực nhận trừ tiền đã hoàn thành công trong phạm vi báo cáo | Coi công nợ bảo lãnh là tiền đã thu |
| Nghĩa vụ còn phải hoàn | Khoản hoàn được duyệt trừ khoản đã hoàn thành công | Đóng yêu cầu dù lệnh hoàn còn lỗi |

Cần chọn rõ thời điểm chốt số liệu, múi giờ, nguồn dữ liệu và cách phản ánh giao dịch điều chỉnh. Ví dụ báo cáo theo ngày thực hiện khác báo cáo theo ngày thu tiền. Một chỉ định từ Nội được thực hiện ở bộ phận chung có thể xuất hiện trong cả hai góc nhìn quản trị nhưng tổng hợp toàn cơ sở không được tính hai lần.

Các ngoại lệ đáng theo dõi gồm: lịch xác nhận chồng tài nguyên, người bệnh bị gọi đồng thời, chỉ định đã hủy vẫn được thực hiện, kết quả gắn sai lượt, hoàn tiền chưa xong và hồ sơ nghi trùng chưa được xử lý. Mỗi ngoại lệ cần có người chịu trách nhiệm và hạn xử lý do cơ sở xác định.

## 11. Các câu hỏi phải chốt với cơ sở trước khi thiết kế chi tiết

- Phạm vi hồ sơ chủ là một chi nhánh, toàn chuỗi hay từng đơn vị độc lập? Ai được xác minh và gộp hồ sơ?
- Một hành trình qua hai chuyên khoa sinh những lượt hoặc phân đoạn nào? Ai chịu trách nhiệm đóng từng phần?
- Những tài nguyên nào bắt buộc cho mỗi dịch vụ; năng lực, thời gian đệm, giữ chỗ và quy tắc xử lý chậm là gì?
- Cùng người bệnh có được giữ nhiều lịch chồng nhau không; cảnh báo nào chỉ để biết và trường hợp nào phải chặn?
- Chỉ định trùng được cảnh báo, phê duyệt sử dụng lại kết quả hay tạo mới trong những trường hợp nào? Ai có thẩm quyền quyết định?
- Khi dịch vụ bị hủy, những bước nào thuộc chuyên khoa, bộ phận thực hiện, thu ngân, kho và bên bảo lãnh? Bước nào phải chờ xác nhận ngoài hệ thống?
- Khoản nào người bệnh chịu, khoản nào còn chờ bên khác chấp nhận, ai xử lý khi quyền lợi thay đổi? Đã phân trách nhiệm có khác đã nhận tiền trên giao diện không?
- Ai được xem, sửa, duyệt, in, xuất và chia sẻ từng loại dữ liệu? Việc điều chỉnh kết quả hoặc định danh có thông báo tới những nơi đã sử dụng không?
- Báo cáo tính theo người, lượt, chỉ định, lần thực hiện hay giao dịch tiền? Điều chỉnh được phản ánh theo ngày nào?

## Sản phẩm mẫu: quy tắc vận hành cho hành trình JRN-01

### Kịch bản đầu-cuối và dữ kiện

Dùng cơ sở An Bình, cùng đơn vị thu phí và đúng bốn dòng tiền tại mục 8.2. Đây là một kịch bản nối các đối tượng đã giới thiệu, không cộng vào các bài thực hành độc lập bên dưới.

1. Ngày giả lập 18/08/2030, `PAT-010` có `APT-N01` tại P101 lúc 08:00–08:20 và `APT-M01` tại P102 lúc 09:30–09:50. Lịch nhân sự hợp lệ, không có xung đột của người bệnh. Tiếp nhận tạo hai lượt riêng `ENC-N01`, `ENC-M01` khi người bệnh được tiếp nhận cho từng chuyên khoa, cùng nhóm `JRN-01`.
2. `ENC-N01` phát sinh `ORD-201`, dự kiến dùng P201 và DV01 từ 10:30–11:00, giữ tới 11:05. `ENC-M01` phát sinh `ORD-L01`, dự kiến thực hiện tại tổ xét nghiệm lúc 10:10–10:25. Trong kịch bản này tài nguyên không có thời gian ngừng; các lịch thực hiện đều được kiểm tra hợp lệ. Sau khi đủ bốn dòng phí, người bệnh nộp tổng cộng 460.000 đồng lúc 09:55, được phân bổ đúng bốn dòng; bên bảo lãnh còn chưa thanh toán 440.000 đồng.
3. Lúc 10:00, trước khi bắt đầu `ORD-201`, người có quyền duyệt hủy toàn bộ, không phí hủy. Hệ thống chặn thực hiện, giải phóng cả P201 và DV01, lập điều chỉnh 300.000 đồng. Lệnh hoàn 180.000 đồng cho người bệnh thất bại rồi được thử lại thành công; cùng thông báo thành công đến hai lần.
4. `ORD-L01` được thực hiện và phát hành `RES-L01` bản 1. Lượt Nội có quyền tham chiếu. Sau yêu cầu điều chỉnh được chấp thuận, người có quyền lập bản 2, duyệt rồi phát hành; bản 1 được giữ và đánh dấu đã được thay thế. Không mô tả nội dung chuyên môn của kết quả.
5. Các lượt kết thúc phục vụ khi công việc liên quan đã được xử lý theo quy trình. Hồ sơ tài chính vẫn mở công nợ bảo lãnh 320.000 đồng, không tự coi là đã thu vì các lượt đã đóng.

### Sản phẩm đầu ra: bộ tiêu chí nghiệm thu

| Mã | Cho trước (Given) | Khi (When) | Kết quả bắt buộc (Then) |
|---|---|---|---|
| AC-01 | P201, DV01 và nhân sự đủ năng lực trong khoảng yêu cầu | Xác nhận lịch thực hiện của `ORD-201` | Giữ đủ tài nguyên tới 11:05 trong một kết quả nhất quán; thiếu một tài nguyên thì không xác nhận dở dang |
| AC-02 | Hai lịch đã xác nhận, cùng `PAT-010` | Tiếp nhận từng chuyên khoa | Tạo hai lượt có mã riêng, cùng hồ sơ chủ và nhóm `JRN-01`; không tạo người bệnh thứ hai |
| AC-03 | Chỉ định do hai lượt khác nhau yêu cầu | Bộ phận dùng chung nhận việc | Mỗi chỉ định giữ lượt và đơn vị yêu cầu, đồng thời ghi đơn vị thực hiện riêng; không nhân đôi dòng phí khi hai khoa tham chiếu |
| AC-04 | `ORD-201` chưa thực hiện, đã được duyệt hủy | Điều chỉnh phí và gửi lệnh hoàn | Dòng gốc còn nguyên; giảm 180.000 đồng phần người bệnh và 120.000 đồng phần bảo lãnh; chưa hoàn thành công thì nghĩa vụ hoàn còn mở |
| AC-05 | Cùng nghĩa vụ hoàn 180.000 đồng | Thử lại và nhận thông báo thành công lặp | Chỉ một khoản hoàn thành công, thu ròng người bệnh 280.000 đồng; không giải phóng tài nguyên hoặc hoàn tiền lần hai |
| AC-06 | `RES-L01` bản 1 đã phát hành | Lập nháp bản 2 rồi duyệt, phát hành | Trong lúc bản 2 còn nháp, bản 1 vẫn hiệu lực; sau phát hành, hiển thị bản 2 cùng quan hệ thay thế, người duyệt, lý do và thời điểm |
| AC-07 | Tiếp nhận không có quyền sửa kết quả, thu ngân không có quyền xem nội dung kết quả | Hai vai trò thử thao tác ngoài quyền | Từ chối đúng hành động, ghi nhật ký quyết định truy cập; không cấp rộng quyền chỉ vì dùng chung cơ sở |
| AC-08 | Phục vụ đã kết thúc, bảo lãnh chưa trả | Chốt báo cáo hành trình | Hai lượt đã kết thúc phục vụ; giá trị còn hiệu lực 600.000 đồng, người bệnh chịu 280.000 đồng, bảo lãnh chịu và còn nợ 320.000 đồng |

**Trạng thái bàn giao cuối cùng:**

| Đối tượng | Dữ liệu đầu ra cần đối chiếu |
|---|---|
| Hồ sơ và lượt | Một `PAT-010`, hai lượt `ENC-N01`, `ENC-M01`, một nhóm `JRN-01`; lịch hẹn vẫn giữ mã riêng |
| `ORD-201` | Hủy được duyệt; nguồn `ENC-N01`; không có phiếu thực hiện hoàn tất; cả hai tài nguyên đã được giải phóng |
| `ORD-L01` | Hoàn tất; nguồn `ENC-M01`; có phiếu thực hiện tại tổ xét nghiệm và kết quả liên kết đúng người |
| `RES-L01` | Bản 2 phát hành có hiệu lực; bản 1 còn lịch sử; lượt tham chiếu nhận biết bản mới và có danh sách xử lý bản đã gửi |
| Viện phí | Tổng còn hiệu lực 600.000 = 280.000 + 320.000; thu 460.000, hoàn thành công 180.000; công nợ bảo lãnh 320.000 |
| Nhật ký | Liên kết yêu cầu hủy, người duyệt, điều chỉnh, nghĩa vụ hoàn, giao dịch hoàn; liên kết yêu cầu điều chỉnh và hai phiên bản kết quả |

### Vì sao chọn thiết kế này?

- **Một tài nguyên thật, một năng lực:** Hai chuyên khoa cùng đọc và giữ trên cùng mã P201, DV01 để không bán cùng một năng lực hai lần.
- **Liên kết thay vì sao chép:** Lượt nguồn giữ trách nhiệm yêu cầu; bộ phận thực hiện nhận việc mà không làm đổi chuyên khoa nguồn. Kết quả được tham chiếu có kiểm soát để tránh thu và đếm trùng.
- **Tách nghĩa vụ khỏi dòng tiền:** Phân bổ bên chịu, điều chỉnh và hoàn là các bản ghi khác nhau, vì lỗi hoàn không làm mất nghĩa vụ trả lại người bệnh.
- **Phiên bản và quyền riêng:** Bản nháp không thay thế bản đã phát hành; quyền sửa hành chính không cho phép sửa kết quả. Nhờ vậy hai khoa biết mình đang dùng bản nào và ai đã duyệt.

Nhánh lỗi hoàn và thông báo lặp là ngoại lệ bắt buộc trong AC-04, AC-05. Nếu dịch vụ đã bắt đầu trước khi yêu cầu hủy tới, không áp dụng tự động quy tắc “chưa thực hiện, hoàn toàn bộ” của mẫu: chuyển người có thẩm quyền xác minh trạng thái và phương án điều chỉnh, giữ yêu cầu ở trạng thái chờ xử lý, không xóa giao dịch.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tạo `DV01-Nội` và `DV01-Mắt` cho cùng một thiết bị | Mỗi khoa thấy thiết bị rảnh và cùng xác nhận lịch chồng | Một mã `DV01`, nhiều liên kết đơn vị sử dụng; kiểm tra tải tổng tại thời điểm xác nhận |
| Xác nhận lịch là tự tính một lượt đã phục vụ | Nhầm cam kết thời gian với việc người bệnh thực sự được tiếp nhận; tăng sai số lượt | Giữ trạng thái APT riêng; chỉ ghi nhận ENC theo mốc tiếp nhận đã thống nhất và loại lượt hủy khỏi chỉ số tương ứng |
| Gộp `PAT-010`, `PAT-088` vì trùng điện thoại | Dùng thông tin liên hệ thay bằng chứng định danh; có thể trộn dữ liệu hai người | Chuyển nghi trùng sang xác minh; chỉ gộp sau duyệt, giữ mã nguồn và liên kết lịch sử |
| Đổi khoa nguồn của chỉ định thành bộ phận thực hiện | Mất trách nhiệm yêu cầu, báo cáo nguồn và căn cứ tiền | Giữ `requesting_unit` và `performing_unit` riêng; điều phối nơi thực hiện không sửa lượt nguồn |
| Sửa trực tiếp bản kết quả đã phát hành | Hai khoa hoặc bản tải về dùng nội dung khác nhau nhưng cùng nhãn phiên bản | Lập yêu cầu điều chỉnh và bản mới có duyệt; giữ bản cũ, quan hệ thay thế và theo dõi thông báo |
| Hủy dịch vụ đã thu bằng cách xóa dòng phí | Mất căn cứ thu, bỏ sót nghĩa vụ hoàn hoặc gửi hoàn hai lần khi thử lại | Tạo điều chỉnh liên kết dòng gốc, một nghĩa vụ hoàn có mã riêng; đối chiếu giao dịch thành công trước khi đóng |
| Hiển thị “đã thu” cho 440.000 đồng được bảo lãnh | Đồng nhất trách nhiệm chi trả với tiền thực nhận; báo cáo thu ròng sai | Hiển thị riêng số bên bảo lãnh chịu, số đã nhận và công nợ; kiểm tra theo chứng từ thanh toán |
| Cấp mọi nhân viên quyền xem, xuất toàn bộ kết quả | Dùng chung cơ sở bị hiểu thành chung quyền, làm lộ dữ liệu không cần cho công việc | Kiểm thử quyền theo vai trò, đơn vị, lượt và loại dữ liệu; tách xem, xuất, sửa, duyệt và ghi nhật ký từ chối |

## Bài thực hành

Các bài độc lập, trừ khi đề nói rõ dùng tiếp dữ kiện; không cộng tiền hoặc năng lực giữa các bài. Làm theo thứ tự từ phân loại đối tượng tới xử lý ngoại lệ liên đơn vị.

### Bài 1. Phân loại đối tượng và đơn vị đếm

Dữ liệu độc lập: `PAT-B01` có `APT-B11` ở Nội và `APT-B12` ở Mắt. Chỉ `APT-B11` được tiếp nhận thành `ENC-B11`. `ORD-B11` thuộc lượt này, được thực hiện ở bộ phận chung và có `RES-B11` bản 1 đã phát hành. `APT-B12` bị hủy trước tiếp nhận.

Lập bảng liên kết sáu mã trên, nêu số người bệnh, lịch hẹn, lượt, chỉ định và kết quả. Chỉ ra đối tượng nào chứng minh việc đã thực hiện và vì sao lịch Mắt không được tính thành lượt đã phục vụ.

### Bài 2. Hai quầy tranh cùng tài nguyên

Ngày giả lập 18/08/2030 tại An Bình, DV01 và P201 có năng lực một. Mọi dịch vụ được xét trong ca này cần cả hai tài nguyên. `APT-A` đã xác nhận phục vụ 08:30–09:00 và giữ cả hai tới 09:05 do thời gian chuyển lượt. Quầy Nội đề nghị `APT-B` lúc 08:45–09:15. Quầy Mắt đề nghị `APT-C` lúc 09:00–09:30. Sau đó hai quầy đồng thời đề nghị hai lịch khác nhau cùng bắt đầu 09:05, chưa có lịch nào khác và các điều kiện nhân sự đều hợp lệ.

Hãy xác định lịch nào bị chặn, kết quả hợp lệ của tranh chấp cuối và thông tin cần lưu để chứng minh không đặt trùng. Làm thêm biến thể trong đó một quầy thử lại cùng mã yêu cầu sau khi mất kết nối.

Đầu ra: bảng chấp nhận hoặc từ chối theo từng khoảng giờ, kết quả hai yêu cầu đồng thời và danh sách trường nhật ký cho nhánh thử lại.

### Bài 3. Gộp hồ sơ sau khi đã có nhiều lượt

`PAT-010` và `PAT-088` có cùng số điện thoại nhưng chưa đủ căn cứ kết luận cùng người. `PAT-010` có `APT-N01`; `PAT-088` có `ENC-M01`, `ORD-L01` và một chứng từ thu. Trong nhánh thứ hai của ca, người có quyền đã xác minh đủ căn cứ đây là cùng người và duyệt dùng `PAT-010` làm hồ sơ chủ.

Hãy mô tả khác biệt giữa hai nhánh, các đối tượng phải giữ lại, dữ liệu cần truy vết và cách xử lý nếu sau gộp phát hiện hai lịch chồng thời gian của người bệnh.

Đầu ra: bảng hai nhánh chưa đủ căn cứ và đã duyệt gộp; danh sách liên kết giữ lại; danh sách ngoại lệ và người phụ trách xử lý sau gộp.

### Bài 4. Hai chuyên khoa cùng dùng kho

Tồn sẵn sàng cấp là 10 đơn vị hàng. Hai quầy đồng thời gửi hai yêu cầu xác nhận độc lập, lần lượt cần 7 và 6 đơn vị. Cơ sở không cho âm kho; giữ hàng hợp lệ làm giảm số còn sẵn sàng hứa cấp. Một trong hai yêu cầu sau đó bị hủy trước khi xuất.

Hãy xác định điều kiện không được vi phạm, cách giải phóng lượng giữ và vì sao hủy một lượt có hàng đã xuất không thể xử lý giống nhánh chưa xuất. Không lựa chọn thuốc hay đề xuất cách sử dụng thuốc.

Đầu ra: bảng tồn thực, lượng giữ và lượng còn có thể hứa cấp ở mỗi bước; tách nhánh hủy trước xuất và hoàn trả sau xuất.

### Bài 5. Hủy dịch vụ dùng chung đã thu tiền

Dùng đúng bốn dòng phí ở mục 8.2. Người bệnh đã nộp 460.000 đồng, bên bảo lãnh chưa trả. Chỉ định tại P201 giá 300.000 đồng chưa bắt đầu và được duyệt hủy toàn bộ, không có phí hủy. Lệnh hoàn lần đầu 180.000 đồng báo lỗi, lần thử lại thành công. Sau đó hệ thống nhận lại cùng thông báo thành công một lần nữa.

Hãy tính trách nhiệm cuối cùng của từng bên, phân biệt trạng thái sau lần lỗi với sau lần thành công và nêu cách kiểm chứng không hoàn hai lần. Xác định chỉ định có được bắt đầu lại sau duyệt hủy không.

Đầu ra: bảng đối chiếu phần từng bên chịu, thu ròng và khoản còn phải hoàn ở ba thời điểm lỗi, thành công và thông báo lặp; kèm điều kiện chặn thực hiện.

### Bài 6. Điều chỉnh kết quả đang được hai khoa sử dụng

`RES-L01` phiên bản 1 của `ORD-L01` đã phát hành, thuộc `ENC-M01`. `ENC-N01` đã được phép tham chiếu kết quả này. Một người dùng tại tiếp nhận đề nghị sửa trực tiếp bản đã phát hành. Sau đó người có thẩm quyền xác nhận cần lập bản điều chỉnh, nhưng bản điều chỉnh mới chỉ ở trạng thái nháp.

Hãy xác định hành động bị từ chối, phiên bản có hiệu lực ở từng thời điểm, các liên kết phải giữ và thông tin phải xuất hiện khi phiên bản 2 được duyệt, phát hành. Xét thêm người đã tải bản 1 trước đó.

Đầu ra: ma trận hành động được phép hoặc bị từ chối, bảng hiệu lực bản 1/bản 2 và danh sách liên kết, nhật ký, thông báo cần bàn giao.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** Có một người bệnh, hai lịch hẹn, một lượt, một chỉ định và một kết quả với một phiên bản được nêu. Hai APT cùng liên kết `PAT-B01`; `APT-B11` liên kết `ENC-B11`; `ORD-B11` thuộc `ENC-B11`; `RES-B11` truy về `ORD-B11`. Lịch Mắt bị hủy không tạo lượt trong dữ kiện. Đối chiếu phiếu thực hiện với chỉ định và kết quả đã phát hành để chứng minh công việc; riêng lịch xác nhận hoặc tiền đã thu không đủ chứng minh đã thực hiện.

2. **Bài 2:** `APT-B` và `APT-C` đều chồng khoảng chiếm dụng của `APT-A`. Trong tranh chấp lúc 09:05, tối đa một lịch có thể được xác nhận nếu hai lịch dùng cùng tài nguyên năng lực một. Lịch còn lại phải nhận kết quả hết chỗ và không để lại giữ chỗ rác. Lưu mã yêu cầu, lịch, tài nguyên, khoảng giữ, trạng thái, thời điểm xác nhận và người thao tác. Thử lại cùng mã yêu cầu phải trả lại kết quả của một giao dịch, không tạo lịch mới.

3. **Bài 3:** Chỉ trùng số điện thoại thì chưa được gộp. Khi đã xác minh và duyệt, hồ sơ chủ liên kết được mọi đối tượng nguồn nhưng các lịch, lượt, chỉ định và chứng từ vẫn giữ định danh, lịch sử. Mã hồ sơ cũ còn truy được qua liên kết gộp. Hai lịch chồng thời gian trở thành ngoại lệ cần xử lý, không bị tự xóa. Kiểm tra lại quyền truy cập vì hồ sơ hợp nhất chứa dữ liệu trước đó nằm ở hai nguồn. Nhật ký phải có hồ sơ nguồn/đích, căn cứ, người đề nghị, người duyệt, thời điểm và liên kết đã đổi; người điều phối lịch được cơ sở phân công xử lý xung đột, người quản lý định danh xử lý sai lệch hồ sơ.

4. **Bài 4:** Tổng giữ hàng hợp lệ không vượt 10 đơn vị. Nếu yêu cầu 7 đơn vị được xác nhận trước, còn 3 đơn vị có thể hứa cấp; yêu cầu 6 không thể tự động được xác nhận toàn bộ. Thứ tự hoặc chính sách ưu tiên do cơ sở quyết định, có thể cho cấp một phần nếu được phép. Hủy trước xuất giải phóng đúng lượng giữ còn hiệu lực, một lần duy nhất. Hàng đã xuất cần giao dịch hoàn trả được kiểm soát, không đơn thuần tăng tồn vì lượt đổi trạng thái. Nhánh chọn yêu cầu 7 đơn vị trước: ban đầu tồn thực 10, giữ 0, sẵn sàng 10; sau giữ: tồn thực 10, giữ 7, sẵn sàng 3; sau hủy giữ 7 trước xuất: tồn thực 10, giữ 0, sẵn sàng 10. Nếu chọn yêu cầu 6 trước thì lượng giữ là 6 và còn sẵn sàng 4; phải công bố nhánh chọn, không ghép hai nhánh.

5. **Bài 5:** Tổng sau điều chỉnh là 600.000 đồng; người bệnh chịu 280.000 đồng và bên bảo lãnh chịu 320.000 đồng. Sau lỗi hoàn, khoản phải hoàn 180.000 đồng vẫn mở; không được tính như tiền đã trả lại. Sau thành công, thu ròng của người bệnh là 280.000 đồng. Thông báo lặp không được tạo thêm khoản hoàn. Chỉ định đã hủy bị chặn thực hiện; muốn phục vụ lại phải theo quy trình khôi phục hoặc tạo yêu cầu mới được cơ sở cho phép, không âm thầm bật lại dòng cũ.

   | Thời điểm | Người bệnh chịu | Bảo lãnh chịu/còn nợ | Thu ròng thực tế từ người bệnh | Còn phải hoàn |
   |---|---:|---:|---:|---:|
   | Sau lỗi hoàn | 280.000 | 320.000 | 460.000 | 180.000 |
   | Sau hoàn thành công | 280.000 | 320.000 | 280.000 | 0 |
   | Sau thông báo thành công lặp | 280.000 | 320.000 | 280.000 | 0 |

   Tất cả số tiền là đồng Việt Nam. Đối chiếu mã nghĩa vụ hoàn với mã giao dịch thành công và tổng đã hoàn; lệnh thử lại không tạo nghĩa vụ mới. Sau lần lỗi, chênh lệch 180.000 đồng giữa thu ròng và trách nhiệm người bệnh là khoản phải hoàn, không phải doanh thu thêm.

6. **Bài 6:** Tiếp nhận không có quyền sửa nội dung kết quả. Bản nháp điều chỉnh không tự thay thế phiên bản 1 đã phát hành. Sau khi phiên bản 2 được duyệt, phát hành và có hiệu lực, phiên bản 1 còn nguyên lịch sử và được đánh dấu quan hệ thay thế phù hợp. Cả hai phiên bản truy được tới đúng `ORD-L01`, người bệnh và lượt nguồn. Lượt tham chiếu thấy phiên bản thay đổi; người nhận bản tải cũ cần được xử lý thông báo hoặc gửi lại theo quy trình, vì tệp cũ không tự cập nhật. Bản mới cần lý do điều chỉnh, người lập, người duyệt, thời điểm duyệt/phát hành, liên kết bản cũ và cờ hiệu lực. Danh sách người hoặc nơi đã nhận bản 1 phải ghi trạng thái thông báo/gửi lại theo quy trình; không giả định người đã tải tệp chắc chắn đã nhận bản mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng mã chuyên khoa thay cho mã phòng vật lý?
2. Khi một chỉ định được chuyển từ bộ phận chung này sang bộ phận chung khác, những thông tin nguồn nào phải giữ?
3. Người bệnh đang ở phòng Mắt nhưng có số chờ P201. Có nên tính toàn bộ thời gian đó thành thời gian chờ do P201 gây ra không?
4. Vì sao thay giá danh mục hôm nay không nên tự tính lại khoản phí của lượt đã chốt hôm trước?
5. “Bên bảo lãnh chịu 120.000 đồng” có chứng minh cơ sở đã nhận được 120.000 đồng không?
6. Người quản lý được xem bảng điều hành tổng hợp có tự động được tải toàn bộ kết quả chi tiết không?
7. Một lượt đã kết thúc phục vụ có thể vẫn còn công nợ hoặc khoản phải hoàn không? Vì sao cần giữ hai trạng thái?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không thể thay thế:** Chuyên khoa mô tả phạm vi phục vụ, phòng mô tả vị trí hữu hạn. Một khoa có thể dùng nhiều phòng và một phòng có thể đổi khoa theo ca, nên dùng một mã sẽ làm sai năng lực và lịch sử phân phòng.
2. **Giữ nguồn yêu cầu:** Người bệnh, lượt nguồn, đơn vị và người yêu cầu, mã dịch vụ cùng lịch sử điều phối phải còn truy được. Đơn vị thực hiện mới không trở thành người tạo yêu cầu ban đầu.
3. **Không gộp như vậy:** Cần phân biệt đã tới cơ sở với sẵn sàng tại P201. Nếu người bệnh chưa sẵn sàng vì đang ở phòng khác, tính toàn bộ thành lỗi P201 sẽ làm lệch đánh giá vận hành.
4. **Giữ căn cứ giao dịch:** Phí cũ dùng giá và điều kiện có hiệu lực tại giao dịch. Tính lại âm thầm làm thay đổi khoản từng bên chịu và chứng từ đã phát hành; nếu cần sửa phải qua điều chỉnh có dấu vết.
5. **Không:** Đó là phân bổ trách nhiệm đã xác minh trong tình huống, không phải chứng từ tiền vào. Cần xem trạng thái chấp nhận, số đã nhận và phần còn nợ riêng.
6. **Không tự động:** Quyền xem tổng hợp, xem chi tiết và xuất dữ liệu là các quyền khác nhau. Cấp quyền phải theo nhiệm vụ và phạm vi dữ liệu đã được cơ sở cho phép.
7. **Có:** Phục vụ, quyền lợi và thanh toán có vòng đời riêng. Lượt kết thúc không chứng minh bảo lãnh đã trả hoặc người bệnh đã nhận khoản hoàn; hệ thống phải giữ trách nhiệm xử lý phần tài chính còn mở.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận chuyên khoa, đơn vị vận hành, phòng và bên xuất chứng từ là các đối tượng có liên kết, không bị đồng nhất.
- [ ] Chỉ có một mã năng lực cho mỗi tài nguyên dùng chung; thử hai quầy xác nhận đồng thời không tạo lịch chồng vượt năng lực.
- [ ] Kiểm thử khoảng nửa mở, thời gian đệm, thời gian ngừng và giải phóng toàn bộ giữ chỗ khi thất bại hoặc hết hạn.
- [ ] Phân biệt PAT, APT, ENC, ORD, EXE và RES; trường hợp hủy lịch trước đến không tự tăng số lượt đã phục vụ.
- [ ] Thử gộp nghi trùng bị từ chối khi chưa xác minh; sau gộp hợp lệ vẫn truy được mã nguồn, chứng từ và ngoại lệ trùng lịch.
- [ ] Giữ riêng đơn vị yêu cầu và thực hiện; báo cáo chung không thu hoặc đếm hai lần cùng một dịch vụ được tham chiếu.
- [ ] Điều chỉnh kết quả đi qua bản nháp, duyệt và phát hành; bản cũ còn lịch sử, lượt tham chiếu và bên nhận bản cũ được xử lý theo quy trình.
- [ ] Kiểm thử quyền xem, sửa, duyệt và xuất ở đúng phạm vi, gồm cả thao tác bị từ chối; nhật ký không dùng tài khoản chung.
- [ ] Đối chiếu tổng phần từng bên chịu bằng giá trị còn hiệu lực; tách công nợ bảo lãnh khỏi tiền thực nhận.
- [ ] Hủy dịch vụ đã thu tạo điều chỉnh và nghĩa vụ hoàn liên kết; lệnh lỗi vẫn còn phải hoàn, thử lại và thông báo lặp không hoàn hai lần.
- [ ] Hai quầy giữ kho không vượt tồn sẵn sàng; hủy trước xuất giải phóng giữ, hàng đã xuất chỉ trở lại tồn qua giao dịch hoàn trả hợp lệ.
- [ ] Báo cáo định nghĩa rõ đơn vị đếm, mốc thời gian và phạm vi; dữ liệu kiểm thử là giả lập, không kèm hướng dẫn chẩn đoán hoặc điều trị.

## Ghi nhớ

Điểm cốt lõi là duy trì một bức tranh nhất quán trên toàn cơ sở mà không xóa ranh giới trách nhiệm. Một người bệnh có thể đi qua nhiều chuyên khoa, một tài nguyên có thể phục vụ nhiều đơn vị và một lần thu có thể bao gồm nhiều lượt. Tuy vậy, mỗi lịch, lượt, chỉ định, phiên bản kết quả, lần cấp phát và phần tiền của từng bên vẫn phải được nhận diện, phân quyền và truy vết riêng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được kiểm tra truy cập. HL7 FHIR R5 được dùng để đối chiếu mô hình thông tin; đây không phải quy định pháp lý hoặc bộ quyền lợi bảo hiểm áp dụng sẵn tại Việt Nam. Các thời lượng, mô hình lượt, ma trận quyền và quy tắc tiền trong bài là thiết kế cho dữ liệu giả lập, cần cơ sở xác nhận khi triển khai.

1. [HL7 FHIR R5: Organization](https://hl7.org/fhir/R5/organization.html) và [Location](https://hl7.org/fhir/R5/location.html). Tra cứu sự khác biệt giữa cấu trúc tổ chức, đơn vị chịu trách nhiệm và địa điểm thực hiện dịch vụ.
2. [HL7 FHIR R5: Schedule](https://hl7.org/fhir/R5/schedule.html). Tra cứu lịch khả dụng của dịch vụ, nhân sự, địa điểm và thiết bị; phân biệt khả dụng với lịch hẹn thực tế.
3. [HL7 FHIR R5: Appointment](https://hl7.org/fhir/R5/appointment.html). Tra cứu cuộc hẹn có nhiều bên hoặc tài nguyên tham gia và quan hệ với lượt phục vụ; ô trống không bảo đảm yêu cầu đặt sẽ được xác nhận.
4. [HL7 FHIR R5: Patient](https://hl7.org/fhir/R5/patient.html). Tra cứu thông tin hành chính và liên kết hồ sơ trùng qua `Patient.link`, gồm quan hệ `replaced-by` và `replaces`; không suy việc cùng người chỉ từ số điện thoại.
5. [HL7 FHIR R5: DiagnosticReport](https://hl7.org/fhir/R5/diagnosticreport.html). Tra cứu liên kết báo cáo với yêu cầu, người bệnh, lượt và các trạng thái như bản cuối, điều chỉnh, sửa lỗi; chỉ dùng cho quản lý dữ liệu, không diễn giải nội dung chuyên môn.
6. [HL7 FHIR R5: AuditEvent](https://hl7.org/fhir/R5/auditevent.html). Tra cứu sự kiện phục vụ truy vết vận hành, riêng tư và an ninh, gồm quyết định truy cập; phân biệt nhật ký sự kiện với nguồn gốc hình thành dữ liệu.
