# Vai trò người chỉ huy sự cố và phạm vi quyền điều phối

Trong một sự cố dịch vụ, nhiều kỹ sư có thể cùng tìm nguyên nhân nhưng **phải có một người chịu trách nhiệm điều phối toàn bộ hoạt động ứng cứu tại một thời điểm**. Người đó là **Incident Commander (IC, người chỉ huy sự cố)**. IC giữ cho nhóm thống nhất về mức độ ảnh hưởng, mục tiêu trước mắt, người phụ trách từng việc, quyết định tiếp theo và thông tin cần truyền đạt. IC không nhất thiết là người có chuyên môn kỹ thuật sâu nhất và không mặc nhiên có quyền thực hiện mọi thao tác trên môi trường production.

Bài học thuộc phần **Tổ chức chỉ huy** của quản lý sự cố DevOps/SRE: từ phát hiện, phân cấp ảnh hưởng, tổ chức ứng cứu, điều tra và giảm thiểu đến xác nhận khôi phục, truyền thông, postmortem không đổ lỗi và cải tiến runbook.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích trách nhiệm của IC và phân biệt **quyền điều phối ứng cứu** với **quyền phê duyệt hoặc thực thi thay đổi kỹ thuật**.
2. Phân công các vai trò trong nhóm ứng cứu, vận hành nhịp cập nhật, ghi nhận quyết định và chuyển giao chỉ huy rõ ràng.
3. Xác định khi nào IC có thể quyết định ngay, khi nào phải tham vấn hoặc chuyển cấp theo quy trình của tổ chức.
4. Điều phối một tình huống dịch vụ suy giảm từ lúc tuyên bố sự cố đến khi xác nhận khôi phục và bàn giao công việc sau sự cố.

## 1. Incident Commander chịu trách nhiệm về điều gì?

**Sự cố (incident)** là tình huống thực tế hoặc có khả năng ảnh hưởng đáng kể đến độ sẵn sàng, tính đúng đắn, hiệu năng hay an toàn của dịch vụ và cần hoạt động ứng cứu phối hợp. Cảnh báo tự động là tín hiệu để đánh giá; không phải cảnh báo nào cũng cần kích hoạt Incident Command. Ngưỡng tuyên bố sự cố và cấp độ nghiêm trọng (ví dụ SEV-1, SEV-2) phải lấy từ chính sách của tổ chức, không tự suy từ một con số dùng chung.

Khi sự cố được tuyên bố, IC trở thành **điểm chịu trách nhiệm cuối cùng cho tiến trình ứng cứu**: hiện trạng đã rõ chưa, mục tiêu ưu tiên là gì, ai đang làm gì, phương án giảm thiểu nào cần được đánh giá, ai cần biết, và điều kiện nào đủ để xác nhận phục hồi. Điều này khác với việc IC tự sửa lỗi: kỹ sư phụ trách kỹ thuật mới là người đánh giá và thực hiện giải pháp trong phạm vi quyền của họ.

IC thành công khi nhóm:

- Cùng nhìn vào một **nguồn thông tin chính**: mã sự cố, mức độ ảnh hưởng, kênh điều phối, trạng thái và nhật ký quyết định.
- Ưu tiên **an toàn và giảm tác động lên người dùng**, không bị cuốn vào việc tìm nguyên nhân gốc ngay trong lúc dịch vụ còn hỏng.
- Có **người phụ trách rõ ràng**, mốc cập nhật tiếp theo và tiêu chí kiểm chứng kết quả cho mỗi hành động.
- Biết **khi nào cần tăng viện, chuyển cấp, đổi chiến thuật hoặc bàn giao ca**.
- Chỉ tuyên bố đã khôi phục khi có bằng chứng từ chỉ số kỹ thuật **và** hành trình người dùng quan trọng.

> **Nguyên tắc:** IC sở hữu nhịp điều phối và quyết định ưu tiên ứng cứu; chủ sở hữu hệ thống và người có thẩm quyền vẫn chịu trách nhiệm chuyên môn, quyền truy cập, kiểm soát thay đổi và các phê duyệt bắt buộc.

## 2. Khi nào thiết lập quyền chỉ huy?

Quyền điều phối của IC là **vai trò vận hành tạm thời**. Vai trò này bắt đầu khi người có trách nhiệm tuyên bố hoặc tiếp nhận sự cố theo cơ chế trực vận hành; nó kết thúc khi sự cố được đóng hoặc được bàn giao bằng lời xác nhận rõ ràng. Chức danh quản lý thường ngày không tự động quyết định ai làm IC: tổ chức có thể chỉ định người trực on-call, Incident Manager hoặc người được đào tạo phù hợp.

Những dấu hiệu nên cân nhắc kích hoạt điều phối chính thức:

- Một luồng nghiệp vụ quan trọng (đăng nhập, thanh toán, tạo đơn, truy vấn dữ liệu) lỗi hàng loạt hoặc giảm chất lượng rõ rệt.
- Nhiều hệ thống, nhóm hoặc nhà cung cấp phụ thuộc bị ảnh hưởng; một người trực không thể tự phối hợp.
- Rủi ro vượt ngưỡng ảnh hưởng, thời gian hoặc bảo mật mà quy trình yêu cầu chuyển cấp.
- Có yêu cầu cập nhật định kỳ cho khách hàng, bộ phận hỗ trợ hoặc lãnh đạo.
- Các thay đổi đồng thời có nguy cơ làm tình hình khó kiểm soát và cần một người ưu tiên hóa.

Khi tiếp nhận, IC công khai ít nhất: **mã/kênh sự cố, cấp độ tạm thời, tác động đã biết, các vai trò đang giữ, mục tiêu gần nhất và giờ cập nhật kế tiếp**. Mức độ nghiêm trọng có thể được điều chỉnh khi bằng chứng thay đổi; mọi thay đổi cần được thông báo và ghi lại.

### Vòng đời chỉ huy

~~~mermaid
flowchart TD
    A["Cảnh báo hoặc báo cáo từ người dùng"] --> B["Xác minh tác động và kích hoạt ứng cứu"]
    B --> C["Chỉ định IC, lập kênh và phân vai"]
    C --> D["Đánh giá tác động, chọn mục tiêu giảm thiểu"]
    D --> E["Ủy quyền hành động và kiểm tra kết quả"]
    E --> F{"Dịch vụ đã đạt tiêu chí phục hồi?"}
    F -- "Chưa" --> D
    F -- "Rồi" --> G["Theo dõi ổn định và xác nhận"]
    G --> H["Kết thúc điều phối, bàn giao follow-up"]
    H --> I["Postmortem không đổ lỗi, cải tiến runbook"]
~~~

Sơ đồ là mô hình tham khảo. Tên trạng thái như *mitigating*, *monitoring*, *resolved* có thể khác nhau giữa các công cụ; ý nghĩa và điều kiện chuyển trạng thái mới là điều cần thống nhất.

## 3. Nhiệm vụ của IC qua từng giai đoạn

| Giai đoạn | IC cần bảo đảm | Bằng chứng hoặc đầu ra |
| --- | --- | --- |
| **Tiếp nhận và đánh giá** | Xác minh có tác động, khoanh vùng dịch vụ/người dùng, xác định mức độ tạm thời và triệu tập đúng người. | Mô tả tác động, thời điểm bắt đầu biết được, nguồn cảnh báo, SEV tạm thời. |
| **Thiết lập chỉ huy** | Tạo kênh/bridge, nêu rõ ai là IC, phân công technical lead, truyền thông, ghi chép; quyết định nhịp cập nhật. | Thông điệp mở sự cố, danh sách người phụ trách và giờ checkpoint. |
| **Điều phối điều tra** | Đặt câu hỏi ưu tiên, phân chia giả thuyết độc lập, tránh nhiều người chỉnh cùng một thành phần không có phối hợp. | Danh sách nhiệm vụ có owner và thời hạn đánh giá; timeline quan sát. |
| **Chọn hướng giảm thiểu** | So sánh rủi ro/phạm vi/khả năng hoàn tác; xin phê duyệt bắt buộc và công bố quyết định. | Nhật ký quyết định, người phê duyệt, kế hoạch rollback và tiêu chí thành công. |
| **Theo dõi khôi phục** | Yêu cầu xác nhận bằng telemetry và kiểm thử luồng người dùng; tiếp tục giám sát thời gian phù hợp. | Chỉ số trở lại ngưỡng chấp nhận, kết quả kiểm thử, còn tồn dư rủi ro hay không. |
| **Kết thúc hoặc bàn giao** | Thông báo trạng thái, xác nhận owner của việc còn lại, chuyển giao bằng chứng cho postmortem/runbook. | Thông báo cuối, timeline, handoff, follow-up có người và hạn xử lý. |

IC cần liên tục phân biệt ba câu hỏi:

- **Ta biết gì?** Quan sát có nguồn và thời điểm, ví dụ tỷ lệ HTTP 5xx tăng trên endpoint thanh toán từ 09:02.
- **Ta đang giả định gì?** Giả thuyết cần kiểm chứng, ví dụ thay đổi cấu hình vừa triển khai gây timeout.
- **Ta quyết định gì?** Hành động có người chịu trách nhiệm, thời điểm đánh giá lại và phương án quay lui.

Không biến một giả thuyết chưa kiểm chứng thành nguyên nhân khẳng định trong thông báo hoặc timeline.

## 4. Phạm vi quyền điều phối: IC có thể quyết định đến đâu?

### 4.1. Các quyết định điều phối thường thuộc IC

Trong phạm vi quy trình ứng cứu đã được tổ chức ủy quyền, IC thường có thể:

1. **Tuyên bố/kích hoạt và cập nhật trạng thái sự cố**, đề xuất hoặc xác lập SEV theo quy định, yêu cầu đánh giá lại khi tác động đổi.
2. **Triệu tập, phân vai, thay đổi phân công** giữa các nhóm on-call, chuyên gia ứng dụng, hạ tầng, cơ sở dữ liệu, bảo mật, hỗ trợ khách hàng.
3. **Đặt mục tiêu tức thời**, ví dụ “giảm lỗi checkout trước; điều tra root cause sau khi người dùng có thể giao dịch trở lại”.
4. **Ưu tiên và giới hạn công việc ứng cứu**, yêu cầu mỗi hướng điều tra có owner, deadline cho checkpoint, tránh thay đổi xung đột.
5. **Thiết lập nhịp truyền thông**, chỉ định đầu mối, yêu cầu cập nhật trạng thái và báo cáo rủi ro đúng giờ.
6. **Đề nghị đóng băng triển khai, điều phối rollback hoặc failover** theo quy trình change management và quyền thực thi có sẵn.
7. **Chuyển cấp, yêu cầu hỗ trợ**, đổi người phụ trách kỹ thuật hoặc bàn giao IC khi việc điều phối cần năng lực khác.
8. **Chuyển sang theo dõi và đóng sự cố** sau khi tiêu chí phục hồi được kiểm chứng theo quy trình.

Ví dụ: IC được quyền nói “ưu tiên khôi phục đọc dữ liệu; technical lead đánh giá phương án chuyển sang replica và phản hồi trong 5 phút”. Lệnh này **không đồng nghĩa** IC tự có quyền cấu hình replica, vượt qua quy trình chuyển đổi dữ liệu hoặc cấp quyền production cho người khác.

### 4.2. Những quyền IC không mặc nhiên có

Giữ vai trò IC **không tự cấp** các đặc quyền sau:

| Hành động | Ranh giới cần tôn trọng |
| --- | --- |
| Thay đổi production, xoá dữ liệu, đổi firewall, failover hoặc rollback | Người thực hiện phải có quyền kỹ thuật; các bước phê duyệt khẩn cấp, kiểm tra an toàn và giới hạn tác động vẫn áp dụng theo chính sách. |
| Vượt quyền truy cập, bỏ audit log hoặc chia sẻ bí mật | Không được suy ra ngoại lệ từ tình trạng khẩn cấp. Dùng đúng cơ chế truy cập khẩn cấp được tổ chức cấp và ghi vết. |
| Quyết định chấp nhận mất dữ liệu, sai lệch tài chính hay chi phí ngoài hạn mức | Cần chủ hệ thống, người có quyền chấp nhận rủi ro hoặc cấp phê duyệt được quy định. |
| Công bố nguyên nhân, cam kết bồi thường, phát ngôn pháp lý hoặc thông báo sự cố dữ liệu cá nhân | Phải phối hợp Communications, Security, Legal/Privacy và người có thẩm quyền phát ngôn. |
| Chỉ đạo bỏ qua tín hiệu an toàn/bảo mật để “khôi phục nhanh” | Phải cân nhắc rủi ro, kích hoạt quy trình bảo mật riêng và chuyển cấp khi cần. |
| Quy trách nhiệm cá nhân, áp dụng kỷ luật hoặc tuyên bố root cause trước khi điều tra | Không thuộc vai trò chỉ huy; hậu kiểm sử dụng cách tiếp cận postmortem không đổ lỗi. |

**Nếu chính sách tổ chức chưa xác định thẩm quyền cho một quyết định có tác động lớn**, IC cần ghi rõ người phê duyệt cần tìm, lập tức chuyển cấp và ưu tiên phương án an toàn, có thể hoàn tác, nằm trong quyền hiện có. Một sự cố nghi vấn rò rỉ dữ liệu hoặc bị xâm nhập còn cần kích hoạt quy trình Security Incident Response; IC vận hành không nên tự xử lý thay đầu mối bảo mật chuyên trách.

### 4.3. Bảng phân quyền quyết định tham khảo

Ký hiệu: **C** = chủ trì điều phối; **T** = chịu trách nhiệm chuyên môn/thực thi; **P** = phê duyệt theo chính sách; **H** = hỗ trợ/tham vấn. Đây là ví dụ để thiết kế runbook, không thay thế ma trận quyền thực tế.

| Quyết định hoặc công việc | IC | Technical Lead / người trực | Communications | Chủ hệ thống / cấp được ủy quyền |
| --- | --- | --- | --- | --- |
| Mở kênh, phân vai, đặt nhịp cập nhật | C | H | H | H |
| Phân tích triệu chứng và đề xuất phương án | C | T |  | H |
| Chọn ưu tiên giữa các hướng ứng cứu | C | H | H | H |
| Thực thi rollback/failover đã được cho phép | C | T |  | P nếu quy trình yêu cầu |
| Chấp thuận thay đổi rủi ro cao hoặc vượt hạn mức | H | H |  | P |
| Soạn và phát thông báo khách hàng | C | H | T | P nếu quy trình yêu cầu |
| Xác nhận hệ thống phục hồi về mặt kỹ thuật | C | T | H | H |
| Chuyển trạng thái resolved theo tiêu chí đã thống nhất | C | T | H | H |

Ở sự cố nhỏ, một người có thể tạm thời giữ nhiều vai, nhưng phải **nói rõ mình đang hành động với vai trò nào** và ưu tiên tách vai khi có thêm nhân lực. Không để “người làm nhanh nhất” tự trở thành người phê duyệt cho một quyết định mà chính sách yêu cầu độc lập.

## 5. Cấu trúc nhóm Incident Command và cách phân vai

| Vai trò | Trách nhiệm chính | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Incident Commander (IC)** | Chịu trách nhiệm cho kế hoạch ứng cứu tổng thể, thứ tự ưu tiên, phối hợp, escalations và trạng thái sự cố. | “Mục tiêu gần nhất, chủ việc và quyết định tiếp theo là gì?” |
| **Technical Lead (TL)** | Hướng dẫn phân tích kỹ thuật, đánh giá phương án, chia đầu việc kỹ thuật, xác minh tác động và rollback. | “Biện pháp nào an toàn nhất và chứng cứ nào xác nhận hiệu quả?” |
| **Operations/Execution Lead** (khi cần) | Điều phối thao tác hạ tầng hoặc thực thi trên nhiều hệ thống dưới sự thống nhất của TL và IC. | “Ai đang thay đổi gì, có xung đột không?” |
| **Communications Lead** | Thu thập thông tin đã xác nhận, chuẩn hóa thông điệp, cập nhật người nhận đúng kênh và thời gian. | “Ai cần biết điều gì và khi nào?” |
| **Scribe / Timeline Owner** | Ghi mốc thời gian, tác động, giả thuyết, quyết định, phê duyệt, kết quả và liên kết bằng chứng. | “Vì sao ta quyết định bước này vào lúc đó?” |
| **Liaison / Subject Matter Expert** | Kết nối hỗ trợ khách hàng, sản phẩm, nhà cung cấp, an ninh, pháp lý hoặc nhóm hệ thống liên quan. | “Nhóm bên ngoài cần cung cấp dữ kiện hay phê duyệt gì?” |

Không nhất thiết phải có đủ sáu người ngay từ đầu. Với sự cố nhỏ, IC + TL và một người vừa ghi timeline vừa truyền thông có thể đủ. Với sự cố lớn, IC nên **tránh trực tiếp nhập lệnh xử lý** để còn giữ cái nhìn tổng thể. Khi có nhiều nhánh xử lý, chia các nhóm theo mục tiêu hoặc thành phần, mỗi nhánh có một người đứng đầu báo cáo cho IC theo checkpoint.

### Cách giải quyết bất đồng

IC nên mời TL trình bày ngắn gọn các lựa chọn, ảnh hưởng, rủi ro và điều kiện quay lui. Nếu hai chuyên gia bất đồng, hãy yêu cầu dữ kiện phân biệt hoặc một thử nghiệm an toàn được giới hạn thời gian. IC quyết định **ưu tiên điều phối và thời điểm chuyển cấp**; quyết định chuyên môn cần người có thẩm quyền kỹ thuật hoặc phê duyệt theo chính sách. Tranh luận không được làm mất nhịp cập nhật và ghi nhận tác động người dùng.

## 6. Vòng lặp chỉ huy trong lúc sự cố đang diễn ra

IC có thể dùng chu kỳ ngắn, lặp lại theo mức độ nghiêm trọng. Chẳng hạn sự cố rất nghiêm trọng có checkpoint nội bộ khoảng 5–10 phút, cập nhật stakeholder khoảng 10–15 phút; khoảng thời gian cụ thể phải theo runbook và tình hình thực tế, không phải quy tắc cố định.

**Bước 1 — Đồng bộ thực trạng.** Nêu tác động hiện tại (ai, chức năng nào, bắt đầu khi nào), chỉ số đáng tin cậy, điều gì chưa biết và điểm thay đổi kể từ lần cập nhật trước. Đặc biệt phân biệt *dịch vụ đang ổn định* với *cảnh báo tạm im lặng*.

**Bước 2 — Chốt mục tiêu và ưu tiên.** Ví dụ “giảm tỷ lệ lỗi đăng nhập về ngưỡng vận hành” hoặc “cô lập tuyến lưu lượng lỗi để tránh lan rộng”. Đừng biến “tìm nguyên nhân gốc” thành điều kiện tiên quyết để khôi phục.

**Bước 3 — Giao việc có giới hạn.** Với mỗi việc, hỏi: ai làm, được phép làm gì, làm trong bao lâu, quan sát metric nào, tác động phụ là gì và kế hoạch hoàn tác ra sao?

**Bước 4 — Ra quyết định bằng bằng chứng.** So sánh phương án theo mức giảm tác động kỳ vọng, thời gian thực hiện, độ tin cậy, khả năng hoàn tác và rủi ro lan rộng. Nếu cần phê duyệt, chỉ rõ người phê duyệt và thời điểm cần trả lời.

**Bước 5 — Kiểm tra và cập nhật.** Nhận kết quả, loại bỏ giả thuyết không còn phù hợp, điều chỉnh kế hoạch và gửi cập nhật đúng hẹn kể cả khi chưa có tiến triển.

Một cấu trúc hỏi nhanh dành cho IC tại checkpoint:

~~~text
1. Tác động người dùng và số liệu hiện tại là gì?
2. Điều gì đã thay đổi từ checkpoint trước?
3. Các phương án giảm thiểu đang được ai đánh giá/thực hiện?
4. Nguy cơ hoặc quyền phê duyệt nào đang chặn chúng ta?
5. Chỉ số nào xác nhận thành công, lúc mấy giờ kiểm tra lại?
~~~

### Nhật ký quyết định

Để các ca trực sau hiểu bối cảnh, mỗi quyết định đáng kể nên ghi:

| Thời điểm | Quan sát / mục tiêu | Quyết định | Owner / phê duyệt | Tiêu chí và checkpoint |
| --- | --- | --- | --- | --- |
| 09:12 | Lỗi checkout tăng sau release; tác động trên hai vùng | Đề xuất rollback release vừa triển khai | TL thực thi; change owner phê duyệt theo quy trình | So sánh 5xx, p95 latency và tỉ lệ thanh toán thành công lúc 09:20 |
| 09:21 | 5xx đã giảm, còn một vùng lỗi | Giữ trạng thái mitigating; cô lập lỗi vùng còn lại | TL vùng phụ trách, IC điều phối | Kiểm tra lại 09:30 và cập nhật khách hàng |

Ghi nhận nguồn dashboard, link thay đổi, số ticket, mốc thời gian và người ra quyết định. Không đưa token, mật khẩu, dữ liệu cá nhân hoặc thông tin nhạy cảm vào kênh/ticket có phạm vi truy cập không phù hợp.

## 7. Truyền thông: IC chịu nhịp, Communications chịu thông điệp

IC xác định **ai cần được thông tin, nhịp cập nhật và những gì đã xác minh**. Communications Lead chuẩn bị và công bố ở đúng kênh, theo quy trình phê duyệt. Nguồn thông tin kỹ thuật đến từ TL và quan sát đã ghi nhận. Thông báo tốt phải giúp người đọc hiểu:

- **Trạng thái**: đang điều tra, đang giảm thiểu, theo dõi sau thay đổi hay đã xác nhận phục hồi.
- **Tác động**: chức năng/người dùng bị ảnh hưởng và khoảng thời gian đã xác minh, không nói quá những gì dữ kiện hỗ trợ.
- **Biện pháp đang làm**: hành động ở mức phù hợp với đối tượng nhận thông tin.
- **Lần cập nhật tiếp theo**: giờ hoặc điều kiện kích hoạt cập nhật sớm.
- **Mức chắc chắn**: không khẳng định root cause, ETA hoặc phạm vi dữ liệu khi chưa được xác nhận.

Ví dụ thông báo nội bộ:

~~~text
[INC-2026-042] SEV-2 (tạm thời) | 09:10
Tác động: lỗi checkout tăng từ khoảng 09:02; các API khác chưa thấy ảnh hưởng.
Đang làm: TL kiểm tra release gần nhất và chuẩn bị phương án rollback.
IC: Linh | TL: Nam | Comms: An | Timeline: trong kênh #inc-2026-042
Chưa xác minh nguyên nhân gốc hoặc thời gian khôi phục.
Cập nhật tiếp theo: 09:20, hoặc sớm hơn nếu có thay đổi đáng kể.
~~~

Ví dụ thông báo đối ngoại (nếu đã qua quy trình phê duyệt):

> Chúng tôi đang xử lý tình trạng một số giao dịch thanh toán không hoàn tất. Đội kỹ thuật đã xác định phạm vi ảnh hưởng ban đầu và đang triển khai biện pháp khôi phục. Chúng tôi sẽ cập nhật tiếp vào 09:30. Chúng tôi xin lỗi vì sự gián đoạn.

Nếu chưa có kết quả, vẫn cập nhật đúng hạn với tình trạng và hành động đang tiến hành. “Chưa xác định ETA” trung thực và hữu ích hơn một cam kết không có căn cứ. Với nghi vấn sự cố bảo mật hay dữ liệu cá nhân, phối hợp ngay với đầu mối Security/Privacy và quy trình truyền thông tương ứng.

## 8. Tình huống thực hành: lỗi thanh toán sau triển khai

*Tình huống giả định, số liệu và nhân sự chỉ để minh họa cách chỉ huy.*

09:02, hệ thống giám sát báo tỷ lệ HTTP 5xx ở API checkout tăng từ khoảng **0,2% lên 32%**. Nhóm hỗ trợ bắt đầu nhận phản ánh thanh toán không hoàn tất. Một release vừa được đẩy lên production. Chưa có đủ bằng chứng khẳng định release là nguyên nhân.

| Thời điểm | Hành động của IC và nhóm | Tại sao quan trọng |
| --- | --- | --- |
| **09:04** | On-call xác nhận tác động người dùng; IC mở INC-2026-042, đặt SEV-2 tạm thời theo giả định ngưỡng nội bộ, lập kênh và triệu tập TL, Communications, Scribe. | Một nguồn điều phối; cấp độ có thể nâng/hạ khi có dữ kiện. |
| **09:07** | IC ưu tiên khôi phục checkout, yêu cầu dừng các triển khai liên quan theo cơ chế change freeze của tổ chức; TL kiểm tra metric theo phiên bản và vùng. | Giảm biến số; tập trung tác động người dùng. |
| **09:12** | TL đề xuất rollback release gần nhất vì có tương quan thời gian và khả năng hoàn tác rõ; IC yêu cầu đánh giá dữ liệu, rủi ro và quyền phê duyệt. | Quyết định dựa trên bằng chứng; không mặc định IC là người được phép thay đổi production. |
| **09:15** | Người có thẩm quyền change khẩn cấp phê duyệt; người vận hành có quyền thực hiện rollback, Scribe ghi mốc và link thay đổi. | Trách nhiệm và vết kiểm toán rõ ràng. |
| **09:21** | 5xx giảm còn 0,3%; TL vẫn kiểm tra p95 latency và tỷ lệ giao dịch hoàn tất; IC giữ trạng thái *monitoring*, chưa đóng sự cố. | Một metric đẹp chưa đủ để xác nhận trải nghiệm người dùng. |
| **09:35** | Các chỉ số và giao dịch thử nghiệm ổn định trong khoảng theo dõi đã thống nhất; hỗ trợ khách hàng xác nhận phản ánh mới giảm. | Có nhiều nguồn chứng cứ phục hồi. |
| **09:40** | IC xác nhận điều kiện resolved, Comms gửi cập nhật, giao TL theo dõi rủi ro còn lại, đặt owner cho postmortem và cải tiến runbook. | Kết thúc ứng cứu có kiểm chứng và có người theo đuổi follow-up. |

Giả sử rollback **không cải thiện** sau checkpoint 09:21: IC không nên tiếp tục khẳng định release gây lỗi. TL cần đánh giá lại giả thuyết, IC chuyển hướng sang kiểm tra phụ thuộc thanh toán, lưu lượng theo vùng và lỗi cơ sở dữ liệu. Nếu xuất hiện dấu hiệu mất dữ liệu hoặc nghi vấn tấn công, IC kích hoạt escalations phù hợp ngay cả khi tỷ lệ lỗi đang giảm.

### Mẫu lời điều phối tại một checkpoint

~~~text
IC: Hiện checkout 5xx là 32%, ảnh hưởng thanh toán; chưa có ETA.
TL: Bản phát hành mới tương quan với thời điểm lỗi; rollback có thể hoàn tác.
IC: Cần xác nhận rủi ro với dữ liệu giao dịch và người phê duyệt trước 09:15.
TL: Tôi chịu trách nhiệm đánh giá; Ops thực thi khi được phê duyệt.
Comms: Tôi sẽ cập nhật tác động đã xác minh lúc 09:20, không nêu root cause.
Scribe: Đã ghi quyết định, owner, điều kiện thành công và mốc đánh giá lại.
IC: Mục tiêu sau rollback: 5xx và latency trở lại ngưỡng, giao dịch thử nghiệm thành công.
~~~

## 9. Chuyển giao chỉ huy và kết thúc sự cố

Khi IC hết ca, mất kết nối hoặc không còn phù hợp để điều phối, cần **handoff hai chiều**. Người bàn giao cung cấp trạng thái; người nhận đọc lại và công khai chấp nhận vai IC. Trong lúc chưa có xác nhận nhận bàn giao, không nên để kênh ứng cứu có hai IC cùng đưa mệnh lệnh hoặc không có ai chịu trách nhiệm.

Một handoff đủ dùng gồm:

~~~text
INCIDENT: [mã] | SEV: [mức hiện tại] | Trạng thái: [mitigating/monitoring/...]
Tác động và mốc bắt đầu: [...]
Điều đã xác minh: [...]
Giả thuyết chưa xác minh: [...]
Hành động đang chạy: [việc - owner - quyền/phê duyệt - checkpoint]
Rủi ro, blocker, phương án quay lui: [...]
Cập nhật stakeholder gần nhất / tiếp theo: [...]
Link timeline, dashboard, ticket, kênh điều phối: [...]
IC cũ: [...] | IC mới: [...] | Thời điểm nhận chỉ huy: [...]
Xác nhận của IC mới: "Tôi nhận vai IC từ [giờ]".
~~~

Trước khi tuyên bố resolved, IC nên yêu cầu TL và các đầu mối nghiệp vụ xác nhận:

1. Mức độ lỗi, latency, thông lượng và các tín hiệu liên quan trở về **ngưỡng chấp nhận** trong khoảng theo dõi phù hợp.
2. Các **luồng nghiệp vụ quan trọng** được kiểm thử; không chỉ dựa vào một cảnh báo tự tắt.
3. Không còn tác động người dùng đáng kể chưa được ghi nhận; rủi ro tồn dư được phân loại, giao owner và thông báo minh bạch.
4. Đã cập nhật incident record và stakeholder, có người chịu trách nhiệm theo dõi tiếp sau khi IC rút khỏi kênh.

**Resolved không đồng nghĩa root cause đã được chứng minh.** Việc phân tích nguyên nhân, điều kiện hệ thống, giả định sai và cơ hội cải tiến nằm trong postmortem không đổ lỗi sau khi dịch vụ ổn định. Timeline và nhật ký quyết định từ Scribe là đầu vào quan trọng cho bước này.

## 10. Những sai lệch thường gặp

| Sai lệch | Hệ quả | Cách IC điều chỉnh |
| --- | --- | --- |
| IC vừa debug sâu vừa giữ mọi quyết định | Bỏ lỡ nhịp cập nhật, tắc điều phối | Giao TL làm chủ kỹ thuật; IC duy trì góc nhìn tổng thể. |
| Nhiều người tự ra lệnh đổi production | Thay đổi chồng chéo, khó quy nguyên nhân hoặc rollback | Chỉ định một owner cho từng thao tác, yêu cầu thông báo trước/sau và ghi timeline. |
| Đợi có root cause mới giảm thiểu | Tăng thời gian ảnh hưởng người dùng | Đánh giá các biện pháp an toàn, có thể hoàn tác, theo quyền đã ủy quyền. |
| Nhầm quyền điều phối với quyền phê duyệt thay đổi | Tạo rủi ro bảo mật, dữ liệu và kiểm toán | Xác minh policy, quyền thực thi, approver; chuyển cấp khi vượt thẩm quyền. |
| Không có giờ cập nhật tiếp theo | Stakeholder phải hỏi lặp lại, gây gián đoạn điều tra | Chỉ định Communications và hẹn giờ cập nhật cụ thể. |
| Đóng sự cố khi alert hết đỏ | Bỏ sót giao dịch lỗi, khách hàng chưa hồi phục | Kiểm tra metric, hành trình người dùng và thời gian ổn định. |
| Bàn giao bằng một dòng “nhờ xử lý tiếp” | Mất giả thuyết, blocker và trách nhiệm | Dùng mẫu handoff, IC mới xác nhận nhận quyền chỉ huy. |
| Ghi “lỗi do người X triển khai” vào kết luận vội | Thiên lệch điều tra, gây tâm lý giấu lỗi | Tách quan sát khỏi kết luận; xây postmortem không đổ lỗi. |

## 11. Checklist thực hành cho Incident Commander

**Trong những phút đầu**

- [ ] Xác nhận tác động đã biết, mức độ nghiêm trọng tạm thời và người cần tham gia.
- [ ] Nêu rõ “Tôi là IC”, mã/kênh sự cố, giờ bắt đầu được biết và nguồn dữ liệu.
- [ ] Chỉ định TL, Communications, người ghi timeline; làm rõ vai kiêm nhiệm nếu thiếu người.
- [ ] Chốt mục tiêu trước mắt, owner cho từng hướng và checkpoint kế tiếp.
- [ ] Xem xét freeze các thay đổi liên quan theo quy trình để tránh nhiễu.

**Trong suốt quá trình ứng cứu**

- [ ] Phân biệt dữ kiện, giả thuyết và quyết định; cập nhật timeline.
- [ ] Đánh giá tác động, rủi ro, khả năng hoàn tác và quyền phê duyệt trước thay đổi.
- [ ] Yêu cầu kết quả thực tế ở mỗi checkpoint; đổi hướng hoặc escalations khi cần.
- [ ] Duy trì cập nhật đúng giờ, bao gồm cả khi chưa xác định nguyên nhân hoặc ETA.
- [ ] Theo dõi tải công việc, ca trực và sự cần thiết của handoff.

**Trước khi kết thúc**

- [ ] Có bằng chứng kỹ thuật và nghiệp vụ xác nhận khôi phục; ghi rõ phần chưa chắc chắn.
- [ ] Đã thông báo trạng thái và owner của rủi ro tồn dư.
- [ ] Timeline, link chứng cứ và các quyết định đã được lưu phục vụ postmortem.
- [ ] Có owner cho hành động phòng ngừa, cập nhật runbook và diễn tập lại kịch bản nếu cần.

### Tự áp dụng vào đội của bạn

Từ runbook/on-call policy của đội, hãy xác định cụ thể **ai có quyền tuyên bố incident**, **ai có quyền phê duyệt rollback khẩn cấp**, **ai được phát thông báo đối ngoại**, **ngưỡng escalations**, **nhịp cập nhật theo từng SEV** và **tiêu chí resolved**. Nếu một ô chưa có câu trả lời rõ, đó là lỗ hổng quy trình cần bổ sung trước khi diễn tập.

## Ghi nhớ

IC là người giữ cho **quy trình khôi phục có chủ đích, có người chịu trách nhiệm và có bằng chứng**, đặc biệt khi nhiều nhóm cùng xử lý dưới áp lực. Quyền của IC tập trung ở **điều phối, ưu tiên, thông tin và chuyển cấp**; quyền thực thi kỹ thuật, chấp nhận rủi ro và phê duyệt đặc biệt vẫn phải tuân theo chính sách. Một sự cố được chỉ huy tốt kết thúc bằng khôi phục đã xác minh, bàn giao rõ ràng và dữ liệu đủ tốt để học từ sự cố mà không đổ lỗi.
