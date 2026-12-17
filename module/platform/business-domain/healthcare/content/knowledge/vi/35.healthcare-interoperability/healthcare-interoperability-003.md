# Tham chiếu Patient, Appointment và Encounter để thống nhất nghĩa nghiệp vụ

> **Trọng tâm bài học:** Phân biệt hồ sơ hành chính về người nhận dịch vụ, lịch hẹn và lượt để các bên đối chiếu đúng đối tượng. **Nguyên tắc cốt lõi:** Mỗi kết luận về thay đổi liên hệ phải có nguồn, phạm vi và căn cứ xác nhận riêng; một thay đổi không tự lan thành kết luận về dịch vụ, kết quả, quyền truy cập hoặc viện phí.

> **Phạm vi:** Bài thuộc chương Liên thông dữ liệu của BUSINESS_DOMAIN_HEALTHCARE. Trọng tâm là thống nhất nghĩa giữa các bên vận hành, không thiết kế thông điệp hay triển khai API. Toàn bộ mã trong tình huống là token giả lập, không đại diện cho người, cơ sở, chứng từ hoặc hồ sơ thật. Bài không hướng dẫn chẩn đoán, điều trị, quyết định quyền được phục vụ hoặc tư vấn tài chính.

## Mục tiêu học tập

- Phân loại đúng một mô tả nghiệp vụ vào ba khái niệm Patient, Appointment hoặc Encounter.
- Tách được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và kết quả trong một tình huống giả lập.
- Viết được quy ước tham chiếu có nêu bên quản lý, nguồn phát hành mã, phạm vi sử dụng và người xử lý khi chưa thống nhất.
- Giải thích được vì sao thay đổi một đối tượng không đủ căn cứ để tự thay đổi các đối tượng còn lại.
- Chỉ ra phần thông tin tối thiểu từng vai trò được xem, cùng căn cứ riêng để xác nhận phần viện phí mỗi bên chịu.

## 1. Vấn đề nghiệp vụ cần giải quyết

Hai bộ phận có thể cùng nói “mã khám” nhưng đang chỉ hai đối tượng khác nhau. Bộ phận đặt lịch dùng từ này cho một lần giữ chỗ; bộ phận tiếp nhận dùng cho lượt làm việc; bộ phận quản trị dữ liệu lại hiểu là hồ sơ người bệnh. Nếu trao đổi chỉ một mã mà không nói rõ nghĩa, báo cáo có thể đếm sai, nhân viên có thể xem nhầm ngữ cảnh hoặc chứng từ có thể được đối chiếu sang một lượt khác.

Bài không nhắc lại phương pháp BA tổng quát đã có trong BUSINESS_ANALYSIS. Các bảng và câu hỏi dưới đây phục vụ trực tiếp việc phân tích vận hành cơ sở y tế.

## 2. Mốc tham chiếu chính thức và giới hạn diễn giải

Bài cố định tài liệu đối chiếu ở **HL7 FHIR R4, phiên bản 4.0.1**. Ba trang dưới đây đều ghi rõ phiên bản này và có địa chỉ theo bản phát hành. Đây là mốc tham khảo của bài, không phải tuyên bố rằng mọi cơ sở đều sử dụng R4 hoặc đã triển khai FHIR.

### 2.1. Patient: đối tượng hành chính về người nhận dịch vụ

FHIR R4 mô tả Patient bằng thông tin nhân khẩu và hành chính về người nhận dịch vụ. Mỗi tổ chức có thể duy trì bản ghi riêng; vì vậy cùng một người có thể hiện diện trong nhiều bản ghi Patient. Trong bài, “hồ sơ người bệnh” chỉ mang nghĩa hành chính này, không phải toàn bộ bệnh án. [Nguồn: HL7 FHIR R4 Patient, mục Scope and Usage](https://hl7.org/fhir/R4/patient.html#scope).

### 2.2. Appointment: việc thu xếp một cuộc hẹn

Appointment biểu diễn việc đặt một sự kiện vào thời gian xác định với các bên tham gia. Một lịch hẹn có thể dẫn tới một hoặc nhiều Encounter. Có lịch hẹn chưa chứng minh dịch vụ đã diễn ra. Trong bài, thuật ngữ tiếng Việt tương ứng là “lịch hẹn”. [Nguồn: HL7 FHIR R4 Appointment, phần định nghĩa và Scope and Usage](https://hl7.org/fhir/R4/appointment.html).

### 2.3. Encounter: ngữ cảnh một lần tương tác cung cấp dịch vụ

Encounter biểu diễn tương tác giữa người bệnh và bên cung cấp dịch vụ. Bản ghi có thể tồn tại từ giai đoạn dự kiến; không được hiểu rằng cứ có Encounter là tương tác đã diễn ra. Cách chia hoặc gộp lượt phụ thuộc quy trình từng tổ chức. Trong bài dùng tên “lượt khám”, nhưng không giới hạn nghĩa ở một lần gặp tại một phòng. [Nguồn: HL7 FHIR R4 Encounter, mục Scope and Usage](https://hl7.org/fhir/R4/encounter.html#scope).

**Cách sử dụng nguồn:** Ba định nghĩa trên là căn cứ thuật ngữ. Các vai trò, token, quy tắc chọn lịch và nhánh xử lý bên dưới là **quy ước vận hành giả lập của bài**, không phải yêu cầu bắt buộc của FHIR. Bài không cung cấp cấu trúc tài nguyên, trường dữ liệu, câu lệnh hoặc mẫu trao đổi điện tử.

## 3. Tách đối tượng trước khi thống nhất mã

### 3.1. Bảng phân biệt dùng trong buổi làm rõ nghiệp vụ

| Câu hỏi của nhân viên | Đối tượng cần làm rõ | Điều không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Đang nói đến hồ sơ hành chính nào? | Patient | Người này chỉ có một bản ghi ở mọi nơi |
| Đã thu xếp cuộc hẹn nào? | Appointment | Người bệnh đã được phục vụ |
| Đang theo dõi lượt làm việc nào? | Encounter | Một lịch hẹn luôn tương đương đúng một lượt |
| Đang nói đến yêu cầu dịch vụ nào? | Chỉ định dịch vụ | Yêu cầu đã được thực hiện hoặc đã có kết quả |
| Đang đối chiếu bản kết quả nào? | Kết quả và phiên bản của nó | Bản đang hiển thị là bản duy nhất từng tồn tại |
| Khoản thu, điều chỉnh hoặc trách nhiệm chi trả nào? | Hồ sơ tài chính liên quan | Người được tham chiếu mặc nhiên phải chịu toàn bộ khoản đó |

Ba dòng đầu thống nhất nghĩa tham chiếu chính của bài. Ba dòng sau giữ ranh giới với các đối tượng nghiệp vụ khác; không dùng chúng làm định nghĩa tài nguyên FHIR bổ sung.

### 3.2. Một nhãn giao diện có thể che nhiều nghĩa

Giả sử màn hình liên thông hiển thị một ô “Hồ sơ: QEL-7”. Nhân viên tiếp nhận cần hỏi:

1. Đây là token của bản ghi hành chính hay của lượt?
2. Bên nào phát hành token?
3. Token chỉ có nghĩa trong cơ sở nào?
4. Bản ghi nào là nguồn đối chiếu khi hai nơi diễn giải khác nhau?
5. Ai có quyền xác nhận việc sửa liên kết và bằng chứng nào phải được giữ?

Không yêu cầu người học đoán nghĩa từ hình thức token. Trong bài, `QEL-7` hay `RAK-6` tự chúng không mang thông tin về người, loại dịch vụ hoặc trạng thái.

Một câu nghiệp vụ rõ nghĩa hơn là:

> “Trong phạm vi cơ sở giả lập VEK-2, lượt mang token RAK-6 được đối chiếu với hồ sơ hành chính QEL-7; lịch hẹn liên quan là TMX-2. Các token này là ba đối tượng riêng.”

Câu này chỉ mô tả quan hệ đã được xác nhận trong tình huống, không phải nội dung thông điệp truyền giữa hệ thống.

## 4. Mô hình quan hệ khái niệm của tình huống

Sơ đồ sau là bản đồ đọc hiểu, không phải sơ đồ cơ sở dữ liệu và không ấn định số lượng liên kết bắt buộc cho mọi cơ sở.

```mermaid
flowchart LR
    P["Hồ sơ hành chính QEL-7"]
    A["Lịch hẹn TMX-2"]
    E["Lượt RAK-6"]
    O["Chỉ định FES-3"]
    R["Kết quả WUC-8"]
    F["Hồ sơ tài chính CYN-5"]
    P -->|"đối tượng được hẹn"| A
    P -->|"đối tượng của lượt"| E
    A -.->|"liên hệ đã được xác nhận"| E
    E -->|"ngữ cảnh nghiệp vụ"| O
    E -->|"ngữ cảnh nghiệp vụ"| R
    E -->|"ngữ cảnh đối chiếu"| F
```

Trong mô hình giả lập này:

- Đổi thông tin đặt lịch được ghi nhận ở phần lịch, kèm việc xem xét các liên hệ liên quan.
- Sửa liên kết hồ sơ hành chính cần giữ dấu vết nguồn và người phê duyệt.
- Tình trạng một chỉ định được theo dõi riêng với lịch và lượt.
- Phiên bản kết quả được quản lý riêng, không lấy tình trạng hoàn tất của lượt để thay cho lịch sử bản kết quả.
- Tình trạng khoản thu hoặc hồ sơ điều chỉnh được theo dõi riêng, không lấy tình trạng lịch làm chứng từ hoàn tiền.

Các mối liên hệ giúp tìm đúng ngữ cảnh. Chúng không thay thế việc xác nhận rằng một thay đổi đã được tiếp nhận và xử lý ở từng bộ phận.

## 5. Quy ước tham chiếu ở mức nghiệp vụ

Nhóm vận hành giả lập thống nhất mỗi khi trao đổi về một đối tượng phải trả lời được sáu điểm sau.

| Điểm cần thống nhất | Nội dung cần ghi trong tài liệu nghiệp vụ | Ví dụ trong bài |
|---|---|---|
| Nghĩa đối tượng | Đối tượng đang phục vụ câu hỏi nào | RAK-6 chỉ lượt đang được đối chiếu |
| Nguồn phát hành token | Bên chịu trách nhiệm giải thích mã | VEK-2 phát hành token trong ca giả lập |
| Phạm vi có hiệu lực | Token được hiểu trong ranh giới nào | Chỉ trong tập tình huống được mô tả |
| Căn cứ liên hệ | Vì sao biết hai đối tượng có liên quan | Biên nhận đối chiếu giả lập NAF-2 |
| Trạng thái xác nhận | Đã được người có thẩm quyền xác nhận hay còn chờ rà soát | Liên hệ QEL-7 với RAK-6 đã được xác nhận |
| Lịch sử thay đổi | Ai xác nhận, thay đổi gì, căn cứ nào, thứ tự diễn biến | Quyết định ZEM-4 ghi nhận việc hiệu chỉnh liên hệ |

Các nhãn “đã xác nhận” và “chờ rà soát” ở đây là nhãn tác nghiệp của bài, không phải mã trạng thái chuẩn FHIR.

### 5.1. Khi hai nguồn cùng có một token

Trong bài tập mở rộng của buổi phân tích, nếu hai bên đều đưa token `QEL-7`, nhóm không kết luận ngay đó là cùng bản ghi. Phải xác nhận nguồn và phạm vi của từng bên.

Cũng không được suy ngược: hai token khác nhau chưa đủ để kết luận đó là hai người khác nhau. Việc xác nhận liên hệ hồ sơ cần người có thẩm quyền và căn cứ đối chiếu phù hợp với quy định của cơ sở.

Không dùng tên, số liên lạc, thông tin định danh thật hoặc nội dung kết quả thật để minh họa điều này. Người học chỉ làm việc với kết luận đối chiếu đã được cung cấp trong dữ kiện giả lập.

### 5.2. Khi nghĩa của token chưa thống nhất

Quy trình giả lập áp dụng cho **công việc đối chiếu hành chính**:

1. Ghi nhận câu hỏi chưa rõ và hai cách diễn giải đang mâu thuẫn.
2. Chuyển câu hỏi đến chủ sở hữu nghiệp vụ tương ứng.
3. Hạn chế phát tán thêm kết luận chưa được kiểm chứng.
4. Lưu căn cứ của kết luận sau rà soát và thông báo lại cho các bộ phận được phép nhận.

Nhánh này không phải hướng dẫn trì hoãn, từ chối hoặc quyết định việc cung cấp dịch vụ y tế. Bài chỉ xử lý chất lượng nghĩa và liên hệ giữa các bản ghi hành chính.

## 6. Sản phẩm mẫu: nhiều sự kiện, không gom thành một “hồ sơ”

### 6.1. Dữ kiện ban đầu

Cơ sở giả lập `VEK-2` đang đối chiếu các bản ghi sau. Tất cả token đều vô nghĩa ngoài bài học.

| Đối tượng | Token | Dữ kiện đã cho |
|---|---|---|
| Hồ sơ hành chính thứ nhất | QEL-7 | Được chọn làm đầu mối sau khi có quyết định đối chiếu |
| Hồ sơ hành chính thứ hai | VON-4 | Ban đầu chỉ bị nghi trùng với QEL-7 |
| Lịch hẹn thứ nhất | TMX-2 | Đã được xác nhận trong kịch bản |
| Lịch hẹn thứ hai | UBD-9 | Theo dữ kiện bài, đặt trùng nguồn lực và khoảng hẹn với TMX-2 |
| Lượt đang đối chiếu | RAK-6 | Đã diễn ra tương tác trong kịch bản, liên hệ TMX-2 được xác nhận |
| Chỉ định dịch vụ | FES-3 | Có ghi nhận thu trước đó, sau đó phát sinh yêu cầu hủy hành chính |
| Hồ sơ điều chỉnh tài chính | CYN-5 | Ban đầu chưa có kết luận về xử lý khoản đã thu |
| Kết quả của một dịch vụ khác trong cùng lượt | WUC-8 | Cần sửa thông tin quản trị phiên bản, không cung cấp nội dung chuyên môn |
| Hai nhãn phiên bản của WUC-8 | BEX-2 và KOR-9 | BEX-2 là bản trước, KOR-9 là bản thay thế được xác nhận trong ca giả lập |

**Lưu ý tách nhánh:** WUC-8 không phải kết quả của FES-3. Bài chủ động tách hai dịch vụ để người học không suy diễn rằng chỉ định đã bị hủy vẫn tạo kết quả. Không có nội dung xét nghiệm, chẩn đoán, thuốc hoặc quyết định điều trị trong tình huống.

Nhóm vận hành nhận thêm hai bằng chứng giả lập ở các bước sau:

- `NAF-2`: kết luận của người có thẩm quyền rằng QEL-7 và VON-4 là hai hồ sơ hành chính của cùng một đối tượng trong kịch bản.
- `ZEM-4`: quyết định cho phép dùng QEL-7 làm đầu mối đối chiếu, đồng thời bảo toàn lịch sử nguồn từ VON-4.

Trước khi có hai bằng chứng này, giả thiết trùng không được coi là quyết định gộp.

### 6.2. Bước A: nhận diện đặt trùng, không gộp cả lượt

Người phụ trách đặt lịch đối chiếu TMX-2 và UBD-9 theo dữ kiện về khoảng hẹn và nguồn lực đã cho. Theo chính sách giả lập, TMX-2 được giữ; UBD-9 được ghi nhận là lịch hẹn trùng đã xử lý, có lý do và người xác nhận.

Kết luận chỉ áp dụng cho hai lịch này. Nó không tự:

- Xóa hồ sơ VON-4.
- Xóa hoặc tạo thêm lượt RAK-6.
- Hủy FES-3.
- Thay đổi phiên bản WUC-8.
- Xác nhận bất kỳ khoản tiền nào đã được hoàn.

**Điểm thiết kế cần chốt:** Nếu một cuộc hẹn được thay thế bởi cuộc hẹn khác, người đọc phải biết bản nào được giữ để sử dụng và bản nào được lưu làm lịch sử. Không trình bày hai lịch như hai lượt đã diễn ra chỉ để làm khớp báo cáo.

### 6.3. Bước B: xử lý hồ sơ nghi trùng bằng phê duyệt riêng

Khi mới nhận cảnh báo trùng, nhân viên chỉ ghi nhận “cần rà soát”. Sau khi NAF-2 và ZEM-4 được xác nhận trong kịch bản, đầu mối quản trị dữ liệu mới ghi nhận việc hợp nhất quản lý hồ sơ theo quyết định đó.

Đầu ra cần bảo toàn:

- Token hồ sơ nguồn VON-4 và căn cứ chuyển sang đầu mối QEL-7.
- Liên hệ trước và sau của các đối tượng bị tác động.
- Người phê duyệt, lý do và thứ tự thay đổi.
- Danh sách bộ phận cần được thông báo theo quyền hạn.

RAK-6 vẫn là lượt RAK-6. Việc hợp nhất quản lý hai hồ sơ không phải căn cứ để hợp nhất mọi lịch, mọi lượt hoặc mọi khoản tiền từng liên quan. Một liên hệ phát hiện sai được xử lý bằng quyết định hiệu chỉnh có dấu vết; không xóa lịch sử để làm như sai sót chưa từng tồn tại.

### 6.4. Bước C: hủy dịch vụ đã thu tiền là một nhánh riêng

FES-3 có yêu cầu hủy hành chính và có khoản đã thu trong kịch bản. Bộ phận phụ trách dịch vụ xác nhận kết quả xử lý yêu cầu hủy; bộ phận tài chính xác nhận riêng việc đối chiếu khoản thu và hồ sơ CYN-5.

Người phân tích phải phân biệt ít nhất ba kết luận:

1. Yêu cầu hủy đã được tiếp nhận.
2. Việc hủy dịch vụ đã được xác nhận.
3. Việc xử lý khoản đã thu đã có kết luận và bằng chứng tương ứng.

Ba kết luận có thể xuất hiện ở các thời điểm khác nhau trong chuỗi diễn biến giả lập. Tại lúc CYN-5 còn chờ rà soát, báo cáo không được ghi “đã hoàn tiền” chỉ vì FES-3 đã có kết luận hủy.

Bài không xác định số tiền phải hoàn, điều kiện hoàn, quyền lợi bảo hiểm hay phương án tài chính. Các nội dung đó cần hồ sơ và chính sách có thẩm quyền riêng, không được suy từ tham chiếu Patient, Appointment hoặc Encounter.

### 6.5. Bước D: kết quả sửa đổi giữ được dòng lịch sử

Với WUC-8, dữ kiện bài cho biết KOR-9 là bản thay thế được xác nhận, còn BEX-2 là bản trước. Người phụ trách quản trị kết quả ghi nhận quan hệ thay thế và căn cứ xác nhận. Không hiển thị BEX-2 như bản hiện hành sau khi việc thay thế đã được công bố cho phạm vi được phép.

Việc sửa bản kết quả không đổi nghĩa RAK-6 thành lượt mới. Liên hệ với lượt và hồ sơ vẫn cần đọc được theo lịch sử nếu trước đó có hiệu chỉnh hồ sơ hành chính. Nhân viên đối chiếu hành chính chỉ cần biết token, tình trạng phiên bản và căn cứ công bố; không cần xem nội dung chuyên môn.

Điểm kiểm chứng là **truy được bản trước, bản thay thế và căn cứ thay đổi**, không phải đánh giá nội dung kết quả.

### 6.6. Bảng kết luận sau đối chiếu

| Vấn đề | Kết luận được phép ghi trong ca giả lập | Điều còn phải tách riêng |
|---|---|---|
| Hai hồ sơ QEL-7, VON-4 | Quản lý theo đầu mối QEL-7 sau NAF-2 và ZEM-4 | Không xóa nguồn hoặc tự gộp các lượt khác |
| Hai lịch TMX-2, UBD-9 | TMX-2 được giữ theo quyết định tác nghiệp giả lập | RAK-6 có lịch sử độc lập |
| Chỉ định FES-3 | Có nhánh xử lý hủy riêng | CYN-5 quyết định trạng thái đối chiếu khoản thu |
| Kết quả WUC-8 | KOR-9 thay thế BEX-2 theo dữ kiện đã xác nhận | Không suy ra một lượt mới |
| Trách nhiệm viện phí | Chỉ ghi phần đã có căn cứ được duyệt | Không suy từ hồ sơ người bệnh hoặc tình trạng lịch |

### 6.7. Phiếu đối chiếu hoàn chỉnh tại điểm bàn giao

Chọn điểm chốt giả lập sau khi đã xác nhận NAF-2, ZEM-4, xử lý lịch trùng và công bố quan hệ thay thế phiên bản; CYN-5 vẫn còn chờ rà soát. Bảng dưới đây là **sản phẩm nghiệp vụ hoàn chỉnh tại điểm chốt đó**, không phải mẫu bản tin, lệnh sửa dữ liệu hoặc chứng từ xác nhận hoàn tiền.

| Hạng mục bàn giao | Kết luận được ghi | Căn cứ hoặc lịch sử cần đọc được | Đầu mối được giao xác nhận |
|---|---|---|---|
| Nguồn và phạm vi | Mọi token trong phiếu thuộc ca VEK-2, chỉ dùng trong tình huống này | Nguồn phát hành VEK-2; không đối chiếu với mã thật | Đầu mối quản trị hồ sơ |
| Hồ sơ hành chính | QEL-7 là đầu mối; VON-4 được giữ làm dấu vết nguồn | NAF-2 xác nhận trùng, ZEM-4 cho phép dùng đầu mối; đọc được liên hệ trước và sau | Đầu mối quản trị hồ sơ theo quyết định đã cho |
| Lịch hẹn | Giữ TMX-2; UBD-9 là lịch trùng đã xử lý | Lý do trùng nguồn lực và khoảng hẹn, người xác nhận quyết định giữ lịch | Người phụ trách đặt lịch |
| Lượt | RAK-6 vẫn là lượt đang đối chiếu, gắn QEL-7 và liên hệ TMX-2 đã xác nhận | Không tạo hoặc xóa lượt vì xử lý lịch trùng hay hợp nhất quản lý hồ sơ | Đầu mối tiếp nhận đối chiếu phần việc được giao |
| Hủy dịch vụ | FES-3 đã có xác nhận hủy hành chính | Tách yêu cầu hủy khỏi xác nhận hủy và khỏi kết luận về khoản thu | Bộ phận phụ trách dịch vụ |
| Khoản đã thu | CYN-5 còn chờ rà soát; chưa có căn cứ ghi đã hoàn tiền | Truy được hồ sơ xử lý khoản thu độc lập với xác nhận hủy FES-3 | Nhân viên tài chính theo nhiệm vụ |
| Phiên bản kết quả | WUC-8 có KOR-9 thay thế BEX-2 trong phạm vi đã công bố | Giữ BEX-2, KOR-9 và căn cứ thay đổi; không đưa nội dung chuyên môn vào phiếu | Đầu mối quản trị phiên bản kết quả |
| Phân bổ viện phí | Phần người bệnh, bảo hiểm và cơ sở chịu đều chưa xác định trong dữ kiện này | Không có hồ sơ phân bổ được duyệt để kết luận; không tự điền phần còn lại | Đầu mối tài chính chờ căn cứ có thẩm quyền |

Phiếu chỉ được bàn giao theo từng phần trong ma trận quyền ở mục 7. Người nhận phần lịch không mặc nhiên nhận phần khoản thu hay lịch sử phiên bản kết quả.

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ loại đối tượng cùng token và phạm vi:** Người nhận nhận ra ngay đang đối chiếu hồ sơ, lịch hay lượt, thay vì suy nghĩa từ hình thức token; cùng token ngoài phạm vi này chưa phải cùng bản ghi.
2. **Tách từng kết luận cùng căn cứ riêng:** Việc hủy FES-3 không thể làm CYN-5 tự chuyển thành đã xử lý; cách tách này giúp phát hiện thiếu xác nhận thay vì che bằng một trạng thái “xong” chung.
3. **Giữ nguồn trước/sau và chỉ chia sẻ phần cần thiết:** VON-4 và BEX-2 vẫn giải thích được lịch sử, còn người nhận không phải xem nội dung ngoài nhiệm vụ để biết có thay đổi liên hệ.

**Nhánh ngoại lệ tại bàn giao:** Nếu chưa có ZEM-4 dù đã nhận NAF-2, dòng hồ sơ chỉ ghi đã có kết luận đối chiếu trùng nhưng còn chờ quyết định về đầu mối; không công bố QEL-7 là đầu mối mới. Các dòng lịch, khoản thu và phiên bản kết quả vẫn được ghi theo căn cứ riêng đã có, không đồng loạt đổi sang cùng một kết luận. Việc chờ quyết định ở đây chỉ áp dụng cho tài liệu đối chiếu hành chính, không quyết định việc cung cấp dịch vụ y tế.

## 7. Quyền truy cập: biết liên hệ không đồng nghĩa được xem mọi nội dung

Ma trận sau là chính sách mô phỏng để thảo luận, không phải cấu hình phân quyền hay quy định pháp luật.

| Vai trò giả lập | Thông tin tối thiểu cho việc được giao | Giới hạn trong bài |
|---|---|---|
| Nhân viên đặt lịch | Token hồ sơ trong phạm vi được giao, lịch và nguồn lực liên quan | Không cần nội dung kết quả hoặc bảng viện phí chi tiết |
| Nhân viên tiếp nhận | Liên hệ hồ sơ, lịch, lượt và tình trạng xác nhận hành chính | Không tự phê duyệt gộp hồ sơ hoặc kết luận quyền lợi chi trả |
| Đầu mối quản trị hồ sơ | Căn cứ đối chiếu, hồ sơ nguồn, quyết định hiệu chỉnh | Không được mặc nhiên xem mọi nội dung chuyên môn |
| Đầu mối quản trị phiên bản kết quả | Liên hệ cần thiết, nhãn phiên bản và căn cứ công bố thuộc nhiệm vụ | Chỉ xử lý phần được phân công; không mở rộng quyền vì thấy được token |
| Nhân viên tài chính | Liên hệ lượt với khoản thu, hồ sơ điều chỉnh và căn cứ phân bổ được duyệt | Không cần đọc nội dung kết quả để biết CYN-5 đang chờ rà soát |
| Bên nhận thông tin bên ngoài | Phần dữ liệu được phép chia sẻ cho mục đích đã xác nhận | Có token không tạo thêm quyền truy cập |

Trong ca giả lập, việc gửi thông báo hiệu chỉnh liên hệ hồ sơ cũng cần xác định đúng người nhận và mức thông tin cần thiết. Không gửi toàn bộ hồ sơ chỉ để báo rằng một token đầu mối đã thay đổi.

Dấu vết đối chiếu phải hỗ trợ việc kiểm tra trách nhiệm nhưng không trở thành bản sao chứa thông tin riêng tư dư thừa. Bài chỉ lưu token và căn cứ giả lập, không sử dụng thông tin cá nhân thật.

## 8. Phần viện phí từng bên chịu: tách khỏi đối tượng được tham chiếu

Trong bài, người bệnh là đối tượng được tham chiếu trong ngữ cảnh dịch vụ; điều này không tự xác định ai chịu toàn bộ chi phí. Quy ước báo cáo mô phỏng yêu cầu ba phần được đọc riêng:

| Phần trách nhiệm | Căn cứ cần có trước khi ghi “đã xác nhận” | Khi chưa đủ căn cứ |
|---|---|---|
| Phần người bệnh chịu | Hồ sơ phân bổ đã được người có thẩm quyền xác nhận cho khoản liên quan | Ghi chưa xác định, không lấy phần còn lại để tự gán |
| Phần bên bảo hiểm chịu | Kết luận hoặc hồ sơ đối chiếu quyền lợi đã được xác nhận theo phạm vi được giao | Giữ nhãn chờ xác nhận, không ghi là đã thu |
| Phần cơ sở chịu | Quyết định phân bổ hoặc điều chỉnh thuộc thẩm quyền của cơ sở | Không âm thầm chuyển sang người bệnh hoặc bảo hiểm |

Đây là cách tách nghĩa trong tài liệu vận hành, không phải hướng dẫn tính quyền lợi, tư vấn thanh toán hoặc xác định nghĩa vụ pháp lý. Bài không đưa giá, tỷ lệ hay số tiền.

Với CYN-5, báo cáo phải tách câu hỏi “trách nhiệm thuộc bên nào” khỏi “đã có giao dịch thu hoặc hoàn được xác nhận chưa”. Cũng phải chỉ rõ quyết định phân bổ đang được dùng có trước hay sau thay đổi liên quan. Nếu tài liệu chưa đưa căn cứ phân bổ, đáp án đúng là **chưa xác định**, không suy diễn từ QEL-7, TMX-2 hoặc RAK-6.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả trong vận hành giả lập | Cách sửa cụ thể |
|---|---|---|
| “Truyền mã khám cho bên kia” | Dùng một tên cho lịch, lượt hoặc hồ sơ khiến người nhận có thể đối chiếu sai loại đối tượng | Nêu loại đối tượng, token, nguồn phát hành và mục đích đối chiếu; ví dụ “lượt RAK-6 trong ca VEK-2” |
| “Gộp hồ sơ thì gộp toàn bộ giao dịch” | Đồng nhất đối chiếu người với xử lý chứng từ làm mất ranh giới và dấu vết riêng của từng nhóm | Xác định từng nhóm bị tác động, người phê duyệt và lịch sử phải giữ; không tự gộp lịch hoặc khoản thu sau ZEM-4 |
| “Hai lịch trùng thì bỏ một lượt” | Coi lịch là lượt dẫn đến sửa nhầm đối tượng và sai số lượt | Xử lý TMX-2, UBD-9 theo quyết định về lịch; kiểm chứng RAK-6 độc lập, không xóa lượt chỉ vì trùng lịch |
| “Dịch vụ đã hủy thì khoản thu đã được hoàn” | Lấy xác nhận hủy thay bằng chứng xử lý tiền dẫn đến báo cáo sai kết quả tài chính | Đối chiếu FES-3 và CYN-5 riêng; khi CYN-5 chờ rà soát thì ghi chưa có căn cứ xác nhận hoàn tiền |
| “Có token kết quả thì được mở toàn bộ hồ sơ” | Nhầm quan hệ dữ liệu với quyền làm lộ phần thông tin ngoài nhiệm vụ | Kiểm tra quyền và mục đích theo ma trận trước khi chia sẻ; vai trò tài chính không cần nội dung WUC-8 để theo dõi CYN-5 |
| “Bản sửa chỉ cần ghi đè bản trước” | Bỏ dòng lịch sử khiến người đối chiếu không giải thích được thay đổi | Giữ nhãn BEX-2, KOR-9, quan hệ thay thế và căn cứ công bố thay vì xóa bản trước |
| “Không khớp dữ liệu thì dừng phục vụ” | Suy từ vấn đề đối chiếu sang quyết định cung cấp dịch vụ ngoài phạm vi bài | Chỉ mô tả rà soát hành chính, người xác nhận và căn cứ còn thiếu; không dùng bài làm tiêu chí cung cấp dịch vụ |

## 9. Bộ đầu ra nghiệp vụ và tiêu chí chấp nhận

Sau buổi làm rõ của ca giả lập, nhóm cần có:

1. Bảng thuật ngữ thống nhất, không dùng “hồ sơ” để thay thế cả lịch và lượt.
2. Bản đồ quan hệ cho từng token, có nguồn và phạm vi.
3. Danh sách trường hợp cần phê duyệt thay đổi liên hệ.
4. Ma trận người được xem, người được xác nhận và người được nhận thông báo.
5. Biên bản đối chiếu lịch trùng, hồ sơ trùng, hủy dịch vụ và sửa phiên bản kết quả.
6. Bảng trách nhiệm viện phí phân biệt đã xác nhận với chưa xác định, không tự điền phần còn thiếu.

### Tiêu chí chấp nhận riêng cho tình huống

- Người đọc chỉ ra đúng QEL-7 là hồ sơ hành chính, TMX-2 là lịch và RAK-6 là lượt.
- Hai lịch trùng được xử lý mà không tự xóa lượt hoặc nguồn hồ sơ.
- Trước NAF-2 và ZEM-4, VON-4 chỉ là hồ sơ nghi trùng.
- Sau đối chiếu, vẫn giải thích được nguồn VON-4 và liên hệ đã thay đổi.
- Trạng thái CYN-5 không bị suy từ việc hủy FES-3.
- WUC-8 có quan hệ BEX-2 đến KOR-9 đọc được, không cần nội dung kết quả.
- Không vai trò nào được mở rộng quyền chỉ vì biết token.
- Phần viện phí chưa có căn cứ vẫn được ghi là chưa xác định.

Các tiêu chí này kiểm chứng sự rõ nghĩa và khả năng truy vết. Chúng không kiểm chứng tính phù hợp chuyên môn y tế hoặc kết quả tài chính thực tế.

## Bài thực hành

Bốn bài dưới đây có thể giải riêng, theo mức phân loại, xử lý ngoại lệ, soạn kết luận giới hạn và thiết kế bộ quy ước. Chỉ dùng dữ kiện giả lập được nêu; không tìm dữ liệu hoặc gửi thông báo thật.

### Bài 1. Xác định đối tượng

Đầu vào là bốn nhu cầu đối chiếu dưới đây. WUC-8 chỉ là token của một kết quả, CYN-5 chỉ là token của một hồ sơ xử lý khoản thu; không có nội dung kết quả hay chứng từ thật. Lập bảng bốn dòng gồm nhu cầu, loại đối tượng và một điều không được tự suy ra:

1. “Cần biết bản ghi hành chính nào đang được dùng làm đầu mối.”
2. “Cần biết cuộc hẹn nào được giữ sau khi xử lý đặt trùng.”
3. “Cần biết lượt nào là ngữ cảnh của WUC-8.”
4. “Cần biết CYN-5 đã có kết luận xử lý khoản thu chưa.”

### Bài 2. Chọn kết luận có căn cứ

Trong ca này, QEL-7 và VON-4 là token hai hồ sơ hành chính; RAK-6 là token một lượt. Tại thời điểm chỉ có nghi vấn trùng QEL-7 và VON-4, chưa có kết luận đối chiếu NAF-2 và quyết định chọn đầu mối ZEM-4, một báo cáo đề xuất xóa VON-4 và nhập tất cả lịch vào RAK-6. Hãy chỉ ra hai sai lệch về nghĩa đối tượng và nêu việc đối chiếu hành chính cần làm thay thế.

Không yêu cầu đưa ra quyết định chăm sóc, xem dữ liệu thật hoặc mô tả cách sửa hệ thống.

### Bài 3. Viết lại thông báo đối chiếu

Viết một thông báo nội bộ giả lập tối đa bốn câu, chỉ gửi cho vai trò có nhiệm vụ tài chính. Dữ kiện: FES-3 đã được xác nhận hủy trong ca giả lập; CYN-5 còn chờ rà soát; chưa có căn cứ phân bổ phần người bệnh, bảo hiểm và cơ sở chịu. Không được viết “đã hoàn tiền” hoặc bổ sung số tiền.

Đây là bài tập soạn thảo, không gửi thông báo cho bất kỳ người nhận thật nào.

### Bài 4. Thiết kế quy ước khi trùng token giữa hai nguồn

Trong ca độc lập này, nguồn giả lập LYT-6 phát hành token hồ sơ hành chính MEP-2; nguồn giả lập NUG-5 cũng dùng token MEP-2 nhưng chưa có kết luận đối chiếu giữa hai nguồn. Tại LYT-6, lịch WEN-8 liên quan hồ sơ MEP-2, lượt JAV-3 được ghi nhận ở giai đoạn dự kiến và có liên hệ WEN-8 đã được đầu mối nghiệp vụ xác nhận. Nhân viên đặt lịch chỉ được xem phần lịch và liên hệ cần cho nhiệm vụ; chưa có dữ kiện phân bổ viện phí.

Yêu cầu đầu ra:

1. Một bảng quy ước sáu điểm: nghĩa đối tượng, nguồn phát hành, phạm vi, căn cứ liên hệ, trạng thái xác nhận và lịch sử thay đổi. Thể hiện riêng hai tham chiếu MEP-2, không kết luận chúng là một người hay hai người.
2. Hai tiêu chí Given–When–Then: một tiêu chí xử lý token trùng giữa nguồn, một tiêu chí giới hạn kết luận từ lượt ở giai đoạn dự kiến.
3. Một câu nêu phần nhân viên đặt lịch được nhận và một câu nêu trạng thái phần viện phí còn thiếu căn cứ. Không thiết kế API, thông điệp hoặc cách can thiệp hệ thống.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi tự làm bài</summary>

**Bài 1:**

| Nhu cầu | Loại đối tượng | Điều không được suy ra và lý do |
|---|---|---|
| 1. Bản ghi hành chính làm đầu mối | Patient theo nghĩa hồ sơ hành chính của bài | Không suy đó là toàn bộ bệnh án vì câu hỏi chỉ xác định bản ghi hành chính được tham chiếu |
| 2. Cuộc hẹn được giữ | Appointment | Không suy dịch vụ đã hoàn tất vì quyết định giữ lịch chỉ xác nhận việc thu xếp cuộc hẹn |
| 3. Lượt làm ngữ cảnh WUC-8 | Encounter | Không coi WUC-8 là lượt, chỉ định hoặc chứng từ thu vì dữ kiện đã xác định đó là token kết quả có liên hệ với lượt |
| 4. Kết luận xử lý khoản thu CYN-5 | Hồ sơ tài chính liên quan | Không thay bằng tình trạng lịch hoặc lượt vì câu hỏi yêu cầu căn cứ xử lý khoản thu riêng |

**Bài 2:** Nghi vấn trùng chưa phải quyết định hợp nhất quản lý hồ sơ. Ngoài ra, lịch và lượt đang bị trộn thành một đối tượng. Cần chuyển việc xác nhận hồ sơ đến đầu mối có thẩm quyền, giữ nguồn, ghi căn cứ; xử lý từng lịch và liên hệ lượt theo quyết định riêng. Không xóa dấu vết để làm báo cáo có vẻ thống nhất.

**Bài 3, một cách viết:** “Trong ca giả lập VEK-2, việc hủy chỉ định FES-3 đã được xác nhận. Hồ sơ CYN-5 còn chờ rà soát, chưa có căn cứ kết luận khoản đã thu được xử lý xong. Phần người bệnh, bảo hiểm và cơ sở chịu hiện chưa xác định. Đề nghị đầu mối được giao cập nhật kết luận đối chiếu khi có căn cứ phê duyệt.”

Thông báo không cần chứa nội dung kết quả, dữ liệu cá nhân hoặc token của các hồ sơ ngoài nhiệm vụ.

**Bài 4:** Một bảng đáp ứng yêu cầu:

| Điểm quy ước | Nội dung đúng với đầu vào |
|---|---|
| Nghĩa đối tượng | MEP-2 tại mỗi nguồn là hồ sơ hành chính; WEN-8 là lịch; JAV-3 là lượt dự kiến |
| Nguồn phát hành | Giữ riêng LYT-6 phát hành MEP-2 và NUG-5 phát hành MEP-2 |
| Phạm vi | WEN-8, JAV-3 và liên hệ đã xác nhận chỉ thuộc nhánh LYT-6; chưa mở rộng sang NUG-5 |
| Căn cứ liên hệ | Đầu vào xác nhận liên hệ trong LYT-6; chưa cho căn cứ đối chiếu hồ sơ giữa hai nguồn |
| Trạng thái xác nhận | Ghi liên hệ nội bộ đã xác nhận; việc đồng nhất MEP-2 giữa hai nguồn còn chưa xác định |
| Lịch sử thay đổi | Hiện chưa cho quyết định hiệu chỉnh; nếu phát sinh, phải ghi liên hệ trước/sau, căn cứ và người xác nhận, không bịa một thay đổi đã xảy ra |

- **Given** hai nguồn cùng dùng MEP-2 và chưa có kết luận đối chiếu, **When** lập bản đồ tham chiếu, **Then** giữ hai tham chiếu theo nguồn, đánh dấu việc đồng nhất chưa xác định. Token chỉ có nghĩa trong phạm vi phát hành nên không đủ chứng minh cùng hay khác người.
- **Given** JAV-3 được ghi nhận ở giai đoạn dự kiến, **When** soạn kết luận về lượt, **Then** không viết tương tác đã diễn ra; chỉ ghi đúng giai đoạn đã cho. Sự tồn tại bản ghi không thay thế bằng chứng về diễn biến thực tế.

Nhân viên đặt lịch nhận phần WEN-8 và liên hệ cần cho nhiệm vụ trong nhánh LYT-6, không nhận thêm nội dung kết quả hoặc bảng viện phí. Phần người bệnh, bảo hiểm và cơ sở chịu đều chưa xác định vì chưa có căn cứ phân bổ, không suy từ người được tham chiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cố định bản phát hành R4 4.0.1 thay vì chỉ ghi “theo FHIR”?
2. Một người có nhiều bản ghi Patient tại nhiều tổ chức có nhất thiết chứng tỏ dữ liệu sai không? Vì sao?
3. Vì sao không nên mặc định một Appointment tương ứng đúng một Encounter?
4. Nhãn “chờ rà soát” trong phiếu đối chiếu có tự trở thành mã trạng thái chuẩn FHIR không?
5. Vì sao người nhận biết token kết quả vẫn phải được xác định phạm vi thông tin được xem?
6. Có thể dùng người được tham chiếu trong Patient để suy ra bên chịu toàn bộ viện phí không? Nêu căn cứ còn thiếu.

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cố định bản phát hành giúp các bên đọc cùng một mốc định nghĩa và ranh giới khái niệm. Nếu chỉ ghi tên chuẩn, người đọc có thể đối chiếu các phiên bản khác nhau rồi tưởng rằng đã thống nhất nghĩa.
2. Không nhất thiết. Mỗi tổ chức có thể duy trì bản ghi riêng; sự xuất hiện nhiều bản ghi không đủ kết luận sai hay tự cho phép hợp nhất quản lý hồ sơ.
3. Appointment nói về thu xếp cuộc hẹn, không quy định quan hệ một-một phổ quát với lượt. R4 nêu một lịch có thể dẫn đến một hoặc nhiều Encounter; nhóm phải ghi rõ quan hệ được xác nhận trong phạm vi nghiệp vụ của mình.
4. Không. Đây là nhãn tác nghiệp của bài để thể hiện mức xác nhận kết luận; không có phép đổi ngầm thành mã chuẩn, và bài không mô tả ánh xạ kỹ thuật.
5. Token giúp nhận diện ngữ cảnh, không cấp quyền. Người nhận chỉ xem phần phù hợp mục đích và nhiệm vụ đã được xác nhận, nếu không sẽ mở rộng quyền chỉ vì có liên hệ dữ liệu.
6. Không. Tham chiếu người nhận dịch vụ không xác định trách nhiệm chi trả; còn cần hồ sơ phân bổ được duyệt cho từng phần người bệnh, bảo hiểm và cơ sở. Khi thiếu căn cứ phải ghi chưa xác định, cũng không đồng nhất phần phải chịu với khoản đã thu.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ mốc HL7 FHIR R4 4.0.1 và chỉ dùng ba khái niệm Patient, Appointment, Encounter ở mức nghĩa nghiệp vụ.
- [ ] Phân biệt hồ sơ hành chính, lịch, lượt, chỉ định, kết quả và hồ sơ tài chính ở từng dòng kết luận.
- [ ] Gắn mỗi token với nguồn phát hành và phạm vi; không đồng nhất hai nguồn chỉ vì token giống nhau.
- [ ] Chỉ ghi QEL-7 làm đầu mối sau khi có cả NAF-2 và ZEM-4; vẫn đọc được nguồn VON-4.
- [ ] Xử lý TMX-2 và UBD-9 mà không tự tạo, xóa hoặc gộp RAK-6.
- [ ] Tách yêu cầu hủy FES-3, xác nhận hủy và kết luận xử lý khoản thu CYN-5.
- [ ] Không ghi CYN-5 đã hoàn tiền hoặc tự thêm số tiền khi chưa có dữ kiện xác nhận.
- [ ] Giữ quan hệ BEX-2 đến KOR-9 của WUC-8 và căn cứ thay đổi; không thêm nội dung chuyên môn.
- [ ] Ghi riêng từng phần viện phí, căn cứ xác nhận và tình trạng chưa xác định; không suy phần còn thiếu hoặc khoản đã thu.
- [ ] Đối chiếu từng người nhận với ma trận quyền và chỉ bàn giao phần cần cho nhiệm vụ.
- [ ] Thử nhánh thiếu ZEM-4 và bản ghi lượt dự kiến; không biến kết luận hành chính thành quyết định cung cấp dịch vụ.
- [ ] Bảo đảm toàn bộ token là giả lập; không có dữ liệu thật, mẫu trao đổi điện tử hoặc hướng dẫn triển khai hệ thống.

## 10. Kết luận

Thống nhất nghĩa trước khi thống nhất mã giúp các bên đối chiếu đúng đối tượng. Hồ sơ hành chính, lịch hẹn và lượt cần được gọi tên rõ; chỉ định, kết quả và hồ sơ tài chính có vòng xử lý riêng. Với mỗi thay đổi trong ca giả lập, yêu cầu quan trọng là giữ nguồn, căn cứ, người chịu trách nhiệm, phạm vi được biết và lịch sử trước sau. Không dùng một liên hệ dữ liệu để suy thay quyết định chuyên môn, quyền truy cập hoặc trách nhiệm chi trả.

## Tài liệu tham khảo

Ba nguồn chính thống dưới đây cùng thuộc **HL7 FHIR R4 4.0.1**. Chỉ tra cứu định nghĩa, Scope and Usage và Boundaries and Relationships liên quan; quy ước xử lý, phân quyền và nhãn tác nghiệp trong ca là giả lập, không phải quy định do các trang này đặt ra.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): Tra cứu nghĩa thông tin hành chính về người nhận dịch vụ và việc mỗi tổ chức có thể duy trì bản ghi Patient riêng; không coi Patient là toàn bộ bệnh án.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra cứu nghĩa thu xếp cuộc hẹn và quan hệ có thể dẫn tới một hoặc nhiều Encounter; không dùng lịch làm bằng chứng dịch vụ đã diễn ra.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): Tra cứu ranh giới lượt với lịch hẹn, bản ghi ở giai đoạn dự kiến và khác biệt cách xác định lượt giữa tổ chức.
