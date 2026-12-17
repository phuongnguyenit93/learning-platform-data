# Xác nhận người bệnh trước khi ghi nhận sự kiện lấy mẫu

> **Trọng tâm bài học:** Xác nhận một bộ tham chiếu hành chính có nguồn, phạm vi và phiên bản trước khi ghi liên kết sự kiện chính thức. **Nguyên tắc cốt lõi:** Đọc được mã không chứng minh đúng chủ thể; chỉ người có quyền với đủ căn cứ mới được xác nhận, còn bất đồng phải có chủ và lịch sử thay vì bị sửa cho khớp.

## Mục tiêu học tập

- Phân biệt một con người với hồ sơ đại diện cho người đó và với mã được in trên một thẻ giả lập.
- Thiết kế một lần xác nhận có phạm vi, nguồn, phiên bản, người chịu trách nhiệm và kết quả rõ ràng.
- Kiểm chứng tính nhất quán giữa hồ sơ, lượt, yêu cầu dịch vụ, phiếu nghiệp vụ và sự kiện nguồn trước khi xác nhận liên kết.
- Đưa bất đồng vào đúng hàng đợi, giữ chủ việc và bằng chứng thay vì tự gộp hồ sơ hoặc sửa mã cho khớp.
- Theo dõi bản đính chính, quyền truy cập và tác động tài chính riêng biệt, không biến một thao tác xác minh thành dịch vụ mới.

## 1. Phạm vi: xác nhận liên kết dữ liệu, không suy diễn sự kiện chuyên môn

Trong luồng vận hành của hệ thống y tế, một sự kiện có thể đã được nguồn có thẩm quyền xác nhận nhưng chưa được gắn đúng vào hồ sơ, lượt hoặc yêu cầu dịch vụ. Nếu phần mềm coi việc quét được một mã là đã xác nhận đúng người, sự kiện có thể bị lưu vào nhầm hồ sơ. Nếu phần mềm sửa mã người bệnh trực tiếp để hết cảnh báo, bằng chứng ban đầu lại biến mất.

Bài này phân tích **cổng xác nhận hành chính trước khi ghi nhận liên kết chính thức của một sự kiện**: bản ghi người bệnh nào đang được tham chiếu, căn cứ xác nhận nào đang có hiệu lực, yêu cầu thuộc lượt nào, mã sự kiện đến từ đâu và ai được quyết định khi có bất đồng. Nội dung BA cơ bản đã có trong BUSINESS_ANALYSIS; ở đây chỉ áp dụng vào ranh giới dữ liệu và trách nhiệm của BUSINESS_DOMAIN_HEALTHCARE.

> **Giới hạn bắt buộc:** Toàn bộ hồ sơ, người dùng, thẻ, mã, thời điểm và số tiền trong bài đều giả lập. Người học chỉ thao tác trên **thẻ giấy quy ước và bản ghi điện tử phi sinh học**. Tên sự kiện trong đề bài là nhãn nghiệp vụ của hệ thống; mọi xác nhận chuyên môn là đầu vào đã được nguồn có thẩm quyền cung cấp, không được diễn giải hoặc tự tạo từ việc xác minh dữ liệu. Bài không hướng dẫn kỹ thuật lấy mẫu, quy trình phòng xét nghiệm, chẩn đoán hoặc điều trị. Cảnh báo trong bài chỉ chặn việc ghi liên kết chưa đủ căn cứ, không phải quyết định dừng hay trì hoãn chăm sóc thực tế.


## 2. Những đối tượng phải được phân biệt

### 2.1. Không dùng “mã người bệnh” cho toàn bộ chuỗi

| Đối tượng | Câu hỏi được trả lời | Mã giả lập trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|---|
| Chủ thể trong kịch bản | Người quy ước nào đang được nói tới? | `SUB-A` | Không tự biết hồ sơ nào ở mọi hệ thống là của chủ thể này |
| Hồ sơ người bệnh | Bản ghi nào tại cơ sở đang đại diện cho chủ thể? | `HS-A/v4` | Hồ sơ tồn tại không chứng minh một lần xác nhận vừa diễn ra |
| Định danh nghiệp vụ | Mã nào, do nơi nào cấp, có hiệu lực tới đâu? | `FAC-A:NB-041` | Cùng chuỗi ký tự ở cơ sở khác không chắc cùng ý nghĩa |
| Lịch hẹn | Thời điểm được bố trí trong kịch bản nào? | `LH-A` | Lịch đúng không chứng minh sự kiện đã xảy ra |
| Lượt phục vụ | Ngữ cảnh tiếp nhận nào của hồ sơ? | `LK-A` | Kết thúc lượt không chứng minh mọi công việc đã khép lại |
| Yêu cầu dịch vụ | Phạm vi nào đã được người có quyền xác nhận? | `YC-A/v2` | Yêu cầu hiện hữu không chứng minh thực hiện hoặc kết quả |
| Phiếu nghiệp vụ | Bản trình bày nào đang tập hợp các tham chiếu? | `PH-A/v3` | Phiếu mới in không tự làm phiên bản nguồn mới hơn |
| Thẻ mã phi sinh học | Vật mang mã giả lập được dùng để thử đối chiếu | `CARD-A/02` | Đọc được mã chỉ chứng minh nhận được chuỗi mã |
| Lần xác nhận hành chính | Ai đã kiểm chứng những liên kết nào trên bản nào? | `XN-A/01` | Xác nhận của hôm trước không tự áp dụng cho yêu cầu hiện tại |
| Khẳng định sự kiện nguồn | Nguồn có thẩm quyền đã gửi đầu vào nào? | `EV-SRC-02` | Đã nhận thông điệp không đồng nghĩa liên kết đích đã được xác nhận |
| Liên kết sự kiện chính thức | Sự kiện nguồn đang gắn vào bộ tham chiếu nào? | `LK-SK-02/v1` | Liên kết được xác nhận không chứng minh đã thanh toán |
| Hồ sơ bất đồng | Ai xử lý một mâu thuẫn cụ thể? | `CASE-ID-02` | Mở hồ sơ bất đồng không tự đổi danh tính hoặc hủy dịch vụ |

Tại một thời điểm, mỗi đối tượng cần có định danh riêng và nguồn quản lý rõ ràng. Một màn hình có thể hiển thị chúng cùng nhau, nhưng không được làm mất ranh giới quyền hoặc vòng đời.

### 2.2. Mã cần có miền cấp

Hai hệ thống có thể cùng phát hành chuỗi `041`. So sánh riêng phần `041` là không đủ. Trong ca giả lập, một định danh đầy đủ gồm:

```text
Miền cấp: FAC-A
Loại định danh: hồ sơ nội bộ giả lập
Giá trị: NB-041
Nguồn quản lý: REG-A
Trạng thái hiệu lực: còn dùng trong kịch bản
Phiên bản nguồn: HS-A/v4
```

Miền cấp và loại mã giúp tránh nối nhầm mã lượt, mã hồ sơ và mã thẻ. Phiên bản nguồn cho phép giải thích người thao tác đã nhìn dữ liệu nào, nhưng không tự chứng minh dữ liệu đó đúng ngoài thực tế.

Mã kỹ thuật của tài nguyên, định danh nghiệp vụ và số hiển thị trên giao diện có thể khác nhau. BA cần ghi rõ trường nào dùng để tham chiếu, trường nào chỉ để tìm kiếm, trường nào được phép thay đổi theo chính sách của tình huống.

## 3. “Đã xác nhận” phải có phạm vi cụ thể

Một cờ `identity_verified = true` thường không đủ. Người dùng không biết cờ đó được tạo cho lần tiếp nhận nào, căn cứ vào nguồn nào, có trước hay sau khi sửa hồ sơ, hoặc có còn dùng được khi yêu cầu đã thay đổi.

### 3.1. Một lần xác nhận là một bản ghi nghiệp vụ

| Thành phần | Cần lưu | Vì sao cần |
|---|---|---|
| Đối tượng đích | Hồ sơ, lượt và yêu cầu đang được xác nhận | Tránh lấy xác nhận của lượt khác để dùng lại |
| Dữ liệu được nhìn thấy | Mã và phiên bản bản ghi nguồn | Có thể dựng lại ngữ cảnh tại lúc xác nhận |
| Căn cứ đối chiếu | Tham chiếu bằng chứng đã được phép dùng | Không thay bằng lời mô tả “đã kiểm tra” không có nguồn |
| Người thực hiện | Tài khoản, vai trò, cơ sở, phạm vi phân công | Chứng minh thao tác thuộc quyền tại thời điểm đó |
| Người quyết định khi có bất đồng | Vai trò và quyết định liên kết | Tách người nhập khỏi người có quyền sửa liên kết |
| Thời điểm | Thời điểm kiểm chứng và thời điểm hệ thống ghi nhận | Phân biệt việc xảy ra trước nhưng được nhập sau |
| Kết quả | Khớp theo phạm vi, bất đồng, chưa đủ căn cứ hoặc hết hiệu lực | Không ép mọi tình huống về có/không |
| Điều kiện phải xác nhận lại | Thay đổi hồ sơ, lượt, yêu cầu hoặc bằng chứng liên quan | Không dùng một xác nhận vô hạn |
| Quan hệ với lần cũ | Bản nào bị thay thế, lý do và phê duyệt | Giữ lịch sử thay vì viết đè |

Các tên trạng thái trong bài là thiết kế nội bộ phục vụ học tập, không phải bộ mã bắt buộc của FHIR.

### 3.2. Chính sách đối chiếu là đầu vào của cơ sở giả lập

Trong bài tập, cơ sở `FAC-A` quy định mỗi lần xác nhận cần hai nhóm căn cứ hành chính đã được phê duyệt trước:

1. Một tham chiếu từ nguồn đăng ký có thẩm quyền, nêu mã hồ sơ và phiên bản hiện hành.
2. Một tham chiếu gắn với lượt/yêu cầu đang xử lý, do nguồn quản lý lượt cung cấp và được vai trò xác nhận cho phép sử dụng.

Đây là **giả định của kịch bản**, không phải hướng dẫn xác minh danh tính người bệnh ngoài thực tế và không phải yêu cầu hai định danh do FHIR đặt ra. Không dùng hai lần đọc cùng một trường trên cùng một bản sao để giả thành hai nguồn độc lập. Khi chính sách thực tế khác, mô hình phải biểu diễn được chính sách đã được đơn vị có thẩm quyền ban hành.

Đối chiếu thành công chỉ mang ý nghĩa: các bằng chứng được cấp trong kịch bản nhất quán với bộ tham chiếu cần ghi. Nó không cho phép phần mềm tự xác nhận một sự kiện chuyên môn, không thay thế quyết định về quyền sử dụng dữ liệu và không tự chuyển toàn bộ hồ sơ sang bên khác.

## 4. Các cổng kiểm soát trước khi ghi liên kết chính thức

### 4.1. Kiểm tra theo lớp

| Lớp | Câu hỏi kiểm soát | Nếu chưa đạt |
|---|---|---|
| Quyền | Người thao tác có được xác nhận liên kết này, ở cơ sở/lượt này không? | Từ chối thao tác vượt quyền; giữ đầu mối theo dõi |
| Định danh nguồn | Mã đang đọc thuộc miền cấp và loại mã nào? | Ghi chưa xác định, không suy từ chuỗi gần giống |
| Hồ sơ hiện hành | Tham chiếu có đúng hồ sơ và phiên bản được phép dùng không? | Lấy lại tham chiếu hợp lệ hoặc chuyển xác minh |
| Lượt | Lượt có liên kết tới đúng hồ sơ theo phiên bản được duyệt không? | Mở bất đồng liên kết; không đổi mã để khớp màn hình |
| Yêu cầu | Yêu cầu hiện hành có cùng ngữ cảnh và phạm vi được chấp nhận không? | Không nhận xác nhận cho yêu cầu cũ thay yêu cầu mới |
| Căn cứ | Đủ các nhóm căn cứ theo chính sách giả lập chưa? | `INSUFFICIENT_EVIDENCE`; chưa kết luận sai người |
| Nguồn sự kiện | Có khẳng định nguồn hợp lệ, mã sự kiện và phiên bản không? | Giữ việc xác minh nguồn riêng, không tự tạo sự kiện |
| Nhất quán cuối | Các tham chiếu vừa được kiểm có còn hiệu lực lúc lưu không? | `VERSION_CONFLICT`; kiểm chứng lại phần bị ảnh hưởng |
| Chống ghi lặp | Sự kiện và yêu cầu ghi liên kết này đã được xử lý chưa? | Trả kết quả lần trước nếu cùng nội dung; không tạo bản thứ hai |

Không nên triển khai các lớp thành một thông báo mơ hồ “không hợp lệ”. Người xử lý cần biết phạm vi nào chưa đạt, bằng chứng nào cần bổ sung và ai đang sở hữu việc đó.

### 4.2. Xác nhận phải gắn với cùng một bộ tham chiếu

Bộ tham chiếu của bài có thể mô tả như sau:

```text
CONFIRMATION_SCOPE
  cơ sở       = FAC-A
  hồ sơ       = HS-A/v4
  lượt        = LK-A/v2
  yêu cầu     = YC-A/v2
  phiếu       = PH-A/v3
  thẻ giả lập = CARD-A/02
  nguồn       = SRC-A
  sự kiện     = EV-SRC-02/v1
  chính sách  = ID-POL/1
```

Nếu `YC-A/v2` trở thành `YC-A/v3` trước khi lưu, không được lặng lẽ thay giá trị trong bản xác nhận thành v3. Cần kiểm tra thay đổi có ảnh hưởng phạm vi đã xác minh không, theo chính sách đã nêu. Trong ca học tập, thay đổi liên kết hồ sơ hoặc lượt bắt buộc xác nhận lại; thay đổi chú thích hiển thị không liên quan có thể được người có quyền kết luận là không ảnh hưởng, nhưng vẫn lưu căn cứ.

### 4.3. Không lấy tiền làm bằng chứng đúng người

Biên lai có thể giúp truy vết một giao dịch tài chính đã được phân bổ. Nó không tự chứng minh người đang được nhắc trong thông điệp là chủ thể của yêu cầu, không thay thế kiểm chứng liên kết và không cho phép thay đổi hồ sơ. Quyền lợi dự kiến của bên chi trả cũng không phải bằng chứng về sự kiện chuyên môn.

## 5. Thiết kế trạng thái: tách xác minh, sự kiện và tài chính

Nên giữ ít nhất bốn chiều:

| Chiều | Trạng thái nội bộ minh họa | Ý nghĩa |
|---|---|---|
| Xác nhận hành chính | `DRAFT`, `CHECKING`, `CONFIRMED`, `DISPUTED`, `INSUFFICIENT_EVIDENCE`, `SUPERSEDED` | Tiến trình kiểm chứng bộ tham chiếu |
| Thông điệp nguồn | `RECEIVED`, `SOURCE_VERIFIED`, `SOURCE_DISPUTED` | Đã nhận và xác minh nguồn ở mức nào |
| Liên kết sự kiện | `UNLINKED`, `LINK_PENDING`, `LINK_CONFIRMED`, `LINK_REVIEW_REQUIRED`, `LINK_SUPERSEDED` | Sự kiện đang được nối vào đối tượng nào và có tranh chấp không |
| Tài chính | `NO_CHANGE`, `REVIEW_OPEN`, `ADJUSTMENT_APPROVED`, `REFUND_PENDING`, `REFUND_CONFIRMED` | Các việc tài chính có bằng chứng riêng |

Một thông điệp nguồn hợp lệ vẫn có thể chưa được liên kết vì dữ liệu đích bất đồng. Ngược lại, dữ liệu hồ sơ khớp chưa cho phép tạo khẳng định nguồn khi chưa có đầu vào đó.

```mermaid
flowchart TD
    A["Nhận bộ tham chiếu giả lập"] --> B["Kiểm tra quyền và phạm vi"]
    B --> C{Đủ quyền?}
    C -- Không --> D["Từ chối thao tác và giao đầu mối"]
    C -- Có --> E["Đối chiếu căn cứ và phiên bản"]
    E --> F{Nhất quán và đủ căn cứ?}
    F -- Không --> G["Mở hàng đợi bất đồng có chủ việc"]
    G --> H["Nhận quyết định từ vai trò được phép"]
    H --> E
    F -- Có --> I["Kiểm lại phiên bản ở điểm lưu"]
    I --> V{Phiên bản còn phù hợp?}
    V -- Không --> G
    V -- Có --> J{Nguồn sự kiện hợp lệ?}
    J -- Chưa --> K["Giữ liên kết chờ nguồn được xác minh"]
    J -- Có --> L["Xác nhận liên kết đúng phạm vi"]
    L --> M["Lưu lịch sử và kết quả chống lặp"]
```

Sơ đồ không mô tả hoạt động chuyên môn. Nhánh từ chối hoặc chờ chỉ áp dụng cho tác vụ ghi liên kết của phần mềm trong ca giả lập.

## 6. Hàng đợi bất đồng phải giữ được trách nhiệm

### 6.1. Bất đồng không đồng nghĩa đã xác định sai người

Bốn tình huống cần tách riêng:

- **Thiếu dữ kiện:** chưa có nguồn đăng ký hiện hành; chưa kết luận khớp hay không khớp.
- **Mâu thuẫn dữ kiện:** nguồn đăng ký nêu hồ sơ A nhưng phiếu hiện hành tham chiếu hồ sơ B.
- **Nghi hồ sơ trùng:** có hai hồ sơ có một số thuộc tính giống nhau, chưa có quyết định của quản trị định danh.
- **Nguồn sự kiện đang bị tranh chấp:** chưa đủ căn cứ khẳng định thông điệp thuộc yêu cầu đang xử lý, dù hồ sơ và lượt có thể đã đúng.

Nếu giao diện chỉ có nút “bỏ qua”, người dùng dễ dùng nó cho cả bốn trường hợp. Cần các đường xử lý theo vai trò và đủ bằng chứng, không biến cảnh báo thành thủ tục bấm cho qua.

### 6.2. Bản ghi bất đồng tối thiểu

| Trường | Giá trị minh họa | Quy tắc |
|---|---|---|
| Mã vụ việc | `CASE-ID-02` | Duy nhất, không dùng lại cho tranh chấp khác |
| Loại bất đồng | `SUBJECT_REFERENCE_MISMATCH` | Chỉ mô tả loại dữ liệu mâu thuẫn |
| Bộ tham chiếu đang xét | `HS-A/v4`, `LK-A/v2`, `YC-A/v2` | Giữ ảnh chụp tham chiếu đã thấy |
| Dữ kiện mâu thuẫn | Thẻ giả lập đọc ra `HS-B` | Không ghi thêm thông tin nhạy cảm không cần thiết |
| Nguồn bằng chứng | `REG-A/ASSERT-09`, `VIS-A/ASSERT-11` | Có miền nguồn, phiên bản và quyền sử dụng |
| Chủ theo dõi | `COORD-01` | Giữ trách nhiệm cho tới khi có nhận bàn giao hợp lệ |
| Người quyết định | `ID-MGR-01` hoặc vai trò được chỉ định | Không mặc định người thao tác có quyền quyết định |
| Việc được phép tiếp tục | Đối chiếu nguồn, bổ sung căn cứ theo phân quyền | Không suy ra cho phép hoặc cấm hoạt động chuyên môn |
| Mốc rà soát | 10:30 trong ca giả lập | Là hẹn kiểm tra hành chính, không phải thời hạn lâm sàng |
| Kết luận | Chưa kết luận hoặc mã quyết định có phiên bản | Không tự đóng vì hết giờ |
| Tác động sau kết luận | Xác nhận lại liên kết, thông báo đúng quyền, rà soát phí nếu cần | Mỗi tác động là công việc riêng |

### 6.3. Bàn giao không bỏ rơi vụ việc

Khi `COORD-01` đề nghị `COORD-02` tiếp nhận, chủ theo dõi chưa đổi chỉ vì thông báo đã gửi. `COORD-02` phải có quyền và xác nhận nhận đúng vụ việc/phiên bản/phạm vi. Nếu bị từ chối hoặc hết hạn phản hồi, chủ cũ hoặc đầu mối giám sát theo chính sách vẫn được ghi rõ.

Quản trị định danh quyết định ánh xạ hồ sơ; quản trị yêu cầu quyết định liên kết yêu cầu; nguồn sự kiện chịu trách nhiệm về khẳng định nguồn; viện phí xử lý nghĩa vụ và tiền. Một người nhận vụ việc không tự được cấp tất cả các quyền đó.

## 7. Quyền truy cập và khả năng sửa sai

| Vai trò giả lập | Có thể làm | Không được làm chỉ từ vai trò này |
|---|---|---|
| Nhân viên ghi nhận `REC-01` | Mở đúng hàng đợi, đọc trường tối thiểu, tạo lần xác nhận nháp, trình bất đồng | Gộp hồ sơ, đổi chủ thể nguồn, duyệt hoàn hoặc tự chứng nhận sự kiện nguồn |
| Người xác nhận `VER-01` | Xác nhận bộ tham chiếu đúng phạm vi khi đủ căn cứ | Dùng xác nhận của lượt khác hoặc bỏ qua xung đột phiên bản |
| Quản trị định danh `ID-MGR-01` | Ban hành quyết định ánh xạ/sửa liên kết hồ sơ theo thẩm quyền đã cấp | Tự đổi trạng thái yêu cầu hoặc sửa chứng từ tiền |
| Đầu mối nguồn `SRC-OWNER-01` | Xác minh, đính chính khẳng định nguồn theo quy trình | Sửa dữ liệu đích của hệ thống khác mà không có quyền |
| Điều phối `COORD-01` | Theo dõi vụ việc, hạn hành chính, bàn giao và kết quả xử lý | Xem toàn bộ dữ liệu chuyên môn hoặc tự xác định danh tính |
| Viện phí `FIN-01` | Đối chiếu phí/thu/hoàn đúng liên kết và phê duyệt | Dùng giao dịch tiền để tự đổi hồ sơ hoặc kết luận sự kiện |
| Người kiểm toán `AUD-01` | Xem lịch sử theo mục đích và quyền đã cấp | Sửa lịch sử cho báo cáo hết lỗi |

Quyền cần được kiểm tra tại lúc thao tác có hiệu lực. Việc người dùng đã mở màn hình từ trước không bảo đảm quyền vẫn còn khi lưu. Nếu bị thu hồi quyền giữa chừng, hệ thống ghi kết quả từ chối cần thiết và chuyển đầu mối; không xuất thêm dữ liệu để người dùng tiếp tục ngoài hệ thống.

### 7.1. Sửa liên kết bằng một quyết định mới

Một liên kết đã được xác nhận có thể bị phát hiện sai về sau. Không sửa ngầm từ `HS-B` thành `HS-A` trên bản cũ. Cần giữ:

1. Bản liên kết cũ và các sự kiện từng sử dụng nó.
2. Hồ sơ rà soát, phạm vi ảnh hưởng và nguồn có thẩm quyền kết luận.
3. Quyết định mới có lý do, người duyệt, thời điểm hiệu lực và phiên bản.
4. Bản liên kết mới hoặc quan hệ đính chính tham chiếu bản cũ.
5. Danh sách công việc phụ thuộc cần xác nhận lại theo quyền.

Nếu nguồn sự kiện cần đính chính, điều đó thuộc trách nhiệm của nguồn; phần mềm đích không giả mạo một bản nguồn mới. Quyết định gộp hồ sơ cũng không tự cho phép đổi mọi liên kết lịch sử hoặc chuyển tiền giữa tài khoản.

### 7.2. Phân biệt giờ sự kiện và giờ ghi nhận

Một nguồn có thể gửi thông điệp lúc 10:20 nhưng khẳng định sự kiện được ghi nhận tại nguồn lúc 10:05. Hệ thống cần lưu cả hai, cùng miền thời gian và nguồn đồng hồ được cơ sở quy định. Không dùng giờ nhận làm giờ sự kiện để tạo lịch sử đẹp; cũng không tự tin vào giờ do bên gửi khai nếu đang có tranh chấp về nguồn.

Khi chạy lại báo cáo, cần nêu mốc nghiệp vụ, thời điểm trích xuất và phiên bản dữ kiện đã biết. Báo cáo lập trước khi nhận một bản đính chính không được viết lại để có vẻ đã biết bản đính chính từ đầu.

## 8. Sản phẩm mẫu: thẻ giả lập đúng định dạng nhưng sai tham chiếu

### 8.1. Dữ kiện được cấp

Cơ sở giả lập `FAC-A` có một bảng thử nghiệm chỉ chứa mã và thẻ giấy quy ước, không có dữ liệu hay vật liệu thật. Ngày học tập `D`, tất cả giờ dùng UTC+07:00.

| Đối tượng | Dữ kiện ban đầu |
|---|---|
| Hồ sơ chính | `HS-A/v4`, định danh `FAC-A:NB-041`, đại diện `SUB-A` trong bộ đề |
| Hồ sơ khác | `HS-B/v2`, định danh `FAC-A:NB-042`, đại diện `SUB-B` |
| Lượt chính | `LK-A/v2` thuộc `HS-A/v4` |
| Yêu cầu chính | `YC-A/v2` thuộc `LK-A/v2`, phạm vi dịch vụ trừu tượng `DV-A` |
| Phiếu hiện hành | `PH-A/v3` tham chiếu `HS-A/v4`, `LK-A/v2`, `YC-A/v2` |
| Thẻ được đưa vào đối chiếu | `CARD-B/01`, đọc ra `FAC-A:NB-042`, không phải định danh trên phiếu |
| Khẳng định nguồn | `EV-SRC-02/v1` đã được nguồn có thẩm quyền xác minh; tham chiếu nguồn nêu `YC-A/v2` và `HS-A/v4` |
| Quyền người nhập | `REC-01` được tạo nháp và vụ việc; không được đổi liên kết hồ sơ |
| Người xác nhận | `VER-01` được xác nhận liên kết sau khi đủ căn cứ theo `ID-POL/1` |
| Chủ vụ việc | `COORD-01`; quản trị định danh `ID-MGR-01` xử lý mâu thuẫn thẻ |

Đầu vào `EV-SRC-02/v1` được coi là một khẳng định có nguồn đã được cấp sẵn. Người học không tạo, thực hiện hoặc xác minh nội dung chuyên môn của sự kiện. Bài chỉ quyết định **khi nào dữ kiện đã cấp đủ căn cứ để nối vào đúng bản ghi đích**.

### 8.2. Sổ sự kiện hành chính

| Mốc | Sự kiện trong bài tập | Trạng thái và trách nhiệm |
|---|---|---|
| 10:00 | `REC-01` mở `PH-A/v3` và đối chiếu `CARD-B/01` | Tạo `XN-A/01` nháp; phát hiện mã thẻ khác tham chiếu phiếu |
| 10:01 | Hệ thống kiểm tra quyền và phiên bản | Quyền tạo vụ việc đạt; chưa cho xác nhận liên kết |
| 10:02 | Tạo `CASE-ID-02` | `DISPUTED`; `COORD-01` theo dõi, `ID-MGR-01` được đề nghị xử lý; giữ cả dữ kiện đã thấy |
| 10:03 | Nhận lại cùng yêu cầu ghi với mã `REQ-LINK-02` | Trả cùng mã vụ việc; không tạo sự kiện thứ hai, không tăng phí |
| 10:06 | `ID-MGR-01` nhận đúng vụ việc | Có xác nhận nhận phạm vi; quyền quyết định theo phân công được kiểm tra |
| 10:12 | Nhận quyết định `QD-ID-02/v1` từ người có quyền | Bộ đề xác định thẻ đưa vào là thẻ giả lập không thuộc yêu cầu này; không có căn cứ gộp `HS-A` và `HS-B` |
| 10:14 | Nguồn quản lý cấp tham chiếu thẻ đúng `CARD-A/02`; hai nhóm căn cứ hành chính hợp lệ được cung cấp | Lưu quan hệ thay thế vật mang mã dùng trong lần đối chiếu; không sửa nội dung `CARD-B/01` để giả thành A |
| 10:16 | `VER-01` đối chiếu lại với `PH-A/v3`, `YC-A/v2`, `LK-A/v2`, `HS-A/v4` | Tạo `XN-A/02` thay `XN-A/01`, `CONFIRMED` theo `ID-POL/1`; giữ lần nháp bất đồng |
| 10:17 | Kiểm lại phiên bản và khẳng định nguồn trước lưu | Các tham chiếu không đổi; tạo đúng một `LK-SK-02/v1` trỏ `EV-SRC-02/v1` tới bộ đích A |
| 10:18 | Lưu kết quả và dấu vết | Đóng phạm vi xử lý bất đồng thẻ; các công việc tài chính độc lập vẫn có trạng thái riêng |

**Điều không xảy ra:** không có thao tác gộp A/B, không thay đổi nội dung sự kiện nguồn, không ghi một sự kiện chuyên môn mới, không tự tạo kết quả và không sinh phí vì đã quét lại thẻ.

### 8.3. Đầu ra cần đọc lại được

```text
VỤ VIỆC CASE-ID-02
Kết luận hành chính: thẻ đối chiếu ban đầu không thuộc bộ đích đang xét
Căn cứ: QD-ID-02/v1; tham chiếu nguồn REG-A/ASSERT-09 và VIS-A/ASSERT-11
Xác nhận bị thay thế: XN-A/01 (nháp có bất đồng)
Xác nhận hiện hành: XN-A/02
Bộ đích: HS-A/v4 -> LK-A/v2 -> YC-A/v2 -> PH-A/v3
Khẳng định nguồn: EV-SRC-02/v1
Liên kết chính thức: LK-SK-02/v1
Trách nhiệm: VER-01 xác nhận; COORD-01 theo dõi đóng vụ việc
Tài chính: không thay đổi do đối chiếu thẻ
```

Mẫu trên là biên bản học tập, không phải schema FHIR hay tài liệu dùng cho nghiệp vụ thật. Đầu ra cần phân biệt thông tin do nguồn khẳng định, thông tin do người xác nhận kiểm chứng và thông tin hệ thống chỉ suy ra từ quy tắc hành chính đã được duyệt.

### 8.4. Các nhánh độc lập của cùng bộ dữ kiện

- **Phiếu đổi trước lúc lưu:** nếu `PH-A/v4` đổi yêu cầu sang một tham chiếu khác lúc 10:16:30, không lưu xác nhận như thể vẫn đang dùng v3. Trả xung đột, giữ lần đã kiểm và giao xác nhận lại phần ảnh hưởng.
- **Chỉ có một nhóm căn cứ:** trả thiếu căn cứ, không kết luận A và B là cùng người hoặc khác người ngoài dữ kiện được cấp. Vụ việc có chủ và mốc rà soát.
- **Nguồn đính chính tham chiếu:** giữ `EV-SRC-02/v1`; nhận bản nguồn mới có quan hệ đính chính, mở rà soát ảnh hưởng, không sửa bản nguồn cũ tại hệ thống đích.
- **Nguồn chưa truy cập được:** giữ trạng thái chưa đủ căn cứ cho nguồn chưa xác minh. Nếu một khẳng định hợp lệ vẫn đang có và không bị tranh chấp, việc mất kết nối không tự làm bằng chứng đã biết biến mất; xử lý theo phạm vi dữ liệu hiện có.
- **Hai người cùng xác nhận:** tại điểm lưu, chỉ một kết quả hợp lệ được chấp nhận cho cùng bộ tham chiếu và khóa tác vụ. Lần còn lại nhận kết quả đã lưu hoặc xung đột nếu nội dung khác; không tạo hai liên kết có hiệu lực.
- **Phát hiện sai sau khi đã có liên kết:** mở `LINK_REVIEW_REQUIRED`, xác định công việc phụ thuộc và người có quyền; không xóa lịch sử hoặc tự thay toàn bộ A thành B.

### 8.5. Bộ sản phẩm nghiệm thu và lý do thiết kế

Bộ đầu ra của `CASE-ID-02` tại 10:18 gồm biên bản ở mục 8.3, bảng kiểm soát dưới đây, các sự kiện đã lưu và tiêu chí nghiệm thu. Chỉ người có quyền xem phần tương ứng; bảng tổng hợp phục vụ bài tập không phải màn hình mở chung cho mọi vai trò.

| Thành phần | Kết quả cuối nhánh thành công | Bằng chứng và giới hạn |
|---|---|---|
| Vụ việc thẻ | Đã giải quyết bất đồng của đúng phiếu `PH-A/v3` | `QD-ID-02/v1`; không kết luận gộp A/B |
| Xác nhận ban đầu | Giữ `XN-A/01` và dấu vết nháp có bất đồng | Được thay thế bởi `XN-A/02`, không biến thành một lần khớp từ đầu |
| Xác nhận hiện hành | `XN-A/02`, `CONFIRMED` trong bộ `HS-A/v4`, `LK-A/v2`, `YC-A/v2`, `PH-A/v3` | `VER-01`, `ID-POL/1`, `CARD-A/02`, hai căn cứ đã cấp; kiểm lại tại điểm lưu 10:17 |
| Khẳng định nguồn | Giữ nguyên `EV-SRC-02/v1` | Nguồn có thẩm quyền chịu trách nhiệm; việc đối chiếu không tạo khẳng định mới |
| Liên kết chính thức | Đúng một `LK-SK-02/v1` tới bộ đích A | Tham chiếu xác nhận và phiên bản nguồn; có dấu vết chống ghi lặp |
| Trách nhiệm | `COORD-01` đối chiếu đủ đầu ra để đóng phạm vi bất đồng; các tác vụ khác giữ chủ riêng | `ID-MGR-01` kết luận định danh; `VER-01` xác nhận liên kết; không cấp quyền tài chính cho điều phối |
| Tiền và nội dung nguồn | Không đổi do xử lý thẻ | Nhánh hủy trùng tại mục 9 có quyết định và chứng từ riêng, không được suy ra từ biên bản này |

**Bốn lựa chọn thiết kế cần giải thích được:**

1. **Định danh gồm miền cấp, không chỉ chuỗi hiển thị:** `FAC-A:NB-041` và `FAC-A:NB-042` cho thấy mâu thuẫn ở bản đang xét; giữ cả giá trị đã đọc giúp giải thích vì sao mở vụ việc. Trong trường hợp khác miền cấp, chỉ cùng chuỗi cũng chưa cho phép kết luận cùng chủ thể.
2. **Xác nhận gắn bộ phiên bản:** lưu `XN-A/02` cùng bốn bản đích và hai căn cứ để chứng minh người xác nhận đã thấy gì. Kiểm lại ở 10:17 tránh việc một bản xác nhận vừa lập bị dùng cho tham chiếu đã đổi.
3. **Tách khẳng định nguồn khỏi liên kết đích:** sự kiện nguồn đã được cấp sẵn vẫn giữ nguyên trong lúc thẻ bất đồng. Chỉ liên kết chưa đủ căn cứ bị chặn; không tạo sự kiện mới, không sửa nội dung nguồn và không biến cảnh báo dữ liệu thành quyết định chăm sóc.
4. **Đóng đúng phạm vi, giữ trách nhiệm và các sổ độc lập:** kết luận thẻ được đóng khi đủ biên bản/xác nhận/liên kết/nhật ký. Hồ sơ tài chính, nếu có, vẫn đòi hỏi quyền và bằng chứng riêng; một kết luận định danh không phải lệnh hủy hay chứng từ chi.

| Mã ca | Given — Dữ kiện | When — Hành động | Then — Đầu ra kiểm chứng được |
|---|---|---|---|
| GWT-01 | `PH-A/v3` trỏ A, `CARD-B/01` đọc ra B; `REC-01` chỉ được tạo nháp/vụ việc | Trình bộ tham chiếu ban đầu | Giữ `XN-A/01` nháp bất đồng, một `CASE-ID-02` có chủ; chưa tạo liên kết chính thức hoặc sửa A/B |
| GWT-02 | Có `QD-ID-02/v1`, `CARD-A/02`, đủ hai căn cứ và `EV-SRC-02/v1`; quyền/phiên bản vẫn hợp lệ | `VER-01` xác nhận và kiểm lại lúc lưu 10:17 | Một `XN-A/02` hiện hành và một `LK-SK-02/v1`; truy được lần nháp và quyết định; tiền không tự đổi |
| GWT-03 | `REQ-LINK-02` đã có kết quả xử lý cho cùng nội dung | Nhận lại chính yêu cầu đó | Trả kết quả đã lưu phù hợp với lần yêu cầu; giữ dấu vết nhận lại, không thêm vụ việc/liên kết/phí. Nếu nội dung khác thì ghi xung đột, không ghi đè |
| GWT-04 | Bộ đã kiểm ở 10:16 còn `PH-A/v3` nhưng bản v4 đổi yêu cầu lúc 10:16:30 | Cố lưu bằng v3 lúc 10:17 | Không cam kết liên kết dựa trên bản cũ; giữ lần đã kiểm, giao xác nhận lại phần ảnh hưởng; không tự điền v4 vào lịch sử |
| GWT-05 | Vai trò chỉ được xem hoặc quyền xác nhận vừa hết hiệu lực | Gửi thao tác xác nhận | Từ chối đúng thao tác, nhật ký tối thiểu và đầu mối tiếp tục rõ; không xuất thêm dữ liệu hoặc đóng vụ việc cho hết cảnh báo |

**Nhánh biên để nghiệm thu lại:** bắt đầu riêng từ thời điểm 10:16, cho `PH-A/v4` thay tham chiếu như GWT-04. Đầu ra hợp lệ là hồ sơ cần xác nhận lại, không phải bảng nhánh thành công đã đóng. Khi nhận quyết định hoặc nguồn đính chính sau đó, giữ các bản đã dùng và liệt kê phụ thuộc cần rà soát; không gộp nhánh này với kết quả 10:18 để tạo hai liên kết cùng hiệu lực.

## 9. Hủy yêu cầu trùng và xử lý tiền là quy trình riêng

Nhánh tài chính dưới đây **độc lập** với việc chọn nhầm thẻ trong ca chính. Nó chỉ cho thấy vì sao sửa liên kết hoặc quyết định về hồ sơ không tự chứng minh đã hoàn tiền.

### 9.1. Dữ kiện tài chính giả lập

Hai yêu cầu cùng ở tài khoản học tập `TK-A`; quản trị yêu cầu đã được cấp một quyết định riêng xác nhận `YC-DUP` là yêu cầu nhập trùng, chưa có thực hiện thuộc yêu cầu này, được hủy toàn bộ và không có phí hủy. Quyết định đó không được suy từ tên giống nhau hoặc từ sự cố thẻ.

| Yêu cầu | Phí trước điều chỉnh | Người bệnh chịu | Bên chi trả giả lập chịu | NB đã nộp | Bên chi trả đã trả |
|---|---:|---:|---:|---:|---:|
| `YC-A` còn hiệu lực | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| `YC-DUP` được duyệt hủy | 300.000 | 150.000 | 150.000 | 150.000 | 0 |
| Tổng trước điều chỉnh | 800.000 | 350.000 | 450.000 | 350.000 | 0 |

Chính sách giả lập yêu cầu hoàn khoản dư của `YC-DUP` cho người nộp có quyền nhận; không bù cho nghĩa vụ bên chi trả và không tự chuyển thành ứng trước của một yêu cầu khác. Không có khoản ngoài phạm vi này.

### 9.2. Đối soát từng bước

1. Giữ dòng phí gốc của `YC-DUP`, lập điều chỉnh -300.000 theo quyết định đã được duyệt.
2. Giảm phần NB 150.000 và phần bên chi trả 150.000. Phí hiện hành còn 500.000 = NB 200.000 + bên chi trả 300.000.
3. Khoản NB đã nộp vẫn là 350.000 cho tới khi giao dịch hoàn thành công; ghi nghĩa vụ hoàn 150.000 theo phê duyệt, liên kết khoản thu gốc.
4. Bên chi trả chưa từng trả nên không có khoản hoàn tiền cho bên này; phần phải thu còn 300.000.
5. Sau chứng từ hoàn 150.000 được xác nhận thành công, tiền NB ròng là 200.000; phải thu bên chi trả vẫn 300.000.

| Thời điểm đối soát | Phí ròng | Tiền ròng đang giữ | Phải thu | Phải hoàn còn mở |
|---|---:|---:|---:|---:|
| Sau giảm phí, trước chi hoàn | 500.000 | 350.000 | 300.000 | 150.000 |
| Sau hoàn thành công | 500.000 | 200.000 | 300.000 | 0 |

Kiểm tra trước hoàn: **500.000 = 350.000 + 300.000 − 150.000**.

Kiểm tra sau hoàn: **500.000 = 200.000 + 300.000**.

Nếu hoàn đang chờ hoặc thất bại, dùng bảng trước hoàn và giữ việc tài chính có chủ. Số tiền được duyệt không phải tiền đã chi; một mã lệnh hoàn cũng chưa phải bằng chứng thành công. Khi nhận lại thông báo thành công, đối chiếu về giao dịch cũ, không ghi hoàn lần hai.

Lần xác nhận hành chính `XN-A/02` không tăng phí 500.000, không tất toán tài khoản và không làm thay đổi phần dự kiến hay đã chấp thuận của bên chi trả. Kết luận hồ sơ định danh đúng cũng không biến số tiền còn nợ thành đã thu.

## 10. Nhật ký và nguồn gốc dữ liệu

### 10.1. Giữ được “ai, bản nào, vì sao”

Nhật ký nghiệp vụ cần trả lời:

- Ai mở và ai xác nhận một lần kiểm chứng? Người đó có vai trò gì tại thời điểm thao tác?
- Những tham chiếu và phiên bản nào được nhìn thấy? Kết quả kiểm tra quyền là gì?
- Bất đồng phát sinh ở lớp nào? Có mã vụ việc và chủ theo dõi nào?
- Kết luận đến từ ai, áp dụng cho phạm vi nào và từ thời điểm nào?
- Bản nào bị thay thế? Việc phụ thuộc nào đã được giao rà soát?
- Lần nhận thông điệp nào là gửi lại? Đã có liên kết hiệu lực nào trước đó?

Không nên sao chép toàn bộ hồ sơ vào nhật ký để “chắc chắn đủ”. Nhật ký có thể trở thành nơi lộ dữ liệu nếu chứa quá nhiều thông tin. Tham chiếu có quyền truy cập, loại dữ kiện, dấu phiên bản và kết quả thao tác thường rõ hơn một ảnh chụp không kiểm soát.

### 10.2. Tách ba loại bằng chứng

| Loại | Chứng minh điều gì | Không thay thế điều gì |
|---|---|---|
| Biên bản xác nhận nghiệp vụ | Bộ tham chiếu đã được kiểm theo chính sách và người xác nhận cụ thể | Không thay thế khẳng định sự kiện của nguồn chuyên trách |
| Bằng chứng nguồn gốc bản ghi | Bản hiện hành được tạo/đính chính từ nguồn và quyết định nào | Không tự cho phép ai cũng đọc hoặc sửa bản ghi |
| Nhật ký truy cập/thao tác | Ai đã đọc, yêu cầu sửa, bị từ chối hoặc xác nhận tại hệ thống | Không thay chứng từ tài chính hay kết luận định danh có thẩm quyền |

FHIR R4 có mô hình tham khảo riêng cho Patient, Specimen, Provenance và AuditEvent. Trong bài, chỉ sử dụng ý nghĩa dữ liệu và truy vết cần thiết; không lấy sự hiện diện của một trường hay tài nguyên làm bằng chứng đã hoàn thành một quy trình thực tế.

## 11. Chuyển nội dung thành yêu cầu kiểm thử được

| Mã | Dữ kiện đầu vào | Hành động giả lập | Kết quả mong đợi |
|---|---|---|---|
| AC-01 | Mã thẻ đúng định dạng nhưng khác bộ hồ sơ trên phiếu | Trình xác nhận | Tạo bất đồng có chủ; chưa có liên kết chính thức; không tự sửa mã |
| AC-02 | Cùng chuỗi mã nhưng miền cấp khác nhau | Đối chiếu | Hiển thị rõ miền cấp; không coi là cùng định danh chỉ vì phần giá trị giống |
| AC-03 | Hai nhóm căn cứ chưa đầy đủ | Người có quyền bấm xác nhận | Trả thiếu căn cứ; không báo đã xác định sai người |
| AC-04 | Đủ căn cứ, có nguồn sự kiện hợp lệ, phiên bản không đổi | Xác nhận liên kết | Lưu đúng một bản liên kết và một kết quả tác vụ có thể đọc lại |
| AC-05 | Phiếu/yêu cầu thay tham chiếu trước điểm lưu | Lưu dựa trên bản cũ | Trả xung đột, giữ lịch sử lần đã kiểm; không âm thầm dùng bản mới |
| AC-06 | Yêu cầu ghi cùng khóa và cùng nội dung được gửi lại | Xử lý lại | Trả kết quả đã lưu; không tạo sự kiện/phí mới |
| AC-07 | Cùng khóa nhưng nội dung tham chiếu khác | Xử lý lại | Ghi xung đột nội dung, chưa đè lên kết quả trước |
| AC-08 | Hai hồ sơ chỉ có thuộc tính hiển thị giống | Người nhập yêu cầu gộp | Không gộp tự động; chuyển người quản trị định danh theo quyền |
| AC-09 | Vai trò được xem nhưng không được quyết định liên kết | Gửi yêu cầu sửa | Từ chối đúng thao tác; không lộ thêm dữ liệu; vụ việc vẫn có chủ |
| AC-10 | Có bản nguồn đính chính sau khi liên kết | Tiếp nhận bản mới | Giữ bản cũ; mở rà soát phụ thuộc và xác nhận lại đúng phạm vi |
| AC-11 | Nhánh hủy trùng đã được duyệt, chưa có giao dịch hoàn thành công | Xem bảng tài chính | Hiện 150.000 phải hoàn, tiền đang giữ 350.000; không báo đã hoàn |
| AC-12 | Có xác nhận hoàn thành công của giao dịch cũ và nhận lại cùng thông báo | Đối soát | Thực hoàn lũy kế 150.000, không phải 300.000; giữ dấu vết lần nhận lại |

Các ca kiểm thử dùng thẻ giả lập và dữ kiện đã cấp. Không yêu cầu người học đọc hồ sơ thật, thực hiện thao tác chuyên môn hoặc đánh giá tình trạng người bệnh.

## 12. Những câu hỏi cần chốt trước khi triển khai

1. Nguồn nào có thẩm quyền đối với định danh, lượt, yêu cầu và khẳng định sự kiện? Ai nhận việc khi các nguồn bất đồng?
2. Một lần xác nhận áp dụng cho phạm vi nào; thay đổi nào làm nó cần xác nhận lại?
3. Căn cứ nào được phép sử dụng, ai phê duyệt chính sách và người xác nhận được nhìn trường nào?
4. Khi một nguồn không khả dụng, hệ thống biểu diễn thiếu căn cứ thế nào mà không bịa kết luận?
5. Ai theo dõi vụ việc khi chưa có người nhận, khi thay ca hoặc khi quyền bị thu hồi?
6. Nếu đã có liên kết sai, hệ thống nào giữ bản gốc, hệ thống nào ra bản đính chính và việc phụ thuộc nào cần rà soát?
7. Các báo cáo phân biệt mốc nghiệp vụ, thời điểm nhận, thời điểm trích xuất và phiên bản ra sao?
8. Một lần nhận lại thông điệp được nhận diện theo mã nguồn và nội dung như thế nào để không tạo thêm sự kiện hoặc khoản phí?
9. Phần tài chính nào chỉ cần thông báo tóm tắt; phần nào cần viện phí/phê duyệt riêng; người nhận hoàn được xác định theo căn cứ nào?
10. Dấu vết nào cần giữ để giải thích việc từng dùng một bản cũ, trong khi vẫn hạn chế dữ liệu được truy cập?

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách làm rõ yêu cầu |
|---|---|---|
| Xem đọc được mã là đã xác nhận đúng chủ thể | Bản ghi sai liên kết vẫn đi tiếp | Tách đọc mã, đối chiếu căn cứ và xác nhận có quyền thành các sự kiện |
| Chỉ lưu một cờ xác nhận trên hồ sơ | Không biết lần nào, lượt nào, phiên bản nào đã được kiểm | Tạo bản xác nhận có phạm vi và quan hệ thay thế |
| So mã không có miền cấp | Nối nhầm hai định danh cùng chuỗi | Lưu loại, miền cấp, giá trị và nguồn quản lý |
| Sửa mã trên phiếu cho hết cảnh báo | Không còn bằng chứng phát hiện mâu thuẫn | Giữ bản cũ; sửa qua quyết định có quyền và bản mới |
| Tự gộp hồ sơ vì thuộc tính gần giống | Thay đổi phạm vi của nhiều đối tượng ngoài vụ việc | Chỉ lập hồ sơ nghi trùng; đợi quyết định có thẩm quyền |
| Gắn trạng thái thiếu căn cứ thành sai người | Báo cáo và đường xử lý bị sai | Có trạng thái chưa kết luận, người theo dõi và mốc rà soát |
| Đóng vụ việc khi gửi thông báo | Trách nhiệm biến mất trước khi có người nhận | Bàn giao có xác nhận; giữ chủ cũ nếu chưa được chấp nhận |
| Ghi đè thời điểm nhận lên thời điểm nguồn | Lịch sử không dựng lại được | Giữ cả hai thời điểm và phiên bản dữ kiện |
| Xem điều chỉnh định danh là một dịch vụ mới | Tạo thu trùng hoặc kết quả trùng | Đối soát theo sự kiện nguồn và phạm vi có hiệu lực |
| Cho người đối soát đồng thời sửa nguồn và duyệt hoàn | Không phân biệt trách nhiệm và chứng cứ | Chỉ rõ từng hành động/quyền/phê duyệt và giao dịch tài chính riêng |
| Xóa nhật ký sau đính chính để báo hết lỗi | Mất dấu sự cố và các bên đã từng dùng bản sai | Thêm kết luận/quan hệ thay thế, giữ lịch sử theo chính sách |
| Chặn mọi hoạt động bằng cờ tài chính | Quy tắc hành chính bị diễn giải thành quyết định chăm sóc | Giới hạn cờ ở tác vụ cụ thể; quyết định/ngoại lệ thực tế thuộc người có thẩm quyền |

## Bài thực hành

Các bài là nhánh độc lập. Không cộng dồn tiền, mã vụ việc hoặc số lần xác nhận giữa các bài.

### Bài 1. Mã giống nhau nhưng khác miền cấp

Phiếu `PH-X/v2` tham chiếu `FAC-X:NB-015`. Thẻ giấy quy ước đang đọc cho ra `FAC-Y:NB-015`. Người nhập có quyền tạo nháp và vụ việc, không có quyền ánh xạ định danh giữa cơ sở. Chưa có quyết định nói hai mã cùng một chủ thể.

Hãy viết kết quả đối chiếu, mã loại bất đồng, dữ liệu tối thiểu cần giữ, chủ việc cần giao và hành động không được thực hiện. Nêu vì sao phần `NB-015` giống nhau không đủ để xác nhận liên kết.

### Bài 2. Xác nhận cũ gặp phiên bản mới

Lúc 09:10, `VER-X` đã kiểm bộ `HS-X/v3`, `LK-X/v1`, `YC-X/v4`, `PH-X/v2` theo chính sách `ID-POL/1`; đủ các căn cứ được cấp. Lúc 09:11, người có thẩm quyền thay tham chiếu yêu cầu trên `PH-X/v3`. Đến 09:12, `VER-X` gửi lưu bản đang mở từ 09:10. Chính sách giả lập quy định thay tham chiếu yêu cầu phải xác nhận lại phần ảnh hưởng.

Hãy xác định kết quả lưu, những bằng chứng được giữ và người tiếp tục xử lý. Viết hai tiêu chí chấp nhận cho việc không ghi đè lịch sử và cho phép xác nhận lại trên phiên bản mới. Không giả định yêu cầu mới là dịch vụ mới có phí mới.

### Bài 3. Gửi lặp và chủ vụ việc

`CASE-Z/01` được tạo với mã tác vụ `REQ-Z-01`; `COORD-Z1` đang theo dõi. Hệ thống đã nhận yêu cầu nhưng người nhập mất phản hồi rồi gửi lại cùng mã, cùng nội dung. Đồng thời `COORD-Z1` gửi đề nghị bàn giao cho `COORD-Z2`; Z2 chưa xác nhận nhận.

Hãy lập bảng: số vụ việc phải có, số liên kết chính thức được phép suy ra, chủ hiện tại, các lần thông điệp được giữ và điều kiện để đổi chủ. Nếu lần gửi lại đổi hồ sơ đích nhưng vẫn dùng `REQ-Z-01`, kết quả xử lý thay đổi thế nào?

### Bài 4. Tiền dư sau quyết định hủy riêng

Tài khoản độc lập `TK-T` có yêu cầu còn hiệu lực giá 400.000, NB chịu 160.000 và bên chi trả chịu 240.000 chưa trả. Một yêu cầu nhập trùng giá 200.000, NB chịu 80.000 và bên chi trả chịu 120.000 chưa trả, đã có quyết định hủy toàn bộ hợp lệ riêng. NB đã nộp 240.000 cho cả hai yêu cầu. Chính sách giả lập yêu cầu hoàn đúng phần dư, không bù chéo và không có phí khác; khoản hoàn 80.000 mới được duyệt, chưa có bằng chứng chi thành công.

Hãy tính phí hiện hành, tiền đang giữ, phải thu và phải hoàn theo từng bên; sau đó tính lại khi giao dịch hoàn thành công. Nêu vì sao quyết định xác nhận hồ sơ không thay thế quyết định hủy hoặc chứng từ hoàn; viết một câu mô tả trạng thái không gây hiểu nhầm cho điều phối.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Chưa đủ căn cứ nói hai định danh cùng chủ thể; ghi bất đồng miền cấp, ví dụ mã nội bộ `IDENTIFIER_DOMAIN_MISMATCH`. Giữ `PH-X/v2`, hai định danh đầy đủ, loại mã, nguồn/phiên bản, người thao tác và thời điểm; không sao chép thêm thông tin ngoài mục đích. Tạo vụ việc với chủ điều phối được chỉ định, đề nghị vai trò quản trị định danh có quyền ánh xạ giữa cơ sở; nếu đề chưa cho tài khoản cụ thể thì yêu cầu cấu hình rõ trước khi đóng bàn giao, không tự bịa người đã nhận. Không đổi `FAC-Y` thành `FAC-X`, không gộp hồ sơ hoặc xác nhận liên kết chỉ vì `NB-015` giống nhau. Giá trị chỉ có ý nghĩa trong miền cấp của nó.

**Bài 2.** Trả xung đột phiên bản và chưa ghi liên kết chính thức dựa trên `PH-X/v2`. Giữ bộ đã kiểm lúc 09:10, thời điểm thay tham chiếu 09:11, lần gửi 09:12, `ID-POL/1`, vai trò và kết quả từ chối. `VER-X` hoặc người xác nhận được phân công lại kiểm phần ảnh hưởng trên v3 khi còn đủ quyền; người theo dõi vụ việc không được mất trách nhiệm chỉ vì yêu cầu lưu thất bại.

- **AC1:** Given v2 đã được kiểm và v3 đổi tham chiếu trước điểm lưu, When gửi bản cũ, Then trả xung đột, giữ dữ kiện lần đã kiểm; không sửa bản ghi lịch sử thành v3 hoặc tạo liên kết bằng bản cũ.
- **AC2:** Given người có quyền đã đọc v3 và có đủ căn cứ hiện hành cho tham chiếu mới, When xác nhận lại và kiểm ở điểm lưu, Then tạo xác nhận mới có quan hệ với lần cũ, chỉ liên kết sau khi nguồn sự kiện và các điều kiện còn đạt; không sinh phí chỉ do phiên bản phiếu đổi.

**Bài 3.**

| Câu hỏi | Kết quả và giải thích |
|---|---|
| Số vụ việc | Một `CASE-Z/01`; lần nhận lại cùng `REQ-Z-01` và nội dung trả kết quả đã có, không tạo vụ thứ hai |
| Liên kết chính thức | Không được suy ra liên kết nào chỉ từ việc tạo vụ việc hoặc nhận lại thông điệp; đề chưa cấp bằng chứng xác nhận liên kết |
| Chủ hiện tại | `COORD-Z1` vẫn theo dõi vì Z2 chưa chấp nhận bàn giao |
| Dấu vết cần giữ | Lần nhận đầu và lần nhận lại, mã tương quan, tham chiếu/nội dung, kết quả trả; đề nghị bàn giao là sự kiện riêng |
| Điều kiện đổi chủ | Z2 có quyền và nhận đúng vụ việc, phiên bản, phạm vi; sự kiện chấp nhận được lưu hợp lệ theo chính sách |
| Cùng khóa, khác hồ sơ đích | Báo xung đột nội dung; không ghi đè hoặc tạo một kết quả mới dưới khóa cũ. Thay đổi hợp lệ phải qua đường sửa có quyền và lưu vết |

Không gọi một lần bàn giao đang chờ là hoàn thành, vì như vậy hai người có thể cùng tưởng người kia giữ việc.

**Bài 4.** Phí sau hủy = 600.000 − 200.000 = **400.000**, gồm NB **160.000** và bên chi trả **240.000**. Quyết định hủy làm giảm nghĩa vụ NB 80.000 và bên chi trả 120.000, không phải chi tiền cho cả hai bên.

| Thời điểm / bên | Nghĩa vụ | Tiền ròng thực giữ | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|
| Trước chi hoàn — NB | 160.000 | 240.000 | 0 | 80.000 |
| Trước chi hoàn — bên chi trả | 240.000 | 0 | 240.000 | 0 |
| Trước chi hoàn — tổng | 400.000 | 240.000 | 240.000 | 80.000 |
| Sau hoàn thành công — NB | 160.000 | 160.000 | 0 | 0 |
| Sau hoàn thành công — bên chi trả | 240.000 | 0 | 240.000 | 0 |
| Sau hoàn thành công — tổng | 400.000 | 160.000 | 240.000 | 0 |

Trước hoàn: **400.000 = 240.000 + 240.000 − 80.000**. Sau hoàn: **400.000 = 160.000 + 240.000**. Bên chi trả chưa nộp nên không có hoàn tiền cho bên này; không dùng khoản NB dư bù nợ của bên chi trả. Kết luận hồ sơ chỉ chứng minh phạm vi liên kết, quyết định hủy chứng minh thay đổi nghĩa vụ, còn chứng từ thành công mới chứng minh tiền đã ra.

Mẫu thông báo trước chi: “TK-T: phí hiện hành 400.000 đồng; hoàn NB 80.000 đã duyệt, chưa có xác nhận giao dịch; bên chi trả còn phải thu 240.000; viện phí theo dõi.” Sau hoàn cập nhật số thực hoàn 80.000 và chứng từ, không báo tài khoản đã tất toán vì vẫn còn phải thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần đọc được mã chưa chứng minh đúng chủ thể hoặc sự kiện đã xảy ra?
2. Một cờ xác nhận chung trên hồ sơ thiếu những phạm vi nào cần cho lần ghi liên kết?
3. Vì sao thiếu căn cứ, mâu thuẫn liên kết và nghi hồ sơ trùng cần các kết luận khác nhau?
4. Nếu nguồn vừa mất kết nối nhưng khẳng định hợp lệ đã lưu không bị tranh chấp, hệ thống có phải xóa ý nghĩa bằng chứng đó không?
5. Đã có provenance và nhật ký truy cập thì có được bỏ bản quyết định có thẩm quyền hoặc cho mọi người xem dữ liệu không?
6. Vì sao chặn ghi liên kết và chờ xử lý tiền không thể tự trở thành quyết định dừng chăm sóc?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đọc mã chỉ thu được chuỗi ký tự của vật mang mã; còn phải đối chiếu miền cấp, bộ tham chiếu, nguồn và căn cứ được cho phép. Nó không tạo khẳng định chuyên môn hay chứng minh người được nhắc đến ngoài bộ dữ kiện.
2. Thiếu cơ sở, hồ sơ/lượt/yêu cầu/phiếu và phiên bản, sự kiện nguồn, căn cứ/chính sách, người có quyền và thời điểm. Một lần xác nhận của phạm vi khác không tự dùng lại được.
3. Thiếu căn cứ nghĩa là chưa kết luận; mâu thuẫn là các dữ kiện đang không nhất quán; nghi trùng cần quyết định ánh xạ của quản trị định danh. Gộp chúng thành “sai người” sẽ giao sai việc và có thể dẫn tới sửa hồ sơ không có quyền.
4. Không. Giữ khẳng định đã biết và nêu rõ nguồn nào chưa truy cập được; đánh giá phần còn thiếu hoặc đang tranh chấp riêng. Không giả định nguồn mới đã được kiểm, cũng không xóa bằng chứng cũ chỉ vì kết nối mất.
5. Không. Provenance giúp truy nguồn bản ghi; nhật ký ghi các sự kiện truy cập/thao tác; quyết định và quyền sử dụng dữ liệu vẫn cần căn cứ riêng. Có dấu vết không tự cấp quyền xem, sửa hay duyệt tài chính.
6. Các cờ trong bài chỉ giới hạn tác vụ phần mềm và thể hiện bằng chứng/việc còn mở. Quyết định thực tế thuộc người có thẩm quyền theo quy trình; tiền hoặc bất đồng dữ liệu không trao cho BA/phần mềm quyền suy diễn quyết định chăm sóc.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt chủ thể, hồ sơ, định danh có miền cấp, phiếu và vật mang mã giả lập.
- [ ] Xác nhận gắn đúng cơ sở, lượt, yêu cầu, phiếu và phiên bản đã được nhìn thấy.
- [ ] Hai nhóm căn cứ theo `ID-POL/1` được nêu là giả định học tập, không phải quy định FHIR hay hướng dẫn thực hành thật.
- [ ] Khẳng định nguồn được cấp sẵn tách khỏi việc xác nhận liên kết đích; không tạo sự kiện chuyên môn từ đọc mã.
- [ ] Có nhánh thiếu căn cứ, mâu thuẫn, nghi trùng và nguồn bị tranh chấp với người theo dõi.
- [ ] Kiểm tra quyền và tính phù hợp phiên bản ở điểm lưu; bản cũ không được âm thầm đổi sang bản mới.
- [ ] Gửi lại cùng khóa/nội dung trả kết quả cũ; cùng khóa/khác nội dung có kết quả xung đột.
- [ ] Vụ việc chỉ đổi chủ khi người nhận đủ quyền chấp nhận đúng phạm vi/phiên bản.
- [ ] Liên kết sai có bản rà soát và đính chính, giữ lịch sử và danh sách phụ thuộc.
- [ ] Ca mẫu kết thúc với một liên kết hiện hành, còn lần nháp bất đồng vẫn truy được.
- [ ] Phí, nghĩa vụ theo bên, tiền thực giữ, phải thu và phải hoàn tách riêng; chỉ ghi đã hoàn khi giao dịch thành công.
- [ ] Chỉ dùng thẻ/bản ghi phi sinh học giả lập và dữ liệu tối thiểu theo quyền; không diễn giải cảnh báo thành quyết định chăm sóc.

## Kết luận

Xác nhận người bệnh ở lớp vận hành dữ liệu không phải một thao tác quét mã đơn lẻ. Sản phẩm cần có là một lần xác nhận gắn đúng phạm vi và phiên bản, một đường xử lý bất đồng có chủ, một liên kết sự kiện có căn cứ và một lịch sử sửa sai không bị xóa. Khi hồ sơ, lượt, yêu cầu, khẳng định nguồn và sổ tiền được tách rõ, hệ thống mới có thể giải thích điều gì đã được xác nhận, điều gì còn chưa biết và ai đang chịu trách nhiệm phần tiếp theo.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng làm mô hình tham khảo dữ liệu, không phải quy trình xác nhận người bệnh ngoài thực tế và không quy định chính sách tài chính trong ví dụ.

- [HL7 FHIR R4 – Patient](https://hl7.org/fhir/R4/patient.html): tham khảo bản ghi hành chính về chủ thể và các định danh; giúp phân biệt bản ghi của tổ chức với một khẳng định danh tính cụ thể. Chính sách căn cứ đối chiếu phải được xác định riêng.
- [HL7 FHIR R4 – Specimen](https://hl7.org/fhir/R4/specimen.html): trong bài chỉ tham khảo các liên kết dữ liệu `identifier`, `subject` và `request`, để không nhầm mã bản ghi với người hoặc yêu cầu. Không sử dụng tài nguyên này như hướng dẫn thao tác hay quy trình chuyên môn.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo cách biểu diễn nguồn gốc, người tham gia và quan hệ tới bản/phiên bản được tạo hoặc sửa. Không coi một bản provenance là quyền đọc dữ liệu hay bằng chứng hoàn tiền.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký truy cập và thao tác; phân biệt nó với biên bản xác nhận nghiệp vụ và bằng chứng nguồn gốc của bản ghi.
