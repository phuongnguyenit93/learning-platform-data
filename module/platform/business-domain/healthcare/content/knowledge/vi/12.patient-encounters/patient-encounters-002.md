# Mã lượt khám độc lập với số lịch hẹn và số hồ sơ người bệnh

> **Trọng tâm bài học:** thiết kế mã lượt nhận diện đúng một sự kiện phục vụ, độc lập với mã lịch và mã hồ sơ nhưng vẫn nối được chỉ định, kết quả và chứng từ. **Nguyên tắc cốt lõi:** giữ định danh lượt ổn định trong miền cấp mã; gộp hồ sơ hoặc sửa liên kết phải có xác minh, phê duyệt và lịch sử, không tự gộp lượt, chuyển quyền xem hay chuyển nghĩa vụ thanh toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sáu loại định danh và chọn đúng mã để liên kết hoạt động trong một lượt.
- Xác định miền cấp mã, sự kiện cấp và điều kiện giữ nguyên mã qua đổi lịch, chuyển bộ phận hoặc kết thúc lượt.
- Thiết kế phản hồi cho tiếp nhận lặp, tiếp nhận đồng thời và tra mã cũ thiếu nguồn mà không tạo hoặc chọn nhầm lượt.
- Mô tả quy trình gộp hồ sơ, sửa liên kết nhầm và kiểm chứng lịch sử gốc/hiện hành mà không đổi mã lượt.
- Kiểm tra quyền tra cứu, phát hành kết quả và quyền xử lý tài chính riêng biệt sau thay đổi liên kết.
- Tính phí ròng, tiền nhận ròng và công nợ từng bên từ chuỗi thu, hủy, hoàn và đối chiếu giả lập.

## 1. Phạm vi của mã lượt khám

Trong vận hành cơ sở y tế, cùng một người có thể đặt nhiều lịch, có nhiều lượt tiếp nhận và được thực hiện nhiều dịch vụ trong từng lượt. Mã lượt khám phải giúp nối đúng các hoạt động của **một lượt**, ngay cả khi lịch bị đổi, hồ sơ người bệnh được hợp nhất hoặc chứng từ được điều chỉnh.

Bài này thuộc phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào quyết định nghiệp vụ về cấp mã, tra cứu, liên kết, kiểm soát quyền và đối chiếu viện phí. Không trình bày lại kỹ thuật BA cơ bản, không hướng dẫn chẩn đoán hay điều trị. Tất cả cơ sở, người bệnh, mã, thời điểm và số tiền dưới đây đều là giả lập; cách phân bổ tiền chỉ là giả định học tập, không phải quy định quyền lợi bảo hiểm.

**Nguyên tắc xuyên suốt:** sửa quan hệ giữa các đối tượng bằng nghiệp vụ được kiểm soát; không đổi mã lượt để che việc liên kết sai, không dùng việc gộp hồ sơ để tự động gộp lượt hoặc gộp tiền.

## 2. Sáu loại định danh cần tách rõ

| Đối tượng | Câu hỏi mà mã trả lời | Ví dụ giả lập | Điều mã đó không chứng minh |
|---|---|---|---|
| Hồ sơ người bệnh | Đang quản lý hồ sơ của người nào trong phạm vi cơ sở? | `HS-G01` | Không cho biết lần đến nào, không chứng minh người cầm mã được truy cập |
| Lịch hẹn | Đã đặt chỗ nào, vào khoảng thời gian nào? | `LH-G01` | Không chứng minh đã tiếp nhận hoặc đã phát sinh dịch vụ |
| Lượt khám | Hoạt động tiếp nhận và phục vụ nào đang được theo dõi như một lượt? | `LK-2601-0001` | Không phải số thứ tự hàng chờ hay số hóa đơn |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu thực hiện dịch vụ nào thuộc ngữ cảnh nào? | `CD-G01` | Không chứng minh dịch vụ đã hoàn thành hay đã trả tiền |
| Kết quả | Bản kết quả nào, với phiên bản và trạng thái phát hành nào? | `KQ-G01`, phiên bản 1 | Không thay thế mã lượt và không phải bằng chứng thu tiền |
| Chứng từ/tài khoản thanh toán | Khoản phải thu, đã thu, hoàn hoặc đối chiếu nào? | `PT-G01`, `HT-G01` | Không quyết định người bệnh có một hay nhiều lượt |

Số thứ tự như `A015` chỉ có nghĩa trong hàng chờ, địa điểm và khoảng hiệu lực đã quy định. Nó có thể lặp lại vào ngày khác, không được dùng làm khóa liên kết xuyên hệ thống.

HL7 FHIR R4 tách thông tin lịch hẹn khỏi Encounter; Encounter có thể tồn tại ở trạng thái dự kiến trước khi hoạt động thực tế diễn ra. Cách xác định ranh giới một Encounter còn phụ thuộc tổ chức. Vì vậy, BA phải chốt sự kiện mở lượt và mức gom nhóm theo cơ sở, thay vì coi một lịch hoặc một lần chuyển quầy đương nhiên là một lượt mới. [Tham khảo Encounter R4](https://hl7.org/fhir/R4/encounter.html).

### 2.1. Quan hệ trong mô hình thực hành

Cơ sở giả lập **Sen** chọn chính sách sau cho luồng ngoại trú của bài:

- Một hồ sơ hiện hành có thể liên quan nhiều lịch và nhiều lượt qua thời gian.
- Một lượt đã xác minh gắn với một hồ sơ người bệnh hiện hành. Nếu chưa đủ thông tin xác minh thì đi theo nhánh định danh tạm được phê duyệt, không gắn tạm sang một hồ sơ bất kỳ.
- Một lịch có thể chưa tạo lượt. Lịch hủy trước tiếp nhận trong luồng này không tạo lượt.
- Một lịch được tiếp nhận thành công chỉ gắn tối đa một lượt ngoại trú đang xét.
- Người đến không có lịch vẫn có thể được mở lượt theo chính sách tiếp nhận của Sen.
- Một lượt có thể có nhiều chỉ định, nhiều kết quả và nhiều giao dịch tài chính.

Đây là ràng buộc cục bộ của bài, không phải quan hệ bắt buộc cho mọi cơ sở. Chẳng hạn FHIR R4 cho phép `Encounter.appointment` có nhiều tham chiếu; tích hợp phải thống nhất cách ánh xạ nếu hệ thống đối tác tổ chức lịch khác Sen. [Tham khảo định nghĩa Encounter.appointment](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.appointment).

```mermaid
flowchart LR
    HS["Hồ sơ người bệnh hiện hành"] --> LH["Lịch hẹn"]
    HS --> LK["Lượt khám"]
    LH -. Có thể là nguồn tiếp nhận .-> LK
    LK --> CD["Chỉ định dịch vụ"]
    CD --> KQ["Kết quả và phiên bản"]
    LK --> CP["Dòng phí và phân bổ bên chịu"]
    CP --> TC["Thu tiền, hoàn tiền, đối chiếu"]
```

Mũi tên là quan hệ nghiệp vụ, không hàm ý các đối tượng dùng chung một số hoặc bị xóa theo nhau.

## 3. Độc lập về mã, có liên kết về nghiệp vụ

### 3.1. Không lấy một mã thay mã khác

Giả sử `HS-G01` có hai lần đến vào hai ngày khác nhau. Nếu lấy số hồ sơ làm mã lượt, chỉ định và phí của hai lần đến sẽ khó tách bạch. Nếu lấy số lịch làm mã lượt, người đến trực tiếp không có lịch sẽ thiếu định danh; việc đổi lịch cũng có thể kéo theo thay mã ở các hệ thống khác.

Cách biểu diễn cần giữ riêng:

```text
Hồ sơ hiện hành: HS-G01
Lịch nguồn:      LH-G01
Lượt:            LK-2601-0001
Chỉ định:        CD-G01
Kết quả:         KQ-G01 / phiên bản 1
Phiếu thu:       PT-G01
```

Mỗi đối tượng tham chiếu đối tượng liên quan bằng quan hệ rõ ràng. Không suy ra mã hồ sơ bằng cách cắt chuỗi mã lượt; không suy ra lịch hẹn từ số cuối mã lượt.

### 3.2. Tách khóa kỹ thuật khỏi mã nghiệp vụ

Một hệ thống có thể dùng khóa nội bộ ổn định để lưu và liên kết dữ liệu, đồng thời cấp mã lượt dễ đọc để in trên phiếu. Không nên bắt người dùng nhập khóa kỹ thuật hoặc giả định khóa đó phải giống số in trên chứng từ.

FHIR R4 cũng phân biệt `Encounter.identifier` là định danh nghiệp vụ với định danh tài nguyên. Ánh xạ từ cơ sở dữ liệu sang FHIR cần được mô tả riêng; tên trường `id` của hai hệ thống không đủ chứng minh chúng cùng nghĩa. [Tham khảo Encounter.identifier](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.identifier).

| Thành phần của Sen | Vai trò | Quy tắc giả lập |
|---|---|---|
| Khóa lượt nội bộ | Liên kết trong hệ thống Sen | Ổn định trong vòng đời đối tượng |
| Mã lượt chính | Tra cứu, in phiếu, giao tiếp vận hành | Cấp một lần sau khi yêu cầu mở lượt hợp lệ |
| Mã lượt hệ thống cũ | Tra ngược dữ liệu đã chuyển đổi | Lưu như mã đối chiếu có nguồn, không ghi đè mã chính |
| Số lịch nguồn | Chứng minh lượt xuất phát từ lịch nào | Có thể không có với người đến trực tiếp |
| Mã hồ sơ lúc mở lượt | Lưu bối cảnh tiếp nhận ban đầu | Có lịch sử nếu hồ sơ được gộp hoặc liên kết được sửa |
| Hồ sơ hiện hành của lượt | Phục vụ vận hành sau khi xác minh | Chỉ đổi qua nghiệp vụ có thẩm quyền và lưu vết |

Một lượt có nhiều mã đối chiếu không đồng nghĩa có nhiều lượt. Ngược lại, hai lượt của cùng người trong cùng ngày cũng không tự động là một lượt trùng.

## 4. Phạm vi phát hành và tính duy nhất

### 4.1. Giá trị mã phải đi cùng miền cấp mã

Chuỗi `000125` có thể được hai cơ sở khác nhau phát hành. Khi liên thông, cần biết nó thuộc miền nào. Bộ nhận diện để giải quyết chính xác phải bao gồm ít nhất **miền cấp mã và giá trị mã**.

Trong kiểu `Identifier` của FHIR R4, `system` biểu diễn miền định danh, `value` có ý nghĩa duy nhất trong miền đó, còn `assigner` biểu diễn bên cấp mã. Quy tắc phân biệt chữ hoa, chữ thường cũng phải được tôn trọng theo miền mã. [Tham khảo Identifier R4](https://hl7.org/fhir/R4/datatypes.html#Identifier).

Sen quy ước các miền minh họa:

| Tên rút gọn trong bài | Miền giả lập | Loại đối tượng |
|---|---|---|
| `NS-HS` | `urn:training:sen:patient-record` | Hồ sơ người bệnh |
| `NS-LH` | `urn:training:sen:appointment` | Lịch hẹn |
| `NS-LK` | `urn:training:sen:encounter` | Lượt khám hiện hành |
| `NS-CU-A` | `urn:training:sen:legacy-a:encounter` | Mã lượt hệ cũ A |
| `NS-CU-B` | `urn:training:sen:legacy-b:encounter` | Mã lượt hệ cũ B |

Các miền này chỉ phục vụ học tập, không phải mã đăng ký chính thức. Sen chọn cấp mã lượt tập trung cho toàn bộ các quầy trong phạm vi cơ sở giả lập. Một cơ sở khác có thể chọn miền riêng cho từng đơn vị, nhưng phải công bố và duy trì quy tắc đó khi tra cứu, in phiếu và gửi dữ liệu.

### 4.2. Những nội dung phải chốt với vận hành

1. **Đơn vị được cấp mã:** cơ sở, chuỗi cơ sở hay từng hệ thống nguồn?
2. **Sự kiện cấp:** tạo trước tiếp nhận hay sau xác nhận đến? Trong bài này là sau xác nhận tiếp nhận hợp lệ.
3. **Chu kỳ đánh số:** có phần năm hoặc ngày không; nếu bộ đếm khởi động lại thì tổ hợp đầy đủ nào giữ được tính duy nhất?
4. **Điểm phát hành:** quầy tiếp đón, kiosk, cổng trực tuyến có dùng chung cơ chế cấp không?
5. **Xử lý gián đoạn:** chặn mở lượt hay dùng mã tạm trong miền riêng? Ai chịu trách nhiệm hòa giải sau đó?
6. **Tra cứu lịch sử:** mã lượt đã hủy hoặc bị xác nhận tạo nhầm có còn tra được không? Sen yêu cầu còn tra được theo quyền, kèm trạng thái rõ ràng.
7. **Cam kết không tái sử dụng:** mã đã phát hành không được cấp cho lượt khác, kể cả lượt cũ bị hủy.

Số liên tục không phải mục tiêu thay cho tính duy nhất và khả năng truy vết. Một số đã được giữ chỗ nhưng giao dịch không hoàn tất có thể để lại khoảng trống theo chính sách; không lấp khoảng trống bằng cách tái dùng mã của lượt đã phát hành.

Không nhúng tên, số điện thoại, số giấy tờ hay kết luận chuyên môn vào mã lượt. Bộ phận vận hành có thể cần nhận diện năm hoặc cơ sở từ mã, nhưng không nên dùng cấu trúc chuỗi làm nguồn dữ liệu duy nhất cho báo cáo.

## 5. Cấp mã khi tiếp nhận: chống tạo hai lượt cho một yêu cầu

Hai nhân viên có thể mở cùng một lịch, hoặc người dùng bấm lại vì chưa thấy phản hồi. Kiểm tra “đã tồn tại chưa” trên màn hình rồi mới tạo là chưa đủ nếu hai quầy thao tác đồng thời.

Luồng đề xuất cho Sen:

```mermaid
flowchart TD
    A["Nhận yêu cầu tiếp nhận"] --> B["Xác minh hồ sơ và quyền thực hiện"]
    B --> C{"Có lịch nguồn?"}
    C -- Có --> D["Kiểm tra lịch và liên kết lượt hiện có"]
    C -- Không --> E["Ghi nguồn đến trực tiếp"]
    D --> F{"Đã có lượt hợp lệ cho yêu cầu này?"}
    F -- Có --> G["Trả lại mã lượt hiện có, không tạo mới"]
    F -- Không --> H["Giữ quyền tiếp nhận và cấp mã trong một giao dịch"]
    E --> H
    H --> I["Lưu lượt, hồ sơ, lịch nguồn và dấu vết"]
    I --> J["Trả mã lượt để sử dụng tại các bộ phận"]
```

**Yêu cầu nghiệp vụ về xử lý lặp:** cùng một yêu cầu tiếp nhận được gửi lại phải trả về cùng kết quả hoặc trạng thái chờ xác minh, không tạo thêm một lượt. Có thể dùng khóa chống lặp cho yêu cầu; nhóm kỹ thuật lựa chọn cơ chế thực hiện. Khóa chống lặp là định danh yêu cầu, không phải mã hồ sơ và cũng không thay thế mã lượt.

Các kết quả cần mô tả rõ:

| Tình huống | Phản hồi nghiệp vụ mong đợi |
|---|---|
| Bấm “tiếp nhận” hai lần cùng một yêu cầu | Một lượt được tạo; lần sau nhận lại mã và trạng thái hiện có |
| Hai quầy tiếp nhận đồng thời cùng lịch | Chỉ một giao dịch mở lượt thành công; quầy còn lại nhận thông báo lịch đã được tiếp nhận |
| Máy trạm mất phản hồi sau khi máy chủ đã lưu | Tra lại bằng khóa yêu cầu hoặc lịch nguồn, không yêu cầu nhập số lượt mới |
| Một người có lịch khác cùng ngày | Cảnh báo đối chiếu bối cảnh; không tự kết luận trùng chỉ từ mã hồ sơ và ngày |
| Có dấu hiệu chọn nhầm hồ sơ | Dừng xác nhận hoặc chuyển xác minh, không dùng mã hồ sơ khác để vượt lỗi |
| Hai yêu cầu khác nhau của người đến trực tiếp có vẻ giống nhau | Đưa về kiểm tra trùng theo nghiệp vụ, vì khóa chống lặp của mỗi yêu cầu có thể khác nhau |

Nếu thực sự có hai lượt được tạo nhầm, phải xử lý đối tượng bị tạo nhầm theo quy trình riêng và kiểm kê chỉ định, kết quả, tiền liên quan. Không đổi mã của lượt thứ hai cho giống lượt thứ nhất, không xóa để làm báo cáo “đẹp”.

## 6. Đổi lịch, chuyển bộ phận và kết thúc lượt

| Sự kiện | Xử lý trong chính sách giả lập Sen | Ảnh hưởng đến mã lượt |
|---|---|---|
| Đổi giờ hẹn trước tiếp nhận | Cập nhật hoặc thay lịch có lịch sử theo quy trình lịch hẹn | Chưa có mã lượt trong luồng này |
| Hủy một lịch đặt trùng trước tiếp nhận | Hủy lịch thừa, ghi lý do và lịch được giữ | Không tạo mã lượt cho lịch đã hủy |
| Người có lịch được tiếp nhận | Liên kết lịch nguồn với lượt được mở | Cấp mã lượt độc lập |
| Người đến trực tiếp | Ghi nhận không có lịch nguồn, xác minh hồ sơ | Vẫn cấp mã lượt |
| Chuyển từ quầy tiếp đón sang bộ phận dịch vụ trong cùng lượt | Thêm hoạt động, vị trí hoặc bàn giao theo quy định | Giữ nguyên mã lượt |
| Kết thúc lượt | Chốt trạng thái vận hành và các việc còn chờ | Giữ nguyên mã; không mặc nhiên coi đã hết công nợ |
| Phát hiện lượt tạo nhầm | Duyệt xử lý tạo nhầm, chặn nghiệp vụ không phù hợp và giữ lịch sử | Mã cũ vẫn tồn tại, không tái sử dụng |
| Người quay lại trong một sự kiện phục vụ mới | Áp dụng tiêu chí mở lượt mới đã thống nhất | Cấp mã mới nếu thực sự là lượt mới |

Việc chuyển bộ phận nào vẫn trong lượt cũ, sự kiện nào tạo lượt mới phải được chốt theo mô hình cơ sở. Không tạo quy tắc “cùng ngày là cùng lượt” hay “khác quầy là khác lượt” chỉ để đơn giản hóa cấp số.

Trạng thái lượt, trạng thái dịch vụ và trạng thái tài chính cần tách riêng. Lượt kết thúc vẫn có thể chờ đối chiếu bên thanh toán; hủy một dịch vụ cũng không tự động hủy toàn bộ lượt.

## 7. Gộp hồ sơ trùng: giữ nguyên định danh lượt

Hai hồ sơ trùng cùng một người là vấn đề định danh người bệnh. Hai lượt trùng là vấn đề ghi nhận sự kiện phục vụ. Hai khoản thu trùng là vấn đề tài chính. Ba vấn đề có thể cùng xuất hiện nhưng không thể giải quyết bằng một thao tác “gộp tất cả”.

FHIR R4 có cơ chế liên kết hồ sơ trùng bằng `Patient.link`, trong đó `replaced-by` chỉ tới hồ sơ nên được dùng thay thế. Cơ chế biểu diễn này không quyết định thay cơ sở ai được phép duyệt gộp hoặc cách chuyển chứng từ. [Tham khảo liên kết Patient R4](https://hl7.org/fhir/R4/patient.html#links).

Ví dụ trước gộp:

```text
HS-G01: hồ sơ hiện hành được chọn sau xác minh
HS-G02: hồ sơ trùng được xác nhận thuộc cùng người
LK-2601-0001 -> HS-G02
LK-2601-0008 -> HS-G01
```

Sau khi người có thẩm quyền duyệt gộp `HS-G02` về `HS-G01`:

- `LK-2601-0001` và `LK-2601-0008` **vẫn là hai lượt với hai mã ban đầu**.
- Màn hình hiện hành có thể hiển thị cả hai dưới `HS-G01` theo chính sách truy cập.
- Phải biết lượt `LK-2601-0001` từng được tiếp nhận bằng `HS-G02` và được quy chiếu sang hồ sơ hiện hành do quyết định gộp nào.
- Mã hồ sơ cũ được giữ như thông tin truy ngược có trạng thái; không dùng làm hồ sơ mới cho người khác.
- Không tự gộp lịch, chỉ định, kết quả, hóa đơn hoặc số dư chỉ vì chúng nay cùng quy về một hồ sơ.

Có hai cách tổ chức quan hệ thường cần lựa chọn trong thiết kế: giữ tham chiếu gốc và giải quyết qua bản đồ hồ sơ thay thế, hoặc cập nhật tham chiếu hiện hành bằng một nghiệp vụ chuyển có lưu vết. Dù chọn cách nào, người kiểm tra phải tái dựng được quan hệ gốc, quan hệ hiện hành, quyết định duyệt và danh sách đối tượng bị ảnh hưởng. Không được cập nhật âm thầm rồi mất khả năng giải thích lịch sử.

Các khoản đã thu hoặc hồ sơ đang gửi đối tác phải được rà soát riêng. Gộp hồ sơ không cho phép tự động chuyển quyền xem của người đại diện, thay người trả tiền, thay hợp đồng hoặc gửi lại yêu cầu thanh toán như thể phát sinh lượt mới.

## 8. Sửa liên kết nhầm khác với gộp hồ sơ

Nếu `LK-2601-0002` bị gắn nhầm vào hồ sơ của một người khác, không được gộp hai hồ sơ để làm lượt “đúng chỗ”. Cần nghiệp vụ **sửa liên kết lượt với hồ sơ**, có bằng chứng và phê duyệt theo mức ảnh hưởng.

Luồng kiểm soát đề xuất:

1. Nhân viên phát hiện sai liên kết, ghi mã lượt và nguồn phát hiện, không sao chép thông tin của người không liên quan vào ghi chú tự do.
2. Tạm dừng các hành động có nguy cơ phát hành nhầm hoặc thu nhầm trên lượt đang nghi vấn, theo phạm vi được vận hành phê duyệt.
3. Người phụ trách định danh xác minh hồ sơ đúng và phân biệt lỗi chọn nhầm với hồ sơ trùng thật sự.
4. Lập danh sách chỉ định, kết quả, chứng từ và thông điệp đã gửi liên quan. Không mặc định mọi đối tượng phụ đều chuyển theo lượt.
5. Người có thẩm quyền duyệt phương án; bộ phận có trách nhiệm xử lý từng nhóm đối tượng.
6. Thực hiện thay đổi có phiên bản hoặc dấu vết trước/sau; giữ nguyên mã lượt.
7. Kiểm tra lại truy cập của hồ sơ cũ và hồ sơ mới, trạng thái công việc, số dư, hàng đợi tích hợp.
8. Nếu đã phát hành dữ liệu sai đối tượng, mở sự cố và thực hiện quy trình thu hồi/đính chính được duyệt; đổi một liên kết trong hệ thống nguồn không đồng nghĩa dữ liệu bên nhận đã được sửa.

Bản ghi kiểm toán tối thiểu của một lần sửa cần có:

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Đối tượng | Khóa và mã lượt, miền mã; các đối tượng bị ảnh hưởng |
| Trước/sau | Hồ sơ đã liên kết, hồ sơ được xác minh lại, phiên bản quan hệ |
| Quyết định | Lý do có cấu trúc, tham chiếu bằng chứng, số yêu cầu, người duyệt |
| Thực hiện | Người thao tác, thời điểm, đơn vị, kết quả thành công hoặc lỗi |
| Hệ thống liên quan | Thông điệp cần đính chính, bên nhận, trạng thái xác nhận |
| Tài chính | Chứng từ cần điều chỉnh và số phê duyệt riêng nếu có |

Không mở quyền sửa trực tiếp mã hồ sơ trên màn hình thu ngân như một lối tắt. Người phát hiện, người xác minh và người duyệt có thể khác nhau; quyền cụ thể tùy tổ chức nhưng phải có phân tách trách nhiệm phù hợp.

## 9. Tra cứu đúng lượt và kiểm soát quyền

### 9.1. Tra cứu không chỉ có ô nhập số

Một yêu cầu tra cứu cần xác định loại mã đang nhập, miền cấp mã và phạm vi đơn vị. Nếu người dùng nhập mã không đủ ngữ cảnh, hệ thống không được tự chọn bản ghi đầu tiên.

Kết quả sau xác thực và kiểm tra quyền nên cho người dùng xác nhận ít nhất:

- Mã lượt chính, cơ sở và thời điểm mở lượt.
- Hồ sơ người bệnh hiển thị ở mức tối thiểu cần cho vai trò.
- Lịch nguồn nếu có; trạng thái lượt và cảnh báo liên kết cần xác minh.
- Cảnh báo mã cũ hoặc hồ sơ đã thay thế, nếu tra từ dữ liệu lịch sử.

Quét mã chỉ là cách nhập định danh. **Biết mã lượt hoặc có ảnh phiếu không tự tạo quyền xem, tải, sửa hay hoàn tiền.** Với kênh chưa xác thực, thông báo không tìm thấy/không có quyền cần được thiết kế để không tiết lộ sự tồn tại của lượt người khác.

FHIR không tự cung cấp toàn bộ cơ chế bảo mật cho một hệ thống triển khai; xác thực, quyết định cấp quyền và ghi nhật ký cần được tổ chức bổ sung. Vì thế, sử dụng định danh theo FHIR không thay thế việc thiết kế quyền theo vai trò và ngữ cảnh. [Tham khảo FHIR Security R4](https://hl7.org/fhir/R4/security.html).

### 9.2. Ma trận quyền minh họa

| Vai trò | Cần xem hoặc làm | Không được mặc định cho phép |
|---|---|---|
| Tiếp đón | Tra lượt và lịch phục vụ tiếp nhận; xem thông tin xác minh tối thiểu | Đổi chủ thể của lượt đã phát sinh chứng từ, xem mọi kết quả |
| Bộ phận thực hiện dịch vụ | Xem lượt và chỉ định thuộc phạm vi được giao | Xem toàn bộ tài chính hoặc lượt không được phân công |
| Thu ngân | Xem dòng phí, bên chịu, khoản đã thu và điều kiện hoàn | Tự gộp hồ sơ, sửa kết quả, thay bên chịu không có phê duyệt |
| Phụ trách định danh | Xác minh trùng/nhầm, lập đề nghị gộp hoặc sửa liên kết | Tự coi khoản thu là được phép chuyển sang người khác |
| Người duyệt được phân quyền | Duyệt nghiệp vụ thuộc phạm vi trách nhiệm | Duyệt ngoài cơ sở hoặc ngoài hạn mức được giao |
| Tài khoản tích hợp | Đọc/ghi đúng loại đối tượng và đơn vị đã cấp quyền | Dùng mã hợp lệ để vượt phạm vi được cấp |
| Người bệnh/người đại diện | Xem phần đã phát hành và được phép tiếp cận | Xem nội dung chỉ vì biết số hồ sơ hoặc mã lượt |

Sau gộp hoặc sửa liên kết phải kiểm tra lại quyền theo hồ sơ hiện hành, quan hệ đại diện, mục đích sử dụng và chính sách phát hành. Không tự kế thừa mọi quyền của hồ sơ cũ sang hồ sơ được giữ.

## 10. Mã lượt là trục đối chiếu, không phải sổ tiền

Một lượt gom được các hoạt động để đối chiếu, nhưng mỗi dòng phí vẫn cần xác định dịch vụ, trạng thái, bên chịu, căn cứ phân bổ và chứng từ liên quan. Không thể suy ra “đã thanh toán” chỉ từ việc tìm được phiếu thu cùng mã lượt.

### 10.1. Những quan hệ tài chính phải giữ

- Dòng phí tham chiếu lượt và yêu cầu dịch vụ thích hợp.
- Phân bổ trách nhiệm cho từng bên ở cấp đủ chi tiết để giải thích, có trạng thái dự kiến hoặc đã xác nhận.
- Phiếu thu gắn với khoản được phân bổ thực tế; tiền đặt trước chưa phân bổ phải được hiển thị riêng.
- Hủy dịch vụ tham chiếu dòng phí gốc; điều chỉnh và hoàn tiền có mã chứng từ riêng.
- Đối chiếu bảo hiểm hoặc bên bảo lãnh giữ thông tin đã xác nhận, đã nhận và còn phải thu riêng nhau.

### 10.2. Số liệu giả lập cho một lượt

`LK-2601-0001` có ba dòng phí bằng VND. Giả định bài tập đã xác nhận trách nhiệm thanh toán như sau, không có thuế, giảm giá hoặc khoản khác:

| Dòng phí | Thành tiền | Người bệnh chịu | Bên bảo hiểm giả lập chịu |
|---|---:|---:|---:|
| `CP-G01` | 600.000 | 200.000 | 400.000 |
| `CP-G02` | 400.000 | 100.000 | 300.000 |
| `CP-G03` | 200.000 | 200.000 | 0 |
| **Ban đầu** | **1.200.000** | **500.000** | **700.000** |

Người bệnh đã nộp 500.000 theo `PT-G01`. Sau đó, `CP-G03` bị hủy hợp lệ trước thực hiện và được duyệt điều chỉnh đủ 200.000; giả định không có phí hủy. Thu ngân hoàn 200.000 theo `HT-G01`, tham chiếu dòng phí và khoản thu ban đầu.

```text
Phí ròng sau hủy       = 1.200.000 - 200.000 = 1.000.000
Người bệnh còn chịu    =   500.000 - 200.000 =   300.000
Bảo hiểm chịu          =                       700.000
Tiền người bệnh ròng   =   500.000 - 200.000 =   300.000
Bảo hiểm đã trả        =                       420.000
Bảo hiểm còn phải thu  =   700.000 - 420.000 =   280.000
Tổng tiền đã nhận ròng =   300.000 + 420.000 =   720.000
Đối chiếu              =   720.000 + 280.000 = 1.000.000
```

Mã lượt không đổi trong toàn bộ chuỗi. Phiếu thu gốc, điều chỉnh hủy và phiếu hoàn vẫn tồn tại. Không sửa phiếu thu gốc từ 500.000 thành 300.000 để làm mất dấu tiền đã vào rồi ra. Kết thúc lượt cũng không xóa khoản phải thu 280.000.

Nếu hồ sơ của lượt được gộp sau đó, các số tiền không tự thay đổi. Nếu liên kết lượt được phát hiện sai người, phải ngăn chuyển tự động khoản nợ hoặc khoản hoàn sang hồ sơ mới trước khi tài chính xác minh và duyệt.

## 11. Chỉ định và kết quả: giữ ngữ cảnh cùng dòng phiên bản

Một lượt có thể có nhiều chỉ định; mỗi chỉ định có thể có kết quả và các phiên bản theo mô hình của hệ thống. Mã lượt chỉ giúp tìm đúng ngữ cảnh phục vụ, không thay mã chỉ định và không thay định danh bản kết quả.

Ví dụ vận hành:

```text
LK-2601-0001
  └─ CD-G01
      └─ KQ-G01 / phiên bản 1 / đã phát hành
          └─ KQ-G01 / phiên bản 2 / đính chính, thay thế bản 1
```

Ví dụ chỉ nói về quản lý tài liệu, không có nội dung chuyên môn của kết quả. Khi đính chính một kết quả đã phát hành, quy trình phải lưu người thực hiện, người duyệt nếu cần, lý do, thời điểm và quan hệ thay thế phiên bản. Không tạo lượt mới để đưa bản sửa vào, không đổi mã lượt để giấu bản trước.

Cổng tra cứu hiển thị bản nào phải theo chính sách phát hành và quyền xem. Nhân viên kiểm tra có thẩm quyền phải truy được chuỗi phiên bản; đối tượng nhận bản cũ có thể cần được thông báo hoặc đính chính theo quy trình của cơ sở. Nếu sửa liên kết lượt, cần xác minh riêng kết quả đó thực sự thuộc hồ sơ nào, thay vì chuyển toàn bộ tệp đính kèm theo một lần sửa trường hồ sơ.

## 12. Tiếp nhận mã legacy và dữ liệu ngoại tuyến

### 12.1. Mã hệ thống cũ không đủ nếu thiếu nguồn

Giả sử dữ liệu chuyển đổi có hai dòng:

| Nguồn | Mã cũ | Mã lượt chính sau chuyển đổi | Kết luận |
|---|---|---|---|
| Hệ cũ A, miền `NS-CU-A` | `000125` | `LK-2601-0101` | Một lượt của nguồn A |
| Hệ cũ B, miền `NS-CU-B` | `000125` | `LK-2601-0102` | Một lượt khác của nguồn B |

Tra cứu chỉ bằng `000125` không đủ để tự mở một trong hai lượt. Cần nguồn được chọn rõ hoặc danh sách lựa chọn có thông tin được phép hiển thị. Không lấy sự giống nhau của mã cũ để gộp lượt.

Bảng quy chiếu cần giữ nguồn, miền mã, giá trị gốc, mã chính, trạng thái ánh xạ, ngày chuyển đổi và người/đợt phê duyệt. Nếu cùng một cặp miền và mã cũ lại trỏ hai lượt, phải đưa vào hàng đợi xung đột; không âm thầm giữ bản ghi được nhập sau cùng.

### 12.2. Chuẩn hóa không được phá nghĩa của mã

- Giữ số 0 đầu chuỗi; mã `000125` là chuỗi định danh, không phải số để tính toán.
- Chỉ bỏ dấu phân cách hoặc đổi hoa/thường nếu miền mã có quy tắc công bố. Lưu giá trị nguồn để đối soát.
- Mã tạm ngoại tuyến phải nằm trong phạm vi bảo đảm không va chạm và có trạng thái nhận biết được.
- Khi cấp mã chính sau hòa giải, giữ liên kết mã tạm tới đúng lượt và lưu vết; không biến một yêu cầu nhận lại từ máy trạm thành lượt thứ hai.
- Tệp/chứng từ cũ đang mang mã cũ vẫn cần đường tra ngược đúng và kiểm tra quyền như mã mới.

Mã đối chiếu là thông tin nhận diện, không phải bằng chứng hai lượt cùng người, cùng dịch vụ hoặc cùng nghĩa vụ thanh toán. Các kết luận đó cần dữ liệu và xác minh riêng.

## 13. Sản phẩm mẫu: từ lịch đặt trùng đến đối chiếu

### 13.1. Dữ kiện

Cơ sở Sen có hai hồ sơ `HS-G01`, `HS-G02` được tạo từ hai kênh, đang chờ kiểm tra có trùng hay không. Một người giả lập đặt hai lịch cùng mục đích và khung giờ: `LH-G01`, `LH-G02`. Nhân viên đã xác minh trực tiếp để sử dụng `HS-G02` cho tiếp nhận, nhưng chưa có quyết định gộp hồ sơ.

Các mã lịch, hồ sơ, lượt đều thuộc miền tương ứng ở mục 4. Các giao dịch tài chính chỉ là bộ số liệu mục 10, không cộng với lượt khác. Chính sách Sen trong bài yêu cầu xác nhận hủy lịch thừa trước khi hoàn tất tiếp nhận lịch được giữ.

### 13.2. Dòng xử lý mong đợi

1. Nhân viên xác nhận hai lịch là đặt trùng cho cùng lần đến. Giữ `LH-G01`, hủy `LH-G02` có lý do; lịch hủy không sinh lượt.
2. Hai quầy cùng gửi tiếp nhận `LH-G01`. Hệ thống chỉ tạo `LK-2601-0001`, liên kết `HS-G02` và `LH-G01`; quầy gửi sau nhận lại lượt đã có.
3. Bộ phận dịch vụ dùng `LK-2601-0001` để đối chiếu chỉ định `CD-G01` và kết quả `KQ-G01`. Các dòng phí dùng bộ số mục 10.
4. Thu 500.000, hủy dòng `CP-G03` có phê duyệt và hoàn 200.000. Mã lượt, phiếu thu gốc và lý do hoàn đều còn truy được.
5. Người có thẩm quyền xác minh `HS-G02` trùng `HS-G01` và duyệt gộp. Lượt hiển thị dưới hồ sơ hiện hành `HS-G01`, giữ lịch sử tiếp nhận ban đầu bằng `HS-G02`; **mã lượt không đổi**.
6. Kết quả được đính chính từ phiên bản 1 sang phiên bản 2 theo quy trình. Giữ `CD-G01`, mã lượt và chuỗi phiên bản; kiểm soát bản được phát hành cho từng bên.
7. Nhận 420.000 từ bảo hiểm giả lập và ghi còn phải thu 280.000. Trạng thái kết thúc lượt không thay việc đối chiếu công nợ.

### 13.3. Những nhánh không được tự động hóa sai

- Nếu chưa xác minh hai hồ sơ cùng người, không gộp chỉ vì hai lịch giống nhau hoặc tên gần giống nhau.
- Nếu cả hai lịch đều đã được tiếp nhận, không xóa một lượt ngay. Phải kiểm kê dữ liệu và tiền của cả hai trước khi duyệt xử lý lượt tạo nhầm.
- Nếu một kết quả không chắc thuộc đúng lượt, ngăn phát hành theo quy trình và xác minh; không đổi mã để chuyển nhanh.
- Nếu khoản đã thu chưa xác định được phân bổ, hiển thị chờ đối chiếu, không tự kết luận đã hết nợ.
- Nếu hệ thống nhận dữ liệu chưa xác nhận đã cập nhật quan hệ hồ sơ, hiển thị trạng thái chờ hòa giải, không báo “đã đồng bộ toàn bộ”.

### 13.4. Bằng chứng nghiệm thu nghiệp vụ

Người nghiệm thu cần truy được một chuỗi thống nhất: hai lịch ban đầu → lịch bị hủy và lịch giữ → một lượt tiếp nhận → hồ sơ gốc và quyết định gộp → chỉ định và các bản kết quả → thu, điều chỉnh, hoàn và khoản bảo hiểm còn phải thu. Chuỗi này phải dựng được từ dữ liệu và nhật ký, không chỉ từ lời giải thích của người vận hành.

**Bộ đầu ra sau khi xử lý xong kịch bản:** các mã quyết định `GN-G01`, `DC-G01` và `TC-BH-G01` dưới đây là tham chiếu giả lập bổ sung, lần lượt cho gộp hồ sơ, điều chỉnh phí và nhận tiền bảo hiểm; không phải lượt mới.

| Hạng mục kiểm chứng | Trạng thái/quan hệ đầu ra phải truy được |
|---|---|
| Lịch | `LH-G01` đã tiếp nhận; `LH-G02` hủy do đặt trùng, tham chiếu lịch giữ và người xác nhận; không có lượt từ lịch hủy |
| Định danh lượt | Một lượt `LK-2601-0001` trong `NS-LK`; cả hai quầy nhận lại đúng lượt này |
| Quan hệ hồ sơ | Mở lượt bằng `HS-G02`; hồ sơ hiện hành `HS-G01`; quyết định `GN-G01` chứa bằng chứng cùng người, người duyệt, thời điểm và quan hệ trước/sau |
| Hoạt động dịch vụ | `CD-G01` vẫn tham chiếu cùng lượt; không suy ra mọi dòng phí trong lượt đều thuộc một chỉ định |
| Kết quả | `KQ-G01` có bản 1 đã phát hành và bản 2 đính chính thay bản 1, lý do và người thực hiện/duyệt theo quy trình; không ghi đè bản cũ |
| Hủy và hoàn | `CP-G03` hủy hợp lệ; `DC-G01` điều chỉnh giảm 200.000; `PT-G01` vẫn ghi thu 500.000; `HT-G01` hoàn 200.000, nối tới dòng phí và khoản thu gốc |
| Bên chịu và số dư | Người bệnh chịu ròng 300.000, đã trả ròng 300.000, còn nợ 0; bảo hiểm chịu 700.000, đã nhận 420.000 qua `TC-BH-G01`, còn phải thu 280.000 |
| Tổng đối chiếu | Phí ròng 1.000.000 = tiền nhận ròng 720.000 + phải thu 280.000; kết thúc lượt không xóa số phải thu |
| Quyền và tích hợp | Quyền xem/tải theo vai trò, đại diện và trạng thái phát hành được đánh giá lại; thông điệp cập nhật quan hệ có trạng thái gửi/nhận xác nhận riêng |

### 13.5. Bộ tiêu chí chấp nhận bàn giao

| Mã | Given: điều kiện | When: sự kiện | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | `LH-G01` hợp lệ, lịch thừa đã hủy, người dùng được phép tiếp nhận | Hai quầy gửi tiếp nhận đồng thời | Chỉ một lượt trong `NS-LK` được tạo; cả hai phản hồi cùng mã; còn nhật ký hai yêu cầu |
| AC-02 | Máy chủ đã lưu `LK-2601-0001` nhưng quầy chưa nhận phản hồi | Quầy gửi lại cùng yêu cầu | Trả lại lượt đã lưu hoặc trạng thái đang xử lý; không cấp mã khác cho yêu cầu đó |
| AC-03 | Hai hồ sơ đã xác minh cùng người và `GN-G01` được duyệt | Áp dụng gộp hồ sơ | Mã lượt giữ nguyên; tra được hồ sơ gốc, hồ sơ hiện hành và quyết định; không tự gộp chỉ định hay tiền |
| AC-04 | `PT-G01` đã thu 500.000, hủy `CP-G03` được duyệt | Ghi `DC-G01` và hoàn `HT-G01` | Lưu cả ba chứng từ, tiền người bệnh ròng 300.000; không sửa giá trị phiếu thu gốc |
| AC-05 | `KQ-G01` bản 1 đã phát hành, bản 2 được duyệt theo quy trình | Phát hành bản đính chính | Giữ chuỗi thay thế và cùng ngữ cảnh lượt; người không có quyền vẫn bị từ chối dù biết mã |
| AC-06 | Bảo hiểm được xác nhận chịu 700.000, chưa nhận tiền | Ghi nhận thanh toán 420.000 | Còn phải thu 280.000; tổng tiền nhận ròng 720.000; không coi kết thúc lượt là hết nợ |
| AC-07 | Chưa đủ bằng chứng `HS-G01` và `HS-G02` là cùng người | Nhân viên đề nghị gộp từ lịch giống nhau | Yêu cầu ở trạng thái chờ xác minh, chưa đổi liên kết hoặc quyền; có người phụ trách xử lý |
| AC-08 | Hệ thống nhận chưa xác nhận cập nhật quan hệ hồ sơ | Hệ nguồn đã hoàn tất gộp | Hiển thị tích hợp còn chờ hòa giải; không báo toàn chuỗi đã đồng bộ hoặc tự gửi lại như lượt mới |

### 13.6. Vì sao chọn thiết kế này?

1. **Miền mã tách khỏi giá trị mã:** nhận diện lượt không phụ thuộc các chuỗi trông giống nhau ở nguồn khác. Tra cứu liên thông phải dùng cặp miền/giá trị và không suy đoán từ số cuối mã.
2. **Định danh ổn định, quan hệ có lịch sử:** gộp hồ sơ thay cách quy chiếu tới người bệnh, không thay sự kiện phục vụ đã ghi nhận. Nhờ vậy chứng từ cũ và đối tác vẫn đối chiếu đúng mà người kiểm tra biết được điều gì đã thay đổi.
3. **Chống lặp tại sự kiện tiếp nhận:** hai lần gửi không trở thành hai khoản công việc và hai nhóm phí. Luồng người đến trực tiếp vẫn cần kiểm tra trùng riêng vì hai yêu cầu khác nhau có thể không dùng chung khóa chống lặp.
4. **Tách bốn trục trạng thái:** vận hành lượt, phát hành kết quả, tài chính và tích hợp có bằng chứng hoàn tất khác nhau. Tách chúng giúp tránh kết luận sai như “đã gộp là mọi nơi đã cập nhật” hoặc “đã kết thúc là đã hết nợ”.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả vận hành | Cách sửa đặc tả |
|---|---|---|
| Dùng mã hồ sơ làm mã lượt | Phí và dịch vụ nhiều lần đến bị lẫn | Cấp định danh lượt riêng, quan hệ tới hồ sơ rõ ràng |
| Dùng mã lịch làm mã lượt | Luồng đến trực tiếp bị ép tạo lịch giả; đổi lịch gây đứt tham chiếu | Lịch là nguồn tùy chọn, lượt có vòng đời và mã riêng |
| Cùng người, cùng ngày thì gộp lượt | Mất phân biệt sự kiện phục vụ độc lập | Chốt tiêu chí mở lượt và quy trình xử lý trùng có xác minh |
| Gộp hồ sơ đồng thời đổi mã lượt | Chứng từ và hệ thống nhận không còn tra đúng | Giữ mã lượt, quản lý quan hệ hồ sơ có lịch sử |
| Sửa trực tiếp hồ sơ trên lượt đã có thu tiền | Sai người chịu và khó giải thích đối soát | Nghiệp vụ sửa liên kết có kiểm kê, phê duyệt và kiểm tra lại |
| Có mã lượt thì tải được mọi kết quả | Lộ thông tin người khác | Xác thực, kiểm tra quyền, phạm vi và trạng thái phát hành |
| Chỉ lưu số legacy không lưu nguồn | Va chạm mã khi hợp nhất hệ thống | Lưu miền mã, nguồn và bảng quy chiếu có xử lý xung đột |
| Hủy dịch vụ bằng cách xóa dòng phí và phiếu thu | Mất dấu khoản thu và hoàn | Giữ bản gốc, lập điều chỉnh và hoàn có tham chiếu |
| Coi kết thúc lượt là thanh toán xong | Bỏ sót công nợ bên thứ ba | Tách trạng thái vận hành khỏi trạng thái tài chính |

## Bài thực hành

Các bài độc lập, xếp từ nhận diện mã đến kiểm chứng ngoại lệ và thiết kế tổng hợp. Không cộng số liệu giữa các bài.

### Bài 1. Phân biệt định danh

Một phiếu tiếp nhận ghi: hồ sơ `HS-T01`, lịch `LH-T10`, hàng chờ `B027`, lượt `LK-T20`, phiếu thu `PT-T30`. Người bệnh đổi quầy phục vụ nhưng vẫn ở trong cùng lượt theo chính sách cơ sở.

Hãy xác định mã nào giữ nguyên để nối chỉ định với lượt; mã nào không phù hợp làm khóa đối chiếu dài hạn; có cần cấp lượt mới chỉ vì đổi quầy không. Giải thích ngắn theo đúng loại đối tượng.

### Bài 2. Gộp hồ sơ mà không gộp lượt

`LK-T21` gắn `HS-T01`; `LK-T22` gắn `HS-T02`. Hai hồ sơ được người có thẩm quyền xác nhận là của cùng người và duyệt giữ `HS-T01`. Mỗi lượt có một phiếu thu riêng.

Hãy mô tả trạng thái sau gộp, bốn loại bằng chứng phải giữ và quyết định nào không được tự suy ra về hai phiếu thu.

### Bài 3. Tra cứu mã cũ

Nguồn A và nguồn B đều có mã lượt cũ `000077`, ánh xạ tới hai lượt chính khác nhau. Một nhân viên chỉ nhập `000077` mà không chọn nguồn.

Thiết kế phản hồi an toàn cho tra cứu này; nêu dữ liệu cần bổ sung và cách xử lý nếu cùng một nguồn lại có hai ánh xạ cho đúng mã đó.

### Bài 4. Kiểm tra số tiền

Dùng đúng bộ số liệu mục 10, không có giao dịch nào khác. Sau hoàn tiền 200.000 nhưng **trước khi** bảo hiểm trả 420.000, hãy tính phí ròng, tiền đã nhận ròng, trách nhiệm người bệnh còn chưa trả và bảo hiểm còn phải thu. Sau đó nêu điều gì thay đổi khi nhận 420.000. Mã lượt và phiếu thu gốc có đổi không?

### Bài 5. Thiết kế sửa liên kết đã có giao dịch

Lượt giả lập `LK-T90` đang gắn `HS-T99`, nhưng kiểm tra có bằng chứng cho thấy lượt thuộc `HS-T98`, là **người khác**, không phải hồ sơ trùng. Lượt có kết quả tài liệu `KQ-T90` bản 1 đã phát hành tới cổng tra cứu và phiếu `PT-T90` thu 160.000 VND, ban đầu phân bổ toàn bộ cho `HS-T99`. Đối tác nhận dữ liệu chưa gửi xác nhận sửa; chưa có quyết định điều chỉnh hoặc hoàn tiền nào.

Hãy viết ít nhất năm tiêu chí chấp nhận cho quy trình sửa: ngăn phát hành sai, phê duyệt đổi liên kết, bảo toàn mã và lịch sử, đánh giá lại quyền, xác minh tài chính và theo dõi xác nhận bên nhận. Nêu trạng thái của khoản 160.000 khi chưa có quyết định tài chính; không giả định việc sửa hồ sơ đã đủ căn cứ chuyển khoản thu sang người khác.

<details>
<summary>Gợi ý tự đối chiếu các bài thực hành</summary>

1. `LK-T20` tiếp tục là mã để nối ngữ cảnh lượt. `B027` chỉ là số hàng chờ trong phạm vi đã định, không làm khóa xuyên thời gian. Đổi quầy trong cùng lượt không tạo mã lượt mới. Các mã hồ sơ, lịch và phiếu thu vẫn mang nghĩa riêng.
2. Giữ `LK-T21`, `LK-T22` và cả hai phiếu thu. Bằng chứng gồm quan hệ hồ sơ gốc/hiện hành, quyết định xác minh và duyệt gộp, lịch sử các quan hệ lượt bị ảnh hưởng, đối chiếu giao dịch/tích hợp liên quan. Không tự suy ra hai lượt trùng, hai phiếu thu trùng hoặc được phép cộng gộp thành một khoản thu mới.
3. Không tự chọn nguồn hoặc bản ghi đầu tiên. Yêu cầu xác định nguồn/miền; chỉ hiển thị các lựa chọn và thông tin bổ sung trong quyền của nhân viên. Hai ánh xạ cho cùng cặp nguồn và mã là xung đột cần xác minh, không phải hai lựa chọn hợp lệ để tự chọn ngẫu nhiên.
4. Trước khoản bảo hiểm trả: phí ròng 1.000.000; tiền nhận ròng 300.000; người bệnh còn phải trả 0 vì đã chịu ròng 300.000; bảo hiểm còn phải thu 700.000. Sau khi bảo hiểm trả 420.000: tiền nhận ròng thành 720.000 và bảo hiểm còn phải thu 280.000. Phí ròng, trách nhiệm người bệnh, mã lượt và phiếu thu gốc không đổi; ghi thêm giao dịch nhận của bảo hiểm.
5. Bộ tiêu chí có thể gồm: (a) khi phát hiện sai người thì chặn phát hành tiếp theo trong phạm vi được duyệt và mở xử lý sự cố bản đã gửi; (b) chỉ sửa liên kết sau xác minh, kiểm kê đối tượng phụ và phê duyệt, không gộp `HS-T99` vào `HS-T98`; (c) giữ `LK-T90`, hồ sơ trước/sau, người thực hiện, lý do, người duyệt và thời điểm; (d) thu hồi quyền không còn căn cứ, đánh giá quyền của hồ sơ đúng trước khi mở xem, không chuyển nguyên quyền đại diện; (e) giữ `PT-T90` thu 160.000, đánh dấu phân bổ đang tranh chấp/chờ xác minh tài chính, không tự chuyển người chịu hoặc hoàn; (f) ghi bên nhận, thông điệp đính chính và trạng thái chờ xác nhận, chỉ đóng phần hòa giải khi có bằng chứng xử lý. Chưa có quyết định tài chính nên tiền đã vào vẫn phải được đối chiếu, không được báo đã hoàn hoặc đã thanh toán cho `HS-T98`. Các tiêu chí này tách sửa quan hệ khỏi quyền và nghĩa vụ tiền, tránh biến lỗi định danh thành chuyển tiền không có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `Encounter.identifier` không mặc định đồng nghĩa khóa nội bộ hoặc `id` tài nguyên của hệ thống tích hợp?
2. Một lượt có thể tồn tại mà không có lịch hẹn trong chính sách Sen không? Điều đó cho thấy gì về việc dùng số lịch làm mã lượt?
3. Hai lượt cùng hồ sơ và cùng ngày có đủ bằng chứng là lượt trùng không? Cần chốt thêm điều gì?
4. Một nhân viên quét được mã lượt hợp lệ có mặc nhiên được tải bản kết quả đính chính không? Vì sao?
5. Vì sao “đã duyệt gộp tại hệ nguồn” khác với “đối tác đã cập nhật xong”?
6. Tại sao tách trạng thái kết thúc lượt khỏi trạng thái thanh toán, ngay cả khi người bệnh không còn nợ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. `Encounter.identifier` là mã nghiệp vụ; khóa lưu trữ và `id` tài nguyên có phạm vi, vòng đời và cách ánh xạ riêng. Chỉ tên trường giống nhau không chứng minh chúng nhận diện cùng đối tượng ở cùng miền; phải có hợp đồng ánh xạ rõ ràng.
2. Có, nhánh đến trực tiếp được xác minh và mở lượt không có lịch nguồn. Dùng số lịch thay mã lượt sẽ làm nhánh hợp lệ này thiếu định danh hoặc buộc tạo lịch giả, sai bản chất nghiệp vụ.
3. Không. Cần xác minh các sự kiện phục vụ có độc lập không, tiêu chí mở lượt của cơ sở và dữ liệu/dịch vụ/tiền đã phát sinh; thời gian và hồ sơ giống nhau chỉ là tín hiệu rà soát, không đủ để xóa hoặc gộp lượt.
4. Không. Mã chỉ giúp xác định đối tượng cần kiểm tra; quyền còn phụ thuộc xác thực, vai trò, phạm vi, quan hệ đại diện và trạng thái phát hành phiên bản. Biết mã không phải bằng chứng được phép tải.
5. Quyết định tại hệ nguồn và áp dụng ở bên nhận là hai sự kiện khác nhau. Cần theo dõi thông điệp, phản hồi và lỗi hòa giải; thiếu xác nhận thì chưa đủ bằng chứng đóng công việc tích hợp.
6. Lượt kết thúc nói về phục vụ; công nợ còn có thể nằm ở bảo hiểm hoặc bên bảo lãnh. Trong ví dụ, người bệnh nợ 0 nhưng bảo hiểm còn phải trả 280.000, nên dùng một trạng thái chung sẽ bỏ sót khoản phải thu.

</details>

## Checklist nghiệm thu

- [ ] Phân loại đúng hồ sơ, lịch, lượt, chỉ định, kết quả và chứng từ trong bộ dữ liệu mẫu; không dùng một mã thay đối tượng khác.
- [ ] Ghi rõ sự kiện mở lượt, miền cấp mã, bên phát hành và quy tắc không tái sử dụng mã đã cấp.
- [ ] Kiểm thử gửi lại sau mất phản hồi và hai quầy tiếp nhận đồng thời: chỉ một lượt cho cùng yêu cầu/lịch theo chính sách Sen.
- [ ] Có phản hồi kiểm chứng được cho đến trực tiếp, lịch đặt trùng, lượt tạo nhầm và hòa giải mã tạm, không ép tạo lịch giả hoặc xóa lịch sử.
- [ ] Sau gộp/sửa liên kết có duyệt, mã lượt không đổi; dựng lại được hồ sơ gốc, hiện hành, quyết định và các đối tượng bị ảnh hưởng.
- [ ] Kiểm thử từ chối truy cập ngoài phạm vi dù mã lượt hợp lệ; đánh giá lại quyền đại diện sau thay đổi liên kết.
- [ ] Tách quyền xem, tải, phát hành, sửa liên kết, thu và hoàn; tài khoản thu ngân không tự sửa chủ thể lượt.
- [ ] Tra mã legacy bằng nguồn/miền và giá trị, giữ số 0 đầu; xung đột cùng cặp mã vào hàng đợi xác minh, không chọn bản ghi đầu tiên.
- [ ] Đối chiếu đúng 1.000.000 = 720.000 + 280.000; giữ phiếu thu gốc, điều chỉnh và hoàn riêng; không chuyển nghĩa vụ tiền chỉ vì đổi quan hệ hồ sơ.
- [ ] Truy được `KQ-G01` bản 1 → bản 2, lý do và người thực hiện/duyệt theo quy trình; bản sửa vẫn thuộc cùng lượt và đúng quyền phát hành.
- [ ] Hiển thị riêng trạng thái lượt, kết quả, tài chính và tích hợp; không đánh dấu đồng bộ xong khi đối tác còn chưa xác nhận.

## Tài liệu tham khảo

Các trang chính thức đã đối chiếu khi soạn bài. Bài sử dụng **FHIR R4, phiên bản 4.0.1** để giải thích sự phân tách đối tượng và cấu trúc định danh; không pha trạng thái của R5 vào ví dụ R4. Các chính sách của Sen là đề xuất thực hành riêng, không được trình bày như yêu cầu bắt buộc của FHIR hay pháp luật Việt Nam.

- [HL7 FHIR R4: Encounter, phạm vi và quan hệ](https://hl7.org/fhir/R4/encounter.html). Tra ranh giới Encounter, sự khác biệt với lịch và việc cơ sở lựa chọn mức gom nhóm.
- [HL7 FHIR R4: Encounter, định nghĩa chi tiết identifier và appointment](https://hl7.org/fhir/R4/encounter-definitions.html). Tra mã nghiệp vụ `Encounter.identifier` và số lượng tham chiếu `Encounter.appointment`, tránh coi chính sách Sen là giới hạn chung của chuẩn.
- [HL7 FHIR R4: Identifier, miền mã và giá trị](https://hl7.org/fhir/R4/datatypes.html#Identifier). Tra ý nghĩa `system`, `value`, `assigner` và quy tắc phân biệt hoa/thường khi so khớp mã.
- [HL7 FHIR R4: Patient, liên kết các hồ sơ](https://hl7.org/fhir/R4/patient.html#links). Tra `Patient.link` và chiều `replaced-by` khi biểu diễn hồ sơ bị thay thế, không dùng liên kết như quyền tự động gộp tiền.
- [HL7 FHIR R4: Security, xác thực, cấp quyền và kiểm toán](https://hl7.org/fhir/R4/security.html). Tra các thành phần xác thực, quyết định cấp quyền và audit cần có ngoài cơ chế định danh.
