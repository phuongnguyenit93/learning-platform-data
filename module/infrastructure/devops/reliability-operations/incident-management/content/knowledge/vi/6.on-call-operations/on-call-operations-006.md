# Phân biệt chuyển cấp chức năng với chuyển cấp quản lý

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **chuyển cấp chức năng (functional escalation)** và **chuyển cấp quản lý (management/hierarchical escalation)**, xác định rõ mục tiêu của từng hình thức.
- Nhận diện tình huống cần **chuyên môn, quyền truy cập, năng lực xử lý kỹ thuật** và tình huống cần **quyết định, nguồn lực, ưu tiên hoặc trách nhiệm quản trị**.
- Phân biệt hai hình thức trên với **chuyển cấp vì không xác nhận cảnh báo (notification/no-ACK escalation)** và với việc **kích hoạt Incident Command**.
- Chọn đúng tuyến, đưa thông tin đủ để người được gọi hành động, ghi lại người nhận trách nhiệm, quyết định và mốc kiểm tra lại.
- Điều phối đồng thời hai hình thức khi sự cố nghiêm trọng, tránh chuyển việc vòng quanh hoặc lẫn lộn quyền ra quyết định với quyền thao tác kỹ thuật.
- Diễn tập và đánh giá chất lượng chuyển cấp thông qua dữ liệu incident, bàn giao và postmortem không đổ lỗi.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** tới **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Chuyển cấp đúng tuyến là cách huy động kiến thức và thẩm quyền cần thiết để giảm tác động tới người dùng mà vẫn duy trì an toàn.

> **Nguyên tắc:** Chuyển cấp không phải một lời phàn nàn về người đang trực. Đó là quy trình đưa **đúng năng lực hoặc đúng thẩm quyền** vào ứng phó khi xuất hiện điều kiện đã được định nghĩa. Chuyển cấp thành công chỉ khi người được gọi biết **mình phải làm gì** và đã **xác nhận tiếp nhận** phần trách nhiệm tương ứng.

## 1. Hai loại chuyển cấp trả lời hai câu hỏi khác nhau

**Chuyển cấp chức năng** trả lời: **“Ai có chuyên môn, công cụ hoặc quyền kỹ thuật phù hợp để giải quyết bước tiếp theo?”**

Ví dụ, kỹ sư Payment API đang trực đã xác minh lỗi giao dịch liên quan tới kết nối database dùng chung. Người này cần gọi **Data Platform on-call** để điều tra connection pool/replication. Đây là chuyển cấp **chức năng**, ngay cả khi người nhận có cấp bậc thấp hơn hoặc bằng người gọi.

**Chuyển cấp quản lý** trả lời: **“Ai có thẩm quyền đưa ra quyết định hoặc điều phối nguồn lực nằm ngoài phạm vi người xử lý?”**

Ví dụ, sự cố kéo dài, chỉ còn phương án chuyển lưu lượng sang vùng dự phòng làm phát sinh chi phí lớn và chấp nhận tạm thời một hạn chế nghiệp vụ. Nhóm cần người **được ủy quyền quyết định đánh đổi kinh doanh/ngân sách**, thay vì chỉ thêm một người phân tích log. Đây là chuyển cấp **quản lý hoặc thẩm quyền**.

### 1.1. Bảng so sánh nhanh

| Khía cạnh | Chuyển cấp chức năng | Chuyển cấp quản lý |
| --- | --- | --- |
| **Mục tiêu** | Bổ sung kỹ năng, công cụ, quyền kỹ thuật hoặc người sở hữu thành phần | Bổ sung thẩm quyền, nguồn lực, quyết định ưu tiên hoặc giải quyết xung đột tổ chức |
| **Tín hiệu kích hoạt** | Chẩn đoán vượt chuyên môn, phụ thuộc đội khác, thiếu quyền thao tác, runbook không phù hợp | Cần chấp nhận rủi ro/chi phí, tranh chấp ưu tiên, thiếu người, cam kết kinh doanh, phê duyệt vượt phạm vi |
| **Người được gọi** | SME, DBA, SRE, Security responder, Network on-call, chủ sở hữu nền tảng, người vận hành có quyền | Duty manager, engineering/operations manager, người sở hữu nghiệp vụ, cấp phê duyệt khẩn cấp hoặc lãnh đạo theo policy |
| **Câu hỏi cốt lõi** | “Anh/chị có thể xác minh hoặc thực hiện phần kỹ thuật nào?” | “Anh/chị có thể quyết định/huy động/phê duyệt việc gì?” |
| **Đầu ra mong đợi** | Chẩn đoán, phương án giảm thiểu, kiểm tra phụ thuộc, thực hiện thay đổi được phép | Quyết định có trách nhiệm, phân bổ nguồn lực, ưu tiên, chấp nhận rủi ro theo quyền hạn |
| **Ownership sau khi gọi** | Người/đội được gọi nhận một **đầu việc kỹ thuật**, incident vẫn có owner chung | Manager nhận **quyết định hoặc nhiệm vụ quản trị**; responder vẫn phụ trách thao tác theo vai trò |
| **Nguy cơ khi sai tuyến** | Gọi người không biết hệ thống, chờ quyết định kỹ thuật từ manager | Gọi thêm SME nhưng vẫn thiếu người có quyền duyệt hoặc xử lý xung đột nguồn lực |

Không phải mọi lần gọi cấp trên là management escalation. Nếu một trưởng nhóm trực tiếp là người duy nhất hiểu hệ thống cache, họ có thể được gọi **trong vai trò SME**. **Vai trò thực hiện tại thời điểm được gọi**, không phải chức danh trên sơ đồ tổ chức, quyết định bản chất của chuyển cấp.

### 1.2. Chuyển cấp không đồng nghĩa chuyển trách nhiệm hoàn toàn

Chuyển cấp có thể để **nhờ hỗ trợ** hoặc để **bàn giao**. Hai trường hợp phải nói rõ:

- **Thêm người hỗ trợ:** primary tiếp tục chịu trách nhiệm theo dõi ảnh hưởng dịch vụ; SME nhận điều tra database; manager nhận phê duyệt ngân sách.
- **Bàn giao trách nhiệm kỹ thuật:** người nhận mới xác nhận nhận nhiệm vụ cụ thể, người giao truyền đạt bối cảnh và ghi mốc chuyển giao.
- **Chuyển chỉ huy incident:** Incident Commander (IC) mới được chỉ định và xác nhận; đây là thay đổi vai trò điều phối, không tự phát sinh chỉ vì có management escalation.
- **Chuyển owner dịch vụ:** chỉ thay khi có quy trình ownership chính thức; không mặc định “đã nhờ đội DB thì đội DB chịu mọi lỗi thanh toán”.

## 2. Đặt hai hình thức trong vòng đời sự cố

Một cảnh báo production có thể trải qua nhiều bước:

~~~mermaid
flowchart TD
    A["Monitoring phát alert"] --> B["Routing tới primary đang trực"]
    B --> C{"Có ACK hợp lệ?"}
    C -- "Không" --> N["Chuyển cấp thông báo: backup / tuyến cuối"]
    C -- "Có" --> D["Triage tác động, chạy runbook an toàn"]
    N --> D
    D --> E{"Thiếu chuyên môn, quyền kỹ thuật hoặc owner phụ thuộc?"}
    E -- "Có" --> F["Chuyển cấp chức năng: SME / đội sở hữu"]
    E -- "Không" --> G["Tiếp tục giảm thiểu"]
    F --> G
    D --> H{"Cần quyết định, ưu tiên, nguồn lực ngoài thẩm quyền?"}
    H -- "Có" --> I["Chuyển cấp quản lý: người có quyền quyết định"]
    H -- "Không" --> G
    I --> G
    D --> J{"Đạt tiêu chí incident nghiêm trọng?"}
    J -- "Có" --> K["Kích hoạt Incident Command và truyền thông"]
    J -- "Không" --> G
    K --> G
    G --> L["Xác minh khôi phục và bàn giao việc tồn"]
~~~

Đây là mô hình khái niệm. **Các nhánh có thể chạy song song**, không phải hàng đợi “gọi SME xong mới gọi manager”. Với sự cố gây mất dữ liệu hoặc ảnh hưởng lớn, cần kích hoạt chỉ huy và tuyến chuyên môn ngay khi có bằng chứng, bất kể timer chuyển cấp thông báo đã hết hay chưa.

### 2.1. Tách ba trục thường bị lẫn

| Loại | Vì sao xảy ra | Ví dụ | Quan hệ với hai hình thức chính |
| --- | --- | --- | --- |
| **Notification/no-ACK escalation** | Chưa có người nhận cảnh báo hợp lệ trước thời hạn | Primary không ACK → page backup | Đây là **cơ chế bảo đảm tiếp nhận**; backup có thể thực hiện nhiệm vụ chức năng nhưng timer tự nó không phải quản lý |
| **Functional escalation** | Đã hoặc chưa có responder, nhưng cần năng lực kỹ thuật mới | Gọi DB on-call kiểm tra replication | Tuyến **kỹ thuật/ngang chuyên môn** |
| **Management escalation** | Cần quyết định hoặc nguồn lực ngoài thẩm quyền hiện tại | Phê duyệt phương án chịu chi phí lớn, ưu tiên nhân sự | Tuyến **thẩm quyền/quản trị** |
| **Incident Command activation** | Tác động/độ phức tạp đạt tiêu chí điều phối chính thức | Sev1 nhiều đội, cần IC/communications lead | Cơ chế chỉ huy; **IC không nhất thiết là line manager** |

Ví dụ primary **ACK sau một phút** nhưng không có quyền kiểm tra bảng dữ liệu thanh toán: không cần đợi timer no-ACK gọi backup. Primary chủ động **chuyển cấp chức năng/quyền kỹ thuật** theo runbook. Nếu đồng thời cần phê duyệt gián đoạn giao dịch có kiểm soát, kích hoạt **tuyến quản lý/thẩm quyền** mà không yêu cầu SME đại diện quyết định kinh doanh.

## 3. Những tình huống điển hình của chuyển cấp chức năng

### 3.1. Lỗi nằm ở miền kỹ thuật khác

Nhóm Core Payment sở hữu Payment API. Các giao dịch timeout vì database dùng chung bị nghẽn. Core Payment là **owner tác động khách hàng**, nhưng Data Platform sở hữu **công cụ và kiến thức database**.

Quy trình phù hợp:

1. Core Payment xác nhận lỗi giao dịch bằng SLI/trace, mốc bắt đầu, tỷ lệ lỗi và region.
2. Gọi Data Platform thông qua lịch on-call chuyên môn, gửi bằng chứng và nhiệm vụ cụ thể.
3. Data Platform **xác nhận đã nhận nhiệm vụ** kiểm tra pool/saturation/replication; các bước can thiệp theo quyền được cấp.
4. Core Payment tiếp tục theo dõi tỷ lệ giao dịch thành công, xử lý phần ứng dụng và nhận kết quả từ Data Platform.
5. Nếu là incident nghiêm trọng, IC điều phối các đầu việc; xác minh khôi phục ở cả database **và** hành trình thanh toán.

Không dùng “đã tag nhóm database” như bằng chứng việc điều tra đã được tiếp nhận.

### 3.2. Runbook không còn áp dụng hoặc cần chuyên gia

Một runbook hướng dẫn khởi động lại workload của phiên bản cũ nhưng hệ thống hiện tại có leader election và lưu trạng thái không giống trước. Primary nhận thấy thao tác có thể làm lỗi lan rộng.

**Hành vi đúng:** dừng thao tác nguy hiểm, thu thập version, trạng thái, logs/traces, điều kiện rollback và gọi người nắm kiến trúc hiện hành. Đây là chuyển cấp **chuyên môn**. Người được gọi cần xác nhận hướng xử lý nào an toàn; không yêu cầu primary “thử cho nhanh”.

### 3.3. Thiếu quyền production hợp lệ

Một thao tác giảm thiểu đã có runbook nhưng đòi hỏi quyền tạm thời theo cơ chế phê duyệt. Có thể gồm **hai việc khác nhau**:

- **Chức năng:** gọi người vận hành có quyền/đúng kỹ năng hoặc sử dụng quy trình cấp quyền được ủy quyền để thực thi thao tác.
- **Quản lý/thẩm quyền:** nếu chính sách yêu cầu người có thẩm quyền chấp thuận ngoại lệ hay rủi ro của thay đổi, phải lấy quyết định từ đúng vai trò phê duyệt.

Việc một manager đồng ý miệng **không tự thay thế kiểm soát truy cập** hoặc quy trình an ninh. Quyền thao tác vẫn phải được cấp hợp lệ, có nhật ký, phạm vi và thời hạn.

### 3.4. Những dấu hiệu chuyển cấp chức năng hợp lý

| Dấu hiệu | Năng lực còn thiếu | Đầu mối gợi ý |
| --- | --- | --- |
| Timeout truy vấn, replica lag, nguy cơ dữ liệu không nhất quán | Kiến thức database và quyền thao tác dữ liệu | DBA/Data Platform on-call |
| DNS, route, load balancer lỗi theo region | Chuyên môn mạng hoặc hạ tầng | Network/SRE on-call |
| Thanh toán lỗi ở cổng thứ ba | API hợp đồng/quan sát vendor và phương án dự phòng | Nhóm tích hợp thanh toán, hỗ trợ kỹ thuật nhà cung cấp |
| Suspicious access, lộ khóa, dấu hiệu xâm nhập | Điều tra bảo mật và bảo toàn chứng cứ | Security incident response |
| Sai lệch dữ liệu nghiệp vụ | Hiểu logic nghiệp vụ và đối soát | Data owner và chuyên gia nghiệp vụ |
| Rollout/feature flag gây lỗi | Kiến thức deployment và rollback theo version | Owner phát hành / người có quyền |
| Nhiều incident kỹ thuật cùng lúc | Khả năng xử lý song song | Backup, responder từ nhóm liên quan |

Mục tiêu của cuộc gọi là **đầu việc rõ, có dữ liệu và tiêu chí xác minh**, không chỉ có thêm một cái tên trong kênh chat.

## 4. Những tình huống điển hình của chuyển cấp quản lý

### 4.1. Cần chấp nhận đánh đổi kinh doanh hoặc rủi ro

Ví dụ Payment API có phương án chuyển một phần giao dịch sang nhà cung cấp dự phòng. Chuyển đổi có thể:

- Làm tăng chi phí giao dịch đáng kể.
- Tạm ngừng một phương thức thanh toán ít phổ biến.
- Tác động đến nghĩa vụ hợp đồng với đối tác.
- Đòi hỏi quyết định ưu tiên giữa tính sẵn sàng, chi phí, bảo mật và khả năng đối soát.

SME có thể **đánh giá tính khả thi kỹ thuật**, nhưng người có thẩm quyền kinh doanh/ứng phó theo policy phải **quyết định chấp nhận đánh đổi**. Đây là tuyến quản lý/thẩm quyền. Sau quyết định, responder kỹ thuật vẫn triển khai trong quyền hạn và giám sát điều kiện rollback.

### 4.2. Thiếu nguồn lực hoặc xung đột ưu tiên giữa đội

Hai Sev1 phát sinh đồng thời cần cùng một nhóm DB có số người hạn chế. IC có thể điều phối trong phạm vi được giao. Nếu việc điều phối vượt quyền IC, hoặc cần huy động ngoài lịch trực, bổ sung nhân sự, tạm hoãn thay đổi kinh doanh quan trọng, cần tuyến **quản lý nguồn lực**.

Điều được yêu cầu không phải “nhờ manager kiểm tra log”, mà là:

> “Chúng tôi có hai incident đang ảnh hưởng thanh toán và đặt hàng, cùng cần chuyên gia DB; hiện một kỹ sư đủ quyền. Cần quyết định ưu tiên công việc và huy động thêm người có quyền trong khung trực. IC đang giữ điều phối kỹ thuật.”

### 4.3. Vượt phạm vi quyết định được ủy quyền

Một responder có thể được phép rollback một deployment đã biết, nhưng không được tự quyết định:

- Chấp nhận rủi ro mất/không đối soát một phần dữ liệu.
- Tắt một kênh thanh toán quan trọng trên toàn hệ thống trong thời gian dài.
- Công bố thông tin sự cố hoặc cam kết thời điểm khôi phục cho khách hàng.
- Vượt hạn mức chi phí, dùng hạ tầng thay thế chưa được phê duyệt.
- Chuyển nhân lực từ nhiệm vụ kinh doanh trọng yếu khác sang ứng phó dài hạn.

Khi đó cần gọi **người có quyền cụ thể**. “Manager” ở đây là vai trò theo **ma trận thẩm quyền**, không mặc định người quản lý trực tiếp của nhân viên. Quy trình bảo mật, pháp lý, tuân thủ hoặc truyền thông có thể giao quyền cho đầu mối chuyên trách.

### 4.4. Ngưỡng cam kết và yêu cầu thông báo

Mức nghiêm trọng, thời lượng gián đoạn hoặc tác động khách hàng có thể kích hoạt yêu cầu **thông báo cho các bên liên quan, báo cáo theo hợp đồng hoặc huy động lãnh đạo vận hành**. Quy tắc cần tách:

- **Thông báo tình hình (management notification):** để người có liên quan biết và hỗ trợ chuẩn bị.
- **Chuyển cấp quản lý để quyết định:** yêu cầu người có thẩm quyền chọn phương án, cấp nguồn lực hoặc chấp nhận rủi ro.
- **Kích hoạt truyền thông incident:** giao communications lead chuẩn bị thông báo theo chính sách.

Một thông báo “FYI sự cố Sev1 đang diễn ra” **chưa phải yêu cầu ra quyết định**. Tài liệu nên nêu trường hợp nào chỉ thông báo và trường hợp nào cần câu trả lời phê duyệt/cam kết.

### 4.5. Khi nào không cần gọi quản lý?

Không nên mặc định mọi cảnh báo quan trọng hoặc mọi Sev1 đều phải xin manager phê duyệt từng lệnh kỹ thuật. Nếu runbook đã có **quyền tự chủ và giới hạn hành động rõ**, responder/IC nên xử lý trong phạm vi đó. Chỉ gọi quản lý khi chính sách yêu cầu thông báo hoặc có **quyết định, xung đột hay nguồn lực vượt thẩm quyền hiện tại**.

Ngược lại, khi dấu hiệu mất dữ liệu hoặc nguy cơ pháp lý rõ ràng, việc chờ một khoảng thời gian kỹ thuật cố định trước khi kích hoạt đầu mối có thẩm quyền có thể làm tình hình xấu thêm. Cần làm theo ngưỡng đã duyệt.

## 5. Ranh giới với Incident Commander và quản lý trực

**IC là vai trò điều phối incident**, còn **manager là vai trò quản lý nguồn lực/quyết định theo phạm vi quyền hạn**. Một người có thể đồng thời là IC và manager, nhưng phải công bố đang hành động dưới vai trò nào.

| Quyết định hoặc nhiệm vụ | Primary / Technical lead | Incident Commander | SME | Manager/đầu mối có thẩm quyền |
| --- | --- | --- | --- | --- |
| Xác minh chỉ số lỗi, kiểm tra logs/traces | Trực tiếp thực hiện | Theo dõi thông tin để điều phối | Hỗ trợ miền chuyên môn | Chỉ cần tham gia nếu có trách nhiệm kỹ thuật |
| Đề xuất giảm thiểu theo runbook | Đề xuất/thực hiện trong quyền | Điều phối thứ tự và thay đổi lớn | Đánh giá chuyên môn | Phê duyệt nếu vượt phạm vi được ủy quyền |
| Gọi thêm đội kỹ thuật | Chủ động gọi theo trigger | Huy động và phân vai ở incident | Nhận đầu việc được giao | Hỗ trợ khi cần nguồn lực ngoài quyền IC |
| Phân công hành động của nhiều đội | Nhận/giải quyết đầu việc | Chủ trì trong incident | Nhận nhiệm vụ cụ thể | Giải quyết xung đột nguồn lực vượt quyền |
| Phân cấp impact/severity | Cung cấp bằng chứng và đề xuất | Xác nhận/điều phối theo policy | Cung cấp dữ liệu | Tham gia theo thẩm quyền và nghĩa vụ thông báo |
| Chấp nhận đánh đổi kinh doanh lớn | Nêu phương án, tác động/rủi ro | Tập hợp lựa chọn và xin quyết định | Nêu ràng buộc kỹ thuật | Quyết định nếu được ủy quyền |
| Cập nhật khách hàng/stakeholder | Cung cấp sự thật kỹ thuật | Chốt nhịp và chủ sở hữu truyền thông | Xác nhận dữ kiện chuyên môn | Nhận thông tin/phê duyệt nếu chính sách yêu cầu |
| Xác minh khôi phục và phần tồn | Kiểm tra SLI, end-to-end, dữ liệu | Kết luận tình trạng incident theo quy trình | Xác minh thành phần phụ thuộc | Xác nhận nghĩa vụ kinh doanh còn mở khi cần |

Bảng là **phân vai minh họa**, không thay thế RACI hay ma trận quyền quyết định của tổ chức. Một số nơi giao quyền tuyên bố severity, phê duyệt truyền thông hoặc đóng incident cho vai trò khác. Trước ca trực cần biết đúng chính sách đang có hiệu lực.

### 5.1. Trường hợp quản lý vừa là SME

Giả sử quản lý đội hạ tầng đồng thời là chuyên gia duy nhất về cơ chế leader election của hệ thống queue. Nếu gọi họ để phân tích hiện tượng split-brain, đây là **functional escalation** theo vai trò kỹ thuật. Nếu sau đó yêu cầu họ quyết định tạm dừng luồng xuất hóa đơn để ngăn phát sinh giao dịch sai, đây là **management/authority escalation** nếu quyết định thuộc quyền được giao.

Ghi rõ **mục tiêu của từng yêu cầu** để tránh hiểu rằng họ đã phê duyệt rủi ro chỉ vì vừa trao đổi log.

## 6. Cây quyết định chọn đúng tuyến

Khi chuẩn bị gọi người khác, trả lời lần lượt các câu hỏi:

1. **Có người đủ điều kiện ACK và đang phản hồi không?** Nếu chưa, dùng **notification escalation** đến backup/tuyến cuối; nếu cả hai không thể nhận, kích hoạt kênh dự phòng.
2. **Tác động có đạt tiêu chí incident nghiêm trọng không?** Nếu có, kích hoạt **IC, responder và truyền thông** theo severity policy; có thể chạy song song các nhánh tiếp theo.
3. **Vướng mắc hiện tại là kiến thức, công cụ, quyền kỹ thuật hay ownership một thành phần?** Nếu có, **functional escalation** tới SME/owner phù hợp.
4. **Vướng mắc là quyền quyết định, chấp nhận rủi ro, ưu tiên nguồn lực hoặc nghĩa vụ kinh doanh?** Nếu có, **management/authority escalation** tới người được ủy quyền.
5. **Có cả hai loại vướng mắc?** Gọi **cả hai tuyến** với nhiệm vụ phân biệt; IC điều phối để thống nhất phương án.
6. **Người được gọi đã xác nhận nhận nhiệm vụ chưa?** Nếu chưa, tiếp tục tuyến escalation của chính nhóm đó; giữ ownership và giám sát tác động.

~~~mermaid
flowchart TD
    A["Có alert / incident"] --> B{"Đã có responder ACK hợp lệ?"}
    B -- "Chưa" --> N["Notification escalation: backup / tuyến cuối"]
    B -- "Rồi" --> C["Đánh giá tác động và rào cản"]
    N --> C
    C --> I{"Đạt tiêu chí Incident Command?"}
    I -- "Có" --> IC["Kích hoạt IC / phân vai"]
    I -- "Không" --> D{"Thiếu năng lực hoặc owner kỹ thuật?"}
    IC --> D
    D -- "Có" --> F["Functional: SME / đội phụ thuộc"]
    D -- "Không" --> E{"Cần quyết định / nguồn lực vượt quyền?"}
    F --> E
    E -- "Có" --> M["Management: người có thẩm quyền"]
    E -- "Không" --> H["Tiếp tục điều tra và giảm thiểu"]
    M --> H
    H --> R["Xác nhận ownership, mốc cập nhật và khôi phục"]
~~~

Sơ đồ chỉ giúp phân loại. Không cần tuần tự chờ SME mới được xin quyền quản lý nếu điều kiện đã rõ. Trước hết cần **bảo đảm an toàn hệ thống và trách nhiệm liên tục**.

### 6.1. Ma trận lựa chọn theo tình huống

| Dấu hiệu | Chuyển cấp chức năng? | Chuyển cấp quản lý? | Vì sao? |
| --- | --- | --- | --- |
| Lỗi DB replication, API thất bại | **Có** | Chưa cần nếu trong quyền xử lý | Cần người hiểu thành phần dữ liệu |
| Cần phê duyệt chuyển lưu lượng gây tăng chi phí ngoài hạn mức | Có nếu cần đánh giá/triển khai kỹ thuật | **Có** | Cần người duyệt đánh đổi kinh doanh |
| Không ACK ở primary sau thời hạn | Backup qua **notification escalation** | Không mặc định | Mục tiêu là có responder, chưa phải quyết định quản lý |
| Hai incident tranh cùng một chuyên gia | Có thể gọi thêm SME | **Có nếu IC không đủ quyền phân bổ** | Cần giải quyết ưu tiên/nguồn lực |
| Có dấu hiệu lộ dữ liệu khách hàng | **Có**, Security responder | **Có khi cần quyết định/nghĩa vụ báo cáo theo policy** | Kết hợp kỹ thuật, pháp lý và quản trị |
| Primary thiếu quyền làm thay đổi đã duyệt | **Có**, người vận hành được cấp quyền | Có **nếu cần phê duyệt ngoại lệ** | Tách quyền thao tác khỏi quyền chấp thuận |
| Runbook sai phiên bản | **Có** | Không mặc định | Cần đánh giá kỹ thuật và sửa runbook |
| Khách hàng lớn bị gián đoạn kéo dài, cần điều chỉnh cam kết dịch vụ | Có nếu vẫn cần chuyên gia khắc phục | **Có** | Cần quyết định dịch vụ/hợp đồng và truyền thông |
| Người trực kiệt sức sau incident xuyên đêm | Backup/đội kỹ thuật thay ca | **Có nếu thiếu nguồn lực hoặc cần điều phối ca** | Duy trì an toàn, bù nghỉ và coverage |

## 7. Cách gọi chuyển cấp chức năng hiệu quả

Một yêu cầu “DB hỏng rồi, vào xem giúp” khiến SME phải tự tìm lại bối cảnh. Yêu cầu tốt dùng thông tin đã quan sát được:

- **Incident ID và severity:** liên kết một nguồn sự thật chung.
- **Tác động:** dịch vụ, người dùng/region, thời điểm bắt đầu, SLI đang xấu như thế nào.
- **Bằng chứng kỹ thuật:** trace, lỗi, thay đổi gần đây, biểu đồ, giả thuyết có độ tin cậy.
- **Điều đã làm và kết quả:** tránh SME lặp thao tác.
- **Vướng mắc cụ thể:** cần xem replication lag, phân tích query plan hay kiểm tra vendor timeout?
- **Yêu cầu xác nhận:** ai tiếp nhận đầu việc, khi nào cập nhật, kênh nào dùng để trao đổi?
- **Ranh giới an toàn:** quyền, thao tác nguy cơ cao, người phê duyệt, điều kiện rollback.

### 7.1. Mẫu thông điệp cho SME

> **[Functional escalation] INC-EXAMPLE-118 / Payment API / Sev1 tạm thời.** Từ 21:06 ICT, giao dịch thành công giảm từ khoảng 99% xuống 68% ở region A; trace cho thấy timeout tới database tăng mạnh, chưa xác định nguyên nhân. Core Payment đã kiểm tra deployment và không thấy thay đổi mới trong 30 phút gần nhất. Nhờ Data Platform on-call **xác nhận nhận đầu việc** kiểm tra connection pool/replica và đề xuất bước giảm thiểu an toàn. Vui lòng cập nhật trong kênh incident ở mốc kiểm tra tiếp theo. IC đang điều phối; Core Payment tiếp tục sở hữu tác động giao dịch.

Các tên, số liệu và thời điểm đều **giả định cho học tập**. Không dán log chứa token, khóa hay thông tin khách hàng vào kênh không được cấp quyền.

### 7.2. Tiêu chí xác nhận thành công

Chuyển cấp chức năng **được tiếp nhận** khi SME hoặc tuyến kỹ thuật phù hợp xác nhận:

- **Đã nhận nhiệm vụ nào** và có thể bắt đầu trong khung cam kết.
- **Ai thực hiện**, kênh phối hợp, mốc cập nhật và rủi ro cần biết.
- **Phạm vi trách nhiệm**: thành phần kỹ thuật nào do họ xử lý, owner dịch vụ nào vẫn theo dõi khách hàng.
- **Điều kiện tiếp tục leo thang** nếu cũng thiếu quyền/chuyên môn.

Một tin nhắn “đã gửi”, tag @team hoặc bot trả lời không đủ chứng minh đầu việc đã có người nhận. Nếu người được gọi không phản hồi, dùng escalation policy của chính nhóm đó và báo IC về khoảng trống.

## 8. Cách gọi chuyển cấp quản lý hiệu quả

Chuyển cấp quản lý cần đưa ra **quyết định cần được thực hiện**, không chỉ gửi một tình hình dài. Mẫu yêu cầu nên có:

1. **Vấn đề và tác động:** dịch vụ, severity, khách hàng, chi phí/rủi ro dự kiến, điểm chưa chắc chắn.
2. **Vì sao vượt thẩm quyền hiện tại:** thiếu quyền phê duyệt, xung đột ưu tiên, vượt hạn mức, ảnh hưởng hợp đồng.
3. **Phương án có thể lựa chọn:** mức độ khả thi, lợi ích và rủi ro; nếu thiếu dữ liệu phải nói rõ.
4. **Đề xuất của IC và kỹ thuật:** phương án ưu tiên theo thông tin đã có.
5. **Quyết định cần người nhận đưa ra:** phê duyệt, từ chối, cấp nguồn lực, chấp nhận rủi ro trong giới hạn hoặc chuyển tới người có quyền khác.
6. **Hạn quyết định và hệ quả nếu chậm:** dựa trên rủi ro và policy, không đặt deadline tùy tiện chỉ để gây áp lực.
7. **Người thực thi và điều kiện kiểm chứng:** ai làm sau quyết định, ghi ở đâu, khi nào rà soát lại.

### 8.1. Mẫu yêu cầu phê duyệt

> **[Management escalation – quyết định cần có] INC-EXAMPLE-118 / Payment API / Sev1.** Giao dịch thất bại khoảng 32% tại region A từ 21:06 ICT. Kỹ thuật đã xác minh tuyến nhà cung cấp chính không ổn định. Có phương án chuyển lưu lượng sang đối tác dự phòng đã kiểm thử, dự kiến giảm lỗi nhưng chi phí tăng ngoài ngưỡng phê duyệt của IC; còn rủi ro cần đối soát các giao dịch đang chờ. **Đề nghị đầu mối được ủy quyền quyết định** có cho phép chuyển tối đa 40% lưu lượng trong 30 phút, kèm theo theo dõi tỷ lệ thành công và rollback nếu lỗi tăng. IC sẽ công bố quyết định; người vận hành có quyền sẽ thực hiện, đội nghiệp vụ kiểm tra dữ liệu. Nếu không được chấp thuận, nhóm giữ nguyên tuyến, tiếp tục các biện pháp không vượt quyền và cập nhật ảnh hưởng.

Không công bố tỷ lệ/chi phí giả định như số liệu thật. Người xin phê duyệt cần kiểm tra **đúng vai trò có thẩm quyền theo ma trận của tổ chức**, ghi quyết định và phạm vi; ý kiến của người không được ủy quyền không tạo ra quyền thực thi.

### 8.2. Các phản hồi cần xử lý

| Phản hồi quản lý | Hành động tiếp theo |
| --- | --- |
| **Phê duyệt có điều kiện** | Ghi chính xác giới hạn, thời hạn, tiêu chí rollback và người thực thi; xác minh quyền thao tác hợp lệ |
| **Không phê duyệt** | Ghi quyết định và lý do được phép chia sẻ; IC xem xét phương án giảm thiểu khác |
| **Cần thêm dữ kiện** | Chỉ định người thu thập và mốc cập nhật; đánh giá tác động của việc chậm quyết định |
| **Người nhận không có quyền quyết định** | Chuyển đến người được ủy quyền và giữ ownership, không coi yêu cầu đã được duyệt |
| **Không phản hồi trong thời hạn quan trọng** | Tiếp tục qua tuyến management/on-duty authority fallback theo policy; không mặc nhiên xem im lặng là đồng ý |
| **Đề xuất hành động vượt kiểm soát bảo mật/an toàn** | Nêu rõ ranh giới, yêu cầu đánh giá/phê duyệt theo chính sách; không bỏ qua kiểm soát có hiệu lực |

## 9. Khi cả hai loại chuyển cấp cùng cần thiết

Trong incident lớn, **chuyển cấp chức năng và quản lý bổ trợ nhau**. Vấn đề nảy sinh khi chỉ thực hiện một loại:

- Gọi nhiều SME nhưng không ai có quyền phê duyệt phương án rủi ro cao → điều tra kéo dài mà không có quyết định.
- Gọi nhiều manager nhưng thiếu chuyên gia thực hiện/kiểm chứng → ra quyết định nhưng không đủ năng lực khắc phục.
- Gọi đúng cả hai nhưng không có IC hoặc trách nhiệm rõ ràng → các nhóm thực hiện thay đổi xung đột và thông tin khách hàng không nhất quán.

### 9.1. Quy trình phối hợp

1. **Primary/technical lead** ghi tác động, giả thuyết, mức severity và việc đang làm.
2. **IC** (khi đã có) phân tách thành các đầu việc kỹ thuật, điều phối, quyết định và truyền thông.
3. **Functional route:** gọi đúng SME/owner; có người nhận, nhiệm vụ và thời hạn cập nhật.
4. **Management route:** nêu quyết định cần có, lựa chọn, rủi ro, thời hạn và người có quyền.
5. **Khi có quyết định:** IC công bố phạm vi và chủ sở hữu; SME/technical lead thực hiện bước đã duyệt trong quyền truy cập phù hợp.
6. **Đánh giá hiệu quả:** theo SLI, giao dịch end-to-end, dữ liệu, backlog và các rủi ro còn mở.
7. **Ghi timeline:** người đưa quyết định, người thực thi, kết quả và mốc tiếp theo; postmortem xem liệu các tuyến có được kích hoạt kịp thời hay không.

### 9.2. Sơ đồ phân vai

~~~mermaid
flowchart LR
    IC["Incident Commander"] --> TL["Technical Lead / Primary"]
    IC --> COM["Communications Lead"]
    TL --> SME["SME: Data Platform / Network"]
    IC --> AUTH["Duty Manager / Authority"]
    SME --> PLAN["Phương án kỹ thuật và bằng chứng"]
    AUTH --> DEC["Quyết định nguồn lực / đánh đổi"]
    PLAN --> EXE["Thực thi được ủy quyền"]
    DEC --> EXE
    EXE --> VERIFY["Xác minh khôi phục và dữ liệu"]
    VERIFY --> IC
~~~

Sơ đồ không ngụ ý SME phải xin quyết định cho **mọi** thao tác: hành động nằm trong runbook và quyền đã duyệt có thể được thực hiện theo chính sách. Management escalation chỉ bắt buộc ở những ranh giới quyền quyết định đã xác định.

## 10. Chính sách ví dụ bằng cấu hình giả lập

Cấu hình dưới đây dùng **YAML giả lập** để biểu diễn logic; **không phải schema triển khai trực tiếp** của Alertmanager, PagerDuty, Opsgenie hay công cụ nào khác. Tên lịch, mốc và phạm vi là ví dụ.

~~~yaml
# PSEUDO-CONFIG: dùng cho đào tạo, không triển khai nguyên dạng lên production.
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

response:
  primary_schedule: core-payment-primary
  backup_schedule: core-payment-backup
  incident_command_route: incident-command-oncall

notification_escalation:
  first_page_at: "T+0m"
  backup_if_no_ack_at: "T+5m"
  final_resort_if_no_ack_at: "T+10m"
  final_resort: incident-intake-oncall
  retries_reset_timer: false

functional_escalation:
  triggers:
    - missing_required_skill
    - dependency_owned_by_another_team
    - no_safe_runbook_step
    - insufficient_technical_privilege
    - concurrent_incidents_or_responder_unavailable
  routes:
    database: data-platform-oncall
    network: network-platform-oncall
    security: security-response-oncall
    vendor_api: payment-integrations-oncall
  require_task_ack: true
  retain_customer_impact_owner: true

management_escalation:
  triggers:
    - decision_outside_incident_command_authority
    - business_risk_acceptance_required
    - emergency_budget_exceeds_delegation
    - unresolved_resource_priority_conflict
    - contractual_or_external_obligation_decision
  authority_source: approved-decision-rights-matrix
  decision_route: duty-manager-or-designated-business-owner
  require_explicit_decision_and_scope: true
  no_response: authority-fallback-route

incident_handling:
  on_confirmed_sev1:
    activate_incident_command: true
    start_communications_policy: true
  record_technical_owner_and_decision_owner_separately: true
  link_escalations_to_incident_id: true

fallback:
  paging_unavailable: approved-independent-emergency-call-tree
  unknown_owner: incident-intake-oncall
~~~

**Điểm triển khai:** quy tắc chọn đúng người phải tra cứu **lịch trực và ma trận quyền hiện hành**, không gắn cứng cá nhân. Người trả lời manager escalation phải có **quyền quyết định cụ thể**, còn người được gọi functional escalation phải có **năng lực và quyền thao tác** phù hợp. Nếu tổ chức có quy trình khẩn cấp khác, dùng chính sách đã được duyệt và kiểm thử trước ca trực.

## 11. Case study: Payment API lỗi, phải gọi SME và người ra quyết định

**Bối cảnh giả định:** Payment API production lỗi thanh toán ngoài giờ, ảnh hưởng nhiều khách hàng. Core Payment có primary đang trực là An; Data Platform có on-call riêng; một đầu mối được ủy quyền quyết định chi phí/phương án dự phòng. Sự cố đạt tiêu chí Sev1, IC được kích hoạt.

### 11.1. Diễn biến và quyết định

| Thời điểm ICT | Dữ kiện và sự kiện | Tuyến cần kích hoạt | Kết quả mong đợi |
| --- | --- | --- | --- |
| **21:04** | Alert tỷ lệ giao dịch thành công giảm, An ACK | Tiếp nhận ban đầu | An triage, xác minh mức ảnh hưởng và mở runbook |
| **21:07** | SLI cho thấy nhiều khách hàng không thể thanh toán; đủ Sev1 | Incident Command | IC nhận điều phối, cập nhật stakeholder theo policy |
| **21:10** | Trace chỉ ra timeout từ database dùng chung; Core Payment thiếu quyền xem một số chỉ số cluster | **Functional:** Data Platform on-call | SME nhận nhiệm vụ kiểm tra kết nối/replication, cung cấp hướng giảm thiểu |
| **21:16** | SME xác minh nút dữ liệu bất ổn; biện pháp failover kỹ thuật khả thi nhưng có nguy cơ đối soát và tăng chi phí vận hành | Functional + chuẩn bị yêu cầu quản lý | Technical lead tổng hợp phương án, rủi ro, điều kiện rollback |
| **21:19** | Muốn chuyển một phần lưu lượng cần người được ủy quyền chấp nhận đánh đổi đã nêu | **Management/authority** | Người có thẩm quyền quyết định phạm vi và giới hạn |
| **21:22** | Quyết định cho phép failover có kiểm soát được ghi nhận | Phối hợp thực thi | SME và responder được cấp quyền thực hiện theo runbook; IC giữ điều phối |
| **21:34** | Lỗi giao dịch giảm, nhưng còn yêu cầu đang retry | Xác minh kỹ thuật và nghiệp vụ | Core Payment kiểm tra giao dịch; Data Platform kiểm tra dữ liệu; chưa tuyên bố khôi phục hoàn toàn |
| **22:03** | SLI và giao dịch end-to-end đã đạt ngưỡng, backlog có phương án xử lý rõ | IC xác nhận theo chính sách | Cập nhật tình trạng, giao việc còn mở, lập postmortem không đổ lỗi |

Đây là tình huống **giả định**, các mốc và dữ liệu không phản ánh hệ thống thật. Nó minh họa:

- Gọi Data Platform là **functional escalation** vì cần kiến thức/quyền về database.
- Gọi người quyết định phương án failover rủi ro cao là **management escalation**.
- Gọi IC là **kích hoạt vai trò điều phối**, không thay thế hai yêu cầu trên.
- An đã ACK nên timer no-ACK **không phải nguyên nhân** của hai lần chuyển cấp.
- Người có thẩm quyền quyết định **không tự động thực hiện thao tác**, và SME tham gia kỹ thuật **không tự chấp nhận rủi ro kinh doanh**.

### 11.2. Nhánh thay thế A: SME chưa nhận việc

An gửi yêu cầu Data Platform lúc 21:10 nhưng đến mốc kiểm tra vẫn chưa ai xác nhận. Việc gửi thông báo **không đủ xem là nhận đầu việc**. An/IC phải dùng escalation policy của Data Platform tới backup hoặc tuyến cuối, giữ phần trách nhiệm tác động khách hàng và ghi tình trạng chưa có SME. Nếu cần, IC ưu tiên nguồn lực kỹ thuật thay thế.

### 11.3. Nhánh thay thế B: người phê duyệt không phản hồi

Đến thời hạn quyết định mà đầu mối chưa xác nhận, IC không được tự coi là đã phê duyệt. Dùng **tuyến phê duyệt dự phòng đã được ủy quyền** hoặc cân nhắc phương án an toàn nằm trong quyền hiện có. Cần ghi tác động tiếp diễn, thời hạn và hệ quả quyết định chậm.

### 11.4. Nhánh thay thế C: quản lý đề nghị “thử luôn” dù chưa có quyền

Nhóm phải giải thích ranh giới bảo mật và rủi ro. Người được ủy quyền có thể ra quyết định trong phạm vi policy; kỹ sư thực thi vẫn phải có **quyền hợp lệ, điều kiện an toàn và rollback**. Quyết định của một cá nhân không làm mất nghĩa vụ bảo vệ dữ liệu hoặc các bước kiểm soát bắt buộc.

### 11.5. Nhánh thay thế D: IC cũng là quản lý

Nếu IC có quyền phê duyệt việc chuyển tải trong phạm vi được giao, IC có thể đưa quyết định; timeline phải ghi rõ **quyền nào đã được sử dụng, phạm vi ra sao**. Nếu vượt thẩm quyền IC, tiếp tục tới đầu mối được ủy quyền. Cùng một người kiêm hai vai trò **không xóa ranh giới trách nhiệm**.

## 12. Runbook chuyển cấp: mẫu tự chứa

Một runbook phải giúp người trực biết **khi nào gọi, gọi đúng ai, cần người đó làm gì, và khi nào phải gọi tiếp**. Có thể dùng mẫu:

~~~markdown
# Runbook escalation cho <service>

## Phạm vi
- Dịch vụ, môi trường, đội owner:
- Giờ cam kết hỗ trợ, severity:
- Lịch primary/backup và tuyến cuối:
- Incident bridge, dashboard, catalog:

## Notification escalation
- Điểm bắt đầu timer ACK:
- No-ACK threshold và tuyến backup:
- Tuyến cuối, cách kiểm tra ACK hợp lệ:
- Kênh fallback khi paging lỗi:

## Functional escalation
- Trigger về triệu chứng/phụ thuộc/chuyên môn:
- SME/đội owner được tra qua lịch nào:
- Dữ liệu cần cung cấp:
- Nhiệm vụ kỹ thuật mong đợi:
- Điều kiện ACK nhiệm vụ, ngưỡng gọi tiếp:
- Ranh giới thao tác, rollback và quyền production:

## Management escalation
- Trigger quyền quyết định, rủi ro, chi phí, nguồn lực:
- Ma trận thẩm quyền và người trực được ủy quyền:
- Phương án, tác động và quyết định cần có:
- Giới hạn phê duyệt và thời hạn hiệu lực:
- Tuyến dự phòng nếu người quyết định không phản hồi:

## Điều phối và xác minh
- IC/communications lead khi đạt ngưỡng:
- Chủ sở hữu tác động khách hàng:
- Owner từng đầu việc và mốc cập nhật:
- Tiêu chí giảm thiểu/khôi phục, dữ liệu còn tồn:
- Timeline/postmortem và hành động cải tiến:
~~~

Đừng sao chép số điện thoại cá nhân, token hay mật khẩu vào runbook công khai. Tham chiếu tới **lịch và danh bạ có kiểm soát truy cập**. Sau thay đổi tổ chức/ownership phải kiểm tra lại cả tuyến chức năng và tuyến thẩm quyền.

## 13. Kiểm thử và diễn tập hai tuyến

### 13.1. Cách diễn tập an toàn

Sử dụng **tabletop**, sự kiện giả lập hoặc bài test thông báo có kiểm soát. Một diễn tập tốt phải làm rõ hành động khi **người được gọi không nhận việc**, vì ở đó khoảng trống trách nhiệm dễ xuất hiện. Tránh gây lỗi production để diễn tập nếu chưa được phê duyệt.

| ID | Kịch bản | Loại trọng tâm | Tiêu chí đạt |
| --- | --- | --- | --- |
| **F01** | Database mất kết nối, primary thiếu kỹ năng | Chức năng | Gọi Data Platform, gửi bằng chứng, SME ACK đầu việc |
| **F02** | Runbook không áp dụng với version mới | Chức năng | Dừng thao tác nguy hiểm, gọi SME, có hướng xử lý an toàn |
| **F03** | Lỗi bảo mật cần phân tích dấu vết | Chức năng/chuyên trách | Gọi Security incident response, không phát tán bí mật |
| **F04** | Cần quyền production tạm thời | Chức năng + có thể quản lý | Gọi đúng người có quyền/approval, không chia sẻ tài khoản |
| **M01** | Failover vượt hạn mức chi phí đã ủy quyền | Quản lý | Có quyết định có phạm vi, người thực thi, điều kiện dừng |
| **M02** | Hai incident tranh cùng nguồn lực | Quản lý | Có ưu tiên được duyệt và phân công rõ |
| **M03** | Cần thông báo đối tác theo cam kết | Quản lý/truyền thông | Đúng người quyết định và communications lead |
| **M04** | Đầu mối phê duyệt không trả lời | Quản lý | Đi qua tuyến authority fallback, không coi im lặng là đồng ý |
| **N01** | Primary không ACK alert | Notification | Backup/tuyến cuối được gọi đúng mốc; có người tiếp nhận |
| **I01** | Sev1 nhiều đội, manager và SME đều tham gia | Incident Command | IC điều phối, không chia hai incident hoặc hai luồng thay đổi |
| **I02** | SME đã vào kênh chat nhưng chưa nhận nhiệm vụ | Chức năng/ownership | Nhận ra chưa có ACK đầu việc và tiếp tục gọi đúng tuyến |
| **I03** | SLI xanh nhưng backlog và dữ liệu chưa xác minh | Phục hồi | Không đóng incident sai; có người sở hữu phần tồn |

### 13.2. Hồ sơ đánh giá diễn tập

Một bài kiểm thử đủ bằng chứng nên có:

- Alert/incident ID, thời gian kèm múi giờ, severity và tác động mô phỏng.
- Tín hiệu kích hoạt (thiếu năng lực hay thiếu thẩm quyền), rule và tuyến được chọn.
- Ai được gọi, qua kênh nào, khi nào xác nhận, nhiệm vụ hay quyết định cụ thể.
- Người giữ trách nhiệm incident/tác động khách hàng trong suốt thời gian chờ.
- Quyết định/điều kiện thực thi, giới hạn quyền và mốc cập nhật.
- Kết quả giảm thiểu và tiêu chí khôi phục; lỗi phát hiện và người phụ trách sửa.

Nếu một bài test không đạt, cập nhật **runbook, lịch, ma trận quyết định hoặc quyền truy cập**, rồi test lại. Ghi lỗi như một cơ hội cải tiến hệ thống, không chỉ là lỗi nhớ quy trình của cá nhân.

## 14. Chỉ số để đánh giá hiệu quả

| Chỉ số | Cách hiểu | Cần tránh |
| --- | --- | --- |
| **Thời gian nhận diện cần chuyển cấp** | Từ khi có dấu hiệu đủ điều kiện đến khi responder/IC nhận ra | Phán xét cá nhân khi telemetry/runbook chưa giúp thấy tín hiệu |
| **Time to functional escalation** | Từ lúc xác định thiếu năng lực tới yêu cầu đúng đội kỹ thuật | Chỉ đo thời gian gửi message mà bỏ qua ACK |
| **Time to accepted technical ownership** | Từ lúc gọi SME tới lúc nhiệm vụ được xác nhận nhận | Coi tag @team là thành công |
| **Time to management decision** | Từ lúc yêu cầu quyết định hợp lệ tới khi có quyết định rõ phạm vi | Loại khỏi thống kê các trường hợp không ai phản hồi |
| **First-correct-route rate** | Tỷ lệ chuyển cấp vào đúng tuyến ngay lần đầu | Nhầm nhiều lần gọi vì sự cố phức tạp với định tuyến sai |
| **Unaccepted escalation rate** | Yêu cầu đến hạn chưa có người nhận/chưa có quyết định | Che các tình huống không phản hồi |
| **Severity-to-IC latency** | Từ xác nhận đủ tiêu chí đến khi IC tiếp nhận | Coi đã page IC là IC đã nhận vai trò |
| **Escalation-induced handoff errors** | Mất owner, trùng thao tác, chậm cập nhật do bàn giao | Quy lỗi cho cá nhân thay vì policy/ownership |
| **Incident duration và tác động khách hàng** | Kết quả vận hành cần nhìn cùng dữ liệu escalation | Cho rằng chuyển cấp càng nhiều càng tốt hoặc càng ít càng tốt |

Ví dụ cách tính:

~~~text
Thời gian nhận đầu việc kỹ thuật =
    Thời điểm SME/đội chuyên môn xác nhận nhận nhiệm vụ
    - Thời điểm yêu cầu chuyển cấp chức năng được phát

Thời gian có quyết định quản lý =
    Thời điểm quyết định có thẩm quyền được ghi nhận
    - Thời điểm yêu cầu quyết định đủ thông tin được gửi
~~~

Các phép đo cần định nghĩa rõ mốc bắt đầu, trạng thái chưa có người nhận, ngoại lệ ngoài giờ và mẫu số. Nên phân tích theo severity, loại trigger, dịch vụ và ca trực. Không dùng các chỉ số để tạo áp lực **ngại gọi người khác** hoặc “xin duyệt cho có” nhằm đẹp dashboard.

### 14.1. Postmortem không đổ lỗi nên hỏi gì?

- Runbook có giúp phân biệt **thiếu chuyên môn** với **thiếu quyền quyết định** không?
- Người trực có tìm được lịch SME và ma trận thẩm quyền hiện hành?
- Request có nói rõ tác động, đầu việc/đề nghị quyết định và hạn xử lý?
- Có khoảng trống khi người được gọi **chưa xác nhận nhận trách nhiệm**?
- Có xung đột giữa quyết định quản lý và ràng buộc an toàn kỹ thuật?
- IC có đủ thông tin để điều phối hai tuyến cùng lúc?
- Có thiếu nhân lực, lịch trực quá tải, quyền truy cập hoặc công cụ không sẵn sàng?
- Diễn tập, dashboard hoặc rule nào có thể phát hiện vấn đề sớm hơn?

Đầu ra là thay đổi cụ thể: bổ sung routing/decision matrix, phân quyền, cải tiến runbook và mẫu yêu cầu, giảm nhiễu, cải thiện lịch trực, thử fallback và xác nhận trách nhiệm sau chuyển cấp.

## 15. Bài tập phân loại và giải thích

**Bối cảnh giả định:** Checkout API production có primary Lan, backup Minh. API phụ thuộc Data Platform, một nhà cung cấp thanh toán và nhóm Security. IC pool, duty manager và đầu mối nghiệp vụ được xác định trước.

| Tình huống | Yêu cầu |
| --- | --- |
| **A.** Lan ACK nhưng query database bị timeout, không hiểu trạng thái replica | Loại chuyển cấp nào? Ai nhận nhiệm vụ gì? |
| **B.** Có phương án failover đã được kỹ thuật kiểm chứng, nhưng chi phí vượt hạn mức của IC | Gọi ai quyết định? Ai thực thi? |
| **C.** Lan không ACK trong ngưỡng; Minh được page | Đây có phải chuyển cấp quản lý không? |
| **D.** Sev2 tăng thành Sev1, ảnh hưởng toàn bộ khách hàng; kỹ thuật đã nhận việc | Có cần kích hoạt IC và thông báo theo policy ngay không? |
| **E.** Hai incident cùng cần một chuyên gia duy nhất, IC không có quyền điều chuyển thêm nhân sự | Functional, management hay cả hai? |
| **F.** Người quản lý trực tiếp biết rất rõ hệ thống queue, được gọi phân tích lỗi leader election | Chức danh quản lý có biến cuộc gọi thành management escalation không? |
| **G.** Manager đồng ý đổi cấu hình nhưng kỹ sư chưa được cấp quyền production | Có được dùng tài khoản đồng nghiệp để chạy thao tác không? |
| **H.** SME trả lời “đã thấy tin nhắn” nhưng chưa xác nhận nhiệm vụ; tác động tiếp tục tăng | Chuyển cấp chức năng hoàn thành chưa? |
| **I.** Payment API đã khôi phục tỷ lệ thành công nhưng còn giao dịch nghi trùng | Ai quyết định đóng incident, cần các bước kiểm tra nào? |

### 15.1. Gợi ý đáp án

**A:** **Functional escalation** tới Data Platform on-call để đánh giá replica, nguyên nhân timeout, giải pháp giảm thiểu. Lan giữ theo dõi Checkout API, SME nhận đầu việc cụ thể có ACK.

**B:** **Management/authority escalation** tới người được ủy quyền phê duyệt chi phí/rủi ro. Technical lead cung cấp phương án, điều kiện dừng và rollback; responder có quyền thực thi sau quyết định được ghi nhận.

**C:** Đây là **notification escalation** do no-ACK. Người được gọi có thể nhận vai trò responder kỹ thuật nhưng chưa có lý do tự động gọi quản lý chỉ vì timer hết hạn.

**D:** Có. **Impact escalation/Incident Command** được kích hoạt theo tiêu chí Sev1, không chờ quá hạn ACK hay yêu cầu SME hoàn thành trước. Tuyến truyền thông tuân theo vai trò được giao.

**E:** Có thể cần **cả hai**: thêm kỹ sư kỹ thuật phù hợp và quản lý được ủy quyền điều phối nguồn lực. IC công bố ưu tiên và trách nhiệm từng incident.

**F:** Không. Đó là **functional escalation** vì người được gọi đang đóng vai chuyên gia kỹ thuật; chức danh không quyết định loại chuyển cấp.

**G:** Không. Phải dùng quyền hợp lệ và quy trình phê duyệt/cấp quyền hiện hành. Manager không tự động có thể bỏ qua các kiểm soát bảo mật và trách nhiệm giải trình.

**H:** Chưa. Cần SME **xác nhận nhận đầu việc** và thời điểm cập nhật; nếu không, tiếp tục functional escalation theo tuyến trực của nhóm và thông báo IC.

**I:** Cần kiểm tra hành trình end-to-end, dữ liệu và giao dịch tồn; IC hoặc vai trò được giao xác nhận tiêu chí khôi phục, phân công owner phần còn mở trước khi đóng theo chính sách.

Người học nên giải thích thêm **vì sao không chọn tuyến còn lại** và viết mẫu yêu cầu chuyển cấp tương ứng cho hai tình huống A và B. Đánh giá dựa trên mục tiêu yêu cầu, đối tượng có thẩm quyền/năng lực, bằng chứng và trách nhiệm được xác nhận.

## 16. Checklist sử dụng trong ca trực

### Khi cần kiến thức hoặc quyền kỹ thuật

- [ ] Đã xác minh tác động, triệu chứng, dịch vụ và dependency liên quan.
- [ ] Đã nhận diện giới hạn hiện tại về chuyên môn, công cụ hoặc quyền.
- [ ] Đã tra đúng lịch trực SME/owner, không gắn cứng tên cá nhân.
- [ ] Yêu cầu có dữ kiện, nhiệm vụ cụ thể và điều kiện an toàn.
- [ ] Người được gọi xác nhận đầu việc và mốc cập nhật; nếu chưa, có escalation tiếp.
- [ ] Owner tác động khách hàng và IC vẫn rõ trong incident.

### Khi cần quyết định hoặc nguồn lực

- [ ] Đã xác định quyết định/rủi ro nằm ngoài quyền nào của responder/IC.
- [ ] Đã tìm đúng đầu mối theo **ma trận thẩm quyền**, kể cả tuyến dự phòng.
- [ ] Có phương án, tác động, chi phí/rủi ro, đề xuất và thời hạn cần quyết định.
- [ ] Quyết định được ghi rõ phạm vi, điều kiện, người ra quyết định và người thực thi.
- [ ] Không coi im lặng là phê duyệt; không thực hiện hành động vượt quyền.
- [ ] Communications lead/đầu mối nghiệp vụ được tham gia theo chính sách.

### Điều phối và hậu sự cố

- [ ] Đã tách **notification**, **functional**, **management** và **Incident Command** theo đúng mục đích.
- [ ] Khi nhiều tuyến chạy song song, có IC/đầu mối điều phối trách nhiệm.
- [ ] Không có nhiệm vụ “đã chuyển” nhưng chưa ai nhận hoặc hai người cùng thao tác xung đột.
- [ ] Mọi chuyển cấp có timestamp, trigger, đối tượng, ACK, quyết định và mốc xem lại.
- [ ] Khôi phục được xác nhận bằng SLI, chức năng, dữ liệu và phần tồn; không nhầm với ACK.
- [ ] Sau diễn tập/incident, cập nhật runbook, decision matrix, lịch và quyền; thực hiện postmortem không đổ lỗi khi cần.

## Tổng kết

**Chuyển cấp chức năng** huy động **người có kỹ năng, kiến thức và quyền kỹ thuật** để điều tra hoặc giảm thiểu; **chuyển cấp quản lý** huy động **người có quyền quyết định, phân bổ nguồn lực và chấp nhận đánh đổi theo chính sách**. Cả hai khác với **chuyển cấp no-ACK** nhằm tìm người nhận cảnh báo, và khác với **Incident Command** nhằm thống nhất điều phối.

Một chuyển cấp hiệu quả phải trả lời: **vì sao cần gọi, gọi ai theo vai trò, cần họ làm gì, đã xác nhận nhận nhiệm vụ/quyết định chưa, ai còn giữ trách nhiệm và khi nào đánh giá tiếp**. Kết hợp hai tuyến với phát hiện, phân cấp tác động, truyền thông, giảm thiểu, xác minh khôi phục, runbook và postmortem không đổ lỗi giúp giảm thời gian gián đoạn mà vẫn giữ an toàn và trách nhiệm minh bạch.
