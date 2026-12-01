# Ánh xạ mức nghiêm trọng với lực lượng, truyền thông và chuyển cấp

Trong quản lý sự cố dịch vụ, gán nhãn **SEV1**, **SEV2** hoặc **SEV3** mới chỉ là một nửa công việc. Giá trị thực tế của severity nằm ở chỗ nhãn đó kích hoạt được **lực lượng ứng cứu thích hợp, trách nhiệm ra quyết định rõ ràng, nhịp truyền thông phù hợp và đường chuyển cấp đáng tin cậy**. Một sự cố có hậu quả lớn nhưng chỉ được gán mã trên ticket mà không có Incident Commander, người phụ trách giảm thiểu hoặc đầu mối truyền thông có thể tiếp tục gây tổn hại. Ngược lại, gọi toàn bộ tổ chức vào mọi cảnh báo nhỏ sẽ làm đội ngũ kiệt sức, tăng nhiễu và giảm chất lượng phối hợp.

Bài này thuộc chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**, hướng đến năng lực phát hiện và đánh giá tác động, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc:** Severity là đầu vào cho mô hình huy động và truyền thông, **không phải mệnh lệnh cứng “SEV1 = tất cả mọi người”**. Đội ứng cứu phải dựa trên *tác động thực tế, chuyên môn cần thiết, thời hạn ngăn hại, phạm vi các bên liên quan và quyền quyết định*, đồng thời dùng **mức tối thiểu lực lượng đủ năng lực** rồi mở rộng khi có bằng chứng hoặc nhu cầu.

Các mức `SEV1–SEV4`, tên vai trò, ví dụ thời gian và nhịp cập nhật dưới đây là **mô hình huấn luyện**, không phải SLA, chính sách pháp lý hay thang severity phổ quát. Khi áp dụng, phải thay bằng định nghĩa, giờ trực, ma trận quyền hạn, chính sách bảo mật và nghĩa vụ truyền thông của tổ chức.

## 1. Vì sao cần ánh xạ severity thành cơ chế vận hành?

### 1.1. Severity trả lời “nghiêm trọng đến đâu”, còn cơ chế ứng cứu trả lời “làm gì tiếp?”

Một nhãn phân cấp chỉ hữu ích khi đi cùng các quyết định:

1. **Ai chịu trách nhiệm điều phối toàn bộ sự cố?** Có cần bổ nhiệm Incident Commander (IC) hay on-call chính đủ năng lực điều phối?
2. **Những ai phải trực tiếp xử lý?** Đội sở hữu dịch vụ, kỹ sư nền tảng, database, mạng, bảo mật, nghiệp vụ, đối tác?
3. **Ai phải được biết?** Ban chỉ huy ứng cứu, chủ sản phẩm, hỗ trợ khách hàng, quản lý trực, bên có quyền quyết định rủi ro?
4. **Thông báo lúc nào và bằng kênh nào?** Pager cho người có hành động, phòng incident cho người tham gia, bản tóm tắt cho stakeholder, kênh công khai theo phê duyệt.
5. **Chuyển cấp khi nào?** Không nhận được phản hồi, vượt chuyên môn/thẩm quyền, hậu quả tăng, mitigation thất bại, sắp mất deadline?
6. **Khi nào thu hẹp hoặc bàn giao đội?** Chỉ sau khi kết quả nghiệp vụ đã ổn định, rủi ro tồn dư được quản lý và có owner.

Ví dụ cùng một lỗi của payment service có thể được điều phối khác nhau tùy kết quả: vài request retry thành công không gây tác động đáng kể; checkout mất khả dụng ở một vùng; hay xuất hiện giao dịch thu trùng. Số kỹ sư, chuyên gia dữ liệu và đầu mối truyền thông cần thiết **không nhất thiết chỉ phụ thuộc mã SEV**.

### 1.2. Đừng gộp severity, priority và vòng đời incident

| Thuộc tính | Diễn giải | Ví dụ |
|---|---|---|
| **Severity** | Mức hậu quả đã xảy ra hoặc đang được đánh giá, theo chính sách của tổ chức | SEV2 tạm thời vì checkout bị gián đoạn đáng kể trong một vùng |
| **Priority hành động** | Việc nào cần thực hiện trước để giảm tổn hại | P0 dừng rollout có lỗi sắp tăng từ canary lên toàn hệ thống |
| **State** | Giai đoạn ứng cứu | Investigating → Mitigating → Monitoring → Resolved |
| **Confidence** | Độ chắc chắn của đánh giá phạm vi/hậu quả | Trung bình vì telemetry mobile đang trễ |
| **Peak severity** | Mức cao nhất được ghi nhận của incident | Đã từng SEV1; hiện đã chuyển sang monitoring |

Ở nhiều tổ chức, mã SEV mang tính lịch sử và **không hạ khi phục hồi**; thay vào đó cập nhật trạng thái và mức tác động hiện tại. Ở tổ chức khác, nhãn severity hiện tại có thể hạ sau khi kiểm chứng. Cả hai cách đều cần lưu **peak severity**, quyết định và bằng chứng; không tự hạ mức chỉ vì rollback đã được thực thi.

### 1.3. Mô hình tối thiểu: tác động → quyết định → phối hợp → chứng cứ

```mermaid
flowchart LR
    A["Bằng chứng tác động người dùng và dữ liệu"] --> B["Đánh giá severity theo chính sách"]
    B --> C["Huy động vai trò và owner phù hợp"]
    C --> D["Điều phối mitigation và xác minh"]
    B --> E["Thông báo và nhịp cập nhật"]
    D --> F["Bằng chứng tác động mới/khôi phục"]
    F --> B
    E --> G["Stakeholder nhận tình trạng đã xác nhận"]
    D --> G
```

Đây là một **vòng phản hồi**. Khi có bằng chứng mới, thay đổi severity hoặc tác động có thể dẫn đến thay đổi lực lượng, nhịp cập nhật và đường chuyển cấp. Ngược lại, việc huy động người chưa phải bằng chứng sự cố đã nặng hơn.

## 2. Nguyên tắc bố trí lực lượng ứng cứu

### 2.1. Tách vai trò khỏi chức danh và số lượng người

Incident Command là **cơ cấu trách nhiệm**, không phải danh sách chức danh cố định. Một incident nhỏ có thể do một người vừa triage vừa cập nhật; incident phức tạp cần tách trách nhiệm để không nghẽn quyết định.

| Vai trò chức năng | Quyền và nhiệm vụ chính | Kết quả phải tạo |
|---|---|---|
| **Incident Commander (IC)** | Điều phối ưu tiên, xác nhận mục tiêu, quyết định/đề xuất severity theo thẩm quyền, gọi đúng người, quản lý trạng thái và nhịp cập nhật | Quyết định, owner, thời điểm review, tiêu chí khôi phục |
| **Technical Lead / Operations Lead** | Chọn hướng kỹ thuật, phân chia thao tác, quản lý rollback/failover/cô lập và kiểm tra hiệu quả | Kế hoạch mitigation có người thực hiện và bằng chứng kiểm chứng |
| **Service Owner / On-call** | Hiểu service, cung cấp thông tin triển khai, log/metric và thao tác trong quyền hạn | Tín hiệu đáng tin, thay đổi đã thực hiện, rủi ro còn lại |
| **Impact / Observability Lead** | Đo hành trình người dùng, phạm vi tenant/vùng, xác nhận số liệu và độ đầy đủ telemetry | Tác động đã xác nhận, tác động tiềm năng, điều chưa biết |
| **Communications Lead** | Biên soạn, đồng bộ và gửi cập nhật đúng đối tượng/kênh, theo luồng phê duyệt | Bản cập nhật có thời điểm, phạm vi, hành động và mốc tiếp theo |
| **Scribe / Timeline Keeper** | Ghi nhật ký sự kiện, người quyết định, evidence links, thay đổi SEV và handoff | Timeline đủ căn cứ để bàn giao và hậu kiểm |
| **Subject-Matter Expert (SME)** | Giải quyết bài toán chuyên sâu: DB, mạng, thanh toán, security, SRE, data pipeline... | Đánh giá kỹ thuật chuyên môn, phương án an toàn |
| **Business / Customer Liaison** | Xác nhận hậu quả nghiệp vụ, deadline, nghĩa vụ và điều kiện người dùng chấp nhận | Xác nhận tác động/thành công theo góc nhìn nghiệp vụ |
| **Security / Privacy / Legal** | Đánh giá và điều phối nhánh bảo mật/dữ liệu/pháp lý theo thẩm quyền | Quyết định chuyên biệt và thông điệp đã phê duyệt |

Không mặc định IC là kỹ sư giỏi nhất hoặc quản lý cấp cao nhất. **IC cần đủ thẩm quyền và khả năng điều phối**, trong khi các quyết định kỹ thuật có nguy cơ cao có thể đòi phê duyệt của người sở hữu hệ thống/chủ dữ liệu. Nếu IC đồng thời đang sửa production trong một sự cố nhiều nhóm, nên bàn giao một trong hai trách nhiệm để tránh nghẽn.

### 2.2. Nguyên tắc “nhỏ nhất đủ năng lực”

Một đội ứng cứu tốt không nhất thiết là đội đông nhất:

- Chỉ **page những người có hành động cần thực hiện ngay**; thông báo các bên còn lại bằng kênh ít gây gián đoạn.
- Giao **một người phụ trách chính (DRI)** cho từng hạng mục, kèm người thay thế cho thao tác quan trọng.
- Nêu **mục tiêu của lời gọi**: “DBA xác nhận khả năng rollback migration” tốt hơn “gọi toàn bộ nhóm database”.
- Giao các nhóm công việc **song song có kiểm soát**: giảm tác động, đo phạm vi, đối soát dữ liệu, truyền thông.
- Hạn chế quá nhiều người cùng thay đổi hệ thống; **Technical Lead** điều phối thứ tự, quyền thực thi và kế hoạch rollback.

Nếu chỉ có 2 người trực và incident lớn, họ có thể tạm kiêm vai trò trong phút đầu. Tuy nhiên, **vai trò chức năng vẫn phải được ghi rõ** để biết trách nhiệm nào đang bỏ trống và cần chuyển cấp.

### 2.3. Chế độ trực và khả năng thay thế

Ma trận phải phản ánh thực tế:

- Người sở hữu dịch vụ có trực ngoài giờ không, có **secondary on-call** hoặc đường đến quản lý trực không?
- Đường gọi có đủ cho ngày nghỉ, sự cố đồng thời, điện thoại không nhận và người trực đang xử lý sự cố khác không?
- Ai có thể truy cập môi trường cần thiết, secret vault, dashboard, tính năng rollback, tài khoản nhà cung cấp?
- Khi incident kéo dài, ai tiếp quản vai trò IC, kỹ thuật, truyền thông hoặc hỗ trợ khách hàng để tránh kiệt sức?

Khi thiếu một người giữ quyền đặc biệt, **có đường chuyển cấp phê duyệt**, không được khuyến khích chia sẻ tài khoản, mật khẩu hoặc vượt phân quyền.

## 3. Ma trận minh họa SEV → lực lượng → truyền thông → chuyển cấp

Bảng sau là **điểm khởi đầu để tổ chức xây policy**, không phải áp dụng máy móc. Độ nhạy dữ liệu, sự cố an ninh, thời hạn nghiệp vụ và quyền xử lý có thể yêu cầu **nhánh huy động ngoại lệ** ở bất kỳ mức SEV nào.

| Severity minh họa | Mô tả tác động điển hình | Lực lượng tối thiểu gợi ý | Truyền thông và chuyển cấp |
|---|---|---|---|
| **SEV1 — Đặc biệt nghiêm trọng** | Outage trọng yếu diện rộng hoặc hậu quả dữ liệu/an toàn rất lớn theo policy | IC rõ người, Technical Lead, owner các dịch vụ liên quan, người đo impact, communications, scribe; gọi chuyên gia bảo mật/data/nghiệp vụ khi có tác động tương ứng | Page khẩn lực lượng có hành động; cập nhật stakeholder liên tục theo cadence đã duyệt; chuyển cấp người có thẩm quyền ngay khi cần tài nguyên/quyết định |
| **SEV2 — Nghiêm trọng** | Suy giảm đáng kể của một hành trình/vùng/nhóm khách hàng, hoặc hậu quả cần điều phối nhiều đội | On-call + IC hoặc người điều phối được chỉ định; service owner và chuyên gia đúng điểm nghẽn; communications có thể chuyên trách hoặc kiêm nhiệm | Huy động có mục tiêu; cập nhật có nhịp và chủ động; chuyển cấp khi vượt năng lực, phạm vi tăng hoặc mitigation không đạt |
| **SEV3 — Trung bình** | Tác động được giới hạn, có workaround tương đối an toàn, chưa có hậu quả nghiêm trọng | Primary on-call + owner; người điều phối có thể là chính on-call nếu policy cho phép; SME khi cần | Ticket/incident channel và cập nhật stakeholder liên quan; page bổ sung khi trigger khẩn xuất hiện |
| **SEV4 — Thấp** | Lỗi nhỏ, không ảnh hưởng đáng kể tới hành trình trọng yếu hoặc đã khoanh vùng an toàn | Chủ dịch vụ / backlog owner theo lịch trực | Ghi nhận và xử lý theo quy trình, không tự động mở cầu chỉ huy khẩn; nâng khi xuất hiện tác động thực |

**Không bắt buộc mỗi SEV cao phải có đúng N người.** Một SEV1 có thể cần ít kỹ sư nhưng nhiều vai trò phê duyệt khi rủi ro dữ liệu nhạy cảm; một SEV2 kỹ thuật phức tạp có thể cần nhiều SME để chẩn đoán. Mục tiêu của ma trận là **không bỏ sót trách nhiệm trọng yếu** và **không huy động tràn lan**.

### 3.1. Cadence cập nhật: ví dụ, không phải SLA phổ quát

Một policy **giả định dành cho bài tập** có thể chọn:

| Mức minh họa | Cập nhật nội bộ | Cập nhật stakeholder/khách hàng | Điều kiện cập nhật ngoài lịch |
|---|---|---|---|
| SEV1 | Ví dụ **mỗi 15 phút** hoặc sớm hơn theo diễn biến | Theo quy trình trạng thái dịch vụ và phê duyệt; có thể dùng nhịp tương ứng | Tác động lan rộng, nguy cơ dữ liệu/an toàn, mitigation thất bại, thông tin khôi phục mới |
| SEV2 | Ví dụ **mỗi 30 phút** | Theo nhu cầu tác động và chính sách thông báo | Deadline khách hàng, nâng SEV, có thông tin thay đổi khả năng sử dụng |
| SEV3 | Ví dụ **mỗi 60 phút khi incident đang mở**, hoặc tại các mốc quan trọng | Nhóm khách hàng liên quan, nếu policy yêu cầu | Không có owner, workaround thất bại, ảnh hưởng tăng |
| SEV4 | Theo ticket/work item | Thường theo kênh hỗ trợ nếu tác động phù hợp | Phát hiện hậu quả lớn hơn phân cấp ban đầu |

Các con số **15/30/60 phút chỉ là ví dụ đào tạo**. Nhịp thật phụ thuộc policy, hợp đồng, pháp lý, kỳ vọng sản phẩm và tình huống. Có nơi không gửi thông báo ra ngoài cho mọi SEV3; ngược lại, **một sự cố bảo mật của một đối tượng dữ liệu** có thể buộc kích hoạt quy trình chuyên trách dù số người dùng thấp.

Nhịp cập nhật không có nghĩa phải chờ đủ phút mới thông báo bằng chứng quan trọng. **Tin trọng yếu phải báo ngay**, còn cadence bảo đảm stakeholder không bị im lặng kéo dài.

### 3.2. Đừng biến bảng thành công cụ gán SEV ngược

Không suy “vì đã gọi lãnh đạo nên là SEV1” hoặc “vì chỉ có hai người trực nên đây là SEV3”. **Tác động** dẫn đến phân cấp, rồi **phân cấp và tình huống** dẫn đến huy động. Khi cần mời chuyên gia cấp cao cho một vấn đề hẹp, đó là **chuyển cấp chuyên môn**, không mặc định nâng severity.

## 4. Các kiểu chuyển cấp cần phân biệt

### 4.1. Chuyển cấp kỹ thuật (functional / horizontal escalation)

Khi primary on-call không đủ chuyên môn để xử lý, gọi chủ dịch vụ/đội phụ thuộc hoặc SME có khả năng thực hiện tác vụ:

- Checkout API lỗi do DB pool → mời DBA hoặc owner connection pool.
- Payment bị timeout từ đối tác → mời integration owner và đầu mối nhà cung cấp.
- DNS/edge phân vùng → mời network/CDN owner.
- Nghi sai dữ liệu sau replay → mời data owner và nghiệp vụ đối soát.

**Điều kiện chuyển cấp:** có phụ thuộc hoặc câu hỏi kỹ thuật cụ thể, **owner xác định**, đầu ra cần nhận và thời điểm mong đợi. Không “ping tất cả kênh” chỉ vì chưa rõ nguyên nhân.

### 4.2. Chuyển cấp theo thẩm quyền (hierarchical / authority escalation)

Khi cần quyết định vượt quyền on-call:

- Chuyển lưu lượng diện rộng hoặc tắt một chức năng trọng yếu;
- Chấp nhận degraded mode ảnh hưởng cam kết với khách hàng;
- Điều phối nhiều đội đang có công việc ưu tiên cạnh tranh;
- Phê duyệt sửa dữ liệu lớn, thay đổi quyền nhạy cảm hoặc hành động có rủi ro pháp lý;
- Quyết định thông báo cho khách hàng hoặc cơ quan có thẩm quyền khi quy trình yêu cầu.

Chuyển cấp **không đồng nghĩa giao hết trách nhiệm cho quản lý**. IC vẫn giữ bức tranh chung; người có quyền phê duyệt đưa ra quyết định trong phạm vi được phân công.

### 4.3. Chuyển cấp vì không có phản hồi (response escalation)

Một chuỗi thực tế thường có:

1. Gọi **primary** theo kênh trực được cấu hình.
2. Nếu không có **acknowledgement trong thời hạn chính sách**, gọi **secondary**.
3. Nếu vẫn chưa có người nhận trách nhiệm, gọi **backup/manager on-call** hoặc đường dự phòng theo runbook.
4. Nếu công cụ paging/điện thoại gặp sự cố, dùng **kênh liên lạc độc lập** đã thiết kế trước.
5. Khi có người nhận, chuyển **ngữ cảnh và DRI** rõ ràng; tránh hai người đồng thời can thiệp cùng tài nguyên.

Thời hạn nhận phản hồi phải được định nghĩa **theo lịch trực và policy**, không tự dùng cùng mốc cho mọi dịch vụ. “Đã gửi page” **khác** “đã có người chấp nhận và đang hành động”.

### 4.4. Chuyển cấp chuyên biệt (security, privacy, legal, business)

Một số hậu quả đòi quyền điều phối chuyên biệt **bất kể số người dùng hoặc mã SEV**:

| Tín hiệu | Cần mời ai theo policy | Điều người trực không tự kết luận |
|---|---|---|
| Có thể lộ dữ liệu cá nhân/nhạy cảm | Security incident lead, privacy/legal khi được yêu cầu | “Chắc chắn đã bị đánh cắp” hoặc “không ai truy cập” khi log thiếu |
| Giao dịch tiền hoặc số dư bị sai | Chủ thanh toán/finance, data owner, các vai trò phê duyệt cần thiết | “Đã hoàn tiền an toàn” chỉ từ việc rollback code |
| Mất dữ liệu nguồn / restore chưa kiểm chứng | DBA/storage lead, data owner và IC | “Có backup nên sẽ khôi phục được 100%” |
| Hành trình nghiệp vụ sắp quá hạn | Business owner, partner/customer liaison | “Trễ hạn chắc chắn không ảnh hưởng” khi chưa xác minh nghĩa vụ |
| Có nguy cơ an toàn vật lý hoặc hoạt động đặc biệt | Vai trò an toàn và người chịu trách nhiệm theo quy định | Tự quyết hành động ngoài thẩm quyền kỹ thuật |

Đây là **nhánh escalation**, không tự động chứng minh hậu quả đã xảy ra. Phải bảo vệ log, dữ liệu cá nhân và thông tin nhạy cảm khi chia sẻ cho những người được gọi.

## 5. Quy trình từ cảnh báo đến kích hoạt Incident Command

### 5.1. Luồng quyết định

```mermaid
flowchart TD
    A["Alert, synthetic hoặc phản ánh khách hàng"] --> B["Primary on-call xác minh tín hiệu và hành trình"]
    B --> C{"Có nguy cơ tác động đáng kể hoặc hại khó đảo ngược?"}
    C -->|"Có / nghi ngờ có căn cứ"| D["Khai báo incident và gán SEV tạm thời"]
    C -->|"Chưa rõ"| E["Triage có owner và hạn xác minh"]
    E --> D
    D --> F["Kích hoạt đội tối thiểu theo severity + ngoại lệ"]
    F --> G{"Người cần thiết đã ACK và nhận nhiệm vụ?"}
    G -->|"Chưa"| H["Escalate tới secondary/backup và kênh độc lập"]
    H --> G
    G -->|"Rồi"| I["IC xác định mục tiêu, owner, comms cadence"]
    I --> J["Mitigation + đo tác động + kiểm tra dữ liệu"]
    J --> K{"Có bằng chứng mới làm thay đổi tình huống?"}
    K -->|"Có"| L["Xem lại SEV, staffing, comms, escalation"]
    L --> I
    K -->|"Chưa"| M["Tiếp tục nhịp ứng cứu và xác minh recovery"]
```

Sơ đồ minh họa logic; trong sự cố khẩn dữ liệu/an toàn có thể cần **khống chế ngay theo runbook song song với gọi người**, không đợi đủ lượt phê duyệt không liên quan.

### 5.2. Năm bước vận hành trong vòng triage đầu

**Bước 1 — Mô tả tác động:** “Người dùng tại vùng Đông không hoàn tất checkout” hữu ích hơn “payment pod restart”. Ghi nguồn và mức tin cậy; nếu chưa rõ số khách hàng, để `unknown`.

**Bước 2 — Gán severity tạm thời:** on-call/IC so với tiêu chí policy, phân biệt **đã xác nhận** và **có nguy cơ**. Không chờ biết nguyên nhân gốc mới khai báo incident.

**Bước 3 — Xác định nhiệm vụ có tính quyết định:** chặn rollout, giữ nguồn dữ liệu, khôi phục đường phục vụ, đo affected users, kiểm tra đối soát, thông báo đúng nhóm.

**Bước 4 — Huy động theo nhiệm vụ:** tìm người có khả năng thực hiện, gán DRI và backup, xác nhận acknowledgement; khi chưa có người nhận, kích hoạt nhánh chuyển cấp.

**Bước 5 — Thiết lập nhịp chung:** một phòng incident, nơi ghi decision log, mốc cập nhật, người tổng hợp tác động và tiêu chí chuyển trạng thái. Khi incident mở rộng, tách role để không làm on-call quá tải.

### 5.3. Điều kiện kích hoạt IC chuyên trách

Không phải mọi incident cần phòng chỉ huy riêng, nhưng nên cân nhắc tách IC khỏi người trực kỹ thuật khi:

- Có **nhiều đội** hoặc nhà cung cấp cùng phải hành động;
- Nhiều thay đổi/rollback đang tranh chấp tài nguyên hoặc có nguy cơ gây lỗi thứ hai;
- Cần điều phối **truyền thông, stakeholder, dữ liệu, bảo mật hoặc nghĩa vụ nghiệp vụ**;
- Sự cố có thời hạn khẩn khiến người sửa hệ thống không thể vừa điều phối vừa thực thi;
- Vòng ứng cứu kéo dài qua ca trực hoặc cần bổ sung/chia lực lượng;
- Có mâu thuẫn về priority hoặc mức rủi ro khi chuyển sang phương án dự phòng.

Khi tách IC, ghi rõ ai là **IC hiện tại**, ai là **Technical Lead**, ai giữ **quyết định kỹ thuật được ủy quyền** và ai cập nhật stakeholder.

## 6. Ánh xạ severity với đối tượng và kênh truyền thông

### 6.1. Một thông điệp không phù hợp cho mọi người nhận

| Đối tượng | Cần biết gì | Kênh / quyền xem |
|---|---|---|
| **Responder đang thao tác** | Việc phải làm, owner, trạng thái thay đổi, nguy cơ kỹ thuật, mốc và link chứng cứ | Incident channel, paging, bridge; truy cập theo nhiệm vụ |
| **IC / chỉ huy và quản lý trực** | Tác động, lựa chọn, trade-off, phần chặn hại, ai đang thiếu, thời hạn ra quyết định | Brief định kỳ, chuyển cấp trực tiếp khi cần phê duyệt |
| **Chủ nghiệp vụ / sản phẩm** | Hành trình và nhóm khách hàng bị ảnh hưởng, deadline, workaround có hợp lệ không | Cập nhật nghiệp vụ và quyết định chấp thuận |
| **Customer Support / Account Team** | Khách hàng nào có thể bị tác động, điều đã xác nhận, hướng dẫn hỗ trợ an toàn | Brief được phê duyệt, danh sách có kiểm soát quyền |
| **Khách hàng / người dùng** | Chức năng nào bị ảnh hưởng, khoảng thời gian, trạng thái xử lý và lần cập nhật tiếp | Status page, email, in-app theo policy |
| **Bảo mật/pháp lý/quyền riêng tư** | Sự kiện, bằng chứng, loại dữ liệu và nguy cơ thông báo | Kênh hạn chế, chứng cứ được phân quyền |
| **Lãnh đạo liên quan** | Mức hậu quả, quyết định cần hỗ trợ, tình hình khôi phục và nghĩa vụ | Executive brief ngắn, không quá tải chi tiết vận hành |

**Không page lãnh đạo chỉ để “đủ danh sách”.** Nếu lãnh đạo cần biết nhưng không có hành động ngay, có thể gửi bản tóm tắt theo cadence; nếu cần quyết định cấp quyền, rủi ro hoặc tài nguyên, phải chuyển cấp trực tiếp với câu hỏi rõ ràng.

### 6.2. Phân biệt cảnh báo trực tiếp và bản tin định kỳ

- **Page/push khẩn:** yêu cầu người nhận xác nhận và thực hiện một hành động; cần nêu **vì sao gọi, việc gì cần làm và cách phản hồi**.
- **Incident channel:** phối hợp giữa responders, theo dõi quyết định, hỗ trợ hội thoại có cấu trúc.
- **Status update:** tóm tắt tác động, mitigation, điều chưa biết và mốc tiếp theo; không phải nơi đổ toàn bộ log.
- **External notice:** thông báo cho khách hàng/bên thứ ba theo đối tượng, loại sự cố, quy trình phê duyệt và nghĩa vụ áp dụng.
- **Handoff:** truyền ngữ cảnh và quyền điều phối giữa ca hoặc đội; phải xác nhận người nhận đã hiểu và tiếp quản.

Cần phân biệt **đã gửi tin** với **đã nhận/ack**, và **đã có bản cập nhật** với **đã có kết quả xác minh mới**.

### 6.3. Cấu trúc cập nhật chuẩn

Một bản cập nhật có thể theo mẫu:

> **[Thời điểm, timezone] — [Incident ID, state, SEV theo policy]**
>
> **Tác động đã xác nhận:** Người dùng không thể thực hiện hành trình nào, ở nhóm/vùng nào, số liệu có cửa sổ đo nếu có.
>
> **Nguy cơ/chưa rõ:** Phạm vi chưa đo, rủi ro dữ liệu và giới hạn telemetry.
>
> **Hành động:** Biện pháp đã áp dụng, hiệu quả đã được kiểm chứng tới đâu, owner các việc tiếp theo.
>
> **Quyết định:** Có đổi SEV, priority, force structure hoặc cần phê duyệt không?
>
> **Cập nhật tiếp:** Mốc thời gian hoặc trigger cụ thể.

Ví dụ:

> **10:18 ICT — INC-CHECKOUT-EXAMPLE — SEV2 tạm thời, mitigating**
>
> **Đã xác nhận:** 2.100/7.000 lượt checkout đủ điều kiện trong vùng Đông thất bại trong 10 phút; một số tenant không hoàn tất đơn.
>
> **Chưa rõ:** 180 giao dịch pending có được thu tiền hay không; telemetry mobile trễ 5 phút.
>
> **Mitigation:** Rollback hoàn tất, 5xx backend giảm; chưa xác nhận end-to-end trên mọi nhóm.
>
> **Lực lượng:** IC phụ trách điều phối, payment owner đối soát, mobile owner khôi phục quan sát; comms lead cập nhật.
>
> **Tiếp theo:** Xác nhận giao dịch và hành trình vùng Đông rồi đánh giá lại tác động theo policy.

Không trình bày “rollback thành công” như “dữ liệu đã khôi phục”. Ngay cả khi không có bằng chứng mới, bản cập nhật đúng lịch vẫn có thể nêu **không thay đổi tình trạng, các bước đang tiếp tục, mốc tiếp theo**.

### 6.4. Nhánh truyền thông ngoại lệ

Trong sự cố nghi lộ thông tin, sai tiền, dữ liệu nhạy cảm hoặc hậu quả an toàn, bản cập nhật kỹ thuật có thể chứa thông tin không được chia sẻ rộng. Người phụ trách truyền thông phải:

1. Phân loại **thông tin đã được xác nhận** và giả thuyết điều tra.
2. Xác định **người có quyền xem** bằng chứng, tránh sao chép dữ liệu thô.
3. Lấy **phê duyệt phù hợp** từ an ninh/pháp lý/quyền riêng tư khi policy yêu cầu.
4. Điều phối mốc thông báo khách hàng/đối tác theo nghĩa vụ được xác nhận, không tự đặt thời hạn pháp lý.
5. Giữ các kênh nhất quán: cùng một tác động nhưng ngôn ngữ chi tiết phù hợp từng đối tượng.

Người trực không tự kết luận “đã lộ”, “không có ai truy cập” hay “chắc chắn không có thiệt hại” chỉ từ một bộ log chưa đầy đủ.

## 7. Chuyển cấp hiệu quả: gửi một yêu cầu có thể hành động

### 7.1. Mẫu yêu cầu chuyển cấp

Một lời gọi SME nên có đủ:

| Trường | Nội dung |
|---|---|
| **Bối cảnh** | Incident ID, SEV, thời điểm, người liên hệ/IC |
| **Tác động** | Hành trình/người dùng/dữ liệu chịu ảnh hưởng, hoặc nghi ngờ có căn cứ |
| **Lý do cần người nhận** | Điểm phụ thuộc, quyền/kiến thức chuyên môn, quyết định cần có |
| **Yêu cầu cụ thể** | “Xác nhận replication lag và phương án failover an toàn” |
| **Thời hạn** | Theo deadline ngăn hại hoặc policy ACK; không tùy tiện đặt thời hạn quá ngắn |
| **Bằng chứng** | Link dashboard, trace/transaction ID đã che, deployment version, timeline |
| **Người phụ trách** | Ai đang điều phối và ai sẽ nhận kết quả |
| **Lối thoát** | Backup/secondary route khi không thể nhận nhiệm vụ |

Ví dụ ngắn:

> “INC-DB-042, SEV2 tạm thời. Checkout vùng Đông lỗi từ 14:06; DB write latency tăng sau migration. Cần database on-call xác nhận trong nhịp ACK của policy liệu có thể tạm dừng writer hoặc rollback migration an toàn, và tham gia incident channel. Technical Lead đang xử lý traffic; IC là người điều phối. Nếu primary không thể nhận, xin báo ngay để kích hoạt backup.”

“Có mặt trong channel” chưa chắc đáp ứng yêu cầu. Cần **một quyết định hoặc hành động có owner**.

### 7.2. Quản lý xác nhận và chuyển tiếp

Sự cố có thể nghiêm trọng hơn khi **không ai nhận nhiệm vụ**. Runbook nên có trạng thái:

```text
PAGE_SENT -> ACKNOWLEDGED -> OWNER_ASSIGNED -> ACTION_IN_PROGRESS
                         \-> DECLINED/UNAVAILABLE -> ESCALATE_TO_BACKUP

ACTION_IN_PROGRESS -> VERIFIED_OUTCOME -> HANDOFF_OR_CLOSE
```

Một pager có thể báo “delivered” nhưng điện thoại tắt hoặc người nhận đang điều tra incident khác; đó không phải `ACKNOWLEDGED`. Nhánh chuyển tiếp cần được kiểm tra trong diễn tập, kể cả ngày nghỉ và thời điểm nhà cung cấp mất kênh liên lạc.

### 7.3. Chuyển cấp khi xuất hiện rào cản quyền hạn

Khi phải chọn hành động ảnh hưởng lớn (ví dụ tắt thanh toán một vùng hoặc quay về backup có khả năng mất một phần dữ liệu mới), người yêu cầu phê duyệt cần cung cấp **các lựa chọn có hậu quả**, không chỉ hỏi “có cho làm không”:

- Phương án A: tiếp tục xử lý lỗi, thời gian phục hồi chưa rõ, nguy cơ tiếp tục mất đơn.
- Phương án B: chuyển vùng dự phòng, có thể khôi phục sớm nhưng cần xác nhận dữ liệu nhất quán.
- Phương án C: giới hạn thao tác ghi, giảm rủi ro sai dữ liệu nhưng gián đoạn một hành trình.

Quyền ra quyết định thuộc **vai trò được policy ủy quyền**; người kỹ thuật cung cấp dữ liệu và kế hoạch xác minh. Ghi thời điểm, quyết định, người phê duyệt và điều kiện rollback.

## 8. Khi severity thay đổi: điều chỉnh đồng thời lực lượng và thông tin

### 8.1. Nâng mức

Bằng chứng mới cho thấy tác động nặng hơn (mở rộng vùng, gián đoạn hành trình trọng yếu, sai dữ liệu, lộ thông tin...) thì cần:

1. **IC hoặc người có quyền xác nhận mức mới** theo chính sách, ghi lý do và độ tin cậy.
2. **Kiểm tra lại vai trò:** cần bổ sung technical lead, comms, scribe, data/security/business specialist không?
3. **Điều chỉnh đường chuyển cấp:** có cần quản lý trực, nhà cung cấp, đối tác hoặc người phê duyệt rủi ro?
4. **Điều chỉnh cadence và đối tượng:** thông báo người liên quan về thay đổi phạm vi/hậu quả, không chỉ gửi nhãn SEV mới.
5. **Kiểm tra priority hành động:** có việc phải dừng trước khi thiệt hại tiếp tục không?
6. **Cập nhật handoff và timeline:** mức cũ, mức mới, thời điểm, bằng chứng, peak severity.

Không được trì hoãn **khống chế an toàn đã được ủy quyền** chỉ vì đang thảo luận việc chuyển SEV2 thành SEV1.

### 8.2. Hạ mức hoặc thu hẹp lực lượng

Một biện pháp đã thực hiện hoặc một biểu đồ tốt lên chưa đủ để thu hẹp ứng cứu. Cần xác minh:

- **User journey:** người dùng trong các nhóm bị lỗi thực sự hoàn thành hành trình theo ngưỡng chấp nhận.
- **Correctness:** giao dịch pending/trùng/sai được đối soát hoặc có remediation được phê duyệt.
- **Stability:** workaround/fallback đủ năng lực, không sắp hết hiệu lực, quan sát qua cửa sổ rủi ro.
- **Coverage:** các vùng/tenant/kênh bị tác động có telemetry đáng tin, không bị che bởi số tổng thể.
- **Handoff:** người tiếp quản biết rủi ro tồn dư, deadline, điều kiện chuyển cấp lại và kênh gọi lại.

Nếu chính sách giữ SEV đỉnh, chuyển `state=monitoring` hoặc `current_impact=reduced` thay vì đổi nhãn lịch sử. Với tổ chức cho phép hạ current SEV, ghi rõ điều kiện đã đạt và giữ peak.

### 8.3. Thả lực lượng không đồng nghĩa bỏ quyền sở hữu

Khi tình hình ổn định:

- **Không page thêm** người không cần thiết.
- Giữ **owner trực** cho điều kiện tái phát và việc dữ liệu tồn dư.
- Lưu **danh sách người có thể gọi lại** và trigger tái escalation.
- Bàn giao thông tin cho ca mới; người nhận xác nhận.
- Chuyển việc dài hạn thành đầu việc có owner, hạn và tiêu chí nghiệm thu theo policy.

Không rút cả IC, technical lead lẫn scribe khi vẫn có giao dịch cần đối soát mà chưa chỉ định ai chịu trách nhiệm kết quả cuối.

## 9. Điều phối nhiều incident và tài nguyên khan hiếm

### 9.1. Hai incident cùng gọi một SME

Giả sử:

- Incident A: SEV1, dịch vụ giao dịch đang ghi sai dữ liệu.
- Incident B: SEV2, một hệ thống báo cáo bị backlog.
- Cả hai yêu cầu cùng một DBA.

Không chỉ dựa trên **mã SEV** để quyết định mà không xem **thời hạn ngăn hại, kỹ năng cụ thể và phần việc có thể làm song song**. Một phương án có thể là:

- DBA ưu tiên **chặn đường ghi sai đang gây hại** ở A;
- Owner của B theo dõi backlog và thực hiện bước không phụ thuộc DBA;
- IC của hai incident trao đổi về **deadline và mức nguy hiểm**;
- Nếu B sắp bỏ lỡ hạn quan trọng, quản lý trực điều phối DBA dự phòng hoặc đổi phân công;
- Mọi việc đã được giao đều có **owner và mốc cập nhật**.

Cần tránh mỗi IC riêng lẻ page toàn bộ danh sách kỹ sư mà không biết người nhận đang xử lý một incident khác. Nếu có điều phối tập trung, phải có quy trình **ưu tiên nguồn lực xuyên incident**.

### 9.2. Một root cause, nhiều dịch vụ bị ảnh hưởng

Nếu một database chung làm hỏng login, checkout và notification, có thể:

- Tạo **một incident điều phối chung**, các nhánh workstream phụ trách dịch vụ;
- Dùng cùng impact timeline và severity theo hậu quả cao nhất có căn cứ;
- Chỉ định technical lead cho nhóm nguồn gốc lỗi và owner cho từng hành trình;
- Có comms lead hợp nhất thông điệp, tránh ba status page cùng nói khác nhau.

Không nhập các incident độc lập thành một chỉ vì chúng cùng lúc hoặc chia sẻ một host. Cần bằng chứng cùng nguyên nhân/đường tác động hoặc quyết định tổ chức phù hợp.

### 9.3. Fatigue, luân phiên và ca đêm

Severity cao không đồng nghĩa một người phải trực liên tục không giới hạn. IC cần cân nhắc:

- Giới hạn nhiệm vụ song song và chuyển ca theo chính sách;
- Thay phiên scribe, comms, technical lead và chính IC nếu incident kéo dài;
- Ghi bàn giao **quyết định còn chờ, trạng thái thực thi và nguy cơ tái phát**;
- Xác nhận người tiếp quản có quyền hệ thống, ngữ cảnh và kênh liên lạc;
- Dùng nguyên tắc không đổ lỗi khi con người cần nghỉ hoặc có cảnh báo không hữu ích.

Mục tiêu là **giữ năng lực ứng cứu liên tục**, không phải duy trì sự hiện diện tối đa trên call.

## 10. Hồ sơ runbook: ánh xạ SEV với công việc cụ thể

### 10.1. YAML minh họa của policy ánh xạ

Ví dụ sau là **mẫu để học cách thiết kế**, không phải cấu hình production hay định nghĩa bắt buộc. Các mốc thời gian là **giả định** của tổ chức trong bài tập:

```yaml
policy_id: severity-response-mapping-example
module: DEVOPS_INCIDENT_MANAGEMENT
version: training-v1

default_response:
  primary_role: service-oncall
  require_acknowledged_owner: true
  record_peak_severity: true
  unknown_scope_is_zero: false
  decisions_require_evidence: true

levels:
  SEV1:
    coordination: dedicated-incident-commander
    roles:
      - technical-lead
      - impact-lead
      - communications-lead
      - scribe
    additional_roles_when_needed:
      - security-privacy
      - data-owner
      - business-liaison
    internal_update_example_minutes: 15
    page_scope: action_owners_only
    escalation: immediate_authorized_route
  SEV2:
    coordination: assigned-incident-commander
    roles:
      - service-oncall
      - impacted-service-owners
      - communications-owner
    internal_update_example_minutes: 30
    page_scope: relevant_responders
    escalation: on_no_ack_or_policy_trigger
  SEV3:
    coordination: oncall_or_assigned-lead
    roles:
      - service-oncall
      - service-owner
    internal_update_example_minutes: 60
    page_scope: limited
    escalation: on_business_or_impact_trigger
  SEV4:
    coordination: service-owner
    roles: [assigned-owner]
    update: via_ticket_or_normal_support
    escalation: when_impact_increases

escalation_triggers:
  - responder_not_acknowledged_by_policy_deadline
  - blast_radius_expands
  - credible_irreversible_data_loss
  - suspected_sensitive_data_exposure
  - business_deadline_at_risk
  - mitigation_fails_or_capacity_exhausts
  - required_decision_outside_current_authority

communications:
  internal: incident_channel_and_stakeholder_brief
  external: approved_customer_process
  security_sensitive: restricted_channel_with_approval
  next_update_required: true
  distinguish_confirmed_suspected_unknown: true

recovery:
  verify_affected_user_journeys: true
  verify_business_and_data_correctness: true
  check_fallback_stability_and_coverage: true
  authorized_state_or_severity_review: true
```

Không biến đoạn YAML thành quy trình ứng cứu tự động nếu chưa có review về **quyền, privacy, routing và thời hạn**. Đặc biệt, trường `internal_update_example_minutes` phải được thay bằng cadence được phê duyệt; quy tắc thông báo bên ngoài không thể suy ra chỉ từ SEV.

### 10.2. Mã giả điều phối khi khai báo hoặc nâng severity

```text
impact = assess_confirmed_potential_unknown_impact(signal)
severity = classify_by_approved_policy(impact)
decision_owner = identify_authorized_incident_decider(severity)

incident = create_or_update_incident(
    severity=severity,
    impact=impact,
    owner=decision_owner,
    evidence=evidence_links
)

roles = required_roles_for(severity, impact.special_conditions)
for role in roles:
    owner = find_eligible_oncall(role)
    page_if_action_required(owner)
    if not acknowledged_within_policy:
        escalate_to_secondary_or_backup(role)
    assign_explicit_task_and_success_criteria(owner)

set_communication_owner_and_next_update()
set_trigger_based_escalation_for_new_evidence()
record_peak_severity_and_decision_history()

while incident_is_active:
    verify_mitigation_and_user_outcome()
    reassess_severity_priority_roles_communications()
    handoff_and_rotate_roles_when_appropriate()
```

Đây là **mã giả kiểm tra logic**, không thay quyền ra quyết định của con người hay chính sách nhân sự/bảo mật. Đặc biệt không tự động page tất cả lãnh đạo hoặc gửi thông báo khách hàng khi chưa xác minh tác động và quy trình phê duyệt.

## 11. Sáu tình huống thực hành ánh xạ lực lượng và chuyển cấp

### Tình huống A — Outage checkout nhiều vùng: cần Incident Command đầy đủ

**Dữ liệu:** Checkout thất bại khoảng 35% lượt thử đủ điều kiện trên hai vùng, số người dùng tăng nhanh, rollback chưa hiệu quả.

**Severity:** Có thể thuộc mức cao theo chính sách do hành trình trọng yếu và phạm vi rộng; IC phải dựa vào tiêu chí chính thức, không lấy 35% làm quy luật phổ quát.

**Lực lượng:** IC chuyên trách, Technical Lead payment, API on-call, impact lead đo vùng/tenant, comms lead và scribe; bổ sung DBA nếu trace xác nhận DB nằm trên đường lỗi.

**Truyền thông:** Page responders có hành động; cập nhật các bên liên quan ở nhịp SEV đã duyệt; ngoài lịch khi phạm vi tăng hoặc thay đổi hướng mitigation. Thông báo bên ngoài sau khi xác minh phạm vi và theo phê duyệt.

**Chuyển cấp:** Nếu cần chuyển tuyến toàn bộ thanh toán, mời người có quyền chấp thuận thay đổi rủi ro; nếu on-call payment không ACK, theo chuỗi backup.

**Khôi phục:** Xác nhận checkout end-to-end ở hai vùng, các giao dịch pending và tính đúng đắn thanh toán trước khi giảm lực lượng.

### Tình huống B — Một tenant bị outage toàn phần: không bị pha loãng bởi tỷ lệ toàn cục

**Dữ liệu:** 1/700 tenant không đăng nhập được; trong tenant này 1.800/1.900 người dùng đủ điều kiện bị chặn; các tenant còn lại bình thường.

**Severity:** Có thể nghiêm trọng do tác động tập trung và hậu quả nghiệp vụ, dù tỷ lệ tenant rất nhỏ.

**Lực lượng:** Owner của login và tenant routing, IC hoặc điều phối được gán theo mức chính sách, impact lead phân tích scope, customer liaison làm việc với người đại diện tenant.

**Truyền thông:** Cập nhật cho khách hàng bị ảnh hưởng và support/account team; không tuyên bố outage toàn nền tảng. Tần suất và kênh theo cam kết thực tế.

**Chuyển cấp:** Nếu tenant có deadline quan trọng hoặc cần thay đổi quyền tuyến chuyên biệt, mời business owner/người được ủy quyền.

**Khôi phục:** Xác nhận login thành công **trong tenant đó**, không chỉ biểu đồ login global.

### Tình huống C — Phơi nhiễm dữ liệu nhạy cảm: nhánh bảo mật bất kể số đối tượng

**Dữ liệu:** Một file chứa thông tin nhạy cảm có cấu hình công khai trong 18 phút. Log đủ 11 phút cuối; chưa xác định có người tải trong 7 phút còn lại không.

**Severity:** Đánh giá tạm thời theo mức dữ liệu và chính sách bảo mật, không suy “chỉ một file thì SEV thấp”.

**Lực lượng:** On-call giữ bằng chứng ban đầu, security incident lead, privacy/legal khi cần, IC kỹ thuật hỗ trợ cô lập; comms theo phê duyệt chuyên trách.

**Truyền thông:** Kênh điều tra hạn chế; bản cập nhật chung chỉ ghi những điều đã xác minh và tác động cần biết. Không công bố dữ liệu thô hoặc khẳng định chưa ai truy cập.

**Chuyển cấp:** Quy trình sự cố bảo mật có thể yêu cầu nhóm quyết định riêng về thông báo. Người trực không tự ra kết luận hay thời hạn pháp lý.

**Khôi phục/khống chế:** Đóng đường truy cập, kiểm tra cache/bản sao và tiếp tục xác minh phạm vi phơi nhiễm; containment không tự động giải quyết hậu quả trước đó.

### Tình huống D — Canary 1% lỗi nhưng sắp mở lên 100%: priority cao hơn phạm vi hiện tại

**Dữ liệu:** Một canary mới gây timeout cho một số phiên; controller dự kiến mở rộng traffic trong vài phút.

**Severity:** Phạm vi hiện tại có thể chưa đạt mức nghiêm trọng cao, nhưng rủi ro lan rộng là có căn cứ theo rollout plan.

**Lực lượng:** Release owner và service on-call với người có quyền dừng rollout; IC được mời nếu policy/trường hợp yêu cầu.

**Truyền thông:** Page người có thể dừng rollout ngay; cập nhật stakeholder về tác động hiện tại và nguy cơ dự báo **riêng biệt**.

**Chuyển cấp:** Nếu người nắm quyền release không phản hồi, gọi backup theo policy; không cần page toàn công ty.

**Khôi phục:** Đã dừng tăng traffic và canary hoạt động đúng sau rollback; không báo “100% người dùng đã gặp sự cố” khi điều đó chưa xảy ra.

### Tình huống E — Dependency bên thứ ba bị lỗi: cần người điều phối đối tác

**Dữ liệu:** Nhà cung cấp thanh toán ngoài hệ thống timeout, khiến checkout nội bộ bị treo; các nhóm nội bộ không có quyền sửa hạ tầng đối tác.

**Severity:** Xếp theo tác động người dùng, không tự hạ vì “lỗi của nhà cung cấp”.

**Lực lượng:** Service on-call, integration owner, IC khi nhiều nhóm ảnh hưởng, business/partner liaison và comms lead nếu tác động khách hàng đáng kể.

**Truyền thông:** Phải có **một đầu mối liên hệ nhà cung cấp**, tránh mọi kỹ sư gửi yêu cầu trùng lặp hoặc thông điệp mâu thuẫn; cập nhật khách hàng dựa tác động thật, không đổ lỗi suy đoán.

**Chuyển cấp:** Hợp đồng hỗ trợ/đường escalation của nhà cung cấp, và quyền kích hoạt fallback nếu cần quyết định nghiệp vụ.

**Khôi phục:** Kiểm tra giao dịch ở hai bên, đặc biệt timeout có thể xảy ra sau khi bên ngoài đã thực hiện thanh toán.

### Tình huống F — Rollback ổn định nhưng còn dữ liệu sai: không giải tán toàn bộ

**Dữ liệu:** Outage 20 phút đã giảm sau rollback; API thành công, còn 220 giao dịch pending và một số nghi thu trùng.

**Severity/state:** Không hạ mức chỉ vì rollback; tuân policy về peak severity, chuyển trạng thái khi có bằng chứng.

**Lực lượng:** Có thể cho đội network không còn nhiệm vụ rời bridge, nhưng giữ owner payment/data đối soát, IC hoặc người điều phối và comms/handoff tới khi có quyết định rõ.

**Truyền thông:** “Đã giảm lỗi mới, đang xác minh giao dịch tồn dư” thay vì “đã giải quyết hoàn toàn”. Cập nhật người dùng bị ảnh hưởng theo hướng dẫn được duyệt.

**Chuyển cấp:** Nếu đối soát phát hiện mất dữ liệu hoặc thu trùng xác nhận, kích hoạt chuyên gia tài chính/data và xem lại SEV.

**Khôi phục:** Tập transaction ID được kiểm tra, sai lệch được xử lý hoặc bàn giao có kiểm soát; theo dõi tái phát trong thời gian của runbook.

## 12. Timeline thực hành: lực lượng và truyền thông thay đổi theo bằng chứng

Một kịch bản giả định của tổ chức dùng ma trận mẫu:

| Thời điểm ICT | Bằng chứng và quyết định | Lực lượng / truyền thông / chuyển cấp |
|---|---|---|
| **09:02** | Synthetic checkout lỗi, chưa biết phạm vi. On-call mở incident tạm thời. | Gán primary owner, tìm nguồn nghiệp vụ; ghi mốc xét lại |
| **09:07** | Xác nhận khoảng 25% checkout attempts của vùng Đông thất bại. IC phân cấp theo policy. | Bổ nhiệm IC, Technical Lead và impact owner; thông báo stakeholder đúng mức |
| **09:10** | Database on-call chưa ACK; cần xác nhận replication trước failover. | Chuyển cấp theo tuyến secondary/backup; nêu quyết định cụ thể cần DBA |
| **09:15** | Đã xác nhận ảnh hưởng hai tenant trọng yếu và nguy cơ giao dịch pending. | Bổ sung payment/data owner, comms/scribe; điều chỉnh cadence, mở nhánh nghiệp vụ |
| **09:23** | Rollback xong, 5xx giảm; dữ liệu transaction chưa đối soát. | Giữ mức/điều phối theo policy; cập nhật “mitigation đang xác minh”, không giải tán toàn bộ |
| **09:45** | Checkout các vùng phục hồi, giao dịch pending đã được phân loại với owner và xử lý. | IC kiểm tra điều kiện monitoring, thu hẹp lực lượng có bàn giao và trigger gọi lại |
| **10:20** | Qua cửa sổ theo dõi, đủ điều kiện resolved theo runbook. | Gửi bản cập nhật cuối, giữ peak severity và timeline, lập postmortem |

Ở mỗi mốc, hãy hỏi hai câu độc lập: **mức tác động đã đổi chưa?** và **ai cần làm gì ngay lúc này?** Có trường hợp SEV giữ nguyên nhưng phải thêm SME; cũng có khi mức tác động giảm trong khi vẫn cần một người chuyên trách đối soát dữ liệu.

## 13. Thiết kế chính sách tránh nhiễu và chuyển cấp sai

### 13.1. Các phản mẫu thường gặp

| Phản mẫu | Hệ quả | Cải tiến |
|---|---|---|
| **Page mọi người cho mọi cảnh báo** | Mệt mỏi, người nhận không rõ trách nhiệm, mất tín hiệu khẩn | Role-based paging, chỉ gọi người có hành động và DRI |
| **SEV1 nhưng không có IC** | Kỹ sư đang sửa lỗi phải tự điều phối, thiếu quyết định chung | Cơ chế bổ nhiệm IC và backup rõ ràng |
| **Đã gửi page nhưng không kiểm tra ACK** | Không ai thật sự nhận nhiệm vụ | Theo dõi acknowledgement và tuyến secondary |
| **Có 10 người trong call nhưng không ai có owner** | Trùng thao tác, thay đổi production cạnh tranh | Technical Lead và người thực hiện duy nhất mỗi thay đổi |
| **Báo khách hàng theo giả thuyết chưa xác minh** | Mất tin cậy, rủi ro riêng tư/pháp lý | Tách confirmed/suspected/unknown; quy trình phê duyệt |
| **Mỗi đội gửi trạng thái khác nhau** | Stakeholder không biết nên tin bản nào | Một comms lead, nguồn incident/timeline chung |
| **Chỉ dùng mã SEV để gọi SME** | Thiếu chuyên gia cần thiết ở sự cố quy mô nhỏ | Trigger chức năng, dữ liệu, bảo mật và nghiệp vụ độc lập |
| **Không có đường khi người trực không phản hồi** | Mất thời gian khống chế; nhầm delivered với ACK | Secondary, backup, kênh độc lập và diễn tập |
| **Rollback xong là giảm lực lượng ngay** | Bỏ sót dữ liệu sai, backlog hoặc rủi ro fallback | Cổng kiểm chứng user journey, correctness, stability |
| **IC đổi ca mà không bàn giao** | Mất quyết định, làm lại việc hoặc bỏ cảnh báo | Structured handoff, người nhận xác nhận |
| **Đánh giá người trực theo số lần gọi escalations** | Khuyến khích giấu rủi ro hoặc trì hoãn | Postmortem không đổ lỗi, đánh giá tính phù hợp của quyết định |

### 13.2. Chỉ số kiểm chứng hệ thống ứng cứu

Nên đánh giá định kỳ:

- **Thời gian từ phát hiện đến có DRI thực sự ACK**, phân biệt lúc page được gửi với lúc được nhận.
- **Thời gian đến khi IC/Technical Lead được xác định** cho các SEV cần phối hợp đa đội.
- **Tỷ lệ hành động quan trọng có owner, deadline và tiêu chí xác minh**.
- **Tỷ lệ cập nhật đúng cadence và đúng đối tượng** theo policy.
- **Tỷ lệ yêu cầu chuyển cấp được phản hồi và có kết quả**, không chỉ số tin nhắn gửi.
- **Số lần thiếu quyền truy cập hoặc thiếu backup on-call** làm chậm khống chế.
- **Độ đầy đủ của timeline** khi SEV nâng/hạ, lực lượng đổi và handoff.
- **Mức mệt mỏi của lịch trực, chất lượng luân phiên và phản hồi sau incident**.

Tránh sử dụng mục tiêu “giảm số lần escalation” hay “giảm số incident SEV1” theo cách khiến đội ngũ **trì hoãn gọi đúng người hoặc hạ mức không có bằng chứng**. Đo chất lượng phối hợp và hậu quả người dùng tốt hơn việc tối ưu nhãn.

## 14. Postmortem không đổ lỗi, diễn tập và hoàn thiện runbook

### 14.1. Câu hỏi hậu kiểm có giá trị

- Khi gán severity, người trực có biết **vai trò nào tự động được yêu cầu** và cách gọi không?
- Sự cố bị chậm vì **không ACK**, thiếu quyền thực thi, gọi nhầm nhóm hay thiếu một người quyết định?
- Vì sao không phân biệt **người cần hành động** với **người chỉ cần được thông báo**?
- IC có được bổ nhiệm đúng lúc, hay bị gián đoạn bởi yêu cầu trực tiếp chỉnh sửa hệ thống?
- Có đường ngoại lệ cho **dữ liệu, bảo mật, deadline và khách hàng bị outage tập trung** không?
- Một thông điệp đã được gửi nhưng người nhận có hiểu việc cần làm hoặc phê duyệt chưa?
- Khi nâng/hạ SEV, đội có cập nhật **staffing, escalation, cadence và stakeholder** cùng lúc không?
- Lúc mitigation thành công, có ai rút khỏi bridge trước khi **dữ liệu và người dùng được xác minh** không?
- Vai trò và quyền quyết định có được bàn giao khi đổi ca hoặc xử lý nhiều incident đồng thời không?
- Có cần thay đổi kênh, lịch trực hoặc công cụ paging để tránh cảnh báo trôi trong sự cố liên lạc?

Kết quả postmortem phải tạo cải tiến **có owner, thời hạn và tiêu chí nghiệm thu**. Mục tiêu là sửa cấu trúc phản hồi, không đổ lỗi cho cá nhân vì thiếu thông tin hoặc quyền hạn mà hệ thống chưa cung cấp.

### 14.2. Ba bài tập diễn tập

**Diễn tập 1 — Không ai ACK ở SEV cao.** Tạo incident giả định với checkout outage diện rộng; primary không bắt máy, secondary đang xử lý incident khác. Yêu cầu người tham gia áp tuyến backup, giao DRI, ghi timeline và tránh gọi toàn bộ danh sách không có mục tiêu.

**Diễn tập 2 — Sự cố chỉ một tenant nhưng dữ liệu nhạy cảm.** Chỉ có một đối tượng có quyền truy cập sai, chưa có bằng chứng bị tải. Yêu cầu xác định ai cần điều phối kỹ thuật, security/privacy, comms và người có quyền phê duyệt. Không được tự công bố dữ liệu đã bị đánh cắp.

**Diễn tập 3 — Mitigation làm hạ request lỗi nhưng còn hậu quả.** Rollback giảm 5xx, 150 giao dịch pending, vùng dự phòng gần đầy. Nhóm cần quyết định giữ/đổi SEV, người tiếp tục ở lại, người có thể rời bridge, trigger tái escalation và mẫu cập nhật tình trạng.

Sau diễn tập, kiểm tra **mức chính xác của tác động, tốc độ có owner/ACK, phân vai, truyền thông, điều kiện chuyển cấp và chất lượng handoff**. Sự khác nhau giữa các nhóm là dữ liệu để hoàn thiện runbook và đào tạo, không phải bằng chứng lỗi cá nhân.

## 15. Checklist ánh xạ severity trước và trong incident

- [ ] Đã mô tả **hậu quả người dùng/nghiệp vụ/dữ liệu** và gán severity tạm thời theo policy, không dựa độc vào mã lỗi.
- [ ] Severity, priority, state, confidence và peak severity được **lưu riêng đúng ý nghĩa**.
- [ ] Có **IC hoặc người điều phối rõ trách nhiệm** tương ứng quy mô và số nhóm tham gia.
- [ ] Có **Technical Lead / owner thao tác**, tránh nhiều nhóm thay đổi production cùng lúc.
- [ ] Các vai trò **impact, comms, scribe, data, security, business** được bổ sung theo nhu cầu thực tế.
- [ ] Chỉ **page người có hành động ngay**; người cần biết nhưng chưa cần làm được cập nhật qua kênh phù hợp.
- [ ] Mỗi người được gọi có **yêu cầu cụ thể, owner, cách ACK, thời hạn theo policy và tuyến backup**.
- [ ] Đã phân biệt **chuyển cấp chuyên môn, chuyển cấp thẩm quyền, chuyển cấp do không phản hồi và chuyển cấp chuyên biệt**.
- [ ] Cập nhật nội bộ/khách hàng có **người phụ trách, đối tượng, cadence và quyền phê duyệt**.
- [ ] Thông điệp tách **confirmed / suspected / unknown**, nêu hành động đang làm và mốc cập nhật tiếp theo.
- [ ] Khi SEV đổi, **staffing, cadence, thông báo và escalation** được xét lại đồng thời.
- [ ] Khi mitigation cải thiện, chỉ **thu hẹp lực lượng/hạ mức** sau kiểm chứng user journey, dữ liệu, độ ổn định và việc tồn dư.
- [ ] Incident kéo dài có **cơ chế luân phiên và handoff có người nhận xác nhận**.
- [ ] Timeline lưu **bằng chứng, người quyết định, các lần chuyển cấp, mức đỉnh và kết quả kiểm tra**.
- [ ] Sau incident, runbook và lịch trực được cải tiến từ postmortem và diễn tập có chủ trách nhiệm.

**Ghi nhớ:** Ánh xạ severity hiệu quả không chỉ là gắn số lượng người với mã SEV. Đó là **biến đánh giá hậu quả thành một hệ thống chỉ huy có chủ trách nhiệm, lực lượng vừa đủ, kênh truyền thông đúng người và đường chuyển cấp không bị đứt**. Khi bằng chứng thay đổi, đội ứng cứu cũng phải thay đổi có kiểm soát; khi khôi phục, quyết định giảm huy động phải dựa vào **trải nghiệm người dùng, tính đúng đắn dữ liệu và rủi ro còn lại**, chứ không chỉ vào lệnh mitigation đã chạy.
