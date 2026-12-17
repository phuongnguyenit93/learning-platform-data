# Theo dõi phòng, nhân sự phụ trách và lịch sử chuyển trong lượt

> **Trọng tâm bài học:** Tách vị trí đã xác nhận, đích chuyển dự kiến và phân công theo vai trò để tái dựng được hành trình của một lượt. **Nguyên tắc cốt lõi:** Quyết định chuyển, xác nhận rời/đến và xác nhận nhận vai trò là những mốc riêng; chỉ cập nhật phần đã có căn cứ, đồng thời giữ thời gian hiệu lực, thời gian ghi nhận và lịch sử điều chỉnh.

## Mục tiêu học tập

- Phân biệt vị trí thực tế, đích chuyển dự kiến và phòng gắn với một chỉ định dịch vụ.
- Biểu diễn nhân sự theo vai trò, phạm vi và khoảng thời gian, thay vì một trường người phụ trách có thể bị ghi đè.
- Thiết kế các điểm xác nhận cho chuyển phòng và bàn giao nhân sự mà không đồng nhất hai quá trình này.
- Tái dựng lịch sử theo thời gian sự việc và thời gian hệ thống nhận được dữ liệu; tính riêng thời gian hiện diện, đang chuyển và giữ vai trò.
- Viết điều kiện nghiệm thu cho chuyển chưa được nhận, thông báo trùng, ghi nhận muộn và sửa sai có lưu vết.

## 1. Phạm vi bài học

Một lượt khám có thể đi qua nhiều phòng, điểm tiếp nhận và nhóm phụ trách. Nếu hệ thống chỉ giữ hai ô “phòng hiện tại” và “người phụ trách”, mỗi lần cập nhật sẽ làm mất câu trả lời cho những câu hỏi quan trọng: ai đã xác nhận nhận lượt, lượt thực sự đến đâu, trách nhiệm vận hành đổi từ lúc nào và ai sửa lại thông tin sau đó?

Bài học tập trung vào cách phân tích dữ liệu và quy trình **ghi nhận các phân công đã được người có thẩm quyền quyết định**, xác nhận bàn giao, thời gian hiệu lực và lịch sử thay đổi trong lượt. Hệ thống trong ví dụ không tự chọn phòng, không tự bố trí nhân lực, không đánh giá năng lực hành nghề và không đưa ra quyết định chuyên môn.

Toàn bộ mã, con người, thời gian, số tiền và quy tắc dưới đây là giả lập để học phân tích nghiệp vụ. Các trạng thái, quyền và mốc xác nhận là thiết kế minh họa, không phải quy định áp dụng chung cho cơ sở y tế. Nội dung không hướng dẫn chẩn đoán hoặc điều trị.

## 2. Đặt đúng đối tượng trước khi mô tả luồng

### 2.1. Không dùng một mã thay cho tất cả

| Đối tượng | Đại diện cho | Liên quan tới theo dõi phòng, nhân sự như thế nào? |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và các liên kết của một người trong phạm vi quản lý | Cung cấp liên kết danh tính; không phải nhật ký di chuyển của một lượt |
| Lịch hẹn | Cam kết hoặc kế hoạch tiếp nhận ở thời điểm dự kiến | Có thể có phòng và nhân sự dự kiến; chưa chứng minh người bệnh đã đến hoặc đã được bàn giao |
| Lượt khám | Một lần tương tác được cơ sở quản lý theo phạm vi đã xác định | Là đối tượng gốc để gắn các khoảng vị trí và phân công trong bài này |
| Yêu cầu chuyển | Đề nghị thay đổi nơi tiếp nhận hoặc đầu mối phụ trách | Giữ đích dự kiến, người yêu cầu và kết quả xác nhận; không tự chứng minh đã chuyển xong |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong phạm vi nghiệp vụ | Có nơi thực hiện, đơn vị phụ trách riêng; không mặc nhiên thay phòng hiện diện của cả lượt |
| Kết quả | Đầu ra có nguồn gốc và phiên bản gắn với dịch vụ | Giữ tác giả, người xác nhận và thời gian của phiên bản; không đổi tác giả theo người đang phụ trách lượt |

Ví dụ, `APT-SIM-212` là lịch hẹn, `ENC-SIM-041` là lượt được tạo sau tiếp nhận, còn `ORD-SIM-071` là một chỉ định thuộc lượt. Việc đổi đích dự kiến trên lịch hẹn không đủ căn cứ sửa vị trí đã được xác nhận của `ENC-SIM-041`.

### 2.2. “Phòng của lượt” cần có nghĩa cụ thể

Một hệ thống có thể cùng lúc hiển thị:

- **Phòng dự kiến:** lấy từ kế hoạch đã được phê duyệt.
- **Phòng hiện diện đã xác nhận:** nơi lượt được ghi nhận đã đến và chưa có sự kiện rời hợp lệ.
- **Phòng đích của yêu cầu chuyển:** nơi đang được đề nghị nhận.
- **Phòng thực hiện dịch vụ:** nơi gắn với một chỉ định cụ thể.
- **Đơn vị quản lý lượt:** tổ chức chịu trách nhiệm quản lý bản ghi theo quy tắc cơ sở.

Các giá trị này có thể khác nhau mà không phải lỗi. Giao diện phải ghi rõ nhãn và nguồn. Một người đến điểm xử lý dịch vụ trong thời gian ngắn không mặc nhiên làm thay đổi đơn vị quản lý lượt.

Khi không có xác nhận đáng tin cậy, hiển thị “chưa xác nhận vị trí” hoặc trạng thái chuyển tương ứng. Không biến vị trí suy đoán thành sự kiện đã xảy ra. Nếu vẫn cần hiển thị địa điểm cuối cùng, phải ghi “vị trí xác nhận gần nhất lúc …”, không gọi đó là vị trí hiện tại.

## 3. Phân công là một quan hệ có vai trò và thời hạn

### 3.1. Tránh trường `assigned_staff_id` duy nhất

Một lượt có thể có nhiều người tham gia ở các vai trò khác nhau. Cần biết người đó làm gì, cho toàn lượt hay một phần việc, từ lúc nào và theo quyết định nào.

| Thuộc tính | Ý nghĩa nghiệp vụ |
|---|---|
| `assignment_id` | Mã một lần phân công, không tái dùng khi đổi người |
| `encounter_id` | Lượt nhận phân công |
| `person_id` | Nhân sự được ghi nhận, khác với tài khoản thao tác |
| `role_code` | Vai trò trong phạm vi lượt, theo danh mục của cơ sở |
| `scope_type`, `scope_id` | Toàn lượt, một chỉ định hoặc một nhiệm vụ cụ thể |
| `assignment_kind` | Chẳng hạn đầu mối chính hay phối hợp; phải có định nghĩa của cơ sở |
| `effective_from`, `effective_to` | Khoảng thời gian phân công có hiệu lực |
| `confirmation_status` | Chưa nhận, đã xác nhận, bị từ chối hoặc bị thu hồi theo mô hình được chọn |
| `decision_reference` | Tham chiếu quyết định hoặc hệ thống nguồn đã xác nhận phân công |
| `confirmed_by`, `confirmed_at` | Ai xác nhận, lúc nào |
| `recorded_by`, `recorded_at` | Ai hoặc hệ thống nào ghi dữ liệu, lúc nào |

Trong ví dụ của bài, `OP_OWNER` nghĩa là **đầu mối theo dõi tiến độ và bàn giao vận hành của lượt**. Đây không phải khẳng định người đó chịu mọi trách nhiệm chuyên môn, có quyền xem toàn bộ hồ sơ hay được thực hiện mọi dịch vụ.

Nếu cơ sở cung cấp một phân công chuyên môn từ nguồn có thẩm quyền, hệ thống có thể ghi nhận theo đúng nghĩa đã thống nhất. BA không tự suy ra phân công ấy từ phòng, từ người ghi phiếu hoặc từ người có tên gần nhất trong nhật ký.

Khi đối chiếu mô hình liên thông, [HL7 FHIR R4 PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html) mô tả vai trò của người hành nghề trong tổ chức, không thay cho một lần nhận bàn giao cụ thể của lượt. Các mã nhân sự vận hành trong bài cũng không mặc nhiên là `Practitioner`; cần xác nhận loại chủ thể và mô hình ánh xạ riêng.

### 3.2. Quy tắc đồng thời phụ thuộc vai trò và phạm vi

Ví dụ giả lập quy định tại một thời điểm, mỗi lượt đang mở có một `OP_OWNER` đã xác nhận. Nhiều người phối hợp vẫn có thể cùng tồn tại. Quy tắc này chỉ áp dụng cho vai trò vận hành trong ví dụ, không phải hướng dẫn bố trí nhân lực.

Vì vậy, kiểm tra trùng phải xét ít nhất:

```text
encounter_id + role_code + scope_type + scope_id + khoảng hiệu lực
```

Hai bản ghi cùng người nhưng khác nhiệm vụ có thể hợp lệ. Hai người giữ cùng vai trò cần độc quyền, cùng phạm vi và chồng thời gian thì phải được xử lý theo quy tắc đã được cơ sở xác nhận. Không dùng một ràng buộc “mỗi lượt chỉ có một nhân sự” cho tất cả vai trò.

Đừng nhầm nhân sự đã được phân công với tài khoản cập nhật. Nhân viên hành chính nhập hộ một biên bản không trở thành người nhận bàn giao. Người xác nhận thay phải có quyền đại diện và để lại danh tính cả bên được đại diện lẫn bên thực hiện.

## 4. Mô hình dữ liệu để giữ được lịch sử

### 4.1. Các nhóm bản ghi tối thiểu

| Nhóm bản ghi | Dữ liệu cần có | Điều không nên làm |
|---|---|---|
| Lượt | Mã lượt, liên kết hồ sơ, trạng thái, thời điểm mở/khép, phiên bản cập nhật | Lấy mã phòng làm định danh lượt |
| Khoảng vị trí | Mã khoảng, mã lượt, phòng/điểm, loại vị trí, bắt đầu, kết thúc, bằng chứng xác nhận | Chỉ lưu phòng cuối cùng rồi xóa dấu vết trước đó |
| Yêu cầu chuyển | Mã yêu cầu, nơi đi, nơi đến, người yêu cầu, mốc dự kiến, lý do vận hành, trạng thái | Tự đổi thành hoàn tất khi chỉ có yêu cầu |
| Xác nhận bàn giao | Mã yêu cầu, bước được xác nhận, bên xác nhận, thời gian, tham chiếu căn cứ | Một ô “đã bàn giao” không rõ ai nhận và nhận điều gì |
| Phân công | Người, vai trò, phạm vi, thời hạn, nguồn quyết định, xác nhận | Ghi đè người cũ lên cùng bản ghi |
| Sự kiện và điều chỉnh | Loại sự kiện, đối tượng, thời gian sự việc, thời gian ghi, tác nhân, giá trị trước/sau, lý do, phiên bản | Sửa lịch sử không để lại bản trước và người sửa |

Có thể triển khai bằng các cấu trúc kỹ thuật khác nhau. Yêu cầu nghiệp vụ là tái dựng được trạng thái và nguồn gốc thay đổi, không bắt buộc phải áp dụng một kiểu lưu trữ cụ thể.

### 4.2. Quan hệ giữa các đối tượng

```mermaid
flowchart TD
    P["Hồ sơ người bệnh"] --> E["Lượt khám"]
    A["Lịch hẹn"] -. có thể tạo liên kết .-> E
    E --> L["Các khoảng vị trí"]
    E --> S["Các phân công theo vai trò"]
    E --> T["Các yêu cầu chuyển"]
    T --> H["Các xác nhận bàn giao"]
    E --> O["Chỉ định dịch vụ"]
    O --> R["Kết quả và phiên bản"]
    L --> V["Sự kiện và điều chỉnh có lưu vết"]
    S --> V
    T --> V
    H --> V
```

Một yêu cầu chuyển có thể bao gồm phần thay vị trí và phần bàn giao đầu mối. Hai phần cần liên kết để theo dõi cùng hành trình, nhưng không nên gộp thành một cờ thành công nếu chúng được xác nhận ở những thời điểm khác nhau.

[HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html) cung cấp cấu trúc vị trí theo thời gian và người tham gia theo vai trò, thời gian. Sơ đồ trên là mô hình nghiệp vụ minh họa, không phải sơ đồ tài nguyên FHIR; quy tắc `OP_OWNER`, khoảng nửa mở và các bước xác nhận trong bài cần được đặc tả riêng, không được coi là quy tắc mặc định của chuẩn.

### 4.3. Mã phòng và mã nhân sự phải ổn định

Tên phòng có thể đổi; nhân sự có thể đổi đơn vị hoặc tên hiển thị. Bản ghi lịch sử cần giữ mã ổn định, nguồn danh mục và thông tin đủ để hiểu vai trò tại thời điểm phát sinh. Không lấy tổ chức hiện tại của một người để kết luận họ đã thuộc tổ chức ấy trong quá khứ.

Nếu cần lưu ảnh chụp nhãn lịch sử, phải nêu mục đích, quyền truy cập và phạm vi dữ liệu. Chỉ lưu các thuộc tính cần cho đối chiếu, không sao chép toàn bộ hồ sơ nhân sự vào từng lượt.

## 5. Chuyển phòng theo các điểm xác nhận

### 5.1. Tách dự kiến, xuất phát và tiếp nhận

Luồng minh họa dưới đây giả định cơ sở đã quyết định và cho phép chuyển từ `P-A` sang `P-B`. Hệ thống chỉ ghi nhận quyết định và các xác nhận thực tế.

```mermaid
stateDiagram-v2
    [*] --> Requested: Tạo yêu cầu từ phân công đã được duyệt
    Requested --> Accepted: Bên nhận chấp nhận yêu cầu
    Requested --> Rejected: Từ chối có lý do
    Requested --> Cancelled: Hủy trước khi xuất phát
    Accepted --> Cancelled: Hủy trước khi xuất phát
    Accepted --> InTransit: Xác nhận đã rời nơi đi
    InTransit --> Received: Xác nhận đến nơi nhận
    InTransit --> ExceptionReview: Sai đích hoặc chưa xác định được nơi nhận
    ExceptionReview --> Received: Có xác nhận thực tế hợp lệ
    Received --> [*]
    Rejected --> [*]
    Cancelled --> [*]
```

Ý nghĩa các mốc trong ví dụ:

1. **Tạo yêu cầu:** có nơi đi, nơi đến và nguồn quyết định; chưa thay vị trí thực tế.
2. **Chấp nhận yêu cầu:** bên nhận đồng ý xử lý yêu cầu; chưa đồng nghĩa lượt đã đến.
3. **Xác nhận rời:** đóng khoảng hiện diện tại nơi đi; lượt mang trạng thái đang chuyển.
4. **Xác nhận đến:** mở khoảng hiện diện tại nơi nhận. Đích dự kiến và vị trí đã xác nhận lúc này mới trùng nhau.
5. **Hoàn tất theo dõi:** ghi kết quả các phần bàn giao liên quan, kể cả phần nhân sự nếu còn đang chờ.

Không dùng thời gian dự kiến làm thời gian thực tế. Không tự điền giờ đến bằng giờ rời chỉ để biểu đồ không có khoảng trống.

### 5.2. Ngoại lệ phải thể hiện rõ dữ kiện còn thiếu

| Ngoại lệ | Cách biểu diễn cần phân tích |
|---|---|
| Bên nhận chưa chấp nhận | Yêu cầu đang chờ; vị trí hiện diện chưa đổi |
| Đã chấp nhận nhưng chưa rời | Kế hoạch sẵn sàng, chưa có sự kiện di chuyển |
| Đã rời nhưng chưa xác nhận đến | “Đang chuyển” hoặc ngoại lệ theo quy tắc; không hiển thị chắc chắn đã ở đích |
| Đích thực tế khác đích được yêu cầu | Giữ yêu cầu gốc, ghi ngoại lệ, yêu cầu xác nhận/phê duyệt thay đổi đúng thẩm quyền |
| Muốn hủy sau khi đã rời | Không dùng thao tác hủy để xóa sự kiện rời; cần quy trình xử lý ngoại lệ hoặc yêu cầu mới |
| Hai nơi cùng gửi xác nhận đến | Không lấy bản tin đến sau làm sự thật mặc định; giữ xung đột để đối chiếu |

Ngưỡng nhắc việc, người nhận thông báo và cách xử lý thực tế phải do cơ sở xác định. Bài không đưa ra thời hạn an toàn hay hướng dẫn điều chuyển người bệnh.

## 6. Bàn giao nhân sự độc lập với vị trí

Đổi phòng có thể không đổi đầu mối vận hành. Đổi đầu mối có thể xảy ra khi lượt vẫn ở cùng phòng. Một giao diện duy nhất có thể trình bày cả hai, nhưng sự kiện phải nói rõ đang xác nhận nội dung gì.

Trong tình huống giả lập, quy tắc đã được phê duyệt là:

- Đầu mối cũ tiếp tục giữ vai trò `OP_OWNER` cho đến khi có xác nhận bàn giao hợp lệ cho đầu mối mới.
- Thời điểm bắt đầu của đầu mối mới trùng thời điểm kết thúc của đầu mối cũ.
- Đổi người nhưng không đổi phạm vi thì tạo phân công mới và kết thúc phân công cũ, không sửa người trên bản ghi cũ.
- Nếu không thể đáp ứng quy tắc, hệ thống ghi nhận ngoại lệ và chuyển đến đầu mối được cơ sở chỉ định để xử lý; không tự chọn người thay.

Đây là quy tắc theo dõi một vai trò vận hành. Không suy rộng thành quy tắc xác định trách nhiệm chăm sóc hoặc trách nhiệm pháp lý của nhân sự.

Một xác nhận bàn giao cần trả lời:

- Bàn giao vai trò nào và phạm vi nào?
- Bên giao, bên nhận và người ghi nhận có phải cùng một người không?
- Có tham chiếu quyết định phân công và phiên bản đang hiệu lực không?
- Có những việc vận hành chưa khép nào cần được nhìn thấy, chẳng hạn một yêu cầu chuyển đang chờ nhận?
- Xác nhận có hiệu lực lúc nào và được ghi vào hệ thống lúc nào?

Danh sách công việc tồn nên là tham chiếu tới đối tượng có quyền truy cập riêng, không phải một ô văn bản sao chép kết quả hoặc dữ liệu nhạy cảm sang mọi màn hình bàn giao.

## 7. Hai trục thời gian và sửa lịch sử

### 7.1. Thời gian sự việc khác thời gian ghi nhận

Giả sử lượt đến `P-B` lúc 08:27, nhưng thiết bị gửi dữ liệu lúc 08:31. Có hai câu hỏi khác nhau:

- “Theo dữ liệu đã được xác nhận đầy đủ hiện nay, lượt ở đâu lúc 08:29?”
- “Tại 08:29, màn hình trực vận hành khi đó đã biết điều gì?”

Muốn trả lời cả hai, cần giữ ít nhất:

```text
effective_at: thời điểm sự việc có hiệu lực
recorded_at: thời điểm hệ thống lưu bản ghi
source_event_id: mã sự kiện tại nguồn
source_system: hệ thống nguồn
actor_id: người hoặc dịch vụ thực hiện
evidence_reference: tham chiếu căn cứ xác nhận
```

Giao diện có thể cập nhật lại dòng thời gian khi nhận dữ liệu muộn, nhưng phải cho biết dữ kiện đó được bổ sung sau. Không mô tả dữ liệu muộn như thể hệ thống đã biết từ đầu.

### 7.2. Dùng khoảng nửa mở để tránh đếm đôi tại điểm bàn giao

Trong ví dụ, các khoảng được hiểu theo dạng `[bắt đầu, kết thúc)`: có hiệu lực tại thời điểm bắt đầu, hết hiệu lực đúng thời điểm kết thúc.

```text
OP_OWNER U-A: [08:00, 08:29)
OP_OWNER U-B: [08:29, 09:10)
```

Tại 08:29, `U-B` là đầu mối đã nhận. Không tính cả hai cùng phụ trách chỉ vì cùng xuất hiện mốc 08:29. Khi áp dụng cách biểu diễn khác, BA vẫn phải mô tả rõ quy tắc biên thời gian.

Với khoảng chưa có giờ kết thúc, dùng trạng thái đang mở theo quy ước dữ liệu. Không nhập giờ hiện tại vào `effective_to` mỗi khi xem báo cáo. Các ví dụ dùng giờ Việt Nam `+07:00`; dữ liệu thực phải có ngày và múi giờ, không chỉ có chuỗi “08:29”.

### 7.3. Sửa sai không phải thêm một lần chuyển có thật

Phân biệt:

- **Thay đổi thực tế:** một lần rời phòng, đến phòng hoặc đổi phân công mới.
- **Ghi nhận muộn:** sự kiện có thật được lưu sau thời điểm xảy ra.
- **Điều chỉnh sai sót:** thông tin cũ bị sửa theo căn cứ và quyền đã quy định.
- **Thu hồi bản ghi nhầm:** bản ghi không còn được dùng để tính trạng thái, nhưng vẫn truy vết được.

Ví dụ giờ rời phòng nhập nhầm 09:10 thành thực tế 09:07 cần có bản trước, bản sau, lý do, người đề nghị, người xác nhận theo quyền và thời gian điều chỉnh. Không tạo thêm một lần “đến lại phòng” để cân số liệu.

Một điều chỉnh có hiệu lực hồi tố phải kiểm tra lại các khoảng liên quan. Nếu sửa giờ rời thành trước giờ đến hoặc làm hai vị trí độc quyền chồng nhau, không âm thầm lưu thành lịch sử hợp lệ. Cần giữ đề nghị điều chỉnh để đối chiếu, chưa dùng nó thay dữ liệu đã xác nhận.

Có thể tra cứu [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) về nguồn gốc phiên bản, tác nhân, thời điểm hoạt động và thời điểm ghi nhận. Đó là cơ sở đối chiếu các yêu cầu truy vết; việc dựng báo cáo theo hai trục thời gian vẫn cần quy tắc lưu trữ và truy vấn của hệ thống, không tự có chỉ nhờ thêm một bản ghi nguồn gốc.

## 8. Quy tắc nhất quán và xử lý bản tin

Các điều kiện dưới đây là yêu cầu thiết kế cho mô hình minh họa, cần được xác nhận lại với cơ sở khi triển khai.

| Mã | Quy tắc | Lý do |
|---|---|---|
| R01 | Mọi khoảng vị trí và phân công phải gắn với đúng mã lượt | Không trộn các lần đến của cùng người |
| R02 | Bản ghi vị trí thực tế phải phân biệt với dữ liệu dự kiến | Tránh báo đã đến khi mới được phân công |
| R03 | Thời gian kết thúc không được trước thời gian bắt đầu | Chặn khoảng thời gian vô nghĩa |
| R04 | Trong cùng loại hiện diện độc quyền, không có hai phòng cùng hiệu lực trên một lượt | Giữ khả năng xác định vị trí; phòng dịch vụ dự kiến là loại dữ liệu khác |
| R05 | Các khoảng độc quyền chồng nhau phải được đối chiếu, không tự lấy sự kiện mới nhất | Không che mất xung đột dữ liệu nguồn |
| R06 | Xác nhận chuyển phải tham chiếu đúng yêu cầu, đúng lượt và đúng bước | Tránh nhận nhầm hoặc hoàn tất bằng xác nhận của yêu cầu khác |
| R07 | Một sự kiện nguồn được xử lý lặp không tạo thêm lần chuyển | Tránh tăng số lượt chuyển và phát sinh khoảng trùng |
| R08 | Khi hai người cập nhật cùng phiên bản, cập nhật sau phải được kiểm tra xung đột | Tránh mất thay đổi của người trước |
| R09 | Thay vị trí không tự đổi phân công, kết quả, bên chịu phí hoặc hồ sơ người bệnh | Không tạo hiệu ứng ngầm ngoài phạm vi |
| R10 | Khép lượt không xóa yêu cầu đang chờ; các ngoại lệ còn mở phải có kết quả xử lý hoặc được thể hiện rõ | Tránh báo lượt hoàn tất nhưng bàn giao còn treo |
| R11 | Điều chỉnh lịch sử phải có nguồn gốc và quyền riêng | Không cho sửa hồi tố chỉ vì có quyền tạo yêu cầu mới |

### 8.1. Trùng và đến không đúng thứ tự

Khóa nhận diện sự kiện nên bao gồm hệ thống nguồn và mã sự kiện nguồn. Cùng khóa, cùng nội dung thì xác nhận đã nhận mà không ghi thêm biến động. Cùng khóa nhưng khác nội dung thì là xung đột cần xử lý, không phải bản tin lặp thông thường.

Nếu bản tin “đã đến” tới trước bản tin “đã rời”, hệ thống không nên bịa giờ rời để ghép cặp. Có thể lưu sự kiện chờ đối chiếu và cho biết dữ liệu chưa đầy đủ. Việc có cho phép tiếp nhận độc lập trong quy trình cụ thể hay không phải được cơ sở quyết định và ghi rõ trong yêu cầu.

### 8.2. Cập nhật đồng thời

Hai nhân viên có thể cùng mở lượt ở phiên bản 17. Người thứ nhất xác nhận bàn giao sang `U-B`; người thứ hai đang thao tác một yêu cầu cũ sang `U-C`.

Thiết kế cần phát hiện phiên bản đã đổi trước khi chấp nhận xác nhận thứ hai. Hiển thị dữ liệu mới để đối chiếu hoặc áp dụng quy tắc xung đột đã được phê duyệt. Không lấy thao tác đến sau làm người phụ trách chính mà bỏ qua xác nhận trước.

Khi xác nhận đầu mối mới có hiệu lực, kết thúc phân công cũ và mở phân công mới phải tạo ra một thay đổi nhất quán. Không để giao diện báo đã nhận trong khi dữ liệu vẫn còn hai đầu mối chính cùng hiệu lực.

## 9. Sản phẩm mẫu: chuyển vị trí và bàn giao lệch thời điểm

### 9.1. Dữ kiện giả lập

Ngày mô phỏng: **18/06/2026, múi giờ +07:00**.

| Mã | Ý nghĩa |
|---|---|
| `PAT-SIM-108` | Hồ sơ người bệnh giả lập |
| `APT-SIM-212` | Lịch hẹn liên kết, không dùng làm mã lượt |
| `ENC-SIM-041` | Lượt mở lúc 08:00, khép lúc 09:10 |
| `P-A`, `P-B` | Hai phòng/điểm đã được cơ sở mô phỏng xác định; bài không lựa chọn chức năng lâm sàng cho phòng |
| `U-A`, `U-B` | Hai nhân sự đã được phân công làm đầu mối vận hành ở những khoảng khác nhau |
| `TR-SIM-016` | Yêu cầu chuyển vị trí từ `P-A` sang `P-B` |
| `HO-SIM-009` | Bàn giao vai trò `OP_OWNER` từ `U-A` sang `U-B` |

### 9.2. Nhật ký sự việc

Tất cả thời gian trong bảng cùng ngày mô phỏng. “Ghi nhận” là lúc dữ liệu được lưu, không thay thế thời gian hiệu lực.

| Sự kiện | Hiệu lực | Ghi nhận | Kết quả nghiệp vụ |
|---|---|---|---|
| Xác nhận tiếp nhận tại `P-A` | 08:00 | 08:00:05 | Mở khoảng hiện diện tại `P-A` |
| Xác nhận `U-A` nhận vai trò `OP_OWNER` | 08:00 | 08:00:10 | Mở phân công `U-A` |
| Lập `TR-SIM-016`, dự kiến đến `P-B` lúc 08:25 | 08:15 | 08:15:03 | Có đích dự kiến, vị trí thực tế chưa đổi |
| `P-B` chấp nhận yêu cầu | 08:18 | 08:18:05 | Được chấp nhận, chưa được ghi là đã đến |
| Xác nhận rời `P-A` | 08:22 | 08:22:10 | Đóng khoảng `P-A`; bắt đầu trạng thái đang chuyển |
| Xác nhận đến `P-B` | 08:27 | 08:27:10 | Mở khoảng `P-B`; kết thúc trạng thái đang chuyển |
| `U-B` xác nhận `HO-SIM-009` | 08:29 | 08:29:05 | Kết thúc phân công `U-A`, bắt đầu phân công `U-B` |
| Ghi rời `P-B` và khép lượt | 09:10 | 09:10:08 | Ban đầu ghi khoảng `P-B` kết thúc 09:10; vai trò `U-B` kết thúc 09:10 |
| Duyệt điều chỉnh giờ rời `P-B` | 09:07 | 09:20:00 | Sửa giờ rời từ 09:10 sang 09:07 theo căn cứ giả lập; không sửa giờ khép lượt và giờ kết thúc vai trò |

Điều chỉnh cuối bổ sung trạng thái “đã rời phòng, chờ khép lượt” cho `[09:07, 09:10)`. Đây không phải tên một phòng mới và cũng không phải trạng thái đang chuyển sang phòng khác.

### 9.3. Trả lời từ nhật ký

- **08:16:** lượt vẫn hiện diện tại `P-A`, đầu mối là `U-A`, đang có yêu cầu chuyển tới `P-B`.
- **08:23:** lượt đang chuyển; địa điểm xác nhận gần nhất là `P-A`; đầu mối vẫn là `U-A`.
- **08:28:** lượt đã ở `P-B`, nhưng bàn giao nhân sự chưa được xác nhận; đầu mối vẫn là `U-A`.
- **08:30:** lượt ở `P-B`, đầu mối là `U-B`.
- **09:08 theo dữ liệu đã hiệu chỉnh:** lượt đã rời phòng và chờ khép; đầu mối vẫn là `U-B` đến 09:10.
- **Hệ thống biết gì tại 09:15:** khi đó chưa có điều chỉnh lúc 09:20, nên lịch sử đang được biết ghi rời `P-B` lúc 09:10. Báo cáo “theo dữ liệu tại 09:15” phải khác bản dựng lại theo dữ liệu mới nhất.

Thời gian dự kiến 08:25 không được dùng để tính thời gian hiện diện tại `P-B`. Phân công `U-B` không được lùi về 08:27 chỉ vì lượt đã đến phòng trước đó.

### 9.4. Đối chiếu khoảng thời gian sau điều chỉnh

| Khoảng | Thời lượng |
|---|---:|
| `P-A`: 08:00 đến 08:22 | 22 phút |
| Đang chuyển: 08:22 đến 08:27 | 5 phút |
| `P-B`: 08:27 đến 09:07 | 40 phút |
| Đã rời phòng, chờ khép: 09:07 đến 09:10 | 3 phút |
| Tổng thời gian lượt mở | **70 phút** |

Tổng hiện diện tại phòng là **62 phút**, không phải 70 phút. Trước điều chỉnh, số liệu hiện diện tại `P-B` là 43 phút và tổng hiện diện tại phòng là 65 phút. Phiên bản báo cáo phải cho biết đã sử dụng dữ liệu trước hay sau điều chỉnh.

Khoảng của đầu mối vận hành là `U-A` 29 phút và `U-B` 41 phút, tổng 70 phút theo quy tắc mô phỏng. Đây là thời lượng phân công trong hệ thống, **không phải số phút làm việc trực tiếp**, thời gian chuyên môn hay căn cứ tự động tính công.

### 9.5. Nhánh ngoại lệ cùng ca

1. Nếu `U-B` chưa xác nhận lúc 08:29, phần chuyển vị trí vẫn có thể đã nhận lúc 08:27; phần bàn giao đầu mối còn chờ. Giao diện phải thể hiện cả hai kết quả.
2. Nếu bản tin đến `P-B` được gửi lại hai lần với cùng mã sự kiện nguồn, số lần chuyển và khoảng hiện diện không tăng.
3. Nếu có bản tin đến `P-C` lúc 08:26 cho cùng loại hiện diện, giữ xung đột để người có quyền đối chiếu. Không tự chọn `P-C` vì có thời gian sớm hơn hay chọn `P-B` vì bản tin đến sau.
4. Nếu điều chỉnh giờ rời `P-B` thành 08:20, đề nghị không hợp lệ vì trước giờ đến 08:27. Không thay đổi lịch sử đã xác nhận bằng khoảng âm.
5. Nếu yêu cầu hủy `TR-SIM-016` sau khi lượt đã đến, không xóa lần chuyển. Việc ghi nhầm và việc thực sự chuyển ngược lại là hai nghiệp vụ khác nhau.

### 9.6. Bộ đầu ra và điều kiện nghiệm thu hoàn chỉnh

Đầu vào của sản phẩm là quyết định chuyển đã được phê duyệt cùng nhật ký ở mục 9.2. Đầu ra bàn giao cho nhóm xây dựng gồm: dòng thời gian vị trí sau điều chỉnh ở mục 9.4, dòng phân công `U-A → U-B` ở mục 7.2, ảnh trạng thái tại 08:28 ở mục 12.1 và các điều kiện nghiệm thu sau. Mỗi phép đọc lịch sử phải kèm thời điểm sự việc được hỏi và thời điểm chốt dữ liệu đã biết.

| Mã | Given: dữ kiện đã có | When: hành động hoặc câu hỏi | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC01 | Đã tạo `TR-SIM-016`, dự kiến đến 08:25, `P-B` đã chấp nhận | Xem lượt lúc 08:20 sau khi đã nhận các bản ghi tương ứng | Vị trí thực tế là `P-A`; đích dự kiến là `P-B`; chưa có khoảng hiện diện tại `P-B` |
| AC02 | Đã rời `P-A` lúc 08:22, chưa đến `P-B` | Xem lúc 08:23 | Hiển thị đang chuyển, nơi xác nhận gần nhất `P-A`, đầu mối `U-A`; không tự lấy 08:25 làm giờ đến |
| AC03 | Đã ghi nhận đến `P-B` lúc 08:27, `HO-SIM-009` chưa được nhận | Xem lúc 08:28 | Chuyển vị trí đã nhận, bàn giao vai trò còn chờ; `U-A` vẫn giữ `OP_OWNER` |
| AC04 | Có xác nhận hợp lệ của `U-B` hiệu lực 08:29, đã lưu 08:29:05 | Dựng lại trạng thái đúng 08:29 theo dữ liệu đầy đủ | Chỉ `U-B` giữ vai trò độc quyền; kết thúc khoảng của `U-A` và mở khoảng `U-B` cùng mốc, không đổi tác giả dữ liệu cũ |
| AC05 | Điều chỉnh giờ rời từ 09:10 thành 09:07 được duyệt và lưu 09:20 | Lập báo cáo cho cùng lượt, chốt dữ liệu lần lượt 09:15 và 09:21 | Bản chốt 09:15 có tổng hiện diện 65 phút; bản chốt 09:21 có 62 phút; cả hai có tổng lượt mở 70 phút, tham chiếu phiên bản và lý do chênh lệch 3 phút |
| AC06 | Đã xử lý sự kiện đến `P-B` | Nhận lại cùng khóa nguồn và cùng nội dung | Trả kết quả đã xử lý; vẫn một lần chuyển hoàn tất, một khoảng hiện diện `P-B`; không phát thêm bàn giao vai trò |
| AC07 | Có đề nghị sửa giờ rời `P-B` thành 08:20, trước giờ đến 08:27 | Người có quyền gửi đề nghị để kiểm tra | Không dùng khoảng âm làm lịch sử hợp lệ; giữ đề nghị và kết quả từ chối/đối chiếu, không sửa báo cáo được xác nhận |
| AC08 | Tài khoản chỉ được xem bảng điều phối, không được sửa lịch sử hoặc xem kết quả | Gửi yêu cầu sửa mốc hoặc mở nội dung `RES-SIM-091` | Từ chối theo từng quyền; giữ nguyên lịch sử nghiệp vụ, có nhật ký truy cập phù hợp và không trả dữ liệu ngoài phạm vi |

Để đối chiếu đủ đầu-cuối, việc khép lượt lúc 09:10 vẫn được giữ nguyên sau điều chỉnh lúc 09:20. Kết quả mới thêm khoảng chờ khép 3 phút, không tạo thêm phòng hay lần chuyển; khoản hoàn ở mục 10.3 chỉ mang trạng thái đã hoàn khi có xác nhận thanh toán riêng.

### 9.7. Vì sao chọn thiết kế này?

1. **Tách ba loại mốc:** quyết định chuyển tạo dự kiến; xác nhận đến mở khoảng vị trí; xác nhận nhận vai trò mở phân công mới. Nhờ đó trạng thái `P-B / U-A` tại 08:28 có nghĩa rõ ràng, không bị ép thành một cờ hoàn tất sai.
2. **Giữ hai trục thời gian:** điều chỉnh ghi lúc 09:20 không được làm báo cáo chốt 09:15 trông như đã biết giờ rời 09:07. Giữ bản trước/sau giúp giải thích được chênh lệch 65 → 62 phút mà không mất lịch sử.
3. **Tính theo từng lớp:** vị trí có 62 phút hiện diện, 5 phút chuyển và 3 phút chờ; phân công có 29 + 41 phút. Hai tổng đều đối chiếu về 70 phút nhưng phục vụ các chỉ số khác nhau, không được dùng thay thời gian làm việc trực tiếp hay tự tính phí.
4. **Tách quyền và nguồn xác nhận:** người ghi hộ, người nhận vai trò và người duyệt điều chỉnh có thể khác nhau. Tách các thuộc tính này cùng khóa sự kiện và phiên bản cập nhật giúp chặn thao tác lặp, ghi đè đồng thời và sửa quá khứ bằng quyền không phù hợp.

## 10. Liên hệ với lịch hẹn, hồ sơ trùng, dịch vụ và viện phí

Theo dõi phòng và nhân sự cần giữ ranh giới với các nghiệp vụ lân cận. Những thao tác sau không được phát sinh ngầm chỉ vì một lượt đổi phòng.

### 10.1. Lịch hẹn trùng

Giả sử phát hiện `APT-SIM-212` và `APT-SIM-213` có cùng người, cùng khung giờ dự kiến. Hệ thống tạo tín hiệu cần rà soát theo quy tắc đặt lịch, không tự hợp nhất lịch sử hai lượt hoặc tự đổi đầu mối của `ENC-SIM-041`.

Nếu một lịch hẹn bị hủy sau đối chiếu, các sự kiện tiếp nhận thực tế đã ghi ở lượt liên kết vẫn phải có kết quả xử lý riêng. Không xóa dấu vết hiện diện để làm dữ liệu khớp với kế hoạch đã sửa.

### 10.2. Gộp hồ sơ người bệnh trùng

Hai hồ sơ `PAT-SIM-108` và `PAT-SIM-208` được nghi trùng. Chỉ sau rà soát và phê duyệt của người có thẩm quyền mới cập nhật liên kết theo quy trình gộp của cơ sở.

Lịch sử `ENC-SIM-041` phải giữ được mã hồ sơ được ghi tại thời điểm phát sinh và đường dẫn quy chiếu tới hồ sơ được chọn sau gộp. Không hợp nhất hai lượt chỉ vì hai hồ sơ được xác định cùng một người. Việc thay liên kết danh tính không làm đổi người đã xác nhận bàn giao trong quá khứ.

### 10.3. Hủy dịch vụ đã thu tiền

Giả sử `ORD-SIM-071` có mức phí mô phỏng 300.000 đồng: người bệnh chịu 100.000 đồng, bên bảo hiểm giả lập chịu 200.000 đồng. Đã thu người bệnh 100.000 đồng; 200.000 đồng mới là khoản đề nghị thanh toán, chưa nhận tiền từ bảo hiểm.

Sau khi việc hủy dịch vụ được phê duyệt, giả định chính sách trong ca này cho phép hủy toàn bộ phí:

| Khoản | Kết quả sau khi hoàn tất hủy và đối soát |
|---|---:|
| Phí thuần của chỉ định | 0 đồng |
| Người bệnh còn phải chịu | 0 đồng |
| Bảo hiểm còn phải chịu | 0 đồng |
| Hoàn cho người bệnh | 100.000 đồng |
| Khoản đề nghị bảo hiểm cần hủy/điều chỉnh | 200.000 đồng |
| Hoàn tiền cho bảo hiểm | 0 đồng vì chưa nhận khoản tiền này |

Quyết định hủy, chứng từ hoàn và xác nhận thanh toán là các bước riêng. Trước khi khoản hoàn thực sự được xác nhận, phải ghi “cần hoàn/đang chờ hoàn”, không báo “đã hoàn”. Lịch sử hiện diện hoặc bàn giao có liên quan tới chỉ định không bị xóa để thay cho xử lý tài chính.

Chuyển từ `P-A` sang `P-B` tự nó không phát sinh phí, không thay tỷ lệ bên chịu và không tự duyệt yêu cầu bảo hiểm. Nếu cơ sở có quy tắc tính phí dựa trên mốc vận hành, phải có chính sách được xác nhận và quy trình đối chiếu riêng; không suy ra từ ví dụ này.

### 10.4. Điều chỉnh kết quả

Giả sử `RES-SIM-091` gắn với chỉ định khác trong lượt được thay phiên bản `v1` bằng `v2` sau quy trình xác nhận hợp lệ. Hệ thống giữ nguồn gốc của cả hai phiên bản và quan hệ thay thế, không đổi tác giả `v1` thành `U-B` vì `U-B` đang phụ trách lượt.

Màn hình bàn giao chỉ hiển thị thông tin trạng thái hoặc tham chiếu kết quả mà vai trò được phép xem. Bài không đưa ra nội dung kết quả, cách diễn giải hay quyết định chuyên môn. Thu hồi quyền truy cập sau bàn giao cũng không được xóa dấu vết ai đã truy cập hoặc xác nhận trước đó.

## 11. Quyền truy cập, xác nhận và nhật ký

### 11.1. Tách các quyền có hậu quả khác nhau

| Hành động | Điều kiện cần làm rõ trong yêu cầu |
|---|---|
| Xem bảng điều phối | Phạm vi cơ sở/đơn vị/lượt, mục đích và các trường được hiển thị |
| Tạo yêu cầu chuyển | Quyền trên lượt, nguồn quyết định được phép sử dụng, trạng thái cho phép |
| Chấp nhận yêu cầu | Người hoặc vai trò được đại diện cho bên nhận |
| Xác nhận rời/đến | Ai được xác nhận dữ kiện thực tế, có được nhập hộ hay không |
| Xác nhận bàn giao vai trò | Đúng bên nhận hoặc người được ủy quyền hợp lệ |
| Sửa mốc quá khứ | Quyền điều chỉnh, lý do bắt buộc, căn cứ, phê duyệt nếu áp dụng |
| Xem nhật ký chi tiết | Quyền kiểm tra phù hợp, không mặc nhiên cấp cho mọi người thấy bảng điều phối |
| Xem kết quả hoặc viện phí | Quyền riêng của nghiệp vụ tương ứng, không được suy từ quyền chuyển phòng |

Một tài khoản có thể xem “đang ở `P-B`” nhưng không có quyền đọc nội dung kết quả. Người được phân công không tự động có quyền xuất toàn bộ lịch sử. Quyền truy cập phải được đánh giá theo chính sách hiện hành, mục đích và phạm vi, không chỉ theo tên xuất hiện trên lượt.

### 11.2. Dữ liệu nhật ký đủ đối chiếu

Một sự kiện quan trọng nên thể hiện:

- Đối tượng bị tác động và hành động được yêu cầu.
- Người hoặc dịch vụ thao tác; người được đại diện nếu có.
- Thời gian sự việc, thời gian ghi và thời gian xác nhận nếu khác nhau.
- Nguồn quyết định, nguồn bản tin và khóa liên kết yêu cầu.
- Phiên bản trước/sau hoặc tham chiếu tới các phiên bản đó.
- Lý do điều chỉnh, kết quả chấp nhận/từ chối và căn cứ liên quan.

Nhật ký điều chỉnh phải được bảo vệ khỏi thao tác sửa thông thường. Quy định lưu giữ, xuất dữ liệu và khả năng truy cập phải theo chính sách đã được cơ sở xác nhận; bài không đặt ra thời hạn lưu hồ sơ hay yêu cầu pháp lý cụ thể.

Tra cứu [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) cho nhật ký truy cập và sự kiện an ninh, phân biệt với nguồn gốc phiên bản ở `Provenance`. Nhật ký thao tác không thay cho xác nhận đã đến hoặc đã nhận vai trò; nhiều hệ thống cùng ghi một hoạt động kiểm toán cũng không có nghĩa có nhiều lần chuyển thực tế.

Thông báo nhắc xác nhận chỉ cần mã lượt theo quy tắc hiển thị, bước đang chờ và liên kết tới màn hình có kiểm soát quyền. Không đưa dữ liệu kết quả, thông tin bảo hiểm chi tiết hoặc toàn bộ định danh người bệnh vào thông báo rộng.

## 12. Giao diện và báo cáo phục vụ đối chiếu

### 12.1. Bảng hiện tại phải đọc được mức chắc chắn

Một hàng hiển thị có thể gồm:

```text
Lượt: ENC-SIM-041
Vị trí: P-B, đã xác nhận đến lúc 08:27
Đầu mối vận hành: U-A, hiệu lực từ 08:00
Bàn giao OP_OWNER: đang chờ U-B xác nhận
Yêu cầu chuyển vị trí: TR-SIM-016, đã nhận
Lần cập nhật dữ liệu: 08:27:10 +07:00
```

Trạng thái này hoàn toàn hợp lệ tại 08:28 trong ca giả lập. Nếu chỉ hiển thị “P-B / U-B”, giao diện đã biến dự kiến phân công thành thực tế.

Dòng thời gian nên cho phép xem các lớp riêng: vị trí, phân công, xác nhận, ngoại lệ, điều chỉnh. Người dùng cần thấy bản ghi đã được hiệu chỉnh và thời điểm hiệu chỉnh, nhưng không cần nhìn toàn bộ chi tiết nhạy cảm ngoài quyền của mình.

### 12.2. Định nghĩa chỉ số trước khi đếm

- **Số lần chuyển vị trí hoàn tất:** đếm yêu cầu có sự kiện nhận hợp lệ theo định nghĩa đã chọn; không đếm bản tin lặp hay mỗi dòng xác nhận như một lần chuyển.
- **Yêu cầu chuyển đang chờ:** nêu rõ chờ chấp nhận, chờ rời hay chờ nhận; không gộp các bước rồi gọi chung là chưa xử lý.
- **Bàn giao đầu mối đang chờ:** độc lập với trạng thái chuyển vị trí.
- **Thời gian hiện diện tại phòng:** cộng các khoảng hiện diện hợp lệ; không cộng thời gian đang chuyển hoặc thời gian chỉ có kế hoạch.
- **Thời gian giữ vai trò:** tính theo phân công có hiệu lực; không coi là thời gian thực hiện dịch vụ hay thời gian làm việc trực tiếp.
- **Số lần điều chỉnh:** phân biệt điều chỉnh được duyệt, bị từ chối và bản ghi gốc; không tính việc sửa sai như một lần di chuyển.

Báo cáo phải nêu thời điểm chốt dữ liệu và cách xử lý dữ liệu ghi nhận muộn. Khi một khoảng chưa kết thúc, cần cho biết phép tính đang tính đến thời điểm nào, thay vì cộng một giá trị không có mốc chốt.

## 13. Các tình huống kiểm chứng yêu cầu

| Tình huống | Đầu vào hoặc hành động | Kết quả quan sát cần đạt |
|---|---|---|
| Có kế hoạch nhưng chưa chuyển | Tạo yêu cầu tới `P-B` | Vị trí xác nhận vẫn là `P-A`; đích dự kiến hiển thị riêng |
| Đang chuyển | Xác nhận rời `P-A`, chưa có xác nhận đến | Không báo đang hiện diện tại `P-B`; giữ trạng thái đang chuyển |
| Đến trước khi nhận vai trò | Nhận tại `P-B` lúc 08:27, `U-B` nhận vai trò lúc 08:29 | Tại 08:28, vị trí `P-B`, đầu mối `U-A` |
| Biên bàn giao | Truy vấn đúng 08:29 | Chỉ `U-B` có hiệu lực ở vai trò độc quyền theo quy tắc khoảng nửa mở |
| Bản tin lặp | Gửi lại cùng sự kiện đến | Không có khoảng vị trí hoặc lần chuyển mới |
| Bản tin mâu thuẫn | Cùng mã sự kiện, khác phòng | Có trạng thái xung đột và thông tin đối chiếu; không ghi đè im lặng |
| Cập nhật trên dữ liệu cũ | Hai xác nhận người nhận từ cùng phiên bản | Phát hiện xung đột; không tạo hai đầu mối chính cùng hiệu lực |
| Sửa mốc có căn cứ | Duyệt 09:10 thành 09:07, ghi lúc 09:20 | Có bản trước/sau, lý do, người xác nhận; số phút được tính lại theo phiên bản |
| Sửa mốc vô lý | Đề nghị giờ rời trước giờ đến | Không dùng đề nghị làm lịch sử hợp lệ; giữ dấu vết kết quả xử lý |
| Không đủ quyền | Người xem bảng điều phối thử sửa lịch sử | Bị từ chối theo quyền, không thay dữ liệu nghiệp vụ |
| Hủy dịch vụ đã thu | Duyệt hủy và tạo hoàn theo ca mô phỏng | Theo dõi khoản hoàn độc lập; không xóa lịch sử phòng hoặc phân công |
| Gộp hồ sơ được duyệt | Cập nhật quy chiếu danh tính | Giữ mã lượt, nguồn gốc liên kết và lịch sử người xác nhận |

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một ô “phòng” cho cả dự kiến và thực tế | Người xem hiểu nhầm lượt đã đến | Sai: có yêu cầu là hiện `P-B`. Đúng: giữ `P-A` là vị trí đã xác nhận, đặt `P-B` ở cột đích dự kiến |
| Đổi phòng kéo theo đổi người | Gán trách nhiệm chưa được nhận | Tách sự kiện vị trí và xác nhận phân công; tại 08:28 phải hiển thị `P-B / U-A`, bàn giao `U-B` còn chờ |
| Người thao tác được coi là người phụ trách | Sai lịch sử trách nhiệm vì nhập hộ bị coi là nhận bàn giao | Lưu riêng `recorded_by`, `person_id`, `confirmed_by` và người được đại diện; chỉ mở phân công theo xác nhận hợp lệ |
| Ghi đè người hoặc giờ cũ | Không thể giải thích báo cáo trước đây | Giữ giờ rời cũ 09:10, giờ hiệu chỉnh 09:07, thời điểm ghi 09:20 và căn cứ; cho truy vấn bản chốt 09:15 |
| Lấy bản tin cuối cùng làm sự thật | Che mất các nguồn xung đột | Đối chiếu khóa nguồn, nội dung và phiên bản; cùng mã nhưng khác phòng phải chờ xử lý xung đột, không cập nhật như bản tin lặp |
| Bắt mọi vai trò chỉ có một người | Chặn vai trò phối hợp hợp lệ | Áp dụng độc quyền cho `OP_OWNER` ở phạm vi toàn lượt trong ví dụ; cho phép các vai trò phối hợp theo quy tắc riêng |
| Dùng thời lượng phân công để tính công trực tiếp | Số liệu bị diễn giải vượt ý nghĩa | Đặt tên “thời lượng giữ vai trò trong lượt”; không gọi 41 phút của `U-B` là 41 phút làm việc trực tiếp hoặc dùng tự động tính công |
| Gộp hồ sơ rồi gộp luôn lượt | Trộn hai hành trình và các khoản thu | Giữ mã lượt và chứng từ độc lập; gộp được duyệt chỉ cập nhật quy chiếu danh tính, giữ liên kết gốc và người xác nhận |
| Cho phép sửa quá khứ bằng quyền cập nhật hiện tại | Lịch sử bị thay đổi không kiểm soát | Tách quyền tạo chuyển mới khỏi quyền điều chỉnh; chặn tài khoản chỉ có quyền xem/tạo yêu cầu khi sửa giờ rời quá khứ, ghi kết quả từ chối |
| Phòng mới tự trở thành bên chịu phí | Sai trách nhiệm tài chính | Không dùng thay đổi phòng để đổi bên chịu; ca hủy 300.000 đồng phải xử lý riêng khoản người bệnh 100.000 đồng đã thu và đề nghị bảo hiểm 200.000 đồng chưa thu |

## Bài thực hành

Các bài là **bốn ca độc lập**, không cộng chung dữ liệu hoặc lấy kết quả của bài trước làm đầu vào bài sau. Tất cả mốc dùng ngày mô phỏng 18/06/2026, múi giờ `+07:00`; các phòng và người đều đã được cơ sở mô phỏng quyết định, không yêu cầu người học lựa chọn cách bố trí thực tế.

### Bài 1. Đọc đúng một hàng điều phối

`ENC-SIM-061` đã được xác nhận tại `P-M` từ 13:00, `U-M` giữ `OP_OWNER`. Yêu cầu chuyển tới `P-N` được lập 13:10, dự kiến đến 13:20, bên nhận chấp nhận 13:12. Đến mốc kiểm tra 13:22 chưa có sự kiện rời, đến hoặc nhận vai trò mới; mọi dữ kiện đã nêu đều được lưu ngay.

**Đầu ra:** lập bốn ô vị trí thực tế, đích dự kiến, bước chuyển đang chờ, đầu mối đã nhận tại 13:22; viết một điều kiện Given–When–Then ngăn dùng giờ dự kiến làm giờ đến thực tế.

### Bài 2. Biên bàn giao, sự kiện lặp và cập nhật cũ

`ENC-SIM-062` có `U-N` giữ `OP_OWNER`. Bàn giao đã được phê duyệt sang `U-P` và được xác nhận hiệu lực 13:40, lưu 13:40:05 bằng sự kiện nguồn `SIM-ADT/E-062`; lượt từ phiên bản 17 thành 18. Lúc 13:41 nhận lại cùng khóa và cùng nội dung. Lúc 13:42 nhận cùng khóa nhưng bên nhận là `U-Q`. Một thao tác khác muốn xác nhận bàn giao sang `U-Q` lúc 13:43, vẫn dựa trên phiên bản 17. Từ 13:40 trở đi chưa có xác nhận hợp lệ nào thay thế `U-P`.

**Đầu ra:** xác định đầu mối tại biên 13:40 theo dữ liệu đầy đủ; nêu kết quả riêng cho ba cập nhật đến sau và các trường cần đối chiếu để không tạo hai đầu mối chính. Không quyết định chọn thêm người nhận.

### Bài 3. Đối soát điều chỉnh có phân quyền

`ENC-SIM-063` mở 14:00 tại `P-R`, khép 14:40; đầu mối `U-R` có hiệu lực suốt khoảng lượt mở. Ban đầu giờ rời phòng 14:35 được lưu 14:35:03. Đề nghị sửa giờ rời thành 14:32 được lưu 14:50, chưa được duyệt. Tài khoản `VIEW-063` chỉ có quyền xem bảng điều phối, không có quyền sửa lịch sử hoặc duyệt. Người có quyền duyệt điều chỉnh xác nhận đề nghị lúc 15:00 và hệ thống lưu ngay. Ngoài điều chỉnh đó không có thay đổi vị trí, phân công hoặc tài chính nào khác.

**Đầu ra:** nêu kết quả khi `VIEW-063` thử sửa giờ; tính thời gian hiện diện và chờ khép cho bản chốt dữ liệu 14:45, 14:55 và 15:01; nêu thông tin tối thiểu của hồ sơ điều chỉnh; viết điều kiện chặn một đề nghị khác sửa giờ rời thành 13:59. Không suy ra giảm phí hay hoàn tiền từ số phút giảm.

### Bài 4. Dựng lịch sử theo hai trục thời gian

Một ca độc lập có `ENC-SIM-052`, mở lúc 10:00 cùng ngày mô phỏng. Lượt ở `P-X` từ 10:00; đầu mối vận hành là `U-C`. Cơ sở giả lập đã phê duyệt chuyển tới `P-Y` và phân công `U-D` nhận vai trò `OP_OWNER` sau bàn giao. Quy tắc về vai trò và khoảng thời gian giống ca xuyên suốt.

Dữ kiện:

1. Lập yêu cầu chuyển lúc 10:08, dự kiến đến 10:15.
2. Bên nhận chấp nhận lúc 10:10.
3. Xác nhận rời `P-X` có hiệu lực lúc 10:12, lưu lúc 10:12:05.
4. Xác nhận đến `P-Y` có hiệu lực lúc 10:18, nhưng lưu muộn lúc 10:24.
5. `U-D` xác nhận nhận vai trò có hiệu lực lúc 10:20, lưu lúc 10:20:05.
6. Bản tin đến `P-Y` được gửi lại lúc 10:25 với cùng mã và cùng nội dung.
7. Không có mốc rời `P-Y` hoặc khép lượt trong dữ kiện.

Hãy thực hiện:

- Vẽ riêng dòng vị trí và dòng phân công đến 10:30.
- Xác định trạng thái tại 10:19 theo dữ liệu đầy đủ nhận được sau 10:24.
- Mô tả hệ thống có thể biết gì tại 10:19, trước khi bản tin đến được lưu.
- Tính thời gian hiện diện tại từng phòng và thời gian đang chuyển đến mốc 10:30; ghi rõ khoảng nào vẫn đang mở.
- Viết điều kiện chấp nhận để bản tin lặp không tăng số lần chuyển.
- Nêu dữ liệu tối thiểu cần giữ nếu sau đó có đề nghị sửa giờ đến từ 10:18 thành 10:17.

Không chọn thêm phòng, không phân công thêm người và không bổ sung dữ kiện chuyên môn để giải bài. Mọi dữ liệu còn thiếu phải được ghi là chưa có, thay vì tự suy đoán.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Vị trí thực tế: `P-M`; đích dự kiến: `P-N`; bước đang chờ: xác nhận rời nơi đi, sau khi yêu cầu đã được chấp nhận; đầu mối đã nhận: `U-M`. Given chỉ có yêu cầu được chấp nhận và giờ dự kiến 13:20, When đọc lượt lúc 13:22, Then không tạo khoảng hiện diện `P-N`, giữ vị trí `P-M` và đánh dấu chưa có xác nhận rời/đến. Chấp nhận yêu cầu và trôi qua giờ dự kiến không phải bằng chứng di chuyển.

**Bài 2.** Theo dữ liệu đã đủ, tại đúng 13:40 chỉ `U-P` giữ vai trò: khoảng của `U-N` kết thúc ở 13:40, khoảng của `U-P` bắt đầu cùng mốc. Sự kiện lặp 13:41 được xác nhận đã xử lý, không mở thêm phân công; bản 13:42 là xung đột cùng khóa khác nội dung, không thay `U-P`; thao tác 13:43 dùng phiên bản 17 phải phát hiện đã có phiên bản 18 và yêu cầu đối chiếu, không tự chấp nhận. Cần đối chiếu mã lượt, vai trò/phạm vi, nguồn và mã sự kiện, nội dung, thời điểm hiệu lực, người xác nhận và phiên bản dự kiến. Khóa lặp và kiểm tra phiên bản giải quyết hai dạng lỗi khác nhau, không thay thế cho nhau.

**Bài 3.** Từ chối sửa/duyệt của `VIEW-063`, giữ nguyên dữ liệu nghiệp vụ, có nhật ký quyết định truy cập phù hợp. Bản chốt 14:45 có hiện diện 35 phút, chờ khép 5 phút; bản 14:55 vẫn 35 và 5 vì đề nghị 14:50 chưa được duyệt; bản 15:01 có hiện diện 32 phút, chờ khép 8 phút. Cả ba có tổng lượt mở 40 phút và thời lượng giữ vai trò của `U-R` là 40 phút. Hồ sơ điều chỉnh giữ mã lượt và khoảng vị trí, giờ cũ/mới, mã đề nghị, căn cứ/lý do, người đề nghị, người duyệt, kết quả, thời điểm hiệu lực được sửa, thời điểm ghi đề nghị/phê duyệt và phiên bản liên quan. Given giờ đến 14:00, When đề nghị giờ rời 13:59, Then không dùng đề nghị tạo khoảng hợp lệ vì kết thúc trước bắt đầu; giữ dấu vết xử lý. Không có căn cứ thay phí vì dữ kiện không chứa quyết định hay chính sách điều chỉnh tài chính.

**Bài 4.** Theo dữ liệu đầy đủ nhận được sau 10:24, các dòng thời gian đến 10:30 là:

| Lớp | Khoảng hiệu lực dùng để tính | Phút đến 10:30 |
|---|---|---:|
| Vị trí `P-X` | `[10:00, 10:12)` | 12 |
| Đang chuyển | `[10:12, 10:18)` | 6 |
| Vị trí `P-Y` | Bắt đầu 10:18, chưa có mốc kết thúc; tạm tính đến 10:30 | 12 |
| `OP_OWNER` là `U-C` | `[10:00, 10:20)` | 20 |
| `OP_OWNER` là `U-D` | Bắt đầu 10:20, chưa có mốc kết thúc; tạm tính đến 10:30 | 10 |

Tổng thời gian theo vị trí/trạng thái là 12 + 6 + 12 = 30 phút; tổng phân công là 20 + 10 = 30 phút. Không cộng hai lớp thành 60 phút, không lưu 10:30 làm giờ kết thúc của các khoảng đang mở.

Tại 10:19, dựng lại theo dữ liệu đầy đủ thì lượt đã ở `P-Y`, đầu mối vẫn `U-C` vì `U-D` chỉ nhận hiệu lực 10:20. Nhưng bản xem theo dữ liệu hệ thống đã biết lúc 10:19 chỉ thể hiện đang chuyển, nơi xác nhận gần nhất `P-X`, đầu mối `U-C`: bản tin đến 10:18 chưa được lưu tới 10:24.

Điều kiện chống lặp: Given sự kiện đến đã được chấp nhận và có khóa gồm nguồn cùng mã sự kiện, When nhận lại cùng khóa và cùng nội dung lúc 10:25, Then số lần chuyển hoàn tất vẫn là một và không thêm khoảng `P-Y`; cùng khóa khác nội dung phải đi nhánh xung đột. Với đề nghị sửa giờ đến 10:18 → 10:17, giữ bản trước/sau, căn cứ, người đề nghị/người duyệt theo quyền, thời điểm ghi, mã sự kiện, mã yêu cầu và phiên bản. Chỉ sau kiểm tra và xác nhận hợp lệ mới tính lại: đang chuyển 5 phút, `P-Y` 13 phút tới 10:30; `P-X` và phân công không đổi, vì sửa giờ đến không phải bàn giao người mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quyền tạo yêu cầu chuyển không đủ để chứng minh có quyền sửa mốc đến của một lượt đã khép?
2. Một người xuất hiện là `recorded_by` trong sự kiện nhận lượt có mặc nhiên là đầu mối `OP_OWNER` không? Cần kiểm tra thêm gì?
3. Một chỉ định có phòng thực hiện khác phòng hiện diện đã xác nhận của lượt có nhất thiết là dữ liệu sai không?
4. Vì sao báo cáo giữ vai trò 70 phút và báo cáo hiện diện tại phòng 62 phút trong sản phẩm mẫu vẫn có thể cùng đúng?
5. Vì sao không thể lấy nhật ký an ninh có ba dòng từ ba hệ thống để kết luận lượt đã chuyển ba lần?
6. Gộp hồ sơ hoặc thay kết quả `v1` bằng `v2` ảnh hưởng thế nào tới tác giả dữ liệu và lịch sử phân công trước đó?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Đây là hai hành động có hậu quả khác nhau: tạo kế hoạch tương lai so với sửa lịch sử đã được dùng trong đối soát. Phải kiểm tra quyền điều chỉnh, phạm vi, căn cứ và phê duyệt nếu chính sách yêu cầu; không kế thừa quyền hồi tố từ quyền tạo yêu cầu.
2. Không. `recorded_by` là tác nhân nhập dữ liệu, có thể nhập hộ; cần xem người nhận vai trò, loại vai trò/phạm vi, nguồn quyết định, xác nhận hợp lệ và khoảng hiệu lực. Nếu có đại diện phải giữ cả danh tính người thực hiện lẫn bên được đại diện.
3. Không nhất thiết. Phòng dịch vụ, đích dự kiến và vị trí hiện diện có nghĩa khác nhau. Chỉ kết luận sai sau khi đối chiếu loại vị trí, nguồn và thời gian; không dùng phòng trên chỉ định để tự mở khoảng hiện diện của lượt.
4. Hai phép đo có tập khoảng khác nhau. Phân công kéo dài cả 70 phút; hiện diện tại phòng chỉ có 22 + 40 = 62 phút, còn 5 phút đang chuyển và 3 phút chờ khép. Không biến phần chênh lệch thành thời gian mất dấu hoặc thời gian làm việc trực tiếp.
5. Nhật ký ghi hoạt động của các tác nhân/hệ thống, không phải đơn vị đếm chuyển vị trí. Phải quy về yêu cầu chuyển và sự kiện nhận hợp lệ, chống lặp theo khóa nguồn; nhiều dòng kiểm toán có thể cùng liên quan tới một lần chuyển.
6. Gộp được duyệt thay quy chiếu danh tính nhưng không tự gộp lượt hoặc xóa liên kết gốc. Thay kết quả phải giữ nguồn gốc từng phiên bản; không đổi tác giả `v1` hoặc người đã xác nhận sự kiện cũ sang đầu mối hiện tại. Quyền xem phiên bản vẫn được kiểm tra riêng.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ mã lượt, hồ sơ, lịch hẹn, chỉ định và kết quả; không dùng chung một định danh cho các đối tượng này.
- [ ] Hiển thị riêng vị trí đã xác nhận, vị trí gần nhất và đích dự kiến; không tự tạo giờ đến từ giờ dự kiến.
- [ ] Mỗi yêu cầu chuyển có nguồn quyết định hợp lệ và các mốc chấp nhận, rời, đến được ghi riêng.
- [ ] Mỗi phân công có vai trò, phạm vi, người nhận, nguồn xác nhận và khoảng hiệu lực; người nhập hộ không bị coi là người nhận vai trò.
- [ ] Kiểm thử trạng thái đã đến phòng nhưng chưa nhận vai trò, cùng quy tắc biên nửa mở tại thời điểm bàn giao.
- [ ] Giữ thời gian hiệu lực, thời gian ghi, ngày/múi giờ và thời điểm chốt dữ liệu để tái dựng báo cáo trước/sau điều chỉnh.
- [ ] Chặn khoảng âm và vị trí/vai trò độc quyền chồng nhau; giữ xung đột chờ đối chiếu thay vì tự chọn bản tin cuối.
- [ ] Kiểm thử cùng khóa cùng nội dung, cùng khóa khác nội dung và hai cập nhật dùng cùng phiên bản; không tăng số lần chuyển hoặc số đầu mối chính sai.
- [ ] Tách quyền xem, xác nhận, nhập hộ, sửa quá khứ, duyệt và đọc nhật ký; kiểm thử từ chối không làm lộ nội dung kết quả ngoài quyền.
- [ ] Đối chiếu ca mẫu: 22 + 5 + 40 + 3 = 70 phút; hiện diện 62 phút; giữ vai trò 29 + 41 = 70 phút, không dùng các giá trị này tự tính công hay tính phí.
- [ ] Kiểm thử gộp hồ sơ có phê duyệt, hủy dịch vụ đã thu và kết quả đổi phiên bản mà không xóa lịch sử vị trí/phân công; phân biệt cần hoàn với đã hoàn.
- [ ] Giới hạn nội dung ở ghi nhận quyết định vận hành với dữ liệu giả lập; không suy ra lựa chọn phòng, bố trí nhân lực hoặc quyết định chẩn đoán/điều trị thực tế.

## Kết luận

Theo dõi phòng và nhân sự phụ trách là bài toán giữ đúng **đối tượng, phạm vi, xác nhận và thời gian**. Mỗi vị trí thực tế cần có căn cứ; mỗi phân công cần có vai trò; mỗi bàn giao cần biết ai đã nhận điều gì; mỗi điều chỉnh phải tái dựng được trước và sau. Khi các lớp ấy được tách rõ, hệ thống mới giải thích được một lượt đang ở đâu, ai đang giữ vai trò nào và dữ liệu đó đã hình thành ra sao, mà không tự đưa ra quyết định bố trí nhân lực hay quyết định chuyên môn.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu theo **FHIR R4, bản 4.0.1** để giữ nhất quán phiên bản. Đây là nguồn tra cứu mô hình thông tin và truy vết, không quy định quy trình chuyển phòng, phân quyền địa phương hay chính sách viện phí của ví dụ.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra cứu ranh giới với `Appointment`, các trường `participant.type`, `participant.period`, `participant.individual`, `location.status` và `location.period` để đối chiếu người tham gia và vị trí theo thời gian.
2. [HL7 FHIR R4 — PractitionerRole](https://hl7.org/fhir/R4/practitionerrole.html): tra cứu vai trò trong tổ chức và thời hạn của vai trò; phân biệt phạm vi này với một phân công hoặc xác nhận bàn giao của lượt cụ thể.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc của phiên bản dữ liệu, tác nhân, tham chiếu đích và sự khác nhau giữa `occurred[x]` với `recorded`, phục vụ phân tích sửa sai có lưu vết.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu tác nhân, đối tượng, thời điểm ghi và kết quả của sự kiện kiểm toán; phân biệt nhật ký an ninh với lịch sử nghiệp vụ và nguồn gốc phiên bản.
