# Thể hiện trao đổi giữa các bên bằng collaboration diagram

Một quy trình có thể đúng bên trong từng bộ phận nhưng vẫn gặp vấn đề ở điểm trao đổi: gửi thiếu thông tin, không biết ai phải phản hồi, phản hồi đến muộn hoặc bản tin được nhận nhiều lần. Collaboration diagram trong BPMN giúp BA nhìn rõ các participant, phần việc thuộc mỗi bên và các message được trao đổi giữa họ.

Mô hình này đặc biệt hữu ích khi khảo sát quy trình liên quan nhiều đơn vị hoặc hệ thống, xác định trách nhiệm tích hợp và đặc tả điều kiện nghiệm thu. Nó không chỉ là một sơ đồ có nhiều khung. Điều quan trọng là phân biệt luồng công việc nội bộ với thông điệp đi qua ranh giới participant.

Sau bài học, bạn có thể chọn pool và lane có căn cứ, dùng sequence flow và message flow đúng vai trò, mô tả nội dung trao đổi và chỉ ra những yêu cầu còn thiếu về tương quan, gửi trùng, đến muộn hoặc thất lạc. Ví dụ chính dùng phiếu phân luồng giả lập; ví dụ API giao hàng là tình huống độc lập.

## 1. Collaboration trả lời những câu hỏi nào?

Một process diagram chủ yếu giúp hiểu công việc diễn ra trong một process. Collaboration diagram mở rộng góc nhìn sang các participant cùng trao đổi để hoàn thành một tương tác nghiệp vụ.

Những câu hỏi cần trả lời gồm:

- Có những participant nào tham gia?
- Mỗi bên kiểm soát phần công việc nào?
- Bên nào gửi thông tin cho bên nào và vào lúc nào?
- Bên nhận dùng thông điệp để bắt đầu công việc mới hay tiếp tục việc đang chờ?
- Thông tin nào là điều kiện để đi tiếp?
- Điều gì xảy ra nếu phản hồi chưa tới, đến trùng hoặc không khớp yêu cầu?

Ví dụ “Người gửi nộp phiếu cho bên xử lý” có thể đang che nhiều cách hiểu. Bên xử lý có nhận từng lượt gửi như một trường hợp mới không? Nếu thiếu chứng từ, có gửi yêu cầu bổ sung không? Khi người gửi bổ sung, đó là lượt mới hay phản hồi cho một instance đang chờ? Một sơ đồ có hai ô “Nộp” và “Nhận” chưa trả lời được các câu hỏi đó.

Collaboration cũng không tự bảo đảm rằng các participant có cùng một cơ sở dữ liệu, cùng transaction hoặc cùng thời điểm cập nhật. Mỗi bên có thể có quy trình và trạng thái riêng. BA phải làm rõ điều gì đã được xác nhận giữa các bên thay vì suy ra từ một mũi tên trên hình.

## 2. Chọn participant, pool và lane

### 2.1. Pool biểu diễn participant

Pool là phần tử biểu diễn một participant trong collaboration. Participant có thể là một tổ chức, một bên giao dịch hoặc một hệ thống có quá trình tương tác riêng phù hợp với phạm vi mô hình.

Không có quy tắc rằng mọi phòng ban phải là một pool hoặc mọi ứng dụng phải là một pool. Cần hỏi bên đó có thực sự được xem là một participant riêng trong tương tác đang phân tích hay chỉ là vai trò/công cụ thuộc process của một bên.

| Dấu hiệu | Cách cân nhắc |
|---|---|
| Một bên gửi yêu cầu và có vòng đời xử lý riêng | Có cơ sở xem xét participant riêng |
| Các vai trò cùng thực hiện những bước trong một process đang khảo sát | Có thể tổ chức bằng lane trong cùng pool |
| Một ứng dụng chỉ là công cụ dùng trong một tác vụ | Chưa đủ căn cứ tạo pool riêng |
| Một hệ thống cung cấp dịch vụ và trao đổi yêu cầu/phản hồi theo hợp đồng | Có thể biểu diễn participant riêng nếu đúng phạm vi |
| Chưa biết bên ngoài làm gì nội bộ nhưng biết họ trao đổi gì | Có thể dùng black-box pool |

Ranh giới pool là quyết định mô hình hóa cần được giải thích. Không suy ra từ vị trí vật lý, tên hệ thống hay cấu trúc phòng ban một cách máy móc.

### 2.2. Lane phân chia hoạt động trong một process

Lane có thể dùng để phân chia trách nhiệm theo vai trò hoặc theo cách tổ chức đã thống nhất. Sequence flow có thể đi qua các lane trong cùng process.

Ví dụ nếu nhóm xác nhận người kiểm tra hồ sơ và người phân công cùng thuộc một process của bên xử lý, có thể dùng các lane tương ứng. Chuyển công việc từ lane này sang lane khác không tự trở thành message flow.

Trong tình huống ngưỡng duyệt, quy tắc nêu trưởng bộ phận và giám đốc là cấp có thẩm quyền. Điều đó chưa chứng minh họ là hai participant độc lập. Nếu phạm vi chỉ tới lúc phân công, có thể thể hiện họ là đích phân công trong tên tác vụ hoặc dữ liệu. Nếu mở rộng sang xử lý duyệt, mới khảo sát cách tổ chức hoạt động và trách nhiệm trong mô hình phù hợp.

### 2.3. White-box và black-box pool

White-box pool thể hiện process bên trong. Black-box pool chỉ cho thấy participant và các trao đổi đi qua ranh giới, không công khai process nội bộ trên hình.

Black-box hữu ích khi BA biết một bên gửi hoặc nhận thông điệp nhưng không có dữ liệu xác nhận công việc bên trong. Không cần tự vẽ hoạt động “Kiểm tra”, “Phê duyệt” hoặc “Ghi sổ” cho bên đó chỉ để sơ đồ trông cân đối.

Việc để black-box không khẳng định bên ấy không có quy trình. Nó thể hiện giới hạn thông tin hoặc chủ đích trình bày của góc nhìn hiện tại.

## 3. Dùng đúng loại đường nối

| Loại đường | Ý nghĩa | Được dùng ở đâu? | Sai lầm thường gặp |
|---|---|---|---|
| Sequence flow | Thứ tự điều khiển trong process | Giữa các flow node trong cùng process, có thể qua lane | Kéo xuyên pool để chuyển việc cho participant khác |
| Message flow | Trao đổi message giữa participant | Giữa các pool khác nhau, nối vào phần tử phù hợp hoặc ranh giới pool | Dùng giữa hai lane trong cùng pool |
| Association | Gắn thông tin chú giải hoặc hiện vật liên quan | Theo mục đích chú thích/liên kết dữ liệu phù hợp | Dùng thay cho luồng điều khiển hoặc trao đổi message |

Sequence flow được thể hiện bằng đường liền với đầu mũi tên phù hợp. Message flow là đường nét đứt với ký hiệu đầu/cuối theo BPMN. Khác biệt này thể hiện ngữ nghĩa, không chỉ là lựa chọn trang trí.

Message flow không làm token của process bên gửi chạy sang process bên nhận. Bên nhận có cơ chế nhận riêng: message start, intermediate message catch, receive task hoặc hành vi nhận khác phù hợp với mô hình.

Không nối message flow vào một gateway với ý “bên ngoài gửi điều kiện vào đây”. Thông điệp cần được nhận ở phần tử phù hợp; kết quả nhận được sau đó có thể được dùng để lựa chọn nhánh.

### Khi nào gửi, khi nào chờ?

| Tình huống | Cách biểu diễn có thể phù hợp |
|---|---|
| Nhận thông điệp khởi tạo instance mới | Message start event |
| Đang có instance chờ một phản hồi | Intermediate catching message event hoặc receive task |
| Một công việc thực hiện việc gửi | Send task hoặc tác vụ được đặc tả hành vi gửi ở mức phù hợp |
| Phát thông điệp rồi tiếp tục | Intermediate throwing message event |
| Phát thông điệp và kết thúc đường đi | Message end event |

Không thêm hai phần tử gửi cùng một thông điệp nếu chỉ có một hành vi gửi. Cũng không bắt cùng phản hồi hai lần bằng receive task rồi message catch khi yêu cầu chỉ có một lần nhận.

## 4. Mỗi message cần một mô tả đủ để hai bên thống nhất

Nhãn “Thông tin phiếu” còn mơ hồ. BA cần mô tả mục đích, nội dung tối thiểu và cách nhận diện thông điệp trong bối cảnh nghiệp vụ.

| Thuộc tính | Câu hỏi cần làm rõ |
|---|---|
| Tên và mục đích | Message này yêu cầu, thông báo hay phản hồi điều gì? |
| Bên gửi/bên nhận | Participant nào chịu trách nhiệm phát và tiếp nhận? |
| Điều kiện gửi | Sau công việc hoặc điều kiện nào message được phát? |
| Dữ liệu nghiệp vụ | Thông tin nào cần để bên nhận xử lý? Đơn vị, ý nghĩa và quy tắc kiểm tra là gì? |
| Định danh và tương quan | Thuộc phiếu nào, lượt gửi nào, lần yêu cầu nào? |
| Kết quả khi nhận | Tạo instance mới, tiếp tục instance đang chờ hay chỉ ghi nhận? |
| Trùng hoặc bất nhất | Cùng định danh được nhận lại thì xử lý thế nào? Cùng khóa khác nội dung thì sao? |
| Thời gian và ngoại lệ | Có cần chờ, có thời hạn đã xác nhận, phản hồi muộn được xử lý thế nào? |
| Bằng chứng kiểm thử | Dùng dữ liệu nào để chứng minh hai bên hiểu và xử lý đúng? |

Đây là nội dung phân tích hợp đồng trao đổi. Không nhất thiết nhét toàn bộ payload vào hình BPMN; có thể dùng mã message trên hình rồi liên kết bảng đặc tả cùng phiên bản.

Các tên như `formId`, `submissionId`, `messageId` trong bài này là trường minh họa, không phải hợp đồng API có sẵn. Một dự án thực tế phải xác nhận tên trường, phạm vi duy nhất và thời gian lưu dấu xử lý.

## 5. Ví dụ chính: collaboration kiểm tra và phân luồng phiếu

### 5.1. Quy tắc được cung cấp

Tình huống giả lập có các quy tắc:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả để bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, người thực hiện kiểm tra, kênh nhận thực tế, SLA, quyền duyệt thay hoặc quy tắc quyết định duyệt cuối cùng.

### 5.2. Giả định của hình minh họa

Để thể hiện collaboration, chọn các giả định học tập sau:

- “Người gửi” và “Bên kiểm tra, phân luồng” là hai participant.
- Người gửi được để black-box vì không mô tả công việc nội bộ của họ.
- Mỗi lượt gửi bắt đầu một instance kiểm tra, phân luồng. Lượt bổ sung sau đó có mã lượt mới và liên kết cùng mã phiếu.
- Khi thiếu chứng từ, bên xử lý gửi yêu cầu bổ sung rồi kết thúc lượt hiện tại. Hình này không giữ instance để chờ bổ sung.
- Khi tiền không hợp lệ, ghi nhận lỗi và kết thúc lượt để sửa; đây là giả định cần xác nhận, không phải chính sách xử lý được suy ra từ quy tắc tiền.
- Chưa gán tác vụ cho phòng ban hoặc ứng dụng cụ thể vì chưa có dữ kiện trách nhiệm.

Hình chỉ mô tả đến lúc phân công hoặc kết thúc lượt theo kết quả kiểm tra. Nó không biểu diễn việc duyệt cuối cùng.

### 5.3. Hình collaboration tổng quan

Hình SVG dưới đây dùng các phần tử BPMN cơ bản: hai pool, message start, task, exclusive gateway, collapsed subprocess và none end. M1/M2 là message flow; các mũi tên liền bên trong pool dưới là sequence flow. Subprocess “Chọn cấp và phân công” được giải thích bằng bảng phía sau.

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 640" role="img" aria-label="Collaboration kiểm tra và phân luồng phiếu với hai participant">
  <defs>
    <marker id="sequenceArrow" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="#263238"/></marker>
    <marker id="messageArrow" markerWidth="12" markerHeight="12" refX="11" refY="6" orient="auto"><path d="M1,1 L11,6 L1,11 Z" fill="white" stroke="#263238" stroke-width="1.2"/></marker>
  </defs>
  <rect width="1120" height="640" fill="white"/>
  <g font-family="Arial, sans-serif" font-size="14" fill="#17252a" stroke="#263238" stroke-width="1.6">
    <rect x="20" y="15" width="1080" height="80" fill="#f1f5f9"/>
    <text x="45" y="61" stroke="none" font-size="18">Người gửi — black-box participant</text>
    <rect x="20" y="195" width="1080" height="420" fill="white"/>
    <line x1="65" y1="195" x2="65" y2="615"/>
    <text x="47" y="570" transform="rotate(-90 47 570)" stroke="none" font-size="16">Bên kiểm tra, phân luồng</text>
    <circle cx="105" cy="400" r="18" fill="white"/>
    <rect x="95" y="393" width="20" height="14" fill="white"/>
    <path d="M95,393 L105,401 L115,393" fill="none"/>
    <text x="82" y="442" stroke="none">Nhận lượt gửi</text>
    <rect x="155" y="370" width="135" height="60" rx="10" fill="#e8f4f8"/>
    <text x="222" y="394" text-anchor="middle" stroke="none"><tspan x="222">Kiểm tra</tspan><tspan x="222" dy="19">số tiền</tspan></text>
    <path d="M350,373 L377,400 L350,427 L323,400 Z" fill="#fff8e1"/>
    <path d="M342,392 L358,408 M358,392 L342,408"/>
    <text x="350" y="354" text-anchor="middle" stroke="none">Tiền hợp lệ?</text>
    <rect x="410" y="370" width="150" height="60" rx="10" fill="#e8f4f8"/>
    <text x="485" y="394" text-anchor="middle" stroke="none"><tspan x="485">Kiểm tra</tspan><tspan x="485" dy="19">chứng từ</tspan></text>
    <path d="M630,373 L657,400 L630,427 L603,400 Z" fill="#fff8e1"/>
    <path d="M622,392 L638,408 M638,392 L622,408"/>
    <text x="630" y="455" text-anchor="middle" stroke="none">Đủ chứng từ?</text>
    <rect x="560" y="235" width="145" height="55" rx="10" fill="#fff4e5"/>
    <text x="632" y="258" text-anchor="middle" stroke="none"><tspan x="632">Gửi yêu cầu</tspan><tspan x="632" dy="18">bổ sung</tspan></text>
    <circle cx="810" cy="262" r="18" fill="white" stroke-width="4"/>
    <text x="810" y="308" text-anchor="middle" stroke="none">Lượt đã trả bổ sung</text>
    <rect x="735" y="365" width="180" height="70" rx="10" fill="#e8f4f8"/>
    <text x="825" y="387" text-anchor="middle" stroke="none"><tspan x="825">Chọn cấp</tspan><tspan x="825" dy="18">và phân công</tspan></text>
    <rect x="819" y="416" width="12" height="12" fill="white"/>
    <path d="M821,422 L829,422 M825,418 L825,426"/>
    <circle cx="1010" cy="400" r="18" fill="white" stroke-width="4"/>
    <text x="1010" y="450" text-anchor="middle" stroke="none">Đã phân công</text>
    <rect x="285" y="510" width="130" height="50" rx="10" fill="#fff4e5"/>
    <text x="350" y="532" text-anchor="middle" stroke="none"><tspan x="350">Ghi nhận tiền lỗi</tspan><tspan x="350" dy="17">(giả định)</tspan></text>
    <circle cx="470" cy="535" r="18" fill="white" stroke-width="4"/>
    <text x="470" y="586" text-anchor="middle" stroke="none">Lượt dừng: tiền không hợp lệ</text>
    <path d="M123,400 L155,400 M290,400 L323,400 M377,400 L410,400 M560,400 L603,400 M657,400 L735,400 M915,400 L992,400 M350,427 L350,510 M415,535 L452,535 M630,373 L630,290 M705,262 L792,262" fill="none" marker-end="url(#sequenceArrow)"/>
    <text x="386" y="389" stroke="none">Có</text>
    <text x="362" y="480" stroke="none">Không</text>
    <text x="642" y="332" stroke="none">Thiếu</text>
    <text x="685" y="389" stroke="none">Đủ</text>
    <circle cx="105" cy="95" r="4" fill="white"/>
    <path d="M105,100 L105,382" fill="none" stroke-dasharray="7 5" marker-end="url(#messageArrow)"/>
    <text x="119" y="156" stroke="none">M1 — Lượt gửi phiếu</text>
    <circle cx="630" cy="235" r="4" fill="white"/>
    <path d="M630,230 L630,95" fill="none" stroke-dasharray="7 5" marker-end="url(#messageArrow)"/>
    <text x="646" y="156" stroke="none">M2 — Yêu cầu bổ sung</text>
  </g>
</svg>

Trong hình, message flow M1 nối từ ranh giới black-box pool tới message start của bên xử lý. M2 đi từ hoạt động gửi yêu cầu bổ sung tới black-box pool. Không có sequence flow xuyên ranh giới hai pool.

Ghi chú về phạm vi: M2 chỉ được phát trên nhánh thiếu chứng từ sau khi số tiền đã hợp lệ. Việc nhận M2 không tự cho biết người gửi đã bổ sung xong. Hình cũng không vẽ thông báo phân công cho người gửi vì đề bài chưa xác nhận hành vi đó.

### 5.4. Mở subprocess chọn cấp

Subprocess chỉ được đi tới sau khi tiền hợp lệ và đủ chứng từ. Nội dung cần giữ khi mở chi tiết là:

| Điều kiện trong miền dữ liệu đã hợp lệ, đủ chứng từ | Hoạt động | Kết quả đoạn phân luồng |
|---|---|---|
| Số tiền dưới 20.000.000 đồng | Phân công trưởng bộ phận | Đã phân công trưởng bộ phận |
| Số tiền từ 20.000.000 đồng | Phân công giám đốc | Đã phân công giám đốc |

Hai đường có thể được lựa chọn bằng exclusive gateway. Khi subprocess hoàn tất, process cha đi tới end “Đã phân công”. Kết quả đó không khẳng định phiếu đã được duyệt hoặc thanh toán.

Số tiền 0, âm hoặc không nguyên không được rơi vào nhánh “từ 20 triệu” vì đã phải được chặn trước đó. Phiếu 25 triệu thiếu chứng từ cũng không được chọn sẵn giám đốc trước khi trả bổ sung.

### 5.5. Bảng message đi cùng hình

| Mã | Bên gửi → bên nhận | Điều kiện phát | Nội dung tối thiểu cần thống nhất | Tác động tại bên nhận |
|---|---|---|---|---|
| M1 | Người gửi → bên kiểm tra, phân luồng | Có một lượt gửi phiếu theo giả định mô hình | Mã phiếu, mã lượt, số tiền có đơn vị đồng, thông tin/tham chiếu chứng từ theo đặc tả được xác nhận | Khởi tạo instance lượt kiểm tra, phân luồng |
| M2 | Bên kiểm tra, phân luồng → người gửi | Tiền hợp lệ nhưng kiểm tra cho kết quả thiếu chứng từ | Mã phiếu/lượt, nội dung cần bổ sung theo kết quả kiểm tra, định danh thông điệp nếu hợp đồng yêu cầu | Người gửi nhận yêu cầu; công việc nội bộ của họ chưa được mô tả |

Bảng không tự tạo một danh sách chứng từ. “Nội dung cần bổ sung” phải xuất phát từ danh mục và kết quả kiểm tra đã được xác nhận khi áp dụng thực tế.

## 6. Chọn cách mô hình hóa lượt bổ sung

Có hai phạm vi thường cần phân biệt. Chúng dẫn tới điểm nhận message khác nhau.

### 6.1. Mỗi lượt gửi là một instance

Đây là lựa chọn của hình minh họa. Sau M2, lượt hiện tại kết thúc. Người gửi sửa rồi gửi một M1 mới. Mã phiếu giữ quan hệ giữa các lượt, còn mã lượt phân biệt các lần xử lý.

Không kết luận gửi trùng chỉ vì cùng mã phiếu. Một bản bổ sung thật có thể cùng mã phiếu nhưng khác mã lượt/nội dung theo quy ước. Ngược lại, nhận lại cùng một lượt do mạng gửi lặp không được tự tạo thêm trường hợp xử lý giống hệt nếu yêu cầu đã quy định chống trùng.

### 6.2. Giữ instance để chờ bổ sung

Nếu khảo sát xác nhận process vẫn giữ trường hợp đang chờ, sau khi gửi M2 có thể đặt intermediate message catch hoặc receive task để nhận M3 “Bản bổ sung”. M3 phải được tương quan với đúng instance đang chờ.

Khi chọn cách này:

- Không đặt end ngay sau gửi M2 rồi nối tiếp ra điểm chờ, vì end không có sequence flow đi ra.
- Nêu rõ khóa tương quan của M3 với phiếu và lần yêu cầu bổ sung.
- Khi nhận bản gửi lại, kiểm tra số tiền trước rồi mới kiểm tra chứng từ, tránh bỏ qua dữ liệu đã sửa.
- Không đồng thời tạo instance mới từ M3 và tiếp tục instance cũ nếu nghiệp vụ chỉ có một lần xử lý.
- Chỉ thêm thời hạn hoặc nhắc việc khi có quy tắc được xác nhận.

Nếu cần nhắc trong lúc một receive task đang chờ, có thể xem xét non-interrupting timer boundary. Nếu cần dừng chờ và chuyển hướng khi hết hạn, có thể xem xét interrupting timer boundary. Hai hành vi khác nhau; yêu cầu “đo thời gian chờ” chưa đủ căn cứ chọn một trong hai.

## 7. Collaboration không thay thế hợp đồng lỗi và dữ liệu

Một mũi tên request và một mũi tên response chưa đủ mô tả một tích hợp. BA cần phân biệt các tình huống sau:

| Tình huống | Điều đã biết | Điều chưa được phép kết luận |
|---|---|---|
| Đã gửi yêu cầu nhưng chưa có phản hồi | Bên gửi đã phát yêu cầu theo bằng chứng hiện có | Bên nhận chắc chắn chưa xử lý hoặc đã thất bại |
| Nhận response báo thiếu chứng từ | Có kết quả nghiệp vụ theo hợp đồng | Có lỗi kỹ thuật cần thử lại |
| Nhận response báo không truy cập được nguồn | Chưa có kết quả xác minh đáng tin cậy | Chứng từ đủ hoặc thiếu |
| Nhận cùng message hai lần | Có nhiều lần nhận | Có hai yêu cầu nghiệp vụ duy nhất |
| Phản hồi tới sau khi hết chờ | Có message đến muộn | Nó tự động thuộc instance mới hoặc có thể áp dụng không cần kiểm tra |

Một phản hồi báo lỗi từ participant bên ngoài vẫn là message trong collaboration. Error boundary của process bên nhận không tự bắt mọi lỗi nội bộ của participant bên ngoài. Nếu một tác vụ/adapter ánh xạ phản hồi hoặc lỗi gọi dịch vụ thành BPMN error, phải mô tả ánh xạ và phạm vi bắt lỗi đó.

Tương tự, timer hết hạn chờ response không chứng minh tác động bên ngoài chưa xảy ra. Trước khi thử lại một thao tác có tác động, cần làm rõ định danh yêu cầu, cách kiểm tra kết quả và nguy cơ thực hiện trùng.

## 8. Ví dụ độc lập: collaboration nhận sự kiện giao hàng

Một hệ thống nguồn gửi sự kiện API cho hệ thống nhận. Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Trong tình huống giả lập này, đối soát theo **mã vận đơn và mã sự kiện**.

Có thể biểu diễn nguồn và bên nhận bằng hai pool nếu đang mô hình hóa hai participant có quá trình trao đổi riêng. Pool nguồn có thể để black-box; pool nhận thể hiện tiếp nhận, kiểm tra định danh, lưu bằng chứng và áp dụng sự kiện theo quy tắc đã xác nhận.

| Lần nhận | Mã vận đơn | Mã sự kiện | Nội dung minh họa |
|---|---|---|---|
| 1 | SH-A | EV-03 | Đã giao |
| 2 | SH-A | EV-02 | Đang giao |
| 3 | SH-A | EV-03 | Đã giao, gửi lại |
| 4 | SH-B | EV-02 | Đang giao |

Bảng chỉ nêu thứ tự nhận và nhãn sự kiện, chưa xác nhận thứ tự nghiệp vụ bằng số trong mã. Không lấy EV-03 lớn hơn EV-02 làm quy tắc thời gian nếu mã chỉ là định danh.

Các điểm cần làm rõ trong collaboration và đặc tả liên quan:

- Cặp SH-A/EV-03 nhận lại là một sự kiện duy nhất được gửi nhiều lần nếu nội dung và định danh phù hợp quy ước. Có thể lưu lịch sử từng lần nhận nhưng chỉ áp dụng tác động nghiệp vụ một lần.
- SH-B/EV-02 không trùng SH-A/EV-02 vì khác vận đơn.
- Cùng cặp mã vận đơn + mã sự kiện nhưng khác nội dung phải được ghi nhận bất nhất để đối soát, không âm thầm ghi đè.
- Thời điểm nguồn ghi sự kiện và thời điểm hệ thống nhận là hai mốc khác nhau. Muốn xác định trạng thái hiện tại còn cần quy tắc chuyển trạng thái và thông tin thứ tự đáng tin cậy.
- Một bản tin “Đang giao” đến muộn không được tự làm lùi trạng thái chỉ vì nó là lần nhận cuối. Cách xử lý cụ thể cần quy tắc nghiệp vụ đã xác nhận.
- Nếu nghi thiếu sự kiện, ghi nhận chưa đủ dữ liệu và xác định cách đối soát với nguồn. Chỉ vẽ message truy vấn/gửi lại khi khả năng đó đã được xác nhận.

Message flow không bảo đảm giao nhận đúng một lần, đúng thứ tự hoặc không thất lạc. Đó là các đặc tính cần được phân tích trong hợp đồng tích hợp và kiểm chứng qua tình huống nghiệm thu.

## 9. Đặt chỉ số ở đúng ranh giới trao đổi và xử lý

Trong ví dụ phân luồng, có thể có nhiều khoảng thời gian: từ người gửi phát M1 tới lúc bên xử lý nhận, thời gian kiểm tra, thời gian chờ người gửi bổ sung và thời gian chờ sau phân công. Không gọi tất cả bằng một tên chung nếu muốn so sánh hoặc cải tiến.

Định nghĩa làm việc cho bài tập:

> Thời gian chờ sau phân công = thời điểm người được phân công bắt đầu xử lý − thời điểm phân công.

Hình chính kết thúc tại lúc phân công, nên dấu thời gian bắt đầu xử lý phải được liên kết từ phần việc tiếp theo hoặc nhật ký thực tế. Không suy ra mốc bắt đầu từ end event “Đã phân công”.

Nếu chưa bắt đầu tại lúc chốt, báo tuổi chờ mở từ phân công tới lúc chốt, không đặt thời gian chờ hoàn tất bằng 0. Nếu có phân công lại, cần xác định đo lần đầu, từng lần hay tới khi đúng cấp bắt đầu.

Một định nghĩa tỷ lệ sai cấp dùng trong bài là:

> Số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

Phiếu thiếu chứng từ được trả trước chọn cấp không thuộc mẫu số này. Nhận trùng M1 không được tự nhân đôi đơn vị đếm nếu đó vẫn là cùng một lượt nghiệp vụ theo quy ước. Một phiếu chưa biết cấp thực tế cũng không tự được coi là phân đúng.

Chỉ số cần dữ liệu có định danh, dấu thời gian và bằng chứng cấp thực tế. Nhãn “Phân công đúng cấp” trên To-Be không chứng minh As-Is có tỷ lệ sai bằng 0.

## 10. Bài thực hành

### Đề bài

Dùng quy tắc và phạm vi của hình tại phần 5. Người gửi là black-box; bên kiểm tra, phân luồng là white-box. Chưa có yêu cầu gửi thông báo khi phân công và chưa có SLA.

Các dòng dưới đây là sáu lượt khác nhau, dữ liệu giả lập. Số tiền có đơn vị đồng; các thời điểm trong cùng ngày, cùng múi giờ. Dữ liệu lần phân công đầu tiên của các lượt trong bảng được giả định đầy đủ. Mốc chốt quan sát là 10:00; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/kết quả kiểm tra | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| C01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:12 |
| C02 | 20.000.000 | Đủ | Giám đốc | 09:05 | 09:23 |
| C03 | 0 | Chưa kiểm tra chứng từ; dừng trước chọn cấp | — | — | — |
| C04 | 25.000.000 | Thiếu; đã trả bổ sung | — | — | — |
| C05 | 25.000.000 | Đủ; thực tế phân sai rồi được chuyển lại | Trưởng bộ phận | 09:10 | 09:40 |
| C06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:45 | — |

Không có thời điểm bắt đầu ở cấp đúng sau chuyển lại của C05.

Thực hiện:

1. Liệt kê pool, chọn black-box/white-box và giải thích vì sao chưa cần tạo pool riêng cho trưởng bộ phận và giám đốc.
2. Xác định M1, M2, bên gửi/nhận và phần tử nhận phù hợp.
3. Giải thích đường đi của C03, C04 và C02. C04 có được chọn giám đốc trước khi gửi M2 không?
4. Chỉ ra lỗi trong đề xuất “dùng sequence flow từ pool người gửi sang task kiểm tra” và “dùng message flow giữa hai lane trong pool xử lý”.
5. Nếu đổi sang giữ instance chờ bổ sung, nêu phần cần thay, khóa tương quan và bước cần thực hiện khi nhận bản bổ sung.
6. Theo định nghĩa phần 9, tính tỷ lệ sai cấp lần đầu, thời gian chờ của các lượt đã bắt đầu và tuổi chờ mở của C06.
7. Nêu điều cần giữ khi mô hình hóa As-Is của C05, và dữ liệu còn thiếu để đo chờ tới khi đúng cấp bắt đầu.
8. Bổ sung ba câu hỏi nghiệm thu về gửi trùng, phản hồi muộn hoặc mất message mà sơ đồ tổng quan chưa tự giải quyết.

### Gợi ý tự đối chiếu

**Participant và ranh giới.** Hai pool là người gửi và bên kiểm tra, phân luồng theo giả định đã nêu. Black-box người gửi thể hiện giới hạn thông tin; bên xử lý là white-box để xác nhận thứ tự kiểm tra. Trưởng bộ phận và giám đốc mới là cấp đích phân công trong phạm vi này, chưa có bằng chứng về hai participant có quy trình riêng.

**Thông điệp.** M1 đi từ người gửi tới message start, khởi tạo lượt. M2 đi từ tác vụ gửi yêu cầu bổ sung trên nhánh thiếu chứng từ tới black-box người gửi. Cần mã phiếu/lượt để liên kết và dữ liệu để nhận diện message theo hợp đồng. Chưa có căn cứ tự thêm thông báo phân công hoặc một phản hồi xác nhận đọc.

**Thứ tự kiểm tra.** C03 dừng ở điều kiện tiền; cách ghi nhận/kết thúc theo giả định của hình, không đi tới chứng từ hay chọn cấp. C04 qua kiểm tra tiền rồi nhánh thiếu chứng từ, gửi M2 và kết thúc lượt. Không chọn giám đốc trước khi trả bổ sung. C02 có tiền 20 triệu, hợp lệ và đủ chứng từ nên tới nhánh giám đốc.

**Loại luồng.** Sequence flow không xuyên pool. Message flow không biểu diễn chuyển việc giữa hai lane trong cùng process. Cần giữ sequence flow nội bộ và dùng message flow cho trao đổi giữa participant ở các pool khác nhau.

**Giữ instance chờ.** Thay end sau gửi M2 bằng điểm chờ nhận bản bổ sung phù hợp; không vừa kết thúc vừa tiếp tục cùng đường. Tương quan bản bổ sung với đúng instance/lần yêu cầu; khi nhận, quay lại kiểm tra tiền rồi chứng từ. Không tự tạo instance mới đồng thời nếu chỉ có một trường hợp cần tiếp tục.

**Tỷ lệ sai cấp.** C01, C02, C05, C06 hợp lệ, đủ chứng từ và có phân công đầu tiên. C05 sai; ba lượt còn lại đúng. Tỷ lệ là 1/4 = 25%. C03 và C04 không thuộc mẫu số đã chọn. Chuyển đúng cấp sau đó không xóa sai ở lần đầu.

**Thời gian chờ.** C01 là 12 phút, C02 là 18 phút, C05 là 30 phút tại người nhận lần đầu. Trung bình ba lần đã bắt đầu là (12 + 18 + 30)/3 = 20 phút. C06 có tuổi chờ mở 15 phút từ 09:45 tới 10:00, phải báo riêng, không đưa 0 hoặc 15 vào trung bình đã hoàn tất.

**As-Is và giới hạn dữ liệu.** Phải giữ thực tế C05 đã bị phân sai nếu mục tiêu là khảo sát hiện trạng. Hình dự thảo đúng quy tắc là một góc nhìn khác, không thay thế bằng chứng đó. Thiếu thời điểm đúng cấp bắt đầu nên chưa tính được thời gian chờ tới lúc ấy.

**Câu hỏi nghiệm thu.** Có thể hỏi: cùng mã lượt/message nhận lại có tạo tác động lần hai không; phản hồi của lần yêu cầu cũ có bị gắn vào lượt mới không; khi chưa thấy response thì hệ thống lưu trạng thái và đối soát thế nào. Đáp án chi tiết phải dựa vào yêu cầu được xác nhận, không suy ra từ nét đứt của message flow.

## 11. Kiểm tra collaboration trước khi xác nhận

Một mô hình sẵn sàng cho walkthrough cần giúp người đọc trả lời rõ:

- Mỗi pool biểu diễn participant nào và vì sao ranh giới ấy phù hợp?
- Lane có đang thể hiện phân chia trong một process, hay bị dùng thay pool không có lý do?
- Có sequence flow xuyên pool hoặc message flow giữa lane cùng pool không?
- Mỗi message có bên gửi, bên nhận, điều kiện phát và ý nghĩa nghiệp vụ rõ không?
- Thông điệp khởi tạo mới hay tiếp tục instance đang chờ, và nhận diện instance bằng gì?
- Black-box có phản ánh đúng giới hạn hiểu biết, hay đang che một phần bắt buộc phải xác nhận?
- Mọi nhánh trả bổ sung có đi trước chọn cấp, và mốc 20 triệu có thuộc giám đốc không?
- Gửi trùng, đến sớm, đến muộn và thiếu phản hồi đã có câu hỏi/yêu cầu tương ứng chưa?
- Điểm kết thúc của một participant có đang bị hiểu nhầm là mọi bên đều đã hoàn thành không?
- Chỉ số có đơn vị đếm và dấu thời gian liên kết được qua các bên không?

Collaboration diagram làm rõ trách nhiệm ở cả hai phía của một trao đổi. Khi kết hợp hình với bảng message, quy tắc và dữ liệu kiểm thử, BA có thể chuyển từ câu nói “hai bên có tích hợp” sang những hành vi cụ thể có thể xác nhận và nghiệm thu.