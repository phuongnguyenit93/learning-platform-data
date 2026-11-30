# Ghi nhận timeline của sự cố

## 1. Mục tiêu bài học và bối cảnh

Khi xảy ra một sự cố liên quan đến dữ liệu cá nhân, đội ứng cứu thường phải trả lời nhiều câu hỏi trong điều kiện thông tin chưa đầy đủ: sự kiện bắt đầu từ khi nào, ai phát hiện, tài khoản nào bị ảnh hưởng, biện pháp ngăn chặn được áp dụng lúc nào, dữ liệu đã được truy cập hay bị xuất đi chưa, và quyết định thông báo được đưa ra trên cơ sở nào. **Timeline của sự cố** là bản ghi có cấu trúc giúp trả lời những câu hỏi đó bằng những mốc thời gian có nguồn và mức độ chắc chắn rõ ràng.

Trong chương **Sự cố và vi phạm dữ liệu** thuộc module **SECURITY_DATA_PROTECTION_PRIVACY**, timeline là một phần của bảo vệ quyền riêng tư trong suốt vòng đời dữ liệu cá nhân: từ xác định mục đích và thu thập tối thiểu, bảo mật khi sử dụng và chia sẻ, đến lưu giữ, xóa, minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư. Timeline tốt giúp điều tra đúng, giảm phạm vi ảnh hưởng, hỗ trợ quyết định ứng phó và chứng minh cách tổ chức đã hành động, nhưng **bản timeline cũng có thể chứa dữ liệu nhạy cảm** và cần được bảo vệ.

Sau bài học, người học có thể:

1. Phân biệt thời điểm **sự kiện thực sự xảy ra**, **được phát hiện**, **được ghi nhận** và **được xác minh**.
2. Thiết kế một dòng timeline có nguồn, bằng chứng, độ tin cậy, chủ sở hữu và liên kết tới quyết định xử lý.
3. Chuẩn hóa mốc thời gian giữa các hệ thống, nhận diện lệch đồng hồ, độ trễ ingestion và khoảng thời gian chưa xác định.
4. Xây dựng timeline theo các giai đoạn phát hiện, xác minh, ngăn chặn, đánh giá ảnh hưởng, thông báo, phục hồi và cải tiến.
5. Cập nhật phát hiện mới mà vẫn giữ lịch sử chỉnh sửa, tránh biến suy đoán thành sự thật.
6. Dùng timeline để hỗ trợ nghĩa vụ về thông báo vi phạm và thực thi quyền riêng tư **theo quy định áp dụng**, không tự suy ra một hạn cố định cho mọi sự cố.

## 2. Timeline sự cố khác gì nhật ký hệ thống?

**System log** là tập sự kiện do ứng dụng, hạ tầng và công cụ an ninh tạo ra. Log có thể rất chi tiết, không đồng bộ, trùng lặp và thiếu ngữ cảnh kinh doanh. **Incident timeline** là bản tổng hợp có chọn lọc, được điều tra viên gắn bằng chứng và giải thích: chuyện gì đã diễn ra, biết từ đâu, còn điểm nào chưa chắc chắn, tổ chức đã phản ứng như thế nào.

Ví dụ: hàng nghìn log HTTP có thể được rút gọn thành một sự kiện timeline: “Trong khoảng 08:01–08:05 UTC, một credential có dấu hiệu bị lộ được dùng để gọi API xuất dữ liệu từ mạng không quen thuộc; bằng chứng nằm tại EV-014 và EV-015; trạng thái đang xác minh nội dung được trả về”. Không nên đưa nguyên token, payload hay bản sao hồ sơ cá nhân vào dòng timeline.

| Đặc điểm | Log hoặc alert thô | Timeline điều tra |
| --- | --- | --- |
| Mục đích | Ghi sự kiện kỹ thuật; hỗ trợ tìm kiếm | Tái dựng trình tự, giải thích quyết định và hành động |
| Nguồn | Từng hệ thống phát sinh | Nhiều nguồn được đối chiếu |
| Độ chắc chắn | Có thể phản ánh quan sát đơn lẻ | Nêu rõ dữ kiện, giả thuyết và trạng thái xác minh |
| Thời gian | Timestamp theo nguồn, có thể lệch | Mốc được chuẩn hóa, kèm giờ gốc và độ bất định |
| Nội dung | Có thể chứa dữ liệu thô nhạy cảm | Tóm tắt tối thiểu và liên kết tới chứng cứ bảo vệ riêng |
| Người xem | Vận hành, SOC hoặc người được cấp quyền | Nhóm ứng cứu, quyền riêng tư, pháp lý và vai trò liên quan theo phạm vi |

Một dòng log không tự chứng minh một vi phạm dữ liệu đã xảy ra. Tương tự, một cảnh báo đầu tiên không nhất thiết là thời điểm kẻ tấn công bắt đầu hay thời điểm tổ chức có đủ căn cứ nhận biết vi phạm theo một quy định pháp lý. Timeline cần ghi **từng khái niệm thời gian một cách độc lập**.

## 3. Những mốc thời gian tuyệt đối không được đánh đồng

### 3.1. Các loại mốc phổ biến

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **event_time** | Thời điểm sự kiện kỹ thuật được cho là xảy ra tại nguồn | API gateway ghi nhận request đáng ngờ lúc 08:02 UTC |
| **first_suspected_time** | Thời điểm sớm nhất hiện được nghi là có hoạt động liên quan; có thể thay đổi sau điều tra | Điều tra phát hiện một request tương tự từ 07:51 UTC |
| **detected_at** | Thời điểm hệ thống hoặc người vận hành phát hiện dấu hiệu | SIEM phát cảnh báo lúc 08:11 UTC |
| **reported_at / received_at** | Thời điểm kênh tiếp nhận nhận được báo cáo | Nhóm hỗ trợ nhận ticket lúc 08:13 UTC |
| **acknowledged_at** | Thời điểm người trực hoặc đội ứng cứu xác nhận đã tiếp nhận | Người trực xác nhận lúc 08:16 UTC |
| **validated_at** | Thời điểm điều tra xác nhận một dữ kiện hoặc phạm vi cụ thể | Xác nhận token bị lạm dụng lúc 09:06 UTC |
| **contained_at** | Thời điểm một biện pháp ngăn chặn đã có hiệu lực được xác minh | Thu hồi credential có hiệu lực lúc 08:37 UTC |
| **decision_at** | Thời điểm quyết định quan trọng được đưa ra | Quyết định mở rộng điều tra sang kho dữ liệu phụ lúc 09:20 UTC |
| **notified_at** | Thời điểm thông báo thực sự được gửi hoặc cơ quan tiếp nhận xác nhận nhận được, tùy loại chứng cứ | Thông báo được gửi qua kênh chính thức lúc 12:05 UTC |
| **recorded_at** | Thời điểm người điều tra nhập hoặc cập nhật dòng timeline | Dòng về event 07:51 được thêm vào lúc 11:40 UTC |

Ví dụ, một request xảy ra lúc 07:51, hệ thống phát hiện lúc 08:11 và nhóm điều tra mới thêm dòng vào timeline lúc 11:40. Cả ba mốc đều có giá trị: **07:51 là giả thuyết thời điểm xảy ra**, **08:11 là thời điểm phát hiện** và **11:40 là thời điểm ghi nhận**. Không được thay đồng loạt thành 07:51 chỉ để dòng trông nhất quán.

### 3.2. Khi không biết chính xác thời điểm

Thời gian xảy ra có thể chỉ biết trong một **khoảng**. Ví dụ: giữa lần xác minh dữ liệu còn an toàn gần nhất lúc 02:00 và cảnh báo lúc 06:00. Hãy ghi **earliest_possible_time** và **latest_possible_time** hoặc giá trị “chưa biết”, kèm phương pháp xác định. Đừng tự chọn trung điểm và trình bày như giờ chính xác.

Cũng cần phân biệt:

- **Sự kiện khởi đầu:** quyền truy cập bị lộ hoặc cấu hình sai được triển khai.
- **Sự kiện truy cập dữ liệu:** truy vấn hoặc tải dữ liệu diễn ra.
- **Sự kiện tiết lộ/ảnh hưởng:** dữ liệu đã tới người nhận ngoài thẩm quyền hay chưa, có bằng chứng gì?
- **Sự kiện khắc phục:** hành động đã được thực hiện và hiệu lực được xác minh.

Một sự cố có thể có nhiều mốc bắt đầu theo các góc nhìn trên. Vì vậy các cụm như “incident started” phải kèm **định nghĩa** và độ tin cậy.

## 4. Chuẩn hóa thời gian giữa các nguồn

### 4.1. Lưu UTC và giữ dấu vết múi giờ ban đầu

Với dòng timeline, nên có thời điểm chuẩn ở **UTC theo ISO 8601**, ví dụ **2026-11-29T08:11:00Z**, cùng timestamp nguyên gốc nếu cần đối chiếu. Khi ghi giờ địa phương, dùng offset rõ ràng: **2026-11-29T15:11:00+07:00** là cùng một thời điểm với 08:11Z.

Tránh dòng như “08:11 sáng Chủ nhật” mà không ghi múi giờ, ngày và nguồn. Khi làm việc xuyên quốc gia, việc dùng giờ địa phương không kèm offset dễ dẫn đến sai thứ tự điều tra, đặc biệt ở khu vực có thay đổi giờ mùa hè.

### 4.2. Sai lệch đồng hồ và độ trễ truyền dữ liệu

Không được giả định mọi nguồn log có đồng hồ hoàn toàn chính xác. Những tình huống thường gặp:

- Máy chủ chưa đồng bộ thời gian, thiết bị mobile offline hoặc VM có đồng hồ lệch.
- Log agent gom theo batch nên **ingested_at** muộn hơn thời điểm sự kiện.
- Hàng đợi retry hoặc buffering khiến thứ tự nhận không giống thứ tự xảy ra.
- Một nguồn ghi thời gian UTC, nguồn khác ghi local time không có offset.
- Chỉ có timestamp tới đơn vị giây, dẫn đến nhiều sự kiện trùng mốc.
- Log được nhập thủ công vào ticket, ảnh chụp màn hình hoặc bản xuất CSV sau thời điểm gốc.

Nên lưu rõ **source_timestamp**, **time_zone_or_offset**, **normalized_time**, **ingested_at** và **clock_skew_assessment** khi những trường này ảnh hưởng kết luận. Nếu xác định nguồn lệch +3 phút so với đồng hồ chuẩn qua bằng chứng phù hợp, ghi nhận phép hiệu chỉnh như **một bước phân tích**, giữ nguyên giờ gốc để kiểm tra lại.

### 4.3. So sánh thứ tự có độ bất định

Nếu sự kiện A nằm trong khoảng **08:00–08:04** và sự kiện B là **08:02**, không thể tuyên bố chắc chắn A xảy ra trước B. Có thể dùng thêm request ID, sequence number, log tương quan, kết quả triển khai và dữ liệu từ nguồn đáng tin cậy để xác lập quan hệ nhân quả. Trong timeline, đánh dấu **thứ tự chưa chắc chắn** thay vì ép mọi dòng thành một chuỗi nhân quả giả.

Khi ghi mốc suy luận, nên diễn đạt: “dựa trên log nguồn S và sai lệch đồng hồ ước tính, sự kiện có thể xảy ra trong khoảng ...” chứ không biến kết quả ước tính thành timestamp tuyệt đối.

## 5. Cấu trúc một dòng timeline có thể kiểm chứng

Mỗi sự kiện timeline phải đủ rõ để một người điều tra khác hiểu và đối chiếu mà không phải xem dữ liệu nhạy cảm ngay trên bảng tổng hợp.

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| **incident_id** | Gắn dòng với vụ việc được quản lý | Dùng mã không chứa tên người bị ảnh hưởng. |
| **entry_id** | Định danh bất biến của dòng | Dùng để tham chiếu giữa báo cáo và các lần chỉnh sửa. |
| **category / phase** | Detection, investigation, containment, impact, notification, recovery, closure | Chọn theo danh mục thống nhất, không dùng category để khẳng định bằng chứng. |
| **event_time_start / event_time_end** | Mốc hoặc khoảng thời gian sự kiện được cho là diễn ra | Có thể chưa xác định; giữ offset hoặc nguồn gốc. |
| **detected_at / recorded_at** | Mốc phát hiện và mốc thêm vào timeline | Không thay cho event_time. |
| **summary** | Mô tả ngắn, không chứa payload cá nhân | Chỉ nêu sự kiện và hệ thống liên quan ở mức cần thiết. |
| **source_system** | Hệ thống/ticket/người quan sát cung cấp dữ kiện | Cho phép phân biệt bằng chứng trực tiếp với lời báo cáo. |
| **evidence_ref** | Mã tham chiếu chứng cứ bảo vệ riêng | Không nhúng file log thô, token hoặc danh sách người bị ảnh hưởng. |
| **classification / confidence** | FACT, INDICATION, HYPOTHESIS và mức độ tin cậy | Nêu rõ cái gì đã xác minh, cái gì mới nghi ngờ. |
| **analyst / owner** | Người chịu trách nhiệm ghi nhận, xác minh hoặc xử lý | Sử dụng tài khoản tổ chức theo quyền phù hợp. |
| **action / decision_ref** | Hành động, quyết định và căn cứ được phê duyệt | Liên kết tới ticket/biên bản để chứng minh vì sao hành động được thực hiện. |
| **status / version** | Đang mở, xác minh, bổ sung, bị thay thế; lịch sử chỉnh sửa | Không âm thầm ghi đè phiên bản cũ. |

**FACT** nên được hiểu là một dữ kiện có bằng chứng và phạm vi cụ thể: ví dụ **log ghi một request thành công**; chưa chắc chứng minh **con người thực sự đã đọc toàn bộ dữ liệu**. **HYPOTHESIS** thể hiện khả năng đang điều tra. **INDICATION** là tín hiệu nhưng chưa đủ để khẳng định kết luận cần chứng minh. Những từ này phải có định nghĩa nội bộ thống nhất.

### 5.1. Ví dụ JSON của một dòng timeline giả lập

~~~json
{
  "incident_id": "INC-EXAMPLE-2026-011",
  "entry_id": "TL-0007",
  "phase": "detection",
  "event_time_start": "2026-11-29T08:11:00Z",
  "event_time_end": null,
  "detected_at": "2026-11-29T08:11:00Z",
  "recorded_at": "2026-11-29T08:16:42Z",
  "source_system": "siem-alerts",
  "summary": "Cảnh báo truy cập API xuất dữ liệu từ phiên sử dụng credential bất thường",
  "evidence_ref": ["EV-014"],
  "classification": "FACT",
  "confidence": "HIGH",
  "owner_role": "incident-analyst",
  "decision_ref": null,
  "status": "CURRENT",
  "revision": 1
}
~~~

Đây là **dữ liệu giả lập phục vụ bài học**, không phải một sự cố thật. Giá trị FACT ở đây chỉ nói **cảnh báo đã được ghi nhận lúc 08:11**; chưa xác nhận dữ liệu đã bị trích xuất. Một dòng timeline khác sẽ ghi riêng kết luận điều tra về số bản ghi và rủi ro cho chủ thể dữ liệu.

### 5.2. Ghi nhận cả “điều chưa biết”

Một timeline có ích cũng ghi rõ câu hỏi chưa trả lời:

| Câu hỏi mở | Tại sao quan trọng? | Người phụ trách và bằng chứng cần bổ sung |
| --- | --- | --- |
| Credential bị lộ từ khi nào? | Xác định thời gian phơi lộ, cửa sổ truy cập | Đội identity đối chiếu audit log và thay đổi quyền |
| API đã trả bao nhiêu hồ sơ? | Ước lượng quy mô ảnh hưởng | Đội dữ liệu đối chiếu gateway, DB audit và chính sách lưu log |
| Nội dung có tới thiết bị/tài khoản ngoài thẩm quyền không? | Phân biệt truy vấn, truy cập, tiết lộ | Ứng cứu và quyền riêng tư đối chiếu bằng chứng |
| Có bản sao ở vendor hoặc export không? | Xác định nơi cần ngăn chặn và thu hồi | Owner dịch vụ và đối tác theo kênh quản trị |
| Biện pháp khóa có hiệu lực với phiên đã cấp trước đó không? | Đánh giá containment thực tế | Đội xác thực kiểm tra phiên/token và thử kiểm soát an toàn |

Đặt trạng thái **UNKNOWN / INVESTIGATING** là chính xác hơn điền “không có” khi chưa được kiểm tra.

## 6. Nguồn bằng chứng và tính toàn vẹn của timeline

Một timeline thường tổng hợp từ: audit log, IAM, API gateway, proxy, WAF, database, object storage, queue, CI/CD, cloud control plane, EDR, SIEM, APM, ticket, phản ánh của người dùng và thông tin từ nhà cung cấp.

### 6.1. Phân biệt bằng chứng trực tiếp và tường thuật

- **Bằng chứng kỹ thuật trực tiếp:** log/sự kiện có nguồn phát xác định, định dạng và trạng thái lưu giữ kiểm chứng được.
- **Bằng chứng gián tiếp:** thống kê suy ra từ nhiều nguồn, ảnh chụp màn hình, trạng thái dashboard hoặc log được tổng hợp lại.
- **Lời báo cáo:** người dùng nói nhìn thấy dữ liệu lạ, nhà cung cấp mô tả một dấu hiệu hoặc nhóm hỗ trợ báo qua điện thoại.
- **Kết luận phân tích:** liên kết các dữ kiện, giải thích giả thuyết và giới hạn của nó.

Khi đưa lời kể vào timeline, ghi **ai báo, kênh tiếp nhận, lúc nhận**, sau đó bổ sung mốc xảy ra mà người báo mô tả nếu có. Đừng lấy mốc người báo “ước chừng tối qua” làm giờ xảy ra chính xác.

### 6.2. Liên kết chứng cứ thay vì sao chép nội dung nhạy cảm

Bằng chứng thô được lưu tại nơi có quyền truy cập phù hợp. Timeline chỉ cần mã tham chiếu như **EV-014**, vị trí lưu trong hệ thống chứng cứ và mô tả tối thiểu. Không dán **access token, mật khẩu, request body chứa dữ liệu cá nhân, ảnh giấy tờ, nội dung y tế hoặc danh sách nạn nhân** trực tiếp vào timeline chung.

Ở những trường hợp cần bảo đảm tính toàn vẹn, quy trình chứng cứ nên quản lý:

1. **Nguồn và thời điểm thu thập**: hệ thống, phương thức trích xuất và người thực hiện có thẩm quyền.
2. **Hash kiểm tra toàn vẹn** của bản chứng cứ được bảo quản, kèm thuật toán và thời điểm tạo.
3. **Chain of custody**: ai tiếp nhận, truy cập, sao chép hoặc chuyển giao, với mục đích gì.
4. **Phân quyền và thời hạn lưu**: bảo vệ dữ liệu cá nhân, log và nội dung nhạy cảm trong bằng chứng.
5. **Bản dùng để phân tích**: tách khỏi bản gốc được bảo quản; thao tác chuyển đổi phải có dấu vết.

Một giá trị hash giúp phát hiện thay đổi nội dung được băm, nhưng không tự chứng minh nguồn log là chính xác hoặc máy chủ đã không bị xâm nhập. Cần đối chiếu nguồn và đánh giá mức độ tin cậy độc lập.

### 6.3. Không sửa ngược lịch sử để timeline “đẹp hơn”

Timeline sẽ phát triển khi có chứng cứ mới. Nếu ban đầu ghi “sự kiện đầu tiên 08:02” nhưng sau đó tìm thấy request từ 07:51, **thêm bản cập nhật có lý do và chứng cứ**, đánh dấu kết luận cũ được thay thế. Giữ dấu vết người sửa, thời điểm sửa và giá trị cũ. Tránh xóa dòng đã dùng làm cơ sở cho quyết định quan trọng.

Những dòng trùng nhau từ nhiều hệ thống có thể được **liên kết** thành một nhóm tương quan, nhưng vẫn phải giữ tham chiếu chứng cứ nguồn. Không trộn lẫn các hành động độc lập chỉ vì chúng có cùng request ID hoặc timestamp.

## 7. Quy trình tạo timeline trong lúc ứng cứu

~~~mermaid
flowchart TD
    A[Tiếp nhận tín hiệu hoặc báo cáo] --> B[Ghi mốc nhận, nguồn và trạng thái ban đầu]
    B --> C[Phân công incident owner và bảo vệ chứng cứ]
    C --> D[Xác minh dữ kiện, chuẩn hóa thời gian]
    D --> E[Đánh giá phạm vi ảnh hưởng và rủi ro dữ liệu cá nhân]
    E --> F[Ngăn chặn, khôi phục và ghi hiệu lực từng hành động]
    E --> G[Đánh giá nghĩa vụ thông báo theo luật và vai trò]
    F --> H[Cập nhật timeline với chứng cứ mới]
    G --> H
    H --> I{Còn giả thuyết hoặc sự kiện chưa xác minh?}
    I -- Có --> D
    I -- Không --> J[Đối soát, đóng và rút kinh nghiệm]
~~~

### Bước 1 — Khởi tạo hồ sơ sự cố ngay khi có tín hiệu đáng xem xét

Tạo **incident_id**, ghi nguồn báo cáo, **received_at**, người nhận, hệ thống và loại dữ liệu có thể liên quan, cùng mức độ ưu tiên sơ bộ. Nếu chưa rõ đó có phải vi phạm dữ liệu cá nhân, mô tả là **nghi vấn**; không chờ kết luận cuối cùng mới ghi nhận lúc tiếp nhận.

Các quyết định khẩn cấp như hạn chế token, cách ly hệ thống hoặc giữ log phải được thực hiện theo playbook có thẩm quyền. Không trì hoãn ngăn chặn chỉ để hoàn thành một bảng timeline đẹp.

### Bước 2 — Cố định các mốc ban đầu và bảo quản nguồn

Lưu dấu hiệu ban đầu ở nơi có quyền; lập tham chiếu cho alert, ticket, log và cấu hình liên quan. Ghi thời gian hệ thống, thời gian ingestion và offset. Nếu có yêu cầu bảo quản chứng cứ, chuyển qua quy trình liên quan; không xóa bản gốc hoặc thay retention tùy ý.

### Bước 3 — Dựng tuyến sự kiện và tuyến hành động

Nên xem timeline theo **hai luồng bổ sung**:

- **Diễn biến hệ thống / tác nhân:** thay đổi cấu hình, sự kiện truy cập, xuất dữ liệu, thao tác bất thường, điểm kết thúc truy cập.
- **Phản ứng của tổ chức:** nhận cảnh báo, phân công, xác minh, ngăn chặn, đánh giá quyền riêng tư, thông báo, khôi phục và rà soát.

Hai luồng có thể nằm trong cùng bảng nhưng trường **phase/category** phải đủ rõ. Chẳng hạn “phát hiện 08:11” không phải “ngăn chặn 08:11”; “gửi lệnh thu hồi 08:31” cũng chưa phải “thu hồi có hiệu lực 08:37”.

### Bước 4 — Ghi nhận giả thuyết, điểm chưa rõ và mức tin cậy

Đối chiếu nhiều nguồn khi có thể. Phân biệt:

- **OBSERVED FACT:** nguồn phát đã ghi điều gì?
- **INFERENCE:** kết luận nào rút ra từ nguồn, có giả định gì?
- **OPEN QUESTION:** còn thiếu chứng cứ gì để xác minh?
- **DECISION/ACTION:** tổ chức đã quyết định hoặc thực hiện gì, ai phê duyệt?

Hạn chế dùng ngôn ngữ kết luận như “dữ liệu đã bị đánh cắp” khi mới xác nhận một HTTP 200. Có thể ghi “API trả HTTP 200 đối với yêu cầu đáng ngờ; đang xác minh lượng dữ liệu và điểm nhận”.

### Bước 5 — Đánh giá phạm vi dữ liệu cá nhân

Cần cập nhật **loại dữ liệu**, hệ thống, nhóm chủ thể dữ liệu, quy mô ước tính, mức độ nhạy cảm, người/đơn vị có thể đã nhận, các biện pháp bảo vệ đang có (ví dụ mã hóa hoặc giới hạn truy cập) và khả năng gây thiệt hại. Mỗi con số nên có **nguồn, thời điểm ước tính và khoảng bất định**.

Ví dụ: “ước tính 120–180 tài khoản trong một tập API được gọi”, không đồng nghĩa “120–180 cá nhân chắc chắn bị lộ đầy đủ dữ liệu”. Khi có kết quả đối soát, ghi phiên bản cập nhật và lý do chênh lệch.

### Bước 6 — Ghi quyết định và thời điểm biện pháp có hiệu lực

Mỗi hành động cần phân biệt:

| Mốc | Ví dụ câu ghi |
| --- | --- |
| **requested_at** | 08:31 UTC — Incident commander yêu cầu thu hồi credential |
| **started_at** | 08:33 UTC — Dịch vụ IAM bắt đầu cập nhật quyền |
| **completed_at** | 08:35 UTC — Hệ thống xác nhận lệnh đã hoàn thành |
| **verified_effective_at** | 08:37 UTC — Kiểm tra sau thay đổi xác nhận phiên liên quan không còn truy cập được |

Chỉ dùng **verified_effective_at** khi có bằng chứng phù hợp. Nếu không có, ghi “chưa xác minh” để đội điều tra biết vẫn còn rủi ro.

### Bước 7 — Cập nhật đều đặn và đối soát trước khi kết thúc

Chọn nhịp cập nhật phù hợp mức độ sự cố và quy trình tổ chức; khi có quyết định quan trọng hoặc chứng cứ mới phải ghi ngay. Trước khi đóng, đối soát mốc thời gian, nguồn, thay đổi trạng thái, quyết định thông báo, bước khôi phục và nhiệm vụ hậu sự cố. Những khoảng thời gian không có dữ liệu phải được mô tả là **thiếu quan sát**, không tự gán “không xảy ra sự kiện”.

## 8. Ví dụ hoàn chỉnh: sự cố giả lập tại một dịch vụ hồ sơ

Đây là **tình huống đào tạo hoàn toàn giả lập**. Một API hỗ trợ xuất dữ liệu bị truy cập bằng credential có dấu hiệu lộ. Những con số và mốc giờ dưới đây chỉ dùng để minh họa cách ghi nhận.

### 8.1. Timeline sơ bộ lúc 09:30 UTC

| Thời điểm UTC | Loại | Diễn biến / hành động ghi nhận | Trạng thái và nguồn |
| --- | --- | --- | --- |
| **29/11 08:02** | Suspicious activity | Gateway ghi một request xuất dữ liệu dùng credential ngoài môi trường bình thường | FACT về request; EV-011; chưa rõ dữ liệu đã tới người nhận |
| **29/11 08:11** | Detection | SIEM phát cảnh báo về chuỗi request bất thường | FACT về alert; EV-014 |
| **29/11 08:13** | Receipt | Ticket tới hàng đợi trực sự cố | FACT; EV-016 |
| **29/11 08:16** | Acknowledgment | Người trực xác nhận tiếp nhận và mở incident | FACT; EV-017 |
| **29/11 08:31** | Containment requested | Incident commander phê duyệt thu hồi credential liên quan | FACT về quyết định; DEC-003 |
| **29/11 08:37** | Containment verified | Kiểm tra quyền xác nhận credential bị thu hồi không còn sử dụng được tại API thử được phép | FACT trong phạm vi kiểm; EV-020 |
| **29/11 09:06** | Validation | Đối chiếu audit xác nhận credential có hoạt động ngoài mục đích đã cấp | Kết luận đã xác minh theo EV-021; phạm vi dữ liệu đang điều tra |
| **29/11 09:20** | Impact assessment | Bắt đầu đối chiếu loại dữ liệu, chủ thể bị ảnh hưởng và các bản xuất | FACT về hoạt động; ACT-008 |

Tại 09:30, nhóm điều tra **chưa biết chắc** thời điểm bắt đầu sớm nhất và số hồ sơ thực sự bị truy cập. Không nên viết trong thông báo nội bộ rằng “sự cố bắt đầu 08:02 và đã lộ N hồ sơ” khi chưa có chứng cứ đủ mạnh.

### 8.2. Cập nhật có chứng cứ mới lúc 11:40 UTC

| Thời điểm được tái dựng | Thời điểm phát hiện bổ sung | Bổ sung vào timeline | Tác động |
| --- | --- | --- | --- |
| **29/11 07:51 UTC** | **29/11 11:40 UTC** | Audit log của một gateway phụ cho thấy request đáng ngờ sớm hơn; EV-026; độ tin cậy trung bình cho đến khi đối chiếu đồng hồ | Mốc hoạt động sớm nhất đang nghi chuyển từ 08:02 sang 07:51 |
| **29/11 08:02–08:05 UTC** | **29/11 11:40 UTC** | Đối chiếu request ID cho thấy các truy vấn cùng một chuỗi; EV-011 và EV-027 | Cập nhật giả thuyết về cửa sổ truy cập |
| **29/11 10:58 UTC** | **29/11 11:40 UTC** | Nhóm dữ liệu cung cấp ước tính sơ bộ nhóm hồ sơ có thể nằm trong tập kết quả; EV-030 | Mở nhiệm vụ xác minh chính xác loại dữ liệu và số người |

**Không chỉnh lại thời điểm phát hiện 08:11** thành 07:51. 07:51 là mốc sự kiện sớm hơn được phát hiện **sau**. Việc bổ sung một mốc cũ hơn có thể làm thay đổi cách đánh giá phạm vi sự cố, nhưng không tự chứng minh rằng tổ chức đã biết vi phạm từ thời điểm đó.

### 8.3. Hai dạng timeline nên được trình bày riêng trong báo cáo

~~~mermaid
gantt
    title Ví dụ giả lập - UTC ngày 29/11/2026
    dateFormat YYYY-MM-DD HH:mm
    axisFormat %H:%M
    section Hoạt động hệ thống
    Request sớm nghi vấn      :milestone, a1, 2026-11-29 07:51, 0m
    Request được nhận diện ban đầu :milestone, a2, 2026-11-29 08:02, 0m
    section Ứng cứu
    SIEM phát cảnh báo        :milestone, b1, 2026-11-29 08:11, 0m
    Nhóm ứng cứu tiếp nhận    :milestone, b2, 2026-11-29 08:16, 0m
    Thu hồi được xác minh     :milestone, b3, 2026-11-29 08:37, 0m
    Xác minh hoạt động credential :milestone, b4, 2026-11-29 09:06, 0m
~~~

Sơ đồ chỉ trực quan hóa **các mốc đã nêu**; việc đặt chúng trên một đường thời gian không có nghĩa mọi mốc đều chắc chắn như nhau. Ghi chú trong bảng bằng chứng vẫn quyết định cách diễn giải.

## 9. Timeline và nghĩa vụ thông báo vi phạm dữ liệu

Timeline thường được sử dụng khi nhóm quyền riêng tư/pháp lý đánh giá **có phải sự cố là vi phạm dữ liệu cá nhân cần thông báo không, thông báo cho ai, theo căn cứ nào và tính mốc thời hạn ra sao**.

Những quy định tại các thị trường khác nhau có thể:

- Định nghĩa **vi phạm dữ liệu cá nhân**, **biết được vi phạm**, **phát hiện**, **xác nhận** và các mốc bắt đầu thời hạn theo cách khác nhau.
- Quy định đối tượng thông báo khác nhau như cơ quan quản lý, chủ thể dữ liệu, khách hàng, bên kiểm soát hoặc bên xử lý.
- Có ngưỡng rủi ro, điều kiện ngoại lệ, nội dung tối thiểu hoặc các yêu cầu cập nhật thông báo bổ sung.
- Phân chia trách nhiệm giữa **controller, processor, nhà cung cấp dịch vụ và các bên liên quan** tùy vai trò.

Vì vậy **không có một phép tính “deadline = detected_at + X giờ” đúng cho mọi sự cố**. Trước khi áp dụng, nhóm có thẩm quyền phải xác định luật/thỏa thuận thực tế, mốc kích hoạt hợp lệ, phạm vi người cần thông báo, cách tính thời hạn và bằng chứng hỗ trợ. Không gán nhãn “đã thông báo đúng hạn” chỉ dựa trên việc đã gửi một email.

### 9.1. Những mốc cần ghi riêng cho đánh giá nghĩa vụ

| Mốc quyết định | Ví dụ cách ghi, không gắn hạn pháp lý cố định |
| --- | --- |
| Tiếp nhận dấu hiệu đầu tiên | Received alert/ticket lúc nào, qua kênh nào |
| Bắt đầu điều tra | Ai được giao, lúc nào, phạm vi nào |
| Có căn cứ xác định dữ liệu cá nhân liên quan | Kết quả xác minh nào, bằng chứng và thời điểm |
| Đánh giá rủi ro sơ bộ | Mức ảnh hưởng, nhóm người, tính nhạy cảm, các yếu tố giảm thiểu |
| Ra quyết định có/không thông báo | Người có thẩm quyền phê duyệt, căn cứ, phiên bản đánh giá |
| Gửi thông báo | Thời điểm, kênh, người nhận, nội dung phiên bản gửi |
| Xác nhận tiếp nhận / cập nhật | Mã tiếp nhận nếu có, các lần bổ sung và lý do |

Nếu chưa thể xác định đầy đủ phạm vi dữ liệu, ghi rõ **điều đã biết, điều chưa biết, kế hoạch xác minh và thời gian cập nhật dự kiến theo quy trình**. Việc ra quyết định tuân thủ không nên bị trì hoãn chỉ vì chưa có con số cuối cùng nếu quy định áp dụng yêu cầu hành động dựa trên thông tin hiện có.

### 9.2. Sự kiện thông báo cũng có bằng chứng riêng

Ví dụ dòng timeline: “Ngày 29/11/2026 lúc 12:05 UTC, thông báo phiên bản N-001 được gửi qua cổng tiếp nhận được phê duyệt; tham chiếu hồ sơ DOC-006, xác nhận nộp ACK-003; người chịu trách nhiệm là privacy lead”. Không cần sao chép nguyên danh sách người ảnh hưởng hoặc nội dung báo cáo nhạy cảm vào bảng timeline chung.

## 10. Quyền riêng tư khi tạo và chia sẻ timeline

Một timeline xử lý vi phạm dữ liệu có thể chứa tên nhân viên, định danh tài khoản, địa chỉ IP, thông tin khách hàng và cả dữ liệu đã bị lộ. Hãy áp dụng đúng nguyên tắc **tối thiểu hóa và phân quyền**:

| Nhóm nhận | Nhu cầu thường gặp | Nội dung có thể cung cấp |
| --- | --- | --- |
| Nhóm ứng cứu kỹ thuật | Tái dựng sự kiện, ngăn chặn và khôi phục | Dòng kỹ thuật cần thiết, evidence ref, trạng thái và nhiệm vụ |
| Nhóm quyền riêng tư/pháp lý | Đánh giá dữ liệu cá nhân, rủi ro và thông báo | Mốc nhận biết, loại dữ liệu, ước tính ảnh hưởng, quyết định và bằng chứng |
| Ban quản lý | Hiểu tác động, rủi ro, hành động đang làm | Timeline tóm tắt, mức tin cậy và điểm còn chưa chắc chắn |
| Bộ phận hỗ trợ | Trả lời yêu cầu người dùng theo kịch bản được duyệt | Thông tin đã xác minh, kênh và lời giải thích phù hợp |
| Đối tác / cơ quan có thẩm quyền | Thực hiện nghĩa vụ hoặc phối hợp xử lý | Phiên bản được duyệt với phạm vi và kênh cung cấp an toàn |

Không gửi timeline đầy đủ vào chat nhóm rộng, tài liệu công khai hoặc email hàng loạt. Có thể duy trì **bản điều tra chi tiết**, **bản báo cáo nội bộ đã giảm dữ liệu** và **bản truyền thông đã duyệt**; mỗi bản phải có thời điểm cắt thông tin, phiên bản, chủ sở hữu và cách kiểm chứng. Giữ liên kết tới hồ sơ nguồn ở nơi có quyền tương ứng.

Trường hợp sự cố liên quan tới trẻ em, dữ liệu sức khỏe, tài chính hoặc dữ liệu đặc biệt nhạy cảm, phải xem xét mức bảo vệ cao hơn trong việc ghi nhận chứng cứ, xuất danh sách và xác định người được biết.

## 11. Mẫu bảng thực hành để dùng trong ứng cứu

Một mẫu tối thiểu có thể gồm:

| Entry | Event time (UTC) | Recorded at (UTC) | Phase | Nội dung tóm tắt | Evidence | Confidence | Owner | Hành động / trạng thái |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TL-001 | 29/11 08:11 | 29/11 08:16 | Detection | Cảnh báo truy cập bất thường | EV-014 | High, xác minh được alert | SOC | Đã phân công |
| TL-002 | 29/11 08:31 | 29/11 08:34 | Decision | Phê duyệt thu hồi credential | DEC-003 | High | Incident commander | Đang triển khai |
| TL-003 | 29/11 08:37 | 29/11 08:39 | Containment | Thu hồi được xác minh tại phạm vi thử | EV-020 | High trong phạm vi xác minh | Identity team | Hoàn tất phạm vi thử |
| TL-004 | 29/11 07:51 | 29/11 11:40 | Investigation | Bổ sung mốc request sớm hơn | EV-026 | Medium, đang rà đồng hồ | Forensic analyst | Mở câu hỏi mới |

Mẫu này cần thêm cột **source timestamp, offset, revision, decision ref, status**, hoặc liên kết sang hồ sơ chi tiết tùy quy mô. Các giá trị trên là giả lập, không phải chứng cứ và không xác nhận rằng dữ liệu cá nhân thật đã bị lộ.

### 11.1. Quy tắc viết mô tả tốt

**Nên viết:**

> “08:37 UTC — Thử bằng credential đã bị thu hồi theo quy trình được phê duyệt cho kết quả không còn quyền gọi endpoint xuất dữ liệu; EV-020. Chưa xác minh các phiên độc lập đã được cấp trước đó.”

**Tránh viết:**

> “08:37 — Đã an toàn hoàn toàn.”

Câu thứ hai bỏ mất phạm vi kiểm, nguồn, độ tin cậy và những đường truy cập khác chưa được đánh giá.

## 12. Đối chiếu các mốc bằng xử lý dữ liệu có kiểm soát

Khi phải hợp nhất dữ liệu nhiều hệ thống, nên ưu tiên công cụ được tổ chức phê duyệt và xử lý trên **bản ghi đã được cấp quyền**, thay vì xuất log thô chứa PII về máy cá nhân.

Ví dụ Python dưới đây chỉ xử lý **dữ liệu giả lập đã giảm thiểu**, chuẩn hóa các chuỗi giờ có offset và sắp xếp theo mốc xảy ra. Nó không xác minh đồng hồ nguồn, không xác lập quan hệ nhân quả và không khẳng định vi phạm:

~~~python
from datetime import datetime, timezone

rows = [
    {
        "entry": "TL-002",
        "event_time": "2026-11-29T15:11:00+07:00",
        "recorded_at": "2026-11-29T08:16:42Z",
        "source": "siem-alerts",
    },
    {
        "entry": "TL-001",
        "event_time": "2026-11-29T07:51:00Z",
        "recorded_at": "2026-11-29T11:40:00Z",
        "source": "gateway-audit",
    },
]


def as_utc(text: str) -> datetime:
    # Chỉ nhận timestamp có offset rõ ràng.
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp phải có múi giờ hoặc UTC offset")
    return value.astimezone(timezone.utc)


ordered = sorted(rows, key=lambda row: as_utc(row["event_time"]))
for row in ordered:
    print(
        row["entry"],
        as_utc(row["event_time"]).isoformat(),
        "recorded:", as_utc(row["recorded_at"]).isoformat(),
    )

# TL-001 2026-11-29T07:51:00+00:00 recorded: 2026-11-29T11:40:00+00:00
# TL-002 2026-11-29T08:11:00+00:00 recorded: 2026-11-29T08:16:42+00:00
~~~

Tuy TL-001 được ghi vào hồ sơ **muộn hơn**, sự kiện được cho là đã xảy ra **sớm hơn** TL-002. Nếu nguồn audit có lệch đồng hồ, giá trị sau chuẩn hóa vẫn chỉ là chuyển đổi timezone, **không phải hiệu chỉnh clock skew**. Phần đánh giá độ chính xác cần thực hiện và lưu bằng chứng riêng.

### 12.1. Kiểm tra tự động có thể hỗ trợ những gì?

Các quy tắc kiểm tra dữ liệu timeline có thể phát hiện:

- Thiếu **entry_id**, **incident_id**, nguồn, owner hoặc evidence ref đối với kết luận FACT.
- Timestamp không có timezone hoặc không parse được; **recorded_at** không tồn tại.
- **Event time** muộn hơn **recorded_at** mà không có giải thích (có thể do lịch trình tương lai, sai đồng hồ hoặc lỗi nhập).
- Dòng đánh dấu **verified** nhưng không có bằng chứng hoặc người phê duyệt phù hợp.
- Thay đổi **mốc phát hiện, mốc biết sự cố hoặc quyết định thông báo** mà không có lịch sử chỉnh sửa.
- Những khoảng truy cập bị bỏ trống, nguồn log thiếu, clock skew chưa được đánh giá.
- Phạm vi dữ liệu hoặc số người ảnh hưởng không ghi rõ đó là **ước tính**, **đã xác minh** hay **chưa rõ**.

Những cảnh báo này giúp người kiểm tra ưu tiên rà soát; không nên tự động sửa các mốc quan trọng khi chưa có chứng cứ.

## 13. Lỗi thường gặp khi ghi nhận timeline

| Sai sót | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Dùng timestamp của log làm lúc tổ chức “biết” sự cố | Có thể làm sai đánh giá phản ứng và nghĩa vụ thông báo | Lưu riêng event, detected, received, validated và recorded. |
| Mốc giờ không có timezone | Dễ sắp xếp sai giữa các nguồn | Dùng UTC ISO 8601, giữ timestamp nguồn và offset. |
| Ghi “không có rò rỉ” vì chưa thấy chứng cứ | Biến thiếu quan sát thành kết luận | Ghi UNKNOWN, phạm vi đã kiểm và nguồn cần bổ sung. |
| Nói “đã containment” khi chỉ mới gửi yêu cầu | Đánh giá quá cao hiệu lực ngăn chặn | Ghi requested, completed, verified effective riêng. |
| Thay thế thông tin cũ không lưu revision | Mất dấu quyết định ban đầu và quá trình điều tra | Giữ lịch sử bản ghi, ghi người sửa, thời điểm, lý do và chứng cứ. |
| Copy toàn bộ log vào báo cáo | Tăng số bản sao PII/secret và nguy cơ lộ | Tham chiếu evidence ID, tóm tắt đã giảm dữ liệu. |
| Sắp xếp theo lúc nhập ticket | Trộn thời điểm phát hiện mới với diễn biến cũ | Phân biệt event_time và recorded_at; hỗ trợ nhiều kiểu xem. |
| Coi mọi sự kiện có cùng ID là cùng một hành động | Có thể gộp nhầm hoặc bỏ mất bước quan trọng | Đối chiếu theo nguồn, phạm vi và quan hệ nhân quả. |
| Không ghi ai phê duyệt quyết định | Khó kiểm toán và cải tiến phản ứng | Liên kết decision record và người có thẩm quyền. |
| Đóng sự cố khi còn câu hỏi quan trọng chưa phân công | Không biết rủi ro còn lại và nhiệm vụ tiếp theo | Chốt giả thuyết, owner, hạn rà soát và mức rủi ro tồn dư. |

## 14. Timeline sau khi khắc phục và bài học cải tiến

Timeline không kết thúc ở thời điểm chặn được hành vi nghi vấn. Cần ghi:

1. **Khôi phục:** dịch vụ trở lại, dữ liệu được kiểm tra toàn vẹn, những đường truy cập có nguy cơ đã được xử lý.
2. **Đối soát phạm vi:** loại dữ liệu, số đối tượng bị ảnh hưởng, trạng thái bằng chứng và điểm chưa chắc chắn còn lại.
3. **Quyết định thông báo:** cơ sở, người phê duyệt, thông báo được gửi, xác nhận tiếp nhận và các đợt cập nhật.
4. **Biện pháp dài hạn:** sửa cấu hình, thay kiến trúc, giảm quyền, cải thiện log/giám sát, thay quy trình lưu giữ/xóa.
5. **Bài học vận hành:** thời gian phát hiện, thời gian phản ứng, thời gian ngăn chặn, khoảng trống observability và thay đổi playbook.

### 14.1. Chỉ số đo được từ timeline

| Chỉ số | Cách hiểu | Giới hạn |
| --- | --- | --- |
| **Time to detect** | Chênh giữa mốc hoạt động đầu tiên có đủ cơ sở và phát hiện đầu tiên | Nếu chưa biết mốc bắt đầu, chỉ số là ước tính, cần nêu giả định. |
| **Time to acknowledge** | Chênh giữa tiếp nhận và xác nhận của người trực | Chỉ đánh giá vận hành tiếp nhận. |
| **Time to contain** | Chênh giữa mốc tham chiếu được xác định và lúc biện pháp có hiệu lực được xác minh | Không dùng thời điểm gửi lệnh thay cho thời điểm hiệu lực. |
| **Time to assess impact** | Chênh từ mốc mở điều tra đến bản đánh giá có phạm vi và bằng chứng | Bản sơ bộ khác bản hoàn chỉnh; cần ghi trạng thái. |
| **Evidence coverage** | Tỷ lệ mốc quan trọng có nguồn và tham chiếu chứng cứ | Không chứng minh mọi sự kiện đã được nhìn thấy. |
| **Timeline correction rate** | Số dòng bổ sung, thay đổi hoặc bị thay thế với lý do | Không phải chỉ số “càng ít càng tốt”; điều tra có thể tiến triển nhờ cập nhật. |

Không ép tối ưu các chỉ số bằng cách thay mốc phát hiện hoặc xóa những ghi nhận bất lợi. Timeline phục vụ **học hỏi, giảm rủi ro và chứng minh hành động**, không phải làm đẹp thành tích.

### 14.2. Kiểm tra trước khi chốt bản báo cáo

Nhóm điều tra, quyền riêng tư và những người có thẩm quyền tương ứng cần đối soát:

- Có ít nhất một nguồn rõ ràng cho mỗi mốc và kết luận chính?
- Có phân biệt FACT, INDICATION và HYPOTHESIS?
- Mọi thời điểm có UTC/offset, đơn vị và sai lệch nguồn được ghi nhận khi cần?
- Mốc phát hiện, tiếp nhận, xác minh, quyết định và containment có bị nhầm không?
- Phạm vi dữ liệu và mức ảnh hưởng có nêu **ước tính/đã xác minh/chưa biết**?
- Có bằng chứng về quyết định thông báo và việc gửi nếu nghĩa vụ được xác định?
- Có bảo vệ dữ liệu trong timeline, chứng cứ, bản xuất và quyền xem?
- Những mốc đã sửa có revision, lý do, người sửa và tham chiếu bằng chứng?
- Có danh sách việc chưa xong, chủ sở hữu và cách xác nhận hoàn thành?

## 15. Tình huống thực hành

### Tình huống A — Alert đến sau sự kiện

Gateway ghi request đáng ngờ lúc 07:40 UTC, nhưng cảnh báo đầu tiên tới SOC lúc 08:25 UTC; incident ticket được tạo lúc 08:33 UTC.

**Câu hỏi:** Ba mốc nào phải ghi riêng? Có thể nói đội ứng cứu đã biết từ 07:40 không?

**Gợi ý:** Ghi event_time = 07:40, detected/alert = 08:25 và ticket/received = 08:33 với nguồn tương ứng. Không được đồng nhất sự kiện trong log với thời điểm người có trách nhiệm biết hoặc nhận được thông tin. Đánh giá “biết được vi phạm” theo quy định liên quan cần có kết luận riêng của người có thẩm quyền.

### Tình huống B — Log máy chủ lệch thời gian

Đội điều tra thấy log của máy A ghi 10:05, máy B ghi 10:03 cho các bước được cho là liên quan, và phát hiện máy A có đồng hồ nhanh hơn ba phút.

**Câu hỏi:** Có nên âm thầm sửa log gốc của A thành 10:02 không?

**Gợi ý:** Không. Giữ giờ gốc, ghi bằng chứng đo sai lệch và thời điểm đo, tạo mốc chuẩn hóa/ước lượng riêng với mức tin cậy; tiếp tục đối chiếu request ID và nguồn khác trước khi kết luận quan hệ nhân quả.

### Tình huống C — Quyết định chặn đã gửi nhưng chưa hiệu lực

Incident commander yêu cầu tắt một API key lúc 09:00, hệ thống xác nhận thay đổi lúc 09:04, nhưng phép kiểm tra được phê duyệt chỉ xác nhận khóa không dùng được từ 09:07.

**Câu hỏi:** Mốc containment nên là mốc nào?

**Gợi ý:** Ghi tất cả các mốc. Nếu mục tiêu đo **lúc biện pháp được xác minh có hiệu lực**, dùng 09:07 trong phạm vi được kiểm; không coi lệnh lúc 09:00 là bằng chứng đã an toàn.

### Tình huống D — Phát hiện thêm dữ liệu cá nhân sau báo cáo sơ bộ

Bản đánh giá ban đầu nêu “có thể ảnh hưởng đến khoảng 50 tài khoản”, nhưng nguồn log bổ sung cho thấy tập truy cập có thể lớn hơn.

**Câu hỏi:** Nên sửa timeline và quyết định thông báo thế nào?

**Gợi ý:** Ghi nguồn mới và thời điểm phát hiện, tạo revision cho ước tính, nêu độ tin cậy và khoảng giá trị mới. Chuyển đánh giá tới nhóm có thẩm quyền để xem có cần cập nhật thông báo theo quy định áp dụng không; không xóa dấu vết bản sơ bộ.

## 16. Câu hỏi tự kiểm tra

1. Vì sao **event_time**, **detected_at** và **recorded_at** phải là ba trường riêng?
2. Nếu chưa biết chắc thời điểm bắt đầu truy cập trái phép, nên biểu diễn thế nào?
3. Một log trả HTTP 200 có chứng minh dữ liệu cá nhân chắc chắn đã bị người ngoài đọc và lưu không?
4. Vì sao cần tách thời điểm phê duyệt ngăn chặn với thời điểm xác minh hiệu lực?
5. Khi phát hiện bằng chứng mốc sớm hơn, có nên ghi đè timestamp phát hiện đầu tiên không?
6. Ai quyết định mốc tính hạn thông báo khi các quy định pháp luật khác nhau áp dụng?
7. Vì sao timeline không nên chứa nguyên token và danh sách người bị ảnh hưởng?

**Gợi ý đáp án:**

1. Chúng lần lượt biểu thị sự kiện tại nguồn, lúc tín hiệu được phát hiện và lúc thông tin được đưa vào hồ sơ; có thể cách nhau nhiều giờ.
2. Dùng khoảng thời gian với earliest/latest, nêu nguồn, giả định và trạng thái chưa xác minh.
3. Không; cần xem dữ liệu thực sự được trả, người nhận, bằng chứng truy cập và các giới hạn quan sát.
4. Lệnh gửi đi chưa chứng minh thay đổi có hiệu lực với mọi phiên hoặc đường truy cập.
5. Không; thêm sự kiện mới và revision cho kết luận về mốc hoạt động sớm, giữ mốc phát hiện và lịch sử cập nhật.
6. Nhóm có thẩm quyền pháp lý/quyền riêng tư căn cứ luật, hợp đồng, vai trò và định nghĩa mốc kích hoạt thực tế.
7. Vì timeline là bản tổng hợp phục vụ nhiều vai trò; sao chép dữ liệu nhạy cảm tạo thêm rủi ro và có thể phá vỡ yêu cầu bảo toàn chứng cứ.

## 17. Ghi nhớ

**Timeline của sự cố là hồ sơ diễn biến, bằng chứng, sự không chắc chắn và cách tổ chức đã phản ứng.** Nó phải phân biệt thời gian xảy ra, phát hiện, tiếp nhận, xác minh, hành động, thời gian hiệu lực và thời điểm ghi vào hồ sơ. Mỗi sự kiện quan trọng cần nguồn, độ tin cậy, người phụ trách và lịch sử chỉnh sửa; không dùng việc thiếu log để khẳng định không có rò rỉ.

Với sự cố dữ liệu cá nhân, một timeline theo **Privacy by Design** cũng phải giảm dữ liệu nhạy cảm trong bản tổng hợp, bảo vệ chứng cứ, hỗ trợ đánh giá ảnh hưởng và nghĩa vụ thông báo theo quy định áp dụng, kiểm soát chia sẻ và lưu giữ/xóa. Khi có bằng chứng mới, hãy **bổ sung và giải thích** mốc mới trong lịch sử điều tra, thay vì sửa ngầm các mốc từng là cơ sở của quyết định.
