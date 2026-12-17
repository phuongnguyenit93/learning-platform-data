# Khóa khung giờ để bảo trì thiết bị hoặc thay đổi ca phục vụ

> **Trọng tâm bài học:** phân tích khoảng khóa tài nguyên và thay đổi ca như sự thay đổi năng lực phục vụ, từ xác định lịch bị ảnh hưởng đến điều phối và đối chiếu nghĩa vụ còn mở. **Nguyên tắc cốt lõi:** chỉ chốt lịch khi toàn bộ nguồn lực bắt buộc còn đủ; lệnh khóa không tự hủy lịch, xóa lượt khám, hoàn tiền hoặc sửa kết quả.

## Mục tiêu học tập

- Phân biệt khóa một thiết bị, khóa một phòng, giảm năng lực một ca và ngừng cung cấp một dịch vụ.
- Xác định đúng khoảng thời gian, tài nguyên và danh sách lịch bị tác động theo quy tắc giao khoảng.
- Kiểm chứng khả năng ngăn đặt trùng khi lệnh khóa, thay ca và đặt lịch cùng cập nhật nguồn khả dụng.
- Thiết kế phương án điều phối giữ đúng liên kết hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- Đối chiếu khoản thực thu, phần từng bên chịu và quyền đề nghị, phê duyệt, điều phối, hoàn tiền của từng vai trò.

## 1. Khóa năng lực phục vụ, không xóa các nghiệp vụ đã phát sinh

Một cơ sở y tế có thể cần ngừng nhận lịch trong một khoảng thời gian vì thiết bị không được bố trí phục vụ, phòng không sử dụng được hoặc ca nhân sự thay đổi. Nhìn trên lịch, thao tác này giống việc tô một vùng “không đặt được”. Về nghiệp vụ, nó là một thay đổi nguồn cung có thể ảnh hưởng đến lịch hẹn, lượt khám, chỉ định dịch vụ, số tiền đã thu và quyền lợi dự kiến của người bệnh.

Bài học này tập trung vào phân tích quy trình **khóa khung giờ và điều phối các nghiệp vụ bị ảnh hưởng**. “Bảo trì” chỉ là mã lý do của khoảng thời gian không phục vụ. Không có hướng dẫn sửa chữa, kiểm tra kỹ thuật, vận hành thiết bị, chẩn đoán hay điều trị. Mọi mã, ngày giờ, dữ liệu người bệnh và số tiền bên dưới đều là giả lập.

**Nguyên tắc xuyên suốt:** tạo lệnh khóa không đồng nghĩa hủy lịch; hủy lịch không đồng nghĩa hủy chỉ định; hủy chỉ định không tự động hoàn tiền; thay đổi lịch không cho phép sửa kết quả đã phát hành.

## 2. Xác định đối tượng bị khóa và những đối tượng chỉ bị ảnh hưởng

### 2.1. Đối tượng có năng lực phục vụ

| Đối tượng | Ví dụ giả lập | Ý nghĩa của khóa |
|---|---|---|
| Thiết bị cụ thể | TB-01 | Không phân bổ TB-01 trong khoảng khóa; không mặc nhiên khóa mọi thiết bị cùng loại |
| Phòng cụ thể | P-02 | Không phân bổ phòng đó; những thiết bị nằm trong phòng có thể bị ảnh hưởng theo cấu hình phụ thuộc |
| Ca hoặc nhân sự phục vụ | CA-SANG, NS-11 | Giảm hoặc mất năng lực của ca/nhân sự; không được gắn nhãn “thiết bị hỏng” nếu thiết bị vẫn sẵn sàng |
| Nhóm tài nguyên thay thế | NHOM-TB-A có hai đơn vị | Có thể chỉ giảm một phần năng lực; cần xác định đơn vị nào thực sự không phục vụ |
| Năng lực cung cấp dịch vụ | DV-X | Dịch vụ không còn đủ bộ tài nguyên cần thiết, dù từng tài nguyên có thể chưa bị khóa trực tiếp |

Với một dịch vụ cần đồng thời thiết bị, phòng và nhân sự, một tài nguyên còn trống chưa đủ để nhận lịch. Bộ thay thế cũng phải đúng cơ sở, loại dịch vụ, thời lượng và các điều kiện phân công đã được người có thẩm quyền xác nhận. Phần mềm không tự suy luận rằng hai thiết bị hoặc hai nhân sự có thể thay thế nhau chỉ vì tên gần giống.

Không dùng một lịch hẹn “người bệnh bảo trì” để chiếm chỗ. Cách này làm sai báo cáo số lịch, có thể phát sinh nhắc hẹn, công nợ hoặc hồ sơ người bệnh giả. Khoảng khóa cần là một đối tượng nghiệp vụ riêng.

Để đối chiếu mô hình trao đổi dữ liệu, [HL7 FHIR R4 Schedule](https://hl7.org/fhir/R4/schedule.html) tách khả dụng tài nguyên khỏi thông tin lịch hẹn; [Slot](https://hl7.org/fhir/R4/slot.html) có thể biểu diễn khoảng bận mà không gắn lịch hẹn. Đây là cơ sở tham khảo cho việc tách nguồn cung và cam kết, không phải quy định rằng mọi cơ sở phải triển khai lệnh khóa theo một resource duy nhất.

### 2.2. Các đối tượng y tế cần giữ tách biệt

| Đối tượng | Vai trò | Khi phát sinh khóa |
|---|---|---|
| Hồ sơ người bệnh | Định danh một người và liên kết lịch sử nghiệp vụ | Không tạo hồ sơ mới chỉ để dời lịch; không tự gộp hồ sơ trùng |
| Lịch hẹn | Cam kết hoặc yêu cầu đến một thời điểm, cho một nội dung phục vụ | Có thể cần đổi tài nguyên, đổi giờ hoặc hủy theo phương án được chấp nhận |
| Lượt khám | Lần tiếp nhận/tham gia quy trình thực tế | Một lịch bị đổi không có nghĩa lượt khám đã tiếp nhận phải bị xóa |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ trong quy trình của lượt khám | Trạng thái phải được xử lý riêng; có thể còn hiệu lực dù lịch thực hiện thay đổi |
| Kết quả | Đầu ra của việc thực hiện dịch vụ, có phiên bản và trạng thái phát hành | Không sửa, xóa hay phát hành lại chỉ vì lịch sử dụng tài nguyên thay đổi |
| Khoản thu, phân bổ bên chịu và hồ sơ quyền lợi | Theo dõi khoản đã thu, bên dự kiến thanh toán và việc đối chiếu | Xác định nghĩa vụ điều chỉnh/hoàn thực tế; không coi phần dự kiến bảo hiểm là tiền đã thu |

Một lịch có thể được tạo trước khi có lượt khám hoặc chỉ định. Ngược lại, trong một lượt khám đã tiếp nhận, chỉ định có thể đang chờ một khung thực hiện. Danh sách tác động phải thể hiện liên kết thực tế, không ép mọi trường hợp vào một chuỗi quan hệ bắt buộc.

## 3. Mô hình khoảng khóa và quy tắc tính khả dụng

### 3.1. Dữ liệu tối thiểu của một lệnh khóa

| Nhóm | Trường và ý nghĩa |
|---|---|
| Nhận diện | Mã lệnh khóa, cơ sở, mã tài nguyên/phạm vi bị tác động |
| Thời gian | Bắt đầu, kết thúc, múi giờ, khoảng chuẩn bị/khôi phục nếu cơ sở có quy tắc đặt lịch riêng |
| Tác động năng lực | Toàn bộ hoặc một phần; số đơn vị bị giảm; định danh đơn vị khi cần tránh tính trùng |
| Lý do | Bảo trì theo kế hoạch, ngừng phục vụ ngoài kế hoạch, thay đổi ca hoặc lý do được cấu hình |
| Quy trình | Người đề nghị, người duyệt, trạng thái, thời điểm công bố, hạn xử lý tác động |
| Phạm vi phục vụ | Dịch vụ bị ảnh hưởng, bộ tài nguyên phụ thuộc và phiên bản cấu hình áp dụng |
| Kiểm soát | Phiên bản lệnh, mã yêu cầu chống gửi trùng, nguồn khởi tạo |
| Truy vết | Danh sách lịch/chỉ định liên quan, phương án xử lý, lịch sử trước-sau, người thực hiện |

Thông tin dành cho người đặt lịch chỉ cần thể hiện “không phục vụ” hoặc lý do được phép công khai. Ghi chú nội bộ không nên chứa chẩn đoán hoặc thông tin người bệnh không cần thiết để quản lý năng lực.

### 3.2. Biên thời gian phải nhất quán

Trong bài này, khoảng thời gian dùng quy ước **[bắt đầu, kết thúc)**: bao gồm đầu, không bao gồm cuối. Hai khoảng giao nhau khi:

```text
bat_dau_A < ket_thuc_B VÀ bat_dau_B < ket_thuc_A
```

Vì vậy, khóa 09:00–10:00:

- Không giao với lịch 08:40–09:00.
- Giao với lịch 09:00–09:20 và lịch 09:40–10:00.
- Không giao với lịch bắt đầu đúng 10:00.
- Giao với lịch 08:50–09:10, dù lịch đó bắt đầu trước giờ khóa.

Kết luận này chỉ đúng khi thời lượng chiếm tài nguyên đã đầy đủ. Nếu cấu hình yêu cầu thêm thời gian chuẩn bị hoặc bàn giao, hệ thống phải tính cả phần đó thành khoảng chiếm dụng, không chỉ so giờ hẹn hiển thị. Bài tập bên dưới giả định không có khoảng đệm để kết quả tính toán rõ ràng.

Lệnh có kết thúc không lớn hơn bắt đầu phải bị từ chối. Khóa qua nửa đêm cần ngày kết thúc cụ thể; không suy đoán từ hai giá trị giờ. Với khóa lặp theo ca, cần mô tả ngày áp dụng, ngày ngoại lệ và từng lần phát sinh để có thể hủy một lần mà không hủy cả chuỗi.

### 3.3. Khả dụng là phần giao của các ràng buộc

Với tài nguyên `r` tại thời điểm `t`, có thể diễn đạt:

```text
Năng lực hữu hiệu = năng lực theo lịch làm việc - phần bị khóa thực tế
Năng lực còn lại = năng lực hữu hiệu - phần đã phân bổ - phần giữ chỗ còn hiệu lực
```

Một yêu cầu chỉ được nhận nếu **mọi tài nguyên bắt buộc đều đủ năng lực trên toàn bộ thời lượng yêu cầu**. Không lấy trung bình cả giờ hoặc chỉ kiểm tra thời điểm bắt đầu. Một thiết bị một đơn vị đã bị khóa thì không thể phục vụ thêm một lịch trên chính thiết bị ấy, dù nhân sự vẫn rảnh.

Các lưu ý khi cụ thể hóa quy tắc:

- Không trừ hai lần khi hai lệnh khóa cùng che phủ đúng một thiết bị. Khả dụng dựa trên phần năng lực thực sự bị mất, không phải tổng số bản ghi khóa.
- Không gỡ khả dụng về mức cũ khi hủy một trong hai lệnh khóa chồng nhau nếu lệnh còn lại vẫn có hiệu lực.
- Không trừ đồng thời “khóa phòng” và “khóa thiết bị trong phòng” thành hai đơn vị mất của cùng một thiết bị.
- Nhóm có hai thiết bị không có nghĩa mọi dịch vụ đều có năng lực hai. Cần kiểm tra từng thiết bị có đáp ứng dịch vụ và còn đủ tài nguyên đi kèm hay không.
- Khi nguồn cung giảm dưới số đã phân bổ, ghi nhận xung đột cần xử lý. Không che xung đột bằng cách ép số còn lại thành 0 rồi coi mọi lịch cũ là hợp lệ.

## 4. Vòng đời lệnh khóa và thay đổi ca

### 4.1. Tách trạng thái lệnh khóa khỏi trạng thái xử lý lịch

Một thiết kế có thể dùng các trạng thái sau. Tên trạng thái có thể đổi, nhưng ý nghĩa phải rõ.

| Trạng thái | Có ngăn đặt mới không? | Điều kiện và ý nghĩa |
|---|---|---|
| Nháp | Không | Đang soạn; chưa phải cam kết ngừng phục vụ |
| Chờ duyệt | Không, trừ khi có lệnh tạm chặn riêng | Đã tính tác động tại một phiên bản nhưng chưa được công bố |
| Tạm chặn đặt mới | Có, trong phạm vi và thời hạn xác định | Dùng khi phát sinh ngừng phục vụ cần ngăn nhận thêm ngay; lịch cũ vẫn cần xử lý |
| Đã công bố | Có cho khoảng thời gian đã công bố | Chặn cả việc đặt trước cho một ngày trong tương lai; không cần đợi tới giờ khóa |
| Đang trong khoảng khóa | Có | Đồng hồ đã đi vào khoảng khóa; không có nghĩa mọi việc ảnh hưởng đã được giải quyết |
| Đã kết thúc | Không do chính lệnh này đối với thời gian tiếp theo | Khoảng khóa đã qua; lịch sử và việc đối chiếu còn tồn tại |
| Đã hủy | Không do chính lệnh này | Thu hồi lệnh, nhưng vẫn tính các khóa và phân bổ khác còn hiệu lực |

“Tạm chặn” phải có người chịu trách nhiệm, thời hạn rà soát và đường xử lý khi quá hạn. Không để lệnh tạm treo vô thời hạn. Việc hết hạn tạm chặn không được tự mở đặt lại nếu một lệnh công bố hoặc xác nhận ngừng phục vụ khác vẫn tồn tại.

Mỗi lịch bị ảnh hưởng có trạng thái riêng, chẳng hạn: chưa phân công xử lý, đang liên hệ, đang giữ phương án thay thế, đã chấp nhận đổi lịch, đã xác nhận hủy, chờ hoàn tiền, đã đối chiếu. Không gom các trạng thái đó vào một cột “đã xử lý”. Lịch có thể đã đổi nhưng khoản hoàn vẫn chưa hoàn tất.

### 4.2. Luồng đối với khóa theo kế hoạch

1. **Đề nghị:** chọn đúng tài nguyên/phạm vi, ngày giờ, mức giảm năng lực và lý do. Kiểm tra lệnh tương tự hoặc thời gian giao nhau.
2. **Tính tác động:** tìm lịch hẹn, giữ chỗ, lượt đã tiếp nhận và chỉ định đang gắn với tài nguyên. Ghi rõ thời điểm và phiên bản đánh giá.
3. **Đề xuất cách xử lý:** giữ nguyên nếu không giao; đổi tài nguyên đủ điều kiện; đổi giờ; hoặc hủy theo quy trình. Một gợi ý không phải lịch mới đã xác nhận.
4. **Thẩm quyền và trao đổi:** người phụ trách duyệt phạm vi khóa; bộ phận điều phối liên hệ người bệnh khi cần và lưu chấp nhận/từ chối. Không thông báo hàng loạt khi phương án còn là nháp.
5. **Kiểm tra lại trước khi chốt:** đánh giá dữ liệu mới nhất, điều kiện thực hiện từng phương án và toàn bộ bộ tài nguyên; tính lại tác động nếu có thay đổi cạnh tranh. Có thể dùng tạm chặn đặt mới trong lúc xử lý để tránh phát sinh thêm lịch.
6. **Chốt chuyển đổi và công bố:** ghi nhận các giao dịch chuyển lịch, hủy/điều chỉnh liên quan được duyệt; công bố khóa khi không còn cam kết xung đột theo điều kiện bên dưới. Chỉ gửi xác nhận chuyển/hủy sau giao dịch tương ứng đã chốt. Lỗi gửi tin không được làm mất lịch đã chuyển thành công; theo dõi gửi lại riêng.
7. **Theo dõi và đóng:** kiểm tra các tác động còn mở, khoản hoàn/đối chiếu và việc mở lại khả dụng. Không tự kéo lịch đã dời về giờ cũ khi khóa kết thúc.

Trong luồng kế hoạch của ví dụ hoàn chỉnh bên dưới, chỉ công bố khi các chuyển đổi cần thiết đã chốt, hoặc được chốt phối hợp cùng việc công bố mà không để lại cam kết xung đột. Việc nhập một phương án được duyệt nhưng chưa giữ/chốt khung đích không đáp ứng điều kiện đó. Tạm chặn đặt mới giúp xử lý khoảng chờ; nó không chứng minh các lịch cũ đã được giải quyết.

```mermaid
flowchart TD
    A["Đề nghị đúng tài nguyên và khoảng thời gian"] --> B["Tính tác động theo phiên bản khả dụng"]
    B --> C["Tạm chặn đặt mới theo quyền và thời hạn nếu cần"]
    C --> D["Duyệt phương án và ghi chấp nhận cần thiết"]
    D --> E["Kiểm tra bộ tài nguyên và giữ chỗ đích có hạn"]
    E --> F{"Điều kiện còn hợp lệ tại lúc chốt?"}
    F -->|Không| B
    F -->|Có| G["Chốt chuyển hoặc hủy và giữ các liên kết gốc"]
    G --> H{"Còn cam kết xung đột với khoảng khóa?"}
    H -->|Có| D
    H -->|Không| I["Kiểm tra lại và công bố khóa"]
    I --> J["Thông báo đúng trạng thái đã chốt"]
    J --> K["Theo dõi việc còn mở và mở lại theo ràng buộc hiện tại"]
```

Sơ đồ mô tả nghiệp vụ khóa theo kế hoạch, không phải thao tác bảo trì. Với trường hợp ngoài kế hoạch, cơ sở có thể tạm chặn trước theo thẩm quyền nhưng vẫn phải ghi nhận, phân công và giải quyết từng cam kết cũ.

Khi việc ngừng phục vụ xảy ra ngoài kế hoạch, cần cho phép người được ủy quyền tạm chặn đặt mới ngay, rồi xử lý các cam kết cũ có lưu vết. Đây là ngoại lệ về trình tự phê duyệt, không phải quyền tự xóa lịch hoặc dừng một dịch vụ đang thực hiện. Các quyết định liên quan đến việc tiếp tục phục vụ trong thực tế thuộc người có thẩm quyền tại cơ sở; hệ thống chỉ ghi nhận quyết định và trạng thái, không đưa ra chỉ dẫn chuyên môn.

### 4.3. Luồng thay đổi ca có thêm ràng buộc gì?

Thay ca phải chỉ rõ đang thay **lịch làm việc gốc** hay tạo **ngoại lệ cho một ngày**. Nếu đổi ca chuẩn, cần có ngày bắt đầu hiệu lực và phạm vi các ngày được áp dụng; không sửa ngược lịch sử đã phục vụ.

Ví dụ, NS-11 có ca 13:00–17:00, nhưng ngày 23/09/2026 chỉ phục vụ đến 16:00. Ngoại lệ này làm mất năng lực NS-11 trong 16:00–17:00. Nó không chứng minh TB-01 bị hỏng. Nếu NS-12 được đề xuất thay, hệ thống vẫn cần xác nhận ca thực tế, khả năng phân công cho dịch vụ, không trùng lịch và quyền phê duyệt. Chỉ sau đó mới dùng NS-12 làm phương án giữ năng lực.

Đối với một lần thay ca, phiếu tác động phải cho biết:

- Những lịch nào mất nhân sự, nhưng vẫn còn phòng và thiết bị.
- Những lịch nào đã được chuyển sang người thay thế đủ điều kiện.
- Những lịch nào phải đổi giờ hoặc chờ quyết định, và ai đang phụ trách.
- Các thay đổi chỉ áp dụng ngày đó hay cả chuỗi lịch trong tương lai.

## 5. Điều phối lịch bị ảnh hưởng mà không làm lệch hồ sơ và viện phí

### 5.1. Bảng quyết định theo tình trạng thực tế

| Trường hợp | Hành vi cần phân tích |
|---|---|
| Giữ chỗ chưa xác nhận | Cân nhắc thu hồi theo chính sách đã công bố; thông báo đúng trạng thái, không gọi là đã hủy lịch xác nhận |
| Lịch xác nhận, chưa tiếp nhận | Đề xuất đổi tài nguyên/giờ hoặc hủy; ghi nhận người chấp nhận phương án và thời điểm |
| Đã tiếp nhận, chỉ định chưa thực hiện | Giữ lượt khám và liên kết chỉ định; điều phối khung thực hiện, không tự tạo lượt mới để né xung đột |
| Dịch vụ đang thực hiện | Chuyển cho đầu mối vận hành có thẩm quyền; không tự đổi trạng thái thành “chưa thực hiện” hoặc giải phóng tài nguyên |
| Dịch vụ đã thực hiện, chưa phát hành kết quả | Không hủy như dịch vụ chưa làm; bảo toàn trạng thái và xử lý đầu ra theo quy trình đã được phân quyền |
| Đã phát hành kết quả | Khóa lịch không thay đổi kết quả; nếu có lỗi thực sự, dùng quy trình điều chỉnh kết quả riêng có lưu vết |
| Lịch có thu tiền hoặc quyền lợi dự kiến | Tách quyết định lịch, trạng thái chỉ định và quyết định tài chính; không đánh dấu hoàn tất toàn bộ chỉ vì đã nhắn người bệnh |

Chuyển lịch nên lưu mã lịch gốc, mã lịch/phiên bản mới, lý do, tài nguyên cũ-mới và liên kết đến lệnh khóa. Nếu tạo bản ghi lịch mới, phải giữ quan hệ thay thế, không để cả hai bản cùng ở trạng thái xác nhận chiếm năng lực. Không đếm một người bệnh thành hai lượt phục vụ chỉ vì đổi giờ.

### 5.2. Hồ sơ trùng không phải lý do tự gộp trong lúc điều phối

Nếu LH-02 trỏ tới NB-101 và LH-03 trỏ tới NB-909 nhưng có dấu hiệu cùng một người, nhân viên điều phối chỉ đánh dấu cần xác minh định danh theo quyền. Không gộp dựa trên tên hoặc số điện thoại giống nhau. Tên giống có thể là hai người khác nhau; số liên lạc cũng có thể dùng chung.

Sau khi người có quyền xác nhận gộp, giữ mã tham chiếu cũ, liên kết sang hồ sơ chuẩn và lịch sử người thực hiện. Mã lịch, chỉ định và giao dịch thu vẫn phải truy ra được từ mã cũ. Cần kiểm tra lại số lịch sau gộp: hai lịch có thể là hai dịch vụ khác nhau, không được tự hủy một lịch vì “trùng người”.

### 5.3. Tách số tiền đã thu khỏi phần từng bên dự kiến chịu

Một dịch vụ giả lập có giá 1.200.000 đồng, với phân bổ hiện tại:

| Bên | Số tiền | Tình trạng trong ví dụ |
|---|---:|---|
| Người bệnh | 300.000 đồng | Đã thu |
| Đơn vị tài trợ | 200.000 đồng | Đã thu |
| Bảo hiểm | 700.000 đồng | Dự kiến chi trả, chưa gửi yêu cầu thanh toán |
| Tổng giá trị | 1.200.000 đồng | Chỉ có 500.000 đồng thực sự đã thu |

Giả sử cơ sở đã phê duyệt hủy toàn bộ dịch vụ chưa thực hiện và hoàn đủ khoản đã thu, không có phí hủy trong tình huống giả lập. Hồ sơ xử lý phải thể hiện:

- Chỉ định chuyển sang trạng thái hủy với lý do và người duyệt, không chỉ hủy lịch.
- Khoản 300.000 đồng được đưa vào quy trình hoàn cho người bệnh, khoản 200.000 đồng vào quy trình hoàn cho đơn vị tài trợ theo nguồn thu gốc.
- Khoản 700.000 đồng được gỡ khỏi phần quyền lợi dự kiến của dịch vụ bị hủy; không ghi “hoàn bảo hiểm 700.000” khi chưa nhận tiền.
- Chứng từ và bút toán gốc còn được truy vết; ghi giao dịch điều chỉnh/hoàn liên quan theo quy trình tài chính của cơ sở, không xóa dấu thu ban đầu.
- “Chờ hoàn” khác “đã hoàn”; chỉ xác nhận đã hoàn sau khi có bằng chứng giao dịch thành công.

Nếu dịch vụ đã thực hiện một phần hoặc yêu cầu bảo hiểm đã gửi, ví dụ trên không còn áp dụng trực tiếp. Phải chuyển sang luồng đối chiếu phù hợp, xác minh khoản thực nhận và trạng thái yêu cầu, không tự suy ra quyền hoàn. Bài học không đặt ra chính sách phí hay quy tắc bảo hiểm cho một cơ sở thực tế.

### 5.4. Điều chỉnh kết quả là quy trình độc lập

Nếu trong quá trình kiểm tra tác động phát hiện một kết quả được gắn sai thông tin hành chính, lệnh khóa không phải thẩm quyền sửa. Yêu cầu điều chỉnh phải đi tới vai trò được phép, lưu phiên bản trước-sau, lý do, người phê duyệt và thời điểm phát hành lại nếu có. Người điều phối chỉ cần thấy trạng thái xử lý phù hợp quyền, không cần đọc nội dung kết quả. Không ghi đè kết quả cũ hoặc đổi ngày thực hiện để phù hợp với lịch mới.

## 6. Quyền truy cập, cạnh tranh cập nhật và thông báo

### 6.1. Phân quyền theo việc cần làm

| Vai trò | Quyền cần có | Không mặc nhiên được phép |
|---|---|---|
| Đầu mối quản lý tài nguyên | Đề nghị khóa, xem năng lực và tổng số lịch bị ảnh hưởng | Xem toàn bộ hồ sơ hay kết quả người bệnh |
| Người duyệt vận hành | Duyệt phạm vi, thời gian và ngoại lệ; phân công xử lý | Tự hoàn tiền nếu không có quyền tài chính |
| Điều phối/tiếp nhận | Xem thông tin liên hệ tối thiểu, lịch và trạng thái cần điều phối | Đổi nội dung kết quả hoặc gộp hồ sơ |
| Vai trò quản lý định danh | Xác minh, phê duyệt gộp theo phạm vi được giao | Điều chỉnh giao dịch thu chỉ vì đã gộp hồ sơ |
| Thu ngân/kế toán | Xem khoản thu, bên chịu, quyết định hủy và xử lý hoàn theo quyền | Sửa chỉ định hoặc kết quả vượt quyền |
| Vai trò quản lý quyền lợi | Kiểm tra phân bổ và trạng thái yêu cầu thanh toán | Coi phần dự kiến được duyệt là chắc chắn đã thu |
| Vai trò quản lý kết quả | Điều chỉnh/phê duyệt phiên bản kết quả trong phạm vi được giao | Dùng quyền kết quả để công bố khóa tài nguyên |
| Người đặt lịch trên cổng | Xem khả dụng và lịch của mình | Xem danh sách người bệnh khác hay ghi chú nội bộ |

Cơ sở cần quy định rõ việc một người có thể đồng thời đề nghị và duyệt hay không, đặc biệt với ngoại lệ ngoài kế hoạch. Dù được kiêm nhiệm, từng hành động vẫn phải có nhật ký. Quyền theo cơ sở/phòng ban cũng phải được kiểm tra, không chỉ theo tên vai trò.

### 6.2. Đặt lịch và khóa phải dùng cùng một nguồn khả dụng có thẩm quyền

Một danh sách tác động lúc 14:00 có thể không còn đúng lúc 14:05. Nếu trong khoảng đó có lịch mới, việc phê duyệt trên danh sách cũ tạo ra đặt trùng.

Yêu cầu nghiệp vụ khi công bố khóa hoặc chốt lịch:

```text
Đọc phiên bản khả dụng hiện tại của phạm vi tài nguyên/thời gian.
Kiểm tra toàn bộ khoảng chiếm dụng và các cam kết đang còn hiệu lực.
Chỉ ghi thay đổi nếu phiên bản và điều kiện vẫn đúng tại lúc chốt.
Nếu có thay đổi cạnh tranh: từ chối chốt bằng dữ liệu cũ, tính lại tác động.
Ghi một kết quả duy nhất cho mỗi mã yêu cầu; gửi lại không tạo bản ghi trùng.
```

Đây là yêu cầu tính nhất quán, không bắt buộc một công nghệ cụ thể. Thay đổi ca, khóa phòng, đặt trực tiếp, đặt qua cổng và giữ chỗ phải cùng chịu quy tắc này. Chỉ làm mới giao diện không đủ bảo đảm.

[HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) cũng lưu ý rằng thấy giờ khả dụng không bảo đảm yêu cầu đặt sẽ được nhận. Quy tắc phiên bản, giữ chỗ có hạn và chống gửi trùng trong bài là thiết kế nghiệp vụ đề xuất để xử lý rủi ro đó, không phải cơ chế khóa đồng thời do FHIR tự cung cấp.

Khi chuyển lịch, không nên giải phóng giờ cũ trước rồi mới thử giờ mới. Cần một giao dịch chuyển bảo đảm không tạo lịch trùng, hoặc một quy trình giữ chỗ đích có hạn rõ ràng rồi chốt chuyển có kiểm tra lại. Nếu chốt thất bại, không báo “đã đổi thành công”; giữ trạng thái cũ hoặc trạng thái chờ xử lý đúng như giao dịch thực tế. Phương án giữ chỗ không được duy trì vô hạn.

### 6.3. Nội dung thông báo phải khớp trạng thái

- **Chưa có phương án được chấp nhận:** thông báo lịch bị ảnh hưởng và cách liên hệ; không khẳng định đã đổi giờ.
- **Đang giữ phương án:** nêu khung đề xuất và hạn xác nhận, không gọi đó là lịch đã chốt.
- **Đã chuyển thành công:** ghi thời gian, địa điểm/tài nguyên cần công khai và đầu mối hỗ trợ; chỉ gửi sau khi giao dịch đã chốt.
- **Đã hủy, chờ hoàn:** nói riêng tình trạng hủy và tình trạng hoàn, không gộp thành “đã giải quyết xong”.

Nhật ký thông báo lưu người nhận, kênh, nội dung mẫu/phiên bản, thời điểm gửi và kết quả gửi. Tránh đưa thông tin nhạy cảm lên nội dung hiển thị công khai hoặc gửi nhầm sang liên hệ cũ khi hồ sơ đang cần xác minh. Lỗi gửi cần được phân công xử lý lại, không tự khôi phục lịch cũ.

Khi xác định nội dung nhật ký và quyền xem nhật ký, có thể tra [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Nhật ký truy cập/thao tác giúp kiểm tra ai đã làm gì và kết quả ra sao; nó không thay thế quyết định phê duyệt nghiệp vụ hay bằng chứng hoàn tiền.

## 7. Ví dụ hoàn chỉnh: một khoảng khóa, nhiều nghĩa vụ khác nhau

### 7.1. Dữ kiện để tự phân tích

Ngày 21/09/2026, múi giờ Asia/Ho_Chi_Minh, cơ sở CS-A cung cấp dịch vụ giả lập DV-X từ 08:00 đến 12:00. Mỗi lịch chiếm 20 phút, không có khoảng đệm. Mỗi lịch cần đồng thời TB-01, P-02 và NS-11; mỗi tài nguyên có năng lực một. Không có bộ thay thế nào đã được xác minh. Đề nghị khóa K-07 áp dụng cho TB-01 từ 09:00 đến 10:00, lý do “không bố trí phục vụ để bảo trì”.

| Lịch | Khung hiện tại | Hồ sơ | Trạng thái và liên kết |
|---|---|---|---|
| LH-01 | 08:40–09:00 | NB-100 | Đã xác nhận, chưa tiếp nhận |
| LH-02 | 09:00–09:20 | NB-101 | Đã xác nhận; chỉ định CD-02 chưa thực hiện; có phân bổ 1.200.000 đồng như mục 5.3 |
| LH-03 | 09:20–09:40 | NB-909 | Đã xác nhận, chưa tiếp nhận; chưa thu tiền |
| LH-04 | 09:40–10:00 | NB-104 | Đã tiếp nhận vào LK-04; chỉ định CD-04 đang chờ thực hiện; chưa thu tiền |
| LH-05 | 10:00–10:20 | NB-105 | Đã xác nhận, chưa tiếp nhận |

Có dấu hiệu NB-101 và NB-909 có thể là hồ sơ trùng, nhưng **chưa được xác minh**. Khung 10:20–10:40 và 10:40–11:00 chưa có phân bổ hay giữ chỗ tại thời điểm lấy dữ liệu.

Các phương án được thảo luận sau đó:

- Người có thẩm quyền và bên liên quan đã chấp nhận hủy DV-X của LH-02, chưa thực hiện, hoàn đủ khoản thực thu theo dữ kiện mục 5.3.
- LH-03 được đề xuất chuyển sang 10:20–10:40, chưa có chấp nhận của người bệnh và chưa có giữ chỗ đích.
- Đầu mối vận hành đề xuất CD-04 thực hiện trong khung 10:40–11:00; đây mới là đề xuất, chưa phải giao dịch chuyển thành công.

Hãy xác định:

1. Những lịch nào giao với khoảng khóa? Tại sao hai lịch sát biên có kết luận khác những lịch nằm bên trong?
2. Có thể coi K-07 là đã xử lý hoàn toàn ngay sau khi nhập ba phương án trên không?
3. Cần giữ hay thay đổi những liên kết nào khi điều phối LH-04?
4. Số tiền phải đưa vào quy trình hoàn của LH-02 là bao nhiêu, cho những bên nào? Xử lý phần bảo hiểm dự kiến thế nào?
5. Có được gộp NB-101 và NB-909 trước để làm danh sách tác động ngắn hơn không?
6. Nếu một người khác đặt 10:20–10:40 trước khi LH-03 chốt chuyển, hệ thống phải phản hồi thế nào?

### 7.2. Tự đối chiếu

<details>
<summary>Gợi ý cho sáu câu phân tích tình huống</summary>

1. **LH-02, LH-03 và LH-04 bị ảnh hưởng trực tiếp.** LH-01 kết thúc đúng 09:00 và LH-05 bắt đầu đúng 10:00 nên không giao theo quy ước [bắt đầu, kết thúc). Chúng vẫn chỉ hợp lệ nếu các điều kiện nguồn cung khác không thay đổi.
2. **Chưa xử lý xong.** LH-03 chưa có chấp nhận hay giữ chỗ; CD-04 chưa chuyển thành công; LH-02 còn các bước hủy và hoàn cần xác nhận giao dịch. Có thể tạm chặn đặt mới trong khi xử lý, nhưng không coi các cam kết cũ là đã biến mất. Trước công bố theo luồng kế hoạch phải kiểm tra lại tác động và phương án.
3. Giữ **LK-04, CD-04 và hồ sơ NB-104**. Cập nhật phân bổ thực hiện khi phương án được duyệt và chốt; giữ lịch sử khung cũ và lý do. Không tạo một lượt khám mới hoặc đánh dấu đã thực hiện chỉ vì có giờ mới.
4. Đưa **500.000 đồng thực thu** vào quy trình hoàn: 300.000 cho người bệnh, 200.000 cho đơn vị tài trợ theo nguồn thu gốc. Loại 700.000 khỏi phần quyền lợi dự kiến của dịch vụ hủy, không lập hoàn tiền bảo hiểm chưa nhận. Chưa được báo “đã hoàn” chỉ từ quyết định phê duyệt.
5. **Không.** Dấu hiệu trùng chỉ mở yêu cầu xác minh; không có thẩm quyền gộp tự động. Dù sau này được gộp, vẫn cần bảo toàn hai lịch và các giao dịch để xác định nghiệp vụ thật sự.
6. Đề xuất trên dữ liệu cũ không tạo quyền giữ chỗ. Hệ thống phải kiểm tra tại lúc chốt, từ chối xung đột và đưa LH-03 về tình trạng cần chọn phương án khác. Không đẩy lịch vừa được đặt hợp lệ ra ngoài hoặc chốt cả hai lịch.

</details>

### 7.3. Sản phẩm đầu ra và diễn tiến đến bàn giao

Để hoàn tất cùng tình huống, bổ sung **các giả định kết thúc giả lập** sau: người có thẩm quyền duyệt phạm vi K-07; LH-03 chấp nhận khung mới; đầu mối được phân quyền chấp nhận phân bổ mới cho CD-04; toàn bộ TB-01, P-02 và NS-11 còn đủ tại hai khung đích lúc chốt. Không có giữ chỗ hay khóa khác cạnh tranh trong nhánh thành công này. Các bằng chứng giao dịch nêu dưới đây là dữ liệu mô phỏng, không phải giao dịch thực tế.

| Bước | Hành động được ghi nhận | Đầu ra có thể nghiệm thu |
|---|---|---|
| 1 | Lập K-07 cho TB-01, CS-A, 21/09/2026 09:00–10:00 Asia/Ho_Chi_Minh; tạo tạm chặn TC-07 theo quyền trong lúc điều phối | Danh sách tác động gồm LH-02, LH-03, LH-04; có phiên bản đánh giá, người phụ trách và hạn rà soát TC-07 trước khi công bố |
| 2 | Chốt hủy LH-02 và CD-02 theo quyết định đã được chấp nhận; mở hai yêu cầu hoàn đúng nguồn thu | LH-02 hủy; CD-02 hủy chưa thực hiện; 300.000 đồng chờ hoàn người bệnh, 200.000 đồng chờ hoàn đơn vị tài trợ; gỡ 700.000 đồng quyền lợi dự kiến |
| 3 | Ghi chấp nhận, giữ khung đích còn hiệu lực và chốt chuyển từng lịch với kiểm tra lại phiên bản | LH-03 phiên bản mới ở 10:20–10:40; LH-04 phiên bản mới ở 10:40–11:00; mỗi bản cũ không còn chiếm khung gốc; LK-04, CD-04, NB-104 không đổi định danh |
| 4 | Kiểm tra lại toàn bộ khoảng 09:00–10:00 không còn cam kết xung đột, công bố K-07 rồi kết thúc TC-07 theo liên kết thay thế | K-07 chặn đặt mới từ lúc công bố cho khoảng tương lai đã nêu; không có khe hở nhận lịch giữa hai lệnh; lịch và chỉ định cũ còn truy vết |
| 5 | Gửi xác nhận sau giao dịch; nhận bằng chứng hoàn giả lập HT-02-NB và HT-02-TT thành công, đối chiếu theo nguồn thu | Hoàn thực tế 300.000 đồng cho người bệnh và 200.000 đồng cho đơn vị tài trợ, tổng 500.000 đồng; chứng từ gốc vẫn còn; tiền bảo hiểm nhận và hoàn đều bằng 0 trong nhánh này |
| 6 | Khi hết khoảng khóa, tính lại khả dụng từ lịch làm việc và các ràng buộc hiện hành; bàn giao yêu cầu xác minh định danh còn mở | K-07 kết thúc; không khôi phục LH-02 hoặc kéo LH-03/LH-04 về giờ cũ; NB-101 và NB-909 vẫn tách cho đến quyết định xác minh riêng |

**Bảng kết quả lịch sau chốt:**

| Lịch | Trạng thái/khung cuối của nhánh thành công | Liên kết được bảo toàn |
|---|---|---|
| LH-01 | Giữ nguyên 08:40–09:00 | NB-100, không đổi vì không giao khóa |
| LH-02 | Hủy, không có lịch thay thế | NB-101, CD-02, K-07, quyết định hủy và hai nguồn thu/hoàn |
| LH-03 | Xác nhận 10:20–10:40 | NB-909, phiên bản cũ 09:20–09:40, K-07 và bằng chứng chấp nhận |
| LH-04 | Khung thực hiện đổi thành 10:40–11:00; đã tiếp nhận, chưa thực hiện dịch vụ | NB-104, LK-04, CD-04, phiên bản cũ 09:40–10:00 và K-07 |
| LH-05 | Giữ nguyên 10:00–10:20 | NB-105, không đổi vì không giao khóa |

**Các điểm phân tích thiết kế:**

1. **Khoảng khóa và trạng thái tác động tách nhau:** công bố được kiểm chứng bằng năng lực và cam kết; trạng thái hoàn tiền, xác minh định danh được theo dõi riêng để không che nghĩa vụ còn mở.
2. **Biên nửa mở và toàn bộ bộ tài nguyên:** bảo toàn hai lịch sát biên, nhưng chỉ nhận khung đích khi thiết bị, phòng và nhân sự cùng đủ trên cả 20 phút. Nhờ vậy không hy sinh một lịch hợp lệ chỉ vì màn hình làm tròn giờ.
3. **Phiên bản và một kết quả cho một yêu cầu:** chốt chuyển không để cả khung cũ lẫn khung mới cùng được xác nhận chiếm năng lực; gọi lại cùng mã yêu cầu chỉ trả kết quả đã ghi.
4. **Đối chiếu theo bên đã trả:** giá 1.200.000 đồng không phải số phải hoàn. Chỉ 500.000 đồng thực thu có luồng hoàn, còn 700.000 đồng là điều chỉnh quyền lợi dự kiến.
5. **Giữ định danh và giới hạn quyền:** đổi phân bổ CD-04 không tạo lượt mới, dấu hiệu hồ sơ trùng không cho phép tự gộp, lệnh khóa không cho phép điều chỉnh kết quả.

**Bộ tiêu chí chấp nhận cho sản phẩm mẫu:**

| Mã | Given — Dữ kiện | When — Thao tác | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | K-07 là [09:00,10:00), không có đệm | Tính tác động trên năm lịch đầu vào | Chỉ LH-02, LH-03, LH-04 thuộc danh sách giao khóa |
| AC-02 | LH-03 chưa chấp nhận hoặc chưa chốt khung đích | Yêu cầu công bố như đã giải quyết toàn bộ xung đột | Không xác nhận hoàn tất; lưu việc còn mở và duy trì cơ chế chặn đặt mới theo quyền |
| AC-03 | Đủ chấp nhận, tài nguyên và phiên bản tại lúc chốt | Chuyển LH-04 | Giữ LK-04/CD-04/NB-104; cập nhật khung, không đánh dấu dịch vụ đã thực hiện |
| AC-04 | LH-02 chưa thực hiện, đã thu 300.000 và 200.000, bảo hiểm chưa trả | Chốt hủy rồi đối chiếu hoàn | Hai khoản hoàn tổng 500.000 theo đúng nguồn; chỉ ghi đã hoàn khi có bằng chứng; 700.000 không thành hoàn bảo hiểm |
| AC-05 | Một lịch khác đã chốt khung đích LH-03 | Gửi yêu cầu chuyển theo dữ liệu cũ | Từ chối xung đột, không đẩy lịch mới ra, không báo LH-03 đã chuyển thành công |
| AC-06 | Chuyển lịch đã thành công, thông báo lần đầu lỗi | Gửi lại cùng yêu cầu thông báo | Chỉ thử gửi lại thông báo; không chuyển thêm lần nữa hoặc nhân đôi nghĩa vụ hoàn |
| AC-07 | Khoảng khóa hết nhưng vẫn có khóa khác hoặc ca thiếu người | Tính khả dụng để nhận lịch tiếp theo | Vẫn áp dụng ràng buộc còn hiệu lực; không tự khôi phục các lịch đã dời |

**Nhánh ngoại lệ:** nếu một lịch khác chiếm 10:20–10:40 trước bước chốt LH-03, nhánh thành công trên dừng riêng phần chuyển LH-03: không có bản xác nhận mới, việc tác động vẫn mở và phải chọn lại khung đủ điều kiện. Nếu giữ chỗ hết hạn cũng xử lý như chưa có quyền giữ khung. Những thao tác đã chốt hợp lệ như hủy LH-02 không bị đảo ngược chỉ vì LH-03 thất bại; ghi rõ phần đã xong và phần còn chờ. Nếu phát hiện sai dữ liệu kết quả, tạo yêu cầu điều chỉnh độc lập có phân quyền và phiên bản trước-sau, không sửa nội dung qua K-07.

## 8. Các tình huống kiểm chứng quan trọng

Các ca dưới đây độc lập, không cộng dồn vào dữ kiện của mục 7.

| Mã | Dữ kiện kiểm chứng | Kết quả nghiệp vụ mong đợi |
|---|---|---|
| KC-01 | Khóa 09:00–10:00; đặt 08:40–09:00, 09:00–09:20 và 10:00–10:20 | Chỉ lịch giữa bị khóa chặn nếu mọi tài nguyên khác còn đủ |
| KC-02 | Lịch chiếm 08:50–09:10; khóa bắt đầu 09:00 | Phát hiện giao nhau dù giờ bắt đầu lịch sớm hơn giờ khóa |
| KC-03 | Đặt mới và công bố khóa cùng tranh một khung TB-01 | Chỉ kết quả hợp lệ theo thứ tự chốt được nhận; bên đến sau phải kiểm tra lại, không tạo hai cam kết xung đột |
| KC-04 | Hai lệnh khóa cùng phủ TB-01; hủy một lệnh | TB-01 vẫn không khả dụng trong phần thời gian còn bị lệnh kia khóa |
| KC-05 | Nhóm có TB-01, TB-02; chỉ TB-01 bị khóa nhưng dịch vụ không được phân công cho TB-02 | Không tự chuyển sang TB-02; không suy ra còn một suất phục vụ cho dịch vụ này |
| KC-06 | Hủy lịch đã thu, chỉ định chưa thực hiện | Có xử lý riêng cho chỉ định và khoản thu; không xóa giao dịch gốc, không hoàn vượt khoản thực thu |
| KC-07 | Hai hồ sơ cùng tên, cùng số liên hệ, chưa xác minh | Không tự gộp; điều phối vẫn giữ đúng liên kết từng lịch |
| KC-08 | Phát hiện dữ liệu kết quả cần điều chỉnh khi rà danh sách tác động | Người điều phối không sửa kết quả; nếu được xác nhận, quy trình riêng tạo dấu vết và phiên bản được duyệt |
| KC-09 | Nhân sự kết thúc ca sớm, thiết bị vẫn rảnh | Chặn dịch vụ cần nhân sự đó trong thời gian thiếu người; không gắn lý do sai cho thiết bị |
| KC-10 | Chuyển lịch thành công nhưng gửi tin lỗi; lệnh gửi bị gọi lại | Lịch không chuyển thêm lần nữa; chỉ thử lại thông báo và theo dõi kết quả |
| KC-11 | Có hoạt động đang thực hiện khi phát sinh tạm chặn | Không tự hủy hoặc giải phóng tài nguyên; lưu việc chuyển xử lý cho đầu mối có thẩm quyền |
| KC-12 | Hết thời gian khóa nhưng một lịch đã được chuyển sang ngày khác | Mở khả dụng theo lịch và các ràng buộc hiện tại; không tự phục hồi lịch cũ |
| KC-13 | Giữ chỗ thay thế hết hạn trước khi chốt chuyển | Kiểm tra lại khả dụng; không coi một giữ chỗ đã hết hạn là cam kết hợp lệ |
| KC-14 | Đổi một lần ca lặp vào 23/09 nhưng các ngày sau không thay đổi | Chỉ ngày ngoại lệ bị tác động; lịch sử và các ngày còn lại giữ nguyên |

## Lỗi thường gặp và cách sửa

| Lỗi/biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tạo lịch “người bệnh bảo trì” thay cho khoảng khóa | Trộn nguồn cung với lịch hẹn; làm tăng số lượt, sinh nhắc hẹn và hồ sơ giả | Sai: một Appointment giả chiếm TB-01. Đúng: lệnh khóa riêng có tài nguyên, thời gian, lý do, người duyệt và danh sách tác động |
| Chỉ so giờ bắt đầu lịch với giờ khóa | Bỏ qua phần giao giữa lịch bắt đầu sớm và khóa; nhận lịch 08:50–09:10 dù khóa từ 09:00 | So toàn bộ khoảng chiếm dụng theo hai bất đẳng thức ở mục 3.2, tính cả đệm nếu có và kiểm tra hai biên bằng ca thử |
| Hủy một lệnh rồi trả nguyên năng lực, hoặc thấy thiết bị rảnh là nhận lịch | Không tính khóa chồng và ca nhân sự; mở nhầm khung vẫn không phục vụ được | Tính lại phần khóa còn hiệu lực cho từng đơn vị và kiểm tra toàn bộ thiết bị–phòng–nhân sự trước khi nhận |
| Xem phương án đổi đã duyệt là lịch mới đã xác nhận | Không có giữ chỗ/chốt hợp lệ; người khác đặt khung đó trước gây hai cam kết | Phân biệt đề xuất, giữ chỗ, chấp nhận và chốt; kiểm tra phiên bản khi chốt, thất bại thì giữ việc tác động đang mở |
| Xóa lượt khám và tạo lại để dễ dời chỉ định | Nhầm lịch thực hiện với lần tiếp nhận; đứt liên kết dịch vụ, kết quả và khoản thu | Giữ LK/CD/NB; thay phân bổ và lưu phiên bản lịch. Điều chỉnh kết quả phải qua quy trình riêng, không sửa lịch sử để khớp giờ mới |
| Hoàn đủ giá dịch vụ, kể cả phần bảo hiểm mới dự kiến | Nhầm bên dự kiến chịu với bên đã trả; tạo hoàn khống và mất đối chiếu | Lập bảng từng nguồn thu; với ví dụ 1.200.000 đồng chỉ hoàn 300.000 + 200.000, gỡ 700.000 dự kiến và ghi chờ/đã hoàn theo bằng chứng |
| Đổi một ngày thành sửa toàn bộ ca lặp hoặc mở lại toàn bộ lịch cũ | Không xác định phạm vi ngoại lệ; tác động sai ngày khác và kéo người bệnh về giờ đã bỏ | Ghi ngày hiệu lực, lần phát sinh và ngoại lệ; kiểm tra ngày trước/sau, không tự phục hồi lịch đã chuyển khi khóa hết |

## Bài thực hành

Các bài độc lập, không cộng dồn số tiền hoặc khoảng khóa với nhau hay với ví dụ K-07. Mọi khoảng thời gian dùng [bắt đầu, kết thúc), múi giờ Asia/Ho_Chi_Minh, không có đệm trừ khi đề nói khác.

### Bài 1. Kiểm tra biên khoảng khóa

Ngày 24/09/2026, TB-A có năng lực một từ 08:00 đến 12:00, bị khóa 09:15–10:00. Bốn yêu cầu **kiểm thử độc lập** là A: 08:55–09:15, B: 09:10–09:30, C: 09:40–10:00, D: 10:00–10:20. Với mỗi yêu cầu, đặt lại dữ liệu về trạng thái chưa có lịch/giữ chỗ khác; phòng và nhân sự luôn đủ.

**Đầu ra:** bảng A–D gồm có giao khóa không, nhận hay từ chối, và lý do; viết một quy tắc kiểm tra để không nhận sai yêu cầu bắt đầu trước khóa.

### Bài 2. Khóa chồng và ngoại lệ đổi ca

Ngày 25/09/2026, TB-B, P-B và NS-B có ca gốc 13:00–17:00, mỗi tài nguyên một đơn vị. TB-B có K1: 14:00–15:00 và K2: 14:30–15:30. K1 đã được hủy hợp lệ trước khi xét yêu cầu, K2 còn hiệu lực. NS-B có ngoại lệ chỉ ngày 25/09 kết thúc ca lúc 16:00; không có người thay đủ điều kiện. Ngày 26/09 giữ nguyên ca gốc, không có khóa. Xét độc lập bốn yêu cầu ngày 25/09: E: 14:10–14:30, F: 14:30–14:50, G: 15:30–15:50, H: 16:00–16:20; không có phân bổ/giữ chỗ khác.

**Đầu ra:** khoảng TB-B còn bị khóa, bảng nhận/từ chối E–H với tài nguyên gây thiếu, và kết luận cho yêu cầu 16:00–16:20 ngày 26/09 nếu các điều kiện khác đều giữ nguyên.

### Bài 3. Hủy dịch vụ và đối chiếu phần chưa hoàn

DV-Q giá giả lập 980.000 đồng; người bệnh đã trả 280.000, đơn vị tài trợ đã trả 100.000, bảo hiểm dự kiến chịu 600.000 nhưng chưa nhận tiền/chưa gửi yêu cầu thanh toán. LH-Q đã tiếp nhận vào LK-Q, CD-Q chưa thực hiện và chưa có kết quả. Việc hủy LH-Q/CD-Q và hoàn đủ khoản thực thu đã được phê duyệt, không có phí hủy. Sau khi chốt hủy, bằng chứng hoàn cho người bệnh xác nhận thành công 280.000, còn 100.000 cho đơn vị tài trợ đang chờ, chưa chuyển tiền.

**Đầu ra:** bảng từng bên gồm thực thu, đã hoàn, còn chờ hoàn, xử lý quyền lợi dự kiến; tính tổng dòng tiền còn giữ sau hoàn và tổng nghĩa vụ hoàn còn mở. Ghi trạng thái/định danh phải giữ cho LH-Q, LK-Q, CD-Q và một câu trạng thái gửi người bệnh không nói quá kết quả đã xác minh.

### Bài 4. Thiết kế kiểm chứng giao dịch cạnh tranh

Ngày 27/09/2026, một ngoại lệ ca làm NS-C không phục vụ 15:00–16:00; dịch vụ cần NS-C, TB-C, P-C, mỗi tài nguyên một. LH-C lúc 15:00–15:20 chưa tiếp nhận cần đổi sang 16:00–16:20. Người bệnh đã chấp nhận phương án nhưng chưa giữ chỗ đích. Sau lần đánh giá tác động v8, LH-D chốt hợp lệ 16:00–16:20, làm nguồn khả dụng thành v9. Điều phối gửi yêu cầu R-C dùng v8. Giả sử sau khi yêu cầu này bị xử lý, cơ sở tìm được khung 16:20–16:40 đủ toàn bộ tài nguyên, có chấp nhận và chốt thành công bằng yêu cầu mới R-C2. Lần thông báo đầu cho R-C2 lỗi; phía gửi gọi lại cùng mã thông báo. Điều phối chỉ có quyền lịch tại CS-C, không có quyền gộp định danh hoặc sửa kết quả.

**Đầu ra:** sáu tiêu chí Given–When–Then lần lượt kiểm tra dữ liệu cũ, không giải phóng cam kết cũ trước khi có phương án hợp lệ, chốt yêu cầu mới, gửi lại thông báo, từ chối sửa kết quả vượt quyền và rà soát khi ngoại lệ ca hết. Nêu trạng thái LH-C/LH-D sau từng lần chốt và ít nhất năm trường nhật ký cần có.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** A không giao, nhận vì kết thúc đúng đầu khóa; B giao, từ chối vì 09:15–09:30 nằm trong khóa; C giao, từ chối dù kết thúc đúng 10:00; D không giao, nhận vì bắt đầu đúng cuối khóa. Quy tắc là `bat_dau_lich < ket_thuc_khoa` và `bat_dau_khoa < ket_thuc_lich`; phải xét toàn bộ thời lượng nên phát hiện B dù B bắt đầu trước 09:15.
2. **Bài 2:** TB-B vẫn bị K2 khóa 14:30–15:30, không trở lại khả dụng chỉ vì K1 bị hủy. E được nhận vì kết thúc đúng đầu K2; F từ chối do TB-B; G nhận vì bắt đầu đúng cuối K2 và NS-B còn ca; H từ chối do NS-B thiếu 16:00–17:00 dù TB-B/P-B rảnh. Ngày 26/09, khung 16:00–16:20 được nhận theo giả định đủ các điều kiện, vì ngoại lệ chỉ áp dụng 25/09; sửa ca chuẩn cho cả hai ngày là sai phạm vi.
3. **Bài 3:** người bệnh: thực thu 280.000, đã hoàn 280.000, còn chờ 0; đơn vị tài trợ: thực thu 100.000, đã hoàn 0, còn chờ 100.000; bảo hiểm: thực thu 0, đã hoàn 0, còn chờ 0, gỡ 600.000 khỏi quyền lợi dự kiến. Tổng thực thu 380.000 trừ tổng thực hoàn 280.000 còn giữ 100.000 đồng, khớp nghĩa vụ hoàn đang mở 100.000 trong ca không phí này. LH-Q/CD-Q hủy có lý do và người duyệt, giữ liên kết LK-Q đã tiếp nhận cùng lịch sử; không xóa lượt chỉ vì hủy một dịch vụ. Câu trạng thái phù hợp: “Dịch vụ đã hủy; khoản 280.000 đồng của bạn đã hoàn thành công theo bằng chứng giao dịch. Phần đối chiếu với bên tài trợ được theo dõi riêng theo quyền.” Không nói toàn bộ hồ sơ đã đối chiếu xong vì khoản tài trợ còn chờ.
4. **Bài 4:** có thể dùng bộ kiểm chứng sau; không yêu cầu đúng nguyên văn nhưng kết quả phải tương đương.

| Tiêu chí | Given — When — Then |
|---|---|
| 4.1 | Given R-C dùng v8 và LH-D đã chốt v9; When chốt chuyển LH-C; Then từ chối do phiên bản/khung đích xung đột, LH-D giữ 16:00–16:20, LH-C chưa có khung mới xác nhận |
| 4.2 | Given R-C thất bại; When cập nhật hồ sơ tác động; Then LH-C còn khung gốc kèm xung đột cần xử lý, không được coi là phục vụ được trong ngoại lệ ca; không tự xóa lịch hoặc ghi đã chuyển |
| 4.3 | Given R-C2 có chấp nhận, đủ bộ tài nguyên và phiên bản hiện hành; When chốt 16:20–16:40; Then LH-C xác nhận khung mới, khung cũ không còn chiếm năng lực; LH-D không đổi |
| 4.4 | Given R-C2 đã chốt nhưng gửi tin lỗi; When gọi lại cùng mã thông báo; Then chỉ gửi lại thông báo, không tạo một lịch hoặc lần chuyển nữa |
| 4.5 | Given điều phối không có quyền kết quả; When thử sửa kết quả; Then bị từ chối và ghi nhật ký truy cập; yêu cầu hợp lệ phải chuyển tới vai trò được phép theo quy trình riêng |
| 4.6 | Given ngoại lệ ca kết thúc lúc 16:00; When tính lại khả dụng; Then vẫn tính LH-D và LH-C tại khung mới cùng các ràng buộc hiện hành, không kéo LH-C về 15:00 |

Nhật ký tối thiểu nên có mã yêu cầu, người/vai trò và phạm vi cơ sở, thời điểm kèm múi giờ, mã lịch cùng khung cũ–mới, phiên bản dùng để chốt, kết quả thành công/từ chối và lý do; thêm mã ngoại lệ ca, bằng chứng chấp nhận và mã/kết quả thông báo để đối chiếu. Các trường này giúp phân biệt giao dịch thất bại với gửi tin thất bại mà không thu thập nội dung kết quả không cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khoảng khóa không nên được biểu diễn bằng lịch hẹn của một “người bệnh bảo trì”?
2. Vì sao trạng thái Slot còn trống không tự bảo đảm đặt lịch thành công?
3. Khác nhau thế nào giữa “đã công bố khóa” và “đã xử lý hết tác động”?
4. Khi đổi khung thực hiện sau tiếp nhận, vì sao không nên tạo một lượt khám mới?
5. Khi nào một quyết định hoàn tiền được chuyển từ “chờ hoàn” sang “đã hoàn”?
6. Nếu đổi một lần ca lặp hoặc hết thời gian khóa, điều gì phải được giữ nguyên đối với lịch sử kết quả và các lịch đã chuyển?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Khoảng khóa mô tả mất nguồn cung, không phải cam kết phục vụ một người. Dùng hồ sơ giả làm tăng số lịch, dễ sinh nhắc hẹn/công nợ và che người duyệt, mức giảm năng lực cùng phạm vi khóa.
2. Có thể còn điều kiện về phòng, nhân sự, quyền đặt, dịch vụ phù hợp hoặc thay đổi cạnh tranh tại lúc chốt. Vì vậy cần kiểm tra toàn bộ bộ tài nguyên và dữ liệu hiện hành; trang Slot không tự thực thi toàn bộ quy tắc nghiệp vụ của cơ sở.
3. Công bố làm khoảng không phục vụ có hiệu lực với đặt mới theo phạm vi và thời gian đã duyệt. Xử lý hết tác động đòi hỏi kiểm chứng từng lịch/chỉ định và các nghĩa vụ hoàn, quyền lợi, thông báo còn mở; thời gian khóa kết thúc cũng không chứng minh các việc đó đã xong.
4. Lượt khám phản ánh lần tiếp nhận thực tế, còn khung mới là phân bổ thời gian thực hiện. Tạo lượt mới chỉ để né xung đột làm đứt dấu vết chỉ định, khoản thu và kết quả; phải giữ định danh đúng và lưu lịch sử chuyển.
5. Chỉ khi có bằng chứng giao dịch thành công và đối chiếu đúng số tiền, bên nhận, nguồn thu theo quyền. Phê duyệt hoặc gửi lệnh hoàn mới tạo nghĩa vụ/thao tác chờ, chưa chứng minh tiền đã hoàn; lỗi hoặc chờ phải giữ trạng thái tương ứng.
6. Ngoại lệ chỉ đổi đúng ngày/phạm vi được duyệt, không sửa lịch sử đã phục vụ. Kết quả cũ giữ phiên bản; điều chỉnh phải theo thẩm quyền riêng. Lịch đã chuyển không tự quay về giờ cũ; khi mở lại phải tính các phân bổ, ca và khóa còn hiệu lực.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng cơ sở, tài nguyên/phạm vi, mức giảm năng lực, ngày giờ và múi giờ của từng lệnh khóa hoặc ngoại lệ ca.
- [ ] Từ chối khoảng kết thúc không lớn hơn bắt đầu; kiểm thử cả qua nửa đêm và ngày ngoại lệ của ca lặp.
- [ ] Kiểm chứng hai biên [bắt đầu, kết thúc), lịch giao một phần và toàn bộ thời lượng chiếm dụng có đệm nếu cấu hình yêu cầu.
- [ ] Tính khóa chồng theo phần năng lực thực mất và kiểm tra đủ thiết bị, phòng, nhân sự; hủy một khóa không mở nhầm phần còn bị khóa.
- [ ] Chụp danh sách tác động có phiên bản, phân biệt đề xuất/giữ chỗ/chấp nhận/chốt; thử cạnh tranh giữa đặt mới, đổi ca và công bố khóa.
- [ ] Lưu liên kết hồ sơ, lịch, lượt khám, chỉ định, kết quả và phiên bản cũ–mới; không tự gộp định danh hoặc sửa kết quả qua lệnh khóa.
- [ ] Kiểm tra quyền theo hành động và cơ sở; người xem năng lực không mặc nhiên được xem nội dung hồ sơ/kết quả hoặc hoàn tiền.
- [ ] Đối chiếu thực thu–đã hoàn–chờ hoàn theo từng bên và tách phần quyền lợi dự kiến; có bằng chứng trước khi ghi đã hoàn.
- [ ] Thử chuyển lịch thất bại, giữ chỗ hết hạn và gửi lại cùng mã yêu cầu; không tạo cam kết, khoản hoàn hoặc lần chuyển trùng.
- [ ] Gửi thông báo sau chốt đúng trạng thái, lưu kết quả gửi và phân công lỗi gửi mà không đảo ngược giao dịch lịch đã thành công.
- [ ] Khi khóa hết/hủy, tính lại khả dụng từ ràng buộc còn hiệu lực, không khôi phục lịch đã chuyển; bàn giao từng nghĩa vụ còn mở có người phụ trách.

## 9. Kết luận vận hành và thông tin bàn giao

Một màn hình lịch đã tô vùng khóa chưa chứng minh quy trình đúng. Hồ sơ bàn giao cần trả lời được: **nguồn cung nào mất, từ lúc nào đến lúc nào, ai duyệt, lịch nào bị ảnh hưởng, từng lịch được xử lý ra sao và còn nghĩa vụ nào chưa hoàn tất**.

Có thể theo dõi riêng các chỉ số sau, với cách đếm và thời điểm chụp dữ liệu rõ ràng:

- Số giờ-đơn vị năng lực bị khóa theo tài nguyên; không cộng các nguồn khóa trùng của cùng đơn vị.
- Số lịch duy nhất bị ảnh hưởng, số đã chuyển thành công, số đã hủy, số còn chờ phương án/chấp nhận.
- Số trường hợp xung đột mới phát sinh sau lần đánh giá tác động gần nhất.
- Số tiền đã duyệt hoàn, số thực hoàn và số còn chờ, tách theo bên đã trả.
- Số việc còn mở về định danh, quyền lợi hoặc thông báo; không đánh đồng với số lịch còn chờ.

Đóng phần thời gian của lệnh khóa không bắt buộc đóng mọi công việc tài chính cùng lúc. Ngược lại, không được làm biến mất các việc còn chờ chỉ vì lệnh khóa đã kết thúc. Khi mở lại, khả dụng phải được tính từ lịch làm việc, các khóa còn hiệu lực, phân bổ và giữ chỗ hiện tại.

Thiết kế tốt giữ được ba lớp độc lập nhưng truy vết được với nhau: **năng lực phục vụ**, **cam kết và thực hiện dịch vụ**, **quyền lợi và dòng tiền**. Nhờ đó, việc bảo trì theo kế hoạch hay đổi ca không biến thành đặt trùng, mất lượt khám, hoàn nhầm tiền hoặc sửa sai lịch sử kết quả.

## Tài liệu tham khảo

Các nguồn dưới đây là đặc tả chính thức HL7 FHIR **R4 v4.0.1** để đối chiếu khái niệm và dữ liệu, không phải chính sách phê duyệt khóa, điều kiện hoàn tiền hay hướng dẫn bảo trì của một cơ sở. Luồng xử lý, bộ tiêu chí chấp nhận và số tiền giả lập trong bài là thiết kế minh họa; cần được cơ sở xác nhận trước khi áp dụng.

1. [HL7 FHIR R4 — Schedule: Scope and Usage, Actors, Checking availability](https://hl7.org/fhir/R4/schedule.html). Tra cách tách lịch khả dụng khỏi lịch hẹn và việc kiểm tra nhiều tài nguyên cùng cần cho một lịch phục vụ.
2. [HL7 FHIR R4 — Slot: Scope and Usage, Resource Content](https://hl7.org/fhir/R4/slot.html). Tra khoảng free/busy, trường start/end và trạng thái busy-unavailable; giúp phân biệt nguồn cung không phục vụ với lịch hẹn đã đặt, không định nghĩa thay vòng đời lệnh khóa của cơ sở.
3. [HL7 FHIR R4 — Appointment: The basic workflow to create an appointment](https://hl7.org/fhir/R4/appointment.html). Tra đề xuất, phản hồi người tham gia và giới hạn của bước xem khả dụng trước khi chốt yêu cầu đặt/đổi lịch.
4. [HL7 FHIR R4 — AuditEvent: Scope and Usage, Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra nhật ký sự kiện, quyết định truy cập, người thực hiện và kết quả thao tác để thiết kế kiểm soát thay đổi ca/khóa; không dùng nhật ký thay bằng chứng nghiệp vụ.
