# Thiết kế cơ chế một đầu mối chỉ huy và nhiều nhóm điều tra

Khi sự cố ảnh hưởng nhiều dịch vụ, một nhóm kỹ sư khó có thể kiểm tra tất cả thành phần đủ nhanh. Đội ứng cứu có thể phải điều tra ứng dụng, database, mạng, hạ tầng, dữ liệu giao dịch và nhà cung cấp bên ngoài **cùng lúc**. Tuy nhiên, nếu mỗi nhóm tự chọn ưu tiên, tự công bố kết luận hoặc thay đổi production độc lập, hoạt động song song có thể biến thành thay đổi chồng chéo, kết quả đo mâu thuẫn và không ai biết tình trạng chung.

Giải pháp tổ chức là **một đầu mối chỉ huy sự cố (Incident Commander — IC) tại một thời điểm, kết hợp nhiều nhóm điều tra có người phụ trách, phạm vi và mốc báo cáo rõ ràng**. IC giữ mục tiêu chung, mức ảnh hưởng, nhịp phối hợp, quyền chuyển cấp và trạng thái ứng cứu. Các nhóm chuyên môn được chủ động tìm bằng chứng trong phạm vi đã phân công; Technical Lead (TL) hoặc đầu mối tổng hợp kỹ thuật giúp kết nối kết luận giữa các nhóm. Người có quyền phê duyệt và người thực thi thay đổi vẫn chịu trách nhiệm theo chính sách.

Bài học thuộc chương **Tổ chức chỉ huy** trong module **DEVOPS_INCIDENT_MANAGEMENT**, xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **thiết kế và vận hành cấu trúc nhiều nhánh điều tra trong một sự cố**. Những tên vai trò, ngưỡng và mốc thời gian dưới đây là ví dụ để áp dụng theo quy mô thực tế, không phải một chuẩn bắt buộc cho mọi tổ chức.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích vì sao một sự cố cần **một IC rõ ràng** trong khi vẫn cho phép nhiều nhóm điều tra độc lập.
2. Thiết kế cơ cấu IC, TL tổng hợp, trưởng nhóm điều tra, người thực thi, Communications Lead và người ghi chép phù hợp với quy mô sự cố.
3. Phân chia workstream theo giả thuyết, thành phần hoặc mục tiêu; giao từng nhánh có owner, câu hỏi kiểm chứng, thời hạn, nguồn bằng chứng và điều kiện dừng.
4. Tổ chức vòng **phân nhánh điều tra → tổng hợp bằng chứng → quyết định ưu tiên → kiểm chứng kết quả**, không biến IC thành nút thắt của mọi thao tác nhỏ.
5. Giải quyết thay đổi xung đột, kết luận mâu thuẫn, phụ thuộc chéo, khoảng trống quyền phê duyệt và sự cố có nhiều tổ chức tham gia.
6. Vận dụng mô hình cho một sự cố thực hành, ghi decision log và action tracker, bàn giao ca và đánh giá chất lượng điều phối trong diễn tập.

## 1. “Một đầu mối chỉ huy” nghĩa là gì?

**Một đầu mối chỉ huy** nghĩa là trong phạm vi **một incident**, tại một thời điểm xác định, có **một người được công bố chịu trách nhiệm điều phối tổng thể**. Người này duy trì một trạng thái sự cố chung và một bộ ưu tiên được mọi nhóm biết đến.

Điều đó **không** có nghĩa:

- IC phải tự điều tra mọi nhánh, sửa production hoặc phê duyệt mọi thay đổi.
- Mọi câu hỏi nhỏ của chuyên gia đều phải chờ IC trả lời mới được tiếp tục.
- Chỉ một người được phép có ý kiến chuyên môn hay ra quyết định trong phạm vi quyền đã được giao.
- Một IC phải chỉ huy vô hạn số incident độc lập cùng lúc.
- Chuyên gia bảo mật, dữ liệu hoặc người có quyền chấp nhận rủi ro phải phục tùng một mệnh lệnh vượt chính sách.

Thay vào đó, IC nắm **ý định điều phối**: tác động nào đang ưu tiên, nhóm nào đang làm gì, giới hạn công việc, khi nào xem xét kết quả, điều kiện chuyển hướng, ai được cấp quyền hoặc phê duyệt và ai chịu trách nhiệm truyền thông. Người có thẩm quyền chuyên môn quyết định hoặc đề xuất cách thực hiện an toàn trong giới hạn được ủy quyền.

### Những dấu hiệu thiếu một đầu mối

| Dấu hiệu | Hậu quả có thể xảy ra | Cách khắc phục |
| --- | --- | --- |
| Hai người cùng tuyên bố “tôi đang chỉ huy” và giao ưu tiên khác nhau. | Kỹ sư nhận lệnh mâu thuẫn, khó biết ai chịu trách nhiệm. | Công bố một IC đương nhiệm; nếu đổi IC, thực hiện handoff có xác nhận. |
| Mỗi nhóm tạo một phòng chat sự cố và không cập nhật chỗ chung. | Không có bức tranh tác động hoặc quyết định tổng thể. | Một incident record và kênh chỉ huy chính; nhánh chuyên môn liên kết, báo về theo nhịp. |
| App team và Platform team đồng thời thay cấu hình cùng một thành phần. | Metric nhiễu, rollback khó và rủi ro lan rộng. | Có owner tài nguyên/thao tác, kiểm tra thay đổi đang chạy trước khi làm. |
| Mỗi nhóm công bố một nguyên nhân hoặc ETA khác nhau. | Stakeholder mất tin tưởng và hành động theo thông tin sai. | IC/Comms tổng hợp dữ kiện có mức chắc chắn, công bố theo quy trình. |
| IC yêu cầu tất cả kỹ sư đọc mọi thông điệp trong call. | Tắc nghẽn điều tra, mất thời gian chờ. | Giao trưởng nhánh và checkpoint ngắn; escalations ngay khi có blocker quan trọng. |

Một nguyên tắc vận hành thực tế là **“một nguồn ưu tiên, nhiều nguồn bằng chứng”**: mỗi chuyên gia bổ sung tín hiệu, nhưng cách điều phối tác động tổng thể phải nhất quán.

## 2. Thiết kế cấu trúc chỉ huy và các nhóm điều tra

Không có một sơ đồ nhân sự dùng cho tất cả. Có thể thiết kế theo hai lớp:

- **Lớp chỉ huy và tích hợp:** IC, TL tổng hợp, Communications Lead, Scribe/Timekeeper/Task Tracker. Chịu trách nhiệm mục tiêu, bức tranh chung, ghép thông tin và nhịp quyết định.
- **Lớp nhánh chuyên môn:** trưởng nhóm ứng dụng, database, hạ tầng/mạng, dữ liệu nghiệp vụ, bảo mật hoặc vendor. Mỗi trưởng nhánh chịu trách nhiệm một phạm vi điều tra có đầu ra rõ.

~~~mermaid
flowchart TD
    IC["Incident Commander (một người tại một thời điểm)"]
    IC --> TL["Technical Lead: tổng hợp kỹ thuật"]
    IC --> COMMS["Communications Lead: cập nhật đã duyệt"]
    IC --> SCRIBE["Scribe / Timekeeper / Task Tracker"]
    TL --> APP["Nhánh ứng dụng: API và release"]
    TL --> DB["Nhánh dữ liệu: database và queue"]
    TL --> INFRA["Nhánh nền tảng: network, cluster, traffic"]
    TL --> BIZ["Nhánh nghiệp vụ: giao dịch, đơn hàng, CS"]
    TL --> SEC["Nhánh Security / vendor nếu cần"]
    APP --> DEC["Checkpoint kỹ thuật: bằng chứng, giả thuyết, rủi ro"]
    DB --> DEC
    INFRA --> DEC
    BIZ --> DEC
    SEC --> DEC
    DEC --> TL
    TL --> IC
    IC --> ACTION["Ưu tiên chung, quyết định, phê duyệt và checkpoint"]
    ACTION --> TL
~~~

Trong tổ chức nhỏ, IC và TL có thể là hai người; một Scribe có thể kiêm Timekeeper. Trong sự cố lớn, TL nên là **người tích hợp kỹ thuật** để IC không bị cuốn vào từng log hoặc lệnh. Security Incident có thể có cơ chế chỉ huy chuyên trách theo policy; cần xác định cách kết nối giữa cấu trúc an ninh và điều phối khôi phục dịch vụ.

### Mô tả vai trò tối thiểu

| Vai trò | Đầu ra kỳ vọng | Không tự động có quyền |
| --- | --- | --- |
| **IC** | Incident scope/SEV, ưu tiên tổng thể, phân vai, checkpoint, escalations, quyết định trạng thái. | Ra lệnh kỹ thuật ngoài năng lực hoặc phê duyệt rủi ro vượt thẩm quyền. |
| **TL tổng hợp** | Bức tranh kỹ thuật, giả thuyết ưu tiên, phụ thuộc, phương án giảm thiểu và tiêu chí kiểm chứng. | Tự ý thay đổi mục tiêu điều phối hoặc bỏ qua approval. |
| **Trưởng nhánh điều tra** | Bằng chứng và khuyến nghị trong phạm vi được giao; báo điểm phụ thuộc/đối nghịch. | Tự công bố root cause, mở rộng phạm vi hoặc thực thi ngoài quyền. |
| **Operator / Change Executor** | Thao tác trên đúng đích theo kế hoạch đã cho phép, ghi kết quả và guardrail. | Quyền production ngoài phân quyền hoặc tự mở rộng thay đổi. |
| **Communications Lead** | Bản cập nhật đúng người, đúng giờ, đúng mức chắc chắn, có phê duyệt phù hợp. | Tự hứa ETA, nguyên nhân, bồi thường hoặc phát ngôn bảo mật/pháp lý. |
| **Scribe / Timekeeper / Task Tracker** | Timeline, decision log, lịch checkpoint, action owner, blocker, bằng chứng. | Tự quyết định giải pháp, phê duyệt thay đổi hoặc đóng incident. |
| **Service Owner / Business / Support** | Giới hạn dịch vụ, tác động thực tới người dùng, rủi ro nghiệp vụ, xác nhận phục hồi. | Thay IC, TL hoặc người duyệt ngoài phạm vi được ủy quyền. |

Những vai trò khác như Liaison nhà cung cấp hoặc người phụ trách dữ liệu có thể bổ sung theo tình huống. Một vai phải có **đầu mối nhận trách nhiệm rõ ràng**, không chỉ ghi tên một phòng ban.

## 3. Khi nào nên tách thành nhiều nhánh điều tra?

Không nên tạo nhiều nhánh chỉ vì đông người. Việc chia nhánh có ích khi nhiều giả thuyết có thể kiểm chứng **song song**, mỗi nhánh có kết quả đủ độc lập hoặc cần chuyên môn riêng. Nếu tất cả đều phải sửa cùng một cấu hình trong một thời điểm, tách nhóm không làm tăng tốc.

### Tiêu chí tạo nhánh

1. **Có câu hỏi cụ thể** cần trả lời: “Lỗi chỉ trên bản r42 hay toàn vùng A?”, “Database có tăng kết nối trước khi API lỗi không?”.
2. **Có người phù hợp** chịu trách nhiệm điều tra và đủ quyền xem dữ liệu cần thiết.
3. **Có nguồn tín hiệu** để kiểm chứng, ví dụ metric theo vùng, trace, deployment event, query read-only hoặc ticket khách hàng.
4. **Có mốc trả lời hoặc điều kiện dừng**, tránh các nhánh khám phá vô hạn.
5. **Phạm vi ít xung đột** với nhánh khác; nếu có phụ thuộc, ghi rõ đầu mối phối hợp.
6. **Kết quả ảnh hưởng quyết định tiếp theo** của TL/IC; không tạo việc chỉ vì “có thể kiểm tra thêm”.

### Ba cách chia nhánh thường dùng

| Cách chia | Ví dụ | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Theo thành phần** | App, database, network, queue, identity. | Triệu chứng trải rộng nhiều tầng hệ thống. | Mỗi nhóm tối ưu thành phần mình mà bỏ qua hành trình người dùng. |
| **Theo giả thuyết** | Release lỗi, dependency timeout, traffic spike, cấu hình DNS. | Có nhiều nguyên nhân khả dĩ cần kiểm tra đối chiếu. | Hai nhóm thu cùng bằng chứng hoặc thay đổi cùng tài nguyên. |
| **Theo mục tiêu/luồng nghiệp vụ** | Khôi phục đăng nhập, xử lý checkout mới, đối soát giao dịch cũ. | Khôi phục một phần có giá trị; kỹ thuật và nghiệp vụ liên kết chặt. | Mục tiêu khác nhau tranh nguồn lực hoặc thay đổi làm hỏng nhau. |

Trong thực tế có thể kết hợp: TL tổ chức ba nhánh thành phần để điều tra, đồng thời một nhóm Product/Support độc lập kiểm chứng tác động nghiệp vụ. Điều cốt lõi là **ranh giới và đầu ra của mỗi nhánh được công khai**.

### Khi không nên tách thêm

Nếu có một sự cố nhỏ đã rõ hướng xử lý, quá nhiều nhánh tạo chi phí điều phối lớn hơn giá trị. Khi đã xác minh biện pháp giảm thiểu hiệu quả, IC/TL có thể **hợp nhất hoặc dừng các nhánh điều tra có giá trị thấp** và dành nhân lực cho xác nhận khôi phục. Có thể giữ một nhánh nhỏ thu thập bằng chứng root cause để postmortem, nhưng không để điều tra sâu làm chậm giảm tác động người dùng.

## 4. Giao nhiệm vụ cho một nhánh: phải có đầu ra kiểm chứng được

Chỉ thị “Team DB kiểm tra database giúp” quá mơ hồ. Trưởng nhánh cần nhận **đề bài có giới hạn**, bao gồm câu hỏi, tác động liên quan, giả thuyết, nguồn dữ kiện, owner, thời điểm cập nhật và tiêu chí hoàn tất.

### Mẫu nhánh điều tra

~~~yaml
# Mẫu lập kế hoạch điều tra, không phải cấu hình sản xuất.
incident_id: "INC-2026-052"
workstream_id: "WS-DB-02"
name: "Kiểm tra database và queue thanh toán"
owner: "DB Lead trực"
objective: "Xác định nghẽn DB có giải thích lỗi checkout hay không"
questions:
  - "Connection pool và database saturation thay đổi từ lúc nào?"
  - "Queue lag có bắt đầu trước hay sau khi API lỗi?"
hypothesis: "DB timeout góp phần làm tăng checkout 5xx; chưa xác minh"
evidence_sources:
  - "Dashboard DB pool và wait events theo timestamp"
  - "Trace checkout, queue lag, change log"
allowed_scope: "Điều tra read-only trên dữ liệu được phân quyền"
restricted_actions:
  - "Không tự đổi cấu hình DB hoặc replay giao dịch"
dependencies:
  - "TL ứng dụng cung cấp request/trace IDs phù hợp"
definition_of_done:
  - "Có kết luận ủng hộ/bác bỏ/chưa đủ dữ kiện kèm liên kết"
  - "Có rủi ro và khuyến nghị cần IC/TL quyết định"
checkpoint: "2026-12-01T14:20:00+07:00"
escalation_trigger: "Phát hiện nguy cơ mất dữ liệu hoặc cần thao tác production"
~~~

Mẫu này tách rõ **quyền điều tra read-only** khỏi **quyền thực hiện thay đổi**. Khi nhánh phát hiện cần đổi production, phải đưa đề xuất qua TL/IC và quy trình phê duyệt phù hợp.

### Bốn câu hỏi khi giao việc

- “**Ai** chịu trách nhiệm trả lời?” — Chỉ định một trưởng nhánh, dù nhiều người cùng hỗ trợ.
- “**Đang kiểm tra giả thuyết nào?**” — Ghi câu hỏi đủ hẹp để có thể bác bỏ.
- “**Đầu ra cần ở dạng gì?**” — Bằng chứng, kết luận tạm thời, mức tự tin, rủi ro, đề xuất.
- “**Khi nào cần báo?**” — Checkpoint và trigger báo sớm nếu phát hiện dấu hiệu nguy hiểm hoặc cơ hội giảm thiểu rõ.

Nếu chưa có owner, ghi **UNASSIGNED** và yêu cầu IC phân người. Không tự coi một nhánh đã được giao chỉ vì tên đội xuất hiện trong chat.

## 5. Tách quyền điều phối, quyền chuyên môn và quyền thay đổi

Một cấu trúc một IC — nhiều nhánh chỉ hiệu quả nếu mọi người hiểu **thẩm quyền ra quyết định theo loại công việc**:

| Quyết định hoặc hành động | IC | TL tổng hợp / trưởng nhánh | Người duyệt có thẩm quyền | Operator |
| --- | --- | --- | --- | --- |
| Mục tiêu ưu tiên và nhịp điều phối | Chủ trì trong quyền được giao | Đánh giá tính khả thi, cung cấp dữ kiện | Tham vấn nếu liên quan rủi ro lớn | Nêu năng lực/khả năng thực hiện |
| Chia nhánh và chuyển nguồn lực | Chủ trì | Đề xuất nhánh, phối hợp các SME | Không mặc định liên quan | Thông báo xung đột tài nguyên |
| Phân tích dữ liệu và giả thuyết kỹ thuật | Nhận kết quả và đặt mốc | Chủ trì chuyên môn trong phạm vi | Chỉ tham gia khi cần quyết định đặc biệt | Thu thập chứng cứ phù hợp |
| Phê duyệt change khẩn cấp | Điều phối đường phê duyệt | Đánh giá nguy cơ và cách làm | **Chấp thuận theo quyền được giao** | Không thao tác trước khi đủ điều kiện |
| Chạy rollback, failover hoặc thay cấu hình | Theo dõi mục tiêu và xung đột | Soạn kế hoạch kỹ thuật và guardrail | Duyệt nếu chính sách yêu cầu | **Thực thi trong đúng quyền/phạm vi** |
| Kiểm chứng phục hồi | Tổng hợp bằng chứng và trạng thái | Chủ trì kiểm chứng kỹ thuật | Xem xét rủi ro tồn dư theo quyền | Cung cấp kết quả thao tác/telemetry |
| Công bố trạng thái cho khách hàng | Thống nhất trạng thái, phối hợp | Xác minh nội dung kỹ thuật | Duyệt nội dung đặc biệt nếu cần | Cung cấp thông tin thực thi |

**IC không trở thành người có quyền xóa dữ liệu hoặc công bố thông tin nhạy cảm chỉ vì đang chỉ huy.** Trưởng nhánh cũng không thể tự thay đổi ưu tiên chung của incident mà không báo TL/IC. Người có thẩm quyền bảo mật, dữ liệu hoặc nghiệp vụ vẫn cần tham gia những quyết định vượt quyền mặc định.

### Trao quyền tự chủ trong giới hạn

Một trưởng nhánh nên được tự lựa chọn truy vấn, cách phân tích hoặc thử nghiệm **được phép và không làm tăng rủi ro** để kiểm tra giả thuyết. IC/TL chỉ cần xác định mục tiêu và đầu ra. Điều này giảm các cuộc hỏi-đáp nhỏ, tránh IC thành nút thắt.

Nhưng trưởng nhánh phải báo ngay khi:

1. Cần tác động production hoặc thay đổi chính sách truy cập.
2. Nhánh khác đang cùng dùng/thay một tài nguyên.
3. Có dấu hiệu tác động mới, mất dữ liệu hoặc nghi vấn bảo mật.
4. Kết quả có thể làm đổi mức SEV, ưu tiên hoặc kế hoạch truyền thông.
5. Không thể trả kết quả đúng checkpoint hoặc cần hỗ trợ ngoài phạm vi.

## 6. Cơ chế phân nhánh và tổng hợp: fan-out / fan-in

**Fan-out** là bước IC/TL chia câu hỏi cho nhiều nhóm có thể làm song song. **Fan-in** là bước các nhóm trả về **bằng chứng chuẩn hóa** để TL/IC chọn quyết định tiếp theo. Nếu chỉ fan-out mà không có fan-in, mỗi nhóm sẽ tối ưu cục bộ và incident không có bức tranh chung.

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant TL as TL tổng hợp
    participant APP as Nhánh ứng dụng
    participant DB as Nhánh database
    participant PLAT as Nhánh nền tảng
    participant CS as Nhánh CS/Payments
    participant SC as Scribe/Task Tracker
    IC->>TL: Ưu tiên tác động và checkpoint tiếp theo
    TL->>APP: Câu hỏi release/version, owner, bằng chứng
    TL->>DB: Câu hỏi DB/queue, owner, bằng chứng
    TL->>PLAT: Câu hỏi traffic/cluster, owner, bằng chứng
    TL->>CS: Câu hỏi giao dịch thực, owner, bằng chứng
    par Điều tra song song
        APP-->>TL: Quan sát + giả thuyết + giới hạn
    and
        DB-->>TL: Quan sát + giả thuyết + giới hạn
    and
        PLAT-->>TL: Quan sát + giả thuyết + giới hạn
    and
        CS-->>TL: Tác động khách hàng + trạng thái nghiệp vụ
    end
    TL->>SC: Bằng chứng và đề xuất cho decision log
    TL->>IC: Tổng hợp: lựa chọn, rủi ro, người duyệt, checkpoint
    IC->>SC: Chốt ưu tiên, owner, thay đổi và mốc tiếp
    IC->>TL: Giao thực hiện/kiểm chứng theo kế hoạch được phép
~~~

### Định dạng báo cáo nhánh tại checkpoint

Giữ bản cập nhật trong khoảng một phút, đủ để người tổng hợp hiểu mà không mở từng dashboard:

~~~text
WS-ID: WS-DB-02 | Owner: DB Lead | 14:20 ICT
TRẠNG THÁI: Đang điều tra / Có kết luận / Bị chặn
CÂU HỎI: DB saturation có giải thích checkout 5xx không?
ĐÃ XÁC MINH: Connection wait tăng từ 14:04 ở region-a; vùng B bình thường.
NGUỒN: Dashboard DB query [link]; trace request [link].
GIẢ THUYẾT: Connection pool r42 có thể là nguyên nhân; chưa kết luận.
PHẢN CHỨNG: Một số request r41 cũng timeout sau 14:08.
ĐỀ XUẤT: Kiểm tra phiên bản và thay đổi pool; chưa đề nghị failover.
RỦI RO/PHỤ THUỘC: Cần App Lead chia metric theo version.
YÊU CẦU TL/IC: Cho phép ưu tiên phép kiểm tra trên; không đổi production.
CHECKPOINT TIẾP: 14:30 ICT.
~~~

### Sự thật chung phải có độ chắc chắn

| Loại thông tin | Cách ghi | Ví dụ |
| --- | --- | --- |
| **Quan sát có nguồn** | Mốc giờ, đối tượng, metric, liên kết truy vấn. | “p95 checkout vùng A tăng từ 400 ms lên 3,6 s lúc 14:04 ICT.” |
| **Giả thuyết** | Người đưa ra, mức tin cậy, cách kiểm chứng/bác bỏ. | “Release r42 có thể gây connection leak; kiểm tra metric theo version.” |
| **Kết luận kỹ thuật tạm thời** | Bằng chứng ủng hộ, giới hạn dữ liệu, hệ quả tới lựa chọn. | “Rollback có thể giảm lỗi nhưng chưa xác nhận tương thích dữ liệu.” |
| **Quyết định đã được phê duyệt** | Người quyết định, approver, điều kiện, owner, thời điểm. | “Change approver cho phép tắt flag vùng A, chưa cho phép thay vùng B.” |
| **Kết quả thực thi/kiểm chứng** | Trạng thái thay đổi và tín hiệu người dùng thực. | “Flag tắt thành công; 5xx giảm nhưng đơn hàng còn treo.” |

Khi kết quả nhiều nhánh không khớp, TL phải **giữ các quan sát cùng thời điểm và nguồn** để giải thích sự khác biệt. Không bỏ dữ liệu trái giả thuyết chỉ vì cần tìm một nguyên nhân nhanh.

## 7. Vòng lặp điều phối trong mỗi checkpoint

Một checkpoint tốt ngắn, được chuẩn bị trước và kết thúc bằng **quyết định hành động**. Có thể áp dụng năm bước:

**Bước 1 — IC chốt tác động đang biết.** Ai bị ảnh hưởng, phạm vi, xu hướng, thay đổi SEV hoặc rủi ro mới?

**Bước 2 — TL tổng hợp kết quả các nhánh.** Nhánh nào có bằng chứng mới; nhánh nào bị blocker; kết luận nào mâu thuẫn?

**Bước 3 — Đánh giá phương án giảm thiểu.** Có biện pháp nào giảm tác động nhanh, an toàn, có thể kiểm chứng và phù hợp với quyền/phê duyệt hiện hành?

**Bước 4 — IC chốt lại các cam kết.** Những nhánh nào tiếp tục, hợp nhất hoặc tạm dừng; owner, mốc và đường chuyển cấp.

**Bước 5 — Scribe/Timekeeper/Comms đồng bộ.** Timeline và task board được cập nhật; giờ thông báo tiếp theo rõ, không hứa ETA khôi phục nếu chưa có căn cứ.

### Nhịp mẫu cho một sự cố nhiều nhóm

| Mốc minh họa | Hoạt động | Kết quả cần có |
| --- | --- | --- |
| **T+0 đến T+5 phút** | Xác minh tác động, tuyên bố incident, chỉ định IC, TL, Comms và Scribe. | Kênh chính, SEV tạm thời, tác động, vai trò. |
| **T+5 đến T+10 phút** | Tạo các nhánh ưu tiên và giao câu hỏi có owner. | Bảng workstream và checkpoint đầu. |
| **T+10 đến T+20 phút** | Các nhánh thu bằng chứng song song, báo sớm rủi ro hoặc cơ hội mitigation. | Giả thuyết có nguồn và phương án cần đánh giá. |
| **T+20** | Fan-in, chốt phương án, kiểm tra approval và guardrail. | Decision log, owner thực thi, mốc kiểm chứng. |
| **Các chu kỳ sau** | Điều tra/giảm thiểu và cập nhật stakeholder theo nhịp đã thống nhất. | Bằng chứng trước–sau; workstream được điều chỉnh. |
| **Khi khôi phục** | TL + nghiệp vụ xác minh, IC chuyển trạng thái, giao follow-up. | Timeline, thông báo cuối, việc còn tồn có owner. |

Đây là **lịch minh họa**, không phải ngưỡng chuẩn. Sự cố SEV cao có thể cần checkpoint ngắn hơn; thay đổi dữ liệu nguy hiểm hoặc nhiều bên tham gia có thể cần mốc kiểm tra an toàn riêng. Nhịp báo stakeholder và nhịp kỹ thuật cũng có thể khác nhau.

### Lời điều phối ngắn tại checkpoint

~~~text
IC: Tác động checkout hiện tại và thay đổi từ checkpoint trước?
TL: 5xx vùng A còn 25%, transaction success giảm; có ba nhánh mới.
App Lead: Lỗi cao trên r42, r41 thấp; vẫn có trace timeout DB cần kiểm chứng.
DB Lead: Pool wait tăng ở vùng A; dữ liệu chưa đủ để khuyến nghị failover.
Platform Lead: Không thấy mất node; routing giữa hai vùng vẫn ổn định.
Payments Lead: Giao dịch mới bị chậm; một số đơn tồn đang chờ đối soát.
TL: Khuyến nghị đánh giá tắt flag r42 vùng A, kiểm tra tính tương thích.
IC: Giao App+Payments đánh giá rủi ro trong 5 phút; Platform giữ cấu hình.
    Operator chưa đổi production khi chưa đủ approval và preflight.
Scribe: Đã ghi DEC-04, owner, blocker và checkpoint 14:30.
Comms: Tôi sẽ cập nhật tác động đã xác minh lúc 14:25, chưa công bố root cause.
~~~

IC không cần làm chuyên gia của cả bốn nhánh để chốt **ai cần làm gì tiếp**.

## 8. Giảm nhiễu và ngăn thay đổi xung đột

Điều tra song song hữu ích khi nhánh chỉ đọc dữ liệu; **thay đổi production song song** cần kiểm soát kỹ hơn. Hai thao tác hợp lệ riêng lẻ vẫn có thể gây tác động khó dự đoán khi chạy đồng thời.

### Những xung đột thường gặp

- App team rollback trong khi Platform team đang chuyển một phần traffic sang cùng vùng.
- DBA restart primary trong lúc Service Owner đang tăng replica làm bùng số kết nối.
- Nhóm queue replay message trong khi Payments đang chạy đối soát giao dịch.
- Security cách ly host trong lúc App team đang thu log hoặc khởi động lại thành phần.
- Hai operator cập nhật cùng feature flag từ hai dashboard khác nhau.

### Cơ chế bảo vệ

1. **Công bố “ai đang thay gì”.** Trong incident record ghi resource, vùng, operator, thời điểm, mục đích, trạng thái và liên kết change.
2. **Phân một owner điều khiển chính cho mỗi tài nguyên hoặc chuỗi thao tác xung đột**, khi kiến trúc yêu cầu; người hỗ trợ có thể quan sát độc lập.
3. **Ghi rõ các nhánh chỉ đọc và nhánh có quyền đề xuất change.** Điều tra không tự đồng nghĩa được thay cấu hình.
4. **Xác nhận preflight và readback:** môi trường, account, cluster, namespace, version, blast radius, approval, điều kiện dừng, rollback/khôi phục.
5. **Không chạy lặp thao tác chưa rõ trạng thái.** Nếu lệnh bất đồng bộ, kiểm tra kết quả trước khi retry; cân nhắc idempotency và tác động dữ liệu.
6. **Đặt một nguồn quan sát trước–sau** và thời điểm đánh giá để không nhầm nhiễu telemetry với hiệu quả thay đổi.
7. **Báo sớm khi thay đổi vi phạm guardrail.** Operator dừng mở rộng hoặc thực hiện fallback được cho phép theo runbook; TL/IC phối hợp chuyển hướng.

### Bảng change coordination tối thiểu

| Resource / phạm vi | Đang kiểm tra hay thay đổi? | Owner / operator | Approval | Thời gian | Nhánh liên quan |
| --- | --- | --- | --- | --- | --- |
| checkout-api r42, vùng A | Đang đánh giá rollback; **chưa triển khai** | App TL; operator chờ xác nhận | Chưa đủ | Checkpoint 14:25 | App, DB, Payments |
| DB primary vùng A | Điều tra read-only | DB Lead | Không phát sinh change | 14:20–14:30 | DB, App |
| Traffic route vùng A/B | Theo dõi; đóng băng thay đổi liên quan theo cơ chế đội | Platform Lead | Theo chính sách | Xem xét lại 14:30 | Platform, App |
| Giao dịch tồn đọng | Đối soát theo hệ thống riêng | Payments Owner | Data access theo quyền | Sau checkpoint 14:35 | Payments, Support |

Không cần biến bảng thành một quy trình chờ tuần tự cho mọi thao tác nhỏ. Hãy tập trung quản lý **những thay đổi có thể tác động hoặc làm nhiễu lẫn nhau**.

## 9. Điều phối phụ thuộc chéo giữa các nhánh

Không phải nhánh nào cũng thực sự độc lập. Ví dụ App team cần trace ID từ Support; DB team cần phiên bản chính xác từ App; Payments team cần kết quả queue từ Data team. Nếu các phụ thuộc không được ghi, mỗi nhóm dễ báo “đang chờ bên khác” trong khi không ai biết đây là blocker của quyết định chính.

~~~mermaid
flowchart LR
    CS["Support: triệu chứng và ID tham chiếu"] --> APP["App: phân tích request/trace"]
    APP --> DB["DB: pool, query và timeout"]
    DB --> DEC["TL tổng hợp bằng chứng và phương án"]
    APP --> DEC
    PLAT["Platform: traffic và triển khai"] --> DEC
    PAY["Payments: xác minh giao dịch"] --> DEC
    DEC --> IC["IC: ưu tiên, nguồn lực, escalations"]
    IC --> CHG["Change được phê duyệt nếu cần"]
    CHG --> VERIFY["Kiểm chứng kỹ thuật + nghiệp vụ"]
    VERIFY --> IC
~~~

### Quản lý blocker theo tác động tới quyết định

Một blocker tốt không chỉ là “đợi DB”, mà phải chỉ ra **điều bị chặn**:

~~~text
BLOCKER-03 | 14:21 ICT
Đang chặn: quyết định rollback checkout từ r42 về r41.
Thiếu: xác minh tương thích schema/định dạng dữ liệu.
Owner cung cấp: DBA/Data Owner.
Owner phối hợp: App TL.
Rủi ro nếu tự bỏ qua: bản cũ có thể xử lý sai dữ liệu giao dịch mới.
Hạn phản hồi: 14:26 ICT.
Nếu trễ: báo IC huy động DBA dự phòng; đánh giá biện pháp giảm tải
đã được ủy quyền trong khi chờ.
~~~

**Điểm nghẽn đường găng** là nhánh hoặc phê duyệt quyết định liệu phương án giảm thiểu tiếp theo có thể tiến hành. IC nên ưu tiên tháo điểm nghẽn này thay vì chia đều chú ý cho mọi nhánh.

### Hai nhánh mâu thuẫn nhau

Giả sử Platform Lead nói “mạng bình thường”, trong khi App Lead kết luận “request timeout do network”. TL nên yêu cầu cả hai cung cấp **định nghĩa và nơi đo**: kết nối từ đâu tới đâu, vùng/namespace nào, thời điểm nào, có phân biệt TCP connect với ứng dụng đợi database hay không. Nhánh Platform có thể đo độ sẵn sàng mạng tổng quát, trong khi App đang quan sát timeout từ một dependency riêng. Hai kết quả có thể **đều đúng ở hai phạm vi khác nhau**.

Nếu không thể giải quyết bằng dữ liệu hiện có, giao phép kiểm tra phân biệt giả thuyết có giới hạn an toàn và thời gian. IC quyết định ưu tiên phép kiểm tra; TL và chuyên gia thiết kế phương pháp kỹ thuật.

## 10. Thông tin chung và kênh riêng: tổ chức thế nào cho dễ theo dõi?

Một incident lớn cần **kênh chỉ huy chung** nhưng các nhánh có thể cần nơi làm việc riêng để không lấp đầy kênh chính bằng log và lệnh. Thiết kế theo nguyên tắc:

| Nơi làm việc | Mục đích | Nội dung phải đưa về kênh/chỗ chung |
| --- | --- | --- |
| **Incident command channel / bridge** | Tác động, ưu tiên, quyết định, blocker lớn, thay đổi có rủi ro, mốc cập nhật. | Mọi quyết định ảnh hưởng toàn sự cố và thay đổi trạng thái quan trọng. |
| **Nhánh App / DB / Platform / Security** | Điều tra chuyên sâu, trace, metric, phương án chuyên môn trong phạm vi quyền. | Kết luận có chứng cứ, rủi ro, yêu cầu tài nguyên, change dự kiến, checkpoint. |
| **Incident record/timeline** | Một trạng thái và lịch sử quyết định có thể truy vết. | Điều đã xảy ra, ai quyết định/phê duyệt/thực thi, kết quả kiểm chứng. |
| **Task tracker** | Owner, việc cụ thể, deadline, dependency, DoD, blocker. | Trạng thái các workstream và điểm nghẽn. |
| **Status page / CS / stakeholder** | Thông điệp đã kiểm chứng, đúng người, đúng thời gian. | Thời điểm thông báo, nội dung đã công bố, cam kết cập nhật tiếp theo. |

Không nhất thiết dùng chung một công cụ. Quan trọng là **đường dẫn liên kết**, **người cập nhật**, **quyền truy cập** và **một trạng thái incident được xác nhận**.

### Quy tắc báo ngay, không đợi checkpoint

Trưởng nhánh phải chủ động báo TL/IC ngay khi:

- Phạm vi ảnh hưởng tăng, nhóm khách mới bị lỗi hoặc SEV có thể phải đổi.
- Có dấu hiệu **mất dữ liệu, sai lệch tài chính, lộ thông tin, tấn công** hoặc cần kích hoạt ứng cứu bảo mật.
- Đã phát hiện biện pháp giảm thiểu đáng tin cậy, nhưng cần thay đổi ưu tiên hoặc phê duyệt.
- Một thao tác đã chạm guardrail, tác động sai tài nguyên, mất khả năng rollback hoặc xảy ra thay đổi đồng thời.
- Người có quyền phê duyệt không phản hồi trong ngưỡng chuyển cấp.

Cập nhật thông thường có thể đợi nhịp checkpoint, tránh làm gián đoạn mọi người bằng một chuỗi tin “đang kiểm tra”.

## 11. Truyền thông với stakeholder khi nhiều nhóm vẫn đang điều tra

**Nhiều nhánh điều tra không có nghĩa nhiều đầu mối công bố.** Communications Lead chịu trách nhiệm chuẩn hóa cập nhật dựa trên trạng thái IC đã xác nhận và dữ kiện TL/Service Owner/Support kiểm chứng. Nhóm kỹ thuật có thể chia sẻ giả thuyết trong kênh giới hạn, nhưng không tự công bố root cause hoặc ETA cho khách hàng.

Thông điệp cần phân biệt:

1. **Đã biết:** dịch vụ nào, ai bị ảnh hưởng, thời điểm, mức ảnh hưởng được xác minh.
2. **Đang làm:** đang điều tra hoặc triển khai biện pháp giảm thiểu có kiểm soát.
3. **Chưa biết:** nguyên nhân, phạm vi chính xác hoặc thời gian khôi phục khi chưa có căn cứ.
4. **Cần người nhận làm gì:** workaround đã xác minh, đường hỗ trợ hoặc yêu cầu vận hành nếu có.
5. **Lịch cập nhật tiếp:** thời gian kèm múi giờ; không nhầm với ETA khôi phục.

### Ví dụ khi ba nhóm đang điều tra mà chưa có kết luận

~~~text
[INC-2026-052] 14:25 ICT | Đang điều tra
Tác động đã biết: một phần giao dịch checkout tại vùng A không hoàn tất.
Đội kỹ thuật đang kiểm tra các thành phần ứng dụng, dữ liệu và nền tảng,
đồng thời đánh giá biện pháp khôi phục an toàn.
Chưa xác nhận nguyên nhân, phạm vi ảnh hưởng cuối cùng hoặc thời gian phục hồi.
Những giao dịch chưa rõ trạng thái được xử lý qua kênh hỗ trợ chính thức.
Cập nhật tiếp theo: 14:40 ICT, hoặc sớm hơn khi có thay đổi quan trọng.
~~~

Đối với thông điệp về giao dịch có nguy cơ lặp, hướng dẫn khách hàng chỉ được phát khi TL/Payments/Business xác minh an toàn. Nếu có nghi vấn dữ liệu cá nhân hoặc tấn công, phối hợp Security/Privacy/Legal theo quy trình, không tự khẳng định có hoặc không có rò rỉ.

## 12. Tình huống xuyên suốt: checkout lỗi, database chậm và queue tích tụ

*Tình huống giả định để luyện thiết kế chỉ huy; thông số, nhân sự, mốc và SEV không phải chuẩn vận hành áp dụng cho mọi tổ chức.*

### 12.1. Bối cảnh và quyết định mở incident

Một hệ thống thương mại điện tử có các thành phần \`checkout-api\`, database đơn hàng, hàng đợi sự kiện và nhà cung cấp thanh toán. Lúc **14:02 ICT**, giám sát cho thấy lỗi checkout tăng từ **0,2% lên 25%** tại vùng A; p95 latency tăng từ **400 ms lên 3,6 giây**. Lúc **14:04**, Support nhận nhiều phản ánh “thanh toán rồi nhưng chưa thấy đơn”. Một bản ứng dụng r42 vừa được triển khai lúc 13:58. Chưa đủ bằng chứng kết luận r42 là nguyên nhân.

IC được chỉ định lúc 14:06 và tuyên bố SEV-2 tạm thời theo giả định policy nội bộ. Mục tiêu đầu tiên: **ngăn ảnh hưởng mới đến thanh toán, bảo vệ dữ liệu giao dịch và khôi phục checkout có thể kiểm chứng**.

### 12.2. Thiết kế bốn nhánh điều tra

| Nhánh | Owner | Câu hỏi cần trả lời | Nguồn dữ liệu | Checkpoint |
| --- | --- | --- | --- | --- |
| **App/release** | App TL | Lỗi có tập trung ở r42, endpoint hoặc phiên bản client nào? | Metric theo version, deploy event, trace. | 14:16 ICT |
| **DB/queue** | DB Lead | Connection pool, wait event hoặc queue lag có tăng trước khi API lỗi không? | DB metrics, queue lag, trace phụ thuộc. | 14:18 ICT |
| **Platform/network** | Platform Lead | Routing, cluster, capacity hoặc vùng A có bất thường riêng? | Traffic split, ingress, node health, saturation. | 14:16 ICT |
| **Payments/CS** | Payments Owner phối hợp Support Lead | Bao nhiêu giao dịch mới hoàn tất đúng? Có giao dịch cũ chưa rõ trạng thái không? | Transaction state, order state, ticket tổng hợp có quyền. | 14:20 ICT |

TL tổng hợp kỹ thuật giữ các phụ thuộc: App cung cấp trace cho DB; Platform giữ nguyên routing trong thời gian so sánh; Payments cung cấp tiêu chí xác minh chức năng checkout mới và backlog. IC đặt nhịp checkpoint, giao Comms cập nhật status page dựa trên thông tin đã duyệt.

### 12.3. Diễn biến và fan-in

| Giờ (ICT) | Bằng chứng / quyết định | Điều cần chú ý |
| --- | --- | --- |
| **14:06** | IC mở incident, công bố kênh, SEV, vai trò và mục tiêu. | Không có hai IC cùng ra quyết định. |
| **14:09** | TL giao bốn nhánh với câu hỏi, owner, nguồn chứng cứ và checkpoint. | Điều tra song song theo phạm vi. |
| **14:14** | App thấy r42 lỗi cao hơn r41; chưa loại trừ DB. Platform chưa thấy thiếu node hoặc đổi route. | Cập nhật có nguồn, không kết luận root cause. |
| **14:17** | DB thấy connection wait tăng từ 14:02; Payments thấy giao dịch không rõ trạng thái tăng. | Cần cân nhắc cả tác động dữ liệu. |
| **14:20** | Fan-in: TL đề xuất tắt feature flag liên quan r42 thay vì rollback ngay; DB cần kiểm tra khả năng rollback schema. | So sánh phương án và rủi ro. |
| **14:23** | Approver được ủy quyền chấp thuận thay đổi giới hạn vùng A; Operator readback phạm vi và guardrail. | Phê duyệt và quyền thực thi riêng biệt. |
| **14:25** | Operator tắt flag vùng A và ghi kết quả; Platform không đồng thời chuyển route. | Tránh xung đột làm nhiễu quan sát. |
| **14:30** | 5xx giảm còn 0,7%; TL và Payments kiểm tra giao dịch mới; backlog cũ chưa xong. | Command success chưa là recovered. |
| **14:42** | Giao dịch mới kiểm thử đạt tiêu chí; queue lag giảm, các trường hợp cũ có luồng đối soát riêng. | Kiểm chứng kỹ thuật và nghiệp vụ. |
| **14:50** | IC chuyển trạng thái phù hợp theo tiêu chí đã thống nhất; Comms công bố giới hạn còn tồn; giao follow-up. | Một quyết định trạng thái, nhiều nguồn xác nhận. |

### 12.4. Nếu một nhánh phát hiện nguy cơ mới giữa checkpoint

Giả sử lúc **14:24**, trước khi Operator thay đổi, Payments phát hiện dấu hiệu **giao dịch bị ghi trùng**. Nhánh này phải báo ngay, không chờ đến 14:30. IC có thể thay đổi ưu tiên: tạm dừng thao tác có nguy cơ làm sai lệch dữ liệu, triệu tập Data Owner và người chịu trách nhiệm rủi ro, yêu cầu TL đánh giá lại guardrail. Scribe cập nhật lý do và người duyệt; Comms điều chỉnh nội dung nếu tác động người dùng thay đổi.

Nhánh Payments không tự ra lệnh xóa giao dịch; IC cũng không tự chấp thuận mất dữ liệu. Mô hình một đầu mối giúp **đổi ưu tiên toàn sự cố một cách có kiểm soát**, dựa trên dữ kiện mới.

### 12.5. Nếu hai nhánh cùng muốn thay production

Giả sử App team muốn rollback ngay, còn Platform team muốn chuyển 100% lưu lượng sang vùng B. TL phải làm rõ liệu hai thao tác có thể chạy đồng thời mà vẫn đo được kết quả, năng lực vùng B ra sao và dữ liệu có tương thích không. IC yêu cầu **một phương án có phạm vi, thứ tự và checkpoint** được chuyên gia đánh giá; operator chỉ chạy khi đủ quyền, approval và preflight.

Không nên “cho cả hai làm để nhanh hơn” khi không kiểm soát được blast radius và cách quy kết kết quả. Nếu phương án độc lập thực sự, TL có thể cho phép song song theo runbook và người phê duyệt, nhưng phải có **owner, guardrail và kênh quan sát** cho từng thao tác.

## 13. Khi nào nên có nhiều IC hoặc tách sự cố?

Nguyên tắc **một IC tại một thời điểm** áp dụng cho **một incident đã được xác định phạm vi**. Nó không buộc một người gánh mọi sự cố của toàn tổ chức.

### Tách thành hai incident nếu

- Có **hai tác động độc lập**, khác mục tiêu khôi phục, không chia nguồn lực hoặc quyết định quan trọng.
- Mỗi sự cố cần **lịch chỉ huy, kênh truyền thông, chuyên môn và phê duyệt riêng** để không làm chậm nhau.
- Gộp lại tạo bức tranh sai hoặc khiến mức SEV/tác động không được đánh giá chính xác.

### Giữ một incident nhiều nhánh nếu

- Các triệu chứng có khả năng cùng một nguyên nhân hoặc phụ thuộc chung.
- Việc thay đổi ở một hệ thống ảnh hưởng các nhánh còn lại.
- Cần một ưu tiên nghiệp vụ và truyền thông thống nhất cho cùng nhóm người dùng.
- Có ích khi IC điều phối quyết định cross-service và TL tổng hợp chứng cứ.

### Mô hình sự cố cha/con hoặc chỉ huy phân tầng

Với sự cố diện rộng, tổ chức có thể có **Major Incident Commander** điều phối tác động chung, trong khi các nhóm hệ thống có **workstream lead** hoặc **local incident lead** phụ trách từng phạm vi. Nếu thực sự tạo incident con độc lập, cần quy định rõ **ai là IC của mỗi incident, quan hệ báo cáo, quyết định nào cần nâng lên cấp cha và ai công bố trạng thái tổng thể**.

Không dùng từ “IC” một cách tùy tiện cho mọi trưởng nhánh nếu dễ khiến thành viên hiểu có nhiều người cùng chỉ huy một incident. Nếu hệ thống quản lý có nhiều incident riêng, mỗi incident vẫn cần một IC rõ.

### Khi IC chính mất kết nối

Chỉ định **IC dự phòng** ngay khi mở sự cố lớn; người này nhận quyền điều phối khi có sự chuyển giao được công bố hoặc quy trình failover chỉ huy được kích hoạt. Ghi mốc chuyển và người nhận xác nhận. Tránh tình huống IC cũ quay lại và đưa chỉ thị trái với IC mới; kênh chính phải thể hiện **ai đang là IC đương nhiệm**.

## 14. Những chỉ số đánh giá chất lượng điều phối

Không đánh giá mô hình bằng số nhánh mở ra. Cần nhìn xem hoạt động song song có **tạo quyết định tốt hơn và giảm thời gian ảnh hưởng** hay không.

| Chỉ số / tín hiệu | Cách hiểu | Lưu ý |
| --- | --- | --- |
| Thời gian từ tuyên bố incident đến khi có IC và TL rõ | Khả năng tổ chức nhanh. | Tránh tối ưu tốc độ bằng cách bỏ qua việc xác minh phạm vi. |
| Tỷ lệ nhánh có owner, câu hỏi và checkpoint | Mức độ rõ ràng của phân công. | Một nhánh chưa cần thiết không nên tạo chỉ để tăng tỷ lệ. |
| Thời gian blocker quan trọng chưa có người xử lý | Khả năng nhận diện điểm nghẽn và escalations. | Đọc kèm bản chất rủi ro và quyền phê duyệt. |
| Tỷ lệ checkpoint có kết luận/kế hoạch tiếp | Chất lượng tổng hợp chứng cứ. | “Chưa đủ dữ kiện” là kết quả hợp lệ nếu có bước kế tiếp. |
| Số lần thay đổi production xung đột hoặc sai phạm vi | Hiệu quả phối hợp và kiểm soát an toàn. | Cần phân tích hoàn cảnh; không giấu sự kiện để số liệu đẹp. |
| Độ trễ công bố cập nhật và số lần đính chính | Mức nhất quán giữa Command và Comms. | Đính chính đúng là hành vi tích cực khi dữ liệu thay đổi. |
| Độ rõ của tiêu chí recovered/resolved | Khả năng tránh đóng quá sớm. | Bao gồm chức năng nghiệp vụ, không chỉ alert. |
| Chất lượng bàn giao và phần tồn có owner | Khả năng duy trì ứng cứu qua ca trực. | Kiểm tra thực tế follow-up sau incident. |

MTTD/MTTR hoặc thời gian khôi phục cần được định nghĩa nhất quán theo tổ chức: **mitigation, recovery và resolved có thể là ba mốc khác nhau**. Đừng dùng một chỉ số duy nhất để kết luận cơ chế điều phối tốt hay kém, vì độ phức tạp và mức rủi ro giữa các sự cố khác nhau.

### Cải tiến dựa trên bằng chứng

Ví dụ: Nếu mỗi checkpoint mất 20 phút chỉ để nghe từng nhóm thuật lại log, thử yêu cầu **bản tóm tắt nhánh chuẩn hóa trước checkpoint**. Nếu nhánh liên tục chờ cùng một chuyên gia database, cập nhật **owner dự phòng và đường escalation**. Nếu metric hồi phục mà khách hàng vẫn lỗi, bổ sung **nhánh xác minh hành trình nghiệp vụ** trong runbook.

## 15. Postmortem không đổ lỗi: xem lại thiết kế nhiều nhánh

Sau khi dịch vụ ổn định, nhóm cần đánh giá không chỉ **đã sửa lỗi ra sao** mà còn **cấu trúc điều tra và quyết định giúp hay cản trở khôi phục như thế nào**.

Những câu hỏi hữu ích:

1. Tại thời điểm mở incident, **IC đương nhiệm** có rõ không? Có lúc nào hai người cùng chỉ huy hoặc không ai nhận trách nhiệm?
2. Các nhánh ban đầu có đúng giả thuyết và luồng nghiệp vụ quan trọng không? Nhánh nào mở quá nhiều, nhánh nào bị bỏ sót?
3. Nhánh có owner và checkpoint cụ thể không? Có blocker tồn tại lâu nhưng không ai đưa lên IC?
4. Kết quả fan-in có phân biệt quan sát, giả thuyết, khuyến nghị và mức độ chắc chắn không?
5. Có thay đổi production chồng chéo làm mất khả năng hiểu kết quả không? Quyền phê duyệt có rõ không?
6. Thông điệp cho Support, khách hàng và lãnh đạo có dùng cùng sự thật nền không?
7. TL và IC có dành thời gian cho **mitigation an toàn** hay bị kéo vào điều tra root cause quá sớm?
8. Tiêu chí recovered có đủ dữ kiện từ Service Owner, TL và đại diện nghiệp vụ không?
9. Những thay đổi nào trong runbook, công cụ và diễn tập sẽ giảm rủi ro lần sau?

### Ví dụ hành động cải tiến

| Phát hiện | Action đề xuất | Cách kiểm chứng |
| --- | --- | --- |
| Nhánh App và Platform thay đổi routing chồng chéo. | Thêm change coordination board và bước readback nguồn lực dùng chung. | Game day có hai nhánh cùng đề nghị đổi route. |
| IC phải trả lời mọi truy vấn kỹ thuật nhỏ. | Chỉ định TL tổng hợp và trao quyền điều tra read-only cho trưởng nhánh. | Diễn tập đo thời gian chờ phê duyệt những bước không cần IC. |
| DB blocker không được nâng cấp đúng lúc. | Gắn escalation trigger và owner dự phòng vào mẫu workstream. | Diễn tập khi DB Lead chính không phản hồi. |
| Root cause bị công bố khi mới là giả thuyết. | Bổ sung cột “loại thông tin/mức xác minh” trong báo cáo nhánh và Comms review. | Rà soát một kịch bản có giả thuyết sai. |
| Checkout 5xx hết nhưng đơn hàng còn treo. | Thêm Payments/Support workstream và DoD giao dịch vào tiêu chí recovery. | Diễn tập metric API xanh nhưng queue lag tăng. |

Mỗi hành động cải tiến cần **owner, hạn, điều kiện hoàn tất và cách thử**. Postmortem không đổ lỗi tập trung vào điều kiện hệ thống và quy trình khiến người ứng cứu khó ra quyết định đúng, không quy trách nhiệm cá nhân vì đã nêu giả thuyết sai trong điều kiện thiếu thông tin.

## 16. Checklist thiết kế và vận hành một IC — nhiều nhóm

### Lúc kích hoạt sự cố

- [ ] Có một IC đương nhiệm, IC dự phòng và cách chuyển giao được công bố.
- [ ] Phạm vi sự cố, cấp độ nghiêm trọng tạm thời, kênh chỉ huy và nguồn trạng thái chính đã rõ.
- [ ] Có TL tổng hợp hoặc đầu mối kỹ thuật đủ khả năng nhận báo cáo các nhánh.
- [ ] Có người phụ trách Comms và timeline/action tracker; nêu rõ nếu kiêm nhiệm.
- [ ] Mục tiêu trước mắt dựa trên tác động người dùng và giới hạn an toàn.

### Khi chia nhánh điều tra

- [ ] Mỗi nhánh có một owner, câu hỏi, giả thuyết, nguồn chứng cứ và checkpoint.
- [ ] Phạm vi read-only và điều kiện cần phê duyệt change được phân định.
- [ ] Phụ thuộc chéo và tài nguyên có nguy cơ thay đổi xung đột đã được nhận diện.
- [ ] Nhánh nghiệp vụ/Support được tham gia khi metric không đủ phản ánh trải nghiệm khách hàng.
- [ ] Có quy tắc báo ngay nếu phát hiện mất dữ liệu, bảo mật, mở rộng tác động hoặc blocker lớn.

### Trong mỗi checkpoint

- [ ] IC nêu tác động và ưu tiên toàn sự cố.
- [ ] TL tổng hợp bằng chứng các nhánh, nêu điều còn bất định hoặc mâu thuẫn.
- [ ] Các lựa chọn mitigation có đánh giá blast radius, rủi ro, fallback, guardrail và tiêu chí kiểm chứng.
- [ ] Approver và operator được xác định đúng quyền trước thao tác production.
- [ ] Nhánh được duy trì/hợp nhất/dừng theo giá trị của kết quả cho quyết định.
- [ ] Decision log, workstream board, timeline và lịch Comms đã được cập nhật.

### Khi khôi phục và bàn giao

- [ ] TL/Service Owner xác minh phục hồi kỹ thuật; nghiệp vụ xác minh các luồng quan trọng.
- [ ] IC chỉ chuyển resolved theo tiêu chí tổ chức, có bằng chứng và rủi ro tồn dư.
- [ ] Nhánh đang điều tra được đóng hoặc bàn giao với owner, link và câu hỏi còn mở.
- [ ] Handoff ghi rõ IC mới, trưởng nhánh mới, thay đổi đang chạy, approval và checkpoint.
- [ ] Comms thông báo tình trạng thật và phần tồn đọng có người tiếp tục xử lý.
- [ ] Bằng chứng và các điểm nghẽn điều phối được giữ lại cho postmortem/runbook.

## 17. Bài tập ứng dụng và gợi ý đánh giá

### Bài tập A — Chia nhánh không trùng lặp

API đăng nhập tăng lỗi 401 và 5xx sau release; cơ sở dữ liệu người dùng báo latency cao; đồng thời Support nhận phản ánh nhiều khách bị đăng xuất. Hãy đề xuất **ba hoặc bốn nhánh**, mỗi nhánh gồm owner, câu hỏi, nguồn metric, checkpoint, trigger báo ngay.

*Gợi ý:* App/Auth kiểm tra version và luồng token; DB kiểm tra query/cache/connection; Platform kiểm tra ingress/traffic; Support/Product xác minh hành trình đăng nhập. Giao một TL tổng hợp và IC điều phối. Tránh để cả App và Platform tự đổi routing.

### Bài tập B — Một IC nhưng nhiều quyết định chuyên môn

App Lead đề nghị rollback, DBA phản đối vì migration không tương thích, Business Owner muốn khôi phục ngay vì giao dịch tăng. Ai phải làm gì?

*Gợi ý:* IC đặt mục tiêu an toàn và mốc đánh giá; TL/DBA làm rõ rủi ro và lựa chọn thay thế; Business Owner định lượng tác động và tìm người có quyền chấp nhận rủi ro; Operator không chạy thao tác thiếu điều kiện; Comms không công bố rollback là quyết định đã thực hiện khi chưa có approval.

### Bài tập C — Fan-in có dữ liệu mâu thuẫn

Platform báo các node khỏe, App báo request timeout, DB báo connection wait tăng, Support báo lỗi chỉ ở thiết bị di động. Hãy liệt kê ba phép kiểm tra phân biệt và một bản tóm tắt checkpoint.

*Gợi ý:* So sánh metric theo client/version/vùng; trace end-to-end đến DB; correlation giữa pool wait và latency API; kiểm tra dữ liệu theo cùng cửa sổ thời gian. TL tổng hợp mức chắc chắn, IC chốt owner và checkpoint tiếp, không tự kết luận “mạng lỗi”.

### Bài tập D — Hai thay đổi song song

Một nhánh chuẩn bị rollback tại vùng A, nhánh khác định chuyển traffic sang vùng B cùng lúc. Có được làm song song không?

*Gợi ý:* Chỉ khi TL/chuyên gia xác minh độc lập thực sự, cách đo kết quả, khả năng rollback, tải vùng B, tính nhất quán dữ liệu và phê duyệt phù hợp. Nếu chưa rõ, IC điều phối thứ tự/giới hạn để giảm xung đột; operator readback và công khai thao tác. Không cho phép chỉ vì “hai đội đều sẵn sàng”.

### Bài tập E — Khi nào tách incident?

Trong lúc checkout bị lỗi do database, một lỗi DNS độc lập làm gián đoạn email marketing nhưng không ảnh hưởng thanh toán. Có nên dùng cùng một IC và cùng incident record?

*Gợi ý:* Đánh giá phạm vi, phụ thuộc, nguồn lực, mục tiêu recovery và stakeholder. Nếu độc lập, có thể tách hai incident có IC riêng. Nếu cùng một hạ tầng gây cả hai, có thể cần một major incident với các workstream rõ. Dù chọn cách nào, đừng để một incident có hai người cùng ra quyết định chỉ huy mà không có ranh giới.

### Bài tập F — Diễn tập 20 phút

Tạo nhóm giả lập gồm IC, TL tổng hợp, App Lead, DB Lead, Platform Lead, Payments/CS, Comms và Scribe. Người điều phối đưa ra các tín hiệu theo từng mốc:

1. Phút 0: lỗi checkout tăng đột biến nhưng chưa có root cause.
2. Phút 5: release mới trùng thời điểm lỗi; App muốn rollback.
3. Phút 8: DB cảnh báo schema không tương thích.
4. Phút 12: Payments phát hiện giao dịch trạng thái mơ hồ.
5. Phút 15: Platform báo có thể chuyển traffic nhưng vùng dự phòng gần giới hạn tải.
6. Phút 20: metric 5xx giảm, song queue lag vẫn cao.

Yêu cầu IC công bố một mục tiêu và checkpoint; TL giao bốn workstream; từng trưởng nhánh nộp báo cáo có bằng chứng; Scribe ghi decision log; Comms soạn bản cập nhật không khẳng định điều chưa xác minh. Kết thúc, đánh giá ai có quyền đề xuất, duyệt, thực thi, xác nhận và quyết định trạng thái.

## Ghi nhớ

**Một đầu mối chỉ huy không hạn chế điều tra song song; nó làm cho kết quả của nhiều nhánh hội tụ thành những quyết định nhất quán.** IC giữ mục tiêu, ưu tiên, nguồn lực, nhịp cập nhật và trách nhiệm điều phối. TL cùng các trưởng nhánh tạo bằng chứng, giải pháp và điều kiện kiểm chứng. Người phê duyệt và operator hành động theo quyền riêng; Communications Lead cùng Scribe duy trì thông tin có nguồn và lịch sử quyết định. Khi các nhánh có owner, phạm vi, checkpoint, đường chuyển cấp và cơ chế fan-in rõ ràng, đội ứng cứu có thể **điều tra nhanh, giảm tác động an toàn, xác nhận khôi phục thực chất và cải tiến qua postmortem không đổ lỗi**.
