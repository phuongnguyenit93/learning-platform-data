# Điều chỉnh kết quả đã gửi sang cơ sở đối tác hoặc kho hồ sơ khác

> **Trọng tâm bài học:** Đối soát bản điều chỉnh theo đúng kết quả, phiên bản và từng nơi đã nhận, thay vì chỉ kiểm tra bản mới tại nguồn. **Nguyên tắc cốt lõi:** Chỉ công nhận một nơi đã áp dụng khi có bằng chứng đúng phiên bản, đúng đối tượng và cách quản lý bản cũ; quyền chia sẻ và ngoại lệ phải được kiểm tra riêng trước khi kết thúc việc.

## Mục tiêu học tập

- Phân biệt trạng thái phát hành tại nguồn, tiếp nhận kỹ thuật và áp dụng nghiệp vụ ở nơi nhận.
- Lập bảng đối soát với mã kết quả, chuỗi phiên bản, mã tài liệu đích, quyền và bằng chứng của từng nơi nhận.
- Kiểm chứng biên nhận đến lặp hoặc sai thứ tự mà không đếm trùng hay làm thoái lui phiên bản đã xác nhận.
- Thiết kế tiêu chí chấp nhận cho ngoại lệ quyền, sai định danh và phát hiện thêm bản sao sau khi đóng việc.
- Tính tỷ lệ đã áp dụng đúng mẫu số và đối chiếu viện phí mà không tự tạo khoản thu, hoàn tiền hoặc quyền lợi mới từ việc sửa tài liệu.

## 1. Phạm vi bài học: điều chỉnh tại nguồn chưa kết thúc đối soát bên nhận

Một tài liệu kết quả đã phát hành có thể có nhiều bản sao hành chính: bản tại cơ sở tạo lập, bản trong kho hồ sơ liên thông, bản được lưu ở cơ sở đối tác và bản tải xuống theo quyền được cấp. Nếu chỉ sửa tại nguồn, các nơi còn lại có thể tiếp tục hiển thị phiên bản cũ. Vấn đề nghiệp vụ của bài học là quản lý **quan hệ phiên bản, danh sách nơi đã nhận và bằng chứng xử lý của từng nơi**, không phải đánh giá nội dung chuyên môn của kết quả.

Trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, BA cần phân biệt hai công việc:

- **Phát hành bản điều chỉnh tại nguồn:** người có thẩm quyền đã phê duyệt một phiên bản mới và xác định quan hệ với bản trước.
- **Đối soát việc xử lý ở nơi nhận:** từng nơi đủ quyền đã tiếp nhận đúng phiên bản, cập nhật trạng thái bản cũ hoặc còn một ngoại lệ có người chịu trách nhiệm.

Một việc hoàn tất không tự chứng minh việc còn lại hoàn tất. Việc hệ thống trung gian trả thông báo tiếp nhận cũng không chứng minh kho hồ sơ cuối cùng đã cập nhật.

> Tất cả mã hồ sơ, đơn vị, vai trò, số tiền và biên nhận trong bài đều là giả lập. “Gửi”, “nhận”, “xác nhận” chỉ mô tả trạng thái của mô hình học tập giữa các bên nhận mô phỏng; không thực hiện thông báo, gọi dịch vụ, truy cập hay thay đổi hồ sơ thực. Bài chỉ phân tích luồng hồ sơ, quyền truy cập, trách nhiệm và tài chính, không trình bày chẩn đoán, điều trị hay quy trình thực hiện dịch vụ chuyên môn.

Sau khi học, người học cần lập được bảng đối soát theo từng nơi nhận; chỉ ra bằng chứng còn thiếu trước khi đóng việc; và chứng minh việc điều chỉnh không tự làm thay đổi lịch hẹn, chỉ định, danh tính người bệnh hoặc khoản phải trả.

## 2. Xác định đúng đối tượng đang được điều chỉnh

Một lượt tiếp nhận có thể liên quan nhiều chỉ định và nhiều kết quả. Không thể chọn một tài liệu để thay thế chỉ từ tên người bệnh, ngày hẹn hoặc tên dịch vụ.

| Đối tượng | Vai trò trong luồng liên cơ sở | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể tại mỗi cơ sở, có thể có bảng ánh xạ đã được duyệt | Cùng tên hoặc cùng số điện thoại không đủ căn cứ gộp hồ sơ |
| Lịch hẹn | Cam kết thời gian và nguồn lực trước tiếp nhận | Hai lịch hẹn trùng không có nghĩa là hai bản kết quả trùng |
| Lượt khám/tiếp nhận | Ngữ cảnh hành chính của lần sử dụng dịch vụ | Sửa kết quả không tạo một lượt khám mới |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể | Phát hành lại tài liệu không mặc nhiên phát sinh dịch vụ mới |
| Kết quả logic | Đối tượng kết quả được quản lý xuyên các lần sửa | Không được đồng nhất với một tệp PDF đơn lẻ |
| Phiên bản kết quả | Ảnh chụp nội dung đã được duyệt ở một lần phát hành | Tên tệp giống nhau không chứng minh nội dung hoặc phiên bản giống nhau |
| Bản sao tại nơi nhận | Bản mà đối tác/kho hồ sơ đang quản lý, kèm mã riêng của nơi nhận | Mã tài liệu tại đối tác không bắt buộc giống mã tại nguồn |
| Hồ sơ đối soát điều chỉnh | Theo dõi một lần điều chỉnh và tất cả nơi nhận liên quan | Không phải hồ sơ người bệnh hay chứng từ thu tiền |

**Khóa đối chiếu nghiệp vụ đề xuất:** cơ sở nguồn + mã kết quả logic + mã phiên bản nguồn + mã nơi nhận + mã tài liệu tương ứng tại nơi nhận. Đối chiếu thêm chủ thể đã được xác minh, lượt khám và chỉ định để ngăn chọn nhầm ngữ cảnh. Đây là thiết kế cho bài tập, không phải bộ trường bắt buộc của mọi hệ thống.

Nếu có yêu cầu gộp hai hồ sơ người bệnh chưa được phê duyệt, phải tách thành việc quản trị định danh. Không dùng một lần điều chỉnh kết quả để tự gộp, đổi chủ thể hoặc ghi đè ánh xạ hồ sơ giữa hai cơ sở.

## 3. Quyền sở hữu và trách nhiệm không biến mất khi có bản sao

Cần dùng từ “chủ quản” theo từng trách nhiệm, không hiểu là quyền không giới hạn đối với mọi bản sao.

| Vai trò giả lập | Trách nhiệm | Giới hạn |
|---|---|---|
| Đơn vị tạo lập kết quả | Quản lý nội dung nguồn, chuỗi phiên bản và thẩm quyền duyệt | Không tự sửa trực tiếp dữ liệu trong kho độc lập của đối tác |
| Người đề nghị điều chỉnh | Ghi lý do hành chính, chỉ ra tài liệu và phạm vi ảnh hưởng | Không tự duyệt chỉ vì là người phát hiện sai lệch |
| Người phê duyệt được phân công | Phê duyệt bản mới đúng thẩm quyền tại nguồn | Không thay thế người quyết định quyền chia sẻ nếu hai quyền được tách |
| Điều phối viên đối soát | Lập danh sách nơi nhận, theo dõi bằng chứng và ngoại lệ | Không được sửa nội dung nguồn hoặc tự xác nhận thay đối tác |
| Quản trị quyền chia sẻ | Kiểm tra căn cứ, mục đích và phạm vi cho từng nơi nhận | Không tự quyết định nội dung kết quả |
| Đầu mối kho/đối tác giả lập | Xử lý bản sao thuộc phạm vi mình quản lý, phản hồi trạng thái và mã đối chiếu | Không được chứng thực rằng mọi bản tải xuống ngoài phạm vi quản lý đều đã biến mất |
| Bộ phận viện phí | Đối chiếu tác động tài chính nếu có quyết định riêng | Không tự hoàn tiền khi chỉ thấy phiên bản kết quả thay đổi |
| Người nghiệm thu đối soát | Kiểm tra bằng chứng, chấp thuận kết thúc hoặc ngoại lệ theo quy chế bài tập | Không biến “chưa biết” thành “đã cập nhật” |

Quy chế bài tập tách người đề nghị, người phê duyệt và người nghiệm thu. Cơ sở triển khai thực tế phải xác định vai trò phù hợp tổ chức, thỏa thuận liên thông và quy định áp dụng; không suy ra thẩm quyền pháp lý từ tên vai trò trong bảng.

## 4. Chụp danh sách nơi đã nhận trước khi lập kế hoạch điều chỉnh

### 4.1. Danh sách nơi nhận phải dựa trên lịch sử phát hành

Danh bạ đối tác hiện tại không đủ để biết ai đã nhận bản cũ. BA cần yêu cầu đối chiếu sổ phát hành, dấu vết tải bản sao và nhật ký kho trong phạm vi được phép. Mỗi dòng nơi nhận nên có:

- Mã bên nhận và mã điểm nhận đã được xác minh trong môi trường mô phỏng.
- Mã phiên bản thực sự từng phát hành cho bên đó; mã bản sao của họ nếu có.
- Bằng chứng lần phát hành trước, trạng thái xử lý đã biết và thời điểm ghi nhận.
- Quyền/mục đích chia sẻ đã áp dụng và kết quả kiểm tra quyền tại lần điều chỉnh.
- Người chịu trách nhiệm theo dõi, hạn xử lý theo thỏa thuận giả lập và bước tiếp theo.
- Phạm vi quản lý của bên nhận: kho chính, chỉ mục, bản xuất hoặc bản sao hạ nguồn đã khai báo.

“Không có trong danh bạ mới” không đồng nghĩa “chưa từng nhận”. Ngược lại, có tên trong danh bạ không phải lý do để phát hành dữ liệu cho một nơi chưa có căn cứ nhận.

### 4.2. Chốt phạm vi nhưng không làm đóng băng phát hiện mới

Tại lúc mở việc, lưu một ảnh chụp danh sách nơi nhận. Nếu sau đó phát hiện thêm một kho đã nhận bản cũ, bổ sung dòng có nguồn bằng chứng và người duyệt, không sửa lùi lịch sử để làm như danh sách ban đầu đã đầy đủ.

Nếu bên nhận A khai báo đã chuyển tiếp sang kho D, BA phải làm rõ D thuộc phạm vi A quản lý hay là một tổ chức độc lập. Giao trách nhiệm xác minh và căn cứ xử lý thích hợp. Không tự mở rộng chia sẻ sang D chỉ vì có một dòng ghi chú của A, và không coi biên nhận của A là biên nhận thay cho D khi chưa có quy ước đủ rõ.

### 4.3. Kiểm tra lại quyền ở thời điểm xử lý

Quyền nhận bản cũ không bảo đảm quyền nhận bản mới vẫn còn hiệu lực. Ví dụ, thỏa thuận hoặc phạm vi truy cập có thể đã thay đổi. Trong bài tập:

1. Nếu đủ quyền đúng mục đích và phạm vi, mới cho phép lập gói phát hành mô phỏng.
2. Nếu chưa rõ hoặc không đủ quyền, chuyển dòng đó thành `CHO_XU_LY_QUYEN`, chỉ rõ chủ việc và căn cứ còn thiếu; không kèm nội dung kết quả vào tác vụ phổ thông.
3. Người có thẩm quyền xác định cách xử lý tiếp theo theo quy chế phù hợp. Việc gửi cả một thông báo có thể tiết lộ thông tin cũng cần căn cứ, không chỉ riêng tệp đính kèm.

Thu hồi liên kết chỉ ngăn khả năng truy cập tiếp theo qua liên kết được quản lý đó. Nó không chứng minh bản đã tải xuống, bản in hoặc bản sao ở hệ thống khác đã bị thu hồi. Trạng thái phải phản ánh đúng giới hạn này.

## 5. Mô hình phiên bản và trạng thái đối soát

### 5.1. Không ghi đè bản đã phát hành như chưa từng tồn tại

Trong mô hình học tập, kết quả `KQ-M008` có bản `V1` đã phát hành. Bản `V2` chỉ có hiệu lực sau phê duyệt tại nguồn và liên kết rõ với `V1`. Nguồn lưu lý do điều chỉnh, người đề nghị, người duyệt, thời điểm phát hành và mã việc `DC-M008`. Bản cũ được giữ trong lịch sử theo quyền và chính sách lưu giữ phù hợp, với nhãn không còn là bản hiện hành.

Không gọi mọi thay đổi là “thay thế”. Phải phân biệt:

- **Thay thế:** bản mới trở thành bản hiện hành thay bản được chỉ định.
- **Bổ sung:** có tài liệu bổ sung gắn với bản trước; cần quy tắc hiển thị và sử dụng cùng nhau, không mặc nhiên hủy bản trước.
- **Ghi nhận phát hành sai đối tượng/ngữ cảnh:** cần quy trình xử lý sai lệch và quyền riêng, không sửa mã chủ thể âm thầm rồi phát hành lại.

Ca chính của bài chỉ dùng quan hệ **V2 thay thế V1**. Không thay đổi người bệnh hay nội dung chuyên môn trong bài tập.

HL7 FHIR R4 `DocumentReference` phân biệt trạng thái của tham chiếu tài liệu với trạng thái tài liệu, đồng thời mô tả quan hệ như `replaces` và `appends`. Đây là nguồn tham khảo để BA hỏi đúng về quan hệ giữa các tài liệu; không phải bằng chứng rằng nơi nhận đã xử lý việc thay thế. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

### 5.2. Tách trạng thái nguồn, truyền nhận và áp dụng

| Lớp trạng thái | Câu hỏi được trả lời | Ví dụ trong mô hình giả lập |
|---|---|---|
| Tại nguồn | Bản nào đã được phê duyệt và hiện hành? | `V2_DA_PHAT_HANH`, `V1_DA_DUOC_THAY_THE` |
| Tiếp nhận kỹ thuật | Điểm nhận có ghi nhận gói trao đổi không? | `DA_TIEP_NHAN_GOI` |
| Áp dụng nghiệp vụ | Đúng kho, đúng chủ thể và đúng bản cũ đã được xử lý chưa? | `DA_AP_DUNG_V2`, `CHO_DOI_CHIEU_DINH_DANH` |
| Ngoại lệ | Điều gì ngăn bước tiếp theo, ai chịu trách nhiệm? | `CHO_XU_LY_QUYEN`, `QUA_HAN_CHO_XAC_NHAN` |
| Việc đối soát tổng | Có còn dòng bắt buộc chưa được giải quyết không? | `DANG_DOI_SOAT`, `DONG_CO_NGOAI_LE_DUOC_DUYET` |

Các nhãn trên do bài tập đặt ra, không phải bộ mã FHIR. Không ánh xạ cơ học `DA_TIEP_NHAN_GOI` sang `DA_AP_DUNG_V2`.

Một biên nhận áp dụng hữu ích cần chỉ rõ nơi nhận, mã việc điều chỉnh, phiên bản nguồn được áp dụng, mã tài liệu đích, cách xử lý bản trước, thời điểm, người/hệ thống xác nhận và ngoại lệ còn lại. Trường hợp chỉ có bằng chứng tiếp nhận kỹ thuật thì giữ nguyên lớp trạng thái thấp hơn.

## 6. Luồng nghiệp vụ từ mở việc đến nghiệm thu

```mermaid
flowchart TD
    A[Mo viec dieu chinh gia lap] --> B[Xac minh ket qua va phien ban cu]
    B --> C[Phe duyet V2 tai nguon va luu lien ket V1]
    C --> D[Doi chieu danh sach tung noi da nhan]
    D --> E{Du quyen xu ly cho noi nhan?}
    E -- Chua du --> F[Ghi ngoai le quyen va giao chu viec]
    E -- Du --> G[Lap ban ghi phat hanh mo phong V2]
    G --> H{Loai bang chung nhan?}
    H -- Chi tiep nhan goi --> I[Cho xac nhan ap dung]
    H -- Da ap dung dung doi tuong --> J[Doi chieu V2 va trang thai V1]
    H -- Tu choi hoac khong khop --> K[Ghi ngoai le va giao xu ly]
    I --> H
    J --> L[Kiem tra toan bo dong noi nhan]
    F --> L
    K --> L
    L --> M{Con dong chua giai quyet?}
    M -- Co --> N[Giu viec dang doi soat]
    M -- Khong --> O[Nghiem thu theo bang chung va quy che]
```

### Bước 1. Mở và xác minh việc điều chỉnh

Đối chiếu kết quả logic, phiên bản đã phát hành, chủ thể, lượt khám, chỉ định và phạm vi điều chỉnh. Lưu lý do ở mức cần thiết; tránh đưa toàn bộ dữ liệu nhạy cảm vào nhãn công việc. Nếu định danh không khớp thì dừng nhánh phát hành và giao người có thẩm quyền xác minh, không chọn hồ sơ “gần giống nhất”.

### Bước 2. Phê duyệt bản mới tại nguồn

Người có thẩm quyền phê duyệt phiên bản mới theo quy trình đã xác lập. Hệ thống quản lý bản hiện hành tại nguồn và quan hệ với bản cũ. Đối soát bên nhận không được tạo một bản mới chưa duyệt để “sửa nhanh” cho kịp hạn.

### Bước 3. Lập kế hoạch riêng cho từng nơi nhận

Kiểm tra quyền, điểm nhận, bản cũ mà nơi đó từng nhận và phương thức chứng minh đã áp dụng. Một kho hỗ trợ thay thế bản chỉ mục có thể xử lý khác một kho lưu tài liệu bất biến. Yêu cầu nghiệp vụ phải mô tả kết quả mong muốn và bằng chứng chấp nhận, không ép giả định hai kho có cùng khả năng sửa dữ liệu.

### Bước 4. Ghi nhận lần phát hành mô phỏng

Mỗi dòng lưu mã việc, phiên bản, nơi nhận, mã lần phát hành và dấu vết người thực hiện. Gói dữ liệu chỉ có phạm vi cần thiết theo quyền. Các mã trong bài không phải địa chỉ thật và không dùng để kết nối hệ thống bên ngoài.

### Bước 5. Đối chiếu biên nhận

So sánh biên nhận với đúng dòng phát hành. Một biên nhận hợp lệ cho V1 không xác nhận V2. Biên nhận về một tài liệu khác hoặc không khớp chủ thể phải vào hàng chờ xác minh, không được tự hợp nhất theo tên.

### Bước 6. Theo dõi ngoại lệ đến cấp có thẩm quyền

Ngoại lệ phải có người chịu trách nhiệm, lý do, hạn xem xét theo giả định bài tập và bằng chứng cần bổ sung. Hết hạn là tín hiệu cần xử lý theo quy chế, không phải lý do tự gửi dữ liệu qua một kênh chưa được cho phép hoặc tự công nhận thành công.

### Bước 7. Nghiệm thu có phân loại

- **Đồng bộ đầy đủ trong phạm vi đã xác minh:** mọi dòng bắt buộc có bằng chứng áp dụng đúng bản và xử lý bản cũ phù hợp; không còn nơi nhận chưa được làm rõ.
- **Đóng có ngoại lệ được duyệt:** chỉ dùng khi quy chế cho phép; ghi ngoại lệ, người phê duyệt, phạm vi chưa đồng bộ và việc còn phải theo dõi. Nhãn này không mang nghĩa tất cả nơi nhận đã cập nhật.
- **Đang đối soát:** còn dòng chưa đủ bằng chứng hoặc chưa có quyết định xử lý hợp lệ.

Việc mở lại phải liên kết quyết định đóng trước đó. Không xóa quyết định cũ để che việc phát hiện thêm bản sao.

## 7. Hồ sơ bằng chứng tối thiểu và xử lý sự kiện lặp

### 7.1. Ba nhóm bằng chứng cần tách

| Nhóm | Nội dung cần chứng minh | Ví dụ giả lập |
|---|---|---|
| Nguồn gốc phiên bản | Ai tạo/duyệt V2, V2 dựa trên bản nào, quan hệ thay thế là gì | `V2 replaces V1`, phê duyệt `PD-M008` |
| Phát hành và áp dụng | Nơi nào được phép nhận, đã phát hành bản nào, bên đó thực sự áp dụng ra sao | Biên nhận `BN-A-V2` của `DT-MO-A` |
| Dấu vết truy cập và thao tác | Ai xem, xuất, đổi trạng thái; thành công hay bị từ chối | Vai trò điều phối xem metadata, không được tải nội dung |

FHIR R4 `Provenance` mô tả hoạt động và tác nhân liên quan đến việc hình thành hoặc sửa một phiên bản tài nguyên. `AuditEvent` phục vụ ghi nhận sự kiện kiểm toán. Hai khía cạnh này giúp BA phân biệt “bản mới hình thành thế nào” với “ai đã thao tác với hồ sơ”; không thay thế được bằng chứng áp dụng ở nơi nhận. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 7.2. Đề xuất bản ghi đối soát, không phải thông điệp tích hợp chuẩn

```text
Mã việc: DC-M008
Kết quả nguồn: CS-MO-0 / KQ-M008
Phiên bản cũ: V1
Phiên bản mới: V2
Quan hệ đã duyệt: V2 thay thế V1
Nơi nhận mô phỏng: DT-MO-A
Mã tài liệu tại nơi nhận: TL-A-208
Quyền tại thời điểm xử lý: Đủ quyền, theo căn cứ giả lập Q-M008-A
Mã phát hành mô phỏng: PH-M008-A-V2
Biên nhận mô phỏng: BN-A-V2
Lớp bằng chứng: Áp dụng nghiệp vụ
Trạng thái bản cũ tại nơi nhận: Lịch sử, không còn hiện hành
Người chịu trách nhiệm đối soát: VAI-TRO-DOI-SOAT-MO
```

Không đặt tên người bệnh, nội dung kết quả hoặc thông tin tài chính chi tiết vào mọi bản ghi chỉ để tiện tìm kiếm. Vai trò theo dõi trạng thái có thể chỉ cần metadata trong phạm vi được cấp, còn quyền đọc nội dung là quyền riêng.

### 7.3. Lặp lại và sai thứ tự không làm thay đổi sự thật nghiệp vụ

- Hai lần thử phát hành mô phỏng cho cùng việc, cùng nơi nhận và cùng V2 phải được gắn với một yêu cầu nghiệp vụ; lịch sử lần thử vẫn được giữ. Không tạo hai khoản phí hoặc hai bản hiện hành chỉ vì thao tác lặp.
- Một phản hồi V1 đến sau phản hồi V2 được lưu cho đúng lịch sử V1, không kéo trạng thái hiện hành về V1.
- Nếu nguồn đã có V3, việc của V2 không được tự báo “mọi nơi đang ở bản mới nhất”. Phải liên kết với việc V3 và đối chiếu trạng thái thực tế theo từng phiên bản.
- Nếu nơi nhận đã xử lý V3 rồi mới thấy yêu cầu V2, người đối soát cần bằng chứng đúng mã và chuỗi phiên bản. Không yêu cầu ghi đè V3 bằng V2 để làm xanh bảng theo dõi.
- Đứt quãng trạng thái không được giải quyết bằng suy đoán: thiếu biên nhận là thiếu bằng chứng, không tự hiểu là thất bại hoặc thành công hoàn toàn.

Đây là các quy tắc yêu cầu nghiệp vụ để thảo luận; bài không xây dựng giao thức, mã kết nối hay công cụ thao tác hệ thống.

## 8. Sản phẩm mẫu: V2 đã phát hành nhưng ba nơi nhận chưa cùng trạng thái

### 8.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-MO-0` có hồ sơ `NB-M008`, lịch hẹn `LH-M008`, lượt khám `LK-M008`, chỉ định `CD-M008` và kết quả logic `KQ-M008`. Nội dung kết quả là ký hiệu giả lập, không có thông số hay hướng dẫn chuyên môn.

Bản V1 đã phát hành tới ba bên nhận mô phỏng. Người có thẩm quyền tại nguồn duyệt bản V2 theo hồ sơ `PD-M008` để thay V1 vì một sai lệch mô tả hành chính. Chủ thể, lượt khám và chỉ định không đổi. Nhật ký phát hành trước đó ghi đủ ba nơi dưới đây:

| Nơi nhận | Bản cũ có bằng chứng đã nhận | Trạng thái quyền lúc đối soát V2 | Bằng chứng mới tại thời điểm T1 |
|---|---|---|---|
| Đối tác `DT-MO-A` | V1, tài liệu `TL-A-208` | Đủ quyền theo `Q-M008-A` | `BN-A-V2`: đã áp dụng V2 và đánh dấu V1 là lịch sử |
| Kho `KHO-MO-B` | V1, tài liệu `TL-B-306` | Đủ quyền theo `Q-M008-B` | `BN-B-TN`: mới tiếp nhận gói V2, chưa xác nhận áp dụng |
| Kho `KHO-MO-C` | V1, tài liệu `TL-C-409` | Quyền nhận nội dung V2 không còn hiệu lực | Chưa lập gói V2; có việc ngoại lệ `NG-C-008` |

Các ký hiệu T1, T2 chỉ là thứ tự quan sát trong bài tập. Hạn xử lý do quy chế mô phỏng quy định, không phải thời hạn pháp luật hoặc cam kết của tổ chức thật.

Kho C đã giữ V1 trong phạm vi một quan hệ chia sẻ cũ. Quyền hiện tại không đủ để nhận V2; người quản trị quyền phải làm rõ cách quản lý bản cũ theo căn cứ áp dụng. Không giả định rằng chỉ cần ngừng quyền truy cập là dữ liệu trong kho C tự biến mất.

### 8.2. Phân loại đúng tại T1

1. **Nguồn:** V2 đã phát hành hợp lệ tại `CS-MO-0`; V1 không còn là bản hiện hành ở nguồn.
2. **A:** đủ bằng chứng áp dụng V2 trong phạm vi kho được xác nhận. Cần giữ mã tài liệu đích và bằng chứng xử lý V1.
3. **B:** mới có tiếp nhận kỹ thuật, vẫn chờ đối soát áp dụng; không được đánh dấu đã cập nhật.
4. **C:** ngoại lệ quyền, không phát hành nội dung V2. Việc `NG-C-008` có chủ việc là vai trò quản trị quyền giả lập.
5. **Việc tổng:** `DANG_DOI_SOAT`, vì B thiếu bằng chứng áp dụng và C chưa có quyết định xử lý ngoại lệ.

Tỷ lệ “đã phát hành mô phỏng” là 2/3 nơi trong danh sách, nhưng không được đọc thành 2/3 đã áp dụng. Số nơi có bằng chứng áp dụng V2 tại T1 là **1/3**; có hai dòng còn phải giải quyết với nguyên nhân khác nhau. Không loại C khỏi mẫu số chỉ để tạo tỷ lệ đẹp.

### 8.3. Diễn biến giả lập tại T2

B bổ sung `BN-B-V2`, khớp `KQ-M008/V2`, đúng chủ thể và `TL-B-306`; bản V1 chỉ còn trong lịch sử được quản lý. Dòng B được chuyển thành đã áp dụng. Nguồn lúc này vẫn là V2, chưa có V3.

C chưa được phép nhận V2. Vai trò có thẩm quyền của bài tập đã phê duyệt phương án ngoại lệ `QD-NG-C-008`, ghi rõ V1 ở C chưa có bằng chứng thay thế, không được báo kho C đã đồng bộ; vai trò quản trị quyền tiếp tục theo dõi việc quản lý bản cũ. Quy chế giả lập cho phép kết thúc hồ sơ phát hành với ngoại lệ này nhưng bắt buộc giữ tác vụ quản trị quyền riêng còn mở.

Kết luận tại T2:

- Nơi có bằng chứng áp dụng V2: **2/3**.
- Nơi chưa đồng bộ V2: **1/3**, có quyết định ngoại lệ và tác vụ tiếp tục theo dõi.
- Hồ sơ phát hành `DC-M008`: có thể là `DONG_CO_NGOAI_LE_DUOC_DUYET` theo đúng quy chế giả lập, **không phải đồng bộ đầy đủ**.
- Tác vụ `NG-C-008`: vẫn mở theo quyết định; không được mất người phụ trách hoặc hạn xem xét chỉ vì hồ sơ phát hành đã đóng có điều kiện.

Nếu quy chế không cho phép đóng có ngoại lệ, `DC-M008` phải tiếp tục ở trạng thái đang đối soát. Bằng chứng được giữ nguyên; chỉ cách kết thúc việc phụ thuộc quy chế.

### 8.4. Tài chính: bản điều chỉnh không tự sinh dịch vụ, hoàn tiền hoặc quyền lợi mới

Với `CD-M008`, dữ liệu viện phí mô phỏng trước và sau lần điều chỉnh:

| Khoản | Trước điều chỉnh | Sau điều chỉnh hành chính |
|---|---:|---:|
| Giá trị dịch vụ | 900.000 đồng | 900.000 đồng |
| Người bệnh chịu | 300.000 đồng | 300.000 đồng |
| Bên bảo hiểm giả lập chịu theo phân bổ đã duyệt | 600.000 đồng | 600.000 đồng |
| Đã thu người bệnh | 300.000 đồng | 300.000 đồng |
| Đã nhận từ bên bảo hiểm giả lập | 450.000 đồng | 450.000 đồng |
| Phải thu bên bảo hiểm còn lại | 150.000 đồng | 150.000 đồng |
| Tiền đã nhận tổng cộng | 750.000 đồng | 750.000 đồng |
| Hoàn tiền do lần điều chỉnh này | 0 đồng | 0 đồng |

Kiểm tra: 300.000 + 600.000 = 900.000; 450.000 + 150.000 = 600.000; 750.000 + 150.000 = 900.000. Đây là số liệu bài tập, không mô tả quy tắc chi trả bảo hiểm thực tế.

Không gửi toàn bộ viện phí cho kho kết quả nếu kho không có quyền hoặc nhu cầu nhận. Nếu một quyết định tài chính riêng thay đổi khoản phải thu, quản lý chứng từ và đối soát riêng, liên kết tới việc điều chỉnh mà không viết lại lịch sử thu tiền.

### 8.5. Bộ đầu ra nghiệm thu của ca DC-M008

Bảng dưới là sản phẩm hành chính hoàn chỉnh cho phạm vi ba nơi nhận đã xác minh. Mỗi dòng vẫn liên kết tới bằng chứng quyền, lịch sử phát hành và chuỗi `CS-MO-0/KQ-M008: V2 thay thế V1`; không cần sao chép nội dung kết quả vào bảng.

| Nơi nhận / tài liệu đích | Quyền nhận V2 | Kết luận tại T1 | Bằng chứng và kết luận tại T2 | Chủ việc / việc tiếp theo |
|---|---|---|---|---|
| `DT-MO-A` / `TL-A-208` | Đủ, `Q-M008-A` | Đã áp dụng V2, `BN-A-V2` | Giữ đã áp dụng V2; V1 là lịch sử trong kho đã xác nhận | Điều phối đối soát lưu liên kết bằng chứng; không tự chứng nhận bản in ngoài phạm vi |
| `KHO-MO-B` / `TL-B-306` | Đủ, `Q-M008-B` | Chờ áp dụng; `BN-B-TN` chỉ chứng minh tiếp nhận | `BN-B-V2` khớp đối tượng/V2, xác nhận V1 là lịch sử; chuyển đã áp dụng V2 | Điều phối đối soát ghi chuyển trạng thái kèm bằng chứng mới |
| `KHO-MO-C` / `TL-C-409` | Không còn đủ quyền | Chờ xử lý quyền, chưa lập gói V2 | Chưa đồng bộ V2; `QD-NG-C-008` duyệt ngoại lệ, không thay thế bằng chứng áp dụng | Quản trị quyền giữ `NG-C-008` mở, lưu hạn xem xét theo quyết định và căn cứ quản lý V1 |

**Phiếu kết thúc:** `DC-M008` có đầu vào là phê duyệt `PD-M008`, danh sách ba nơi nhận và quyền theo từng dòng; đầu ra T2 là **2/3 đã áp dụng V2, 1/3 chưa đồng bộ**, đóng có ngoại lệ theo quy chế giả lập. Người nghiệm thu lưu phạm vi bằng chứng A/B và quyết định C, đồng thời xác nhận `NG-C-008` còn chủ việc, hạn xem xét và kết quả cần bổ sung. Nếu thiếu một điều kiện này hoặc quy chế không cho đóng có ngoại lệ, hồ sơ vẫn `DANG_DOI_SOAT`. Sổ viện phí vẫn ghi 900.000 đồng, người bệnh chịu 300.000 đồng, bảo hiểm giả lập chịu 600.000 đồng, đã nhận 750.000 đồng và còn phải thu 150.000 đồng; không có khoản hoàn do V2.

**Bốn điểm phân tích thiết kế:**

1. **Một dòng cho một nơi nhận:** A và B có mã đích khác nhau và có thể cập nhật ở các thời điểm khác nhau; một cờ thành công chung sẽ che khuất C hoặc B chưa áp dụng.
2. **Tách bằng chứng tiếp nhận và áp dụng:** giữ `BN-B-TN` lẫn `BN-B-V2` để giải thích vì sao B chưa đạt tại T1 nhưng đạt tại T2, thay vì ghi đè mất lịch sử.
3. **Tách đóng hồ sơ khỏi đóng tác vụ quyền:** ngoại lệ C không cho phép phát hành V2 hay tuyên bố đã thu hồi V1; tác vụ còn mở bảo đảm trách nhiệm không biến mất sau quyết định kết thúc có điều kiện.
4. **Giữ các đối tượng tài chính và định danh độc lập:** sửa mô tả hành chính không phải gộp hồ sơ, sửa lịch hẹn, tạo chỉ định hay duyệt hoàn tiền; mỗi thay đổi khác cần căn cứ riêng và liên kết đúng đối tượng.

**Nhánh biên để kiểm thử đầu ra:** sau T2, một biên nhận V1 của A đến muộn chỉ bổ sung lịch sử V1 và thời điểm nhận, không hạ trạng thái đã áp dụng V2. Nếu đồng thời phát hiện kho D từng nhận V1, phải bổ sung D với căn cứ đã xác minh và mở lại hoặc lập việc liên kết theo quy chế; kết luận 2/3 cũ chỉ phản ánh ảnh chụp phạm vi trước đó, không được tiếp tục dùng như kết luận hiện tại cho bốn nơi.

## 9. Lỗi thường gặp và cách sửa

Mỗi dòng đối chiếu một cách làm sai, hệ quả và cách sửa có thể kiểm chứng. Các tình huống đều dùng nơi nhận và biên nhận mô phỏng.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đánh dấu B đã áp dụng chỉ từ chữ “thành công” không có phiên bản | Nhầm thành công tiếp nhận với áp dụng | Giữ chờ xác minh lớp bằng chứng, phiên bản và mã tài liệu đích |
| Công nhận biên nhận khớp tên dù không khớp hồ sơ đã ánh xạ | Liên kết kết quả sai người | Chặn công nhận áp dụng; giao xác minh định danh, không tự ghép |
| Tự gộp hai hồ sơ nghi trùng trong lúc sửa kết quả | Việc điều chỉnh trở thành gộp hồ sơ không được duyệt | Giữ nguyên định danh nguồn, tách việc gộp và yêu cầu phê duyệt có lưu vết |
| Xóa một lượt chỉ vì hai lịch hẹn trùng thời gian | Đồng nhất lịch hẹn với lượt đã tạo kết quả, làm mất liên kết bản đã phát hành | Xử lý lịch hẹn riêng; xác minh lượt/chỉ định đã thực sự tạo kết quả |
| Đếm hai lần áp dụng khi B gửi lặp biên nhận cùng V2 | Tạo số nơi áp dụng hoặc số bản hiện hành lớn hơn thực tế | Gắn về cùng dòng đối soát; giữ lịch sử tiếp nhận lặp |
| Tuyên bố đã thu hồi mọi bản sao của A chỉ vì thay tệp trên cổng | Bỏ qua bản tải xuống hoặc bản in ngoài phạm vi kiểm soát | Ghi giới hạn kiểm soát; trách nhiệm quản lý bản sao phải được xác minh |
| Lập gói V2 cho C bằng quyền đã hết | Tiếp tục phát hành dữ liệu khi chưa đủ căn cứ hiện tại | Giữ ngoại lệ quyền và chờ quyết định có thẩm quyền |
| Giữ nguyên kết luận hoàn tất dù phát hiện kho D từng nhận V1 | Báo cáo không còn phản ánh phạm vi thật | Mở lại hoặc tạo việc liên kết theo quy chế; giữ lịch sử quyết định cũ |
| Cộng tiền hoàn của dịch vụ khác vào việc sửa tài liệu | Gộp nhầm các chỉ định/chứng từ độc lập, sai viện phí từng bên chịu | Liên kết đúng chỉ định/chứng từ của dịch vụ hủy; không cộng ca độc lập |
| Dùng quyền kết thúc tác vụ để tự xác nhận thay đối tác | Bảng xanh nhưng không có bằng chứng áp dụng | Người nghiệm thu chỉ kết luận trong phạm vi chứng cứ; ghi rõ ngoại lệ |

**Nhánh độc lập về hủy dịch vụ:** giả sử chỉ định khác `CD-HUY-MO` có giá 200.000 đồng, người bệnh đã trả đủ, sau đó được duyệt hủy và hoàn 200.000 đồng. Nhánh đó có chứng từ hoàn riêng và tiền thu ròng bằng 0. Nó không làm thay đổi các số 900.000/300.000/600.000 của `CD-M008`, và không tạo nghĩa vụ phát hành V3 cho `KQ-M008` nếu không có quyết định điều chỉnh kết quả liên quan. Bài không mô tả cách thực hiện dịch vụ hay thao tác hoàn tiền thật.

## 10. Viết tiêu chí chấp nhận theo sự thật quan sát được

Các ví dụ sau là tiêu chí cho môi trường học tập với dữ liệu và biên nhận giả lập:

1. **Đúng đối tượng:** khi đề nghị thay V1 bằng V2 của `KQ-M008`, hồ sơ đối soát giữ đúng `NB-M008`, `LK-M008`, `CD-M008`; dữ liệu không khớp phải thành ngoại lệ trước phát hành.
2. **Đúng quyền:** khi C không đủ quyền nhận V2, không có gói nội dung V2 cho C; có bản ghi ngoại lệ, người phụ trách và bước xem xét tiếp theo.
3. **Đủ bằng chứng:** khi B chỉ có `BN-B-TN`, dòng B không được tính là đã áp dụng V2.
4. **Không thoái lui phiên bản:** khi biên nhận V1 đến sau `BN-A-V2`, A vẫn được ghi nhận đã áp dụng V2; biên nhận V1 chỉ bổ sung lịch sử liên quan.
5. **Không bỏ sót nơi nhận:** khi bổ sung kho D đã từng nhận V1, bảng đối soát phải lưu căn cứ bổ sung và xem lại kết luận hoàn tất.
6. **Giữ lịch sử:** V1 vẫn truy vết được theo quyền với quan hệ đã được thay thế, không tiếp tục được hiển thị như bản hiện hành tại những nơi đã xác nhận áp dụng V2.
7. **Không tự đổi tài chính:** khi chỉ điều chỉnh mô tả hành chính, không sinh thêm chỉ định, khoản thu, khoản hoàn hay yêu cầu bảo hiểm mới.
8. **Đóng việc trung thực:** báo cáo T2 thể hiện 2/3 đã áp dụng, 1/3 ngoại lệ được duyệt và tác vụ quản trị quyền còn mở, không ghi 100% đồng bộ.
9. **Quyền xem phù hợp:** vai trò điều phối chỉ có quyền theo dõi metadata không thể xem hoặc xuất nội dung ngoài phạm vi được cấp; dấu vết quyết định quyền được giữ.
10. **Không vượt môi trường giả lập:** bộ dữ liệu học tập không chứa địa chỉ nhận thật, thông tin người bệnh thật hoặc hành động liên hệ bên ngoài.

## Bài thực hành

Sáu bài dưới đây độc lập, dùng dữ liệu hành chính giả lập và không nối với ca `DC-M008` hoặc cộng tiền giữa các bài. Biên nhận, vai trò và mã kho chỉ dùng trên giấy; không liên hệ nơi nhận hoặc thao tác hệ thống thật.

### Bài 1. Phân loại bằng chứng theo từng nơi nhận

**Đầu vào:** việc `DC-BT1` của `KQ-BT1`, V2 đã được duyệt thay V1; ba kho `MO-X1`, `MO-Y1`, `MO-Z1` đều từng nhận V1. X1 và Y1 có quyền nhận V2; Z1 hết quyền, chưa có quyết định ngoại lệ. X1 có biên nhận đúng chủ thể, đúng tài liệu đích, áp dụng V2 và giữ V1 là lịch sử; Y1 chỉ báo đã nhận gói V2. Vai trò điều phối chịu trách nhiệm bằng chứng X1/Y1, quản trị quyền chịu trách nhiệm Z1. Không có nơi nhận khác trong phạm vi đã xác minh.

**Đầu ra:** lập bảng ba dòng gồm phiên bản trước/mục tiêu, quyền, lớp bằng chứng, trạng thái, chủ việc và bước tiếp theo; tính tỷ lệ đã áp dụng và kết luận việc tổng có được đóng hay chưa.

### Bài 2. Quyền cũ và bản sao cũ

**Đầu vào:** `MO-C2` đã nhận V1 của `KQ-BT2` theo căn cứ giả lập hết hiệu lực. V2 đã được duyệt tại nguồn nhưng C2 chưa đủ quyền nhận nội dung; cách quản lý V1 ở C2 chưa được quyết định. Điều phối viên chỉ được xem metadata tối thiểu của việc `DC-BT2`; quyền duyệt chia sẻ thuộc vai trò quản trị quyền. Một trường đề xuất trong bảng chung là “đính kèm toàn bộ V2 để tiện xem xét”.

**Đầu ra:** viết bốn quy tắc chấp nhận về lập gói V2, nội dung bảng chung, người quyết định và bằng chứng quản lý V1; nêu vì sao quyền từng nhận V1 không đủ cho lần này. Không tự đặt kết quả phê duyệt còn thiếu.

### Bài 3. Biên nhận lặp và sai thứ tự

**Đầu vào:** việc `DC-BT3` ban đầu theo dõi V2 thay V1 của `KQ-BT3`; tại kho `MO-R3` đã có biên nhận hợp lệ `BN-R3-V2`. Sau đó nguồn duyệt V3 và mở việc liên kết `DC-BT3-V3`; R3 xác nhận đã áp dụng V3 và giữ V2 trong lịch sử. Lần lượt đến thêm: một bản sao của `BN-R3-V2`, một biên nhận V1 đến muộn, và phản hồi “thành công” không chỉ rõ kết quả/phiên bản. Các sự kiện chỉ là dữ liệu bài tập.

**Đầu ra:** lập ba dòng quyết định xử lý tương ứng, ghi lịch sử nào được bổ sung, có được đổi bản đã xác nhận ở R3 hay không; nêu trạng thái mà việc V2 được phép báo so với việc V3. Không coi chuỗi chữ “thành công” là bằng chứng khớp đối tượng.

### Bài 4. Tách đối soát khỏi gộp hồ sơ và sửa lịch

**Đầu vào:** `KQ-BT4/V2` thuộc `NB-A4/LK-A4/CD-A4`. Kho `MO-R4` trả biên nhận có mã chủ thể `NB-B4`, tên hiển thị giống `NB-A4`; hai hồ sơ đang bị nghi trùng nhưng chưa xác minh/phê duyệt gộp. Có hai lịch hẹn `LH-A4`, `LH-B4` trùng khung giờ; chưa có bằng chứng lịch B4 đã tạo lượt hoặc chỉ định nào. Điều phối không có quyền gộp, đổi chủ thể hay sửa nội dung nguồn.

**Đầu ra:** nêu ba việc cần tách, dữ kiện/phê duyệt cần có trước khi đổi ánh xạ, và một tiêu chí chấp nhận ngăn công nhận nhầm biên nhận. Chỉ đề xuất yêu cầu nghiệp vụ, không thực hiện gộp hoặc xóa đối tượng.

### Bài 5. Đối chiếu viện phí khi chỉ sửa hành chính

**Đầu vào:** `CD-BT5` có giá 1.200.000 đồng; người bệnh chịu và đã trả 400.000 đồng; bên bảo hiểm giả lập chịu 800.000 đồng, đã trả 500.000 đồng. V2 của kết quả liên quan chỉ sửa mô tả hành chính, không có quyết định đổi viện phí. Một chỉ định độc lập `CD-HUY-BT5` giá 250.000 đồng đã thu đủ từ người bệnh, được duyệt hủy và hoàn đủ 250.000 đồng với chứng từ riêng.

**Đầu ra:** tính tiền đã nhận, khoản bảo hiểm còn phải thu và tiền hoàn do điều chỉnh của `CD-BT5`; tính tiền thu ròng của nhánh hủy riêng. Nêu ba nhóm bằng chứng phải kiểm tra nếu sau đó có một yêu cầu hoàn cho chính `CD-BT5`, không suy ra từ V2.

### Bài 6. Đóng có ngoại lệ rồi phát hiện thêm nơi nhận

**Đầu vào:** `DC-BT6` theo dõi `KQ-BT6/V2` thay V1, ban đầu có hai nơi đã xác minh: `MO-X6` có bằng chứng áp dụng V2 và quản lý V1 là lịch sử; `MO-Y6` không còn quyền nhận V2, có quyết định `QD-Y6` duyệt ngoại lệ và tác vụ quyền `NG-Y6` còn mở. Quy chế giả lập cho phép đóng có ngoại lệ nếu quyết định ghi rõ phạm vi chưa đồng bộ, chủ việc, hạn xem xét và bằng chứng còn cần. Các trường này đã đủ, người nghiệm thu đã chấp thuận. Sau khi đóng, sổ phát hành bổ sung chứng minh `MO-D6` cũng từng nhận V1; quyền hiện tại và trạng thái áp dụng của D6 chưa rõ, chỉ có quyền xem metadata tối thiểu để đối soát.

**Đầu ra:** viết kết luận ban đầu tối đa bốn câu và kết luận sau phát hiện D6 tối đa bốn câu; nêu tỷ lệ có bằng chứng áp dụng, cách giữ lịch sử quyết định cũ và việc nào tiếp tục mở. Không tự phát hành nội dung cho D6.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.**

| Kho | Bản trước → mục tiêu | Quyền / bằng chứng | Trạng thái | Chủ việc / bước tiếp theo |
|---|---|---|---|---|
| X1 | V1 → V2 | Đủ quyền; áp dụng đúng V2 và xử lý V1 | Đã áp dụng V2 | Điều phối lưu mã bằng chứng và tài liệu đích |
| Y1 | V1 → V2 | Đủ quyền; chỉ tiếp nhận gói | Chờ xác nhận áp dụng | Điều phối đối chiếu bằng chứng đúng chủ thể, V2, tài liệu đích và xử lý V1 |
| Z1 | V1 → V2 | Hết quyền; chưa có quyết định ngoại lệ | Chờ xử lý quyền | Quản trị quyền ghi căn cứ còn thiếu và bước xem xét; không lập gói nội dung |

Tỷ lệ đã áp dụng là **1/3**. Việc tổng còn đang đối soát vì Y1 chưa đủ bằng chứng và Z1 chưa được xử lý hợp lệ; việc phát hành hai gói không thể thay cho ba kết luận áp dụng.

**Bài 2.** (1) Khi chưa đủ quyền hiện tại, không có gói nội dung V2 cho C2. (2) Bảng chung chỉ giữ metadata được phép, không đính kèm toàn bộ V2 vì quyền theo dõi việc không phải quyền đọc tài liệu. (3) Quản trị quyền được phân công xem xét căn cứ/mục đích/phạm vi, còn điều phối không tự phê duyệt. (4) V1 tại C2 phải có nhiệm vụ theo dõi và bằng chứng quản lý theo quyết định có thẩm quyền; không đánh dấu đã xóa hoặc thay thế chỉ vì quyền chia sẻ hết hiệu lực. Quyền cũ chỉ giải thích lần nhận cũ, không chứng minh căn cứ chia sẻ cho lần mới.

**Bài 3.**

| Sự kiện đến muộn | Lịch sử / việc tiếp theo | Bản đã xác nhận ở R3 |
|---|---|---|
| Bản sao `BN-R3-V2` | Liên kết về bằng chứng V2 đã có; lưu sự kiện nhận lặp, không đếm thêm một nơi áp dụng | Giữ V3 |
| Biên nhận V1 | Lưu ở lịch sử V1 đúng đối tượng, không dùng để đảo kết luận V2/V3 | Giữ V3 |
| “Thành công” không có mã kết quả/phiên bản | Hàng chờ xác minh; chưa gắn làm bằng chứng áp dụng cho V2 hoặc V3 | Giữ V3 đã có bằng chứng riêng |

Việc V2 được phép nêu “R3 đã áp dụng V2 tại mốc đã xác nhận, sau đó có việc V3 liên kết”, không tuyên bố V2 đang là bản mới nhất. Việc V3 giữ bằng chứng riêng cho V3; tách lịch sử các lần áp dụng mới giải thích đúng hiện trạng mà không làm mất chuỗi phiên bản.

**Bài 4.** Tách (a) đối soát biên nhận sai định danh, (b) xác minh/phê duyệt gộp hồ sơ và (c) xử lý xung đột lịch hẹn. Trước đổi ánh xạ cần bằng chứng xác minh danh tính trong phạm vi được phép, quyết định gộp/ánh xạ đúng thẩm quyền, danh sách đối tượng liên quan và dấu vết quan hệ trước–sau; chưa có thì giữ nguyên chủ thể nguồn. Không xóa lượt chỉ vì trùng lịch, bởi lịch B4 chưa chứng minh có lượt/chỉ định tương ứng. Tiêu chí: **Cho trước** nguồn là `NB-A4/LK-A4/CD-A4` và biên nhận là `NB-B4` chưa có ánh xạ duyệt, **khi** rà soát, **thì** không công nhận đã áp dụng, giữ ngoại lệ định danh có chủ việc. Cùng tên chỉ là dấu hiệu cần xác minh, không phải quyền tự gộp.

**Bài 5.** Với `CD-BT5`: đã nhận = 400.000 + 500.000 = **900.000 đồng**; bảo hiểm còn phải thu = 800.000 − 500.000 = **300.000 đồng**; hoàn do bản V2 = **0 đồng**. Đối chiếu: 400.000 + 800.000 = 1.200.000 và 900.000 + 300.000 = 1.200.000. Nhánh `CD-HUY-BT5` có thu ròng = 250.000 − 250.000 = **0 đồng**, không cộng vào chỉ định chính. Nếu có yêu cầu hoàn `CD-BT5`, kiểm tra (1) căn cứ nghiệp vụ và đúng chỉ định, (2) quyết định được duyệt và phân bổ trách nhiệm từng bên, (3) chứng từ thu/hoàn, người nhận, số tiền và đối chiếu công nợ liên quan. V2 tự nó không phải một trong các quyết định tài chính đó.

**Bài 6.** Kết luận ban đầu có thể là: “Có bằng chứng áp dụng V2 tại X6, tức **1/2** nơi đã xác minh. Y6 chưa đồng bộ, có `QD-Y6` và tác vụ `NG-Y6` còn mở. `DC-BT6` đóng có ngoại lệ theo quy chế, không phải đồng bộ đầy đủ.” Sau phát hiện mới: “Bổ sung D6 cùng căn cứ sổ phát hành; tỷ lệ hiện có bằng chứng áp dụng là **1/3**, không phải tỷ lệ được phép suy đoán cho các dòng chưa rõ. Mở lại `DC-BT6` hoặc tạo việc liên kết theo quy chế, giữ nguyên quyết định đóng và ảnh chụp phạm vi hai nơi trước đó. D6 chờ xác minh quyền và bằng chứng áp dụng với chủ việc được giao; chưa phát hành nội dung. `NG-Y6` vẫn mở theo quyết định cũ.” Lịch sử cũ đúng cho phạm vi cũ nhưng không bao phủ nơi nhận mới, nên không được sửa lùi hoặc giữ báo cáo hoàn tất như chưa có D6.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thay bản hiện hành tại nguồn không đủ chứng minh các kho bên nhận đã cập nhật?
2. Biên nhận tiếp nhận kỹ thuật khác biên nhận áp dụng nghiệp vụ ở những dữ kiện nào?
3. Quan hệ “bổ sung” khác “thay thế” như thế nào khi quản lý bản cũ?
4. Vì sao một mẫu số loại hết các nơi hết quyền có thể làm sai báo cáo điều chỉnh?
5. Provenance và AuditEvent trả lời hai nhóm câu hỏi nào; có thay được biên nhận áp dụng không?
6. Thu hồi một liên kết được quản lý có chứng minh mọi bản in và bản tải xuống đã biến mất không? Vì sao?
7. Vì sao quyền đóng hồ sơ đối soát không đồng nghĩa quyền gộp hồ sơ người bệnh hoặc duyệt hoàn tiền?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Nguồn và từng kho có trạng thái riêng; nguồn chỉ chứng minh bản được duyệt/phát hành tại nguồn. Muốn kết luận nơi nhận đã cập nhật phải đối chiếu đúng kho, phiên bản, chủ thể, mã tài liệu đích và xử lý bản cũ.
2. Tiếp nhận kỹ thuật chỉ xác nhận gói được ghi nhận ở điểm nhận. Áp dụng nghiệp vụ còn phải chỉ rõ tài liệu/phiên bản đã áp dụng, đối tượng phù hợp, cách quản lý bản trước và phạm vi xác nhận; một chữ “thành công” không có những thông tin này chưa đủ.
3. Thay thế làm bản mới trở thành bản hiện hành theo quan hệ đã duyệt, còn bản cũ giữ lịch sử phù hợp. Bổ sung gắn thêm tài liệu vào bản trước và cần quy tắc dùng cùng nhau, không mặc nhiên làm bản trước hết hiện hành.
4. Nơi hết quyền vẫn có thể đang giữ bản cũ và là một ngoại lệ cần quản lý. Loại họ chỉ để tăng tỷ lệ sẽ che khuất phạm vi chưa đồng bộ; báo cáo có thể tách nhóm đủ quyền nhưng vẫn phải giữ tổng phạm vi và ngoại lệ rõ ràng.
5. Provenance giúp truy vết bản hình thành/sửa đổi từ hoạt động, tác nhân và đối tượng nào; AuditEvent ghi nhận sự kiện kiểm toán như truy cập hoặc thao tác. Chúng không tự chứng minh bên nhận đã áp dụng đúng V2, nên không thay bằng chứng áp dụng cụ thể của nơi nhận.
6. Không. Thu hồi liên kết chỉ giới hạn truy cập tiếp theo qua liên kết đó; bản đã tải hoặc bản in có phạm vi quản lý khác, cần bằng chứng xử lý và giới hạn trách nhiệm riêng.
7. Đây là các quyết định tác động lên các đối tượng và trách nhiệm khác nhau. Người nghiệm thu chỉ kết luận trong phạm vi bằng chứng; gộp định danh và hoàn tiền cần căn cứ, thẩm quyền và dấu vết riêng để tránh thay đổi chủ thể hoặc viện phí ngoài phạm vi điều chỉnh tài liệu.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu được kết quả logic, phiên bản cũ/mới, chủ thể, lượt khám và chỉ định; không dùng tên hiển thị làm khóa duy nhất.
- [ ] Có phê duyệt tại nguồn và quan hệ thay thế/bổ sung rõ ràng; bản cũ vẫn truy vết theo quyền và chính sách phù hợp.
- [ ] Danh sách nơi nhận lấy từ lịch sử phát hành được phép xem, có mã tài liệu đích, phạm vi bản sao và căn cứ bổ sung dòng mới.
- [ ] Kiểm tra quyền, mục đích và phạm vi tại lần điều chỉnh; dòng thiếu quyền không có gói nội dung hoặc đính kèm vượt quyền.
- [ ] Mỗi dòng tách bằng chứng tiếp nhận khỏi áp dụng; biên nhận phải khớp nơi nhận, đối tượng, phiên bản và xử lý bản cũ.
- [ ] Tình huống biên nhận lặp, đến muộn hoặc nguồn có V3 không làm đếm trùng hay hạ bản đã được xác nhận mới hơn.
- [ ] Mỗi ngoại lệ có chủ việc, lý do, hạn xem xét theo quy chế giả lập và bằng chứng còn cần; đóng hồ sơ không làm mất tác vụ còn mở.
- [ ] Báo cáo ghi cả số nơi đã áp dụng, tổng phạm vi và nơi chưa đồng bộ; không đổi mẫu số để che ngoại lệ.
- [ ] Đóng có ngoại lệ phải có quyết định đúng thẩm quyền và quy chế cho phép; phát hiện nơi nhận mới có bước mở lại/việc liên kết, giữ lịch sử cũ.
- [ ] Tài chính khớp phần người bệnh/bảo hiểm chịu, tiền đã nhận và còn phải thu; hoàn tiền hoặc hủy dịch vụ dùng quyết định/chứng từ riêng.
- [ ] Gộp hồ sơ nghi trùng và xung đột lịch hẹn được tách việc; không dùng quyền đối soát để tự gộp, đổi chủ thể hoặc xóa lượt.
- [ ] Toàn bộ ví dụ chỉ có dữ liệu, nơi nhận và biên nhận giả lập; không chứa liên hệ thật, nội dung chẩn đoán/điều trị hay thao tác hệ thống bên ngoài.

## 11. Kết luận

Điều chỉnh kết quả liên cơ sở là bài toán đối soát **theo phiên bản và theo từng nơi nhận**, không phải thao tác thay một tệp rồi thông báo hoàn tất. Yêu cầu tốt luôn trả lời được: bản nào đã được duyệt, nơi nào thực sự từng nhận, nơi nào còn quyền, bằng chứng áp dụng nằm ở đâu, bản cũ đang được quản lý ra sao và ai chịu trách nhiệm cho ngoại lệ chưa khép lại.

## Tài liệu tham khảo

Các nguồn chính thức đã đối chiếu cho khái niệm quản lý tài liệu và truy vết; không được hiểu là chúng quy định toàn bộ quy trình mô phỏng, thời hạn, quyền chia sẻ hay tiêu chí đóng việc của bài:

- [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): metadata tài liệu, trạng thái và quan hệ giữa tài liệu.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc phiên bản, hoạt động và tác nhân liên quan.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): dấu vết sự kiện phục vụ kiểm toán.
