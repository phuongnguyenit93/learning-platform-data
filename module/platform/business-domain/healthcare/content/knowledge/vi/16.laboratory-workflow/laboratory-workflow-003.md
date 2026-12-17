# Phân biệt mẫu, vật chứa và nhóm xét nghiệm sử dụng cùng mẫu

> **Trọng tâm bài học:** Phân biệt định danh bản ghi mẫu, bản ghi vật chứa, lần nhóm yêu cầu và các quan hệ đã được xác nhận để đếm đúng đối tượng, không đếm nhầm bản in hay phiên bản thành dịch vụ mới. **Nguyên tắc cốt lõi:** Loại ID, nguồn cấp mã, phiên bản và căn cứ xác nhận phải đi cùng từng liên kết; cùng nhóm không tự tạo quyền dùng chung, quyền xem kết quả hoặc nghĩa vụ thu thêm.

## Mục tiêu học tập

- Phân biệt mã bản ghi mẫu, mã bản ghi vật chứa, mã nhóm danh mục, lần nhóm được yêu cầu và mã bản in.
- Lập các bảng quan hệ có nguồn và phiên bản mà không nhân bản đối tượng chỉ vì có thêm một yêu cầu cùng tham chiếu.
- Chỉ rõ điều đã được xác nhận, điều mới được đề nghị và người giữ việc khi xuất hiện mã sai loại hoặc liên kết xung đột.
- Đếm số yêu cầu, đối tượng, quan hệ và phiên bản theo đúng mục đích báo cáo.
- Đối chiếu phần tiền của từng bên mà không dùng số vật chứa, số nhóm hoặc số bản kết quả làm căn cứ tính thêm phí.

## 1. Phạm vi: phân biệt bản ghi và quan hệ, không học nghiệp vụ kỹ thuật

Trong hệ thống vận hành y tế, người dùng có thể nói “một mẫu”, “một vật chứa”, “một nhóm xét nghiệm” hoặc “một phiếu” để chỉ cùng phần thông tin đang nhìn thấy. Nhưng những tên gọi ấy không trả lời cùng một câu hỏi. Nếu BA thiết kế một mã chung cho tất cả, phần mềm dễ nối nhầm yêu cầu với đầu ra, đếm bản in thành đối tượng mới hoặc nhân nghĩa vụ viện phí theo số quan hệ dữ liệu.

Bài thuộc chương **Luồng xét nghiệm** của `BUSINESS_DOMAIN_HEALTHCARE`, vận dụng nền tảng đã có trong `BUSINESS_ANALYSIS` vào chuỗi lịch hẹn → tiếp nhận → lượt khám → chỉ định → đối chiếu liên kết → kết quả và viện phí/bảo hiểm. Trọng tâm là ranh giới định danh, phiên bản, quan hệ, quyền và trách nhiệm xử lý ngoại lệ, không trình bày lại phương pháp BA tổng quát.

> **Giới hạn bắt buộc:** Toàn bộ ví dụ dùng thẻ, mã vật chứa, nhóm yêu cầu, sự kiện và số tiền **giả lập phi sinh học**. “Mẫu” và “vật chứa” trong các bảng dưới đây chỉ là tên loại bản ghi. Bài không mô tả vật liệu thật, loại vật chứa kỹ thuật, tiêu chí tương thích, hoạt động lấy, chia, lưu giữ, xử lý hoặc vận chuyển mẫu; không đưa thông số, quy trình xét nghiệm, chẩn đoán hay điều trị. Mọi quan hệ đòi hỏi xác nhận chuyên môn đều được coi là **đầu vào đã được người có thẩm quyền xác nhận sẵn**, không do phần mềm trong bài suy luận.

Sản phẩm BA cần bàn giao là một mô hình dữ liệu nghiệp vụ, danh mục sự kiện, ma trận quyền và các tình huống kiểm chứng. Không dùng bài này để xác lập điều kiện kỹ thuật cho một quy trình thực tế.

## 2. Một chuỗi vận hành có nhiều loại mã

### 2.1. Mỗi đối tượng trả lời một câu hỏi

| Đối tượng | Câu hỏi nghiệp vụ | Mã giả lập | Không được suy ra từ đối tượng này |
|---|---|---|---|
| Hồ sơ người bệnh | Thông tin đang được quản lý theo định danh nào? | `HS-M3` | Hai hồ sơ cùng tên là một người |
| Lịch hẹn | Khung phục vụ nào đã được bố trí? | `LH-M3` | Đã có lượt thực tế hoặc đã hoàn thành dịch vụ |
| Lượt khám | Yêu cầu phát sinh trong ngữ cảnh phục vụ nào? | `LK-M3` | Tất cả yêu cầu của lượt có cùng trạng thái |
| Chỉ định/yêu cầu dịch vụ | Phạm vi nào đã được người có thẩm quyền xác nhận? | `YC-M31` | Đã có liên kết mẫu hoặc đầu ra |
| Phiếu điều phối | Các yêu cầu nào được trình bày cùng nhau ở một phiên bản? | `PH-M3/v1` | Mọi dòng trên phiếu phải dùng cùng một bản ghi mẫu |
| Bản ghi mẫu | Đối tượng tham chiếu nào đang được các yêu cầu sử dụng theo căn cứ đã xác nhận? | `MAU-M31` | Một bản ghi tương ứng một dòng phí hay một nhóm yêu cầu |
| Bản ghi vật chứa | Định danh quản trị nào được liên kết với bản ghi mẫu trong phạm vi đã xác nhận? | `VC-M31` | Mã vật chứa có thể điền vào trường mã mẫu |
| Nhóm được yêu cầu | Những dòng yêu cầu nào thuộc một lần nhóm cụ thể? | `NHOM-YC-M31/v1` | Trạng thái thành viên giống nhau hoặc toàn bộ cùng tham chiếu một mẫu |
| Bản kết quả | Tài liệu nào được phát hành và đang tham chiếu những nguồn nào? | `KQ-M31/v1` | Có thêm phiên bản là có thêm lần dịch vụ |
| Chứng từ tài chính | Nghĩa vụ hoặc dòng tiền nào đã được ghi nhận? | `THU-M3`, `HOAN-M3` | Một thay đổi liên kết hành chính tự tạo quyền thu hay hoàn |

Các mã chỉ có ý nghĩa trong **loại đối tượng và không gian cấp mã** của chúng. Tiền tố dễ đọc giúp người học theo dõi ca, nhưng hệ thống không được dựa riêng vào ký tự đầu để xác định loại. Một bên tích hợp có thể dùng cùng chuỗi `0031` cho cả mã mẫu và mã vật chứa; đó vẫn là hai khóa thuộc hai loại khác nhau.

### 2.2. Tách khóa nội bộ và mã dùng khi trao đổi

Một bản ghi nên giữ tối thiểu:

- Định danh nội bộ ổn định của đối tượng.
- Loại đối tượng: mẫu, vật chứa, nhóm hay yêu cầu.
- Hệ thống hoặc cơ sở cấp mã.
- Giá trị mã trao đổi do nguồn đó cấp.
- Phiên bản đối tượng khi cần đối chiếu.
- Trạng thái và khoảng hiệu lực của ánh xạ.

Ví dụ `NGUON-A / SAMPLE-REGISTRY / 0031` khác `NGUON-B / SAMPLE-REGISTRY / 0031`, và cũng khác `NGUON-A / CONTAINER-REGISTRY / 0031`. Chưa có quyết định đối chiếu hợp lệ thì không tự gộp ba mã vì cùng phần số.

Nếu người dùng quét một chuỗi có thể thuộc nhiều loại, giao diện cần yêu cầu xác định ngữ cảnh hoặc mở ngoại lệ mã chưa rõ. Không thử tất cả các bảng rồi chọn bản ghi đầu tiên tìm thấy.

## 3. “Nhóm xét nghiệm” có ít nhất ba nghĩa về dữ liệu

### 3.1. Nhóm trong danh mục

Nhóm danh mục là **mẫu cấu hình** có mã và phiên bản. Trong ca học tập, `NG-DEMO/v3` liệt kê hai mã dịch vụ trừu tượng `DV-A` và `DV-B`. Danh mục không chứa mã người bệnh, lượt cụ thể, bằng chứng thực hiện hay chứng từ thu.

Khi nhóm đổi sang `v4`, các lần yêu cầu đã được xác nhận theo `v3` không tự thay thành viên. Cần giữ ảnh chụp thành viên, phiên bản danh mục và căn cứ cho những thay đổi phát sinh sau đó.

### 3.2. Một lần nhóm được yêu cầu

`NHOM-YC-M31/v1` là một lần nhóm cụ thể thuộc `LK-M3`, tham chiếu `NG-DEMO/v3`, với hai dòng `YC-M31` và `YC-M32`. Nó không phải chính mã danh mục `NG-DEMO`.

Thông tin cần có gồm:

- Mã lần nhóm, lượt và chủ thể liên quan.
- Mã cùng phiên bản nhóm danh mục làm căn cứ.
- Danh sách dòng yêu cầu đã được chốt.
- Phạm vi thay đổi, người xác nhận và phiên bản hiện hành.
- Quy tắc tổng hợp trạng thái được cơ sở chấp thuận cho mô hình.

Nếu một dòng bị hủy, bản chụp ban đầu vẫn cho biết nó từng nằm trong nhóm. Góc nhìn hiện hành thể hiện rõ thành viên còn hiệu lực và thành viên đã hủy, không xóa dấu vết để nhóm “trông như chưa từng có dòng đó”.

### 3.3. Nhóm hiển thị trên bản kết quả

Một tài liệu có thể trình bày nhiều mục dưới cùng tiêu đề. Việc trình bày chung không chứng minh các mục là một yêu cầu, dùng cùng bản ghi mẫu hoặc có chung căn cứ tính phí.

Ngược lại, hai tài liệu khác nhau có thể cùng tham chiếu một bản ghi mẫu đã được xác nhận. Đó là quan hệ tham chiếu; không phải lý do tạo thêm bản ghi mẫu hoặc thêm phí.

Khi tham khảo [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html), BA có thể đối chiếu sự phân biệt giữa bản báo cáo, yêu cầu liên quan và các thành phần kết quả. Bài này chỉ sử dụng ý nghĩa tổ chức thông tin, không đọc hay diễn giải nội dung chuyên môn.

## 4. Quan hệ nào cần mô hình riêng?

### 4.1. Đừng nhét tất cả vào một cột mã

Ba quan hệ nghiệp vụ khác nhau phải được quản lý độc lập:

1. **Thành viên nhóm:** dòng yêu cầu nào thuộc lần nhóm nào, tại phiên bản nào?
2. **Sử dụng bản ghi mẫu:** dòng yêu cầu nào được xác nhận tham chiếu bản ghi mẫu nào?
3. **Liên kết vật chứa:** bản ghi vật chứa nào đang được xác nhận liên kết với bản ghi mẫu nào trong phạm vi dữ liệu đã duyệt?

Trong mô hình học tập, các quan hệ có mã riêng vì chính quan hệ có thể ở trạng thái đề nghị, được xác nhận, bị thay thế hoặc bị ghi nhận sai. Chỉ lưu một mảng mã trên màn hình không đủ để biết ai đã xác nhận từng liên kết.

### 4.2. Bội số là chính sách dữ liệu phải được xác nhận

| Quan hệ | Khả năng mô hình cần biểu diễn | Giới hạn của ví dụ |
|---|---|---|
| Lần nhóm → dòng yêu cầu | Một lần nhóm có nhiều dòng | Thành viên ca chính được chốt theo một bản danh mục |
| Dòng yêu cầu ↔ bản ghi mẫu | Có thể cần nhiều quan hệ có phạm vi riêng | Ca chính có hai dòng cùng tham chiếu `MAU-M31`, dựa trên đầu vào được duyệt |
| Bản ghi mẫu ↔ bản ghi vật chứa | Không ép hai loại ID thành một | Ca chính chỉ có một liên kết hiện hành được xác nhận cho `MAU-M31` |
| Yêu cầu ↔ bản kết quả | Bản kết quả có thể tham chiếu các yêu cầu đã xác định | Ca chính giữ hai tài liệu, một tài liệu có hai phiên bản |
| Đối tượng → bản in nhãn | Nhiều lần in có thể cùng tham chiếu một ID | In lại không làm tăng số mẫu hoặc vật chứa |

Bảng nói về **khả năng biểu diễn quan hệ**, không khẳng định một cấu hình quan hệ được phép dùng cho một dịch vụ thực tế. Bài không cung cấp quy tắc để quyết định dùng chung. BA chỉ yêu cầu nguồn có thẩm quyền cung cấp đúng quan hệ được xác nhận và phiên bản căn cứ.

Không mở rộng mù quáng từ ca chính thành “một mẫu luôn chỉ có một vật chứa” hoặc “mọi dòng cùng nhóm luôn dùng chung mẫu”. Nếu cơ sở cần cấu trúc khác, phải có đặc tả dữ liệu, căn cứ và tiêu chí kiểm chứng tương ứng; không suy từ cách đánh số.

### 4.3. Sơ đồ đường truy vết

```mermaid
flowchart LR
    HS[Hồ sơ giả lập] --> LK[Lượt phục vụ]
    LK --> PH[Phiếu điều phối có phiên bản]
    PH --> YC[Dòng yêu cầu]
    DM[Nhóm danh mục có phiên bản] --> GN[Lần nhóm được yêu cầu]
    GN --> TV[Quan hệ thành viên]
    TV --> YC
    YC --> SD[Quan hệ sử dụng đã xác nhận]
    SD --> MR[Bản ghi mẫu]
    MR --> LKVC[Quan hệ vật chứa đã xác nhận]
    LKVC --> VC[Bản ghi vật chứa]
    IN[Lần in nhãn] --> VC
    KQ[Bản kết quả có phiên bản] --> YC
    KQ --> MR
    CP[Dòng phí có căn cứ] --> YC
```

Sơ đồ chỉ mô tả liên kết bản ghi. Mũi tên không đại diện một thao tác vật lý, một quy trình xét nghiệm hoặc thứ tự bắt buộc của hoạt động chuyên môn. Tài chính tham chiếu yêu cầu và căn cứ được duyệt; không tính phí bằng cách đếm các đường nối trên sơ đồ.

## 5. Bộ dữ liệu tối thiểu để BA đặc tả rõ

### 5.1. Dữ liệu đối tượng và dữ liệu quan hệ

| Bảng nghiệp vụ | Trường chính | Câu hỏi kiểm chứng |
|---|---|---|
| Bản ghi mẫu | ID nội bộ, mã nguồn, chủ thể/lượt được phép tham chiếu, phiên bản, trạng thái | Đúng đối tượng theo nguồn nào? |
| Bản ghi vật chứa | ID nội bộ, mã nguồn, phiên bản, trạng thái quản trị | Mã này thuộc loại vật chứa, không phải mẫu, đúng không? |
| Quan hệ mẫu–vật chứa | ID quan hệ, hai đầu, phạm vi, căn cứ, phiên bản, người xác nhận, hiệu lực | Ai đã xác nhận cặp nào, còn hiệu lực không? |
| Nhóm danh mục | Mã, phiên bản, tập mã dịch vụ trừu tượng, hiệu lực | Cấu hình dùng khi yêu cầu được chốt là bản nào? |
| Lần nhóm yêu cầu | ID, lượt, nhóm danh mục/phiên bản, phiên bản lần nhóm | Nhóm này thuộc trường hợp cụ thể nào? |
| Thành viên nhóm | ID quan hệ, ID nhóm, ID dòng, trạng thái, phiên bản | Dòng này còn hiệu lực trong ảnh chụp nào? |
| Quan hệ yêu cầu–mẫu | ID quan hệ, ID dòng, ID mẫu, phạm vi được duyệt, nguồn xác nhận, phiên bản, trạng thái | Cùng tham chiếu có căn cứ hay chỉ do người nhập chọn? |
| Lần in | Mã lần in, loại/ID đích, phiên bản, người thao tác, thời điểm, lý do | Đã in lại hay đã tạo đối tượng mới? |

Không sao chép toàn bộ hồ sơ người bệnh, nội dung kết quả hoặc thông tin tài chính vào từng bảng quan hệ. Chỉ lưu tham chiếu và dữ kiện cần cho mục đích đối soát; tra cứu nội dung khác theo quyền.

### 5.2. Một dòng quan hệ mẫu–yêu cầu có thể đọc được

```text
Quan hệ: SD-M32/v1
Dòng yêu cầu: YC-M32/v1
Bản ghi mẫu: NGUON-M / SAMPLE-REGISTRY / MAU-M31
Chủ thể và lượt tham chiếu: HS-M3 / LK-M3
Căn cứ được cung cấp: QD-LK-M31/v1
Người xác nhận quan hệ: ROLE-DATA-CONFIRM-03
Trạng thái: CONFIRMED
Có hiệu lực theo sự kiện: EV-M304
Mã sự kiện nguồn: NGUON-M / EVT-M304
```

Đây là mẫu đọc nghiệp vụ, không phải tài nguyên FHIR hoàn chỉnh và không phải cấu trúc đưa vào vận hành. Các tên trạng thái trong bài là thiết kế của ca giả lập.

Dòng trên chứng minh một liên kết đã được xác nhận. Nó không chứng minh có một hoạt động chuyên môn mới, một bản kết quả đã phát hành hay một khoản phí đã thu.

## 6. Tách trạng thái đối tượng khỏi trạng thái liên kết

Một màn hình chỉ có cờ “đủ mẫu” rất dễ che mất việc chưa được giải quyết. BA cần đặc tả ít nhất bốn trục:

| Trục | Ví dụ trạng thái của mô hình học tập | Không được tự kéo theo |
|---|---|---|
| Bản ghi đối tượng | Dành mã, đã xác nhận dữ liệu, cần xác minh, ghi nhận nhầm | Mọi quan hệ tới nó đều hợp lệ |
| Quan hệ sử dụng | Đề nghị, chờ căn cứ, đã xác nhận, bị thay thế, ghi nhận sai | Dòng yêu cầu đã hoàn tất |
| Thành viên nhóm | Đang hiệu lực, được đề nghị rút, đã rút có căn cứ | Tất cả thành viên còn lại đổi trạng thái |
| Yêu cầu/đầu ra/tài chính | Theo vòng đời riêng từng đối tượng | Một trục hoàn thành nghĩa là các trục khác hoàn thành |

Ví dụ `MAU-M31` đã xác nhận dữ liệu, `YC-M31` có liên kết xác nhận, còn `YC-M32` mới ở trạng thái chờ căn cứ. Màn hình không được hiển thị cả nhóm “đã liên kết đủ” chỉ vì nhìn thấy một bản ghi mẫu.

Nếu một quan hệ bị tranh chấp, việc cần làm là ghi ngoại lệ, xác định phạm vi hiển thị/đồng bộ bị ảnh hưởng và giao đúng người xác minh. Không tự đánh dấu cả vật chứa hoặc mọi yêu cầu khác là không hợp lệ khi chưa có căn cứ cho phạm vi ấy.

## 7. Luồng quản trị liên kết và các điểm kiểm soát

### 7.1. Tiếp nhận đề nghị

Đề nghị phải có loại ID, nguồn cấp mã, dòng yêu cầu và phiên bản. Một sự kiện chỉ mang chuỗi mã không rõ loại chưa đủ để xác nhận.

Tại bước này cần xác định:

- Người gửi có quyền gửi đề nghị cho dòng và lượt đang xét không?
- Mã hai đầu tồn tại trong đúng loại dữ liệu và không bị thay thế chưa?
- Tham chiếu chủ thể/lượt có mâu thuẫn theo ánh xạ định danh đã được duyệt không?
- Đề nghị thuộc lần gửi lại hay là thay đổi nội dung mới?
- Căn cứ thẩm quyền có đúng phạm vi và phiên bản không?

Không dùng kiểm tra hành chính để tự suy ra sự phù hợp chuyên môn của quan hệ. Nếu thiếu căn cứ đã được xác nhận, trạng thái là chờ người có thẩm quyền bổ sung; không chọn quan hệ dựa trên tên nhóm.

### 7.2. Xác nhận theo đúng phạm vi

Người xác nhận xem cặp ID, dòng yêu cầu, bản căn cứ và phiên bản hiện hành. Khi xác nhận thành công, hệ thống ghi một sự kiện có thể truy vết và thể hiện rõ quan hệ mới có hiệu lực từ mốc nào.

Nếu tại cùng thời điểm đã có quan hệ độc quyền khác cho cùng phạm vi theo cấu hình ca, không ghi cả hai là hiện hành. Giữ đề nghị mới trong hàng đợi xung đột, cho biết quan hệ đang hiệu lực và người chịu trách nhiệm xử lý. Quy tắc này là kiểm soát dữ liệu, không phải đánh giá vật phẩm thật.

### 7.3. Nhận lại sự kiện

Một sự kiện nguồn đã xử lý được nhận lại thì trả kết quả của sự kiện cũ và thêm dấu vết nhận lại. Không tạo thêm mẫu, vật chứa, quan hệ hoặc phí.

Nếu cùng mã sự kiện nhưng nội dung đổi, ghi ngoại lệ xung đột nội dung. Không ghi đè âm thầm và cũng không coi là một dịch vụ mới. Người có quyền cần xác định đây là lỗi nguồn hay một yêu cầu thay đổi phải có mã/phiên bản mới.

### 7.4. Sửa liên kết đã xác nhận

Một đề nghị sửa phải chỉ ra quan hệ nào bị ảnh hưởng, căn cứ sửa và các đầu ra đã tham chiếu. Không xóa dòng cũ. Giữ bản trước, tạo bản thay thế hoặc sự kiện điều chỉnh, ghi người duyệt và mốc hiệu lực.

Nếu đã có bản kết quả phát hành tham chiếu liên kết cũ, mở việc cho đơn vị quản lý bản kết quả xác minh. Vai trò quản trị liên kết không tự sửa bản đã phát hành hoặc diễn giải nội dung của nó. Trạng thái tài chính cũng không đổi chỉ vì quan hệ được sửa.

## 8. Sản phẩm mẫu: hai yêu cầu dùng chung một bản ghi đã được xác nhận

### 8.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-M` có hồ sơ `HS-M3`, lịch `LH-M3` và lượt `LK-M3`. Một phiếu điều phối `PH-M3/v1` có ba dòng yêu cầu trừu tượng:

| Dòng | Mã dịch vụ hư cấu | Phí theo quyết định tài chính giả lập | Người bệnh chịu | BH giả lập chịu |
|---|---|---:|---:|---:|
| `YC-M31` | `DV-A` | 300.000 | 120.000 | 180.000 |
| `YC-M32` | `DV-B` | 200.000 | 80.000 | 120.000 |
| `YC-M33` | `DV-C` | 400.000 | 160.000 | 240.000 |
| **Tổng ban đầu** | | **900.000** | **360.000** | **540.000** |

Nhóm `NHOM-YC-M31/v1` tham chiếu danh mục `NG-DEMO/v3`, có `YC-M31` và `YC-M32`. Nhóm `NHOM-YC-M32/v1` tham chiếu danh mục hư cấu khác, có `YC-M33`. Đây là hai lần nhóm riêng, không phải hai bản ghi mẫu.

Nguồn có thẩm quyền đã cung cấp ba căn cứ đầu vào:

1. `QD-VC-M31/v1`: xác nhận quan hệ dữ liệu `MAU-M31` với `VC-M31`.
2. `QD-LK-M31/v1`: xác nhận `YC-M31` và `YC-M32` được tham chiếu `MAU-M31` trong phạm vi ca học tập.
3. `QD-HUY-M33/v1`: sau đó xác nhận hủy `YC-M33`, chưa có hoạt động được ghi nhận cho dòng này; nghĩa vụ phí của dòng về 0 theo chính sách giả lập không có phí hủy.

Bài không giải thích lý do chuyên môn của các căn cứ. Chúng là dữ kiện đã cho để thực hành kiểm tra định danh và thẩm quyền, không phải quyết định do người học đề xuất.

Hai mã `MAU-M32` và `VC-M32` đã được dành trước cho luồng `YC-M33`, nhưng **chưa có quan hệ sử dụng được xác nhận** và **chưa có quan hệ mẫu–vật chứa được xác nhận** cho hai mã này. Dành mã không được tính là một lần thực hiện.

### 8.2. Bảng quan hệ đã chốt

| ID quan hệ | Loại | Hai đầu | Căn cứ | Kết luận hiện hành |
|---|---|---|---|---|
| `VCREL-M31/v1` | Mẫu–vật chứa | `MAU-M31` ↔ `VC-M31` | `QD-VC-M31/v1` | Đã xác nhận |
| `SD-M31/v1` | Yêu cầu–mẫu | `YC-M31/v1` → `MAU-M31` | `QD-LK-M31/v1` | Đã xác nhận |
| `SD-M32/v1` | Yêu cầu–mẫu | `YC-M32/v1` → `MAU-M31` | `QD-LK-M31/v1` | Đã xác nhận |
| `TV-M31/v1` | Thành viên nhóm | `NHOM-YC-M31/v1` → `YC-M31/v1` | Ảnh chụp thành viên đã chốt | Đang hiệu lực |
| `TV-M32/v1` | Thành viên nhóm | `NHOM-YC-M31/v1` → `YC-M32/v1` | Ảnh chụp thành viên đã chốt | Đang hiệu lực |
| `TV-M33/v1` | Thành viên nhóm | `NHOM-YC-M32/v1` → `YC-M33/v1` | Ảnh chụp trước hủy | Giữ lịch sử; đã rút theo quyết định hủy |

Hai dòng sử dụng không tạo thành hai bản ghi `MAU-M31`. Quan hệ vật chứa cũng không thay thế hai quan hệ sử dụng. Nếu chỉ giữ `VCREL-M31`, không thể biết yêu cầu nào đã được phép tham chiếu; nếu chỉ giữ `SD-M31/32`, không thể kết luận điều gì về `VC-M31` khi thiếu căn cứ riêng.

### 8.3. Dòng thời gian hành chính

Mọi mốc giờ dùng cùng ngày giả lập `D`, múi giờ UTC+07:00; chỉ là thời gian của sự kiện dữ liệu.

| Sự kiện | Nội dung | Dữ liệu được cập nhật | Điều không thay đổi |
|---|---|---|---|
| `EV-M301`, 09:00 | Chốt phiếu và thành viên nhóm | 3 yêu cầu, 2 lần nhóm, ảnh chụp danh mục | Chưa suy ra liên kết sử dụng |
| `EV-M302`, 09:05 | Dành hai cặp mã quản trị | Có bản ghi `MAU-M31/32`, `VC-M31/32` ở trạng thái tương ứng | Không tự có 2 quan hệ xác nhận |
| `EV-M303`, 09:10 | Xác nhận `VCREL-M31` từ căn cứ đã cho | Một quan hệ mẫu–vật chứa có hiệu lực | Không tự đóng các dòng yêu cầu |
| `EV-M304`, 09:12 | Xác nhận `SD-M31` và `SD-M32` | Hai quan hệ sử dụng tới cùng `MAU-M31` | Số bản ghi mẫu vẫn là 2 kể cả mã dành trước |
| `EV-M305`, 09:15 | Nhận lại đúng `EV-M304` | Thêm dấu vết nhận lại | Không thêm quan hệ hoặc phí |
| `EV-M306`, 09:20 | Nhận đề nghị điền `VC-M31` vào trường mã mẫu của `YC-M32` | Từ chối sai loại ID, mở ngoại lệ cho nguồn gửi | Giữ `SD-M32` hợp lệ hiện hành |
| `EV-M307`, 09:30 | Áp dụng hủy `YC-M33` theo căn cứ | Ghi trạng thái dòng, thành viên nhóm và yêu cầu xử lý phí | Không hủy hai quan hệ của `MAU-M31` |
| `EV-M308`, 10:00 | Nhận các sự kiện đầu ra đã được nguồn có quyền xác nhận | `KQ-M31/v1`, `KQ-M32/v1`, đúng yêu cầu và `MAU-M31` | Không tạo thêm mẫu từ số tài liệu |
| `EV-M309`, 10:10 | Nguồn phát hành bản `KQ-M32/v2` sửa siêu dữ liệu hành chính | Giữ v1, liên kết thay thế và bản hiện hành v2 | Không có lần dịch vụ hoặc phí mới |

Khi `EV-M306` bị từ chối, đầu mối dữ liệu của nguồn gửi chịu trách nhiệm xác minh và gửi thông tin đúng. Điều phối nội bộ giữ việc theo dõi đến khi có kết luận. Việc từ chối một đề nghị sai không làm biến mất quan hệ đã được xác nhận trước đó.

### 8.4. Kết luận đếm ở cuối ca

| Chỉ tiêu | Kết quả | Phạm vi và cách hiểu |
|---|---:|---|
| Yêu cầu lịch sử | 3 | `YC-M31/32/33`, vẫn giữ dòng đã hủy |
| Yêu cầu không bị hủy | 2 | `YC-M31/32` |
| Lần nhóm lịch sử | 2 | Không dùng số nhóm để suy ra số mẫu |
| Bản ghi mẫu đã dành mã | 2 | Gồm `MAU-M32` chưa có liên kết xác nhận |
| Bản ghi mẫu được tham chiếu bởi quan hệ sử dụng hiện hành | 1 | Chỉ `MAU-M31` |
| Bản ghi vật chứa đã dành mã | 2 | Không chứng minh có hai quan hệ hợp lệ |
| Quan hệ mẫu–vật chứa đã xác nhận hiện hành | 1 | `VCREL-M31` |
| Quan hệ yêu cầu–mẫu đã xác nhận hiện hành | 2 | `SD-M31`, `SD-M32` |
| Tài liệu kết quả | 2 | `KQ-M31`, `KQ-M32` |
| Phiên bản tài liệu lịch sử | 3 | M31 v1; M32 v1 và v2 |

Các con số cùng đúng vì chúng đếm các đối tượng khác nhau. Một báo cáo đặt tên cột chung “Số mẫu: 3” nhưng thực ra đếm phiên bản kết quả là sai ngữ nghĩa dù phép cộng không sai.

### 8.5. Bộ đầu ra bàn giao cuối ca

Sau khi các sự kiện hành chính và giao dịch hoàn ở mục 9 đã được đối soát, bộ sản phẩm BA của ca gồm bảng quan hệ ở mục 8.2, dòng thời gian ở mục 8.3, bảng đếm ở mục 8.4 và bảng chốt sau đây. Đây là mô hình nội bộ phục vụ học tập, không phải hồ sơ chuyên môn hoặc thông điệp FHIR hoàn chỉnh.

| Thành phần bàn giao | Trạng thái/kết quả cuối ca | Bằng chứng và người giữ việc |
|---|---|---|
| Liên kết hiện hành | Hai quan hệ sử dụng tới một ID `MAU-M31`, một quan hệ tới `VC-M31`; cặp mã dành trước M32 không được tính là đã liên kết | `QD-LK-M31/v1`, `QD-VC-M31/v1`; người xác nhận quan hệ quản lý phạm vi |
| Đường truy vết đầu ra | Hai tài liệu, ba phiên bản lịch sử; `KQ-M32/v2` hiện hành, v1 vẫn truy vết được | `EV-M308/309` và nguồn phát hành; không suy ra hoạt động hay phí mới |
| Ngoại lệ sai loại ID | `EX-M306` ghi đề nghị bị từ chối, quan hệ `SD-M32/v1` giữ nguyên; chỉ đóng việc khi có kết luận đối chiếu của nguồn | Nguồn gửi xác minh; điều phối nội bộ theo dõi trạng thái và căn cứ đóng |
| Đối soát nghĩa vụ và tiền | Phí ròng 500.000 = NB 200.000 + BH 300.000; đã hoàn NB 160.000; tiền thuần NB 200.000, còn phải thu BH 300.000 | Điều chỉnh `DC-M33` và xác nhận thành công `HOAN-M3`; viện phí đối soát, không báo tất toán |

Bộ đầu ra còn kèm ma trận quyền ở mục 11 và tiêu chí nghiệm thu ở mục 14. Dữ liệu gửi mỗi bên chỉ gồm phần họ cần và được xem; bảng tổng hợp này không cấp thêm quyền truy cập.

### 8.6. Ba điểm phân tích thiết kế

1. **Cho quan hệ một định danh và lịch sử riêng:** `SD-M31` và `SD-M32` cùng trỏ tới một ID mẫu nhưng có phạm vi xác nhận riêng. Nhờ vậy có thể từ chối đề nghị sai ở `EV-M306` mà vẫn giữ quan hệ hợp lệ và không nhân bản đối tượng; kiểm chứng bằng QT-01/02/03 ở mục 14.
2. **Giữ ảnh chụp nhóm và chuỗi phiên bản đầu ra:** Lần nhóm chốt theo `NG-DEMO/v3` không đổi vì v4 xuất hiện; `KQ-M32/v2` không xóa v1. Lựa chọn này cho phép tái dựng đúng thành viên và tham chiếu tại từng quyết định, thay vì lấy cấu hình mới nhất giải thích dữ liệu cũ; kiểm chứng bằng QT-04/09.
3. **Tách sổ nghĩa vụ, giao dịch và dấu vết nhận lại:** Hủy dòng C tạo điều chỉnh phí có căn cứ, duyệt hoàn chỉ tạo khoản chờ xử lý, còn tiền ra cần chứng từ thành công. Tách ba loại này ngăn vừa hoàn hai lần khi nhận lại thông báo vừa gọi khoản BH chưa trả là đã thu; kiểm chứng bằng QT-06/11/12.

Nhánh ngoại lệ của sản phẩm là `EV-M306`: hệ thống ghi rõ sai loại ID, không tự sửa thành mã mẫu, không thay quan hệ hiện hành và giao nguồn gửi xác minh. Nếu chưa có kết luận thì ngoại lệ vẫn có người theo dõi; phần liên kết hợp lệ và phần tài chính không tự đổi trạng thái để ép ca thành “đã xong”.

## 9. Tài chính: chung bản ghi không đồng nghĩa chung nghĩa vụ

### 9.1. Các giả định của ca

Tài chính đã có ba dòng phí gốc theo bảng ở mục 8.1, tổng 900.000 đồng. Người bệnh đã nộp 360.000, được phân bổ 120.000/80.000/160.000 cho ba dòng. BH giả lập chưa chuyển tiền. Không có khoản ứng trước ngoài phạm vi, thuế, giảm giá, chi phí đối tác hoặc khoản tiền khác.

Chính sách học tập quy định hủy `YC-M33` làm giảm toàn bộ phí dòng 400.000 đồng, gồm phần người bệnh 160.000 và BH 240.000. Không dùng quan hệ `MAU-M31` để tính thêm phí và không hoàn tiền cho BH vì BH chưa nộp.

### 9.2. Sổ nghĩa vụ sau hủy

| Dòng/sự kiện | Phí | Phần người bệnh | Phần BH | Căn cứ |
|---|---:|---:|---:|---|
| Phí gốc `YC-M31` | +300.000 | +120.000 | +180.000 | Quyết định tài chính ca |
| Phí gốc `YC-M32` | +200.000 | +80.000 | +120.000 | Quyết định tài chính ca |
| Phí gốc `YC-M33` | +400.000 | +160.000 | +240.000 | Dòng gốc còn nguyên |
| Điều chỉnh `DC-M33` | -400.000 | -160.000 | -240.000 | Hủy được phê duyệt, tham chiếu dòng gốc |
| **Nghĩa vụ hiện hành** | **500.000** | **200.000** | **300.000** | Không cộng theo số quan hệ |

Dòng giảm nghĩa vụ không phải chứng từ chi hoàn. Người có quyền viện phí lập điều chỉnh; người duyệt hoàn và người thực hiện hoàn chịu trách nhiệm theo quy trình giả lập riêng. Điều phối bản ghi mẫu chỉ chuyển căn cứ cần thiết và theo dõi kết quả, không tự có quyền sửa tiền.

### 9.3. Trước và sau bằng chứng hoàn thành công

| Mốc | Đã thu người bệnh | Đã hoàn thành công | Tiền đang giữ từ người bệnh | Phải thu BH | Phải hoàn người bệnh |
|---|---:|---:|---:|---:|---:|
| Đã giảm phí, mới duyệt hoàn | 360.000 | 0 | 360.000 | 300.000 | 160.000 |
| `HOAN-M3` đã được đối soát thành công | 360.000 | 160.000 | 200.000 | 300.000 | 0 |

Đối chiếu trước hoàn: **500.000 = 360.000 + 300.000 − 160.000**.

Đối chiếu sau hoàn: **500.000 = 200.000 + 300.000**.

Lệnh hoàn đang chờ hoặc mất phản hồi chưa được coi là tiền đã ra. Nếu nhận lại cùng thông báo hoàn thành công, chỉ đối chiếu về giao dịch cũ, không tăng số hoàn thêm lần nữa. Tài khoản vẫn còn phải thu BH 300.000 sau hoàn, không được báo đã thanh toán đủ.

Nếu một đề xuất phí 500.000 được sinh thêm chỉ vì có nhóm `NHOM-YC-M31` bên cạnh hai dòng A/B, phải giữ đề xuất để xác minh. Ca đã tính phí A/B ở từng dòng; thêm 500.000 theo nhóm sẽ tính đôi. Nếu đề xuất chưa ghi sổ thì không tạo bút toán giảm như thể khoản ấy đã được ghi.

## 10. Phiên bản, thay đổi danh mục và ngoại lệ liên kết

### 10.1. Nhóm danh mục đổi nhưng yêu cầu cũ giữ ảnh chụp

Sau ca chính, danh mục `NG-DEMO/v4` thêm `DV-D` trừu tượng. Không được âm thầm đưa một dòng D vào `NHOM-YC-M31/v1`. Trên màn hình cần phân biệt: “danh mục hiện hành v4” với “lần nhóm này được chốt theo v3”.

Nếu có yêu cầu bổ sung hợp lệ, lưu quyết định và phiên bản thay đổi của lần nhóm cùng dòng yêu cầu mới theo quy trình được duyệt. Liên kết sử dụng, đầu ra và phí của dòng mới phải có căn cứ riêng, không thừa hưởng mặc định quan hệ `SD-M31/32`.

### 10.2. Nghi trùng hồ sơ không tự chuyển quan hệ

Nếu `HS-M3` và một hồ sơ khác có thông tin giống nhau, đánh dấu nghi trùng không cho phép đổi chủ thể của `MAU-M31`, yêu cầu hoặc kết quả. Người quản trị định danh cần xác minh và có quyết định ánh xạ hợp lệ; sau đó người có quyền từng phạm vi kiểm tra các liên kết bị ảnh hưởng.

Ngay cả khi đã xác nhận một ánh xạ hồ sơ, lịch sử mã nguồn vẫn được giữ. Không dùng quyết định gộp hồ sơ làm giấy phép tự động chuyển tiền, sửa kết quả đã phát hành hoặc gộp những bản ghi mẫu chỉ vì cùng người.

### 10.3. Đề nghị thay quan hệ chưa phải quan hệ hiện hành

Nguồn gửi đề nghị thay `SD-M32` từ `MAU-M31` sang mã khác. Hệ thống cần giữ hai khái niệm: bản đề nghị đang xác minh và quan hệ đang có hiệu lực. Nếu có quyết định giới hạn sử dụng liên kết cũ trong lúc rà soát, hiển thị phạm vi hạn chế và người phụ trách; không âm thầm làm như đề nghị mới đã được chấp thuận.

Khi quyết định sửa có hiệu lực, ghi quan hệ thay thế, phiên bản, căn cứ, thời điểm và tác động tới các bản đầu ra. Không lấy “bản tin đến sau” làm “bản đúng hơn” khi chưa đối chiếu phiên bản nguồn.

### 10.4. Bản in trùng không đủ chứng minh đối tượng trùng

Hai bản in cùng tham chiếu `VC-M31` có thể là hai lần in hợp lệ cho cùng định danh. Hai mã vật chứa khác nhau cũng chưa đủ chứng minh hai bản ghi mẫu độc lập. Cần đối chiếu loại, nguồn và quan hệ xác nhận.

Mọi đề nghị hợp nhất hoặc đánh dấu ghi nhận nhầm phải do đúng người xử lý theo phạm vi dữ liệu, có lịch sử. Không xóa bản ghi chỉ để số đếm trên báo cáo khớp nhau.

## 11. Quyền truy cập: nhìn thấy ID không có nghĩa được sửa quan hệ

| Vai trò giả lập | Được làm | Không tự có quyền |
|---|---|---|
| Tiếp nhận | Đối chiếu mã hồ sơ/lượt trong phạm vi được giao, mở ngoại lệ định danh | Xác nhận thay người có thẩm quyền hoặc gộp hồ sơ |
| Điều phối dữ liệu | Tập hợp phiếu, dòng và trạng thái đề nghị; theo dõi người xử lý | Tự chấp thuận dùng chung hoặc sửa kết quả đã phát hành |
| Người xác nhận quan hệ | Xác nhận đúng cặp và phạm vi theo căn cứ còn hiệu lực | Thay đổi nội dung quyết định đầu vào hoặc nghĩa vụ viện phí |
| Quản trị danh mục | Duy trì phiên bản cấu hình được phê duyệt | Viết lại ảnh chụp thành viên của lần nhóm cũ |
| Đơn vị phát hành đầu ra | Quản lý tham chiếu/phiên bản đầu ra theo thẩm quyền | Dùng một bản sửa để thu thêm tiền không có căn cứ |
| Viện phí | Đối chiếu dòng phí, phân bổ và chứng từ trong phạm vi được cấp | Đọc toàn bộ nội dung kết quả hoặc tự xác nhận liên kết chuyên môn |
| Người duyệt/chi hoàn | Duyệt hoặc ghi nhận giao dịch theo quyền tách biệt | Coi một yêu cầu hoàn là giao dịch đã thành công |
| Người kiểm tra | Đọc bằng chứng tối thiểu theo phạm vi kiểm tra | Sửa trực tiếp dữ liệu nguồn chỉ để đóng ngoại lệ |

Quyền phải được kiểm tra theo hành động, cơ sở, đối tượng, mục đích và thời hạn tại lúc thao tác. Một vai trò có quyền xem trạng thái `SD-M32` không mặc nhiên được mở nội dung `KQ-M32`.

Bảng kiểm soát gửi viện phí chỉ cần mã lượt, dòng phí/yêu cầu, quyết định liên quan, trạng thái và số tiền cần đối chiếu. Không gửi toàn bộ nhóm tài liệu hoặc nội dung kết quả vì tiện. Nhật ký truy cập cũng không nên sao chép dữ liệu nhạy cảm không cần thiết vào phần mô tả tự do.

## 12. Nhật ký phải tái dựng được cả đối tượng lẫn quan hệ

Một dấu vết chỉ ghi “đã cập nhật mẫu” không đủ. Để điều tra một liên kết sai, cần trả lời:

1. Loại đối tượng hoặc loại quan hệ nào đã đổi?
2. ID nội bộ và mã trao đổi có nguồn là gì?
3. Phiên bản trước và sau, thời điểm hiệu lực và thời điểm hệ thống ghi nhận là gì?
4. Người thao tác, vai trò, phạm vi và căn cứ thẩm quyền nào được áp dụng?
5. Nguồn sự kiện, mã tương quan và lý do thay đổi là gì?
6. Các yêu cầu, đầu ra, nhóm hoặc dòng phí nào cần được kiểm tra lại?
7. Kết quả là được áp dụng, bị từ chối, chờ xác minh hay nhận lại sự kiện cũ?

Giữ riêng lịch sử tạo/sửa bản ghi, lịch sử xác nhận quan hệ và dấu vết truy cập. Chứng từ tiền vẫn là bằng chứng tài chính riêng; một dòng nhật ký “đề nghị hoàn” không thay thế chứng từ hoàn thành công.

[HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html) là nguồn tham khảo cho cách liên hệ một phiên bản tài nguyên với hoạt động, người tham gia và dữ liệu nguồn. Khi cần truy đúng phiên bản, tham chiếu và dấu vết cũng phải đủ để phân biệt các bản; không chỉ ghi tên đối tượng.

Nếu nguồn sự kiện chưa rõ hoặc căn cứ không còn truy xuất được, ngoại lệ cần có chủ sở hữu và hạn rà soát hành chính theo chính sách giả lập. Không lấp chỗ thiếu bằng một xác nhận mặc định.

## 13. Màn hình và báo cáo tránh “một con số cho tất cả”

### 13.1. Hiển thị quan hệ dưới đúng ngữ cảnh

Màn hình lần nhóm có thể trình bày:

```text
Nhóm yêu cầu: NHOM-YC-M31/v1 — chốt theo NG-DEMO/v3
Lượt: LK-M3
YC-M31/v1 -> SD-M31/v1 -> MAU-M31 — đã xác nhận
YC-M32/v1 -> SD-M32/v1 -> MAU-M31 — đã xác nhận
MAU-M31 -> VCREL-M31/v1 -> VC-M31 — đã xác nhận
Ngoại lệ EX-M306: đề nghị nhập sai loại mã; không thay quan hệ hiện hành
```

Đây là góc nhìn tổng hợp cho vai trò có quyền, không phải dữ liệu mở chung. Người dùng cần xem được nguồn/căn cứ và phiên bản tương ứng trong phạm vi được cấp; không cần sao chép mọi nội dung vào mỗi dòng.

### 13.2. Định nghĩa đơn vị đếm trước khi nối dữ liệu

Báo cáo quan hệ dùng một dòng cho một quan hệ. Báo cáo mẫu dùng một dòng cho một ID mẫu trong phạm vi đã chốt. Báo cáo phí dùng một dòng cho một sự kiện tài chính. Không lấy bảng quan hệ n:m để cộng trực tiếp tiền ở phía yêu cầu.

Ví dụ một dòng phí 300.000 đồng được nối với hai lần in và hai phiên bản kết quả sẽ xuất hiện bốn dòng. Nếu cộng cột phí sau nối sẽ sai thành 1.200.000 đồng. Cần tổng hợp hoặc kiểm soát theo khóa nghiệp vụ từng sổ trước khi ghép góc nhìn, và kiểm tra tổng 300.000 trước/sau. Không loại trùng bằng số tiền vì hai khoản hợp lệ có thể bằng tiền nhau.

Mọi chỉ tiêu cần kèm phạm vi, mốc nghiệp vụ, thời điểm trích xuất và chính sách đếm. “Một bản ghi mẫu được hai yêu cầu tham chiếu” khác “hai mẫu”, cũng khác “hai quan hệ sử dụng”.

## 14. Quy tắc và tình huống nghiệm thu

| Mã | Dữ kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| QT-01 | Nhập `VC-M31` vào trường đòi mã mẫu của `YC-M32` | Báo sai loại, không tự đổi sang mã gần giống, giữ quan hệ hợp lệ hiện hành |
| QT-02 | `YC-M31/32` có cùng `MAU-M31` theo căn cứ hợp lệ | Hai quan hệ sử dụng, một ID mẫu được tham chiếu; không tạo mẫu thứ hai |
| QT-03 | Chỉ có hai dòng cùng nhóm, chưa có căn cứ dùng chung | Không tự tạo quan hệ sử dụng; người có thẩm quyền được giao xác minh |
| QT-04 | `NG-DEMO` nâng từ v3 lên v4 | Lần nhóm cũ vẫn giữ ảnh chụp v3; không tự thêm dòng và tiền |
| QT-05 | In lại nhãn cho `VC-M31` | Thêm lần in có lý do và người thao tác; không tăng số mẫu/vật chứa |
| QT-06 | Nhận lại đúng sự kiện `EV-M304` | Không thêm hai quan hệ nữa hoặc ghi thêm phí; giữ dấu vết nhận lại |
| QT-07 | Cùng mã sự kiện nhưng payload liên kết đổi | Ngoại lệ xung đột nội dung, không ghi đè bản đã xác nhận |
| QT-08 | Hủy `YC-M33`, chưa có quan hệ xác nhận cho mã dành trước | Giữ bản ghi/mã lịch sử theo chính sách; không hủy `SD-M31/32` |
| QT-09 | Nhận `KQ-M32/v2` sửa siêu dữ liệu, không có dịch vụ mới | Giữ v1/v2 và tham chiếu; không tạo bản ghi mẫu hay khoản thu mới |
| QT-10 | Người chỉ có quyền viện phí thử sửa `SD-M32` | Bị từ chối đúng phạm vi, có dấu vết; chuyển đúng đầu mối thay vì sửa hộ |
| QT-11 | Giảm phí C, mới có quyết định hoàn 160.000 | Nghĩa vụ 500.000, tiền đang giữ 360.000, phải hoàn 160.000; chưa báo đã hoàn |
| QT-12 | Có xác nhận `HOAN-M3` thành công rồi nhận lại thông báo | Một lần hoàn 160.000; tiền thuần 200.000; phải thu BH 300.000 giữ riêng |

Những tiêu chí này kiểm tra hành vi hệ thống hành chính trong ca hư cấu. Chúng không xác nhận tính phù hợp chuyên môn của một quan hệ hoặc hoạt động thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng cùng một field cho mã mẫu và vật chứa | Nối nhầm loại, khó truy nguồn | Tách loại ID và nguồn cấp mã trong hợp đồng; nhập `VC-M31` vào trường mẫu phải bị từ chối |
| Mọi dòng cùng nhóm tự dùng chung mẫu | Tạo liên kết không có căn cứ | Lưu quan hệ sử dụng và căn cứ riêng từng phạm vi; thiếu căn cứ cho dòng B thì giữ đề nghị chờ, không sao chép liên kết của A |
| Một vật chứa tương đương một dịch vụ | Số đếm vận hành bị biến thành nghĩa vụ trả | Tính phí theo dòng và quyết định tài chính; ca A/B vẫn 500.000, không thêm khoản theo `VC-M31` |
| In lại tạo mẫu mới | Nhân bản dữ liệu, khó phân biệt lịch sử | Tạo ID sự kiện in mới tham chiếu đúng ID đích cũ; kiểm đếm đối tượng trước/sau phải không đổi |
| Cập nhật danh mục viết lại nhóm cũ | Không tái dựng được yêu cầu lúc xác nhận | Giữ ảnh chụp thành viên và phiên bản danh mục; `NG-DEMO/v4` không tự thêm D vào lần nhóm chốt theo v3 |
| Chỉ hiển thị một trạng thái “đủ” cho cả nhóm | Che thành viên đang chờ hoặc bị tranh chấp | Hiện trạng thái từng dòng/quan hệ; chỉ tổng hợp “đủ” khi mọi phạm vi cần kiểm chứng đều đạt quy tắc đã duyệt |
| Bản tin đến sau luôn được coi là đúng | Quan hệ cũ có thể bị ghi đè bởi sự kiện chậm | Đối chiếu phiên bản, thời điểm hiệu lực và căn cứ; giữ bản tin v1 đến sau trong lịch sử, không thay quan hệ v2 hiện hành |
| Sửa liên kết đồng thời sửa bản đã phát hành | Vượt quyền, mất lịch sử tham chiếu | Mở việc cho đơn vị phát hành xác minh; vai trò liên kết không sửa tài liệu, còn bản thay thế cần giữ chuỗi phiên bản và quyết định |
| Hai hồ sơ giống tên được gộp ngay | Sai chủ thể lan sang yêu cầu/tiền | Chuyển nghi trùng cho quản trị định danh; chờ quyết định và kiểm tra từng phạm vi trước khi đổi ánh xạ, không gộp ID mẫu theo tên |
| Cộng tiền sau phép nối nhiều quan hệ | Nhân tổng dù mọi ID đều hợp lệ | Tổng hợp tiền theo ID sự kiện phí trước khi ghép quan hệ; dòng 300.000 phải còn 300.000 sau khi ghép, không dùng loại trùng theo số tiền |
| Giảm nghĩa vụ được gọi là đã hoàn tiền | Báo sai dòng tiền, bỏ sót khoản phải trả | Tách điều chỉnh, duyệt hoàn và giao dịch xác nhận; chưa có `HOAN-M3` thành công thì còn phải hoàn 160.000 |
| Xóa quan hệ sai để hết cảnh báo | Không còn bằng chứng vì sao bản trước sai | Giữ bản cũ cùng trạng thái, quan hệ thay thế và căn cứ; chỉ đóng ngoại lệ khi có kết luận, người xử lý và dấu thời gian |

## Bài thực hành

Các bài dưới đây là ca hư cấu riêng. Không cộng tiền, mã hoặc phiên bản của chúng vào ca `HS-M3`.

### Bài 1 — Phân biệt đối tượng với số lần tham chiếu

Lượt `LK-EX1` có ba dòng `R-A`, `R-B`, `R-C`. Nhóm `G-EX1/v1` chứa A/B; C thuộc nhóm khác. Đầu vào có thẩm quyền xác nhận A và B cùng tham chiếu `S-EX1`; C tham chiếu `S-EX2`. Hai quan hệ mẫu–vật chứa đã được xác nhận: `S-EX1`–`C-EX1`, `S-EX2`–`C-EX2`. Có ba lần in cho `C-EX1` và một lần in cho `C-EX2`. Không có mã dành trước khác hoặc quan hệ bị thay thế.

Yêu cầu:

1. Lập số dòng yêu cầu, ID mẫu, ID vật chứa, quan hệ sử dụng và lần in.
2. Chỉ ra hai kết luận không thể rút ra chỉ từ việc A/B cùng nhóm.
3. Mô tả cách màn hình cho thấy hai yêu cầu cùng tham chiếu một ID mà không nhân bản ID đó.

### Bài 2 — Danh mục đổi và sự kiện tới sai thứ tự

`G-EX2/v1` đã chốt theo danh mục `DM-EX2/v2` gồm D/E. Sau đó danh mục v3 thêm F. Chưa có yêu cầu bổ sung được duyệt cho lượt. Quan hệ `USE-E/v2` đã có hiệu lực theo quyết định sửa hợp lệ; một bản tin `USE-E/v1` đến muộn. Người gửi muốn “đồng bộ về cùng nhóm hiện tại” bằng cách thêm F và ghi lại v1 của E.

Yêu cầu:

1. Xác định ảnh chụp thành viên đúng cho `G-EX2/v1`.
2. Nêu hai ngoại lệ hoặc từ chối cần ghi và người xử lý phù hợp.
3. Nêu dữ liệu phải giữ để tái dựng trước/sau mà không áp dụng bản đến muộn làm hiện hành.

### Bài 3 — Mã cùng chuỗi và quyền sửa

Nguồn X gửi chuỗi `0099` không có loại ID. Kho dữ liệu có `X/SAMPLE/0099`, `X/CONTAINER/0099` và `Y/SAMPLE/0099`. Một quan hệ hiện hành đã được người có quyền xác nhận cho dòng `R-EX3`; nhân viên viện phí chỉ có quyền xem trạng thái đề nghị thay bằng chuỗi vừa nhận để báo cáo khớp.

Yêu cầu:

1. Giải thích vì sao chưa thể chọn đối tượng từ chuỗi `0099`.
2. Thiết kế phản hồi nghiệp vụ không làm mất quan hệ hiện hành và không cho nhân viên vượt quyền.
3. Liệt kê tối thiểu sáu dữ kiện cần cho hồ sơ ngoại lệ hoặc nhật ký từ chối, không đưa nội dung kết quả vào phần mô tả tự do.

### Bài 4 — Đối soát tiền không nhân theo nhóm và phiên bản

Một ca có hai dòng A/B được xác nhận hợp lệ, phí A 400.000 và B 300.000. Một dòng C giá 200.000 được hủy toàn bộ theo phê duyệt, không có phí hủy. Phần nghĩa vụ trước hủy: NB A 160.000/B 120.000/C 80.000; BH A 240.000/B 180.000/C 120.000. NB đã nộp đủ 360.000; BH chưa trả. Hoàn NB 80.000 đã được duyệt nhưng chưa có giao dịch thành công. A/B cùng nằm trong một lần nhóm và cùng tham chiếu một ID mẫu theo căn cứ đã có. Báo cáo của A có hai phiên bản và hai lần in nhãn cho cùng ID vật chứa.

Yêu cầu:

1. Tính phí ròng, nghĩa vụ từng bên, tiền đang giữ, phải thu và phải hoàn trước khi có xác nhận hoàn.
2. Tính lại tiền thuần sau khi hoàn 80.000 được xác nhận thành công.
3. Nếu dòng phí A bị nối với hai phiên bản và hai lần in rồi cộng trực tiếp, tổng sai của riêng A là bao nhiêu? Nêu cách kiểm soát theo khóa nghiệp vụ.
4. Viết bốn tiêu chí hành vi kiểm tra: không thêm phí theo nhóm; chưa gọi duyệt hoàn là đã hoàn; nhận lại xác nhận không hoàn hai lần; giới hạn dữ liệu khi xuất cho viện phí.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1**

1. Có **3 dòng yêu cầu, 2 ID mẫu, 2 ID vật chứa, 3 quan hệ sử dụng và 4 lần in**. Hai quan hệ mẫu–vật chứa là một loại số đếm riêng. A/B cùng trỏ S-EX1 nhưng vẫn là hai quan hệ sử dụng; ba lần in C-EX1 không tăng số đối tượng đích.
2. Cùng nhóm không đủ kết luận A/B được phép tham chiếu chung một ID mẫu, cũng không đủ kết luận có cùng trạng thái đầu ra hoặc nghĩa vụ tiền. Trong đề, việc cùng tham chiếu là đúng vì đã có căn cứ xác nhận riêng, không phải vì cùng G-EX1.
3. Màn hình nhóm thể hiện hai dòng R-A/R-B với hai quan hệ riêng cùng trỏ S-EX1; ô tổng hợp ghi “1 ID mẫu được tham chiếu bởi 2 quan hệ”. Giữ đường truy vết căn cứ cho từng dòng và giới hạn theo quyền, không tạo bản sao S-EX1 để hiển thị lần thứ hai.

**Bài 2**

1. G-EX2/v1 giữ thành viên D/E và căn cứ DM-EX2/v2. F chỉ có trong danh mục mới; chưa có phê duyệt bổ sung thì không trở thành dòng yêu cầu của lượt.
2. Từ chối thêm F chỉ để giống danh mục hiện hành; chuyển nhu cầu thay đổi cho đầu mối yêu cầu và quản trị danh mục xác minh đúng phạm vi. Bản tin USE-E/v1 đến muộn không được ghi đè v2; giao đầu mối dữ liệu nguồn đối chiếu phiên bản, điều phối theo dõi. Đây là hai vấn đề dữ liệu khác nhau, không đóng cả hai bằng một thao tác “đồng bộ”.
3. Giữ ảnh chụp D/E, mã/phiên bản danh mục, quyết định làm v2 có hiệu lực, tham chiếu trước/sau, mã sự kiện nguồn, thời điểm hiệu lực và ghi nhận, người/role xử lý, lý do và kết quả nhận bản tin muộn. USE-E/v1 có thể được ghi nhận là sự kiện lịch sử nhưng không được trình bày như quan hệ hiện hành.

**Bài 3**

1. Chuỗi 0099 không xác định được loại và nguồn: cả X/SAMPLE/0099, X/CONTAINER/0099 và Y/SAMPLE/0099 đều có cùng phần giá trị. Chọn bản ghi đầu tiên sẽ làm mất phân biệt có ý nghĩa nghiệp vụ.
2. Hệ thống từ chối hành động sửa do vai trò viện phí không có quyền, giữ nguyên quan hệ đã xác nhận và mở ngoại lệ mã chưa rõ qua chức năng được phép. Nguồn gửi phải bổ sung loại/nguồn mã và căn cứ, người xác nhận quan hệ mới xử lý được đề nghị hợp lệ; không cho viện phí chọn hộ liên kết để báo cáo khớp.
3. Hồ sơ tối thiểu có ID ngoại lệ, dòng yêu cầu/quan hệ và phiên bản hiện hành, chuỗi nhận được kèm nguồn gửi, loại/nguồn mã đang thiếu, người thao tác/role/phạm vi, hành động đề nghị, thời điểm ghi nhận, mã sự kiện hoặc mã tương quan, kết quả từ chối/lý do, người được giao và hạn rà soát hành chính. Ghi tham chiếu bằng chứng thay vì chép nội dung kết quả; như vậy đủ truy vết mà không mở rộng dữ liệu nhạy cảm.

**Bài 4**

1. Phí ban đầu 900.000; giảm C 200.000 nên **phí ròng 700.000**. NB còn chịu 160.000 + 120.000 = **280.000**; BH còn chịu 240.000 + 180.000 = **420.000**. Trước hoàn, đang giữ NB 360.000, không còn phải thu NB, phải thu BH 420.000 và phải hoàn NB 80.000. Kiểm tra: **700.000 = 360.000 + 420.000 − 80.000**. Không hoàn BH vì BH chưa nộp.
2. Khi hoàn 80.000 thành công, tiền thuần NB = 360.000 − 80.000 = **280.000**, phải hoàn về 0; BH vẫn còn phải thu 420.000. Kiểm tra: **700.000 = 280.000 + 420.000**. Các số này thuộc EX4, không cộng vào ca HS-M3.
3. Cộng trực tiếp sau ghép làm riêng A thành **400.000 × 2 × 2 = 1.600.000**, sai tăng 1.200.000. Phải tổng hợp theo ID dòng/sự kiện phí và các điều chỉnh có căn cứ trước khi ghép; đối chiếu tổng A 400.000 trước/sau. Không dùng “các số tiền khác nhau” để loại trùng vì hai dòng phí hợp lệ có thể bằng nhau.
4. Bốn tiêu chí Given–When–Then có thể là:
   - **Given** A/B đã có phí riêng, **When** xuất báo cáo theo nhóm, **Then** không sinh phí nhóm mới và tổng ròng vẫn 700.000.
   - **Given** hoàn 80.000 mới được duyệt, **When** xem đối soát, **Then** đang giữ NB 360.000 và phải hoàn 80.000, chưa ghi tiền ra.
   - **Given** giao dịch hoàn 80.000 đã thành công, **When** nhận lại đúng thông báo đó, **Then** vẫn chỉ một giao dịch hoàn, tiền thuần NB 280.000 và có dấu vết nhận lại.
   - **Given** người xuất chỉ có quyền viện phí, **When** tạo bộ dữ liệu đối soát, **Then** chỉ xuất tham chiếu lượt/yêu cầu, căn cứ và số tiền được phép; nội dung kết quả không được đưa vào và thao tác xuất có nhật ký.

</details>

## Câu hỏi tự kiểm tra

1. Một ID nội bộ ổn định có thay thế được loại đối tượng và nguồn của mã trao đổi không? Vì sao?
2. Nhóm trong danh mục, lần nhóm được yêu cầu và nhóm hiển thị trên tài liệu trả lời ba câu hỏi khác nhau nào?
3. Nếu một đề nghị đang tranh chấp, vì sao màn hình cần tách trạng thái của đề nghị khỏi quan hệ đang hiệu lực?
4. Khi một bản kết quả có thêm phiên bản hành chính, cần chứng minh điều gì trước khi kết luận số dịch vụ hoặc phí thay đổi?
5. Lịch sử nguồn gốc một phiên bản và nhật ký truy cập khác nhau ở câu hỏi cần trả lời nào? Có thể thay cả hai bằng chứng từ hoàn tiền không?
6. Tại sao một giao dịch hoàn đã thành công và khoản BH chưa thanh toán vẫn có thể cùng tồn tại trong một lượt? Dùng dấu hiệu nào để tránh báo đã tất toán?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** ID nội bộ nhận diện đối tượng trong hệ thống đang xét; loại và nguồn mã trao đổi giúp giải nghĩa đúng mã bên ngoài và kiểm tra ánh xạ. Dù nội bộ đã có khóa duy nhất, chuỗi nhận từ nguồn khác vẫn không được gán loại theo phỏng đoán.
2. **Nhóm danh mục** trả lời cấu hình trừu tượng gồm mã dịch vụ nào ở phiên bản nào; **lần nhóm yêu cầu** cho biết các dòng cụ thể đã chốt trong lượt nào; **nhóm hiển thị** là cách sắp xếp thông tin trên tài liệu. Chúng không tự chứng minh các dòng có quan hệ dùng chung đã được xác nhận.
3. **Đề nghị là việc đang chờ xử lý, còn hiện hành cần căn cứ đã có hiệu lực.** Trộn hai trạng thái khiến người xem tưởng đề nghị mới đã thay thế dữ liệu cũ. Phải thể hiện riêng ngoại lệ, người giữ việc và mọi hạn chế được duyệt; không âm thầm đổi liên kết để hết cảnh báo.
4. Cần quyết định yêu cầu/dịch vụ mới và căn cứ tài chính riêng nếu muốn đổi số dịch vụ hoặc phí. **Một bản sửa siêu dữ liệu không cung cấp những căn cứ đó.** Giữ chuỗi phiên bản, chủ thể phát hành và tham chiếu để đối chiếu; không đếm số bản thành số lần dịch vụ.
5. **Nguồn gốc phiên bản** giải thích dữ liệu nào được tạo/sửa từ nguồn và hoạt động nào, ai chịu trách nhiệm; **nhật ký truy cập** cho biết ai thực hiện hành động đọc/truy vấn/sửa nào và kết quả ra sao. Chứng từ hoàn chỉ chứng minh giao dịch tài chính theo phạm vi của nó, không thay bằng chứng nguồn gốc hoặc truy cập.
6. Hoàn xử lý phần NB đã nộp vượt nghĩa vụ sau điều chỉnh, trong khi BH có nghĩa vụ riêng chưa chuyển tiền. Phải đối chiếu từng bên, trạng thái giao dịch và số dư phải thu/phải hoàn; ca chính sau hoàn còn phải thu BH 300.000 nên chưa tất toán, dù phải hoàn NB đã về 0.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu mọi mã trao đổi theo loại ID và nguồn cấp; thử mã vật chứa trong trường mẫu phải bị từ chối, không chọn theo chuỗi gần giống.
- [ ] Tách bản ghi mẫu, bản ghi vật chứa, thành viên nhóm và quan hệ sử dụng; từng quan hệ hiện hành truy được căn cứ và phiên bản đã xác nhận.
- [ ] Kiểm tra nhóm danh mục, lần nhóm yêu cầu và nhóm hiển thị không bị dùng thay nhau; cập nhật danh mục không viết lại ảnh chụp cũ.
- [ ] Đếm đúng ca chính: 2 ID mẫu đã dành mã nhưng chỉ 1 ID được tham chiếu hiện hành, 2 quan hệ sử dụng, 2 tài liệu và 3 phiên bản lịch sử.
- [ ] Thử in lại và nhận lại cùng sự kiện: chỉ thêm dấu vết hợp lệ, không tạo đối tượng, quan hệ hoặc phí trùng.
- [ ] Thử cùng mã sự kiện nhưng đổi nội dung, và bản tin phiên bản cũ tới muộn: không ghi đè hiện hành; có kết quả đối chiếu và người theo dõi ngoại lệ.
- [ ] Kiểm tra đề nghị sai loại ở EV-M306 giữ nguyên SD-M32; hồ sơ ngoại lệ còn chủ sở hữu, trạng thái và căn cứ đóng khi được giải quyết.
- [ ] Giữ v1 khi có v2, tham chiếu trước/sau và quyền của nguồn phát hành; vai trò quản trị quan hệ không sửa trực tiếp tài liệu đã phát hành.
- [ ] Đối chiếu ca chính: phí ròng 500.000 = NB 200.000 + BH 300.000; trước hoàn đang giữ 360.000 và phải hoàn 160.000; sau hoàn còn tiền thuần NB 200.000, phải thu BH 300.000.
- [ ] Thử nhận lại xác nhận HOAN-M3: tổng hoàn vẫn 160.000; chưa có bằng chứng giao dịch thành công thì không ghi tiền đã ra hoặc báo tất toán.
- [ ] Thử quyền viện phí sửa liên kết và đọc nội dung kết quả: hành động ngoài phạm vi bị từ chối, có nhật ký; dữ liệu đối soát chỉ chứa phần cần thiết được phép.
- [ ] Rà nội dung chỉ còn thẻ/ID và quan hệ giả lập phi sinh học; không có hướng dẫn kỹ thuật hay suy luận chuyên môn, mọi căn cứ xác nhận sử dụng đều là đầu vào có sẵn.

## Kết luận

“Mẫu”, “vật chứa” và “nhóm xét nghiệm” cần được phân biệt trước hết như ba loại ý nghĩa và định danh. Muốn truy vết đúng, BA còn phải tách nhóm danh mục với lần nhóm được yêu cầu, đối tượng với quan hệ, bản hiện hành với lịch sử và sự kiện in với việc tạo đối tượng.

Hai yêu cầu cùng tham chiếu một bản ghi mẫu chỉ đúng khi có căn cứ hợp lệ cho quan hệ ấy. Nó không làm hai yêu cầu trở thành một, không cho phép suy luận chuyên môn, không tự cấp quyền đọc kết quả và không tạo thêm hay bớt nghĩa vụ tài chính. Mô hình tốt phải giải thích được **đúng ID nào, thuộc loại nào, theo nguồn và phiên bản nào, ai đã xác nhận, còn việc gì và ai chịu trách nhiệm tiếp theo**.

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu; chỉ dùng phần mô hình thông tin phục vụ mục tiêu của bài:

1. [HL7 FHIR R4 — Specimen](https://hl7.org/fhir/R4/specimen.html): đối chiếu ranh giới định danh bản ghi, tham chiếu yêu cầu và thành phần thông tin vật chứa; không dùng các nội dung kỹ thuật khác làm hướng dẫn thực hành. Mô hình nội bộ trong bài tách bảng vật chứa và quan hệ theo nhu cầu kiểm soát, không khẳng định đây là ánh xạ FHIR một-một.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt một yêu cầu dịch vụ với việc gom nhiều yêu cầu trong hệ thống. Không coi tên nhóm nội bộ là một tài nguyên chuẩn bất kể phạm vi.
3. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): phân biệt tài liệu, các tham chiếu yêu cầu và các thành phần thông tin; bài chỉ xét định danh, phiên bản và đường truy vết.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc dữ liệu và hoạt động tạo/sửa một phiên bản, cùng người tham gia và tham chiếu nguồn.

Chuẩn trao đổi dữ liệu không tự cấp thẩm quyền, không xác nhận một quan hệ sử dụng cụ thể, không quy định biểu phí và không thay chính sách bảo vệ dữ liệu của cơ sở. Những quy tắc tương ứng phải được người phụ trách xác nhận trong quá trình triển khai; các con số và trạng thái ở đây chỉ là mô phỏng.
