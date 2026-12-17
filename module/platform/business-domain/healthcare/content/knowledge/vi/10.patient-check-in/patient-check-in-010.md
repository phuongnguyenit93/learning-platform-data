# Hủy tiếp nhận trước và sau khi có phát sinh dịch vụ

> **Trọng tâm bài học:** Phân tích hủy tiếp nhận theo từng đối tượng, ranh giới thực hiện và phần tiền từng bên chịu, thay vì dùng một trạng thái cho cả lượt. **Nguyên tắc cốt lõi:** Bảo toàn sự kiện đã xảy ra; hủy phần chưa thực hiện, hiệu chỉnh kết quả và hoàn tiền là các quyết định độc lập có quyền duyệt, bằng chứng và điều kiện hoàn tất riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tác động của hủy tiếp nhận lên hồ sơ người bệnh, lịch hẹn, lượt, yêu cầu dịch vụ và kết quả đã phát hành.
2. Lập bảng quyết định trước/sau phát sinh, xác định nguồn xác nhận trạng thái và phạm vi được phép hủy.
3. Tính nghĩa vụ ròng, thu ròng, khoản hoàn và khoản còn phải thu riêng cho người bệnh và bên bảo hiểm từ dữ kiện giả lập.
4. Thiết kế tiêu chí nghiệm thu cho xử lý một phần, thông điệp về muộn, thay đổi trạng thái đồng thời và gửi lại giao dịch hoàn.
5. Kiểm chứng phân quyền, lịch sử phiên bản kết quả và điều kiện đóng vận hành/tài chính mà không xóa dấu vết.

## 1. Phạm vi của nghiệp vụ hủy tiếp nhận

Trong vận hành cơ sở y tế, người bệnh có thể đề nghị không tiếp tục lượt đã tiếp nhận, nhân viên có thể phát hiện tiếp nhận nhầm, hoặc một lượt có thể không tiếp tục do thay đổi kế hoạch. Một nút mang tên **Hủy tiếp nhận** dễ che khuất nhiều nghiệp vụ khác nhau: dừng xếp hàng, hủy phần dịch vụ chưa thực hiện, kết thúc phần phục vụ đã diễn ra, điều chỉnh khoản phải thu, hoàn tiền và xử lý thông tin đã phát hành.

Bài học này phân tích các nghiệp vụ đó ở góc độ hệ thống và phối hợp giữa các bộ phận. Không hướng dẫn quyết định dừng hay tiếp tục một hoạt động chuyên môn, không đánh giá kết quả, không hướng dẫn chẩn đoán hoặc điều trị. Khi cần quyết định chuyên môn, hệ thống chuyển yêu cầu đến người có thẩm quyền theo quy trình của cơ sở, thay vì để nhân viên tiếp nhận hoặc phần mềm tự quyết định.

**Nguyên tắc xuyên suốt: bảo toàn điều đã xảy ra, chỉ điều chỉnh đúng đối tượng và đúng phạm vi được duyệt.** Đã ghi nhận người bệnh đến quầy thì giữ sự kiện đến quầy. Đã thực hiện dịch vụ thì giữ sự kiện thực hiện. Đã thu tiền thì giữ chứng từ thu và ghi thêm giao dịch điều chỉnh hoặc hoàn phù hợp. Yêu cầu hủy không phải lệnh xóa toàn bộ dấu vết của lượt.

Các tên trạng thái, phân quyền, mức tiền và chính sách trong ví dụ là thiết kế giả lập để học phân tích nghiệp vụ. Khi áp dụng thực tế, BA phải xác nhận quy trình, hợp đồng, quy định kế toán và yêu cầu pháp lý liên quan với đơn vị phụ trách; không coi ví dụ là chính sách chung cho mọi cơ sở.

## 2. Đối tượng nào đang bị hủy?

Cần yêu cầu người sử dụng chỉ rõ đối tượng trước khi xác nhận thao tác.

| Đối tượng | Vai trò | Tác động hợp lý của yêu cầu hủy | Tác động không được suy diễn |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết lịch sử của một người | Giữ nguyên; nếu phát hiện nhầm định danh thì mở quy trình xử lý riêng | Xóa hồ sơ vì một lượt không tiếp tục |
| Lịch hẹn | Cam kết về thời gian, địa điểm, nguồn lực dự kiến | Cập nhật kết cục lịch theo thực tế và chính sách đã thống nhất | Đổi thành “không đến” khi đã có bằng chứng đến quầy |
| Phiếu tiếp nhận | Ghi nhận việc đến, xác minh thông tin, phân luồng hành chính | Ghi yêu cầu hủy, lý do và kết cục xử lý | Xóa sự kiện đã đến hoặc tái sử dụng mã phiếu cho người khác |
| Lượt khám/lượt phục vụ | Nhóm các hoạt động trong một lần phục vụ | Hủy trước khi bắt đầu hoặc kết thúc có lý do sau khi đã bắt đầu, theo định nghĩa của hệ thống | Đổi mọi lượt đã có hoạt động thành chưa từng diễn ra |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu thực hiện từng dịch vụ hoặc từng dòng dịch vụ | Hủy phần chưa thực hiện nếu đủ điều kiện; phần đang thực hiện cần xác nhận riêng | Hủy dây chuyền tất cả dòng chỉ vì chúng cùng một lượt |
| Sự kiện thực hiện | Bằng chứng về hoạt động đã diễn ra | Giữ người thực hiện, thời điểm và đối tượng liên quan | Xóa sự kiện để làm cho lượt trông như chưa phát sinh |
| Kết quả và bản phát hành | Sản phẩm thông tin có trạng thái và phiên bản riêng | Xử lý theo quy trình kết quả nếu có vấn đề thật sự | Tự động vô hiệu hoặc ghi đè kết quả chỉ vì hủy tiếp nhận |
| Khoản phải thu, phân bổ bên chịu phí | Nghĩa vụ thanh toán theo từng dòng | Điều chỉnh khoản đủ điều kiện và phiên bản phân bổ liên quan | Xóa nghĩa vụ của các dịch vụ vẫn được công nhận |
| Thu, hoàn và đối soát | Dòng tiền thực tế và bằng chứng thanh toán | Ghi giao dịch tiếp nối, liên kết giao dịch gốc | Biến “đã duyệt hoàn” thành “đã trả tiền” |

Một phiếu tiếp nhận có thể liên kết một lượt phục vụ trong thiết kế đơn giản. Ở cơ sở có nhiều phân hệ, quan hệ này có thể phức tạp hơn. BA cần mô tả quan hệ thực tế, không lấy số phiếu, mã lịch hẹn và mã lượt làm một mã duy nhất.

### 2.1. Hủy thực tế khác với đánh dấu tạo nhầm

- **Không tiếp tục một lượt hợp lệ:** người bệnh đã được xác định đúng, phiếu tiếp nhận có lý do tồn tại, nhưng phần công việc tiếp theo không diễn ra. Lưu sự kiện thực tế và kết cục không tiếp tục.
- **Bản ghi tạo nhầm:** một bản ghi không nên được tạo cho đối tượng đó, chẳng hạn nhân viên thao tác lặp tạo hai phiếu. Cần xác minh, đánh dấu bản ghi sai và giữ liên kết đến bản hợp lệ. Không dùng cách này để che một hoạt động thật.
- **Phát hiện hai hồ sơ có thể cùng người:** mở yêu cầu xác minh/gộp hồ sơ theo thẩm quyền, không tự gộp trong thao tác hủy tiếp nhận. Mỗi lịch hẹn, lượt và chứng từ vẫn phải truy được về định danh gốc.

Khi liên thông FHIR R4, cần lưu ý `Encounter.cancelled` mô tả lượt kết thúc trước khi bắt đầu; `finished` và `entered-in-error` có ý nghĩa khác. Vì vậy, nhãn nội bộ “hủy tiếp nhận sau phát sinh” không được ánh xạ máy móc thành `Encounter.cancelled`. Việc ánh xạ phải dựa trên sự kiện thật và phiên bản chuẩn được chọn. [HL7 FHIR R4: Encounter Status](https://hl7.org/fhir/R4/valueset-encounter-status.html).

## 3. Xác định ranh giới trước và sau phát sinh

“Chưa phát sinh dịch vụ” không đồng nghĩa với “chưa thu tiền”. Có thể đã nhận tiền tạm ứng nhưng chưa có hoạt động dịch vụ. Ngược lại, có thể hoạt động đã bắt đầu nhưng chưa thu tiền hoặc thông điệp từ phân hệ thực hiện chưa về hệ thống tiếp nhận.

Trong mô hình giả lập của bài, BA và cơ sở thống nhất ba nhóm ranh giới:

1. **Ranh giới hành chính:** đã đến quầy, đã kiểm tra thông tin, đã vào hàng đợi hay đã chuyển bộ phận.
2. **Ranh giới thực hiện:** chưa bắt đầu, đang thực hiện, đã hoàn thành hoặc có bằng chứng hoạt động khác do đơn vị thực hiện xác nhận.
3. **Ranh giới tài chính:** chưa lập khoản thu, đã lập khoản thu, đã nhận tiền, đã gửi hồ sơ thanh toán, đã nhận phản hồi hoặc tiền từ bên chi trả.

Phải kiểm tra cả ba nhóm, không chọn một cờ duy nhất như `hasPayment` để quyết định tất cả.

| Tình trạng được xác minh | Hướng xử lý nghiệp vụ giả lập | Việc cần giữ lại |
|---|---|---|
| Chưa bắt đầu dịch vụ, chưa thu tiền | Hủy phần chờ đủ điều kiện; xử lý lịch và hàng đợi; kết thúc phiếu với lý do | Dấu vết đã tiếp nhận, người thao tác, quyết định hủy |
| Chưa bắt đầu dịch vụ, đã nhận tạm ứng | Xử lý nghiệp vụ như trên; mở đối soát và hoàn phần được duyệt | Phiếu thu, phân bổ tạm ứng, phiếu hoàn và trạng thái tiền thực tế |
| Một số dòng đã hoàn thành, một số dòng chưa bắt đầu | Giữ phần đã hoàn thành; đánh giá hủy từng dòng còn lại; kết thúc lượt có lý do khi đủ điều kiện | Lịch sử từng dòng, kết quả liên quan, khoản phí còn hiệu lực |
| Có dòng đang thực hiện hoặc chưa xác định tình trạng | Chuyển đến đơn vị thực hiện/người có thẩm quyền xác nhận; chưa công bố hoàn tất hủy toàn bộ | Yêu cầu đang chờ, người nhận xử lý, mốc kiểm tra lại |
| Đã có kết quả phát hành | Tách việc không tiếp tục lượt khỏi việc hiệu chỉnh/thu hồi kết quả | Phiên bản phát hành, người nhận, quyết định và thông báo tiếp nối |
| Có cấp phát, bàn giao vật tư hoặc đối tượng cần đối soát | Tạo tác vụ xác nhận bàn giao/hoàn trả theo quy trình riêng | Chứng từ xuất, nhận, trả và xác nhận thực tế; không tự suy ra đã trả |
| Chưa biết do mất kết nối | Đặt yêu cầu ở trạng thái chờ xác minh, không suy ra là chưa thực hiện | Nguồn dữ liệu thiếu, lần xác minh gần nhất và đầu mối chịu trách nhiệm |

Đối với dòng đang thực hiện, câu hỏi của BA là “Ai có quyền xác nhận trạng thái và phần việc còn lại?”, không phải “Dịch vụ này có nên dừng về chuyên môn không?”.

## 4. Quy trình hủy có kiểm soát

### 4.1. Tiếp nhận yêu cầu

Màn hình cần hiển thị đủ để xác minh đúng đối tượng nhưng tránh mở thừa thông tin nhạy cảm:

- Mã người bệnh, mã phiếu tiếp nhận, mã lượt và cơ sở thực hiện.
- Mã lịch hẹn liên quan, thời điểm đến quầy đã ghi nhận.
- Người yêu cầu, kênh yêu cầu, lý do có cấu trúc và ghi chú cần thiết.
- Phạm vi: toàn bộ phần chưa thực hiện hay danh sách dòng cụ thể.
- Tình trạng từng dòng, kết quả đã phát hành, khoản đã thu và bên nộp tiền.
- Người đang phụ trách tác vụ phát sinh và cảnh báo dữ liệu chưa xác nhận.

Không lấy số điện thoại giống nhau làm bằng chứng duy nhất rằng hai lượt thuộc cùng một người. Nếu nhân viên không có quyền xem một nhóm dữ liệu, hệ thống vẫn có thể hiển thị cờ “có hoạt động cần đơn vị thực hiện xác minh”, thay vì cho họ quyền mở toàn bộ kết quả.

### 4.2. Lập bản đánh giá tác động

Trước khi duyệt, tạo một bản đánh giá theo phiên bản dữ liệu:

| Nhóm | Nội dung đánh giá |
|---|---|
| Phạm vi tiếp nhận | Phiếu nào bị thay đổi, có phải bản ghi tạo nhầm không, kết cục dự kiến |
| Phục vụ | Dòng nào đề nghị hủy, dòng nào giữ nguyên, dòng nào chờ xác nhận |
| Kết quả | Có bản phát hành hay không, cần tác vụ xử lý riêng nào, ai có thẩm quyền |
| Lịch/hàng đợi | Mục hàng đợi nào đóng, nguồn lực nào được giải phóng, lịch tương lai nào không bị chạm |
| Tài chính | Khoản giảm, bên chịu phí sau điều chỉnh, số đã nhận theo bên, hoàn hay công nợ còn lại |
| Liên thông | Những hệ thống cần xác nhận và thông điệp nào chưa có phản hồi |
| Kiểm soát | Phiên bản dữ liệu dùng để duyệt, người duyệt và điều kiện phải kiểm tra lại |

Chỉ hiển thị “dự kiến hoàn” nếu chưa hoàn tất duyệt và đối soát. Khi trạng thái dòng dịch vụ, số tiền hoặc phân bổ bên chịu thay đổi, phải đánh giá lại tác động liên quan trước khi cam kết.

### 4.3. Duyệt và thực thi theo phạm vi

```mermaid
flowchart TD
    A["Nhận yêu cầu hủy tiếp nhận"] --> B["Xác minh người bệnh, phiếu và phạm vi"]
    B --> C["Đọc trạng thái mới nhất từ các bộ phận"]
    C --> D{"Có hoạt động chưa xác định hoặc đang thực hiện?"}
    D -->|Có| E["Chờ đơn vị có thẩm quyền xác nhận"]
    E --> C
    D -->|Không| F["Lập tác động theo từng dòng và từng bên trả phí"]
    F --> G{"Được duyệt trong phạm vi đề nghị?"}
    G -->|Không| H["Từ chối hoặc yêu cầu sửa phạm vi, lưu lý do"]
    G -->|Có| I["Kiểm tra lại phiên bản trước khi ghi nhận"]
    I --> J{"Dữ liệu còn phù hợp?"}
    J -->|Không| C
    J -->|Có| K["Ghi quyết định, cập nhật phần đủ điều kiện, giữ lịch sử"]
    K --> L["Đối soát, thu hoặc hoàn theo từng bên"]
    K --> M["Đồng bộ hàng đợi, lịch và hệ thống liên quan"]
    L --> N["Theo dõi các việc còn mở"]
    M --> N
    N --> O["Đóng yêu cầu khi đủ điều kiện, công bố kết cục rõ ràng"]
```

Nếu có nhiều dòng, yêu cầu có thể được xử lý một phần. Ví dụ, duyệt hủy `DV-B` nhưng giữ `DV-A` đã hoàn thành và chờ xác nhận `DV-C` đang thực hiện. Kết quả phải nêu rõ từng dòng; không hiện một chữ “Thành công” làm người dùng hiểu cả ba đã bị hủy.

### 4.4. Đóng nghiệp vụ và đóng tài chính là hai mốc

Một thiết kế có thể cho phép đóng phần vận hành trước khi hoàn tiền xong, miễn là chính sách của cơ sở cho phép và màn hình thể hiện rõ:

- Phần vận hành đã xử lý: dòng nào không tiếp tục, dòng nào đã thực hiện và được giữ.
- Phần tài chính đang chờ: số tiền, bên nhận, người phụ trách và giao dịch còn thiếu xác nhận.
- Phần liên thông còn mở: hệ thống nào chưa xác nhận, tác vụ xử lý lỗi nào đang hoạt động.

Không báo “đã hoàn tất toàn bộ” khi còn giao dịch hoàn chưa có bằng chứng thành công hoặc còn dòng chưa xác minh. Việc có cho người dùng đóng màn hình hay kết thúc ca làm việc không được biến các việc còn mở thành đã hoàn thành.

## 5. Tách các vòng đời thay vì một trạng thái chung

Trong mô hình học tập, có thể dùng các nhóm trạng thái độc lập sau. Đây là từ vựng nội bộ minh họa, không phải bộ mã liên thông bắt buộc.

| Nhóm trạng thái | Giá trị minh họa | Câu hỏi nó trả lời |
|---|---|---|
| Yêu cầu hủy | Mới tạo, chờ xác minh, chờ duyệt, đang thực thi, hoàn tất, từ chối, rút yêu cầu | Quy trình xử lý đề nghị đang ở đâu? |
| Kết cục phạm vi | Hủy trước bắt đầu, kết thúc không tiếp tục, xử lý một phần, tạo nhầm được xác minh | Điều gì đã được xác nhận về lượt/phiếu? |
| Dòng dịch vụ | Chưa bắt đầu, đang thực hiện, hoàn thành, đã hủy trước thực hiện, đã dừng theo xác nhận | Thực tế từng dịch vụ là gì? |
| Đối soát tiền | Chưa đánh giá, chờ phê duyệt, còn phải thu, chờ hoàn, đã đối soát | Nghĩa vụ và tiền đang lệch nhau ở đâu? |
| Giao dịch hoàn | Đề nghị, đã duyệt, đang gửi, thành công, thất bại, chưa rõ kết quả | Tiền hoàn đã thực sự được xử lý chưa? |
| Tác vụ kết quả | Không phát sinh, chờ xem xét, chờ duyệt, đã phát hành phiên bản tiếp nối | Có một quy trình thông tin riêng cần xử lý không? |

Kết cục sau khi đã thực hiện một phần không nên mang tên làm người dùng hiểu là “chưa từng tiếp nhận”. Có thể hiển thị: **Đã kết thúc theo yêu cầu; giữ 2 dịch vụ đã hoàn thành; hủy 1 dịch vụ chưa thực hiện; chờ hoàn 200.000 đồng**.

Rút yêu cầu hủy khi chưa được thực thi khác với mở lại phần đã hủy. Nếu muốn tiếp tục sau khi quyết định đã có hiệu lực, cần một thao tác mới được phân quyền, kiểm tra nguồn lực và liên kết quyết định trước. Không âm thầm đưa lịch sử về trạng thái cũ.

Khi liên thông yêu cầu dịch vụ, FHIR R4 dùng `ServiceRequest.status` với bộ mã RequestStatus, trong đó `revoked` khác `completed` và `entered-in-error`. Không lấy tên “hủy” trên giao diện để gán cùng một mã cho yêu cầu dịch vụ và lượt phục vụ; cần bảng ánh xạ theo từng loại đối tượng. [HL7 FHIR R4: RequestStatus](https://hl7.org/fhir/R4/valueset-request-status.html).

## 6. Tài chính: giảm nghĩa vụ và hoàn tiền không phải một việc

### 6.1. Các lớp dữ liệu cần đối chiếu

Một dòng dịch vụ trong bài học có các lớp riêng:

1. Giá trị được ghi nhận theo chính sách giá của ca giả lập.
2. Phần nghĩa vụ được phân bổ cho người bệnh và từng bên chi trả.
3. Tiền đã thực nhận và cách phân bổ tiền vào các khoản.
4. Giao dịch điều chỉnh nghĩa vụ đã được duyệt.
5. Tiền hoàn thành công, tiền đang xử lý và số dư còn phải thu.

Bảo hiểm được ghi “dự kiến chịu” chưa có nghĩa là cơ sở đã nhận tiền. Hủy phần yêu cầu thanh toán chưa được trả có thể làm giảm khoản dự kiến phải thu, nhưng không tạo tiền để hoàn cho người bệnh.

Đối với từng bên `p`, sau khi xử lý xong tất cả giao dịch thuộc phạm vi đối soát và không còn tiền tạm ứng chưa phân bổ:

```text
Nghĩa vụ ròng của p
  = Nghĩa vụ ban đầu của p + Điều chỉnh tăng của p - Điều chỉnh giảm của p

Thu ròng từ p
  = Tiền đã nhận thành công từ p - Tiền hoàn thành công cho p

Nếu thu ròng < nghĩa vụ ròng: còn phải thu phần chênh lệch.
Nếu thu ròng > nghĩa vụ ròng: còn khoản cần xử lý hoàn hoặc giữ dư theo thỏa thuận hợp lệ.
```

Các công thức chỉ dùng khi cùng phạm vi, cùng đồng tiền và cùng bên. Nếu còn tạm ứng chưa phân bổ, tiền chờ xác minh, phí khác hoặc giao dịch đang xử lý thì phải thể hiện các khoản đó riêng trước khi kết luận. Không bù trừ khoản bảo hiểm chưa trả với số dư người bệnh theo mặc định.

### 6.2. Điều kiện ra lệnh hoàn

Trong thiết kế giả lập này, giao dịch hoàn cần liên kết:

- Giao dịch thu gốc và phần tiền thực nhận đã được xác minh.
- Dòng điều chỉnh được duyệt hoặc khoản tạm ứng dư đủ điều kiện xử lý.
- Bên đã nộp tiền và người/thực thể nhận hoàn được xác minh theo chính sách.
- Số tiền đã hoàn, đang chờ xử lý và hạn mức còn được phép hoàn.
- Người lập, người duyệt, kênh hoàn và mã đối soát của giao dịch.

Không tự hoàn cho người đứng tên hồ sơ nếu tiền thực tế do một tổ chức hoặc người khác nộp. Cần kiểm tra quy trình ủy quyền/nhận hoàn. Không dùng một giao dịch hoàn cho người bệnh để giải quyết phần bảo hiểm phải thu hoặc phần hoàn cho tổ chức khác.

Chính sách giả lập không thu phí hủy trong các ví dụ dưới đây. Nếu cơ sở có phí hoặc phần chi phí được giữ lại, BA phải ghi rõ căn cứ đã xác nhận và dòng phí tương ứng; không tự đặt tỷ lệ hoàn theo trực giác.

## 7. Sản phẩm mẫu A: trước khi có dịch vụ nhưng đã nhận tiền

### 7.1. Dữ kiện

Các mã sau chỉ dùng trong ca A, độc lập với ca B:

- Người bệnh `NB-A`, lịch hẹn `LH-A`, phiếu tiếp nhận `TN-A`, lượt `LK-A`.
- Đã ghi nhận đến quầy và xếp hàng; chưa bắt đầu hoạt động dịch vụ theo xác nhận của bộ phận thực hiện.
- Có một yêu cầu dịch vụ `DV-A1` chưa bắt đầu.
- Đã nhận tạm ứng 300.000 đồng từ chính người bệnh bằng giao dịch `THU-A1`, chưa phân bổ vào dịch vụ nào.
- Người bệnh đề nghị không tiếp tục. Chính sách giả lập đã được duyệt cho hoàn toàn bộ tạm ứng trong tình huống này.

### 7.2. Luồng xử lý

1. Nhân viên xác minh đúng `NB-A`, `TN-A`, `LK-A`; ghi yêu cầu `HY-A1` và lý do.
2. Hệ thống kiểm tra hàng đợi, đơn vị thực hiện và phiên bản trạng thái của `DV-A1`. Có xác nhận chưa bắt đầu, không chỉ dựa vào màn hình tiếp nhận.
3. Người có quyền duyệt phạm vi hủy, đóng mục chờ liên quan và hủy yêu cầu chưa thực hiện theo quy trình.
4. Giữ sự kiện đến quầy và liên kết `LH-A`. Kết cục lịch thể hiện đã đến nhưng không tiếp tục, không gán “không đến”. Chỉ giải phóng nguồn lực thực sự chưa sử dụng thuộc lịch này.
5. Kế toán/thu ngân có thẩm quyền ghi khoản tạm ứng cần hoàn 300.000 đồng. `THU-A1` vẫn còn nguyên, không đổi thành giao dịch chưa từng tồn tại.
6. Giao dịch `HOAN-A1` được duyệt và gửi đi. Trong lúc chờ, màn hình hiển thị “chờ hoàn 300.000 đồng”.
7. Khi xác nhận hoàn thành công, số thu ròng còn 0 đồng; yêu cầu được đóng khi các tác vụ liên quan đã được xác nhận.

Nếu kênh thanh toán trả về “chưa rõ kết quả”, không gửi lệnh mới với một danh tính giao dịch khác ngay lập tức. Đối soát yêu cầu gốc trước, để tránh hai lần hoàn cho cùng một khoản.

### 7.3. Kết cục mong đợi

- Phiếu tiếp nhận và dấu vết đã đến vẫn truy được.
- Không có dịch vụ đã thực hiện bị ghi thành hủy nhầm.
- Tạm ứng 300.000 đồng và hoàn thành công 300.000 đồng là hai sự kiện riêng.
- Không còn khoản phải thu, không có hồ sơ bảo hiểm được dựng lên để giải thích khoản hoàn.

## 8. Sản phẩm mẫu B: đã thực hiện một phần và có nhiều bên chi trả

### 8.1. Dữ kiện và chính sách của ca

Đơn vị tiền: đồng. Các mức tiền và tỷ lệ là giả lập, không phải quy định quyền lợi bảo hiểm thực tế.

Người bệnh `NB-B`, lịch `LH-B`, phiếu `TN-B`, lượt `LK-B` có ba dòng. Ca chỉ xét các dòng trong bảng, không có thuế, giảm giá hoặc khoản phí khác. Phân bổ nghĩa vụ ban đầu đã được duyệt trong mô hình bài tập; không suy từ tỷ lệ ước tính.

| Dòng | Trạng thái thực hiện đã xác nhận | Giá trị | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---:|---:|---:|
| `DV-B1` | Hoàn thành; kết quả `KQ-B1` phiên bản 1 đã phát hành | 600.000 | 200.000 | 400.000 |
| `DV-B2` | Chưa bắt đầu | 400.000 | 100.000 | 300.000 |
| `DV-B3` | Hoàn thành | 200.000 | 200.000 | 0 |
| **Tổng ban đầu** | | **1.200.000** | **500.000** | **700.000** |

Tình trạng tiền:

- Người bệnh đã nộp 600.000 đồng qua `THU-B-NB`. Trong đó 500.000 đồng đã phân bổ theo nghĩa vụ ban đầu, 100.000 đồng còn là tạm ứng chưa phân bổ.
- Bảo hiểm đã trả thành công 200.000 đồng, toàn bộ phân bổ vào `DV-B1`; còn 500.000 đồng nghĩa vụ chưa được trả trong phạm vi ca.
- Chưa có giao dịch hoàn nào. Không có tranh chấp và không có khoản điều chỉnh ngoài ca.
- Theo chính sách giả lập đã được duyệt, `DV-B2` chưa thực hiện được hủy không thu phí. Hai dòng đã hoàn thành vẫn được ghi nhận và không có quyết định điều chỉnh giá/phần chịu của chúng.
- Người bệnh yêu cầu không tiếp tục phần còn lại. Yêu cầu không bao gồm sửa nội dung kết quả `KQ-B1`.

### 8.2. Quyết định đúng phạm vi

Hệ thống không được hiểu yêu cầu là xóa cả `LK-B`. Quyết định được duyệt gồm:

1. Hủy `DV-B2` trước khi bắt đầu, đóng mục chờ của dòng này và giảm đúng 400.000 đồng nghĩa vụ liên quan.
2. Giữ `DV-B1`, `DV-B3` ở kết cục đã hoàn thành; giữ các sự kiện, thời điểm và người thực hiện.
3. Kết thúc phần tiếp tục của `LK-B` với lý do theo yêu cầu; không ánh xạ thành “lượt chưa bắt đầu” khi đã có hoạt động thật.
4. Giữ `KQ-B1` phiên bản 1 đang có hiệu lực, vì không có yêu cầu hay quyết định kết quả riêng.
5. Mở đối soát, giảm phần người bệnh chịu 100.000 đồng và phần bảo hiểm chịu 300.000 đồng thuộc `DV-B2`.

### 8.3. Đối soát sau hủy

| Chỉ tiêu | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ban đầu | 500.000 | 700.000 | 1.200.000 |
| Điều chỉnh giảm do `DV-B2` | 100.000 | 300.000 | 400.000 |
| **Nghĩa vụ ròng sau điều chỉnh** | **400.000** | **400.000** | **800.000** |
| Tiền đã nhận thành công trước hoàn | 600.000 | 200.000 | 800.000 |
| Tiền cần hoàn theo quyết định của ca | 200.000 | 0 | 200.000 |
| **Thu ròng sau khi hoàn thành công** | **400.000** | **200.000** | **600.000** |
| **Còn phải thu** | **0** | **200.000** | **200.000** |

Khoản hoàn người bệnh 200.000 đồng gồm 100.000 đồng giảm nghĩa vụ của `DV-B2` và 100.000 đồng tạm ứng dư. Không phải hoàn 400.000 đồng là toàn bộ giá của dòng bị hủy. Phần bảo hiểm 300.000 đồng của dòng này chưa được trả, nên giảm khoản phải thu tương ứng, không chuyển thành tiền hoàn cho người bệnh.

Sau khi hoàn thành công:

```text
Giá trị ròng:                 1.200.000 - 400.000 = 800.000
Người bệnh còn chịu:            500.000 - 100.000 = 400.000
Bảo hiểm còn chịu:              700.000 - 300.000 = 400.000
Thu ròng người bệnh:            600.000 - 200.000 = 400.000
Thu ròng bảo hiểm:              200.000 -       0 = 200.000
Tổng thu ròng + còn phải thu:   600.000 + 200.000 = 800.000
```

Nếu khoản bảo hiểm 200.000 đồng thực tế được phân bổ khác với dữ kiện trên, phải tính lại theo từng dòng và quy tắc hợp đồng đã xác nhận. Không dùng lại kết quả của ca chỉ vì tổng số tiền đã nhận giống nhau.

### 8.4. Các bước kiểm chứng ca B

| Điểm kiểm chứng | Bằng chứng cần có |
|---|---|
| Đúng phạm vi | Quyết định hủy chỉ chỉ ra `DV-B2`, không thay trạng thái hoàn thành của `DV-B1`, `DV-B3` |
| Đúng sự kiện | Có xác nhận chưa bắt đầu `DV-B2` tại thời điểm thực thi; giữ lịch sử tiếp nhận và thực hiện |
| Đúng kết quả | `KQ-B1` phiên bản 1 vẫn truy được và không bị hủy do thao tác tiếp nhận |
| Đúng phân bổ | Tổng giảm 400.000 đồng tách người bệnh 100.000 đồng và bảo hiểm 300.000 đồng |
| Đúng tiền | Giao dịch hoàn 200.000 đồng gắn `THU-B-NB`, không có hoàn cho bảo hiểm trong dữ kiện này |
| Đúng số dư | Nghĩa vụ ròng 800.000 đồng bằng thu ròng 600.000 đồng cộng phải thu bảo hiểm 200.000 đồng |
| Đúng thông báo | Trước xác nhận giao dịch: chờ hoàn; sau xác nhận: hoàn thành công, còn phải thu bảo hiểm 200.000 đồng |

### 8.5. Lý do chọn thiết kế

Hai sản phẩm mẫu A và B là **hai ca độc lập**, không dùng chung chứng từ và không cộng số dư giữa chúng. Bộ đầu ra của mỗi ca gồm quyết định theo dòng, trạng thái liên quan, kết quả đối soát và bằng chứng hoàn/đồng bộ; ca B có thêm kết quả đã phát hành cần giữ nguyên. Các lựa chọn thiết kế chính:

1. **Quyết định ở cấp dòng:** `DV-B2` chưa bắt đầu có thể hủy nhưng `DV-B1`, `DV-B3` đã hoàn thành phải được giữ. Cấp dòng giúp tránh xóa nghĩa vụ 800.000 đồng vẫn còn hiệu lực chỉ vì người bệnh không tiếp tục.
2. **Tách sổ nghĩa vụ khỏi dòng tiền:** giảm nghĩa vụ bảo hiểm 300.000 đồng chưa thu không phải một giao dịch hoàn. Nhờ vậy khoản dư 200.000 đồng của người bệnh được giải thích bằng chính tiền người bệnh đã nộp, không bằng tổng giá dịch vụ hủy.
3. **Tách kết quả khỏi hành chính:** giữ `KQ-B1` phiên bản 1 khi chỉ hủy phần chưa làm, tránh tự vô hiệu thông tin đúng. Nếu có sai thông tin, mục 9 quy định quy trình hiệu chỉnh có phê duyệt và phiên bản tiếp nối riêng.
4. **Dùng mốc xác nhận thay cho một thông báo thành công:** duyệt hoàn, gửi hoàn và xác nhận hoàn là ba bằng chứng khác nhau. Hệ thống có thể kết thúc phần vận hành nhưng vẫn phải hiển thị khoản hoàn/đồng bộ chưa đóng.

### 8.6. Bộ tiêu chí nghiệm thu cho hai sản phẩm mẫu

Bảng này là đầu ra đặc tả có thể đưa vào kiểm thử với dữ liệu giả lập. Mỗi hàng chỉ áp dụng cho ca được ghi ở cột đầu; không chia sẻ số dư giữa A và B.

| Mã/ca | Given: điều kiện đầu vào | When: sự kiện | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| A-01 | Đúng `TN-A`, `DV-A1` được nguồn thực hiện xác nhận chưa bắt đầu, có quyền duyệt | Duyệt và thực thi `HY-A1` | Đóng đúng mục chờ; giữ sự kiện đến quầy, `LH-A`, phiếu thu `THU-A1`; không ghi lịch là không đến |
| A-02 | Hoàn tạm ứng 300.000 đồng được duyệt, chưa có xác nhận tiền ra | Gửi `HOAN-A1` | Hiển thị chờ hoàn 300.000 đồng; chưa ghi thu ròng bằng 0 hoặc yêu cầu hoàn tất toàn bộ |
| A-03 | Kênh hoàn xác nhận thành công cho `HOAN-A1`, các tác vụ vận hành đã xác nhận | Đối soát ca A | Thu ròng `300.000 − 300.000 = 0`; giữ cả thu và hoàn; không phát sinh công nợ bảo hiểm |
| B-01 | Ba dòng đúng mục 8.1, xác nhận lại `DV-B2` chưa bắt đầu | Thực thi quyết định hủy chỉ `DV-B2` | Giữ hai dòng hoàn thành và `KQ-B1` phiên bản 1; nghĩa vụ giảm đúng người bệnh 100.000 và bảo hiểm 300.000 đồng |
| B-02 | Người bệnh nộp 600.000 đồng, bảo hiểm nộp 200.000 đồng phân bổ như ca B | Đối soát và xác nhận hoàn người bệnh 200.000 đồng | Nghĩa vụ ròng 800.000; thu ròng 600.000; phải thu bảo hiểm 200.000 đồng; không hoàn phần bảo hiểm chưa nộp cho người bệnh |
| B-03 | Sau khi lập đánh giá, nguồn thực hiện báo `DV-B2` đã bắt đầu | Xác nhận hủy trên đánh giá cũ | Không ghi đè trạng thái nguồn; chuyển chờ đánh giá lại/xác nhận có thẩm quyền, chưa ra lệnh hoàn dựa trên phạm vi cũ |
| A/B-04 | Cùng một lệnh hoàn đã gửi nhưng phản hồi chưa rõ | Người dùng gửi lại cùng định danh và nội dung | Trả trạng thái yêu cầu gốc hoặc đối soát yêu cầu gốc, giữ hạn mức đang xử lý; không tạo giao dịch hoàn thứ hai |
| B-05 | `KQ-B1` đã phát hành, nhân viên tiếp nhận chỉ có quyền hủy phần chờ | Nhân viên yêu cầu sửa kết quả bằng quyền tiếp nhận | Từ chối sửa ngoài quyền, ghi sự kiện kiểm soát; chỉ mở tác vụ đến đúng người có thẩm quyền |

## 9. Kết quả phát hành: quy trình riêng, không hủy lan truyền

Giả sử sau ca B, đơn vị phụ trách phát hiện một trường thông tin hành chính trong `KQ-B1` cần hiệu chỉnh. Việc phát hiện này là sự kiện mới, không nằm trong quyền sửa của nhân viên hủy tiếp nhận.

Quy trình được mô hình hóa riêng:

1. Tạo yêu cầu hiệu chỉnh `HC-B1`, trỏ tới `KQ-B1` phiên bản 1, nêu lý do và trường thông tin cần xem xét.
2. Người có thẩm quyền kiểm tra và duyệt nội dung theo quy trình kết quả của cơ sở. BA chỉ mô tả quyền, điểm kiểm soát và dấu vết, không tự xác nhận nội dung chuyên môn.
3. Khi được duyệt, tạo phiên bản 2 liên kết đến phiên bản 1, lưu người sửa, người duyệt, thời điểm và lý do. Phiên bản 1 được giữ trong lịch sử với quyền truy cập phù hợp, không tiếp tục được trình bày như bản hiện hành nếu đã được thay thế.
4. Ghi danh sách các bên đã nhận phiên bản 1 và tác vụ thông báo/cấp bản mới cho những bên còn đủ quyền nhận. Phân biệt gửi thành công, thất bại và chưa xác nhận; không suy rằng bản cũ ngoài hệ thống đã tự biến mất.
5. Nếu việc hiệu chỉnh có ảnh hưởng giá trị thanh toán, mở quyết định tài chính riêng có căn cứ. Việc có phiên bản 2 tự nó không làm giá `DV-B1` về 0.

FHIR R4 phân biệt báo cáo hoàn chỉnh, báo cáo được sửa sau phát hành và báo cáo được bổ sung; `corrected` được dùng cho việc sửa lỗi sau trạng thái hoàn chỉnh. Điều này minh họa vì sao vòng đời kết quả cần độc lập với yêu cầu hủy tiếp nhận. Quy trình phê duyệt và thông báo nêu trên là thiết kế của bài học, không phải toàn bộ yêu cầu do bảng mã FHIR quy định. [HL7 FHIR R4: Diagnostic Report Status](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html).

Hủy lượt không mặc định thu hồi quyền xem mọi dữ liệu quá khứ. Quyền truy cập được đánh giá lại theo vai trò, quan hệ công việc và chính sách có hiệu lực. Ngược lại, từng có quyền xem cũng không có nghĩa là tiếp tục được nhận mọi phiên bản về sau.

## 10. Phân quyền và lưu vết

Bảng dưới mô tả một phương án phân tách nhiệm vụ để BA trao đổi với cơ sở, không mặc định cơ sở nào cũng tổ chức giống nhau.

| Vai trò | Quyền trong tình huống này | Giới hạn cần thể hiện |
|---|---|---|
| Nhân viên tiếp nhận | Xác minh phiếu, lập yêu cầu, xem trạng thái phối hợp cần thiết | Không tự xác nhận dừng hoạt động chuyên môn, sửa kết quả hoặc duyệt hoàn ngoài quyền |
| Đầu mối đơn vị thực hiện | Xác nhận tình trạng thực tế và phần công việc có thể xử lý theo quyền | Không xóa sự kiện đã thực hiện để đáp ứng yêu cầu hành chính |
| Người duyệt hủy | Duyệt đúng cơ sở, đúng phạm vi và hạn mức được phân công | Không vượt quyền của quy trình kết quả hoặc tài chính |
| Thu ngân/kế toán | Đối soát, lập/duyệt/thực hiện giao dịch theo phân quyền | Không sửa lịch sử thực hiện để hợp thức hóa số tiền |
| Người có thẩm quyền về kết quả | Xem xét yêu cầu sửa/thu hồi và phát hành tiếp nối theo quy trình | Không coi hủy tiếp nhận là căn cứ duy nhất để sửa kết quả |
| Kiểm soát/kiểm toán được ủy quyền | Xem chuỗi sự kiện, quyết định và chứng từ trong phạm vi được cấp | Không mặc định có quyền sửa hoặc mở dữ liệu ngoài nhiệm vụ |
| Tài khoản tích hợp | Gửi/nhận đúng loại thông điệp được cấp | Không nhận quyền sửa trực tiếp mọi đối tượng chỉ để xử lý lỗi đồng bộ |

Nếu một người kiêm nhiều vai trò, vẫn phải kiểm tra quyền trên từng hành động; không dùng quyền lập yêu cầu để suy ra quyền duyệt. Khi chính sách yêu cầu tách người lập và người duyệt, hệ thống cần chặn tự duyệt.

Một bản ghi kiểm toán tối thiểu cho thiết kế này gồm:

- Mã yêu cầu, mã phiếu/lượt/dòng bị tác động và mã cơ sở.
- Ai yêu cầu, ai kiểm tra trạng thái, ai duyệt, ai thực thi.
- Thời điểm sự kiện tại nguồn và thời điểm hệ thống nhận được sự kiện, kèm múi giờ.
- Trạng thái trước/sau, phiên bản đã dùng để quyết định, phạm vi duyệt và lý do.
- Liên kết đến giao dịch thu, điều chỉnh, hoàn và phiên bản kết quả nếu có.
- Tác vụ liên thông, lần thử, mã tương quan và kết quả phản hồi.

Nhật ký cần được bảo vệ khỏi sửa trái phép; nội dung hiển thị cho từng vai trò chỉ ở mức cần thiết. Không đưa toàn bộ kết quả hoặc dữ liệu định danh nhạy cảm vào thông báo lỗi, thông điệp hàng đợi hay ghi chú hủy nếu không cần cho mục đích xử lý. Thời hạn lưu và quyền khai thác phải theo chính sách được xác nhận, không tự đặt một con số chung trong bài toán.

Có thể tham khảo cấu trúc `AuditEvent` cho tác nhân, thời điểm, đối tượng và kết cục của sự kiện truy cập/thao tác. Nó không thay thế sổ thu/hoàn hay quyết định phê duyệt nghiệp vụ; quyền đọc nhật ký cũng cần giới hạn riêng. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 11. Tình huống đồng thời, lỗi và khôi phục

### 11.1. Dịch vụ bắt đầu giữa lúc xem và lúc duyệt

Nhân viên mở yêu cầu khi `DV-B2` đang chưa bắt đầu. Trong khi đó đơn vị thực hiện ghi nhận bắt đầu tại nguồn. Khi xác nhận hủy, hệ thống phải kiểm tra lại phiên bản/trạng thái hoặc yêu cầu chấp thuận hủy từ đơn vị sở hữu dịch vụ theo cơ chế đã thiết kế.

Nếu đã thay đổi, hủy bản đánh giá cũ hoặc đánh dấu cần đánh giá lại, không ghi đè trạng thái mới. Một lần truy vấn “mới nhất” vẫn có thể không đủ khi nhiều hệ thống cập nhật đồng thời; BA cần xác định bên giữ quyền quyết định trạng thái, cách ngăn bắt đầu trong thời gian xử lý hủy và cách giải quyết xung đột. Đó là vấn đề phối hợp nghiệp vụ, không chỉ là nút làm mới màn hình.

### 11.2. Thông điệp thực hiện về muộn

Nếu thông điệp đến sau khi đã ghi nhận hủy nhưng thời điểm thực hiện tại nguồn trước thời điểm hủy, cần mở ngoại lệ để xác minh chuỗi sự kiện. Không xóa thông điệp, cũng không tự đảo mọi quyết định đã chốt. Tạm ngừng các điều chỉnh/hoàn chưa thực thi trong phạm vi có thể theo quyền, chuyển đầu mối xử lý và lưu quyết định tiếp nối. Khoản đã chuyển tiền thành công không thể coi như chưa từng chuyển chỉ bằng đổi một cờ nội bộ.

### 11.3. Nhấn hủy hoặc gửi hoàn nhiều lần

Mỗi yêu cầu cần có định danh để nhận biết việc gửi lại cùng một thao tác. Với cùng yêu cầu và cùng nội dung, lần gửi lặp trả lại trạng thái đã biết, không tạo thêm lần hủy hay lần hoàn. Nếu thay đổi phạm vi hoặc số tiền, cần phiên bản/yêu cầu thay đổi có kiểm soát, không tái sử dụng cùng định danh để âm thầm thực hiện nội dung khác.

Hạn mức hoàn phải xét cả khoản đã thành công và khoản đang xử lý của giao dịch gốc. Không cho hai người đồng thời mỗi người hoàn hết số tiền còn hiển thị trên màn hình cũ.

### 11.4. Một hệ thống đã hủy, hệ thống khác chưa nhận

Ví dụ hệ thống tiếp nhận đã ghi quyết định, nhưng hàng đợi của đơn vị thực hiện mất kết nối. Trạng thái tổng phải thể hiện “chờ xác nhận đồng bộ”, có danh sách tác vụ và người phụ trách. Nếu chưa có cơ chế ngăn thực hiện chắc chắn, không công bố dịch vụ đã hủy tại mọi nơi.

Khi kết nối trở lại, gửi lại tác vụ bằng định danh đã có, kiểm tra kết quả và xử lý xung đột. Không “khôi phục” bằng cách xóa quyết định hoặc đổi chứng từ thu cũ. Nếu cần đảo một quyết định đã có hiệu lực, phải là nghiệp vụ tiếp nối được duyệt và có lưu vết.

### 11.5. Đặt trùng lịch hoặc tiếp nhận nhầm lượt

Giả sử `LH-B` có một lịch gần thời gian với `LH-B2` trên cùng hồ sơ. Hủy `TN-B` không đủ căn cứ để hủy `LH-B2` hay lượt tương ứng. Phải kiểm tra nguồn đặt, cơ sở, phạm vi yêu cầu và ý định của người bệnh. Nếu là lịch trùng thật, xử lý đối tượng trùng bằng quyết định riêng hoặc phạm vi được mở rộng rõ ràng. Nếu nghi hồ sơ trùng, cần xác minh thủ công theo quy trình gộp hồ sơ; không gộp tự động rồi lấy việc gộp làm lý do xóa lượt đã phát sinh.

## 12. Câu hỏi BA cần chốt với các bộ phận

Trước khi đặc tả chức năng, cần có câu trả lời và người chịu trách nhiệm cho các điểm sau:

1. Sự kiện nào đánh dấu bắt đầu lượt và bắt đầu từng nhóm dịch vụ? Nguồn nào có quyền xác nhận?
2. Một phiếu tiếp nhận liên kết bao nhiêu lượt, yêu cầu dịch vụ và mục hàng đợi? Phạm vi hủy có thể chia nhỏ đến đâu?
3. Trường hợp nào được hủy trước bắt đầu, trường hợp nào phải kết thúc có lý do, trường hợp nào thuộc quy trình tạo nhầm?
4. Dòng đang thực hiện được chuyển đến ai; hệ thống làm gì trong lúc chờ xác nhận? Ai quyết định về chuyên môn?
5. Có chấp nhận xử lý một phần không? Khi đó người dùng nhìn thấy danh sách thành công, bị từ chối và đang chờ như thế nào?
6. Lịch đã có sự kiện đến được kết thúc ra sao; nguồn lực nào được giải phóng và ai nhận thông báo?
7. Khoản nào có thể giảm; căn cứ tính phí của phần đã thực hiện hoặc đã tiêu hao được phê duyệt ở đâu?
8. Phần người bệnh, bảo hiểm, tổ chức bảo lãnh chịu đã được xác nhận hay còn dự kiến? Điều chỉnh hồ sơ đã gửi cho bên chi trả ra sao?
9. Ai là bên đã nộp tiền, ai được nhận hoàn và cần những xác minh nào? Tiền đang xử lý được khóa hạn mức như thế nào?
10. Kết quả đã phát hành, thuốc/vật tư đã bàn giao hoặc tài liệu đã xuất có tác vụ riêng nào? Ai được quyết định từng loại?
11. Khi thông điệp về muộn hoặc có xung đột, ai nhận xử lý và trạng thái nào hiển thị cho người bệnh?
12. Điều kiện nào cho phép đóng phần vận hành, phần tài chính và toàn bộ yêu cầu? Báo cáo tồn đọng phân biệt các mốc đó ra sao?

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi cả lượt thành “hủy” rồi xóa mọi dòng | Dùng một cờ thay cho nhiều vòng đời; dịch vụ đã hoàn thành và nghĩa vụ hợp lệ biến mất khỏi báo cáo | Lập quyết định từng dòng. Trong ca B, chỉ hủy `DV-B2`, giữ `DV-B1`, `DV-B3` và kết thúc phần tiếp tục của lượt có lý do |
| Căn cứ `hasPayment = false` để kết luận chưa thực hiện | Nhầm ranh giới tiền với ranh giới hoạt động; có thể hủy dòng đã bắt đầu nhưng chưa thu hoặc chưa đồng bộ | Lấy xác nhận từ nguồn thực hiện và kiểm tra phiên bản tại thời điểm thực thi; mất kết nối phải là chờ xác minh, không phải chưa bắt đầu |
| Hoàn cho người bệnh toàn bộ giá 400.000 đồng của dòng `DV-B2` | Gộp nghĩa vụ bảo hiểm vào tiền người bệnh; vừa hoàn quá khoản dư vừa che khoản phải thu theo bên | Tính người bệnh còn chịu 400.000, đã nộp 600.000 nên hoàn 200.000 đồng. Giảm 300.000 nghĩa vụ bảo hiểm chưa thu; bảo hiểm vẫn còn phải trả 200.000 của phần đã làm |
| Hiển thị “đã hoàn tiền” ngay sau duyệt | Nhầm quyết định nội bộ với dòng tiền thực; người bệnh được báo nhận tiền khi cổng chưa xử lý | Giữ các mốc đã duyệt, đang gửi, chưa rõ, thất bại, thành công; chỉ trừ khỏi thu ròng khi có xác nhận thành công |
| Ghi đè kết quả phiên bản 1 hoặc tự thu hồi khi hủy tiếp nhận | Trộn quyền hành chính với quy trình kết quả; mất bằng chứng bản đã gửi và các bên có thể tiếp tục dùng bản cũ | Mở tác vụ riêng, phê duyệt theo quyền, phát hành phiên bản tiếp nối liên kết bản cũ và theo dõi thông báo đến người nhận còn đủ quyền |
| Gửi lại lệnh hoàn bằng mã mới khi timeout hoặc hai nhân viên cùng hoàn | Không có định danh chống xử lý lặp và không giữ hạn mức đang xử lý; có thể trả tiền hai lần | Đối soát theo định danh gốc, tính cả hoàn thành công lẫn đang xử lý trong hạn mức; thay đổi số tiền phải qua yêu cầu/phiên bản được duyệt |
| Hủy luôn lịch tương lai hoặc tự gộp hồ sơ vì trùng điện thoại | Mở rộng phạm vi ngoài yêu cầu và dùng định danh yếu; làm mất lịch hợp lệ hoặc gắn sai lịch sử người bệnh | Chỉ tác động danh sách đối tượng được duyệt; nghi trùng hồ sơ phải xác minh thủ công và phê duyệt quy trình riêng, giữ liên kết gốc |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập với các bài khác và với ca A/B. Chỉ dùng dữ kiện của chính bài; toàn bộ số tiền, phân quyền và chính sách là giả lập, không có thuế/phí/điều chỉnh khác ngoài đề.

### Bài 1. Trước thực hiện, hoàn tạm ứng đang chờ

**Đầu vào:** `NB-C`, `LH-C`, `TN-C`, `LK-C`, `DV-C1` đã được xác minh đúng liên kết. Người bệnh đã đến quầy; nguồn thực hiện xác nhận `DV-C1` chưa bắt đầu. Cơ sở đã nhận 250.000 đồng qua `THU-C1`, toàn bộ là tạm ứng chưa phân bổ. Quyết định `HY-C1` hủy phần chờ và hoàn toàn bộ đã được duyệt; không thu phí, nghĩa vụ sau hủy bằng 0. Lệnh `HOAN-C1` đã gửi nhưng chưa rõ kết quả. Không có bên chi trả khác.

**Đầu ra yêu cầu:** Lập bảng trạng thái vận hành/tiền hiện tại và sau khi xác nhận hoàn thành công; ghi thu ròng ở từng mốc, câu thông báo tại quầy và ít nhất ba đối tượng/bằng chứng phải giữ. Nêu việc cần làm nếu người dùng nhấn hoàn lần nữa trong lúc chưa rõ kết quả.

### Bài 2. Hủy một dòng và phân bổ nghĩa vụ theo bên

**Đầu vào:** Lượt `LK-D` có hai dòng; giá và phân bổ nghĩa vụ sau đây đã được duyệt.

| Dòng | Thực hiện | Giá trị | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---:|---:|---:|
| `DV-D1` | Hoàn thành, giữ nguyên phí | 500.000 | 200.000 | 300.000 |
| `DV-D2` | Chưa bắt đầu, đủ điều kiện hủy miễn phí | 400.000 | 100.000 | 300.000 |

Người bệnh đã nộp 350.000 đồng: 300.000 đồng phân bổ theo nghĩa vụ ban đầu, 50.000 đồng tạm ứng dư. Bảo hiểm đã nộp 100.000 đồng, toàn bộ vào `DV-D1`. Chỉ hủy `DV-D2`. Khoản dư người bệnh được duyệt hoàn toàn bộ, hoàn đúng người nộp; chưa có giao dịch hoàn khác.

**Đầu ra yêu cầu:** Lập bảng nghĩa vụ ban đầu, giảm, nghĩa vụ ròng, tiền nhận, tiền hoàn, thu ròng và phải thu theo từng bên **sau khi hoàn thành công**. Chứng minh phương trình cân đối; chỉ ra thông tin phải giữ riêng nếu lệnh hoàn còn đang chờ.

### Bài 3. Thay đổi trạng thái đồng thời và thông điệp lặp

**Đầu vào:** Yêu cầu `HY-E1` chỉ nhắm `DV-E1`. Bản đánh giá dựa trên phiên bản 7 “chưa bắt đầu”, nhưng khi thực thi, nguồn thực hiện đã có phiên bản 8 “đang thực hiện”. Chưa có xác nhận từ người có thẩm quyền về phần tiếp tục. Hàng đợi phụ chưa phản hồi tác vụ nhận yêu cầu; hệ thống nhận hai bản sao cùng định danh `HY-E1` và cùng nội dung. Chưa lập điều chỉnh nghĩa vụ hay lệnh hoàn nào.

**Đầu ra yêu cầu:** Viết ba tiêu chí Given–When–Then cho xung đột phiên bản, gửi lặp và thiếu xác nhận hàng đợi. Mô tả trạng thái người dùng thấy, đầu mối xử lý và tối thiểu năm trường kiểm toán cần giữ. Không tự quyết định có dừng hoạt động đang thực hiện hay không.

### Bài 4. Hiệu chỉnh thông tin hành chính trong kết quả đã phát hành

**Đầu vào:** `DV-F1` đã hoàn thành, kết quả `KQ-F1` phiên bản 1 đã gửi cho hai đầu mối giả lập `R1`, `R2`. Sau đó có đề nghị hiệu chỉnh một trường thông tin hành chính. Người có thẩm quyền đã duyệt phiên bản 2; `R1` còn quyền nhận phiên bản mới, `R2` không còn quyền nhận tại thời điểm gửi. Nhân viên tiếp nhận không có quyền sửa kết quả. Có một yêu cầu độc lập hủy dòng chưa thực hiện `DV-F2`; không có quyết định điều chỉnh phí của `DV-F1`.

**Đầu ra yêu cầu:** Lập chuỗi ít nhất bốn bước từ yêu cầu hiệu chỉnh đến theo dõi phát hành/nhận; chỉ rõ quyền của nhân viên tiếp nhận, bản hiện hành/bản lịch sử, phạm vi thông báo và tác động tài chính. Viết một tiêu chí kiểm thử chặn hủy `DV-F2` làm mất `KQ-F1`.

### Bài 5. Rà soát phạm vi khi nghi hồ sơ và lịch hẹn trùng

**Đầu vào:** Hai hồ sơ `NB-G1`, `NB-G2` có cùng số điện thoại, chưa xác minh cùng người. `NB-G1` có lịch `LH-G1`, phiếu `TN-G1`, lượt `LK-G1` đã có một dịch vụ hoàn thành và một dịch vụ chưa bắt đầu. `NB-G2` có lịch tương lai `LH-G2`, chưa có tiếp nhận. Người yêu cầu đã được xác minh quyền yêu cầu với `TN-G1` và chỉ đề nghị không tiếp tục dòng chưa bắt đầu của lượt này. Nhân viên tiếp nhận được xem liên kết hành chính và cờ có kết quả, không được mở nội dung kết quả; tài chính phải xác nhận riêng, chưa đủ dữ kiện để tính hoàn.

**Đầu ra yêu cầu:** Lập bảng xử lý cho hồ sơ, từng lịch, phiếu/lượt, hai dòng dịch vụ, kết quả và tác vụ tài chính. Viết ba tiêu chí nghiệm thu về không mở rộng phạm vi, xác minh/gộp hồ sơ có thẩm quyền và quyền hiển thị; nêu rõ vì sao chưa được hứa số tiền hoàn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

| Mốc | Vận hành | Tiền và thu ròng | Thông báo phù hợp |
|---|---|---|---|
| Đã thực thi hủy phần chờ, lệnh hoàn chưa rõ | Giữ sự kiện đã đến, đóng đúng mục chờ đã xác nhận; không gán không đến | Nghĩa vụ 0; đã nhận 250.000, hoàn thành công 0 nên thu ròng hiện tại 250.000 đồng; khoản cần hoàn 250.000 vẫn mở | “Đã hủy phần chưa thực hiện; khoản hoàn 250.000 đồng đang chờ xác nhận” |
| Kênh xác nhận hoàn thành công, tác vụ vận hành đầy đủ | Kết cục không tiếp tục, có thể đóng toàn bộ yêu cầu | Thu ròng `250.000 − 250.000 = 0`, không còn phải thu hoặc phải hoàn | “Đã hoàn thành công 250.000 đồng; yêu cầu đã hoàn tất” |

Giữ ít nhất `TN-C` và sự kiện đến, liên kết `LH-C`/`LK-C`, xác nhận trạng thái `DV-C1`, quyết định `HY-C1`, phiếu thu `THU-C1` và lệnh `HOAN-C1` cùng phản hồi. Khi nhấn lại, tra cứu/đối soát lệnh `HOAN-C1`, không tạo lệnh mới và vẫn giữ hạn mức 250.000 đang xử lý. Lý do: chưa rõ kết quả không chứng minh giao dịch thất bại, nên chưa thể hoàn thêm.

**Bài 2.**

| Chỉ tiêu | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ ban đầu | 300.000 | 600.000 | 900.000 |
| Giảm do hủy `DV-D2` | 100.000 | 300.000 | 400.000 |
| Nghĩa vụ ròng | 200.000 | 300.000 | 500.000 |
| Tiền nhận thành công | 350.000 | 100.000 | 450.000 |
| Hoàn thành công | 150.000 | 0 | 150.000 |
| Thu ròng | 200.000 | 100.000 | 300.000 |
| Còn phải thu | 0 | 200.000 | 200.000 |

Hoàn người bệnh 150.000 gồm phần giảm nghĩa vụ 100.000 và tạm ứng dư 50.000 đồng. Bảo hiểm không được hoàn vì khoản đã trả 100.000 nằm trong nghĩa vụ 300.000 còn hiệu lực của `DV-D1`. Kiểm tra: `900.000 − 400.000 = 500.000 = 300.000 + 200.000`. Nếu hoàn còn chờ, thu ròng thực tế vẫn là 450.000; hiển thị riêng người bệnh dư/cần hoàn 150.000, bảo hiểm còn phải thu 200.000 và hạn mức hoàn đang xử lý. Không lấy chênh lệch tổng 50.000 làm công nợ duy nhất, vì sẽ che nghĩa vụ theo bên và khoản hoàn chưa ra tiền.

**Bài 3.** Ba tiêu chí có thể viết:

1. Given đánh giá phiên bản 7, When thực thi thấy phiên bản 8 đang thực hiện, Then đánh dấu cần đánh giá lại, giữ phiên bản 8 và chuyển đơn vị thực hiện/người có thẩm quyền, không tự hủy hoặc giảm phí.
2. Given đã có `HY-E1`, When nhận lại cùng định danh và nội dung, Then trả cùng yêu cầu/trạng thái, không tạo quyết định hay tác vụ tài chính thứ hai.
3. Given hàng đợi phụ chưa phản hồi, When người dùng xem tiến độ, Then hiển thị chờ xác nhận đồng bộ và người phụ trách; không báo hủy toàn bộ thành công. Gửi lại tác vụ theo định danh gốc khi kết nối cho phép.

Màn hình nêu rõ “chờ đánh giá lại trạng thái dịch vụ” và “hàng đợi chưa xác nhận”; đầu mối thực hiện chịu trách nhiệm xác nhận hoạt động, đầu mối liên thông theo dõi phản hồi. Nhật ký giữ mã yêu cầu, mã dòng/lượt/cơ sở, người thao tác, phiên bản 7 và 8, thời điểm nguồn/thời điểm nhận, lý do xung đột, mã tác vụ liên thông và kết cục. Nhờ vậy bản sao thông điệp không thành thao tác mới, còn xung đột thực tế không bị che bằng một cờ thành công.

**Bài 4.** Ghi nhận yêu cầu hiệu chỉnh trỏ phiên bản 1 và lý do → chuyển người có thẩm quyền kiểm tra/duyệt → phát hành phiên bản 2 liên kết phiên bản 1, lưu tác giả/người duyệt/thời điểm → xác định quyền tại lúc gửi, cấp phiên bản mới cho `R1` và theo dõi phản hồi. Không gửi phiên bản mới cho `R2`; ghi quyết định không gửi theo quyền, chuyển đầu mối phụ trách nếu chính sách yêu cầu xử lý thông báo khác. Không giả định bản 1 đã bị xóa ở nơi nhận cũ.

Nhân viên tiếp nhận chỉ lập/chuyển tác vụ trong quyền, không sửa nội dung. Phiên bản 2 là bản hiện hành sau khi phát hành theo quy trình; phiên bản 1 vẫn truy được trong lịch sử theo quyền, không ghi đè. Phí `DV-F1` giữ nguyên vì chưa có quyết định tài chính riêng. Tiêu chí: Given `KQ-F1` phiên bản 2 hiện hành và `DV-F1` hoàn thành, When hủy đúng `DV-F2`, Then giữ `DV-F1`, cả hai phiên bản cùng liên kết lịch sử và trạng thái hiện hành của `KQ-F1`; chỉ cập nhật dòng chưa thực hiện trong phạm vi được duyệt.

**Bài 5.**

| Đối tượng | Xử lý theo dữ kiện |
|---|---|
| `NB-G1`, `NB-G2` | Giữ tách biệt, mở nghi vấn trùng để người có quyền xác minh; không tự gộp từ điện thoại |
| `LH-G1` | Giữ sự kiện đã đến và liên kết phiếu; ghi kết cục theo phạm vi không tiếp tục đã xác nhận, không gán không đến |
| `LH-G2` | Không tác động vì ngoài phạm vi; chưa có bằng chứng đây là lịch trùng cần hủy |
| `TN-G1`, `LK-G1` | Giữ lịch sử và ghi quyết định đúng phần chưa làm; không biến lượt thành chưa từng bắt đầu |
| Dòng hoàn thành | Giữ trạng thái, sự kiện và nghĩa vụ chưa được điều chỉnh |
| Dòng chưa bắt đầu | Xác nhận lại với nguồn thực hiện, duyệt hủy đúng dòng và đóng mục chờ khi có bằng chứng |
| Kết quả | Giữ nội dung/phiên bản; nhân viên tiếp nhận chỉ thấy cờ theo quyền, không được mở nội dung |
| Tài chính | Mở tác vụ đối soát cho người có thẩm quyền; chưa hứa số tiền hoặc tự gửi lệnh hoàn |

Ba tiêu chí nghiệm thu: (1) Given yêu cầu chỉ với dòng chưa làm thuộc `TN-G1`, When thực thi, Then `LH-G2` và dòng hoàn thành không đổi; (2) Given chỉ trùng điện thoại, When xét hồ sơ, Then không gộp trước xác minh/phê duyệt thủ công và phải giữ liên kết gốc nếu sau đó được duyệt gộp; (3) Given tài khoản tiếp nhận không có quyền đọc kết quả, When xem đánh giá tác động, Then chỉ thấy cờ cần phối hợp và không lấy được nội dung qua màn hình hoặc thao tác mở liên kết. Chưa biết nghĩa vụ, bên đã nộp, phân bổ tiền và chính sách hoàn nên chưa thể tính số hoàn an toàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lượt hợp lệ không tiếp tục và một bản ghi tạo nhầm cần hai kết cục khác nhau?
2. Không có phiếu thu đã đủ để kết luận dịch vụ chưa bắt đầu chưa? Cần xác minh ở đâu?
3. Vì sao không ánh xạ mọi nhãn nội bộ “hủy sau phát sinh” thành `Encounter.cancelled` của FHIR R4?
4. Giảm khoản bảo hiểm chưa thanh toán khác gì với chuyển tiền hoàn cho người bệnh?
5. Một bên đã nhận phiên bản kết quả trước đây có mặc nhiên được nhận phiên bản hiệu chỉnh không?
6. Tổng số dư bằng 0 có đủ để đóng toàn bộ yêu cầu hủy không? Nêu hai loại việc có thể còn mở.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lượt hợp lệ có sự kiện thật phải giữ và chỉ kết thúc phần không tiếp tục. Bản ghi tạo nhầm cần xác minh vì không nên thuộc hồ sơ đó; nếu dùng kết cục tạo nhầm để che hoạt động thật sẽ sai lịch sử và báo cáo.
2. Chưa đủ. Hoạt động có thể diễn ra trước khi thu tiền hoặc dữ liệu thu chưa về; cần nguồn thực hiện xác nhận tình trạng, mốc bắt đầu và phiên bản, đồng thời phân biệt thiếu dữ liệu với chưa thực hiện.
3. FHIR R4 định nghĩa `cancelled` cho lượt kết thúc trước khi bắt đầu. Lượt đã có hoạt động cần ánh xạ theo sự kiện và bộ mã đã chọn, không dùng nhãn giao diện để phủ nhận phần đã diễn ra.
4. Giảm khoản chưa thanh toán thay đổi nghĩa vụ/phải thu của bảo hiểm, không có dòng tiền ra. Hoàn cho người bệnh phải dựa trên tiền thực nhận và số dư đủ điều kiện của đúng bên; hai nghiệp vụ không thay thế nhau.
5. Không. Phải kiểm tra quyền còn hiệu lực tại lúc cấp bản mới và mục đích nhận; lịch sử gửi bản cũ chỉ là bằng chứng phân phối, không phải quyền truy cập vĩnh viễn. Vẫn giữ dấu vết xử lý người nhận cũ theo chính sách.
6. Chưa đủ. Có thể còn xác nhận liên thông/hoạt động thực tế hoặc tác vụ kết quả cần xử lý; ngay phần tiền, bù trừ tổng có thể che khoản phải thu của một bên và khoản cần hoàn bên khác. Phải kiểm tra từng bên, giao dịch đang xử lý và các điều kiện đóng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ rõ mã hồ sơ, lịch, phiếu, lượt và danh sách dòng trong phạm vi yêu cầu; kiểm thử đối tượng ngoài phạm vi không đổi.
- [ ] Xác nhận định nghĩa bắt đầu và nguồn có thẩm quyền cho từng nhóm dịch vụ; mất kết nối không bị hiểu là chưa làm.
- [ ] Giữ dấu vết đã đến, dịch vụ đã hoàn thành và chứng từ thu; có kiểm thử không biến chúng thành chưa từng tồn tại.
- [ ] Kiểm tra lại phiên bản ở lúc thực thi và có nhánh chuyển thẩm quyền khi dòng chuyển sang đang thực hiện.
- [ ] Tính theo từng bên chịu phí và từng bên nộp tiền; tạm ứng, nghĩa vụ, điều chỉnh và tiền hoàn không gộp làm một cột.
- [ ] Kiểm chứng riêng ca A thu ròng bằng 0 sau hoàn; ca B nghĩa vụ ròng 800.000 bằng thu ròng 600.000 cộng phải thu bảo hiểm 200.000 đồng, không cộng hai ca.
- [ ] Hiển thị chờ hoàn/không rõ kết quả khác thành công; chỉ giảm thu ròng khi giao dịch hoàn được xác nhận thành công.
- [ ] Kiểm thử gửi lặp và hai người thao tác đồng thời: không tạo hai quyết định hoặc hai khoản hoàn, hạn mức gồm cả khoản đang xử lý.
- [ ] Tách hiệu chỉnh kết quả khỏi hủy tiếp nhận: bản cũ còn lịch sử, bản hiện hành rõ ràng, người nhận được đánh giá lại quyền và theo dõi phản hồi.
- [ ] Kiểm thử quyền lập/duyệt/thực thi và quyền xem dữ liệu; nhật ký ghi ai, lúc nào, phạm vi, phiên bản, trước/sau mà không lộ thừa nội dung nhạy cảm.
- [ ] Chỉ đóng toàn bộ khi đạt điều kiện vận hành, tiền và liên thông; nghi trùng lịch/hồ sơ phải được xác minh và duyệt riêng, không tự lan truyền hủy/gộp.

## 13. Kết luận

Thiết kế tốt cho phép cơ sở ngừng phần việc không tiếp tục mà vẫn giải thích được toàn bộ chuỗi sự kiện: người bệnh đã đến lúc nào, phần nào đã thực hiện, phần nào được hủy, kết quả nào đang có hiệu lực, ai đã duyệt và tiền của từng bên đang ở đâu.

Trước phát sinh dịch vụ, trọng tâm là xác minh thật sự chưa bắt đầu, đóng đúng phần chờ và xử lý tạm ứng nếu có. Sau phát sinh, trọng tâm chuyển sang giữ phần đã diễn ra, xin xác nhận theo thẩm quyền cho phần đang thực hiện, điều chỉnh từng dòng và tách rõ kết quả khỏi thu/hoàn. Một trạng thái “đã hủy” không thể thay thế toàn bộ các bằng chứng đó.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu cho phiên bản FHIR R4 4.0.1. Chúng dùng để tra cứu ý nghĩa trạng thái và cấu trúc thông tin, không quy định mức phí, tỷ lệ bảo hiểm, điều kiện hoàn hay toàn bộ quy trình phê duyệt của cơ sở trong các ca giả lập.

1. [HL7 FHIR R4: EncounterStatus](https://hl7.org/fhir/R4/valueset-encounter-status.html). Tra cứu khác biệt giữa `cancelled`, `finished` và `entered-in-error` khi ánh xạ kết cục lượt sau yêu cầu hủy tiếp nhận.
2. [HL7 FHIR R4: RequestStatus](https://hl7.org/fhir/R4/valueset-request-status.html). Tra cứu vòng đời `ServiceRequest.status`, đặc biệt `revoked`, `completed` và `entered-in-error`, để không dùng trạng thái lượt thay cho yêu cầu dịch vụ.
3. [HL7 FHIR R4: DiagnosticReportStatus](https://hl7.org/fhir/R4/valueset-diagnostic-report-status.html). Tra cứu `final`, `amended`, `corrected`, `appended` nhằm phân biệt hiệu chỉnh/bổ sung báo cáo sau phát hành với hủy phần dịch vụ chưa thực hiện.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tham khảo tác nhân, thời điểm, đối tượng, kết cục và phạm vi sử dụng nhật ký bảo mật khi kiểm chứng truy cập/thao tác; không thay thế chứng từ tài chính hoặc quyết định nghiệp vụ.
