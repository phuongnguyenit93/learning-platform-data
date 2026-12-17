# Gắn kết quả với đúng người bệnh, lượt khám, chỉ định và lần thực hiện

> **Trọng tâm:** Một kết quả chỉ được đưa vào đúng ngữ cảnh sử dụng khi toàn bộ chuỗi định danh và quan hệ của nó đã được xác nhận. Đúng người bệnh nhưng sai lượt khám, sai chỉ định hoặc sai lần thực hiện vẫn là sai liên kết. Nhận được tệp không đồng nghĩa với được phép công bố; đính chính kết quả không tự tạo một dịch vụ hay một khoản thu mới.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ được chuỗi hồ sơ người bệnh → lượt khám → chỉ định → lần thực hiện → định danh và phiên bản kết quả, đồng thời phân biệt nó với lịch hẹn và dòng viện phí.
2. Nêu được điều kiện chấp nhận liên kết, bằng chứng cần có và trường hợp phải đưa vào hàng đợi bất đồng.
3. Thiết kế cách xử lý gửi lại, đến sai thứ tự và đính chính mà không ghi đè lịch sử hoặc thu tiền hai lần.
4. Chỉ ra vai trò nào được đề xuất, xác nhận, công bố, xem và điều chỉnh tài chính; mỗi hành động phải để lại dấu vết gì.
5. Đối chiếu một ca giả lập từ lúc nhận sự kiện đến công bố đúng phiên bản, xử lý hủy dòng trùng và hoàn tiền có chứng từ.

## 1. Bối cảnh và phạm vi áp dụng

Bài thuộc chương **Quản lý kết quả** của **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào vận hành dữ liệu từ hồ sơ, lịch, lượt, chỉ định, kết quả tới viện phí và bảo hiểm. Kiến thức BA nền tảng như mô hình hóa quy trình, phân tích bên liên quan, đặc tả quy tắc và tiêu chí nghiệm thu đã có trong BUSINESS_ANALYSIS; tại đây chúng được áp dụng vào bài toán liên kết dữ liệu hành chính của miền y tế.

Tất cả tổ chức, mã hồ sơ, dịch vụ, sự kiện và số tiền trong bài đều **giả lập**. Nội dung kết quả được biểu diễn bằng `PAYLOAD-A`, `PAYLOAD-B` hoặc tham chiếu tệp mờ, không có nội dung chuyên môn. Bài không hướng dẫn kỹ thuật thực hiện dịch vụ, không mô tả tác nhân hoặc vật liệu, không dùng trị số lâm sàng, không diễn giải kết quả và không đưa ra chẩn đoán hay điều trị. Các quy tắc tài chính, quyền hạn và thời hạn xử lý nêu dưới đây là hợp đồng vận hành của tình huống học tập, không phải chính sách áp dụng chung cho cơ sở thực tế.

## 2. Vì sao không thể chỉ tìm theo tên người bệnh?

Giả sử cùng hồ sơ `NB-041` có hai lượt `LK-101` và `LK-102`. Mỗi lượt đều có một chỉ định mang mã dịch vụ hành chính `DV-A`. Một bản gửi về có đúng `NB-041` nhưng chỉ ghi tên dịch vụ. Nếu hệ thống tự chọn lượt đang mở hoặc chỉ định tạo gần nhất, bản gửi có thể xuất hiện trong lượt khác với lượt phát sinh yêu cầu.

Sai sót này vẫn xảy ra dù mọi mã riêng lẻ đều tồn tại. Kiểm tra “có người bệnh, có lượt, có chỉ định” chưa đủ; cần kiểm tra **các đối tượng có thuộc cùng chuỗi được phép hay không**. Số điện thoại, họ tên, ngày sinh và tên dịch vụ có thể giúp nhân viên tìm kiếm ứng viên trong phạm vi được phép, nhưng không thay bằng chứng định danh và không phải khóa để tự động gắn kết quả.

Hậu quả vận hành cần phòng ngừa gồm:

- Màn hình của một lượt hiển thị dữ liệu không thuộc lượt đó.
- Một bên nhận tài liệu không đúng phạm vi quyền hoặc không đúng phiên bản.
- Tiếp nhận bản gửi lại như kết quả mới, rồi tính thêm số lượng dịch vụ.
- Mất nguồn gốc vì người sửa thay mã trực tiếp trong bản nguồn.
- Hồ sơ nghi trùng bị hợp nhất để “cho khớp” kết quả dù chưa có quyết định phê duyệt.
- Kết quả sửa đã tới nhưng cổng xem, hàng đợi xuất bản hoặc đối tác vẫn dùng bản cũ.

## 3. Phân biệt các đối tượng trước khi đặt quy tắc

| Đối tượng | Câu hỏi hành chính nó trả lời | Không được suy ra tự động |
|---|---|---|
| Người và hồ sơ người bệnh | Bản ghi này đại diện cho ai trong phạm vi đơn vị nào? | Hai hồ sơ giống tên là cùng người |
| Lịch hẹn | Dự kiến tiếp nhận ở đâu, vào lịch nào? | Có lịch hẹn nghĩa là đã có lượt thực tế |
| Lượt khám hoặc lượt tiếp nhận | Đợt tương tác hành chính nào đang quản lý hoạt động? | Kết quả gửi đến hôm nay thuộc lượt hôm nay |
| Chỉ định hoặc yêu cầu dịch vụ | Yêu cầu nào đã được tạo, cho hồ sơ nào, thuộc lượt nào? | Có yêu cầu nghĩa là đã thực hiện hoặc phải thu phí |
| Lần thực hiện | Sự kiện thực hiện được nguồn có thẩm quyền ghi nhận, để phân biệt các lần của cùng yêu cầu | Có bản sửa kết quả nghĩa là có lần thực hiện mới |
| Định danh kết quả | Chuỗi kết quả nghiệp vụ nào đang được quản lý? | Mỗi lần nhận thông điệp là một chuỗi mới |
| Phiên bản kết quả | Bản cụ thể nào của chuỗi đó, thay thế hoặc bổ sung bản nào? | Số phiên bản lớn hơn luôn được phép công bố |
| Báo cáo và tệp đính kèm | Gói tài liệu nào chứa hoặc tham chiếu các phần kết quả? | Tên tệp hoặc đường dẫn tải xuống là định danh nghiệp vụ |
| Thông điệp truyền nhận | Lần trao đổi nào đã được nhận và xác nhận kỹ thuật? | ACK truyền nhận là chấp nhận liên kết hay công bố |
| Dòng phí, khoản thu, khoản hoàn | Nghĩa vụ và giao dịch tài chính nào đã được duyệt? | Số tệp, số phiên bản hoặc số lần gửi là số lượng tính phí |

Trong mô hình của bài, một chỉ định có thể có nhiều lần thực hiện được ghi nhận riêng; một lần thực hiện có thể có nhiều phần kết quả và nhiều phiên bản. Quan hệ cụ thể, giới hạn số lượng và điều kiện được phép phải được chốt trong hợp đồng tích hợp. Không áp đặt quan hệ một-một chỉ vì màn hình hiện tại có một ô kết quả.

Một báo cáo cũng có thể bao gồm nhiều phần. Nếu thiết kế cho phép báo cáo liên quan nhiều chỉ định hoặc nhiều lần thực hiện, phải quản lý danh sách liên kết rõ ràng và kiểm tra từng phần. Không lấy liên kết của phần đầu để áp dụng cho cả báo cáo.

## 4. Chuỗi khóa và bằng chứng liên kết

### 4.1. Mỗi khóa cần có phạm vi phát hành

Chuỗi `041` ở hai cơ sở có thể chỉ hai hồ sơ khác nhau. Với mọi định danh từ bên ngoài, cần biết tối thiểu **không gian cấp mã + giá trị mã**. Nếu tổ chức hoặc cơ sở không nằm trong không gian cấp mã thì phải có trường phạm vi riêng được định nghĩa nhất quán.

Ví dụ các khóa của tình huống giả lập:

| Loại khóa | Ví dụ | Ý nghĩa |
|---|---|---|
| Hồ sơ | `(CS-A.HOSO, NB-041)` | Hồ sơ trong không gian cấp mã của cơ sở A |
| Lượt | `(CS-A.LUOT, LK-101)` | Lượt thuộc hồ sơ trên |
| Chỉ định | `(CS-A.YEUCAU, CD-111)` | Yêu cầu thuộc `LK-101` |
| Lần thực hiện | `(NGUON-X.THUCHIEN, TH-511)` | Sự kiện do nguồn X quản lý, đã có liên kết được xác nhận về `CD-111` |
| Kết quả | `(NGUON-X.KETQUA, KQ-701)` | Định danh nghiệp vụ ổn định của một chuỗi kết quả |
| Phiên bản | `KQ-701 / ban-02` | Bản cụ thể, có quan hệ với bản trước |
| Sự kiện nguồn | `(NGUON-X.SUKIEN, SK-882)` | Khóa chống xử lý lặp cho một sự kiện truyền nhận |

Các mã trên là ký hiệu nghiệp vụ, không phải yêu cầu dùng cấu trúc chuỗi này trong mọi hệ thống. Không đánh đồng khóa cơ sở dữ liệu nội bộ, mã nghiệp vụ do bên ngoài cấp và định danh tài nguyên trên một máy chủ trao đổi dữ liệu.

### 4.2. Kiểm tra cả nút và cạnh

Với một bản kết quả đến, các điều kiện cần được xem xét theo thứ tự:

1. **Nguồn hợp lệ:** nguồn gửi nằm trong hợp đồng, đúng tổ chức và phạm vi dịch vụ được tiếp nhận.
2. **Khóa giải được duy nhất:** mỗi mã quy chiếu đến đúng một bản ghi trong phạm vi đó, hoặc đến một ánh xạ đã được phê duyệt còn hiệu lực.
3. **Người bệnh nhất quán:** hồ sơ trên kết quả tương thích với chủ thể của lượt, chỉ định và lần thực hiện; nghi trùng nhưng chưa duyệt không được coi là tương đương.
4. **Lượt nhất quán:** chỉ định thuộc lượt được khai báo, hoặc có ngoại lệ liên lượt đã được phê duyệt và lưu bằng chứng. Không tự chuyển sang lượt đang mở.
5. **Chỉ định nhất quán:** lần thực hiện phải liên quan đến yêu cầu này theo bằng chứng từ hệ thống có thẩm quyền; mã dịch vụ trùng không đủ.
6. **Lần thực hiện nhất quán:** kết quả hoặc từng phần kết quả có liên kết rõ với sự kiện thực hiện; không tạo một sự kiện thực hiện giả để làm đủ chuỗi.
7. **Phiên bản nhất quán:** biết bản này là mới, gửi lại, thay thế, bổ sung hay bị rút; không chọn theo thời điểm nhận cuối cùng.
8. **Quyền và điều kiện sử dụng:** qua cổng liên kết chưa có nghĩa mọi người nhận đều được xem; kiểm tra công bố và truy cập riêng.

Nếu hợp đồng cho phép chuyển yêu cầu giữa đơn vị, lịch hoặc lượt, cần giữ mối quan hệ trước/sau, người duyệt và thời điểm hiệu lực. “Đã chuyển” không có nghĩa được sửa ngược lịch sử của bản nguồn để trông như chưa từng thay đổi.

### 4.3. Ánh xạ liên cơ sở và hồ sơ nghi trùng

Bảng ánh xạ không chỉ gồm hai mã. Nó cần có loại đối tượng, hai không gian mã, bằng chứng, người đề xuất, người duyệt, trạng thái, hiệu lực và lý do rút hoặc thay thế. Chỉ một ánh xạ người bệnh không tự cấp phép ánh xạ lượt và chỉ định.

Ví dụ `NB-041` và `NB-094` đang trong hàng đợi rà soát hồ sơ nghi trùng. Bản gửi theo `NB-094` nhưng yêu cầu thuộc `NB-041` phải chờ xác minh. Nhân viên liên kết kết quả không có quyền tự hợp nhất hai hồ sơ. Nếu sau này hợp nhất được phê duyệt, lưu cả mã nguồn lẫn mã chuẩn, quyết định hợp nhất và liên kết phiên bản; không làm mất khả năng truy về bản nhận ban đầu.

## 5. Mô hình dữ liệu vận hành tối thiểu

Bảng sau là đề xuất thiết kế của tình huống, không phải lược đồ chuẩn bắt buộc:

| Nhóm | Trường hoặc chứng cứ nên có | Mục đích |
|---|---|---|
| Nguồn | Đơn vị gửi, hệ thống gửi, phiên bản hợp đồng, mã sự kiện nguồn | Xác định thẩm quyền, phạm vi và chống lặp |
| Bản nhận | Mã tiếp nhận, thời điểm nhận, mã băm nội dung, tham chiếu bản gốc bất biến | Chứng minh đã nhận gì; mã băm không thay thế xác thực nguồn |
| Chuỗi định danh | Khóa hồ sơ, lượt, yêu cầu, lần thực hiện, từng phần kết quả | Kiểm tra toàn bộ quan hệ |
| Phiên bản | Định danh chuỗi, mã bản nguồn, quan hệ thay thế/bổ sung, bản đang được chấp nhận | Phân biệt mới và sửa; giữ lịch sử |
| Quyết định liên kết | Đích đề xuất, đích được duyệt, luật áp dụng, bằng chứng, người xử lý và người duyệt | Giải thích vì sao được gắn |
| Công bố | Phiên bản, đối tượng nhận, phạm vi, mục đích, quyết định cho phép, trạng thái gửi | Không mở quyền bằng trạng thái liên kết |
| Ngoại lệ | Mã bất đồng, mức ảnh hưởng hành chính, chủ sở hữu, hạn xử lý theo hợp đồng, lịch sử bàn giao | Không để bản nhận bị thất lạc |
| Tài chính | Tham chiếu dòng dịch vụ, khóa ghi nhận một lần, quyết định điều chỉnh, chứng từ thu/hoàn | Chặn tính phí theo số bản nhận |

Tách ít nhất các mốc **phát sinh tại nguồn**, **nguồn phát hành bản**, **bên nhận tiếp nhận**, **chấp nhận liên kết** và **công bố cho từng nơi**. Kết quả đến trễ không có nghĩa nó thuộc lượt mới nhất. Đồng hồ hai hệ thống có thể lệch; khi chưa đủ bằng chứng thứ tự phiên bản, chuyển bất đồng thay vì lấy giờ máy nhận làm chân lý.

Không sao chép nội dung kết quả vào ghi chú xử lý bất đồng hoặc log thông dụng. Người điều phối thường chỉ cần mã, nguồn, quan hệ đang vướng và trạng thái xử lý. Tệp mờ vẫn phải có quyền truy cập, vì “không đọc nội dung trong bài” không làm tài liệu thực tế mất tính riêng tư.

### Liên hệ có giới hạn với FHIR R4

FHIR R4 có các trường tham chiếu giúp trao đổi quan hệ, nhưng không thay toàn bộ quy tắc quản trị ở trên. `ServiceRequest` biểu diễn một yêu cầu; nó có chủ thể và có thể có ngữ cảnh lượt. Cách phân vai nguồn và tính hợp lệ của liên kết vẫn cần hợp đồng địa phương. [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html).

`DiagnosticReport` có `identifier`, `basedOn`, `subject`, `encounter` và các tham chiếu `result`. Đặc biệt, ngữ nghĩa `encounter` ở đây gắn với sự kiện khi yêu cầu được tạo; không tùy tiện dùng nó thay mọi khái niệm lượt thực hiện của ứng dụng. [HL7 FHIR R4 – DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

`Observation` có `basedOn` và `partOf` với các loại đích được định nghĩa trong chuẩn. Không thể vì bài có đối tượng nội bộ “lần thực hiện” mà tự coi mọi mã nội bộ là đích hợp lệ của `partOf`. Cần chọn tài nguyên, hồ sơ ràng buộc và ánh xạ được thống nhất. Bài không đi vào nội dung chuyên môn của tài nguyên này. [HL7 FHIR R4 – Observation](https://hl7.org/fhir/R4/observation.html).

## 6. Luồng nhận, xác minh và sử dụng

```mermaid
flowchart TD
    A[Nhận sự kiện từ nguồn đã cấu hình] --> B[Lưu bản nhận và dấu vết]
    B --> C{Sự kiện đã nhận?}
    C -->|Cùng khóa và cùng nội dung| D[Ghi nhận gửi lại - không tạo hiệu lực mới]
    C -->|Cùng khóa nhưng khác nội dung| Q[Hàng đợi bất đồng có người phụ trách]
    C -->|Chưa nhận| E[Giải chuỗi khóa và đối chiếu quan hệ]
    E --> F{Đủ bằng chứng nhất quán?}
    F -->|Không| Q
    F -->|Có| G[Xác nhận liên kết và phiên bản theo thẩm quyền]
    Q --> H[Đối chiếu nguồn và xử lý được phê duyệt]
    H --> E
    G --> I{Đủ điều kiện công bố và người nhận có quyền?}
    I -->|Không| J[Giữ hạn chế sử dụng - theo dõi lý do]
    I -->|Có| K[Công bố đúng bản cho đúng phạm vi]
    G --> L[Đối chiếu dịch vụ và tài chính độc lập]
    L --> M[Không sinh phí từ số lần gửi hay số bản sửa]
```

Trong sơ đồ, “ghi nhận gửi lại” vẫn lưu dấu sự kiện truyền nhận cần thiết nhưng không tạo lại liên kết, thông báo hay phí. Một ACK kỹ thuật chỉ xác nhận bước mà hợp đồng ACK quy định. Nếu hệ thống cần thông báo đã kiểm tra liên kết hoặc đã công bố, đó là trạng thái phản hồi khác, tránh khiến bên gửi hiểu nhầm “đã nhận” thành “đã được dùng”.

### 6.1. Tách ba trục trạng thái

| Trục | Ví dụ trạng thái nội bộ của bài | Ý nghĩa |
|---|---|---|
| Tiếp nhận và liên kết | Đã nhận, chờ quan hệ, bất đồng, đã chấp nhận, liên kết bị thay thế | Chuỗi định danh đã được xử lý đến đâu |
| Sử dụng và phân phối | Chưa đủ điều kiện, được công bố, đã gửi từng nơi, cần thu hồi, đã xác nhận thu hồi | Bản nào được phép xuất hiện ở đâu |
| Tài chính | Chưa đối chiếu, đã xác nhận dòng phí, chờ điều chỉnh, đã điều chỉnh, chờ hoàn, đã hoàn | Nghĩa vụ và tiền thực tế đã thay đổi chưa |

Đây là nhãn nội bộ minh họa, không phải bộ trạng thái FHIR. Ví dụ một bản đã chấp nhận liên kết nhưng chưa được công bố vẫn là tình huống bình thường. Một bản bị rút khỏi nơi nhận không tự xóa chứng từ thu. Trạng thái “chờ hoàn” không có nghĩa tiền đã ra khỏi quỹ.

### 6.2. Điều kiện đóng một bất đồng

Một mục bất đồng cần có: mã bản nhận, chuỗi khóa gốc, quan hệ đang vướng, lý do chặn, chủ sở hữu, bên cung cấp bằng chứng, quyền xử lý, thời hạn theo hợp đồng và phương án khi quá hạn. Phản hồi từ nguồn phải được gắn vào đúng mục, không trao đổi rời rạc rồi chỉ đánh dấu “đã xong”.

Chỉ đóng khi có quyết định rõ: chấp nhận theo bằng chứng, thay bằng bản nguồn sửa, từ chối có lý do hoặc xác nhận không sử dụng và hoàn thành tác vụ liên quan. Khi chờ nguồn, giữ hạn chế sử dụng; không tự đoán cho nhanh. Một mục bị bàn giao phải có người nhận trách nhiệm, tránh đóng hàng đợi của nhóm này nhưng làm mất việc của nhóm sau.

Nếu một nhánh tài chính còn mở, có thể đóng việc liên kết theo quy trình nhưng phải giữ liên kết đến việc tài chính chưa xong. Không dùng một nút “hoàn tất” để xóa tất cả nghĩa vụ còn lại.

## 7. Bất đồng thường gặp và cách ra quyết định

| Tình huống | Hành vi cần có | Không được làm |
|---|---|---|
| Đúng hồ sơ nhưng sai lượt | Chặn liên kết; đối chiếu yêu cầu và nguồn lượt; lưu quyết định sửa | Chọn lượt đang mở |
| Tất cả mã đều có nhưng `TH-511` thuộc chỉ định khác | Chặn vì cạnh quan hệ sai; yêu cầu bằng chứng từ nguồn quản lý lần thực hiện | Chỉ kiểm tra sự tồn tại từng mã |
| Thiếu lượt trong thông điệp | Chỉ bổ sung đích từ chuỗi có thẩm quyền nếu hợp đồng cho phép và có một đích duy nhất; lưu nguồn suy dẫn | Lấy lượt gần nhất hoặc suy từ ngày nhận |
| Thiếu lần thực hiện | Chờ thông tin hoặc quy trình ngoại lệ được duyệt; không tạo bản ghi thực hiện giả | Coi có tệp là đã có lần thực hiện |
| Mã hồ sơ nghi trùng | Chuyển đúng nhóm quản lý định danh, giữ phạm vi hạn chế | Tự hợp nhất để nhận kết quả |
| Hai cơ sở dùng cùng mã ngắn | Tra theo không gian cấp mã, kiểm tra ánh xạ liên cơ sở | Bỏ phần phạm vi rồi gắn theo chuỗi giống nhau |
| Bản cũ đến sau bản mới | Lưu lịch sử nhận; không hạ con trỏ bản đang được dùng; kiểm tra quan hệ phiên bản | Lấy bản nhận sau cùng |
| Cùng mã sự kiện, cùng nội dung | Xử lý lặp an toàn, trả trạng thái nhất quán | Gửi thêm thông báo hoặc tạo thêm phí |
| Cùng mã sự kiện, nội dung khác | Cách ly bất đồng định danh sự kiện; đối chiếu nguồn | Ghi đè vì “bản mới hơn” |
| Yêu cầu đã bị hủy | Xác minh quan hệ và trạng thái tại các mốc; không bỏ bản nhận; xử lý quyền dùng và tài chính riêng | Tự khôi phục yêu cầu, tự thu phí hoặc xóa lịch sử |
| Quyền người nhận đã bị rút | Đánh giá lại quyền trước khi cấp tải hoặc phát hành; ngăn gửi tiếp ngoài phạm vi | Dùng quyền lưu từ lần xử lý trước |
| Nguồn tạm không truy cập được | Giữ mục chờ, chủ sở hữu và nhịp đối chiếu theo hợp đồng | Mở quyền tạm thời chỉ vì quá hạn chờ |

Mức độ tự động hóa nên phụ thuộc vào độ rõ của bằng chứng, không chỉ vào khối lượng hàng đợi. Trường hợp một-một đã được hợp đồng xác nhận có thể tự động chấp nhận; trường hợp nhiều ứng viên hoặc xung đột phải để lại một quyết định có thẩm quyền.

## 8. Phiên bản, đính chính và chống xử lý lặp

### 8.1. Ba tình huống khác nhau

- **Gửi lại:** cùng sự kiện nghiệp vụ được truyền thêm lần nữa, nội dung không đổi. Không sinh hiệu lực nghiệp vụ lần hai.
- **Phiên bản sửa:** cùng chuỗi kết quả có một bản mới theo quan hệ sửa/thay thế đã xác nhận. Giữ bản cũ, lưu lý do và quyết định cho bản mới.
- **Lần thực hiện khác:** có mã sự kiện thực hiện riêng và bằng chứng hợp lệ, có thể phát sinh chuỗi kết quả riêng theo hợp đồng. Không suy ra điều này từ việc có tệp mới.

Khóa chống lặp phải được thống nhất giữa nguồn và bên nhận. Ví dụ: không gian nguồn + mã sự kiện, kèm kiểm tra nội dung. Không dùng duy nhất tên tệp, thời gian nhận hoặc mã người bệnh. Định danh phiên bản kết quả cần được quản lý riêng với định danh sự kiện truyền nhận, vì một bản có thể được truyền nhiều lần.

### 8.2. Đính chính liên kết đã chấp nhận

Khi phát hiện một liên kết trước đó sai, không chỉ sửa ô mã và để các nơi nhận tiếp tục giữ bản cũ. Quy trình hành chính cần:

1. Ghi nhận sự cố, phiên bản và mọi nơi đã phân phối theo phạm vi được phép.
2. Hạn chế sử dụng liên kết cũ bằng thẩm quyền phù hợp; không làm mất dấu vết nó từng được chấp nhận.
3. Đối chiếu nguồn, tách lỗi định danh, lỗi ánh xạ và lỗi phân phối; người xử lý không tự kết luận nội dung chuyên môn.
4. Lập quyết định liên kết mới có căn cứ, chỉ rõ thay thế liên kết nào; giữ nguyên bằng chứng nguồn cũ.
5. Kiểm tra lại quyền cho từng đích đúng; gửi thông báo sửa hoặc thu hồi theo hợp đồng, hạn chế tiết lộ thêm thông tin cho đích sai.
6. Theo dõi xác nhận của từng nơi nhận, bản lưu trung gian và tác vụ chờ; không coi một lần gửi thông báo là mọi nơi đã sửa.
7. Chuyển việc rà soát tài chính nếu có dòng phí bị tác động. Nếu chỉ sửa liên kết hoặc phiên bản mà dịch vụ không đổi, giữ nguyên số lượng và số tiền.

Đính chính nguồn và đính chính ánh xạ bên nhận là hai loại quyết định khác nhau. Nếu nguồn gửi sai mã, cần bản sửa hoặc bằng chứng được hợp đồng chấp nhận từ nguồn có thẩm quyền. Nếu ánh xạ nội bộ sai, lưu phiên bản ánh xạ mới cùng lý do. Không chỉnh sửa bản nhận gốc để che vị trí xảy ra lỗi.

### 8.3. Dữ liệu đến lệch thứ tự và xử lý đồng thời

Trong hợp đồng giả lập, `ban-02` khai báo thay thế `ban-01`. Nếu `ban-02` đến trước mà cần bản trước để kiểm tra, đưa vào chờ quan hệ phiên bản; khi đủ bằng chứng mới quyết định. Nếu hợp đồng cho phép xác minh chuỗi trực tiếp tại nguồn, lưu bằng chứng đã xác minh. Không nhận mọi bản có số lớn hơn mà không kiểm tra thẩm quyền và trạng thái.

Hai nhân viên có thể cùng mở một mục bất đồng. Khi quyết định thứ nhất đã thay đổi phiên bản mục, quyết định thứ hai phải kiểm tra lại trạng thái thay vì ghi đè. Nếu lúc xử lý quyền bị thu hồi, chính sách thay đổi hoặc nguồn rút bản, cần đánh giá lại trước công bố. Quyết định liên kết, cập nhật bản hiện hành và phát lệnh phân phối phải có cơ chế nhất quán, chống phát lại sau sự cố; BA cần mô tả hiệu lực mong muốn thay vì chỉ ghi “lưu thành công”.

## 9. Phân quyền, nguồn gốc và dấu vết

### 9.1. Ma trận trách nhiệm giả lập

| Vai trò | Được làm trong tình huống | Không tự làm |
|---|---|---|
| Tài khoản tích hợp | Gửi theo nguồn, nhận phản hồi, đối chiếu bản gửi của mình | Duyệt ngoại lệ hoặc thay quyền người nhận |
| Điều phối tiếp nhận | Xem metadata đủ xử lý, tạo mục bất đồng, chuyển đúng nhóm | Mở toàn bộ payload hoặc hợp nhất hồ sơ |
| Người rà soát liên kết | Kiểm tra chuỗi khóa và bằng chứng, đề xuất đích đúng | Tự phê duyệt ngoại lệ nhạy cảm của chính mình |
| Người phê duyệt được phân công | Xác nhận ngoại lệ trong phạm vi, nêu lý do, duyệt thay thế liên kết | Sửa bản nguồn hay duyệt ngoài tổ chức được giao |
| Quản lý định danh | Xử lý quan hệ hồ sơ và ánh xạ định danh theo quy trình riêng | Bỏ qua rà soát vì hàng đợi kết quả đang đông |
| Bộ phận công bố được ủy quyền | Công bố đúng bản khi đủ điều kiện, theo dõi sửa/thu hồi | Coi đã liên kết là mọi bên đều được xem |
| Tài chính | Đối chiếu dòng dịch vụ, duyệt điều chỉnh và chứng từ theo quyền | Suy phí từ số thông điệp, tự sửa quan hệ hồ sơ |
| Kiểm tra nội bộ | Tra quyết định, dấu vết và bằng chứng trong phạm vi kiểm tra | Dùng quyền kiểm tra để sửa dữ liệu nghiệp vụ |

Đây là cách tách nhiệm vụ của bài, không phải mô hình nhân sự bắt buộc. Với đơn vị nhỏ có thể một người có nhiều vai trò, nhưng hệ thống vẫn phải nêu vai trò được dùng cho từng hành động và các trường hợp không được tự duyệt. Quyền xem metadata không mặc nhiên bao gồm quyền tải payload.

### 9.2. Hai câu hỏi cần trả lời riêng

- **Nguồn gốc:** bản này được tạo hoặc sửa từ đâu, bởi tác nhân nào, dựa trên bản nào và qua quyết định gì?
- **Dấu vết sử dụng:** ai đã xem, đề xuất, duyệt, công bố, tải, gửi lại hoặc bị từ chối, trong ngữ cảnh quyền nào?

FHIR R4 `Provenance` mô tả thông tin về hoạt động và tác nhân tham gia tạo hoặc thay đổi phiên bản tài nguyên. Nó hữu ích để biểu diễn nguồn gốc, không tự chứng minh rằng mọi liên kết nghiệp vụ đều đúng. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html).

FHIR R4 `AuditEvent` hướng đến ghi nhận sự kiện cho nhật ký an ninh, có thể hỗ trợ kiểm tra truy cập và sử dụng. Nó không thay bản ghi kết quả hay quyết định liên kết. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Một dấu vết quyết định nên cho phép truy ra: đối tượng và phiên bản, nguồn, trạng thái trước/sau, người hoặc tài khoản thực hiện, vai trò, mục đích, thời điểm, lý do, mã hồ sơ bất đồng, bằng chứng phê duyệt và mã tương quan giao dịch. Bảo vệ dấu vết khỏi sửa trái phép và áp dụng quyền đọc riêng. Không ghi bí mật truy cập hay nội dung payload vào log chỉ để “đủ audit”. Thời gian lưu và quyền xóa phải theo chính sách áp dụng đã được xác định, không tự đặt số năm từ ví dụ học tập.

## 10. Sản phẩm mẫu: sai lượt, bản sửa, gửi lại và dòng thu trùng

### 10.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-A` tiếp nhận từ hệ thống giả lập `NGUON-X`. Hợp đồng của ca quy định mỗi kết quả trong ví dụ gắn đúng một lần thực hiện; mọi bản sửa của cùng chuỗi giữ số lượng dịch vụ không đổi. Hai lượt của cùng người bệnh có thể tồn tại đồng thời. Dùng các chuỗi đã được xác nhận sau:

| Hồ sơ | Lượt | Chỉ định | Lần thực hiện | Ghi chú |
|---|---|---|---|---|
| `NB-041` | `LK-101` | `CD-111` | `TH-511` | Chuỗi hợp lệ của dịch vụ giả lập A |
| `NB-041` | `LK-102` | `CD-211` | `TH-611` | Chuỗi riêng của lượt khác, không hoán đổi |
| `NB-041` | `LK-101` | `CD-112` | Chưa có | Yêu cầu nhập trùng, được đề nghị hủy theo quy trình riêng |

Một hồ sơ `NB-094` đang nghi trùng với `NB-041`, chưa được phê duyệt hợp nhất. Vì vậy hai mã chưa được sử dụng thay nhau. Toàn bộ khóa trong bảng phải hiểu kèm không gian cấp mã đã mô tả ở mục 4.

Bản nhận đầu:

```text
nguon = NGUON-X
su_kien_nguon = SK-881
ket_qua = KQ-701
phien_ban_nguon = ban-01
ho_so = NB-041
luot = LK-102
chi_dinh = CD-111
lan_thuc_hien = TH-511
payload_ref = PAYLOAD-A
```

Đây là bản mô tả hợp đồng nội bộ để học, không phải tài nguyên FHIR hợp lệ. Payload không được mở để đoán người bệnh hay nội dung.

### 10.2. Điểm quyết định và kết quả mong muốn

**Bước 1 – Nhận nhưng chưa chấp nhận liên kết.** Hệ thống lưu bản nhận `TN-901`, nhận diện nguồn và kiểm tra sự kiện chưa được xử lý. `CD-111` và `TH-511` thuộc `LK-101`, trong khi bản gửi ghi `LK-102`. Cả hai lượt đều thuộc `NB-041`, nhưng cạnh quan hệ sai. Tạo bất đồng `BD-301`, giao nhóm điều phối, hạn chế sử dụng. Không công bố vào `LK-102`, không sửa thành `LK-101` chỉ vì thấy có vẻ đúng và không tạo dòng phí.

**Bước 2 – Đối chiếu bằng chứng.** Người rà soát đối chiếu bản ghi yêu cầu và lần thực hiện có thẩm quyền; nguồn xác nhận lỗi trường lượt. Theo hợp đồng ca, nguồn gửi sự kiện mới `SK-882`, cùng `KQ-701`, `ban-02`, khai báo sửa `ban-01`, đổi lượt thành `LK-101`; các khóa còn lại và payload mờ vẫn được quản lý theo phiên bản. Người xử lý không sửa bản `TN-901` tại chỗ.

**Bước 3 – Chấp nhận đúng bản.** Hệ thống lưu `TN-902`, xác minh chuỗi và quan hệ sửa, ghi quyết định `QD-401`. `ban-01` được giữ trong lịch sử, ghi rõ không được chấp nhận liên kết; `ban-02` là bản được chấp nhận của chuỗi này. `BD-301` chỉ đóng sau khi đủ bằng chứng và quyết định. Việc đóng bất đồng không xóa hai bản nhận.

**Bước 4 – Công bố có điều kiện.** Bộ phận được phân quyền kiểm tra các điều kiện phát hành hành chính và người nhận thuộc phạm vi `LK-101`. Chỉ sau khi đủ điều kiện mới cấp quyền đến `ban-02`. Tài khoản chỉ thuộc `LK-102` mà không có quyền tương ứng không được xem. Nếu quyền của người nhận bị rút trong khi tác vụ gửi đang chờ, tác vụ phải kiểm tra lại và không tiếp tục gửi dựa trên quyền cũ.

**Bước 5 – Gửi lại không tạo hiệu lực mới.** `SK-882` được truyền thêm hai lần, cùng nội dung. Mỗi lần truyền có dấu vết tiếp nhận cần thiết, nhưng chỉ một hiệu lực chấp nhận liên kết, một lịch sử công bố cho mỗi đích theo quy tắc chống lặp và không có phí mới. Nếu `SK-882` lại đến với nội dung khác, không coi là gửi lại hợp lệ; tạo bất đồng xung đột sự kiện.

**Bước 6 – Cập nhật sau đó.** Giả sử nguồn có bản `ban-03` chỉ sửa metadata của tệp mờ và quan hệ thay thế đã được xác nhận. Đó vẫn là chuỗi `KQ-701` và lần `TH-511`. Giữ `ban-02`, cập nhật bản được phép dùng sau phê duyệt, xử lý các nơi nhận theo hợp đồng và không tăng số lượng dịch vụ. Nếu `ban-01` tới muộn sau đó, không hạ bản hiện hành về `ban-01`.

### 10.3. Nhánh hủy yêu cầu nhập trùng và đối chiếu tiền

Đây là nhánh quản trị dòng phí `CD-112`, **không phải hệ quả tự động của bản sửa kết quả**. Theo hợp đồng giả lập, tài chính đã xác minh `CD-112` là yêu cầu nhập trùng, chưa có lần thực hiện và được người có quyền duyệt hủy. Đã thu tiền trước khi phát hiện trùng. Bộ phận tài chính phải lập điều chỉnh cho chính dòng này; không gán kết quả của `CD-111` sang `CD-112` để hợp thức hóa khoản thu.

Phạm vi đối chiếu tiền dưới đây chỉ gồm `CD-111` và `CD-112` của `LK-101`; `CD-211` của lượt kia nằm ngoài phạm vi, không được cộng vào bảng.

| Dòng | Phí trước điều chỉnh | Người bệnh chịu | Bên chi trả BH giả lập chịu | Quyết định |
|---|---:|---:|---:|---|
| Dịch vụ A – `CD-111` | 600.000 đồng | 240.000 đồng | 360.000 đồng | Giữ nguyên một dòng hợp lệ |
| Dòng nhập trùng – `CD-112` | 200.000 đồng | 80.000 đồng | 120.000 đồng | Đảo dòng bằng điều chỉnh được duyệt |
| Tổng ban đầu | 800.000 đồng | 320.000 đồng | 480.000 đồng | Không phải tổng cuối cùng |
| Tổng sau điều chỉnh | 600.000 đồng | 240.000 đồng | 360.000 đồng | Không đổi theo số phiên bản kết quả |

Trước điều chỉnh, người bệnh đã nộp **320.000 đồng**; BH giả lập đã thanh toán **160.000 đồng**, toàn bộ khoản này đã đối chiếu vào dòng hợp lệ `CD-111`, chưa thanh toán phần của dòng trùng. Như vậy đã nhận tổng **480.000 đồng**. Sau khi điều chỉnh được duyệt:

- Nghĩa vụ người bệnh còn 240.000 đồng, nên có **80.000 đồng phải hoàn**, nhưng chưa được gọi là đã hoàn.
- Nghĩa vụ BH còn 360.000 đồng, đã nhận 160.000 đồng, nên **còn phải thu BH 200.000 đồng**.
- Không phải hoàn BH trong dữ kiện này vì khoản BH đã nhận chỉ thuộc dòng hợp lệ; nếu thực tế phân bổ khác thì cần nhánh đối chiếu riêng, không áp dụng máy móc.
- Trước khi hoàn: `480.000 đã nhận + 200.000 còn phải thu − 80.000 phải hoàn = 600.000 phí thuần`.
- Chỉ khi có chứng từ hoàn 80.000 đồng được xác nhận thành công mới ghi “đã hoàn”. Khi đó **tiền thuần đã nhận là 400.000 đồng**, còn phải thu BH 200.000 đồng: `400.000 + 200.000 = 600.000`.

Nếu lệnh hoàn thất bại hoặc chưa được xác nhận, giữ trạng thái chờ và nghĩa vụ hoàn; việc thử lại phải tham chiếu cùng giao dịch nghiệp vụ để không hoàn hai lần. Quyết định hủy, điều chỉnh phí, lệnh hoàn và xác nhận tiền ra là các bản ghi khác nhau, có liên kết và quyền riêng.

### 10.4. Tiêu chí nghiệm thu ca

- Bản `ban-01` không xuất hiện trong danh sách được phép dùng của `LK-102`; vẫn truy được bản gốc và lý do bị chặn theo quyền.
- `ban-02` chỉ được liên kết sau khi đủ bằng chứng sửa; chuỗi đích đúng là `NB-041 / LK-101 / CD-111 / TH-511`.
- Không dùng `NB-094` thay `NB-041` khi hợp nhất còn chờ duyệt.
- Gửi lại `SK-882` không tạo liên kết, thông báo hiệu lực hoặc phí trùng; cùng khóa nhưng khác nội dung bị chặn.
- Quyền người nhận được kiểm tra lại khi công bố hoặc tải; payload không rò vào log hoặc ghi chú hàng đợi.
- `ban-03`, nếu được duyệt dùng, thay con trỏ phù hợp nhưng không xóa `ban-02`, không sinh `TH` mới và không tăng phí.
- Điều chỉnh `CD-112` có bằng chứng và quyền tài chính riêng; kết quả không được chuyển sang dòng này để né hoàn tiền.
- Trạng thái tiền phân biệt phải hoàn 80.000 đồng với đã hoàn; chỉ sau xác nhận thành công mới còn tiền thuần 400.000 đồng và phải thu BH 200.000 đồng.

### 10.5. Phân tích các lựa chọn thiết kế

1. **Giữ bản nhận, thêm quyết định liên kết:** `TN-901` không bị sửa; `TN-902` và `QD-401` giải thích đường đi tới đích đúng. Thiết kế này cho phép đối chiếu sai ở nguồn hay ở ánh xạ nội bộ, kể cả khi quy tắc đã thay đổi về sau.
2. **Tách mã sự kiện khỏi mã chuỗi và phiên bản:** `SK-882` dùng chống xử lý lặp, còn `KQ-701 / ban-02` dùng truy bản. Do đó hai lần truyền lại không tăng hiệu lực, nhưng `ban-03` vẫn có thể được rà soát như một bản thay thế có căn cứ.
3. **Tách liên kết, phân phối và tài chính:** `QD-401` chỉ xác nhận chuỗi đúng, không cấp quyền tải và không phê duyệt hoàn. Ba cổng riêng ngăn việc sửa mã hồ sơ vô tình mở quyền hoặc làm thay đổi số tiền.
4. **Theo dõi quyết định khác với thực thi:** duyệt hoàn 80.000 đồng chưa chứng minh tiền đã ra; gửi yêu cầu sửa/thu hồi chưa chứng minh nơi nhận đã xử lý. Mỗi việc cần xác nhận riêng, chủ sở hữu và tham chiếu chống thực hiện lặp.

Sản phẩm nghiệm thu của ca là bộ chuỗi đã xác nhận ở mục 10.1, sáu bước xử lý ở mục 10.2, bảng điều chỉnh và phương trình đối chiếu ở mục 10.3, cùng các tiêu chí mục 10.4. Các thành phần này là quy tắc hành chính của ca, không phải hồ sơ FHIR hay hướng dẫn sử dụng nội dung payload.

## 11. Những câu hỏi BA cần chốt với các bên

1. Hệ thống nào có thẩm quyền cho hồ sơ, lượt, yêu cầu, lần thực hiện, kết quả và từng phiên bản? Khi mâu thuẫn, ai được quyết định và dựa trên bằng chứng nào?
2. Định danh có duy nhất trong phạm vi nào? Mã bị tái sử dụng hoặc chuyển cơ sở được xử lý ra sao? Có cho phép ánh xạ liên tổ chức không?
3. Quan hệ một-nhiều thực tế là gì? Một báo cáo nhiều phần có được chấp nhận từng phần không, và phần bị chặn có làm lộ nội dung khác không?
4. Trường nào bắt buộc để tự liên kết, trường nào được suy dẫn từ nguồn chuẩn, khi nào bắt buộc rà soát thủ công?
5. Mã sự kiện, mã chuỗi kết quả và mã phiên bản khác nhau thế nào? Cách nhận diện bản thay thế, bổ sung và rút là gì?
6. Khi bản đến trước quan hệ hoặc sau khi lượt đã đóng, ai giữ việc, thời hạn nào áp dụng và điều kiện mở lại hoặc chỉ bổ sung liên kết là gì?
7. Liên kết đã đúng nhưng chưa được công bố được hiển thị ở đâu? Từng nhóm được thấy metadata hay payload đến mức nào?
8. Khi sửa liên kết, các màn hình, bản xuất, hệ thống đối tác và hàng đợi gửi nào cần cập nhật? Ai kiểm tra xác nhận của từng nơi nhận?
9. Khóa ghi nhận phí một lần nằm ở dịch vụ/lần thực hiện nào theo hợp đồng? Sửa liên kết có thực sự làm thay đổi nghĩa vụ không? Ai duyệt điều chỉnh và chứng từ hoàn?
10. Dấu vết nào cần giữ để giải thích một quyết định tại thời điểm quá khứ, kể cả khi ánh xạ và quyền hiện tại đã đổi?

Kết quả phân tích nên thể hiện thành bảng nguồn có thẩm quyền, bảng quy tắc quan hệ, danh mục bất đồng, ma trận quyền, quy tắc phiên bản và tiêu chí kiểm thử. Không chỉ ghi một yêu cầu chung “hệ thống tự gắn đúng kết quả”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng đúng người bệnh làm điều kiện duy nhất | Một người có nhiều lượt và yêu cầu; kết quả có thể xuất hiện trong lượt sai | Kiểm tra toàn bộ cạnh: chặn `LK-102 / CD-111` vì yêu cầu thuộc `LK-101` |
| Dùng một trạng thái `hoan_tat` cho mọi thứ | Gộp các quyết định độc lập làm che mất chờ công bố, chờ sửa và chờ hoàn | Tách ba trục tiếp nhận/liên kết, sử dụng và tài chính; đóng bất đồng không tự đóng việc hoàn |
| Đổi trực tiếp mã trong bản nguồn | Bản nhận bị ghi đè nên không còn chứng minh được đã nhận gì | Giữ `TN-901`; thêm `TN-902` và quyết định có nguồn, phiên bản và lý do |
| Tăng phí mỗi khi có kết quả mới | Bản mới có thể chỉ là truyền lại hoặc sửa, gây thu lặp cùng một dịch vụ | Ghi nhận theo căn cứ dịch vụ được duyệt và khóa chống lặp; nhận lại `SK-882` không thêm dòng phí |
| Đánh dấu hoàn tiền ngay khi duyệt hủy | Nhầm quyết định với giao dịch thành công làm sai số tiền thực nhận | Tách điều chỉnh, phải hoàn và xác nhận hoàn; 80.000 đồng chỉ là đã hoàn khi có chứng từ thành công |
| Đóng bất đồng khi gửi yêu cầu hỏi nguồn | Chưa có câu trả lời nhưng người chịu trách nhiệm biến mất, bản nhận bị bỏ quên | Giữ trạng thái chờ, chủ sở hữu và hạn xử lý; chỉ đóng sau quyết định theo mục 6.2 |
| Chỉ sửa cơ sở dữ liệu trung tâm | Bỏ qua phân phối khiến nơi đã nhận tiếp tục giữ bản sai | Theo dõi từng đích, phiên bản đã nhận, yêu cầu sửa/thu hồi và xác nhận; chưa xác nhận thì giữ việc mở |
| Nhét mọi thông tin vào log | Sao chép payload tăng lộ dữ liệu mà vẫn thiếu căn cứ quyết định | Chỉ log metadata cần thiết; dẫn tới bằng chứng có quyền riêng, không sao chép payload hay bí mật truy cập |

## Bài thực hành

Các bài dưới đây là **ca riêng**, không cộng số tiền hoặc đối tượng của chúng vào ca xuyên suốt.

### Bài 1 – Mã tồn tại nhưng chuỗi sai

Hồ sơ `NB-B1` có hai lượt `LK-B1` và `LK-B2`. Yêu cầu `CD-B1` thuộc `LK-B1`, lần thực hiện `TH-B1` thuộc `CD-B1`. Bản nhận có `NB-B1 / LK-B2 / CD-B1 / TH-B1`, nguồn gửi hợp lệ và payload mờ `PAYLOAD-B`.

**Đầu ra:** lập bảng một dòng gồm quan hệ sai, trạng thái xử lý, nguồn bằng chứng cần đối chiếu; ghi thêm ít nhất hai hành động tự động bị cấm. Không chọn đích mới chỉ theo thời điểm tạo lượt.

### Bài 2 – Gửi lại hay phiên bản mới?

Nguồn Y gửi cùng mã sự kiện `EV-Y9` hai lần, cùng định danh kết quả `RS-Y1` và bản `V2`. Lần thứ hai có nội dung khác với lần đầu. Sau đó một sự kiện khác `EV-Y10` khai báo bản `V3` thay thế `V2` nhưng quan hệ nguồn chưa được xác nhận.

**Đầu ra:** lập bảng hai dòng phân loại lần nhận lại `EV-Y9` và bản `V3`; mỗi dòng nêu quyết định, bằng chứng còn thiếu và tác động đến bản đang dùng. Giải thích riêng vì sao hai tình huống không tự tạo phí.

### Bài 3 – Quyền bị rút khi đang chờ gửi

Một bản đã được chấp nhận liên kết đúng. Tác vụ công bố vào một nơi nhận vẫn đang chờ, trong lúc đó quyền của nơi nhận bị rút. Chưa có lần tải thành công nào được xác nhận.

**Đầu ra:** viết luồng bốn bước từ kiểm tra lại quyền đến ghi dấu vết và ngăn tác vụ chờ, nêu tối thiểu ba loại bằng chứng phải giữ. Bổ sung nhánh khi phát hiện nơi nhận khác đã tải bản cũ và giải thích vì sao ngăn gửi không cần xóa bản kết quả.

### Bài 4 – Đối chiếu tiền khi hủy dòng trùng

Trong ca độc lập này, một dòng hợp lệ có phí 900.000 đồng, người bệnh chịu 300.000 đồng và BH giả lập chịu 600.000 đồng. Một dòng nhập trùng có phí 150.000 đồng, chia người bệnh 50.000 đồng và BH 100.000 đồng. Người bệnh đã nộp tổng 350.000 đồng; BH đã trả 250.000 đồng, toàn bộ phân bổ vào dòng hợp lệ. Dòng trùng chưa có lần thực hiện, đã được duyệt hủy; hoàn tiền người bệnh chưa được xác nhận.

**Đầu ra:** tính phí thuần, số phải hoàn người bệnh, số phải thu BH, tiền thực nhận trước hoàn và tiền thuần sau khi hoàn thành công; viết hai phương trình đối chiếu. Thiết kế bảng quyết định bốn dòng cho: hủy được duyệt nhưng chưa hoàn, hoàn thành công, thử hoàn chưa có xác nhận và nhận phiên bản kết quả mới. Mỗi dòng ghi trạng thái tiền, điều kiện chuyển tiếp và cách tránh thực hiện lặp. Không tự coi một lần thử chưa rõ kết quả là thất bại để tạo lệnh hoàn mới.

## Đáp án gợi ý cho bài thực hành

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

`CD-B1` thuộc `LK-B1`, không thuộc `LK-B2`; do đó sai cạnh lượt–yêu cầu, dù hồ sơ người bệnh đúng. Giữ bản nhận và đưa vào bất đồng, hạn chế sử dụng. Đối chiếu nguồn quản lý yêu cầu, lượt và lần thực hiện, rồi xin bản sửa hoặc bằng chứng hợp lệ theo hợp đồng. Không tự đổi sang lượt đang mở hoặc lượt đoán đúng; không công bố hay tạo thêm dòng phí từ bản chưa xác nhận.

| Quan hệ sai | Trạng thái xử lý | Nguồn bằng chứng |
|---|---|---|
| `LK-B2 / CD-B1` không khớp; đích đã biết của yêu cầu là `LK-B1` | Bất đồng, chưa chấp nhận liên kết, hạn chế sử dụng | Bản ghi có thẩm quyền về lượt, yêu cầu và lần thực hiện |

</details>

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Cùng khóa sự kiện mà khác nội dung là xung đột, không phải gửi lại hợp lệ. `V3` là bản khai báo thay thế cần xác minh thẩm quyền và quan hệ phiên bản. Lưu bằng chứng, giữ mục bất đồng/chờ xác minh và chỉ cập nhật bản được dùng khi đủ điều kiện, có dấu vết quyết định. Không lấy bản đến sau làm đúng. Gửi lại hoặc sửa phiên bản không chứng minh có dịch vụ hoặc lần thực hiện mới, nên không tự sinh phí.

| Bản nhận | Quyết định và bằng chứng cần có | Bản đang dùng |
|---|---|---|
| Nhận lại `EV-Y9` khác nội dung | Chặn xung đột; đối chiếu hai bản và phản hồi có thẩm quyền của nguồn Y | Không ghi đè hay tự đổi con trỏ vì khóa sự kiện đã xung đột |
| `EV-Y10 / V3` khai báo thay `V2` | Chờ xác minh nguồn, quan hệ thay thế và quyết định liên kết/công bố theo quyền | Chưa nâng lên `V3`; bản trước chỉ tiếp tục được dùng nếu điều kiện và quyền của chính bản đó còn hợp lệ |

</details>

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Kiểm tra lại quyền tại thời điểm phát hành; chặn hoặc hủy hiệu lực tác vụ gửi tới nơi không còn quyền theo chính sách, lưu lý do và trạng thái. Giữ bản nguồn, quyết định liên kết, lịch sử quyền và sự kiện xử lý trong phạm vi được bảo vệ. Không xóa bản kết quả vì đây là vấn đề quyền phân phối, không phải bằng chứng bản nguồn không tồn tại. Nếu nơi khác đã tải bản cũ, tạo việc sửa/thu hồi theo hợp đồng, theo dõi xác nhận của nơi đó và không tiết lộ thêm dữ liệu cho đích sai.

Luồng bốn bước: **(1)** đọc quyền hiện hành của đúng đích và đúng bản; **(2)** từ chối công bố, chặn tác vụ chờ theo quyết định đó; **(3)** ghi trạng thái trước/sau, lý do, tác nhân và tham chiếu quyền, vẫn giữ bản nguồn cùng quyết định liên kết; **(4)** rà danh sách phân phối, mở nhánh sửa/thu hồi và theo dõi xác nhận nếu có nơi đã nhận. Quyền bị rút của một đích không tự kết luận mọi đích khác đều sai.

</details>

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

Phí thuần sau hủy là 900.000 đồng. Người bệnh chịu 300.000 đồng, đã nộp 350.000 đồng nên phải hoàn 50.000 đồng. BH chịu 600.000 đồng, đã trả 250.000 đồng nên còn phải thu 350.000 đồng. Tổng tiền đã nhận trước hoàn là 600.000 đồng.

Trước hoàn: `600.000 đã nhận + 350.000 phải thu − 50.000 phải hoàn = 900.000`.

Sau khi có xác nhận hoàn thành công, tiền thuần còn 550.000 đồng: `550.000 + 350.000 = 900.000`.

Khi chưa có xác nhận, không ghi đã hoàn. Phiên bản kết quả mới không tự làm đổi số lượng, nghĩa vụ hoặc giao dịch tiền; chỉ một quyết định tài chính riêng có căn cứ mới được điều chỉnh.

| Tình huống | Trạng thái tiền | Điều kiện chuyển tiếp và chống lặp |
|---|---|---|
| Hủy đã duyệt, chưa hoàn | Phí thuần 900.000; phải hoàn 50.000; thực nhận 600.000 | Gắn nghĩa vụ hoàn với quyết định và dòng trùng; không lặp lại điều chỉnh |
| Hoàn thành công | Đã hoàn 50.000; tiền thuần 550.000; còn phải thu BH 350.000 | Chỉ chuyển sau chứng từ xác nhận cùng giao dịch; lần gửi lại xác nhận không trừ thêm tiền |
| Thử hoàn chưa có xác nhận | Giữ chờ xác minh, chưa ghi đã hoàn | Đối chiếu trạng thái cùng giao dịch trước khi thử tiếp; không tạo nghĩa vụ hay lệnh chi độc lập thứ hai |
| Nhận phiên bản kết quả mới | Giữ nguyên trạng thái tiền đang có | Xử lý phiên bản và quyền riêng; không thêm dịch vụ hoặc số tiền từ bản mới |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đúng mã người bệnh nhưng tất cả khóa đều tồn tại vẫn chưa đủ để chấp nhận kết quả?
2. Khác nhau giữa mã sự kiện, định danh chuỗi kết quả và định danh phiên bản là gì?
3. Vì sao kết quả đến muộn không được tự gắn vào lượt hiện tại?
4. Khi bản nguồn và bảng ánh xạ nội bộ mâu thuẫn, vì sao không sửa trực tiếp bản nhận gốc?
5. Liên kết đúng, công bố đúng và thu phí đúng là ba quyết định khác nhau như thế nào?
6. Một bản đã phân phối bị sửa liên kết thì cần theo dõi thêm việc gì ngoài cập nhật màn hình trung tâm?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Cần kiểm tra cả cạnh quan hệ giữa hồ sơ, lượt, yêu cầu, lần thực hiện và bản kết quả; sự tồn tại từng nút không chứng minh chúng cùng chuỗi.
2. Mã sự kiện nhận diện sự kiện trao đổi theo hợp đồng; chuỗi kết quả nhận diện đối tượng nghiệp vụ xuyên các bản; mã phiên bản nhận diện một bản cụ thể. Chúng phục vụ chống lặp và quản lý lịch sử khác nhau.
3. Thời điểm nhận là thời điểm truyền nhận, không phải bằng chứng kết quả phát sinh từ lượt nào. Phải dựa vào chuỗi và nguồn có thẩm quyền.
4. Cần giữ chứng cứ đã nhận gì và lỗi phát sinh ở đâu; dùng bản sửa hoặc quyết định ánh xạ có phiên bản để bảo toàn nguồn gốc.
5. Liên kết xác nhận đúng ngữ cảnh; công bố xác nhận đúng điều kiện và người nhận; tài chính xác nhận nghĩa vụ hoặc giao dịch theo căn cứ dịch vụ. Không quyết định nào tự thay thế hai quyết định còn lại.
6. Danh sách các nơi nhận, bản đã nhận, quyền hiện tại, yêu cầu sửa/thu hồi, xác nhận từng nơi, tác vụ còn chờ và nhánh tài chính nếu thực sự bị tác động.

</details>

## Checklist trước khi xuất bản

- [ ] Đã phân biệt hồ sơ, lịch hẹn, lượt, chỉ định, lần thực hiện, kết quả, phiên bản, thông điệp và dòng phí.
- [ ] Mỗi khóa có không gian cấp mã; xác định nguồn có thẩm quyền cho từng loại đối tượng.
- [ ] Kiểm tra quan hệ toàn chuỗi, không chỉ kiểm tra mã có tồn tại.
- [ ] Không tự dùng hồ sơ nghi trùng hay ánh xạ chưa được duyệt.
- [ ] Quy định rõ gửi lại, xung đột cùng khóa, bản thay thế, bản đến trước và bản đến muộn.
- [ ] Giữ bản nguồn, phiên bản, bằng chứng, người duyệt và quyết định trước/sau.
- [ ] Có hàng đợi bất đồng với chủ sở hữu, hạn xử lý và điều kiện đóng.
- [ ] Tách chấp nhận liên kết khỏi công bố; kiểm tra lại quyền ở thời điểm sử dụng hoặc gửi.
- [ ] Có theo dõi từng nơi đã nhận để sửa/thu hồi, không chỉ sửa hệ thống trung tâm.
- [ ] Không tạo phí theo số thông điệp, tệp hoặc phiên bản; có căn cứ ghi nhận một lần cho dịch vụ.
- [ ] Phân biệt duyệt hủy, điều chỉnh phí, phải hoàn và hoàn thành công có chứng từ.
- [ ] Nhật ký và hàng đợi chỉ chứa dữ liệu cần thiết, không làm lộ payload.

## Ghi nhớ

**Điểm chốt:** Gắn kết quả đúng là bảo đảm tính nhất quán của một chuỗi có nguồn, có phiên bản và có quyết định chịu trách nhiệm. Khi thiếu bằng chứng, giữ bản nhận và giữ việc trong hàng đợi; không đoán liên kết, không mở rộng quyền và không biến bản sửa thành khoản thu mới.

## Tài liệu tham khảo

Các trang dưới đây đã được mở đối chiếu cho phần mô hình nguồn và tham chiếu. Bài dùng **FHIR R4 v4.0.1** một cách có phiên bản; việc một trường là tùy chọn trong chuẩn không có nghĩa hợp đồng tích hợp địa phương được phép bỏ nó khi thiếu sẽ gây nhập nhằng.

- [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo phân biệt yêu cầu với sự kiện và tài liệu liên quan.
- [HL7 FHIR R4 – DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo định danh và các liên kết của báo cáo.
- [HL7 FHIR R4 – Observation](https://hl7.org/fhir/R4/observation.html): chỉ tham khảo quan hệ tài nguyên, không dùng để hướng dẫn nội dung chuyên môn.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc và hoạt động tạo/sửa phiên bản.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký sự kiện an ninh và sử dụng.
