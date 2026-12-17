# Kết thúc lượt khám khi còn kết quả chưa được phát hành

> **Trọng tâm bài học:** Tách vòng đời lượt khám khỏi vòng đời kết quả và trách nhiệm theo dõi. **Nguyên tắc cốt lõi:** Kết thúc lượt phải giữ nguyên các nghĩa vụ chưa hoàn tất, người chịu trách nhiệm và dấu vết của từng phiên bản được phát hành.

## Mục tiêu học tập

- Phân biệt ít nhất ba trạng thái độc lập: lượt khám, báo cáo kết quả và công việc theo dõi/phát hành.
- Lập danh sách đầy đủ đầu ra còn chờ từ chỉ định, kể cả khi chưa có bản ghi báo cáo.
- Đặc tả bàn giao có xác nhận, phát hành theo đúng phiên bản và xử lý điều chỉnh sau khi lượt đã kết thúc.
- Tính và đối chiếu phần viện phí từng bên chịu sau một dịch vụ bị hủy có phê duyệt, tách khỏi tiền đã thực nhận.
- Viết tiêu chí nghiệm thu chứng minh không mất việc, không lộ kết quả và không thay quyết định chuyên môn đã được người có thẩm quyền phê duyệt.

## 1. Phạm vi: kết thúc lượt không đồng nghĩa kết thúc mọi việc

Một lượt khám có thể đến mốc kết thúc đã được người có thẩm quyền chuyên môn phê duyệt, trong khi một số báo cáo kết quả chưa sẵn sàng hoặc chưa được phát hành đến đúng người nhận. Nếu hệ thống chỉ có nút **Đóng tất cả**, việc đang chờ dễ biến mất khỏi danh sách theo dõi. Ngược lại, giữ lượt ở trạng thái đang diễn ra chỉ vì còn tác vụ phát hành cũng có thể làm sai dữ liệu vận hành.

Bài này thuộc phân tích vận hành cơ sở y tế, không hướng dẫn đánh giá người bệnh có thể kết thúc khám, ra về, chuyển nơi phục vụ hoặc cần xử trí gì. **Quyết định cho kết thúc là đầu vào chuyên môn đã được phê duyệt**, có người duyệt và phạm vi áp dụng rõ ràng. BA chỉ đặc tả cách tiếp nhận quyết định đó, kiểm tra điều kiện dữ liệu, bàn giao công việc và lưu bằng chứng. Không suy ra quyết định chuyên môn từ trạng thái thanh toán, số kết quả còn chờ, thời gian chờ hay việc không có cờ cảnh báo.

Tất cả mã, số tiền, thời điểm và quy định nội bộ dưới đây là giả lập để kiểm thử. Các hạn xử lý chỉ là dữ liệu của bài tập, không phải thời hạn chuyên môn áp dụng thực tế. Chính sách phát hành và quyền truy cập thật phải được đơn vị có thẩm quyền phê duyệt theo quy định áp dụng; không tự tạo khoảng trì hoãn phát hành kết quả.

## 2. Tách đúng các đối tượng trước khi thiết kế nút kết thúc

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ và các liên kết hồ sơ | Một lượt khám hoặc tài khoản thu tiền |
| Lịch hẹn | Kế hoạch có mặt tại thời gian, địa điểm đã đặt | Bằng chứng lượt đã diễn ra hoặc đã hoàn tất |
| Lượt khám | Bối cảnh hoạt động thực tế của lần phục vụ | Trạng thái của mọi chỉ định, kết quả và khoản phải thu |
| Chỉ định/yêu cầu dịch vụ | Công việc được yêu cầu trong lượt, có đơn vị thực hiện | Báo cáo đã có hoặc dịch vụ đã thu tiền |
| Báo cáo kết quả | Đầu ra gắn đúng người bệnh, chỉ định, lượt và phiên bản | Bằng chứng mọi đối tượng đã được quyền nhận hoặc đã xem |
| Lần phát hành | Đưa một phiên bản cụ thể đến một đối tượng/kênh được phép | Việc chỉ lưu báo cáo ở hệ thống nguồn |
| Việc theo dõi còn chờ | Nghĩa vụ có chủ sở hữu, hạn và điều kiện hoàn tất | Trạng thái đang diễn ra của lượt khám |
| Khoản thu, hoàn và phải thu | Phần nghĩa vụ tài chính của từng bên | Quyền được đọc nội dung báo cáo |

FHIR R4 mô tả `Encounter` và `DiagnosticReport` như hai tài nguyên riêng. Trong R4, `Encounter.status = finished` diễn tả lượt đã kết thúc. Đây không phải mã khẳng định mọi báo cáo đã được chuyển đến mọi người nhận. Khi tham chiếu mã chuẩn cần ghi rõ phiên bản, không thay trực tiếp mã của phiên bản khác. Xem [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html) và [EncounterStatus R4](https://hl7.org/fhir/R4/codesystem-encounter-status.html).

Với báo cáo, R4 phân biệt `preliminary`, `final`, `amended`, `corrected` và các trạng thái khác. `final` có nghĩa báo cáo đã hoàn chỉnh và được người có thẩm quyền xác minh; không dùng nó thay cho bằng chứng người nhận đã được cấp quyền, đã nhận hay đã xử lý công việc liên quan. Phân hệ phát hành cần thể hiện các sự kiện đó riêng. Xem [HL7 FHIR R4 DiagnosticReportStatus](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html).

Trong bài, các nhãn như `CHỜ_PHÁT_HÀNH`, `CHỜ_XÁC_NHẬN`, `ĐÃ_XỬ_LÝ_NGHĨA_VỤ` là nhãn nghiệp vụ giả lập, **không phải mã FHIR**. Việc ánh xạ sang tài nguyên hoặc trường tích hợp cần thiết kế riêng.

## 3. “Còn kết quả chưa phát hành” gồm những tình huống nào?

Không nên triển khai bằng truy vấn duy nhất: “Tìm các báo cáo có trạng thái chưa phát hành”. Truy vấn đó bỏ sót chỉ định chưa có báo cáo.

| Tình huống phát hiện tại mốc kết thúc | Bản chất việc còn chờ | Đầu mối cần giữ trong danh sách |
|---|---|---|
| Chỉ định còn hiệu lực, dự kiến có báo cáo, chưa có báo cáo nào | Chưa có đầu ra mong đợi | Đơn vị tạo đầu ra và người chịu trách nhiệm theo dõi |
| Có bản nháp hoặc bản chưa đạt mốc được phép phát hành | Chờ quy trình xác minh/phê duyệt của nguồn | Đơn vị nguồn; không cho nhân viên hành chính ký thay |
| Báo cáo đã được duyệt nhưng chưa phát hành cho đối tượng cần nhận | Chờ phát hành theo quyền và chính sách đã duyệt | Vai trò phát hành, phiên bản, người nhận và kênh |
| Đã phát hành nhưng truyền lỗi | Nghĩa vụ giao nhận chưa hoàn tất | Công việc gửi lại hoặc kênh thay thế được phép |
| Đã gửi thành công nhưng chưa có xác nhận bắt buộc | Chờ xác nhận theo quy trình | Người phải xác nhận, phiên bản và hạn theo dõi |
| Có bản điều chỉnh sau lần phát hành trước | Nghĩa vụ mới đối với phiên bản mới | Quan hệ phiên bản, danh sách người đã nhận bản cũ |
| Nguồn không phản hồi, chưa biết có báo cáo hay không | Chưa xác định được trạng thái | Việc đối chiếu nguồn; không coi là không có việc chờ |
| Chỉ định đã hủy có phê duyệt, đầu ra không còn được yêu cầu | Không còn chờ đầu ra theo phạm vi hủy | Bằng chứng hủy; tác vụ hoàn tiền hoặc thông báo có thể còn mở |

Một chỉ định có thể có nhiều đầu ra. Vì vậy, đơn vị theo dõi nên là **đầu ra cần hoàn tất của chỉ định**, không mặc định một dòng dịch vụ luôn tương đương một báo cáo. Nếu chưa có mã báo cáo, công việc vẫn phải tồn tại với mã chỉ định và mã đầu ra dự kiến; khi báo cáo đến mới liên kết mã báo cáo.

Danh sách chờ tại lúc kết thúc là ảnh chụp phục vụ truy vết. Danh sách công việc còn mở là dữ liệu sống được cập nhật về sau. Không sửa ảnh chụp lịch sử để làm như tại mốc kết thúc đã không có việc chờ.

## 4. Trách nhiệm phải tiếp tục sau mốc kết thúc

Khuyến nghị SAFER nhấn mạnh trách nhiệm theo dõi phải rõ ràng và việc chuyển giao trách nhiệm phải được ghi nhận, được bên nhận chấp nhận; những chuyển tiếp khi còn kết quả chờ là điểm cần kiểm soát. Bài này vận dụng nguyên tắc đó cho mô hình nghiệp vụ giả lập, không thay thế quy trình chuyên môn của cơ sở. Xem [SAFER: Test Results Reporting and Follow-Up, các mục 2.4–2.5](https://healthit.gov/wp-content/uploads/2025/06/SAFER-Guide-8.-Test-Results-Reporting-Final.pdf).

| Vai trò theo chính sách giả lập | Trách nhiệm nghiệp vụ | Giới hạn |
|---|---|---|
| Người có thẩm quyền chuyên môn | Cung cấp quyết định kết thúc; tiếp nhận/xử lý nghĩa vụ chuyên môn theo quy trình được duyệt | BA và phần mềm không tạo quyết định này thay họ |
| Đơn vị tạo báo cáo | Cập nhật tiến độ, cung cấp phiên bản đã được duyệt, thông báo điều chỉnh | Không tự chuyển nghĩa vụ theo dõi sang người bệnh |
| Người chịu trách nhiệm theo dõi | Nhận danh sách chờ, xác nhận tiếp nhận, theo dõi đến khi có bằng chứng xử lý đúng quy trình | Không coi việc kết thúc lượt là miễn trách nhiệm |
| Điều phối viên | Kiểm tra thiếu đầu mối, nhắc việc, chuyển cấp khi quá hạn hoặc không có người nhận | Không diễn giải báo cáo hay quyết định nội dung xử trí |
| Vai trò phát hành | Kiểm tra quyền, đúng đối tượng, đúng phiên bản, đúng kênh và ghi dấu vết phát hành | Không dùng quyền phát hành để sửa/duyệt nội dung chuyên môn |
| Thu ngân/đối soát | Xử lý phần thu, phải thu, hủy và hoàn theo chứng từ | Không được xem toàn bộ báo cáo chỉ vì có quyền thu tiền |
| Hệ thống tích hợp | Truyền sự kiện, chống trùng, báo lỗi và đối chiếu nguồn | Thành công kỹ thuật không tự chứng minh đã hoàn tất nghĩa vụ nghiệp vụ |

Quy tắc bàn giao trong bài:

1. Mỗi việc mở có một đầu mối chịu trách nhiệm rõ ràng; nếu giao cho nhóm phải xác định người trực/đầu mối vận hành và cơ chế nhận việc.
2. Yêu cầu chuyển giao có người giao, người nhận, thời điểm, danh sách công việc và phiên bản dữ liệu.
3. Chỉ khi bên nhận xác nhận chấp nhận, trách nhiệm theo dõi mới chuyển theo chính sách giả lập. Trước đó vẫn giữ đầu mối hiện tại và tuyến dự phòng có thẩm quyền.
4. Người nhận từ chối, hết ca hoặc không còn quyền truy cập phải tạo vấn đề phân công cần giải quyết, không xóa tên cũ rồi để trống.
5. Chuyển cấp đưa việc đến cấp chịu trách nhiệm tiếp theo; không tự đánh dấu hoàn tất chỉ vì đã gửi cảnh báo.

Người giữ trách nhiệm theo dõi không nhất thiết là người bấm phát hành. Cần phân biệt **ai phải bảo đảm việc không bị bỏ quên**, **ai được duyệt nội dung**, **ai được phát hành** và **ai cần nhận/xác nhận**.

## 5. Hợp đồng nghiệp vụ của thao tác kết thúc lượt

### 5.1. Đầu vào bắt buộc

- Đúng mã người bệnh, lượt khám và tập chỉ định thuộc phạm vi kết thúc; liên kết định danh không có mâu thuẫn chưa xử lý.
- Quyết định kết thúc đã được phê duyệt: mã quyết định, người có thẩm quyền, thời điểm, phiên bản và phạm vi. Nếu bị thu hồi hoặc không còn bao phủ dữ liệu hiện tại, yêu cầu bên có thẩm quyền cập nhật.
- Danh sách đầu ra được kỳ vọng từ các chỉ định còn hiệu lực và trạng thái đối chiếu nguồn.
- Danh sách việc còn mở, đầu mối đã nhận trách nhiệm, hạn theo dõi và tuyến dự phòng theo chính sách.
- Chính sách phát hành đang áp dụng, gồm nhóm người nhận, kênh, mốc được phát hành và yêu cầu xác nhận. Chỉ dùng chính sách đã duyệt, không cho người thao tác tùy ý đặt thêm điều kiện giữ kết quả.
- Dấu mốc phiên bản để kiểm tra có thay đổi đồng thời giữa lúc người dùng xem màn hình và lúc xác nhận hay không.

### 5.2. Các chốt kiểm tra không phải tiêu chí chuyên môn

| Chốt kiểm tra | Khi không đạt | Khi đạt |
|---|---|---|
| Có quyết định chuyên môn hợp lệ, đúng phạm vi? | Không ghi nhận kết thúc; trả yêu cầu về đúng người có thẩm quyền | Tiếp tục kiểm tra quy trình, không diễn giải lại quyết định |
| Đã đối chiếu đủ đầu ra và nguồn dữ liệu? | Hiển thị chưa xác định/thiếu dữ liệu; xử lý theo quy trình gián đoạn đã duyệt | Chốt danh sách chờ tại thời điểm thao tác |
| Mỗi việc chờ có người chịu trách nhiệm đã chấp nhận và tuyến dự phòng? | Chưa xác nhận kết thúc theo chính sách giả lập; giải quyết phân công | Giữ các việc mở sau khi kết thúc |
| Quyền người thực hiện và phiên bản dữ liệu còn hợp lệ? | Từ chối thao tác hoặc yêu cầu tải lại | Ghi nhận kết thúc cùng dấu vết |

Đây là kiểm tra hợp lệ về thông tin và trách nhiệm, không phải công thức “đủ bốn chốt là người bệnh có thể ra về”. Quy trình ngoại tuyến hoặc ngoại lệ nếu có phải là quy trình được duyệt riêng, có người chịu trách nhiệm và bước nhập bù/đối chiếu; không là nút vượt kiểm soát tự do.

### 5.3. Bất biến cần viết thành yêu cầu

- Kết thúc lượt **không** tự đặt báo cáo thành đã duyệt, đã phát hành hoặc đã xem.
- Kết thúc lượt **không** tự đóng chỉ định, xóa công việc chờ, thu hồi quyền theo dõi hợp lệ hoặc xóa khoản phải thu.
- Hệ thống chỉ báo thành công khi dấu mốc kết thúc và các việc chờ bắt buộc đã được lưu bền vững. Không chấp nhận “lượt đã đóng, tạo việc chờ bị lỗi và chỉ ghi log”.
- Một lần gửi lệnh lại không tạo hai lần kết thúc hoặc nhân đôi việc chờ cùng nghĩa vụ. Việc chống trùng không được loại nhầm nghĩa vụ của phiên bản mới.
- Báo cáo đến muộn vẫn gắn với lượt và chỉ định gốc. Không tạo lượt mới chỉ để tiếp nhận báo cáo đó; lượt đã kết thúc vẫn xuất hiện trong bộ lọc công việc còn mở.
- Nếu phát sinh thay đổi quan trọng về phạm vi trước lúc lưu, cần đối chiếu lại với quyết định và danh sách đã chấp nhận; không sử dụng ảnh màn hình cũ làm bằng chứng đã kiểm tra dữ liệu mới.

## 6. Luồng nghiệp vụ từ chốt lượt đến đóng việc chờ

```mermaid
flowchart TD
    A["Nhận yêu cầu kết thúc lượt"] --> B{"Quyết định chuyên môn đã duyệt và đúng phạm vi?"}
    B -->|Không| C["Trả yêu cầu về người có thẩm quyền"]
    B -->|Có| D["Đối chiếu chỉ định, đầu ra, quyền và phiên bản"]
    D --> E{"Đủ dữ liệu và trách nhiệm đã được nhận?"}
    E -->|Không| F["Giữ yêu cầu chưa hoàn tất; xử lý thiếu sót"]
    E -->|Có| G["Lưu mốc kết thúc và giữ các việc chờ"]
    G --> H["Lượt kết thúc; hàng đợi theo dõi tiếp tục"]
    H --> I{"Có sự kiện đầu ra hoặc thay đổi?"}
    I -->|Chưa có| J["Theo dõi hạn và chuyển cấp theo chính sách"]
    J --> H
    I -->|Có| K{"Đúng định danh, nguồn và phiên bản?"}
    K -->|Không| T["Giữ việc xác minh; không phát hành"]
    T --> H
    K -->|Có| R{"Có phê duyệt hủy đầu ra?"}
    R -->|Có| S["Đóng chờ đầu ra theo bằng chứng hủy; tách việc tài chính"]
    S --> O
    R -->|Không| Q{"Cần phát hành bản đã duyệt và đủ quyền?"}
    Q -->|Không| U["Cập nhật tiến độ và bằng chứng hợp lệ; giữ việc còn thiếu"]
    Q -->|Có| L["Phát hành đúng phiên bản, người nhận, quyền và kênh"]
    L --> U
    U --> M{"Đủ bằng chứng hoàn tất nghĩa vụ hiện tại?"}
    M -->|Chưa| H
    M -->|Đủ| N["Đóng việc tương ứng; giữ lịch sử"]
    N --> O{"Còn việc mở hoặc có nghĩa vụ mới?"}
    O -->|Có| H
    O -->|Không| P["Không còn việc chờ thuộc phạm vi này"]
```

Mũi tên “đủ bằng chứng” không yêu cầu BA đọc và kết luận nội dung kết quả. Phần cần chuyên môn được ghi nhận bằng sự kiện/bằng chứng từ người có thẩm quyền theo quy trình. Cổng người bệnh có thể đã cung cấp bản được phép xem nhưng công việc tiếp nhận chuyên môn vẫn còn mở; cũng có thể đơn vị chuyên môn đã tiếp nhận nhưng việc giao bản được phép cho người bệnh còn chưa hoàn tất.

## 7. Dữ liệu tối thiểu để không mất việc

| Nhóm dữ liệu | Trường nghiệp vụ gợi ý | Mục đích |
|---|---|---|
| Ảnh chụp kết thúc | `encounterId`, `endedAt`, `recordedAt`, `decisionRef`, `decisionVersion`, người ghi nhận | Phân biệt thời điểm nghiệp vụ và thời điểm nhập hệ thống |
| Phạm vi đối chiếu | Mã chỉ định, đầu ra dự kiến, nguồn, thời điểm đối chiếu, phiên bản trạng thái | Phát hiện đầu ra chưa có báo cáo hoặc nguồn chưa phản hồi |
| Việc theo dõi | Mã việc, loại nghĩa vụ, chỉ định/đầu ra, báo cáo/phiên bản nếu có, trạng thái, lý do chờ | Công việc không phụ thuộc bộ lọc lượt đang mở |
| Trách nhiệm | Người/nhóm chịu trách nhiệm, đầu mối trực, người dự phòng, lịch sử đề nghị và chấp nhận bàn giao | Không tạo khoảng trống khi đổi ca |
| Hạn và chuyển cấp | Hạn theo chính sách đã duyệt, phiên bản chính sách, tuyến chuyển cấp, các lần nhắc | Quá hạn là trạng thái cần xử lý, không phải lý do tự đóng |
| Phát hành | Mã báo cáo, phiên bản được phát hành, đối tượng nhận, căn cứ quyền, kênh, thời điểm | Chứng minh đúng bản và đúng người |
| Giao nhận/xác nhận | Mã lần gửi, kết quả truyền, người xác nhận, thời điểm, loại xác nhận | Phân biệt hệ thống nhận, người nhận và công việc đã xử lý |
| Hoàn tất hoặc thay thế | Loại bằng chứng, người có thẩm quyền, tham chiếu sự kiện, phiên bản, lý do đóng | Không đóng bằng một ghi chú mơ hồ “đã xong” |
| Tài chính liên quan | Dòng dịch vụ, phân bổ từng bên, khoản thu/hoàn, mã chứng từ | Đối soát độc lập với trạng thái lượt và phát hành |

FHIR R4 `Task` là một tham chiếu hữu ích cho việc biểu diễn công việc, chủ thể chịu trách nhiệm và theo dõi tiến độ. Tuy nhiên, bảng trên là mô hình phân tích, không phải danh sách trường bắt buộc của FHIR hay đặc tả API hoàn chỉnh. Xem [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html).

### Không gộp ba loại bằng chứng

1. **Đã giao kỹ thuật:** hệ thống đích xác nhận nhận một thông điệp.
2. **Đã được đúng người tiếp nhận:** người có quyền xác nhận đối với phiên bản được giao, nếu quy trình yêu cầu.
3. **Đã hoàn tất nghĩa vụ theo dõi:** có bằng chứng xử lý đúng quy trình, bao gồm phần do người có thẩm quyền cung cấp.

Gửi SMS thành công, người bệnh mở cổng hoặc một nhân viên xem bản cũ không tự thay thế cả ba. Không yêu cầu mọi người nhận dùng một kiểu xác nhận giống nhau; cần định nghĩa bằng chứng tương ứng cho từng nghĩa vụ và chính sách.

## 8. Sản phẩm mẫu: lượt LK-008 đã kết thúc, hai đầu ra còn chờ

### 8.1. Dữ kiện ban đầu

Cơ sở giả lập An Minh có người bệnh giả lập `NB-008`, lịch hẹn `LH-008`, lượt khám `LK-008`. Mọi giờ trong tình huống cùng một ngày giả lập và dùng UTC+07:00.

- `QD-008/v1` là quyết định kết thúc do người có thẩm quyền chuyên môn phê duyệt lúc 09:40. Bài tập **coi đây là đầu vào đã được phê duyệt**, không cung cấp hoặc suy diễn tiêu chí chuyên môn để ra quyết định.
- Quyết định và chính sách vận hành giả lập cho phép ghi nhận kết thúc với hai đầu ra còn chờ được nêu dưới đây, sau khi phân công đã được chấp nhận.
- `CM-A` đã nhận trách nhiệm theo dõi lúc 09:50; `CM-DP` là đầu mối dự phòng có thẩm quyền. Đơn vị nguồn vẫn chịu trách nhiệm cung cấp/duyệt báo cáo của họ.
- Chính sách giả lập `CS-008/v1` quy định rõ đối tượng nhận, quyền phát hành và bằng chứng hoàn tất từng việc. Không có quy định trì hoãn kết quả vì chưa thanh toán.

| Chỉ định | Phí giả lập | Người bệnh chịu | Bảo hiểm dự kiến chịu | Tình trạng lúc 09:55 |
|---|---:|---:|---:|---|
| CD-081 | 300.000 đồng | 120.000 đồng | 180.000 đồng | BC-081/v1 đã được duyệt, phát hành đúng quyền; việc liên quan đã hoàn tất |
| CD-082 | 500.000 đồng | 200.000 đồng | 300.000 đồng | BC-082/v1 đã được duyệt; chưa phát hành đến nhóm người nhận được chỉ định |
| CD-083 | 200.000 đồng | 80.000 đồng | 120.000 đồng | Chưa thực hiện dịch vụ, chưa có báo cáo; chỉ định còn hiệu lực |
| **Tổng** | **1.000.000 đồng** | **400.000 đồng** | **600.000 đồng** | Bảo hiểm mới là phân bổ dự kiến, chưa xác nhận chi trả |

Người bệnh đã nộp 400.000 đồng; cơ sở chưa nhận tiền bảo hiểm. Trạng thái tài chính là phân bổ/thu thực tế của ví dụ, không phải xác nhận quyền lợi theo luật hay hợp đồng thật.

Tại 09:55, BA phải xác định **hai đầu ra còn nghĩa vụ**:

- `V-082`: phát hành và hoàn tất bằng chứng tiếp nhận/xử lý theo `CS-008/v1` cho `BC-082/v1`.
- `V-083`: theo dõi đầu ra của `CD-083`, dù chưa có mã báo cáo. Hạn xử lý hành chính giả lập của `V-082` là 12:00, `V-083` là 14:00. Các hạn này không được dùng làm hướng dẫn chuyên môn.

### 8.2. Diễn biến và quyết định thiết kế

| Thời điểm | Sự kiện giả lập | Hệ thống phải ghi nhận |
|---|---|---|
| 10:00 | Người có quyền ghi nhận kết thúc `LK-008`, trên cơ sở `QD-008/v1` và phân công đã nhận | Lượt kết thúc; ảnh chụp chứa V-082 và V-083; hai việc vẫn mở, không đổi báo cáo thành đã phát hành |
| 10:10 | Điều phối đề nghị bàn giao từ CM-A sang CM-B | Trạng thái bàn giao đang chờ; CM-A vẫn là đầu mối chịu trách nhiệm hiện tại |
| 10:15 | CM-B có thẩm quyền xác nhận nhận đủ hai việc | Ghi người nhận, thời điểm và danh sách/phiên bản đã nhận; chuyển trách nhiệm theo chính sách |
| 10:30 | Có phê duyệt hủy CD-083 vì dịch vụ chưa thực hiện, kèm yêu cầu điều chỉnh phí | Đóng nghĩa vụ chờ đầu ra bằng bằng chứng hủy; không tạo báo cáo giả. Tạo nghĩa vụ điều chỉnh/hoàn tiền riêng |
| 11:00 | Vai trò phát hành hợp lệ phát hành BC-082/v1 đến đúng người nhận và kênh | Ghi chính xác v1, quyền, lần gửi; chưa tự đánh dấu đủ mọi bằng chứng theo dõi |
| 11:10 | Đơn vị nguồn cung cấp BC-082/v2 đã được duyệt, loại điều chỉnh, thay thế v1 | Giữ v1 và lịch sử phát hành. Mở nghĩa vụ v2; xác nhận của v1 không được dùng cho v2 |
| 11:20 | V2 được phát hành theo chính sách cho người nhận hợp lệ; người từng nhận v1 được đưa vào quy trình thông báo điều chỉnh theo quyền | Liên kết v2 với v1 và các lần phát hành; bản hiện hành chỉ rõ v2 |
| 11:25 | Người được phân công xác nhận tiếp nhận v2 | Ghi đúng người, v2 và thời điểm; không suy diễn nội dung kết quả |
| 11:30 | Có đủ bằng chứng xử lý nghĩa vụ theo quy trình do người có thẩm quyền ghi nhận | Đóng việc theo dõi kết quả còn lại. Lượt vẫn giữ mốc kết thúc 10:00 |
| 12:10 | Thu ngân hoàn 80.000 đồng theo chứng từ hủy đã duyệt | Ghi hoàn tiền, phân bổ điều chỉnh và đối soát; không thay đổi quyền đọc hay lịch sử báo cáo |

**Thiết kế quan trọng:** Đầu ra CD-083 chấm dứt do phê duyệt hủy, không vì lượt đã kết thúc hoặc đến hạn. Với BC-082, nghĩa vụ của v1 được đánh dấu đã bị thay thế theo quy trình có lưu vết; nghĩa vụ v2 được mở và chỉ đóng khi đủ bằng chứng của chính v2. Không được tính v1 là đã hoàn tất đầy đủ trước 11:10 nếu lúc đó còn thiếu bằng chứng.

### 8.3. Đối chiếu tài chính không bị kéo theo trạng thái lượt

Hủy `CD-083` làm giảm phí 200.000 đồng, gồm 80.000 đồng phần người bệnh và 120.000 đồng phần bảo hiểm dự kiến:

```text
Phí còn lại                 = 1.000.000 - 200.000 = 800.000 đồng
Phần người bệnh còn chịu    =   400.000 -  80.000 = 320.000 đồng
Phần bảo hiểm dự kiến       =   600.000 - 120.000 = 480.000 đồng
Tiền người bệnh ròng đã thu =   400.000 -  80.000 = 320.000 đồng
Tiền bảo hiểm đã nhận       = 0 đồng
```

Tổng phân bổ còn lại: `320.000 + 480.000 = 800.000 đồng`. Khoản 480.000 đồng vẫn là phần dự kiến chờ xác nhận/đối soát, không được hiển thị thành bảo hiểm đã thanh toán. Việc báo cáo được điều chỉnh v1 → v2 không tự tạo thu thêm hoặc thu lại phí. Nếu sau đó có quyết định thay đổi phân bổ, phải có quy trình tài chính và chứng từ riêng.

### 8.4. Bộ đầu ra để bàn giao cho nhóm triển khai

Các bảng diễn biến và đối chiếu trên được chuyển thành bộ quy tắc có thể nghiệm thu như sau. Các nhãn trong bảng là nhãn nghiệp vụ nội bộ, không phải ánh xạ FHIR mặc định.

| Sản phẩm | Nội dung hoàn chỉnh của LK-008 | Bằng chứng cần lưu |
|---|---|---|
| Ảnh chụp kết thúc 10:00 | NB-008/LH-008/LK-008; QD-008/v1; CS-008/v1; hai việc mở V-082, V-083; CM-A đã nhận; CM-DP dự phòng | Mốc kết thúc, người ghi nhận, dấu phiên bản đối chiếu, tham chiếu chấp nhận 09:50 |
| Sổ bàn giao | 10:10 đề nghị CM-A → CM-B, CM-A vẫn chịu trách nhiệm; 10:15 CM-B nhận đủ hai việc và trở thành đầu mối | Người giao/nhận, danh sách có phiên bản tại thời điểm nhận, thời điểm đề nghị/chấp nhận; không sửa ảnh chụp 10:00 |
| Sổ nghĩa vụ V-082 | v1 phát hành 11:00 nhưng còn thiếu bằng chứng; 11:10 đánh dấu bị v2 thay thế có lưu vết; v2 phát hành 11:20, được tiếp nhận 11:25, đủ bằng chứng xử lý 11:30 | Liên kết v2 → v1; sự kiện từ nguồn có thẩm quyền; quyền người nhận; từng lần phát hành, xác nhận và bằng chứng đóng thuộc đúng phiên bản |
| Sổ nghĩa vụ V-083 | 10:00 còn chờ đầu ra dù chưa có báo cáo; 10:30 dừng chờ theo phê duyệt hủy CD-083; việc tài chính vẫn riêng | Tham chiếu phê duyệt hủy, người có quyền, phạm vi, thời điểm; không tạo báo cáo để lấp chỗ trống |
| Sổ tài chính tại 12:10 | Phí 800.000; người bệnh chịu và ròng đã nộp 320.000; bảo hiểm dự kiến 480.000, đã nhận 0 đồng | Dòng giảm phí 200.000; giảm phần người bệnh 80.000 và bảo hiểm dự kiến 120.000; chứng từ hoàn thực tế 80.000; liên kết khoản thu ban đầu |
| Truy vấn trạng thái hiện tại | Không còn việc theo dõi đầu ra mở trong phạm vi mẫu sau 11:30; ảnh chụp vẫn có hai việc chờ tại 10:00; không tuyên bố toàn bộ tài chính đã xong | Bộ lọc việc hậu kết thúc; lý do đóng từng việc; phân biệt dữ liệu hiện tại với lịch sử |

**Bốn điểm phân tích thiết kế và lý do lựa chọn:**

1. **Khởi tạo theo đầu ra của chỉ định:** nhờ có CD-083 trong danh sách kỳ vọng, hệ thống không bỏ sót việc chỉ vì chưa sinh báo cáo. Mã báo cáo được liên kết sau, không phải điều kiện để có người theo dõi.
2. **Tách ảnh chụp và hàng đợi sống:** ảnh chụp chứng minh đúng hai việc đã được nhận tại 10:00; hàng đợi phản ánh hủy, điều chỉnh và hoàn tất về sau. Nếu chỉ giữ một bảng bị ghi đè, kiểm toán không xác định được việc nào đã tồn tại khi kết thúc.
3. **Chấp nhận bàn giao và xác nhận theo phiên bản là hai sự kiện khác nhau:** CM-B nhận trách nhiệm lúc 10:15 không đồng nghĩa đã xem báo cáo v2 chưa xuất hiện. Bằng chứng v2 phải gắn đúng người có quyền và đúng loại nghĩa vụ cần xác nhận.
4. **Hủy đầu ra không đóng tài chính:** phê duyệt hủy 10:30 dừng việc chờ báo cáo CD-083 nhưng không chứng minh đã hoàn tiền. Đến 12:10 mới ghi giảm tiền thực thu ròng theo chứng từ; bảo hiểm dự kiến không được biến thành tiền đã nhận.

**Nhánh biên của sản phẩm:** nếu nhận lặp sự kiện BC-082/v2, giữ một nghĩa vụ tương ứng và nhiều dấu tiếp nhận sự kiện khi cần kiểm toán; không tạo lại V-083 đã hủy. Nếu quyền người nhận v2 hết hiệu lực trước 11:20, không tái dùng quyền ở lần v1: giữ nghĩa vụ phát hành mở, chuyển yêu cầu xác lập tuyến hợp lệ cho người có thẩm quyền. Bảng nghiệm thu ở mục 11 kiểm tra cả luồng chuẩn và các nhánh không được phép làm tắt.

## 9. Các nhánh ngoại lệ cần kiểm chứng

### 9.1. Báo cáo đến trong lúc chốt lượt

Người dùng xem màn hình lúc 09:55; BC-082/v2 đến trước lần xác nhận 10:00. Hệ thống phát hiện phiên bản thay đổi và yêu cầu đối chiếu lại các nghĩa vụ, phân công và phạm vi quyết định liên quan. Không âm thầm hoàn tất theo v1. Nếu quyết định cần cập nhật, chuyển về người có thẩm quyền; BA không tự đánh giá thay đổi có ảnh hưởng chuyên môn hay không.

Nếu sự kiện đến sau khi đã ghi nhận kết thúc, xử lý nghĩa vụ mới trong hàng đợi hậu kết thúc và báo đúng đầu mối. Không tự lùi mốc kết thúc hay mở lại lượt chỉ vì có bản mới. Việc sửa mốc hoặc mở lại, nếu có, cần quy trình có thẩm quyền riêng.

### 9.2. Kênh truyền hỏng, phát lại sự kiện hoặc mất kết nối

- Lần phát hành lỗi phải còn việc mở, có số lần thử và mã lỗi; dùng kênh thay thế chỉ khi được chính sách cho phép.
- Nhận lặp sự kiện BC-082/v2 không tạo hai nghĩa vụ giống nhau. Khóa nhận diện cần phân biệt loại nghĩa vụ, báo cáo, phiên bản và người nhận/nhóm nhận theo thiết kế.
- Một bản cũ tới muộn không được ghi đè bản hiện hành v2. Sự kiện vẫn được lưu để đối chiếu thứ tự và nguồn.
- Khi không truy xuất được nguồn chỉ định/kết quả, màn hình phải nói “chưa xác định” và kích hoạt quy trình gián đoạn đã duyệt, không hiển thị “0 kết quả chờ” từ tập dữ liệu tải lỗi.

### 9.3. Quá hạn hoặc có mức ưu tiên do nguồn có thẩm quyền cung cấp

Đến hạn mà chưa có đủ bằng chứng thì giữ việc mở, ghi lý do và chuyển cấp theo chính sách. Nếu nguồn có thẩm quyền cung cấp cờ ưu tiên hoặc yêu cầu xử lý đặc biệt, hệ thống định tuyến theo quy trình đã duyệt và theo dõi xác nhận. BA không định nghĩa ngưỡng chuyên môn, không tự đọc số liệu để gắn mức độ và không tư vấn người bệnh cách xử lý kết quả.

### 9.4. Đặt trùng lịch, hồ sơ trùng và liên kết sai

Các kiểm chứng sau chỉ bảo vệ phạm vi lượt, không mở rộng thành bài hướng dẫn toàn bộ đặt lịch hoặc gộp hồ sơ:

- Có `LH-008B` đặt trùng cùng người bệnh, nguồn lực và khung giờ với `LH-008`, nhưng chỉ `LK-008` đã diễn ra. Chờ kết quả của LK-008 không là lý do tạo thêm lượt từ lịch trùng. Lịch trùng chuyển sang quy trình xử lý riêng, không nhân đôi chỉ định, việc theo dõi hoặc khoản thu.
- Có hồ sơ nghi trùng `NB-008B`. Không tự gộp theo tên/số điện thoại trong lúc kết thúc lượt. Chuyển yêu cầu rà soát có người duyệt; khi việc gộp được phê duyệt mới cập nhật ánh xạ định danh có lưu mã cũ, người phê duyệt và thời điểm, giữ liên kết LK-008/CD-082/BC-082 cùng lịch sử giao nhận.
- Báo cáo đến với định danh không khớp, hoặc thuộc lượt khác, phải vào hàng đợi xác minh; không phát hành sang hồ sơ gần giống để giảm danh sách chờ. Việc điều chỉnh liên kết phải có quyền và lưu trước/sau, không sửa lặng dữ liệu đã phát hành.

## 10. Quyền truy cập và giao diện cho công việc sau kết thúc

Màn hình chi tiết lượt cần hiển thị riêng:

- “Lượt đã kết thúc lúc 10:00, theo QD-008/v1”.
- “Còn 2 đầu ra cần theo dõi” tại ảnh chụp kết thúc; liên kết đến trạng thái hiện tại của từng việc.
- Chủ thể chịu trách nhiệm hiện tại, lần bàn giao đang chờ, hạn và lý do chờ.
- Từng báo cáo, phiên bản hiện hành và lịch sử phát hành trong phạm vi quyền của người đang xem.
- Trạng thái tài chính riêng, không một nhãn xanh “Hoàn tất” cho tất cả các chiều.

Hàng đợi phải có bộ lọc **việc chưa hoàn tất ở lượt đã kết thúc**, không chỉ bộ lọc lượt đang khám. Điều phối có thể cần mã việc, mã lượt và tiến độ nhưng không cần nội dung báo cáo. Thu ngân chỉ cần dòng dịch vụ và phân bổ tài chính. Người bệnh/người được ủy quyền chỉ thấy các bản và phạm vi được phép theo chính sách áp dụng.

Quyền phải được kiểm tra tại thời điểm xem, tải xuống và phát hành, không chỉ khi tạo tài khoản. Khi người nhận không còn quyền, cần đổi tuyến theo quy trình có thẩm quyền, không dùng quyền quản trị để gửi thay cho tiện. Nhật ký không được chép toàn bộ nội dung nhạy cảm vào thông báo hoặc hệ thống theo dõi lỗi. SMS/email thông báo nên chỉ dẫn đến kênh xác thực theo chính sách, không kèm nội dung kết quả chỉ vì lượt đã kết thúc.

## 11. Tiêu chí nghiệm thu cốt lõi

| Mã | Dữ kiện/Thao tác | Kết quả mong đợi |
|---|---|---|
| AC-01 | Chưa có QD-008 hợp lệ nhưng người dùng yêu cầu kết thúc | Không ghi mốc kết thúc; báo thiếu đầu vào có thẩm quyền, không đề xuất kết luận chuyên môn |
| AC-02 | Đủ đầu vào, CM-A đã nhận hai việc, kết thúc LK-008 | Một dấu mốc kết thúc; V-082/V-083 vẫn mở; báo cáo và tiền không bị đổi hàng loạt |
| AC-03 | CD-083 chưa có bất kỳ bản ghi báo cáo nào | Vẫn có dòng theo dõi đầu ra CD-083; tổng việc chờ tại 10:00 là 2 |
| AC-04 | Đề nghị CM-B nhận việc nhưng chưa chấp nhận | CM-A vẫn là đầu mối hiện tại; có trạng thái chờ bàn giao, không có khoảng trống trách nhiệm |
| AC-05 | Phát hành BC-082/v1 lỗi kênh hoặc thiếu xác nhận bắt buộc | Giữ nghĩa vụ tương ứng mở; lưu lần thử, không coi “đã bấm gửi” là hoàn tất |
| AC-06 | BC-082/v2 điều chỉnh đến sau khi lượt kết thúc | Giữ v1 và lịch sử; tạo/theo dõi nghĩa vụ v2, định tuyến đúng quyền; không cần tạo lượt mới |
| AC-07 | Gửi lại cùng một sự kiện/lệnh do lỗi mạng | Không nhân đôi dấu mốc hoặc cùng nghĩa vụ; vẫn phân biệt được phiên bản mới |
| AC-08 | Hủy CD-083 có phê duyệt và hoàn tiền | Kết thúc chờ đầu ra với lý do hủy; tài chính ròng còn 800.000, người bệnh 320.000, bảo hiểm dự kiến 480.000 đồng |
| AC-09 | Thu ngân hoặc người nhận hết quyền truy cập cố mở báo cáo | Từ chối nội dung không thuộc quyền; không ảnh hưởng việc đối soát được phép |
| AC-10 | Nguồn kết quả lỗi hoặc có định danh không khớp | Không kết luận đã hết việc chờ; tạo/giữ việc xác minh và ngăn phát hành sai người |

## Lỗi thường gặp và cách sửa

| Lỗi / Biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| 1. Chỉ đếm các dòng báo cáo chưa phát hành, nên chỉ thấy V-082 | Lấy báo cáo làm điểm bắt đầu; bỏ mất CD-083 chưa có báo cáo và không ai theo dõi | Lấy tập đầu ra kỳ vọng từ chỉ định còn hiệu lực, đối chiếu sang báo cáo; LK-008 phải có hai việc chờ tại 10:00 |
| 2. Nút kết thúc đổi toàn bộ báo cáo thành đã phát hành và đóng việc | Gộp nhiều vòng đời trong một trạng thái; lịch sử hiển thị nghĩa vụ đã xong dù chưa giao nhận | Chỉ ghi mốc lượt và ảnh chụp; giữ trạng thái từng việc. Từ chối báo thành công nếu việc chờ chưa lưu được bền vững |
| 3. Xóa CM-A ngay khi gửi đề nghị cho CM-B | Nhầm đề nghị với chấp nhận; đổi ca tạo khoảng trống trách nhiệm | Giữ CM-A và tuyến dự phòng đến khi CM-B nhận đủ danh sách; lưu riêng đề nghị 10:10 và chấp nhận 10:15 |
| 4. Đánh dấu v2 hoàn tất vì v1 từng được gửi hoặc được xác nhận | Khóa theo báo cáo nhưng bỏ phiên bản/loại nghĩa vụ; không chứng minh được người nhận đã nhận bản điều chỉnh | Khóa nghĩa vụ theo đầu ra, phiên bản, loại việc và phạm vi người nhận; giữ v1 bị thay thế, yêu cầu bằng chứng riêng của v2 |
| 5. Phát hành cho người từng nhận bản cũ dù quyền hiện đã hết | Chỉ kiểm tra quyền khi tạo tài khoản hoặc khi gửi v1; lộ dữ liệu ngoài phạm vi | Kiểm tra quyền tại lần xem/tải/phát hành; từ chối v2 cho người hết quyền, giữ việc mở và xin tuyến thay thế được duyệt |
| 6. Thấy nguồn lỗi thì hiện 0 việc; quá hạn thì tự đóng | Đồng nhất thiếu dữ liệu với hết việc; nghĩa vụ thật bị che và không được chuyển cấp | Hiện “chưa xác định”, giữ việc đối chiếu, thực hiện quy trình gián đoạn; quá hạn thì nhắc/chuyển cấp chứ không đóng |
| 7. Hủy CD-083 rồi xóa khoản thu, hoặc cho rằng bảo hiểm đã trả 480.000 đồng | Gộp giảm nghĩa vụ với dòng tiền; mất chứng từ và sai số tiền cơ sở đã nhận | Lưu hủy, giảm phân bổ và chứng từ hoàn riêng; chỉ sau hoàn mới có tiền người bệnh ròng 320.000, bảo hiểm thực nhận vẫn 0 đồng |

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ liệu độc lập, không cộng dồn với nhau hoặc với LK-008. Mọi quyết định kết thúc/hủy nêu là đã duyệt đều là đầu vào từ người có thẩm quyền; người học không đánh giá nội dung báo cáo hay đề xuất quyết định chuyên môn.

### Bài 1: Lập danh sách chờ từ đầu ra kỳ vọng

`LK-T0` có quyết định kết thúc đã duyệt, quyền hợp lệ và dữ liệu nguồn đã đối chiếu đủ. Ba chỉ định còn hiệu lực, mỗi chỉ định kỳ vọng một đầu ra: `CD-T0A` có báo cáo v1 đã phát hành và đủ mọi bằng chứng hoàn tất; `CD-T0B` có báo cáo v1 đã duyệt nhưng chưa phát hành; `CD-T0C` chưa có báo cáo. `CM-T0` đã nhận trách nhiệm cho mọi việc còn mở và có tuyến dự phòng hợp lệ.

**Đầu ra:** lập bảng ba dòng gồm mã chỉ định, có/không có việc mở, lý do và chủ nhận việc; nêu số đầu ra chờ phải nằm trong ảnh chụp khi ghi nhận kết thúc. Giải thích vì sao không chỉ truy vấn bảng báo cáo.

### Bài 2: Một báo cáo nhưng nhiều nghĩa vụ

Lượt giả lập `LK-T1` đã kết thúc đúng quyết định được phê duyệt. `BC-T1/v1` đã được phát hành đến hệ thống nhận thành công. Người theo dõi chưa xác nhận tiếp nhận theo chính sách. Sau đó nguồn gửi `BC-T1/v2` đã được duyệt để điều chỉnh; người được ủy quyền trước đó đã hết hiệu lực quyền nhận vào thời điểm phát hành v2.

Hãy lập danh sách công việc còn mở, chỉ rõ phiên bản và loại bằng chứng còn thiếu. Quyết định điều gì có thể tự động hóa ở mức quy trình và điều gì phải chuyển cho người có thẩm quyền? Không diễn giải nội dung báo cáo hoặc đề xuất xử trí.

**Đầu ra:** một ma trận v1/v2 với trạng thái, quyền người nhận và bằng chứng; ít nhất hai yêu cầu xử lý sự kiện/quyền và hai việc phải chuyển cấp có thẩm quyền. Nếu chưa được cung cấp dữ liệu người nhận thay thế, ghi rõ dữ kiện cần xác minh, không tự đặt tên người nhận.

### Bài 3: Chưa có báo cáo và có khoản đã thu

Lượt giả lập `LK-T2` có một chỉ định phí 250.000 đồng, người bệnh đã trả toàn bộ. Chưa có báo cáo; nguồn không phản hồi khi chốt danh sách. Nhân viên đề xuất: “Đóng lượt rồi xóa chỉ định; nếu có kết quả thì mở lượt mới”. Không có quyết định hủy hay hoàn tiền.

Hãy nêu các yêu cầu bị vi phạm và dữ kiện cần bổ sung trước khi ghi nhận kết thúc theo chính sách giả lập. Phân biệt sự cố nguồn, việc hủy dịch vụ, quyết định kết thúc và chứng từ hoàn tiền.

**Đầu ra:** ít nhất bốn phát hiện kèm cách sửa; bảng tách bốn sự kiện vừa nêu và bằng chứng tương ứng. Chỉ rõ số tiền thực thu đang được biết và các con số chưa được phép tự thay đổi.

### Bài 4: Tổng hợp bàn giao, điều chỉnh và tài chính

`LK-T4` đã được ghi nhận kết thúc trên cơ sở quyết định hợp lệ; ảnh chụp khi kết thúc có hai đầu ra chờ đã được `CM-T4A` nhận trách nhiệm. Dịch vụ `CD-T4A` giá 600.000 đồng, người bệnh chịu 240.000, bảo hiểm dự kiến 360.000; `CD-T4B` giá 300.000 đồng, người bệnh chịu 120.000, bảo hiểm dự kiến 180.000. Người bệnh đã nộp 360.000 đồng, bảo hiểm thực nhận 0 đồng. Sau kết thúc:

- Đề nghị bàn giao sang `CM-T4B` chưa được chấp nhận; `CM-T4A` vẫn có quyền và tuyến dự phòng `CM-T4DP` đang có hiệu lực.
- `CD-T4B` được người có thẩm quyền phê duyệt hủy vì chưa thực hiện, kèm điều chỉnh đúng phần từng bên chịu; thu ngân đã hoàn thực tế 120.000 đồng có chứng từ.
- Báo cáo `BC-T4A/v1` đã phát hành nhưng chưa đủ bằng chứng tiếp nhận/xử lý. Nguồn gửi `BC-T4A/v2` đã duyệt để thay thế v1, rồi gửi lại đúng sự kiện v2; v1 đến muộn một lần nữa. Người nhận v2 theo chính sách vẫn có quyền; v2 chưa được phát hành.

**Đầu ra:** lập bảng trạng thái hiện tại cho lượt, từng nghĩa vụ đầu ra, bàn giao và tiền; tính phí còn lại, phần từng bên chịu và tiền thực nhận; viết ít nhất năm tiêu chí Given–When–Then để kiểm tra sự kiện lặp, bản cũ đến muộn, quyền, chấp nhận bàn giao và hủy/hoàn. Nêu bằng chứng còn thiếu trước khi đóng việc v2 và giải thích ai vẫn chịu trách nhiệm.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án bốn bài thực hành</summary>

**Bài 1:** CD-T0A không còn việc mở vì đã đủ mọi bằng chứng; CD-T0B có việc phát hành/hoàn tất nghĩa vụ cho báo cáo v1; CD-T0C có việc theo dõi đầu ra dù chưa có mã báo cáo. Hai việc mở đều do CM-T0 đã nhận, với tuyến dự phòng theo dữ kiện. Ảnh chụp kết thúc chứa **hai đầu ra chờ**. Chỉ đếm báo cáo sẽ bỏ CD-T0C; dữ liệu nguồn đủ và quyết định hợp lệ cho phép kiểm tra quy trình ghi nhận, không cho người học tự ra quyết định chuyên môn.

**Bài 2:** Ma trận cần giữ v1 “giao kỹ thuật thành công nhưng thiếu tiếp nhận/xử lý”, không ghi thành đã hoàn tất. Khi v2 đến, chuyển nghĩa vụ v1 sang bị thay thế chỉ theo quy trình có lưu vết, hoặc giữ tình trạng thiếu bằng chứng nếu quy trình chưa giải quyết; mở nghĩa vụ v2 chờ phát hành, tiếp nhận và bằng chứng xử lý riêng. Xác nhận v1 không bao phủ v2. Người được ủy quyền đã hết quyền không được nhận v2; dữ kiện chưa nêu người nhận thay thế nên phải xác minh tuyến hợp lệ. Chống sự kiện trùng, tạo việc, nhắc hạn và kiểm tra quyền có thể tự động hóa theo chính sách đã duyệt. Phê duyệt quyền/tuyến ngoại lệ và xử lý nội dung/ghi nhận phần chuyên môn thuộc người có thẩm quyền. Không được dùng v2 để xóa nghĩa vụ còn tồn tại đối với người từng nhận v1 mà chính sách vẫn yêu cầu thông báo điều chỉnh.

**Bài 3:** Bốn phát hiện là chưa xử lý được sự cố nguồn; đề nghị xóa chỉ định khi không có phê duyệt hủy; đề nghị tạo lượt mới chỉ để nhận báo cáo muộn; đề nghị ghi nhận kết thúc nhưng chưa cung cấp bằng chứng về quyết định đã duyệt và trách nhiệm theo dõi. Cần giữ trạng thái “chưa xác định” và việc đối chiếu nguồn; giữ mã chỉ định/đầu ra gốc; gắn báo cáo muộn với LK-T2; xác minh đầu vào có thẩm quyền và phân công, không tự giả định chúng đã có. Việc xóa chỉ định cũng gây nguy cơ mất liên kết khoản đã thu, nên phải bảo toàn lịch sử tài chính.

Bốn sự kiện khác nhau cần bằng chứng khác nhau: sự cố nguồn có mã lỗi/việc đối chiếu và quy trình gián đoạn đã duyệt; hủy cần phê duyệt đúng quyền/phạm vi; kết thúc cần quyết định chuyên môn đã duyệt cùng kiểm tra dữ liệu/trách nhiệm; hoàn cần chứng từ và bằng chứng thực chi. Cần bổ sung dữ liệu đối chiếu hoặc quy trình gián đoạn hợp lệ, chủ thể nhận trách nhiệm, hạn/tuyến dự phòng và quyết định kết thúc hợp lệ trước khi ghi nhận theo chính sách. Hiện chỉ biết người bệnh đã nộp **250.000 đồng**, chưa có cơ sở ghi hoàn tiền, giảm phí hay phân bổ cho bảo hiểm. Hủy được duyệt sau này vẫn phải có quy trình tài chính riêng, không xóa khoản thu cũ.

**Bài 4:** Lượt giữ mốc kết thúc cũ, ảnh chụp vẫn có hai đầu ra chờ ban đầu. CD-T4B dừng chờ đầu ra do hủy có phê duyệt, việc hoàn được ghi đã thực hiện theo chứng từ. Nghĩa vụ v1 của BC-T4A bị thay thế theo quy trình có lưu vết; một nghĩa vụ tương ứng v2 còn chờ phát hành, tiếp nhận và bằng chứng xử lý theo chính sách. Giữ CM-T4A chịu trách nhiệm vì CM-T4B chưa chấp nhận; dùng CM-T4DP theo tuyến được duyệt nếu phát sinh vấn đề phân công. Bản cũ tới muộn không hạ bản hiện hành, sự kiện v2 lặp không tạo nghĩa vụ thứ hai.

Phí ròng `900.000 - 300.000 = 600.000`; người bệnh còn chịu `360.000 - 120.000 = 240.000`; bảo hiểm dự kiến `540.000 - 180.000 = 360.000` đồng. Người bệnh ròng đã nộp `360.000 - 120.000 = 240.000`, bảo hiểm thực nhận vẫn `0` đồng. Tổng phân bổ `240.000 + 360.000 = 600.000`, chưa phải xác nhận bảo hiểm đã chấp nhận hay đã trả tiền.

Năm tiêu chí Given–When–Then gợi ý:

1. **Given** đã có nghĩa vụ cho v2, **When** nhận lại cùng sự kiện, **Then** không nhân đôi nghĩa vụ; lưu dấu tiếp nhận lặp khi cần đối chiếu.
2. **Given** v2 là bản hiện hành, **When** v1 đến muộn, **Then** giữ v2 hiện hành và lưu dấu nguồn/thứ tự; không phát hành v1 như bản mới nhất.
3. **Given** v2 đã được duyệt và chưa phát hành, **When** vai trò phát hành thực hiện gửi, **Then** kiểm tra lại quyền và đúng đối tượng/kênh tại thời điểm gửi; chỉ ghi bằng chứng giao nhận thực có, không tự đóng toàn bộ nghĩa vụ.
4. **Given** đề nghị bàn giao đang chờ, **When** truy vấn chủ nhận việc, **Then** CM-T4A vẫn là chủ hiện tại cho đến khi CM-T4B chấp nhận đúng danh sách/phiên bản; lịch sử không bị ghi đè.
5. **Given** phê duyệt hủy CD-T4B và hoàn 120.000 có chứng từ, **When** đối soát, **Then** không còn chờ báo cáo của CD-T4B, phí còn 600.000, người bệnh ròng nộp 240.000 và bảo hiểm thực nhận 0; giữ dấu khoản thu/hoàn tách biệt.

Chỉ đóng nghĩa vụ v2 khi có đủ phát hành hợp lệ, xác nhận bắt buộc và bằng chứng xử lý từ đúng người có thẩm quyền. Người học không suy diễn bằng chứng đó từ nội dung hay số liệu trong báo cáo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `Encounter.status = finished` không chứng minh mọi kết quả đã được người nhận tiếp nhận?
2. Báo cáo `final` và trạng thái “đã phát hành cho người nhận hợp lệ” khác nhau ở đâu?
3. Vì sao ảnh chụp kết thúc phải giữ hai đầu ra chờ ngay cả khi hiện tại không còn việc nào mở?
4. Điều gì xảy ra với trách nhiệm hiện tại khi người nhận bàn giao chưa chấp nhận hoặc từ chối?
5. Một bản điều chỉnh đến sau khi lượt kết thúc có bắt buộc tạo lượt mới hoặc sửa giờ kết thúc không? Vì sao?
6. Vì sao BA không dùng số việc chờ bằng 0, quá hạn chờ hoặc tình trạng thanh toán để quyết định người bệnh được kết thúc chăm sóc?

<details>
<summary>Xem đáp án sáu câu hỏi tự kiểm tra</summary>

1. `finished` của FHIR R4 chỉ là trạng thái lượt đã kết thúc. Phát hành, giao kỹ thuật, tiếp nhận và hoàn tất nghĩa vụ theo dõi cần các dấu vết riêng; một sự kiện không chứng minh các sự kiện còn lại.
2. `final` nói về báo cáo đã hoàn chỉnh và được người có thẩm quyền xác minh, không nói bản đó đã được gửi đến ai theo quyền nào. Phát hành cần đúng phiên bản, người nhận, quyền và kênh tại thời điểm gửi.
3. Ảnh chụp chứng minh công việc và người nhận trách nhiệm tại mốc lịch sử; hàng đợi sống mới phản ánh hủy/hoàn tất sau đó. Ghi đè ảnh chụp làm mất bằng chứng việc chờ từng tồn tại khi kết thúc.
4. Theo chính sách giả lập, đầu mối hiện tại vẫn chịu trách nhiệm; hệ thống giữ trạng thái đề nghị/từ chối và dùng tuyến dự phòng có thẩm quyền khi cần. Chỉ gửi yêu cầu không đủ để chuyển trách nhiệm.
5. Không tự động làm cả hai. Báo cáo vẫn thuộc chỉ định/lượt gốc và sinh nghĩa vụ cho phiên bản mới; sửa mốc hoặc mở lại nếu có phải theo quy trình có thẩm quyền riêng, không theo tiện ích của hệ thống.
6. Đó là dữ kiện vận hành, không phải tiêu chí chuyên môn. Quyết định kết thúc là đầu vào do người có thẩm quyền cung cấp; BA chỉ đặc tả việc ghi nhận, kiểm tra dữ liệu/trách nhiệm và lưu vết, không quyết định hay diễn giải kết quả thay họ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ phiên bản chuẩn tham chiếu và tách trạng thái lượt, báo cáo, phát hành, công việc, tài chính.
- [ ] Danh sách đầu ra kỳ vọng bao phủ chỉ định chưa có báo cáo; LK-008 có đúng hai đầu ra chờ tại 10:00.
- [ ] Quyết định kết thúc có tham chiếu, người có thẩm quyền, phiên bản và phạm vi; không suy diễn từ tiền hay kết quả.
- [ ] Mỗi việc mở có đầu mối đã nhận, hạn theo chính sách và tuyến dự phòng; đề nghị bàn giao chưa làm mất CM-A.
- [ ] Ảnh chụp kết thúc bất biến, còn hàng đợi sống cho phép theo dõi việc ở lượt đã kết thúc.
- [ ] Kiểm thử thay đổi phiên bản đồng thời, sự kiện lặp và bản cũ đến muộn; không đóng theo dữ liệu màn hình cũ.
- [ ] V2 giữ liên kết v1 và lịch sử phát hành; không dùng xác nhận v1 để đóng nghĩa vụ v2.
- [ ] Quyền được kiểm tra lại tại xem, tải và phát hành; thử người hết quyền/thu ngân không được đọc nội dung ngoài phạm vi.
- [ ] Nguồn lỗi hoặc định danh sai hiển thị “chưa xác định”/chờ xác minh, không biến thành hết việc chờ.
- [ ] Hủy CD-083 có phê duyệt và việc hoàn riêng; đối soát 800.000 = 320.000 + 480.000 đồng, bảo hiểm thực nhận 0.
- [ ] Bằng chứng giao kỹ thuật, tiếp nhận và xử lý nghĩa vụ tách riêng; chỉ người có thẩm quyền ghi nhận phần chuyên môn.
- [ ] Các bài tập độc lập, đáp án khớp số và ẩn; nguồn liên kết chính thức không bị dùng thành chính sách mặc định của cơ sở.

## 12. Câu hỏi rà soát với chủ quy trình

- Ai cung cấp và có quyền thay đổi quyết định kết thúc? Quyết định bao phủ phiên bản/phạm vi nào?
- Một chỉ định tạo những đầu ra nào, và phát hiện đầu ra chưa có báo cáo bằng cách nào?
- Ai chịu trách nhiệm khi báo cáo đến sau khi người ban đầu hết ca? Người nhận xác nhận ở đâu?
- “Đã phát hành”, “đã nhận” và “đã xử lý nghĩa vụ” cần bằng chứng khác nhau thế nào cho từng đối tượng nhận?
- Chính sách nào điều khiển quyền và thời điểm phát hành, không tạo trì hoãn tùy tiện? Khi quyền thay đổi ai xử lý tuyến thay thế?
- Báo cáo điều chỉnh yêu cầu thông báo lại ai; làm sao biết họ từng nhận phiên bản nào?
- Nếu hàng đợi, nguồn hoặc kênh truyền ngừng hoạt động, công việc được giữ và đối chiếu sau khôi phục ra sao?
- Dịch vụ hủy sau thu tiền làm thay đổi phần từng bên chịu theo chứng từ nào, ai đối soát tiền thực nhận?

## 13. Kết luận

Thiết kế tốt không cố làm mọi chiều trạng thái “hoàn tất” cùng lúc. Mốc kết thúc lượt phải dựa trên quyết định chuyên môn đã duyệt, còn trách nhiệm theo dõi kết quả phải tiếp tục với đúng chỉ định, người nhận, quyền và phiên bản. Bằng chứng bàn giao, phát hành, xác nhận và xử lý nghĩa vụ giúp chứng minh công việc không bị bỏ quên, thay vì chỉ chứng minh có người đã bấm nút đóng lượt.

## Tài liệu tham khảo

Các nguồn chính thức đã đối chiếu dưới đây dùng để tra cứu khái niệm, không phải chính sách vận hành mặc định cho Việt Nam:

- [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html) và [EncounterStatus R4](https://hl7.org/fhir/R4/codesystem-encounter-status.html): đối chiếu đối tượng và mã trạng thái lượt.
- [HL7 FHIR R4 DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) và [DiagnosticReportStatus R4](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html): phân biệt báo cáo, liên kết và trạng thái báo cáo.
- [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html): tham khảo cách biểu diễn một công việc được theo dõi độc lập.
- [SAFER: Test Results Reporting and Follow-Up](https://healthit.gov/wp-content/uploads/2025/06/SAFER-Guide-8.-Test-Results-Reporting-Final.pdf), mục 2.4–2.5: đối chiếu nguyên tắc trách nhiệm và bàn giao khi còn kết quả chờ.

Các mã trạng thái nội bộ, bộ dữ liệu, phép tính và tiêu chí nghiệm thu trong bài là thiết kế học tập để thảo luận với chủ quy trình; không khẳng định FHIR hay SAFER bắt buộc cơ sở phải dùng nguyên mô hình này.
