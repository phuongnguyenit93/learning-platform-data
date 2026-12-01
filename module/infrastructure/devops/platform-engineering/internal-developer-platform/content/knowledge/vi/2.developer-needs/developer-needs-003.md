# Phân tích thời gian chờ, bước bàn giao và điểm gây lỗi trong quy trình hiện tại

## 1. Nhìn quy trình từ kết quả mà nhà phát triển cần đạt

Một **Internal Developer Platform (IDP)** được thiết kế như sản phẩm nội bộ: lập trình viên có thể khám phá dịch vụ qua service catalog, khởi tạo bằng template, cấp tài nguyên qua self-service API và triển khai qua những lộ trình chuẩn (*golden paths*), trong khi các chính sách bảo vệ và trách nhiệm vận hành vẫn được thực thi. Trước khi thiết kế trải nghiệm mới, đội platform phải hiểu **quy trình hiện tại** đang tiêu tốn thời gian ở đâu, chuyển trách nhiệm qua những ai và vì sao người dùng phải làm lại công việc.

Ví dụ, một developer cần thêm cơ sở dữ liệu cho dịch vụ. Họ có thể điền form trong 10 phút nhưng chờ hai ngày để được xét quyền, chờ thêm một lượt cấp phát và sau đó phát hiện hướng dẫn kết nối đã lỗi thời. Nếu chỉ đo “thời gian tạo database” ở hệ thống hạ tầng, đội platform có thể kết luận sai rằng quy trình đã nhanh. Công việc của người dùng chỉ kết thúc khi **có thể sử dụng tài nguyên đúng quyền, đúng chính sách và kiểm chứng được kết nối**.

Bài này tập trung vào ba dạng ma sát thường gặp trong giai đoạn khám phá nhu cầu người dùng của IDP:

1. **Thời gian chờ:** thời gian công việc không tiến triển vì hàng đợi, quyền, phê duyệt, phụ thuộc hoặc thiếu thông tin.
2. **Bước bàn giao:** thời điểm một người, nhóm hoặc hệ thống chuyển trách nhiệm cho bên khác, dễ phát sinh thiếu ngữ cảnh và chờ đợi.
3. **Điểm gây lỗi:** bước tạo ra lỗi kỹ thuật, lỗi quy trình hoặc lỗi thông tin khiến tác vụ thất bại, phải thử lại hay đi đường vòng.

Mục tiêu là xây được **bản đồ hiện trạng có bằng chứng**, có số liệu về thời gian và nguyên nhân, để sau này ưu tiên năng lực IDP theo kết quả thực tế. Đây là công việc phân tích sản phẩm và vận hành, không mặc định rằng mọi vấn đề đều phải giải bằng portal hoặc tự động hóa.

## 2. Xác định đúng công việc, điểm bắt đầu và điểm kết thúc

Đơn vị phân tích phải là **một trường hợp công việc đầu cuối** (*work item/case*), chẳng hạn “tạo API mới lên môi trường thử nghiệm”, “thêm database vào dịch vụ đã có” hoặc “triển khai bản sửa lỗi lên production”. Mỗi trường hợp cần một định danh tương quan xuyên qua ticket, repository, pipeline và API cấp phát.

### 2.1. Dùng Jobs-to-be-Done để khoanh phạm vi

Một cách mô tả:

> Khi dịch vụ cần lưu trữ dữ liệu, tôi muốn có cơ sở dữ liệu được cấp quyền, kết nối và giám sát đúng chuẩn để triển khai chức năng mới mà không phải phối hợp thủ công qua nhiều nhóm.

Từ đó xác định:

| Thành phần | Ví dụ phân tích công việc cấp database |
| --- | --- |
| Người khởi tạo | Developer chịu trách nhiệm dịch vụ |
| Sự kiện bắt đầu | Người dùng có nhu cầu và bắt đầu quy trình yêu cầu tài nguyên |
| Kết thúc thành công | Kết nối thành công với tài nguyên đúng chính sách, có owner, hướng dẫn và tín hiệu vận hành cần thiết |
| Kết thúc không thành công | Yêu cầu bị từ chối, hủy hoặc hết hạn, với lý do xác định được |
| Phạm vi kênh | Ticket, chat hỗ trợ, portal, API, pipeline, kho cấu hình và thao tác thủ công |
| Nhóm liên quan | Developer, tech lead, platform engineer, security và người vận hành tài nguyên |
| Trường hợp loại trừ | Yêu cầu trùng, test load không hợp lệ, công việc bị hủy trước khi gửi, nếu đã thống nhất cách xử lý thống kê |

**Không thay đổi điểm kết thúc để số liệu đẹp hơn.** Nếu developer phải tự kết nối tài nguyên hoặc tự sửa quyền sau khi API báo “provisioned”, đo đến lúc tài nguyên được cấp phát sẽ bỏ sót phần việc còn lại. Có thể tách thêm các mốc phụ như `resource_ready` và `connection_verified` để biết hệ thống hoàn tất trước người dùng bao lâu.

### 2.2. Phân tách các loại thời gian

Để tránh nhầm lẫn, dùng các khái niệm sau:

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Lead time của công việc** | Thời gian trôi qua từ lúc bắt đầu đến trạng thái kết thúc đã xác định | 08:00 đến 15:45 cùng ngày = 7 giờ 45 phút |
| **Thời gian xử lý chủ động** (*touch/active time*) | Khoảng công việc được con người hoặc hệ thống thực sự xử lý | Điền yêu cầu, xét duyệt, provision, kiểm thử |
| **Thời gian chờ** (*waiting/queue time*) | Khoảng không có bước xử lý hữu ích vì công việc đợi điều kiện hoặc nguồn lực | Đợi duyệt, đợi worker, đợi nhóm sở hữu trả lời |
| **Thời gian bàn giao** (*handoff latency*) | Từ lúc bên giao chuyển yêu cầu có thể xử lý đến khi bên nhận bắt đầu thực hiện | Ticket được giao 09:00, người xử lý bắt đầu 11:00 |
| **Thời gian làm lại** (*rework time*) | Phần thời gian hoạt động phát sinh để sửa hoặc thực hiện lại kết quả đáng lẽ hoàn thành lần đầu | Sửa lại manifest vì template dùng cấu hình cũ |
| **Cycle time tại một bước** | Thời gian đi qua riêng bước đó theo ranh giới đã thống nhất, có thể gồm xử lý và chờ | Từ lúc yêu cầu vào hàng đợi cấp phát đến khi có kết quả |

Với một quy trình **tuần tự, các trạng thái không chồng lấn và đã phân loại đủ**, ta có:

\[
T_{\text{lead}} = T_{\text{active}} + T_{\text{wait}}
\]

Nếu nhiều bước chạy song song, một người đợi trong khi hệ thống khác đang xử lý hoặc dữ liệu chỉ ghi nhận một phần, **không được cộng đơn giản thời lượng tất cả công việc con**: tổng có thể lớn hơn thời gian lịch thực tế. Khi đó cần tính lead time theo mốc đầu/cuối và phân tích từng nhánh hoặc *critical path* riêng. Cũng phải phân biệt **giờ lịch** và **giờ làm việc**: chờ qua đêm có thể là thời gian thực người dùng bị chặn nhưng không phải thời gian tác nghiệp của nhân viên hỗ trợ.

## 3. Vẽ bản đồ hiện trạng trước khi gắn nguyên nhân

Đừng bắt đầu bằng danh sách “chúng ta nên tự động hóa X”. Hãy quan sát hai đến ba trường hợp gần đây cho mỗi loại đường đi, bao gồm cả trường hợp thành công, lỗi và ngoại lệ; tiếp tục lấy mẫu cho tới khi thấy rõ biến thể chính. Chọn mẫu phù hợp với mức đa dạng của workload, đội và chính sách, không suy rộng từ một đội có kinh nghiệm đặc biệt.

### 3.1. Những thông tin tối thiểu cho mỗi bước

Ghi **ai làm, làm gì, tại đâu, đầu vào là gì, bắt đầu/kết thúc lúc nào, điều kiện bàn giao là gì và bằng chứng ra sao**. Nên phân biệt quy trình chính thức (*documented*) với quy trình thực sự (*observed*). Chẳng hạn sơ đồ kiến trúc bảo rằng người dùng xin cấp môi trường qua API, nhưng thực tế nhiều trường hợp vẫn nhắn trực tiếp cho người trực.

| Trường của bước | Ví dụ |
| --- | --- |
| Hoạt động | Xét duyệt quyền sử dụng database thử nghiệm |
| Owner lúc bước bắt đầu | Security hoặc nhóm sở hữu tài nguyên theo chính sách |
| Kênh/hệ thống | Ticket, IAM, chat, hệ thống phê duyệt |
| Đầu vào cần có | ID dịch vụ, môi trường, danh tính workload, nhóm owner, yêu cầu quyền |
| Điều kiện đầu ra | Quyết định phê duyệt/từ chối có lý do và dấu vết |
| Tác động khi lỗi | Ticket bị trả lại; developer không thể bắt đầu tích hợp |

### 3.2. Sơ đồ swimlane của một luồng thường gặp

Sơ đồ sau minh họa trạng thái **trước khi có self-service hoàn chỉnh**. Những chỗ `Chờ` và vòng lặp `Sửa yêu cầu` phải được đo bằng mốc thời gian thực tế.

```mermaid
flowchart TD
    subgraph DEV[Developer]
      A[Nảy sinh nhu cầu tài nguyên] --> B[Tìm hướng dẫn và gửi yêu cầu]
      J[Nhận thông tin tài nguyên] --> K[Kiểm thử kết nối và cấu hình ứng dụng]
    end
    subgraph APPROVER[Nhóm xét quyền]
      C[Hàng đợi xét duyệt] --> D{Yêu cầu đủ thông tin?}
      D -->|Có| E[Xét quyền và điều kiện chính sách]
      D -->|Thiếu| F[Yêu cầu bổ sung]
    end
    subgraph PLATFORM[Nhóm platform / Hệ thống hạ tầng]
      G[Hàng đợi cấp phát] --> H[Provision tài nguyên]
      H --> I[Kiểm tra và ghi metadata]
    end
    B --> C
    F --> B
    E -->|Chấp thuận| G
    E -->|Không chấp thuận| R[Kết thúc với lý do từ chối]
    I --> J
    K --> L{Dùng được đúng mục đích?}
    L -->|Có| M[Hoàn tất công việc]
    L -->|Chưa| N[Điều tra lỗi, cập nhật và thử lại]
    N --> K
```

Sơ đồ giúp đặt câu hỏi: “Ai nhận yêu cầu sau B?”, “Tại sao C phải đợi?”, “F quay lại bao nhiêu lần?”, “K lỗi vì cấp phát, quyền kết nối hay tài liệu?”. Không kết luận nguyên nhân chỉ vì một mũi tên trông dài; phải đối chiếu dữ liệu.

### 3.3. Kết hợp nhiều nguồn quan sát

- **Phỏng vấn theo sự kiện:** yêu cầu người dùng thuật lại hoặc trình diễn *lần gần nhất* họ thực hiện công việc, bao gồm các bước phải hỏi người khác.
- **Ticket/change record:** xem thời điểm tạo, gán, đổi trạng thái, trả lại, bắt đầu xử lý và đóng.
- **CI/CD, Git, API và audit log:** xem thực tế lệnh chạy, bước thất bại, lần retry, người/nhóm phê duyệt.
- **Telemetry và event trace:** thu thời điểm request vào hàng đợi, bắt đầu worker, cấp phát xong, xác minh thành công.
- **Quan sát người mới:** làm rõ tri thức ngầm không hiện trên sơ đồ của người có kinh nghiệm.

Các công cụ có thể dùng timestamp, múi giờ, định danh và quy ước trạng thái khác nhau. Trước khi tính toán, chuẩn hóa mốc thời gian (ưu tiên UTC trong log), xác định thứ tự sự kiện và cách liên kết dữ liệu. Không giả định thời điểm đóng ticket luôn bằng thời điểm developer sử dụng thành công.

## 4. Phân tích thời gian chờ bằng một timeline cụ thể

Giả sử một trường hợp cấp database thử nghiệm đi qua các mốc **minh họa**, đều trong cùng một ngày và không có bước song song:

| Khoảng thời gian | Phân loại | Hoạt động/trạng thái | Phút |
| --- | --- | --- | ---: |
| 08:00–08:15 | Xử lý | Developer chuẩn bị và gửi yêu cầu đủ thông tin | 15 |
| 08:15–10:15 | Chờ | Trong hàng đợi xét duyệt | 120 |
| 10:15–10:35 | Xử lý | Người có quyền xét duyệt kiểm tra và chấp thuận | 20 |
| 10:35–13:05 | Chờ | Yêu cầu được chấp thuận nhưng đợi khả năng cấp phát | 150 |
| 13:05–13:50 | Xử lý | Hệ thống/nhóm platform cấp phát, kiểm tra kết quả | 45 |
| 13:50–14:50 | Chờ | Đợi cấu hình danh tính workload được đồng bộ | 60 |
| 14:50–15:30 | Xử lý | Developer tích hợp, thử kết nối và xác minh quyền | 40 |
| 15:30–15:45 | Xử lý | Xác nhận tiêu chí hoàn tất, cập nhật trạng thái | 15 |

Kết quả tính trực tiếp từ các mốc trên:

- **Lead time:** 08:00 đến 15:45 = **465 phút (7 giờ 45 phút)**.
- **Xử lý chủ động:** 15 + 20 + 45 + 40 + 15 = **135 phút (2 giờ 15 phút)**.
- **Thời gian chờ:** 120 + 150 + 60 = **330 phút (5 giờ 30 phút)**.
- **Tỷ trọng chờ:** 330 / 465 ≈ **71%** của lead time.
- **Đoạn chờ lớn nhất:** hàng đợi cấp phát, **150 phút**; chưa đủ bằng chứng để nói nguồn gốc là thiếu máy chủ, quota hay lịch trực.

Điều đáng chú ý: nếu tự động hóa khâu developer điền yêu cầu từ 15 phút xuống còn 5 phút, trong ví dụ này lead time chỉ giảm tối đa 10 phút nếu mọi điều kiện khác giữ nguyên. Trong khi đó, điều tra nguyên nhân của 150 phút chờ cấp phát và 120 phút chờ duyệt có thể mở ra cơ hội lớn hơn. Đây chỉ là phép tính minh họa cho **một trường hợp**, không phải dự báo hiệu quả trên toàn bộ tổ chức.

### 4.1. Cần phân biệt loại chờ

| Loại chờ | Dấu hiệu | Câu hỏi cần điều tra |
| --- | --- | --- |
| Chờ người duyệt | Không có người nhận hoặc backlog phê duyệt lớn | Phê duyệt có cần thiết cho loại yêu cầu này? Người nhận có biết đang chờ không? |
| Chờ năng lực xử lý | Worker, quota, môi trường hoặc lịch trực không sẵn sàng | Đó là thiếu capacity hay cách lập lịch thiếu hiệu quả? |
| Chờ thông tin | Yêu cầu bị trả về vì thiếu metadata, quyền hoặc tiêu chí | Form/template có chỉ dẫn đầy đủ từ đầu không? |
| Chờ hệ thống phụ thuộc | IAM, network, registry, CI/CD chưa hoàn tất | Có đo được trạng thái và timeout của phụ thuộc không? |
| Chờ phối hợp | Đội A đã xong nhưng đội B chưa nhận việc | Có owner/điểm bàn giao rõ ràng không? |
| Chờ có chủ ý | Cửa sổ thay đổi, điều kiện an toàn, giới hạn phát hành | Có thể lên lịch trước hoặc thông báo thời điểm dự kiến không? |

Không phải mọi thời gian chờ đều “lãng phí”. Chờ kiểm tra an toàn, xác minh chính sách hay cửa sổ phát hành có thể là kiểm soát cần thiết. Phân tích nhằm biết **chờ vì nguyên tắc hợp lệ hay vì cách thực thi kém**, rồi tìm phương án giảm ma sát mà không bỏ điều kiện bảo vệ.

## 5. Định vị các bước bàn giao và đo mất mát thông tin

Một **handoff** xảy ra khi trách nhiệm tiến hành công việc chuyển qua người, đội, công cụ hoặc hệ thống khác. Bàn giao không chỉ là “đã gửi ticket”: bên nhận phải biết mình đang sở hữu nhiệm vụ gì, có đủ thông tin để bắt đầu và có cách trả lời kết quả.

### 5.1. Ghi ranh giới trước và sau mỗi bàn giao

Ví dụ bàn giao từ developer sang nhóm platform khi cấp database:

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| Bên giao / bên nhận | Ai gửi yêu cầu? Ai nhận trách nhiệm tiếp theo? |
| Dữ liệu đầu vào | Có service ID, owner, môi trường, loại workload, quota và quyền cần cấp không? |
| Điều kiện chấp nhận | Yêu cầu nào đủ chuẩn để vào hàng đợi, yêu cầu nào phải trả lại? |
| Trạng thái và mốc thời gian | Lúc gửi, nhận, xác nhận, bắt đầu xử lý và hoàn tất có được ghi riêng không? |
| Phản hồi | Người yêu cầu có thấy lỗi, lý do từ chối và bước tiếp theo không? |
| Kênh leo thang | Khi quá thời gian mục tiêu hoặc lỗi không rõ, ai được gọi hỗ trợ? |

**Từ lúc được giao đến lúc bắt đầu xử lý** là *handoff latency*; **từ lúc gửi đến lúc được xác nhận đã nhận** là *acknowledgment latency*. Hai khoảng không đồng nhất. Một bot trả lời “đã nhận yêu cầu” ngay không có nghĩa công việc đã bắt đầu.

### 5.2. Các kiểu bàn giao rủi ro cao

- **Bàn giao thiếu hợp đồng:** người gửi không biết phải cung cấp thông tin nào, dẫn đến trả về nhiều vòng.
- **Bàn giao qua kênh không thể truy vết:** yêu cầu đi qua tin nhắn riêng, người khác khó tiếp quản khi người xử lý vắng mặt.
- **Bàn giao không rõ owner:** hai nhóm cùng nghĩ nhóm kia đang chịu trách nhiệm; tác vụ đứng yên.
- **Bàn giao tách bối cảnh:** ticket có mã tài nguyên nhưng thiếu service ID hoặc log lỗi; bên nhận phải hỏi lại.
- **Bàn giao với trạng thái sai lệch:** API báo hoàn tất khi kết nối ứng dụng hoặc quyền vẫn chưa dùng được.
- **Bàn giao có thay đổi chính sách:** yêu cầu đã được duyệt theo phiên bản policy cũ và cần xác định có phải xét lại không.

Không cần đặt mục tiêu “không có handoff” bằng mọi giá. Một số bước buộc phải chuyển quyền sở hữu. Mục tiêu tốt hơn là **giảm bàn giao không cần thiết và làm các bàn giao còn lại có hợp đồng, trạng thái và người chịu trách nhiệm rõ ràng**.

### 5.3. Đo handoff bằng dữ liệu

Các chỉ số hữu ích gồm:

| Chỉ số | Cách tính/góc nhìn |
| --- | --- |
| Số lần bàn giao mỗi case | Số chuyển đổi chủ sở hữu hoặc nhóm chịu trách nhiệm trên mỗi tác vụ |
| Thời gian chờ nhận việc | `started_at - assigned_at`, khi hai timestamp hợp lệ |
| Tỷ lệ bàn giao bị trả về | Số lần gửi lại vì thiếu/sai thông tin chia cho tổng lần bàn giao tương ứng |
| Số lần chuyển nhóm không xử lý | Đếm các lần đổi owner mà không có hành động giải quyết giữa hai lần |
| Tỷ lệ không xác định owner | Phần yêu cầu bị treo không có người/nhóm phụ trách hợp lệ |
| Thời gian xử lý ngoại lệ | Từ lúc nhận diện ngoại lệ đến khi có quyết định và hành động tiếp theo |

Khi diễn giải, phải so sánh trong **nhóm tác vụ tương đương**. Một yêu cầu production có bước duyệt chính sách bắt buộc không thể so trực tiếp với yêu cầu database thử nghiệm nhỏ.

## 6. Phân loại điểm gây lỗi, làm lại và đường vòng

Điểm gây lỗi không chỉ là exception trong log. Với người dùng IDP, “không tìm được mẫu đúng”, “không biết service thuộc đội nào”, “đã provision nhưng không kết nối được” và “pipeline chạy lại ba lần” đều là dạng thất bại của công việc.

### 6.1. Taxonomy lỗi theo nguyên nhân có thể kiểm chứng

| Nhóm lỗi | Ví dụ | Bằng chứng cần lấy |
| --- | --- | --- |
| **Khám phá và tài liệu** | Không tìm thấy template, tài liệu mô tả quy trình cũ | Tìm kiếm trong catalog, đường dẫn tài liệu, quan sát thao tác |
| **Đầu vào và hợp đồng** | Service thiếu owner, tên môi trường sai, không rõ quota | Lỗi validation, số lượt ticket trả lại, schema thực tế |
| **Danh tính và quyền** | Workload không được phép đọc secret/ghi tài nguyên | Quyết định IAM/policy, audit sự kiện từ chối, thời điểm đồng bộ |
| **Hạ tầng/phụ thuộc** | Worker kẹt hàng đợi, registry hoặc network lỗi, tài nguyên thiếu quota | Log lỗi với correlation ID, metrics hàng đợi, trạng thái phụ thuộc |
| **Tự động hóa và template** | Script không idempotent, pipeline thay đổi không tương thích | Pipeline run, phiên bản template, khác biệt cấu hình |
| **Bàn giao và hỗ trợ** | Chuyển nhầm nhóm, không biết ai xử lý, ticket đóng sớm | Lịch sử gán việc, trao đổi, mốc nhận và đóng |
| **Quan sát và xác minh** | Resource báo sẵn sàng nhưng app chưa kết nối; không có log | Health check, log ứng dụng, truy vết hoàn tất tác vụ |
| **Quy trình/ngoại lệ** | Yêu cầu hợp lệ nhưng nằm ngoài golden path, không có đường xử lý | Lý do ngoại lệ, thời gian quyết định, kết quả thực hiện |

Đặt mã lỗi nhất quán, ví dụ `INVALID_REQUEST`, `POLICY_DENIED`, `CAPACITY_UNAVAILABLE`, `DEPENDENCY_TIMEOUT`, `TEMPLATE_MISMATCH`, `OWNER_UNKNOWN`, `VERIFICATION_FAILED`. Một lỗi có thể có **triệu chứng** và **nguyên nhân gốc** khác nhau; không nên gán nguyên nhân gốc chỉ dựa trên mã lỗi ở bề mặt.

### 6.2. Phân biệt fail, retry, rework và abandonment

Một case có thể chạy lại bước cấp phát do timeout nhưng vẫn kết thúc thành công. Vì vậy cần định nghĩa:

- **Failure event:** một lần thực thi không đạt kết quả yêu cầu.
- **Retry:** thực hiện lại cùng bước sau một lỗi hoặc trạng thái chưa chắc chắn.
- **Rework:** làm lại để sửa đầu ra lỗi hoặc thiếu; có thể phát sinh nhiều bước mới.
- **Reopen:** yêu cầu đã đánh dấu hoàn tất nhưng phải mở lại vì chưa giải quyết thực sự.
- **Abandonment:** người dùng bỏ dở trước khi đạt kết quả, có thể chuyển sang cách làm ngoài hệ thống.
- **First-pass success:** case đạt kết quả đầu cuối trong lần đi qua quy trình chuẩn mà không cần sửa/retry theo định nghĩa đã thống nhất.

Đừng tính mỗi lần retry thành một “yêu cầu mới”, vì như vậy cả mẫu số và kết luận tỷ lệ thành công đều sai. Cần lưu `case_id` cho công việc và `attempt_id` cho từng lần thực thi.

### 6.3. Điều tra nguyên nhân gốc mà không đổ lỗi cá nhân

Ví dụ quan sát: “40% ticket cấp database bị trả lại vì thiếu thông tin owner”. Đây là **giả định minh họa**, cần thay bằng số liệu thực. Có thể hỏi liên tiếp:

1. Vì sao ticket bị trả lại? Thiếu owner hợp lệ.
2. Vì sao developer không ghi owner? Form không buộc chọn service đã đăng ký.
3. Vì sao form không dùng service ID? Ticket và service catalog chưa có tích hợp.
4. Vì sao tích hợp chưa có? Chưa có owner dữ liệu catalog và hợp đồng API ổn định.
5. Hệ quả cần khắc phục ở đâu? Đồng bộ danh tính service và validation đầu vào, rồi kiểm chứng có giảm trả lại không.

Chuỗi *5 Whys* này chỉ là hướng điều tra; phải kiểm chứng bằng dữ liệu và trao đổi với người duy trì hệ thống. Có thể có nhiều nguyên nhân cùng góp phần: tài liệu khó tìm, dữ liệu catalog cũ, schema sai hoặc quyền hạn chưa rõ. Nên biểu diễn thành cây nguyên nhân nếu vấn đề phức tạp, và ưu tiên những nguyên nhân có thể tác động được.

## 7. Thiết kế dữ liệu sự kiện để dựng lại quy trình

Đo đáng tin đòi hỏi **liên kết được sự kiện của cùng một công việc**, kể cả khi nó chạy qua nhiều công cụ. Một mô hình event tối thiểu gồm:

| Trường | Mục đích |
| --- | --- |
| `case_id` | Định danh ổn định của công việc đầu cuối |
| `event_id` | Chống ghi trùng khi ingest sự kiện |
| `occurred_at` | Thời điểm sự kiện thực sự xảy ra, kèm múi giờ |
| `event_type` | Ví dụ `requested`, `assigned`, `started`, `waiting`, `rejected`, `retried`, `verified`, `completed` |
| `stage` | Bước hiện tại: `approval`, `provision`, `connection_check`... |
| `owner_group` | Nhóm chịu trách nhiệm tại thời điểm đó |
| `state` | Trạng thái xử lý hiện hành, ví dụ `active`, `waiting`, `finished` |
| `reason_code` | Lý do đợi/lỗi/từ chối được chuẩn hóa |
| `attempt_id` | Phân biệt lần thực thi và lần thử lại |
| `service_id`, `environment` | Phân nhóm theo workload và môi trường |
| `correlation_id`, `source_system` | Liên kết ticket, pipeline, API và audit log |

Ví dụ một sự kiện **minh họa**:

```json
{
  "event_id": "evt-5c81",
  "case_id": "case-1042",
  "occurred_at": "2026-11-10T03:35:00Z",
  "event_type": "waiting",
  "stage": "provision",
  "state": "waiting",
  "owner_group": "platform-operations",
  "reason_code": "CAPACITY_QUEUE",
  "attempt_id": "attempt-1",
  "service_id": "payments-api",
  "environment": "staging",
  "correlation_id": "trace-7f2a",
  "source_system": "provisioning-api"
}
```

`case_id` và `correlation_id` phục vụ các mục đích khác nhau: một case có thể tạo nhiều API call/pipeline trace. Nếu chỉ dùng trace ID riêng cho từng request HTTP thì không thể tự dựng lại toàn bộ hành trình người dùng. Khi có nhiều sự kiện cùng thời điểm, cần thêm thứ tự đơn điệu hoặc quy tắc ưu tiên để tái lập timeline ổn định.

### 7.1. Trạng thái phải có ngữ nghĩa rõ

Không gộp mọi trạng thái chưa xong thành `pending`. Nên tách:

- `queued`: yêu cầu hợp lệ đã vào hàng đợi nhưng chưa có worker/người xử lý.
- `blocked`: đang thiếu đầu vào hoặc phụ thuộc cần bên khác giải quyết.
- `active`: đang có thao tác xử lý theo định nghĩa của từng hệ thống.
- `awaiting_approval`: đang chờ quyết định kiểm soát.
- `verifying`: kết quả sơ bộ có nhưng chưa xác minh đầu cuối.
- `completed`, `rejected`, `cancelled`: trạng thái kết thúc, với tiêu chí khác nhau.

Mọi trạng thái có timestamp bắt đầu, và phải có sự kiện kết thúc hoặc quy tắc xử lý **khoảng đang mở** tại thời điểm báo cáo. Với công việc song song, có thể lưu trạng thái theo **nhánh** và tính thời gian theo đường găng, thay vì ép toàn bộ thành một chuỗi đơn giản.

### 7.2. Ví dụ phân tích từ bản ghi chuyển trạng thái

Giả sử bảng `workflow_state_transitions` chứa **mỗi dòng là một lần bắt đầu trạng thái mới** với `case_id`, `stage`, `state`, `occurred_at`, `sequence_no`; trong mỗi case chỉ có một trạng thái hiệu lực tại một thời điểm. Truy vấn PostgreSQL sau cộng thời gian giữa hai lần chuyển:

```sql
WITH intervals AS (
    SELECT
        case_id,
        stage,
        state,
        occurred_at AS interval_start,
        LEAD(occurred_at) OVER (
            PARTITION BY case_id
            ORDER BY occurred_at, sequence_no
        ) AS interval_end
    FROM workflow_state_transitions
)
SELECT
    stage,
    state,
    COUNT(DISTINCT case_id) AS case_count,
    ROUND(
        SUM(EXTRACT(EPOCH FROM interval_end - interval_start)) / 60.0,
        1
    ) AS total_minutes
FROM intervals
WHERE interval_end IS NOT NULL
  AND interval_end >= interval_start
GROUP BY stage, state
ORDER BY stage, state;
```

Truy vấn này **không** tự giải quyết các case đang mở, event đến muộn, giao dịch song song, timestamp thiếu, lần retry không có trạng thái mới hoặc khoảng không có log. Các vấn đề đó phải xử lý trong pipeline dữ liệu hoặc quy tắc phân tích trước khi dùng kết quả cho quyết định. Tập trung kiểm tra tính đúng đắn của event log thay vì coi tổng phút là sự thật tuyệt đối.

### 7.3. Quyền riêng tư và ranh giới quan sát

Ghi định danh nhóm và tài nguyên cần thiết cho đo lường; hạn chế dữ liệu cá nhân, nội dung mã nguồn, secrets và thông tin truy cập. Log không chứa token, mật khẩu, chuỗi kết nối có thông tin nhạy cảm hoặc payload người dùng. Chỉ nhóm có quyền mới xem được sự kiện theo case; báo cáo cho quản lý nên ưu tiên dữ liệu tổng hợp và tránh biến đo lường ma sát thành xếp hạng cá nhân.

## 8. Chỉ số cốt lõi và cách đọc đúng

Để tìm nghẽn, cần nhìn một **tập chỉ số** theo từng loại công việc và nhóm người dùng:

| Chỉ số | Cách định nghĩa | Dùng để trả lời |
| --- | --- | --- |
| Lead time đầu cuối | `completed_at - started_at` với case hoàn tất theo định nghĩa | Mất bao lâu để đạt kết quả người dùng? |
| P50/P90 lead time | Trung vị và phân vị 90 của lead time trên cùng cohort | Người dùng điển hình và nhóm chịu chờ lâu trải nghiệm thế nào? |
| Tổng waiting time / tỷ trọng chờ | Tổng các khoảng trạng thái chờ; `wait / lead` khi phân hoạch hợp lệ | Thời gian bị mất phần lớn ở bước nào? |
| Handoff latency | Thời gian từ giao việc đến khi bên nhận bắt đầu | Bàn giao nào tạo hàng đợi? |
| Số handoff/case | Đếm chuyển nhóm chịu trách nhiệm | Quy trình phụ thuộc bao nhiêu ranh giới? |
| Tỷ lệ completion | Case thành công / tổng case bắt đầu hợp lệ theo cùng cửa sổ quan sát | Có bao nhiêu công việc thật sự xong? |
| Tỷ lệ first-pass success | Case thành công không rework/retry theo định nghĩa / case đủ điều kiện | Bước nào thường phải làm lại? |
| Retry/reopen rate | Case có retry/mở lại / case liên quan | Lỗi có bị che bởi trạng thái hoàn tất sớm? |
| Thời gian từ lỗi đến phục hồi | Khi lỗi được phát hiện đến lúc công việc tiếp tục/kết thúc | Đội có khắc phục trở ngại hiệu quả không? |
| Ticket hỗ trợ trên mỗi tác vụ | Ticket liên quan / case đầu cuối | Self-service thực sự có giảm nhu cầu trợ giúp không? |

### 8.1. Tránh các lỗi thống kê phổ biến

**Trung bình che giấu đuôi dài.** Nhiều yêu cầu hoàn tất trong 15 phút nhưng một số yêu cầu mất nhiều ngày. Báo cáo thêm P50, P90, tỷ lệ quá ngưỡng và biểu đồ phân phối. Tính phân vị trên **mỗi case** trước khi tổng hợp; không cộng P90 của từng bước để suy ra P90 của toàn hành trình.

**Cohort phải tương đồng.** So sánh công việc staging với staging, loại workload tương tự và chính sách tương đương. Nếu tuần này có nhiều đợt di chuyển dữ liệu phức tạp hơn, lead time tổng thể có thể tăng dù từng loại quy trình đã cải thiện.

**Cẩn thận với công việc chưa xong.** Chỉ lấy case đã hoàn tất khiến mẫu có thiên lệch về các tác vụ nhanh. Cần báo cáo riêng tuổi của backlog, số case còn mở, thời gian bị chặn và phương pháp xử lý case bị kiểm duyệt (*censored*). Với tập so sánh trước/sau, định nghĩa cửa sổ quan sát và tiêu chí kết thúc nhất quán.

**Đừng khuyến khích đóng ticket sớm.** Nếu đội được thưởng theo thời gian đóng ticket, hệ thống có thể ghi “completed” trong khi developer chưa thử được kết nối. Đo thêm kết quả xác minh của người dùng và tỷ lệ reopen.

### 8.2. Hàng đợi, throughput và giới hạn năng lực

Trong hệ thống tương đối ổn định, **Little’s Law** cho thấy quan hệ xấp xỉ:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang nằm trong hệ thống, `λ` là tốc độ hoàn thành trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống, với cùng ranh giới đo và các giả định ổn định tương ứng. Nếu lượng việc vào đều nhưng backlog tồn tăng, cần kiểm tra năng lực xử lý, cơ chế ưu tiên và các bước chờ; không thể chỉ tăng số đầu mối nhận ticket mà khẳng định throughput sẽ tốt hơn.

Lưu ý quan hệ này không tìm được nguyên nhân gốc, không áp dụng trực tiếp cho mẫu quá ngắn hoặc hệ thống thay đổi mạnh, và không thay thế phân tích biến thiên cùng điều kiện an toàn của từng tác vụ.

## 9. Tìm nút thắt từ dữ liệu, không chỉ từ sơ đồ

Một **bottleneck** là bước hoặc tài nguyên giới hạn dòng công việc trong phạm vi đang xét. Nó có thể là năng lực xử lý, chính sách duyệt, chất lượng thông tin hoặc phụ thuộc kỹ thuật. Đừng mặc định bước mất nhiều thời gian nhất luôn là nút thắt gây ảnh hưởng tổng thể, vì có các nhánh chạy song song và công việc khác nhau có thể chịu các đường găng khác nhau.

### 9.1. Quy trình phân tích có thể lặp lại

1. **Chọn cohort:** ví dụ “yêu cầu database staging qua cả portal và ticket trong bốn tuần gần đây”.
2. **Dựng timeline từng case:** ghép sự kiện, xác định lỗi thiếu dữ liệu và loại bỏ bản ghi trùng.
3. **Phân đoạn:** tách theo loại yêu cầu, nhóm người dùng, môi trường, độ phức tạp và trường hợp ngoại lệ.
4. **Tổng hợp:** tính lead time P50/P90, thời gian chờ theo bước, số handoff, retry và tỷ lệ bỏ dở.
5. **Đối chiếu bằng quan sát:** đọc các case đuôi dài, phỏng vấn người làm và người nhận bàn giao để tìm vì sao.
6. **Xác định giả thuyết:** nêu cơ chế gây nghẽn có thể kiểm chứng; tránh phát biểu “do đội A chậm” khi chưa có dữ liệu.
7. **Chọn một thay đổi nhỏ:** cải tiến hướng dẫn, hợp đồng dữ liệu, hàng đợi, tự động hóa hoặc hiển thị trạng thái; đo lại toàn bộ kết quả và các guardrail.

### 9.2. Mẫu ghi nhận cơ hội cải tiến

| Trường | Minh họa |
| --- | --- |
| Công việc | Tạo database staging cho service đã đăng ký |
| Quan sát | Ở nhiều case, chờ người duyệt lâu hơn thời gian cấp phát |
| Bằng chứng cần có | Phân phối thời gian `assigned → decision`, tỷ lệ đủ điều kiện policy chuẩn, reason code |
| Giả thuyết | Với yêu cầu quota thấp của đội đủ quyền, có thể quyết định tự động dựa trên policy |
| Can thiệp thử nghiệm | Self-service API áp quyền và quota tiêu chuẩn, ghi audit; ngoại lệ tiếp tục duyệt |
| Kết quả kỳ vọng | Giảm lead time và lượt bàn giao cho cohort đủ điều kiện |
| Điều kiện an toàn | Không tăng lỗi cấp sai quyền, vượt quota hoặc tài nguyên không có owner |
| Cách kiểm chứng | So sánh cùng cohort trước/sau hoặc triển khai thử có nhóm đối chứng thích hợp |

Cơ hội cải tiến có thể chỉ là **hiển thị trạng thái** và gợi ý khắc phục ngay nơi người dùng đang làm. Ngay cả khi chưa thể rút ngắn thời gian chạy một job, việc loại bỏ trạng thái mơ hồ có thể giảm số lần nhắn hỏi, retry vô ích và tăng mức tin tưởng vào nền tảng.

## 10. Đưa phát hiện vào thiết kế IDP

Sau khi có bằng chứng, ánh xạ điểm nghẽn vào năng lực nền tảng, nhưng giữ nguyên **kết quả đầu cuối** làm tiêu chí nghiệm thu:

| Phát hiện từ quy trình hiện tại | Hướng sản phẩm có thể thử | Điều cần đo sau thay đổi |
| --- | --- | --- |
| Mất thời gian tìm owner và chuẩn tạo dịch vụ | Service catalog, metadata owner và hướng dẫn theo workload | Thời gian tìm thông tin, số lần hỏi sai nhóm, độ chính xác owner |
| Khởi tạo bằng copy/paste gây lỗi cấu hình | Software template được version hóa, kiểm tra ngay từ đầu | Tỷ lệ first-pass success, lỗi cấu hình, thời gian đến deploy đầu tiên |
| Yêu cầu cấp tài nguyên phụ thuộc ticket thủ công | Self-service API cho loại yêu cầu chuẩn, quota và quyền được kiểm tra tự động | Lead time, tỷ lệ thành công, ticket/100 tác vụ, vi phạm policy |
| Pipeline khác nhau giữa các đội và khó debug | Golden path CI/CD, thông báo lỗi có ngữ cảnh, đường quay lui | Thời gian đến triển khai được xác minh, tỷ lệ retry và phục hồi lỗi |
| Chờ duyệt không biết tiến độ | Workflow status, điều kiện duyệt minh bạch, owner và thông báo | Handoff latency, số lượt hỏi hỗ trợ, tuổi yêu cầu tồn |
| Policy kiểm tra muộn khiến phải sửa lại nhiều | Policy as code, kiểm tra sớm trong template/pipeline | Lỗi phát hiện ở từng giai đoạn, thời gian rework, kết quả kiểm toán |
| Resource báo sẵn sàng nhưng không dùng được | Kiểm tra hợp đồng đầu ra, secret reference và health verification | Tỷ lệ xác minh kết nối, reopen, lỗi vận hành sau cấp phát |

Golden path nên bao phủ **cả chuỗi hành động được dùng thường xuyên** từ lúc người dùng nảy sinh nhu cầu đến kết quả có thể xác minh. Người dùng nâng cao có thể gọi API/CLI; người mới có thể khám phá qua portal. Chọn kênh phù hợp với công việc, thay vì dùng số lượng màn hình như thước đo thành công.

### 10.1. Self-service vẫn phải có guardrail

Một yêu cầu tự phục vụ tốt có thể được xử lý theo các nhánh:

```mermaid
flowchart TD
    A[Developer gửi yêu cầu qua portal / CLI / API] --> B[Kiểm tra dữ liệu và danh tính]
    B --> C{Hợp lệ và trong policy chuẩn?}
    C -->|Không hợp lệ| D[Trả lỗi có hướng sửa]
    C -->|Cần ngoại lệ| E[Luồng phê duyệt có owner và trạng thái]
    C -->|Có| F[Cấp phát có theo dõi trạng thái]
    E -->|Được duyệt| F
    E -->|Bị từ chối| G[Trả lý do và hướng xử lý]
    F --> H[Kiểm tra tài nguyên, quyền và metadata]
    H --> I{Kết quả đạt yêu cầu?}
    I -->|Có| J[Hoàn tất, cung cấp hướng dẫn vận hành]
    I -->|Chưa| K[Thông báo lỗi, retry an toàn hoặc rollback]
```

Luồng tự động cần có giới hạn quyền, quota, idempotency, audit log, trạng thái lỗi, cơ chế khôi phục và xử lý trường hợp không rõ kết quả. Loại bỏ một bước duyệt chỉ hợp lý khi **các điều kiện được bảo đảm bằng kiểm soát phù hợp**; không được lấy tốc độ làm lý do bỏ rào chắn an toàn.

## 11. Đo tác động sau can thiệp và tránh tối ưu cục bộ

Một thử nghiệm cải tiến nên có **baseline**, nhóm đủ điều kiện, thay đổi dự kiến, tiêu chí thành công, chỉ số bảo vệ và thời gian quan sát. Ví dụ:

| Mục | Ví dụ thử nghiệm |
| --- | --- |
| Nhóm mục tiêu | Developer cấp database staging trong quota chuẩn |
| Phạm vi thay đổi | Tự động xử lý yêu cầu chuẩn, cho phép xem trạng thái và cách khắc phục lỗi |
| Chỉ số chính | P50/P90 thời gian từ bắt đầu yêu cầu đến kiểm chứng kết nối thành công |
| Chỉ số phụ | Số handoff, tỷ lệ yêu cầu phải bổ sung thông tin, số ticket hỗ trợ trên mỗi case |
| Guardrail | Tỷ lệ cấp sai quyền, vượt quota, orphan resource, lỗi provisioning và reopen |
| Cần phân tích riêng | Yêu cầu ngoại lệ, đội mới tham gia, thay đổi lớn về workload hoặc policy |

**Đo toàn hành trình**, không chỉ tốc độ phản hồi của self-service API. API có thể trả `202 Accepted` sau vài mili giây nhưng việc cấp phát vẫn chờ lâu và developer chưa có kết nối dùng được. Chỉ số thời gian phản hồi API là một metric kỹ thuật riêng; chỉ số trải nghiệm người dùng cần kéo dài đến kết quả đã xác minh.

Khi một bước tự động được làm nhanh hơn, kiểm tra xem hàng đợi có chỉ **dịch chuyển** sang bước sau: nhiều yêu cầu cùng vào có thể khiến IAM, DB quota hoặc nhóm SRE trở thành nút thắt mới. Cũng phải xét cả những case thất bại và bỏ dở; chỉ đo các case hoàn tất thành công sẽ thổi phồng kết quả.

### 11.1. Phân biệt hiệu quả và trách nhiệm vận hành

Một can thiệp tốt giúp developer tự chủ hơn **đồng thời** làm giảm hỗ trợ lặp lại và giữ mức độ tin cậy. Nếu số ticket chuyển từ platform team sang security team, tổng chi phí hỗ trợ có thể không giảm. Nếu provision nhanh nhưng resource không có owner hoặc không được thu hồi, chi phí và rủi ro có thể tăng. Vì thế đo thêm hỗ trợ giữa các đội, độ đầy đủ metadata, kết quả policy và vòng đời tài nguyên.

Không dùng các phép đo này để xếp hạng cá nhân theo số ticket hay thời gian xử lý. Mục đích của IDP là tìm vấn đề của **hệ thống công việc**, điều kiện bàn giao và trải nghiệm sử dụng để cải thiện sản phẩm.

## 12. Bài tập thực hành: khảo sát một hành trình trước khi thiết kế golden path

**Tình huống:** một đội muốn giảm thời gian “tạo dịch vụ HTTP mới có pipeline triển khai staging và dashboard”. Hiện quy trình đi qua repository template, CI, yêu cầu quyền deploy, cấu hình môi trường và liên kết quan sát.

Thực hiện theo các bước sau:

1. **Định nghĩa case và kết quả:** từ khi developer bắt đầu khởi tạo đến khi service triển khai staging thành công, có owner và xem được log/metrics.
2. **Lấy mẫu:** chọn một số hành trình gần đây từ các đội và mức kinh nghiệm khác nhau; có cả trường hợp lỗi hoặc chuyển sang cách làm thủ công.
3. **Vẽ hiện trạng:** liệt kê các bước, hệ thống, owner, đầu vào, mốc thời gian, handoff và nhánh làm lại; ghi rõ chỗ thiếu dữ liệu.
4. **Lập bảng timeline:** với từng case, tính lead time, các khoảng active/waiting, số lần chuyển nhóm, retry và thời điểm hoàn tất được xác minh.
5. **Chọn hai điểm nghi ngờ:** ví dụ chờ quyền triển khai và tài liệu cấu hình sai; tìm bằng chứng xác nhận hoặc bác bỏ.
6. **Đề xuất một phép thử:** có thể là template mới kiểm tra owner từ đầu hoặc tự động cấp quyền staging trong policy chuẩn; nêu tác động mong đợi và guardrail.
7. **Định nghĩa cách đánh giá:** P50/P90 end-to-end lead time, tỷ lệ thành công lần đầu, số lượt hỗ trợ và tỷ lệ lỗi policy/quyền sau thay đổi.

### Mẫu bảng kết quả có thể dùng ngay

| Case | Cohort | Lead time | Chờ lớn nhất | Handoff | Lỗi/làm lại | Kết quả cuối | Độ tin cậy dữ liệu |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| A | Developer mới, staging | 8 giờ | Đợi quyền deploy | 4 | Thiếu owner | Thành công có xác minh | Trung bình: thiếu timestamp bắt đầu duyệt |
| B | Developer quen việc, staging | 2 giờ | Đợi runner | 2 | Không | Thành công có xác minh | Cao: có pipeline và ticket log |
| C | Developer mới, staging | Chưa hoàn tất | Đợi phản hồi ticket | 3 | Cấu hình mẫu lỗi | Đang mở | Trung bình: chỉ có lời kể về bước đầu |

Các số trong bảng là **dữ liệu minh họa**, không phải baseline của một công ty. Không tính lead time trung bình của ba case như thể C đã hoàn tất; case C phải được biểu diễn là công việc đang mở và phân tích thời gian tồn riêng.

## 13. Checklist kết quả của vòng phân tích hiện trạng

Một vòng khảo sát đủ để ra quyết định nên có:

- [ ] Một hoặc vài **JTBD rõ ràng**; điểm bắt đầu/kết thúc gắn với kết quả developer cần đạt.
- [ ] Bản đồ quy trình **quan sát được**, bao gồm kênh thủ công, ngoại lệ và các nhánh chạy song song.
- [ ] Bảng sự kiện có `case_id`, timestamp, trạng thái, owner, lý do chờ/lỗi, có đánh dấu dữ liệu thiếu.
- [ ] Thống kê **lead time, thời gian chờ, handoff, retry/rework và completion** theo những nhóm công việc tương đồng.
- [ ] Những case chờ lâu hoặc thất bại đã được xem lại bằng log và trao đổi với người liên quan.
- [ ] Mỗi nút thắt có **bằng chứng, giả thuyết nguyên nhân và mức độ tin cậy**.
- [ ] Danh sách cơ hội cải tiến có **tác động dự kiến, độ phủ, phụ thuộc, chi phí và guardrail**.
- [ ] Kế hoạch đo trước/sau thay đổi trên **toàn hành trình**, bao gồm cả case thất bại và còn mở.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, phân tích thời gian chờ, bước bàn giao và điểm gây lỗi là cầu nối từ nhu cầu developer sang quyết định thiết kế **service catalog, template, self-service API, chính sách bảo vệ và golden path**. Khi đo từ nhu cầu thực đến kết quả đã xác minh, đội platform mới phân biệt được bước nào thực sự gây ma sát, cải tiến nào tạo giá trị và liệu năng suất có tăng mà vẫn giữ trách nhiệm vận hành hay không.
