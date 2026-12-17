# Theo dõi lý do không thực hiện mà vẫn giữ bằng chứng yêu cầu ban đầu

> **Trọng tâm bài học:** Theo dõi phần không thực hiện bằng một chuỗi bằng chứng nối yêu cầu gốc, xác nhận tiến trình, lý do quản trị và quyết định có thẩm quyền theo từng phần số lượng. **Nguyên tắc cốt lõi:** Không ghi đè yêu cầu ban đầu, không biến thiếu xác nhận thành quyết định hủy và không suy ra giao dịch hoàn tiền từ nhãn trạng thái chỉ định.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt báo cáo chưa xác minh, đề nghị hủy, hủy có hiệu lực, tạm chờ và chưa xác nhận bằng điều kiện bằng chứng cụ thể.
- Thiết kế dữ liệu lưu nguồn, phiên bản, phạm vi và thẩm quyền của một quyết định mà vẫn truy vết được bản yêu cầu ban đầu.
- Kiểm chứng phân hoạch số lượng đã thực hiện, đã hủy và còn mở trên cùng phiên bản phạm vi.
- Phân công người theo dõi, hạn xem lại và xác nhận bàn giao cho từng ngoại lệ, kể cả thông điệp đến muộn hoặc gửi lại.
- Tính toán riêng phí được xác nhận, trách nhiệm từng bên, khoản phải thu, khoản duyệt hoàn và hoàn thực tế trong ca giả lập.

## 1. Phạm vi bài học

Trong chương **Chỉ định dịch vụ** của BUSINESS_DOMAIN_HEALTHCARE, một yêu cầu có thể đã được tiếp nhận nhưng không được thực hiện toàn bộ. Công việc vận hành cần trả lời được: ban đầu ai yêu cầu điều gì, yêu cầu đã được xác nhận đến đâu, phần nào đã làm, phần nào còn mở, vì sao một phần không tiếp tục và ai chịu trách nhiệm xử lý tiếp.

Bài học tập trung vào bằng chứng, trạng thái, số lượng và đối soát từ lịch, tiếp nhận, lượt, chỉ định đến kết quả và viện phí/bảo hiểm. Các kỹ thuật BA nền tảng thuộc BUSINESS_ANALYSIS không được trình bày lại; ở đây chúng được đặt vào tình huống vận hành cơ sở y tế.

> Mọi mã, vai trò, thời hạn và số tiền trong bài đều là giả lập để học nghiệp vụ. Bài không cung cấp căn cứ y khoa để quyết định không thực hiện dịch vụ, không hướng dẫn chẩn đoán hoặc điều trị. Nếu một đầu vào liên quan đến quyết định chuyên môn, hệ thống vận hành chỉ tiếp nhận trạng thái hoặc quyết định hợp lệ từ người có thẩm quyền theo quy trình của cơ sở, không tự suy diễn lý do hay đưa ra quyết định thay họ.

## 2. Vì sao một trường “không thực hiện” không đủ?

Giả sử màn hình hiển thị một dòng dịch vụ có giá trị `khong_thuc_hien = true`. Chỉ riêng giá trị này không cho biết:

- Có ai có quyền quyết định dừng yêu cầu hay mới có đề nghị từ quầy tiếp nhận?
- Đơn vị thực hiện đã xác nhận không còn phần việc đang tiến hành chưa?
- Đây là toàn bộ yêu cầu hay chỉ hai trong ba đơn vị?
- Yêu cầu bị trùng, đang chờ kiểm tra thông tin hành chính hay chỉ thiếu thông điệp xác nhận?
- Số tiền đã thu được giữ lại, chuyển sang khoản phải thu khác hay cần hoàn?
- Có một kết quả hoặc phiên bản kết quả đã phát hành gắn với phần đã làm hay không?

Nếu gom các tình huống này thành một trạng thái, hàng đợi có thể biến mất trước khi có quyết định hợp lệ; tiền có thể được hoàn hai lần; hoặc đơn vị thực hiện vẫn tiếp tục một phần công việc mà quầy thu đã xem là hủy.

Một hồ sơ theo dõi tốt cần ít nhất năm lớp thông tin độc lập:

| Lớp | Câu hỏi cần trả lời |
|---|---|
| Yêu cầu gốc | Nội dung nào đã được gửi, ai gửi, gửi lúc nào, ở phiên bản nào? |
| Xác nhận và thực hiện | Đầu vào đã được chấp nhận đến đâu, số lượng nào có bằng chứng đã thực hiện? |
| Ngoại lệ và quyết định | Điều gì đang ngăn tiến trình, quyết định nào có hiệu lực cho phần nào? |
| Theo dõi | Ai xử lý, chờ ai, đến thời điểm nào phải kiểm tra hoặc chuyển cấp? |
| Tài chính | Nghĩa vụ tính phí đã xác nhận, thu thực tế, giảm trừ, phải thu và hoàn thực tế là bao nhiêu? |

Các lớp liên kết bằng mã tham chiếu; không dùng một lớp làm bằng chứng thay thế toàn bộ các lớp còn lại.

## 3. Phân biệt hồ sơ, lịch, lượt, chỉ định và kết quả

| Đối tượng | Vai trò | Khi có vấn đề “không thực hiện” |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện chủ thể và các liên kết được phép sử dụng | Không xóa hồ sơ chỉ vì một chỉ định dừng; nếu nghi liên kết nhầm thì mở quy trình xác minh có quyền |
| Lịch hẹn | Giữ chỗ hoặc cam kết thời gian theo quy định nội bộ | Hủy lịch không mặc nhiên hủy chỉ định đã được tiếp nhận |
| Lượt | Ngữ cảnh một lần sử dụng dịch vụ tại cơ sở | Kết thúc lượt không tự chứng minh mọi chỉ định đã hoàn tất hoặc đã hủy |
| Chỉ định/yêu cầu dịch vụ | Bằng chứng về nội dung, người yêu cầu, phạm vi và số lượng | Bảo toàn bản được gửi; mọi điều chỉnh phải có nguồn và quan hệ phiên bản |
| Đơn vị công việc thực hiện | Theo dõi phần được phân công, được chấp nhận và đã thực hiện | Xác nhận từng phần để tránh áp trạng thái của một phần cho cả yêu cầu |
| Kết quả | Sản phẩm ghi nhận và phát hành theo quy trình tương ứng | Không xóa kết quả có thật để khớp một nhãn “không thực hiện”; nếu cần sửa, dùng quy trình phiên bản riêng |
| Khoản phí và giao dịch tiền | Theo dõi nghĩa vụ thanh toán, thu, giảm và hoàn | Được điều chỉnh theo căn cứ đã duyệt, không đồng nhất với việc thay trạng thái chỉ định |

Ví dụ, lịch không còn chỗ là thông tin điều phối. Nó có thể dẫn đến một phiếu chờ xử lý, không đủ để tự sinh quyết định hủy phần việc đã được tiếp nhận. Tương tự, không tìm thấy kết quả trên màn hình không chứng minh dịch vụ chưa được thực hiện: có thể thông điệp chưa tới hoặc người dùng chưa có quyền xem.

## 4. Tách các trạng thái dễ bị nhập nhằng

Không nhất thiết mọi hệ thống phải dùng đúng các nhãn dưới đây. Điều quan trọng là giữ được sự khác biệt về ý nghĩa, quyền và điều kiện kết thúc.

| Tình huống | Ý nghĩa vận hành | Cần lưu | Điều không được suy ra |
|---|---|---|---|
| Vướng mắc quản trị | Có trở ngại về tiếp nhận, dữ liệu, điều phối hoặc hồ sơ thanh toán cần xử lý | Nhóm vấn đề, đối tượng bị ảnh hưởng, người xử lý và nguồn | “Vướng” đồng nghĩa đã hủy hoặc không còn nghĩa vụ theo dõi |
| Yêu cầu hủy | Một chủ thể đề nghị dừng phần việc | Người đề nghị, thời điểm, phạm vi, nguồn và trạng thái thẩm tra | Người đề nghị luôn có quyền phê duyệt hủy |
| Đã hủy có hiệu lực | Phần việc được dừng bởi quyết định hợp lệ và các kiểm tra bắt buộc đã đạt | Quyết định, người có quyền, phần số lượng bị hủy, thời điểm có hiệu lực | Mọi phần đã làm cũng bị đảo ngược hoặc tiền đã hoàn |
| Tạm chờ | Phần việc vẫn còn mở nhưng đang dừng tiến trình theo quyết định có thời hạn theo dõi | Điều kiện tiếp tục, người chịu trách nhiệm, hạn xem lại, nguồn quyết định | Hết thời gian chờ là tự hủy hoặc tự thực hiện |
| Chưa xác nhận | Chưa có bằng chứng xác nhận cần thiết từ đúng đầu mối | Cần xác nhận gì, đã hỏi ai, hạn kiểm tra, lần kiểm tra gần nhất | Chưa có phản hồi nghĩa là bên nhận đã từ chối |
| Đã xác nhận không thực hiện phần còn lại | Một kết luận cuối cho phạm vi cụ thể theo mô hình nội bộ | Căn cứ, thẩm quyền, phạm vi và ảnh hưởng xuống dòng | Có thể bỏ qua việc chỉ rõ phần đã thực hiện hoặc nghĩa vụ tài chính |
| Đang đối soát mâu thuẫn | Nguồn quyết định và nguồn thực hiện chưa khớp | Những nguồn xung đột, phạm vi bị khóa quyết toán, chủ xử lý | Có thể chọn bản mới nhất theo thời gian đến mà không xác minh |

### 4.1. Lý do quản trị là phân loại, không phải quyền quyết định

Ví dụ về mã lý do quản trị giả lập:

- `ADM-DUP-CHECK`: nghi trùng yêu cầu, cần người có quyền đối chiếu.
- `ADM-SLOT-PENDING`: đang chờ điều phối khả năng phục vụ.
- `ADM-IDENTITY-CHECK`: cần xác minh liên kết định danh ở phạm vi được phép.
- `ADM-DOC-PENDING`: thiếu chứng từ hành chính theo quy trình mô phỏng.
- `ADM-ACK-MISSING`: chưa nhận được xác nhận từ hệ thống hoặc đầu mối có trách nhiệm.

Mã lý do có thể đi cùng trạng thái tạm chờ hoặc chưa xác nhận. Không thiết kế quy tắc “có mã ADM thì hủy”. Một yêu cầu nghi trùng vẫn có thể là hai yêu cầu độc lập hợp lệ; thiếu xác nhận điện tử vẫn có thể tồn tại phần việc đã thực hiện cần đối soát.

### 4.2. Phân biệt chưa biết lý do và không có lý do

Khi nhận một báo cáo “không làm”, nhân viên có thể biết nguồn báo cáo nhưng chưa biết lý do đã được xác nhận. Cách ghi phù hợp là:

- `reason_verification = pending`;
- nguồn: phiếu báo hoặc thông điệp đã nhận;
- người có trách nhiệm làm rõ;
- thời hạn kiểm tra;
- không gán thêm một lý do nghe có vẻ hợp lý.

Trạng thái “chờ làm rõ” phải xuất hiện trong hàng đợi. Không điền “khác” rồi kết thúc hồ sơ nếu vẫn chưa có quyết định đầu vào hợp lệ.

## 5. Bảo toàn yêu cầu ban đầu và nguồn gốc thay đổi

### 5.1. Tách bản gốc, góc nhìn hiện tại và lịch sử

Một thiết kế có thể sử dụng ba thành phần:

1. **Bản chụp yêu cầu được gửi:** nội dung đã nộp, định danh nguồn, người gửi, thời điểm, đơn vị và phiên bản. Bản nháp chưa nộp cần được phân biệt rõ.
2. **Góc nhìn hiện tại:** trạng thái, số lượng còn mở, người phụ trách, quyết định có hiệu lực gần nhất. Đây là dữ liệu tổng hợp để vận hành.
3. **Nhật ký sự kiện và phiên bản:** những gì đã xảy ra, ai thực hiện, nguồn nào và mối liên kết giữa các lần sửa.

“Giữ bằng chứng” không có nghĩa mọi người được đọc toàn bộ nội dung, hoặc dữ liệu được giữ vô thời hạn. Quyền truy cập, thời hạn lưu, biện pháp bảo vệ và xử lý khi hết hạn phải tuân theo chính sách hợp lệ của cơ sở. Giao diện hàng đợi chỉ cần hiển thị thông tin tối thiểu để xử lý.

### 5.2. Dữ liệu tối thiểu của một quyết định

| Nhóm | Dữ liệu cần có trong mô hình giả lập |
|---|---|
| Nhận diện | Mã quyết định, mã yêu cầu, phiên bản yêu cầu được xét |
| Phạm vi | Dòng dịch vụ, đơn vị tính, số lượng hoặc các đơn vị công việc bị tác động |
| Nội dung | Hành động được duyệt, nhóm lý do, mô tả ngắn đúng phạm vi được phép |
| Nguồn | Tham chiếu phiếu/thông điệp, hệ thống phát, định danh sự kiện nguồn |
| Chủ thể | Người đề nghị, người xác minh, người có quyền quyết định và đơn vị chịu trách nhiệm |
| Thời gian | Thời điểm phát sinh ở nguồn, thời điểm ghi nhận, thời điểm quyết định có hiệu lực |
| Thẩm quyền | Vai trò, phạm vi cơ sở/đơn vị, hành động được phép theo chính sách có hiệu lực lúc ra quyết định |
| Liên kết | Quyết định trước bị thay thế nếu có; chứng cứ thực hiện, chứng từ tài chính liên quan |
| Theo dõi | Người sở hữu công việc, hạn xem lại, điều kiện mở lại hoặc đóng hồ sơ |

Chỉ ghi `approved_by = NV-07` là chưa đủ nếu không biết nhân viên đó có quyền đối với cơ sở, dòng dịch vụ và hành động cụ thể hay không. Việc chứng minh quyền tại thời điểm quyết định cũng không đồng nghĩa cho phép nhân viên tiếp tục truy cập dữ liệu ở hiện tại nếu quyền của họ đã thay đổi.

### 5.3. Không sửa nội dung gốc để hợp thức hóa kết quả

Nếu bản gốc yêu cầu ba đơn vị, sau đó chỉ thực hiện một đơn vị và hủy hai đơn vị còn lại, bản gốc vẫn ghi ba. Bản hiện tại cần thể hiện ba phần rõ ràng: yêu cầu ba, thực hiện một, hủy hai.

Nếu chính dữ liệu yêu cầu gốc bị nhập sai, dùng quy trình đính chính có liên kết đến bản sai và người có quyền xác nhận. Không dùng thao tác hủy để che lỗi nhập, cũng không ghi đè bản gốc khiến người kiểm tra không biết điều gì đã được gửi trước đó.

### 5.4. Đối chiếu chuẩn khi đặc tả trao đổi dữ liệu

FHIR R4 phân biệt yêu cầu dịch vụ và công việc theo dõi thực hiện; có thể dùng sự phân biệt này để rà soát ranh giới giữa bằng chứng yêu cầu và hàng đợi xử lý. Không coi một giá trị trạng thái chuẩn là toàn bộ quy trình hủy nội bộ. Xem [HL7 FHIR R4 ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) và [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html).

Khi cần giải thích ai đã tạo hoặc sửa một phiên bản và dựa trên nguồn nào, tham khảo [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html). Khả năng đọc phiên bản cụ thể và truy lịch sử được mô tả tại [HL7 FHIR R4 RESTful API](https://hl7.org/fhir/R4/http.html). Cơ sở vẫn phải quy định quyền, thời hạn lưu và cam kết khả năng truy xuất; có chuẩn không tự bảo đảm hệ thống đã lưu đủ bằng chứng.

## 6. Quản lý số lượng và phần thực hiện

### 6.1. Chọn đơn vị theo dõi trước khi phân trạng thái

Chỉ tách số lượng khi nghiệp vụ đã định nghĩa được các đơn vị độc lập hoặc phần việc được phép tách. Không tự chia một dịch vụ không thể chia chỉ để làm phép tính. Nếu một gói có quy tắc hoàn tất hoặc tính giá riêng, phải dùng đúng quy tắc đã được phê duyệt và theo dõi cấu phần với quan hệ rõ ràng.

Đối với một dòng dịch vụ giả lập có các đơn vị độc lập, có thể dùng phân hoạch:

```text
Q_xac_nhan_hien_hanh
  = Q_da_thuc_hien
  + Q_huy_co_hieu_luc
  + Q_dang_thuc_hien
  + Q_cho_tiep_tuc
  + Q_tam_cho
  + Q_chua_xac_nhan_tinh_trang_thuc_hien
```

Các nhóm ở vế phải phải loại trừ nhau trong cùng một thời điểm và cùng phiên bản phạm vi. `Q_chua_xac_nhan_tinh_trang_thuc_hien` ở đây chỉ các đơn vị đã được tiếp nhận vào phạm vi xác nhận nhưng còn thiếu xác nhận về tiến trình. Nó khác với số lượng của một yêu cầu ban đầu chưa được chấp nhận.

Số lượng yêu cầu gốc được giữ riêng. Nếu một quyết định sửa đổi hợp lệ thay đổi phạm vi được xác nhận, cần có cầu nối từ phiên bản cũ sang phiên bản mới và ghi rõ đơn vị nào được thêm, loại hoặc thay thế. Không buộc hai phiên bản khác nhau vào một phương trình để làm mất dấu thay đổi.

### 6.2. Ba quy tắc tránh đếm sai

- Một đơn vị đã có bằng chứng thực hiện không đồng thời được đếm là hủy chưa thực hiện. Khi có mâu thuẫn, mở đối soát thay vì sửa số cho cân.
- “Có kết quả” và “đã thực hiện” là hai mốc khác nhau. Quy tắc xác nhận thực hiện phải do nghiệp vụ định nghĩa; không dùng việc thiếu kết quả làm bằng chứng duy nhất cho số lượng chưa thực hiện.
- Số lượng tính phí không luôn bằng số lượng thực hiện. Quan hệ này phụ thuộc danh mục và quy tắc tài chính đã duyệt. Chỉ trong ví dụ được nêu rõ, bài mới dùng cách tính một đơn vị thực hiện tương ứng một đơn vị tính phí.

### 6.3. Không dùng trạng thái tổng để thay trạng thái từng phần

Một yêu cầu có ba đơn vị, trong đó một đơn vị đã thực hiện và hai đơn vị đã hủy, nên hiển thị tổng hợp như: **“Đã kết thúc phạm vi: thực hiện 1/3, hủy 2/3; tài chính đang xử lý hoàn”**.

Nhãn này không đồng nghĩa “đã thực hiện toàn bộ”, cũng không đồng nghĩa “hủy toàn bộ”. Hồ sơ ngoại lệ có thể còn mở vì tiền hoàn chưa thực hiện, trong khi phạm vi thực hiện đã được kết luận đầy đủ.

## 7. Quy trình xử lý từ báo cáo đến đóng ngoại lệ

```mermaid
flowchart TD
    A["Nhận báo cáo không thực hiện hoặc đề nghị dừng"] --> B["Ghi nguồn và phạm vi, giữ yêu cầu gốc"]
    B --> C{"Đủ quyền và đủ chứng cứ cho quyết định?"}
    C -- Chưa --> D["Chưa xác nhận hoặc chờ làm rõ, giao người theo dõi"]
    D --> E["Nhận đầu vào bổ sung từ đúng đầu mối"]
    E --> C
    C -- Đủ --> F["Đối chiếu phần đã làm, đang làm và còn mở"]
    F --> G{"Có mâu thuẫn nguồn hoặc phiên bản?"}
    G -- Có --> H["Đối soát, chưa tự hoàn hoặc tự đóng phần tranh chấp"]
    H --> F
    G -- Không --> I["Ghi quyết định theo phạm vi và thời điểm có hiệu lực"]
    I --> J["Cập nhật điều phối, chứng từ và nghĩa vụ tài chính liên quan"]
    J --> K{"Còn việc thực hiện hoặc tài chính chưa kết luận?"}
    K -- Có --> L["Giữ công việc theo dõi có chủ và hạn"]
    L --> K
    K -- Không --> M["Đóng ngoại lệ, giữ tham chiếu lịch sử"]
```

### Bước 1: Nhận báo cáo và giữ đúng mức chắc chắn

Lưu nội dung nhận được với nhãn “báo cáo chưa xác minh” nếu chưa đủ bằng chứng. Người báo cáo, người đề nghị và người quyết định có thể là ba chủ thể khác nhau. Câu “quầy báo hủy” không tự chứng minh quầy có quyền hủy.

### Bước 2: Xác định đúng đối tượng và phạm vi

Đối chiếu mã yêu cầu, dòng dịch vụ, phiên bản, đơn vị tính và cơ sở. Không tìm theo tên gần giống rồi tác động lên dòng đầu tiên. Nếu có vấn đề nhận diện, chỉ chuyển thông tin tối thiểu đến vai trò được phép kiểm tra.

### Bước 3: Thu thập đầu vào có quyền

Tùy quy trình giả lập, có thể cần xác nhận của đơn vị thực hiện về phần đã làm, quyết định của đầu mối được ủy quyền về phần chưa làm và phê duyệt tài chính cho điều chỉnh tiền. Các xác nhận này trả lời những câu hỏi khác nhau; một người ký phiếu thu không mặc nhiên có quyền quyết định dừng dịch vụ.

Nếu nguồn chỉ là tin nhắn được chuyển tiếp, cần xác minh theo kênh đã được cơ sở chấp nhận trước khi dùng làm quyết định. Không yêu cầu nhân viên bổ sung thông tin chuyên môn ngoài phạm vi công việc để “đủ lý do”.

### Bước 4: Áp quyết định lên phiên bản còn phù hợp

Ngay trước khi áp dụng, kiểm tra lại xem số lượng đang mở và phiên bản có thay đổi không. Nếu đã có thêm một đơn vị thực hiện sau khi đề nghị hủy được lập, quyết định dựa trên số cũ phải được xem lại theo quyền; không lấy số cũ để hủy phần đã làm.

Thông điệp đến chậm cần giữ cả thời điểm nguồn và thời điểm nhận. Bên xử lý không được mặc nhiên chọn thông điệp đến sau làm sự thật cuối cùng. Khi có tranh chấp, xác minh thứ tự hiệu lực và quan hệ thay thế từ nguồn có trách nhiệm.

### Bước 5: Đồng bộ các công việc xuống dòng

Xác định tác động đến hàng đợi thực hiện, lịch, các chứng từ và khoản phí liên quan. Mỗi tác động có thể cần một xác nhận riêng. Cần biết hệ thống nào đã nhận và chưa nhận; “đã gửi cập nhật” chưa phải “đã cập nhật thành công”.

### Bước 6: Đóng đúng phạm vi

Chỉ đóng ngoại lệ khi đã rõ quyết định cuối cho phần bị tác động, không còn số lượng mất dấu, và công việc tài chính liên quan đã hoàn thành hoặc được bàn giao có xác nhận sang hồ sơ theo dõi riêng. Nếu chuyển việc sang hồ sơ hoàn tiền, giữ mã tham chiếu, chủ xử lý và trạng thái bàn giao. Không làm biến mất nghĩa vụ chỉ bằng cách đóng màn hình chỉ định.

## 8. Sản phẩm mẫu: một phần đã làm, phần còn lại dừng

### 8.1. Dữ kiện giả lập và quy tắc đã công bố

Cơ sở mô phỏng CS-A có:

- Hồ sơ mô phỏng `HS-MP-081`, lịch `LH-MP-081`, lượt `LUOT-MP-081`.
- Yêu cầu đã gửi `YC-MP-120`, phiên bản `v1`, dòng `D1` yêu cầu **3 đơn vị độc lập** của dịch vụ giả lập `DV-MP-12`.
- Mỗi đơn vị có mã công việc riêng: `CV-1`, `CV-2`, `CV-3`.
- Bảng giá mô phỏng là **250.000 đồng/đơn vị**. Trong ca này, chỉ đơn vị đã thực hiện được xác nhận mới tính phí; không có phí hủy, thuế, chiết khấu hoặc khoản khác.
- Thỏa thuận bên chi trả giả lập áp dụng cho ca: người bệnh chịu **40%**, bên bảo hiểm mô phỏng chịu **60%** phí được xác nhận. Đây không phải quy tắc bảo hiểm ngoài thực tế.
- Trước thực hiện, người bệnh đã nộp **300.000 đồng tạm thu**. Bên bảo hiểm chưa chuyển tiền. Dự kiến phân bổ ban đầu là 300.000 đồng cho người bệnh và 450.000 đồng cho bảo hiểm, nhưng chưa được coi là phí cuối cùng đã được chấp nhận.
- Ma trận quyền mô phỏng quy định: điều phối viên tiếp nhận đề nghị; đầu mối đơn vị thực hiện xác nhận tiến trình; người được ủy quyền quản trị quyết định dừng phần chưa làm; tài chính duyệt điều chỉnh và hoàn; thu ngân thực hiện giao dịch theo lệnh đã duyệt.

Không có chi tiết y khoa trong ca. Nguồn đề nghị dừng là một quyết định quản trị hợp lệ được xác minh sau khi nhận báo cáo; bài không xây dựng căn cứ chuyên môn cho quyết định đó.

### 8.2. Diễn biến có lưu vết

| Mốc | Sự kiện | Cách ghi nhận đúng |
|---|---|---|
| E01 | Nguồn gửi `YC-MP-120/v1`, ba đơn vị | Giữ nội dung gốc, nguồn gửi, thẩm quyền và liên kết lượt |
| E02 | Đơn vị tiếp nhận xác nhận phạm vi ba đơn vị | Ghi xác nhận riêng, không sửa số lượng bản gửi |
| E03 | `CV-1` được xác nhận đã thực hiện | `Q_da_thuc_hien = 1`; `CV-2` và `CV-3` còn mở |
| E04 | Điều phối nhận phiếu đề nghị dừng hai đơn vị còn lại | Trạng thái đề nghị hủy đang thẩm tra; chưa ghi đã hủy |
| E05 | Thiếu xác nhận tiến trình mới nhất của `CV-2`, `CV-3` | Mở việc kiểm tra, có người phụ trách và hạn; không xem thiếu phản hồi là xác nhận chưa làm |
| E06 | Đúng đầu mối xác nhận `CV-2`, `CV-3` chưa thực hiện, không ở trạng thái đang làm | Gắn bằng chứng nguồn vào hai mã công việc; kiểm tra phiên bản hiện hành |
| E07 | Người có quyền duyệt dừng `CV-2`, `CV-3`, không tác động `CV-1` | Ghi quyết định `QD-MP-21`, phạm vi hai đơn vị và thời điểm hiệu lực |
| E08 | Hàng đợi đơn vị thực hiện xác nhận cập nhật quyết định | Hai công việc chuyển sang hủy có hiệu lực, không tiếp tục phân công |
| E09 | Tài chính xác nhận phí cuối và khoản hoàn theo quy tắc ca | Tạo chứng từ giảm phạm vi dự kiến và lệnh hoàn, chưa gọi là đã hoàn |
| E10 | Thu ngân hoàn thành giao dịch hoàn và có chứng từ | Ghi hoàn thực tế, đối soát số tiền, đóng việc hoàn khi được xác nhận |

### 8.3. Trạng thái cuối và số lượng

```text
Yêu cầu gốc v1:                  3 đơn vị
Phạm vi đã được tiếp nhận:       3 đơn vị
Đã thực hiện có bằng chứng:      1 đơn vị  (CV-1)
Hủy có hiệu lực trước thực hiện: 2 đơn vị  (CV-2, CV-3)
Còn mở:                         0 đơn vị
Đối chiếu:                      3 = 1 + 2
```

Giá trị “3” của yêu cầu gốc không bị sửa thành “1”. Quyết định `QD-MP-21` giải thích tại sao hai đơn vị không thực hiện. Phần `CV-1` vẫn liên kết với chứng cứ thực hiện và kết quả tương ứng nếu quy trình dịch vụ có kết quả. Không dựng một kết quả giả cho `CV-2` hoặc `CV-3` để đánh dấu hoàn tất.

### 8.4. Đối soát tiền không nhầm tạm thu với doanh thu cuối

| Khoản | Phép tính | Giá trị |
|---|---|---:|
| Giá trị dự kiến ban đầu | 3 × 250.000 | 750.000 đồng |
| Phần dự kiến không còn tính phí sau quyết định | 2 × 250.000 | 500.000 đồng |
| Phí cuối được xác nhận trong ca | 1 × 250.000 | 250.000 đồng |
| Trách nhiệm cuối của người bệnh | 250.000 × 40% | 100.000 đồng |
| Trách nhiệm cuối của bảo hiểm mô phỏng | 250.000 × 60% | 150.000 đồng |
| Người bệnh đã tạm nộp | Giao dịch thu đã xác nhận | 300.000 đồng |
| Cần hoàn cho người bệnh | 300.000 − 100.000 | 200.000 đồng |
| Đã thu từ bảo hiểm | Chưa có giao dịch | 0 đồng |
| Còn phải thu từ bảo hiểm sau xác nhận phân bổ | 150.000 − 0 | 150.000 đồng |

Sau khi hoàn thực tế 200.000 đồng:

```text
Thu thực tế                        300.000
Trừ hoàn thực tế                    200.000
Tiền thu ròng                       100.000
Cộng phải thu bảo hiểm               150.000
Bằng phí cuối được xác nhận          250.000 đồng
```

Phần giảm dự kiến của bảo hiểm là 450.000 − 150.000 = **300.000 đồng**, nhưng không phải khoản hoàn tiền cho bảo hiểm vì chưa thu đồng nào từ bên đó. Nếu đã có chứng từ ghi phí hoặc yêu cầu thanh toán được phát hành, tài chính phải tạo điều chỉnh có liên kết phù hợp; không xóa chứng từ cũ để làm như chưa từng có yêu cầu.

Ở E09, có thể ghi “đã duyệt hoàn 200.000 đồng, chờ giao dịch”. Chỉ sau E10 mới ghi “đã hoàn 200.000 đồng”. Nếu giao dịch hoàn lỗi, phần thực hiện vẫn kết thúc 1/3 và hủy 2/3, còn việc hoàn giữ trạng thái cần xử lý.

### 8.5. Bằng chứng cần mở được khi kiểm tra

Một người kiểm tra có quyền cần lần theo được:

```text
YC-MP-120/v1
  -> xác nhận tiếp nhận 3 đơn vị
  -> bằng chứng thực hiện CV-1
  -> phiếu đề nghị dừng CV-2, CV-3
  -> xác nhận tiến trình đúng đầu mối
  -> QD-MP-21 có quyền và phạm vi
  -> xác nhận cập nhật hàng đợi
  -> chứng từ xác nhận phí 250.000
  -> phân bổ trách nhiệm 100.000 / 150.000
  -> giao dịch thu 300.000 và hoàn 200.000
```

Danh sách này mô tả đường đi của bằng chứng, không phải quyền truy cập mặc định cho mọi nhân viên.

### 8.6. Phân tích lựa chọn thiết kế

1. **Giữ yêu cầu ba đơn vị, phân tách ba công việc:** nhờ có `CV-1`, `CV-2`, `CV-3`, quyết định dừng không làm mất phần đã thực hiện. Chỉ sửa số tổng thành một sẽ khiến người kiểm tra không giải thích được phạm vi hai đơn vị còn lại.
2. **Đề nghị, xác nhận tiến trình và quyết định là các bản ghi riêng:** E04 không được dùng thay E06 hoặc E07. Cách này giữ đúng mức chắc chắn và tách người báo cáo khỏi người có quyền quyết định; thông tin chuyên môn nếu có chỉ là đầu vào đã được xác nhận, không phải suy luận của hệ thống vận hành.
3. **Tách kết thúc phần thực hiện khỏi kết thúc tiền:** E08 kết luận số lượng, E09 xác nhận nghĩa vụ và duyệt hoàn, E10 mới chứng minh hoàn thành giao dịch. Việc tách này bảo đảm lỗi hoàn không làm mở lại hai công việc đã hủy, cũng không làm biến mất trách nhiệm thu ngân.
4. **Kiểm tra phiên bản ngay trước tác động:** quyết định luôn gắn phiên bản phạm vi và bằng chứng tiến trình được xét. Nếu có nguồn mới mâu thuẫn, phải đối soát thay vì giữ phép tính cũ cho cân; một quyết định gửi lại cùng nội dung không tạo thêm lần hủy hoặc hoàn.

### 8.7. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Các tiêu chí dưới đây, cùng sổ sự kiện E01–E10 và bảng đối soát, tạo thành đầu ra có thể kiểm thử của ca. Đây là bộ quy tắc nội bộ giả lập, không phải bảng mã FHIR hay quy định thanh toán ngoài thực tế.

| Mã | Given — dữ kiện đã có | When — hành động/sự kiện | Then — kết quả kiểm chứng được |
|---|---|---|---|
| AC-01 | Bản gửi `YC-MP-120/v1` yêu cầu ba đơn vị đã được lưu | Nhận đề nghị dừng `CV-2`, `CV-3` tại E04 | Bản gửi vẫn là ba; đề nghị ở trạng thái thẩm tra; chưa tăng số lượng hủy |
| AC-02 | Còn thiếu xác nhận tiến trình tại E05 | Điều phối mở việc xác minh | Ghi đầu mối đơn vị thực hiện, chủ công việc và hạn; không coi im lặng là chưa thực hiện |
| AC-03 | E06 xác nhận hai công việc chưa thực hiện, đúng phiên bản và không có mâu thuẫn; E07 đủ quyền | Áp quyết định và nhận xác nhận hàng đợi E08 | `CV-1` đã thực hiện, `CV-2/CV-3` hủy có hiệu lực; đối chiếu `3 = 1 + 2`; giữ bằng chứng và kết quả đã có của `CV-1` |
| AC-04 | Phí cuối 250.000, phân bổ 100.000/150.000 và tạm thu 300.000 đã được xác nhận | Tài chính duyệt hoàn tại E09 | Cần hoàn và duyệt hoàn là 200.000; hoàn thực tế vẫn 0; bảo hiểm còn phải thu 150.000, không tạo khoản hoàn bảo hiểm |
| AC-05 | Đã có lệnh hoàn 200.000 nhưng giao dịch thất bại | Nhận thông báo lỗi | Giữ việc hoàn có chủ và trạng thái lỗi; số đã hoàn vẫn 0; phạm vi thực hiện không đổi; không đóng mất nghĩa vụ hoàn |
| AC-06 | Giao dịch hoàn có chứng từ thành công tại E10 | Đối soát và kết thúc việc hoàn | Hoàn thực tế 200.000; tiền ròng 100.000 cộng phải thu 150.000 bằng phí 250.000; lưu liên kết thu, duyệt và hoàn |
| AC-07 | Quyết định E07 đã được xử lý, định danh sự kiện nguồn không đổi | Nhận lại cùng sự kiện, cùng nội dung | Không thêm số lượng hủy, không nhân đôi chứng từ hoặc lệnh hoàn; nếu cùng mã khác nội dung thì mở đối soát |
| AC-08 | Đang chờ áp quyết định dừng hai công việc | Nguồn có trách nhiệm gửi bằng chứng `CV-2` đã thực hiện | Giữ cả hai nguồn và thời điểm; mở mâu thuẫn, chưa chốt hủy/phí/hoàn cho phần tranh chấp; chuyển người có quyền xem lại, không áp số tiền của ca chính |

## 9. Ngoại lệ phải thiết kế trước

### 9.1. Có thêm bằng chứng thực hiện khi quyết định hủy đang chờ áp dụng

Nếu `CV-2` vừa được nguồn có trách nhiệm xác nhận đã thực hiện, không được vẫn áp hủy hai đơn vị dựa trên bản đối chiếu cũ. Tạo vụ việc mâu thuẫn, giữ hai thông tin, kiểm tra thời điểm hiệu lực và chuyển cho người có quyền xử lý. Số lượng, phí và khoản hoàn trong ca chính chỉ đúng khi dữ kiện “một đã làm, hai chưa làm” được xác nhận. Không giữ nguyên con số 200.000 đồng để thuận tiện đối soát.

### 9.2. Yêu cầu hủy đến từ tài khoản không có quyền

Ghi nhận đề nghị ở kênh được phép và hướng đến quy trình xác minh, nhưng không thay đổi phần thực hiện chỉ vì người gửi biết mã yêu cầu. Nếu là một lần truy cập trái phép, nhật ký an toàn chỉ lưu thông tin cần thiết, không sao chép hồ sơ nhạy cảm vào mô tả lý do. Nguồn quyết định hợp lệ phải được bổ sung trước hành động có hiệu lực.

### 9.3. Tạm chờ quá hạn

Thời hạn theo dõi trong bài chỉ là hạn công việc hành chính giả lập. Khi quá hạn, đưa vào hàng đợi quá hạn, nhắc người chịu trách nhiệm và chuyển cấp theo quy trình. Không tự hủy, tự phát hành kết quả hoặc tự hoàn tiền. Người có quyền phải xác nhận tiếp tục chờ, mở lại hoặc kết luận dừng.

### 9.4. Hủy nhầm rồi muốn mở lại

Không xóa sự kiện hủy. Cần xác định ai có quyền mở lại, phần việc có còn khả dụng, quyết định mới liên kết quyết định cũ thế nào và tác động tài chính ra sao. Nếu phải tạo yêu cầu mới, giữ liên kết thay thế và không tính cả yêu cầu cũ đã hủy vào hàng đợi thực hiện. Một giao dịch hoàn đã thành công vẫn tồn tại; mở lại không làm giao dịch đó tự biến mất.

### 9.5. Thông điệp trùng hoặc gửi lại sau lỗi kết nối

Sử dụng định danh sự kiện nguồn và kiểm tra đã xử lý để một quyết định gửi lại không tạo thêm số lượng hủy, chứng từ giảm hay lệnh hoàn. Nếu nguồn gửi lại cùng mã nhưng khác nội dung, đưa ra đối soát; không nhận âm thầm như một bản trùng vô hại.

### 9.6. Đã có kết quả nhưng yêu cầu bị gắn nhãn không thực hiện

Giữ kết quả và phiên bản hiện có. Mở kiểm tra liên kết đối tượng, bằng chứng thực hiện và nguồn cập nhật trạng thái. Không kết luận kết quả sai chỉ vì nhãn tổng hiện tại. Nếu cần đính chính kết quả, chuyển sang đúng quy trình và thẩm quyền về phiên bản kết quả; bài này chỉ theo dõi bàn giao và không đưa ra nội dung đính chính chuyên môn.

## 10. Trách nhiệm và nghĩa vụ theo dõi

| Vai trò giả lập | Được làm trong ca | Nghĩa vụ theo dõi | Không tự làm |
|---|---|---|---|
| Điều phối viên | Tiếp nhận đề nghị, kiểm tra mã, tạo công việc xác minh | Đảm bảo phần còn mở có chủ và hạn, nhận xác nhận bàn giao | Ký thay người quyết định dừng hoặc tự xác nhận đã thực hiện |
| Đầu mối đơn vị thực hiện | Xác nhận tiến trình trong phạm vi được giao | Phản hồi phần đã làm, đang làm, chưa làm với nguồn | Tự giảm tiền hoặc hoàn tiền |
| Người được ủy quyền quản trị | Quyết định dừng phần chưa làm theo ma trận quyền của ca | Ghi rõ phạm vi, căn cứ, hiệu lực và liên kết quyết định | Đưa quyết định ra ngoài phạm vi được ủy quyền |
| Tài chính | Xác định điều chỉnh, phân bổ và duyệt khoản hoàn theo quy tắc đã chấp nhận | Theo dõi chứng từ, công nợ và lệnh hoàn | Dùng việc chưa được trả tiền làm bằng chứng dịch vụ chưa thực hiện |
| Thu ngân | Thu/hoàn theo lệnh có quyền và ghi nhận giao dịch | Xác nhận thành công hoặc lỗi, đối soát số tiền | Xem lệnh hoàn đã duyệt là giao dịch đã thành công |
| Người bệnh/đại diện hợp lệ | Đưa đề nghị trong phạm vi được chấp nhận, nhận thông tin phù hợp | Cung cấp xác nhận thuộc trách nhiệm đã công bố trong ca | Mặc nhiên quyết định trạng thái nội bộ hoặc thay thế bằng chứng đơn vị thực hiện |
| Bên bảo hiểm mô phỏng | Xác nhận phạm vi thanh toán theo thỏa thuận giả lập | Phản hồi khoản được chấp nhận và thanh toán còn thiếu | Làm mất dấu phần thực hiện chỉ bằng việc chưa chấp nhận hồ sơ thanh toán |

Người nhận bàn giao phải xác nhận. Không dùng nhóm chung “đơn vị liên quan” làm chủ công việc nếu không xác định được ai chịu trách nhiệm khi quá hạn. Khi nhân viên đổi ca, quyền truy cập và chủ công việc phải được chuyển theo quy trình, không chỉ thêm tên vào phần ghi chú.

## 11. Thiết kế màn hình và báo cáo vận hành

### 11.1. Hàng đợi ngoại lệ cần cho biết hành động kế tiếp

Một dòng nên hiển thị tối thiểu: mã yêu cầu, phần số lượng bị ảnh hưởng, trạng thái xác minh/quyết định, nhóm lý do quản trị, người theo dõi, đang chờ đầu mối nào, hạn xem lại và tham chiếu nguồn. Chỉ hiển thị dữ liệu nhận diện cần thiết cho vai trò đó.

Với ca chính trước E06, một dòng hữu ích là:

> `YC-MP-120 / CV-2,CV-3: chờ xác nhận tiến trình; đề nghị dừng chưa có hiệu lực; điều phối phụ trách; đang chờ đầu mối đơn vị thực hiện; tài chính chưa được phép thực thi hoàn từ đề nghị này.`

Sau E09:

> `YC-MP-120: thực hiện 1, hủy 2; phạm vi thực hiện đã kết luận; tài chính đã duyệt hoàn 200.000 đồng, chưa có giao dịch thành công; công việc hoàn thuộc thu ngân.`

### 11.2. Chỉ số không khuyến khích đóng sai

- Đếm riêng số đề nghị chưa thẩm tra, số tạm chờ, số thiếu xác nhận và số đã hủy có hiệu lực.
- Báo cáo theo số yêu cầu và số đơn vị bị tác động, không trộn hai mẫu số.
- Tách thời gian chờ xác nhận, thời gian chờ quyết định và thời gian chờ hoàn thực tế.
- Tách tỷ lệ phần việc đã kết luận khỏi tỷ lệ hồ sơ tài chính hoàn tất.
- Theo dõi vụ việc không có chủ, quá hạn hoặc có mâu thuẫn nguồn.

Một tỷ lệ “không thực hiện” phải công bố đang đếm yêu cầu hay đơn vị, tính trong khoảng nào, xử lý phiên bản và các phần tạm chờ thế nào. Không dùng tỷ lệ đó để suy luận chất lượng chuyên môn hoặc đưa ra quyết định y khoa.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả vận hành | Cách sửa thiết kế |
|---|---|---|
| Ghi đè số lượng gốc từ 3 xuống 1 | Không giải thích được hai đơn vị đã được yêu cầu trước đó | Giữ bản gốc, theo dõi phân hoạch số lượng và quyết định có liên kết |
| Xem mọi lý do quản trị là hủy | Đóng mất công việc đang chờ | Tách nhóm lý do, trạng thái và quyết định có hiệu lực |
| Xem chưa phản hồi là từ chối | Sai nguồn và sai mức chắc chắn | Giữ chưa xác nhận, có người xử lý và hạn xem lại |
| Cho người đề nghị tự quyết định vượt quyền | Đầu vào không đủ thẩm quyền làm thay đổi vận hành | Kiểm tra quyền theo hành động, phạm vi và thời điểm |
| Xóa kết quả khi hủy | Mất bằng chứng và quan hệ phiên bản | Giữ kết quả, kiểm tra mâu thuẫn theo quy trình riêng |
| Hoàn toàn bộ tiền đã thu khi có chữ hủy | Hoàn cả phần nghĩa vụ vẫn còn | Đối soát phần thực hiện, quy tắc phí, phân bổ và thu thực tế |
| Tính giảm khoản bảo hiểm chưa trả thành hoàn | Báo cáo dòng tiền sai | Phân biệt giảm nghĩa vụ/phải thu với giao dịch hoàn đã xác nhận |
| Tự đóng tạm chờ khi quá hạn | Mất trách nhiệm theo dõi | Chuyển cấp và chờ quyết định đúng quyền |
| Gửi lại lệnh tạo thêm lần hoàn | Hoàn trùng | Nhận diện sự kiện đã xử lý và kiểm tra giao dịch thực tế |
| Đóng chỉ định là đóng mọi việc liên quan | Công nợ hoặc hoàn tiền bị bỏ quên | Theo dõi riêng các công việc và xác nhận bàn giao khi tách hồ sơ |

## Bài thực hành

Mỗi bài là một ca giả lập độc lập. Không cộng số lượng hoặc tiền giữa các bài và ca sản phẩm mẫu.

### Bài 1: Phân loại bằng chứng

Một yêu cầu có bốn đơn vị độc lập đã được tiếp nhận. Nguồn thực hiện xác nhận một đơn vị đã làm. Điều phối nhận đề nghị dừng hai đơn vị; chưa xác minh thẩm quyền người đề nghị. Đơn vị thứ tư đang tạm chờ điều phối theo quyết định có quyền, hạn xem lại là cuối ca giả lập.

Hãy lập bảng cho bốn đơn vị với các cột: trạng thái chắc chắn hiện tại, điều chưa biết, đầu vào cần thêm, người theo dõi và hành động chưa được phép thực hiện. Không tự kết luận hai đơn vị được đề nghị dừng đã hủy.

### Bài 2: Kiểm tra đối soát độc lập

Ca này độc lập với ca xuyên suốt, không cộng số tiền giữa hai ca:

- Năm đơn vị độc lập, giá giả lập 120.000 đồng/đơn vị.
- Hai đơn vị đã thực hiện, ba đơn vị đã hủy trước thực hiện bằng quyết định hợp lệ.
- Quy tắc riêng của ca: chỉ phần đã thực hiện được tính phí, không có khoản khác, không có bảo hiểm.
- Đã thu của người bệnh 500.000 đồng, chưa hoàn thực tế; tài chính chưa duyệt lệnh hoàn.

Hãy tính phí cuối, số tiền thừa cần xử lý và phân biệt số tiền cần hoàn, số đã duyệt hoàn và số đã hoàn. Mô tả bằng chứng cần có trước khi đổi trạng thái giao dịch.

### Bài 3: Đầu vào đến muộn

Sau khi có đề nghị hủy, hệ thống nhận một thông điệp từ đơn vị thực hiện xác nhận một đơn vị đã làm, thời điểm nguồn sớm hơn thời điểm phê duyệt hủy nhưng thời điểm nhận muộn hơn. Người học không được tự chọn nguồn nào đúng. Hãy mô tả hồ sơ mâu thuẫn, ai cần xác minh, phần công việc/tài chính nào chưa được tự chốt và cách giữ hai dấu thời gian.

### Bài 4: Thiết kế kiểm thử nhận lại sự kiện và bàn giao

Yêu cầu `YC-TH-44/v2` có hai đơn vị độc lập. `W1` đã thực hiện, `W2` được hủy hợp lệ bởi `QD-44` sau kiểm tra phiên bản và nguồn thực hiện; phí cuối chỉ cho `W1` đã được xác nhận. Khoản hoàn 80.000 đồng cho người bệnh đã được duyệt, lệnh `HT-44` đang gửi, chưa có kết quả giao dịch. Cuối ca, hệ thống nhận lại hai lần sự kiện `SRC-44` cùng nội dung quyết định `QD-44`; ngay sau đó nhận một thông điệp cũng mang mã `SRC-44` nhưng thay phạm vi từ `W2` thành `W1,W2`. Thu ngân ca sau chưa xác nhận nhận bàn giao.

Hãy lập: (a) bảng xử lý ba lần nhận lại; (b) bản ghi bàn giao tối thiểu; (c) ba tiêu chí Given–When–Then kiểm tra không hủy phần đã làm, không hoàn trùng và không mất việc khi hết ca. Không tự kết luận lệnh đang gửi đã thành công hoặc phát thêm lệnh hoàn khi chưa kiểm tra kết quả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có thể đặt nhãn đơn vị `U1`–`U4` để trình bày, không làm thay đổi dữ kiện:

| Đơn vị | Trạng thái chắc chắn hiện tại | Điều chưa biết/đầu vào cần thêm | Người theo dõi đề xuất | Chưa được phép |
|---|---|---|---|---|
| U1 | Đã thực hiện, có xác nhận nguồn | Kiểm tra liên kết bằng chứng khi bàn giao; đề không cho biết tài chính | Đầu mối thực hiện theo dõi chứng cứ; tài chính xử lý nghĩa vụ riêng nếu phát sinh | Xóa bằng chứng hoặc coi là hủy chỉ vì hai đơn vị khác có đề nghị |
| U2, U3 | Có đề nghị dừng, chưa đủ căn cứ ghi hủy có hiệu lực | Cần xác minh quyền người đề nghị, nguồn xác nhận tiến trình và quyết định đúng quyền trên phiên bản hiện hành | Điều phối sở hữu việc xác minh, chỉ rõ đang chờ đầu mối nào | Ghi đã hủy, suy ra chưa làm, hoàn tiền từ đề nghị |
| U4 | Tạm chờ theo quyết định hợp lệ | Cần xem lại theo hạn cuối ca, lấy quyết định tiếp theo và xác nhận bàn giao nếu còn mở | Người được giao trong quyết định chờ; bổ sung tên cụ thể nếu chưa có | Tự hủy hoặc tự thực hiện chỉ vì hết hạn |

Phải giữ đủ bốn đơn vị. Với U2/U3, đề chỉ cho biết có đề nghị dừng; không đủ để khẳng định tiến trình thực hiện hiện tại. Đây là lý do cần xác minh riêng thay vì mặc định hai đơn vị chưa làm.

**Bài 2.** Phí cuối `2 × 120.000 = 240.000 đồng`; tiền nộp thừa `500.000 − 240.000 = 260.000 đồng`. Khoản cần xử lý hoàn là 260.000, đã duyệt hoàn 0, đã hoàn thực tế 0. Đầu vào trước duyệt phải có xác nhận phần thực hiện/hủy, quy tắc phí của ca và chứng từ thu 500.000. Chỉ nâng số đã duyệt khi có lệnh đúng quyền; chỉ nâng số đã hoàn khi giao dịch thành công được xác minh và đối soát, vì duyệt không chứng minh tiền đã chuyển.

**Bài 3.** Lập việc mâu thuẫn liên kết yêu cầu/phiên bản, đơn vị bị tác động, đề nghị, quyết định hủy và thông điệp thực hiện. Lưu riêng thời điểm phát sinh ở nguồn, thời điểm tiếp nhận và thời điểm hiệu lực của quyết định. Điều phối giao đầu mối thực hiện kiểm chứng thông điệp; người có quyền quyết định xác minh phạm vi/thứ tự hiệu lực; tài chính nhận bàn giao kiểm tra tác động. Chưa chốt hủy, phí hoặc hoàn cho phần tranh chấp, chưa ghi đè trạng thái nguồn hay xóa bằng chứng. Giữ phần không tranh chấp riêng nếu tách được theo quy trình; thứ tự đến không đủ chứng minh thứ tự nghiệp vụ.

**Bài 4.** Bảng xử lý phù hợp:

| Lần nhận | Kiểm tra | Kết quả |
|---|---|---|
| Nhận lại lần 1 | `SRC-44` đã xử lý, nội dung/phạm vi không đổi | Ghi nhận nhận lại theo chính sách nhật ký; không thêm hủy, chứng từ giảm hoặc lệnh hoàn |
| Nhận lại lần 2 | Cùng kiểm tra như lần 1 | Tiếp tục không tạo tác động lặp; số lượng vẫn một đã làm, một hủy |
| Nhận cùng mã khác nội dung | `SRC-44` đổi phạm vi, xung đột với nguồn đã xử lý và bằng chứng `W1` | Mở việc mâu thuẫn, giữ cả hai bản nội dung theo quyền; chưa áp nội dung mới; yêu cầu đúng đầu mối xác minh |

Bản ghi bàn giao phải có `YC-TH-44/v2`, `QD-44`, `W1/W2`, sự kiện mâu thuẫn, chủ việc hiện tại, người nhận dự kiến, hạn theo dõi và hành động tiếp theo; gắn `HT-44`, số duyệt 80.000, số hoàn thực tế **chưa xác nhận** và tham chiếu kiểm tra giao dịch. Người giao giữ trách nhiệm đến khi có xác nhận nhận bàn giao theo quy trình. Không có kết quả giao dịch thì chưa ghi đã hoàn, đồng thời cũng không tự suy ra giao dịch chắc chắn chưa thành công.

Ba tiêu chí mẫu: **(1)** Given `W1` đã thực hiện, When nhận cùng mã đổi phạm vi, Then không hủy `W1`, mở đối soát có chủ. **(2)** Given `HT-44` đang gửi, When nhận lại hai bản đúng nội dung, Then vẫn chỉ một lệnh 80.000 và phải xác minh kết quả lệnh cũ trước bước tiếp theo. **(3)** Given chưa có xác nhận nhận bàn giao, When hết ca, Then việc vẫn hiển thị chủ hiện tại, người nhận dự kiến và hạn chuyển cấp, không tự đóng. Các tiêu chí này tách an toàn số lượng, tiền và trách nhiệm để lỗi một khâu không làm mất các khâu còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “không tìm thấy kết quả” không đủ để ghi một đơn vị là chưa thực hiện?
2. Mã lý do `ADM-DUP-CHECK` chứng minh điều gì và chưa chứng minh điều gì?
3. Yêu cầu gốc và phạm vi xác nhận hiện hành có bắt buộc luôn bằng nhau không? Cần gì để giải thích nếu chúng khác nhau?
4. Vì sao có cả người quyết định và tài khoản từng được cấp quyền vẫn chưa đủ để xác nhận một quyết định hợp lệ?
5. Khi nào có thể đóng hồ sơ ngoại lệ chỉ định dù việc hoàn tiền chưa xong?
6. Nếu nguồn xác nhận thực hiện và nguồn quyết định dừng mâu thuẫn, vì sao không dùng thông điệp nhận cuối cùng làm kết luận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thiếu kết quả trên màn hình có thể do chậm thông điệp, liên kết chưa đúng hoặc giới hạn quyền xem. Phải lấy bằng chứng tiến trình từ đầu mối có trách nhiệm theo quy tắc của dịch vụ, vì mốc có kết quả khác mốc đã thực hiện.
2. Mã này chỉ phân loại nghi trùng để mở kiểm tra hành chính. Nó chưa chứng minh hai yêu cầu là một, chưa chứng minh phần nào chưa thực hiện và không cấp quyền hủy, vì lý do, bằng chứng và thẩm quyền là các lớp riêng.
3. Không bắt buộc nếu có sửa đổi phạm vi hợp lệ. Phải giữ bản gốc và liên kết phiên bản/quyết định sửa đổi với đơn vị thêm, loại hoặc thay thế; mỗi phép phân hoạch số lượng chỉ so trên cùng phiên bản phạm vi để không che thay đổi.
4. Cần kiểm chứng hành động, phạm vi cơ sở/đơn vị và quyền có hiệu lực tại thời điểm ra quyết định, kèm nguồn và đối tượng/phiên bản được xét. Từng có quyền hoặc biết mã nhân viên không chứng minh quyền cho quyết định cụ thể; quyền xem bằng chứng hiện tại cũng cần kiểm tra riêng.
5. Chỉ khi phần chỉ định đã được kết luận đầy đủ và quy trình cho phép bàn giao phần tiền sang hồ sơ riêng **có xác nhận nhận**, chủ xử lý, trạng thái và liên kết truy vết. Không coi đó là hoàn tất nghĩa vụ hoàn tiền; nếu chưa bàn giao được thì giữ ngoại lệ mở, vì việc tiền chưa được sở hữu không thể tự biến mất.
6. Thời điểm nhận khác thời điểm phát sinh và hiệu lực; bản đến muộn có thể mô tả sự kiện sớm hơn. Phải giữ hai nguồn, kiểm tra quan hệ phiên bản/thay thế và giao người đúng quyền xác minh, vì chọn bản đến sau có thể che phần đã làm hoặc hoàn sai.

</details>

## Checklist trước khi xuất bản

- [ ] Có thể mở lại bản yêu cầu gốc đã gửi và biết nó khác bản hiện tại ở đâu.
- [ ] Có thể phân biệt người báo cáo, người đề nghị, người xác minh và người quyết định.
- [ ] Chưa xác nhận, tạm chờ và hủy có hiệu lực không bị gộp thành một giá trị.
- [ ] Mã lý do quản trị không tự thay thế quyền hoặc bằng chứng quyết định.
- [ ] Mỗi đơn vị thuộc đúng một nhóm tiến trình ở cùng thời điểm và cùng phiên bản phạm vi.
- [ ] Phần đã thực hiện và kết quả có thật không bị xóa khi phần khác dừng.
- [ ] Đầu vào có nguồn, thẩm quyền, thời điểm hiệu lực và phạm vi được xét rõ ràng.
- [ ] Công việc còn mở có chủ, hạn theo dõi, điều kiện kết thúc và xác nhận bàn giao.
- [ ] Thu, tạm thu, phí, phải thu, duyệt hoàn và hoàn thực tế được tách riêng.
- [ ] Thông điệp gửi lại không tạo thêm số lượng hủy hoặc giao dịch tiền trùng.
- [ ] Khi nguồn mâu thuẫn, hệ thống mở đối soát thay vì âm thầm chọn bản đến sau.
- [ ] Quyền xem bằng chứng và thời hạn lưu tuân theo chính sách hợp lệ, không mở rộng mặc định.

## Kết luận

Theo dõi lý do không thực hiện là bảo toàn được mạch bằng chứng từ yêu cầu ban đầu đến quyết định có quyền và phần việc thực tế, kể cả khi kết quả cuối chỉ thực hiện một phần. Một hồ sơ có thể kết thúc phạm vi thực hiện nhưng vẫn còn nghĩa vụ theo dõi tiền hoặc xác nhận bàn giao. Khi trạng thái, số lượng, nguồn và trách nhiệm được tách rõ, hệ thống vận hành giải thích được điều gì đã xảy ra mà không phải sửa mất lịch sử hoặc suy diễn quyết định chuyên môn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình dữ liệu và lưu vết, không cung cấp căn cứ y khoa để dừng dịch vụ. Nhãn, phân hoạch số lượng, ma trận quyền, tỷ lệ và giá trong bài là quy ước của ca giả lập, không phải quy tắc mặc định của chuẩn.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): Tra cứu ranh giới của bản ghi yêu cầu dịch vụ, liên kết yêu cầu thay thế và quan hệ với công việc thực hiện; hỗ trợ bảo toàn bằng chứng yêu cầu gốc.
2. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): Tra cứu trạng thái công việc, người sở hữu và hàng đợi theo dõi; hỗ trợ tách việc xác minh/hủy/bàn giao khỏi chính yêu cầu dịch vụ.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu chủ thể, hoạt động, nguồn và tham chiếu phiên bản tạo nên bản ghi; hỗ trợ giải thích nguồn gốc quyết định hoặc lần sửa, không thay chính sách thẩm quyền.
4. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): Tra cứu đọc phiên bản cụ thể và lịch sử thay đổi; dùng khi đặc tả khả năng mở lại bằng chứng cũ, với khả năng hỗ trợ phải được xác nhận từ hệ thống triển khai.
