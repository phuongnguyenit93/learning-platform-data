# Phân biệt mã dịch vụ, tên hiển thị, mã thanh toán và mã đối tác

> **Trọng tâm bài học:** Giữ đúng danh tính dịch vụ khi một giao dịch đi qua đặt lịch, chỉ định, kết quả, viện phí và hệ thống đối tác. **Nguyên tắc cốt lõi:** Tên hiển thị không phải khóa; mỗi mã phải đi cùng miền mã, ngữ cảnh và phiên bản áp dụng, còn giao dịch phải giữ được căn cứ đã chốt thay vì chạy theo danh mục hiện hành.

## Mục tiêu học tập

- Phân biệt mã dịch vụ, tên hiển thị, mã thanh toán và mã đối tác trong một dòng chỉ định cụ thể.
- Thiết kế bảng ánh xạ có đối tác, hệ thống, miền mã, chiều trao đổi và khoảng hiệu lực không mơ hồ.
- Xác định dữ liệu danh mục cần lưu hoặc tham chiếu bất biến trên lịch hẹn, chỉ định, kết quả và khoản thu.
- Tính và đối chiếu phần phải chịu, đã thu và còn phải thu của từng bên trong ca bảo hiểm giả lập.
- Kiểm chứng đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả mà không mất liên kết hay lịch sử.

## 1. Một dịch vụ có nhiều cách được gọi, nhưng không có nhiều danh tính tùy ý

Trong vận hành cơ sở y tế, một dịch vụ có thể xuất hiện trên màn hình đặt lịch, phiếu chỉ định, hệ thống trả kết quả, bảng kê viện phí và thông điệp gửi đối tác với các mã hoặc tên khác nhau. Nếu coi các giá trị này là một, hệ thống có thể đặt đúng tên nhưng sai dịch vụ, gửi nhầm mã sang đối tác hoặc tính tiền theo một ánh xạ đã hết hiệu lực.

Bài học thuộc phạm vi **phân tích nghiệp vụ y tế**, tập trung vào cách định danh và ánh xạ danh mục trong chuỗi đặt lịch, tiếp nhận, lượt khám, chỉ định, kết quả và viện phí. Không trình bày lại kỹ thuật BA cơ bản và không đưa ra hướng dẫn chẩn đoán hay điều trị.

Sau bài học, người học cần phân biệt được bốn câu hỏi:

- **Mã dịch vụ:** Cơ sở đang quản lý chính xác dịch vụ nghiệp vụ nào?
- **Tên hiển thị:** Người dùng nhìn thấy dịch vụ đó dưới tên nào trên một giao diện cụ thể?
- **Mã thanh toán:** Khi lập khoản phải thu hoặc gửi yêu cầu chi trả, dịch vụ được quy về hạng mục nào trong một hệ mã thanh toán cụ thể?
- **Mã đối tác:** Khi trao đổi với một hệ thống bên ngoài hoặc phân hệ có danh mục riêng, hệ thống đích hiểu dịch vụ bằng mã nào?

Toàn bộ mã, tên dịch vụ, đối tác, ngày hiệu lực, tỷ lệ và số tiền trong bài là **dữ liệu giả lập phục vụ học tập**. Các quy tắc được nêu là mô hình vận hành mẫu, không phải quy định của một cơ quan bảo hiểm hay cơ sở y tế thực tế.

## 2. Bốn khái niệm và ranh giới sử dụng

| Khái niệm | Vai trò chính | Phạm vi nhận diện | Điều không thể suy ra chỉ từ giá trị này |
|---|---|---|---|
| Mã dịch vụ nội bộ | Định danh dịch vụ trong danh mục của cơ sở | Một đơn vị sở hữu danh mục hoặc một miền danh mục dùng chung đã được xác định | Giá phải thu, quyền lợi bảo hiểm, mã của mọi đối tác |
| Tên hiển thị | Giúp con người tìm, chọn, đọc và đối chiếu | Theo ngôn ngữ, kênh, cơ sở hoặc vai trò nếu có cấu hình | Tính duy nhất, sự đồng nhất nghiệp vụ, cách thanh toán |
| Mã thanh toán | Phân loại khoản thu hoặc hạng mục gửi bên chi trả | Theo bộ mã, bên chi trả, biểu áp dụng và phiên bản | Dịch vụ cụ thể đã thực hiện nếu mã này gộp nhiều dịch vụ |
| Mã đối tác | Để một hệ thống đích nhận diện hạng mục trong trao đổi | Theo đối tác, hệ thống, miền mã và thời gian hiệu lực | Mã nội bộ, giá, hoặc quyền lợi nếu chưa có ánh xạ và quy tắc tương ứng |

### 2.1. Mã dịch vụ: danh tính nghiệp vụ, không phải nhãn để sửa cho đẹp

Trong mô hình mẫu, mỗi bản ghi danh mục có một `service_id` bất biến để liên kết dữ liệu và một `service_code` duy nhất để tra cứu, trao đổi nội bộ. Ví dụ:

```text
service_id: SVC-00041
service_code: DV-XN-010
service_type: Dịch vụ đơn lẻ
status: ACTIVE
```

`service_id` và `service_code` không nhất thiết phải giống nhau. BA cần làm rõ hệ thống dùng trường nào làm khóa và trường nào chỉ là mã nghiệp vụ. Không dùng tên dịch vụ làm khóa thay thế.

Một mã dịch vụ nên tiếp tục biểu thị cùng một ý nghĩa nghiệp vụ trong suốt vòng đời. Nếu chỉ sửa lỗi chính tả hoặc đổi cách đặt tên mà phạm vi dịch vụ không đổi, có thể giữ mã và quản lý phiên bản tên. Nếu bản chất cung cấp thay đổi đến mức không còn tương đương, cần xem xét tạo dịch vụ mới và ngừng tiếp nhận mới cho dịch vụ cũ. Tiêu chí “thay đổi bản chất” phải được chủ sở hữu nghiệp vụ phê duyệt; BA không tự kết luận từ việc hai tên trông gần giống nhau.

Trong mô hình bài học, mã đã phát sinh giao dịch không được cấp lại cho dịch vụ khác. Ngừng sử dụng không có nghĩa là xóa lịch sử.

### 2.2. Tên hiển thị: phục vụ lựa chọn, không bảo đảm duy nhất

Cùng một dịch vụ có thể có:

- Tên chuẩn trên danh mục quản trị.
- Tên ngắn trên màn hình đặt lịch.
- Tên đầy đủ trên phiếu chỉ định.
- Tên dễ đọc cho người bệnh trên ứng dụng.
- Tên theo ngôn ngữ hoặc từ khóa tìm kiếm cũ.

Hai dịch vụ khác nhau cũng có thể vô tình dùng cùng tên hiển thị. Vì vậy, màn hình lựa chọn cần hiển thị thêm thuộc tính phân biệt có ý nghĩa như mã nội bộ, cơ sở, loại dịch vụ hoặc quy cách được phép công khai. Đổi tên không được tự làm đổi mã, giá hoặc ánh xạ đối tác.

Tên cũ có thể được giữ làm từ khóa tìm kiếm, nhưng kết quả tìm kiếm phải trả về bản ghi danh mục hiện hành cùng thông tin phân biệt. Không tự biến tên cũ thành một dịch vụ mới.

### 2.3. Mã thanh toán: phải đi cùng hệ mã và ngữ cảnh áp dụng

Một giá trị như `TT-210` chưa đủ để nhận diện hạng mục thanh toán. Cần biết đó là mã trong bộ mã nào, của bên nào và áp dụng ở thời điểm nào. Mã có thể dùng cho bảng kê nội bộ, một hợp đồng giả lập hoặc một bên chi trả cụ thể.

Mã thanh toán cũng **không phải giá**. Giá nằm trong biểu giá hoặc thỏa thuận áp dụng và có thể phụ thuộc thời gian, cơ sở, nhóm khách hàng hay điều kiện khác đã được duyệt. Quyền lợi bảo hiểm còn cần thông tin về người bệnh, hợp đồng và điều kiện của giao dịch. Không thể kết luận “được bảo hiểm trả” chỉ vì dịch vụ có mã thanh toán.

Quan hệ giữa dịch vụ và mã thanh toán không bắt buộc là một-một:

- Một dịch vụ có thể dùng mã khác nhau theo bên chi trả hoặc biểu áp dụng.
- Nhiều dịch vụ nội bộ có thể cùng quy về một nhóm thanh toán, nhưng vẫn phải giữ riêng danh tính dịch vụ đã cung cấp.
- Nếu một dịch vụ tạo nhiều thành phần thu, cần quy tắc phân rã và đối chiếu tổng rõ ràng. Không mặc định mỗi ánh xạ đều là một khoản thu bổ sung.

### 2.4. Mã đối tác: chỉ có nghĩa trong miền mã của đối tác đó

Ví dụ, đối tác xét nghiệm giả lập “Đối tác M” dùng `PX-A17`, còn một nền tảng đặt lịch khác dùng `BOOK-88` cho cùng dịch vụ nội bộ. Đây là hai ánh xạ phục vụ hai luồng khác nhau, không phải hai mã dịch vụ nội bộ mới.

Cần nhận diện ít nhất:

```text
đối tác + hệ thống đích + miền mã/loại thông điệp + mã bên ngoài + hiệu lực
```

Một đối tác có thể có nhiều hệ thống với mã trùng nhau. Hai đối tác có thể cùng dùng chuỗi `A17` nhưng chỉ các dịch vụ khác nhau. Không được tìm mã bên ngoài bằng cách bỏ qua đối tác hoặc miền mã.

Mã thanh toán gửi cho một bên bảo hiểm về mặt tích hợp cũng là mã của hệ thống bên ngoài. Tuy nhiên, nên phân biệt **vai trò nghiệp vụ**: ánh xạ để nhận lệnh/thực hiện/trả kết quả khác với ánh xạ để yêu cầu chi trả. Cùng một chuỗi ký tự không làm hai vai trò đó trở thành một trường dữ liệu.

Để đối chiếu với chuẩn trao đổi, [HL7 FHIR R5 — Coding](https://hl7.org/fhir/R5/datatypes.html#Coding) tách `system`, `version`, `code` và `display`; `display` không dùng làm căn cứ tính toán. [ConceptMap](https://hl7.org/fhir/R5/conceptmap.html) mô tả ánh xạ có chiều và ngữ cảnh sử dụng, không mặc định đảo chiều được. Bài học vận dụng các nguyên tắc này để phân tích; không coi tên trên mọi giao diện là `Coding.display` hợp lệ và không yêu cầu hệ thống phải triển khai FHIR.

## 3. Bộ dữ liệu danh mục giả lập để theo suốt bài học

Cơ sở giả lập “An Bình Demo” có danh mục sau. “Xét nghiệm A” và “Xét nghiệm A mở rộng” chỉ là tên tình huống, không mô tả một kỹ thuật hay chỉ định thực tế.

| ID nội bộ | Mã dịch vụ | Tên chuẩn | Tên trên ứng dụng đặt lịch | Trạng thái |
|---|---|---|---|---|
| SVC-00041 | DV-XN-010 | Xét nghiệm A cơ bản | Xét nghiệm A | Đang dùng |
| SVC-00042 | DV-XN-011 | Xét nghiệm A mở rộng | Xét nghiệm A | Đang dùng |
| SVC-00060 | DV-KH-020 | Dịch vụ khám B | Khám B | Đang dùng |

Hai dòng đầu cố ý có cùng tên trên ứng dụng để kiểm thử lỗi chọn nhầm. Ứng dụng phải bổ sung thông tin phân biệt hoặc điều chỉnh cấu hình tên theo phê duyệt, không tự coi hai bản ghi là trùng để gộp.

### 3.1. Ánh xạ thanh toán và giá là hai tập dữ liệu riêng

| Dịch vụ | Bộ mã/bên chi trả giả lập | Mã thanh toán | Hiệu lực | Giá áp dụng trong tình huống |
|---|---|---|---|---:|
| DV-XN-010 | Bảng thu tự trả DEMO-SELF v1 | TT-210 | Từ 01/07/2027 đến trước 01/08/2027 | 180.000 đồng |
| DV-XN-010 | Bảng thu tự trả DEMO-SELF v2 | TT-310 | Từ 01/08/2027 | 190.000 đồng |
| DV-XN-010 | Hợp đồng bảo hiểm DEMO-BH v1 | BH-A10 | Từ 01/07/2027 | 180.000 đồng theo giả định của ca |
| DV-XN-011 | Bảng thu tự trả DEMO-SELF v1 | TT-211 | Từ 01/07/2027 | 260.000 đồng |

Cột giá được đặt cạnh mã để đọc ví dụ, nhưng khi phân tích dữ liệu cần quản lý giá và ánh xạ bằng cấu trúc riêng. Trong mô hình này, khoảng hiệu lực dùng quy ước **bao gồm đầu, không bao gồm cuối**: `[valid_from, valid_to)`. Do đó phiên bản v1 kết thúc đúng lúc v2 bắt đầu, không có một ngày giao nhau.

Việc tách dữ liệu giúp tránh hai suy diễn sai:

1. Đổi mã thanh toán thì mọi giá chắc chắn phải đổi.
2. Hai dịch vụ cùng mã thanh toán thì chắc chắn cùng giá hoặc cùng cách chia phần phải trả.

### 3.2. Ánh xạ đối tác giả lập

| Dịch vụ nội bộ | Đối tác/hệ thống | Miền mã | Mã đối tác | Hiệu lực |
|---|---|---|---|---|
| DV-XN-010 | Đối tác M / Hệ thống nhận lệnh | SERVICE_ORDER | PX-A17 | Từ 01/07/2027 đến trước 01/08/2027 |
| DV-XN-010 | Đối tác M / Hệ thống nhận lệnh | SERVICE_ORDER | PX-A18 | Từ 01/08/2027 |
| DV-XN-010 | Đối tác N / Cổng đặt lịch | BOOKING_SERVICE | BOOK-88 | Từ 01/07/2027 |
| DV-XN-011 | Đối tác M / Hệ thống nhận lệnh | SERVICE_ORDER | PX-A19 | Từ 01/07/2027 |

Nếu một đối tác chỉ tiếp nhận mã tổng quát hơn danh mục nội bộ, ánh xạ có thể mất thông tin. BA phải xác định thông tin phân biệt được gửi bằng thuộc tính bổ sung nào và bên nhận có xử lý được không. Không cho phép dùng một mã tổng quát để che giấu khác biệt quan trọng trong nội dung lệnh.

## 4. Không để mã danh mục thay thế định danh của giao dịch

Các đối tượng sau khác nhau về vòng đời và trách nhiệm:

| Đối tượng | Ví dụ ID giả lập | Ý nghĩa | Liên hệ với danh mục |
|---|---|---|---|
| Hồ sơ người bệnh | NB-001 | Người mà cơ sở đang quản lý hồ sơ | Không phải dịch vụ; không gộp theo tên dịch vụ đã dùng |
| Lịch hẹn | LH-701 | Cam kết giữ hoặc đề nghị một thời điểm/nguồn lực | Tham chiếu dịch vụ để xác định nhu cầu đặt lịch |
| Lượt khám | LK-801 | Lần tiếp nhận và phục vụ trong một ngữ cảnh cụ thể | Có thể chứa nhiều chỉ định |
| Chỉ định dịch vụ | CD-901, dòng CT-901-1 | Yêu cầu cung cấp một dịch vụ trong lượt khám | Dòng chỉ định tham chiếu chính xác ID dịch vụ và phiên bản cần lưu |
| Kết quả | KQ-501, phiên bản 1 | Thông tin kết quả gắn với lần thực hiện/dòng chỉ định | Không được tìm chỉ định đích chỉ bằng tên hoặc mã danh mục |
| Khoản thu | KT-301 | Dòng nghĩa vụ thanh toán phát sinh | Giữ liên kết về dịch vụ, chỉ định, mã thanh toán và giá đã áp dụng |
| Giao dịch thu/hoàn | GD-401 | Sự kiện tiền thực thu hoặc hoàn trả | Có thể phân bổ vào khoản thu, không phải bản ghi danh mục |

Một dịch vụ có thể được chỉ định nhiều lần trong cùng một lượt khám khi quy trình cho phép. Mã `DV-XN-010` vì vậy không đủ để phân biệt các lần thực hiện. Kết quả trả về cần có tham chiếu giao dịch như mã lệnh và mã dòng lệnh được hai bên thống nhất.

Tương tự, lịch hẹn không tự trở thành lượt khám chỉ vì hai bản ghi cùng chứa mã dịch vụ. Một lịch hẹn có thể bị hủy hoặc không đến; một lượt khám có thể phát sinh thêm dịch vụ ngoài lịch hẹn. BA cần mô tả rõ lúc nào từng bản ghi được tạo và được liên kết.

Luồng tham chiếu đơn giản:

```mermaid
flowchart TD
    NB["Hồ sơ người bệnh"] --> LH["Lịch hẹn"]
    NB --> LK["Lượt khám"]
    LH --> DV["Dịch vụ trong danh mục"]
    LH -. "Liên kết khi tiếp nhận" .-> LK
    LK --> CT["Dòng chỉ định"]
    CT --> DC["Dịch vụ và dữ liệu đã chốt"]
    DC --> DV
    CT --> LD["Lệnh đối tác: mã ngoài và mã dòng lệnh"]
    CT --> KQ["Kết quả và các phiên bản"]
    LD -. "Đối chiếu lệnh gốc" .-> KQ
    CT --> KT["Khoản thu: mã thanh toán, giá, bên chịu"]
    KT --> GD["Thu tiền, điều chỉnh và hoàn tiền"]
```

Sơ đồ không quy định mọi cơ sở phải thu tiền sau trả kết quả. Thứ tự thu trước, thu sau hoặc bảo lãnh cần là quy tắc quy trình riêng; quan hệ định danh vẫn phải được giữ đúng.

## 5. Thiết kế ánh xạ có ngữ cảnh và có hiệu lực

### 5.1. Thuộc tính tối thiểu cần thống nhất

| Nhóm dữ liệu | Trường cần làm rõ | Mục đích nghiệp vụ |
|---|---|---|
| Dịch vụ nội bộ | ID, mã, loại, chủ sở hữu, trạng thái | Nhận diện đúng dịch vụ và phạm vi quản lý |
| Tên hiển thị | Dịch vụ, kênh, ngôn ngữ, tên, hiệu lực | Hiển thị đúng và truy vết thay đổi nhãn |
| Ánh xạ thanh toán | Dịch vụ, bộ mã, bên chi trả, ngữ cảnh áp dụng, mã, hiệu lực, trạng thái | Chọn đúng hạng mục cho giao dịch |
| Biểu giá | Dịch vụ hoặc hạng mục tính giá, biểu giá, đơn vị tính, số tiền, điều kiện, hiệu lực | Tính khoản phải thu theo quy tắc được duyệt |
| Ánh xạ đối tác | Dịch vụ, đối tác, hệ thống, miền mã, mã ngoài, chiều trao đổi, hiệu lực, trạng thái | Gửi/nhận đúng hạng mục |
| Lịch sử thay đổi | Ai, lúc nào, trước/sau, lý do, người duyệt, phiên bản | Kiểm tra trách nhiệm và khôi phục diễn giải lịch sử |

Không nhất thiết mọi trường đều nằm trong một bảng hay một ứng dụng. Điều quan trọng là có nguồn sở hữu và quy tắc tra cứu thống nhất, thay vì để mỗi phân hệ tự suy từ tên.

### 5.2. Tránh ánh xạ mơ hồ

Tại một thời điểm áp dụng, cùng một tổ hợp điều kiện phải cho ra đúng kết quả theo quy tắc đã duyệt. Nếu cùng dịch vụ, cùng đối tác, cùng hệ thống, cùng miền mã và cùng điều kiện mà có hai ánh xạ đang hiệu lực, hệ thống không nên “lấy dòng đầu tiên”.

Trong mô hình mẫu:

- Chặn phát hành hai ánh xạ trùng ngữ cảnh và chồng hiệu lực.
- Nếu có quy tắc ưu tiên giữa cấu hình chung và cấu hình riêng, mô tả chính xác thứ tự và kết quả khi vẫn hòa nhau.
- Nếu không tìm được ánh xạ, đưa giao dịch vào hàng chờ xử lý hoặc chặn bước gửi theo quy trình. Không tự dùng tên hiển thị làm mã dự phòng.
- Nếu nhận mã bên ngoài có thể quy về nhiều dịch vụ, dùng thêm tham chiếu giao dịch và thuộc tính đã thỏa thuận; nếu vẫn chưa rõ thì cần xử lý ngoại lệ, không đoán.
- Quy tắc phân rã một lệnh thành nhiều lệnh con phải thể hiện từng thành phần và cách gắn kết quả, tránh tạo nhiều khoản thu ngoài ý muốn.

Với luồng nhận kết quả, ưu tiên tìm lệnh đã gửi theo định danh giao dịch và ánh xạ đã chốt. Không tra lại danh mục hiện hành rồi gán kết quả vào bất kỳ chỉ định nào có cùng mã mới nhất.

### 5.3. Chọn thời điểm tra cứu, rồi giữ lại căn cứ đã dùng

Không có một “ngày dịch vụ” duy nhất phù hợp với mọi quy tắc. BA phải tách các mốc:

- Ngày đặt lịch và ngày dự kiến thực hiện.
- Ngày tiếp nhận, lập chỉ định, thực hiện.
- Ngày xác định giá, ngày thu tiền và ngày lập yêu cầu chi trả.
- Ngày gửi lệnh, ngày đối tác xác nhận và ngày nhận kết quả.

Ví dụ giả lập độc lập: LH-720 được đặt ngày 31/07/2027 cho ngày 01/08/2027. Giá lúc đặt lịch chỉ là **dự kiến**; cơ sở mẫu quy định chốt giá tại lúc lập khoản thu, còn mã gửi đối tác chốt khi gửi lệnh lần đầu. Nếu khoản thu và lệnh đều được tạo ngày 01/08 thì dùng giá 190.000 đồng của DEMO-SELF v2 và mã đối tác `PX-A18`.

Nếu khoản thu đã được chốt trước đó theo một quy tắc giữ giá khác, không được tự thay bằng 190.000 đồng chỉ vì danh mục hiện tại đã đổi. Chính sách giữ giá, báo lại chênh lệch và lấy chấp thuận của người trả tiền phải được mô tả riêng.

Một dòng giao dịch nên lưu hoặc tham chiếu bất biến tới:

```text
ID dịch vụ; mã nội bộ tại thời điểm áp dụng;
tên cần in/đối chiếu lúc phát sinh;
phiên bản ánh xạ thanh toán; mã thanh toán đã chọn;
phiên bản biểu giá; đơn giá, số lượng, thành tiền;
phiên bản ánh xạ đối tác; mã đã gửi; mã dòng lệnh;
thời điểm chốt từng dữ liệu và căn cứ lựa chọn.
```

Mục tiêu là tái hiện giao dịch lịch sử, không buộc mọi hệ thống phải sao chép mọi cột. Có thể lưu bản chụp hoặc tham chiếu đến phiên bản không bị ghi đè. Các màn hình phải phân biệt “tên tại thời điểm giao dịch” với “tên hiện hành” khi cả hai được hiển thị.

Gửi lại cùng một lệnh do lỗi truyền thông không tự trở thành một lần cung cấp dịch vụ mới. Cơ chế gửi lại cần giữ định danh chống tạo trùng và mã/phiên bản đã chốt, trừ khi một quy trình thay thế lệnh được phê duyệt rõ ràng.

## 6. Mã thanh toán không quyết định một mình phần viện phí từng bên chịu

Xét ca độc lập ngày 15/07/2027 cho `DV-XN-010`, số lượng 1. Theo hợp đồng giả lập DEMO-BH v1:

- Giá khoản thu được chấp nhận trong ca: 180.000 đồng.
- Toàn bộ 180.000 đồng được xác định là thuộc phạm vi quyền lợi của ca giả lập này.
- Bên bảo hiểm chịu 70%; người bệnh chịu 30%.
- Không có miễn giảm, thuế bổ sung hay bên tài trợ thứ ba trong ca này.

Kết quả cần đối chiếu:

| Thành phần | Cách tính | Số tiền |
|---|---|---:|
| Bên bảo hiểm dự kiến chịu | 180.000 × 70% | 126.000 đồng |
| Người bệnh phải chịu | 180.000 × 30% | 54.000 đồng |
| Tổng phân bổ | 126.000 + 54.000 | 180.000 đồng |

Đây là tỷ lệ giả lập, không được dùng để tư vấn quyền lợi thực tế. Trong đặc tả, cần ghi nguồn và trạng thái xác nhận quyền lợi. “Dự kiến bảo hiểm chịu” không đồng nghĩa với “đã được duyệt” hoặc “đã nhận tiền”. Nếu phía chi trả từ chối một phần, phải đi qua quy trình xử lý chênh lệch và xác định bên chịu theo thỏa thuận, không âm thầm tăng số tiền người bệnh nợ.

BA cần phân biệt ít nhất bốn lớp:

1. **Hạng mục thanh toán:** dịch vụ được khai báo bằng mã gì.
2. **Định giá:** tổng khoản phải thu được xác định bao nhiêu.
3. **Phân bổ trách nhiệm:** mỗi bên chịu bao nhiêu, ở trạng thái dự kiến hay đã chốt.
4. **Dòng tiền:** từng bên đã thực trả, được hoàn hay còn công nợ bao nhiêu.

Ví dụ người bệnh đã trả 54.000 đồng thì phần người bệnh còn nợ là 0, nhưng khoản 126.000 đồng bảo hiểm dự kiến chịu chưa vì thế trở thành tiền đã thu. Báo cáo công nợ phải giữ riêng hai bên.

## 7. Quy trình quản trị danh mục và phân quyền

Một quy trình mẫu:

```mermaid
flowchart TD
    A["Đề xuất dịch vụ hoặc ánh xạ"] --> B["Kiểm tra ngữ nghĩa, trùng mã và hiệu lực"]
    B --> C["Kiểm tra tác động lịch hẹn, chỉ định, đối tác, viện phí"]
    C --> D{"Đủ điều kiện và được duyệt đúng quyền?"}
    D -->|Không| E["Trả lại đề xuất kèm lý do"]
    E --> A
    D -->|Có| F["Phát hành với ngày hiệu lực đã chốt"]
    F --> G["Theo dõi lỗi và đối chiếu giao dịch"]
    G --> H["Ngừng tiếp nhận mới khi cần, giữ giao dịch và ánh xạ lịch sử"]
```

Không phát hành chỉ vì giao diện cho nhập được mã. Một thay đổi có thể hợp lệ về định dạng nhưng sai ngữ nghĩa, ví dụ ánh xạ dịch vụ cơ bản sang mã mở rộng của đối tác.

| Vai trò mẫu | Có thể làm | Không mặc định được phép |
|---|---|---|
| Quản trị danh mục nghiệp vụ | Đề xuất mã nội bộ, tên và trạng thái | Tự duyệt biểu giá hoặc sửa kết quả |
| Bộ phận tài chính/viện phí được phân quyền | Đề xuất biểu giá, mã thanh toán và quy tắc phân bổ | Sửa danh tính người bệnh hay dữ liệu kết quả |
| Nhóm tích hợp được phân quyền | Cấu hình ánh xạ đã được duyệt, theo dõi lỗi trao đổi | Quyết định quyền lợi bảo hiểm hoặc tự đổi dịch vụ của lệnh |
| Bộ phận đặt lịch/tiếp nhận | Chọn dịch vụ đang được phép dùng, tra cứu tên/mã cần thiết | Sửa ánh xạ và xem toàn bộ hồ sơ ngoài phạm vi công việc |
| Người thực hiện/duyệt kết quả theo quyền | Tiếp nhận đúng lệnh, quản lý phiên bản kết quả trong phạm vi được giao | Xóa kết quả đã phát hành hoặc sửa khoản tiền đã thu |
| Người phê duyệt thay đổi | Duyệt trong phạm vi trách nhiệm, xem tác động và nhật ký cần thiết | Bỏ qua kiểm soát chỉ vì có quyền quản trị kỹ thuật |

Đây là phân vai mẫu để phân tích, không phải chuẩn phân công bắt buộc. Cần xác định phạm vi theo cơ sở, đơn vị, loại dữ liệu và nhiệm vụ. Danh mục dùng chung không có nghĩa mọi người dùng danh mục được xem hồ sơ người bệnh, kết quả hoặc thông tin bảo hiểm.

Thông điệp gửi đối tác chỉ chứa dữ liệu người bệnh và giao dịch cần cho mục đích đã được phép. Không đưa toàn bộ hồ sơ vào thông điệp chỉ để đối tác nhận diện được mã dịch vụ. Nhật ký tích hợp cũng cần giới hạn người xem và tránh hiển thị thông tin nhạy cảm không cần thiết.

Khi ngừng dịch vụ, nên tách các khả năng: ngừng cho đặt mới, ngừng cho chỉ định mới và tiếp tục xử lý giao dịch đang mở. Không xóa ánh xạ cũ nếu còn lệnh cần nhận kết quả hoặc hồ sơ cần đối chiếu. Chính sách cho lịch hẹn tương lai đang giữ chỗ phải được quyết định, không tự đổi sang dịch vụ “gần giống”.

## Sản phẩm mẫu: Đặc tả một giao dịch qua thời điểm đổi mã

### Bối cảnh và đầu vào

Đây là **ca độc lập**, không nối tiếp các ca thực hành phía dưới. NB-003 đặt LH-730 ngày 31/07/2027 để dùng `DV-XN-010` ngày 01/08/2027 tại An Bình Demo. Trên ứng dụng, tên chọn là “Xét nghiệm A”; lựa chọn đã được xác nhận bằng `SVC-00041`, không phải `SVC-00042` có cùng tên. Trong ca này, người bệnh tự trả toàn bộ, không gửi yêu cầu bảo hiểm, không có giảm giá hay phí bổ sung.

Chính sách mẫu: giá tại đặt lịch chỉ là dự kiến; chốt mã thanh toán và giá khi lập khoản thu; chốt mã đối tác khi gửi lệnh lần đầu. Ngày 01/08/2027, nhân viên đúng quyền tiếp nhận thành LK-830, lập dòng CT-940-1 số lượng 1 và khoản thu KT-340. Người bệnh được thông báo giá mới và chấp thuận trước khi thanh toán. Các phiên bản giả lập dùng trong sản phẩm dưới đây được đặt tên: `PAY-SELF-02` cho ánh xạ TT-310, `PRICE-SELF-02` cho giá 190.000 đồng và `MAP-M-02` cho PX-A18; đều bắt đầu hiệu lực ngày 01/08/2027 theo các bảng ở mục 3.

### Sản phẩm đầu ra: Hồ sơ đối chiếu và quy tắc chấp nhận

| Mốc xử lý | Dữ liệu lưu hoặc tham chiếu bất biến | Trạng thái/đối chiếu đầu ra |
|---|---|---|
| Đặt lịch ngày 31/07 | LH-730 → NB-003; dịch vụ SVC-00041 / DV-XN-010; tên lúc chọn “Xét nghiệm A”; ngày dự kiến 01/08 | Lịch đã xác nhận; giá 180.000 đồng lúc đặt chỉ là dự kiến theo biểu đang có, không phải cam kết giữ giá |
| Tiếp nhận ngày 01/08 | LK-830 → NB-003; liên kết LH-730 | Lượt khám riêng biệt với lịch, không đổi ID lịch thành ID lượt khám |
| Lập chỉ định và khoản thu | CT-940-1 → LK-830 → NB-003; SVC-00041; tên in “Xét nghiệm A cơ bản”; KT-340 → CT-940-1 | DEMO-SELF v2 / TT-310 / PAY-SELF-02; PRICE-SELF-02; 1 × 190.000 = 190.000 đồng; giữ thời điểm chốt và bằng chứng chấp thuận giá |
| Thu tiền | GD-440 → KT-340; người nộp là người bệnh | GD-440 thành công 190.000 đồng; người bệnh phải chịu 190.000, đã trả 190.000, còn nợ 0; bên bảo hiểm chịu 0 trong ca tự trả này |
| Gửi lệnh lần đầu | CT-940-1 ↔ EXT-940-1; Đối tác M / Hệ thống nhận lệnh / SERVICE_ORDER; MAP-M-02 / PX-A18 | Lưu lần gửi, thời điểm và xác nhận đối tác; trạng thái gửi thành công chỉ khi có căn cứ theo giao thức đã thỏa thuận |
| Tiếp nhận và hoàn tất thực hiện | Đối tác M xác nhận EXT-940-1; lần thực hiện TH-940-1 → CT-940-1 | Ghi nhận trạng thái hoàn tất cùng nguồn và thời điểm theo thông tin đối tác; không phân tích cách thực hiện chuyên môn và không sinh thêm lần thực hiện vì gửi lại lệnh |
| Nhận và phát hành kết quả | KQ-540 v1 → CT-940-1; đối chiếu nguồn và EXT-940-1 | Người có quyền duyệt phát hành; không tìm chỉ định bằng tên, không tạo khoản thu mới khi nhận kết quả |

Không lưu dữ liệu chuyên môn của kết quả trong sản phẩm mẫu này. Các bước thu tiền và thực hiện ở trên chỉ biểu diễn quy trình của ca đã nêu, không đặt quy định thu trước cho mọi cơ sở.

| ID | Given — Điều kiện | When — Thao tác | Then — Kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | Hai dịch vụ cùng hiển thị “Xét nghiệm A” | Nhân viên xác nhận lựa chọn cho LH-730 | Màn hình có thông tin phân biệt; giao dịch lưu SVC-00041, không chỉ lưu chuỗi tên |
| AC-02 | Đặt trước ngày đổi giá, chưa có cam kết giữ giá | Lập KT-340 ngày 01/08 và người bệnh chấp thuận | Áp dụng TT-310 và 190.000 đồng, lưu căn cứ; không biến báo giá cũ thành khoản nợ đã chốt |
| AC-03 | CT-940-1 chưa có lệnh gửi | Gửi lần đầu ngày 01/08 | Chọn MAP-M-02 / PX-A18 theo đúng đối tác, hệ thống, miền mã và tạo EXT-940-1 |
| AC-04 | Đã gửi EXT-940-1 nhưng mất xác nhận do lỗi truyền thông | Xử lý gửi lại theo cơ chế chống trùng đã thống nhất | Giữ EXT-940-1 và mã PX-A18 đã chốt; tra trạng thái/đối chiếu trước khi kết luận; không thêm chỉ định, khoản thu hoặc lần cung cấp dịch vụ |
| AC-05 | Nhận KQ-540 tham chiếu EXT-940-1 từ nguồn được xác thực | Đối chiếu kết quả | Gắn đúng CT-940-1; nếu mã hay người bệnh mâu thuẫn với lệnh gốc thì đưa vào ngoại lệ, không phát hành tự động |
| AC-06 | GD-440 đã thu thành công 190.000 đồng | Đối chiếu tiền của ca tự trả | Tổng phần phải chịu là 190.000, thu thực là 190.000, công nợ người bệnh bằng 0; không tạo quyền lợi bảo hiểm từ mã TT-310 |

**Bốn điểm phân tích thiết kế:**

1. **Giữ ID qua các nhãn:** SVC-00041 liên kết xuyên suốt, còn tên lúc đặt và lúc in được giữ theo mục đích. Nhờ vậy đổi nhãn không làm lịch mất dịch vụ hay chuyển sang bản mở rộng.
2. **Tách ba mốc chốt:** Mã thanh toán, giá và mã gửi đối tác có căn cứ riêng. Không dùng ngày đặt lịch để chọn tất cả phiên bản và không cập nhật ngược khoản thu khi bảng giá đổi.
3. **Tách trách nhiệm tiền với dòng tiền:** KT-340 mô tả khoản phải chịu, GD-440 chứng minh thu thực. Điều này cho phép đối chiếu hoặc hoàn sau này mà không xóa lịch sử.
4. **Tách phân quyền:** Tiếp nhận chọn dịch vụ nhưng không sửa MAP-M-02; viện phí xác nhận thu theo quyền; nhóm tích hợp chỉ xử lý ánh xạ đã duyệt; người duyệt kết quả chịu trách nhiệm phát hành. Mỗi vai trò chỉ xem dữ liệu cần cho nhiệm vụ.

**Nhánh ngoại lệ hoàn chỉnh:** Nếu lần gửi đầu mất xác nhận, trạng thái lệnh là “chờ đối chiếu”, không phải “chưa từng gửi”. Nhóm tích hợp kiểm tra EXT-940-1 ở đối tác theo giao thức đã thỏa thuận; nếu đã nhận thì cập nhật xác nhận, nếu chưa nhận thì gửi lại cùng định danh chống trùng. Nếu không xác minh được, giữ hàng chờ có người xử lý và lưu từng lần thử; không tự cấp EXT mới để vượt lỗi. Nhận lại cùng kết quả cũng phải nhận diện là bản lặp, không mặc định là một bản điều chỉnh; chỉ tạo phiên bản kế tiếp khi nguồn xác nhận đó là điều chỉnh hợp lệ và có quy trình duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng tên “Xét nghiệm A” làm khóa lựa chọn và kiểm tra trùng | Tên không duy nhất; có thể chọn nhầm SVC-00042 hoặc bỏ lọt hai tên của SVC-00041 | Sai: so tên. Đúng: lưu service_id, hiển thị mã và thuộc tính phân biệt; kiểm tra lịch theo người bệnh chuẩn hóa, ID dịch vụ, khoảng thời gian và quy tắc nguồn lực |
| Tra `A17` trong toàn hệ thống mà không kèm miền mã | Hai đối tác/hệ thống có thể dùng cùng chuỗi cho dịch vụ khác nhau | Dùng đối tác + hệ thống + miền mã + chiều trao đổi + hiệu lực; với kết quả phải đối chiếu thêm mã dòng lệnh gốc |
| Có BH-A10 thì coi bảo hiểm đã thanh toán hoặc coi giá nằm trong mã | Bỏ qua biểu giá, quyền lợi và trạng thái duyệt, khiến báo cáo công nợ sai | Tách mã, giá, phân bổ và tiền thực thu; ca mục 6 phải ghi 126.000 đồng dự kiến bảo hiểm chịu, không ghi đã thu nếu chưa có giao dịch tiền |
| Sau ngày đổi mã, cập nhật hàng loạt lệnh cũ sang PX-A18 | Làm mất căn cứ đối chiếu PX-A17 và kết quả gửi theo lệnh cũ | Giữ bản chụp hoặc phiên bản bất biến; lệnh cũ dùng mã đã chốt, lệnh mới tra hiệu lực theo mốc được quy định |
| Đảo chiều ánh xạ nhiều-một bằng cách lấy dịch vụ nội bộ đầu tiên | Mã đối tác tổng quát không đủ xác định bản nội bộ; có thể gắn sai kết quả | Đặc tả riêng ánh xạ nhận/gửi; dùng tham chiếu giao dịch và thuộc tính bổ sung, đưa vào ngoại lệ nếu còn mơ hồ |
| Xóa DV-XN-010 để hủy CT-920-1 hoặc gộp cờ hủy với cờ đã hoàn | Nhầm vòng đời danh mục với giao dịch; làm mất lịch sử và có thể hoàn hai lần | Hủy đúng dòng có quyền duyệt, giữ danh mục và chứng từ; tách trạng thái lệnh, điều chỉnh phải thu, hoàn tiền và định danh chống hoàn trùng |

## Bài thực hành

Năm ca dưới đây đi từ nhận diện dịch vụ, xử lý xung đột đến thiết kế kiểm soát cấu hình. Các ca **độc lập**, không cộng dồn tiền, trạng thái hay số lượng giữa các ca. Mỗi ca cần ghi lại dữ liệu trước/sau, người thao tác, thời điểm và ID giao dịch. Đầu ra chung là bảng quyết định có căn cứ và trạng thái mong đợi; đáp án được thu gọn phía dưới để người học tự xử lý trước.

### Ca A: Tên khác nhau có làm lọt đặt trùng lịch không?

**Giả định kiểm thử:** Cơ sở mẫu chặn hai lịch đang xác nhận cho cùng một người bệnh và cùng một dịch vụ trong khoảng thời gian chồng nhau. Khả năng giữ nguồn lực/phòng được kiểm tra riêng; tên dịch vụ không phải khóa kiểm tra trùng.

Dữ liệu:

- NB-001 có LH-701, dịch vụ `DV-XN-010`, từ 09:00 đến 09:20 ngày 15/07/2027, trạng thái đã xác nhận.
- Nhân viên tạo LH-702 cho NB-001 từ 09:10 đến 09:30 cùng ngày, chọn tên “Xét nghiệm A cơ bản”.
- LH-701 được tạo trên ứng dụng với tên “Xét nghiệm A”, nhưng cả hai tên đều trỏ tới `SVC-00041`.
- NB-002 yêu cầu `DV-XN-011` qua màn hình cũng đang hiển thị “Xét nghiệm A”.

**Yêu cầu:** Xác định lịch nào vi phạm quy tắc đã cho; giải thích vì sao không thể kết luận lịch của NB-002 bị trùng chỉ dựa vào tên. Nêu thông tin bổ sung cần có để kiểm tra năng lực nguồn lực cho yêu cầu của NB-002.

### Ca B: Gộp hồ sơ người bệnh trùng không phải gộp dịch vụ

**Giả định kiểm thử:** Bộ phận được phân quyền đã xác minh NB-001 và NB-009 là hai hồ sơ của cùng một người theo quy trình nhận diện giả lập. NB-001 là hồ sơ giữ lại, NB-009 được đánh dấu đã gộp và giữ liên kết truy vết. Không thực hiện gộp chỉ vì trùng tên người bệnh.

Dữ liệu trước gộp:

- NB-001 có LH-710 cho `DV-XN-010`, từ 10:00 đến 10:20 ngày 16/07/2027.
- NB-009 có LH-711 cho `DV-XN-010`, từ 10:10 đến 10:30 cùng ngày.
- NB-009 có LK-810 và dòng chỉ định CT-910-1 cho `DV-XN-011`; khoản thu và kết quả, nếu có, vẫn tham chiếu đúng dòng này.

**Yêu cầu:** Nêu những tham chiếu cần giữ, xung đột lịch cần phát hiện lại sau gộp và lý do không được gộp `DV-XN-010` với `DV-XN-011` dù tên hiển thị có thể giống nhau. Không được tự xóa một lịch hoặc một khoản thu để làm dữ liệu “sạch”.

### Ca C: Hủy dịch vụ đã thu tiền không phải xóa mã khỏi danh mục

**Giả định kiểm thử:** Trong ca tự trả ngày 15/07/2027, dòng CT-920-1 cho `DV-XN-010` chưa được thực hiện; khoản thu KT-320 là 180.000 đồng; người bệnh đã trả đủ bằng GD-420. Cơ sở mẫu cho phép hủy dịch vụ chưa thực hiện và hoàn toàn bộ tiền sau khi được duyệt. Không có phí hủy.

**Yêu cầu:** Mô tả trạng thái cần kiểm tra, tham chiếu cần giữ, số tiền phải điều chỉnh và hoàn; phân biệt “đã duyệt hoàn” với “đã hoàn thành công”. Nêu cách ngăn gửi lại lệnh thực hiện sau khi hủy và cách chống hoàn hai lần khi nhận lại cùng yêu cầu.

Không sử dụng thao tác ngừng hoạt động `DV-XN-010` trong danh mục để hủy riêng CT-920-1. Dịch vụ này còn có thể được dùng trong giao dịch khác.

### Ca D: Sửa kết quả sau khi tên dịch vụ và mã đối tác đã đổi

Dữ liệu:

- CT-930-1 cho `SVC-00041` được gửi ngày 31/07/2027 tới Đối tác M bằng mã `PX-A17`, mã dòng lệnh ngoài là EXT-930-1.
- KQ-530 phiên bản 1 đã được phát hành và gắn với CT-930-1. Ca này không yêu cầu phân tích nội dung chuyên môn của kết quả.
- Ngày 01/08/2027, tên hiển thị của dịch vụ được cập nhật và ánh xạ mới chuyển sang `PX-A18`.
- Ngày 02/08/2027, Đối tác M gửi bản điều chỉnh cho EXT-930-1, vẫn tham chiếu lệnh gốc `PX-A17`.

**Yêu cầu:** Xác định bản điều chỉnh thuộc chỉ định nào, cần lưu vết gì và vì sao không được tạo chỉ định hoặc khoản thu mới chỉ vì mã hiện hành đã khác. Nêu điều kiện để một bản điều chỉnh được phát hành theo quyền, không bàn về cách sửa nội dung chuyên môn.

### Ca E: Không có ánh xạ hoặc ánh xạ chồng hiệu lực

Dữ liệu:

- Một người quản trị đề xuất hai dòng cho `DV-XN-010`, cùng Đối tác M, cùng hệ thống nhận lệnh và miền `SERVICE_ORDER`.
- Dòng 1: `PX-A18`, từ 01/08/2027 đến trước 01/09/2027.
- Dòng 2: `PX-A20`, từ 15/08/2027 đến trước 01/10/2027.
- Không có điều kiện phân biệt hay quy tắc ưu tiên giữa hai dòng.
- `DV-KH-020` chưa có ánh xạ sang hệ thống nhận lệnh của Đối tác M.

**Yêu cầu:** Chỉ ra khoảng thời gian mơ hồ; quyết định có thể phát hành cấu hình này không; xác định cách xử lý khi người dùng cố gửi `DV-KH-020`. Không tự tạo mã đối tác bằng cách bỏ tiền tố mã nội bộ.

<details>
<summary>Đáp án gợi ý cho Bài thực hành — Ca A đến Ca E</summary>

**Ca A:** LH-702 chồng LH-701 từ 09:10 đến 09:20, cùng NB-001 và cùng `SVC-00041`, nên bị chặn theo quy tắc đã cho. Tên khác không làm thành hai dịch vụ. Với NB-002, tên giống không chứng minh trùng dịch vụ hoặc trùng người; cần ID dịch vụ, người bệnh, khoảng thời gian yêu cầu và cấu hình nguồn lực/công suất để kiểm tra riêng. Hai dịch vụ khác nhau vẫn có thể cạnh tranh cùng nguồn lực.

**Ca B:** Cần giữ ID gốc của lịch, lượt khám, dòng chỉ định, kết quả, khoản thu và giao dịch tiền. Liên kết hồ sơ có thể được chuyển hoặc được giải quyết qua bảng tham chiếu gộp tùy mô hình, nhưng phải truy lại được hồ sơ nguồn, người duyệt, lý do và thời điểm. Sau gộp, LH-710 và LH-711 trở thành xung đột cần xử lý theo quy trình vì cùng người và cùng dịch vụ, chồng từ 10:10 đến 10:20. Không tự gộp hai lượt khám, hai chỉ định hoặc hai khoản thu. `DV-XN-010` và `DV-XN-011` vẫn là hai dịch vụ; gộp hồ sơ người bệnh không thay đổi danh mục.

**Ca C:** Cần kiểm tra quyền hủy, trạng thái chưa thực hiện, trạng thái lệnh đối tác nếu đã gửi, trạng thái thu và lịch sử hoàn. Theo giả định, giá trị dịch vụ phải thu sau hủy là 0; điều chỉnh giảm khoản phải thu 180.000 đồng và ghi nghĩa vụ hoàn 180.000 đồng. Sau khi hoàn tiền thành công, tiền thu ròng cho ca là `180.000 - 180.000 = 0`. Trước khi hoàn thành công, khoản phải hoàn vẫn còn, dù yêu cầu đã được duyệt. Không xóa GD-420, KT-320 hoặc dòng chỉ định gốc; dùng chứng từ/giao dịch điều chỉnh có tham chiếu phù hợp với quy trình của hệ thống.

Nếu đã gửi lệnh đối tác, cần luồng hủy và trạng thái xác nhận hủy; trong thời gian chưa xác nhận phải hiển thị ngoại lệ, không giả định đối tác đã dừng. Chặn gửi mới/gửi lại lệnh như lệnh còn hiệu lực sau khi giao dịch bị hủy. Một yêu cầu hoàn cần định danh duy nhất, kiểm tra số đã hoàn/số đang xử lý và giới hạn tổng hoàn không vượt khoản được duyệt. Trạng thái hủy dịch vụ, điều chỉnh phải thu và hoàn tiền là các trạng thái liên quan nhưng không được gộp thành một cờ duy nhất.

**Ca D:** Dùng Đối tác M, hệ thống nguồn và EXT-930-1 để tìm lệnh gốc đã gắn với CT-930-1; đối chiếu mã `PX-A17` và phiên bản ánh xạ gốc. Không dùng riêng tên mới hay mã `PX-A18` để tìm bất kỳ chỉ định hiện hành nào. Tạo phiên bản kết quả kế tiếp có liên kết bản trước, lý do điều chỉnh, nguồn, người sửa, người duyệt, thời điểm và trạng thái phát hành. Giữ phiên bản 1 để truy vết và thể hiện phiên bản nào hiện có hiệu lực cho người có quyền. Không ghi đè im lặng, không phát sinh lại dịch vụ hoặc tiền. Việc phát hành bản điều chỉnh cần đúng quyền và quy trình duyệt; việc thông báo cho các bên đã nhận bản cũ tuân theo luồng điều chỉnh được cơ sở phê duyệt.

**Ca E:** Hai dòng chồng hiệu lực trong khoảng từ 15/08/2027 đến trước 01/09/2027. Không phát hành cấu hình mơ hồ khi chưa có điều kiện phân biệt hay quy tắc duyệt hợp lệ. Với `DV-KH-020`, báo thiếu ánh xạ và chặn bước gửi hoặc chuyển hàng chờ có người phụ trách theo quy trình. Không tự suy mã, không dùng một mã “gần giống”, không ghi nhận gửi thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mô hình bài học giữ cả `service_id` bất biến và `service_code` nghiệp vụ thay vì chỉ giữ tên?
2. Hai dịch vụ có cùng tên hiển thị có bắt buộc dùng cùng mã thanh toán hoặc cùng giá không? Vì sao?
3. Cùng một chuỗi mã xuất hiện trong miền nhận lệnh và miền thanh toán của cùng đối tác có đủ để coi là một ánh xạ không?
4. Vì sao khoản “bảo hiểm dự kiến chịu” phải tách khỏi tiền đã thu, ngay cả khi có mã thanh toán hợp lệ?
5. Nếu hai dịch vụ nội bộ cùng ánh xạ sang một mã tổng quát bên ngoài, vì sao không thể tự đảo ánh xạ để gắn kết quả?
6. Ngừng tiếp nhận mới một dịch vụ có cho phép xóa ánh xạ cũ và kết quả cũ không? Điều gì xảy ra với lệnh đang mở?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra — Câu 1 đến Câu 6</summary>

1. `service_id` là điểm liên kết ổn định; `service_code` phục vụ tra cứu nghiệp vụ trong miền đã xác định. Tên có thể trùng hoặc thay đổi nên không bảo đảm danh tính. Hệ thống khác có thể chọn cấu trúc khóa khác, nhưng phải giữ khả năng nhận diện và truy vết tương đương.
2. Không. Tên chỉ là nhãn; hai dịch vụ vẫn có ngữ nghĩa, ánh xạ, giá và điều kiện áp dụng riêng. Kể cả cùng mã thanh toán cũng chưa đủ suy ra cùng giá.
3. Không. Miền mã và vai trò nghiệp vụ khác nhau; mã nhận lệnh xác định hạng mục gửi thực hiện, mã thanh toán phục vụ xử lý khoản phải thu/chi trả. Cần quản lý hai ánh xạ với căn cứ riêng dù ký tự giống nhau.
4. Mã hợp lệ chỉ giúp phân loại hạng mục. Phạm vi quyền lợi, phê duyệt chi trả và thanh toán thực tế là các bước khác; trộn chúng sẽ làm báo cáo vừa mất công nợ bảo hiểm vừa có thể ghi sai nợ người bệnh.
5. Ánh xạ nhiều-một làm mất thông tin để phân biệt dịch vụ nguồn. Phải dùng nguồn gửi, mã dòng lệnh đã trao đổi và thuộc tính được thỏa thuận; nếu vẫn mơ hồ thì chờ xử lý thay vì chọn tùy ý.
6. Không. Ngừng tiếp nhận mới là chính sách vòng đời danh mục, không xóa giao dịch lịch sử. Lệnh đang mở cần được xử lý/đối chiếu theo chính sách chuyển tiếp và ánh xạ đã chốt, nếu không kết quả có thể không tìm được chỉ định gốc.

</details>

## Bộ tiêu chí chấp nhận tối thiểu

| Điều kiện/thao tác | Kết quả chấp nhận được |
|---|---|
| Đổi tên hiển thị của một dịch vụ | ID và mã nội bộ giữ nguyên nếu ngữ nghĩa không đổi; giao dịch cũ vẫn truy xuất được tên/phiên bản đã dùng |
| Tìm kiếm hai dịch vụ cùng tên | Hiện đủ thông tin phân biệt; lựa chọn lưu ID dịch vụ, không chỉ lưu tên |
| Cùng chuỗi mã ngoài xuất hiện ở hai đối tác | Tra cứu theo đúng đối tác/hệ thống/miền mã; không gộp hai ánh xạ |
| Có hai ánh xạ chồng hiệu lực cùng điều kiện | Phát hiện và chặn phát hành hoặc yêu cầu xử lý theo quy tắc rõ ràng; không chọn ngẫu nhiên |
| Giao dịch đi qua thời điểm đổi mã/giá | Áp dụng đúng mốc chốt đã đặc tả; giữ bằng chứng phiên bản; không cập nhật ngược lịch sử |
| Gửi lại một lệnh do lỗi truyền thông | Không tạo thêm lần thực hiện, chỉ định hoặc khoản thu chỉ vì gửi lại |
| Chỉ định đã ngừng tiếp nhận mới nhưng còn lệnh đang mở | Lệnh cũ vẫn được đối chiếu và xử lý theo chính sách chuyển tiếp; không mất liên kết |
| Hủy dịch vụ đã thu trong Ca C | Giữ lịch sử, điều chỉnh đúng 180.000 đồng, theo dõi hoàn riêng và ngăn hoàn trùng |
| Gộp hồ sơ trong Ca B | Giữ truy vết, phát hiện lại xung đột lịch, không tự gộp dịch vụ hoặc giao dịch |
| Nhận bản điều chỉnh kết quả trong Ca D | Gắn đúng dòng chỉ định, tạo phiên bản có lưu vết, không ghi đè và không thu lại |
| Người đặt lịch thử sửa ánh xạ thanh toán | Từ chối theo quyền; thao tác bị từ chối có thể được ghi nhận theo chính sách giám sát |
| Ca bảo hiểm giả lập ở mục 6 | Tổng 180.000 đồng được phân bổ 126.000 và 54.000; trạng thái duyệt và dòng tiền không bị đánh đồng |

## 8. Những quyết định BA phải làm rõ trước khi chốt thiết kế

Không chỉ hỏi “hệ thống có lưu mã không”. Cần chốt những quyết định có thể làm thay đổi kết quả vận hành:

1. **Đơn vị sở hữu danh mục:** Mã duy nhất trong một cơ sở hay toàn chuỗi? Khi hai cơ sở có cùng mã nhưng ý nghĩa khác, miền danh mục nào phân biệt chúng?
2. **Ranh giới dịch vụ:** Một bản ghi là dịch vụ đơn lẻ, gói, thành phần gói hay biến thể? Khi nào phải tạo mã mới thay vì sửa tên?
3. **Nguồn tên:** Mỗi kênh lấy tên từ đâu? Có được rút gọn hay dùng tên cũ để tìm kiếm? Người dùng nhìn thấy gì để tránh chọn nhầm?
4. **Quy tắc ánh xạ:** Những thuộc tính nào tham gia chọn mã? Có trường hợp nhiều-một, một-nhiều hay ánh xạ theo chiều nhận khác chiều gửi không?
5. **Mốc hiệu lực:** Mã thanh toán, mã đối tác và giá chốt ở mốc nào? Giao dịch qua đêm, đặt trước ngày đổi giá hoặc gửi lại sau đổi mã xử lý ra sao?
6. **Lịch sử:** Giao dịch giữ bản chụp hay liên kết phiên bản? Sửa danh mục có làm báo cáo cũ đổi ý nghĩa không? Cần thể hiện tên cũ và tên mới như thế nào?
7. **Quyền lợi và tiền:** Ai xác nhận phần mỗi bên chịu? Khi chưa được duyệt, giao diện ghi “dự kiến” ở đâu? Điều chỉnh, từ chối chi trả và hoàn tiền đi qua ai?
8. **Ngoại lệ:** Ai xử lý thiếu ánh xạ, mã hết hiệu lực, kết quả không tìm được lệnh hoặc đối tác chưa xác nhận hủy? Có thời hạn và trạng thái theo dõi nào?
9. **Quyền truy cập:** Ai đề xuất, ai duyệt, ai phát hành? Nhóm tích hợp cần xem đến đâu trong dữ liệu người bệnh và kết quả?
10. **Tác động liên phân hệ:** Thay đổi có ảnh hưởng lịch đang giữ chỗ, chỉ định đang thực hiện, gói dịch vụ, khoản thu đã thu hoặc yêu cầu bảo hiểm đang xử lý không?

Đầu ra hữu ích là một mô hình danh tính, bảng ánh xạ có ngữ cảnh và hiệu lực, quy tắc chọn phiên bản, ma trận quyền và tập tình huống kiểm thử có dữ liệu cụ thể. Một bảng Excel chỉ có “mã - tên - giá” không đủ diễn đạt những quyết định này.

## Checklist nghiệm thu

- [ ] Mỗi dịch vụ có ID/mã trong miền sở hữu xác định; mã đã phát sinh giao dịch không được cấp lại cho dịch vụ khác.
- [ ] Hai dòng cùng tên trên ứng dụng vẫn được phân biệt khi chọn; dữ liệu giao dịch lưu đúng ID, không chỉ tên.
- [ ] Mỗi ánh xạ xác định đối tác/bên chi trả, hệ thống, miền mã, chiều trao đổi và phiên bản; không tra chuỗi mã đơn lẻ.
- [ ] Kiểm thử đầu/cuối khoảng hiệu lực theo quy ước `[valid_from, valid_to)` và chặn cấu hình chồng hiệu lực mơ hồ.
- [ ] Mốc chốt mã thanh toán, biểu giá và mã đối tác được đặc tả riêng; tái hiện được giao dịch qua ngày đổi mã/giá.
- [ ] Ca bảo hiểm mục 6 đối chiếu được 126.000 + 54.000 = 180.000 đồng; dự kiến, đã duyệt và đã thu được thể hiện riêng cho từng bên.
- [ ] Lịch, lượt khám, chỉ định, kết quả, khoản thu và dòng tiền có liên kết nhưng không dùng mã dịch vụ thay định danh giao dịch.
- [ ] Ca A và B phát hiện đúng xung đột lịch sau chuẩn hóa dịch vụ/gộp hồ sơ; không tự xóa lịch hoặc tự gộp giao dịch.
- [ ] Ca C giữ chứng từ gốc, giảm phải thu và theo dõi hoàn 180.000 đồng riêng; yêu cầu lặp không tạo lần hoàn thứ hai.
- [ ] Ca D gắn bản điều chỉnh đúng lệnh cũ, giữ bản trước và nhật ký duyệt; không tự thêm chỉ định hay khoản thu.
- [ ] Người đặt lịch không sửa được ánh xạ thanh toán; nhật ký và thông điệp đối tác chỉ lộ dữ liệu cần thiết theo quyền.
- [ ] Ca E thiếu ánh xạ được chặn/hàng chờ có người xử lý; dịch vụ ngừng mới vẫn giữ liên kết và ánh xạ cho lệnh cũ đang mở.

## Kết luận

**Mã dịch vụ định danh dịch vụ; tên hiển thị giúp con người nhận biết; mã thanh toán phục vụ phân loại và xử lý khoản phải thu/chi trả; mã đối tác phục vụ trao đổi trong một miền mã cụ thể.** Chúng liên quan nhưng không thay thế cho nhau.

Trong phân tích vận hành y tế, cần giữ đúng dịch vụ qua từng lịch hẹn, lượt khám, chỉ định, kết quả và khoản thu; chốt đúng phiên bản áp dụng; bảo toàn lịch sử khi đổi tên, gộp hồ sơ, hủy đã thu tiền hoặc điều chỉnh kết quả. Nhờ đó, mỗi bên có thể đối chiếu cùng một giao dịch mà không nhầm danh tính, không mất dấu và không tự suy quyền lợi từ một chuỗi mã.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu khái niệm và mô hình trao đổi dữ liệu, không xác lập biểu giá, tỷ lệ bảo hiểm hay chính sách vận hành bắt buộc tại Việt Nam. Các mã DEMO trong bài không phải mã chuẩn do HL7 cấp; sản phẩm mẫu không phải thông điệp FHIR đã được kiểm định.

1. [HL7 FHIR R5 — Datatypes: Coding](https://hl7.org/fhir/R5/datatypes.html#Coding). Tra cứu `system`, `version`, `code`, `display` và lý do không tính toán chỉ từ nhãn hiển thị.
2. [HL7 FHIR R5 — ConceptMap, Scope and Usage](https://hl7.org/fhir/R5/conceptmap.html). Tra cứu chiều ánh xạ, ngữ cảnh sử dụng, quan hệ ngữ nghĩa và nhu cầu thêm điều kiện khi có nhiều đích.
3. [HL7 FHIR R5 — ChargeItem, Scope and Boundaries](https://hl7.org/fhir/R5/chargeitem.html). Tra cứu mã hạng mục, ngữ cảnh cung cấp và ranh giới giữa dữ liệu phục vụ tính phí với giao dịch tiền; không đồng nhất mã hạng mục với số tiền thực thu.
4. [HL7 FHIR R5 — ServiceRequest, Scope and Usage](https://hl7.org/fhir/R5/servicerequest.html). Tra cứu yêu cầu cung cấp dịch vụ và liên hệ với báo cáo kết quả để phân biệt mã dịch vụ trong danh mục với định danh chỉ định phát sinh.
