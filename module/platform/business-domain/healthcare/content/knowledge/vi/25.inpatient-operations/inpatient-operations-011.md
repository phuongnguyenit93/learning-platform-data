# Mở lại đợt nội trú để điều chỉnh hành chính với dấu vết phê duyệt

> **Trọng tâm bài học:** phân tích phiên sửa nhãn lưu trữ giả lập gắn với một đợt nội trú đã đóng, tách riêng trạng thái phiên hành chính và trạng thái đợt. **Nguyên tắc cốt lõi:** chỉ ghi nhận đúng thay đổi đã được nguồn giả lập xác nhận cho đúng đề xuất và phiên bản; giữ bản trước, dấu vết và bằng chứng không tác động đến các đối tượng khác.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, đợt nội trú, chỉ định, kết quả và phiên điều chỉnh nhãn để xác định đúng đối tượng được thay đổi.
- Lập danh sách đóng các trường được phép, gồm giá trị trước/sau và phiên bản nguồn của đề xuất nhãn giả lập.
- Kiểm chứng sự tương ứng giữa kết luận phê duyệt đầu vào và đúng đề xuất, phạm vi, phiên bản, vai trò thực hiện trong mô hình.
- Thiết kế bộ bằng chứng nối bản trước, bản sau, đề xuất và nhật ký sự kiện mà không ghi lùi thời điểm hoặc xóa lịch sử.
- Đối chiếu các bất biến về trạng thái đợt, lịch hẹn, dịch vụ, kết quả và phần phí từng bên chịu; phát hiện xung đột phiên bản, gửi lặp hoặc tác động ngoài phạm vi.

## 1. Phạm vi của việc “mở lại”

Trong vận hành nội trú, một sai sót hành chính có thể được phát hiện sau khi đợt đã đóng. Ví dụ: nhãn bộ tài liệu dùng trong màn hình lưu trữ bị chọn nhầm. Cơ sở cần ghi nhận yêu cầu, kiểm tra phạm vi và lưu lịch sử điều chỉnh, nhưng không được để việc sửa nhãn làm sống lại đợt chăm sóc hoặc làm biến mất bản ghi trước đó.

Bài này dùng **một hệ thống học tập hoàn toàn giả lập**. “Mở lại” được định nghĩa hẹp là mở **phiên điều chỉnh siêu dữ liệu hành chính** gắn với đợt nội trú đã đóng. Phiên có vòng đời riêng; trạng thái nghiệp vụ của đợt nội trú vẫn giữ nguyên. Đây là mô hình phân tích để thảo luận yêu cầu, không phải hướng dẫn thao tác trên hồ sơ thực tế.

> **Ranh giới bắt buộc:** chỉ điều chỉnh trường nhãn lưu trữ giả lập được cho phép rõ ràng. Không mở lại chăm sóc, không nhập viện lại, không đảo quyết định ra viện, không sửa thời điểm nhập/ra viện, không sửa nội dung chuyên môn, không thực hiện giao dịch viện phí và không hợp thức hóa hồ sơ sai sự thật. Mã phê duyệt trong ví dụ chỉ là tham chiếu giả lập tới quyết định đã được cấp bên ngoài bài học, không tự tạo ra thẩm quyền.

Trong module BUSINESS_DOMAIN_HEALTHCARE, nội dung này nằm tại điểm nối giữa quản lý lượt khám/đợt nội trú, lưu trữ tài liệu, phân quyền và đối soát dữ liệu. Các kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS; trọng tâm ở đây là các ranh giới đặc thù của nghiệp vụ y tế.

## 2. Tách đúng các đối tượng nghiệp vụ

### 2.1. Không dùng một trạng thái “mở” cho mọi việc

| Đối tượng | Ý nghĩa trong mô hình học tập | Ảnh hưởng của phiên điều chỉnh nhãn |
|---|---|---|
| Hồ sơ người bệnh `PAT-DEMO-2511` | Định danh hồ sơ người bệnh giả lập, có thể liên kết nhiều đợt | Không thay định danh, không gộp hay tách hồ sơ |
| Lịch hẹn `APT-DEMO-2511` | Cam kết về thời gian dự kiến | Không mở lại lịch, không tạo lịch mới, không chiếm lại khung giờ |
| Đợt nội trú `IP-DEMO-2511` | Phạm vi quản lý một đợt vận hành nội trú giả lập | Vẫn ở trạng thái đã đóng; không tạo sự kiện nhập/ra viện |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ trong phạm vi đợt | Không tạo, khôi phục, hủy hoặc đổi số lượng dịch vụ |
| Kết quả | Sản phẩm nghiệp vụ gắn với dịch vụ và phiên bản kết quả | Không thay nội dung hoặc phiên bản kết quả |
| Phiên điều chỉnh `AC-DEMO-2511` | Hồ sơ xử lý một đề xuất sửa nhãn lưu trữ | Là đối tượng duy nhất đi qua các trạng thái xét duyệt và kết thúc |
| Bảng đối chiếu viện phí | Ảnh chụp các bên chịu phí, đã thu và còn phải thu | Chỉ đọc để chứng minh không có biến động |

Nếu một người bệnh quay lại cần tiếp nhận, yêu cầu đó nằm ngoài phiên điều chỉnh nhãn. Tương tự, phát hiện gán nhầm người bệnh, sai thời điểm ra viện hoặc sai kết quả phải dừng phiên này và được chuyển đến quy trình chuyên biệt phù hợp. Bài không mô tả cách thực hiện các quy trình đó.

HL7 FHIR R4 phân biệt thông tin cuộc gặp/lượt thực tế trong Encounter với lịch hẹn trong Appointment. Đây là cơ sở tham khảo để tránh dùng một đối tượng thay cho đối tượng kia; không phải căn cứ để suy ra rằng sửa nhãn hành chính cần đổi trạng thái Encounter. [HL7 FHIR R4: Encounter](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Ba lớp trạng thái độc lập

Trong mô hình đề xuất:

1. **Trạng thái đợt:** `Đã đóng`, không đổi trong toàn bộ tình huống.
2. **Trạng thái phiên điều chỉnh:** mô tả yêu cầu đang được chuẩn bị, xem xét, ghi nhận hay kết thúc.
3. **Trạng thái đối chiếu:** cho biết các kiểm tra không tác động ngoài phạm vi đã đạt hay còn vướng mắc.

Không hiển thị chung một nhãn “Đang mở” khiến người sử dụng hiểu nhầm người bệnh còn đang nội trú. Màn hình nên ghi rõ: **“Đợt đã đóng · Có phiên điều chỉnh nhãn lưu trữ”**. Báo cáo số người bệnh hiện diện và sử dụng giường không được lấy trạng thái phiên hành chính làm đầu vào thay cho trạng thái đợt.

## 3. Xác định phạm vi sửa trước khi xin phê duyệt

### 3.1. Danh sách trường được phép là danh sách đóng

Trong bài, phiên chỉ có thể đề xuất thay đổi `archivePacketLabel`, nghĩa là **nhãn hiển thị của bộ tài liệu lưu trữ giả lập**. Trường này không biểu thị loại bệnh, mức độ chăm sóc, nơi nằm thực tế, thời gian điều trị hoặc mức hưởng bảo hiểm.

| Nội dung | Có trong phạm vi? | Cách xử lý trong mô hình |
|---|---|---|
| Nhãn bộ tài liệu: “Bộ A” thành “Bộ B” | Có, nếu khớp bằng chứng giả lập và phê duyệt | Tạo bản siêu dữ liệu mới, giữ bản cũ |
| Sửa lý do đề nghị cho rõ trước khi gửi | Có, trong bản nháp của yêu cầu | Sau khi gửi, thay đổi đề xuất phải có phiên bản yêu cầu mới |
| Đổi người bệnh gắn với đợt hoặc gộp hồ sơ | Không | Dừng và phân luồng riêng; không sửa bằng phiên nhãn |
| Đổi thời điểm nhập viện, ra viện hoặc diễn biến thực tế | Không | Không có trường sửa trong phiên này |
| Đổi giường/khoa đã sử dụng trong lịch sử | Không | Không dùng nhãn hành chính để viết lại lịch sử hiện diện |
| Thêm chỉ định, sửa kết quả hoặc khôi phục dịch vụ đã hủy | Không | Không cấp quyền và không phát sinh tác vụ liên quan |
| Đổi giá, bên chịu phí, số đã thu hoặc số phải hoàn | Không | Bảng tài chính chỉ được đối chiếu, không được sửa |

Một quyền chung như “được điều chỉnh hành chính” chưa đủ để giải thích trường nào được sửa. Yêu cầu cần nêu chính xác tên trường nghiệp vụ, giá trị trước, giá trị đề xuất và phiên bản nguồn. Mọi trường không có trong phạm vi đã xác định đều bị loại khỏi đề xuất, kể cả khi giao diện cho phép nhập tự do.

### 3.2. Lý do và bằng chứng phải liên quan trực tiếp

Một đề nghị đủ rõ trong bài gồm:

- Đúng mã đợt và mã bộ tài liệu giả lập cần xem xét.
- Bản siêu dữ liệu hiện tại cùng giá trị nhãn đang hiển thị.
- Giá trị nhãn đề xuất và mục đích sửa.
- Tham chiếu bằng chứng giả lập xác nhận nhãn, không sao chép nội dung sức khỏe không cần thiết.
- Người đề nghị, đơn vị phụ trách, thời điểm lập và phạm vi truy cập.
- Nhận định tác động: các đối tượng nào phải giữ nguyên, các ảnh chụp nào dùng để đối chiếu.

Không dùng “sửa cho khớp báo cáo” làm bằng chứng rằng dữ liệu mới đúng. Nếu chỉ có khác biệt giữa hai màn hình mà chưa xác định được bản nào đúng, kết quả hợp lệ là **chưa đủ căn cứ**, không phải chọn giá trị thuận tiện hơn.

## 4. Phê duyệt là một quyết định có giới hạn

### 4.1. Tham chiếu phê duyệt không phải quyền sửa tổng quát

Để giữ bài học ở phạm vi an toàn, hệ thống giả lập nhận một **kết luận phê duyệt bất khả suy diễn** từ cơ chế được xác định trước. Người học chỉ xem đó là đầu vào: được phép hoặc không được phép cho đúng đề xuất. Bài không hướng dẫn tạo chứng thư, giả chữ ký, cấp vai trò, thay đổi quyền hay vượt qua cơ chế xác nhận này.

Ví dụ tham chiếu `APR-DEMO-2511` chỉ có ý nghĩa đối với:

| Thuộc tính ràng buộc | Giá trị giả lập |
|---|---|
| Phiên yêu cầu | `AC-DEMO-2511`, đề xuất phiên bản `Q1` |
| Đợt | `IP-DEMO-2511` |
| Bản siêu dữ liệu nguồn | `META-DEMO-2511`, phiên bản `v3` |
| Trường được xem xét | `archivePacketLabel` |
| Thay đổi được xem xét | `Bộ A` → `Bộ B` |
| Phạm vi | Chỉ dữ liệu tổng hợp trong môi trường học tập |
| Ngoài phạm vi | Chăm sóc, nhập/ra viện, dịch vụ, kết quả, thanh toán và hồ sơ thực |

Một tham chiếu chỉ chứa chuỗi mã mà không có kết luận từ nguồn thẩm quyền được cấu hình trong bài phải được coi là **chưa xác nhận**. Sự tồn tại của mã, ảnh chụp màn hình hoặc ghi chú “đã đồng ý” không tự đủ điều kiện ghi nhận điều chỉnh.

### 4.2. Điều kiện cần kiểm tra tại thời điểm ghi nhận

Mô hình cần trả lời đủ các câu hỏi sau trước khi phát hành bản siêu dữ liệu mới:

- Kết luận phê duyệt có áp dụng đúng đề xuất đang xem hay không?
- Phạm vi, người thực hiện và môi trường có nằm trong giới hạn đã phê duyệt không?
- Kết luận còn hiệu lực và chưa bị thu hồi theo dữ kiện mô phỏng không?
- Bản nguồn còn là `v3` hay đã có một bản điều chỉnh khác?
- Có phát hiện yêu cầu sửa thêm trường ngoài phạm vi không?
- Cơ chế lưu dấu vết và đối chiếu có sẵn sàng không?

Nếu giá trị đề xuất thay đổi sau khi đã được xem xét, phê duyệt cũ không được áp dụng cho đề xuất mới. Nếu bản nguồn đã đổi, cần quay lại xem xét trên phiên bản hiện tại. Không tự “ghép” hai đề xuất chỉ vì chúng cùng một đợt.

### 4.3. Phân công theo vai trò

| Vai trò giả lập | Được làm trong bài | Ranh giới |
|---|---|---|
| Nhân sự hành chính A | Lập yêu cầu và xem tiến độ của yêu cầu thuộc phạm vi | Không tự kết luận yêu cầu của mình đã được phê duyệt |
| Người xem xét B | Xem đề xuất và bằng chứng tối thiểu trong phạm vi được phân công | Không tự mở rộng đề xuất sang dữ liệu khác |
| Bộ phận quản trị hồ sơ C | Ghi nhận bản siêu dữ liệu đã có kết luận phù hợp trong mô phỏng | Không sửa bản gốc hoặc thay đổi quyết định đã lưu |
| Nhân sự đối soát D | Đọc bảng phí cần thiết và kết quả không biến động | Không có quyền sửa nhãn hoặc giao dịch tiền |
| Người kiểm tra dấu vết E | Đọc lịch sử theo phạm vi kiểm tra | Không chỉnh sửa hoặc xóa sự kiện để “làm sạch” hồ sơ |

Đây là phân tách trách nhiệm tự đặt cho ca học tập, không phải khẳng định về chức danh hay thẩm quyền bắt buộc tại một cơ sở cụ thể. Thiết kế truy cập phải xét đồng thời vai trò, cơ sở, đợt liên quan, mục đích và thời hạn. Quyền xem toàn bộ hồ sơ sức khỏe không phải điều kiện mặc nhiên của việc sửa một nhãn lưu trữ.

## 5. Vòng đời phiên điều chỉnh hành chính

```mermaid
flowchart TD
    A["Đợt vẫn đã đóng"] --> B["Lập phiên điều chỉnh nhãn"]
    B --> C{"Đủ dữ kiện và đúng phạm vi?"}
    C -->|Không| D["Kết thúc: chưa đủ căn cứ hoặc ngoài phạm vi"]
    C -->|Có| E["Chờ kết luận phê duyệt cho đúng đề xuất"]
    E -->|Không được chấp thuận| F["Kết thúc: không thực hiện"]
    E -->|Được chấp thuận| G{"Bản nguồn và giới hạn còn khớp?"}
    G -->|Không| H["Tạm dừng và yêu cầu xem xét lại"]
    G -->|Có| I["Ghi bản siêu dữ liệu mới cùng dấu vết"]
    I --> J{"Đối chiếu đầy đủ?"}
    J -->|Chưa| K["Giữ trạng thái cần đối chiếu, không báo hoàn tất"]
    J -->|Có| L["Kết thúc phiên điều chỉnh"]
```

Các nút trong sơ đồ đều là trạng thái của **phiên nhãn**, không phải trạng thái chăm sóc người bệnh.

Một bộ trạng thái học tập có thể gồm `Nháp`, `Chờ xem xét`, `Được chấp thuận`, `Tạm dừng`, `Đã ghi nhận, chờ đối chiếu`, `Đã kết thúc`, `Không thực hiện`. Tên trạng thái là quyết định mô hình hóa của bài, không phải mã trạng thái FHIR.

| Chuyển bước | Điều kiện nghiệp vụ | Dấu vết cần giữ |
|---|---|---|
| Nháp → Chờ xem xét | Đủ trường, bằng chứng và bản nguồn | Đề xuất đã gửi, người gửi, thời điểm và phiên bản |
| Chờ xem xét → Được chấp thuận | Có kết luận phù hợp từ nguồn đã xác định | Tham chiếu quyết định, phạm vi, kết quả |
| Được chấp thuận → Tạm dừng | Phạm vi hoặc bản nguồn không còn khớp | Lý do không sử dụng kết luận cũ |
| Được chấp thuận → Đã ghi nhận, chờ đối chiếu | Đủ điều kiện ghi bản mới và lưu dấu vết | Liên kết bản trước/sau, mã thao tác, kết quả |
| Đã ghi nhận, chờ đối chiếu → Đã kết thúc | Đọc lại đúng và không có tác động ngoài phạm vi | Biên bản đối chiếu, thời điểm, người xác nhận |

Nếu việc ghi bản mới thất bại, không báo “đã sửa”. Nếu bản mới đã ghi nhưng bước kiểm tra sau đó chưa xong, không ghi nhận nhầm là chưa từng thực hiện. Trạng thái trung gian phải phản ánh đúng điều đã biết để tránh người khác thực hiện lặp.

## 6. Giữ bản trước và nối được toàn bộ lịch sử

### 6.1. Hồ sơ điều chỉnh tối thiểu

Dữ liệu sau chỉ là cấu trúc phân tích bằng văn bản, không phải lệnh ghi dữ liệu hay mẫu tích hợp với hệ thống thật:

```text
Phiên: AC-DEMO-2511
Mục đích: sửa nhãn bộ tài liệu lưu trữ giả lập
Đợt tham chiếu: IP-DEMO-2511 (vẫn đã đóng)
Đề xuất: Q1
Bản nguồn: META-DEMO-2511/v3
Trường: archivePacketLabel
Trước: Bộ A
Đề xuất: Bộ B
Bằng chứng: EVID-DEMO-2511
Tham chiếu kết luận ngoài bài: APR-DEMO-2511
Bản mới khi đủ điều kiện: META-DEMO-2511/v4
Kết quả đối chiếu: chỉ nhãn thay đổi; các đối tượng khác giữ nguyên
```

Bản `v3` vẫn truy xuất được cho người được phép. Bản `v4` liên kết về `v3` và phiên điều chỉnh. Màn hình xem lịch sử cần cho biết đâu là bản gốc đã lưu, đâu là siêu dữ liệu hiện tại và sự thay đổi bắt nguồn từ yêu cầu nào. Không trình bày `v4` như thể nó đã tồn tại từ thời điểm đóng đợt.

### 6.2. Hai loại dấu vết bổ sung cho nhau

- **Nguồn gốc phiên bản:** bản mới được tạo từ bản nào, dựa vào bằng chứng gì, qua đề xuất nào và với vai trò tham gia nào.
- **Nhật ký sự kiện:** ai đã truy cập hoặc thực hiện tác vụ, lúc nào, trên đối tượng nào và kết quả thành công, bị từ chối hay thất bại.

FHIR R4 Provenance mô tả nguồn gốc và hoạt động liên quan đến việc hình thành một phiên bản tài nguyên. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html). FHIR R4 AuditEvent phục vụ ghi sự kiện kiểm tra an ninh và có thể phản ánh hoạt động truy cập, quyết định kiểm soát truy cập và kết quả sự kiện. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Từ sự phân biệt đó, bài đề xuất lưu cả liên kết nguồn gốc và nhật ký tác vụ. Không khẳng định rằng chỉ cần có hai loại bản ghi này là một hệ thống đã tuân thủ pháp luật hoặc đạt chứng nhận nào.

### 6.3. Thời gian và nội dung nhật ký

Mỗi sự kiện cần có mã phiên, mã đối tượng, định danh vai trò thực hiện, thời điểm ghi nhận có múi giờ, loại hành động, kết quả và lý do phù hợp. Với thay đổi đã được chấp nhận, thêm tham chiếu đề xuất, quyết định và bản trước/sau.

Thời điểm ghi nhận điều chỉnh là thời điểm thực tế của sự kiện trong mô phỏng. Không thay nó thành ngày đóng đợt. Nếu cần diễn giải rằng nhãn nguồn đã sai từ trước, ghi điều đó trong lý do có bằng chứng; không đổi lịch sử sự kiện.

Nhật ký là phần được bảo vệ riêng. Bài đặt yêu cầu không cho nhân sự xử lý sửa hoặc xóa sự kiện cũ; đính chính nhật ký phải tạo sự kiện bổ sung có liên kết. Không ghi tràn toàn bộ thông tin sức khỏe hay bản chụp giấy tờ vào nhật ký khi chỉ cần mã tham chiếu được kiểm soát quyền xem.

## 7. Sản phẩm mẫu: sửa nhãn, không mở lại nội trú

### 7.1. Dữ kiện đầu vào giả lập

Toàn bộ mã, thời điểm và số tiền dưới đây là dữ liệu tổng hợp, không gắn với người bệnh hay giao dịch thực.

- `IP-DEMO-2511` thuộc hồ sơ `PAT-DEMO-2511`, đã đóng lúc 10:00 ngày 12/06/2030, múi giờ UTC+07:00.
- Bộ tài liệu `PKT-DEMO-2511` có siêu dữ liệu `META-DEMO-2511/v3`; nhãn hiển thị là `Bộ A`.
- Danh mục đóng gói giả lập `EVID-DEMO-2511` cho thấy nhãn cần là `Bộ B`. Nội dung và thành phần tài liệu không đổi.
- Ngày 13/06/2030, A lập yêu cầu `AC-DEMO-2511/Q1` chỉ đề xuất sửa nhãn.
- Kịch bản cung cấp đầu vào `APR-DEMO-2511` đã được nguồn thẩm quyền giả lập xác nhận cho đúng `Q1`, đúng `v3`, đúng thay đổi `Bộ A` → `Bộ B`. Đầu vào này không cấp quyền cho thao tác nào khác.
- Ảnh chụp dịch vụ, kết quả, lịch hẹn và trạng thái đợt đã được lưu để so sánh; không có đề xuất thay đổi những đối tượng này.

Bảng phí dùng riêng để kiểm tra tính không tác động:

| Khoản đối chiếu | Tổng nghĩa vụ | Đã nhận trong dữ kiện giả lập | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh chịu | 3.000.000 đồng | 3.000.000 đồng | 0 đồng |
| Bên bảo hiểm giả lập chịu | 7.000.000 đồng | 4.000.000 đồng | 3.000.000 đồng |
| Tổng | 10.000.000 đồng | 7.000.000 đồng | 3.000.000 đồng |

Các khoản này đã được cho sẵn để làm phép đối chiếu; không phải hướng dẫn xác định quyền lợi bảo hiểm. Sau điều chỉnh nhãn, mọi ô phải giữ nguyên và biến động tiền bằng **0 đồng**. Không có yêu cầu thu, hoàn tiền, tái tính giá hoặc gửi lại yêu cầu thanh toán.

### 7.2. Diễn tiến cần quan sát

1. **Tiếp nhận:** hệ thống tạo phiên `AC-DEMO-2511`, liên kết đúng `IP-DEMO-2511`; đợt vẫn hiển thị đã đóng.
2. **Khoanh vùng:** đề xuất `Q1` chỉ chứa nhãn lưu trữ. Bằng chứng và ảnh chụp được liên kết theo quyền tối thiểu.
3. **Ghi kết luận:** ghi nhận tham chiếu `APR-DEMO-2511` từ đầu vào đã xác nhận, không cho A tự chuyển kết quả thành “đã phê duyệt”.
4. **Kiểm tra lại:** xác nhận `v3` còn là bản nguồn hiện hành và không có điều kiện giả lập nào khiến kết luận hết hiệu lực.
5. **Ghi nhận trong mô phỏng:** tạo `v4` với nhãn `Bộ B`; `v3` không bị xóa, thời điểm đóng đợt và trạng thái đợt không đổi.
6. **Đối chiếu:** đọc lại bản mới; kiểm tra chỉ một trường được phép thay đổi. Đối chiếu các ảnh chụp dịch vụ, kết quả và tài chính.
7. **Kết thúc:** phiên có kết luận đã hoàn tất điều chỉnh nhãn, kèm bản trước/sau và kết quả đối chiếu; đợt vẫn đã đóng.

### 7.3. Bằng chứng để chấp nhận kết quả

| Mục kiểm tra | Kết quả mong đợi |
|---|---|
| Danh tính đối tượng | Mọi liên kết đều trỏ đúng đợt và bộ tài liệu giả lập |
| Thay đổi | Chỉ `archivePacketLabel`: `Bộ A` → `Bộ B` |
| Lịch sử | Đọc được `v3`, `v4`, liên kết phiên và tham chiếu kết luận |
| Trạng thái vận hành | Đợt vẫn đã đóng; không có sự kiện tiếp nhận, nhập viện lại hoặc ra viện mới |
| Hiện diện và giường | Không phát sinh sử dụng giường hoặc ngày nội trú mới |
| Lịch hẹn, dịch vụ, kết quả | Không phát sinh bản mới hoặc thay đổi nghiệp vụ do phiên nhãn |
| Trách nhiệm tài chính | Người bệnh 3.000.000 đồng; bảo hiểm giả lập 7.000.000 đồng, không đổi |
| Dòng tiền và còn phải thu | Đã nhận 7.000.000 đồng; còn phải thu 3.000.000 đồng, không đổi |
| Thời gian | Dấu vết sửa nằm ở ngày xử lý thực tế trong kịch bản, không ghi lùi ngày |

Đọc lại nhãn thấy “Bộ B” mới chứng minh được một phần. Chỉ chấp nhận kết quả khi phạm vi, nguồn gốc, kết luận phê duyệt và các kiểm tra không tác động đều có bằng chứng.

### 7.4. Các quyết định thiết kế và lý do

1. **Tách phiên nhãn khỏi đợt nội trú:** `AC-DEMO-2511` có vòng đời riêng, còn `IP-DEMO-2511` vẫn đã đóng. Cách tách này tránh đưa phiên xử lý tài liệu vào báo cáo hiện diện hoặc phát sinh ngày giường ngoài ý muốn.
2. **Ràng buộc kết luận vào `Q1` và `v3`:** mã `APR-DEMO-2511` chỉ được đối chiếu với đầu vào đã xác nhận từ nguồn giả lập, không được dùng như quyền sửa tổng quát. Nếu giá trị đổi sang `Bộ C` hoặc bản nguồn đã đổi, kết luận cho đề xuất cũ không còn đủ căn cứ.
3. **Giữ chuỗi `v3` → `v4` thay vì ghi đè:** người được phép đối chiếu được giá trị cũ, giá trị mới và nguyên nhân thay đổi. Nhật ký ghi thời điểm xử lý ngày 13/06/2030, không làm như nhãn mới đã tồn tại lúc đóng đợt ngày 12/06/2030.
4. **Nghiệm thu cả bất biến:** so sánh từng ô của bảng phí, không chỉ tổng tiền; so sánh các đối tượng khác, không chỉ nhãn mới. Nhờ vậy, chuyển nhầm nghĩa vụ giữa hai bên dù tổng không đổi cũng không thể được chấp nhận.

### 7.5. Bộ tiêu chí nghiệm thu đầu-cuối của ca mẫu

Bảng sau là sản phẩm phân tích để kiểm tra trên giấy hoặc dữ liệu tổng hợp, không phải lệnh cập nhật hồ sơ hay hướng dẫn xác thực phê duyệt thật. Mỗi hàng ngoại lệ được xét độc lập từ dữ kiện của ca mẫu, không cộng dồn thành một chuỗi sửa.

| Mã | Given: dữ kiện đã cho | When: sự kiện trong mô hình | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | Đợt `IP-DEMO-2511` đã đóng; `v3` mang nhãn `Bộ A`; có bằng chứng `EVID-DEMO-2511` | A gửi `AC-DEMO-2511/Q1`, chỉ đề xuất `Bộ B` | Có phiên chờ xem xét gắn đúng bộ tài liệu; chưa có `v4`; đợt vẫn đã đóng |
| AC-02 | Nguồn giả lập đã xác nhận `APR-DEMO-2511` đúng `Q1`, `v3`, trường và giá trị; vai trò/phạm vi còn khớp, dấu vết sẵn sàng | Phiên được ghi nhận trong mô hình | Có đúng một `v4` mang `Bộ B`, liên kết `v3`, `Q1`, bằng chứng, tham chiếu kết luận và sự kiện; `v3` còn nguyên; phiên chờ đối chiếu |
| AC-03 | `v4` đã có; các ảnh chụp trước/sau và nhật ký đều đủ cho người được phân quyền | Thực hiện đối chiếu nghiệm thu | Chỉ nhãn thay đổi; bảng mục 7.3 đạt toàn bộ; mỗi ô phí giữ nguyên, biến động tiền bằng 0 đồng; phiên kết thúc, đợt vẫn đã đóng |
| AC-04 | Chỉ có chuỗi `APR-DEMO-2511`, chưa có kết luận được nguồn giả lập xác nhận | Có yêu cầu coi phiên như đã được duyệt | Không đủ điều kiện ghi `v4`; giữ trạng thái chờ xác nhận và lý do, không tự tạo kết luận thay thế |
| AC-05 | Có kết luận cho `Q1/v3`, nhưng đề xuất được đổi thành `Bộ C` hoặc bản hiện hành không còn là `v3` | Yêu cầu được đưa tới bước ghi nhận | Tạm dừng, giữ đề xuất và lý do sai khớp; chỉ xem xét tiếp với đầu vào tương ứng mới, không ghi đè dựa trên kết luận cũ |
| AC-06 | `v4` đã được ghi cho chính thao tác này nhưng phản hồi bị gián đoạn | Người dùng gửi lại cùng định danh thao tác | Tra cứu và đối chiếu kết quả đã có; không sinh thêm phiên bản hoặc phê duyệt mới; chỉ kết thúc khi bằng chứng đối chiếu đủ |
| AC-07 | Nhãn đúng nhưng thiếu nhật ký hoặc một ô tài chính/báo cáo hiện diện đã thay đổi | Đánh giá hoàn tất | Không chấp nhận hoàn tất; giữ bằng chứng và ghi rõ phần chưa đạt, không tự sửa tiền, đợt hoặc dữ liệu chuyên môn để che sai lệch |

## 8. Nhánh ngoại lệ phải phân tích riêng

### 8.1. Hai yêu cầu cùng sửa một bản nguồn

Giả sử `AC-DEMO-2512` cũng tham chiếu `v3`, nhưng `AC-DEMO-2511` đã tạo `v4`. Yêu cầu còn lại không được tiếp tục dựa trên `v3`. Nó cần tạm dừng, so sánh với trạng thái hiện hành và được xem xét lại nếu còn nhu cầu. Không lấy nhãn của yêu cầu chạy sau ghi đè mà bỏ qua lịch sử.

Nếu cùng một yêu cầu được gửi lặp vì người dùng không thấy phản hồi, hệ thống mô phỏng cần tra cứu kết quả bằng định danh thao tác đã có. Cùng một thao tác thành công không được tạo thêm `v5` giống `v4` hoặc tạo một kết quả phê duyệt mới. Đây là yêu cầu chống xử lý trùng, không phải quyền bỏ qua kiểm tra bản nguồn.

### 8.2. Không rõ thao tác trước đã thành công hay chưa

Khi phản hồi bị gián đoạn, trạng thái “chưa rõ” khác với “thất bại”. Trước khi ghi nhận lại, cần đối chiếu bản hiện hành và sự kiện của chính phiên. Nếu `v4` đã có nhưng đối chiếu chưa xong, tiếp tục phần đối chiếu còn thiếu. Không tạo lại thay đổi và không tự đóng phiên chỉ để tránh màn hình chờ.

### 8.3. Phát hiện nhầm hồ sơ hoặc dữ liệu chuyên môn

Nếu bằng chứng cho thấy bộ tài liệu thuộc hồ sơ khác, phạm vi sửa nhãn không còn phù hợp. Phiên phải dừng với lý do rõ, giữ dấu vết và phân luồng cho đầu mối có thẩm quyền. Không đổi mã người bệnh trong phiên này, không gộp hồ sơ và không sao chép kết quả sang hồ sơ khác.

Nếu một kết quả cần điều chỉnh, yêu cầu đó phải có quy trình quản lý phiên bản kết quả riêng. Dấu vết phiên nhãn chỉ ghi nhận việc phát hiện và chuyển xử lý, không tự thực hiện sửa kết quả.

### 8.4. Phát hiện dịch vụ đã thu tiền cần hủy

Đây là yêu cầu khác với sửa nhãn. Phiên nhãn không được hủy dịch vụ, sửa phân bổ phí hoặc hoàn tiền. Tách vấn đề thành yêu cầu đối soát theo thẩm quyền phù hợp; giữ nguyên bảng phí của phiên đang học. Không cộng một khoản hoàn dự kiến vào số tiền thực nhận.

### 8.5. Nhãn mới lại được phát hiện chưa đúng

Không xóa `v4` hoặc thay nội dung đã lưu để khiến lịch sử trông như chưa từng sửa. Ghi nhận một yêu cầu mới có bằng chứng và liên kết tới phiên trước. Mọi bản siêu dữ liệu mới vẫn chỉ được tạo sau khi đủ điều kiện trong phạm vi. Hủy yêu cầu khi còn nháp khác với sửa ngược một thay đổi đã được ghi nhận.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả nghiệp vụ | Cách đặt lại yêu cầu |
|---|---|---|
| Nút “Mở lại” đổi đồng thời trạng thái đợt và quyền sửa hồ sơ | Hiểu nhầm người bệnh đang nội trú; có thể kéo theo sự kiện ngoài dự kiến | Phiên hành chính riêng, nhãn hiển thị rõ, không đổi trạng thái đợt |
| Chỉ lưu nhãn sau cùng | Không biết trước đó hiển thị gì và vì sao đổi | Giữ bản trước/sau và liên kết nguồn gốc |
| Có mã phê duyệt là cho sửa mọi trường | Quyết định bị dùng vượt phạm vi | Gắn kết luận với đề xuất cụ thể; mọi mở rộng phải xem xét lại |
| Người đề nghị tự ghi nhận mình đã được duyệt | Không còn phân tách trách nhiệm | Chỉ nhận kết luận qua nguồn giả lập được xác định trước |
| Chỉnh ngày ghi nhận thành ngày đóng đợt | Lịch sử không phản ánh thời điểm xử lý | Giữ thời gian thực của sự kiện mô phỏng, giải thích bằng lý do |
| Tự chạy tính phí khi thay một nhãn lưu trữ | Làm lệch nghĩa vụ và đối chiếu không liên quan | Không phát sinh sự kiện tài chính; kiểm tra biến động bằng 0 |
| Gửi mọi tài liệu cho mọi vai trò để tiện xem xét | Mở rộng dữ liệu truy cập không cần thiết | Chỉ chia sẻ tham chiếu và phần bằng chứng cần cho vai trò |
| Mất nhật ký nhưng vẫn báo hoàn tất | Không đủ khả năng chứng minh thay đổi | Không chấp nhận bước hoàn tất; giữ tình trạng cần xử lý rõ ràng |

## Bài thực hành

Chỉ dùng mô hình và dữ liệu tổng hợp trong bài. Không thực hành trên hồ sơ thật hoặc công cụ vận hành thật. Bốn bài độc lập, xếp từ nhận diện đối tượng đến nghiệm thu tổng hợp; không chuyển kết quả của bài này thành đầu vào của bài khác.

### Bài 1: Tách trạng thái và quyền xem

**Đầu vào:** bộ tài liệu tổng hợp `PKT-DEMO-2601` có siêu dữ liệu `v2`, nhãn `Kệ A`, thuộc đợt `IP-DEMO-2601` đã đóng. Đề nghị sửa nhãn thành `Kệ B` đã được gửi, chưa có kết luận từ nguồn giả lập. Nhân sự hành chính chỉ được lập/gửi đề nghị và xem tiến độ trong phạm vi này; nhân sự đối soát chỉ được xem bảng không tác động đã được phân công. Chưa có thay đổi nào được ghi nhận.

**Đầu ra:** lập bảng bốn đối tượng (đợt, siêu dữ liệu, phiên yêu cầu, bảng đối soát), trạng thái hiện tại và việc được/không được làm của hai vai trò. Đề xuất một câu hiển thị giúp không hiểu nhầm đợt đang nội trú.

### Bài 2: Kiểm tra phạm vi phê duyệt

Đề xuất đã được xem xét là `Bộ A` → `Bộ B` trên `v3`. Sau đó người đề nghị muốn thêm thay đổi nhãn thành `Bộ C` và đổi ngày đóng đợt để “đồng bộ”. Hãy phân loại từng thay đổi: còn khớp đề xuất, cần xem xét lại trong phạm vi nhãn, hay nằm ngoài phạm vi toàn bộ phiên này. Chỉ ra những đối tượng phải giữ nguyên.

**Đầu ra:** bảng phân loại ba thay đổi (`A` → `B`, `A` → `C`, đổi ngày đóng đợt), điều kiện còn thiếu và danh sách bất biến; không giả định kết luận cũ áp dụng cho cả yêu cầu đã thay đổi.

### Bài 3: Phân tích tình huống chồng phiên

Hai phiên đều nhận bản nguồn `v3`. Phiên thứ nhất đã tạo `v4`; phiên thứ hai vẫn đang chờ ghi nhận trên đề xuất cũ. Hãy mô tả trạng thái đúng của phiên thứ hai, bằng chứng cần kiểm tra và lý do không được dùng kết luận cũ để ghi đè.

**Đầu ra:** một dòng quyết định trạng thái của phiên thứ hai, ít nhất ba bằng chứng phải đối chiếu và hai tiêu chí Given–When–Then: một cho bản nguồn đã đổi, một cho gửi lặp chính thao tác đã thành công. Không tự suy ra hai phiên là cùng một thao tác.

### Bài 4: Đối chiếu kết quả cuối

Sau khi nhãn đổi đúng, báo cáo hiện diện tăng một người nội trú và bảng phí tăng khoản bảo hiểm còn phải thu từ 3.000.000 lên 3.500.000 đồng. Hãy xác định vì sao chưa thể chấp nhận kết quả, các bằng chứng cần giữ và những quy trình nào không được tự thực hiện để “sửa cho cân”.

**Đầu vào bổ sung:** các ô phí khác và dữ kiện còn lại giữ đúng bảng mục 7.1; chưa có kết luận về nguyên nhân sai lệch.

**Đầu ra:** biên bản nghiệm thu ngắn gồm mức chênh lệch, bất biến bị vi phạm, trạng thái phiên, ít nhất bốn nhóm bằng chứng, đầu mối vai trò cần xem xét theo mô hình và hai tiêu chí Given–When–Then ngăn báo hoàn tất sai. Chỉ phân tích và giữ bằng chứng, không hướng dẫn sửa các hệ thống liên quan.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Một bảng phù hợp:

| Đối tượng | Trạng thái hiện tại | Giới hạn của hai vai trò trong đề bài |
|---|---|---|
| Đợt `IP-DEMO-2601` | Đã đóng | Không vai trò nào được đổi trạng thái đợt qua phiên nhãn |
| Siêu dữ liệu của `PKT-DEMO-2601` | `v2`, nhãn `Kệ A` | Hành chính chỉ đề nghị thay đổi; đối soát không sửa nhãn; chưa đủ điều kiện ghi nhận |
| Phiên yêu cầu | Chờ xem xét, vì đã gửi nhưng chưa có kết luận | Hành chính xem tiến độ của mình, không tự xác nhận đã duyệt; đối soát không cấp phê duyệt |
| Bảng đối soát | Dữ kiện đọc, chưa có biến động do phiên | Đối soát xem phần được phân công, không giao dịch; vai trò hành chính không mặc nhiên có quyền xem bảng |

Không vai trò nào mặc nhiên được xem toàn bộ hồ sơ. Câu hiển thị: “Đợt đã đóng · Đề nghị sửa nhãn đang chờ xem xét”. Tách như vậy vì chờ xử lý tài liệu không biểu thị sự hiện diện nội trú.

**Bài 2.** `Bộ A` → `Bộ B` còn khớp nội dung đề xuất gốc, nhưng vẫn phải kiểm tra phiên bản nguồn, kết luận và giới hạn tại thời điểm ghi nhận. `Bộ A` → `Bộ C` là đề xuất nhãn mới, cần bằng chứng và kết luận tương ứng mới; không kế thừa tự động quyết định cho `Bộ B`. Đổi ngày đóng đợt nằm ngoài toàn bộ phiên nhãn, không được thêm vào đề xuất dù với lý do “đồng bộ”. Khi cả yêu cầu đã bị sửa, tạm dừng để tách rõ phạm vi, không tự thực hiện phần cũ. Giữ nguyên định danh người bệnh, đợt/thời điểm đóng, lịch hẹn, chỉ định, kết quả, giường và toàn bộ bảng phí vì chúng không thuộc thay đổi nhãn.

**Bài 3.** Phiên thứ hai phải `Tạm dừng` vì bản nguồn không còn là `v3`; không được coi `v4` của phiên thứ nhất là kết quả của mình. Đối chiếu bản hiện hành cùng chuỗi trước/sau, định danh hai phiên và thao tác, nội dung đề xuất, kết luận/phạm vi đã cấp và sự kiện ghi nhận. Tiêu chí 1: Given phiên thứ hai căn cứ `v3` nhưng hiện hành là `v4`, When xét ghi nhận, Then không tạo bản mới bằng kết luận cũ, lưu xung đột và yêu cầu xem xét lại. Tiêu chí 2: Given đã chứng minh chính thao tác được gửi lại đã tạo `v4`, When nhận lặp, Then đọc kết quả đã có và tiếp tục đối chiếu còn thiếu, không sinh `v5`. Khác định danh phiên không chứng minh gửi lặp; chưa rõ kết quả phải tra cứu, không tự đoán thất bại hay thành công.

**Bài 4.** Chênh lệch khoản bảo hiểm còn phải thu là `3.500.000 − 3.000.000 = +500.000 đồng`; hiện diện tăng 1 cũng vi phạm bất biến. Trong khi các ô khác giữ nguyên, tổng còn phải thu không còn đối chiếu được với tổng nghĩa vụ trừ đã nhận; không được suy ra cần thu thêm tiền. Biên bản ghi `Chưa đạt`, phiên chưa được kết thúc; nếu nhãn đã ghi, giữ trạng thái đã ghi nhận nhưng còn cần đối chiếu/xử lý sai lệch thay vì coi là chưa ghi. Giữ ảnh chụp trạng thái/hiện diện trước-sau, bảng phí từng bên trước-sau, chuỗi `v3/v4` cùng đề xuất và kết luận, nhật ký có mã thao tác/thời điểm/kết quả. Vai trò quản trị hồ sơ xem phạm vi thay đổi, vai trò đối soát xem bảng phí và đầu mối được phân công xem báo cáo hiện diện; chỉ chuyển bằng chứng tối thiểu cần thiết. Given nhãn đúng nhưng hiện diện tăng 1, When nghiệm thu, Then không báo hoàn tất. Given khoản phải thu lệch 500.000 đồng, When đối chiếu, Then ghi sai lệch và giữ bảng nguồn; không tự hoàn/thu tiền, tái tính giá, thay đổi nhập/ra viện, sửa kết quả hay xóa nhật ký. Hai nhánh cùng không đạt nhưng chưa đủ chứng cứ để quy nguyên nhân cho một hệ thống cụ thể.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phiên sửa nhãn ở trạng thái “Đang xử lý” không cho phép kết luận người bệnh đang nội trú?
2. Một mã `APR` được chụp trên màn hình có đủ chứng minh đề xuất được phê duyệt không? Cần phân biệt hai loại thông tin nào?
3. Liên kết nguồn gốc phiên bản và nhật ký sự kiện trả lời hai nhóm câu hỏi khác nhau thế nào?
4. Vì sao tổng nghĩa vụ không đổi chưa đủ chứng minh phần phí của từng bên không bị ảnh hưởng?
5. Khi không nhận được phản hồi ghi nhận, vì sao không được mặc định là thất bại rồi ghi lại?
6. Phát hiện kết quả cần sửa hoặc dịch vụ đã thu tiền cần hủy trong lúc xem nhãn có làm mở rộng phạm vi phiên này không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Trạng thái thuộc hai đối tượng khác nhau. Phiên nhãn chỉ phản ánh tiến độ xử lý siêu dữ liệu; trạng thái đợt và báo cáo hiện diện phải giữ nguyên, không suy ra nhập viện lại từ trạng thái phiên.
2. Không đủ. Chuỗi tham chiếu chỉ định vị một quyết định, còn kết luận từ nguồn giả lập đã xác nhận mới là đầu vào để đối chiếu đúng đề xuất, phiên bản và phạm vi. Bài không hướng dẫn tạo hoặc vượt qua cơ chế xác nhận đó.
3. Nguồn gốc cho biết bản nào hình thành từ đâu, qua hoạt động, bằng chứng và vai trò nào. Nhật ký cho biết ai truy cập/thực hiện việc gì, lúc nào và kết quả ra sao; cả tác vụ bị từ chối hoặc thất bại cũng có thể cần lưu sự kiện. Chỉ có một loại không trả lời đầy đủ cả hai nhóm.
4. Có thể chuyển nhầm nghĩa vụ từ người bệnh sang bên bảo hiểm mà tổng vẫn giữ nguyên. Vì vậy phải so từng ô nghĩa vụ, đã nhận, còn phải thu của mỗi bên với ảnh chụp nguồn, không chỉ so dòng tổng.
5. Ghi nhận có thể đã thành công nhưng phản hồi bị mất. Cần đối chiếu kết quả và dấu vết của chính định danh thao tác; tạo lại ngay có thể sinh thêm phiên bản hoặc xử lý trùng, còn tự báo xong có thể bỏ sót kiểm tra.
6. Không. Chỉ ghi nhận phát hiện và phân luồng theo thẩm quyền; sửa kết quả cần quản lý phiên bản riêng, hủy dịch vụ/hoàn tiền thuộc quy trình khác. Phiên nhãn không được tự thay những đối tượng này hoặc coi tham chiếu phê duyệt nhãn là quyền sửa chung.

</details>

## Checklist nghiệm thu

- [ ] Xác định tất cả mã là dữ liệu tổng hợp; không có hồ sơ, giao dịch hoặc môi trường vận hành thật trong sản phẩm thực hành.
- [ ] Tách trạng thái phiên nhãn, trạng thái đợt và trạng thái đối chiếu; báo cáo hiện diện không lấy trạng thái phiên thay trạng thái đợt.
- [ ] Danh sách được phép chỉ chứa `archivePacketLabel`; đề xuất có đúng giá trị trước/sau, bản nguồn và bằng chứng liên quan.
- [ ] Đối chiếu đầu vào kết luận với đúng đề xuất, phiên bản và phạm vi; mã tham chiếu chưa xác nhận không đủ điều kiện ghi nhận.
- [ ] Ghi rõ quyền từng vai trò trong phạm vi được giao; đối soát phí không kèm quyền sửa nhãn, xem toàn bộ hồ sơ hoặc giao dịch tiền.
- [ ] Giữ bản `v3` và liên kết `v4` → `v3`, đề xuất, bằng chứng, tham chiếu kết luận; không ghi đè hay ghi lùi thời điểm.
- [ ] Bản nguồn thay đổi hoặc đề xuất bị sửa dẫn đến tạm dừng/xem xét lại, không áp dụng kết luận cũ cho nội dung mới.
- [ ] Gửi lặp và phản hồi gián đoạn được đối chiếu theo đúng thao tác; không tự sinh bản tiếp theo khi kết quả cũ đã có hoặc còn chưa rõ.
- [ ] So từng ô phí của mỗi bên và dòng tổng với bảng nguồn; biến động tiền bằng 0 đồng, không phát sinh thu/hoàn/tái tính giá.
- [ ] Xác nhận đợt, hiện diện/giường, lịch hẹn, định danh hồ sơ, dịch vụ và kết quả đều không đổi; vấn đề ngoài phạm vi được tách riêng.
- [ ] Chỉ chấp nhận hoàn tất khi có nhật ký, chuỗi phiên bản và đủ bằng chứng đối chiếu; sai lệch còn mở được ghi rõ, không bị xóa để báo đạt.

## Kết luận

Mở phiên điều chỉnh hành chính sau đóng đợt đòi hỏi ranh giới chặt chẽ hơn một thao tác đổi trạng thái. Mô hình tốt phải chỉ rõ phạm vi siêu dữ liệu, kết luận phê duyệt tương ứng, bản trước/sau và kiểm tra không tác động. Với tình huống của bài, chỉ nhãn lưu trữ giả lập được thay đổi; đợt nội trú, người bệnh, lịch hẹn, dịch vụ, kết quả và nghĩa vụ tài chính đều được giữ nguyên.

## Tài liệu tham khảo

- [HL7 FHIR R4 v4.0.1 — Encounter, mục Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): tra cứu ranh giới giữa Encounter và Appointment để không trộn trạng thái phiên xử lý tài liệu với trạng thái đợt hay lịch hẹn.
- [HL7 FHIR R4 v4.0.1 — Provenance, mục Scope and Usage](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc hình thành một phiên bản tài nguyên, các đối tượng/hoạt động/vai trò liên quan và tham chiếu phiên bản.
- [HL7 FHIR R4 v4.0.1 — AuditEvent, mục Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra cứu mục đích nhật ký an ninh, sự kiện quyết định truy cập, phạm vi người được xem và tính toàn vẹn bản ghi kiểm tra.

Các trang R4 trên đã được mở kiểm chứng khi biên tập. Chúng được dẫn để tham khảo khái niệm; các mã `AC-DEMO`, nhãn `Bộ A/Bộ B`, trạng thái phiên và tiêu chí nghiệm thu trong bài là thiết kế học tập tự đặt, không phải trường tài nguyên FHIR hay kết luận tuân thủ pháp luật. Bài không hướng dẫn nhập/ra viện, thay đổi hồ sơ thật hoặc quyết định chuyên môn, tài chính hay pháp lý.
