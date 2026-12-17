# Hành trình ngoại trú từ lịch hẹn đến tất toán viện phí

> **Trọng tâm bài học:** Phân tích hành trình ngoại trú bằng ba dòng phục vụ, hồ sơ và tài chính, với đối tượng và người nhận bàn giao rõ ràng ở mỗi chặng. **Nguyên tắc cốt lõi:** Giữ đúng người, đúng lượt, đúng phiên bản và đúng bên chi trả; không coi đặt hẹn, thực hiện dịch vụ, công bố kết quả và thu đủ tiền là cùng một sự kiện.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch tài chính bằng mã, quan hệ và vòng đời riêng.
- Lập bản đồ bàn giao ngoại trú có đầu vào, đầu ra, đơn vị chịu trách nhiệm và điều kiện chuyển tiếp.
- Kiểm chứng quy tắc chống đặt vượt công suất, tiếp nhận lặp và gộp hồ sơ đã xác minh bằng dữ liệu giả lập.
- Tính lại nghĩa vụ từng bên, khoản phải hoàn và công nợ bảo hiểm khi hủy một dịch vụ đã thu tiền.
- Thiết kế điều kiện nghiệm thu cho điều chỉnh kết quả có phiên bản, phân quyền và dấu vết công bố lại.
- Phân biệt đóng phần phục vụ, tất toán phần người bệnh và tất toán toàn bộ công nợ qua bằng chứng đối chiếu.

## 1. Nhìn hành trình theo ba dòng vận hành

Một lượt ngoại trú không phải một biểu mẫu kéo dài từ đầu đến cuối. Đó là chuỗi bàn giao giữa đặt lịch, tiếp nhận, phòng khám, bộ phận thực hiện dịch vụ, nơi trả kết quả, khu cấp phát, thu ngân và bộ phận đối chiếu bảo hiểm. Mỗi nơi có đối tượng dữ liệu, quyền thao tác và điều kiện hoàn tất khác nhau.

Để phân tích đúng, theo dõi đồng thời ba dòng:

- **Dòng phục vụ:** người bệnh đặt lịch, đến cơ sở, được tiếp nhận vào lượt, chờ và hoàn thành các công đoạn được giao.
- **Dòng hồ sơ:** định danh người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ cấp phát liên kết với nhau bằng mã; không sao chép thành những bản ghi rời không truy được nguồn.
- **Dòng tài chính:** phát sinh khoản tính tiền, phân bổ trách nhiệm chi trả, thu tiền, điều chỉnh, hoàn tiền và đối chiếu khoản bên bảo hiểm thanh toán.

Ba dòng liên quan nhưng không đồng nghĩa. Đã thu tiền chưa có nghĩa dịch vụ đã thực hiện. Có kết quả chưa có nghĩa kết quả đã được phép công bố. Người bệnh thanh toán đủ phần của mình chưa có nghĩa cơ sở đã thu đủ tiền bảo hiểm.

Bài này thuộc phạm vi phân tích nghiệp vụ vận hành cơ sở y tế. Các mã, giá, quy tắc và tình huống bên dưới hoàn toàn giả lập. Không sử dụng để xác định quyền lợi bảo hiểm thực tế, kê đơn, chẩn đoán hay quyết định điều trị. Nội dung chuyên môn y tế và quyết định có thực hiện dịch vụ hay không thuộc nhân sự được cơ sở phân quyền, không do phần mềm thu ngân hoặc người phân tích tự quyết định.

## 2. Những đối tượng không được gộp làm một

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Ví dụ mã giả lập | Quan hệ và giới hạn |
|---|---|---|---|
| Hồ sơ người bệnh | Đang phục vụ đúng người nào? | HS-010 | Tồn tại qua nhiều lần đến; không tạo mới chỉ vì người bệnh đổi điện thoại hoặc quay lại cơ sở. |
| Lịch hẹn | Đã giữ chỗ nào, với nguồn lực nào, vào khoảng thời gian nào? | LH-001 | Là kế hoạch, có thể đổi, hủy, không đến hoặc được tiếp nhận; chưa tự tạo bằng chứng dịch vụ đã thực hiện. |
| Lượt khám ngoại trú | Lần đến cụ thể này được quản lý như thế nào? | LK-001 | Có thời điểm tiếp nhận, đơn vị phụ trách và trạng thái; có thể được mở từ lịch hẹn hoặc tiếp nhận không hẹn trước. |
| Chỉ định dịch vụ | Công việc nào được giao trong lượt này? | CD-A-001 | Gắn với lượt và mã dịch vụ; người có thẩm quyền phát hành; có vòng đời thực hiện riêng. |
| Kết quả | Đầu ra nào của chỉ định đã được ghi nhận, duyệt và công bố? | KQ-B-001, phiên bản 1 | Phải truy về chỉ định và lượt; việc sửa kết quả cần phiên bản và lưu vết, không ghi đè mất bản đã công bố. |
| Phiếu cấp phát | Mặt hàng nào thực tế được cấp, ở lô nào, số lượng bao nhiêu? | CP-001 | Đối chiếu với hồ sơ được phê duyệt; phân biệt yêu cầu cấp, giữ hàng và đã cấp thực tế. |
| Khoản tính tiền | Phát sinh nghĩa vụ thanh toán từ đâu? | KT-A-001 | Truy về dịch vụ hoặc dòng cấp phát; không dùng mã lịch hẹn thay cho nguồn phát sinh. |
| Giao dịch thu/hoàn | Đã nhận hoặc trả tiền bao nhiêu, bằng cách nào? | TH-001, HT-001 | Có mã giao dịch và người thực hiện; không xóa giao dịch cũ để làm số dư đẹp. |
| Hồ sơ đối chiếu bảo hiểm | Đã đề nghị bên chi trả thanh toán khoản nào, được chấp nhận bao nhiêu? | BH-001 | Phân biệt dự kiến quyền lợi, khoản được xác nhận, công nợ và tiền đã thực nhận. |

Trong mô hình minh họa, một hồ sơ người bệnh có nhiều lịch hẹn và nhiều lượt khám; một lượt có nhiều chỉ định và khoản tính tiền; một chỉ định có thể có nhiều phiên bản kết quả. Chính sách về số lượt được tạo từ một lịch hẹn phải chốt rõ theo cơ sở. Với tình huống bài này, một lịch hẹn chỉ được dùng để mở một lượt khám; lần bấm tiếp nhận lặp lại trả về lượt đã có.

```mermaid
flowchart TD
    HS["Hồ sơ người bệnh"] --> LH["Lịch hẹn giữ nguồn lực"]
    HS --> KH["Tiếp nhận không hẹn trước"]
    LH -->|"Tiếp nhận một lần trong mô hình"| LK["Lượt khám"]
    KH --> LK
    LK --> CD["Chỉ định dịch vụ"]
    CD --> KQ["Kết quả có phiên bản"]
    LK --> YC["Yêu cầu cấp được phê duyệt"]
    YC --> CP["Phiếu cấp phát thực tế"]
    LK --> KT["Khoản tính tiền"]
    CD -->|"Nguồn phát sinh dịch vụ"| KT
    CP -->|"Lượng thực cấp"| KT
    KT --> NB["Phần người bệnh chịu"]
    KT --> BH["Phần bên chi trả chịu"]
    NB --> TH["Giao dịch thu hoặc hoàn"]
    BH --> DC["Đối chiếu và thu công nợ"]
```

Dịch vụ không có kết quả dạng phiếu vẫn có bằng chứng hoàn thành phù hợp. Không buộc mọi dòng viện phí phải có một phiếu kết quả, và không tự coi việc có khoản thu là bằng chứng hoàn thành dịch vụ.

Đối chiếu khái niệm với [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) và [Encounter](https://hl7.org/fhir/R4/encounter.html): đặt hẹn là giữ kế hoạch, còn lượt ghi nhận lần tương tác phục vụ. Quy tắc một lịch mở đúng một lượt và mốc mở lượt tại tiếp nhận là chính sách của bài, không phải ràng buộc phổ quát của FHIR; khi triển khai phải thống nhất riêng với cơ sở.

## 3. Điểm bàn giao trên đường đi ngoại trú

| Chặng | Đầu vào cần kiểm tra | Đầu ra nghiệp vụ | Bàn giao cho ai và điều kiện chuyển tiếp |
|---|---|---|---|
| Đặt lịch | Hồ sơ hoặc thông tin liên hệ tối thiểu; lịch nguồn lực còn nhận | Lịch hẹn có mã, khoảng thời gian, nguồn lực, trạng thái xác nhận | Tiếp nhận nhìn được lịch đang hiệu lực, không chỉ nội dung tin nhắn nhắc hẹn. |
| Đến cơ sở | Lịch hẹn hoặc yêu cầu tiếp nhận không hẹn; thông tin đối chiếu định danh | Xác nhận đúng hồ sơ, ghi nhận có mặt, mở lượt khám | Bộ phận phục vụ nhận lượt với mã hàng đợi và đơn vị phụ trách. |
| Phân luồng và chờ | Lượt đã tiếp nhận; năng lực phục vụ thực tế | Hàng đợi và công đoạn đang phụ trách | Chuyển phòng phải có người nhận; không để lượt đồng thời nằm ở hai hàng đợi đang phục vụ do bấm lặp. |
| Ghi nhận yêu cầu dịch vụ | Lượt đang hiệu lực; người phát hành đúng quyền | Chỉ định rõ mã dịch vụ, trạng thái, nguồn phát sinh | Nơi thực hiện nhận đúng chỉ định; quy tắc thu trước, thu sau hoặc cho phép thực hiện khi còn công nợ phải được cấu hình rõ. |
| Thực hiện và trả kết quả | Chỉ định hợp lệ; đúng người và đúng lượt | Bằng chứng thực hiện, kết quả ở trạng thái tương ứng | Người duyệt và người nhận chỉ thấy bản kết quả được phép; công đoạn hoàn tất phải phản hồi về lượt. |
| Cấp phát theo hồ sơ | Yêu cầu được phê duyệt, tồn khả dụng, quyền cấp phát | Phiếu xuất/cấp thực tế, lô và lượng thực cấp | Thu ngân nhận dòng tính tiền đúng lượng thực tế; bộ phận kho nhận biến động tồn. |
| Đối chiếu viện phí | Các dòng phát sinh, khoản hủy/điều chỉnh, tiền đã thu, phần từng bên chịu | Bảng kê cuối cùng và số còn phải thu hoặc phải hoàn | Thu ngân xử lý khoản người bệnh; bộ phận bảo hiểm nhận hồ sơ đối chiếu đúng phiên bản. |
| Đóng lượt và theo dõi sau lượt | Không còn công việc treo thiếu người chịu trách nhiệm; tài chính đủ điều kiện đóng theo chính sách | Lượt đóng, công nợ được chuyển đúng nơi, hồ sơ lưu vết | Công việc hậu kiểm, trả kết quả muộn và thu công nợ vẫn có mã và chủ sở hữu, không mất khỏi danh sách vì lượt đã đóng. |

Bản đồ này không ấn định mọi người bệnh đi qua mọi chặng hoặc phải đi đúng một thứ tự. Có lượt không dùng dịch vụ bổ sung, không có cấp phát, hoặc có kết quả được công bố sau khi người bệnh rời cơ sở. Các đường đi đó phải được biểu diễn riêng thay vì bỏ qua điều kiện hoàn tất.

### Những câu cần chốt với bộ phận vận hành

- Lịch hẹn giữ chỗ theo bác sĩ, phòng, thiết bị hay tổ hợp nguồn lực nào? Có thời gian chuẩn bị và khoảng đệm không?
- Đến trễ, đổi lịch, không đến và tiếp nhận không hẹn được xử lý thế nào? Ai được ghi ngoại lệ công suất?
- Ai xác minh hồ sơ nghi trùng, ai phê duyệt gộp, và dữ liệu nào không được tự ghi đè?
- Dịch vụ nào thu trước, dịch vụ nào thu sau? Trạng thái quyền lợi chưa xác nhận có được phục vụ không và ai phê duyệt?
- Khi đã có kết quả hoặc hàng đã cấp, điều kiện hủy khác gì với chưa thực hiện?
- Khi nào được đóng lượt nếu còn kết quả chưa công bố, khoản phải hoàn hoặc công nợ bảo hiểm?

Các câu trả lời trở thành quy tắc vận hành cụ thể; không dùng một nút “hoàn thành” chung để che những khác biệt đó.

## 4. Trạng thái và sự kiện phải tách bạch

### Lịch hẹn và lượt khám

Lịch hẹn có thể đi từ `Đã xác nhận` sang `Đã tiếp nhận`, `Đã hủy` hoặc `Không đến`. Đổi lịch cần lưu khoảng giờ cũ, khoảng giờ mới, người đổi và lý do; giải phóng chỗ cũ đồng bộ với giữ chỗ mới. Chỉ gắn nhãn không đến theo quy tắc của cơ sở, không suy ra chỉ vì chưa có giao dịch thanh toán.

Lượt khám có thể đi qua `Đã tiếp nhận → Đang phục vụ → Chờ hoàn tất công việc → Đủ điều kiện đóng → Đã đóng`. Cần thêm đường xử lý khi tiếp nhận nhầm hoặc người bệnh rời đi trước khi hoàn tất. Đóng nhầm phải mở lại theo quyền riêng, kèm lý do; không âm thầm đổi thời điểm tiếp nhận để hợp thức hóa.

### Chỉ định và kết quả

```text
Chỉ định: Đã phát hành → Được tiếp nhận thực hiện → Đang thực hiện → Hoàn thành
          └── Yêu cầu hủy → Đã hủy, nếu thỏa điều kiện và được phê duyệt

Kết quả: Bản nháp → Đã duyệt → Đã công bố
         Bản đã công bố → Được thay thế bởi phiên bản điều chỉnh đã duyệt
```

Nếu dịch vụ đã bắt đầu hoặc hoàn thành, không dùng lại đường hủy của dịch vụ chưa làm. Cần phân loại là ngừng thực hiện, thực hiện một phần, điều chỉnh tính tiền hay sửa dữ liệu ghi nhận, với người phê duyệt tương ứng. Không xóa kết quả để tạo điều kiện hoàn tiền.

### Thanh toán và công nợ

Trạng thái khoản tính tiền có thể là `Tạm tính`, `Đã chốt`, `Đã điều chỉnh` hoặc `Đã đảo`. Trạng thái thu tiền có thể là `Chưa thu`, `Đã thu một phần`, `Đã thu đủ`, `Chờ hoàn` hoặc `Đã hoàn`. Hồ sơ bảo hiểm có trạng thái riêng như `Dự kiến`, `Chờ xác nhận`, `Được chấp nhận`, `Bị yêu cầu bổ sung`, `Đang tranh chấp`, `Đã thu công nợ`.

Một dịch vụ đã hủy vẫn có thể còn `Chờ hoàn`; một lượt đã đóng phần phục vụ vẫn có thể còn `Chờ thu công nợ bảo hiểm`. Màn hình cần cho thấy cả hai tình trạng, không ánh xạ chúng thành một trạng thái “xong”.

### Những điều kiện cần giữ xuyên suốt

1. Mỗi kết quả truy được chỉ định, lượt và hồ sơ người bệnh tại thời điểm công bố.
2. Số lượng tính tiền và cấp phát phải đối chiếu với bằng chứng thực tế; yêu cầu cấp chưa phải số đã cấp.
3. Bấm tiếp nhận, thu tiền hoặc gửi yêu cầu hủy lần nữa không tự sinh lượt, giao dịch hay hoàn tiền thứ hai.
4. Trạng thái hiển thị cho các bộ phận phải chỉ ra thời điểm cập nhật và nguồn xác nhận khi có độ trễ đồng bộ.
5. Dữ liệu lịch sử đã dùng để công bố kết quả hoặc phát hành chứng từ không được thay thế mất dấu khi sửa hồ sơ gốc.

## 5. Quyền truy cập gắn với công việc, không chỉ chức danh

Quyền cần giới hạn theo cơ sở, bộ phận, lượt được giao, loại dữ liệu và hành động. Có quyền xem không mặc nhiên có quyền sửa, duyệt, công bố, xuất hàng loạt hay hoàn tiền.

| Vai trò giả lập | Cần được làm | Không mặc nhiên được làm |
|---|---|---|
| Nhân viên đặt lịch | Xem thông tin liên hệ tối thiểu và chỗ còn nhận; tạo/đổi/hủy hẹn theo chính sách | Xem toàn bộ nội dung kết quả hoặc sửa khoản thu. |
| Tiếp nhận | Đối chiếu định danh, tìm hồ sơ, ghi nhận đến và mở lượt | Tự gộp hồ sơ chỉ dựa vào tên giống nhau; sửa kết quả đã công bố. |
| Người quản trị định danh được ủy quyền | Đánh giá hồ sơ nghi trùng, thực hiện gộp sau phê duyệt | Xóa lịch sử hoặc tự giải quyết nội dung chuyên môn mâu thuẫn. |
| Nhân sự chuyên môn được phân công | Xem hồ sơ trong phạm vi được giao, phát hành yêu cầu dịch vụ theo quyền | Sửa giao dịch thu ngân hoặc tự xác nhận tiền bảo hiểm đã nhận. |
| Bộ phận thực hiện/kết quả | Nhận chỉ định được giao, ghi nhận thực hiện, soạn hoặc duyệt kết quả theo phân quyền | Công bố bản nháp, sửa trực tiếp bản đã công bố không tạo phiên bản. |
| Khu cấp phát | Kiểm tra yêu cầu hợp lệ, lượng và lô, ghi thực cấp | Coi hàng đã giữ là hàng đã giao; tự đổi hồ sơ được phê duyệt. |
| Thu ngân | Xem dòng tiền cần thiết, thu, lập yêu cầu hoàn theo hạn mức | Xem nội dung kết quả không cần cho thu phí; tự đổi điều kiện quyền lợi. |
| Bộ phận bảo hiểm | Xem dữ liệu cần cho đối chiếu, cập nhật kết quả chấp nhận và công nợ theo chứng cứ | Thu thập toàn bộ hồ sơ không có mục đích hoặc chuyển khoản bị từ chối sang người bệnh không theo quy trình. |
| Người bệnh hoặc người đại diện hợp lệ | Xem lịch, bảng kê và kết quả được công bố trong phạm vi được cho phép | Xem hồ sơ khác chỉ vì dùng chung số điện thoại. |

Gộp hồ sơ, sửa kết quả đã công bố và hoàn tiền là những hành động nhạy cảm cần quyền riêng. Có thể tách người đề nghị và người phê duyệt theo rủi ro và quy mô cơ sở. Nhật ký cần nhận diện ai làm, làm với đối tượng nào, thay đổi gì, lúc nào, lý do và căn cứ phê duyệt. Truy cập ngoại lệ, nếu cơ sở cho phép, cũng phải có căn cứ, phạm vi và hậu kiểm; không dùng tài khoản chung để tránh mất dấu người thao tác.

Chỉ sử dụng dữ liệu giả lập trong môi trường học tập và kiểm thử. Không lấy ảnh hồ sơ, số định danh hay phiếu kết quả thật làm dữ liệu minh họa.

## 6. Bốn tình huống dễ làm đứt hành trình

### 6.1. Hai yêu cầu đặt vào cùng một chỗ

Đặt trùng có ít nhất hai nghĩa cần phân biệt:

- **Trùng nguồn lực:** hai lịch hẹn cùng dùng một bác sĩ, phòng hoặc thiết bị ở khoảng thời gian giao nhau vượt công suất.
- **Trùng người bệnh:** một người có hai hẹn giao nhau hoặc hai bản ghi cho cùng yêu cầu. Trường hợp này có thể là cảnh báo cần xác minh, không tự suy rằng mọi hẹn cùng ngày đều sai.

Với hai khoảng nửa mở `[bắt đầu, kết thúc)`, có giao nhau khi `bắt đầu A < kết thúc B` và `bắt đầu B < kết thúc A`. Nhờ vậy, một hẹn kết thúc 09:20 và hẹn kế tiếp bắt đầu 09:20 không bị coi là giao nhau nếu cơ sở không yêu cầu khoảng đệm.

Chỉ kiểm tra lúc mở màn hình là chưa đủ. Nếu hai nhân viên cùng nhìn thấy một chỗ trống rồi cùng xác nhận, cơ sở vẫn bị nhận quá công suất. Quy tắc nghiệp vụ phải yêu cầu kiểm tra lại và giữ chỗ thống nhất tại lúc xác nhận; chỉ một yêu cầu được thành công khi công suất bằng một. Yêu cầu còn lại nhận thông báo chỗ vừa được sử dụng và các lựa chọn hợp lệ. Cơ chế cho phép vượt công suất, nếu có, phải là ngoại lệ được phê duyệt, không phải lỗi bị bỏ qua.

### 6.2. Phát hiện hai hồ sơ có vẻ cùng một người

Tên, ngày sinh hoặc số điện thoại giống nhau chỉ là dấu hiệu. Số điện thoại có thể dùng chung trong gia đình; lỗi nhập liệu có thể làm hai người khác nhau trông tương tự.

Quy trình giả lập gồm: đánh dấu nghi trùng, xác minh bằng các yếu tố định danh được cơ sở chấp nhận, lập yêu cầu gộp, phê duyệt, chọn hồ sơ giữ lại, lập bảng ánh xạ mã cũ sang mã giữ lại và kiểm tra các liên kết sau gộp. Khi chưa đủ bằng chứng, giữ hai hồ sơ và chuyển người phụ trách xử lý; không trì hoãn mọi thao tác cần thiết chỉ vì thuật toán gợi ý trùng.

Sau gộp phải còn truy được mã cũ, lịch hẹn, lượt khám, kết quả, chứng từ và giao dịch đã phát sinh. Chứng từ cũ giữ thông tin lịch sử cần thiết; giao diện có thể điều hướng từ mã cũ về hồ sơ giữ lại. Nếu cả hai hồ sơ có lịch cùng chỗ, phải xử lý xung đột lịch như một nghiệp vụ riêng. Không xóa một lượt, kết quả hay khoản tiền chỉ vì hai hồ sơ vừa được hợp nhất.

Nếu gộp nhầm, cần quy trình xử lý sự cố và phục hồi liên kết có kiểm soát. Không coi nút “tách lại” là đủ nếu kết quả đã được gửi hoặc dữ liệu đã đồng bộ sang hệ thống khác.

[HL7 FHIR R4 Patient, mục Linking Patients và Merging records](https://hl7.org/fhir/R4/patient.html) mô tả liên kết hồ sơ trùng, nhưng không bắt buộc máy chủ tự di chuyển dữ liệu khi thấy liên kết. Vì vậy, ánh xạ mã, di chuyển hoặc giữ tham chiếu, hậu kiểm và xử lý gộp nhầm ở đây là các yêu cầu nghiệp vụ phải đặc tả riêng, không phải chức năng tự có chỉ nhờ dùng chuẩn.

### 6.3. Hủy dịch vụ đã thu tiền nhưng chưa thực hiện

Yêu cầu hủy phải trả lời riêng hai câu: **có được hủy công việc không** và **cần điều chỉnh tiền thế nào**.

1. Nơi thực hiện xác nhận dịch vụ chưa bắt đầu và chưa phát sinh bằng chứng thực hiện theo quy tắc giả lập.
2. Người có quyền phê duyệt hủy ghi lý do; chỉ định giữ lại với trạng thái đã hủy.
3. Tài chính lập điều chỉnh liên kết khoản gốc, xác định phần người bệnh và phần bảo hiểm cần giảm.
4. Nếu người bệnh đã nộp nhiều hơn nghĩa vụ sau điều chỉnh, tạo khoản phải hoàn. Có quyền hoàn, có người nhận hợp lệ và có phương thức hoàn chưa đồng nghĩa tiền đã được hoàn thành công.
5. Chỉ ghi đã hoàn khi có xác nhận giao dịch; thất bại hoặc chưa rõ kết quả phải được đối soát trước khi thử lại, tránh hoàn hai lần.
6. Nếu yêu cầu bảo hiểm đã gửi, gửi điều chỉnh theo quy trình; nếu chưa gửi, dùng bảng kê đã điều chỉnh. Nếu bên chi trả đã thanh toán, theo dõi khoản cần trả/đối trừ riêng.

Không hoàn cho người bệnh phần mà bên bảo hiểm chịu nếu cơ sở chưa thu phần đó từ người bệnh. Không xóa phiếu thu gốc hoặc giảm tổng tiền bằng cách sửa âm thầm giá dịch vụ đã phát hành chứng từ.

### 6.4. Điều chỉnh kết quả đã công bố

Phân biệt bản nháp chưa công bố với bản đã công bố. Với bản đã công bố, bài này yêu cầu lưu phiên bản mới, liên kết bản bị thay thế, lý do, người lập, người duyệt, thời điểm và phạm vi thông báo lại.

Khi phiên bản 2 còn chờ duyệt, giao diện không được trình bày nó như kết quả đã được duyệt. Khi phiên bản 2 được công bố, bản 1 được đánh dấu đã bị thay thế nhưng vẫn truy xuất được theo quyền, không bị xóa. Bản tải xuống hoặc lần gửi trước đó cần có dấu vết để biết đã gửi phiên bản nào cho ai qua kênh nào.

Thông báo điều chỉnh gửi qua kênh và cho người nhận có quyền, không đưa nội dung nhạy cảm vào thông báo công khai. Việc đánh giá ảnh hưởng chuyên môn và liên hệ phù hợp do người có thẩm quyền của cơ sở quyết định; bài này chỉ phân tích kiểm soát phiên bản và bàn giao xử lý. Điều chỉnh kết quả không tự phát sinh lần tính tiền mới nếu không có căn cứ phát sinh dịch vụ riêng.

## 7. Sản phẩm mẫu: hành trình đầu-cuối tại cơ sở giả lập An Hòa

### 7.1. Dữ kiện và chính sách của bài tập

Tất cả dữ kiện dưới đây chỉ dùng để kiểm chứng vận hành, không đại diện giá dịch vụ hoặc quy định bảo hiểm thực tế.

- Ngày phục vụ: **12/06/2030**, múi giờ của cơ sở **UTC+7**.
- Hồ sơ giữ lại dự kiến: **HS-010**, tên hiển thị “Người bệnh Mẫu A”. Hồ sơ **HS-091** bị nghi là bản trùng; việc xác minh đã chứng minh cùng một người trong tình huống này. Hai hồ sơ khác vẫn có thể dùng chung điện thoại nên hệ thống không tự gộp theo điện thoại.
- Nguồn lực **NL-01** có công suất **một** trong khoảng **09:00–09:20**, không có khoảng đệm trong bài tập. Lịch **LH-001** trên HS-010 đã xác nhận giữ nguồn lực này. Có yêu cầu thứ hai cũng chọn NL-01, 09:00–09:20.
- Sau xác minh và gộp có phê duyệt, HS-091 ánh xạ về HS-010. Lịch LH-001 được dùng để mở **LK-001** đúng một lần; lần bấm tiếp nhận lặp không tạo LK-002.
- Nhân sự được phân quyền phát hành các chỉ định; nội dung chuyên môn nằm ngoài bài tập. **CD-A-001** tương ứng DV-A chưa được thực hiện và được cho phép hủy. **CD-B-001** tương ứng DV-B đã hoàn thành và có kết quả **KQ-B-001**.
- Khoản cấp phát **THUOC-MAU-01** chỉ là mã hàng giả, không có tên hoạt chất, liều hay hướng dẫn sử dụng. Phiếu CP-001 xác nhận đã cấp đúng lượng được phê duyệt và chưa có hoàn trả trong bài tập.
- Đồng tiền: **VND**. Giá đã cho là giá cuối cùng để tính bài, không thêm thuế, phụ phí hoặc giảm giá. Đối với dòng được bảo hiểm chấp nhận trong mô hình này, bên bảo hiểm chịu **80%**, người bệnh chịu **20%**. Dòng ngoài phạm vi do người bệnh chịu **100%**. Không có bên chi trả thứ ba.
- Ban đầu quyền lợi mới là **dự kiến**, chưa phải cam kết được thanh toán. Người bệnh đã nộp **240.000 đồng** theo bảng tạm tính, giao dịch TH-001 thành công. Bên bảo hiểm chưa chuyển tiền.
- Dịch vụ DV-A được hủy toàn bộ trước khi thực hiện, không có phí hủy theo giả định. Không hủy các dòng khác.
- Sau điều chỉnh, bên bảo hiểm xác nhận chấp nhận đúng phần của mình trên bảng kê cuối; không có khoản bị từ chối trong ca chính.

### 7.2. Bảng tạm tính trước khi hủy DV-A

| Dòng | Nguồn phát sinh | Tổng tiền | Bảo hiểm dự kiến chịu | Người bệnh dự kiến chịu |
|---|---|---:|---:|---:|
| DV-KHAM | Dịch vụ khám theo danh mục của LK-001 | 200.000 | 160.000 | 40.000 |
| DV-A | CD-A-001, chưa thực hiện | 300.000 | 240.000 | 60.000 |
| DV-B | CD-B-001, đã thực hiện | 100.000 | 80.000 | 20.000 |
| THUOC-MAU-01 | Dòng thực cấp trên CP-001 | 100.000 | 80.000 | 20.000 |
| DV-C | Dòng dịch vụ ngoài phạm vi bảo hiểm | 100.000 | 0 | 100.000 |
| **Tổng** | | **800.000** | **560.000** | **240.000** |

Bảng này là phân bổ tạm tính, không phải tiền cơ sở đã thực nhận từ cả hai bên. Tại thời điểm TH-001 thành công, cơ sở chỉ có giao dịch thu từ người bệnh 240.000 đồng.

### 7.3. Bảng cuối sau khi hủy DV-A

Đảo nghĩa vụ của dòng DV-A: giảm tổng tính tiền 300.000 đồng, giảm phần bảo hiểm dự kiến 240.000 đồng, giảm phần người bệnh 60.000 đồng. Bản ghi gốc vẫn còn, kèm điều chỉnh liên kết.

| Dòng còn tính tiền | Tổng tiền | Bảo hiểm chịu theo xác nhận cuối | Người bệnh chịu |
|---|---:|---:|---:|
| DV-KHAM | 200.000 | 160.000 | 40.000 |
| DV-B | 100.000 | 80.000 | 20.000 |
| THUOC-MAU-01 | 100.000 | 80.000 | 20.000 |
| DV-C | 100.000 | 0 | 100.000 |
| **Tổng cuối** | **500.000** | **320.000** | **180.000** |

```text
Tổng cuối = 800.000 - 300.000 = 500.000
Phần bảo hiểm cuối = 560.000 - 240.000 = 320.000
Phần người bệnh cuối = 240.000 - 60.000 = 180.000

Người bệnh đã nộp = 240.000
Khoản cần hoàn = 240.000 - 180.000 = 60.000
Sau HT-001 thành công: thu ròng người bệnh = 240.000 - 60.000 = 180.000
```

Không ghi “đã thu đủ 500.000” ngay sau hoàn tiền. Khi chưa nhận bảo hiểm, tình trạng đúng là **người bệnh không còn nợ sau hoàn; cơ sở còn phải thu bảo hiểm 320.000 đồng**. Theo chính sách giả lập của An Hòa, có thể đóng phần phục vụ khi các công việc được bàn giao đầy đủ và chuyển khoản bảo hiểm sang sổ công nợ có người phụ trách.

Khi một giao dịch bảo hiểm thực nhận đủ 320.000 đồng được đối chiếu thành công sau đó, tổng thu ròng của ca là `180.000 + 320.000 = 500.000 đồng`, công nợ của hai bên bằng không. Chỉ khi đó mới nói toàn bộ nghĩa vụ tài chính của ca đã được tất toán theo dữ kiện bài này.

### 7.4. Điều chỉnh kết quả không đổi dòng viện phí

KQ-B-001 phiên bản 1 đã công bố nhưng có sai mã tham chiếu báo cáo, một lỗi dữ liệu hành chính trong tình huống giả lập. Nhân sự kết quả tạo phiên bản 2, nêu lý do, giữ liên kết CD-B-001 và LK-001, trình người duyệt có quyền, rồi công bố lại.

Sau công bố phiên bản 2:

- Phiên bản 1 có nhãn bị thay thế; vẫn truy được ai đã lập, duyệt và lần gửi trước đó.
- Màn hình người nhận hợp lệ hiển thị rõ phiên bản hiện hành là 2; các liên kết được bảo vệ không dẫn nhầm sang người bệnh khác.
- Bộ phận phụ trách theo dõi việc thông báo lại cho những nơi đã nhận bản 1 theo quy trình của cơ sở.
- DV-B vẫn là một lần thực hiện, 100.000 đồng; không sinh thêm khoản thu vì thao tác điều chỉnh hành chính.

### 7.5. Bộ điều kiện nghiệm thu đầu-cuối đã điền

Sản phẩm bàn giao gồm bản đồ ở mục 3, hai bảng phân bổ ở mục 7.2–7.3 và bộ điều kiện dưới đây. Mỗi dòng mô tả **Cho trước (Given) – Khi (When) – Thì (Then)**; nhóm triển khai có thể dùng để kiểm thử mà không cần thông tin chẩn đoán hay điều trị.

| Mã | Cho trước | Khi | Thì: đầu ra và bằng chứng cần đạt |
|---|---|---|---|
| AC-01 | LH-001 đang giữ NL-01, 09:00–09:20, công suất một | Yêu cầu khác xin xác nhận cùng chỗ | Từ chối yêu cầu mới với lý do xung đột; LH-001 còn nguyên; số lịch xác nhận trong khoảng vẫn bằng một. |
| AC-02 | Đã xác minh HS-091 và HS-010 là một người, có người phê duyệt | Người có quyền gộp về HS-010 | Có ánh xạ HS-091 → HS-010, nhật ký và danh sách kiểm tra liên kết; không mất hoặc nhân đôi lịch, lượt, kết quả, chứng từ, tiền. |
| AC-03 | LH-001 hợp lệ và định danh đã đối chiếu | Tiếp nhận lần đầu rồi gửi lại cùng yêu cầu | Lần đầu mở LK-001; lần sau trả cùng mã; đúng một lượt và một dòng DV-KHAM, không tính tiền hai lần. |
| AC-04 | Nhân sự có quyền đã phát hành CD-A-001 và CD-B-001 trong LK-001 | Bộ phận được giao cập nhật công việc và CP-001 được xác nhận thực cấp | CD-B-001 có bằng chứng hoàn thành và KQ-B-001; CD-A-001 còn chưa thực hiện; CP-001 có lô, lượng thực cấp và người xác nhận; mỗi dòng tính tiền truy về nguồn, không lấy yêu cầu cấp thay thực cấp. |
| AC-05 | TH-001 đã thu 240.000; CD-A-001 chưa bắt đầu, được duyệt hủy không phí | Tài chính ghi điều chỉnh liên kết DV-A | Giữ khoản gốc và lý do hủy; giảm 300.000 gồm bảo hiểm 240.000 và người bệnh 60.000; bảng cuối là 500.000 = 320.000 + 180.000; tạo khoản phải hoàn 60.000. |
| AC-06 | Khoản phải hoàn 60.000 đã được duyệt, người nhận hợp lệ | HT-001 được xác nhận hoàn thành công rồi yêu cầu này được gửi lại | Có một khoản hoàn hiệu lực 60.000, liên kết TH-001; thu ròng người bệnh 180.000; gửi lặp không sinh thêm giao dịch hoàn. |
| AC-07 | KQ-B-001 bản 1 đã công bố, cần sửa mã tham chiếu hành chính | Bản 2 được người có quyền lập, duyệt và công bố | Bản 1 giữ lịch sử với nhãn bị thay thế; bản hiện hành là 2, có dấu vết gửi lại cho người nhận có quyền; CD-B-001 và dòng DV-B 100.000 không đổi. |
| AC-08 | Các công việc đủ điều kiện bàn giao, bảo hiểm chấp nhận 320.000 nhưng chưa chuyển tiền | Đóng phần phục vụ rồi sau đó đối chiếu BH-001 thực nhận đủ | Lúc đóng phục vụ vẫn theo dõi phải thu bảo hiểm 320.000 với người phụ trách; chỉ sau giao dịch thực nhận đã đối chiếu mới tất toán toàn ca với thu ròng 500.000 và công nợ bằng không. |

**Vì sao chọn thiết kế này?**

1. **Tách mã và vòng đời:** cho phép CD-A-001 hủy trong khi CD-B-001 hoàn thành và KQ-B-001 đổi phiên bản; một nhãn “đã xong” không thể diễn đạt ba sự thật đồng thời.
2. **Giữ liên kết thay vì xóa:** ánh xạ hồ sơ cũ, khoản đảo và phiên bản kết quả giúp truy lại căn cứ của chứng từ và thông tin đã gửi trước khi sửa.
3. **Phân bổ nghĩa vụ trước, đối chiếu tiền sau:** khoản hoàn chỉ trả phần người bệnh đã nộp thừa; bảo hiểm chấp nhận là một mốc xác nhận, không phải bằng chứng tiền đã về.
4. **Quyền theo hành động và bằng chứng:** người đặt lịch không cần đọc kết quả; phê duyệt hoàn tiền không thay thế xác nhận giao dịch; người soạn bản 2 không tự được công bố nếu chưa có quyền duyệt.

**Nhánh ngoại lệ độc lập:** nếu HT-001 hết thời gian chờ mà chưa biết có thành công hay không, giữ khoản ở trạng thái đang đối soát và tra cứu bằng đúng mã giao dịch cũ. Không tạo HT-002 chỉ để thử lại; chỉ chuyển sang đã hoàn khi có chứng cứ thành công, hoặc thực hiện lại có kiểm soát khi đã xác minh lần trước không thành công. Nhánh này thay cho kết quả thành công ở AC-06, không cộng thêm tiền vào ca chính. Nếu CD-A-001 đã bắt đầu trước yêu cầu hủy, AC-05 không còn đủ điều kiện; chuyển người có quyền xem xét ngừng/điều chỉnh thay vì tự đảo 300.000.

## 8. Kiểm chứng hành trình bằng dữ liệu giả lập

Các phép thử sau dùng dữ kiện mục 7. Thử đặt lịch được chạy trên bản sao dữ liệu trước tiếp nhận; các thử nghiệm lỗi không cộng thêm lượt hoặc tiền vào ca chính. “Kết quả mong đợi” là quy tắc của mô hình học tập, không phải khẳng định mọi cơ sở đều dùng cùng một chính sách.

| Mã | Thao tác kiểm chứng | Kết quả mong đợi và bằng chứng cần xem |
|---|---|---|
| KT-01 | Gửi yêu cầu thứ hai vào NL-01, 09:00–09:20 khi LH-001 còn hiệu lực | Không tạo thêm lịch xác nhận; thông báo xung đột đúng nguồn lực và giữ nguyên LH-001. |
| KT-02 | Trên bản sao có chỗ trống, hai yêu cầu khác mã cùng xác nhận một lúc vào công suất một | Chỉ một lịch được xác nhận; yêu cầu còn lại thất bại rõ ràng, không có hai thông báo xác nhận cho cùng chỗ. |
| KT-03 | Đặt hẹn kế tiếp NL-01, 09:20–09:40 với đủ các điều kiện khác | Không bị chặn chỉ vì sát giờ kết thúc, vì bài tập không có khoảng đệm. |
| KT-04 | Gợi ý gộp hai hồ sơ chỉ vì cùng điện thoại | Không tự gộp; yêu cầu xác minh và phê duyệt định danh. |
| KT-05 | Gộp HS-091 vào HS-010 sau xác minh hợp lệ | Mã cũ điều hướng được; liên kết lịch, lượt, kết quả, chứng từ và tiền không mất, không nhân đôi; có nhật ký và người duyệt. |
| KT-06 | Bấm tiếp nhận LH-001 hai lần | Trả về cùng LK-001; không tạo lượt mới hoặc hai khoản khám. |
| KT-07 | Hủy CD-A-001 sau TH-001, trước khi dịch vụ bắt đầu | Chỉ định được hủy có lý do; tổng cuối 500.000; bảo hiểm 320.000; người bệnh 180.000; phải hoàn 60.000, không phải 300.000. |
| KT-08 | Gửi lặp yêu cầu hoàn HT-001 sau khi đã hoàn thành công | Một giao dịch hoàn hiệu lực; không tạo khoản hoàn 60.000 thứ hai; thu ròng người bệnh vẫn 180.000. |
| KT-09 | Thử hủy CD-B-001 như dịch vụ chưa làm | Bị chặn theo chính sách ca; chuyển đúng quy trình xem xét điều chỉnh, không xóa kết quả hoặc đảo tiền tự động. |
| KT-10 | Thu ngân thử sửa KQ-B-001; nhân viên đặt lịch thử xem nội dung kết quả | Bị từ chối do thiếu quyền; không thay đổi dữ liệu; ghi sự kiện truy cập bị từ chối theo thiết kế nhật ký. |
| KT-11 | Công bố phiên bản 2 của KQ-B-001 sau phê duyệt | Truy được cả hai phiên bản và mối liên kết thay thế; người nhận thấy phiên bản hiện hành; không tăng viện phí. |
| KT-12 | Ghi nhận đã thu đủ bảo hiểm chỉ từ trạng thái hồ sơ được chấp nhận | Không được coi là tiền đã nhận; công nợ vẫn 320.000 cho tới khi có giao dịch thực nhận đã đối chiếu. |

Bằng chứng cần ghép theo chuỗi mã: `HS-010 → LH-001 → LK-001 → CD-A-001/CD-B-001 → KQ-B-001/KT tương ứng → TH-001/HT-001/BH-001`. Không chỉ chụp màn hình tổng tiền cuối; phải kiểm tra liên kết nguồn và lịch sử của các sự kiện quan trọng.

Nếu có tích hợp đặt lịch, ngân hàng hoặc bảo hiểm, cần kiểm chứng thêm lúc phản hồi chậm, phản hồi trùng và chưa biết kết quả giao dịch. Khi chưa biết tiền đã hoàn hay chưa, trạng thái phải thể hiện đang đối soát; không cho nhân viên tự coi thất bại rồi lập lại giao dịch khác mà bỏ qua giao dịch đầu.

## 9. Đọc chất lượng vận hành từ đúng điểm nghẽn

Chỉ số cần có phạm vi và mốc đo nhất quán. Một số lựa chọn gắn trực tiếp với hành trình:

| Chỉ số | Định nghĩa sử dụng trong mô hình | Cần tránh |
|---|---|---|
| Thời gian chờ tiếp nhận | Từ lúc ghi nhận có mặt đến lúc hoàn thành tiếp nhận | Dùng giờ đặt hẹn thay cho giờ có mặt rồi quy toàn bộ chênh lệch cho quầy tiếp nhận. |
| Thời gian chờ phục vụ | Từ lúc vào hàng đợi hợp lệ đến lúc công đoạn bắt đầu | Gộp chờ phòng khám với chờ dịch vụ kỹ thuật thành một số không biết nơi xử lý. |
| Tỷ lệ không đến | Lịch có trạng thái không đến chia lịch thuộc diện phải đến trong cùng kỳ, loại lịch đã hủy theo quy tắc chốt trước | Tính lịch đổi ngày hai lần hoặc suy không đến từ việc chưa có thanh toán. |
| Hồ sơ nghi trùng chưa xử lý | Số yêu cầu xác minh còn mở, kèm tuổi yêu cầu | Coi mọi gợi ý trùng của phần mềm là lỗi định danh đã được xác nhận. |
| Khoản hoàn đang chờ | Số lượng, số tiền và thời gian từ phê duyệt đến hoàn thành công | Đếm khoản hoàn đã duyệt như tiền đã ra khỏi quỹ. |
| Kết quả điều chỉnh | Số bản công bố phải thay thế, phân loại nguyên nhân và tình trạng thông báo lại | Dùng tỷ lệ này để suy kết luận chuyên môn hoặc gây áp lực bỏ qua việc báo lỗi. |
| Công nợ bảo hiểm | Số tiền theo trạng thái đề nghị, chấp nhận, tranh chấp và đã thực nhận | Đánh đồng chấp nhận thanh toán với đã thu được tiền. |

Tách dữ liệu đo hiệu suất khỏi quyền xem nội dung nhạy cảm. Quản lý có thể cần thống kê tổng hợp nhưng không mặc nhiên cần đọc toàn bộ kết quả của từng người bệnh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Dùng mã lịch hẹn làm mã hồ sơ và mọi đối tượng cùng trạng thái “hoàn thành” | Trộn kế hoạch, lần đến và đầu ra; hủy lịch có thể làm mất lịch sử, không biểu diễn được chỉ định hủy cùng kết quả hoàn thành. | “LH-001 xong nên toàn bộ xong” → giữ HS-010, LH-001, LK-001, CD và KQ riêng; hiển thị trạng thái từng đối tượng cùng liên kết nguồn. |
| Chỉ kiểm tra lịch trống khi mở màn hình | Hai yêu cầu đồng thời cùng thấy chỗ còn; xác nhận cả hai làm vượt công suất nguồn lực. | “Chỗ trống lúc tải trang thì luôn đặt được” → kiểm tra và giữ chỗ tại xác nhận, thử hai yêu cầu đồng thời, đúng một yêu cầu thành công khi công suất một. |
| Tự gộp hồ sơ trùng số điện thoại rồi xóa mã cũ | Điện thoại có thể dùng chung; gộp nhầm người hoặc mất liên kết chứng từ và kết quả. | “Cùng số thì xóa HS-091” → chỉ gộp sau xác minh/phê duyệt, lưu ánh xạ sang HS-010 và kiểm tra từng loại liên kết cùng số dư sau gộp. |
| Hủy DV-A bằng cách xóa dòng đã thu và hoàn 300.000 cho người bệnh | Nhầm giá dịch vụ với tiền người bệnh nộp; mất dấu khoản gốc, hoàn cả phần bảo hiểm chưa thu từ người bệnh. | “Xóa 300.000 rồi trả 300.000” → lưu điều chỉnh giảm 300.000 theo hai bên, xác định người bệnh nộp thừa 60.000 và chỉ hoàn số này theo chứng cứ. |
| Ghi “đã hoàn” ngay lúc duyệt hoặc gửi lệnh, rồi gửi lệnh mới khi hết thời gian chờ | Phê duyệt không chứng minh tiền đã ra; giao dịch chưa rõ có thể đã thành công, gửi lại bằng mã mới gây hoàn hai lần. | “Duyệt là đã hoàn” → tách chờ thực hiện/đang đối soát/đã hoàn, tra mã HT-001 và chỉ chốt sau xác nhận giao dịch; yêu cầu lặp không tạo khoản mới. |
| Thu ngân ghi đè bản kết quả đã công bố | Nhầm quyền thu phí với quyền nội dung; người nhận cũ không biết bản nào còn hiệu lực, không truy được lý do đổi. | “Sửa trực tiếp bản 1 cho nhanh” → chặn sai quyền, tạo bản 2 với người lập/duyệt/lý do/thời điểm, giữ bản 1 và dấu vết thông báo lại. |
| Đánh dấu tất toán 500.000 khi bảo hiểm mới chấp nhận 320.000 | Nhầm phân bổ và quyết định chi trả với tiền thực nhận; che công nợ và làm sai báo cáo dòng tiền. | “Chấp nhận = đã thu” → sau hoàn ghi thu ròng người bệnh 180.000 và phải thu bảo hiểm 320.000; chỉ tất toán sau nhận đủ và đối chiếu thành công. |

## Bài thực hành

Sáu bài dưới đây dùng dữ liệu giả lập An Hòa ở mục 7, nhưng **mỗi bài bắt đầu từ ảnh chụp dữ liệu riêng**, không lấy thao tác hoặc tiền của bài trước cộng vào bài sau. Có thể giải từng bài độc lập; không bổ sung người bệnh thật hoặc tự đổi giá và tỷ lệ.

1. **Phân loại đối tượng, mức cơ bản.** Đầu vào gồm HS-010, LH-001, LK-001, CD-A-001 đã hủy, CD-B-001 hoàn thành và KQ-B-001 có bản 1 bị thay thế bởi bản 2. Lập bảng sáu dòng với loại đối tượng, mã cha/liên kết và một trạng thái phù hợp. Nêu hai lý do không dùng chung một mã trạng thái cho cả chuỗi.
2. **Bản đồ bàn giao.** LK-001 có lịch LH-001, hai chỉ định, kết quả KQ-B-001, phiếu thực cấp CP-001, khoản phải hoàn HT-001 và hồ sơ bảo hiểm BH-001 còn phải thu. Lập bảng ít nhất sáu bàn giao, mỗi dòng có nơi giao, nơi nhận, đối tượng và điều kiện nhận; chỉ rõ ai theo dõi công nợ và ai công bố kết quả điều chỉnh.
3. **Biên của đặt lịch và tiếp nhận.** Trên bản sao trước tiếp nhận, LH-001 đã giữ NL-01 lúc 09:00–09:20, công suất một, không đệm. Xử lý ba yêu cầu: hẹn thứ hai cùng khoảng; hẹn kế tiếp 09:20–09:40 đủ điều kiện khác; gửi tiếp nhận LH-001 hai lần. Viết ba kết quả mong đợi kèm số lịch hoặc lượt, và thêm một phép thử hai yêu cầu đồng thời trên chỗ ban đầu trống để kiểm tra cạnh tranh.
4. **Hủy sau thu tiền.** Dùng bảng 800.000 ở mục 7.2, TH-001 thu người bệnh 240.000; DV-A giá 300.000, bảo hiểm 240.000 và người bệnh 60.000, chưa thực hiện, được duyệt hủy toàn bộ không phí; bảo hiểm chưa chuyển tiền. Lập bảng trước/sau cho tổng nghĩa vụ, phần từng bên, tiền đã thu, số phải hoàn và công nợ; kết luận ca có được gọi là thu đủ sau HT-001 thành công hay không.
5. **Bằng chứng và quyền khi điều chỉnh.** HT-001 đã được duyệt nhưng chưa có xác nhận giao dịch; KQ-B-001 bản 2 mới soạn, chưa duyệt, để sửa mã tham chiếu hành chính của bản 1. Thu ngân yêu cầu tự công bố bản 2, nhân viên đặt lịch yêu cầu xem nội dung. Lập hai danh sách bằng chứng để chuyển sang “đã hoàn” và “đã công bố”, quyết định hai yêu cầu quyền truy cập, và nêu dữ liệu lịch sử không được xóa.
6. **Thiết kế xử lý chênh lệch tổng hợp.** Biến thể độc lập sau hủy: tổng 500.000, người bệnh chịu 180.000 và đã thu ròng đúng 180.000; bên bảo hiểm chỉ chấp nhận 300.000 trong 320.000 đề nghị, chưa chuyển tiền. Khoản 20.000 còn chờ xác minh trách nhiệm, chưa có quyết định chuyển cho người bệnh hoặc cơ sở. Thiết kế bảng trạng thái số tiền, một thông báo cho thu ngân và điều kiện bàn giao cho bộ phận bảo hiểm; chứng minh tổng phân bổ vẫn cân và không tự báo người bệnh nợ thêm.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Một bảng hợp lệ:

| Mã | Loại và liên kết | Trạng thái mẫu |
|---|---|---|
| HS-010 | Hồ sơ người bệnh; gốc định danh của chuỗi | Đang sử dụng; giữ lại sau gộp |
| LH-001 | Lịch giữ NL-01, liên kết HS-010 | Đã tiếp nhận sau khi mở lượt |
| LK-001 | Lượt của HS-010, phát sinh từ LH-001 | Chờ hoàn tất công việc hoặc đã đóng nếu đủ điều kiện bàn giao |
| CD-A-001 | Chỉ định thuộc LK-001 | Đã hủy có phê duyệt |
| CD-B-001 | Chỉ định thuộc LK-001 | Hoàn thành |
| KQ-B-001 | Kết quả của CD-B-001, thuộc LK-001 | Bản 2 hiện hành đã công bố; bản 1 bị thay thế |

Hai lý do: hồ sơ vẫn tồn tại khi một lịch bị hủy; trong cùng lượt có chỉ định hủy, chỉ định hoàn thành và kết quả nhiều phiên bản. Một trạng thái chung sẽ làm mất các sự thật đồng thời đó. Không bắt buộc chọn “đã đóng” cho LK-001 nếu đề chưa cung cấp bằng chứng đóng đủ điều kiện.

**Bài 2.** Một bộ bàn giao đủ dùng:

| Nơi giao → nơi nhận | Đối tượng và điều kiện nhận |
|---|---|
| Đặt lịch → tiếp nhận | LH-001 đang hiệu lực, đúng HS-010 và nguồn lực; tiếp nhận đối chiếu định danh trước mở LK-001. |
| Tiếp nhận → đơn vị phục vụ | LK-001, mã hàng đợi và đơn vị được giao; không tạo lượt thứ hai do gửi lặp. |
| Người phát hành có quyền → nơi thực hiện | CD-A-001/CD-B-001 thuộc đúng lượt, trạng thái cho phép và điều kiện tài chính theo chính sách; không thực hiện CD-A-001 đã hủy. |
| Nơi thực hiện → người duyệt/nơi trả kết quả | KQ-B-001 có nguồn CD-B-001, người lập, phiên bản và bằng chứng; chỉ người có quyền công bố bản được duyệt và theo dõi thông báo lại. |
| Khu cấp phát → kho và thu ngân | CP-001 xác nhận lô, lượng thực cấp, người thực hiện; kho cập nhật tồn, thu ngân tính lượng thực tế. |
| Bộ phận điều chỉnh → thu ngân/người duyệt hoàn | Căn cứ hủy, khoản gốc TH-001 và nghĩa vụ mới; theo dõi HT-001 tới xác nhận hoàn, không sửa nội dung kết quả. |
| Thu ngân/đối chiếu → bộ phận bảo hiểm | BH-001 đúng bảng kê sau điều chỉnh, số chấp nhận và chưa thu 320.000; có người phụ trách, mốc rà soát và bằng chứng đối chiếu tiền về. |

Điểm đạt là cả người nhận lẫn điều kiện nhận đều rõ. Chỉ liệt kê tên bộ phận không phát hiện được chỉ định treo hoặc công nợ mất người theo dõi.

**Bài 3.** Yêu cầu cùng khoảng bị từ chối, vẫn một lịch xác nhận trên NL-01; hẹn 09:20–09:40 được chấp nhận nếu đủ điều kiện, khi đó có hai lịch kế tiếp nhưng không giao nhau vì dùng khoảng nửa mở và không đệm. Hai lần tiếp nhận LH-001 trả cùng LK-001, đúng một lượt và không lặp khoản khám. Với phép thử cạnh tranh độc lập, cho hai mã yêu cầu cùng xin xác nhận chỗ ban đầu trống; kết quả phải đúng một thành công và một thất bại rõ ràng. Cần thử ở lúc xác nhận vì nhìn chỗ trống trên màn hình không bảo đảm chỗ còn khi ghi nhận.

**Bài 4.** Bảng đối chiếu:

| Đại lượng | Trước hủy | Sau hủy, trước hoàn | Sau HT-001 thành công |
|---|---:|---:|---:|
| Tổng nghĩa vụ | 800.000 | 500.000 | 500.000 |
| Bảo hiểm chịu | 560.000 dự kiến | 320.000 theo xác nhận cuối | 320.000 |
| Người bệnh chịu | 240.000 | 180.000 | 180.000 |
| Thu gộp từ người bệnh | 240.000 | 240.000 | 240.000 |
| Đã hoàn cho người bệnh | 0 | 0 | 60.000 |
| Thu ròng từ người bệnh | 240.000 | 240.000 | 180.000 |
| Còn phải hoàn người bệnh | 0 | 60.000 | 0 |
| Tiền bảo hiểm thực nhận | 0 | 0 | 0 |
| Phải thu bảo hiểm theo xác nhận cuối | Chưa chốt; đang dự kiến 560.000 | 320.000 | 320.000 |

Chỉ hoàn 60.000 vì đó là phần người bệnh đã nộp thừa, không phải trả cả giá DV-A. Sau hoàn chưa thu đủ toàn ca: người bệnh hết nghĩa vụ còn lại nhưng bảo hiểm chưa trả 320.000. Giữ điều chỉnh liên kết khoản gốc để giải thích các số thay đổi.

**Bài 5.** Để ghi **đã hoàn**, cần liên kết TH-001, khoản điều chỉnh và số phải hoàn, người đề nghị/duyệt đúng quyền, người nhận hợp lệ, phương thức và mã HT-001, xác nhận giao dịch thành công và đối chiếu không hoàn lặp. Chỉ có phê duyệt thì còn chờ thực hiện hoặc đối soát, vì chưa chứng minh tiền đã trả. Để ghi **đã công bố**, cần bản 1 và bản 2 liên kết thay thế, lý do hành chính, người lập, người duyệt đúng quyền, thời điểm công bố, liên kết đúng CD-B-001/LK-001, người nhận hợp lệ và dấu vết gửi lại. Bản mới soạn chưa được trình bày là bản hiện hành đã duyệt. Từ chối thu ngân tự công bố và nhân viên đặt lịch xem nội dung vì các quyền đó không phục vụ nhiệm vụ của họ trong ma trận bài. Không xóa bản 1, nhật ký gửi, phiếu thu gốc, căn cứ điều chỉnh hoặc lần xử lý hoàn.

**Bài 6.** Giữ ba ngăn trách nhiệm: 180.000 người bệnh chịu và đã thu ròng; 300.000 bảo hiểm chấp nhận nhưng chưa thực nhận; 20.000 chờ xác minh/tranh chấp, chưa phân bổ lại. Tổng giải thích được `500.000 = 180.000 + 300.000 + 20.000 chờ xử lý`. Màn hình thu ngân có thể ghi: “Người bệnh không còn nợ theo phân bổ hiện hành; bảo hiểm chưa thu 300.000; chênh 20.000 đang chờ xác minh, chưa chuyển trách nhiệm.” Bàn giao BH-001 cùng bảng kê, phản hồi giảm 20.000, lý do cần làm rõ, người phụ trách và mốc rà soát; yêu cầu căn cứ và người có thẩm quyền quyết định trước đổi nghĩa vụ. Không tự nâng người bệnh chịu thành 200.000 và không gọi toàn ca đã tất toán, vì cả tiền bảo hiểm và phần chênh vẫn chưa được giải quyết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy lịch hẹn không đồng nghĩa xóa hồ sơ người bệnh, và người đến không hẹn vẫn có thể có lượt khám?
2. Một chỉ định đã phát hành nhưng chưa có kết quả có chắc là công việc bị thất lạc không? Cần đọc thêm thông tin gì?
3. Điều gì sai nếu dùng số hàng đã giữ để ghi nhận đã cấp và lập khoản tính tiền cuối cùng?
4. Vì sao không thể suy trạng thái “không đến” chỉ từ việc chưa có giao dịch thanh toán?
5. Quyền xem báo cáo tổng hợp có tự cho phép xuất toàn bộ nội dung kết quả cá nhân không? Vì sao?
6. Nếu kết quả được công bố sau khi người bệnh rời cơ sở và lượt đã đóng phần phục vụ, công việc đó cần được quản lý thế nào để không bị mất dấu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không đồng nghĩa.** Hồ sơ quản lý định danh xuyên nhiều lần đến, lịch chỉ là kế hoạch cho một thời điểm. Hủy lịch không làm người đó hoặc lịch sử biến mất; tiếp nhận không hẹn có thể mở lượt theo quy tắc cơ sở mà không cần tạo lịch giả để hợp thức hóa.
2. **Chưa thể kết luận thất lạc.** Cần xem loại dịch vụ có tạo phiếu kết quả không, trạng thái tiếp nhận/thực hiện, bằng chứng hoàn thành, nơi phụ trách và hạn trả theo chính sách. Có thể công việc còn đang làm, chờ duyệt hoặc hoàn thành bằng chứng khác; khoản thu cũng không thay thế các bằng chứng đó.
3. **Giữ hàng chưa phải giao hàng.** Nếu lượng thực cấp ít hơn hoặc yêu cầu bị hủy, ghi nhận theo lượng giữ sẽ sai tồn kho và viện phí. Cần phiếu thực cấp có lượng, lô, người xác nhận và đối chiếu hồ sơ được phê duyệt trước chốt dòng phát sinh.
4. **Thanh toán là dòng khác với có mặt.** Có thể thu sau hoặc còn công nợ dù người bệnh đã đến. “Không đến” phải căn cứ lịch thuộc diện phải đến, mốc có mặt và quy tắc chốt trạng thái, đồng thời loại lịch đã hủy/đổi theo chính sách.
5. **Không.** Báo cáo tổng hợp phục vụ quản lý vận hành không mặc nhiên cần dữ liệu chi tiết nhạy cảm. Phải kiểm tra phạm vi dữ liệu và hành động xuất riêng; quyền xem số đếm không thay thế quyền xem hoặc xuất kết quả của từng người.
6. **Giữ một công việc hậu xử lý có mã, người phụ trách và điều kiện hoàn tất.** Nó vẫn liên kết chỉ định, lượt và hồ sơ, có hạn xử lý, quyền công bố và nhật ký phiên bản/gửi. Đóng phần phục vụ chỉ kết thúc một mốc vận hành, không được xóa nhiệm vụ trả kết quả muộn khỏi danh sách theo dõi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lịch, lượt, chỉ định và kết quả có mã riêng; từ kết quả truy được đúng hồ sơ, lượt và chỉ định nguồn.
- [ ] Bản đồ từng bàn giao nêu đơn vị giao/nhận, đầu vào, đầu ra và điều kiện nhận; công việc sau đóng lượt vẫn có người phụ trách.
- [ ] Thử đặt đồng thời vào nguồn lực công suất một chỉ tạo một xác nhận; hai hẹn sát nhau 09:20 không bị chặn sai khi không có đệm.
- [ ] Gộp HS-091 chỉ sau xác minh và phê duyệt; mã cũ điều hướng được và hậu kiểm không mất/nhân đôi lịch, kết quả, chứng từ hoặc tiền.
- [ ] Gửi lặp tiếp nhận LH-001 trả cùng LK-001; không phát sinh lượt hoặc khoản khám thứ hai.
- [ ] Hủy CD-A-001 giữ khoản gốc và lý do; bảng cuối đúng 500.000, bảo hiểm 320.000, người bệnh 180.000, khoản phải hoàn 60.000.
- [ ] Phê duyệt hoàn chưa bị hiển thị là đã hoàn; phản hồi chưa rõ phải đối soát và gửi lặp HT-001 không trả tiền lần hai.
- [ ] KQ-B-001 bản 2 chỉ hiện hành sau duyệt/công bố; bản 1, lý do đổi, người thao tác, thời điểm và dấu vết gửi lại vẫn truy xuất theo quyền.
- [ ] Thử quyền thu ngân sửa/công bố kết quả và nhân viên đặt lịch đọc nội dung đều bị từ chối; phiếu thực cấp chỉ tính lượng thực tế được xác nhận.
- [ ] Đóng phục vụ, người bệnh hết nợ và tất toán toàn ca có điều kiện riêng; bảo hiểm mới chấp nhận vẫn còn phải thu cho đến giao dịch thực nhận đã đối chiếu; toàn bộ dữ liệu kiểm thử là giả lập.

## 10. Khi nào có thể kết luận hành trình đã khép lại?

Hãy kiểm tra trên từng dòng vận hành, thay vì chỉ nhìn một dấu tích xanh:

- Đúng hồ sơ, đúng lượt; các mã cũ sau gộp vẫn truy được, không mất lịch sử.
- Các công đoạn đã hoàn thành, hủy hợp lệ hoặc có người nhận xử lý phần còn lại; không còn chỉ định treo không rõ chủ sở hữu.
- Kết quả được công bố đúng quyền và đúng phiên bản; điều chỉnh đã có lưu vết và kế hoạch thông báo lại phù hợp.
- Dòng cấp phát và dòng tính tiền khớp lượng thực tế theo hồ sơ được phê duyệt, không tính lượng mới dự kiến.
- Tổng nghĩa vụ sau điều chỉnh được phân bổ rõ cho từng bên; tiền đã thu, tiền phải hoàn và công nợ không bị trộn.
- Đóng lượt phục vụ, tất toán phần người bệnh và tất toán toàn bộ công nợ là các mốc khác nhau. Mỗi mốc phải có điều kiện và người chịu trách nhiệm rõ ràng.

Điểm cốt lõi của bản đồ ngoại trú là giữ được sự liên tục của **đúng người, đúng lượt, đúng công việc, đúng phiên bản và đúng bên chi trả**. Khi một mắt xích thay đổi, phải biết đối tượng nào thay đổi theo, đối tượng nào không thay đổi và ai cần nhận bàn giao tiếp theo.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra ranh giới đối tượng và mẫu kiểm soát trao đổi dữ liệu. Dẫn phiên bản **HL7 FHIR R4 v4.0.1** cố định để người học đối chiếu nhất quán, không coi đây là phiên bản mới nhất hoặc quy định pháp luật Việt Nam. Giá, tỷ lệ 80/20, quyền theo vai trò và chính sách hủy của An Hòa là giả định bài học, không được suy thành quyền lợi hoặc quy trình bắt buộc ở mọi cơ sở.

1. [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html)
   Tra định nghĩa lịch hẹn, nguồn lực tham gia, kiểm tra khả dụng và quan hệ giữa lịch hẹn với lượt; kiểm tra khả dụng chưa bảo đảm đặt thành công.
2. [HL7 FHIR R4 – Encounter](https://hl7.org/fhir/R4/encounter.html)
   Tra phạm vi lượt tương tác, vòng đời và ranh giới với Appointment; mốc bắt đầu và cách gộp lượt cần xét thực hành của từng tổ chức.
3. [HL7 FHIR R4 – Patient](https://hl7.org/fhir/R4/patient.html)
   Tra thông tin định danh/hành chính, Linking Patients và Merging records để thiết kế ánh xạ hồ sơ trùng; liên kết chuẩn không tự quy định đầy đủ chức năng gộp hay di chuyển dữ liệu.
4. [HL7 FHIR R4 – DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)
   Tra ranh giới báo cáo kết quả, chủ thể, lượt và liên kết yêu cầu nguồn; dùng để đối chiếu cấu trúc, không dùng để diễn giải kết quả chuyên môn.
5. [HL7 FHIR R4 – Financial Module](https://hl7.org/fhir/R4/financial-module.html)
   Tra các nhóm CoverageEligibility, Claim/ClaimResponse và PaymentReconciliation để tách quyền lợi, quyết định chi trả và đối chiếu thanh toán.
6. [HL7 FHIR R4 – Security and Privacy Module](https://hl7.org/fhir/R4/secpriv-module.html)
   Tra kiểm soát truy cập, ủy quyền, AuditEvent và Provenance làm cơ sở đặc tả quyền thao tác, nhật ký và nguồn gốc thay đổi; chuẩn không áp đặt một cơ chế bảo mật duy nhất.
