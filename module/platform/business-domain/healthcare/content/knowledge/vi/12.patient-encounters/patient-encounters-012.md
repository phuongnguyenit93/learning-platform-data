# Kiểm tra tính nhất quán giữa lượt khám, chỉ định và tài khoản viện phí

> **Trọng tâm:** Một lượt khám kết thúc không đồng nghĩa mọi chỉ định đã thực hiện, mọi khoản phí đã đúng hoặc mọi bên đã thanh toán. Đối soát phải nối được đúng đối tượng, đúng phiên bản và đúng thời điểm; chỉ ra khoản lệch cùng người chịu trách nhiệm xử lý; giữ nguyên lịch sử khi sửa sai.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập bảng đối soát có nguồn, trạng thái, liên kết và thời điểm chốt cho từng lượt, chỉ định và tài khoản viện phí.
2. Phân biệt lỗi định danh, lỗi liên kết, lệch trạng thái, lệch khoản phí và lệch thu/hoàn tiền.
3. Tính riêng phí ròng, trách nhiệm từng bên, tiền thực nhận, phải thu và khoản phải hoàn cho người nộp.
4. Xử lý được bốn nhánh giả lập: lịch hẹn trùng, hồ sơ trùng, hủy dịch vụ đã thu tiền và sửa kết quả có lưu vết.
5. Xác định ai được phát hiện, ai được sửa và ai phải phê duyệt; kiểm chứng rằng sửa một lỗi không tạo thêm khoản thu hoặc xóa dấu vết cũ.

## 1. Bối cảnh và phạm vi

Bài học thuộc chương **Lượt khám** của miền nghiệp vụ y tế. Nội dung tập trung vào kiểm soát vận hành từ lịch hẹn, tiếp nhận, quản lý lượt đến chỉ định, trả kết quả và viện phí. Kiến thức BA cơ bản đã có ở module BUSINESS_ANALYSIS nên không trình bày lại kỹ thuật thu thập yêu cầu hoặc mô hình hóa chung.

Toàn bộ mã định danh, dịch vụ, số tiền và chính sách dưới đây là **giả lập phục vụ học tập**, không phải biểu phí hay quyền lợi bảo hiểm thực tế. Bài học không hướng dẫn chẩn đoán, lựa chọn dịch vụ hoặc điều trị; phần kết quả chỉ xét liên kết, trạng thái phát hành và phiên bản.

Sản phẩm nghiệp vụ mong đợi không chỉ là một số tổng khớp. Đó là một bộ hồ sơ đối soát có thể mở lại để trả lời: **Khoản nào? Của lượt nào? Vì sự kiện gì? Ai chịu? Đã nhận hoặc hoàn bao nhiêu? Còn vướng gì?**

## 2. Phân biệt các đối tượng trước khi đối chiếu

### 2.1. Không dùng chung một mã cho nhiều ý nghĩa

| Đối tượng | Câu hỏi đối tượng trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Các định danh nào đang đại diện cho một người theo xác minh được phê duyệt? | Mọi bản ghi cùng họ tên là cùng một người |
| Lịch hẹn | Ai được bố trí vào khung giờ, nguồn lực và địa điểm nào? | Người đó đã đến, đã có lượt thực tế hoặc đã dùng dịch vụ |
| Lượt khám | Hoạt động tiếp nhận và phục vụ cụ thể đang ở giai đoạn nào? | Toàn bộ khoản phí đã được thu đủ |
| Chỉ định | Yêu cầu dịch vụ nào được tạo, cho ai, trong ngữ cảnh lượt nào? | Dịch vụ đã thực hiện hoặc mặc nhiên được phép tính phí |
| Bản ghi thực hiện | Đơn vị cung cấp xác nhận hoạt động nào đã xảy ra, với số lượng nào? | Mọi hoạt động đều thu tiền theo cùng một quy tắc |
| Kết quả | Bản phát hành nào gắn với chỉ định và lần thực hiện nào? | Mỗi phiên bản kết quả là một dịch vụ mới |
| Tài khoản viện phí | Các khoản liên quan được tập hợp vào phạm vi tài chính nào? | Đây là hóa đơn, tiền gửi ngân hàng hoặc bằng chứng đã thanh toán |
| Dòng phí và điều chỉnh | Sự kiện nào làm tăng hoặc giảm nghĩa vụ thanh toán? | Tiền tương ứng đã đi vào hoặc đi ra |
| Phân bổ trách nhiệm | Người bệnh, bên bảo hiểm hoặc bên khác chịu phần nào? | Bên được phân bổ đã chấp thuận hoặc đã trả tiền |
| Phiếu thu, hoàn và phân bổ tiền | Tiền nào đã được xác nhận, dùng cho khoản nào, còn dư bao nhiêu? | Mọi khoản tiền nhận được đều là doanh thu của dịch vụ hiện tại |

FHIR R4 phân biệt Appointment với Encounter và cho phép Encounter tham chiếu tài khoản dùng cho viện phí. Đây là cơ sở tham khảo để không đồng nhất lịch hẹn, lượt thực tế và tài khoản; số lượng đối tượng và quy tắc liên kết cụ thể vẫn phải được cơ sở xác định. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Quan hệ không nhất thiết là một-một

Trong một mô hình vận hành đã được thống nhất:

- Một người có nhiều lịch hẹn và nhiều lượt qua thời gian.
- Một lượt có thể phát sinh nhiều chỉ định; một chỉ định có thể có nhiều lần thực hiện hoặc được hủy trước khi thực hiện.
- Một tài khoản có thể phục vụ nhiều lượt nếu chính sách cho phép. Một lượt cũng có thể có nhiều liên kết tài chính có vai trò khác nhau, nhưng phải xác định rõ khoản nào thuộc tài khoản nào, tránh ghi trùng nghĩa vụ.
- Một chỉ định có thể phát sinh nhiều dòng phí hợp lệ, chẳng hạn dịch vụ chính và thành phần được quy định riêng. Không áp dụng quy tắc máy móc “mỗi chỉ định chỉ được một dòng phí”.
- Một kết quả có nhiều phiên bản nhưng không vì thế mà có thêm lần thực hiện hay khoản phí.
- Một khoản thu có thể được phân bổ cho nhiều dòng nghĩa vụ; một dòng nghĩa vụ có thể được thanh toán bằng nhiều khoản thu.

Mọi báo cáo cần công bố **hạt dữ liệu**, tức một dòng đang đại diện cho điều gì. Không nối thẳng bảng chỉ định, kết quả nhiều phiên bản và nhiều phiếu thu rồi cộng tiền: phép nối có thể nhân bản một dòng phí nhiều lần.

## 3. Thiết kế bộ dữ liệu đối soát

### 3.1. Chốt phạm vi trước khi chạy

Một lần đối soát phải có tối thiểu:

- Mã đợt đối soát, cơ sở, loại lượt và các hệ thống tham gia.
- Thời điểm chốt nghiệp vụ, múi giờ và giới hạn thời gian tiếp nhận dữ liệu.
- Loại tiền, đơn vị số lượng, phiên bản quy tắc phí, phân bổ và làm tròn.
- Phạm vi kiểm tra: toàn bộ lượt, lượt có phát sinh phí, khoản chưa khớp từ kỳ trước hoặc tài khoản còn công nợ.
- Mốc dữ liệu của từng nguồn, bao gồm thời điểm sự kiện xảy ra và thời điểm hệ thống nhận được.

**Ví dụ:** Đối soát ngày giả lập D, chốt lúc 17:00 UTC+07:00; dữ liệu được trích lúc 17:10. Một sự kiện hủy có hiệu lực 16:55 nhưng đến hệ thống viện phí lúc 17:08 phải được nhận diện là dữ liệu đến muộn. Không kết luận “đã giải quyết xong lúc 17:00” bằng cách âm thầm dùng dữ liệu bổ sung mà không ghi phiên bản đợt đối soát.

Có thể chạy lại thành phiên bản 2 với cùng mốc nghiệp vụ, hoặc đưa vào đợt kế tiếp theo quy định. Cả hai cách đều phải giữ được kết quả trước đó và lý do chênh lệch.

### 3.2. Mỗi trường có nguồn chịu trách nhiệm

| Nhóm thông tin | Nguồn có thẩm quyền trong mô hình bài học | Thông tin phải lưu trong bảng đối soát |
|---|---|---|
| Định danh và hồ sơ trùng | Bộ phận quản trị định danh | Mã nguồn, mã chuẩn sau xác minh, quyết định liên kết/gộp, hiệu lực, người duyệt |
| Lịch hẹn | Hệ thống đặt lịch | Mã lịch, người/nguồn lực, khung giờ, trạng thái, lý do hủy |
| Lượt | Hệ thống tiếp nhận | Mã lượt, hồ sơ, cơ sở, thời gian, lịch liên quan, lịch sử trạng thái |
| Chỉ định | Hệ thống quản lý yêu cầu dịch vụ | Mã chỉ định, mã lượt, dịch vụ, số lượng, trạng thái và người có quyền ra quyết định |
| Thực hiện và phát hành kết quả | Hệ thống đơn vị thực hiện | Mã lần thực hiện, chỉ định nguồn, phiên bản kết quả, trạng thái phát hành |
| Phí và phân bổ nghĩa vụ | Hệ thống viện phí, quy tắc được duyệt | Dòng phí, tài khoản, nguồn phát sinh, số tiền có dấu, phiên bản biểu phí, bên chịu |
| Thu, hoàn và tiền chuyển về | Thu ngân, cổng thanh toán, đối chiếu ngân hàng tương ứng | Mã giao dịch, trạng thái xác nhận, số tiền, người nộp/nhận, tham chiếu phân bổ |
| Chấp thuận phần bảo hiểm | Nguồn quyết định/quyết toán hợp lệ theo thỏa thuận giả lập | Số được chấp thuận, số đã nhận, số còn tranh chấp, chứng từ tham chiếu |

“Nguồn có thẩm quyền” không có nghĩa nguồn đó không thể sai. Nó xác định ai phải kiểm tra và sửa dữ liệu gốc. Báo cáo đối soát không tự thay trạng thái nghiệp vụ hoặc sửa các hệ thống nguồn để làm cho tổng tiền khớp.

### 3.3. Ba bảng chi tiết trước một bảng tổng hợp

Nên tách ít nhất ba lớp:

1. **Liên kết nghiệp vụ:** một dòng cho mỗi chỉ định/lần thực hiện cần kiểm tra, kèm lượt, tài khoản và tham chiếu kết quả hiện hành. Dữ liệu không có chỉ định vẫn phải xuất hiện ở hàng ngoại lệ nếu có khoản phí không tìm được nguồn.
2. **Sổ phí và nghĩa vụ:** một dòng cho mỗi sự kiện tăng, giảm hoặc điều chỉnh đã ghi nhận; tổng hợp theo dòng nghĩa vụ và bên chịu trước khi ghép với kết quả nghiệp vụ.
3. **Sổ tiền và phân bổ:** một dòng cho mỗi giao dịch thu/hoàn được xác nhận, cùng bảng phân bổ tiền vào nghĩa vụ. Tiền đang chờ xác nhận nằm riêng.

Từ đó mới lập bảng tổng hợp theo lượt, tài khoản và bên chịu. Phải đối chiếu được cả hai chiều: **chỉ định không có phí** và **phí không tìm được chỉ định hoặc nguồn thu hợp lệ khác**. Chỉ nối từ các chỉ định có đủ dữ liệu sẽ bỏ sót chính những khoản “mồ côi” cần phát hiện.

Mỗi dòng ngoại lệ nên chứa:

```text
Mã đợt + phiên bản dữ liệu
Mã quy tắc + phiên bản quy tắc
Mã nguồn và mã đối tượng ở từng hệ thống
Giá trị quan sát, giá trị kỳ vọng và căn cứ
Trạng thái nghiệp vụ / trạng thái phí / trạng thái tiền
Số tiền ảnh hưởng và bên chịu ảnh hưởng
Người xử lý, người phê duyệt, hạn theo dõi
Quyết định, sự kiện sửa, kết quả chạy lại, bằng chứng đóng
```

## 4. Các tầng kiểm tra tính nhất quán

### 4.1. Tầng định danh và liên kết

Kiểm tra chuỗi:

```mermaid
flowchart LR
    P[Hồ sơ và ánh xạ định danh được duyệt] --> A[Lịch hẹn]
    P --> E[Lượt khám]
    A --> E
    E --> O[Chỉ định]
    O --> X[Lần thực hiện]
    X --> R[Kết quả và phiên bản]
    E --> C[Liên kết tài khoản]
    O --> F[Dòng phí và điều chỉnh]
    X --> F
    F --> C
    F --> L[Nghĩa vụ từng bên]
    T[Thu và hoàn đã xác nhận] --> M[Phân bổ tiền]
    M --> L
```

Sơ đồ mô tả đường truy vết nghiệp vụ, không bắt buộc mọi dịch vụ đều có kết quả hoặc cùng cấu trúc kỹ thuật.

Các câu hỏi bắt buộc:

- Hồ sơ của lượt và chỉ định có cùng người theo ánh xạ định danh **đã được xác minh** không?
- Cơ sở, đơn vị thực hiện và phạm vi tài khoản có cho phép liên kết đó không?
- Dòng phí tham chiếu đúng chỉ định/lần thực hiện, đúng số lượng và tài khoản không?
- Nếu có đổi liên kết, có bản ghi trước/sau, người duyệt, lý do và hiệu lực không?
- Nếu thu tiền theo người nộp khác người bệnh, quan hệ người nộp và đối tượng được thanh toán có được lưu rõ không?

**Không tự sửa hồ sơ theo tên hoặc số điện thoại giống nhau.** Một cặp nghi trùng là ngoại lệ định danh. Chỉ quyết định được phê duyệt mới cho phép dùng ánh xạ chuẩn khi đối soát. Mã hồ sơ nguồn, giao dịch và chứng từ cũ vẫn phải truy được sau khi gộp.

### 4.2. Tầng trạng thái và thời gian

Tên trạng thái trong bảng sau là nhãn nội bộ của bài học, không phải bộ mã FHIR bắt buộc.

| Tổ hợp quan sát | Nhận định | Kiểm tra tiếp theo |
|---|---|---|
| Lịch đã xác nhận, chưa có lượt | Có thể hợp lệ khi chưa đến ngày/giờ hoặc chưa tiếp nhận | Thời điểm, no-show, quy tắc sinh lượt |
| Lượt đã kết thúc, chỉ định vẫn đang mở | Cần xem xét, chưa đủ để tự hủy chỉ định | Dịch vụ thực hiện sau lượt, chuyển tiếp, yêu cầu còn hiệu lực và người chịu trách nhiệm |
| Chỉ định hoàn tất, chưa có phí | Ngoại lệ tiềm năng | Dịch vụ miễn phí, nằm trong gói, không thu riêng, chờ ghi nhận hay thực sự bỏ sót |
| Chỉ định hủy, phí ròng còn dương | Ngoại lệ nếu chính sách yêu cầu hủy toàn bộ phí | Có phần dịch vụ đã thực hiện được phép tính phí hoặc phí hủy được duyệt không? |
| Chỉ định hủy, phí ròng bằng 0, tiền chưa hoàn | Chưa xong nghĩa vụ tiền | Tiền dư, phê duyệt hoàn, giao dịch hoàn và xác nhận người nhận |
| Lượt kết thúc, tài khoản còn phải thu bảo hiểm | Có thể hợp lệ | Quyết định bên chịu, số đã nhận, hạn theo dõi và trạng thái công nợ |
| Kết quả có bản sửa, xuất hiện thêm phí | Cảnh báo phát sinh trùng | Có lần thực hiện mới và căn cứ tính phí mới hay chỉ cập nhật phiên bản? |
| Tài khoản không cho giao dịch mới nhưng có sự kiện đến muộn | Cần quy trình ngoại lệ | Điều chỉnh kỳ cũ hoặc mở xử lý có duyệt, không bỏ sự kiện |

Chỉ định là một yêu cầu, còn bản ghi thực hiện và kết quả phản ánh các sự kiện khác. Khi tham khảo FHIR R4, ServiceRequest được mô tả riêng với các tài nguyên kết quả; không dùng trạng thái của yêu cầu như bằng chứng duy nhất rằng đã cung cấp dịch vụ. [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

Không quy định cứng “thời gian chỉ định phải nằm hoàn toàn trong thời gian lượt” cho mọi mô hình: có thể có yêu cầu trước tiếp nhận hoặc thực hiện sau lượt. Ngoại lệ hợp lệ cần căn cứ, ngữ cảnh và người chịu trách nhiệm, không chỉ một dấu tích bỏ qua.

### 4.3. Tầng phí và bên chịu

Với mỗi sự kiện tính phí, kiểm tra:

- Mã dịch vụ và phiên bản danh mục có hiệu lực tại thời điểm được quy định trong thỏa thuận.
- Số lượng, đơn vị tính, đơn giá, giảm trừ, quy tắc làm tròn và phạm vi bao gồm trong gói.
- Điều kiện được phép ghi phí: đặt trước, thực hiện hay sự kiện khác theo chính sách đã duyệt.
- Khóa nhận diện sự kiện gốc để gửi lại thông điệp không phát sinh thêm nghĩa vụ.
- Dòng điều chỉnh phải tham chiếu dòng bị điều chỉnh, không xóa số cũ hoặc viết lại đơn giá của chứng từ đã chốt.
- Tổng phần từng bên chịu phải bằng phí ròng trong cùng phạm vi, loại tiền và thời điểm.

Phân biệt **ước tính bảo hiểm**, **đang đề nghị thanh toán** và **đã có căn cứ chấp thuận**. Nếu phần dự kiến 700.000 đồng chưa được chấp thuận thì phải ghi rõ trạng thái dự kiến hoặc đang tranh chấp. Không biến dự kiến thành khoản đã thu, và không tự chuyển khoản bị từ chối sang người bệnh nếu chưa có căn cứ và quy trình cần thiết.

FHIR R4 mô tả Account là điểm tập hợp tài chính có thông tin về bên chịu trách nhiệm; Account không tự chứa toàn bộ chi tiết dòng phí, thanh toán và điều chỉnh. Vì vậy cần đối soát sổ chi tiết, không chỉ nhìn trạng thái tài khoản. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

### 4.4. Tầng tiền, phải thu và phải trả

Trong bài học, tất cả số tiền là VND, không xét thuế, chiết khấu, tỷ giá hoặc khoản ngoài phạm vi. Dòng phí dương làm tăng nghĩa vụ; dòng đảo/giảm mang dấu âm.

```text
Phí ròng = Tổng phí gốc đã ghi nhận + Tổng điều chỉnh có dấu

Phí ròng = Tổng nghĩa vụ còn hiệu lực của từng bên

Tiền thuần = Tiền thu đã xác nhận - Tiền hoàn đã xác nhận
```

Với từng bên chịu, sau khi xác định đúng quyền sở hữu và phân bổ tiền:

```text
Phải thu bên X = max(Nghĩa vụ X - Tiền thuần phân bổ cho X, 0)

Dư tiền bên X = max(Tiền thuần phân bổ cho X - Nghĩa vụ X, 0)
```

Dư tiền phải được phân loại: chờ hoàn, tạm giữ có căn cứ, khoản ứng trước cho phạm vi khác hoặc tiền chưa xác định. **Chỉ sau khi có đủ căn cứ phải hoàn** mới trình bày thành khoản phải trả hoàn tiền đã xác định. Không tự lấy tiền dư của người bệnh bù nợ của bảo hiểm.

Trong ca bên dưới, mọi tiền dư đều đã xác định phải hoàn; không có tiền chưa phân bổ hoặc ứng trước. Khi đó:

```text
Phí ròng = Tiền thuần + Tổng phải thu - Tổng phải trả hoàn tiền
```

Đây là đẳng thức đối soát của **phạm vi giả lập đã nêu**, không thay thế hệ thống sổ kế toán đầy đủ. Nếu có ứng trước, khoản tạm giữ chưa xác định, phí cổng thanh toán, chuyển công nợ, xóa nợ hay tiền của nhiều tài khoản thì phải tách các thành phần tương ứng. Phí dịch vụ của nhà cung cấp và khoản phải trả nhà cung cấp cũng không tự xuất hiện trong tài khoản người bệnh; nếu thuộc phạm vi kiểm tra, phải có sổ và căn cứ riêng.

## 5. Bộ quy tắc đối soát và đường xử lý ngoại lệ

| Mã | Dấu hiệu cần phát hiện | Phân loại | Chủ trì xác minh | Cách xử lý có kiểm soát |
|---|---|---|---|---|
| ID-01 | Lượt/chỉ định khác hồ sơ, chưa có ánh xạ được duyệt | Định danh | Quản trị hồ sơ | Giữ cờ nghi trùng/sai liên kết, xác minh trước khi hợp nhất phạm vi |
| LK-01 | Chỉ định và dòng phí tham chiếu hai lượt khác nhau | Liên kết | Tiếp nhận và viện phí | Kiểm tra chứng cứ nguồn, sửa có phiên bản và phê duyệt đúng vai trò |
| ST-01 | Chỉ định đã hủy nhưng phí ròng khác mức chính sách cho phép | Trạng thái/phí | Đơn vị dịch vụ và viện phí | Xác nhận thực hiện, xác định số được tính, lập dòng điều chỉnh |
| FI-01 | Cùng sự kiện tính phí được ghi nhận hai lần | Trùng nghĩa vụ | Viện phí, tích hợp | Chặn bản gửi lại; nếu đã ghi, lập điều chỉnh tham chiếu, không xóa dòng |
| FI-02 | Phí ròng khác tổng nghĩa vụ từng bên | Phân bổ | Viện phí và bộ phận bảo hiểm | Rà quyết định, phiên bản phân bổ, không sửa tiền để che lệch |
| CA-01 | Thu đã hạch toán ở viện phí nhưng nguồn thanh toán chưa xác nhận | Tiền | Thu ngân và đối chiếu | Giữ trạng thái chờ xác minh; kiểm tra mã tham chiếu và trạng thái nguồn |
| RF-01 | Phí đã giảm, dư tiền có căn cứ hoàn nhưng chưa hoàn xong | Phải trả | Thu ngân và người duyệt hoàn | Ghi nhận phải trả, xác minh người nhận, theo dõi đến khi hoàn được xác nhận |
| RS-01 | Bản sửa kết quả bị xem như lần thực hiện mới | Phiên bản | Đơn vị phát hành và tích hợp | Giữ chuỗi phiên bản, chỉ đổi tham chiếu bản hiện hành; không sinh phí mới khi không có căn cứ |
| CL-01 | Tài khoản dự kiến đóng còn công nợ/ngoại lệ chưa xử lý | Kiểm soát kết thúc | Phụ trách viện phí | Không đóng theo chính sách ca; ghi người theo dõi khoản còn mở |

Không phải mọi cảnh báo đều khóa toàn bộ việc cung cấp dịch vụ. Phạm vi chặn phải phù hợp rủi ro: chẳng hạn chặn tự động thu thêm hoặc hoàn tiền trên liên kết chưa rõ, trong khi việc phối hợp xử lý chuyên môn do người có thẩm quyền quyết định theo quy trình riêng.

Ngoại lệ có vòng đời riêng: **mới phát hiện → đã giao → đang xác minh → chờ phê duyệt/chờ giao dịch → đã sửa nguồn → đối soát lại → đóng**. “Chấp nhận ngoại lệ” phải kèm lý do, người duyệt và thời hạn xem lại; không đồng nghĩa số tiền đã biến mất.

## 6. Quyền truy cập và sửa sai không ghi đè

### 6.1. Tách trách nhiệm

| Vai trò | Được đọc phục vụ công việc | Được đề xuất/thực hiện trong phạm vi thẩm quyền | Không được tự làm |
|---|---|---|---|
| Tiếp nhận | Lịch, hồ sơ định danh cần thiết, lượt và cờ ngoại lệ | Đề nghị hủy lịch trùng; sửa liên kết lượt theo quy trình | Sửa số tiền đã thu, tự gộp hồ sơ khi chưa đủ quyền |
| Quản trị định danh | Dữ liệu xác minh tối thiểu, các mã hồ sơ liên quan | Xác minh, lập/duyệt ánh xạ theo phân quyền | Xóa nguồn gốc chứng từ hoặc hợp nhất nghĩa vụ tài chính chỉ vì gộp hồ sơ |
| Đơn vị thực hiện/phát hành | Chỉ định thuộc phạm vi và thông tin cần thiết | Xác nhận thực hiện, hủy đúng quyền, phát hành bản sửa có lưu vết | Tự hoàn tiền hoặc sửa biểu phí ngoài thẩm quyền |
| Viện phí/bảo hiểm | Dòng phí, liên kết, quyết định phân bổ cần thiết | Lập điều chỉnh và phân bổ theo căn cứ | Tự đổi kết quả hoặc coi phần bảo hiểm dự kiến là đã nhận |
| Thu ngân | Nghĩa vụ, giao dịch, thông tin người nhận cần thiết | Thu/hoàn sau phê duyệt theo quy trình | Tự giảm phí hoặc tự duyệt khoản hoàn của chính mình nếu quy tắc yêu cầu tách người |
| Kiểm soát đối soát | Bảng đối soát và chứng cứ tối thiểu | Giao ngoại lệ, xác nhận kiểm tra lại | Sửa trực tiếp dữ liệu gốc để đạt “khớp” |

Bảng đối soát viện phí không cần sao chép nội dung kết quả chuyên môn. Có thể chỉ dùng mã, phiên bản, trạng thái, người phát hành và liên kết. Các lần xem, xuất báo cáo, sửa liên kết, điều chỉnh phí và hoàn tiền phải được ghi nhận theo phân quyền.

### 6.2. Hồ sơ sửa sai tối thiểu

Một yêu cầu sửa cần có:

- Đối tượng và phiên bản trước sửa; giá trị trước/sau.
- Lý do, chứng cứ và phạm vi ảnh hưởng: lượt, tài khoản, dòng phí, bên chịu, kết quả hoặc chứng từ liên quan.
- Người đề nghị, người có quyền phê duyệt, thời điểm phê duyệt và người thực hiện.
- Thời điểm có hiệu lực nghiệp vụ và thời điểm ghi nhận sửa.
- Liên kết từ bút toán điều chỉnh đến dòng gốc; từ bản kết quả sửa đến bản trước; từ mã định danh chuẩn đến mã nguồn cũ.
- Kết quả chạy lại các quy tắc bị ảnh hưởng.

Sửa liên kết không đồng nghĩa sửa tất cả bản ghi lịch sử thành cùng một giá trị. Hệ thống có thể lưu bản gốc bất biến và sự kiện sửa, đồng thời dựng góc nhìn hiện hành. Chứng từ đã phát hành cần quy trình điều chỉnh thích hợp; không sửa âm thầm nội dung chứng từ cũ.

```mermaid
flowchart TD
    S[Chốt phạm vi và lấy dữ liệu có phiên bản] --> K[Kiểm tra hai chiều và theo từng bên chịu]
    K --> Q{Có lệch hoặc thiếu căn cứ?}
    Q -- Không --> B[Lưu bằng chứng khớp và khoản còn mở hợp lệ]
    Q -- Có --> N[Tạo ngoại lệ và giao người xử lý]
    N --> V[Xác minh ở nguồn có thẩm quyền]
    V --> D{Cần sửa?}
    D -- Có --> P[Phê duyệt sửa theo phạm vi quyền]
    P --> U[Thêm phiên bản hoặc điều chỉnh tham chiếu gốc]
    D -- Không --> J[Lưu căn cứ chấp nhận ngoại lệ và hạn xem lại]
    U --> R[Đối soát lại liên kết, phí, tiền và quyền]
    J --> R
    R --> C{Đủ điều kiện đóng ngoại lệ?}
    C -- Chưa --> N
    C -- Đủ --> B
```

## 7. Sản phẩm mẫu: đối soát đầu-cuối một khoản hủy đã thu và một bản kết quả sửa

### 7.1. Dữ kiện và giả định

Cơ sở giả lập CS-12 chạy đợt đối soát DS-120, mốc nghiệp vụ 17:00 ngày D, múi giờ UTC+07:00. Tất cả sự kiện dùng để tính tiền trong ca đã tới các nguồn trước mốc chốt; không có chênh do dữ liệu đến muộn. Các mã dưới đây hoàn toàn hư cấu.

- HS-120A và HS-120B đang bị nghi là hai hồ sơ của cùng một người. Trước quyết định xác minh, chưa được xem là một hồ sơ chuẩn.
- LH-120A và LH-120B được đặt trùng cùng khung giờ 09:00, cùng nguồn lực giả lập. Tiếp nhận nhầm tạo LK-120A và LK-120B.
- Thực tế vận hành đã được xác minh: chỉ LK-120A có hoạt động phục vụ. LK-120B là lượt nhập nhầm, không có lần thực hiện thực tế.
- TK-120 được mở cho LK-120A. Dòng phí C đang nằm trong TK-120 nhưng chỉ định C tham chiếu LK-120B, tạo lỗi liên kết.
- Ba chỉ định A, B, C là mã dịch vụ trừu tượng. A và B đã được xác nhận thực hiện, C bị hủy trước thực hiện.
- Chính sách giả lập yêu cầu hủy toàn bộ phí C, không có phí hủy. Khoản thu cho C được hoàn toàn bộ, không giữ làm ứng trước.
- Bên bảo hiểm giả lập BH-120 đã chấp thuận nghĩa vụ 700.000 đồng cho A và B bằng quyết định QDBH-120. Đây không phải tỷ lệ hay quy định BHYT ngoài thực tế.
- Không có giảm giá, thuế, chi phí cổng thanh toán, nợ chuyển kỳ, tiền không xác định hoặc khoản phải trả nhà cung cấp.

### 7.2. Bảng liên kết và trạng thái trước xử lý

| Đối tượng | Nguồn | Liên kết đang quan sát | Trạng thái tại mốc chốt | Ngoại lệ |
|---|---|---|---|---|
| LH-120A | Đặt lịch | HS-120A → LK-120A | Đã tiếp nhận | Không |
| LH-120B | Đặt lịch | HS-120B → LK-120B | Vẫn xác nhận | Lịch trùng cần xác minh và hủy đúng quyền |
| LK-120A | Tiếp nhận | HS-120A, TK-120 | Kết thúc hoạt động | Không được suy ra tài khoản hết nợ |
| LK-120B | Tiếp nhận | HS-120B | Đã đến, do nhập nhầm | Cần quyết định ghi nhận nhập nhầm, không đếm là lượt phục vụ |
| CD-120A | Quản lý chỉ định | LK-120A → TH-120A | Hoàn tất | Không |
| CD-120B | Quản lý chỉ định | LK-120A → TH-120B → KQ-120B v2 | Hoàn tất | Có bản kết quả sửa, cần tránh thu lại |
| CD-120C | Quản lý chỉ định | LK-120B; dòng phí lại ghi LK-120A/TK-120 | Đã hủy trước thực hiện | LK-01 và ST-01 |
| KQ-120B v1/v2 | Đơn vị phát hành | Cùng CD-120B và TH-120B | v1 đã được thay thế; v2 hiện hành | Hai phiên bản, chỉ một lần thực hiện |
| TK-120 | Viện phí | LK-120A; phí A/B/C | Đang đối soát | Có tiền dư tiềm năng và phải thu bảo hiểm |

Bản v2 sửa lỗi trình bày hành chính trong bản phát hành, không có hoạt động dịch vụ mới. Lưu v1 và v2 với quan hệ thay thế; người dùng phù hợp nhận biết bản hiện hành. Không xét nội dung kết luận chuyên môn. DiagnosticReport trong FHIR R4 cũng phân biệt thông tin bản báo cáo và liên kết đến yêu cầu, kết quả thành phần; bài này chỉ dùng ý nghĩa truy vết đó. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

### 7.3. Sổ phí và sổ tiền tại thời điểm phát hiện

Mỗi chỉ định trong ca có đúng một lần tính phí gốc. Với A/B đã thực hiện, tiền được phân bổ theo QDBH-120. Với C, số đã thu là của người bệnh.

| Dòng phí | Chỉ định | Phí gốc đã ghi | Người bệnh chịu trước hủy | BH-120 chịu | Tiền NB đã thu | Tiền BH đã nhận |
|---|---|---:|---:|---:|---:|---:|
| PG-120A | CD-120A | 600.000 | 200.000 | 400.000 | 200.000 | 200.000 |
| PG-120B | CD-120B | 400.000 | 100.000 | 300.000 | 100.000 | 0 |
| PG-120C | CD-120C | 300.000 | 300.000 | 0 | 300.000 | 0 |
| **Tổng đang ghi nhận** | | **1.300.000** | **600.000** | **700.000** | **600.000** | **200.000** |

Các khoản thu đều đã xác nhận thành công và đã phân bổ như bảng. Có thể truy về phiếu THU-NB-120 trị giá 600.000 và THU-BH-120 trị giá 200.000, cùng tham chiếu nguồn thanh toán.

Ngoài ra, tích hợp nhận lại thông báo phát hành KQ-120B v2 và tạo đề xuất phí **DRAFT-120B = 400.000**. Đề xuất chưa được ghi vào sổ phí, chưa thu thêm và **không nằm trong tổng 1.300.000**. Quy tắc FI-01/RS-01 phải giữ đề xuất lại để xác minh, không cho ghi thêm chỉ vì có phiên bản kết quả mới.

Tại đây, phép cộng giữa phí và phân bổ vẫn khớp: 1.300.000 = 600.000 + 700.000. Nhưng dữ liệu **chưa đúng nghiệp vụ** vì C đã hủy. Một tổng khớp không thay thế được kiểm tra sự kiện nguồn.

### 7.4. Trình tự xử lý có thẩm quyền

1. **Xác minh định danh:** Quản trị hồ sơ kiểm tra dữ kiện giả lập, ban hành quyết định QD-HS-120 xác nhận HS-120B là hồ sơ trùng của HS-120A. Tạo ánh xạ có hiệu lực; vẫn giữ mã hồ sơ nguồn và dấu vết cũ. Không dùng kết quả nghi trùng để tự chuyển tiền trước khi quyết định có hiệu lực.
2. **Xử lý lịch/lượt trùng:** Tiếp nhận, sau phê duyệt theo phân quyền, hủy LH-120B với lý do trùng đã xác minh. LK-120B được ghi nhận “nhập nhầm” kèm lịch sử; không đổi thành “đã phục vụ” để tránh cảnh báo và không xóa lượt.
3. **Sửa liên kết C:** Người có quyền quản lý chỉ định phê duyệt sự kiện S-LK-120C đưa liên kết hiện hành của CD-120C từ LK-120B sang LK-120A, dựa trên hồ sơ tiếp nhận đã xác minh. Giữ phiên bản cũ. TK-120 và chứng từ thu không bị viết lại; trong ca này không có chuyển tiền giữa tài khoản.
4. **Xác nhận hủy C:** Đơn vị thực hiện xác nhận C chưa thực hiện và quyết định hủy hợp lệ. Viện phí lập DC-120C = -300.000 tham chiếu PG-120C; phần nghĩa vụ NB của C giảm từ 300.000 về 0. Không xóa PG-120C.
5. **Ghi nhận nghĩa vụ hoàn:** Khoản NB đã nộp cho C trở thành dư 300.000. Theo chính sách của ca và phê duyệt hoàn QD-HOAN-120, ghi khoản phải trả hoàn 300.000 cho đúng người có quyền nhận. Không lấy số này bù cho nợ BH-120.
6. **Chặn phí theo phiên bản kết quả:** DRAFT-120B bị từ chối ghi phí với lý do không có lần thực hiện mới. Giữ nhật ký đề xuất và quyết định. PG-120B vẫn là 400.000; không cần bút toán đảo cho một đề xuất chưa từng được ghi.
7. **Hoàn tiền:** Thu ngân thực hiện HOAN-120 = 300.000 theo phê duyệt. Chỉ khi nguồn thanh toán xác nhận thành công mới giảm tiền thuần và tất toán khoản phải trả hoàn.
8. **Đối soát lại:** Kiểm tra định danh, liên kết, số lượt phục vụ, chuỗi phiên bản kết quả, phí, nghĩa vụ từng bên và tiền. Giao bộ phận bảo hiểm theo dõi 500.000 còn phải thu. Tài khoản chuyển sang “chờ thu BH”, không được công bố “đã thanh toán đủ”.

Nếu hoàn thất bại ở bước 7, bước 8 vẫn phải thể hiện phải trả hoàn 300.000. Một lệnh hoàn hoặc một mã yêu cầu hoàn chưa phải bằng chứng tiền đã được trả.

### 7.5. Sổ phí sau điều chỉnh

| Sự kiện | Tham chiếu nguồn | Khoản tăng/giảm | Phần NB | Phần BH-120 | Ý nghĩa |
|---|---|---:|---:|---:|---|
| PG-120A | CD-120A, TH-120A | +600.000 | +200.000 | +400.000 | Dịch vụ hợp lệ |
| PG-120B | CD-120B, TH-120B | +400.000 | +100.000 | +300.000 | Dịch vụ hợp lệ, không nhân theo phiên bản kết quả |
| PG-120C | CD-120C | +300.000 | +300.000 | 0 | Dòng gốc còn nguyên lịch sử |
| DC-120C | PG-120C, quyết định hủy | -300.000 | -300.000 | 0 | Đảo toàn bộ phí C |
| **Phí ròng/nghĩa vụ hiện hành** | | **1.000.000** | **300.000** | **700.000** | Tổng trách nhiệm bằng phí ròng |

Số lượng dòng sổ phí là bốn, nhưng chỉ có hai dịch vụ có phí ròng dương và ba chỉ định lịch sử. Đếm dòng sổ phí thành số dịch vụ hoặc số lượt đều sai.

### 7.6. Bảng đối soát tiền theo bên chịu

**Sau điều chỉnh phí, trước khi hoàn được xác nhận:**

| Bên | Nghĩa vụ hiện hành | Đã thu | Đã hoàn | Tiền thuần | Phải thu | Phải trả hoàn đã được duyệt |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 300.000 | 600.000 | 0 | 600.000 | 0 | 300.000 |
| BH-120 | 700.000 | 200.000 | 0 | 200.000 | 500.000 | 0 |
| **Tổng** | **1.000.000** | **800.000** | **0** | **800.000** | **500.000** | **300.000** |

Đối chiếu: **1.000.000 = 800.000 + 500.000 - 300.000**.

**Sau khi HOAN-120 được xác nhận thành công:**

| Bên | Nghĩa vụ hiện hành | Đã thu | Đã hoàn | Tiền thuần | Phải thu | Phải trả hoàn còn lại |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 300.000 | 600.000 | 300.000 | 300.000 | 0 | 0 |
| BH-120 | 700.000 | 200.000 | 0 | 200.000 | 500.000 | 0 |
| **Tổng** | **1.000.000** | **800.000** | **300.000** | **500.000** | **500.000** | **0** |

Đối chiếu: **1.000.000 = 500.000 + 500.000 - 0**.

Phải thu 500.000 gồm 200.000 còn lại của A và 300.000 của B. Người bệnh không còn phải nộp thêm theo giả định đã chấp thuận. Phí ròng vẫn là 1.000.000 sau hoàn vì hoàn tiền thay đổi dòng tiền, không phải phát sinh lần giảm phí thứ hai.

### 7.7. Bảng kết luận sau xử lý

| Phạm vi | Trạng thái/kết quả hiện hành | Nguồn và bằng chứng | Điều còn mở |
|---|---|---|---|
| Định danh | HS-120B ánh xạ về HS-120A | QD-HS-120, mã nguồn và lịch sử giữ lại | Không tự gộp thêm hồ sơ khác |
| Lịch/lượt trùng | LH-120B hủy, LK-120B nhập nhầm | Quyết định tiếp nhận, không có lần thực hiện ở LK-120B | Không tính LK-120B là lượt phục vụ |
| CD-120C | Liên kết hiện hành LK-120A, đã hủy | S-LK-120C và xác nhận chưa thực hiện | Bản liên kết cũ vẫn truy vết được |
| Phí C | Ròng 0 | PG-120C + DC-120C | Không xóa dòng gốc |
| Kết quả B | v2 hiện hành, v1 được giữ | Chuỗi phiên bản và quyết định phát hành | Không có phí mới cho v2 |
| Hoàn tiền C | Hoàn thành sau xác nhận | QD-HOAN-120, HOAN-120, tham chiếu thanh toán | Nếu chưa xác nhận thì vẫn mở RF-01 |
| LK-120A | Kết thúc hoạt động | Hệ thống tiếp nhận | Độc lập trạng thái thu tiền |
| TK-120 | Chờ thu BH | Sổ phí, phân bổ và sổ tiền đã đối chiếu | Phải thu BH-120 500.000, có người theo dõi |

Ngoại lệ sửa liên kết và hoàn tiền có thể đóng khi đã đủ bằng chứng. Khoản phải thu bảo hiểm vẫn mở theo vòng đời công nợ. Không cần để toàn bộ đợt đối soát ở trạng thái “thất bại” chỉ vì còn khoản phải thu hợp lệ; phải báo rõ **đã khớp dữ liệu nhưng chưa tất toán tài chính**.

### 7.8. Vì sao chọn bộ sản phẩm này?

Sản phẩm bàn giao của DS-120 gồm bảng liên kết trước/sau xử lý, sổ phí có điều chỉnh, hai bảng tiền theo trạng thái hoàn, danh sách quyết định có người chịu trách nhiệm và bộ tiêu chí nghiệm thu ở mục 8. Bốn quyết định thiết kế cần kiểm chứng là:

1. **Tách phí, nghĩa vụ và tiền theo bên:** trước hoàn, chênh lệch tổng 200.000 che mất 300.000 phải trả NB và 500.000 phải thu BH. Bảng từng bên giữ đúng chủ thể có quyền nhận hoặc nghĩa vụ trả; không bù chéo để báo đã khớp.
2. **Giữ nguồn bất biến, dựng góc nhìn hiện hành:** QD-HS-120 và S-LK-120C cho phép nhìn đúng liên kết sau sửa nhưng vẫn truy được mã hồ sơ và liên kết trước sửa. DC-120C tham chiếu PG-120C giúp giải thích khoản thu ban đầu, thay vì xóa mất dấu vết.
3. **Kiểm soát theo sự kiện gốc, không theo số phiên bản kết quả:** KQ-120B v2 cùng CD-120B/TH-120B không tạo lần cung cấp mới. Vì DRAFT-120B chưa ghi sổ, sản phẩm đúng là quyết định từ chối đề xuất có nhật ký, không phải một dòng giảm phí mới.
4. **Đóng ngoại lệ theo bằng chứng, không theo trạng thái lượt:** HOAN-120 phải được nguồn thanh toán xác nhận mới đóng RF-01. LK-120A kết thúc và dữ liệu đã khớp vẫn cho phép công nợ BH-120 500.000 được theo dõi riêng; tài khoản không bị báo đã thu đủ.

**Nhánh biên độc lập:** Nếu HOAN-120 thất bại, dùng bảng trước hoàn ở mục 7.6, không cộng thêm một khoản hoàn thất bại vào tiền đã chi. Nếu nhận lại chính sự kiện DC-120C, không ghi thêm -300.000; nếu nhận lại xác nhận HOAN-120 đã xử lý, không giảm tiền thuần lần hai. Mỗi nhánh kiểm thử bắt đầu từ bản dữ liệu phù hợp đã nêu, không cộng dồn các lần chạy thử vào DS-120.

## 8. Điều kiện nghiệm thu quy trình

Các tình huống dưới đây là tiêu chí kiểm thử nghiệp vụ cho mô hình giả lập, không phải quy tắc pháp lý chung.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| Chạy đối soát khi HS-120A/B mới chỉ nghi trùng | ID-01 xuất hiện; không tự gộp số liệu theo họ tên |
| Có quyết định ánh xạ được duyệt | Góc nhìn hiện hành nối đúng người; chứng từ và mã nguồn cũ vẫn truy được |
| Chỉ định C đã hủy nhưng phí gốc chưa đảo | ST-01 vẫn mở dù tổng phân bổ bằng tổng phí |
| Sửa liên kết C được đề xuất bởi người không đủ quyền | Không thực hiện thay đổi; ghi nhận từ chối và giao đúng người |
| Ghi DC-120C một lần | Phí ròng về 1.000.000; nghĩa vụ NB về 300.000 |
| Gửi lại cùng sự kiện DC-120C | Không ghi thêm lần -300.000; có dấu vết nhận lại sự kiện |
| Nhận lại thông báo KQ-120B v2 | Không phát sinh thêm phí; vẫn giữ đúng bản hiện hành và bản trước |
| Hoàn tiền đang chờ hoặc bị lỗi | Tiền thuần còn 800.000; phải trả hoàn còn 300.000; RF-01 chưa đóng |
| Hoàn được xác nhận | Tiền thuần về 500.000; phải trả hoàn về 0; phí ròng không đổi |
| LK-120A đã kết thúc | Không tự chuyển TK-120 thành đã thu đủ; còn phải thu BH 500.000 |
| Có phí không có chỉ định phù hợp hoặc nguồn thu được phép khác | Bản ghi vẫn xuất hiện trong báo cáo ngoại lệ, không bị mất bởi phép nối |
| Xuất báo cáo cho thu ngân | Không kèm nội dung kết quả chuyên môn vượt nhu cầu xử lý tiền |

Bộ bằng chứng nghiệm thu gồm ảnh chụp dữ liệu có phiên bản hoặc bản trích xuất kiểm soát được, danh sách ngoại lệ, quyết định sửa, sự kiện điều chỉnh và kết quả chạy lại. Không chỉ chụp màn hình tổng “chênh lệch = 0”.

## Lỗi thường gặp và cách sửa

### 1. Dùng một trạng thái “hoàn tất” cho mọi thứ

**Biểu hiện sai:** Khi LK-120A kết thúc, tự đổi tài khoản và mọi giao dịch hoàn tiền sang trạng thái “hoàn tất”.

**Hậu quả:** Lượt đã kết thúc làm hệ thống tự đánh dấu tài khoản đã thu đủ, hoặc khoản hoàn mới gửi đi đã bị coi là xong.

**Cách tránh:** Tách trạng thái lượt, chỉ định, thực hiện, kết quả, tài khoản, công nợ và giao dịch tiền. Công bố rõ điều kiện kết thúc của từng vòng đời.

### 2. Lấy tổng tiền để suy ngược bên chịu

**Biểu hiện sai:** Chỉ lấy phí ròng trừ tổng tiền đã nhận, không giữ phân bổ theo NB và BH.

**Hậu quả:** Nhìn 800.000 đã nhận so với 1.000.000 phí ròng và chỉ báo “còn thu 200.000”, bỏ qua 300.000 phải hoàn cho NB và 500.000 phải thu BH.

**Cách tránh:** Tính theo từng bên và từng phân bổ trước. Trong ca, chênh lệch ròng 200.000 không thể thay thế hai nghĩa vụ đối ứng khác chủ thể.

### 3. Xóa dòng phí khi hủy dịch vụ

**Biểu hiện sai:** Xóa PG-120C hoặc sửa trực tiếp 300.000 thành 0 để làm phí khớp trạng thái hủy.

**Hậu quả:** Không giải thích được vì sao đã thu 300.000, mất tham chiếu chứng từ và khó ngăn xử lý hoàn hai lần.

**Cách tránh:** Giữ phí gốc, thêm điều chỉnh tham chiếu, quản lý riêng đề nghị hoàn và giao dịch hoàn được xác nhận.

### 4. Gộp hồ sơ là gộp luôn tài khoản

**Biểu hiện sai:** Dùng quyết định hợp nhất định danh làm lệnh tự động dồn công nợ và tiền giữa các tài khoản.

**Hậu quả:** Tiền ứng trước của tài khoản này có thể bị dùng cho nghĩa vụ của tài khoản khác mà không có căn cứ.

**Cách tránh:** Gộp định danh và chuyển nghĩa vụ/tiền là các quyết định khác nhau. Nếu thực sự cần chuyển tài khoản, phải có sự kiện chuyển có duyệt, số đi/số đến và đối soát cả hai phía.

### 5. Nối dữ liệu nhiều-nhiều rồi cộng tiền

**Biểu hiện sai:** Cộng cột tiền ngay sau khi ghép phí với mọi phiên bản kết quả và mọi phiếu thu.

**Hậu quả:** Hai phiên bản kết quả và hai khoản thu làm một dòng phí xuất hiện bốn lần.

**Cách tránh:** Giữ toàn bộ lịch sử ở lớp truy vết, chọn đúng góc nhìn phiên bản phục vụ kiểm tra, tổng hợp phí và tiền độc lập rồi nối bằng khóa đúng hạt dữ liệu. Kiểm tra số dòng và tổng kiểm soát trước/sau phép nối.

### 6. Tự “chữa” báo cáo thay dữ liệu nguồn

**Biểu hiện sai:** Nhân viên đối soát tự sửa mã lượt hoặc tổng tiền trên bản trích xuất nhưng không tạo yêu cầu sửa nguồn.

**Hậu quả:** Báo cáo hôm nay khớp nhưng lần chạy sau lại lệch; nguồn chỉ định vẫn sai lượt, nhân viên khác vẫn thu nhầm.

**Cách tránh:** Báo cáo chỉ ghi nhận ngoại lệ và quyết định. Sửa ở nguồn có thẩm quyền bằng phiên bản/sự kiện có lưu vết, sau đó lấy lại dữ liệu và chạy lại quy tắc bị ảnh hưởng.

## Bài thực hành

Các bài tập là nhánh độc lập, không cộng số của bài này vào bài khác hoặc vào ca DS-120.

### Bài tập 1: Trả lại tiền chưa thành công

Một tài khoản có phí gốc 900.000, một điều chỉnh hợp lệ -200.000. Nghĩa vụ hiện hành: NB 250.000, BH giả lập 450.000. Tiền đã xác nhận: NB 450.000, BH 100.000. NB được duyệt hoàn 200.000 nhưng giao dịch hoàn đang chờ; không có khoản tiền khác.

Yêu cầu:

1. Tính phí ròng, tiền thuần, phải thu từng bên và phải trả hoàn.
2. Tính lại sau khi hoàn được xác nhận thành công.
3. Nêu trạng thái nào không được chuyển sang hoàn tất khi mới có mã đề nghị hoàn.

### Bài tập 2: Bản sửa kết quả và phí trùng

Một chỉ định có một lần thực hiện, phí hợp lệ 450.000. Có kết quả v1 rồi v2 sửa thông tin hành chính, không có lần thực hiện mới. Do tích hợp, hai dòng +450.000 cho cùng sự kiện gốc đều đã được ghi vào sổ phí. Chưa thu tiền; toàn bộ nghĩa vụ thuộc NB.

Yêu cầu:

1. Xác định phí đang ghi sai và phí ròng đúng.
2. Đề xuất sửa không xóa dòng gốc; phân biệt với DRAFT-120B trong ca chính.
3. Nêu ít nhất ba bằng chứng để quyết định đây là trùng phí chứ không phải hai dịch vụ hợp lệ.

### Bài tập 3: Hai lượt và hai hồ sơ

HS-X và HS-Y có cùng họ tên, cùng ngày sinh nhưng chưa được xác minh là cùng người. Một chỉ định thuộc lượt của HS-X, dòng phí lại nằm trên tài khoản của HS-Y. Người dùng yêu cầu nhân viên đối soát “đổi mã hồ sơ ngay cho khớp”.

Yêu cầu:

1. Chỉ ra điều chưa đủ căn cứ và phạm vi cần tạm dừng tự động xử lý.
2. Xác định vai trò cần tham gia, dữ liệu đối soát tối thiểu và đường phê duyệt.
3. Nêu cách giữ lịch sử nếu sau xác minh phát hiện dòng phí đã liên kết sai thật.

### Bài tập 4: Thiết kế báo cáo có phiên bản và không nhân tiền

Đây là tài khoản TK-Z độc lập với ba bài trước và DS-120. Lượt LK-Z đã kết thúc, chỉ định CD-Z có đúng một lần thực hiện TH-Z và dòng phí PG-Z = 480.000. Quyết định QD-Z đã chấp thuận NB chịu 180.000, bảo hiểm giả lập chịu 300.000. Hai phiếu thu đã xác nhận và được phân bổ: NB 180.000 và bảo hiểm 100.000. Không có điều chỉnh, khoản hoàn, tiền dư hoặc khoản ngoài phạm vi.

Kết quả KQ-Z v1 được phát hành 16:00 ngày D. Bản v2 chỉ sửa thông tin hành chính, có hiệu lực 16:50 cùng ngày nhưng hệ thống báo cáo nhận lúc 17:06; không có lần thực hiện mới. Đợt DZ v1 chốt nghiệp vụ 17:00 UTC+07:00, lấy dữ liệu lúc 17:00 nên chỉ thấy v1. Đợt chạy lại DZ v2 giữ mốc nghiệp vụ 17:00, lấy dữ liệu lúc 17:10 nên thấy cả hai phiên bản. Phí và hai phiếu thu đã có ở cả hai lần trích xuất. Mọi thời điểm trong đề dùng UTC+07:00.

Yêu cầu:

1. Thiết kế các bảng đầu ra ở đúng hạt dữ liệu; nêu tối thiểu sáu trường giúp truy vết từ báo cáo tới nguồn và người xử lý.
2. Tính phí ròng, tiền thuần và phải thu theo bên ở DZ v2. Nếu ghép một dòng phí với hai phiên bản kết quả và hai phiếu thu rồi cộng cột phí, báo cáo sai thành bao nhiêu? Nêu cách kiểm soát.
3. Viết bốn tiêu chí Given–When–Then kiểm tra: dữ liệu đến muộn; bản sửa không tăng phí; công nợ khi lượt đã kết thúc; xuất báo cáo đúng quyền. Nêu cách giữ cả DZ v1/v2 mà không ghi đè kết luận cũ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Phí ròng = 900.000 - 200.000 = 700.000, bằng 250.000 + 450.000 nghĩa vụ. Trước hoàn: tiền thuần = 450.000 + 100.000 = 550.000; phải thu NB = 0, BH = 350.000; phải trả hoàn NB = 200.000. Đối chiếu: 700.000 = 550.000 + 350.000 - 200.000. Sau hoàn thành công: tiền NB thuần = 250.000, tổng tiền thuần = 350.000; phải thu BH vẫn 350.000; phải trả hoàn = 0. Không đóng ngoại lệ hoàn khi giao dịch chỉ đang chờ; tài khoản cũng chưa thanh toán đủ vì còn công nợ BH.

**Bài 2:** Sổ đang ghi 900.000 trong khi phí ròng đúng là 450.000. Người có quyền viện phí lập điều chỉnh -450.000 tham chiếu dòng trùng và căn cứ phê duyệt; giữ cả hai dòng gốc và điều chỉnh. DRAFT-120B chưa ghi vào sổ nên chỉ cần chặn/từ chối đề xuất, không tạo khoản giảm không có phí gốc tương ứng. Bằng chứng cần có: cùng mã sự kiện tính phí gốc, cùng chỉ định/lần thực hiện, cùng dịch vụ/số lượng và xác nhận không có hoạt động mới; chuỗi v1/v2 chỉ là sửa bản phát hành. Không dùng riêng “cùng mã dịch vụ” để kết luận trùng.

**Bài 3:** Tên và ngày sinh trùng chưa chứng minh cùng người. Mở ngoại lệ định danh/liên kết; tạm dừng tự động thu thêm, hoàn hoặc chuyển tiền trên khoản đang tranh chấp, không tự quyết định dừng hoạt động chuyên môn. Quản trị định danh xác minh; tiếp nhận xác minh lượt; viện phí xác minh nguồn phí và tài khoản; các thay đổi phải do đúng người có quyền phê duyệt. Nếu phí sai tài khoản, giữ mã nguồn và bản ghi trước sửa, lập điều chỉnh/chuyển theo quy trình được duyệt, đối soát bên đi/bên đến và kiểm tra các chứng từ, khoản thu đã liên quan. Không coi quyết định gộp hồ sơ là tự động cho phép chuyển tiền.

**Bài 4:**

- Tách bảng liên kết một dòng cho CD-Z/TH-Z với bản kết quả hiện hành của từng lần trích xuất; bảng sổ phí một dòng PG-Z; bảng tiền hai dòng giao dịch đã xác nhận; bảng phân bổ theo bên; bảng tổng hợp theo TK-Z/bên chịu. Lịch sử KQ-Z v1/v2 nằm riêng để tra cứu, không bị xóa khi chọn bản hiện hành.
- Trường truy vết có thể gồm: mã đợt và phiên bản, mốc nghiệp vụ, thời điểm trích xuất, hệ thống nguồn, mã/phiên bản đối tượng, mã lượt, mã chỉ định/lần thực hiện, mã dòng phí hoặc phiếu thu, bên chịu, tham chiếu phân bổ, phiên bản quy tắc, người xử lý và bằng chứng kết luận. Trường nhạy cảm chỉ xuất khi vai trò thực sự cần.
- Phí ròng = 480.000 = 180.000 + 300.000. Tiền thuần = 280.000, gồm NB 180.000 và BH 100.000. Phải thu NB = 0, BH = 200.000, phải trả hoàn = 0; kiểm tra 480.000 = 280.000 + 200.000. Phép nối sai cho 1 × 2 × 2 = 4 dòng và tổng phí giả 1.920.000. Tổng hợp các sổ độc lập trước khi nối, so số dòng/khóa duy nhất và tổng kiểm soát 480.000 trước/sau. Không dùng loại bỏ các dòng có cùng số tiền để sửa lỗi vì có thể xóa nhầm hai khoản hợp lệ.
- **AC1:** Given DZ v1 đã lưu và v2 đến lúc 17:06, When chạy DZ v2 với cùng mốc 17:00 và lấy nguồn 17:10, Then v2 là bản hiện hành do hiệu lực 16:50; vẫn giữ DZ v1 cùng dữ kiện nó từng thấy và lý do chạy lại, không gọi v1 là đã thấy v2.
- **AC2:** Given v1/v2 cùng CD-Z/TH-Z và chỉ một sự kiện tính phí, When chọn v2 để hiển thị, Then chỉ PG-Z 480.000 được tính; không phát sinh dòng phí mới vì phiên bản.
- **AC3:** Given LK-Z đã kết thúc và BH còn thiếu 200.000 theo QD-Z, When kết luận đối soát, Then ghi dữ liệu khớp, còn phải thu BH 200.000 và người theo dõi; không đổi thành đã thu đủ.
- **AC4:** Given người dùng chỉ có vai trò thu ngân, When xuất bảng TK-Z, Then chỉ nhận mã, trạng thái và trường tài chính cần thiết; nội dung kết quả chuyên môn bị loại, lần xuất có dấu vết. Yêu cầu sửa nguồn vượt quyền bị từ chối và chuyển đúng người, không cho sửa trực tiếp báo cáo.

</details>

## Câu hỏi tự kiểm tra

1. Có thể lấy trạng thái “lịch đã hoàn tất” làm bằng chứng một tài khoản đã hết nợ không? Cần phân biệt những đối tượng nào?
2. Vì sao phí ròng bằng tổng phân bổ trách nhiệm vẫn chưa đủ kết luận dữ liệu đúng nghiệp vụ?
3. Nếu người nộp tiền khác người bệnh, báo cáo cần giữ quan hệ gì trước khi xử lý tiền dư hoặc hoàn?
4. Vì sao phải kiểm tra từ phía dòng phí không tìm được chỉ định, thay vì chỉ liệt kê chỉ định chưa có phí?
5. Một chỉ định đã hủy, phí đã đảo về 0 và lệnh hoàn đã được tạo. Điều kiện nào còn thiếu để đóng ngoại lệ hoàn tiền?
6. Đẳng thức “phí ròng = tiền thuần + phải thu - phải trả hoàn” có dùng nguyên dạng khi tài khoản chứa tiền ứng trước của phạm vi khác không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Lịch phản ánh bố trí thời gian; lượt phản ánh hoạt động tiếp nhận/phục vụ; tài khoản tập hợp nghĩa vụ tài chính, còn giao dịch tiền chứng minh thu/hoàn. Một lịch hoàn tất hoặc lượt kết thúc không chứng minh bên chịu đã trả đủ.
2. Tổng phân bổ chỉ kiểm tra sự cân bằng giữa các con số. Phí có thể vẫn tính cho chỉ định bị hủy hoặc sai lượt; cần xác minh sự kiện nguồn, liên kết và chính sách tính phí trước khi chấp nhận tổng khớp.
3. Giữ người nộp, người bệnh, tài khoản/nghĩa vụ được thanh toán, phân bổ khoản thu và căn cứ xác định người có quyền nhận hoàn. Không tự trả cho người mang cùng mã hồ sơ vì quyền nhận tiền không suy ra chỉ từ hồ sơ bệnh nhân.
4. Nếu báo cáo chỉ bắt đầu từ chỉ định hợp lệ, một dòng phí mồ côi có thể biến mất khi nối dữ liệu. Kiểm tra hai chiều giúp phát hiện nghĩa vụ chưa có nguồn và giao đúng bộ phận xác minh, không tự xóa khoản phí.
5. Còn thiếu xác nhận hoàn thành công từ nguồn thanh toán, đối chiếu đúng mã giao dịch/số tiền/người nhận và kết quả chạy lại. Một lệnh được tạo mới chứng minh đã yêu cầu; nếu đang chờ hoặc thất bại, tiền thuần chưa giảm và nghĩa vụ hoàn vẫn mở.
6. **Không.** Công thức trong bài giả định không có ứng trước hoặc tiền chưa phân bổ và mọi tiền dư đều có căn cứ phải hoàn. Khi có tiền thuộc phạm vi khác phải tách riêng và bổ sung thành phần đối soát thích hợp, nếu không sẽ báo sai chênh lệch hoặc hoàn nhầm tiền.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi, mốc nghiệp vụ, múi giờ, dữ liệu đến muộn và phiên bản nguồn đã rõ.
- [ ] Bảng báo cáo ghi rõ một dòng đại diện cho đối tượng/sự kiện nào.
- [ ] Đã kiểm tra cả khoản thiếu nguồn và đối tượng nghiệp vụ thiếu khoản phí hợp lệ.
- [ ] Định danh, lịch, lượt, chỉ định, lần thực hiện, kết quả và tài khoản không bị đồng nhất.
- [ ] Có nguồn chịu trách nhiệm cho trạng thái và liên kết bị nghi sai.
- [ ] Có kiểm tra điều kiện tính phí, số lượng, phiên bản giá, giảm/đảo và gửi lại sự kiện.
- [ ] Phí ròng bằng tổng nghĩa vụ từng bên trong đúng phạm vi.
- [ ] Tiền đang chờ không bị tính như tiền đã xác nhận.
- [ ] Phải thu và tiền dư/phải hoàn được tách theo bên, không bù trừ trái căn cứ.
- [ ] Hủy dịch vụ và sửa kết quả không xóa dòng gốc hoặc tạo nghĩa vụ mới không hợp lệ.
- [ ] Mọi sửa nguồn có quyền thực hiện, phê duyệt, lý do và lịch sử trước/sau.
- [ ] Đã chạy lại kiểm tra bị ảnh hưởng và lưu bằng chứng đóng ngoại lệ.
- [ ] Khoản công nợ còn mở có người theo dõi; “khớp dữ liệu” không bị báo nhầm là “đã tất toán”.

## Tổng kết

Đối soát tốt giữ được sự khác nhau giữa sự kiện phục vụ, nghĩa vụ thanh toán và dòng tiền. Khi phát hiện lệch, phải sửa đúng nguồn, đúng quyền, có lưu vết và kiểm tra lại cả chuỗi thay vì chỉ làm cho một con số tổng trở về 0.

## Tài liệu tham khảo

Các tài liệu sau là nguồn chuẩn tham khảo cho ranh giới và liên kết đối tượng. Quy tắc tính phí, hoàn tiền, phân quyền và số liệu trong bài là mô hình vận hành giả lập, không được suy ra thành yêu cầu bắt buộc của FHIR hoặc quy định viện phí Việt Nam.

- [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html), phần Boundaries and Relationships và liên kết account: phân biệt lịch hẹn với lượt và ngữ cảnh tài chính.
- [HL7 FHIR R4: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), phần Scope and Usage: yêu cầu dịch vụ và quan hệ với hoạt động/kết quả.
- [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html), phần Scope and Usage, Boundaries and Relationships: tài khoản tập hợp tài chính, bên chịu trách nhiệm và giới hạn của tài nguyên Account.
- [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html), phần Scope and Usage, Boundaries and Relationships: thông tin bản báo cáo và tham chiếu yêu cầu/kết quả thành phần.
