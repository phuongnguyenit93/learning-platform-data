# Ngừng sử dụng hồ sơ mà vẫn bảo toàn lượt khám và chứng từ liên quan

> **Trọng tâm bài học:** Ngừng sử dụng hồ sơ là chặn hồ sơ đó trở thành đầu vào cho giao dịch mới, không phải xóa lịch sử hoặc kết thúc mọi nghĩa vụ đang mở. **Nguyên tắc cốt lõi:** Mỗi lượt khám, chỉ định, kết quả và chứng từ phải giữ liên kết gốc, quyền xử lý phù hợp và dấu vết quyết định, kể cả khi hồ sơ đăng ký đã ngừng sử dụng.

## Mục tiêu học tập

- Phân biệt tác động của ngừng sử dụng hồ sơ với gộp hồ sơ, hủy lịch, kết thúc lượt khám và xóa dữ liệu.
- Lập bản kê phụ thuộc, xác định điều kiện chặn và công việc được tiếp tục sau khi hồ sơ ngừng sử dụng.
- Kiểm chứng lịch chồng lấn giữa hai hồ sơ đã xác minh thuộc cùng người mà không tự hủy lịch hoặc đổi liên kết lịch sử.
- Tính phần bảo hiểm dự kiến, phần người bệnh chịu và nghĩa vụ hoàn khi hủy một dịch vụ đã thu tiền.
- Thiết kế tiêu chí nghiệm thu cho truy xuất lịch sử, điều chỉnh kết quả có phiên bản, phân quyền và xử lý thay đổi đồng thời.

Trong vận hành cơ sở y tế, “không dùng hồ sơ này để tiếp nhận mới nữa” không đồng nghĩa với “xóa hồ sơ và mọi dữ liệu phía sau”. Một hồ sơ có thể đã phát sinh lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát thuốc, khoản thu và yêu cầu thanh toán bảo hiểm. Nếu chỉ ẩn hồ sơ khỏi màn hình hoặc xóa bản ghi cha, cơ sở có thể mất khả năng tìm lại kết quả, hoàn tiền, đối chiếu quyền lợi hoặc xác định ai đã thực hiện một thay đổi.

Bài này tập trung vào nghiệp vụ **ngừng sử dụng hồ sơ người bệnh**: kiểm soát việc tạo giao dịch mới nhưng vẫn giữ đúng liên kết, trách nhiệm xử lý và khả năng truy xuất giao dịch cũ. Đây là nội dung phân tích nghiệp vụ y tế, không hướng dẫn chẩn đoán hay điều trị.

Toàn bộ tên, mã, thời điểm, số tiền và quy tắc lưu giữ trong bài đều là **giả lập phục vụ học tập**. Chính sách lưu giữ minh họa không phải thời hạn pháp luật, không phải tư vấn pháp lý và không được đưa thẳng vào vận hành thật khi chưa được cơ sở phê duyệt.

## 1. Xác định đúng đối tượng bị ngừng sử dụng

### 1.1. Năm đối tượng không được đánh đồng

| Đối tượng | Đại diện cho điều gì? | Tác động của việc ngừng sử dụng hồ sơ |
|---|---|---|
| Hồ sơ người bệnh | Điểm đăng ký, nhận diện và tập hợp liên kết của một người bệnh tại cơ sở | Có thể bị chặn dùng cho đăng ký mới; mã và lịch sử vẫn tồn tại |
| Lịch hẹn | Cam kết dự kiến về thời gian, địa điểm, nguồn lực và loại dịch vụ | Phải được rà soát riêng; không tự trở thành lịch đã hủy |
| Lượt khám | Một lần tiếp nhận và quá trình phục vụ thực tế | Giữ nguyên danh tính liên kết tại thời điểm phát sinh, trạng thái và hồ sơ diễn biến nghiệp vụ |
| Chỉ định | Yêu cầu thực hiện một dịch vụ trong một ngữ cảnh cụ thể | Giữ quan hệ với lượt khám, đơn vị thực hiện và trạng thái thực hiện; không tự hủy theo hồ sơ |
| Kết quả | Sản phẩm của dịch vụ đã thực hiện, có phiên bản và trạng thái phát hành | Phải truy xuất được từ lượt khám/chỉ định; điều chỉnh theo quy trình phiên bản, không ghi đè bản đã phát hành |

Chứng từ thu, hoàn, điều chỉnh, thông tin cấp phát thuốc và hồ sơ thanh toán bảo hiểm là các đối tượng nghiệp vụ khác nữa. Chúng không “đổi chủ” chỉ vì hồ sơ đăng ký bị ngừng sử dụng.

Ví dụ: hồ sơ `HSB-0179` không còn được chọn khi đặt lịch mới nhưng lượt khám `LK-7001`, kết quả `KQ-8101` và chứng từ thu `PT-9101` vẫn tìm thấy theo mã gốc với quyền phù hợp. Đây là kết quả mong muốn. Xóa `HSB-0179` khiến các đối tượng này mất liên kết không phải là một cách ngừng sử dụng hợp lệ.

### 1.2. Phân biệt các hành động dễ bị nhầm

| Hành động | Mục đích | Không được suy ra tự động |
|---|---|---|
| Ngừng sử dụng | Không tiếp tục dùng hồ sơ để tạo giao dịch mới theo phạm vi đã duyệt | Xóa dữ liệu, hủy lịch, đóng lượt khám, hủy chỉ định, hoàn tiền |
| Gộp hồ sơ trùng | Xác nhận hai hồ sơ thuộc cùng một người và thiết lập đầu mối sử dụng tiếp | Hai người có tên hoặc số điện thoại giống nhau là cùng một người |
| Hạn chế truy cập | Giới hạn người được xem hoặc sửa dữ liệu theo vai trò, mục đích, phân công | Hồ sơ đã mất hiệu lực nghiệp vụ hoặc phải bị xóa |
| Lưu trữ | Chuyển cách lưu và truy xuất theo chính sách lưu giữ | Chấm dứt quyền truy xuất mọi chứng từ cũ |
| Xóa/hủy dữ liệu | Xử lý theo một quy trình riêng, có thẩm quyền và điều kiện riêng | Nút “Ngừng sử dụng” đã đáp ứng yêu cầu này |
| Kích hoạt lại | Cho phép một hồ sơ được dùng tiếp sau khi kiểm tra điều kiện | Mọi giao dịch đã hủy được tự khôi phục hoặc hồ sơ gộp sai đã được sửa xong |

Yêu cầu “tôi không muốn dùng hồ sơ nữa” cần được phân loại. Nếu đó là yêu cầu về quyền riêng tư hay xóa dữ liệu, nhân viên phải chuyển tới quy trình tương ứng. Không được trả lời rằng đã xóa dữ liệu chỉ vì hồ sơ đã chuyển sang trạng thái ngừng sử dụng.

## 2. Mô hình liên kết để bảo toàn lịch sử

Trong mô hình giả lập, cơ sở sử dụng:

- `person_id`: định danh một người sau khi đã xác minh quan hệ đồng nhất; không phải bằng chứng tự thân rằng hai hồ sơ là cùng người.
- `patient_record_id`: mã hồ sơ đăng ký tại cơ sở.
- `encounter_id`: mã lượt khám, giữ liên kết gốc với hồ sơ đã dùng khi tiếp nhận.
- `appointment_id`, `order_id`, `result_id`: mã lịch hẹn, chỉ định và kết quả.
- `document_id`: mã chứng từ; mỗi dòng chứng từ truy ngược được dịch vụ hoặc khoản phát sinh tương ứng.
- `deactivation_request_id`: mã yêu cầu ngừng sử dụng, liên kết với quyết định và công việc còn lại.

Không phải cơ sở nào cũng có một hệ thống định danh người riêng. Khi thiếu `person_id`, yêu cầu nghiệp vụ vẫn phải xác định cách đối chiếu các hồ sơ đã được xác minh, thay vì coi số điện thoại hay số giấy tờ là khóa không bao giờ thay đổi.

```mermaid
flowchart TD
    P["Người đã được xác minh"] --> A["HSB-0105: hồ sơ sử dụng tiếp"]
    P --> B["HSB-0179: hồ sơ ngừng sử dụng"]
    B --> E["LK-7001: lượt khám gốc"]
    E --> O["CD-8101: chỉ định"]
    O --> R["KQ-8101: các phiên bản kết quả"]
    E --> D["Chứng từ và phân bổ bên chi trả"]
    B -. liên kết hồ sơ trùng đã duyệt .-> A
    B --> Q["Yêu cầu ngừng sử dụng và nhật ký"]
```

### Các bất biến cần giữ

1. **Không tái cấp mã hồ sơ cũ cho người khác.** Mã trên chứng từ, bản in và thông điệp đã gửi có thể tiếp tục được dùng để tra cứu nhiều năm sau.
2. **Không xóa dây chuyền.** Ngừng sử dụng không được xóa lượt khám, lịch hẹn, chỉ định, kết quả, cấp phát hay chứng từ liên quan.
3. **Không đổi liên kết lịch sử trong im lặng.** Phải biết lượt khám đã được mở bằng hồ sơ nào, ai xác minh quan hệ trùng và từ lúc nào hệ thống hiển thị đầu mối mới.
4. **Không thay người hưởng dịch vụ hoặc người có nghĩa vụ trả tiền bằng thao tác ngừng sử dụng.** Mọi điều chỉnh phân bổ chi phí đi qua nghiệp vụ viện phí riêng.
5. **Không dùng trạng thái hồ sơ để thay trạng thái giao dịch.** Hồ sơ ngừng sử dụng nhưng khoản hoàn có thể đang chờ chi; kết quả đã phát hành có thể đang có yêu cầu điều chỉnh.
6. **Không gộp quyền truy cập một cách cộng dồn.** Xem được một hồ sơ không mặc nhiên cho phép xem mọi dữ liệu của hồ sơ được liên kết.
7. **Không biến bản gốc thành bản hiện tại mà mất dấu vết.** Tên hiển thị hiện tại, dữ liệu tại thời điểm tiếp nhận và bản chụp thông tin trên chứng từ phải phân biệt được.

Giao diện có thể đưa người dùng từ mã cũ sang đầu mối hiện hành để tra cứu thống nhất. Tuy nhiên, cần hiển thị rõ “phát sinh từ hồ sơ HSB-0179”, không làm người dùng tưởng lượt khám đã được tiếp nhận bằng `HSB-0105` ngay từ đầu. Nếu hệ thống phải chuyển một liên kết vì yêu cầu tích hợp, phải lưu liên kết trước và sau, lý do, thẩm quyền, phiên bản ánh xạ và khả năng truy vết ngược.

## 3. Chính sách trạng thái minh họa

Cơ sở giả lập sử dụng ba trạng thái hồ sơ. “Đang xem xét” là trạng thái nghiệp vụ có tác động, không chỉ là ghi chú trên màn hình.

| Trạng thái | Tạo lịch/lượt khám mới bằng hồ sơ này | Xử lý giao dịch đã phát sinh | Điều kiện chuyển tiếp |
|---|---|---|---|
| `ACTIVE` – Đang sử dụng | Được phép nếu thỏa các quy tắc thông thường | Theo quyền và trạng thái giao dịch | Có yêu cầu hợp lệ để chuyển sang đang xem xét |
| `DEACTIVATION_PENDING` – Đang xem xét ngừng sử dụng | Chặn tạo mới thông thường; hướng sang hồ sơ đầu mối nếu quan hệ đã được duyệt | Được tiếp tục công việc đã có theo quyền, có cảnh báo rõ | Hoàn tất điều kiện chặn hoặc hủy yêu cầu có lý do |
| `INACTIVE` – Ngừng sử dụng | Không được tạo mới trực tiếp | Được đọc, hoàn/đối chiếu tiền, trả hoặc điều chỉnh kết quả trong quy trình được cấp quyền | Kích hoạt lại qua một quyết định riêng nếu đủ điều kiện |

Hệ thống nên tách **trạng thái hồ sơ** với **trạng thái yêu cầu** như nháp, đã gửi, chờ xác minh, được duyệt, từ chối, đã thực hiện. Một hồ sơ đang hoạt động có thể có yêu cầu nháp chưa tác động đến tiếp nhận. Không đưa hồ sơ vào trạng thái chặn chỉ vì ai đó mở màn hình lập yêu cầu.

Để đối chiếu với chuẩn trao đổi dữ liệu, HL7 FHIR R4 có `Patient.active` biểu thị hồ sơ còn được sử dụng hay không và `Patient.link` mô tả liên kết giữa các hồ sơ cùng người; kiểu `replaced-by` hướng từ hồ sơ trùng tới hồ sơ nên dùng thay thế. Ba trạng thái trong bảng trên là **thiết kế nghiệp vụ giả lập của bài**, không phải bộ trạng thái do FHIR quy định, và không được ép toàn bộ quy trình duyệt vào một cờ `active`. Xem [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html).

### 3.1. Trường hợp lý do khác nhau

- **Trùng hồ sơ đã xác minh:** bắt buộc có hồ sơ sử dụng tiếp và quyết định xác minh. Ngừng sử dụng là phần chặn tái sử dụng mã cũ; gộp là phần quản lý quan hệ và hiển thị lịch sử.
- **Hồ sơ đăng ký sai chưa phát sinh giao dịch:** có thể ngừng sử dụng sau kiểm tra; không vì thế cho phép tái cấp mã cũ.
- **Hồ sơ đăng ký sai nhưng đã có giao dịch:** phải xác định các giao dịch thuộc người nào bằng quy trình sửa định danh. Không gộp để “làm sạch” khi chưa xác minh.
- **Không tiếp tục dùng theo chính sách cơ sở hoặc yêu cầu đã tiếp nhận:** vẫn cần phương án xử lý lịch hẹn và giao dịch cũ; không bắt buộc có hồ sơ thay thế nếu không phải hồ sơ trùng.

Tên giống nhau, cùng địa chỉ, cùng người liên hệ hay dùng chung số điện thoại gia đình chỉ là tín hiệu cần kiểm tra. Đặc biệt với trẻ em và người được người khác đăng ký hộ, các dữ kiện này không đủ để quyết định gộp.

### 3.2. Điều kiện chặn và công việc được tiếp tục

Trong chính sách giả lập của bài:

**Chặn hoàn tất ngừng sử dụng khi:**

- Chưa rõ hồ sơ và các lượt khám thuộc người nào.
- Có lượt khám đang phục vụ chưa có phương án hoàn tất an toàn và chưa được đóng theo nghiệp vụ tiếp nhận.
- Còn lịch tương lai chưa xác định giữ, chuyển hoặc hủy; chưa xử lý xung đột lịch sau đối chiếu danh tính.
- Đang thay đổi quan hệ gộp hoặc có yêu cầu sửa định danh mâu thuẫn chưa được giải quyết.
- Có công việc bắt buộc bàn giao nhưng chưa có người/đơn vị nhận trách nhiệm.

**Có thể hoàn tất dù vẫn còn công việc theo dõi khi:**

- Khoản hoàn đã được phê duyệt, có mã hồ sơ hoàn, người xử lý, hạn xử lý và vẫn truy cập được sau ngừng sử dụng.
- Hồ sơ bảo hiểm đang đối chiếu, có đầu mối chịu trách nhiệm và không mất liên kết quyền lợi/chứng từ.
- Kết quả còn cần chuyển trả hoặc có yêu cầu điều chỉnh, nhưng đã có hàng đợi, đơn vị phụ trách và quyền thao tác phù hợp.

Danh sách thứ hai không phải ngoại lệ để bỏ qua công việc. Nó tách việc ngừng tạo giao dịch mới khỏi trách nhiệm xử lý quá khứ. Cơ sở khác có thể chọn điều kiện chặn chặt hơn; yêu cầu hệ thống phải cấu hình và thể hiện đúng chính sách được phê duyệt.

## 4. Quy trình nghiệp vụ từ yêu cầu đến hoàn tất

### Bước 1 – Tiếp nhận yêu cầu có phạm vi rõ

Lưu mã hồ sơ, người đề nghị, lý do, bằng chứng hoặc tài liệu tham chiếu, phạm vi cơ sở áp dụng và hồ sơ sử dụng tiếp nếu có. Ghi rõ đề nghị chỉ ngừng đăng ký mới hay đồng thời đề nghị xử lý hồ sơ trùng. Không dùng một ô “xóa” chung cho nhiều mục đích.

Kiểm tra danh tính và thẩm quyền của người yêu cầu theo quy trình cơ sở. Nếu người yêu cầu là người đại diện, phải biết phạm vi đại diện có được xác nhận hay không; không suy ra từ việc họ đang giữ số điện thoại liên hệ.

### Bước 2 – Lập bản kê tác động

Hệ thống lấy bản kê các đối tượng liên quan và thời điểm kiểm tra:

- Lịch tương lai, lịch đã xác nhận, lịch đang chờ và nguồn đặt lịch.
- Lượt khám chưa kết thúc, chỉ định chưa thực hiện hoặc đang thực hiện.
- Kết quả chưa trả, kết quả đã phát hành có yêu cầu điều chỉnh.
- Thuốc đã cấp, yêu cầu hoàn trả hoặc điều chỉnh cấp phát đang mở.
- Khoản thu, khoản phải thu, khoản hoàn, chứng từ điều chỉnh.
- Hồ sơ bảo hiểm, bên bảo lãnh hoặc bên chi trả khác nếu có.
- Thông điệp đang chờ đồng bộ với hệ thống chuyên môn, đặt lịch, viện phí hoặc cổng người bệnh.

Mỗi mục cần một trong các kết luận: không bị ảnh hưởng; phải xử lý trước; được tiếp tục sau với người phụ trách. Bản kê không chỉ hiển thị tổng số “5 giao dịch liên quan”. Nhân viên phải mở được danh sách cụ thể trong phạm vi quyền.

### Bước 3 – Xác minh và phê duyệt

Người quản lý hồ sơ kiểm tra lý do và quan hệ định danh. Bộ phận tiếp nhận xử lý lịch/lượt khám; bộ phận viện phí và bảo hiểm nhận các nghĩa vụ tài chính liên quan. Người phê duyệt nhìn thấy các chặn và phần việc đã có chủ sở hữu.

Với hồ sơ trùng, phải xác nhận hồ sơ đầu mối còn được sử dụng, cùng người bệnh, trong đúng phạm vi cơ sở và không tạo chuỗi ánh xạ vòng. Nếu `HSB-0179` đã trỏ về `HSB-0105`, không cho `HSB-0105` đồng thời trỏ ngược về `HSB-0179`.

### Bước 4 – Đưa vào đang xem xét và giải quyết phần việc chặn

Khi yêu cầu được chấp nhận để xử lý, hồ sơ chuyển sang `DEACTIVATION_PENDING`. Màn hình tiếp nhận hiển thị cảnh báo có hành động rõ: mở hồ sơ đầu mối đã xác minh, xem yêu cầu hoặc yêu cầu người có thẩm quyền hỗ trợ. Không chỉ hiển thị một thông báo lỗi chung.

Không được đóng cưỡng bức lượt khám hoặc bỏ qua dịch vụ đang xử lý chỉ để làm sạch danh sách chặn. Nhân viên hoàn tất từng đối tượng theo quy trình của chính đối tượng đó. Nếu có nhu cầu phục vụ khẩn, nhân viên dùng quy trình tiếp nhận được cơ sở phê duyệt và ghi lý do ngoại lệ; không tạo hồ sơ giả để vượt chặn. Nội dung quyết định phục vụ chuyên môn nằm ngoài bài học này.

### Bước 5 – Kiểm tra lại ngay trước khi ghi hiệu lực

Bản kê có thể đã cũ. Ví dụ, trong lúc người quản lý xem yêu cầu, một máy tiếp nhận khác vừa mở thêm lượt khám. Do đó, ngay lúc xác nhận phải kiểm tra lại trạng thái và phiên bản hồ sơ, giao dịch mới phát sinh, quan hệ đầu mối và phần việc chưa có chủ sở hữu.

Nếu dữ liệu thay đổi, không xác nhận trên bản xem trước cũ. Hệ thống trả về danh sách thay đổi để người có thẩm quyền đánh giá lại. Hai lần nhấn xác nhận hoặc một lần gửi lại sau mất kết nối phải trả về cùng quyết định đã thực hiện, không tạo hai đợt ngừng sử dụng hay hai khoản hoàn.

### Bước 6 – Ghi trạng thái và công bố thay đổi

Lưu thời điểm hiệu lực, lý do có cấu trúc, người thực hiện, người phê duyệt, hồ sơ đầu mối nếu có, phiên bản trước/sau và liên kết tới bản kê đã chốt. Gửi sự kiện thay đổi đến các hệ thống cần biết.

“Đã ngừng sử dụng tại hệ thống chính” và “đã đồng bộ đến mọi kênh” là hai kết quả khác nhau. Nếu cổng đặt lịch chưa nhận thay đổi, công việc đồng bộ phải ở trạng thái chờ/lỗi với người phụ trách. Mọi yêu cầu tiếp nhận mới vẫn cần được kiểm tra ở điểm tạo giao dịch, không chỉ dựa vào bộ nhớ đệm của cổng.

### Bước 7 – Đối chiếu sau thực hiện

Thử tìm theo mã cũ, mở một lượt khám cũ, xem chứng từ và kiểm tra hàng đợi công việc còn mở với tài khoản phù hợp. Xác nhận hồ sơ không còn là lựa chọn đăng ký mới nhưng không biến mất khỏi các nghiệp vụ hoàn, đối chiếu hay điều chỉnh kết quả. Theo dõi riêng lỗi đồng bộ cho đến khi kết thúc.

## 5. Tác động lên từng nghiệp vụ liên quan

| Nhánh nghiệp vụ | Điều cần bảo toàn | Xử lý khi ngừng sử dụng |
|---|---|---|
| Đặt lịch | Mã lịch, nguồn đặt, thời điểm, người đặt, trạng thái và lịch sử thay đổi | Rà soát từng lịch tương lai; chuyển đầu mối hoặc hủy theo quyết định riêng, không xóa lịch |
| Tiếp nhận/lượt khám | Mã lượt, hồ sơ đăng ký gốc, đơn vị phục vụ, lịch sử trạng thái | Chặn mở mới trên mã cũ; hoàn tất lượt đã mở theo phân công |
| Chỉ định | Ngữ cảnh lượt khám, yêu cầu, trạng thái thực hiện, bên thực hiện | Không hủy tự động; xử lý hủy hoặc dừng theo thẩm quyền và trạng thái dịch vụ |
| Kết quả | Bản phát hành, phiên bản, người duyệt, người nhận và lịch sử chuyển trả | Giữ khả năng truy xuất; điều chỉnh bằng phiên bản có liên kết, không thay bản cũ âm thầm |
| Cấp phát thuốc | Chứng từ cấp phát, dòng cấp phát, người nhận, quan hệ với khoản thu | Ngừng hồ sơ không đảo tồn kho; hoàn trả/điều chỉnh là nghiệp vụ riêng cần xác nhận thực tế |
| Viện phí | Dòng chi phí, người/bên chịu, khoản đã thu, điều chỉnh và khoản hoàn | Tiếp tục thu/hoàn/đối chiếu theo quyền; không bù trừ hai người hoặc hai lượt chỉ vì hồ sơ đã gộp |
| Bảo hiểm | Quyền lợi tại thời điểm phát sinh, trạng thái yêu cầu, phản hồi và số đã thanh toán | Không tính lại quá khứ bằng thẻ hoặc quyền lợi hiện tại; điều chỉnh yêu cầu riêng nếu dịch vụ thay đổi |
| Cổng người bệnh | Liên kết tài khoản, quyền đại diện, tài liệu đã phát hành | Kiểm tra lại chủ thể và phạm vi truy cập; không mở rộng quyền chỉ do gộp hồ sơ |

### Đặt trùng lịch sau khi phát hiện hồ sơ trùng

Kiểm tra trùng theo cùng người đã xác minh, không chỉ theo một mã hồ sơ. Cần nêu rõ quy tắc giao nhau của khoảng thời gian và loại dịch vụ/nguồn lực nào không được đồng thời. Hai lịch bắt đầu khác nhau vẫn có thể chồng lấn.

Gộp không tự chứng minh lịch nào nên bị hủy. Hệ thống phải chỉ ra cặp xung đột, giữ nguyên nguồn đặt và để nhân viên chọn phương án có căn cứ. Trong trường hợp được phép chuyển lịch sang hồ sơ đầu mối, phải giữ mã lịch, mã hồ sơ gốc và nhật ký thay đổi; không tạo lịch mới rồi bỏ quên lịch cũ.

### Kết quả đã phát hành cần điều chỉnh sau ngừng sử dụng

Người có quyền điều chỉnh tìm kết quả theo mã lượt hoặc mã kết quả, không cần kích hoạt lại hồ sơ chỉ để sửa một bản phát hành. Quy trình ghi lý do, liên kết phiên bản trước, người thực hiện và người duyệt. Bản cũ được đánh dấu đã có bản thay thế nhưng vẫn bảo toàn theo chính sách lưu giữ và quyền truy cập.

Nếu người nhận đã nhận bản cũ, công việc gửi bản mới và ghi nhận việc chuyển trả phải được theo dõi. Chỉ hiện bản mới trên màn hình chưa chứng minh rằng các bên từng nhận bản cũ đã được cập nhật. Không ghi chi tiết kết quả chuyên môn vào thông báo chung không được bảo vệ.

## 6. Sản phẩm mẫu: ngừng hồ sơ trùng có nhiều ràng buộc

### 6.1. Dữ liệu đầu vào giả lập

Tại cơ sở Bình An, mọi thời điểm sau đây theo múi giờ `+07:00`:

| Đối tượng | Dữ kiện lúc 09:00 ngày 12/05/2026 |
|---|---|
| Người bệnh | Nguyễn An, `person_id = NNB-0042`; danh tính đã được xác minh theo quy trình giả lập |
| Hồ sơ sử dụng tiếp | `HSB-0105`, đang sử dụng |
| Hồ sơ đề nghị ngừng | `HSB-0179`, đang sử dụng; đã có quyết định xác minh trùng cùng người với `HSB-0105` |
| Lượt khám cũ | `LK-7001`, tạo từ `HSB-0179`, đã kết thúc ngày 10/05/2026 |
| Lượt đang phục vụ | `LK-7002`, tạo từ `HSB-0179` lúc 08:20 ngày 12/05/2026, chưa kết thúc |
| Hai lịch tương lai | `LA-6201` trên `HSB-0105`: 08:00–08:20 ngày 13/05; `LA-6202` trên `HSB-0179`: 08:15–08:35 cùng ngày, cùng dịch vụ không cho phép chồng lấn |
| Chỉ định/kết quả cũ | `CD-8101` thuộc `LK-7001`; `KQ-8101` phiên bản 1 đã phát hành, có yêu cầu điều chỉnh thông tin hành chính đang chờ |
| Tài chính `LK-7001` | Tổng chi phí 1.200.000 đồng; người bệnh đã nộp 400.000 đồng theo `PT-9101`; bảo hiểm dự kiến chịu 800.000 đồng, mới ở bản đề nghị nháp, chưa thanh toán |
| Dịch vụ cần hủy | Dòng `DV-B` trị giá 400.000 đồng chưa thực hiện, đang có yêu cầu hủy riêng; không có thuốc đã cấp thuộc dòng này |
| Lưu giữ | Chưa đối tượng nào đủ điều kiện thanh lý theo chính sách giả lập; hồ sơ hoàn tiền và yêu cầu điều chỉnh kết quả phải tiếp tục được xử lý |

Hai lịch chồng lấn trong khoảng 08:15–08:20. Khoảng lịch được hiểu là bao gồm giờ bắt đầu, không bao gồm giờ kết thúc. Việc so sánh phải nhìn thấy quan hệ `NNB-0042`, nếu không kiểm tra riêng theo mã hồ sơ sẽ bỏ sót xung đột này.

### 6.2. Quyết định lúc 09:00

Không chuyển ngay `HSB-0179` sang `INACTIVE` vì còn `LK-7002` đang phục vụ và hai lịch tương lai chưa có phương án. Yêu cầu hợp lệ được đưa vào xử lý; hồ sơ chuyển sang `DEACTIVATION_PENDING` để không tiếp tục phát sinh đăng ký mới ngoài ý muốn.

Bản kê giao việc:

- Tiếp nhận: hoàn tất `LK-7002` theo tiến trình thực tế; xử lý cặp lịch chồng lấn.
- Quản lý hồ sơ: lưu quyết định trùng và đầu mối `HSB-0105`; không sửa mã hồ sơ gốc của `LK-7001`.
- Viện phí: xử lý yêu cầu hủy `DV-B`, tính lại phần mỗi bên chịu, phê duyệt khoản hoàn nếu đủ điều kiện.
- Đơn vị quản lý kết quả: xử lý yêu cầu điều chỉnh `KQ-8101`, bảo toàn phiên bản 1 và lịch sử đã chuyển trả.
- Bảo hiểm: sửa bản đề nghị nháp sau khi dòng dịch vụ đã được hủy hợp lệ.

### 6.3. Hủy dịch vụ đã thu tiền: không đồng nghĩa hoàn toàn bộ phiếu thu

Phân bổ ban đầu của `LK-7001` theo chính sách quyền lợi giả lập đã chốt cho lượt này:

| Dòng dịch vụ | Giá trị | Bảo hiểm dự kiến chịu | Người bệnh chịu |
|---|---:|---:|---:|
| `DV-A` – đã thực hiện | 600.000 | 400.000 | 200.000 |
| `DV-B` – chưa thực hiện, đề nghị hủy | 400.000 | 300.000 | 100.000 |
| `DV-C` – đã thực hiện | 200.000 | 100.000 | 100.000 |
| **Tổng ban đầu** | **1.200.000** | **800.000** | **400.000** |

Giả định người có thẩm quyền đã xác nhận `DV-B` chưa thực hiện, được hủy và không có phí hủy trong tình huống này. Sau điều chỉnh:

| Chỉ tiêu | Ban đầu | Thay đổi do hủy `DV-B` | Sau điều chỉnh |
|---|---:|---:|---:|
| Chi phí được ghi nhận | 1.200.000 | -400.000 | 800.000 |
| Bảo hiểm dự kiến chịu | 800.000 | -300.000 | 500.000 |
| Người bệnh phải chịu | 400.000 | -100.000 | 300.000 |
| Tiền người bệnh đã nộp | 400.000 | 0 | 400.000 |
| Khoản cần hoàn người bệnh | 0 | +100.000 | 100.000 |

Khoản hoàn là **100.000 đồng**, không phải 400.000 đồng giá dòng dịch vụ và không phải 400.000 đồng toàn bộ phiếu thu. Chỉ khi đã chi hoàn thành công mới ghi tiền thu ròng từ người bệnh là `400.000 - 100.000 = 300.000` đồng. Trước đó, hệ thống còn nghĩa vụ hoàn 100.000 đồng, không được ghi như tiền đã trả.

Bảo hiểm chưa thanh toán nên 300.000 đồng giảm ở phần đề nghị/đối chiếu, không phải tiền mặt hoàn cho bảo hiểm. `PT-9101` gốc giữ nguyên; chứng từ điều chỉnh và khoản hoàn phải dẫn về dòng `DV-B`, lượt `LK-7001` và hồ sơ gốc `HSB-0179`. Nếu bảo hiểm đã trả tiền trong một trường hợp khác, cần quy trình điều chỉnh và đối chiếu với bên chi trả, không áp dụng máy móc kết quả của ca này.

Nếu một phần chi phí sau này bị bảo hiểm từ chối, hệ thống phải ghi lý do và xử lý theo thỏa thuận/quy trình đã được phê duyệt. Không tự chuyển toàn bộ phần bị từ chối thành nợ người bệnh chỉ vì hồ sơ đã ngừng sử dụng.

### 6.4. Kết quả cuối của mô phỏng

Giả định đến 11:00 ngày 12/05/2026:

- `LK-7002` đã kết thúc hợp lệ.
- Trong mô phỏng, nhân viên đã ghi nhận người bệnh chọn giữ `LA-6201`; `LA-6202` được hủy với lý do xử lý lịch trùng, có người thực hiện và thời điểm. Bản ghi lịch không bị xóa.
- Yêu cầu hủy `DV-B` đã được duyệt; khoản hoàn 100.000 đồng có mã theo dõi, người phụ trách và hạn xử lý, nhưng chưa chi.
- Bản đề nghị bảo hiểm nháp được điều chỉnh còn 500.000 đồng.
- Yêu cầu điều chỉnh `KQ-8101` có đơn vị phụ trách và hàng đợi xử lý được kiểm tra là vẫn truy cập được khi hồ sơ ngừng sử dụng.

Theo chính sách giả lập đã nêu, có thể chuyển `HSB-0179` sang `INACTIVE` lúc này. Bản kê sau cùng vẫn thể hiện khoản hoàn và yêu cầu điều chỉnh kết quả đang mở. Không được ghi “mọi nghĩa vụ đã xong”.

Sau đó, khi phiên bản 2 của `KQ-8101` được duyệt, phiên bản 1 vẫn giữ dấu đã phát hành và trạng thái có bản thay thế. Mã lượt, chỉ định và hồ sơ gốc không đổi. Khi khoản hoàn được chi thành công, nhật ký tài chính cập nhật trạng thái khoản hoàn; không cần kích hoạt lại `HSB-0179` và không đổi trạng thái hồ sơ.

### 6.5. Sản phẩm đầu ra: bộ tiêu chí nghiệm thu quyết định ngừng sử dụng

Bộ tiêu chí dưới đây là đầu ra phân tích cho toàn bộ kịch bản ở 6.1–6.4. Mỗi dòng phải có bằng chứng tương ứng trên đối tượng nghiệp vụ và nhật ký, không chỉ thông báo trên giao diện.

| Mã | Cho trước — Given | Khi — When | Thì — Then |
|---|---|---|---|
| AC-01 | Lúc 09:00, `HSB-0179` đang hoạt động, quan hệ trùng đã xác minh, `LK-7002` còn phục vụ | Yêu cầu ngừng được chấp nhận để xử lý | Hồ sơ thành `DEACTIVATION_PENDING`; không mở lịch/lượt mới thông thường; chưa cho hoàn tất `INACTIVE`; `LK-7002` không bị tự đóng |
| AC-02 | Hai lịch của `NNB-0042` là 08:00–08:20 và 08:15–08:35 ngày 13/05, cùng dịch vụ không cho chồng lấn | Rà soát lịch theo người đã xác minh | Hiện cả hai mã lịch và đoạn giao 08:15–08:20; sau lựa chọn giữ `LA-6201`, chỉ `LA-6202` được hủy có lý do/người/thời điểm, không xóa bản ghi |
| AC-03 | `DV-B` chưa thực hiện, được duyệt hủy không phí; bảo hiểm mới ở đề nghị nháp | Ghi điều chỉnh tài chính | Tổng chi phí 800.000 = bảo hiểm dự kiến 500.000 + người bệnh chịu 300.000; người bệnh đã nộp 400.000 nên có nghĩa vụ hoàn 100.000; `PT-9101` không bị sửa hoặc xóa |
| AC-04 | Lúc 11:00, lượt đã kết thúc, lịch đã xử lý, công việc hoàn và kết quả có người nhận cùng quyền truy cập được kiểm tra | Xác nhận trên bản kê và phiên bản hồ sơ còn hiệu lực | `HSB-0179` thành `INACTIVE`, đầu mối là `HSB-0105`; giữ liên kết gốc `LK-7001` và `PT-9101`; khoản hoàn vẫn chờ chi, không được báo mọi nghĩa vụ đã xong |
| AC-05 | Hồ sơ đã ngừng, `KQ-8101` bản 1 đã phát hành | Người được phân quyền điều chỉnh và duyệt thông tin hành chính | Có bản 2, lý do và người duyệt; bản 1 còn truy xuất theo quyền và được đánh dấu có bản thay thế; công việc chuyển trả được theo dõi; không kích hoạt lại hồ sơ |
| AC-06 | Quyết định ngừng đã ghi thành công nhưng máy trạm mất phản hồi | Gửi lại cùng mã yêu cầu | Trả lại quyết định đã có; không tạo quyết định hiệu lực hoặc khoản hoàn thứ hai |
| AC-07 | Sau ngừng còn khoản hoàn đang mở; đến ngày xem xét lưu giữ giả lập | Chạy danh sách rà soát lưu giữ | Không tự xóa; hiện điều kiện giữ cùng mã khoản hoàn, người phụ trách; người được phép vẫn tra được chuỗi chứng từ–lượt khám–hồ sơ gốc |

### 6.6. Vì sao chọn thiết kế này và xử lý biên

1. **Giữ hồ sơ nguồn, thêm quan hệ đầu mối:** cho phép tìm bằng mã trên chứng từ cũ và phân biệt dữ liệu lịch sử với đầu mối đăng ký hiện tại. Đổi toàn bộ liên kết sang mã mới mà không lưu dấu sẽ làm mất căn cứ kiểm tra.
2. **Tách trạng thái và nghĩa vụ:** trạng thái `INACTIVE` chỉ quyết định việc dùng hồ sơ cho giao dịch mới. Khoản hoàn, điều chỉnh kết quả và đề nghị bảo hiểm có trạng thái, người phụ trách và bằng chứng hoàn tất riêng nên không bị bỏ quên sau thao tác ngừng.
3. **Đối chiếu tài chính theo dòng và bên chịu:** hủy 400.000 đồng dịch vụ không đồng nghĩa hoàn 400.000 đồng cho người bệnh. Phần người bệnh đã nộp vượt nghĩa vụ mới chỉ là 100.000 đồng; phần bảo hiểm 300.000 đồng được giảm ở đề nghị nháp chứ không ghi là tiền đã trả lại.
4. **Kiểm tra hiệu lực và quyền tại lúc xác nhận:** bản kê đã xem không thay thế kiểm tra cuối cùng. Cách này ngăn việc bỏ qua một chặn vừa xuất hiện và tránh cấp nhầm quyền xem kết quả khi chuyển sang hồ sơ đầu mối.

**Nhánh biên độc lập:** nếu `LA-6202` bắt đầu đúng 08:20 thay vì 08:15, hai khoảng nửa mở không giao nhau, nên không được hủy vì lý do chồng lấn thời gian. Tuy vậy, lịch tương lai trên hồ sơ sẽ ngừng vẫn phải có phương án giữ/chuyển/hủy hợp lệ trước khi hoàn tất. Nếu tại lúc xác nhận một công việc bắt buộc bàn giao vừa mất người phụ trách, phải dừng xác nhận và lập lại bản kê; không dùng kết luận lúc 11:00 để bỏ qua thay đổi đó.

## 7. Quyền truy cập và phân tách trách nhiệm

Trạng thái ngừng sử dụng không phải một cách cấp hoặc thu hồi mọi quyền cùng lúc. Quyền cần xét đồng thời vai trò, mục đích thao tác, phân công, phạm vi cơ sở và trạng thái giao dịch.

| Vai trò giả lập | Quyền cần có | Giới hạn quan trọng |
|---|---|---|
| Nhân viên tiếp nhận | Thấy cảnh báo hồ sơ cũ, hướng sang đầu mối, xử lý lịch theo phân công | Không tự duyệt gộp; không xem toàn bộ kết quả chỉ vì cần đặt lịch |
| Quản lý hồ sơ | Xác minh trùng, lập/duyệt yêu cầu theo phân quyền, xem bản kê liên kết | Không sửa nội dung kết quả hoặc xác nhận hoàn tiền thay bộ phận có thẩm quyền |
| Nhân sự chuyên môn được phân công | Xem lượt/chỉ định liên quan và thực hiện công việc được cấp quyền | Không mặc nhiên được xem mọi lượt khám của hồ sơ đầu mối sau gộp |
| Người phát hành/duyệt kết quả | Tạo hoặc duyệt bản điều chỉnh trong phạm vi trách nhiệm | Không ghi đè bản đã phát hành, không xóa dấu người nhận bản cũ |
| Viện phí | Đối chiếu dòng phí, thu, hoàn và chứng từ điều chỉnh | Chỉ xem thông tin cần thiết cho tài chính; không có quyền sửa kết quả |
| Bộ phận bảo hiểm | Xem dữ liệu cần cho quyền lợi, yêu cầu và đối chiếu được phân công | Không thay người hưởng hoặc gửi thêm dữ liệu không cần thiết do hồ sơ được gộp |
| Kiểm tra/kiểm toán được ủy quyền | Tra quyết định, phiên bản, lịch sử truy cập và chứng từ | Không biến quyền đọc kiểm tra thành quyền sửa giao dịch |

Trong mô hình giả lập, người lập yêu cầu không tự duyệt yêu cầu ngừng sử dụng có liên kết gộp; nhân viên lập khoản hoàn không tự xác nhận chi hoàn. Cơ sở phải chỉ rõ cách xử lý khi thiếu nhân sự hoặc cần ngoại lệ, thay vì dùng một tài khoản quản trị chung không truy được người thao tác.

Tài khoản cổng người bệnh và quyền của người đại diện cần kiểm tra riêng. Ví dụ, người đăng ký hộ trước đây không mặc nhiên được xem toàn bộ lịch sử của hồ sơ đầu mối. Gộp dữ liệu mà không rà quyền có thể làm lộ dữ liệu giữa các tài khoản dù hai hồ sơ thực sự thuộc cùng người bệnh.

## 8. Lưu giữ, lưu vết và truy xuất sau ngừng sử dụng

### 8.1. Chính sách lưu giữ giả lập

Để thực hành, cơ sở Bình An đặt `retention_review_at = 31/12/2035` cho bộ hồ sơ minh họa. Đây là **ngày xem xét lại trong bài tập**, không phải ngày được phép xóa và không phải thời hạn lưu giữ pháp luật.

Quy tắc mô phỏng:

- Ngừng sử dụng không làm ngắn thời gian lưu giữ của lượt khám, kết quả, chứng từ hoặc nhật ký liên quan.
- Mỗi nhóm đối tượng có chính sách riêng; ngày của hồ sơ đăng ký không ghi đè ngày của chứng từ.
- Công việc hoàn tiền, đối chiếu hoặc yêu cầu điều chỉnh đang mở tạo điều kiện giữ lại có mã tham chiếu; không thanh lý đối tượng cần để xử lý công việc ấy.
- Đến ngày xem xét, hệ thống chỉ tạo danh sách cần rà soát. Xóa/hủy, nếu được cho phép, thuộc một quyết định và quy trình riêng ngoài bài học.
- Chuyển sang kho lưu trữ vẫn phải duy trì danh mục, liên kết, kiểm soát truy cập và khả năng khôi phục để người có quyền mở được tài liệu cần thiết.

Phải quy định rõ bản in, tệp xuất, kho tích hợp và bản sao lưu thuộc phạm vi nào. Ẩn bản ghi ở ứng dụng chính không chứng minh dữ liệu đã bị xóa ở mọi nơi. Bản sao lưu cũng không thay thế khả năng tra cứu hàng ngày để hoàn tiền hay trả kết quả.

### 8.2. Nhật ký tối thiểu

Đối với yêu cầu ngừng sử dụng, cần truy lại được:

- Ai yêu cầu, ai xác minh, ai duyệt, ai thực hiện; dùng định danh cá nhân, không chỉ tên nhóm.
- Thời điểm yêu cầu, duyệt và hiệu lực; trạng thái trước/sau.
- Lý do, tham chiếu bằng chứng, hồ sơ đầu mối và phiên bản quan hệ đồng nhất nếu có.
- Bản kê phụ thuộc lúc xem trước và lúc xác nhận; các mục bị chặn và quyết định xử lý.
- Công việc được bàn giao, chủ sở hữu, hạn xử lý và trạng thái kết thúc.
- Sự kiện đã gửi, hệ thống nhận, trạng thái xác nhận và lần xử lý lại.
- Mọi lần kích hoạt lại hoặc đảo quyết định, kèm liên kết quyết định trước.

Nhật ký chung chỉ nên chứa mã và dữ kiện cần thiết. Giá trị định danh nhạy cảm hoặc nội dung kết quả, nếu cần lưu để truy vết thay đổi, nằm ở lịch sử được bảo vệ với quyền riêng. Không chép toàn bộ hồ sơ vào log kỹ thuật rồi cấp quyền rộng cho người vận hành.

Khi tham chiếu chuẩn tích hợp, cần phân biệt **lịch sử phiên bản** của một đối tượng với **nhật ký truy cập/hành động**. FHIR R4 mô tả `history`/`vread` để truy lịch sử hoặc một phiên bản cụ thể, còn `AuditEvent` phục vụ ghi sự kiện kiểm tra, gồm thông tin tác nhân, đối tượng và kết quả sự kiện. Không suy rằng có phiên bản kết quả là đã ghi được mọi lần đọc hoặc mọi lần bị từ chối quyền. Cơ sở phải kiểm tra khả năng thực tế của hệ thống và chính sách lưu giữ riêng; chuẩn trao đổi dữ liệu không đặt ngày xóa trong bài này. Xem [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html) và [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 8.3. Đường tra cứu bắt buộc còn hoạt động

Người có quyền phải tìm được từ ít nhất các điểm nghiệp vụ phù hợp: mã hồ sơ cũ, mã lượt khám, mã chỉ định/kết quả và mã chứng từ. Kết quả tìm kiếm cần phân biệt hồ sơ ngừng sử dụng với hồ sơ không tồn tại.

Có thể mặc định ẩn hồ sơ ngừng sử dụng khỏi danh sách chọn đặt lịch mới nhưng phải có chế độ tra cứu lịch sử có phân quyền. Không buộc nhân viên kích hoạt lại hồ sơ chỉ để in lại một chứng từ đã phát hành. Việc in lại cần thể hiện thông tin theo quy tắc bản gốc/bản in lại của cơ sở, không âm thầm thay thông tin quá khứ bằng dữ liệu hiện tại.

## 9. Ngoại lệ và lỗi vận hành cần đưa vào yêu cầu hệ thống

### 9.1. Gộp nhầm hai người

Dừng việc tạo thêm giao dịch dựa trên quan hệ gộp đáng nghi, chuyển người có thẩm quyền kiểm tra và bảo toàn dấu vết. Không dùng “kích hoạt lại” như một nút hoàn tác tất cả, vì trong thời gian liên kết có thể đã phát sinh lượt khám, quyền truy cập hoặc chứng từ mới.

Quy trình sửa gộp phải kiểm tra từng đối tượng, xác định chủ thể đúng, sửa liên kết có kiểm soát và xử lý các hệ thống đã nhận dữ liệu. Nếu chưa xác định chắc, không tùy tiện chuyển kết quả hay công nợ sang hồ sơ còn lại. Đây là một luồng sửa định danh riêng, không phải mở rộng tự động của thao tác ngừng sử dụng.

### 9.2. Yêu cầu kích hoạt lại

Nếu hồ sơ ngừng do không tiếp tục sử dụng, có thể xét kích hoạt lại sau xác minh và duyệt. Nếu hồ sơ ngừng do trùng với một đầu mối đang hoạt động, ưu tiên dùng đầu mối đã xác minh; không mở lại hồ sơ trùng chỉ vì người dùng gõ mã quen thuộc.

Kích hoạt lại chỉ thay khả năng tạo giao dịch mới. Nó không phục hồi lịch đã hủy, không đảo khoản hoàn và không biến kết quả cũ thành bản hiện hành.

### 9.3. Lỗi đồng bộ hoặc gửi lại thông điệp

Thông điệp nên có mã sự kiện, mã hồ sơ, trạng thái, thời điểm hiệu lực và phiên bản. Bên nhận phải nhận biết bản cũ đến muộn để không biến hồ sơ đã ngừng thành đang sử dụng. Gửi lại cùng sự kiện không tạo tác động tài chính hay thay đổi trạng thái lặp.

Nếu hệ thống ngoài chưa nhận, báo trạng thái “chờ đồng bộ” và phân công xử lý. Trong lúc đó, điểm tiếp nhận mới phải kiểm tra nguồn trạng thái có thẩm quyền hoặc dùng cơ chế tạm dừng được phê duyệt. Không tuyên bố hoàn tất toàn bộ chỉ dựa vào màu trạng thái trên một màn hình.

### 9.4. Giao dịch mới xuất hiện đồng thời

Khi người A xác nhận ngừng và người B mở lượt khám cùng lúc, chỉ một kết quả phù hợp chính sách được chấp nhận. Nếu lượt khám đã được ghi hợp lệ trước, yêu cầu ngừng phải kiểm tra lại điều kiện chặn. Nếu trạng thái chặn đã có hiệu lực trước, yêu cầu mở lượt mới phải bị từ chối hoặc chuyển luồng ngoại lệ được cấp quyền. Không được tồn tại tình trạng màn hình báo đã ngừng nhưng phía sau vẫn tạo lượt bằng mã cũ mà không ghi nhận ngoại lệ.

## 10. Bộ tình huống kiểm chứng nghiệp vụ

Các kiểm chứng sau dùng dữ liệu giả lập ở mục 6. Khi kiểm tra từng nhánh, lưu trạng thái đầu vào của nhánh đó; không cộng tiền hoàn hoặc trạng thái dịch vụ giữa các lần chạy độc lập.

| Mã | Thao tác và điều kiện | Kết quả cần quan sát |
|---|---|---|
| KT-01 | Gửi yêu cầu với `LK-7002` còn đang phục vụ | Có thể tiếp nhận yêu cầu và chặn tạo mới theo trạng thái đang xem xét; không cho hoàn tất ngừng; không tự đóng lượt |
| KT-02 | Kiểm tra hai lịch ở hai hồ sơ đã xác minh cùng người | Phát hiện chồng lấn 08:15–08:20; chỉ ra cả hai mã lịch, không tự hủy lịch nào |
| KT-03 | Thử gộp hai hồ sơ chỉ vì chung số điện thoại, chưa xác minh cùng người | Không cho duyệt quan hệ trùng; yêu cầu thêm xác minh, không chuyển chứng từ |
| KT-04 | Hoàn tất điều kiện chặn, còn khoản hoàn có người xử lý và quyền truy cập đã kiểm tra | Cho ngừng theo chính sách giả lập; khoản hoàn vẫn mở và vẫn dẫn tới hồ sơ/lượt gốc |
| KT-05 | Sau ngừng, tìm `LK-7001` và `PT-9101` bằng tài khoản được phép | Mở được dữ liệu gốc, thấy cảnh báo hồ sơ đã ngừng và quan hệ đầu mối; không đổi mã trên lịch sử |
| KT-06 | Tiếp nhận đặt lịch mới trực tiếp vào `HSB-0179` đã ngừng | Bị chặn và có đường sang `HSB-0105` sau kiểm tra quyền; không âm thầm tạo hồ sơ thứ ba |
| KT-07 | Hủy hợp lệ `DV-B` chưa thực hiện | Chi phí còn 800.000; bảo hiểm dự kiến 500.000; người bệnh chịu 300.000; nghĩa vụ hoàn 100.000 |
| KT-08 | Nhấn gửi lại yêu cầu hoàn/confirm ngừng sau mất kết nối | Không tạo khoản hoàn thứ hai; không tạo quyết định hiệu lực thứ hai cho cùng yêu cầu |
| KT-09 | Tạo bản điều chỉnh `KQ-8101` sau ngừng | Không cần kích hoạt lại hồ sơ; bản mới có người duyệt/lý do, bản 1 còn truy được theo quyền, có theo dõi chuyển trả |
| KT-10 | Nhân viên tiếp nhận thử sửa kết quả hoặc duyệt khoản hoàn | Bị từ chối đúng quyền; việc được xem cảnh báo hồ sơ không mở quyền chuyên môn/tài chính |
| KT-11 | Bản xem trước không có lượt mở; ngay sau đó máy khác tạo lượt hợp lệ trước khi xác nhận ngừng | Xác nhận phát hiện thay đổi, yêu cầu đánh giá lại; không dùng bản kê cũ để hoàn tất |
| KT-12 | Thông điệp trạng thái cũ đến sau thông điệp ngừng sử dụng mới | Bên nhận không phục hồi trạng thái cũ; lưu dấu xử lý bản lỗi thời |
| KT-13 | Đến ngày xem xét lưu giữ nhưng khoản hoàn/đối chiếu còn mở | Không tự xóa; nêu rõ điều kiện giữ và công việc đang tham chiếu |
| KT-14 | Kích hoạt lại một hồ sơ không thuộc trường hợp gộp, theo quyết định riêng | Chỉ quyền tạo giao dịch mới thay đổi; lịch đã hủy, chứng từ và phiên bản kết quả không bị đảo |

Khi ghi nhận kết quả kiểm chứng, cần bằng chứng ở cả màn hình và đối tượng nghiệp vụ: mã lịch, mã lượt, mã chứng từ, trạng thái khoản hoàn, phiên bản kết quả và nhật ký. Chỉ chụp màn hình có chữ “Ngừng sử dụng thành công” là chưa đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Xóa hồ sơ cha hoặc xóa dây chuyền khi chọn ngừng sử dụng | Đánh đồng ngừng đăng ký mới với xóa dữ liệu, khiến lượt khám và chứng từ mất đường truy cứu | Sai: xóa `HSB-0179` → Đúng: giữ mã, ghi trạng thái/quyết định và thử tìm lại `LK-7001`, `PT-9101` bằng tài khoản được phép |
| Gộp hai hồ sơ vì cùng số điện thoại rồi cho dùng chung mọi quyền cổng người bệnh | Nhầm thông tin liên hệ với bằng chứng đồng nhất và thẩm quyền đại diện, có thể gộp nhầm người hoặc lộ lịch sử | Xác minh cùng người trước khi duyệt quan hệ; rà riêng quyền của tài khoản/người đại diện; không cộng quyền của hai hồ sơ |
| Chỉ so lịch có cùng mã hồ sơ | Bỏ qua hai mã thuộc cùng người nên không thấy xung đột 08:15–08:20 | So theo quan hệ đồng nhất đã duyệt, dùng khoảng nửa mở và hiện đủ hai mã lịch; không tự hủy lịch do bộ phát hiện xung đột |
| Hoàn toàn bộ 400.000 đồng của `DV-B` cho người bệnh | Không tách bên chịu và tiền thực nộp; ghi sai dòng tiền và nghĩa vụ bảo hiểm | Lập bảng từng dòng: hủy giảm 300.000 phần bảo hiểm dự kiến và 100.000 phần người bệnh; tạo nghĩa vụ hoàn 100.000, chỉ đánh dấu đã chi khi có bằng chứng chi |
| Ghi đè thông tin trên bản kết quả đã phát hành hoặc mở lại hồ sơ để sửa | Dùng trạng thái hồ sơ thay quyền sửa kết quả, mất bản đã chuyển trả và căn cứ duyệt | Tạo bản điều chỉnh có liên kết bản trước, lý do, người duyệt và việc chuyển trả; giữ bản cũ theo quyền mà không kích hoạt hồ sơ |
| Báo hoàn tất theo bản kê cũ hoặc tạo thêm quyết định khi người dùng gửi lại | Không kiểm tra phiên bản và mã yêu cầu tại lúc ghi hiệu lực; có thể bỏ sót chặn hoặc xử lý lặp | Kiểm tra lại điều kiện ngay khi xác nhận; nếu thay đổi thì dừng đánh giá lại; gửi lại cùng yêu cầu phải trả quyết định cũ, không phát sinh khoản hoàn thứ hai |
| Tự xóa khi đến `retention_review_at` hoặc coi sao lưu là đủ để bảo toàn | Nhầm ngày rà soát với quyền hủy và nhầm phục hồi kỹ thuật với tra cứu nghiệp vụ | Chỉ lập danh sách rà soát, giữ đối tượng còn nghĩa vụ; thử tra cứu thường ngày sau lưu trữ bằng mã chứng từ và quyền thực tế, không áp ngày giả lập làm thời hạn pháp luật |

## Bài thực hành

Mỗi bài là một lần giải độc lập, không cộng dồn trạng thái hoặc số tiền giữa các bài. Các dữ kiện đều giả lập, theo múi giờ `+07:00`; không suy diễn quyền lợi bảo hiểm ngoài phần đã cho.

### Bài 1 — Phân loại tác động lúc tiếp nhận yêu cầu

**Đầu vào:** Lúc 09:00 ngày 12/05/2026, `HSB-0179` còn hoạt động, đã xác minh trùng với đầu mối `HSB-0105`; `LK-7002` đang phục vụ. Hai lịch tương lai chưa được quyết định giữ/chuyển/hủy. `LK-7001` đã kết thúc, `KQ-8101` bản 1 đã phát hành và `PT-9101` đã thu hợp lệ.

**Yêu cầu đầu ra:** Lập bảng cho sáu nhóm đối tượng: hồ sơ, lịch, lượt đang phục vụ, lượt cũ, kết quả và chứng từ. Với mỗi nhóm, ghi tác động được phép và điều không được tự làm. Kết luận trạng thái hồ sơ sau khi yêu cầu được chấp nhận xử lý và hai chặn không cho hoàn tất ngừng.

### Bài 2 — Xử lý lịch và ranh giới thời gian

**Đầu vào:** Hai hồ sơ của `NNB-0042` đã được xác minh cùng người. `LA-6201` ở `HSB-0105` là 08:00–08:20 ngày 13/05; `LA-6202` ở `HSB-0179` là 08:15–08:35 cùng ngày; cùng dịch vụ không cho phép chồng lấn. Khoảng thời gian gồm đầu, không gồm cuối. Nhân viên đã ghi nhận người bệnh chọn giữ `LA-6201`. Một nhánh thử độc lập thay giờ `LA-6202` thành 08:20–08:40, chưa có quyết định xử lý lịch này.

**Yêu cầu đầu ra:** Tính đoạn giao ở nhánh gốc; mô tả quyết định và ít nhất bốn dữ kiện cần lưu khi hủy lịch còn lại. Với nhánh biên, kết luận có chồng lấn không và giải thích vì sao vẫn cần phương án cho lịch trên hồ sơ sẽ ngừng.

### Bài 3 — Đối chiếu tiền khi hủy một dòng dịch vụ

**Đầu vào:** `LK-7001` có ba dòng `DV-A`: 600.000 = bảo hiểm dự kiến 400.000 + người bệnh 200.000; `DV-B`: 400.000 = 300.000 + 100.000; `DV-C`: 200.000 = 100.000 + 100.000 đồng. Người bệnh đã nộp 400.000 theo `PT-9101`. Bảo hiểm chưa thanh toán, đề nghị còn nháp. Chỉ `DV-B` chưa thực hiện, không có thuốc đã cấp và đã được duyệt hủy không phí.

**Yêu cầu đầu ra:** Lập bảng trước/sau hủy cho chi phí, phần hai bên chịu, tiền đã nộp, nghĩa vụ hoàn và tiền thu ròng. Nêu giá trị tiền thu ròng ở hai thời điểm: chưa chi hoàn và sau chi hoàn thành công. Chỉ ra chứng từ gốc phải giữ và nơi ghi phần giảm bảo hiểm.

### Bài 4 — Điều chỉnh kết quả và chuỗi bằng chứng sau ngừng

**Đầu vào:** `HSB-0179` đã `INACTIVE`; `KQ-8101` bản 1 thuộc `CD-8101`/`LK-7001` đã phát hành và người bệnh đã nhận. Có yêu cầu sửa thông tin hành chính hợp lệ. Nhân viên tiếp nhận chỉ có quyền xem cảnh báo; đơn vị kết quả có người sửa và người duyệt được phân quyền. `PT-9101` và khoản hoàn của `DV-B` vẫn phải truy về lượt gốc.

**Yêu cầu đầu ra:** Viết luồng 5–7 bước từ tìm kết quả đến theo dõi chuyển trả bản điều chỉnh, nêu hành động bị từ chối với tiếp nhận. Bổ sung chuỗi truy vết tài chính–lượt khám–hồ sơ–quyết định ngừng và bằng chứng ai/lúc nào/lý do cần giữ. Không thay nội dung chuyên môn hoặc hướng dẫn điều trị.

### Bài 5 — Thiết kế nghiệm thu khi còn công việc và có thay đổi

**Đầu vào:** Nhánh A lúc 11:00 có lượt đã kết thúc, lịch đã xử lý, quan hệ trùng đã duyệt; khoản hoàn 100.000 chưa chi và yêu cầu điều chỉnh kết quả đang mở đều có người nhận, hạn xử lý, đường truy cập đã kiểm tra. Nhánh B độc lập giống A nhưng ngay trước xác nhận, một công việc bắt buộc bàn giao bị mất người phụ trách. Một bên nhận tích hợp có thể nhận lại thông điệp trạng thái cũ sau sự kiện ngừng mới. Ngày xem xét lưu giữ giả lập là 31/12/2035; khi ấy khoản hoàn giả định vẫn còn mở.

**Yêu cầu đầu ra:** Viết sáu tiêu chí Cho trước–Khi–Thì cho: quyết định ở A; quyết định ở B; gửi lại cùng yêu cầu; nhận sự kiện cũ; tra cứu bằng quyền phù hợp đồng thời chặn đặt lịch mới; và rà soát lưu giữ còn nghĩa vụ. Nêu vì sao một ảnh “Ngừng sử dụng thành công” không đủ chứng minh nghiệm thu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5</summary>

**Bài 1.**

| Nhóm | Tác động đúng | Không tự làm |
|---|---|---|
| Hồ sơ `HSB-0179` | Chuyển `DEACTIVATION_PENDING` khi yêu cầu được chấp nhận xử lý | Chưa cho `INACTIVE`, không xóa hoặc tái cấp mã |
| Lịch tương lai | Rà soát và xin quyết định giữ/chuyển/hủy | Không hủy đồng loạt hoặc xóa lịch |
| `LK-7002` | Tiếp tục xử lý theo phân công | Không đóng cưỡng bức cho hết chặn |
| `LK-7001` | Giữ nguyên lượt và hồ sơ nguồn | Không đổi liên kết nguồn trong im lặng |
| `KQ-8101` | Giữ bản phát hành và hàng đợi điều chỉnh theo quyền | Không xóa hoặc ghi đè |
| `PT-9101` | Giữ chứng từ và cho đối chiếu/điều chỉnh riêng | Không xóa, sửa tiền gốc hoặc tự hoàn |

Hai chặn là lượt đang phục vụ và lịch tương lai chưa có phương án. Hồ sơ có thể vào đang xem xét để chặn tạo mới, nhưng các giao dịch có vòng đời riêng nên chưa thể kết luận toàn bộ công việc đã xong.

**Bài 2.** Nhánh gốc giao nhau từ `max(08:00, 08:15) = 08:15` đến `min(08:20, 08:35) = 08:20`, tức 5 phút. Giữ `LA-6201`, hủy `LA-6202` theo quyết định đã ghi nhận; lưu mã lịch, hồ sơ nguồn, trạng thái trước/sau, lý do, người thao tác và thời điểm, kèm căn cứ lựa chọn. Không xóa lịch vì còn cần chứng minh nguồn đặt và cách xử lý. Nhánh biên có đầu giao bằng cuối giao tại 08:20 nên không chồng lấn theo khoảng nửa mở. Tuy nhiên, không chồng lấn chưa giải quyết việc lịch còn gắn với hồ sơ sẽ ngừng: vẫn phải có quyết định xử lý lịch và bảo toàn liên kết/lịch sử.

**Bài 3.**

| Chỉ tiêu, đơn vị đồng | Trước hủy | Sau hủy, chưa chi hoàn | Sau chi hoàn thành công |
|---|---:|---:|---:|
| Chi phí ghi nhận | 1.200.000 | 800.000 | 800.000 |
| Bảo hiểm dự kiến chịu | 800.000 | 500.000 | 500.000 |
| Người bệnh phải chịu | 400.000 | 300.000 | 300.000 |
| Người bệnh đã nộp theo phiếu gốc | 400.000 | 400.000 | 400.000 |
| Khoản đã chi hoàn | 0 | 0 | 100.000 |
| Nghĩa vụ hoàn còn mở | 0 | 100.000 | 0 |
| Tiền thu ròng từ người bệnh | 400.000 | 400.000 | 300.000 |

Sau hủy nhưng trước chi, 400.000 đồng vẫn là tiền đã thu ròng, trong đó 100.000 là nghĩa vụ phải hoàn, không phải nghĩa vụ người bệnh còn chịu. Giữ `PT-9101`; ghi chứng từ điều chỉnh và khoản hoàn dẫn về `DV-B`/`LK-7001`/`HSB-0179`. Giảm 300.000 ở đề nghị bảo hiểm nháp, không ghi là đã hoàn tiền cho bảo hiểm vì chưa có tiền bảo hiểm thanh toán.

**Bài 4.** Một luồng sáu bước phù hợp: (1) người được phép tìm `KQ-8101` theo mã kết quả/chỉ định/lượt; (2) kiểm tra yêu cầu, phạm vi sửa và quyền; (3) tạo bản điều chỉnh liên kết bản 1, ghi lý do/người/thời điểm; (4) người có thẩm quyền duyệt và phát hành bản 2; (5) giữ bản 1, đánh dấu có bản thay thế, không xóa dấu từng chuyển trả; (6) chuyển trả bản mới qua kênh được bảo vệ và theo dõi trạng thái giao/nhận. Tiếp nhận bị từ chối sửa/duyệt kết quả dù được thấy cảnh báo. Không cần kích hoạt lại hồ sơ vì đây là công việc cũ có phân quyền riêng.

Chuỗi tài chính phải đọc được là `PT-9101` → dòng phí `DV-B` → chứng từ điều chỉnh/khoản hoàn; các đối tượng đó cùng truy về `LK-7001` → hồ sơ nguồn `HSB-0179` → quan hệ đồng nhất đã duyệt tới `HSB-0105` và quyết định ngừng. Giữ định danh người lập/duyệt/thực hiện, thời điểm, lý do, trạng thái trước/sau và mã tham chiếu ở từng bước; quyền xem chuỗi này không đồng nghĩa quyền xem toàn bộ nội dung kết quả.

**Bài 5.** Sáu tiêu chí mẫu:

1. Cho trước A đủ điều kiện cuối cùng; khi người có quyền xác nhận trên dữ liệu còn hiệu lực; thì hồ sơ thành `INACTIVE`, khoản hoàn/kết quả vẫn mở với chủ sở hữu và quyền xử lý. Điều này tách ngừng tạo mới khỏi nghĩa vụ quá khứ.
2. Cho trước B vừa mất người nhận công việc bắt buộc; khi xác nhận; thì bị chặn và phải cập nhật bàn giao/bản kê, vì điều kiện lúc xem trước không còn đúng.
3. Cho trước quyết định đã ghi nhưng mất phản hồi; khi gửi lại cùng mã yêu cầu; thì trả quyết định cũ, không có quyết định hay khoản hoàn mới, để tránh tác động lặp.
4. Cho trước bên nhận đã có sự kiện ngừng phiên bản mới; khi nhận lại sự kiện trạng thái cũ; thì không phục hồi trạng thái hoạt động, có dấu xử lý lỗi thời và công việc theo dõi nếu cần.
5. Cho trước hồ sơ đã ngừng; khi tài khoản có quyền tìm `PT-9101`/`LK-7001`; thì mở được lịch sử gốc; khi đặt lịch mới trực tiếp vào mã cũ thì bị chặn. Tra cứu lịch sử và tiếp nhận mới là hai quyền/tác động khác nhau.
6. Cho trước đến ngày rà soát giả lập còn khoản hoàn mở; khi lập danh sách lưu giữ; thì giữ đối tượng cần xử lý và hiện mã nghĩa vụ/người phụ trách, không tự xóa vì ngày rà soát không phải quyết định thanh lý.

Ảnh thông báo thành công chỉ chứng minh phản hồi một màn hình. Cần thêm bằng chứng đối tượng nguồn, hàng đợi nghĩa vụ, quyền truy cập, kênh đặt lịch và trạng thái đồng bộ ở bên nhận mới kết luận đã bảo toàn nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Một yêu cầu ngừng mới ở trạng thái nháp có nên chặn đặt lịch ngay không? Vì sao phải phân biệt trạng thái yêu cầu với trạng thái hồ sơ?
2. Hai hồ sơ cùng số điện thoại gia đình đã đủ căn cứ dùng quan hệ đầu mối chung chưa?
3. Hồ sơ ngừng sử dụng có đồng nghĩa người bệnh đã qua đời hoặc tất cả kết quả hết hiệu lực không?
4. Lịch sử phiên bản có thay thế nhật ký truy cập và quyết định từ chối quyền không?
5. Vì sao bảo hiểm từ chối một khoản không tự động làm khoản đó thành nợ người bệnh?
6. Kích hoạt lại hồ sơ có tự phục hồi lịch đã hủy và đảo khoản hoàn đã chi không?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án câu 1–6</summary>

1. **Không trong chính sách bài học.** Nháp mới ghi ý định, chưa phải yêu cầu được chấp nhận xử lý. Chặn ngay sẽ làm gián đoạn tiếp nhận chỉ vì nhân viên mở hoặc lưu nháp màn hình.
2. **Chưa đủ.** Thông tin liên hệ có thể dùng chung giữa nhiều người; phải xác minh cùng người và duyệt quan hệ, rồi rà quyền đại diện riêng để tránh chuyển nhầm dữ liệu hoặc quyền xem.
3. **Không.** Trạng thái này nói về việc dùng hồ sơ đăng ký, không nói về tình trạng sống/chết hay hiệu lực từng kết quả. Các đối tượng và dữ kiện ấy phải có nguồn, trạng thái và quy trình riêng.
4. **Không.** Phiên bản cho biết đối tượng qua các lần thay đổi; nhật ký ghi tác nhân, hành động và kết quả như đọc hoặc bị từ chối. Có lịch sử nội dung không chứng minh đã kiểm soát mọi lần truy cập.
5. **Vì phải xét nguyên nhân từ chối, căn cứ quyền lợi và thỏa thuận chịu phí.** Ngừng/gộp hồ sơ không cấp quyền tự phân bổ nợ; phải ghi phản hồi, đối chiếu và xử lý theo quy trình được duyệt.
6. **Không.** Kích hoạt lại chỉ thay khả năng tạo giao dịch mới. Khôi phục lịch hay đảo tiền tác động tới nguồn lực và chứng từ nên phải qua quyết định/quy trình riêng, giữ lịch sử cũ.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng mã hồ sơ bị ngừng, lý do, phạm vi cơ sở và đầu mối thay thế nếu là hồ sơ trùng; không tái cấp mã cũ.
- [ ] Chỉ duyệt quan hệ trùng sau xác minh cùng người; chặn ánh xạ vòng và không coi chung điện thoại là đủ bằng chứng.
- [ ] Bản kê liệt kê được từng lịch, lượt, chỉ định, kết quả, cấp phát và chứng từ liên quan theo quyền, có thời điểm/phiên bản.
- [ ] Phát hiện lịch chồng lấn qua hai mã hồ sơ cùng người; kiểm thử cả trường hợp giáp ranh giờ kết thúc.
- [ ] Chặn hoàn tất khi còn lượt đang phục vụ, lịch chưa có phương án hoặc công việc bắt buộc chưa có người nhận; không tự đóng/hủy để vượt chặn.
- [ ] Kiểm tra lại bản kê ngay lúc xác nhận và thử gửi lại cùng yêu cầu mà không tạo tác động lặp.
- [ ] Tra từ mã chứng từ/lượt/chỉ định về hồ sơ nguồn sau ngừng; không xóa dây chuyền hoặc đổi liên kết quá khứ không lưu vết.
- [ ] Đối chiếu được chi phí bằng tổng phần các bên chịu; tách tiền đã thu, nghĩa vụ hoàn và tiền đã chi hoàn; giữ chứng từ gốc.
- [ ] Điều chỉnh kết quả giữ bản đã phát hành, lý do và người duyệt; theo dõi chuyển trả bản mới mà không phải kích hoạt hồ sơ.
- [ ] Thử bằng tài khoản tiếp nhận, kết quả, viện phí và đại diện: đủ quyền xử lý việc được giao, từ chối đúng thao tác vượt quyền và có nhật ký phù hợp.
- [ ] Kiểm tra chặn tạo mới ở cả điểm tiếp nhận và kênh tích hợp; có người xử lý lỗi đồng bộ, thông điệp cũ không phục hồi trạng thái mới.
- [ ] Ngày rà soát lưu giữ chỉ sinh việc xem xét; còn nghĩa vụ thì đối tượng cần thiết vẫn được giữ và tra cứu, không áp thời hạn giả lập thành quy định pháp luật.

## 11. Kết luận nghiệp vụ

Một hồ sơ ngừng sử dụng đúng không biến mất khỏi lịch sử. Nó ngừng là đầu vào cho giao dịch mới nhưng vẫn là một mốc nhận diện có thể kiểm chứng của các giao dịch đã phát sinh.

Chất lượng của yêu cầu hệ thống nằm ở bốn điều: chặn được sử dụng mới sai phạm vi; không làm mất hoặc đổi chủ lịch sử; duy trì đường xử lý kết quả, thuốc, tiền và bảo hiểm; truy được ai quyết định, dựa trên điều gì và còn việc gì chưa xong. Gộp hồ sơ, hủy dịch vụ, hoàn tiền và điều chỉnh kết quả phải liên kết chặt với việc ngừng sử dụng, nhưng không bị thay thế bởi một thao tác duy nhất.

## Tài liệu tham khảo

Các liên kết dưới đây đã được kiểm tra khi biên tập. Bài chọn **FHIR R4 v4.0.1** làm phiên bản tham chiếu cụ thể, không khẳng định đây là phiên bản mới nhất hoặc cơ sở bắt buộc dùng FHIR. Chuẩn trao đổi dữ liệu hỗ trợ đối chiếu khái niệm, không thay chính sách cơ sở hay quy định lưu giữ áp dụng; mốc 31/12/2035 và các quy tắc vận hành trong bài là giả lập, không phải tư vấn pháp lý.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra `Patient.active`, `Patient.link` và mục Linking Patients/Duplicate Patient records để phân biệt ngừng dùng hồ sơ với liên kết hồ sơ trùng; không suy ra tự động xóa giao dịch liên quan.
2. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): tra `vread`, `history` và khả năng hệ thống công bố để xác định yêu cầu truy xuất phiên bản; việc có API không bảo đảm cơ sở đã cấu hình lưu lịch sử đầy đủ.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra phạm vi nhật ký kiểm tra, tác nhân, đối tượng, thời điểm và kết quả sự kiện; đối chiếu nhu cầu kiểm soát truy cập, không dùng thay toàn bộ lịch sử nội dung.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tra ranh giới báo cáo kết quả với yêu cầu dịch vụ, ngữ cảnh lượt và kết quả thành phần; chỉ dùng để phân tích liên kết nghiệp vụ, không để diễn giải hay hướng dẫn chuyên môn y tế.
